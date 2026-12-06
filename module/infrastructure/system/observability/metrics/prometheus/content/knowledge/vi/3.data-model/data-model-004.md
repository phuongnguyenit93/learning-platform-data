# Thêm, bỏ hoặc đổi giá trị nhãn làm thay đổi danh tính chuỗi trong Prometheus

## 1. Mục tiêu bài học

Trong chương **Mô hình dữ liệu** của module `OBSERVABILITY_METRICS_PROMETHEUS`, quy tắc nền tảng cần ghi nhớ là:

> **Danh tính một time series trong Prometheus được xác định bằng tên metric và toàn bộ tập cặp nhãn (tên nhãn, giá trị nhãn).** Thêm một nhãn có giá trị khác rỗng, bỏ một nhãn có giá trị khác rỗng hoặc đổi bất kỳ giá trị nhãn nào đều tạo ra một danh tính chuỗi khác.

Quy tắc này chi phối toàn bộ vòng đời dữ liệu: dữ liệu được exporter phát ra, được scrape và relabel, được ghi vào TSDB, được tìm bằng PromQL, được tổng hợp cho Grafana và được đánh giá bằng recording/alerting rules. Nếu nhãn thay đổi ngoài dự kiến, dashboard có thể xuất hiện nhiều đường dữ liệu, truy vấn có thể thiếu kết quả, cảnh báo có thể mất ngữ cảnh và chi phí lưu trữ có thể tăng mạnh.

Sau bài này, người học cần:

1. So sánh hai mẫu metrics và kết luận chúng thuộc cùng một chuỗi hay hai chuỗi khác nhau.
2. Phân biệt thay đổi **giá trị mẫu/timestamp** với thay đổi **danh tính chuỗi**.
3. Hiểu hậu quả khi đổi nhãn ở tầng ứng dụng, discovery, target relabeling hoặc metric relabeling.
4. Phân tích sự gián đoạn trên biểu đồ, chuỗi cũ bị stale, churn và cardinality tăng.
5. Thiết kế nhãn ổn định, viết truy vấn PromQL và kiểm chứng thay đổi nhãn một cách có kiểm soát.

## 2. Định nghĩa chính xác về danh tính chuỗi

Một mẫu metrics theo định dạng văn bản thông dụng:

```text
http_requests_total{job="checkout",instance="api-1:8080",method="GET",code="200"} 125
```

Phân rã:

| Thành phần | Ví dụ | Có tham gia xác định danh tính chuỗi? |
| --- | --- | --- |
| Tên metric | `http_requests_total` | **Có** |
| Tên và giá trị nhãn | `job="checkout"`, `instance="api-1:8080"`, `method="GET"`, `code="200"` | **Có, toàn bộ tập nhãn** |
| Giá trị mẫu | `125` | **Không** |
| Timestamp của mẫu | Thời điểm Prometheus scrape hoặc timestamp hợp lệ do nguồn cung cấp | **Không** |
| Thứ tự trình bày các nhãn | `job` trước hay sau `instance` | **Không** |

Có thể diễn đạt ngắn gọn:

```text
series_identity = (metric_name, {label_name -> label_value})
sample          = (series_identity, timestamp, sample_value)
```

Tập nhãn về mặt logic **không có thứ tự**. Nếu tên metric và mọi cặp nhãn giống nhau, các giá trị liên tiếp tại những thời điểm khác nhau vẫn thuộc cùng một chuỗi. Ngược lại, chỉ cần một cặp nhãn khác là một chuỗi khác, cho dù giá trị mẫu trùng nhau.

Tên metric được Prometheus biểu diễn nội bộ bằng nhãn đặc biệt `__name__`. Vì vậy, đổi `http_requests_total` thành `http_server_requests_total` cũng tạo danh tính chuỗi mới. Không được nhầm tên metric với một nhãn nghiệp vụ có tên `name`.

Hai điểm dễ bỏ sót:

- Tên nhãn và giá trị nhãn được so khớp chính xác, có phân biệt chữ hoa/chữ thường: `env="prod"` khác `env="Prod"` và khác `environment="prod"`.
- Trong mô hình dữ liệu Prometheus, **nhãn có giá trị rỗng được xem tương đương với nhãn không tồn tại**. Ví dụ, xét riêng việc định danh, `{team=""}` và không có nhãn `team` là tương đương. Đây là ngoại lệ quan trọng khi phát biểu “thêm nhãn luôn tạo chuỗi mới”: chỉ thêm nhãn rỗng không tạo thêm danh tính.

## 3. Minh họa: sáu thao tác trên cùng một metric

Giả sử chuỗi ban đầu **A** là:

```text
http_requests_total{service="checkout",instance="api-1",method="GET",code="200"} 100
```

