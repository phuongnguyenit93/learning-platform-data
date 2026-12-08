# Tạo thứ bậc thị giác theo mức quan trọng của thông tin

## 1. Vấn đề: dashboard nhiều biểu đồ nhưng không dẫn được đến quyết định

Một nhóm vận hành có dashboard Grafana cho dịch vụ `checkout`, gồm CPU, memory, số request, latency, lỗi HTTP, kết nối database, hàng đợi, logs và traces. Tất cả panel cùng kích thước, màu nổi như nhau và đặt theo thứ tự người viết truy vấn tạo ra. Khi hệ thống phát sinh HTTP 504, người trực phải kéo qua nhiều hàng biểu đồ mới thấy tỷ lệ lỗi và không biết bước tiếp theo cần mở ở đâu.

Dashboard không thiếu dữ liệu; nó thiếu **thứ bậc thị giác** (*visual hierarchy*): cách sử dụng vị trí, kích thước, tương phản, nhóm, nhãn và khoảng trắng để người xem nhận ra **điều gì quan trọng nhất trước**, sau đó mới tới nguyên nhân và bằng chứng.

Bài thuộc chương **Thiết kế giao diện** của module **`OBSERVABILITY_VISUALIZATION_GRAFANA`**. Phạm vi module là thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs, traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích. Người học kết hợp **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố hệ thống.

### Kết quả cần đạt

Sau bài, người học có thể:

1. Phân hạng thông tin theo **tác động, tính khẩn cấp và hành động cần thực hiện**.
2. Biến mục tiêu vận hành/SLO thành cấu trúc dashboard có tầng ưu tiên.
3. Sử dụng vị trí, kích thước, độ tương phản, khoảng trắng và nhóm panel để định hướng mắt.
4. Chọn Stat, Time series, Table, Logs, State timeline và các visualization phù hợp với câu hỏi.
5. Thiết kế màu sắc/thresholds/value mappings nhất quán và không chỉ dựa vào màu.
6. Đặt panel title, description, units, time range và filters để người đọc không hiểu sai số liệu.
7. Dùng layout **Custom** hoặc **Auto grid**, rows/tabs và variables theo khả năng Grafana phiên bản triển khai.
8. Thiết kế đường drilldown từ chỉ số nổi bật sang Prometheus, Loki, Tempo và runbook.
9. Giữ được thứ bậc thị giác khi không có dữ liệu, khi màn hình hẹp và khi chọn nhiều biến.
10. Đánh giá dashboard bằng bài thử tác vụ và kiểm tra tính dễ đọc/khả năng tiếp cận.

> **Ý chính:** Thứ bậc thị giác tốt không có nghĩa “dùng nhiều màu hơn” hoặc “cho mọi KPI thành số thật to”. Nó làm nổi **câu hỏi mà người trực cần trả lời**, đồng thời giữ đủ dữ kiện để kiểm chứng và hành động.

## 2. Thứ bậc thị giác khác mức độ nổi bật ngẫu nhiên thế nào?

**Thứ bậc thị giác** là thứ tự mà người dùng dự kiến sẽ nhận ra, hiểu và thao tác với các thành phần. Nó là một lựa chọn thiết kế có căn cứ vào nhiệm vụ, không phải phản ứng cảm tính của người tạo dashboard.

Một bố cục có thể khiến mắt chú ý vì panel lớn, màu đỏ, nhãn đậm hoặc nằm ở vị trí đầu trang. Nhưng **nổi bật không tự đồng nghĩa quan trọng**. Ví dụ CPU 80% có thể bình thường với batch worker, trong khi tỷ lệ thanh toán thất bại 2% có tác động trực tiếp lên khách hàng.

Phân biệt:

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Tầm quan trọng nghiệp vụ/vận hành | Điều gì ảnh hưởng người dùng hay mục tiêu? | Checkout success rate thấp |
| Độ khẩn cấp | Có cần xử lý ngay? | Error budget burn cao đang kéo dài |
| Mức hành động | Người trực có thể làm gì tiếp? | Drilldown đến service, log, trace |
| Độ nổi thị giác | Mắt nhìn thấy gì đầu tiên? | KPI lớn trên hàng đầu |
| Độ tin cậy | Số liệu có đủ ngữ cảnh và hợp lệ? | Time window, denominator, No data |

Thứ bậc hữu ích khi **độ nổi** được dành cho thông tin **quan trọng, khẩn cấp, có thể hành động và đáng tin**.

## 3. Bắt đầu từ người xem và nhiệm vụ, không bắt đầu từ panel type

Cùng một hệ thống có thể cần nhiều dashboard:

| Người xem | Câu hỏi đầu tiên | Thông tin ưu tiên |
| --- | --- | --- |
| On-call/SRE | Người dùng có đang bị ảnh hưởng? | SLI, lỗi, latency, traffic, alert status |
| Chủ dịch vụ | Chức năng nào đang suy giảm? | Success rate theo route, dependency failures |
| Điều tra sự cố | Vấn đề bắt đầu khi nào, vì sao? | Trend, deploy markers, logs, traces |
| Capacity planner | Khi nào tài nguyên cạn? | Utilization theo thời gian, growth, saturation |
| Lãnh đạo vận hành | Tình trạng/SLO tuần hoặc tháng ra sao? | SLO attainment, budget consumed, xu hướng |

Không cố làm một màn hình đầu tiên phục vụ mọi người. Nếu bắt buộc dùng một dashboard, tầng đầu nên trả lời câu hỏi chung quan trọng nhất; các lớp phía dưới hoặc tabs/rows phục vụ phân tích sâu.

### 3.1. Viết câu hỏi trước khi đặt panel

Ví dụ cho dịch vụ thanh toán:

1. Có đang vi phạm mục tiêu khả dụng/độ trễ không?
2. Bao nhiêu request và người dùng bị ảnh hưởng?
3. Bắt đầu từ khi nào? Có trùng deploy hay thay đổi hạ tầng?
4. Endpoint/service nào chịu ảnh hưởng nặng nhất?
5. Logs và traces nào giúp xác minh giả thuyết?
6. Người trực nên mở dashboard/runbook nào tiếp?

Sáu câu hỏi dẫn tới bố cục có lý do. Danh sách metrics không tự tạo ra thứ tự này.

### 3.2. Chọn khung thời gian theo nhiệm vụ

Một Stat tỷ lệ lỗi trong 5 phút và một biểu đồ SLA 30 ngày cùng chứa phần trăm nhưng phục vụ hai quyết định khác nhau. Nếu đặt cạnh nhau mà không ghi window, người dùng có thể hiểu sai.

Tách **“đang diễn ra”** và **“đánh giá dài hạn”**; dùng title/description ghi rõ cửa sổ hoặc reducer.

## 4. Chia thông tin thành bốn tầng ưu tiên

Một mô hình thực dụng cho dashboard điều tra sự cố:

| Tầng | Vai trò | Câu hỏi | Cách hiển thị gợi ý |
| --- | --- | --- | --- |
| **Tầng 1 – Tình trạng** | Phát hiện và quyết định ngay | Có sự cố/tác động không? | Stat hoặc status, vài chỉ số then chốt |
| **Tầng 2 – Xu hướng và phạm vi** | Xác định hướng điều tra | Tình trạng thay đổi ra sao, ở đâu? | Time series, top-N, theo route/service |
| **Tầng 3 – Nguyên nhân khả dĩ** | So khớp giả thuyết | Dependency/triển khai/tài nguyên nào liên quan? | Dependency panels, deploy annotations, saturation |
| **Tầng 4 – Bằng chứng** | Xác minh và xử lý | Log/trace cụ thể nào? | Logs, table chi tiết, Explore/data links, runbooks |

Đây là **khung thiết kế đề xuất**, không phải một template bắt buộc của Grafana. Các tầng có thể trải thành một dashboard, chia rows/tabs hoặc thành nhiều dashboard liên kết.

### 4.1. Không nhầm “tầng dưới” với “ít quan trọng”

Logs và traces có thể là bằng chứng quyết định nguyên nhân sự cố. Chúng được đặt ở tầng truy cập sâu hơn vì số lượng thông tin lớn và yêu cầu đọc tập trung, không phải vì giá trị thấp hơn metrics.

