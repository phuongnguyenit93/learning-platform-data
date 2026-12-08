# Dùng Stat để trình bày một giá trị có ý nghĩa rõ ràng

## 1. Mục tiêu bài học

Trong chương **Chỉ số và ngưỡng** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, một dashboard thường cần trả lời rất nhanh: “Tỉ lệ lỗi checkout hiện tại là bao nhiêu?”, “Độ trễ p95 có vượt giới hạn không?”, “Có bao nhiêu target đang DOWN?”. **Stat visualization** của Grafana trình bày một hoặc một số giá trị nổi bật cùng nhãn, đơn vị, màu và tùy chọn đồ thị nhỏ để người trực hệ thống nắm tình hình. Số càng to chưa chắc càng hữu ích: một con số chỉ có ý nghĩa khi người xem hiểu **đại lượng, phạm vi, thời gian, phép tính và cách xử lý dữ liệu thiếu**.

Sau bài học, người học có thể:

1. Phân biệt Stat với Time series, Gauge, Bar gauge và bảng; chọn Stat khi muốn nhấn một kết quả đã được xác định rõ.
2. Xác định **KPI/SLI**, đơn vị, population, khoảng đánh giá, cách tổng hợp và ý nghĩa ngưỡng trước khi dựng panel.
3. Dùng PromQL tạo giá trị như **requests/s**, **HTTP 5xx %**, **latency p95**, **số target DOWN**; hiểu khi nào cần dữ liệu Loki/Tempo hoặc backend tương thích.
4. Chọn **Instant query** hoặc **Range query + Calculation** thích hợp, phân biệt **Last** với **Last (not null)**, **Mean**, **Max** và **Total**.
5. Cấu hình **Unit, Decimals, Display name, Value mappings, Thresholds, Color mode, Graph mode** và liên kết Drilldown.
6. Phát hiện Stat hiển thị sai do thiếu dữ liệu, biến tỷ lệ thành phần trăm hai lần, giảm dãy số sai cách, giá trị cũ hoặc ngưỡng không thống nhất với truy vấn.
7. Hoàn thành một dashboard lab gồm các Stat có thể kiểm chứng bằng Explore và nguồn dữ liệu thực.

> **Tình huống xuyên suốt:** service `checkout` có dashboard cho nhóm on-call. Ba câu hỏi: (1) lưu lượng đang ở mức nào? (2) bao nhiêu phần trăm request bị lỗi 5xx? (3) độ trễ p95 hiện tại là bao nhiêu? Ta sẽ biến ba câu hỏi này thành **ba Stat có định nghĩa chính xác** và biết lúc nào phải mở Time series, logs trong Loki hoặc traces trong Tempo để điều tra thêm.

## 2. Stat là gì và khác các visualization khác ở đâu?

**Stat** nhấn mạnh một hoặc nhiều **giá trị đã được chọn hay tính ra** từ các series hoặc fields. Một kết quả truy vấn có thể chứa hàng trăm mẫu theo thời gian; Grafana cần biết sẽ hiển thị **mẫu cuối, trung bình, cực đại, tổng...** nếu người dùng muốn co dữ liệu về một con số.

| Visualization | Trả lời tốt nhất | Khi nào nên chọn |
|---|---|---|
| **Stat** | “Giá trị tiêu biểu trong ngữ cảnh đang chọn là bao nhiêu?” | Trạng thái hiện tại, SLI tóm tắt, số lượng, mức sử dụng |
| **Time series** | “Giá trị thay đổi khi nào và trong bao lâu?” | Tìm spike, so nhiều series, giải thích thời gian xảy ra sự cố |
| **Gauge** | “Giá trị hiện tại ở đâu so với miền min–max?” | Chỉ số có thang đo tự nhiên rõ, như disk 0–100% |
| **Bar gauge** | “Nhiều đối tượng đang có mức nào?” | So nhiều service/instance bằng độ dài tương đối |
| **Table** | “Từng dòng/từng trường có gì?” | Danh sách target, top service, nhiều nhãn cần tra cứu |
| **Logs / Traces** | “Đã xảy ra sự kiện gì, request đi qua đâu?” | Điều tra nguyên nhân bằng Loki hoặc Tempo |

Một Stat hiển thị **“2,7%”** có thể rất tiện, nhưng không cho biết tỷ lệ lỗi vừa tăng từ 0,2% lên 2,7% trong một phút hay đã duy trì cả ngày. Vì vậy Stat cần có **time range**, cách tính được ghi rõ và khả năng drilldown sang Time series/Explore khi cần.

### 2.1. Không phải lúc nào Stat cũng chỉ có một số

Tùy chế độ hiển thị, một panel Stat có thể chứa nhiều trường/series, chẳng hạn CPU của ba node, hoặc hiển thị cả tên và giá trị. Tuy nhiên để mỗi ô dễ hiểu, nên tránh ép hàng chục series vào một Stat nhỏ; lúc đó Bar gauge hoặc Table thường phù hợp hơn. Các lựa chọn như **Show → Calculate** và **Show → All values** có thể thay đổi theo phiên bản Grafana.

## 3. Trước khi vẽ, viết “hợp đồng” cho mỗi con số

Một **Stat tốt** phải trả lời được sáu câu hỏi dưới đây mà không cần đoán:

| Thành phần | Câu hỏi | Ví dụ: HTTP 5xx % |
|---|---|---|
| **Đại lượng** | Đang đo cái gì? | Tỉ lệ request trả HTTP status 5xx |
| **Population/phạm vi** | Tính cho service, vùng, tenant, route nào? | `checkout` production, các request đã quan sát |
| **Khoảng đánh giá** | Dựa trên mẫu trong khoảng bao lâu? | Tốc độ lỗi và tổng tốc độ trong cửa sổ trượt 5 phút |
| **Cách tính** | Dùng counter, rate, trung bình, phân vị hay phép chia? | `sum(rate(errors[5m])) / sum(rate(all[5m]))` |
| **Đơn vị** | Tỷ lệ 0–1, phần trăm 0–100, req/s, giây hay mili-giây? | % 0–100 |
| **Thiếu dữ liệu/ngưỡng** | Nếu không có request thì hiển thị gì? Khi nào cần chú ý? | “Không đủ dữ liệu”; cảnh báo tham khảo từ 2%, nghiêm trọng từ 5% |

Ví dụ mô tả có thể đặt ở **Description** của panel:

> Tỷ lệ HTTP 5xx theo tốc độ request 5 phút gần nhất của service checkout; giá trị tính theo %, không bao gồm lỗi client 4xx. Nếu mẫu số không có dữ liệu hoặc bằng 0, cần xác minh traffic trước khi kết luận.

**Không dùng tên mơ hồ** như “Error”, “Latency”, “Current” khi người xem không biết hệ thống, đơn vị và khoảng tính. Tên tốt là “Checkout — HTTP 5xx (5m, %)” hoặc “Checkout — p95 latency (5m, ms)” với đơn vị nhất quán.

## 4. Luồng xử lý: backend → query → phép giảm → Stat

~~~mermaid
flowchart LR
    A[Prometheus / Loki / backend<br/>trả dữ liệu theo timestamp] --> B[Query và filter<br/>service, labels, time]
    B --> C{Kiểu kết quả?}
    C -->|Instant vector / 1 số| D[Giá trị tại thời điểm đánh giá]
    C -->|Range / nhiều điểm| E[Calculation: Last, Mean,<br/>Max, Total...]
    D --> F[Stat]
    E --> F
    F --> G[Unit + Display name +<br/>Thresholds + Value mappings]
~~~

Có **hai phép tổng hợp khác nhau** rất dễ nhầm:

1. **Tổng hợp trong ngôn ngữ truy vấn**, ví dụ `sum(rate(http_requests_total[5m]))`, là phép tính trên **các series** tại một thời điểm đánh giá. Nó định nghĩa **đại lượng**: tổng requests mỗi giây.
2. **Calculation/Reduce trong Grafana**, ví dụ `Last` hoặc `Mean`, chọn một số từ **nhiều điểm thời gian** mà query trả về. Nó định nghĩa **giá trị nào được hiển thị** trong Stat.

Nếu bỏ qua bước (1), một panel có thể hiển thị một giá trị **cho mỗi pod**, không phải số toàn service. Nếu bỏ qua bước (2), người học có thể vô tình lấy **trung bình của cả time range dashboard** và gọi đó là “hiện tại”.

### 4.1. Instant query phù hợp khi nào?

Với Prometheus, biểu thức được **đánh giá tại một thời điểm** trong chế độ Instant. Ví dụ:

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

Khi chạy kiểu Instant ở thời điểm hiện tại, truy vấn trả **ước lượng request/s dựa trên 5 phút trước thời điểm đánh giá**, không phải phép đếm từng giây. Nếu metric hiện diện, Stat có thể hiển thị trực tiếp một kết quả. Việc chọn Instant **không làm mất cửa sổ `[5m]`** bên trong PromQL; hai khái niệm khác nhau.

### 4.2. Range query và Calculation phù hợp khi nào?

Khi dùng Range query, Grafana nhận nhiều điểm theo time range/step. Trong Stat:

- **Last**: giá trị ở điểm cuối của tập dữ liệu trả về; nếu điểm cuối là null, có thể hiện thiếu dữ liệu.
- **Last (not null)** (trong một số giao diện có nhãn **Last***): đi ngược tìm điểm cuối **không null**. Hữu ích khi muốn hiển thị mẫu hợp lệ gần nhất, nhưng có nguy cơ che khuất **mẫu cũ** nếu nguồn ngừng gửi.
- **Mean**: trung bình cộng của các điểm được Grafana dùng để tính toán. Không tự đồng nghĩa “SLI trung bình đúng trọng số theo request” và có thể thay đổi theo số mẫu/step.
- **Max**: giá trị lớn nhất trong các điểm được trả về; phù hợp “đỉnh cao nhất trong khoảng”, **không phải** “hiện tại”.
- **Min**: giá trị nhỏ nhất trong khoảng.
- **Total**: cộng các giá trị của các điểm trả về; với rate theo giây, đây **không phải tổng requests** nếu chưa tính đúng đơn vị thời gian và step.

Ví dụ, một query requests/s trả ba điểm `20, 40, 10` với khoảng lấy mẫu đều:

| Calculation | Số Stat hiển thị | Cách diễn giải đúng |
|---|---:|---|
| Last | 10 | Tốc độ ở điểm cuối được trả về |
| Mean | 23,33 | Trung bình của ba **giá trị tốc độ được lấy mẫu** |
| Max | 40 | Đỉnh của các điểm tốc độ được trả về |
| Total | 70 | Tổng số học ba tốc độ, **không phải 70 requests** |

**Quy tắc thực hành:** muốn hiển thị “hiện tại” thì ưu tiên query Instant hoặc Last với thời điểm rõ ràng và kiểm tra độ mới dữ liệu; muốn hiển thị “đỉnh trong 24 giờ” thì dùng Max và ghi hẳn “Max 24h”. Nếu dữ liệu theo thời gian không đều, cần cẩn trọng với Mean/Total phía giao diện.

## 5. Bốn ví dụ PromQL tạo Stat có ngữ nghĩa

Tên metrics và labels bên dưới là **ví dụ**. Chúng chỉ trả kết quả nếu ứng dụng/exporter đã thực sự cung cấp metric và label tương ứng. Hãy kiểm tra trong **Explore** trước khi tạo panel.

