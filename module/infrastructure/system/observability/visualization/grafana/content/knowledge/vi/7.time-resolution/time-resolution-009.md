# Phân biệt lấy mẫu hiển thị với cửa sổ tính toán trong truy vấn

Một panel Grafana đang hiển thị **1 giờ dữ liệu**, mỗi điểm trên biểu đồ cách nhau khoảng **1 phút**, nhưng truy vấn lại tính **tốc độ request trên cửa sổ 5 phút**. Ba con số này mô tả ba việc khác nhau. Nếu nhầm chúng với nhau, người học dễ kết luận rằng “Grafana đã bỏ qua 4 phút dữ liệu”, hoặc “mỗi điểm là số request xảy ra đúng trong 1 phút”. Cả hai kết luận đều không nhất thiết đúng.

Bài học thuộc chương **Thời gian và độ phân giải** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Trong module, người học thiết kế dashboard để truy vấn và trực quan hóa **metrics, logs, traces** từ Prometheus, Loki, Tempo hoặc nguồn tương thích, đồng thời sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố. Bài này tập trung vào việc hiểu **thời gian được chọn**, **các điểm được truy vấn/hiển thị** và **khoảng dữ liệu mà mỗi phép tính sử dụng** trước khi diễn giải bất kỳ đường biểu đồ nào.

> **Quy tắc nhớ:** **Time range** xác định *ta xem giai đoạn nào*; **query step/độ phân giải** xác định *ta đánh giá và thường vẽ kết quả ở những mốc nào*; **cửa sổ tính toán (range window)** xác định *mỗi kết quả nhìn lại bao xa*. **Scrape interval** lại là nhịp thu thập mẫu ở nguồn. Chúng liên quan, nhưng không đồng nhất.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **dashboard time range**, **refresh interval**, **scrape interval**, **query step**, **Max data points** và **range window**.
2. Đọc đúng ý nghĩa của **PromQL range selector [5m]** khi panel hiển thị các điểm cách nhau 30 giây hoặc 2 phút.
3. Hiểu cách **$__interval**, **$__interval_ms**, **$__range**, **$__rate_interval** ảnh hưởng tới truy vấn trong Grafana.
4. Chọn độ phân giải và cửa sổ tính **rate**, **increase**, **avg_over_time**, **max_over_time**, **min_over_time** phù hợp.
5. Giải thích vì sao khi thay đổi độ rộng panel hoặc time range, đồ thị có thể đổi hình dù nguồn dữ liệu không bị thay đổi.
6. Nhận biết rủi ro bỏ lỡ spike, che khuất outage ngắn, làm mượt quá mức, dữ liệu thưa hoặc tưởng **No data** là **0**.
7. Kiểm tra biểu thức, step và số điểm thực tế bằng **Query inspector**, **Inspect → Data** và thử nghiệm trong Explore.

## 2. Bốn lớp thời gian trong biểu đồ Grafana

Giả sử hệ thống có Prometheus lấy mẫu target mỗi **15 giây**. Người trực mở dashboard trong **1 giờ** và Grafana yêu cầu backend đánh giá truy vấn sau mỗi **1 phút**. Truy vấn là:

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

Bảng sau cho thấy bốn con số độc lập:

| Khái niệm | Ví dụ | Quyết định điều gì? | Nơi điều khiển |
|---|---|---|---|
| **Scrape interval** | 15 giây | Prometheus thường đọc giá trị metric từ target bao lâu một lần | Prometheus scrape config / job config |
| **Dashboard time range** | Last 1 hour | Khoảng thời gian cần xem kết quả | Time picker trong Grafana |
| **Query step / resolution** | 1 phút | Những mốc đánh giá của truy vấn range và khoảng cách điểm kết quả yêu cầu | Grafana panel/query và data source |
| **Cửa sổ tính toán** | [5m] | Mỗi lần đánh giá hàm **rate** dùng mẫu trong khoảng bao lâu trước mốc đó | Biểu thức PromQL/LogQL |

Còn **refresh interval** như **30 giây** là lịch **chạy lại truy vấn để cập nhật dashboard**. Nó không tự đặt scrape interval, không tự biến step thành 30 giây và không thay thế **[5m]**.

### 2.1. Trực quan hóa các mốc

Giả sử Prometheus đã ghi mẫu tại 09:55:00, 09:55:15, 09:55:30,… Cùng một query range có thể được đánh giá tại 10:00, 10:01 và 10:02:

~~~mermaid
flowchart TD
    S["Scrape metric mỗi 15 giây<br/>mẫu thô được lưu trong Prometheus"] --> Q["PromQL range query<br/>time range: 1 giờ, step: 1 phút"]
    Q --> A["Đánh giá 10:00<br/>rate dùng cửa sổ 5 phút trước 10:00"]
    Q --> B["Đánh giá 10:01<br/>rate dùng cửa sổ 5 phút trước 10:01"]
    Q --> C["Đánh giá 10:02<br/>rate dùng cửa sổ 5 phút trước 10:02"]
    A --> V["Các giá trị kết quả tại 10:00, 10:01, 10:02..."]
    B --> V
    C --> V
    V --> G["Grafana Time series panel"]
~~~

Hai cửa sổ liên tiếp **chồng lấp nhau 4 phút** khi step là 1 phút và window là 5 phút. Mỗi điểm không đo một “phút riêng biệt”: đó là **kết quả tính lại trên cửa sổ trượt**. Vì vậy đường rate có thể trông tương đối mượt và các điểm liên tiếp có tương quan với nhau.

### 2.2. Ví dụ ngắn ở ba thời điểm

| Mốc đánh giá kết quả | Query step | Phạm vi dữ liệu dùng cho **rate(...[5m])** |
|---|---|---|
| 10:00 | 1 phút | Khoảng 09:55 đến 10:00 |
| 10:01 | 1 phút | Khoảng 09:56 đến 10:01 |
| 10:02 | 1 phút | Khoảng 09:57 đến 10:02 |

Bảng giản lược cách mô tả cửa sổ; bộ máy truy vấn có quy tắc chính xác về biên khoảng và mẫu có thể dùng. **rate** không chỉ trừ hai giá trị tại hai đầu mốc một cách máy móc: nó tính tốc độ từ các mẫu counter trong range, xử lý reset counter và có cơ chế ngoại suy phù hợp.

## 3. Time range, query step và số điểm hiển thị

### 3.1. Time range trả lời câu hỏi “xem bao lâu?”

Grafana time picker có thể chọn:

- **Last 15 minutes**: theo dõi sự cố đang diễn ra.
- **Last 1 hour**: xem trước và sau mốc bất thường.
- **Last 24 hours**: tìm biến động trong một ngày.
- **Khoảng tuyệt đối**: so sánh chính xác một incident đã biết, ví dụ từ 13:45 đến 14:30.
- **Time range riêng của panel** khi cấu hình thích hợp: một panel có thể dùng phạm vi khác dashboard, cần hiển thị rõ để tránh so sánh sai.

