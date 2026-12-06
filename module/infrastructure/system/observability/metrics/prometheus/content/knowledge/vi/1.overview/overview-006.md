# Khi nào Prometheus phù hợp và giới hạn đối với dữ liệu sự kiện hoặc thanh toán

## Mục tiêu bài học

Prometheus là hệ thống giám sát dựa trên **metrics dạng chuỗi thời gian**: thu thập các mẫu số theo thời điểm, lưu trong TSDB, truy vấn bằng PromQL và kích hoạt cảnh báo theo quy tắc. Với hệ thống thanh toán, Prometheus rất hữu ích để biết *hệ thống có đang hoạt động bình thường hay không*, nhưng không phải nguồn dữ liệu để xác minh *một giao dịch cụ thể đã được hạch toán chính xác hay chưa*.

Sau bài học, bạn có thể:

- Phân biệt metrics, sự kiện nghiệp vụ và sổ cái giao dịch; chọn nơi lưu dữ liệu cho từng yêu cầu.
- Xác định các tín hiệu Prometheus phù hợp cho API, hàng đợi, cổng thanh toán, tỷ lệ lỗi và độ trễ.
- Thiết kế nhãn, truy vấn PromQL và cảnh báo tránh sai lệch khi lưu lượng thấp hoặc khi mất dữ liệu.
- Giải thích giới hạn của scrape, TSDB, retention, tính chính xác số tiền và cardinality.
- Đề xuất kiến trúc kết hợp Prometheus, Grafana, tracing/logging và kho sự kiện hoặc cơ sở dữ liệu giao dịch.

## 1. Chọn đúng loại dữ liệu theo câu hỏi cần trả lời

Xét một dịch vụ xử lý yêu cầu thanh toán: khách hàng tạo yêu cầu, hệ thống gọi nhà cung cấp thanh toán, nhận kết quả, cập nhật trạng thái đơn hàng và phát sự kiện để đối soát. Ba nhóm dữ liệu dưới đây có mục đích khác nhau:

| Loại dữ liệu | Câu hỏi điển hình | Đơn vị dữ liệu và đặc tính | Nơi lưu phù hợp |
|---|---|---|---|
| **Metrics** | Tỷ lệ lỗi 5 phút gần đây là bao nhiêu? p95 độ trễ tăng chưa? Có bao nhiêu instance mất kết nối? | Counter, gauge, histogram; tổng hợp theo nhãn và thời gian, thường có thể mất chi tiết từng yêu cầu | Prometheus/TSDB cho giám sát và cảnh báo |
| **Sự kiện nghiệp vụ** | Yêu cầu thanh toán `pay_123` chuyển qua những trạng thái nào? Lần thử nào thất bại? | Bản ghi riêng từng sự kiện, có định danh, thời điểm, thứ tự hoặc quan hệ nhân quả | Event store, log/event stream bền vững, hệ thống audit |
| **Giao dịch và sổ cái** | Đã trừ tiền đúng một lần? Số dư và tổng đối soát có chính xác? | Dữ liệu có ràng buộc toàn vẹn, định danh và nghiệp vụ, yêu cầu giao dịch, khả năng kiểm toán | Cơ sở dữ liệu giao dịch, ledger, hệ thống đối soát |

**Nguyên tắc:** metrics chỉ cho biết *xu hướng và tình trạng vận hành*. Một đường biểu diễn “10 giao dịch thành công/giây” không chứng minh được chính xác 10 giao dịch nào đã thành công, ai đã trả tiền, hoặc tổng tiền đã ghi sổ đúng.

Prometheus là lựa chọn tốt khi các phép tính tổng hợp và cảnh báo được chấp nhận với ngữ nghĩa của **lấy mẫu**. Nếu yêu cầu là tra cứu, phục dựng hoặc đối soát **từng sự kiện**, cần một nguồn dữ liệu nghiệp vụ có độ bền và tính nhất quán phù hợp.

## 2. Khi nào nên dùng Prometheus?

### 2.1. Giám sát dịch vụ và hạ tầng

Các tín hiệu rất phù hợp với mô hình scrape và PromQL:

- **Availability:** instance còn được scrape không (metric `up`), số replica khả dụng, tỷ lệ HTTP 5xx.
- **Traffic:** số lần gọi API/giây, yêu cầu thanh toán/giây, lượng thông điệp vào/ra hàng đợi.
- **Errors:** lỗi từ đối tác, timeout, giới hạn tốc độ, lỗi retry; phải định nghĩa rõ lỗi thuộc *lần thử* hay *trạng thái cuối cùng*.
- **Latency:** phân bố thời gian xử lý qua histogram, tỷ lệ request vượt ngưỡng, p90/p95/p99 ước lượng.
- **Saturation:** CPU, bộ nhớ, kết nối đang mở, worker bận, backlog/lag của hàng đợi, số request đang xử lý.

Prometheus hỗ trợ so sánh những tín hiệu đó giữa service, môi trường, vùng triển khai, nhà cung cấp thanh toán; Grafana giúp trình bày dashboard và đối chiếu các biểu đồ theo cùng mốc thời gian.

### 2.2. Theo dõi sức khỏe luồng thanh toán

Ví dụ: ngân hàng A bắt đầu trả timeout. Service tăng counter cho từng lần thử thanh toán, histogram ghi thời gian phản hồi, gauge theo dõi yêu cầu đang xử lý. Prometheus scrape `/metrics` theo chu kỳ, sau đó PromQL tính tỷ lệ lỗi. Alerting rule có thể phát cảnh báo cho nhóm vận hành trước khi người dùng báo lỗi.

Phân biệt các thước đo:

- `payment_attempts_total`: **số lần thử** gọi bên thanh toán; retry tạo thêm một lần thử.
- `payment_finalized_total`: **số thanh toán có trạng thái kết thúc**, tăng một lần theo quy tắc nghiệp vụ. Cách chống trùng được đảm bảo trong hệ thống xử lý nghiệp vụ, không nhờ counter.
- `payment_processing_duration_seconds`: thời gian xử lý một lần thử hoặc một hành trình, phải đặt tên và tài liệu hóa điểm bắt đầu/kết thúc.
- `payment_inflight`: số yêu cầu đang xử lý, có thể tăng/giảm, dùng gauge.

Không thể dùng counter số lần thử để suy ra số giao dịch hoặc doanh thu: một thanh toán có thể retry nhiều lần, một số lần thử có kết quả chưa xác định, và có hoàn tiền hay hủy sau đó.

### 2.3. Luồng dữ liệu tham chiếu

~~~mermaid
flowchart TD
    U["Người dùng / hệ thống gọi API"] --> S["Payment service"]
    S --> P["Nhà cung cấp thanh toán"]
    S --> DB["CSDL giao dịch / ledger"]
    S --> E["Outbox / event stream / audit"]
    S --> M["Endpoint /metrics"]
    M -->|"Scrape định kỳ"| PROM["Prometheus TSDB"]
    PROM --> Q["PromQL / recording rules"]
    Q --> G["Grafana"]
    Q --> A["Alerting rules / Alertmanager"]
    S --> T["Logs / traces có kiểm soát truy cập"]
~~~

**Nhánh nghiệp vụ** (CSDL, ledger, outbox) phục vụ tra cứu giao dịch, phát sự kiện và đối soát. **Nhánh observability** phục vụ phát hiện sự cố, xem xu hướng và điều tra. Từ cảnh báo hoặc biểu đồ có thể dẫn người trực vận hành tới log/trace có quyền truy cập phù hợp, nhưng Prometheus không thay các kho dữ liệu nghiệp vụ.

## 3. Thiết kế metrics và nhãn cho hệ thống thanh toán

### 3.1. Chọn metric type theo ý nghĩa

| Nhu cầu | Metric type | Ví dụ và lưu ý |
|---|---|---|
| Đếm lần thử, lỗi, timeout | **Counter** | `payment_attempts_total{result="failed"}`; tăng dần trong vòng đời tiến trình, có thể reset khi restart |
| Số yêu cầu đang xử lý, độ sâu hàng đợi | **Gauge** | `payment_inflight`; giá trị tăng hoặc giảm |
| Độ trễ, kích thước payload | **Histogram** | `payment_processing_duration_seconds`; biểu diễn phân bố bằng các bucket, `_sum` và `_count` đối với classic histogram |
| Thời gian từ lần đồng bộ cuối | **Gauge** | `payment_reconciliation_last_success_timestamp_seconds`; cảnh báo dựa vào chênh lệch với `time()` |

Với thanh toán, nên dùng counter cho **số lượng** và histogram cho **thời gian**; không dùng floating-point time series làm nguồn sự thật về **số tiền**, đặc biệt khi cần tính đúng tới đơn vị nhỏ nhất của từng loại tiền.

