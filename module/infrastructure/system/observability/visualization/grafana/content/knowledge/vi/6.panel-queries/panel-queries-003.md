# Phân biệt truy vấn tức thời với truy vấn theo khoảng thời gian

> **Chương:** Truy vấn panel  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Phạm vi:** Thiết kế panel Grafana để truy vấn metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Bài tập trung vào sự khác biệt giữa **Instant query** và **Range query**, cách chúng tương tác với PromQL, time range, độ phân giải và lựa chọn visualization nhằm phục vụ theo dõi và phân tích sự cố.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả **Instant** là đánh giá biểu thức tại một mốc thời gian và **Range** là đánh giá cùng biểu thức tại nhiều mốc thời gian liên tiếp.
2. Phân biệt **query mode** với **instant vector**, **range vector**, **range selector** của PromQL và **time range của dashboard**.
3. Chọn Instant, Range hoặc phối hợp cả hai cho Stat, Gauge, Table, Time series trong các tình huống vận hành khác nhau.
4. Giải thích ảnh hưởng của **start**, **end**, **step**, **scrape interval**, **cửa sổ rate()**, **$__interval**, **$__rate_interval** và reducer như **Last non-null**.
5. Viết PromQL cho tốc độ request, tỷ lệ lỗi, độ trễ p95 và đọc đúng kết quả ở hai mode.
6. Nhận diện kết quả sai lệch do thiếu dữ liệu, chu kỳ lấy mẫu, nhãn/biến khác nhau, step thưa, time picker lịch sử hoặc transformations.
7. Nhận biết các khác biệt khi làm việc với LogQL và TraceQL, tránh áp dụng nguyên xi mô hình Prometheus cho tất cả datasource.

**Câu hỏi quyết định:** Cần biết **chỉ số tại một mốc tham chiếu**, hay cần biết **diễn biến của chỉ số qua nhiều thời điểm**?

## 2. Cùng một chỉ số, hai câu hỏi khác nhau

Giả sử hệ thống checkout có chỉ số tỷ lệ lỗi HTTP 5xx. Trong lúc trực vận hành, một kỹ sư đặt hai câu hỏi:

- **“Tỷ lệ lỗi hiện tại của checkout là bao nhiêu?”** Nếu định nghĩa “hiện tại” là tỷ lệ được tính trong 5 phút trước mốc kết thúc time range, một **Instant query** trả lời trực tiếp.
- **“Lỗi tăng từ lúc nào trong giờ qua?”** Cần chuỗi tỷ lệ lỗi theo thời gian, vì vậy phải dùng **Range query**.

| Câu hỏi | Chế độ thích hợp | Dạng hiển thị gợi ý |
|---|---|---|
| Tỷ lệ 5xx trên cửa sổ 5 phút gần mốc cuối? | Instant | Stat |
| Lỗi tăng rồi giảm ở thời điểm nào? | Range | Time series |
| Số request/giây tại mốc 14:45? | Instant | Stat hoặc Table |
| Lưu lượng giảm từ sau deployment đến nay? | Range | Time series có annotation |
| Region có error rate cao nhất tại một mốc? | Instant | Table/Bar chart |
| Có đợt lỗi 2 phút đã tự phục hồi? | Range, đủ độ phân giải | Time series |
| p95 latency hiện tại so với mức cảnh báo? | Instant | Stat/Gauge |
| p95 thay đổi suốt 24 giờ như thế nào? | Range | Time series |

**Không phải Instant luôn “thực hơn” hay mới hơn Range.** Một Instant query có thể được đánh giá ở mốc cuối của khoảng lịch sử đã chọn; Range có thể bao phủ 15 phút gần nhất. Tính mới của dữ liệu phụ thuộc timestamp được đánh giá và trạng thái pipeline thu thập.

## 3. Instant query là gì?

Với datasource Prometheus, Instant query yêu cầu đánh giá một biểu thức PromQL **một lần tại thời điểm T**. API tương ứng là **/api/v1/query**, có thể nhận tham số **time**. Nếu không cung cấp time, Prometheus thường dùng thời điểm hiện tại của backend; Grafana có thể gửi mốc thời gian căn cứ vào time picker.

Ví dụ dùng biểu thức:

~~~promql
sum(
  rate(http_requests_total{service="checkout", env="prod"}[5m])
)
~~~

Khi đánh giá lúc **10:00**, Prometheus sử dụng các sample counter thuộc cửa sổ 5 phút trước 10:00, tính tốc độ rồi trả **một giá trị** cho mỗi nhóm kết quả (ở đây là một giá trị sau sum).

~~~text
09:40      09:45      09:50      09:55      10:00
  |----------|----------|----------|----------|
                                   [ rate 5m ]
                                              ^
                                        đánh giá tại T
                                              |
                                      một giá trị/nhóm
~~~

