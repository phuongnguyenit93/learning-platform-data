# Đọc đúng tốc độ, tổng tích lũy và số đo tức thời trên biểu đồ

Trên cùng một dashboard Grafana, ba đường biểu diễn có thể đều mang tên “requests” nhưng thể hiện ba đại lượng khác nhau: **số request tích lũy từ lúc tiến trình bắt đầu**, **số request mỗi giây** và **số request đang được xử lý tại thời điểm quan sát**. Một đường tăng liên tục không nhất thiết báo hệ thống bận hơn; một đường về 0 không nhất thiết có nghĩa hệ thống đã khỏe; và tổng cộng các điểm trên biểu đồ tốc độ không tự động bằng tổng số request.

Bài học thuộc chương **Biểu đồ thời gian** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Người học thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; dùng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Trước khi tạo biểu đồ hoặc kết luận từ một biến động, cần hiểu **kiểu phép đo, đơn vị và cửa sổ thời gian** của chính series.

Sau bài này, bạn có thể:

- Phân biệt **counter tích lũy**, **tốc độ thay đổi của counter**, **tổng tăng trong một cửa sổ** và **gauge đo tức thời**.
- Dùng PromQL `rate()`, `increase()` và các phép tổng hợp gauge đúng ngữ nghĩa.
- Thiết kế Time series và Stat có tên, đơn vị, cửa sổ tính và cách diễn giải nhất quán.
- Đọc trường hợp counter reset, mất mẫu, không có traffic và thay đổi độ phân giải khi zoom.
- Hiểu khi nào dữ liệu logs và traces bổ sung bằng chứng cho một biểu đồ metrics.
- Giải thích vì sao **Reduce → Total** của một time series tốc độ thường không phải tổng sự kiện thực.

## 1. Bốn câu hỏi khác nhau về cùng dịch vụ

Giả sử `checkout` nhận các HTTP requests. Người trực có thể đặt bốn câu hỏi:

1. **Tích lũy đến nay:** tiến trình này đã đếm được bao nhiêu request kể từ khi bộ đếm bắt đầu?
2. **Tốc độ hiện tại:** trong vài phút gần đây, trung bình mỗi giây có bao nhiêu request?
3. **Tổng trong kỳ:** từ 10:00 đến 11:00 đã có thêm bao nhiêu request được ghi nhận?
4. **Số lượng tại một thời điểm:** ngay lúc này có bao nhiêu request đang xử lý song song?

Chúng đòi hỏi loại metric hoặc phép tính khác nhau:

| Câu hỏi | Dữ liệu gốc thích hợp | Phép tính/biểu đồ thường dùng | Đơn vị |
| --- | --- | --- | --- |
| Tổng tích lũy từ lúc bắt đầu | Counter `http_requests_total` | Giá trị counter thô theo thời gian, có thể reset | requests từ lúc counter bắt đầu |
| Tốc độ xử lý | Cùng counter | `rate(counter[window])` | requests/giây |
| Tổng request phát sinh trong kỳ | Cùng counter | `increase(counter[window])` | requests trong cửa sổ |
| Request đang xử lý | Gauge `http_inflight_requests` | Giá trị gauge ở thời điểm đánh giá | requests đang diễn ra |

Đây là các **tên metric minh họa**. Phải tra cứu instrumentation thực tế trước khi dùng. Quy ước đặt tên `_total` thường gợi ý counter nhưng không thay thế tài liệu loại metric; gauge cũng có thể tăng trong thời gian dài mà không trở thành counter.

Sự khác biệt nằm ở **ngữ nghĩa phép đo**, không nằm ở việc panel dùng đường, cột hay bảng.

## 2. Counter: giá trị tích lũy, không phải lưu lượng hiện tại

**Counter** là metric tích lũy theo số lần xảy ra sự kiện hoặc lượng công việc đã hoàn thành. Trong điều kiện bình thường, một counter chỉ tăng hoặc giữ nguyên; nó có thể giảm về giá trị khởi đầu khi tiến trình hoặc bộ đếm được khởi tạo lại.

Ví dụ một tiến trình checkout được Prometheus scrape mỗi phút:

| Thời điểm | `http_requests_total` | `http_inflight_requests` | Nhận xét |
| --- | ---: | ---: | --- |
| 10:00 | 1.000 | 6 | Bộ đếm đã có lịch sử trước 10:00 |
| 10:01 | 1.120 | 9 | Tăng 120 request trong 1 phút |
| 10:02 | 1.240 | 4 | Tăng thêm 120 request trong 1 phút |
| 10:03 | 35 | 7 | Bộ đếm có thể vừa reset do restart |
| 10:04 | 150 | 10 | Counter mới tăng 115 từ mẫu trước |

Ở đoạn **10:00–10:01**, nếu không có reset và dữ liệu đầy đủ, tốc độ trung bình ước tính:

\[
\frac{1120-1000}{60\ \mathrm{s}}=2\ \mathrm{requests/s}.
\]

Đường counter tăng đều có thể chỉ cho thấy hệ thống vẫn phục vụ một lưu lượng **ổn định**. Độ dốc, thay vì độ cao tuyệt đối, mới liên quan đến tốc độ tăng sự kiện.

### Counter reset: vì sao không lấy mẫu cuối trừ mẫu đầu?