### 3.2. Nhãn có tập giá trị hữu hạn

Một bộ nhãn ban đầu có thể gồm:

- `environment`: `prod`, `staging`.
- `region`: các vùng triển khai đã quy định.
- `provider`: các nhà cung cấp thanh toán đã cấu hình, ví dụ `bank_a`, `bank_b`.
- `method`: `card`, `transfer`, `wallet`.
- `result`: `succeeded`, `failed`, `timeout` — định nghĩa cố định và rõ nghĩa.

Không đặt các giá trị thay đổi theo **mỗi giao dịch hoặc người dùng** thành nhãn: `transaction_id`, `payment_id`, `order_id`, `user_id`, email, số điện thoại, token, message lỗi nguyên văn hoặc URL chứa tham số định danh. Những trường này tạo hàng loạt chuỗi thời gian, có thể lộ thông tin nhạy cảm và làm TSDB, truy vấn, remote write quá tải.

Một ví dụ định dạng exposition do ứng dụng xuất ra:

~~~text
# HELP payment_attempts_total Total provider payment attempts by outcome.
# TYPE payment_attempts_total counter
payment_attempts_total{provider="bank_a",method="card",result="succeeded"} 9410
payment_attempts_total{provider="bank_a",method="card",result="failed"} 280

# HELP payment_processing_duration_seconds Time spent on provider requests.
# TYPE payment_processing_duration_seconds histogram
payment_processing_duration_seconds_bucket{provider="bank_a",le="0.1"} 400
payment_processing_duration_seconds_bucket{provider="bank_a",le="0.5"} 900
payment_processing_duration_seconds_bucket{provider="bank_a",le="1"} 980
payment_processing_duration_seconds_bucket{provider="bank_a",le="+Inf"} 1000
payment_processing_duration_seconds_sum{provider="bank_a"} 260.5
payment_processing_duration_seconds_count{provider="bank_a"} 1000
~~~

Đây là **ảnh chụp mẫu** tại một thời điểm, không phải nhật ký sự kiện. Những counter và bucket tích lũy chỉ phản ánh số lượng đã được tiến trình ghi nhận đến thời điểm scrape. Tên metric, đơn vị, ranh giới đo và nhãn cần thống nhất giữa các instance.

### 3.3. Ước lượng cardinality trước khi triển khai

Số series xấp xỉ bằng **tích số lượng giá trị của các nhãn** cho mỗi metric, rồi nhân với số metric con của histogram:

- 4 phương thức × 5 provider × 3 kết quả × 3 vùng × 2 môi trường = **360 series** cho một counter với mọi tổ hợp thực sự tồn tại.
- Nếu histogram có cùng 360 tổ hợp và **10 bucket hữu hạn**, classic histogram sinh **11 chuỗi `_bucket`** (gồm `+Inf`) cộng `_sum` và `_count`: tối đa **4.680 series** cho histogram đó.
- Thêm `transaction_id` với hàng triệu giá trị sẽ làm số chuỗi tăng bùng nổ, kể cả khi mỗi chuỗi chỉ tồn tại ngắn.

Bộ nhãn thực tế của histogram có thể khác counter; phép tính trên là cách đánh giá tình huống xấu nhất có chủ đích. Theo dõi số active series, series churn, thời gian scrape và chi phí truy vấn; loại bỏ nhãn không cần thiết ngay tại instrumentation.

## 4. PromQL: truy vấn đúng điều đang đo

Giả sử các instance đều xuất `payment_attempts_total`. Prometheus gắn nhãn đích như `job` và `instance` khi scrape.

**Lưu lượng thử thanh toán theo nhà cung cấp** (ước lượng lần thử/giây trong cửa sổ 5 phút):

~~~promql
sum by (provider) (
  rate(payment_attempts_total[5m])
)
~~~

**Tỷ lệ lần thử thất bại theo nhà cung cấp:**

~~~promql
sum by (provider) (
  rate(payment_attempts_total{result="failed"}[5m])
)
/
clamp_min(
  sum by (provider) (rate(payment_attempts_total[5m])),
  1e-9
)
~~~

