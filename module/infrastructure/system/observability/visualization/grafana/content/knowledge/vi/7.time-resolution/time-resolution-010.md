# Ảnh hưởng của dữ liệu đến muộn và mốc now đến biểu đồ

## Mục tiêu bài học

Một dashboard Grafana đang theo dõi tỷ lệ lỗi `checkout-api`. Lúc 10:05, panel không thấy lỗi trong khoảng 10:02–10:04. Đến 10:09, vẫn với cùng nguồn Prometheus/Loki, dashboard lại xuất hiện nhiều mẫu hoặc dòng log mang timestamp **10:03**. Điều đó chưa chắc là lỗi vẽ biểu đồ: dữ liệu đã xảy ra từ trước nhưng **đến nơi truy vấn muộn**, nên phần lịch sử trên màn hình được bổ sung khi refresh.

Ngược lại, một panel cố ý kết thúc tại `now-5m` có thể ổn định hơn nhưng **không cho thấy năm phút mới nhất**. Muốn điều tra chính xác, người vận hành phải hiểu mối quan hệ giữa **timestamp của sự kiện**, **thời điểm dữ liệu được thu thập/tiếp nhận**, **mốc now**, và **cửa sổ thời gian được gửi tới data source**.

Bài thuộc chương **Thời gian và độ phân giải** của module Grafana, nơi học viên thiết kế dashboards, panels, Explore, variables, transformations và liên kết metrics–logs–traces từ Prometheus, Loki, Tempo hoặc các nguồn tương thích.

Sau bài này, bạn có thể:

1. Phân biệt **event time, scrape/collection time, ingestion time, query/evaluation time** và **render time**.
2. Giải thích vì sao dữ liệu đến muộn có thể khiến **đuôi biểu đồ thiếu mẫu, xuất hiện lỗ hổng hoặc thay đổi khi refresh**.
3. Hiểu ý nghĩa `now`, `now-15m`, `now-1h`, khoảng thời gian tuyệt đối, refresh, timezone, các tùy chọn **Now delay**, **Relative time** và **Time shift**.
4. Chọn cửa sổ/độ phân giải hợp lý cho PromQL, LogQL, TraceQL và SQL khi có độ trễ dữ liệu.
5. Chẩn đoán sự khác biệt giữa **chậm ingestion**, **scrape bị trễ**, **đồng hồ lệch**, **lỗi time range**, **thiếu samples**, **lỗi panel** và **sampling/retention**.
6. Thiết kế panel và cảnh báo thể hiện **độ mới của dữ liệu (freshness)** mà không che giấu khoảng chưa hoàn thiện.

> **Nguyên tắc:** Timestamp được vẽ trên trục X không nhất thiết là lúc Grafana nhận được điểm dữ liệu. `now` chỉ xác định mốc tham chiếu cho truy vấn thời gian tương đối; nó không bảo đảm mọi backend đã nhận đủ dữ liệu trước mốc đó.

---

## 1. Sáu mốc thời gian cần phân biệt

Một tín hiệu quan sát đi qua nhiều lớp:

| Khái niệm | Ý nghĩa | Ví dụ | Lưu ý |
| --- | --- | --- | --- |
| **Event time** | Khi sự kiện thực sự xảy ra trong hệ thống nguồn | HTTP request lỗi lúc **10:02:10** | Có thể dựa trên đồng hồ host/service; clock skew làm sai |
| **Sample/scrape time** | Khi collector đo/lấy mẫu hoặc gán timestamp cho metric | Prometheus scrape lúc **10:02:15** | Với metrics Prometheus thông thường, timestamp mẫu thường là lúc scrape; không đồng nhất event time của từng request |
| **Collection/receive time** | Khi agent/collector đọc hoặc tiếp nhận dữ liệu | Log shipper đọc log lúc **10:04:00** | Có thể trễ do buffering, retry, queue hoặc network |
| **Ingestion/indexing time** | Khi backend chấp nhận và làm dữ liệu có thể được truy vấn | Loki truy vấn được log lúc **10:06:20** | Thời điểm nhận và thời điểm sẵn sàng truy vấn có thể khác |
| **Query/evaluation time** | Thời điểm backend thực thi truy vấn theo from/to và bước đánh giá | Grafana gửi truy vấn lúc **10:07:00** | Query lúc nào không đồng nghĩa timestamp của mọi bản ghi trả về |
| **Render time** | Khi Grafana/browser hiển thị kết quả lên panel | Panel vẽ xong lúc **10:07:01** | Bị ảnh hưởng bởi refresh, network, transformations, browser |

Các mốc có thể trùng gần nhau trong pipeline tốt, nhưng **không nhất thiết bằng nhau**. Không phải data source nào cũng ghi nhận mọi mốc; nếu chỉ có event timestamp, người học phải cẩn thận khi ước lượng độ trễ ingestion.

### Luồng tín hiệu đơn giản

```mermaid
flowchart LR
    A["Sự kiện / span / log<br/>event time"] --> B["Exporter / Collector<br/>scrape hoặc receive"]
    B --> C["Hàng đợi / network<br/>buffer / retry"]
    C --> D["Prometheus / Loki / Tempo<br/>lưu và truy vấn"]
    E["Grafana dashboard<br/>now, from, to, refresh"] -->|Query| D
    D -->|Mẫu gắn timestamp| F["Panel<br/>trục thời gian"]
```

**Lưu ý theo tín hiệu:**

- **Metrics Prometheus:** Counter có thể phản ánh request xảy ra giữa hai lần scrape; Prometheus server thường gắn timestamp lúc scrape, còn các tuyến remote write có thể giữ lại timestamp mẫu gốc khi chuyển đi. Nếu remote write bị chậm, mẫu có timestamp cũ có thể xuất hiện tại backend đích muộn.
- **Logs Loki:** Dòng log thường có timestamp lấy từ nội dung log hoặc timestamp do collector gán; log có thể được gửi muộn với timestamp cũ. Kết quả còn phụ thuộc chính sách nhận log quá cũ hoặc out-of-order ở Loki.
- **Traces Tempo:** Spans có start/end timestamps; backend nhận được spans muộn, có thể chưa có đủ toàn bộ trace trong lúc tìm kiếm. Sampling và retention là các lý do thiếu khác với “đến muộn”.
- **SQL/Cloud:** Bảng có `event_time` và `ingested_at` riêng, trong khi CloudWatch/Azure Monitor/Google Cloud Monitoring có thể tổng hợp và công bố metrics theo chu kỳ.

## 2. Dữ liệu đến muộn làm biểu đồ thay đổi như thế nào?

### 2.1. Ví dụ: sự kiện 10:03 đến backend lúc 10:07

