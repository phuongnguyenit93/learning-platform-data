# irate và khác biệt với rate khi dữ liệu biến động nhanh

## Mục tiêu bài học

Bài thuộc chương **Hàm PromQL** trong module **OBSERVABILITY_METRICS_PROMETHEUS**. Khi Prometheus liên tục scrape các Counter từ exporter, dịch vụ Spring Boot hoặc những thành phần hạ tầng, chúng ta thường muốn trả lời hai câu hỏi gần giống nhưng **không giống nhau**:

- *Trong vài phút vừa qua, tốc độ xử lý trung bình là bao nhiêu?*
- *Ở khoảng giữa hai mẫu mới nhất, tốc độ đang tăng hoặc giảm mạnh đến mức nào?*

Hàm `rate()` phù hợp với câu hỏi thứ nhất. Hàm `irate()` giúp quan sát câu hỏi thứ hai, nhất là trên biểu đồ của những Counter biến động nhanh. Chọn sai hàm có thể làm đồ thị mất spike, tạo cảnh báo rung liên tục, hoặc khiến việc kiểm tra reset Counter trở nên khó hiểu.

Sau bài này, bạn có thể:

1. Mô tả chính xác **kiểu đầu vào/đầu ra** và công thức ý niệm của `rate(v range-vector)` và `irate(v range-vector)`.
2. Giải thích vì sao `irate(metric[5m])` **chỉ dùng hai mẫu mới nhất** có trong cửa sổ, không lấy trung bình 5 phút.
3. Phân tích sự khác nhau về độ nhạy với spike, độ mượt, scrape gap, missing samples, interval và query step.
4. Hiểu cách cả hai xử lý **Counter reset** và vì sao phải áp dụng `rate/irate` **trước khi tổng hợp** nhiều series.
5. Biết khi nào dùng `irate` trên Grafana và khi nào ưu tiên `rate` cho recording rules, alerting rules và những quyết định SLO.
6. Đọc các trường hợp Counter ít thay đổi, Counter sau restart, native histograms và các vector đầu vào không đủ hai mẫu.
7. Thực hành với dữ liệu mẫu, truy vấn PromQL có thể dùng ngay, cách kiểm tra kết quả bằng API và một runbook xử lý lỗi.

**Trọng tâm:** Đây là bài về **tốc độ Counter trên thời gian**, không phải cách đo biến thiên Gauge, tính tổng requests tuyệt đối hoặc toàn bộ các hàm range-vector trong PromQL.

## 1. Từ Counter đến tốc độ trên giây

Counter là metric tích lũy: trong một vòng đời của nguồn, giá trị nhìn chung chỉ tăng; nó có thể giảm khi nguồn **reset**, thường do ứng dụng khởi động lại. Ví dụ:

```text
# HELP http_requests_total Total processed HTTP requests.
# TYPE http_requests_total counter
http_requests_total{job="api",instance="api-a:8080",code="200"} 1350
http_requests_total{job="api",instance="api-b:8080",code="200"} 2960
```

Giá trị 1.350 không có nghĩa ứng dụng hiện xử lý 1.350 requests/s. Nó là số request tích lũy của một Counter. Muốn có tốc độ, cần so sánh các giá trị ở những thời điểm khác nhau.

Ví dụ đơn giản:

| Thời điểm | Counter `http_requests_total` |
| --- | ---: |
| 10:00:00 | 100 |
| 10:00:15 | 130 |
| 10:00:30 | 160 |

Trong mỗi khoảng 15 giây, Counter tăng 30. Tốc độ quan sát được là:

\[
\frac{130-100}{15}=2\ \text{requests/giây}
\]

Trong thực tế, Prometheus dùng các thuật toán của `rate()` và `irate()` để tính tốc độ có xem xét thời gian sample và reset, thay vì người vận hành tự viết phép trừ giữa hai giá trị ở hai timestamp.

### Mô hình thu thập liên quan

```mermaid
flowchart LR
    A["Ứng dụng / Exporter<br/>Counter tích lũy"] --> B["Prometheus scrape<br/>mỗi 15s"]
    B --> C[("TSDB<br/>các sample theo thời gian")]
    C --> D["rate(counter[5m])<br/>mức trung bình cửa sổ"]
    C --> E["irate(counter[5m])<br/>hai sample gần nhất"]
    D --> F["Recording / alerting<br/>Grafana xu hướng"]
    E --> G["Grafana<br/>đồ thị tốc độ tức thời"]
```

Counter chỉ có ích khi **metric name, labels và ngữ nghĩa** ổn định. Nếu một ứng dụng xuất tốc độ hiện tại như Gauge nhưng bị đặt tên `*_total`, cả `rate` và `irate` đều có thể diễn giải sai dữ liệu. Trước khi chọn hàm, phải xác nhận nguồn thật sự là Counter.

## 2. Cú pháp và kiểu kết quả

Hai hàm nhận **range vector** và trả **instant vector**:

```promql
rate(v range-vector)
irate(v range-vector)
```

Ví dụ với một Counter ứng dụng:

```promql
rate(http_requests_total{job="api"}[5m])
irate(http_requests_total{job="api"}[5m])
```

| Phần biểu thức | Ý nghĩa |
| --- | --- |
| `http_requests_total` | Tên metric Counter |
| `{job="api"}` | Chọn các series của job |
| `[5m]` | Cửa sổ xem xét samples trong 5 phút trước thời điểm đánh giá |
| `rate(...)` | Tốc độ tăng trung bình theo **giây**, có xử lý reset và ngoại suy biên cửa sổ |
| `irate(...)` | Tốc độ tăng theo **giây** dựa trên **hai sample mới nhất** trong cửa sổ, có xử lý reset |
| Kết quả | Instant vector, mỗi series phù hợp trả một tốc độ float tại thời điểm truy vấn |

Với input có nhãn `job`, `instance`, `code`, cả hai hàm thường giữ các nhãn đó để phân biệt từng series trong output.

Giá trị `2.5` từ một trong hai hàm nghĩa là **2,5 events/giây** trong ngữ nghĩa ước lượng của hàm, không phải 2,5 events đã xảy ra trong cả cửa sổ 5 phút.

### 2.1. `[5m]` không phải bước vẽ biểu đồ

**Range selector** `[5m]` xác định khoảng dữ liệu lịch sử để hàm có thể tìm samples. Với `irate()`, nó chỉ xác định *phạm vi tìm hai mẫu gần nhất*, không quy định phải lấy trung bình 5 phút.

**Query step**, ví dụ 15s, 30s hoặc 1m khi Grafana gọi `query_range`, xác định **khoảng cách giữa những thời điểm đánh giá biểu thức**. Ở mỗi step, Prometheus đọc cửa sổ riêng tính lùi từ step đó.

**Scrape interval**, ví dụ 15s, xác định lịch exporter được gọi để lấy metrics. Nó khác cả range selector và query step.

### 2.2. Range vector cần ít nhất hai sample

`rate` và `irate` không thể ước lượng tốc độ cho một series nếu cửa sổ chỉ có **0 hoặc 1 sample phù hợp**. Series đó thường **không có phần tử kết quả**, chứ không được trả như một tốc độ 0.

Ví dụ:

```promql
irate(http_requests_total[1s])
```

Với một job scrape mỗi 15 giây, cửa sổ 1 giây gần như không bao giờ chứa hai samples, nên kết quả thường rỗng. Không giải quyết bằng phép `or vector(0)` vô điều kiện: series vắng mặt và tốc độ bằng 0 mang ý nghĩa khác nhau.

## 3. `rate()`: tốc độ trung bình trên cửa sổ

Theo tài liệu Prometheus, `rate(v)` tính **tốc độ tăng trung bình trên giây** của Counter trong cửa sổ, hiệu chỉnh những lần reset và **ngoại suy về hai đầu cửa sổ** để xử lý scrape không trùng biên hoặc bị bỏ lỡ.

Ví dụ:

```promql
rate(http_requests_total{job="api"}[5m])
```

Tư duy gần đúng khi Counter tăng đều, không reset, có scrape đúng lịch:

\[
\text{rate}\approx
\frac{\text{mức tăng Counter trong cửa sổ}}{\text{thời gian quan sát}}
\]