### 5.1. Stat A — Requests mỗi giây

~~~promql
sum(
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

Giải thích:

- `http_requests_total` là **counter** tích lũy requests; vẽ trực tiếp counter thành “requests hiện tại” là sai mục tiêu.
- `rate(...[5m])` ước lượng số request mỗi giây trong cửa sổ trượt 5 phút và xử lý counter reset.
- `sum(...)` cộng các series của service, ví dụ nhiều pod, thành một tốc độ chung **nếu các series không đếm trùng request**.

**Tên:** “Checkout — Traffic (5m)”. **Unit:** requests/sec (hoặc dạng rate được Grafana hỗ trợ). **Calculation:** Instant hoặc Last (khi dùng Range). **Ý nghĩa:** nếu kết quả là `127,4` thì dịch vụ đang xử lý **khoảng 127,4 requests/giây theo cửa sổ 5 phút**, không phải 127 request trong 5 phút.

Không đổi đơn vị “req/s” thành “requests” chỉ bằng Display name; đơn vị phải khớp phép tính.

### 5.2. Stat B — Tỷ lệ HTTP 5xx (%)

Ví dụ metric dùng label `code` cho mã HTTP:

~~~promql
100 *
sum(rate(http_requests_total{service="checkout",code=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

Kết quả là **số phần trăm trên thang 0–100**, ví dụ `2.5` nghĩa **2,5%**. Chọn **Unit → Percent (0–100)** tương ứng với dạng dữ liệu; nếu không nhân `100`, giá trị `0.025` cần **Percent (0.0–1.0)** hay đơn vị “percentunit” tương đương, nếu phiên bản cung cấp.

**Các điều kiện cần kiểm tra:** cùng cửa sổ 5 phút, cùng population, nhãn HTTP code đúng, counter không bị đếm lặp giữa các instance; mẫu số phải có dữ liệu và lớn hơn 0. Khi lưu lượng bằng 0, biểu thức có thể cho NaN/không có giá trị có ích. **Không tự ép No data hoặc NaN thành 0%**: “không có request để đo” khác “có request và không xảy ra lỗi”.

**Tên:** “Checkout — HTTP 5xx (5m, %)”. **Display decimals:** 1–2, tùy độ chính xác cần thiết. **Thresholds minh họa:** dưới 2% bình thường, từ 2% cần chú ý, từ 5% nghiêm trọng. Các mức này chỉ là **ví dụ học tập**; trong production, ngưỡng phải xuất phát từ SLO, lịch sử traffic và kỳ vọng nghiệp vụ.

### 5.3. Stat C — p95 latency trong 5 phút

Với histogram Prometheus **classic** có metric bucket `http_request_duration_seconds_bucket`:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{service="checkout"}[5m])
  )
)
~~~

Hàm `histogram_quantile` ước lượng phân vị p95 từ tốc độ tăng của các bucket. Kết quả có **đơn vị giây** nếu histogram đo thời lượng bằng giây. Chọn **Unit: seconds (s)** để Grafana định dạng phù hợp; có thể hiển thị đơn vị mili-giây thông qua cách định dạng của UI khi tương thích, hoặc đổi giá trị:

~~~promql
1000 *
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{service="checkout"}[5m])
  )
)
~~~

Với biểu thức nhân 1000, **Unit phải là milliseconds (ms)**. Đừng vừa nhân 1000 vừa định dạng như giây mà không kiểm tra giá trị thực. Ví dụ `0.42 s` tương đương `420 ms`.

**Lưu ý:** ví dụ dùng **classic histogram** với label `le`. Native histogram có cách truy vấn khác; metric của hệ thống có thể khác tên. p95 của mỗi pod không thể cộng hay lấy trung bình đơn giản để có p95 toàn service; cần gộp bucket đúng trước khi tính quantile.

**Tên:** “Checkout — p95 latency (5m)”. **Threshold minh họa:** 300 ms cần chú ý, 800 ms nghiêm trọng, nếu đã chuyển query sang ms. Chọn thresholds 0,3 và 0,8 **chỉ khi query trả giây**.

### 5.4. Stat D — Số target scrape thất bại

Nếu cần một Stat đơn giản kiểm tra hạ tầng Prometheus:

~~~promql
count(up == 0) or vector(0)
~~~

`up` là metric do Prometheus tạo cho targets được scrape: bằng `0` khi lần scrape của target thất bại, `1` khi thành công. `count(up == 0)` đếm các series tương ứng target đang DOWN. Biểu thức `or vector(0)` được dùng ở đây để hiển thị số 0 nếu **không có series DOWN trong một Prometheus đang trả lời hợp lệ**.

**Giới hạn quan trọng:** nguồn Prometheus **không truy cập được** thì cả biểu thức không chạy, và kết quả lỗi/No data vẫn phải được hiển thị là lỗi. Nếu `up` không tồn tại vì **chưa cấu hình bất kỳ target nào**, `or vector(0)` cũng có thể trả 0, tạo cảm giác an toàn giả. Vì vậy, khi dựng dashboard production, cần thêm Stat/alert xác nhận **có target được cấu hình và đang được giám sát**, hoặc kiểm tra service discovery riêng.

**Tên:** “Prometheus — Scrape targets DOWN”. **Unit:** none/short. **Thresholds:** 0 màu bình thường, từ 1 cần chú ý, mức nghiêm trọng tùy số target và vai trò của chúng. Có thể dùng **Value mappings** để hiển thị “Tất cả target đang được theo dõi đều UP” khi thực sự đã xác minh số target hợp lệ.

## 6. Tạo Stat trên giao diện Grafana

### 6.1. Thực hiện từ Explore

