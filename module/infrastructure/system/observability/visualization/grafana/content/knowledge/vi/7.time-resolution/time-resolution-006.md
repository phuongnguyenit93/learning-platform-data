# Vai trò của Min interval, Min step và các giới hạn theo nguồn

> **Chương:** Thời gian và độ phân giải  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Bối cảnh:** Grafana truy vấn metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Bài tập trung vào cách **Min interval**, **Min step** và giới hạn từng datasource ảnh hưởng đến số điểm dữ liệu, cửa sổ tính, chi phí truy vấn và khả năng nhận biết sự cố trong Explore và các panel.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **scrape interval**, **query step**, **khoảng nhóm dữ liệu**, **cửa sổ của hàm** và **refresh interval**.
2. Giải thích **Min interval** của Grafana dùng để đặt mức sàn cho khoảng thời gian do panel tự tính và các biến như **$__interval**; nó không đổi chu kỳ thu thập gốc.
3. Giải thích **Min step** của Prometheus datasource/query đặt mức sàn cho bước đánh giá range query và liên quan đến cách tính **$__rate_interval**.
4. Nhận biết khác biệt giữa **Max data points**, **Min interval**, **Min step** và giới hạn từ phía backend.
5. Chọn độ phân giải phù hợp giữa dashboard tổng quan 30 ngày và điều tra spike 30 giây.
6. Đọc **Query Inspector** để kiểm chứng step, thời gian truy vấn, số series/điểm, lỗi và ảnh hưởng của giới hạn backend.
7. Áp dụng nguyên tắc tương ứng với LogQL của Loki, TraceQL của Tempo và các datasource khác mà không giả định mọi nguồn có cùng cấu hình.
8. Đề xuất phương án xử lý khi panel chậm, thiếu điểm, nhiễu, không có dữ liệu hoặc bỏ lỡ bất thường.

**Câu hỏi trọng tâm:** “Biểu đồ đang đại diện cho dữ liệu ở độ chi tiết nào, giới hạn đó được đặt ở Grafana hay ở nguồn dữ liệu, và liệu độ chi tiết ấy có đủ cho quyết định vận hành?”

## 2. Năm đồng hồ thường bị gọi chung là “interval”

Trong hệ thống quan sát, có nhiều chu kỳ khác nhau. Nếu coi chúng là một, bạn có thể chỉnh sai vị trí mà biểu đồ vẫn không cải thiện.

| Thuật ngữ | Nơi quyết định | Ý nghĩa | Ví dụ |
|---|---|---|---|
| **Scrape interval** | Prometheus/job cấu hình thu thập | Tần suất Prometheus lấy mẫu từ target | 15 giây |
| **Query step** | Grafana gửi cho API range của backend | Khoảng cách giữa hai lần đánh giá expression trong kết quả | 30 giây |
| **Min interval** | Query options của Grafana panel, tùy datasource | Mức tối thiểu cho khoảng tự động tính/grouping, thường ảnh hưởng **$__interval** | 1 phút |
| **Range window** | Query expression | Số mẫu lịch sử được dùng cho mỗi lần tính, ví dụ **rate(counter[5m])** | 5 phút |
| **Refresh interval** | Dashboard/browser | Bao lâu Grafana gửi lại query | 30 giây |

Ngoài ra còn có **Min step**, được Grafana dùng cụ thể với Prometheus để giới hạn bước query và làm tham số liên quan đến cách tính cửa sổ rate; cũng có các **giới hạn truy vấn tại backend** như timeout, số series, số sample, số log entries hay retention.

Ví dụ, giả sử ứng dụng được scrape mỗi 15 giây, một dashboard được refresh mỗi 10 giây, Grafana query mỗi 1 phút, còn PromQL dùng cửa sổ rate 5 phút. Hệ thống **không** thu thập mẫu mới mỗi 10 giây chỉ vì browser refresh nhanh hơn; nó cũng **không** dùng toàn bộ cửa sổ dashboard cho rate.

~~~text
Exporter /metrics      : ●──15s──●──15s──●──15s──●──15s──●
Prometheus TSDB         : lưu mẫu thô theo lần scrape có kết quả
Grafana range query     :     x────30s────x────30s────x
PromQL rate(...[5m])    : tại mỗi x, tính từ các mẫu ~5 phút trước đó
Browser refresh         : chạy lại query theo chu kỳ refresh đã chọn
~~~

**Nguyên tắc:** Tăng độ phân giải truy vấn không thể tạo thêm sự kiện mà hệ thống chưa đo; giảm độ phân giải có thể làm mất chi tiết của sự kiện đã được đo.

## 3. Min interval trong Grafana là gì?

**Min interval** là một cấu hình trong **Query options** của panel Grafana, thường dùng làm **giới hạn dưới** cho khoảng thời gian Grafana tính tự động, đặc biệt khi biểu thức có **$__interval** hoặc **$__interval_ms**.

Grafana thường chọn interval dựa trên:

- Độ dài **time range** đang hiển thị.
- Số điểm mong muốn, liên quan tới bề rộng panel và **Max data points**.
- Các ràng buộc độ phân giải khác, gồm **Min interval** và quy tắc datasource.
- Quy tắc làm tròn hoặc căn chỉnh khoảng thời gian của plugin.

Để hình dung, đặt **R** là độ dài time range và **N** là số điểm mục tiêu, interval thô thường có quy mô **R/N**. Grafana có thể làm tròn thành các bước quen thuộc; không nên coi phép chia đó là công thức triển khai cố định trên mọi phiên bản.

### 3.1. Ví dụ: panel bị zoom gần

Giả sử:

- Time range = **30 phút** = 1.800 giây.
- Số điểm mục tiêu = **600**.
- Giá trị ước tính ban đầu = **3 giây/điểm**.
- **Min interval = 30 giây**.

Nếu plugin dùng giá trị Min interval cho **$__interval**, kết quả cuối thường **không nhỏ hơn 30 giây**, dù phép tính sơ bộ gợi ý 3 giây. Việc làm tròn/căn điểm có thể dẫn đến khoảng thực lớn hơn một chút.

Điều này có ích khi query nhóm dữ liệu theo cửa sổ:

~~~promql
avg_over_time(
  service_queue_depth{service="checkout", env="prod"}[$__interval]
)
~~~

Biểu thức trên có ý nghĩa: tại mỗi mốc đánh giá, lấy trung bình queue depth của mẫu trong **cửa sổ động**. Khi Min interval ép cửa sổ không nhỏ hơn 30 giây, query ít nhạy với các dao động vài giây hơn.

