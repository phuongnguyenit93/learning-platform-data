# Đối chiếu panel với truy vấn gốc và số liệu kiểm chứng

> **Chương:** Hiển thị metric  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Phạm vi học tập:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Một panel Grafana có thể hiển thị giá trị rất thuyết phục: **125 req/s**, **2,4% HTTP 5xx**, **p95 latency 820 ms**. Nhưng người vận hành cần biết những con số ấy có **thực sự trả lời câu hỏi đúng** không. Một nhãn service bị bỏ trong `sum()`, một tỷ lệ tính bằng trung bình các tỷ lệ con, một Stat lấy **Max** thay vì **Last**, hoặc một override đổi đơn vị sai có thể làm dashboard đẹp nhưng không thể tin cậy. Sai lệch nhỏ giữa panel và Explore cũng có thể chỉ do **thời điểm đánh giá, step, độ rộng panel hoặc cửa sổ rate** khác nhau, không nhất thiết do Grafana tính sai.

Bài này cung cấp quy trình kiểm chứng có thể lặp lại: **đóng băng phạm vi → ghi query thực tế → kiểm tra dữ liệu nguồn → tính mẫu đối chứng → theo dõi transformations/reductions → đọc cấu hình visualization → so kết quả cuối**. Các ví dụ chủ yếu dùng Prometheus/PromQL, sau đó mở rộng sang Loki, Tempo và dashboard được quản lý bằng provisioning.

**Sau khi học, người học có thể:** giải thích vì sao số trên panel xuất hiện, đối chiếu query với Explore/Query inspector, kiểm tra Rate/5xx ratio/p95 qua số liệu mẫu, phân biệt Range–Instant–Both và các phép Calculate, phát hiện sai unit/time/labels/null/aggregation, chọn dung sai kiểm thử có ý nghĩa, ghi biên bản PASS/FAIL và cung cấp bằng chứng đủ để người khác kiểm tra lại.

## 1. “Panel đúng” phải đúng qua toàn bộ đường dữ liệu

~~~mermaid
flowchart LR
    A["Telemetry thực: counters, gauges, histograms"] --> B["Data source / PromQL"]
    B --> C["Request thật: labels, time, step, type"]
    C --> D["Response: series và samples"]
    D --> E["Expressions / panel transformations"]
    E --> F["Reduce / field options / overrides"]
    F --> G["Visualization: Stat / Time series / Table"]
    H["Số liệu kiểm chứng độc lập"] --> I{"Đối chiếu cùng scope và thời điểm"}
    C --> I
    D --> I
    E --> I
    F --> I
    G --> I
~~~

Một phép đối chiếu nên phân biệt **năm lớp bằng chứng**:

| Lớp | Câu hỏi | Bằng chứng |
|---|---|---|
| **Nguồn** | Chúng ta đang đo metric nào? Counter hay Gauge? Thu thập ra sao? | Tên metric, HELP/TYPE nếu có, nhãn, scrape status |
| **Truy vấn** | Grafana đã gửi biểu thức, labels, thời gian, step nào? | Query editor và **Inspect → Query** |
| **Kết quả** | Backend trả những series/giá trị nào? | Explore, Inspect → Data/JSON; bản CSV đã chọn đúng options |
| **Chế biến** | Query A/B, expressions, transformations, reductions làm gì? | Danh sách RefID, Debug transformation, Stat calculation |
| **Trình bày** | Giá trị thực được đổi thành nhãn, màu, đơn vị thế nào? | Standard options, overrides, value mappings, panel cuối |

**Không thể kết luận PASS chỉ bằng ảnh panel.** Ảnh cho thấy kết quả hiển thị nhưng không chứng minh nguồn, khoảng thời gian hay phép tính là đúng.

### Bốn kiểu lệch cần gọi đúng tên

1. **Lệch nguồn:** Panel dùng metric sai, data source khác hoặc nhãn environment sai.
2. **Lệch phép tính:** Cùng dữ liệu nhưng aggregation, rate, join hoặc mẫu số sai.
3. **Lệch lấy mẫu:** Cùng công thức nhưng evaluation time, range, step, histogram window khác.
4. **Lệch trình bày:** Raw value đúng nhưng Stat calculation, unit, decimals, field/override hoặc value mapping làm người xem hiểu sai.

Thứ tự chẩn đoán tốt nhất là tìm **lớp đầu tiên có sai khác**, không sửa màu/trục trước khi biết dữ liệu có chính xác hay không.

## 2. Đóng băng điều kiện trước khi so sánh

Nếu một kỹ sư mở dashboard lúc 10:20 và người khác chạy Explore lúc 10:27 với `Last 15 minutes`, họ đã lấy **hai tập thời gian khác nhau**. Với counter hoặc rate biến động nhanh, giá trị khác nhau là bình thường.

### Phiếu xác nhận điều kiện

| Thuộc tính | Ví dụ lab cần ghi |
|---|---|
| Dashboard UID và Panel ID | UID thực, Panel ID thực |
| Grafana version | Version hiện chạy, không suy từ hình UI |
| Data source name và UID | Prometheus staging; instance thật |
| Environment / Cluster / Service | `staging` / `stg-a` / `checkout` |
| Time range | **Absolute** 10:00–10:15 ở timezone đã chốt |
| Timezone hiển thị | UTC hoặc `Asia/Ho_Chi_Minh`, ghi rõ |
| Query RefID | `A` / `B` / `C`; cả Expressions nếu có |
| Query type | Range, Instant hay Both |
| Step / Min step / Max data points | Thông số **đã thực thi** từ inspector |
| Scrape interval | Ví dụ 15s, xác minh ở môi trường thật |
| Transformations | Loại và **thứ tự** |
| Calculation của Stat/Gauge | Last*, Last, Mean, Max, Total... |
| Field options | Unit, decimals, display name, value mapping |

Để làm lab, có thể dùng dữ liệu mẫu cố định thay cho Prometheus thật. Khi đó phải ghi **“số liệu giả lập để tính tay”**, không được trình bày nó như chứng cứ về một service đang chạy.

### Dùng một thời điểm đối chiếu có thể tái hiện

Ví dụ chọn 09:00–09:15 ngày thực hành theo múi giờ đã thống nhất, rồi so **mẫu tại 09:15**. Nếu muốn kiểm tra đúng một timestamp trong Prometheus, dùng **Instant query** tại timestamp đó hoặc query range có step chứa timestamp tương ứng. Đừng so “điểm cuối Range” với “Instant ở thời điểm hiện tại khác vài chục giây” rồi cho là sai phép tính.

## 3. Xác nhận query gốc và dữ liệu nguồn trong Explore

**Explore** phù hợp để chạy/đối chiếu PromQL độc lập với cấu hình hiển thị của một panel. Từ panel có thể dùng menu **Explore** (khi UI hỗ trợ) để mở query hiện tại trong Explore; hoặc sao chép biểu thức từ editor và chọn đúng data source.

### Quy trình kiểm tra một query

1. Mở panel cần nghiệm thu → **Edit** → ghi RefID và biểu thức trong query editor.
2. Mở **Explore**, chọn đúng **data source instance**; không chỉ nhìn tên “Prometheus” nếu hệ có nhiều instances.
3. Sao chép query hoặc dùng lệnh **Explore** từ panel; xác nhận legend/labels và macros được giữ đúng.
4. Chọn **cùng time range absolute**, timezone và query type.
5. Với Prometheus, xem cả **Table** (giá trị từng series tại mốc) và **Graph** (diễn biến).
6. Kiểm tra từng bộ labels `environment,cluster,service,instance,route,status`. Nếu mục tiêu là giá trị theo service, không được vô tình lấy số toàn cluster.
7. Ghi những series có mặt và những series biến mất, không điền tự động bằng 0.
8. Nếu Explore trả khác panel, mở **Inspect → Query** để xem biểu thức đã nội suy/step thực tế.

**Quan trọng:** Explore và panel có thể khác **độ rộng vùng vẽ, max data points, step và time alignment**. Khớp Query text chưa chứng minh hai request hoàn toàn tương đương. Cần xem request thật.

### Query editor không thay Query inspector

