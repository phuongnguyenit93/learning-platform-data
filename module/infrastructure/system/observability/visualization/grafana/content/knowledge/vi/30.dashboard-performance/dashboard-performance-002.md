# Chọn chu kỳ làm mới phù hợp với nhu cầu cùng độ trễ dữ liệu

Một dashboard Grafana hiển thị chỉ số **HTTP 5xx** mới cách đây hai phút có thể khiến người trực nghi ngờ “dashboard đang bị chậm”. Phản xạ thường gặp là đổi **Auto refresh** từ 1 phút xuống 5 giây. Nhưng nếu Prometheus chỉ scrape mỗi 30 giây, remote-write mất thêm 45 giây, hoặc Loki/Tempo chưa ingest sự kiện mới, thì refresh 5 giây chủ yếu tạo thêm truy vấn, **không đưa dữ liệu mới lên sớm tương ứng**. Ngược lại, dashboard có dữ liệu cập nhật mỗi 10 giây nhưng để refresh 10 phút có thể khiến người trực phản ứng muộn trước sự cố.

Bài học thuộc chương **Hiệu năng dashboard** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Phạm vi học tập là thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces từ Prometheus, Loki, Tempo** hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Trọng tâm bài này là **chọn chu kỳ làm mới phù hợp với nhu cầu cùng độ trễ dữ liệu**, cân bằng ba mục tiêu: **độ tươi hữu ích**, **chi phí truy vấn** và **tính đúng đắn khi phân tích**.

> **Nguyên tắc:** Chọn refresh interval dựa trên **tốc độ dữ liệu mới thực sự có thể xuất hiện**, **mức chậm tối đa người xem chấp nhận** và **khả năng backend chịu được tải**. Refresh nhanh không thay thế scrape, ingest, rule evaluation hoặc alerting. Luôn đo **event-to-visible latency** và hiệu năng truy vấn, không quyết định chỉ bằng cảm giác “biểu đồ chưa chạy”.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **dashboard refresh interval**, manual refresh, Grafana Auto interval, live rendering và refresh được điều khiển ở nguồn dữ liệu.
2. Phân biệt **scrape interval**, rule evaluation interval, ingestion/remote-write delay, query step, PromQL range window và dashboard time range.
3. Mô tả thời điểm một sự kiện trở thành điểm dữ liệu có thể truy vấn và có thể nhìn thấy trong Grafana.
4. Ước lượng độ trễ bổ sung do dashboard refresh bằng một mô hình có giả định rõ.
5. Chọn chu kỳ phù hợp cho **on-call overview, NOC screen, incident troubleshooting, logs, traces, daily jobs và báo cáo dài hạn**.
6. Dùng đúng `$__interval` và `$__rate_interval` cho Prometheus, tránh rút ngắn cửa sổ `rate()` theo chu kỳ refresh.
7. Hiểu khi nào **Now delay** giúp loại bỏ phần đuôi dữ liệu chưa hoàn tất và khi nào nó gây cảm giác chậm giả.
8. Ước tính số yêu cầu query mỗi phút từ số panels, targets, người xem và interval.
9. Dùng Query inspector/Stats và Explore để đánh giá duration, data volume, errors và độ tươi dữ liệu.
10. Nhận biết sự khác nhau giữa **No data, zero, stale, query timeout, clock skew và ingestion delay**.
11. Phân tích sự khác biệt giữa Prometheus metrics, Loki logs và Tempo traces trong một dashboard nhiều tín hiệu.
12. Không nhầm Auto refresh của dashboard với **Grafana-managed alert evaluation** hoặc recording rules.
13. Cấu hình refresh trong UI và nhận diện cấu hình liên quan trong dashboard JSON và Grafana server.
14. Thiết kế lab đo độ trễ end-to-end, so sánh refresh intervals và đưa ra quyết định có thể giải thích được.
15. Lập checklist an toàn trước khi bật auto-refresh liên tục cho nhiều người xem.

## 2. Các đồng hồ thời gian cần phân biệt

Để không chọn sai refresh, hãy gọi đúng tên từng khoảng thời gian.

| Ký hiệu | Thông số | Ai điều khiển? | Ví dụ |
|---|---|---|---|
| **R** | Dashboard auto-refresh interval | Người dùng/cấu hình Grafana, bị giới hạn bởi policy server | 30 s |
| **S** | Prometheus scrape interval | Cấu hình scrape của Prometheus/agent | 15 s hoặc 30 s |
| **E** | Evaluation interval của recording/alert rules | Backend rule engine | 30 s |
| **L** | Data ingestion/transport latency | Collector, remote write, Loki/Tempo pipeline, backend | p95 20 s |
| **Q** | Query duration | Backend, Grafana proxy, network, query complexity | p95 2 s |
| **Δ** | Query step / output sample spacing | Grafana query settings, time range, backend | 15 s / 1 m |
| **W** | Range-vector/window cho `rate()`, `increase()` hoặc LogQL range | Query author và macro | 5 m |
| **T** | Dashboard time range | Time picker, dashboard default, URL | Last 1 h |
| **D** | Now delay / end-time shift | Dashboard time settings | 1 m |

**Các đại lượng này không hoán đổi được.** Chọn `R = 5s` không làm `S = 30s` thành 5 giây; thay đổi `Δ` không có nghĩa dữ liệu được scrape thường xuyên hơn; thay đổi `W` có thể đổi chính cách tính metric, không phải chỉ tốc độ hiển thị.

### 2.1. Refresh interval R

R là chu kỳ dashboard thực hiện refresh theo chế độ auto của giao diện. Nó ảnh hưởng **tần suất yêu cầu dữ liệu mới**, không trực tiếp điều khiển hệ thống thu thập telemetry.

### 2.2. Scrape interval S

Prometheus pull metrics theo scrape schedule. Một event xảy ra ngay sau scrape có thể phải chờ tới scrape tiếp theo mới được phản ánh trong metric đã thu thập.

### 2.3. Ingestion delay L

Dữ liệu có thể đi qua agent, queue, batch exporter, remote write, distributor, ingester và index trước khi truy vấn được. Nếu pipeline này chậm, refresh dày không bỏ qua được các bước đó.

### 2.4. Query step Δ

Grafana có thể yêu cầu Prometheus trả một điểm theo mỗi bước 15s, 30s hoặc 1m trên đồ thị. Step quyết định **độ phân giải kết quả**, không phải thời gian giữa hai lần Grafana chạy lại query.

### 2.5. Range window W

PromQL `rate(counter[5m])` dùng lịch sử 5 phút để ước lượng tốc độ. W khác R và Δ. Dù refresh mỗi 10 giây, công thức vẫn dùng cửa sổ 5 phút ở mỗi lần tính.

## 3. Dòng thời gian: từ sự kiện đến điểm nhìn thấy

~~~mermaid
flowchart LR
    A["Sự kiện tại ứng dụng<br/>event time"] --> B["Instrumentation / exporter"]
    B --> C["Scrape hoặc push / batch"]
    C --> D["Transport + ingestion"]
    D --> E["Dữ liệu sẵn sàng query"]
    E --> F["Grafana refresh<br/>đến lượt query"]
    F --> G["Query + render"]
    G --> H["Người xem nhận tín hiệu"]
~~~

Ví dụ giả định một counter `http_requests_total` tăng ở ứng dụng vào lúc 10:00:01:

1. Prometheus vừa scrape lúc 10:00:00, lần kế tiếp dự kiến là 10:00:30.
2. Scrape lúc 10:00:30 lấy được counter mới.
3. Nếu query chạy qua remote-write store, bản cập nhật chỉ query được sau một độ trễ truyền/ingest nhất định.
4. Grafana có thể vừa refresh trước khi dữ liệu sẵn sàng, nên phải chờ chu kỳ R tiếp theo.
5. Query và trình duyệt cần thêm thời gian hoàn tất/render.

**Không có một đồng hồ R duy nhất quyết định độ trễ end-to-end.**

### 3.1. Mô hình gần đúng

Trong ví dụ đơn giản có scrape định kỳ, dữ liệu được ingest ổn định, query không lỗi, thời gian quan sát thêm có thể được mô hình hóa:

\[
\text{Event-to-visible} \approx \text{Wait-to-scrape} + \text{Ingest lag} + \text{Wait-to-refresh} + \text{Query/render time}
\]

Ở điều kiện lý tưởng:
- `Wait-to-scrape` nằm trong khoảng 0 đến S, nếu không mất lần scrape.
- `Wait-to-refresh` nằm trong khoảng 0 đến R, nếu dashboard mở và lịch refresh chạy đều.
- Query/render time thay đổi theo tải.

Do đó một **giới hạn trực giác**, không phải SLA chính thức, là xấp xỉ `S + L + R + Q` cộng jitter. Khi có clock skew, sampling, dropped telemetry, retry, queueing, caches hoặc browser throttling, độ trễ có thể lớn hơn rất nhiều.

### 3.2. Vì sao không cộng máy móc các số p95?

`p95(S) + p95(L) + p95(Q)` **không tự cho p95 end-to-end**: phân phối và sự phụ thuộc giữa các giai đoạn có thể khác nhau. Muốn tuyên bố SLA quan sát, phải đo trực tiếp từ event timestamp đến lúc dữ liệu hiển thị hoặc được truy vấn thành công.

### 3.3. Minh họa bằng con số

Giả sử:
- S = 30 s.
- L thường 20 s.
- R = 60 s.
- Q và render = 2 s.

