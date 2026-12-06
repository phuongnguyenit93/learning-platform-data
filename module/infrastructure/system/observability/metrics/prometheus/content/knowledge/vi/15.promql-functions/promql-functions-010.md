# Các hàm giới hạn, làm tròn hoặc dự báo và điều kiện áp dụng

## 1. Vì sao cần giới hạn, làm tròn và dự báo trong PromQL?

Trong chương **Hàm PromQL** của module **OBSERVABILITY_METRICS_PROMETHEUS**, người vận hành thường cần chuyển dữ liệu thô thành một tín hiệu dễ ra quyết định: giữ một tỷ lệ hiển thị trong khoảng hợp lệ, làm tròn số lượng tài nguyên cần cấp hoặc ước lượng thời điểm dung lượng đĩa cạn theo xu hướng. Prometheus có các nhóm hàm phục vụ chính những việc đó:

- **Giới hạn giá trị**: `clamp(v, min, max)`, `clamp_min(v, min)` và `clamp_max(v, max)`.
- **Làm tròn**: `ceil(v)`, `floor(v)` và `round(v, to_nearest)`.
- **Dự báo xu hướng tuyến tính**: `predict_linear(v[W], t)`; `deriv(v[W])` giúp quan sát độ dốc đang được mô hình hóa.
- **Làm mượt dữ liệu có xu hướng**: `double_exponential_smoothing(v[W], sf, tf)` trong các phiên bản hỗ trợ, hiện là **hàm thử nghiệm** cần bật feature flag.

Các hàm đều được áp dụng **sau khi** metric đã qua pipeline discovery, scrape, relabeling và TSDB. Chúng không điều khiển exporter, không sửa series được lưu trong TSDB và không biến dự đoán thành một sự kiện đã xảy ra.

Ví dụ dễ nhớ:

```promql
# Giữ tỷ lệ trong [0, 1] cho một biểu đồ đã được kiểm chứng.
clamp(demo_cpu_ratio{job="demo-functions"}, 0, 1)
```

```promql
# Số tài nguyên nguyên tối thiểu cho một kết quả capacity ở dạng số thực.
ceil(demo_desired_replicas{job="demo-functions"})
```

```promql
# Dự báo còn bao nhiêu byte sau 1 giờ, theo xu hướng 30 phút qua.
predict_linear(demo_free_bytes{job="demo-functions"}[30m], 3600)
```

Ba câu lệnh trên trông ngắn nhưng chỉ đúng khi bạn biết **đơn vị**, **kiểu metric**, **bộ nhãn**, **chất lượng mẫu**, **giới hạn hợp lệ**, và **mức độ tin cậy của dự báo**.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt clamp với kiểm tra điều kiện `>`/`<` và hiểu clamp không loại bỏ sai số gốc.
2. Dùng `ceil`, `floor`, `round` trên Gauge và các giá trị derived một cách có ý nghĩa nghiệp vụ.
3. Tính dự báo `predict_linear` trên **Gauge** có đủ mẫu, đúng đơn vị giây và horizon.
4. Biết khi nào `deriv` hữu ích, khi nào `rate` mới đúng cho Counter và vì sao không nên forecast Counter tích lũy.
5. Hiểu no-data, NaN, Infinity, native histograms, label matching, cảnh báo và quy tắc làm tròn ở biên.
6. Dựng lab Docker Compose có một exporter tự tạo, Prometheus và các truy vấn có thể kiểm tra.
7. Thiết kế recording/alerting rules, dashboard Grafana và runbook sử dụng các hàm này có trách nhiệm.

## 2. Xác định kiểu đầu vào và đầu ra trước khi viết query

PromQL phân biệt **scalar**, **instant vector**, **range vector** và **histogram samples**. Hầu hết các hàm giới hạn và làm tròn nhận **instant vector chứa float samples**, còn `predict_linear` nhận **range vector của Gauge có float samples** cộng với một scalar biểu diễn thời gian dự báo.

| Hàm | Đối số chính | Kết quả | Mục đích |
| --- | --- | --- | --- |
| `clamp(v, min, max)` | Instant vector; hai giới hạn scalar | Instant vector float đã kẹp giá trị | Giữ trong khoảng |
| `clamp_min(v, min)` | Instant vector; giới hạn dưới scalar | Instant vector float | Không nhỏ hơn ngưỡng |
| `clamp_max(v, max)` | Instant vector; giới hạn trên scalar | Instant vector float | Không lớn hơn ngưỡng |
| `ceil(v)` | Instant vector | Instant vector float biểu diễn số nguyên | Làm tròn lên |
| `floor(v)` | Instant vector | Instant vector float biểu diễn số nguyên | Làm tròn xuống |
| `round(v, to_nearest)` | Instant vector; bước làm tròn scalar tùy chọn | Instant vector float | Đến bội gần nhất |
| `deriv(v[W])` | Range vector của Gauge | Instant vector float, độ dốc mỗi giây | Đo xu hướng tuyến tính |
| `predict_linear(v[W], t)` | Range vector của Gauge; horizon scalar giây | Instant vector float, giá trị ước tính tại tương lai | Dự báo theo hồi quy tuyến tính |
| `double_exponential_smoothing(v[W], sf, tf)` | Range vector Gauge; hai scalar 0–1 | Giá trị được làm mượt của mỗi series | Làm mượt mức và xu hướng; thử nghiệm |

**Đơn vị không được PromQL tự bảo vệ.** Một metric `node_filesystem_avail_bytes` có đơn vị byte, còn `container_cpu_usage_seconds_total` là Counter tích lũy giây CPU. Sau `rate(Counter[5m])` đơn vị trở thành giây CPU/giây đồng hồ (cores); nhưng `predict_linear` trên Counter gốc không phải cách dự báo mức CPU dùng.

### Nhãn có giữ lại không?

Các hàm theo từng series thường giữ **các nhãn định danh phù hợp của đầu vào**, không tự biến một metric theo instance thành tổng toàn service. Ví dụ:

```promql
clamp_min(node_filesystem_avail_bytes{mountpoint="/data"}, 0)
```

vẫn trả các series theo các tổ hợp nhãn của `node_filesystem_avail_bytes` (ngoại trừ những điều chỉnh tên metric có thể xảy ra trong quá trình đánh giá PromQL). Nếu muốn gộp nhiều thiết bị, phải viết aggregation `sum by(...)` có chủ đích và kiểm chứng rằng các series không bị đếm trùng.

### Chú ý native histograms

Tài liệu Prometheus hiện hành nêu rằng các hàm `clamp`, `clamp_min`, `clamp_max`, `ceil`, `floor`, `round` **bỏ qua histogram samples** trong đầu vào. `predict_linear` và `deriv` chỉ xử lý **float samples**; series có toàn histogram bị bỏ, series lẫn float/histogram chỉ dùng float và có thể có annotation mức thông tin. Vì vậy, nhận vector rỗng không nhất thiết là lỗi cú pháp.

Khi đo latency bằng **classic histogram**, nên dùng `histogram_quantile` trên các `_bucket` đã được `rate`. Với **native histogram**, dùng các hàm native-histogram tương ứng trước, rồi mới áp dụng clamp/round **lên kết quả scalar float** nếu cần biểu diễn. Không kẹp trực tiếp một native histogram và mong phân bố trong nó được xử lý.

## 3. `clamp`: giữ một số trong khoảng định trước

Cú pháp:

```promql
clamp(v, min, max)
```

Với một giá trị float `x` và giới hạn hợp lệ `min ≤ max`, hàm cho:

\[
\operatorname{clamp}(x,a,b)=
\begin{cases}
a & x<a\\
x & a\le x\le b\\
b & x>b
\end{cases}
\]

| Giá trị ban đầu | `clamp(x, 0, 1)` | Diễn giải |
| ---: | ---: | --- |
| -0,25 | 0 | Dưới giới hạn |
| 0 | 0 | Bằng ngưỡng dưới |
| 0,37 | 0,37 | Nằm trong khoảng, giữ nguyên |
| 1 | 1 | Bằng ngưỡng trên |
| 1,18 | 1 | Vượt giới hạn |

**Lưu ý quan trọng:** clamp chỉ thay **giá trị kết quả truy vấn**, không sửa dữ liệu gốc. Khi một tỷ lệ đáng lẽ ≤ 1 nhưng thực tế bằng 1,18, phép kẹp trả 1 và làm mất tín hiệu nguồn có vấn đề nếu người vận hành chỉ xem query đã kẹp.

### Ba tình huống clamp hữu ích

**A. Trình bày tỷ lệ trên panel:** sau khi đã có kiểm tra riêng cho tỷ lệ vượt giới hạn:

```promql
clamp(
  demo_cpu_ratio{job="demo-functions"},
  0,
  1
)
```

**B. Tránh số âm trên một biểu đồ dung lượng được mô hình hóa:** dự báo có thể đi qua mốc 0; panel có thể hiển thị `clamp_min(predicted_bytes, 0)` nhưng **alert phải dùng dự báo chưa kẹp** để còn thấy nguy cơ vượt giới hạn.

**C. Chuẩn hóa điểm hiển thị có hợp đồng phạm vi:** với một Gauge điểm chất lượng được định nghĩa trong `[0,100]`, clamp giúp panel không đi ra khỏi thang màu. Song nguồn phát 150 vẫn là vi phạm metric contract và cần alert/điều tra riêng.

### Trường hợp đặc biệt

- Nếu `min > max`, `clamp` **trả vector rỗng**, không tự đảo hai ngưỡng.
- Nếu một trong hai ngưỡng là `NaN`, float output trở thành `NaN` theo semantics của hàm.
- Với `min=-Inf` và `max=+Inf`, các float samples không bị thay đổi.
- Histogram samples bị bỏ qua; **No data** trong tình huống này không chứng minh metric không được scrape.

**Đừng coi `clamp(v, 100, 0)` là cách hỏi “v có vượt 100?”** Nó trả rỗng do ngưỡng ngược. Muốn kiểm tra vượt ngưỡng, dùng phép so sánh:

```promql
demo_cpu_ratio{job="demo-functions"} > 1
```

Phép so sánh lọc ra các series thỏa điều kiện, khác cơ chế clamp thay giá trị.

## 4. `clamp_min` và `clamp_max`: giới hạn một phía

### `clamp_min(v, min)`

`clamp_min` giữ nguyên mọi float sample ≥ ngưỡng và nâng các giá trị thấp hơn lên đúng ngưỡng:

```promql
clamp_min(demo_signed_offset{job="demo-functions"}, 0)
```

Nếu raw Gauge là `-2.6`, kết quả bằng `0`. Điều này chỉ thích hợp khi bạn **cố ý tạo một biểu diễn không âm**. Nó không có nghĩa offset thực tế đã thành 0.

### `clamp_max(v, max)`

`clamp_max` giữ nguyên mọi float sample ≤ ngưỡng và giảm những giá trị vượt ngưỡng:

```promql
clamp_max(demo_cpu_ratio{job="demo-functions"}, 1)
```

Nếu raw Gauge là `1.12`, kết quả bằng `1`. **Cảnh báo vượt 100% phải xem raw metric**:

```promql
demo_cpu_ratio{job="demo-functions"} > 1
```

### Phân biệt clamp với loại bỏ series

| Câu hỏi | Biểu thức | Kết quả |
| --- | --- | --- |
| Tôi muốn hiển thị giá trị cao nhất bằng 1? | `clamp_max(v, 1)` | Series vẫn có, giá trị bị đổi |
| Tôi muốn tìm những series vượt 1? | `v > 1` | Chỉ giữ series thỏa điều kiện, giá trị gốc |
| Tôi muốn boolean 0/1 cho mỗi series? | `v > bool 1` | Giữ kết quả matching ở dạng 0/1 theo semantics so sánh |
| Tôi muốn loại dữ liệu sai khỏi ingestion? | Validation/instrumentation/`metric_relabel_configs` | Thay pipeline dữ liệu; clamp không làm việc này |

