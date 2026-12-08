# Phân biệt màu ngưỡng hiển thị với quy tắc phát cảnh báo

Một panel Grafana chuyển từ **xanh** sang **đỏ** khi p95 latency vượt 800 ms. Điều đó **không có nghĩa** Grafana đã phát cảnh báo cho đội trực. Ngược lại, một alert rule có thể đang ở trạng thái **Firing** dù người xem thấy một panel màu xanh, do biểu đồ đang hiển thị khung thời gian khác, truy vấn khác hoặc một giá trị đã được tổng hợp khác. Hai cơ chế này cùng dùng khái niệm “ngưỡng”, nhưng có **đối tượng, lịch thực thi, trạng thái và hậu quả vận hành khác nhau**.

Bài học thuộc chương **Chỉ số và ngưỡng** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Module hướng dẫn thiết kế dashboard để truy vấn và trực quan hóa **metrics, logs, traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố. Trọng tâm bài này là phân định rạch ròi giữa **màu sắc/ngưỡng của visualization** và **quy tắc cảnh báo có thể chuyển sang trạng thái Firing và được định tuyến thông báo**.

> **Quy tắc nhớ:** **Threshold trên panel** trả lời câu hỏi “người đang xem dashboard nên nhận biết giá trị này bằng màu hoặc đường mốc nào?”. **Alert rule** trả lời câu hỏi “điều kiện nào được kiểm tra tự động theo lịch, trong bao lâu, tạo trạng thái cảnh báo nào và thông báo cho ai?”. Chúng không tự động đồng bộ chỉ vì đặt cùng một con số.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích sự khác nhau giữa **visual threshold**, **query/condition trong alert rule**, **trạng thái alert instance** và **notification**.
2. Cấu hình ngưỡng màu cho các panel **Stat**, **Gauge** hoặc **Time series** mà không nhầm chúng với việc tạo alert.
3. Xây một ví dụ rule Prometheus có phép tính phù hợp, điều kiện, **evaluation interval**, **pending period** và chính sách No Data/Error.
4. Phân biệt màu hiện tại trên dashboard với trạng thái **Normal**, **Pending**, **Firing** hoặc **Recovering** (khi dùng khoảng keep-firing).
5. Chọn ngưỡng đúng **đơn vị**: phần trăm theo thang 0–1 hoặc 0–100, giây so với mili giây, counter so với rate.
6. Hiểu cách **contact points**, **notification policies**, mute/silence và quyền truy cập ảnh hưởng đến việc có nhận được thông báo.
7. Kiểm tra vì sao panel đỏ mà không có cảnh báo, hoặc rule Firing khi panel nhìn có vẻ bình thường; lập checklist để bàn giao dashboard an toàn.

## 2. Hai luồng xử lý độc lập

~~~mermaid
flowchart TB
    DS["Backend<br/>Prometheus / Loki / nguồn khác"] --> PQ["Query của panel"]
    DS --> AQ["Query trong alert rule"]
    PQ --> PT["Transformations / reduce<br/>theo cấu hình panel"]
    PT --> V["Thresholds + Field options<br/>màu, unit, đường ngưỡng"]
    V --> UI["Người xem dashboard<br/>xanh / vàng / đỏ"]
    AQ --> EX["Alert condition + expressions<br/>đánh giá theo lịch"]
    EX --> ST["Alert instances<br/>Normal / Pending / Firing ..."]
    ST --> NP["Notification policies<br/>gom nhóm, định tuyến, mute"]
    NP --> CP["Contact point<br/>email / chat / hệ thống nhận khác"]
~~~

Đây là **sơ đồ tư duy**, không khẳng định backend và Grafana luôn thực thi từng bước ở cùng một tiến trình. Tùy cách triển khai, rule có thể do **Grafana-managed alerting** hoặc **hệ thống quản lý cảnh báo của data source** đánh giá. Dù vậy, **việc đổi màu trong panel không phải là một lệnh gửi notification**.

### 2.1. Các đối tượng cần gọi đúng tên

| Thành phần | Chức năng | Ví dụ |
|---|---|---|
| **Panel query** | Lấy dữ liệu để hiển thị | PromQL tính p95 latency |
| **Visual threshold** | Phân mức giá trị để vẽ màu, đường ngưỡng hoặc vùng tô | Vàng từ 0,3 s; đỏ từ 0,8 s |
| **Field configuration** | Chọn unit, color scheme, min/max, display name | Unit = seconds |
| **Alert rule** | Định nghĩa truy vấn và điều kiện được đánh giá định kỳ | p95 lớn hơn 0,8 s trong 5 phút |
| **Evaluation group / interval** | Lịch chạy đánh giá của rule | Mỗi 1 phút |
| **Pending period** | Khoảng condition cần duy trì trước khi chuyển Firing | 5 phút |
| **Alert instance** | Trạng thái cảnh báo gắn với bộ labels cụ thể | checkout, region=apac, Firing |
| **Contact point / notification policy** | Xác định cách và nơi gửi thông báo | Nhóm trực nhận email/chat |
| **Silence / mute timing** | Tác động đến thông báo theo điều kiện/thời gian | Tạm ngưng thông báo bảo trì |

Một dashboard có thể có nhiều thresholds nhưng **không có alert rule nào**. Một rule có thể chạy và Firing **không cần ai mở dashboard**; thậm chí rule không nhất thiết gắn một panel cụ thể.

## 3. Ngưỡng hiển thị là gì?

### 3.1. Ý nghĩa của màu trên panel

Thresholds trong visualization quy định cách Grafana diễn giải giá trị **đã có trong panel**, ví dụ:

- **Stat:** số p95 hiện tại đổi xanh/vàng/đỏ tùy mốc.
- **Gauge / Bar gauge:** màu thanh thể hiện mức độ theo ngưỡng và scale.
- **Time series:** có thể hiển thị **đường hoặc vùng threshold**, và tùy cấu hình color scheme/field overrides, màu đường hoặc vùng phản ánh mức độ.
- **Table:** cell/value được tô màu theo field options, thresholds hoặc value mappings.

Để màu có ý nghĩa, phải kiểm tra **query**, **phép reduction** (ví dụ Last) và **đơn vị** trước. Màu chỉ có giá trị như một tín hiệu hướng dẫn người xem, không thay thế cơ chế đánh giá/sự kiện.

### 3.2. Ví dụ: p95 latency tính bằng giây

Giả sử Prometheus cung cấp classic histogram **http_request_duration_seconds_bucket** của service checkout. Ta ước lượng p95 từ bucket rates:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout",
      env="prod"
    }[5m])
  )
)
~~~

