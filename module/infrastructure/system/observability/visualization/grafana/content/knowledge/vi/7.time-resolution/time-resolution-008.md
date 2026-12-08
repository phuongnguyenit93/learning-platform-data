# Dùng `$__rate_interval` với Prometheus theo khoảng thu thập

> **Chương:** Thời gian và độ phân giải  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Phạm vi:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Khi người dùng phóng to một biểu đồ Grafana, một truy vấn PromQL sử dụng `rate()` có thể đột nhiên trả **No data**, mặc dù dịch vụ và Prometheus vẫn hoạt động. Nguyên nhân phổ biến là **cửa sổ tính tốc độ quá ngắn so với chu kỳ lấy mẫu (scrape interval)**. Biến tích hợp `$__rate_interval` của Grafana được thiết kế để chọn khoảng nhìn lại hợp lý cho những phép tính như `rate()`, `irate()` và `increase()` trên **counter**, dựa vào độ phân giải và chu kỳ scrape được cấu hình.

Bài học tập trung vào cách sử dụng `$__rate_interval` với **Prometheus data source**. Người học sẽ phân biệt chu kỳ scrape, bước đánh giá truy vấn và cửa sổ range vector; hiểu công thức của biến; kiểm chứng giá trị Grafana nội suy; sử dụng trong các chỉ số lưu lượng, lỗi và histogram; phát hiện giới hạn của giá trị tự động khi dashboard phục vụ điều tra sự cố.

**Kết quả mong đợi:** Đọc được một biểu đồ PromQL dưới nhiều time range mà không nhầm khoảng thu thập với độ phân giải hiển thị; biết chọn/cấu hình scrape interval tương ứng; giải thích vì sao một biểu đồ mất điểm, xuất hiện đường phẳng hoặc làm mượt đỉnh; biết khi nào giữ cửa sổ cố định thay vì dùng biến tự động.

## 1. Ba loại khoảng thời gian không được nhầm lẫn

Một biểu đồ Prometheus trong Grafana có ít nhất **ba tham số thời gian**:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Scrape interval** | Khoảng thời gian Prometheus **thu thập mẫu** từ target | Mỗi 15 giây |
| **Query step / resolution** | Khoảng cách giữa các **thời điểm đánh giá** khi Grafana gọi Prometheus range query | Đánh giá mỗi 30 giây |
| **Range selector / lookback window** | Độ dài **cửa sổ mẫu lịch sử** mà hàm như `rate(metric[...])` sử dụng tại mỗi thời điểm đánh giá | Dùng 1 phút mẫu gần nhất |

Ví dụ một counter có các mẫu ở `10:00:00`, `10:00:15`, `10:00:30`, `10:00:45`, `10:01:00`. Khi đánh giá:

```promql
rate(http_requests_total{service="checkout"}[1m])
```

ở `10:01:00`, Prometheus dùng những mẫu phù hợp trong khoảng nhìn lại 1 phút tính từ thời điểm đánh giá. Kết quả là **một tốc độ tăng ước lượng theo giây**, không phải counter tại thời điểm đó. Khi đánh giá range query ở nhiều mốc, ta có **nhiều giá trị tốc độ** để vẽ Time series.

~~~mermaid
flowchart TD
    S["Scrape: tạo mẫu mỗi 15s"] --> TS["Dữ liệu counter có timestamp"]
    TS --> E["Query range: đánh giá ở các mốc cách nhau theo step"]
    E --> W["Mỗi mốc: rate() xem các mẫu trong lookback window"]
    W --> R["Kết quả: requests/s theo thời gian"]
    R --> G["Grafana Time series"]
~~~

**Bước đánh giá 30 giây không đồng nghĩa Prometheus scrape mỗi 30 giây.** Grafana có thể yêu cầu giá trị ở những thời điểm không khớp với thời điểm scrape; hàm PromQL dùng các mẫu nằm trong cửa sổ cho từng mốc đánh giá.

### Vì sao `rate()` cần cửa sổ đủ dài?

`rate()` phải có **ít nhất hai mẫu** của một chuỗi counter trong range vector để tính độ dốc. Nếu cửa sổ ngắn hơn khoảng cách giữa hai mẫu, nhiều thời điểm đánh giá sẽ có một hoặc không có mẫu, dẫn tới **không có kết quả**. Hai mẫu chỉ vừa đủ cũng dễ khiến kết quả biến động mạnh khi có jitter, missed scrape hoặc counter reset.

Ví dụ target scrape mỗi 15 giây, nhưng dùng:

```promql
rate(http_requests_total{service="checkout"}[10s])
```

