# Kiểm tra tỷ lệ 0–1 với phần trăm 0–100 để tránh sai đơn vị

## 1. Vấn đề: cùng một dữ liệu có thể hiện thành 0,05%, 5% hoặc 500%

Trong chương **Chỉ số và ngưỡng** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, Grafana dùng để thiết kế dashboard và truy vấn metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Một trong các lỗi nguy hiểm nhất khi giám sát là **nhầm tỷ lệ ở thang 0–1 với phần trăm ở thang 0–100**: đường biểu đồ vẫn có vẻ hợp lý nhưng ngưỡng cảnh báo, màu panel hoặc kết luận về sức khỏe dịch vụ có thể sai **100 lần**.

Ví dụ một hệ thống có **50 request HTTP 5xx trên 1.000 request**. Tỷ lệ lỗi đúng là:

~~~text
error_ratio = 50 / 1000 = 0.05                (tỷ lệ, thang 0–1)
error_percent = 0.05 × 100 = 5                (giá trị số ở thang 0–100)
Cách viết cho người xem: 5%
~~~

Cùng tỷ lệ lỗi đó, các cấu hình có thể khiến Grafana hiển thị rất khác nhau:

| Giá trị query trả về | Unit trong Grafana | Giá trị hiển thị | Đánh giá |
| ---: | --- | --- | --- |
| `0.05` | **Percent (0.0–1.0)** | **5%** | Đúng |
| `5` | **Percent (0–100)** | **5%** | Đúng |
| `0.05` | **Percent (0–100)** | **0.05%** | Sai 100 lần về mặt biểu diễn |
| `5` | **Percent (0.0–1.0)** | **500%** | Sai 100 lần về mặt biểu diễn |

Một panel hiển thị **0.05%** có thể làm nhóm bỏ qua sự cố có lỗi thực **5%**. Một ngưỡng đánh đỏ ở `80` có thể không bao giờ kích hoạt nếu query chỉ trả `0.8`. Đổi màu hoặc chữ số thập phân **không sửa được** sai lầm đơn vị.

**Mục tiêu bài học:** sau khi học, bạn có thể:

1. Xác định ngữ nghĩa, tử số/mẫu số và **thang đo** của mỗi chỉ số.
2. Quy đổi chính xác giữa ratio `0–1` và percentage `0–100`, kể cả các trường hợp `0`, `1` và dữ liệu thiếu.
3. Chọn đúng unit trong Time series, Stat, Gauge và Table; phân biệt dữ liệu gốc với cách hiển thị.
4. Cấu hình ngưỡng trực quan và ngưỡng alert theo **giá trị số thực sự được so sánh**.
5. Xác minh các phép tính PromQL, LogQL và SQL mà không nhân 100 hai lần, làm tròn quá sớm hoặc che giấu mẫu số bằng 0.
6. Phát hiện lỗi trong dashboard variables, transformations, field overrides và provisioning.

> **Nguyên tắc cốt lõi:** trước khi đặt đơn vị hay ngưỡng, hãy ghi rõ một câu: “Query này trả số từ **0 đến 1** hay **0 đến 100**, trong điều kiện nào?”. Chỉ khi có câu trả lời mới cấu hình panel.

## 2. Phân biệt ratio, percentage, percentage point và tốc độ

### 2.1. Hai thang đo cho cùng một tỷ lệ

Tỷ lệ (ratio/fraction) dùng phép chia cùng đơn vị:

\[
r = \frac{\text{số lượng sự kiện thỏa điều kiện}}{\text{tổng số sự kiện được xét}}
\]

Nếu tử số là **tập con** của mẫu số, mẫu số dương, không đếm lặp và phạm vi thống nhất thì `0 ≤ r ≤ 1`. Phần trăm số học:

\[
p = 100 \times r
\]

Với `r = 0.05`, phần trăm tương đương `p = 5`, và khi diễn đạt bằng văn bản viết **5%**. Không nhầm:

- **5%** là tỷ lệ `0.05`.
- **0.05%** là tỷ lệ `0.0005`.
- **0.5** ở thang 0–1 là **50%**, không phải 0.5%.
- **1** ở thang 0–1 là **100%**.
- **100** ở thang 0–100 là **100%**.

~~~text
Ratio (0–1)            Percent (0–100)         Diễn giải
0.0000                 0.00                    0%
0.0010                 0.10                    0,1%
0.0050                 0.50                    0,5%
0.0100                 1.00                    1%
0.0500                 5.00                    5%
0.2500                25.00                    25%
0.8000                80.00                    80%
0.9950                99.50                    99,5%
1.0000               100.00                    100%
~~~

Trong tiếng Việt, ví dụ văn xuôi có thể dùng dấu phẩy thập phân. **Trong code/PromQL/SQL và ngưỡng dạng số, dùng dấu chấm** như `0.05`, `5` và `99.9` theo cú pháp công cụ.

### 2.2. Percentage point không phải thay đổi tương đối

Nếu tỷ lệ lỗi tăng từ **2% lên 5%**:

- Tăng **3 điểm phần trăm** (3 percentage points).
- Tăng tương đối **150%** so với mốc cũ: `(5 - 2) / 2 × 100 = 150%`.

Không nói “tăng 3%” nếu ý là tăng 3 điểm phần trăm. Trong Grafana, phép trừ giữa hai series đã được chuẩn hóa thành **phần trăm 0–100** cho ra **điểm phần trăm**. Nếu trừ hai ratio ở thang 0–1, chênh lệch `0.03` là **3 điểm phần trăm**, không phải 0.03%.

### 2.3. Không phải số nào mang dấu % cũng bị chặn trong 0–100

Một **tỷ trọng lỗi trên tổng request**, **tỷ lệ thành công** hoặc **phần trăm sử dụng một quota cố định** thường được dự kiến trong [0, 100%] nếu tử/mẫu đúng ngữ nghĩa. Nhưng:

- **Tốc độ tăng trưởng** `(hiện tại - trước đó)/trước đó` có thể âm hoặc vượt 100%.
- **CPU của một tiến trình** đo bằng CPU-seconds/second có thể vượt 1 trên máy nhiều lõi; không được tự gọi 1.5 là 150% “của toàn máy” nếu chưa chuẩn hóa.
- **Phần trăm sử dụng so với quota** có thể vượt 100% nếu hệ thống cho phép overcommit hoặc mẫu số khác thực tế.
- **Burn rate của error budget** là một tỷ số so với ngân sách lỗi, thường có thể lớn hơn 1 hoặc 100 theo cách biểu diễn; **không mặc định là phần trăm**.

Chỉ kẹp (clamp) giá trị vào [0,1] nếu định nghĩa nghiệp vụ và chất lượng nguồn thật sự cho phép. Kẹp tự động có thể che mất lỗi tính toán, thiếu label hoặc trùng đếm.

## 3. Hai đơn vị Percent trong Grafana khác nhau thế nào?

### 3.1. Chọn unit theo giá trị query trả về

Trong Grafana, ở phần **Standard options → Unit** của panel/field, thường có hai lựa chọn rõ nghĩa:

- **Percent (0.0–1.0)**: nhận giá trị số ở thang fraction, ví dụ `0.875`, rồi định dạng thành **87.5%**.
- **Percent (0–100)**: nhận giá trị đã được nhân 100, ví dụ `87.5`, rồi định dạng thành **87.5%**.

Cả hai đều có thể hiện ký hiệu **%**; việc có cùng hậu tố không có nghĩa chúng nhận cùng một thang giá trị.