Giả định tất cả thời gian bên dưới cùng múi giờ **UTC+7**, dữ liệu có timestamp event time chính xác và backend hỗ trợ tiếp nhận bản ghi muộn trong giới hạn cấu hình.

| Thời điểm | Hành động | Khi người dùng query tại thời điểm đó |
| --- | --- | --- |
| **10:03** | 40 log timeout được tạo, timestamp 10:03 | Chưa thấy nếu agent chưa chuyển đi |
| **10:05** | Dashboard truy vấn `10:00 → now` | Chỉ thấy logs đã ingest; phút 10:03 có thể trống |
| **10:07** | Collector gửi 40 log cũ; Loki tiếp nhận thành công | Sau khi dữ liệu sẵn sàng truy vấn, phút 10:03 có thêm logs |
| **10:08** | Dashboard refresh cùng khoảng lịch sử có chứa 10:03 | Panel có thể **tăng giá trị tại 10:03**, dù thời gian thực đã là 10:08 |

Đó là **backfill theo event time**: điểm dữ liệu xuất hiện tại timestamp gốc sau khi hệ thống truy vấn đã nhận thêm dữ liệu.

Nếu collector **gán timestamp bằng lúc tiếp nhận** thay vì bảo toàn event time, 40 log đó có thể xuất hiện gần **10:07**. Cả hai biểu đồ có thể “đúng” theo pipeline tương ứng nhưng trả lời hai câu hỏi khác nhau: sự kiện **xảy ra khi nào**, hay collector **nhận được khi nào**.

### 2.2. Minh họa phần đuôi chưa hoàn thiện

```text
Thời gian sự kiện:   10:00  10:01  10:02  10:03  10:04  10:05  10:06
                     |------|------|------|------|------|------|
Query lúc 10:06:     ██████ ██████ ██████ █░░░░░ ░░░░░░ ░░░░░░ ░░░░░░
Query lúc 10:10:     ██████ ██████ ██████ ██████ ██████ ██████ █░░░░░

█ dữ liệu đã sẵn sàng theo giả định; ░ dữ liệu còn thiếu/đang đến
```

Đây là mô hình khái niệm, **không phải biểu đồ hay dự báo độ trễ cố định của Grafana**. Độ trễ thực tế có thể thay đổi theo tải và sự cố pipeline.

### 2.3. “Thiếu dữ liệu” không đồng nghĩa “bằng 0”

Khi nhìn đuôi biểu đồ, cần tách:

- **Có điểm dữ liệu bằng `0`:** Backend thực sự trả giá trị 0 trong ngữ cảnh query.
- **Không có mẫu/series/row:** Query không tìm thấy dữ liệu, có thể do pipeline, label, scrape, retention, sampling hoặc time range.
- **Giá trị tạm thời chưa đầy đủ:** Có dữ liệu nhưng một số records chưa tới; count/rate đang thấp hơn giá trị sẽ thấy sau backfill.
- **Dữ liệu có nhưng bị che:** Panel transformations, field overrides, Null value hoặc visualization có thể làm người xem không thấy.

Việc tự điền `0` vào khoảng thiếu có thể khiến người vận hành hiểu nhầm “không có request lỗi” khi thực tế “chưa nhận được log lỗi”.

### 2.4. Các nguyên nhân phổ biến

| Lớp | Ví dụ gây trễ | Dấu hiệu gợi ý |
| --- | --- | --- |
| Ứng dụng | Flush log theo batch, ghi log qua queue async | Log xuất hiện thành cụm sau một khoảng |
| Collector | Buffer lớn, retry vì bị từ chối/quá tải, file tailer ngừng | Queue/backlog tăng, last successful send cũ |
| Mạng | Mất kết nối, DNS/TLS lỗi, kết nối liên vùng chậm | Retry/timeouts, nhiều streams cùng trễ |
| Backend | Throttling, ingestion limits, indexing/query availability delay | Collector gửi thành công nhưng query chưa thấy ngay |
| Prometheus scrape | Target chậm, scrape timeout, service discovery trễ | Missing samples, target health không ổn định |
| Remote write | Queue backlog tới backend lưu metrics | Dữ liệu source mới hơn destination |
| Cloud monitoring | Publisher tổng hợp theo period rồi mới công bố | Mốc cuối gần `now` chưa hoàn chỉnh |
| Đồng hồ | NTP/clock drift, parse timezone sai | Timestamps nằm ở tương lai hoặc quá xa quá khứ |

Chẩn đoán cần chỉ rõ **đang chậm ở lớp nào**, không mặc định mọi khoảng trống là vấn đề từ Grafana.

---

## 3. `now` thực chất là gì trong Grafana?

### 3.1. Mốc thời gian động và mốc tuyệt đối

Grafana time picker thường cho phép chọn:

- **Relative:** `now-15m` đến `now`, `now-1h` đến `now`, `now-7d` đến `now`.
- **Absolute:** Ví dụ từ 10:00:00 đến 10:30:00 ngày 08/12/2026 theo timezone đang hiển thị.

`now` là **mốc tham chiếu thời gian tương đối** khi Grafana chuẩn bị truy vấn, có thể chịu tác động của dashboard settings. `now-15m → now` luôn dịch theo thời gian khi refresh. Khoảng absolute có thời điểm đầu/cuối cố định nên phù hợp tái hiện cùng một tình huống sau này.

| Người dùng xem vào | Range tương đối chọn | Khoảng thời gian hiệu dụng, nếu không có delay |
| --- | --- | --- |
| 10:05 | `now-15m → now` | 09:50 → 10:05 |
| 10:10 | `now-15m → now` | 09:55 → 10:10 |
| 10:10 | Absolute 09:50 → 10:05 | Vẫn 09:50 → 10:05 |

Ví dụ thời gian đơn giản hóa đến phút, chưa xét sai số vài giây do lúc request thực sự được tạo. **Cùng query text trên một range tương đối có thể trả kết quả khác theo thời điểm mở panel**, kể cả khi backend không có data backfill.

### 3.2. Refresh interval là lịch chạy lại query

Auto-refresh mỗi **30 giây** khiến Grafana gửi query mới theo lịch; nó **không** buộc Prometheus/Loki/Tempo tiếp nhận dữ liệu mới và **không** thay đổi timestamp của sự kiện.

Phân biệt:

| Tùy chọn | Ảnh hưởng chủ yếu |
| --- | --- |
| **Time range** | Phạm vi thời gian được yêu cầu |
| **Now delay** | Dịch mốc `now` tương đối lùi lại để tránh phần dữ liệu cuối chưa hoàn thiện |
| **Refresh interval** | Bao lâu thì yêu cầu lại dữ liệu |
| **Min interval / step** | Độ phân giải truy vấn/lấy mẫu khi plugin hỗ trợ |
| **Scrape interval** | Chu kỳ Prometheus lấy mẫu từ target |
| **Backend ingestion latency** | Khi nào mẫu/bản ghi đã xảy ra trở nên sẵn sàng truy vấn |