Nếu lấy `150 - 1000` từ bảng trên, kết quả âm, nhưng không có nghĩa hệ thống xử lý **âm 850 request**. Counter đã giảm giữa 10:02 và 10:03; với counter, phải dùng hàm hiểu quy tắc reset như `rate` hoặc `increase` trong Prometheus.

Việc Prometheus nhận diện reset qua các mẫu thu thập vẫn có giới hạn: nếu tiến trình restart và xử lý thêm request trong khoảng giữa hai lần scrape, số đếm có thể được ước lượng chứ không bảo đảm khôi phục chính xác từng sự kiện. Nếu nhiều lần reset xảy ra giữa hai mẫu, không có phép toán nào tái tạo hoàn hảo phần không được đo.

Đặc biệt với Kubernetes, pod có thể bị thay thế. Đừng lấy **giá trị counter thô lớn nhất** để kết luận pod có traffic cao nhất: pod chạy lâu thường tích lũy lớn hơn pod vừa được tạo. Cũng đừng cộng giá trị counter thô giữa nhiều pod và gọi đó là “tổng request trong một giờ”.

### Counter có thể biểu diễn những gì?

| Metric ví dụ | Loại | Khi muốn phân tích |
| --- | --- | --- |
| `http_requests_total` | Counter | `rate` cho RPS; `increase` cho số request trong khoảng |
| `http_request_errors_total` | Counter | Tốc độ/số lượng lỗi theo thời gian |
| `process_cpu_seconds_total` | Counter | `rate` ra CPU-seconds/second, xấp xỉ số CPU cores sử dụng |
| `network_receive_bytes_total` | Counter | `rate` ra bytes/s; `increase` ra bytes trong kỳ |
| `http_request_duration_seconds_bucket` | Các counter theo bucket của classic histogram | `rate` theo bucket, sau đó dùng histogram_quantile phù hợp |

Counter từ các pod khác nhau có thể reset độc lập, vì vậy **tính `rate` hoặc `increase` trên từng series trước rồi mới cộng/gom nhóm** là mô hình thường đúng. Cộng counter thô trước khi `rate` có thể che reset của từng instance và làm sai kết quả.

## 3. Tốc độ: lấy rate của counter trong một cửa sổ

**Tốc độ** là lượng sự kiện tăng lên trên một đơn vị thời gian. Với request counter, đơn vị thông dụng là **requests/giây**, đôi khi viết tắt RPS. Trong Prometheus, hàm `rate()` ước lượng tốc độ tăng trung bình của counter theo giây trên một cửa sổ nhìn lùi.

### 3.1. Query PromQL cho request/s

Giả sử dữ liệu có metric `http_requests_total` và các labels `service`, `environment`, `instance`, `status`. Trong panel Grafana dùng Prometheus data source:

```promql
sum by (service) (
  rate(
    http_requests_total{
      service="checkout",
      environment="lab"
    }[$__rate_interval]
  )
)
```

Truy vấn này thực hiện theo thứ tự:

1. Chọn các counter của dịch vụ checkout trong môi trường lab.
2. Ước tính `rate` riêng cho từng chuỗi đầu vào, có xét các lần reset đã quan sát.
3. Cộng các tốc độ theo `service` để được request/s của dịch vụ trên các instance đã được đo.

Nếu các instance được instrument đúng và không đếm trùng, kết quả có thể dùng để xem tổng lưu lượng checkout. Đặt panel tên **HTTP request rate**, đơn vị **req/s** hoặc `requests/s` theo khả năng unit formatter của phiên bản Grafana.

**`$__rate_interval`** là biến Grafana dành cho các truy vấn Prometheus sử dụng `rate`/`increase`. Nó giúp chọn cửa sổ đủ dài dựa trên độ phân giải và scrape interval đã cấu hình. Giá trị không đồng nhất với `$__interval` hoặc `$__range`; cần kiểm tra query sau nội suy khi phân tích một điểm cụ thể.

### 3.2. Vì sao rate thay đổi khi zoom?

Trong một dashboard 15 phút, Grafana thường yêu cầu nhiều điểm ở độ phân giải tương đối mịn. Khi kéo ra 7 ngày, step và cửa sổ `rate` có thể tăng để hạn chế số điểm và đủ mẫu; đỉnh traffic chỉ kéo dài một phút có thể bị làm mượt.

| Cấu hình | Điều người xem đọc | Cần lưu ý |
| --- | --- | --- |
| `rate(counter[1m])` | Tốc độ trung bình dựa trên cửa sổ 1 phút | Nhạy hơn với biến động ngắn, cần scrape đủ dày |
| `rate(counter[5m])` | Tốc độ trung bình dựa trên cửa sổ 5 phút | Mượt hơn, có thể che đỉnh ngắn |
| `rate(counter[$__rate_interval])` | Cửa sổ động phù hợp với nhịp lấy mẫu đã cấu hình | Có thể đổi khi zoom và đổi độ phân giải |
| `irate(counter[5m])` | Tốc độ dựa vào hai mẫu cuối trong cửa sổ | Nhạy với spike, thích hợp quan sát counter biến động mạnh; thường không ưu tiên cho alerting |