1. Mở **Explore**, chọn đúng Prometheus data source, ví dụ `Prometheus Main`.
2. Chạy truy vấn đơn giản trước: `up` hoặc `sum(rate(...[5m]))` phù hợp metric hiện hữu; kiểm tra có dữ liệu và nhãn như mong đợi.
3. Chọn time range phù hợp, ví dụ **Last 15 minutes**, và chạy query.
4. Từ Explore có thể dùng chức năng **Add to dashboard** hoặc vào Dashboards để tạo visualization mới tùy phiên bản.
5. Trong panel editor, chọn visualization **Stat** và đúng data source/query vừa kiểm chứng.
6. Tại **Value options**, chọn **Show: Calculate** nếu cần một giá trị từ mỗi field/series; chọn calculation như **Last** hoặc **Last (not null)** có chủ đích. Nếu dùng Instant query, xác nhận số lượng series và ngữ nghĩa kết quả.
7. Cấu hình đơn vị, số chữ số thập phân, tiêu đề, ngưỡng, màu và những thành phần hiển thị khác.
8. Chọn **Apply** và **Save dashboard**. Đặt tên dashboard thể hiện phạm vi, ví dụ `Checkout - Service Health`.

**Điểm kiểm tra:** Stat hiển thị **một số duy nhất** khi mục đích của panel là một KPI tổng; nếu thấy một số theo mỗi pod, query có thể thiếu `sum` hoặc Value options đang chọn **All values**.

### 6.2. Cài đặt quan trọng trong Stat

| Tùy chọn | Gợi ý | Điều nên kiểm tra |
|---|---|---|
| **Show: Calculate** | Dùng khi muốn một giá trị cho mỗi field/series | Calculation có đúng ý nghĩa KPI không? |
| **Calculation** | Last, Last (not null), Mean, Max, Min... | “Hiện tại” không tương đương Mean/Max toàn time range |
| **Show: All values** | Dùng khi muốn nhiều giá trị đầu ra trong panel | Có quá nhiều series khiến Stat khó đọc không? |
| **Fields** | Chọn trường số cần hiển thị | Có vô tình giảm cả trường `time`, ID hoặc metadata không? |
| **Text mode** | Value; Value and name; Name tùy nhu cầu | Người xem có nhận diện đúng đại lượng không? |
| **Orientation** | Auto/horizontal/vertical tùy không gian | Nhãn có bị cắt hoặc chen vào giá trị không? |
| **Graph mode** | None hoặc Area/sparkline nếu phiên bản hỗ trợ | Đồ thị nhỏ có thật sự bổ sung ngữ cảnh thời gian không? |
| **Color mode** | Value/Background/None theo mục đích | Màu có đến từ ngưỡng đã thiết lập đúng đơn vị không? |
| **Unit / Decimals** | Theo kết quả query, tránh quá nhiều thập phân | Percent 0–1 khác percent 0–100; s khác ms |
| **Display name** | Viết ngắn, gồm service và khoảng tính | Tên có giải thích số cho người lần đầu xem không? |

Tên nhóm cấu hình có thể khác ở các phiên bản Grafana. Một số lựa chọn nằm trong **Value options**, **Stat styles**, **Standard options** hoặc **Field overrides**. Hãy kiểm tra hành vi thực tế qua **Preview/Apply**.

### 6.3. Khi dữ liệu có nhiều series

Giả sử query trả CPU utilization của 20 node. Chế độ **Calculate** thường giảm **mỗi series** xuống một giá trị, nên Stat có thể hiển thị 20 ô. Nếu mục tiêu là CPU trung bình của toàn cluster, cần làm rõ khái niệm “trung bình” và tổng hợp từ PromQL cho phù hợp, thay vì kỳ vọng Grafana tự hiểu nên gộp node nào.

Ví dụ **số target UP** có thể tính trực tiếp trên Prometheus:

~~~promql
count(up == 1)
~~~

Số này trả về số target `up==1`. Tuy nhiên, nếu không có series thì truy vấn có thể không trả số, nên vẫn phải thiết kế cách phân biệt “0 target UP vì tất cả DOWN” và “chưa có target nào để đo”.

## 7. Đơn vị, số thập phân và tên hiển thị

Một con số **“300”** mà không có đơn vị có thể là 300 ms, 300 request/giây, 300 MB hoặc 300 pod. Grafana cho phép **Standard options → Unit**, **Decimals**, **Display name** và đôi khi **Min/Max**.

| Truy vấn | Giá trị gốc ví dụ | Đơn vị phù hợp | Cách hiểu |
|---|---:|---|---|
| `sum(rate(http_requests_total[5m]))` | `125.4` | requests/sec | Ước lượng khoảng 125,4 request/s |
| Tỉ lệ lỗi **chưa nhân 100** | `0.025` | Percent (0.0–1.0) | 2,5% |
| Tỉ lệ lỗi **đã nhân 100** | `2.5` | Percent (0–100) | 2,5% |
| Histogram latency theo giây | `0.42` | Seconds (s) | 420 ms |
| Histogram latency **đã nhân 1000** | `420` | Milliseconds (ms) | 420 ms |
| Bộ nhớ tính bằng byte | `1073741824` | Bytes (IEC) hoặc quy ước phù hợp | Xấp xỉ 1 GiB |
| Số target DOWN | `2` | None/short | Hai target |

**Lưu ý về đơn vị:** phần **Unit** chủ yếu điều khiển cách **định dạng**. Nó không biến một số đếm thành một tốc độ. Với các họ đơn vị mà Grafana có cơ chế scale tự động, hãy nhìn kết quả sau khi chọn để xác nhận cách hiển thị đúng; nếu dữ liệu gốc dùng đơn vị khác hẳn, phải chuyển đổi trong truy vấn/transformations phù hợp.

**Số thập phân:** 12,3456 req/s có thể hiển thị 12,3 req/s; 0,004% có thể bị làm tròn thành 0,00% nếu chọn hai chữ số. Chọn độ chính xác theo mức vận hành cần phân biệt, tránh tạo cảm giác dữ liệu chính xác hơn thực tế.

