# Phân biệt range query với bộ chọn range vector trong PromQL

Khi xem biểu đồ 24 giờ trong Grafana, bạn thấy biểu thức <code>rate(http_requests_total[5m])</code> chạy được dù bên trong chỉ có <code>[5m]</code>. Một đồng nghiệp đổi <code>[5m]</code> thành <code>[24h]</code> vì tưởng rằng phải khớp với khoảng thời gian dashboard. Kết quả biểu đồ trở nên mượt nhưng che khuất các đợt tăng tải ngắn. Trong một tình huống khác, người học đưa <code>http_requests_total[5m]</code> trực tiếp vào chế độ Graph và nhận lỗi dù nó là biểu thức PromQL hợp lệ.

Nguồn gốc của cả hai nhầm lẫn là hai loại **khoảng thời gian có vai trò hoàn toàn khác nhau**:

- **Range query**: một kiểu **yêu cầu thực thi** đối với Prometheus, ví dụ HTTP <code>/api/v1/query_range</code> với <code>start</code>, <code>end</code>, <code>step</code>. Nó yêu cầu **đánh giá một biểu thức nhiều lần** tại những thời điểm liên tiếp để dựng đồ thị.
- **Range vector selector**: một cú pháp **bên trong PromQL**, ví dụ <code>http_requests_total[5m]</code>. Ở **một thời điểm đánh giá**, nó lấy những mẫu lịch sử của từng series trong cửa sổ 5 phút trước thời điểm đó.

Trong chương **Thời gian truy vấn** của module **OBSERVABILITY_METRICS_PROMETHEUS**, bài này liên kết ngữ nghĩa thời gian với scrape interval, TSDB, truy vấn PromQL, Grafana, recording/alerting rules, độ trễ biểu đồ và chi phí đọc dữ liệu khi cardinality lớn.

## 1. Mục tiêu và câu trả lời ngắn nhất

Sau bài học, bạn có thể:

- Xác định một khoảng thời gian nằm ở **tầng API/biểu đồ** hay **tầng bộ chọn dữ liệu PromQL**.
- Đọc đúng các tham số <code>start</code>, <code>end</code>, <code>step</code> của range query và <code>[5m]</code> của range vector selector.
- Giải thích vì sao biểu thức <code>rate(metric[5m])</code> trả **instant vector**, nhưng HTTP range query của biểu thức ấy trả kết quả JSON kiểu **matrix**.
- Tính được dữ liệu nào nằm trong cửa sổ tại từng evaluation timestamp; hiểu quy tắc trái mở/phải đóng của Prometheus 3.x.
- Tránh nhầm <code>step</code> với <code>scrape_interval</code> hoặc <code>rate</code> window, và hiểu khi nào subquery <code>[30m:1m]</code> thực sự cần thiết.
- Chẩn đoán đường biểu đồ bị rỗng, bị mượt quá mức, xuất hiện điểm lạ sau restart hoặc truy vấn quá tốn tài nguyên.

**Một câu để nhớ:** <code>query_range</code> nói **“tính vào những thời điểm nào?”**; còn <code>[5m]</code> nói **“ở mỗi thời điểm đó, nhìn lại bao lâu?”**.

## 2. Bảng phân biệt nhanh ba khái niệm có chữ range

| Khái niệm | Viết ở đâu? | Điều khiển điều gì? | Kiểu kết quả liên quan |
|---|---|---|---|
| **Range query** | API <code>/api/v1/query_range</code>, chế độ Graph của Prometheus, truy vấn timeseries trong Grafana | Dải timestamp cần tính: <code>start → end</code>, độ phân giải <code>step</code> | API thường trả <code>resultType="matrix"</code> gồm nhiều cặp timestamp/value |
| **Range vector selector** | PromQL: <code>metric{...}[5m]</code> | Các **mẫu thô** trong cửa sổ thời gian trước một evaluation timestamp | **Range vector** trong hệ kiểu PromQL |
| **Subquery** | PromQL: <code>expr[30m:1m]</code> | Đánh giá một **biểu thức instant** lặp lại trong một khoảng bên trong PromQL | **Range vector** tạo từ các kết quả đánh giá con |

Ba mẫu sau khác nhau rõ rệt:

~~~promql
# A. Biểu thức instant vector; có thể dùng ở /query hoặc /query_range.
up{job="prometheus"}

# B. Bộ chọn range vector; có thể đọc bằng /query (instant query),
# nhưng không thể là biểu thức gốc của /query_range.
up{job="prometheus"}[5m]

# C. Hàm nhận range vector, trả instant vector;
# dùng được ở cả /query và /query_range.
avg_over_time(up{job="prometheus"}[5m])
~~~

**Đừng kết luận kiểu dữ liệu PromQL chỉ từ kiểu JSON của HTTP API.** Một HTTP range query có thể trả JSON <code>matrix</code> dù tại mỗi bước, biểu thức <code>up</code> được tính thành **instant vector**.

## 3. Trục thời gian: điều quan trọng nhất

Giả sử có counter <code>http_requests_total{job="api",instance="api-1"}</code>, được Prometheus scrape **mỗi phút**. Mẫu minh họa là:

| Timestamp (UTC) | Giá trị counter |
|---|---:|
| 12:00 | 100 |
| 12:01 | 112 |
| 12:02 | 124 |
| 12:03 | 136 |
| 12:04 | 148 |
| 12:05 | 160 |
| 12:06 | 172 |
| 12:07 | 184 |
| 12:08 | 196 |
| 12:09 | 208 |
| 12:10 | 220 |

Mỗi phút counter tăng 12, tức tốc độ thực trong ví dụ là khoảng **0,2 request/giây**.

~~~mermaid
flowchart TB
    A["Range query<br/>start=12:08, end=12:10, step=1m"] --> E1["Evaluate tại 12:08"]
    A --> E2["Evaluate tại 12:09"]
    A --> E3["Evaluate tại 12:10"]
    E1 --> W1["Selector [5m]<br/>(12:03, 12:08]"]
    E2 --> W2["Selector [5m]<br/>(12:04, 12:09]"]
    E3 --> W3["Selector [5m]<br/>(12:05, 12:10]"]
    W1 --> R1["rate() → 1 sample/series"]
    W2 --> R2["rate() → 1 sample/series"]
    W3 --> R3["rate() → 1 sample/series"]
    R1 --> G["Kết quả: các điểm biểu đồ<br/>tại 12:08, 12:09, 12:10"]
    R2 --> G
    R3 --> G
~~~

Ví dụ PromQL:

~~~promql
rate(http_requests_total{job="api",instance="api-1"}[5m])
~~~

Nếu gửi dưới dạng range query từ **12:08 đến 12:10, step 1 phút**, Prometheus tính biểu thức **ba lần**:

| Thời điểm đánh giá <code>t</code> | Cửa sổ của <code>[5m]</code> | Các timestamp mẫu nằm trong cửa sổ ở ví dụ này |
|---|---|---|
| 12:08 | <code>(12:03, 12:08]</code> | 12:04, 12:05, 12:06, 12:07, 12:08 |
| 12:09 | <code>(12:04, 12:09]</code> | 12:05, 12:06, 12:07, 12:08, 12:09 |
| 12:10 | <code>(12:05, 12:10]</code> | 12:06, 12:07, 12:08, 12:09, 12:10 |

Đây là **những cửa sổ trượt chồng lấp nhau**. Bộ chọn <code>[5m]</code> không đồng nghĩa với việc server trả một điểm **mỗi 5 phút**, và range query có <code>step=1m</code> không làm cửa sổ <code>[5m]</code> tự đổi thành 1 phút.

Ở ví dụ counter tuyến tính này, các lần đánh giá cho tốc độ xấp xỉ 0,2 request/giây. Trong hệ thống thật, <code>rate()</code> xử lý reset và ngoại suy ranh giới; kết quả có thể không bằng phép lấy chênh lệch hai giá trị cuối chia thời gian một cách đơn giản.

## 4. Range query: yêu cầu đánh giá lặp lại theo <code>start/end/step</code>

Range query là một **mode thực thi** trong Prometheus. HTTP API:

~~~http
GET /api/v1/query_range
POST /api/v1/query_range
~~~

Các tham số quan trọng:

| Tham số | Ý nghĩa | Ví dụ |
|---|---|---|
| <code>query</code> | Biểu thức PromQL cần tính tại mỗi timestamp | <code>rate(http_requests_total[5m])</code> |
| <code>start</code> | Timestamp bắt đầu, **được tính** nếu nằm trên lưới bước | <code>2026-12-06T12:00:00Z</code> |
| <code>end</code> | Timestamp kết thúc, **được tính** nếu nằm trên lưới bước | <code>2026-12-06T12:10:00Z</code> |
| <code>step</code> | Khoảng giữa hai evaluation timestamps liên tiếp | <code>60s</code> hoặc <code>60</code> |
| <code>timeout</code> | Ngân sách chạy request truy vấn, không phải scrape timeout | <code>30s</code> |
| <code>lookback_delta</code> | Thay lookback của instant selector trong request | Tùy cấu hình server và API |

Ví dụ minh họa gọi API; thay timestamps bằng khoảng có dữ liệu thực tế trên server:

~~~bash
curl -fsS --get 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=rate(http_requests_total{job="api"}[5m])' \
  --data-urlencode 'start=2026-12-06T12:00:00Z' \
  --data-urlencode 'end=2026-12-06T12:10:00Z' \
  --data-urlencode 'step=60s'
~~~

Ở dải 10 phút với step 1 phút, những thời điểm lý tưởng được tính là **12:00, 12:01, ..., 12:10**, tổng cộng **11 bước**. Nếu muốn chỉ quan sát từ 12:08, đổi <code>start</code> thành 12:08; **không** cần đổi <code>[5m]</code>.

Với <code>end-start</code> chia hết cho <code>step</code> và cả hai đầu khớp lưới bước, số lần đánh giá là:

~~~text
N = floor((end - start) / step) + 1
~~~

Nếu <code>end</code> không trùng mốc lưới bước, lần cuối nằm **trước hoặc bằng** <code>end</code>, không nhất thiết đúng tại <code>end</code>. Các timestamp evaluation độc lập với thời điểm scrape gốc: scrape mỗi 15 giây không bắt buộc query range cũng phải có <code>step=15s</code>.

### Range query chạy một biểu thức nhiều lần

Giả sử:

~~~promql
sum by (service) (rate(http_requests_total{job="api"}[5m]))
~~~

Ở mỗi bước <code>t</code> trong range query:

1. PromQL engine đánh giá bộ chọn <code>http_requests_total[5m]</code> tại thời điểm <code>t</code>.
2. <code>rate(...)</code> tạo giá trị tốc độ cho từng series hợp lệ ở thời điểm đó.
3. <code>sum by (service)</code> gộp những instant values theo service.
4. Engine lưu giá trị đầu ra tại timestamp của bước ấy trong kết quả.
5. Engine tiếp tục tới <code>t + step</code>.

**Bản thân PromQL không chứa <code>start/end/step</code> từ request.** Người gửi API/Grafana quyết định lịch đánh giá. Biểu thức y hệt có thể dùng cho đồ thị một giờ, một ngày hay một tuần — các cửa sổ <code>[5m]</code> bên trong vẫn dài 5 phút tại từng bước.

## 5. Range vector selector: lấy dữ liệu lịch sử tại **một** thời điểm

Một bộ chọn range vector có dạng:

~~~promql
http_requests_total{job="api",status="200"}[5m]
up{job="prometheus"}[10m]
node_memory_MemAvailable_bytes{job="node"}[1h]
~~~

Nó bắt đầu bằng một **instant vector selector** chọn series theo tên metric và labels, rồi thêm độ dài cửa sổ trong ngoặc vuông. Với biểu thức <code>metric[5m]</code> tại timestamp <code>t</code>, Prometheus lấy các mẫu raw nằm trong khoảng:

~~~text
(t - 5 phút, t]   ở Prometheus 3.x và tài liệu hiện hành
~~~

Tức là **mốc bên trái bị loại, bên phải được lấy** nếu đúng timestamp mẫu. Prometheus 3.0 đã thay đổi ngữ nghĩa ranh giới trái so với phiên bản cũ; khi so với những bài viết/ảnh chụp từ Prometheus 2.x, cần kiểm tra phiên bản trước khi diễn giải trường hợp đúng bằng ranh giới.

### Bộ chọn trả về **nhiều mẫu mỗi series**, không tự tính tốc độ

Nếu tại 12:10 ta yêu cầu:

~~~promql
http_requests_total{job="api",instance="api-1"}[5m]
~~~

Range vector có thể chứa một phần tử ứng với series <code>api-1</code>, và phần tử ấy mang các mẫu <code>(12:06,172)</code>, <code>(12:07,184)</code>, ..., <code>(12:10,220)</code>. Đây là **các mẫu nguyên gốc**, chưa chuyển thành một rate, average hay histogram quantile.

Những hàm như:

~~~promql
rate(http_requests_total[5m])
increase(http_requests_total[5m])
avg_over_time(node_memory_MemAvailable_bytes[1h])
max_over_time(node_memory_MemAvailable_bytes[1h])
count_over_time(up[5m])
~~~

nhận một **range vector** rồi tạo **instant vector** (một giá trị tại thời điểm đánh giá cho mỗi tập nhãn tương ứng, nếu dữ liệu đủ). Đó là cách phổ biến để biến cửa sổ dữ liệu thành một điểm cho biểu đồ.

### <code>[5m]</code> không phải một query lấy biểu đồ 5 phút