| Tình huống | Giá trị thật từ nguồn | Unit phù hợp | Giá trị nhìn thấy |
| --- | ---: | --- | --- |
| Checkout lỗi 5 trên 100 request | `0.05` | Percent (0.0–1.0) | 5% |
| PromQL đã nhân `100 *` | `5` | Percent (0–100) | 5% |
| SLI thành công 99,9% | `0.999` | Percent (0.0–1.0) | 99.9% |
| SQL trả `ROUND(100.0 * ratio, 2)` | `99.9` | Percent (0–100) | 99.9% |
| Giá trị kiểm chứng `0.8` | `0.8` | Percent (0.0–1.0) | 80% |
| Giá trị kiểm chứng `80` | `80` | Percent (0–100) | 80% |

**Quan trọng:** đổi Unit là **đổi cách định dạng hiển thị**, không đồng nghĩa thay đổi toàn bộ series raw ở data source. Trong phần lớn trường hợp, phép tính query, transformations và cảnh báo phải được kiểm tra riêng trên giá trị số thực. Khi cần biết đúng giá trị ở từng tầng, xem Query Inspector/Data frame, không chỉ nhìn Stat/Gauge đã được format.

### 3.2. Ba tầng phải tách riêng

~~~mermaid
flowchart LR
    A[Data source: tử số / mẫu số] --> B[Query: ratio 0–1 hoặc percent 0–100]
    B --> C[Transformations / expressions]
    C --> D[Field: Unit và Decimals]
    C --> E[Threshold colors theo giá trị được so sánh]
    D --> F[Time series / Stat / Gauge / Table]
    E --> F
    B --> G[Alert query và điều kiện riêng]
~~~

Một quy trình an toàn ghi rõ:

1. **Backend/Query:** có trả `0.05` hay `5`?
2. **Transforms/Expressions:** có phép nhân `100` hoặc một phép chia bổ sung không?
3. **Unit:** đang chọn Percent (0.0–1.0) hay Percent (0–100)?
4. **Threshold:** giá trị bước màu lưu là `0.05` hay `5`? Chế độ Absolute/Percentage là gì?
5. **Alerting:** điều kiện alert dùng giá trị raw `0.05` hay đã có phép đổi thành `5`?
6. **Visualization:** trục, min/max, decimals và màu có giúp người đọc hiểu đúng không?

Một trường hợp có `Query=0.05`, `Unit=Percent (0.0–1.0)` nhưng `Threshold=5` vẫn **sai** nếu threshold dùng so sánh tuyệt đối trên giá trị raw.

### 3.3. Decimals không phải phép đổi đơn vị

`Decimals` quyết định số chữ số hiển thị sau dấu thập phân. Ví dụ ratio `0.0007` là **0.07%**:

- Unit **Percent (0.0–1.0)**, Decimals = 2 → **0.07%**.
- Cùng dữ liệu, Decimals = 0 → có thể hiển thị **0%** do làm tròn.

Kết luận “không có lỗi” từ số **0%** được làm tròn là không đáng tin cậy. Với SLO cao như 99.9%/99.95%, cần hiển thị đủ chữ số để phân biệt tình trạng bình thường và vi phạm. Số chữ số hiển thị không tạo thêm độ chính xác của phép đo, và threshold không nên được suy lại từ nhãn đã làm tròn.

## 4. Ma trận phát hiện sai hệ số 100

Hãy luôn thử với một giá trị kiểm chứng khác 0 và khác 1, ví dụ **0.8 (80%)**.

| Query/Expression trả về | Panel Unit | Threshold cảnh báo mức lỗi `>5%` theo Absolute | Đúng hay sai? |
| ---: | --- | ---: | --- |
| `0.08` (8%) | Percent (0.0–1.0) | `0.05` | **Đúng**: hiện 8%, tô đỏ khi vượt 0.05 |
| `8` (8%) | Percent (0–100) | `5` | **Đúng**: hiện 8%, tô đỏ khi vượt 5 |
| `0.08` | Percent (0–100) | `5` | **Sai**: hiện 0.08%, threshold 5 không phản ánh 5% |
| `8` | Percent (0.0–1.0) | `0.05` | **Sai**: hiện 800%; đánh đỏ sớm và không còn ý nghĩa |
| `0.08` | Percent (0.0–1.0) | `5` | **Sai một phần nhưng nguy hiểm**: số hiển thị đúng 8%, ngưỡng không đúng |
| `8` | Percent (0–100) | `0.05` | **Sai một phần**: số hiển thị đúng 8%, ngưỡng báo đỏ từ 0.05% |

Bài học từ hai dòng cuối: **đúng unit hiển thị chưa đủ**. Kiểm tra ngưỡng phải độc lập.

### 4.1. Giá trị mốc nên thử

Cho cùng một query/panel, thử những giá trị có thể tái tạo hoặc lập bảng giấy:

| Ratio raw | Percent raw sau nhân 100 | Hiển thị đúng | Mục đích |
| ---: | ---: | --- | --- |
| 0 | 0 | 0% | Mốc không có lỗi (khi mẫu số dương) |
| 0.001 | 0.1 | 0.1% | Phát hiện lỗi khi decimals quá ít |
| 0.01 | 1 | 1% | Kiểm tra sai hệ số |
| 0.05 | 5 | 5% | Kiểm tra threshold 5% |
| 0.8 | 80 | 80% | Kiểm tra hai unit bằng mắt |
| 0.999 | 99.9 | 99.9% | Kiểm tra SLO/availability |
| 1 | 100 | 100% | Biên trên của tỷ lệ |

Dùng **giá trị nguồn thật** trong kiểm thử khi có thể. Một bảng giấy chỉ xác nhận phép toán, không chứng minh plugin/data source đang trả đúng schema.

## 5. Thresholds: phần trăm của chỉ số khác chế độ Percentage của ngưỡng

Grafana cho phép tạo các **threshold steps** để đổi màu hoặc hiển thị đường/vùng ngưỡng trong panel. Hai khái niệm thường bị lẫn:

1. **Chỉ số có đơn vị %**: giá trị được định nghĩa là ratio hoặc percent, ví dụ tỉ lệ lỗi 8%.
2. **Thresholds mode = Percentage**: giá trị threshold được hiểu **tương đối với khoảng min–max của trường được hiển thị**, không nhất thiết là “tỉ lệ lỗi 8%”.

### 5.1. Dùng Absolute để kiểm thử thang đo

Khi cần tô đỏ tỉ lệ lỗi **vượt 5%**, cách rõ ràng là dùng **Thresholds mode = Absolute** và chọn số theo query:

| Giá trị raw đang dùng | Ngưỡng Absolute tương ứng 5% | Trục/Gauge giới hạn khuyến nghị khi metric hợp lệ trong 0–100% |
| --- | ---: | --- |
| Ratio `0–1` | `0.05` | Min = 0, Max = 1 |
| Percent `0–100` | `5` | Min = 0, Max = 100 |

Một cấu hình màu minh họa với **error rate: giá trị cao hơn là xấu**:

~~~text
Query raw:           0.08
Unit:                Percent (0.0–1.0)
Thresholds mode:     Absolute
Base:                Green
Threshold step:      0.05 -> Red
Giá trị hiển thị:    8%
Màu kỳ vọng:         Red
~~~

Grafana sử dụng các bước ngưỡng theo miền giá trị và có quy tắc ở ranh giới; trong bài kiểm chứng, hãy **thử giá trị đúng bằng ngưỡng** bằng preview để xác định hành vi biên của phiên bản đang dùng. Với trường hợp “cao hơn 5%” theo nghĩa toán học **strictly greater**, có thể cần điều kiện alert `>` độc lập thay vì dựa vào màu khi bằng đúng 5%.