Trong lần xảy ra gần bất lợi, tín hiệu có thể mất khoảng `30 + 20 + 60 + 2 = 112` giây mới xuất hiện. Đổi R từ 60 s xuống 10 s chỉ giảm **phần chờ refresh**, không làm S và L biến mất. Nếu thay R xuống 5 s nữa, mức cải thiện tối đa lý thuyết của chính phần refresh chỉ 5 s trong khi số query có thể tăng gấp đôi.

## 4. Chọn refresh theo nhu cầu ra quyết định

Bắt đầu từ **câu hỏi vận hành**, không bắt đầu từ dropdown 5s/10s/30s.

### 4.1. Dashboard dùng để làm gì?

- **Phát hiện sớm sự cố:** cần thấy thay đổi đủ nhanh để triage.
- **Quan sát sự cố đang diễn ra:** cần theo dõi tác động sau khi can thiệp.
- **Điều tra lịch sử:** tập trung độ chính xác và khả năng tái lập, ít cần refresh.
- **Theo dõi nghiệp vụ định kỳ:** cập nhật theo phút/giờ/ngày tùy lịch công việc.
- **Trình chiếu NOC/TV:** nhiều người có thể mở lâu, cần cân bằng tính mới và tải.
- **Báo cáo tuần/tháng:** thường không cần auto-refresh.

### 4.2. Định nghĩa nhu cầu thành số đo

Thay vì “cập nhật nhanh”, hãy viết:
- “Tín hiệu vận hành phải có thể quan sát trong khoảng 2 phút kể từ khi phát sinh, ở điều kiện pipeline bình thường.”
- “Dashboard chỉ cần thể hiện batch thành công trong vòng 15 phút sau scheduled run.”
- “Khi điều tra, người trực sẵn sàng refresh thủ công ở mốc cần kiểm chứng.”

Từ đó xác định **freshness budget** dành cho refresh sau khi trừ độ trễ thu thập/ingest/query.

### 4.3. Đừng biến dashboard thành detector duy nhất

Ngay cả nếu chọn R = 10s, dashboard vẫn cần có người xem, truy vấn phải chạy và dữ liệu phải tồn tại. **Alert rules** là kênh phát hiện không phụ thuộc người đang nhìn dashboard. Chọn R cho trải nghiệm người xem; chọn evaluation interval của alert riêng theo kiến trúc cảnh báo.

## 5. Vì sao refresh quá nhanh đôi khi không cho thêm thông tin?

Một series Prometheus được scrape mỗi 30 giây thường không có sample mới sau mỗi 5 giây. Refresh 5 giây khiến Grafana query lặp lại nhiều lần trên dữ liệu gần như giống nhau.

### 5.1. Query trả cùng mẫu

Ví dụ `up{job="checkout"}` được scrape mỗi 30 giây. Nếu R = 5s, giữa hai lần scrape có thể có khoảng 6 lần refresh nhưng chưa có sample mới. Đường biểu diễn có thể dịch vì evaluation time/range, nhưng điều đó **không chứng minh backend đã có quan sát mới**.

### 5.2. Query dùng `time()` có thể thay đổi dù metric không đổi

~~~promql
time() - app_scheduled_job_last_success_timestamp_seconds{job="daily-report"}
~~~

Giá trị “tuổi của lần thành công cuối” tăng theo thời gian evaluation, kể cả khi scheduler không chạy lần mới. **Số trên Stat thay đổi không đồng nghĩa có dữ liệu đo mới**.

### 5.3. Truy vấn giống nhau vẫn có chi phí

Kể cả có caching, browser và Grafana vẫn phát sinh công việc mạng, kiểm soát request, render và xử lý results. Nếu nhiều panels và người xem, chi phí có thể đáng kể; caching chỉ giảm phần được cache hiệu quả.

### 5.4. Hệ quả giao diện

Refresh dày có thể làm:
- Tooltip đang mở bị cập nhật hoặc đóng.
- Biểu đồ bị rerender trong khi người dùng kiểm tra.
- Query mới hủy query đang chờ ở một số luồng UI.
- Browser lag khi panels có nhiều series.
- Người trực nhầm dao động do query window với biến động hệ thống.

## 6. Vì sao refresh quá chậm cũng nguy hiểm?

Nếu dữ liệu đã query được sau 10 giây nhưng dashboard chỉ refresh mỗi 5 phút, màn hình có thể giữ trạng thái cũ lâu hơn khả năng backend thực tế.

### 6.1. Tình huống

- Application error rate tăng lúc 14:00:00.
- Dữ liệu có ở Prometheus lúc 14:00:30.
- Dashboard auto-refresh 5 phút vừa chạy lúc 14:00:20.
- Người trực chưa refresh thủ công.

Màn hình có thể không thấy xu hướng lỗi mới cho tới gần 14:05:20 dù backend đã có dữ liệu. Alerting độc lập có thể phát tín hiệu sớm hơn nếu được cấu hình đúng.

### 6.2. Phân biệt nhu cầu nhìn nhanh và phân tích sâu

Dashboard overview on-call có thể cần R = 30s hoặc 1m. Dashboard phân tích 30 ngày thường cần R = Off và manual refresh theo yêu cầu. Một con số R chung cho mọi dashboard là lựa chọn kém.

## 7. Heuristic chọn R có cơ sở

Không có công thức tối ưu tuyệt đối, nhưng có thể làm theo thứ tự:

1. Đo **S** và chu kỳ thực dữ liệu mới sinh ra.
2. Đo **L** p50/p95/p99 giữa event và backend queryable.
3. Đo **Q** của những query nặng nhất trong dashboard.
4. Xác định **B**: độ trễ thêm tối đa mà người xem chấp nhận sau khi dữ liệu đã queryable.
5. Xác định **C**: ngân sách query/CPU/network của datasource và Grafana.
6. Chọn R không lãng phí quá nhiều chu kỳ vào cùng một sample và không vượt mức chờ B.
7. Thử tải thực ở nhiều viewers, đo lại và điều chỉnh.

### 7.1. Điều kiện có thể xung đột

- Nếu R quá dài, trải nghiệm cập nhật chậm.
- Nếu R quá ngắn, query load tăng.
- Nếu L đã lớn, tăng R không chữa được độ trễ ingest.
- Nếu Q rất dài, tăng tần suất có thể khiến queries chồng chéo hoặc hủy nhau.

Khi yêu cầu thời gian không khả thi, **cải thiện thu thập, ingestion, query và alerting** thay vì ép R xuống cực thấp.

### 7.2. Gợi ý tương đối, không phải quy định cứng

| Mối quan hệ | Hàm ý |
|---|---|
| R nhỏ hơn nhiều so với S | Nhiều refresh lặp cùng dữ liệu |
| R nhỏ hơn rất nhiều so với L | Có thể vẫn chờ pipeline dữ liệu; cân nhắc giảm tần suất |
| R gần Q p95 | Nguy cơ truy vấn chưa xong trước lần refresh tới |
| R quá lớn so với freshness budget | Người xem nhận tín hiệu trễ không cần thiết |
| T rất dài và Δ lớn | Tăng refresh thường ít cải thiện giá trị phân tích |
| Backend đang quá tải | Ưu tiên giảm R frequency, query count/cardinality và range |

Không phải lúc nào `R >= L` mới đúng; với một số trường hợp cần giảm tối đa phần chờ sau ingest, R có thể ngắn hơn L. **Điều quan trọng là thử được lợi ích mới so với chi phí**.

## 8. Prometheus: scrape interval và sự tươi mới của metrics

Prometheus phổ biến dùng `scrape_interval` như 15s, 30s hoặc 1m; con số thực phụ thuộc scrape job và agent.

### 8.1. Xác định scrape cadence thật

Không suy từ cài đặt Grafana nếu Prometheus thực scrape khác. Kiểm tra backend/config được cấp quyền, metadata target và chuỗi sample thực. Grafana Prometheus datasource có tùy chọn **Scrape interval** cần phản ánh lịch scrape thật để chọn query step/rate window.

### 8.2. Dùng `up` hiểu đúng

~~~promql
up{job="checkout"}
~~~

- `1`: scrape target gần nhất thành công.
- `0`: scrape target thất bại.
- Không có series: có thể target chưa được phát hiện hoặc dữ liệu không có, **không đồng nghĩa 0**.
- `up=1` không chứng minh chức năng người dùng khỏe.

Một dashboard refresh 5s vẫn có thể hiển thị giá trị `up` cuối trong lúc scrape mới chưa diễn ra.

### 8.3. Sample timestamp vs event timestamp

Prometheus sample timestamp thường liên quan thời điểm scrape/evaluation; application event có thể xảy ra sớm hơn. Nếu muốn theo dõi độ trễ nghiệp vụ, nên instrument event timestamp gauge phù hợp chứ không chỉ dùng tuổi sample.

### 8.4. Chọn R cho metric 30s scrape

Nếu S = 30s và người trực cần cập nhật khoảng một phút, R = 30s hoặc 1m thường đáng thử hơn 5s. Nếu có yêu cầu đặc biệt dưới một phút, cần đo L và Q để thấy lựa chọn 10–15s thực sự mang lại lợi ích hay chỉ tải.

## 9. PromQL: refresh khác `$__interval` và `$__rate_interval`

Trong dashboard Grafana, các macro làm người mới dễ trộn nhiều “interval”.

### 9.1. `$__interval`

`$__interval` liên quan time range và độ phân giải biểu đồ/query, thường xấp xỉ:

\[
\Delta \approx \frac{\text{Dashboard time range}}{\text{Mục tiêu số data points}}
\]

Mục tiêu điểm thường liên quan chiều rộng panel và Max data points; Min interval/Min step có thể đặt giới hạn. **Nó không có nghĩa bao lâu Grafana refresh một lần**.

### 9.2. `$__rate_interval`