Sự khác nhau:

~~~promql
# A: trả raw samples 5 phút tại MỘT thời điểm t (range vector).
up{job="prometheus"}[5m]

# B: tính số mẫu hiện có trong 5 phút tại MỘT thời điểm t (instant vector).
count_over_time(up{job="prometheus"}[5m])

# C: expression instant vector, nhưng người gọi có thể range-query nó
# từ 00:00 đến 01:00 với step 1m để tạo 61 điểm.
count_over_time(up{job="prometheus"}[5m])
~~~

B và C **giống hệt biểu thức**, chỉ khác **mode** và tham số thực thi của người gọi. Một biểu thức như B hoàn toàn có thể chạy ở <code>/api/v1/query</code> và trả **một snapshot**, hoặc ở <code>/api/v1/query_range</code> và trả **chuỗi snapshots**.

## 6. Hai loại vector trong PromQL và kiểu kết quả HTTP API

PromQL có các kiểu dữ liệu gồm **instant vector**, **range vector**, **scalar** và **string**. Trong thực tế vận hành, instant/range vector là hai kiểu dễ nhầm nhất.

| Biểu thức | Kiểu biểu thức PromQL tại một <code>t</code> | Hợp lệ làm kết quả gốc của range query? |
|---|---|---|
| <code>up</code> | Instant vector | **Có** |
| <code>http_requests_total</code> | Instant vector | **Có** |
| <code>sum(rate(http_requests_total[5m]))</code> | Instant vector | **Có** |
| <code>avg_over_time(up[5m])</code> | Instant vector | **Có** |
| <code>up[5m]</code> | Range vector | **Không** |
| <code>rate(http_requests_total[5m])[1h:1m]</code> | Range vector (subquery) | **Không**, khi để một mình làm biểu thức gốc |
| <code>max_over_time(rate(http_requests_total[5m])[1h:1m])</code> | Instant vector | **Có** |
| <code>1 + 2</code> | Scalar | **Có** theo semantics range query hiện hành |

Tài liệu PromQL hiện hành quy định **range query chỉ nhận biểu thức gốc có kiểu scalar hoặc instant vector**. Vì vậy một câu lệnh:

~~~bash
# KHÔNG hợp lệ: expression gốc là range vector.
curl --get 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=up[5m]' \
  --data-urlencode 'start=2026-12-06T12:00:00Z' \
  --data-urlencode 'end=2026-12-06T12:10:00Z' \
  --data-urlencode 'step=60s'
~~~

có thể bị từ chối với lỗi kiểu dữ liệu. Sửa thành một expression trả instant vector:

~~~bash
# HỢP lệ: hàm nhận range vector, trả instant vector.
curl --get 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=count_over_time(up[5m])' \
  --data-urlencode 'start=2026-12-06T12:00:00Z' \
  --data-urlencode 'end=2026-12-06T12:10:00Z' \
  --data-urlencode 'step=60s'
~~~

### Vì sao API trả <code>matrix</code> mà biểu thức vẫn là instant vector?

Response của <code>/api/v1/query_range</code> thường có:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "matrix",
    "result": [
      {
        "metric": {"job": "prometheus", "instance": "localhost:9090"},
        "values": [
          [1796558400, "1"],
          [1796558460, "1"],
          [1796558520, "1"]
        ]
      }
    ]
  }
}
~~~

Đây là **JSON minh họa về hình dạng**, không phải log chạy thực tế; timestamp và series phải thay theo server của bạn. Trường <code>values</code> chứa **nhiều điểm** cho mỗi label set, nên API đóng gói kết quả thành <code>matrix</code>. Nhưng PromQL expression <code>up</code> vẫn là **instant vector ở mỗi lần đánh giá**.

Ngược lại, gọi <code>/api/v1/query?query=up%5B5m%5D</code> (instant query với biểu thức range vector) cũng có thể trả kiểu <code>matrix</code>, lần này bởi chính **biểu thức** chọn nhiều mẫu raw của một cửa sổ. Vì thế, từ <code>resultType="matrix"</code> **một mình** không thể suy ra người gọi đã dùng <code>/query_range</code> hay <code>metric[5m]</code>.

## 7. Một HTTP instant query vẫn có thể trả range vector

Endpoint:

~~~http
GET /api/v1/query?query=...&time=...
~~~

đánh giá **một lần** tại tham số <code>time</code>; nếu bỏ <code>time</code>, dùng thời điểm hiện tại của server. Nó không nhất thiết chỉ trả một sample nếu biểu thức gốc là range vector.

Hai request minh họa:

~~~bash
# Truy vấn một thời điểm; expression là instant vector.
curl -fsS --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="prometheus"}'

# Truy vấn một thời điểm; expression là range vector, được đóng gói
# thành các sample lịch sử, thường có resultType="matrix".
curl -fsS --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="prometheus"}[5m]'
~~~

Tại giao diện expression browser Prometheus, biểu thức trả range vector thường có thể được xem ở kiểu bảng/Console, **không graph trực tiếp như một biểu thức instant-vector**. Để graph số mẫu trong một cửa sổ, hoặc graph một rate, bọc selector trong hàm phù hợp như <code>count_over_time(...)</code> hoặc <code>rate(...)</code>.

**Sai lầm phổ biến:** “Instant query là lấy dữ liệu của một phút duy nhất.” Không chính xác. “Instant” nói về **số lần đánh giá biểu thức**; biểu thức bên trong vẫn có thể nhìn lại 5 phút, 1 giờ, hoặc sử dụng <code>offset</code> để đọc dữ liệu quá khứ.

## 8. <code>step</code>, <code>scrape_interval</code>, <code>[5m]</code> và <code>lookback_delta</code>

Đây là bốn thời lượng khác nhau:

| Khái niệm | Nơi thiết lập | Câu hỏi | Ví dụ |
|---|---|---|---|
| <code>scrape_interval</code> | Cấu hình scrape của Prometheus | Bao lâu Prometheus **thu một mẫu mới** từ target? | <code>15s</code> |
| <code>step</code> | HTTP range query hoặc chế độ biểu đồ | Bao lâu engine **đánh giá biểu thức lại** một lần? | <code>60s</code> |
| <code>[5m]</code> | Bộ chọn range vector trong PromQL | Mỗi lần đánh giá nhìn lại bao xa? | <code>5m</code> |
| <code>lookback_delta</code> | Cấu hình query/parameter API | Với **instant vector selector**, mẫu cũ gần nhất có thể cách <code>t</code> bao xa để được dùng? | Mặc định thường <code>5m</code> |

### Ví dụ: scrape 15s, biểu đồ bước 1m, rate window 5m

~~~yaml
global:
  scrape_interval: 15s
~~~

Grafana/HTTP query:

~~~text
query = rate(http_requests_total[5m])
start = 12:00
end   = 12:10
step  = 1m
~~~