Đặt refresh 5 giây không làm pipeline cloud cập nhật nhanh hơn chu kỳ xuất bản 5 phút. Refresh quá dày chỉ làm tăng số truy vấn và có thể gây thêm tải trong sự cố.

### 3.3. Timezone không biến đổi bản chất timestamp

Ví dụ event `2026-12-08T03:03:00Z` và `10:03:00` tại UTC+7 là **cùng một thời điểm**. Grafana có thể hiển thị trục theo timezone của dashboard/browser. Sự thay đổi timezone làm đổi **nhãn giờ đang đọc**, không nhất thiết dịch dữ liệu thực.

Tuy nhiên, timezone bị parse sai ở nguồn có thể tạo lỗi thật: ứng dụng ghi “10:03” theo UTC+7 nhưng parser hiểu là UTC, khiến log bị dịch 7 giờ. Không dùng **Now delay** để vá lỗi parse timezone hoặc đồng hồ hệ thống.

Các biểu thức làm tròn như `now/d` có thể bị ảnh hưởng bởi timezone/ngữ cảnh lịch; hãy kiểm tra mốc được tính trong request thực tế nếu dashboard dùng các khoảng thời gian theo ngày/tuần.

---

## 4. Dùng Now delay khi dữ liệu cần thêm thời gian để hoàn tất

### 4.1. Mục đích

Trong các phiên bản Grafana có hỗ trợ, **Now delay** thường nằm trong **Dashboard settings → Time options** hoặc khu vực thiết lập thời gian tương đương. Nó cho phép điều chỉnh cách xử lý các biểu thức thời gian tương đối sử dụng `now`, để kết thúc khoảng hiển thị lùi lại đủ lâu cho một pipeline có độ trễ dự kiến.

Ví dụ đồng hồ hiện tại **10:12**, dashboard chọn `now-30m → now`, đặt **Now delay = 4m**:

| Cấu hình | From hiệu dụng | To hiệu dụng |
| --- | --- | --- |
| Không delay | 09:42 | 10:12 |
| Now delay 4m | 09:38 | 10:08 |

Cách tính khái niệm:

```text
now_thực          = 10:12
now_hiệu_dụng     = 10:12 - 4 phút = 10:08
from = now_hiệu_dụng - 30 phút = 09:38
to   = now_hiệu_dụng = 10:08
```

Trong trường hợp đơn giản này, **cả hai đầu khoảng tương đối đều dịch lùi**, giữ độ dài 30 phút. Cần kiểm tra request thực tế nếu có panel-level overrides, time shift, absolute range hoặc expression làm tròn thời gian. Dashboard có mốc tuyệt đối không trở thành “giờ khác” chỉ nhờ một thiết lập dùng cho relative now.

### 4.2. Now delay giải quyết được gì?

Ví dụ pipeline tổng hợp dữ liệu giao dịch thường hoàn tất chậm khoảng **3 phút**. Nếu panel luôn vẽ đến `now`, bucket 10:11 lúc 10:12 có thể mới chứa một phần bản ghi. Đặt Now delay hợp lý giúp panel **chỉ hiển thị phần đã có khả năng hoàn thiện**, tránh đuôi biểu đồ giả giảm mạnh.

Tuy nhiên, Now delay:

- **Không làm dữ liệu được ingest nhanh hơn**.
- **Không chuyển timestamp của từng event** sang mốc mới.
- **Không bảo đảm** mọi dữ liệu đã đến, đặc biệt khi lag biến động, mất dữ liệu hoặc retry kéo dài.
- **Không phục hồi** dữ liệu bị backend loại vì quá cũ/vi phạm chính sách out-of-order.
- **Không tự điều chỉnh** mọi Prometheus alert rule hoặc quy tắc alerting bên ngoài dashboard; phải kiểm tra nơi rule được đánh giá.

Nếu dashboard dùng cho ứng cứu sự cố **gần thời gian thực**, delay cố định 5 phút có thể che mất 5 phút sự cố mới. Cách vận hành thường hiệu quả là **tách panel gần thời gian thực khỏi panel số liệu đã ổn định**, và ghi rõ nhãn chậm dữ liệu.

### 4.3. Chọn độ trễ bằng số liệu thực

Không nên chọn 5 phút chỉ vì biểu đồ “trông đẹp”. Nếu có hai mốc đáng tin, ước lượng:

\[
L_{\mathrm{ingest}} = t_{\mathrm{queryable}} - t_{\mathrm{event}}
\]

Trong đó `t_queryable` là lúc dữ liệu sẵn sàng truy vấn, không chỉ lúc agent nhận được. Độ trễ quan sát có thể gồm collection, network, queue, processing và indexing.

Ví dụ bảng đo lag theo ngày:

| Tập dữ liệu | p50 lag | p95 lag | p99 lag | Gợi ý điều tra |
| --- | --- | --- | --- | --- |
| Logs ứng dụng | 10 s | 45 s | 120 s | Có đợt retry lên đến 2 phút |
| Bảng reporting | 70 s | 180 s | 300 s | Có batch chậm đến 5 phút |
| Cloud metric được quản lý | 90 s | 240 s | 420 s | Period và thời gian publish biến động |

**Số liệu trên chỉ minh họa**, không phải SLA của Grafana/Loki/cloud. Với báo cáo cần tính ổn định, có thể chọn delay bao phủ phần lớn lag và chừa biên dự phòng; với cảnh báo thời gian thực, cần ưu tiên phát hiện sớm và thể hiện cảnh báo thiếu dữ liệu riêng.

Đừng chọn delay quá lớn để che sự cố pipeline. Nếu p99 lag tăng từ 2 phút lên 20 phút, cần sửa pipeline và giám sát freshness, không chỉ kéo lùi dashboard 20 phút.

---

## 5. Phân biệt Now delay, Relative time, Time shift và offset

Các tính năng này cùng ảnh hưởng trục thời gian nhưng **không giống nhau**.

