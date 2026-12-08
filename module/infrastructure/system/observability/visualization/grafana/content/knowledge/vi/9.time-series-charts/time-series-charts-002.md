# Chọn đường, vùng hoặc cột theo tính chất chỉ số

## 1. Mục tiêu bài học

Trong chương **Biểu đồ thời gian** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học dùng Grafana để hiển thị metrics từ Prometheus hoặc nguồn tương thích, đối chiếu logs của Loki và traces của Tempo trong lúc điều tra sự cố. Cùng một dãy số theo thời gian có thể được biểu diễn bằng **đường (line)**, **vùng tô (area)** hoặc **cột (bar)**. Chọn sai cách vẽ dễ khiến người đọc nhầm **một giá trị tức thời** thành **số lượng trong khoảng**, nhầm **mức sử dụng** thành **tổng lưu lượng**, hoặc bỏ sót một đợt lỗi ngắn.

Sau bài học, người học có thể:

1. Giải thích ý nghĩa đường, vùng và cột trong panel **Time series** của Grafana.
2. Chọn hình thức theo bản chất dữ liệu: **gauge**, **counter**, **rate**, **tổng theo cửa sổ**, **thành phần cộng được**, **tỉ lệ** hoặc **phân vị**.
3. Cấu hình **Draw style**, **Fill opacity**, **Line width**, **Stack series**, **Unit**, **Min/Max**, **Legend**, **Tooltip** và **Field overrides** khi cần.
4. Viết và giải thích PromQL/LogQL phù hợp; nhận biết tác động của `rate()`, `increase()`, `count_over_time()` và độ rộng khoảng thời gian.
5. Tránh biểu đồ gây hiểu nhầm vì tô vùng, chồng chuỗi, đổi trục Y, nối qua dữ liệu thiếu hoặc lấy mẫu quá thưa.
6. Tạo ba panel có cùng time range và giải thích vì sao chúng sử dụng ba cách vẽ khác nhau.

**Tình huống xuyên suốt:** hệ thống `checkout` có độ trễ p95 tăng, lưu lượng request dao động và log lỗi xuất hiện thành từng đợt. Người trực vận hành muốn biết **lúc nào** có đỉnh bất thường, **mức độ lớn** của bất thường và **nhóm nào** tạo ra tổng tải.

> Điểm cốt lõi: Trong Grafana, một **area chart** thường được tạo bằng **Time series → Draw style: Lines** kết hợp **Fill opacity lớn hơn 0**; khi cần tổng các thành phần, cấu hình thêm **Stack series: Normal**. Đây không nhất thiết là một tùy chọn “Area” riêng trong danh sách Draw style. **Bars** trong Time series khác với visualization **Bar chart** chuyên hiển thị nhóm danh mục.

## 2. Dữ liệu quyết định cách vẽ, không phải sở thích màu sắc

Trước khi mở panel editor, hãy trả lời bốn câu hỏi:

1. Mỗi điểm dữ liệu là **một trạng thái tại thời điểm đó** hay **một lượng đã tích lũy trong khoảng**?
2. Giá trị có thể **cộng giữa các series** để tạo tổng có ý nghĩa không?
3. Điều quan trọng là **xu hướng liên tục**, **tỉ trọng cấu thành** hay **mỗi khoảng có bao nhiêu sự kiện**?
4. Nếu có khoảng trống dữ liệu, nên để trống hay có bằng chứng rằng giá trị thực sự bằng 0?

| Loại chỉ số | Ví dụ | Câu hỏi vận hành | Cách vẽ khởi đầu |
|---|---|---|---|
| **Gauge**: đo trạng thái, có thể tăng/giảm | CPU đang dùng (%), bộ nhớ dùng (byte), queue depth | Khi nào tăng, kéo dài bao lâu? | **Đường** |
| **Rate**: tốc độ trong một đơn vị thời gian | requests/s, bytes/s | Tốc độ thay đổi khi nào? | **Đường**, đôi khi vùng nếu muốn nhấn mạnh quy mô |
| **Các thành phần rate cộng được** | requests/s theo service hoặc HTTP status class | Thành phần nào đóng góp vào tổng tải? | **Vùng chồng (stacked area)** |
| **Số lượng theo cửa sổ** | Số request lỗi/5 phút, số log ERROR/5 phút | Khoảng nào xảy ra nhiều sự kiện? | **Cột thời gian** |
| **Latency phân vị** | p95/p99 thời gian phản hồi | Đỉnh độ trễ xảy ra khi nào? | **Đường** |
| **Tỉ lệ** | HTTP 5xx / tổng request, CPU utilization | Phần trăm thay đổi ra sao? | **Đường** với unit percent |
| **Counter thô** | `http_requests_total`, `process_cpu_seconds_total` | Tổng tích lũy từ lúc khởi động là bao nhiêu? | Thường **chuyển thành rate hoặc increase** rồi mới chọn kiểu vẽ |
| **Trạng thái rời rạc** | Pod Healthy/Unhealthy, trạng thái deploy | Hệ thống ở trạng thái nào trong khoảng? | Cân nhắc **State timeline / Status history** thay vì tô vùng Time series |

