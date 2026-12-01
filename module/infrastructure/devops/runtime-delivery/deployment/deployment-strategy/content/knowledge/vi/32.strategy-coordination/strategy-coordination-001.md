# Kết hợp Blue-Green với Canary trước khi chuyển toàn bộ lưu lượng

> **Phạm vi bài học:** Phối hợp chiến lược triển khai trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. Bài học hướng dẫn dùng Blue-Green để chuẩn bị hai môi trường độc lập và dùng Canary để chuyển traffic từng phần sang môi trường Green trước khi cutover hoàn toàn. Người học thực hành chuẩn bị candidate, kiểm tra riêng, định tuyến theo tỷ lệ, quan sát health/business metrics, tăng traffic theo gate, giữ Blue làm đường quay lui và xử lý rollback/roll-forward an toàn trên Kubernetes hoặc cloud.

## 1. Vì sao kết hợp Blue-Green với Canary?

Blue-Green và Canary giải quyết hai khía cạnh khác nhau của một lần phát hành:

- **Blue-Green** tổ chức hai môi trường hoặc hai pool có thể phục vụ cùng một ứng dụng. Blue là bản ổn định hiện tại; Green là bản mới được chuẩn bị song song.
- **Canary** quy định cách đưa bản mới tiếp xúc với production traffic theo từng bước nhỏ, quan sát kết quả rồi mới tăng tỷ lệ.

Khi kết hợp, Green được triển khai và kiểm tra trước trong khi Blue tiếp tục phục vụ. Sau đó routing layer gửi một tỷ lệ nhỏ request đến Green, ví dụ 5%. Nếu các gate đạt, tỷ lệ tăng dần 10%, 25%, 50% và cuối cùng 100%. Blue vẫn được giữ trong rollback window để có thể nhận lại traffic nếu Green phát sinh regression.

~~~text
                    Production traffic
                           |
                           v
                  Load Balancer / Gateway
                           |
                   Weighted routing
                     /           \
                    /             \
             Blue environment   Green environment
              stable version    candidate version
                  95%                 5%
                    |                 |
                    +--------+--------+
                             |
                     Versioned telemetry
                             |
                 Health + business guardrails
                             |
                  Hold / Promote / Roll back
~~~

Kết hợp hai chiến lược giúp giảm blast radius trong giai đoạn đầu, đồng thời giữ sẵn một môi trường ổn định để failback. Đổi lại, tổ chức phải vận hành hai pool song song, quản lý routing có chủ đích và bảo đảm dữ liệu tương thích giữa các phiên bản.

## 2. Phân biệt topology Blue-Green và policy Canary

Không nên coi Blue-Green và Canary là hai tên gọi cho cùng một kỹ thuật.

| Khía cạnh | Blue-Green | Canary |
| --- | --- | --- |
| Câu hỏi chính | Có những môi trường nào sẵn sàng phục vụ? | Bản mới nhận bao nhiêu traffic và tăng khi nào? |
| Thành phần | Blue pool và Green pool | Stable và candidate traffic share |
| Thời điểm kiểm thử | Green có thể được test riêng trước production traffic | Candidate được quan sát khi nhận một phần traffic |
| Routing | Cutover giữa hai pool | Weighted routing theo từng nấc |
| Rollback | Route về pool Blue còn giữ lại | Giảm candidate weight về 0 hoặc mức an toàn |
| Chi phí | Có thể cần hai môi trường cùng tồn tại | Phụ thuộc cách bố trí candidate và capacity |
| Rủi ro chính | Hai môi trường không tương thích state/config | Candidate sample nhỏ hoặc routing không đại diện |

Blue-Green có thể dùng cutover một lần từ Blue sang Green. Canary có thể dùng cùng một pool và routing policy mà không cần hai môi trường đầy đủ. Khi kết hợp, Blue-Green cung cấp hai pool; Canary là cách chuyển traffic từ Blue sang Green.

Để đặt lựa chọn này trong toàn bộ nhóm chiến lược triển khai:

| Chiến lược | Downtime | Tài nguyên | Blast radius và rollback |
| --- | --- | --- | --- |
| Recreate | Có thể có downtime trong lúc thay toàn bộ instance | Thấp hơn vì không cần giữ hai pool ứng dụng | Đơn giản nhưng thời gian phục hồi phụ thuộc khởi động lại; rollback có thể cần triển khai lại bản cũ |
| Rolling Update | Thường giảm downtime nếu còn đủ replica healthy | Cần surge/headroom trong lúc hai version cùng tồn tại | Thay theo batch; rollback qua rollout revision, cần mixed-version compatibility |
| Blue-Green cutover | Thấp nếu Green đã sẵn sàng và routing chuyển nhanh | Cao hơn do chuẩn bị hai môi trường | Cutover nhanh, Blue có thể giữ làm failback target; blast radius lớn hơn nếu chuyển 100% ngay |
| Blue-Green + Canary | Giảm rủi ro ban đầu bằng cách tăng traffic từng nấc | Cao do hai pool và thời gian overlap/rollback | Candidate chỉ nhận một phần traffic lúc đầu; cần routing, metrics và rollback window rõ |

### 2.1. Trình tự khái niệm

