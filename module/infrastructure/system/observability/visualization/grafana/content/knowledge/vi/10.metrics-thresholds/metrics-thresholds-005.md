# Dùng Gauge và Bar gauge khi có khoảng giá trị tham chiếu trong Grafana

## 1. Mục tiêu: biến một con số thành mức độ so với chuẩn

Trong Grafana, **Gauge** và **Bar gauge** giúp người vận hành không chỉ đọc một giá trị, mà còn đánh giá giá trị ấy đang **ở đâu trong một thang tham chiếu có ý nghĩa**. Ví dụ: hàng đợi đang sử dụng 82% sức chứa, dung lượng lưu trữ còn 12%, hoặc tỷ lệ lỗi HTTP đang cao hơn giới hạn nhóm vận hành chấp nhận.

Đây là chủ đề của chương **Chỉ số và ngưỡng** thuộc mô-đun `OBSERVABILITY_VISUALIZATION_GRAFANA`: thiết kế dashboard để truy vấn metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; dùng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố. Gauge và Bar gauge thường là lớp **tóm tắt trạng thái**, kết hợp với Time series để xem lịch sử và Logs/Trace view để tìm nguyên nhân.

Sau bài học, người học có thể:

1. Nhận diện chỉ số có **giới hạn dưới, giới hạn trên hoặc vùng giá trị tham chiếu** đáng tin cậy.
2. Phân biệt **Gauge** với **Bar gauge**, **Stat**, **Time series** và các biểu đồ khác.
3. Chuẩn hóa công thức, đơn vị, khoảng min/max, ngưỡng màu và chiều tốt/xấu.
4. Chọn phép **Reduce** hoặc Instant query để biểu diễn đúng một giá trị đại diện.
5. Tránh nhầm lẫn giá trị 0 với **No data**, giá trị cũ với hiện tại, và màu ngưỡng với alert thực sự.
6. Thiết kế một dashboard có thể drilldown từ Gauge/Bar gauge sang metrics, logs và traces.

> **Nguyên tắc cốt lõi:** Trước khi đặt một giá trị lên Gauge, hãy trả lời: **giá trị này đo gì, đơn vị là gì, min/max từ đâu, tăng lên là tốt hay xấu, ngưỡng màu dựa vào tiêu chuẩn nào, và giá trị thuộc thời điểm/cửa sổ nào?** Nếu không trả lời được, dùng Stat/Table/Time series có thể trung thực hơn.

## 2. Gauge và Bar gauge có gì khác nhau?

### 2.1. Gauge: một vài chỉ số trọng tâm so với thang đo

**Gauge** thường trình bày giá trị bằng cung tròn hoặc thang đo có điểm bắt đầu, điểm kết thúc và màu thể hiện vùng ngưỡng. Nó phù hợp khi người xem cần nhận diện nhanh một vài KPI: tỷ lệ sử dụng queue, tỷ lệ lỗi, dung lượng còn lại, mức đầy bộ nhớ hoặc một chỉ số bão hòa có thang đo rõ.

Ví dụ, một queue có **82 công việc đang chờ trên sức chứa 100 công việc** có mức sử dụng là 82%. Nếu tổ chức định nghĩa dưới 60% là bình thường, 60–85% là cần chú ý và từ 85% là nguy cơ quá tải, Gauge giúp xác định 82% đang ở gần ranh giới nguy cơ.

### 2.2. Bar gauge: so sánh nhiều đối tượng trên cùng thang tham chiếu

**Bar gauge** dùng các thanh thể hiện từng giá trị trong một khoảng, phù hợp khi cần **so sánh nhiều service, pod, disk hoặc cluster** với cùng định nghĩa và thang đo. Ví dụ, so sánh tỷ lệ queue utilization của 12 pod giúp nhận ra pod nào gần bão hòa.

Bar gauge không phải biểu đồ lịch sử: mỗi thanh thường tóm tắt **một giá trị/series/field** tại thời điểm đánh giá hoặc qua một phép Reduce xác định. Không được kết luận một pod đã ở 95% suốt một giờ nếu thanh đang hiển thị **Last = 95%**.

| Tiêu chí | Gauge | Bar gauge |
|---|---|---|
| Mục tiêu chính | Nhấn mạnh mức độ của một hoặc vài KPI | So sánh nhiều đối tượng theo cùng thang |
| Cách đọc | Giá trị và vị trí trên cung/thang | Giá trị và chiều dài thanh so với min/max |
| Số lượng phù hợp | Ít chỉ số trọng tâm để tránh dày đặc | Nhiều series/field hơn, miễn nhãn còn đọc được |
| Ví dụ tốt | Tỷ lệ queue sử dụng của toàn checkout | Tỷ lệ queue của từng pod checkout |
| Điểm mạnh | Tín hiệu trạng thái nổi bật, dễ quét | Tìm nhóm có giá trị cao/thấp khác biệt |
| Điểm yếu | Nhiều gauge gây tốn diện tích | Nhiều thanh, nhãn dài hoặc unit khác nhau gây rối |
| Không giải thích được | Khi nào giá trị đã tăng, tăng trong bao lâu | Lịch sử và lý do một đối tượng có giá trị cao |

### 2.3. Khi nào dùng biểu đồ khác?