Đây là tỷ lệ **lần thử thất bại**, không phải tỷ lệ thất bại cuối cùng của giao dịch. Nếu có `result="timeout"`, cần quyết định timeout được tính là lỗi, trạng thái chưa rõ hay một nhóm riêng. Ngưỡng cảnh báo nên kèm điều kiện lưu lượng tối thiểu; giá trị 0 khi không có dữ liệu không đồng nghĩa “hệ thống khỏe”. Cũng cần giám sát tình trạng scrape bằng `up` và cảnh báo khi một metric quan trọng biến mất.

**Độ trễ p95 theo provider từ classic histogram:**

~~~promql
histogram_quantile(
  0.95,
  sum by (le, provider) (
    rate(payment_processing_duration_seconds_bucket[5m])
  )
)
~~~

Kết quả là **ước lượng** dựa trên các ranh giới bucket, không phải percentile chính xác của từng giao dịch. Chọn bucket sát SLO (ví dụ 0,1 s; 0,3 s; 0,5 s; 1 s; 2 s), duy trì bucket nhất quán giữa instance, và hiểu rằng các bucket quá thưa làm p95 thiếu chính xác. Với native histogram, cú pháp PromQL và cách tính khác; không trộn hai kiểu mà chưa kiểm tra việc xuất metric.

**Scrape thất bại và target biến mất:**

~~~promql
up{job="payment-api"} == 0
~~~

~~~promql
absent(up{job="payment-api"})
~~~

Truy vấn thứ nhất phát hiện target **đã tồn tại trong discovery nhưng scrape không thành công**; truy vấn thứ hai phát hiện **không có series `up`** khớp selector. `up == 1` chỉ chứng minh scrape thành công, không chứng minh thanh toán thành công.

**Với counter,** ưu tiên `rate()` hoặc `increase()` trên từng series **trước khi** `sum()` để xử lý reset counter đúng cách. Cửa sổ truy vấn phải đủ rộng so với chu kỳ scrape và lưu lượng thực tế; khi ít sự kiện, nên quan sát số lần thử trong khoảng dài hơn thay vì diễn giải một “tỷ lệ mỗi giây” dao động mạnh.

## 5. Scrape, discovery và rules phục vụ vận hành

Một cấu hình minh họa cho môi trường nội bộ nhỏ:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

rule_files:
  - payment-rules.yml

scrape_configs:
  - job_name: payment-api
    metrics_path: /metrics
    static_configs:
      - targets: ["payment-api.internal:9100"]
    relabel_configs:
      - target_label: service
        replacement: payment-api
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "payment_debug_.*"
        action: drop
~~~

Cổng `9100` chỉ là ví dụ: dùng đúng địa chỉ exporter/endpoint của ứng dụng thực. Trong Kubernetes hoặc môi trường động, dùng service discovery thích hợp thay cho `static_configs`, sau đó `relabel_configs` để chọn target hoặc chuẩn hóa nhãn đích. `metric_relabel_configs` được áp dụng sau scrape để quyết định mẫu nào được nhập vào TSDB; nó **không** thay việc kiểm soát dữ liệu được phơi bày từ `/metrics`. Bảo vệ endpoint metrics bằng mạng nội bộ và cơ chế truy cập tương ứng.

Ví dụ `payment-rules.yml` với điều kiện đủ lưu lượng:

~~~yaml
groups:
  - name: payments-observability
    interval: 30s
    rules:
      - record: job:payment_attempts:rate5m
        expr: sum by (job) (rate(payment_attempts_total[5m]))

      - alert: PaymentAttemptFailureRateHigh
        expr: |
          (
            (
              sum by (job) (
                increase(payment_attempts_total{result="failed"}[10m])
              )
              /
              clamp_min(
                sum by (job) (increase(payment_attempts_total[10m])),
                1
              )
            ) > 0.05
          )
          and on (job)
          (
            sum by (job) (increase(payment_attempts_total[10m])) > 100
          )
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Ty le lan thu thanh toan that bai vuot 5%"
          description: "Kiem tra provider, timeout, retry va log/trace lien quan."
~~~

Rule chỉ là điểm khởi đầu: hiệu chỉnh ngưỡng, cửa sổ, ngữ nghĩa `result` và mức lưu lượng với SLO thật. `for: 5m` yêu cầu điều kiện tiếp diễn đủ lâu trước khi cảnh báo được kích hoạt. Nếu phân tích riêng provider, cần nhóm **cùng bộ nhãn** ở cả tử số, mẫu số và điều kiện lưu lượng; tránh cộng lẫn lưu lượng của provider khỏe với provider lỗi.