1. Blue tiếp tục nhận toàn bộ traffic.
2. Provision Green từ artifact/config mới.
3. Kiểm tra Green qua private route, tagged URL hoặc test endpoint.
4. Chuyển một phần traffic production sang Green.
5. Quan sát và tăng weight theo quality gate.
6. Chuyển 100% traffic sang Green.
7. Giữ Blue trong rollback window.
8. Retire Blue khi điều kiện kết thúc đã đạt.

### 2.2. Khi nào không cần kết hợp?

Nếu release rất nhỏ, ít rủi ro và rollback đơn giản, một Rolling Update hoặc Blue-Green cutover có thể đủ. Nếu không thể duy trì hai pool do chi phí/capacity, có thể dùng Canary trên một fleet với surge capacity hoặc routing theo version. Chọn phương án theo availability, blast radius, dữ liệu, RTO và năng lực quan sát.

## 3. Mô hình hai môi trường và luồng traffic

Một thiết kế cơ bản có các thành phần:

- **Blue:** phiên bản đang phục vụ, có health và baseline metrics.
- **Green:** candidate được provision từ artifact bất biến.
- **Routing layer:** Load Balancer, API Gateway, service mesh hoặc edge proxy.
- **Release controller/pipeline:** đặt traffic weight và kiểm tra gate.
- **Observability:** phân biệt request do Blue và Green xử lý.
- **Shared state:** database, cache, queue, object storage và external services.
- **Rollback plan:** điều kiện đưa traffic về Blue và cách xử lý state đã phát sinh.

~~~text
                         Release pipeline
                                |
                       Deploy Green candidate
                                |
                   Preflight / warm-up / smoke
                                |
                                v
Client ---> Gateway / Load Balancer <--- Metrics
                    |
             +------+------+
             |             |
          Blue pool     Green pool
          release A     release B
             |             |
             +------+------+
                    |
           Shared DB / Cache / Queue
                    |
           Events / audit / side effects
~~~

Hai pool có thể dùng chung database hoặc dùng state riêng với replication. Dùng chung giúp tránh nhân đôi stateful infrastructure nhưng đòi hỏi schema/event compatibility. Tách riêng tăng isolation nhưng tạo thêm vấn đề đồng bộ, consistency, write ownership và chi phí.

### 3.1. Xác định ownership của từng thành phần

Trước release, ghi rõ:

- Ai quản lý Blue/Green resource?
- Routing weight được điều khiển ở gateway, service mesh hay provider?
- Pipeline nào có quyền thay weight?
- Database migration do job riêng hay application startup thực hiện?
- Worker/queue consumer nào đang active?
- Ai có quyền quyết định promote, hold hoặc rollback?
- Ai xác nhận đủ điều kiện retire Blue?

Không để hai pipeline hoặc operator cùng thay traffic weight của một service mà không có concurrency control.

## 4. Quy trình release kết hợp từ đầu đến cuối

Một release thường chia thành các giai đoạn:

### Giai đoạn A — Chuẩn bị

- Khóa commit và build artifact.
- Scan/test, ghi image digest hoặc package checksum.
- Chuẩn bị config revision và secret reference.
- Kiểm tra schema, event và cache compatibility.
- Xác định traffic steps, sample size, observation window và stop conditions.
- Xác nhận capacity, quota và rollback target.

### Giai đoạn B — Tạo Green

- Provision pool Green.
- Bootstrap runtime và agent.
- Deploy đúng artifact digest.
- Chạy preflight, readiness và warm-up.
- Kiểm tra dependency và synthetic transaction an toàn.
- Xác nhận Green có thể nhận traffic dự kiến.

### Giai đoạn C — Canary

- Đặt weight ban đầu nhỏ.
- Theo dõi candidate so với Blue.
- Giữ tỷ lệ nếu thiếu thời gian hoặc sample.
- Tăng weight khi operational và business gates đạt.
- Dừng ngay khi safety guardrail fail.

### Giai đoạn D — Cutover và giữ rollback

- Đặt Green 100%, Blue 0% traffic mới.
- Chờ connection/request cũ drain theo policy.
- Xác minh request mới đi vào Green.
- Giữ Blue theo rollback window.
- Chỉ retire Blue sau khi đủ evidence và approval.

~~~text
Build / scan / approve
          |
          v
Provision Green (0% production)
          |
          v
Preflight + warm-up + smoke
          |
          v
Canary 1-5%
          |
          v
Observe health + business signals
          |
       +--+--------------------+
       |                       |
     Gate fail              Gate pass
       |                       |
       v                       v
Blue 100% / Green 0%       Increase weight
       |                       |
   Investigate             10% -> 25%
                               |
                           Observe
                               |
                           50% -> 100%
                               |
                         Keep Blue reserve
                               |
                         Retire after window
~~~

Các tỷ lệ chỉ là ví dụ. Một service thanh toán có thể cần bước nhỏ và gate nghiêm ngặt; một service ít state có thể tăng nhanh hơn sau khi có đủ bằng chứng.

## 5. Chọn traffic routing layer

Traffic có thể được chia ở nhiều lớp. Phải xác định chính xác lớp nào đang quyết định request đi vào Blue hay Green.

