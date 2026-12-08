# Chọn thang màu, trục và khoảng giá trị để đọc đúng heatmap

## 1. Mục tiêu và bối cảnh

Trong chương **Phân bố và trạng thái** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học thiết kế dashboard để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Một biểu đồ Time series cho biết độ trễ p95 tăng lúc nào, nhưng chưa cho thấy **toàn bộ phân bố các request**: bao nhiêu request nhanh, bao nhiêu request chậm, dải giá trị có dịch chuyển không, và phần “đuôi” của phân bố có thay đổi không. **Heatmap** là cách nhìn hữu ích cho những câu hỏi đó.

Điều khó nhất không phải bật panel Heatmap, mà là hiểu ba quyết định trực quan:

1. **Thang màu (color scale):** màu diễn tả số lượng, tốc độ hay mật độ? Chọn tuyến tính, căn bậc hai hay logarithmic như thế nào để không che khuất những nhóm hiếm?
2. **Trục (axes):** trục X đang biểu diễn thời gian theo múi giờ nào, trục Y là bucket của đại lượng nào, dùng tuyến tính hay logarithmic và đơn vị gì?
3. **Khoảng giá trị (ranges):** giữ dải trục, biên bucket, khoảng thời gian và giới hạn thang màu ra sao để không bỏ mất đuôi phân bố hoặc làm hai heatmap trông khác nhau dù số liệu giống nhau?

Sau bài, người học có thể đọc một heatmap đúng ngữ nghĩa, cấu hình một panel từ dữ liệu histogram phù hợp, so sánh hai giai đoạn một cách công bằng, phát hiện các bẫy thường gặp và dùng Explore để đối chiếu với logs/traces khi thấy một dải độ trễ bất thường.

**Tình huống xuyên suốt:** dashboard của service `checkout` cần phân tích thời gian xử lý HTTP request. Khoảng 14:10, p95 latency tăng. Người trực vận hành muốn biết phần lớn request đều chậm lên, hay chỉ một nhóm nhỏ rơi vào khoảng 1–5 giây. Heatmap của **phân bố latency theo thời gian** giúp phân biệt hai tình huống đó.

> Ví dụ dùng các tên metric, label, bucket và giá trị **minh họa**. Chúng chỉ có kết quả khi backend thực sự thu thập những metric tương ứng. Không có dữ liệu nguồn, heatmap không tự sinh ra latency, logs hay traces.

## 2. Heatmap mã hóa thông tin như thế nào?

Một heatmap về độ trễ thường chia dữ liệu thành các ô (*cells*) theo **hai chiều**: thời gian và dải giá trị. **Màu** của mỗi ô diễn tả một đại lượng thứ ba, thường là **số quan sát** hoặc **tốc độ quan sát** nằm trong dải tương ứng.

| Thành phần | Ý nghĩa trong heatmap latency | Ví dụ |
|---|---|---|
| **Trục X** | Mốc thời gian hoặc cửa sổ thời gian | 14:00, 14:05, 14:10 |
| **Trục Y** | Dải giá trị được chia thành các bucket | 0–100 ms, 100–300 ms, 300 ms–1 s |
| **Ô (cell)** | Giao giữa một thời điểm/cửa sổ và một bucket | Số request 300 ms–1 s trong 5 phút |
| **Màu** | Mức lớn nhỏ của số lượng/tốc độ/mật độ tại ô | Màu đậm hơn = nhiều quan sát hơn |
| **Legend/thang màu** | Ánh xạ màu thành các con số có đơn vị | 0, 10, 50, 100 requests/5m |

Một ô có màu đậm ở khoảng **50–100 ms** thường cho biết nhiều request nằm trong dải nhanh đó. Nó **không** có nghĩa những request ấy “nguy hiểm” hay “nóng”. Màu chỉ có ý nghĩa sau khi đọc **legend và phép tính của query**.

### 2.1. Hình dung lưới dữ liệu

Giả sử các cột thời gian đều biểu diễn một cửa sổ 5 phút và mỗi ô là **số request** trong dải độ trễ:

| Bucket latency | 14:00–14:05 | 14:05–14:10 | 14:10–14:15 |
|---|---:|---:|---:|
| 1–5 s | 2 | 3 | 35 |
| 300 ms–1 s | 18 | 21 | 80 |
| 100–300 ms | 110 | 106 | 105 |
| 0–100 ms | 370 | 370 | 280 |
| **Tổng** | **500** | **500** | **500** |

Trong giai đoạn cuối, tổng lưu lượng vẫn 500 requests/5m nhưng số request ở bucket **trên 300 ms** đã tăng rõ. Nếu chỉ nhìn một Stat **tổng requests**, sự dịch chuyển ấy có thể bị bỏ qua. Heatmap cho biết phân bố chuyển lên vùng độ trễ cao trong khi tổng tải không đổi.

Nếu tổng lưu lượng cũng tăng gấp 10, heatmap dùng **số lượng tuyệt đối** có thể đậm lên ở mọi bucket dù **tỷ trọng** request chậm không đổi. Vì vậy cần xác định đang trả lời câu hỏi “bao nhiêu request?” hay “bao nhiêu phần trăm request?”.

### 2.2. Phân biệt heatmap với những visualization gần giống

| Visualization | Dùng để đọc | Khi không nên thay thế cho heatmap |
|---|---|---|
| **Time series** | Giá trị của một hoặc vài series theo thời gian; p50/p95/p99 | Chỉ vài phân vị không thể hiện toàn bộ hình dạng phân bố |
| **Histogram** | Phân bố của một tập giá trị trong khoảng phân tích, thường không nhấn thời điểm | Không cho thấy khi nào một dải giá trị bắt đầu tăng |
| **Heatmap** | Mật độ/số lượng theo **thời gian × dải giá trị** | Không nên dùng để biểu diễn trạng thái rời rạc một-một |
| **State timeline / Status history** | Các trạng thái OK/WARN/ERROR, deploy, health trong từng khoảng | Trạng thái là danh mục, không phải bucket của đại lượng liên tục |
| **Table** | Giá trị và nhãn chính xác, top N, số lượng theo nhóm | Khó nhận ra bằng mắt cấu trúc phân bố biến đổi liên tục |