Đây là **gợi ý để bắt đầu**, không phải luật cứng. Một gauge như queue depth có thể cần cột nếu người đọc muốn so từng lần lấy mẫu; một rate hoàn toàn có thể hiển thị bằng vùng tô khi cần nhấn tổng tải. Quan trọng nhất là cách vẽ phải phù hợp **ngữ nghĩa và độ phân giải** của dữ liệu.

## 3. Ba cách vẽ cùng nằm trong panel Time series

### 3.1. Đường (Lines): ưu tiên diễn biến và đỉnh bất thường

Đường nối các điểm theo trục thời gian, giúp quan sát **đường xu hướng**, độ dốc, đỉnh và thời lượng của bất thường.

Nên chọn đường cho:

- **CPU utilization**, memory working set, queue depth và các gauge cần thấy xu hướng.
- **Latency p95/p99** hoặc thời gian phản hồi trung bình.
- **Request rate**, error rate theo giây và tỉ lệ lỗi.
- Hai hoặc vài series cần so sánh trực tiếp, ví dụ `checkout` với `payments`.

Ví dụ: đường p95 latency từ 0,15 giây lên 1,2 giây lúc 14:03 cho thấy thời điểm và độ lớn của đợt chậm. Đường thường dễ đọc hơn cột nếu mỗi 15 giây có một điểm và panel chứa hàng trăm điểm.

**Hạn chế:** đường nối qua hai mẫu cách xa nhau có thể khiến người xem tưởng dữ liệu đã được quan sát liên tục giữa hai thời điểm. Khi backend có khoảng trống, xem cấu hình **Connect null values** và thể hiện gap rõ ràng.

### 3.2. Vùng tô (Filled area): nhấn quy mô hoặc phần đóng góp

Vùng tô là diện tích giữa đường và đường cơ sở (thường trục 0 khi phù hợp), giúp mắt thấy **quy mô** và **phần chiếm của từng thành phần**.

Hai cách sử dụng khác nhau:

- **Vùng đơn:** Lines với **Fill opacity** vừa phải, **Stacking: Off**. Hữu ích để nhấn mạnh mức sử dụng hay lưu lượng của một series, nhưng sắc độ mạnh có thể lấn át đỉnh nhỏ.
- **Vùng chồng:** Lines + Fill opacity + **Stack series: Normal**. Phù hợp khi các series cùng đơn vị, cùng thời điểm, đại diện những **phần không chồng lắp** của một tổng.

Ví dụ request rate của `checkout` được gắn label `status_class` với các giá trị `2xx`, `4xx`, `5xx`. Ba đường tốc độ này có thể cộng thành tổng request rate **nếu mọi request được phân loại đúng một nhóm**. Stacked area cho thấy tổng tải và phần lỗi đóng góp.

**Không dùng stacking chỉ vì có nhiều đường.** Latency p50, p95, p99 **không cộng được**; cộng ba phân vị thành độ trễ tổng là sai. CPU utilization (%) của nhiều pod cũng không mặc nhiên cộng thành “CPU % của toàn hệ thống” nếu số lõi và cách tính mẫu khác nhau.

### 3.3. Cột (Bars): nhấn từng khoảng hoặc đợt sự kiện

Trong **Time series**, Draw style **Bars** vẽ cột theo trục thời gian. Nó dễ hiểu khi một điểm đại diện cho **số lượng sự kiện trong một cửa sổ** hoặc **một giá trị tổng hợp cho một bucket**.

Ví dụ:

- Số lỗi HTTP 5xx trong mỗi **5 phút**.
- Số log có chuỗi `ERROR` trong từng khoảng **5 phút**.
- Số lần retry hoặc sự kiện deploy theo các bucket thời gian.
- Tốc độ truy cập tính theo phút nếu cần so sánh rõ từng khoảng, với **nhãn đơn vị** chính xác.

**Cần phân biệt:** một cột có giá trị 120 tại 14:05 **không tự có nghĩa** “120 request tại đúng 14:05”. Nó có thể là **120 request trong cửa sổ từ khoảng 14:00 đến 14:05**, tùy cách backend đánh giá biểu thức. Phải ghi **đơn vị và độ rộng cửa sổ** trong tiêu đề/description.

### 3.4. So sánh trực quan đơn giản

~~~mermaid
flowchart TD
    A[Đang đọc một dãy số theo thời gian] --> B{Mỗi điểm diễn tả gì?}
    B -->|Mức / tốc độ / phân vị| C{Muốn nhấn điều gì?}
    C -->|Đỉnh và diễn biến| D[Lines]
    C -->|Quy mô và thành phần cộng được| E[Lines + Fill opacity<br/>Stack Normal nếu phù hợp]
    B -->|Số lượng trong từng khoảng| F[Bars theo thời gian]
    B -->|Trạng thái rời rạc| G[Cân nhắc State timeline]
~~~

## 4. Cấu hình Time series trong Grafana

### 4.1. Tạo một panel dùng chung nguồn dữ liệu

1. Vào **Dashboards → New dashboard → Add visualization** (tên menu có thể khác theo phiên bản).
2. Chọn data source **Prometheus** hoặc nguồn metrics tương thích và nhập truy vấn trong **Query**.
3. Chọn visualization **Time series**; đặt time range có dữ liệu, ví dụ `Last 1 hour`.
4. Tại phần cấu hình panel, tìm nhóm **Graph styles**. Các trường thường gặp là **Draw style**, **Line interpolation**, **Line width**, **Fill opacity**, **Gradient mode**, **Show points**, **Point size**, **Stack series** và **Connect null values**. Vị trí/tên có thể thay đổi theo phiên bản.
5. Chọn Lines hoặc Bars; nếu cần vùng tô, dùng Lines và tăng Fill opacity vừa đủ.
6. Cấu hình **Standard options → Unit**, **Min/Max**, **Display name** và legend; lưu panel vào dashboard.