Cửa sổ 10 giây thường không chứa được hai mẫu cách nhau khoảng 15 giây. Biểu đồ có thể trống hoặc đứt đoạn dù counter đang tăng bình thường. Tăng độ phân giải panel **không làm Prometheus tạo thêm mẫu mà nó chưa scrape**.

## 2. `$__interval` khác `$__rate_interval` như thế nào?

Trong panel dùng **Prometheus data source**, Grafana cung cấp các biến tích hợp liên quan tới độ phân giải.

| Biến | Chức năng thường dùng | Điều cần nhớ |
|---|---|---|
| `$__interval` | Khoảng thời gian ước tính dựa trên time range và độ rộng/độ phân giải panel; dùng cho các phép nhóm theo khoảng, khi thích hợp | **Có thể nhỏ hơn scrape interval** khi zoom vào |
| `$__interval_ms` | Biểu diễn `$__interval` theo mili giây | Dùng trong ngữ cảnh cần số mili giây; không tự tạo thêm mẫu |
| `$__rate_interval` | Cửa sổ được tính riêng cho **rate query với Prometheus** | Bảo đảm cửa sổ tối thiểu theo scrape interval được Grafana biết, có thêm vùng chồng với query step |
| Query **Min step** | Giá trị tối thiểu liên quan bước đánh giá và có thể **ghi đè scrape interval dùng để tính rate interval** cho truy vấn Prometheus | Cần khớp chu kỳ scrape thực của các series đang hỏi |
| Panel **Min interval** | Hạn chế khoảng tự động của panel/step trong những ngữ cảnh áp dụng | **Không trực tiếp thay thế** scrape interval được dùng để tính `$__rate_interval` |

Nếu đặt `rate(metric[$__interval])`, lúc xem biểu đồ trong khoảng 24 giờ có thể ổn nhưng khi zoom còn 5 phút, `$__interval` giảm xuống vài giây và `rate()` không còn đủ hai mẫu. Khi đặt `rate(metric[$__rate_interval])`, cửa sổ thường không ngắn hơn ngưỡng được tính từ chu kỳ scrape của Prometheus.

**Đừng nhầm `$__rate_interval` với một dashboard variable tự tạo.** Đây là biến tích hợp của Grafana khi làm việc với Prometheus, được nội suy trước khi gửi query. Nó không phải hàm của ngôn ngữ PromQL và không được Prometheus hiểu nếu gửi nguyên văn trực tiếp vào giao diện Prometheus.

## 3. Công thức chọn cửa sổ `$__rate_interval`

Theo cách tính được Grafana mô tả cho Prometheus:

```text
$__rate_interval = max($__interval + scrape_interval, 4 * scrape_interval)
```

Trong đó:

- `$__interval` là độ phân giải thời gian mà Grafana tính cho truy vấn/panel.
- `scrape_interval` là chu kỳ scrape **được Grafana sử dụng để tính toán**, lấy từ **Min step** của truy vấn Prometheus nếu có, nếu không lấy từ **Scrape interval** của cấu hình Prometheus data source. Nó phải phản ánh chu kỳ scrape của target liên quan.
- `max(a,b)` chọn giá trị lớn hơn, tránh cửa sổ quá ngắn.

Hai nhánh công thức giải quyết hai nhu cầu:

1. **`4 × scrape_interval`:** cửa sổ tối thiểu tương đối bền vững khi có sai lệch thời gian scrape hoặc một số mẫu không xuất hiện; lớn hơn mức tối thiểu hai mẫu của `rate()`.
2. **`$__interval + scrape_interval`:** khi độ phân giải panel lớn, cửa sổ nhìn lại dài hơn bước đánh giá một khoảng scrape, tạo **vùng chồng** giữa các cửa sổ liên tiếp, giảm nguy cơ bỏ qua thay đổi counter ngay ranh giới.

### Ví dụ tính tay

Giả sử Grafana biết chu kỳ scrape là **15 giây**:

| `$__interval` | `$__interval + scrape` | `4 × scrape` | `$__rate_interval` |
|---:|---:|---:|---:|
| 5s | 20s | 60s | **60s** |
| 15s | 30s | 60s | **60s** |
| 30s | 45s | 60s | **60s** |
| 1m | 1m15s | 60s | **1m15s** |
| 5m | 5m15s | 60s | **5m15s** |
| 10m | 10m15s | 60s | **10m15s** |

Nếu chu kỳ scrape là **30 giây**, với `$__interval = 10s` thì:

```text
max(10s + 30s, 4 * 30s) = max(40s, 120s) = 120s
```

Điểm chính: **`$__rate_interval` có thể lớn hơn nhiều `$__interval`**. Đó là chủ đích của nó. Nó chọn lượng dữ liệu lịch sử cần để **tính một điểm rate**, không phải số giây cách nhau giữa các điểm trên trục X.

