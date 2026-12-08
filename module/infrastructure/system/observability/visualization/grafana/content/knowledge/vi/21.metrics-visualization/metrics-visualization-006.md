# Hiển thị histogram cùng cấu trúc bucket tương ứng

## 1. Vì sao histogram rất dễ đúng về hình thức nhưng sai về dữ liệu?

Một dashboard quan sát dịch vụ `checkout` có panel hiển thị **độ trễ HTTP request**. Người trực muốn biết:

- Phần lớn request hoàn tất trước 100 ms hay 300 ms?
- Phân bố latency có xuất hiện “đuôi dài” sau một lần deploy?
- Tại thời điểm lỗi tăng, số request nằm ở các **khoảng độ trễ** thay đổi ra sao?
- p95 trong một giai đoạn tăng vì toàn bộ phân bố dịch chuyển, hay vì một nhóm nhỏ request cực chậm?

Có nhiều cách đưa dữ liệu lên Grafana:

1. Dùng **Histogram visualization** để tạo các bins từ những **giá trị quan sát đơn lẻ**.
2. Dùng **Prometheus classic histogram**, nơi ứng dụng đã xuất những **counters tích lũy** có nhãn `le`.
3. Dùng **Heatmap** để xem một phân bố theo **hai chiều: thời gian × khoảng giá trị**.
4. Dùng **Time series** để hiển thị các số đã tính từ histogram như p95, trung bình hoặc tốc độ request.

Chúng không phải là những biểu đồ có thể thay cho nhau mà không cần thay hình dạng dữ liệu. Sai lầm phổ biến là đưa các giá trị `*_bucket` tích lũy vào Histogram panel như dữ liệu mẫu, hoặc dùng các giá trị tích lũy `le="0.3"` như số request **chỉ** nằm trong khoảng 100–300 ms. Dashboard vẫn có cột màu, nhưng kết luận sẽ sai.

Bài thuộc chương **Hiển thị metric** của module **`OBSERVABILITY_VISUALIZATION_GRAFANA`**. Module dạy cách thiết kế dashboard Grafana để truy vấn/trực quan hóa **metrics, logs, traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; kết hợp **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để điều tra sự cố.

### Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt **mẫu thô**, **histogram buckets**, **bucket tích lũy** và **bucket không tích lũy**.
- Đọc đúng `le` của classic histogram, bao gồm `+Inf` và tổng số quan sát.
- Từ một tập bucket tích lũy, tính số quan sát của **từng khoảng**, kiểm chứng tổng và phần trăm.
- Thiết kế các buckets thống nhất cho cùng metric, unit, service, environment và time window.
- Chọn đúng **Histogram** hoặc **Heatmap**, không biến phân bố thành một đường p95 rồi gọi đó là histogram.
- Dùng PromQL `rate`, `increase`, `histogram_quantile`, `histogram_count` và `histogram_sum` đúng bối cảnh.
- Nhận biết **classic histogram** khác **native histogram** của Prometheus.
- Hiển thị hiệu quả khi một bucket quá rộng/quá nhỏ, số mẫu thấp, màu bị bão hòa hoặc thời gian không đồng bộ.
- Kiểm tra dashboard bằng Table/Explore/Panel inspect trước khi tin vào heatmap và các kết luận về lỗi.
- Tổ chức liên kết từ phân bố độ trễ sang logs Loki và traces Tempo mà không suy nhân quả từ hình dạng biểu đồ.

> **Quy tắc cốt lõi:** Histogram có ý nghĩa khi **mọi cột/ô** được gắn với **đúng khoảng giá trị, đơn vị, số mẫu và cửa sổ thời gian**. Không thể sửa một bucket sai ngữ nghĩa chỉ bằng đổi màu, threshold hoặc tên legend.

## 2. Histogram trả lời câu hỏi gì?

**Histogram** chia tập giá trị số thành các **khoảng liên tiếp (bins/buckets)**, rồi ghi nhận **tần suất** hoặc số lượng quan sát trong từng khoảng. Với latency không âm, ví dụ:

| Khoảng độ trễ | Số request |
| --- | ---: |
| `[0, 0.1]` giây | 40 |
| `(0.1, 0.3]` giây | 35 |
| `(0.3, 1.0]` giây | 20 |
| `(1.0, +Inf)` giây | 5 |
| **Tổng** | **100** |

Trong 100 request:

- 40 request có latency không quá 0.1 s.
- 35 request trong khoảng lớn hơn 0.1 và không quá 0.3 s.
- 20 request trong khoảng lớn hơn 0.3 và không quá 1.0 s.
- 5 request chậm hơn 1.0 s.

Đây là histogram **không tích lũy**: mỗi request được tính đúng **một lần** vào một khoảng.

### 2.1. Các dạng câu hỏi

| Câu hỏi | Thước đo/biểu đồ hữu ích |
| --- | --- |
| “Bao nhiêu request ở mỗi khoảng latency trong 5 phút?” | Histogram buckets theo interval hoặc Table |
| “Phân bố latency thay đổi trong 6 giờ thế nào?” | Heatmap thời gian × latency bucket |
| “p95 tăng lúc nào?” | Time series của histogram quantile |
| “Có bao nhiêu requests tất cả?” | `_count` / `+Inf` tăng trong cửa sổ |
| “Bao nhiêu request vượt 1 s?” | Tổng trừ bucket tích lũy `le="1"` |
| “Khoảng nào chiếm tỷ trọng lớn nhất?” | Counts mỗi khoảng hoặc phần trăm tính đúng |
| “Request cụ thể chậm vì bước nào?” | Logs/traces, không chỉ histogram |

### 2.2. Histogram không hiển thị từng request

Khi 100 request được gom thành bốn bins, không thể biết **latency chính xác của từng request** chỉ từ biểu đồ. Hai tập mẫu khác nhau có thể tạo cùng bucket counts. Muốn thấy request hoặc trace cụ thể, cần logs/tracing đầy đủ nếu đã được thu thập và còn retention.

### 2.3. Histogram với Heatmap không cùng cấu trúc trục

- **Histogram panel:** trục X là **khoảng giá trị** (ví dụ seconds), trục Y thường là **count/frequency**. Một biểu đồ thể hiện phân bố của một tập điểm trong phạm vi đã lấy.
- **Heatmap:** trục X là **thời gian**, trục Y là **khoảng giá trị** và màu của mỗi ô biểu diễn count/density. Nó trả lời phân bố biến đổi theo thời gian.
- **Time series p95:** trục X là thời gian, trục Y là một giá trị p95, **không có thông tin về tất cả buckets trên plot**.

## 3. Đọc dữ liệu Prometheus classic histogram

Một classic histogram thường gồm ba họ metric:

- `http_request_duration_seconds_bucket{le="..."}`: counter tích lũy theo **ranh giới trên**.
- `http_request_duration_seconds_sum`: tổng các latency quan sát, thường tính bằng seconds.
- `http_request_duration_seconds_count`: tổng số lần quan sát.

Tên metric `http_request_duration_seconds` là ví dụ; trong môi trường thật có thể là `http_server_request_duration_seconds`, `http_request_duration_seconds` hoặc tên khác. Không suy tồn tại dựa trên tên trong bài.

### 3.1. `le` nghĩa là less than or equal

Một classic histogram có nhãn `le` (*less than or equal*): bucket `le="0.3"` đếm **tất cả observations có latency ≤ 0.3 s**.

Ví dụ counter vừa tăng trong một cửa sổ quan sát như sau:

| `le` | Số request **tích lũy** ≤ le |
| --- | ---: |
| `0.1` | 40 |
| `0.3` | 75 |
| `1` | 95 |
| `+Inf` | 100 |

Đây không phải bốn nhóm độc lập. Bucket `le="0.3"` **bao gồm 40 request** đã nằm trong `le="0.1"`. Bucket `le="+Inf"` bao gồm **toàn bộ 100**.

### 3.2. Chuyển tích lũy thành khoảng riêng

Với ranh giới tăng dần \(b_1<b_2<\ldots<b_n\), gọi \(C_i\) là số observations ≤ \(b_i\). Số observations trong khoảng \(i\) là:

\[
\begin{aligned}
H_1 &= C_1,\\
H_i &= C_i - C_{i-1}\quad (i>1).
\end{aligned}
\]

Trong ví dụ:

\[
H_1=40,\quad H_2=75-40=35,\quad
H_3=95-75=20,\quad H_4=100-95=5.
\]

Kiểm tra:

\[
40+35+20+5=100=C_{+\mathrm{Inf}}.
\]

Nếu latency có thể âm (ví dụ histogram cho một đại lượng khác), khoảng đầu tiên nên hiểu là \((-\mathrm{Inf},b_1]\), không mặc định `[0,b_1]`. Latency thông thường **không âm**, nên ví dụ của bài dùng điểm đầu 0.

### 3.3. Sai lầm làm tổng tăng 310%

Nếu cộng các cột `40+75+95+100=310` và kết luận có 310 requests thì đã **đếm lặp** các observations ở những buckets trên. Đúng là 100 requests, vì `+Inf`/`_count` là tổng; các khoảng không tích lũy cộng lại cũng bằng 100.

### 3.4. Bucket thấp không phải bucket “nhỏ” theo hàng dữ liệu

`le="0.1"` có thể là một field/series theo nhãn trong Prometheus; khi vẽ trong Grafana, nó không tự biến thành ô “0–100 ms” trừ khi query/plugin/transform đã xử lý đúng kiểu bucket. **Legend hiển thị `le` không chứng minh dữ liệu đã được chuyển sang tần suất theo khoảng.**

## 4. Cấu trúc bucket phải thống nhất giữa các series