**Tên hiển thị:** nên chứa tên service, chỉ số, phạm vi hoặc thời gian đánh giá. Nếu nhiều Stat cùng dashboard, giữ quy tắc tên nhất quán: `Checkout — Traffic (5m)`, `Checkout — 5xx (5m)`, `Checkout — p95 (5m)`.

## 8. Ngưỡng màu và Value mappings

### 8.1. Thresholds phải dùng đúng thang giá trị

Ngưỡng trong Stat giúp mắt nhận ra vùng bình thường, chú ý và nghiêm trọng. Một ví dụ minh họa cho **HTTP 5xx % đã nhân 100**:

| Giá trị thực của query | Mức | Màu gợi ý | Ý nghĩa |
|---:|---|---|---|
| `0 ≤ x < 2` | Bình thường | Xanh | Dưới 2% |
| `2 ≤ x < 5` | Cần chú ý | Vàng/cam | Từ 2% đến dưới 5% |
| `x ≥ 5` | Nghiêm trọng | Đỏ | Từ 5% trở lên |

Cách cấu hình phổ biến trong **Thresholds** là đặt **Base** màu xanh, thêm mốc **2** màu vàng/cam và mốc **5** màu đỏ, với chế độ ngưỡng **Absolute**. Nếu truy vấn trả về tỉ lệ **0–1** không nhân 100, mốc tương ứng phải là **0.02** và **0.05**, dù đơn vị hiển thị chọn Percent (0.0–1.0).

**Không nhầm Threshold mode Percentage với đơn vị Percent.** Ở một số cấu hình Grafana, **Thresholds mode = Percentage** tính vị trí ngưỡng tương đối trên miền giá trị min–max hiển thị; nó **không** tự hiểu “5” nghĩa là 5% HTTP errors. Với ngưỡng nghiệp vụ cố định, thường chọn **Absolute** để tránh màu bị thay đổi chỉ vì phạm vi biểu đồ thay đổi.

### 8.2. Màu là tín hiệu phụ, không phải định nghĩa SLO

Stat có thể dùng **Color mode: Value** để đổi màu số, **Background** để đổi màu nền hoặc **None**. Màu nền đỏ nổi bật nhưng dùng trên hàng chục Stat dễ gây mỏi mắt; nên ưu tiên màu và nhãn có ý nghĩa. Đừng để tình trạng chỉ được thể hiện **bằng màu**, vì người xem có thể bị ảnh hưởng bởi mù màu, theme hoặc độ tương phản.

**Ngưỡng trực quan trong panel không mặc nhiên tạo alert.** Grafana Alerting cần **alert rule** riêng với truy vấn, điều kiện, thời gian chờ (pending), xử lý No data/Error, contact point, nhãn và routing phù hợp. Một Stat hiển thị đỏ **không có nghĩa** đã gửi cảnh báo cho on-call.

**Ngưỡng production phải có căn cứ:** SLO, error budget, baseline lịch sử, biến động tải và mức độ tác động nghiệp vụ. Với latency p95, ví dụ 300 ms warning và 800 ms critical chỉ phù hợp sau khi xác nhận query trả **mili-giây**; nếu query trả **giây**, phải dùng 0,3 và 0,8.

### 8.3. Value mappings dùng để giải thích trạng thái

**Value mappings** cho phép chuyển số, chuỗi, khoảng hoặc giá trị đặc biệt thành nhãn dễ đọc. Ví dụ với `up` của một target:

| Giá trị | Mapping có thể dùng |
|---|---|
| `1` | “Scrape OK” |
| `0` | “Scrape lỗi” |
| Không có dữ liệu | “Chưa có mẫu” hoặc trạng thái thiếu dữ liệu nếu loại mapping hỗ trợ |

`up=1` chỉ nói **Prometheus scrape được target**, không chứng minh toàn bộ ứng dụng khỏe mạnh; đừng map nó thành “Hệ thống hoàn toàn bình thường”. Mapping làm thay đổi **cách hiển thị**, không thay đổi dữ liệu nguồn hoặc logic truy vấn.

Với phép đo số thực như HTTP 5xx %, người xem thường cần **giá trị số** đi kèm màu; không nên thay hoàn toàn bằng chữ “Tốt/Xấu” vì sẽ mất thông tin về mức độ và xu hướng.

## 9. Sparkline, time range và ngữ cảnh của một giá trị

Stat có thể hiển thị đồ thị nhỏ (sparkline/Area) nếu có nhiều mẫu thời gian và tính năng ấy có trong phiên bản Grafana đang sử dụng. Sparkline giúp thấy giá trị mới nhất **đang tăng, giảm hay ổn định** mà chưa cần chuyển sang panel Time series lớn.

### 9.1. Có sparkline thì cần dữ liệu theo thời gian

- **Instant query** thường chỉ trả một giá trị tại thời điểm đánh giá; không đủ nhiều mẫu để vẽ xu hướng thời gian có ý nghĩa.
- **Range query** với Time range như `Last 1 hour` trả dãy mẫu; chọn **Calculation: Last** cho số lớn và bật **Graph mode: Area** nếu muốn sparkline minh họa diễn biến.
- Sparkline và con số phải dùng cùng query, cùng data source và đơn vị. Sparkline có thể là dữ liệu thưa nếu step lớn.

Ví dụ, Stat `p95 5m` dùng một Range query trong **Last 1 hour** và Calculation **Last**:

- Số lớn là **p95 ước lượng ở điểm đánh giá cuối cùng**, tính trên cửa sổ 5 phút trước điểm đó.
- Sparkline mô tả các giá trị p95 5m được đánh giá nhiều lần trong **1 giờ**.

