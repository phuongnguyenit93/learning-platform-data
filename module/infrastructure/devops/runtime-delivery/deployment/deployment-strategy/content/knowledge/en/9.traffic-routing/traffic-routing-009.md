# Kiểm chứng lưu lượng thực tế bằng số liệu và dấu vết theo phiên bản

**Chương: Điều phối lưu lượng**

Bài học thuộc dịch vụ `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`. Trong các chiến lược Rolling Update, Blue-Green và Canary, cấu hình điều phối cho biết hệ thống *muốn* gửi traffic đến phiên bản nào. Muốn biết người dùng thực sự đang được phục vụ bởi phiên bản nào, nhóm vận hành phải đối chiếu cấu hình với số liệu từ data plane: access logs, metrics, traces và trạng thái endpoint.

Một cấu hình Canary đặt 10% không tự chứng minh đúng 10% request đến phiên bản mới. Sticky session, retry, kết nối dài, route theo header, traffic từ health check hoặc lỗi upstream có thể làm tỷ lệ thực tế khác với tỷ lệ cấu hình. Bài học này hướng dẫn nhận diện phiên bản phục vụ request, đo traffic share, phát hiện sai lệch và truy vết một request qua các lớp routing.

## 1. Desired weight khác observed traffic share

Hai khái niệm cần được phân biệt:

- **Desired weight:** tỷ lệ hoặc quy tắc mà người vận hành cấu hình cho router, Ingress, service mesh hay cloud load balancer.
- **Observed traffic share:** tỷ lệ request hoặc lượt thử thực tế được ghi nhận tại backend của từng phiên bản trong một cửa sổ thời gian.

Ví dụ, cấu hình Canary 10% có thể được lưu thành weight 10 ở gateway. Nhưng nếu một nhóm người dùng được ghim vào Canary bằng cookie, số request của nhóm đó có thể chiếm 18% tổng request. Nếu Canary bị lỗi và proxy retry sang Stable, số request đi đến backend Stable có thể tăng trong khi số quyết định routing ban đầu không đổi.

Vì vậy, cần quan sát cả hai phía:

| Dữ liệu | Câu hỏi trả lời |
|---|---|
| Cấu hình route / desired weight | Hệ thống được yêu cầu phân phối traffic như thế nào? |
| Access log tại gateway | Gateway đã nhận request nào, chọn upstream nào và có retry hay không? |
| Access log tại backend | Phiên bản nào thực sự nhận và xử lý request? |
| Request metrics theo version | Lưu lượng, lỗi và latency được phân bổ ra sao? |
| Distributed trace | Một request đi qua những service, route và phiên bản nào? |
| EndpointSlice / target health | Backend nào đang đủ điều kiện nhận traffic? |

Không dùng riêng cấu hình control plane để kết luận traffic đã được chuyển đúng. Cũng không dùng một dashboard tổng hợp không có nhãn version để xác nhận Canary.

## 2. Xác định request đã đến phiên bản nào

Mỗi request cần có dấu vết xác định được phiên bản xử lý. Có thể lấy thông tin từ:

- Label hoặc metadata của Pod.
- Image digest hoặc release ID được gắn vào workload.
- Trường version trong log của ứng dụng.
- Resource attributes của OpenTelemetry.
- Upstream cluster hoặc target ID do gateway ghi nhận.
- Header chẩn đoán do backend trả về trong môi trường kiểm thử.

Ví dụ một bản ghi access log có thể gồm:

~~~json
{
  "timestamp": "2026-11-30T10:15:20.125Z",
  "request_id": "req-7f9a",
  "route": "catalog-read",
  "upstream_cluster": "catalog-green",
  "service_version": "3.2.0",
  "status_code": 200,
  "duration_ms": 42,
  "retry_count": 0,
  "region": "ap-southeast-1"
}
~~~

Các trường cần thiết:

| Trường | Mục đích |
|---|---|
| timestamp | Gom nhóm theo cùng cửa sổ thời gian |
| request_id / trace_id | Liên kết log giữa gateway và backend |
| service_name | Phân biệt dịch vụ |
| service_version / release_id | Phân biệt phiên bản phát hành |
| route / http.route | Phân biệt luồng nghiệp vụ |
| upstream_cluster / target | Xác định backend mà router đã chọn |
| status_code | Đánh giá kết quả request |
| duration | Đo độ trễ |
| retry_count / response_flags | Nhận biết retry hoặc lỗi routing |
| region / zone | So sánh phân phối theo khu vực |

Nên dùng image digest hoặc release ID làm định danh bất biến khi điều tra sự cố. Version tag như `3.2.0` hữu ích cho con người, nhưng tag có thể bị ghi đè nếu registry không áp dụng chính sách bất biến.

Header như `X-Service-Version` có thể hữu ích khi kiểm thử, nhưng không nên là nguồn tin cậy duy nhất. Client có thể tự gửi header giả; gateway có thể ghi đè hoặc xóa header. Nếu sử dụng, hãy để gateway xóa giá trị do client cung cấp rồi backend hoặc proxy nội bộ gắn giá trị đã xác minh. Không công khai thông tin nội bộ nhạy cảm trong response production nếu không cần thiết.

## 3. Đo traffic share theo phiên bản

Trước khi tính, phải xác định rõ đang đo loại lưu lượng nào:

1. **Ingress requests:** request đi vào gateway.
2. **Routing decisions:** số lần gateway chọn một upstream.
3. **Backend attempts:** số lần request thực sự được gửi đến backend, bao gồm retry.
4. **Logical operations:** giao dịch hoặc hành động người dùng sau khi gộp retry.
5. **Unique users/sessions:** số người dùng hoặc phiên được phân bổ đến mỗi phiên bản.

Các đại lượng này không giống nhau. Để xác nhận tỷ lệ routing 10%, có thể đo routing decisions hoặc backend attempts tùy chính sách retry. Để đo mức người dùng chịu ảnh hưởng, cần đo user/session cohort. Để đánh giá tải backend, cần tính cả retry attempts.

Công thức traffic share theo request:

```text
Traffic share của version i =
Số request được ghi nhận ở version i
------------------------------------ × 100%
Tổng request hợp lệ trong cùng cửa sổ
```

Ví dụ trong 15 phút:

| Phiên bản | Request hợp lệ | Traffic share |
|---|---:|---:|
| Stable 3.1.0 | 9.000 | 90% |
| Canary 3.2.0 | 1.000 | 10% |
| Tổng | 10.000 | 100% |

Kết quả này phù hợp với desired weight 10% nếu cả hai nhóm được đo tại cùng một điểm routing, cùng cửa sổ và cùng cách lọc.

Không đưa health check, synthetic monitoring hoặc shadow request vào mẫu số của traffic người dùng nếu mục tiêu là đo phân phối production. Có thể theo dõi chúng riêng bằng label `traffic_type` hoặc `request_source`.

## 4. Đo sai lệch giữa weight cấu hình và traffic thực tế

Một chỉ số đơn giản để phát hiện lệch:

```text
Sai lệch tuyệt đối (điểm %) =
|Observed share - Desired weight|

Sai lệch tương đối (%) =
|Observed share - Desired weight|
---------------------------------- × 100%
          Desired weight
```

Ví dụ desired weight là 10%, observed share là 12%:

- Sai lệch tuyệt đối: 2 điểm phần trăm.
- Sai lệch tương đối: 20%.

Sai lệch cần được đánh giá trong cửa sổ đủ dài. Ở mẫu nhỏ, phân phối ngẫu nhiên có thể khiến observed share dao động quanh weight cấu hình.

Với giả định mỗi request là một phép phân bổ độc lập và xác suất đến Canary là p, sai số chuẩn xấp xỉ:

```text
SE = √(p × (1 - p) / N)

Khoảng dao động 95% xấp xỉ:
p ± 1,96 × SE
```

Trong đó N là tổng số request hợp lệ ở cùng điểm đo. Đây là xấp xỉ nhị thức; nó không còn đáng tin nếu request tương quan mạnh do sticky session, connection-level routing hoặc phân bổ theo tenant.

Ví dụ desired weight 10%, tổng mẫu 1.000 request:

- SE xấp xỉ 0,95 điểm phần trăm.
- Khoảng dao động 95% xấp xỉ 8,1% đến 11,9%.
- Nếu quan sát 12,4%, cần điều tra sai lệch và kiểm tra thêm dữ liệu; không nên kết luận chỉ từ một cửa sổ ngắn.

Với sticky session hoặc phân bổ theo user, đơn vị độc lập có thể là session hoặc user thay vì request. Một user tạo 500 request vẫn có thể chỉ là một quyết định phân bổ. Khi đó, dùng số session/user độc lập hoặc phương pháp điều chỉnh tương quan để đánh giá.

## 5. Metrics theo version

Metrics giúp theo dõi xu hướng và cảnh báo liên tục. Mọi metric dùng để đánh giá bản phát hành cần có nhãn phiên bản hoặc release ID với cardinality được kiểm soát.

Các nhóm metric nên có:

| Nhóm | Metric gợi ý | Câu hỏi |
|---|---|---|
| Traffic | request rate, request count, upstream attempts | Bao nhiêu request đến từng version? |
| Routing | selected upstream, route weight, retry count | Router có chọn đúng backend không? |
| Reliability | 5xx rate, timeout rate, connection reset | Version nào đang phát sinh lỗi? |
| Latency | p50, p95, p99 | Phiên bản mới có chậm hơn không? |
| Capacity | CPU, memory, concurrency, queue depth | Backend có đủ capacity không? |
| Business | checkout success, login success, job completion | Luồng nghiệp vụ có bị ảnh hưởng không? |

### 5.1. Ví dụ truy vấn PromQL

Tên metric và label phụ thuộc instrumentation. Các truy vấn sau dùng tên minh họa; cần thay bằng metric thực tế của hệ thống.

Request rate theo phiên bản:

~~~promql
sum by (service_version) (
  rate(http_server_requests_total{
    service_name="catalog-api",
    traffic_type="user"
  }[5m])
)
~~~

Tỷ lệ traffic của Canary:

~~~promql
100 *
sum(rate(http_server_requests_total{
  service_name="catalog-api",
  service_version="3.2.0",
  traffic_type="user"
}[5m]))
/
sum(rate(http_server_requests_total{
  service_name="catalog-api",
  traffic_type="user"
}[5m]))
~~~

Error rate theo phiên bản:

~~~promql
sum by (service_version) (
  rate(http_server_requests_total{
    service_name="catalog-api",
    status_code=~"5..",
    traffic_type="user"
  }[5m])
)
/
sum by (service_version) (
  rate(http_server_requests_total{
    service_name="catalog-api",
    traffic_type="user"
  }[5m])
)
~~~

p95 latency theo phiên bản, với histogram metric:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service_version) (
    rate(http_server_request_duration_seconds_bucket{
      service_name="catalog-api",
      traffic_type="user"
    }[5m])
  )
)
~~~

Tỷ lệ retry theo upstream:

~~~promql
sum by (upstream_cluster) (
  rate(gateway_upstream_retry_total{
    route="catalog-read"
  }[5m])
)
~~~

Không dùng các truy vấn trên như thể mọi hệ thống đều có cùng tên metric. Trước khi triển khai dashboard, xác nhận metric tồn tại, loại counter/histogram đúng và label được gắn ở đúng điểm đo.

### 5.2. Kiểm soát cardinality