Truy vấn minh họa này dùng **classic histogram** với label **le**. Metric và labels phải tồn tại trong môi trường thực; native histogram hoặc nguồn khác có cách truy vấn riêng. Giá trị trả về là **giây**.

Bộ ngưỡng màu giả định:

| Khoảng giá trị p95 | Màu gợi ý | Cách hiểu |
|---|---|---|
| Dưới **0,3 s** | Xanh | Vùng mục tiêu cho dashboard minh họa |
| Từ **0,3 s** đến dưới **0,8 s** | Vàng | Cần theo dõi |
| Từ **0,8 s** trở lên | Đỏ | Giá trị đang ở mức nghiêm trọng theo quy ước |

Đây là **ngưỡng học tập giả định**, không phải SLO chuẩn cho mọi hệ thống.

Nếu trong panel Stat đặt **Thresholds mode: Absolute**, có thể cấu hình bậc nền (base) **xanh**, bậc **0,3** màu vàng, bậc **0,8** màu đỏ. Chọn **Unit: seconds (s)** hoặc đơn vị thời gian phù hợp, kiểm tra giá trị trong UI có đúng thang; nếu dữ liệu backend là giây, đừng nhập **800** vào threshold để biểu thị **800 ms** khi chưa chuyển đổi dữ liệu.

### 3.3. Absolute và Percentage không giống nhau

Ở những visualization/phiên bản có **Thresholds mode**:

- **Absolute:** mốc là giá trị của field, ví dụ **0,8 s**.
- **Percentage:** mốc được tính tương đối theo khoảng min–max được cấu hình/diễn giải cho field, không mặc nhiên là “tỷ lệ lỗi của request”.
- **Percent (0.0–1.0)** và **Percent (0–100)** trong **Unit** là hai thang hiển thị khác nhau; chúng không có nghĩa threshold đang dùng **Percentage mode**.

Ví dụ truy vấn error ratio trả **0,07**. Nếu dùng unit **Percent (0.0–1.0)**, Grafana hiển thị khoảng **7%**; threshold tuyệt đối để tô đỏ từ **5%** là **0,05**, không phải **5**. Nếu query đã nhân 100 và trả **7**, threshold đỏ **5** mới hợp lý.

### 3.4. Stat panel hiển thị giá trị nào?

Một Time series có nhiều điểm trong 1 giờ, nhưng **Stat** thường chọn một giá trị dựa trên **calculation/reducer** như Last, Last not null, Mean hoặc Max. Nếu chọn:

- **Last:** màu phản ánh giá trị tại điểm cuối được chọn.
- **Mean:** màu phản ánh trung bình các mẫu mà panel nhận.
- **Max:** màu phản ánh giá trị lớn nhất trong phạm vi dữ liệu đang dùng.

Đừng đặt panel tên “p95 hiện tại” nhưng tô màu dựa trên **Mean của chuỗi p95 24 giờ** mà không ghi rõ ý nghĩa. Đồng thời, màu sắc có thể thay đổi khi người xem đổi dashboard time range hoặc variables; alert rule không tự sử dụng đúng phần giảm dữ liệu đó.

## 4. Alert rule khác như thế nào?

### 4.1. Điều kiện được chạy theo lịch, không phụ thuộc việc mở dashboard

Một **Grafana-managed alert rule** thường định nghĩa:

1. **Nguồn và query** lấy dữ liệu (hoặc các query A/B).
2. **Expression** để giảm dữ liệu hoặc tính toán nếu cần, chẳng hạn Reduce Last, Math hoặc Threshold.
3. **Condition** cuối quyết định điều kiện vượt ngưỡng hay không.
4. **Evaluation group** và **evaluation interval** cho biết hệ thống đánh giá rule lúc nào.
5. **Pending period / keep firing for** nếu sử dụng, quy định độ bền điều kiện trước/sau trạng thái Firing.
6. **Labels, annotations** mô tả service, mức độ, runbook/dashboard link và ngữ cảnh.
7. **Chính sách No Data/Error** và việc định tuyến notification theo kiến trúc Grafana Alerting.

Tùy phiên bản giao diện, thứ tự biểu mẫu và các tính năng có thể khác. Với rule do Prometheus/Alertmanager hoặc một data source quản lý, nơi định nghĩa và cách định tuyến có thể khác Grafana-managed alert rule.

**Mấu chốt:** Rule được đánh giá **ngay cả khi không có dashboard đang mở**. Màu trên panel chỉ xuất hiện khi dữ liệu được truy vấn và hiển thị trên dashboard.

### 4.2. Alert condition cần đại lượng rõ ràng

Ví dụ rule “**p95 checkout vượt 800 ms**”:

- Query **A:** PromQL tính p95, giá trị trả về tính bằng **giây**.
- Biểu thức hoặc condition: **A > 0,8** (hoặc Reduce Last rồi kiểm tra > 0,8 tùy format/cách cấu hình rule).
- Evaluation interval: **1 phút**.
- Pending period: **5 phút**.
- Labels: **service=checkout**, **env=prod**, **severity=warning** hoặc giá trị theo quy ước nội bộ.
- Annotation: **summary**, ý nghĩa metric, khoảng window, dashboard/runbook link.

Rule không tự sinh notification chỉ vì điều kiện query đạt **đỏ** trong panel. Cần có rule hợp lệ, hoạt động, quyền/đường đánh giá phù hợp và đường định tuyến notification. Đồng thời một rule **Firing** cũng không chắc người nhận đã thấy tin: còn phụ thuộc notification policies, mute/silence, contact point, kết nối và trạng thái gửi.

### 4.3. Phân biệt rule state với notification

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| **Condition true** | Một lần đánh giá có vượt ngưỡng? | p95 tại mốc đánh giá là 0,95 s |
| **Pending** | Điều kiện đã đúng nhưng chưa đủ thời gian duy trì? | Đúng 2 phút trong pending 5 phút |
| **Firing** | Rule instance đã đạt điều kiện và quy tắc thời gian để cảnh báo? | Đúng liên tục đủ thời gian đánh giá |
| **Recovering** | Điều kiện đã hết nhưng còn trong khoảng keep-firing nếu cấu hình? | Không còn vượt ngưỡng, vẫn giữ Firing tạm thời |
| **Notification** | Có thông báo nào được định tuyến/gửi đến contact point? | Email/chat, có thể nhóm nhiều instances |
| **Silence / mute** | Có đang tạm ngăn thông báo dù rule vẫn có trạng thái? | Bảo trì định kỳ |

**Một alert instance Firing và một notification được gửi là hai sự kiện khác nhau.** Khi kiểm thử, xem cả **rule state** lẫn **notification log/history** nếu hệ thống cung cấp.

## 5. So sánh ngưỡng màu và rule cảnh báo

