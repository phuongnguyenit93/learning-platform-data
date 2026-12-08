# Dùng Pie chart khi dữ liệu thực sự biểu diễn các phần của một tổng

Một **Pie chart (biểu đồ tròn)** trả lời câu hỏi: **“Trong cùng một tổng, mỗi nhóm chiếm bao nhiêu?”**. Nó không phải lựa chọn mặc định chỉ vì truy vấn Grafana trả về vài số hoặc vì bảng dữ liệu có một cột phân loại.

Ví dụ, trong một giờ có **1.000 HTTP requests** đã được ghi nhận: 900 request trả mã `200`, 70 request trả mã `404`, 30 request trả mã `500`. Nếu những nhóm này bao phủ đầy đủ toàn bộ 1.000 request và không chồng lặp, các lát của biểu đồ tròn lần lượt chiếm **90%, 7% và 3%**. Nhưng nếu dữ liệu có thêm status `201`, `302` hoặc `503` mà ta vô tình bỏ qua, ba lát trên sẽ chỉ là tỷ lệ **trong tập con đã lọc**, không phải tỷ lệ của toàn hệ thống.

Bài học thuộc chương **Bảng và danh mục** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Trong thực hành Grafana, người học thiết kế dashboard truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; dùng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố hệ thống. Chủ đề này tập trung vào việc **chứng minh một tập số có thực sự tạo thành các phần của cùng một tổng trước khi đưa vào Pie chart**.

Sau bài, người học có thể:

1. Nhận diện tiêu chí để chọn Pie chart: **cùng tổng, cùng đơn vị, cùng thời gian, không chồng lặp, không bỏ sót nhóm quan trọng**.
2. Tính và kiểm tra **mẫu số**, phần trăm từng lát, nhóm `Other`, giá trị 0 và *No data*.
3. Phân biệt các kết quả **instant vector, range series, log lines, log counts và traces** trước khi hiển thị.
4. Cấu hình Pie chart, Value options, labels, legend, tooltips và transformations trong Grafana theo dữ liệu thực.
5. Biết khi nào nên thay bằng **Bar chart, Table, Time series hoặc 100% stacked chart**.
6. Nghiệm thu biểu đồ thông qua Explore, Inspect → Data và Query inspector; kiểm tra quyền, biến, thời gian và tính tái lập.

## 1. Bản chất của Pie chart: một tổng được phân chia thành các nhóm

Một Pie chart chia một vòng tròn thành các phần có diện tích/góc tương ứng với giá trị của từng nhóm.

Giả sử tập dữ liệu sau là **số lượng request theo status code của cùng một service trong cùng một giờ**, không có mã trạng thái khác:

| HTTP status | Số request | Tỷ lệ trên tổng |
|---|---:|---:|
| `200` | 900 | 90% |
| `404` | 70 | 7% |
| `500` | 30 | 3% |
| **Tổng** | **1.000** | **100%** |

Công thức:

\[
T=\sum_{i=1}^{n}x_i,\qquad p_i=\frac{x_i}{T}\times100\%
\]

Với dữ liệu minh họa:

\[
p_{500}=\frac{30}{900+70+30}\times100\%=3\%.
\]

Về mặt hình học, góc của lát `500` là:

\[
\theta_{500} = \frac{30}{1000}\times360^\circ=10{,}8^\circ.
\]

**Không cần tự nhập phần trăm** nếu Pie chart đã nhận các giá trị thành phần phù hợp: visualization có thể tính tỷ lệ của từng lát trong tổng các giá trị được chọn. Điều cần bảo đảm là **những giá trị đầu vào có đúng là các phần của tổng cần phân tích hay không**.

### 1.1. Điều kiện để một lát có ý nghĩa

Một tập dữ liệu đáng dùng Pie chart phải trả lời được những câu hỏi sau:

| Điều kiện | Câu hỏi kiểm tra | Ví dụ |
|---|---|---|
| **Cùng tổng** | Các lát có phải phần của cùng một quần thể không? | Tất cả HTTP requests của `checkout` |
| **Không chồng lặp** | Một đơn vị có bị đếm vào nhiều lát không? | Một request có đúng một status code cuối cùng |
| **Bao phủ đủ** | Có nhóm không được đếm và bị giấu khỏi tổng không? | Các status `201`, `302` không bị bỏ quên |
| **Cùng thời gian** | Các giá trị có đo trong một khoảng/cùng mốc không? | Mọi nhóm được đếm trong cùng 60 phút |
| **Cùng phạm vi** | Có cùng service, environment, cluster, tenant không? | Đều thuộc `checkout / production` |
| **Cùng đại lượng/đơn vị** | Có thể cộng trực tiếp các giá trị không? | Tất cả là **số request**, không trộn số request với ms |
| **Không âm** | Có nhóm mang giá trị âm hoặc không xác định không? | Đếm request ≥0; hoàn tiền có thể làm dữ liệu doanh thu âm |
| **Tổng dương** | Có đủ dữ liệu để tính phần trăm không? | `T > 0` và là giá trị quan sát hợp lệ |

Nếu một điều kiện không đạt, cần **sửa truy vấn, làm rõ định nghĩa hoặc đổi visualization**, thay vì cố vẽ một chiếc bánh trông đầy đặn.

### 1.2. Ví dụ không phải phần của cùng một tổng

| Tập số | Có nên vẽ Pie chart? | Vì sao? |
|---|---|---|
| Số request theo HTTP status trong cùng khoảng | **Có thể** | Các nhóm phân loại một tổng request nếu bao phủ đủ |
| Phân bổ RAM used và RAM free của cùng một máy ở một thời điểm | **Có thể** | Hai phần bổ sung của cùng một capacity nếu định nghĩa chuẩn |
| CPU utilization (%) và RAM utilization (%) | **Không** | Hai tỷ lệ có mẫu số và đại lượng khác nhau |
| Latency p50, p95, p99 | **Không** | Các percentile không phải các phần cộng được |
| Số lỗi của ba service và tổng lỗi của cả cluster | **Không** | Lát “tổng cluster” chứa các service, gây đếm trùng |
| Tổng logs và số logs có chữ `error` | **Không**, nếu vẽ thành hai lát | Logs lỗi nằm trong tổng logs |
| Số log lines, số traces và số metrics | **Không** | Ba loại tín hiệu/đơn vị và cách thu thập khác nhau |
| Tốc độ request của cùng service tại ba thời điểm | **Không** | Đó là xu hướng thời gian, không phải các nhóm của một tổng |