Cách đọc:

- Prometheus **dự định** thu samples của target mỗi 15 giây; thực tế có thể lệch lịch hoặc thất bại.
- Engine tạo một điểm biểu đồ khoảng mỗi phút.
- Tại mỗi điểm ấy, hàm <code>rate</code> dùng những samples trong cửa sổ 5 phút vừa qua (khoảng 20 scrape thành công nếu scrape đều 15 giây).
- Những cửa sổ chồng lấp. Việc lấy một điểm/1m không giới hạn <code>rate</code> chỉ xem các samples đúng ở một phút đó.

**Không cần <code>step == scrape_interval</code>.** Chọn <code>step</code> nhỏ hơn scrape interval có thể tạo nhiều điểm tính từ **cùng mẫu thô**, làm đường biểu đồ có đoạn lặp giá trị; nó không tạo ra quan sát vật lý mới.

### Lookback có áp dụng cho range selector không?

Với bộ chọn **instant vector** như <code>up</code>, Prometheus có thể lấy sample gần nhất trước hoặc tại <code>t</code> trong khoảng lookback mặc định 5 phút, trừ khi series stale. Vì vậy <code>up</code> trong một range query có thể hiển thị giá trị từ một lần scrape trước, ngay cả khi evaluation timestamp không trùng timestamp sample.

Với bộ chọn **range vector** như <code>up[5m]</code>, động cơ chọn **các mẫu nằm trong chính cửa sổ 5 phút**; <code>lookback_delta</code> không phải một cửa sổ thứ hai cộng thêm ngoài <code>[5m]</code>. Hai phạm vi này không được cộng chồng thành “10 phút”.

Staleness markers, scrape lỗi và sample có timestamp từ exporter có thể làm một instant selector không còn trả series dù TSDB vẫn có lịch sử. Query rỗng không đồng nghĩa dữ liệu cũ bằng 0.

## 9. Counter: <code>rate()</code> dùng range vector, không dùng range query làm input

Để tính tốc độ request trong 5 phút:

~~~promql
rate(http_requests_total{service="checkout"}[5m])
~~~

Phần <code>[5m]</code> cung cấp mẫu thô cho <code>rate()</code>. Hàm tính tốc độ tăng trung bình trên giây, bù trừ reset của Counter và ngoại suy theo biên cửa sổ. Vì vậy, giá trị có thể không nguyên và có thể khác phép <code>(last - first) / 300</code>.

Để vẽ tốc độ ấy trong 6 giờ, **giữ nguyên expression** và dùng range query:

~~~text
query = rate(http_requests_total{service="checkout"}[5m])
start = 06:00
end   = 12:00
step  = 1m
~~~

Không phải đổi <code>[5m]</code> thành <code>[6h]</code>. Nếu đổi, câu hỏi sẽ biến từ **tốc độ gần đây theo cửa sổ 5 phút ở từng điểm** thành **tốc độ trung bình trên cửa sổ 6 giờ ở từng điểm**, mất khả năng nhìn các biến động ngắn hạn.

### Khi nào chọn <code>[1m]</code>, <code>[5m]</code>, <code>[30m]</code>?

| Cửa sổ rate | Ưu điểm | Rủi ro |
|---|---|---|
| <code>[1m]</code> | Nhạy với biến động nhanh | Nếu scrape 30–60 giây hoặc có gap, có thể không đủ samples; nhiễu cao |
| <code>[5m]</code> | Cân bằng tương đối giữa ổn định và khả năng phát hiện biến động | Vẫn bỏ bớt các spike rất ngắn |
| <code>[30m]</code> | Mượt, phù hợp xu hướng chậm | Che đỉnh ngắn, phát hiện thay đổi chậm |

Không có một độ dài đúng cho mọi job. Cân nhắc scrape interval, tỷ lệ scrape thất bại, độ biến động của Counter, yêu cầu SLO và tốc độ phản ứng của alert.

**Đừng nhầm:** <code>rate(metric[5m])</code> cần **ít nhất hai mẫu hợp lệ** trong cửa sổ để ước lượng tốc độ cho một series. Nếu vừa tạo target hoặc cửa sổ quá ngắn, query có thể rỗng dù <code>up=1</code>.

### Aggregation: luôn tính rate trước khi cộng Counter

Đúng:

~~~promql
sum by (service) (
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

Không đúng cú pháp thông thường:

~~~promql
# SAI: [5m] không được gắn trực tiếp vào kết quả sum(...)
rate(sum by (service) (http_requests_total)[5m])
~~~

Nếu muốn đưa một biểu thức instant vector vào range window, bạn cần cú pháp subquery <code>[5m:...]</code>; nhưng **về ngữ nghĩa Counter**, cần <code>rate()</code> trên từng series **trước** khi <code>sum()</code> để nhận diện reset của từng instance. Gộp Counter rồi mới tính tốc độ có thể tạo spike giả khi một pod restart.

## 10. Gauge: <code>avg_over_time</code> và <code>max_over_time</code> cũng là window nội bộ

Với Gauge như <code>process_resident_memory_bytes</code>:

~~~promql
# Giá trị quan sát tại mỗi evaluation timestamp.
process_resident_memory_bytes{job="api"}

# Trung bình các mẫu thô trong 15 phút gần nhất tại mỗi t.
avg_over_time(process_resident_memory_bytes{job="api"}[15m])

# Mẫu lớn nhất trong 15 phút gần nhất tại mỗi t.
max_over_time(process_resident_memory_bytes{job="api"}[15m])
~~~

Khi chạy <code>avg_over_time(metric[15m])</code> dưới một range query 24 giờ, bạn nhận **đường trung bình trượt 15 phút** trên 24 giờ. Nó **không** có nghĩa một giá trị trung bình của cả 24 giờ, cũng không phải API tự biến mọi điểm thành trung bình 24 giờ.

Để tính một giá trị trung bình trong **chính 24 giờ** tại thời điểm kết thúc:

~~~promql
avg_over_time(process_resident_memory_bytes{job="api"}[24h])
~~~

Gửi biểu thức này qua **instant query tại thời điểm kết thúc mong muốn**, không cần dựng range query 24 giờ nếu chỉ muốn một snapshot. Việc tính trung bình ở đây dựa trên các mẫu quan sát; nếu scrape không đều, <code>avg_over_time</code> không tự trở thành trung bình theo trọng số thời gian thực. Tập dữ liệu và ý nghĩa thống kê cần được xem xét.

Đừng áp dụng <code>rate()</code> cho Gauge chỉ vì muốn đồ thị “dao động theo phút”; <code>rate</code> dành cho Counter. Nếu thật sự muốn xu hướng biến thiên của Gauge, chọn hàm thích hợp như <code>deriv()</code> và giải thích đơn vị là biến thiên trên giây.

## 11. Subquery: một range **bên trong** PromQL, nhưng khác range selector

Subquery dùng cú pháp:

~~~text
<instant_vector_expression>[<range>:<resolution>]
~~~

Ví dụ:

~~~promql
rate(http_requests_total{job="api"}[5m])[30m:1m]
~~~

Đây là **subquery**: ở mỗi điểm đánh giá ngoài cùng <code>t</code>, nó đánh giá biểu thức instant-vector <code>rate(...[5m])</code> trên 30 phút trước <code>t</code>, với resolution 1 phút, rồi trả **range vector các kết quả rate**.

Vì subquery trả range vector, cần một hàm phù hợp bọc ngoài để có biểu thức cuối cùng có kiểu instant vector:

~~~promql
# Độ cao lớn nhất của rate 5m trong 30 phút gần nhất.
max_over_time(
  rate(http_requests_total{job="api"}[5m])[30m:1m]
)

# Trung bình những giá trị rate 5m được lấy mẫu mỗi phút,
# trong 1 giờ gần nhất.
avg_over_time(
  rate(http_requests_total{job="api"}[5m])[1h:1m]
)
~~~

Phân biệt:

| Cú pháp | Thực hiện gì? |
|---|---|
| <code>metric[5m]</code> | Lấy **raw samples** trong 5 phút |
| <code>rate(metric[5m])</code> | Tính một **instant rate** tại <code>t</code> |
| <code>rate(metric[5m])[30m:1m]</code> | Đánh giá rate nhiều lần trong **subquery** 30 phút, mỗi 1 phút |
| <code>max_over_time(rate(metric[5m])[30m:1m])</code> | Lấy mức rate cao nhất trong các giá trị của subquery |
| HTTP <code>query_range</code> của biểu thức cuối | Đánh giá **toàn bộ** biểu thức cuối nhiều lần trên dải ngoài |

Nếu bỏ resolution trong <code>[30m:]</code>, Prometheus dùng evaluation interval mặc định của subquery theo cấu hình/engine, **không mặc định bằng <code>step</code> của HTTP range query**. Cần ghi resolution rõ khi ý nghĩa phân tích hoặc chi phí query phụ thuộc vào nó.

**Subquery không phải công cụ mặc định để vẽ đồ thị.** Phần lớn biểu đồ chỉ cần query range trên một instant-vector expression như <code>rate(metric[5m])</code>. Dùng subquery khi cần áp dụng **một phép tổng hợp theo thời gian lên kết quả của một biểu thức** (ví dụ lấy max của rate trong 1 giờ), không phải để thay thế <code>query_range</code>.

## 12. <code>offset</code> và <code>@</code>: thay vị trí thời gian bên trong biểu thức

Range query quyết định những mốc đánh giá ngoài cùng, nhưng PromQL còn có cách dịch hoặc cố định thời gian của selector:

~~~promql
# Tốc độ của cửa sổ 5 phút tại mỗi t.
rate(http_requests_total{job="api"}[5m])

# Tốc độ 5 phút, nhưng nhìn lại một tuần so với mỗi t.
rate(http_requests_total{job="api"}[5m] offset 1w)

# Chọn cửa sổ 5 phút kết thúc ở một timestamp Unix cố định.
rate(http_requests_total{job="api"}[5m] @ 1609746000)
~~~

Trong range query:

- Biểu thức **không có modifier** vẫn thay đổi thời điểm cửa sổ khi <code>t</code> tiến lên.
- <code>offset 1w</code> làm cửa sổ **lùi 1 tuần** tương đối so với từng thời điểm đánh giá; **không** chuyển mốc thời gian của điểm kết quả ra trước một tuần.
- <code>@ 1609746000</code> cố định thời điểm chọn mẫu. Khi dùng trong range query, phần selector được cố định ấy có thể trả cùng một giá trị ở nhiều bước ngoài, nếu không có phần khác của biểu thức phụ thuộc <code>t</code>.

Ví dụ:

~~~promql
# So tốc độ hiện tại với cùng thời điểm tuần trước.
sum by (service) (rate(http_requests_total[5m]))
-
sum by (service) (rate(http_requests_total[5m] offset 1w))
~~~

Đây là hiệu số **số request/giây**, không phải tỷ lệ phần trăm. Phải bảo đảm labels sau aggregation khớp để phép trừ vector thành công; nếu một phía thiếu series, có thể không có kết quả cho nhãn đó.

Không dùng <code>offset</code> một cách mù quáng để “chỉnh timezone”: timestamp lưu/đánh giá Prometheus dựa trên thời gian thực (Unix/UTC), còn timezone hiển thị thường do Grafana/browser quyết định.

## 13. Grafana: Dashboard time range không phải <code>[5m]</code>

Trong Grafana có ít nhất ba khái niệm cần phân biệt:

| Thành phần | Chức năng | Cách hiểu |
|---|---|---|
| **Time picker**: Last 6h, Last 24h, custom range | Quyết định <code>start/end</code> của panel | **Bao xa cần vẽ?** |
| **Query step / resolution** do Grafana tính | Quyết định mật độ điểm, liên quan Max data points/Min step/Min interval | **Cứ bao lâu chấm một điểm?** |
| **PromQL range selector**: <code>[5m]</code> | Quyết định cửa sổ cho <code>rate</code>, <code>avg_over_time</code>... | **Ở mỗi điểm dùng bao nhiêu phút dữ liệu?** |

Grafana có những biến template hữu ích:

~~~promql
# Chỉ chạy đúng khi Grafana nội suy $__rate_interval;
# KHÔNG phải biến PromQL chuẩn trong expression browser.
sum by (service) (
  rate(http_requests_total{job="api"}[$__rate_interval])
)

# Ví dụ dùng thời lượng khoảng hiển thị cho một thống kê đơn lẻ;
# phụ thuộc cấu hình panel và nơi biến được nội suy.
increase(http_requests_total{job="api"}[$__range])
~~~

<code>$__rate_interval</code> do Grafana tính nhằm chọn cửa sổ rate đủ dài so với scrape interval/độ phân giải; điều này giúp tránh thiếu mẫu khi zoom hoặc thay step. <code>$__range</code> biểu diễn phạm vi time picker, phù hợp cho một **tổng trong toàn thời gian hiển thị** khi đó là điều bạn thật sự muốn.

**Chú ý:** dùng <code>rate(metric[$__range])</code> trên panel timeseries có thể khiến mỗi điểm là trung bình của **gần toàn bộ khoảng hiển thị**, tạo một đường mượt thái quá. Dùng <code>$__rate_interval</code> cho rate panel thường phù hợp hơn, nhưng phải điều chỉnh theo scrape interval thực tế và mục tiêu SLO.

Không coi mọi tùy chọn Min interval/Min step của Grafana là cùng một flag Prometheus; đây là các điều khiển phía datasource/panel, cách tính cụ thể có thể thay đổi giữa phiên bản plugin/datasource.

## 14. Lab A: quan sát sự khác biệt bằng một Prometheus đang chạy

Bài thực hành giả định có Prometheus tại <code>http://localhost:9090</code>, đã cấu hình tự scrape với nhãn <code>job="prometheus"</code>. Nếu chưa có, bạn có thể dùng bất kỳ job khỏe mạnh nào của chính môi trường và thay label trong ví dụ.

### Bước 1 — Kiểm tra có dữ liệu

~~~bash
curl -fsS 'http://localhost:9090/-/ready'

curl -fsS --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="prometheus"}'
~~~