Với `bool`, series **không tồn tại** vẫn không tự xuất hiện dưới dạng 0. Điều này đặc biệt quan trọng khi dùng clamp hoặc biểu thức boolean trong alerting: **vector rỗng không phải giá trị bằng 0**.

### Không tự “chữa” dữ liệu bằng clamp

Một lỗi instrumentation khiến `available_memory_bytes` có giá trị -500 MB không nên chỉ bị che bởi `clamp_min(...,0)` rồi báo bộ nhớ cạn. Cần xác minh đơn vị, nguồn thời gian, phép trừ, overflow và provider. Tương tự, một tỷ lệ CPU có thể hợp lệ vượt 1 khi **đơn vị là số cores** chứ không phải fraction; clamp vào 1 sẽ sai ngữ nghĩa ngay từ đầu.

## 5. `ceil`: làm tròn lên và ý nghĩa khi cấp tài nguyên

Cú pháp:

```promql
ceil(v)
```

`ceil` trả **số nguyên nhỏ nhất lớn hơn hoặc bằng giá trị ban đầu**. Kết quả được biểu diễn dưới dạng float trong PromQL, dù có giá trị nguyên.

| Giá trị | `ceil` |
| ---: | ---: |
| 2,01 | 3 |
| 2,00 | 2 |
| 0,01 | 1 |
| -2,60 | -2 |
| -2,00 | -2 |

### Khi nào dùng `ceil` hợp lý?

Nếu công thức capacity đã xác nhận cần **2,2 đơn vị worker** và mỗi worker là đơn vị không thể chia nhỏ, làm tròn lên cho ra **3 workers**:

```promql
ceil(demo_desired_replicas{job="demo-functions"})
```

Trong production, phải tính từ **nhu cầu có căn cứ**, ví dụ tổng tải được phép mỗi replica. Một số làm tròn đẹp không chứng minh cần scale. Autoscaler thường đã có chính sách riêng cho stabilization, minimum replicas, cooldown và resource constraints; không để một recording rule `ceil` điều khiển Kubernetes trực tiếp nếu chưa có controller được kiểm thử.

### Công thức capacity có điều kiện

Giả sử một Gauge `work_queue_pending` mô tả số tác vụ và mỗi worker xử lý an toàn **80 tác vụ** trong đơn vị thời gian/chu kỳ được định nghĩa; một **ước tính**:

```promql
ceil(
  work_queue_pending{job="checkout"} / 80
)
```

Điều kiện: hai đại lượng phải cùng ngữ nghĩa (tổng việc **đang chờ** so với khả năng xử lý **tại một thời điểm**). Nếu “80 tác vụ” thật ra là **80 tác vụ/phút**, phép chia hàng chờ cho throughput còn thiếu **horizon thời gian** nên không trực tiếp cho số worker. Cần lập mô hình queueing đúng đơn vị và kiểm chứng under load.

**Bẫy biên:** `ceil(0.01)=1`. Nếu một hệ thống muốn scale về 0 khi gần không có việc, chiến lược làm tròn đơn thuần có thể bật một worker quá sớm. Cần chọn mục đích: *capacity tối thiểu an toàn* hay *điều khiển autoscale ổn định*.

## 6. `floor`: làm tròn xuống, không được nhầm với giới hạn vật lý

Cú pháp:

```promql
floor(v)
```

`floor` trả **số nguyên lớn nhất nhỏ hơn hoặc bằng giá trị ban đầu**:

| Giá trị | `floor` |
| ---: | ---: |
| 2,99 | 2 |
| 2,00 | 2 |
| 0,99 | 0 |
| -2,60 | -3 |
| -2,00 | -2 |

Ví dụ một dashboard hiển thị số **GiB nguyên hoàn chỉnh** còn trên đĩa:

```promql
floor(
  node_filesystem_avail_bytes{
    job="node",
    mountpoint="/data"
  } / (1024 * 1024 * 1024)
)
```

Nếu còn 2,99 GiB, query hiển thị **2** GiB nguyên. Nhưng đây là **cách hiển thị**, không thể kết luận ổ đĩa chỉ còn đúng 2 GiB; dùng raw bytes cho alerting và capacity forecast.

### `floor` với số âm

`floor(-2.6) = -3`, không phải -2. Nhiều người nhầm floor là “bỏ phần thập phân hướng về 0”; đó là một phép khác. Sự khác biệt này quan trọng với Gauge có giá trị âm như nhiệt độ, độ lệch tốc độ, sai số hoặc dự báo dung lượng vượt qua 0.

### Cân nhắc khi dùng cho SLO

Nếu availability ratio là 0,9996, `floor(ratio*100)` hiển thị 99%, che phần thập phân cần dùng để đánh giá SLO. Ngược lại `ceil(ratio*100)` hiển thị 100%, có thể khiến người dùng nghĩ đạt mục tiêu 100% tuyệt đối. **Không thực hiện quyết định SLO bằng giá trị đã làm tròn.**

## 7. `round`: làm tròn đến bội gần nhất

Cú pháp đầy đủ:

```promql
round(v, to_nearest)
```

Đối số `to_nearest` là scalar tùy chọn, mặc định **1**. Nếu truyền `0.1`, hàm làm tròn đến bội gần nhất của 0,1; nếu truyền `5`, đến bội gần nhất của 5.

```promql
round(demo_signed_offset{job="demo-functions"})
```

```promql
round(demo_signed_offset{job="demo-functions"}, 0.1)
```

```promql
round(demo_desired_replicas{job="demo-functions"}, 0.5)
```

**Theo tài liệu chính thức, điểm nằm đúng giữa hai lựa chọn (tie) được làm tròn lên.** Vì vậy:

| `x` | `round(x)` | `round(x, 0.5)` |
| ---: | ---: | ---: |
| 2,49 | 2 | 2,5 |
| 2,50 | 3 | 2,5 |
| 2,75 | 3 | 3 |
| -1,50 | -1 | -1,5 |
| -1,75 | -2 | -1,5 |

Khi dùng số dấu phẩy động, một giá trị tưởng “chính xác giữa hai bội” có thể khác một chút do biểu diễn floating point. Không dùng `round` như phép định giá hay kế toán có yêu cầu số học thập phân tuyệt đối.

### Bảng so sánh ba hàm trên một số thực

| Đầu vào | `floor` | `round` | `ceil` |
| ---: | ---: | ---: | ---: |
| 2,2 | 2 | 2 | 3 |
| 2,8 | 2 | 3 | 3 |
| -2,2 | -3 | -2 | -2 |
| -2,8 | -3 | -3 | -2 |
| 0,5 | 0 | 1 | 1 |

### Làm tròn để đọc bảng, không làm tròn trước khi tính tỷ số

Một dashboard có thể cần:

```promql
round(
  100 * (
    sum by (service) (rate(http_requests_total{code=~"5.."}[5m]))
    /
    sum by (service) (rate(http_requests_total[5m]))
  ),
  0.1
)
```

Đây là cách **làm tròn tỷ lệ lỗi theo phần trăm** sau khi đã tính rate và tỷ số. Nó còn cần bảo vệ nghiệp vụ trước **mẫu số bằng 0/thiếu** và label matching đúng. Không làm tròn từng `rate` trước rồi mới chia: sai số có thể tích tụ, đặc biệt khi lượng request thấp.

**Khi cảnh báo**, dùng biểu thức tỷ số **chưa làm tròn**. Một error ratio thật 0,0499 không được biến thành 0,05 rồi bất ngờ vượt ngưỡng 5% do làm tròn phục vụ hiển thị.

## 8. Bảng chọn nhanh hàm theo quyết định vận hành

| Bạn muốn biết | Hàm phù hợp | Tránh nhầm |
| --- | --- | --- |
| Giữ panel trong thang [0, 100] | `clamp(v, 0, 100)` | Không dùng để che cảnh báo raw >100 |
| Phát hiện tỷ lệ vượt 100% | `v > 1`, không phải clamp | Còn phải xác nhận metric là fraction |
| Đếm số nguyên tối thiểu phải cấp | `ceil(v)` | Đơn vị capacity và chính sách autoscale |
| Số đơn vị nguyên hoàn chỉnh còn lại | `floor(v)` | Với số âm floor đi về âm vô cực |
| Trình bày một decimal place | `round(v, 0.1)` | Không đặt điều kiện SLO trên số đã làm tròn |
| Đo mức thay đổi Gauge/giây theo hồi quy | `deriv(G[W])` | Không dùng `deriv` thay `rate` cho Counter |
| Dự báo Gauge sau t giây | `predict_linear(G[W], t)` | Dự đoán tuyến tính, không phải bảo đảm |
| Làm mượt Gauge theo level/trend | `double_exponential_smoothing` khi bật experimental | Không có horizon forecast parameter |
| Dự báo ngày cạn đĩa | `predict_linear(avail_bytes[W], horizon) < 0` | Chọn window, filter mount, ổn định xu hướng |
| Xử lý metric vắng mặt | `absent`, kiểm tra `up` và inventory | Clamp không sinh lại missing series |

Hãy giữ một bản query **raw** song song với query hiển thị trong Grafana. Khi panel đã bị clamp/round, người trực có thể khó phân biệt phép đo bất thường với một giá trị hợp lệ chạm trần/sàn.

## 9. `predict_linear`: dự báo tuyến tính từ các mẫu Gauge

Cú pháp:

```promql
predict_linear(v[W], t)
```

Trong đó:

- `v[W]` là một **range vector** chứa dữ liệu lịch sử trong cửa sổ `W`, ví dụ `[6h]`.
- `t` là **scalar số giây tính từ thời điểm đánh giá hiện tại đến mốc muốn dự báo**, ví dụ `4 * 3600` để dự báo **4 giờ tới**.
- Hàm dùng **hồi quy tuyến tính đơn giản** trên các float samples của từng series để ước tính giá trị tại horizon đã chọn.
- Cần **ít nhất hai float samples** phù hợp trong range để tính. Với chỉ một mẫu, không có độ dốc đủ để dự báo.
- Nếu cửa sổ chứa giá trị `+Inf` hoặc `-Inf`, theo tài liệu dự báo có thể thành `NaN`.

**Không mặc định `t=4` nghĩa là 4 giờ.** Đó là **4 giây**. Viết `4*3600` hoặc `14400`.

### Hiểu toán học ở mức đủ dùng

Hàm ước lượng đường thẳng:

\[
\hat y(s)=a+b\,s
\]

với `a` là intercept, `b` là slope mỗi giây và `s` là trục thời gian được xét. Dự báo tương ứng giá trị trên đường thẳng tại một thời điểm **t giây trong tương lai** tính từ lúc đánh giá.

Ví dụ khảo sát dung lượng còn trống:

```text
Thời điểm hiện tại: 12:00
Trước 1 giờ: 70 GiB
Hiện tại:    60 GiB
Xu hướng gần đúng: giảm 10 GiB/giờ

Nếu xu hướng tuyến tính giữ nguyên:
Sau 2 giờ:  khoảng 40 GiB
Sau 6 giờ:  khoảng 0 GiB
```

Trong thực tế, `predict_linear` hồi quy từ **tất cả mẫu** trong cửa sổ, không nhất thiết tính đơn giản từ hai điểm đầu/cuối. Những mẫu outlier, việc cleanup hoặc batch ghi đĩa có thể làm đường fit lệch đáng kể.

### Ví dụ với node_exporter

```promql
predict_linear(
  node_filesystem_avail_bytes{
    job="node",
    mountpoint="/data",
    fstype!~"tmpfs|overlay"
  }[6h],
  4 * 3600
)
```

**Ý nghĩa:** theo trend 6 giờ qua, ước tính **số byte còn sẵn để cấp phát** sau 4 giờ nữa. Không tự đổi byte thành GiB khi đọc giá trị: muốn hiển thị GiB, chia kết quả cho `1024^3` (trong PromQL dùng `1024 * 1024 * 1024`).