| Nơi xem | Cho biết |
|---|---|
| **Query editor** | Công thức người thiết kế cấu hình: thường chứa `$__rate_interval` hoặc dashboard variables |
| **Inspect → Query** | Request/response gửi lúc truy vấn, thường giúp xem macro và labels đã được nội suy |
| **Explore** | Kết quả query độc lập trong thời gian và data source được chọn |
| **Prometheus API** (nếu được phép) | Kết quả trực tiếp từ backend với biểu thức, timestamp/step tường minh |

Đừng nói “query gốc là `rate(...[1m])`” nếu panel editor thực tế chỉ lưu `rate(...[$__rate_interval])`; **`[1m]` có thể là giá trị macro sau nội suy trong một lần chạy cụ thể**.

## 4. Dùng Panel inspector đúng để tách raw và transformed

Trong Grafana, từ menu panel có thể chọn **Inspect**. Các tab thường gồm **Data**, **Stats**, **Query**, **JSON** và **Error/Notices** khi có lỗi. Tên/vị trí trong UI có thể thay đổi theo phiên bản hoặc loại visualization.

| Tab | Mục đích kiểm chứng |
|---|---|
| **Data** | Xem các data frames; trong Panel inspector thường **đã áp dụng transformations**. Có lựa chọn hiển thị dữ liệu trước/sau field options và bật/tắt transform khi UI hỗ trợ |
| **Query** | Đọc request/response và query thực tế gửi tới data source |
| **Stats** | Xem số lượng query, thời gian thực thi, lượng dữ liệu/rows |
| **JSON** | Xem panel JSON, data JSON, cấu trúc data frames, cấu hình field/transformations |
| **Errors/Notices** | Phát hiện lỗi plugin, lỗi query, cảnh báo về dữ liệu/transform |

### Tại sao “Inspect Data là raw” có thể sai?

Tài liệu **Panel inspect view** nêu **Data tab mặc định có thể cho dữ liệu đã qua transformations**; field options như overrides/value mappings không mặc định áp dụng. Do đó:

- Muốn biết **raw response**: xem kết quả query trước transformation, dùng lựa chọn tắt transformation nếu UI có, hoặc đối chiếu Explore/JSON nguồn.
- Muốn biết **output của pipeline**: bật transformation và xem Data sau khi xử lý.
- Muốn biết **số đang được vẽ**: kiểm tra thêm reducer, unit/overrides/value mappings và visualization.

Nếu bật **Formatted data**, dữ liệu CSV/display có thể được format theo field options; với unit Percent (0.0–1.0), `0.024` có thể được hiển thị thành `2.4%`. Đừng lấy chuỗi đã format làm raw số học.

### Debug từng transformation

Với các phép `Join by field`, `Labels to fields`, `Filter fields`, `Reduce`, `Add field from calculation`:

1. Mở danh sách **Transformations** trong panel editor.
2. Bật chức năng **Debug**/biểu tượng bug trên một transformation được hỗ trợ.
3. So **Input data frames** với **Output data frames** của bước đó.
4. Ghi số fields/rows/labels và tên field trước–sau.
5. Có thể dùng biểu tượng **eye** để tắt thử một bước trong lab, kiểm tra thay đổi, rồi bật lại.

Không đảo thứ tự transformation chỉ để biểu đồ trông giống query gốc: **thứ tự chính là một phần của định nghĩa dữ liệu**.

## 5. Range, Instant và Both: cùng PromQL, khác phép quan sát

Trong Grafana Prometheus query editor, các kiểu thường gặp:

| Type | Điều Grafana yêu cầu | Phù hợp |
|---|---|---|
| **Range** | Đánh giá PromQL nhiều lần theo `start/end/step` | Time series, xu hướng và mốc tăng giảm |
| **Instant** | Đánh giá PromQL **một lần** tại evaluation timestamp | Stat “giá trị hiện tại”, một dòng Table, Gauge |
| **Both** | Lấy cả range và instant results | Trường hợp cần vừa trend vừa giá trị hiện tại; cẩn thận nhiều frames |

Với cùng công thức `sum(rate(http_requests_total[5m]))`, Range cho một chuỗi các giá trị tại nhiều thời điểm; Instant cho một giá trị tại thời điểm đánh giá. Nếu end timestamp/step của range được căn chỉnh khác instant, **hai “điểm cuối” không nhất thiết có cùng timestamp**.

### Ví dụ dữ liệu đầu ra

Giả sử query theo service checkout trả:

| Mốc đánh giá | Requests/s |
|---|---:|
| 10:00:00 | 100 |
| 10:01:00 | 112 |
| 10:02:00 | 125 |
| 10:03:00 | 118 |

Một **Range** chứa bốn mẫu. Một **Instant** được đánh giá đúng 10:03:00 và cùng điều kiện query có thể trả `118`; Instant lúc 10:03:20 có thể khác vì cửa sổ 5 phút đã dịch chuyển.

**Both** có thể làm một Stat/panel nhận **hơn một frame** cho cùng metric. Khi đó phải kiểm tra field/reducer nào đang được dùng; không suy rằng nó tự chọn “Instant chính xác nhất”.

## 6. Đọc loại metric trước khi tính toán

Trong Prometheus, cùng là dãy số nhưng ý nghĩa **counter, gauge và histogram** rất khác.

| Loại | Ví dụ | Cách kiểm chứng hợp lý | Sai lầm phổ biến |
|---|---|---|---|
| **Counter** | `http_requests_total` | Tính `rate()`/`increase()` trên cửa sổ có mẫu hợp lệ | Vẽ raw counter rồi gọi là RPS |
| **Gauge** | `process_resident_memory_bytes` | Giá trị tại mốc, Mean/Max trong range có ý nghĩa | Dùng `rate()` như counter mặc định |
| **Classic histogram** | `http_request_duration_seconds_bucket`, `_sum`, `_count` | `histogram_quantile()`, hoặc `rate(sum)/rate(count)` cho mean | Lấy trung bình các p95 hoặc quên label `le` |
| **Native histogram** | Histogram sample của metric không có `_bucket` | Chọn hàm hỗ trợ native histogram theo backend/version | Dùng query classic histogram như thể mọi metric có `_bucket` |
| **Summary** | Quantile client-exported nếu có | Biết quantile thuộc target/window nào | Cộng/trung bình trực tiếp các summary quantiles |

### Phân biệt dữ liệu nguồn “up=0” và “không có series”

`up{job="checkout"} = 0` có thể chứng minh **target đang được Prometheus scrape nhưng scrape không thành công**. Nếu metric `up` không có series vì target không còn trong service discovery, không được gọi đó là `up=0`. Cần kiểm tra danh sách targets, scrape errors và dữ liệu retention.

Một panel “No data” có thể do query label không khớp, time range sai, query thất bại, Prometheus target biến mất hoặc transformation lọc hết frames. Không tự thay No data bằng 0 trước khi xác định nguyên nhân.

## 7. Kiểm chứng Traffic: từ counter thô tới requests/second

Giả sử **bộ dữ liệu giả lập lý tưởng**, không có reset, không thiếu scrape và các lần đo đúng hai đầu cửa sổ 5 phút:

| Metric `http_requests_total` | Lúc 10:00 | Lúc 10:05 | Hiệu |
|---|---:|---:|---:|
| checkout, HTTP 2xx/3xx/4xx/5xx gộp | 10.000 | 10.600 | +600 |
| checkout, HTTP 5xx riêng | 100 | 118 | +18 |

Phép tính tay **xấp xỉ trong điều kiện mẫu lý tưởng**:

~~~text
Thời gian: 10:05 - 10:00 = 300 giây
Tổng traffic = 600 / 300 = 2 requests/second
HTTP 5xx    = 18 / 300  = 0,06 errors/second
Error ratio = 18 / 600  = 0,03 = 3%
~~~

### PromQL mô tả cùng ý tưởng

~~~promql
sum by (environment, cluster, service) (
  rate(
    http_requests_total{
      environment="staging",
      cluster="stg-a",
      service="checkout"
    }[5m]
  )
)
~~~

Đối với 5xx:

~~~promql
sum by (environment, cluster, service) (
  rate(
    http_requests_total{
      environment="staging",
      cluster="stg-a",
      service="checkout",
      status=~"5.."
    }[5m]
  )
)
~~~