Để so sánh phân bố checkout/payment, cần cùng:

- **Đại lượng:** latency request, không trộn với response size.
- **Đơn vị:** seconds hoặc milliseconds, không trộn hai thang.
- **Bucket boundaries:** cùng dãy `le`, ví dụ `0.1, 0.3, 1, +Inf`.
- **Quy tắc ghi nhận:** request bắt đầu/kết thúc, đường route được include/exclude, sampling.
- **Phạm vi labels:** service, environment, route, status ... được hiểu nhất quán.
- **Cửa sổ thời gian/step:** cùng khoảng tổng hợp khi so trên Heatmap.

### 4.1. Hai dãy bucket khác nhau không thể cộng bừa

Service checkout dùng:

```text
le = 0.1, 0.3, 1.0, +Inf
```

Service payment dùng:

```text
le = 0.2, 0.5, 1.0, +Inf
```

Nếu `sum by(le)(rate(..._bucket[5m]))` gộp cả hai service, đầu ra có các `le` khác nhau: `0.1` chỉ chứa checkout, `0.2` chỉ chứa payment... Dãy đó **không còn là cumulative distribution của cùng một quần thể**. Ví dụ `C(0.2) < C(0.1)` có thể xảy ra vì các buckets là hai nhóm nguồn khác nhau.

Hệ quả:

- Phép trừ \(C_i-C_{i-1}\) không còn ý nghĩa.
- `histogram_quantile` có thể sinh kết quả không đáng tin hoặc dữ liệu bị Prometheus sửa tính đơn điệu ở mức nội bộ.
- Heatmap có thể hiện ô không đều hoặc quá nhiều hàng `le`.

**Cách xử lý chuẩn:** thống nhất buckets tại instrumentation/histogram config; hoặc chỉ so nhóm có schema tương thích; hoặc dùng phương án chuyển đổi/thống nhất tại nguồn đã được kiểm chứng. Không tự dùng một transform “đặt cùng tên field” để tạo thông tin chưa từng được đo.

### 4.2. Có thể gộp khi nào?

Nếu các instances cùng metric, unit và bucket schema, có thể gộp theo cùng `le`:

```promql
sum by (le) (
  rate(
    http_request_duration_seconds_bucket{
      environment="prod",
      service="checkout"
    }[5m]
  )
)
```

Kết quả là **tốc độ tích lũy theo ranh giới** của nhiều instances, chưa chắc là tần suất từng khoảng. Cần xem cơ chế chuyển dữ liệu của Heatmap, đặc biệt nếu data source đã tự tính non-cumulative buckets.

### 4.3. Nhãn khác nhau vẫn có thể làm sai tổng

Khi gộp hai routes:

- Route `/checkout` có 100 requests trong 5 phút.
- Route `/health` có 10.000 requests trong 5 phút.

Histogram tổng sẽ bị `/health` chi phối. Nếu câu hỏi là latency của nghiệp vụ checkout, phải lọc route hoặc tính theo route phù hợp. Một heatmap rất “đẹp” vẫn có thể phản ánh **quần thể sai**.

## 5. Chọn bucket boundaries phù hợp với SLO

Cấu trúc bucket nên xuất phát từ **đơn vị đo và điểm quyết định**, không chỉ từ hình thức hiển thị.

Giả sử SLO: “95% requests dưới 300 ms”, có thể cân nhắc các ranh giới:

```text
0.05, 0.10, 0.20, 0.30, 0.50, 1.00, 2.50, +Inf  (seconds)
```

Đây là lựa chọn minh họa. Từng hệ thống có traffic, latency và SLO khác nhau.

### 5.1. Vì sao cần bucket ở ngưỡng quan trọng?

Nếu chỉ có `le=0.1` và `le=1`, một p95 nằm khoảng 100–1.000 ms sẽ được nội suy trên đoạn quá rộng; không thể suy chính xác “95% dưới 300 ms” từ cấu trúc đó.

Một bucket `le="0.3"` cho biết trực tiếp **tỷ lệ requests ≤ 300 ms** khi chia phần tăng của bucket này cho phần tăng của tổng count trong cùng cửa sổ.

### 5.2. Cấu trúc bucket quá thưa

Nếu 99% requests nằm dưới 1 s nhưng mọi bucket hữu hạn đều dưới 0.1 s rồi đến 10 s, heatmap không cho thấy phần phân bố chủ đạo, và quantile phải nội suy trên khoảng rất rộng.

### 5.3. Cấu trúc bucket quá dày

Mỗi nhãn `le` tạo thêm series của classic histogram. Khi nhân cùng các labels `service, instance, route, status, environment`, số time series có thể tăng đáng kể, gây chi phí thu thập/lưu trữ/truy vấn và khó vẽ.

**Không** thêm hàng trăm buckets chỉ để có gradient mịn trên dashboard. Thước đo/điểm SLO và độ chính xác mong muốn quyết định schema.

### 5.4. Kiểm tra giới hạn trên và dưới

- Bucket cuối `+Inf` cần tồn tại trong classic histogram.
- Nếu observations nằm chủ yếu ở `+Inf` ngoài giới hạn hữu hạn lớn nhất, người xem chỉ biết “lớn hơn ngưỡng cuối”.
- Nếu observations bằng 0 hoặc cực nhỏ, cần bucket gần 0 đủ độ phân giải.
- Nếu metric đo bytes/seconds, mọi ranh giới `le` phải thống nhất unit.
- Không dùng một schema latency cho kích thước response bytes dù các con số trông tương tự.

## 6. Counter tích lũy theo thời gian: tại sao phải dùng rate hoặc increase?

`*_bucket` của classic histogram là **counter** tích lũy suốt thời gian sống của process, không phải count tự động trong khoảng dashboard.

Giả sử `le="0.3"`:

| Time | Giá trị counter `_bucket{le="0.3"}` |
| --- | ---: |
| 14:00 | 12.000 |
| 14:05 | 12.075 |

Giá trị tăng 75 trong khoảng 5 phút (giả sử không reset). Để dùng được trên dashboard thực, Prometheus cung cấp:

- `rate(metric[5m])`: số lần tăng counter **trung bình mỗi giây** theo cửa sổ, có xử lý reset/extrapolation.
- `increase(metric[5m])`: số lần tăng **ước lượng** trong cửa sổ, có thể ra số lẻ do extrapolation.

### 6.1. Khi muốn requests/s theo bucket

```promql
sum by (le) (
  rate(
    http_request_duration_seconds_bucket{
      environment="prod",
      service="checkout"
    }[$__rate_interval]
  )
)
```

Mỗi giá trị là **tốc độ tích lũy của các observations ≤ le**, không phải count của khoảng riêng, nếu data source chưa chuyển đổi.

### 6.2. Khi muốn ước lượng requests trong 5 phút

```promql
sum by (le) (
  increase(
    http_request_duration_seconds_bucket{
      environment="prod",
      service="checkout"
    }[5m]
  )
)
```

Kết quả đại diện cho mức tăng ước lượng của từng cumulative counter trong 5 phút. Với **Instant query**, đây là một snapshot phân bố trong 5 phút kết thúc tại thời điểm đánh giá.

Nếu chạy cùng query thành Range query ở step 1 phút, các cửa sổ 5 phút **chồng lấp**. Tổng các kết quả Range query không phải count độc nhất của tất cả requests trong toàn bộ khoảng.

### 6.3. Reset counter phải được xử lý trước khi gộp

Một instance restart làm counter về 0. Nếu lấy hiệu đầu–cuối thô, count có thể âm. Prometheus khuyến nghị áp `rate()` hoặc `increase()` lên **từng series counter trước**, rồi mới `sum`.

**Không nên:**

```promql
rate(
  sum by (le) (
    http_request_duration_seconds_bucket{service="checkout"}
  )[5m:]
)
```

Cách này có thể che reset của từng instance trong các chuỗi đã gộp và khó kiểm chứng hơn. Đây chỉ là ví dụ minh họa kiểu cần tránh, không phải hướng dẫn truy vấn production.

**Nên:**

```promql
sum by (le) (
  rate(
    http_request_duration_seconds_bucket{
      service="checkout"
    }[5m]
  )
)
```

### 6.4. Unit của heatmap

Nếu query dùng `rate`, độ lớn ô là **observations/s** trong một cửa sổ trung bình, không phải “count số request”. Nếu dùng `increase`, độ lớn ô là **ước lượng observations trên cửa sổ**.

Ghi rõ trong panel title/description: `Latency distribution — request rate (5m)` khác `Latency distribution — request count in 5m`.

## 7. Cumulative buckets và non-cumulative buckets: phép đối chiếu bắt buộc

Tại 14:05, query `increase(_bucket[5m])` cho:

| Ranh giới `le` (s) | Cumulative requests | Non-cumulative requests trong interval |
| --- | ---: | ---: |
| `0.1` | 40 | 40 |
| `0.3` | 75 | 35 |
| `1` | 95 | 20 |
| `+Inf` | 100 | 5 |

Với dữ liệu này, **Heatmap mong muốn** có bốn cells theo trục Y tương ứng bốn khoảng; mật độ màu nên phản ánh **40, 35, 20, 5**, **không** phải 40, 75, 95, 100 nếu mục đích là count riêng từng bucket.

### 7.1. Cần kiểm tra ai đã chuyển cumulative → non-cumulative

Tùy Grafana version, Prometheus data source query editor và **Format = Heatmap**, plugin/Heatmap có thể thực hiện việc chuyển kiểu bucket từ dữ liệu `le`. Không nên luôn tự trừ bucket rồi lại chọn chế độ tự tính, vì **trừ hai lần** sẽ cho dữ liệu sai.

Quy trình kiểm chứng:

1. Mở Explore/Table xem output PromQL **trước biến đổi**.
2. Xác nhận mỗi `le` là cumulative hoặc đã được plugin chuyển.
3. Xem lựa chọn **Format** của Prometheus query và **Data format/Calculate from data** ở Heatmap.
4. Đặt cùng timestamp của ví dụ nhỏ, so số ô với **40–35–20–5**.
5. Nếu output là 40–75–95–100, đừng gọi đó là interval counts.
6. Nếu output đã là interval counts, **không áp phép trừ lại**.

### 7.2. Phép kiểm tra tính đơn điệu

Với cùng label set, timestamp, cửa sổ và ranh giới tăng dần:

\[
0 \le C_1 \le C_2 \le \cdots \le C_{+\mathrm{Inf}}.
\]

Nếu cumulative values nhỏ đi khi `le` tăng, kiểm tra:

- Khác bucket schemas sau aggregation.
- Series thiếu hoặc đổi label.
- Cửa sổ/time alignment khác nhau.
- Mẫu thấp, extrapolation hoặc sai cách transform.
- Exporter không tuân semantics histogram.

Không tự sửa mọi giá trị âm thành 0 rồi công bố biểu đồ; trước hết phải tìm đúng nguyên nhân. Khi pipeline xử lý về dạng interval counts, chỉ nên dùng clamp khi nó được xác minh hợp lý đối với sai số số học nhỏ.

### 7.3. Kiểm tra tổng theo `+Inf` hoặc `_count`

Trong classic histogram đúng cấu trúc, `+Inf` có ý nghĩa tổng observations và thường tương ứng với `_count` sau khi dùng cùng aggregation/range.

```promql
sum(
  increase(
    http_request_duration_seconds_count{
      environment="prod",
      service="checkout"
    }[5m]
  )
)
```

So kết quả với `le="+Inf"` cùng time/window. Nếu lệch lớn, kiểm tra missing series, filters, reset, labels và metric family. Không chỉ so số hiển thị đã làm tròn.

## 8. Histogram panel của Grafana: khi input là các giá trị mẫu

**Histogram visualization** trong Grafana phân nhóm những **giá trị numeric đầu vào** thành bins và đếm tần suất. Đây là trường hợp khác với **Prometheus pre-aggregated cumulative buckets**.

### 8.1. Dataset thô minh họa

Giả sử một nguồn SQL/CSV/lab cho các latency **mỗi request một hàng**:

| request_id | latency_seconds |
| --- | ---: |
| r-01 | 0.04 |
| r-02 | 0.06 |
| r-03 | 0.08 |
| r-04 | 0.14 |
| r-05 | 0.25 |
| r-06 | 0.41 |
| r-07 | 1.20 |

Histogram panel có thể chọn **bucket size**, **bucket count**, **bucket offset** hoặc lựa chọn bins tương đương theo phiên bản. Với bins phù hợp, nó đếm những giá trị vào từng khoảng.

Ở đây mỗi row là một request được quan sát. Nếu thực tế dữ liệu là **sampling logs/traces**, phân bố này có thể chỉ đại diện **tập đã ghi/được sample**, không phải toàn bộ traffic.

### 8.2. Vì sao không đưa `_bucket` vào Histogram panel như raw values?

Nếu Prometheus trả bốn con số cumulative rates cho `le=0.1,0.3,1,+Inf`, Histogram panel có thể phân phối **bốn con số rate** vào bins như bốn observations. Đó là phân bố của **giá trị bộ đếm/rate** chứ không phải của **latency request**.

**Quy tắc chọn:** Histogram panel tự bin phù hợp với raw numerical observations hoặc tập numeric có semantics rõ; Prometheus prebucketed histogram cần đường xử lý bucket đúng (thường Heatmap hoặc transformation/format chuyên dụng).

### 8.3. Rủi ro với time series samples

Nếu đầu vào Histogram panel là mỗi phút một giá trị **RPS**, nó sẽ hiển thị **phân bố RPS theo các mẫu thời gian**, không phải phân bố HTTP requests. Nếu đầu vào là một đường **p95 latency theo phút**, nó sẽ hiển thị **phân bố của các điểm p95**, không phải latency của tất cả requests.

Tên panel cần trung thực: `Distribution of sampled RPS` khác `HTTP request latency distribution`.

### 8.4. So sánh bucket size giữa hai panels

Nếu panel A dùng bins rộng 100 ms còn panel B dùng 500 ms, chiều cao hai cột không thể so trực tiếp để kết luận traffic hay latency khác nhau. Khi so nhiều services, giữ bucket boundaries và count/density normalization giống nhau.

## 9. Heatmap: thời gian × bucket × mật độ

**Heatmap visualization** cho thấy một phân bố thay đổi theo thời gian:

- **Trục X:** các điểm hoặc khoảng thời gian.
- **Trục Y:** các buckets của giá trị đo (ví dụ latency seconds).
- **Màu:** số observations, rate hoặc density trong cell, tùy query/data format.

### 9.1. Minh họa bằng ma trận

Giả sử mỗi cột là một cửa sổ 5 phút, mỗi hàng là một bucket:

| Bucket latency | 14:00–14:05 | 14:05–14:10 | 14:10–14:15 |
| --- | ---: | ---: | ---: |
| `> 1.0s` | 5 | 12 | 3 |
| `0.3–1.0s` | 20 | 28 | 10 |
| `0.1–0.3s` | 35 | 40 | 32 |
| `≤ 0.1s` | 40 | 20 | 55 |
| **Total** | **100** | **100** | **100** |

Nếu Heatmap dùng counts mỗi bucket, cell màu đậm nên phản ánh **mức count** đã chọn. Nếu ba cửa sổ có tổng traffic khác nhau, cần cân nhắc cả dạng **tỷ lệ phần trăm theo mỗi cột** để phân biệt traffic tăng với latency phân bố thay đổi. Không xem thay đổi màu count là thay đổi tỷ lệ nếu tổng traffic cũng thay đổi.

### 9.2. Các kiểu đầu vào cần phân biệt

Ở các bản Grafana, Heatmap có cơ chế **tính buckets từ dữ liệu raw time series** hoặc dùng **time series buckets/pre-bucketed data** được query chuẩn bị trước. Tên lựa chọn như **Calculate from data**, **Data format**, **Format = Heatmap** có thể khác theo Grafana/data source/plugin version.

Trước khi tạo panel phải xác định:

- Input là **raw values** để Grafana bin?
- Input là **cumulative buckets** cần chuyển sang interval counts?
- Input là **precomputed non-cumulative bucket counts/rates**?
- Input là **native histogram sample** mà data source/plugin có hỗ trợ?
- Output có fields Time, bucket boundaries và Value đúng chuẩn visualization không?

Nếu không xác định được, hãy mở **Table view/Panel inspect** trước. Không chuyển ba loại đầu vào bằng cùng một cấu hình mặc định.

### 9.3. Màu không phải đơn vị

Heatmap có thể dùng color scheme/scale khác nhau. Panel phải mô tả **màu đại diện cho gì**: số request, requests/s, phần trăm của cột hay density.

Nếu dữ liệu đang là `rate()`, không đặt tên legend “Requests” mà không ghi rõ “/s”. Nếu muốn percent, phải tính đúng denominator từng cửa sổ và kiểm chứng tất cả interval percentages cộng khoảng 100%.

### 9.4. Đọc dải sáng theo trục Y

Nếu vùng sáng dần di chuyển từ `≤0.1 s` lên `0.3–1.0 s` trong khi tổng request ổn định, phân bố latency có thể đang chậm hơn. Nếu tất cả buckets đậm hơn cùng lúc vì traffic tăng gấp đôi, điều đó chưa chứng minh phân bố chậm hơn; phải so **tỷ trọng** hoặc quantiles với denominator phù hợp.

## 10. Hai chiều bucket: latency và thời gian

Một histogram heatmap từ Prometheus phụ thuộc **hai loại độ phân giải**:

1. **Value bucket boundaries**, do instrumentation quyết định: 0.1 s, 0.3 s, 1.0 s...
2. **Time sampling/window**, do query và panel quyết định: `rate[5m]` đánh giá mỗi 1 phút, hoặc một cửa sổ 5 phút mỗi bước 5 phút.

### 10.1. Giá trị buckets không tự đổi khi zoom

Khi đổi dashboard time range từ 6 giờ sang 30 phút, các ranh giới `le` của classic histogram **không tự thay đổi**. Giá trị rate/increase có thể đổi theo cửa sổ và bước query, nhưng bucket latency vẫn do exporter định nghĩa.

### 10.2. Window và step không phải một thứ

`rate(_bucket[5m])` tính tốc độ trên 5 phút, có thể được đánh giá ở:

- Mỗi 1 phút.
- Mỗi 30 giây.
- Mỗi 5 phút.

Các cửa sổ **chồng lấn** khi step nhỏ hơn 5 phút. Một heatmap có nhiều cột mượt hơn, nhưng **các cột không phải các tập requests độc lập**. Khi đếm số request theo toàn khoảng, không cộng counts của các cửa sổ chồng nhau.

### 10.3. `$__rate_interval`

Trong Grafana với Prometheus, `$__rate_interval` giúp chọn rate window phù hợp với resolution/scrape interval cấu hình. Dùng nó có lợi khi thay time range/width, nhưng có hai hệ quả:

- Độ dài cửa sổ có thể đổi theo panel và datasource settings.
- Nếu so hai panels mà một panel dùng fixed `[5m]`, panel kia dùng `$__rate_interval`, giá trị màu/quantiles có thể không so trực tiếp.