Người xem cần hiểu rằng “5m” trong query và “1h” của dashboard **là hai khoảng khác chức năng**.

### 9.2. Tên và ghi chú phải khớp thời gian

**“Current p95”** khi panel đang được khóa vào một **khoảng tuyệt đối của sự cố tuần trước** sẽ gây hiểu nhầm. Nếu truy vấn được đánh giá tại `to` của một khoảng lịch sử, nên ghi “p95 tại cuối khoảng chọn”, hoặc dùng tên phản ánh mục tiêu xem lại sự cố.

Khi chia sẻ ảnh chụp Stat, ghi **timestamp UTC** hoặc múi giờ của dashboard và khoảng thời gian. Nếu backend ngừng gửi metrics nhưng query vẫn còn mẫu gần nhất, chế độ Last (not null) có thể cho số cũ khiến dashboard trông như đang cập nhật. Cần có tín hiệu freshness riêng khi dữ liệu quan trọng.

## 10. No data, NaN, giá trị cũ và giá trị 0

Đây là điểm quan trọng nhất để một Stat đáng tin trong vận hành.

### 10.1. Phân biệt bốn tình huống

| Kết quả | Ý nghĩa có thể có | Hành động nên làm |
|---|---|---|
| **Giá trị 0 hợp lệ** | Ví dụ query đếm được 0 target DOWN khi Prometheus đang theo dõi các target | Hiển thị 0 nếu đã xác nhận phạm vi quan sát đầy đủ |
| **No data / null** | Query không có series/mẫu phù hợp; có thể do sai nhãn, thiếu ingest, time range hoặc retention | Kiểm tra data source, query, labels, khoảng thời gian và pipeline |
| **NaN / ±Inf** | Phép tính không xác định, mẫu số 0 hoặc lỗi số học | Kiểm tra phép chia và điều kiện đủ traffic |
| **Giá trị cũ** | Last (not null) tìm thấy điểm cũ sau khi dữ liệu mới ngừng đến | Kiểm tra timestamp mẫu, scrape interval, freshness và target health |

**Không tự map No data → 0** cho tỷ lệ lỗi 5xx hay latency. Đối với chỉ số tổng hợp `count(up==0)`, có thể chọn cách trả 0 rõ ràng khi nguồn/target đã được kiểm tra; nhưng cách này không phù hợp cho mọi SLI.

### 10.2. Dữ liệu mất có thể là dấu hiệu sự cố

Nếu Prometheus báo lỗi kết nối, Grafana có thể không nhận dữ liệu nào và hiển thị lỗi/No data thay vì số `0`. Nếu exporter ngừng đáp ứng nhưng Prometheus vẫn chạy, metric `up` của target có thể về `0`. Hai trường hợp cần cách xử lý khác nhau.

Đối với một Stat quan trọng, cân nhắc có thêm panel hoặc alert kiểm tra **khả năng thu thập**, ví dụ:

~~~promql
up{job="checkout"}
~~~

Nếu query có nhiều targets, Stat có thể hiện nhiều giá trị; để tóm tắt cần định nghĩa rõ ý nghĩa, chẳng hạn số DOWN hoặc phần trăm UP. Nhãn `job="checkout"` chỉ là ví dụ; kiểm tra job thực.

### 10.3. Chú ý time range và dữ liệu lưu trữ

Panel Range query với Last và khoảng `Last 1 hour` không có mẫu mới nhất có thể vẫn hiển thị điểm cũ trong giờ vừa qua. Để xác minh freshness, mở **Explore/Inspect**, đọc timestamp của mẫu và so với thời điểm hiện tại, hoặc xây một metric kiểm tra độ trễ cập nhật phù hợp. **Không dùng màu xanh của Stat để thay việc kiểm tra dữ liệu còn mới.**

## 11. Từ Stat sang Explore, logs và traces khi điều tra sự cố

Stat nên giúp người trực biết **điều gì bất thường**, còn Explore giúp tìm **nguyên nhân**. Ví dụ Stat “Checkout — HTTP 5xx (5m, %)” chuyển từ 0,8% sang 6%.

~~~mermaid
flowchart TD
    A[Stat HTTP 5xx 5m vượt ngưỡng] --> B[Chốt data source, time range UTC,<br/>query và thời điểm]
    B --> C[Explore Prometheus:<br/>xem Time series 5xx và traffic]
    C --> D[Phân rã theo service, route,<br/>instance nếu metric có nhãn]
    D --> E[Explore Loki:<br/>lọc log ERROR cùng thời gian]
    E --> F{Log có trace_id?}
    F -->|Có| G[Tempo: mở trace theo ID]
    F -->|Không| H[Tra trace theo service/time<br/>nếu backend hỗ trợ]
    H --> G
    G --> I[Đối chiếu spans và logs;<br/>kiểm chứng giả thuyết]
~~~

Một số truy vấn dùng khi có dữ liệu thật:

~~~promql
sum by (route) (
  rate(http_requests_total{service="checkout",code=~"5.."}[5m])
)
~~~

~~~logql
{service_name="checkout"} |= "ERROR"
~~~

Để mở trace trên Tempo, phải có **trace ID có thật** hoặc truy vấn TraceQL được backend hỗ trợ, và data source của Tempo phải được kết nối. Liên kết log → trace có thể cấu hình qua **derived fields/correlations** khi telemetry mang trace context. Stat có thể có **data link** sang dashboard/Explore phù hợp để giữ khung thời gian và biến dịch vụ; nội dung URL và biến cần được kiểm tra để không dẫn sang tenant hoặc nguồn sai.

**Đừng lấy màu đỏ của một Stat làm bằng chứng nguyên nhân gốc.** Nó chỉ cho biết query, calculation và thresholds đã cho một kết quả vượt ngưỡng. Cần số liệu theo thời gian và dữ liệu liên tín hiệu để xác định sự cố.