**Lưu ý quan trọng:** Min interval tác động đến **khoảng được dùng trong biểu thức** nếu có macro tương ứng, hoặc đến interval mà datasource dùng để nhóm dữ liệu; nó **không tự động là giới hạn cứng cho mọi sample raw** và **không phải cấu hình scraper**.

### 3.2. Khi nào nên dùng Min interval?

- Nguồn chỉ có dữ liệu ở độ phân giải khoảng 1 phút, nhưng Grafana zoom gần rồi tạo khoảng nhóm quá nhỏ.
- Query SQL/InfluxDB hoặc nguồn nhóm theo thời gian đang tạo quá nhiều bucket rỗng.
- Cần giữ mức grouping ổn định hơn trên các panel có số điểm nhỏ.
- Backend có khoảng lấy mẫu/ghi nhận tự nhiên; cấu hình tối thiểu giúp tránh tạo số điểm nhiều hơn mức có ích.

**Không nên** dùng Min interval thật lớn chỉ để làm mọi panel “mượt”: một spike ngắn có thể bị trung bình hóa. Khi đang điều tra lỗi ngắn, cần kiểm tra lại độ phân giải phù hợp với thời lượng sự kiện.

### 3.3. Min interval không làm những việc nào?

Min interval **không**:

1. Buộc Prometheus scrape nhanh/chậm hơn.
2. Thay retention hoặc độ phân giải đã lưu trong backend.
3. Thay thế việc chọn **[5m]** hay **$__rate_interval** theo đúng mục đích.
4. Bảo đảm mọi panel đều có cùng query step, vì từng datasource và query có thể áp dụng quy tắc riêng.
5. Đảm bảo nguồn trả đủ dữ liệu khi time range vượt giới hạn truy vấn/retention.

Trong Grafana, tên trường và vị trí của thiết lập có thể khác theo phiên bản/plugin; luôn đối chiếu **query gửi thực tế** thay vì chỉ nhìn giá trị trong UI.

## 4. Min step của Prometheus là gì?

**Min step** là thiết lập liên quan đến Prometheus datasource/query để kiểm soát **bước tối thiểu** của các range queries. Với Prometheus, **step** là khoảng cách giữa các thời điểm mà expression được đánh giá.

Giả sử gửi request:

~~~text
start = 10:00:00
end   = 11:00:00
step  = 60s
query = up{job="prometheus"}
~~~

Prometheus đánh giá expression ở các mốc cách nhau 60 giây (nếu dữ liệu hợp lệ), **không scrape thêm** theo nhịp 60 giây. Scrape có thể đang chạy 15 giây một lần.

Nếu **Min step = 60s**, khoảng cách đánh giá thực tế mà Grafana chọn cho query tương ứng thông thường không nhỏ hơn 60 giây. Tuy nhiên, query step cuối cùng còn chịu ảnh hưởng của Max data points, time range, căn mốc thời gian và phiên bản Grafana/Prometheus plugin.

### 4.1. Đặt Min step theo chu kỳ thu thập

Khi Prometheus scrape mỗi **15 giây**, dùng một **Min step** phù hợp với chu kỳ đó thường giúp tránh hỏi dày hơn mức dữ liệu gốc có thể hỗ trợ. Nhưng nếu tăng Min step lên **5 phút** cho một panel phân tích lỗi kéo dài 30 giây, Grafana có thể bỏ qua mốc xảy ra spike.

**Min step cũng không phải nút điều khiển scrape interval.** Nếu Prometheus job thực sự scrape mỗi 60 giây, việc đặt Min step = 5 giây không tạo ra các sample giữa hai lần scrape.

### 4.2. Min step và Min interval khác nhau ở đâu?

| Câu hỏi | Min interval | Min step |
|---|---|---|
| Phạm vi phổ biến | Query options của Grafana; tùy plugin | Cụ thể hơn với Prometheus query/datasource |
| Giới hạn gì? | Khoảng interval tự tính hoặc grouping; ảnh hưởng **$__interval** | Bước đánh giá thấp nhất của Prometheus range query |
| Liên quan đến PromQL rate? | Có thể đổi expression nếu trực tiếp dùng **$__interval** | Có thể dùng làm **scrape interval** tham chiếu khi tính **$__rate_interval** |
| Đổi scrape interval thật? | Không | Không |
| Đổi dữ liệu đã lưu? | Không | Không |
| Rủi ro khi quá lớn | Gom cửa sổ quá thô, che biến động | Thưa điểm đánh giá, bỏ lỡ spike |
| Rủi ro khi quá nhỏ | Quá nhiều bucket, cửa sổ thiếu mẫu | Nhiều lần tính không thêm thông tin, query nặng |

Cách thiết lập Min step tại từng query hay khu vực query options có thể thay đổi theo phiên bản Grafana. Cần xác minh trực tiếp bằng **Query Inspector** vì không phải plugin nào cũng hiểu Min interval/Min step giống nhau.

## 5. Max data points: giới hạn số điểm mong muốn

**Max data points** là số lượng điểm dữ liệu mà Grafana hướng tới khi tính độ phân giải truy vấn. Nó thường gần với số pixel theo chiều ngang của panel, nhưng có thể được cấu hình riêng.

Ví dụ:

| Khoảng thời gian | Max data points | Interval sơ bộ R/N |
|---|---:|---:|
| 15 phút (900 giây) | 300 | 3 giây |
| 1 giờ (3.600 giây) | 600 | 6 giây |
| 6 giờ (21.600 giây) | 600 | 36 giây |
| 24 giờ (86.400 giây) | 600 | 144 giây |
| 7 ngày (604.800 giây) | 600 | 1.008 giây, khoảng 16,8 phút |

Đây là các phép chia để **hiểu xu hướng**; Grafana sẽ áp dụng làm tròn, interval tối thiểu, mốc thời gian, datasource và các quy tắc khác trước khi gửi query.

### 5.1. Max data points khác giới hạn backend

Đặt **Max data points = 600** không nhất thiết có nghĩa backend trả đúng 600 điểm tổng cộng:

- Với **100 series**, mỗi series có thể có hàng trăm điểm; tổng số sample trả về là hàng chục nghìn.
- Backend hoặc plugin có thể trả ít điểm hơn khi không có dữ liệu hợp lệ.
- Một loại query như **Instant** có ngữ nghĩa khác với range query.
- Sau khi nhận kết quả, Grafana còn có thể áp dụng transformations hoặc giới hạn hiển thị.
- Một nguồn có thể từ chối query do giới hạn server dù Max data points nhỏ.

