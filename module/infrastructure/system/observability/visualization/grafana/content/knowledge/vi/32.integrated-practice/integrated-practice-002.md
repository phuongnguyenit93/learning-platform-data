# Xây dựng bảng theo dõi lưu lượng, lỗi và độ trễ từ Prometheus

Giả sử bạn trực vận hành một hệ thống bán hàng gồm ba dịch vụ `checkout`, `inventory` và `payment`. Khi khách hàng phản ánh đặt hàng chậm, một biểu đồ duy nhất không đủ để quyết định cần xem dịch vụ nào trước: lưu lượng có thể vẫn bình thường, tỷ lệ lỗi HTTP 5xx tăng ở một dịch vụ và độ trễ p95 tăng ở dịch vụ khác. Một **bảng tổng hợp RED** giúp đặt các tín hiệu cạnh nhau theo cùng đơn vị quan sát, để người trực nhanh chóng chọn nơi cần mở dashboard chi tiết, Loki logs hoặc Tempo traces.

Bài thực hành thuộc chương **Thực hành tổng hợp** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Phạm vi module là thiết kế Grafana dashboards để truy vấn, trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố. Bài này tập trung vào việc **xây dựng bảng theo dõi lưu lượng, lỗi và độ trễ từ Prometheus**, không giả định rằng các metric mẫu đã tồn tại trong hệ thống của người học.

Kết quả mong đợi: một panel **Grafana Table** với từng dòng theo service, các cột RPS, HTTP 5xx/s, tỷ lệ 5xx, p95 latency và trạng thái dữ liệu; có bộ lọc môi trường, khoảng thời gian, link điều tra và cách xử lý No data minh bạch. Phần nâng cao mở rộng bảng theo route/method mà không ghép nhầm các dòng.

## 1. Định nghĩa sản phẩm cần tạo trước khi viết query

### 1.1. Một bảng RED có ý nghĩa vận hành

RED là ba nhóm tín hiệu: **Rate** (lưu lượng/tốc độ request), **Errors** (số/tỷ lệ request lỗi) và **Duration** (độ trễ xử lý). Ở bài này:

- **RPS** = số request mỗi giây ước lượng từ counter.
- **5xx/s** = tốc độ request có status HTTP 5xx.
- **5xx ratio** = tỷ lệ tốc độ 5xx trên tổng tốc độ request của cùng quần thể request.
- **p95 latency** = ngưỡng mà xấp xỉ 95% quan sát có độ trễ nhỏ hơn hoặc bằng, được ước lượng từ histogram buckets.

Các tên metrics, labels và ngưỡng trong bài chỉ là ví dụ của một ứng dụng đã instrument phù hợp. Tại môi trường thật, trước tiên phải xác minh tên metric, đơn vị, label keys, scrape interval và quy định SLI/SLO của đội vận hành.

### 1.2. Bảng mục tiêu

| Service | Requests/s | 5xx/s | 5xx (%) | p95 latency | Traffic / dữ liệu | Điều tra |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| checkout | 33,3 | 0,333 | 1,00% | 420 ms | Có traffic | Mở chi tiết |
| inventory | 10,0 | 0 | 0,00% | 180 ms | Có traffic | Mở chi tiết |
| payment | 0 | — | — | — | Không thể đánh giá tỷ lệ | Kiểm tra telemetry |

**Bảng này là dữ liệu giả định để học cách thiết kế**, không phải ảnh chụp dữ liệu Prometheus thật. Trong ứng dụng thực, `payment` có RPS bằng 0 **không tự chứng minh dịch vụ khỏe**; còn thiếu hoàn toàn series có thể là lỗi scrape/ingestion. Ta sẽ xử lý sự khác nhau giữa **0**, **No traffic** và **No data** ở các phần sau.

### 1.3. Quy ước một dòng

Ở bản đầu tiên, một dòng đại diện cho **một service trong một environment được chọn**:

```text
Row key = (environment, service)
Evaluation time = thời điểm kết thúc time range Grafana
Rolling window = 5 phút trước evaluation time
```

Vì biến `environment` là single-select trong lab, ta có thể ghép các query theo field `service`. Nếu sau này dashboard cho phép chọn nhiều environments, phải nâng khóa thành `(environment, service)`; chỉ ghép theo `service` có thể gộp nhầm `checkout` staging với `checkout` production.

### 1.4. Các quyết định thiết kế phải nhất quán

| Quyết định | Cấu hình lab | Vì sao cần |
| --- | --- | --- |
| Datasource | Một Prometheus test/lab | Các query dùng cùng nguồn và schema |
| Environment | `production` giả định hoặc môi trường test | Không trộn staging và production |
| Dòng bảng | Một `service` | Rõ đơn vị quan sát và join key |
| Cửa sổ RED | `[5m]` | RPS, errors và p95 cùng khoảng |
| Query type | **Instant**, Format **Table** nếu editor hỗ trợ | Một giá trị/dịch vụ ở evaluation time |
| Lưu lượng | `rate(counter[5m])` | Đơn vị request/s |
| Lỗi | HTTP 5xx cùng population | Tránh số lỗi không khớp mẫu số |
| Tỷ lệ | 0–1, hiển thị % | Ngưỡng không dùng sai thang |
| Latency | Histogram `_bucket`, đơn vị giây | Quantile theo bucket, không lấy trung bình p95 |
| Điểm thiếu | Null/No data, không đổi thành 0 tùy tiện | Tránh trạng thái Healthy giả |

### 1.5. Luồng dữ liệu

```mermaid
flowchart LR
    A["Ứng dụng HTTP<br/>counters + histograms"] --> B["Prometheus scrape/storage"]
    B --> C["PromQL A: request rate"]
    B --> D["PromQL B: error rate"]
    B --> E["PromQL C: error ratio"]
    B --> F["PromQL D: p95"]
    C --> G["Grafana Table<br/>cùng khóa service"]
    D --> G
    E --> G
    F --> G
    G --> H["Nhận biết service bất thường"]
    H --> I["Link Explore / Loki / Tempo<br/>với time + variables"]
```

Grafana transformations ghép **những kết quả đã tổng hợp**. Chúng không thay thế việc lựa chọn series đúng ở Prometheus. Nếu tải hàng nghìn series theo pod rồi mới gom trong Table, backend vẫn phải xử lý phần lớn lượng dữ liệu đó.

## 2. Chuẩn bị và xác nhận điều kiện thực hành

### 2.1. Những thành phần cần có

1. Một Grafana instance của lab, có quyền tạo hoặc sửa dashboard trong folder được cấp.
2. Prometheus datasource được phép truy vấn; ghi lại tên/UID và environment mà nó đọc.
3. Exporter/instrumentation có request **counter** và latency **histogram**, hoặc bộ metrics test có cùng ý nghĩa.
4. Khoảng thời gian đã có traffic và metrics được scrape đủ lâu (vài cửa sổ query).
5. Khả năng dùng **Explore** và **Inspect / Query Inspector** để đọc kết quả và query thực.

Loki và Tempo **không bắt buộc** để hoàn thành bảng từ Prometheus. Chỉ kiểm tra drilldown nếu đã có cấu hình, dữ liệu và quyền hợp lệ; không tuyên bố các liên kết này hoạt động khi chưa thử.

### 2.2. Giả định metric schema dùng xuyên suốt bài

Counter request:

```promql
http_requests_total{
  environment="production",
  service="checkout",
  method="POST",
  route="/orders",
  status_code="200"
}
```

Classic histogram latency (giây):

```promql
http_request_duration_seconds_bucket{
  environment="production",
  service="checkout",
  method="POST",
  route="/orders",
  le="0.5"
}
```

Các labels `environment`, `service`, `method`, `route`, `status_code`, `le` chỉ là **contract giả định**. Những hệ thống dùng OpenTelemetry/Prometheus client libraries khác nhau có thể có metric names như `http_server_request_duration_seconds_bucket`, labels `http_route`, `http_response_status_code` hoặc tên được chuẩn hóa khác. Người học phải thay **cả tên metric lẫn keys** theo dữ liệu thật, không chạy nguyên xi rồi suy ra lỗi khi trả No data.

### 2.3. Phân biệt Counter và Gauge

`http_requests_total` là counter: tăng dần, có thể reset khi process restart. Không lấy giá trị counter thô làm RPS, vì đó là tổng từ lúc process bắt đầu. Dùng `rate()` hoặc `increase()` trên một cửa sổ thời gian phù hợp.

Histogram `_bucket` cũng là counter theo các mức `le`. Để tính p95 qua nhiều pods, lấy `rate` các buckets rồi aggregate theo `le` trước khi gọi `histogram_quantile()`. Không tính p95 của từng pod rồi lấy trung bình p95.

### 2.4. Kiểm tra scrape và quyền truy cập

Một ví dụ probe:

```promql
up{job="checkout"}
```

`up == 1` thường cho biết Prometheus scrape target thành công tại lần đánh giá, **không tự chứng minh ứng dụng khỏe**. `up == 0` khác với không có series `up`. Job labels và service labels có thể khác nhau; đừng join `up` vào bảng RED chỉ bằng chuỗi tên trùng nếu chưa có mapping đáng tin cậy.

Nếu quyền hạn hoặc datasource không cho truy cập một tenant, yêu cầu owner cấp quyền theo quy trình; không sửa variable/URL để vượt ranh giới truy cập.

### 2.5. Chuẩn hóa thời gian dùng trong lab

Mở Grafana với time range **Last 1 hour** để xem đủ xu hướng, nhưng mỗi con số trong Table được tính tại **thời điểm kết thúc khoảng đó** trên window **5 phút**. Nếu time picker là khoảng tuyệt đối từ hôm qua, bảng tại `to` cũng phản ánh **5 phút cuối khoảng lịch sử**, không phải thời điểm hiện tại.

Vì vậy title nên ghi `RED by service — rolling 5m at range end` hoặc tên tiếng Việt có cùng ý nghĩa. Nếu muốn tổng hợp suốt một giờ, phải đổi thiết kế/truy vấn; không chỉ đổi tiêu đề.

## 3. Thiết kế metric và khóa ghép trước khi cấu hình panel

### 3.1. Một bảng là phép ghép nhiều kết quả cùng grain

Hình dung các bảng tạm sau các query PromQL:

| service | A: RPS |
| --- | ---: |
| checkout | 33,3 |
| inventory | 10,0 |

| service | B: 5xx/s |
| --- | ---: |
| checkout | 0,333 |

| service | D: p95 (s) |
| --- | ---: |
| checkout | 0,42 |
| inventory | 0,18 |

Trong ví dụ, **inventory không có dòng B** có thể vì exporter không xuất series 5xx nếu chưa từng có lỗi, không phải chắc chắn backend hỏng. Nếu dùng **inner join** A và B thì inventory bị mất khỏi bảng. Muốn không bỏ dịch vụ khỏe, cần có **khung dòng chủ đạo** từ A và dùng left/outer join, hoặc chuẩn hóa 5xx về 0 theo điều kiện có counter request hợp lệ.