| Lớp | Cách triển khai | Điều cần kiểm tra |
| --- | --- | --- |
| Cloud Load Balancer | Weighted target groups/backends | Weight semantics, health check, connection draining |
| API Gateway | Stage/route canary hoặc integration weight | Tỷ lệ request, retry, auth và cache |
| Service mesh | Weighted route giữa subset/version | Sidecar, subset labels, mTLS và telemetry |
| Kubernetes Gateway/Ingress | Controller-specific traffic policy | Tính năng phụ thuộc implementation |
| DNS | Weighted records | DNS cache/TTL, resolver behavior, không phù hợp cutover tức thì |
| Application router | Header/cookie/cohort routing | Session affinity, trust boundary và fallback |

Không giả định Kubernetes Service tiêu chuẩn tự hỗ trợ weighted traffic giữa hai Deployment. Service selector thông thường chọn tập Pod theo label; chia tỷ lệ theo version cần controller/gateway/service mesh hỗ trợ hoặc một routing layer riêng.

### 5.1. Chọn một lớp điều khiển chính

Nếu API Gateway chia 10% traffic sang Green và service mesh bên trong lại chia 10% sang một subset khác, tỷ lệ thực tế có thể không như người vận hành tưởng. Vẽ toàn bộ đường đi và ghi weight tại từng lớp.

### 5.2. Routing theo request hay connection?

Một số hệ thống áp dụng weight cho mỗi HTTP request; một số quyết định ở cấp connection, session hoặc backend selection. Với WebSocket, gRPC stream và long-lived connection, thay weight có thể chỉ ảnh hưởng kết nối mới. Cần drain connection cũ và kiểm tra thời gian propagation trước khi đánh giá traffic split.

## 6. Ví dụ weighted routing trên Kubernetes với Istio

Ví dụ dưới đây giả định cluster đã cài Istio, workload có sidecar phù hợp và một Kubernetes Service chung tên checkout chọn Pod của cả Blue và Green. Label track phân biệt hai subset.

DestinationRule khai báo hai subset:

~~~yaml
apiVersion: networking.istio.io/v1beta1
kind: DestinationRule
metadata:
  name: checkout
  namespace: production
spec:
  host: checkout.production.svc.cluster.local
  subsets:
    - name: blue
      labels:
        track: blue
    - name: green
      labels:
        track: green
~~~

VirtualService bắt đầu với Blue 95% và Green 5%:

~~~yaml
apiVersion: networking.istio.io/v1beta1
kind: VirtualService
metadata:
  name: checkout
  namespace: production
spec:
  hosts:
    - checkout.example.com
  gateways:
    - checkout-gateway
  http:
    - route:
        - destination:
            host: checkout.production.svc.cluster.local
            subset: blue
            port:
              number: 8080
          weight: 95
        - destination:
            host: checkout.production.svc.cluster.local
            subset: green
            port:
              number: 8080
          weight: 5
~~~

Pod template của Deployment Blue cần label track: blue; Green cần track: green. Kubernetes Service chọn cả hai pool bằng label app: checkout. Istio dùng DestinationRule subset để chọn version. Cấu hình Gateway, host, port, namespace và mTLS phải khớp với cluster thực tế.

### 6.1. Tăng weight

Khi gate đạt, cập nhật VirtualService theo các nấc:

| Giai đoạn | Blue | Green |
| --- | ---: | ---: |
| Candidate test riêng | 100% | 0% |
| Canary 1 | 95% | 5% |
| Canary 2 | 90% | 10% |
| Canary 3 | 75% | 25% |
| Canary 4 | 50% | 50% |
| Cutover | 0% | 100% |

Mỗi lần cập nhật cần đọc lại trạng thái routing đã được controller áp dụng và đối chiếu request thực tế theo version. Không chỉ dựa vào file YAML đã commit.

### 6.2. Giới hạn của ví dụ

Istio là một lựa chọn minh họa. Nếu dùng Gateway API, Ingress controller, cloud load balancer hoặc service mesh khác, cấu hình và semantics có thể khác. Cần kiểm tra tài liệu của implementation và test routing behavior trước production. Kubernetes Service không tự hiểu các weight trên.

## 7. Chuẩn bị Green trước khi nhận production traffic

Green phải được triển khai như một candidate có thể kiểm chứng độc lập:

- Artifact digest/version đúng với release record.
- Config và secret reference đúng environment.
- IAM/workload identity chỉ có quyền cần thiết.
- Network, DNS, TLS và dependency hoạt động.
- Database/event/cache contract tương thích với Blue.
- Startup, readiness và warm-up hoàn tất.
- Synthetic test không gây side effect thật đạt.
- Metrics/logs/traces có release và track metadata.
- Capacity đủ cho traffic sẽ nhận ở nấc tiếp theo.

Không đưa Green vào routing chỉ vì process đã mở port. Readiness cần phản ánh khả năng phục vụ request thật.

### 7.1. Kiểm tra candidate bằng private route

Trước production canary, có thể dùng internal hostname, tagged revision URL hoặc route chỉ dành cho test. Chạy smoke test qua cùng network path và auth policy mà production sẽ dùng, nhưng không để test request tạo đơn hàng/payment thật.

### 7.2. Warm-up và cold start

Nếu Green scale từ zero hoặc vừa tạo, request đầu có thể chậm do image pull, runtime initialization, cache và connection pool. Warm-up trước canary hoặc giữ một mức min capacity phù hợp. Tính cả chi phí warm instance và quota.

## 8. Chọn traffic steps và observation window

Tỷ lệ traffic nhỏ giảm blast radius nhưng sample tích lũy chậm. Tỷ lệ lớn thu thập bằng chứng nhanh hơn nhưng tăng impact nếu candidate lỗi.