### Tại sao cần cửa sổ chồng nhau?

Giả sử `step = 60s` và scrape interval `= 15s`. Nếu đánh giá các cửa sổ 60 giây liên tiếp, những thay đổi counter nằm sát biên cửa sổ có nguy cơ bị quan sát không đầy đủ, phụ thuộc cách lựa chọn mẫu trong khoảng. Khi dùng cửa sổ `75s = 60s + 15s`, hai khoảng liên tiếp chồng nhau khoảng 15 giây, giúp mẫu ở biên được tính trong ít nhất một khoảng.

~~~text
time:          00s   15s   30s   45s   60s   75s   90s  105s  120s
scrape:         |-----|-----|-----|-----|-----|-----|-----|-----|
window @60s:  [=========== 75s lookback ===========]
window @120s:                     [=========== 75s lookback ===========]
                                      overlap about 15s
~~~

Sơ đồ chỉ minh họa nguyên lý chồng cửa sổ. Trong hệ thực, thời gian scrape có jitter, delay hoặc gián đoạn; **công thức không bảo đảm không mất dữ liệu** nếu pipeline lấy mẫu bị lỗi. Nó không thay thế theo dõi target health và kiểm chứng dữ liệu thô.

## 4. Chọn đúng scrape interval trong Grafana

Độ tin cậy của `$__rate_interval` phụ thuộc lớn vào việc **Grafana biết đúng chu kỳ scrape của chuỗi đang truy vấn**.

### Nguồn của thông số

1. **Prometheus thực tế:** file cấu hình/điều kiện scrape của Prometheus quyết định chu kỳ thu thập. Có thể có `global.scrape_interval` và giá trị riêng theo từng `scrape_config`/job.
2. **Prometheus data source trong Grafana:** có thiết lập **Scrape interval** (hoặc tên tương đương theo phiên bản). Đây là giá trị mặc định Grafana sử dụng khi tính `$__rate_interval` nếu query không ghi đè.
3. **Truy vấn Prometheus trong panel:** tùy chọn **Min step** có thể chỉ định chu kỳ phù hợp của query đó. Đối với phép tính `$__rate_interval`, Grafana sử dụng giá trị này thay cho scrape interval của data source khi được đặt.

Ví dụ cấu hình Prometheus giả định:

```yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: checkout-api
    scrape_interval: 30s
    static_configs:
      - targets:
          - checkout:8080
```

Khi query chỉ lấy job `checkout-api` scrape mỗi **30 giây**, nhưng Grafana được cấu hình mặc định **15 giây**, công thức có thể chọn cửa sổ tối thiểu **60 giây** thay vì **120 giây**. Cửa sổ 60 giây thường chỉ chứa rất ít mẫu 30 giây và dễ bị ảnh hưởng bởi missed scrape. Hãy đặt **Min step phù hợp**, chẳng hạn `30s`, cho query cần xử lý job này, hoặc tổ chức data source/query theo các nhóm interval phù hợp.

**Không chọn Min step chỉ để làm đường “mượt hơn”.** Min step tác động tới cách Grafana tính dữ liệu/độ phân giải và với `$__rate_interval` nó còn có thể thay đổi cửa sổ tính rate. Nếu các job dùng những scrape interval khác nhau trong cùng query, phải quyết định cửa sổ đủ hợp lý cho các series liên quan; không có một giá trị tự động nào đảm bảo tối ưu hoàn hảo cho mọi job.

### Xác minh chu kỳ scrape thật

- Nếu có quyền, kiểm tra cấu hình Prometheus và thông tin target/job trong giao diện Prometheus. Đừng suy đoán chu kỳ từ tiêu đề dashboard.
- Với một chuỗi `up` của target thực, lệnh `count_over_time(up{job="checkout-api"}[5m])` có thể hỗ trợ **ước lượng số mẫu** trong 5 phút. Target scrape 15 giây bình thường thường có khoảng 20 mẫu trong cửa sổ 5 phút; kết quả dao động tùy ranh giới, gián đoạn và thời điểm đánh giá. `up=0` vẫn có thể là **mẫu** cho lần scrape thất bại.
- Kiểm tra **Query inspector** để xem query đã nội suy và khoảng step Grafana dùng. Giá trị trên UI/inspector là bằng chứng về query gửi đi, còn dữ liệu thực tế phải được đối chiếu với lịch scrape.
- Khi dùng remote storage, federation, downsampling hoặc dữ liệu đã ghi bằng recording rules, **cadence thực của series** có thể khác scrape interval của target ban đầu. Lúc đó cần xét interval của chính dữ liệu đang đọc.