### 3.2. Chọn đơn vị hàng

Các lựa chọn grain:

- `service`: phù hợp Overview khi environment chỉ chọn một.
- `(environment, service)`: bắt buộc nếu hiển thị nhiều environments.
- `(service, method, route)`: phù hợp bảng routes.
- `(environment, cluster, namespace, service, method, route)`: phù hợp khi service/route không duy nhất giữa clusters/namespaces.

Đừng join theo `Time` đơn thuần: hai dịch vụ có cùng timestamp không có nghĩa là một hàng. Đồng thời, đừng join theo `route` nếu hai services cùng có `GET /health`, vì sẽ ghép nhầm.

### 3.3. Dữ liệu thường thiếu như thế nào?

| Quan sát | Có thể có nghĩa | Cách xử lý |
| --- | --- | --- |
| RPS = 0, series còn tồn tại | Không có request trong window | Đánh dấu No traffic, kiểm tra telemetry |
| A không trả dòng | Không có metric/label hoặc ingestion/scrape thiếu | No data, điều tra trước khi đánh giá khỏe |
| B không trả dòng nhưng A có | Counter 5xx chưa được tạo hoặc filter label sai | Có thể bổ sung B=0 bằng PromQL khi đã xác minh schema |
| C bị NaN | Mẫu số = 0 hoặc phép toán không xác định | Không biến NaN thành 0%; gắn trạng thái không đánh giá được |
| D không trả dòng | Histogram chưa xuất, không có quan sát hoặc schema khác | Giữ trống p95, kiểm tra histogram |
| D p95 = 0 | Giá trị có thể hợp lệ hoặc dữ liệu instrument sai | Kiểm tra buckets, lượng request và unit |

**Nguyên tắc:** không trộn **lỗi thật = 0**, **không có request** và **thiếu telemetry**. Nếu bảng được dùng để trực sự cố, thông tin này quan trọng như màu cảnh báo.

### 3.4. Định nghĩa tỷ lệ lỗi và population

Tử số và mẫu số phải lấy cùng counter, environment/service và window:

\[
\text{5xx ratio} =
\frac{\text{5xx requests/s trong 5 phút}}
{\text{all requests/s trong 5 phút}}.
\]

Ví dụ giả định có 10.000 requests trong 5 phút, 100 requests mã 5xx:

\[
\text{RPS}\approx 10000/300=33{,}33,\quad
\text{5xx/s}\approx 100/300=0{,}333,\quad
\text{5xx ratio}=100/10000=0{,}01=1\%.
\]

Prometheus `rate()` có cơ chế xử lý reset và extrapolation nên kết quả thực không nhất thiết trùng chính xác phép chia thủ công này. Ví dụ giúp kiểm tra **thứ nguyên và độ lớn**, không thay thế query thực.

## 4. Khám phá dữ liệu trong Grafana Explore trước khi xây bảng

### 4.1. Xác minh datasource và query mode

Vào **Explore**, chọn đúng Prometheus datasource; ghi lại UID hoặc tên định danh phù hợp. Đặt time range khoảng 1 giờ có dữ liệu và dùng **Instant** để thăm dò các series hiện có hoặc **Range** để xem counter có tăng đều không. Mục đích chưa phải tạo dashboard đẹp, mà là xác nhận schema và độ tin cậy của metric.

Chạy lần lượt:

```promql
http_requests_total
```

```promql
http_request_duration_seconds_bucket
```

Nếu metric không xuất hiện, **không giả định là có 0 requests hay 0 latency**. Kiểm tra tên theo instrumentation, biến thể OpenTelemetry, datasource, time range, target scrape và quyền đọc.

### 4.2. Xem các labels thực tế

Trong bảng kết quả Explore, kiểm tra các keys như `environment`, `service`, `route`, `method`, `status_code`. Có thể thăm dò:

```promql
count by (environment, service) (
  http_requests_total
)
```

Sau đó giới hạn phạm vi:

```promql
count by (service) (
  http_requests_total{environment="production"}
)
```

Đây là số series counter tại evaluation time, **không phải requests/s**. Nó chỉ giúp kiểm tra phân bố metric series và labels.

### 4.3. Xem counter có tăng hay không

Chuyển sang Range để xem một counter gốc:

```promql
http_requests_total{
  environment="production",
  service="checkout",
  method="POST"
}
```

Các series có thể reset sau restart. `rate()` xử lý reset counter trên mỗi series; không tự lấy hiệu hai giá trị tổng vì reset có thể làm kết quả âm hoặc sai.

### 4.4. Histogram buckets và tính nhất quán label

Thử:

```promql
count by (service, le) (
  http_request_duration_seconds_bucket{environment="production"}
)
```

Kiểm tra có `le` và nhiều bucket boundaries. Với classic histogram, bucket `+Inf` đóng vai trò tổng số quan sát được phân vào histogram. Nếu histogram thiếu label `service` hoặc chỉ xuất cho một service, không thể ghép p95 hoàn chỉnh vào bảng RED cho mọi service mà không đổi grain hoặc instrumentation.

### 4.5. Một checklist điều kiện trước bước query

- [ ] Hai metric families thật sự tồn tại.
- [ ] Status-code label và biểu thức 5xx matcher chính xác.
- [ ] Counter không phải gauge.
- [ ] Histogram đo **duration bằng giây**, hoặc đã biết đơn vị thật.
- [ ] Các metric có cùng service identity và environment scope.
- [ ] Scrape interval đủ để lấy nhiều samples trong 5 phút.
- [ ] Bạn biết nên xem dịch vụ nào và nguồn dữ liệu thuộc tenant nào.

Nếu một điều kiện chưa đạt, sửa hoặc điều chỉnh schema trước khi thêm nhiều transformations. Trình bày đẹp không biến nguồn dữ liệu sai thành kết quả đúng.

## 5. Query A — lưu lượng requests/second

### 5.1. RPS theo service

Query A với window cố định 5 phút:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="production"
    }[5m]
  )
)
```

Giải thích:

1. `http_requests_total{environment="production"}` chỉ chọn counter của production.
2. `rate(...[5m])` ước lượng tốc độ counter theo requests/second, xử lý reset từng series.
3. `sum by (service)` cộng các instances/routes/methods/status về một series cho mỗi service.

Kết quả có đơn vị **requests/s**, không phải tổng requests trong 5 phút. Nếu muốn số requests xấp xỉ, `increase(...[5m])` là một lựa chọn khác, nhưng cũng có extrapolation và không phải integer đếm thô.

### 5.2. Vì sao `rate()` phải nằm bên trong `sum`?

Một cách dễ sai là gom counter của các pods trước khi tính rate, khiến reset riêng của từng pod không được nhận diện đúng. Cấu trúc nên là:

```promql
sum by (service) (
  rate(http_requests_total{environment="production"}[5m])
)
```

Không đổi thứ tự chỉ để query ngắn hơn. Với hàng trăm pods, cách tính đúng vẫn bắt đầu từ từng counter series; việc thu hẹp selectors và giảm grouping ở output mới là tối ưu hợp lý.

### 5.3. RPS theo service không đồng nghĩa từng instance

Nếu một service có 10 pods, Query A **cố ý gộp 10 pods**. Đó là đúng với bảng Overview. Nếu nghi một pod gặp vấn đề, tạo một dashboard/panel drilldown với `sum by (service, pod)` hoặc selector pod cụ thể. Không làm bảng chính chứa mọi pod nếu nhiệm vụ chỉ là tìm dịch vụ có biểu hiện lạ.

### 5.4. Tại sao không nên chọn raw path làm group?

Giả sử mỗi order ID tạo route label mới `/orders/1234`, `/orders/1235`. Số series và bảng sẽ phình to. Instrumentation nên xuất **route template**, ví dụ `/orders/{id}`, thay vì ID của từng request. Request ID, order ID và Trace ID thuộc logs/traces hoặc metadata, không nên là metric labels mặc định.

### 5.5. Bước xác minh A

Trong Explore, chọn Instant query và kiểm tra:

| Kiểm tra | Dấu hiệu đạt |
| --- | --- |
| Không có labels `route`, `pod` trong output | Đúng grain `service` |
| Mỗi service tối đa một dòng | Không bị nhân dòng bởi grouping |
| Unit/số có vẻ hợp lý | Không lẫn tổng counter với RPS |
| Filter production hoạt động | Không xuất hiện service chỉ có staging |
| Phần lớn services còn có counter | Không bị mất vì selector sai |

Nếu Query A trả không có dòng, **dừng** kiểm tra datasource/schema trước khi chuyển sang Query B/C/D.

## 6. Query B và C — số lỗi và tỷ lệ lỗi HTTP 5xx

### 6.1. Query B: 5xx/s cùng quần thể

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="production",
      status_code=~"5.."
    }[5m]
  )
)
```

`status_code=~"5.."` chỉ là ví dụ khi status code được lưu dạng ba chữ số như `500` và `503`. Một số instrumentation dùng `code`, `http_status_code` hoặc `http_response_status_code`; cần sửa đúng label. Nếu muốn đo ứng dụng lỗi theo custom business error status, HTTP 5xx không nhất thiết bao quát hết, và phải thống nhất SLI trước.

### 6.2. Xử lý sự vắng mặt của series 5xx

