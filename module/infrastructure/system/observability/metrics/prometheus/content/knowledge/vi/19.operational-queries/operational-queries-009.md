# Đọc mức tiêu hao ngân sách lỗi và giới hạn suy luận từ số liệu đo

## 1. Vì sao error budget cần được đọc cùng bằng chứng đo?

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus thu thập chuỗi thời gian qua scrape và service discovery, lưu trong TSDB, đánh giá PromQL, xây recording/alerting rules và cung cấp dữ liệu cho Grafana. Các phép đo đó hỗ trợ ra quyết định vận hành: hệ thống đang đáp ứng mục tiêu dịch vụ đến đâu, lỗi đang xảy ra nhanh tới mức nào, và còn bao nhiêu **ngân sách lỗi (error budget)** để chấp nhận rủi ro?

Một biểu đồ đỏ không tự động đồng nghĩa SLO đã vi phạm. Ngược lại, một biểu đồ xanh có thể che một nhóm người dùng không truy cập được dịch vụ. Đặc biệt:

- **Burn rate** nói về *tốc độ tương đối* tiêu hao ngân sách lỗi, không phải số lỗi tuyệt đối.
- **Budget consumed** nói về *bao nhiêu phần ngân sách của kỳ mục tiêu đã được dùng*, không đồng nghĩa burn rate.
- **Tỷ lệ lỗi đo được** chỉ phản ánh những yêu cầu/sự kiện đã được đưa vào **mẫu số** và đã được đo.
- **Không có sample** không có nghĩa “0 lỗi”.
- Cùng 1% lỗi có thể là **1 request lỗi / 100 requests** hoặc **10.000 requests lỗi / 1 triệu requests**: rủi ro và độ tin cậy thống kê khác nhau.

**Kết quả học tập:** người đọc sẽ tính được SLI, SLO, ngân sách lỗi, burn rate và phần ngân sách đã dùng; viết PromQL và multiwindow multi-burn-rate alerts; đồng thời chỉ ra chính xác điều **không được phép suy luận** từ metrics thiếu dữ liệu, lưu lượng thấp, histogram nội suy hay phạm vi quan sát chưa đầy đủ.

## 2. Năm khái niệm: SLI, SLO, error budget, burn rate, budget remaining

| Khái niệm | Định nghĩa | Ví dụ |
| --- | --- | --- |
| **SLI (Service Level Indicator)** | Phép đo đại diện cho chất lượng dịch vụ theo góc nhìn đã xác định | Tỷ lệ requests thành công |
| **SLO (Service Level Objective)** | Mục tiêu có số, phạm vi và kỳ đo | 99,9% requests hợp lệ trong 30 ngày phải thành công |
| **Error budget** | Phần lỗi được phép theo SLO | 0,1% số requests đủ điều kiện trong kỳ |
| **Burn rate** | Tỷ lệ tiêu hao ngân sách lỗi so với tốc độ tương ứng mục tiêu | Burn 10× nghĩa tỷ lệ lỗi gấp 10 lần tỷ lệ lỗi được phép |
| **Budget remaining** | Phần ngân sách chưa dùng tính trên kỳ đã quy ước | Còn 40% ngân sách của kỳ 30 ngày |

Một SLO phải nói rõ **cái gì được đếm**, **đếm tại đâu**, **thế nào là tốt/xấu**, **kỳ bao lâu** và **thiếu dữ liệu xử lý ra sao**. Không thể chỉ viết “API availability ≥ 99,9%” rồi chọn bừa `up` làm SLI.

### Một ví dụ SLO có contract cụ thể

> Trong mỗi cửa sổ trượt 30 ngày, ít nhất 99,9% HTTP requests hợp lệ đi qua API gateway của dịch vụ `orders` phải được xử lý thành công. Requests bị lỗi 5xx, vượt deadline hoặc gateway từ chối vì lỗi phía dịch vụ được tính là **bad**; các requests do client gửi sai hợp đồng được loại theo chính sách phân loại đã xác nhận. Mỗi request logic được đếm một lần tại gateway.

Đây là **hợp đồng giả định phục vụ học tập**. Một sản phẩm khác có thể chọn cửa sổ lịch tháng, đếm mọi attempt hoặc phân loại `429` và client cancellation khác. Chính sách phân loại quyết định mọi con số phía sau.

## 3. Hai loại error budget phải phân biệt

### A. Request-based SLO

Gọi:

- `N`: số **eligible requests** trong kỳ.
- `B`: số **bad requests** trong cùng kỳ.
- `G = N - B`: số good requests.
- `S`: mục tiêu SLO (ví dụ `0.999`).

Khi `N > 0`:

\[
\mathrm{SLI}_{good}=\frac{G}{N}=1-\frac{B}{N}
\]

\[
\mathrm{AllowedBad}=(1-S)\times N
\]

\[
\mathrm{BudgetUsedFraction}=\frac{B}{(1-S)N}
\]

\[
\mathrm{BudgetRemaining}=1-\mathrm{BudgetUsedFraction}.
\]

**Chú ý:** phép tính dựa trên **số lượng request thực tế trong kỳ**, không dựa đơn thuần trên số giờ trôi qua. Nếu `N=0`, không thể chia để suy ra tỷ lệ lỗi bằng 0% hoặc chất lượng bằng 100%; đó là trạng thái **không có bằng chứng request**.

### B. Time-based SLO

Với SLO dựa trên thời gian như “dịch vụ sẵn sàng trong 99,9% số phút”, mẫu số là **tổng thời lượng hợp lệ** trong kỳ. Với cửa sổ 30 ngày (720 giờ):

\[
\mathrm{AllowedUnavailableTime}
=(1-0.999)\times720h
=0.72h=43.2\ \text{phút}.
\]

Nếu dịch vụ thực sự không sẵn sàng 15 phút theo đúng định nghĩa đo, nó đã dùng khoảng `15/43.2 ≈ 34.7%` ngân sách thời gian.

**Hai loại SLO không tương đương.** Một API có thể down vào lúc không có request; request-based SLI sẽ không tự biết bao nhiêu người lẽ ra muốn truy cập. Một synthetic probe định kỳ có thể quan sát availability từ một điểm mạng, nhưng không mô tả đủ trải nghiệm của mọi người dùng.

## 4. Ví dụ có số: đọc số budget đã dùng và còn lại

Giả sử trong kỳ 30 ngày hiện xét, dịch vụ đã có:

| Đại lượng | Giá trị |
| --- | ---: |
| SLO yêu cầu | 99,9% |
| Eligible requests đã đo | 2.000.000 |
| Bad requests đã đo | 1.200 |
| Good requests | 1.998.800 |
| Bad fraction thực tế | 0,06% |
| Good SLI thực tế | **99,94%** |
| Ngân sách lỗi được phép theo số request | **2.000 bad requests** |
| Ngân sách đã dùng | **1.200 / 2.000 = 60%** |
| Ngân sách còn lại | **800 requests**, tương đương **40%** |

Trong tình huống này, **SLI đang đạt 99,9%** nhưng không phải “ngân sách còn nguyên”. Hệ thống đã tiêu 60% lượng bad requests được phép trong kỳ quan sát.

### Ngân sách không phải một tài khoản tĩnh

Với **cửa sổ trượt 30 ngày**, cả `N` và `B` thay đổi khi:

- Requests mới được đưa vào kỳ và requests cũ đi ra khỏi kỳ.
- Một đợt sự cố lớn của 30 ngày trước **rời cửa sổ**.
- Lưu lượng tăng/giảm, thay đổi số requests được phép có thể xảy ra.
- Hợp đồng eligible/bad hoặc hệ thống ghi nhận dữ liệu thay đổi (cần versioning).

Do đó `BudgetRemaining` có thể **tăng** khi sự cố cũ rời cửa sổ. Đừng coi nó là “tiền dư được tích lũy mãi mãi”. Với SLO calendar-month, ranh giới kỳ lại khác: phải tính theo mốc tháng cố định thay vì một selector `[30d]`.

## 5. Burn rate: so tốc độ lỗi đo được với tỷ lệ lỗi cho phép

Gọi `e=1-S` là tỷ lệ lỗi được phép theo SLO, `r_W` là tỷ lệ bad requests đo trong cửa sổ `W`:

\[
r_W=\frac{B_W}{N_W},\qquad
\mathrm{BurnRate}_W=\frac{r_W}{e}.
\]

Với SLO 99,9%, `e=0.001=0.1%`:

| Error ratio đo trong cửa sổ | Burn rate | Diễn giải |
| --- | ---: | --- |
| 0% | 0× | Không có lỗi **trong những requests đã đo**, nếu mẫu số hợp lệ |
| 0,05% | 0,5× | Bằng nửa mức lỗi mục tiêu cho phép |
| 0,1% | 1× | Bằng đúng tỷ lệ lỗi được phép |
| 0,6% | 6× | Đang lỗi nhanh gấp 6 lần tỷ lệ mục tiêu |
| 1,44% | 14,4× | Đang lỗi nhanh gấp 14,4 lần |
| 5% | 50× | Tỷ lệ lỗi rất cao so với SLO |
| 100% | 1.000× | Tất cả **eligible requests được đo** đều bad |

**Burn rate là một tỷ số không đơn vị.** Số `14.4` không có nghĩa 14,4% requests lỗi: với SLO 99,9%, nó tương ứng **1,44% lỗi**.

```mermaid
flowchart TD
    A["SLO = 99.9%"] --> B["Allowed error fraction e = 0.001"]
    C["Bad requests / eligible requests<br/>trong cửa sổ W"] --> D["Observed error ratio r_W"]
    B --> E["burn_rate = r_W / e"]
    D --> E
    E --> F["Đọc tốc độ rủi ro<br/>và chọn multiwindow alert"]
    C --> G["Đếm bad và total của toàn kỳ SLO"]
    B --> H["Allowed bad = e × total_period"]
    G --> I["Used budget = bad_period / allowed bad"]
    H --> I
```

## 6. Vì sao 14,4× trong một giờ chưa chắc là 2% budget đã dùng?

Hướng dẫn **Google SRE Workbook – Alerting on SLOs** dùng các mức ví dụ:

- **14,4× trên 1 giờ**, tương ứng khoảng **2% budget 30 ngày** nếu tiêu hao theo thời gian đều.
- **6× trên 6 giờ**, tương ứng khoảng **5% budget 30 ngày** theo cùng giả thiết.
- **1× trên 3 ngày**, tương ứng khoảng **10% budget 30 ngày**.

Phép tính tham chiếu:

\[
\mathrm{BudgetSpentFraction}_{\mathrm{uniform}}
\approx \mathrm{burn}\times\frac{\Delta t}{T}.
\]

Với `T=720 giờ` và `Δt=1 giờ`, `14.4 × 1/720 = 0.02` = 2%.

**Nhưng với request-based SLO, đây là phép quy đổi có giả thiết** rằng lượng request phân bố tương đối đều theo thời gian (hoặc các đơn vị request là xấp xỉ một tốc độ nền ổn định). Về mặt số lượng requests, công thức chính xác hơn cho phần ngân sách tiêu trong một đoạn `W` là:

\[
\mathrm{SpentShareOfPeriodBudget}
=\frac{B_W}{(1-S)N_{\mathrm{period}}}
=\mathrm{BurnRate}_W \times \frac{N_W}{N_{\mathrm{period}}}.
\]

### Phản ví dụ khi traffic tăng đột biến

Giả sử **kỳ 30 ngày** có tổng 2 triệu eligible requests, ngân sách 2.000 bad requests. Trong một giờ cao điểm có **100.000 requests**, với error ratio **1,44%**:

```text
Bad requests trong giờ cao điểm = 100.000 × 0,0144 = 1.440
Burn rate giờ cao điểm        = 0,0144 / 0,001 = 14,4×
Budget của cả kỳ              = 0,001 × 2.000.000 = 2.000
Tỷ lệ budget kỳ đã tiêu riêng giờ đó = 1.440/2.000 = 72%
```

**Không phải 2%, mà là 72%** trong ví dụ traffic tập trung cao. Ngược lại, một giờ lưu lượng cực thấp với cùng burn 14,4× có thể tiêu ít requests lỗi hơn nhiều.

Kết luận: **dùng burn-rate alert để phát hiện mức độ khẩn cấp**, nhưng khi trả lời “đã tiêu bao nhiêu phần ngân sách kỳ SLO?”, cần **tổng số bad events và mẫu số hợp lệ của toàn kỳ**. Với time-based SLO đo theo các đơn vị thời gian bằng nhau, phép quy đổi qua thời lượng trực tiếp hơn.

## 7. Thiết kế metric contract: đếm đúng requests trước khi viết PromQL

Để ví dụ nhất quán, giả sử mỗi API gateway công bố Counter:

```text
# HELP slo_requests_total Number of eligible logical requests by SLO outcome.
# TYPE slo_requests_total counter
slo_requests_total{cluster="prod-hcm",service="orders",instance="gw-1",result="good"} 812340
slo_requests_total{cluster="prod-hcm",service="orders",instance="gw-1",result="bad"} 725
slo_requests_total{cluster="prod-hcm",service="orders",instance="gw-2",result="good"} 900120
slo_requests_total{cluster="prod-hcm",service="orders",instance="gw-2",result="bad"} 480
```

Contract của metric phải ghi rõ:

1. **Một logical request được tính một lần**, tại ranh giới đo đã chọn (ví dụ API gateway), không đồng thời ở frontend, backend và proxy.
2. `result="good"` hoặc `result="bad"`, không cả hai; không bị bỏ sót những requests đủ điều kiện.
3. Lỗi gateway timeout và thất bại trước khi backend trả HTTP status được xử lý theo định nghĩa SLO.
4. Counter `result="bad"` được **khởi tạo giá trị 0** trên mọi replica ngay khi start, để “chưa từng có lỗi” vẫn có series hợp lệ.
5. Labels `cluster`, `service`, `instance`, `result` có tập giá trị hữu hạn; không gắn `request_id`, `user_id` hay URL động.
6. Khi replica restart, Counter reset độc lập; PromQL phải `rate` **trước** khi `sum`.
7. Nếu có sự kiện `unknown` hoặc bị bỏ, không âm thầm loại khỏi mẫu số rồi quảng cáo SLI 100%; cần chính sách đo riêng.

Đây là **metric giả định cho bài**; nó không phải metric mặc định luôn có ở mọi Prometheus, Spring Boot hoặc exporter.

## 8. PromQL: đo total requests/giây và bad requests/giây

### Total eligible requests/giây

```promql
sum by (cluster, service) (
  rate(slo_requests_total{result=~"good|bad"}[5m])
)
```

