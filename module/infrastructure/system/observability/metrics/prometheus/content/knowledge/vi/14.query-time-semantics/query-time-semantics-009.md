# Quan hệ giữa chu kỳ scrape, cửa sổ hàm và độ phân giải biểu đồ

## 1. Vì sao một metric có dữ liệu nhưng biểu đồ vẫn rỗng hoặc giật cục?

Bạn đã xác minh target Prometheus ở trạng thái **UP**, endpoint `/metrics` có Counter, nhưng dashboard Grafana vẽ `rate(http_requests_total[30s])` thành các khoảng trống. Đổi truy vấn sang `rate(http_requests_total[5m])` thì biểu đồ xuất hiện nhưng một đỉnh traffic ngắn không còn sắc nét. Thêm nữa, khi kéo biểu đồ từ 15 phút ra 24 giờ, đường có vẻ mượt hơn dù cấu hình scrape của Prometheus không thay đổi.

Điều này không nhất thiết là lỗi Prometheus. Có **ba nhịp thời gian độc lập** cần hiểu:

1. **Scrape interval (`S`):** Prometheus lấy samples mới từ target thường xuyên đến đâu.
2. **Cửa sổ của hàm (`W`):** tại mỗi thời điểm đánh giá, PromQL nhìn lại bao xa để tính `rate()`, `increase()` hoặc `max_over_time()`.
3. **Độ phân giải biểu đồ / query step (`Δ`):** biểu thức được đánh giá lại bao nhiêu lần khi dựng đồ thị theo thời gian.

Ngoài ra, còn có **evaluation interval** cho recording/alerting rules, **lookback delta** của instant-vector selector và **refresh interval** của Grafana. Chúng có ảnh hưởng riêng và không tự động đồng bộ với nhau.

Bài thuộc chương **Thời gian truy vấn** của module `OBSERVABILITY_METRICS_PROMETHEUS`. Mục tiêu là liên hệ đúng thời điểm phát sinh/scrape samples, mô hình TSDB, PromQL, quy tắc recording/alerting và Grafana để truy vấn vừa chính xác, vừa dễ hiểu, vừa hợp lý về hiệu năng/cardinality.

Sau bài học, bạn có thể:

- Phân biệt `scrape_interval`, `[5m]`, `step`, `evaluation_interval`, `lookback_delta` và panel refresh.
- Tính gần đúng số samples trong một range vector và số điểm trả về của range query.
- Giải thích tại sao `rate()` cần đủ samples, vì sao cửa sổ ngắn bị rỗng và cửa sổ dài làm mượt tín hiệu.
- Hiểu cách step ảnh hưởng hình dạng biểu đồ nhưng **không sinh thêm dữ liệu đã scrape**.
- Sử dụng `$__interval` và `$__rate_interval` của Grafana đúng vai trò.
- Lựa chọn cửa sổ/step hợp lý cho Counter, Gauge, Histogram, recording rules và alerts.
- Điều tra những vấn đề: thiếu điểm, đỉnh tải bị bỏ qua, biểu đồ dạng bậc thang, giá trị chậm thay đổi và query tốn tài nguyên.

## 2. Bản đồ các nhịp thời gian

| Ký hiệu | Tham số | Nằm ở đâu? | Tác dụng chính |
| --- | --- | --- | --- |
| **S** | `scrape_interval` | `global` hoặc từng `scrape_config` | Khoảng dự kiến giữa hai lần Prometheus lấy mẫu từ target |
| **W** | Range selector `[5m]`, `[1h]` | Bên trong biểu thức PromQL | Độ dài dữ liệu lịch sử dùng để tính tại **mỗi** thời điểm đánh giá |
| **Δ** | `step` của `/api/v1/query_range` | HTTP API, Prometheus Graph, Grafana query | Khoảng giữa các **thời điểm đánh giá** query trên đồ thị |
| **E** | `evaluation_interval` / rule group `interval` | Cấu hình Prometheus/rule groups | Nhịp thực thi recording và alerting rules |
| **L** | `lookback delta` | Cấu hình/query engine | Tìm sample gần nhất khi dùng **instant selector** |
| **R** | Dashboard time range | Grafana/Prometheus Graph | Khoảng từ thời điểm bắt đầu đến kết thúc người dùng muốn xem |
| **F** | Panel/dashboard refresh | Grafana UI | Khi nào client yêu cầu **chạy lại truy vấn** |

Trong bài, lấy ví dụ:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: "prometheus"
    scrape_interval: 15s
    static_configs:
      - targets: ["localhost:9090"]
~~~

Và query:

~~~promql
rate(process_cpu_seconds_total{job="prometheus"}[5m])
~~~

Nếu biểu đồ hiển thị **1 giờ** với **step 30 giây**, Prometheus có thể lấy khoảng 4 samples/phút, hàm `rate()` nhìn lại 5 phút ở mỗi lần đánh giá, còn biểu đồ chỉ có một điểm kết quả sau mỗi 30 giây. Không có chuyện Grafana step 30 giây khiến scraper đổi từ 15 giây thành 30 giây.

~~~mermaid
flowchart TD
    SC["Exporter /metrics"] -->|"Scrape mỗi S=15s"| TS[("Prometheus TSDB: samples tại nhiều timestamps")]
    TS --> Q["PromQL tại thời điểm t: rate(counter[W=5m])"]
    Q --> API["query_range: lặp tại t0, t0+Δ, ... với Δ=30s"]
    API --> GF["Grafana: 1h time range, pixel width và refresh F"]
    TS -->|"Đọc dữ liệu theo nhịp E"| RULE["Recording/alerting rule evaluator"]
    RULE -->|"Recording output"| TS
    RULE -->|"Firing alerts"| AM["Alertmanager"]
    GF -.->|"Refresh: gọi query mới; không scrape"| API
~~~

Sơ đồ cho thấy recording/alerting rules **đọc TSDB và đánh giá PromQL theo nhịp riêng**. Recording rules ghi kết quả mới về TSDB, còn alerting rules chuyển trạng thái cảnh báo và gửi thông báo qua Alertmanager theo cấu hình. Không đồng nhất đường thực thi rules với đường query của dashboard.

## 3. Chu kỳ scrape: thời điểm Prometheus thực sự có samples

### 3.1. Scrape interval không phải khoảng cách chính xác tuyệt đối

Với `S=15s`, một target có thể được scrape gần các mốc:

~~~text
12:00:00   12:00:15   12:00:30   12:00:45   12:01:00   12:01:15
    ●           ●           ●           ●           ●           ●
         S=15s       S=15s       S=15s       S=15s
~~~

Các mốc trên là ví dụ **lý tưởng**. Thực tế có thể lệch do lịch scrape của từng target, thời gian HTTP request, network, timeout, tái khởi động và tải của server. Hai targets cùng `scrape_interval` không nhất thiết được scrape tại đúng một thời điểm chung.

Ngoài ra, nguồn metric có thể cung cấp timestamp riêng và cấu hình `honor_timestamps` ảnh hưởng cách Prometheus xử lý. Trong đa số ví dụ cơ bản, coi timestamp scrape gần với thời điểm Prometheus lấy mẫu là mô hình phù hợp, nhưng **không khẳng định tất cả samples tuyệt đối cách nhau đúng 15 giây**.

