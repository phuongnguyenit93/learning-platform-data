# Tạo trường tính toán từ các trường đã có

Một dashboard Grafana có hai trường số: `requests_per_second` và `errors_per_second`. Người trực muốn hiển thị thêm **tỷ lệ lỗi HTTP 5xx (%)**. Nếu hai trường thực sự thuộc cùng dịch vụ, khoảng đánh giá và tập request, có thể tạo field dẫn xuất bằng transformation **Add field from calculation** mà không cần phát sinh một metric mới ở ứng dụng.

Nhưng phép tính đơn giản vẫn có thể dẫn đến quyết định sai. Với 2 errors/s và 100 requests/s, kết quả là 2%. Nếu trường tổng requests bị thiếu, bằng 0 hoặc đến từ dịch vụ khác sau một lần Join, phép chia không còn đáng tin. Nếu field mới chỉ được đổi tên thành “%” mà chưa dùng đúng đơn vị, biểu đồ cũng gây hiểu nhầm.

Bài thuộc chương **Ghép và tính toán** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Trong module, người học thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs, traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; dùng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố hệ thống.

> **Nguyên tắc:** Trường tính toán chỉ có ý nghĩa khi toán hạng cùng cấp độ quan sát, đúng thời điểm, tương thích đơn vị và có dữ liệu hợp lệ. Transformation không khôi phục metric/log/trace đã mất, không sửa được nguồn sai và không tự biến một dòng log thành một request.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt field gốc, field sau Join, field tính thêm và field chỉ được định dạng hiển thị.
2. Sử dụng các mode **Binary operation, Unary operation, Reduce row, Cumulative functions, Window functions, Row index** của Add field from calculation khi phiên bản hỗ trợ.
3. Đặt **Alias** đúng ngữ nghĩa, hiểu tùy chọn **Replace all fields** và phạm vi của **All number fields**.
4. Tạo phép cộng, trừ, nhân, chia, tính tỷ lệ, headroom, chuyển đơn vị và làm trơn có kiểm chứng.
5. Phân biệt phép tính **trên từng hàng** với phép tính **trên nhiều hàng hoặc nhiều thời điểm**.
6. Chọn thứ tự **query → chuẩn hóa/Join → calculation → organize/overrides → visualization**.
7. Xử lý rõ **null, zero, No data, mẫu số bằng 0, NaN, Inf và query error**.
8. Tránh sai lầm thống kê khi lấy trung bình các tỷ lệ, cộng p95 hoặc cộng các rate đã lấy mẫu.
9. Đối chiếu với PromQL, LogQL, SQL và kết quả backend.
10. Nghiệm thu với **Explore, Query inspector, Inspect → Data**, dashboard Save/reload và provisioning.

## 2. Nền tảng: field và data frame

Grafana nhận kết quả truy vấn dưới dạng **data frames**. Mỗi frame có fields với tên, kiểu dữ liệu, dãy giá trị và có thể có labels, metadata và field configuration.

Ví dụ bảng:

| Time (UTC) | service | requests_per_second | errors_per_second |
|---|---|---:|---:|
| 10:00 | checkout | 100 | 2 |
| 10:00 | payment | 80 | 4 |
| 10:01 | checkout | 120 | 0 |
| 10:01 | payment | 0 | 0 |

Nếu mỗi hàng biểu diễn đúng **một service tại một thời điểm**, ta có thể chia hai trường số cùng hàng. Kết quả tỷ lệ lỗi của ba hàng đầu lần lượt là **2%, 5%, 0%**; hàng cuối có 0/0 nên **không xác định**.

Một truy vấn Time series khác có thể trả nhiều frames:

```text
Frame A:
  Time | Value
  labels = {service="checkout", metric="requests_rps"}

Frame B:
  Time | Value
  labels = {service="checkout", metric="errors_rps"}
```

Hai field tên `Value` chưa tự xuất hiện trong **cùng một hàng**. Có thể phải chuyển dạng/Join đúng khóa trước khi dùng Binary operation.

### 2.1. Hợp đồng dữ liệu trước phép tính

| Thuộc tính | Câu hỏi phải xác nhận | Ví dụ |
|---|---|---|
| Đối tượng | Hai số thuộc cùng entity không? | `service=checkout` |
| Phạm vi | Có cùng environment, cluster, tenant không? | `production/cluster-a` |
| Thời gian | Cùng mốc đánh giá hoặc bản ghi không? | 10:00 UTC |
| Cửa sổ | Cùng khoảng `rate()`/aggregation không? | `[5m]` |
| Đơn vị | Là requests/s, bytes, seconds hay logs/5m? | Requests/s |
| Population | Tử số có thực sự là tập con của mẫu số? | 5xx trong tất cả HTTP requests |
| Kiểu | Numeric field thực hay string giống số? | `120.0` khác `"120 ms"` |
| Coverage | Có thiếu series, sampling, null, query error? | Missing 5xx series |
| Dạng đích | Time series, Table, Stat hay Gauge? | Error ratio theo thời gian |

**Cùng tên field không bảo đảm cùng dữ liệu.** Một `Value` có label checkout và một `Value` có label payment không thể chia chỉ vì timestamp bằng nhau.

### 2.2. Không tính số học trên ID và văn bản

- `trace_id` là chuỗi định danh; không Convert sang number.
- `service_name`, `cluster`, `http.route` là khóa/nhãn.
- `log_message` là văn bản, không tự là counter.
- Timestamp có biểu diễn số ở tầng kỹ thuật nhưng không nên cộng vào requests/s.
- Một field string `"250"` chỉ dùng tính toán sau khi chuyển kiểu và kiểm tra giá trị thực.

## 3. Add field from calculation nằm ở đâu?

```mermaid
flowchart LR
    A["Prometheus / Loki / Tempo / SQL"] --> B["Query A, B..."]
    B --> C["Data frames gốc"]
    C --> D["Chuẩn hóa / Join nếu cần"]
    D --> E["Add field from calculation"]
    E --> F["Field mới + fields nguồn"]
    F --> G["Unit / threshold / data links"]
    G --> H["Table / Time series / Stat"]
    B --> I["Query inspector"]
    E --> J["Debug input/output"]
    H --> K["Inspect → Data"]
```

Theo tài liệu Grafana, các transformations chạy **theo thứ tự**; output của bước trước là input của bước sau. Mỗi lần **Add field from calculation** thông thường thêm **một field mới**, nên một công thức có nhiều phép toán có thể cần nhiều transformation cards.

| Lớp | Ví dụ | Vai trò |
|---|---|---|
| Backend query | PromQL `rate()`, SQL `SELECT a/b` | Chọn/chuẩn hóa dữ liệu nguồn |
| Panel transformation | Binary, Reduce row, Join | Thao tác trên data frames đã trả về |
| Field options | Unit %, Decimals, Thresholds | Định dạng và tô màu |
| Visualization | Time series, Table, Stat | Trình bày kết quả |

Đặt **Unit = milliseconds** không tự đổi một giá trị 0,3 giây thành 300 ms ở field gốc. Đặt **Unit = Percent (0–100)** không tự nhân 0,02 thành 2 trong data frame.

## 4. Các mode tính toán

Trong panel editor, chọn **Transformations → Add transformation → Add field from calculation**. Các mode được Grafana mô tả gồm:

| Mode | Đơn vị xử lý | Ví dụ | Cạm bẫy |
|---|---|---|---|
| **Binary operation** | Hai toán hạng **cùng hàng** | `errors_rps / requests_rps` | Hai fields chưa được align |
| **Unary operation** | Một field số theo hàng | `abs(drift)` | Làm mất dấu có ý nghĩa |
| **Reduce row** | Nhiều fields **cùng hàng** | Sum/Mean các sensor tương thích | Nhầm Reduce theo cả chuỗi |
| **Cumulative functions** | Từ hàng đầu đến hàng hiện tại | Running Total, Running Mean | Cộng rate thành count |
| **Window functions** | Một cửa sổ các hàng gần nhau | Moving Mean, Stddev, Variance | Nhầm 3 hàng với 3 phút |
| **Row index** | Vị trí hàng | Số thứ tự/thứ hạng | Nhầm percentile vị trí với p95 |

Tên và khả năng hiển thị có thể khác theo phiên bản/visualization; kiểm tra giao diện thật.

Các tùy chọn thường gặp:

- **Field name:** field được chọn làm toán hạng.
- **Calculation / Operation:** phép tính của mode.
- **Alias:** tên field mới; nên phản ánh đại lượng và unit.
- **Replace all fields:** ẩn các fields khác và chỉ hiển thị field tính mới trong output được trình bày.
- **All number fields:** có thể áp phép tính cho nhiều numeric fields trong mode hỗ trợ.
- **Window type/size:** trailing/centered và số hàng của cửa sổ.

Đừng giả định mọi mode đều có mọi tùy chọn.

## 5. Binary operation: tính hai toán hạng cùng hàng

Giả sử bảng:

| service | rps | error_rps |
|---|---:|---:|
| checkout | 100 | 2 |
| payment | 80 | 4 |
| inventory | 50 | 0 |

### 5.1. Phép chia tạo ratio 0–1

```text
Transformation: Add field from calculation
Mode: Binary operation
Field A: error_rps
Operation: /
Field B: rps
Alias: error_ratio
Replace all fields: OFF
```

Kết quả:

| service | rps | error_rps | error_ratio |
|---|---:|---:|---:|
| checkout | 100 | 2 | 0,02 |
| payment | 80 | 4 | 0,05 |
| inventory | 50 | 0 | 0 |

Với ratio trên **0–1**, một lựa chọn field unit phù hợp là **Percent (0–1)** để hiển thị 0,02 là 2%.

### 5.2. Nhân với 100 tạo phần trăm 0–100

Thêm transformation thứ hai:

```text
Mode: Binary operation
Field A: error_ratio
Operation: *
Number: 100
Alias: error_ratio_pct
```

| service | error_ratio | error_ratio_pct |
|---|---:|---:|
| checkout | 0,02 | 2 |
| payment | 0,05 | 5 |
| inventory | 0 | 0 |

Đặt unit field mới thành **Percent (0–100)**. Nếu chọn Percent (0–1), kết quả hiển thị có thể lớn hơn dự kiến 100 lần.

### 5.3. Cộng hai trường khi chúng cùng đơn vị và không chồng lặp

Giả sử có `http_rps=80` và `grpc_rps=20` cùng service, cửa sổ, tập requests không chồng lặp:

\[
\mathrm{total\_rps}=\mathrm{http\_rps}+\mathrm{grpc\_rps}=100.
\]

**Không được** cộng `total_http_rps` với `http_5xx_rps` nếu HTTP 5xx đã là tập con của total; sẽ đếm trùng. Transformation không biết tập nào là tập con — người thiết kế phải xác nhận instrumentation.

### 5.4. Phép trừ để tính headroom

| node | capacity_bytes | used_bytes |
|---|---:|---:|
| worker-a | 10737418240 | 6442450944 |

\[
\mathrm{free\_bytes}=\mathrm{capacity\_bytes}-\mathrm{used\_bytes}
=4294967296\;\text{bytes}=4\;\text{GiB}.
\]

Nếu hai fields thuộc hai filesystem khác nhau, phép trừ không có ý nghĩa. Nếu free âm, không tự dùng Abs để che dấu bất thường.

### 5.5. All number fields có thể áp nhầm

Một frame có:

```text
requests_rps        : number
error_ratio         : number
latency_seconds     : number
memory_bytes        : number
```

Áp nhân 100 lên **All number fields** sẽ làm cả throughput, latency, memory bytes thay đổi sai. Chỉ dùng cho nhóm fields đã được chứng minh cùng đơn vị và cùng nhu cầu. Nếu cần, lọc/chọn field cụ thể trước, và kiểm tra thêm một numeric field không được phép bị biến đổi.

## 6. Unary operation: biến đổi một trường

Mode **Unary operation** có các phép theo tài liệu Grafana như **Absolute value (abs), Natural exponential (exp), Natural logarithm (ln), Floor, Ceiling**.

### 6.1. Absolute value

| service | clock_drift_seconds |
|---|---:|
| checkout | -0,08 |
| payment | 0,12 |

Cấu hình:

```text
Mode: Unary operation
Field: clock_drift_seconds
Operation: abs
Alias: absolute_clock_drift_seconds
```

Output là 0,08 và 0,12 giây.

Hữu ích khi câu hỏi chỉ là “độ lớn lệch thời gian”, nhưng có thể che **hướng lệch âm/dương**. Giữ field gốc cho điều tra clock skew.

### 6.2. Floor/Ceiling không phải thiết lập decimals

Với 0,35:

- Floor = 0.
- Ceiling = 1.

Nếu chỉ muốn hiển thị **0,35 s**, nên dùng field options Decimals thay vì Floor/Ceiling làm mất độ chính xác.

### 6.3. Natural logarithm

`ln(x)` chỉ có giá trị thực khi `x>0`. Với 0, âm hoặc dữ liệu null, output có thể là NaN/Infinity/thiếu giá trị tùy implementation. Phải xem Inspect Data trước khi gán thresholds hoặc mapping “healthy”.

## 7. Reduce row: tổng hợp các fields trong cùng một hàng

**Reduce row** trong Add field from calculation **khác** transformation **Reduce** trên cả chuỗi thời gian.

Ví dụ:

| Time | checkout_http_rps | checkout_grpc_rps |
|---|---:|---:|
| 10:00 | 80 | 20 |
| 10:01 | 90 | 30 |

```text
Mode: Reduce row
Fields: checkout_http_rps, checkout_grpc_rps
Calculation: Sum/Total theo UI
Alias: checkout_total_rps
```

Kết quả:

| Time | checkout_total_rps |
|---|---:|
| 10:00 | 100 |
| 10:01 | 120 |

Đây là tổng **các loại request/giây tại mỗi mốc**, **không phải tổng requests qua hai phút**.

### 7.1. Mean của sensors

| Time | sensor_a_c | sensor_b_c |
|---|---:|---:|
| 10:00 | 28 | 30 |
| 10:01 | 29 | 31 |

Mean theo hàng cho 29°C, 30°C khi hai sensors có cùng ý nghĩa và có thể gộp không trọng số.

Không dùng Reduce row Mean để gộp CPU utilization với memory bytes, error ratio với RPS, hoặc p95 latency các pods rồi gọi là p95 toàn service.

### 7.2. Null và lựa chọn hàm

Nếu một field là 100 còn field khác null, Sum/Mean có thể xử lý null theo quy tắc riêng của calculation/phiên bản. Dù output là 100 hay null, không được mặc định đó là tổng đầy đủ. Cần kiểm tra **coverage** trước khi coi thiếu field bằng 0.

### 7.3. Reduce row khác Reduce transformation

| Thao tác | Chiều dữ liệu | Ví dụ |
|---|---|---|
| Reduce row Sum | Nhiều field **một hàng** | HTTP RPS + gRPC RPS tại 10:00 |
| Reduce transformation Mean | Nhiều điểm **một field** | RPS trung bình trong khoảng dashboard |
| Cumulative Total | Hàng đầu đến hàng hiện tại | Tích lũy completed_jobs |