Recording rule giúp giảm số phép tính lặp lại khi Grafana có nhiều dashboard. Alerting rule phát tín hiệu cho Alertmanager gửi thông báo, gom nhóm và hạn chế lặp; **không dùng tín hiệu alert làm lệnh tự động thu tiền, hoàn tiền hoặc cập nhật sổ cái**.

## 6. Những giới hạn cần hiểu trước khi chọn Prometheus

### 6.1. Scrape không bảo đảm lưu từng sự kiện

Prometheus thường **pull** trạng thái endpoint định kỳ, ví dụ mỗi 15 giây. Nếu 100 request xảy ra giữa hai lần scrape, counter có thể tăng 100 và Prometheus vẫn quan sát được độ chênh tổng hợp. Tuy nhiên nó không giữ 100 sự kiện riêng, không biết thứ tự và không truy vấn được ID của từng request.

Nếu tiến trình phát sinh sự kiện rồi crash trước khi counter được scrape, những tăng trưởng chỉ còn trong bộ nhớ tiến trình có thể không bao giờ được ghi nhận. `rate()` có thể xử lý reset counter quan sát được, nhưng không thể tái tạo dữ liệu chưa từng được scrape. Scrape timeout, target mất discovery, triển khai lại instance hoặc network partition cũng tạo khoảng trống quan sát.

Hệ quả: **không tính số thanh toán chính thức bằng cách cộng các chênh lệch counter Prometheus**. Tổng số giao dịch được hạch toán phải lấy từ dữ liệu nghiệp vụ nhất quán, có quy tắc chống trùng và cơ chế đối soát.

### 6.2. TSDB có chính sách lưu giữ, không phải ledger bất biến

Prometheus TSDB tối ưu cho mẫu time series, nén dữ liệu, truy vấn theo khoảng thời gian và retention được cấu hình. WAL giúp phục hồi trạng thái ghi trong những trường hợp phù hợp, nhưng không biến TSDB thành kho giao dịch có tính nguyên tử, ràng buộc nghiệp vụ và lịch sử kiểm toán bất biến.

Có thể bổ sung remote write hoặc hệ thống lưu trữ metrics dài hạn để mở rộng retention và quy mô, nhưng cơ chế này vẫn mang **ngữ nghĩa metrics**, không tạo bảo đảm exactly-once cho từng sự kiện thanh toán. Các bản Prometheus HA có thể trùng chuỗi dữ liệu giữa replica; cần thiết kế truy vấn/aggregation/dedup tương thích với kiến trúc lưu trữ.

### 6.3. Metrics không có đủ chiều để giải quyết tranh chấp

Một tranh chấp cần biết ai yêu cầu, tham chiếu bên cung cấp, từng trạng thái chuyển đổi, bằng chứng callback, kết quả chống trùng, bút toán, số tiền và loại tiền. Không nên đưa những định danh hoặc dữ liệu nhạy cảm đó vào labels để cố “tìm giao dịch bằng PromQL”.

Log và trace giúp điều tra kỹ thuật nhưng cũng không tự thay thế sổ cái. Nguồn dữ liệu nghiệp vụ phải có quy trình ghi, cập nhật, truy vết, phân quyền và chính sách lưu giữ riêng, đáp ứng yêu cầu kiểm toán và bảo mật.

### 6.4. Số tiền và số lượng có ngữ nghĩa khác nhau

Một counter `payment_attempts_total` hợp lý vì mỗi lần thử làm số đếm tăng thêm một. Giá trị tiền có các vấn đề:

- Nhiều loại tiền có đơn vị tối thiểu và tỷ giá khác nhau; cộng USD với VND là vô nghĩa.
- Hủy, hoàn tiền, điều chỉnh có thể mang dấu âm; không phù hợp nếu ép vào counter tăng đơn điệu.
- Số thực dấu phẩy động và phép tổng hợp metrics không phù hợp làm kết quả hạch toán chính xác.
- Một “thanh toán thành công” ở gateway chưa chắc là “đã quyết toán” trong ledger.

Có thể hiển thị **chỉ báo tham khảo** về giá trị giao dịch tổng hợp nếu chính sách cho phép và đã xác định rõ đơn vị, nguồn tính và độ trễ. Tính tiền chính thức từ ledger/CSDL bằng kiểu số chính xác (ví dụ decimal hoặc số nguyên đơn vị nhỏ nhất) và có khả năng đối chiếu từng bút toán.

