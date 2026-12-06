# Kiểm tra tương thích bucket, mẫu hỗn hợp và cảnh báo kết quả bị loại

## 1. Tình huống: dashboard p95 biến mất sau một đợt rollout

Bạn vận hành Prometheus cho dịch vụ Java/Spring Boot `checkout`. Dashboard Grafana đang dùng biểu thức p95 latency:

~~~promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

Hệ thống trước đây ổn định, nhưng sau khi cập nhật một số Pod, đường p95 của `checkout` biến mất. Cùng lúc, dịch vụ `payment` vẫn có đường p95 và Prometheus UI cho biết truy vấn thành công.

Không nên kết luận rằng “checkout không còn độ trễ” hoặc “Prometheus bị lỗi toàn bộ”. Các nguyên nhân cần phân biệt gồm:

1. **Không còn dữ liệu đầu vào**: exporter không xuất metric, target ngừng scrape hoặc selector sai.
2. **Đầu vào có nhưng bị loại trong `rate()`**: một time series chứa cả float samples và native histogram samples trong cửa sổ.
3. **Đầu vào của `sum` không đồng nhất kiểu**: cùng nhóm service chứa cả float và histogram samples.
4. **Native histogram không tương thích bố cục bucket**: một số schema không thể quy đổi để cộng.
5. **Classic histogram có các ranh giới bucket khác nhau**: `sum by(le)` vẫn trả kết quả nhưng phân phối tổng hợp có thể **không đúng**.
6. **Bucket cổ điển không hợp lệ**: thiếu `+Inf`, ít hơn hai bucket, không tăng đơn điệu hoặc không đủ quan sát.
7. **Kết quả có `NaN` hoặc series đã stale**: không tương đương với một p95 bằng 0.

Bài thuộc chương **Truy vấn phân phối** của module **OBSERVABILITY_METRICS_PROMETHEUS**. Đây là phần kiến thức vận hành Prometheus từ thu thập metrics theo chuỗi thời gian, scrape/discovery/relabeling, thiết kế nhãn, PromQL đến recording/alerting rules, TSDB, Grafana và kiểm soát cardinality/hiệu năng.

### Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt classic histogram (nhiều float series) với native histogram (histogram sample).
- Kiểm tra ranh giới `le`, bucket `+Inf` và tính đơn điệu của classic histogram.
- Giải thích khi nào native histogram schema tương thích hoặc không tương thích khi `sum`/`rate`.
- Nhận diện **float + histogram trong cùng range** và **float + histogram trong cùng nhóm aggregation**.
- Biết biểu thức nào có thể **loại riêng phần tử kết quả** thay vì báo lỗi toàn bộ query.
- Đọc `warnings` và `infos` từ Prometheus HTTP API.
- Tạo dashboard/alert phát hiện thiếu dữ liệu p95 mà không ngộ nhận là latency thấp.
- Xây quy trình rollout thay đổi histogram an toàn có kiểm tra canary, bucket và schema.

## 2. Hai cách biểu diễn phân phối mà PromQL cần hiểu

### 2.1. Classic histogram: một bộ nhiều float series

Ví dụ một classic histogram đo thời gian xử lý request, đơn vị giây:

~~~text
http_request_duration_seconds_bucket{service="checkout",instance="a",le="0.1"} 80
http_request_duration_seconds_bucket{service="checkout",instance="a",le="0.3"} 96
http_request_duration_seconds_bucket{service="checkout",instance="a",le="1"} 99
http_request_duration_seconds_bucket{service="checkout",instance="a",le="+Inf"} 100
http_request_duration_seconds_sum{service="checkout",instance="a"} 19.4
http_request_duration_seconds_count{service="checkout",instance="a"} 100
~~~

Các giá trị là **counter tích lũy** từ lúc tiến trình khởi động. Mỗi `_bucket{le="..."}` là một **time series có sample kiểu float**, không phải native histogram sample.

Vì bucket cổ điển mang tính tích lũy, giá trị các bucket trong cùng nhóm nhãn và ở cùng mốc phải **không giảm** khi `le` tăng:

~~~text
80 <= 96 <= 99 <= 100
~~~

Bucket `le="+Inf"` cần chứa tổng số quan sát tương ứng với `_count`.

### 2.2. Native histogram: toàn bộ phân phối trong một sample

Native histogram có thể dùng chính tên metric không mang hậu tố `_bucket`, ví dụ:

~~~text
http_request_duration_seconds{service="checkout",instance="a"} <histogram sample>
~~~

Cụm `<histogram sample>` ở đây chỉ là **ký hiệu giải thích**, không phải exposition format để chép vào endpoint metrics. Một sample chứa số lượng quan sát, tổng các giá trị và phân bố bucket, cùng thông tin kiểu counter/gauge.

Native histogram có thể dùng **standard exponential bucket schema** hoặc **custom bucket boundaries** (NHCB). Hai cách có quy tắc quy đổi khác nhau.

### 2.3. Nhớ rõ “mẫu hỗn hợp” là trộn ở đâu

Có ba mức cần phân biệt:

| Tình huống | Ví dụ | Rủi ro |
| --- | --- | --- |
| Một instant vector có cả float và histogram ở **những series khác nhau** | Một Pod phát float, Pod khác phát native histogram | `sum by(service)` có thể loại nhóm khi trộn kiểu |
| Một range vector có float và histogram ở **cùng một series trong cùng cửa sổ** | Nâng cấp instrumentation nhưng giữ nguyên bộ nhãn | `rate()`/`increase()` bỏ phần tử với warn annotation |
| Một lời gọi `histogram_quantile()` nhận cả classic histogram buckets và native histogram samples | Triển khai song song hai metric families | Có thể xử lý riêng từng histogram nếu không va chạm định danh, nhưng không tự làm chúng thành một phân phối chung |

Không gọi classic histogram là “float histogram sample”: đó là **nhiều float samples của nhiều series**. Việc một instant vector chứa các float bucket series là hoàn toàn bình thường đối với classic histogram.

~~~mermaid
flowchart TD
    A["Metrics phân phối"] --> B["Classic histogram"]
    A --> C["Native histogram"]
    B --> D["Nhiều float series<br/>_bucket{le}, _sum, _count"]
    C --> E["Một histogram sample<br/>count, sum, buckets, schema"]
    D --> F["rate từng bucket → sum by(service,le)"]
    E --> G["rate từng native series → sum by(service)"]
    F --> H["histogram_quantile(0.95, ...)"]
    G --> H
    H --> I["P95 duration theo service"]
~~~

## 3. Truy vấn đúng trước khi kiểm tra tương thích

### 3.1. Classic histogram: giữ nhãn `le`

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket{
      job="checkout"
    }[5m])
  )
)
~~~

Giải thích:

1. `rate()` biến **counter tích lũy của mỗi bucket** thành tốc độ quan sát trên giây, xử lý counter reset ở từng instance.
2. `sum by(service,le)` cộng các bucket có **cùng ranh giới `le`** trên các instance.
3. `histogram_quantile(0.95, ...)` ước lượng phân vị từ các bucket đã gộp.