Nhầm ba cách này có thể khiến số đẹp nhưng sai đơn vị.

## 8. Cumulative functions: tính cộng dồn theo thứ tự hàng

Mode **Cumulative functions** áp lên **hàng hiện tại và tất cả hàng trước đó**, với các chức năng được tài liệu mô tả như **Total** và **Mean**.

Ví dụ completed_jobs là số công việc hoàn thành **trong từng phút riêng biệt**:

| Time | completed_jobs | Cumulative Total | Cumulative Mean |
|---|---:|---:|---:|
| 10:00 | 2 | 2 | 2 |
| 10:01 | 3 | 5 | 2,5 |
| 10:02 | 1 | 6 | 2 |
| 10:03 | 4 | 10 | 2,5 |

Điều kiện:

1. Mỗi hàng đại diện một khoảng không chồng lặp.
2. Field là số lượng có thể cộng, không phải sample của counter raw.
3. Thứ tự hàng được kiểm chứng, thường **Time tăng dần**.
4. Không có dữ liệu bị lặp hoặc thiếu đã bị thay bằng 0 giả.

### 8.1. Không thay PromQL increase bằng Cumulative Total của RPS

Với ba điểm RPS: 100, 200, 100, cumulative total sẽ ra 100, 300, 400. Nhưng **tổng các giá trị requests/second không phải tổng requests**, vì còn thiếu thời lượng giữa những điểm.

Khi có counter Prometheus, dùng query counter-aware như `increase(counter[1h])` để ước lượng tăng trong một giờ. Không dùng `abs(counter(t2)-counter(t1))` làm giải pháp cho reset.

### 8.2. Sort có thể đổi ý nghĩa cộng dồn

Nếu Sort by RPS giảm dần trước Cumulative Total, “running” sẽ theo thứ tự được sort, không theo thời gian. Muốn tích lũy theo thời gian, phải xác nhận thứ tự hàng trước khi áp dụng cumulative.

## 9. Window functions: tính theo cửa sổ các hàng

Mode **Window functions** hỗ trợ cửa sổ **trailing** (hàng hiện tại là điểm cuối) hoặc **centered** (cửa sổ quanh hàng hiện tại). Các phép được tài liệu Grafana mô tả gồm **Mean, Stddev, Variance**.

Ví dụ:

| Time | error_ratio_pct |
|---|---:|
| 10:00 | 1 |
| 10:01 | 5 |
| 10:02 | 3 |
| 10:03 | 6 |
| 10:04 | 2 |

Với **trailing window size 3**, tại 10:02:

\[
\mathrm{moving\_mean}(10{:}02)=(1+5+3)/3=3.
\]

Tại 10:03:

\[
(5+3+6)/3 \approx 4{,}67.
\]

Cách xử lý các cửa sổ ở **đầu/cuối chuỗi** và khi có null tùy implementation; hãy kiểm tra output thật, không tự cho rằng luôn có ba phần tử.

### 9.1. Ba hàng không tự bằng ba phút

Nếu timestamps là 10:00, 10:01, 10:10, window 3 phần tử trải dài **mười phút**. Để tính chỉ số “3 phút gần nhất” phải có query/window dựa vào thời gian thực hoặc resampling có quy tắc.

### 9.2. Moving mean của các tỷ lệ không phải tỷ lệ tổng

| Khoảng | Requests | Errors | Ratio |
|---|---:|---:|---:|
| A | 1000 | 10 | 1% |
| B | 10 | 1 | 10% |

Mean(1%,10%) = **5,5%**. Nhưng ratio của toàn bộ requests:

\[
(10+1)/(1000+10)\times100\%\approx1{,}089\%.
\]

Với SLI request error ratio, nên tính **sum(errors)/sum(requests)** cùng population, không dùng moving mean của những tỷ lệ có mẫu số không đều.

### 9.3. Stddev và Variance

- Stddev dùng cùng đơn vị với field gốc.
- Variance mang đơn vị bình phương.
- Kết quả nhạy với window size, thiếu mẫu, outliers và cách implementation.
- Không coi biến động lớn là lỗi dịch vụ nếu chưa có threshold/baseline có căn cứ.

## 10. Row index: chỉ số vị trí không phải percentile metrics

Mode **Row index** thêm field vị trí hàng; tùy chọn **As percentile** theo tài liệu có thể biểu diễn vị trí theo phần trăm tổng số hàng.

Nếu Sort by latency giảm dần rồi thêm row index, field mới có thể phục vụ **thứ hạng trong tập dữ liệu đang xem**. Nhưng:

- Row index bị ảnh hưởng bởi Sort, Filter, Limit.
- Index không chứng minh phân vị p95 latency.
- Top 5 theo sample traces không phải Top 5 của toàn production nếu tracing bị sampling.
- Cách đánh số bắt đầu từ 0 hay 1 cần xác minh trên phiên bản thật nếu dùng trong nghiệp vụ.

Nếu mục tiêu là p95 của duration distribution, cần dữ liệu histogram/distribution và phép tính phân vị đúng.

## 11. Alias, Replace all fields và giữ khả năng kiểm chứng

### 11.1. Alias nên phản ánh metric thật

Ví dụ tên tốt:

```text
error_ratio            # ratio 0..1
error_ratio_pct        # percentage 0..100
free_capacity_bytes    # bytes
used_capacity_pct      # percentage 0..100
duration_seconds       # seconds
moving_mean_rps        # requests/s trên một window
running_completed_jobs # counts cộng dồn
```

Tránh alias “Health” hoặc “Score” nếu không có định nghĩa về cách tính. Nếu sử dụng dashboard variable trong phép tính, Grafana có thể nội suy alias mặc định; đặt alias tường minh khi muốn tên không thay đổi theo variable.

### 11.2. Replace all fields có thể làm mất Time/service/trace_id

Trong quá trình xây dựng nên để **Replace all fields = OFF** để xem cả toán hạng và field kết quả.

Chỉ bật khi đã xác nhận visualization cuối **không cần** fields gốc. Ví dụ một Stat chỉ cần một số có thể gọn hơn; nhưng Time series có thể cần **Time** để vẽ, Table cần `service`, data link Tempo cần `trace_id`.

Nếu bật và panel mất dữ liệu, trước tiên kiểm tra Inspect Data: những fields cần thiết còn tồn tại hay không?

### 11.3. Alias và field override

Nếu field gốc có matcher override theo tên `error_ratio_pct`, đổi alias sang `http_5xx_pct` có thể làm matcher cũ không còn khớp. Phải kiểm tra unit, thresholds, colors, data links sau mọi thay đổi field name hoặc transformation.

## 12. Thứ tự transformations và yêu cầu “cùng hàng”

Một phép Binary operation tính **theo hàng**. Nó không tự tìm hai series cùng service/time trên hai data frames khác nhau.

Ví dụ:

**Query A**

| Time | service | requests_rps |
|---|---|---:|
| 10:00 | checkout | 100 |
| 10:00 | payment | 80 |

**Query B**

| Time | service | errors_rps |
|---|---|---:|
| 10:00 | checkout | 2 |
| 10:00 | payment | 4 |

Nếu Join chỉ theo **Time**, có thể tạo **các cặp sai service** hoặc nhân bản hàng. Khóa logic là **Time + service** (và environment/cluster nếu cần). Một số mode Join by field chỉ cho chọn một field; không giả định UI hỗ trợ nhiều khóa như SQL trong mọi phiên bản.

