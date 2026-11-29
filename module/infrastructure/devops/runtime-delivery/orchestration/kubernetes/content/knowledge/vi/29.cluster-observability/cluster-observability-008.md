# Thiết kế dashboard cùng cảnh báo dựa trên tác động tới dịch vụ

> **Chương:** Quan sát hệ thống
>
> **Phạm vi:** Kubernetes và vận hành workload trên cluster. Bài học áp dụng cơ chế trạng thái mong muốn của Kubernetes để nối tín hiệu từ Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC và autoscaling với mức ảnh hưởng mà người sử dụng dịch vụ thực sự gặp phải.

## 1. Bắt đầu từ câu hỏi: Người dùng có đang gặp sự cố không?

Một cluster có thể hiển thị nhiều Pod ở trạng thái Running nhưng người dùng vẫn không thanh toán được. Ngược lại, một Pod khởi động lại trong khi Deployment còn đủ replica khỏe mạnh có thể chưa gây ảnh hưởng đáng kể. Vì vậy, dashboard vận hành cần trả lời theo thứ tự:

1. **Dịch vụ đang đáp ứng kỳ vọng của người dùng đến đâu?** Có lỗi, chậm hoặc không truy cập được hay không?
2. **Tác động rộng và kéo dài thế nào?** Ảnh hưởng route, nhóm khách hàng, vùng hay toàn dịch vụ; bắt đầu khi nào?
3. **Thành phần nào có khả năng gây ra tác động?** Ingress, Service, EndpointSlice, Pod, dependency, node, volume hoặc thay đổi vừa triển khai?
4. **Người trực vận hành cần làm gì tiếp?** Mở runbook, kiểm tra rollout, giảm tải, rollback theo quy trình hay chuyển đúng đội phụ trách?

Ví dụ luồng checkout:

~~~mermaid
flowchart LR
    U["Người dùng"] --> I["Ingress / Gateway"]
    I --> S["Service checkout-api"]
    S --> P["Các Pod checkout-api"]
    P --> D[("Database")]
    I -. "HTTP lỗi, độ trễ" .-> O["SLI phía người dùng"]
    P -. "CPU, restart, readiness" .-> K["Tín hiệu Kubernetes"]
    D -. "Timeout, lỗi truy vấn" .-> K
    O --> A["Dashboard và cảnh báo"]
    K --> A
~~~

**Nguyên tắc:** cảnh báo gọi người trực nên gắn với rủi ro vi phạm chất lượng dịch vụ; tín hiệu kỹ thuật giúp khoanh vùng nguyên nhân và có thể tạo cảnh báo mức thấp hơn khi cần.

## 2. Chuyển kỳ vọng dịch vụ thành SLI, SLO và error budget

**SLI (Service Level Indicator)** là phép đo chất lượng đang đạt được. **SLO (Service Level Objective)** là mục tiêu cho phép đo đó trong một cửa sổ thời gian. **Error budget** là lượng sai lệch được phép trước khi vi phạm SLO.

Giả sử dịch vụ **checkout-api** chạy trong namespace **shop**. Một thiết kế ban đầu:

| Hành trình / mục tiêu | SLI và phạm vi | SLO minh họa trong 30 ngày | Nguồn tín hiệu |
| --- | --- | --- | --- |
| Gửi yêu cầu checkout | Tỷ lệ yêu cầu **không gặp lỗi phía dịch vụ** trên tổng yêu cầu đủ điều kiện | Ít nhất **99,9%** | HTTP tại Ingress/Gateway; có thể đối chiếu với metric ứng dụng |
| Phản hồi checkout nhanh | Tỷ lệ phản hồi thành công **không quá 1 giây** trên số phản hồi thành công | Ít nhất **99%** | Histogram latency từ Gateway hoặc ứng dụng |
| Người dùng truy cập được dịch vụ | Probe từ bên ngoài trả về phản hồi hợp lệ | Theo mục tiêu riêng cho synthetic check | Blackbox/synthetic monitoring |
| Xử lý thanh toán thành công | Tỷ lệ giao dịch nghiệp vụ hoàn tất với các đầu vào hợp lệ | Mục tiêu do sản phẩm và vận hành thống nhất | Metric sự kiện nghiệp vụ, tránh dữ liệu nhạy cảm |