Từ “một” chỉ có nghĩa **một lần đánh giá tại T**. Biểu thức vẫn có thể dùng **nhiều sample trong cửa sổ 5 phút**, và kết quả có thể gồm **nhiều series** nếu group theo region, service hoặc route.

Một Instant query với bộ lọc không có series có thể trả **No data**, khác hẳn trả giá trị 0 hợp lệ. Nếu mốc T thuộc quá khứ, kết quả mô tả mốc quá khứ đó.

## 4. Range query là gì?

Range query yêu cầu Prometheus đánh giá biểu thức lặp lại từ **start** đến **end**, cách nhau một **step**; API là **/api/v1/query_range**.

Ví dụ, với **start=09:40**, **end=10:00**, **step=5 phút**, biểu thức rate ở trên được đánh giá tại 09:40, 09:45, 09:50, 09:55 và 10:00 nếu dãy mốc được căn như vậy.

~~~text
       09:40      09:45      09:50      09:55      10:00
         ●──────────●──────────●──────────●──────────●
         ^          ^          ^          ^          ^
   rate 5m tại T1   T2         T3         T4         T5

          Kết quả: chuỗi điểm theo thời gian.
~~~

**Mỗi điểm vẫn sử dụng cửa sổ 5 phút riêng trước mốc của nó.** Range query trong 1 giờ của biểu thức **rate(counter[5m])** là nhiều lần đánh giá tốc độ cửa sổ cuộn 5 phút, **không phải tính một tốc độ trung bình trên toàn 1 giờ**.

| Thuộc tính | Instant | Range |
|---|---|---|
| API Prometheus | /api/v1/query | /api/v1/query_range |
| Thời điểm đánh giá | Một mốc **T** | Dãy mốc từ **start** tới **end** |
| Tham số thời gian | **time** tùy chọn | **start, end, step** |
| Câu trả lời | Giá trị tại mốc đánh giá | Diễn biến giá trị qua thời gian |
| Mục đích thường dùng | Trạng thái hiện tại/historical snapshot | Xu hướng, spike, before/after |
| Panel thường gặp | Stat, Gauge, Table | Time series, Table/Bar chart sau xử lý |
| Rủi ro | Bỏ qua spike đã kết thúc | Step thưa hoặc phép reduce làm mất chi tiết |

**Range query không hứa sẽ trả mọi sample gốc**. Prometheus thực hiện biểu thức tại các mốc đánh giá; những sample backend có thể đã scrape giữa hai mốc không nhất thiết xuất hiện trực tiếp trong kết quả.

## 5. Ba khái niệm PromQL thường bị nhầm

### 5.1. Instant query không đồng nghĩa instant vector

**Instant query** và **Range query** nói về **thời gian đánh giá một biểu thức**.

**Instant vector** và **range vector** là **kiểu dữ liệu của PromQL**:

| Khái niệm | Ý nghĩa |
|---|---|
| Instant vector | Tập series, mỗi series có một sample tại lần đánh giá |
| Range vector | Tập series, mỗi series có nhiều sample trong một cửa sổ |
| Instant query | Đánh giá một lần ở T |
| Range query | Đánh giá nhiều lần qua dãy thời điểm |

~~~promql
up{job="checkout"}
~~~

Biểu thức trên thường trả một **instant vector** tại mỗi lần đánh giá. Còn:

~~~promql
http_requests_total{service="checkout"}[5m]
~~~

là một **range vector selector** lấy sample trong cửa sổ 5 phút. Hàm sau sử dụng range vector làm đầu vào và tạo kết quả instant vector ở mỗi lần đánh giá:

~~~promql
rate(http_requests_total{service="checkout"}[5m])
~~~

Cùng biểu thức **rate(...)** được chạy ở **Instant mode** sẽ tính một lần, còn ở **Range mode** sẽ tính nhiều lần. Mode và kiểu dữ liệu là hai chiều khác nhau.

### 5.2. Range selector [5m] không phải time range của dashboard

Trong **rate(counter[5m])**, **[5m]** là khoảng sample để tính tốc độ tại **mỗi mốc đánh giá**.

Trong time picker **Last 1h**, **1h** là khoảng người xem muốn xem. Một Range query trong Last 1h có thể dùng rate 5m tại hàng chục mốc; một Instant query trong Last 1h có thể chỉ dùng rate 5m tại mốc cuối của khoảng.

Đổi time picker Last 1h thành Last 24h không tự đổi **[5m]** thành [24h]. Muốn cửa sổ động phải dùng biến thời gian Grafana và hiểu hệ quả.

### 5.3. Time range có thể kết thúc trong quá khứ

Nếu chọn khoảng tuyệt đối **hôm qua 10:00–11:00**, Instant thường đánh giá tại mốc **11:00 hôm qua**, không phải lúc mở browser. Range đánh giá từ 10:00 đến 11:00 hôm qua.

Vì thế phải nhìn cả **mode và time picker**, đặc biệt khi Grafana dashboard dùng để điều tra incident cũ. Gắn nhãn “hiện tại” cho một Stat lấy từ time range lịch sử là gây hiểu nhầm.