### 5.2. Percentage mode không thay thế việc nhân 100

Giả sử gauge có trục `Min = 0`, `Max = 1`. Một bước màu ở **80% của khoảng trục** có thể tương ứng mốc raw `0.8`. Nhưng nếu phạm vi thay thành `Min = 0.4`, `Max = 0.9`, mốc 80% của khoảng là:

~~~text
mốc = min + 0.8 × (max − min)
    = 0.4 + 0.8 × (0.9 − 0.4)
    = 0.8
~~~

Giá trị 0.8 trong ví dụ vẫn bằng 80%, **nhưng chỉ tình cờ**. Nếu `Min = 0.2` và `Max = 0.9` thì mốc 80% khoảng này là `0.76`, không phải ratio `0.8`. Vì vậy hãy dùng **Absolute** cho một ngưỡng SLO, KPI hoặc tỉ lệ lỗi đã được quy định ở giá trị thực, tránh để tỷ lệ của miền hiển thị làm thay đổi ý nghĩa vận hành.

### 5.3. Ý nghĩa màu phụ thuộc “cao là xấu” hay “thấp là xấu”

- **Error rate, saturation, queue usage**: giá trị **cao** có thể đáng lo. Ví dụ base green, chuyển red khi ratio đạt/tăng qua `0.05`.
- **Success rate, availability**: giá trị **thấp** mới đáng lo. Với SLO 99.9%, có thể dùng base red bên dưới `0.999` và green ở/qua mốc `0.999`, nhưng phải kiểm tra điều kiện biên.
- **Latency p95**: là một **thời lượng**, không phải phần trăm, trừ khi bạn đã tính tỷ lệ request đạt mục tiêu latency. Không đổi unit latency thành percent chỉ để áp dụng threshold màu.

Khi có nhiều series, threshold và color của mỗi field có thể bị **field overrides** thay đổi. Một field đúng unit nhưng override sai ngưỡng vẫn tạo cảnh báo thị giác sai.

### 5.4. Min/Max cho Gauge khác Min/Max đo được

Min/Max trong Gauge giúp xác định **thang và tỷ lệ lấp đầy**, không sửa dữ liệu đầu vào. Ví dụ một tỷ lệ lỗi `0.05`:

- Dùng Unit Percent (0.0–1.0), Min = 0, Max = 1 → thanh gauge chiếm **5% chiều dài**.
- Dùng Unit Percent (0–100), query trả 5, Min = 0, Max = 100 → cũng chiếm **5%**.
- Dùng raw 0.05 với Min = 0, Max = 100 → gauge chỉ chiếm 0.05% chiều dài, **sai thang**.

Nếu dữ liệu không có ràng buộc [0,1] theo định nghĩa, không tự ép Max = 1 chỉ để panel trông đẹp.

## 6. Prometheus: xác minh tỷ lệ lỗi đúng thang trong PromQL

### 6.1. Ví dụ HTTP 5xx rate

Giả sử metric counter `http_requests_total` có labels `service` và `code`; mỗi request thuộc đúng một mã HTTP.

Tử số: tốc độ request 5xx của checkout:

~~~promql
sum(rate(http_requests_total{
  service="checkout",
  code=~"5.."
}[5m]))
~~~

Mẫu số: tốc độ tất cả request checkout:

~~~promql
sum(rate(http_requests_total{
  service="checkout"
}[5m]))
~~~

**Query trả ratio (0–1)**:

~~~promql
sum(rate(http_requests_total{
  service="checkout",
  code=~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  service="checkout"
}[5m]))
~~~

Với một tình huống mô phỏng `5 errors/s` và `100 requests/s`, kết quả là `0.05`. Chọn **Unit = Percent (0.0–1.0)**. Đặt threshold error rate 5% bằng **Absolute = 0.05**.

**Query trả percent (0–100)**, chỉ khác phép nhân:

~~~promql
100 *
(
  sum(rate(http_requests_total{
    service="checkout",
    code=~"5.."
  }[5m]))
  /
  sum(rate(http_requests_total{
    service="checkout"
  }[5m]))
)
~~~

Với cùng tín hiệu, kết quả `5`. Chọn **Unit = Percent (0–100)**, threshold 5% bằng **Absolute = 5**.

**Chỉ chọn một vị trí đổi đơn vị.** Cách đầu thường gọn nếu nhiều công cụ khác cần ratio raw. Cách sau hữu ích nếu một API hoặc bảng số liệu đã quy ước percent 0–100. Không vừa nhân `100` trong PromQL vừa dùng Unit Percent (0.0–1.0) trừ khi bạn thật sự muốn biểu diễn một đại lượng khác.

### 6.2. Các điều kiện trước khi gọi kết quả “tỷ lệ”

- Tử số và mẫu số phải dùng **cùng khoảng tính**: cùng `[5m]`, time range, service và environment phù hợp.
- Tử số phải là **tập con** của mẫu số. Nếu một bên lọc status và bên kia lọc cluster khác, tỷ lệ có thể vượt 1.
- `sum` phải gộp đúng bộ nhãn. Với tính theo từng `service`, dùng `sum by (service)` cho **cả hai vế** để phép chia ghép các series theo service tương ứng.
- `rate()` yêu cầu đủ mẫu; một target vừa xuất hiện hoặc thiếu scrape có thể khiến kết quả không đầy đủ.
- Nếu chỉ có series 2xx mà không có series 5xx trong đầu ra metric, query tử số có thể **rỗng**, khiến phép chia không trả series thay vì trả 0. Không suy “No data = 0% lỗi” khi chưa xác minh cách exporter phát series.
- Counter reset, duplicate series hoặc sample bị mất có thể khiến query không phản ánh thực tế như mong đợi.

**Ví dụ per-service đúng tương ứng nhãn:**