### 3.2. Ước lượng số samples theo cửa sổ

Với `W` là độ dài cửa sổ, `S` là scrape interval, ước lượng:

\[
N_{\text{samples}} \approx \frac{W}{S}
\]

Ví dụ nếu scrape đều và không có lỗi:

| S | W | Số samples ước lượng trong mỗi cửa sổ |
| --- | --- | ---: |
| 15s | 15s | Khoảng 1 |
| 15s | 30s | Khoảng 2 |
| 15s | 1m | Khoảng 4 |
| 15s | 5m | Khoảng 20 |
| 30s | 2m | Khoảng 4 |
| 1m | 5m | Khoảng 5 |

Đây chỉ là **ước lượng**, vì biên thời gian, scrape bị bỏ lỡ, staleness và lịch scrape có thể thay đổi số samples thực tế.

**Quan trọng:** mỗi target có thể cấu hình `scrape_interval` khác nhau. Global `15s` **không đảm bảo** một job có override `1m` cũng có 20 samples trong cửa sổ 5 phút.

### 3.3. Scrape thành công, thất bại và target biến mất

Prometheus tạo metric `up` cho mỗi target được quản lý: `1` khi lần scrape thành công, `0` khi thất bại. Một endpoint không phản hồi không có nghĩa Prometheus sẽ tiếp tục tạo samples mới cho mọi metric ứng dụng; các series ấy có thể stale.

Nếu target **biến mất khỏi discovery** hoặc job bị xóa, series `up` có thể ngừng xuất hiện ở instant query sau khi staleness có hiệu lực, thay vì mãi bằng 0. Vì vậy, khi `rate()` trả rỗng, kiểm tra riêng:

~~~promql
up{job="api"}

count_over_time(up{job="api"}[5m])

avg_over_time(up{job="api"}[5m])
~~~

`count_over_time(up[5m])` đếm samples `up` (kể cả 0). `avg_over_time(up[5m])` biểu diễn tỷ lệ thành công **trong các samples có mặt** khi up chỉ nhận giá trị 0/1. Nó không tự đo được sự hiện diện của những targets đã mất khỏi inventory.

## 4. Cửa sổ PromQL: `[5m]` lấy mẫu nào?

### 4.1. Range selector có biên trái mở, biên phải đóng

Tại thời điểm đánh giá `t`, biểu thức:

~~~promql
http_requests_total[1m]
~~~

chọn samples trong khoảng:

\[
(t - 1\text{ phút},\ t]
\]

Nghĩa là **không lấy sample đúng tại biên trái**, nhưng **có lấy sample đúng tại biên phải**.

Ví dụ Counter:

| Timestamp | Counter |
| --- | ---: |
| 12:00:00 | 100 |
| 12:00:15 | 105 |
| 12:00:30 | 111 |
| 12:00:45 | 115 |
| 12:01:00 | 120 |

Nếu query tại `t=12:01:00` với `[1m]`, range là `(12:00:00, 12:01:00]`. Nó chứa **bốn samples** ở `12:00:15`, `12:00:30`, `12:00:45` và `12:01:00`; sample `12:00:00` không nằm trong range.

Nếu `[15s]`, range chỉ gồm `12:01:00` trong lịch scrape lý tưởng; nếu `[30s]`, có hai samples `12:00:45` và `12:01:00`. Chi tiết biên cửa sổ là lý do một số query `rate()` rất ngắn trả rỗng dù target vừa scrape.

### 4.2. Hàm rate() cần ít nhất hai samples hợp lệ

~~~promql
rate(http_requests_total[15s])
~~~

Với scrape mỗi 15 giây, phần lớn cửa sổ 15 giây sẽ chỉ có **một sample**, chưa đủ để ước lượng Counter rate. `rate()` thường trả **vector rỗng cho series ấy**, không tự trả `0`.

Khi mở rộng:

~~~promql
rate(http_requests_total[1m])

rate(http_requests_total[5m])
~~~

mỗi lần đánh giá có cơ hội dùng nhiều samples hơn, giảm tình huống rỗng do mất một vòng scrape hoặc lệch pha. Mốc **ít nhất khoảng 4 lần scrape interval** là nguyên tắc khởi đầu thực tế cho đồ thị `rate()`, không phải định luật bảo đảm có bốn samples khi network/scrape lỗi.

**Cần ít nhất hai samples** để `rate()`/`irate()` có cơ sở tính, nhưng chỉ có đúng hai samples thường làm ước lượng dễ nhiễu. Cửa sổ 4×S tạo biên dự phòng trước scrape jitter và missed scrapes.

### 4.3. rate() không đơn giản bằng “mẫu cuối trừ mẫu đầu chia W”

`rate(counter[W])` trả **tốc độ trung bình mỗi giây** được ước lượng từ samples trong range. Với Counter, Prometheus:

- Phát hiện và điều chỉnh những chỗ Counter reset do tiến trình khởi động lại.
- Ngoại suy kết quả ra các biên cửa sổ khi cần để xử lý scrape không trùng biên và scrape bị bỏ lỡ.
- Tính trên từng series trước khi aggregate để reset của các instances không bị trộn.

Ví dụ:

~~~promql
sum by (service) (
  rate(http_requests_total{job="api"}[5m])
)
~~~

Đúng hơn cách tính:

~~~promql
# Không nên tổng Counter của nhiều replicas trước khi tính rate.
rate((sum by (service) (http_requests_total))[5m:])
~~~

Ví dụ thứ hai dùng cú pháp subquery để minh họa nguy cơ: nếu tổng thô che reset của một replica, kết quả có thể sai. Nguyên tắc là **rate từng Counter series trước, sum sau**.

### 4.4. increase(), irate() và gauge range functions

| Hàm | Loại dữ liệu phù hợp | Ý nghĩa thời gian |
| --- | --- | --- |
| `rate(counter[W])` | Counter / native histogram hỗ trợ | Tốc độ trung bình/giây trong cửa sổ `W` |
| `increase(counter[W])` | Counter | Mức tăng ước lượng trong `W`; gần `rate * W` và có thể không nguyên |
| `irate(counter[W])` | Counter có samples đều | Tốc độ gần tức thời dựa vào **hai samples cuối** của range |
| `avg_over_time(gauge[W])` | Gauge | Trung bình giá trị các samples có trong cửa sổ `W` |
| `max_over_time(gauge[W])` | Gauge | Giá trị cao nhất trong samples được scrape ở `W` |
| `min_over_time(gauge[W])` | Gauge | Giá trị thấp nhất trong samples ở `W` |
| `count_over_time(metric[W])` | Nhiều loại | Đếm samples trong cửa sổ |
| `changes(metric[W])` | Thường để điều tra chuỗi giá trị | Đếm số lần giá trị thay đổi giữa các samples |
| `resets(counter[W])` | Counter | Đếm những lần Counter reset được quan sát |

Ví dụ:

~~~promql
# Counter traffic: requests/giây trong 5 phút.
rate(http_requests_total[5m])

# Ước lượng số requests tăng thêm trong 10 phút.
increase(http_requests_total[10m])

# Phản ứng nhanh hơn với thay đổi gần nhất nhưng rất nhiễu.
irate(http_requests_total[2m])