Khi exporter chỉ phát sinh một series sau lần lỗi đầu tiên, service khỏe có thể **không có series 5xx**. Nếu ghép inner join với A, service đó biến mất. Có thể dùng biểu thức PromQL để tạo giá trị 0 **chỉ cho nhóm đang có series lưu lượng**:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="production",
      status_code=~"5.."
    }[5m]
  )
)
or on (service)
(
  0 * sum by (service) (
    rate(
      http_requests_total{environment="production"}[5m]
    )
  )
)
```

Ý nghĩa:

- Vế đầu trả `5xx/s` nếu series 5xx tồn tại.
- Vế sau tạo 0 cùng key `service` từ những series A còn tồn tại.
- `or on(service)` giữ lỗi thật nếu có; chỉ điền 0 cho service không có vế lỗi nhưng có lưu lượng query hợp lệ.

**Giới hạn rất quan trọng:** đây chỉ là chính sách điền dữ liệu có điều kiện, **không chứng minh telemetry khỏe**. Khi toàn bộ counter biến mất, không nên tạo một dòng 0 giả. Khi status label sai, B có thể bị điền 0 cho mọi service và che lỗi thực; bắt buộc kiểm tra schema trước khi dùng fallback.

### 6.3. Query C: error ratio theo service

Với metric schema đã xác minh, tính tỷ lệ trên cùng window:

```promql
(
  (
    sum by (service) (
      rate(
        http_requests_total{
          environment="production",
          status_code=~"5.."
        }[5m]
      )
    )
    or on (service)
    (
      0 * sum by (service) (
        rate(http_requests_total{environment="production"}[5m])
      )
    )
  )
  /
  sum by (service) (
    rate(http_requests_total{environment="production"}[5m])
  )
)
```

Khi mẫu số dương và dữ liệu đầy đủ, Query C trả fraction `0–1`: `0.01` tương đương `1%`. Nếu mẫu số bằng 0, phép chia không có ý nghĩa (có thể tạo NaN); **không tự thay thành 0% Healthy**. Nếu mẫu số không có series, Query C không nên trả một tỷ lệ “0%” giả.

Nếu dashboard cần tuyệt đối không hiển thị NaN trong Table, có thể lọc kết quả chỉ cho những nhóm có mẫu số dương, đồng thời **để trống tỷ lệ và hiện cột Traffic state** cho service không có requests. Không thể dùng một phép chia bằng zero để suy ra service có đang vận hành bình thường hay không.

### 6.4. Không lấy trung bình các tỷ lệ lỗi của pods

Ví dụ:

- Pod A: 100 requests, 10 errors → 10%.
- Pod B: 9.900 requests, 0 errors → 0%.

Trung bình đơn giản của hai tỷ lệ là **5%**, nhưng tỷ lệ đúng toàn service là `10/10000=0,1%`. Do đó phải cộng **số lỗi** và **tổng requests** trước khi chia, hoặc chia hai rate đã tổng hợp trên cùng key; không dùng `avg(error_ratio_by_pod)` để tính tỷ lệ toàn service.

### 6.5. Kiểm tra lỗi thiếu dữ liệu khác lỗi thật bằng 0

Một bảng đáng tin nên phân biệt:

1. Service có traffic, error numerator được xác minh không có lỗi → `0%`.
2. Service không có traffic → tỷ lệ không xác định, hiển thị `— / NO TRAFFIC`.
3. Service không có metrics → `NO DATA`; cần kiểm tra scrape/ingestion và selectors.

Đối với case 1, yêu cầu instrumentation xuất metric đủ nhất quán và quy ước fallback có chủ đích. Với case 2 và 3, **không** nên dùng value mapping null → 0 rồi tô xanh để làm bảng “đầy đủ”.

### 6.6. Cửa sổ 5 phút có phù hợp mọi tình huống?

Window 5 phút phù hợp để thực hành và giảm biến động thống kê so với lấy một sample đơn lẻ. Nhưng:

- Traffic thấp có thể khiến tỷ lệ nhảy mạnh vì ít requests.
- Event hiếm có thể cần cửa sổ dài hơn và hiển thị số lượng mẫu.
- Incident đang tăng nhanh có thể cần cửa sổ ngắn hơn để phản ứng.
- SLO 30 ngày phải có định nghĩa hoàn toàn khác với RED rolling 5m.

Title, tooltip hoặc description phải nêu rõ window dùng cho cột Error ratio, nhất là khi người trực so với alert rules khác window.

## 7. Query D — p95 latency từ Prometheus histogram

### 7.1. Latency là phân phối, không phải một counter đơn

Một request có thời gian xử lý khác nhau tùy route, payload, tải và dependency. Trung bình latency không mô tả đầy đủ tail; p95 giúp nhận ra phần request chậm mà average có thể che khuất.

Với **classic histogram**, các series `_bucket` là số quan sát tích lũy ở từng ngưỡng `le`. Prometheus ước lượng quantile từ các buckets; độ chính xác phụ thuộc ranh giới bucket và phân phối quan sát. Đừng gọi giá trị này là percentile chính xác của mọi raw request nếu histograms không đủ chi tiết.

### 7.2. Query D theo service

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(
      http_request_duration_seconds_bucket{
        environment="production"
      }[5m]
    )
  )
)
```

Các bước:

1. Chọn histogram bucket metric đúng environment.
2. Tính `rate` của từng bucket counter trong 5 phút.
3. Cộng các pods/routes/methods thành histogram cho mỗi service, **giữ `le`**.
4. Gọi `histogram_quantile(0.95, ...)` để ước lượng p95/service.

Nếu muốn p95 của một route cụ thể, thay `sum by(service,le)` bằng `sum by(service,route,le)`. Đừng giữ `status_code` trong histogram chỉ vì request counter có label đó; histogram và counter có thể có label schemas khác nhau.

### 7.3. Vì sao không lấy trung bình p95 theo pod?

Giả sử một pod xử lý 100.000 requests với p95 200 ms, pod khác chỉ xử lý 10 requests với p95 2.000 ms. Trung bình đơn giản của 200 và 2.000 ms là 1.100 ms nhưng không phải p95 của tổng các requests. Quantile không có tính cộng tuyến tính.

Với classic histogram, hãy **gộp buckets đúng cách rồi tính quantile một lần**. Điều này khác với phép trung bình của các p95 đã tính sẵn.

### 7.4. Kiểm tra sample volume của histogram

Để biết có bao nhiêu quan sát latency trong 5 phút, có thể dùng histogram `_count` nếu metric tồn tại:

```promql
sum by (service) (
  increase(
    http_request_duration_seconds_count{
      environment="production"
    }[5m]
  )
)
```

Nếu histogram count rất thấp, p95 có thể biến động mạnh. Không diễn giải một p95 cao của 1–2 requests như mức độ ảnh hưởng của hàng nghìn requests. Có thể thêm cột request volume bên cạnh và đặt ngưỡng tối thiểu cho đánh giá.

Histogram `_count` và request counter `http_requests_total` **không nhất thiết đếm cùng population**: một số routes, lỗi hoặc thời gian server streaming có thể không nằm trong cùng instrumentation. Cần xác minh sự nhất quán trước khi lấy chúng thay thế cho nhau.

### 7.5. Đơn vị giây và ngưỡng p95

Nếu metric tên `http_request_duration_seconds_bucket` đo bằng giây:

- Query trả `0.42` nghĩa là **0,42 giây = 420 ms**.
- Trong Grafana, có thể chọn unit **seconds (s)** để UI hiển thị dạng time duration/auto units, tùy phiên bản.
- Nếu tự nhân query với `1000`, phải đổi unit sang **milliseconds** và đổi mọi thresholds tương ứng.

Đừng vừa nhân 1000 vừa để Grafana hiểu giá trị là seconds, nếu không sẽ hiển thị sai 1.000 lần.

Ví dụ ngưỡng minh họa: p95 từ **0,3 s** là Warning, từ **0,8 s** là Critical. Đây **không phải ngưỡng SLO mặc định** cho mọi hệ thống; dùng ngưỡng thực do service owner phê duyệt.

### 7.6. No traffic và p95

Không có quan sát latency trong window thì histogram quantile có thể không có giá trị hoặc trả NaN tùy dữ liệu/phiên bản. Không chuyển điều đó thành **0 ms**: “không đo được độ trễ” khác “mọi requests đều mất 0 ms”.

Khi hàng Table có RPS = 0 và p95 trống, ghi rõ `NO TRAFFIC / LATENCY N/A` nếu đã xác minh instrumentation vẫn hoạt động. Nếu cả counter và histogram biến mất, trạng thái phải là `NO DATA` hoặc `UNKNOWN`.

### 7.7. Nếu backend dùng native histogram

Một số hệ thống mới có **Prometheus native histogram** thay vì classic `_bucket`. Nếu metric histogram dạng native được lưu dưới tên `http_request_duration_seconds`, cách tính có thể là:

```promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(
      http_request_duration_seconds{
        environment="production"
      }[5m]
    )
  )
)
```

**Chỉ dùng công thức này khi datasource thực sự có native histogram samples và backend hỗ trợ.** Không thay tên `_bucket` bằng tên base rồi mong công thức hoạt động trên classic histogram. Tùy định dạng/migration, còn phải xem xét mixed classic/native data và cảnh báo của query engine.

### 7.8. Bản đọc p95 cho người trực

Một p95 nên được đọc cùng:

| Điều cần biết | Ví dụ |
| --- | --- |
| Service | checkout |
| Thời gian tính | 5 phút tính đến cuối time range |
| Giá trị | 420 ms |
| Số requests | 10.000 requests/5m (giả định) |
| Mốc so sánh | 300 ms (policy lab) |
| Ý nghĩa | Tail latency đang cao hơn mục tiêu |

P95 cao **chưa tự chứng minh** nguyên nhân gốc. Từ Table, người trực phải có đường điều tra sang các metrics dependency, logs và traces trong cùng khoảng thời gian.

## 8. Chuẩn bị bốn truy vấn có thể ghép thành một bảng

### 8.1. Bộ queries tối thiểu

Tại Grafana Table, tạo:

| Ref ID | Phép tính | Output name mong muốn | Key |
| --- | --- | --- | --- |
| A | Request rate, `sum by(service)(rate(...[5m]))` | RPS | service |
| B | Error rate, có fallback theo traffic hợp lệ nếu cần | 5xx/s | service |
| C | Error ratio = B / A từ PromQL trên cùng grain | 5xx ratio | service |
| D | Histogram quantile 0.95 | p95 latency (s) | service |

**Định nghĩa cụ thể của A–D là các PromQL tại mục 5–7**; không cần tạo bốn loại dữ liệu mới. Tất cả dùng cùng Prometheus datasource, cùng `environment` và cùng evaluation timestamp.

Nếu xuất kết quả ở định dạng time series thay vì Table, có thể phải dùng transformations khác trước khi join. Bài này chọn **Instant + Table** để mỗi query trả một dòng theo service tại một thời điểm, tránh join nhiều timestamp không cần thiết.

### 8.2. Vì sao không dùng bốn query với bốn keys khác nhau?

Ví dụ A group theo `service`, B group theo `service,route`, D group theo `service,route,method`. Nếu ghép tất cả theo `service`, một service có 10 routes có thể lặp dòng, thổi số metric và làm Table không còn một dòng/service.

**Trước khi join, làm cả bốn queries cùng grain.** Nếu muốn route-level dashboard, đổi grain cả bốn cùng lúc và dùng composite key phù hợp, không chỉ đổi một query.

### 8.3. Sử dụng cùng phạm vi nguồn

Trong lab, tất cả queries có:

```text
datasource = Prometheus lab
environment = production
evaluation time = time-picker end
rate window = [5m]
grouping = service
```

Một query dùng production, query khác không có filter environment sẽ dẫn đến lỗi **không hiện rõ** trong UI: cột RPS có thể gồm production + staging nhưng p95 chỉ là production. Đó là kết quả sai dù phép join theo tên service thành công.

### 8.4. Phép chia và thứ tự xử lý

Đề xuất tính tỷ lệ C **ngay trong Prometheus** để rõ numerator/denominator và tránh join-side calculations bị mất dữ liệu. Grafana Add field from calculation phù hợp khi cần một phép tính đơn giản trên các fields đã join chính xác; nhưng nếu B bị thiếu, field calculation có thể tạo null/NaN hoặc kết quả sai do join.

Giữ query C riêng giúp khi debug có thể đối chiếu trực tiếp trong Explore. Nếu hiệu năng là yếu tố lớn, có thể so phương án tính C trên fields A/B đã ghép, nhưng chỉ sau khi xác minh row key và zero-traffic semantics.