Grafana cung cấp `$__rate_interval` cho PromQL `rate()` và `increase()`. Trong ngữ cảnh query Prometheus, tài liệu mô tả:

\[
\text{rate interval} = \max(\$__interval + S,\; 4S)
\]

Ở đây S là scrape interval được nhận từ per-query Min step nếu có, hoặc datasource Scrape interval. Đây là heuristic giúp cửa sổ đủ dài để tính rate, **không phải lịch refresh**.

### 9.3. Ví dụ đúng cho throughput

~~~promql
sum by (service) (
  rate(http_requests_total{
    env="prod",
    service="checkout"
  }[$__rate_interval])
)
~~~

Nếu S = 30s, cửa sổ `$__rate_interval` thường tối thiểu 2m theo công thức trên. Chọn R = 10s không làm rate window thành 10s.

### 9.4. Tránh cửa sổ `rate()` quá ngắn

~~~promql
sum(
  rate(http_requests_total{service="checkout"}[10s])
)
~~~

Khi scrape mỗi 30s, cửa sổ 10s có thể không đủ hai samples, khiến kết quả No data. **Không sửa lỗi này chỉ bằng tăng refresh**; sửa range window/scrape settings và xác nhận metric có dữ liệu.

### 9.5. Với recording rules và alert rules

`$__rate_interval` là macro của Grafana trong dashboard/query context, không phải lựa chọn an toàn khi viết Prometheus recording/alerting rules ngoài Grafana. Với rule engine riêng, dùng cửa sổ cố định phù hợp, ví dụ `[5m]`.

### 9.6. Min step khác Min refresh interval

- **Min step** của Prometheus query tác động sampling interval và một phần tính `$__rate_interval`.
- **Min interval** của panel tác động độ phân giải query.
- **min_refresh_interval** của Grafana server giới hạn việc người dùng yêu cầu dashboard auto-refresh quá thường xuyên.

Không tăng Min step để mong dashboard refresh chậm hơn, và không giảm server min refresh để sửa query rate bị thiếu samples.

## 10. Khi nào một giá trị “mới” vẫn là dữ liệu cũ?

### 10.1. Giá trị được evaluate lại

PromQL có thể evaluate `time()` ở mỗi lần query; kết quả tính toán có thể khác dù metric đầu vào không đổi.

### 10.2. Thay đổi ở query range

Một chuỗi `rate(counter[$__rate_interval])` có thể thay đổi vì cửa sổ trượt theo thời gian, không nhất thiết vì counter vừa nhận sample mới.

### 10.3. Cache và downsampling

Backend như Thanos/Mimir hoặc hệ thống proxy/cache có thể phục vụ dữ liệu đã cache hoặc downsampled. Refresh không đảm bảo query tới một bản sample mới nếu pipeline/retention tier chưa thay đổi.

### 10.4. Dữ liệu bị delayed

Một metric có timestamp cũ được ingest muộn có thể xuất hiện trong khoảng lịch sử khi refresh, nhưng không hiện ở phần “now” người đọc mong đợi. Phải nhìn cả **timestamp của dữ liệu** và **thời điểm nó trở nên queryable**.

## 11. Loki: log event time và ingestion delay

Loki tiếp nhận log qua agent/collector/pipeline, có thể thêm bước parse, relabel, batch, retry và index.

### 11.1. Hai mốc thời gian

- **Event time:** timestamp gắn với log event.
- **Ingestion/queryable time:** lúc backend đã nhận/index đủ để truy vấn.

Một log ghi lúc 12:00:00 có thể tới Loki lúc 12:01:15. Nếu chỉ nhìn dashboard lúc 12:00:30 và kết luận “không có lỗi”, rất dễ sai.

### 11.2. Ví dụ LogQL

~~~logql
{env="prod", service="checkout"} |= "error"
~~~

Đây là log query. Nếu pipeline ingest trễ 60s, việc refresh panel logs mỗi 5s không thể khiến các log chưa đến Loki xuất hiện.

### 11.3. Log rate và range window

~~~logql
sum by (service) (
  rate({env="prod", service="checkout"} |= "error" [5m])
)
~~~

`[5m]` là cửa sổ tính tốc độ log entries/s. Nó **không phải** dashboard refresh interval. Nếu R = 30s, Grafana tính lại rate trên cửa sổ 5m mỗi 30s khi auto refresh hoạt động.

### 11.4. Tại sao log panels thường tốn hơn một Stat metric?

Query raw logs có thể đọc nhiều dòng, parse structured fields, trả text payload và xử lý sắp xếp. Điều đó không đúng với mọi cấu hình, nhưng đủ để yêu cầu đo Q, lượng dữ liệu trả về và giới hạn dòng. Đừng cho rằng “logs luôn nhẹ” khi tăng refresh.

### 11.5. Kiểm tra thứ tự timestamp

Khi có độ trễ ingest, một log mới được tìm thấy có timestamp cũ hơn sự kiện đang xem. Dùng Explore với cùng time range và labels, kiểm tra event timestamp, time zone và lựa chọn order/direction của query.

## 12. Tempo: trace export, sampling và khả năng tra cứu

Tempo thường nhận spans qua OpenTelemetry Collector hoặc pipeline tương đương. Spans có thể được batch/export sau khi request kết thúc hoặc theo lịch collector; indexing/search cũng có độ trễ.

### 12.1. Trace không nhất thiết có ngay sau request

Nếu request kết thúc lúc 12:00:00, Collector có thể chưa gửi span ngay. Dashboard/Explore query lúc 12:00:05 chưa thấy trace không đủ để kết luận tracing hỏng.

### 12.2. Sampling là một vấn đề độc lập

Nếu hệ thống sampling traces, một request cụ thể có thể **không được giữ** theo policy. Refresh 1s hay 1m cũng không tạo ra trace bị bỏ bởi sampling.

### 12.3. TraceQL minh họa

~~~traceql
{
  resource.service.name = "checkout"
  && duration > 500ms
}
~~~

Nếu backend chưa nhận/index spans, query có thể chưa trả đúng trace mới nhất. Cần kiểm tra pipeline và trace ID cụ thể khi được phép.

### 12.4. Derived signals từ traces còn có thể trễ hơn

Service graphs hoặc span-derived metrics có thể được tính từ traces qua một pipeline khác. Phải đo độ trễ của **từng tín hiệu**, không lấy Tempo trace ingestion latency làm đại diện chắc chắn cho metrics được sinh từ traces.

### 12.5. Chọn R theo cách điều tra

Danh sách trace search thường được người trực query theo chủ đích. Refresh liên tục truy vấn trace search nặng có thể không cần thiết; **manual refresh trong Explore** sau khi chờ pipeline ingest có thể hiệu quả hơn.

## 13. Đặt Prometheus, Loki và Tempo cạnh nhau

| Khía cạnh | Prometheus | Loki | Tempo |
|---|---|---|---|
| Nguồn dữ liệu | Metrics, phần lớn qua scrape hoặc ingestion compatible | Log events | Spans/traces |
| Nơi có delay | Scrape, remote write, rule evaluation, query storage | Agent, batch, push, ingest/index | Span completion, collector batch, sampling, ingest/index |
| Refresh nhanh hơn có làm dữ liệu đến sớm? | Không | Không | Không |
| Query điển hình | `rate()`, instant/range vector | Log stream hoặc LogQL metric query | Trace lookup/TraceQL |
| Sai lầm phổ biến | R quá nhỏ so với S, rate window quá ngắn | Nhầm log ingestion delay với no errors | Nhầm sampling/ingest lag với không có trace |
| Kiểm tra | Prometheus Explore, sample timestamps | Loki Explore, event time | Tempo Explore, trace ID |
| Chu kỳ nên chọn | Phụ thuộc S, L, Q và yêu cầu vận hành | Phụ thuộc L, query cost và thời gian incident | Thường manual/specific query cho chi tiết; tự động khi thật sự có nhu cầu |

### 13.1. Một dashboard có nhiều latency budgets

Đặt metrics, logs và traces trên cùng dashboard không làm ba nguồn có cùng tốc độ cập nhật. Metrics có thể thấy sau 20s, logs sau 60s và traces sau 90s. Một R chung 10s không thể ép ba nguồn đồng bộ.

### 13.2. Giữ ngữ cảnh khi chuyển tín hiệu

Khi metrics báo p95 tăng:
1. Ghi đúng time range của metric.
2. Chờ và truy vấn Loki theo event time, có thể nới cửa sổ khi biết ingest delay.
3. Tra Tempo theo trace ID/TraceQL phù hợp.
4. Không vội kết luận “không có logs/traces” nếu pipeline của chúng có độ trễ đo được.

## 14. Auto refresh trong giao diện Grafana

Theo tài liệu Grafana, dashboard có **Refresh dashboard** và **Auto refresh control** riêng.

### 14.1. Manual refresh

Chọn biểu tượng **Refresh dashboard** để chủ động chạy lại queries và cập nhật panels. Manual refresh hữu ích khi:
- Đang xác minh sau deploy.
- Phân tích range lịch sử.
- Cần tránh tải tự động.
- Đang mở dashboard chỉ thỉnh thoảng.

Một lần manual refresh không thay cấu hình auto interval của dashboard.

### 14.2. Auto refresh

Mở dropdown bên cạnh Refresh và chọn khoảng chu kỳ như 30s, 1m hoặc 5m (các lựa chọn có thể được tùy chỉnh theo dashboard/server). Khi bật, Grafana định kỳ refresh theo chính sách và trạng thái session.

### 14.3. Mặc định không bật không đồng nghĩa không bao giờ có query