**Quy tắc dễ nhớ:** nếu không thể diễn đạt “một đơn vị thuộc **đúng một** lát và mọi đơn vị liên quan đã được đếm”, Pie chart rất dễ gây hiểu lầm.

## 2. Cùng một tập dữ liệu, thay đổi mẫu số là thay đổi câu chuyện

Giả sử trong 1 giờ có tổng 10.000 request của hệ thống:

- 8.000 request `checkout`.
- 1.200 request `payment`.
- 800 request `inventory`.

Nếu Pie chart chia **traffic toàn hệ thống theo service**, tỷ lệ là 80%, 12% và 8%.

Nhưng khi chọn dashboard variable `service=checkout`, quần thể chỉ còn request của checkout. Biểu đồ lúc đó không còn trả lời “checkout chiếm bao nhiêu traffic toàn hệ thống?” mà đang trả lời **cơ cấu các nhóm bên trong checkout** nếu query được viết theo phân nhóm khác.

Để tránh thay đổi ý nghĩa âm thầm, cần xác định:

1. **Tên mẫu số:** tổng requests của service, của cluster hay toàn tổ chức?
2. **Bộ lọc nào áp lên cả tử và mẫu?** Environment, service, region, tenant, namespace.
3. **Người xem có được chọn biến ảnh hưởng đến mẫu số không?** Nếu có, tiêu đề phải cập nhật hoặc mô tả rõ.
4. **Có đang xem tỷ lệ trong “top N được chọn”** thay vì tỷ lệ của toàn bộ population không?

### 2.1. Top N không đồng nghĩa 100% toàn hệ thống

Nếu lấy chỉ ba service có traffic cao nhất rồi đưa các giá trị vào Pie chart, Grafana có thể tính tỷ lệ lát **trong tổng của ba service được hiển thị**. Phần của các service còn lại bị bỏ khỏi mẫu số.

Có ba cách làm minh bạch hơn:

- Hiển thị **tất cả nhóm** khi số nhóm ít và dễ đọc.
- Gom các nhóm còn lại thành **Other** bằng phép tính chính xác, không làm thất thoát/đếm trùng.
- Đổi sang **Bar chart hoặc Table có giá trị tuyệt đối** nếu cần xếp hạng nhiều nhóm và nhóm nhỏ vẫn quan trọng.

Nhóm Other chỉ nên được tạo khi biết rõ **toàn bộ tổng**; không thể tính Other chính xác bằng suy đoán từ lát đang hiển thị.

## 3. Chuẩn bị dữ liệu: Pie chart cần một giá trị tổng hợp cho mỗi nhóm

Các backend thường trả dữ liệu theo thời gian. Nhưng một Pie chart biểu diễn *cơ cấu trong một khoảng* cần **một giá trị có ý nghĩa cho mỗi nhóm của khoảng đó**, chẳng hạn số requests phát sinh trong 1 giờ.

Ví dụ đầu vào logic:

| category | count |
|---|---:|
| 200 | 900 |
| 404 | 70 |
| 500 | 30 |

Grafana data source plugin có thể chuyển query thành **một hoặc nhiều data frames** với field số và labels của series. Pie chart sẽ lấy các giá trị theo tùy chọn **Value options / Show / Calculation** tùy phiên bản Grafana. Người thiết kế phải xác minh **mỗi lát ứng với đúng một nhóm và đúng một số**.

### 3.1. Instant query khác range query

- **Instant query** (Prometheus) đánh giá biểu thức ở một thời điểm, rất phù hợp khi bản thân biểu thức đã tính số lượng/tỷ lệ của *cả một khoảng trước đó*.
- **Range query** đánh giá biểu thức nhiều lần ở nhiều mốc thời gian, tạo nhiều điểm cho mỗi nhóm. Nếu đưa trực tiếp vào Pie chart, cần hiểu phép **Reduce** nào lấy một số đại diện.
- **Reduce → Last** lấy giá trị cuối của series, phù hợp với một số mục tiêu tại cuối khoảng.
- **Reduce → Total/Sum** cộng các giá trị **đã lấy mẫu trên đồ thị**, và có thể **không** đại diện số sự kiện toàn khoảng. Nó phụ thuộc step, số điểm, cách query đã tổng hợp và dữ liệu thiếu.

Ví dụ một query trả **requests/second** tại mỗi phút. Lấy `Total` của các giá trị request/s không tự biến thành “tổng request” nếu chưa tính đến độ dài từng bước thời gian và ngữ nghĩa phép tích phân. Với counter metrics Prometheus, để tính mức tăng trong khoảng, nên dùng `increase()` phù hợp thay vì cộng các điểm `rate()` sau khi được vẽ.

### 3.2. Chọn thời điểm và độ dài cửa sổ

Nếu báo cáo “phân bổ HTTP status **trong 1 giờ gần nhất**”, tất cả lát cần cùng cửa sổ 1 giờ. Nếu muốn dashboard time picker quyết định cửa sổ, có thể dùng macro thời gian **`$__range`** trong Grafana khi data source/query editor hỗ trợ.

Nhớ rằng:

- “Last 1 hour” là một cửa sổ **trượt** theo thời điểm hiện tại mỗi lần refresh.
- Một cửa sổ **tuyệt đối** giúp tái hiện kết quả của một incident cụ thể.
- Dữ liệu có thể không còn trong retention của backend.
- Một query `increase(...[1h])` được chạy dạng **Range** và Reduce Total có thể cộng nhiều **cửa sổ 1 giờ chồng lặp**, tạo kết quả sai.
- Với dashboard so sánh các khoảng, giữ định nghĩa cửa sổ và tập nhóm nhất quán.

## 4. Ví dụ Prometheus: cơ cấu HTTP status của checkout

Giả định ứng dụng instrument metric counter `http_server_requests_total`, với labels `service`, `environment` và `status`. Cần xác nhận tên metric và labels thực tế bằng Explore; chúng **không được Grafana tạo tự động**.

### 4.1. Query số request theo status trong khoảng chọn

Một PromQL dùng trong Grafana:

```promql
sum by (status) (
  increase(
    http_server_requests_total{
      service="checkout",
      environment="production"
    }[$__range]
  )
)
```

**Cấu hình dự kiến:**