Với target đang được scrape, bạn thường thấy <code>resultType: "vector"</code> và mỗi instance có một sample 0 hoặc 1. Nếu không thấy, xác nhận job name, trạng thái target, địa chỉ Prometheus và nhãn.

### Bước 2 — Một instant query với range vector selector

~~~bash
curl -fsS --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="prometheus"}[5m]'
~~~

Quan sát <code>resultType: "matrix"</code> và các cặp timestamp/value thô trong 5 phút (nếu có dữ liệu). Đây **không phải HTTP range query**, bởi request đi tới <code>/api/v1/query</code>, không phải <code>/query_range</code>.

### Bước 3 — Đổi expression thành instant vector

~~~bash
curl -fsS --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=count_over_time(up{job="prometheus"}[5m])'
~~~

Kết quả là **instant vector** với số samples <code>up</code> trong 5 phút vừa qua. Giả sử scrape interval 15 giây và không mất mẫu, số này khoảng 20 (số chính xác phụ thuộc thời điểm đánh giá và quy tắc cửa sổ). Nó **không** phải số lần dịch vụ đã khỏe; để đo thành công cần xem giá trị <code>up</code> hoặc dùng <code>avg_over_time(up[5m])</code> trên các samples đã có.

### Bước 4 — Graph trên 30 phút, vẫn giữ <code>[5m]</code>

Thay các timestamp bằng khoảng **30 phút thực sự có dữ liệu trên Prometheus của bạn**. Ví dụ API:

~~~bash
curl -fsS --get 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=count_over_time(up{job="prometheus"}[5m])' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T00:30:00Z' \
  --data-urlencode 'step=60s'
~~~

Kỳ vọng:

- API trả dạng <code>resultType="matrix"</code> (kể cả khi expression con có kiểu instant vector).
- Với đủ dữ liệu, bạn nhận **31 evaluation timestamps** từ 00:00 đến 00:30 theo step 60 giây.
- Tại mỗi timestamp, <code>count_over_time(up[5m])</code> đếm mẫu trong **5 phút gần timestamp đó**, không đếm tất cả samples trong 30 phút của biểu đồ.
- Nếu time range được chọn trước thời điểm Prometheus bắt đầu lưu dữ liệu, một số hoặc toàn bộ bước có thể không có series. Đây không phải lỗi cú pháp.

Thử đổi duy nhất <code>step=60s</code> thành <code>step=120s</code>; số **evaluation points** thay đổi, nhưng cửa sổ nội bộ vẫn **5 phút**. Tiếp theo giữ step 60s và đổi <code>[5m]</code> thành <code>[10m]</code>; lần này cửa sổ nội bộ rộng hơn, còn **số timestamps biểu đồ** không đổi.

### Bước 5 — Tái hiện lỗi kiểu biểu thức

~~~bash
# Đây là yêu cầu cố ý không hợp lệ, để quan sát lỗi kiểu dữ liệu.
curl -i --get 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="prometheus"}[5m]' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T00:30:00Z' \
  --data-urlencode 'step=60s'
~~~

Lỗi dự kiến: range query không chấp nhận biểu thức gốc có kiểu **range vector**. Sửa bằng cách đưa <code>[5m]</code> vào hàm như <code>avg_over_time</code>, <code>count_over_time</code> hoặc <code>rate</code> phù hợp với kiểu metric và câu hỏi.

## 15. Lab B: quan sát cửa sổ rate với counter thật

Để lab có dữ liệu, thay <code>http_requests_total</code> bằng một Counter **thực sự tồn tại trong Prometheus của bạn**, chẳng hạn Counter từ ứng dụng Java/Spring Boot hoặc exporter được instrument đúng cách:

~~~promql
rate(http_requests_total{job="api"}[5m])
increase(http_requests_total{job="api"}[5m])
sum by (service) (rate(http_requests_total{job="api"}[5m]))
~~~

Nếu muốn so sánh hai cửa sổ khác nhau cùng lúc:

~~~promql
# Nhạy hơn với tăng/giảm tải ngắn hạn.
sum by (service) (rate(http_requests_total{job="api"}[5m]))

# Mượt hơn nhưng có độ trễ phản ứng với biến động.
sum by (service) (rate(http_requests_total{job="api"}[30m]))
~~~

Trong Grafana, tạo hai panel hoặc hai expression với **cùng start/end/step** rồi so hình dạng. Không sửa đồng thời <code>step</code>, <code>job</code> và cửa sổ rate; nếu đổi nhiều biến, không thể quy khác biệt cho <code>[5m]</code>.

### Tự tạo bảng đánh giá trên giấy

Cho Counter tăng đều 12 mỗi phút trong bảng mục 3, tại <code>t = 12:10</code>:

~~~text
query_range step = 60s  → một điểm tại t=12:10 (và các t khác)
metric[5m] tại t=12:10 → raw samples ở 12:06..12:10
rate(metric[5m])       → một instant rate gần 0.2/s
query_range output     → kết hợp rate của nhiều evaluation timestamps
~~~

Nếu một instance restart tại 12:08 và Counter reset về 0, <code>rate()</code> được thiết kế để xử lý reset. Lấy chênh lệch raw first/last hoặc cộng Counter từ nhiều instance rồi tính rate sẽ dễ cho kết luận sai. Hãy so theo labels <code>instance</code> trước khi tổng hợp.

## 16. Những lỗi thực tế và cách chẩn đoán