Tài liệu **Use dashboards** hiện hành nói Grafana **không tự động auto-refresh dashboard mặc định**. Tuy nhiên, panels, variables, Explore, live updates hoặc tương tác khác vẫn có thể phát sinh queries theo hành vi tương ứng. Không diễn giải “Auto refresh Off” thành “Grafana tuyệt đối không truy vấn”.

### 14.4. Auto interval

Lựa chọn **Auto** có thể chọn chu kỳ dựa trên **query time range và độ rộng cửa sổ trình duyệt**; range ngắn thường refresh thường xuyên hơn, range dài ít thường xuyên hơn. Đây là cơ chế hiển thị/tối ưu hóa, **không phải bộ đo ingestion latency**.

### 14.5. Kiểm tra hành vi theo phiên bản

Độ trễ tab nền, browser throttling, live mode và policy Grafana có thể khác theo phiên bản. Nếu dashboard chạy trên TV hoặc browser kiosk, đo actual refresh cadence thay vì mặc định mỗi lần sẽ đúng lịch tuyệt đối.

## 15. Tùy chỉnh danh sách chu kỳ và giới hạn tối thiểu

Dashboard settings thường cho phép chỉnh các lựa chọn Auto refresh cho người xem.

### 15.1. Các bước trong UI

1. Mở dashboard bằng tài khoản có quyền chỉnh sửa.
2. Chọn **Edit**.
3. Mở **Dashboard options → View all settings**.
4. Trong **General → Time options**, tìm **Auto refresh**.
5. Nhập danh sách intervals được phép, ví dụ 30s, 1m, 5m, 15m.
6. Cân nhắc **Now delay** nếu pipeline có độ trễ đã biết.
7. Lưu thay đổi và mở lại dashboard.
8. Kiểm tra dropdown Refresh chỉ có các options mong muốn.
9. Xác minh interval thực được áp dụng khi chọn.
10. Tải lại bằng tài khoản Viewer để kiểm tra quyền và trải nghiệm.

Tên menu có thể thay đổi ở các phiên bản Grafana.

### 15.2. Server `min_refresh_interval`

Trong Grafana server configuration:

~~~ini
[dashboards]
min_refresh_interval = 30s
~~~

Cấu hình này **giới hạn người dùng đặt auto refresh nhỏ hơn mức tối thiểu được chỉ định**. Theo tài liệu Grafana hiện hành, giá trị default của server là **5s**, nhưng admin có thể nâng lên để bảo vệ backend. Đây là cấu hình server, không phải setting đổi scrape interval của Prometheus.

### 15.3. Dashboard không thể tự vượt giới hạn server

Nếu UI cho chọn một interval nhưng server policy yêu cầu dài hơn, cần tuân thủ effective minimum của instance. Không tìm cách hạ minimum hoặc dùng hack URL để vượt chính sách tải truy vấn.

### 15.4. Thiết kế các lựa chọn hợp lý

- Dashboard metrics on-call: có thể cung cấp 30s, 1m, 5m.
- Dashboard logs/trace-heavy: 1m, 5m, 15m hoặc Off.
- Dashboard weekly trend: 15m, 1h và Off; thường Off là đủ.

Đây chỉ là ví dụ review ban đầu; luôn dựa trên S/L/Q và nhu cầu thật.

## 16. Now delay: xử lý phần đuôi dữ liệu chưa kịp đến

Grafana dashboard time settings có **Now delay**, cho phép lùi mốc “now” khi chọn time range tương đối để tránh vùng chưa có dữ liệu do aggregation/ingestion trễ.

### 16.1. Ví dụ

Dashboard chọn **Last 1h → now** và đặt Now delay = 1m. Khi truy vấn ở 12:00, mốc “now” logic có thể được lùi về khoảng 11:59. Đường dữ liệu mới nhất bên phải không hiển thị cho tới khi hết phần trễ đã chủ động chừa.

### 16.2. Khi Now delay hữu ích

- Backend thường hoàn tất aggregation sau ~1 phút.
- Metrics được tạo bởi batch/recording pipeline có finalization delay.
- Người xem cần đồ thị có dữ liệu đầy đủ, ít “đứt” ở cuối.
- Dashboard dành cho phân tích ổn định hơn là tác chiến từng giây.

### 16.3. Tác dụng phụ

- Người xem sẽ **không thấy điểm mới nhất dù dữ liệu đã sẵn sàng**.
- Now delay quá lớn tạo cảm giác “dashboard luôn chậm”.
- Có thể làm lệch tương quan giữa metrics, logs, traces nếu mỗi nguồn có delay khác nhau.
- Dù R = 10s, end time vẫn bị lùi theo D; refresh không bỏ D.

### 16.4. Không dùng Now delay để chữa mọi No data

Nếu query sai label, datasource lỗi, scrape target down hoặc backend query timeout, Now delay không sửa nguyên nhân. Đầu tiên xác định có thực sự là **dữ liệu cuối đang đến trễ** hay không.

### 16.5. Đổi D cần ghi rõ trên dashboard

Một dashboard ghi “Last 15m” nhưng có Now delay 2m có thể khiến người trực tưởng quan sát đến thời điểm hiện tại. Panel description hoặc dashboard text nên cho biết độ trễ hiển thị có chủ đích nếu nó ảnh hưởng hành động vận hành.

## 17. Time range: tương đối, tuyệt đối và semi-relative

### 17.1. Relative range

`from=now-1h, to=now` là cửa sổ trượt theo thời gian. Auto-refresh giúp cập nhật đầu/cuối range và chạy query mới để xem diễn biến gần hiện tại.

### 17.2. Absolute range

`2026-12-08 14:00 → 14:30` là thời gian cố định cho incident review. Chạy refresh nhiều lần trên range không đổi thường trả cùng dữ liệu, ngoại trừ delayed/backfilled samples hoặc sửa dữ liệu nguồn. **Off + manual refresh** thường là lựa chọn hợp lý.

### 17.3. Semi-relative range

Một đầu mốc cố định, đầu kia là now. Range mở rộng dần; yêu cầu số điểm/step có thể thay đổi theo độ dài cửa sổ. Không tự đặt refresh quá dày khi range đã kéo tới nhiều ngày/tuần.

### 17.4. Panel time override

Một panel có thể override time range hoặc time shift so với dashboard. Nếu panel đang hiển thị hôm qua, refresh 5s ít có ích. Nhưng panel khác cùng dashboard có thể cần dữ liệu hiện tại; khi chọn một R chung, cần cân nhắc **tổng tải** của cả các panels lịch sử.

### 17.5. Thời gian và timezone

Timezone quyết định cách hiển thị timestamp, **không tăng tốc ingest**. Tránh chỉnh timezone để “sửa” dữ liệu bị trễ; kiểm tra đồng hồ hệ thống/collector và timestamp semantics.

## 18. Chi phí truy vấn: ước lượng trước khi bật refresh

Một dashboard có nhiều panels, một panel có nhiều targets. Tải nền có thể tăng theo số người cùng mở dashboard.

### 18.1. Công thức xấp xỉ

\[
\text{Requests/min} \approx \text{Viewers} \times
\text{Panels} \times
\text{Queries/panel} \times \frac{60}{R \text{ (giây)}}
\]

Công thức giả sử mọi viewer và panel đều refresh đều, mỗi target phát một query tương đương. **Đây là mô hình tải sơ bộ**, không phải kết quả đếm HTTP chính xác: Grafana có thể batch requests, cache, hủy requests, tạm dừng panels không hiển thị; variables, annotations và query fan-out có thể tạo thêm tải.

### 18.2. Ví dụ 8 viewers

Giả sử:
- 24 panels.
- Trung bình 2 query targets/panel.
- 8 viewers.
- R = 15s.

\[
24 \times 2 \times 8 \times (60/15) = 1536
\]

Tương đương **1.536 target-query evaluations/phút** trong mô hình đơn giản.

Nếu đổi R = 60s:

\[
24 \times 2 \times 8 \times (60/60) = 384
\]

Còn khoảng **384 evaluations/phút**, ít hơn **4 lần**. Lợi ích độ tươi của 15s phải được chứng minh trước khi chấp nhận chi phí này.

### 18.3. Không phải mọi target có chi phí bằng nhau

Một PromQL instant vector nhỏ có thể nhẹ; một query histogram cardinality cao, Loki regexp trên nhiều streams hoặc TraceQL search rộng có thể nặng hơn nhiều. Bên cạnh query count phải đo:
- Q p50/p95.
- CPU/memory backend.
- Bytes/rows/time series trả về.
- Query queue/timeouts.
- Cache hit ratio nếu có.
- Rendering latency phía browser.

### 18.4. Variable queries và annotations

Một dashboard có query variables auto refresh theo time range có thể phát thêm queries khi thay range hoặc refresh theo cài đặt, tùy variable. Annotation queries có thể chạy theo panel/dashboard behavior. Đừng chỉ đếm số panels rồi kết luận tải bằng 0 khi menu dropdown đứng yên.

## 19. Query duration Q và chu kỳ R

Nếu query thường mất 20s mà dashboard refresh mỗi 10s, người dùng có thể thấy request chưa xong đã có refresh tiếp theo. Kết quả cụ thể phụ thuộc browser/Grafana/backend, nhưng hiệu năng dễ xấu đi.

### 19.1. Heuristic kiểm tra

- R nên cho query nặng có đủ thời gian hoàn tất phần lớn lần chạy.
- Cần quan sát Q p95, không chỉ một lần query may mắn.
- Nếu Q > R thường xuyên, ưu tiên tối ưu query, tăng R, thu hẹp range, giảm series hoặc dùng preaggregation.
- Không chuyển tất cả panels nặng sang chu kỳ rất nhanh để “cập nhật liên tục”.