| Câu hỏi vận hành | Hình thức thường phù hợp hơn | Lý do |
|---|---|---|
| “Queue đang dùng bao nhiêu % sức chứa?” | **Gauge** | Có mẫu số capacity và vùng cảnh báo |
| “Pod nào có queue utilization cao nhất?” | **Bar gauge** | So sánh nhiều pod trên thang 0–100% |
| “Tỷ lệ lỗi thay đổi lúc nào sau deploy?” | **Time series** | Cần trục thời gian và diễn biến |
| “Số request/s mới nhất là bao nhiêu?” | **Stat** hoặc Time series | Nếu không có giới hạn tối đa rõ ràng, Gauge có thể tạo thang đo tùy tiện |
| “Danh sách 100 endpoint và nhiều thuộc tính?” | **Table** | Cần cột, phân trang, lọc và so sánh chi tiết |
| “Những dòng log lỗi nào xảy ra?” | **Logs/Explore** | Cần nội dung từng sự kiện, không phải một mức trên thang |
| “Trace cụ thể chậm ở span nào?” | **Tempo Trace view** | Cần cấu trúc waterfall của request |

## 3. Khi nào một chỉ số thực sự có khoảng tham chiếu?

Một Gauge đáng tin cần **thang đo có căn cứ**. Thang đó có thể là giới hạn vật lý, cấu hình hệ thống, mục tiêu vận hành hoặc ranh giới SLO được phê duyệt, nhưng không nên được chọn chỉ để tạo màu.

### 3.1. Bốn loại khoảng tham chiếu

| Kiểu khoảng | Ví dụ | Min/max và cách hiểu |
|---|---|---|
| **Tỷ lệ có mẫu số tự nhiên** | `used_bytes / capacity_bytes` | Tỷ số thường 0–1; nếu dữ liệu hợp lệ thì 1 là 100% sức chứa |
| **Giới hạn cấu hình** | `queue_depth / queue_capacity` | Capacity do hệ thống cấu hình, có thể thay đổi theo môi trường |
| **Mục tiêu vận hành/SLO** | Tỷ lệ HTTP 5xx so với ngưỡng nhóm cam kết | 0–1 là miền lý thuyết của tỷ lệ; ngưỡng warning/critical phải có căn cứ |
| **Vùng an toàn hai phía** | Nhiệt độ/áp suất với dải hoạt động cho phép | Giá trị quá thấp **hoặc** quá cao đều có thể xấu |

Phân biệt **giới hạn trục** và **ngưỡng đánh giá**:

- **Min/Max của Gauge:** quy định toàn bộ thang mà người xem so sánh, chẳng hạn 0–100% hoặc 0–1. Nó trả lời “giá trị nằm ở phần nào của thang?”.
- **Thresholds:** những mốc mà cách hiển thị chuyển trạng thái/màu, ví dụ 60% và 85%. Nó trả lời “khi nào cần chú ý hoặc xử lý?”.
- **Mục tiêu/SLO:** là cơ sở nghiệp vụ hoặc vận hành để chọn threshold, không phải thuộc tính tự sinh từ hình thức Gauge.

Ví dụ, lỗi HTTP có thể được chấp nhận ở ngưỡng rất thấp như 1% hay 3%; nếu cố định thang 0–100%, một tỷ lệ lỗi 3% chỉ chiếm đoạn nhỏ của Gauge dù đã là mức cần xử lý. Khi đó có thể cân nhắc Stat/Time series cùng ngưỡng rõ hơn, hoặc một thang thể hiện phạm vi cần giám sát **nhưng phải nói rõ max của hình vẽ không phải mẫu số 100%**.

### 3.2. Điều kiện để so sánh nhiều thanh

Bar gauge chỉ so sánh công bằng khi các đối tượng dùng **cùng công thức, đơn vị, loại dữ liệu và cách xử lý thời gian**. So sánh `0.8 CPU cores` của pod A với `80% CPU limit` của pod B là sai vì mẫu số khác nhau. Tương tự, so sánh một pod theo `rate(counter[1m])` với pod khác theo `rate(counter[15m])` dễ gây lệch.

Nếu mỗi máy có sức chứa khác nhau, nên chuẩn hóa thành **tỷ lệ sử dụng so với capacity của từng máy** thay vì so trực tiếp số byte sử dụng khi mục tiêu là mức bão hòa.

## 4. Xác định đơn vị và hướng tốt/xấu trước khi chọn màu

### 4.1. Hai cách biểu diễn phần trăm trong Grafana

Grafana có lựa chọn hiển thị phần trăm theo hai kiểu thường gặp:

| Query trả về | Ý nghĩa | Unit hiển thị | Ví dụ |
|---|---|---|---|
| `0.82` | Tỷ số 0–1 | **Percent (0.0–1.0)** | 82% |
| `82` | Giá trị phần trăm 0–100 | **Percent (0–100)** | 82% |
| `250000000` | Byte | **bytes** (SI/IEC theo quy ước) | Hiển thị dung lượng đã chọn |
| `0.8` từ `rate(cpu_seconds_total[5m])` | CPU cores | **cores** | Không tự là 80% CPU |
| `0.250` từ metric `_seconds` | Giây | **seconds** | Tương đương 250 ms |

**Unit là cách hiển thị, không tự thay đổi công thức query.** Nếu query đã nhân 100 để trả 82, chọn nhầm **Percent (0.0–1.0)** sẽ gây lệch 100 lần. Với Gauge, thang min/max và các threshold cũng phải sử dụng **đơn vị thô tương ứng với giá trị query**, không chỉ dựa vào ký hiệu % hiển thị.