SLO phải được thống nhất với nhóm sản phẩm và người chịu trách nhiệm dịch vụ. Không tự mặc định mọi lỗi 4xx đều là sự cố máy chủ: yêu cầu sai từ client thường không được tính là lỗi khả dụng, nhưng mức tăng bất thường của 401, 429 hoặc tỷ lệ checkout thất bại vẫn có thể là vấn đề người dùng cần theo dõi riêng.

**Định nghĩa mẫu cho availability theo yêu cầu:**

- **Eligible request:** yêu cầu đến route chuẩn hóa **/checkout**, bao gồm các phản hồi HTTP thông thường; loại khỏi phạm vi các route health/readiness, scrape metrics và tác vụ kiểm tra nội bộ.
- **Bad request:** eligible request có HTTP 5xx do Gateway hoặc ứng dụng trả về. Điều chỉnh định nghĩa nếu 429, timeout hoặc lỗi nghiệp vụ phải được xem là thất bại theo hợp đồng dịch vụ.
- **SLI:** 1 − (số bad request / số eligible request).
- **SLO:** SLI ≥ 0,999 trong cửa sổ trượt 30 ngày.
- **Error budget theo số yêu cầu:** số eligible request × (1 − 0,999).

Ví dụ, 30 ngày có **3.000.000** yêu cầu đủ điều kiện thì ngân sách là **3.000** yêu cầu lỗi. Không quy đổi ngân sách dựa trên số yêu cầu thành số phút downtime nếu lưu lượng thay đổi theo thời gian. Con số **43,2 phút** chỉ là quy đổi của SLO thời gian 99,9% trong 30 ngày, với một định nghĩa SLI dựa trên thời gian khác.

### Chọn nơi đo phù hợp

Nếu chỉ đo trong container ứng dụng, một lỗi 502 do Gateway không tìm được endpoint khỏe mạnh có thể không xuất hiện trong metric của ứng dụng. Ưu tiên tín hiệu ở ranh giới mà người dùng thực sự đi qua: Gateway/Ingress/Service Mesh hoặc synthetic probe. Dùng metric bên trong ứng dụng để giải thích nguyên nhân.

Đảm bảo các metric HTTP có nhãn nhất quán như **cluster**, **environment**, **namespace**, **service**, **route**, **status**. Route nên là mẫu cố định như **/orders/{id}** hoặc **/checkout**, không gắn trực tiếp ID người dùng, token, URL chứa tham số hay giá trị có độ phân mảnh cao. Tên metric và nhãn ở các ví dụ bên dưới là quy ước minh họa; cần điều chỉnh theo exporter đang triển khai.

## 3. Thiết kế các tầng dashboard

Dashboard hữu dụng có lộ trình từ triệu chứng đến hành động, không đơn thuần xếp nhiều biểu đồ hạ tầng. Đề xuất ba tầng:

| Tầng | Đối tượng, câu hỏi | Biểu đồ và ngữ cảnh chính |
| --- | --- | --- |
| **Tổng quan dịch vụ** | On-call, chủ dịch vụ: người dùng có bị ảnh hưởng? | SLO 30 ngày, error budget, error rate, lượng request, độ trễ p95/p99, synthetic probe, sự cố đang mở, thời điểm deploy |
| **Đi sâu theo workload** | Người xử lý sự cố: vấn đề nằm ở đâu? | Lỗi và latency theo route, phiên bản, zone; Deployment available/desired replicas, readiness, HPA current/desired, CPU/memory, restart/OOMKilled |
| **Phụ thuộc và hạ tầng** | SRE/platform: điều gì gây ra triệu chứng? | DNS, kết nối mạng, độ trễ database/queue, node pressure, scheduling, PVC/storage latency, events, logs và trace được liên kết |