### 19.2. Không có tỉ lệ cố định áp dụng cho mọi môi trường

Không có quy tắc chắc chắn “R phải bằng 2×Q”. Một hệ thống có caching tốt, query fan-out khác hoặc workload biến động cần được load test riêng. Điều cần tránh là **một chu kỳ gây tải tăng mà không cải thiện freshness**.

### 19.3. Query timeouts

Nếu backend trả timeout, giảm refresh từ 1m xuống 10s làm các retry/requests nhiều hơn. Đầu tiên sửa query hoặc tăng năng lực/timeout theo chính sách; không lấy tốc độ refresh làm thuốc chữa timeout.

## 20. Dùng Query inspector đo thay vì đoán

Grafana **Panel Inspector / Query inspector** có thể cung cấp duration, số query, rows/series, request và response.

### 20.1. Quy trình

1. Mở dashboard.
2. Chọn panel chậm.
3. Mở **Inspect → Query** hoặc vào Panel editor → **Query inspector** tùy version.
4. Chọn tab **Stats**.
5. Ghi query duration, data processing time, number of queries và rows.
6. Mở tab **Query/JSON** để xem query đã nội suy.
7. So sánh time range 15m với 6h/24h.
8. Thử R hiện tại và R dài hơn ở môi trường được phép.
9. Kiểm tra errors, timeouts, warnings.
10. Ghi p95 trên nhiều lần đo hoặc dùng telemetry backend phù hợp, không suy từ một mẫu.

### 20.2. Browser Developer Tools

Với quyền phù hợp, Network tab có thể giúp đếm các yêu cầu, thời gian bắt đầu, response size và thông báo hủy. Chỉ dùng khi được phép, tránh sao chép query results production chứa dữ liệu nhạy cảm.

### 20.3. Explore

Dùng Explore để chạy một query riêng:
- Prometheus: xem `$__rate_interval` thực được nội suy thành gì.
- Loki: phân biệt query log raw và log metric.
- Tempo: kiểm tra TraceQL/trace lookup.

Explore thường hữu ích để tách **lỗi query** khỏi **vấn đề dashboard refresh**.

## 21. Đo độ tươi thực sự của dữ liệu

Muốn chọn refresh theo độ trễ, cần có bằng chứng backend có dữ liệu mới hay chưa.

### 21.1. Sample age trong Prometheus

Ví dụ:

~~~promql
time() - timestamp(up{job="checkout"})
~~~

Biểu thức trả tuổi sample gần nhất của `up` tại evaluation time, nếu series tồn tại. Nó giúp thấy dữ liệu scrape gần đây hay chưa. Nó **không đo chính xác thời điểm business event được sinh**, không tự trả 0 khi series không tồn tại và không thay thế target health.

### 21.2. Event timestamp gauge

Nếu ứng dụng instrument:

~~~text
app_last_successful_event_timestamp_seconds{service="checkout"} 1796712000
~~~

thì truy vấn:

~~~promql
time() - app_last_successful_event_timestamp_seconds{service="checkout"}
~~~

cho biết **thời gian kể từ event cuối**, với điều kiện metric thực sự phản ánh timestamp event. Không nhầm giá trị này với “dữ liệu ingest trễ”: nếu không có event mới, age vẫn tăng ngay cả khi scrape khỏe.

### 21.3. Measure event-to-queryable

Một phép thử đáng tin:
1. Phát event test có timestamp/ID giả trong lab.
2. Ghi `t_event`.
3. Chạy backend query theo cadence giám sát phù hợp và ghi `t_queryable` đầu tiên thấy event.
4. Ghi độ trễ pipeline `t_queryable - t_event`.
5. Mở Grafana, ghi `t_visible` khi panel thực hiện refresh và có event.
6. Phân biệt hai thành phần: **pipeline latency** và **additional display latency**.

Không cần đo bằng sản phẩm thật nếu môi trường không cho phép; sử dụng telemetry mô phỏng hoặc test workload đã được cấp quyền.

### 21.4. Dùng p50/p95/p99 đúng

Thu thập nhiều sự kiện có tải bình thường và tải cao để quan sát phân phối:
- p50 cho trải nghiệm thường gặp.
- p95 cho ngưỡng thông dụng của độ trễ xấu hơn.
- p99 cho tail latency; cần đủ mẫu.
- Max dùng điều tra outliers, không đồng nhất với SLA.

## 22. No data, zero, stale và delayed ingestion

Một dashboard refresh dày có thể làm các lỗi hiển thị xuất hiện thường xuyên hơn nhưng không giúp chúng được chẩn đoán đúng.

| Hiện tượng | Giải thích khả dĩ | Điều cần kiểm tra |
|---|---|---|
| **Zero** | Giá trị đo bằng 0 | Sample có tồn tại thật không |
| **No data** | Query không trả series | Sai labels/time range, chưa ingest hoặc target mất |
| **Stale sample** | Dữ liệu không còn được cập nhật | Scrape/collector health và sample age |
| **Delayed ingestion** | Event xảy ra nhưng chưa queryable | Pipeline/batch/remote-write lag |
| **Query timeout** | Query không hoàn tất | Q, cardinality, backend load |
| **Clock skew** | Timestamp lệch giữa các nguồn | NTP/collector/event timestamp |
| **Partial results** | Một phần targets/queries thiếu | Panel targets, query errors, shard failures |
| **Wrong step/window** | Mẫu quá thưa cho rate/graph | Δ, `$__rate_interval`, S |
| **Now delay quá lớn** | Dashboard cố ý lùi mốc now | Time options D |
| **Cache** | Backend/proxy phục vụ kết quả chưa đổi | Cache TTL, query metadata |

### 22.1. `up=0` khác `absent(up)`

Một target scrape thất bại vẫn có thể có `up=0`. Khi target không còn series, query có thể trả No data. Không map cả hai thành healthy hoặc target down giống nhau nếu mục tiêu vận hành cần phân biệt.

### 22.2. Null gaps không nên được vẽ kín mặc định

Nếu data đến trễ hoặc scrape bị gián đoạn, “Connect null values” có thể tạo đường liên tục che gap. Chỉ nối khi có lý do và ghi rõ assumption.

### 22.3. Đổi refresh không sửa schema

Nếu Loki label là `app` nhưng query dùng `service`, R = 5s vẫn trả No data. Nếu Tempo sampling bỏ trace, refresh không tạo lại span.

## 23. Lựa chọn gợi ý theo loại dashboard

Các giá trị sau là **điểm bắt đầu thử nghiệm**, không phải SLO hay mặc định chính thức Grafana.

| Mục đích | Nhịp dữ liệu giả định | R thử ban đầu | Ghi chú |
|---|---|---|---|
| **On-call service health** | Prometheus scrape 15–30s, ingest lag nhỏ | 30s–1m | Tối ưu queries, dùng alerting độc lập |
| **NOC/TV tổng quan** | Metrics 30s–1m | 1m–5m | Nhiều viewers; kiểm tra tải |
| **Đang xử lý incident** | Dữ liệu mới có thể hữu ích mỗi 15–30s | 15s–30s nếu backend chịu được | Dùng tạm và đo Q/L |
| **Loki raw logs** | Ingest lag 30–90s | 1m–2m hoặc manual | Tránh query nặng lặp quá dày |
| **Tempo trace search** | Export/index lag biến động | Manual, hoặc 1m–5m nếu thật cần | Trace detail theo nhu cầu |
| **Batch job mỗi 15 phút** | Job events cách nhau ≥15m | 5m–15m hoặc manual | Freshness alert riêng |
| **Daily scheduled jobs** | 1 run/ngày | 15m–1h hoặc Off | Đừng refresh 5s để chờ một run/ngày |
| **Weekly capacity dashboard** | Dữ liệu trend dài hạn | Off/manual | Mở range dài, query tốn tài nguyên |
| **Báo cáo incident lịch sử** | Absolute time range | Off/manual | Đảm bảo khả năng tái lập |
| **Dashboard demo có data giả** | Không có live input | Off/manual | Refresh không làm dữ liệu giả đổi |

### 23.1. Vì sao NOC/TV thường cần thận trọng?

TV bật lâu, nhiều màn hình có thể dùng cùng dashboard, một refresh rất nhanh nhân tải liên tục lên backend. Chọn R thấp chỉ khi chi phí đã được thử ở số người xem thực tế.

### 23.2. Vì sao incident có thể dùng R ngắn hơn?

Khi thay đổi cấu hình, rollback hoặc scale service, người trực cần phản hồi sớm. Nhưng nếu backend lag 2 phút thì R = 5s cũng không phù hợp để đánh giá quyết định trong 15s. Cần nắm độ trễ pipeline.

### 23.3. Vì sao daily jobs có thể tắt auto?

Nếu job chạy một lần/ngày, R = 10s nghĩa là 8.640 chu kỳ refresh/ngày trên tab mở liên tục, mà phần lớn không có run mới. Sử dụng alert theo expected cadence và thao tác manual khi cần điều tra thường hợp lý hơn.

## 24. Giám sát queue và scheduled jobs

Một queue có thể có depth thay đổi thường xuyên nhưng oldest-message age tăng liên tục ngay cả khi không có message mới.

### 24.1. Queue depth

~~~promql
sum by (queue) (
  app_queue_messages_ready{env="prod"}
)
~~~

Nếu exporter scrape 30s, refresh 5s không thu được snapshot depth mới mỗi 5s. Chọn R dựa trên queue SLA và sample cadence.

### 24.2. Oldest-message age

~~~promql
max by (queue) (
  app_queue_oldest_message_age_seconds{env="prod"}
)
~~~