## 6. Chọn chế độ trong Grafana

Trong nhiều phiên bản Grafana, khi dùng Prometheus datasource, query editor của panel hoặc Explore có lựa chọn **Range**, **Instant** hoặc **Both**; tên và vị trí điều khiển có thể thay đổi theo phiên bản. Không phải plugin nào cũng có đúng ba chế độ.

Quy trình chung:

1. Mở dashboard, chọn **Edit panel**, hoặc mở **Explore**.
2. Chọn datasource Prometheus của đúng môi trường và truy vấn với labels phù hợp.
3. Chọn time range; ghi rõ đó là khoảng **tương đối** hay **tuyệt đối**.
4. Chọn **Instant** để đánh giá ở mốc cuối, hoặc **Range** để xem diễn biến. Nếu chọn **Both**, kiểm tra hai loại kết quả riêng, đừng gộp nhầm.
5. Chọn Stat, Time series, Table hoặc panel thích hợp; kiểm tra query trong chế độ bảng và dữ liệu trả về.
6. Dùng Query Inspector khi có quyền để kiểm tra timestamps, request, step, số series và lỗi backend.

Một panel có thể đang chứa nhiều query và nhiều datasource. Cần xác minh từng query, kể cả khi tiêu đề panel mô tả chung một mục đích.

### 6.1. Instant cho Stat, Range cho Time series

Ví dụ **tốc độ request của checkout**:

~~~promql
sum(
  rate(http_requests_total{service="checkout", env="prod"}[5m])
)
~~~

- **Stat + Instant:** hiện tốc độ request/giây tính trong 5 phút trước mốc end; hữu ích khi trực vận hành.
- **Time series + Range:** hiện tốc độ request/giây trong nhiều cửa sổ cuộn 5 phút của cả khoảng; hữu ích để thấy traffic đổi từ lúc nào.

Lưu ý: metric **http_requests_total** cùng nhãn trong bài chỉ minh họa. Nếu hệ thống không cung cấp counter đó, phải kiểm tra tên metric và labels thực trong Explore. Khi không có sample, không nên tự tạo giá trị để panel có số.

### 6.2. Range rồi Reduce trong Stat

Stat cũng có thể nhận **Range query**, sau đó dùng phép **Reduce** như **Last**, **Last non-null**, **Mean** hoặc **Max** để lấy một số.

| Cấu hình | Câu hỏi thực sự được trả lời |
|---|---|
| Stat + Instant | Giá trị của biểu thức tại mốc end |
| Stat + Range + Last | Giá trị cuối của chuỗi được trả về |
| Stat + Range + Last non-null | Giá trị cuối **không rỗng**, có thể là điểm cũ |
| Stat + Range + Mean | Trung bình của các điểm đã được query trên khoảng |
| Stat + Range + Max | Cực đại trong các điểm query trả về, phụ thuộc step |

Hai cách **Instant** và **Range + Last** có thể gần nhau, nhưng **không bảo đảm bằng nhau**: thời điểm cuối có thể được căn theo step khác nhau, dữ liệu có thể tới giữa hai lần query, hoặc reducer chọn sample khác.

Với **Last non-null**, trường hợp nguy hiểm là một target mất sample gần cuối. Stat vẫn hiện số cũ dù Instant tại end không còn dữ liệu phù hợp. Do đó cần kiểm tra độ mới của telemetry và không coi Last non-null là chứng nhận hệ thống đang khỏe mạnh.

## 7. Ví dụ PromQL: trạng thái và diễn biến

### 7.1. Tốc độ request

~~~promql
sum(
  rate(http_requests_total{service="checkout", env="prod"}[5m])
)
~~~

Instant cho một con số **requests/second** tại end; Range cho chuỗi tốc độ tương ứng qua nhiều mốc. Với traffic thấp, rate có thể dao động; nếu cửa sổ không chứa đủ sample để tính, kết quả có thể trống. Dùng số request tuyệt đối để giải thích khi cần.

### 7.2. Tỷ lệ HTTP 5xx

~~~promql
sum(
  rate(http_requests_total{
    service="checkout", env="prod", status_code=~"5.."
  }[5m])
)
/
sum(
  rate(http_requests_total{service="checkout", env="prod"}[5m])
)
~~~

- **Instant:** trả tỷ lệ 5xx gần end, phù hợp với Stat đang mô tả trạng thái.
- **Range:** cho biết tỷ lệ lỗi tăng vào lúc nào, kéo dài bao lâu và có phục hồi hay không.
- Kết quả ratio ở thang **0–1**; với tỷ lệ **0.05**, panel cần hiển thị **5%**, không phải 0.05%.
- Nếu mẫu số bằng 0 hoặc không có sample, phải xử lý rõ trạng thái **không có lưu lượng** hoặc **thiếu dữ liệu**; không được âm thầm biến thành 0% tốt.