Ví dụ: query `0.82`, unit Percent (0.0–1.0), Min=0, Max=1. Một threshold 85% theo chế độ **Absolute** sẽ có giá trị **0.85**, không phải 85.

### 4.2. Cao là tốt hay xấu?

| Chỉ số | Giá trị cao thường có nghĩa | Chiều ưu tiên |
|---|---|---|
| Queue utilization | Tiệm cận năng lực queue, nguy cơ bão hòa | **Thấp hơn** thường tốt |
| Disk used % | Dung lượng trống giảm, có nguy cơ đầy đĩa | **Thấp hơn** thường tốt |
| HTTP 5xx ratio | Tỷ lệ phản hồi lỗi tăng | **Thấp hơn** tốt |
| Availability hoặc success ratio | Nhiều yêu cầu thành công hơn trong phạm vi đo | **Cao hơn** tốt |
| Remaining capacity % | Còn nhiều dung lượng hơn | **Cao hơn** tốt |
| Số pod Ready | Không hẳn cứ nhiều hơn là tốt | Phải so với **desired replicas** và ngữ cảnh |
| Request/s | Có thể là lưu lượng tốt hoặc dấu hiệu quá tải | Không có chiều tốt/xấu cố định |

Vì thế **không áp ngưỡng 80% màu đỏ cho mọi metric**. Cần biết chiều đánh giá. Với availability, giá trị **thấp** có thể màu đỏ và giá trị **cao** xanh; với disk usage, ngược lại. Với nhiệt độ, chỉ số có thể có vùng an toàn ở giữa, cả hai cực trị đều xấu.

## 5. Cấu hình ngưỡng trong Grafana: tuyệt đối và theo phần trăm thang

Grafana cung cấp cấu hình field thresholds (màu và điểm chuyển vùng), thường có chế độ **Absolute** và **Percentage**. Tên và vị trí trên UI có thể khác theo phiên bản, nhưng nguyên tắc cần nắm:

- **Absolute:** threshold theo **giá trị thực của field/query**. Ví dụ ratio 0–1 có warning tại 0.60, critical tại 0.85.
- **Percentage:** threshold được tính theo **vị trí tương đối trong khoảng Min–Max của trường**. Ví dụ Min=10, Max=30, threshold 75% của thang tương ứng giá trị **25**, vì `10 + 0.75 × (30-10) = 25`.

**Cảnh báo quan trọng:** **Percentage của threshold mode** không đồng nghĩa với **unit Percent (0–1)**. Nếu giá trị query đã là tỷ lệ 0–1 và đặt Min=0, Max=1, một threshold Percentage=85 tương ứng giá trị 0.85; nhưng khi Min/Max khác, cùng 85 sẽ đại diện mức khác. Nếu muốn ngưỡng cố định theo định nghĩa nghiệp vụ, **Absolute** thường dễ kiểm toán hơn.

### 5.1. Ví dụ một thang queue utilization

Giả sử nhóm quyết định chính sách minh họa:

| Khoảng query raw | Hiển thị | Màu | Ý nghĩa vận hành |
|---|---|---|---|
| `0 ≤ value < 0.60` | Dưới 60% | Xanh | Trong vùng hoạt động bình thường |
| `0.60 ≤ value < 0.85` | 60% đến dưới 85% | Vàng | Cần theo dõi, có khả năng tích tụ |
| `0.85 ≤ value ≤ 1` | 85% đến 100% | Đỏ | Gần bão hòa; cần kiểm tra năng lực và throughput |

Đây là **ngưỡng minh họa**, không phải tiêu chuẩn chung của Grafana hoặc mọi queue. Trong Grafana có thể cấu hình:

- Unit: **Percent (0.0–1.0)**.
- Min: **0**; Max: **1**.
- Threshold mode: **Absolute**.
- Base color: **green**.
- Threshold tại **0.60**: yellow; tại **0.85**: red.

```mermaid
flowchart LR
    A["0.00 / 0%<br/>xanh"] --> B["0.60 / 60%<br/>vàng"]
    B --> C["0.85 / 85%<br/>đỏ"]
    C --> D["1.00 / 100%<br/>đầy"]
```

Nếu `value = 0.82`, Gauge/Bar gauge hiển thị **82%**, màu vàng theo cấu hình trên; không thể suy rằng mức đó đang “an toàn” hoặc “cần scale” nếu chưa có dữ kiện về độ tăng queue, tốc độ xử lý, burst và cơ chế backpressure.

### 5.2. Ngưỡng màu **không phải** một alert rule

Thresholds của Gauge/Bar gauge chủ yếu là **quy tắc trình bày trên panel**. Việc thanh chuyển sang đỏ **không tự tạo thông báo cảnh báo**, không đồng nghĩa Grafana Alerting sẽ đánh giá ngưỡng ấy.

Muốn gửi cảnh báo cần có **alert rule riêng** với query, điều kiện, evaluation interval, pending period, No Data/Error handling và routing/contact point phù hợp với kiến trúc Grafana. Đừng giả định người trực đã nhận thông báo chỉ vì dashboard có màu đỏ. Nếu xây cả panel và alert rule, hãy đồng bộ định nghĩa chỉ số, time window, đơn vị và ý nghĩa ngưỡng.

### 5.3. Vùng an toàn nằm giữa

Không phải đại lượng nào cũng chỉ “càng thấp càng tốt” hoặc “càng cao càng tốt”. Với một ví dụ nhiệt độ thiết bị có khoảng tham chiếu **15–25°C**, ta có thể đặt:

- **Base** đỏ cho vùng thấp hơn 15°C.
- Threshold tại **15°C** đổi sang xanh.
- Threshold tại **25°C** đổi sang đỏ.

Như vậy, giá trị giữa khoảng an toàn có màu xanh, hai đầu không phù hợp có màu đỏ. Đây cũng chỉ là ngưỡng giả định; cần có giới hạn vật lý/vận hành thực sự và biết cảm biến đo gì. Nếu “an toàn” phụ thuộc vào nhiều điều kiện khác nhau, một Gauge đơn lẻ có thể là cách diễn giải quá đơn giản.

## 6. Chọn giá trị đầu vào: Instant, Range và Reduce

Gauge/Bar gauge cần một hoặc nhiều **giá trị số đại diện**, không tự trả lời “giá trị này của thời điểm nào?”. Nếu query trả về chuỗi thời gian, Grafana có thể tính một giá trị bằng **Reduce**; nếu query trả giá trị tại một thời điểm, có thể dùng dạng **Instant** (khi data source hỗ trợ).

| Cách lấy giá trị | Ý nghĩa | Khi phù hợp | Cạm bẫy |
|---|---|---|---|
| **Instant query** | Biểu thức được đánh giá tại một thời điểm | Trạng thái tương đối hiện tại, so nhiều service/pod | Instant của `rate(...[5m])` vẫn dùng mẫu trong 5 phút |
| **Last** | Giá trị cuối của series trong phạm vi query | Mẫu hiện tại nếu series đủ mới | Nếu giá trị cuối cũ, có thể gây hiểu nhầm |
| **Last not null** | Giá trị không null cuối cùng | Trường hợp có khoảng thiếu ngắn được chấp nhận | Có nguy cơ che ingest gap hoặc scrape failure |
| **Mean** | Trung bình các điểm được query trả về | Đại lượng cần mức trung bình trong cửa sổ | Mean của các điểm rate có thể phụ thuộc step/overlap, không thay thế tính toán backend chuẩn |
| **Max** | Giá trị cao nhất trong phạm vi đang xem | Muốn biết mức đỉnh/bão hòa quan sát được | Không phải trạng thái hiện tại |
| **Min** | Giá trị thấp nhất trong phạm vi | Theo dõi mức đáy/dung lượng còn lại nhỏ nhất | Không phải mức hiện tại |
| **All values** | Hiển thị nhiều điểm/field tùy dữ liệu và cấu hình | Phân tích chuyên biệt, dữ liệu gọn | Có thể tạo quá nhiều Gauge/Bar gauge |

Trong Grafana, phần **Value options/Show/Calculation** của Gauge và Bar gauge thường cho phép chọn cách giảm dữ liệu; tên và cách sắp xếp có thể thay đổi theo phiên bản. Với nhiều series, lựa chọn **Calculate** thường trả một giá trị theo từng field/series, phù hợp so sánh. Nếu một query Range trả 60 điểm/series nhưng bạn chỉ muốn 10 thanh tương ứng 10 pod, tránh chế độ hiển thị từng điểm làm số thanh phình thành hàng trăm.

### 6.1. Ví dụ “Last” và “Max” đưa ra hai kết luận khác nhau

Giả sử queue utilization của checkout trong 15 phút:

| Thời điểm | Utilization |
|---|---:|
| 10:00 | 40% |
| 10:05 | 95% |
| 10:10 | 58% |
| 10:15 | 52% |

**Last = 52%** trả lời “mức ở điểm cuối đang là bao nhiêu?”; **Max = 95%** trả lời “đỉnh trong 15 phút là bao nhiêu?”. Nếu đặt tên panel là **Queue hiện tại** nhưng dùng Max, người xem có thể hiểu nhầm queue vẫn gần đầy. Nếu dùng Last nhưng scrape dừng ở 10:10, giá trị **58%** có thể đã cũ. Vì vậy, phải ghi rõ phép Reduce và kiểm tra độ tươi dữ liệu.

### 6.2. Kết hợp Gauge với Time series

Một Gauge 85% giúp nhận diện mức bão hòa **hiện tại**; Time series bên cạnh giúp biết queue đã ở mức cao **bao lâu**, tốc độ tăng như thế nào và có hồi phục sau can thiệp không. Màu đỏ ở một thời điểm khác hoàn toàn với việc giá trị duy trì đỏ trong 30 phút. Khi cần quyết định scale hoặc rollback, xem cả hai loại panel thường hữu ích hơn chỉ dựa vào một Gauge.

## 7. Ví dụ thực tế A: Gauge cho tổng mức sử dụng queue của checkout

**Giả định** ứng dụng xuất hai gauge Prometheus với nhãn ổn định:

- `checkout_queue_depth{service,environment,namespace,pod}`: số công việc đang chờ.
- `checkout_queue_capacity{service,environment,namespace,pod}`: sức chứa cấu hình của queue.

Hai tên metric là **ví dụ**. Trước khi áp dụng, cần dùng **Grafana Explore** xác minh metric/nhãn thực sự tồn tại, capacity có ý nghĩa, một công việc không bị đếm lặp giữa pod và tất cả pod được scrape.

### 7.1. Tính tỷ lệ ở toàn dịch vụ

Nếu các pod/shard có queue độc lập và tổng hợp số mục/sức chứa là hợp lệ:

```promql
sum(
  checkout_queue_depth{
    service="checkout", environment="prod"
  }
)
/
sum(
  checkout_queue_capacity{
    service="checkout", environment="prod"
  }
)
```