### Bố cục đề xuất cho dashboard tổng quan

1. **Thanh thông tin:** cluster, environment, namespace, service, owner/on-call, link runbook, dashboard phiên bản, bộ lọc thời gian.
2. **Dòng đầu — tác động:** SLO hiện tại so với mục tiêu, error budget đã sử dụng, HTTP 5xx, tỷ lệ checkout thành công, trạng thái probe từ bên ngoài.
3. **Dòng thứ hai — bối cảnh:** throughput (request/giây), latency p50/p95/p99, phân bố status code, route hoặc khu vực chịu ảnh hưởng.
4. **Dòng thứ ba — thay đổi:** đánh dấu mốc rollout, thay đổi cấu hình, scaling event và thời điểm xuất hiện lỗi.
5. **Dòng cuối — điều tra:** Deployment/Pod health, saturation, lỗi dependency, link đến log/trace và sự kiện Kubernetes.

Vẽ tỷ lệ phần trăm trên trục có đơn vị rõ ràng, thời gian theo UTC hoặc timezone thống nhất; đặt cạnh error rate luôn có **lưu lượng request** để tránh hiểu nhầm khi mẫu quá ít. Với tỷ lệ latency và availability, phải thể hiện trạng thái **No data** riêng, không tự xem đó là 0% lỗi hoặc 100% khỏe mạnh.

Các bộ lọc nên cho phép chuyển từ **toàn dịch vụ → route → phiên bản/zone → workload**. Khi gộp nhiều route hoặc vùng, hãy cộng **tử số và mẫu số** trước khi tính tỷ lệ, không lấy trung bình cộng của các tỷ lệ có lưu lượng khác nhau.

## 4. Các truy vấn PromQL phục vụ dashboard

Giả định Prometheus thu thập bộ đếm **http_requests_total** với nhãn **namespace**, **service**, **route**, **status** và histogram **http_request_duration_seconds_bucket**. Trong hệ thống thực, metric ở Ingress, OpenTelemetry Collector hoặc ứng dụng có thể có tên/nhãn khác. Các truy vấn áp dụng cho route checkout của dịch vụ đã nêu.

**Lưu lượng request mỗi giây:**

~~~promql
sum(
  rate(http_requests_total{
    namespace="shop",service="checkout-api",route="/checkout"
  }[5m])
)
~~~

**Tỷ lệ lỗi HTTP 5xx trong 5 phút:**

~~~promql
sum(
  rate(http_requests_total{
    namespace="shop",service="checkout-api",
    route="/checkout",status=~"5.."
  }[5m])
)
/
sum(
  rate(http_requests_total{
    namespace="shop",service="checkout-api",route="/checkout"
  }[5m])
)
~~~

Kết quả là tỷ lệ **0 đến 1**; dashboard định dạng phần trăm. Khi mẫu số bằng 0 hoặc metric mất, phải biểu diễn **không đủ dữ liệu**, đồng thời có probe hoặc cảnh báo về khả năng thu thập dữ liệu. Tránh mặc định thay mẫu số bằng 1 rồi kết luận dịch vụ khỏe.

**p95 độ trễ phản hồi thành công:**

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      namespace="shop",service="checkout-api",
      route="/checkout",status=~"2..|3.."
    }[5m])
  )
)
~~~

**Tỷ lệ phản hồi thành công trong một giây**, khi ứng dụng cấu hình histogram có bucket **le="1"**:

~~~promql
sum(
  rate(http_request_duration_seconds_bucket{
    namespace="shop",service="checkout-api",
    route="/checkout",status=~"2..|3..",le="1"
  }[5m])
)
/
sum(
  rate(http_request_duration_seconds_count{
    namespace="shop",service="checkout-api",
    route="/checkout",status=~"2..|3.."
  }[5m])
)
~~~