| Tính năng | Tác dụng điển hình | Ví dụ | Thận trọng |
| --- | --- | --- | --- |
| **Dashboard Now delay** | Điều chỉnh mốc `now` của biểu thức relative | `now-1h → now` với delay 4m | Che đi đoạn dữ liệu mới nhất nếu dùng trên dashboard ứng cứu |
| **Panel Relative time** | Cho panel có range tương đối riêng | Dashboard 6h, panel “last 30m” | Thường chỉ có tác dụng trong những điều kiện time range nhất định; kiểm tra khi dashboard đang ở absolute range |
| **Panel Time shift** | Lùi/dịch phạm vi query của panel | Xem cùng giờ hôm qua bằng shift 1d | Phải rõ đó là so sánh quá khứ, không phải số liệu hiện tại |
| **PromQL `offset`** | Truy vấn mẫu tại thời điểm quá khứ nhưng đánh giá trên trục query hiện tại | `rate(metric[5m] offset 1h)` | Giá trị biểu diễn dữ liệu quá khứ; dễ gây nhầm nếu không đặt tiêu đề |
| **Thay khoảng absolute** | Chốt một from/to cố định | 10:00 → 10:30 | Phù hợp tái hiện, không tự trượt đến thời gian mới |
| **Transformations** | Đổi/ghép data frames cho hiển thị | Join series theo timestamp | Không sửa độ trễ ingest hoặc lịch sử ở backend |

Ví dụ PromQL:

```promql
sum(
  rate(http_requests_total{job="checkout-api"}[5m] offset 1h)
)
```

Biểu thức dùng dữ liệu từ **một giờ trước** tại mỗi thời điểm đánh giá. Đây là phép so sánh thời gian trong ngôn ngữ truy vấn; không đồng nghĩa với việc Grafana dời toàn bộ dashboard đến một giờ trước, cũng không chữa được ingestion lag.

**Để xử lý last bucket chưa hoàn chỉnh:** Prefer xác nhận lag, bucket/step và phạm vi; cân nhắc Now delay khi dữ liệu có độ trễ ổn định. Dùng `offset` khi thực sự cần so sánh với dữ liệu quá khứ hoặc có yêu cầu cụ thể về query semantics.

---

## 6. Độ phân giải làm vấn đề dữ liệu muộn khó nhận ra hơn

### 6.1. Bốn khoảng thời gian không nên trộn

| Tên | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Scrape interval** | Chu kỳ collector lấy metrics | Prometheus scrape mỗi 30 s |
| **Query step / Min interval** | Khoảng cách giữa các thời điểm đánh giá query range | Mỗi 60 s |
| **Range window** | Khoảng dữ liệu một hàm như `rate` xem để tính một điểm | `rate(counter[5m])` |
| **Aggregation bucket** | Khoảng gộp các events/logs/SQL rows | `count_over_time(...[5m])` hoặc SQL group by 1m |

Ví dụ dashboard có time range 24 giờ và panel chỉ rộng 600 pixels. Grafana có thể chọn step lớn hơn để giới hạn số điểm hiển thị. Một burst lỗi 20 giây có thể bị **làm mượt**, nhưng đó là vấn đề độ phân giải/aggregation, **khác với độ trễ ingestion**.

### 6.2. Vì sao đoạn cuối biểu đồ thường trông thấp?

Có ba nguyên nhân khác nhau:

1. **Bucket chưa hoàn tất:** Mới 10:02:20, bucket 10:02–10:03 đã trôi qua 20/60 giây, nên count hiện thấp hơn bucket đầy đủ.
2. **Data đến muộn:** Sự kiện timestamp 10:01 vẫn đang trong queue, chưa có trong response tại 10:02.
3. **Range function thiếu mẫu:** `rate(...[1m])` trên metrics scrape mỗi 60 giây có thể không đủ hai mẫu, trả no data.

Khi dùng `rate(counter[5m])`, mỗi điểm là **ước lượng tốc độ trong cửa sổ nhìn lùi 5 phút**, không phải “số request trong đúng bucket 5 phút kết thúc ngay lúc này”. Chọn nhãn panel và phép tính phù hợp.

### 6.3. Prometheus: kiểm tra mẫu cuối và tính tươi mới

Giả sử exporter của `checkout-api` có metric `up` do Prometheus scrape:

```promql
up{job="checkout-api"}
```

Nếu series đang có, biểu thức sau cho biết **tuổi của mẫu gần nhất đối với evaluation time**, tính bằng giây:

```promql
time() - timestamp(up{job="checkout-api"})
```

Khi giá trị là 70, có nghĩa là evaluation time cách timestamp của mẫu `up` khoảng 70 giây. Tuy nhiên:

- **Không phải đo trực tiếp ingestion lag**; nó phản ánh timestamp của mẫu đang được PromQL dùng, chịu tác động của scrape/lookback và backend.
- `up=0` thường là scrape thất bại có mẫu `up`, còn target biến mất hoàn toàn có thể khiến series không còn xuất hiện.
- Một mẫu đã biến mất khỏi vùng lookback có thể làm biểu thức **không trả kết quả**, thay vì hiển thị “rất cũ”.
- Cần đối chiếu **scrape target health**, `scrape_duration_seconds`, `scrape_samples_scraped` và metrics remote-write/receiver có sẵn theo triển khai.
- Time range/query instant ảnh hưởng ý nghĩa của `time()` và `timestamp(...)`; hãy kiểm tra request thực tế.

### 6.4. PromQL rate interval khác ingestion delay

Trong Grafana Prometheus data source, `$__rate_interval` được tính dựa trên interval và cấu hình scrape để hỗ trợ `rate()`. Nó giúp giảm trường hợp cửa sổ quá ngắn; nó **không bảo đảm** remote-write queue không có backlog.

Ví dụ:

```promql
sum(
  rate(http_requests_total{
    job="checkout-api",status=~"5.."
  }[$__rate_interval])
)
```

Nếu panel rỗng ở đuôi:

1. Kiểm tra **query đã nội suy** và range thực tế trong Query inspector.
2. Kiểm tra scrape interval thực, target status, sample timestamps và backend.
3. Nếu remote-write tới storage khác bị chậm, so sánh dữ liệu ở **Prometheus nguồn** với backend đích nếu quyền cho phép.
4. Kiểm tra time range/step, labels và metric count.
5. Không chỉ tăng `$__rate_interval` rồi kết luận rằng ingest lag đã được sửa.

---

## 7. Metrics, logs, traces và SQL biểu hiện dữ liệu muộn khác nhau

### 7.1. Metrics: backfill có điều kiện, không phải luôn thành công

Prometheus thường lấy mẫu tại thời điểm scrape. Khi backend metrics nhận mẫu qua remote write muộn, timestamp được giữ theo pipeline phù hợp thì query lịch sử **có thể** được bổ sung. Tuy nhiên:

- Một số backend có giới hạn về **out-of-order samples**, quá khứ quá xa hoặc retention.
- Đoạn thiếu do scrape thất bại không tự được tái tạo chỉ nhờ refresh.
- Target bị mất hoặc exporter bỏ mẫu sẽ dẫn đến khoảng trống khác với remote-write lag.
- Nếu có downsampling/recording rules, dữ liệu truy vấn ở các độ phân giải có thể không trùng kết quả tức thời.