Đổi từ 1 giờ sang 24 giờ làm thay đổi **tập thời điểm cần đánh giá** và thường khiến Grafana đề xuất **step lớn hơn** để giữ số điểm trong mức có thể xử lý. Điều đó chưa có nghĩa Prometheus đã thay đổi nhịp scrape.

### 3.2. Query step trả lời “đánh giá ở những thời điểm nào?”

Một truy vấn range của Prometheus có thể được hiểu khái niệm như:

~~~text
query_range(
  query = "sum(rate(http_requests_total{service='checkout'}[5m]))",
  start = 09:00,
  end = 10:00,
  step = 60s
)
~~~

Đoạn trên mô tả tham số logic của API Prometheus, **không phải cú pháp PromQL để dán vào ô query**. Với start/end căn đúng mốc phút, kết quả được đánh giá xấp xỉ **61 lần**, tại mỗi phút từ 09:00 đến 10:00. Mỗi giá trị vẫn tính bằng cửa sổ **5 phút** kết thúc tại mốc đánh giá tương ứng.

Ước lượng số điểm trên một series:

~~~text
số điểm ≈ (độ dài time range / query step) + 1
~~~

Số điểm thực tế còn tùy mốc căn chỉnh, dữ liệu vắng mặt, loại query, biến đổi và cách backend trả dữ liệu.

| Time range | Step | Số lần đánh giá xấp xỉ trên một series |
|---|---|---:|
| 1 giờ | 15 giây | 241 |
| 1 giờ | 1 phút | 61 |
| 1 giờ | 5 phút | 13 |
| 6 giờ | 1 phút | 361 |
| 24 giờ | 5 phút | 289 |

**Step lớn hơn** tạo ít thời điểm đánh giá hơn. Với dữ liệu nhanh thay đổi, panel có thể bỏ qua đỉnh ngắn **nếu phép tính tại mỗi mốc không bảo toàn cực trị**. Nhưng step lớn không luôn có nghĩa backend chỉ đọc một mẫu thô mỗi step: query **rate(...[5m])** vẫn có thể đọc nhiều mẫu scrape trong từng cửa sổ.

### 3.3. Max data points và độ rộng panel

Grafana thường ước tính **độ phân giải truy vấn** từ khoảng thời gian đang xem và **số điểm tối đa mong muốn**, có liên quan đến độ rộng thực tế của biểu đồ. Panel có thể có thiết lập **Max data points**, giúp giới hạn số mốc cần truy vấn cho việc vẽ.

Ví dụ, với time range 1 giờ và mục tiêu khoảng 120 điểm, bước thời gian thô sẽ xấp xỉ:

~~~text
3600 giây / 120 điểm ≈ 30 giây mỗi điểm
~~~

Trong thực tế, Grafana/data source có thể làm tròn interval, áp **Min interval / Min step**, giới hạn backend hoặc quy tắc nội suy khác; vì vậy **không bảo đảm step chính xác 30 giây hay số điểm trả đúng 120**.

- Tăng Max data points có thể yêu cầu **step nhỏ hơn** (chi tiết hơn).
- Giảm Max data points có thể yêu cầu **step lớn hơn** (ít điểm hơn).
- Thay đổi chiều rộng panel có thể khiến step được tính lại.
- **Không thay đổi cấu hình scrape interval** của Prometheus chỉ bằng Max data points.

**Đừng đồng nhất “hiển thị” với “cắt dữ liệu thô”:** Backend có thể dùng nhiều mẫu trong mỗi phép tính rồi trả về ít điểm kết quả; visualization lại có thể có thêm bước xử lý cách vẽ.

### 3.4. Min interval, Min step và Min time interval

Tên thiết lập khác nhau theo phiên bản Grafana, plugin và vị trí cấu hình. Về mặt ý nghĩa:

- **Min interval** hoặc thiết lập độ phân giải tối thiểu ở panel/query có thể ngăn Grafana chọn một khoảng điểm quá nhỏ.
- Với **Prometheus**, **Min step** trong query editor có vai trò điều chỉnh mức thấp nhất của query step; trong cách tính **$__rate_interval**, Grafana dùng scrape interval của data source hoặc giá trị phù hợp từ query Min step theo cấu hình.
- Thiết lập **Scrape interval**/cấu hình nguồn Prometheus mô tả nhịp thu thập thực tế. Không thể tạo thêm dữ liệu đã không được scrape chỉ bằng giảm step.
- Thiết lập **Min interval** ở tùy chọn truy vấn hoặc transformation **không nhất thiết** được dùng làm scrape interval cho **$__rate_interval**. Cần kiểm tra cấu hình Prometheus source và query thực tế.

Vì vậy khi gặp panel có ít điểm, đừng chỉ đổi một tham số có chữ **interval** mà chưa xác định nó thuộc **query resolution**, **scrape** hay **range window**.

## 4. Cửa sổ tính toán trong truy vấn là gì?

### 4.1. Range selector [5m] lấy nhiều mẫu quanh một lần đánh giá

Trong PromQL:

~~~promql
rate(http_requests_total{service="checkout"}[5m])
~~~

Biểu thức **[5m]** chọn **các mẫu counter trong 5 phút vừa qua ở mỗi thời điểm đánh giá**. Hàm **rate** ước lượng tốc độ tăng của counter, thông thường tính theo **request/giây**. Nó cần đủ mẫu để tính; chỉ một mẫu không thể cho tốc độ đáng tin cậy.

Cửa sổ **[5m]** không có nghĩa:

- Grafana chỉ hiển thị 5 phút.
- Panel cứ đúng 5 phút mới vẽ một điểm.
- Prometheus scrape mỗi 5 phút.
- Mỗi điểm cho biết “số request trong đúng 5 phút đó” mà không cần xem đơn vị.

Các hàm khác cũng có cửa sổ riêng, nhưng kết quả khác nhau:

| Biểu thức minh họa | Loại metric phù hợp | Mỗi điểm biểu diễn |
|---|---|---|
| **rate(counter[5m])** | Counter | Tốc độ tăng ước lượng trung bình, đơn vị /giây |
| **increase(counter[5m])** | Counter | Mức tăng ước lượng trong 5 phút, đơn vị của counter |
| **avg_over_time(gauge[5m])** | Gauge | Trung bình giá trị gauge trong cửa sổ |
| **max_over_time(gauge[5m])** | Gauge | Giá trị lớn nhất trong các mẫu quan sát được của cửa sổ |
| **min_over_time(gauge[5m])** | Gauge | Giá trị nhỏ nhất trong các mẫu quan sát được của cửa sổ |
| **count_over_time(metric[5m])** | Time series | Số mẫu có mặt trong cửa sổ, **không phải số sự kiện** nếu metric không mã hóa sự kiện theo mẫu |

**rate** và **increase** phụ thuộc loại metric. Counter có thể reset; gauge có thể lên xuống tùy tình trạng. Đừng lấy rate từ một gauge rồi diễn giải như request/giây chỉ vì biểu thức chạy được.