Lưu ý: **Panel Min interval** và **Prometheus query Min step** là hai khái niệm có liên quan nhưng không đồng nhất; thay Min interval không nên được coi là cách chắc chắn cập nhật đầu vào `scrape_interval` cho `$__rate_interval`.

## 5. Dùng `$__rate_interval` đúng chỗ trong PromQL

### 5.1. Lưu lượng requests/giây từ counter

Giả sử ứng dụng xuất `http_requests_total` và có nhãn `service`, `env`:

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      env="staging"
    }[$__rate_interval]
  )
)
```

Ở đây, `rate(...[$__rate_interval])` tính tốc độ tăng **mỗi giây** trên cửa sổ Grafana chọn. `sum` gộp các series sau khi đã xử lý reset của từng counter. Đơn vị kết quả là **requests/second**, không phải “số request trong cửa sổ”.

Nếu cần giữ dịch vụ để so sánh:

```promql
sum by (service) (
  rate(
    http_requests_total{
      env="staging",
      service=~"checkout|payment"
    }[$__rate_interval]
  )
)
```

**Đặt `rate` trước khi `sum`**, vì `rate` cần nhận ra counter reset riêng ở mỗi series. `rate(sum(http_requests_total)[...])` không tương đương và cú pháp còn cần subquery; đừng gom counter trước rồi mới xử lý reset.

### 5.2. Tốc độ lỗi và tỷ lệ lỗi HTTP 5xx

Tốc độ lỗi (errors/second):

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      env="staging",
      status=~"5.."
    }[$__rate_interval]
  )
)
```

Tỷ lệ lỗi, trả về **tỷ số 0–1**:

```promql
sum(rate(http_requests_total{service="checkout",env="staging",status=~"5.."}[$__rate_interval]))
/
sum(rate(http_requests_total{service="checkout",env="staging"}[$__rate_interval]))
```

Trong Grafana, chọn unit **Percent (0.0–1.0)** khi query trả tỷ số. Nếu tự nhân `100` thì dùng đơn vị **Percent (0–100)**. Không coi `0.02` là `0.02%` khi query chưa nhân `100`.

**Cảnh báo:** nếu không có lưu lượng hoặc chuỗi 5xx không tồn tại trong time range, mẫu số và tử số có thể rỗng/không hữu hạn. `$__rate_interval` chỉ điều chỉnh cửa sổ tính; nó **không biến “No data” thành 0 lỗi** và không giải quyết semantic của tỷ lệ lỗi khi không có requests.

### 5.3. P95 latency từ classic histogram