**Dữ liệu không phải metric được Grafana tạo sẵn.** Trong hệ thật có thể dùng nhãn `code` thay cho `status` hoặc metric tên khác; phải kiểm tra thông qua Explore và metadata.

### Vì sao kết quả thật có thể khác chính xác `2`?

Prometheus `rate()` dùng các samples trong range và thực hiện **extrapolation** tới hai đầu cửa sổ; nó cũng phát hiện và điều chỉnh **counter reset**. Với dữ liệu scrape không đều, mất samples hoặc có reset, `(giá trị cuối - đầu) / 300` chỉ là phép kiểm sanity, **không phải hàm `rate()` đầy đủ**.

**Kiểm chứng đúng:** Dùng phép tính tay để kiểm tra cỡ số và đơn vị, sau đó so với PromQL tại cùng evaluation timestamp và range window. Nếu khác đáng kể, kiểm tra scrape gaps, resets, extrapolation, labels và query step trước khi kết luận công thức sai.

## 8. Tỷ lệ lỗi HTTP 5xx: tổng tỷ số khác trung bình các tỷ số

KPI tỷ lệ lỗi theo service:

\[
\text{Error ratio} = \frac{\text{5xx request rate}}{\text{all request rate}}
\]

Khi tính cho **toàn hệ thống**, phải lấy **tổng tử số chia tổng mẫu số** trong cùng thời gian/tập population, không lấy trung bình đều các tỷ lệ theo service.

### Ví dụ số liệu đối chứng

| Service | Tổng requests trong 5 phút | Requests 5xx | Error ratio |
|---|---:|---:|---:|
| checkout | 1.000 | 10 | 1% |
| payment | 20 | 4 | 20% |
| **Toàn hệ thống** | **1.020** | **14** | **14/1020 ≈ 1,3725%** |

Hai cách tính:

~~~text
ĐÚNG (weighted by requests):
  (10 + 4) / (1000 + 20) = 14 / 1020 ≈ 0,0137255 = 1,37255%

SAI nếu muốn "tỷ lệ lỗi của mọi request":
  (1% + 20%) / 2 = 10,5%
~~~

Lấy trung bình 10,5% chỉ trả lời câu hỏi **“trung bình tỷ lệ lỗi theo hai dịch vụ, mỗi dịch vụ trọng số bằng nhau”**, không trả lời tỷ lệ lỗi của toàn bộ requests. Nó có thể là metric hợp lệ cho một mục tiêu phân tích khác, nhưng không thể dùng thay global error rate.

### PromQL tính global ratio

~~~promql
sum(
  rate(
    http_requests_total{
      environment="staging",
      status=~"5.."
    }[5m]
  )
)
/
sum(
  rate(
    http_requests_total{
      environment="staging"
    }[5m]
  )
)
~~~

### PromQL tính ratio riêng từng service

~~~promql
sum by (environment, cluster, service) (
  rate(http_requests_total{environment="staging",status=~"5.."}[5m])
)
/
sum by (environment, cluster, service) (
  rate(http_requests_total{environment="staging"}[5m])
)
~~~

**Lưu ý mẫu số:** Nếu query tổng chỉ lấy `status=~"2.."`, sẽ tính “5xx trên 2xx”, không phải “5xx trên tất cả”. Cần xác định rõ status nào nằm trong population đo lường, đặc biệt với HTTP client errors, retry, proxy, background jobs hoặc metrics được thu tại nhiều lớp.

### Tỷ lệ có thể bị mất series

Nếu không có series 5xx cho một service trong cửa sổ, numerator có thể trống; phép chia vector không tự cho 0. Nếu denominator bằng 0 hoặc không tồn tại, kết quả có thể vô hạn, NaN hoặc không có series tùy expression/inputs. Hãy kiểm tra query numerator và denominator **riêng** trước khi quyết định fallback, không gán tất cả missing thành 0%.

## 9. Đối chiếu Stat: cùng dữ liệu nhưng Reduce cho số khác

**Stat** hiển thị một hay nhiều giá trị tổng hợp từ series. Trong panel editor, các lựa chọn `Show` và `Calculation` quyết định cách tính số chính; một sparkline nếu có vẫn mô tả dữ liệu chuỗi. **Thay Calculation không sửa PromQL**, nhưng có thể đổi KPI đang được người xem hiểu.

Giả sử output Range error_ratio của checkout:

| Mốc | Ratio |
|---|---:|
| 10:00 | 0.010 |
| 10:01 | 0.040 |
| 10:02 | 0.070 |
| 10:03 | *null* |

Các phép giảm khác nhau:

| Calculation | Giá trị | Nếu Unit = Percent (0.0–1.0) |
|---|---:|---:|
| **Last** | null theo sample cuối | No value hoặc mapping của panel |
| **Last* (not null)** | 0.070 | **7%**, nhưng từ 10:02, không phải 10:03 |
| **Mean** trên ba giá trị số hợp lệ | 0.040 | 4% |
| **Max** | 0.070 | 7% |
| **Total** trên ba mẫu | 0.120 | 12%; **không phải tỷ lệ lỗi tích lũy của requests** |

Các giá trị minh họa là giả định tất cả mẫu hợp lệ có trọng số bằng nhau; xử lý null/NaN cụ thể còn phụ thuộc calculation/phiên bản. Điều quan trọng là phải **ghi rõ Calculation**.

### Last* không chứng minh “số hiện tại”

Vì `Last* (not null)` bỏ qua null/NaN, nó có thể hiển thị **giá trị hợp lệ cũ** khi sample cuối bị thiếu. Một Stat mang nhãn “Current HTTP 5xx” nhưng dùng Last* có thể đánh lừa người xem nếu thiếu telemetry kéo dài.

Giải pháp: theo dõi **freshness**/timestamp, query kiểu Instant khi cần và kiểm tra No data/target health. Không chỉ đổi sang Max hay Last* để làm panel hết dấu gạch ngang.

### Instant Stat và Range Stat cần kiểm tra khác nhau

- **Instant:** một giá trị tại evaluation timestamp; không cần giả định có nhiều mẫu để Reduce.
- **Range:** các mẫu trong khoảng; Stat tính một reduction như Last*/Mean/Max.
- **Both:** có cả instant/range frames; phải biết field nào được chọn, tránh đếm/vẽ trùng.

Khi cần một ô “error ratio hiện tại”, chọn Query type và calculation phù hợp với định nghĩa **hiện tại**. Khi cần “tỷ lệ lỗi trung bình của 15 phút qua”, phải định nghĩa phép tính và trọng số theo requests, không chỉ chọn Mean của các ratios rồi coi là toàn bộ requests.

## 10. Histogram: kiểm chứng p95 không chỉ bằng cách xem trục Y

Giả sử backend xuất **classic Prometheus histogram** `http_request_duration_seconds_bucket`. Để tính p95 theo service:

~~~promql
histogram_quantile(
  0.95,
  sum by (environment, cluster, service, le) (
    rate(
      http_request_duration_seconds_bucket{
        environment="staging",
        service="checkout"
      }[5m]
    )
  )
)
~~~

Trong classic histogram, buckets **cộng dồn**: bucket `le="0.5"` chứa **tất cả observations ≤0,5 s**, không chỉ từ bucket trước đến 0,5 s. Khi dùng `histogram_quantile()`, phải giữ label `le` trong aggregation. Đổi `sum by(service,le)` thành `sum by(service)` trước histogram_quantile sẽ làm mất thông tin bucket boundary.

### Kiểm chứng xấp xỉ p95 bằng bảng bucket

Một phân phối giả lập **100 request durations** trong cùng cửa sổ:

| Bucket `le` (s) | Cumulative count | Số request trong khoảng mới |
|---|---:|---:|
| 0.1 | 10 | 10 |
| 0.3 | 50 | 40 |
| 0.5 | 80 | 30 |
| 1.0 | 100 | 20 |
| +Inf | 100 | 0 |

Vị trí 95% là observation thứ **95**. Nó nằm trong bucket từ **0,5 đến 1,0 s**, vì tới 0,5 s mới có 80 request và tới 1,0 s có 100.

Theo nội suy tuyến tính dùng cho classic histogram:

~~~text
p95 ≈ lower_bound + (95 - previous_cumulative)
                      / (current_cumulative - previous_cumulative)
                      × bucket_width

    ≈ 0.5 + (95 - 80)/(100 - 80) × (1.0 - 0.5)
    ≈ 0.875 s = 875 ms