`irate` vẫn sử dụng một cửa sổ để tìm mẫu nhưng lấy hai mẫu cuối phù hợp, nên **không phải** trung bình cả cửa sổ như `rate`. Khi muốn định nghĩa ổn định cho SLI và alerts, thường ưu tiên `rate` với cửa sổ đủ dữ liệu.

Nếu biểu đồ đột ngột mất khi zoom, kiểm tra scrape interval, số mẫu trong window, Query Inspector và biểu thức cuối sau khi nội suy. **Không đồng nhất No data với 0 req/s**.

### 3.3. Tốc độ có thể tính bằng cách đếm theo logs không?

Với Loki, nếu mỗi dòng log là một sự kiện theo quy ước đã xác minh:

```logql
sum(
  rate(
    {service_name="checkout", environment="lab"} |= "request_completed" [5m]
  )
)
```

LogQL `rate` trên log range trả số **dòng log khớp/giây**. Đây là tốc độ của **log events**, không mặc định bằng tốc độ HTTP request: ứng dụng có thể ghi nhiều dòng cho một request, bỏ log hoặc có sampling.

Prometheus request counter thường phù hợp hơn để định nghĩa traffic của dịch vụ. Loki bổ sung bằng chứng khi cần xem mẫu lỗi/timeout cùng khoảng thời gian.

## 4. Tổng phát sinh trong cửa sổ: dùng increase thay vì cộng các điểm biểu đồ

**Tổng tích lũy trong một khoảng được chọn** là số đơn vị được ghi nhận **tăng thêm trong khoảng đó**, không phải giá trị counter hiện tại và cũng không phải tổng số điểm được vẽ.

Với counter từ Prometheus, dùng `increase()` để ước lượng phần tăng của counter trong cửa sổ, có xét reset:

```promql
sum(
  increase(
    http_requests_total{
      service="checkout",
      environment="lab"
    }[$__range]
  )
)
```

Trong Grafana, nên dùng **Instant query** (đánh giá tại thời điểm cuối khoảng đã chọn) và **Stat panel** nếu mục tiêu là “số request trong toàn cửa sổ dashboard”. Khi time picker chuyển từ 15 phút sang 1 giờ, `$__range` đổi theo và kết quả trả lời một câu hỏi mới: **đã phát sinh bao nhiêu request trong khoảng mới?**

`increase` có cơ chế ngoại suy để xử lý ranh giới cửa sổ dựa trên các mẫu đã thu thập. Vì vậy số request ước lượng có thể có phần thập phân dù sự kiện thực tế là số nguyên. Giá trị cần được hiểu là **ước lượng dựa trên counter và phép lấy mẫu**, không phải bản ghi từng request.

### Một phép tính giản lược giúp thấy sự khác nhau

Giả sử traffic được đo liên tục ở mức 2 req/s trong đúng 5 phút, không có reset hay mất mẫu:

\[
\text{Requests trong 5 phút} \approx 2\ \frac{\text{requests}}{\text{s}}\times 300\ \text{s}=600\ \text{requests}.
\]

Nếu một Time series hiển thị 2 req/s ở 60 điểm cách nhau 5 giây, **cộng 60 giá trị `2` chỉ được 120**, không phải 600 request. Muốn tích phân một tốc độ theo thời gian cần nhân với thời lượng tương ứng; còn với counter, `increase` đã xử lý phép ước lượng tăng theo cửa sổ và reset, nên thường là lựa chọn phù hợp hơn.

### Tổng toàn kỳ khác “tổng trượt”

| Query | Chế độ | Ý nghĩa |
| --- | --- | --- |
| `increase(counter[5m])` | Range | Tại **mỗi điểm**, số tăng trong 5 phút ngay trước điểm đó |
| `increase(counter[$__range])` | Instant | Một ước lượng số tăng trong toàn khoảng đang chọn, tại thời điểm đánh giá |
| `increase(counter[$__range])` | Range | Tại **mỗi điểm**, một tổng trượt nhìn lùi với window dài bằng toàn dashboard range |
| Giá trị counter thô tại cuối kỳ | Instant | Tổng tích lũy của vòng đời counter, có thể vừa reset |

Nếu lấy các điểm của `increase(counter[5m])` ở step 1 phút rồi cộng lại, các cửa sổ 5 phút **chồng lấn** và request có thể bị tính nhiều lần. Đừng gọi đó là tổng request của dashboard.

Trong Loki, muốn **đếm log phù hợp của cả một khoảng** (nếu nguồn và query hỗ trợ):

```logql
sum(
  count_over_time(
    {service_name="checkout", environment="lab"} |= "timeout" [$__range]
  )
)
```

Tương tự, chọn **Instant** để có số log khớp trong cửa sổ tính. Số log không tự bằng số request lỗi; cần quy ước instrumentation trước khi dùng làm chỉ số nghiệp vụ.

## 5. Gauge: số đo tại thời điểm quan sát

**Gauge** là phép đo có thể **tăng hoặc giảm** tùy tình trạng thực tế. Ví dụ số request đang chạy, độ dài hàng đợi, dung lượng bộ nhớ đang dùng, nhiệt độ, số kết nối mở hoặc dung lượng đĩa còn trống.