Giả sử nguồn xuất metric bucket `http_request_duration_seconds_bucket`:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout",
        env="staging"
      }[$__rate_interval]
    )
  )
)
```

`rate` được tính **trên từng counter bucket**, sau đó tổng hợp theo `le` và đưa vào `histogram_quantile`. Kết quả là **ước lượng p95 theo giây** dựa trên bucket. Chọn unit seconds; Grafana có thể định dạng hiển thị thành milliseconds.

Nếu muốn p95 **theo service**, giữ `service` trong aggregation: `sum by (service, le)(...)`. Với **native histogram**, truy vấn khác với classic histogram; không áp dụng `_bucket` cho metric native không có các chuỗi bucket như ví dụ.

### 5.4. Không áp dụng bừa cho gauge, logs hoặc traces

Không dùng `rate()` trên gauge như nhiệt độ, lượng bộ nhớ đang sử dụng hoặc độ dài hàng đợi nếu mục tiêu là đọc giá trị hiện tại. Với gauge:

```promql
process_resident_memory_bytes{job="checkout-api"}
```

đã là dữ liệu số có timestamp; chọn Time series/Stat và đơn vị bytes. `$__rate_interval` không giúp nó “chính xác hơn” khi hiển thị giá trị bộ nhớ.

Tương tự, `$__rate_interval` được tài liệu hóa cho **truy vấn Prometheus**, không phải một cơ chế chung để tự động chọn cửa sổ LogQL của Loki hay tìm traces trong Tempo. Trong dashboard nhiều tín hiệu, Prometheus dùng biến này cho tốc độ counter, còn Loki/Tempo có ngữ nghĩa query/time range riêng. Vẫn cần giữ cùng mốc thời gian sự cố để đối chiếu metrics–logs–traces.

## 6. Zoom, độ rộng panel và ý nghĩa thống kê

Giá trị `$__interval` thường thay đổi khi người dùng:

- Chọn dashboard time range 15 phút, 1 giờ, 1 ngày hoặc 7 ngày.
- Thu/phóng khoảng thời gian bằng cách chọn vùng trên biểu đồ.
- Thay đổi kích thước/độ rộng panel hoặc giới hạn **Max data points** trong các trường hợp Grafana dùng chúng để tính độ phân giải.

Vì `$__rate_interval` có thành phần `$__interval`, cửa sổ tính rate cũng có thể thay đổi. Ví dụ:

| Ngữ cảnh | Ví dụ `$__interval` | Scrape interval | Cửa sổ rate tính được |
|---|---:|---:|---:|
| Xem gần 15 phút, panel rộng | 5s | 15s | 60s |
| Xem 1 giờ | 30s | 15s | 60s |
| Xem 1 ngày | 2m | 15s | 2m15s |
| Xem 7 ngày | 10m | 15s | 10m15s |

Các giá trị `$__interval` trên **chỉ để minh họa**, không phải mức cố định Grafana dùng cho mọi kích cỡ panel hoặc cấu hình. Với cùng một metric, hai panel khác kích thước có thể nhận độ phân giải khác nhau.

### Ý nghĩa của đường bị “mượt”

Nếu cửa sổ `rate()` là 60 giây, một đợt lỗi kéo dài 20 giây có thể thể hiện thành đỉnh khá sắc. Khi xem nhiều ngày và cửa sổ tăng thành 10 phút, cùng đợt lỗi bị **trung bình hóa** trên khoảng dài hơn; đường có thể trông thấp hơn nhiều. Đây là khác biệt **ngữ nghĩa của phép đo** chứ không chỉ số pixel.

Vì vậy:

1. Dashboard overview dài ngày nên trình bày chỉ số theo độ phân giải phù hợp, tránh quá nhiều series/points.
2. Khi điều tra incident ngắn, thu nhỏ time range để giảm cửa sổ rate và nhìn rõ burst.
3. Nếu cần so sánh chính xác “tốc độ trung bình 5 phút” giữa nhiều time range, có thể chọn **cửa sổ cố định `[5m]`**, miễn nó đủ dài so với scrape interval và tương thích mục tiêu thống kê.
4. Không đặt tên panel `5-minute error rate` nếu query dùng `[$__rate_interval]` và cửa sổ có thể thành 10 phút. Có thể đặt `HTTP 5xx rate (adaptive window)` hoặc giải thích trong description.

**Phân biệt:** `$__rate_interval` giúp chọn một **cửa sổ phù hợp cho phép tính rate**, không bảo đảm bảo toàn mọi spike. Muốn phát hiện burst rất ngắn mà scrape mỗi 30 giây, cần xem lại tần suất thu thập, instrumentation và mục tiêu quan sát; không thể chỉ tăng điểm vẽ trên Grafana.

## 7. `rate`, `irate`, `increase`: không hoán đổi ý nghĩa

| Hàm | Kết quả | Khi phù hợp | Lưu ý khi dùng `$__rate_interval` |
|---|---|---|---|
| `rate(counter[window])` | Tốc độ tăng trung bình **mỗi giây** trong cửa sổ | Lưu lượng, lỗi, tốc độ tăng của counter; alert tương đối ổn định | Lựa chọn mặc định hữu ích cho panel rate |
| `irate(counter[window])` | Tốc độ tức thời ước tính từ **hai mẫu cuối** trong cửa sổ | Xem spike biến động nhanh trên biểu đồ | Vẫn cần đủ mẫu; có thể dao động hơn `rate`; cửa sổ lớn chủ yếu giúp tìm hai mẫu cuối |
| `increase(counter[window])` | Tổng tăng ước lượng của counter trong cửa sổ (được extrapolate theo semantics PromQL) | Hỏi số sự kiện tăng trong **một khoảng xác định** | Dùng `$__rate_interval` làm cửa sổ thay đổi theo zoom; kết quả không còn là “số trong 5 phút” cố định |

Ví dụ:

```promql
sum(irate(http_requests_total{service="checkout"}[$__rate_interval]))
```

Có thể dùng khi muốn xem biến động nhanh và chấp nhận nhiễu. Với alert liên quan tốc độ lỗi, thường ưu tiên `rate()` cùng khoảng thời gian phù hợp.

```promql
sum(increase(http_requests_total{service="checkout"}[5m]))
```

Thể hiện tổng tăng ước lượng **trong 5 phút** tại mỗi mốc đánh giá. Đừng đổi `[5m]` sang `[$__rate_interval]` rồi tiếp tục đặt tên “Number of requests in the last 5 minutes” nếu biến có thể nội suy thành 1 phút hay 20 phút.

Đặc biệt, alert evaluation và recording rules chạy trong Prometheus/alerting backend cần **range selector cụ thể** theo yêu cầu của hệ thống; không được phụ thuộc một biến frontend như `$__rate_interval` vì Prometheus không biết biến Grafana nếu không qua bước nội suy.

## 8. Cách kiểm tra `$__rate_interval` đã được nội suy đúng

### Bước A — Xác minh target scrape

Trong hệ thực hành, tìm `scrape_interval` của job mà query lấy dữ liệu. Ví dụ Prometheus job `checkout-api` scrape mỗi 15 giây. Đối chiếu với giá trị **Scrape interval** trong cấu hình Prometheus data source và **Min step** của query nếu có.

Không đánh giá tính đúng của một query chỉ bằng việc data source "Save & test" thành công: bước này xác nhận kết nối, còn khoảng scrape cần đọc từ cấu hình và dữ liệu thật.

### Bước B — Kiểm tra query trước và sau nội suy

Trong Grafana:

1. Mở **Explore → Prometheus** hoặc trình sửa panel có query tương đương.
2. Nhập:

   ```promql
   sum(rate(http_requests_total{service="checkout"}[$__rate_interval]))
   ```

3. Chọn time range 1 giờ và chạy query.
4. Mở **Query inspector / Inspect** (tên mục tùy phiên bản) để xem câu truy vấn và request đã gửi đến Prometheus. Tìm chỗ `[$__rate_interval]` được thay bằng khoảng thời gian cụ thể, ví dụ `[1m]` nếu công thức và cấu hình cho kết quả đó.
5. Zoom time range ngắn và dài, chạy lại và so sánh giá trị range selector cùng step.

Ghi rõ **giá trị thực quan sát được**; không khẳng định mỗi máy đều phải nội suy thành 1 phút vì nó phụ thuộc scrape interval và các tùy chọn độ phân giải.

### Bước C — Thử ba cách viết

Dùng cùng metric, labels và time range, tạo ba query:

```promql
# A: cửa sổ tự động theo rate
sum(rate(http_requests_total{service="checkout"}[$__rate_interval]))
```

```promql
# B: cửa sổ theo độ phân giải panel
sum(rate(http_requests_total{service="checkout"}[$__interval]))
```

```promql
# C: cửa sổ cố định 5 phút
sum(rate(http_requests_total{service="checkout"}[5m]))
```

**Lưu ý:** ba đoạn trên là ba query riêng; dòng bắt đầu bằng `#` là chú thích trong PromQL khi môi trường hỗ trợ cú pháp đó. Người học có thể bỏ dòng chú thích nếu trình soạn thảo không chấp nhận.