**Ước lượng để tránh gây tải:** Với 1.000 series, mỗi series 601 điểm, response có thể chứa khoảng **601.000 điểm** trước mọi yếu tố bổ sung. Chỉ nhìn con số 600 trong UI sẽ đánh giá thiếu chi phí thực tế.

### 5.2. Không tối ưu riêng số điểm mà bỏ qua ý nghĩa thống kê

Hãy hỏi: **“Độ phân giải này đủ nhận ra tín hiệu cần quyết định không?”** Một dashboard cho SLO theo 30 ngày có thể dùng step lớn; một dashboard incident cần thấy spike 30 giây phải giữ độ phân giải và cửa sổ phép tính đủ nhỏ.

Khi muốn làm mượt, cần phân biệt:

- **Giảm số lần đánh giá**: tăng query step.
- **Làm mượt biểu thức**: tăng cửa sổ **rate()**, **avg_over_time()** hoặc cách tổng hợp.
- **Giảm chi tiết lưu trữ**: downsampling/retention từ backend.

Ba lựa chọn có tác động khác nhau và không thể thay thế nhau một cách tùy ý.

## 6. $__interval, $__rate_interval và chu kỳ scrape

Trong Prometheus datasource, hai biến quan trọng phục vụ hai mục đích khác nhau:

- **$__interval** thường đại diện khoảng thời gian Grafana tính từ range, độ rộng panel và các cấu hình interval.
- **$__rate_interval** là cửa sổ Grafana tính để dùng với **rate()** hoặc **increase()** trên counter Prometheus.

### 6.1. Vì sao không luôn dùng rate(counter[$__interval])?

Nếu panel hẹp hoặc zoom gần, **$__interval** có thể nhỏ hơn nhiều so với scrape interval. Khi **rate(counter[10s])** nhưng Prometheus chỉ có một sample mỗi 15 giây, cửa sổ có thể không có đủ **hai sample** cần cho tốc độ đáng tin. Kết quả sẽ trống hoặc nhiễu.

Ví dụ query dễ gặp vấn đề:

~~~promql
sum(
  rate(http_requests_total{
    service="checkout", env="prod"
  }[$__interval])
)
~~~

Phương án phù hợp hơn trong nhiều dashboard Prometheus:

~~~promql
sum(
  rate(http_requests_total{
    service="checkout", env="prod"
  }[$__rate_interval])
)
~~~

Trong Grafana, công thức tính **$__rate_interval** cho Prometheus thường được mô tả:

~~~text
$__rate_interval =
  max($__interval + scrape_interval, 4 × scrape_interval)
~~~

Trong công thức này, **scrape_interval tham chiếu** lấy từ **Min step** của query nếu được cấu hình; nếu không, từ thiết lập scrape interval của Prometheus datasource. Đây là giá trị **Grafana dùng để tính macro**, nên phải đảm bảo khớp với nhịp thu thập thực tế của target đang được query.

**Min interval của panel không được coi là thay thế scrape interval khi tính $__rate_interval.** Đừng tăng Min interval rồi suy rằng đã chỉnh đúng cửa sổ rate. Hãy kiểm tra biến được nội suy và request thực tế; quy tắc/chi tiết nội suy có thể thay đổi theo phiên bản datasource.

### 6.2. Ví dụ tính cửa sổ rate

Giả sử:

- Scrape thực tế: **15s**.
- Scrape interval tham chiếu của Grafana: **15s**.
- Khoảng điều khiển dùng trong công thức: **30s**.

Ta có:

~~~text
max(30s + 15s, 4 × 15s)
= max(45s, 60s)
= 60s
~~~

Cửa sổ rate ít nhất **60 giây** để có nhiều sample và giảm nguy cơ bỏ thiếu khoảng giữa các lần scrape.

Nếu một người đặt **Min step = 60s** dù target vẫn scrape mỗi 15s, Grafana có thể xem nhịp tham chiếu là 60s:

~~~text
max(30s + 60s, 4 × 60s)
= max(90s, 240s)
= 240s
~~~

Điều này có thể làm tốc độ bị **làm mượt qua bốn phút**, che sự thay đổi ngắn. Vì vậy, Min step không chỉ liên quan số điểm Time series; nó cũng có thể ảnh hưởng độ rộng cửa sổ của **rate()** khi dùng macro trên.

### 6.3. Khi nào dùng cửa sổ rate cố định?

Nếu on-call cần **cửa sổ 5 phút nhất quán** giữa các panel và với alert, có thể dùng:

~~~promql
sum(
  rate(http_requests_total{
    service="checkout", env="prod"
  }[5m])
)
~~~

Lợi ích: cùng định nghĩa tốc độ khi dashboard thay độ rộng panel hoặc khoảng thời gian.

Giới hạn: với cửa sổ cố định 5m, một spike kéo dài 10–20 giây sẽ bị trung bình hóa; với target mới chạy rất ít phút, có thể chưa có đủ sample. Cần nêu rõ **rate 5m** trong tên/description.

### 6.4. Nếu scrape interval giữa các jobs khác nhau

Một Prometheus có thể scrape **job A mỗi 15s**, **job B mỗi 60s**. Nhưng datasource Grafana thường chỉ có một giá trị scrape interval tham chiếu; một Min step của query là lựa chọn cục bộ.

Hậu quả:

- Query cho job B mà macro tính như scrape 15s có thể cho cửa sổ quá ngắn và thiếu mẫu.
- Query cho job A mà Min step đặt 60s có thể làm mượt quá nhiều và thưa điểm.
- Kết hợp A và B trong cùng phép tính đòi hỏi kiểm tra tính đồng bộ, độ trễ và cửa sổ thích hợp.

**Giải pháp:** Hiểu scrape configuration thực tế từng target; chọn Min step/cửa sổ rate phù hợp cho từng query, hoặc tạo các panel/query có độ phân giải riêng. Không dùng một con số mặc định cho mọi datasource/job mà không xác minh.

## 7. Thực hành hiểu query step qua Prometheus

Giả sử Grafana có datasource Prometheus và target tên **prometheus** được scrape.

Truy vấn:

~~~promql
up{job="prometheus"}
~~~

Với **Range query**, một biểu thức như trên được đánh giá nhiều lần theo step. Nếu target ổn định, cả đường có thể bằng 1; không có nghĩa từng pixel chứa một lần scrape.

### 7.1. Trường hợp step quá nhỏ

Prometheus scrape mỗi **15s**, nhưng query step **1s**:

- Grafana/Prometheus tính nhiều điểm sát nhau.
- Nhiều lần đánh giá có thể sử dụng cùng sample gần nhất.
- Khối lượng phản hồi và số lần đánh giá tăng.
- Độ phân giải **thực của phép đo** vẫn theo scrape.