| Tiêu chí | Threshold hiển thị | Alert rule |
|---|---|---|
| Mục tiêu | Hướng dẫn người xem nhận biết mức độ | Tự động kiểm tra điều kiện và tạo trạng thái cảnh báo |
| Nơi cấu hình | Panel editor → Field options/Thresholds | Alerting → Alert rules hoặc hệ thống rule quản lý tương ứng |
| Đối tượng | Field/series/giá trị đang vẽ | Query + condition + alert instance labels |
| Thời gian hoạt động | Khi panel được render/truy vấn | Theo lịch đánh giá của rule |
| Pending period | Không có cơ chế pending alert | Có thể yêu cầu điều kiện kéo dài |
| No Data/Error | Phản ánh cách panel trình bày query | Cần chính sách xử lý No Data/Error rõ ràng |
| Màu sắc | Xanh/vàng/đỏ, đường hoặc vùng ngưỡng | Có trạng thái alert, không dựa vào màu panel |
| Gửi thông báo | **Không tự gửi** | Có thể phát thông báo qua policies/contact points |
| Ảnh hưởng bởi dashboard time range | Có, theo query và cách reduce | Theo time range/window được cấu hình trong rule |
| Phân quyền | Quyền xem/sửa dashboard/folder | Quyền quản lý rule/folder, policy, contact point |
| Mục đích phiên bản hóa | Dashboard JSON/provisioning tương ứng | Rule definitions/provisioning/management tương ứng |
| Nguồn dữ liệu | Dữ liệu được panel truy vấn | Dữ liệu mà bộ đánh giá alert có thể truy vấn |
| Sửa panel threshold | Đổi cách nhìn | **Không tự sửa condition của rule** |
| Sửa alert rule | Đổi cách hệ thống cảnh báo đánh giá | **Không tự đổi threshold màu của panel** |

Lưu ý: Trong một số giao diện, có thể **khởi tạo alert rule từ một panel** hoặc dẫn link giữa rule và dashboard. Đây là **tiện ích tạo/liên kết**, không phải bảo đảm hai cấu hình sẽ luôn đồng bộ khi bạn sửa về sau.

## 6. Tình huống thực tế: panel đỏ nhưng alert chưa Firing

Giả sử panel Stat đang chọn **Last** của p95 và tô đỏ khi giá trị **từ 0,8 s trở lên**. Alert rule đánh giá **p95 > 0,8 s**, **mỗi phút một lần**, pending **5 phút**. Một sự cố giả định diễn ra:

| Thời điểm | p95 checkout | Màu Stat (threshold từ 0,8) | Tình trạng rule giả định |
|---|---:|---|---|
| 10:00 | 0,25 s | Xanh | Normal |
| 10:01 | 0,85 s | Đỏ | Pending bắt đầu nếu condition đúng ở lần evaluate |
| 10:03 | 1,05 s | Đỏ | Pending, chưa đủ 5 phút |
| 10:06 | 0,98 s | Đỏ | Có thể chuyển Firing nếu đã đúng liên tục từ khoảng 10:01 và lịch đánh giá khớp |
| 10:07 | 0,20 s | Xanh | Có thể về Normal hoặc Recovering tùy keep-firing/rule |
| 10:08 | 0,18 s | Xanh | Bình thường nếu đã phục hồi; notification có thể còn trạng thái gom nhóm |

**Các mốc trong bảng chỉ để mô tả nguyên tắc.** Thời điểm Firing thực tế phụ thuộc thời điểm rule được đánh giá, thời lượng pending, thời gian truy vấn và cách trạng thái xử lý No Data/Error. Ngưỡng màu **0,8** và điều kiện **> 0,8** cũng khác đúng tại giá trị **0,8**: panel có thể đỏ ngay mốc đó, rule vẫn chưa vượt điều kiện “lớn hơn”.

### 6.1. Có thể đỏ trong 30 giây mà không gửi cảnh báo

Nếu p95 vượt 0,8 s chỉ trong **30 giây**, người mở dashboard đúng lúc có thể thấy panel đỏ, nhưng rule đánh giá mỗi phút có thể không bắt gặp thời điểm đó, hoặc điều kiện không duy trì đủ **pending 5 phút**.

Không kết luận rule bị lỗi chỉ vì “tôi thấy đỏ mà không nhận tin”. Phải so sánh **biểu thức**, **đơn vị**, **window**, **evaluation interval** và **pending period**.

### 6.2. Có thể Firing trong khi panel xanh

Ví dụ:

- Panel đang hiển thị **Last** của p95 gộp **tất cả regions**, rule đánh giá riêng **region=apac**.
- Panel có **time range Last 24 hours**, chọn **Mean**; rule kiểm tra **Last** của query 5 phút gần nhất.
- Panel đặt threshold đỏ từ **0,8 s**, rule điều kiện vượt **0,5 s**.
- Rule có **keep firing for**; condition đã hết nhưng alert instance vẫn trong khoảng Recovering.
- Panel query bị **No data** hoặc hiển thị màu mặc định; rule có chính sách No Data riêng.

Giải pháp là kiểm tra **đúng đối tượng và phép tính** thay vì chỉ đối chiếu màu.

## 7. Cửa sổ đo, khoảng đánh giá và thời gian chờ là ba trục riêng

Ví dụ rule dùng:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      env="prod",
      service="checkout"
    }[5m])
  )
)
~~~

Và cấu hình:

~~~text
Metric window:      5 phút trong rate(...[5m])
Evaluation interval: 1 phút
Pending period:      5 phút
Alert condition:     p95 > 0.8 giây
~~~

Bốn yếu tố khác nhau:

1. **Range window [5m]**: mỗi lần tính p95 sử dụng tốc độ tăng bucket trong cửa sổ 5 phút gần nhất.
2. **Evaluation interval 1 phút**: đánh giá rule theo lịch mỗi phút.
3. **Pending period 5 phút**: condition phải duy trì qua thời gian đủ theo cấu hình trước khi Firing.
4. **Threshold 0,8 giây**: giá trị so sánh.

Nếu condition được tính từ các cửa sổ trượt **[5m]**, một đợt latency xấu ngắn có thể ảnh hưởng đến nhiều lần evaluation sau đó. Do vậy “Firing sau 5 phút” **không** có nghĩa hệ thống đã bị chậm liên tục mọi giây của 5 phút đó; nó nói về cách **các lần đánh giá condition** duy trì ở trạng thái đúng.

### 7.1. Rate và histogram phải được tính đúng

Với classic histogram:

- Tính **rate** trên từng bucket counter trước khi tổng hợp.
- Giữ nhãn **le** khi dùng **histogram_quantile**.
- Khi phân theo service/region, giữ nhãn cần thiết cùng **le** trong aggregation.
- Không lấy trung bình các p95 của instance để tạo p95 toàn service.