```promql
predict_linear(
  node_filesystem_avail_bytes{
    job="node",
    mountpoint="/data",
    fstype!~"tmpfs|overlay"
  }[6h],
  4 * 3600
)
/ (1024 * 1024 * 1024)
```

### Tại sao có thể dự báo số byte âm?

Hồi quy tuyến tính **không biết** dung lượng đĩa thực tế không thể giảm dưới 0 ở nghĩa thông thường. Nếu đường xu hướng cắt trục 0 trước horizon, nó tiếp tục ngoại suy âm. Đó là tín hiệu **có thể hết dung lượng trước mốc**, không phải tuyên bố “ổ đĩa sẽ có -3 GiB vật lý”.

Để **cảnh báo nguy cơ**, giữ nguyên giá trị âm:

```promql
predict_linear(node_filesystem_avail_bytes{
  job="node",mountpoint="/data"
}[6h], 4 * 3600) < 0
```

Để **chỉ hiển thị** mức dung lượng không âm trên một panel, có thể:

```promql
clamp_min(
  predict_linear(node_filesystem_avail_bytes{
    job="node",mountpoint="/data"
  }[6h], 4 * 3600),
  0
)
```

Hai query phục vụ **hai câu hỏi khác nhau**. Nếu dùng bản clamp cho alert `<0`, alert **không bao giờ firing** vì mọi giá trị âm đã bị kẹp thành 0.

## 10. Điều kiện `predict_linear` đáng tin và những tình huống không phù hợp

### Chỉ dùng cho Gauge

Một Gauge như `node_filesystem_avail_bytes` hoặc `work_queue_depth` có thể tăng hoặc giảm. Hồi quy tuyến tính trong một khoảng hợp lý giúp dự báo **mức giá trị**.

Một Counter như `http_requests_total` luôn tăng tích lũy và có thể reset khi process restart. Dùng:

```promql
predict_linear(http_requests_total[6h], 3600)
```

là **không phù hợp**: reset, tốc độ traffic thay đổi và bản chất counter khiến dự báo **giá trị tích lũy** ít hữu ích và dễ sai. Muốn hiểu traffic, thường dùng:

```promql
rate(http_requests_total[5m])
```

hoặc đánh giá xu hướng trên một Gauge/recording metric được định nghĩa từ các rates với mô hình và cửa sổ thích hợp. Không dùng `deriv(Counter[6h])` để thay `rate`.

### Chọn cửa sổ lịch sử dựa trên hiện tượng cần đo

| Cửa sổ | Có thể hữu ích khi | Rủi ro |
| --- | --- | --- |
| `[5m]` | Tín hiệu biến đổi chậm, scrape dày, dự báo rất ngắn | Nhạy noise và outliers |
| `[1h]` | Dung lượng hoặc queue thay đổi theo giờ | Nhạy với một lần cleanup/traffic burst |
| `[6h]` | Mô hình hóa xu hướng tăng trưởng trong ca vận hành | Có thể trộn nhiều chế độ hoạt động |
| `[24h]` | Xu hướng dài hơn, sample đủ | Dễ bị ảnh hưởng chu kỳ ngày/đêm |
| `[7d]` | Quan sát tuần, nếu retention và sample phù hợp | Dữ liệu có nhiều chế độ, seasonality và thay đổi triển khai |

Không có “cửa sổ tốt nhất” cho mọi workload. Cần xác minh slope ổn định, đủ mẫu và không đi qua nhiều đợt restart/rollout hoặc cleanup gây mất ý nghĩa tuyến tính.

### Kịch bản khiến dự báo sai

1. **Thay đổi chế độ tải**: một đợt batch ghi file làm dữ liệu giảm nhanh rồi hết batch, xu hướng sẽ không giữ nguyên trong 4 giờ.
2. **Cleanup/compaction**: dung lượng có thể tăng đột ngột, hồi quy ghép trước/sau cleanup không đại diện cho xu hướng hiện tại.
3. **Seasonality**: lưu lượng theo giờ trong ngày hoặc thứ trong tuần không được mô hình tuyến tính đơn giản phản ánh.
4. **Thay đổi capacity**: mở rộng volume, thêm node hoặc chuyển workload làm intercept/slope thay đổi ngay.
5. **Dữ liệu thiếu và staleness**: nếu metric chỉ có hai điểm rất xa nhau, thuật toán vẫn có thể fit nhưng thiếu tin cậy.
6. **Nhãn/identity thay đổi**: Pod, mountpoint hoặc device relabel thay đổi làm series mới xuất hiện, không đủ lịch sử.
7. **Outliers và Infinity**: cực trị có thể làm kết quả vô nghĩa hoặc NaN.
8. **Không có giới hạn vật lý trong mô hình**: mô hình có thể dự báo âm hoặc lớn hơn capacity tối đa.

### Dự báo không phải bảo đảm

`predict_linear` chỉ cho **điểm dự báo**, không cung cấp confidence interval, phân phối sai số, autocorrelation hay kịch bản thay đổi workload. Khi dùng để cảnh báo, hãy thêm `for`, gate theo độ dốc âm, expected inventory, và so với raw usage/available tại cùng thời điểm. Với bài toán rủi ro cao, cần mô hình dữ liệu/tính năng dự báo chuyên dụng và kiểm định ngoài PromQL.

## 11. `deriv`, `delta` và `predict_linear`: khác nhau thế nào?

`deriv(v[W])` cũng dùng hồi quy tuyến tính trên **Gauge float samples**, nhưng trả **độ dốc theo giây**, không trả giá trị tại mốc tương lai.

```promql
# Tốc độ thay đổi bytes/s theo xu hướng 6h.
deriv(node_filesystem_avail_bytes{
  job="node",mountpoint="/data"
}[6h])
```

Nếu trả `-1000000`, theo đường fit lượng avail giảm khoảng **1 MB/giây** trong cửa sổ, không có nghĩa hiện giờ mỗi giây chắc chắn mất đúng 1 MB.

`delta(v[W])` xét mức chênh đầu–cuối cửa sổ và có cơ chế ngoại suy, không fit độ dốc từ toàn bộ các mẫu theo cách `deriv`. `rate(Counter[W])` lại xử lý counter resets và extrapolation để ước tính tốc độ Counter, nên dùng cho một đại lượng tăng tích lũy.

| Hàm | Kiểu dữ liệu nên dùng | Kết quả | Câu hỏi |
| --- | --- | --- | --- |
| `deriv(G[6h])` | Gauge | Độ dốc Gauge mỗi giây | “Xu hướng đang tăng hay giảm?” |
| `predict_linear(G[6h], 3600)` | Gauge | Giá trị Gauge dự báo sau 1 giờ | “Một giờ nữa mức này có thể là bao nhiêu?” |
| `delta(G[6h])` | Gauge | Mức thay đổi được ngoại suy trong cửa sổ | “Trong khoảng đã qua thay đổi bao nhiêu?” |
| `rate(C[5m])` | Counter | Tốc độ trung bình Counter/s đã tính resets | “Tốc độ sự kiện là bao nhiêu/s?” |
| `increase(C[5m])` | Counter | Mức tăng Counter được ngoại suy trong khoảng | “Trong 5 phút đã tăng khoảng bao nhiêu?” |

### Gate bằng xu hướng giảm

Đối với alert dự báo **sắp cạn đĩa**, có thể thêm điều kiện độ dốc âm để tránh một giá trị bất thường nằm dưới 0 nhưng không còn xu hướng giảm:

```promql
(
  predict_linear(
    node_filesystem_avail_bytes{
      job="node",mountpoint="/data"
    }[6h], 4 * 3600
  ) < 0
)
and on (job, instance, device, mountpoint, fstype)
(
  deriv(
    node_filesystem_avail_bytes{
      job="node",mountpoint="/data"
    }[6h]
  ) < 0
)
```

**Điều kiện:** đầu vào cả hai phía phải có **cùng quy ước nhãn** và một series duy nhất cho mỗi thiết bị/mountpoint. Nếu không có nhãn `device` hoặc `fstype` ở một phía, `on(...)` có thể không matching đúng. Kiểm tra raw vectors và đơn giản hóa khóa matching theo môi trường thực trước khi đưa rule vào production.

Điều kiện `deriv<0` chỉ kiểm tra slope âm, **không chứng minh forecast chính xác**. Khi ổ gần hết nhưng hiện không còn giảm, vẫn cần cảnh báo **mức avail hiện tại thấp** để tránh bỏ sót nguy cơ.

## 12. `double_exponential_smoothing`: làm mượt không đồng nghĩa dự báo tương lai

Trong tài liệu Prometheus hiện hành, hàm:

```promql
double_exponential_smoothing(v[W], sf, tf)
```

được hỗ trợ khi Prometheus bật feature flag **`--enable-feature=promql-experimental-functions`**. Nó tính giá trị đã làm mượt cho các float Gauge series, dùng hệ số:

- `sf` (**smoothing factor**) trong khoảng **0–1**: giá trị nhỏ nhấn mạnh các quan sát cũ hơn.
- `tf` (**trend factor**) trong khoảng **0–1**: giá trị lớn đặt trọng số lớn hơn lên thành phần xu hướng.

Ví dụ chỉ chạy **nếu** phiên bản/server đã cho phép experimental functions:

```promql
double_exponential_smoothing(
  node_filesystem_avail_bytes{
    job="node",mountpoint="/data"
  }[6h],
  0.2,
  0.1
)
```

Điểm khác biệt quan trọng:

| Hàm | Tham số thứ hai | Có chọn một mốc t giây tương lai? |
| --- | --- | --- |
| `predict_linear(G[6h], 3600)` | Horizon **3600 giây** | **Có** |
| `double_exponential_smoothing(G[6h], 0.2, 0.1)` | Hệ số làm mượt 0,2 | **Không**; 0,1 là hệ số xu hướng, không phải giờ/giây |

`double_exponential_smoothing` là kỹ thuật làm mượt mức và xu hướng (thường gọi là *Holt linear*), không phải triple exponential smoothing có thành phần mùa vụ. Tài liệu Prometheus ghi nhận rằng hàm tương ứng trong Prometheus v2 từng có tên **`holt_winters`**; tên mới làm rõ nó không triển khai mô hình ba thành phần seasonality.

**Không dùng tên `holt_winters` trong PromQL mới** nếu server của bạn chỉ hỗ trợ tên `double_exponential_smoothing`. Hãy kiểm tra version, danh sách flags và dùng `promtool`/PromQL API kiểm tra cú pháp trước khi deploy.

### Khi nào nên dùng?

- Panel quan sát Gauge có noise ngắn hạn và cần nhìn **xu hướng tổng quát**.
- Khảo sát một metric trong môi trường thực nghiệm, so với raw metric và các cửa sổ khác.
- Không cần dự báo một **horizon rõ ràng** hoặc confidence interval.

### Khi nào không nên dùng?

- Khi cần đánh giá ngưỡng SLO chính xác từng lần scrape; làm mượt có thể che spike.
- Khi metric là Counter tích lũy, native histogram hoặc chỉ có vài mẫu.
- Khi cần mô hình mùa vụ, upper/lower prediction bounds hoặc cảnh báo mang tính tài chính/nghiệp vụ cao.
- Khi production policy không cho phép bật experimental functions chỉ vì một dashboard.

**Hạn chế đầu vào:** nó xử lý float samples của Gauges; histogram samples bị bỏ qua. Feature flag và behavior có thể thay đổi giữa các phiên bản, nên nội dung này không yêu cầu người học tự bật experimental flag trên một Prometheus production.

## 13. Thứ tự biến đổi: lọc → rate/aggregate → giới hạn/làm tròn

PromQL là ngôn ngữ tính toán trên dữ liệu có labels. Một lỗi về **thứ tự phép toán** có thể nguy hiểm hơn chọn sai một hàm.

### Trường hợp A — Counter: tính rate trước rồi mới aggregate

Giả sử nhiều instances phát:

```text
http_requests_total{service="checkout",instance="a"} 1000
http_requests_total{service="checkout",instance="b"} 2000
```