Đối với classic histogram, bỏ `le` trong aggregation làm mất cấu trúc phân phối. Thao tác `rate()` phải đứng **trước `sum()`** để tránh che reset counter của một Pod bằng counter đang tăng của Pod khác.

### 3.2. Native histogram: không có nhãn `le` kiểu classic

~~~promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds{
      job="checkout"
    }[5m])
  )
)
~~~

Ở đây mỗi `rate(...)` là một **histogram sample** chứa tốc độ tăng các thành phần quan sát. `sum by(service)` phải **quy đổi các bố cục bucket tương thích** rồi mới cộng.

**Không dùng `sum by(service,le)` với native histogram** chỉ vì đã quen truy vấn classic; native histograms không được nhận diện bằng nhãn `le` như các float bucket series.

### 3.3. Chọn query theo dữ liệu thực, không theo tên dashboard

| Nguồn dữ liệu | Query cơ sở | Kết quả |
| --- | --- | --- |
| Classic histogram | `rate(metric_bucket[5m])` | Float vector theo `le` |
| Native histogram | `rate(metric[5m])` | Vector histogram samples |
| Classic gộp service | `sum by(service,le)(rate(metric_bucket[5m]))` | Float buckets đã gộp |
| Native gộp service | `sum by(service)(rate(metric[5m]))` | Native histograms đã gộp, nếu tương thích |
| Classic p95 | `histogram_quantile(0.95, sum by(service,le)(rate(metric_bucket[5m])))` | Float p95 ước lượng |
| Native p95 | `histogram_quantile(0.95, sum by(service)(rate(metric[5m])))` | Float p95 ước lượng |

Nếu exporter không phát histogram theo cách đang truy vấn, một query có cú pháp hợp lệ vẫn có thể trả **No data**.

## 4. Bucket cổ điển khác nhau: lỗi nguy hiểm dù query vẫn trả số

### 4.1. Một ví dụ rollout thay đổi bucket boundaries

Giả sử trước rollout, Pod A có các bucket:

~~~text
# Các số sau là counts trong một giai đoạn giả định; bỏ nhãn thời gian để minh họa.
Pod A:
le="0.1"      80
le="0.3"      90
le="+Inf"    100
~~~

Sau rollout, Pod B được cấu hình ranh giới khác:

~~~text
Pod B:
le="0.2"      90
le="0.5"      99
le="+Inf"    100
~~~

Tổng mỗi Pod đều có 100 quan sát. Cả hai histogram **riêng lẻ** có thể hợp lệ, nhưng ranh giới bucket khác nhau.

Nếu cộng theo `le` trên toàn service, bạn thu được:

| `le` | Bucket sum tại ranh giới đó | Số quan sát thật của toàn service ≤ le |
| --- | ---: | --- |
| 0.1 | 80 (chỉ từ A) | Không suy ra được vì B không có bucket 0.1 |
| 0.2 | 90 (chỉ từ B) | Không suy ra được vì A không có bucket 0.2 |
| 0.3 | 90 (chỉ từ A) | Không suy ra được vì B không có bucket 0.3 |
| 0.5 | 99 (chỉ từ B) | Không suy ra được vì A không có bucket 0.5 |
| +Inf | 200 (từ A và B) | 200 |

Dãy tổng theo `le` là `80,90,90,99,200`, **vẫn không giảm**, nên `histogram_quantile()` có thể cho ra một con số **không kèm annotation về tính đơn điệu**. Nhưng các bucket dưới `+Inf` đã không bao gồm cùng tập các Pod, nên phân phối tổng **không đại diện đúng 200 request**.

**Đây là khác biệt căn bản:** với classic histograms, `sum by(le)` **không tự nội suy/đổi ranh giới** khi nhiều instance dùng danh sách bucket khác nhau. Không có warning **không đảm bảo thống kê đúng**.

### 4.2. Kiểm tra tập ranh giới bucket và số series đóng góp

Xem các ranh giới hiện diện cho metric:

~~~promql
count by (service, le) (
  http_request_duration_seconds_bucket{
    job="checkout"
  }
)
~~~

Ví dụ nếu mỗi Pod phải xuất **một series trên mỗi ranh giới `le`**, các giá trị count theo `le` của cùng service cần bằng nhau và phù hợp số Pod thực tế có histogram.

Tuy nhiên:

- `count by(le)` cho thấy **có bao nhiêu series hiện diện trên mỗi ranh giới**, không xác minh trực tiếp từng Pod có cùng schema.
- Một Pod chưa tạo meter vì chưa có traffic có thể chưa xuất histogram.
- Một scrape bị lỗi hoặc có sample stale có thể làm số series tạm thời giảm.
- Việc có cùng số lượng series theo `le` không chứng minh các **tập instance** đóng góp giống nhau.

Để kiểm tra sâu, xem bucket labels ở dạng Table:

~~~promql
http_request_duration_seconds_bucket{job="checkout"}
~~~

và nhóm theo `instance,le`. Nếu có nhãn `namespace`, `cluster`, `version`, giữ chúng khi điều tra để không gộp hai môi trường có cấu hình khác nhau.

### 4.3. Chia nhóm theo phiên bản khi rollout có chủ đích

Trong giai đoạn canary, nếu mọi Pod đã có nhãn `version` ổn định, có thể truy vấn riêng:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, version, le) (
    rate(http_request_duration_seconds_bucket{
      job="checkout"
    }[5m])
  )
)
~~~

Như vậy không trộn ranh giới khác nhau **giữa các version**. Điều này chỉ hợp lệ khi **các Pod trong cùng version** dùng cấu hình bucket thống nhất.

Sau khi hoàn tất rollout, nên đưa mọi replica của một service về **cùng bucket schema cổ điển** trước khi tính p95 toàn service. Không giữ nhãn version ở SLO lâu dài nếu mục tiêu thật sự là một phân phối gộp trên toàn traffic.

## 5. Bucket cổ điển phải tăng đơn điệu

### 5.1. Quy tắc bắt buộc

Với mỗi histogram cổ điển có cùng nhãn ngoại trừ `le`:

~~~text
le="0.1"   80
le="0.3"   96
le="1"     99
le="+Inf" 100
~~~

Các bucket phải **không giảm** khi `le` tăng. Giá trị bằng nhau ở hai bucket liền kề là hợp lệ: có thể không có quan sát nào trong khoảng giữa hai ranh giới.

### 5.2. Điều gì xảy ra nếu bucket không đơn điệu?

Giả sử input đã được xử lý qua `sum(rate(...))` thành:

~~~text
le="0.1"    80
le="0.3"    78
le="1"      99
le="+Inf"  100
~~~

Bucket `le="0.3"` thấp hơn `le="0.1"` là **bất hợp lý** với cumulative histogram.

Trong các phiên bản Prometheus hiện đại, `histogram_quantile`:

1. Bỏ qua sai khác rất nhỏ có thể đến từ sai số số thực, với ngưỡng tương đối được tài liệu mô tả là khoảng `1e-12` tổng của hai bucket liên tiếp.
2. Nếu vẫn có giảm, nâng bucket sau lên ít nhất bằng bucket trước để cưỡng chế tính đơn điệu.
3. Ghi một **info-level annotation** liên quan việc sửa tính đơn điệu, ví dụ thông điệp `input to histogram_quantile needed to be fixed for monotonicity`.