Nếu nguồn dùng **native histogram** hoặc loại metric khác, phải chọn biểu thức phù hợp với dữ liệu thực tế; không áp dụng nguyên công thức classic histogram một cách máy móc.

### 7.2. Truy vấn backend có thể giống nhưng thời gian không giống

Một panel dùng **$__rate_interval** có thể tự đổi cửa sổ rate theo độ phân giải và time range; một alert rule có thể dùng **[5m] cố định**. Dù tiêu đề cả hai đều là “Checkout p95”, chúng có thể trả số khác nhau.

Để so sánh, kiểm tra:

- PromQL sau khi được nội suy của panel.
- Query và expressions thực tế trong alert rule.
- Time range, query step, evaluation time và window.
- Data source, tenant, labels và filters.
- Phép reduce (Last, Mean, Max) trước điều kiện hoặc hiển thị.

## 8. Cách thiết kế một alert rule minh họa

### 8.1. Chuẩn bị đúng dữ liệu và quyền

Cần có:

- Grafana đang kết nối **Prometheus** hoặc nguồn có metric phù hợp.
- Data source cho phép bộ đánh giá rule truy vấn; một số truy vấn/plugin chỉ hỗ trợ hiển thị trong panel hoặc yêu cầu cấu hình đặc biệt cho alerting.
- Tài khoản có quyền tạo/sửa alert rules trong folder được giao. Quyền sửa dashboard **không mặc nhiên** là quyền quản trị alert.
- Một môi trường thực hành hoặc rule được phép thử nghiệm; **không gửi tin kiểm thử thật đến nhóm trực production khi chưa được phép**.

Không có đủ quyền vẫn có thể thực hiện phần **visual thresholds** và mô tả cấu hình rule trên giấy.

### 8.2. Tạo panel và ngưỡng hiển thị

1. Mở dashboard thực hành, chọn **Add visualization**.
2. Chọn Prometheus, chạy truy vấn p95 ở mục 7 với metric/labels được môi trường hỗ trợ.
3. Dùng **Time series** để xem xu hướng. Có thể thêm một **Stat** lấy giá trị Last khi cần hiển thị trạng thái hiện tại.
4. Trong **Field / Standard options**, chọn unit phản ánh giây hoặc thời lượng thực tế.
5. Ở **Thresholds**, chọn chế độ **Absolute**, cấu hình base xanh, ngưỡng **0,3** vàng, **0,8** đỏ.
6. Đối với Time series, chọn hiển thị các **đường/vùng ngưỡng** nếu giao diện hỗ trợ; đừng kỳ vọng mọi cách tô màu giống Stat.
7. Chọn **Apply → Save dashboard**, sau đó mở lại để xác nhận màu và threshold còn nguyên.

**Chú ý:** Những bước này tạo **visualization**, chưa tạo alert rule.

### 8.3. Tạo rule kiểm tra p95 theo lịch

Trong Grafana có quản lý alert rules, vào **Alerting → Alert rules → New alert rule** hoặc luồng tương đương.

1. Đặt tên có ngữ cảnh, ví dụ **checkout-prod-p95-latency-high**.
2. Chọn folder/evaluation group có quyền và lịch đánh giá phù hợp.
3. **Query A:** dùng Prometheus để tính p95 trong cửa sổ **[5m]**. Đảm bảo truy vấn được bộ đánh giá rule hỗ trợ.
4. Nếu query trả time series nhiều điểm, dùng biểu thức **Reduce → Last** hoặc chọn cách điều kiện phù hợp để nhận một giá trị tại lần đánh giá. Tên expression có thể là **B**.
5. Tạo biểu thức/điều kiện **Threshold → Is above 0.8** trên giá trị được giảm hoặc condition tương đương. Không nhập 800 nếu query trả giây.
6. Đặt **evaluation interval = 1m**, **pending period = 5m** cho ví dụ. Chọn keep-firing/recovery nếu thực sự có yêu cầu chống flapping.
7. Cấu hình xử lý **No Data** và **Error** một cách chủ đích theo chính sách của hệ thống.
8. Thêm labels như **service=checkout**, **env=prod**, **severity=warning** và annotations nói rõ mục đích, query, runbook/dashboard.
9. Lưu rule, dùng **Preview / Test rule** nếu phiên bản cung cấp, xem kết quả query và trạng thái.
10. Chỉ định tuyến notification đến **contact point thử nghiệm đã được cho phép**, hoặc dừng ở khâu cấu hình rule khi lab không được gửi thông báo.

**Quan trọng:** Cách nhập **A/B/Threshold**, giao diện preview và chỗ chọn pending có thể thay đổi theo phiên bản Grafana. Mục tiêu cần kiểm chứng là **query → một condition có giá trị có thể so sánh → lịch đánh giá → trạng thái → đường định tuyến**, không phải thuộc lòng tên nút.

### 8.4. Kiểm tra rule và notification riêng biệt

Sau khi lưu:

- Xác minh rule **không bị paused** và đã được đặt vào evaluation group hoạt động.
- Xem **rule details / state history**, nếu được hỗ trợ, để xác nhận kết quả đánh giá.
- Xác minh notification policy có thể match các labels của alert instance.
- Kiểm tra contact point, quyền, lịch tắt thông báo và thông báo thử nếu được phép.
- Không kết luận “rule không chạy” chỉ vì chưa có email: cảnh báo có thể đang Pending, chưa có route, bị silence/mute, đã được grouped hoặc lỗi gửi.

## 9. Ví dụ cảnh báo up: ngưỡng 0 và dữ liệu thiếu

Một cách học khác dễ quan sát là metric **up** do Prometheus tạo khi scrape target:

~~~promql
up{job="checkout"}
~~~

Thông thường **1** = scrape thành công, **0** = scrape thất bại đối với target đang được theo dõi. Khi panel Stat dùng **Last**, có thể đặt:

| Kết quả | Màu trực quan đề xuất | Ngữ nghĩa |
|---|---|---|
| **up=1** | Xanh | Lần scrape gần nhất thành công |
| **up=0** | Đỏ | Lần scrape gần nhất thất bại |
| **No data** | Thể hiện riêng, không đánh đồng 0 | Có thể mất target, nhãn sai, mất dữ liệu |

Ví dụ, chọn threshold base đỏ và bậc **1** xanh cho field **up** trong **Absolute** mode. Nếu query trả nhiều series theo **instance**, Stat có thể hiển thị nhiều giá trị; cần gắn legend theo nhãn instance.

### 9.1. Điều kiện alert cho từng target

Cấu hình rule minh họa:

~~~text
Query A: up{job="checkout"}
Reduce B: Last
Condition C: B is below 1
Evaluation interval: 1 phút
Pending period: 2 phút
~~~