### 4.2. Cửa sổ dài làm mượt nhưng tăng độ trễ phản ánh biến động

Giả sử số request HTTP 5xx tăng đột ngột trong **30 giây** rồi phục hồi. Khi tính **rate(...[1m])**, biến động có thể nổi bật hơn; khi tính **rate(...[15m])**, tác động bị trải rộng trên thời gian dài hơn và đỉnh thấp đi.

Cửa sổ dài có ưu điểm: ổn định hơn khi metric thưa hoặc lưu lượng ít, ít chịu nhiễu. Nhược điểm: **che mức độ cực đại ngắn**, làm biến động còn xuất hiện sau khi sự cố đã hết và làm khó xác định chính xác mốc bắt đầu/kết thúc.

Cửa sổ quá ngắn có nguy cơ không đủ mẫu, nhiều đoạn **No data**, dao động mạnh, nhạy với jitter hoặc mất scrape.

**Không có một cửa sổ tốt cho mọi câu hỏi.** Dashboard tổng quan có thể ưu tiên tín hiệu ổn định, còn điều tra sự cố nhanh cần xem thêm cửa sổ ngắn để xác định biến động.

### 4.3. Query step nhỏ cũng không khôi phục spike đã bị cửa sổ làm mượt

Nếu giữ truy vấn **rate(...[15m])** nhưng giảm step từ 1 phút xuống 15 giây, ta nhận **nhiều điểm hơn** của **cùng phép tính trung bình trên 15 phút**. Đường có thể mịn hơn về độ phân giải, nhưng **không tự trở thành tín hiệu 15 giây**.

Ngược lại, giữ **rate(...[1m])** mà tăng step từ 15 giây lên 5 phút có thể chỉ đánh giá ở những mốc thưa và bỏ lỡ nhiều biến động giữa các mốc. Cả hai quyết định ảnh hưởng đồ thị theo các cơ chế khác nhau.

## 5. $__interval, $__range và $__rate_interval trong Grafana

Để tránh phải chỉnh tham số mỗi khi zoom, Grafana cung cấp các **built-in interval variables/macros**. Chúng được nội suy trước khi gửi truy vấn; giá trị thực phụ thuộc panel, time range, data source và cài đặt tương ứng.

### 5.1. $__interval: thời gian giữa các điểm truy vấn mong muốn

**$__interval** thể hiện khoảng thời gian mà Grafana tính cho **độ phân giải**, thường liên quan đến:

~~~text
$__interval ≈ (to - from) / resolution
~~~

Đây là xấp xỉ khái niệm; kết quả còn tùy bước làm tròn và các giới hạn interval.

Ví dụ time range 1 giờ, resolution khoảng 120 điểm → **$__interval** có thể gần **30s**.

**Ứng dụng:** Chọn kích thước bucket để nhóm dữ liệu theo thời gian, ví dụ trong truy vấn SQL dùng macro nhóm thời gian phù hợp của datasource; hoặc trong LogQL dùng interval làm cửa sổ nếu muốn bucket thích ứng và chấp nhận hệ quả ngữ nghĩa của việc đổi cửa sổ.

**Lưu ý đặc biệt với counter:** Không mặc định dùng **[$__interval]** cho **rate** của Prometheus. Nếu interval được tính nhỏ hơn nhịp scrape (hoặc chỉ gần một scrape interval), không có đủ mẫu để tính tốc độ; Grafana cung cấp **$__rate_interval** cho nhu cầu này.

### 5.2. $__interval_ms và $__range

- **$__interval_ms**: biến thể của interval theo **mili giây**; hữu ích trong ngữ cảnh data source/macro cần số đo đó.
- **$__range**: tổng chiều dài **time range** đang xem, ví dụ **1h**, không phải độ phân giải và không phải scrape interval.
- **$__range_s** hoặc **$__range_ms**: cách biểu diễn thời lượng range theo giây/mili giây khi plugin hỗ trợ biến tương ứng.

Ví dụ, khi dashboard được đổi từ **Last 1 hour** sang **Last 24 hours**, **$__range** đổi từ khoảng **1h** thành **24h**. Trong khi đó **$__interval** thường tăng theo số điểm yêu cầu và bề rộng panel.

**Cẩn thận:** Dùng **rate(counter[$__range])** biến mỗi điểm thành tốc độ trung bình tính trên **toàn khung thời gian** trước điểm đánh giá. Ngoài mục đích phân tích rất cụ thể, điều đó dễ tạo đường gần như phẳng hoặc mô tả cả dữ liệu trước phần đang xem, không phản ánh spike cục bộ.

### 5.3. $__rate_interval: cửa sổ dành cho rate trong Prometheus

Grafana cung cấp **$__rate_interval** trong truy vấn Prometheus để chọn cửa sổ phù hợp hơn cho **rate** và một số phép xử lý counter. Theo cách tính tiêu chuẩn của Grafana cho Prometheus:

~~~text
$__rate_interval = max(
  $__interval + scrape_interval,
  4 * scrape_interval
)
~~~

Trong công thức này, **scrape_interval** được xác định theo cấu hình data source Prometheus hoặc query Min step phù hợp, không đơn thuần từ thao tác tăng độ rộng panel. Công thức nhằm đảm bảo cửa sổ có độ dài tối thiểu để chứa đủ mẫu và giảm hiện tượng trượt bỏ mẫu giữa các điểm đánh giá.

**Ví dụ minh họa** với scrape interval **15 giây**:

| Query step / $__interval | $__interval + 15s | 4 × 15s | $__rate_interval suy ra |
|---|---:|---:|---:|
| 15s | 30s | 60s | **60s** |
| 30s | 45s | 60s | **60s** |
| 1m | 1m15s | 60s | **1m15s** |
| 2m | 2m15s | 60s | **2m15s** |
| 5m | 5m15s | 60s | **5m15s** |

Đây là các giá trị **minh họa theo công thức**, giả sử cấu hình scrape interval/Min step đúng 15 giây. Query inspector sẽ cho biết biểu thức được nội suy thực tế trên instance sử dụng.

**Hai điều không nên hiểu sai:**

1. **$__rate_interval** không phải tên khác của **$__interval**; hai biến có thể mang giá trị khác nhau.
2. **$__rate_interval** thường **thay đổi theo độ phân giải** ở khoảng thời gian lớn. Vì vậy khi zoom out hoặc thay đổi panel width, **chính cửa sổ rate cũng có thể dài hơn**, khiến xu hướng đổi hình và mượt hơn. Muốn so sánh các khoảng có định nghĩa cửa sổ cố định, nên cân nhắc dùng **[5m]** hoặc một cửa sổ được thiết kế rõ theo yêu cầu quan sát.

### 5.4. Ví dụ query nên dùng

Với counter **http_requests_total**, truy vấn Prometheus có thể viết:

~~~promql
sum(
  rate(
    http_requests_total{env="prod", service="checkout"}[$__rate_interval]
  )
)
~~~