### Bad requests/giây

```promql
sum by (cluster, service) (
  rate(slo_requests_total{result="bad"}[5m])
)
```

### Error ratio trong 5 phút

```promql
sum by (cluster, service) (
  rate(slo_requests_total{result="bad"}[5m])
)
/
sum by (cluster, service) (
  rate(slo_requests_total{result=~"good|bad"}[5m])
)
```

### Burn rate của SLO 99,9% trong 5 phút

```promql
(
  sum by (cluster, service) (
    rate(slo_requests_total{result="bad"}[5m])
  )
  /
  sum by (cluster, service) (
    rate(slo_requests_total{result=~"good|bad"}[5m])
  )
) / 0.001
```

**Đầu ra 6 tương ứng burn 6×**, không phải sáu requests/giây. Các rates đã được tính **theo từng instance** rồi mới `sum by(cluster,service)`, vì reset Counter độc lập khi pod restart.

### Tại sao không chia các Counter thô?

```promql
# KHÔNG phải tỷ lệ lỗi của 5 phút gần đây:
sum by (service) (slo_requests_total{result="bad"})
/
sum by (service) (slo_requests_total{result=~"good|bad"})
```

Đó là tỷ lệ tích lũy **từ khi các Counter hiện hành được tạo** và có thể méo vì mỗi replica restart khác thời điểm. Với SLI trong cửa sổ, cần `rate` hoặc `increase` theo đúng ngữ nghĩa.

## 9. Bẫy vector rỗng, không có traffic và mẫu số bằng 0

Một số metrics chỉ xuất series `result="bad"` **sau khi từng có lỗi**. Nếu không pre-initialize, tử số `sum(rate(...{result="bad"}[5m]))` có thể **rỗng**, không phải 0, làm toàn bộ phép chia biến mất khỏi dashboard.

### Cách thiết kế nên ưu tiên

Instrument **cả `good` và `bad` từ khi process khởi động**, với bad Counter bắt đầu từ 0. Khi có đủ hai scrapes và có traffic, error ratio **0** thật sự có nghĩa **không có bad request được quan sát** trong cửa sổ.

### Fallback khi contract đã được xác minh

Nếu không thể pre-initialize, chỉ khi bảo đảm các Counter còn lại thực sự bao phủ **mọi eligible request**, có thể tạo một zero series có cùng khóa từ mẫu số:

```promql
(
  sum by (cluster, service) (
    rate(slo_requests_total{result="bad"}[5m])
  )
  or on (cluster, service)
  (
    0 * sum by (cluster, service) (
      rate(slo_requests_total{result=~"good|bad"}[5m])
    )
  )
)
/
sum by (cluster, service) (
  rate(slo_requests_total{result=~"good|bad"}[5m])
)
```

`or on(cluster,service)` chỉ chèn 0 cho **nhóm có mẫu số hiện diện mà tử số vắng mặt**. Nó không hồi sinh nhóm biến mất hoàn toàn. Tuy nhiên nếu bad metric vắng mặt do **lỗi instrumentation hoặc relabeling**, biểu thức này có thể **che lỗi**; cần health alert và kiểm tra contract độc lập.

### Mẫu số 0 khác không có dữ liệu

Nếu Counter vẫn được scrape nhưng **không phát sinh request**, denominator rate có thể bằng 0 và `0/0 = NaN`. Nếu toàn bộ metric stale, biểu thức có thể trả **vector rỗng**. Hai trường hợp đều **không phải** một bằng chứng “dịch vụ đang đạt 100% SLO”.

```promql
# Chỉ hiển thị error ratio cho nhóm có traffic đo được.
(
  sum by (cluster, service) (
    rate(slo_requests_total{result="bad"}[5m])
  )
  /
  sum by (cluster, service) (
    rate(slo_requests_total{result=~"good|bad"}[5m])
  )
)
and on (cluster, service)
(
  sum by (cluster, service) (
    rate(slo_requests_total{result=~"good|bad"}[5m])
  ) > 0
)
```

Khi traffic bằng 0, panel nên hiển thị **No observations/No data** theo chính sách, không ép về 0% lỗi. Đừng đặt một số giả vào mẫu số bằng `clamp_min(..., 1)` mà không hiểu nó làm sai tỷ lệ khi ít traffic.

## 10. Đo phần ngân sách kỳ SLO đã dùng bằng PromQL

Nếu Prometheus giữ **đầy đủ toàn bộ 30 ngày** và các Counter đúng contract, có thể làm ước lượng:

```promql
# Phần ngân sách 30 ngày đã dùng, đơn vị 1.0 = 100% budget.
sum by (cluster, service) (
  increase(slo_requests_total{result="bad"}[30d])
)
/
(
  0.001 *
  sum by (cluster, service) (
    increase(slo_requests_total{result=~"good|bad"}[30d])
  )
)
```

Đọc kết quả:

- `0.25`: khoảng **25% ngân sách lỗi** đã dùng theo số request được đo.
- `1.00`: **100% budget** đã dùng.
- `1.40`: **140% budget** đã dùng, tức đã vượt 40% giới hạn; `BudgetRemaining` âm.
- `NaN` hoặc kết quả rỗng: cần xác minh mẫu số, dữ liệu vắng mặt, phép đo/hàm và đủ kỳ.

### Giới hạn rất quan trọng của câu query trên

1. `increase()` xử lý reset, nhưng **ngoại suy ở biên cửa sổ**; kết quả có thể là số thập phân và **không phải bộ đếm exact** cho dữ liệu thiếu scrape.
2. `[30d]` là **cửa sổ trượt**, không phải “tháng dương lịch”.
3. Nếu Prometheus retention ngắn hơn 30 ngày, chỉ có **một phần dữ liệu**; query không thể khôi phục những requests đã hết hạn.
4. Rolling deploy, thay nhãn, đổi cách đếm hoặc nhiều nguồn trùng identity có thể làm thống kê sai.
5. 30 ngày dữ liệu của nhiều Counter series là truy vấn có thể **rất đắt**; không chạy trên toàn production ở bước nhỏ lặp lại vô hạn.
6. Kết quả không tự bao gồm client timeouts, gateway drops hoặc missing requests nếu instrumentation chưa đếm những sự kiện đó.

**Bởi vậy:** PromQL dùng để điều tra/ước tính rất tốt, nhưng dashboard **ngân sách lỗi chính thức** thường cần SLO accounting pipeline có quy tắc thời gian, nguồn dữ liệu và xử lý missing data/late arrivals rõ ràng.

## 11. Multiwindow multi-burn-rate alerts: phát hiện đang đốt ngân sách

Theo **Google SRE Workbook**, một khởi điểm phổ biến cho **SLO 99,9% / 30 ngày** là:

| Mức | Cửa sổ dài | Cửa sổ ngắn | Ngưỡng burn | Error ratio ngưỡng | Ý tưởng |
| --- | --- | --- | ---: | ---: | --- |
| Page nhanh | 1 giờ | 5 phút | **14,4×** | **1,44%** | Bắt sự cố nghiêm trọng |
| Page trung bình | 6 giờ | 30 phút | **6×** | **0,6%** | Bắt lỗi bền vững |
| Ticket | 3 ngày | 6 giờ | **1×** | **0,1%** | Bắt tiêu hao kéo dài |