Không hứa rằng “cứ chờ là tất cả điểm cũ sẽ hiện lại”. Cần kiểm tra **receiver accepted/rejected samples**, policy và thời hạn lưu theo backend.

### 7.2. Loki: timestamp của log và lúc dòng log xuất hiện trong tìm kiếm

Ví dụ log ứng dụng:

```json
{
  "time": "2026-12-08T10:03:20+07:00",
  "level": "error",
  "service": "checkout-api",
  "message": "payment timeout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Collector có thể parse field `time` để làm log timestamp. Nếu dòng log được đẩy đến Loki lúc 10:07, query theo khoảng 10:03 có thể hiển thị nó **sau khi** ingestion/query availability hoàn tất:

```logql
{service="checkout-api"} |= "payment timeout"
```

Để đếm các log trong mỗi cửa sổ 5 phút:

```logql
sum(
  count_over_time(
    {service="checkout-api"} |= "payment timeout" [5m]
  )
)
```

Kết quả có thể thay đổi khi log cũ được ingest thành công. Nhưng nếu log bị Loki từ chối do quá cũ hoặc ngoài cửa sổ chấp nhận out-of-order, query sẽ không tự đầy đủ về sau.

**Quan trọng:** `count_over_time` trả số **dòng log**, không phải số request lỗi. Log bị batch, sampling, rate limit hoặc dropped records vẫn có thể khiến biểu đồ thấp hơn thực tế. Labels trong ví dụ chỉ tồn tại nếu pipeline thực sự tạo label `service`.

### 7.3. Tempo: trace có thể chưa đủ spans

Một request bắt đầu lúc 10:03 có spans của `checkout-api`, `payments-service` và `database`. Nếu exporter/collector gửi một số spans đến Tempo chậm hơn, thao tác search/trace lookup gần `now` có thể chưa thấy đủ thông tin ngay.

Kiểm tra:

- `trace_id` có đúng và có được propagate qua các dịch vụ không?
- Span `start_time`, `end_time` có hợp lý với đồng hồ của từng host?
- Trace đã được export/ingest hết chưa, hay bị sampling/dropped spans?
- Time range tìm kiếm có bao phủ trace không?
- Đã vượt retention hoặc gặp quyền/tenant mismatch chưa?

Một trace bị thiếu **không chứng minh** request chưa xảy ra. Một trace có spans đến muộn **không đổi thời điểm request thực sự diễn ra**. Dùng timestamp trong traces để đặt các bước lên timeline, và ghi rõ coverage/sampling.

### 7.4. SQL: nhóm theo event time hay ingestion time?

Giả sử bảng reporting PostgreSQL `payment_events` có:

- `event_time`: thời điểm giao dịch thực sự thất bại.
- `ingested_at`: lúc hệ reporting nhận và ghi bản ghi.
- `status`: trạng thái sự kiện.

Bảng minh họa:

| event_time | ingested_at | status |
| --- | --- | --- |
| 10:03:10 | 10:03:12 | failed |
| 10:03:25 | 10:06:50 | failed |
| 10:03:40 | 10:07:05 | failed |

Tại 10:05, query theo `event_time` chỉ thấy **một** row có sự kiện 10:03. Sau 10:07, query cùng phạm vi có thể đếm **ba** rows, vì dữ liệu được backfill.

Ví dụ truy vấn theo event time để xem thời điểm lỗi xảy ra:

```sql
SELECT
  $__timeGroupAlias(event_time, '1m'),
  COUNT(*) AS failed_events
FROM payment_events
WHERE $__timeFilter(event_time)
  AND status = 'failed'
GROUP BY 1
ORDER BY 1;
```

Nếu chuyển sang nhóm theo `ingested_at`, câu hỏi trở thành **“bao nhiêu bản ghi được tiếp nhận mỗi phút?”**, có ích để kiểm tra pipeline nhưng không phản ánh thời điểm thất bại nghiệp vụ. Hai panel này có thể dùng song song, với tên và mục đích rõ ràng.

Nếu cả hai cột đều có timestamp đáng tin, có thể ước lượng độ trễ từng bản ghi:

```sql
SELECT
  event_time AS time,
  EXTRACT(EPOCH FROM (ingested_at - event_time)) AS ingestion_lag_seconds
FROM payment_events
WHERE $__timeFilter(event_time)
  AND ingested_at IS NOT NULL