Một sự cố lỗi tăng lên 12% lúc 09:40 và hết lúc 09:50 có thể không còn xuất hiện trên Instant tại 10:00. Range 09:30–10:00 vẫn có khả năng cho thấy spike, tùy độ phân giải và cửa sổ tính.

### 7.3. p95 latency từ classic histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout", env="prod"
    }[5m])
  )
)
~~~

Instant cho giá trị p95 xấp xỉ trong cửa sổ trước mốc đánh giá; Range cho chuỗi p95 của các cửa sổ cuộn.

- Metric có hậu tố **seconds**, nên hiển thị theo đơn vị thời gian thích hợp.
- Biểu thức dành cho **classic histogram** có nhãn **le**; nếu backend sử dụng native histogram thì cần biểu thức phù hợp loại đó.
- Không lấy trung bình các p95 theo region để suy ra p95 toàn hệ thống; cần tổng hợp bucket đúng trước khi tính quantile.
- Trên lượng request ít, p95 có thể không ổn định; luôn đối chiếu traffic.

### 7.4. Chia theo region

~~~promql
sum by (region) (
  rate(http_requests_total{service="checkout", env="prod"}[5m])
)
~~~

Instant phù hợp **Table các region tại thời điểm T**. Range trả **một đường cho mỗi region**, giúp thấy một region mất lưu lượng hoặc suy giảm trước các region còn lại.

Nhãn **region** phải thực sự tồn tại và có nghĩa nhất quán; tránh group quá nhiều chuỗi theo request ID hoặc URL động làm tăng cardinality.

## 8. Start, end, step và chu kỳ lấy mẫu

Giả sử Grafana yêu cầu Range query cho 10:00–11:00, step 1 phút; Prometheus scrape mỗi 15 giây; biểu thức dùng **rate(counter[5m])**.

| Thông số | Vai trò |
|---|---|
| **start** 10:00 | Mốc đầu dãy đánh giá |
| **end** 11:00 | Mốc cuối dãy đánh giá |
| **step** 1 phút | Khoảng giữa hai lần đánh giá |
| **scrape interval** 15 giây | Chu kỳ Prometheus thu thập sample thô |
| **[5m]** | Cửa sổ sample đầu vào của rate tại mỗi mốc |
| **refresh interval** 30 giây | Tần suất trình duyệt chạy lại query nếu bật refresh |

Nếu tính cả hai đầu, số mốc đánh giá lý thuyết là **61**. Điều này **không có nghĩa** backend chỉ có 61 sample gốc: Prometheus có thể đã scrape khoảng 240 lần trong một giờ.

- **Giảm step 60s → 15s** khiến query được đánh giá nhiều lần hơn, nhưng không tạo thêm sample gốc.
- **Tăng step 60s → 5m** giảm số điểm; có thể bỏ sót biến động ngắn giữa hai mốc.
- **Giảm rate window 5m → 30s** làm phép tính nhạy hơn, dễ thiếu mẫu và nhiễu hơn nếu scrape interval 15s.
- **Tăng dashboard range 1h → 24h** tăng phạm vi lịch sử; tùy chính sách chọn step có thể tăng tải backend.
- **Tăng browser refresh** chỉ làm query chạy thường hơn; không làm exporter phát hoặc Prometheus scrape nhanh hơn.

### 8.1. Biến thời gian Grafana

| Biến | Ý nghĩa thường dùng | Cảnh báo |
|---|---|---|
| **$__interval** | Độ phân giải/grouping động dựa trên time range và kích thước panel | Không nhất thiết bằng scrape interval |
| **$__interval_ms** | Giá trị interval ở mili giây | Dùng đúng loại đơn vị trong expression |
| **$__rate_interval** | Cửa sổ gợi ý cho rate()/increase() với Prometheus | Thường có xét interval và scrape/Min step để đủ sample |
| **$__range** | Độ dài khoảng dashboard dưới dạng duration | Không đồng nghĩa số lần đánh giá Range |
| **$__range_s** | Độ dài khoảng dashboard bằng số giây | Cần khi biểu thức yêu cầu số |

Ví dụ:

~~~promql
sum(
  rate(http_requests_total{service="checkout", env="prod"}[$__rate_interval])
)
~~~

Dùng **$__rate_interval** thường hợp lý để biểu đồ rate vẫn tính được khi người dùng đổi time range. Nhưng nếu đang so cùng cửa sổ 5 phút cố định trước/sau một sự cố, có thể dùng **[5m]** và ghi rõ ngữ nghĩa trong panel.

### 8.2. Cạm bẫy dùng $__range

~~~promql
increase(http_requests_total{service="checkout"}[$__range])
~~~

- **Instant:** có thể đại diện mức tăng counter trong toàn bộ khoảng dashboard trước end.
- **Range:** các mốc được đánh giá lặp lại, **mỗi mốc dùng cửa sổ dài bằng khoảng dashboard**, chứ không phải mỗi điểm cho “tổng từ đầu dashboard tới hiện tại”.