Ghi rõ khi dashboard phục vụ đối chiếu. Đừng chọn một cửa sổ quá nhỏ so với scrape interval dẫn tới data thưa, hoặc quá dài che spike ngắn.

### 10.4. Time alignment giữa hai queries

Nếu heatmap buckets query A được đánh giá 14:05:00 nhưng p95 query B tại 14:05:30, tooltip ở cùng một cột có thể khó so. Giữ cùng time range/step/interval khi cần overlay hoặc đối chiếu, và dùng Explore để xác minh timestamp gốc.

## 11. Cumulative buckets sau khi aggregate labels

Một classic histogram theo service có nhiều instances:

```text
instance=checkout-1, le=0.1
instance=checkout-1, le=0.3
instance=checkout-1, le=1
instance=checkout-1, le=+Inf
instance=checkout-2, le=0.1
...
```

Nếu muốn phân bố toàn service checkout, dùng:

```promql
sum by (le) (
  rate(
    http_request_duration_seconds_bucket{
      service="checkout",
      environment="prod"
    }[5m]
  )
)
```

Đây là dữ liệu tốc độ **cumulative theo le** đã gộp hai instances.

### 11.1. Khi muốn chia theo service

```promql
sum by (service, le) (
  rate(
    http_request_duration_seconds_bucket{
      environment="prod",
      service=~"checkout|payment"
    }[5m]
  )
)
```

**Cẩn trọng:** một Heatmap thường cần một phân bố rõ ràng theo time/bucket. Nếu cùng query trả cả checkout và payment, renderer có thể gộp/tạo nhiều chuỗi theo labels theo cách không phù hợp câu hỏi, hoặc bạn vô tình hiển thị hai services như một phân bố.

Giải pháp dễ kiểm chứng:

- Mỗi Heatmap một service theo dashboard variable `service`.
- Hoặc dùng repeat panels theo service với giới hạn số panels.
- Hoặc chọn một visualization/query backend có thể phân tách series và bucket groups rõ ràng.

Không bỏ label service trong query chỉ để panel hoạt động rồi coi kết quả là “checkout”.

### 11.2. Khi muốn chia theo status/route

Nếu một endpoint `/health` có latency rất nhỏ còn `/purchase` có đuôi dài, gộp chung có thể làm histogram trông “nhanh” và che nhu cầu điều tra purchase. Chọn `route` hoặc `status` đúng câu hỏi:

```promql
sum by (route, le) (
  rate(
    http_request_duration_seconds_bucket{
      service="checkout",
      environment="prod",
      route=~"/purchase|/cart"
    }[5m]
  )
)
```

Tuy nhiên, thêm dimension route làm tăng số series. Không nên đưa quá nhiều routes vào một Heatmap rồi để colors trộn không rõ.

## 12. Tính quantile từ classic histogram để đối chiếu heatmap