Nếu query trả nhiều instance và rule được cấu hình giữ labels theo từng series, mỗi target có thể tạo **một alert instance riêng**. Đừng gộp tất cả target trước khi kiểm tra nếu mục tiêu là phát hiện target cụ thể nào bị down.

**Điểm quan trọng:** Khi target biến mất khỏi service discovery, **up có thể không còn series** thay vì chuyển từ 1 sang 0. Nếu rule chỉ kiểm tra **up < 1**, cần xử lý No Data và kiểm kê target kỳ vọng một cách độc lập. Không mặc nhiên biến No Data thành 0, vì điều đó có thể gây cảnh báo sai hoặc che nguồn lỗi giám sát.

### 9.2. Alert cho mất dữ liệu là nhu cầu khác

Nếu tổ chức cần báo động khi **không có bất kỳ mẫu up phù hợp nào trong 5 phút**, có thể xem xét biểu thức:

~~~promql
absent_over_time(up{job="checkout"}[5m])
~~~

Biểu thức có thể trả tín hiệu khi **toàn bộ selector không có series có mẫu** trong cửa sổ; nó **không** tự phát hiện từng instance mất nếu vẫn còn instance khác có dữ liệu. Mục tiêu theo dõi **đủ các target được kỳ vọng** đòi hỏi một nguồn biết danh sách target mong đợi hoặc truy vấn theo các nhãn định danh ổn định.

## 10. Ví dụ tỷ lệ lỗi: thang 0–1 hay 0–100?

Giả sử counter **http_requests_total** có labels **env**, **service**, **status**. Tỷ lệ HTTP 5xx của checkout:

~~~promql
sum(
  rate(http_requests_total{
    env="prod",
    service="checkout",
    status=~"5.."
  }[5m])
)
/
sum(
  rate(http_requests_total{
    env="prod",
    service="checkout"
  }[5m])
)
~~~

Kết quả là số **0–1** khi mẫu số có dữ liệu và khác 0. Ví dụ **0,05** nghĩa là **5%**.

| Mục tiêu | Nếu query trả 0–1 | Nếu query trả 0–100 |
|---|---|---|
| Giá trị 5% | 0,05 | 5 |
| Threshold panel đỏ từ 5% | 0,05 | 5 |
| Alert condition lớn hơn 5% | > 0,05 | > 5 |
| Unit Grafana phù hợp | Percent (0.0–1.0) | Percent (0–100) |

**Lỗi nguy hiểm:** Panel dùng **Percent (0.0–1.0)** hiển thị 7% từ raw **0,07**, nhưng alert rule lại đặt condition **> 5**. Rule này sẽ không Firing với giá trị raw thông thường trong 0–1 dù panel đang đỏ.

### 10.1. Không chỉ kiểm tra tỷ lệ

Một service xử lý 1 request trong 5 phút, trong đó 1 request lỗi, có tỷ lệ lỗi **100%** nhưng quy mô rất nhỏ. Một service có 10.000 request lỗi trong 1 triệu request có tỷ lệ lỗi **1%** nhưng tác động có thể lớn.

Khi thiết kế cảnh báo, nên xem:

- **Error ratio** và **traffic/denominator** cùng phạm vi, cùng thời gian.
- Mức ảnh hưởng đến người dùng, SLO và error budget.
- Rule có cần thêm điều kiện **minimum traffic**, burn rate hoặc chính sách low traffic không.
- Dữ liệu **No Data** hoặc phép chia cho mẫu số bằng 0 phải xử lý có chủ đích; không tự biến thành 0% rồi khẳng định “không có lỗi”.

### 10.2. Không lấy trung bình các tỷ lệ khác trọng số

Với hai region, mỗi region có số request khác nhau, tỷ lệ lỗi toàn hệ thống phải tính từ **tổng số lỗi / tổng số request** trong cùng phạm vi. Không dùng **Mean** của các error ratios theo region để làm tỷ lệ chung nếu không có trọng số phù hợp.

Tương tự, không lấy trung bình các p95 của instance để thành p95 toàn service. Alert logic càng phức tạp càng cần thống nhất định nghĩa metric trước khi đặt threshold.

## 11. Pending, Recovering và chống nhiễu cảnh báo

### 11.1. Pending period giải quyết điều gì?

Giả sử rule **p95 > 0,8 s**, đánh giá mỗi phút:

| Diễn biến | Với pending 0 phút | Với pending 5 phút |
|---|---|---|
| Chỉ một lần đánh giá vượt 0,8 s | Có thể chuyển Firing ngay | Chỉ Pending, không đủ thời gian |
| Nhiều lần đánh giá liên tục vượt ngưỡng | Firing từ sớm | Firing sau khi duy trì đủ lâu |
| Điều kiện dao động trên/dưới ngưỡng | Có thể flapping | Pending có thể reset khi điều kiện hết |
| Backend No Data trong quá trình Pending | Phụ thuộc policy No Data | Không thể giả định luôn tiếp tục đếm Pending |

Pending giúp tránh nhiễu khi chỉ muốn báo động một trạng thái đủ lâu, nhưng **có thể làm chậm cảnh báo**. Với sự cố nghiêm trọng kéo dài 30 giây, một pending 5 phút có thể khiến rule không Firing; cần thiết kế theo mức độ tác động thật, không áp chung một giá trị.

### 11.2. Keep firing for và recovery

Ở các phiên bản/cấu hình hỗ trợ **keep firing for**, alert instance có thể duy trì khoảng **Recovering** sau khi condition trở lại bình thường trước khi về Normal. Điều này giúp tránh các chu kỳ Firing/Normal liên tục quanh ngưỡng.

**Keep firing for không có nghĩa panel vẫn đỏ.** Panel có thể đang xanh theo số liệu mới, trong khi rule giữ trạng thái để xác định việc phục hồi đã ổn định. Ngoài ra, **recovery threshold** (khi có) là một cơ chế khác: có thể đặt ngưỡng để thoát trạng thái khác ngưỡng kích hoạt, giúp giảm flapping.

### 11.3. Không coi một mẫu vượt ngưỡng là toàn bộ trạng thái sự cố

Cần ghi lại:

- Độ dài **range window** dùng trong metric query.
- Chu kỳ **evaluation interval**.
- **Pending period** và keep-firing/recovery nếu có.
- Chính sách **No Data/Error**.
- Cách thời gian bị trễ do ingestion hoặc sampling.

Nếu không, người đọc postmortem có thể suy sai rằng “hệ thống bắt đầu lỗi lúc 10:06” chỉ vì rule chuyển Firing lúc đó; điều kiện thực tế có thể đã xấu từ trước, và mỗi lần đánh giá lại sử dụng một cửa sổ quá khứ.