Không gắn các giá trị thay đổi liên tục như request ID, trace ID, user ID, email, session ID hoặc URL đầy đủ vào label Prometheus. Chúng tạo cardinality rất cao, làm tăng chi phí lưu trữ và có thể khiến hệ thống metrics quá tải.

Dùng các nhãn có tập giá trị hữu hạn:

- `service_name`
- `service_version`
- `environment`
- `region`
- `route` theo route template, không dùng URL chứa ID.
- `status_code` hoặc nhóm status.
- `traffic_type` như user, synthetic, shadow.

Request ID và trace ID nên nằm trong logs/traces để truy vết từng request.

## 6. Distributed tracing: theo request qua nhiều lớp routing

Metrics cho biết xu hướng tổng thể; trace cho biết một request cụ thể đi qua đâu và phiên bản nào xử lý.

Một trace có thể gồm các span:

~~~text
Client
  |
  v
Ingress / Gateway
  |-- route = catalog-read
  |-- selected upstream = catalog-green
  |
  v
catalog-api
  |-- service.version = 3.2.0
  |-- release.id = rel-2026-11-30-09
  |
  v
inventory-service
  |-- service.version = 5.1.2
  |
  v
Database
~~~

Với OpenTelemetry, có thể gắn các resource attributes:

- `service.name`: tên service.
- `service.version`: phiên bản đang chạy.
- `deployment.environment.name`: môi trường triển khai.
- `service.instance.id`: định danh instance nếu cần phân biệt Pod/process.

Span có thể bổ sung thuộc tính phù hợp như route template, upstream cluster, retry attempt hoặc release ID. Không đưa dữ liệu cá nhân, token, cookie hoặc nội dung request nhạy cảm vào span attribute.

Khi kiểm tra trace:

1. Tìm trace có lỗi hoặc latency cao.
2. Xác định gateway đã chọn upstream nào.
3. Kiểm tra span của backend có service.version đúng không.
4. Xem retry, timeout, connection reset hoặc route fallback.
5. So sánh với log bằng trace ID/request ID.
6. Xác định lỗi phát sinh ở gateway, ứng dụng hay dependency.

Nếu gateway route đến Green nhưng span backend ghi version Stable, có thể có proxy trung gian, Service selector hoặc endpoint discovery chưa đồng bộ. Đây là tín hiệu cần điều tra ở data plane.

## 7. Access logs và đối chiếu giữa gateway với backend

Access log ở gateway và backend có thể đếm khác nhau vì retry, cache, request bị từ chối trước upstream hoặc request bị hủy.

| Tình huống | Gateway log | Backend log | Cách diễn giải |
|---|---|---|---|
| Request được xử lý bình thường | 1 request, 1 upstream | 1 request | Phân phối thông thường |
| Gateway retry | 1 ingress request, nhiều upstream attempt | Có thể nhiều backend attempt | Phân biệt logical request và attempt |
| Cache hit ở gateway | Có ingress request, không gọi upstream | Không có backend request | Không tính vào backend traffic share |
| Gateway từ chối request | Có log 4xx/5xx tại edge | Không có backend request | Lỗi không do version backend |
| Client ngắt kết nối sớm | Có thể có canceled/reset | Backend có thể đã bắt đầu xử lý | Đối chiếu cancellation và in-flight |
| Shadow request | Có bản sao đến Green | Green ghi nhận shadow | Tách khỏi user traffic |

Để đo tỷ lệ router chọn upstream, dùng log hoặc counter tại gateway. Để đo số request backend thực sự xử lý, dùng telemetry backend. Để đo trải nghiệm người dùng, dùng logical request hoặc transaction ID ở edge.

Không cộng trực tiếp gateway count với backend count vì đó là hai điểm đo của cùng một luồng.

## 8. Xác minh traffic trên Kubernetes

Với Kubernetes Service thông thường, selector chọn các Pod phù hợp và EndpointSlice phản ánh endpoint được Service quản lý. Service mặc định cân bằng kết nối đến endpoint; nó không cung cấp weighted routing theo version một cách tổng quát.