Ví dụ, một trạng thái pod có các giá trị **Ready**, **NotReady** và **Unknown** nên được xem xét bằng State timeline/Status history, không tự chuyển thành ba bucket latency. Ngược lại, một histogram latency có nhiều bucket là đầu vào tự nhiên cho heatmap.

## 3. Chọn đúng dữ liệu trước khi chọn màu

Một heatmap không thể đọc đúng nếu người tạo chưa nắm **dữ liệu mỗi ô đại diện điều gì**. Ba dạng thường gặp là:

1. **Raw observations:** mỗi request/log/trace có một thời điểm và một giá trị như `duration_ms`. Backend hoặc Grafana phải **bucket hóa** các quan sát thành hai chiều.
2. **Bucket counts:** backend đã trả các bucket **không chồng lắp** với số quan sát của mỗi bucket cho từng khoảng thời gian.
3. **Cumulative histogram buckets:** một hệ thống như Prometheus classic histogram trả series lũy tích `le`. Phải xử lý đúng tính **lũy tích**, không vẽ từng bucket `le` như số độc lập.

### 3.1. Dữ liệu histogram Prometheus cổ điển

Một classic histogram về request duration thường cung cấp:

- `http_request_duration_seconds_bucket{le="0.1"}`: tổng số request từ lúc bắt đầu được quan sát có latency **≤0,1 s**.
- `..._bucket{le="0.3"}`: tổng số request có latency **≤0,3 s**.
- `..._bucket{le="1"}`: tổng số request có latency **≤1 s**.
- `..._bucket{le="+Inf"}`: tổng số request mọi độ trễ đã được đếm.
- Các series `_sum` và `_count` phục vụ tổng thời lượng và số quan sát; chúng **không** thay cho các bucket khi cần xem phân bố.

Trong Prometheus, những metric `_bucket` classic thường là **counter**. Dùng `rate()` hoặc `increase()` để tính biến thiên theo cửa sổ trước khi biến thành heatmap, thay vì tô màu counter tăng tích lũy từ khi ứng dụng khởi động.

Ví dụ **tốc độ lũy tích theo ngưỡng**:

~~~promql
sum by (le) (
  rate(
    http_request_duration_seconds_bucket{service="checkout"}[5m]
  )
)
~~~

Biểu thức trả về tốc độ request/giây **có latency ≤ mỗi giá trị `le`**, chứ **chưa** phải tốc độ của từng **dải không chồng lắp**. Muốn hiển thị heatmap đúng, dùng **chế độ Format as Heatmap / dữ liệu histogram buckets** của plugin Grafana–Prometheus nếu phiên bản hỗ trợ, và xác nhận cách plugin chuyển bucket lũy tích thành phân bố ô. Nếu pipeline/plugin không tự chuyển đổi, cần thực hiện phép **lấy hiệu giữa các bucket lũy tích liên tiếp** bằng cơ chế chuyển đổi phù hợp trước khi dùng số ô.

**Không áp dụng thêm phép lấy hiệu thủ công** nếu plugin đã xử lý lũy tích, vì như vậy sẽ biến đổi dữ liệu **hai lần**. Hãy kiểm tra query inspector và legend của ô để xác nhận mỗi ô thực sự đại diện cho một dải.

### 3.2. Minh họa vì sao bucket lũy tích phải đổi thành dải

Giả sử dữ liệu trong một cửa sổ 5 phút là:

| Biên `le` | Số request lũy tích `≤ le` | Số request của dải riêng |
|---|---:|---:|
| 0,1 s | 10 | 10 trong (0, 0,1] s |
| 0,3 s | 25 | 25 − 10 = **15** trong (0,1, 0,3] s |
| 1 s | 38 | 38 − 25 = **13** trong (0,3, 1] s |
| +Inf | 40 | 40 − 38 = **2** trong (1, +Inf) s |

**Tổng thực:** 10 + 15 + 13 + 2 = **40 requests**.

Nếu coi bốn số lũy tích 10, 25, 38, 40 là bốn dải độc lập rồi cộng, ta nhận **113** — đếm trùng cùng một request ở nhiều bucket. Dù tô màu đẹp đến đâu, heatmap ấy cũng sẽ sai.

Một số hệ thống dùng **native histograms** thay vì classic `_bucket`. Cấu trúc buckets và khả năng hiển thị trực tiếp phụ thuộc phiên bản Prometheus, Grafana và plugin. Không giả định truy vấn classic histogram trong ví dụ luôn áp dụng nguyên văn cho native histogram.

### 3.3. Rate và count phải được ghi rõ

Hai biểu thức sau đều liên quan tới histogram nhưng có **đơn vị khác nhau**:

~~~promql
sum by (le) (
  rate(http_request_duration_seconds_bucket{service="checkout"}[5m])
)
~~~

~~~promql
sum by (le) (
  increase(http_request_duration_seconds_bucket{service="checkout"}[5m])
)
~~~

Biểu thức `rate` trả **requests/second** theo bucket lũy tích trong cửa sổ 5 phút; `increase` trả **số request ước lượng** trong cửa sổ 5 phút và có thể có số lẻ do ngoại suy. Cả hai cần chuyển đúng từ bucket lũy tích sang các dải riêng nếu muốn màu biểu thị mỗi dải.

Nếu cần so sánh **số lượng thực trong từng khoảng gần độc lập**, hãy chọn **query step** phù hợp với cửa sổ `increase` và kiểm tra time buckets. Ví dụ `increase(...[5m])` chạy với step 1 phút tạo những **cửa sổ 5 phút chồng lấp**; nó không tạo ra các ô là năm phút độc lập.

## 4. Chọn thang màu: Linear, Square root, Logarithmic

Thang màu chuyển **giá trị ô** thành cường độ màu. Hãy luôn đọc chú giải: màu đậm là **nhiều quan sát**, **tốc độ cao**, hay một đại lượng khác? Trong Grafana, các tùy chọn **Color scheme**, **Color scale**, **Color range/min/max** có thể mang tên/vị trí khác nhau theo phiên bản.

### 4.1. Linear — Dễ diễn giải khi khoảng giá trị không quá lệch