1. Data source: Prometheus.
2. Query mode: **Instant** (đánh giá tại cuối khoảng được chọn).
3. Macro `$__range`: được Grafana nội suy thành độ dài khoảng đang xem; trong Prometheus UI thuần cần thay bằng khoảng cụ thể như `[1h]`.
4. Grouping: `sum by (status)` giữ nhãn status, cộng các instance khác nếu nguồn metric không bị trùng.
5. Visualization: **Pie chart**, mỗi status là một lát; dùng labels cho legend.

Nếu muốn cố định **1 giờ** bất kể time picker:

```promql
sum by (status) (
  increase(
    http_server_requests_total{
      service="checkout",
      environment="production"
    }[1h]
  )
)
```

Biểu thức tính tăng trưởng counter trong cửa sổ 1 giờ trước thời điểm đánh giá. Prometheus `increase()` xử lý counter resets và có thể **ngoại suy ở biên cửa sổ**, vì vậy kết quả không bắt buộc là số nguyên tuyệt đối. Khi làm báo cáo kiểm toán cần đếm chính xác từng sự kiện, không tự coi mọi kết quả `increase()` là số đếm giao dịch chính xác tuyệt đối.

### 4.2. Xác minh tổng và tỷ lệ trước khi vẽ

Dùng biểu thức tổng (bỏ phân nhóm):

```promql
sum(
  increase(
    http_server_requests_total{
      service="checkout",
      environment="production"
    }[$__range]
  )
)
```

Nếu các labels/status bao phủ dữ liệu đầy đủ, tổng số từ query này phải tương thích với **tổng mọi lát** query theo status. Cần kiểm tra:

- Có series **thiếu nhãn `status`** không? Có thể cần nhóm riêng “unknown” thay vì bỏ qua.
- Có nhiều metric/series đếm cùng một request theo nhiều bước pipeline không?
- Có nhãn làm số liệu bị **nhân đôi** khi scrape cùng một nguồn?
- Có các trạng thái/nhóm ngoài phạm vi quan tâm, như `201` hoặc `302`?
- Có giá trị âm/bất thường do counter bị sử dụng sai, instrumentation lỗi hoặc sự cố dữ liệu không?

**Một cảnh báo về màu:** status `500` màu đỏ trên Pie chart không có nghĩa Grafana đã tạo alert. Màu sắc của lát thường là cách phân biệt category; cảnh báo phải được cấu hình độc lập nếu cần.

### 4.3. Nếu muốn chia theo nhóm 2xx, 3xx, 4xx, 5xx

Nếu ứng dụng đã instrument nhãn `status_class` với các giá trị như `2xx`, `3xx`, `4xx`, `5xx`, có thể query trực tiếp:

```promql
sum by (status_class) (
  increase(
    http_server_requests_total{
      service="checkout",
      environment="production"
    }[$__range]
  )
)
```

Không giả định metric có nhãn `status_class` nếu chỉ thấy `status="200"`. Việc nhóm status code thành class cần được thực hiện **đúng và nhất quán** qua instrumentation, recording rules, query/transformations tương thích hoặc pipeline khác. Khi dùng Table để kiểm tra, đừng coi nhãn trống là một status class có nghĩa.

### 4.4. Một phép thử đơn giản bằng dữ liệu minh họa

Giả sử query trả các giá trị sau (đã được kiểm chứng là những phần của cùng tổng):

| status | requests trong 1 giờ |
|---|---:|
| `200` | 900 |
| `404` | 70 |
| `500` | 30 |

Trong Pie chart:

- Lát `200`: 90%.
- Lát `404`: 7%.
- Lát `500`: 3%.
- Tổng: 1.000.

Nếu panel chỉ còn hai lát `200` và `500`, chúng có thể hiển thị khoảng 96,8% và 3,2% vì **mẫu số lúc đó là 930**. Biểu đồ vẫn có vẻ đầy 100%, nhưng không còn đại diện toàn bộ 1.000 requests. Đây là lý do cần đối chiếu tổng và nhóm đã lọc.

## 5. Ví dụ Loki: phân bổ log theo level — chỉ khi level là một phân loại đầy đủ

Loki chứa **log lines** và **streams với labels**. Muốn vẽ Pie chart, cần một truy vấn trả về **giá trị số theo nhóm**, không phải các dòng văn bản thô.

Giả sử pipeline thực sự gắn nhãn `level` cho mọi log stream của `checkout`. Query sau tính số dòng log của mỗi level trong 1 giờ:

```logql
sum by (level) (
  count_over_time(
    {service_name="checkout"}[1h]
  )
)
```

Chạy query dạng phù hợp để lấy **một giá trị cho mỗi level** tại thời điểm mong muốn, rồi xác nhận output trong Explore. Cú pháp label `service_name` và `level` chỉ có ý nghĩa nếu chúng **có thật** trong Loki; nếu level nằm trong JSON log line thì cần parse/chuẩn hóa phù hợp trước khi tổng hợp.

### 5.1. Kiểm tra cơ cấu logs có chính xác không?

- Mọi dòng log cần thuộc **một level** theo schema, ví dụ `INFO`, `WARN`, `ERROR`, `DEBUG`.
- Các dòng **không có level** phải được phát hiện/ghi nhận, thay vì bị giấu.
- Log bị ghi lặp do collector/forwarder có thể làm count sai.
- Không so `ERROR` stream của một tenant với `INFO` của tenant khác rồi gọi là một quần thể.
- Chọn một khoảng thời gian thống nhất và kiểm tra retention/ingest delay.
- Không diễn giải “3% log là ERROR” thành “3% requests bị lỗi” khi một request có thể sinh nhiều log hoặc không sinh log nào.

### 5.2. Log count khác log rate

```logql
sum by (level) (
  rate(
    {service_name="checkout"}[5m]
  )
)
```

Query này trả **tốc độ log lines/giây** theo level. Nếu tất cả lát là tốc độ cùng cửa sổ/tại cùng mốc và được phân nhóm đúng, Pie chart cho biết **cơ cấu tốc độ log hiện tại**, không phải cơ cấu tổng logs trong 1 giờ.

Cả hai đều có thể dùng làm thành phần của một tổng **khác nhau**. Phải đặt tên panel cho đúng: “Phân bổ số log theo level trong 1 giờ” không tương đương “Tỷ lệ tốc độ logs theo level trong 5 phút”.

### 5.3. Khi nào không nên dùng Pie chart cho Loki?