Histogram p95 giúp quan sát xu hướng, còn tỷ lệ request đáp ứng ngưỡng 1 giây khớp trực tiếp với **SLI latency** đã chọn. Bucket 1 giây phải tồn tại trong cấu hình histogram; nếu không, cần điều chỉnh bucket hoặc công cụ đo.

**Tỷ lệ replica sẵn sàng so với mong muốn:**

~~~promql
kube_deployment_status_replicas_available{
  namespace="shop",deployment="checkout-api"
}
/
kube_deployment_spec_replicas{
  namespace="shop",deployment="checkout-api"
}
~~~

**Số lần container restart trong 15 phút:**

~~~promql
sum(
  increase(kube_pod_container_status_restarts_total{
    namespace="shop",container="checkout-api"
  }[15m])
)
~~~

Hai truy vấn Kubernetes thường lấy từ **kube-state-metrics**. Chúng là tín hiệu chẩn đoán; replica thiếu hoặc restart tăng chưa đủ chứng minh có gián đoạn người dùng. Với workload có mong muốn 0 replica, tỷ lệ replica cần xử lý riêng.

### Liên kết số liệu với hành động

| Điều thấy trên dashboard | Câu hỏi điều tra kế tiếp | Nguồn đối chiếu |
| --- | --- | --- |
| 5xx tăng, latency tăng sau rollout | Phiên bản nào bị ảnh hưởng? Readiness có thất bại? | Deployment revision, rollout history, Pod logs, trace |
| Probe bên ngoài lỗi nhưng HTTP metric ứng dụng bình thường | Gateway có route đến endpoint khỏe mạnh? DNS/TLS có lỗi? | Ingress/Gateway, Service, EndpointSlice, NetworkPolicy, DNS |
| p95 tăng, HPA đạt max replicas | CPU throttling, queue hoặc dependency nào đang bão hòa? | HPA metrics, Pod CPU, queue depth, DB connection pool |
| Pod Pending, replicas khả dụng giảm | Scheduler không đặt được Pod vì requests, taint, quota hay PVC? | Pod events, node capacity, scheduler, StorageClass/PVC |
| Retry tăng, request thành công giảm nhưng 5xx không tăng | Luồng nghiệp vụ hoặc dependency có trả về lỗi đã được xử lý thành HTTP 200? | Business SLI, dependency span, app logs |

## 5. Thiết kế cảnh báo theo tốc độ tiêu thụ error budget

Ngưỡng như “CPU > 80% trong 5 phút” rất dễ gây nhiễu: CPU cao có thể bình thường nếu dịch vụ vẫn đạt SLO; ngược lại người dùng có thể nhận 502 dù CPU thấp. Với SLO availability theo request, đo **burn rate**:

~~~text
error_ratio = bad_requests / eligible_requests
allowed_error_ratio = 1 - SLO = 0.001
burn_rate = error_ratio / allowed_error_ratio
~~~

Ví dụ, error ratio là **1,44%** thì burn rate = **14,4** đối với SLO 99,9%. Ở mức đó, nếu kéo dài 1 giờ, dịch vụ dùng khoảng **2% ngân sách lỗi của 30 ngày**, giả định tốc độ lưu lượng phù hợp với phép ước tính theo cửa sổ. Đây là tốc độ tiêu thụ, không phải tỷ lệ request lỗi tuyệt đối.

Dùng **multi-window, multi-burn-rate alert**: điều kiện cửa sổ dài nhận biết tác động có ý nghĩa; cửa sổ ngắn xác nhận sự cố còn diễn ra. Ví dụ định hướng:

| Mức | Cửa sổ dài + ngắn | Burn rate | Ý nghĩa vận hành |
| --- | --- | --- | --- |
| **Page: lỗi bùng phát nhanh** | 1 giờ + 5 phút | > 14,4 ở cả hai | Phát hiện đợt suy giảm nhanh, gọi on-call |
| **Page: lỗi kéo dài** | 6 giờ + 30 phút | > 6 ở cả hai | Phát hiện sự cố dai dẳng, gọi on-call |
| **Ticket: xu hướng chậm** | 3 ngày + 6 giờ | > 1 ở cả hai | Điều tra trong giờ làm việc; điều chỉnh theo chính sách SLO |

Giá trị là **điểm bắt đầu tham khảo**, cần hiệu chỉnh theo traffic, tính nghiêm trọng của hành trình checkout, nhịp deploy và chính sách on-call. Với dịch vụ có ít request, một lỗi đơn lẻ có thể đẩy tỷ lệ lên rất cao; nên bổ sung điều kiện số mẫu tối thiểu và probe độc lập, nhưng không để điều kiện số mẫu che mất sự cố khi không còn traffic.

### Ví dụ PrometheusRule cho checkout-api

Ví dụ dưới dùng **Prometheus Operator** và một chuỗi metric HTTP thống nhất với định nghĩa SLI ở trên. Bốn recording rule làm rõ phép đo theo từng cửa sổ; hai alert thực hiện kiểm tra burn rate kép. File minh họa này cần được duyệt và thay thông tin team/runbook cho môi trường thực.

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: checkout-availability-slo
  namespace: monitoring
spec:
  groups:
    - name: checkout-availability
      rules:
        - record: checkout:error_ratio:5m
          expr: |
            sum(rate(http_requests_total{namespace="shop",service="checkout-api",route="/checkout",status=~"5.."}[5m]))
            /
            sum(rate(http_requests_total{namespace="shop",service="checkout-api",route="/checkout"}[5m]))
        - record: checkout:error_ratio:1h
          expr: |
            sum(rate(http_requests_total{namespace="shop",service="checkout-api",route="/checkout",status=~"5.."}[1h]))
            /
            sum(rate(http_requests_total{namespace="shop",service="checkout-api",route="/checkout"}[1h]))
        - record: checkout:error_ratio:30m
          expr: |
            sum(rate(http_requests_total{namespace="shop",service="checkout-api",route="/checkout",status=~"5.."}[30m]))
            /
            sum(rate(http_requests_total{namespace="shop",service="checkout-api",route="/checkout"}[30m]))
        - record: checkout:error_ratio:6h
          expr: |
            sum(rate(http_requests_total{namespace="shop",service="checkout-api",route="/checkout",status=~"5.."}[6h]))
            /
            sum(rate(http_requests_total{namespace="shop",service="checkout-api",route="/checkout"}[6h]))
        - alert: CheckoutFastErrorBudgetBurn
          expr: |
            (checkout:error_ratio:1h > 0.0144)
            and
            (checkout:error_ratio:5m > 0.0144)
          for: 2m
          labels:
            severity: page
            team: checkout
            service: checkout-api
            namespace: shop
            slo: availability
          annotations:
            summary: "Checkout API: tiêu thụ error budget nhanh"
            description: "Tỷ lệ lỗi 5xx vượt ngưỡng burn rate 14.4 trên cả 1h và 5m."
            runbook_url: "https://docs.example.org/runbooks/checkout-api"
        - alert: CheckoutSustainedErrorBudgetBurn
          expr: |
            (checkout:error_ratio:6h > 0.006)
            and
            (checkout:error_ratio:30m > 0.006)
          for: 2m
          labels:
            severity: page
            team: checkout
            service: checkout-api
            namespace: shop
            slo: availability
          annotations:
            summary: "Checkout API: tiêu thụ error budget kéo dài"
            description: "Tỷ lệ lỗi 5xx vượt ngưỡng burn rate 6 trên cả 6h và 30m."
            runbook_url: "https://docs.example.org/runbooks/checkout-api"
~~~