**Đây chỉ là trực giác, không phải thuật toán đầy đủ.** Prometheus không đơn giản lấy `(last-first)/5m` cho mọi trường hợp: nó xét reset và dùng cơ chế extrapolation tùy khoảng cách thực giữa samples và biên cửa sổ. Nếu cần kiểm tra từng giá trị chính xác, phải so sánh với truy vấn thật tại cùng evaluation timestamp.

### Vì sao `rate` thường mượt hơn?

Một cửa sổ 5 phút có nhiều samples từ một Counter tăng đều xen kẽ một spike ngắn. `rate` tính tốc độ dựa trên biến thiên của **cả khoảng**, nên một spike ngắn được phân bổ trong thời gian lớn hơn. Biểu đồ cho thấy xu hướng tải thay vì phản ứng quá mạnh với từng khoảng scrape nhỏ.

Điều này phù hợp với:

- Recording rules cung cấp tốc độ theo phút để nhiều dashboard cùng dùng.
- Alerting rules có ngưỡng ổn định và `for` nhằm hạn chế báo động ngắt quãng.
- Dữ liệu traffic hoặc error Counter ít thay đổi, có nhiều khoảng Counter đứng yên.
- Phân tích SLI/SLO, error budget burn-rate hay capacity trên cửa sổ đã được chọn phù hợp.

**Đổi lại:** Một spike rất ngắn có thể bị làm phẳng; `rate` của cửa sổ quá dài có thể che các thay đổi tức thời. Đây là đánh đổi cố ý khi cần tín hiệu ổn định.

### `increase` liên quan thế nào?

`increase(counter[5m])` biểu diễn mức tăng ước tính trong cửa sổ. Theo Prometheus, nó tương đương về ý nghĩa với `rate(counter[5m])` nhân với số giây của cửa sổ. `rate` thường được khuyên dùng trong recording rules để các kết quả luôn theo đơn vị **mỗi giây**; `increase` thích hợp khi muốn diễn đạt số events tăng trong một khoảng cho mục đích đọc báo cáo.

```promql
rate(http_requests_total[5m])
increase(http_requests_total[5m])
```

Đừng kỳ vọng `increase` luôn là một số nguyên: extrapolation tại biên có thể làm nó có phần thập phân dù Counter gốc tăng bằng số nguyên.

## 4. `irate()`: tốc độ dựa trên hai mẫu gần nhất

`irate(v)` tính **tốc độ tăng tức thời trên giây** dựa trên **hai sample mới nhất** trong cửa sổ. Nó cũng nhận biết Counter reset giữa hai sample.

Ví dụ:

```promql
irate(http_requests_total{job="api"}[5m])
```

Trong trường hợp hai sample float, không có reset:

\[
\text{irate}=\frac{c_{\text{latest}}-c_{\text{previous}}}
{t_{\text{latest}}-t_{\text{previous}}}
\]

Thời gian được tính theo **giây** từ timestamp thực của hai samples, không nhất thiết bằng cấu hình `scrape_interval` nếu có scrape bị trễ/bỏ lỡ.

### Ví dụ tại một thời điểm

Giả sử một Counter có:

| Thời gian | Giá trị |
| --- | ---: |
| 10:04:00 | 1.000 |
| 10:04:15 | 1.015 |
| 10:04:30 | 1.030 |
| 10:04:45 | 1.045 |
| 10:05:00 | 1.120 |

Ở 10:05:00, hai sample mới nhất là 1.045 và 1.120, cách nhau 15 giây:

\[
\text{irate}=\frac{1120-1045}{15}=\boxed{5\ \text{requests/giây}}
\]

`irate(metric[5m])` trả tốc độ **5/s** ở thời điểm này, miễn là năm sample thuộc cùng một series và không có reset cần hiệu chỉnh. Dù viết `[5m]`, giá trị 5/s đến từ **khoảng 15 giây cuối**.

### Vì sao `irate` nhạy với biến động nhanh?

Nếu phần lớn thời gian tải là 1 request/s, nhưng trong khoảng 15 giây cuối tải tăng lên 5 requests/s, `irate` phản ánh ngay khoảng mới nhất. `rate[5m]` sẽ còn ảnh hưởng từ những khoảng trước, cho kết quả trung bình thấp hơn.

`irate` phù hợp để **quan sát biến động** của Counter nhanh trên Grafana, đặc biệt khi muốn thấy spike ngắn, thay đổi sau rollout hoặc phân bố burst trong hệ thống network/HTTP.

**Không nhầm “tức thời” với phép đo liên tục:** giữa hai lần scrape có thể xảy ra nhiều đợt tăng/giảm, nhưng `irate` chỉ biết **mức tăng của Counter giữa hai mẫu**. Nếu scrape mỗi 30 giây, `irate` không biết chính xác sự kiện diễn ra ở giây nào trong 30 giây đó.

### Tăng `[5m]` lên `[30m]` không làm mượt `irate`

```promql
irate(http_requests_total[5m])
irate(http_requests_total[30m])
```

Khi **hai sample cuối** đều nằm trong cả hai cửa sổ, hai biểu thức dùng **cùng hai sample** và thường trả cùng tốc độ. Cửa sổ lớn chỉ giúp tìm đủ hai mẫu trong tình huống scrape thưa/mất sample, nhưng có thể khiến hàm dựa trên **hai mẫu đã cũ**.

Đây là khác biệt căn bản với:

```promql
rate(http_requests_total[5m])
rate(http_requests_total[30m])
```

Với `rate`, thay đổi cửa sổ làm thay đổi dữ liệu dùng để tính tốc độ trung bình, độ mượt và độ trễ phản ứng.

## 5. Bảng so sánh `rate` và `irate`

| Tiêu chí | `rate(counter[5m])` | `irate(counter[5m])` |
| --- | --- | --- |
| Mục tiêu | Tốc độ tăng trung bình/giây | Tốc độ tăng theo hai sample mới nhất/giây |
| Dữ liệu dùng | Các samples phù hợp trong cửa sổ | **Hai sample cuối** của cửa sổ |
| Counter reset | Tự động điều chỉnh | Tự động điều chỉnh cho hai mẫu được dùng |
| Ngoại suy biên | Có, theo quy tắc Prometheus | Không dùng ngoại suy toàn cửa sổ như `rate` |
| Khi traffic có burst | Mượt hơn, spike thường thấp hơn | Nhạy hơn, nhìn thấy spike giữa hai scrapes |
| Khi traffic thấp/thưa | Thường ổn định hơn | Dễ xuất 0 xen kẽ đỉnh ngắn |
| Tác dụng khi tăng cửa sổ | Làm thay đổi mức trung bình và độ mượt | Không tự làm mượt; chủ yếu đổi phạm vi tìm hai mẫu |
| Alert với `for` | **Thường ưu tiên** | Dễ rung/reset `for` vì thay đổi nhanh |
| Recording rule dùng làm chỉ số dài hạn | **Thường ưu tiên** | Chỉ chọn khi thực sự cần định nghĩa tốc độ gần nhất |
| Đồ thị chi tiết lúc tải biến động nhanh | Có thể bỏ qua spike ngắn | **Hữu ích**, nếu query step đủ chi tiết |
| Yêu cầu dữ liệu | Ít nhất hai mẫu trong cửa sổ | Ít nhất hai mẫu trong cửa sổ |
| Đơn vị output | Counter units/giây | Counter units/giây |
| Đầu vào phù hợp | Counter (float/native histogram) | Counter (float/native histogram) |

Không có hàm nào “đúng hơn” tuyệt đối. Chúng đo **hai khái niệm tốc độ khác nhau** và phục vụ câu hỏi vận hành khác nhau.

## 6. Minh họa spike theo một chuỗi samples

Giả sử scrape mỗi 15 giây, Counter tăng đều 15 requests/lần (1/s), rồi tăng đột biến 75 requests trong một kỳ (5/s), sau đó quay về 15 requests/lần:

| Thời điểm so với mốc | Counter | Mức tăng kể từ sample trước | Tốc độ cặp samples gần nhất |
| --- | ---: | ---: | ---: |
| 0s | 100 | — | — |
| 15s | 115 | +15 | 1/s |
| 30s | 130 | +15 | 1/s |
| 45s | 145 | +15 | 1/s |
| 60s | 220 | **+75** | **5/s** |
| 75s | 235 | +15 | 1/s |
| 90s | 250 | +15 | 1/s |