- Khi mục tiêu là **đọc nội dung một log lỗi** → **Logs/Explore hoặc Table**.
- Khi muốn thấy **lúc nào lỗi tăng** → **Time series với count/rate theo level**.
- Khi muốn so **nhiều service** có tổng lượng logs rất khác nhau → **Bar chart/stacked bars**, hoặc nhiều panel cùng định nghĩa.
- Khi level không ổn định, log không được parse, hoặc thiếu một phần ingestion → chưa thể khẳng định dữ liệu là cơ cấu đầy đủ.

## 6. Tempo: số spans không tự đại diện cho số requests

Tempo lưu traces và spans; một trace có thể chứa nhiều spans thuộc các dịch vụ khác nhau. **Đếm spans theo service** không tương đương **đếm requests theo service**, vì mỗi request có thể tạo số spans khác nhau.

Ví dụ:

```text
Request A: checkout root span
  ├─ inventory span
  ├─ payment span
  └─ database span

Request B: checkout root span
  └─ database span
```

Nếu đưa số spans theo service vào Pie chart và đặt tên “Tỷ lệ request theo service”, người xem sẽ bị đánh lừa:

- Request A tạo nhiều spans hơn B.
- Một request đi qua nhiều dịch vụ, nên một trace có thể đóng góp vào nhiều nhóm service.
- Sampling có thể khiến một phần requests hoàn toàn không có trace.
- Một vài spans có thể không được ghi, hoặc attributes không đồng nhất.

**Nếu có metrics sinh từ traces** (ví dụ span metrics, service metrics hoặc TraceQL metrics tùy backend/phiên bản/cấu hình), chỉ dùng Pie chart khi đã chứng minh metric thật sự **đếm các đơn vị không chồng lặp trong cùng tập**. Có thể cần chỉ đếm root spans hoặc một loại operation được định nghĩa rõ, và điều chỉnh ảnh hưởng sampling. Chỉ có Tempo data source **không tự bảo đảm** đáp ứng các điều kiện đó.

Để điều tra sự cố, nên dùng Pie chart phân bổ request status từ metrics làm điểm tổng quan, sau đó **data links / Explore** mở logs trong Loki và traces trong Tempo để xem bằng chứng chi tiết.

## 7. Cấu hình Pie chart trong Grafana: kiểm tra đầu vào trước khi chỉnh màu

Tên menu có thể thay đổi theo phiên bản Grafana. Quy trình sau áp dụng cho workflow tạo **Pie chart panel** thông dụng.

### 7.1. Bước 1 — Xác nhận query và nhóm

1. Vào **Explore**, chọn đúng data source (Prometheus hoặc Loki khi tạo metric query), time range, service và environment.
2. Chạy query tạo **giá trị số cho từng nhóm** tại một mốc/cửa sổ được định nghĩa.
3. Quan sát **Table** hoặc dữ liệu thô: có bao nhiêu nhóm, giá trị, đơn vị và labels?
4. Tính/đối chiếu **tổng**; kiểm tra nhóm có trùng lặp hoặc bị mất không.
5. Ghi tên dữ liệu và quần thể trong tiêu đề dự kiến.

Nếu query không có dữ liệu, Pie chart không phải cách chữa lỗi. Cần xác định backend có dữ liệu, nhãn đúng và người dùng có quyền truy vấn.

### 7.2. Bước 2 — Tạo panel Pie chart

1. Trong dashboard thử, chọn **Add visualization** hoặc thao tác tạo panel tương ứng.
2. Chọn data source, dán query đã thử.
3. Chọn **Pie chart** làm visualization.
4. Với Prometheus, ưu tiên **Instant** khi expression trả kết quả đã tổng hợp cho toàn khoảng như `increase(...[$__range])`.
5. Tùy **Value options**, kiểm tra lựa chọn như **Show: Calculate** hoặc **All values**, **Calculation** và **Fields** theo UI đang dùng.
6. Đảm bảo mỗi category có **đúng một giá trị** và mỗi giá trị trở thành **đúng một lát**.
7. Trong **Inspect → Data**, so danh sách categories và số liệu trước/sau transformations.

**Điểm dễ sai:** query range trả mỗi status hàng chục điểm, rồi Pie chart dùng *Total* để cộng tất cả các điểm đã tính. Kết quả có thể không phải số request trong khoảng. Hãy ưu tiên query tạo **một tổng đúng theo khoảng** ngay từ backend, sau đó dùng phép hiển thị tối giản.

### 7.3. Bước 3 — Đặt legend, labels, tooltip

Cần bảo đảm người dùng biết **lát nào là nhóm nào**, nhất là khi màu thay đổi sau khi xuất hiện nhóm mới.

| Tùy chọn | Khuyến nghị theo mục đích |
|---|---|
| **Title** | Nêu quần thể, phân nhóm và khoảng: “Checkout requests by HTTP status — last 1h” |
| **Legend** | Hiển thị tên nhóm có ý nghĩa; nếu có thể, kèm giá trị và % |
| **Tooltip** | Cho phép xem giá trị thực cùng tỷ lệ, đúng đơn vị |
| **Slice labels** | Chỉ bật khi vẫn đọc được; nhiều lát nhỏ nên giảm chữ trên hình |
| **Pie/Donut** | Donut giúp để khoảng giữa hoặc nhấn ý nghĩa tổng khi thiết kế phù hợp; không đổi ngữ nghĩa |
| **Sort** | Sắp xếp nhất quán theo giá trị hoặc category nếu phù hợp nhu cầu |
| **Color** | Dùng màu ổn định theo nhóm quan trọng, tránh chỉ dựa màu để phân biệt |
| **Unit** | Requests, log lines hoặc đại lượng đã được định nghĩa; không trộn đơn vị |
| **Description** | Ghi mẫu số, cách tính, khoảng thời gian và quy tắc Other/Unknown |

Không coi tỷ lệ của một lát là “SLO đã đạt” nếu tỷ lệ ấy không đúng định nghĩa SLI. Pie chart nên diễn tả phân bổ, không thay thế một panel error ratio có ngưỡng rõ ràng.

### 7.4. Bước 4 — Xử lý nhóm quá nhiều hoặc quá nhỏ

Pie chart với 20–30 lát mỏng rất khó so sánh. Khi gặp nhiều category:

- Cân nhắc **nhóm theo class** hợp lệ như 2xx/3xx/4xx/5xx nếu mỗi status thuộc đúng một class.
- Dùng **Other** với giá trị tính từ tổng đầy đủ trừ các nhóm hiển thị, bảo đảm không âm và không đếm trùng.
- Tạo **Table** cho chi tiết nhóm nhỏ và **Bar chart** cho xếp hạng.
- Tránh tự ẩn lát nhỏ rồi vẫn đặt tên panel “toàn bộ requests”.

Giới hạn số lát như **5–7 nhóm** là một gợi ý khả năng đọc, **không phải quy tắc kỹ thuật cố định của Grafana**. Đích thực tế là người trực nhận diện đúng nhóm và phần trăm mà không phải đoán màu hoặc cố đọc lát quá hẹp.

### 7.5. Bước 5 — Save và readback

1. Lưu panel/dashboard theo giao diện phiên bản đang dùng.
2. Tải lại dashboard; kiểm tra query, data source UID, time range, value options, legend, color và transformations.
3. Thử dashboard variables như `service` hoặc `environment`; xác nhận mẫu số thay đổi như chủ đích.
4. Mở bằng tài khoản người xem thực tế để kiểm tra quyền dashboard/data source.
5. Nếu dashboard được quản lý bằng **provisioning/GitOps**, đưa cấu hình vào nguồn có kiểm soát và xác minh lại sau triển khai.

Cấu hình Pie chart nằm ở **lớp visualization**. Save không tự lưu kết quả metric/log/trace dài hạn, không tự tăng retention và không tạo alert rule.

## 8. Đọc data frames và dùng transformations một cách thận trọng

Một Pie chart có thể nhận dữ liệu với nhiều hình dạng khác nhau. Cần quan sát **dữ liệu thực do data source/plugin trả về**, không chỉ nhìn hình.

### 8.1. Một giá trị cho mỗi series

Prometheus `sum by (status) (increase(...))` dạng Instant có thể trả nhiều series gắn label `status`. Mỗi series có một giá trị, là một ứng viên cho một lát. Grafana thường có thể hiển thị các series đó nếu Value options được cấu hình phù hợp.

### 8.2. Một bảng hai cột

Một nguồn SQL/CSV tương thích có thể trả bảng khái niệm:

| status | requests |
|---|---:|
| 200 | 900 |
| 404 | 70 |
| 500 | 30 |

Tùy khả năng plugin và Value options, có thể cần chọn **All values** hoặc transformation để mỗi hàng số gắn với category đúng. Hãy xem tên lát, không chỉ giá trị; nếu cả ba lát có cùng nhãn `requests` mà không phân biệt status, trình bày chưa đạt.

Ví dụ SQL minh họa để tính các nhóm từ một bảng sự kiện, nếu thực sự tồn tại dữ liệu và adapter SQL tương thích:

```sql
SELECT
  http_status,
  COUNT(*) AS request_count
FROM requests
WHERE service = 'checkout'
  AND environment = 'production'
  AND occurred_at >= :start_time
  AND occurred_at < :end_time
GROUP BY http_status
ORDER BY request_count DESC;
```

**Lưu ý:** `:start_time` và `:end_time` là **tham số khái niệm**. Cú pháp placeholder/macros thật phụ thuộc database và Grafana SQL plugin. Nếu bảng `requests` chứa nhiều bản ghi cho một request hoặc dữ liệu đã qua JOIN 1-n, `COUNT(*)` có thể đếm sai. Phải xác định một hàng đại diện cho một đơn vị được tính.

### 8.3. Dữ liệu range có nhiều điểm

Nếu panel nhận:

| Time | status | rate (requests/s) |
|---|---|---:|
| 10:00 | 200 | 100 |
| 10:01 | 200 | 120 |
| 10:00 | 500 | 4 |
| 10:01 | 500 | 10 |

Việc cộng tất cả các giá trị rate của mỗi status bằng transformation **không tự là** “số request trong hai phút”, vì rate là một tốc độ và phụ thuộc step/cửa sổ rate. Cần định nghĩa tổng qua thời gian tại backend (ví dụ `increase()` với counter) hoặc một phép tính tích phân có phương pháp đúng, chứ không dùng tùy tiện `Reduce → Total`.

### 8.4. Transformations có thể gây mất nhóm hoặc đếm trùng

| Transformation hoặc thao tác | Có thể gây vấn đề gì? | Cách kiểm tra |
|---|---|---|
| **Labels to fields** | Nhãn nhóm thành field nhưng thay đổi shape, tạo nhiều cột giá trị | Xem cột nào sẽ thành lát |
| **Group by** | Gom không đúng khóa làm mất hoặc trộn category | Kiểm tra tổng trước/sau |
| **Join by field** | Join 1-n làm tăng hàng/nhân bản giá trị | Kiểm tra khóa có duy nhất không |
| **Reduce** | Lấy Last/Mean/Total không phù hợp định nghĩa khoảng | Đối chiếu query nguồn |
| **Filter fields/values** | Loại một nhóm khỏi mẫu số mà không đổi mô tả | Tính lại tổng và xác định phần bị loại |
| **Organize fields** | Đổi tên/ẩn category hoặc field số | So tên lát sau biến đổi |
| **Sort/Limit/Top N** | Chỉ giữ nhóm cao nhất, có thể làm tỷ lệ lại thành 100% | Hiện Other hoặc đổi cách đọc |

**Nguyên tắc:** một transformation chỉ được giữ khi bạn giải thích được **vì sao tổng vẫn đúng**, không chỉ vì hình tròn nhìn rõ hơn sau khi đổi shape.

## 9. Giá trị 0, âm, null và không có dữ liệu

### 9.1. Tổng bằng 0

Nếu trong một khoảng không ghi nhận request nào, một tập giá trị [0,0,0] có tổng bằng 0. Công thức `x_i / T` **không xác định** khi `T=0`. Không có phân bổ thật để vẽ.

Với dashboard vận hành, nên hiển thị trạng thái rõ như **“Không có request trong khoảng chọn”** khi có đủ bằng chứng quan sát; nếu backend không có series hoặc query lỗi, cần phân biệt trạng thái đó với việc hệ thống thật sự có 0 request.

### 9.2. Một category bằng 0

Một lát bằng 0 không có diện tích. Người xem có thể không thấy nhóm ấy dù nó nằm trong schema. Nếu sự vắng mặt của một nhóm quan trọng (ví dụ **0 lỗi 5xx**) là thông tin cần đọc, bổ sung **Table hoặc Stat** để hiển thị số 0 và nhãn rõ ràng.