**Linear** ánh xạ mức màu tỷ lệ với giá trị ô. Nếu miền hiển thị từ 0 đến 100, ô 50 nằm khoảng giữa thang và ô 100 ở đầu cao nhất.

Phù hợp khi:

- Các cell counts không trải rộng qua quá nhiều bậc độ lớn.
- Người xem cần so mức tăng giảm **tuyệt đối**.
- Cùng một dashboard dùng chung miền màu cố định để so các giai đoạn.

**Bẫy:** nếu bucket 0–100 ms có 50.000 requests còn bucket >1 s chỉ có 3 requests, thang tuyến tính 0–50.000 có thể khiến ô chứa 3 request gần như không phân biệt được với ô trống.

### 4.2. Square root — Tăng khả năng thấy các ô nhỏ

Thang **Square root (sqrt)** nén bớt phần giá trị lớn, giúp các cell ít quan sát nổi bật hơn so với thang tuyến tính, nhưng không nén mạnh bằng log ở các mức chênh lệch nhiều bậc độ lớn.

Ví dụ khi màu được chuẩn hóa theo căn bậc hai, khoảng cách trực quan giữa 1 và 16 không tăng tuyến tính như khoảng 1 và 16 của Linear. Giá trị gốc **không thay đổi**; chỉ hàm ánh xạ màu thay đổi.

Phù hợp để khám phá dải có nhiều bucket ít quan sát **mà vẫn muốn giữ cảm giác tăng dần đều đặn**. Tuy nhiên nếu người xem không biết dùng sqrt, họ có thể nhầm màu thành tỷ lệ tuyến tính. Cần để legend rõ ràng.

### 4.3. Logarithmic — Khám phá đuôi hiếm khi chênh nhiều bậc

Thang **Logarithmic** làm nổi bật những biến đổi tương đối giữa các bậc độ lớn, chẳng hạn 1 → 10 → 100 → 1.000 quan sát. Nó phù hợp khi phần lớn requests nhanh và rất nhiều, nhưng vài requests chậm vẫn quan trọng.

Ví dụ phân bố theo bucket:

| Dải latency | Số request | Khi dùng Linear 0–50.000 | Khi dùng Log |
|---|---:|---|---|
| 0–100 ms | 50.000 | Đậm nhất | Đậm |
| 100–300 ms | 4.000 | Nhạt hơn nhiều | Phân biệt rõ |
| 300 ms–1 s | 100 | Rất nhạt | Vẫn nhận diện được |
| >1 s | 3 | Gần màu nền | Có thể nhìn thấy |

**Điểm cần kiểm tra:** log toán học **không xác định tại 0**. Grafana/plugin có thể xử lý ô 0 bằng màu đặc biệt, bỏ qua, dùng mức sàn hoặc quy tắc nội bộ. Vì vậy không được giả định ô **không có dữ liệu**, ô **có 0 quan sát** và ô **có 1 quan sát** sẽ được thể hiện như nhau. Kiểm tra tooltip, legend và quy tắc cho ô trống/zero khi bật log scale.

### 4.4. Bảng quyết định nhanh

| Câu hỏi đang cần trả lời | Color scale khởi đầu | Vì sao |
|---|---|---|
| Lưu lượng thay đổi 20 → 80 events/bucket | **Linear** | Độ lớn tuyệt đối trực quan |
| Các bucket dao động 1 → vài trăm | **Square root** | Cân bằng thấy cả ô nhỏ và lớn |
| Bucket nhanh có 100.000, tail >2 s có 1–10 | **Logarithmic** | Các bucket hiếm không bị chìm hoàn toàn |
| Cần so dashboard tuần trước/tuần này | **Miền màu cố định** kết hợp scale nhất quán | Cùng màu có cùng ý nghĩa giữa hai hình |

Không có một color scale luôn đúng. Người học nên thử ít nhất **hai thang** trên **cùng query, cùng time range và cùng miền màu** rồi đọc giá trị tooltip. Đổi scale chỉ thay **cách nhìn**, không phải biến request chậm thành request nhanh.

## 5. Chọn bảng màu và ý nghĩa màu sắc

### 5.1. Sequential palette khi dữ liệu tăng một chiều

Với count, rate hoặc density **không âm**, bảng màu **sequential** (nhạt → đậm theo một hướng) thường dễ đọc: nhiều quan sát tương ứng màu mạnh hơn. Tránh tùy tiện dùng dải đỏ–vàng–xanh vốn có thể khiến người xem hiểu đỏ = nguy hiểm, xanh = an toàn khi **màu thực chất chỉ đo tần suất**.

Ví dụ một bucket latency thấp và rất nhiều request có thể hiển thị màu đậm; đó **có thể là một tín hiệu tốt** vì đa số requests nhanh. Nếu dùng bảng màu đỏ cho giá trị lớn, người trực có thể hiểu lầm hệ thống đang lỗi.

### 5.2. Diverging palette khi có mốc trung tính thực sự

Bảng màu **diverging** có hai phía phân biệt quanh một điểm giữa, phù hợp với đại lượng **có dấu và có mốc 0/mục tiêu**, ví dụ độ lệch latency sau–trước hoặc chênh lệch so baseline. Nó **không phải lựa chọn mặc định** cho số request của từng bucket, vốn bắt đầu từ 0 và tăng một chiều.

Nếu muốn trực quan hóa **phần trăm thay đổi so với baseline**, cần query hoặc transformation tính ra đại lượng có dấu đó và ghi rõ legend. Không chuyển tùy tiện count thành bản đồ màu đỏ–xanh rồi gọi là “nóng/lạnh” nếu không có mốc đánh giá.

### 5.3. Khả năng đọc và người xem

- Chọn palette có **độ tương phản đủ rõ** ở nền sáng và tối; xem trong theme mà đội vận hành dùng.
- Ưu tiên thang màu có thể phân biệt được khi xem màn hình xa hoặc in ảnh, không phụ thuộc duy nhất vào khác biệt đỏ–xanh.
- Luôn cho phép **tooltip hiện số thực**, bucket, timestamp và đơn vị.
- Đặt **legend** cạnh biểu đồ, không để người xem đoán màu.
- Giữ nhất quán palette và chiều nhạt → đậm giữa các panel cần so sánh.