```mermaid
flowchart LR
  A["0–45s<br/>tốc độ ≈ 1/s"] --> B["45–60s<br/>burst ≈ 5/s"]
  B --> C["60–90s<br/>tốc độ ≈ 1/s"]
  A -.-> D["rate [1m]<br/>gộp nhiều mẫu"]
  B -.-> D
  C -.-> D
  B --> E["irate khi t=60s<br/>5/s"]
  C --> F["irate khi t=90s<br/>1/s"]
```

**Ở t = 60s:** `irate` sử dụng cặp (45s,60s), nên trả 5/s.

**Ở t = 90s:** `irate` sử dụng cặp (75s,90s), nên trả 1/s. Nhưng cửa sổ 1 phút kết thúc tại 90s vẫn chứa các samples quanh spike, do đó `rate(counter[1m])` có thể còn lớn hơn 1/s. Giá trị `rate` chính xác còn phụ thuộc quy tắc chọn mẫu và ngoại suy ở biên; không nên tính bằng phép `(last-first)/60` cứng nhắc.

**Chi tiết biên quan trọng:** Với range selector, khoảng là **mở ở đầu và đóng ở cuối**: tại thời điểm t, cửa sổ `[1m]` tương ứng (t−60s, t]. Sample đúng ở biên trái bị loại. Ví dụ t=90s, sample t=30s không thuộc cửa sổ; chỉ các samples sau 30s tới 90s được xem xét.

Với spike rất ngắn nằm *giữa hai lần scrape*, cả hai hàm có thể không phân biệt được diễn biến nội bộ. `irate` nhạy hơn với **mức tăng giữa hai sample**, không phải phép đo mọi dao động liên tục của hệ thống.

## 7. Scrape interval, range selector và query step

Để diễn giải biểu đồ đúng, hãy tách ba “đồng hồ”:

| Tham số | Ví dụ | Điều nó thay đổi |
| --- | --- | --- |
| `scrape_interval` | 15s | Tần suất Prometheus thu thập Counter từ target |
| Range selector | `[5m]` | Khoảng các samples quá khứ được đưa cho hàm |
| Query step | 30s | Khoảng cách giữa các thời điểm biểu thức được tính khi vẽ range query |
| `evaluation_interval` | 30s | Tần suất Prometheus đánh giá recording/alerting rules |
| Grafana refresh | 10s | Lịch dashboard tải lại dữ liệu; **không tự tạo thêm samples scrape** |

### 7.1. Nếu scrape 15s nhưng query step 1m

Giả sử tốc độ `irate` lên 5/s tại t=60s rồi trở về 1/s tại t=75s. Nếu Grafana tính biểu thức mỗi 1 phút nhưng các điểm không rơi đúng đoạn spike, biểu đồ **có thể bỏ lỡ spike**, dù dữ liệu gốc đã được scrape.

Đây là một kiểu **aliasing**: biến động diễn ra nhanh hơn độ phân giải biểu đồ. Chọn `min interval`/step phù hợp nếu muốn quan sát tốc độ ngắn hạn. Tuy vậy, tăng số điểm trên biểu đồ không tạo ra thông tin nằm giữa các lần scrape; dữ liệu thời gian vẫn bị giới hạn bởi scrape interval.

### 7.2. Nếu scrape bị trễ hoặc mất mẫu

Giả sử sample mới nhất ở t=75s, sample trước ở t=45s (t=60s bị mất). `irate` dựa trên **30 giây thực** giữa hai timestamp. Nó không mặc định khoảng cách là 15s.

Mức tăng Counter = 60, khoảng cách 30 giây:

\[
\text{irate} = 60/30 = 2\ \text{requests/giây}
\]

Điều này không chứng minh traffic thật giữ đều 2/s suốt 30 giây. Nó chỉ là mức tăng ròng giữa hai lần thu thập.

### 7.3. Chọn cửa sổ đủ hai mẫu, có dư địa cho jitter

Nếu `scrape_interval=15s` thì `[15s]` rất dễ chỉ chứa một sample hoặc không có sample do biên cửa sổ/jitter. Chọn khoảng **nhiều lần scrape interval** để giảm nguy cơ thiếu hai mẫu, ví dụ `[1m]` hoặc `[5m]` tùy mục tiêu.

Không có một giá trị cửa sổ cố định tối ưu cho mọi job. Khi scrape 60s, cửa sổ 1m thường không đáng tin cho `rate/irate` vì nguy cơ thiếu hai mẫu. Ngược lại, dùng `irate[30m]` chỉ để đảm bảo hai sample có thể che vấn đề target thực tế đã ngừng scrape nhiều phút.

### 7.4. Grafana và `$__rate_interval`

Trong dashboard dùng Prometheus, Grafana thường có biến `$__rate_interval` được tính từ độ phân giải panel và scrape interval phù hợp. Nó giúp chọn **range selector đủ dài cho tính rate** trong nhiều tình huống.

Ví dụ:

```promql
rate(http_requests_total{job="api"}[$__rate_interval])
irate(http_requests_total{job="api"}[$__rate_interval])
```

Đây là **cú pháp biến của Grafana**, không phải PromQL thuần mà Prometheus expression browser hiểu trực tiếp. Khi dùng `irate`, dù range được mở rộng bởi `$__rate_interval`, hàm vẫn chỉ dùng hai sample mới nhất. Vì vậy `$__rate_interval` giúp hạn chế “thiếu hai mẫu” nhưng **không tự làm mượt irate**.

Nếu cần tính mức trung bình ổn định trong khoảng 5 phút để làm alert, viết rõ `rate(counter[5m])` trong rule thay vì phụ thuộc biến dashboard.

## 8. Counter reset: cả hai hàm xử lý được, nhưng khác phạm vi

Một Counter có thể giảm khi process restart. Đây là tình huống **hợp lệ**, không phải bằng chứng Counter sai:

| Thời điểm | Giá trị Counter | Diễn giải |
| --- | ---: | --- |
| t = 0s | 890 | Đang chạy bình thường |
| t = 15s | 910 | Tăng 20 |
| t = 30s | 4 | Process restart, Counter trở về 0 rồi tăng lên 4 |
| t = 45s | 20 | Tăng tiếp 16 |

Nếu lấy `(20-890)/45` sẽ nhận một tốc độ âm, vô nghĩa với Counter. Prometheus hiểu một lần giá trị giảm là **dấu hiệu counter reset** và điều chỉnh tốc độ tương ứng.

### 8.1. `irate` khi cặp mẫu mới nhất chứa reset

Ở t = 30s, cặp mới nhất là (910, 4). Counter giảm nên `irate()` coi đây là reset và dùng phần tăng sau reset quan sát được. Với ví dụ, tốc độ ước tính là:

\[
\frac{4}{15}\approx 0{,}267\ \text{events/giây}
\]

**Cảnh báo về khả năng quan sát:** Nếu process reset và tăng nhiều lần **giữa hai lần scrape**, Prometheus không biết chính xác mọi sự kiện bị mất trong đoạn không quan sát được. Thuật toán sửa reset chỉ dựa trên những samples đã thu; `irate` không thể tái tạo lịch sử xảy ra giữa hai lần scrape.

Ở t = 45s, cặp (4,20) không còn reset và `irate=(20-4)/15≈1,067/s`.

### 8.2. `rate` kiểm tra reset trong toàn bộ cửa sổ

`rate(counter[5m])` nhận nhiều mẫu trong cửa sổ; nó tính mức tăng có điều chỉnh những lần giảm do reset đã được quan sát, và áp dụng ngoại suy biên khi cần.

Do đó, `rate` thường ổn định hơn cho việc theo dõi Counter sau các restart không đồng bộ của nhiều instances. Tuy nhiên, nếu một job thường xuyên restart vì lỗi, `rate` không được dùng để **che giấu restart**. Cần theo dõi thêm uptime/start-time metrics, `up` và `resets(counter[...])` khi phù hợp.

Ví dụ:

```promql
resets(http_requests_total{job="api"}[1h])
```

`resets` đếm số lần counter reset được **phát hiện trong các samples** của cửa sổ 1 giờ. Nó không đảm bảo đếm được mọi restart thực tế, nhất là khi ứng dụng khởi động lại nhiều lần giữa hai scrapes.

### 8.3. Nếu giá trị giảm không phải reset thật

Ví dụ một hệ thống xuất “số job đang chờ” là Gauge nhưng đặt tên `jobs_total`, hoặc exporter cộng số Counter từ nhiều backend không nhất quán. Khi giá trị giảm, `rate/irate` có thể diễn giải thành reset rồi tạo spike giả.

**Sửa ở nguồn:** dùng Gauge cho queue depth, Counter cho số events tích lũy có reset rõ, và giữ bộ nhãn ổn định. Chỉ chọn giữa `irate` và `rate` sau khi **ngữ nghĩa Counter** đã đúng.

## 9. Luôn tính `rate/irate` trước `sum`

Một sai lầm điển hình là tổng hợp Counter của nhiều instances trước khi tính tốc độ. Nếu các instances restart không cùng thời điểm, tổng Counter có thể biến động trái với reset của từng source.

**Đúng:**

```promql
sum by (job) (
  rate(http_requests_total{job="api"}[5m])
)

sum by (job) (
  irate(http_requests_total{job="api"}[5m])
)
```

Mỗi Counter được điều chỉnh reset **theo series gốc** rồi mới tổng hợp tốc độ của các instances.

**Sai ý tưởng:**

```promql
rate(
  sum by (job) (http_requests_total{job="api"})[5m]
)
```

Cú pháp trên **không hợp lệ trực tiếp trong PromQL** vì range selector `[5m]` sau một aggregation expression không phải range selector trên vector selector; muốn tạo range vector từ biểu thức cần dùng **subquery**. Nhưng ngay cả khi viết hợp lệ bằng subquery, đó vẫn là **sai thứ tự về ngữ nghĩa reset**.

Ví dụ cú pháp hợp lệ nhưng thường **không nên dùng** cho Counter của nhiều instances:

```promql
rate(
  (sum by (job) (http_requests_total{job="api"}))[5m:15s]
)
```

Ở đây tổng Counter của các instances được đánh giá trước rồi mới tính `rate` trên chuỗi tổng, khiến một instance reset có thể bị che bởi tăng trưởng của các instance khác, và việc một instance xuất hiện/biến mất có thể bị hiểu nhầm là reset của toàn bộ nhóm.

Vì vậy, hãy giữ quy tắc:

```text
rate(từng Counter)  → sum(tốc độ)
irate(từng Counter) → sum(tốc độ)
```

Quy tắc này cũng áp dụng khi nhóm theo `service`, `code`, `route`, `namespace`, `cluster` hoặc những nhãn khác. Ví dụ:

```promql
sum by (service, route) (
  rate(http_requests_total{job="checkout"}[5m])
)

sum by (service, route) (
  irate(http_requests_total{job="checkout"}[5m])
)
```

**Chi phí điều tra:** Khi aggregate toàn service làm một tốc độ tăng đột biến, hãy xem biểu đồ **per-instance** trước khi kết luận cả hệ thống đều bị quá tải. Nhãn `instance`, `pod` hoặc `route` còn giữ ở đầu ra hàm giúp biết nguồn của spike.

## 10. Tại sao `irate` không thích hợp cho hầu hết alert có `for`?

Giả sử team muốn cảnh báo khi tốc độ HTTP lỗi vượt 10 requests/s liên tục trong 5 phút. Một lựa chọn vội vàng:

```yaml
groups:
  - name: api-alerts
    rules:
      - alert: ApiErrorsFast
        expr: |
          sum(irate(http_requests_total{
            job="api",code=~"5.."
          }[5m])) > 10
        for: 5m
```

Vì `irate` chỉ dựa vào hai lần scrape gần nhất, kết quả có thể nhảy từ 15/s sang 2/s rồi lại lên 20/s, dù mức lỗi trung bình kéo dài đang nghiêm trọng.

Khi một lần rule evaluation cho kết quả thấp hơn ngưỡng, điều kiện alert không còn liên tục, khiến `for: 5m` có thể phải bắt đầu đếm lại. Ngưỡng cảnh báo rung và bị chậm hoặc không firing đúng kỳ vọng.

**Cách khuyến nghị cho alert ổn định:**

```yaml
groups:
  - name: api-alerts
    interval: 30s
    rules:
      - alert: ApiErrorRateHigh
        expr: |
          sum by (service) (
            rate(http_requests_total{
              job="api",code=~"5.."
            }[5m])
          ) > 10
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Tốc độ HTTP 5xx của {{ $labels.service }} cao"
```

**Điều kiện:** Ví dụ giả định metric có label `service` và `code`. Nếu exporter/Spring Boot của bạn dùng `status` hoặc nhãn khác, phải sửa selector dựa trên metrics thực. `10` ở đây là 10 errors/giây **trung bình trong cửa sổ 5 phút**, không phải 10 lỗi tổng cộng.

### 10.1. `for` không phải cửa sổ của `rate()`

Hai khoảng thời gian có vai trò khác nhau:

- `rate(metric[5m])`: dùng samples trong **5 phút lịch sử** để tính tốc độ trung bình tại mỗi lần evaluation.
- `for: 5m`: yêu cầu biểu thức cảnh báo giữ trạng thái đúng liên tục trong **ít nhất 5 phút** theo lịch đánh giá của rule.

Do đó, một alert có `rate[5m]` và `for:5m` không đơn giản là “tổng kết chính xác 10 phút trước”. Nó là điều kiện trên một **chuỗi các cửa sổ chồng lấp** được đánh giá theo thời gian.

### 10.2. Khi nào vẫn muốn phát hiện spike rất nhanh?

Nếu mục tiêu là phát hiện bùng nổ lỗi trong một phút, có thể thiết kế cảnh báo dựa trên `rate(...[1m])` hoặc `increase(...[1m])` với ngưỡng và thời gian đánh giá phù hợp, kết hợp alert ổn định trên cửa sổ dài hơn. Điều này có thể khiến cảnh báo nhạy hơn, nên cần kiểm chứng trong thời gian dài để kiểm soát false positives.

Ví dụ minh họa tín hiệu nhanh:

```promql
sum by (service) (
  rate(http_requests_total{code=~"5.."}[1m])
) > 30
```

Nhưng nếu scrape interval là 60s, cửa sổ `[1m]` không đủ mẫu đáng tin. Phải chọn range phù hợp với lịch scrape và mục tiêu độ trễ phát hiện.

**Kết luận vận hành:** `irate` hữu ích cho biểu đồ điều tra biến động nhanh; **`rate` thường tốt hơn cho alerts, recording rules và những ngưỡng quan trọng**. Đây là khuyến nghị thực hành từ tài liệu chính thức của Prometheus, không phải một ràng buộc parser.

## 11. Recording rules và dashboards: xác định đúng hợp đồng ý nghĩa

### 11.1. Recording rule nên ưu tiên `rate` nếu dùng lâu dài

```yaml
groups:
  - name: api-traffic-recording
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{job="api"}[5m])
          )

      - record: service:http_errors:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{
              job="api",code=~"5.."
            }[5m])
          )
```

Tốc độ theo giây trở thành các time series có tên và nhãn thống nhất, thuận tiện cho dashboard, alerting và truy vấn phân tích. Việc ghi rule còn tăng số series trong TSDB; chỉ tạo khi thật sự giúp giảm chi phí truy vấn lặp lại hoặc cần hợp đồng metrics dùng chung.

Nếu một nhóm muốn tạo recording rule tên `service:http_requests:irate5m`, cần ghi rõ rằng **`5m` chỉ là cửa sổ tìm hai samples mới nhất**. Hậu tố dễ gây hiểu nhầm là trung bình 5 phút; cân nhắc đặt tên thể hiện *last-pair rate* hoặc sử dụng trực tiếp trong panel.

### 11.2. So sánh hai đồ thị trên Grafana

Đối với cùng Counter và bộ lọc:

**Panel A — mức trung bình ổn định:**