### 8.5. Tên query/ref ID không phải tên field cuối

Ref IDs A, B, C, D giúp nhận diện queries trong editor. Các fields trả về thường vẫn tên `Value`, `Time`, `service`. Ta sẽ dùng Transformations và Overrides để tạo tên cột cuối. Đừng đổi label `service` tại nguồn chỉ để tạo cột đẹp; label này là khóa ghép.

### 8.6. Kiểm thử đầu ra độc lập trước khi join

Chạy riêng từng query trong Explore hoặc panel editor và xác nhận:

- A trả nhiều service đúng với phạm vi môi trường.
- B trả service có 5xx và chính sách zero-fill đã kiểm chứng.
- C nằm trong 0–1 khi dữ liệu hợp lệ, không có 100 do nhân nhầm.
- D trả số giây phù hợp với latency histogram.
- Không query nào vô tình có extra key `instance`/`pod`/`route`.

Khi một query thiếu service, hãy ghi đó là **missing data** để chủ động chọn join behavior, không mặc định nó là giá trị bằng 0.

## 9. Tạo dashboard và panel Table trong Grafana

### 9.1. Tạo trong folder lab có quyền

1. Mở Grafana, chọn đúng organization và folder lab.
2. Tạo dashboard mới hoặc bản sao một dashboard thực hành được cho phép.
3. Đặt tiêu đề ví dụ `Application RED — Services`.
4. Chọn time range `Last 1 hour` và refresh phù hợp scrape interval, ví dụ 30 giây trong lab.
5. Thêm visualization/panel, chọn Prometheus datasource.
6. Chọn **Table** làm visualization.
7. Đặt title `Lưu lượng – lỗi – độ trễ theo dịch vụ (rolling 5m)`.

Tên menu như `Add visualization`, `Queries` và `Transformations` thay đổi theo phiên bản Grafana; bám theo ý nghĩa chức năng, không theo vị trí pixel cố định.

### 9.2. Cấu hình query A

Trong query editor:

- Ref ID: **A**.
- Query: PromQL RPS mục 5.
- Query type: **Instant**.
- Format: **Table** nếu được hỗ trợ trong editor.
- Legend/alias: không cần thay khóa `service`; đặt display name sau khi ghép.

Kiểm tra Data/Query Inspector nếu kết quả không như mong đợi. Có thể có một field `Time` bên cạnh `Value` và label `service`.

### 9.3. Thêm B, C, D

Thêm lần lượt các queries từ mục 6 và 7:

- B: 5xx requests/s.
- C: 5xx ratio dưới dạng fraction.
- D: p95 latency theo giây.

Giữ chúng là **Instant** và cùng datasource, time context. Nếu một query có thể trả hàng trăm series do thiếu `sum by(service)`, hãy sửa query trước khi dùng transformation.

### 9.4. Quan sát dữ liệu thô

Trước khi ghép, dùng **Table view / Inspect Data** nếu có để xem các data frames:

```text
Frame A: Time | service | Value
Frame B: Time | service | Value
Frame C: Time | service | Value
Frame D: Time | service | Value
```

Đừng dựa vào việc Grafana đang vẽ một bảng trong editor để kết luận đã join đúng. Nếu panel có nhiều frames và hiển thị từng frame riêng, cần Transformations để ghép theo khóa.

### 9.5. Tạo liên kết với ngữ cảnh điều tra

Sau khi panel cơ bản chạy đúng, tạo Data link từ field `service` tới dashboard chi tiết hoặc Explore:

- Title: `Xem service trong dashboard chi tiết`.
- Truyền time range và environment variables.
- Lấy service từ **dòng đang chọn**, không lấy service mặc định nếu bảng chứa nhiều dịch vụ.
- Nếu đi tới Loki/Tempo, kiểm tra datasource UID, tenant và tên nhãn.

Không dùng việc một Data link hiện thành công làm bằng chứng nó đã giữ đúng time/variables; click thử trên service không mặc định.

### 9.6. Save đúng phạm vi

Lưu dashboard vào folder lab. Nếu dashboard được provisioned hoặc quản lý bằng mã và Save UI bị chặn, không vượt cơ chế quản trị để sửa production; dùng bản sao được phép hoặc workflow source/review tương ứng.

## 10. Ghép bốn kết quả thành một dòng trên mỗi service

### 10.1. Vì sao cần Join by field?

Query A–D chạy độc lập; mỗi query thường có data frame riêng với field `service` và field giá trị. Người dùng muốn **một dòng** gồm bốn chỉ số của cùng service, không phải bốn bảng riêng. Grafana transformation **Join by field** có thể ghép các frames theo field chung, phù hợp khi:

1. Từng frame có đúng **một hàng cho mỗi khóa**.
2. Tên và kiểu field khóa đồng nhất, ví dụ string `service`.
3. Không có môi trường/namespace trùng tên service trong cùng kết quả.
4. Các queries tương ứng cùng thời điểm và population.

Một lỗi rất nguy hiểm là ghép theo field `Time`: checkout và inventory có thể cùng evaluation timestamp, nhưng không phải cùng đối tượng. Join phải dựa trên **định danh**, không chỉ trùng thời gian.

### 10.2. Cấu hình Join by field

Trong panel editor:

1. Mở tab **Transformations**.
2. Chọn **Add transformation → Join by field**.
3. Đặt **Field = service**.
4. Nếu có chế độ **Outer (tabular)**, chọn để giữ các dịch vụ có mặt ở một hoặc nhiều frames, sau đó kiểm tra các giá trị thiếu.
5. Xem Table preview và bảo đảm một service không lặp thành nhiều dòng.
6. Quan sát field names sau join: `Value #A`, `Value #B`, `Value #C`, `Value #D` hoặc tên tương tự tùy phiên bản/query editor.

Một số phiên bản hoặc data frame shapes có tên menu, chế độ join và thứ tự field khác. Hãy **Inspect data** và kiểm tra bản kết quả thật, không suy đoán cấu trúc từ ví dụ. Nếu hiện nhiều hàng/service, chưa được phép chuyển sang cấu hình màu như thể dữ liệu đã đúng.

### 10.3. Inner join và Outer join khác nhau

| Tình huống | Inner join | Outer join |
| --- | --- | --- |
| A có checkout và inventory, B chỉ checkout | Inventory có thể biến mất | Có thể giữ inventory với B trống |
| D p95 chưa tồn tại cho payment | Payment có thể biến mất | Payment vẫn có thể xuất hiện nếu A có |
| B có service lạ do lọc sai environment | Có thể mất dòng đó | Có thể lộ ra dòng chỉ có lỗi |
| Thiếu dữ liệu thực | Có thể che khuất thiếu sót | Dễ quan sát thiếu sót hơn nhưng cần giải thích null |

Với bảng sức khỏe, **outer join theo đúng grain** thường giúp lộ dữ liệu thiếu, nhưng có thể tạo hàng không có RPS nếu B/D chứa service ngoài phạm vi A. Sau join, kiểm tra rằng mỗi hàng có scope hợp lệ và không tự gán trạng thái Healthy cho những hàng chỉ có một cột.

Nếu nghiệp vụ yêu cầu chỉ hiển thị những services có A, có thể chọn một chiến lược dựa trên A làm danh sách chính, hoặc lọc những hàng không có A **sau khi đã ghi nhận lý do chúng thiếu**. Không dùng inner join như biện pháp “xóa sạch” các hàng khiến bảng trông xấu.

### 10.4. Mỗi field giá trị phải có nguồn rõ

Sau join, kiểm tra mapping:

| Field gốc | Nguồn | Tên cột sau đổi |
| --- | --- | --- |
| `Value #A` | Query A | Requests/s |
| `Value #B` | Query B | 5xx/s |
| `Value #C` | Query C | 5xx ratio |
| `Value #D` | Query D | p95 latency |
| `service` | Tất cả queries | Service |

Tên `Value #A` chỉ mang tính minh họa; thực tế có thể là `Value`, `A Value` hoặc display name đã được áp dụng. Đổi tên theo kết quả **quan sát được**, không dùng regex match tất cả fields Value rồi vô tình đặt cùng một unit/threshold.

### 10.5. Organize fields sau join

Thêm **Organize fields by name** (hoặc thao tác tương đương) **sau Join by field**:

- Đổi `service` thành `Service`.
- Đổi từng field A/B/C/D theo bảng mapping.
- Sắp xếp thứ tự: Service → Requests/s → 5xx/s → 5xx ratio → p95 latency.
- Ẩn `Time` nếu đây là bảng snapshot và evaluation timestamp đã được giải thích ở title/description.
- Chỉ ẩn các duplicate fields khi đã chắc chúng là duplicates, không phải dữ liệu khác khóa.

Transformations áp dụng theo thứ tự. Nếu Organize fields chạy trước Join và đổi tên `service` ở một frame, join có thể không còn field cùng tên. Vì vậy, kiểm tra từng bước sau khi thêm.

### 10.6. Nhận biết lỗi cardinality 1:n

Ví dụ A có một dòng checkout nhưng D có hai dòng checkout theo `route`. Join theo `service` có thể nhân bản row, khiến:

```text
checkout | 33.3 RPS | 420ms (route A)
checkout | 33.3 RPS | 900ms (route B)
```

Nếu người dùng cộng Requests/s từ hai dòng này, sẽ nhận 66,6 RPS — **gấp đôi** lưu lượng thật. Đây là lỗi grain, không phải lỗi định dạng Table. Cần tổng hợp D về một p95 đúng cho service trước khi join, không đơn giản dùng “Group by service → Average p95”.

### 10.7. Không để transformation tự xác định chỉ số nghiệp vụ

Grafana có transformations Reduce, Group by, Join by field, Add field from calculation. Chúng hữu ích để trình bày nhưng không thay thế phép tính đúng tại Prometheus:

- Tính `rate` từng counter series trước khi aggregate.
- Tính p95 từ histogram buckets trước khi hiển thị.
- Tính tỷ lệ trên tử/mẫu cùng population.
- Giữ series identity nhất quán.

Nếu dùng **Add field from calculation** để tính `B/A`, phải chắc B và A đã ghép đúng service, có zero-fill hợp lệ và A khác 0. Khi nghi ngờ, giữ Query C độc lập trong PromQL để dễ kiểm tra.

### 10.8. Nâng cao: service + route + method là khóa ghép phức hợp

Khi cần một dòng/route/method, cả bốn queries phải được tổng hợp ở grain:

```text
(environment, service, method, route)
```

Ví dụ RPS:

```promql
sum by (environment, service, method, route) (
  rate(
    http_requests_total{
      environment="production",
      service="checkout"
    }[5m]
  )
)
```

Ví dụ p95:

```promql
histogram_quantile(
  0.95,
  sum by (environment, service, method, route, le) (
    rate(
      http_request_duration_seconds_bucket{
        environment="production",
        service="checkout"
      }[5m]
    )
  )
)
```