Ý nghĩa là **tổng số công việc đang chờ / tổng sức chứa** trên tập pod được metric ghi nhận. Query trả **tỷ số 0–1 trong điều kiện hợp lệ**. Nếu một pod không được scrape, tử số và mẫu số có thể cùng thiếu một phần khiến Gauge trông “bình thường” dù dữ liệu không đầy đủ. Nếu capacity bằng 0 hoặc nhãn scope không tương thích, phép chia không cho kết quả hữu ích. Không ép lỗi này thành 0.

### 7.2. Cấu hình Gauge

Trong Panel editor:

1. Chọn **Prometheus** đúng môi trường; chạy query trong Explore trước.
2. Sử dụng query **Instant** cho giá trị ở thời điểm đánh giá, hoặc Range và phép Reduce thích hợp; ghi rõ cách chọn.
3. Chọn visualization **Gauge** và đặt tiêu đề **Checkout queue utilization – prod**.
4. Chọn unit **Percent (0.0–1.0)**, **Min=0**, **Max=1**. Không nhân 100 trong query nếu dùng unit này.
5. Chọn thresholds **Absolute** với Base xanh, `0.60` vàng và `0.85` đỏ theo **chính sách minh họa**.
6. Ghi mô tả: định nghĩa numerator/denominator, điểm phát metrics, thời gian, các pod được tính, giới hạn dữ liệu và ngưỡng do ai phê duyệt.
7. Khi Gauge vào vùng đỏ, dùng liên kết mở Time series queue depth/throughput và Logs/Trace của checkout trong cùng thời gian.

Nếu capacity thay đổi theo bản triển khai hoặc autoscaling, mẫu số phải sử dụng **capacity cùng thời điểm và cùng tập pod**. Không lấy capacity “cấu hình mong muốn” từ một nguồn khác mà không giải thích độ lệch.

### 7.3. Trường hợp không nên dùng Gauge ở đây

Nếu chỉ có `checkout_queue_depth=82` **không có capacity**, không thể kết luận “82%”. Có thể dùng **Stat (82 items)** hoặc **Time series (queue depth theo thời gian)**. Chỉ đặt Min=0, Max=100 cho Gauge vì “cho đẹp” sẽ tạo ra **một chuẩn tưởng tượng**; số 82 trong hàng đợi có thể rất nhỏ hoặc rất lớn tùy hệ thống.

## 8. Ví dụ thực tế B: Bar gauge so sánh tỷ lệ sử dụng theo pod

Với cùng hai gauge giả định, có thể nhóm theo `namespace` và `pod` trước khi chia:

```promql
sum by (namespace, pod) (
  checkout_queue_depth{
    service="checkout", environment="prod"
  }
)
/
sum by (namespace, pod) (
  checkout_queue_capacity{
    service="checkout", environment="prod"
  }
)
```

Mỗi series kết quả biểu diễn **queue utilization của một cặp namespace–pod**, nếu hai metric có cùng population và cách tổng hợp theo pod có nghĩa. Khi một pod có nhiều queue độc lập, phép tổng hợp `sum` chỉ đúng nếu các metric không đếm trùng cùng công việc hoặc capacity. Sau aggregation, hai vector cùng nhóm nhãn sẽ được ghép theo nhãn tương ứng; cần kiểm tra series thiếu ở một phía và capacity bằng 0.

| namespace/pod | Tỷ số query | Hiển thị |
|---|---:|---:|
| commerce/checkout-a | 0.32 | 32% |
| commerce/checkout-b | 0.61 | 61% |
| commerce/checkout-c | 0.92 | 92% |
| commerce/checkout-d | 0.49 | 49% |

Các giá trị trong bảng **là ví dụ mô phỏng**, không phải kết quả từ một hệ thống đang chạy.

### 8.1. Cấu hình Bar gauge để so sánh

1. Dùng query trả **một series numeric cho mỗi pod**, rồi chọn visualization **Bar gauge**.
2. Chọn **Instant** hoặc Reduce **Last** theo yêu cầu; với nhiều series, kiểm tra số thanh tương ứng số pod, không phải số điểm thời gian.
3. Dùng unit **Percent (0.0–1.0)**, Min=0, Max=1 và cùng thresholds 0.60/0.85 cho tất cả các thanh.
4. Đặt display name/legend có đủ định danh (namespace và pod) nhưng không quá dài; sắp xếp theo giá trị nếu UI/transformations cho phép và điều đó giúp người trực nhận diện ưu tiên.
5. Chọn hướng thanh **horizontal** khi tên pod dài; có thể cân nhắc vertical cho ít cột tên ngắn, tùy phiên bản.
6. Kiểm tra color display mode và các tùy chọn trình bày (ví dụ gradient/basic/LCD khi có); màu chỉ phản ánh thresholds đã định nghĩa.
7. Giới hạn số series hiển thị hoặc tách dashboard theo cluster/namespace để tránh hàng trăm thanh gây rối.
8. Tạo data link từ pod đang đỏ đến dashboard/Explore lọc đúng pod và time range; sau đó xem CPU, memory, queue depth, logs liên quan.

**Không nên tự động đổi tên thanh theo “service” nếu query thực tế đã nhóm theo pod**, vì người vận hành cần biết pod nào bị ảnh hưởng. Nếu các pod có capacity khác nhau, tỷ lệ phần trăm có thể giúp so mức bão hòa, còn số lượng công việc tuyệt đối nên được giữ ở tooltip hoặc panel riêng.