# Giá trị queue depth trung bình và đỉnh trong 5 phút.
avg_over_time(queue_messages_ready[5m])
max_over_time(queue_messages_ready[5m])
~~~

`irate()` chỉ nhìn hai mẫu cuối, nên **đổi `W` từ 2 phút thành 10 phút không tự làm đường irate mượt hơn** khi hai samples cuối không thay đổi. Cửa sổ lớn hơn chỉ làm tăng cơ hội tìm đủ hai samples sau gián đoạn. Với alerting/đường xu hướng Counter, `rate()` thường ổn định hơn.

`avg_over_time()` là **trung bình theo các samples có mặt**, không mặc nhiên là trung bình liên tục được trọng số chính xác theo thời gian khi scrape không đều. Với Gauge có biến động rất nhanh, một đỉnh xảy ra hoàn toàn giữa hai lần scrape **không thể được PromQL khôi phục** chỉ bằng cách kéo dài `W`.

## 5. Query step: độ phân giải biểu đồ không phải scrape interval

### 5.1. Range query là nhiều instant queries tại các mốc thời gian

Endpoint `/api/v1/query_range` nhận `start`, `end` và `step`. Với:

~~~text
start = 12:00
end   = 13:00
step  = 1m
~~~

Prometheus đánh giá biểu thức tại các mốc:

~~~text
12:00, 12:01, 12:02, ... , 12:59, 13:00
~~~

Tức **61 mốc** nếu khoảng và step khớp trọn vẹn. Tại mỗi mốc, biểu thức `rate(http_requests_total[5m])` sử dụng một **cửa sổ 5 phút kết thúc tại đúng mốc đó**.

~~~text
query_range step = 1m:
     |------ W=5m ------|             @ t=12:05
           |------ W=5m ------|       @ t=12:06
                 |------ W=5m ------| @ t=12:07
       (các cửa sổ liên tiếp chồng lấp)
~~~

**Điểm quan trọng:** `step=1m` không nói “lấy một sample scrape mỗi phút”. Nó nói “chạy biểu thức tại mỗi phút”; mỗi lần `rate(...[5m])` vẫn có thể đọc **tất cả samples cần thiết** trong cửa sổ 5 phút từ TSDB.

### 5.2. Công thức số điểm đánh giá

Với khoảng hiển thị `R = end - start` và step `Δ`:

\[
N_{\text{evaluation points}} = \left\lfloor \frac{R}{\Delta} \right\rfloor + 1
\]

Khi `start` và `end` đều được tính vào dải và `Δ` dương.

| Dashboard range R | Step Δ | Số mốc đánh giá gần đúng |
| --- | --- | ---: |
| 1 giờ | 15s | 241 |
| 1 giờ | 30s | 121 |
| 1 giờ | 1m | 61 |
| 6 giờ | 1m | 361 |
| 24 giờ | 1m | 1.441 |
| 24 giờ | 5m | 289 |
| 7 ngày | 15m | 673 |

Mỗi mốc có thể trả **nhiều series**, nên số phần tử truyền tới Grafana xấp xỉ `số mốc × số series đầu ra` trước khi xét những khoảng rỗng. Một dashboard có 1.000 series, 1.441 mốc có thể trả đến khoảng 1,44 triệu điểm — tốn network, memory và thời gian render.

### 5.3. Giảm step không làm Prometheus lấy mẫu dày hơn

Giả sử một Gauge được scrape mỗi 15 giây, tức một giờ chỉ có khoảng 240 samples lưu từ một target.

- `step=15s`: query tạo khoảng 241 điểm đánh giá, thường gần mật độ scrape.
- `step=5s`: query tạo khoảng 721 điểm đánh giá. Với instant selector, nhiều điểm có thể **lặp lại giá trị sample gần nhất** trong lookback; chúng không trở thành 721 measurements độc lập.
- `step=1m`: query tạo 61 điểm đánh giá. Một số đỉnh Gauge đã được scrape ở giữa hai mốc đánh giá có thể **không xuất hiện** trên đường instant-value Graph.

Chọn step quá nhỏ không tạo thêm thông tin vật lý; chọn quá lớn có thể bỏ qua biến động. Việc Prometheus có tối ưu đọc dữ liệu hay không còn tùy loại query và phiên bản; **không giả định cost giảm tuyến tính chỉ vì step tăng**.

### 5.4. Cùng step, đổi cửa sổ sẽ đổi hình dạng đường

~~~promql
rate(http_requests_total[1m])

rate(http_requests_total[5m])

rate(http_requests_total[30m])
~~~

Khi cùng vẽ một giờ với step 30 giây:

- `[1m]` nhạy với thay đổi ngắn, dễ nhiễu hoặc rỗng nếu scraper chậm.
- `[5m]` thường cân bằng hơn giữa độ mượt và khả năng thấy spike dài vài phút.
- `[30m]` phản ánh xu hướng dài, làm giảm biên độ và kéo dài ảnh hưởng của một spike ngắn vào nhiều mốc đánh giá.

**Step không quyết định thời gian làm mượt của `rate()`; `W` mới quyết định cửa sổ dữ liệu hàm nhìn lại.** Step chỉ quyết định mật độ đánh giá kết quả của hàm ấy.

## 6. Hai kiểu “mất đỉnh”: không được scrape hay không được hiển thị

### 6.1. Đỉnh nằm giữa hai lần scrape

Ví dụ Gauge queue depth:

~~~text
12:00:00  scrape: 0
12:00:05  queue depth: 120 (đỉnh xảy ra)
12:00:10  queue depth: 0
12:00:15  scrape: 0
~~~

Prometheus chỉ có hai samples giá trị `0`. Cả `max_over_time(queue_depth[5m])` và biểu đồ instant selector **không thể thấy đỉnh 120**, vì nguồn không được đo tại thời điểm ấy.

Biện pháp:

- Dùng Counter cho số sự kiện hoặc Histogram cho phân bố thời gian/kích thước nếu có nhu cầu.
- Dùng logs/traces có sampling và retention phù hợp nếu cần theo dõi sự kiện từng request.
- Đánh giá khả năng giảm scrape interval cho nhóm metric quan trọng nhưng cân nhắc hiệu năng và số series.

### 6.2. Đỉnh đã được scrape nhưng step biểu đồ bỏ qua

Ví dụ Prometheus có samples:

~~~text
12:00:00   0
12:00:15  80   ← đỉnh đã được scrape và lưu TSDB
12:00:30   0
12:00:45   0
12:01:00   0
~~~

Nếu Graph chỉ đánh giá tại `12:00:00` và `12:01:00` (step 1 phút), instant query `queue_depth` có thể hiển thị **0 ở cả hai mốc**.

Nhưng query:

~~~promql
max_over_time(queue_depth[1m])
~~~

được đánh giá tại `12:01:00` có thể thấy **80**, vì đỉnh đã nằm trong các samples của cửa sổ trước đó. Điều đó giải thích khi nào nên dùng range function cho Gauges để xem mức đỉnh hoặc độ dao động trong dải thời gian.

**Không đánh đồng `max_over_time()` với độ phân giải scrape:** hàm chỉ tìm max trong **các samples đã có**. Nếu đỉnh ở giữa hai lần scrape, nó vẫn vô hình.

## 7. Lookback delta và staleness: vì sao biểu đồ có vẻ kéo dài dữ liệu cũ?