```promql
sum by (service) (
  rate(http_requests_total{job="api"}[$__rate_interval])
)
```

**Panel B — tốc độ giữa hai samples mới nhất:**

```promql
sum by (service) (
  irate(http_requests_total{job="api"}[$__rate_interval])
)
```

Thiết lập cả hai panel cùng time range và cùng trục `requests/second`. Nếu muốn xem spike ngắn, giảm Grafana query step đến mức phù hợp với scrape interval; không kỳ vọng step 10 phút ghi nhận các đỉnh 15 giây.

**Không áp dụng cùng ngưỡng cho cả hai panel rồi kết luận một panel “sai”:** chúng đo khác nhau. Ví dụ panel A giữ 2/s và panel B có đỉnh 25/s trong một kỳ scrape là điều có thể xảy ra khi lưu lượng có burst.

### 11.3. Counter hiếm thay đổi và độ “gai” của irate

Giả sử một job ghi 1 lỗi mỗi vài phút và được scrape mỗi 15 giây:

- Trong nhiều kỳ liên tiếp, Counter không tăng: `irate≈0`.
- Kỳ ngay sau lỗi, Counter tăng 1: `irate≈1/15 ≈0,067 lỗi/s`.
- Kỳ sau đó không phát sinh lỗi: `irate≈0`.

Dạng đồ thị thường là các spike mảnh. `rate(metric[5m])` phân bổ sự kiện trong cửa sổ, cho xu hướng thấp và ổn định hơn, ví dụ khoảng **một lỗi mỗi vài phút**. Nó thích hợp hơn để báo ngưỡng trên tỷ lệ lỗi dài hạn. Nếu cần hiển thị **tổng số lỗi**, dùng `increase(metric[...])` thay vì gán giá trị `irate` thành số events.

## 12. Tình huống scrape thưa, thiếu mẫu và dữ liệu cũ

`irate` **cần hai samples trong range**, nhưng điều đó chưa bảo đảm hai samples đủ mới để đại diện cho tải **hiện tại**.

### 12.1. Hai samples cũ vẫn nằm trong cửa sổ lớn

Giả sử Prometheus từng scrape Counter tại 10:00:00 và 10:00:15, sau đó exporter mất kết nối. Nếu query tại 10:04:30 với cửa sổ `[5m]` và hai samples vẫn nằm trong cửa sổ, hàm `irate` có thể ước lượng tốc độ từ **hai samples cũ** tùy cách series/staleness được biểu diễn và trạng thái dữ liệu đã lưu.

Điều này không có nghĩa exporter hoạt động tại 10:04:30. Khi target còn active và scrape thất bại, `up` thường bằng 0. Nếu target bị gỡ khỏi discovery, `up` có thể không tồn tại trong instant query. Vì thế, phải kiểm tra **freshness** riêng, không chỉ nhìn đường `irate`.

Một biểu thức điều tra:

```promql
time() - timestamp(http_requests_total{job="api"})
```

Với Counter sample hiện hành, nó cho **tuổi của sample được chọn** theo giây; nếu series đã biến mất/stale khỏi instant vector, biểu thức cũng có thể rỗng. Để đánh giá dữ liệu lịch sử trong range selector, có thể dùng `timestamp(last_over_time(metric[5m]))` trong phiên bản hỗ trợ các hàm tương ứng, nhưng kết quả không thay thế trạng thái scrape.

### 12.2. Phân biệt zero với No data

| Hiện tượng | Giải thích có thể |
| --- | --- |
| `irate=0` | Hai sample Counter cuối bằng nhau, không ghi nhận tăng giữa hai scrapes |
| `rate=0` | Không thấy Counter tăng trong những samples được dùng trong cửa sổ |
| Không có kết quả từ `irate` | Không đủ hai samples, series thiếu/không hợp lệ hoặc input có kiểu mix không hỗ trợ |
| `up=0` | Prometheus biết target nhưng scrape thất bại |
| Không có `up` cho target | Target bị gỡ khỏi discovery, stale hoặc job không được tạo |
| `resets(counter[1h])>0` | Có reset quan sát được trong dữ liệu Counter |

Một lần scrape lỗi không có nghĩa **mọi** series trong `rate[5m]` hay `irate[5m]` lập tức biến mất: các samples lịch sử vẫn có thể nằm trong cửa sổ.

### 12.3. Kiểm tra mức độ đầy đủ của samples

Khi kết quả bất thường, dùng:

```promql
count_over_time(http_requests_total{job="api"}[5m])
```

Nó cho số float samples của mỗi series trong 5 phút. Với native histogram, cần kiểm tra kiểu mẫu và các hàm dành cho histogram; `count_over_time` đếm cả float và histogram samples theo tài liệu hiện hành.

Để xem có đủ hai samples:

```promql
count_over_time(http_requests_total{job="api"}[5m]) >= 2
```

Lưu ý phép so sánh mặc định `>=2` **lọc** những series không đạt, chứ không tự trả sample 0 cho chúng. Không có series đầu vào cũng cho vector rỗng; hãy kiểm tra riêng nguồn target khi cần.

Kiểm tra `scrape_duration_seconds`, `scrape_samples_scraped` và `up` để biết liệu dữ liệu có được lấy đều hay không. Trong môi trường nhiều instances, giữ labels `job`/`instance` khi điều tra trước khi tổng hợp toàn dịch vụ.

## 13. `rate`, `irate` trên classic histogram và native histogram

Bài này chủ yếu nói về float Counter, nhưng hệ thống Prometheus hiện đại có thể dùng **classic histograms** và **native histograms**.

### 13.1. Classic histogram: `_bucket`, `_count`, `_sum` là float series

Một classic histogram có nhiều Counter components:

```text
http_request_duration_seconds_bucket{le="0.1",route="/api"} 400
http_request_duration_seconds_bucket{le="0.5",route="/api"} 920
http_request_duration_seconds_bucket{le="+Inf",route="/api"} 1000
http_request_duration_seconds_count{route="/api"} 1000
http_request_duration_seconds_sum{route="/api"} 187.5
```

Mỗi `_bucket` và `_count` là một float Counter phù hợp cho `rate`/`irate`. Với độ trễ p95 ổn định, thường dùng:

```promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Với biểu đồ cần xem thay đổi tức thời của phân bố, bạn **có thể** thử:

```promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    irate(http_request_duration_seconds_bucket[5m])
  )
)
```

Tuy nhiên kết quả thứ hai dễ rung khi có ít observations trong hai scrapes cuối; các phân vị trên ít dữ liệu thường không đáng tin để đặt ngưỡng SLO. Với classic histogram, giữ nhãn `le` khi aggregation để `histogram_quantile` xác định ranh giới bucket.

**Lưu ý:** `_sum` trong histogram chỉ có ngữ nghĩa Counter khi giá trị quan sát không âm, như thời gian request. Nếu histogram ghi các đại lượng có thể âm, `_sum` có thể giảm và không nên xử lý như Counter thông thường.

### 13.2. Native histogram: hàm áp dụng trên các thành phần histogram

Với **native histogram Counter**, `rate` tính tốc độ tăng của các thành phần histogram trong cửa sổ, còn `irate` dùng **hai histogram samples gần nhất** để tính tốc độ tương ứng.

Ví dụ lấy tốc độ số quan sát từ một native histogram:

```promql
histogram_count(
  rate(http_request_duration_seconds[5m])
)
```

Hoặc biểu đồ nhạy với kỳ scrape cuối:

```promql
histogram_count(
  irate(http_request_duration_seconds[5m])
)
```

Kết quả của `histogram_count(...)` là float instant vector với đơn vị **observations/giây**, nếu metric đầu vào thật sự là native histogram Counter. Không dùng hàm này trực tiếp trên classic `*_bucket` float series rồi kỳ vọng có histogram object.

### 13.3. Trộn float và native histogram samples

Một tình huống phát sinh khi nâng cấp instrumentation hoặc thay giao thức xuất dữ liệu:

- Với `rate()`, nếu một range element chứa **cả float và native histogram samples** trong cửa sổ, element đó có thể bị loại, kèm **warn-level annotation**.
- Với `irate()`, chỉ **hai samples cuối** phải cùng kiểu (đều float hoặc đều histogram). Nếu một sample float, một sample histogram, phần tử bị loại và có cảnh báo mức warn.
- Khi histogram schemas không tương thích, quy tắc chuyển đổi hoặc reset có thể dẫn đến warning hay dữ liệu không được xử lý theo kỳ vọng; cần kiểm tra phiên bản và tài liệu.

Nếu kết quả mất series ngay sau rollout Micrometer/Prometheus nâng cấp sang native histograms, hãy mở query API để xem **warnings/infos** và so sánh các sample types, thay vì chỉ sửa thời gian `[5m]`.

## 14. Khi nào dùng `irate`, khi nào dùng `rate`? Ma trận quyết định

| Nhu cầu | Lựa chọn khuyến nghị | Vì sao |
| --- | --- | --- |
| Biểu đồ chi tiết traffic trong vài phút | `irate`, có đối chiếu `rate` | Nhạy với tăng giảm giữa hai scrapes |
| Biểu đồ request rate toàn service ổn định | `rate` | Làm mượt biến động ngắn |
| Alert HTTP errors trong 5–15 phút | **`rate`** | Hạn chế rung, phù hợp `for` |
| Recording rule dùng chung cho Grafana/alert | **`rate`** | Đơn vị/semantics ổn định, dễ chia sẻ |
| SLO error budget burn rate | **`rate`** trên các cửa sổ đã thiết kế | Đo tỷ lệ lỗi theo khoảng có ý nghĩa |
| Counter chỉ tăng một lần mỗi vài phút | `rate` hoặc `increase` | `irate` tạo các spike thưa |
| Phân tích burst sau rollout ngắn hạn | `irate` song song `rate` | So sánh biến động mới nhất với nền trung bình |
| Muốn số sự kiện tăng trong 1 giờ | `increase` | Không gọi tốc độ trên giây là “số sự kiện” |
| Muốn mức tăng/giảm của Gauge | `delta`, `deriv` hoặc đo Gauge trực tiếp | Không dùng `irate` như Counter |
| Muốn xác minh exporter còn hoạt động | `up`, health/freshness | Không dựa riêng vào đường tốc độ |
| Native histogram p95 ổn định | `histogram_quantile` sau `rate` | Tránh rung do hai samples |
| Alert rất nhạy với spike vài kỳ scrape | Thường `rate` cửa sổ ngắn được kiểm chứng | Vẫn cần chiến lược noise/false alerts |

Ma trận là gợi ý mặc định; với loại Counter, nhịp scrape và mục tiêu SLO đặc thù, team có thể điều chỉnh độ dài cửa sổ, ngưỡng và rule interval sau khi đo đạc kết quả thực tế.

## 15. Lab: tự tạo traffic burst để so sánh trên Prometheus

Lab này mô phỏng một dịch vụ có Counter tăng chậm phần lớn thời gian nhưng **tăng rất nhanh trong một đoạn ngắn**. Chúng ta sử dụng **Python client library** để công bố Prometheus metrics, cấu hình scrape cho một target và so sánh trực tiếp kết quả hai hàm.

**Điều kiện:** Có Python 3, cài được package `prometheus-client`, và một Prometheus dùng cho thử nghiệm. Tất cả lệnh trong bài là **hướng dẫn thực hành**; tài liệu không giả định đã chạy lab.

### 15.1. Tạo HTTP metrics endpoint

Cài thư viện vào môi trường ảo hoặc Python lab:

```bash
python -m pip install prometheus-client
```

Tạo file `burst_lab.py`:

```python
import time
from prometheus_client import Counter, Gauge, start_http_server

BURST_REQUESTS = Counter(
    "demo_burst_requests_total",
    "Synthetic requests processed since process start.",
    ["traffic"],
)
BURST_PHASE = Gauge(
    "demo_burst_active",
    "Whether the synthetic workload is in the burst phase.",
)

def main():
    start_http_server(8002, addr="127.0.0.1")
    started = time.monotonic()

    print("Metrics: http://127.0.0.1:8002/metrics")
    print("Workload: base ~1 event/s, burst ~20 events/s for 8s each 60s")

    while True:
        phase = int(time.monotonic() - started) % 60
        in_burst = phase < 8
        BURST_PHASE.set(1 if in_burst else 0)

        # Chỉ là số event tổng hợp mô phỏng, không tạo HTTP requests thật.
        increment = 20 if in_burst else 1
        BURST_REQUESTS.labels(traffic="synthetic").inc(increment)

        time.sleep(1)

if __name__ == "__main__":
    main()
```

Điểm cần hiểu:

- `demo_burst_requests_total` là Counter tích lũy. Nó chỉ tăng cho đến khi process restart/reset.
- Trong khoảng 8 giây đầu của mỗi chu kỳ 60 giây, code tăng Counter khoảng 20 đơn vị mỗi giây; thời gian còn lại tăng khoảng 1 đơn vị mỗi giây.
- `demo_burst_active` là Gauge 0/1 chỉ làm **tín hiệu kiểm chứng pha mô phỏng**, không được đưa vào `rate`/`irate` để đo tốc độ.
- Dùng `time.monotonic()` xác định thời gian kể từ khi chạy để tránh phụ thuộc trực tiếp đồng hồ hệ thống trong điều khiển pha.
- `sleep(1)` và scheduling của máy có thể lệch; kết quả thực không nhất thiết chính xác tuyệt đối 1/s và 20/s. Prometheus đo Counter giữa các lần scrape, không đo từng lần tăng nội bộ.

Khởi động:

```bash
python burst_lab.py
```

Trong terminal khác:

```bash
curl -i http://127.0.0.1:8002/metrics
```

Tìm những dòng tương tự:

```text
# HELP demo_burst_requests_total Synthetic requests processed since process start.
# TYPE demo_burst_requests_total counter
demo_burst_requests_total{traffic="synthetic"} 240.0

# HELP demo_burst_active Whether the synthetic workload is in the burst phase.
# TYPE demo_burst_active gauge
demo_burst_active 0.0
```

Các con số 240 và 0 chỉ minh họa. Client library có thể tự xuất thêm metrics Python, process và `_created` tùy phiên bản.

### 15.2. Thêm target vào Prometheus

Nếu Prometheus chạy trên cùng **host**, ví dụ `prometheus.yml` tối giản:

```yaml
global:
  scrape_interval: 5s
  scrape_timeout: 4s
  evaluation_interval: 10s

scrape_configs:
  - job_name: irate-lab
    metrics_path: /metrics
    static_configs:
      - targets: ["127.0.0.1:8002"]
        labels:
          env: lab
```

Nếu Prometheus đang có file cấu hình khác, hãy **thêm job** vào danh sách `scrape_configs` hiện hữu, đừng tạo khóa `scrape_configs` thứ hai.

Lệnh kiểm tra cấu hình khi có `promtool`:

```bash
promtool check config prometheus.yml
```

Tải lại cấu hình/khởi động Prometheus theo lab; xem trang **Targets** và chờ job `irate-lab` chuyển sang `UP`.

**Lưu ý mạng:** `127.0.0.1:8002` trong config chỉ dùng đúng nếu Prometheus cũng chạy **trên cùng host/namespace mạng** với Python. Nếu Prometheus trong Docker container thì `localhost` của container không trỏ tới Python server host. Hãy dùng mô hình network lab phù hợp, ví dụ cùng Docker Compose network hoặc host gateway được cho phép; không mở endpoint lab công khai chỉ để khắc phục kết nối.

### 15.3. Đặt hai biểu đồ cùng trục và khoảng thời gian

Truy vấn thứ nhất:

```promql
rate(demo_burst_requests_total{job="irate-lab"}[1m])
```

Truy vấn thứ hai:

```promql
irate(demo_burst_requests_total{job="irate-lab"}[1m])
```

Đặt thời gian xem **10 phút gần nhất**, bước query ở mức 5s hoặc 10s nếu công cụ cho phép, và cùng đơn vị **requests/second**.

Kỳ vọng:

- `irate` có các đỉnh rõ khi burst được ghi nhận giữa hai scrapes; sau burst nó trở về gần 1/s.
- `rate` tăng lên khi cửa sổ chứa burst, nhưng tăng **mềm hơn** và giảm chậm hơn khi burst ra khỏi cửa sổ.
- Cả hai có thể chưa có output ở thời điểm startup khi chưa đủ hai samples trong cửa sổ.
- Những đỉnh thực tế có thể thấp hơn 20/s do scrape 5s không trùng chính xác đầu/cuối chu kỳ 8s.
- Nếu đổi query step từ 5s sang 1m, nhiều đỉnh ngắn của `irate` có thể không còn xuất hiện trên đồ thị do bước đánh giá thưa.

Thử đổi cửa sổ:

```promql
irate(demo_burst_requests_total{job="irate-lab"}[1m])
irate(demo_burst_requests_total{job="irate-lab"}[5m])