~~~promql
sum by (service) (
  rate(http_requests_total{code=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Query mẫu chỉ dùng khi metric có `service` và `code`, không có các nhóm dữ liệu bên ngoài phạm vi muốn xét. Nếu đang xem nhiều tenants/clusters, thêm selector nhất quán ở cả hai vế.

### 6.3. Mẫu số bằng 0 và No data

Khi không có traffic, **tỷ lệ 5xx / tổng request không được xác định**. Một số phép chia có thể tạo `NaN` hoặc `+Inf` trong các trường hợp dữ liệu tương ứng; trong PromQL, series còn có thể vắng mặt do thiếu dữ liệu hoặc vector matching.

Đừng dùng giải pháp `clamp_min(denominator, 1e-9)` mà không giải thích: nó tránh chia 0 nhưng có thể làm kết quả có vẻ bằng 0%, dù không có request nào để đánh giá chất lượng.

Một quy trình tốt là:

1. Vẽ **request rate tuyệt đối** cạnh **error ratio**.
2. Ghi rõ trạng thái **No traffic**, **No data** và **0% errors** là ba trạng thái khác nhau.
3. Cân nhắc điều kiện `denominator > 0`/lọc traffic hoặc xử lý đặc biệt phù hợp với dashboard và alert rule.
4. Với alerting, chọn rõ cách xử lý **No Data/Error** theo mục tiêu vận hành, không tự coi chúng là OK.

### 6.4. Kiểm tra bằng mẫu đã biết

Giả sử Prometheus trả trong cùng khoảng:

~~~text
rate(5xx requests)  =  4 req/s
rate(all requests)  = 80 req/s
ratio               =  4 / 80 = 0.05
percent             = 100 × 0.05 = 5
~~~

Dùng Explore xem lần lượt tử số, mẫu số, ratio và percent, cùng time range và step; sau đó kiểm tra panel:

| Query | Data Inspector mong đợi | Unit | Panel phải hiện |
| --- | ---: | --- | --- |
| `numerator / denominator` | `0.05` | Percent (0.0–1.0) | 5% |
| `100 * numerator / denominator` | `5` | Percent (0–100) | 5% |

Nếu panel hiện 500% trong khi Inspector trả 5 thì **sửa unit**; nếu Inspector đã trả 500 thì **sửa query/expressions trước**.

## 7. Thành công, availability và CPU: tỷ lệ phải có định nghĩa rõ

### 7.1. Availability theo thành công của request

Một SLI về **non-5xx success ratio** có thể được định nghĩa:

~~~promql
sum(rate(http_requests_total{
  service="checkout",
  code!~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  service="checkout"
}[5m]))
~~~

Đây là **tỷ lệ request không phải 5xx**, không nhất thiết là tỷ lệ 2xx; 4xx vẫn nằm trong tử số nếu không bị loại theo định nghĩa. Nếu SLO yêu cầu chỉ 2xx hoặc 2xx–3xx là thành công, phải đổi selector theo chính sách, không gọi chung là “success” khi chưa xác định.

Một hệ thống có success ratio `0.9992` phải hiển thị **99.92%** với Unit Percent (0.0–1.0). Ngưỡng SLO 99.9% phải đặt **0.999**, không phải **99.9**, khi query chưa nhân 100.

### 7.2. `up` và uptime không đồng nghĩa với user availability

~~~promql
avg_over_time(up{job="checkout"}[1h])
~~~

Với dữ liệu scrape đầy đủ, phép tính trên có thể xem là **tỷ lệ các mẫu scrape thành công** trong cửa sổ. Ví dụ `0.98` cho biết 98% sample `up` trong cửa sổ bằng 1, không tự chứng minh **98% request người dùng được phục vụ thành công**. Metric `up` của Prometheus không chứa toàn bộ thông tin SLA/SLO; cần biết tần suất scrape, missing samples, hành vi target và mục tiêu đo.

Nếu dùng kết quả ratio này để làm panel, Unit Percent (0.0–1.0) có thể phù hợp về **thang**, nhưng tiêu đề vẫn phải mô tả “scrape success ratio”, không đặt tùy tiện “end-user availability”.

### 7.3. CPU ratio phải chuẩn hóa theo ý nghĩa nguồn

Từ `node_cpu_seconds_total` của node exporter có thể ước lượng tỷ lệ CPU bận theo mỗi instance:

~~~promql
1 - avg by (instance) (
  rate(node_cpu_seconds_total{mode="idle"}[5m])
)
~~~

Trong điều kiện các CPU core được quan sát đầy đủ và không có vấn đề dữ liệu, kết quả nằm quanh [0,1], phù hợp Unit Percent (0.0–1.0). Nếu nhân 100 vào toàn biểu thức, dùng Percent (0–100).

Ngược lại:

~~~promql
rate(process_cpu_seconds_total{job="checkout"}[5m])
~~~

đo CPU-seconds mỗi giây và có thể **lớn hơn 1** khi tiến trình dùng nhiều core. Không tự gắn đơn vị Percent (0.0–1.0) rồi kết luận có “CPU 250% của máy” mà chưa xác định mẫu số (một core, quota hay toàn node). Mọi tỷ lệ phải ghi rõ “cái gì chia cho cái gì”.

## 8. Loki: “tỷ lệ log lỗi” không nhất thiết là “tỷ lệ request lỗi”

Trong Grafana, Loki/LogQL có thể trả **log-derived metrics**, sau đó dùng Time series, Stat hoặc Gauge. Giả sử một log stream có label `service_name="checkout"` và trường JSON `level`. Trong một cửa sổ 5 phút:

**Số log có mức error:**

~~~logql
sum(
  count_over_time(
    {service_name="checkout"}
    | json
    | level="error"
    [5m]
  )
)
~~~

**Tổng số log có trong stream:**

~~~logql
sum(
  count_over_time(
    {service_name="checkout"}[5m]
  )
)
~~~

**Ratio log error / tổng log:**

~~~logql
sum(
  count_over_time(
    {service_name="checkout"}
    | json
    | level="error"
    [5m]
  )
)
/
sum(
  count_over_time(
    {service_name="checkout"}[5m]
  )
)
~~~

Nếu trong 5 phút có 12 dòng `error` trên tổng 200 dòng log, query trả `0.06`. Chọn Unit **Percent (0.0–1.0)** để xem **6% số dòng log**. Muốn dùng Unit Percent (0–100), nhân `100 * (...)` vào toàn kết quả và dùng threshold số 6 cho mốc 6%.

**Bốn giới hạn phải ghi rõ:**

1. **Dòng log ≠ request.** Một request có thể tạo nhiều dòng, không tạo dòng nào hoặc bị log sampling. Không đặt tên panel “HTTP 5xx rate” nếu query chỉ đếm log mức error.
2. **JSON parsing:** `| json` phải trích được trường `level`. Nếu log dùng `severity` hoặc nội dung plain text, query cần sửa theo schema thực.
3. **Mẫu số:** phải bao gồm cùng phạm vi service, tenant, cluster, khoảng thời gian và pipeline cần so sánh; nếu bộ lọc hai vế khác nhau, ratio có thể sai.
4. **Lưu trữ và đến muộn:** log bị bỏ, ingest delay, timestamp sai hoặc retention đều có thể tạo tỷ lệ khác thực tế.

**Phân biệt sự cố telemetry với sự cố ứng dụng:** nếu số log giảm mạnh do pipeline không nhận dữ liệu, tỷ lệ log lỗi có thể thấp giả tạo. Khi xem panel, nên có thêm lượng log tổng và health của pipeline. Khi mục tiêu là tỷ lệ request thành công/thất bại, ưu tiên metrics request có mẫu số rõ ràng; dùng logs/traces để giải thích nguyên nhân.

## 9. SQL và các nguồn tương thích: tránh chia nguyên và giá trị NULL

Các data source SQL có thể trả ratio hoặc percent, tùy cách tính trong truy vấn. Ví dụ PostgreSQL có bảng:

~~~sql
CREATE TABLE request_events (
  occurred_at TIMESTAMPTZ NOT NULL,
  service TEXT NOT NULL,
  status_code INTEGER NOT NULL
);
~~~

### 9.1. Query trả ratio 0–1 cho Time series

~~~sql
SELECT
  $__timeGroupAlias(occurred_at, '1m'),
  (
    COUNT(*) FILTER (WHERE status_code >= 500)
  )::double precision / NULLIF(COUNT(*), 0) AS error_ratio
FROM request_events
WHERE $__timeFilter(occurred_at)
  AND service = 'checkout'
GROUP BY 1
ORDER BY 1 ASC;
~~~

Giả sử một bucket phút có `5` request lỗi trên `100` request, giá trị `error_ratio` là `0.05`. Trong Grafana, dùng Unit Percent (0.0–1.0), Thresholds mode Absolute, mốc 5% = `0.05`.

- `::double precision` tránh vấn đề **phép chia nguyên**, trong đó một số hệ SQL có thể làm `5 / 100` thành `0`.
- `NULLIF(COUNT(*), 0)` tránh phép chia cho 0 và có thể trả `NULL` trong các biến thể query trả bucket rỗng. Trong truy vấn group theo sự kiện ở trên, bucket **không có sự kiện** thường không được tạo thành hàng; đó là **thiếu dữ liệu**, không tự động là 0%.
- `$__timeGroupAlias` và `$__timeFilter` là macro của plugin PostgreSQL của Grafana; mở **Generated SQL** hoặc Query Inspector khi cần xem câu lệnh sau mở rộng.
- Nếu bảng có nhiều sự kiện cho cùng một request, `COUNT(*)` đếm sự kiện, không đếm request duy nhất. Khi đó cần ID request và quy tắc `COUNT(DISTINCT ...)` phù hợp.

### 9.2. Query trả percent 0–100

~~~sql
SELECT
  $__timeGroupAlias(occurred_at, '1m'),
  100.0 * (
    COUNT(*) FILTER (WHERE status_code >= 500)
  )::double precision / NULLIF(COUNT(*), 0) AS error_percent
FROM request_events
WHERE $__timeFilter(occurred_at)
  AND service = 'checkout'
GROUP BY 1
ORDER BY 1 ASC;
~~~

Kết quả tương ứng là `5`. Dùng **Percent (0–100)** và threshold Absolute `5`.

Không thêm transformation `Multiply by 100` sau query này hoặc đặt Unit Percent (0.0–1.0). Đừng làm tròn ratio tại SQL xuống hai chữ số **trước khi** dùng làm đầu vào cảnh báo ở ngưỡng nhỏ: ví dụ `0.0006` làm tròn thành `0.00` sẽ bị mất tín hiệu 0.06%.

### 9.3. Đọc đúng metadata từ API/CSV

Một API có thể trả:

~~~json
{
  "service": "checkout",
  "error_rate": 0.031,
  "error_percent": 3.1,
  "sample_count": 1000,
  "window_seconds": 300
}
~~~

Tên trường chỉ là gợi ý, không phải hợp đồng tự chứng minh đơn vị. Kiểm tra **API schema/documentation**, thử mốc đã biết và đối chiếu tử/mẫu. Hai trường `error_rate` và `error_percent` trong ví dụ đều có thể dẫn đến panel **3.1%** nhưng cần unit khác nhau. Nếu plugin tự đổi format hoặc parser biến số thành chuỗi có ký hiệu `%`, cần chuẩn hóa **field type** trước khi dùng threshold và transformations.

## 10. Cấu hình Grafana Time series, Stat và Gauge theo đúng thang

### 10.1. Quy trình từng bước

1. Mở dashboard và **Edit panel** cần kiểm tra. Chọn data source đúng UID, truy vấn và time range đủ mẫu.
2. Trong **Explore** hoặc **Query Inspector**, xem raw numeric value. Đọc một điểm đại diện: ví dụ `0.075` hay `7.5`. Đồng thời xem các nhãn, timestamp và mẫu số.
3. Kiểm tra có **Expressions** hoặc **Transformations** như Add field from calculation, Reduce hay Math đang nhân/chia thêm `100` không.
4. Mở phần **Standard options → Unit** của field: chọn Percent (0.0–1.0) cho `0.075` hoặc Percent (0–100) cho `7.5`.
5. Chọn **Decimals** đủ để không làm mất lỗi nhỏ; ví dụ `0.075` hiển thị `7.5%`, `0.0007` hiển thị `0.07%`.
6. Đối với **Gauge**, đặt Min/Max tương ứng `0/1` hoặc `0/100` **nếu** đó là tỷ lệ bị chặn theo định nghĩa. Kiểm tra chiều dài vùng lấp đầy.
7. Cấu hình **Thresholds mode = Absolute** và bước màu theo raw value, ví dụ error 5% là `0.05` hoặc `5`.
8. Với **Stat**, kiểm tra phép giảm dữ liệu (Last, Last not null, Mean, Total...) để không vô tình đọc một tổng ratio theo thời gian như tỷ lệ trung bình có trọng số.
9. Với **Time series**, kiểm tra trục Y, threshold lines/regions, legend và tooltip; đừng nhầm giá trị sau quy đổi với raw sample.
10. Lưu panel, tải lại và xem lại unit, thresholds, overrides trong dashboard đã lưu. Thử một trường hợp cao hơn/thấp hơn ngưỡng để xác nhận màu đúng hướng.

**Ví dụ cấu hình cho error ratio raw `0.075`:**

~~~text
Data source: Prometheus
Query: 5xx rate / total request rate
Inspector numeric value: 0.075
Panel visualization: Stat hoặc Gauge
Standard options > Unit: Percent (0.0–1.0)
Decimals: 1 hoặc 2
Thresholds mode: Absolute
Base color: green
Red threshold: 0.05
Gauge min/max (nếu dùng): 0 / 1
Mong đợi: 7.5%, trạng thái đỏ
~~~

Nếu đổi query thành `100 * ratio`, phải đổi đồng thời Unit sang Percent (0–100), threshold thành `5` và Gauge max thành `100`. Không chỉ sửa chữ “%” trên tiêu đề.

### 10.2. Trường hợp ít hơn một phần trăm

Với error ratio `0.0008`, kết quả đúng là `0.08%`. Nếu đặt Decimals = 0, người xem có thể thấy `0%` dù hệ thống vẫn có lỗi. Với các hệ có SLO 99.9% hoặc 99.99%, chọn độ chính xác đủ phân biệt:

| Ratio lỗi raw | Lỗi hiển thị | Success nếu cùng tập request |
| ---: | --- | --- |
| `0.01` | 1% | 99% |
| `0.001` | 0.1% | 99.9% |
| `0.0005` | 0.05% | 99.95% |
| `0.0001` | 0.01% | 99.99% |

Nếu tính success từ error, chỉ dùng `1 - error_ratio` khi hai tỷ lệ đại diện **cùng một tổng và cùng định nghĩa phân loại**. Một metric lỗi 5xx có thể không bao gồm lỗi mạng hoặc timeout trước khi request tới server; success SLO có thể khác `1 - HTTP 5xx ratio`.

### 10.3. Tại sao không so màu để xác định ratio đúng?

Một field có raw `0.8` nhưng threshold `0.05` sẽ hiển thị đỏ trong rất nhiều trường hợp, dù unit đang sai và panel báo “0.8%” thay vì “80%”. Màu có thể **trùng kết quả mong đợi một cách tình cờ**. Luôn kiểm tra **đồng thời ba thứ**: raw value, số hiển thị và ngưỡng raw.

## 11. Variables, Transformations và Field overrides có thể đổi thang âm thầm

### 11.1. Transformations: phép tính xảy ra trước khi format

Ví dụ truy vấn A cho số lỗi `5`, B cho tổng request `100`, rồi transformation **Add field from calculation** tạo `A / B = 0.05`. Nếu sau đó lại thêm trường `100 * (A/B)`, dataset có thể chứa **cả ratio lẫn percent**.

Một panel áp dụng **Unit** chung cho mọi field sẽ sai ít nhất một trường. Cách xử lý:

- Đặt tên field rõ: `error_ratio` và `error_percent`.
- Chỉ đưa vào visualization những field cần thiết, hoặc dùng **field overrides** để gán Unit đúng cho từng field.
- Kiểm tra **Query Inspector/Data frame** trước và sau transformations (tùy khả năng phiên bản) để biết numeric field thực tế.
- Tránh đặt tên alias chung `error_rate` cho hai field có thang khác nhau.

**Không dùng transformation để nhân 100 chỉ vì muốn màn hình ghi %**, nếu Unit Percent (0.0–1.0) đã xử lý cách hiển thị. Ngược lại, nếu sản phẩm/API downstream cần numeric percent 0–100, transformation có thể hữu ích, nhưng phải document thang mới và ngưỡng đi kèm.

### 11.2. Field overrides và nhiều series

Giả sử panel so sánh `checkout.error_ratio` raw `0.03` với `payments.error_percent` raw `3`. Hai series cùng biểu diễn **3%** nhưng khác scale. Nếu để cùng Unit Percent (0.0–1.0), payment sẽ hiển thị **300%**; nếu để Percent (0–100), checkout sẽ hiển thị **0.03%**.

Tốt nhất là **chuẩn hóa cùng thang trong query hoặc transformation trước khi vẽ chung**. Nếu không thể, dùng overrides có matcher cụ thể cho từng field, kiểm tra thresholds và trục; tuy nhiên trộn hai thang raw trong một phép vẽ/aggregate/join vẫn dễ sai, không được chỉ đổi Unit để che sự khác nhau.

Tình huống tương tự với panel nhiều service mà một service query đã nhân 100, service khác chưa: cả biểu đồ đều có màu xanh hợp lý nhưng số liệu không so sánh được.

### 11.3. Dashboard variables có thể làm thay đổi tử số/mẫu số

Một panel có query:

~~~promql
sum(rate(http_requests_total{
  service=~"${service:regex}",
  code=~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  service=~"${service:regex}"
}[5m]))
~~~

Khi biến `service` chọn nhiều giá trị, query trên trả tỷ lệ **gộp có trọng số theo traffic** của toàn tập service (tổng errors/tổng requests), **không phải trung bình số học** của tỷ lệ từng service. Nếu yêu cầu mỗi service có một series riêng, dùng `sum by (service)` ở cả hai vế.

Với `All`, cần kiểm tra biểu thức sau nội suy có chọn đúng các service và áp dụng **giống nhau trên tử số/mẫu số** không. Không coi việc chọn All là phép “bỏ lọc” tuyệt đối nếu biến chỉ liệt kê một phần các option.

Để xác minh, mở **Query Inspector**, đọc query sau nội suy, scope labels, range/step và các series trả về. Một tỷ lệ sai có thể đến từ **khác tập mẫu**, không chỉ từ nhân 100.

## 12. Panel thresholds không phải Grafana alert rules

Một ngưỡng đổi màu Gauge/Stat/Time series giúp người xem nhận diện mức cảnh báo khi **mở dashboard**. Nó **không tự tạo Grafana Alert Rule**, không có nghĩa hệ thống sẽ đánh giá và gửi thông báo liên tục.

Khi tạo **Grafana Alerting** (nếu được cấp quyền), cần kiểm tra riêng:

- **Query của alert:** numeric raw là ratio hay percent? Có dùng cùng metric, selectors, time window và phép gộp như panel không?
- **Expression/condition:** nếu alert query A trả ratio, điều kiện “error rate > 5%” dùng phép so `A > 0.05`; nếu A trả percent sau nhân 100, dùng `A > 5`.
- **Reduce/evaluation:** một query Time series có nhiều điểm/series có thể cần phép reduce và điều kiện theo từng label; không nhầm Last với Max/Mean.
- **Evaluation interval / pending period:** không phải số chữ số hay màu của panel. Cần điều kiện tồn tại đủ lâu theo chính sách.
- **No Data / Error state:** phải có cách xử lý rõ; không tự chuyển No data thành 0% để “xanh hóa” tình trạng thiếu quan sát.
- **Quyền/notification policies:** dashboard view và quyền tạo alert có thể khác nhau.

Ví dụ logic **minh họa**, không phải cấu hình rule hoàn chỉnh:

~~~text
A = sum(rate(http_requests_total{service="checkout",code=~"5.."}[5m]))
    /
    sum(rate(http_requests_total{service="checkout"}[5m]))

Điều kiện alert nếu query A trả ratio:     A > 0.05
Điều kiện alert nếu query B trả 100 * A:   B > 5
Kiểm tra khi không có traffic:             Không suy thành 0%
~~~

**Không phụ thuộc vào Unit của panel để tự quy đổi số trong alert expression.** Khi triển khai, đọc query/result thực tế trong UI kiểm thử alert rule và xác nhận trạng thái đánh giá; dashboard variables không nhất thiết được hỗ trợ/tái sử dụng trong Grafana-managed alerting theo cùng cách ở dashboard, nên dùng selectors rõ ràng hoặc cơ chế template được alert rule hỗ trợ.

## 13. Provisioning/GitOps: unit và threshold phải cùng quy ước

Khi dashboard được provisioning, cấu hình trực quan có thể được lưu trong **dashboard JSON**. Đoạn sau minh họa **fieldConfig**, chưa phải một dashboard import được:

~~~json
{
  "fieldConfig": {
    "defaults": {
      "unit": "percentunit",
      "decimals": 2,
      "min": 0,
      "max": 1,
      "thresholds": {
        "mode": "absolute",
        "steps": [
          { "color": "green", "value": null },
          { "color": "red", "value": 0.05 }
        ]
      }
    },
    "overrides": []
  }
}
~~~

Trong các phiên bản Grafana phổ biến, unit ID `percentunit` ứng với Percent (0.0–1.0), còn `percent` ứng với Percent (0–100). Cấu trúc fieldConfig và các thuộc tính có thể được thay đổi/migrate theo phiên bản và loại panel. **Xác nhận trên JSON xuất từ panel đã lưu ở phiên bản bạn đang chạy**, không coi đoạn này là schema bất biến.

Nếu muốn dùng query percent 0–100, nguyên tắc chuyển là:

~~~text
Query:             100 * ratio
fieldConfig.unit:  "percent"
fieldConfig.min:   0
fieldConfig.max:   100
threshold red:     5  (nếu mốc lỗi là 5%)
~~~

**Checklist khi review pull request JSON dashboard:**

1. So sánh query: có thêm/bớt phép `* 100` không?
2. Nếu đổi query từ ratio sang percent, có cập nhật **unit, min/max, thresholds** và mô tả panel không?
3. Có field overrides ghi đè unit/threshold defaults không?
4. Data links, annotations, value mappings hoặc transformations có dựa vào raw numeric scale không?
5. Có alert rule riêng dùng cùng phép tính và cần cập nhật condition không?
6. Đã mở dashboard bằng version mục tiêu để xác minh trình bày và màu ở hai phía ngưỡng chưa?

Không đổi data source ở backend chỉ để sửa vấn đề format trong một panel; nếu nhiều consumer cùng dùng metric, việc đổi schema/range có thể tác động đến toàn bộ hệ quan sát.

## 14. SLO 99.9% và error budget: trường hợp sai thang đặc biệt nguy hiểm

Giả sử dịch vụ có SLO **99.9% request thành công** theo định nghĩa đã thống nhất. Ngân sách lỗi tương ứng trong cùng khoảng đo là:

~~~text
Target success percent:           99.9%
Target success ratio:              0.999
Allowed error ratio:        1 - 0.999 = 0.001
Allowed error percent:             0.1%
~~~

Nếu quan sát error ratio = `0.002`:

- Error rate đúng là **0.2%**.
- Tức là **2 lần mức ngân sách lỗi cho phép**, nếu so với mục tiêu 0.001 trong cùng điều kiện đo.
- Một panel error ratio phải hiển thị `0.2%`, threshold Absolute `0.001` nếu muốn tô đỏ khi vượt error budget rate.
- Một panel success ratio tương ứng sẽ hiển thị `99.8%`, so với target `99.9%`.

**Không đặt ngưỡng lỗi = 99.9 hay 0.999**; đó là **mốc success**, không phải mốc error. Tương tự, **0.1** ở dạng ratio biểu diễn **10% lỗi**, không phải 0.1% lỗi.

### 14.1. Burn rate là tỷ số khác với error percent

Với một định nghĩa burn rate đơn giản trên cùng cửa sổ:

~~~text
burn_rate = observed_error_ratio / allowed_error_ratio
          = 0.002 / 0.001
          = 2
~~~

Giá trị `2` ở đây là **2× ngân sách lỗi**, không phải 2% hay 200% error rate. Gắn Unit Percent (0.0–1.0) sẽ hiển thị “200%”, dễ khiến người đọc hiểu sai là request error 200%. Hãy dùng cách ghi **“2× burn”** hoặc unit “none/short” cùng tiêu đề mô tả rõ. Nếu tổ chức có phương pháp burn-rate SLO chi tiết, áp dụng định nghĩa window, số lượng requests và mục tiêu theo quy ước đó.

### 14.2. Không nhầm SLO target, SLI quan sát và ngưỡng alarm

- **SLI:** giá trị quan sát, ví dụ `success_ratio = 0.998`.
- **SLO:** mục tiêu, ví dụ `success_ratio ≥ 0.999` trong cửa sổ chính sách.
- **Ngưỡng panel:** số và màu để hiển thị rủi ro, ví dụ raw `0.999` trong panel success ratio.
- **Alert threshold:** điều kiện vận hành, có thể kết hợp burn rate, nhiều cửa sổ và chính sách No Data; không nhất thiết bằng một ngưỡng đơn trong Stat.

Để tránh sai thang, đặt tên metric và mô tả panel có cửa sổ thời gian: `checkout non-5xx success ratio (5m)`, `checkout error rate (%)` hoặc `SLO burn rate (×)`.

## 15. Chẩn đoán theo triệu chứng

| Triệu chứng | Khả năng cao | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Query Inspector trả `0.04` nhưng Stat hiện `0.04%` | Unit Percent (0–100) chọn nhầm | Đổi sang Percent (0.0–1.0), sẽ hiển thị 4%. |
| Inspector trả `4` nhưng Stat hiện `400%` | Unit Percent (0.0–1.0) trong khi query nhân 100 | Đổi sang Percent (0–100), hoặc bỏ nhân 100 trong query. |
| Stat hiển thị 4% nhưng luôn xanh dù lỗi quá ngưỡng 3% | Threshold Absolute đang để `3` thay `0.03` cho ratio | Đọc raw và threshold step, đặt `0.03`. |
| Gauge hiện 80% nhưng lấp đầy dưới 1% chiều dài | Query/unit đúng nhưng Max đặt 100 khi raw là 0.8 | Đổi Max sang 1 nếu ratio bị chặn 0–1. |
| Dashboard có 0% dù backend có lỗi nhỏ | Decimals thấp; giá trị như 0.0007 | Chọn ít nhất 2 decimal cho % hoặc hiển thị số cụ thể. |
| Query trả tỷ lệ `>1` dù là subset/total | Lệch labels/window, duplicate, tử số không phải subset | So sánh raw numerator và denominator ở cùng scope. |
| Query có No data khi request rate bằng 0 | Mẫu số 0, thiếu series, scrape lỗi | Hiển thị No traffic/No data tách biệt; không ép thành 0%. |
| SQL mọi bucket trả 0% | Chia số nguyên, rounding quá sớm | Cast sang double/numeric và giữ độ chính xác cần thiết. |
| Một series hiện 10%, series khác 1000% | Một field đã nhân 100, override/unit chung sai | Chuẩn hóa thang raw hoặc áp dụng overrides có kiểm chứng. |
| Threshold đổi khi đổi Min/Max | Dùng Thresholds mode Percentage thay Absolute | Đặt mode Absolute cho ngưỡng KPI cố định. |
| Alert không firing dù panel đỏ | Ngưỡng panel ≠ alert rule; biểu thức scale khác | Xem query/condition/evaluation của alert riêng. |
| Loki báo “error rate” lớn hơn Prometheus | Đếm log entry khác đếm request | Kiểm tra định nghĩa tử/mẫu và instrumentation. |
| Thay variable sang All thì error rate khác nhiều | Gộp theo traffic vs trung bình service, selector không đều | Kiểm tra nội suy query và phân nhóm labels. |
| Error budget dashboard hiển thị 200% | Đang đặt unit percent cho burn rate = 2 | Ghi là 2× burn, không gọi là 200% request errors. |

### Sơ đồ khoanh vùng lỗi

~~~mermaid
flowchart TD
    A[Panel có % bất thường hoặc threshold sai] --> B{Đã xác minh tử số/mẫu số và scope?}
    B -- Chưa --> B1[Kiểm tra nhãn, window, traffic, samples]
    B -- Rồi --> C{Raw query trả thang nào?}
    C -- 0 đến 1 --> D[Chọn Percent 0.0 đến 1.0]
    C -- 0 đến 100 --> E[Chọn Percent 0 đến 100]
    C -- Ngoài hai thang --> C1[Kiểm tra ý nghĩa metric và phép tính]
    D --> F{Threshold Absolute dùng raw tương ứng?}
    E --> F
    F -- Không --> F1[Sửa threshold, Min/Max và field overrides]
    F -- Có --> G{Alert rule dùng cùng thang và định nghĩa?}
    G -- Không --> G1[Kiểm tra điều kiện alert riêng]
    G -- Có --> H[Thử hai giá trị hai phía ngưỡng và lưu bằng chứng]
~~~

## 16. Bài thực hành: tìm và sửa lỗi thang đo trên bốn panel

### 16.1. Dữ liệu đầu vào giả định

Nhóm checkout có 4 panel:

| Panel | Numeric từ query/Inspector | Unit hiện tại | Threshold Absolute hiện tại | Mục đích |
| --- | ---: | --- | ---: | --- |
| A — HTTP 5xx rate | `0.072` | Percent (0–100) | `5` | Đỏ khi lỗi vượt 5%. |
| B — Request success | `99.92` | Percent (0.0–1.0) | `0.999` | Xanh khi thành công đạt 99.9%. |
| C — Error rate (Grafana Stat) | `0.0008` | Percent (0.0–1.0), Decimals = 0 | `0.001` | Nhìn lỗi dưới 0.1%. |
| D — SLO burn rate | `2.5` | Percent (0.0–1.0) | `1` | Đánh dấu khi tiêu hao ngân sách nhanh hơn cho phép. |

**Nhiệm vụ:** với từng panel, nêu giá trị thật dưới dạng phần trăm (nếu có), lỗi trong unit/threshold/decimals, cách sửa và cách kiểm tra trong Grafana. Không thay đổi data source để “làm đẹp” số.

### 16.2. Gợi ý đáp án

**Panel A:** `0.072` là ratio **7.2%**. Unit đang dùng thang 0–100 nên hiện **0.072%**. Nếu giữ query raw, đổi Unit sang Percent (0.0–1.0), threshold thành `0.05`, Gauge Max (nếu có) thành `1`. Kỳ vọng hiển thị **7.2%**, màu đỏ khi vượt 5%.

**Panel B:** query đã trả **99.92** (thang 0–100), tương đương **99.92%**. Nếu giữ query, dùng Percent (0–100) và ngưỡng đạt SLO `99.9`; nếu mục tiêu là **xanh khi >= 99.9**, có thể dùng base red và step green 99.9, sau đó kiểm tra ranh giới và style. Không giữ threshold 0.999 khi query đang trả 99.92.

**Panel C:** ratio `0.0008` = **0.08%**. Unit đúng nhưng Decimals = 0 có thể làm thành **0%**. Đổi Decimals thành 2 hoặc hơn; giữ threshold ratio `0.001` nếu mục tiêu 0.1%. Đây là bài học về **precision**, không phải đơn vị.

**Panel D:** `2.5` ở đây là **2.5× burn rate** (một tỷ số so với error budget), không phải tỷ lệ request lỗi `250%`. Dùng unit không có `%` hoặc mô tả trực tiếp “× budget”; threshold về mặt giá trị là `1` nếu chính sách định nghĩa cảnh báo khi burn rate vượt 1. Tách rõ ngưỡng theo chiến lược alert thực tế.

### 16.3. Bài mở rộng có Grafana thật

Nếu đã có môi trường Prometheus/Loki/Tempo:

1. Chọn một metric ratio được định nghĩa rõ (ví dụ HTTP errors / total requests) và lưu query raw `r`.
2. Tạo **hai panel dùng cùng khoảng thời gian**: panel thứ nhất dùng `r` + Unit Percent (0.0–1.0), panel thứ hai dùng `100*r` + Unit Percent (0–100).
3. Đặt threshold Absolute tương đương trên hai panel, ví dụ `0.05` và `5`. So sánh trạng thái ở cùng thời điểm.
4. Với nhiều series, kiểm tra một service ít traffic và một service nhiều traffic; tính ratio tổng bằng tổng tử/tổng mẫu, không tự trung bình các tỷ lệ không có trọng số.
5. Đổi sai Unit ở một panel rồi ghi lỗi chính xác: `r` bị thể hiện nhỏ hơn 100 lần hoặc `100*r` bị thể hiện lớn hơn 100 lần.
6. Kiểm tra **Query Inspector** và hai phía ngưỡng. Nếu điều kiện thử không tạo được dữ liệu thật ở cả hai phía, mô tả giới hạn và dùng bảng giá trị giả định thay cho tuyên bố kiểm thử đạt.
7. Nếu có một Loki error log và trace ID gần thời điểm error metric tăng, dùng Explore để điều tra nguyên nhân; log/trace không thay thế định nghĩa tỷ lệ.

**Tiêu chí đạt:** cả hai panel hiển thị **cùng số phần trăm** trên tập dữ liệu tương đương; ngưỡng màu thể hiện cùng một điều kiện vận hành; giải thích được vì sao raw numbers, units và thresholds khác nhau mặc dù người xem thấy cùng `%`.

### 16.4. Mẫu báo cáo kiểm chứng

~~~text
Dashboard UID / panel / query refId:
Grafana version / data source và UID:
Metric, tử số, mẫu số, phạm vi labels và window:
Time range / query step / timezone:
Raw numeric trong Explore/Inspector:
Expression/transform có nhân 100?:
Scale đầu vào: RATIO_0_1 / PERCENT_0_100 / KHÁC
Unit Grafana:
Min/Max / Decimals / Field overrides:
Thresholds mode: Absolute / Percentage
Threshold raw / màu ở hai phía ngưỡng:
Giá trị hiển thị mong đợi:
Giá trị thực tế / phép thử đã chạy:
Alert rule dùng scale nào (nếu có):
No traffic / No data / NaN được xử lý ra sao:
Kết luận: PASS / FAIL / CHƯA XÁC MINH
~~~

Không sao chép token, cookie hoặc dữ liệu khách hàng nhạy cảm vào báo cáo.

## 17. Checklist trước khi công bố một chỉ số phần trăm

- [ ] Đã viết rõ **tử số, mẫu số, cửa sổ đo và các nhãn được lọc**.
- [ ] Đã xác nhận ratio có thực sự được kỳ vọng trong [0,1] hay không.
- [ ] Đã kiểm tra giá trị raw bằng Explore/Query Inspector, không dựa vào dấu % đã hiển thị.
- [ ] Đã xác định chính xác query trả **0–1** hay **0–100**, và có nhân 100 ở expression/transform không.
- [ ] Unit là Percent (0.0–1.0) cho ratio hoặc Percent (0–100) cho số đã nhân 100.
- [ ] Decimals đủ cho SLO/SLI có giá trị nhỏ hoặc gần 100%.
- [ ] Thresholds mode = Absolute nếu đang kiểm thử ngưỡng cố định từ KPI/SLO.
- [ ] Threshold raw và hướng màu đúng với “cao là xấu” hoặc “thấp là xấu”.
- [ ] Min/Max của Gauge phù hợp thang và không che sự cố dữ liệu vượt phạm vi.
- [ ] Field overrides được kiểm tra trên mọi series/biến có thể xuất hiện.
- [ ] Đã phân biệt No data, No traffic, NULL/NaN/Inf và tỷ lệ thật sự bằng 0%.
- [ ] Hai panel ratio và percent của cùng metric đã được đối chiếu về biểu diễn và thresholds.
- [ ] Không gọi log fraction là request error rate và không gọi scrape success là end-user uptime.
- [ ] Alert rule được xem xét độc lập: cùng định nghĩa, cùng scale, cách xử lý No Data và condition phù hợp.
- [ ] Không gắn đơn vị % cho burn rate, duration hoặc CPU-seconds per second mà chưa chuẩn hóa ngữ nghĩa.
- [ ] Dashboard/JSON provisioning được kiểm tra trên đúng phiên bản và trạng thái đã lưu.

**Kết luận:** dấu `%` trên panel là kết quả định dạng, không tự xác nhận phép tính đúng. Một tỷ lệ lỗi `0.05` có thể được trình bày chuẩn là **5%** theo hai con đường tương đương: **raw 0.05 + Unit Percent (0.0–1.0)**, hoặc **raw 5 + Unit Percent (0–100)**. Chỉ khi query, transforms, unit, threshold, min/max và alert condition cùng quy ước thì dashboard mới đáng tin khi phân tích sự cố.

## 18. Tài liệu đối chiếu

Các nguồn chính thức dưới đây hữu ích khi xác minh giao diện và các tính năng theo phiên bản Grafana, Prometheus, Loki hoặc PostgreSQL data source đang sử dụng:

- Grafana — Standard field options, Units, Decimals, Min/Max: https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/
- Grafana — Configure thresholds và Thresholds mode: https://grafana.com/docs/grafana/latest/panels-visualizations/configure-thresholds/
- Grafana — Configure visualizations và field overrides: https://grafana.com/docs/grafana/latest/panels-visualizations/configure-overrides/
- Grafana — Stat visualization: https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/stat/
- Grafana — Gauge visualization: https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/gauge/
- Grafana — Grafana Alerting: https://grafana.com/docs/grafana/latest/alerting/
- Grafana — Query and transform data: https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/
- Prometheus — Querying functions: https://prometheus.io/docs/prometheus/latest/querying/functions/
- Prometheus — Operators và vector matching: https://prometheus.io/docs/prometheus/latest/querying/operators/
- Loki — Metric queries: https://grafana.com/docs/loki/latest/query/metric_queries/
- Grafana — PostgreSQL query editor và macros: https://grafana.com/docs/grafana/latest/datasources/postgres/query-editor/

Đường dẫn `latest` mô tả tài liệu ở thời điểm truy cập và có thể khác bản phần mềm đang chạy. Khi dùng unit IDs trong dashboard JSON, ngưỡng Percentage mode hoặc API provisioning, nên **kiểm tra trên chính phiên bản mục tiêu** và giữ ví dụ raw numeric đã xác minh làm bằng chứng.