### 7.1. Instant selector dùng sample gần nhất

~~~promql
process_resident_memory_bytes{job="prometheus"}
~~~

Tại thời điểm đánh giá `t`, instant selector thường chọn sample mới nhất có timestamp `≤ t` và nằm trong khoảng lookback, **nếu không bị staleness marker làm vô hiệu**. Mặc định lookback thường là **5 phút**, trừ khi query/server cấu hình khác.

~~~text
Timestamps được scrape:
12:00:00  250 MB
12:00:15  253 MB
12:00:30  255 MB

Graph step 5s:
12:00:20  → có thể đọc 253 MB từ sample 12:00:15
12:00:25  → cũng có thể đọc 253 MB từ sample 12:00:15
12:00:30  → đọc 255 MB từ sample mới
~~~

Như vậy bước đánh giá 5 giây có thể tạo một đường **bậc thang** dù scrape mỗi 15 giây. Không suy ra exporter đã công bố 3 samples riêng ở `12:00:15`, `12:00:20` và `12:00:25`.

### 7.2. Staleness khác lookback

Khi target biến mất khỏi discovery hoặc một series không còn được exporter công bố, Prometheus có cơ chế đánh dấu stale. **Một series có stale marker không được giữ mãi bằng giá trị cũ** đến hết lookback như trường hợp chỉ chậm scrape.

- Nếu scrape thất bại, metric `up` của target được quản lý vẫn có thể có sample `0`; nhiều series ứng dụng từ target có thể stale.
- Nếu target bị xóa hẳn khỏi danh sách, `up` cũng có thể stale và biến mất khỏi instant query.
- Range vector selectors/hàm _over_time có thể còn dùng các samples cũ trong cửa sổ trước khi chúng ra khỏi range; **staleness marker tự nó không phải một giá trị NaN thường được tính vào hàm**.

Một dashboard có đường trống sau khi target mất không chứng minh TSDB đã xóa samples cũ; dữ liệu lịch sử vẫn có thể tồn tại đến khi retention xử lý.

### 7.3. Xác định tuổi sample tại thời điểm đánh giá

~~~promql
# Timestamp Unix seconds của sample up đang được chọn.
timestamp(up{job="prometheus"})

# Độ cũ sample tính bằng giây tại thời điểm query.
time() - timestamp(up{job="prometheus"})
~~~

`time()` là thời điểm đánh giá PromQL, không nhất thiết là wall-clock tại máy người xem (đặc biệt với query_range ở quá khứ). Với scrape 15 giây/lần, độ cũ của mẫu thường dưới khoảng một chu kỳ trong điều kiện ổn định, nhưng không có ngưỡng cứng do jitter, query timing, failed scrapes và timestamp tùy nguồn.

`lookback_delta` không thể tự bổ sung những samples đã bỏ lỡ. Tăng quá cao có thể khiến giá trị cũ tồn tại lâu khi nguồn không phát stale marker phù hợp; không nên chỉnh chỉ để “làm đầy” biểu đồ.

## 8. Grafana: `$__interval` và `$__rate_interval`

### 8.1. `$__interval` phụ thuộc time range và chiều rộng panel

Grafana tính `$__interval` dựa trên **dashboard range R**, độ phân giải panel (số pixel/điểm mong muốn) và các giới hạn Min interval. Giá trị có thể thay đổi khi bạn:

- Zoom từ 24 giờ xuống 15 phút.
- Kéo panel rộng/hẹp hoặc chuyển chế độ edit panel.
- Đổi Max data points, Query options hoặc Min interval.

Một ví dụ minh họa:

~~~text
Dashboard range: 24h
Panel width: khoảng 800 điểm
$__interval: có thể khoảng 2m, tùy cấu hình và rounding.

Dashboard range: 15m
Panel width: khoảng 800 điểm
$__interval: có thể xuống vài giây, nếu các giới hạn cho phép.
~~~

Không có một giá trị `$__interval` cố định cho tất cả các dashboard. Nó liên quan đến **độ phân giải kết quả**; **không phải** giá trị scrape interval của Prometheus.

### 8.2. Vì sao không nên dùng `rate(metric[$__interval])` vô điều kiện?

Nếu Prometheus scrape mỗi **60 giây**, nhưng Grafana `$__interval` ở một panel rất rộng chỉ là **15 giây**:

~~~promql
rate(http_requests_total[$__interval])
~~~

thì range ngắn hơn một khoảng scrape, thường có tối đa một sample mỗi cửa sổ → `rate()` trả rỗng, gây **No data**. Chỉ tăng Graph step hoặc đổi panel width mà không hiểu cửa sổ thường làm lỗi xuất hiện/biến mất tùy zoom.

### 8.3. Grafana cung cấp `$__rate_interval` để chọn cửa sổ rate

Với Prometheus data source của Grafana, `$__rate_interval` được tính về nguyên tắc:

\[
\texttt{\$__rate\_interval}
=
\max\left(\texttt{\$__interval} + S,\ 4S\right)
\]

Trong đó `S` là **scrape interval Grafana biết**: ưu tiên per-query **Min step** nếu được đặt, nếu không dùng **Scrape interval của data source**. Grafana **không tự suy ra chắc chắn scrape interval thực tế của mọi job**.

| S được Grafana cấu hình | `$__interval` | `$__rate_interval` |
| ---: | ---: | ---: |
| 15s | 10s | max(25s, 60s) = **60s** |
| 15s | 1m | max(75s, 60s) = **75s** |
| 30s | 10s | max(40s, 120s) = **120s** |
| 1m | 15s | max(75s, 240s) = **240s** |
| 1m | 5m | max(6m, 4m) = **6m** |

Vì vậy, trong Grafana dùng:

~~~promql
sum by (service) (
  rate(http_requests_total{job="api"}[$__rate_interval])
)
~~~

Thay vì mặc định:

~~~promql
# Có thể quá nhỏ ở một số mức zoom.
rate(http_requests_total[$__interval])
~~~

**Lưu ý:** `$__rate_interval` là **biến của Grafana**, không phải cú pháp PromQL mà Prometheus server tự hiểu. Không viết `[$__rate_interval]` trực tiếp trong `prometheus.yml` recording/alerting rule hoặc trong Prometheus UI mà chưa có Grafana xử lý biến.

### 8.4. Cấu hình Grafana sai scrape interval sẽ làm sai rate window

Giả sử target thật được scrape mỗi `1m`, nhưng Grafana data source vẫn nghĩ là `15s`. Lúc zoom gần, `$__rate_interval` có thể chỉ khoảng `1m`, thường không đủ samples để tính `rate()` đều đặn cho target 1m.

Khắc phục:

1. Xác minh `scrape_interval` thực tế của job trong Prometheus config.
2. Đặt **Scrape interval** trong Prometheus data source Grafana tương ứng với dữ liệu.
3. Nếu một số jobs có interval khác, dùng per-query **Min step** phù hợp cho panel hoặc tách dashboards/data sources theo nhu cầu.
4. Mở **Query inspector** để xem giá trị `$__rate_interval` đã được thay thành thời lượng nào trong request PromQL thật.

Theo Grafana docs, **panel Min interval và query Min step không hoàn toàn giống nhau**. Trong công thức `$__rate_interval`, Min step của query có thể quyết định `S`; panel Min interval chỉ ảnh hưởng đến độ phân giải tính `$__interval`, không thay thế khai báo scrape interval.