Trừ khi cần lý do cụ thể, bước 1s ở đây thường không bổ sung thông tin quan sát hữu ích.

### 7.2. Trường hợp step quá lớn

Prometheus scrape mỗi **15s**, query step **5 phút**:

- Panel ít điểm, thích hợp xu hướng dài hạn.
- Một gauge chỉ tăng cao 30 giây giữa hai mốc có thể không xuất hiện ở kết quả.
- Nếu biểu thức chứa **rate(counter[1m])**, spike ngắn có thể lọt giữa các cửa sổ đánh giá.

Ví dụ một đợt lỗi diễn ra từ **10:02:00 đến 10:02:30**; query tại 10:00 và 10:05 với **rate(...[1m])** có thể không thấy spike vì cửa sổ tại 10:05 là **10:04–10:05**.

### 7.3. Step không phải sampling/retention

Prometheus đã ghi những sample nào phụ thuộc scrape và pipeline. Grafana **không thể tạo lại** dữ liệu raw bị thiếu chỉ bằng giảm Min step. Ngược lại, một query step lớn có thể tạm che spike dù backend còn sample đầy đủ; thu hẹp range và giảm step có kiểm soát thường giúp điều tra.

Khi làm dashboard dài hạn, xét thêm retention, recording rules và hệ thống lưu trữ từ xa có downsampling. Dữ liệu lịch sử ở độ phân giải thô có thể đã không còn tồn tại sau retention; đừng hứa dashboard có thể zoom vào từng giây của dữ liệu tháng trước.

## 8. Min interval, Min step và Rate window tác động khác nhau

Một cách ghi nhớ là xem ba lựa chọn độc lập:

~~~mermaid
flowchart TD
    A["Time range + Max data points"] --> B["Auto interval của Grafana"]
    C["Panel Min interval"] --> B
    B --> D["$__interval / nhóm thời gian"]
    B --> E["Đề xuất bước range query"]
    F["Prometheus Min step"] --> E
    F --> G["Scrape tham chiếu cho $__rate_interval"]
    H["Datasource scrape interval"] --> G
    D --> I["Macro trong PromQL nếu được dùng"]
    G --> J["$__rate_interval"]
    I --> K["Biểu thức được đánh giá"]
    J --> K
    E --> L["Các mốc tính biểu thức"]
    K --> M["Kết quả Grafana vẽ"]
    L --> M
~~~

Sơ đồ mô tả quan hệ ở mức khái niệm. Cách Grafana tính interval và áp dụng Min step có chi tiết phụ thuộc phiên bản/plugin; chỉ số cuối cùng cần đối chiếu bằng query request.

| Điều muốn thay đổi | Thiết lập cần xem trước | Điều cần kiểm chứng |
|---|---|---|
| Ít điểm hiển thị trên 30 ngày | Max data points, interval/step | Có che mất spike cần quan sát không? |
| Tránh nhóm bucket nhỏ hơn 1 phút | Min interval của panel | Macro/grouping có thực dùng interval này không? |
| Tránh Prometheus range query đánh giá dày hơn 15s | Min step của query | Request thực có step phù hợp không? |
| Tránh rate thiếu mẫu khi zoom gần | $__rate_interval hoặc cửa sổ cố định hợp lý | Scrape interval tham chiếu có đúng target? |
| Phát hiện spike 30s | Step, cửa sổ tính, time range, raw retention | Nguồn có sample đủ dày không? |
| Giảm số series quá lớn | Labels/aggregation/filter, recording rules | Có mất nhóm cần điều tra không? |
| Giảm tải backend chung | Step, time range, series, query complexity, cache | Số series/mẫu, latency và resource consumption |

## 9. Các giới hạn “theo nguồn” phải được hiểu riêng

Không phải mọi datasource đều dùng Prometheus **step** hay hiểu **Min interval** giống nhau. Có những giới hạn đến từ định dạng dữ liệu, plugin và chính server.

### 9.1. Prometheus / PromQL

Những ràng buộc thường gặp:

- **Scrape interval** và số sample tối thiểu của các hàm như rate().
- **Staleness/lookback**: một query instant có thể không có series nếu không còn mẫu hợp lệ trong khoảng nhìn lại; không nên tự diễn giải là 0.
- **Query timeout**, giới hạn số samples, mức tải CPU/RAM và dung lượng lưu trữ.
- **Retention**: dữ liệu thô ngoài thời hạn lưu có thể không truy vấn được.
- **Số series/cardinality**: nhãn như user ID hoặc request ID làm bùng nổ lượng series.
- **Recording rules/downsampling**: tăng hiệu quả query dài hạn nhưng thay độ chi tiết và ý nghĩa dữ liệu.

**Min step** không tăng giới hạn samples của Prometheus. Query ít điểm hơn có thể giảm tải, nhưng biểu thức nặng hoặc nhiều series vẫn vượt giới hạn server.

### 9.2. Loki / LogQL

Loki có hai kiểu truy vấn thường gặp:

1. **Truy vấn log streams:** trả các log entries với timestamp.
2. **Metric query từ logs:** dùng rate(), count_over_time() hoặc phép tổng hợp để tạo chuỗi số.

Ví dụ metric query:

~~~logql
sum(
  rate(
    {service_name="checkout", env="prod"}
    | json
    | level="error"
    [5m]
  )
)
~~~

Khi vẽ Time series từ truy vấn này, khoảng thời gian đánh giá và độ phân giải có thể quan trọng như metric query. Nhưng nếu muốn xem **mọi bản ghi log của 10 phút xảy ra sự cố**, các yếu tố ưu tiên lại là:

- Time range chính xác bao phủ sự cố.
- **Giới hạn số dòng (line limit)**, thứ tự hiển thị và pagination/cách phân trang phù hợp công cụ.
- Bộ lọc labels, stream cardinality, lượng log phải quét.
- Các giới hạn query length, timeout, volume/chunk scan và retention do Loki/tenant thiết lập.

Một query logs trả “1.000 dòng đầu” không có nghĩa trong khoảng đó chỉ có đúng 1.000 dòng. **Tăng Min interval của panel không tự giải quyết việc thiếu log do limit dòng**.

### 9.3. Tempo / TraceQL

Tempo quản lý traces/spans với cấu trúc khác metrics. Ví dụ tìm trace chậm:

~~~traceql
{ resource.service.name = "checkout" && duration > 500ms }
~~~

Với truy vấn tìm traces theo khoảng, cần quan tâm:

- **Start/end** bao phủ thời điểm trace.
- **Search limit**, timeout, giới hạn backend, khoảng retention.
- **Sampling**: không phải request nào cũng được ghi trace.
- Số traces/spans trả về và thuộc tính service/resource đúng.
- Với **TraceQL metrics**, độ phân giải/step có thể có vai trò riêng tùy phiên bản và cấu hình.

Không giả định Min step của Prometheus sẽ tự áp dụng cho Tempo trace search. Một panel tìm traces có ít kết quả có thể do limit hoặc sampling, không phải do interval quá lớn.

### 9.4. SQL/InfluxDB và nguồn tương thích khác

Một datasource SQL có thể dùng **GROUP BY time bucket** do Grafana macro tạo; một hệ thống có **retention policy**, **continuous aggregates** hoặc downsampling cố định. Min interval trong các trường hợp ấy thường ảnh hưởng kích thước bucket nếu query dùng macro phù hợp.

Ví dụ về mục đích, **không phải cú pháp SQL cụ thể**:

~~~text
GROUP BY từng khoảng 1 phút
  → trung bình latency trong các bản ghi thuộc bucket đó

GROUP BY từng khoảng 1 giờ
  → trung bình latency trên 60 phút, có thể che đỉnh 30 giây
~~~

Mỗi plugin hỗ trợ macro và timezone riêng. Đối với một nguồn có dữ liệu chỉ lưu theo bucket 5 phút, đặt Grafana interval 5 giây không thể tái tạo chi tiết đã bị mất.

### 9.5. Bảng đối chiếu theo loại nguồn

| Nguồn | Đối tượng truy vấn | Giới hạn độ phân giải cần xác minh | Giới hạn kết quả cần xác minh |
|---|---|---|---|
| Prometheus | Samples và biểu thức PromQL | Scrape, step, range window, staleness, retention | Series, samples, timeout |
| Loki logs | Log entries | Timestamp/ingestion, retention, time range | Số dòng, thời gian/volume query, tenant limits |
| Loki metric queries | Chuỗi tính từ logs | Range window, step, số log trong cửa sổ | Series, query length, backend limits |
| Tempo search | Traces/spans | Thời gian trace, sampling, retention | Search limit, timeout, thuộc tính |
| Tempo metrics nếu hỗ trợ | Tổng hợp traces | Interval/step theo tính năng | Backend limit, sampling, cardinality |
| SQL/InfluxDB | Rows/points đã lưu | Grouping bucket, precision, downsampling | Row limit, timeout, policy/retention |

**Quy tắc:** Bắt đầu bằng ngữ nghĩa của nguồn, sau đó mới chọn Min interval/Min step phù hợp, thay vì mặc định “giảm interval là sẽ có nhiều dữ liệu hơn”.

## 10. Những cạm bẫy về độ phân giải và giới hạn

### 10.1. Panel nhìn mượt nhưng bỏ qua outage

Một dashboard toàn hệ thống hiển thị 30 ngày, dùng step khoảng 30 phút và cửa sổ trung bình 30 phút. Checkout lỗi 90 giây rồi tự phục hồi.

- Nếu metric là trung bình được gom theo 30 phút, tỷ lệ lỗi spike có thể bị làm loãng.
- Nếu chỉ lấy một điểm gauge ở mỗi 30 phút, spike có thể không xuất hiện ở điểm nào.
- Nếu backend chỉ giữ dữ liệu tổng hợp sau một thời gian, ngay cả khi zoom vào dữ liệu cũ cũng có thể không khôi phục được spike.

**Khắc phục:** Dashboard dài hạn dành cho xu hướng/SLO; khi cần điều tra, mở dashboard incident với time range hẹp, dữ liệu chi tiết còn lưu, step và rate window phù hợp.

### 10.2. Đặt Min interval 1s dù scrape 60s

Query có thể tạo bucket rỗng hoặc đánh giá cùng sample nhiều lần. Hàm rate() với cửa sổ quá hẹp có thể không tính được.

**Khắc phục:** Xác định chu kỳ scrape thực; sử dụng cửa sổ rate đủ dài và Min step hợp lý. Giảm Min interval không cải thiện sampling raw.

### 10.3. Đặt Min step 5m để “giảm tải” cho panel sự cố

Một đợt lỗi 30 giây có thể nằm giữa hai lần đánh giá, đặc biệt nếu rate window 1 phút. Query ít điểm hơn nhưng đánh đổi khả năng phát hiện spike.

**Khắc phục:** Tối ưu labels/cardinality, thu hẹp time range và điều chỉnh số điểm; giữ độ phân giải tương ứng với sự kiện cần tìm.

### 10.4. Last non-null che dữ liệu cũ

Một Stat lấy Range query và reducer **Last non-null** có thể hiển thị sample 15 phút trước khi pipeline ngừng. Thay đổi Min interval không giải quyết việc sample đã stale.

**Khắc phục:** Kiểm tra **sample timestamp**, freshness của target, scrape health và quy tắc No data. Có thể dùng Instant khi câu hỏi đòi hỏi trạng thái tại mốc end.

### 10.5. Loki có log nhưng panel chỉ hiển thị một phần

Một query vào Loki có thể bị giới hạn số dòng. Điều này khác với việc dashboard đặt Min interval lớn.

**Khắc phục:** Kiểm tra query limit, filter labels, chọn range hẹp và quy tắc sắp xếp/phân trang của giao diện. Khi cần đếm, dùng metric query từ logs phù hợp; không suy số dòng UI bằng số log thực tế.

### 10.6. Tempo query rất ít traces

Không phải do Min step quá lớn của Prometheus. Có thể ứng dụng chưa được instrument, trace sampling mạnh, receiver/collector lỗi, query sai time range, search limit hoặc retention.

**Khắc phục:** Truy ngược luồng ingest, sampling, service attributes và giới hạn TraceQL search; nếu có metrics từ traces, kiểm tra riêng cấu hình bước và tính khả dụng của tính năng đó.

## 11. Chẩn đoán bằng Query Inspector và bằng chứng từ backend

Mục tiêu của Query Inspector không chỉ là xem dữ liệu; cần xác nhận **Grafana thực sự gửi query gì**.

### 11.1. Quy trình kiểm tra một panel Prometheus

1. Mở panel và **Edit** hoặc mở **Explore**, chọn datasource Prometheus.
2. Ghi lại **time range**, kích thước panel và **Max data points**.
3. Xem **Min interval** trong Query options.
4. Xem **Min step** nếu Prometheus query editor cung cấp.
5. Ghi lại PromQL, nhất là **[5m]**, **$__interval**, **$__rate_interval**.
6. Mở **Query Inspector** hoặc chế độ tương đương, đối chiếu **step**, **start/end**, query sau nội suy, số series/points, response time và lỗi.
7. Thử chỉ **một** thay đổi (Max data points hoặc Min interval hoặc Min step), chạy lại, ghi thay đổi thực tế.
8. Hoàn nguyên hoặc giữ lại thay đổi khi có bằng chứng panel đáp ứng mục tiêu và truy vấn không gây tải quá mức.