Có thể kiểm tra endpoint:

~~~bash
kubectl get service catalog-api -n production -o yaml
kubectl get endpointslice -n production   -l kubernetes.io/service-name=catalog-api -o wide
kubectl get pods -n production -l app=catalog-api   -L version,track --show-labels
~~~

Các lệnh này cho biết Service selector, endpoint và label Pod. Chúng **không** cho biết số request thực tế đến mỗi Pod. Muốn xác minh traffic, cần metrics hoặc access logs tại proxy/backend.

Nếu dùng hai Service hoặc hai nhóm workload Blue/Green, kiểm tra:

- Service chính đang chọn track nào.
- Preview Service có chọn đúng Green không.
- EndpointSlice có endpoint Ready đúng nhóm không.
- Ingress hoặc gateway có route đến đúng Service không.
- Backend logs có version đúng với route đã chọn không.

Với service mesh hoặc Ingress Controller có weighted routing, đọc cấu hình route đã được controller áp dụng và so sánh với telemetry ở upstream. Cấu hình route có thể đúng nhưng một số kết nối cũ vẫn tồn tại; cần tính đến connection pooling và session affinity.

## 9. Phân tích sai lệch do retry, affinity và loại traffic

### 9.1. Retry và fallback

Giả sử router chọn Canary cho 10% ingress request. Nếu một phần request Canary lỗi và gateway retry sang Stable:

- Routing decision ban đầu vẫn có thể là 10%.
- Backend attempts ở Canary thấp hơn số decision ban đầu nếu request bị từ chối trước khi đến backend.
- Backend attempts ở Stable tăng do nhận retry.
- Người dùng có thể chỉ nhìn thấy response thành công từ Stable, trong khi Canary vẫn đang gây lỗi.

Vì vậy, theo dõi riêng:

- Số ingress request.
- Số routing decision.
- Số upstream attempt theo cluster.
- Số retry và retry reason.
- Số logical request cuối cùng thành công/thất bại.

Không để retry che khuất lỗi của Canary. Nếu chỉ nhìn response cuối cùng ở client, hệ thống có thể trông khỏe dù phiên bản mới đang thất bại thường xuyên.

### 9.2. Sticky session và connection-level routing

Nếu router gắn người dùng vào một version bằng cookie hoặc consistent hash, phân phối request có thể lệch khỏi weight mong muốn. Một số người dùng có tần suất request cao có thể làm traffic share lệch đáng kể.

Đối với HTTP/2, gRPC hoặc kết nối dài, router có thể chọn upstream ở thời điểm tạo connection; nhiều request hoặc stream sau đó tiếp tục dùng cùng backend. Weight cấu hình không nhất thiết được áp dụng lại cho mỗi request.

Cần xác minh:

- Routing được quyết định theo request, connection, session, cookie hay user.
- Cookie affinity có TTL bao lâu.
- Kết nối upstream có được tái sử dụng không.
- Có cơ chế drain và reconnect khi thay đổi weight không.
- Traffic share đang đo theo request hay theo session/user.

### 9.3. Tách user, synthetic và shadow traffic

Dashboard cần phân biệt:

| traffic_type | Mục đích | Có tính vào user traffic share? |
|---|---|---|
| user | Request thật từ người dùng | Có |
| synthetic | Health check hoặc kiểm tra chủ động | Không |
| shadow | Bản sao request để so sánh | Không |
| internal | Request nội bộ giữa service | Chỉ tính khi metric đang đo service-to-service |
| load_test | Request tạo tải kiểm thử | Không tính vào production user traffic |

Nếu không phân loại, Canary có thể trông như nhận nhiều traffic hơn thực tế do health checks hoặc shadow traffic.

## 10. Quy trình kiểm chứng một lần chuyển traffic