Ví dụ service nhận 10.000 request mỗi giờ:

| Green weight | Request kỳ vọng mỗi giờ |
| ---: | ---: |
| 1% | 100 |
| 5% | 500 |
| 10% | 1.000 |
| 25% | 2.500 |
| 50% | 5.000 |

Đây là kỳ vọng, không phải số request chính xác. Traffic thay đổi theo route, region, giờ cao điểm và connection reuse.

### 8.1. Hai điều kiện trước khi promote

- **Minimum observation time:** đủ thời gian bao phủ startup, cache warm-up, traffic peak, batch/cron hoặc hành trình nghiệp vụ cần kiểm tra.
- **Minimum sample size:** đủ số request/transaction hợp lệ để đánh giá error, latency và business outcome.

Không promote chỉ vì đã chờ đủ 10 phút nếu Green mới nhận 15 request. Không promote chỉ vì sample lớn nếu chưa qua chu kỳ batch cần thiết.

### 8.2. Chọn bước theo mức rủi ro

- Thay đổi stateless, ít behavior change: có thể dùng bước lớn hơn sau preflight.
- Auth/payment/data path: bắt đầu nhỏ, guardrail nghiêm ngặt.
- Traffic thấp: giữ canary lâu hơn hoặc dùng synthetic/load test bổ sung.
- Request nặng: đánh giá concurrency và downstream load, không chỉ tỷ lệ request.
- Multi-region: có thể canary theo cell/region rồi mới mở rộng.

### 8.3. Không có sample không có nghĩa là không có lỗi

Nếu Green chưa nhận request, metric error bằng 0 không phải bằng chứng PASS. Trạng thái cần là no-data/inconclusive. Giữ weight, tạo traffic test phù hợp hoặc chờ sample đủ.

## 9. Quality gate so sánh Green với Blue

Đặt gate trước khi release để tránh quyết định theo cảm tính.

| Tín hiệu | Cách so sánh | Hành động khi regression |
| --- | --- | --- |
| HTTP 5xx/error ratio | Green so với Blue và baseline | Hold hoặc đưa Green về 0% |
| p95/p99 latency | Cùng route, region và time window | Dừng tăng weight |
| Timeout/retry | Theo version và dependency | Điều tra retry amplification |
| CPU/memory/concurrency | Theo từng pool | Scale hoặc giảm traffic |
| Database errors/pool | Theo version và tổng DB load | Dừng nếu ảnh hưởng dependency |
| Queue lag/DLQ | Theo consumer version | Pause consumer hoặc rollback theo contract |
| Authentication/authorization | Theo route và version | Stop ngay nếu có bypass |
| Business success | Checkout/order/payment outcome | Stop nếu invariant bị vi phạm |
| Duplicate side effect | Order, payment, reservation, event | Stop ngay và đối soát |
| Security signal | Detection/advisory relevant | Escalate theo incident policy |

### 9.1. So sánh candidate với stable cùng thời điểm

Không so Green ở giờ thấp điểm với Blue ở giờ cao điểm. Dùng cùng time window, route, region, request mix và client type. Phân biệt thay đổi do traffic composition với regression của version.

### 9.2. Dùng numerator và denominator

Dashboard cần hiển thị số request và số lỗi cùng tỷ lệ. 0% lỗi trên 20 request không có cùng ý nghĩa với 0% trên 20.000 request. Với business metric, dùng đúng đơn vị phân tích như order, payment intent hoặc tenant.

### 9.3. Safety guardrail có quyền dừng ngay

Duplicate payment, authorization bypass, data corruption hoặc lộ dữ liệu cần dừng canary ngay. Không chờ đủ sample hoặc observation window khi đã có bằng chứng sự cố nghiêm trọng.

## 10. Quan sát đúng pool và version

Mỗi log/metric/trace cần cho biết request được xử lý bởi Blue hay Green.

Metadata gợi ý:

- service;
- release ID;
- application version;
- artifact digest reference;
- deployment color/track;
- environment;
- region/cell;
- route/operation;
- tenant cohort hoặc experiment variant khi phù hợp.

Metric cần theo dõi:

- request count theo track;
- error/timeout/retry;
- p50/p95/p99 latency;
- CPU/memory/network/disk;
- active connections và concurrency;
- database pool usage;
- cache hit/miss;
- queue lag/retry/DLQ;
- business success/failure;
- cost theo pool.

Không dùng user ID, session ID, request ID hoặc trace ID làm metric label cardinality cao. Định danh chi tiết để trong log/trace theo policy.

### 10.1. Tránh aggregate metric che lỗi Green

Nếu Blue chiếm 95% traffic và ổn định, tổng error rate có thể vẫn đẹp dù Green đang lỗi nặng. Dashboard cần tách theo track và hiển thị stable/candidate song song. Cảnh báo cần dựa trên metric candidate cùng safety threshold.

### 10.2. Theo dõi routing thực tế

Đối chiếu cấu hình weight với số request thực tế. Nếu cấu hình 5% nhưng Green nhận 20%, kiểm tra connection affinity, route rule chồng lấn, retry, traffic source và cách provider định nghĩa weight.

## 11. Capacity planning và chi phí hai pool