rate(demo_burst_requests_total{job="irate-lab"}[1m])
rate(demo_burst_requests_total{job="irate-lab"}[5m])
```

Khi hai mẫu cuối có trong cả hai cửa sổ, hai biểu thức `irate` tại cùng evaluation timestamp sẽ thường trùng kết quả. Hai biểu thức `rate` cho mức trung bình khác nhau vì dùng các khoảng dài/ngắn khác nhau.

### 15.4. Kiểm chứng số mẫu và Counter reset

Truy vấn xem raw Counter:

```promql
demo_burst_requests_total{job="irate-lab"}
```

Và số sample trong một phút:

```promql
count_over_time(demo_burst_requests_total{job="irate-lab"}[1m])
```

Khi đã có dữ liệu và Python process chạy ổn định, tắt bằng `Ctrl+C`, sau đó khởi động lại `python burst_lab.py`. Counter bắt đầu lại ở giá trị nhỏ hơn; nếu đủ samples quanh restart trong cửa sổ, truy vấn sau có thể phát hiện reset:

```promql
resets(demo_burst_requests_total{job="irate-lab"}[5m])
```

Quan sát `rate` và `irate` sau restart. Chúng cố điều chỉnh reset, nhưng không thể đo những sự kiện không được scrape trong khoảng process down. Trong lúc process ngừng, `up{job="irate-lab"}` có thể về 0 nếu target vẫn trong static configuration.

### 15.5. Sử dụng HTTP API thay cho Grafana

Ví dụ request instant query:

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=irate(demo_burst_requests_total{job="irate-lab"}[1m])'
```

Xem các trường `data.resultType`, `data.result[].metric`, `data.result[].value`. Với query này output thông thường là instant vector gồm float samples tốc độ/giây.

Có thể dùng API `/api/v1/query_range` để so sánh một khoảng thời gian bằng `start`/`end`/`step` hợp lệ, nhưng không cần tự đặt timestamp thủ công khi expression browser/Grafana đã cung cấp công cụ chọn thời gian.

### 15.6. Thí nghiệm mở rộng: sparse traffic

Sửa chương trình lab để bình thường **không tăng Counter**, cứ 45 giây mới tăng 1 lần; giữ scrape 5s. Khi đó:

- `irate` phần lớn bằng 0, chỉ xuất spike trong một hoặc vài evaluation steps gần lúc Counter tăng.
- `rate[5m]` hiển thị mức trung bình nhỏ hơn, mượt hơn.
- Nếu dùng `irate > 0` với `for: 1m`, điều kiện có thể bị ngắt thường xuyên nên alert không firing dù sự kiện vẫn lặp lại.

Không nhất thiết phải chỉnh code cho phần này nếu đã hiểu nguyên lý; đây là bài tập tùy chọn. Chỉ thay đổi trong môi trường lab riêng.

## 16. Runbook khi `rate` và `irate` cho kết quả bất ngờ

| Triệu chứng | Khả năng nguyên nhân | Cách kiểm tra |
| --- | --- | --- |
| `irate` nhiều đỉnh nhọn, `rate` mượt | Traffic có burst ngắn | Đối chiếu raw Counter và hai samples cuối |
| `irate` gần 0, `rate` vẫn > 0 | Burst trước đó còn nằm trong cửa sổ trung bình | So sánh các samples trong `[5m]`, không đổi ngẫu nhiên interval |
| `irate(metric[5m])` và `irate(metric[30m])` giống nhau | Cùng hai mẫu cuối | Đây là hành vi bình thường |
| `irate` không hiện spike trên Grafana | Query step quá thưa hoặc scrape interval quá dài | Điều chỉnh step và kiểm tra timestamp samples |
| `rate` không đủ nhạy với sự cố 30s | Cửa sổ quá dài | Tạo thêm panel/cửa sổ `[1m]` nếu đủ samples; alert phải kiểm tra noise |
| Hai hàm trả vector rỗng | Ít hơn hai samples, selector sai, series mất hoặc type mix | `count_over_time`, `up`, sample types, warnings |
| `irate` có số lớn sau restart | Counter reset, exporter không giữ ngữ nghĩa hoặc labels đổi | Xem raw Counter, `resets`, logs và labels |
| `rate/irate` trả âm cho metric không đáng lẽ âm | Dữ liệu có thể là Gauge hoặc Counter không hợp lệ | Kiểm tra HELP/TYPE, instrumentation và sample formats |
| Alert dùng `irate` cứ về pending | Dao động giữa hai scrapes làm mất điều kiện `for` | Dùng `rate` trên cửa sổ ổn định, đánh giá ngưỡng |
| `sum(irate(...))` khác với `irate(sum(...))` | Tổng Counter trước làm mất reset từng series | Tính `irate` từng series rồi `sum` |
| Metric đã mất vài phút vẫn có tốc độ ở query range | Samples lịch sử vẫn thuộc cửa sổ; có thể bị stale theo cơ chế query | Kiểm tra timestamp, `up`, discovery và query step |
| Sau nâng cấp native histogram mất series | Range bị trộn float/native histogram hoặc kiểu sample không tương thích | Xem warnings/infos và histogram functions |
| Dashboard đổi requests/s thành requests/min sai | Nhân/đặt đơn vị không thống nhất | `rate(...)*60` hoặc `irate(...)*60` khi muốn rates/phút |
| Error rate % nhảy lên 100% với traffic nhỏ | Mẫu số ít events và `irate` rất nhiễu | Xem số mẫu/tổng request, cân nhắc `rate` lâu hơn |
| `rate` âm hoặc có giá trị lạ ở exporter custom | Counter bị xuất sai type, timestamp không đều, nhiều nguồn gộp | Kiểm tra exposition raw, Counter source, nhãn và scrape lifecycle |

### Trình tự điều tra khuyến nghị

1. **Kiểm tra metric nguồn:** Counter thật hay Gauge? Ý nghĩa `_total`, reset sau restart và nhãn có ổn định không?
2. **Xem raw series:** query `counter{...}` theo từng `instance`, không bắt đầu bằng `sum`; đối chiếu Counter tăng, reset và thời điểm.
3. **Kiểm tra scrape:** trang Targets, `up`, `scrape_interval`, `scrape_duration_seconds` và lỗi định dạng/timeout.
4. **Đếm samples:** dùng `count_over_time(counter[5m])` để biết cửa sổ có đủ hai samples hay không.
5. **Kiểm tra query step:** đồ thị `irate` có bị lấy mẫu lại quá thưa không? So sánh ở cùng evaluation timestamps.
6. **So sánh hai hàm:** chạy `rate` và `irate` trên cùng metric/range; đừng thay nhiều tham số đồng thời.
7. **Xem reset và sample type:** `resets(counter[...])`, native histograms, mixed float/histogram, warnings.
8. **Kiểm tra alerting:** xem rule `for`, evaluation interval, độ ổn định điều kiện, liệu metric có biến mất khi target lỗi hay không.
9. **Kiểm tra cardinality:** nhãn `path`/`user` động có làm nhiều series chỉ có 1 sample và khiến rate rỗng không?
10. **Đánh giá yêu cầu nghiệp vụ:** cần xu hướng 5 phút, peak 15 giây hay tổng số events? Chọn hàm theo câu hỏi chứ không theo hình thức đồ thị.

## 17. Bài tập và tình huống có đáp án

### Bài 1 — Hai samples cuối

Một Counter có hai mẫu gần nhất lúc 12:00:45 bằng 700 và 12:01:00 bằng 775. Giả sử cả hai trong `[5m]` và không reset.