## 12. No Data và Error: không vẽ xanh để che dữ liệu thiếu

### 12.1. Hai loại bất thường

- **No Data:** Query không trả dữ liệu đáp ứng điều kiện đánh giá hoặc kết quả rỗng. Có thể do metric vắng, nhãn thay đổi, mất scrape, hết retention, traffic không tồn tại…
- **Error / execution failure:** Rule không đánh giá thành công vì query lỗi, timeout, data source unavailable hoặc lỗi xử lý.

Tùy phiên bản/cấu hình Grafana Alerting, có thể điều chỉnh cách trạng thái khi No Data/Error được diễn giải hoặc tạo alert instance chuyên biệt. Cần kiểm tra cách rule cụ thể của lab xử lý; không mặc định mọi No Data đều là **Normal**, hay mọi Error đều là **Firing**.

### 12.2. Panel threshold không giải quyết mất dữ liệu

Khi panel hiển thị **No data**, ngưỡng màu xanh/đỏ không thể biến “không quan sát được” thành “đã chứng minh khỏe”. Việc dùng **value mapping** để hiện một chuỗi màu sắc riêng chỉ giúp người xem nhận diện trạng thái, **không biến nó thành kiểm tra tự động**.

Đặc biệt với availability hoặc error-rate alert:

1. Theo dõi tình trạng **scrape/collector/data source** riêng.
2. Hiểu khi nào query thực sự trả **0**, khi nào không có series.
3. Nếu dùng log rate từ Loki, **không có log ERROR** có thể là bình thường, nhưng cũng có thể là pipeline không hoạt động.
4. Nếu tracing bị sampling, **không tìm thấy trace** không tự chứng minh request không tồn tại.
5. Định nghĩa chính sách rule No Data/Error theo mục tiêu bảo vệ hệ thống và rủi ro báo động giả.

### 12.3. No Data không nên được “sửa” bằng phép điền 0 tùy tiện

Một transformation trong panel **Fill missing with 0** có thể làm màu Stat thành xanh khi tỷ lệ lỗi không có dữ liệu; đó là hành động đổi cách xử lý kết quả panel, không tạo ra bằng chứng dịch vụ khỏe. Tương tự, một alert rule dùng **or vector(0)** thiếu cân nhắc có thể che mất mất scrape. Muốn dùng giá trị mặc định, cần định nghĩa rõ điều kiện **dữ liệu vắng vì không có sự kiện** và tình huống **mất năng lực quan sát**.

## 13. Từ Firing đến thông báo: đường đi riêng

~~~mermaid
flowchart LR
    A["Alert instance Firing"] --> B["Notification policy<br/>match labels, group, timing"]
    B --> C{"Có silence/mute<br/>hoặc chính sách khác?"}
    C -- "Bị tạm ngưng" --> D["Không gửi theo policy<br/>dù state vẫn tồn tại"]
    C -- "Được phép gửi" --> E["Contact point"]
    E --> F["Email / chat / webhook..."]
    F --> G["Người trực nhận và xử lý"]
~~~

**Notification policy** thường quyết định những alert instances nào được gửi tới contact point nào, có được gom nhóm, lặp lại hoặc trì hoãn theo chính sách không. **Contact point** mô tả đích và cách gửi. **Silence** hay **mute timing** tác động lên thông báo trong một khoảng/tình huống nhất định.

Không nên coi **đường màu đỏ** trên dashboard là một notification. Ngay cả **rule Firing** cũng không bảo đảm người trực đã nhận tin, vì còn chính sách định tuyến và trạng thái gửi.

### 13.1. Khi kiểm tra “không nhận được cảnh báo”

Thứ tự kiểm tra hợp lý:

1. Rule đã tạo và **enabled** chưa?
2. Query và condition thực sự trả kết quả thế nào ở các mốc đánh giá?
3. Alert instance ở **Normal**, **Pending**, **Firing**, **Recovering**, **No Data** hay **Error**?
4. Notification policy có match đúng labels và severity không?
5. Có silence, mute timing, gom nhóm, thời gian chờ hoặc policy tạm ngưng nào không?
6. Contact point có hợp lệ, đã được phép và gửi thử thành công (nếu được phép) không?
7. Có sự kiện gửi thất bại hoặc vấn đề mạng/quyền truy cập tại hệ thống nhận không?

Không nên vội tăng độ nhạy condition chỉ để “ép có email” khi chưa kiểm tra đường định tuyến.

### 13.2. Alert instances nhiều chiều và nguy cơ nhiều thông báo

Ví dụ:

~~~promql
sum by (service, region) (
  rate(http_requests_total{
    env="prod",
    status=~"5.."
  }[5m])
)
~~~

Có thể tạo nhiều series theo **service** và **region**; nếu rule giữ các labels đó, một lần query có thể sinh **nhiều alert instances** độc lập, tùy condition và cách đánh giá.

Ưu điểm: nhận biết region nào có vấn đề. Rủi ro: hàng trăm regions/instances có thể tạo quá nhiều cảnh báo. Cần chọn **labels ổn định**, tránh cardinality cao như request ID, gom nhóm notification hợp lý và chỉ mở rộng chiều khi người trực thực sự hành động được theo chiều đó.

## 14. Liên kết panel, cảnh báo, logs và traces

Một hệ thống observability có thể dùng cùng ngữ cảnh **service=checkout, env=prod, region=apac** cho:

- Panel **Time series** của p95/error ratio.
- Alert rule có labels chứa service, environment và region khi phù hợp.
- Dashboard link hoặc runbook URL trong annotation.
- Explore Loki để xem log lỗi quanh thời điểm condition tăng.
- Tempo trace view để mở trace ID từ exemplar hoặc log khi có liên kết.

Khi một alert Firing, người trực nên thấy **tại sao condition bị coi là đúng**, **lúc nào nó bắt đầu**, và **mở được dashboard ở time range bao trùm cửa sổ metric**. Nếu query alert dùng **rate(...[5m])**, con số tại 10:05 có thể phản ánh lỗi xảy ra trong các phút trước; data link không nên chỉ mở đúng một giây tại 10:05.

**Không gửi thông tin bí mật** như token, cookie hoặc credential vào labels/annotations, dashboard URL hay notification template.

### 14.1. Dashboard và alert rule có thể được provisioning riêng

Dashboard JSON/file provisioning và rule provisioning/API là các cấu hình có vòng đời khác nhau. Cập nhật ngưỡng màu trong dashboard được provisioning **không tự động đồng bộ** giá trị điều kiện trong alert rule được quản lý riêng.