### 8.2. Vấn đề khi nhiều trường có thang khác nhau

Một Bar gauge có thể nhận nhiều numeric fields, nhưng **không được so chiều dài thanh của dữ liệu khác đơn vị** chỉ vì Grafana cùng hiển thị chúng. Ví dụ:

- Pod A: queue 82 **items**.
- Pod B: CPU 0.82 **cores**.
- Pod C: error ratio 0.82 **(82%)**.

Ba giá trị đều là “0.82 hoặc 82” dưới các phép chuẩn hóa khác nhau nhưng **không thể so sánh trực tiếp**. Nên tạo panel riêng theo cùng metric và unit; với dashboard đa chỉ số, dùng Stat/Gauge riêng hoặc Table có cột/đơn vị rõ.

## 9. Ví dụ thực tế C: ngưỡng tỷ lệ HTTP 5xx

Nếu hệ thống có counter `http_requests_total` và nhãn `service`, `environment`, `status` như giả định:

```promql
sum(
  rate(http_requests_total{
    service="checkout",
    environment="prod",
    status=~"5.."
  }[5m])
)
/
sum(
  rate(http_requests_total{
    service="checkout",
    environment="prod"
  }[5m])
)
```

Query đo **HTTP 5xx ratio từ các request mà điểm instrumentation ghi nhận** trong cửa sổ trượt 5 phút. Nếu muốn hiển thị **2%**, query trả **0.02** và chọn unit Percent (0–1).

Giả sử SLO của nhóm quy định warning tại 1% và critical tại 3% (các giá trị này **chỉ minh họa**): thresholds Absolute tương ứng **0.01** và **0.03**. Vì khoảng tỷ lệ lỗi vận hành thường rất nhỏ so với 100%, hãy cân nhắc:

- **Stat** để hiển thị số 2.0% với màu ngưỡng, dễ đọc hơn một Gauge 0–100% chỉ có đoạn rất nhỏ;
- **Time series** để biết tỷ lệ lỗi tăng khi nào và kéo dài bao lâu;
- **Gauge** chỉ khi có lý do rõ ràng về phạm vi hiển thị và người xem được giải thích **Max là giới hạn hiển thị hay giới hạn thật**.

**Không dùng min/max của Gauge để lén biến tỷ lệ thành chỉ số khác.** Nếu thu hẹp Max thành 5% để làm lỗi nổi bật, nhãn/description phải nói đây là **thang giám sát 0–5%**, không phải “100% tổng request”. Tỷ số lỗi thực luôn lấy từ cùng tử/mẫu hợp lệ, không phụ thuộc trục.

## 10. Những tình huống Gauge tạo ảo giác sai

| Dấu hiệu | Vấn đề | Cách xử lý |
|---|---|---|
| CPU `0.8` được ghi thành “80%” | Query trả 0.8 **CPU cores**; không biết CPU limit/capacity | Xác định mẫu số trước hoặc hiển thị **cores** |
| Queue depth=82, đặt Max=100 | Không có capacity thực chứng | Dùng Stat/Time series hoặc lấy metric capacity |
| Tỷ lệ lỗi 0.03 được tô đỏ tại 3 | Threshold Absolute sai đơn vị thô | Dùng 0.03 nếu query trả ratio 0–1 |
| 90% màu xanh cho disk used | Đã áp chiều “cao là tốt” cho một chỉ số “cao là xấu” | Xác định hướng tốt/xấu theo metric |
| 99% availability lại màu đỏ | Ngưỡng cho utilization bị tái sử dụng | Định nghĩa riêng ngưỡng của availability |
| Bar gauge có hàng trăm thanh | Cardinality cao hoặc hiển thị All values theo từng điểm | Giảm series, dùng Calculate/Instant, tách nhóm |
| Gauge màu xanh dù ingestion ngừng | Last not null lấy mẫu cũ, không phản ánh trạng thái mới | Theo dõi freshness và No data; không che gián đoạn |
| Gauge “Last 1 hour” nhưng tưởng current | Dùng Mean/Max trên range nhưng tên panel ghi “hiện tại” | Ghi rõ Reduce hoặc đổi query |
| Hai thanh cùng 80% nhưng một pod lỗi nặng hơn | Khác capacity, traffic mix hoặc load thực tế | So cùng công thức rồi xem các đại lượng bổ sung |
| Panel có màu đỏ nhưng không ai nhận alert | Thresholds là visual settings, không tự gửi thông báo | Tạo alert rule riêng và định nghĩa xử lý No Data |
| Bar gauge có thanh đạt Max dù query lớn hơn Max | Giá trị nằm ngoài thang hiển thị hoặc bị giới hạn trên đồ họa | Kiểm tra số raw; không coi thanh đầy nghĩa là giá trị bằng đúng Max |
| Đặt auto min/max theo dữ liệu mới nhất | Cùng con số có thể chiếm phần thang khác khi tập dữ liệu thay đổi | Chốt min/max có căn cứ để so giữa lần xem |

### 10.1. No data khác 0 và giá trị cũ

Ba tình huống phải tách biệt:

1. **0 thật:** query trả số 0 trên dữ liệu còn tươi và phép đo phù hợp.
2. **No data:** query không trả series/giá trị hợp lệ; có thể vì nhãn sai, scrape thiếu, retention, quyền hoặc nguồn không ingest.
3. **Giá trị cũ:** Gauge dùng Last/Last not null lấy điểm cuối cách xa hiện tại.