**Hai cửa sổ cho một mức cảnh báo**: phải vượt ngưỡng ở **cả cửa sổ dài lẫn cửa sổ ngắn**. Cửa sổ dài xác nhận lỗi đủ đáng kể; cửa sổ ngắn xác nhận hiện vẫn đang đốt ngân sách. Khi sự cố dừng, short window giúp cảnh báo clear nhanh hơn so với chỉ nhìn long window.

Các con số là **điểm khởi đầu tham khảo, không phải tiêu chuẩn bắt buộc**. Với dịch vụ low-traffic, batch theo ngày hoặc time-based SLO, ngưỡng và cách đo có thể cần thiết kế khác.

```mermaid
flowchart TD
    A["error ratio trong 1h"] --> C{"Cả 1h và 5m > 1.44%?"}
    B["error ratio trong 5m"] --> C
    D["error ratio trong 6h"] --> F{"Cả 6h và 30m > 0.60%?"}
    E["error ratio trong 30m"] --> F
    C -->|Có| P["Page: burn nghiêm trọng"]
    F -->|Có| P
    C -->|Không| S["Xét các cấp cảnh báo khác"]
    F -->|Không| S
```

## 12. Recording rules có thể dùng để tính burn đa cửa sổ

Giả sử mọi labelset nguồn đều có `cluster` và `service`; metrics `result="good|bad"` được pre-initialize và có dữ liệu ổn định. File rules minh họa:

```yaml
groups:
  - name: slo-request-rates
    interval: 30s
    rules:
      - record: slo:requests:rate5m
        expr: |
          sum by (cluster, service) (
            rate(slo_requests_total{result=~"good|bad"}[5m])
          )
      - record: slo:bads:rate5m
        expr: |
          sum by (cluster, service) (
            rate(slo_requests_total{result="bad"}[5m])
          )

      - record: slo:requests:rate1h
        expr: |
          sum by (cluster, service) (
            rate(slo_requests_total{result=~"good|bad"}[1h])
          )
      - record: slo:bads:rate1h
        expr: |
          sum by (cluster, service) (
            rate(slo_requests_total{result="bad"}[1h])
          )

      - record: slo:requests:rate30m
        expr: |
          sum by (cluster, service) (
            rate(slo_requests_total{result=~"good|bad"}[30m])
          )
      - record: slo:bads:rate30m
        expr: |
          sum by (cluster, service) (
            rate(slo_requests_total{result="bad"}[30m])
          )

      - record: slo:requests:rate6h
        expr: |
          sum by (cluster, service) (
            rate(slo_requests_total{result=~"good|bad"}[6h])
          )
      - record: slo:bads:rate6h
        expr: |
          sum by (cluster, service) (
            rate(slo_requests_total{result="bad"}[6h])
          )
```

Những recording rules trên ghi lại **rates/giây**, không phải Counter. Mỗi rule áp dụng `rate` trên Counter riêng từng instance, rồi `sum` theo `cluster/service`. Vì vậy rolling restart không làm tổng Counter thô giả reset.

### Một alert page cho hai cấp burn

```yaml
groups:
  - name: slo-burn-alerts
    interval: 30s
    rules:
      - alert: ServiceErrorBudgetFastBurn
        expr: |
          (
            (
              (slo:bads:rate1h / slo:requests:rate1h) > 0.0144
              and on (cluster, service)
              (slo:bads:rate5m / slo:requests:rate5m) > 0.0144
            )
            or
            (
              (slo:bads:rate6h / slo:requests:rate6h) > 0.006
              and on (cluster, service)
              (slo:bads:rate30m / slo:requests:rate30m) > 0.006
            )
          )
        labels:
          severity: page
        annotations:
          summary: "SLO burn cao: {{ $labels.cluster }}/{{ $labels.service }}"
          description: "Kiểm tra SLI, request volume và nguồn đo trước khi quyết định xử lý."
```

**Điều kiện vận hành:** đây là ví dụ **request-based SLO 99,9%**, dùng ngưỡng tỷ lệ lỗi `0.0144` và `0.006` (không dùng số `14.4` trực tiếp để so error ratio). Các mẫu số phải có traffic và không `NaN`; alert thiếu dữ liệu/targets phải **độc lập**.

Không thêm `for: 1h` chỉ vì cửa sổ dài 1 giờ: làm vậy chậm phát hiện sự cố. Nếu cần chống jitter có thể xem một `for` rất ngắn sau kiểm nghiệm, nhưng mọi `for` đều thêm độ trễ.

### Validate trước khi nạp

```bash
promtool check rules /etc/prometheus/slo-rules.yml
```

Sau khi triển khai theo quy trình được phép, đối chiếu các series recording, labels và alerts trong Prometheus UI. Không chạy lệnh reload hay sửa cấu hình production chỉ để thực hiện bài học.

## 13. Tại sao multiwindow không thay thế kiểm tra tình trạng đo?

Alert đa cửa sổ có thể **không firing** khi:

- Không có requests trong cửa sổ ngắn: ratio là `NaN` hoặc rỗng.
- Toàn bộ job mất khỏi service discovery: Counter không còn sample mới, `rate` dần rỗng.
- Instrumentation ngừng xuất `result="bad"`: numerator không còn, nếu dùng zero fallback sai sẽ báo 0%.
- Recording rule bỏ lỡ các kỳ evaluation hoặc quá tải.
- Prometheus/receiver bị gián đoạn; không còn hệ thống nào thực thi alert.
- SLO bị ảnh hưởng ở lớp client/gateway nhưng metrics backend vẫn báo khỏe.

**Bổ sung health alerts** theo đường đo:

```promql
# Target vẫn theo dõi nhưng scrape thất bại.
up{job="api"} == 0

# Hoàn toàn không có target api.
absent(up{job="api"})

# Thiếu metric SLO bắt buộc ở một target đang UP.
(up{job="api"} == 1)
unless on (job, instance)
slo_requests_total{job="api",result="good"}

# Số samples raw của một Counter trong cửa sổ.
count_over_time(slo_requests_total{job="api",result="good"}[10m])
```

Các biểu thức này chỉ có ý nghĩa khi `job/instance` trên `up` và Counter đại diện **cùng target**, metric `good` luôn được khởi tạo, và chỉ tiêu inventory phù hợp. `absent(up{job="api"})` không phát hiện một trong mười replicas biến mất nếu chín replicas còn lại vẫn hiện diện; phải giám sát **số replica mong đợi**.

## 14. Low traffic: một lỗi có thể làm burn rate cực lớn

Ví dụ service chỉ có **10 requests mỗi giờ**, một request lỗi:

```text
Bad/total       = 1/10 = 10%
SLO             = 99,9%; error allowance = 0,1%
Burn rate       = 10% / 0,1% = 100×
```

Với giả định 10 requests/giờ đều đặn trong 30 ngày, có khoảng 7.200 requests và ngân sách khoảng **7,2 bad requests**. Một bad request đã dùng khoảng **13,9% ngân sách kỳ**. Đây không nhất thiết là outage hệ thống; có thể là một lỗi độc lập do client, mạng hoặc service. Nhưng theo contract SLO thì lỗi vẫn có trọng lượng lớn.

### Vì sao tỉ lệ 10% có thể thiếu ổn định về mặt suy luận?