**Màu là mã hóa định lượng**, không phải một alert rule. Nếu cần cảnh báo p95 vượt SLO, hãy có truy vấn, ngưỡng, alerting và quy trình xác minh riêng; chỉ dựa vào một mảng màu sẽ dễ bỏ sót số ít request nguy hiểm.

## 6. Color min, max và miền giá trị: đừng để tự động đánh lừa

Một trong những nguyên nhân phổ biến khiến hai heatmap khó so sánh là **auto color range**: Grafana tự chọn khoảng từ thấp đến cao dựa trên kết quả từng panel/time range.

### 6.1. Ví dụ auto scaling khiến màu giống nhau nhưng dữ liệu khác xa

| Bảng | Cell count lớn nhất | Nếu auto max | Ô có màu đậm nhất |
|---|---:|---|---:|
| Trước thay đổi | 100 | 100 | 100 quan sát |
| Sau thay đổi | 1.000 | 1.000 | 1.000 quan sát |

Hai ô có thể cùng màu đậm nhất vì **mỗi panel tự chuẩn hóa**, mặc dù giá trị thực khác nhau **10 lần**. Đây không phải lỗi data source; đó là cách hiển thị theo miền màu khác nhau.

Khi mục tiêu là **so sánh tuyệt đối giữa các môi trường hoặc giai đoạn**, hãy dùng **cùng phép tính**, **cùng bucket**, **cùng color scale**, **cùng min/max phù hợp** và chú thích nếu dữ liệu bị cắt ở giới hạn màu.

### 6.2. Khi nào nên cố định color min/max?

- **So sánh hai giai đoạn** trước/sau triển khai, nếu lượng quan sát dự kiến nằm trong miền ổn định.
- **Dashboard cho nhiều cụm** mà người trực cần hiểu một màu đại diện cùng mức tải.
- **Báo cáo định kỳ** yêu cầu tái lập hình thức giữa các kỳ.

**Không đặt color max tùy tiện quá thấp:** nếu mọi cell từ 200 đến 20.000 đều bị tô màu cực đại, người xem không phân biệt được mức tăng lớn. Hãy kiểm tra phần **bão hòa màu (saturation)** và ghi rõ “mức ≥ max hiển thị cùng màu” nếu cần. Ngược lại, max quá cao có thể làm phần lớn heatmap nhạt khó quan sát.

### 6.3. Có cần chuẩn hóa theo traffic?

Đôi khi câu hỏi không phải “có bao nhiêu request rơi vào dải latency?” mà là “**tỉ trọng** request trong dải latency này là bao nhiêu?”. Khi traffic đổi từ 100 req/s lên 1.000 req/s, heatmap **count** thay đổi mạnh dù phân bố tương đối không đổi.

Nếu backend và pipeline cho phép tính **tỷ trọng trong từng cửa sổ**, một cách đọc bổ sung là:

`tỷ trọng bucket = số quan sát của bucket riêng / tổng số quan sát trong cùng cửa sổ`.

Tổng tỷ trọng các bucket riêng của một cửa sổ là **100%** khi đủ tất cả bucket và mẫu số lớn hơn 0. Đây là **một đại lượng khác** với count, nên cần ghi rõ đơn vị `% per bucket`, cách xử lý cửa sổ không có requests và khả năng plugin nhận dữ liệu chuẩn hóa. Không đổi màu sang 100% rồi khẳng định bản thân query đã được chuẩn hóa.

## 7. Chọn trục X: thời gian, timezone, chiều rộng ô

### 7.1. Múi giờ thay đổi nhãn, không thay instant đúng

Trục X trong heatmap thời gian thường hiển thị giờ của dashboard hoặc Browser time, theo cấu hình Grafana. Một event tại `2026-12-08T03:15:00Z` có thể được thấy là **10:15** theo `Asia/Ho_Chi_Minh`. Hai biểu diễn chỉ cùng thời điểm, nếu dữ liệu nguồn được ingest timestamp đúng.

Khi điều tra cross-service hoặc chia sẻ ảnh heatmap với đội khác múi giờ, ghi **time range UTC có offset rõ ràng**. Sự kiện bị parser log gán sai timezone ở nguồn sẽ không tự sửa chỉ bằng cách đổi dashboard sang UTC.

### 7.2. Time bucket và query step không đồng nhất mặc nhiên

Với histogram Prometheus, cần phân biệt:

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| **Scrape interval** | 15 s | Khoảng Prometheus thu thập mẫu counter |
| **Range window** | `rate(...[5m])` hoặc `increase(...[5m])` | Cửa sổ dữ liệu dùng để tính một snapshot phân bố |
| **Query step** | 1 phút hoặc 5 phút | Khoảng giữa các thời điểm **đánh giá** snapshot phân bố |
| **Heatmap X bucket** | Một ô cho một khoảng thời gian trên trục X | Cách nhóm hoặc hiển thị thời gian sau khi kết quả query tới panel |

Nếu query step = 1 phút nhưng range window = 5 phút, mỗi cột thời gian có thể diễn tả **cửa sổ trượt chồng lấp**. Đọc liên tiếp năm cột như năm khoảng độc lập sẽ **đếm trùng dữ liệu**.

Khi cần các bucket thời gian gần như độc lập, dùng bước phù hợp độ rộng cửa sổ và xác nhận cách panel group kết quả. Cũng cần chú ý **Max data points**, **Min interval**, retention và downsampling của data source.

### 7.3. Khoảng thời gian quá dài che khuất đợt hiếm

Một đợt latency 30 giây trong heatmap “Last 30 days” có thể bị làm mờ hoặc mất khỏi các bucket rộng theo thời gian. Khi thấy dải đỏ/đậm bất thường:

1. Chọn khoảng hẹp quanh sự cố trên dashboard hoặc chuyển sang **Explore**.
2. Giữ cùng truy vấn và đối chiếu step, range window.
3. Kiểm tra số requests thực tế, không chỉ hình dạng màu.
4. Nếu cần, mở logs/traces tương ứng gần timestamp để kiểm chứng nguyên nhân.

Không kết luận “không có đuôi latency” nếu độ phân giải quá thưa hoặc backend đã downsample số liệu.

## 8. Chọn trục Y: đơn vị, scale và giới hạn