Dùng **rate trên từng counter trước khi sum** để xử lý reset của từng series. Biểu thức được tính ở các mốc cách nhau theo query step do Grafana quyết định; trong mỗi mốc, **rate** đọc dữ liệu nằm trong cửa sổ nội suy từ **$__rate_interval**.

**Khi cửa sổ cố định là yêu cầu của SLI/SLO:** Ví dụ tổ chức định nghĩa một chỉ số dựa trên **5 phút**, hãy giữ **[5m]** trong truy vấn thay vì cho cửa sổ đổi theo zoom mà không ghi rõ. Với alert rules, cửa sổ tính toán nên dựa trên ý nghĩa tín hiệu và tần suất dữ liệu, không dựa vào chiều rộng của dashboard.

## 6. Ví dụ sâu: cùng một dữ liệu nhưng ba kiểu biểu đồ

Giả sử checkout có counter **http_requests_total{status="500"}**, scrape mỗi 15 giây. Trong một đợt lỗi giả định:

- Từ 10:00 đến trước 10:02, lỗi HTTP 5xx tăng mạnh.
- Sau 10:02, hệ thống phục hồi.
- Người trực xem toàn bộ khoảng 09:45–10:30.

### 6.1. Kiểu A — Cửa sổ 1 phút, step 15 giây

~~~promql
sum(rate(http_requests_total{service="checkout", status=~"5.."}[1m]))
~~~

Panel có thể cho thấy đợt tăng rõ rệt gần 10:00. Tuy nhiên cửa sổ 1 phút chỉ có số mẫu giới hạn với scrape 15 giây; một vài lần scrape trễ/mất có thể khiến tốc độ nhiễu hoặc thiếu kết quả.

### 6.2. Kiểu B — Cửa sổ 5 phút, step 15 giây

~~~promql
sum(rate(http_requests_total{service="checkout", status=~"5.."}[5m]))
~~~

Cùng số mốc hiển thị như kiểu A nhưng mỗi mốc gom thông tin 5 phút. Tín hiệu phản ánh xu hướng ổn định hơn, đỉnh có thể thấp hơn và tác động còn kéo dài **sau 10:02** vì cửa sổ vẫn chứa các mẫu lúc có lỗi.

### 6.3. Kiểu C — Cửa sổ 5 phút, step 5 phút

Vẫn query **[5m]**, nhưng step được đặt 5 phút. Hệ thống chỉ trả kết quả tại một số thời điểm thưa như 09:55, 10:00, 10:05, 10:10…

Một đợt lỗi 2 phút có thể vẫn ảnh hưởng đáng kể đến cửa sổ kết thúc lúc 10:05. Tuy nhiên độ phân giải không đủ để định vị chi tiết các mốc 10:00–10:02. Không thể suy rằng “lỗi xảy ra đúng 10:05” chỉ vì điểm cao nhất được vẽ ở 10:05.

### 6.4. Bảng phân biệt kết quả

| Cấu hình | Điểm kết quả | Mỗi điểm tính từ | Đọc đúng thế nào? |
|---|---|---|---|
| A: step 15s, rate [1m] | Dày | Mẫu của 1 phút gần nhất | Phản ánh nhanh hơn, dễ nhiễu nếu dữ liệu thưa |
| B: step 15s, rate [5m] | Dày | Mẫu của 5 phút gần nhất | Mượt hơn, đỉnh được phân tán theo thời gian |
| C: step 5m, rate [5m] | Thưa | Mẫu của 5 phút gần nhất tại từng mốc | Theo dõi mức khái quát, khó xác định thời điểm chính xác |

**Sai lầm phổ biến:** Chuyển từ B sang C, thấy đường có ít điểm rồi kết luận **Prometheus đang scrape thưa hơn**. Thay đổi đã xảy ra ở **step của query**; nhịp scrape không tự thay đổi theo số đường/điểm trên Grafana.

## 7. Không phải trường hợp nào cũng nên dùng rate

### 7.1. Counter: rate và increase trả hai đại lượng khác nhau

Counter đếm tổng số sự kiện từ lúc tiến trình khởi động. Để biết **tốc độ request trung bình mỗi giây** trong cửa sổ:

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

Để biết **mức tăng ước lượng của counter trong cửa sổ 5 phút**:

~~~promql
sum(increase(http_requests_total{service="checkout"}[5m]))
~~~

Về đơn vị, **rate** là request/giây, **increase** là request trong cửa sổ (ước lượng có thể không nguyên vì cách Prometheus ngoại suy). Nếu cửa sổ thay đổi từ 5 phút sang 15 phút, số **increase** tăng theo thời lượng quan sát ngay cả khi request/giây không đổi. Vì vậy:

- Muốn so sánh mức độ tải qua nhiều khung thời gian, **rate** thường phù hợp hơn.
- Muốn ước lượng số sự kiện trong một cửa sổ có định nghĩa cố định, dùng **increase** trên cửa sổ đó.
- **Không cộng các giá trị increase của nhiều cửa sổ trượt chồng lấp** rồi gọi là tổng số sự kiện toàn giai đoạn: cùng sự kiện có thể được tính vào nhiều cửa sổ.

### 7.2. Gauge: giữ giá trị tức thời hay tổng hợp theo cửa sổ?

Gauge có thể tăng, giảm, chẳng hạn **CPU usage ratio**, **memory used bytes**, **queue depth** hoặc **up**.

Giả sử metric **queue_depth{service="checkout"}** phản ánh độ dài hàng đợi:

**Giá trị tại mỗi mốc đánh giá (instant vector selector):**

~~~promql
queue_depth{service="checkout"}
~~~

**Trung bình các mẫu trong 5 phút gần nhất:**

~~~promql
avg_over_time(queue_depth{service="checkout"}[5m])
~~~

**Giá trị lớn nhất quan sát được trong 5 phút gần nhất:**

~~~promql
max_over_time(queue_depth{service="checkout"}[5m])
~~~

Nếu queue tăng cao trong 30 giây, một query đánh giá thưa lấy giá trị **tức thời** có thể không rơi đúng lúc đỉnh. **max_over_time** có cơ hội giữ được đỉnh **nếu Prometheus đã scrape được đỉnh và cửa sổ có chứa mẫu đó**. Không có hàm query nào có thể khôi phục một spike hoàn toàn nằm giữa các lần scrape mà metric chưa từng ghi nhận.

### 7.3. up: phát hiện scrape lỗi ngắn cần hiểu mẫu thô

Metric **up** do Prometheus tạo khi scrape target: thường **1** nếu scrape thành công và **0** khi scrape thất bại. Hai phép đọc:

~~~promql
up{job="checkout"}
~~~

~~~promql
min_over_time(up{job="checkout"}[5m])
~~~

Nếu có một mẫu **up=0** trong cửa sổ, **min_over_time** tại những mốc đánh giá có chứa mẫu đó sẽ trả **0**, kể cả khi các mẫu mới hơn đều là 1. Như vậy, phép tối thiểu trong cửa sổ có thể giúp phát hiện một lần scrape lỗi mà cách xem giá trị tức thời tại các mốc thưa bỏ lỡ.