Không tự biến hai trường hợp sau thành màu xanh. Cần kiểm tra thời gian mẫu mới nhất và sức khỏe pipeline, ví dụ scrape status `up` đối với các target Prometheus có trong dữ liệu. Các tùy chọn **No value**, value mappings hoặc transformations có thể giúp hiển thị thông báo nhưng phải tránh thay **No data** bằng `0%` nếu chưa có cơ sở.

### 10.2. Ngưỡng chỉ đúng khi phạm vi đúng

Một Gauge có 2% lỗi ở toàn hệ thống có thể che endpoint hiếm nhưng tỷ lệ lỗi 100%. Ngược lại, một pod chỉ có hai request và một lỗi có tỷ lệ 50% dù tổng traffic nhỏ. Khi áp dụng ngưỡng, cần biết:

- Mẫu số: requests, jobs, bytes, pod hay một đối tượng khác?
- Population: service, route, region, namespace, tenant nào?
- Thời gian: Instant, rate trong 5 phút hay trung bình 1 giờ?
- Độ phủ: scrape các instance có đầy đủ, logs/traces có sampling không?
- Ngưỡng: do SLO, năng lực thực tế hay chỉ là giả định thử nghiệm?

Nếu không chuẩn hóa, cùng màu đỏ/xanh giữa các panel không bảo đảm cùng mức ưu tiên vận hành.

## 11. Logs và traces liên quan Gauge/Bar gauge như thế nào?

Gauge và Bar gauge biểu diễn **giá trị số đã tính**, không phải các dòng log hay cây span. Loki có thể tạo một **metric query từ logs**, ví dụ số dòng chứa “timeout” mỗi giây:

```logql
sum(
  rate(
    {service="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

Query này trả **log lines/s**. Muốn dùng Gauge có ngưỡng, phải có **mốc tham chiếu có căn cứ** (chẳng hạn baseline thống kê và quy trình chọn ngưỡng); không tự đặt Max=100 và hiểu “100 lines/s = 100%”. Một request có thể tạo nhiều dòng timeout, nên số log không tự là error ratio.

Tempo lưu các **trace/span của request**. Một trace 8 giây thường nên xem bằng **Trace view**, không phải Gauge “p95 8 giây”. Nếu triển khai có metrics-generator/span metrics tạo ra metric từ traces, có thể dùng Gauge/Bar gauge sau khi xác định cách tính, sampling, population, cửa sổ thống kê và giới hạn. **Không ngoại suy một trace được tìm thấy thành phân vị toàn dịch vụ**.

### Từ Gauge báo bất thường đến điều tra đa tín hiệu

```mermaid
flowchart TD
    G[Gauge / Bar gauge<br/>queue utilization 92%]
    M[Prometheus Time series<br/>queue depth, throughput]
    L[Loki Logs / Explore<br/>timeout, retry, backpressure]
    T[Tempo Trace view<br/>request cụ thể theo trace ID]
    H[Giả thuyết<br/>về nguyên nhân và năng lực]
    G -->|Giữ time range, service/pod| M
    M -->|Chọn mốc bất thường| L
    L -->|Có trace_id| T
    T --> H