## 12. Thực hành tạo dashboard Stat cho checkout

### 12.1. Chuẩn bị

Cần Grafana (OSS, Enterprise hoặc Cloud) và một data source Prometheus có metrics phù hợp. Nếu chỉ có Prometheus tự scrape, có thể thực hành `up` và `count(up == 0)` trước; các metrics checkout chỉ xuất hiện khi ứng dụng đã được instrument. Người học cần quyền tạo/sửa dashboard, đọc nguồn metrics và kiểm tra query trong Explore.

Đặt dashboard tên `Checkout — Stat Lab`, chọn **Last 1 hour**, timezone UTC (hoặc thống nhất vùng giờ nhóm), dùng một layout dễ so sánh ba chỉ số. Hãy ghi rõ các giá trị/query minh họa, không giả định lab có lưu lượng production.

### 12.2. Panel A: Traffic requests/s

1. Trong Explore, chọn Prometheus và chạy:

   ~~~promql
   sum(rate(http_requests_total{service="checkout"}[5m]))
   ~~~

2. Xác nhận metric tồn tại, query trả một series tổng hợp; xem giá trị và unit.
3. Tạo visualization **Stat**, đặt tên `Checkout — Traffic (5m)`.
4. Nếu dùng **Instant query**, có thể chọn hiển thị một giá trị; nếu dùng **Range query**, chọn **Show: Calculate → Last** để lấy điểm cuối và cân nhắc **Graph mode: Area** để hiển thị sparkline.
5. Đặt unit **requests/sec**, decimals 1. Không tự đặt ngưỡng “càng cao càng xấu”: traffic cao có thể là bình thường khi có chiến dịch.
6. Lưu, mở lại Explore và xác nhận số hiển thị ứng với query/thời điểm đã chọn.

### 12.3. Panel B: HTTP 5xx %

1. Chạy truy vấn tỷ lệ lỗi ở mục 5.2, kiểm tra mẫu số có traffic.
2. Tạo Stat tên `Checkout — 5xx (5m, %)`, **Unit: Percent (0–100)**, decimals 2.
3. **Threshold mode: Absolute**; ví dụ Base xanh, mốc **2** màu vàng, mốc **5** màu đỏ. Chọn **Color mode: Value** hoặc Background phù hợp.
4. Mô tả nguồn, cửa sổ, population và ý nghĩa của No data trong **Description**.
5. Đọc lại kết quả: nếu query trả `0.025` nhưng panel hiển thị `0.025%`, hoặc hiển thị `250%`, hãy kiểm tra phép nhân 100 và lựa chọn Unit.
6. Mở Explore và xem đường tỷ lệ lỗi theo thời gian; xác minh đỉnh lỗi khi Stat đỏ.

### 12.4. Panel C: p95 latency

1. Chạy classic histogram query ở mục 5.3 và xác nhận dữ liệu trả **giây**.
2. Tạo Stat `Checkout — p95 latency (5m)`.
3. Chọn **Unit: seconds (s)** với query giây hoặc dùng query nhân 1000 và **Unit: milliseconds (ms)**.
4. Nếu query trả ms, ngưỡng tham khảo 300 và 800; nếu query trả s, ngưỡng tương ứng 0,3 và 0,8.
5. Giữ Calculation Last/Instant cho “giá trị gần cuối”; không đặt Max nhưng gọi nó là “p95 hiện tại”. Nếu muốn “p95 cao nhất trong 1h”, dùng Calculation Max và đổi title rõ ràng.
6. Lưu; dùng Explore để xem xu hướng chi tiết và kiểm tra sample có mới không.

### 12.5. Bài thực hành bổ sung khi không có metrics checkout

Với Prometheus tự scrape, tạo một Stat `Prometheus — Targets DOWN` dùng:

~~~promql
count(up == 0) or vector(0)
~~~

Chọn Unit là số đếm, hiển thị có nhãn rõ và ngưỡng **từ 1** để người xem chú ý. Tạo thêm query `count(up)` để xác nhận Prometheus có target đang theo dõi. Trong lab, không dừng hoặc phá hủy nguồn production chỉ để đổi màu Stat.

### 12.6. Checklist chấp nhận ba Stat

- [ ] Mỗi Stat có **tên giải thích rõ đại lượng và cửa sổ**.
- [ ] Truy vấn trong Explore có dữ liệu thật, đúng data source và labels.
- [ ] Đơn vị của Traffic là req/s, tỷ lệ lỗi là %, latency là s hoặc ms nhất quán với query.
- [ ] Calculation được chọn có chủ đích; nếu dùng sparkline, hiểu Last khác với cả đồ thị lịch sử.
- [ ] Ngưỡng tính theo giá trị query và có lý do nghiệp vụ; ngưỡng trực quan không bị nhầm với alert.
- [ ] No data/NaN không bị giả dạng thành 0 tốt đẹp.
- [ ] Người trực có thể mở Time series/Explore để kiểm tra điều gì xảy ra trước và sau thời điểm bất thường.

## 13. Những sai lầm thường gặp