### 4.2. Trường hợp ngoại lệ

Với dashboard chuyên điều tra logging pipeline, một panel **log ingestion errors** có thể là tầng 1. Với dashboard tài chính, thành công/thất bại giao dịch có thể quan trọng hơn CPU. Luôn chọn thứ bậc theo **nhiệm vụ người dùng**, không sao chép máy móc.

## 5. Xếp hạng thông tin có thể giải thích được

Trước khi kéo panel, lập một bảng ưu tiên. Có thể dùng ba trục, mỗi trục 0–2 điểm:

- **Tác động:** 0 = khó ảnh hưởng người dùng, 1 = gián tiếp, 2 = trực tiếp tới SLO/nghiệp vụ.
- **Khẩn cấp:** 0 = theo dõi định kỳ, 1 = cần lưu ý, 2 = cần phản ứng ngay.
- **Khả năng hành động:** 0 = không có bước tiếp, 1 = điều tra được, 2 = có runbook/drilldown rõ.

Tổng điểm là **công cụ thảo luận**, không phải công thức chuẩn ngành. Điều chỉnh theo hệ thống và phản hồi của người trực.

| Thông tin | Tác động | Khẩn cấp | Hành động | Điểm minh họa | Tầng |
| --- | ---: | ---: | ---: | ---: | --- |
| Tỷ lệ checkout 5xx (5m) | 2 | 2 | 2 | 6 | 1 |
| Checkout p95 latency (5m) | 2 | 2 | 2 | 6 | 1 |
| Request throughput | 2 | 1 | 2 | 5 | 1–2 |
| DB connection saturation | 1 | 2 | 2 | 5 | 2–3 |
| CPU của mọi pod | 1 | 1 | 1 | 3 | 3 |
| Số dòng debug logs | 0 | 0 | 1 | 1 | 4 |

Khi hai panel có cùng điểm, hãy ưu tiên số liệu **ít gây hiểu sai nhất** và quyết định nào cần trước. Không dùng điểm để bỏ qua cảnh báo an toàn hoặc compliance.

## 6. Nguyên tắc 1: vị trí và thứ tự đọc

Ở nhiều dashboard đọc từ trái sang phải, trên xuống dưới, phần đầu trang có khả năng được nhìn trước. Nhưng đây là khuynh hướng, không phải quy luật áp dụng cho mọi người, màn hình hoặc ngôn ngữ.

Bố cục gợi ý:

1. **Phần đầu:** tên dịch vụ, environment, time range, filters.
2. **Hàng ưu tiên cao:** health/SLO/error/latency/traffic.
3. **Hàng tiếp:** time series cho cùng các tín hiệu, giúp thấy xu hướng.
4. **Hàng chẩn đoán:** routes, dependencies, saturation, deployments.
5. **Phần sâu:** logs, trace lookup, tables và links.

### 6.1. “Above the fold” là mục tiêu, không phải kích thước cố định

Các KPI quan trọng nên có thể nhìn thấy trên màn hình vận hành phổ biến mà không kéo nhiều; tuy nhiên chiều cao thực tế phụ thuộc viewport, zoom, thanh menu, trình duyệt và thiết bị.

Kiểm tra trên **màn hình thực của người trực**, không chỉ trên máy của tác giả.

### 6.2. Ưu tiên nhất quán khi mở nhiều dashboard

Nếu dashboard API, worker và database luôn đặt “Tình trạng dịch vụ” ở vùng đầu, người trực hình thành thói quen quét. Sự nhất quán giảm chi phí học lại bố cục, nhưng không phải lý do để đặt KPI không liên quan lên đầu.

## 7. Nguyên tắc 2: kích thước phản ánh giá trị sử dụng

Kích thước là một tín hiệu thị giác mạnh: panel lớn có nhiều diện tích cho dữ liệu/nhãn và dễ thu hút chú ý.

Hướng dẫn:

- Stat mức độ ảnh hưởng có thể nổi bật ở hàng đầu.
- Time series quan trọng cần đủ **chiều ngang** để thấy biến động theo thời gian.
- Table/Logs cần đủ **chiều cao** để xem nhiều records và tương tác.
- Không phóng to Gauge chỉ vì nó trông đẹp nếu không giúp quyết định.
- Không làm một panel chiếm nửa màn hình khi thông tin chỉ là một giá trị ổn định ít thay đổi.

### 7.1. Kích thước không tỷ lệ thuận số liệu

“CPU 82%” không nhất thiết cần panel to gấp hai “Error rate 3%”. Thiết kế theo giá trị ra quyết định, không theo độ lớn của con số.

### 7.2. Panel lớn có chi phí cơ hội

Mở rộng một panel buộc các panel khác xuống thấp. Mỗi lần tăng diện tích, hãy hỏi: “Người trực sẽ ra quyết định nhanh hơn đáng kể không?”

## 8. Nguyên tắc 3: tương phản và màu sắc có ngữ nghĩa

Màu tạo sự chú ý nhanh nhưng dễ tạo báo động giả hoặc che bớt thông tin. Dùng màu để **mã hóa một trạng thái xác định**, không tô trang trí mọi panel.

Một quy ước có thể áp dụng nhất quán:

| Trạng thái | Biểu diễn đề xuất | Lưu ý |
| --- | --- | --- |
| Bình thường | Nền trung tính, chữ dễ đọc; sắc ít bão hòa | Không cần mọi KPI đều xanh rực |
| Cần chú ý | Vàng/cam + nhãn “Cần kiểm tra” | Ranh giới phải theo mục tiêu thực |
| Vi phạm ngưỡng | Đỏ + số/ngưỡng/chú thích | Đỏ không thay alert policy |
| Không đủ dữ liệu | Xám hoặc ký hiệu “No data/Unknown” | Không được ngụ ý bình thường |
| Đang bảo trì | Annotation/nhãn rõ | Tránh nhầm với sự cố mới |

### 8.1. Dùng Thresholds theo ý nghĩa chỉ số

Grafana hỗ trợ Thresholds để đổi màu giá trị, chữ, background, đường/ngưỡng hoặc vùng trên các visualization tương thích. **Giá trị threshold phải bắt nguồn từ SLO/capacity/định nghĩa nghiệp vụ**.

Ví dụ minh họa cho tỷ lệ lỗi 5 phút được trả về theo thang 0–1:

- `< 0.005`: dưới 0,5%.
- `0.005–0.02`: vùng cần xem xét.
- `>= 0.02`: 2% trở lên, mức ưu tiên cao trong *ví dụ lab*.

Các giá trị trên **không phải tiêu chuẩn phổ quát** và không thay alerting. Đặc biệt, một panel dùng unit “Percent (0.0–1.0)” có giá trị 0.02 tương đương 2%, không phải 0,02%.

### 8.2. Hướng xấu/tốt của metric

Ngưỡng tăng dần phù hợp lỗi/latency/queue depth; nhưng success rate giảm mới là xấu. Khi dùng thresholds, kiểm tra logic ngược chiều:

- Error rate: **cao là xấu**.
- Availability/success rate: **thấp là xấu**.
- CPU: cần ngữ cảnh về workload/capacity.
- Throughput: thấp có thể do ít traffic, không nhất thiết là lỗi.

Không áp chung quy tắc “số càng cao càng đỏ” cho mọi field.

### 8.3. Màu series phải ổn định

Với Time series nhiều services, Grafana có lựa chọn color schemes như `Classic palette` và `Classic palette (by series name)`; màu dựa trên thứ tự có thể đổi khi thứ tự query/series đổi. Khi màu mang ý nghĩa so sánh lâu dài, cân nhắc scheme theo series name hoặc field overrides để giữ màu ổn định.

### 8.4. Không chỉ dựa vào màu

Cùng với màu, luôn cung cấp **văn bản, nhãn trạng thái, đường ngưỡng hoặc giá trị**. Một người không phân biệt đỏ/xanh vẫn phải hiểu “Error rate 3.5% > ngưỡng 2%”.

## 9. Nguyên tắc 4: chữ, nhãn và ngữ nghĩa ưu tiên