Ở đây **0,0144 = 14,4 × 0,001** và **0,006 = 6 × 0,001**. Recording rule là tỷ lệ của **toàn checkout-api/route checkout** sau khi cộng request, phù hợp một dịch vụ mẫu. Nếu dùng chung cho nhiều service hoặc cluster, phải giữ lại nhãn bằng phép nhóm như **sum by (cluster, namespace, service)** rồi bảo đảm hai vế của phép chia khớp nhãn.

**Giới hạn cần xử lý trước khi đưa vào production:**

- Khi không có request hoặc mất scrape, phép chia có thể không tạo dữ liệu; thêm cảnh báo **mất khả năng quan sát** (scrape **up**, target health, missing metrics) và **synthetic probe** độc lập.
- Để phát hiện lỗi trước khi user thực gọi, đo một hành trình checkout giả lập an toàn, không tạo thanh toán thật. Cảnh báo probe thất bại theo mức độ ảnh hưởng.
- 5xx phía Gateway phải nằm trong tập dữ liệu gốc. Nếu metric chỉ từ ứng dụng, hãy chọn nguồn metric khác hoặc phối hợp đo ở Gateway để không bỏ sót 502/503 trước Pod.
- Đối với lỗi phụ thuộc, tỷ lệ retry hoặc giao dịch lỗi được trả HTTP 200, cần thêm **SLI nghiệp vụ**; 5xx đơn thuần không phản ánh đủ trải nghiệm.
- Đánh giá lại nhãn và lượng metric để tránh chi phí lưu trữ và cardinality tăng không kiểm soát.

### Gửi cảnh báo đến đúng người

Alertmanager hoặc nền tảng nhận cảnh báo cần định tuyến theo **team/service/severity**, nhóm các alert trùng sự cố, chống lặp thông báo và xử lý quy tắc ức chế khi đã có alert nghiêm trọng hơn. Một thông báo tốt có **tên dịch vụ, môi trường, SLO bị ảnh hưởng, tốc độ suy giảm, khoảng thời gian, liên kết dashboard, runbook và đội xử lý**.

| Loại tín hiệu | Hình thức | Điều kiện thực tế |
| --- | --- | --- |
| Checkout 5xx đang đốt nhanh error budget | **Page** | Tác động tới người dùng và vượt multi-window burn rate |
| Synthetic checkout không truy cập được | **Page** khi có tác động rõ | Probe kiểm tra từ bên ngoài sau xác nhận lỗi liên tục |
| Pod restart, CPU, node disk pressure | **Dashboard/ticket** theo ngữ cảnh | Ưu tiên điều tra, nâng mức khi liên hệ được với triệu chứng dịch vụ |
| Thiếu scrape hoặc không có dữ liệu SLI | **Ticket/page tùy mức mất phủ sóng** | Không kết luận là dịch vụ đang ổn; xử lý đường đo |
| Error budget giảm chậm, chưa cần đánh thức on-call | **Ticket** | Ưu tiên kế hoạch giảm lỗi và điều chỉnh năng lực |

Không tạo page độc lập cho mọi Pod vì có thể khiến một Deployment nhiều replica phát nhiều thông báo cho cùng sự cố. Quy định rõ người sở hữu mỗi alert, khung hỗ trợ, thời gian lặp, cách tạm im lặng và điều kiện đóng. Việc silence để bảo trì phải có phạm vi và thời hạn rõ.

## 6. Runbook: từ page đến khắc phục an toàn

Một cảnh báo chỉ hữu dụng khi người trực có thể xác minh và xử lý. Quy trình cho **CheckoutFastErrorBudgetBurn**:

1. **Xác thực tác động:** mở dashboard, xem error ratio, request rate, p95, synthetic probe, phạm vi route/zone, thời điểm bắt đầu. Kiểm tra metric có đang thu thập và có đủ số mẫu không.
2. **Khoanh vùng thay đổi:** so sánh thời điểm alert với rollout, cấu hình Gateway, HPA, thay đổi secret/config, network policy hoặc dependency. Đọc log/trace có tương quan request ID (không chứa PII).
3. **Kiểm tra trạng thái mong muốn và thực tế:** Deployment desired/available replicas, Pod Ready, trạng thái rollout, Service/EndpointSlice, HPA current/max, scheduling events.
4. **Chọn biện pháp ít rủi ro:** xử lý dependency, giới hạn tải, điều chỉnh scale trong hạn mức, hoặc rollback phiên bản gây lỗi theo quy trình của đội. Không giả định tăng replica sẽ sửa được lỗi logic, database hay cấu hình mạng.
5. **Xác nhận hồi phục:** đo lại SLI và probe ít nhất qua cửa sổ ngắn, kiểm tra budget burn trở lại ngưỡng, giám sát đợt rollout/rollback và ghi nhận thời điểm khôi phục.
6. **Sau sự cố:** lưu timeline, nguyên nhân, ảnh hưởng khách hàng, bài học về thiếu metric và cập nhật dashboard, SLO hoặc runbook nếu cần.

Các lệnh **chỉ đọc** thường dùng trong buổi điều tra:

~~~bash
kubectl -n shop get deploy,svc,pods,hpa -o wide
kubectl -n shop rollout status deployment/checkout-api
kubectl -n shop describe deployment checkout-api
kubectl -n shop get endpointslice -l kubernetes.io/service-name=checkout-api
kubectl -n shop get events --sort-by=.lastTimestamp
kubectl -n shop logs deployment/checkout-api --since=15m --all-containers=true
~~~

Lệnh đọc log trên nhiều replica có thể trả lỗi hoặc chỉ lấy một Pod tùy phiên bản kubectl; khi cần, chọn **Pod cụ thể** và đối chiếu trace/request ID. Nếu dữ liệu log có thể chứa thông tin nhạy cảm, áp dụng RBAC, redaction và quy tắc lưu giữ phù hợp. Các hành động thay đổi cluster như sửa HPA, cấu hình Gateway hay rollback cần được đánh giá tác động và thực hiện qua quy trình vận hành đã phân quyền.

### Tình huống minh họa

Sau một lần deploy, dashboard cho thấy error ratio ở route **/checkout** tăng lên 2% trong 10 phút, throughput vẫn bình thường và synthetic probe bắt đầu thất bại. Burn rate xấp xỉ **20** so với SLO 99,9%. Nếu tình trạng duy trì đủ lâu để **cả cửa sổ 1h và 5m** vượt 14,4, alert nhanh sẽ gọi on-call; không được khẳng định alert phải bắn ngay sau đúng 10 phút vì cửa sổ 1h còn phụ thuộc dữ liệu trước đó.

Người trực đối chiếu mốc deploy, nhận thấy replica mới Ready nhưng trả 500 do lỗi cấu hình dependency. Đây là nguyên nhân hợp lý dù CPU vẫn thấp. Sau khi khôi phục cấu hình hoặc rollback an toàn, người trực xác nhận 5xx giảm, probe phục hồi và burn rate quay về ngưỡng cho phép. Tình huống này cho thấy **khả dụng của Pod khác với khả dụng của hành trình người dùng**.

## 7. Thực hành triển khai và kiểm chứng

**Bài lab:** xây dashboard và rule ở môi trường staging có Prometheus, kube-state-metrics, nguồn metric HTTP và Grafana/Alertmanager. Không thử tạo lỗi với giao dịch thật.