Blue-Green kết hợp Canary cần tính capacity cho cả hai pool. Green phải đủ sức chịu traffic ở nấc hiện tại và có kế hoạch scale đến 100% khi promote.

Trước khi bắt đầu, kiểm tra:

- Blue đang chịu tải production hiện tại.
- Green có capacity tối thiểu để nhận canary.
- Green có thể scale đến full traffic khi cutover.
- Database/cache/queue chịu được tổng tải của hai version.
- Max replicas/instances, quota và IP capacity đủ.
- Có headroom cho retry, burst và failback.
- Autoscaling policy không tạo cold-start/scale lag vượt RTO.

### 11.1. Không suy ra CPU từ traffic weight

5% request không nhất thiết là 5% CPU. Green có thể xử lý route nặng hoặc tạo nhiều downstream calls hơn. Theo dõi request mix, duration, payload, concurrency và dependency amplification.

### 11.2. Blue sau cutover

Sau khi Green đạt 100%, Blue có thể:

- **Hot reserve:** giữ gần/full capacity để failback nhanh.
- **Warm reserve:** giữ một phần capacity và chứng minh scale-up đáp ứng RTO.
- **Cold reserve:** giữ artifact/config/data cần thiết, compute scale về 0; RTO dài hơn.

Chọn theo RTO, quota, cold-start, warm-up và chi phí. Không retire Blue ngay sau cutover nếu rollback window chưa kết thúc.

### 11.3. Tính chi phí theo giai đoạn

Chi phí tăng thêm đến từ Green trong overlap, Blue reserve sau cutover, routing, telemetry, network, database headroom và stateful dependency. Không mặc định mọi thành phần tăng gấp đôi; phân biệt shared resource và duplicated resource.

## 12. Database compatibility khi hai pool cùng chạy

Trong Canary, Blue và Green cùng phục vụ request và có thể cùng đọc/ghi database. Nếu Green thay đổi schema không tương thích, việc route traffic về Blue có thể khiến phiên bản cũ lỗi.

Dùng chiến lược Expand–Migrate–Contract:

1. **Expand:** thêm cột/bảng/index mới theo hướng backward-compatible.
2. **Deploy compatible code:** Blue và Green đều có thể đọc trạng thái schema chuyển tiếp.
3. **Migrate/backfill:** chuyển dữ liệu theo batch có checkpoint.
4. **Switch behavior:** Green dùng schema/field mới sau khi đã kiểm tra.
5. **Observe:** xác minh dữ liệu và query.
6. **Contract:** chỉ xóa field cũ sau khi Blue không còn là rollback target và retention window kết thúc.

Không thực hiện destructive migration trước khi xác nhận không còn version cũ cần truy cập dữ liệu.

### 12.1. Blue-Green không tự tạo database isolation

Hai application pool có thể cùng dùng một database. Nếu cần database riêng, phải thiết kế replication, write ownership, consistency, conflict resolution và cutover. Không giả định có thể merge hai tập write độc lập.

### 12.2. Rollback ứng dụng khác rollback dữ liệu

Chuyển traffic về Blue không xóa record Green đã ghi. Không chạy down migration mù quáng. Đối soát data, event và external side effect trước khi quyết định compensation hoặc forward migration.

## 13. Queue, background job và external side effect

HTTP routing có thể đưa Green về 0% nhưng worker Green vẫn chạy queue hoặc cron job. Cần quản lý riêng:

- Consumer group và worker version.
- Event schema backward compatibility.
- Idempotency key và inbox/deduplication.
- Outbox event ID và replay behavior.
- Job ownership/lease.
- Scheduled job leader hoặc singleton lock.
- Retry/DLQ và message visibility timeout.
- Payment, email, webhook và provisioning side effects.

Nếu Blue và Green cùng consume một queue, phải xác định đây là active-active có chủ đích hay chỉ một pool được phép consume. Khi rollback, pause/drain consumer Green theo policy và bảo đảm Blue có thể đọc event đã phát sinh.

### 13.1. Idempotency xuyên version

Request đầu có thể được xử lý bởi Green, retry lại đi vào Blue. Cả hai version cần dùng cùng business operation ID và idempotency store/contract. Không gắn color/version vào key theo cách khiến cùng một thao tác thành hai key khác nhau.

### 13.2. Không rollback side effect bằng cách đổi route

Một payment đã capture hoặc webhook đã gửi không biến mất khi Green về 0%. Reconcile với provider/consumer và dùng compensation có audit nếu cần.

## 14. Session affinity và long-lived connection

Weighted routing có thể phân phối theo request hoặc connection. Nếu user gửi nhiều request, họ có thể đi qua cả Blue và Green. Điều này ảnh hưởng:

- Session lưu trong memory local.
- Cache format.
- Token/cookie schema.
- WebSocket/gRPC stream.
- Multipart upload và long-running request.
- Stateful workflow nhiều bước.

Ưu tiên shared session store và format backward-compatible. Nếu cần sticky routing, xác định assignment unit, TTL, failover behavior và nguy cơ phân phối không đều. Sticky session không thay thế compatibility.

Khi cutover hoặc rollback, dùng connection draining để request đang chạy hoàn tất trong grace period. Theo dõi connection reset và request bị retry.

## 15. Rollback từ Green về Blue

Rollback traffic là hành động route request mới về pool ổn định. Quy trình cơ bản:

1. Dừng tăng weight và giữ nguyên release evidence.
2. Xác nhận Blue vẫn healthy và có capacity.
3. Đặt Green weight về 0%, Blue về 100% theo routing policy.
4. Đọc lại trạng thái routing tại provider/controller.
5. Xác minh request mới đến Blue.
6. Drain connection/in-flight request ở Green.
7. Pause worker/cron Green nếu chúng tạo side effect.
8. Đối soát database, queue và external operations.
9. Giữ Green để điều tra; không xóa evidence.
10. Mở incident/change record và quyết định forward fix.

### 15.1. Thời gian rollback

RTO cần tính cả phát hiện, quyết định, cập nhật route, propagation, connection drain và xác minh business flow. Nếu Blue đã scale down, thêm scale-up, startup và warm-up.

### 15.2. Khi không thể route về Blue

Không route về Blue nếu:

- Blue có lỗ hổng bảo mật chưa được giảm thiểu.
- Green đã ghi schema/event mà Blue không đọc được.
- Blue config/secret/certificate đã hết hiệu lực.
- Blue capacity không đủ và không thể scale trong RTO.
- Blue có regression hoặc dependency lỗi tương tự.

Khi đó, giữ traffic ở path an toàn, disable feature, triển khai forward fix hoặc adapter. Không chọn rollback chỉ vì thao tác routing dễ thực hiện.

## 16. RTO, RPO và rollback window

Đặt mục tiêu phục hồi rõ:

- **RTO:** thời gian tối đa để đưa service về trạng thái phục vụ an toàn, gồm phát hiện, quyết định, route/scale, warm-up, drain và verify.
- **RPO:** mức mất dữ liệu nghiệp vụ có thể chấp nhận. Với write đã commit, ưu tiên giữ và reconcile thay vì xóa.
- **Rollback window:** thời gian giữ Blue sau cutover để phát hiện lỗi trễ và còn khả năng failback.

Rollback window cần bao phủ peak traffic, batch/cron, queue processing, billing/reconciliation và business journey liên quan. Kết hợp minimum observation time với minimum sample size.

Nếu Green đã nhận 100% nhưng chỉ mới qua 5 phút và chưa qua batch job đêm, chưa chắc đủ điều kiện retire Blue. Nếu service stateless, sample lớn và đã qua peak, window có thể ngắn hơn theo policy.

## 17. Tự động hóa traffic progression

Release controller có thể điều khiển các bước weight:

~~~text
weights = [5, 10, 25, 50, 100]

for each weight:
    set_green_weight(weight)
    verify_routing_config_applied()
    wait_for_minimum_observation_window()

    if critical_safety_guardrail_failed:
        set_green_weight(0)
        set_blue_weight(100)
        verify_blue_serving()
        stop_release()

    if sample_size_is_insufficient:
        hold_current_weight()
        continue_observing()

    if operational_and_business_gates_pass:
        continue_to_next_weight()
    else:
        hold_or_rollback()
        stop_release()
~~~

Đây là pseudocode minh họa. Tích hợp thật cần xử lý provider API timeout, eventual consistency, operation ID, retry và trạng thái UNKNOWN.

### 17.1. Đặt weight tuyệt đối

Dùng lệnh “Green = 10%” thay vì “tăng thêm 5%”. Nếu pipeline retry, set tuyệt đối dễ idempotent và tránh tăng weight nhiều lần ngoài ý muốn.

### 17.2. Serialize release

Chỉ một release controller được quyền điều khiển weight của cùng service/environment tại một thời điểm. Dùng concurrency lock/lease và ghi release ID. Nếu runner mất kết nối, reconcile routing state trước khi continuation.

### 17.3. Pause/resume

Có thể pause tại một weight khi thiếu sample hoặc chờ approval. Resume cần xác minh candidate digest, config revision, approval, Blue health, routing state và concurrency lock trước khi tăng tiếp.

## 18. Bảo mật và quyền truy cập trong hai môi trường

Blue và Green cần kiểm soát identity/config rõ ràng:

- Workload identity và IAM role có quyền tối thiểu.
- Secret reference đúng môi trường và có rotation policy.
- Không copy production secret vào test pool nếu không cần.
- Network policy và firewall giới hạn đường truy cập.
- Green có cùng security baseline với Blue.
- Artifact digest/signature/provenance được xác minh.
- Management endpoint và debug route không public.
- Audit ai thay routing weight, promote, rollback hoặc retire pool.
- Không để Green truy cập dữ liệu production vượt quyền cần thiết.

Trong giai đoạn dual-run, cả hai version có thể tạo side effect. Áp dụng idempotency, audit và data access policy giống nhau.

## 19. Multi-region và nhiều cell

Với hệ thống nhiều region/cell, không nhất thiết bật canary toàn cầu cùng lúc. Có thể:

1. Deploy Green trong một cell/region ít rủi ro.
2. Kiểm tra candidate bằng private route.
3. Canary một phần traffic tại cell đó.
4. Quan sát dependency và cross-region behavior.
5. Mở rộng sang cell tiếp theo.
6. Cuối cùng mới tăng traffic ở các region còn lại.

Cần xác định database replication, session routing, regional quota, data residency và failover. Một Green healthy ở region A chưa chứng minh nó hoạt động tốt ở region B có network/dependency khác.

Nếu một region lỗi, routing về Blue cùng region hay chuyển sang Blue ở region khác phải được định nghĩa trước. Không giả định Blue-Green trong một region tự cung cấp disaster recovery đa vùng.