Phân cấp thông tin bằng văn bản không có nghĩa tăng cỡ chữ tùy ý ở mọi chỗ. Với Grafana, phần lớn khả năng kiểm soát được thực hiện qua **Title, Description, Display name, Unit, Decimals, legend, value mappings** và lựa chọn visualization.

### 9.1. Title trả lời “Đây là gì?”

Tránh:

- `Panel 12`.
- `checkout` (không biết metric).
- `HTTP` (quá rộng).
- `P95` (không có service/window/unit).

Ưu tiên:

- `Checkout · tỷ lệ 5xx (5m)`.
- `Checkout · p95 latency (5m)`.
- `Payment · lỗi kết nối DB`.
- `Checkout · request rate`.

Title cần ngắn để người xem quét nhanh. Không nhồi query PromQL hoặc toàn bộ filter vào title; đưa phần giải thích dài hơn vào Description.

### 9.2. Description trả lời “Tính thế nào và khi nào đáng lo?”

Ví dụ:

> Tỷ lệ HTTP 5xx / tổng requests theo cửa sổ rate 5 phút. Hiển thị thang 0–100%. Ngưỡng cảnh báo minh họa: 2%. Không dùng panel này để kết luận khi request volume quá thấp.

Trong Grafana, phần **Panel options** có Title và Description; phiên bản hiện hành có tùy chọn hiển thị Description dưới dạng subtitle trong một số ngữ cảnh. Dùng để hiển thị thông tin cốt yếu mà không cần hover nếu người trực cần thấy ngay.

### 9.3. Units và decimals là một phần của thứ bậc

Một Stat hiện `1200` không bằng một Stat hiện `1.2 s` hay `1,200 req/s`. Cần cấu hình đúng:

| Dữ liệu | Unit gợi ý | Lỗi thường gặp |
| --- | --- | --- |
| Error ratio thang 0–1 | Percent (0.0–1.0) | Hiện 0.035 thay vì 3.5% |
| Latency tính bằng giây | Seconds | Hiện 1.8 mà không biết đơn vị |
| Request rate | req/s hoặc requests/s tùy unit hỗ trợ | Nhầm count với rate |
| Queue depth | Count | Dùng màu xấu khi queue tăng do traffic bình thường |
| Memory bytes | Bytes (IEC/SI nhất quán) | Nhầm MB và MiB |
| SLO availability | Percent tương ứng input scale | So 99.9 với 0.999 |

Chỉ làm tròn đến mức cần ra quyết định; không hiển thị quá nhiều chữ số để tạo cảm giác chính xác giả.

## 10. Nguyên tắc 5: khoảng trắng và nhóm nội dung

Khoảng trắng giúp người xem nhận ra các nhóm chức năng. Nhồi panel sát nhau làm mỗi panel cạnh tranh sự chú ý.

Một nhóm nên trả lời **một câu hỏi lớn**:

- **Sức khỏe dịch vụ:** success/error/latency/traffic.
- **Tác động và phạm vi:** routes, regions, tenants hoặc services.
- **Dependency:** database, cache, external API.
- **Thay đổi:** deploy/feature flags/annotations.
- **Bằng chứng:** logs/traces/incident links.

### 10.1. Rows và tabs

Grafana hiện hỗ trợ nhóm panels bằng **rows** hoặc **tabs** theo phiên bản triển khai. Rows dùng tốt cho tuyến đọc dọc; tabs giúp tách các góc nhìn mà không kéo dài một trang duy nhất.

Khuyến nghị:

- Rows: giữ các phần theo hành trình điều tra “Tình trạng → Xu hướng → Chẩn đoán”.
- Tabs: phân khu “Overview / Dependencies / Logs & traces” hoặc theo nhóm dịch vụ.
- Hạn chế nhiều tầng lồng nhau nếu người dùng dễ quên đang ở đâu.
- Dùng tiêu đề nhóm rõ và nhất quán.

### 10.2. Collapsed rows không được giấu dấu hiệu sự cố duy nhất

Nếu chỉ có một panel cho thấy dịch vụ đang hỏng nhưng nằm trong row bị đóng, dashboard overview trở nên đánh lừa. Dấu hiệu quan trọng cần xuất hiện ở tầng đầu, còn chi tiết có thể ở vùng mở rộng.

## 11. Nguyên tắc 6: quan hệ gần nhau và trình tự có chủ đích

Các panel cạnh nhau có thể được hiểu là đang nói về cùng một hiện tượng, ngay cả khi người tạo không chủ đích.

Ví dụ nên đặt gần:

- Error rate và request rate: phân biệt tăng lỗi do traffic hay tỷ lệ lỗi tăng thật.
- Latency p95 và throughput: liên hệ tải với độ trễ.
- 5xx trend và deployment annotations: xác định thời điểm thay đổi.
- DB saturation và API latency: tạo giả thuyết dependency.
- Logs error samples và trace links: củng cố bằng chứng.

Không đặt một số liệu ở vị trí gợi ý quan hệ nhân quả nếu chưa có cơ sở. Hai đường tăng cùng lúc chỉ thể hiện **tương quan theo thời gian**, không chứng minh một đường gây ra đường kia.

## 12. Sơ đồ bố cục đề xuất cho service overview

Minh họa layout thông tin theo thứ tự:

```text
┌──────────────────────────────────────────────────────────┐
│ Checkout / prod    Time range    Region    Service filter│
├────────────┬─────────────┬─────────────┬────────────────┤
│ 5xx rate   │ p95 latency │ Traffic     │ SLO / burn     │  TẦNG 1
│ 3.5%  !    │ 1.8 s   !   │ 40 req/s    │ Cần chú ý      │
├──────────────────────────┬───────────────────────────────┤
│ Error rate & requests    │ Latency p50/p95 trend         │  TẦNG 2
│ + rollout annotations    │ + baseline / thresholds      │
├──────────────────────────┼───────────────────────────────┤
│ Top routes by failures   │ Dependencies / saturation     │  TẦNG 3
├──────────────────────────┴───────────────────────────────┤
│ Recent errors | Trace exemplars | Explore | Runbook     │  TẦNG 4
└──────────────────────────────────────────────────────────┘
```

Các con số là **dữ liệu ví dụ**. Bố cục không phải quy tắc bắt buộc 4 KPI/hàng. Nó minh họa cách tổ chức từ quyết định tới bằng chứng.

### 12.1. Vì sao traffic phải ở gần tỷ lệ lỗi?

3.5% error rate trên 10 requests và 3.5% trên 100.000 requests có độ tin cậy thống kê và tác động khác nhau. Người đọc cần thấy mẫu số/volume, không nhìn phần trăm đơn độc.

### 12.2. Vì sao phải có trend dưới Stat?

Stat cho biết trạng thái hiện tại, nhưng không trả lời liệu sự cố mới xuất hiện, đang hồi phục hay kéo dài. Time series ngay dưới giúp nhìn xu hướng và kiểm chứng kết luận từ số lớn.

### 12.3. Vì sao logs/traces không chiếm toàn màn đầu?

Dòng log và trace waterfall mang thông tin giàu chi tiết nhưng đòi hỏi đọc kỹ. Giữ **lối vào** nhìn thấy được (data links, exemplars, nút Explore) và đặt dữ liệu chi tiết trong panel/vùng drilldown thích hợp.

## 13. Triển khai bố cục trong Grafana: Custom và Auto grid

Các phiên bản Grafana hiện hành có hai lựa chọn **panel layout** chính:

| Layout | Cơ chế | Hợp khi |
| --- | --- | --- |
| **Custom** | Đặt kích thước/vị trí panel thủ công | Cần thứ bậc rõ rệt, panel chính to hơn panel phụ |
| **Auto grid** | Panel tự đổi kích thước và lấp grid đồng đều | Dashboard có nhiều panels tương tự, màn hình đa kích thước, nhu cầu responsive |

Theo tài liệu hiện hành, **Custom** là lựa chọn mặc định khi tạo dashboard mới; **Auto grid** hỗ trợ tự bố trí, không cho chỉnh riêng từng panel theo kiểu thủ công. Auto grid có các tham số như **Min column width** và **Max columns** (cấu hình tối đa 10 theo docs hiện hành).