Cần tách **cửa sổ dữ liệu đầu vào** khỏi **số lần đánh giá** để không tính nhầm.

### 8.3. Vì sao có thể mất spike?

Giả sử lỗi chỉ tăng từ **10:02 đến 10:03**, Range step 10 phút chọn hai mốc **10:00** và **10:10**. Nếu tính rate(...[5m]), cửa sổ cuối là **10:05–10:10** nên không chứa đợt lỗi. Biểu đồ có thể bỏ lỡ spike dù sự kiện đã được thu thập.

Khi điều tra:

1. Thu hẹp time range bao phủ spike nghi vấn.
2. Tăng độ phân giải có kiểm soát qua **Max data points / Min interval / step**.
3. So raw samples hoặc query dạng khác nếu cần.
4. Đọc giới hạn retention, downsampling, mức độ thu thập của datasource.

Không thể phục hồi độ chi tiết mà nguồn thu thập chưa từng lưu bằng cách giảm step đến rất nhỏ.

## 9. So sánh API Prometheus

Ví dụ trên máy host có Prometheus tại **http://localhost:9090**, dùng **curl.exe** trên Windows. Nếu Prometheus không publish cổng ra host, URL này không truy cập được; cần gọi từ nơi có kết nối phù hợp.

**Instant query** tại thời điểm backend hiện tại:

~~~powershell
curl.exe -G "http://localhost:9090/api/v1/query" --data-urlencode "query=up"
~~~

**Range query** với mốc thời gian UTC minh họa:

~~~powershell
curl.exe -G "http://localhost:9090/api/v1/query_range" --data-urlencode "query=up" --data-urlencode "start=2026-12-08T03:00:00Z" --data-urlencode "end=2026-12-08T04:00:00Z" --data-urlencode "step=60s"
~~~

Thay khoảng minh họa bằng thời gian thực tế có mẫu trong lab. **Instant vector query** thường có response chứa **resultType: vector**, mỗi series có trường **value**. **Range query** cho vector thường có **resultType: matrix**, mỗi series có trường **values** là danh sách các cặp thời gian/giá trị. Kiểu trả về cuối cùng vẫn phụ thuộc expression; đọc **resultType** thực tế trước khi kết luận.

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {"job": "prometheus", "instance": "prometheus:9090"},
        "value": [1780000000, "1"]
      }
    ]
  }
}
~~~

Đây là **mẫu cấu trúc**, không phải phản hồi đã truy xuất từ lab. Giá trị, labels và timestamp thực tế sẽ khác.

## 10. Khi kết quả của hai mode trông mâu thuẫn

### 10.1. Instant bình thường, Range cho thấy lỗi

Checkout có spike lỗi từ 10:15–10:20; khi on-call mở lúc 10:40, rate 5m Instant đã trở lại 0.1%. Time series Range vẫn có thể cho thấy đỉnh 10% ở một số mốc. **Cả hai đúng với câu hỏi và thời điểm đánh giá của chúng.**

### 10.2. Instant No data, Stat Range vẫn hiện số

Target không còn telemetry nhưng Stat dùng **Last non-null** từ Range. Nó có thể lấy điểm trước lúc mất dữ liệu. Instant ở end có thể trả No data vì không còn series hợp lệ.

**Cách xử lý:** kiểm tra **sample freshness**, target scrape, pipeline và reducer. Không coi số cũ là chứng nhận sức khỏe hiện tại.

### 10.3. Range có đường series cũ, Instant không thấy series

Một region ngừng xuất metrics từ giữa khoảng. Range còn dữ liệu ở phần đầu; Instant cuối khoảng không có series đó. Cần kiểm tra service discovery, đổi nhãn, mất sample và biến đổi dữ liệu. **Không kết luận region tự hết lỗi** chỉ vì series biến mất.

### 10.4. Mốc đánh giá và bước query khác nhau

Range có thể căn mốc cuối theo step; Instant được truy vấn vào thời điểm hơi khác. Với một biểu thức nhạy theo cửa sổ như rate 1m, hai giá trị có thể khác dù filter giống nhau.

**Cách xử lý:** so đúng time, cửa sổ, step, labels, datasource, đồng bộ refresh và query expressions.

### 10.5. Stat lỗi do đơn vị hoặc transformations

Một ratio **0.05** phải được hiển thị là **5%** khi dùng đơn vị phần trăm theo thang 0–1. Nếu chọn đơn vị theo thang 0–100, panel có thể hiển thị 0.05%. Sai lệch này do **formatting**, không do Instant/Range.

## 11. Loki và Tempo có giống Prometheus không?

### 11.1. Metric query LogQL

Loki có thể trả **metric queries** được tính tại một thời điểm hoặc nhiều mốc, tùy API/query type và phiên bản Grafana. Ví dụ stream có labels **service_name** và **env**, log JSON có trường **level**:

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