Điều đó có nghĩa **query vẫn có thể trả p95** nhưng dữ liệu đã phải được “chữa” tạm thời. Không coi đây là bằng chứng instrumentation đúng; cần tìm nguồn gây sai bucket.

### 5.3. Vì sao có input sai?

- Cùng service trộn **bucket boundaries khác nhau** và aggregation không đúng.
- Dữ liệu từ một exporter phát bucket không theo semantics cumulative.
- Recording rules trộn nhãn/metric families sai.
- Sai số floating-point khi tổng hợp rates có độ lớn rất nhỏ.
- Dữ liệu được đổi/ghi bằng một hệ thống trung gian không tuân thủ cấu trúc histogram.
- Metric relabeling drop một số buckets mà không xét tính đầy đủ.
- Nhãn `le` được thay đổi hoặc encode sai.

**Không sửa p95 bằng cách cắt các giá trị “xấu” ở Grafana.** Hãy kiểm tra nguồn trước khi tối ưu cách trình bày.

## 6. Kiểm tra số bucket, `+Inf`, zero observations và `NaN`

### 6.1. Điều kiện của classic histogram

Hàm `histogram_quantile(φ, b)` cần cấu trúc classic histogram hợp lệ:

- Có **ít nhất hai ranh giới bucket**.
- Ranh giới cao nhất phải là `le="+Inf"`.
- Bucket counts phải không giảm khi `le` tăng.
- Với `φ` hợp lệ, phải có dữ liệu quan sát để suy ra phân vị.

Nếu classic histogram thiếu `+Inf` hoặc chỉ có một bucket, `histogram_quantile` có thể trả **`NaN`**, không phải một latency 0.

Nếu không có quan sát, kết quả phân vị cũng là `NaN`. Khi phân vị nằm trong bucket `+Inf`, Prometheus trả **ranh giới cao nhất trước `+Inf`** theo quy tắc classic histogram; giá trị đó là ước lượng giới hạn, không phải duration tối đa thực tế.

### 6.2. Cách kiểm tra bucket cao nhất

~~~promql
# Series +Inf có mặt theo những nhãn nào?
http_request_duration_seconds_bucket{
  job="checkout",
  le="+Inf"
}
~~~

~~~promql
# Bao nhiêu series +Inf theo service?
count by (service) (
  http_request_duration_seconds_bucket{
    job="checkout",
    le="+Inf"
  }
)
~~~

Nếu số series `+Inf` giảm đột ngột sau một rollout, hãy so sánh với số instance phát các bucket còn lại và trạng thái `up`.

### 6.3. Truy vấn khác nhau giữa 0, No data và NaN

| Trạng thái | Ý nghĩa điển hình | Hành động |
| --- | --- | --- |
| P95 là 0 | Phép tính có giá trị số 0 | Kiểm tra metric thực sự đo thời lượng rất nhỏ hay input bất thường |
| P95 là `NaN` | Không đủ/cấu trúc histogram không hợp lệ hoặc phép toán không xác định | Kiểm tra bucket, observations, annotations |
| Không có series | Input bị thiếu, không match, nhóm bị loại do mix/compatibility | Kiểm tra từng bước từ source tới `sum` |
| P95 tăng rất mạnh | Latency tăng thật hoặc cấu hình bucket mới làm ước lượng đổi | Đối chiếu traffic, version và bucket/schema |
| P95 không đổi trong khi deploy | Có thể chỉ còn data từ Pod cũ hoặc dashboard đang dùng recording rule stale | Kiểm tra số Pod/series đóng góp |

Một panel Grafana hiển thị “No data” **không** chứng minh application khỏe và cũng không có nghĩa p95 bằng 0.

## 7. Native histogram: bố cục bucket có thể quy đổi nhưng không phải lúc nào cũng được

### 7.1. Standard exponential schemas

Native histograms thường dùng các bucket theo tỷ lệ lũy thừa. Hai native histogram có thể dùng **độ phân giải khác nhau** (ví dụ một schema có nhiều bucket hơn).

Prometheus có khả năng **reconcile** để đưa các histogram về bố cục tương thích trước khi:

- Tính toán nhị phân giữa hai histogram có thể ghép.
- Tổng hợp nhiều histogram bằng `sum`/`avg`.
- Thực hiện các hàm range có hỗ trợ histogram như `rate`.

Một trường hợp thường gặp là **giảm độ phân giải** của schema có nhiều bucket về schema tương thích thô hơn. Vì thế, sau rollout từ cấu hình bucket chi tiết sang cấu hình ít chi tiết, query có thể **vẫn chạy**, nhưng **độ chính xác p95 có thể giảm** vì dữ liệu đã quy về resolution thấp hơn.

### 7.2. Custom bucket boundaries (NHCB)

Native histogram cũng có thể lưu **custom bucket boundaries**. Loại này hữu ích khi muốn bảo toàn các mốc bucket truyền thống hoặc thiết kế ngưỡng riêng.

Nhưng hai native histograms với **hai danh sách custom boundaries khác nhau** thường **không merge được** như hai standard exponential schemas chỉ khác độ phân giải.

Nếu chúng cùng bị đưa vào một `sum by(service)` hoặc một phép kết hợp histogram cần chung bố cục, Prometheus có thể **loại phần tử kết quả của nhóm đó** và phát **warn-level annotation**.

Điều kiện “cùng tên metric” hoặc “cùng nhãn service” **không đảm bảo bucket tương thích**.

### 7.3. Ví dụ một nhóm được giữ, một nhóm bị loại

Giả sử:

~~~text
service="checkout":
  Pod a: native histogram custom boundaries [0.1, 0.3, 1.0]
  Pod b: native histogram custom boundaries [0.2, 0.5, 1.0]
  => có nguy cơ không reconcile được

service="payment":
  Pod p1: native histogram standard exponential schema X
  Pod p2: native histogram standard exponential schema Y, tương thích khi giảm resolution
  => có thể cộng được
~~~

Chạy:

~~~promql
sum by (service) (
  rate(http_request_duration_seconds[5m])
)
~~~

Khi dữ liệu checkout không tương thích, **histogram của checkout có thể biến mất khỏi output** kèm warning, trong khi **payment vẫn xuất hiện**.

Vì thế HTTP query có thể báo `status="success"` và vẫn trả dữ liệu, **không đồng nghĩa mọi service đều được tính đầy đủ**.

### 7.4. Một sơ đồ ra quyết định

~~~mermaid
flowchart TD
    A["sum by(service)(rate(native_histogram[5m]))"] --> B{"Mỗi range có chỉ histogram samples?"}
    B -->|"Không: cùng series trộn float/hist"| C["rate bỏ series liên quan + warn"]
    B -->|"Có"| D{"Mỗi service chỉ có histogram samples?"}
    C --> D
    D -->|"Không: cùng nhóm float + histogram"| E["sum bỏ nhóm liên quan + warn"]
    D -->|"Có"| F{"Bucket layouts có thể reconcile?"}
    F -->|"Có"| G["Quy đổi schema tương thích rồi tổng hợp"]
    F -->|"Không"| H["Bỏ phần tử kết quả của nhóm + warn"]
    G --> I["histogram_quantile tính p95"]