Các tính năng có thể khác theo Grafana version. Nếu instance chỉ có bố cục grid cũ, hãy dùng khả năng sẵn có; đừng kỳ vọng UI Auto grid/tabs luôn xuất hiện.

### 13.1. Custom: nhấn mạnh bằng panel width/height

Trong mô hình JSON grid cổ điển của Grafana, `gridPos` có:

- `x`: vị trí cột bắt đầu.
- `y`: vị trí hàng bắt đầu.
- `w`: độ rộng theo lưới **24 cột**.
- `h`: chiều cao theo grid units.

Ví dụ minh họa cho bốn KPI hàng đầu trong schema grid cổ điển:

```json
[
  {"title":"5xx rate (5m)","type":"stat","gridPos":{"x":0, "y":0, "w":6, "h":5}},
  {"title":"p95 latency (5m)","type":"stat","gridPos":{"x":6, "y":0, "w":6, "h":5}},
  {"title":"Request rate","type":"stat","gridPos":{"x":12, "y":0, "w":6, "h":5}},
  {"title":"SLO status","type":"stat","gridPos":{"x":18, "y":0, "w":6, "h":5}}
]
```

Đây chỉ là **trích đoạn minh họa `gridPos`**, không phải dashboard JSON hoàn chỉnh có thể import trực tiếp. Dynamic dashboards/new schema có thể biểu diễn layout khác; ưu tiên thao tác qua UI hoặc schema đúng phiên bản.

### 13.2. Auto grid: tránh đo thứ bậc bằng kích thước đơn lẻ

Auto grid phù hợp với nhiều panels ngang hàng, nhưng các panel thường có kích thước đồng đều. Khi chọn nó, dùng **grouping, thứ tự panel, tên nhóm, màu có ngữ nghĩa và tách overview/diagnostics** để thể hiện ưu tiên. Đừng ép một layout tự động gánh nhiệm vụ mà nó không được thiết kế để làm.

### 13.3. Không kết luận “24 cột” cho mọi giao diện

24 cột là mô hình `gridPos`/Custom cổ điển. Auto grid theo tài liệu hiện hành có tham số số cột tối đa riêng; không áp công thức chia 24 cột cho Auto grid.

## 14. Chọn visualization theo kiểu câu hỏi

Thứ bậc thị giác chỉ hiệu quả nếu biểu đồ khớp loại dữ liệu.

| Câu hỏi | Visualization ưu tiên | Lý do |
| --- | --- | --- |
| Trạng thái hiện tại? | **Stat** | Giá trị quan trọng dễ đọc |
| Xu hướng tăng/giảm? | **Time series** | Thấy biến động, mốc thời gian và annotations |
| Thành phần nào lớn nhất? | **Bar chart** hoặc Table sắp xếp | So sánh danh mục |
| So sánh nhiều services/fields? | **Table** | Cần giữ hàng, cột và labels rõ |
| Trạng thái theo thời gian? | **State timeline / Status history** | Mã hóa khoảng thời gian trạng thái |
| Phân phối latency? | **Histogram / Heatmap** | Thấy hình dạng phân bố |
| Đọc thông điệp lỗi? | **Logs visualization** | Giữ log body/timestamp |
| Điều tra một request? | **Tempo trace view** | Xem waterfall/span |
| So với giới hạn cố định? | **Gauge / Bar gauge** | Hợp khi min/max có ý nghĩa |

### 14.1. Stat chỉ thể hiện một phép rút gọn

Một Stat trong Grafana có thể hiển thị Last/Last not null hoặc phép reduce khác. Một số liệu rất to dễ bị hiểu là “giá trị hiện tại” dù thực tế là Average trong 24 giờ. Hãy xác minh **query, reducer, time range và description**.

### 14.2. Gauge không phù hợp khi thiếu scale

Gauge cần min/max có nghĩa. Dùng Gauge cho request rate mà không có giới hạn capacity rõ sẽ tạo cảm giác “đầy 80%” không có cơ sở. Với metric chỉ có xu hướng, Time series có thể phù hợp hơn.

### 14.3. Pie chart không phải lựa chọn mặc định

Pie chart làm việc so sánh nhiều phần nhỏ kém thuận tiện; với top-N services hoặc routes, Bar chart/Table thường dễ đọc hơn. Khi nhiều danh mục, ưu tiên sắp xếp và giữ giá trị tuyệt đối bên cạnh tỷ lệ.

## 15. Vùng nổi bật cần có tín hiệu thật: SLI, SLO và tình trạng cảnh báo

Hàng ưu tiên cao nên dùng **chỉ số phản ánh chất lượng dịch vụ** thay vì chỉ metrics hạ tầng.

Ví dụ:

- Request success/error rate.
- Latency p95/p99 hoặc SLI latency theo định nghĩa dịch vụ.
- SLO attainment và error-budget burn nếu được tính đúng.
- Traffic volume để giải thích mẫu số và ảnh hưởng.
- Sự kiện deploy/incident đang diễn ra.

Một dashboard có thể hiển thị CPU, memory ở tầng chẩn đoán và chỉ đưa chúng lên tầng 1 khi đó thật sự là chỉ số giới hạn của workload.

### 15.1. Alert status khác threshold màu trong panel

Một Thresholds rule trong panel thay đổi **hiển thị**; nó không tự trở thành alert rule hay thông báo tới on-call. Ngược lại, một alert rule có thể đánh giá nhiều điều kiện, time windows, pending periods và labels khác.

Nếu dashboard hiển thị cảnh báo, hãy ghi rõ panel phản ánh **metric threshold**, **alert state** hay **SLO burn**, để không nhầm cơ chế.

### 15.2. SLO phải gắn với đúng cửa sổ và denominator

SLO 99.9% trong 30 ngày khác tỷ lệ thành công 5 phút. Không dùng một Stat 30 ngày để che một outage đang diễn ra. Nếu đưa cả hai lên hàng đầu, đặt title/window rõ.

## 16. Ví dụ PromQL cho các panel ưu tiên

Giả sử Prometheus có counter `http_requests_total` với labels `service` và `status`; Histogram classic có `http_request_duration_seconds_bucket`. Những tên metric/label là **ví dụ lab**, phải thay theo instrumentation thực tế.

### 16.1. Request rate (requests/second)

```promql
sum(
  rate(http_requests_total{service="checkout"}[5m])
)
```

Đây là rate, không phải tổng request trong 5 phút. Đặt unit theo requests/sec và hiển thị như Stat hoặc Time series.

### 16.2. Tỷ lệ HTTP 5xx

```promql
sum(
  rate(http_requests_total{service="checkout",status=~"5.."}[5m])
)
/
clamp_min(
  sum(rate(http_requests_total{service="checkout"}[5m])),
  1e-9
)
```

Kết quả theo thang 0–1. Với unit Percent (0.0–1.0), giá trị 0.035 hiển thị thành 3.5%. `clamp_min` tránh chia cho 0 về mặt số học nhưng có thể khiến thời gian **không có traffic** hiển thị 0%, dễ bị hiểu sai. Trong vận hành thật, cần điều kiện **minimum traffic/No data** riêng; không coi mẫu số gần 0 là trạng thái khỏe.