Ở một số phiên bản, Query Inspector hiển thị request bên trong Grafana dưới dạng JSON/data frames; không nhất thiết hiển thị toàn bộ URL Prometheus nguyên văn. Điều quan trọng là truy ra **interval/step thực tế**, biến đã nội suy và kết quả.

### 11.2. Bản ghi so sánh đề xuất

| Tham số | Lần A | Lần B | Cần giải thích |
|---|---|---|---|
| Time range | 1 giờ | 1 giờ | Giữ cố định để so sánh |
| Max data points | 600 | 600 | Không đổi |
| Min interval | 15s | 60s | $__interval thay đổi hay không? |
| Min step | 15s | 15s | Step Prometheus thay đổi ra sao? |
| PromQL | rate(...[$__rate_interval]) | Như cũ | Cửa sổ nội suy có đổi không? |
| Số điểm/series | Ghi theo Inspector | Ghi theo Inspector | Có mất điểm hoặc nhóm quan trọng? |
| Query duration | Ghi theo Inspector | Ghi theo Inspector | Lợi ích về tải có đáng đánh đổi? |

Nếu đang điều tra trực tiếp một sự cố, không nên tăng Min interval để làm đồ thị “đẹp hơn” trước khi xác định spike và đáp ứng yêu cầu phát hiện.

### 11.3. Phân loại lỗi trước khi chỉnh cấu hình

| Triệu chứng | Giả thuyết | Kiểm tra trước |
|---|---|---|
| Panel **No data** khi zoom gần | rate window quá ngắn, thiếu hai sample | Scrape interval, $__rate_interval, target, thời gian |
| Đường lặp điểm, nhiều điểm giống nhau | Query step nhỏ hơn độ phân giải raw | Sample timestamps và step gửi |
| Đường bỏ qua spike | Step hoặc cửa sổ tổng hợp quá lớn | Query chi tiết hơn, raw samples, retention |
| Query timeout | Too many series/points, expression nặng, giới hạn backend | Inspector, metric cardinality, backend logs |
| Query có ít series hơn kỳ vọng | Bộ lọc, staleness, giới hạn backend, thay nhãn | Query không filter, target discovery và response |
| Số log ít hơn dự kiến | Loki limit, range sai, stream filter | Giới hạn dòng, time range, labels |
| Trace không thấy dù metric có spike | Sampling, ingestion, time range, search limit | SDK/Collector, Tempo, attributes |
| Stat còn số “healthy” khi pipeline chết | Last non-null / cached result | Timestamp sample, query mode, No data |

## 12. Lab: thay đổi Min interval và Min step có kiểm chứng

### 12.1. Điều kiện

Giả sử môi trường thực hành đã có Grafana truy vấn được Prometheus, và Prometheus có một target **job="prometheus"** hoặc target tương đương. Dùng metric **up** vì nhiều môi trường có sẵn; không giả định ứng dụng checkout đã phát metric.

Nếu không có target tên prometheus, query **up** không lọc job để khám phá nhãn thực, sau đó thay phần filter. Nếu không có nguồn Prometheus hoặc không có quyền xem Inspector, ghi rõ giới hạn của bài lab; không bịa kết quả.

### 12.2. Bước 1 — Ghi thông số ban đầu

Mở Explore hoặc tạo một Time series panel với biểu thức:

~~~promql
up{job="prometheus"}
~~~

Ghi:

- Time range **Last 1 hour**.
- **Max data points** đang dùng.
- **Min interval** của panel.
- **Min step** của query Prometheus (nếu có).
- Số series, số điểm, start/end/step và thời gian query từ Inspector.

Một giá trị **up=1** chỉ có nghĩa Prometheus scrape được target ở mẫu tương ứng; không chứng minh mọi hệ thống ứng dụng khỏe mạnh.

### 12.3. Bước 2 — Chỉ thay Min interval

Giữ biểu thức, time range, Min step và Max data points.

1. Đặt **Min interval = 15s** và chạy lại.
2. Đặt **Min interval = 1m**, chạy lại.
3. Quan sát **$__interval** hoặc query interval, số điểm và step thực tế.
4. Giải thích tại sao một số query có thể bị ảnh hưởng, trong khi query không dùng macro hoặc plugin khác có thể cho thay đổi ít hơn dự kiến.

Không kết luận số điểm giảm đúng bốn lần trong mọi trường hợp; thực tế còn phụ thuộc rounding, datasource và Max data points.

### 12.4. Bước 3 — Chỉ thay Min step

Giữ nguyên các cấu hình khác, thử trên Prometheus query:

1. Min step gần chu kỳ scrape thực tế, ví dụ **15s** nếu job scrape 15s.
2. Min step **1m** để thấy số mốc đánh giá bị giới hạn.
3. Ghi step gửi trong Inspector và tác động với đồ thị.
4. Giải thích rằng **Prometheus không đổi scrape interval** sau khi bạn thay Min step.

Đối với một đường **up** ổn định bằng 1, sự khác biệt chủ yếu là **số điểm**, không bắt buộc biểu đồ có hình dạng khác rõ rệt.

### 12.5. Bước 4 — So cửa sổ rate

Nếu có counter **http_requests_total** của demo service với nhãn thích hợp, so:

~~~promql
sum(rate(http_requests_total{service="checkout-demo"}[$__interval]))
~~~

và:

~~~promql
sum(rate(http_requests_total{service="checkout-demo"}[$__rate_interval]))
~~~

Ghi lại hai cửa sổ sau khi Grafana nội suy. Khi zoom gần và scrape thưa, cửa sổ **$__interval** có thể không đủ mẫu cho rate; **$__rate_interval** được thiết kế để giảm lỗi này.

Nếu cần so trong đúng cửa sổ cố định, chạy thêm:

~~~promql
sum(rate(http_requests_total{service="checkout-demo"}[5m]))
~~~

Không so các query khi một cái lọc staging còn cái khác lọc production; kiểm tra cùng service, labels và thời gian.

### 12.6. Bước 5 — Điều tra spike ngắn

Trong lab có thể tạo một đợt request lỗi có kiểm soát trên demo app. Ghi thời điểm bắt đầu và kết thúc.