```

Data links, derived fields của Loki và exemplars của metrics (nếu telemetry có và các plugin hỗ trợ) có thể đưa người trực từ Gauge/Time series sang log/trace. Cần giữ **time range, environment, service, namespace/pod và trace ID** đúng; đảm bảo người xem có quyền truy vấn backend tương ứng. Nếu link bị `No data`, kiểm tra retention, sampling và quyền thay vì kết luận request không xảy ra.

## 12. Thiết kế dashboard và quản lý cấu hình

### 12.1. Bố cục minh họa

| Vị trí | Panel | Vai trò |
|---|---|---|
| Hàng đầu | **Gauge: Checkout queue utilization** | Một chỉ số bão hòa trọng tâm |
| Hàng đầu | **Stat: HTTP 5xx ratio** | Nhìn rõ tỷ lệ lỗi với ngưỡng riêng |
| Hàng thứ hai | **Bar gauge: Queue utilization by pod** | Nhận diện pod gần đầy |
| Hàng thứ hai | **Time series: Queue depth / throughput** | Xem xu hướng và thời điểm biến động |
| Drilldown | **Logs / Tempo links** | Kiểm chứng lỗi theo sự kiện và request |

Không nhồi cả CPU cores, 5xx ratio và queue depth vào một Bar gauge vì người xem không có thang đo chung để so. Với nhiều môi trường, dùng variables như `service`, `environment`, `namespace` nhưng kiểm tra nội suy query; **variables không phải rào chắn phân quyền tenant**.

### 12.2. Các bước trong Panel editor

1. **Explore trước:** xác minh metric, label, unit, capacity và kết quả tính.
2. **Tạo query:** dùng Instant hoặc Range/Reduce có chủ đích. Kiểm tra số series và thời gian mẫu.
3. **Chọn Gauge/Bar gauge:** dựa trên số chỉ số và mục tiêu so sánh.
4. **Chọn field:** field number cần hiển thị, tên rõ nghĩa, phép Reduce được mô tả.
5. **Đặt unit + Min/Max:** dùng cùng hệ đơn vị thô với query; tránh auto-range tùy tiện khi cần so theo thời gian hoặc giữa đối tượng.
6. **Thiết lập thresholds:** chọn Absolute hoặc Percentage, base/steps và màu theo chiều tốt/xấu; áp dụng field overrides nếu mỗi field có định nghĩa riêng.
7. **Kiểm chứng ranh giới:** thử giá trị ngay dưới, bằng và trên ngưỡng; so kết quả thô từ Explore với màu hiển thị.
8. **Kiểm tra missing/stale:** chủ động xem tình huống No data, null, scrape delay, giá trị cũ.
9. **Thêm mô tả và link:** ghi nguồn, numerator/denominator, time window, ngưỡng và đường đến Time series/Logs/Tempo.
10. **Xác minh quyền và lưu:** đảm bảo quyền xem dashboard/data source đúng; nếu dùng provisioning, quản lý JSON/YAML dashboard qua repository và quy trình review. Không lưu tokens/secrets vào cấu hình panel.

### 12.3. Ngưỡng cần có chủ sở hữu và vòng đời

Ngưỡng màu là một **quyết định vận hành**, không phải trang trí. Nên ghi người/nhóm sở hữu, lý do chọn, nguồn SLO hoặc capacity test, môi trường áp dụng, ngày rà soát, và các trường hợp ngoại lệ. Nếu autoscaling hoặc loại workload thay đổi, capacity/baseline có thể thay đổi và threshold cần đánh giá lại. Phân quyền chỉnh sửa dashboard và quy trình provisioning giúp tránh người dùng vô tình đổi ngưỡng production mà không qua review.

## 13. Bài thực hành: hai panel từ một nguồn metrics

**Tình huống giả định:** dịch vụ `checkout` chạy bốn pod trong namespace `commerce` của môi trường `prod`. Prometheus có `checkout_queue_depth` và `checkout_queue_capacity` theo pod; một vài request còn sinh log timeout và traces. Nhóm trực ca muốn xem queue chung có gần đầy không và pod nào cần kiểm tra trước.

### Nhiệm vụ

1. **Xác nhận nguồn:** vào Explore, kiểm tra hai metric có tồn tại, nhãn `service`, `environment`, `namespace`, `pod` và tình trạng scrape. Ghi rõ nếu một pod thiếu series.
2. **Viết query Gauge:** tính tổng queue depth chia tổng capacity như mục 7; nêu điều kiện để việc cộng có nghĩa và tình huống mẫu số bằng 0.
3. **Cấu hình Gauge:** unit Percent (0–1), Min=0, Max=1; policy minh họa warning 0.60, critical 0.85. Giải thích vì sao threshold Absolute là 0.60 chứ không phải 60.
4. **Viết query Bar gauge:** nhóm theo `namespace,pod` như mục 8. Kiểm tra bốn series trả về và chọn một thanh cho mỗi pod.
5. **Kiểm chứng:** giả sử các tỷ lệ là 0.32, 0.61, 0.92, 0.49. Xác định thanh nào xanh/vàng/đỏ theo policy và đề xuất thứ tự điều tra.
6. **Thử Reduce:** so Last/Last not null với Max trong cửa sổ 15 phút. Nếu pod đã có spike 95% rồi về 52%, vì sao gọi Max là “queue hiện tại” là sai?
7. **Kiểm tra No data:** giả sử pod `checkout-c` ngừng scrape sau lúc 10:05. Nêu cách hiển thị không gây hiểu nhầm và tín hiệu cần kiểm tra trước khi kết luận pod đã khỏe.
8. **Thêm drilldown:** từ pod đỏ mở Time series queue depth/throughput cùng mốc, tìm log timeout rồi trace ID trong Tempo khi có thể.
9. **Trình bày quy trình ngưỡng:** nêu ai phải xác nhận warning/critical trước khi áp dụng production và vì sao màu đỏ của panel không tự gửi alert.

### Gợi ý đáp án tự kiểm tra

| Trường hợp | Kết quả hợp lý |
|---|---|
| Queue utilization 0.32 | 32%, **xanh** theo policy minh họa |
| Queue utilization 0.61 | 61%, **vàng** |
| Queue utilization 0.92 | 92%, **đỏ**; cần điều tra capacity, worker và throughput |
| Queue utilization 0.49 | 49%, **xanh** |
| Query 0.82 và unit Percent (0–1) | Hiển thị **82%**, threshold đỏ bắt đầu tại raw 0.85 |
| Capacity không tồn tại | Không được gọi queue depth là tỷ lệ sử dụng |
| Một pod `No data` | Không coi bằng 0; kiểm tra scrape và thời gian mẫu |
| Gauge chuyển đỏ | Không tự tạo alert; phải có rule cảnh báo riêng nếu muốn thông báo |

## 14. Ghi nhớ

**Gauge** phù hợp khi cần nhấn mạnh một vài giá trị so với **mức tham chiếu có căn cứ**; **Bar gauge** phù hợp khi cần so nhiều đối tượng cùng đại lượng và cùng thang đo. Độ tin cậy của chúng nằm ở **định nghĩa phép đo, mẫu số, đơn vị, min/max, ngưỡng, thời gian và độ phủ telemetry**, không nằm ở màu sắc. Cấu hình thresholds là cách **hiển thị trạng thái**, không đồng nghĩa rule cảnh báo. Kết hợp Gauge/Bar gauge với Time series, Explore, Logs và Tempo Trace view giúp người vận hành đi từ mức độ bất thường hiện tại đến diễn biến và bằng chứng cụ thể, trong khi vẫn tránh biến No data thành 0 hoặc áp một ngưỡng chung cho các phép đo khác nhau.