Trong bảng ở mục 2, `http_inflight_requests` thay đổi **6 → 9 → 4 → 7 → 10**. Những số này không phải request đã hoàn tất trong từng phút; chúng cho biết **đang có bao nhiêu request được xử lý song song tại những thời điểm lấy mẫu**.

### 5.1. Query gauge hiện tại

Giả sử mỗi pod xuất `http_inflight_requests` là số request đang xử lý trên **chính pod đó**, không bị các pod khác đếm trùng:

```promql
sum by (service) (
  http_inflight_requests{
    service="checkout",
    environment="lab"
  }
)
```

Kết quả là số request đang xử lý trong các pod đã được quan sát tại mỗi thời điểm query. Cộng chỉ hợp lý nếu mỗi pod đếm một tập request riêng; nếu metric là **cùng một queue toàn cục được xuất ở mọi instance**, phép cộng sẽ nhân đôi hoặc nhân nhiều lần giá trị. Phải hiểu phạm vi đo trước khi chọn `sum`, `max` hoặc một aggregate khác.

Với Stat hiển thị “**In-flight requests now**”, dùng **Instant** khi muốn giá trị tại thời điểm đánh giá hoặc phép reduce phù hợp trên series, kèm kiểm tra độ mới của sample.

### 5.2. Gauge trung bình và cực đại trong khoảng

Muốn biết **mức in-flight trung bình theo các mẫu** trong 15 phút gần nhất:

```promql
avg_over_time(
  http_inflight_requests{
    service="checkout",
    environment="lab"
  }[15m]
)
```

Query này trả kết quả **cho từng series đầu vào**. Nếu có nhiều pod, việc trung bình các giá trị pod và cộng các kết quả cần được quyết định theo câu hỏi. `avg_over_time` tính trung bình các mẫu trong range, **không mặc định là trung bình có trọng số chính xác theo thời gian** khi khoảng lấy mẫu bất thường.

Muốn biết giá trị cao nhất **được quan sát** trên từng series trong 15 phút:

```promql
max_over_time(
  http_inflight_requests{
    service="checkout",
    environment="lab"
  }[15m]
)
```

Đây không tự là **đỉnh tổng số request toàn dịch vụ** nếu mỗi pod đạt đỉnh ở các thời điểm khác nhau. Cộng `max_over_time` của từng pod có thể tạo một “đỉnh tổng” chưa từng xảy ra đồng thời.

Nếu cần xem đỉnh của **tổng số in-flight trong dịch vụ**, có thể tạo chuỗi tổng cùng thời điểm tại nguồn bằng query `sum by (service) (http_inflight_requests{...})` rồi xem đỉnh của chuỗi tổng trên đúng range bằng một phép xử lý có ý nghĩa và đủ độ phân giải. Nếu dữ liệu được tổng hợp nhiều tầng, xác minh nhịp lấy mẫu và cửa sổ của từng tầng.

### 5.3. Không dùng rate một cách máy móc cho gauge

`rate()` trong PromQL được thiết kế cho **counter**, có xử lý reset. Áp dụng cho gauge có thể tạo kết quả sai ý nghĩa. Với gauge, nếu thực sự muốn **mức thay đổi hoặc xu thế**, có thể xem `delta()` hoặc `deriv()` trong ngữ cảnh phù hợp, sau khi xác định rõ đơn vị.

Ví dụ mức bộ nhớ dùng thay đổi từ 500 MiB lên 700 MiB là **tăng 200 MiB**, không phải “700 MiB request đã phát sinh”. `process_resident_memory_bytes` là gauge; `process_cpu_seconds_total` lại là counter và `rate` của nó biểu diễn CPU-seconds/second. Chọn phép toán theo kiểu metric, không chỉ theo tên panel.

## 6. Tại sao cùng một số có thể có những đơn vị khác nhau?

Đơn vị gắn trực tiếp với ý nghĩa phép toán:

| Giá trị hiển thị | Diễn giải đúng | Sai lầm thường gặp |
| --- | --- | --- |
| `1200` | Giá trị counter tích lũy, nếu query là counter thô | Gọi là “1200 request trong phút vừa qua” |
| `20` với đơn vị req/s | Tốc độ 20 request/giây theo cửa sổ `rate` | Gọi là 20 request tổng cộng |
| `6000` với đơn vị requests | Ước lượng số request mới trong khoảng tính `increase` | Gọi là tốc độ 6000 req/s |
| `12` với đơn vị concurrent requests | 12 request đang xử lý tại thời điểm mẫu | Gọi là 12 request đã hoàn thành |
| `0.05` với unit Percent (0.0–1.0) | Tỷ lệ 5% | Hiển thị nhầm thành 0,05% hoặc 500% |
| `800000000` với đơn vị bytes | 800 triệu bytes tại thời điểm đo | Gọi là bytes/s khi chưa dùng `rate` |

**Field options** như Unit, Decimals, Display name, Axis và Threshold chỉ thay cách Grafana trình bày số. Một panel tên “HTTP requests in last hour” nhưng query trả `rate(...[5m])` vẫn là **req/s**, kể cả khi đổi unit thành requests.

### Đọc ba panel cạnh nhau

Một dashboard checkout có thể đặt:

1. **Request rate (req/s)** — Time series từ `sum(rate(http_requests_total[$__rate_interval]))`.
2. **Requests in selected range** — Stat từ `sum(increase(http_requests_total[$__range]))` ở chế độ Instant.
3. **In-flight requests (count)** — Time series hoặc Stat từ gauge `http_inflight_requests`.

Khi cả ba cùng tăng, đó là ba quan sát khác nhau: *traffic tăng*, *tổng sự kiện trong cửa sổ có thể tăng* và *mức đồng thời tăng*. Quan hệ nhân quả giữa chúng vẫn cần kiểm chứng qua thời gian, lỗi, queue, latency và tài nguyên liên quan.

## 7. Time series, Stat, Table: chọn cách vẽ phục vụ câu hỏi

Một truy vấn đúng vẫn có thể bị diễn giải sai nếu cách hiển thị thiếu ngữ cảnh.

| Câu hỏi | Visualization | Cách đặt tên và đọc |
| --- | --- | --- |
| Traffic tăng từ lúc nào? | **Time series** | “Request rate (req/s, 5m window)” |
| Trong 1 giờ được chọn có bao nhiêu request? | **Stat** + Instant `increase` | “Requests in selected time range” |
| Có bao nhiêu request đang xử lý? | **Stat/Time series** của gauge | “In-flight requests” |
| Pod nào đang tải cao? | **Table** theo instance + gauge/rate | Ghi rõ đơn vị và thời điểm |
| Lỗi xuất hiện theo route nào? | **Time series** theo route hoặc Table | Lỗi/s, traffic/s và error rate theo cùng phạm vi |
| Hệ thống có còn được đo không? | **Stat/Time series** của tình trạng scrape và freshness | Tách “No data” khỏi 0 |

### 7.1. Không dùng Reduce → Total để “đếm” từ biểu đồ rate

Trong Grafana, phép **Reduce → Total** trên một time series thường cộng các giá trị điểm dữ liệu đã có. Nếu dữ liệu đầu vào có đơn vị req/s, kết quả cộng các điểm vẫn phụ thuộc vào **số điểm và step**, chưa tính đúng diện tích dưới đường tốc độ. Ví dụ 2 req/s tại 60 điểm cho giá trị Total = 120, dù 5 phút thực tế tương ứng khoảng 600 request.

Do đó:

- **Tổng request trong kỳ:** tính bằng `increase(counter[$__range])` hoặc một truy vấn tổng sự kiện tương đương, sau đó dùng Stat.
- **Tổng các sample gauge:** thường không có ý nghĩa như “tổng công việc”; phải định nghĩa mục đích mới dùng.
- **Tốc độ trung bình:** có thể dùng Reduce Mean trên chuỗi tốc độ khi chấp nhận đó là trung bình các điểm đã trả về, nhưng không tự đồng nghĩa tốc độ trung bình có trọng số theo traffic hoặc thời gian thật.
- **Đỉnh được quan sát:** Reduce Max phản ánh đỉnh trong **những điểm mà query trả về**, có thể bỏ sót spike bị downsample hoặc làm mượt.

Với KPI quan trọng, hãy kiểm tra chỉ số tại nguồn hoặc dùng một công thức rõ ràng, thay vì dựa vào tên phép Reduce của giao diện.

### 7.2. Trục Y, stacking và nhiều đơn vị

Không nên đặt **counter tích lũy (requests)** và **rate (req/s)** trên cùng một trục Y rồi kết luận đường nào “lớn hơn”: hai đại lượng khác đơn vị. Với các số đo khác nhau nhiều, ưu tiên tách panel hoặc dùng trục có ghi đơn vị rõ ràng khi phiên bản hỗ trợ.

Stacking **request rate theo route** có thể hữu ích nếu các route tạo tập request không chồng lấn và series thực sự cùng đơn vị/cửa sổ. Stacking error rate (%) theo route thường vô nghĩa nếu mỗi route có denominator khác nhau; cộng các phần trăm đó không bằng error rate toàn dịch vụ.

Giữ thang Y và legend phù hợp với câu hỏi. Với latency hoặc error rate, trục bắt đầu từ 0 có thể hữu ích để tránh phóng đại thay đổi, nhưng với một số chỉ số yêu cầu xem dao động nhỏ, ghi rõ scale và bối cảnh thay vì áp quy tắc một chiều.

### 7.3. Line, bar, point và dữ liệu rời rạc

- **Line:** hợp với tốc độ hoặc gauge được lấy mẫu đều và mong muốn quan sát xu hướng.
- **Bar:** có thể phù hợp với số sự kiện theo bucket thời gian rời rạc, khi rõ độ rộng bucket và cách đếm.
- **Points:** hữu ích để làm rõ các phép đo thưa hoặc thời điểm mẫu, tránh tạo ấn tượng hệ thống đo liên tục.
- **Table:** phù hợp khi cần so sánh các nhóm route/region và hiển thị rõ numerator/denominator cùng một cửa sổ.

Không nối đường qua khoảng mất dữ liệu chỉ để tạo một đường nhìn liền mạch. Một đường liên tục do `Connect null values` không chứng minh exporter đã có sample trong toàn bộ khoảng đó.

## 8. Bẫy thời gian và dữ liệu thiếu

### 8.1. Bốn “đồng hồ” cần phân biệt