Khi Prometheus không phát sinh series cho status chưa từng có, **absence khác số 0 đã được kiểm chứng**. Cần dựa vào counter tổng và chính sách instrumentation để suy luận, không tự tạo số 0 trong mọi trường hợp.

### 9.3. Giá trị âm

Một biểu đồ tròn không có ý nghĩa chuẩn cho “phần âm của tổng dương”. Nếu dữ liệu là số dư/thay đổi có thể âm, như lãi lỗ hoặc luồng vào-ra, nên dùng **Bar chart, Table, Time series** hoặc biểu diễn thích hợp với giá trị âm. Không tự lấy giá trị tuyệt đối để vẽ vì làm đổi ý nghĩa nghiệp vụ.

### 9.4. Null và No data

Null, series vắng mặt hoặc query error cần được xử lý theo nguồn gốc:

- **Query error:** cú pháp sai, timeout, data source/permission lỗi.
- **No data:** không có kết quả phù hợp với điều kiện và thời gian.
- **Null field:** giá trị không có hoặc phép ghép/parse tạo null.
- **0 hợp lệ:** nguồn thực sự đo/đếm được 0.

Không tự dùng “unknown=0” hay “healthy=100%” khi không có dữ liệu; điều đó tạo sự chắc chắn giả, đặc biệt trong lúc sự cố thu thập telemetry.

## 10. Đọc cơ cấu theo thời gian: Pie chart có giới hạn gì?

Một Pie chart là **ảnh chụp cơ cấu của một khoảng hoặc một thời điểm**. Nó không cho thấy rõ **lúc nào** tỷ lệ lỗi tăng hoặc một lát thay đổi.

Giả sử:

- Từ 10:00–10:59: tỷ lệ 5xx dưới 0,1%, trừ 10:25–10:30 tăng tới 30%.
- Pie chart của cả giờ cho thấy 5xx chiếm 3%.

Con số 3% có thể chính xác trong cả giờ nhưng **che một đợt outage ngắn nghiêm trọng**. Để điều tra sự cố, cần có Time series tỷ lệ lỗi theo từng cửa sổ nhỏ.

### 10.1. Chọn visualization theo câu hỏi

| Câu hỏi | Visualization thường phù hợp | Vì sao? |
|---|---|---|
| “Trong 1 giờ, HTTP status nào chiếm phần lớn?” | Pie/Donut nếu số nhóm ít | Nhìn cơ cấu một tổng |
| “Status nào có **số request** cao hơn?” | Bar chart | Dễ so độ dài các thanh và hạng mục nhỏ |
| “Tỷ lệ 5xx bắt đầu tăng lúc nào?” | Time series | Giữ chiều thời gian |
| “Mỗi thời điểm, thành phần 2xx/4xx/5xx thay đổi ra sao?” | 100% stacked time series hoặc bảng theo cửa sổ, khi cấu hình đúng | So cơ cấu qua các mốc thời gian |
| “Có bao nhiêu request mỗi loại trong từng khoảng?” | Stacked bar/time series theo số count | Thấy cả tổng và từng phần nếu cộng được |
| “Các nhóm nhỏ và giá trị chính xác là gì?” | Table | Đọc tên, số và phần trăm đầy đủ |
| “Log lỗi chứa thông tin gì?” | Logs/Explore | Xem nội dung sự kiện |
| “Request lỗi chậm ở span nào?” | Trace view trong Tempo | Xem quan hệ và thời lượng spans |

### 10.2. Tỷ lệ và quy mô tuyệt đối đều quan trọng

Hãy xét:

- Giờ A: 10 request, 1 lỗi ⇒ **10% lỗi**.
- Giờ B: 100.000 requests, 1.000 lỗi ⇒ **1% lỗi**.

Pie chart của giờ A cho lát lỗi lớn hơn về tỷ lệ, nhưng giờ B có **số lỗi tuyệt đối lớn hơn nhiều**. Cần đặt cạnh một Stat/Table của tổng lượng requests hoặc Time series throughput, không chỉ cho người trực nhìn tỷ lệ mà thiếu quy mô.

### 10.3. So nhiều Pie chart có thể khó đọc

Hai Pie chart cạnh nhau khó so lát nhỏ chính xác, nhất là khi tổng lượng và số nhóm thay đổi. Nếu yêu cầu là so **trước/sau deploy**, nên cân nhắc:

- **100% stacked bar** cho tỷ lệ theo hai kỳ.
- **Grouped bar** cho số lượng theo category.
- **Table** với cột kỳ trước, kỳ sau, chênh lệch và phần trăm.
- **Time series** cho tỷ lệ lỗi hoặc counts theo thời gian.

Không phải câu hỏi “phân bổ” nào cũng nhất thiết cần biểu đồ tròn.

## 11. Cách dùng Pie chart có trách nhiệm trong dashboard điều tra sự cố

Một dashboard `Checkout Operations` có thể có bố cục:

```mermaid
flowchart TD
    A["Dashboard: Checkout Operations"] --> B["Stat: tổng requests và error ratio"]
    A --> C["Time series: RPS / HTTP 5xx ratio"]
    A --> D["Pie chart: phân bổ HTTP status trong khoảng chọn"]
    A --> E["Table: status, count, percent"]
    C --> F["Loki Explore: logs quanh thời điểm lỗi"]
    D --> F
    F --> G["Tempo: trace theo trace_id"]
    C --> G
```

Pie chart trả lời câu hỏi về **thành phần**, không thay thế các panel báo mức tải hoặc xu hướng. Bảng dữ liệu bên cạnh giúp người trực đọc nhóm nhỏ và kiểm tra tổng.

### 11.1. Quy tắc dùng variables

Nếu có variables `$service`, `$environment` hoặc `$cluster`:

1. Đảm bảo query áp bộ lọc phù hợp **đồng nhất cho mọi nhóm**.
2. Với Prometheus multi-select/*All*, dùng toán tử và interpolation đúng (ví dụ `=~"$service"` khi biến thực sự được cấu hình theo regex phù hợp).
3. Kiểm tra nhãn trong Prometheus có khác nhãn `service_name` của Loki không.
4. Nếu biểu đồ tên “Toàn hệ thống”, variable service không được âm thầm biến mẫu số thành “một service”.
5. Sau khi chuyển biến, đọc lại **tổng và các nhóm** trong Inspect → Data.

### 11.2. Liên kết tín hiệu khi điều tra

Khi lát `500` tăng tỷ trọng:

- Dùng query/Time series xác định **mốc thời gian** tăng lỗi.
- Mở Loki trong Explore với time range và service phù hợp để đọc các log lỗi.
- Nếu log chứa trace ID và Tempo còn lưu trace đó, dùng **derived field/data link** mở trace.
- Kiểm tra quyền truy vấn data source cho người dùng mục tiêu; các links cần chạy được với tài khoản thực tế.

Không suy luận “lát 500 lớn lên nghĩa database hỏng”: Pie chart chỉ mô tả **phân bổ kết quả HTTP**, không xác định nguyên nhân của lỗi.

### 11.3. Phân quyền và provisioning

Cần kiểm tra:

- Dashboard và folder có quyền xem/sửa đúng vai trò.
- Data source Prometheus/Loki/Tempo được truy vấn trong đúng tenant và scope.
- Query, time range, variables, value options, legend và transformations được lưu.
- UID dashboard/data source ổn định khi deploy qua môi trường khác.
- Thay đổi từ UI không bị **provisioning/GitOps** ghi đè ngoài quy trình review.
- Không đưa API token, mật khẩu hoặc thông tin nhạy cảm vào dashboard JSON hay mô tả panel.

Pie chart không tạo tự động alert rule; nếu tỷ lệ 5xx cần cảnh báo, cần định nghĩa **SLI/SLO và alert logic riêng**, bao gồm cách xử lý *No data* và thời gian duy trì điều kiện.

## 12. Quy trình kiểm tra Pie chart khi tỷ lệ có vẻ bất thường

### Bước 1 — Xác định câu hỏi và mẫu số

Hỏi: “Biểu đồ đang chia tổng **cái gì**?” Nếu câu trả lời không cụ thể hơn “số liệu Grafana”, dừng lại và xác định lại query.

### Bước 2 — Mở Explore và ghi dữ liệu theo nhóm

Chạy query tương ứng, xác minh:

- Data source và tenant.
- Thời gian bắt đầu/kết thúc.
- Đơn vị (requests, logs, bytes).
- Nhãn nhóm.
- Các giá trị không âm.
- Tổng số và những nhóm bị thiếu.

Với Prometheus, đối chiếu query nhóm và query tổng. Với Loki, đối chiếu count tất cả logs với count theo level. Không dùng một query log lines thô để suy ra phần trăm tổng request.

### Bước 3 — Dùng Query inspector

Kiểm tra **query thực thi**, macro `$__range` sau khi nội suy nếu UI hiển thị, Instant/Range, step, số điểm, lỗi và thời gian truy vấn. Nếu panel thay đổi theo time range, xác định đó là thay đổi dữ liệu hay thay đổi chế độ Reduce.

### Bước 4 — Inspect → Data

Xác nhận **mỗi lát lấy từ field/series nào**. Ghi:

- Category labels và giá trị.
- Có nhiều giá trị theo time cho cùng category không?
- Có transformations nào nhân bản, lọc hoặc Reduce không?
- Tổng sau transformations có bằng tổng trước transformations không?
- Có series thiếu status/level hoặc nhóm “unknown” không?

### Bước 5 — Kiểm tra các trường hợp biên

Thử khoảng có tổng lớn, khoảng ít event, tổng 0/không series và một trường hợp query lỗi (trong lab phù hợp). Khi thiếu dữ liệu, không được trình bày “100% healthy” chỉ vì một lát duy nhất còn hiển thị.

### Bước 6 — Kiểm tra người đọc

Cho người vận hành trả lời: “lát đỏ có bao nhiêu request?”, “phần trăm tính trên tổng nào?”, “có status không hiển thị không?”, “lỗi bắt đầu lúc nào?”. Nếu họ không trả lời được câu cuối chỉ từ Pie chart, đó là **giới hạn tự nhiên** của chart, không nhất thiết là lỗi; cung cấp Time series/drill-down phù hợp.

## 13. Bài thực hành: từ HTTP counter đến Pie chart kiểm chứng được

**Điều kiện:** có Grafana, Prometheus data source và quyền tạo/sửa dashboard thử. Loki và Tempo là phần mở rộng nếu hạ tầng đã ingest dữ liệu. Metric và nhãn mẫu phải được thay bằng tên thực trong môi trường học.

### Phần A — Xác nhận nhóm là các phần của một tổng

1. Trong Explore, tìm counter HTTP requests và nhãn status thực sự có.
2. Chọn cùng service, environment và time range (ví dụ Last 1 hour).
3. Chạy biểu thức `sum by (status) (increase(...[$__range]))` với metric thật, **Instant** ở cuối khoảng.
4. Chạy biểu thức tổng với cùng selectors và window.
5. Tạo bảng kiểm tra status, giá trị, tỷ lệ trên tổng, và xác minh các nhóm không chồng lặp.
6. Ghi chú nếu có status thiếu nhãn, counter reset, hay query trả giá trị ngoại suy.

### Phần B — Cấu hình panel và đối chiếu

1. Tạo Pie chart panel từ query đã xác minh.
2. Chọn Value options để mỗi status có đúng một lát; quan sát kết quả bằng **Inspect → Data**.
3. Hiển thị label, giá trị và phần trăm trong legend/tooltip khi UI hỗ trợ.
4. Tạo Table cạnh đó có cùng giá trị theo status và kiểm tra tổng của các lát.
5. Thử chuyển query từ **Instant** sang **Range**, rồi quan sát sự khác nhau khi chọn Reduce; giải thích vì sao Total của các mẫu rate/range không tương đương count toàn khoảng.
6. Hoàn tác về query và configuration đúng mục tiêu, lưu dashboard rồi tải lại.

### Phần C — Thử lọc category và biến

1. Nếu có nhiều status, cố ý lọc chỉ một số nhóm trong panel thử.
2. So tổng hiển thị với tổng gốc và nhận ra tỷ lệ các lát được **chuẩn hóa lại** theo tập còn lại.
3. Khôi phục nhóm bị thiếu, hoặc bổ sung Other theo tổng chính xác nếu có yêu cầu.
4. Thử thay `$service` hoặc `$environment`, xác định mẫu số có đổi không.
5. Thử time range có ít/không có requests và ghi trạng thái phù hợp, không tự biến No data thành 100%.

### Phần D — Mở rộng Loki và Tempo

1. Với Loki có nhãn `level`, chạy metric query `count_over_time()` theo level; kiểm tra không có dòng log nào bị bỏ sót hoặc đếm trùng.
2. Thử biểu diễn log lines thô bằng Logs/Explore thay vì Pie chart và giải thích khác biệt.
3. Nếu Tempo có traces, mở một trace nhiều spans và giải thích vì sao số spans không thể mặc định làm Pie chart tỷ lệ requests.
4. Từ dashboard hiện tại, thử link mở Loki và Tempo để điều tra nguyên nhân nhóm HTTP 5xx tăng.

### Bảng nghiệm thu

| Mã | Điều kiện đạt |
|---|---|
| **AC-01** | Nêu rõ **mẫu số, đơn vị, khoảng thời gian và tập đối tượng** của Pie chart |
| **AC-02** | Chứng minh các nhóm **không chồng lặp và đủ bao phủ** tổng cần phân tích |
| **AC-03** | Đối chiếu tổng các lát với tổng query và giải thích chênh lệch nếu có |
| **AC-04** | Phân biệt Instant query tổng hợp theo khoảng với Range query và phép Reduce trên mẫu |
| **AC-05** | Pie chart hiển thị đúng tên nhóm, số lượng và tỷ lệ; Table giúp kiểm chứng |
| **AC-06** | Nhận diện lỗi Top N/bỏ nhóm làm thay đổi mẫu số, có chính sách Other minh bạch |
| **AC-07** | Xử lý tổng bằng 0, No data, null và query error mà không biểu diễn “100% healthy” giả |
| **AC-08** | Giải thích khi nào cần dùng Bar chart, Table hoặc Time series thay vì Pie chart |
| **AC-09** | Dashboard hoạt động sau Save/readback, đổi variables và bằng quyền người dùng mục tiêu |
| **AC-10** | Khi mở rộng Loki/Tempo, không nhầm log count/span count với request count |

## 14. Checklist trước khi bàn giao Pie chart

- [ ] Tên panel nêu rõ “phân bổ **cái gì**”, theo nhóm nào và trong khoảng nào.
- [ ] Các lát thuộc **cùng một tổng** và có cùng đơn vị.
- [ ] Tập nhóm **không giao nhau**, không bị đếm trùng.
- [ ] Không bỏ nhóm quan trọng, hoặc nhóm Other được **tính từ tổng đầy đủ**.
- [ ] Có mẫu số hợp lệ **lớn hơn 0**, không có giá trị âm hay không xác định.
- [ ] Đã kiểm tra query **Instant/Range** và phép Reduce không cộng sai các cửa sổ chồng lặp.
- [ ] Đã đối chiếu **tổng của các lát** với một query/tập dữ liệu độc lập cùng định nghĩa.
- [ ] Số lát ít và nhãn/legend/tooltip đủ rõ; không phải đoán lát nhỏ bằng màu.
- [ ] Những nhóm nhỏ quan trọng có thể đọc trong **Table** hoặc Bar chart.
- [ ] Có panel **Time series** nếu cần phát hiện lúc nào cơ cấu thay đổi.
- [ ] Đã kiểm tra 0, null, No data, query error và dữ liệu thưa.
- [ ] Khi thay variables/time range, mẫu số vẫn đúng với tiêu đề và mục tiêu.
- [ ] Nếu dùng Loki/Tempo, đã xác nhận **đơn vị thật**, sampling và cách đếm.
- [ ] Đã lưu/readback và kiểm tra quyền xem, UID data source và provisioning.

## 15. Câu hỏi tự kiểm tra

1. Khi nào một tập ba con số đủ điều kiện hiển thị thành ba lát Pie chart?
2. Vì sao không thể lấy “tổng log” và “số log ERROR” làm hai lát độc lập?
3. Tại sao biểu đồ chỉ hiển thị Top 3 service vẫn có thể cộng thành 100% nhưng gây hiểu lầm?
4. `sum by (status) (increase(counter[1h]))` dạng Instant khác gì `sum by (status) (rate(counter[5m]))` dạng Range khi dùng Pie chart?
5. Vì sao Reduce → Total trên các giá trị requests/s không tự là tổng requests?
6. Với ví dụ 900, 70, 30 requests, lát status 500 chiếm bao nhiêu phần trăm?
7. Khi query trả số log theo level ở Loki, điều gì cần đúng để gọi đó là cơ cấu mọi logs?
8. Vì sao một request tạo nhiều spans khiến việc dùng số spans theo service làm tỷ lệ requests không đáng tin?
9. Nếu một lát bằng 0 không có diện tích, nên hiển thị thông tin quan trọng đó bằng cách nào?
10. Khi tổng bằng 0, công thức tính tỷ lệ từng lát có xác định không?
11. Nếu cần thấy một đợt lỗi tăng mạnh trong 5 phút giữa một giờ, Pie chart của cả giờ có đủ không?
12. Khi nào Bar chart hoặc 100% stacked chart hỗ trợ so sánh tốt hơn Pie chart?
13. Cần kiểm tra gì khi đổi variable service làm danh sách lát biến mất hoặc tỷ lệ thay đổi?
14. Tại sao phần trăm trong Pie chart không tự xác nhận đã đạt SLO hay đã cấu hình cảnh báo?
15. Những bằng chứng nào nên lưu để người khác tái lập Pie chart trong Grafana?

## Ghi nhớ

**Chỉ chọn Pie chart khi các giá trị thực sự là những phần không chồng lặp của cùng một tổng, trong cùng phạm vi, đơn vị và khoảng thời gian.** Grafana có thể tự tính tỷ lệ lát trên tổng các giá trị được hiển thị, nhưng không thể tự chứng minh mẫu số đầy đủ, ngăn đếm trùng hoặc sửa ngữ nghĩa query.

Hãy kiểm tra **query → data frames → transformations → Value options → tổng các lát → nhãn và phần trăm**. Với metrics Prometheus, xác định đúng số đếm theo khoảng; với Loki, phân biệt log lines và log counts; với Tempo, không dùng spans làm đại diện requests nếu chưa chứng minh tính duy nhất và sampling. Khi mục tiêu là xếp hạng, đọc số chính xác hoặc tìm thời điểm biến động, **Table, Bar chart và Time series** thường phù hợp hơn. Một biểu đồ tròn có ý nghĩa phải giúp người trực hiểu **phần nào thuộc tổng nào**, chứ không chỉ nhìn đẹp.