### 6.5. Hiệu năng, cardinality và dữ liệu mất

Những nguy cơ phổ biến khi vận hành:

| Hiện tượng | Nguyên nhân hay gặp | Cách xử lý |
|---|---|---|
| RAM, CPU hoặc disk TSDB tăng nhanh | Quá nhiều active series, nhãn thay đổi liên tục, scrape quá dày | Giới hạn nhãn tại nguồn, bỏ chiều không cần, đo cardinality và series churn |
| Scrape timeout hoặc thiếu mẫu | Endpoint xử lý quá lâu, target quá tải, discovery sai, lỗi mạng | Theo dõi `up` và thời gian scrape; tối ưu exporter, target, timeout và đường mạng |
| Dashboard chi phí cao, truy vấn chậm | PromQL quét quá nhiều series hoặc thời gian quá dài | Recording rules cho chỉ số dùng thường xuyên, query filter hợp lý, điều chỉnh retention |
| Cảnh báo nhiễu khi ít giao dịch | Mẫu nhỏ, traffic thấp, cửa sổ ngắn | Cổng tối thiểu về số request, tăng cửa sổ, theo dõi error budget và tỷ lệ thực |
| Không thấy dữ liệu của một service | Target mất discovery hoặc metric đổi tên | Cảnh báo `absent()`/`up`, giám sát quy trình triển khai và hợp đồng metric |
| Khó tra một thanh toán | Đã tổng hợp mất định danh trong metrics | Truy vấn database/event store, sử dụng trace/log qua khóa tương quan có phân quyền |

## 7. Kiến trúc kết hợp khi hệ thống có sự kiện hoặc tiền

Một thiết kế thường phù hợp là:

1. **API và domain service** xác thực yêu cầu, áp dụng idempotency key, cập nhật giao dịch/ledger theo giao dịch cơ sở dữ liệu và quản lý trạng thái kết quả.
2. **Outbox hoặc event stream bền vững** chuyển các sự kiện đã được ghi hợp lệ sang dịch vụ khác, có cơ chế retry, xử lý trùng và đối soát. Khả năng thứ tự hoặc exactly-once phụ thuộc thiết kế cụ thể, không được tự suy từ việc có message broker.
3. **Logs và distributed traces** hỗ trợ lần theo quá trình xử lý từng request; chứa thông tin tương quan vừa đủ, che giấu dữ liệu nhạy cảm và áp dụng quyền truy cập.
4. **Prometheus** scrape counters, gauges, histograms đã tổng hợp để phát hiện suy giảm availability, traffic, error, latency, saturation; **Grafana** hiển thị biểu đồ và liên kết sang công cụ điều tra.
5. **Đối soát nghiệp vụ** tính lại từ nguồn giao dịch đáng tin cậy và dữ liệu đối tác, ghi sai lệch có thể kiểm toán; kết quả tổng hợp như `reconciliation_mismatch_count` có thể được xuất thành gauge để cảnh báo.

Ví dụ: Prometheus báo tỷ lệ timeout với `bank_a` tăng đột biến. Kỹ sư xem dashboard và trace để cô lập API gây lỗi. Nhóm thanh toán dùng dữ liệu nghiệp vụ để xác định danh sách yêu cầu cần truy vấn trạng thái hoặc đối soát với ngân hàng. Không lấy danh sách ấy bằng cách lọc nhãn từ Prometheus.

### Ma trận quyết định nhanh

| Nhu cầu | Prometheus có phù hợp? | Nguồn/giải pháp chính |
|---|---|---|
| Cảnh báo 5xx, timeout, CPU và độ trễ p95 tăng | **Có** | Metrics + PromQL + Alertmanager |
| Theo dõi số yêu cầu thử thanh toán/giây theo provider | **Có** | Counter có nhãn giới hạn, `rate()` |
| Theo dõi độ sâu hàng đợi hoặc độ trễ đồng bộ | **Có** | Gauge/histogram, cảnh báo freshness |
| Biết trạng thái của giao dịch `pay_123` ở từng bước | **Không** | DB giao dịch, event log, trace |
| Tính tổng số tiền phải quyết toán chính xác từng đồng | **Không** | Ledger, SQL/đối soát bằng kiểu số chính xác |
| Khôi phục mọi sự kiện trong giờ hệ thống mất mạng | **Không** | Event store hoặc hàng đợi bền vững với bảo đảm phù hợp |
| Điều tra nguyên nhân giao dịch chậm | **Kết hợp** | Prometheus phát hiện; logs, traces, DB tìm nguyên nhân |
| Lưu dashboard giám sát dài hạn cho capacity planning | **Có, với thiết kế lưu trữ** | Retention/remote write phù hợp, không suy diễn thành audit |