Dùng `histogram_quantile` với classic histogram cần **giữ nhãn `le` trong aggregation**:

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(
      http_request_duration_seconds_bucket{
        environment="prod",
        service=~"checkout|payment"
      }[5m]
    )
  )
)
```

Output là **một giá trị p95 (seconds) cho mỗi service tại mỗi thời điểm**, không phải một bucketed distribution.

### 12.1. Vì sao phải giữ `le`?

`histogram_quantile` classic cần biết upper bounds của buckets và các cumulative counts/rates. Nếu dùng `sum by(service)` bỏ `le`, mất cấu trúc bucket; hàm không còn đủ thông tin để nội suy quantile.

### 12.2. Quantile là ước lượng

Classic histogram quantile thường được **nội suy** trong bucket chứa quantile. Nếu bucket quá rộng hoặc số mẫu ít, sai số có thể lớn. Không nên báo cáo p95 tới 3 chữ số thập phân rồi xem đó là độ chính xác thực của đo lường.

### 12.3. Quantile không thay heatmap

Hai phân bố khác nhau có thể có cùng p95 nhưng tỷ lệ requests ở các vùng thấp/trung bình khác nhau. Heatmap cho thấy hình dạng phân bố; p95 cho thấy một mốc đại diện.

Kết hợp:

- **Time series p95** để phát hiện thời điểm biến động.
- **Heatmap** để thấy vùng latency nào tăng.
- **Table tổng requests** để biết số mẫu.
- **Loki/Tempo** để điều tra requests cụ thể.

### 12.4. Khi p95 không đáng tin

Nếu có rất ít observations trong cửa sổ, bucket quantile có thể nhảy mạnh. Cần xem count:

```promql
sum by (service) (
  increase(
    http_request_duration_seconds_count{
      environment="prod"
    }[5m]
  )
)
```

Không đặt cùng ngưỡng p95 cho một dịch vụ có 3 requests và một dịch vụ có 30.000 requests mà không xét tính đại diện.

## 13. Tính trung bình và fraction từ classic histogram

Một classic histogram cho biết tổng thời lượng và số observations:

\[
\text{mean latency} =
\frac{\text{rate}(\_\mathrm{sum})}{\text{rate}(\_\mathrm{count})}.
\]

PromQL:

```promql
sum by (service) (
  rate(
    http_request_duration_seconds_sum{
      environment="prod"
    }[5m]
  )
)
/
sum by (service) (
  rate(
    http_request_duration_seconds_count{
      environment="prod"
    }[5m]
  )
)
```

Trung bình có unit seconds nếu `_sum` là seconds. Nếu denominator bằng 0, kết quả không xác định, không phải latency bằng 0.

### 13.1. Tỷ lệ requests ≤ 300 ms

```promql
sum by (service) (
  rate(
    http_request_duration_seconds_bucket{
      environment="prod",
      le="0.3"
    }[5m]
  )
)
/
sum by (service) (
  rate(
    http_request_duration_seconds_count{
      environment="prod"
    }[5m]
  )
)
```

Kết quả ở thang **0–1**, phản ánh fraction requests nhanh hơn/không quá 300 ms trong cửa sổ 5 phút, khi numerator/denominator có **cùng phạm vi filters và histogram family**.

Nếu cần hiển thị %, dùng Grafana Unit **Percent (0–1)** hoặc nhân 100 rồi dùng **Percent (0–100)**, không làm cả hai.

### 13.2. Tỷ lệ requests > 1 s

```promql
1 -
sum by (service) (
  rate(
    http_request_duration_seconds_bucket{
      environment="prod",
      le="1"
    }[5m]
  )
)
/
sum by (service) (
  rate(
    http_request_duration_seconds_count{
      environment="prod"
    }[5m]
  )
)
```

Không lấy `rate(_bucket{le="1"})` và gọi đó là số requests **lớn hơn 1 s**: bucket `le=1` là observations **không quá 1 s**.

## 14. Prometheus native histogram: khác loại dữ liệu với classic

**Native histogram** trong Prometheus có thể lưu phân bố trực tiếp trong **histogram samples**, thay vì xuất một time series `*_bucket` cho từng `le`. Nó có cấu trúc buckets/resolution riêng, và những hàm PromQL đặc biệt xử lý native histogram.

Không nhầm metric `http_request_duration_seconds` native histogram với classic `http_request_duration_seconds_bucket`. Một hệ thống có thể xuất classic, native hoặc cả hai tùy instrumentation/config/Prometheus version.

### 14.1. p95 native histogram

Ví dụ khi metric native thực sự tồn tại và phiên bản Prometheus hỗ trợ:

```promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(
      http_request_duration_seconds{
        environment="prod"
      }[5m]
    )
  )
)
```

Không có `by(le)` vì native histogram không biểu diễn buckets bằng nhiều float series `le` như classic.

### 14.2. Count và sum native histogram

```promql
histogram_count(
  sum by (service) (
    rate(
      http_request_duration_seconds{
        environment="prod"
      }[5m]
    )
  )
)
```

```promql
histogram_sum(
  sum by (service) (
    rate(
      http_request_duration_seconds{
        environment="prod"
      }[5m]
    )
  )
)
```

`histogram_count` trên rate histogram trả **tốc độ observations/s**, `histogram_sum` trả **tốc độ tổng latency/s**; chia hai đại lượng để ra mean latency khi denominator dương.

### 14.3. Native schema/resolution và Heatmap

Native histogram có khả năng dùng các bucket schemes/resolutions khác và biểu diễn bucket populations trong histogram samples. Việc cộng/trộn những histogram samples phải theo quy tắc tương thích schema của Prometheus. **Không mặc nhiên** coi mọi Grafana Heatmap/plugin có thể hiển thị native samples trực tiếp giống classic `le` buckets.

Cần xác minh:

1. Prometheus/data source có hỗ trợ native histograms?
2. Query editor chọn đúng metric và query type?
3. Grafana version có hỗ trợ render native histogram sang Heatmap theo đường dữ liệu đó?
4. Buckets/resolution có bị hạ độ phân giải khi aggregate?
5. Tooltip/units đúng theo output type?

Nếu không có đường render tương thích, vẫn có thể tạo **Time series p95/mean/count từ native**; muốn Heatmap phải dùng nguồn/format có cấu trúc buckets được visualization hiểu, không tự tạo fields `le` giả.

### 14.4. Classic và native không nên gộp tùy tiện

Một query có thể trả cả float samples và histogram samples trong những trường hợp đặc biệt; PromQL có quy tắc xử lý riêng và có thể loại series kèm cảnh báo. Khi migration instrumentation, test độc lập classic và native, xác minh semantics trước khi thay dashboard.

## 15. Loki và Tempo có liên quan gì đến phân bố latency?

Loki và Tempo giúp điều tra **đối tượng cụ thể** ở vùng phân bố chậm, nhưng không thể thay đổi bucket counts mà Prometheus đã thu thập.

### 15.1. Loki: lấy logs có field latency

Nếu hệ thống có JSON logs:

```json
{
  "service": "checkout",
  "environment": "prod",
  "route": "/purchase",
  "duration_ms": 742,
  "status": 504,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Một query LogQL ví dụ:

```logql
{service="checkout", environment="prod"}
  | json
  | duration_ms > 300
```

Chỉ dùng khi logs thật có field numeric `duration_ms` và cú pháp/parser tương thích. Query cho các log entries thỏa điều kiện; nó không chứng minh logs đó đại diện cho **toàn bộ requests**. Nếu ứng dụng chỉ log lỗi hoặc có sampling, phân bố từ logs **bị lệch chọn mẫu**.

### 15.2. Tempo: tìm requests chậm để giải thích đuôi phân bố

Nếu logs có trace IDs thật, data link có thể mở đúng trace trong Tempo để kiểm tra spans, downstream calls và tổng thời gian.

**Không suy** rằng 5 observations ở bucket `>1s` tương ứng đúng 5 traces trong Tempo: tracing có thể sampling/retention khác và một trace có nhiều spans. Bucket count không chứa danh sách trace IDs.

### 15.3. Ba lớp quan sát bổ sung nhau

```mermaid
flowchart LR
  P["Prometheus histogram<br/>phân bố latency"] --> H["Grafana Heatmap<br/>buckets theo thời gian"]
  H --> L["Loki logs<br/>events chậm trong thời gian"]
  L -->|"trace_id có thật"| T["Tempo traces<br/>spans của request"]
  T --> I["Nhận định điều tra<br/>kiểm chứng giả thuyết"]
```

Nếu Heatmap cho thấy dải chậm tăng sau deploy, đó là **tín hiệu điều tra**. Logs/traces và deployment metadata được dùng kiểm chứng; tương quan thời gian không tự chứng minh nguyên nhân.

## 16. Thiết kế bố cục dashboard: tránh gộp mọi thứ vào một panel

Một bố cục thực dụng:

| Vị trí | Panel | Nguồn | Vai trò |
| --- | --- | --- | --- |
| Trên trái | **Request rate** Time series | Prometheus counter | Traffic ảnh hưởng mẫu histogram |
| Trên phải | **p95 latency** Time series | Prometheus histogram quantile | Phát hiện spike theo thời gian |
| Giữa | **Latency heatmap** | Classic/native prebucketed phù hợp | Phân bố theo time × latency |
| Bên cạnh | **Total requests in 5m** Stat | `_count` increase | Chất lượng số mẫu |
| Dưới | **Slow requests logs** | Loki | Tìm log events liên quan |
| Dưới | **Trace links** | Tempo | Phân tích nguyên nhân theo từng request |

### 16.1. Giữ cùng service/environment/time

Một dashboard variable `service` và `environment` có thể điều khiển các panels. Ví dụ query classic dùng:

```promql
sum by (le) (
  rate(
    http_request_duration_seconds_bucket{
      environment="$environment",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
```

**Kiểm tra Multi-value và Include All.** Nếu service chọn All, Heatmap là phân bố gộp nhiều services, không phải riêng checkout. Cần ghi rõ tên panel và giới hạn số services trong các dashboards có hàng trăm workloads.

### 16.2. Không trộn unit trên một trục

Heatmap latency Y-axis là seconds hoặc milliseconds; không đưa response size bytes vào cùng bucket axis. Panel p95 cũng đặt unit seconds nếu PromQL trả seconds; tránh một panel dùng s còn panel khác dùng ms mà không ghi.

### 16.3. Giữ biểu đồ dễ đọc khi nhiều buckets

Khi có nhiều buckets:

- Giữ số mức Y mà người xem có thể nhận diện.
- Dùng cấu hình trục/axis thích hợp với phân bố có đuôi dài.
- Tránh scale làm bucket rất hẹp không thấy; nhưng không làm màu biến đổi đánh lừa người xem.
- Hiển thị tooltip count/rate và bucket interval.
- Đặt panel đủ cao; một Heatmap cao 100 px có thể không đọc được 20 bucket intervals.
- Nếu nhiều services, **chia Heatmap** hoặc dùng dashboard variable thay vì trộn mất label.

## 17. Color scale và cách so sánh phân bố không thiên lệch

### 17.1. Counts thô và percentages

Hai cửa sổ có cùng tỉ lệ latency nhưng traffic khác nhau:

| Bucket | Cửa sổ A (100 req) | Cửa sổ B (1.000 req) |
| --- | ---: | ---: |
| ≤0.1s | 40 | 400 |
| 0.1–0.3s | 35 | 350 |
| 0.3–1s | 20 | 200 |
| >1s | 5 | 50 |

Heatmap count của B sẽ đậm hơn nhiều nếu cùng scale. Nhưng **tỷ lệ** vẫn giống A. Muốn so hiệu năng latency độc lập volume, xem:

- Phần trăm mỗi bucket trong tổng cửa sổ.
- p95/p99 với mẫu số hợp lệ.
- Count/traffic panel bên cạnh để không bỏ qua volume.

### 17.2. Không ép mỗi ô thành % của max color mà gọi là % requests

Một color normalization tự động theo **max cell value** chỉ điều chỉnh đồ họa. Nó không biến cell count thành “phần trăm tổng requests”. Muốn % theo cửa sổ, phải tính:

\[
p_{i,t}=\frac{H_{i,t}}{C_{+\mathrm{Inf},t}}\times100\%.
\]

Kiểm tra \(\sum_i p_{i,t}\approx100\%\) nếu có đủ bucket intervals và denominator >0. Khi denominator=0, không đặt cả column 0% rồi kết luận latency tốt.

### 17.3. Màu bão hòa có thể che spike

Nếu một khoảng latency phổ biến có count quá lớn, các buckets khác có thể gần như cùng màu tối. Tùy tính năng Heatmap, thử color scale, opacity, legend và mức giới hạn có giải thích. Khi dùng logarithmic scale, **giải thích rõ** vì khoảng chênh màu không còn tuyến tính theo số lượng requests.

### 17.4. Màu không tự mang nghĩa “tốt/xấu”

Một ô đậm ở bucket nhanh có thể là tốt và chỉ phản ánh traffic cao. Một ô đậm ở bucket chậm có thể là dấu hiệu xấu. Không dùng cùng một quy tắc đỏ/xanh đơn giản cho mọi bucket mà không xét ngưỡng latency và phần trăm.

## 18. Cách kiểm tra bằng một cửa sổ duy nhất

Trước khi hiển thị hàng trăm cột thời gian, dùng **một thời điểm đánh giá** để kiểm tra schema.

### 18.1. Query snapshot counts

```promql
sum by (le) (
  increase(
    http_request_duration_seconds_bucket{
      environment="prod",
      service="checkout"
    }[5m]
  )
)
```

Đặt query type Instant hoặc kiểm tra giá trị tại một thời điểm bằng Explore phù hợp.

### 18.2. Kiểm tra bằng Table

Sắp theo numeric upper bound (chú ý `+Inf`). Ghi:

| le | Cumulative | Khoảng riêng |
| --- | ---: | ---: |
| 0.1 | 40 | 40 |
| 0.3 | 75 | 35 |
| 1 | 95 | 20 |
| +Inf | 100 | 5 |

Nếu query thực cho các con số khác, tính bằng số thực **của môi trường**, không áp bảng giả định vào hệ thống.

### 18.3. So với total count

```promql
sum(
  increase(
    http_request_duration_seconds_count{
      environment="prod",
      service="checkout"
    }[5m]
  )
)
```

Hai kết quả nên khớp theo cùng metrics/labels/time range trong giới hạn sai số tính toán. Nếu không, tìm nguyên nhân trước khi cấu hình Heatmap.

### 18.4. Sau đó mới mở Range query

Dùng Range query với time range 1 giờ, step được ghi nhận. Thử cấu hình Heatmap theo **pre-bucketed** và kiểm chứng một ô bất kỳ, không chỉ nhìn dải màu.

## 19. Bẫy bucket có ranh giới không liên tiếp hoặc bị thiếu

### 19.1. Thiếu một bucket trung gian

Dữ liệu có `0.1, 1, +Inf` nhưng mong có interval `0.1–0.3s`. Không thể tính số thực nằm trong `(0.1,0.3]` vì **ranh giới 0.3 không được đo**.

Một transform có thể tạo nhãn “0.3” giả nhưng không khôi phục số mẫu đã mất. Cần sửa instrumentation/buckets hoặc chấp nhận dải rộng hơn.

### 19.2. Missing `+Inf`

Với classic histogram hợp lệ, `+Inf` giúp xác nhận tổng. Nếu bị lọc:

```promql
http_request_duration_seconds_bucket{le!="\+Inf"}
```

(trong ví dụ này dấu escape regex/selector có thể không cần thiết cho label equality, và cú pháp query cần kiểm tra), thì kết quả không còn tổng; không thể suy phần đuôi trên bucket hữu hạn lớn nhất nếu không có `_count`.

**Nên dùng** selector đơn giản và lọc bucket chỉ khi cần, giữ `+Inf` cho việc kiểm chứng totals.

### 19.3. Bucket count âm sau phép trừ

Với cùng histogram thực, cùng timestamp và cửa sổ, cumulative counts phải không giảm theo le. Nếu một interval count âm lớn, đó là tín hiệu của lỗi cấu trúc/aggregation. Không chỉ ép âm thành 0 để Heatmap “hết lỗi”.

### 19.4. Cẩn thận nhãn dạng string

Giá trị `le` có thể là các chuỗi `"0.1"`, `"1"`, `"10"`, `"+Inf"`. Sort alphabet sẽ cho thứ tự khác sort numeric. Khi chuyển thành table để kiểm tra, phải sort theo **numeric boundaries** và xử lý +Inf như cận lớn nhất.

## 20. Bẫy cardinality và hiệu năng

Classic histogram có một series cho **mỗi bucket và tổ hợp nhãn**.

Giả sử:

- 12 bucket boundaries (kể cả +Inf).
- 20 services.
- 40 instances/service.
- 5 routes/instance.
- 3 HTTP status classes.

Số chuỗi bucket lý thuyết có thể tới:

\[
12\times20\times40\times5\times3=144{,}000
\]

Đây là ước tính tích các chiều khi mọi tổ hợp có dữ liệu, không phải số thực đã đo. Chưa kể `_sum` và `_count`.

### 20.1. Giảm cardinality ở đúng chỗ

- Chỉ giữ labels có ích cho SLO và điều tra.
- Không đưa `trace_id`/`request_id` vào histogram labels.
- Chọn bucket boundaries phù hợp với điểm quyết định thay vì cực nhiều buckets.
- Aggregate instances khi cần một phân bố cấp service.
- Dùng query filters/time range phù hợp.
- Xem dashboard có nhiều Heatmaps lặp có tải quá nhiều data không.

### 20.2. Không dùng Limit sau query để coi là đã tối ưu

Nếu Grafana query trả hàng chục nghìn series, một Limit transformation ở client có thể giảm số rows trình bày nhưng **không nhất thiết giảm chi phí phía Prometheus/network**. Tối ưu bằng labels/aggregation ở query trước.

### 20.3. Heatmap nhiều ô không đồng nghĩa nhiều thông tin

Một Heatmap 200×100 cells có 20.000 ô. Nếu phần lớn không có quan sát, màu sắc khó đọc và browser tốn công; ít buckets/time bins có nghĩa hơn đôi khi chính xác hơn về trực quan.

## 21. Kịch bản A — Dựng heatmap từ classic histogram

**Mục tiêu:** có biểu đồ thời gian × latency bins từ dữ liệu Prometheus prebucketed, với interval counts/rates đúng.

### Bước 1 — Xác minh histogram family

Trong Explore, xác nhận có:

```text
http_request_duration_seconds_bucket{le="..."}
http_request_duration_seconds_sum
http_request_duration_seconds_count
```

Với dashboard thật, thay bằng metric family có sẵn, kiểm tra label `environment`/`service` và unit seconds.

### Bước 2 — Truy vấn buckets

```promql
sum by (le) (
  rate(
    http_request_duration_seconds_bucket{
      environment="prod",
      service="checkout"
    }[$__rate_interval]
  )
)
```

Chọn **Range query**. Trong Prometheus query editor, kiểm tra tùy chọn **Format** và cơ chế xử lý bucket của data source/Grafana version.

### Bước 3 — Chọn visualization và data format

Chọn **Heatmap**. Cấu hình theo trường hợp dữ liệu đã là **pre-bucketed**; chỉ bật các cơ chế tự tính bins từ raw samples khi input đúng loại. Nếu data source hỗ trợ `Format = Heatmap` cho Prometheus classic buckets, thử và so raw output.

### Bước 4 — Đặt trục/đơn vị

- Y-axis: latency seconds.
- X-axis: time.
- Color: bucket rate hoặc interval count, ghi rõ cách đã biến đổi.
- Panel title: `Checkout latency distribution — rate per bucket` hoặc `Count per 5m bucket` tùy query thực.
- Description: nguồn classic histogram, `le`, cửa sổ và cách chuyển cumulative.

### Bước 5 — Kiểm tra một cột

Chọn một timestamp. So các interval values trong tooltip/inspection với phép trừ cumulative buckets tại timestamp đó. Tổng phải khớp `+Inf`/`_count` tương ứng.

### Bước 6 — Kiểm tra khi zoom

Đổi time range 30 phút → 6 giờ; xem step/window và màu thay đổi thế nào. Không cộng rate cells thành request counts.

### Bước 7 — Save/reload

Lưu panel, tải lại và mở Explore cùng time range để xác minh dữ liệu không bị thay khi render.

**Tiêu chí đạt:** người học chỉ được **một ô Heatmap** cho ra đúng interval rate/count theo query, chỉ được bucket boundaries và unit, không nhầm cumulative values.

## 22. Kịch bản B — Histogram panel từ mẫu latency thô

**Mục tiêu:** dùng Histogram panel đúng với raw observations và phân biệt với classic histogram.

### Bước 1 — Chuẩn bị dataset

Trong môi trường được phép, tạo một nguồn query trả mỗi request một numeric value, ví dụ:

```text
latency_seconds
0.04
0.06
0.08
0.14
0.25
0.41
1.20
```

Nguồn có thể là bảng SQL lab hoặc dataset test do giáo viên cung cấp. Không dùng số `_bucket` cumulative thay thế các sample values.

### Bước 2 — Tạo Histogram visualization

Chọn numeric field `latency_seconds`. Thử các tùy chọn bucket size/bucket count/offset hiện có trong bản Grafana được dùng.

### Bước 3 — Đọc biểu đồ

Ghi rõ:

- Mỗi sample là một **giá trị latency request**.
- Mỗi bar biểu diễn số samples nằm trong interval của bin tương ứng.
- Tổng bar counts tương ứng số observations được đưa vào panel nếu không có lọc/bỏ null đặc biệt.
- Các bins và cách xử lý edge boundaries phải kiểm tra ở UI thực.

### Bước 4 — Thử với đầu vào sai

Trong bản sao panel, thay đầu vào bằng bốn số cumulative `40,75,95,100` và quan sát Histogram panel phân phối **bốn con số**. Giải thích vì sao đây không phải 100 requests chia theo latency.

### Bước 5 — Tính đại diện

Nếu raw values lấy từ **traces đã sample**, ghi rõ đây là phân bố của traced samples, không tự đại diện toàn traffic.

**Tiêu chí đạt:** chọn đúng kiểu đầu vào cho Histogram panel và không nhầm sampling distribution với Prometheus histogram instrumented cho mọi request.

## 23. Kịch bản C — Tính buckets bằng tay, so với Heatmap

**Mục tiêu:** chứng minh hiểu cumulative vs interval buckets trước khi tin màu.

### Bước 1 — Cho hai cửa sổ

Cửa sổ A:

| le | Cumulative |
| --- | ---: |
| 0.1 | 40 |
| 0.3 | 75 |
| 1 | 95 |
| +Inf | 100 |

Cửa sổ B:

| le | Cumulative |
| --- | ---: |
| 0.1 | 20 |
| 0.3 | 60 |
| 1 | 88 |
| +Inf | 100 |

### Bước 2 — Tính khoảng riêng

A: `40,35,20,5`.

B: `20,40,28,12`.

Kiểm tra mỗi cửa sổ cộng đúng 100.

### Bước 3 — Đưa vào ma trận

| Bucket | A | B |
| --- | ---: | ---: |
| ≤0.1s | 40 | 20 |
| 0.1–0.3s | 35 | 40 |
| 0.3–1s | 20 | 28 |
| >1s | 5 | 12 |

Nếu Heatmap đã được thiết kế để phản ánh **interval counts**, ô đuôi `>1s` ở B phải thể hiện **12**, không phải cumulative `100`.

### Bước 4 — Giải thích kết luận

Tổng requests giữ nguyên 100, nhưng **đuôi chậm >1s tăng từ 5% lên 12%** trong hai cửa sổ minh họa. Đó là bằng chứng phân bố chậm hơn ở đuôi; chưa đủ để kết luận vì sao.

### Bước 5 — Thử ranh giới khác nhau

Thay B bằng dãy `le=0.2,0.5,1,+Inf`. Trả lời: **không** được cộng bucket cùng chỉ số thứ tự với A hoặc vẽ chung như cùng bins. Cần schema thống nhất/tách nguồn.

**Tiêu chí đạt:** có thể tính số trong mỗi khoảng và nhận ra dữ liệu không thể ghép khi ranh giới khác.

## 24. Kịch bản D — So Heatmap với p95 và volume

**Mục tiêu:** không nhầm một dải sáng của Heatmap với thông báo latency trở nên tệ hơn.

### Bước 1 — Tạo ba panels dùng cùng filter

1. Heatmap latency buckets theo service.
2. p95 latency Time series:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{
        environment="prod",
        service="checkout"
      }[5m]
    )
  )
)
```

3. Traffic/total count:

```promql
sum(
  rate(
    http_request_duration_seconds_count{
      environment="prod",
      service="checkout"
    }[5m]
  )
)
```

### Bước 2 — Dùng cùng time range

Chọn khoảng tuyệt đối có dữ liệu, cùng datasource, time zone và window/step đủ rõ.

### Bước 3 — Đọc hai tình huống

- **Màu mọi buckets cùng tăng; p95 ổn định; traffic tăng:** có thể chỉ là tổng số requests tăng.
- **Bucket chậm tăng tỷ trọng; p95 tăng; traffic tương đối ổn định:** có dấu hiệu phân bố latency chậm hơn.

Nếu data đủ, xác minh bằng tỉ lệ count từng bucket trên tổng; không kết luận chỉ từ hue/color scale.

### Bước 4 — Xem No data

Nếu `_count` gần 0, p95 có thể mất ý nghĩa; tránh map No data thành 0 ms “khỏe”. Ghi số mẫu ở cùng panel.

**Tiêu chí đạt:** người học biết đọc **hình dạng phân bố, quantile và volume** đồng thời.

## 25. Kịch bản E — So sánh hai services có schema khác nhau

**Mục tiêu:** phát hiện query aggregate sai bucket boundaries.

### Bước 1 — Dataset

Checkout:

```text
0.1, 0.3, 1.0, +Inf
```

Payment:

```text
0.2, 0.5, 1.0, +Inf
```

### Bước 2 — Quan sát query gộp

```promql
sum by (le) (
  rate(
    http_request_duration_seconds_bucket{
      service=~"checkout|payment"
    }[5m]
  )
)
```

Ghi rằng các `le` trong kết quả không còn đến từ **cùng tập observations**. Một bucket `le="0.1"` chỉ phản ánh checkout, còn `le="0.2"` chỉ phản ánh payment.

### Bước 3 — Đối chiếu riêng

Tạo hai queries/Heatmaps riêng và đếm ranh giới buckets cho mỗi service. Không so chiều cao các bins như thể boundaries cùng nhau.

### Bước 4 — Lựa chọn sửa

- Chuẩn hóa histogram instrumentation để cả hai sử dụng schema tương thích.
- Hoặc giữ hai Heatmaps riêng, ghi rõ buckets khác nhau.
- Hoặc dùng một phép chuyển/chuẩn hóa tại nguồn đã được kiểm chứng, nêu độ chính xác bị mất nếu có.

**Tiêu chí đạt:** bác bỏ kết luận sai từ query `sum by(le)` khi bucket schemes không tương thích.

## 26. Kịch bản F — Drilldown từ đuôi chậm sang Loki và Tempo

**Mục tiêu:** dùng histogram làm điểm bắt đầu điều tra chứ không biến nó thành bằng chứng nguyên nhân.

### Bước 1 — Xác định dải chậm

Heatmap cho thấy tăng mật độ ở bucket `>1s` sau một mốc deploy.

### Bước 2 — Giữ context

Ghi `service`, `environment`, time range và unit. Nếu panel dùng dashboard variable Multi-value, chọn đúng service.

### Bước 3 — Mở logs

Nếu Loki có JSON logs duration:

```logql
{service="checkout", environment="prod"}
  | json
  | duration_ms > 1000