- **Instant:** tốc độ **log error/giây** trong cửa sổ gần T.
- **Range:** chuỗi tốc độ log error/giây theo thời gian.
- Một request có thể tạo nhiều log hoặc không có log lỗi; không đồng nhất **log error rate** với **HTTP error rate**.

### 11.2. Log query trả các dòng log

~~~logql
{service_name="checkout", env="prod"}
| json
| level="error"
~~~

Khi cần xem log từ 10:15–10:20, phải truy vấn **khoảng chứa bản ghi**, lưu ý giới hạn số log, thứ tự sắp xếp và nhãn stream. Tập log có timestamps không đồng nghĩa với một Range query PromQL đánh giá instant vector mỗi step. Dùng chế độ log view/Explore phù hợp loại query của Loki.

### 11.3. TraceQL tìm trace trong khoảng thời gian

~~~traceql
{ resource.service.name = "checkout" && duration > 500ms }
~~~

Grafana có thể dùng time picker để giới hạn **traces tìm kiếm** trong Tempo. Điều này không mặc định là thuật toán evaluate-at-each-step của Prometheus query_range. Một số phiên bản Tempo có TraceQL metrics và các query type chuyên biệt; cần xác minh theo datasource và tính năng đang triển khai.

Dùng **Range Time series** từ Prometheus để tìm khoảng lỗi, sau đó mở **Loki** tại time range có spike và kiểm tra **Tempo traces** có trace ID phù hợp. Dữ liệu logs/traces cần được ingest và liên kết bằng nhãn, thời gian, trace ID thích hợp; Grafana không tự tạo tương quan nếu instrumentation thiếu.

## 12. Kịch bản điều tra: sự cố đã tự phục hồi

Giả sử checkout được deploy lúc **14:20**, lỗi tăng từ **14:23 đến 14:28**, hệ thống phục hồi lúc **14:35**. On-call mở dashboard lúc **14:45**.

| Tín hiệu | Instant ở 14:45 | Range 14:10–14:45 |
|---|---|---|
| Tỷ lệ 5xx rate 5m | Có thể gần như bình thường | Có thể thấy spike ngay sau deploy |
| Lưu lượng RPS | Cho mức gần cuối | Cho biết traffic có giảm cùng lúc lỗi không |
| p95 latency | Có thể phục hồi | Cho biết p95 có cùng tăng khi lỗi xảy ra |
| Region/version | Các nhãn tồn tại tại mốc cuối | Nhận diện vùng/phiên bản có dữ liệu lỗi trong sự cố |
| Mốc deploy | Không đủ ngữ cảnh lịch sử | Có thể đối chiếu thời điểm thay đổi với tín hiệu |

~~~mermaid
flowchart TD
    A["Alert lỗi 5xx"] --> B["Instant: hiện còn lỗi không?"]
    B --> C["Range: lỗi bắt đầu/kết thúc lúc nào?"]
    C --> D{"Có spike trong khoảng?"}
    D -->|Có| E["Khoanh thời gian, env, region, version"]
    D -->|Không| F["Kiểm tra range, step, freshness và query"]
    E --> G["Mở Loki logs và Tempo traces cùng khoảng"]
    G --> H["Đánh giá giả thuyết, thực hiện runbook"]
    F --> H
    H --> I["Kiểm chứng phục hồi bằng Instant và Range"]
~~~

Spike trùng mốc deploy là **tương quan thời gian**, chưa chứng minh deployment là nguyên nhân. Sau khi mở logs và traces, người trực cần kiểm tra mã lỗi, dependency, phiên bản và mức ảnh hưởng trước khi quyết định rollback theo quy trình.

## 13. Bài lab: cùng một expression, hai query mode

### 13.1. Điều kiện đầu vào

Chuẩn bị Grafana đã kết nối Prometheus, có quyền truy vấn. Nhiều lab có Prometheus scrape chính nó; dùng metric **up** để bài thực hành không phụ thuộc checkout.

Nếu không có job **prometheus**, chạy query **up** để xem jobs đang tồn tại và dùng đúng nhãn trong lab. Không giả định datasource tự có dữ liệu chỉ vì đã cấu hình trong Grafana.

### 13.2. Bước 1 — Instant

1. Mở **Explore** và chọn Prometheus datasource.
2. Chọn **Last 1h**.
3. Chạy:

~~~promql
up{job="prometheus"}
~~~

4. Chọn **Instant**.
5. Ghi giá trị, labels job/instance và thời điểm đánh giá.

Nếu trả **1**, Prometheus scrape target được chỉ định thành công ở sample dùng cho lần đánh giá. Nó **không** chứng minh target đã ổn định trong suốt một giờ hay ứng dụng checkout khỏe mạnh.

### 13.3. Bước 2 — Range

1. Giữ expression, datasource, time range.
2. Đổi query type sang **Range**.
3. Quan sát đồ thị theo thời gian; nếu target luôn scrape tốt, đường có thể bằng 1.
4. Nếu có đoạn **up=0** hoặc **No data**, kiểm tra sự khác nhau giữa scrape thất bại và thiếu series.
5. So giá trị ở các mốc với Instant tại end.