### 16.3. p95 latency

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{service="checkout"}[5m])
  )
)
```

Truy vấn minh họa histogram cổ điển; **native histogram** có cú pháp khác. Kết quả bằng giây, không tự động là milliseconds. Histogram quantile ước lượng có sai số tùy buckets/phân phối; không diễn giải như phép đo chính xác từng request.

### 16.4. So sánh thời gian nhất quán

Nếu Stat sử dụng 5m rate còn Time series dùng rate interval khác, người xem có thể thấy hai giá trị không khớp. Ghi rõ cách tính và dùng cửa sổ nhất quán cho cùng câu hỏi, trừ khi chủ động so short/long windows.

## 17. Thiết kế các panel xu hướng bên dưới

Tầng 2 nên giúp đọc biến động:

- Cùng một trục thời gian cho error rate/latency/traffic.
- Dấu mốc deploy, incident hoặc feature flag qua annotations khi có nguồn dữ liệu.
- Threshold lines/regions phù hợp để dễ thấy vượt ngưỡng.
- Legend không chiếm hết diện tích biểu đồ.
- Tên series ngắn, tránh lặp nhãn đã có ở panel title.
- Tránh số lượng series quá lớn làm đồ thị rối; dùng top-N hoặc variables có kiểm soát.

### 17.1. Khi nào dùng hai trục Y?

Hai trục Y có thể làm người xem tưởng hai đường tương quan chặt hơn thực tế vì scale độc lập. Ưu tiên **hai panel cạnh nhau** khi units khác nhau (ms với req/s), trừ khi có lý do rõ ràng để gộp và labels/trục được giải thích đầy đủ.

### 17.2. Baseline và so sánh

Nếu có dữ liệu phù hợp, so “5m hiện tại” với “cùng giờ hôm qua/tuần trước” để xác định bất thường theo mùa. Không đánh đồng so sánh màu/đường nếu time offsets hoặc query windows khác nhau mà không ghi chú.

### 17.3. Annotation là ngữ cảnh, không phải nguyên nhân đã chứng minh

Deploy annotation gần thời điểm 5xx tăng có thể là đầu mối hữu ích; cần đối chiếu logs/traces và thay đổi khác trước khi kết luận deploy gây lỗi.

## 18. Dùng Table để ưu tiên đối tượng cần điều tra

Bảng “Top routes có lỗi” phù hợp khi cần so sánh nhiều endpoint, nhưng phải sắp xếp theo câu hỏi.

| Route | 5xx rate (5m) | Tổng request (5m) | p95 (ms) | Hành động |
| --- | ---: | ---: | ---: | --- |
| `/payment` | 8.2% | 2,400 | 2,100 | Mở logs/traces |
| `/cart` | 1.1% | 3,800 | 310 | Theo dõi |
| `/health` | 0% | 600 | 25 | Không ưu tiên |

Dữ liệu minh họa; bảng thực tế phải dựa trên query cùng time window và units.

### 18.1. Tô nổi có chọn lọc

Trong Grafana Table, có thể dùng colored text/background, value mappings hoặc field overrides cho **cột cần chú ý**, thay vì tô cả bảng thành ô màu. Giữ các cột ID/route đọc được.

### 18.2. Đừng xếp hạng chỉ theo phần trăm khi sample nhỏ

Một route có 1 lỗi trong 1 request (100%) không nhất thiết tác động hơn route có 800 lỗi trong 10.000 requests (8%). Kết hợp tỷ lệ với **count/volume**, và áp minimum sample khi ranking.

### 18.3. Mỗi hàng cần đường hành động

Nếu mục tiêu là điều tra route, bổ sung data links tới dashboard route-specific/Explore. Nếu có trace ID từng dòng, link tới Tempo; nếu bảng đã Group by nhiều requests, không giả vờ cả group có một trace ID duy nhất.

## 19. Màu và value mappings cho trạng thái

Grafana hỗ trợ **Value mappings** để biến giá trị/range/special values thành text và có thể gắn màu, tùy visualization.

Ví dụ mapping logic:

| Dữ liệu | Nhãn | Cách diễn đạt |
| --- | --- | --- |
| `up=1` | “Đang phản hồi” | Có điều kiện: endpoint probe |
| `up=0` | “Không phản hồi” | Cần xem agent/probe |
| `null` / No data | “Chưa có dữ liệu” | Không biến thành “Khỏe” |
| SLO burn vượt ngưỡng | “Cần điều tra” | Thêm ngưỡng/window |
| SLO đạt mục tiêu | “Trong mục tiêu” | Phân biệt 5m vs 30d |

Một trạng thái `up=1` chỉ xác nhận probe thành công theo định nghĩa metric, không chứng minh toàn bộ hành trình người dùng hoạt động.

### 19.1. Dùng special value rõ ràng

Grafana hỗ trợ mapping cho các giá trị đặc biệt (như Null/NaN) trong nhiều visualization. Hãy chủ động xác định chúng được biểu diễn thế nào, để mất kết nối data source không bị tô như trạng thái tốt.

### 19.2. Background đỏ có thể quá áp đảo

Tô toàn bộ nền Stat đỏ thích hợp với một cảnh báo rất quan trọng, nhưng nếu nhiều ô đỏ cùng lúc, dashboard trở nên khó đọc. Cân nhắc tô value/text/threshold line và dùng lời nhắc rõ; tránh tất cả panels đều sử dụng nền màu bão hòa cao.

## 20. Variables, filters và thứ bậc ngữ cảnh

Variables giúp cùng một dashboard dùng cho nhiều environments, regions, services, nhưng cũng có thể làm **thứ bậc mất ý nghĩa** khi filter đổi.

### 20.1. Nhóm điều khiển trên cùng

Ưu tiên thứ tự biến theo phạm vi điều tra:

1. Environment.
2. Region/cluster/tenant (nếu có quyền và cần).
3. Service hoặc namespace.
4. Route/instance khi drilldown.

Không đưa hàng chục biến ngang hàng khiến người dùng phải hiểu hệ thống trước khi thấy tình trạng.

### 20.2. Làm rõ trường hợp All

Chọn `All` cho service có thể tạo một tổng hợp khác hoàn toàn so với một service cụ thể. Title/description cần phản ánh phạm vi; không giữ nhãn “Checkout error rate” khi thực chất đang tổng hợp tất cả services.

### 20.3. Section-level variables

Grafana phiên bản có dashboard groupings hỗ trợ variables/filters cho sections. Có thể dùng để giữ tab “Database” có biến instance khác với tab “API”. Nhưng time range toàn dashboard vẫn là ngữ cảnh chung; người đọc cần biết panel nào đang dùng filter nào.

### 20.4. Repeating panels

Repeat theo variable có thể nhân số panel rất nhanh, nhất là Multi-value/All. Hãy kiểm tra khi có 1, 3 và nhiều lựa chọn; nếu vượt khả năng quét, chuyển sang top-N table hoặc grouped views. Đừng để 50 biểu đồ bé xíu cùng cạnh tranh với hàng KPI.

## 21. Drilldown phải nằm trong kiến trúc thứ bậc

Dashboard overview không nên chứa mọi logs/traces chi tiết. Thay vào đó, người xem cần đường đi rõ:

```mermaid
flowchart TD
    A["Tầng 1: KPI bất thường"] --> B["Tầng 2: Trend & thời điểm"]
    B --> C["Tầng 3: Route / service / dependency"]
    C --> D["Explore Loki: logs"]
    C --> E["Tempo: trace / span"]
    C --> F["Runbook / incident context"]
    D --> E
    E --> D