Nếu tổ chức dùng GitOps/provisioning, nên lưu **tài liệu nguồn chung về ngưỡng/SLI/SLO**, kiểm tra consistency qua review hoặc test, và khai báo rõ nơi nào là **source of truth** của alert condition. Không sửa rule production chỉ vì muốn màu dashboard khớp nếu chưa được chủ sở hữu dịch vụ xác nhận.

## 15. Thực hành: cùng một metric, hai cấu hình khác nhau

Bài thực hành chia hai phần: **panel threshold** ai có quyền sửa dashboard có thể làm; **alert rule** chỉ làm khi có quyền và được phép tạo rule thử nghiệm.

### 15.1. Phần A — Cấu hình màu của panel

1. Mở Grafana, chọn dashboard thực hành hoặc tạo mới.
2. Chọn Prometheus đã được cấp.
3. Dùng query có dữ liệu. Nếu chưa có histogram latency, có thể dùng **up** để tập thao tác cơ bản:

~~~promql
up
~~~

4. Chọn **Stat**. Nếu trả nhiều series, chọn một target cụ thể dựa trên nhãn đang tồn tại hoặc hiển thị nhiều Stat theo instance và đặt legend rõ.
5. Chọn calculation **Last not null** nếu cần giá trị cuối có sẵn; ghi rõ việc này có thể bỏ qua mốc gần nhất đang thiếu dữ liệu.
6. Đặt thresholds **Absolute**: base đỏ, bậc **1** xanh (cho metric up).
7. Quan sát: khi query có 1, Stat xanh; khi query có 0, Stat đỏ (nếu dữ liệu thực có 0); nếu No Data, xem trạng thái khác biệt.
8. Chọn **Apply → Save dashboard → mở lại** để xác nhận cấu hình được lưu.

**Mục tiêu:** Chứng minh đổi màu không tạo alert rule hoặc thông báo.

### 15.2. Phần B — Thiết kế rule tương ứng trên giấy hoặc trong lab

Viết cấu hình dự kiến:

~~~text
Rule name: checkout-target-scrape-failed
Query A: up{job="checkout"}        (thay nhãn theo lab thực tế)
Reduce B: Last
Condition: B < 1
Evaluation interval: 1 minute
Pending period: 2 minutes
No Data/Error: ghi rõ chính sách được chọn
Labels: service=checkout, env=lab, severity=warning
Notification: chỉ dùng contact point thử nghiệm được cho phép
~~~

Nếu có quyền tạo rule và môi trường cho phép, vào **Alerting → Alert rules** và cấu hình theo các bước ở mục 8. Nếu không, chỉ hoàn thành mô tả và thảo luận; không cần thay đổi alerting production.

### 15.3. Phần C — Đối chiếu kết quả

Ghi vào bảng:

| Kiểm tra | Panel threshold | Alert rule |
|---|---|---|
| Nơi cấu hình | Field options/Thresholds | Alerting/Alert rules |
| Giá trị input | Giá trị Stat đang reduce | Query/expression của evaluator |
| Mốc đỏ / điều kiện | base đỏ, 1 xanh | B < 1 |
| Chạy khi không ai xem dashboard? | Không cần render | Có, nếu rule đang enabled và hệ thống đánh giá hoạt động |
| Có pending? | Không | Có, 2 phút |
| Có trạng thái No Data/Error riêng? | Phụ thuộc cách panel hiển thị | Có xử lý trạng thái theo policy rule |
| Có notification? | Không | Chỉ theo policies/contact points khi Firing và được định tuyến |
| Có thay đổi lẫn nhau khi sửa? | Không tự đồng bộ | Không tự đồng bộ |

### 15.4. Phần D — Kiểm chứng an toàn

Nếu lab có các alert rule được phép thử nghiệm:

1. Dùng **Preview/Test** để xác minh condition mà không gây notification không được phép.
2. Kiểm tra **alert rule state** trong lần evaluation gần nhất.
3. Chỉ khi người quản trị cho phép, dùng contact point **kiểm thử** để xác minh đường notification.
4. Khôi phục cấu hình lab hoặc disable/xóa rule thử nghiệm theo quy trình được giao.
5. Không làm ngưng scrape service hoặc tạo lỗi thật trên production chỉ để khiến rule Firing.

## 16. Checklist xử lý khi màu và alert không khớp

| Triệu chứng | Nguyên nhân có thể | Kiểm tra/khắc phục |
|---|---|---|
| Panel đỏ nhưng không có alert | Chỉ có visual threshold, chưa tạo rule | Kiểm tra Alerting → Alert rules |
| Panel đỏ nhưng rule Normal | Query, unit, threshold hoặc time range khác nhau | So sánh raw values và condition |
| Panel đỏ nhưng rule Pending | Chưa đủ pending period | Kiểm tra lịch đánh giá và thời gian duy trì condition |
| Panel đỏ tại 0,8 s nhưng rule dùng >0,8 | Khác biệt **>=** so với **>** | Chốt rõ toán tử so sánh |
| Panel hiển thị 7% nhưng rule condition >5 không Firing | Query trả 0,07, nhầm 0–1 với 0–100 | Đồng nhất đơn vị và thang |
| Panel xanh nhưng rule Firing | Rule dùng labels khác hoặc keep firing | Xem series/labels, condition và trạng thái rule |
| Panel xanh khi No Data | Last not null/value mapping hoặc thiếu dữ liệu | Kiểm tra No Data và metric sức khỏe dữ liệu |
| Rule Firing nhưng không có tin | Notification route, silence/mute, contact point, grouping hoặc lỗi gửi | Kiểm tra policy, logs/history |
| Không tạo được rule từ panel | Chưa có quyền hoặc query/data source không hỗ trợ alerting | Kiểm tra folder RBAC và khả năng evaluator |
| Một rule phát quá nhiều instances | Grouping labels quá chi tiết/cardinality cao | Giảm chiều không cần thiết, điều chỉnh notification grouping |
| Cảnh báo p95 khác màu panel | Khác window/aggregation/query | So sánh histogram query và reducer |
| Alert thoát Firing nhưng dashboard vẫn đỏ | Time range/Mean/Max vẫn phản ánh sự cố quá khứ | Kiểm tra reducer và khung thời gian panel |
| Thay ngưỡng dashboard không đổi rule | Hai cấu hình độc lập | Cập nhật/kiểm thử cả hai theo quy trình quản lý |
| Log ERROR không xuất hiện nhưng alert vẫn Firing | Alert có thể dựa metrics; log query không khớp hoặc ingest chậm | Kiểm tra Loki labels, log level, trace ID và thời gian |
| Rule gặp Error/No Data mà không phát thông báo như mong muốn | Chính sách No Data/Error không đúng | Xem rule settings, dữ liệu gốc và notification policies |

## 17. Tình huống vận hành: 5xx tăng sau deployment