## 8. Thực hành phân tích tình huống

**Tình huống A — lỗi tăng nhưng tổng doanh thu vẫn bình thường.** Prometheus cho thấy `payment_attempts_total{result="failed"}` tăng ở provider A và p95 tăng. Một số request retry rồi thành công, nên số lần thử lỗi tăng nhưng số giao dịch cuối cùng thất bại có thể không tăng tương ứng. Hành động: kiểm tra tỷ lệ theo *attempt*, xác nhận tín hiệu *finalized*, đối chiếu log/trace, sau đó kiểm tra kết quả nghiệp vụ trong DB.

**Tình huống B — bảng số liệu ghi ít hơn thực tế.** Một instance xử lý thanh toán rồi restart trước khi scrape. Prometheus không thấy toàn bộ số tăng trên counter. Hành động: xác minh tiến trình restart và khoảng scrape; dùng DB/ledger tính lại số giao dịch chính thức, sau đó sửa hệ thống đo và tăng giám sát `up`. Không “bù tiền” từ phép ước lượng metrics.

**Tình huống C — thêm nhãn `order_id` để tìm lỗi nhanh hơn.** Sau triển khai, active series và dung lượng TSDB tăng mạnh. Hành động: bỏ nhãn động ở instrumentation, dùng log/trace để tra cứu theo ID có quyền truy cập, giữ metrics ở mức nhà cung cấp, loại kết quả, phương thức và vùng cần thiết. Nếu cần xem một yêu cầu cụ thể, chuyển từ dashboard qua liên kết điều tra, không tạo một series cho từng đơn.

**Tình huống D — muốn cảnh báo thanh toán bị treo.** Chỉ đếm `payment_inflight` chưa đủ: tiến trình restart có thể làm gauge về 0 dù giao dịch nghiệp vụ vẫn chờ. Hành động: có truy vấn định kỳ hoặc job đọc trạng thái từ DB và xuất **số lượng giao dịch pending quá ngưỡng** thành gauge; hệ thống nghiệp vụ vẫn quyết định xử lý từng giao dịch.

## 9. Checklist trước khi đưa vào sản xuất

- [ ] Mỗi metric có chủ sở hữu, đơn vị đo, định nghĩa thời điểm ghi nhận và phân biệt **attempt** với **giao dịch cuối cùng**.
- [ ] Labels có tập giá trị hữu hạn, không chứa ID giao dịch, PII, token hoặc lỗi nguyên văn; có ước lượng cardinality và ngân sách series.
- [ ] Endpoint metrics được kiểm soát truy cập; service discovery, relabeling, chu kỳ scrape và `up` được kiểm tra.
- [ ] Histogram có bucket phù hợp SLO; dashboard ghi rõ kết quả p95 là ước lượng.
- [ ] Alert có điều kiện lưu lượng, cửa sổ, `for` và kiểm soát **no data**, tránh hiểu scrape thành công là nghiệp vụ thành công.
- [ ] TSDB retention, dung lượng, backup/remote write (nếu dùng), HA và chi phí query đáp ứng mục tiêu giám sát đã định.
- [ ] Mọi quyết định về thu tiền, hoàn tiền, quyết toán, chống trùng, tra cứu và kiểm toán lấy dữ liệu từ hệ thống nghiệp vụ có bảo đảm tương ứng.
- [ ] Có đường điều tra từ Grafana/alert tới logs, traces và hệ thống giao dịch qua quyền truy cập được kiểm soát.

**Tiêu chí chọn:** nếu mất một số mẫu hoặc dữ liệu đã được tổng hợp mà vẫn có thể dùng kết quả để **quan sát và cảnh báo**, Prometheus thường phù hợp. Nếu thiếu một bản ghi có thể dẫn tới **đếm sai giao dịch, tính sai tiền hoặc không thể kiểm toán**, cần lưu bản ghi đó trong hệ thống sự kiện/giao dịch bền vững trước khi xuất metrics.