Nếu age gauge được exporter tính ở scrape, nó cập nhật theo S; biểu đồ refresh nhanh giữa scrapes vẫn có thể giữ giá trị cũ. Nếu query tính age từ timestamp bằng `time()`, giá trị có thể tăng giữa samples — hãy phân biệt hai cách.

### 24.3. Scheduled-job freshness

~~~promql
time()
-
app_scheduled_job_last_success_timestamp_seconds{env="prod"}
~~~

Tính toán có thể tăng ở mỗi refresh nhưng job thực tế chưa chạy. Alert freshness của scheduler phải theo expected cadence và grace period, **không** dựa vào số giây refresh dashboard.

### 24.4. Warning thresholds và refresh

Thresholds làm màu panel thay đổi khi kết quả query vượt ngưỡng. Chúng không tự đánh thức browser hay gửi alert nếu không có alert rule riêng. R quá chậm có thể khiến màu chậm cập nhật, nhưng không thay thế hệ thống alerting.

## 25. Refresh và cơ chế alerting

Grafana-managed alert rules và Prometheus alerting/recording rules có **lịch evaluation độc lập** với dashboard Auto refresh.

### 25.1. Sai lầm thường gặp

“Đặt dashboard refresh 5s thì alert sẽ phát mỗi 5s” — **không đúng**. Alerting engine chạy theo interval, rule group và pending period của nó.

### 25.2. Hệ quả khi điều tra

- Alert có thể firing trong khi dashboard chưa refresh.
- Dashboard có thể hiển thị thay đổi trước khi alert pending period kết thúc.
- Một alert có thể chậm do ingest/rule evaluation/notification pipeline dù dashboard refresh nhanh.
- Dữ liệu nguồn bị trễ sẽ ảnh hưởng cả dashboard lẫn alert nếu dùng chung backend.

### 25.3. Cần kiểm thử end-to-end

Nếu yêu cầu là “phát hiện và thông báo lỗi trong dưới hai phút”, cần đo event-to-alert-notification latency. Chọn R chỉ giải quyết phần **màn hình đang mở**.

## 26. Auto interval, live updates và browser behavior

### 26.1. Auto không phải AI suy đoán backend latency

Grafana Auto interval chọn mức phù hợp theo time range và browser width theo tài liệu giao diện. Nó không đọc trực tiếp percentile ingestion lag của Loki hay Tempo để quyết định.

### 26.2. Refresh live dashboards

Một số phiên bản có **Refresh live dashboards** để liên tục cập nhật panels khi time range gồm hiện tại. Cấu hình này có thể ảnh hưởng rerender/tooltip. Không mặc định mọi datasource phát live stream; cần kiểm chứng chức năng trên instance và plugin cụ thể.

### 26.3. Streaming khác polling

Cơ chế push/live/streaming (nếu môi trường hỗ trợ) không giống truy vấn lặp theo R. Nếu yêu cầu quan sát dưới một vài giây thật sự bắt buộc, cần đánh giá hạ tầng telemetry và streaming end-to-end thay vì chỉ hạ R.

### 26.4. Tab nền, thiết bị, màn hình

Browser có thể giới hạn timers trong tab nền hoặc khi thiết bị tiết kiệm pin. Dashboard kiosk cần được kiểm tra trên chính môi trường vận hành. Không lấy lịch UI hiển thị làm SLA thời gian thực cứng.

## 27. Query caching và dữ liệu không đổi

Caching có thể cải thiện hiệu năng khi các queries giống nhau và có TTL phù hợp, nhưng không biến refresh dày thành miễn phí.

### 27.1. Cache hiệu quả khi

- Có nhiều dashboards/viewers chạy cùng query.
- Time ranges được làm tròn/chung.
- Data source/backend hỗ trợ cache theo config.
- Dữ liệu lịch sử ít biến động.

### 27.2. Cache không hiệu quả khi

- Mỗi viewer có variables/time range riêng.
- Query có mốc now liên tục dịch.
- Results lớn hoặc cardinality cao.
- TTL quá ngắn.
- Query search logs/traces có mức biến động/keys đa dạng.

### 27.3. Caching có thể làm trì hoãn nhận dữ liệu mới

Tùy cache policy, cùng query có thể trả result trước đó. Chọn R ngắn mà cache TTL dài không chắc giảm visible latency. Đo actual data freshness ở output.

### 27.4. Không dùng cache để che query tốn tài nguyên

Đồng thời giảm số panels, series cardinality, range và query complexity. Caching là một kỹ thuật bổ sung, không thay thế query design.

## 28. Cấu hình dashboard JSON và provisioning

Trong một Classic dashboard JSON, trường `refresh` có thể lưu auto refresh interval:

~~~json
{
  "uid": "checkout-ops",
  "title": "Checkout Operations",
  "refresh": "1m",
  "time": {
    "from": "now-1h",
    "to": "now"
  },
  "timepicker": {
    "refresh_intervals": [
      "30s",
      "1m",
      "5m",
      "15m"
    ]
  }
}
~~~

Đây là đoạn minh họa để **đọc ý nghĩa fields**, không phải JSON đầy đủ có thể import độc lập. Dashboard model và time settings của V1/V2 Resource khác nhau; đừng ép `refresh` vào mọi schema theo cùng đường dẫn.

### 28.1. Phân biệt hai nơi cấu hình

- Dashboard JSON: chu kỳ được chọn và danh sách options theo dashboard, tùy model.
- Grafana server: `min_refresh_interval` là giới hạn chính sách chung.

### 28.2. Provisioning và source of truth

Dashboard provisioned từ Git/file có thể ghi đè thay đổi UI sau lần sync. Nếu muốn đổi R bền vững, sửa đúng artifact do tổ chức quản lý, review và deploy. Đừng chỉ thay dropdown trên dashboard trong khi code provisioning sẽ đưa nó về giá trị cũ.

### 28.3. Giữ môi trường nhất quán

Đừng cố dùng refresh 5s ở staging để kiểm thử và tự mang sang production nếu production có nhiều viewers, remote-write latency hoặc datasource khác. R là một lựa chọn vận hành theo environment và workload, không phải thuộc tính bất biến của JSON mẫu.

## 29. Quy trình chọn R thực tế

Có thể dùng quy trình 10 bước khi thiết kế hoặc review dashboard:

1. Ghi rõ purpose: on-call, NOC, incident, batch hay historical.
2. Ghi yêu cầu “dữ liệu hữu ích mới chậm tối đa bao lâu”.
3. Đo hoặc xác định S/effective event frequency của từng nguồn.
4. Đo L theo pipeline ở điều kiện thường và lúc tải cao.
5. Kiểm tra dashboard T, D, variables và query step Δ.
6. Inspect Q, bytes/rows/series và tần suất errors.
7. Ước lượng query load theo viewers và target count.
8. Chọn R thử ban đầu phù hợp ngân sách.
9. Kiểm chứng event-to-visible latency và browser/query load.
10. Ghi quyết định, người sở hữu, ngày review và khi nào cần thay.

### 29.1. Phiếu quyết định

~~~text
Dashboard:
Owner:
Mục đích:
Time range mặc định:
Nguồn: Prometheus / Loki / Tempo / Mixed
Scrape cadence (nếu có):
Ingest lag p50/p95:
Query duration p50/p95:
N viewers dự kiến:
N panels / N query targets:
Freshness budget của người trực:
Now delay D:
Auto-refresh R đề xuất:
Số queries/phút ước tính:
Kết quả event-to-visible test:
Quyết định và thời điểm review:
~~~

### 29.2. Khi nào cần thay R?

- Traffic hoặc số viewers tăng mạnh.
- Backend/query workload thay đổi.
- Scrape/ingest pipeline được tăng/giảm cadence.
- Dashboard chuyển từ on-call sang báo cáo lịch sử.
- Query trở nên nặng sau khi thêm histogram/labels.
- Người dùng báo dữ liệu trễ hoặc browser lag.
- Chính sách min-refresh của tổ chức đổi.

## 30. Bài thực hành A — So sánh R với scrape interval

**Mục tiêu:** Quan sát rằng refresh nhanh hơn scrape thường không tạo thêm samples.

### 30.1. Chuẩn bị

Có Prometheus demo với target scrape khoảng 30s hoặc metric test tương đương. Chỉ dùng môi trường lab được phép.

### 30.2. Thực hiện

1. Tạo Time series cho `up{job="demo"}` hoặc metric gauge được scrape định kỳ.
2. Đặt time range Last 15m.
3. Ghi scrape interval thật và Prometheus datasource Scrape interval.
4. Đặt R = 5s nếu lab/server policy cho phép.
5. Trong 2 phút, ghi số lần refresh và số sample timestamps thực sự mới.
6. Lặp lại với R = 30s, giữ cùng time range/panel.
7. So sánh visible freshness và query count.
8. Chuyển R về Off hoặc giá trị chuẩn của lab.
9. Không kết luận từ đường biểu đồ dịch sang phải rằng đã có sample mới.

**Tiêu chí đạt:** Người học chứng minh được **số lần refresh không phải số lần thu thập sample**.

## 31. Bài thực hành B — Đo tải khi có nhiều panels

**Mục tiêu:** Ước lượng tải theo R và kiểm tra bằng Query inspector.

### 31.1. Kịch bản

Một dashboard giả có:
- 12 panels.
- 2 query targets/panel.
- 5 người cùng xem.

### 31.2. Tính toán

- R = 10s: `12 × 2 × 5 × (60/10) = 720` target-query evaluations/phút theo mô hình.
- R = 60s: `12 × 2 × 5 × (60/60) = 120` evaluations/phút.
- Tỷ lệ chênh: 6 lần.