Giả sử checkout triển khai phiên bản mới lúc **14:05**. Panel error ratio chuyển đỏ ở **14:06**, alert instance chỉ Firing lúc **14:11**, và người trực nhận notification lúc **14:12**. Cách giải thích có kiểm chứng:

1. **14:06:** Panel threshold đang đọc một giá trị vượt ngưỡng; thời gian/màu của UI phụ thuộc refresh và reducer.
2. **14:06–14:11:** Rule có thể đang **Pending** nếu condition duy trì và pending 5 phút; cần xem state history thật để khẳng định.
3. **14:11:** Rule có thể chuyển Firing theo lịch đánh giá; đây là thời điểm **trạng thái**, không nhất thiết là lúc lỗi đầu tiên xảy ra.
4. **14:12:** Notification được gửi/nhận sau thời gian routing/grouping và hệ thống nhận; cần xem log/historic notification để xác minh.

Trong điều tra, người trực kiểm tra **traffic, HTTP 5xx requests/s, error ratio**, rồi mở **Loki logs** trong đoạn trước 14:06 và **Tempo traces** có trace ID liên quan. Chỉ từ hai đường cùng tăng không kết luận deployment là nguyên nhân; cần đối chiếu version, dependency và các request bị ảnh hưởng.

Một postmortem tốt ghi tách bốn mốc: **bắt đầu tín hiệu xấu**, **panel thể hiện bất thường**, **rule chuyển Firing**, **notification đến người trực**. Điều này giúp đánh giá đúng khả năng phát hiện, không nhầm vấn đề dashboard với vấn đề alerting.

## 18. Câu hỏi tự kiểm tra

**Câu 1.** Bạn đặt threshold đỏ từ 90% trên panel Gauge. Grafana có tự gửi thông báo khi Gauge đỏ không?

**Câu 2.** Alert rule chạy mỗi 1 phút, condition p95 > 800 ms, pending 5 phút. Người xem thấy Stat đỏ trong 1 phút rồi xanh. Rule có chắc đã Firing không?

**Câu 3.** PromQL trả error ratio bằng 0,08. Unit panel là Percent (0.0–1.0) và hiển thị 8%. Condition rule **> 5** có đúng để phát cảnh báo trên 5% không?

**Câu 4.** Rule ở trạng thái Firing nhưng không có email. Ba nhóm nguyên nhân cần kiểm tra là gì?

**Câu 5.** Một target không còn nằm trong service discovery; query **up{job="checkout"}** không còn series của target đó. Có thể khẳng định rule **up < 1** sẽ phát hiện chính xác target biến mất không?

**Câu 6.** Vì sao panel p95 màu xanh nhưng rule p95 vẫn Firing khi dùng keep-firing?

**Câu 7.** Khi sửa threshold màu của một dashboard được provisioning, condition của alert rule được provisioning riêng có tự cập nhật không?

**Câu 8.** Màu đỏ dựa trên **Max** của dữ liệu 24 giờ có giống rule kiểm tra **Last** của 5 phút gần nhất không?

### Đáp án gợi ý

1. **Không.** Threshold hiển thị chỉ là cấu hình visualization; muốn tự động cảnh báo phải có rule và đường notification.
2. **Không chắc.** Pending 5 phút có thể không đủ điều kiện để Firing; phải xem các lần evaluate và chính sách No Data/Error.
3. **Sai.** Với tỷ lệ raw 0–1, condition đúng là **> 0,05**, không phải > 5.
4. Kiểm tra **trạng thái và lịch sử rule**, **notification policies/silences/mute/grouping**, **contact point và lỗi gửi**.
5. **Không.** Target mất khỏi discovery có thể không trả series; phải có chính sách No Data và nguồn kiểm kê target được kỳ vọng.
6. Rule có thể đang **Recovering**, giữ trạng thái trước khi về Normal; hoặc hai nơi đang dùng query/labels/window khác nhau.
7. **Không.** Hai cấu hình có vòng đời riêng, phải duy trì nhất quán bằng quy trình quản lý.
8. **Không.** Hai phép reduce và hai khung thời gian trả lời câu hỏi khác nhau; phải thống nhất ý nghĩa trước khi so sánh.

## 19. Checklist bàn giao dashboard và cảnh báo

- [ ] Tôi phân biệt được **threshold hiển thị**, **alert condition**, **alert state** và **notification**.
- [ ] Tôi ghi rõ metric, labels, thời gian và đơn vị trước khi chọn màu/ngưỡng.
- [ ] Tôi không nhầm **percent 0–1** với **percent 0–100**, **seconds** với **milliseconds**.
- [ ] Tôi xác nhận panel **Last/Mean/Max** có ý nghĩa đúng với tiêu đề.
- [ ] Tôi kiểm tra query alert thực tế, các expressions và toán tử **> / >= / <**.
- [ ] Tôi thiết kế **evaluation interval**, **pending period** và recovery/keep-firing theo mục tiêu.
- [ ] Tôi phân biệt **No Data** và **Error** với giá trị đo bằng 0.
- [ ] Tôi không coi màu đỏ là một thông báo hay Firing là bằng chứng thông báo đã tới.
- [ ] Tôi kiểm tra **labels**, **notification policies**, **contact points**, mute/silence khi được phép.
- [ ] Tôi có đường dẫn dashboard/runbook và kế hoạch điều tra logs/traces khi alert xảy ra.
- [ ] Tôi tránh cardinality không cần thiết và alert storm.
- [ ] Tôi kiểm thử trong lab, không kích hoạt cảnh báo production không được phép.
- [ ] Tôi quản lý ngưỡng panel và condition rule như **hai cấu hình** phải được review riêng.
- [ ] Tôi đã lưu dashboard và rule theo quyền được cấp, mở lại và kiểm tra trạng thái thực tế.

## 20. Ghi nhớ

**Màu threshold trên panel** giúp con người **đọc giá trị đang được hiển thị**. **Alert rule** định nghĩa **điều kiện được kiểm tra theo lịch**, với pending/recovery, No Data/Error, alert instances và khả năng định tuyến notifications. Màu đỏ có thể xuất hiện **trước** khi rule Firing, **mà không có rule**, hoặc **khác** trạng thái rule do query/labels/window/reducer khác nhau.

Khi xây hệ thống observability bằng Grafana, hãy viết rõ **chỉ số và phép tính tại backend**, sau đó thiết kế **hai lớp riêng**: lớp trình bày cho dashboard và lớp cảnh báo tự động cho người trực. Chỉ sau khi kiểm tra cả **query**, **ngưỡng/đơn vị**, **lịch đánh giá**, **trạng thái** và **đường thông báo** mới có thể khẳng định hệ thống vừa cho thấy vấn đề vừa cảnh báo đúng lúc.