Đối chiếu:

- Khi zoom rất gần, **B** có thể trả No data/đứt đoạn nếu `$__interval` nhỏ hơn khoảng cách mẫu.
- **A** thường ổn định hơn vì có ngưỡng tối thiểu theo scrape interval.
- **C** cho cùng định nghĩa cửa sổ 5 phút ở mọi time range, nhưng có thể làm mượt những đợt biến động ngắn dù đã zoom gần.
- Khi zoom xa, **A** có thể tăng cửa sổ tính và cho xu hướng mượt hơn **C**.

Không giả định sự khác biệt sẽ xuất hiện trong mọi hệ thống: scrape cadence, metric, step, caching và số điểm dữ liệu đều có ảnh hưởng.

## 9. Các lỗi điển hình và nguyên nhân thực

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách xử lý |
|---|---|---|
| `rate(metric[$__interval])` trống khi zoom gần | Cửa sổ nhỏ hơn chu kỳ mẫu, không có đủ hai mẫu | Thử `$__rate_interval` và xác minh scrape interval |
| `rate(metric[$__rate_interval])` vẫn trống | Metric/nhãn sai; target không scrape; series bị mất; interval cấu hình sai; không đủ mẫu | Xem `up`, cấu hình target, raw counter và inspector |
| Lưu lượng đột nhiên mượt khi xem 7 ngày | Cửa sổ rate tăng theo độ phân giải | Ghi rõ cửa sổ, drill-down vào incident hoặc dùng `[5m]` khi mục tiêu là rate 5 phút |
| Đồ thị có spikes hoặc răng cưa mạnh | Cửa sổ quá ngắn, scrape jitter, counter resets, workload burst thật | So sánh `rate` và `irate`, kiểm tra raw series, scrape health |
| Hai panel cùng metric nhưng khác kết quả | Khác time range, `$__interval`, Min step, Max data points hoặc labels | So sánh query đã nội suy và query options |
| Histogram p95 gần 0 hay vô lý | Trộn đơn vị, thiếu bucket, sai aggregation `le`, cửa sổ quá ngắn | Kiểm tra metric `_bucket`, query histogram và unit |
| Kết quả cực lớn khi dùng `increase` | Cửa sổ `$__rate_interval` kéo dài khi zoom xa | Dùng range selector cố định khi muốn tổng tăng trong kỳ cố định |
| Không thấy lỗi HTTP 5xx | Chưa có series 5xx, bộ lọc status sai hoặc dữ liệu thực sự thiếu | Kiểm tra nhãn và tính đầy đủ dữ liệu, không mặc định 0 |
| `$__rate_interval` không chạy trên Prometheus UI | Đây là biến Grafana, chưa được nội suy | Dùng query đã nội suy hoặc khoảng thời gian cụ thể trong Prometheus UI |
| Dashboard query quá nặng | Quá nhiều series, time range dài, step quá nhỏ, nhiều panel trùng query | Tối ưu selectors/aggregation/step, kiểm tra inspector và backend |