1. Vẽ error rate trên Time series khoảng **30 phút** với step vừa đủ thấy spike.
2. Tăng Min step quá lớn, chẳng hạn **5 phút**, quan sát liệu spike có bị bỏ qua hay không.
3. Khôi phục step phù hợp và so kết quả.
4. Thử giữ step nhưng tăng cửa sổ rate; nhận xét biên độ spike có bị làm mượt không.
5. Nếu có logs/traces, chuyển Explore tới cùng thời điểm trong Loki/Tempo để xem bằng chứng chi tiết.

Không cần tạo sự cố thật. Nếu lab không có demo app, dùng chuỗi lịch sử đã được xác nhận hoặc giải thích giả định mà không tuyên bố đã chạy test end-to-end.

### 12.7. Tiêu chí nghiệm thu

| Kết quả cần chứng minh | Bằng chứng |
|---|---|
| Phân biệt scrape với query step | Chỉ ra scrape target có chu kỳ cố định, query step đổi từ Inspector |
| Hiểu Min interval | Quan sát macro/interval có giới hạn dưới hoặc giải thích plugin không dùng macro đó |
| Hiểu Min step | Chỉ ra thay đổi bước range query Prometheus |
| Hiểu rate window | Giải thích $__rate_interval và số sample cần cho rate |
| Biết giới hạn datasource | Phân biệt timeout/series/log limit/sampling với thiếu dữ liệu thật |
| Biết chọn độ chi tiết | Phát hiện spike hoặc nêu rủi ro khi step/window quá thô |

**Đạt:** Không chỉ nói “Min interval để cho đồ thị mượt” hoặc “Min step là scrape interval”; phải cho thấy **tham số nào đổi trong request**, vì sao đổi và ảnh hưởng đến thông tin phục vụ quyết định.

## 13. Tình huống thực tế: dashboard SLO 30 ngày và sự cố 40 giây

Một dashboard quản lý dịch vụ hiển thị tỷ lệ thành công theo 30 ngày. Vì khoảng dài, Grafana chọn step tương đối lớn. Người trực sự cố phát hiện alert cảnh báo **checkout lỗi trong 40 giây**, nhưng dashboard tổng quan không thấy spike.

~~~mermaid
flowchart TD
    A["Alert: lỗi tăng 40 giây"] --> B{"Dashboard dài hạn có thấy spike?"}
    B -->|Không| C["Kiểm tra step, cửa sổ tính và retention"]
    B -->|Có| D["Khoanh thời gian có lỗi"]
    C --> E{"Raw samples còn đủ chi tiết?"}
    E -->|Có| F["Mở Explore / time range ngắn / query step nhỏ hơn"]
    E -->|Không| G["Kiểm tra dữ liệu lưu trữ / recording rule / downsampling"]
    F --> D
    G --> H["Ghi giới hạn bằng chứng; dùng alert/log/trace liên quan"]
    D --> I["Phân rã region/version, mở Loki/Tempo"]
    I --> J["Đối chiếu tác động và nguyên nhân có thể"]
~~~

### 13.1. Tại sao hai dashboard có thể đưa ra cảm nhận khác nhau?

- Dashboard **30 ngày** trả lời câu hỏi **xu hướng và mức đạt SLO dài hạn**, thường sử dụng tổng hợp, step hoặc nguồn dữ liệu đã được downsampled.
- Dashboard **incident** trả lời **đã xảy ra điều gì trong 40 giây**, cần thời gian chi tiết hơn, đồng thời quan tâm số lượng request bị ảnh hưởng.
- Nếu cửa sổ của rate là 5 phút, ngay cả khi step 15 giây, spike 40 giây vẫn có thể bị làm mượt.
- Nếu Prometheus scrape mỗi 1 phút, một spike 40 giây của gauge có thể bị bỏ qua hoàn toàn tùy thời điểm scrape.
- Nếu alert dùng phép tính khác dashboard, phải so lại **định nghĩa SLI**, không chỉ so số trên hình.

### 13.2. Quyết định cần hỗ trợ

Không giảm interval theo phản xạ. Kỹ sư nên hỏi:

1. **Dữ liệu có đủ mẫu không?** Xem scrape interval, staleness, ingestion delay.
2. **Query đang tính gì?** Instant hay Range, rate window và các phép tổng hợp.
3. **Có mất thông tin do step hay storage không?** Thu hẹp range, đối chiếu raw/historical retention.
4. **Có giới hạn backend hay response không?** Kiểm tra inspector, errors, series/log/trace limits.
5. **Có bằng chứng khác không?** Loki logs, Tempo traces, request count, deployment annotations.
6. **Thông tin đủ cho hành động nào?** Khoanh vùng, kiểm tra dependency, rollback theo runbook hoặc xác minh phục hồi.

**Min interval/Min step là công cụ điều chỉnh cách query**, không thay thế phân tích chất lượng telemetry.

## 14. Những sai lầm cần tránh

| Sai lầm | Vì sao sai | Cách làm đúng |
|---|---|---|
| “Min interval chính là scrape interval” | Một thứ ở Grafana, một thứ ở collector/backend | Xác minh chu kỳ scrape và giới hạn grouping riêng |
| “Min step làm Prometheus lấy mẫu mỗi 5 giây” | Min step chỉ liên quan bước truy vấn | Thay scrape trong cấu hình job nếu cần và được phép |
| “Đặt $__interval thật nhỏ thì rate() chính xác hơn” | Có thể không đủ sample, biến động mạnh | Dùng $__rate_interval hoặc cửa sổ hợp lý |
| “Max data points=600 nên cả panel chỉ nhận 600 mẫu” | Nhiều series có thể nhân lượng mẫu | Ước lượng points × series, kiểm tra response |
| “Đồ thị mượt là hệ thống ổn định” | Smoothing che spike ngắn | Xem time range hẹp, raw samples và logs/traces |
| “Giảm Min step luôn cho nhiều dữ liệu hơn” | Backend không sinh thêm raw samples | So scrape và step, kiểm tra chi phí |
| “Panel thiếu log do Min interval quá cao” | Có thể do limit dòng hoặc filter | Xem log limit, source query, time range |
| “Tempo thiếu trace do Min step” | Trace search phụ thuộc ingest/sampling/limit | Kiểm tra Tempo, SDK, Collector và TraceQL |
| “Một ngưỡng phù hợp mọi datasource” | Mỗi backend có cadence và limits riêng | Cấu hình theo loại nguồn và câu hỏi |
| “Min step nhỏ thì không bao giờ mất spike” | Range window, retention và thu thập có thể che/mất sự kiện | Kiểm tra toàn bộ đường tín hiệu |
| “Min interval giảm làm query nhẹ hơn” | Giảm interval có thể tăng số bucket/điểm | Đo query duration và response |
| “Không thấy dữ liệu tức là 0 lỗi” | Có thể query timeout/stale/no traffic | Phân biệt No data, source error, zero traffic |