### 12.1. Pipeline tham khảo

```mermaid
flowchart TD
    A["Query A: requests_rps"] --> C["Chuẩn hóa labels/time/field names"]
    B["Query B: errors_rps"] --> C
    C --> D["Join đúng cấp/khóa hoặc tính tại backend"]
    D --> E{"Null, duplicate, khác đơn vị?"}
    E -->|Có| F["Điều chỉnh dữ liệu/khóa/coverage"]
    E -->|Không| G["Binary: errors_rps / requests_rps"]
    G --> H["Binary: ratio × 100"]
    H --> I["Alias + Unit Percent 0–100"]
    I --> J["Inspect Data và panel"]
```

### 12.2. Inner và Outer Join trước phép tính

Nếu A có request RPS của payment nhưng B không có error RPS payment:

- **Inner Join** có thể loại payment hẳn.
- **Outer Join** có thể giữ payment với errors_rps=null.
- Không được xem null thành 0% lỗi nếu thiếu bằng chứng.

Một field kết quả null có thể là biểu diễn **đúng về dữ liệu chưa biết**.

### 12.3. Join một–nhiều

Một metric RPS cấp service được join với nhiều rows pod health theo service có thể **lặp lại RPS nhiều lần**. Nếu sau đó Reduce/Group by Sum, tổng bị nhân lên.

Quy trình đúng:

1. Xác định một hàng kết quả là **service** hay **pod**.
2. Tổng hợp hai phía về cùng cấp nếu nghiệp vụ cho phép.
3. So số hàng/khóa trước và sau Join.
4. Chỉ thực hiện Calculation trên cặp field đúng đối tượng.

### 12.4. Filter quá sớm

Nếu Filter fields by name loại `requests_rps` trước khi chia, Binary operation sẽ thiếu toán hạng. Tương tự, bật Replace all fields sau phép tính trung gian có thể làm mất field cần cho bước tiếp theo.

Thông thường:

```text
Queries → Convert/Join đúng → Calculate ratio → Calculate ×100
→ Organize/filter output → Field options → Visualization
```

Đây là gợi ý; thứ tự cuối cần căn cứ data shape thật.

## 13. Null, zero, NaN và Infinity: quy tắc tối thiểu

| Denominator RPS | Numerator error RPS | Kết quả mong đợi | Diễn giải |
|---:|---:|---|---|
| 100 | 2 | 2% | Hai field hợp lệ, cùng phạm vi |
| 80 | 0 | 0% | Chỉ khi giá trị 0 thực sự hợp lệ |
| 0 | 0 | **Không xác định** | Mẫu số 0 |
| 0 | 3 | **Không hợp lệ** | Numerator > 0 nhưng mẫu số 0 |
| 100 | null | **Unknown** | Không có số liệu lỗi đáng tin |
| null | 2 | **Unknown** | Không có tổng request |
| 100 | -1 | **Bất thường** | Kiểm tra counter/reset/instrumentation |
| 100 | 150 | 150% về toán học, **nghi ngờ semantics** | Có thể khác population, đếm trùng |

**Một điều quan trọng:** query trả **giá trị 0**, query **không trả series**, field nhận **null sau Join** và query **lỗi** là bốn trạng thái khác nhau.

### 13.1. Phân biệt nguyên nhân dữ liệu thiếu

| Trạng thái | Kiểm tra cần làm |
|---|---|
| 0 hợp lệ | Backend trả 0 trong cùng scope/window |
| Null | Field gốc đã null hay do Outer Join? |
| No series | Metric tồn tại không, labels/time range có khớp? |
| Query error | Timeout/permission/syntax/backend? |
| Đến muộn | Scrape/log ingest/trace ingest trễ? |
| Không đủ mẫu | Sampling/retention/cardinality limit? |

Đừng dùng value mapping “No data = 0%” và tô xanh chỉ để bảng trông đầy đủ.

### 13.2. Tại sao không dùng Abs để chữa giá trị âm?

Nếu error rate âm là hậu quả của xử lý counter sai, Abs chỉ biến số âm thành dương rồi **che lỗi**. Với Prometheus, dùng `rate()`/`increase()` phù hợp với counter resets, không tự lấy hiệu raw counter và Abs.

### 13.3. Debug phép chia

1. Mở Inspect → Data, đọc hai toán hạng **cùng hàng**.
2. Thử 100 và 2, kỳ vọng 0,02 rồi 2%.
3. Thử 0/0 và null/100.
4. Quan sát output NaN/Inf/null trên phiên bản Grafana thật.
5. Kiểm tra value mappings và unit có che sự khác biệt không.
6. Chỉ Save khi quy tắc No Data rõ.

## 14. Ví dụ Prometheus: tỷ lệ lỗi HTTP 5xx

Giả sử ứng dụng có counter `http_server_requests_total`, labels `service`, `status`, `environment`. Tên metric/labels chỉ là minh họa; phải xác nhận trên backend thật.

**Query A — requests/s:**

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
```

**Query B — HTTP 5xx/s:**

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production",
      service=~"${service:regex}",
      status=~"5.."
    }[$__rate_interval]
  )
)
```

Variable `$service` phải được định nghĩa, và `:regex` phù hợp khi hỗ trợ multi-select/All. Kiểm tra selectors/service naming và cùng time range.

### 14.1. So với phép tính trực tiếp tại backend

```promql
100 *
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production",
      service=~"${service:regex}",
      status=~"5.."
    }[5m]
  )
)
/
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production",
      service=~"${service:regex}"
    }[5m]
  )
)
```

Đây là công thức PromQL có thể dùng đối chiếu với field `error_ratio_pct` trên cùng mốc/nhãn/cửa sổ.

**Giới hạn cần nhớ:** nếu Query B không có series vì chưa từng có HTTP 5xx, PromQL vector matching có thể không trả ratio cho service đó; không tự coi vắng series là 0. Nếu denominator 0 hoặc không có traffic, ratio cần chính sách riêng.

### 14.2. Tại sao phải dùng rate với counter?

Counter raw có thể **reset khi process restart**. Phép tính chênh lệch raw counter đơn giản ở Grafana không tự xử lý reset/interval như PromQL `rate()`/`increase()`. Muốn tính ratio trên traffic, nên dùng rates/counts đúng semantics trước rồi mới tạo field dẫn xuất.

### 14.3. Ví dụ utilization và headroom

Nếu backend có hai gauges đúng scope:

```text
capacity_bytes
used_bytes
```

thì:

\[
\mathrm{used\_pct}=100\times\frac{\mathrm{used\_bytes}}{\mathrm{capacity\_bytes}}
\]

\[
\mathrm{free\_bytes}=\mathrm{capacity\_bytes}-\mathrm{used\_bytes}.
\]

Capacity phải >0, hai field phải cùng filesystem/node và không bị trộn quota với usage ở cấp khác.

### 14.4. Không lấy Mean của các p95

Các giá trị p95 latency per pod **không thể Mean/Sum đơn giản** thành p95 toàn service. Nếu dữ liệu histogram classic có sẵn, có thể dùng:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Metric/bucket chỉ minh họa. Nếu histogram đo bằng seconds thì output là seconds. Phải kiểm tra quy tắc histogram và dữ liệu gốc trên backend.

## 15. Ví dụ Loki: log count khác request count

Log query:

```logql
{service_name="checkout"} |= "timeout"
```

trả **log lines**, không phải numeric requests/second. Muốn số log timeout trong năm phút:

```logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout"} |= "timeout" [5m]
  )
)
```

Kết quả là **log lines/5m**. Muốn tốc độ log lines/giây:

```logql
sum by (service_name) (
  rate(
    {service_name="checkout"} |= "timeout" [5m]
  )
)
```

### 15.1. Phép tính hợp lệ từ log metrics

Giả sử đã xác minh có:

- `error_log_lines_per_second`.
- `all_log_lines_per_second`.

Hai metric cùng service, pipeline, cửa sổ và population; bạn có thể tạo:

\[
\mathrm{error\_log\_share\_pct}
=100\times\frac{\mathrm{error\_log\_lines/s}}{\mathrm{all\_log\_lines/s}}.
\]

Tên **“Tỷ lệ dòng log lỗi”** là đúng. Không đổi tên thành **“HTTP request error ratio”** vì một request có thể tạo nhiều hoặc không tạo log.

### 15.2. Từ log JSON thành số

Ví dụ log:

```json
{
  "service": "checkout",
  "level": "ERROR",
  "latency_ms": "240",
  "trace_id": "9b08a82b7b754b1dbdd0c19ff1d04af2"
}
```

Khi một data source đưa JSON thành data frame dạng bảng:

1. Dùng **Extract fields** nếu trường vẫn là JSON text.
2. Dùng **Convert field type** với `latency_ms="240"` thành numeric 240 khi parse hợp lệ.
3. Dùng Binary operation `latency_ms / 1000` nếu muốn `latency_seconds=0.24`.
4. Đặt unit seconds hoặc milliseconds tương ứng.
5. Giữ `trace_id` kiểu string cho liên kết Tempo.

Không convert ID hex sang number hoặc đổi đơn vị chỉ bằng rename.

## 16. Tempo: tính duration khi có dữ liệu spans dạng bảng

Tempo chứa **traces/spans** với cấu trúc chuyên biệt. Một Trace view không mặc định là data frame bảng để dùng Add field from calculation. Chỉ tính khi data source/plugin đã tạo ra các fields hợp lệ.

Ví dụ bảng một span mỗi hàng:

| trace_id | span_id | start_ms | end_ms |
|---|---|---:|---:|
| t-01 | s-01 | 1000 | 1250 |
| t-02 | s-02 | 2000 | 2410 |

\[
\mathrm{duration\_ms}=\mathrm{end\_ms}-\mathrm{start\_ms}.
\]

Kỳ vọng 250 ms và 410 ms **nếu timestamps cùng mốc, cùng đơn vị và thuộc cùng span**.

### 16.1. Tính duration không thể bỏ qua clock/identity

- Không trộn nanoseconds, microseconds và milliseconds.
- Không trừ start của span A với end của span B.
- Không dùng Abs nếu duration âm do dữ liệu/clock skew sai.
- Không coi root span duration bằng tổng duration mọi child spans.

### 16.2. Cộng spans có thể nhân thời gian

```text
root span : [0 ms ------------------- 500 ms]
child A   :   [50 ms ----- 250 ms]
child B   :       [180 ms ----- 380 ms]
```

Nếu cộng duration root + A + B sẽ lớn hơn 500 ms, vì spans lồng nhau/chồng lấn. **End-to-end latency của request không bằng Sum mọi span durations**.

### 16.3. Sampling làm sai suy luận toàn hệ thống

Một tập traces đã sampling không phải mọi production requests. Cumulative Count hoặc Row index trên sampled traces chỉ mô tả **tập đã quan sát**, không tự là throughput hoặc p95 toàn hệ thống.

Nếu cần aggregate metrics từ traces, phải kiểm tra pipeline metrics generator/collector, sampling, labels và độ phủ; không dùng field calculation để suy ra traffic không được thu thập.

### 16.4. Giữ trace ID cho link

Nếu tính thêm `duration_seconds` rồi bật Replace all fields khiến `trace_id` mất, data link Tempo có thể không còn tham số. Thử link của hai rows có trace IDs khác nhau, với quyền backend và retention phù hợp.

## 17. SQL: phép tính có điều kiện khi backend cho phép

Một SQL source tương thích có thể tính ratio và xử lý mẫu số ngay ở database:

```sql
SELECT
  service,
  requests_per_second,
  errors_per_second,
  CASE
    WHEN requests_per_second > 0
         AND errors_per_second IS NOT NULL
    THEN 100.0 * errors_per_second / requests_per_second
    ELSE NULL
  END AS error_ratio_pct
FROM service_rates;
```

Bảng `service_rates` là schema minh họa, chỉ chạy nếu thực sự tồn tại. Ưu điểm của cách tính ở backend là có thể định nghĩa điều kiện **mẫu số dương, đủ hai metric** rõ ràng và tái sử dụng giữa dashboards.

Trong panel, Add field from calculation không nhất thiết hỗ trợ ngôn ngữ biểu thức điều kiện đầy đủ như SQL CASE. Nếu bài toán cần policy phức tạp, nên tính ở backend/query/expression phù hợp thay vì giả lập bằng hàng loạt value mappings.

### 17.1. So sánh nơi tính

| Tiêu chí | Backend PromQL/LogQL/SQL | Grafana Add field |
|---|---|---|
| Dữ liệu xử lý | Ngay tại nguồn hoặc backend tương thích | Data frames đã query |
| Logic counter resets | PromQL rate/increase phù hợp | Không tự thay thế |
| Join nhiều khóa | SQL/backend có thể hỗ trợ rõ | Tùy transformation/shape |
| Tái sử dụng nhiều dashboards/alerts | Thường tốt hơn khi quản trị tập trung | Chủ yếu gắn với panel |
| Thử nghiệm nhẹ field dẫn xuất | Có thể, cần thay query | Thuận tiện trong panel |
| Chi phí dữ liệu lớn | Có thể giảm network khi aggregate trước | Có thể phải tải nhiều rows/series |
| Kiểm tra trực quan | Explore/backend query | Transformation debugger/Inspect |

## 18. Các phép tính đa nguồn: khi nào có nghĩa?

| Toán hạng | Field tạo thêm có thể đúng? | Điều kiện |
|---|---|---|
| HTTP error RPS + total HTTP RPS | Error ratio | Cùng service/population/time |
| CPU used + CPU capacity | Utilization | Cùng node, unit, capacity >0 |
| Error log lines/s + all log lines/s | Tỷ lệ dòng log lỗi | Cùng LogQL pipeline/time |
| HTTP RPS + timeout log count/5m | **Không** là HTTP error ratio | Khác đơn vị và dân số |
| Span end-start cùng span | Duration | Cùng timestamp unit/span identity |
| Trace summary + nhiều log lines | Có thể gắn metadata | 1–n; không Sum duration lặp |
| p95 pod A + p95 pod B | **Không** ra p95 toàn service | Phải aggregate distributions |
| Service RPS + per-pod errors | **Không** nếu chưa chuẩn hóa cấp độ | Join 1–n/mẫu số không khớp |

### 18.1. Các tên label không tự giống nhau

Prometheus có thể dùng `service`, Loki `service_name`, Tempo `resource.service.name`. Chỉ Rename field để trùng tên không tự khiến giá trị `checkout` bằng `checkout-api`, hoặc khiến cluster/tenant tương thích. Cần hợp đồng mapping trước khi Join.

### 18.2. Time step lệch làm phép chia thiếu

A có timestamps 10:00, 10:05, 10:10; B có 10:00, 10:06, 10:10. Nếu Outer Join theo Time, sẽ có null ở 10:05 và 10:06. Calculation theo hàng không nên tự nội suy điểm gần nhất khi không có chính sách resampling.

### 18.3. Quyền dữ liệu