```

### 21.1. Panel links và data links

Dùng **panel links** để mở dashboard, runbook hoặc tài liệu cùng nhóm; dùng **data links** khi liên kết cần mang context của một series/field/giá trị, chẳng hạn route, instance hoặc trace ID.

Link cần:

- Tên hành động rõ (“Mở logs checkout”), không chỉ “Details”.
- Truyền time range phù hợp.
- Truyền biến service/environment hoặc ID chính xác.
- Dùng URL encoding/phương pháp liên kết do Grafana hỗ trợ.
- Không nhúng token hoặc dữ liệu nhạy cảm vào URL.

### 21.2. Logs ↔ traces

Với Loki, Derived fields có thể tạo link từ log có trace ID tới Tempo. Với Tempo, Trace to logs mở log liên quan từ span. Nếu cấu hình chưa có, đừng thiết kế một nút “Mở trace” như thể chức năng đã hoạt động.

### 21.3. Không để chỉ báo nguy cấp thiếu đường ra

KPI đỏ mà không có link/runbook/chi tiết có thể tạo cảm giác khẩn cấp nhưng không giúp người trực giải quyết. Ít nhất phải có một đường mở trend và một đường tới bằng chứng.

## 22. Trạng thái No data, lỗi truy vấn và freshness

Không có dữ liệu không đồng nghĩa chỉ số bằng 0. Trước khi dùng màu xanh hay nhãn “OK”, phân biệt:

| Tình huống | Cách thể hiện đúng hơn |
| --- | --- |
| 0 lỗi với đủ traffic và query hợp lệ | “0% 5xx” kèm traffic |
| Không có request trong window | “Không có traffic” hoặc trạng thái riêng |
| Query trả No data | “No data” có ngữ cảnh |
| Data source timeout | Thông báo query error, không dùng giá trị cũ |
| Metric chỉ cập nhật chậm | Ghi freshness/last sample nếu quan trọng |
| Trace không được sample | “Không tìm thấy trace” không suy request không tồn tại |

### 22.1. Không dùng Last not null để che stale data

Last not null hữu ích khi dữ liệu thưa; nhưng có thể giữ giá trị cũ và làm dashboard trông khỏe dù nguồn ngừng gửi. Với KPI quan trọng, kiểm tra độ mới của mẫu hoặc tạo panel thông báo telemetry health.

### 22.2. Ưu tiên tín hiệu thiếu dữ liệu khi nguy hiểm

Nếu SLO không đánh giá được vì không có metrics, hãy hiển thị một trạng thái riêng ở tầng 1. Không đặt lỗi collector trong bảng chẩn đoán sâu đến mức người trực tin rằng dịch vụ khỏe.

## 23. Khả năng tiếp cận: màu, chữ, tương phản và thao tác

Một dashboard có thể đẹp trên máy người thiết kế nhưng khó đọc trong môi trường trực ca, màn hình lớn, ánh sáng thay đổi hoặc với người giảm thị lực.

Nguyên tắc:

- Thêm nhãn chữ/ngưỡng/ký hiệu cạnh màu trạng thái.
- Không dùng cặp đỏ/xanh là cách phân biệt duy nhất.
- Kiểm tra legend/axis/tooltip ở nền sáng và tối.
- Tránh font và labels quá nhỏ trong panel hẹp.
- Giữ đủ khoảng cách để click/hover và đọc data links.
- Khi cần thao tác bằng bàn phím, kiểm tra tính khả dụng theo phiên bản Grafana/plugin đang chạy.
- Không đưa thông tin quan trọng chỉ vào tooltip mà không có đường truy cập rõ.

### 23.1. Contrast theo WCAG

WCAG 2.2 Level AA có tiêu chí tương phản tối thiểu **4.5:1 cho chữ thông thường**, **3:1 cho chữ lớn** (với các ngoại lệ được tiêu chuẩn quy định). Đây là tiêu chí cho tương phản chữ/nền; nội dung đồ họa và thành phần UI có tiêu chí khác.

Không tuyên bố một dashboard tự động “đạt WCAG” chỉ vì dùng palette mặc định. Cần kiểm tra contrast của giao diện được triển khai, gồm theme, overrides và các plugin.

### 23.2. Dùng sắc độ và đường nét

Khi nhiều series có màu gần nhau, thêm line styles/labels, tách panels hoặc giảm số series. Đừng mặc định người xem sẽ phân biệt 12 đường chỉ bằng 12 màu.

## 24. Responsive và cách nhìn trên nhiều kích thước

Bố cục Custom đem lại kiểm soát cao nhưng có thể khó đọc trên màn hình nhỏ. Auto grid tự thích ứng tốt hơn với việc đổi viewport nhưng khó nhấn mạnh một panel qua kích thước đơn lẻ.

Kiểm tra ít nhất:

- Màn hình desktop vận hành.
- Laptop 13–14 inch.
- Viewport hẹp hoặc browser zoom 125–200%.
- Chế độ dark/light nếu nhóm dùng cả hai.
- Màn hình lớn/TV nếu có wallboard.

### 24.1. Không chỉ xem screenshot

Sử dụng dashboard thực để thử hover, tooltip, filter, panel links, scroll, groupings và drilldowns. Một ảnh tĩnh có thể trông cân đối nhưng tương tác lại khó tìm.

### 24.2. Thứ bậc khi panel wrap

Khi các panel xuống dòng hoặc chuyển thành một cột, thứ tự DOM/render có thể khác bố cục desktop. Kiểm tra rằng “Tình trạng → Xu hướng → Chẩn đoán” vẫn là trình tự hữu ích.

### 24.3. Wallboard khác dashboard điều tra

Wallboard ưu tiên ít panel, chỉ số lớn, ngưỡng rõ và không cần thao tác. Dashboard điều tra cho phép nhiều chi tiết và link. Không dùng cùng bố cục cho hai bối cảnh mà không thử trên thiết bị đích.

## 25. Quy trình thiết kế dashboard theo từng bước

Một quy trình từ nội dung tới giao diện:

1. **Viết quyết định:** người trực cần phát hiện gì và hành động ra sao?
2. **Lập inventory:** liệt kê metrics/logs/traces và mức tin cậy nguồn.
3. **Xếp tầng:** tình trạng, xu hướng/phạm vi, giả thuyết, bằng chứng.
4. **Chọn 3–5 câu hỏi ưu tiên:** không dùng số KPI cố định cho mọi hệ thống.
5. **Phác thảo wireframe:** vị trí, nhóm và cỡ tương đối.
6. **Chọn visualization:** Stat/Time series/Table/Logs theo nhiệm vụ.
7. **Thiết lập query chuẩn:** unit, reduction, time range, filters, denominator.
8. **Thiết lập style:** ngưỡng đúng ngữ nghĩa, palette ổn định, titles.
9. **Thêm links:** từ biểu đồ nổi bật tới Explore, Loki, Tempo, runbook.
10. **Thử edge cases:** No data, zero traffic, many variables, stale, permission denied.
11. **Quan sát người dùng:** có thấy vấn đề và mở bằng chứng nhanh không?
12. **Lưu/phát hành:** đánh dấu version, provision nếu hệ thống quản lý as-code.

### 25.1. Thực hiện trên Grafana

Trong dashboard:

1. Mở hoặc tạo dashboard, chọn **Edit**.
2. Chọn **Custom** nếu muốn kiểm soát kích thước/vị trí, hoặc **Auto grid** nếu ưu tiên thích ứng và nhiều panels đồng mức.
3. Sắp các panel tầng 1 lên đầu, điều chỉnh width/height hoặc thứ tự.
4. Thêm **Rows/Tabs** để nhóm tầng 2–4 khi version hỗ trợ.
5. Với từng panel, mở **Edit visualization / Panel editor**; chỉnh Title, Description, Standard options, Thresholds, Value mappings hoặc Overrides tùy visualization.
6. Thêm panel/data links hoặc dashboard links.
7. Lưu dashboard, thoát Edit, thử bằng tài khoản có quyền Viewer.

Tên nút/vị trí có thể thay đổi theo Grafana release. Người học cần đối chiếu docs của instance thực tế.

## 26. Ví dụ cải tổ: từ dashboard lộn xộn sang dashboard ưu tiên

### 26.1. Trước khi cải tổ

- 18 panels bằng nhau.
- Hàng đầu là CPU, memory, node network.
- Error rate ở hàng 4, p95 latency ở hàng 5.
- Mọi series có màu ngẫu nhiên.
- Không có annotations/deploy links.
- Một `null` được map thành “0”.
- Title `service latency` không ghi percentile hoặc unit.
- Mọi service được chọn `All` tạo nhiều rows lặp.

Hệ quả: người trực nhìn thấy hạ tầng trước khi nhìn tác động người dùng; không biết giá trị “0” là bình thường hay mất dữ liệu.

### 26.2. Sau khi cải tổ

- Hàng đầu: checkout 5xx, p95, throughput, SLO status (các chỉ số được chọn vì mục tiêu trực ca).
- Hàng thứ hai: xu hướng lỗi và latency cùng mốc deploy.
- Hàng thứ ba: top affected routes, dependency health, saturation.
- Hàng cuối hoặc tab chi tiết: logs/traces, runbooks.
- Colors thể hiện ngưỡng có giải thích.
- No data khác 0.
- Variables service/environment rõ và có giới hạn repeat.
- Các panel chính có đường drilldown.

### 26.3. Kiểm chứng cải thiện

Đặt tác vụ cho 2–3 người không tham gia thiết kế: “Tìm xem checkout có lỗi không, xác định route bị ảnh hưởng và mở một log/trace liên quan”. Ghi:

- Thời gian tìm thấy KPI.
- Số lần cuộn/click không cần thiết.
- Có hiểu đúng time window/denominator không.
- Có đi được tới bằng chứng không.
- Có nhầm No data với trạng thái tốt không.

Các con số đo được trong thử nghiệm nội bộ quan trọng hơn một đánh giá “đẹp mắt” chủ quan.

## 27. Bài thực hành A — Xếp hạng panel từ nhiệm vụ người trực

**Mục tiêu:** phân cấp thông tin trước khi mở editor.

Cho danh sách: error rate, p95 latency, request rate, CPU, memory, DB connections, queue depth, top routes, error logs, trace links, deployments, 30-day SLO.

1. Viết mục tiêu dashboard: “Phát hiện checkout suy giảm và tìm nguyên nhân trong ca trực”.
2. Chấm từng thông tin theo tác động, khẩn cấp và khả năng hành động (0–2).
3. Chọn tối đa 4 chỉ báo tầng 1; giải thích vì sao chọn.
4. Gộp các thông tin còn lại vào tầng 2/3/4.
5. Trình bày wireframe và một câu mô tả cho mỗi nhóm.

**Tiêu chí đạt:** nhóm tầng 1 giải quyết được câu hỏi tác động người dùng; không ưu tiên CPU chỉ vì dữ liệu có sẵn.

## 28. Bài thực hành B — Xây hàng tình trạng và trends

**Mục tiêu:** tạo thứ bậc với Stat và Time series.

Dùng các metric lab ở mục 16 hoặc metric thực tương đương.

1. Tạo dashboard `Checkout Overview` cho staging.
2. Thêm ba Stat: tỷ lệ HTTP 5xx, p95 latency, request rate.
3. Ghi rõ title/window/unit/reducer.
4. Thêm hai Time series bên dưới: error rate + volume, latency p50/p95.
5. Đặt thresholds phù hợp, chú thích rằng values chỉ là ngưỡng lab.
6. Thử time range 15m, 1h, 6h; xem các KPI có bị hiểu sai không.
7. Thử 0 traffic và No data (nếu lab có cách mô phỏng an toàn).

**Tiêu chí đạt:** tìm được lỗi/latency trước, sau đó xem được trend mà không kéo qua panel hạ tầng.

## 29. Bài thực hành C — Đặt cạnh nhau thông tin có quan hệ

**Mục tiêu:** nhóm panel theo câu hỏi thay vì theo loại metric.

1. Đặt request rate sát error rate và giải thích cách đọc denominator.
2. Đặt latency trend gần deployment annotations.
3. Đặt dependency saturation gần route failures.
4. Đặt links Explore/Loki/Tempo ở nơi có thể tìm từ panel bất thường.
5. Mời một người khác đọc dashboard và giải thích thứ tự họ quan sát.

**Tiêu chí đạt:** người dùng tìm được quan hệ hữu ích nhưng không nhầm tương quan với nguyên nhân.

## 30. Bài thực hành D — Thiết kế màu và states có ngữ nghĩa

**Mục tiêu:** không để màu đỏ/xanh che mất ý nghĩa.

1. Dùng Stat error ratio với thresholds lab rõ.
2. Thêm Description ghi thang 0–1 và mức ngưỡng.
3. Thử Error rate dưới/trên ngưỡng.
4. Thêm Value mapping cho No data/Null khi visualization hỗ trợ.
5. Chuyển theme sáng/tối; kiểm tra chữ/legend.
6. Nhờ một người đọc chỉ dựa trên nhãn/giá trị, không xem màu.

**Tiêu chí đạt:** phân biệt được “Bình thường”, “Cần chú ý”, “Vi phạm” và “Không có dữ liệu” bằng nhiều tín hiệu.

## 31. Bài thực hành E — Custom so với Auto grid

**Mục tiêu:** chọn layout có lý do.

1. Tạo hai bản thử nghiệm dashboard với cùng 8 panels.
2. Ở Custom, phân kích thước để tầng 1 nổi bật và trends đủ rộng.
3. Ở Auto grid, dùng thứ tự panel/rows/tabs để giữ tầng thông tin.
4. Thử desktop, laptop và viewport hẹp.
5. Ghi ưu/nhược: thứ bậc, độ ổn định, dễ bảo trì, responsive.
6. Chọn một layout phù hợp nhóm người dùng.

**Tiêu chí đạt:** không tuyên bố một layout luôn tốt hơn; lựa chọn dựa trên tác vụ và thiết bị.

## 32. Bài thực hành F — Drilldown từ sự cố tới logs và traces

**Mục tiêu:** đi từ chỉ báo tầng 1 tới bằng chứng.

1. Chọn 5xx Stat hoặc route error Table.
2. Thêm panel/data link tới dashboard chi tiết hoặc Explore Loki theo service/time.
3. Nếu logs có trace ID, dùng Loki Derived fields để mở Tempo.
4. Từ Tempo span, thử Trace to logs nếu cấu hình đã tồn tại.
5. Xác minh ID, service, environment và time range không bị mất khi điều hướng.
6. Thử tài khoản Viewer để xác minh RBAC.

**Tiêu chí đạt:** người trực mở được một log/trace tương ứng, không chỉ nhìn thấy nút link.

## 33. Bài thực hành G — Tác vụ thử nghiệm với người dùng

**Mục tiêu:** đo thứ bậc thay vì chỉ đánh giá thẩm mỹ.

Cung cấp một tình huống: 5xx tăng sau deploy, p95 tăng, DB CPU bình thường nhưng payment dependency có timeout.

Yêu cầu người thử:

1. Xác định dịch vụ có đang bị ảnh hưởng không.
2. Cho biết dấu hiệu bắt đầu khoảng thời gian nào.
3. Tìm route hoặc dependency cần điều tra trước.
4. Mở log hoặc trace phù hợp.
5. Nêu một giới hạn của bằng chứng hiện có.

Quan sát thời gian, số lần click và lỗi đọc số liệu. Sau thử nghiệm, sửa **tối đa 3 vấn đề lớn nhất** trước; không thay toàn bộ màu sắc nếu lỗi chính là thiếu title hoặc sai query.

**Tiêu chí đạt:** người thử hoàn tất được chuỗi quyết định mà không cần tác giả giải thích trực tiếp.

## 34. Troubleshooting: vì sao thứ bậc không có tác dụng?

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| KPI quan trọng ở dưới cùng | Thứ tự theo lịch sử thêm panel | Xếp theo tác vụ, kéo KPI lên đầu |
| Tất cả panels nổi như nhau | Kích thước/màu đồng nhất không chủ đích | Nhóm tầng, tăng khác biệt có chọn lọc |
| Dashboard quá nhiều màu | Palette dùng làm trang trí | Giữ màu trạng thái và series ổn định |
| Nhìn đỏ khắp nơi | Thresholds tùy tiện/nền bão hòa | Kiểm tra ngưỡng, giảm nền màu |
| Error rate nhỏ nhưng gây hiểu sai | Ít request/mẫu số nhỏ | Hiển thị volume/giới hạn đánh giá |
| Số 0 nhưng hệ thống không gửi metrics | No data bị map thành 0 | Phân biệt No data, zero traffic và 0 lỗi |
| KPI đẹp nhưng không có xu hướng | Chỉ dùng Stat | Thêm Time series ngay dưới |
| Panel quá hẹp, legend cắt | Sắp grid chưa hợp lý | Tăng width, giảm series hoặc dùng Table |
| Trends không cùng khoảng thời gian | Time range/query windows khác | Ghi rõ window, đồng nhất khi so sánh |
| Màu service đổi mỗi lần | Palette theo thứ tự series | Dùng color by series name/override |
| Value mapping làm mất unit | Mapping thay text/format | Kiểm tra giá trị hiển thị và description |
| Gauge cho giá trị không có scale | Min/max vô nghĩa | Đổi Time series/Stat |
| Row đầu có hàng chục panels | Repeat All/Multi-value | Giảm repeat, dùng top-N hoặc tabs |
| Panel quan trọng bị ẩn | Collapsed row/tab không rõ | Đưa tổng hợp lên overview |
| Filter khác nhau giữa sections | Section-level scope không rõ | Hiển thị ngữ cảnh và giải thích scope |
| Dashboard đẹp desktop, hỏng mobile | Layout Custom/hẹp | Kiểm tra viewport, thử Auto grid |
| Link mở sai service | Không truyền variable đúng | Kiểm tra URL/data link scope |
| Link không mở được logs | Loki datasource/quyền thiếu | Kiểm tra datasource và RBAC |
| Trace link có nhưng không tìm ID | Sampling/retention/mapping sai | Kiểm tra Derived fields/Tempo |
| Panel chậm, người xem bỏ qua | Query quá rộng/nhiều series | Tối ưu query, limit/reduce data |
| Chỉ dùng màu để truyền nghĩa | Thiếu text/label/threshold | Bổ sung dấu hiệu phi màu sắc |
| Dashboard bị thay đổi sau provisioning | Source JSON/YAML ghi đè | Sửa nguồn quản lý, test reload |

## 35. Checklist trước khi phát hành dashboard

1. Dashboard có mô tả đối tượng sử dụng và mục tiêu?
2. Người trực nhìn thấy tác động người dùng trong phần đầu?
3. Tầng 1 dùng SLI/SLO phù hợp thay vì chỉ CPU/memory?
4. Thứ tự nhóm trả lời Tình trạng → Xu hướng → Phạm vi → Bằng chứng?
5. Mỗi panel lớn có lý do ưu tiên?
6. Các panels có quan hệ được đặt gần nhau?
7. Stat có trend tương ứng khi cần?
8. Title nêu đủ metric, service/window?
9. Description giải thích phép tính và caveats?
10. Unit, precision, reducer và query window đúng?
11. Thresholds bám theo ngưỡng vận hành đã xác định?
12. Màu không phải tín hiệu duy nhất?
13. Màu series ổn định khi query reorder?
14. No data không được coi là 0 hoặc Healthy?
15. Traffic/denominator xuất hiện gần error ratio?
16. Các charts có trục/legend dễ đọc?
17. Table có sort, volume và actionable links?
18. Deploy annotations không bị diễn giải như causal proof?
19. Variables và chọn All có cập nhật đúng scope?
20. Repeating panels không làm chìm ưu tiên?
21. Rows/tabs/collapsed state không giấu chỉ báo quan trọng?
22. Custom/Auto grid phù hợp thiết bị?
23. Đã thử dark/light, viewport hẹp, zoom?
24. Text contrast được kiểm tra?
25. Panel/data links giữ service/environment/time range?
26. Logs/trace links hoạt động và không lộ thông tin nhạy cảm?
27. Viewer có đúng quyền đọc data sources?
28. Dashboard đã được kiểm tra khi query error/stale/No data?
29. Các thay đổi đã được lưu đúng provisioning/source?
30. Người dùng độc lập đã thử một chuỗi điều tra hoàn chỉnh?

## 36. Câu hỏi tự kiểm tra

**1.** Thứ bậc thị giác là gì?

*Đáp án:* Cách sắp xếp vị trí, kích thước, nhóm, tương phản, màu và nhãn để người xem nhận ra thông tin theo mức quan trọng đối với nhiệm vụ.

**2.** Vì sao không đặt CPU ở hàng đầu mọi dashboard?

*Đáp án:* CPU không luôn phản ánh tác động người dùng; chọn metric dựa trên SLI/SLO và hành động cần thực hiện.

**3.** Bốn tầng thông tin gợi ý là gì?

*Đáp án:* Tình trạng → Xu hướng/phạm vi → Nguyên nhân khả dĩ → Bằng chứng/drilldown.

**4.** Tại sao Stat error rate nên ở gần request rate?

*Đáp án:* Vì error rate cần mẫu số/traffic để diễn giải mức tin cậy và tác động.

**5.** Custom và Auto grid khác nhau điểm nào?

*Đáp án:* Custom cho đặt kích thước/vị trí riêng; Auto grid tự sắp và resize panels theo quy tắc layout.

**6.** “24 cột” áp dụng cho đâu?

*Đáp án:* Mô hình `gridPos`/Custom cổ điển; không dùng như quy tắc chung cho Auto grid.

**7.** Một threshold đỏ có tự tạo alert không?

*Đáp án:* Không. Thresholds thay đổi cách hiển thị; alerting cần rule/notification policy riêng.

**8.** Nếu rate trả về 0.035 và unit là Percent (0.0–1.0), panel hiển thị khoảng bao nhiêu?

*Đáp án:* 3.5%.

**9.** “No data” có đồng nghĩa 0 lỗi không?

*Đáp án:* Không. Phải phân biệt không có traffic, thiếu telemetry, query error và số lỗi 0 với dữ liệu hợp lệ.

**10.** Vì sao không cộng hết duration của mọi spans để ra request latency?

*Đáp án:* Các spans có thể lồng nhau/song song, gây đếm trùng. Trong bài này, drilldown sang Tempo dùng để kiểm tra cấu trúc thời gian thực tế.

**11.** Làm thế nào để người mù màu nhận biết trạng thái?

*Đáp án:* Kết hợp chữ/số, nhãn và đường/biểu tượng ngưỡng, không dùng màu đơn độc.

**12.** Vì sao panel rất to chưa chắc là panel quan trọng?

*Đáp án:* Kích thước chỉ là tín hiệu thị giác; ưu tiên phải dựa vào tác động, khẩn cấp và khả năng hành động.

## 37. Tài liệu tham khảo và giới hạn phiên bản

Các tính năng giao diện Grafana thay đổi theo phiên bản. Đối chiếu instance thực tế trước khi áp dụng:

- [Grafana — Create dashboards](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard/): bố cục Custom/Auto grid và thao tác tạo dashboard.
- [Grafana — Dashboard panel groupings](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard/dashboard-groupings/): rows/tabs, groupings, section-level variables và filters.
- [Grafana — Configure panel options](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-panel-options/): Title, Description, subtitle và panel links.
- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-standard-options/): display name, units, decimals, color schemes.
- [Grafana — Configure thresholds](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-thresholds/): threshold modes, colors, lines/regions, hỗ trợ theo panel type.
- [Grafana — Configure value mappings](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-value-mappings/): hiển thị giá trị/range/special values dưới dạng dễ đọc.
- [Grafana — Visualizations](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/): chọn Stat, Time series, Table, Gauge, Histogram.
- [Grafana — Dashboard JSON model](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/view-dashboard-json-model/): `gridPos` và mô hình 24 cột ở JSON cổ điển.
- [Grafana — Dashboard best practices](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/best-practices/): tránh dashboard sprawl, dùng links và giữ dashboard phù hợp mục tiêu.
- [W3C — WCAG 2.2, Contrast Minimum](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum): kiểm tra tương phản chữ/nền.

Tên metrics, labels, SLO và ngưỡng trong bài là ví dụ huấn luyện. Với hệ thống thực phải kiểm chứng query, policy, schema dữ liệu và quyền truy cập trước khi đưa vào production.

## 38. Tổng kết

Tạo thứ bậc thị giác trong Grafana là **thiết kế đường đi của quyết định**, không chỉ căn chỉnh panel cho đẹp. Bắt đầu từ người xem và câu hỏi vận hành, chọn tầng ưu tiên theo tác động/khẩn cấp/hành động, rồi áp dụng vị trí, kích thước, tương phản, chữ, khoảng trắng và nhóm để dẫn từ **tình trạng → xu hướng → phạm vi → bằng chứng**.

Hàng nổi bật cần có các chỉ số tin cậy với units, time windows, denominator và thresholds được giải thích. Panel lớn không thay phép tính đúng; màu đỏ không thay alert policy; No data không thay số 0. Dùng Custom khi cần điều khiển thứ bậc qua kích thước, Auto grid khi cần sự linh hoạt, rows/tabs để tổ chức tầng nội dung và variables để giữ ngữ cảnh. Các links tới Loki, Tempo và Explore phải giúp người trực kiểm chứng giả thuyết thay vì chỉ mở thêm biểu đồ.

Một dashboard thành công khi người trực **nhận ra điều quan trọng trước, hiểu vì sao nó quan trọng và biết mở bằng chứng nào tiếp theo**, ngay cả khi dữ liệu thiếu, màn hình hẹp hoặc ca trực đang bận rộn.