So sánh từng thao tác:

| Thao tác | Chuỗi sau thao tác (rút gọn) | Có phải danh tính mới? | Giải thích |
| --- | --- | --- | --- |
| Đổi giá trị mẫu `100 → 140` | Giữ nguyên các nhãn, giá trị `140` | **Không** | Vẫn là chuỗi A, chỉ có thêm mẫu tại thời điểm mới |
| Đảo thứ tự nhãn | `{code="200",method="GET",instance="api-1",service="checkout"}` | **Không** | Tập nhãn không thay đổi |
| **Thêm** `region="ap-southeast-1"` | A cộng thêm nhãn `region` | **Có: B** | Bộ nhãn đầy đủ của B khác A |
| **Bỏ** `method="GET"` | A không còn nhãn `method` | **Có: C** | Chuỗi C không có cùng tập nhãn với A |
| **Đổi giá trị** `code="200" → "500"` | A với `code="500"` | **Có: D** | Giá trị nhãn `code` là một phần của khóa định danh |
| **Đổi tên nhãn** `service → app`, giữ `"checkout"` | `{app="checkout",instance="api-1",method="GET",code="200"}` | **Có: E** | Tên nhãn cũng là thành phần định danh |

Lưu ý quan trọng: bảng trên so sánh các **khả năng thay đổi tập nhãn**, không khẳng định Prometheus tự biến series A thành B, C, D hay E. Trong TSDB, các tập nhãn khác nhau được quản lý dưới các danh tính khác nhau. Mẫu mới sẽ được ghi vào danh tính phù hợp; dữ liệu cũ không tự động được viết lại theo nhãn mới.

### Ví dụ có hai chuỗi tồn tại đồng thời

```text
http_requests_total{service="checkout",method="GET",code="200"} 830
http_requests_total{service="checkout",method="GET",code="500"} 21
```

Hai dòng biểu diễn hai chuỗi khác nhau **cùng tồn tại**, vì ứng dụng đang đo các nhóm response khác nhau. Điều này hoàn toàn bình thường: nhãn `code` cung cấp chiều phân tích tỷ lệ lỗi. Nếu xóa nhãn `code` trong khi giữ cùng tên metric và các nhãn khác, cả hai đầu vào có thể trở thành cùng một tập nhãn:

```text
http_requests_total{service="checkout",method="GET"} 830
http_requests_total{service="checkout",method="GET"} 21
```

Hai mẫu cùng danh tính tại cùng thời điểm scrape có thể va chạm hoặc không hợp lệ khi ingest; chúng **không tự động được Prometheus cộng thành 851**. Muốn tổng hợp theo method, hãy dùng PromQL `sum by (service, method) (...)` hoặc thay đổi cách phát metric tại nguồn để dữ liệu có ngữ nghĩa đúng.

## 4. Vì sao thay đổi nhãn có thể làm đồ thị bị ngắt?

Xét counter sau khi deploy, nhãn `version` đổi từ `v1` sang `v2`:

```text
T1: orders_total{service="checkout",version="v1"} 120
T2: orders_total{service="checkout",version="v1"} 135
--- deploy sang v2 ---
T3: orders_total{service="checkout",version="v2"} 4
T4: orders_total{service="checkout",version="v2"} 19
```

Theo khóa định danh, đây là **hai chuỗi**: `(orders_total, service=checkout, version=v1)` và `(orders_total, service=checkout, version=v2)`. Prometheus không coi việc đổi `version` là tiếp tục cùng một chuỗi với nhãn được “sửa lại” trên dữ liệu lịch sử.

```mermaid
flowchart LR
    A["T1, T2<br/>series A<br/>version=v1"] --> B["Deploy / thay nhãn"]
    B --> C["T3, T4<br/>series B<br/>version=v2"]
    B --> D["Series A không có mẫu mới<br/>trở thành stale"]
    C --> E["TSDB giữ dữ liệu lịch sử<br/>theo retention"]
    D --> E
```

Kết quả cần dự đoán:

1. Truy vấn tức thời với `{version="v1"}` sẽ không còn trả về chuỗi đang hoạt động sau khi Prometheus nhận biết series cũ đã biến mất; dữ liệu lịch sử của nó vẫn có thể được truy vấn trong thời gian retention.
2. `{version="v2"}` bắt đầu với chuỗi mới. Với counter, việc nhãn thay đổi **không nhất thiết là một counter reset của cùng series**; đó là một series mới, có lịch sử độc lập.
3. Trên Grafana, biểu đồ phân nhóm theo `version` có thể hiển thị hai đường đứt quãng hoặc hai tập dữ liệu ở các giai đoạn khác nhau.
4. `rate(orders_total[5m])` trên series mới chỉ có thể tính tốc độ hữu ích khi cửa sổ có đủ mẫu; ngay sau thay đổi có thể chưa có kết quả cho series mới.
5. Câu truy vấn đã cố định `version="v1"` có thể trở nên rỗng. Recording rule hoặc alert phụ thuộc selector cũ sẽ bị ảnh hưởng, dù ứng dụng vẫn hoạt động.