| Triệu chứng | Thường do | Hướng kiểm tra |
|---|---|---|
| <code>metric[5m]</code> xem bảng được nhưng Graph báo lỗi | Range vector không hợp lệ làm root của range query | Dùng <code>rate/avg_over_time/count_over_time(...)</code> |
| Chọn dashboard “Last 7d” làm biểu đồ rất mượt | Dùng <code>rate(metric[7d])</code> nhầm dashboard range với rate window | Giữ cửa sổ rate phù hợp như <code>[5m]</code> |
| Biểu đồ có nhiều điểm trùng giá trị | <code>step</code> nhỏ hơn scrape interval, thiếu mẫu mới ở giữa | Kiểm tra scrape interval, step và raw timestamps |
| <code>rate(metric[1m])</code> đôi lúc rỗng | Cửa sổ có ít hơn hai samples hoặc scrape lỗi | Dùng cửa sổ dài hơn có căn cứ, kiểm tra <code>up</code> |
| <code>up</code> có nhưng <code>up[5m]</code> chứa ít samples | Một số scrape bị fail, vừa bật target, hoặc khoảng chưa đủ dài | Kiểm tra <code>scrape_samples_scraped</code>, Targets, timestamp |
| Query range toàn dữ liệu quá khứ trả rỗng | Đã hết retention, sai start/end/timezone, sai nhãn | Kiểm tra TSDB retention, UTC và query instant ở mốc tương ứng |
| <code>avg_over_time(metric[5m])</code> rỗng | Không có mẫu trong cửa sổ, series stale hoặc selector không match | Kiểm tra raw selector, metrics path và nhãn |
| Query <code>rate()</code> bị spike sau pod restart | Counter bị tổng hợp trước rate hoặc dùng Gauge như Counter | Tính rate per-series trước aggregation và kiểm tra reset |
| Panel Grafana khác expression browser | Step, datasource, nhãn, timezone, template variables hoặc query mode khác | Xem request thực <code>query_range</code>, output và dashboard resolution |
| Graph kéo 90 ngày rất chậm | Dải dài, step quá nhỏ, range selector/subquery rộng, series nhiều | Giảm series, tăng step có căn cứ, recording rules |
| Mất series nhưng đường có điểm cũ | Staleness/lookback, cửa sổ vẫn chứa samples lịch sử | Kiểm tra <code>up</code>, <code>absent</code>, thời điểm scrape và dữ liệu TSDB |

**Đừng chuyển mọi “không có data” thành 0.** Đặc biệt, bộ chọn range có thể hoàn toàn không có mẫu do target chưa từng xuất metric hoặc bị drop; một giá trị “0” mô tả một tình trạng khác. Trong alerting, cần điều kiện vắng mặt và tình trạng scrape riêng.

## 17. Hiệu năng: dải dài, bước dày, cửa sổ rộng, nhiều nhãn

Chi phí truy vấn phụ thuộc nhiều yếu tố, đặc biệt:

- **Số evaluation timestamps** của range query, tăng khi dải dài hơn hoặc <code>step</code> nhỏ hơn.
- **Số series** mà selector match, tăng mạnh khi bộ lọc nhãn quá rộng/cardinality cao.
- **Số raw samples trong mỗi cửa sổ**, tăng khi <code>[range]</code> rộng hơn hoặc scrape interval ngắn hơn.
- **Số tầng subquery/aggregation** và khả năng tái sử dụng các cửa sổ chồng lấp.
- **Thời gian lưu trữ và nơi thực thi** (Prometheus local TSDB, remote read, hệ thống truy vấn nhiều backend), giới hạn samples/timeout.

Ước lượng sơ bộ cho một biểu đồ:

~~~text
số bước ≈ floor((end-start)/step) + 1

số samples thô/cửa sổ/series ≈ range_selector / scrape_interval
    nếu scrape đều, không có missing samples
~~~

Hai phép tính chỉ dùng để **ước lượng tải**. Engine có thể tái sử dụng dữ liệu giữa các cửa sổ chồng lấp, thực hiện tối ưu hóa và cắt bớt series/staleness; không lấy tích của hai con số trên làm “số lần đọc đĩa chính xác”.

### Chiến lược giảm chi phí

1. Đặt label selector có phạm vi rõ: <code>job</code>, <code>service</code>, <code>environment</code> và nhãn phù hợp.
2. Dùng <code>sum by(...)</code>/<code>without(...)</code> có ý thức để giảm số series đầu ra, nhưng nhớ rằng aggregation vẫn phải đọc các series đầu vào.
3. Không đặt <code>step=1s</code> cho 30 ngày nếu mục tiêu chỉ cần đường xu hướng trên màn hình vài trăm pixel.
4. Không dùng <code>[24h]</code> cho mọi <code>rate()</code> chỉ vì đang xem 24h; chọn window theo câu hỏi và tần suất scrape.
5. Giảm subquery lồng nhau không cần thiết; cân nhắc recording rule cho expression thường dùng, tốn kém.
6. Kiểm tra Query/Stats (nếu phiên bản hỗ trợ), logs truy vấn và các giới hạn Prometheus, nhất là khi nhiều người cùng chạy dashboard.
7. Quản lý cardinality **từ instrumentation và relabeling**, không kỳ vọng tăng step luôn giải quyết chi phí series quá cao.

Recording rule tạo các series đã tính sẵn mỗi <code>evaluation_interval</code>; range query của recording series có thể nhẹ hơn khi biểu thức gốc rất đắt. Đổi lại, recording rule thêm chi phí ingest/storage và giảm khả năng đổi aggregation tuỳ ý sau khi đã bỏ một số labels.

## 18. Recording rules và alerting rules: không chạy HTTP range query

Rule evaluation của Prometheus đánh giá biểu thức **tại từng thời điểm đánh giá của rule group**. Vì thế, một alert:

~~~yaml
groups:
  - name: api-alerts
    interval: 30s
    rules:
      - alert: ApiErrorRatioHigh
        expr: |
          sum by (service) (
            rate(http_requests_total{job="api",status=~"5.."}[5m])
          )
          /
          clamp_min(
            sum by (service) (
              rate(http_requests_total{job="api"}[5m])
            ),
            0.000001
          ) > 0.05
        for: 10m
~~~

Có **ba thời lượng khác nhau**:

- <code>interval: 30s</code>: cứ khoảng 30 giây rule group được đánh giá một lần.
- <code>[5m]</code>: ở **mỗi lần đánh giá**, <code>rate()</code> nhìn lại 5 phút samples.
- <code>for: 10m</code>: điều kiện alert phải tồn tại liên tục đủ lâu theo semantics alerting; đây **không** phải rate window và cũng không phải HTTP query range.

Đối với alert thực, hãy kiểm tra tình huống mẫu vắng mặt, traffic quá thấp và scrape health; <code>clamp_min</code> tránh mẫu chia gần 0 khi vẫn có series, nhưng không làm series vắng mặt xuất hiện. Tỷ lệ lỗi 5% chỉ là **ngưỡng minh họa**, phải được thống nhất theo SLO.

Tương tự, recording rule:

~~~yaml
groups:
  - name: api-recording
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{job="api"}[5m])
          )
~~~

ghi một giá trị đã tính sẵn tại từng evaluation timestamp. Khi vẽ recording series trong Grafana với range query, engine đọc series đã ghi và tính theo <code>step</code> của biểu đồ; không cần tính lại toàn bộ truy vấn <code>rate</code> từ raw Counter mỗi lần xem.

## 19. Bài tập tự đánh giá có đáp án

### Bài 1 — Đọc hai phạm vi