| Dấu hiệu | Nguyên nhân khả dĩ | Cách kiểm tra hoặc chỉnh |
|---|---|---|
| Stat ghi “Requests = 900000” dù traffic vừa giảm | Dùng counter thô `http_requests_total` | Dùng `rate()` cho requests/sec hoặc `increase()` cho số trong cửa sổ |
| Stat hiện 5% nhưng PromQL trả `0.05` và unit là % 0–100 | Sai kiểu đơn vị/biểu thức | Dùng Percent (0.0–1.0) hoặc nhân 100 trước khi dùng Percent (0–100) |
| Stat hiện 500% khi query trả 5 | Áp dụng chuyển tỷ lệ hai lần | Đối chiếu số gốc trong Explore và đơn vị |
| Stat “Current” nhưng màu đỏ do Max trong 24h | Calculation sai mục tiêu | Chọn Last/Instant, hoặc đổi tên thành “Peak in 24h” |
| Stat hiển thị nhiều ô, mỗi pod một số | Query trả nhiều series hoặc Show All values | Dùng `sum`/aggregation đúng hoặc chọn biểu đồ so sánh nhiều đối tượng |
| Stat màu xanh dù backend đã ngừng gửi | Last (not null) lấy điểm cũ | Xác minh timestamp/freshness, dùng tín hiệu `up` và kiểm tra nguồn |
| Stat hiện 0% khi không có requests | Cố gán No data/NaN = 0 | Phân biệt không đủ điều kiện đo với không xảy ra lỗi |
| Stat không có sparkline | Instant query chỉ có một điểm hoặc Graph mode chưa bật | Dùng Range query có nhiều mẫu, chọn kiểu graph phù hợp |
| Stat đỏ nhưng không có ai nhận thông báo | Thresholds là hiển thị, chưa có alert rule | Tạo Grafana Alerting rule và kiểm tra routing/contact point |
| Latency hiển thị `400 s` thay vì 400 ms | Query nhân 1000 nhưng Unit là seconds | Xem query thực, sửa unit hoặc bỏ phép nhân |
| Stat `up=1` được hiểu là dịch vụ hoàn toàn khỏe | `up` chỉ là scrape status | Kết hợp metrics nghiệp vụ, synthetic checks, logs và traces |
| Giá trị lệch khi mở dashboard ở time range khác | Query Range + Mean/Max/Last, step khác | Kiểm tra range, calculation, timestamp và backend |
| Panel không có dữ liệu, Explore có | Khác data source, UID, variables, time range hoặc transformations | So cả query, URL data source, khoảng thời gian và Query inspector |

## 14. Bài tập tự kiểm tra

### Bài tập A — Phân biệt Total và Last

Một query Prometheus trả về chuỗi requests/s theo ba thời điểm: `10, 20, 30`. Người học chọn **Calculation: Total** và nhận được `60`, rồi ghi “60 requests đã được phục vụ”.

**Hỏi:** nhận định này sai ở đâu? Nên đổi gì nếu muốn tốc độ gần nhất, và phải tính gì nếu muốn số request tăng trong một khoảng?

**Gợi ý:** 60 là **tổng ba giá trị tốc độ được lấy mẫu**, không phải số request. Chọn Last cho tốc độ mới nhất; dùng `increase(counter[window])` với cửa sổ đã định nghĩa nếu muốn số request ước lượng trong khoảng.

### Bài tập B — Giải thích hai dạng tỷ lệ %

Hai query tính cùng tỷ lệ lỗi:

~~~promql
sum(rate(http_requests_total{service="checkout",code=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

~~~promql
100 *
sum(rate(http_requests_total{service="checkout",code=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

Nếu tỷ lệ thực là 2,5%, hai biểu thức dự kiến lần lượt trả khoảng `0.025` và `2.5`. Hãy chọn đơn vị Grafana đúng cho từng biểu thức và giải thích vì sao threshold 5% phải dùng mốc `0.05` hoặc `5` tương ứng.

### Bài tập C — Định nghĩa “hiện tại”

Stat dùng Last (not null) trên **Last 6 hours** và hiển thị `0.3 s`, trong khi exporter đã ngừng gửi mẫu cách đây hai giờ. Con số này có thể được gọi là “latency hiện tại” không?

**Gợi ý:** không. Cần kiểm tra timestamp cuối, `up` và tình trạng data source; có thể đổi cách xử lý dữ liệu cũ hoặc bổ sung giám sát freshness.

### Bài tập D — Màu Stat và alert

Một Stat HTTP 5xx được đặt ngưỡng đỏ từ 5% và đang hiển thị 6,2%, nhưng không có cảnh báo đến điện thoại on-call. Đây có nhất thiết là lỗi Grafana không?

**Gợi ý:** không. Thresholds của Stat là quy tắc **hiển thị**. Để gửi cảnh báo phải có alert rule, chính sách đánh giá và routing/contact point hoạt động.

### Bài tập E — Chọn visualization phù hợp

Với các nhu cầu: (1) giá trị 5xx % mới nhất, (2) lịch sử 5xx % mỗi phút, (3) so 30 service theo số pod DOWN, (4) xem dòng log ERROR cụ thể, hãy chọn công cụ thích hợp.

**Gợi ý:** (1) Stat, (2) Time series, (3) Bar gauge hoặc Table tùy số đối tượng và nhãn, (4) Explore Logs/Loki. Sử dụng Stat như một điểm vào drilldown, không buộc nó giải quyết mọi câu hỏi.

## 15. Tài liệu tham khảo chính thức

- [Grafana — Stat visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/stat/).
- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/).
- [Grafana — Configure thresholds](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-thresholds/).
- [Grafana — Configure value mappings](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-value-mappings/).
- [Grafana — Query and transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/).
- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/).
- [Grafana — Grafana Alerting](https://grafana.com/docs/grafana/latest/alerting/).
- [Prometheus — Querying functions: rate, increase, histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/).
- [Loki — LogQL metric queries](https://grafana.com/docs/loki/latest/query/metric_queries/).

**Ghi nhớ:** Stat tốt không chỉ có một số lớn. Nó thể hiện **một đại lượng được định nghĩa rõ**, từ **đúng data source**, với **cửa sổ tính và cách giảm dữ liệu phù hợp**, **đơn vị đúng**, **ngưỡng có căn cứ** và **trạng thái dữ liệu thiếu được xử lý minh bạch**. Khi Stat báo bất thường, hãy chuyển sang Time series, Explore, Loki và Tempo để tìm bằng chứng giải thích.