~~~

Sơ đồ giản lược nhằm khoanh vị trí mất dữ liệu; các hàm và toán tử khác có quy tắc riêng, không suy rộng rằng mọi phép dùng native histogram đều phát warning giống nhau.

## 8. Mẫu hỗn hợp bên trong một range: `rate()` có thể bỏ chuỗi

### 8.1. Trường hợp rollout chuyển kiểu sample

Giả sử cùng một series có tập nhãn cố định:

~~~text
http_request_duration_seconds{service="checkout",instance="a"}
~~~

Trong một cửa sổ 5 phút, backend chứa:

~~~text
12:00:00  float sample
12:00:15  float sample
12:00:30  native histogram sample
12:00:45  native histogram sample
12:01:00  native histogram sample
~~~

Đây là ví dụ *giả định* của một lần thay đổi instrumentation **trên cùng tên metric và cùng label set**. Chỉ một số kiểu nâng cấp mới gây ra tình trạng này; classic histogram có metric `_bucket` thường mang tên khác với native histogram gốc và **không mặc nhiên là một series hỗn hợp**.

Nếu chạy:

~~~promql
rate(http_request_duration_seconds[5m])
~~~

Prometheus phát hiện **cả float lẫn histogram samples trong range của cùng một series** và **bỏ phần tử kết quả đó**, kèm **warn-level annotation**.

Các hàm tương tự áp dụng quy tắc bỏ phần tử với range hỗn hợp:

~~~promql
increase(http_request_duration_seconds[5m])
delta(http_request_duration_seconds[5m])
~~~

Trong đó `rate`/`increase` dành cho counters, `delta` dành cho gauges. Không dùng `delta` để “né” warning cho counter histogram; dữ liệu hỗn hợp vẫn không tạo thành một phân phối nhất quán.

### 8.2. Một cảnh báo có thể bị bỏ sót khi range bị loại

Nếu rule:

~~~promql
histogram_quantile(
  0.95,
  sum by(service) (
    rate(http_request_duration_seconds[5m])
  )
) > 0.5
~~~

mất toàn bộ phần tử checkout trong `rate`, biểu thức so sánh sẽ **không có sample checkout** để cảnh báo, dù latency thực tế đang xấu.

Không thay `No data` bằng 0 rồi xem như p95 đã đạt SLO. Cần giám sát **tính đầy đủ dữ liệu phân phối** bên cạnh ngưỡng latency.

### 8.3. Cửa sổ chồng lấp thời điểm đổi kiểu

Ví dụ scrape interval 15 giây và `rate[5m]`. Trong một khoảng sau khi chuyển kiểu, cửa sổ 5 phút vẫn chứa cả float và histogram, khiến phần tử bị bỏ.

Khi các float samples cũ ra khỏi cửa sổ, `rate` có thể trả kết quả lại nếu đã đủ histogram samples mới hợp lệ. Thời gian cụ thể phụ thuộc:

- Khoảng `[5m]`, tần suất scrape, thời điểm chuyển kiểu.
- Số histogram samples mới trong cửa sổ.
- Counter reset và thay đổi schema.
- Backend có đọc được toàn bộ mẫu hay không.

Nếu cần tránh khoảng trống trong SLO, hãy **thiết kế migration theo metric name/schema mới** hoặc duy trì song song hai nguồn có kiểm soát rồi chuyển dashboard/rules khi dữ liệu đã ổn định.

## 9. Mẫu hỗn hợp trong một nhóm `sum()` hoặc `avg()`

Đây là tình huống khác với range hỗn hợp.

Giả sử tại cùng evaluation time, `rate(metric[5m])` trả:

~~~text
service="checkout", instance="a": float value 2.0
service="checkout", instance="b": native histogram sample
service="payment", instance="p": native histogram sample
~~~

Nếu gọi:

~~~promql
sum by (service) (
  rate(metric[5m])
)
~~~

thì nhóm checkout chứa **cả float và histogram sample**. `sum` không thể cộng hai loại vào một giá trị thống nhất; nó **loại phần tử checkout** và phát **warn-level annotation**. Nhóm payment, nếu hợp lệ, vẫn có thể trả histogram.

Điều tương tự áp dụng với `avg` trên nhóm chứa cả hai loại. Các aggregation như `min`/`max`/`quantile` có quy tắc khác: chúng chỉ xử lý float samples và bỏ qua native histogram samples với info-level annotation, **không** phải tính “phân vị giữa các histogram”.

### 9.1. Phân biệt ba tình huống

| Phép toán | Dữ liệu hỗn hợp | Xử lý điển hình |
| --- | --- | --- |
| `rate(metric[5m])` | Float và histogram **trong một range của cùng series** | Bỏ series kết quả; warning |
| `sum by(service)(v)` | Float và histogram **cùng nhóm service** | Bỏ nhóm kết quả; warning |
| `quantile(0.95,v)` | Instant vector có histogram samples | Bỏ qua histogram, tính từ float nếu có; info annotation |
| `max(v)` hoặc `min(v)` | Instant vector có histogram samples | Bỏ qua histogram, chỉ xét float; info annotation |
| `histogram_count(v)` | Float và native histograms trong instant vector | Chỉ xử lý native histograms, bỏ qua float |
| `histogram_quantile(φ,v)` | Classic buckets và native histograms | Xử lý theo từng histogram khi đủ nhận diện, không collision |
| `avg_over_time(metric[1h])` | Một range có cả float và histogram | Bỏ phần tử đó; warning |

**Không áp dụng một quy tắc chung** “mẫu hỗn hợp luôn bị bỏ” cho mọi hàm. Phải xác định phép toán và **địa điểm xảy ra trộn**.

### 9.2. Binary operators cũng có các trường hợp bị loại

- `+` và `-` giữa hai histogram samples có định nghĩa, nhưng cần lưu ý counter/gauge flavor và khả năng reconcile bucket.
- `*` giữa histogram và scalar có định nghĩa; `histogram / scalar` có định nghĩa khi histogram ở **bên trái**.
- Nhiều phép float/histogram hoặc histogram/histogram khác không hợp lệ và **mẫu matching bị loại**, có thể đi kèm info annotation.
- So sánh giữa hai histogram chỉ hỗ trợ `==` và `!=`; các so sánh thứ tự như `>` hay `<` không được áp dụng trực tiếp.

Đừng dùng một phép so sánh số học trên histogram rồi coi kết quả rỗng là bằng chứng SLO đạt.

## 10. Lỗi tương thích theo thời gian và counter reset

### 10.1. Cùng một native series thay schema giữa các lần scrape

Một series native histogram có thể thay schema mà vẫn giữ cùng tập nhãn. Khi chạy:

~~~promql
rate(http_request_duration_seconds[5m])
~~~

Prometheus phải reconcile histogram samples trong range. Nếu schema mới có thể chuyển về dạng chung hợp lệ, phép tính có thể tiếp tục.