### 8.5. Đừng dùng `$__rate_interval` ở recording/alerting rule

Rule chạy **trong Prometheus**, không biết panel Grafana đang rộng bao nhiêu. Viết cố định:

~~~yaml
groups:
  - name: api-traffic
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{job="api"}[5m])
          )
~~~

Ở đây `[5m]` là một cửa sổ có ý nghĩa theo nghiệp vụ/SLO, `interval: 30s` là lịch **đánh giá và lưu recording rule**, không phải scrape interval. Rule này vẫn có thể đọc samples gốc được scrape mỗi `15s`.

## 9. Rule evaluation interval và độ phân giải của recording series

### 9.1. Recording rule tạo series mới theo lịch của nó

Giả sử:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
~~~

Và:

~~~yaml
groups:
  - name: api-traffic
    interval: 1m
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total[5m])
          )
~~~

Các raw `http_requests_total` samples có thể xuất hiện mỗi `15s`, nhưng series ghi ra bởi recording rule `service:http_requests:rate5m` chỉ được **đánh giá và ghi khoảng mỗi 1 phút**, trừ các lần đánh giá bị trì hoãn/lỗi.

Nếu Grafana truy vấn recording series với `step=10s`, các instant selectors có thể tái sử dụng sample gần nhất trong lookback, tạo một đường **bậc thang**; step nhỏ **không tạo thêm lần evaluation trong quá khứ**.

### 9.2. Alerting rule và `for`

~~~yaml
groups:
  - name: scrape-alerts
    interval: 30s
    rules:
      - alert: ApiTargetDown
        expr: up{job="api"} == 0
        for: 2m
        labels:
          severity: warning
~~~

Rule được đánh giá khoảng mỗi `30s`. `for: 2m` yêu cầu điều kiện vẫn hiện diện qua thời gian pending đủ lâu, chứ không có nghĩa Prometheus sẽ liên tục đánh giá mỗi mili giây. Thời điểm alert chuyển sang firing chịu **lịch evaluation, điều kiện xuất hiện, scrape timing và lỗi evaluation**.

Nếu `scrape_interval=1m` nhưng `evaluation_interval=5s`, nhiều lần rule evaluation có thể dùng cùng một sample. Điều này không tạo thêm thông tin và có thể tiêu tốn CPU/query budget. Ngược lại, rule đánh giá quá thưa có thể phản ứng chậm với điều kiện mới dù scrape dày.

**Thực hành:** chọn nhịp rule vừa đủ để phản ứng theo mục tiêu phát hiện, cân bằng chi phí; phải xét cùng **scrape interval, cửa sổ PromQL, for duration** và thời gian thông báo Alertmanager.

### 9.3. Cửa sổ rule và chu kỳ đánh giá độc lập

~~~text
Scrape S = 15s:
  00s, 15s, 30s, 45s, 60s, ...

Recording evaluation E = 60s:
  00s, 60s, 120s, ...

Mỗi lần evaluation sử dụng rate(counter[5m]).
W=5m không đổi, dù E=60s.

Grafana step Δ=10s khi xem recording series:
  Chỉ lấy mẫu recording gần nhất tại mỗi mốc;
  không tính lại raw rate với cửa sổ mới.
~~~

## 10. Subquery: bên trong một query có thể có độ phân giải riêng

Với những bài toán nhiều tầng thời gian, PromQL hỗ trợ subquery dạng:

~~~promql
# Lấy biến động của rate trong một giờ;
# tính rate 5 phút tại mỗi mốc subquery 1 phút.
max_over_time(
  rate(http_requests_total{job="api"}[5m])[1h:1m]
)
~~~

Đọc từ trong ra:

1. `rate(http_requests_total[5m])` tạo instant vector ở mỗi mốc con.
2. `[1h:1m]` yêu cầu **subquery** đánh giá biểu thức `rate()` tại các bước 1 phút trong khoảng 1 giờ.
3. `max_over_time(...)` lấy mức rate cao nhất trong những kết quả subquery được tính.
4. Toàn bộ biểu thức vẫn có thể được range query bên ngoài đánh giá theo Graph `step` riêng.

**Có ba cấp độ thời gian** trong cùng một biểu thức:

| Cấp | Ví dụ | Điều khiển |
| --- | --- | --- |
| Cửa sổ cho rate | `[5m]` | Samples raw Counter cần cho mỗi rate |
| Độ phân giải subquery | `[1h:1m]` | Mật độ đánh giá rate bên trong cửa sổ một giờ |
| Step của query_range bên ngoài | Ví dụ `step=5m` | Mật độ các điểm cuối cùng gửi tới Grafana |

Nếu bỏ độ phân giải subquery, Prometheus dùng **global evaluation interval** làm mặc định cho độ phân giải subquery, **không mặc nhiên dùng Graph step của query ngoài**. Để truy vấn có ý nghĩa nhất quán và kiểm soát cost, nên đặt resolution tường minh cho những subquery quan trọng.

### 10.1. Nguy cơ truy vấn lồng nhau quá đắt

Nếu bạn truy vấn 10.000 series qua 30 ngày, step ngoài 5 giây và subquery trong mỗi điểm lại đánh giá hàng trăm mốc, số phép toán có thể rất lớn. Dù Prometheus engine có thể tối ưu một số trường hợp, không nên dựa vào điều đó để tạo dashboard không giới hạn.

Thay vì sử dụng nested subqueries phức tạp cho cùng một phép tính trên nhiều panels:

- Giới hạn bằng labels hợp lý và tổng hợp theo chiều thật sự cần.
- Chọn cửa sổ và step/subquery resolution phù hợp với mức thời gian cần phân tích.
- Dùng recording rules cho truy vấn có nhiều người xem, nhưng nhớ nó tạo thêm series và chỉ được đánh giá ở lịch riêng.
- Đo latency của query, số series và giới hạn query budget; không chỉ nhìn số điểm trả về.

## 11. Thiết kế dashboard theo kiểu metric

| Mục tiêu | Metric/hàm nên dùng | Cửa sổ W đề xuất để bắt đầu | Step Δ cần cân nhắc |
| --- | --- | --- | --- |
| HTTP request rate | `sum(rate(http_requests_total[5m]))` | ≥ khoảng 4×S; thường 1–5m với scrape 15s | Đủ dày để thấy traffic biến đổi trong vài phút |
| Lỗi HTTP 5xx | `sum(rate(http_requests_total{status=~"5.."}[5m]))` | Phù hợp SLO/error budget; tránh quá ngắn ở traffic thấp | Tránh step quá lớn bỏ qua các đợt lỗi |
| Độ trễ p95 (classic histogram) | `histogram_quantile(0.95, sum by (le, service) (rate(..._bucket[5m])))` | Cửa sổ đủ quan sát, đặc biệt khi traffic thấp | Không tạo nhiều điểm từ cửa sổ thiếu bucket |
| Memory đang dùng | `process_resident_memory_bytes` | Không cần range selector | Step gần S hoặc rộng hơn tùy time range |
| Đỉnh queue depth | `max_over_time(queue_messages_ready[5m])` | Đủ dài để phủ đỉnh đã scrape | Step có thể thưa hơn nếu cửa sổ che phủ phù hợp |
| DB pool pending | `hikaricp_connections_pending` và `max_over_time(...[5m])` | 1–5m cho đỉnh đã scrape | Step cần đủ dày để hiện bursts |
| Scrape success | `up`, `avg_over_time(up[5m])` | Một vài chu kỳ scrape đến vài phút | Không chỉ nhìn up hiện tại nếu đang điều tra mất mẫu |
| Counter reset | `resets(process_cpu_seconds_total[1h])` | Đủ dài để chứa lần khởi động lại | Step phù hợp timeline sự cố |