Với heatmap latency, trục Y thể hiện **giá trị đo** hoặc các **bucket boundaries**, không phải số request; số request nằm ở **màu**.

### 8.1. Đơn vị phải khớp metric gốc

Tên classic histogram `http_request_duration_seconds_bucket` thường cho biết biên `le` tính theo **giây**. Một bucket `le="0.3"` nghĩa **≤0,3 giây = 300 ms**, không phải 0,3 mili-giây.

Đặt **Y-axis unit** là `seconds` hoặc dùng tùy chọn chuyển hiển thị phù hợp. Nếu phải chuyển đổi dữ liệu sang mili-giây, bảo đảm **cả giá trị/bucket boundaries và nhãn** được chuyển nhất quán. Việc chỉ đổi nhãn axis từ “s” thành “ms” không chuyển các giá trị số thực.

### 8.2. Linear Y-axis

Trục Y tuyến tính thể hiện chênh lệch **tuyệt đối**: khoảng cách từ 0,1 s tới 0,2 s tương tự từ 0,9 s tới 1,0 s.

Phù hợp khi:

- Dữ liệu tập trung trong một miền tương đối hẹp.
- SLO sử dụng một ngưỡng tuyệt đối như 300 ms hoặc 1 giây.
- Người xem muốn so chênh lệch `+100 ms` ở mọi dải.

**Giới hạn:** nếu buckets chạy từ 1 ms đến 60 giây, phần lớn dải 1–300 ms sẽ bị nén sát đáy và không còn dễ đọc.

### 8.3. Logarithmic Y-axis

Trục Y logarithmic trải đều hơn các mức theo **tỷ số**, ví dụ 0,01 → 0,1 → 1 → 10 giây. Nó giúp quan sát cả request rất nhanh và đuôi cực chậm trong một biểu đồ.

**Không đánh đồng Log Y-axis với Log color scale.** Hai tùy chọn độc lập:

- **Y logarithmic:** thay cách bố trí **các mức độ trễ** trên trục dọc.
- **Color logarithmic:** thay cách ánh xạ **số quan sát của một cell** thành màu.

Có thể dùng Log Y với Linear color, Linear Y với Log color, hoặc cả hai, tùy câu hỏi. Khi dùng log Y, các giá trị **≤0** không có vị trí logarithmic thông thường; plugin có thể xử lý riêng, ẩn hoặc cắt theo cấu hình. Kiểm tra bucket 0/giá trị không hợp lệ và cách hiển thị trong phiên bản thực tế.

### 8.4. Y min/max và tail bị che

Nếu trục Y chỉ hiển thị 0–1 giây, mọi request chậm hơn 1 giây **có thể không được thấy đầy đủ** trong heatmap tùy cách bucket/axis được cắt, dù chúng là nhóm quan trọng nhất cho sự cố. Nếu dashboard SLO có ngưỡng 500 ms, vẫn nên cân nhắc dải Y đủ để quan sát **đuôi phía trên ngưỡng**, chẳng hạn tới 5 giây khi hệ thống có dữ liệu tương ứng.

Không cần mở Y max vô hạn: chọn dải đủ rộng để thấy tail cần điều tra và ghi rõ giới hạn hiển thị. Với bucket `+Inf`, đó là **bucket không có biên trên hữu hạn**, không phải một giá trị số lớn tùy ý trên trục. Kiểm tra cách panel vẽ bucket mở và đặt legend/tên rõ.

### 8.5. Bucket boundaries cố định cho so sánh

Một số histogram Prometheus được instrument với các biên ví dụ:

~~~text
0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, +Inf (seconds)
~~~

Đây là danh sách **minh họa**, không bảo đảm là schema đang dùng. Các biên bucket không cách đều theo linear scale. Muốn so môi trường staging và production bằng heatmap, cần biết chúng có **cùng bucket boundaries** không. Nếu histogram của hai nguồn dùng bucket khác nhau, hình dạng heatmap có thể khác vì thiết kế đo lường, không phải vì latency thực sự đổi.

**Không thể khôi phục chính xác vị trí từng request bên trong một bucket rộng** từ classic histogram. Chọn thêm màu, nội suy trục hoặc tăng độ phân giải hiển thị không biến bucket 0,5–1 s thành các phép đo thô chính xác.

## 9. Thực hành trên Grafana: từ histogram tới heatmap đáng tin

### 9.1. Điều kiện

Chuẩn bị Grafana có quyền tạo/sửa dashboard và **Prometheus data source** đã kết nối được. Ứng dụng hoặc service mẫu phải đã instrument histogram `http_request_duration_seconds_bucket` hoặc metric tương đương. Nếu lab chỉ có Prometheus self-scrape mà không có histogram latency ứng dụng, có thể thực hành phần cấu hình UI bằng data source thử **TestData** có kịch bản phân bố phù hợp nếu plugin hỗ trợ, nhưng không được tuyên bố rằng heatmap đó chứng minh độ trễ thật của checkout.

**Lưu ý phiên bản:** menu tạo heatmap, tên các tùy chọn data format, cách xử lý classic/native histogram và cách map y-buckets có thể khác giữa Grafana OSS, Enterprise và Cloud hoặc giữa các phiên bản. Dưới đây là **quy trình kiểm chứng theo mục tiêu**, không phải cam kết mọi nút UI đều nằm đúng một chỗ.

### 9.2. Bước 1 — Kiểm tra histogram trong Explore

Chọn Prometheus, time range **Last 1 hour** hoặc khoảng thực sự có dữ liệu; chạy:

~~~promql
sum by (le) (
  rate(
    http_request_duration_seconds_bucket{service="checkout"}[5m]
  )
)
~~~

Xác nhận:

1. Các series có label `le` là **biên số có thứ tự hợp lý**, có thể có `+Inf`.
2. Giá trị bucket lũy tích **không giảm khi tăng `le`** (bỏ qua sai số số học/metric lỗi). Nếu giảm nhiều, cần kiểm tra instrumentation, label aggregation hoặc dữ liệu.
3. Có dữ liệu trong khoảng chọn; nếu No data, thử metric tên thực tế, kiểm tra target và label service.
4. Ý nghĩa query là **tốc độ lũy tích mỗi giây**, chưa phải số quan sát trong các dải độc lập.