**Thứ tự nên làm:** xác nhận truy vấn và đơn vị đúng trong **Explore** trước; sau đó mới chọn kiểu vẽ và cách tô màu. Không thể sửa số liệu rate thành count bằng cách đổi Lines sang Bars.

### 4.2. Cấu hình ví dụ theo mục tiêu

| Trường panel | Đường latency p95 | Vùng request rate theo status class | Cột lỗi mỗi 5 phút |
|---|---|---|---|
| **Draw style** | Lines | Lines | Bars |
| **Fill opacity** | 0–10 (ít tô) | 40–70 (tùy độ đọc) | Không bắt buộc; Bars quyết định cách vẽ |
| **Stack series** | Off | Normal | Off nếu chỉ một series |
| **Unit** | `seconds (s)` hoặc `milliseconds (ms)` theo query | `requests/sec` hoặc rate phù hợp | `none` / `short`, số sự kiện |
| **Y-axis minimum** | Cân nhắc 0 để tránh phóng đại biến thiên | Thường 0 khi quan sát tổng tải | Thường 0 để độ cao cột có ý nghĩa |
| **Legend** | Service/quantile rõ ràng | Mỗi status class | Tên `5xx / 5 phút` |
| **Tooltip** | Single/All tùy nhu cầu | All để thấy thành phần theo thời điểm | Xem bucket và số lượng |

Các giá trị Fill opacity trên là **mức gợi ý**, không phải thông số bắt buộc. Với stacked area nhiều nhóm, dùng độ tương phản dễ phân biệt, ưu tiên thứ tự nhóm nhất quán và tránh màu sắc hàm ý sai ngữ nghĩa.

### 4.3. Standard options và Field overrides

**Standard options** áp dụng trên toàn bộ trường/series trong panel, còn **Field overrides** dùng để chỉ định kiểu vẽ, đơn vị, màu, trục hoặc thiết lập riêng cho một trường/series theo tên hay quy tắc match.

Ví dụ trong panel có ba series `success`, `client_error`, `server_error`, có thể cấu hình màu bằng overrides để `server_error` nổi bật. Đừng dùng overrides để “vẽ đẹp” mà khiến dữ liệu cùng đơn vị xuất hiện trên hai trục Y khác tỷ lệ không rõ ràng.

**Cảnh giác trục kép:** nếu cần hiển thị latency (ms) cùng request rate (req/s), dễ hiểu hơn khi tách thành hai panel đồng bộ thời gian; nếu buộc dùng hai Y axes, ghi rõ **đơn vị và trục** của từng series để tránh tương quan ảo.

## 5. Ví dụ 1 — Chọn đường cho CPU utilization và p95 latency

### 5.1. CPU gauge dạng đường

Nếu Prometheus thu thập metric của node exporter với label `mode="idle"`, một biểu thức minh họa về **% CPU đang hoạt động trung bình theo instance** là:

~~~promql
100 * (
  1 - avg by (instance) (
    rate(node_cpu_seconds_total{mode="idle"}[5m])
  )
)
~~~

Giải thích:

1. `node_cpu_seconds_total` là counter tích lũy số giây CPU ở từng trạng thái; **không vẽ counter thô** để diễn tả mức sử dụng CPU.
2. `rate(...[5m])` ước lượng phần thời gian CPU ở trạng thái idle trong cửa sổ 5 phút.
3. `avg by (instance)` lấy trung bình giữa các lõi CPU của mỗi instance.
4. `1 - idle_rate` là phần **không idle**; nhân 100 thành phần trăm.

Hãy dùng **Time series → Lines**, **Unit: Percent (0–100)**, đặt Y min 0 và cân nhắc Y max 100 nếu dữ liệu thật có ngữ nghĩa phần trăm 0–100. Mỗi instance là một đường; có thể lọc chỉ vài instance có liên quan khi số series quá nhiều.

**Giới hạn:** biểu thức giả định metric/labels của node exporter hiện diện và phần “không idle” được chấp nhận là CPU usage trong ngữ cảnh vận hành. Phương pháp đo container CPU, CPU theo cgroup hay CPU tính theo cores có công thức khác; phải đọc định nghĩa metric thực tế.

### 5.2. Độ trễ p95 dạng đường

Với một histogram Prometheus **kiểu bucket cổ điển** có metric `http_request_duration_seconds_bucket`:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{service="checkout"}[5m])
  )
)
~~~

Truy vấn trả về ước lượng **phân vị p95** của độ trễ requests cho `checkout`, với đơn vị **giây**, khi histogram/label thực sự tồn tại. Dùng **Lines** để theo dõi đỉnh bất thường, **Unit: seconds**, tooltip cho biết thời điểm và p95. Nếu muốn hiển thị mili-giây, có thể chọn đơn vị hiển thị tương ứng trong Grafana; **không** đổi nhãn “ms” mà không chuyển đổi giá trị nếu panel không tự xử lý đơn vị.