Query range <code>start=12:00</code>, <code>end=12:10</code>, <code>step=2m</code> và biểu thức <code>rate(requests_total[5m])</code>. Có bao nhiêu lần đánh giá và mỗi lần nhìn lại bao lâu?

**Đáp án:** sáu lần tại 12:00, 12:02, 12:04, 12:06, 12:08, 12:10; mỗi lần dùng **5 phút raw samples** trước mốc đó.

### Bài 2 — Vì sao <code>metric[5m]</code> không graph trực tiếp?

**Đáp án:** đây là biểu thức **range vector**, trong khi HTTP range query cần expression gốc kiểu scalar hoặc instant vector. Dùng một hàm biến range vector thành instant vector (chẳng hạn <code>rate</code> cho Counter, <code>avg_over_time</code> cho Gauge), rồi mới graph.

### Bài 3 — Thấy JSON matrix có chắc là range query?

**Đáp án:** không. Instant query <code>/api/v1/query</code> có thể trả <code>matrix</code> nếu expression gốc là <code>metric[5m]</code>. Để biết mode thực thi, phải xem **endpoint và parameters**, không chỉ <code>resultType</code>.

### Bài 4 — Step 10 giây với scrape interval 30 giây

**Đáp án:** Prometheus đánh giá biểu thức thường xuyên hơn tần suất thu mẫu. Nó không tạo samples mới giữa hai lần scrape; với instant selector, nhiều evaluation timestamps có thể cùng dùng một sample gần nhất trong lookback.

### Bài 5 — Selector 5 phút ở 12:10

Giả sử Prometheus 3.x có samples đúng 12:05, 12:06, 12:07, 12:08, 12:09, 12:10. <code>metric[5m]</code> tại 12:10 lấy mốc nào?

**Đáp án:** 12:06, 12:07, 12:08, 12:09, 12:10; **không** lấy 12:05 vì cửa sổ trái mở phải đóng <code>(12:05, 12:10]</code>.

### Bài 6 — Dashboard xem 24 giờ, nên rate window cũng 24 giờ?

**Đáp án:** không nhất thiết. Dashboard range quyết định **bao xa vẽ**, còn rate window quyết định **độ nhạy/mượt của từng điểm**. Với scrape 15 giây, một window vài phút thường là điểm khởi đầu hợp lý để quan sát traffic thay đổi nhanh, sau đó điều chỉnh theo yêu cầu thật.

### Bài 7 — <code>rate(sum(counter)[5m])</code> có đúng không?

**Đáp án:** không đúng cú pháp cho range selector gắn vào aggregation. Kể cả khi viết lại thành subquery, với Counter nên tính <code>rate</code> từng instance trước rồi <code>sum</code> để xử lý reset chính xác.

### Bài 8 — Subquery để làm gì?

**Đáp án:** dùng khi cần đánh giá một instant-vector expression nhiều lần **bên trong PromQL**, như lấy giá trị lớn nhất của rate 5 phút trong 1 giờ:

~~~promql
max_over_time(rate(http_requests_total[5m])[1h:1m])
~~~

Biểu thức cuối cùng là instant vector và có thể đưa vào query range bên ngoài nếu muốn graph giá trị max-trượt qua thời gian.

### Bài 9 — Query không có samples là 0?

**Đáp án:** không. Có thể do target chưa tồn tại, nhãn không match, dữ liệu stale hoặc cửa sổ không có samples. Cần phân biệt empty/absent với số 0 thật, đặc biệt khi xây alert.

### Bài 10 — Alert <code>for: 10m</code> và <code>rate(...[5m])</code>

**Đáp án:** <code>[5m]</code> là cửa sổ tính tốc độ tại từng lần rule evaluation; <code>for: 10m</code> là điều kiện về thời gian duy trì trạng thái alert, **không** làm rate nhìn lại 10 phút và cũng không chạy API <code>query_range</code>.

## 20. Checklist vận hành và tài liệu tham khảo chính thức

Trước khi kết luận một biểu đồ/alert sai vì “range”:

| Cần xác minh | Câu hỏi thực tế |
|---|---|
| Endpoint | Đang gọi <code>/query</code> hay <code>/query_range</code>? |
| Kiểu biểu thức | Root là instant vector/scalar hay range vector? |
| Query time range | <code>start/end</code> có chứa dữ liệu và đúng timezone? |
| Step | Có quá nhỏ/quá lớn so với độ phân giải cần nhìn? |
| Selector window | <code>[5m]</code> có đủ raw samples và phù hợp câu hỏi? |
| Scrape interval | Mẫu thực tế xuất hiện cách nhau bao lâu, có missing scrape? |
| Lookback/staleness | Instant selector có còn lấy được mẫu hợp lệ? |
| Counter semantics | Đã <code>rate</code> trước khi <code>sum</code>, có restart/reset? |
| Subquery | Có thật sự cần; resolution và chi phí đã được kiểm soát? |
| Cardinality/TSDB | Query match bao nhiêu series, có quá tải hoặc hết retention? |
| Alerting | Rule evaluation interval, <code>[window]</code> và <code>for</code> đã được phân biệt? |

Tài liệu chính thức:

- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): kiểu dữ liệu PromQL, instant/range vector selector, quy tắc cửa sổ, <code>offset</code>, <code>@</code>, subqueries, staleness.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): <code>/api/v1/query</code> và <code>/api/v1/query_range</code>, các tham số start/end/step và kết quả vector/matrix.
- [Prometheus — Query examples](https://prometheus.io/docs/prometheus/latest/querying/examples/): ví dụ raw range selector không thể graph trực tiếp và cú pháp subquery.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): <code>rate</code>, <code>increase</code>, <code>avg_over_time</code>, <code>max_over_time</code>, <code>count_over_time</code>, <code>histogram_quantile</code>.
- [Prometheus — 3.0 Migration Guide](https://prometheus.io/docs/prometheus/latest/migration/): thay đổi quan trọng về ranh giới trái mở của range selector/lookback kể từ Prometheus 3.0.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): chạy biểu thức theo lịch rule evaluation và cách lưu series đã tổng hợp.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): query type, resolution và biến rate interval khi dùng Prometheus datasource.

**Kết luận:** **range query** là yêu cầu **đánh giá biểu thức từ <code>start</code> đến <code>end</code>, cách nhau <code>step</code>**. **Range vector selector** là cú pháp **lấy các raw samples trong <code>[window]</code> tính lùi từ mỗi evaluation timestamp**. Chúng kết hợp để tạo đường biểu đồ trượt thời gian, nhưng không thay thế nhau. Khi cần phân tích kết quả của một biểu thức qua nhiều thời điểm **bên trong PromQL**, dùng **subquery**. Phân biệt ba lớp này giúp đọc PromQL đúng, thiết kế rate/alert chính xác, tránh truy vấn TSDB quá nặng và không làm mất các đỉnh tín hiệu quan trọng trên Grafana.