Dùng quy trình sau cho mỗi bước tăng weight hoặc cutover:

**Bước 1 – Ghi nhận cấu hình mong muốn**

- Ghi release ID, stable version, canary version và thời điểm bắt đầu.
- Ghi desired weight và route/host/path áp dụng.
- Ghi cơ chế phân bổ: random per request, cookie, header, user hash hay connection.
- Xác định traffic source nào được tính vào mẫu.

**Bước 2 – Kiểm tra data plane**

- Đọc route config đã được gateway/service mesh/load balancer áp dụng.
- Xác nhận backend target và health status.
- Kiểm tra EndpointSlice/target group nếu dùng Kubernetes hoặc cloud.
- Xác minh phiên bản ở backend có đúng image/release mong muốn.

**Bước 3 – Thu thập telemetry**

- Thu access logs ở gateway và backend.
- Thu request count, error rate, latency và retry metrics theo version.
- Bật trace sampling đủ để điều tra lỗi; bảo đảm trace có version và release ID.
- Phân biệt user, synthetic, shadow và internal traffic.

**Bước 4 – Tính observed share**

- Dùng cùng cửa sổ thời gian cho cả hai phiên bản.
- Dùng cùng định nghĩa request hợp lệ và mẫu số.
- Tính request count và observed share.
- Tính sai lệch với desired weight.
- Xem xét khoảng dao động thống kê và số đơn vị độc lập.

**Bước 5 – Điều tra sai lệch**

- Kiểm tra session affinity và connection reuse.
- Kiểm tra retry, fallback và cache hit.
- Kiểm tra route theo header, path, region hoặc tenant.
- Đối chiếu gateway logs với backend logs.
- Xác minh metric label và sampling không bỏ sót một version.

**Bước 6 – Quyết định**

- Tiếp tục tăng weight nếu traffic đúng chính sách, guardrail và metric đạt.
- Giữ nguyên tỷ lệ nếu mẫu nhỏ hoặc sai lệch chưa giải thích được.
- Dừng rollout hoặc chuyển traffic về Stable khi phát hiện route sai, lỗi tăng hoặc có rủi ro nghiệp vụ.
- Lưu lại bằng chứng trước và sau thay đổi.

## 11. Ví dụ dashboard và cảnh báo

Một dashboard kiểm chứng traffic nên có các panel:

1. Desired weight theo thời gian.
2. Observed request share theo version.
3. Ingress requests và backend attempts.
4. Retry/fallback rate theo upstream.
5. 4xx/5xx và timeout theo version.
6. p50/p95/p99 latency theo version.
7. Request count theo route và region.
8. Số session/user được phân bổ cho từng version nếu cơ chế dùng affinity.
9. Endpoint health và số Pod Ready.
10. Trace mẫu của request lỗi hoặc latency cao.

Ví dụ điều kiện cảnh báo:

- Observed share lệch khỏi desired weight vượt ngưỡng trong nhiều cửa sổ liên tiếp và mẫu đủ lớn.
- Canary không nhận request nào dù desired weight lớn hơn 0 trong thời gian có traffic đủ điều kiện.
- Stable nhận nhiều retry từ Canary.
- Canary error rate vượt ngưỡng hoặc latency p95/p99 tăng so với Stable.
- Gateway route đến Green nhưng backend version không khớp release ID.
- Một route hoặc region không có telemetry theo version.

Ngưỡng cảnh báo cần dựa trên SLO, traffic volume và cơ chế routing. Không đặt cảnh báo chỉ dựa trên một cửa sổ vài request; cũng không chờ đủ mẫu thống kê nếu xuất hiện lỗi nghiêm trọng như ghi sai dữ liệu hoặc truy cập sai quyền.

## 12. Bài thực hành: kiểm chứng Canary 10% trên Kubernetes hoặc cloud

Thực hiện trong lab hoặc staging. Dùng hai phiên bản của một service, gateway hỗ trợ weighted routing và telemetry có thể lọc theo version.