Nhưng nếu thay đổi làm hai histogram **không thể quy đổi chung**, phần tử kết quả tương ứng có thể bị loại kèm warn-level annotation.

### 10.2. Schema thay đổi có thể được coi là reset

Với histogram counter, việc xác định reset phức tạp hơn so với counter float:

- Bucket count hoặc tổng số quan sát giảm.
- Một bucket đã từng có dữ liệu đột nhiên biến mất.
- Độ rộng zero bucket giảm.
- Schema đổi theo cách **không phải giảm độ phân giải tương thích**.

PromQL `resets()` có thể giúp quan sát hiện tượng:

~~~promql
resets(http_request_duration_seconds[1h])
~~~

Với native histogram counter, đây là số reset được Prometheus xác định theo semantics histogram. **Chuyển từ float sang histogram hoặc ngược lại** trong cùng series cũng được tính như một reset theo quy tắc của `resets`.

Không coi mọi schema change là reset; **giảm độ phân giải tương thích** có thể không bị tính như reset. Kiểm tra annotations của `rate()` cùng lịch triển khai để kết luận.

### 10.3. Phân biệt reset với cảnh báo bucket không tương thích

| Quan sát | Có thể đang xảy ra |
| --- | --- |
| `resets()` tăng ở một Pod | Counter reset do restart hoặc đổi histogram schema không tương thích |
| `rate()` bỏ series và cảnh báo | Mixed float/hist trong range hoặc không reconcile được |
| `rate()` trả histogram nhưng `sum by(service)` bỏ nhóm | Xung đột kiểu trong group hoặc bucket layouts giữa các instance không tương thích |
| `histogram_quantile()` trả `NaN` | Histogram không có observations, cấu trúc classic không đủ, hoặc trường hợp toán học đặc biệt |
| P95 thay đổi sau schema downgrade | Độ phân giải và cách nội suy đã thay đổi, có thể không phải sự cố ứng dụng |

Cần kiểm tra **tầng nào** của biểu thức lần đầu mất sample thay vì chỉ xem biểu đồ cuối cùng.

## 11. Đọc cảnh báo kết quả bị loại qua HTTP API

### 11.1. Query thành công có thể có warning

Prometheus HTTP API trả JSON. Ngoài `status` và `data`, response có thể có:

- `warnings`: các cảnh báo về lỗi cục bộ **không chặn toàn bộ truy vấn**.
- `infos`: annotation mức thông tin, ví dụ các phép toán bỏ qua mẫu không hỗ trợ hoặc histogram phải chỉnh tính đơn điệu.

Ví dụ **minh họa cấu trúc**:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": []
  },
  "warnings": [
    "Một hoặc nhiều phần tử kết quả đã bị loại do dữ liệu không tương thích"
  ],
  "infos": [
    "Thông tin bổ sung về dữ liệu hoặc phép toán"
  ]
}
~~~

Các chuỗi tiếng Việt trong ví dụ **không phải thông báo nguyên văn của Prometheus**. Thông điệp thực tế tùy phiên bản và loại lỗi. `warnings`/`infos` có thể **không xuất hiện** khi không có annotation.

**Đặc biệt:** HTTP 200 và `"status":"success"` không phải chứng nhận toàn bộ các service đã được tính; API có thể trả **một phần dữ liệu thành công** kèm warning.

### 11.2. Kiểm tra bằng curl và jq

Với Prometheus có thể truy cập qua `http://127.0.0.1:9090`:

~~~bash
curl --fail --silent --show-error --get \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum by(service)(rate(http_request_duration_seconds[5m]))' \
  | jq '{
      status: .status,
      warnings: (.warnings // []),
      infos: (.infos // []),
      resultType: .data.resultType,
      resultCount: (.data.result | length)
    }'
~~~

`jq` là công cụ đọc JSON tùy chọn; nếu chưa cài, dùng bất kỳ JSON viewer an toàn nào để xem các trường trên.

Kiểm tra tiếp phép tính cuối:

~~~bash
curl --fail --silent --show-error --get \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=histogram_quantile(0.95, sum by(service)(rate(http_request_duration_seconds[5m])))' \
  | jq '{status, warnings: (.warnings // []), infos: (.infos // []), data}'
~~~

Ở production, URL/auth/TLS phải phù hợp hệ thống; không dùng loopback ví dụ nếu Prometheus nằm trên host/container khác.

### 11.3. Kiểm tra một bước trong range query

Dashboard Grafana thường dùng `/api/v1/query_range` và đánh giá một biểu thức tại nhiều mốc. Một nhóm có thể bị loại **chỉ trong vài bước** trùng giai đoạn rollout.

Để điều tra:

1. Chọn một thời điểm T mà p95 biến mất.
2. Chạy **instant query với tham số `time=T`** để cố định evaluation time.
3. Đọc `warnings`/`infos` và `data.result`.
4. Chọn T trước/sau rollout để so sánh.
5. Đảm bảo cửa sổ `[5m]` không bị hiểu nhầm thành chỉ có dữ liệu ở đúng timestamp T.

Ví dụ:

~~~bash
curl --fail --silent --show-error --get \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=rate(http_request_duration_seconds[5m])' \
  --data-urlencode 'time=2026-12-06T02:30:00Z' \
  | jq '{status, warnings: (.warnings // []), infos: (.infos // []), data}'
~~~

Timestamp là **mốc ví dụ**; cần thay bằng thời điểm thực sự có dữ liệu trong retention và đúng múi giờ đang dùng.

### 11.4. Thông điệp mức info cũng đáng xem

Một trường hợp Prometheus có thể trả kết quả nhưng vẫn có info annotation:

~~~text
input to histogram_quantile needed to be fixed for monotonicity
~~~

Điều này gợi ý classic histogram bucket input đã không đơn điệu và Prometheus phải chỉnh lại. Đó không phải một warning làm drop series; p95 vẫn có thể xuất hiện nhưng cần điều tra chất lượng dữ liệu.

Không giới hạn việc giám sát chất lượng vào những query trả HTTP lỗi. Một query không lỗi HTTP vẫn có thể bị mất một nhóm kết quả quan trọng.

## 12. Quy trình chẩn đoán “p95 checkout biến mất”

Đi từ nguồn đến kết quả, mỗi bước đều phải xem **series nào còn tồn tại**, **giá trị mẫu thuộc kiểu gì** và **cảnh báo nào xuất hiện**.

### Bước 1 — Xem tình trạng scrape

~~~promql
up{job="checkout"}
~~~

Một `up=0` nghĩa là target được biết nhưng scrape thất bại. Nếu mất hoàn toàn `up`, cần kiểm tra service discovery, relabeling, tên job, namespace, Pod và quyền truy cập.

### Bước 2 — Xác định đúng metric family

Classic:

~~~promql
http_request_duration_seconds_bucket{job="checkout"}
~~~

Native:

~~~promql
http_request_duration_seconds{job="checkout"}
~~~

Không chỉ nhìn tên metric trong tài liệu; kiểm tra exporter và kết quả Table của hệ thống thực. Tùy cấu hình, một ứng dụng có thể xuất classic, native hoặc cả hai dưới **những tên khác nhau**.

### Bước 3 — Chạy `rate` từng instance

Native:

~~~promql
rate(http_request_duration_seconds{job="checkout"}[5m])
~~~

Nếu chỉ một số instance biến mất ở bước này, tập trung vào **dữ liệu trong range** của từng instance, không vội đổ lỗi cho aggregation toàn service.

Classic:

~~~promql
rate(http_request_duration_seconds_bucket{job="checkout"}[5m])
~~~

Nếu mất một hoặc nhiều bucket, kiểm tra tính đầy đủ và các label matchers.

### Bước 4 — Kiểm tra số series theo service

Với native input:

~~~promql
count by (service) (
  rate(http_request_duration_seconds{job="checkout"}[5m])
)
~~~

Tuy nhiên `count()` chỉ đếm **các phần tử đã được `rate` trả về**. Nó **không chứng minh những series bị loại không tồn tại**. Phải đối chiếu với số instance/Pod kỳ vọng và metrics scrape của nguồn.

### Bước 5 — Thử `sum` riêng

~~~promql
sum by (service) (
  rate(http_request_duration_seconds{job="checkout"}[5m])
)
~~~

Nếu `rate` có kết quả nhưng checkout biến mất tại `sum`, nghi ngờ **trộn float/hist trong cùng group** hoặc **native histogram bucket layouts không tương thích**. Kiểm tra `warnings`.

Với classic, xem bucket sum:

~~~promql
sum by (service, le) (
  rate(http_request_duration_seconds_bucket{job="checkout"}[5m])
)
~~~

Nếu query trả số nhưng các `le`/instance không đồng nhất, không coi phân phối đã đúng.

### Bước 6 — Thử `histogram_quantile` cuối

~~~promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds{job="checkout"}[5m])
  )
)
~~~

Nếu histogram ở bước 5 có nhưng p95 là `NaN` hoặc thiếu, xem tình trạng empty observations, schema, loại histogram và `infos`.

### Bước 7 — Đối chiếu rollout

Kiểm tra thời điểm thay đổi:

- Phiên bản client library hoặc SDK metrics.
- Cấu hình classic bucket boundaries và native histogram schema.
- Nhãn metric và target relabeling.
- Flags native histogram hoặc chuyển đổi từ classic sang native.
- Restart và counter reset.
- Cửa sổ rate có cắt qua thời điểm chuyển đổi kiểu sample hay không.

### Bước 8 — Xác minh từng dịch vụ

Nếu checkout biến mất nhưng payment còn p95, không chỉ báo “all good” vì API thành công. Với một **nguồn danh sách service kỳ vọng**, kiểm tra những service cần có p95 nhưng không xuất hiện.

## 13. Tạo cảnh báo khi kết quả phân phối bị thiếu

### 13.1. Cảnh báo latency không bao phủ missing data

Một alert thông thường:

~~~yaml
groups:
  - name: http-latency
    interval: 30s
    rules:
      - alert: HighCheckoutP95Latency
        expr: |
          histogram_quantile(
            0.95,
            sum by(service) (
              rate(http_request_duration_seconds{
                job="checkout"
              }[5m])
            )
          ) > 0.5
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "P95 duration của {{ $labels.service }} > 500 ms"
~~~

Nếu phần tử checkout bị loại **trước phép so sánh**, alert này không có phần tử checkout để firing. **Không có cảnh báo latency** không chứng minh latency vẫn dưới ngưỡng.

### 13.2. Với một service cụ thể có yêu cầu p95 bắt buộc

~~~yaml
groups:
  - name: checkout-histogram-presence
    interval: 1m
    rules:
      - alert: CheckoutP95Missing
        expr: |
          absent(
            histogram_quantile(
              0.95,
              sum by(service) (
                rate(http_request_duration_seconds{
                  job="checkout",
                  service="checkout"
                }[5m])
              )
            )
          )
        for: 5m
        labels:
          severity: critical
          service: checkout
        annotations:
          summary: "Không có kết quả p95 histogram cho checkout"
          description: "Kiểm tra HTTP API warnings/infos, rate, sum và dữ liệu scrape."
~~~

Điều kiện này phát hiện **không còn bất kỳ sample p95 nào** phù hợp biểu thức; nó không khẳng định nguyên nhân là bucket không tương thích. Nó cũng có thể firing **trước khi ứng dụng có lần đo đầu tiên** hoặc khi histogram chưa được instrument.

### 13.3. Nhiều service: dùng inventory để tìm nhóm thiếu

Giả sử hệ thống chủ động xuất metric inventory:

~~~text
service_latency_slo_expected{service="checkout"} 1
service_latency_slo_expected{service="payment"} 1
service_latency_slo_expected{service="search"} 1
~~~

Đây là **metric giả định**, không tự có trong Prometheus. Với native histogram:

~~~promql
service_latency_slo_expected == 1
unless on(service)
histogram_quantile(
  0.95,
  sum by(service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

Kết quả giữ những service **được kỳ vọng có p95** nhưng **không có sample p95 tương ứng**.

Lưu ý:

- Nếu p95 là sample **`NaN` nhưng vẫn hiện diện**, `unless` **không coi đó là missing**; cần kiểm tra `NaN`/chất lượng histogram riêng.
- Nếu inventory mất dữ liệu, quy tắc này không tự phát hiện đối tượng cần giám sát.
- Một service chưa có bất kỳ request nào có thể chưa tạo histogram; phải quyết định thời gian grace period và điều kiện có traffic.
- Để gắn `cluster`/`namespace`, giữ các nhãn đó trên cả inventory và p95 query rồi ghép bằng `on(cluster,namespace,service)`.

### 13.4. Không nhầm warning với rule evaluation error

Có hai lớp tình trạng khác nhau:

1. **Query có warning/infos nhưng vẫn thành công**, trả ít phần tử hơn: alert expression có thể chạy nhưng **không thấy service quan trọng**.
2. **Query lỗi thực sự** (parse/execution error, timeout): Prometheus rule evaluation có thể thất bại; cần giám sát sức khỏe rule engine.

Không dùng mỗi `promtool check rules` để kết luận kết quả p95 đúng. Công cụ kiểm tra cú pháp/cấu trúc rules, không thay thế kiểm tra data types, bucket compatibility và warnings trên môi trường có dữ liệu thật.

## 14. Di chuyển classic sang native: không trộn sai để “lấp khoảng trống”

### 14.1. Chiến lược khuyến nghị

Trong một cuộc migration an toàn:

1. Xác định ứng dụng và backend nào hỗ trợ native histograms; kiểm tra **đúng phiên bản** Prometheus, Micrometer/client và remote storage.
2. Liệt kê metric names, nhãn, unit, classic buckets và native schema đang được dùng.
3. Trong canary, xuất song song hoặc dùng **metric names phân biệt rõ** để có thể kiểm chứng hai phương pháp mà không trộn sample types cùng series.
4. Tạo hai truy vấn p95 **riêng** (classic và native), quan sát traffic, missing instances và warnings.
5. So sánh các estimate, hiểu độ chính xác phụ thuộc bucket boundaries và resolution, không kỳ vọng hai p95 phải tuyệt đối bằng nhau.
6. Chuyển dashboard và rules có kiểm soát, giữ cửa sổ chuyển tiếp và rollback rõ ràng.
7. Chỉ gộp native histograms khi schema/kiểu đồng nhất hoặc được Prometheus xác nhận có thể reconcile.
8. Dọn metric families và recording rules cũ sau khi hoàn tất migration; tránh để hai nguồn cùng tên/nhãn gây mơ hồ.

### 14.2. Không cộng classic float buckets với native histogram sample bằng `sum`

Ví dụ không hợp lý về loại mẫu:

~~~promql
sum by(service) (
  rate(http_request_duration_seconds_bucket[5m])
  or
  rate(http_request_duration_seconds[5m])
)
~~~

Vế classic là **float series theo `le`**, vế native là **histogram samples**. Sau `or`, phép `sum by(service)` có thể gặp một nhóm chứa cả hai loại, dẫn tới **loại nhóm kết quả** kèm warning.

Thêm nữa, phép `or` dùng **sự hiện diện và matching nhãn**, không tự biến classic bucket counts thành histogram samples. Không gọi đây là migration dữ liệu đúng.

### 14.3. Xử lý classic và native riêng theo đúng phép tính

Classic:

~~~promql
histogram_quantile(
  0.95,
  sum by(service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Native:

~~~promql
histogram_quantile(
  0.95,
  sum by(service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

Sau đó kiểm tra chất lượng và độ phủ rồi **chọn nguồn có ngữ nghĩa đúng cho giai đoạn triển khai**. Không cộng hai giá trị p95 của hai nguồn hoặc lấy trung bình chúng rồi coi là p95 chung.

### 14.4. `histogram_quantile()` có thể nhận hỗn hợp nhưng không tự đảm bảo thống kê gộp

Tài liệu Prometheus cho phép `histogram_quantile(φ, b)` nhận **classic bucket float samples** và **native histogram samples** trong cùng instant vector nếu không xảy ra collision nhận diện histogram.

Điều này có nghĩa **hàm có thể tính phân vị cho từng histogram riêng biệt**, không đồng nghĩa một phép `sum` đã hợp nhất đúng tất cả request của hai mô hình.

Nếu cần một p95 toàn service trong migration hỗn hợp, hãy ưu tiên **một định dạng phân phối thống nhất** hoặc một pipeline chuyển đổi histogram được kiểm chứng, thay vì sử dụng `or`/`sum` tùy tiện.

## 15. Các sai lầm thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Hướng kiểm tra |
| --- | --- | --- |
| P95 checkout mất sau rollout, payment còn | Một nhóm bị loại do schema/mixed sample | Đọc API warnings và kiểm tra từng `rate`, `sum` |
| HTTP API `status=success` nhưng kết quả thiếu | Lỗi cục bộ không chặn toàn query | Xem `warnings`, `infos` và danh sách nhóm kỳ vọng |
| `rate(native[5m])` thiếu một Pod | Range chứa float + histogram | Kiểm tra thời điểm đổi kiểu, sample types |
| `sum by(service)` thiếu service dù `rate` có sample | Mixed float/hist hoặc native layouts incompatible | Xem types/schema theo instance và warnings |
| Classic p95 vẫn trả số nhưng quá cao | Bucket layouts khác nhau làm tổng sai, hoặc data source lỗi | Kiểm tra danh sách `le` và nguồn của mỗi bucket |
| Classic p95 có info monotonicity | Bucket sums giảm ở ranh giới lớn hơn | Điều tra schemas, relabeling và exposition |
| Classic p95 trả `NaN` | Không có observations, thiếu `+Inf` hoặc ít buckets | Kiểm tra counts/buckets và traffic |
| Native p95 thay đổi sau giảm resolution | Dữ liệu đã reconcile về schema thô hơn | So sánh độ phân giải/bucket layout và SLO |
| `quantile(0.95,native_metric)` rỗng | Aggregator `quantile` bỏ qua histogram samples | Dùng `histogram_quantile` |
| `avg_over_time(native[1h])` bỏ kết quả | Range chứa cả float và histogram | Xem warning, xử lý transition |
| `resets(native[1h])` tăng | Process restart hoặc schema đổi không tương thích | Đối chiếu rollout và counter reset |
| `histogram_count(...)` không có dữ liệu cho float | Hàm chỉ xử lý native histogram samples | Với classic dùng `_count` |
| Query `sum(rate(...))` chạy chậm | Nhiều buckets/series hoặc label cardinality cao | Giảm nhãn động, giới hạn scope, dùng recording rules |
| `sum by(service)` trên classic buckets | Mất `le`, mất cấu trúc phân phối | Giữ `le` và dùng `histogram_quantile` |
| `No data` bị Grafana hiển thị như 0 | Panel fallback làm che lỗi dữ liệu | Thiết kế cảnh báo missing và chú giải rõ |
| Alert p95 không firing khi dữ liệu bị loại | Không còn sample để so sánh `> threshold` | Alert presence/SLO coverage riêng |
| Tính p95 từ Summary quantiles bằng avg | Phân vị riêng không thể gộp bằng mean | Instrument histogram và gộp phân phối |
| Bucket `le="+Inf"` tồn tại nhưng thiếu các ranh giới khác | Metric relabel drop hoặc exporter thay schema | So sánh số series per le và source |
| Hai native histograms tên giống nhưng không cộng được | Custom bucket boundaries khác nhau | Thống nhất schema hoặc chuyển đổi có kiểm chứng |

## 16. Bài thực hành có đáp án

### Bài 1 — Nhận diện type của classic histogram

Cho:

~~~text
http_request_duration_seconds_bucket{le="0.1"} 80
http_request_duration_seconds_bucket{le="0.3"} 95
http_request_duration_seconds_bucket{le="+Inf"} 100
~~~

Hỏi đó là ba native histogram samples hay ba float samples?

**Đáp án:** Đây là **ba float samples của ba series khác nhau**, thuộc một classic histogram. Nhãn `le` xác định ranh giới của mỗi bucket.

### Bài 2 — Thiếu `+Inf`

Có các bucket `le=0.1` và `le=0.3` nhưng không có `+Inf`. `histogram_quantile(0.95,...)` có thể trả gì?

**Đáp án:** `NaN` vì classic histogram thiếu bucket cao nhất `+Inf`. Đừng diễn giải `NaN` là p95 bằng 0.

### Bài 3 — Classic buckets khác nhau nhưng vẫn có số

Pod A có các ranh giới 0.1,0.3,+Inf; Pod B có 0.2,0.5,+Inf. Query `sum by(service,le)` có thể tạo dãy không giảm. Có thể khẳng định p95 gộp đúng không?

**Đáp án:** **Không**. Tại các `le` khác nhau, một số Pod không đóng góp; dãy tổng có thể vẫn tăng nhưng không đại diện một phân phối chung của mọi request.

### Bài 4 — Native schema có thể reconcile

Hai Pod dùng standard exponential histogram khác resolution nhưng tương thích. `sum by(service)` sẽ làm gì?

**Đáp án:** Có thể giảm về resolution chung để cộng. Phân vị vẫn là ước lượng; độ chính xác có thể kém hơn schema chi tiết ban đầu.

### Bài 5 — Custom buckets không tương thích

Hai Pod dùng NHCB với danh sách custom boundaries khác nhau không thể quy đổi. Trong `sum by(service)`, service của hai Pod có thể thế nào?

**Đáp án:** Phần tử kết quả của service có thể **bị loại** kèm warn-level annotation; service khác trong cùng query vẫn có kết quả.

### Bài 6 — Float/histogram trong cùng range

Metric `latency_distribution` của một instance chuyển từ float sang native histogram trong cửa sổ `[5m]`. `rate(latency_distribution[5m])` xử lý thế nào?

**Đáp án:** Bỏ phần tử kết quả chứa loại mẫu hỗn hợp và phát warn-level annotation, không tự tính rate xuyên hai biểu diễn không tương thích.

### Bài 7 — Float và histogram ở hai instance khác nhau

`rate(latency_distribution[5m])` trả float của instance a và histogram của b. `sum by(service)` có được kết quả checkout không?

**Đáp án:** Một nhóm có cả hai kiểu sample là không hợp lệ đối với `sum`; phần tử nhóm bị loại với warning. Cần thống nhất nguồn và sample type.

### Bài 8 — Nhận biết lỗi monotonicity

Bucket counts theo `le`: 80, 78, 99, 100. Điều gì bất thường và cần làm gì?

**Đáp án:** 78 nhỏ hơn 80 dù `le` tăng. `histogram_quantile` có thể điều chỉnh bucket và báo info monotonicity. Điều tra exporter/schema/aggregation, không chỉ che warning.

### Bài 9 — Đọc HTTP API warnings

API trả:

~~~json
{
  "status": "success",
  "data": {"resultType": "vector", "result": []},
  "warnings": ["example warning"]
}
~~~

Có thể nói query đã hoàn toàn đúng chỉ vì status success không?

**Đáp án:** Không. Query có thể thành công một phần nhưng bị loại các phần tử do vấn đề dữ liệu. Phải đọc cảnh báo, so sánh số series kỳ vọng và chạy từng tầng.

### Bài 10 — Alert p95 và thiếu dữ liệu

Rule `histogram_quantile(...) > 0.5` không firing sau rollout. Có thể kết luận p95 dưới 0.5 giây không?

**Đáp án:** Không. Nếu đầu vào bị loại, biểu thức không có sample nên không tạo alert. Cần giám sát missing p95/target coverage và HTTP API warnings.

### Bài 11 — Migration không trộn sum

Tại sao không dùng:

~~~promql
sum by(service) (
  rate(http_request_duration_seconds_bucket[5m])
  or rate(http_request_duration_seconds[5m])
)
~~~

để kết hợp classic và native?

**Đáp án:** Vế classic là float buckets, vế native là histogram samples. Một nhóm chứa cả hai kiểu có thể bị loại; `or` không chuyển đổi định dạng bucket và `sum` bỏ `le`. Phải dùng đường truy vấn tương ứng với mỗi kiểu hoặc chuyển đổi phân phối được kiểm chứng.

### Bài 12 — Counter reset khi schema đổi

`resets(native_histogram[1h])` tăng đúng lúc deployment. Có thể kết luận histogram bucket không tương thích giữa các Pod không?

**Đáp án:** Không trực tiếp. `resets` đo reset trong **từng time series theo thời gian**. Để xác định tương thích **giữa các Pod** cần xem `sum by(service)`, warnings và các histogram schemas.

## 17. Checklist triển khai an toàn

- [ ] Phân biệt classic histogram float buckets với native histogram samples.
- [ ] Xác định đúng metric name, job, service, unit, sample type và bucket schema.
- [ ] Với classic histogram, dùng `rate()` trước `sum()` và **giữ `le`**.
- [ ] Mọi instance được gộp theo classic histogram dùng **cùng tập ranh giới bucket**.
- [ ] Có ít nhất hai bucket, bao gồm bucket cao nhất `+Inf`.
- [ ] Kiểm tra tính đơn điệu và info annotations khi `histogram_quantile` phải sửa input.
- [ ] Với native histogram, xác minh các schema có thể reconcile khi tổng hợp.
- [ ] Không mặc định custom bucket layouts khác nhau có thể merge.
- [ ] Phân biệt **float/hist trộn trong cùng range** và **float/hist trộn trong cùng aggregation group**.
- [ ] Hiểu `rate`/`increase` có thể bỏ phần tử mixed-range với warning.
- [ ] Hiểu `sum`/`avg` có thể bỏ nhóm mixed-type với warning.
- [ ] Không dùng `quantile` trực tiếp trên native histogram samples để đo latency.
- [ ] Kiểm tra `resets()` và các lần thay đổi schema/instrumentation.
- [ ] Đọc cả `warnings` và `infos` từ Prometheus HTTP API.
- [ ] Không xem `status=success`/HTTP 200 là chứng nhận dữ liệu của mọi service đầy đủ.
- [ ] Giám sát tỷ lệ/độ phủ các service hoặc target có p95 hợp lệ.
- [ ] Cảnh báo riêng cho missing/no-data bên cạnh alert latency vượt ngưỡng.
- [ ] Không biến `No data` hoặc `NaN` thành latency 0 trong Grafana.
- [ ] Trong canary rollout, so sánh bucket boundaries/schema giữa các version.
- [ ] Chuyển classic→native bằng kế hoạch migration rõ ràng, không cộng lẫn các loại mẫu.
- [ ] Quản lý bucket count, label cardinality, query cost và remote storage compatibility.
- [ ] Kiểm tra query theo từng tầng: scrape → raw metric → rate → sum → quantile → alert.
- [ ] Dùng `promtool check rules` cho cú pháp và kiểm tra thực tế API cho ngữ nghĩa dữ liệu.
- [ ] Có quyền rollback nếu bản cập nhật histogram làm mất series SLO.

**Ghi nhớ:** Một truy vấn phân phối có thể bị sai dù vẫn trả số, và có thể **mất riêng một service** dù HTTP API vẫn trả trạng thái thành công. Classic histogram cần ranh giới bucket đồng nhất và dữ liệu cumulative hợp lệ; native histogram cần bố cục có thể reconcile; `rate` và `sum` không được trộn float/native samples tùy tiện. Muốn hệ thống cảnh báo đáng tin, hãy kiểm tra cả **chất lượng dữ liệu đầu vào, `warnings/infos`, số nhóm kỳ vọng và bản thân p95**, thay vì chỉ nhìn đường Grafana hoặc trạng thái query.

## Tài liệu tham khảo

- [Prometheus — Querying basics: float/histogram samples và bucket-layout reconciliation](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — Query functions: histogram_quantile, histogram_fraction, rate, increase, resets](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Query operators: sum/avg, arithmetic và sample-type annotations](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — HTTP API: warnings, infos, query và query_range](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus — Native histogram specification](https://prometheus.io/docs/specs/native_histograms/)
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