ORDER BY event_time;
```

Cú pháp dành cho PostgreSQL; dữ liệu mẫu nên được lấy từ read replica/reporting DB và giới hạn truy vấn nếu bảng lớn. Giá trị âm có thể báo đồng hồ lệch hoặc định nghĩa timestamp không thống nhất; giá trị lớn chưa chắc là độ trễ riêng của database vì gồm cả upstream pipeline.

### 7.5. Cloud metrics và ingestion delay

CloudWatch, Azure Monitor và Google Cloud Monitoring thường có các yếu tố:

- Period/alignment/aggregation do service/cloud monitoring áp dụng.
- Độ trễ từ thời điểm service đo tới khi metric có thể query.
- Resource, region/account/project, namespace, metric type và dimensions.
- Loại metric: gauge, count, distribution, cumulative hoặc rate.

Không suy ra “resource không có lỗi” chỉ vì điểm ở phút cuối đang trống. Kiểm tra **thời gian publish, period và trạng thái ingestion** theo từng nguồn, nhất là khi kết hợp với Prometheus gần thời gian thực.

---

## 8. Query inspector và Explore: phân biệt lỗi dữ liệu đến muộn

Khi panel có đoạn trống sát bên phải, hãy ghi lại **cùng một truy vấn, cùng time range** rồi kiểm tra từng lớp. Trong Grafana, dùng **Inspect → Query / Query inspector** hoặc công cụ tương đương để xem request và response thực tế; trong **Explore**, thử các time ranges cố định.

### Quy trình từng bước

**Bước 1 — Chốt mốc thời gian.** Ghi:

- **Wall-clock now** tại thời điểm quan sát.
- Time range đang chọn (ví dụ `now-30m → now`).
- Effective `from/to` trong request; có **Now delay, Relative time, Time shift** hay không.
- Timezone của dashboard và nguồn.
- Auto-refresh và thời điểm refresh lần cuối.

**Bước 2 — Xem phản hồi thực tế.** Inspector Data/JSON/Query giúp xác minh backend trả:

- **Lỗi:** HTTP, permission, timeout, parse error hoặc lỗi plugin.
- **Không có series/rows:** Có thể do labels, dữ liệu chưa tới hoặc không tồn tại.
- **Có series với timestamps cũ:** Có thể last-sample age cao, query chưa có phần mới.
- **Có dữ liệu nhưng panel trống:** Cần kiểm tra transformations, field types, visibility và visualization.

**Bước 3 — Cố định một khoảng absolute.** Ví dụ đặt `10:00–10:05` và ghi số mẫu hiện có lúc 10:06. Refresh lại lúc 10:11 với **chính khoảng absolute đó**.

- Nếu số log/row **tăng trong cùng timestamp lịch sử**, có dấu hiệu backfill/ingestion đến muộn.
- Nếu số mẫu không đổi, chưa đủ kết luận là không có độ trễ; có thể source không tạo, đã bị drop, retention, hoặc chưa qua thời điểm nhận.
- Nếu query range tương đối cứ dịch theo now, rất khó tách **backfill** khỏi **range thay đổi**.

**Bước 4 — So sánh timestamp sự kiện và thời điểm tiếp nhận.** Nếu nguồn có `event_time`/`ingested_at`, đối chiếu hai trường. Nếu không có, kiểm tra collector queue/backlog, last successful send, scrape health hoặc telemetry của receiver. Không tự suy ra ingest latency chỉ từ `now - event_time` nếu bản ghi đã đến sớm nhưng thuộc một sự kiện cũ.

**Bước 5 — Kiểm tra độ phân giải.** Với Prometheus, xem step, `$__interval`, `$__rate_interval`, scrape interval và lookback. Với Loki, xem query type, limit/direction và parsing timestamp. Với Tempo, kiểm tra search range, sampling và spans. Với SQL/cloud, kiểm tra time column và publishing cadence.

**Bước 6 — Xác minh thay đổi.** Nếu quyết định thêm Now delay, đặt rõ nó áp dụng cho dashboard/panel nào, kiểm tra request mới và tránh làm hỏng dashboard cảnh báo near-real-time.

### Chẩn đoán nhanh

| Biểu hiện | Giả thuyết | Phép kiểm tra |
| --- | --- | --- |
| Dữ liệu cuối biểu đồ luôn thiếu khoảng 3 phút nhưng về sau xuất hiện | Pipeline có lag tương đối ổn định | Khóa absolute range và so hai lượt query; xem ingest timestamps/backlog |
| Bất ngờ xuất hiện điểm ở 5 phút trước khi refresh | Bản ghi đến muộn giữ event timestamp | Kiểm tra timestamp nguồn và ingestion/receiver logs |
| Điểm mới nhất là 0 nhưng up/target mất mẫu | Query/Null-to-zero làm mất phân biệt | Xem raw response và trạng thái scrape |
| Series bị thiếu dù remote write đang hoạt động | Receiver từ chối out-of-order/too-old, quota hoặc label mismatch | Xem accepted/rejected metrics, backend logs và labels |
| Tempo thiếu traces trong vài phút đầu | Export/ingest/search lag, sampling hoặc propagation | Xem collector queue, trace ID, sampling, tenant, retention |
| Logs đều lệch đúng 7 giờ | Parse timezone sai | Đối chiếu ISO timestamp, timezone nguồn và UTC |
| Cloud metrics thường khuyết 5 phút mới nhất | Publication/aggregation delay | Kiểm tra documentation/metric period và backend console |
| Một panel cũ hơn dashboard dù các panel khác gần real time | Panel Relative time/Time shift riêng hoặc source khác cadence | Xem panel overrides, Query inspector from/to và data source |

---

## 9. Thiết kế dashboard vừa phản ánh thực tế vừa không che phần thiếu

### 9.1. Hai góc nhìn cho hai mục đích

Một dashboard vận hành có thể có:

| Nhóm | Time range / xử lý | Mục đích | Nhãn rõ ràng |
| --- | --- | --- | --- |
| **Near real time** | `now-30m → now`, refresh phù hợp | Phát hiện sớm, chấp nhận đuôi chưa hoàn thiện | “Gần thời gian thực — dữ liệu phút cuối có thể đến muộn” |
| **Settled / finalized** | `now-35m → now-5m` hoặc relative range với Now delay phù hợp | So sánh số lượng đã có khả năng ổn định | “Đã lùi 5 phút để chờ pipeline” |
| **Freshness** | Gauge/Stat về age hoặc ingest lag | Biết nguồn có đang chậm không | “Tuổi mẫu gần nhất (s)” hoặc “p95 ingest lag (s)” |
| **Ingestion health** | Collector/receiver backlog, dropped samples, errors | Phân biệt không có event với mất dữ liệu | “Queue backlog”, “receiver rejected” |

**Nên hiển thị tên/description nêu rõ thời gian hiệu dụng**, tránh panel bị lùi 5 phút vẫn mang tiêu đề “Live error rate”.

### 9.2. Thể hiện khoảng chưa hoàn thiện

Một số cách thực hành:

- Ghi rõ trong panel description: `“Tín hiệu có độ trễ ingestion thường 2–4 phút; điểm cuối có thể thay đổi khi refresh.”`
- Đặt panel freshness cạnh panel SLI, để người xem biết độ tin cậy của phút mới nhất.
- Dùng annotation ghi mốc deploy, mất collector, backlog hoặc sự kiện pipeline, giúp tách lỗi hệ thống khỏi lỗi quan sát.
- Hạn chế biến null/no data thành zero nếu không có bảo đảm dữ liệu đầy đủ.
- Nếu muốn so sánh hai giai đoạn, dùng **absolute range** hoặc thuật toán time shift đã được giải thích rõ trong legend.
- Với nhiều backend khác nhau, đánh dấu backend nào có độ trễ riêng; **không giả định Prometheus, Loki, Tempo có cùng độ mới**.

### 9.3. Đừng đánh đồng Now delay với thay đổi alerting

Dashboard Now delay tác động cách **dashboard định nghĩa mốc thời gian tương đối** theo tính năng/cấu hình đang dùng. Một alert rule có evaluation interval và query riêng, có thể thuộc Grafana Alerting hoặc backend như Prometheus. Không vì thêm Now delay mà suy ra **alert evaluator cũng tự lùi lại giống dashboard**.

Đối với alert nhạy cảm dữ liệu đến muộn:

1. Xác định rõ **rule query** và thời điểm đánh giá thực tế.
2. Phân biệt trạng thái **No Data** với kết quả số 0.
3. Với nguồn có độ trễ batch, cân nhắc điều chỉnh query/evaluation time range, time offset nếu tính năng hỗ trợ và có giải thích.
4. Cân đối giữa **độ trễ phát hiện** và **giảm false alarms do bucket chưa đủ dữ liệu**.
5. Theo dõi **freshness/ingestion failure** bằng tín hiệu riêng; không chỉ kéo dài thời gian chờ để che dữ liệu thiếu.

### 9.4. Variables, transformations và data links

- **Variables:** Khi chọn `environment=prod`, bảo đảm mọi data source cùng trỏ tới môi trường ấy. Một panel đang xem Loki staging có thể khiến người điều tra nhầm là “logs production đến muộn”.
- **Transformations:** Join series theo timestamp có thể sinh null khi nguồn có cadence khác nhau hoặc khi records đến muộn. Không coi một join bị rỗng là bằng chứng không có sự kiện.
- **Data links:** Từ metric 10:03 sang log/trace nên truyền time range có **biên đủ rộng** để bao phủ timestamp event/trace, đồng thời kiểm tra ingest đã hoàn tất. Link tới Explore có thể mở đúng mốc sự kiện nhưng vẫn chưa thấy record vì data chưa đến.
- **Provisioning:** Quản lý thống nhất dashboard time settings, panel overrides, query options và descriptions qua định nghĩa version-controlled; không để một môi trường dùng delay khác mà không có lý do.

---

## 10. Thực hành: điều tra “5 phút gần đây ít lỗi bất thường”

### Bối cảnh giả định

Một ứng dụng thanh toán có:

- Prometheus scrape mỗi **30 giây**, query HTTP 5xx rate từ `http_requests_total`.
- Loki nhận log `payment timeout` qua collector có buffer/retry; độ trễ phổ biến 2–4 phút.
- Tempo thu thập traces nhưng có sampling và có thể nhận spans muộn.
- Dashboard đang chọn `now-30m → now`, auto-refresh 30 giây.

Lúc **10:12**, biểu đồ đếm logs trong 5 phút gần nhất gần bằng 0; trong khi Prometheus error rate bắt đầu tăng. Đến **10:17**, Loki lại xuất hiện logs có timestamp 10:09–10:12.

### Phần A — Kiểm tra không mất ngữ cảnh

1. Ghi lại **time range, timezone, refresh, data source UID, labels và query refId**.
2. Mở panel Logs hoặc Explore, chạy:

```logql
{service="checkout-api"} |= "payment timeout"
```

3. Kiểm tra timestamps từng dòng, không nhầm timestamp event với lúc đang mở dashboard.
4. Chuyển sang range **absolute 10:08–10:12**; lưu số log đang thấy tại 10:12. Đến 10:17 refresh đúng khoảng đó rồi đối chiếu.
5. Nếu số log tăng khi giữ cùng range và labels, đã có bằng chứng **dữ liệu lịch sử xuất hiện muộn**. Kiểm tra queue/backlog và timestamp collector để khoanh vùng nguyên nhân.

### Phần B — Kiểm tra Prometheus độc lập

Trong Explore, thử:

```promql
sum(
  rate(http_requests_total{
    job="checkout-api",status=~"5.."
  }[$__rate_interval])
)
```

Xem request đã nội suy `$__rate_interval`, scrape interval/step, response series và thời điểm mẫu cuối. So sánh với collector/remote-write nếu có.

**Không dùng error rate Prometheus để chứng minh chính xác số log bị trễ**: mỗi request lỗi có thể sinh nhiều log, một số không có log, và các pipeline có timestamp khác nhau.

### Phần C — Thử Now delay cho báo cáo ổn định

Giả sử thống kê cho thấy p95 ingestion lag Loki khoảng 3 phút, p99 khoảng 5 phút (số liệu giả định). Với một dashboard báo cáo, cân nhắc **Now delay = 5m**.

Lúc `now = 10:12` với `now-30m → now`, phạm vi hiệu dụng xấp xỉ:

```text
Không delay: 09:42 → 10:12
Delay 5m:    09:37 → 10:07
```

Kiểm tra bằng Query inspector rằng from/to đúng như mong muốn. Mốc 10:07 có cơ hội ổn định hơn, nhưng **không phải bảo đảm hoàn thiện 100%**; các đợt lag bất thường vẫn có thể làm thay đổi quá khứ.

Với dashboard ứng cứu, vẫn giữ panel trực tiếp tới `now` kèm chỉ báo freshness để không bỏ lỡ sự cố mới. Nếu dashboard kết hợp Prometheus và Loki, tránh âm thầm làm người xem tin cả hai có cùng độ trễ.

### Phần D — Kết luận sự cố

Viết kết luận gồm:

- **Triệu chứng:** Panel log ở phút cuối thấp bất thường khi error rate đã tăng.
- **Bằng chứng:** Cùng một absolute range sau 5 phút có thêm log cũ với event timestamps giữ nguyên.
- **Giả thuyết:** Buffer/retry collector hoặc ingestion/indexing lag.
- **Kiểm tra thêm:** Queue age/backlog, accepted/rejected logs, timeline ingestion, đồng hồ và labels.
- **Biện pháp giao diện:** Panel freshness + Now delay có nhãn rõ cho báo cáo đã ổn định.
- **Biện pháp hệ thống:** Sửa pipeline nếu lag vượt SLO; Now delay không thay thế hành động này.

---

## 11. Các lỗi tư duy thường gặp

| Kết luận vội | Vì sao sai hoặc chưa đủ bằng chứng | Cách tiếp cận đúng |
| --- | --- | --- |
| “Refresh một lần mà số lịch sử thay đổi thì Grafana sai.” | Data được ingest muộn với event timestamp cũ | So sánh absolute range và ingest timestamps |
| “No data chính là 0 lỗi.” | No data có thể do thiếu samples, pipeline hỏng hoặc query sai | Phân biệt response rỗng với mẫu có giá trị 0 |
| “Auto-refresh 5 s sẽ giúp nhận log nhanh hơn.” | Refresh không điều khiển tốc độ collector/backend | Đo ingestion lag và giảm backlog tại pipeline |
| “Cứ đặt Now delay 10 phút là giải quyết được sự cố.” | Delay chỉ lùi khoảng xem, có thể che incident mới | Kết hợp dashboard live, freshness và sửa pipeline |
| “Scrape 30 s thì point cuối chắc chắn mới nhất 30 s.” | Scrape thất bại, remote-write lag hoặc lookback ảnh hưởng | Kiểm tra last sample age và target/receiver health |
| “Log ở 10:07 chứng tỏ lỗi xảy ra lúc 10:07.” | 10:07 có thể là lúc collector nhận, không phải event time | Kiểm tra log timestamp parser và event field |
| “Tempo không tìm ra trace mới nghĩa là request không xảy ra.” | Sampling, propagation và ingestion lag có thể gây thiếu | Đối chiếu metric, log, trace ID và pipeline |
| “Hai panels có cùng time range thì dữ liệu hoàn thiện như nhau.” | Mỗi backend có publishing/ingestion cadence riêng | Hiển thị độ mới riêng và kiểm tra time alignment |
| “Now delay của dashboard chắc chắn tác động mọi alert rule.” | Alerting có evaluation/query độc lập | Kiểm tra cấu hình thực tế ở alert evaluator |

---

## 12. Câu hỏi tự kiểm tra

**Câu 1 — Hiểu now.** Lúc 15:20, dashboard chọn `now-1h → now`. Sau 10 phút, Grafana refresh. Hai khoảng from/to có gì khác nhau nếu không dùng Now delay? Nếu time range absolute là 14:20–15:20 thì sao?

**Câu 2 — Tính Now delay.** Lúc 10:12, dashboard dùng `now-30m → now` và Now delay 4m. Hãy tính from/to hiệu dụng.

**Câu 3 — Backfill.** Lúc 10:05, truy vấn log absolute 10:00–10:04 thấy 5 dòng lỗi. Lúc 10:09, cùng truy vấn thấy 40 dòng lỗi, phần lớn timestamp 10:03. Kết luận chắc chắn nhất là gì? Điều gì còn cần xác minh?

**Câu 4 — Scrape hay ingest.** Prometheus scrape mỗi 60 giây. Query `rate(http_requests_total[30s])` không có data. Có nên kết luận remote-write ingestion bị trễ không?

**Câu 5 — SQL event time.** Một bản ghi có `event_time = 10:01` và `ingested_at = 10:05`. Nếu nhóm theo event_time, nó nằm ở phút nào? Nếu nhóm theo ingested_at? Truy vấn nào phù hợp cho dashboard số lỗi thực tế xảy ra theo phút?

**Câu 6 — Hai dashboards.** Dashboard ứng cứu gần thời gian thực và báo cáo cuối ngày đều lấy từ cùng Loki, thường lag 3 phút. Có nên đặt Now delay 5m cho cả hai không? Vì sao?

**Câu 7 — Đo độ mới.** `time() - timestamp(up)` trả 50. Có được kết luận “Loki đang trễ 50 giây” không?

**Câu 8 — Traces.** Một `trace_id` không xuất hiện trong Tempo ngay sau lỗi nhưng xuất hiện vài phút sau. Hãy nêu ba nhóm nguyên nhân/điều kiện cần kiểm tra.

### Đáp án tham khảo

1. Tại 15:20, khoảng tương đối là 14:20–15:20; tại 15:30 thành 14:30–15:30. Absolute 14:20–15:20 vẫn giữ nguyên, nếu không bị cấu hình khác tác động.
2. `now_hiệu_dụng = 10:08`; from = **09:38**, to = **10:08**.
3. Dữ liệu **được truy vấn thấy bổ sung ở mốc lịch sử** trong cùng phạm vi. Có thể là ingestion muộn/backfill; cần kiểm tra event/ingestion timestamps, collector/receiver, trạng thái backend và đảm bảo query không thay đổi labels/tenant.
4. **Không.** `rate` thường cần ít nhất hai samples; cửa sổ 30 giây ngắn hơn scrape interval 60 giây. Sửa query/rate interval hoặc cấu hình scrape; chưa có bằng chứng remote-write chậm.
5. Nhóm theo event time: **10:01**; nhóm theo ingestion: **10:05**. Để phản ánh lúc sự kiện xảy ra, chọn event_time, đồng thời ghi chú tính chưa hoàn thiện của dữ liệu đến muộn.
6. Không nên mặc định. Dashboard live cần phát hiện sớm, có thể giữ now kèm freshness; dashboard báo cáo có thể lùi 5 phút, ghi rõ độ trễ và kiểm tra p95/p99 lag thực tế.
7. Không. Biểu thức dùng timestamp của mẫu **Prometheus `up`**, không đo trực tiếp Loki ingestion lag.
8. Kiểm tra export/collector queue và ingestion/search delay, sampling/dropped spans, trace context/ID, tenant/time range và retention. Việc tìm thấy trace muộn không tự chứng minh mọi spans đã đến đủ.

---

## 13. Checklist trước khi công bố dashboard thời gian

- [ ] Biết rõ timestamp ở nguồn là **event, scrape, receive hay ingestion time**.
- [ ] Có mô tả **độ mới dữ liệu** và cách xử lý dữ liệu muộn của từng backend.
- [ ] Đã xác minh hiệu lực của `now`, time range tuyệt đối/tương đối, timezone và dashboard/panel overrides.
- [ ] Refresh interval phù hợp với cadence nguồn và không gây tải thừa.
- [ ] Đã xem Query inspector để kiểm tra from/to, interval/step, query type và response.
- [ ] Đã tách **no data**, **giá trị 0**, **bucket chưa hoàn tất** và **ingestion delay**.
- [ ] Rate interval/histogram/log aggregation dùng khoảng cửa sổ hợp lý.
- [ ] Nếu dùng Now delay, đã ghi rõ thời gian bị lùi và tác động tới khả năng phát hiện sớm.
- [ ] Có tín hiệu kiểm tra **last sample age, queue/backlog, dropped/rejected records** khi nguồn hỗ trợ.
- [ ] Logs, traces, metrics, SQL và cloud panels không được mặc định cùng độ trễ/timestamp semantics.
- [ ] Transformations và links không che giấu sự khác biệt theo thời gian.
- [ ] Alert rules được xác minh độc lập, có xử lý No Data và độ trễ theo chính sách phù hợp.

## 14. Ghi nhớ và tài liệu đọc thêm

Dữ liệu đến muộn chủ yếu gây hiểu nhầm ở **phần cuối biểu đồ** hoặc làm **lịch sử thay đổi khi refresh**. `now` trong Grafana là mốc để tạo khoảng truy vấn tương đối; **Now delay** lùi mốc ấy khi cần chờ dữ liệu ổn định nhưng có đánh đổi về thời gian phát hiện. Cách điều tra đáng tin cậy là kiểm tra **event time, ingestion lag, from/to thực tế, scrape/step/range window và raw response**, rồi mới sửa panel.

Bài học có thể áp dụng cho Prometheus, Loki, Tempo và nguồn SQL/cloud; mỗi nguồn cần xác minh cách đặt timestamp và điều kiện chấp nhận bản ghi muộn. Đừng dùng thiết lập dashboard để che một pipeline đang bỏ dữ liệu.

Tài liệu tham khảo chính thức:

- [Grafana — Set dashboard time range](https://grafana.com/docs/grafana/latest/dashboards/use-dashboards/#set-dashboard-time-range)
- [Grafana — Configure dashboard time settings](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/modify-dashboard-settings/)
- [Grafana — Query inspector](https://grafana.com/docs/grafana/latest/visualizations/explore/explore-inspector/)
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/)
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)