**Bước 1 – Chuẩn bị hai phiên bản**

- Triển khai Stable và Canary với image digest khác nhau.
- Gắn release ID và service version vào resource attributes hoặc log.
- Xác nhận health check, endpoint và Service preview.
- Tạo dashboard hiển thị traffic theo version.

**Bước 2 – Cấu hình routing**

- Đặt desired weight Canary 10%.
- Ghi rõ router phân bổ theo request, cookie, user hay connection.
- Xác nhận gateway đã nhận cấu hình.
- Gửi một tập request thử có request ID duy nhất.

**Bước 3 – Thu thập số liệu**

- Ghi gateway access logs và backend access logs.
- Đếm request theo upstream và service version.
- Tách synthetic request khỏi user traffic.
- Tính observed share trong cửa sổ 5 phút, 15 phút và 1 giờ.

**Bước 4 – Tạo sai lệch có kiểm soát**

- Trong lab, bật session affinity hoặc retry để làm thay đổi observed share.
- So sánh routing decision với backend attempts.
- Kiểm tra log và trace để tìm nguyên nhân.
- Xác nhận dashboard không che khuất lỗi Canary do retry về Stable.

**Bước 5 – Kiểm tra lỗi và rollback**

- Tạo lỗi có kiểm soát trên Canary.
- Xác nhận error rate và retry metrics theo version tăng.
- Dừng tăng traffic hoặc chuyển desired weight về 0%.
- Xác minh route config, endpoint và backend logs đã trở lại Stable.
- Kiểm tra request đang mở và connection dài theo chính sách drain.

### Phiếu ghi nhận

| Nội dung | Kết quả cần ghi |
|---|---|
| Release | Stable/Canary version, image digest, release ID |
| Desired routing | Weight, route, cơ chế phân bổ |
| Observed share | Request count và tỷ lệ từng version |
| Điểm đo | Gateway decision, backend attempt hay logical operation |
| Retry/fallback | Số lượng, nguyên nhân và upstream cuối cùng |
| Session/connection | Affinity, connection reuse và drain |
| Error/latency | 4xx/5xx, timeout, p95/p99 theo version |
| Tracing | Trace ID, route, upstream và version |
| Sai lệch | Chênh lệch tuyệt đối/tương đối và cửa sổ đo |
| Quyết định | Continue / Hold / Rollback và bằng chứng |

## 13. Tiêu chí hoàn thành

Một lần điều phối traffic được kiểm chứng khi nhóm vận hành chứng minh được:

- Desired weight và observed traffic share được ghi nhận riêng.
- Mỗi request có thể xác định route, upstream và phiên bản xử lý.
- Gateway logs và backend telemetry có thể đối chiếu qua request ID hoặc trace ID.
- Request count, error rate, latency và retry được phân tích theo version.
- Synthetic, shadow và internal traffic được tách khỏi user traffic khi tính share.
- Sticky session, connection reuse, retry và fallback được tính đến.
- Sai lệch được đánh giá trong cửa sổ đủ lớn và có xem xét tính độc lập của mẫu.
- Kubernetes endpoint hoặc cloud target health được kiểm tra cùng với traffic thực tế.
- Có cảnh báo cho route sai, traffic bất thường và telemetry thiếu.
- Quyết định tăng traffic, giữ nguyên hoặc rollback có bằng chứng từ data plane.

Điều phối lưu lượng chỉ được xác nhận khi cấu hình mong muốn khớp với hành vi thực tế trong giới hạn đã định. Metrics cho biết xu hướng, logs chỉ ra upstream và kết quả từng request, còn traces nối các bước xử lý xuyên service. Khi ba nguồn dữ liệu này cùng mang version và release ID, nhóm vận hành có thể xác minh bản phát hành đang nhận traffic nào, phát hiện sai lệch và đưa ra quyết định an toàn.