### 31.3. Thực hiện

1. Đếm panels và query targets thật.
2. Ghi số viewers trong giờ cao điểm nếu được phép.
3. Tính hai kịch bản refresh.
4. Mở Query inspector để ghi Q, rows/series và query size.
5. Đánh giá caching/variable/annotation effects.
6. Kiểm thử ở lab nếu có khả năng mô phỏng tải an toàn.
7. Chọn R không vượt ngân sách backend.
8. Ghi giới hạn mô hình, tránh báo là chính xác tuyệt đối.

**Tiêu chí đạt:** Phân biệt query-count estimate với measured backend load và giải thích được vì sao tăng R từ 10s lên 60s giúp giảm số lần đánh query.

## 32. Bài thực hành C — Chẩn đoán log xuất hiện trễ

**Mục tiêu:** Phân biệt Loki ingestion lag với dashboard refresh lag.

### 32.1. Tình huống

Một log giả có:
- Event time = 12:00:00.
- Queryable time tại Loki = 12:01:10.
- Dashboard R = 10s.

### 32.2. Câu hỏi

1. Ở 12:00:30, tăng R xuống 1s có làm log xuất hiện không?
2. Sau 12:01:10, người xem có thể phải đợi thêm bao lâu do R?
3. Nếu thời gian hiển thị vẫn chậm nhiều phút, nên kiểm tra thêm gì?

### 32.3. Cách thực hành

1. Tạo log event test được phép.
2. Ghi event timestamp.
3. Kiểm tra trong Loki Explore khi backend queryable.
4. Mở dashboard và ghi lần đầu log xuất hiện.
5. So sánh ba timestamps: event, queryable, visible.
6. Kiểm tra time range, timezone và query direction.
7. Chọn R dựa trên lag thực thay vì “refresh thật nhanh”.
8. Tắt auto refresh sau lab.

**Gợi ý:** R có thể bổ sung tới gần một chu kỳ chờ sau khi queryable nếu lịch refresh đều; không có bảo đảm thời gian thực khi browser/backend chậm.

## 33. Bài thực hành D — Chẩn đoán Tempo và sampling

**Mục tiêu:** Tránh nhầm trace chưa xuất hiện với lỗi dashboard.

1. Tạo trace demo có trace ID được phép chia sẻ trong lab.
2. Ghi lúc request kết thúc.
3. Xác nhận Collector có gửi span và chính sách sampling.
4. Dùng Tempo Explore tìm trace theo ID.
5. Nếu chưa thấy, chờ theo pipeline ingest được đo; không spam query tần suất cao.
6. Khi trace queryable, ghi mốc thời gian.
7. So sánh với dashboard panel/trace link.
8. Nếu trace không tồn tại vì sampling policy, mô tả vì sao refresh không giải quyết.
9. Kiểm tra data link giữ đúng service và time range.

**Tiêu chí đạt:** Học viên xác định được **sampling, export lag, queryability và display refresh** là bốn vấn đề riêng.

## 34. Bài thực hành E — Now delay và range window

**Mục tiêu:** So sánh sự biến đổi của biên phải dashboard khi dữ liệu cuối chưa hoàn tất.

1. Dùng metrics demo được scrape theo S biết trước.
2. Tạo panel request rate:

~~~promql
sum by (service) (
  rate(http_requests_total{env="demo"}[$__rate_interval])
)
~~~

3. Đặt T = Last 15m, R = 30s.
4. Ghi data point gần đây nhất và query step.
5. Thử Now delay = 0 và quan sát null/gap cuối đường, nếu có.
6. Thử Now delay = 1m trên lab, quan sát end time đã lùi.
7. Kiểm tra giá trị thực mà Grafana nội suy cho `$__rate_interval` trong Query inspector.
8. So sánh dữ liệu có mặt với dữ liệu thật sự mới nhất.
9. Phân biệt liệu Now delay “làm đẹp vùng chưa hoàn tất” hay che dữ liệu mới cần hành động.
10. Trả dashboard về cấu hình ban đầu.

**Tiêu chí đạt:** Không coi Now delay là cách làm dữ liệu ingest nhanh hơn; biết lý do làm mép phải đồ thị trễ.

## 35. Tình huống tổng hợp: checkout alert đến trước dashboard

### 35.1. Quan sát

Đội checkout vừa deploy. Alert gửi lúc 14:02:00 về error ratio tăng. Người trực mở dashboard:
- Metrics panel có dữ liệu mới đến 14:00:50.
- Logs panel mới hiện lỗi đến 14:00:15.
- Trace search không thấy trace của request xảy ra lúc 14:01:30.
- Dashboard có R = 5m và Now delay = 1m.

### 35.2. Sai lầm nên tránh

- Kết luận alert sai chỉ vì dashboard chưa hiện dữ liệu.
- Chuyển tất cả panels xuống R = 5s mà chưa đo pipeline.
- Coi Loki và Tempo có cùng độ trễ với Prometheus.
- Đặt tên “Không có trace” khi khả năng sampling hoặc export lag chưa được kiểm tra.

### 35.3. Quy trình điều tra

1. Xác nhận alert evaluation time và source query.
2. Kiểm tra dashboard time range/Now delay.
3. Manual refresh một lần và ghi mốc query.
4. Dùng Prometheus Explore so sánh sample mới nhất.
5. Dùng Loki Explore kiểm tra event time và ingest queryability.
6. Dùng Tempo TraceQL/trace ID kiểm tra span đã tới backend chưa.
7. Xem Query inspector Q/errors của từng panel.
8. Nếu backend đã có dữ liệu mà UI chậm, cân nhắc R = 30s/1m cho on-call dashboard.
9. Nếu backend chậm, ưu tiên sửa collection/ingest pipeline.
10. Giữ alert rule độc lập, cập nhật runbook ghi rõ độ trễ mỗi tín hiệu.

### 35.4. Kết luận

Một R rất ngắn không đảm bảo cùng lúc Prometheus, Loki và Tempo đều hiện dữ liệu mới. Nhu cầu incident phải được phục vụ bằng **freshness observability**, **query performance** và **alerting độc lập**, không chỉ một dropdown refresh.

## 36. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân khả dĩ | Hướng kiểm tra |
|---|---|---|
| Refresh 5s nhưng biểu đồ chỉ có mẫu mới mỗi 30s | Prometheus S = 30s | Kiểm tra sample timestamp, scrape config |
| Error ratio đổi giữa refresh nhưng counter chưa tăng | Range window trượt/evaluation | Kiểm tra `rate()` và query time |
| Data mới xuất hiện trễ một phút | Remote write/ingest lag | Đo event-to-queryable |
| Grafana không cho chọn 1s | `min_refresh_interval`/policy | Kiểm tra server config |
| Auto interval không giống 30s cố định | Auto phụ thuộc range/width | Chọn interval explicit nếu cần |
| Query `rate()[10s]` No data | S lớn hơn W | Dùng `$__rate_interval` / sửa W |
| Dashboard rất chậm khi nhiều viewers | Query load tăng theo viewers/R | Tính cost và đo Q |
| Panel timeout khi refresh liên tục | Query nặng hoặc backend overload | Tối ưu query/tăng R |
| Loki có log cũ xuất hiện muộn | Ingestion delayed, event timestamp cũ | So sánh event vs queryable |
| Tempo trace không thấy dù refresh dày | Sampling hoặc export/index delay | Kiểm tra pipeline và trace ID |
| Panel healthy trong khi service lỗi | Không refresh, No data map sai hoặc time shift | Kiểm tra T/R/D/last sample |
| Đường biểu đồ thiếu điểm cuối | Lag, query step hoặc now boundary | Kiểm tra Now delay/S/L/Δ |
| Đồ thị nối qua khoảng mất scrape | Connect null values | Hiển thị gap phù hợp |
| Dashboard báo No data nhưng Prometheus có metric | Variable/label/UID/time range sai | Query inspector/Explore |
| Query gửi cùng dữ liệu nhiều lần | R nhỏ hơn cadence/caching | Tăng R hoặc sửa query |
| Dashboard trên TV bị lag | Nhiều series, render/query cost | Giảm panels/cardinality, tăng R |
| Report 30 ngày vẫn refresh 5s | Dùng R không theo mục đích | Chuyển Off/manual |
| Alert firing nhưng dashboard chưa đổi | Evaluation độc lập hoặc dashboard trễ | So sánh alert vs scrape/refresh |
| Now delay = 2m làm mất dữ liệu mới | D quá lớn | Giảm hoặc bỏ D sau khi xác minh |
| UTC/local time lệch giờ | Timezone/clock skew | Kiểm tra timestamps/timezone/NTP |
| JSON đổi R nhưng UI vẫn về cũ | Provisioning/Git Sync ghi đè | Sửa source of truth |
| Grafana backend query nhanh nhưng UI chậm | Rendering/browser load | Kiểm tra number series/DOM/panel |
| Query inspector cho rows rất lớn | Cardinality hoặc time range cao | Aggregate/filter/reduce returned data |
| No data chỉ ở logs panel | Loki source/label/tenant/ingest lag | Test riêng Loki |
| Time range absolute vẫn bị refresh | Auto vẫn bật ở UI/config | Off nếu không cần live/backfill |
| Không thấy sample mới dù ingestion xong | Cache TTL, query range hoặc step | Kiểm tra cache/query parameters |

### 36.1. Trình tự khắc phục ưu tiên