## 15. Bài tập tự đánh giá

### Bài tập A — Nhận diện tham số

Prometheus scrape mỗi **15 giây**. Dashboard hiển thị **Last 1 hour**, browser refresh **10 giây**, query step thực tế **30 giây**, PromQL dùng **rate(counter[5m])**.

Hãy chỉ ra:

1. Thành phần nào tạo raw sample và bao lâu một lần?
2. Thành phần nào quyết định dãy thời điểm đánh giá của panel?
3. Mỗi điểm rate dùng cửa sổ bao nhiêu phút?
4. Browser refresh 10 giây có làm thêm raw samples không?
5. Nếu muốn thấy sự kiện 20 giây, điều kiện nào của nguồn và query cần kiểm tra?

**Gợi ý:** Scrape 15s; range query step 30s; mỗi mốc rate 5m; refresh chỉ lặp query. Khả năng thấy spike còn phụ thuộc mẫu gốc, rate window, step và loại phép đo.

### Bài tập B — So Min interval và Min step

Panel có time range 30 phút, mục tiêu 600 điểm, min interval 30s; query Prometheus Min step 1m. Hãy phân biệt:

- Interval sơ bộ từ time range/điểm.
- Floor do Min interval.
- Floor do Min step của Prometheus range query.
- Vì sao query thực tế có thể có step 1m dù khoảng sơ bộ chỉ vài giây?
- Min step có làm Prometheus scrape mỗi 1m không?

**Gợi ý:** Interval sơ bộ 3s; floor interval 30s; floor step 1m; scrape thực tế không đổi. Kết quả cuối phụ thuộc rounding và phiên bản plugin nên kiểm tra Inspector.

### Bài tập C — Tính $__rate_interval

Giả sử interval đầu vào của công thức là 30s, scrape tham chiếu 15s. Tính:

~~~text
max(30s + 15s, 4 × 15s) = ?
~~~

Sau đó giả sử Min step được đặt 60s và Grafana dùng nó làm scrape tham chiếu. Tính:

~~~text
max(30s + 60s, 4 × 60s) = ?
~~~

Giải thích vì sao đặt Min step quá lớn có thể làm mượt query dù scrape thực tế là 15s.

**Đáp án:** 60s và 240s, theo giả định và công thức đã học.

### Bài tập D — Dashboard theo nguồn

Có ba datasource:

- Prometheus cho request metrics, scrape mỗi 15s.
- Loki chứa logs với giới hạn số dòng trên mỗi query.
- Tempo có sampling traces và giới hạn kết quả tìm kiếm.

Hãy nêu **một điều chỉnh hợp lý** và **một điều chỉnh không có tác dụng** đối với mỗi tình huống: Time series bị quá nhiều điểm, không thấy đầy đủ log lỗi, không tìm được trace của một request đã biết.

**Gợi ý:** Đổi step hoặc filtering cho Prometheus; xử lý log limit/range/labels cho Loki; kiểm tra sampling/ingest/search/trace ID cho Tempo. Min step Prometheus không chữa việc thiếu traces.

### Bài tập E — Ra quyết định khi mất spike

Một dashboard 7 ngày không thể hiện một outage 40 giây trong khi alert đã kích hoạt. Hãy lập kế hoạch điều tra 5 bước, bao gồm **query step**, **range window**, **scrape cadence**, **retention/downsampling**, **Loki/Tempo**. Giải thích bằng chứng nào đủ để nói sự cố đã xảy ra dù dashboard tổng quan không hiện rõ.

### Bài tập F — Kiểm tra bằng Query Inspector

Trong môi trường Grafana thực tế, lấy một panel Prometheus và ghi lại **trước/sau** khi thay Min step; giữ nguyên datasource, query, time range và variables. Báo cáo step gửi backend, số series, tổng điểm (nếu xem được), query duration và ảnh hưởng lên việc phát hiện spike.

**Tiêu chí đạt:** Bài làm có dữ liệu thực từ inspector; nếu không được cấp quyền xem, ghi giới hạn và giải thích không thể xác minh step chỉ bằng mắt.

## 16. Checklist trước khi chỉnh độ phân giải

- [ ] Xác định rõ câu hỏi: xu hướng dài hạn hay spike ngắn, trạng thái hay điều tra.
- [ ] Biết time range, refresh interval và Max data points.
- [ ] Biết chu kỳ scrape/ingest thực tế của nguồn cần quan sát.
- [ ] Phân biệt Min interval với Min step và vị trí thiết lập.
- [ ] Kiểm tra macro **$__interval**, **$__rate_interval** và cửa sổ hàm.
- [ ] Nhìn **step thực tế** trong Query Inspector khi có thể.
- [ ] Hiểu số series, số điểm và chi phí query, không chỉ số điểm mỗi đường.
- [ ] Không bỏ qua No data, staleness hoặc query error khi chỉ thấy đồ thị trống.
- [ ] Hiểu retention/downsampling làm giới hạn độ phân giải lịch sử.
- [ ] Với Loki, xem giới hạn dòng và khối lượng log scan.
- [ ] Với Tempo, xem sampling, thời gian và giới hạn search.
- [ ] So sánh trước/sau thay đổi trên cùng query, time range và filter.
- [ ] Mức độ chi tiết mới vẫn phục vụ quyết định, không làm bỏ sót bất thường.
- [ ] Nếu cần dashboard dùng chung, mô tả lựa chọn interval/step và người chịu trách nhiệm bảo trì.

## 17. Ghi nhớ

**Min interval** kiểm soát mức sàn cho khoảng tự tính/grouping của Grafana; **Min step** giới hạn bước đánh giá của truy vấn Prometheus và có thể ảnh hưởng **$__rate_interval**; **Max data points** định hướng số điểm cần lấy; còn **scrape interval** và **backend limits** quyết định dữ liệu gốc và khả năng phục vụ truy vấn. Chúng liên quan nhau nhưng **không phải cùng một nút chỉnh độ phân giải**.

Khi dashboard bỏ qua spike hoặc chạy chậm, hãy kiểm tra theo chuỗi: **nguồn dữ liệu đã lưu gì → query tính cửa sổ nào → Grafana gửi step/interval bao nhiêu → backend áp giới hạn nào → panel đang tổng hợp/hiển thị ra sao**. Chọn độ phân giải vừa đủ cho câu hỏi và xác minh bằng truy vấn thực tế trước khi kết luận tình trạng hệ thống.