Không cần chủ động tạo sự cố. Việc đường đồ thị luôn bằng 1 vẫn đủ chứng minh **Range cho nhiều điểm**, Instant chỉ đánh giá **một mốc**.

### 13.4. Bước 3 — Đổi time range, step

- Đổi giữa **Last 15m** và **Last 24h**; quan sát số điểm và thời gian query.
- Thử **Max data points**, **Min interval** hoặc step nếu UI hỗ trợ.
- Ghi vì sao đường có thể mất chi tiết khi step tăng.
- Chọn một **khoảng tuyệt đối trong lịch sử** rồi chạy Instant; giải thích mốc end khác hiện tại.

Tránh cố tình query quá nhiều series với step cực nhỏ trên hệ thống dùng chung.

### 13.5. Bước 4 — Hai Stat và reducer

Tạo hai Stat:

- **Stat A:** Instant với expression **up{job="prometheus"}**.
- **Stat B:** Range, Reduce **Last** hoặc **Last non-null**.

Nếu target luôn có dữ liệu, cả hai có thể cùng bằng 1. Hãy ghi tình huống có thể khác nhau: mốc query lệch, mất telemetry, lựa chọn reducer hoặc transformations. **Không thay No data thành 0** để ép hai panel giống nhau.

### 13.6. Bước 5 — Nếu có demo checkout

Dùng metric request counter thực sự có trong lab. Gửi một đợt request **tới demo app trong lab**, ghi thời gian bắt đầu/kết thúc rồi:

1. Dùng Instant rate 5m để xem tốc độ ở mốc cuối.
2. Dùng Range cùng biểu thức để quan sát đợt tăng traffic.
3. Khi hết đợt request và cửa sổ 5 phút trôi qua, Instant có thể về gần 0 trong khi Range vẫn thấy đỉnh.
4. Đối chiếu chu kỳ scrape, số sample, query step và time range.

Không tạo traffic thử vào production khi chưa có quy trình được phép. Nếu lab chưa có metric hoặc app, ghi rõ **chưa kiểm chứng end-to-end**.

### 13.7. Mẫu ghi kết quả

| Bước | Mode | Khoảng dashboard | Nội dung cần giải thích |
|---|---|---|---|
| 1 | Instant | Last 1h | Giá trị ở end, không đại diện cả 1h |
| 2 | Range | Last 1h | Chuỗi các mốc và tình trạng target |
| 3 | Range | 15m, 24h | Khác biệt step/độ phân giải |
| 4 | Instant so với Range + Reduce | Cùng khoảng | Khi nào Last/Last non-null khác Instant |
| 5 | Instant và Range của rate() | 30m | Tốc độ tại end so với diễn biến load test |

**Đạt:** người học có thể nêu rõ **thời điểm đánh giá**, **cửa sổ sample đầu vào**, **step** và **câu hỏi panel đang trả lời**, kèm một kết quả thật từ Explore.

## 14. Lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Dùng Instant để hỏi “lỗi xảy ra từ bao giờ?” | Mất ngữ cảnh lịch sử | Chuyển Range, chọn khoảng phủ incident |
| Cho rằng Instant chỉ dùng một sample dù có rate(...[5m]) | Diễn giải sai | Phân biệt lần đánh giá với cửa sổ sample |
| Coi Range là toàn bộ raw samples | Không hiểu tác động của step | Kiểm tra expression và query_range |
| Dùng $__range cho mọi query rate/increase | Có thể tạo cửa sổ rolling rất dài | Chọn [5m] hoặc $__rate_interval theo mục đích |
| Step thưa, mất spike | Bỏ sót outage ngắn | Thu hẹp range, tăng độ phân giải phù hợp |
| Step quá dày, quá nhiều series | Query timeout hoặc gây tải backend | Aggregate, lọc nhãn, tăng step |
| Stat Last non-null hiện số cũ | Tưởng telemetry vẫn sống | Hiển thị freshness và trạng thái No data |
| Ratio 0.05 bị hiển thị 0.05% | Hiểu sai mức độ lỗi | Chọn đơn vị phần trăm đúng thang |
| Time picker ở lịch sử nhưng gọi Stat là hiện tại | Quyết định dựa trên thông tin cũ | Hiển thị rõ mốc end và time shift |
| So hai query có filter khác nhau | Kết luận sai về mode | Đồng bộ expression, datasource, variables và thời gian |
| Dùng cách hiểu PromQL cho log/trace query | Mất các bản ghi hoặc diễn giải sai | Chọn query type theo Loki/Tempo |
| No data bị chuyển thành 0 | Che mất pipeline lỗi | Phân biệt thiếu sample và zero traffic |

## 15. Bài tập

### Bài tập A — Chọn mode