Viewer có thể truy vấn Prometheus nhưng không có quyền Loki/Tempo. Missing từ backend không có quyền là **query/permission problem**, không phải số 0. Transformations không vượt qua phân quyền tenant.

## 19. Trung bình tỷ lệ: một sai lầm thống kê thường gặp

| service | Requests | Errors | Error ratio |
|---|---:|---:|---:|
| checkout | 1000 | 10 | 1% |
| payment | 10 | 1 | 10% |

Mean của hai ratios = 5,5%. Nhưng tỷ lệ lỗi của toàn bộ requests:

\[
\frac{\sum errors}{\sum requests}\times100\%
=\frac{11}{1010}\times100\%\approx1{,}089\%.
\]

Muốn SLI toàn hệ thống:

1. Tính tổng errors trên cùng population.
2. Tính tổng requests trên cùng population.
3. Chia **tổng errors / tổng requests**.
4. Kiểm tra mẫu số khác 0 và dữ liệu đủ.
5. Không dùng Reduce row Mean của các ratios nếu mục tiêu là tỷ lệ request toàn hệ thống.

Một phép Mean ratios vẫn có thể hữu ích nếu mục tiêu là **trung bình không trọng số của tỷ lệ từng service** và đã ghi rõ, nhưng không được gọi là toàn bộ request error ratio.

## 20. Unit, threshold và override cho field mới

| Field mới | Dải giá trị | Unit phù hợp | Điều cần kiểm tra |
|---|---|---|---|
| `error_ratio` | 0–1 | Percent (0–1) | 0,02 = 2% |
| `error_ratio_pct` | 0–100 | Percent (0–100) | 2 = 2% |
| `free_capacity_bytes` | Bytes | Bytes/IEC | 4294967296 = 4 GiB |
| `duration_seconds` | Seconds | Seconds | 0,3 s = 300 ms |
| `duration_ms` | Milliseconds | Milliseconds | Giá trị đã chuyển thật chưa? |
| `absolute_clock_drift_seconds` | Seconds, không âm | Seconds | Mất dấu gốc có chủ đích |
| `running_completed_jobs` | Count | Count | Không nhầm với requests/s |
| `moving_mean_rps` | Requests/s | Requests/s | Window size/step rõ |

### 20.1. Percent (0–1) không phải Percent (0–100)

Một giá trị 0,025:

- Trong thang ratio 0–1 ⇒ 2,5%.
- Trong thang 0–100 ⇒ 0,025%.

Không quyết định theo tên field mà phải xem phép tính thực.

### 20.2. Threshold Percentage mode không tự bằng SLO %

Grafana có chế độ ngưỡng theo giá trị tuyệt đối hoặc tỷ lệ trong dải Min/Max. Một field `error_ratio_pct` 0–100 có ngưỡng lỗi 5% có thể cần **Absolute = 5**, không phải Percentage mode của trục.

### 20.3. Alias có thể làm matcher cũ không khớp

Nếu field override theo tên `error_ratio_pct` nhưng alias mới là `http_5xx_pct`, kiểm tra matcher thực sự đang chọn field nào. Đồng thời kiểm tra color, threshold, axis, data link và legend.

### 20.4. No data không được giả làm healthy

Nếu value mapping hiển thị null thành “0% / xanh”, dashboard có thể báo khỏe dù Query B timeout. Dùng **Unknown / No data** khi chưa đủ nguồn.

## 21. Chọn visualization sau calculation

| Mục tiêu | Panel phù hợp | Data shape cần |
|---|---|---|
| Error ratio theo thời gian | Time series | Time + ratio numeric, labels rõ |
| Giá trị lỗi gần nhất | Stat | Một giá trị/reduction có nghĩa |
| Used capacity % | Gauge | Value numeric, min/max hợp lý |
| Nhiều dịch vụ và metrics | Table | Mỗi service/khóa một hàng |
| So nhiều đối tượng | Bar chart | Một đại lượng cùng đơn vị |
| Chỉ số trạng thái | State timeline | Time/state hoặc intervals đúng shape |
| Trace riêng | Trace view/Tempo | Spans có parent-child quan hệ |

**Không bật Replace all fields vô điều kiện**: Time series có thể mất Time, Table mất service, link Tempo mất trace_id.

Một panel có tên “Error ratio 5%” cần biết 5% của service nào, thời gian nào, tử/mẫu ở đâu và dữ liệu có đầy đủ không. Nên giữ data links hoặc Table chi tiết giúp điều tra.

## 22. Quy trình kiểm chứng bằng Explore và Inspect

### Bước 1 — Kiểm tra nguồn

Trong **Explore** với data source đúng:

1. Chạy Query A và B riêng.
2. Ghi environment, cluster, service, time range, tenant.
3. Kiểm tra type/labels/unit.
4. Xác nhận counter vs gauge, Instant vs Range, step.
5. Phân biệt zero, No series, query error.

### Bước 2 — Kiểm tra đầu vào calculation

- Mở **Query inspector** để xem queries/ref IDs, variables sau nội suy (nếu UI hiển thị), interval/step và lỗi backend.
- Mở **Inspect → Data** để xem frames, fields và hàng thực.
- Với nhiều queries, kiểm tra Join/Labels to fields trước.
- Kiểm tra numerator và denominator cùng service/time.

### Bước 3 — Tạo một field và so bằng tay

```text
Input : requests_rps = 100, errors_rps = 2
Binary / → error_ratio = 0.02
Binary *100 → error_ratio_pct = 2.0
Unit: Percent (0–100)
```

Nếu kết quả khác, kiểm tra chọn sai toán hạng, dữ liệu join sai, type string, unit hoặc null.

### Bước 4 — Debug từng transformation

Theo Grafana Docs, một số phiên bản cho xem **input/output** của từng transformation qua biểu tượng debug. Nếu không có, thử disable các bước trong bản sao panel.

Biên bản minh họa:

| Bước | Field mới | Kỳ vọng | Kiểm tra |
|---|---|---|---|
| Query | rps/error_rps | 100/2 | Labels/service đúng |
| Join | Một hàng đủ hai số | 100/2 | Không nhân bản |
| Binary / | error_ratio | 0,02 | Không chia 0 |
| Binary ×100 | error_ratio_pct | 2 | Chọn đúng field |
| Field options | Percent (0–100) | 2% | Thresholds chính xác |
| Visualization | Table/Time series | Đúng service/time | Có thể drill-down |

### Bước 5 — Kiểm tra biên

- errors_rps = 0 và rps >0.
- errors_rps = 0, rps=0.
- errors_rps null, rps >0.
- rps null, errors_rps >0.
- Query error và missing series.
- Field string giống số.
- Join trùng khóa hoặc sai mốc thời gian.
- Thêm service/đổi variables Multi-value/All.
- Đổi Alias nhưng override không cập nhật.
- Bật Replace all fields làm mất khóa.

### Bước 6 — Save và readback

1. Apply panel.
2. **Save dashboard**.
3. Reload với cùng time range/variables.
4. Kiểm tra Inspect Data và field options.
5. Nếu dùng GitOps/provisioning, kiểm tra source-of-truth và deployed dashboard.
6. Thử Viewer permission cho Prometheus/Loki/Tempo và data links đích.

## 23. Tình huống điều tra: payment báo 0% lỗi khi metric B bị mất

**Bối cảnh:** Dashboard Service Health có Query A đo RPS, Query B đo 5xx RPS.

**Query A:**

| service | rps |
|---|---:|
| checkout | 100 |
| payment | 80 |
| inventory | 50 |

**Query B:**

| service | error_rps |
|---|---:|
| checkout | 2 |
| inventory | 5 |