Nhưng cần hiểu giới hạn:

- Nếu target không còn nằm trong cấu hình/service discovery, series **up** có thể biến mất thay vì tiếp tục ghi 0.
- Nếu scrape interval lớn hơn độ dài đợt lỗi và không lần scrape nào rơi vào đợt lỗi, Prometheus không có mẫu lỗi để khôi phục.
- Nếu query step quá lớn, cửa sổ **[5m]** vẫn có thể không bao trùm một mẫu lỗi tại bất kỳ mốc đánh giá nào, tùy vị trí thời gian.
- **No data** khác **up=0**: vắng dữ liệu không chứng minh target vẫn khỏe.

## 8. Lấy mẫu hiển thị khác việc tính bucket trong Loki và SQL

Khái niệm **step** và **cửa sổ** không chỉ xuất hiện ở Prometheus.

### 8.1. LogQL: số dòng log trong cửa sổ hay tốc độ log?

Giả sử Loki có stream nhãn **service="checkout"** và thông điệp chứa chuỗi **timeout**.

**Tốc độ trung bình dòng log timeout/giây trong 5 phút:**

~~~logql
sum(rate({service="checkout"} |= "timeout" [5m]))
~~~

**Số dòng log timeout trong mỗi cửa sổ 5 phút:**

~~~logql
sum(count_over_time({service="checkout"} |= "timeout" [5m]))
~~~

Giả sử panel yêu cầu query mỗi 30 giây:

- **rate(...[5m])** trả các giá trị tốc độ của cửa sổ 5 phút trượt mỗi 30 giây.
- **count_over_time(...[5m])** trả số dòng của cửa sổ 5 phút trượt mỗi 30 giây.
- Nếu đếm tổng các điểm **count_over_time** trên panel, có thể **đếm lặp** vì các cửa sổ chồng lấp.
- Nếu đổi step thành 5 phút, số điểm truy vấn giảm, nhưng ý nghĩa **[5m]** vẫn là cửa sổ 5 phút.

Tốc độ log chỉ thể hiện **số dòng phù hợp với bộ lọc**, không phải mặc nhiên số request lỗi. Một request có thể tạo nhiều log hoặc không tạo log.

**Chú ý:** Loki có giới hạn query, ingestion lag, retention và cách đóng dấu thời gian. Khi so sánh với Prometheus, cần xác định hai nguồn có cùng time range và không nhầm độ trễ ingest với thời điểm sự cố.

### 8.2. SQL: bucket thời gian là một phép nhóm khác

Với một bảng sự kiện minh họa **http_events(ts, service, status)** trong PostgreSQL, có thể dùng nhóm theo từng phút và macro Grafana thời gian phù hợp:

~~~sql
SELECT
  date_trunc('minute', ts) AS time,
  COUNT(*) AS request_count
FROM http_events
WHERE $__timeFilter(ts)
  AND service = 'checkout'
GROUP BY 1
ORDER BY 1;
~~~

Đây là **số event trong các bucket 1 phút không chồng lấp nhau** (theo ngữ nghĩa truy vấn), khác **cửa sổ trượt 5 phút** của **count_over_time(...[5m])** trong Loki.

Nếu dùng **$__interval** trong một macro group by của data source SQL hỗ trợ, bucket có thể tăng từ 1 phút lên 5 phút khi zoom out. Khi đó **định nghĩa số event mỗi bucket thay đổi**, không đơn giản là bỏ bớt điểm đã có sẵn. Tên macro/cú pháp grouping cụ thể phụ thuộc loại SQL data source.

### 8.3. Tempo: sampling trace là một vấn đề riêng

Traces trong Tempo thường gồm nhiều **span** và timestamp riêng. **Sampling traces** quyết định phần request nào được lưu, còn **query step** và **rate window** đang bàn chủ yếu áp dụng cho truy vấn kết quả theo thời gian. Khi dùng TraceQL metrics ở môi trường hỗ trợ, cần xem riêng độ phân giải, cửa sổ và ý nghĩa tổng hợp; **không áp dụng máy móc công thức Prometheus cho mọi truy vấn Tempo**.

Khi từ panel metric mở một trace qua exemplar, data link hoặc log chứa **trace_id**, việc thiếu trace có thể do sampling/retention/ingestion; không thể kết luận nguyên nhân là Grafana vẽ quá thưa.

## 9. Mối quan hệ giữa độ phân giải, spike và No data

### 9.1. Vì sao biểu đồ “mượt hơn” khi zoom out?

Khi mở toàn bộ 24 giờ, Grafana thường chọn độ phân giải thưa hơn so với lúc zoom vào 15 phút. Nếu query có **$__rate_interval**, cửa sổ cũng có thể dài hơn. Vì vậy có **hai lý do độc lập** làm đường mượt đi:

1. **Ít mốc đánh giá hơn** vì query step lớn hơn.
2. **Mỗi mốc trung bình trên thời gian dài hơn** vì rate window tăng.

Hai hiệu ứng cần phân biệt để đọc chính xác. Cách thử: đặt **rate(...[5m]) cố định** và thay Max data points; sau đó giữ Max data points nhưng so sánh **[1m]** và **[15m]**.

### 9.2. Khi độ phân giải quá cao so với scrape

Nếu Prometheus scrape mỗi 30 giây nhưng Grafana hỏi kết quả mỗi 1 giây, hầu hết mốc đánh giá không có **mẫu thô mới**. Với truy vấn gauge thông thường, Prometheus có thể dùng mẫu gần nhất trong thời hạn lookback cho phép, nên nhiều điểm gần nhau có thể mang cùng giá trị. Với **rate(...[10s])**, có thể thiếu đủ mẫu và nhận kết quả trống.

Tăng số điểm truy vấn **không tạo thêm thông tin thu thập**; ngược lại có thể tăng chi phí truy vấn và độ nặng của panel.

### 9.3. Khi độ phân giải quá thưa so với sự cố

Nếu outage chỉ kéo dài 45 giây nhưng step là 10 phút, một query instant selector như **up** hoặc một gauge thay đổi nhanh có thể không ghi nhận đúng mốc. Có thể cần:

- Thu hẹp time range và giảm query step để xem chi tiết hơn.
- Dùng **min_over_time**, **max_over_time** hoặc hàm phù hợp với câu hỏi nhằm tìm cực trị trong cửa sổ, với điều kiện nguồn có mẫu phản ánh sự kiện.
- Xem logs hoặc traces đúng thời điểm để bổ sung bằng chứng.
- Kiểm tra alert rule nếu sự cố ngắn cần phát hiện chủ động; dashboard không thay cho hệ thống cảnh báo.

### 9.4. Vì sao có No data?

**No data** có thể do không có series, query sai bộ lọc, target mất scrape, nguồn trễ ingest, data retention hết hạn hoặc cửa sổ quá ngắn để hàm trả kết quả. Phân biệt:

| Hiện tượng | Có thể có nghĩa là | Việc nên kiểm tra |
|---|---|---|
| **0** | Query trả giá trị số 0 | Metric thực tế, time range, đúng định nghĩa |
| **No data** | Không có series/điểm hợp lệ | Bộ lọc, nguồn, time range, retention, window |
| **Gap/null** | Mốc không có giá trị trong series | Nhịp scrape, lỗi, missing values, step |
| **Đường phẳng** | Giá trị ổn định hoặc lookback/cửa sổ làm mượt | Raw samples, window, resolution |
| **Đỉnh bị thấp đi** | Cửa sổ dài hoặc cách gom/thưa điểm | Zoom, fixed window, max_over_time |

Không nên tự điền tất cả **No data** thành 0 bằng transformation nếu đang dùng biểu đồ để điều tra outage; hành động đó có thể làm mất tín hiệu gián đoạn thu thập dữ liệu.

## 10. Chọn step và cửa sổ theo mục tiêu quan sát

Không có một thiết lập tối ưu cho mọi dashboard. Hãy xuất phát từ **câu hỏi**:

| Mục tiêu | Cách chọn bước hiển thị | Cách chọn cửa sổ tính toán | Điều cần cảnh giác |
|---|---|---|---|
| Theo dõi sức khỏe service trong 1 giờ | Đủ chi tiết để thấy biến động vài phút | Rate window đủ mẫu cho scrape interval | Cửa sổ quá dài làm tín hiệu phản ứng chậm |
| Xem SLI/SLO theo định nghĩa 5 phút | Chọn step phù hợp màn hình và chi phí | **[5m] cố định** theo định nghĩa chỉ số | Zoom làm đổi ý nghĩa nếu dùng macro thay cho 5m |
| Tìm spike ngắn của gauge | Step tương đối nhỏ khi zoom chi tiết | **max_over_time** với cửa sổ hợp lý | Spike không được scrape thì không phục hồi được |
| Tìm scrape thất bại thoáng qua | Step đủ chi tiết hoặc bao phủ bằng cửa sổ | **min_over_time(up[...])** | up biến mất khi target không còn tồn tại |
| Xem xu hướng 7 ngày | Step lớn hơn để tránh quá nhiều điểm | Window tùy metric, có thể giữ cố định hoặc tăng có chủ đích | Peak/incident ngắn bị pha loãng |
| Phân tích log timeout trong incident | Step đủ chi tiết cho đoạn sự cố | rate/count_over_time window phù hợp | Ingestion lag, log rate khác request rate |
| So sánh metrics và logs trong cùng panel | Time range và resolution được kiểm chứng | Cửa sổ có ý nghĩa cho từng nguồn | Cùng thời điểm không chứng minh cùng nguyên nhân |

**Phân biệt “độ rộng bucket” với “khoảng lấy điểm”:** Khi query được viết để tạo buckets bằng **$__interval**, việc đổi interval **có thể làm thay đổi phép tổng hợp tại nguồn**. Khi query dùng cửa sổ cố định **[5m]**, đổi step thường chỉ thay các mốc mà biểu thức được đánh giá. Đọc query thật trước khi khẳng định điều nào đang xảy ra.

## 11. Thực hành Grafana: điều khiển hai tham số độc lập

Bài lab giả định Grafana đã kết nối Prometheus có dữ liệu. Nếu không có **http_requests_total**, dùng **up** để quan sát step và **min_over_time**; không cần sửa instrumentation hay cấu hình Prometheus của môi trường chung.

### 11.1. Chuẩn bị

1. Mở Grafana, chọn một dashboard thực hành có quyền chỉnh sửa hoặc tạo dashboard mới.
2. Thêm panel **Time series**, chọn data source **Prometheus**.
3. Đặt time range **Last 1 hour**; lưu ý múi giờ trong dashboard.
4. Tìm phần **Query options** trong panel editor: **Max data points**, **Min interval** hoặc **Min step** nếu có.
5. Đặt tên panel rõ, chẳng hạn **Lab - Query step và rate window**.

Nếu đang ở **Explore**, cũng có thể dùng để thử biểu thức và time range; khả năng đổi Max data points thường dễ kiểm chứng hơn trong **panel editor**.

### 11.2. Thí nghiệm A — Giữ nguyên window, thay độ phân giải

Dùng metric có dữ liệu:

~~~promql
sum(up)
~~~

Biểu thức này không có range selector: nó trả kết quả theo trạng thái các series tại mốc đánh giá.

1. Giữ time range **Last 1 hour**.
2. Đặt Max data points ở mức thấp, ví dụ **60** nếu editor cho phép; chạy query.
3. Mở **Query inspector**, ghi nhận **step**/interval thực tế nếu được hiển thị và số điểm ở **Inspect → Data**.
4. Tăng Max data points, ví dụ **600**; chạy query lại.
5. Ghi lại số điểm, vị trí mốc thời gian và hình đường.
6. Kiểm tra: bạn đã thay đổi cấu hình **scrape interval** chưa? **Chưa**; thay đổi nằm ở yêu cầu độ phân giải truy vấn/hiển thị.

**Dự đoán:** Nếu không bị giới hạn bởi Min step/Min interval hoặc các giới hạn nguồn, step thường giảm khi tăng số điểm mong muốn. Với một nguồn có rất ít mẫu, số điểm query tăng không tương đương nhiều mẫu scrape mới.

### 11.3. Thí nghiệm B — Giữ step, thay cửa sổ tính toán

Nếu Prometheus có một counter request, chạy lần lượt:

~~~promql
sum(rate(http_requests_total{service="checkout"}[1m]))
~~~

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

~~~promql
sum(rate(http_requests_total{service="checkout"}[15m]))
~~~

Giữ nguyên **time range, Max data points và Min step/interval**, rồi:

1. So sánh độ mượt của ba đường.
2. Quan sát khoảng **No data** hoặc biến động khi counter có ít mẫu.
3. Kiểm tra xem tín hiệu phản ứng sau một spike kéo dài bao lâu.
4. Ghi nhận **mỗi giá trị là request/giây**, không phải số request của toàn window.
5. Chỉ ra rằng **query step không nhất thiết đổi**, nhưng phép tính ở mỗi mốc đổi vì window khác.

Nếu môi trường chỉ có **up**, dùng:

~~~promql
min_over_time(up[1m])
~~~

~~~promql
min_over_time(up[5m])
~~~

Đây là phép **tối thiểu trên gauge up**, không phải rate counter. Chỉ có ý nghĩa so sánh đợt lỗi nếu thực sự xuất hiện mẫu up=0; khi tất cả target ổn định, cả hai đường đều có thể bằng 1.

### 11.4. Thí nghiệm C — So sánh fixed window và $__rate_interval

Trên **cùng counter và bộ lọc**, tạo hai query A/B:

**A — Cửa sổ cố định:**

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

**B — Cửa sổ tự chọn của Grafana cho rate:**

~~~promql
sum(rate(http_requests_total{service="checkout"}[$__rate_interval]))
~~~