Không dùng một field `service` để join kết quả route-level khi có nhiều routes/methods. Trong những workflow mà transformation chỉ cho chọn một field khóa, có thể chuẩn hóa khóa tổng hợp trước khi ghép bằng `label_join` trên từng vector:

```promql
label_join(
  sum by (environment, service, method, route) (
    rate(
      http_requests_total{
        environment="production",
        service="checkout"
      }[5m]
    )
  ),
  "row_key",
  " | ",
  "environment",
  "service",
  "method",
  "route"
)
```

Áp dụng **cùng cấu trúc `row_key`** cho các queries B/C/D; sau đó Join by field theo `row_key`. Chỉ dùng cách nối chuỗi khi đã chắc dấu phân cách ` | ` không xuất hiện trong các label values. Với dữ liệu có giá trị không kiểm soát, cần một ID ổn định ở nguồn hoặc phương pháp ghép đa trường được công cụ hỗ trợ, thay vì tạo khóa có thể va chạm.

### 10.9. Khóa ghép và phân quyền không phải một việc

`environment` hoặc `tenant` có thể nằm trong row key, nhưng điều đó **không enforce quyền truy cập**. Datasource/backend phải giới hạn dữ liệu theo danh tính người dùng. Không coi việc giấu cột tenant sau Organize fields là biện pháp bảo mật.

## 11. Hoàn thiện cột, đơn vị, màu và trạng thái

### 11.1. Standard options theo từng field

Trong Table field options hoặc Overrides:

| Field | Unit | Decimals gợi ý | Quy tắc diễn giải |
| --- | --- | --- | --- |
| Service | Chuỗi | — | Khóa định danh, không cộng |
| Requests/s | requests/second hoặc custom req/s | 1–2 | Lưu lượng; zero khác missing |
| 5xx/s | errors/second hoặc custom req/s | 2–3 | Số lỗi/s; có thể là 0 |
| 5xx ratio | **Percent (0.0–1.0)** | 2 | Giá trị nguồn `0.01` hiện `1,00%` |
| p95 latency | Time → seconds (s) nếu nguồn đo giây | Auto hoặc 0–2 | Có thể hiển thị ms tương ứng |

Nếu UI/phiên bản không có tên unit đúng như ví dụ, dùng unit tương đương và đối chiếu số hiển thị. Không gán percent (0–100) cho một fraction 0–1, nếu không `0.01` có thể hiện `0,01%` thay vì `1%`.

### 11.2. Min, Max và Thresholds

Không dùng chung một ngưỡng cho mọi cột. Ví dụ policy lab:

- `5xx ratio`: dưới 0,005 = trạng thái bình thường; từ 0,005 = Warning; từ 0,02 = Critical.
- `p95 latency (seconds)`: dưới 0,3 = trong mục tiêu; từ 0,3 = Warning; từ 0,8 = Critical.
- `Requests/s`: chỉ là lượng traffic; nhiều traffic không đồng nghĩa lỗi, ít traffic không mặc định là Healthy.

Mốc ở trên **chỉ dùng cho bài tập**, phải thay theo SLO/incident policy thực. Với field `5xx ratio`, thresholds vẫn được nhập trên **giá trị gốc 0–1**, kể cả khi Grafana hiển thị dưới dạng 0–100%.

### 11.3. Colored text và Colored background

Table hỗ trợ các cách trình bày màu tùy version, ví dụ **Colored text** hoặc **Colored background**. Có thể tô nhấn cột tỷ lệ lỗi và p95 khi vượt ngưỡng, nhưng phải giữ:

- Giá trị số đọc được.
- Unit/cửa sổ trong title hoặc description.
- Text label nếu có trạng thái.
- Tương phản phù hợp giữa chữ và nền ở dark/light themes.

Màu là kênh bổ sung; không chỉ dùng xanh/đỏ để phân biệt Error/No data. Trong một screenshot grayscale, người trực vẫn phải thấy `2,4%` và `1.200 ms` để nhận ra mức nghiêm trọng.

### 11.4. Không dùng Color threshold của p95 cho error ratio

Nếu một field override dùng regex matcher quá rộng, có thể vô tình áp thresholds seconds của p95 cho field ratio. Đặt override cụ thể theo **tên field sau Organize fields** và kiểm tra ít nhất một row vượt Warning/Critical trên lab data.

### 11.5. Sort và thứ tự ưu tiên

Một thứ tự có ích:

1. Những service có tỷ lệ 5xx vượt Critical.
2. Những service có p95 vượt mục tiêu.
3. Những service có telemetry thiếu hoặc No traffic.
4. Các service còn lại.

Table sorting đơn giản theo `5xx ratio` giảm dần có thể phù hợp lần đầu. Nhưng null/No data có thể nằm ở đầu/cuối tùy renderer; đừng để mất telemetry trôi xuống dưới như một hàng khỏe. Khi cần ưu tiên đa điều kiện, tạo field **severity/status** có định nghĩa backend hoặc calculation đã kiểm chứng và sắp xếp theo status priority.

### 11.6. No data, No traffic và Missing histogram

Đây là ba tình trạng khác nhau:

| Hiện tượng | RPS | Error ratio | p95 | Cách ghi |
| --- | ---: | ---: | ---: | --- |
| Traffic hợp lệ, không có lỗi | `>0` | 0% | Có giá trị | OK theo chỉ số lỗi, chưa kết luận toàn dịch vụ |
| Không có request nhưng counter vẫn hiện | 0 | Không xác định | Thường không xác định | NO TRAFFIC |
| Không có request counter | Trống | Trống | Có thể trống | NO DATA / UNKNOWN |
| Counter có, histogram thiếu | `>0` | Có thể có | Trống | LATENCY NO DATA |
| Scrape fail | Không tin cậy | Không tin cậy | Không tin cậy | TELEMETRY ERROR |

Không tự dùng Value mappings chuyển mọi `Null` sang `0` vì sẽ làm bảng có vẻ đầy đủ nhưng che lỗi ingestion. Nếu cần một cột trạng thái đáng tin, phải **xây logic từ nhiều tín hiệu**, gồm volume, availability/freshness và error/latency policies.

### 11.7. Một cột trạng thái phải có điều kiện đo lường được

Thứ tự kiểm tra ví dụ:

```text
if telemetry missing/stale:
    status = NO DATA
else if request rate == 0:
    status = NO TRAFFIC
else if error ratio >= 0.02 or p95 >= 0.8s:
    status = CRITICAL
else if error ratio >= 0.005 or p95 >= 0.3s:
    status = WARNING
else:
    status = OK FOR THESE RED INDICATORS
```

Đây là **pseudo-logic**, không phải một cấu hình Grafana alert rule sẵn dùng. Để triển khai thật, định nghĩa telemetry freshness/scrape health, xử lý missing labels và các trường hợp null rõ ràng. Tránh gọi “service healthy” chỉ vì lỗi bằng 0 trong khoảng không có traffic.

### 11.8. Tooltips và mô tả panel

Mô tả panel nên nêu ngắn gọn:

> “Bảng RED theo service: Requests/s và 5xx/s từ `rate(http_requests_total[5m])`; 5xx ratio = lỗi/tổng; p95 từ histogram buckets trong 5 phút cuối khoảng thời gian đang chọn. Thiếu metric không tự chuyển thành 0. Ngưỡng màu là policy lab.”

Nhờ đó người trực biết các cột đang dùng cùng 5-minute window và hiểu vì sao khi chọn Last 24h, bảng vẫn là snapshot cuối window.

## 12. Variables, truy vấn động và data links

### 12.1. Biến environment

Tạo variable `environment`:

- Name: `environment` (tên kỹ thuật dùng trong query).
- Label: `Môi trường` hoặc `Environment`.
- Kiểu lựa chọn: Query/Custom tùy datasource/lab.
- Values ví dụ: `production`, `staging`.
- Mặc định: một giá trị hợp lệ, **single-select** cho bài cơ bản.

Query A sau khi dùng variable:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="$environment"
    }[5m]
  )
)
```

Áp dụng **cùng biến environment** cho B, C và D. Nếu chỉ sửa A thì bảng có thể ghép RPS staging với p95 production mà không báo lỗi rõ.

### 12.2. Biến service và multi-value

Tạo query variable `service` lấy các giá trị theo environment. Query minh họa:

```text
label_values(
  http_requests_total{environment="$environment"},
  service
)
```

Cú pháp/query type của variable editor phụ thuộc Grafana version. Điều quan trọng là **danh sách service phải thuộc environment đang chọn**, tránh All của toàn bộ tenant và tránh query variable không cần thiết mỗi khi time range thay đổi.

Khi biến `service` cho phép multi-value, dùng regex matcher:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="$environment",
      service=~"${service:regex}"
    }[5m]
  )
)
```

Dùng cùng selector trong B/C/D. Không đổi sang `service="$service"` khi source variable có nhiều giá trị; string nội suy có thể không phải một label value hợp lệ.

### 12.3. All và cardinality

Khi chọn **All services**, Prometheus có thể trả nhiều service rows; grouping chỉ theo service vẫn có thể hữu ích cho overview nhưng backend phải xét nhiều source series. Đối với dashboard có hàng nghìn services:

- Đặt default environment/namespace có phạm vi hợp lý.
- Giới hạn selection hoặc tạo dashboard theo team/cluster.
- Đặt Top N theo tiêu chí rõ thay vì trả tất cả.
- Cho phép drilldown sang service detail.
- Đo query duration và số rows trong Query Inspector.

**All** thay đổi theo label population; nó không phải danh sách bất biến và không thể dùng làm ranh giới phân quyền.

### 12.4. Route selection cho phần nâng cao

Nếu muốn bảng route-level, tạo biến `route` phụ thuộc `environment` và `service`; sau đó đổi grouping tất cả queries sang `(service, method, route)` hoặc một grain đã nêu ở mục 10.8. Không thêm `var-route` chỉ cho query A nhưng giữ D ở service grain.

Với route templates có dấu `/`, dấu ngoặc hoặc Unicode, phải dùng cách formatting/escaping phù hợp khi nội suy vào PromQL và URL. Không lấy raw request path do user nhập để thay thế route template.

### 12.5. Data link từ dòng Table

Ví dụ một URL tới dashboard chi tiết trong cùng Grafana:

```text
/d/service-detail-uid/service-detail?${__url_time_range}&var-environment=${environment}&var-service=${__data.fields["Service"]}
```

Cú pháp trên minh họa macro trong **Data link editor**. Tên field trong `__data.fields` phải đúng field sau transformations; có phiên bản yêu cầu tên gốc `service` thay vì display name `Service`. Hãy chọn macro từ variable picker và **Preview** link được tạo. Với các ký tự đặc biệt hoặc multi-value, kiểm tra URL encoding trước khi gửi.

Tránh vừa thêm `${__all_variables}` vừa truyền `var-service` từ row nếu dashboard nguồn cũng có `service`, vì sẽ tạo hai giá trị cho một biến. Chọn một trong hai cách theo mục tiêu: giữ selection toàn dashboard hoặc mở đúng row được click.