Query B **không có payment**. Sau **Outer Join**, payment có rps=80/error_rps=null. Nếu một transformation tiếp theo **Replace null with 0**, Binary operation sẽ tính 0/80=0, rồi Stat tô xanh.

Phép chia 0/80 đúng toán học, nhưng **không có bằng chứng xác nhận errors_rps bằng 0**.

### 23.1. Cách điều tra

1. Mở Explore Query B chỉ cho payment trong cùng cửa sổ.
2. Kiểm tra nó trả series 0, không trả series, hay lỗi.
3. Xem Query inspector: đúng metric/status/environment/data source?
4. Xem debugger: bước nào đổi null thành 0?
5. Tạm bỏ fill trong bản lab, kiểm tra field ratio.
6. Kiểm tra instrumentation và quyền truy vấn.
7. Đánh dấu payment **Unknown** cho chỉ số lỗi nếu chưa có bằng chứng.
8. Nếu có quy tắc hợp lệ suy ra 0 khi không có 5xx series, định nghĩa rõ ở backend và test cả backend error/thiếu scrape.
9. Sửa value mappings và thresholds để Unknown không bị tô xanh.
10. Save/reload, kiểm thử lại khi Query B không hoạt động.

Kết luận thích hợp: **“Có traffic được ghi nhận ở payment, nhưng chưa đủ dữ liệu xác định tỷ lệ lỗi. Cần kiểm tra nguồn error metric.”**

## 24. Hiệu năng, bảo mật và tái sử dụng

### 24.1. Không tải dữ liệu khổng lồ rồi mới lọc

Nếu query trả hàng nghìn series hoặc rất nhiều log lines, transform sau khi query vẫn có thể tốn network/memory/render. Khi hợp lý:

- Lọc/tổng hợp tại Prometheus/LogQL/SQL.
- Giữ nhãn/khóa cần cho phép tính.
- Không tăng cardinality bằng nhãn request ID không cần thiết.
- Dùng Query inspector để xem hiệu năng và lỗi.
- Xem xét recording rule/backend SLI chung nếu nhiều dashboards sử dụng.

### 24.2. Panel calculation không tự thành Grafana Alerting rule

Một field ratio trong panel không mặc định được evaluator của Grafana Alerting dùng cùng pipeline. Nếu cần cảnh báo, thiết kế query/expression/rule hỗ trợ với chính sách No Data/Error rõ ràng. Màu đỏ của Stat không đồng nghĩa alert đã được cấu hình.

### 24.3. Ẩn field không thay quyền truy cập

Transformations xử lý dữ liệu **đã được truy vấn**. Không dùng Replace all fields, Filter fields hoặc Organize hide làm cơ chế giữ bí mật. Không query secrets/request bodies nhạy cảm rồi chỉ ẩn trên bảng. Backend/data source authorization và tenant boundaries mới là nguồn kiểm soát.

### 24.4. Provisioning

Dashboard được quản lý bằng GitOps thường lưu **thứ tự transformations, phép toán, field Alias, Replace all fields, ref IDs, field options** trong cấu hình panel. Sau thay đổi:

- Review logic phép tính và thứ tự.
- Kiểm tra schema JSON đúng phiên bản Grafana.
- Kiểm tra field names và matcher overrides.
- Deploy và readback trên instance đích.
- Thử Viewer quyền thực.
- Không giả định Save từ UI tồn tại vĩnh viễn nếu provisioning ghi đè.

## 25. Bài thực hành: tạo và xác minh trường tính toán

### Điều kiện

Có Grafana và quyền Edit dashboard **thử nghiệm**, một nguồn dữ liệu tạo được bảng nhiều cột (SQL/TestData tương thích hoặc Prometheus đã chuẩn hóa). Các metric/labels minh họa cần thay bằng nguồn thực trong Explore. Không chỉnh production để giả lập lỗi.

### Phần A — Error ratio

Dữ liệu:

| service | requests_rps | errors_rps |
|---|---:|---:|
| checkout | 100 | 2 |
| payment | 80 | 4 |
| inventory | 50 | 0 |
| notification | 0 | 0 |

1. Tạo Table panel, kiểm tra hai fields numeric cùng hàng.
2. Add field from calculation, Binary `errors_rps / requests_rps` → Alias `error_ratio`.
3. Giữ Replace all fields OFF.
4. Thêm Binary `error_ratio * 100` → Alias `error_ratio_pct`.
5. Đặt Percent (0–100).
6. Xác nhận 2, 5, 0; notification 0/0 phải **không xác định**.
7. Thử threshold đỏ >5% nếu yêu cầu lab; không tô xanh Unknown.

### Phần B — Headroom

| node | capacity_bytes | used_bytes |
|---|---:|---:|
| worker-a | 10737418240 | 6442450944 |

1. Tạo field `free_bytes=capacity_bytes-used_bytes`.
2. Kỳ vọng 4294967296 bytes = 4 GiB.
3. Tạo field `used_ratio=used_bytes/capacity_bytes`.
4. Nhân 100 → `used_pct=60`.
5. Kiểm tra bytes, percent, threshold.
6. Thử capacity=0 và field thiếu; không báo 0% utilization giả.

### Phần C — Reduce row so với Reduce chuỗi

| Time | http_rps | grpc_rps |
|---|---:|---:|
| 10:00 | 80 | 20 |
| 10:01 | 90 | 30 |

1. Reduce row Sum hai columns → 100, 120 RPS.
2. Thử Reduce transformation Mean trên field total_rps qua hai hàng → 110 RPS.
3. Giải thích **100/120** là tổng theo giao thức mỗi mốc, **110** là trung bình hai mốc.
4. Không gọi Reduce Total của 100+120 là 220 requests.
5. Kiểm tra Time vẫn còn nếu vẽ Time series.

### Phần D — Cumulative và Window

| Time | completed_jobs |
|---|---:|
| 10:00 | 2 |
| 10:01 | 3 |
| 10:02 | 1 |
| 10:03 | 4 |

1. Cumulative Total → 2, 5, 6, 10.
2. Cumulative Mean → 2; 2,5; 2; 2,5.
3. Window Mean trailing size 3 tại 10:02 → 2.
4. Sort theo completed_jobs trước Cumulative; quan sát thay đổi thứ tự/tích lũy.
5. Thử timestamps không đều; giải thích window 3 là ba hàng, không tự là ba phút.

### Phần E — Join và dữ liệu thiếu

**A:**

| service | rps |
|---|---:|
| checkout | 100 |
| payment | 80 |

**B:**

| service | errors_rps |
|---|---:|
| checkout | 2 |

1. Outer Join theo service.
2. Kiểm tra payment.errors_rps=null.
3. Tạo ratio; payment phải Unknown.
4. Đổi Inner Join; payment có thể biến mất.
5. Thử một–nhiều join với pod rows và giải thích RPS bị lặp.
6. Không xử lý missing bằng 0 nếu không có hợp đồng dữ liệu.

### Phần F — Loki và Tempo (nếu có)

1. Dùng LogQL metric query cho dòng log lỗi và tổng dòng log cùng cửa sổ.
2. Tạo tỷ lệ **dòng log lỗi**, không gọi HTTP error ratio.
3. Nếu có log JSON `latency_ms` kiểu string, parse/convert đúng.
4. Tạo `latency_seconds=latency_ms/1000`.
5. Giữ `trace_id` string và thử link tới Tempo.
6. Không cộng spans có phần thời gian chồng lấn; không gọi sampled traces là mọi requests.

### Phần G — Nghiệm thu