1. Xem cả hai trong **Last 1 hour**.
2. Mở **Query inspector** để xác minh window của query B sau nội suy.
3. Mở rộng time range thành **Last 24 hours**, quan sát query step và window của B có thay đổi không.
4. So sánh A/B: nếu B dùng window dài hơn, xu hướng có thể khác ngay cả khi cùng time range.
5. Thu hẹp về **Last 15 minutes**, kiểm tra lại.

Nếu Query inspector không hiển thị biểu thức nội suy đầy đủ, xem request/query payload được cung cấp trong phiên bản hiện tại hoặc đối chiếu cấu hình data source. Không suy ra window chỉ từ đường vẽ.

### 11.5. Thí nghiệm D — Khi có Loki

Nếu phòng lab có Loki và log stream phù hợp, dùng LogQL metric query:

~~~logql
sum(rate({service="checkout"} |= "error" [5m]))
~~~

Thử đổi **step** trong khi giữ **[5m]**; sau đó giữ step và thay **[1m]**, **[15m]**. Giải thích kết quả bằng **số mốc đánh giá** và **cửa sổ đếm dòng log**, không nhầm với nhịp Prometheus scrape.

### 11.6. Mẫu phiếu ghi kết quả

| Thử nghiệm | Time range | Query step thực tế | Window trong biểu thức | Điểm/series quan sát | Nhận xét |
|---|---|---|---|---|---|
| A1: Max data points thấp | 1h | Ghi từ Inspector | Không có range selector | Ghi từ Data | Step có tăng không? |
| A2: Max data points cao | 1h | Ghi từ Inspector | Không có range selector | Ghi từ Data | Có thêm thông tin thật không? |
| B1: rate [1m] | 1h | Giữ gần như B2 | 1m | Theo dữ liệu lab | Dễ nhiễu hay No data? |
| B2: rate [5m] | 1h | Giữ gần như B1 | 5m | Theo dữ liệu lab | Mượt hơn hay trễ hơn? |
| C1: fixed [5m] | 24h | Ghi từ Inspector | 5m | Theo dữ liệu lab | Cửa sổ vẫn cố định |
| C2: $__rate_interval | 24h | Ghi từ Inspector | Ghi window nội suy | Theo dữ liệu lab | Cửa sổ có tăng không? |

Trong từng thí nghiệm, **thay một yếu tố mỗi lần**. Khi dữ liệu đang biến động theo thời gian thực, chọn khung thời gian tuyệt đối để giảm khác biệt do thời gian trôi trong lúc so sánh.

## 12. Khi đọc hoặc thiết kế dashboard sản xuất

### 12.1. Ghi rõ đại lượng, không chỉ tên panel

Tên “Requests” có thể mang nghĩa rất khác nhau:

| Tên rõ ràng hơn | Truy vấn | Đơn vị cần hiển thị |
|---|---|---|
| Request rate 5m | **rate(counter[5m])** | requests/s |
| Tổng số request trong cửa sổ 5m | **increase(counter[5m])** | requests trong 5 phút |
| Max queue depth quan sát 5m | **max_over_time(gauge[5m])** | số item |
| Average queue depth 5m | **avg_over_time(gauge[5m])** | số item |
| Số log ERROR trong 5m | **count_over_time(logs[5m])** | log lines / 5m |
| Tốc độ log ERROR 5m | **rate(logs[5m])** | log lines/s |

Tên panel, mô tả tooltip và runbook nên cho biết **cửa sổ đo** khi ảnh hưởng đáng kể tới quyết định vận hành.

### 12.2. Alerting có lịch đánh giá riêng

Một alert rule có thể được đánh giá theo lịch riêng của hệ thống alerting. Ví dụ rule chạy mỗi 1 phút nhưng dùng **rate(...[5m])**. Chu kỳ đánh giá alert **1 phút** và cửa sổ rate **5 phút** vẫn khác nhau; chúng không bị chi phối bởi độ rộng một panel dashboard.

Các ngưỡng cảnh báo, thời gian duy trì điều kiện (pending/for), lịch đánh giá và cách xử lý No data cần được định nghĩa tại rule. Không thể kết luận “dashboard không thấy spike nên alert sai” nếu hai bên có step, cửa sổ, phép tính hoặc thời điểm đánh giá khác nhau.

### 12.3. Khi dựng liên kết metrics–logs–traces

Nếu metric cho thấy lỗi tăng tại **10:05**, nhưng truy vấn dùng rate **[5m]**, giá trị cao tại 10:05 có thể phản ánh các request lỗi xảy ra trong **nhiều phút trước đó**. Khi liên kết tới Loki/Tempo để điều tra:

1. Giữ time range đủ rộng bao trùm **cửa sổ của điểm bất thường**, không chỉ vài giây tại timestamp điểm vẽ.
2. Kiểm tra độ trễ ingestion, clock skew và nhãn service/region của mỗi nguồn.
3. Dùng **trace_id** hoặc request ID nếu có để liên kết sự kiện cụ thể.
4. Phân biệt **tương quan thời gian** với bằng chứng nguyên nhân.
5. Khi quay lại dashboard, đánh giá phục hồi bằng cùng định nghĩa cửa sổ đo, tránh thay đổi phép tính trong lúc so sánh.

## 13. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nhầm lẫn hoặc nguyên nhân có thể | Cách xử lý |
|---|---|---|
| “Max data points tăng mà không thấy thông tin mới” | Nhịp scrape vẫn như cũ, hoặc Min step/backend giới hạn | Kiểm tra scrape interval, step thực, số mẫu gốc |
| “Zoom out thì spike biến mất” | Step thưa hơn hoặc rate window tăng | Xem Query inspector; zoom vào, thử fixed window / max_over_time phù hợp |
| “rate trả No data” | Window quá ngắn so với scrape, mất mẫu hoặc filter không khớp | Kiểm tra range selector, scrape interval, raw counter, dùng $__rate_interval khi phù hợp |
| “Biểu đồ lệch vài phút so với log” | Điểm rate gắn mốc kết thúc cửa sổ, ingestion lag hoặc clock skew | Xem window, timestamp và thời gian ingest |
| “Dữ liệu trông phẳng khi đổi Max data points” | Window dài đang làm mượt; số điểm nhiều không sửa được phép tổng hợp | Giữ step và thử các window khác |
| “Mỗi điểm rate [5m] bị hiểu là số request 5 phút” | Nhầm rate với increase | Gắn đơn vị /s; dùng increase khi cần mức tăng trong cửa sổ |
| “Cộng count_over_time theo các điểm ra tổng lỗi” | Các cửa sổ trượt chồng lấp | Tính tổng theo đúng khoảng tại backend, tránh cộng cửa sổ trùng |
| “Một lần scrape lỗi không xuất hiện trên overview” | Step thưa với instant selector hoặc không có mẫu tại mốc | Thử min_over_time, kiểm tra raw up, logs và alert |
| “Min interval và $__rate_interval cho kết quả không như nghĩ” | Nhầm Min interval của panel với scrape/Min step của Prometheus | Đọc cấu hình data source, query editor và query đã nội suy |
| “Đổi refresh 10s nhưng đồ thị không chi tiết hơn” | Refresh chỉ chạy lại truy vấn, không tự đổi step hoặc scrape | Kiểm tra query step, Max data points và nguồn |
| “Hai đường 5xx và log ERROR không khớp số lượng” | Khác định nghĩa sự kiện, window, ingestion và sampling | Chuẩn hóa câu hỏi, đơn vị và thời điểm; xem log/trace mẫu |
| “Đường 24h dùng cùng query nhưng khác 1h” | Macro window thay đổi khi zoom, hoặc step làm mất biến động | Dùng window cố định khi cần so sánh cùng định nghĩa |
| “Giá trị 0 và No data hiển thị như nhau” | Mapping/transformation hoặc cách vẽ thiếu dữ liệu | Hiển thị và xử lý missing data có chủ đích |
| “Tăng window để hết No data nhưng mất đỉnh” | Đánh đổi độ ổn định và độ nhạy chưa được cân nhắc | Chọn window dựa trên scrape và mục tiêu; kết hợp panel chi tiết |