**Staleness không có nghĩa là xóa dữ liệu.** Khi một chuỗi ngừng xuất hiện trong scrape thành công, Prometheus sử dụng cơ chế đánh dấu series cũ là stale để tránh hiển thị dữ liệu cũ như dữ liệu hiện tại. Trong một số tình huống như scrape bị gián đoạn hoặc target biến mất, thời điểm nhận biết stale phụ thuộc vào cơ chế đánh giá và dữ liệu có sẵn; nếu không có marker, cơ chế *lookback* của truy vấn tức thời cũng giới hạn việc dùng mẫu cũ. Dữ liệu lịch sử vẫn lưu trong TSDB đến khi hết retention hoặc được xóa theo cơ chế quản trị khác.

### Phân biệt đổi nhãn với counter reset

```text
Trường hợp 1: cùng labels, giá trị counter 500 → 0 sau restart
             = cùng danh tính; rate() có cơ chế xử lý reset

Trường hợp 2: labels đổi instance="pod-a" → instance="pod-b"
             = danh tính mới; pod-a và pod-b là hai chuỗi khác nhau

Trường hợp 3: cùng lúc pod-a và pod-b đều chạy
             = hai chuỗi hợp lệ đồng thời, không thể suy luận là lỗi
```

Với rollout, autoscaling hoặc service discovery, số lượng instance thay đổi là điều bình thường. Điều phải kiểm soát là **nhãn nào có ý nghĩa vòng đời instance** và **nhãn nào phải ổn định ở mức service**.

## 5. Nhãn đến từ đâu trong pipeline thu thập?

Tập nhãn cuối cùng được lưu không chỉ phụ thuộc vào dòng do ứng dụng phát ra. Prometheus còn có thể gắn và biến đổi nhãn ở các bước khác nhau.

```mermaid
flowchart TD
    S["Service discovery / static_configs<br/>targets và metadata"] --> T["relabel_configs<br/>xác định target, nhãn target"]
    T --> U["Scrape HTTP /metrics<br/>ứng dụng hoặc exporter"]
    U --> V["Kết hợp nhãn metric với nhãn target<br/>job, instance, các nhãn tùy chỉnh"]
    V --> W["metric_relabel_configs<br/>lọc / chỉnh nhãn mẫu"]
    W --> X["TSDB<br/>tên metric + tập nhãn cuối cùng"]
    X --> Y["PromQL, rules, Grafana"]
```

| Nguồn hoặc giai đoạn | Ví dụ thay đổi | Tác động lên danh tính |
| --- | --- | --- |
| Instrumentation trong ứng dụng | Thêm nhãn `route` hoặc đổi `status` từ `200` thành `500` trên các phép đo khác nhau | Tạo/duy trì các chuỗi có bộ nhãn tương ứng |
| Exporter | Sau nâng cấp, metric đổi tên hoặc thay cấu trúc nhãn | Series mới xuất hiện, series cũ ngừng được phát |
| `static_configs.labels` | Chuyển `env="staging"` thành `env="prod"` | Các series scrape từ targets đó có bộ nhãn mới |
| Service discovery | Instance chuyển từ địa chỉ Pod cũ sang Pod mới | Nhãn `instance` hoặc nhãn tài nguyên có thể đổi, tạo series mới |
| `relabel_configs` | Thêm `team`, đổi `instance` hoặc `job` trước scrape | Các metric được lưu chịu tác động từ nhãn target cuối cùng |
| `metric_relabel_configs` | `labeldrop` nhãn, `replace` một giá trị, `drop` mẫu | Series được ingest có danh tính mới hoặc không được ingest |
| PromQL aggregation | `sum by (service) (...)` loại các nhãn khác trên **kết quả truy vấn** | **Không đổi** dữ liệu series thô đã lưu trong TSDB |

Chú ý rằng `metric_relabel_configs` không tác động lên các chuỗi tự sinh như `up`. Ngược lại, target relabeling ảnh hưởng đến nhãn của target và do đó có thể ảnh hưởng các chuỗi tự sinh theo target. Điều này quan trọng khi điều tra vì sao `up` vẫn xuất hiện trong khi một metric ứng dụng bị lọc mất.