```

So timestamp, route, status code, deployment version; không ngầm coi các logs được lọc tương ứng toàn bộ bucket count.

### Bước 4 — Tìm traces

Nếu một log có raw `trace_id`, mở Tempo trace bằng data link đã được cấu hình/kiểm thử. Xem spans góp vào request latency.

### Bước 5 — Đưa ra giả thuyết có bằng chứng

Ghi ví dụ “đuôi latency tăng; logs timeout và traces cho thấy downstream payment slow” nếu dữ liệu thật hỗ trợ. Nếu traces không tồn tại vì sampling/retention/quyền, ghi “chưa đủ bằng chứng” thay vì bịa root cause.

**Tiêu chí đạt:** giữ các tín hiệu ở đúng grain và có bằng chứng riêng cho metric/log/trace.

## 27. Chẩn đoán lỗi: cùng một hình nhưng không cùng ý nghĩa

| Triệu chứng | Khả năng nguyên nhân | Kiểm tra/sửa |
| --- | --- | --- |
| Histogram panel cho số cột lạ với `_bucket` | Đưa cumulative bucket values như raw samples | Chuyển sang pipeline pre-bucketed/Heatmap |
| Heatmap ở `le=+Inf` luôn đậm nhất | Dùng cumulative values như interval counts | Kiểm tra conversion, không trừ hai lần |
| Tổng các interval counts khác `_count` | Sai aggregation/labels/time hoặc thiếu buckets | So cùng filter/cửa sổ và +Inf |
| Bucket cuối không có | `+Inf` bị lọc hoặc exporter sai | Sửa query/instrumentation, xác minh tổng |
| Buckets tăng rồi giảm theo `le` | Schemas khác hoặc dữ liệu lỗi | Tách services, kiểm tra cumulative monotonicity |
| p95 không có dữ liệu | Thiếu `le`/count, query sai hoặc ít samples | Giữ `le` classic và kiểm tra Count |
| p95 âm hoặc vô lý | Semantics/units/buckets không chuẩn | Kiểm tra metric family và schema |
| Heatmap trông chậm hơn khi traffic tăng | Dùng count colors, không phân biệt tỷ trọng | Xem percent/volume/p95 |
| Thay time range màu đổi mạnh | `$__rate_interval`/step thay hoặc resolution khác | Ghi time window, test fixed interval |
| Một dịch vụ “nhanh” do lẫn `/health` | Population bị route nhanh chi phối | Lọc route nghiệp vụ |
| Hai services vẽ chung nhưng không rõ label | Aggregate bỏ service hoặc renderer gộp | Filter một service/Heatmap |
| Bucket Y-axis bị trộn s với ms | Exporter/query unit khác | Chuẩn hóa units tại instrumentation |
| Sort le ra 0.1, 1, 10, 2 | Sort string | Sort upper bounds numeric |
| Histogram input toàn 1–5 không giống latency | Input là rate/count/p95 theo thời gian | Inspect field values/ngữ nghĩa |
| Heatmap thiếu một time column | Missing series, No data hoặc step lệch | Inspect từng bucket series/time |
| No data bị tô như 0 requests | Null được map/biến đổi thành 0 không có cơ sở | Phân biệt No data, count 0 và errors |
| Áp `increase[5m]` mỗi phút rồi cộng cột | Cửa sổ chồng lấn | Không cộng counts chồng lấn |
| Giá trị âm do tự lấy delta counter | Counter reset | Dùng rate/increase trước aggregation |
| Native histogram không vẽ được Heatmap | Plugin/data format chưa hỗ trợ | Kiểm tra version, dùng queries p95/count hoặc format được hỗ trợ |
| Heatmap quá chậm | Quá nhiều `le`×labels×time bins | Giảm cardinailty, lọc/aggregate trước |
| Màu bão hòa, không thấy tail | Scale bị vùng count lớn chi phối | Đổi color scale có giải thích, xem percent |
| Tooltip nhãn khoảng sai | Dùng le như interval count | Kiểm tra cận/trừ cumulative và display |
| Threshold p95 bị nhầm bucket boundary | Threshold theo Y không phải count | Giữ bảng chú giải/units |
| Link từ Heatmap mở trace bất kỳ | Histogram không có trace_id | Drilldown bằng Loki/Tempo có ID thật |
| Dashboard lưu xong mất format | Provisioning ghi đè UI hoặc datasource khác | Cập nhật nguồn config và version |
| Alerts hiện tốt nhưng Heatmap sai | Alert có thể dựa query khác | Đối chiếu raw histogram, labels và window |

## 28. Kiểm tra số liệu có ý nghĩa thống kê

### 28.1. Low traffic

Nếu chỉ có 4 requests trong 5 phút, một request chậm tạo 25% bucket tail. Một heatmap có ô đậm ở bucket chậm không đủ để kết luận degradation của cả dịch vụ.

Nên kèm tổng số observations trên mỗi cửa sổ, so với baseline và nêu độ không chắc chắn khi mẫu thấp.

### 28.2. Sampling khác nhau giữa metrics và traces

Classic histogram thường phản ánh những observations được instrumentation ghi tại source; Tempo traces có thể được sample. Không lấy 20 traces slow và suy 20 request slow trong histogram nếu sampling khác nhau.

### 28.3. Mốc thời gian và clock skew

Một histogram rate window phản ánh nhiều observations trong 5 phút, còn một trace/log có timestamp cụ thể. Nếu thấy log “sau heatmap spike 30 giây”, cần xét evaluation timestamp, rate window, scrape delays và clock skew. Không so từng giây như thể dữ liệu có cùng thời gian sinh.

### 28.4. So bucket fractions khi counts thay đổi

Khi traffic thay đổi, dùng \(p_{i,t}=H_{i,t}/N_t\) để xem phân bố tương đối. Với denominator nhỏ/0, không hiển thị false precision hoặc map thành 0%.

## 29. Bảo mật, phân quyền và dữ liệu quan sát

Heatmap aggregates ít nhạy cảm hơn raw logs nhưng vẫn có thể hé lộ lưu lượng, patterns người dùng, tên route/tenant và thời điểm sự cố.

- Không giả định dashboard variable `environment=prod` là ACL. Người dùng có thể sửa query/URL; backend/data source quyết định quyền.
- Không đưa `user_id`/`trace_id` vào Prometheus histogram labels để link request cụ thể; cardinality và rủi ro thông tin rất cao.
- Không xuất log payload/trace attributes nhạy cảm vào tooltip của một dashboard chia sẻ.
- Data links mở Loki/Tempo phải tôn trọng permissions/tenant ở đích; link tồn tại không bảo đảm quyền.
- Khi render dashboard cho bên ngoài, kiểm tra có đường dẫn tới logs nội bộ hoặc annotations lộ sự kiện không.
- Dùng quota/range limit phù hợp cho queries histogram có cardinality lớn.

Tính đúng của histogram không thay thế quy tắc bảo mật data source.

## 30. Provisioning và kiểm thử sau thay đổi metric schema

Một dashboard Grafana có thể được quản lý bằng **provisioning** qua JSON/nguồn version-control. Khi exporter thay buckets hoặc đổi metric family, Heatmap có thể sai dù panel JSON không đổi.

### 30.1. Những thông tin nên ghi trong panel description/runbook

| Trường | Nội dung cần ghi |
| --- | --- |
| Metric family | `http_request_duration_seconds` hoặc tên thực |
| Histogram kind | Classic cumulative buckets hay native |
| Unit | seconds, milliseconds, bytes... |
| Bucket boundaries | Danh sách `le` hoặc schema/native resolution |
| Query | rate/increase, filters/aggregation |
| Window/step | Fixed `[5m]` hoặc `$__rate_interval`, step |
| Display | Histogram raw samples hay Heatmap pre-bucketed |
| Color | observations/s, count/window hay percent |
| Population | Service/route/status/environment được include |
| Missing data | Null/No data/0 và yêu cầu denominator |
| Links | Logs/traces query và dữ liệu cần để drilldown |
| Owner | Team phụ trách metric/exporter/Grafana panel |

### 30.2. Quy trình thay buckets

1. Đánh giá lý do đổi bucket schema và liên quan SLO.
2. Triển khai instrumentation staging với những ranh giới mới.
3. Kiểm tra `_bucket, _sum, _count` hoặc native histogram support.
4. So histogram cũ/mới trong thời gian chuyển tiếp; **không gộp schema cũ và mới vô điều kiện**.
5. Kiểm tra `sum by(le)`, `histogram_quantile` và Heatmap.
6. Cập nhật dashboard JSON/queries/description.
7. Kiểm thử unit, color, labels và time range.
8. Triển khai qua provisioning, Save/reload và đối chiếu Explore.
9. Theo dõi cardinality và chi phí trước/sau đổi.
10. Có phương án rollback dashboard/metric nếu không tương thích.

### 30.3. Lỗi khi deploy hai versions có bucket schemas khác nhau

Trong rollout canary, các pods cũ và mới có thể cùng metric name nhưng bucket boundaries khác. Khi `sum by(le)` gộp cả hai versions, có thể sinh phân bố giả. Nên giữ schema ổn định trong rollout hoặc phân tách theo version/migration plan; xác minh trước khi dùng quantiles làm alert.

## 31. Checklist phát hành Histogram/Heatmap đáng tin

1. **Câu hỏi:** muốn phân bố toàn khoảng hay thay đổi theo thời gian?
2. **Visual:** chọn Histogram cho raw values hay Heatmap cho time×buckets?
3. **Nguồn:** Prometheus classic, native hay raw samples có đúng format?
4. **Histogram family:** `_bucket/_count/_sum` khớp tên metric?
5. **Unit:** seconds hay milliseconds, không trộn?
6. **Cumulative:** biết `le` tích lũy và `+Inf` là tổng?
7. **Conversion:** đã làm rõ bước chuyển sang interval counts và tránh trừ hai lần?
8. **Boundaries:** cùng `le` giữa instances/services muốn gộp?
9. **Population:** filters của count, buckets và p95 giống nhau?
10. **Counter reset:** dùng rate/increase trên từng series trước sum?
11. **Window:** 5m hay `$__rate_interval`, có ghi rõ?
12. **Step:** time resolution có phù hợp, các cửa sổ chồng lấn không?
13. **Time:** cùng time range/timezone khi so panels?
14. **Labels:** còn service/route/environment theo đúng câu hỏi?
15. **Cardinality:** histogram quá nhiều le/route/instance?
16. **Missing:** phân biệt 0, null, No data và query errors?
17. **Total:** sum interval counts khớp +Inf/_count?
18. **Monotonic:** cumulative buckets không giảm theo le?
19. **p95:** tính đúng với `by(le)` classic hoặc native vector?
20. **Sample size:** có hiển thị count/traffic để đánh giá độ tin cậy?
21. **Color:** legend nêu count, requests/s hay percent?
22. **Scale:** có kiểm tra bão hòa/đuôi?
23. **Tooltip:** hiển thị đúng interval boundaries/value?
24. **Comparison:** không so các histogram với bins khác nhau như thể tương đương?
25. **Heatmap vs logs:** không gọi log sample distribution là traffic toàn bộ?
26. **Tempo:** trace ID không tự xuất hiện từ bucket summary?
27. **Rights:** labels/queries/data links tôn trọng tenant và quyền?
28. **Performance:** Inspect render/query và chi phí cardinality?
29. **Version:** đúng Grafana/Prometheus plugin support?
30. **Provisioning:** Save/reload và deploy lại không mất cấu hình?
31. **Schema migration:** có kiểm tra canary phiên bản cũ/mới?
32. **QA:** thử một window 4 buckets có số đã biết để kiểm chứng?

## 32. Câu hỏi tự kiểm tra

**Câu 1.** Trong classic histogram, `le="0.3"` có 75 observations và `le="0.1"` có 40. Khoảng `(0.1,0.3]` có bao nhiêu?

*Đáp án:* \(75-40=35\).

**Câu 2.** Tại cùng timestamp, `le=0.1,0.3,1,+Inf` lần lượt là 40,75,95,100. Có bao nhiêu requests tổng cộng?

*Đáp án:* 100, không phải 310; `+Inf` đại diện total.

**Câu 3.** `sum(rate(_bucket[5m]))` trả count requests trong 5 phút hay tốc độ/s?

*Đáp án:* Tốc độ observations/s theo bucket tích lũy, nếu chưa được chuyển đổi.

**Câu 4.** Vì sao không đưa trực tiếp bốn giá trị cumulative vào Histogram visualization như raw samples?

*Đáp án:* Panel sẽ phân bins của bốn số cumulative/rate, không phân bố của từng request latency.

**Câu 5.** Hai services dùng buckets `0.1/0.3/1/+Inf` và `0.2/0.5/1/+Inf`. Có được dùng `sum by(le)` rồi xem như một histogram chung?

*Đáp án:* Không. Các le khác nhau chỉ bao phủ các tập service khác nhau, làm mất cumulative semantics của quần thể chung.

**Câu 6.** Query classic p95 phải giữ nhãn nào?

*Đáp án:* Nhãn `le` trong `sum by(le,...)` trước `histogram_quantile`.

**Câu 7.** Native histogram có luôn có các float series `*_bucket{le=...}` không?

*Đáp án:* Không. Native histogram samples lưu thông tin phân bố theo cấu trúc histogram riêng và cần PromQL/plugin support tương thích.

**Câu 8.** Nếu Heatmap dùng counts, cửa sổ traffic tăng gấp 10 lần và tất cả cells đậm hơn, có chắc latency chậm hơn?

*Đáp án:* Không. Phải xét phần trăm mỗi bucket/p95 và tổng traffic.

**Câu 9.** Có thể cộng các cột `increase(_bucket[5m])` được đánh giá mỗi phút để có tổng request cả giờ không?

*Đáp án:* Không. Cửa sổ chồng lấn, các requests có thể bị đếm lại nhiều lần.

**Câu 10.** Histogram có bucket đuôi `>1s` bằng 12. Có thể từ đó mở đúng 12 traces trong Tempo không?

*Đáp án:* Không. Histogram không lưu trace IDs và tracing có thể sampling/retention khác.

**Câu 11.** Một exporter đổi bucket schema giữa canary rollout. Nguy cơ lớn nhất khi aggregate là gì?

*Đáp án:* Gộp cumulative buckets không tương thích khiến phân bố và p95 có thể sai; phải kiểm tra/migrate schema.

**Câu 12.** Tại sao cần `_count` hoặc `+Inf` khi kiểm tra Heatmap?

*Đáp án:* Để kiểm tra tổng observations, so interval counts và phát hiện thiếu/nhân bucket.

## 33. Tài liệu tham khảo và điểm cần đối chiếu theo phiên bản

Các hướng dẫn dùng cấu trúc dữ liệu chuẩn Prometheus và khả năng trực quan hóa của Grafana. Giao diện **Format = Heatmap**, Heatmap data format, transformations, native histogram support và tên tùy chọn có thể thay đổi theo Grafana/data source/plugin version.

- [Grafana — Histogram visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/histogram/): tính các bins từ numerical values, trục và cấu hình bucket.
- [Grafana — Heatmap visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/heatmap/): Heatmap buckets, options, color display và data formats.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): Format, Range/Instant query, `$__rate_interval` và datasource.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): semantics bucket cumulative, `histogram_quantile` và cách tính rate/count.
- [Prometheus — Native histograms specification](https://prometheus.io/docs/specs/native_histograms/): cấu trúc native histogram samples, schema, sự khác biệt với classic buckets.
- [Prometheus — Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_quantile`, `histogram_count`, `histogram_sum` và các quy tắc PromQL.