1. **Dữ liệu có được sinh ra không?**
2. **Backend đã queryable chưa?**
3. **Dashboard query có đúng nguồn, time range, labels và units không?**
4. **Refresh có diễn ra không, và có đủ nhanh theo budget không?**
5. **Query và render có quá tải không?**
6. **Alerting có hoạt động độc lập không?**

Giải quyết theo thứ tự này giúp tránh tối ưu sai lớp.

## 37. Câu hỏi tự kiểm tra

**Câu 1.** R và S khác nhau như thế nào?

**Câu 2.** S = 30s, R = 5s có đảm bảo sample mới mỗi 5s không?

**Câu 3.** Nếu dữ liệu ingest trễ 90s, refresh 1s có thể làm event queryable ở giây thứ 10 không?

**Câu 4.** Query step Δ là gì, khác R ra sao?

**Câu 5.** `[5m]` trong `rate(counter[5m])` đại diện khoảng thời gian nào?

**Câu 6.** `$__rate_interval` được tính từ các thông tin nào?

**Câu 7.** Vì sao query `rate(counter[10s])` có thể No data nếu S = 30s?

**Câu 8.** Vì sao một giá trị `time() - last_success` thay đổi mà scheduled job chưa chạy lại?

**Câu 9.** Auto interval của Grafana có trực tiếp dựa vào ingestion lag của Loki không?

**Câu 10.** Now delay = 1m giúp gì và có tác dụng phụ gì?

**Câu 11.** Query p95 = 20s, R = 10s có nguy cơ nào?

**Câu 12.** Công thức ước lượng query evaluations/min có những biến nào?

**Câu 13.** Vì sao query count đơn thuần không đo được backend cost đầy đủ?

**Câu 14.** Một dashboard tuần nên auto-refresh mỗi 5s không?

**Câu 15.** Trong Explore, làm thế nào nhận biết query đang No data do rate window quá nhỏ?

**Câu 16.** Event time và queryable time trong Loki khác nhau thế nào?

**Câu 17.** Vì sao một trace không xuất hiện có thể không liên quan refresh?

**Câu 18.** Tại sao alert có thể firing trước khi dashboard hiển thị lỗi?

**Câu 19.** Chỉ tăng R (làm refresh chậm lại) có giải quyết backend ingestion delay không?

**Câu 20.** Khi chọn R, vì sao cần đo actual event-to-visible latency thay vì cộng nhiều p95 giai đoạn?

### Gợi ý đáp án

1. R là nhịp Grafana hỏi lại; S là nhịp Prometheus thu thập.
2. Không; nhiều lần refresh sẽ dùng sample cũ.
3. Không; sự kiện chưa queryable ở backend.
4. Δ là khoảng cách output samples theo query/range/width, không phải nhịp refresh.
5. W = 5 phút lịch sử để tính tốc độ tại mỗi evaluation.
6. `$__interval` và scrape interval/Min step; công thức max(Δ+S,4S).
7. Không đủ số samples trong 10s để ước lượng rate.
8. `time()` đổi khi query được evaluate lại.
9. Không; Auto chủ yếu theo range và browser width.
10. Lùi mốc now để tránh dữ liệu cuối chưa hoàn tất, nhưng có thể che tín hiệu mới.
11. Query có thể chưa hoàn tất trước refresh tiếp, tăng tải/hủy.
12. Viewers, panels, targets/panel và 60/R.
13. Mỗi query khác chi phí và Grafana/backend có caching, batching/fan-out.
14. Thường không; Off/manual hợp lý cho range dài.
15. Xem Query inspector, range window nội suy và sample cadence thật.
16. Event time là lúc log xảy ra; queryable time là lúc Loki đã nhận đủ để truy vấn.
17. Span có thể bị sampling bỏ hoặc chưa export/index.
18. Alert evaluation độc lập với lịch browser refresh và ingestion paths có thể khác.
19. Không; chỉ giảm query load, không sửa pipeline.
20. Tổng các percentile không tự bằng percentile của toàn chuỗi và các stage có phụ thuộc.

## 38. Checklist trước khi phát hành dashboard

- [ ] Tôi biết dashboard dùng để theo dõi live, incident, batch hay lịch sử.
- [ ] Tôi ghi rõ freshness budget mà người trực cần.
- [ ] Tôi xác nhận scrape interval thật, không suy từ R.
- [ ] Tôi đo ingestion lag của Prometheus/Loki/Tempo khi có thể.
- [ ] Tôi phân biệt event timestamp, sample timestamp và queryable time.
- [ ] Tôi biết query duration Q và p95 ở time range thường dùng.
- [ ] Tôi không nhầm refresh với query step Δ.
- [ ] Tôi không nhầm refresh với range window W.
- [ ] PromQL `rate()` dùng cửa sổ đủ mẫu; `$__rate_interval` phù hợp.
- [ ] Prometheus datasource Scrape interval/Min step khớp backend.
- [ ] Tôi kiểm tra time range T và panel time overrides.
- [ ] Tôi kiểm tra Now delay D và ý nghĩa của việc lùi mốc now.
- [ ] Auto refresh chỉ bật khi có nhu cầu thực.
- [ ] Các intervals tùy chọn không trái min-refresh policy.
- [ ] Tôi ước lượng tải query theo panels/targets/viewers/R.
- [ ] Tôi có cách kiểm soát dashboard trên TV/kiosk và nhiều viewers.
- [ ] Tôi kiểm tra cache/query batching thay vì giả định query miễn phí.
- [ ] Tôi đo returned rows/series/bytes và browser render overhead.
- [ ] Tôi phân biệt zero, No data, stale và delayed ingestion.
- [ ] Tôi không dùng color/value mapping để giấu thiếu telemetry.
- [ ] Loki ingest lag và event time đã được kiểm tra riêng.
- [ ] Tempo sampling/export/index lag đã được kiểm tra riêng.
- [ ] Dashboards dùng nhiều tín hiệu không mặc định mọi nguồn cùng latency.
- [ ] Query inspector và Explore xác minh dữ liệu đích.
- [ ] Alert evaluation và pending period được cấu hình độc lập.
- [ ] Tôi thử nhiều giá trị R và ghi nhận lợi ích/cost thực.
- [ ] Dashboard JSON/provisioning có đúng refresh options.
- [ ] Tôi đã test bằng tài khoản Viewer và time range thực.
- [ ] Tôi đã lưu và mở lại dashboard; không bị source of truth ghi đè.
- [ ] Quyết định R có owner và lịch review khi workload thay đổi.

## 39. Tài liệu tham khảo chính thức

Các tài liệu Grafana sau là nguồn tham khảo về giao diện và cơ chế; cần đối chiếu phiên bản đang triển khai:

1. **Use dashboards:** https://grafana.com/docs/grafana/latest/visualizations/dashboards/use-dashboards/ — Refresh dashboard, Auto refresh, Auto interval theo time range và browser width.
2. **Modify dashboard settings:** https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/modify-dashboard-settings/ — Auto refresh options, Now delay và Refresh live dashboards.
3. **Configure Grafana (`[dashboards] min_refresh_interval`):** https://grafana.com/docs/grafana/latest/setup-grafana/configure-grafana/ — giới hạn auto refresh cấp server, mặc định hiện hành 5s.
4. **Troubleshoot dashboards:** https://grafana.com/docs/grafana/latest/visualizations/dashboards/troubleshoot-dashboards/ — tránh refresh quá thường xuyên và xử lý performance issues.
5. **Prometheus template variables:** https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/ — `$__rate_interval`, `$__interval`, scrape interval và Min step.
6. **Prometheus query editor:** https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/ — Query options, Min step và legend.
7. **Prometheus troubleshooting:** https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/ — sai scrape interval và rate queries No data.
8. **Panel Inspector:** https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/ — Stats, request/response, errors.
9. **Explore Query inspector:** https://grafana.com/docs/grafana/latest/visualizations/explore/explore-inspector/ — đo query duration và inspect raw requests.
10. **Dashboard JSON model:** https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/view-dashboard-json-model/ — trường refresh, time, timepicker trong model tương ứng.

Không coi các intervals ví dụ của bài là mặc định hoặc SLA chính thức của mọi Grafana instance. Các phiên bản, plugins, edition và cấu hình backend có thể khác nhau.

## 40. Ghi nhớ

**Chu kỳ refresh chỉ quyết định tần suất Grafana chủ động cập nhật góc nhìn, không quyết định khi nào telemetry được sinh, scrape, ingest hay index.** Prometheus cần được đọc theo scrape interval và rate window; Loki cần phân biệt event time với ingestion delay; Tempo cần xem xét span export, sampling và search/index latency. Query step, range window, Now delay và alert evaluation là những thiết lập khác, không được gộp chung thành “dashboard refresh”.

**Chu kỳ tốt nhất là chu kỳ mang thêm thông tin hữu ích với chi phí chấp nhận được.** Rút ngắn R chỉ giảm phần chờ giữa khi dữ liệu đã queryable và khi dashboard hỏi lại; nếu backend chưa có dữ liệu, query lại liên tục chủ yếu thêm tải. Với dashboard historical/batch, thường chọn Off hoặc chu kỳ dài; với on-call/incident, thử 30s–1m hoặc nhanh hơn khi có bằng chứng và backend cho phép.

**Đo trước, quyết định sau.** Ghi S/L/Q, time range, panel/target count và số viewers; dùng Explore và Query inspector để đo data freshness, query duration và tải. Kiểm thử event-to-visible latency thay vì chỉ nhìn đồ thị “có chạy”. Cuối cùng, giữ alerting độc lập và ghi rõ mục đích/owner của cấu hình: một dashboard đáng tin là dashboard **đủ mới để ra quyết định, đủ nhẹ để vận hành và đủ rõ để không che giấu độ trễ dữ liệu**.