## 20. Runbook phối hợp Blue-Green và Canary

### Trước release

- Chốt release ID, commit, artifact digest và config revision.
- Xác định Blue stable và Green candidate.
- Kiểm tra database/event/cache/session compatibility.
- Chọn routing layer và xác minh weight semantics.
- Định nghĩa traffic steps, minimum time/sample và guardrails.
- Xác nhận Green capacity và Blue rollback reserve.
- Kiểm tra quota, connection limit và downstream capacity.
- Xác nhận worker/cron ownership.
- Ghi rollback/forward plan, RTO/RPO và owner.

### Trong candidate preparation

1. Provision Green.
2. Bootstrap và deploy artifact.
3. Preflight config, secret, network và dependency.
4. Warm-up cache, pool và runtime.
5. Chạy smoke/synthetic test qua private route.
6. Xác nhận target health ổn định.
7. Kiểm tra telemetry theo release/track.

### Trong Canary

1. Đặt Green weight đầu tiên.
2. Xác minh routing đã áp dụng.
3. Theo dõi Blue và Green riêng.
4. Kiểm tra numerator/denominator, sample và business metric.
5. Hold khi thiếu bằng chứng.
6. Stop ngay khi safety guardrail fail.
7. Promote theo nấc đã duyệt.

### Sau cutover

- Đặt Green 100%, Blue 0% traffic mới.
- Drain connection và in-flight request.
- Theo dõi async worker/event path.
- Giữ Blue theo rollback window.
- Xác minh SLI, business invariant và data reconciliation.
- Retire Blue khi đủ gate và owner approval.

### Khi rollback

- Dừng traffic progression.
- Kiểm tra Blue health/capacity/compatibility.
- Đặt Blue 100%, Green 0%.
- Verify route và request thực tế.
- Drain Green và xử lý background work.
- Reconcile side effect/data.
- Giữ Green evidence để điều tra.
- Chọn forward fix nếu Blue không còn an toàn.

## 21. Bài thực hành: Canary trên Green trước khi cutover hoàn toàn

### Mục tiêu

- Tạo Blue stable và Green candidate.
- Kiểm tra Green riêng trước production traffic.
- Chia traffic theo weight.
- So sánh metrics theo version.
- Tăng weight khi quality gate đạt.
- Rollback traffic và kiểm tra side effect.
- Xác định khi nào được retire Blue.

### Điều kiện lab

- Kubernetes sandbox có Istio hoặc cloud Load Balancer hỗ trợ weighted routing.
- Hai Deployment checkout Blue và Green.
- Service/gateway route đến cả hai pool.
- Database/cache/queue sandbox có schema tương thích.
- Dashboard metric/log theo track.
- Synthetic test có thể tạo request an toàn.
- Không dùng production credential hoặc dữ liệu khách hàng thật.

### Thực hành A — Chuẩn bị hai pool

1. Deploy Blue từ release ổn định.
2. Ghi artifact digest, config revision và Pod/instance count.
3. Deploy Green từ candidate digest.
4. Kiểm tra readiness, dependency và warm-up.
5. Chạy smoke test qua private route.
6. Xác nhận Green chưa nhận production traffic.
7. Kiểm tra capacity Green có thể scale đến mức dự kiến.

### Thực hành B — Canary 5%

1. Đặt Blue 95%, Green 5%.
2. Gửi traffic đại diện theo route/region.
3. Quan sát request count, error, p95/p99 và resource.
4. So sánh Green với Blue trong cùng time window.
5. Xác minh sample size và business success.
6. Nếu thiếu mẫu, giữ weight; không promote.

### Thực hành C — Promote theo gate

1. Tăng Green lên 10%.
2. Chờ observation window và kiểm tra gate.
3. Tăng 25%, sau đó 50% khi đạt.
4. Xác minh routing state và traffic thực tế ở từng bước.
5. Tăng 100% sau khi gate cuối đạt.
6. Giữ Blue ở reserve theo rollback window.

### Thực hành D — Rollback drill

1. Đang ở Green 25%, mô phỏng latency hoặc error vượt ngưỡng.
2. Kích hoạt stop condition.
3. Đặt Green 0%, Blue 100%.
4. Xác minh request mới về Blue.
5. Drain Green connections.
6. Pause worker Green nếu có.
7. Đối soát database, event và side effect.
8. Ghi thời gian từ alert đến phục hồi.

### Thực hành E — Data compatibility và retire

1. Cho Green ghi một record tương thích với Blue.
2. Route retry về Blue và xác minh Blue đọc được record.
3. Mô phỏng schema change không tương thích trong lab.
4. Xác nhận rollback không được thực hiện mù quáng.
5. Áp dụng adapter/forward fix hoặc migration tương thích.
6. Kiểm tra batch/queue và business metric.
7. Chỉ retire Blue sau khi rollback window và approval đạt.

### Nhật ký lab

| Giai đoạn | Blue weight | Green weight | Gate | Quyết định |
| --- | ---: | ---: | --- | --- |
| Candidate test | 100% | 0% | Preflight/smoke | Ready |
| Canary 1 | 95% | 5% | Sample + health | Hold/continue |
| Canary 2 | 90% | 10% | Operational metrics | Continue |
| Canary 3 | 75% | 25% | Business guardrails | Continue |
| Canary 4 | 50% | 50% | Capacity + data | Continue |
| Cutover | 0% | 100% | All gates | Keep Blue reserve |
| Rollback drill | 100% | 0% | Recovery verification | Stable |
| Retire | 0% | 100% | Window + approval | Remove Blue |