Đây là **đường dẫn tài liệu để đối chiếu tại môi trường thật**; các tên metrics, labels và số liệu trong bài chỉ là bộ dữ liệu huấn luyện. Không coi ví dụ là biểu đồ/metric đã tồn tại trong hệ thống production.

## 34. Tổng kết

Một histogram đáng tin phải có **cấu trúc bucket tương ứng với dữ liệu mà nó đại diện**. **Grafana Histogram panel** thường bin các giá trị quan sát thô. **Prometheus classic histogram** xuất counters tích lũy theo `le`; muốn biết tần suất riêng từng khoảng phải lấy **hiệu của các cumulative buckets kề nhau**, hoặc sử dụng đường chuyển đổi pre-bucketed đã được Grafana data source/visualization hỗ trợ và xác minh. **Heatmap** bổ sung trục thời gian để thấy phân bố thay đổi theo nhiều cửa sổ.

Không gộp bucket boundaries khác nhau, không cộng các counter tích lũy như những nhóm rời, không gọi rate/s là count và không coi p95 là toàn bộ phân bố. Cần giữ **đúng unit, nhãn, cửa sổ, step, total count và schema**; kiểm chứng một thời điểm bằng Table/Explore trước khi tin màu Heatmap.

Khi kết hợp Heatmap với **p95, request volume, Loki logs và Tempo traces**, người trực có thể nhận ra xu hướng phân bố, đánh giá mức độ tin cậy và tìm bằng chứng liên quan. Mục tiêu của dashboard Grafana không chỉ là tạo hình histogram đẹp, mà là **mỗi bucket đọc được đúng nghĩa, mỗi ô màu có số đo kiểm chứng được và những kết luận điều tra không vượt quá dữ liệu hiện có**.