### 9.3. Bước 2 — Tạo Heatmap

1. Trong dashboard lab, chọn **Add visualization**, data source Prometheus và visualization **Heatmap**.
2. Dùng truy vấn `sum by (le) (rate(...[5m]))` đã kiểm chứng hoặc `increase` nếu muốn **count mỗi cửa sổ**.
3. Nếu phiên bản plugin hỗ trợ, chọn **Format as: Heatmap** hoặc chế độ nhận **time series histogram buckets** thích hợp; tránh dùng **Calculate from raw observations** khi đầu vào đã là bucket lũy tích nếu tính năng đó sẽ bucket hóa sai các số lũy tích như dữ liệu thô.
4. Kiểm tra **Y-axis** được nhận là các khoảng latency dựa vào `le`, không phải các series đặt ngẫu nhiên theo tên.
5. Kiểm tra mỗi ô đang thể hiện **non-cumulative bucket count/rate** sau khi được plugin chuyển đổi. Nếu không chắc, đối chiếu một cột thời gian với phép lấy hiệu lũy tích ở mục 3.2.
6. Đặt tiêu đề `Checkout — Latency distribution` và Description: “Trục X: thời gian; Y: latency seconds; màu: requests/s ở từng bucket latency, lấy từ histogram rate 5m” (hoặc “requests/5m” nếu dùng increase).

**Kết quả cần thấy:** ở mỗi mốc thời gian, nhiều bucket ở gần vùng latency phổ biến; khi tail tăng, những ô ở vùng Y cao hơn xuất hiện hoặc đậm lên. Nếu panel chỉ hiện một đường hoặc chuỗi `le` không đúng phân bố, dừng lại kiểm tra **data format/chuyển đổi histogram** trước khi tinh chỉnh màu.

### 9.4. Bước 3 — Thử ba color scales trên đúng một tập dữ liệu

Giữ nguyên query, time range, y-buckets và các tùy chọn tính toán:

1. Chọn **Linear**; quan sát màu những ô ít quan sát.
2. Chuyển **Square root**; tìm xem tail có dễ thấy hơn không.
3. Chuyển **Logarithmic** khi có chênh lệch lớn; kiểm tra zero/no data và đọc tooltip vài cell.
4. Ghi lại với mỗi scale: một ô có 10 quan sát và một ô có 1.000 quan sát khác màu thế nào; các **giá trị tooltip phải không đổi**.

Thang màu “tốt” là thang giúp trả lời câu hỏi đang xét **mà vẫn trung thực với số lượng**; không phải thang khiến dashboard trông rực rỡ nhất.

### 9.5. Bước 4 — Thử trục Y Linear và Log

Giữ màu cố định, chọn:

- **Y Linear** để thấy chênh lệch độ trễ tuyệt đối quanh 100–500 ms.
- **Y Logarithmic** khi muốn nhìn đồng thời 10 ms, 100 ms, 1 s và 10 s.

Đối chiếu vị trí bucket `≤0.1`, `≤1` và bucket tail. Chọn **đơn vị giây** đúng, kiểm tra label có làm người xem hiểu đây là độ trễ request thay vì số request không.

### 9.6. Bước 5 — Cố định khoảng so sánh

Tạo hai bản sao panel trong cùng một lab hoặc dùng hai giai đoạn khác nhau có dữ liệu:

1. Đặt **cùng query**, bucket boundaries và trục Y.
2. Đặt **cùng color scale**, **color min/max** nếu cần so tuyệt đối.
3. Chọn khung thời gian có cùng **độ dài**, cùng window/step nếu có thể.
4. Chụp hoặc ghi lại **giá trị tooltip ở vài cell**, không chỉ nhìn màu.
5. Ghi lại những giá trị bị cắt/saturation nếu color max cố định thấp hơn dữ liệu thực tế.

**Bẫy kiểm tra:** nếu một panel dùng 500 requests/5m và panel kia dùng requests/s, cùng màu hoặc cùng Y-axis **không có nghĩa** kết quả đã so được. Phải thống nhất đơn vị màu trước.

## 10. Ghi nhớ mối quan hệ giữa heatmap và p95

Heatmap cho thấy **phân bố**, còn p95 là **một số tóm tắt** rút từ phân bố đó. Một histogram classic có thể tính p95 ước lượng:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{service="checkout"}[5m])
  )
)
~~~

Trong classic histogram, phép `sum by (le)` gộp bucket rates theo service, và `histogram_quantile` dùng biên bucket để **ước lượng** p95; độ chính xác phụ thuộc bucket boundaries. Với native histogram, cú pháp có thể khác. Đừng tính p95 bằng cách lấy trung bình các p95 của mỗi pod; cần gộp histogram/buckets đúng ngữ nghĩa trước.

| Câu hỏi | Heatmap trả lời | p95 Time series trả lời |
|---|---|---|
| Đa số request đang nhanh hay chậm? | Nhìn mật độ ở các dải latency | Chỉ biết ngưỡng mà 95% mẫu ở dưới (ước lượng) |
| Có một nhóm nhỏ >2 s không? | Có thể thấy tail hiếm nếu scale/bucket đủ nhạy | p95 có thể không đổi nếu tail nhỏ hơn 5% |
| Từ lúc nào phân bố bị lệch? | So màu/dải Y theo thời gian | Biết p95 thay đổi khi nào |
| Có bao nhiêu request ở tail? | Có thể đọc count/rate bucket nếu query đúng | Không cho biết trực tiếp count tail |
| Request nào cụ thể bị chậm? | Không cung cấp ID request từ histogram tổng hợp | Không cung cấp ID request; cần log/trace có context |

Ví dụ 1% requests chậm 5 s có thể vẫn khiến p95 ở mức thấp nếu 95% requests nhanh hơn đáng kể. Một heatmap có scale tốt và buckets phủ tail sẽ giúp nhận ra nhóm hiếm ấy. Tuy nhiên **heatmap cũng không khôi phục request ID**; muốn biết request nào chậm cần liên kết telemetry khác.

## 11. Drilldown khi heatmap xuất hiện dải độ trễ cao

Ví dụ heatmap `checkout` đột nhiên có nhiều ô ở vùng 1–5 s gần **2026-12-08T03:15:00Z**. Đây là một tình huống **giả định** để học quy trình:

~~~mermaid
flowchart TD
    H[Heatmap có thêm bucket 1–5 s] --> T[Chốt thời gian UTC,<br/>data source, units và color scale]
    T --> P[Explore Prometheus:<br/>request rate, error rate và p95]
    P --> L[Explore Loki:<br/>lọc log timeout cùng khoảng]
    L --> I{Có trace ID liên quan?}
    I -->|Có| TR[Tempo: mở trace theo ID]
    I -->|Không| S[Tempo: tìm trace theo service/time<br/>nếu Search/TraceQL hỗ trợ]
    S --> TR
    TR --> C[Kiểm tra span chậm, dependency,<br/>lỗi và sự trùng khớp]
~~~

### 11.1. Đối chiếu metrics trước

Kiểm tra lượng request để phân biệt **load spike** với **dịch chuyển phân bố latency**:

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

Nếu có counter HTTP status:

~~~promql
sum(
  rate(http_requests_total{service="checkout",code=~"5.."}[5m])
)
~~~

Hai biểu thức này chỉ có dữ liệu khi instrumentation và labels phù hợp. `HTTP 5xx rate` là **requests/second**, không phải tỷ lệ lỗi %. Muốn % cần chia cho tổng requests/s và bảo vệ ý nghĩa khi mẫu số không có dữ liệu.

### 11.2. Mở logs đúng khoảng

Chọn Loki trong Explore, giữ time range xung quanh instant bất thường, ví dụ:

~~~logql
{service_name="checkout"} |= "timeout"
~~~

Nếu Loki chưa ingest log hoặc service không có label `service_name`, kết quả có thể rỗng. Không được suy ra “không có timeout” chỉ vì bộ lọc sai label/time range. Đọc timestamp UTC và trace_id trong những log có thật.

### 11.3. Mở trace cụ thể

Nếu log chứa trace ID và Tempo đã nhận trace, mở trace waterfall để tìm **span chậm** và dependency tương ứng. Khi chưa có trace ID, có thể tìm bằng TraceQL theo resource attribute:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Khả năng TraceQL/search phụ thuộc phiên bản, cấu hình và quyền. Các liên kết Loki → Tempo, exemplars metric → trace hoặc correlations có thể giúp điều tra nhanh hơn, nhưng cần **trace context**, data source UID và quyền truy vấn đúng. Heatmap tự nó không tạo hay lưu trace ID.

## 12. Những lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| Heatmap đậm dần mãi theo thời gian | Dùng counter `_bucket` thô | Dùng `rate`/`increase` theo cửa sổ trước khi xây phân bố |
| Tổng các buckets vượt xa tổng requests | Cộng các giá trị `le` **lũy tích** như bucket rời | Lấy hiệu bucket liền kề, trừ khi plugin đã làm đúng tự động |
| Ô 3 requests ở tail không thấy | Linear color scale bị chi phối bởi ô 50.000 | Thử sqrt/log, đọc tooltip; giữ legend rõ |
| Cùng màu đậm ở hai heatmap nhưng số request khác 10× | Mỗi panel dùng **auto color max** khác nhau | Cố định thang màu/min/max cho so sánh tuyệt đối |
| “Nhiều màu đỏ” bị hiểu là latency xấu | Màu biểu thị **count**, không phải mức độ nguy hiểm | Dùng palette sequential, đọc trục Y/legend |
| Tail >1 s biến mất | Y max 1 s hoặc histogram không có bucket đủ chi tiết | Kiểm tra limits, bucket bounds và phân bố đầu vào |
| Trục Y hiển thị 0.3 nhưng nhãn ghi ms | Metric là **giây**, chỉ đổi tên đơn vị | Sửa unit/biểu thức chuyển đổi đúng |
| Những bucket latency thấp chồng lên nhau ở đáy | Dải 1 ms–60 s trên Linear Y | Thử Log Y hoặc giảm dải quan sát có chủ đích |
| Ô 0 và ô không có dữ liệu trông như nhau | Zero/null và Log color scale được xử lý khác nhau theo plugin | Xem tooltip, missing data behavior và source metrics |
| Heatmap xuất hiện các cột giống nhau trong nhiều phút | `increase[5m]` được đánh giá mỗi 1 phút, cửa sổ chồng lấp | So query step và range window; không coi cột là bucket độc lập |
| Heatmap tuần này mượt hơn tuần trước | Step, x-bucket width hoặc downsampling khác nhau | Đối chiếu Max data points, range, step, retention |
| Đổi màu nhưng p95 không đổi | Chỉ sửa visualization, không sửa dữ liệu | Đây là hành vi bình thường; xác minh raw query |
| Chỉ admin thấy dữ liệu heatmap | Quyền data source/backend khác nhau | Kiểm tra RBAC, quyền truy vấn và tenant |
| So môi trường không tương đương | Metric/bucket schema, rate window hoặc đơn vị khác | Chuẩn hóa cách đo và cấu hình trước khi so |
| No data trong heatmap dù biểu đồ khác có p95 | Chế độ histogram Format/labels `le` không được nhận hoặc metric khác | Xem Explore, data frames, query inspector và plugin support |

## 13. Kiểm tra với Query inspector và raw values

Khi hình dạng heatmap khiến bạn nghi ngờ, làm theo thứ tự:

1. **Data source:** chọn đúng Prometheus UID, environment, tenant và quyền truy vấn.
2. **Metric và labels:** metric histogram có thực sự có `le`? Chỉ số được đo bằng giây hay ms?
3. **Query expression:** đang dùng `rate`, `increase` hay counter thô? Có gộp đúng các dimensions như instance, service, route mà không trộn tenant không?
4. **Data format:** plugin đang hiểu các series là **cumulative buckets** hay **bucket counts riêng**? Đã chuyển đổi mấy lần?
5. **Time range và step:** khoảng UTC, rate window, query step, x-bucket size có tương thích không?
6. **Y-axis:** linear/log, min/max, units và bucket bounds có che mất tail không?
7. **Color scale:** linear/sqrt/log, color min/max, palette, zero/no data handling có khiến hai giai đoạn bị hiểu lầm không?
8. **Raw values:** mở **Inspect → Query/Data** hoặc **Query inspector** theo phiên bản, xem response/frames và tooltip; đối chiếu một dải với tính toán bucket minh họa.