Hãy chọn **Instant**, **Range** hoặc **phối hợp** và giải thích:

1. “Tỷ lệ lỗi 5 phút gần nhất đang là bao nhiêu?”
2. “Có outage ngắn nào trong ca trực vừa rồi không?”
3. “Region nào có request/s cao nhất lúc 11:00?”
4. “Độ trễ p95 tăng sau deploy rồi phục hồi lúc nào?”
5. “Rollback đã có hiệu quả và hiệu quả duy trì bao lâu?”

**Gợi ý:** câu 1, 3 phù hợp Instant tại mốc tham chiếu; 2, 4 cần Range; 5 cần kết hợp hiện trạng và diễn biến sau rollback.

### Bài tập B — Hai khoảng thời gian

Dashboard **Last 1h**, biểu thức **rate(http_requests_total[5m])**. Hãy trả lời:

1. Instant đánh giá lúc nào?
2. Cần sample thuộc cửa sổ nào?
3. Range step 1 phút đánh giá bao nhiêu lần nếu thời gian căn đúng hai đầu?
4. Range có tự động tính rate trong toàn bộ 1 giờ không?
5. Đổi dashboard thành Last 24h có tự đổi [5m] thành [24h] không?

**Gợi ý:** end là mốc Instant thường dùng; cửa sổ 5 phút trước end; Range 1 giờ step 1 phút có khoảng 61 mốc, mỗi mốc dùng cửa sổ 5 phút riêng. [5m] không tự đổi.

### Bài tập C — Stat No data, Range còn điểm cũ

Một Stat Range + Last non-null hiển thị 1, trong khi Instant **up{job="checkout"}** không có series. Liệt kê tối thiểu bốn giả thuyết: target mất mẫu, staleness, mốc đánh giá khác, query/filters khác, reducer lấy điểm cũ, backend hoặc datasource lỗi. Nêu cách kiểm tra từng giả thuyết trước khi đưa ra kết luận vận hành.

### Bài tập D — Tìm spike bị bỏ sót

Prometheus scrape mỗi 15 giây; lỗi chỉ tăng trong một phút lúc 10:02; dashboard Time series query Range có step 10 phút và biểu thức **rate(counter[5m])**.

Giải thích vì sao đồ thị có thể không thấy spike, tại sao giảm step có thể giúp, và vì sao giảm step vẫn không thể sửa một pipeline vốn không thu thập được dữ liệu.

### Bài tập E — Điều tra từ metric sang logs/traces

Range query cho thấy lỗi tăng lúc 14:24 nhưng on-call mở Loki ở khoảng 14:45–15:00 và không có log lỗi. Hãy nêu bước đúng: đổi time range bao phủ 14:24, đồng bộ service/env, truy vấn log theo nhãn thật, tìm trace_id và mở Tempo đúng khoảng; xác minh ingestion/sampling nếu không có dữ liệu.

## 16. Checklist trước khi lưu panel

- [ ] Câu hỏi cần **một mốc** hay **diễn biến nhiều mốc** đã rõ.
- [ ] Datasource, labels, variables, environment và quyền truy cập đúng.
- [ ] Với Prometheus, mode Instant/Range đã được phân biệt với kiểu instant/range vector.
- [ ] Start, end, step và cửa sổ **rate()/increase()** có ý nghĩa.
- [ ] Kiểm tra scrape interval và độ mới của mẫu; không nhầm No data với 0.
- [ ] Độ phân giải đủ phát hiện spike theo mục tiêu nhưng không gây query quá nặng.
- [ ] Stat dùng Instant hoặc Reduce được đặt tên đúng ngữ nghĩa.
- [ ] Nếu dùng Last non-null, có cảnh báo về khả năng số liệu cũ.
- [ ] Units, ngưỡng, legend, mô tả panel nhất quán với query.
- [ ] Không có panel override/time shift làm nhầm kết quả lịch sử với hiện tại.
- [ ] Loki logs và Tempo traces được điều tra đúng time range và query type riêng.
- [ ] Đã kiểm tra kết quả trong Explore/Query Inspector và giới hạn của nguồn dữ liệu.

## 17. Ghi nhớ

**Instant** trả lời: “Biểu thức cho kết quả gì **tại mốc T**?” **Range** trả lời: “Biểu thức ấy cho kết quả gì **qua nhiều mốc giữa start và end**?”. Cả hai đều có thể dùng hàm như **rate(counter[5m])** cần nhiều sample làm đầu vào; mode truy vấn và cửa sổ tính là hai khái niệm riêng.

Trong Grafana, Instant phù hợp với **trạng thái tại thời điểm tham chiếu**, Range phù hợp với **xu hướng và phân tích lịch sử**. Phối hợp cả hai giúp người trực vừa thấy mức ảnh hưởng hiện tại, vừa không bỏ qua một spike đã kết thúc. Chỉ số đáng tin khi người xem hiểu rõ time range, step, freshness, phép tính và giới hạn của datasource.