Đây là **điểm xuất phát**, không phải quy tắc chung cho mọi SLO. Với hệ thống traffic rất thấp, cửa sổ 5 phút có thể chưa đủ sự kiện để p95 có ý nghĩa thống kê; với incident cần phản ứng trong 30 giây, cửa sổ 30 phút quá mượt và báo trễ.

### 11.1. Dashboard 15 phút và dashboard 30 ngày nên phục vụ câu hỏi khác nhau

| Mốc quan sát | Mục tiêu | Gợi ý |
| --- | --- | --- |
| **15 phút** | Xem thay đổi ngắn và so với deployment vừa xảy ra | Step vừa phải, W cân bằng, thận trọng với `irate()` |
| **6 giờ** | Điều tra một sự cố kéo dài | W 5–15m, step theo độ rộng panel |
| **24 giờ** | Theo chu kỳ ngày, so sánh tải peak/off-peak | W từ vài phút đến dài hơn tùy SLO, step có thể 1–5m |
| **30 ngày** | Capacity planning, nhìn trend dài | Recording rules/downsampling phù hợp, step lớn hơn, query limit |

Khi backend có cơ chế downsampling (ví dụ một hệ lưu trữ remote tương thích Prometheus), dữ liệu dài hạn có thể có độ phân giải nguồn khác raw Prometheus. **Query step không đồng nghĩa tự động downsample TSDB cục bộ**; đó là cơ chế của storage/query backend cần hiểu riêng.

## 12. Lab: phân biệt S, W, Δ bằng Prometheus self-scrape

Lab không cần chạy exporter mới. Chỉ cần Prometheus đang hoạt động, có cấu hình **self-scrape**; nếu chưa có, tạo các file **trong thư mục lab riêng** chứ không thêm file vào module bài học.

### 12.1. Cấu hình self-scrape

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]
~~~

Mở:

~~~text
http://127.0.0.1:9090/targets
~~~

Xác minh target `prometheus` là UP và đã có vài phút dữ liệu trước khi làm bài thực hành. Nếu Prometheus đang trong container, `localhost:9090` là địa chỉ của chính container Prometheus, không phải máy host.

### 12.2. Bước 1 — Quan sát scrape interval thực tế

Chạy:

~~~promql
up{job="prometheus"}

timestamp(up{job="prometheus"})

time() - timestamp(up{job="prometheus"})

count_over_time(up{job="prometheus"}[5m])
~~~

Ghi lại số samples `up` trong 5 phút. Với scrape 15 giây, thường gần **20 samples**, nhưng không phải luôn đúng 20. Nếu đếm được 3–5 samples, kiểm tra cấu hình scrape, startup, dropped scrapes và timestamp range thay vì mặc định metric bị hỏng.

### 12.3. Bước 2 — Giữ step, đổi cửa sổ

Mở Graph với time range 1 giờ và giữ query step gần 30 giây. So sánh:

~~~promql
rate(process_cpu_seconds_total{job="prometheus"}[30s])

rate(process_cpu_seconds_total{job="prometheus"}[1m])

rate(process_cpu_seconds_total{job="prometheus"}[5m])
~~~

Quan sát:

1. Cửa sổ `30s` có thể ít samples, nhiễu hoặc có gaps khi scrape chậm.
2. Cửa sổ `1m` có thêm điểm để tính nhưng vẫn phản ứng tương đối nhanh.
3. Cửa sổ `5m` thường ổn định hơn nhưng những thay đổi ngắn được làm mượt.

Không so sánh giá trị tại **các timestamps khác nhau** để kết luận; hãy dùng cùng thời điểm/step và kiểm tra raw Counter trước.

### 12.4. Bước 3 — Giữ cửa sổ, đổi step

Giữ cùng biểu thức:

~~~promql
rate(process_cpu_seconds_total{job="prometheus"}[5m])
~~~

Và chọn time range 1 giờ, lần lượt thử Graph step `15s`, `30s`, `1m` hoặc truyền `step` qua HTTP API. Dự đoán số mốc tương ứng **241, 121, 61**.

Hãy kiểm tra: **các samples raw không thay đổi**, chỉ số lần đánh giá và số điểm trong biểu đồ thay đổi. Với step quá lớn, một đỉnh ngắn trên đường rate có thể không còn được thấy rõ.

### 12.5. Bước 4 — So sánh Gauge instant với max_over_time

~~~promql
process_resident_memory_bytes{job="prometheus"}

max_over_time(process_resident_memory_bytes{job="prometheus"}[5m])

avg_over_time(process_resident_memory_bytes{job="prometheus"}[5m])
~~~

Đọc:

- Query đầu cho sample memory gần nhất trong lookback.
- `max_over_time` chọn **đỉnh trong các samples đã được scrape** ở 5 phút gần nhất.
- `avg_over_time` cho trung bình những samples có mặt trong 5 phút gần nhất.

Thử step lớn hơn (1–5m): đường instant có thể bỏ qua một số biến động được scrape, còn max-over-time giữ được đỉnh khi nó nằm trong từng range. Nhưng các đỉnh hoàn toàn nằm giữa các lần scrape vẫn không thể thấy.

### 12.6. Bước 5 — Dùng HTTP API để đọc step thật

Trên Linux/macOS có Bash và `curl`, ví dụ tự lấy khoảng **1 giờ gần nhất**:

~~~bash
END="$(date +%s)"
START="$((END - 3600))"

curl --get 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=rate(process_cpu_seconds_total{job="prometheus"}[5m])' \
  --data-urlencode "start=$START" \
  --data-urlencode "end=$END" \
  --data-urlencode 'step=30s'
~~~

Phản hồi `data.resultType="matrix"` gồm các series với mảng `values` là các cặp timestamp/value (những bước không có dữ liệu có thể không tạo sample). Đổi `step=60s` và so sánh số mốc trả về.

Trong PowerShell 5.1, có thể tính Unix timestamp rồi dùng `Invoke-RestMethod`:

~~~powershell
$end = [int][double]::Parse((Get-Date -UFormat %s))
$start = $end - 3600
$query = [uri]::EscapeDataString('rate(process_cpu_seconds_total{job="prometheus"}[5m])')
$uri = "http://127.0.0.1:9090/api/v1/query_range?query=$query&start=$start&end=$end&step=30s"
Invoke-RestMethod -Uri $uri
~~~

Đây là ví dụ **chạy ở máy có thể truy cập Prometheus HTTP API**, không yêu cầu quyền thao tác production. Không gửi token/API credentials qua URL hoặc public logs nếu Prometheus dùng auth.

### 12.7. Bước 6 — Nếu có Grafana, kiểm tra biến thực tế

Trong panel Query editor của Grafana, thử:

~~~promql
rate(process_cpu_seconds_total{job="prometheus"}[$__rate_interval])
~~~

Mở **Inspect → Query**, xác minh biến đã được chuyển thành `[60s]`, `[75s]` hay thời lượng khác tùy panel/scrape interval. Thử zoom 15 phút và 24 giờ, quan sát thay đổi `$__interval`, `$__rate_interval` và step.

Không copy nguyên `$__rate_interval` vào Prometheus UI/recording rules: đó là template của Grafana.

### 12.8. Kết quả cần ghi lại

| Thao tác | Cái bạn thay đổi | Cái không thay đổi trực tiếp |
| --- | --- | --- |
| Đổi `scrape_interval` từ 15s sang 30s rồi reload | Tần suất thu thập samples mới ở job | Graph step đang chọn nếu không chỉnh |
| Đổi `rate(...[1m])` sang `rate(...[5m])` | Cửa sổ dữ liệu mỗi lần tính rate | Lịch HTTP scrape |
| Đổi Graph `step=15s` sang `step=1m` | Mật độ đánh giá/kết quả biểu đồ | Những samples đã ghi trong TSDB |
| Đổi rule group `interval=30s` sang `interval=1m` | Mật độ samples recording rule/alert evaluations mới | Scrape interval của nguồn |
| Đổi Grafana panel refresh từ 10s sang 1m | Thời điểm chạy lại query trên client | Scrape schedule và query window trừ khi dashboard logic đổi |

## 13. Troubleshooting: đọc đúng chặng lỗi

| Triệu chứng | Nguyên nhân phổ biến | Hướng kiểm tra |
| --- | --- | --- |
| `rate(...[15s])` rỗng dù target UP | `W` quá ngắn so với `S`, thiếu hai samples | Tăng `W`, kiểm tra `count_over_time` |
| Grafana không có rate khi zoom gần | `$__interval` quá nhỏ, `$__rate_interval` tính từ scrape interval sai | Xem Query inspector, data source Scrape interval/Min step |
| Đồ thị có nhiều giá trị lặp thành bậc thang | Graph step nhỏ hơn cadence samples/recording rule | Kiểm tra `timestamp(metric)` và tần suất thực |
| Đồ thị bị mất spike nhưng raw TSDB có đỉnh | Step đồ thị quá thưa, query instant Gauge | Giảm step hoặc dùng `max_over_time` phù hợp |
| Spike xảy ra nhưng raw TSDB không có | Spike ngắn hơn chu kỳ scrape, sampling miss | Thêm Counter/Histogram hoặc thu thập thích hợp |
| `rate[30m]` quá mượt | Cửa sổ quá dài so với sự kiện cần phát hiện | Chọn W dựa theo câu hỏi/SLO |
| `irate[10m]` vẫn rất nhọn | `irate` dùng hai samples cuối, không trung bình cả 10 phút | Dùng `rate()` hoặc thay mục tiêu phân tích |
| Metric instant biến mất sau một thời gian | Staleness, lookback, target bị xóa hoặc không còn xuất metric | `up`, `timestamp()`, discovery, raw range |
| `count_over_time(up[5m])` nhiều nhưng `up` từng có 0 | Scrape thất bại vẫn tạo samples up=0 | Xem `avg_over_time(up[5m])` và `lastError` |
| Dashboard query 7 ngày rất chậm | Step nhỏ, quá nhiều series, W/subquery lớn | Giảm dimensions/step, dùng recording rules phù hợp |
| Recording metric xuất hiện mỗi phút dù scrape 15s | Rule group interval=1m | Không coi step Grafana là cách tăng evaluation cadence |
| Alert firing muộn hơn dự tính | Kết hợp S, W, E, for, jitter, notification | Kiểm tra rule evaluation interval/last evaluation, scrape |
| Counter tăng nhưng `rate()` không phản ánh spike tức thì | W dài hoặc spike nằm giữa mốc đánh giá | Xem raw Counter, điều chỉnh W/Δ hợp lý |
| `increase()` có số lẻ | Hàm extrapolate theo cửa sổ, reset handling | Không coi đây là lỗi Counter |
| Panel No data nhưng raw metric hiện có | W quá ngắn, selector mismatch, stale, panel time range | Query raw, số samples/labels, Query inspector |

### 13.1. Quy trình điều tra tám bước

1. **Xác nhận dữ liệu nguồn:** exporter có công bố metric không; target `up` và `lastError`?
2. **Ghi lại S thực tế:** trong scrape job đang dùng, không suy từ Grafana mặc định.
3. **Xem timestamps/raw Counter:** `timestamp(metric)`, `count_over_time(metric[W])` và thời điểm restart.
4. **Kiểm tra W:** có ít nhất hai samples cho `rate` không, có làm mượt quá dài không?
5. **Kiểm tra Δ:** Graph/query_range step thực tế, số mốc trả về, mất spike do cách đánh giá?
6. **Kiểm tra E và recording rules:** panel đang query raw metric hay recording series, cadence của nguồn nào?
7. **Kiểm tra L/staleness:** instant selector đang dùng sample cũ hay series đã biến mất?
8. **Kiểm tra Grafana/query budget:** `$__rate_interval` expansion, labels/cardinality, panel width, range, refresh và query timeout.

Điều tra **từ dữ liệu nguồn đến visualization**, không chỉ thay step hoặc refresh đến khi biểu đồ có màu.

## 14. Hiệu năng và cardinality khi chọn thời gian

Giả sử 5.000 series đang được scrape mỗi 15 giây:

\[
\text{samples mỗi phút} \approx 5.000 \times \frac{60}{15} = 20.000
\]

Đó là lượng sample **ingest** giả định khi các series được xuất liên tục, chưa xét overhead, scrape failures và metrics khác.

Nếu một dashboard trả 5.000 series trong 24 giờ với `step=1m`, số điểm đầu ra lý thuyết gần:

\[
5.000 \times 1.441 = 7.205.000 \text{ điểm}
\]

Thay `step=5m` giảm số điểm đầu ra xuống khoảng `5.000 × 289 ≈ 1,445 triệu`. Nhưng nếu mỗi điểm vẫn tính `rate(metric[30m])` trên nhiều series, CPU và TSDB reads có thể tốn đáng kể. Đừng dùng step thưa để che chi phí query sai thiết kế.

Để kiểm soát:

- Chỉ chọn labels cần thiết; tránh tạo series theo `request_id`, `user_id`, email, raw URL, pod UUID khi không cần.
- Dùng `sum by (service) (rate(counter[5m]))` thay vì trả mọi per-route/per-pod series nếu mục tiêu chỉ là service total.
- Giữ khoảng `W` có ý nghĩa thống kê và phù hợp S; đừng dùng 24 giờ cho một Counter rate để kiểm tra incident 2 phút.
- Chọn Grafana Max data points và step hợp lý với pixel width/độ phân giải cần đọc.
- Khi dùng recording rules, cân nhắc cadence E, storage, cardinality của output và chi phí rule evaluation.
- Nếu lưu trữ dài hạn/remote backend có downsampling, kiểm tra cấp resolution của dữ liệu được truy vấn và ngữ nghĩa của metrics sau downsampling.
- Không mở rộng Prometheus API công khai để debug. Metrics và nhãn có thể chứa thông tin hạ tầng nhạy cảm; cần kiểm soát quyền, TLS/auth và query limits.