### 12.6. Từ Table đến Explore, Loki và Tempo

Từ Table, một quy trình điều tra hợp lý là:

1. Chọn service có error ratio hoặc latency bất thường.
2. Mở dashboard service detail cùng environment/time range.
3. Mở metrics trong Prometheus Explore để xem route/pod/instance.
4. Từ dashboard hoặc logs, mở Loki bằng các stream labels đã xác minh.
5. Nếu có Trace ID hợp lệ, mở trace Tempo; nếu chưa có, dùng TraceQL search theo service/time/duration khi backend hỗ trợ.

Không cố tự dựng URL Explore state nếu chưa kiểm tra cơ chế của Grafana version. Ưu tiên menu **Explore** hoặc tính năng link có sẵn để lấy đúng datasource/query/time context.

### 12.7. Mở rộng nhưng không làm lộ dữ liệu

Variable `environment`, `service` hoặc `tenant` chỉ là bộ lọc. Người dùng có thể sửa tham số URL; backend/datasource phải tự enforce authorization. Không đặt credentials, email, request payload nhạy cảm hoặc token vào link. Nếu người nhận không có quyền Loki/Tempo, ghi rõ **Access denied** là trạng thái quyền, không đổi tenant selector để truy cập dữ liệu trái phép.

## 13. Kiểm chứng kết quả, phân tích sự cố và xử lý lỗi

### 13.1. Không nghiệm thu bảng chỉ vì có đủ cột

Một panel Table có thể trông đúng định dạng nhưng vẫn sai về nghiệp vụ:

- Hai queries dùng hai environments khác nhau.
- Ratio lấy 5xx của một service chia cho traffic của nhiều services.
- P95 được trung bình từ p95 các pods.
- Join theo `Time` thay vì `service`.
- Null được thay thành 0 và hiển thị màu xanh.
- Percent unit sai thang 0–1.
- Một service xuất hiện hai lần vì Query D còn label route.

Do đó, phải kiểm tra **từng query**, **khóa ghép** và **giá trị sau join** bằng số liệu đối chiếu, không chỉ xem màu và tên cột.

### 13.2. Sổ đối chiếu thủ công

Giả sử trong 5 phút có bộ dữ liệu tổng hợp sau:

| Service | Requests | HTTP 5xx | RPS xấp xỉ | 5xx/s xấp xỉ | 5xx ratio |
| --- | ---: | ---: | ---: | ---: | ---: |
| checkout | 10.000 | 100 | 33,333 | 0,333 | 1,00% |
| inventory | 3.000 | 0 | 10,000 | 0 | 0,00% |
| payment | 0 | 0 | 0 | — | Không xác định |

Độ trễ p95 của hai service có traffic trong ví dụ lần lượt là 420 ms và 180 ms, được **giả định đã tính từ histogram**; không thể suy p95 chỉ từ hai cột Requests và HTTP 5xx. Hãy kiểm tra:

1. `5xx/s` không lớn hơn `RPS` trong cùng quần thể và window, trừ các sai lệch ngắn hạn do thiết bị đo hoặc schema cần phân tích.
2. `5xx ratio` hợp lệ nằm trong 0–1 (tương đương 0–100%) nếu hai counter nhất quán.
3. Một phép nhân 100 không xuất hiện hai lần trong unit/PromQL.
4. RPS và 5xx rate có đơn vị trên giây; count số request là đại lượng khác.
5. Payment không được gắn nhãn Healthy khi không có traffic.

Nếu số đo thay đổi nhanh hoặc scrape không khớp đúng ranh giới, `rate` và `increase` ước lượng có thể lệch số đếm thủ công. Mục tiêu là nhận ra **sai số hệ thống**, không bắt buộc từng chữ số thập phân luôn bằng phép chia giản lược.

### 13.3. Tình huống giả định: checkout có lỗi, inventory chậm

Người trực mở bảng:

| Service | Requests/s | 5xx/s | 5xx ratio | p95 |
| --- | ---: | ---: | ---: | ---: |
| checkout | 33,3 | 0,8 | 2,40% | 340 ms |
| inventory | 28,0 | 0,02 | 0,07% | 1.200 ms |
| payment | 18,0 | 0 | 0,00% | 190 ms |

Với policy lab error ratio Critical từ 2% và p95 Critical từ 800 ms:

- **Checkout** đáng chú ý vì tỷ lệ lỗi HTTP 5xx cao.
- **Inventory** đáng chú ý vì p95 latency cao, dù 5xx thấp.
- **Payment** không có triệu chứng đáng kể theo hai chỉ số này trong cùng cửa sổ, nhưng chưa đủ để khẳng định toàn dịch vụ khỏe.

Lưu lượng và số liệu trên là **giả định**. Bảng giúp phát hiện nơi cần điều tra tiếp; nó không chứng minh inventory gây ra lỗi checkout. Người trực cần kiểm tra dependency metrics, logs có lỗi và các spans trong traces tương ứng.

### 13.4. Hành trình điều tra từ bảng

```mermaid
flowchart TD
    A["Table RED theo service"] --> B{"Có telemetry và traffic?"}
    B -->|Không đủ dữ liệu| C["Kiểm tra Prometheus scrape, label và datasource"]
    B -->|Có| D{"Lỗi cao hay p95 cao?"}
    D -->|5xx cao| E["Mở request/error query theo route và status"]
    D -->|p95 cao| F["Mở histogram theo route và dependency latency"]
    E --> G["Loki logs cùng service và time"]
    F --> H["Tempo traces chậm cùng time"]
    G --> I["Đối chiếu nguyên nhân khả dĩ"]
    H --> I
```

Hãy giữ `environment`, `service` và incident window khi chuyển sang dashboard chi tiết/Explore. Mở một trace cụ thể bằng Trace ID hợp lệ có thể giúp khoanh request, nhưng trace sampling và retention có thể làm một số requests không có trace để xem.

### 13.5. Khi bảng rỗng hoàn toàn

Thứ tự kiểm tra:

1. Datasource Prometheus có chọn đúng instance/tenant và có quyền không?
2. Grafana time picker có bao phủ thời điểm Prometheus có metrics không?
3. Metric names có tồn tại không? Kiểm tra trong Explore.
4. `environment`, `service`, `status_code` có đúng label keys không?
5. Query type có đúng Instant/Range cho Table design không?
6. Từng query A–D có trả data frame trước Transformations không?
7. Join có đang dùng field trùng tên, trùng kiểu và đúng grain không?
8. Có filter/Organize transformation nào loại hết dòng không?

Chỉ khi xác định query/transform đúng mới kiểm tra CSS, theme hoặc renderer; việc đổi màu không sửa được bảng rỗng.

### 13.6. Khi chỉ thiếu cột 5xx/s hoặc p95

Đừng tắt cột bị thiếu để “đạt” bài thực hành. Xem:

- **B thiếu:** có series 5xx không; label matcher có đúng không; zero-fill có chỉ áp dụng khi A tồn tại không?
- **D thiếu:** histogram bucket có được instrument không; label `le` còn không; count volume có đủ không; native-vs-classic?
- **C thiếu:** mẫu số 0/absent; vector matching theo `service`; hai vế cùng population?
- **Chỉ một service thiếu:** exporter/instance/label schema có khác các service khác không?

Một số hệ thống có request counter nhưng chưa instrument histogram. Lúc đó phải ghi `LATENCY NO DATA` và bổ sung instrumentation theo quy trình, không dùng average CPU load hoặc request duration `_sum` thay cho p95.

### 13.7. Khi service bị lặp nhiều hàng

Kiểm tra từng query:

```promql
count by (service) (
  sum by (service, route) (
    rate(
      http_requests_total{environment="production"}[5m]
    )
  )
)
```

Đây là ví dụ **đếm số route groups theo service**. Nếu bảng route-level có nhiều routes, việc join chỉ theo service sẽ nhân bản hàng. Sửa bằng cách:

1. Chuyển tất cả queries về service grain; hoặc
2. Chuyển tất cả về cùng composite key service/route/method/environment; và
3. Xác minh uniqueness trước khi join.

Không dùng Reduce/Last trên những dòng trùng để che cardinality 1:n.

### 13.8. Khi bảng chậm

Với mỗi query, mở Inspector và ghi:

- Time range và evaluation step/type.
- Thời gian backend query.
- Số series/rows trả về.
- Label selectors và group-by.
- Số panels/queries thực thi đồng thời.
- Transformations làm dữ liệu tăng hàng sau join hay không.

Đề xuất tối ưu trước tiên **ở nguồn**: thu hẹp environment/service/time, bỏ labels không cần, dùng `sum by(service)` đúng, chọn Instant cho snapshot. Nếu những biểu thức tương tự được dùng rất thường xuyên, cân nhắc recording rules đã review. Không dùng Top N để che việc error ratio tính sai hoặc loại service không mong muốn khỏi monitoring.

### 13.9. Ma trận triệu chứng và cách xử lý

| Triệu chứng | Giả thuyết | Kiểm tra/sửa |
| --- | --- | --- |
| RPS có giá trị hàng triệu | Đang hiển thị raw counter thay vì rate | Dùng `rate(counter[5m])` |
| RPS âm hoặc rất lạ | Tự trừ counter, gặp reset | Dùng `rate` từng series trước khi sum |
| Tỷ lệ 5xx hiện 0,01% thay vì 1% | Sai Percent unit hoặc nhân chia scale | Kiểm tra fraction 0–1, chọn Percent (0–1) |
| Tỷ lệ 5xx lớn hơn 100% | Tử/mẫu không cùng quần thể hoặc label scopes lệch | So selectors/window/grouping/metric family |
| Inventory biến mất khỏi Table | Inner join loại dòng thiếu B | Dùng outer/left strategy, kiểm tra null/zero |
| Một service hiện nhiều hàng | Query còn route/pod label, join key không duy nhất | Tổng hợp đúng grain và so uniqueness |
| p95 sai hoặc NaN | `le` bị bỏ, bucket thiếu, no traffic | Xác minh histogram input và count volume |
| p95 gấp 1.000 lần | Nhân ms nhưng unit vẫn seconds | Đặt unit/thang đúng tại một chỗ |
| Mọi service 0% lỗi | Status-code label sai, fallback che lỗi | Kiểm tra raw 5xx series trước zero-fill |
| Cả A–D đều trống | Datasource/time/metric/environment sai | Khởi động từ Explore và kiểm tra schema |
| Row giữ dữ liệu kỳ trước | Time range/refresh, cache, stale hoặc snapshot | Kiểm tra timestamp, query Inspector, freshness |
| Service staging và production trộn nhau | Join chỉ theo service khi có multi environment | Group/join theo environment + service |
| Chỉ một service thiếu latency | Instrumentation histogram khác schema | Đối chiếu metric và label coverage |
| Table chậm dù vài dòng | Source series nhiều, query rộng, join/render | Thu hẹp labels/time ở Prometheus, đo Inspector |
| Dùng `Last` trên range query cho Stat mà giá trị lệch | Range query và reduce semantics | Dùng Instant cho snapshot theo `to` |
| Màu Critical nhưng không thấy số | Colored background/field config che thông tin | Hiển thị value, unit, status và contrast |
| Link mở nhầm service | Dùng variable All/default thay giá trị row | Dùng Data link field service, kiểm tra URL |
| No data bị tô xanh | Null bị map 0 | Giữ Unknown/No data khác Healthy |
| Alert không firing dù Table đỏ | Visualization threshold không phải alert rule | Kiểm tra rule riêng và query evaluation |
| Người xem khác không truy vấn được | Quyền datasource/tenant/folder khác | Kiểm tra authorization, không lách selector |