| Bước | Việc làm | Tiêu chí hoàn tất |
| --- | --- | --- |
| 1. Xác định hợp đồng đo | Chọn route, eligible/bad request, SLO 30 ngày, owner và nguồn HTTP | Có định nghĩa nhất quán, metric Gateway không bỏ sót lỗi trước Pod |
| 2. Xác minh dữ liệu | Truy vấn request rate, 5xx, histogram, replica, HPA và probe; kiểm tra nhãn | Tất cả series có dữ liệu phù hợp, phân biệt được No data với 0 |
| 3. Tạo dashboard | Sắp xếp theo tác động → bối cảnh → chẩn đoán; gắn rollout annotations và runbook | On-call tìm được route bị ảnh hưởng và Deployment liên quan |
| 4. Thêm recording/alert rules | Tạo multi-window burn rate và cảnh báo thiếu dữ liệu/probe | Rule hợp lệ, severity/team/service và đường nhận rõ |
| 5. Kiểm tra staging | Sinh traffic test có kiểm soát, tạo lỗi tạm thời qua ứng dụng test hoặc synthetic endpoint | Dashboard phản ánh lỗi; alert chỉ bắn khi đúng cửa sổ/điều kiện |
| 6. Diễn tập xử lý | On-call đi từ page → dashboard → log/trace/events → quyết định | Runbook có thể thực thi, thông báo dễ hiểu, không cần đoán bước kế |
| 7. Tuning sau diễn tập | Điều chỉnh số mẫu tối thiểu, alert routing, ngưỡng và sự kiện thay đổi | Giảm nhiễu nhưng không bỏ sót sự cố thực sự ảnh hưởng user |

Nếu lưu rule thành file, kiểm tra cú pháp trước khi áp dụng:

~~~bash
promtool check rules checkout-availability-slo.yml
~~~

Trong cluster dùng Prometheus Operator, kiểm tra CRD **PrometheusRule** đã được Prometheus lựa chọn thông qua label selector và rule thực sự xuất hiện trên trang rules. Kiểm tra thêm dữ liệu khi **không có request**, khi **metrics pipeline hỏng**, khi **Gateway lỗi trước ứng dụng** và khi **Deployment rollout/scale**. Một rule đúng cú pháp chưa đủ chứng minh hành vi page hoạt động.

## 8. Những sai lầm thường gặp và tiêu chí thiết kế tốt

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Dashboard chỉ có CPU, RAM, số Pod Running | Không biết khách hàng có gặp lỗi hay không | Đặt SLI, SLO, request, latency, synthetic ở vị trí đầu |
| Alert mọi lần Pod restart | Nhiều page không cần thiết | Gắn severity với tác động và mức tiêu thụ error budget |
| Lấy trung bình các tỷ lệ lỗi của Pod | Pod ít traffic có thể làm méo số liệu | Cộng bad/eligible request trước khi chia |
| Gắn route động, user ID vào label | Cardinality tăng, truy vấn nặng, rò rỉ dữ liệu | Dùng route chuẩn hóa và nhãn có số giá trị hữu hạn |
| Xem metric vắng là dịch vụ khỏe | Mất giám sát mà không phát hiện | Dùng No data, cảnh báo scrape/probe riêng |
| Dùng metric ứng dụng làm toàn bộ SLI | Bỏ sót lỗi từ Ingress và network | Ưu tiên ranh giới người dùng; đối chiếu từ nhiều tầng |
| Không có link runbook hoặc owner | Cảnh báo không dẫn đến hành động | Mỗi page chỉ rõ trách nhiệm và bước điều tra |
| Chỉ kiểm tra query trên dashboard | Rule có thể không được tải hoặc route sai | Kiểm tra rule ingestion, routing và diễn tập end-to-end |

**Checklist nghiệm thu:** người trực có thể trả lời trong ít phút **ai đang bị ảnh hưởng, mức độ bao nhiêu, xuất hiện từ khi nào, dịch vụ đã thay đổi gì, cần kiểm tra đâu và ai chịu trách nhiệm xử lý**. Mỗi page cần được gắn với sự cố có thể hành động; mỗi dashboard phải hỗ trợ drill-down từ SLI người dùng đến trạng thái workload và dependency của Kubernetes. Khi những câu hỏi đó được trả lời rõ, quan sát hệ thống mới hỗ trợ vận hành dựa trên trạng thái mong muốn và khôi phục dịch vụ an toàn.