**Không stack p50, p95, p99**: chúng là các đại lượng thống kê khác nhau, không phải những phần độc lập của một tổng. Với **native histogram** hoặc metric mới, truy vấn có thể khác; ví dụ trên áp dụng cho classic histogram có bucket và label `le`.

### 5.3. Vì sao không ưu tiên cột?

CPU và p95 thường được đánh giá tại nhiều thời điểm và mục tiêu chính là nhận diện **diễn biến của độ trễ/tải**. Cột dày ở tần suất cao dễ khó đọc; biểu đồ vùng với fill lớn có thể che đỉnh nhỏ. Đường, tooltip và một số series quan trọng thường giúp người điều tra nhận ra spike nhanh hơn.

## 6. Ví dụ 2 — Chọn vùng chồng cho thành phần lưu lượng

Giả sử ứng dụng phát counter `http_requests_total` có nhãn `service="checkout"` và `status_class` (một trong `2xx`, `4xx`, `5xx`; có thể có nhóm khác). Muốn biết **tổng request/s thay đổi như thế nào** và **nhóm nào đóng góp**:

~~~promql
sum by (status_class) (
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

Trên panel:

1. Chọn **Time series**, **Draw style: Lines**.
2. Đặt **Fill opacity** khoảng 40–70 để hiển thị vùng rõ nhưng vẫn thấy đường biên.
3. Chọn **Stack series: Normal** khi các status classes **không chồng lặp** và biểu diễn toàn bộ các nhóm muốn cộng.
4. **Unit:** requests/sec hoặc đơn vị rate thích hợp, **Y min: 0**.
5. Hiện legend theo `status_class`; tooltip **All** giúp kiểm tra thành phần tại một thời điểm.

Nếu ba series tại cùng một thời điểm lần lượt có giá trị `80`, `15` và `5` req/s, chiều cao đỉnh vùng chồng là **100 req/s**. Vùng `5xx` đóng góp **5 req/s**, tương đương **5%** tổng đang hiển thị khi toàn bộ nhóm đã được bao phủ. Các số này chỉ để minh họa, không đại diện dữ liệu thật.

### 6.1. Normal stacking và 100% stacking

| Chế độ | Trục Y thể hiện | Phù hợp câu hỏi | Rủi ro |
|---|---|---|---|
| **Off** | Mỗi series trên cùng trục độc lập | So xu hướng của các thành phần | Không thấy tổng tải ngay |
| **Normal** | Tổng cộng dồn theo đơn vị gốc | Tổng lưu lượng và phần đóng góp | Sai nếu series trùng lặp hoặc khác đơn vị |
| **100%** | Tỉ trọng mỗi series trên tổng các series được chọn | Cơ cấu request thay đổi thế nào? | Tổng tải giảm mạnh vẫn có biểu đồ đầy 100%; che khuất quy mô tuyệt đối |

Khi bật **100%**, cần đặt unit tương thích với phần trăm và kiểm tra cách Grafana chuẩn hóa/hiển thị theo phiên bản. **100% của các nhóm được chọn** không mặc nhiên là 100% toàn bộ traffic nếu query bỏ sót trạng thái/tenant/service. Để đánh giá sức tải trong sự cố, ưu tiên **Normal** hoặc đặt kèm một panel đường **tổng req/s**.

### 6.2. Các trường hợp không được cộng

- **p50, p95, p99 latency:** không cộng phân vị.
- **CPU% của node A và node B:** muốn tổng công suất phải quy đổi theo cores/capacity, tránh cộng phần trăm tùy tiện.
- **Tổng request/s** cộng với **request/s theo status class**: tổng đã bao gồm các thành phần; stack sẽ tính **hai lần**.
- **Hai series cùng log sự kiện với nhãn khác nhau**: nếu một sự kiện xuất hiện ở cả hai nhóm, stacked area làm tăng tổng giả.
- **Mỗi series dùng đơn vị khác nhau**, ví dụ MiB với req/s.

Nếu không chắc các nhóm **loại trừ nhau** hoặc có **đủ tất cả nhóm**, trước hết hiển thị Lines, kiểm tra truy vấn/labels và tổng độc lập rồi mới bật stacking.

## 7. Ví dụ 3 — Chọn cột cho số lỗi trong từng khoảng

### 7.1. Số request 5xx trong cửa sổ 5 phút

Với counter ứng dụng có nhãn `code`:

~~~promql
sum(
  increase(
    http_requests_total{service="checkout",code=~"5.."}[5m]
  )
)
~~~

`increase(...[5m])` ước lượng **mức tăng counter trong cửa sổ 5 phút**, xử lý counter reset và có thể cho số không nguyên do cách ngoại suy; không phải số request tại một khoảnh khắc. Khác với `rate(...[5m])` là **request/giây**, `increase(...[5m])` trả về **request trong cửa sổ**.

Đề xuất hiển thị:

- **Draw style: Bars**, **Stack series: Off** khi chỉ có một series, **Unit: short/none** (số sự kiện).
- **Title:** `HTTP 5xx (ước lượng mỗi 5 phút)`; **Description:** “Giá trị tại mỗi mốc được tính từ 5 phút liền trước”.
- **Query step / Min interval:** cân nhắc khoảng 5 phút nếu mong muốn các cột đại diện cho cửa sổ gần như không chồng lấp; kiểm tra step thực trong **Query inspector**.
- **Y min: 0** và tooltip hiển thị mốc thời gian, số ước lượng.

**Lưu ý quan trọng:** Trong PromQL, `increase(metric[5m])` được tính tại **mỗi thời điểm đánh giá**. Nếu Grafana chạy query với **step 30 giây**, các cột kế tiếp là những **cửa sổ 5 phút chồng lấp**, không phải các bucket độc lập. Khi dùng cột để nói “mỗi 5 phút”, phải cấu hình step/bucket có chủ đích và ghi rõ cách tính. Step bằng 5 phút cũng không biến giá trị nội suy thành phép đếm tuyệt đối của một hệ thống sự kiện.

### 7.2. Số log ERROR của Loki

Với Loki đã ingest logs của `checkout`:

~~~logql
sum(
  count_over_time(
    {service_name="checkout"} |= "ERROR" [5m]
  )
)
~~~

Đây là **LogQL metric query**: đếm những log lines khớp điều kiện trong **5 phút trước mỗi thời điểm đánh giá**. Nếu chọn Time series với Draw style Bars, biểu đồ nhấn mạnh những đợt log lỗi. Có thể lọc thêm `namespace` hoặc `pod` nếu là các label sẵn có để phân tích phạm vi.

Đừng đồng nhất số log ERROR với số request lỗi: một request có thể phát nhiều log hoặc không phát log. `count_over_time` đếm **dòng log** đã ingest, phụ thuộc log level, sampling và retention. Khi chưa có log phù hợp, có thể không có series thay vì một số 0.

### 7.3. Khi nào cần Time series Bars, khi nào cần Bar chart?

| Mục tiêu | Nên cân nhắc | Vì sao |
|---|---|---|
| So số lỗi theo **5 phút** trong một ngày | **Time series → Bars** | Trục X là thời gian, hỗ trợ zoom theo thời gian |
| So tổng lỗi theo **service name** trong một kỳ | **Bar chart** | Trục danh mục là tên service, không nhất thiết là trục thời gian |
| So tổng request/s liên tục qua 300 mốc | **Time series → Lines** | Ít rối hơn hàng trăm cột |
| Xem thời điểm deployment và ảnh hưởng lỗi | Time series kết hợp **annotations** nếu có | Annotations đánh dấu sự kiện, không cần biến nó thành một series cột giả |

Khi dùng Bar chart theo danh mục, query hoặc transformations cần đưa dữ liệu về cấu trúc nhóm và giá trị thích hợp; đổi visualization không tự tổng hợp dữ liệu theo service.

## 8. Độ phân giải, step và tính trung thực của biểu đồ

### 8.1. Scrape interval, query step và rate window

Ba tham số có chức năng khác nhau:

| Tham số | Ví dụ | Ý nghĩa |
|---|---|---|
| **Scrape interval** | Prometheus scrape mỗi `15s` | Khoảng thu thập mẫu từ target |
| **Query step** | Grafana đánh giá query mỗi `1m` | Khoảng giữa các giá trị trên biểu đồ range query |
| **Range window** | `rate(metric[5m])` | Dữ liệu 5 phút được dùng để tính một điểm rate |

Ví dụ Prometheus scrape mỗi 15 giây, Grafana query step 1 phút và `rate(...[5m])`. Mỗi điểm của đường biểu diễn **tốc độ ước lượng trên cửa sổ 5 phút**, đánh giá cách nhau 1 phút. Các cửa sổ liên tiếp **chồng lấp**; không được hiểu mỗi điểm là một phút độc lập.

### 8.2. Max data points và Min interval

Panel hẹp hoặc time range rất dài có thể khiến Grafana chọn step lớn; đỉnh ngắn sẽ ít được thể hiện. Trong panel Query options, các thông số **Max data points** và **Min interval** giúp điều chỉnh số điểm và khoảng đánh giá, tùy plugin/data source.

Ví dụ sự cố kéo dài 20 giây trong khoảng báo cáo 7 ngày, biểu đồ step 30 phút có thể làm mờ tác động. Khi điều tra:

1. Thu hẹp **time range** quanh đỉnh nghi vấn.
2. Xem **step** thực và độ rộng cửa sổ hàm rate/increase.
3. So biểu thức trên Explore với time range hẹp hơn và dữ liệu nguồn hiện có.
4. Đánh giá retention, downsampling và giới hạn backend trước khi kết luận dữ liệu biến mất.

**Không tăng Max data points vô hạn**: số series lớn × số điểm lớn làm query tốn tài nguyên và panel khó đọc.

### 8.3. Hình dạng thay đổi không đồng nghĩa dữ liệu nguồn đã đổi

Đường và cột chỉ là hai hình thức thể hiện **cùng một chuỗi số**; nhưng **interpolation**, **stacking**, **fill**, **trục Y** và **step** có thể tạo cảm giác khác. Trước khi nói “sự cố vừa tăng”, so:

- Query expression có giống nhau không?
- Data source/tenant và time range có giống nhau không?
- Hai panel có cùng step/interval, transformation và unit không?
- Có series nào thiếu mẫu hoặc null được nối qua không?

Sử dụng **Query inspector** hoặc xem kết quả dạng Table trong Explore để đối chiếu các timestamp và giá trị thực.

## 9. Null, điểm thiếu, trục Y và các sai lầm thị giác

### 9.1. Không có dữ liệu không đồng nghĩa bằng 0

Một series có thể mất mẫu do exporter DOWN, timeout, scrape thất bại, pod đã kết thúc hoặc log/traces không được gửi. Khi vẽ Lines, tùy cấu hình **Connect null values**, Grafana có thể để **khoảng đứt** hoặc nối đường qua điểm thiếu.

**Khi tìm lỗi hạ tầng**, nên cân nhắc giữ khoảng đứt để người xem thấy mất dữ liệu. Chỉ điền/biến null thành 0 khi **ngữ nghĩa nghiệp vụ** cho phép và có bằng chứng rằng vắng event tương đương không có sự kiện. Đặc biệt không tự đổi “chưa thu thập metrics” thành “CPU bằng 0%”.

### 9.2. Trục Y phù hợp với loại chỉ số

- **Cột đếm số lượng** thường nên bắt đầu tại 0; nếu cắt trục ở 90, cột 100 và 110 có thể bị nhìn thành chênh lệch rất lớn.
- **Đường đo latency** có thể dùng auto scaling để thấy thay đổi nhỏ, nhưng phải hiện đơn vị và phạm vi Y; cần chú thích nếu dùng min khác 0.
- **Tỉ lệ 0–100%** có thể dùng miền trục 0–100 để người xem hiểu mức tuyệt đối; nếu dùng auto range, phải xem nhãn trục trước khi nhận định “tăng gấp đôi”.
- **Chuỗi có giá trị âm** (ví dụ độ lệch, điều chỉnh tồn kho) cần xử lý đường cơ sở và stacking cẩn thận. Không tô vùng “khối lượng dương” cho dữ liệu không có ý nghĩa cộng.

### 9.3. Quá nhiều series và phối màu

Với hàng trăm pod, stacked area thành dải màu khó đọc và tooltip quá dài. Hãy ưu tiên:

1. Tổng hoặc top N series quan trọng theo truy vấn phù hợp.
2. Group theo service, namespace, status class có ý nghĩa.
3. Một số series tiêu điểm bằng overrides hoặc tách dashboard panel.
4. Legend hiển thị **đơn vị**, mô tả metric và các nhóm không chồng lấp.

**Đừng bỏ series chỉ để biểu đồ gọn mà không giải thích**: nếu stacked area chỉ còn một phần dữ liệu, chiều cao đỉnh không phải tổng toàn hệ thống.

### 9.4. Annotations, threshold và transformations

Annotations có thể đánh dấu thời điểm deploy, incident hoặc cấu hình thay đổi mà không làm thay đổi dữ liệu metrics. Thresholds giúp thấy điểm vượt SLO/SLA; lựa chọn màu/threshold phải dựa vào đơn vị đã xác minh. Transformations có thể join, rename, reduce hoặc tổ chức fields trước khi vẽ, nhưng **không tạo ra dữ liệu thật** và có thể làm mất series khi lọc sai.

Khi panel hiển thị bất thường, hãy xác nhận query gốc trong **Explore** trước khi điều chỉnh override hoặc transformation. Việc chuyển giữa Lines/Bars không sửa được lỗi nhãn, timezone, sampling hoặc permissions.

## 10. Thực hành: tạo ba panel cho dịch vụ checkout

### 10.1. Điều kiện chuẩn bị

Cần Grafana có data source Prometheus đang trả metrics với metric names và labels tương thích ví dụ; nếu chỉ có Prometheus self-scrape, bạn có thể thay bằng metric `up` hoặc metrics thật của lab để tập thao tác đồ họa. Để chạy LogQL cần **Loki đã ingest log**. Không dùng các truy vấn ví dụ để kết luận ứng dụng của bạn có dữ liệu `checkout` nếu chưa instrument.

Mục tiêu tạo dashboard `Checkout - Time Series Lab` với **ba panel cùng time range**, ví dụ `Last 6 hours`, hiển thị timezone thống nhất. Dùng tài khoản có quyền tạo/sửa dashboard và truy vấn các data sources.

### Panel A — Đường: p95 latency

1. Mở Explore với Prometheus, chạy biểu thức `histogram_quantile(...)` ở mục 5.2, xác nhận có dữ liệu và unit giây.
2. Tạo Time series panel, đặt **Draw style: Lines**, **Fill opacity gần 0**, **Stack: Off**.
3. Chọn **Unit: seconds**, đặt tiêu đề `Checkout - p95 latency`, legend mô tả p95.
4. Lưu và kiểm tra khi zoom vào một khoảng tăng độ trễ, đường có thể hiện rõ đỉnh và duration không.

**Kết quả mong đợi:** người đọc xác định được khi nào p95 cao, cao bao nhiêu giây và kéo dài bao lâu; không cộng p95 với trung bình/p99.

### Panel B — Vùng: request rate theo status class

1. Trong Explore, chạy truy vấn `sum by (status_class) (rate(...[5m]))` ở mục 6.
2. Chọn **Lines** + **Fill opacity khoảng 50**, **Stack: Normal**.
3. Đặt **Unit: requests/sec**, **Y min: 0**; dùng legend `status_class` và tooltip All.
4. So với truy vấn tổng request/s độc lập để kiểm tra các thành phần đã bao phủ đủ hay chưa.

**Kết quả mong đợi:** chiều cao tổng của vùng có ý nghĩa như tổng request/s **khi thành phần không chồng lặp và đầy đủ**; người dùng thấy `5xx` tăng trong thời điểm bất thường.

### Panel C — Cột: số request lỗi/5 phút

1. Trong Explore, chạy `sum(increase(http_requests_total{service="checkout",code=~"5.."}[5m]))`. Nếu data source dùng `status` thay `code`, điều chỉnh theo label thật.
2. Chọn **Draw style: Bars**, **Stack: Off**, **Y min: 0**, đơn vị **số lượng**.
3. Đặt **Min interval/step** phù hợp khoảng 5 phút nếu mục tiêu là so các cửa sổ gần như độc lập; kiểm tra **step thực** ở Query inspector.
4. Đặt tiêu đề `Checkout - HTTP 5xx trong 5 phút` và mô tả “Giá trị là mức tăng counter ước lượng trong 5 phút liền trước thời điểm đánh giá”.

**Kết quả mong đợi:** cột giúp so cường độ lỗi theo các khoảng, nhưng không được nói mỗi cột là số event rời rạc độc lập nếu các cửa sổ truy vấn chồng lấp.

### 10.2. So ba panel trên cùng mốc thời gian

Giả sử cả ba panel tăng bất thường gần **2026-12-08T03:15:00Z** (mốc **minh họa**):

1. Đặt dashboard cùng **UTC time range**, ví dụ từ 03:00 đến 03:30 UTC.
2. Tìm lúc p95 latency tăng trên đường và lúc vùng `5xx` phình lên.
3. Xem các cột số lỗi theo khoảng; xác định đây là tăng số lỗi tuyệt đối hay chỉ là tăng tỉ lệ.
4. Mở **Explore** từ panel theo thao tác được hỗ trợ, lấy query và time range để điều tra.
5. Nếu có Loki, truy vấn LogQL tìm log gần lúc bất thường:

   ~~~logql
   {service_name="checkout"} |= "ERROR"
   ~~~

6. Nếu logs có `trace_id` và Tempo đã ingest trace tương ứng, mở trace để kiểm tra spans chậm. Cấu hình data links/correlations và phân quyền phải đúng; chỉ đổi hình dạng biểu đồ không tạo ra liên kết liên tín hiệu.

## 11. Bảng chẩn đoán khi biểu đồ gây hiểu nhầm

| Triệu chứng | Khả năng cao | Hướng khắc phục |
|---|---|---|
| Vẽ `http_requests_total` thành đường dốc lên mãi | Dùng counter thô thay vì tốc độ | Dùng `rate()` cho req/s, `increase()` cho số trong cửa sổ |
| Cột `increase(...[5m])` xuất hiện mỗi 15 giây | Query step nhỏ hơn cửa sổ, các cột **chồng lấp dữ liệu thời gian** | Điều chỉnh step/time range và ghi rõ mỗi giá trị là mức tăng 5 phút trước |
| Vùng stacked cao hơn tổng request/s thật | Nhóm trùng lặp hoặc có cả tổng và thành phần | Kiểm tra bộ lọc, nhãn và phép cộng; bỏ series đếm hai lần |
| Stacked p95+p99 cho ra đường cao bất thường | Cộng phân vị không có ý nghĩa | Đổi sang Lines, Stacking Off |
| 100% stacked luôn đầy, không thấy sụt tải | Chuẩn hóa tỉ trọng làm mất thông tin quy mô | Thêm panel tổng req/s hoặc đổi sang Normal |
| Grafana hiển thị 95 thay vì 0,95 hoặc 9.500% | Nhầm tỉ lệ 0–1 với % 0–100 | Chọn đúng Unit Percent (0.0–1.0) hoặc Percent (0–100) tùy dữ liệu |
| CPU “bằng 0” lúc exporter ngừng | Chuyển null/no data sang 0 | Giữ gap, kiểm tra `up` và nguồn dữ liệu |
| Spike ngắn biến mất khi xem 7 ngày | Step lớn, aggregation/smoothing | Zoom, kiểm tra Max data points, step, rate window và downsampling |
| Panel latency có trục Y là bytes | Chọn nhầm unit/override | Sửa đơn vị theo định nghĩa metric; kiểm tra query |
| Lines và Bars trên hai panel khác số liệu | Khác query, time range, step hoặc transformation | So raw data trong Explore và Query inspector |
| Cột theo giờ địa phương lệch ngày | Khác timezone hoặc bucket theo lịch | Đối chiếu UTC start/end, timezone dashboard và quy tắc grouping |
| `No data` trong panel lỗi nhưng Explore có kết quả | Panel dùng nhầm data source, variable, time range hoặc transformation | So UID, query, khung thời gian và field overrides |

## 12. Nguyên tắc chọn cách vẽ khi trực sự cố

1. **Xác định ngữ nghĩa metric** trước khi chọn kiểu vẽ: gauge, counter, rate, thống kê phân vị hoặc số lượng theo cửa sổ.
2. **Đường** phù hợp đọc biến động và đỉnh, **vùng** phù hợp thể hiện quy mô/thành phần cộng được, **cột** phù hợp so số lượng/tổng hợp theo từng khoảng.
3. **Chọn trục Y và unit trước khi tạo ấn tượng thị giác**: s, ms, bytes, requests/s, số request, % từ 0–1 hay 0–100.
4. **Kiểm tra dữ liệu thiếu**: gap có thể phản ánh mất telemetry, không phải giá trị bằng 0.
5. **Giữ time range và query step nhất quán** khi so hai panel; chú ý cửa sổ `rate()`/`increase()`/`count_over_time()`.
6. **Không stack đại lượng không cộng được**, không dùng 100% stacked khi cần thấy mức tải tuyệt đối.
7. **Kiểm chứng trong Explore** trước khi kết luận, và dùng Loki/Tempo để tìm bằng chứng nguyên nhân nếu dữ liệu và liên kết đã sẵn sàng.

## 13. Bài tập tự kiểm tra

### Bài tập A — Chọn kiểu vẽ

Chọn Lines, Filled area hoặc Bars; giải thích lý do:

| Tình huống | Gợi ý |
|---|---|
| Theo dõi p99 latency của API trong 2 giờ | **Lines**; cần thấy spike và thời điểm |
| Xem request/s theo các nhóm `2xx`, `4xx`, `5xx` | **Stacked area** nếu phân nhóm loại trừ nhau và đầy đủ |
| So số HTTP 5xx trong các cửa sổ 5 phút | **Bars**, kiểm tra cửa sổ và step |
| Theo dõi CPU usage % của hai node | **Lines**; không cộng phần trăm thành tổng tùy tiện |
| Theo dõi trạng thái Ready/NotReady theo thời gian | Cân nhắc **State timeline**, thay vì buộc dùng một trong ba cách trên |

### Bài tập B — Chỉnh lỗi biểu đồ

Một nhóm đang vẽ `http_requests_total` bằng Bars và gọi mỗi cột là “số request/phút”. Hãy chỉ ra ít nhất hai vấn đề và viết PromQL thay thế khi cần số request trong cửa sổ 1 phút.

**Định hướng:** counter thô là số tích lũy, không phải số trong một phút. Nếu metric có nhãn phù hợp:

~~~promql
sum(increase(http_requests_total{service="checkout"}[1m]))
~~~

Sau đó kiểm tra scrape interval, time range, query step khoảng 1 phút, mô tả cửa sổ và cách Prometheus nội suy counter.

### Bài tập C — Normal hay 100% stacking?

Tại thời điểm A, service có 100 req/s gồm 90 thành công và 10 lỗi; tại B có 10 req/s gồm 9 thành công và 1 lỗi. Với **100% stacked**, cả A và B đều cho tỷ trọng thành công 90%, lỗi 10%.

**Câu hỏi:** biểu đồ nào cho thấy sự sụt tải từ 100 xuống 10 req/s? Vì sao?

**Định hướng:** **Normal stacking** hoặc panel tổng req/s cho thấy quy mô thật; **100%** chỉ thể hiện cơ cấu, không thể hiện mức tải tuyệt đối.

### Bài tập D — Điều tra spike bị bỏ sót

Trong dashboard 7 ngày, đường 5xx rate trông phẳng; khi mở Explore trong 30 phút quanh sự cố thì xuất hiện spike. Hãy kể các thông số cần đối chiếu và cách kiểm chứng.

**Định hướng:** time range, step, Max data points, Min interval, rate window, query expression, backend downsampling/retention và quyền truy vấn. So raw timestamps/values trên Explore trước khi kết luận dữ liệu thay đổi.

### Checklist hoàn thành

- [ ] Phân biệt được gauge, counter thô, rate, tổng theo cửa sổ, phân vị và tỉ lệ.
- [ ] Biết cách tạo **Lines**, **Bars** và **Filled area** trong Time series.
- [ ] Biết khi nào bật **Normal stacking**, khi nào không stacking và hạn chế của **100% stacking**.
- [ ] Chọn đúng đơn vị, trục Y và legend cho p95 latency, request rate, error count.
- [ ] Giải thích đúng vai trò của scrape interval, query step, rate window và khoảng log count.
- [ ] Phát hiện được biểu đồ gây hiểu nhầm do counter thô, dữ liệu thiếu, trục kép hoặc quá nhiều series.
- [ ] Đối chiếu được ít nhất một biểu đồ với dữ liệu truy vấn trong Explore và biết lúc nào chuyển sang logs/traces.

## 14. Tài liệu tham khảo chính thức

- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/time-series/).
- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/).
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-overrides/).
- [Grafana — Query and transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/).
- [Grafana — Bar chart visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/bar-chart/).
- [Grafana — State timeline visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/state-timeline/).
- [Prometheus — Functions: rate, increase, histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/).
- [Loki — LogQL metric queries](https://grafana.com/docs/loki/latest/query/metric_queries/).

**Ghi nhớ:** **Đường** giúp đọc xu hướng và đỉnh của gauge, rate, latency; **vùng tô** giúp thể hiện quy mô và thành phần khi chúng cộng được; **cột** giúp so số lượng trong từng cửa sổ thời gian. Một biểu đồ đáng tin phải ghi rõ **đại lượng, đơn vị, time range và cách tính mỗi điểm**, đồng thời không che giấu dữ liệu thiếu hoặc tạo tổng sai do stacking.