Muốn tổng requests/giây:

```promql
sum by (service) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

Nếu cần hiển thị đến 0,1 request/giây:

```promql
round(
  sum by (service) (
    rate(http_requests_total{service="checkout"}[5m])
  ),
  0.1
)
```

**Không làm tròn rate của từng instance rồi mới tổng**. Với mỗi instance có 0,04 req/s, làm tròn đến 0,1 sẽ trả 0; 100 instances như vậy có thể bị tổng hợp thành **0** thay vì 4 req/s.

### Trường hợp B — Tính tỷ lệ đúng rồi mới clamp/round

Nếu numerator là số lỗi và denominator là tất cả requests:

```promql
100 * (
  sum by (service) (
    rate(http_requests_total{code=~"5.."}[5m])
  )
  /
  sum by (service) (
    rate(http_requests_total[5m])
  )
)
```

Biểu thức trên tính **phần trăm lỗi**. Có thể đặt `round(..., 0.1)` bên ngoài để trình bày **sau khi kiểm tra denominator dương**. Nếu không có requests, tỷ số có thể NaN/Inf hoặc không có series; không dùng `clamp(...,0,100)` để ép dữ liệu vô nghĩa thành mức bình thường.

Đối với alert, dùng raw ratio và điều kiện đủ mẫu/traffic nếu cần, ví dụ cùng `service`:

```promql
(
  sum by (service) (
    rate(http_requests_total{code=~"5.."}[5m])
  )
  /
  sum by (service) (
    rate(http_requests_total[5m])
  )
) > 0.05
```

**Cần xác minh:** service labels ở hai phía khớp và không có duplicate scrape streams. Khi numerator không có series do exporter chỉ tạo nhãn lỗi sau sự kiện đầu tiên, phép chia có thể rỗng; muốn diễn đạt “0 lỗi” cần **metric initialization/data contract** chứ không tự ép fallback sai.

### Trường hợp C — Aggregate Gauge trước khi dự báo

Muốn dự báo tổng hàng chờ của nhiều instances như **một Gauge cấp service**, cách an toàn về semantics là tính tổng tại mỗi thời điểm lịch sử rồi lấy **subquery**:

```promql
predict_linear(
  (
    sum by (service) (
      work_queue_depth{job="checkout"}
    )
  )[30m:30s],
  600
)
```

Đây là cú pháp **subquery** `[30m:30s]`: tại mỗi bước 30 giây trong 30 phút, Prometheus đánh giá tổng queue depth, tạo range vector rồi dự báo thêm 600 giây. Cách này khác với việc viết sai cú pháp:

```promql
# SAI: range selector không gắn trực tiếp sau aggregation nếu thiếu subquery.
predict_linear(sum by(service)(work_queue_depth)[30m], 600)
```

Tuy nhiên, subqueries có thể **tốn CPU và memory**, đặc biệt khi cửa sổ dài và step rất nhỏ trên nhiều series. Một recording rule Gauge tổng hàng chờ cấp service có thể giúp giảm chi phí, nhưng chính recording rule cũng có nhịp đánh giá và sẽ chịu vấn đề no-data nếu thành phần biến mất.

### Nhãn và phép matching

`clamp`, `round` và `predict_linear` không tự bảo đảm dữ liệu bạn đang dùng thuộc đúng service. Nếu nguồn méo bởi:

- Nhiều Prometheus replicas ghi cùng metrics vào remote storage mà không deduplicate.
- Hai jobs scrape cùng exporter dưới nhãn `job` khác nhau.
- Một query tổng hợp cả cgroup cha và con.
- Nhãn `instance`/`service` bị đổi trong rollout.

thì hàm toán học có thể **thực thi hoàn toàn hợp lệ** nhưng trả số không có ý nghĩa vận hành. Phải sửa identity và aggregation trước khi dùng forecast.

## 14. Lab tự chứa: Gauge, Counter và các giá trị vượt giới hạn

Để thử nghiệm thực tế, chúng ta tạo một exporter Python nhỏ xuất:

- `demo_free_bytes`: Gauge giảm tuyến tính theo thời gian để kiểm chứng dự báo.
- `demo_cpu_ratio`: Gauge cố tình bằng 1,12 để thấy clamp có thể che vi phạm.
- `demo_desired_replicas`: Gauge bằng 2,2 để so `ceil/floor/round`.
- `demo_signed_offset`: Gauge bằng -2,6 để luyện làm tròn số âm.
- `demo_queue_depth`: Gauge tăng chậm có dao động nhẹ để thấy xu hướng/noise.
- `demo_requests_total`: Counter tăng theo uptime để nhắc rằng Counter không dùng `predict_linear` trực tiếp.

Chúng là **metrics mô phỏng do lab tự tạo**, không phải built-in của Prometheus và không đại diện hiệu năng thật của hệ thống checkout.

### 14.1. Tạo cấu trúc thư mục

Với shell Linux/macOS hoặc terminal POSIX:

```bash
mkdir -p prometheus-functions-lab/config
mkdir -p prometheus-functions-lab/exporter
cd prometheus-functions-lab
```

Sau khi tạo file:

```text
prometheus-functions-lab/
├── compose.yaml
├── config/
│   └── prometheus.yml
└── exporter/
    └── exporter.py
```

Trên Windows/PowerShell có thể tạo cùng cây thư mục bằng công cụ tương ứng; Docker Desktop cần được chia sẻ đúng đường dẫn host.

### 14.2. Exporter Python bằng standard library

Tạo `exporter/exporter.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from math import sin
from time import monotonic

START = monotonic()
SERVICE = 'service="checkout",env="lab"'


class MetricsHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404, "Unknown endpoint")
            return

        elapsed = monotonic() - START
        free_bytes = max(0.0, 5_000_000_000 - elapsed * 1_500_000)
        queue = max(0.0, 8.0 + elapsed / 90 + sin(elapsed / 15))
        lines = [
            "# HELP demo_free_bytes Simulated remaining free capacity.",
            "# TYPE demo_free_bytes gauge",
            f"demo_free_bytes{{{SERVICE}}} {free_bytes:.0f}",
            "# HELP demo_cpu_ratio Simulated ratio for clamp lessons.",
            "# TYPE demo_cpu_ratio gauge",
            f"demo_cpu_ratio{{{SERVICE}}} 1.12",
            "# HELP demo_desired_replicas Simulated fractional demand.",
            "# TYPE demo_desired_replicas gauge",
            f"demo_desired_replicas{{{SERVICE}}} 2.2",
            "# HELP demo_signed_offset Simulated signed deviation.",
            "# TYPE demo_signed_offset gauge",
            f"demo_signed_offset{{{SERVICE}}} -2.6",
            "# HELP demo_queue_depth Simulated queue depth.",
            "# TYPE demo_queue_depth gauge",
            f"demo_queue_depth{{{SERVICE}}} {queue:.3f}",
            "# HELP demo_requests_total Simulated cumulative requests.",
            "# TYPE demo_requests_total counter",
            f"demo_requests_total{{{SERVICE}}} {int(elapsed * 2)}",
            "",
        ]
        body = "\n".join(lines).encode("utf-8")
        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/plain; version=0.0.4; charset=utf-8",
        )
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


ThreadingHTTPServer(("0.0.0.0", 8000), MetricsHandler).serve_forever()
```

Trong mã:

- `free_bytes` giảm **1.500.000 byte/giây** từ 5.000.000.000 byte, rồi được kẹp về 0 ở **nguồn lab** để không mô tả dung lượng vật lý âm. Nhờ đó, dự báo tuyến tính từ cửa sổ **trước khi chạm 0** có thể âm dù raw Gauge chưa âm.
- `queue` có một dao động sin nhỏ; hồi quy tuyến tính không thể tiên đoán các biến thiên phi tuyến nhanh hoặc nhịp giao dịch thật.
- Counter dựa trên uptime và reset khi exporter restart. Đây là Counter demo hợp lệ cho việc thử `rate`, không dùng làm bằng chứng business traffic.
- Các label `service` và `env` có giá trị cố định để tránh high-cardinality. Không tự gắn `request_id` hoặc timestamp thành label.

**Không** dùng dữ liệu lab này để đưa ra quyết định thay đổi CPU, số replica hoặc dung lượng của hệ thống thực.

### 14.3. Cấu hình Prometheus

Tạo `config/prometheus.yml`:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 5s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["prometheus:9090"]

  - job_name: demo-functions
    metrics_path: /metrics
    scrape_interval: 5s
    static_configs:
      - targets: ["demo-exporter:8000"]
        labels:
          team: platform
```

Ở đây `job`, `instance` và `team` được gắn ở tầng scrape. Nhãn `service`/`env` của các metric demo phát từ exporter. `up` sẽ có nhãn target nhưng **không tự có** `service`/`env` nếu các nhãn ấy chỉ nằm trong metric exposition.

### 14.4. Docker Compose

Tạo `compose.yaml`:

```yaml
services:
  demo-exporter:
    image: python:3.12-alpine
    restart: unless-stopped
    command: ["python", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro

  prometheus:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - demo-exporter

volumes:
  prometheus-data:
```

Các image tags là **ví dụ có pin phiên bản** để tái lập lab, không được coi là bản mới nhất hoặc được bảo trì mãi. Trước production cần review registry, release notes, security fixes và cân nhắc pin digest. Prometheus port được bind vào loopback host; exporter không publish port ra host vì Prometheus truy cập nó qua service name trong Docker network.

`depends_on` sắp xếp thứ tự tạo container nhưng **không bảo đảm readiness**. Nếu lần scrape đầu tiên báo DOWN, xem logs/Targets và thử sau khi exporter đã sẵn sàng.

### 14.5. Khởi động và kiểm tra target

Ở thư mục lab:

```bash
docker compose config
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml
docker compose up -d
docker compose ps
docker compose logs --tail=100 prometheus
```

Mở `http://127.0.0.1:9090`, chọn **Status → Targets** để xác minh job `demo-functions` đạt UP. Sau vài lần scrape:

```promql
up{job="demo-functions"}
```

```promql
demo_free_bytes{job="demo-functions"}
```

```promql
demo_cpu_ratio{job="demo-functions"}
```

```promql
demo_desired_replicas{job="demo-functions"}
```

Kỳ vọng `up=1` và các Gauge có một series ứng với exporter demo. Nếu query raw rỗng, kiểm tra target/endpoint, không dùng clamp hoặc round để “sinh ra” dữ liệu.

## 15. Thực hành clamp: giá trị gốc và giá trị đã kẹp

Lab phát `demo_cpu_ratio=1.12`. Chạy từng biểu thức:

```promql
demo_cpu_ratio{job="demo-functions"}
```

```promql
clamp_max(demo_cpu_ratio{job="demo-functions"}, 1)
```

```promql
clamp(demo_cpu_ratio{job="demo-functions"}, 0, 1)
```

```promql
demo_cpu_ratio{job="demo-functions"} > 1
```

Kỳ vọng:

| Truy vấn | Giá trị | Bạn biết điều gì? |
| --- | ---: | --- |
| Raw | 1,12 | Có dữ liệu **vượt 1** |
| `clamp_max(...,1)` | 1 | Giá trị chỉ phục vụ trình bày đã bị kẹp |
| `clamp(...,0,1)` | 1 | Khoảng hiển thị cố định |
| `raw > 1` | 1,12 (series được giữ) | Có series vi phạm ngưỡng, raw value không bị đổi |

Thử một điều kiện làm mất kết quả:

```promql
clamp(demo_cpu_ratio{job="demo-functions"}, 1, 0)
```

Kỳ vọng **vector rỗng** do min > max, không phải 0. Khi gặp query rỗng bất thường, kiểm tra cả ngưỡng truyền vào hàm.

### Clamp không lấp no-data

Một metric không có series:

```promql
clamp_min(nonexistent_metric{job="demo-functions"}, 0)
```