**Quy tắc vận hành:** giảm số series và tối ưu PromQL trước; sau đó mới tinh chỉnh step và window, thay vì để query quét hàng triệu series rồi dựa vào Grafana chỉ vẽ vài trăm pixels.

## 15. Bài tập tự kiểm tra

1. Phân biệt `S=15s`, `W=5m`, `Δ=30s` và `E=1m` khi query một Counter.
2. Một target scrape 15 giây/lần. Cửa sổ `[15s]` tại đúng mốc scrape lý tưởng có bao nhiêu samples? Vì sao `rate()` thường rỗng?
3. Với các samples ở `12:00:00`, `:15`, `:30`, `:45` và `12:01:00`, cửa sổ `(12:00:00,12:01:00]` lấy mẫu nào?
4. Một biểu đồ dài 1 giờ dùng `step=30s` có bao nhiêu mốc đánh giá khi hai biên được tính?
5. Vì sao đổi `step` từ 30 giây xuống 5 giây không làm exporter tạo thêm samples?
6. Giữ `step=30s` nhưng đổi `rate[1m]` sang `rate[30m]`, biểu đồ thay đổi theo hướng nào và tại sao?
7. Đỉnh Gauge xảy ra giữa hai lần scrape rồi biến mất. `max_over_time()` có khôi phục đỉnh ấy không?
8. Đỉnh Gauge đã được scrape nhưng bị Graph step 1 phút bỏ qua. Có cách PromQL nào giúp giữ đỉnh?
9. `rate()` và `irate()` dùng những samples nào và vì sao `irate[10m]` vẫn có thể rất nhọn?
10. Với `S=1m` và Grafana hiểu nhầm `S=15s`, `$__rate_interval` có thể gây lỗi gì khi zoom gần?
11. Tính `$__rate_interval` khi `$__interval=30s` và `S=15s`. Kết quả là bao nhiêu?
12. Vì sao không viết `rate(metric[$__rate_interval])` trực tiếp vào recording rule trong Prometheus?
13. Một recording rule chạy mỗi 1 phút, nhưng Grafana dùng step 5 giây. Đường có thể trông như thế nào?
14. `count_over_time(up[5m])` gần 20 có chứng minh 20 scrapes đều thành công không?
15. Khi metric instant không xuất hiện, cần phân biệt lookback với staleness như thế nào?
16. Vì sao PromQL range selector `[5m]` và Graph time range `5m` không phải cùng một cấu hình?
17. Đọc `max_over_time(rate(counter[5m])[1h:1m])` theo ba lớp thời gian.
18. Alert `for: 2m` được đánh giá mỗi 30 giây có nhất thiết firing đúng sau 120.000 ms không? Vì sao?
19. Dashboard 24 giờ có 5.000 series và step 1 phút trả xấp xỉ bao nhiêu điểm?
20. Nêu một runbook phân biệt “không được scrape”, “cửa sổ thiếu samples” và “Graph step bỏ qua dữ liệu đã có”.

**Đáp án định hướng:**

1. S là lịch lấy raw samples; W là cửa sổ hàm; Δ là mốc đánh giá đồ thị; E là cadence rules.
2. Khoảng một sample vì biên trái mở; rate cần ít nhất hai samples.
3. Các mốc `12:00:15`, `:30`, `:45` và `12:01:00`.
4. `(60×60)/30 + 1 = 121` điểm.
5. Step chỉ chạy query nhiều lần hơn, không đổi lịch scrape.
6. W dài làm rate ổn định hơn nhưng mượt hơn, che biến động ngắn.
7. Không; chỉ tìm max trong samples thực sự được thu thập.
8. `max_over_time(gauge[1m])`, với W bao phủ sample đỉnh.
9. Rate xem cả cửa sổ và ngoại suy; irate xem hai samples cuối.
10. W tính quá ngắn so với S thực tế, rate có thể rỗng.
11. `max(30+15, 4×15) = 60s`.
12. Vì đây là biến riêng của Grafana, Prometheus không thay giá trị hộ.
13. Đường bậc thang/lặp cùng mẫu recording rule trong lookback.
14. Không; up=0 khi scrape thất bại vẫn là một sample.
15. Lookback tìm mẫu gần nhất; stale marker có thể làm series biến mất trước giới hạn lookback.
16. Một cái là W dữ liệu tại mỗi lần tính; một cái là R số giờ/phút của cả biểu đồ.
17. Rate nhìn 5 phút raw samples, subquery chạy mỗi 1 phút trong 1 giờ, max lấy kết quả lớn nhất.
18. Không; lịch evaluation, scrape, pending time và tải thực tế tạo độ lệch.
19. Khoảng `5.000 × 1.441 = 7.205.000` điểm.
20. Kiểm tra `up`/targets; `count_over_time`/W; cuối cùng Graph step và instant vs range function.

## 16. Checklist và tài liệu tham khảo chính thức

Checklist trước khi chốt một dashboard hoặc alert:

- [ ] Đã biết scrape interval **thực tế của target** và job override nếu có.
- [ ] Query `rate()/increase()` có cửa sổ đủ samples, không quá ngắn hoặc quá dài so với mục đích.
- [ ] Counter reset được xử lý bằng `rate` trước aggregation; Gauge không dùng `rate` tùy tiện.
- [ ] Graph step phù hợp khoảng hiển thị/pixel width; không ngộ nhận step là scrape interval.
- [ ] Đã đối chiếu dữ liệu raw, timestamps, staleness và lookback khi có gaps.
- [ ] Grafana data source Scrape interval, per-query Min step và `$__rate_interval` được cấu hình phù hợp.
- [ ] Recording/alerting rule dùng **cửa sổ cố định**, có evaluation interval và `for` phù hợp mục tiêu.
- [ ] Nếu truy vấn dùng subquery, đặt độ phân giải con rõ ràng để tránh tải lớn bất ngờ.
- [ ] Không kết luận “không có spike” khi scrape có thể bỏ lỡ sự kiện ngắn.
- [ ] Đã cân nhắc số series, samples, output points, storage/CPU và giới hạn quyền truy vấn.

Tài liệu để đối chiếu hành vi Prometheus/Grafana theo phiên bản đang vận hành:

- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — instant/range selectors, các biên thời gian, offset, subquery và lookback.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — rate, irate, increase, các hàm _over_time và ngoại suy.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/) — `/api/v1/query_range` với `start`, `end` và `step`.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/) — lịch rule evaluation và recording series.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — ngữ nghĩa `for` và evaluation.
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/) — `$__interval`, `$__rate_interval` và công thức chọn cửa sổ.
- [Grafana — Troubleshoot Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/) — lỗi scrape interval mismatch và query inspector.

**Kết luận học tập:** **scrape interval quyết định khi nào có raw samples; cửa sổ `[W]` quyết định hàm dùng bao nhiêu lịch sử ở mỗi lần tính; query step quyết định biểu đồ lấy kết quả ở những thời điểm nào**. Recording rules, lookback và Grafana refresh có lịch riêng. Khi một đồ thị “mất dữ liệu”, hãy kiểm tra ba nhịp **S → W → Δ** trước khi thay đổi cấu hình hoặc kết luận ứng dụng có sự cố.