## 14. Câu hỏi tự kiểm tra

**Câu 1.** Prometheus scrape mỗi 15 giây. Panel hiển thị 2 giờ, query step 1 phút và dùng **rate(counter[5m])**. Mỗi điểm có nghĩa là rate của đúng 1 phút vừa qua không?

**Câu 2.** Người trực đổi **Max data points** từ 100 lên 1.000. Nhịp scrape của Prometheus có tự đổi từ 15 giây thành 1,5 giây không?

**Câu 3.** Một query có **rate(counter[$__interval])**, nhưng **$__interval** tại thời điểm đó được tính là 5 giây, trong khi Prometheus scrape 30 giây. Vì sao kết quả có thể trống? Nên dùng biến nào khi phù hợp?

**Câu 4.** Vì sao **rate(counter[15m])** có thể còn cao vài phút sau khi sự cố 1 phút đã kết thúc?

**Câu 5.** Với Loki, query **count_over_time(logs[5m])** được đánh giá mỗi 30 giây. Có thể cộng tất cả điểm để ra tổng số dòng log trong khoảng 1 giờ không?

**Câu 6.** Một target có một lần **up=0** rồi phục hồi, nhưng panel xem **up** từng 5 phút không thấy đoạn lỗi. Có thể dùng biểu thức nào để kiểm tra, và giới hạn của biểu thức đó là gì?

**Câu 7.** Một dashboard dùng **rate(counter[$__rate_interval])** cho hai time ranges 15 phút và 7 ngày. Hai biểu đồ có chắc đang đo tốc độ trên cửa sổ có độ dài giống nhau không?

### Gợi ý lời giải

1. **Không.** Kết quả được đánh giá mỗi phút, nhưng mỗi điểm lấy các mẫu **5 phút** trước mốc đánh giá; cửa sổ liền nhau chồng lấp.
2. **Không.** Max data points ảnh hưởng độ phân giải kết quả mà Grafana yêu cầu, không tự chỉnh scrape config.
3. Window 5 giây không đủ mẫu khi scrape 30 giây. Với Prometheus rate, thường dùng **$__rate_interval** và kiểm tra cấu hình scrape/Min step; vẫn cần dữ liệu hợp lệ.
4. Cửa sổ trượt 15 phút còn chứa các mẫu lúc xảy ra sự cố, nên giá trị rate giảm dần sau khi traffic đã bình thường.
5. **Không.** Các cửa sổ 5 phút chồng lấp nhau 4 phút 30 giây; cộng tất cả điểm sẽ đếm lặp log events.
6. Có thể thử **min_over_time(up[5m])** với step phù hợp, nếu dữ liệu có mẫu up=0. Nếu scrape bỏ lỡ outage, series biến mất hoặc step quá thưa, vẫn không chắc phát hiện.
7. **Không chắc.** $__rate_interval có thể tăng theo $__interval khi time range/độ phân giải tăng; cần xem query đã nội suy nếu muốn đối chiếu cùng định nghĩa.

## 15. Checklist thiết kế time series panel

- [ ] Tôi đã biết **scrape interval** hoặc tần suất dữ liệu thực tế ở nguồn.
- [ ] Tôi đã chọn **time range** đúng tình huống vận hành.
- [ ] Tôi phân biệt **query step** với **cửa sổ [5m]**.
- [ ] Tôi hiểu **refresh** là lịch chạy lại truy vấn, không phải scrape hay step.
- [ ] Tôi đã xem **Max data points**, **Min interval / Min step** và kết quả thực tế trong Inspector.
- [ ] Tôi dùng **$__rate_interval** cho Prometheus rate khi muốn cửa sổ tự thích ứng, hoặc cửa sổ cố định khi tín hiệu được định nghĩa như vậy.
- [ ] Tôi biết đổi **$__interval** có thể khiến bucket/query window đổi nếu dùng biến đó trong biểu thức.
- [ ] Tôi phân biệt **rate (/s)** với **increase (trong cửa sổ)** và **count_over_time**.
- [ ] Tôi không lấy trung bình/cộng các giá trị cửa sổ trượt mà chưa xác định ngữ nghĩa.
- [ ] Tôi kiểm tra **No data, 0, null** và việc thiếu mẫu scrape.
- [ ] Tôi hiểu vì sao spike ngắn có thể bị bỏ qua khi query step thưa hoặc chưa từng được scrape.
- [ ] Tôi ghi rõ đơn vị, window và phạm vi dữ liệu trên panel/runbook.
- [ ] Tôi giữ đủ time range khi từ điểm metric mở logs/traces liên quan.
- [ ] Tôi đã **Apply, Save và mở lại dashboard** sau khi chỉnh cấu hình, nếu bài thực hành yêu cầu lưu.

## 16. Ghi nhớ

**Lấy mẫu hiển thị/độ phân giải truy vấn** quyết định **những thời điểm nào có điểm kết quả**; **cửa sổ tính toán** quyết định **mỗi điểm sử dụng bao nhiêu dữ liệu quá khứ**. **Scrape interval** quyết định dữ liệu nguồn có thể chi tiết đến đâu, trong khi **refresh** quyết định khi nào dashboard chạy lại truy vấn.

Trong Grafana, **$__interval** thường liên quan đến độ phân giải của panel; **$__rate_interval** là cửa sổ được thiết kế cho rate của Prometheus và có thể thay đổi theo độ phân giải. Với PromQL, LogQL và các nguồn dữ liệu khác, hãy đọc **biểu thức thực tế**, **đơn vị**, **step**, **window**, **số mẫu gốc** và **dữ liệu nhận được** trước khi giải thích một spike, một khoảng trống hoặc một xu hướng phục hồi.

Hiểu hai trục lựa chọn **“vẽ ở mốc nào?”** và **“mỗi điểm tính trên khoảng nào?”** giúp tạo dashboard đáng tin cậy, so sánh metrics–logs–traces đúng ngữ cảnh và tránh đưa ra quyết định sai trong quá trình xử lý sự cố.