vẫn trả vector rỗng. `clamp_min` là biến đổi trên **các mẫu đang tồn tại**, không phải `or vector(0)` và không phải chức năng tạo metrics. Một panel không có dữ liệu cần được điều tra qua `up`, sự hiện diện metric, label selectors và staleness.

## 16. Thực hành ceil, floor và round trên số dương/âm

Raw:

```promql
demo_desired_replicas{job="demo-functions"}
```

```promql
demo_signed_offset{job="demo-functions"}
```

Các hàm:

```promql
ceil(demo_desired_replicas{job="demo-functions"})
```

```promql
floor(demo_desired_replicas{job="demo-functions"})
```

```promql
round(demo_desired_replicas{job="demo-functions"})
```

```promql
round(demo_desired_replicas{job="demo-functions"}, 0.5)
```

```promql
ceil(demo_signed_offset{job="demo-functions"})
```

```promql
floor(demo_signed_offset{job="demo-functions"})
```

```promql
round(demo_signed_offset{job="demo-functions"})
```

Kỳ vọng:

| Raw | `ceil` | `floor` | `round` | `round(v,0.5)` |
| ---: | ---: | ---: | ---: | ---: |
| `2.2` | 3 | 2 | 2 | 2,0 |
| `-2.6` | -2 | -3 | -3 | -2,5 |

**Giải thích:** -2,6 gần -2,5 hơn -3,0, nên `round(-2.6,0.5)=-2.5`. Nếu dữ liệu đúng giữa hai bội, quy tắc làm tròn lên chọn bội lớn hơn.

### Khi nào cần chia trước, nhân sau?

Muốn hiển thị % với một chữ số thập phân từ tỷ lệ 0–1:

```promql
round(100 * demo_cpu_ratio{job="demo-functions"}, 0.1)
```

Giá trị raw `1.12` được hiển thị thành **112,0%**, cho thấy metric vượt phạm vi kỳ vọng. Nếu dùng:

```promql
round(100 * clamp(demo_cpu_ratio{
  job="demo-functions"
}, 0, 1), 0.1)
```

kết quả là **100,0%** và lỗi vượt ngưỡng bị che. Hai panel nên ghi nhãn khác nhau hoặc giữ một panel raw phục vụ chẩn đoán.

## 17. Thực hành dự báo: hai mẫu, độ dốc và horizon

Sau khi Prometheus có **ít nhất hai mẫu** của `demo_free_bytes`, chạy:

```promql
demo_free_bytes{job="demo-functions"}
```

```promql
deriv(demo_free_bytes{job="demo-functions"}[2m])
```

```promql
predict_linear(
  demo_free_bytes{job="demo-functions"}[2m],
  3600
)
```

```promql
predict_linear(
  demo_free_bytes{job="demo-functions"}[2m],
  600
)
```

Trong giai đoạn đầu của lab, nguồn giả lập giảm gần **1,5 triệu byte/giây**. Do vậy `deriv(...[2m])` có thể gần `-1500000` khi cửa sổ đủ mẫu và đồng hồ ổn định. Mốc `3600` là 1 giờ; dự báo có thể **âm** ngay ở đầu lab vì 5 tỷ byte sẽ hết theo xu hướng giả lập sau khoảng 55,6 phút. Mốc `600` (10 phút) thường vẫn cho số dương lúc mới bắt đầu.

Đây không phải lời hứa kết quả **chính xác đến byte**: exporter làm tròn Gauge tới byte nguyên; scraper, regression sampling và thời điểm đánh giá thay đổi liên tục. Sau khi `free_bytes` đã chạm 0 và bị kẹp ở **nguồn**, đường số liệu không còn tuyến tính như giai đoạn đầu; cùng biểu thức trên cửa sổ dài có thể báo một dự báo khác.

### Kiểm tra dự báo vượt qua ngưỡng 0

```promql
predict_linear(
  demo_free_bytes{job="demo-functions"}[2m],
  3600
) < 0
```

Query trả series khi dự báo **dưới 0**; giá trị series là **giá trị dự báo gốc**, không phải boolean 1 trừ khi dùng toán tử `bool`:

```promql
predict_linear(
  demo_free_bytes{job="demo-functions"}[2m],
  3600
) < bool 0
```

Với `bool`, series đang hiện diện thường có kết quả 0 hoặc 1; **series không tồn tại vẫn không được tạo lại**. Trong alert, chọn dạng lọc `<0` để có các phần tử thỏa điều kiện, tránh hiểu một sample boolean 0 là “biểu thức không xảy ra” trong mọi trường hợp.

### So forecast trước và sau clamp

```promql
clamp_min(
  predict_linear(
    demo_free_bytes{job="demo-functions"}[2m],
    3600
  ),
  0
)
```

Nếu dự báo raw là -400.000.000, kết quả kẹp là 0. Đây là biểu đồ “dung lượng **dự báo nhưng không cho hiển thị âm**”, không phải alert biết chính xác thời điểm cạn.

### Thử làm mượt nếu có quyền trong lab riêng

Khi một Prometheus **đã bật experimental functions** và được phép dùng trong môi trường riêng:

```promql
double_exponential_smoothing(
  demo_queue_depth{job="demo-functions"}[5m],
  0.2,
  0.1
)
```

Trong Compose lab ở trên **chưa bật flag**, nên nếu query báo hàm không tồn tại thì đó là **kết quả phù hợp với cấu hình**, không phải lỗi exporter. Không thêm feature flag production chỉ để vượt qua một bài tập; có thể bỏ qua thí nghiệm này và so raw queue với `avg_over_time` để nhìn hành vi trong phiên bản phổ biến.

```promql
avg_over_time(demo_queue_depth{job="demo-functions"}[5m])
```

`avg_over_time` là **trung bình cửa sổ**, không dùng mô hình mức/xu hướng như double exponential smoothing. Cả hai đều có thể làm mượt nhưng không thay thế một hệ thống dự báo có độ tin cậy được kiểm định.

## 18. Thiết kế cảnh báo dung lượng: dùng giá trị dự báo chưa bị clamp

Một alert dự báo nguy cơ đầy dung lượng thường có ba lớp:

1. **Metric cơ sở** phải là Gauge phản ánh dung lượng **có thể cấp phát** của filesystem đúng mục tiêu.
2. **Trend window và horizon** phải được chọn từ nhu cầu phản ứng thực tế, ví dụ dự báo 4 giờ tới bằng xu hướng 6 giờ.
3. **Điều kiện alert** phải dùng forecast gốc, có `for` và có alert độc lập cho mức dung lượng hiện tại quá thấp hoặc mất telemetry.

### 18.1. Ví dụ cảnh báo filesystem sắp đầy

Tệp `filesystem.rules.yml` minh họa:

```yaml
groups:
  - name: node-filesystem-capacity
    interval: 1m
    rules:
      - alert: FilesystemPredictedToFillWithinFourHours
        expr: |
          (
            predict_linear(
              node_filesystem_avail_bytes{
                job="node",
                mountpoint="/data",
                fstype!~"tmpfs|overlay"
              }[6h],
              4 * 3600
            ) < 0
          )
          and on (job, instance, device, mountpoint, fstype)
          (
            deriv(
              node_filesystem_avail_bytes{
                job="node",
                mountpoint="/data",
                fstype!~"tmpfs|overlay"
              }[6h]
            ) < 0
          )
        for: 30m
        labels:
          severity: warning
        annotations:
          summary: "Filesystem /data có xu hướng cạn trong 4 giờ"
          description: "Kiểm tra avail bytes, xu hướng 6 giờ và tiến trình ghi/cleanup."
```

Đây là **rule khung tham khảo**, không phải policy mặc định cho mọi node:

- `for: 30m` chỉ phát cảnh báo khi điều kiện dự báo liên tục đúng qua các kỳ evaluation, giảm bớt noise ngắn hạn.
- Điều kiện slope âm giúp tập trung vào kịch bản dung lượng đang giảm, **không** chứng minh rằng ước lượng đủ chính xác.
- Labels `job, instance, device, mountpoint, fstype` được đưa vào `on(...)` với giả định **hai biểu thức lấy cùng metric nguồn và có khóa đúng**. Nếu môi trường có tập nhãn khác, phải cập nhật matching.
- Những mountpoints là ephemeral, overlay hoặc tmpfs có thể cần filter khác hoặc alert policy khác; không sao chép `fstype!~"tmpfs|overlay"` để kết luận toàn bộ Linux filesystems hợp lệ đã được bao phủ.
- Dự báo cần đủ mẫu 6 giờ và retention/series continuity phù hợp. Nếu node mới chỉ chạy 10 phút, thuật toán có thể có hai mẫu nhưng chưa có dữ liệu đại diện một ca vận hành dài.

### 18.2. Bổ sung alert mức dung lượng hiện tại

Nếu workload có thể hết đĩa vì một ghi chép lớn bất ngờ, forecast hồi quy quá khứ sẽ phát hiện trễ. Cần thêm alert “đã thấp”:

```yaml
groups:
  - name: node-filesystem-absolute-level
    interval: 1m
    rules:
      - alert: FilesystemLowAvailableBytes
        expr: |
          node_filesystem_avail_bytes{
            job="node",
            mountpoint="/data",
            fstype!~"tmpfs|overlay"
          } < 5 * 1024 * 1024 * 1024
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Filesystem /data còn dưới 5 GiB khả dụng"
```

Ngưỡng **5 GiB chỉ là ví dụ**; ổ đĩa 20 GiB và ổ đĩa 20 TiB cần chính sách khác nhau. Tùy nhu cầu, dùng thêm tỷ lệ availability với `node_filesystem_size_bytes` và xử lý riêng filesystems không giới hạn/quota, readonly, inode exhaustion, mount biến mất hoặc thay đổi device.

### 18.3. Đo thời gian chuẩn bị ứng cứu

Forecast 4 giờ không nhất thiết đủ để khắc phục. Nếu hành động mở rộng volume cần 8 giờ phê duyệt và triển khai, alert phải có horizon lớn hơn hoặc nhiều cấp:

| Tín hiệu | Thời điểm phản ứng dự kiến | Ví dụ hành động |
| --- | --- | --- |
| Forecast có nguy cơ cạn trong 24 giờ | Lập kế hoạch | Xác minh trend, cleanup, đặt yêu cầu mở rộng |
| Forecast có nguy cơ cạn trong 4 giờ | Trực vận hành | Kiểm tra workload ghi, nâng mức ưu tiên |
| Avail dưới giới hạn tuyệt đối | Khẩn cấp theo policy | Dọn/xoay logs theo runbook, tăng capacity |
| `up` của node exporter rỗng/DOWN | Mất dữ liệu | Sửa collector/discovery trước khi tin forecast |

Không gộp tất cả thành một query `clamp_min(forecast,0)` rồi đặt ngưỡng âm; như vậy rule trở nên vô hiệu.

## 19. Recording rules cho Gauge và dự báo

Một recording rule giúp tránh lặp query nặng trên nhiều dashboard, nhưng nó tạo thêm series trong TSDB và có nhịp đánh giá riêng. Ví dụ cho lab `demo-functions`:

```yaml
groups:
  - name: demo-functions-recording
    interval: 30s
    rules:
      - record: demo:free_bytes:forecast1h
        expr: |
          predict_linear(
            demo_free_bytes{job="demo-functions"}[2m],
            3600
          )

      - record: demo:free_bytes:trend_per_second
        expr: |
          deriv(
            demo_free_bytes{job="demo-functions"}[2m]
          )

      - record: demo:cpu_ratio:display
        expr: |
          clamp(
            demo_cpu_ratio{job="demo-functions"},
            0,
            1
          )

      - record: demo:desired_replicas:rounded_up
        expr: |
          ceil(demo_desired_replicas{job="demo-functions"})
```

**Diễn giải nguồn dữ liệu:**