| Yếu tố | Mô tả | Tác động đến biểu đồ |
| --- | --- | --- |
| **Scrape interval** | Nhịp Prometheus thu thập các mẫu gốc | Cửa sổ quá ngắn có thể không đủ mẫu để `rate` |
| **Query step** | Khoảng cách giữa các điểm đánh giá range query | Ít điểm hơn có thể làm khó nhận ra đỉnh ngắn |
| **Calculation window** | Cửa sổ của `rate`, `increase`, `avg_over_time` | Quyết định mức làm mượt và phạm vi phép tính |
| **Time picker** | Toàn khoảng người dùng đang xem | Xác định From/To và `$__range` |

Chẳng hạn scrape mỗi 15 giây không có nghĩa `rate(metric[15s])` có đủ hai mẫu cho mọi thời điểm. Với Grafana + Prometheus, `$__rate_interval` thường giúp chọn cửa sổ thích hợp khi cấu hình scrape/min step chính xác.

Khi mở từ dashboard sang Explore, cần giữ cùng service/environment/time range; đồng thời kiểm tra step và cửa sổ nếu đang so sánh **độ cao chính xác của đỉnh rate**. Các biến `$__interval` và `$__rate_interval` có thể được nội suy khác khi thay kích thước panel hoặc query options.

### 8.2. 0, null và No data là ba nhận định khác

Trong một phút:

- Nếu request counter được đo đầy đủ và **không tăng**, tốc độ ước lượng có thể là **0 req/s**.
- Nếu metric không còn sample mới do scrape lỗi, `rate` có thể **không trả series**.
- Nếu query có frame chứa trường `null`, đó là **không có giá trị tại trường/thời điểm đó**, không phải 0.
- Nếu tổng request bằng 0 thì tỷ lệ lỗi `0/0` **không xác định**; không tự hiển thị thành 0% lỗi.

Với Prometheus, query `up{job="checkout"}` giúp kiểm tra lần scrape của các target còn tồn tại: giá trị **1** nghĩa scrape thành công, **0** nghĩa scrape thất bại. Khi **không có series `up`**, target có thể chưa được cấu hình, bị loại hoặc bộ lọc không khớp; không được đồng nhất với `up=0`. `up=1` cũng không bảo đảm tất cả metrics ứng dụng đều được instrument đúng.

Với Stat, lựa chọn `Last not null` có thể giữ một số đo cũ dù nguồn đã ngừng cập nhật. Nếu dùng giá trị đó để hiển thị “hiện tại”, cần thêm dấu hiệu **độ mới** hoặc trạng thái thu thập.

### 8.3. Rate và traffic thấp

Với lưu lượng cực thấp, `rate` có thể dao động hoặc khó đọc vì các sự kiện xảy ra thưa. Một error rate 100% xuất hiện từ 1 request lỗi trên tổng 1 request không mang cùng mức tác động với 10.000 request lỗi trên tổng 10.000 request. Hãy đặt **traffic count** và **error count** cạnh **error rate**, chọn window đủ số mẫu và giải thích độ tin cậy thống kê.

Một tỷ lệ lỗi dùng `sum(rate(error_counter)) / sum(rate(total_counter))` phải có **tập request, cửa sổ và nhãn lọc giống nhau** ở cả tử và mẫu. Đừng lấy trung bình phần trăm lỗi của các route có traffic rất khác nhau để thay cho tỷ lệ lỗi toàn dịch vụ.

## 9. Kết hợp metrics với logs và traces đúng giới hạn

Grafana cho phép điều tra từ **tốc độ hoặc tỷ lệ lỗi** trên Prometheus sang logs ở Loki và traces ở Tempo. Điều đó giúp giải thích nguyên nhân khả dĩ nhưng cần giữ ngữ nghĩa từng tín hiệu:

| Tín hiệu | Thường cho biết | Không tự chứng minh |
| --- | --- | --- |
| **Counter + rate từ Prometheus** | Lượng request/s, lỗi/s hoặc bytes/s theo nhãn | Tại sao một request cụ thể thất bại |
| **Counter + increase** | Số đơn vị phát sinh trong một khoảng đã chọn, có sai số lấy mẫu | Danh tính hoặc nội dung từng request |
| **Gauge** | Giá trị đang có ở từng mốc, ví dụ queue depth hoặc in-flight | Bao nhiêu sự kiện đã hoàn tất trong kỳ |
| **Raw logs từ Loki** | Nội dung các sự kiện được ghi và ingest | Mọi request đều có log hoặc log đầy đủ |
| **LogQL rate/count_over_time** | Tần suất hoặc số lượng **log lines khớp** | HTTP RPS thực nếu logging không bảo đảm 1:1 |
| **Traces từ Tempo** | Hành trình/span duration của một request được thu thập | Traffic/error rate toàn hệ thống khi tracing có sampling |

Ví dụ: trên dashboard, request/s ổn định nhưng p95 latency tăng và `http_inflight_requests` (gauge) cũng tăng. Đây có thể là dấu hiệu thời gian xử lý kéo dài, khiến request tồn đọng nhiều hơn. Một trace chậm hoặc log timeout giúp xác định bước nào đáng kiểm tra tiếp, nhưng chưa đủ để khẳng định dependency là nguyên nhân gốc.