- Số lượng observations nhỏ: chỉ thêm một lỗi nữa sẽ thay đổi ratio từ 10% lên 20%.
- 10 requests không phải mẫu ngẫu nhiên bảo đảm đại diện mọi hành vi người dùng.
- Một job chỉ hoạt động buổi sáng có thể **không có request** ở 5 phút gần nhất.
- Retry hoặc batch nhiều requests cùng một giao dịch có thể làm observations phụ thuộc nhau.
- Mất một scrape có thể khiến toàn bộ cửa sổ chỉ có ít points, `rate` rỗng.

Giải pháp **không phải giả bộ bỏ qua mọi lỗi low-traffic**. Cân nhắc SLO phù hợp và mức độ ảnh hưởng, dùng **số request thực tế**, window dài hơn, event-level data, synthetic checks, và chính sách page/ticket khác nhau. Với giao dịch cực quan trọng, **một lỗi** vẫn có thể đáng page theo yêu cầu nghiệp vụ.

### Đọc burn rate cùng request volume

Trên dashboard, không chỉ vẽ ratio; thêm:

```promql
# Eligible requests ước tính trong 1h, theo service.
sum by (cluster, service) (
  increase(slo_requests_total{result=~"good|bad"}[1h])
)

# Bad requests ước tính trong 1h, theo service.
sum by (cluster, service) (
  increase(slo_requests_total{result="bad"}[1h])
)
```

`increase()` là **ước tính có ngoại suy và reset correction**; không phải bộ đếm event chính xác tuyệt đối nếu scrape bị mất. Với yêu cầu kiểm toán, dùng nguồn request logs/events có chính sách dedupe.

## 15. Tính SLI theo HTTP status: 5xx không tự bằng mọi bad request

Một query vận hành thường gặp:

```promql
sum by (service) (
  rate(http_requests_total{job="api",status=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total{job="api"}[5m])
)
```

Đây là **tỷ lệ 5xx trên những requests được Counter đo**, **không mặc nhiên là error ratio chính thức của SLO**. Nó có thể không đếm:

- Client timeout trước khi HTTP response được ghi ở ứng dụng.
- Request bị chặn bởi load balancer, ingress, gateway hoặc DNS/TLS.
- Request thất bại mà ứng dụng ghi status `200` nhưng payload báo lỗi.
- Request bị hủy/cancel: tính good hay bad tùy hợp đồng.
- Các HTTP `429` hoặc `4xx` do service quá tải: có thể thuộc SLO nhưng không phải 5xx.
- Những requests bị lấy mẫu (sampling) hoặc chỉ đo trên một phần traffic.

Nhãn status có thể tên `code`, `status`, `status_code` tùy instrumentation. **Không đổi regex mà chưa kiểm tra tên nhãn và contract**. Nếu mục tiêu là chất lượng từ người dùng, chọn ranh giới đo phù hợp (gateway/edge và synthetic/user monitoring) thay vì chỉ nhìn backend handler.

## 16. Retry, cache và nhiều tầng đo gây đếm trùng hoặc che lỗi

Giả sử khách hàng gửi **1 request logic**, gateway gọi backend **3 attempts**: hai lần đầu 503, lần cuối 200.

| Điểm đo | Số request | Bad | SLI diễn giải |
| --- | ---: | ---: | --- |
| Backend attempts | 3 | 2 | 66,7% attempts lỗi |
| Gateway logical request | 1 | 0 (nếu đáp ứng deadline) | Trải nghiệm cuối thành công |
| Gateway logical request, deadline đã quá | 1 | 1 | Người dùng vẫn bị lỗi dù backend trả 200 cuối |

Tất cả đều có thể là metrics **đúng tại lớp đo**, nhưng SLO user-facing cần chọn **một** cách đếm nhất quán. Đừng cộng Counter gateway với Counter backend rồi coi đó là “total requests”.

Tương tự, cache hit nhanh có thể làm SLI tổng tốt hơn trong khi một tuyến không cache bị lỗi nặng. Cần tách chiều `route`/`region`/`tier` khi có SLO riêng; nhưng không đưa `user_id`/`request_id` vào labels gây cardinality vô hạn.

## 17. Tổng hợp có trọng số có thể che một cohort rất xấu

Giả sử cùng một dịch vụ có traffic:

| Vùng | Eligible requests | Bad | Error ratio |
| --- | ---: | ---: | ---: |
| Region A | 100.000 | 100 | 0,1% |
| Region B | 100 | 50 | **50%** |
| **Tổng** | **100.100** | **150** | **≈ 0,1499%** |

Nếu chỉ nhìn tổng, hệ thống có error ratio gần 0,15%. Nhưng **50% requests tại region B đang thất bại**. Một dashboard chỉ hiển thị fleet aggregate che mất một phân khúc rất nghiêm trọng.

### Tính đúng error ratio tổng

\[
r_{\mathrm{global}}=
\frac{B_A+B_B}{N_A+N_B}
=\frac{150}{100100}\approx0.1499\%.
\]

Không tính `(0.1% + 50%)/2` rồi gọi đó là global error rate: đó là trung bình không trọng số các tỷ lệ, sai khi volumes khác nhau.

### PromQL theo cohort

```promql
sum by (cluster, service, region) (
  rate(slo_requests_total{result="bad"}[5m])
)
/
sum by (cluster, service, region) (
  rate(slo_requests_total{result=~"good|bad"}[5m])
)
```

**Chỉ phân theo `region` nếu metric thực sự có nhãn `region`**, và nếu mỗi request được phân một vùng nhất quán. SLO được ký theo toàn fleet hay từng region quyết định mức cảnh báo chính thức; vẫn có thể thêm dashboard theo cohort để không bỏ sót tác động tới nhóm nhỏ.

## 18. Latency SLO: histogram fraction khác p95

Một SLO độ trễ có thể quy định:

> **95% eligible requests hoàn tất trong ≤ 300 ms.**

Nếu histogram classic có bucket chính xác `le="0.3"`, có thể đo tỷ lệ **good latency requests**:

```promql
sum by (service) (
  rate(http_request_duration_seconds_bucket{le="0.3"}[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)
```

Với trường hợp không âm và Counter đủ dữ liệu, **bad fraction** là `1 - good fraction`:

```promql
1 -
(
  sum by (service) (
    rate(http_request_duration_seconds_bucket{le="0.3"}[5m])
  )
  /
  sum by (service) (
    rate(http_request_duration_seconds_count[5m])
  )
)
```

**Điều kiện:** Histogram phải đo đúng population đủ điều kiện. Nếu requests timeout không bao giờ được gọi `observe`, histogram sẽ bỏ sót những latency xấu nhất. Cần đếm cả timeout ở ranh giới nhận request hoặc dùng event-level success/failure metric.

### Native histogram

```promql
1 - histogram_fraction(
  0,
  0.3,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
```

Native `histogram_fraction` thường **nội suy theo bucket resolution**, nên ngưỡng 300 ms không nhất thiết được đếm chính xác. Classic bucket ở **đúng ngưỡng SLO** có thể tốt hơn cho quyết định “bao nhiêu request chậm” nếu các events đều được instrument. Với native histogram, cần biết bucket schema và sai số ước lượng.

### Tại sao không dùng p95 làm trực tiếp “budget consumed”?

`histogram_quantile(0.95, ...)` ước lượng một **giá trị độ trễ**, không trả **số lượng requests vi phạm ngưỡng**. Nó không cộng được theo replicas hoặc theo ngày bằng phép lấy trung bình p95. Khi ngân sách lỗi được định nghĩa theo **fraction requests vượt 300 ms**, cần tính **số bad/total**, không suy phần ngân sách đã tiêu từ một số p95 duy nhất.