- `demo:free_bytes:forecast1h` lưu **kết quả dự báo tại mỗi lần evaluation**, không phải byte thật sẽ có trong 1 giờ đó.
- `demo:free_bytes:trend_per_second` có đơn vị **byte/giây**, nên không được vẽ cùng một trục Y với `demo_free_bytes` nếu không đổi đơn vị.
- `demo:cpu_ratio:display` và `demo:desired_replicas:rounded_up` là **derived display/decision support metrics**, không thay cho các raw metrics.

### Tại sao phải giữ raw metrics?

Nếu chỉ lưu `demo:cpu_ratio:display`, một giá trị raw 1,12 và raw 3,50 đều trở thành 1. Không thể suy ngược mức vượt giới hạn. Recording rule đã clamp hoặc round luôn là **một dạng mất thông tin**. Bảo đảm pipeline vẫn có raw data, bảo vệ quy ước nhãn và không để derived metric lấn át anomaly detection.

### Tại sao dự báo có thể không tạo series?

Nếu `predict_linear` thiếu ít nhất hai float samples, đầu ra có thể không có phần tử. Khi recording rule đánh giá, không có series forecast mới cho target đó; series forecast cũ có thể stale theo semantics của recording rules. Một panel hiển thị No data là biểu hiện quan trọng của **thiếu dữ liệu nguồn**, không được tự thay bằng “forecast 0”.

### Kiểm thử và nạp rules đúng quy trình

Để áp dụng vào lab đã chạy ở phần 14, trước tiên tạo thư mục `rules` trong thư mục lab và lưu nội dung trên ở `rules/demo.rules.yml`. Sau đó thêm vào **cấp gốc** `config/prometheus.yml`:

```yaml
rule_files:
  - /etc/prometheus/rules/*.yml
```

và thêm mount sau vào service `prometheus` trong `compose.yaml`:

```yaml
volumes:
  - ./config/prometheus.yml:/etc/prometheus/prometheus.yml:ro
  - ./rules:/etc/prometheus/rules:ro
  - prometheus-data:/prometheus
```

**Fragment cuối thay thế phần `volumes` của riêng service Prometheus**; không đặt thêm hai khóa `volumes` song song trong một service YAML. Tạo rule file trước khi khởi chạy container với mount mới.

Kiểm tra:

```bash
docker compose config
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check rules /etc/prometheus/rules/demo.rules.yml
```

Sau khi validate, tạo lại service Prometheus theo quy trình lab nếu mới thêm mounts/config; với hệ thống thực, phải tính sẵn tác động restart và thay đổi cấu hình. Thay file rules **không tự động** có nghĩa Prometheus đã nạp lại nếu chưa dùng reload/restart phù hợp.

`promtool check config` và `check rules` xác minh cú pháp/cấu trúc, **không chứng minh ngưỡng forecast phù hợp nghiệp vụ**. Kiểm thử logic cần dữ liệu đại diện, so raw trend và kết quả alert ở nhiều cửa sổ, các ca positive/negative và no-data.

## 20. Ví dụ alert cho lab: forecast, sai contract và mất dữ liệu

Tạo `rules/demo.alerts.yml` trong thư mục lab nếu đã bật `rule_files`:

```yaml
groups:
  - name: demo-functions-alerts
    interval: 15s
    rules:
      - alert: DemoForecastBelowZeroWithinHour
        expr: |
          (
            predict_linear(
              demo_free_bytes{job="demo-functions"}[2m],
              3600
            ) < 0
          )
          and on (job, instance, service, env)
          (
            deriv(
              demo_free_bytes{job="demo-functions"}[2m]
            ) < 0
          )
        for: 30s
        labels:
          severity: info
        annotations:
          summary: "Dự báo dung lượng demo xuống dưới 0 trong 1 giờ"

      - alert: DemoRatioExceedsOne
        expr: |
          demo_cpu_ratio{job="demo-functions"} > 1
        for: 30s
        labels:
          severity: info
        annotations:
          summary: "Gauge demo_cpu_ratio vượt 1 trước clamp"

      - alert: DemoExporterScrapeDown
        expr: |
          up{job="demo-functions"} == 0
        for: 30s
        labels:
          severity: warning
        annotations:
          summary: "Không scrape được exporter demo"

      - alert: DemoFreeMetricMissingWhileUp
        expr: |
          (up{job="demo-functions"} == 1)
          unless on (job, instance)
          demo_free_bytes{job="demo-functions"}
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Exporter UP nhưng thiếu demo_free_bytes"
```

Ngưỡng và `for` ở đây cố tình ngắn để thử nhanh lab, **không phải chính sách production**. Metric `demo_cpu_ratio=1.12` được tạo để alert **DemoRatioExceedsOne** có thể firing, minh họa rằng việc kẹp về 1 không được che dữ liệu raw.

### Điều gì không được phát hiện?

Nếu toàn bộ job `demo-functions` bị gỡ khỏi discovery, không còn series `up` hoặc `demo_free_bytes` hiện hành. Các biểu thức `up==0` và `(up==1) unless ...` **không** tự phát hiện target đã bị loại. Cần thêm kiểm tra expected inventory, ví dụ trong lab chỉ có một target bắt buộc:

```promql
absent(up{job="demo-functions"})
```

Trong hệ thống nhiều targets và autoscaling, phải so **từng target expected** hoặc desired target count, không dùng `absent(up)` cấp job như cơ chế nhận diện mọi target thiếu.

### Forecast không đủ mẫu cũng không tự báo lỗi

Một số trường hợp forecast không có output:

- Mới khởi động, chỉ có một mẫu Gauge trong `[2m]`.
- Metric được phát rời rạc, thiếu nhiều scrape, stale.
- Relabeling đã bỏ metric hoặc labels khiến selector không khớp.
- Đầu vào chỉ chứa histogram samples.
- Counter vô tình dùng trong query, dẫn đến output có số nhưng sai ngữ nghĩa (không tự tạo lỗi cú pháp).

Một alert `predict_linear(M[W],t)<0` khi **không có output** cũng sẽ **không firing**. Vì vậy, cần giám sát **metric presence/scrape health** độc lập, không coi “không có cảnh báo forecast” là bằng chứng capacity đủ.

### Không dùng `bool` cho alert như một giá trị 0/1 không kiểm tra

Biểu thức:

```promql
predict_linear(demo_free_bytes{job="demo-functions"}[2m],3600) < bool 0
```

trả series 0 hoặc 1 cho input có mẫu. Nếu dùng **trực tiếp làm alerting expression**, một phần tử vector **giá trị 0 vẫn là phần tử hiện diện**, có thể khiến rule hiểu điều kiện firing theo semantics vector presence. Với rule alert, ưu tiên phép so sánh **không `bool`**, vì nó loại các phần tử không thỏa ngưỡng. Đây là một bẫy quan trọng của PromQL alerting rules.

## 21. Dự báo dung lượng theo nhiều service, mountpoint và TSDB

### 21.1. Từng filesystem độc lập

Đối với filesystems, hãy dự báo theo nhãn định danh thiết bị thực tế. Ví dụ:

```promql
predict_linear(
  node_filesystem_avail_bytes{
    job="node",
    mountpoint=~"/data|/var/lib/prometheus",
    fstype!~"tmpfs|overlay"
  }[6h],
  8 * 3600
)
```

Kết quả tách theo `instance,device,mountpoint,fstype` khi nguồn metrics cung cấp những nhãn này. Đừng gom `sum(avail_bytes)` của hai volume khác nhau rồi kết luận mỗi volume đều an toàn: một volume có thể cạn trong khi volume còn lại có nhiều dung lượng không thể dùng thay thế.

### 21.2. TSDB retention không giải quyết dung lượng tức thời

Prometheus lưu time series trong TSDB theo block, WAL và các phần dữ liệu nội bộ. Nếu disk gần đầy, phải kiểm tra:

- `node_filesystem_avail_bytes` của filesystem chứa `--storage.tsdb.path` thực tế.
- `prometheus_tsdb_head_series`, ingest samples, cardinality, WAL, compaction và retention.
- Storage throughput, remote-write queue, disk I/O, permissions và hoạt động cleanup.
- Ảnh hưởng của việc thay đổi retention, backup hoặc filesystem expansion đến dữ liệu và rủi ro mất thông tin.

Không tự xóa WAL/TSDB hoặc giảm retention đột ngột chỉ vì một forecast âm. Việc xóa dữ liệu là hành động có rủi ro cao, cần tuân thủ runbook và backup.

### 21.3. Queue depth và CPU không có quy luật tăng tuyến tính dài hạn

Một hàng chờ có thể tăng theo traffic, nhưng queue service có thể được consumers xử lý theo lịch batch; `predict_linear(queue_depth[30m],3600)` có thể vượt thực tế hoặc âm. Với CPU, `process_cpu_usage` hay `container_cpu_usage_seconds_total` thường gắn với burst, quotas và lịch workload; dự báo tuyến tính hàng giờ cần bằng chứng về tính ổn định của workload. Dùng forecast như **tín hiệu hỗ trợ** chứ không thay thế queue backlog SLO và capacity testing.

### 21.4. Đánh giá thời gian đến cạn đĩa

Khi avail đang giảm và slope đủ ổn định, một **ước tính bậc nhất**:

\[
\mathrm{time\ to\ zero\ (seconds)} \approx
\frac{\mathrm{available\ bytes}}{-\mathrm{slope\ (bytes/second)}}
\]

Ví dụ còn 6 GiB, xu hướng giảm 1 MiB/giây:

\[
\mathrm{time\ to\ zero}\approx\frac{6\times1024\ \mathrm{MiB}}{1\ \mathrm{MiB/s}}
=6144\ \mathrm{s}\approx1{,}71\ \mathrm{giờ}.
\]

Đây là phép ước lượng đơn giản hóa. `predict_linear` dùng hồi quy **toàn bộ** các mẫu và giá trị fit tại mốc đánh giá, không hoàn toàn tương đương lấy raw available chia slope tại thời điểm hiện tại. Khi dữ liệu noisy, extrapolation từ điểm fit khác raw current value.

Để tránh chia cho 0 hoặc slope dương, một cách ổn định hơn cho alert là **so forecast ở một horizon xác định với 0** và gate theo `deriv<0`, cộng thêm ngưỡng raw available. Không tự dựng một “ETA” vô hạn rồi dùng `clamp_max(ETA,86400)` để che những trường hợp slope không hợp lệ.

### 21.5. Hệ quả của downsampling và query step

Khi Grafana yêu cầu dữ liệu qua remote storage hoặc long-term backend, có thể có downsampling, rollups và các khác biệt timestamp/series. Một dự báo tính từ samples đã tổng hợp có thể khác dự báo tính từ raw Prometheus. Ghi rõ nguồn datasource, độ phân giải và lịch sử trước khi so alert và dashboard, nhất là khi cửa sổ forecast dài nhiều ngày.

## 22. Grafana: trình bày rõ raw, transformed và forecast

Một dashboard tốt nên giúp người trực thấy **những gì thực sự đo được**, **những gì đã biến đổi** và **những gì chỉ dự báo**:

| Panel | Biểu thức | Đơn vị | Chú thích |
| --- | --- | --- | --- |
| Dung lượng còn trống thực | `node_filesystem_avail_bytes{mountpoint="/data"}` | bytes/GiB | Raw Gauge |
| Xu hướng giảm mỗi giây | `deriv(node_filesystem_avail_bytes{mountpoint="/data"}[6h])` | bytes/s | Ước lượng slope |
| Dự báo sau 4 giờ | `predict_linear(node_filesystem_avail_bytes{mountpoint="/data"}[6h],14400)` | bytes/GiB | Điểm dự báo, có thể âm |
| Dung lượng dự báo không âm để vẽ | `clamp_min(predict_linear(...),0)` | bytes/GiB | **Giá trị đã kẹp**, không dùng alert âm |
| Số workers đề xuất nguyên | `ceil(estimated_worker_need)` | count | Chỉ khi công thức need hợp lệ |
| Error ratio làm tròn | `round(error_ratio*100,0.1)` | % | Sau khi đã tính tỷ lệ |
| Raw error ratio | `error_ratio` | fraction | Dùng cho alert/SLO |
| Telemetry health | `up{job="node"}` | 0/1 hoặc No data | Khác metric missing |