Một link drilldown tốt giữ **dịch vụ, môi trường, region, khoảng thời gian và Trace ID nếu có**. Không dùng timestamp hiện tại thay cho thời gian xảy ra sự cố khi chia sẻ cho người khác.

## 10. Kịch bản thực tế: counter giảm, traffic không giảm

Giả sử người trực nhìn thấy panel **Total requests** có đường giảm mạnh từ 1.240 xuống 35 lúc 10:03, trùng thời điểm deploy. Người này có thể vội kết luận traffic giảm 97%.

Thực ra query panel đang dùng counter thô `http_requests_total` theo một instance. Một replica đã restart và bộ đếm reset. Hãy kiểm tra theo trình tự:

1. **Đọc query** bằng Query Inspector/Explore: đây là giá trị counter thô hay `rate`/`increase`?
2. **Kiểm tra nhãn `instance`/`pod` và thời điểm deploy:** có restart hoặc series mới không?
3. **Chạy query request/s** với `rate(counter[$__rate_interval])` trên từng instance rồi `sum` theo service.
4. **So sánh traffic và error rate** trên cùng time range và cùng tập request.
5. **Kiểm tra gauge in-flight** để biết số request đang xử lý, không nhầm với tổng đã hoàn thành.
6. **Mở Loki/Tempo nếu cần:** các request có timeout/lỗi hay chỉ counter reset?
7. **Đổi tên panel và đơn vị:** counter thô nên được mô tả rõ là tích lũy từ khi khởi tạo, còn dashboard vận hành thường ưu tiên **Request rate (req/s)** và **Requests in selected range**.

Một tình huống khác: RPS giảm về 0 nhưng `up` cũng biến mất. Không thể kết luận không có request vì telemetry có thể đã mất. Cần xem trạng thái scrape, ứng dụng, gateway hoặc dấu vết khác trước khi đánh giá tác động.

### Dấu hiệu và giả thuyết

| Quan sát | Điều có thể khẳng định | Cần kiểm chứng thêm |
| --- | --- | --- |
| Counter thô giảm sau deploy | Giá trị counter thay đổi theo chiều giảm, có dấu hiệu reset | Replica đã restart hay metric bị thay nhãn? |
| `rate` từ nhiều instance giữ ổn định | Lưu lượng đo được chưa giảm tương ứng counter thô | Có mất một phần target hay không? |
| Gauge in-flight tăng | Số request đang xử lý tại các mẫu tăng | Do latency, concurrency, queue hay retry? |
| Log timeout cùng thời điểm | Có log được phát với mẫu timeout | Bao nhiêu request chịu ảnh hưởng, có sampling? |
| Một trace có span chậm | Request cụ thể có bước xử lý kéo dài | Có đại diện cho đa số request lỗi không? |

Sự cố không được kết luận chỉ từ hình dáng một đường Time series; phải hiểu **đại lượng được đo** và đối chiếu bằng chứng.

## 11. Bài thực hành: xây ba panels từ một counter và một gauge

### Chuẩn bị

Sử dụng Grafana và một Prometheus trong môi trường lab. Nếu có bộ dữ liệu minh họa từ người hướng dẫn, có thể sử dụng để phác thảo biểu đồ nhưng cần ghi rõ chưa kiểm chứng với backend. Không tạo tải thử hoặc làm gián đoạn production.

Giả sử có:

- Counter `http_requests_total{service="checkout",environment="lab"}`, có thể có thêm các nhãn `instance`, `status`, `route`.
- Gauge `http_inflight_requests{service="checkout",environment="lab"}`, với giá trị độc lập theo từng pod.

Nếu metric hoặc nhãn thực khác ví dụ, hãy thay đúng tên đã kiểm tra trong Explore.

### Phần A — Hiểu dữ liệu gốc

1. Mở Explore và chạy query counter thô cho một instance, dùng range 15 phút. Quan sát các đoạn tăng và reset nếu có.
2. Chạy gauge thô trên cùng khoảng; ghi ít nhất hai thời điểm gauge tăng và giảm.
3. Viết câu trả lời: counter biểu diễn gì, gauge biểu diễn gì, và tại sao cùng đơn vị “requests” vẫn không thể hoán đổi?

### Phần B — Panel tốc độ

4. Tạo **Time series** tên **Checkout request rate**, dùng `sum by(service)(rate(http_requests_total[$__rate_interval]))` với bộ lọc lab đúng.
5. Đặt đơn vị **req/s**, thêm mô tả cửa sổ tính và nguồn; kiểm tra việc gom các instance không trùng lặp.
6. Đổi time range từ 15 phút sang 6 giờ. Xem `$__rate_interval`/step trong Query Inspector và giải thích nếu độ cao một spike thay đổi.

### Phần C — Panel tổng trong kỳ

7. Tạo **Stat** tên **Checkout requests in selected range**, dùng `sum(increase(http_requests_total[$__range]))` với chế độ **Instant** và cùng filters.
8. Đổi time range từ 15 phút sang 1 giờ; mô tả vì sao giá trị thay đổi và vì sao số này khác `Last` của counter thô.
9. Thử một **Reduce → Total** trên chuỗi rate để đối chiếu và giải thích vì sao kết quả đó không được dùng làm số request trong kỳ.

### Phần D — Panel số đo tức thời