## 19. Time-based availability: `up` không phải availability người dùng

Metric `up` do Prometheus tạo:

- `up=1`: lần scrape target thành công.
- `up=0`: target vẫn được theo dõi nhưng scrape thất bại.
- `up` **vắng mặt**: không có series được chọn ở mốc đó (có thể target bị xóa khỏi discovery).

```promql
avg_over_time(up{job="api"}[24h])
```

chỉ cho **tỷ lệ samples `up` bằng 1 trong các samples đã quan sát**. Nó không tự là “24h user availability” vì:

- Prometheus có thể bị downtime; những kỳ scrape không tồn tại **không được đếm là 0**.
- Scrape thành công không chứng minh HTTP business transaction thành công.
- Một target có thể bị rút khỏi discovery, khiến cả `up=0` và `up=1` biến mất.
- Phép đo theo sample có thể có tần suất khác nhau khi cấu hình thay đổi.

Nếu SLO time-based, định nghĩa health từ **các probe/transactions đại diện cho trải nghiệm người dùng**, ghi một observation cho mỗi time slot với cơ chế xử lý slot không biết trạng thái; không lấy `up` backend thay làm đáp án.

### Synthetic monitoring vẫn có phạm vi giới hạn

`probe_success` của blackbox exporter cho biết **probe từ một vantage point** thành công; không đảm bảo mọi mạng, region hoặc tài khoản đều trải nghiệm giống nhau. Thiết kế nhiều vantage points nếu SLO yêu cầu, và quy ước xử lý lần probe bị mất.

## 20. Khoảng trống dữ liệu và sai thời gian làm burn rate méo

| Lỗi đo/TSDB | Biểu đồ có thể trông như | Rủi ro khi diễn giải |
| --- | --- | --- |
| Target down nhưng Counter bị stale | Error ratio rỗng | Sai lầm: “0% lỗi” |
| Replica bị loại khỏi discovery | Tổng vẫn có series từ replicas khác | Che mất phạm vi bị lỗi |
| Metrics có explicit timestamp cũ | Truy vấn hiện tại không thấy | Sai giờ, đánh giá thấp lỗi |
| Remote write chậm | Backend trung tâm thiếu đoạn cuối | Alert đến muộn hoặc không đến |
| Scrape bị lỡ | `rate` thiếu samples hoặc ngoại suy | Error ratio/volume sai lệch |
| `result="bad"` không pre-initialize | Numerator vắng mặt | Không có series ≠ 0 lỗi |
| Clock skew / query timezone sai | Sự cố lệch giờ trên Graph | Sai tương quan incident |
| Counter reset do restart | Raw Counter giảm | `rate` xử lý nếu giữ series per-instance |
| Nhãn `service` thay đổi | Series bị tách hoặc gộp | Ngân sách kỳ không nhất quán |
| Native histogram mixed types | Series bị loại, có warnings | Latency SLI thiếu population |

### Kiểm tra độ mới sample

```promql
time() - timestamp(up{job="api"})
time() - timestamp(slo_requests_total{result="good"})
```

Hai biểu thức trả tuổi của **sample được instant selector chọn**, không phải tuổi của request cuối cùng. Nếu series đã stale, kết quả **rỗng**; muốn biết metric có mặt trong cửa sổ, dùng `present_over_time(metric[10m])`, nhưng nó cũng **không khẳng định metric đang live**.

### Kiểm tra sample coverage

```promql
count_over_time(up{job="api"}[30m])
sum_over_time(up{job="api"}[30m])
```

`count_over_time` đếm số samples `up` (kể cả giá trị 0), còn `sum_over_time` cộng các giá trị 0/1. Chúng không tự chứng minh đã có đủ mọi kỳ scrape kỳ vọng; phải so với lịch scrape, số target mong đợi và trạng thái Prometheus.

## 21. Đọc burn rate cùng Grafana: cấu trúc dashboard nên có

Một dashboard SLO có thể chia thành các panel:

| Panel | Nội dung | Cách đọc |
| --- | --- | --- |
| **Current SLI** | Good/total của kỳ và cửa sổ ngắn | Có đạt mục tiêu không, nhưng phải kèm sample volume |
| **Burn 5m, 1h, 30m, 6h** | Error ratio từng window chia allowance | Đánh giá tốc độ tiêu hao hiện tại |
| **Requests / Bad count** | `increase` hoặc số đếm event từ hệ thống SLO | Biết mức độ ảnh hưởng tuyệt đối |
| **Budget used / remaining** | Bad kỳ / allowed bad kỳ | Biết còn room theo hợp đồng SLO |
| **Traffic and cohort** | Request volume, region, route, tier | Tránh aggregate che nhóm nhỏ |
| **Telemetry health** | `up`, target count, metric presence, remote lag | Biết có đang mất dữ liệu hay không |
| **Annotations** | Deploy, outage, config/label changes | Liên hệ sự cố với thay đổi |

### Quy tắc hiển thị

- Burn rate dùng **đơn vị ×**, không phải phần trăm.
- Error ratio dùng **% bad requests**; budget used cũng là **% budget**, phải đặt legend riêng.
- Dòng p95 dùng **seconds/milliseconds**, không thể đặt chung trục với burn 14,4× rồi ngụ ý quan hệ tuyến tính.
- **No data** phải hiển thị khác **0**, không dùng “null as zero” không kiểm soát.
- Với SLO calendar-month, panel phải thể hiện ranh giới tháng; mặc định “last 30 days” không tương đương.
- Có timezone rõ ràng khi so incident logs: Prometheus thời gian đánh giá thường biểu diễn bằng Unix time và API RFC3339, Grafana có thể dùng browser timezone.

## 22. Quy trình runbook: khi thấy burn rate vượt ngưỡng

```mermaid
flowchart TD
    A["Burn rate cao / Page SLO"] --> B["Xác nhận đúng kỳ SLO,<br/>eligible và bad contract"]
    B --> C{"Đủ data và traffic?"}
    C -->|Không| D["Telemetry-health incident:<br/>up, targets, missing series, ingest lag"]
    C -->|Có| E["Xác định error ratio<br/>và absolute bad count"]
    E --> F["Phân theo region, route,<br/>tier và deployment"]
    F --> G{"Client impact được quan sát?"}
    G -->|Có| H["Giảm tác động: rollback,<br/>reroute, scale theo runbook"]
    G -->|Chưa đủ rõ| I["Đối chiếu gateway logs,<br/>traces và synthetic monitoring"]
    H --> J["Theo dõi burn 5m/1h,<br/>budget kỳ và health"]
    I --> J
    D --> J
```

### Các bước cụ thể