Đối với panel dự báo, phải nêu rõ **cửa sổ nhìn lại** và **horizon dự báo** trong tiêu đề, ví dụ *“Dự báo dung lượng /data sau 4 giờ (fit 6 giờ)”*. Nếu vẽ forecast làm đường kéo dài sang tương lai, cần công cụ/biến đổi phù hợp: `predict_linear(M[6h],14400)` **trả một giá trị tại thời điểm đánh giá hiện tại** mô tả dự báo cho 4 giờ tới, chứ không tự dời timestamp sample sang tương lai. Đồ thị time series của chính biểu thức trên là **chuỗi các forecast được tính theo thời gian**, không phải “đường tương lai” tự sinh.

### Không làm tròn ngay tại tầng ingestion

Nếu bảng chỉ cần một chữ số thập phân, cách đơn giản là định dạng số tại Grafana mà vẫn giữ raw PromQL values. Chỉ dùng `round`/`clamp` trong recording rules khi **muốn chia sẻ chính derived metric đó** cho nhiều consumers và hiểu tác động mất thông tin. Một số panel, đặc biệt SLO/error budget, cần dữ liệu có độ chính xác cao hơn hiển thị.

### Không biến forecast thiếu thành “0 giờ còn lại”

Nếu `predict_linear` không có output vì mất metric, Grafana nên thể hiện **No data/telemetry unavailable**. Đừng dùng `or vector(0)` tùy tiện rồi ghi 0 là “đã cạn đĩa”. Ngược lại, khi metric thực sự báo 0 bytes, đó là tình huống khẩn cấp theo nguồn đo. Đây là hai trạng thái khác nhau cần trực xử lý riêng.

### Màu sắc và vùng ngưỡng

Một panel có trục Y từ 0 đến 100 có thể trực quan mà không cần clamp dữ liệu. Nếu raw metric 112%, biểu đồ có thể vượt trục hoặc cần hiển thị badge báo out-of-range. Khi chỉ dùng clamp rồi tô xanh “100%”, anomaly bị mất. Thiết kế dashboard phải ưu tiên **trung thực về dữ liệu**.

## 23. Runbook chẩn đoán: kết quả bất thường sau clamp, round hoặc predict

### 23.1. Bảng tìm nguyên nhân

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| `clamp(v,100,0)` trả rỗng | `min > max` | Đảo lại ngưỡng, xác minh nguồn tham số |
| `clamp_min(v,0)` trả rỗng | `v` không có series, staleness hoặc histogram | Chạy raw `v`, xem `up` và kiểu sample |
| Raw tỷ lệ 1,25 nhưng panel luôn 1 | `clamp_max(...,1)` che anomaly | Thêm raw panel và alert `v>1` |
| Tỷ lệ thực hợp lệ >1 nhưng clamp mất thông tin | Metric là CPU cores, không phải fraction | Đối chiếu HELP/TYPE, units và số cores |
| `ceil(2.01)` tạo 3 workers, autoscaler dao động | Làm tròn quá nhạy; chưa có stabilization | Xem horizon, cooldown, queueing model |
| `floor(-2.6)=-3` thay vì -2 | Floor tiến về âm vô cực | Phân biệt với truncation toward zero |
| `round(0.05,0.1)` có kết quả biên khó đoán | Tie behavior + floating point | Xem raw double và nhu cầu độ chính xác |
| `round(error_ratio,0.01)` làm alert đổi trạng thái | Alert dùng dữ liệu đã làm tròn | Dùng raw tỷ lệ cho threshold |
| `predict_linear` không có series | Chưa đủ hai float samples, labels sai, target stale | `count_over_time`, `up`, raw Gauge |
| Forecast âm dù raw available >0 | Đường hồi quy cắt 0 trước horizon | Xem slope, fit window, dự báo và raw |
| Forecast luôn 0 | Bị `clamp_min` hoặc exporter đã tự kẹp | Chạy raw forecast, kiểm tra instrument |
| Forecast NaN | Đầu vào có Infinity; điều kiện tính bất thường | Kiểm tra samples/labels, loại nguồn dữ liệu lỗi |
| Forecast đổi mạnh sau dọn log | Trend tuyến tính bị thay đổi chế độ | So cửa sổ trước/sau cleanup, kiểm tra event |
| Forecast vẫn có số dù exporter vừa ngừng | Range còn đủ mẫu lịch sử | So raw instant, `up` và metric presence |
| Forecast từ Counter tăng mãi | Dùng sai kiểu metric cho hồi quy | Chuyển sang Gauge hoặc `rate(Counter)` phù hợp |
| `double_exponential_smoothing` báo unknown function | Chưa bật experimental flag hoặc version khác | Kiểm tra tài liệu theo version, không bật tùy tiện |
| Histogram xuất vào clamp nhưng kết quả mất | Hàm chỉ xử lý float samples | Chọn phép biến đổi/hàm dành cho histograms |
| Hai Grafana panels forecast không khớp | Data source, resolution, step, offset khác | So query, time range, raw samples, downsampling |
| Alert forecast không firing khi mất exporter | Không còn input vector để đánh giá | Tách alert `up`, expected inventory, missing metric |
| Dung lượng hệ thống thực cạn dù forecast đẹp | Dự báo bỏ lỡ spike, mountpoint khác, trend sai | Kiểm tra raw low threshold, kernel/host và device |

### 23.2. Quy trình kiểm tra trong một incident

**Bước 1 — Xác minh đầu vào:** biểu thức raw metric có tồn tại không, `up` hiện là 1, 0 hay vector rỗng? Kiểm tra endpoint source, metric type và labels trước khi sửa query.

**Bước 2 — Xác minh đơn vị:** bytes, GiB, seconds, seconds/second, cores, fraction hay percentage? Nếu alert dự báo dùng `t=4` thay vì `4*3600`, đây là lỗi đơn vị thời gian.

**Bước 3 — Bỏ biến đổi:** tạm bỏ `clamp`, `ceil`, `floor` và `round` khỏi query để so raw. Đừng chấp nhận một kết quả “đẹp” nếu raw sai hợp đồng.

**Bước 4 — Kiểm tra khoảng thời gian:** `predict_linear(G[6h],t)` cần mẫu trong 6 giờ; xác minh retention, series continuity, changes/restarts, scrape failures, outage, cleanup và thời điểm evaluation.

**Bước 5 — Xem slope:** so `deriv(G[6h])` với raw Gauge. Nếu slope không có ý nghĩa ổn định, dự báo tuyến tính có thể gây báo động giả.

**Bước 6 — Kiểm tra định danh:** có gộp nhiều mounts/instances/jobs không, các thành phần HA đã deduplicate chưa, các nhãn `device/mountpoint/service/cluster` đúng không?

**Bước 7 — So các horizon:** thử dự báo 1 giờ, 4 giờ, 24 giờ với cùng window; nếu sai khác mạnh khi đổi cửa sổ 1h/6h, nguyên nhân có thể là dữ liệu **không tuyến tính**.

**Bước 8 — Đối chiếu nghiệp vụ:** ai có thể xử lý khi dung lượng cạn, alert lead time có đủ không, có cần ngưỡng raw thấp độc lập với forecast không?

**Bước 9 — Thử alert và No data:** dùng `promtool check rules`, kiểm thử rule evaluation, chứng minh các ca trend giảm, trend tăng, metric rỗng, target DOWN và deployment đổi nhãn.

**Bước 10 — Khép sự cố:** ghi root cause, biểu thức raw và derived, interval, version Prometheus, cách sửa ở instrumentation hoặc rule và testcase regression; không chỉ sửa Grafana màu/đơn vị.

### 23.3. Kiểm tra PromQL qua HTTP API

Khi Prometheus lab đã chạy, truy vấn an toàn từ host:

```bash
curl -fsSG \
  --data-urlencode 'query=clamp(demo_cpu_ratio{job="demo-functions"},0,1)' \
  'http://127.0.0.1:9090/api/v1/query'
```

```bash
curl -fsSG \
  --data-urlencode 'query=predict_linear(demo_free_bytes{job="demo-functions"}[2m],3600)' \
  'http://127.0.0.1:9090/api/v1/query'
```

Đọc trường `status` của JSON response; nếu là `success`, kiểm tra `data.resultType`, `data.result`, labels và sample value. Một response JSON có `status="error"` vẫn là JSON nhưng không có nghĩa expression chạy thành công. Nếu nhận kết quả rỗng, phân biệt **query hợp lệ nhưng không có series** với **parse error** do sai cú pháp/phiên bản.

Để kiểm tra khoảng thời gian lịch sử, API `/api/v1/query_range` đánh giá biểu thức ở nhiều timestamps theo `step`. Nó **không tạo thêm scrape samples**; forecasting ở mỗi điểm step dùng lịch sử tính đến thời điểm đó, nên biểu đồ là lịch sử những dự báo mà hệ thống có thể đưa ra ở từng mốc.

### 23.4. Dọn lab

Khi hoàn thành các truy vấn:

```bash
docker compose down
```

Lệnh trên dừng/xóa containers của project nhưng không tự xóa named volume nếu không dùng `--volumes`. Không xóa dữ liệu TSDB production như một cách chữa forecast sai; forecast là lớp truy vấn, cần sửa kiểu metric, nhãn, mô hình hoặc nguồn dữ liệu tương ứng.

## 24. Bài tập thực hành và đáp án

### Bài 1 — Sử dụng clamp

Một Gauge tỷ lệ được xuất với `x=-0.1`, `x=0.3`, `x=1.4`. Tính `clamp(x,0,1)`.

**Đáp án:** lần lượt **0**, **0,3**, **1**. Các giá trị gốc -0,1 và 1,4 vẫn là bằng chứng vi phạm phạm vi nếu metric contract quy định [0,1]. Clamp không chữa dữ liệu nguồn.

### Bài 2 — Min lớn hơn max

`clamp(cpu_ratio, 1, 0)` trả gì trên Prometheus hiện hành?

**Đáp án:** vector **rỗng** vì giới hạn dưới lớn hơn giới hạn trên. Không có chuyện Prometheus tự đảo ngưỡng hoặc trả toàn bộ 0.

### Bài 3 — So clamp với alert

Vì sao `clamp_max(cpu_ratio,1) > 1` không thể phát hiện `cpu_ratio=1.2`?

**Đáp án:** `clamp_max` đã đổi mọi giá trị >1 thành 1 trước khi phép so sánh diễn ra. Cần dùng raw `cpu_ratio>1` cho alert, chỉ dùng giá trị kẹp khi có lý do hiển thị.

### Bài 4 — Số âm và floor/ceil

Tính `floor(-1.3)` và `ceil(-1.3)`.

**Đáp án:** `floor(-1.3)=-2`, `ceil(-1.3)=-1`. Floor tiến về âm vô cực, ceil tiến về dương vô cực.

### Bài 5 — Capacity nguyên

Một công thức capacity đã được kiểm chứng trả `2.01` workers, hệ thống không thể chạy fractional worker. Nên dùng `ceil` hay `round` nếu mục tiêu là **không cấp ít hơn nhu cầu ước tính**?

**Đáp án:** `ceil(2.01)=3`. `round(2.01)=2` có thể thiếu capacity theo giả định. Nhưng để điều khiển autoscaler thực tế còn cần stabilization và giới hạn resource.

### Bài 6 — Giá trị ở giữa hai bội

`round(2.5)` và `round(-1.5)` trả gì?

**Đáp án:** `round(2.5)=3` và `round(-1.5)=-1` theo quy tắc **tie rounding up** của Prometheus. Không suy từ quy tắc banker’s rounding của các thư viện khác.

### Bài 7 — Bội của 0,5

`round(2.2,0.5)` và `round(-2.6,0.5)` là gì?