1. Dùng Query inspector xác minh query/variables/time range.
2. Dùng Inspect Data và debugger xác minh từng field.
3. Tính tay ít nhất ba hàng.
4. Thử 0/null/No data/query error.
5. Đổi variables/step/time range.
6. Save/reload.
7. Nếu có provisioning, readback sau deploy.
8. Thử tài khoản Viewer/data links.

### Phiếu nghiệm thu

| Mã | Điều kiện đạt |
|---|---|
| **AC-01** | Phân biệt fields gốc, fields sau Join, fields tính mới và display options |
| **AC-02** | Nêu được các mode Add field from calculation và cách chúng xử lý hàng |
| **AC-03** | Tính error ratio 2% từ 2/100, đúng dải unit |
| **AC-04** | Phân biệt Percent (0–1) và Percent (0–100) |
| **AC-05** | Giải thích Reduce row khác Reduce toàn series |
| **AC-06** | Cumulative theo đúng thứ tự hàng |
| **AC-07** | Window theo số hàng không tự thành khoảng thời gian |
| **AC-08** | Không cộng RPS thành requests hoặc trung bình p95 thành p95 tổng |
| **AC-09** | Giữ Unknown khi null, thiếu series, mẫu số 0 |
| **AC-10** | Join đúng service/time và không nhân hàng |
| **AC-11** | Alias/unit/threshold/link đúng sau phép tính |
| **AC-12** | Replace all fields không làm mất Time/service/trace_id ngoài ý muốn |
| **AC-13** | Explore/Query inspector/Inspect Data đối chiếu được với phép tính độc lập |
| **AC-14** | Loki logs và Tempo traces không bị gán nhầm ngữ nghĩa requests |
| **AC-15** | Save/reload/provisioning và quyền Viewer được kiểm tra |

## 26. Checklist trước khi bàn giao

- [ ] Field mới trả lời câu hỏi vận hành được viết rõ.
- [ ] Hai toán hạng thuộc đúng service/pod, environment/tenant và time range.
- [ ] Đơn vị/cửa sổ và population của từng field thống nhất.
- [ ] Nếu có Join, khóa và cardinality được xác minh.
- [ ] Dùng đúng mode Binary/Unary/Reduce row/Cumulative/Window/Row index.
- [ ] Không dùng counter raw để thay rate/increase counter-aware.
- [ ] Không cộng rates tùy tiện thành counts.
- [ ] Không lấy Mean của p95 hoặc Mean ratios không trọng số để thay aggregate đúng.
- [ ] Sort/order phù hợp với cumulative/window.
- [ ] Null, No data, 0, query error, NaN/Inf được phân biệt.
- [ ] Không chia khi mẫu số 0/missing.
- [ ] Alias phản ánh đơn vị và ngữ nghĩa.
- [ ] Percent (0–1) và Percent (0–100) không bị đảo.
- [ ] Replace all fields không làm mất Time/keys/link cần thiết.
- [ ] Overrides/thresholds/axis/data links match field mới.
- [ ] Có thể truy lại input values và query source.
- [ ] Đã đối chiếu ít nhất ba hàng với phép tính độc lập.
- [ ] Đã thử variable service/environment, time range và Multi-value.
- [ ] Hiệu năng chấp nhận được, không query dữ liệu quá rộng để tạo một field nhỏ.
- [ ] Dashboard Save/reload và provisioning được readback.
- [ ] Viewer có quyền nguồn/đích; URL không lộ secret.
- [ ] Chỉ số dùng cho Alerting/SLO có nguồn quản trị và policy No Data riêng.

## 27. Câu hỏi tự kiểm tra

1. Vì sao hai fields `Value` từ hai queries chưa chắc tính Binary operation trực tiếp được?
2. Add field from calculation chạy ở Prometheus hay trong Grafana panel?
3. Binary operation khác Reduce row ở chiều dữ liệu nào?
4. Vì sao error ratio % có thể cần hai phép tính chia và nhân 100?
5. Khi nào chọn unit Percent (0–1), khi nào Percent (0–100)?
6. Alias có thay đổi số đo hay không?
7. Replace all fields có thể làm hỏng Time series/data link thế nào?
8. Vì sao All number fields nguy hiểm khi field số có nhiều đơn vị?
9. Abs clock drift có thể che mất thông tin gì?
10. Floor(0,35) khác hiển thị 0,35 với Decimals thế nào?
11. Reduce row Sum HTTP + gRPC RPS khác tổng số request trong giờ ra sao?
12. Cumulative Total bị ảnh hưởng bởi Sort thế nào?
13. Vì sao cộng các điểm RPS không tự ra số requests?
14. Window Mean size 3 có tự là trung bình trong ba phút không?
15. Vì sao Mean của các tỷ lệ per-service có thể sai với tỷ lệ requests toàn hệ thống?
16. Row index As percentile có phải p95 request latency không?
17. Vì sao 0/0 không phải tỷ lệ lỗi 0%?
18. Không có 5xx series có chứng minh 0 lỗi không?
19. Join 1–n làm tỷ lệ sai bằng cách nào?
20. Count_over_time của Loki đếm requests hay dòng log?
21. Khi nào phép trừ end-start cho duration span hợp lệ?
22. Tại sao tổng duration các nested spans khác end-to-end duration?
23. Khi nào nên tính ở backend thay vì transformation?
24. Query inspector và Inspect Data trả lời hai câu hỏi gì khác nhau?
25. Nếu Stat xanh khi Query B mất, cần kiểm tra transformation nào?
26. Vì sao đổi alias có thể làm matcher override mồ côi?
27. Save UI có chắc thắng provisioning từ GitOps không?
28. Panel calculation có tự trở thành alert expression không?
29. Để nghiệm thu field mới, cần lưu những bằng chứng nào ngoài output?
30. Khi nào chỉ nên đặt hai metrics cạnh nhau thay vì tạo ratio?

## Ghi nhớ

**Add field from calculation tạo trường dẫn xuất từ những fields đã có.** Binary/Unary thao tác theo từng hàng; Reduce row tổng hợp nhiều fields cùng hàng; Cumulative/Window xét thứ tự và cửa sổ các hàng; Row index phản ánh vị trí, không phải phân vị của dữ liệu nghiệp vụ.

Quy trình đáng tin là **query đúng → đối tượng/time/unit đúng → Join/transform đúng → phép tính đúng → xử lý null/0 rõ → field options đúng → visualization đúng → readback**. Với Prometheus, tôn trọng counter resets và histogram; với Loki, phân biệt log lines với requests; với Tempo, giữ cấu trúc traces/spans và giới hạn sampling.

**Một field tính toán chỉ được coi là hoàn thành khi người trực có thể truy về các toán hạng, tự tính kiểm tra một hàng, nhận diện dữ liệu thiếu và kiểm chứng cùng query trong Explore/Inspect.**

## Tài liệu tham khảo

- [Grafana Docs — Transform data / Add field from calculation](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/): các mode Binary, Unary, Reduce row, Cumulative, Window, Row index; Alias, Replace all fields.
- [Grafana Learning Path — Create an Add field from calculation transformation](https://grafana.com/docs/learning-paths/data-transformation/add-field-from-calculation/): thao tác tạo field trong panel editor.
- [Grafana Docs — Panel inspector](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/): Inspect Data/Query và xác minh đầu ra.
- [Prometheus Docs — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): arithmetic và vector matching theo labels.
- [Prometheus Docs — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): rate, increase, histogram_quantile.
- [Grafana Loki Docs — Metric queries](https://grafana.com/docs/loki/latest/query/metric_queries/): log rate và count_over_time.