Các nhãn bắt đầu bằng hai dấu gạch dưới, ví dụ `__address__`, `__scheme__` và nhãn metadata `__meta_*`, thường phục vụ xử lý discovery/relabeling. Nhãn nội bộ chưa được ánh xạ thành nhãn thông thường sẽ bị loại trong quá trình chuẩn bị target, vì vậy không thể mặc định dùng mọi `__meta_*` trong PromQL.

### Ví dụ 1 — Thêm một nhãn ổn định ở mức target

```yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["api-1:8080", "api-2:8080"]
        labels:
          service: checkout
          env: prod
          team: payment
```

Giả sử exporter phát:

```text
http_requests_total{method="GET",code="200"} 100
```

Sau scrape, một series điển hình có thể có:

```text
http_requests_total{job="checkout",instance="api-1:8080",service="checkout",env="prod",team="payment",method="GET",code="200"} 100
```

Nếu **lần đầu** thêm nhãn target `team="payment"` vào job đang chạy rồi nạp lại cấu hình, các series ứng dụng từ target đó với nhãn cũ sẽ có danh tính khác series với nhãn mới. Prometheus không bổ sung `team` vào các mẫu đã lưu trong quá khứ.

Nhờ nhãn ổn định này, người vận hành có thể lọc:

```promql
sum by (team) (rate(http_requests_total{job="checkout"}[5m]))
```

Tuy nhiên, truy vấn tổng hợp theo `team` chỉ nhất quán cho những phần lịch sử đã có nhãn `team`, trừ khi bạn xử lý rõ giai đoạn chuyển đổi.

### Ví dụ 2 — Đổi tên nhãn bằng target relabeling

```yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["api-1:8080"]
        labels:
          env: prod
          service: checkout
    relabel_configs:
      - source_labels: [env]
        target_label: environment
        action: replace
      - action: labeldrop
        regex: env
```

Sau relabeling, nhãn `env` trên target được đổi thành `environment`. Nếu job trước đó đã lưu metric dưới nhãn `env="prod"` thì series sau thay đổi này sẽ mang **danh tính mới**. Truy vấn `{env="prod"}` không còn khớp với các series mới; dashboard và alerts phải được cập nhật đồng bộ.

Không nên thay đổi các nhãn nền như `job`, `instance` hoặc `env` tùy tiện: nhiều recording rules, alerts và dashboards có thể phụ thuộc vào chúng. Việc thay tên nhãn cần kế hoạch migration, thời điểm áp dụng và kiểm tra các truy vấn liên quan.

### Ví dụ 3 — Bỏ nhãn bằng metric relabeling và nguy cơ va chạm

```yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["api-1:8080"]
    metric_relabel_configs:
      - action: labeldrop
        regex: "request_id|trace_id"
```

Nếu ứng dụng phát một series mới cho mỗi `request_id`, việc xóa nhãn trước ingest có thể giảm số tổ hợp nhãn **chỉ khi các mẫu còn lại không xung đột và vẫn giữ được ý nghĩa đo lường**. Nhưng nếu hàng trăm dòng metrics của cùng một scrape chỉ khác nhau ở `request_id` rồi đều bị bỏ nhãn, chúng có thể trùng toàn bộ danh tính sau relabeling. Prometheus không tự thực hiện phép `sum` cho các dòng trùng đó; có thể phát sinh lỗi ingest do mẫu trùng hoặc mâu thuẫn.

Vì thế, với số liệu như tổng request hay thời gian phản hồi, cách thiết kế đúng là **tổng hợp số đo ngay ở instrumentation** theo nhãn có cardinality hữu hạn (`route` chuẩn hóa, `method`, `code`), thay vì xuất metrics theo từng request rồi cố sửa bằng `labeldrop`.

## 6. Cùng danh tính trong một scrape và qua nhiều lần scrape

Cần phân biệt hai tình huống thường bị nhầm:

**Một danh tính, các mẫu ở nhiều thời điểm khác nhau:** đây là cách lưu trữ time series thông thường.

```text
t=10: http_requests_total{service="checkout",code="200"} 100
t=20: http_requests_total{service="checkout",code="200"} 130
t=30: http_requests_total{service="checkout",code="200"} 155
```

**Cùng danh tính sau relabeling nhưng nhiều dòng mẫu của cùng một thời điểm:** đây là rủi ro xung đột:

```text
# Trước khi bỏ nhãn route
http_requests_total{service="checkout",route="/pay"}    100
http_requests_total{service="checkout",route="/refund"}  40

# Sau khi bỏ route, cả hai đều có dạng:
http_requests_total{service="checkout"} 100
http_requests_total{service="checkout"} 40
```

Để tính tổng hai tuyến, nên truy vấn:

```promql
sum by (service) (http_requests_total{service="checkout"})
```

Đối với **counter**, khi muốn tính request/giây tổng của service, hãy áp dụng `rate` cho từng chuỗi **trước khi** `sum`:

```promql
sum by (service) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

Nếu cộng counter thô của nhiều instance trước rồi mới cố tính tốc độ, việc từng counter reset do restart có thể gây kết quả sai. Một câu truy vấn aggregation chuẩn sẽ **không xóa chuỗi gốc**; Prometheus chỉ tạo vector kết quả với tập nhãn được gom nhóm.

## 7. Cardinality và churn: chi phí của nhãn không ổn định

**Cardinality** là số chuỗi phân biệt tại một thời điểm hay trong một phạm vi khảo sát. **Churn** là tốc độ các chuỗi mới xuất hiện và chuỗi cũ ngừng được cập nhật. Hai khái niệm liên quan nhưng không đồng nhất:

- Một service có 200.000 series ổn định: cardinality cao, churn có thể thấp.
- Một service chỉ có 1.000 series hoạt động đồng thời nhưng đổi `session_id` mỗi phút: cardinality tức thời có thể thấp hơn, trong khi churn và số series lịch sử được tạo rất cao.

Giả sử một metric có 8 routes, 4 methods, 5 nhóm code và 20 instances. Nếu mọi tổ hợp có dữ liệu, giới hạn lý thuyết cho metric đó là:

```text
8 routes × 4 methods × 5 codes × 20 instances
= 3.200 time series
```

Nếu thêm nhãn `customer_id` với 50.000 giá trị độc lập, số tổ hợp tối đa có thể tăng tới `160.000.000` series. Con số là **giới hạn tổ hợp giả định**, không phải dự báo số series thực tế; chỉ các tổ hợp thực sự được tạo mới chiếm tài nguyên. Tuy nhiên, ví dụ cho thấy vì sao một nhãn có số giá trị cao là rủi ro lớn.

Với **classic histogram**, một tổ hợp nhãn nghiệp vụ còn được nhân lên thành các series `_bucket` theo `le`, kèm `_sum` và `_count`. Vì vậy, một nhãn biến thiên cao đặt trên histogram có thể tốn kém hơn nhiều so với một gauge đơn giản.

### Hậu quả vận hành

| Tầng | Tác động khi thêm/đổi nhãn liên tục | Biểu hiện thực tế |
| --- | --- | --- |
| Instrumentation/exporter | Phải duy trì nhiều bộ nhãn và nhiều mẫu hơn | Endpoint `/metrics` lớn dần, thời gian scrape tăng |
| Scrape và ingest | Tăng số mẫu mới cần xử lý, nhiều series mới | `scrape_samples_scraped` hoặc mẫu sau relabeling tăng |
| TSDB head/WAL | Cần quản lý series mới, chỉ mục, mẫu và metadata liên quan | Bộ nhớ, I/O và tốc độ ghi tăng |
| Lưu trữ dài hạn | Các danh tính cũ còn tồn tại trong lịch sử cho tới khi hết retention | Dung lượng lưu trữ tăng |
| PromQL/Grafana | Selectors phải quét nhiều series; biểu đồ có nhiều đường | Query chậm, timeout, legend khó đọc |
| Recording/alerting rules | Nhãn thay đổi, số nhóm kết quả thay đổi | Alert churn, cảnh báo tách thành nhiều instance, mất liên tục |

Điểm cần chú ý: **xóa nhãn trong scrape tương lai không lập tức xóa các series lịch sử đã có trong block TSDB**. Dữ liệu cũ vẫn nằm trong phạm vi retention; việc đổi nhãn cũng có thể tạo ra giai đoạn cùng tồn tại dữ liệu cũ và mới trong truy vấn khoảng thời gian dài.

### Nhãn nào nên dùng, nhãn nào nên tránh?

| Loại nhãn | Ví dụ | Đánh giá |
| --- | --- | --- |
| Danh tính service ổn định | `service="checkout"`, `env="prod"`, `cluster="east"` | Phù hợp; giúp tổng hợp và phân vùng |
| Chiều hữu hạn, phục vụ quyết định | `method="GET"`, `code="500"`, `route="/orders/{id}"` | Phù hợp khi số giá trị được kiểm soát |
| Danh tính instance | `instance="api-1:8080"`, `pod="checkout-abc"` | Hữu ích để phân tích replica; cần chấp nhận churn của vòng đời instance |
| Nhãn thay theo bản phát hành | `version="2026.12.1"`, `build_sha="..."` | Chỉ thêm khi cần quan sát bản phát hành; dự tính churn và số phiên bản tồn tại |
| Dữ liệu theo request/người dùng | `request_id`, `trace_id`, `session_id`, `user_id`, email | Tránh làm nhãn metric tổng hợp: cardinality cao và có thể lộ dữ liệu nhạy cảm |
| Đường dẫn động | `path="/orders/934205"` | Chuẩn hóa thành route template trước khi xuất metric |

Không có quy tắc “càng ít nhãn càng tốt” cho mọi bài toán. Nhãn phải giữ đủ chiều để điều tra sự cố, nhưng mỗi chiều cần có **lý do sử dụng, giới hạn giá trị và kế hoạch quản lý vòng đời**.

## 8. PromQL: cách nhận biết series cũ, mới và kết quả tổng hợp

Giả sử job `checkout` vừa đổi nhãn `env` từ `staging` sang `prod`. Các truy vấn sau giải quyết những câu hỏi khác nhau:

```promql
# Series hiện tại của job, không lọc theo môi trường
up{job="checkout"}