### `No data` khác `0`

Nếu Prometheus không trả một series vì không có đủ mẫu cho `rate()`, Grafana có thể hiện **No data**. Điều đó khác với trả một series có điểm `0` requests/second. Đừng thêm `or vector(0)` chỉ để che lỗi cấu hình mà không xem ngữ nghĩa các series và labels: fallback đơn giản có thể tạo một series không có labels hoặc che lấp khoảng mất telemetry.

### Cửa sổ dài không sửa được pipeline bị lỗi

`$__rate_interval` là kỹ thuật chọn cửa sổ truy vấn, **không hồi phục** mẫu metric đã mất. Nếu exporter chết, scrape gián đoạn kéo dài, labels đổi thường xuyên hoặc counter không được instrumentation đúng, cần sửa ingestion/instrumentation. Truy vấn dài hơn có thể tạm chứa đủ mẫu để hiện đường nhưng đồng thời che dấu khoảng trống.

## 10. Thực hành: dùng đúng scrape interval và quan sát hiệu ứng zoom

**Bối cảnh:** dashboard Grafana theo dõi dịch vụ `checkout` qua Prometheus. Một phần target scrape mỗi 15 giây; một job khác có thể scrape mỗi 30 giây. Người học cần tạo biểu đồ request rate có thể sử dụng khi zoom từ 15 phút đến 24 giờ và giải thích được từng thay đổi.

### Chuẩn bị