### 13.10. Checklist nghiệm thu khoa học và vận hành

Một bảng được coi là **đúng về kỹ thuật** khi:

- [ ] Query A–D có cùng datasource, environment, evaluation time và window.
- [ ] RPS, 5xx/s và p95 có **đơn vị đúng**.
- [ ] Counter `rate` chạy **trước** tổng hợp.
- [ ] p95 từ buckets giữ `le` đến lúc gọi `histogram_quantile`.
- [ ] Ratio lấy tử/mẫu **cùng population** và cùng khóa.
- [ ] Có đúng một dòng/service trong phạm vi lab.
- [ ] Không mất dịch vụ chỉ vì thiếu error series hoặc histogram.
- [ ] No data, No traffic và 0 errors không bị đánh đồng.
- [ ] Join field không chứa va chạm key.
- [ ] Thresholds không lẫn thang fraction với percent.
- [ ] Data links giữ đúng time/environment/service và quyền truy cập.
- [ ] Inspector/readback xác nhận dữ liệu và không có timeout đáng kể.

Đây là kiểm tra tính đúng đắn tại lab. Một bảng production còn cần review SLO, kiểm thử khả năng truy cập, ownership, provisioning, alerting và giám sát độ tươi telemetry.

## 14. Bài lab có thể thực hiện và ghi nhận kết quả

### 14.1. Nhiệm vụ

Tạo một dashboard Grafana lab với panel **Table RED — Service Health**. Mỗi service đang được quan sát có một hàng và những cột sau: `Service`, `Requests/s`, `5xx/s`, `5xx ratio`, `p95 latency`. Nếu môi trường cho phép, thêm trạng thái telemetry và Data link. Người học phải **chứng minh số liệu đúng qua Explore** chứ không chỉ làm cho Table hiển thị đủ cột.

### 14.2. Chuẩn bị dữ liệu lab

Đặt một trong hai tình huống:

- **Có metrics thật của lab:** dùng metric schema do team cung cấp, không sửa instrumentation hoặc recording rules của production.
- **Không có metrics mẫu đúng schema:** dùng test environment/fixture đã được cấp quyền và ghi các bước runtime `NOT_VERIFIED` nếu không thể thực thi.

Không tự tạo metric, datasource, quyền hoặc backend mới ngoài phạm vi được giao. Các service names, labels, route templates, values và ngưỡng ở bài chỉ là ví dụ.

### 14.3. Bộ kiểm thử với số liệu giả định

| Dịch vụ | 5-minute requests | 5xx count | Error ratio kỳ vọng | p95 giả định |
| --- | ---: | ---: | ---: | ---: |
| checkout | 10.000 | 100 | 1,00% | 0,42 s |
| inventory | 3.000 | 0 | 0,00% | 0,18 s |
| payment | 0 | 0 | Undefined/No traffic | Undefined |

**Không nhập trực tiếp số này vào Grafana rồi coi là kết quả Prometheus.** Chỉ dùng làm bài tính tay và test logic. Nếu dùng fixture, mô tả cách fixture sinh counter/histogram, scrape timestamps và trạng thái dữ liệu thiếu.

### Phần A — Quan sát datasource và lập schema thực

1. Mở Grafana lab, ghi instance/organization, version và folder được phép sửa.
2. Ghi Prometheus datasource name/UID và xác nhận đúng environment.
3. Mở Explore, chọn datasource Prometheus.
4. Đặt khoảng Last 1 hour, ghi timezone và scrape interval nếu biết.
5. Tìm request counter metric; xác nhận tên và kiểu counter.
6. Kiểm tra labels môi trường, service, method, route, status code.
7. Tìm classic histogram `_bucket` và xác nhận label `le`.
8. Kiểm tra latency unit là seconds, milliseconds hay đơn vị khác.
9. Kiểm tra một counter gốc theo Range để thấy mức tăng hoặc resets.
10. Ghi mapping từ schema thật sang `http_requests_total` và `http_request_duration_seconds_bucket` của bài.

### Phần B — Viết và kiểm tra PromQL RED

11. Viết Query A tính `sum by(service)(rate(counter[5m]))`.
12. Chạy Instant và xác nhận mỗi service có một series/value.
13. Viết Query B chỉ cho HTTP 5xx theo đúng status-code label.
14. Kiểm tra có service không có 5xx series mặc dù A có kết quả.
15. Nếu schema đã được xác minh, áp dụng chính sách zero-fill có điều kiện bằng `or on(service) (0 * traffic)`.
16. Viết Query C = B/A dựa trên cùng event population.
17. Thử service có mẫu số bằng 0; xác nhận không map thành Healthy.
18. Viết Query D = `histogram_quantile(0.95, sum by(service,le)(rate(bucket[5m])))`.
19. Kiểm tra p95 bằng cách xem histogram counts và buckets trong Explore.
20. Kiểm tra A–D cùng environment, 5-minute range và grouping key `service`.

### Phần C — Tạo Grafana Table

21. Tạo dashboard mới trong folder lab, đặt title rõ mục đích.
22. Đặt default time range một giờ và refresh phù hợp scrape interval.
23. Thêm panel Table với title nêu rolling window 5 phút.
24. Chọn đúng Prometheus datasource.
25. Thêm queries A, B, C, D, tất cả ở chế độ **Instant**.
26. Chọn Format **Table** nếu editor hỗ trợ và Inspect frames sau từng query.
27. Xác nhận field `service` có mặt ở cả bốn frames.
28. Thêm **Join by field** theo `service`.
29. Chọn Outer (tabular) hoặc chiến lược ghép giữ dòng thiếu theo phiên bản.
30. Kiểm tra một dòng/service, không trùng row và không mất inventory vì B thiếu.
31. Thêm **Organize fields** sau Join.
32. Đổi tên fields A/B/C/D thành Requests/s, 5xx/s, 5xx ratio, p95.
33. Sắp thứ tự cột và ẩn Time/duplicate fields không cần.

### Phần D — Chuẩn hóa đơn vị và trạng thái

34. Đặt unit request rate là req/s và error rate là req/s.
35. Đặt field 5xx ratio theo Percent (0–1), kiểm tra `0,01` thành `1%`.
36. Đặt p95 latency theo đơn vị giây hoặc đổi một lần sang milliseconds có chủ đích.
37. Thử thresholds lab: ratio 0,005/0,02; p95 0,3/0,8 s nếu raw seconds.
38. Thử trường hợp Warning/Critical và kiểm tra số vẫn đọc được khi bỏ màu.
39. Thử một hàng thiếu histogram nhưng có RPS; ghi `LATENCY NO DATA` thay vì 0ms.
40. Thử không có traffic và thiếu cả counter; nêu cách phân biệt với lỗi bằng 0.

### Phần E — Variables và liên kết điều tra

41. Tạo biến single-select `environment`, thử đổi production/staging trong lab.
42. Sửa **cả A–D** dùng chung environment variable và kiểm tra dữ liệu đổi nhất quán.
43. Tạo biến `service` nếu cần; kiểm thử multi-value/All và regex matcher.
44. Thêm Data link lấy service từ row và giữ time/environment sang dashboard chi tiết được cấp quyền.
45. Click một row không phải mặc định và xác nhận link giữ đúng service/time.
46. Nếu có Loki/Tempo datasource, kiểm tra drilldown trên dữ liệu hợp lệ; nếu không, ghi NOT_VERIFIED.

### Phần F — Nghiệm thu và bàn giao

47. Mở Query Inspector để ghi lại truy vấn sau variable interpolation và số rows.
48. So Table values với kết quả A–D ở Explore trong cùng evaluation time.
49. Tính tay trường hợp 10.000 requests, 100 5xx và giải thích RPS, 5xx/s, ratio.
50. Thử ít nhất một service thiếu lỗi, một service không có traffic và một trường hợp histogram thiếu.
51. Ghi nhận panel load/query duration, các assumptions và sự khác biệt schema.
52. Save dashboard lab, ghi dashboard UID và hoàn thành phiếu nghiệm thu.

### 14.4. Phiếu thực hành

| Hạng mục | Giá trị ghi nhận / đánh giá |
| --- | --- |
| Grafana instance và version | … |
| Folder/owner | … |
| Dashboard UID | … |
| Prometheus datasource UID | … |
| Metric counter thực tế | … |
| Histogram metric/đơn vị thực tế | … |
| Label mappings | … |
| Time range/evaluation time | … |
| RPS window và ratio window | 5 phút hoặc giải thích thay đổi |
| Query A có đúng 1 value/service | PASS / FAIL |
| Query B nhận diện HTTP 5xx | PASS / FAIL |
| B zero-fill an toàn | PASS / FAIL / NOT_APPLICABLE |
| Query C ratio và unit | PASS / FAIL |
| Query D p95 từ histogram đúng | PASS / FAIL / NOT_VERIFIED |
| Một dòng mỗi service | PASS / FAIL |
| Join key chính xác | PASS / FAIL |
| Null/No traffic/No data khác nhau | PASS / FAIL |
| Màu và threshold đúng thang | PASS / FAIL |
| Environment variable nhất quán | PASS / FAIL |
| Multi-value/All (nếu dùng) | PASS / FAIL / NOT_APPLICABLE |
| Dashboard detail link | PASS / FAIL / NOT_VERIFIED |
| Loki/Tempo drilldown | PASS / FAIL / NOT_VERIFIED |
| Đối chiếu Explore và tính tay | PASS / FAIL |
| Query Inspector / hiệu năng | PASS / FAIL / NOT_VERIFIED |
| Kết quả cuối | PASS / FAIL / NOT_VERIFIED |

### 14.5. Rubric chấm bài gợi ý

| Tiêu chí | Trọng số | Cách đánh giá |
| --- | ---: | --- |
| Hiểu metric/schema, population và window | 20% | Giải thích được metric counter/histogram và source labels |
| PromQL đúng RPS/error ratio/p95 | 30% | Rate-before-sum, numerator/denominator và histogram bucket đúng |
| Table join/field config | 20% | Một row/service, không nhân row, units và thresholds đúng |
| Null/No traffic/No data | 15% | Không map thiếu dữ liệu thành Healthy |
| Variables/drilldown | 10% | Giữ đúng environment/service/time, quyền phù hợp |
| Bằng chứng kiểm thử | 5% | Inspector, Explore, bản ghi PASS/FAIL rõ |