# Chỉ các target đang mang nhãn prod
up{job="checkout",env="prod"}

# Đếm số series up theo từng môi trường hiện tại
count by (env) (up{job="checkout"})

# Đếm lượng mẫu xuất hiện trong 30 phút cho series staging cũ
count_over_time(up{job="checkout",env="staging"}[30m])

# Đếm lượng mẫu xuất hiện trong 30 phút cho series prod mới
count_over_time(up{job="checkout",env="prod"}[30m])
```

Các dòng bên trên là **các truy vấn riêng**, không dán cả khối có chú thích vào ô Query. `count_over_time` trên range vector vẫn có thể thấy mẫu lịch sử của một series đã ngừng xuất hiện trong truy vấn tức thời, miễn dữ liệu còn trong khoảng thời gian được hỏi và chưa hết retention.

Trường hợp khác: nếu một team đổi tên nhãn từ `env` sang `environment` thì cả selector và aggregation phụ thuộc nhãn cũ đều bị ảnh hưởng:

```promql
# Cũ: chỉ khớp các mẫu có env="prod"
up{job="checkout",env="prod"}

# Mới: chỉ khớp các mẫu có environment="prod"
up{job="checkout",environment="prod"}

# Khi chuyển đổi, xem series theo cả hai nhãn
count by (env, environment) (up{job="checkout"})
```

Chú ý: selector `{env=""}` trong PromQL có thể khớp cả series **không có nhãn `env`**, do giá trị rỗng tương đương thiếu nhãn. Không dùng `env=""` như bằng chứng chắc chắn rằng exporter đã cố ý gửi chuỗi rỗng. Để lọc những giá trị **không rỗng**, có thể dùng matcher `env!=""`.

### Tổng hợp xuyên qua nhãn đổi liên tục

Giả sử `version` chỉ phục vụ chẩn đoán deployment và bạn cần tổng request rate ở cấp service:

```promql
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
)
```

Biểu thức trên gom các series theo `service` và bỏ `version` ở kết quả, nhưng **chỉ tổng hợp những series mà hàm `rate` có đủ mẫu trong cửa sổ**. Việc thay nhãn vẫn tạo ra series mới trong TSDB; aggregation không nối lại lịch sử thành một series gốc và không bảo đảm hoàn toàn không có khoảng trống ở ranh giới rollout.

Nếu phải so sánh phiên bản:

```promql
sum by (service, version) (
  rate(http_requests_total{job="checkout"}[5m])
)
```

Khi biểu đồ chia theo `version`, hai tập nhãn được giữ lại và hai đường riêng biệt là **hành vi mong đợi**, không phải lỗi PromQL.

## 9. Lab tự kiểm chứng: đổi một nhãn, thấy hai danh tính

Lab dùng chính metric `up` của Prometheus. Không cần viết exporter riêng. Bạn cần một Prometheus có thể tự scrape và có quyền chỉnh/reload cấu hình. Nếu dùng container, phải sửa target `localhost:9090` cho đúng địa chỉ Prometheus nhìn thấy từ mạng bên trong container.

### Bước 1 — Bắt đầu với nhãn `env="lab"`

Tạo một cấu hình Prometheus tối thiểu, ví dụ `prometheus.yml`:

```yaml
global:
  scrape_interval: 10s
  evaluation_interval: 10s

scrape_configs:
  - job_name: identity-lab
    static_configs:
      - targets: ["localhost:9090"]
        labels:
          service: prometheus
          env: lab
```

Khởi động hoặc nạp cấu hình này vào Prometheus đang chạy. Đảm bảo không trùng job đã có và truy cập `/targets` để thấy `identity-lab` là `UP`. Sau ít nhất vài chu kỳ scrape, chạy từng truy vấn:

```promql
up{job="identity-lab"}
up{job="identity-lab",env="lab"}
count by (service, env) (up{job="identity-lab"})
```

Kỳ vọng: ít nhất một series có `service="prometheus"` và `env="lab"`, giá trị `up = 1` nếu scrape thành công.

### Bước 2 — Chỉ đổi một giá trị nhãn

Giữ nguyên tên metric tự sinh `up`, `job_name`, target và mọi nhãn khác; chỉ sửa:

```yaml
labels:
  service: prometheus
  env: staging