- Có Grafana với **Prometheus data source** truy cập được và quyền tạo/sửa panel trong thư mục lab.
- Có một counter đang tăng thực sự; nếu `http_requests_total` không tồn tại, thay bằng counter hợp lệ và ghi rõ nhãn/dữ liệu thực.
- Biết scrape interval của job tương ứng, được xác minh từ cấu hình hoặc công cụ quản trị Prometheus. Không đoán từ số đường trên panel.
- Biết cách mở **Explore**, **Query inspector** và điều chỉnh **time range**, **Max data points**/**Min step** nếu giao diện cho phép.

### Quy trình

1. **Xem dữ liệu gốc:** chạy `http_requests_total{service="checkout"}` trong Explore. Quan sát counter và timestamp trước khi tính tốc độ.
2. **Xác định scrape interval:** ghi chu kỳ scrape của job và giá trị đang đặt trong Grafana data source/query Min step; giải thích có trùng nhau không.
3. **Tạo query A:** `sum(rate(http_requests_total{service="checkout"}[$__rate_interval]))`; lưu thành Time series, unit requests/second, mô tả “Cửa sổ rate theo Grafana”.
4. **Tạo query B/C để đối chiếu:** `[$__interval]` và `[5m]` với cùng bộ lọc; không cộng lẫn các query khi so sánh kết quả.
5. **Xem ở 15 phút, 1 giờ, 24 giờ:** ghi giá trị `$__interval`, range selector thực tế và cảm nhận mức mượt của biểu đồ từ Query inspector.
6. **Đổi Min step ở môi trường thử nghiệm:** nếu job scrape 30 giây nhưng cấu hình mặc định là 15 giây, đặt Min step phù hợp và đối chiếu cửa sổ của A. Không thay đổi thông số tùy tiện trên dashboard production.
7. **Kiểm tra tình huống dữ liệu thiếu:** chọn khoảng có target bị down/missed scrape nếu có. Nêu vì sao `$__rate_interval` không tự tạo dữ liệu hoặc chứng minh hệ khỏe.
8. **Kiểm tra tải query:** xem số series, query latency hoặc response size trong inspector. Nếu time range dài, tránh ép step cực nhỏ chỉ để có đường dày hơn.
9. **Bổ sung error rate/p95:** dùng `$__rate_interval` nhất quán cho các phép `rate()` trên cùng loại series, kiểm tra đúng labels, đơn vị và aggregation.
10. **Mô tả kết quả:** viết đoạn nhận định giải thích cách bạn chọn interval, những gì thay đổi khi zoom và trường hợp giữ `[5m]` là lựa chọn đúng hơn.

### Bằng chứng cần nộp

| Bằng chứng | Tiêu chí đạt |
|---|---|
| Query PromQL A/B/C | Phân biệt được `$__rate_interval`, `$__interval` và `[5m]` |
| Scrape interval được kiểm chứng | Nêu rõ job/series và nguồn xác minh |
| Query inspector tại ít nhất hai time range | Thấy range selector được nội suy, không ghi đoán |
| Bảng tính tay | Tính `max($__interval + scrape, 4 × scrape)` đúng cho ít nhất hai tình huống |
| Biểu đồ zoom gần/xa | Giải thích No data hoặc làm mượt theo cấu trúc mẫu |
| Thiết lập unit/aggregation | Requests/s, error ratio và p95 có đơn vị đúng |
| Nhận định về Min step | Biết vì sao phải phù hợp scrape interval |
| Ghi chú giới hạn | Không xem interval tự động là cách sửa thiếu telemetry |

### Câu hỏi tự đánh giá

1. Prometheus scrape 15 giây, Grafana tính `$__interval=10s`. `$__rate_interval` là bao nhiêu? Vì sao?
2. Prometheus scrape 30 giây, Grafana tính `$__interval=2m`. Biến nội suy thành khoảng nào?
3. Vì sao `rate(counter[$__interval])` có thể trống khi zoom gần mặc dù `up=1`?
4. Sự khác biệt giữa **scrape interval**, **query step** và **cửa sổ range vector** là gì?
5. Vì sao công thức có cả nhánh `4 × scrape_interval` lẫn `$__interval + scrape_interval`?
6. Thay `[5m]` bằng `[$__rate_interval]` trong `increase()` có giữ nguyên ý nghĩa “tăng trong 5 phút” không?
7. Grafana đang biết scrape là 15 giây nhưng job thực scrape 60 giây. Lỗi nào có thể xảy ra và chỉnh ở đâu?
8. Khi xem 7 ngày, một đợt lỗi 20 giây không còn nổi bật. Có thể kết luận sự cố không xảy ra không?
9. Dùng `$__rate_interval` trực tiếp trong giao diện Prometheus mà không qua Grafana có chạy được không?
10. Vì sao việc giảm Max data points có thể làm thay đổi mức mượt của một query dùng `$__rate_interval`?

## 11. Quy tắc áp dụng trong dashboard vận hành

1. **Bắt đầu từ dữ liệu thật:** xác minh tên counter, labels, chu kỳ scrape và tình trạng thu thập.
2. **Dùng `$__rate_interval` cho các phép rate của counter trên Prometheus** khi cần biểu đồ thích nghi với zoom, đặc biệt để tránh cửa sổ quá ngắn.
3. **Đảm bảo Grafana biết đúng scrape interval:** kiểm tra cấu hình data source và Min step của query, nhất là khi các job có cadence khác nhau.
4. **Không đồng nhất rate window với query step:** một điểm trên biểu đồ có thể là tốc độ trung bình của nhiều phút dù hai điểm cách nhau vài giây.
5. **Giữ cửa sổ cố định khi chỉ số được định nghĩa cố định:** nếu SLO, phân tích incident hoặc báo cáo yêu cầu tốc độ 5 phút, sử dụng khoảng cụ thể và ghi rõ ngữ nghĩa.
6. **Kiểm chứng trước khi tối ưu:** dùng Query inspector và số liệu thực từ Prometheus để đánh giá range, step, số series, độ trễ và lỗi No data.
7. **Không để điều chỉnh độ phân giải che mất bằng chứng:** khi metrics bất thường, đi sâu cùng time range sang logs trong Loki và traces trong Tempo nếu đã có liên kết tín hiệu thích hợp.

**Ghi nhớ:** `$__rate_interval` giúp Grafana chọn **một cửa sổ tính tốc độ hợp lý theo chu kỳ scrape và độ phân giải**, chứ không tạo thêm dữ liệu hoặc thay định nghĩa của metric. Nắm rõ công thức, nguồn cấu hình scrape và điều kiện mất mẫu sẽ giúp dashboard Prometheus vừa dễ đọc ở nhiều mức zoom vừa giữ được ý nghĩa khi phân tích sự cố.

### Tham khảo chính thức

- [Grafana — Prometheus template variables, `$__rate_interval`](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/).
- [Grafana blog — Rate interval for Prometheus rate queries](https://grafana.com/blog/2020/09/28/new-in-grafana-7.2-rate-interval-for-prometheus-rate-queries-that-just-work/).
- [Prometheus — Query functions: `rate()`, `irate()`, `increase()`](https://prometheus.io/docs/prometheus/latest/querying/functions/).
- [Prometheus — Querying basics: range vectors and time](https://prometheus.io/docs/prometheus/latest/querying/basics/).