Rubric là gợi ý học tập, không thay tiêu chí đánh giá chính thức của tổ chức.

### 14.6. Điều kiện PASS

Bài được đánh giá hoàn thành kỹ thuật khi người học tạo được **một Table RED đúng grain**, có giá trị từ Prometheus được xác minh hoặc ghi rõ các phần không đủ điều kiện lab, giữ đúng unit/time window; phân biệt 0 với missing; không đánh mất service do join; và mô tả được hành động điều tra tiếp theo. Nếu không có dữ liệu histogram thực, không được báo Query D đã được kiểm chứng chỉ vì biểu thức đúng cú pháp.

## 15. Câu hỏi tự kiểm tra và đáp án

**1. RED là gì và bốn cột số trong bảng này thể hiện điều gì?**  
RED gồm Rate, Errors, Duration. Bảng dùng Requests/s để đo lưu lượng, 5xx/s đo tốc độ lỗi, 5xx ratio đo tỷ lệ lỗi và p95 latency đo tail latency ước lượng từ histogram.

**2. Vì sao không đưa `http_requests_total` trực tiếp vào cột RPS?**  
Vì đó là counter tích lũy, không phải tốc độ mỗi giây. Dùng `rate(http_requests_total[5m])` rồi tổng hợp trên service.

**3. Vì sao nên tính rate trước khi cộng các pod counters?**  
Để Prometheus xử lý resets của từng counter series trước khi tổng hợp, tránh làm mất thông tin reset khi cộng các counter thô.

**4. Query A và B phải có điểm chung nào?**  
Cùng metric family/quần thể, environment/service scope, rolling window và grouping key; khác nhau ở điều kiện lọc status HTTP 5xx của B.

**5. Với 10.000 requests và 100 HTTP 5xx trong 300 giây, error ratio là bao nhiêu?**  
`100/10000 = 0,01 = 1%`. RPS xấp xỉ `33,33`, error rate xấp xỉ `0,333/s` nếu counter tăng đều, không reset và đơn giản hóa extrapolation.

**6. Trong Grafana, giá trị ratio `0,024` nên hiển thị thế nào?**  
Chọn Percent (0–1) để hiển thị **2,4%**; thresholds gốc 0,005 và 0,02 tương ứng 0,5% và 2%.

**7. Nếu service có traffic nhưng chưa từng phát sinh 5xx series, có nên inner join B với A không?**  
Không nếu mục tiêu giữ mọi service. Inner join có thể làm dịch vụ khỏe biến mất. Có thể outer join hoặc fallback B=0 có điều kiện từ A sau khi schema đã xác minh.

**8. Vì sao fallback `or on(service) (0 * A)` không chứng minh telemetry khỏe?**  
Vì nó chỉ tạo 0 cho những service có A trong query. Nó không chứng minh scrape ổn và có thể che status matcher sai; vẫn cần kiểm tra metric schema và data freshness.

**9. RPS bằng 0 và RPS thiếu series khác gì nhau?**  
RPS=0 từ một metric hợp lệ có thể là No traffic. Thiếu series có thể do scrape/ingestion/label/datasource; phải được báo No data/Unknown, không tự gán 0.

**10. Khi traffic bằng 0, error ratio nên là 0% không?**  
Không. Mẫu số bằng 0 khiến tỷ lệ không xác định; nên hiển thị N/A/No traffic và kiểm tra dữ liệu, không coi đó là Healthy.

**11. Vì sao không lấy trung bình các p95 theo pod?**  
Percentiles không thể tổng hợp bằng trung bình đơn giản khi số request và phân phối khác nhau. Với classic histogram phải sum bucket rates đúng grain rồi gọi `histogram_quantile`.

**12. Vì sao phải giữ label `le` trước `histogram_quantile`?**  
`le` xác định ranh giới buckets. Bỏ nó quá sớm sẽ làm mất cấu trúc histogram cần để ước lượng percentile.

**13. Metric classic histogram và native histogram dùng query giống nhau không?**  
Không hoàn toàn. Classic histogram thường dùng `_bucket` với `sum by(service,le)`; native histogram dùng histogram samples và có thể dùng `sum by(service)` sau `rate`. Phải kiểm tra backend/version/metric type.

**14. Vì sao p95=0 khi không có traffic không phải giá trị hợp lệ để báo Healthy?**  
Không có request thì không có phân phối latency để ước lượng. Zero có thể là default hoặc artifact, nên hiển thị N/A/No data thay vì 0ms.

**15. Khi tạo Table theo service, nên dùng Instant hay Range query?**  
Instant cho một snapshot giá trị tại evaluation time của các metric rolling-window; Range cho time series xu hướng. Với Table một dòng/service, Instant + Table thường đơn giản hơn.

**16. Vì sao không join các frames theo field `Time` đơn thuần?**  
Vì nhiều services có chung evaluation timestamp. Ghép theo Time có thể trộn request rate của checkout với p95 của inventory.

**17. Inner join khác outer join thế nào khi thiếu p95 của inventory?**  
Inner join có thể bỏ inventory; outer join giữ inventory với p95 trống, giúp người trực nhận diện thiếu telemetry.

**18. Nếu Query A group theo service còn Query D group theo service/route, điều gì có thể xảy ra?**  
Một RPS service bị lặp trên nhiều route rows và kết quả có thể bị hiểu nhầm hoặc cộng trùng. Phải tổng hợp tất cả về cùng grain hoặc dùng composite row key khi thật sự muốn route-level Table.

**19. Khi chọn nhiều environments, khóa `service` có đủ không?**  
Không. Cần phân biệt environment cùng service, chẳng hạn bằng composite key `(environment, service)` hoặc lựa chọn environment single-select.

**20. Grafana Organize fields có nên đứng trước Join by field không?**  
Thông thường nên Join theo tên khóa chung trước, sau đó mới đổi tên/ẩn fields. Đổi tên field `service` ở một frame trước khi join có thể làm mất khóa chung.

**21. Vì sao Grafana transformation Filter hoặc Reduce không thay thế tối ưu PromQL ở nguồn?**  
Vì transformation chạy sau khi backend đã trả dữ liệu. Nếu Prometheus đã xử lý hàng nghìn series thì ẩn bớt cột chỉ giảm phần hiển thị, không giảm hoàn toàn chi phí truy vấn.

**22. Khi mở Data link từ Table, làm sao giữ đúng service đã click?**  
Lấy service từ field của row được chọn, truyền cùng environment và time range; kiểm tra link trong tab mới. Không dùng default service variable nếu bảng chứa nhiều services.

**23. Bảng hiện Critical ở cột tỷ lệ lỗi có tự tạo Grafana alert không?**  
Không. Visualization threshold chỉ đổi cách hiển thị. Alert rule, evaluation interval, no-data/error handling và notification policy cần cấu hình độc lập.

**24. Cần làm gì nếu Query A có dữ liệu nhưng Query D luôn trống?**  
Kiểm tra metric histogram có được instrument, tên/đơn vị, label `le`, service mapping, data source, traffic và thời gian scrape; không thay D bằng average từ `_sum` mà gọi là p95.

**25. Bằng chứng tối thiểu để nghiệm thu bài là gì?**  
Query A–D được kiểm tra trong Explore/Inspector, Table có đúng một row/service và đúng units, có tình huống null/zero được kiểm thử, ratio/p95 tính đúng, link giữ ngữ cảnh, bảng có UID và phiếu nghiệm thu ghi rõ PASS/FAIL/NOT_VERIFIED.

## 16. Tài liệu tham khảo, giới hạn phiên bản và ghi nhớ

### 16.1. Tài liệu kỹ thuật nên đối chiếu khi triển khai

1. [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): selectors, label matchers, instant/range vectors và ngữ nghĩa matching.
2. [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_quantile`, `label_join` và xử lý counter/histogram.
3. [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `or on(...)`, phép chia vector và grouping semantics.
4. [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): vì sao histogram có thể tổng hợp được và giới hạn quantile.
5. [Grafana — Prometheus datasource](https://grafana.com/docs/grafana/latest/datasources/prometheus/): cấu hình, truy vấn và datasource permissions tùy deployment.
6. [Grafana — Table visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/table/): cách thiết kế fields, cell options và hiển thị dữ liệu bảng.
7. [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/): Join by field, Organize fields và thứ tự transformations.
8. [Grafana — Standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/): units, decimals, display names.
9. [Grafana — Thresholds](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-thresholds/): steps và ngữ nghĩa threshold.
10. [Grafana — Variables](https://grafana.com/docs/grafana/latest/dashboards/variables/): query variables, multi-value/All và chained variables.
11. [Grafana — Data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/): drilldown và macro giá trị field/time range.
12. [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/): kiểm tra query, dữ liệu, time range và query context.

Các đường dẫn `/latest/` phản ánh nội dung tài liệu Grafana/Prometheus ở thời điểm truy cập, có thể khác bản đang chạy trong tổ chức. Cấu hình **Instant + Table**, transformation UI, field name sau join, đơn vị, macros và hỗ trợ histogram có thể thay đổi theo Grafana, Prometheus và plugin versions. Hãy kiểm tra trực tiếp trong **Grafana version của lab**, không khẳng định một thao tác hoặc ví dụ đã được xác thực trên production nếu chưa thử.

### 16.2. Checklist cuối trước khi sử dụng thực tế

- **Đúng dữ liệu:** request counter và latency histogram dùng đúng schema/đơn vị.
- **Đúng thời gian:** A–D cùng evaluation time, cùng 5-minute window.
- **Đúng grain:** một service/row với khóa ghép duy nhất.
- **Đúng công thức:** rate-before-sum, ratio đúng population, p95 từ histogram buckets.
- **Đúng hiển thị:** units, thresholds, color, null/No traffic/No data.
- **Đúng điều tra:** variables và data links giữ service/environment/time.
- **Đúng quyền:** dashboard/datasource/tenant cho phép người xem truy cập.
- **Đúng vận hành:** Query Inspector cho thấy load hợp lý, dashboard có owner và quy trình thay đổi.

### Ghi nhớ

**Bảng RED không chỉ là bốn cột số liệu.** Nó là phép kết hợp những đại lượng có cùng đối tượng, môi trường và thời điểm. Hãy tính Requests/s từ counter bằng `rate`, tính 5xx ratio bằng tử/mẫu cùng quần thể, ước lượng p95 từ histogram với `le` và chỉ ghép theo **khóa service duy nhất** khi tất cả queries cùng grain. Trong Grafana, chọn Instant + Table cho snapshot, Join by field trước Organize fields, rồi mới cấu hình units, thresholds và links. **Đừng che thiếu telemetry bằng số 0**; luôn phân biệt traffic bằng 0 với không có metrics. Sau cùng, mở Explore để kiểm chứng giá trị, thử cả service bình thường lẫn lỗi, và để người trực có đường đi từ Table tới dữ liệu chi tiết trong cùng cửa sổ sự cố.