~~~

Đây là **ước lượng từ buckets**, **không phải p95 chính xác của 100 durations gốc**. Các bucket càng thưa thì sai số nội suy có thể lớn; một panel p95 ghi `875 ms` không chứng minh mọi thứ chính xác tới 1 ms.

### Hai bẫy p95 thường gặp

1. **Mean of p95:** Trung bình p95 của hai instances không bằng p95 chung; phải gộp **histogram buckets/observations** theo đúng phạm vi trước khi gọi histogram_quantile.
2. **Đơn vị metric:** Với `..._seconds_bucket`, output tính bằng **seconds**. Field unit cần đặt **seconds** để Grafana tự trình bày ms khi phù hợp; đừng lấy `0.875` rồi đặt Unit milliseconds khiến panel hiển thị `0.875 ms`.

Với **native histogram**, Prometheus có cú pháp khác: `histogram_quantile(0.95, sum by(service)(rate(metric[5m])))` khi backend đã hỗ trợ native histogram. Không mặc định mọi metric đều có classic buckets hoặc native histogram.

## 11. Đọc đúng labels, aliases, aggregation và danh tính series

Một dashboard có thể hiện hai đường cùng tên `checkout` nhưng thực chất là:

~~~text
{environment="staging",cluster="stg-a",service="checkout"}
{environment="production",cluster="prod-east",service="checkout"}
~~~

Nếu legend template chỉ để `{{service}}`, hai đường có **tên giống nhau**; người xem có thể kết luận chúng là cùng series.

### Checklist label identity

| Kiểm tra | Ví dụ |
|---|---|
| Data source | Staging Prometheus hay production Prometheus? |
| Scope | Environment/Cluster/Namespace/Job/Instance |
| Series identity | Cùng `service` nhưng có thêm `route`, `status`, `pod` không? |
| Aggregation | `sum by(service)` đã bỏ những label nào? |
| Legend | `{{service}}` có tạo tên trùng giữa cluster không? |
| Panel field matcher | Override byName có đang match đúng series được hiển thị không? |
| Query A/B | Hai RefIDs có xuất ra cùng tên service nhưng đại lượng khác nhau không? |

### Ví dụ về phép tổng hợp

~~~promql
# Toàn bộ staging theo từng service (gộp mọi cluster).
sum by (service) (
  rate(http_requests_total{environment="staging"}[5m])
)
~~~

~~~promql
# Tách theo cluster và service.
sum by (cluster, service) (
  rate(http_requests_total{environment="staging"}[5m])
)
~~~

Hai query này trả lời **hai câu hỏi khác nhau**. Nếu bảng đối chứng được ghi riêng theo cluster, không so trực tiếp từng hàng với query đã gộp cluster. **Số series khác nhau không tự là lỗi**, có thể là thiết kế aggregation.

**Cảnh báo về tên nhãn:** `status`, `code`, `service`, `service_name` không hoán đổi tự động. Metric Prometheus có thể dùng `code`, Loki có thể dùng `service_name`, Tempo có `resource.service.name`. Phải xác nhận mapping chứ không chỉ nhìn các nhãn hiển thị tương tự.

## 12. Thời gian, step và `$__rate_interval`: ba mức độ so sánh

Grafana điều chỉnh độ phân giải query theo **time range, max data points, panel width và min interval/step**. Với Prometheus, có các khái niệm khác nhau:

| Khái niệm | Mục đích | Có thể khác khi đổi viewport? |
|---|---|---|
| **Scrape interval** | Khoảng Prometheus lấy mẫu target | Không vì chỉ resize panel |
| **Query step** | Khoảng giữa hai thời điểm đánh giá trong range query | Có |
| **`$__interval`** | Macro tính khoảng thời gian theo range/độ phân giải | Có |
| **`$__rate_interval`** | Macro cửa sổ `rate()` đủ lớn dựa trên interval và scrape | Có |
| **Time range** | Đo khoảng nào trong lịch sử | Không do resize, nhưng end có thể được căn theo step |

Theo tài liệu Prometheus data source của Grafana:

~~~text
$__rate_interval =
    max($__interval + scrape_interval, 4 * scrape_interval)
~~~

Trong đó scrape interval là **Min step của query nếu có**, nếu không lấy từ cấu hình **Scrape interval của data source**. Ví dụ scrape interval là 15s và `$__interval=30s` thì:

~~~text
max(30s + 15s, 4 × 15s) = max(45s, 60s) = 60s
~~~

Khi `$__interval=120s`:

~~~text
max(120s + 15s, 60s) = 135s
~~~

Vậy cùng một biểu thức trong editor `rate(http_requests_total[$__rate_interval])` có thể được thay bằng `rate(...[1m])` hoặc `rate(...[2m15s])` tùy request cụ thể.

### Ba mức độ cần đối chiếu

1. **Định nghĩa metric:** Hai query có cùng công thức tính/labels không?
2. **Request thực tế:** Sau nội suy macros, có cùng `start/end/step/range selector` không?
3. **Kết quả hiển thị:** Cùng field/reducer/unit, có cùng raw sample và timestamp không?

Chỉ khi ba lớp tương thích mới nên đòi panel và Explore khớp **tới cùng độ chính xác hiển thị**.

### Không cố nâng Max data points vô hạn

Nếu thay panel rộng 1200 px bằng 400 px, Grafana có thể yêu cầu ít points hơn; đường có thể mượt/ít chi tiết và `$__rate_interval` cũng có thể thay đổi. **Tăng Max data points** không làm Prometheus có thêm scrapes chưa từng tồn tại, và có thể tăng tải backend/browser.

Khi cần nghiệm thu một KPI tại một thời điểm, ưu tiên **Instant query cùng timestamp, với cửa sổ rate cố định phù hợp** trong bài kiểm chứng độc lập. Không thay định nghĩa dashboard production chỉ để hình giống ảnh mẫu.

## 13. Dashboard variables: phải đối chiếu **sau nội suy**

Một truy vấn đọc được trong editor có thể là:

~~~promql
sum by (environment, cluster, service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

Trong query này, `environment`, `cluster` và `service` là **dashboard variables**, còn `$__rate_interval` là **Grafana macro**. Không có nghĩa backend nhận nguyên văn những ký tự trên.

### Ba cấu hình có thể làm thay đổi kết quả

| Trạng thái | Giá trị sau nội suy (minh họa) | Rủi ro |
|---|---|---|
| Một service | `service=~"checkout"` | Kết quả đúng một service nếu nhãn nguồn hợp lệ |
| Hai services | `service=~"(checkout\|payment)"` | Không được dùng matcher `=` với một regex nhiều giá trị |
| Include All | Pattern cho toàn bộ values hoặc Custom all value | Có thể mở rộng sang services không thuộc cluster nếu thiếu selector cha |

Trong bảng trên, ký hiệu `\|` trong bản trình bày biểu diễn dấu **OR** trong regex; kiểm tra chuỗi thực tế ở **Inspect → Query**, không dựa vào ví dụ định dạng. Với labels nhiều dấu chấm/gạch chéo, `:regex` giúp escape giá trị khi thích hợp.

### Ma trận biến tối thiểu

1. Chọn `environment=staging`, `cluster=stg-a`, `service=checkout`; kết quả chỉ được thuộc phạm vi này.
2. Chọn **checkout + payment**; số series và tổng traffic cần thay đổi đúng khi có dữ liệu.
3. Chọn **All**; xác minh All là “mọi service **trong cluster được chọn**”, không phải mọi service của tất cả environments.
4. Đổi cluster sang `stg-b`, chọn service không tồn tại; xem query có trả No data thay vì tự âm thầm chuyển sang production.
5. Kiểm tra Refresh/Variable dependencies: danh sách service còn đúng sau khi đổi environment/cluster không.

**Chú ý:** Biến dashboard **không phải bộ phân quyền**. Nếu backend cho phép truy vấn production, việc UI chỉ hiển thị staging không chứng minh người dùng không thể đọc dữ liệu production. Việc so sánh chỉ số đúng còn phụ thuộc quyền data source thực tế.

## 14. Expressions và transformations có thể đổi số trước khi vẽ

Một panel có thể có nhiều query `A`, `B` và một phép tính `C` hoặc nhiều transformations. Vì vậy query PromQL từng nhánh **không nhất thiết là con số cuối** trên panel.

~~~mermaid
flowchart TD
    A["Query A: tổng RPS"] --> E["Expression / Join"]
    B["Query B: HTTP 5xx RPS"] --> E
    E --> C["Math hoặc Add field from calculation: ratio"]
    C --> T["Filter / Reduce / Organize / Rename"]
    T --> U["Field options: percent, decimals, mappings"]
    U --> V["Stat, Table hoặc Time series"]
~~~

### Ví dụ panel tính tỷ lệ lỗi từ hai RefIDs

~~~text
Query A (total_rps) = 200
Query B (error_rps) = 3
Math expression C = $B / $A = 0,015
Display Unit Percent (0.0–1.0) = 1,5%
~~~

Nếu dùng **server-side Math expression**, phép chia thực hiện phía Grafana backend trên đầu ra các query/expressions. Nếu dùng **Join by field → Add field from calculation**, phép tính thuộc **pipeline transformations của panel**; input phải có hai numeric fields **trên cùng row và đúng khóa**.

**Đừng gán 0,015 trực tiếp cho query A** khi trong thực tế A chỉ trả 200. Cần ghi nguồn đúng: `C = B/A`, rồi mới đến field option đổi thành 1,5%.

### Phép biến đổi dễ làm số liệu lệch

| Bước | Biểu hiện | Cách đối chiếu |
|---|---|---|
| **Filter data by values** | Mất một số rows/samples | Đếm rows trước–sau và xem điều kiện Include/Exclude |
| **Filter fields by name** | Mất một số series/columns | Xem field names, regex và key fields |
| **Join by field** | Hàng bị nhân bản hoặc biến mất | Kiểm tra uniqueness của `environment,cluster,service,time` |
| **Merge series/tables** | Số fields/labels thay đổi | Xem schema đầu ra và danh tính series |
| **Reduce** | Nhiều timestamps còn một số | Ghi rõ Last*/Mean/Max/Total |
| **Add field from calculation** | Một cột tỷ lệ mới | Tính tay một row; kiểm tra chia 0 và type |
| **Organize fields by name** | Cột bị ẩn/đổi tên | Xem display name khác field kỹ thuật |
| **Sort / Limit / TopK** | Chỉ còn một nhóm hoặc vài đối tượng | Xác định phạm vi trước khi xếp hạng |

### Kiểm tra thứ tự

~~~text
Query A/B
  → Join theo khóa dịch vụ và thời điểm
  → Add field from calculation
  → Filter những hàng phù hợp
  → Organize fields, đơn vị, bảng
~~~

Nếu **Filter fields** loại `error_rps` trước phép chia, không còn tử số. Nếu **Reduce** từng field trước Join, bạn có thể vô tình tính tỷ lệ từ hai thời điểm không tương đương. Nếu **Join theo mỗi service** mà bỏ environment, checkout production và checkout staging có thể ghép sai.

### Có thay đổi đầu vào query không?

Các transformations thường được áp dụng trên **kết quả đã trả về để hiển thị**; chúng không tự giảm tải truy vấn ở Prometheus. Nếu bộ dữ liệu đầu vào sai hoặc quá lớn, nên sửa selector/aggregation ngay ở query khi có thể.

## 15. Chuẩn hóa đơn vị, số thập phân và threshold trước khi kết luận

Grafana **Standard options** và **Field overrides** có thể thay **cách hiển thị số** mà không đổi raw value. Một panel tưởng sai gấp 100 hoặc 1000 lần đôi khi chỉ do Unit.

| Raw value | Đại lượng thật | Unit phải hiểu | Ví dụ hiển thị đúng |
|---:|---|---|---|
| 125.7 | Requests/second | req/s hoặc ops/s tương đương | `125,7 req/s` |
| 0.024 | Tỷ lệ lỗi 0–1 | **Percent (0.0–1.0)** | `2,4%` |
| 2.4 | Tỷ lệ lỗi đã nhân 100 | **Percent (0–100)** | `2,4%` |
| 0.82 | Giây | **Seconds** | `820 ms` nếu auto scaling |
| 820 | Milliseconds | **Milliseconds** | `820 ms` |
| 1048576 | Bytes | **Bytes**, đúng hệ thang được chọn | ~`1 MiB` với đơn vị binary |

**Không nhìn “2,4%” và suy raw value là 2,4.** Nếu có value mappings hoặc formatted CSV, phải kiểm tra số nguồn và unit.

### Decimals không tăng độ chính xác

Một p95 được ước lượng từ histogram buckets có thể hiển thị `873,266 ms` nếu người thiết kế đặt nhiều chữ số thập phân. Điều đó **không làm dữ liệu chính xác tới microsecond**. Khi nghiệm thu, dùng dung sai theo loại metric, độ phân giải thời gian, histogram bucket và số lần scrape; **không chọn ngẫu nhiên dung sai ±0,00001** chỉ vì GUI hiển thị nhiều chữ số.

### Thresholds/value mappings không sửa giá trị gốc

- **Thresholds:** Dùng ngưỡng để đổi màu vùng/đường/Stat, không đổi giá trị `0.024`.
- **Value mappings:** Có thể biến `null` thành `No signal` hoặc `0` thành `Healthy` ở UI; cần kiểm tra mapping là mô tả đúng.
- **Overrides:** Có thể áp dụng đơn vị khác nhau cho field khác nhau; nếu matcher byName sai, một series có thể mang unit của series khác.
- **Display name/alias:** Tên field được hiển thị lại nhưng không tự đổi labels ở Prometheus.

Ví dụ chọn **Absolute threshold = 0.05** với Unit Percent (0.0–1.0) mới tương ứng ngưỡng 5% lỗi. Nếu đặt **Absolute = 5**, đó là 500% trên thang 0–1. Threshold mode **Percentage** được tính tương đối với range Min/Max của field, không tự là “SLO 5%”.

### Kiểm tra Value mapping trước khi copy số từ ảnh

Trong một số visualization, value mapping **bỏ qua định dạng unit/decimals thông thường** để hiển thị text như `Healthy`, `Degraded`. Một bảng có chữ Healthy không phải chứng cứ numeric ratio bằng 0. Để làm đối chứng, tạm xem dữ liệu numeric raw cùng cấu hình mappings thay vì suy giá trị qua màu/text.

## 16. Mỗi loại panel cần một phép đối chứng khác nhau

| Visualization | Điều panel làm nổi bật | Đối chứng nên dùng |
|---|---|---|
| **Time series** | Giá trị theo từng mốc | Query Range cùng start/end/step, kiểm tra labels và tooltip |
| **Stat** | Một value từ query/reducer | Query Instant hoặc kết quả Reduce rõ ràng; so Calculation |
| **Gauge / Bar gauge** | Số và thang Min/Max, threshold | Raw số, Unit, Min/Max và phép Reduce |
| **Table** | Rows/fields và phép ghép | Cùng data frame, tên cột, kiểu số, transformations và sort |
| **Heatmap** | Mật độ/phân phối qua bins | Bucket counts, bucket width, chế độ query/format, Time |
| **Histogram** | Phân bố observations, bins | Dữ liệu quan sát/buckets sau chuyển đổi, không so một cột bin với p95 |
| **Bar chart** | So sánh các category | Numeric raw per category, sort/stack và filter |

### Time series bị stack vẫn có thể chứa các đường raw đúng

Nếu dùng **Stack series**, vùng trên cùng của stack thể hiện tổng giá trị tích lũy của các series. Đừng đọc **đỉnh của vùng payment** như chính requests/s của payment nếu bên dưới còn checkout đã stack. Đối chứng cần đọc **giá trị của series trong tooltip** (và total nếu hiển thị), không chỉ vị trí pixel.

### Table có thể hiển thị một dữ liệu đã tổng hợp nhiều lần

Ví dụ query nguồn trả theo `service,route`; transformation `Group by service` tính Mean p95 theo route. Kết quả Table không còn là p95 histogram toàn service nếu đã **Mean của các p95 route**. Khi cần global p95, phải gộp buckets đúng từ nguồn. Chỉ vì bảng có cột `p95` không có nghĩa là một quantile hợp lệ cho population chung.

### “Đúng hình” vẫn có thể sai ý nghĩa

Biểu đồ Area, Bars, Heatmap và Gauge đều có thể trực quan hóa cùng một number nhưng truyền **thông điệp khác nhau**. Một Gauge 100% đầy với raw `0.8` có thể đúng nếu max=1, nhưng nếu max=100 thì chỉ đầy 0,8%; phải ghi Min/Max và unit.

## 17. No data, null, zero, NaN và dữ liệu cũ

Đây là lớp kiểm thử mà dashboard SRE không được bỏ qua.

| Trạng thái | Ví dụ | Không được kết luận | Cách kiểm chứng |
|---|---|---|---|
| **0 hợp lệ** | Query trả `0` tại timestamp đã đánh giá | “Không có telemetry” | Xem series/labels/time có thật |
| **Null sample** | Time series có một khoảng trống | “Tổng requests = 0” | Xem raw frames, missing scrapes |
| **No series** | Query Prometheus trả vector rỗng | “Service healthy” | Kiểm tra selector, time range, target discovery |
| **NaN/Inf** | Chia 0 hoặc dữ liệu histogram lỗi | “Giá trị 0%” | Xem tử/mẫu, type và phép toán |
| **Stale data** | Stat Last* lấy sample cách đây nhiều phút | “Đó là số hiện tại” | Kiểm tra timestamp cuối, freshness |
| **Query error** | Timeout/permission denied | “Zero traffic” | Inspect Errors/Notices, logs data source |
| **Transformation lọc hết** | Raw có rows, output 0 rows | “Prometheus không có dữ liệu” | Debug transformations, tắt thử bước lọc |

### Không dùng fallback 0 vô điều kiện

Một số người thêm `or vector(0)` vào PromQL để Stat không hiện No data. Cách này có thể thay đổi **nhãn và ngữ nghĩa**; một vector không labels không tự thay thế mỗi service bị thiếu. Khi telemetry hỏng, một fallback 0 có thể khiến bảng tỷ lệ lỗi trông “khỏe” sai thực tế.

Chỉ áp dụng fallback khi đã chứng minh:

1. Có mẫu số hợp lệ và target được scrape đúng.
2. Không có numerator nghĩa là thật sự 0 lỗi theo instrumentation.
3. Quy tắc vector matching theo labels đúng cho từng service/cluster.
4. Đã có một cơ chế riêng phát hiện telemetry missing/stale.

### Cần timestamp thật để phân biệt cũ/mới

Một Stat hiển thị `2,4%` nhưng không có timestamp không chứng minh dữ liệu vừa mới thu. Kết hợp kiểm tra latest sample timestamp, freshness metric (nếu có), trạng thái scrape và các cấu hình lookback/staleness tại Prometheus phù hợp; không chỉ dựa vào việc dashboard auto-refresh mỗi 30 giây.

## 18. Đối chiếu với Loki và Tempo: bằng chứng chéo, không thay KPI

Grafana có thể liên kết metrics với logs (Loki) và traces (Tempo). Khi metric p95 hoặc 5xx ratio tăng, logs/traces giúp tìm **nguyên nhân**, nhưng chúng không tự là nguồn để tính số requests tổng thể.

### Một kịch bản điều tra

1. Panel Prometheus cho checkout `error_ratio=0.065` (6,5%) tại một thời điểm.
2. Xác minh query 5xx/total và labels, time range.
3. Mở **Loki** trong cùng khoảng, lọc `service`/`environment` theo nhãn thật.
4. Nếu log có `trace_id` hợp lệ, mở **Tempo** và xem traces tương ứng.
5. Đối chiếu route, upstream dependency, deployment annotations, status codes để giải thích spike.

Ví dụ LogQL:

~~~logql
{environment="staging", service_name="checkout"} |= "timeout"
~~~

**Lưu ý:** `service_name` chỉ dùng khi đó là **stream label thật** trong Loki. Nếu tên service nằm trong JSON body thì cần parse/selector tương ứng. Một log line có từ `timeout` không nhất thiết là một HTTP 5xx request.

### Vì sao không lấy số log lỗi chia tổng requests?

- Một request có thể sinh **nhiều log lines** hoặc không có log nào.
- Một trace có thể bị **sampling**, mất spans hoặc hết retention.
- Metrics có thể đo tại proxy, app, database với population khác.
- Logs/traces có thể ingest trễ hơn hoặc có timezone khác.
- Correlation link/exemplar có thể dẫn tới một trace **đại diện**, không phải toàn bộ phân phối.

Vì vậy, **Prometheus query/metric definition** vẫn là nguồn để chứng minh error ratio của population đã định nghĩa. Loki và Tempo là **bằng chứng bổ sung để chẩn đoán nguyên nhân**, không thay thế phép kiểm tổng hợp chỉ số.

### Exemplars

Nếu Prometheus metric và Grafana panel hỗ trợ **exemplars**, điểm biểu đồ có thể liên kết tới trace ID mẫu. Đây là cách hiệu quả để xem một ví dụ của request chậm, nhưng **không chứng minh percentile đã tính đúng**, cũng không bảo đảm trace còn trong Tempo.

## 19. Chênh lệch chấp nhận được: tránh so “bằng mắt”

Kiểm chứng cần đặt **tiêu chí định lượng**, nhưng không có một ngưỡng dung sai chung cho mọi metric.

### Phân loại sai khác

| Loại so sánh | Kỳ vọng | Dung sai cần cân nhắc |
|---|---|---|
| **Cùng raw number, cùng timestamp, cùng query** | Giá trị số gần như trùng (trong giới hạn floating-point) | Sai số số học rất nhỏ, nhưng không dùng display rounding |
| **Raw ratio vs formatted percent** | `0.024` ↔ `2,4%` | Đúng hệ số 100, theo decimals UI |
| **Rate thủ công vs `rate()`** | Cùng xu hướng và cỡ số | Sai số do extrapolation, missing samples, resets |
| **p95 histogram vs ước lượng tính tay** | Khớp cách nội suy khi cùng buckets/window | Sai số do bucket interpolation và độ chính xác |
| **Stat Last* vs Instant khác timestamp** | Có thể khác; phải so cùng thời điểm | Không lấy một dung sai số để che lệch thời gian |
| **Panel resized khác step** | Có thể đổi số mẫu và đường vẽ | Cần so request/step trước khi đánh giá giá trị |

### Ví dụ tiêu chí nghiệm thu theo metric

Với **error ratio 0–1** trong bộ số liệu giả lập cố định, nếu kết quả đúng toán là `0.03` thì panel unit Percent phải hiển thị khoảng **3,0%** theo decimals đã đặt. Với p95 histogram, chỉ yêu cầu phép tính trả đúng ước lượng từ bucket trong mô hình giả lập (ví dụ 0,875 s); **không** đặt yêu cầu “bằng chính xác p95 raw durations” vì histogram đã làm mất độ chi tiết.

Đối với dữ liệu thật, người kiểm thử cần ghi **cửa sổ, thời điểm, expected, observed, sai số, lý do dung sai** và nguồn. Một thử nghiệm PASS cần cả **công thức đúng** lẫn **lý do sai số chấp nhận được**, không chỉ “gần giống”.

## 20. Mẫu sổ kiểm chứng: ghi một hàng cho mỗi KPI

| Trường | Ví dụ điền |
|---|---|
| Dashboard / Panel | `service-overview` / `HTTP 5xx ratio` |
| Đối tượng | `staging / stg-a / checkout` |
| Query nguồn | Numerator 5xx RPS và denominator total RPS |
| RefID / Expressions | `A`, `B`, `C = B/A` hoặc một PromQL duy nhất |
| Query type | Instant tại evaluation timestamp đã chốt |
| Labels | `environment, cluster, service` |
| Time range | Absolute 10:00–10:15, timezone rõ |
| Window & step | 5m rate, actual step từ inspector |
| Raw numerator/denominator | `0.06` / `2.00` req/s trong ví dụ lý tưởng |
| Expected numeric | `0.03` |
| Display options | Unit Percent (0–1), decimals 1 |
| Expected display | `3,0%` |
| Observed | Giá trị thật sau khi chạy |
| Tolerance | Theo định nghĩa/bằng chứng |
| Source/Inspect evidence | Query request, CSV/JSON, timestamp/labels |
| Result | PASS / FAIL / NOT APPLICABLE |

**Không chụp ảnh có token, PII hay query chứa secrets**. Khi chia sẻ screenshot hoặc CSV, làm sạch các labels nhạy cảm; tuy nhiên không làm mất fields cần để chứng minh đúng cluster/service.

### Đặc tả kiểm chứng có thể dùng lại

~~~yaml
metric: "http_5xx_ratio"
scope:
  environment: "staging"
  cluster: "stg-a"
  service: "checkout"
source: "Prometheus (data source UID thực trong lab)"
query_type: "Instant"
evaluation_time: "ghi timestamp thực"
window: "5m"
expected_raw: 0.03
expected_unit: "Percent (0.0-1.0)"
expected_display: "3.0%"
comparison_rule: "same source, labels, window, evaluation timestamp"
status: "chưa kiểm thử"
~~~

Đây là **mẫu biên bản minh họa**, không phải YAML cấu hình dashboard/provisioning. Không ghi đè metric/alert trong hệ thống chỉ để mô phỏng expected.

## 21. Troubleshooting: vì sao panel khác dữ liệu đối chứng?

| Triệu chứng | Nguyên nhân có thể | Bước kiểm tra/sửa |
|---|---|---|
| Panel 2,4%, Explore 0,024 | Unit Percent (0–1) | Hai giá trị có thể tương đương; so raw trước |
| Panel 0,024%, kỳ vọng 2,4% | Unit Percent (0–100) sai thang | Đổi Unit phù hợp dữ liệu 0–1 |
| Panel 240%, query trả 2,4 | Query nhân 100 nhưng Unit Percent (0–1) | Chọn thang phù hợp, không nhân 100 hai lần |
| Panel RPS tăng đều theo thời gian | Đang vẽ raw counter | Dùng `rate()`/`increase()` theo câu hỏi |
| Sum RPS sai sau restart | Dùng `sum(counter)` trước `rate()` | Thường `rate()` từng series trước rồi sum |
| Global error ratio khác 10,5% trung bình service | Đã lấy tỷ số tổng có trọng số | Xác định KPI đúng; đừng sửa global ratio thành unweighted |
| p95 toàn service nhỏ/lớn bất thường | Trung bình p95 pods hoặc thiếu `le` | Gộp histogram buckets đúng rồi histogram_quantile |
| Panel Stat hiện số cũ dù query cuối null | Calculation Last* bỏ null | Kiểm tra sample timestamp/freshness |
| Panel Stat hiện đỉnh lỗi thay vì hiện tại | Calculation Max, không phải Last | Đọc Value options của Stat |
| Panel rộng và hẹp cho đường khác | Step, `$__interval`, `$__rate_interval` đổi | Inspect requests và maxDataPoints |
| Explore và panel chênh 1–2 phút | Different end time/step alignment | Chọn absolute range và timestamp tương đồng |
| Panel chỉ có một service dù query có nhiều | Filter fields, legend hide, query selector hoặc reduce | Inspect raw và transformed; xem overrides |
| Thấy hai series cùng tên checkout | Alias thiếu environment/cluster | Mở labels, bổ sung danh tính |
| No data sau chọn All | Matcher/formatter hoặc label không phù hợp | Inspect query đã nội suy, thử từng variable |
| No data sau đổi cluster | Service cũ không tồn tại ở cluster mới | Kiểm tra biến phụ thuộc/refresh |
| Gauge gần đầy nhưng raw 0,8 | Max/Min khác nhau | Đối chiếu thang 0–1 vs 0–100 |
| Time series stack trông vượt tổng | Đọc vị trí đỉnh stack như giá trị từng series | Tooltip raw và totals |
| Bảng có nhiều hàng trùng service | Join thiếu unique key/time | Xem rows trước–sau, chuẩn hóa join |
| Màu xanh trong khi raw No data | Value mapping/fallback sai | Đặt trạng thái missing riêng |
| Loki có 100 log lỗi, Prometheus chỉ 60 errors | Nhiều logs/request, scope khác hoặc sampling/ingest | So population/time và metrics source |
| Query inspector có data nhưng Table không có cột | Transformation lọc/rename | Debug input/output từng bước |
| Dashboard sau deploy quay về số/cách vẽ cũ | Git/provisioning ghi đè config | Sửa nguồn chuẩn và kiểm tra lại sau deploy |

**Thứ tự điều tra:** xác nhận scope → tìm request thực → đọc raw frames → kiểm tra query semantics/aggregation → transformations/reduction → field options → đối chiếu bằng chứng bên ngoài. Không đổi display threshold để che một sai lệch số học.

## 22. Bài thực hành: nghiệm thu ba KPI của Checkout Overview

**Bối cảnh:** Một đội SRE xây dashboard Grafana theo dõi checkout, payment và inventory. Prometheus có dữ liệu metrics tương ứng; Loki và Tempo có thể được dùng để điều tra nếu đã cấu hình. Nhiệm vụ là **chứng minh panel đang hiển thị đúng chỉ số**, không chỉ làm hình đẹp.

### Pha A — Lập hợp đồng chỉ số

1. Chọn dashboard lab và ghi đúng Grafana version, Prometheus data source UID, Panel IDs.
2. Xác minh tên các metrics HTTP counter và duration histogram qua Explore. Nếu không có tên ví dụ, dùng metric thực hoặc bộ số liệu giả lập đã công bố.
3. Xác định môi trường `staging`, cluster `stg-a`, service `checkout`.
4. Chốt absolute time range, timezone và một evaluation timestamp, ghi lại trong biên bản.
5. Ghi định nghĩa của ba KPI: **RPS**, **HTTP 5xx ratio**, **p95 latency**; mỗi KPI phải có một đơn vị và phương pháp aggregation.

### Pha B — Traffic/RPS

6. Trong Explore, chạy query RPS theo service, ghi raw labels/value/timestamp.
7. Chạy query counter thô để thấy đây là số cộng dồn, không phải requests/s.
8. Với dữ liệu giả lập phần 7, tính tay `(10600-10000)/300 = 2 RPS` và đối chiếu cỡ số với PromQL trong điều kiện đã nêu.
9. Chuyển panel sang Time series, kiểm tra Unit requests/s, tooltip và legend danh tính cluster/service.
10. Thay query type Instant/Range và xác nhận hiểu khác biệt số điểm trả về.

### Pha C — HTTP 5xx ratio

11. Chạy numerator 5xx và denominator total riêng, ghi số liệu/labels.
12. Tính tay `18/600 = 3%` trên dữ liệu giả lập, không nhầm tỷ số `0.03` và số phần trăm `3`.
13. Dùng query ratio theo service, kiểm tra **same labels** và scope.
14. Tạo một **Stat**. Thử Last*, Last, Max và Mean trên dữ liệu Range được kiểm soát, ghi số khác nhau.
15. Đặt **Percent (0.0–1.0)**; kiểm tra threshold Absolute `0.05` là 5% nếu dùng màu SLO.
16. Thử numerator không có series và denominator 0 trong lab; ghi output thật, không tự kết luận Healthy.

### Pha D — p95 latency

17. Xác minh histogram là classic hay native, bucket names, `le` và unit seconds.
18. Chạy `histogram_quantile()` với aggregation đúng theo service.
19. Với bảng 100 observations giả lập phần 10, tính p95 ước lượng **0,875 s** bằng nội suy; so với phép tính của histogram mock.
20. Thử đặt Unit milliseconds sai trên số 0,875 rồi sửa sang seconds để thấy vì sao field option quan trọng.
21. Nếu có instances, thử tính p95 từ buckets đã gộp, giải thích vì sao trung bình p95 từng instance là sai với population chung.

### Pha E — Biến, thời gian và transformations

22. Thử single service, multi-value và All. Kiểm tra query sau nội suy giữ đúng environment/cluster.
23. Resize panel hoặc đổi time range và ghi actual step, `$__rate_interval` từ inspector. Phân biệt chênh lệch query resolution với sai công thức.
24. Thêm một transformation đơn giản trong **bản sao lab** (ví dụ Filter fields hoặc Reduce). Dùng Debug để ghi input/output, sau đó bỏ/khôi phục đúng pipeline.
25. Đọc **Inspect → Data, Query, Stats, JSON**; xuất CSV của dữ liệu phù hợp và lưu bằng chứng không chứa secrets.
26. Kiểm tra một Table có raw value khác formatted value để phân biệt unit với số học.

### Pha F — Liên tín hiệu và bàn giao

27. Nếu có Loki, dùng data link mở logs đúng service/time range. Giải thích vì sao số log lines không phải số request 5xx.
28. Nếu có Tempo/exemplar, mở một trace hợp lệ và xác định đây là mẫu điều tra, không phải bằng chứng tính p95 toàn tập.
29. Ghi PASS/FAIL cho ba KPI dựa trên **query thực, labels, timestamps, raw numeric, calculation và display**.
30. Nếu dashboard được quản lý qua provisioning, ghi thay đổi ở nguồn được phép và kiểm tra sau reload/deploy; không chỉnh file cấu hình ngoài phạm vi phân công.

### Bằng chứng cần nộp

| Hạng mục | PASS khi |
|---|---|
| Scope | Có data source UID, environment/cluster/service, time range/timezone |
| Query | Có bản query editor và request nội suy thực; biết Range/Instant/Both |
| RPS | Counter được chuyển thành rate; đúng đơn vị và aggregation |
| 5xx ratio | Tử/mẫu đúng population, ratio weighted khi tính global |
| p95 | Bucket aggregation đúng `le` hoặc đúng loại native histogram; ghi rõ nội suy |
| Stat | Biết calculation đang được dùng và timestamp của sample |
| Time series | Chú giải/labels/stack/tooltip không tạo hiểu lầm |
| Step/window | Đã kiểm tra query resolution và rate window |
| Transformations | Số fields/rows/traces từ output có thể giải thích |
| Unit/threshold | Raw ratio và percent khớp; p95 seconds/ms đúng |
| No data | Không đồng nhất null, zero, stale và query error |
| Observability links | Logs/traces được dùng đúng vai trò và quyền |
| Tái hiện | Có expected/observed, điều kiện và dung sai |

## 23. Câu hỏi tự đánh giá

1. Vì sao hình ảnh một panel không đủ chứng minh nó dùng đúng query?
2. Khác biệt giữa query editor và **Inspect → Query** khi có dashboard variables và macros?
3. Vì sao **Inspect → Data** của panel không luôn là raw response trước transformations?
4. Khi nào dùng Instant, Range, Both trong Prometheus query editor?
5. Làm sao so hai query đúng khi panel width làm thay đổi step?
6. Vì sao phải dùng `rate()` trước khi `sum()` các counter theo instances?
7. Counter tăng 600 trong 5 phút lý tưởng thì RPS là bao nhiêu?
8. Vì sao ratio toàn hệ `14/1020` khác trung bình `(1%+20%)/2`?
9. Query `status=~"5.."` thiếu series với một service có chứng minh 0 errors không?
10. Vì sao reducer Last* có thể làm Stat trông như có dữ liệu “hiện tại” khi điểm mới nhất null?
11. Kết quả `0.024` cần Unit nào để hiện `2,4%`?
12. Absolute threshold `5` có nghĩa gì nếu raw ratio ở thang 0–1?
13. Histogram classic p95 cần giữ nhãn `le` ở bước nào?
14. Vì sao không được trung bình p95 của checkout ở các pods?
15. Tính p95 xấp xỉ từ buckets giúp chứng minh điều gì và chưa chứng minh điều gì?
16. Một Time series có legend chỉ `checkout` có đủ phân biệt staging và production không?
17. Chọn `service=All` mà ra No data: cần kiểm tra gì trong nội suy query?
18. Vì sao cùng time range nhưng khác step có thể làm đường trên hai panel khác?
19. Khi Join bằng service, vì sao dễ ghép nhầm staging/prod?
20. Query Prometheus trả dữ liệu nhưng panel Table trống: nên kiểm tra các bước nào?
21. Vì sao số log lỗi Loki và số HTTP 5xx Prometheus có thể khác?
22. Exemplar dẫn sang Tempo có chứng minh p95 toàn hệ thống đã tính đúng không?
23. Khi dashboard được provisioning, sửa field options ở đâu để giữ được sau deploy?
24. Một biên bản nghiệm thu tối thiểu phải ghi các thông tin nào?

## 24. Checklist dùng trước khi tin một panel metric

1. **Ghi câu hỏi vận hành:** RPS hiện tại, tỷ lệ lỗi trong 5 phút hay p95 theo service?
2. **Khóa scope:** Data source, environment, cluster, service, route/status và time range.
3. **Xác minh metric type:** Counter, gauge, classic/native histogram; tránh dùng sai hàm.
4. **Đọc request thật:** Query inspector sau nội suy macro/variables, start/end/step/type.
5. **Đối chiếu với Explore:** Cùng source, query, evaluation timestamp, labels và window.
6. **Tính mẫu tay:** RPS, ratio weighted hoặc bucket p95 trong điều kiện nêu rõ.
7. **Kiểm tra aggregation:** Rate trước sum, tử/mẫu cùng population, p95 từ buckets đã gộp.
8. **Kiểm tra Instant/Range/Both:** số points, sample cuối và alignment đúng.
9. **Kiểm tra RefIDs/Expressions:** Phân biệt output của A/B với phép tính C.
10. **Debug transformations:** Output sau filter/join/reduce không được âm thầm đổi ý nghĩa.
11. **Kiểm tra Stat calculation:** Last, Last*, Mean, Max hay Total, kèm độ mới dữ liệu.
12. **Kiểm tra field options:** Unit, decimals, display name, overrides, value mappings, thresholds.
13. **Đọc Time series cho đúng:** Tooltip, legend, stacked series, labels và trục.
14. **Phân biệt 0/null/NaN/No data/stale/error:** Không làm panel xanh bằng cách che thiếu telemetry.
15. **Đừng nhầm số mẫu logs/traces với metrics toàn tập:** Kiểm tra sampling, retention và instrumentation.
16. **Đặt dung sai có cơ sở:** Sample alignment, rate extrapolation, histogram interpolation, rounding.
17. **Đo hiệu năng nếu cần:** Rows/series, duration và Max data points; không tối ưu bằng việc xóa thông tin kiểm chứng.
18. **Giữ bằng chứng tái hiện:** Expected, observed, source URL/UID, timestamp, query, unit và PASS/FAIL.
19. **Bảo vệ dữ liệu:** Không chia sẻ tokens hoặc labels/trace IDs nhạy cảm trong ảnh hoặc CSV.
20. **Kiểm tra sau Save/Reload/Deploy:** Đặc biệt khi dashboard được quản lý qua Grafana provisioning hoặc Git.

**Ghi nhớ:** **Giá trị hiện trên panel không phải “sự thật thô”**; nó là kết quả của metric source, query, sampling, transformations, reducer và formatting. Khi có một số liệu gây tranh cãi, hãy chứng minh **từ raw data và phép tính**, ghi rõ điều kiện thời gian/labels, rồi mới giải thích cách Grafana hiển thị. Chỉ nên coi một dashboard là đáng tin khi người khác có thể thực hiện lại cùng chuỗi kiểm chứng và nhận cùng kết luận.

### Tài liệu tham khảo chính thức

- [Grafana — The panel inspect view: Data, Stats, Query, JSON](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/).
- [Grafana — Query inspector in Explore](https://grafana.com/docs/grafana/latest/visualizations/explore/explore-inspector/).
- [Grafana — Prometheus query editor: Range, Instant, Both, Min step](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/).
- [Grafana — Prometheus template variables và `$__rate_interval`](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/).
- [Grafana — Troubleshoot Prometheus data source / rate interval](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/).
- [Grafana — Query and transform data / Max data points](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/).
- [Grafana — Debug and order transformations](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/).
- [Grafana — Calculation types: Last, Last*, Mean, Max, Total](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/calculation-types/).
- [Grafana — Stat visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/stat/).
- [Grafana — Configure standard options: Unit, Decimals, No value](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-standard-options/).
- [Grafana — Configure value mappings](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-value-mappings/).
- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/time-series/).
- [Prometheus — Querying functions: rate, increase, histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/).
- [Prometheus — Querying basics: vector selectors and evaluation](https://prometheus.io/docs/prometheus/latest/querying/basics/).