Không chia sẻ nguyên request/response inspector nếu có thông tin nhạy cảm về endpoint, tenant, labels nội bộ hoặc token. Khi tạo ticket điều tra, gửi **query đã làm sạch**, time range UTC, hình heatmap kèm thang màu và một vài **giá trị ô gốc**.

## 14. Bài tập vận dụng

### Bài tập A — Đọc đúng trục và màu

Heatmap có trục X là thời gian, trục Y là latency (s), color legend là **requests/5m**. Một ô ở `0.3–1.0 s` lúc 14:10 có giá trị `80`.

**Hỏi:** số 80 nghĩa là gì? Nó có đồng nghĩa p95 = 80 hay 80 ms không?

**Đáp án định hướng:** 80 là **số request (hoặc giá trị ước lượng) trong dải latency 0,3–1,0 giây của cửa sổ thời gian tương ứng**. Nó **không** phải phân vị hay giá trị latency 80 ms.

### Bài tập B — Từ lũy tích thành bucket độc lập

Trong một cửa sổ, histogram lũy tích có:

| `le` | Giá trị lũy tích |
|---|---:|
| 0,1 | 12 |
| 0,3 | 30 |
| 1 | 45 |
| +Inf | 50 |

Hãy tính số quan sát trong từng dải.

**Đáp án:** 0–0,1 s = **12**; 0,1–0,3 s = **18**; 0,3–1 s = **15**; trên 1 s = **5**. Tổng là **50**, không phải 137. Nếu dữ liệu trả về đã là bucket riêng, **không** lấy hiệu lần nữa.

### Bài tập C — Vì sao Linear màu không thấy lỗi?

Bucket nhanh chứa 25.000 requests, bucket >2 s chứa 4 requests. Linear color scale của panel chạy từ 0 tới 25.000.

**Yêu cầu:** nêu hai cách cải thiện khả năng nhìn thấy tail và một việc bắt buộc để tránh hiểu sai.

**Định hướng:** thử **sqrt/log color scale**, thu hẹp phạm vi phân tích hoặc thêm một panel tập trung vào tail; luôn **đọc tooltip và legend** để không đánh đồng màu đậm với độ nguy hiểm hay biến “4 requests” thành một tỷ lệ không có căn cứ.

### Bài tập D — Hai heatmap có thật sự so được?

Panel A dùng `increase(...[5m])`, step 5 phút, auto color max 100. Panel B dùng `rate(...[5m])`, step 1 phút, auto color max 20.

**Hỏi:** có thể so ô đậm nhất của hai panel để kết luận B ít request hơn A không?

**Định hướng:** **không**. A dùng **requests/5m** và các snapshot cách 5 phút; B dùng **requests/s** với cửa sổ trượt chồng lấp, color max khác. Phải chuẩn hóa units, query semantics, window, step, buckets và thang màu.

### Bài tập E — Chọn Linear Y hay Log Y

Ứng dụng có histogram latency trải từ 5 ms tới 20 s. Người trực phải nhìn cả phần phổ biến dưới 100 ms và request rất chậm >5 s.

**Định hướng:** thử **Logarithmic Y-axis** nếu plugin hỗ trợ, đặt giới hạn phù hợp và giữ đơn vị/legend rõ. Cần kiểm tra cách plugin xử lý bucket 0/+Inf. Color scale là **lựa chọn riêng**, có thể linear hoặc log tùy count distribution.

### Bài tập F — Drilldown heatmap

Heatmap checkout có một dải 1–5 s tăng từ 03:10 đến 03:20 UTC, nhưng p95 latency Time series gần như không đổi.

**Hỏi:** nêu ít nhất bốn phép kiểm tra trước khi kết luận “Grafana bị lỗi”.

**Định hướng:** xác nhận bucket counts không lũy tích, color scale và trục đúng; kiểm tra tỷ lệ traffic ở tail, time range/step/window, p95 được tính từ histogram đúng; mở Loki tìm timeout cùng giờ và Tempo tìm trace chậm nếu hệ thống có instrumentation/trace IDs.

### Checklist hoàn thành bài

- [ ] Giải thích được trục X, Y, giá trị ô và color legend của heatmap.
- [ ] Phân biệt classic histogram **cumulative buckets** với số quan sát trong mỗi dải riêng.
- [ ] Biết dùng `rate`/`increase` cho histogram counters và ghi đúng đơn vị màu.
- [ ] So sánh Linear, Square root và Logarithmic color scale trên cùng dữ liệu.
- [ ] Phân biệt **Log Y-axis** với **Log color scale**.
- [ ] Kiểm tra color min/max khi so hai heatmap; nhận biết saturation và auto scaling.
- [ ] Xác nhận Y unit, bucket boundaries, `+Inf` và phạm vi hiển thị không che mất tail.
- [ ] Phân biệt time step, window và x-bucket khi đọc cột thời gian.
- [ ] Biết kiểm tra zero/no data, Query inspector và chuyển sang Explore/Loki/Tempo khi cần.

## 15. Tài liệu tham khảo chính thức

- [Grafana — Heatmap visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/heatmap/).
- [Grafana — Query and transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/).
- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/).
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/).
- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/).
- [Grafana — State timeline visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/state-timeline/).
- [Prometheus — Metric types: histograms and summaries](https://prometheus.io/docs/concepts/metric_types/).
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/).
- [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/).
- [Grafana — Loki LogQL](https://grafana.com/docs/loki/latest/query/).
- [Grafana — Tempo TraceQL](https://grafana.com/docs/tempo/latest/traceql/).

**Ghi nhớ:** đọc heatmap phải hiểu **màu mã hóa cái gì**, **trục Y là dải của đại lượng nào**, **mỗi cột thời gian đại diện cho cửa sổ nào** và **buckets có lũy tích hay không**. Linear/sqrt/log, miền màu, Y scale và giới hạn trục có thể làm nổi bật những đặc điểm khác nhau nhưng **không thay đổi sự thật của dữ liệu**. Hãy kiểm tra raw values, đơn vị và cấu trúc histogram trước khi kết luận về nguyên nhân sự cố.