**Hỏi:** `irate(counter[5m])` tại 12:01:00 gần bằng bao nhiêu?

**Đáp án:**

\[
(775-700)/15=5\ \text{events/s}
\]

Những mẫu cũ hơn trong `[5m]` không ảnh hưởng đến kết quả này.

### Bài 2 — Tăng range làm mượt?

Một dashboard dùng `irate(counter[1m])`, biểu đồ rung. Người vận hành đổi thành `irate(counter[1h])` rồi mong đường mượt.

**Đáp án:** Không. Nếu cùng hai samples cuối thuộc cả hai cửa sổ, output gần như không đổi. Cửa sổ 1h chỉ tăng khả năng bắt được hai samples cũ; nó không tính trung bình 1h. Để làm mượt, xem `rate(counter[5m])` hoặc một cửa sổ `rate` dài phù hợp.

### Bài 3 — Hai biểu thức tổng hợp

```promql
sum by (job) (
  rate(http_requests_total[5m])
)
```

và:

```promql
rate(
  (sum by (job) (http_requests_total))[5m:15s]
)
```

**Hỏi:** Cách nào nên dùng khi nhiều JVM có thể restart độc lập?

**Đáp án:** Biểu thức đầu. Nó xử lý Counter reset trên từng series trước khi tổng hợp. Biểu thức thứ hai dùng subquery hợp lệ về cú pháp nhưng tổng hợp Counters trước, gây sai ngữ nghĩa khi các instances reset hoặc thay đổi số lượng.

### Bài 4 — Alert pending không firing

Một Counter lỗi tăng ở các kỳ scrape không đều. Rule dùng `sum(irate(errors_total[5m]))>5` với `for:5m`; lần nào cũng ở trạng thái pending rồi trở về inactive.

**Đáp án:** Có thể do `irate` biến động mạnh giữa từng cặp samples, làm điều kiện không liên tục. Cần đánh giá `rate(errors_total[5m])`, ngưỡng, rule interval, tác động của ít requests và liệu `for` có đúng yêu cầu không. Không chỉ xóa `for` để làm alert firing nhanh hơn.

### Bài 5 — Counter reset

Các samples cách nhau 15s: 980 → 5. Đó là một lần restart xác nhận được.

**Hỏi:** Vì sao `irate` không phải `(5-980)/15`?

**Đáp án:** Counter reset được phát hiện; Prometheus điều chỉnh sự giảm giữa hai samples. Khi reset về 0 rồi tăng đến 5 trước scrape mới, mức tăng quan sát được sau reset là 5; tốc độ ước tính xấp xỉ 5/15 events/s. Tuy nhiên các events giữa hai scrapes mà Prometheus không nhìn thấy không thể được khôi phục chính xác.

### Bài 6 — Sparse traffic

Một Counter chỉ tăng 1 mỗi hai phút, scrape 15s.

**Hỏi:** Đồ thị nào dễ thấy các spike 1/15 events/s xen kẽ zero? Đồ thị nào dễ quan sát mức trung bình trên vài phút?

**Đáp án:** `irate` cho spike rất ngắn quanh kỳ có tăng; `rate[5m]` thể hiện mức trung bình nhỏ và mượt hơn. Nếu muốn tổng events trong hai phút, dùng `increase(counter[2m])` với hiểu biết về extrapolation.

### Bài 7 — Histogram sau rollout

Một metric native histogram chuyển định dạng trong khoảng 10 phút. `rate(native_histogram[10m])` trả rỗng, còn `irate(native_histogram[10m])` đôi lúc vẫn có kết quả.

**Đáp án:** `rate` có thể loại series nếu trong cả cửa sổ có trộn float và histogram samples. `irate` chỉ yêu cầu **hai sample cuối cùng cùng kiểu**; sau đủ hai mẫu histogram liên tiếp, nó có thể hoạt động ngay cả khi trong cửa sổ vẫn còn các float samples cũ. Cần xem warning annotations và bảo đảm so sánh cùng phiên bản/schema.

### Bài 8 — Tính năng nêu quyết định

Với các nhiệm vụ sau, chọn công thức:

| Nhiệm vụ | Công thức tham khảo |
| --- | --- |
| Đồ thị traffic burst giữa các lần scrape | `irate(http_requests_total[2m])` |
| Recording rule tổng requests/s của service | `sum by(service)(rate(http_requests_total[5m]))` |
| Alert lỗi HTTP 5xx trung bình 5 phút | `sum(rate(http_requests_total{code=~"5.."}[5m])) > threshold` |
| Tổng events tăng 1 giờ | `increase(http_requests_total[1h])` |
| Gauge queue depth tăng hay giảm | Xem `delta(queue_depth[5m])` hoặc `deriv(queue_depth[5m])` |
| Kiểm tra scrape target | `up{job="api"}` |
| Kiểm tra counter reset 1 giờ | `resets(http_requests_total[1h])` |

Các ví dụ dùng tên metric và nhãn minh họa. Phải kiểm tra dataset thật trước khi dùng trong rules.

## 18. Checklist lựa chọn hàm trong vận hành

- [ ] Metric đầu vào là **Counter** thật, không phải Gauge giả có tên `_total`.
- [ ] Đã chọn câu hỏi: **trung bình trên cửa sổ** (`rate`) hay **tốc độ giữa hai samples cuối** (`irate`).
- [ ] Hiểu rằng `irate(x[5m])` **không phải** giá trị trung bình năm phút.
- [ ] Range selector đủ dài để có ít nhất hai samples, có tính tới scrape interval và jitter.
- [ ] Query step đủ chi tiết nếu cần thấy các spikes ngắn của `irate`.
- [ ] Biết `rate` ngoại suy biên cửa sổ và `irate` dùng hai samples cuối; không tự áp dụng công thức tính tay cứng nhắc cho mọi case.
- [ ] Đã kiểm tra Counter reset và biết các sự kiện xảy ra giữa hai scrapes không thể khôi phục hoàn toàn.
- [ ] **Tính rate/irate trước, sum sau** để bảo vệ ngữ nghĩa reset từng instance.
- [ ] Với alert `for`, ưu tiên `rate` ổn định thay vì `irate` dễ rung; xác nhận ngưỡng và cửa sổ phù hợp.
- [ ] Với recording rules, chọn đơn vị/metric name thể hiện đúng mức trung bình và khoảng đo.
- [ ] Với traffic hiếm, cân nhắc `increase` hoặc `rate` thay vì chỉ xem biểu đồ `irate` nhọn.
- [ ] Phân biệt **zero** với **vector rỗng**, đồng thời kiểm tra `up`, `count_over_time` và freshness.
- [ ] Không coi dashboard Grafana đã refresh là dấu hiệu exporter đã scrape sample mới.
- [ ] Với classic histogram, giữ `le` khi tổng hợp bucket rates để tính quantile.
- [ ] Với native histogram, kiểm tra hỗ trợ hàm và cảnh báo khi float/histogram samples trộn nhau.
- [ ] Đã thử tình huống burst, scrape gap, restart, target down và target bị gỡ khỏi discovery.
- [ ] Không đưa nhãn cardinality cao khiến mỗi series có quá ít samples cho phép tính.
- [ ] Có runbook mô tả tại sao panel `irate` có thể khác nhiều `rate` và khi nào từng biểu đồ là tín hiệu cần xử lý.

## Tài liệu tham khảo

- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): định nghĩa `rate()`, `irate()`, `increase()`, `resets()`, `count_over_time()` và xử lý native histogram.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, biên cửa sổ, query steps và staleness.
- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): aggregations, `sum by` và thứ tự phép toán.
- [Prometheus — Native histograms](https://prometheus.io/docs/specs/native_histograms/): rate/irate trên native histogram, hỗn hợp sample types và reset.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): ngữ nghĩa `for` và lịch đánh giá conditions.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): tên series do rule ghi và chi phí đánh giá.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `/api/v1/query_range`, result types và warning annotations.
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): `$__rate_interval` và mối quan hệ với scrape interval.
- [Prometheus — Instrumentation practices](https://prometheus.io/docs/practices/instrumentation/): thiết kế Counter và metrics có tính chất phù hợp để tính rate.