Các tỷ lệ và kết quả trong bảng là ví dụ. Ghi release ID, digest, config revision, routing config, request counts, metric window, provider/controller operation ID và timestamp.

## 22. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Coi Blue-Green và Canary là cùng một khái niệm | Không xác định rõ topology và traffic policy | Tách môi trường khỏi chiến lược exposure |
| Cho Green nhận traffic trước preflight | Lỗi startup/config ảnh hưởng người dùng | Private smoke, readiness và warm-up |
| Dùng Kubernetes Service mặc định để chia weight | Routing không thực hiện như kỳ vọng | Dùng controller/gateway/mesh hỗ trợ weighted routing |
| Không xác định routing layer chính | Nhiều lớp weight tạo tỷ lệ khó đoán | Vẽ request path và đo từng lớp |
| Chỉ nhìn aggregate metrics | Blue che lỗi Green | Phân đoạn theo track/version |
| Promote khi sample quá nhỏ | Kết luận thiếu bằng chứng | Minimum time và sample gates |
| 5% traffic nhưng candidate thiếu capacity | Throttle/latency và downstream overload | Capacity plan theo request mix |
| Route 100% rồi xóa Blue ngay | Mất đường failback | Giữ Blue trong rollback window |
| Blue không đọc được dữ liệu Green ghi | Rollback ứng dụng gây lỗi dữ liệu | Expand–Migrate–Contract và compatibility test |
| HTTP traffic về 0 nhưng worker Green vẫn chạy | Side effect tiếp tục sau rollback | Pause/drain consumer, cron và job |
| Sticky session giữ traffic lâu ở Green | Canary weight không phản ánh request thực tế | Kiểm tra affinity và connection semantics |
| Hai pipeline cùng thay weight | Release ghi đè routing | Concurrency lock và set weight tuyệt đối |
| Coi 0 error khi không có traffic là PASS | False confidence | No-data/inconclusive state |
| Không tính quota/connection limit | Green hoặc Blue không scale kịp | Preflight quota và dependency headroom |
| Retire Blue trước batch/queue window | Bỏ lỡ lỗi trễ hoặc mất consumer | Rollback window theo chu kỳ nghiệp vụ |
| Rollback về Blue dù Blue không còn an toàn | Khôi phục vulnerability hoặc config lỗi | Forward fix/containment khi cần |

## 23. Tự kiểm tra kiến thức

1. Blue-Green và Canary giải quyết hai khía cạnh nào khác nhau?
2. Vì sao Green cần được provision và kiểm tra trước khi nhận production traffic?
3. Traffic split phải được thực hiện ở lớp nào và cần xác minh điều gì?
4. Vì sao Kubernetes Service mặc định không tự cung cấp weighted routing?
5. Minimum observation time khác minimum sample size như thế nào?
6. Vì sao phải phân đoạn metrics theo Blue/Green?
7. Tại sao 5% traffic không đồng nghĩa 5% CPU hoặc capacity?
8. Vì sao Blue cần được giữ trong rollback window sau khi Green đạt 100%?
9. Điều gì có thể xảy ra nếu Green ghi schema mà Blue không đọc được?
10. Vì sao route Green về 0% không dừng worker hoặc queue consumer?
11. Session affinity và long-lived connection ảnh hưởng Canary ra sao?
12. Những điều kiện nào khiến không thể rollback về Blue?
13. RTO cần tính những bước nào trong failback?
14. Khi nào được retire Blue?
15. Vì sao cần concurrency lock khi tự động tăng traffic weight?

**Gợi ý đối chiếu:** (1) Blue-Green là topology hai môi trường, Canary là policy tăng dần exposure; (2) phát hiện config/dependency/startup lỗi trước user traffic; (3) LB/gateway/mesh/provider hỗ trợ weighted routing và phải kiểm tra semantics/actual traffic; (4) Service selector chọn Pod theo label, không có weight theo version; (5) một là thời gian quan sát, một là số mẫu hợp lệ; (6) aggregate có thể che regression ở candidate; (7) request mix, duration và downstream calls khác nhau; (8) cần đường failback khi phát hiện lỗi trễ; (9) Blue có thể không đọc được state và rollback sẽ gây lỗi; (10) worker/event path độc lập với HTTP route; (11) request cùng user có thể bị phân phối khác version hoặc connection cũ không đổi weight; (12) Blue vulnerable, incompatible data/config, hết secret hoặc thiếu capacity; (13) detect, decide, route/scale, startup/warm-up, drain và verify; (14) hết rollback window, đủ sample/time, data/queue reconciled và owner approval; (15) tránh hai release controller ghi đè routing state.

---

**Nguyên tắc vận hành:** dùng Blue-Green để giữ sẵn môi trường ổn định và Green candidate; dùng Canary để giới hạn rồi tăng dần traffic đến Green theo bằng chứng. Chỉ promote khi health, business, capacity và data compatibility đạt; giữ Blue theo RTO/rollback window; và chỉ retire khi đã xác minh toàn bộ request, worker, dữ liệu và side effect cần thiết.