10. Tạo **Time series/Stat** cho gauge in-flight, chọn cách tổng hợp có ý nghĩa theo phạm vi pod/service.
11. Thử thêm panel hiển thị `max_over_time(gauge[15m])` trên từng series để thấy đỉnh được quan sát; giải thích tại sao tổng đỉnh của từng pod không phải luôn là đỉnh toàn hệ thống.
12. Xử lý trường hợp thiếu dữ liệu hoặc target mất kết nối: giữ **No data** và kiểm tra sample mới nhất, thay vì điền 0 để đồ thị “đẹp”.

### Phần E — Liên kết dấu hiệu

13. Nếu có Loki, tạo Explore query tìm logs của checkout tại thời điểm request rate hoặc gauge đổi đột ngột.
14. Nếu có Tempo và Trace ID hợp lệ, mở trace của request liên quan; không dùng một trace để suy thành tổng request.
15. Thêm mô tả ngắn trên dashboard: **đại lượng**, **đơn vị**, **cửa sổ tính** và **trường hợp dữ liệu thiếu**.

### Phiếu kết quả

| Panel | Query hoặc dữ liệu gốc | Đơn vị | Câu hỏi trả lời | Nguy cơ đọc sai |
| --- | --- | --- | --- | --- |
| Request rate | `rate(counter[$__rate_interval])` rồi `sum` | req/s | Traffic biến động thế nào? | Nhầm thành request tổng; window quá ngắn |
| Requests in selected range | `increase(counter[$__range])`, Instant | requests | Có thêm bao nhiêu request trong kỳ? | Nhầm `Last` hoặc Reduce Total |
| In-flight requests | Gauge theo pod, tổng hợp đúng phạm vi | concurrent requests | Có bao nhiêu request đang xử lý? | Cộng trùng gauge; xem số cũ như hiện tại |

**Tiêu chí hoàn thành:** người khác mở dashboard và phân biệt được **counter tích lũy**, **request/s**, **request mới trong khoảng đã chọn** và **request đang xử lý**. Người học phải giải thích được counter reset, ảnh hưởng của window/step, trường hợp No data và lý do không dùng tổng các điểm tốc độ để thay cho `increase`.

## 12. Câu hỏi tự kiểm tra

**1. Counter thô tăng từ 1.000 lên 1.120 trong 60 giây. Tốc độ trung bình xấp xỉ bao nhiêu, nếu không có reset?**  
Khoảng **2 requests/s**. Giá trị counter mới là 1.120, không phải 120 req/s.

**2. Counter từ 1.240 giảm xuống 35 sau khi pod restart. Có phải request bị trừ đi 1.205 không?**  
Không. Đây là dấu hiệu reset, cần dùng phép tính counter-aware như `rate` hoặc `increase` và kiểm tra nguồn.

**3. `rate(counter[5m])` bằng 10. Đơn vị là gì và có phải có đúng 10 request trong 5 phút không?**  
Nếu counter đếm requests, đơn vị là **requests/giây**. Trong một tình huống ổn định lý tưởng, 5 phút có thể xấp xỉ 3.000 request, không phải 10.

**4. Vì sao không cộng mọi điểm của biểu đồ req/s để được tổng request?**  
Vì mỗi điểm là **tốc độ**, không phải một số đếm độc lập. Phải xét thời lượng giữa các điểm hoặc sử dụng `increase` từ counter.

**5. Gauge `http_inflight_requests=12` có nghĩa gì?**  
Trong ngữ cảnh metric được mô tả, nó cho biết **12 request đang được xử lý** tại thời điểm được đo, không phải 12 request hoàn tất.

**6. Lấy tổng `max_over_time` của từng pod có ra đỉnh in-flight toàn dịch vụ không?**  
Không nhất thiết. Các pod có thể đạt đỉnh ở những thời điểm khác nhau; phải tính chuỗi tổng cùng thời điểm rồi xác định đỉnh của chuỗi đó.

**7. RPS bằng 0 có đồng nghĩa hệ thống không nhận request không?**  
Chỉ khi có đủ mẫu counter và phép đo đáng tin cậy. Nếu không có series, mất scrape hoặc sai bộ lọc, kết quả có thể thiếu thay vì bằng 0.

**8. Số trace lỗi tìm được trong Tempo có bằng tổng lỗi của dịch vụ không?**  
Không. Traces có thể sampling, không đầy đủ hoặc bị retention; cần nguồn đo tổng request/lỗi phù hợp.

## Ghi nhớ

**Counter thô** trả lời “đã đếm đến đâu trong vòng đời bộ đếm”; **`rate`** trả lời “đang tăng bao nhiêu mỗi giây”; **`increase`** ước lượng “tăng thêm bao nhiêu trong cửa sổ”; **gauge** trả lời “giá trị tại thời điểm được đo là bao nhiêu”. Đọc một Time series phải đi kèm **đơn vị, nhãn, khoảng tính, nhịp lấy mẫu và trạng thái dữ liệu**. Với Grafana, hãy đặt tên panel theo câu hỏi thật, dùng query đúng loại metric, đối chiếu Prometheus với Loki/Tempo khi cần và kiểm tra giá trị gốc trước khi đưa ra kết luận về sự cố hệ thống.