1. **Xác định chính sách SLO** đang áp dụng: 99,9% hay 99,95%, request-based hay time-based, cửa sổ trượt hay lịch.
2. **Kiểm tra nguồn đo**: labelset, Targets, tần suất scrape, freshness, query API warnings/infos, recording rules đang chạy.
3. **Đọc cả numerator và denominator**: lỗi tuyệt đối bao nhiêu, traffic ra sao, ratio có `NaN`/rỗng không?
4. **Xem nhiều cửa sổ**: 5 phút/1 giờ và 30 phút/6 giờ để phân biệt incident đang diễn ra hay dư âm.
5. **Phân theo cohort**: cluster, region, route template, customer tier nếu hợp đồng và cardinality cho phép.
6. **So sánh phép đo khác**: gateway logs, traces, real user monitoring và synthetic probes; ghi rõ nguồn có thể mù ở đâu.
7. **Xác định nguyên nhân**: deploy, upstream, DNS, quota, overload, data pipeline; không mặc định mọi 5xx là do chính service.
8. **Xử lý theo runbook**: rollback, giảm tải, reroute hoặc cô lập vùng khi có bằng chứng, tránh thay đổi gây tác động không cần thiết.
9. **Đánh giá lại budget đã dùng** từ dữ liệu kỳ, không suy thẳng từ một spike 5m.
10. **Lập postmortem/điều chỉnh SLO** nếu instrumentation thiếu sự kiện hoặc contract không đại diện người dùng.

**Lưu ý:** burn-rate alert là tín hiệu điều tra và ưu tiên, không phải bằng chứng độc lập để tự động tắt release. Quyết định release freeze hoặc thay đổi production cần chính sách dịch vụ và trách nhiệm vận hành cụ thể.

## 23. Câu hỏi “mức tiêu hao” nào thuộc loại nào?

| Câu hỏi của on-call | Chỉ số cần đọc | Điều không thể suy trực tiếp |
| --- | --- | --- |
| “Tỷ lệ lỗi hiện đang nghiêm trọng không?” | Error ratio 5m/1h, burn rate | Bao nhiêu % budget kỳ đã mất |
| “Kỳ này đã tiêu bao nhiêu ngân sách?” | Bad và total **trong toàn kỳ**, SLO allowance | Từ chỉ một `rate[5m]` |
| “Sự cố đã dừng?” | Cửa sổ ngắn, last-error timestamp, trải nghiệm kiểm chứng | Từ cửa sổ dài đang giảm chậm |
| “Người dùng nào bị ảnh hưởng?” | Cohort metrics, gateway logs, RUM, traces | Từ `sum(rate(5xx))` toàn fleet |
| “API khỏe chứ?” | User-facing SLIs + telemetry health | Từ `up=1` |
| “Có phải không có lỗi?” | Numerator 0 và denominator hợp lệ, coverage đầy đủ | Từ vector rỗng |
| “p95 vượt SLO nên đã tiêu bao nhiêu budget?” | Đếm fraction requests **trên ngưỡng** | Từ riêng giá trị p95 |
| “Còn được phép release không?” | SLO policy, budget, rủi ro rollout, doanh nghiệp | Từ burn 14,4× tự nó |

## 24. Những giới hạn suy luận cần viết rõ bên cạnh số đo

### 24.1. Tập quan sát không đại diện toàn bộ người dùng

Một API backend chỉ đếm các requests **đã đi qua handler**. Người dùng lỗi DNS/TLS, gateway drop hoặc mất kết nối trước handler có thể **không bao giờ được đếm**. Khi nói “99,94% thành công”, phải thêm “**trong tập requests đã đo tại ranh giới X**”.

### 24.2. Metrics tổng hợp không chứng minh nguyên nhân

Error rate tăng sau deployment là **tương quan thời gian**, không tự chứng minh deployment là nguyên nhân. Cần xem traces, logs, changes, dependency errors, traffic shift và phân tích thực nghiệm phù hợp.

### 24.3. Percentiles không cộng được

P95 của hai replicas **không** thể lấy trung bình để ra p95 toàn fleet. Ngay cả với histogram, quantile phụ thuộc bucket resolution; không biến một giá trị p95 thành phần budget consumed mà không biết **số requests vi phạm ngưỡng**.

### 24.4. Missing telemetry không thể mặc định là good

Trong incident nặng, metrics pipeline có thể mất đầu tiên. **No data không bằng 0 lỗi**. Mỗi SLO cần chính sách unknown: bỏ khỏi mẫu số, tính như bad, hay tách riêng và báo trạng thái không xác định. Mỗi lựa chọn ảnh hưởng kết quả và cần được công bố.

### 24.5. Sampling và phụ thuộc giữa sự kiện

Nếu đo 1% request traces và tỷ lệ lỗi suy từ traces, cần biết phương pháp sampling; **tail-based sampling** có thể ưu tiên errors nên tỷ lệ lỗi trong mẫu **không đại diện toàn bộ traffic**. Prometheus Counter thu đầy đủ events ở nơi instrument sẽ phù hợp hơn cho SLO đếm requests, nếu không bị drop.

### 24.6. SLO không đồng nghĩa tác động kinh doanh

100 bad requests của một khách hàng quan trọng và 100 bad requests của các request tự động có thể được ngân sách tính như nhau nếu contract đếm requests thuần. Đó là một **quyết định định nghĩa SLO**, không phải khuyết điểm tính toán. Muốn trọng số khác cần SLO theo tier/hành trình nghiệp vụ được thống nhất.

### 24.7. Dữ liệu đến muộn và chỉnh lại quá khứ

Remote write delayed, backfill hoặc counter timestamp explicit có thể làm biểu đồ lịch sử khác sau khi dữ liệu tới. Cần quy định khi nào **số liệu SLO kỳ được chốt**, cách xử lý late arrivals và độ trễ chấp nhận được.

### 24.8. Số liệu báo cáo không thể chính xác hơn cảm biến

`rate()`/`increase()` dùng sampling và extrapolation; classic/native histogram dùng bucket approximation; Synthetic probes chỉ nhìn từ các điểm mạng có sẵn. Không ghi SLI “99,99987% chính xác” nếu nguồn đo và sampling không đủ độ phân giải để hỗ trợ kết luận ấy.

## 25. Bài tập thực hành và đáp án

### Bài 1 — Ngân sách kỳ

**Đề:** SLO 99,9%; 2.000.000 eligible requests, 1.200 bad. Hỏi allowed bad, used fraction, remaining fraction.

**Đáp án:** Allowed = **2.000**, used = **60%**, remaining = **40%** (tương đương 800 bad requests trong quy ước giữ N kỳ này).

### Bài 2 — Burn rate 6×

**Đề:** SLO 99,9% và error ratio 0,6% trong 30 phút. Burn rate?

**Đáp án:** `0.006 / 0.001 = 6×`. Không nhầm với 6% bad requests.

### Bài 3 — “14,4×/1h = 2%” có luôn đúng?

**Đáp án:** Chỉ là xấp xỉ **dựa trên thời gian/traffic đủ đều**. Với request-based SLO, phần budget kỳ tiêu trong một giờ là `bad_requests_1h / (0.001 * total_requests_period)`. Nếu traffic giờ đó tăng 36 lần bình thường, phần budget mất sẽ lớn hơn phép 2% tham chiếu.

### Bài 4 — Tại sao `0/0` không phải 0% lỗi?

**Đề:** Không có request trong 5 phút, cả total rate và bad rate bằng 0.

**Đáp án:** `0/0` là `NaN`, không có đủ bằng chứng request để kết luận good/bad SLI. Hiển thị no traffic/no observations và dùng health probes nếu cần đo availability.

### Bài 5 — Counter bad chưa có series

**Đề:** `rate(slo_requests_total{result="bad"}[5m])` rỗng, total rate > 0.

**Đáp án:** Có thể chưa pre-initialize Counter bad, hoặc instrumentation/drop đã làm mất metric. Nên pre-initialize bad=0 ở nguồn; chỉ dùng zero fallback khi **đã chứng minh** metric contract và coverage; đồng thời có alert missing metric.