```

Xác minh cú pháp bằng `promtool check config prometheus.yml` nếu có `promtool`. Reload cấu hình qua tín hiệu `SIGHUP` tới tiến trình Prometheus, hoặc gửi HTTP `POST /-/reload` **nếu server đã được khởi động với `--web.enable-lifecycle`**. Không cần xóa TSDB; việc xóa dữ liệu sẽ làm mất bằng chứng về series cũ.

Sau vài lần scrape, kiểm tra:

```promql
up{job="identity-lab",env="staging"}
up{job="identity-lab",env="lab"}
count_over_time(up{job="identity-lab",env="lab"}[15m])
count_over_time(up{job="identity-lab",env="staging"}[15m])
```

Kết quả mong đợi:

- Series hiện tại mang `env="staging"` sẽ hiện ra với `up = 1` khi target thành công.
- Series cũ `env="lab"` sẽ không còn được cập nhật và không còn xuất hiện như series hiện hành sau khi được đánh dấu stale.
- Trong cửa sổ đủ rộng (ví dụ `[15m]` và thực hiện ngay sau thay đổi), `count_over_time` vẫn có thể thấy mẫu cũ của `env="lab"`, chứng minh Prometheus **không đổi nhãn lịch sử**.
- Thêm nhãn `team="platform"` sẽ tạo một danh tính khác nữa; bỏ nhãn `env` sẽ tạo danh tính tương ứng với tập nhãn không có `env`.

Nếu chuỗi cũ không xuất hiện trong `[15m]`, hãy kiểm tra có thực sự scrape trước khi đổi, chọn khung thời gian đúng và bảo đảm dữ liệu chưa bị xóa hoặc hết retention. Nếu `up = 0`, cần sửa đường kết nối tới target trước khi kết luận về danh tính.

### Bước 3 — Phân biệt danh tính và giá trị

Trong lab, stop/restart target làm giá trị `up` chuyển từ 1 sang 0 rồi về 1 **mà không đổi nhãn**: đó vẫn là cùng danh tính `up{...}`. Trong khi đổi `env` từ `lab` sang `staging` làm danh tính đổi ngay cả khi giá trị `up` ở cả hai giai đoạn đều bằng 1.

Ghi kết quả theo bảng:

| Thời điểm | Tên metric | `job` | `instance` | `env` | Giá trị `up` | Danh tính |
| --- | --- | --- | --- | --- | --- | --- |
| Trước đổi nhãn | `up` | `identity-lab` | `localhost:9090` | `lab` | `1` | A |
| Sau đổi nhãn | `up` | `identity-lab` | `localhost:9090` | `staging` | `1` | B |
| Khi target của B tạm lỗi | `up` | `identity-lab` | `localhost:9090` | `staging` | `0` | **Vẫn B** |

Nhãn `instance` trong bảng giả định Prometheus chạy trực tiếp và tự scrape bằng `localhost:9090` như cấu hình ví dụ. Nếu chạy trong container hoặc đổi target, giá trị `instance` thực tế sẽ khác; **hãy ghi lại giá trị thực**, không áp dụng máy móc.

## 10. Kế hoạch thay đổi nhãn an toàn trong môi trường vận hành

Các thay đổi nhãn phải được đối xử như một thay đổi schema đối với truy vấn và quy tắc giám sát. Quy trình thực dụng gồm:

1. **Kiểm kê nơi sử dụng nhãn:** rà soát Grafana panels/variables, PromQL trong recording rules, alerting rules, script API và downstream remote write. Xác định nhãn nào là khóa nhóm hay selector.
2. **Ước lượng cardinality:** liệt kê các giá trị mới dự kiến; đặc biệt tính tác động lên histogram và số instance. Tránh nhãn có dữ liệu theo request hoặc ID có thể tăng vô hạn.
3. **Xác định phạm vi:** thay đổi chỉ một job, một service, một phiên bản exporter hay toàn cluster? Có target cũ và mới chạy song song không?
4. **Lập kế hoạch chuyển đổi:** hỗ trợ cả selector cũ và mới khi cần; cập nhật recording rules, dashboards và alerts theo thứ tự thích hợp. Với rule/alert quan trọng, kiểm tra điều kiện “No data” khi thay nhãn.
5. **Thử ở staging:** so sánh một target trước/sau thay đổi; kiểm tra `/targets`, labels thực tế, tổng series, scrape duration và queries trọng yếu.
6. **Theo dõi sau triển khai:** xác nhận không có duplicate series, lỗi ingest, target down hoặc tăng đột ngột head series; theo dõi cho tới khi dữ liệu cũ vượt khỏi cửa sổ truy vấn quan trọng.
7. **Kế hoạch quay lui:** khôi phục cấu hình nhãn đã kiểm thử khi cần. Lưu ý quay lui có thể lại tạo giai đoạn chuyển danh tính và không tự xóa series trung gian.

Nếu có nhu cầu đổi tên nhãn lâu dài, đôi khi có thể tổ chức chuyển đổi dashboard/recording rules theo nhãn đã được tổng hợp ổn định ở mức service. Tuy nhiên, cần kiểm tra tập nhãn, ngữ nghĩa counter và khoảng dữ liệu trước khi dùng một aggregation để che đi khác biệt của instrumentation.

### Checklist kiểm tra nhanh

| Câu hỏi | Câu trả lời mong muốn |
| --- | --- |
| Tên metric có đổi không? | Nếu có, đây là danh tính mới dù mọi nhãn giữ nguyên |
| Có thêm/bớt/đổi tên/đổi giá trị nhãn không rỗng? | Nếu có, danh tính của các series liên quan thay đổi |
| Giá trị số hoặc timestamp đổi nhưng labels giữ nguyên? | Vẫn là cùng danh tính series |
| Có nhiều dòng cùng danh tính sau relabeling? | Xem nguy cơ duplicate/conflicting samples, không kỳ vọng cộng tự động |
| PromQL/Grafana/alerts có phụ thuộc nhãn này? | Cập nhật và thử nghiệm trước rollout |
| Nhãn mới có thay theo request, user hoặc Pod? | Ước lượng cardinality và churn; tránh giá trị không giới hạn |
| Truy vấn tức thời không còn thấy series cũ? | Kiểm tra staleness và truy vấn range trên dữ liệu lịch sử |
| Muốn gộp các series theo service? | Dùng aggregation trong PromQL với ngữ nghĩa và thứ tự hàm đúng |

## 11. Tự kiểm tra hiểu biết

**Tình huống A.** Hai mẫu sau có cùng danh tính không?

```text
cpu_usage_ratio{service="api",node="n1"} 0.55
cpu_usage_ratio{node="n1",service="api"} 0.72
```

**Đáp án:** Có. Tên metric và tập nhãn giống nhau, thứ tự nhãn và giá trị mẫu khác không tạo series mới. Nếu hai mẫu mang cùng timestamp với giá trị khác nhau, đó lại là vấn đề xung đột mẫu, không phải danh tính mới.

**Tình huống B.** Sau deployment, `http_requests_total{version="v1"}` không còn trả về dữ liệu ở truy vấn tức thời; `http_requests_total{version="v2"}` xuất hiện. Prometheus đã sửa nhãn dữ liệu cũ?

**Đáp án:** Không. Hai version là hai danh tính. Dữ liệu v1 còn có thể truy vấn theo khoảng thời gian và retention; v2 chỉ tích lũy mẫu mới.

**Tình huống C.** Một exporter phát hai histogram bucket chỉ khác `route`. Có thể dùng `metric_relabel_configs` để xóa `route` và kỳ vọng Prometheus cộng các bucket tự động?

**Đáp án:** Không. Hai series có thể trùng danh tính sau xóa nhãn, gây lỗi mẫu. Cách phù hợp là giữ nhãn cần thiết và dùng `sum by (le, ...) (rate(..._bucket[5m]))` trong PromQL để tổng hợp đúng các histogram classic, hoặc sửa cách instrument ở nguồn.

**Tình huống D.** Một counter cùng tên metric, cùng toàn bộ nhãn, đi từ 500 về 0 sau restart. Có phải series mới?

**Đáp án:** Không, danh tính không đổi; đây có thể là counter reset. Dùng `rate`/`increase` để tính sự gia tăng theo khoảng thời gian, thay vì lấy chênh lệch thô.

**Tình huống E.** Series có `env=""` và series không có `env` có chắc khác danh tính không?

**Đáp án:** Không. Trong mô hình Prometheus, nhãn rỗng được coi tương đương nhãn vắng mặt. Đây là ngoại lệ khi nhận định thêm một cặp nhãn tạo danh tính mới.

Quy tắc cốt lõi để mang sang các phần scrape, discovery/relabeling, PromQL, recording/alerting rules, Grafana và tối ưu TSDB là: **thay đổi bộ nhãn chính là thay đổi khóa định danh của dữ liệu time series**. Chỉ nên thực hiện khi đã hiểu tác động lên dữ liệu hiện tại, dữ liệu lịch sử, truy vấn và chi phí vận hành.