**Đáp án:** `2,0` và `-2,5`. Bước làm tròn áp dụng cho **bội gần nhất**, không phải số chữ số sau dấu phẩy.

### Bài 8 — Cửa sổ và horizon

`predict_linear(node_filesystem_avail_bytes[6h], 4)` đang dự báo trong 4 giờ hay 4 giây? Sửa thành 4 giờ.

**Đáp án:** **4 giây**. Sửa thành:

```promql
predict_linear(node_filesystem_avail_bytes[6h], 4 * 3600)
```

`[6h]` là lịch sử nhìn lại, `4*3600` là horizon dự báo. Hai tham số này không thay thế nhau.

### Bài 9 — Đọc giá trị âm sau dự báo

Forecast available space sau 4 giờ là `-3 GiB`. Có phải sẽ tồn tại “ổ đĩa âm”?

**Đáp án:** không. Ngoại suy tuyến tính đi qua mốc 0 nên giá trị âm biểu thị **nguy cơ cạn trước horizon** trong điều kiện trend giữ nguyên. Cần kiểm tra mức hiện tại, slope và workload; không đặt alert `<0` trên forecast đã clamp về 0.

### Bài 10 — Counter và Gauge

Một engineer dùng `predict_linear(http_requests_total[1h],3600)` để dự báo traffic một giờ tới. Vấn đề là gì?

**Đáp án:** Counter tăng tích lũy và có reset, dự báo mức tích lũy không phải là dự báo **traffic rate** có ngữ nghĩa vận hành. Dùng `rate(Counter[5m])` để đo requests/giây và chọn mô hình/metric phù hợp nếu cần dự báo rates; khi dùng một derived Gauge phải kiểm chứng đặc tính cửa sổ và noise.

### Bài 11 — Vì sao cần hai mẫu?

Một Pod mới chỉ có một sample `queue_depth=100` trong `[10m]`. `predict_linear(queue_depth[10m],600)` có kết quả đáng tin không?

**Đáp án:** không đủ dữ liệu để fit đường thẳng, hàm không thể tạo dự báo từ một float sample. Không tự biến output rỗng thành 0; kiểm tra scrape availability, age và chờ đủ mẫu khi cần.

### Bài 12 — Dự báo từ dữ liệu sai ngữ nghĩa

Một volume được dọn log mỗi đêm, `avail_bytes` giảm suốt ngày nhưng tăng vọt lúc 23:00. Dự báo tuyến tính `[24h]` có ổn không?

**Đáp án:** có thể sai vì **chu kỳ cleanup** làm dữ liệu không tuân theo một trend tuyến tính duy nhất. Chọn window phản ánh đoạn đang quan tâm, dùng alert raw low threshold và xác minh kế hoạch cleanup; nếu cần forecast mùa vụ, dùng mô hình phù hợp ngoài PromQL hoặc hệ thống dự báo chuyên dụng.

### Bài 13 — Gate để không nhầm forecast

Vì sao alert nên ghép `predict_linear(avail[6h],14400)<0` với `deriv(avail[6h])<0`?

**Đáp án:** nó giới hạn sự kiện vào các series forecast dưới 0 **và** slope có xu hướng giảm. Tuy nhiên, cả hai đều dựa trên **cùng tập lịch sử**, không phải hai bằng chứng độc lập về tính chính xác của mô hình. Cần thêm raw available threshold và kiểm tra nhãn khớp.

### Bài 14 — Hàm làm mượt

Một người thay `predict_linear(avail[6h],3600)` bằng `double_exponential_smoothing(avail[6h],0.2,0.1)` và tuyên bố vẫn đang dự báo 1 giờ. Đúng không?

**Đáp án:** **không**. Đối số 0,2 là smoothing factor, 0,1 là trend factor, không phải horizon. Hàm trả giá trị đã làm mượt; hơn nữa nó cần **experimental feature flag** theo tài liệu hiện hành.

### Bài 15 — “No data” từ native histogram

Một metric native histogram được đưa trực tiếp vào `round(metric)` nhưng output không có series. Có thể kết luận target đang DOWN?

**Đáp án:** không. `round` bỏ qua histogram samples, nên query không có float input. Kiểm tra raw metric/histogram type, `up` và dùng hàm thích hợp để lấy float statistic trước nếu cần hiển thị.

### Bài 16 — Báo động sai vì làm tròn

Ngưỡng lỗi là 5%. Tỷ lệ raw là 4,96%. Dashboard làm tròn đến một chữ số phần trăm và hiển thị 5,0%. Có được firing alert vì >=5,0% không?

**Đáp án:** không chỉ dựa trên số **đã làm tròn**. Nếu policy là raw error ratio ≥ 5%, giá trị 4,96% vẫn dưới ngưỡng. Giữ raw expression cho alert và hiển thị tỷ lệ được làm tròn như lớp presentation.

### Bài 17 — Forecast không có series

Target bị gỡ khỏi discovery, vì thế `predict_linear(avail[6h],3600)` không còn dự báo sau khi samples trong cửa sổ hết. Alert forecast `<0` không firing. Có kết luận dung lượng an toàn không?

**Đáp án:** **không**. Không có series thì phép so sánh không có đầu vào, không sinh cảnh báo. Cần alert `up` và expected inventory hoặc metric presence, phân biệt không có telemetry với số dự báo dương.

### Bài 18 — Metric khác nhau có đơn vị khác nhau

Một biểu đồ dùng `round(rate(container_cpu_usage_seconds_total[5m]),0.1)` và ghi nhãn “CPU percent”. Sai ở đâu?

**Đáp án:** `rate` của CPU time Counter có đơn vị **CPU cores** (CPU-seconds/second), không phải phần trăm. Có thể hiển thị `0.8 cores`; để tính % cần mẫu số hợp lệ như CPU quota cores hoặc capacity tương ứng và xác minh nhãn, không chỉ nhân/round số mà không hiểu scope.

### Bài 19 — Dự báo tổng service từ nhiều Gauges

Một người viết `predict_linear(sum by(service)(queue_depth)[30m], 600)`. PromQL có hợp lệ không?

**Đáp án:** sai cách đặt range selector trên aggregation. Khi muốn dự báo trên lịch sử của **tổng service**, dùng subquery:

```promql
predict_linear(
  (
    sum by (service) (queue_depth)
  )[30m:30s],
  600
)
```

Cần xác minh query cost, nhãn service, duplicate targets và cách data gaps được xử lý.

### Bài 20 — Thiết kế hai panel quan trọng nhất

Bạn cần hiển thị “dung lượng dự báo sau 4 giờ” trong Grafana. Nên đặt hai hoặc ba panel nào để tránh hiểu nhầm?

**Đáp án gợi ý:** (1) **raw available bytes** theo mountpoint; (2) **forecast 4 giờ** không kẹp để thấy dự báo vượt 0; (3) **telemetry health** `up` và/hoặc panel no-data. Có thể thêm slope `deriv` để người trực đánh giá xu hướng. Ghi rõ đơn vị và lookback window trong tiêu đề.

## 25. Checklist triển khai và tài liệu tham khảo

### Checklist trước khi dùng clamp, round hoặc forecast trong production

- [ ] Metric name, **kiểu Counter/Gauge/Histogram** và đơn vị đã được xác minh từ exporter.
- [ ] Đã biết hàm cần **instant vector** hay **range vector**, scalar boundaries/horizon có đúng kiểu.
- [ ] Các hàm `clamp*` và `ceil/floor/round` chỉ xử lý **float samples**, không tự tác động lên native histograms.
- [ ] Raw metric vẫn được lưu/hiển thị để phân biệt dữ liệu bất thường với kết quả đã kẹp.
- [ ] `clamp(v,min,max)` luôn có `min ≤ max`; có kiểm tra trường hợp min>max và NaN/Infinity khi cần.
- [ ] Không dùng clamp để chữa lỗi đơn vị (fraction vs cores, bytes vs GiB, seconds vs hours).
- [ ] `ceil` chỉ dùng khi có lý do phải **làm tròn lên**, không thay một cơ chế autoscaling/cooldown.
- [ ] `floor` được hiểu đúng với **số âm**, không nhầm với truncation.
- [ ] `round(v,to_nearest)` chọn đúng **bước làm tròn**, quy tắc tie và độ chính xác mong muốn.
- [ ] Chỉ làm tròn **sau** khi tính tỷ lệ/aggregate; alert và SLO dựa trên biểu thức chưa làm tròn.
- [ ] `predict_linear` được dùng với **Gauge có ít nhất hai float samples**, không dùng trực tiếp với Counter.
- [ ] Horizon `t` được ghi bằng **giây**; `W` là lịch sử, không phải khoảng tương lai.
- [ ] Đã thử nhiều window/horizon và đánh giá tính tuyến tính, seasonality, outliers, cleanup, rolling deployments.
- [ ] Các nhãn `job/instance/device/mountpoint/service` được kiểm tra để không tổng hợp trùng hoặc dự báo nhầm nguồn.
- [ ] Dự báo âm được hiểu là **ngoại suy vượt 0**, không phải đo đạc âm thực tế.
- [ ] Alert forecast dùng **raw forecast** và có `for`/slope gate phù hợp, bổ sung alert available thấp độc lập.
- [ ] Có alert riêng cho `up=0`, **metric bắt buộc thiếu khi UP**, expected target mất và tình huống forecast không có input.
- [ ] Không dùng `or vector(0)` để che telemetry No data hoặc dự báo không đủ mẫu.
- [ ] Nếu dùng `double_exponential_smoothing`, đã xác minh **Prometheus version + experimental feature flag**, không nhầm hai hệ số với forecast horizon.
- [ ] Recording rules được kiểm tra `promtool check rules` và test logic trên dữ liệu đại diện; không chỉ dựa vào cú pháp PASS.
- [ ] Grafana phân biệt raw/derived/forecast rõ bằng tiêu đề, đơn vị, legend và lựa chọn instant/range.
- [ ] Có runbook và regression test cho các ca threshold, giá trị âm, zero traffic, missing series, histogram, counter reset và thay đổi hạ tầng.

### Tài liệu chính thức

- **Prometheus — Query functions:** https://prometheus.io/docs/prometheus/latest/querying/functions/
- **Prometheus — Query basics:** https://prometheus.io/docs/prometheus/latest/querying/basics/
- **Prometheus — Operators and vector matching:** https://prometheus.io/docs/prometheus/latest/querying/operators/
- **Prometheus — Recording rules:** https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/
- **Prometheus — Alerting rules:** https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/
- **Prometheus — Unit testing for rules:** https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/
- **Prometheus — Native histogram semantics:** https://prometheus.io/docs/specs/native_histograms/
- **Prometheus — Metric types:** https://prometheus.io/docs/concepts/metric_types/

Tài liệu PromQL thay đổi theo phiên bản, đặc biệt với native histograms và hàm thử nghiệm. Trước khi đưa query vào production, đối chiếu phiên bản Prometheus thực tế và kiểm tra `/api/v1/query` cùng raw time series. Một hàm tồn tại trong tài liệu **latest** không có nghĩa server đang chạy đã hỗ trợ hàm đó.

**Kết luận:** `clamp` giới hạn cách biểu diễn giá trị, `ceil`/`floor`/`round` thay mức độ chi tiết của con số, và `predict_linear` ngoại suy một **Gauge** từ dữ liệu lịch sử đến một horizon tính bằng giây. Chúng không tự xác nhận dữ liệu đầu vào đúng, không chữa missing labels, không làm mới samples đã stale và không bảo đảm tương lai sẽ theo đường thẳng. Khi kết hợp **metric contract → PromQL đúng kiểu và đơn vị → labels đúng → kiểm tra no-data → alert raw → Grafana có chú thích**, các hàm giới hạn/làm tròn/dự báo trở thành công cụ hữu ích cho vận hành Prometheus, quản lý capacity, recording/alerting rules và xử lý hiệu năng/cardinality thay vì nguồn gốc của những dashboard dễ gây ngộ nhận.