### Bài 6 — Đếm requests hay attempts?

**Đề:** Gateway xử lý một request logic, backend gọi ba attempts (503,503,200), cuối cùng trả 200 trong deadline.

**Đáp án:** User-facing good theo contract gateway có thể là **1/1**, backend attempt success chỉ **1/3**. Không cộng hai tập dữ liệu và không thay ranh giới đếm giữa kỳ SLO.

### Bài 7 — Vì sao một vùng lỗi nghiêm trọng vẫn mờ trong fleet?

**Đề:** Region A có 100.000 requests/100 bad, B có 100 requests/50 bad.

**Đáp án:** Global ratio = `150/100100≈0.1499%`; B riêng **50%**. Cần dashboard cohort và SLO vùng nếu có yêu cầu, không lấy trung bình đơn giản hai tỷ lệ.

### Bài 8 — Khi nào Page 14,4×?

**Đề:** 1h error ratio 2%, 5m error ratio 0,2%, SLO 99,9%. Có thỏa cặp cửa sổ 14,4×?

**Đáp án:** Không. Cửa sổ dài 2% vượt **1,44%**, nhưng cửa sổ ngắn 0,2% **không vượt 1,44%**. Cặp nhanh không phát tín hiệu lỗi đang cháy ở mức đó; vẫn kiểm tra các cấp khác và nguyên nhân.

### Bài 9 — Giá trị p95 có phải số bad requests?

**Đáp án:** Không. p95 là **một giá trị latency ước lượng**, không phải đếm lượng requests vượt threshold. Với SLO ≤300ms, dùng số successful latency requests/total hoặc `histogram_fraction`, hiểu rõ sai số bucket.

### Bài 10 — `up=1` có đồng nghĩa đạt SLO?

**Đáp án:** Không. Nó chỉ cho biết scrape của target được theo dõi đã thành công. Gateway, DNS, client timeout và business failure vẫn có thể tồn tại.

### Bài 11 — Budget dùng trên rolling 30d có thể tăng lại?

**Đáp án:** Có. Khi lỗi cũ rời cửa sổ, hoặc thêm nhiều good requests mới làm thay đổi mẫu số, tỷ lệ budget used có thể giảm. Cần thể hiện rõ **kỳ và mẫu số**.

### Bài 12 — Missing scrape và tỉ lệ lỗi

**Đề:** Trong sự cố lớn, Counter biến mất và Grafana hiển thị `No data`. Có nên ép về error ratio=0 để tránh alert?

**Đáp án:** Không. Phải báo lỗi telemetry/availability theo policy và điều tra scrape/ingest; `No data` không chứng minh không có lỗi.

### Bài 13 — Request-based so với time-based budget

**Đề:** SLO uptime 99,9% trong 30 ngày, downtime thực 15 phút. Tỷ lệ budget thời gian đã dùng?

**Đáp án:** Allowed downtime = **43,2 phút**; dùng `15/43.2≈34.7%`. Không thể dùng cùng phép tính để kết luận % budget request-based nếu chưa biết request volume.

### Bài 14 — Tại sao `sum(increase(counter[30d]))` chưa chắc là số official?

**Đáp án:** Có extrapolation, retention có thể thiếu, resets/labels có thể đổi và events trước instrumentation có thể không được đo. Với số liệu SLO chính thức cần nguồn accounting và chính sách chốt dữ liệu rõ ràng.

## 26. Checklist vận hành trước khi tin một con số error budget

1. Đã có **SLI contract** ghi rõ eligible, good, bad, ranh giới đo và kỳ SLO chưa?
2. SLO là **request-based hay time-based**, rolling 30d hay calendar month?
3. Ngân sách được tính theo **số request kỳ** hay theo đơn vị thời gian?
4. Burn rate được tính bằng **error ratio / (1-SLO)**, không nhầm tỷ lệ %?
5. Đã phân biệt burn hiện tại với **budget used/remaining trong toàn kỳ**?
6. Khi nói 2% budget trong 1 giờ, đã nêu giả thiết phân bố traffic?
7. Có đọc **bad request count, total request count** cùng với tỷ lệ không?
8. Counter bad/good có **pre-initialize** và không mất series trước khi có event?
9. Có tính `rate`/`increase` **theo từng Counter** trước khi aggregate?
10. Labels `cluster, service, instance, result` có contract ổn định và không collision?
11. Numerator và denominator đang đếm **cùng population và cùng thời gian**?
12. Khi denominator bằng 0, đã phân biệt **no traffic**, `NaN` và missing series?
13. Các retry, cache hits, gateway drops và client timeouts đã được phân loại đúng?
14. `5xx` có thật sự đủ để đại diện **bad request** theo SLO không?
15. Với latency SLO, đã dùng **fraction requests** thay vì suy budget từ p95?
16. Classic histogram có bucket tại SLO threshold hay đang nội suy?
17. Native histogram có biết resolution và approximation của `histogram_fraction`?
18. Có dashboard theo region/route/tier để tránh aggregate che cohort nhỏ?
19. Các multiwindow burn alerts có long + short window và ngưỡng đúng với SLO?
20. Có health alerts cho **`up=0`**, mất target, thiếu metric và rule evaluation?
21. Có kế hoạch xử lý low-traffic service, không page chỉ vì tỷ lệ dao động ngẫu nhiên?
22. Đã kiểm tra data delay, clock skew, staleness và remote-write lag?
23. Prometheus TSDB có retention đủ để tính kỳ SLO đang hiển thị không?
24. Có hiểu `increase` là ước lượng, không mặc định số đếm exact phục vụ kiểm toán?
25. Có giữ **No data khác zero** trong Grafana và mọi quy tắc ghi nhận?
26. Có cơ chế đánh dấu provenance, thời điểm chốt và chính sách sửa dữ liệu lịch sử?
27. Trước khi điều chỉnh release/rollback, đã xác minh **tác động người dùng** bằng nhiều nguồn?
28. Các câu kết luận trên dashboard có nêu **giới hạn của nguồn đo** hay không?

**Tổng kết:** Error budget không đơn giản là “99,9% uptime” và một đường Graph xanh. Muốn đọc mức tiêu hao đúng, phải **đếm bad/eligible trong cùng kỳ SLO**, phân biệt **burn rate tức thời** với **phần budget đã dùng**, đồng thời kiểm tra khả năng đo của Prometheus và các nguồn bổ sung. Multiwindow burn-rate alerts rất hữu ích cho ưu tiên ứng cứu; tuy nhiên **low traffic, missing data, sampling, histogram interpolation, retries, cohort imbalance và sự khác biệt request-based/time-based** đều giới hạn những kết luận có thể rút ra. Một hệ thống quan sát tốt không chỉ cho ra con số, mà còn cho biết **đó là phép đo của ai, trong khoảng nào, và điều gì chưa được quan sát**.

### Tài liệu tham khảo

- [Google SRE Workbook – Alerting on SLOs: burn-rate và multiwindow alerts](https://sre.google/workbook/alerting-on-slos/)
- [Google SRE Workbook – Implementing SLOs](https://sre.google/workbook/implementing-slos/)
- [Prometheus – Query functions: rate, increase, histogram_fraction](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus – Querying basics: range, lookback và staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus – Operators: aggregation, vector matching và set operators](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus – Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus – Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus – Histograms and summaries: latency buckets](https://prometheus.io/docs/practices/histograms/)
- [Prometheus – Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/)
