# Điều tra tỷ lệ Canary thực tế lệch so với trọng số đã cấu hình

Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, Canary giới hạn mức exposure của phiên bản mới bằng cách chuyển một phần traffic đến candidate, sau đó quan sát error rate, latency, health và kết quả nghiệp vụ trước khi tăng tỷ lệ. Một cấu hình như stable 95% / candidate 5% mô tả **trọng số routing mong muốn** tại một điểm trong hệ thống. Nó không đảm bảo mọi cửa sổ đo, caller group, region hay loại request đều có đúng 5% request thực tế đến candidate.

Khi dashboard cho thấy candidate nhận 8% hoặc chỉ nhận 1% trong khi cấu hình là 5%, nhóm vận hành cần xác định sai lệch đến từ bản chất thống kê, phạm vi đo, session/connection affinity, retry, route rule, endpoint health, phân vùng địa lý, capacity hay telemetry. Nếu chỉ sửa weight theo con số tổng hợp mà chưa hiểu nguyên nhân, nhóm có thể làm candidate nhận nhiều traffic hơn dự kiến, đánh giá sai chất lượng hoặc vô tình tạo thêm tải cho stable.

Bài học này trình bày semantics của weighted routing, cách tính tỷ lệ kỳ vọng và độ dao động thống kê, các nguyên nhân phổ biến khiến observed share lệch desired weight, quy trình điều tra theo từng hop, cách xác minh version thực thi, truy vấn metric/log và runbook xử lý. Người học sẽ thực hành trên Kubernetes service mesh hoặc gateway/cloud routing và xác định khi nào nên tiếp tục, giữ nguyên, giảm exposure hay abort Canary.

## 1. Desired weight và observed traffic share là hai đại lượng khác nhau

Giả sử router được cấu hình stable 95% và candidate 5%. Đây là desired weight tại router. Observed share là tỷ lệ request thực tế được ghi nhận tại một điểm đo cụ thể.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Desired weight | Tỷ lệ/độ ưu tiên được cấu hình tại routing layer | Candidate 5, stable 95 |
| Assigned traffic | Request mà router đã chọn upstream/version | Gateway chọn candidate cho request |
| Observed request share | Tỷ lệ request đến backend version theo telemetry | Candidate nhận 8% request ở backend |
| Completed request share | Tỷ lệ request hoàn tất tại từng version | Candidate hoàn tất 6% do timeout/retry khác nhau |
| Business transaction share | Tỷ lệ giao dịch nghiệp vụ được xử lý bởi version | Candidate xử lý 4% payment attempts hợp lệ |

Các tỷ lệ trên có thể khác nhau vì chúng đo ở những giai đoạn khác nhau. Ví dụ gateway có thể chọn candidate cho 5% request ban đầu, nhưng request lỗi được retry sang stable; khi đó assigned share, backend attempt share và completed share không giống nhau.

### 1.1. Weighted routing thường là tỷ lệ tương đối

Với các weight (w_i), xác suất/tỷ lệ phân phối kỳ vọng cho destination (i) trong một mô hình chọn độc lập theo request là:

\[
p_i=\frac{w_i}{\sum_j w_j}
\]

Với stable weight 95 và candidate weight 5:

\[
p_{candidate}=\frac{5}{95+5}=0.05=5\%
\]

Weight 95/5 không có nghĩa router đảm bảo chính xác 95 request stable và 5 request candidate trong mỗi nhóm 100 request. Nó thường biểu diễn tỷ lệ lựa chọn kỳ vọng hoặc tỷ lệ tương đối theo semantics của sản phẩm routing. Cần đọc tài liệu của gateway, service mesh hoặc cloud platform đang dùng để biết weight được áp dụng theo request, connection, session, invocation hay một đơn vị khác.

### 1.2. Weight không phải cam kết phân phối cho từng caller

Nếu 5% traffic toàn hệ thống được gửi đến candidate, một caller group nhỏ có thể nhận 0%, 10% hoặc 20% trong cửa sổ ngắn do số mẫu ít hoặc do routing affinity. Không suy ra mọi caller, tenant, route hay region đều có tỷ lệ 5% nếu hệ thống không dùng thuật toán phân phối theo từng nhóm đó.

### 1.3. Vị trí của weighted routing trong bốn chiến lược

| Chiến lược | Cách chuyển phiên bản | Có cần weight traffic không? | Điểm cần quan sát |
|---|---|---|---|
| Recreate | Dừng workload cũ rồi khởi động workload mới | Thường không; traffic có thể bị gián đoạn trong lúc chuyển | Endpoint availability, downtime và thời điểm version mới nhận request |
| Rolling Update | Thay Pod theo batch trong cùng workload | Không nhất thiết; Service có thể phân phối đến Pod Ready của cả hai revision | Request share theo version, readiness và mixed-version compatibility |
| Blue-Green | Giữ hai môi trường, sau đó cutover route từ Blue sang Green | Thường là chuyển gần 0/100; có thể dùng weight nếu gateway hỗ trợ gradual cutover | Route active, propagation, in-flight request và observed share sau cutover |
| Canary | Mở candidate theo tỷ lệ nhỏ rồi tăng dần | Có; weight là một trong các cơ chế giới hạn exposure | Desired weight so với assigned/observed share tại đúng routing layer |

Vì vậy, sai lệch weight là vấn đề nổi bật của Canary hoặc Blue-Green có gradual cutover. Với Rolling Update, vẫn nên đo request share theo version nhưng không mặc định replica ratio tương đương request ratio.

## 2. Độ dao động thống kê khi traffic được phân phối ngẫu nhiên

Nếu mỗi request được chọn độc lập với xác suất (p), số request candidate trong (N) request có thể mô hình hóa bằng phân phối nhị thức:

\[
X\sim Binomial(N,p)
\]

Giá trị kỳ vọng và độ lệch chuẩn:

\[
E[X]=Np
\]

\[
SD[X]=\sqrt{Np(1-p)}
\]

Với weight candidate 5%:

| Tổng request trong cửa sổ | Candidate kỳ vọng | Độ lệch chuẩn xấp xỉ | Ý nghĩa |
|---:|---:|---:|---|
| 100 | 5 | 2,18 | Sai lệch vài request là bình thường |
| 1.000 | 50 | 6,89 | Tỷ lệ bắt đầu ổn định hơn nhưng vẫn có dao động |
| 10.000 | 500 | 21,79 | Sai lệch lớn kéo dài cần được điều tra |
| 100.000 | 5.000 | 68,92 | Dao động tương đối nhỏ nếu các request độc lập và cùng scope |

Ví dụ 8 candidate request trong tổng 100 request tương đương 8%, nhưng chưa đủ để kết luận router cấu hình sai. Trong 10.000 request, 800 candidate request so với kỳ vọng 500 là chênh lệch lớn; cần kiểm tra routing và cách đo.

### 2.1. Sai số chuẩn của tỷ lệ

Với tỷ lệ candidate quan sát được \(\hat p=X/N\), sai số chuẩn gần đúng là:

\[
SE(\hat p)=\sqrt{\frac{p(1-p)}{N}}
\]

Ở weight 5% và N=100, sai số chuẩn xấp xỉ 2,18 điểm phần trăm. Ở N=10.000, sai số chuẩn còn khoảng 0,218 điểm phần trăm. Khi N nhỏ, không nên phản ứng với một cửa sổ ngắn bằng cách liên tục chỉnh weight.

Đối với dashboard vận hành, nên hiển thị candidate count, total count, observed share, expected count và khoảng tin cậy. Có thể dùng Wilson interval cho tỷ lệ nhị thức, đặc biệt khi tỷ lệ thấp hoặc sample nhỏ; tránh chỉ dựa vào xấp xỉ normal khi số candidate rất ít.

### 2.2. Điều kiện để dùng mô hình nhị thức

Mô hình trên chỉ phù hợp khi request được chọn gần độc lập, cùng xác suất, cùng routing scope và được đếm đúng tại cùng một điểm đo. Nó không còn mô tả tốt nếu:

- Routing được hash theo client/session/connection.
- Traffic được chia theo region hoặc cohort với tỷ lệ riêng.
- Request có retry/hedging và nhiều upstream attempt.
- Router loại endpoint không khỏe hoặc giới hạn concurrency.
- Một số route không nằm trong rule Canary.
- Cache trả response mà không gọi backend.
- Metric bỏ sót hoặc gắn nhãn version không chính xác.

Khi đó cần phân tầng dữ liệu và kiểm tra semantics của routing thay vì dùng một phép tính thống kê đơn giản.

## 3. Xác định đúng đơn vị traffic đang được đo

Một nguyên nhân rất thường gặp là desired weight và observed share dùng hai mẫu số khác nhau. Trước khi điều tra hạ tầng, hãy thống nhất “một request” nghĩa là gì.

| Đơn vị | Đếm tại đâu | Có thể lệch vì |
|---|---|---|
| Incoming request | CDN, API gateway hoặc edge | Cache, WAF, auth reject, route không thuộc Canary |
| Matched request | Sau khi áp dụng route predicate | Path/method/header/host filter và route priority |
| Assigned upstream request | Router sau khi chọn destination | Retry, failover hoặc request bị hủy sau khi chọn |
| Backend attempt | Tại từng Pod/function/version | Retry có thể tạo nhiều attempt cho một request logic |
| Completed response | Sau khi backend trả kết quả | Timeout, client disconnect, response bị gateway thay thế |
| Unique business transaction | Service nghiệp vụ hoặc event store | Idempotency, duplicate, validation và transaction outcome |
| Bytes/connections/concurrency | Network/runtime | Request size, keep-alive, stream duration và thời gian xử lý khác nhau |

Nếu gateway đo 100.000 incoming request nhưng chỉ 60.000 request khớp route Canary, tỷ lệ candidate phải được so với 60.000 matched request, không phải 100.000 incoming request. Nếu backend đếm retry attempts trong khi gateway đếm request logic, hai tỷ lệ cũng không thể so trực tiếp.

### 3.1. Chọn một metric chính cho routing share

Với HTTP request/response, một định nghĩa thường hữu ích là:

\[
ObservedShare_{candidate}=\frac{MatchedRequestsRoutedToCandidate}{AllMatchedRequests}\times100\%
\]

Đếm tại routing layer sau khi route được chọn, trước khi retry hoặc response completion làm thay đổi số lượng. Song song, theo dõi backend attempts và completed requests để hiểu tác động của retry/lỗi.

Với queue/stream, đơn vị phù hợp có thể là message, batch, partition hoặc invocation. Với serverless alias, cần dùng executed version từ runtime/platform context. Không dùng request count thay cho business transaction count nếu một request tạo nhiều transaction hoặc một transaction phát sinh nhiều request.

## 4. Sơ đồ các điểm có thể làm tỷ lệ thay đổi

Traffic thường đi qua nhiều lớp trước khi đến version:

```mermaid
flowchart LR
    A[Caller] --> B[DNS / CDN / WAF]
    B --> C[API Gateway / Edge Router]
    C --> D[Ingress / Load Balancer]
    D --> E[Service Mesh / Canary Router]
    E --> F[Stable endpoints]
    E --> G[Candidate endpoints]
    F --> H[Application telemetry]
    G --> H
    H --> I[Metrics / Logs / Traces]
```

Một hệ thống có thể áp dụng weight ở gateway, sau đó service mesh lại áp dụng routing rule khác. Nếu cả hai lớp đều split traffic, tỷ lệ cuối cùng có thể là kết quả của nhiều phép phân phối. Ví dụ gateway gửi 10% đến một cluster candidate, rồi mesh trong cluster đó chỉ gửi 50% đến candidate Pod; tỷ lệ candidate thực tế so với toàn bộ incoming request phụ thuộc cách cluster và route được nối với nhau.

Hãy xác định rõ **một routing layer có thẩm quyền** cho lần Canary và ghi nhận các layer còn lại đang forward, filter hay split traffic.

## 5. Nguyên nhân phổ biến khiến observed share lệch desired weight

### 5.1. Traffic chưa khớp route Canary

Weight thường chỉ áp dụng cho request khớp một route cụ thể. Các request khác có thể đi qua stable hoặc route mặc định.

Kiểm tra:

- Host, path, HTTP method, header, query hoặc source match.
- Thứ tự route và rule ưu tiên; rule rộng đứng trước có thể bắt request trước Canary rule.
- Route có áp dụng cho tất cả region, API version và caller group không.
- OPTIONS/preflight, health check, static content và internal route có bị loại khỏi scope không.
- Có route mặc định nào đưa traffic thẳng về stable/candidate không.

Không so candidate share của một route với tổng traffic toàn gateway nếu nhiều route không tham gia Canary.

### 5.2. Session affinity, consistent hash và sticky routing

Một số router giữ client/session ở cùng một backend để duy trì session. Khi đó một caller có thể gửi hàng nghìn request đến candidate hoặc stable sau một lần được gán ban đầu.

Các dạng affinity thường gặp:

- Cookie-based sticky session.
- Source IP hash.
- Consistent hash theo header, tenant hoặc user key.
- Session affinity ở load balancer/service mesh.
- Connection-level balancing thay vì request-level balancing.

Nếu 5% client được gán candidate nhưng mỗi client có số request rất khác nhau, candidate request share có thể lớn hơn hoặc nhỏ hơn 5%. Đây không nhất thiết là lỗi weight; có thể là hệ quả của cách gán cohort.

Với gRPC, WebSocket, HTTP/2 hoặc kết nối keep-alive dài hạn, một connection có thể mang nhiều request/stream. Nếu router quyết định upstream ở thời điểm mở connection, thay đổi weight không phân phối lại các request trên connection đã tồn tại.

### 5.3. Retry, hedging và failover

Một request logic có thể tạo nhiều upstream attempts:

- Gateway retry candidate lỗi sang stable.
- Retry policy thử lại cùng candidate.
- Hedged request gửi đồng thời đến nhiều upstream.
- Failover chuyển request khỏi zone/region hoặc endpoint bị lỗi.
- Client tự retry khi timeout, tạo request mới.

Do đó, gateway logical request share có thể đúng 5% nhưng backend attempt share lại khác. Nếu candidate chậm và bị retry nhiều, candidate attempt count có thể tăng bất thường; nếu candidate lỗi và retry chuyển sang stable, completed share của candidate giảm.

Theo dõi riêng `request_id` logic và `attempt_id` ở log/trace. Không dùng một metric backend request count để suy ra routing probability nếu chưa xử lý retry.

### 5.4. Health check, outlier detection và endpoint eligibility

Router có thể ngừng gửi traffic đến endpoint không khỏe, readiness fail, bị outlier ejection hoặc bị circuit breaker loại khỏi pool. Desired weight vẫn là 5%, nhưng candidate chỉ còn một Pod healthy hoặc không còn endpoint đủ điều kiện.

Kiểm tra:

- Kubernetes Pod Ready condition và EndpointSlice.
- Service mesh health/outlier ejection events.
- Gateway upstream health, circuit breaker và panic threshold.
- Candidate replica count, endpoint count và zone distribution.
- Connection error, timeout, reset và TLS handshake.

Nếu candidate endpoints bị loại, router có thể gửi traffic về stable hoặc trả lỗi tùy cấu hình. Đây là một tín hiệu sức khỏe quan trọng, không nên chỉ sửa weight để bù.

### 5.5. Region, zone và locality routing

Traffic có thể được chia khác nhau theo region/zone do DNS, geo routing, locality preference, failover hoặc node placement. Một dashboard toàn cầu có thể cho thấy 5% trong khi Region A là 12% và Region B là 1%.

Phân tích theo:

- Region/zone của caller và backend.
- Gateway/ingress instance hoặc cluster.
- Locality load balancing và failover state.
- Candidate endpoint availability từng region.
- Traffic weight có được đồng bộ nhất quán giữa các region không.

Không gộp region trước khi xác nhận từng region đã dùng cùng config revision và cùng routing semantics.

### 5.6. Cache và traffic không đến backend

CDN, API gateway hoặc application cache có thể trả response mà không gọi backend. Nếu cache hit ratio khác nhau theo route/caller, backend observed share sẽ khác incoming request share.

Kiểm tra:

- Cache hit/miss theo route, key và version.
- Cache key có bao gồm header/cookie ảnh hưởng version assignment không.
- Response của candidate có bị cache và phục vụ lại cho caller vốn sẽ đến stable không.
- Cache invalidation khi chuyển version.
- Synthetic/health request có đi qua cache hay bypass cache.

Đối với API có response phụ thuộc user/tenant hoặc version, cache key sai có thể gây lộ dữ liệu hoặc trả response từ phiên bản khác. Đây là vấn đề correctness/security, không chỉ là sai lệch tỷ lệ.

### 5.7. Capacity, concurrency và latency khác nhau

Weight ở router không bảo đảm số request hoàn tất hoặc concurrency bằng cùng tỷ lệ. Candidate chậm hơn có thể giữ connection/in-flight request lâu hơn, tạo concurrency share cao dù request arrival share đúng 5%. Candidate bị giới hạn concurrency hoặc connection pool có thể hoàn tất ít request hơn stable.

Phân biệt:

- Arrival/request share.
- In-flight/concurrency share.
- Completed request share.
- CPU/memory/connection share.
- Business transaction share.

Nếu candidate xử lý chậm, cần theo dõi queue, pending requests, timeout, saturation và downstream connection pool. Đừng tăng candidate weight chỉ vì completed request share thấp; điều đó có thể làm overload nặng hơn.

### 5.8. HPA/autoscaling và endpoint count

Autoscaling có thể làm số Pod stable/candidate thay đổi. Nếu routing layer cân bằng đều trong mỗi subset sau khi chọn subset, endpoint count không nhất thiết làm thay đổi subset weight; nhưng nếu chỉ có một load balancer phân phối trên tất cả endpoints hoặc có cấu hình endpoint weighting khác, số lượng Pod có thể ảnh hưởng share.

Kiểm tra router chọn subset trước rồi mới chọn endpoint hay chọn trực tiếp endpoint trên một pool chung. Không giả định 2 candidate Pod và 10 stable Pod sẽ tự động nhận 5%/95% nếu cấu hình chỉ gộp tất cả endpoints vào một Kubernetes Service.

### 5.9. Telemetry thiếu, trễ hoặc gắn nhãn sai

Observed share có thể sai do:

- Một version thiếu metric label hoặc label bị ghi theo alias thay vì version thực thi.
- Logs sampling hoặc metric scrape bỏ sót một số instance.
- Clock skew khiến request nằm ở cửa sổ khác nhau.
- Ingestion lag làm candidate metric đến muộn hơn stable.
- Dashboard gộp series khác route/region/environment.
- Counter reset khi Pod restart hoặc metric bị double count do scrape duplication.
- Một số request bị ghi ở gateway nhưng không có backend trace.

Trước khi kết luận router sai, kiểm tra completeness, freshness và cardinality của telemetry. `No data` không đồng nghĩa 0 request.

## 6. Quy trình điều tra theo thứ tự

### Bước 1 — Ghi lại trạng thái cấu hình

Lưu desired weight, routing resource/version, commit/config revision, timestamp áp dụng, environment, cluster, region và rollout ID. Ghi cả weight ở gateway, ingress, service mesh hoặc alias nếu có nhiều lớp.

Không chỉnh weight liên tục trong lúc điều tra nếu chưa có nguy cơ an toàn tức thời. Mỗi lần thay đổi làm mất baseline và khó xác định thay đổi nào tạo ra kết quả.

### Bước 2 — Chốt phạm vi và mẫu số

Xác định route, method, caller group, region, trigger và loại request được tính. Loại health check, synthetic probe hoặc route ngoài Canary theo quy tắc rõ ràng. Chọn một metric chính ở routing decision point và ghi numerator/denominator.

### Bước 3 — So sánh desired, assigned và observed

Đọc cấu hình controller/router; sau đó so với route decision counter tại gateway và version thực thi ở backend. Nếu gateway assigned 5% nhưng backend observed 8%, tìm retry, attribution hoặc đường traffic bổ sung sau gateway.

### Bước 4 — Xác minh version thực thi

Ghi version/digest từ Pod label, runtime metadata hoặc function execution context. Không suy ra version chỉ từ URL alias hoặc config hiện tại. Kiểm tra một số request mẫu bằng log/trace có correlation ID.

### Bước 5 — Phân tầng theo region, route và caller group

Tính share riêng cho từng region, route, method, caller group và client type. Tìm nhóm có tỷ lệ bất thường; kiểm tra route predicate, sticky session hoặc traffic mix.

### Bước 6 — Kiểm tra affinity và connection reuse

Xác minh cookie affinity, source IP hash, consistent hash, HTTP/2/gRPC connection reuse, WebSocket và keep-alive. So sánh số connection với số request trên từng version.

### Bước 7 — Kiểm tra retry, health và capacity

Đối chiếu logical request với upstream attempts; xem endpoint ejection, readiness, circuit breaker, concurrency, queue, latency và autoscaling events.

### Bước 8 — Xác minh chất lượng telemetry

Kiểm tra label completeness, scrape coverage, ingestion lag, counter reset, clock skew, duplicate series và dashboard filters. Dùng log/trace sample để đối chiếu metric.

### Bước 9 — Thực hiện phép thử có kiểm soát

Nếu chưa rõ nguyên nhân, tạo traffic test có request count đủ lớn, caller group/route xác định và không có retry/affinity không mong muốn. Dùng một route hoặc cohort cô lập, xác nhận observed share tại từng hop.

### Bước 10 — Ghi quyết định

Ghi Promote/Hold/Reduce/Abort cùng bằng chứng, scope, owner, thời điểm và điều kiện tiếp tục. Nếu candidate đang nhận nhiều traffic hơn mức an toàn, giảm exposure bằng cơ chế đã kiểm chứng và xác minh observed traffic sau thay đổi.

## 7. Ví dụ Kubernetes service mesh: weighted routing stable/candidate

Kubernetes Service tiêu chuẩn chọn endpoint trong một Service; nó không cung cấp traffic split theo version với weight 95/5 chỉ bằng cách tạo hai Deployment. Muốn điều khiển tỷ lệ theo version, cần routing layer như service mesh, ingress controller hoặc gateway hỗ trợ weighted destinations.

Ví dụ Istio minh họa hai subset được xác định bằng label `version`:

```yaml
apiVersion: networking.istio.io/v1beta1
kind: DestinationRule
metadata:
  name: checkout-api
  namespace: production
spec:
  host: checkout-api.production.svc.cluster.local
  subsets:
    - name: stable
      labels:
        version: stable
    - name: candidate
      labels:
        version: candidate
---
apiVersion: networking.istio.io/v1beta1
kind: VirtualService
metadata:
  name: checkout-api
  namespace: production
spec:
  hosts:
    - checkout-api.production.svc.cluster.local
  http:
    - match:
        - uri:
            prefix: /checkout
      route:
        - destination:
            host: checkout-api.production.svc.cluster.local
            subset: stable
          weight: 95
        - destination:
            host: checkout-api.production.svc.cluster.local
            subset: candidate
          weight: 5
```

Weights là tỷ lệ tương đối giữa destinations trong route này. Cần kiểm tra:

- Pod stable/candidate có đúng label và Ready không.
- DestinationRule subset selector có khớp Pod thực tế không.
- VirtualService có đúng host, namespace và route match không.
- Có VirtualService/gateway rule khác bắt request trước hoặc forward đến host khác không.
- Sidecar/proxy đã nhận config mới và không có config rejection không.
- Observed traffic được đếm theo destination/version tại proxy hoặc backend.

Đối với Istio, metric proxy có thể cung cấp destination workload/subset tùy telemetry configuration. Hãy xác minh label thực tế của phiên bản Istio và pipeline metrics. Không copy nguyên metric label từ ví dụ vào production mà chưa kiểm tra.

### 7.1. Nếu dùng Gateway API

Gateway API HTTPRoute cũng có thể chia traffic bằng `backendRefs[].weight`. Tỷ lệ thường được tính tương đối giữa các backend có weight; tổng weight không nhất thiết phải là 100, nhưng cấu hình rõ ràng 95/5 giúp dễ đọc.

Ví dụ khái niệm:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: checkout-canary
  namespace: production
spec:
  parentRefs:
    - name: public-gateway
  hostnames:
    - checkout.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /checkout
      backendRefs:
        - name: checkout-stable
          port: 8080
          weight: 95
        - name: checkout-candidate
          port: 8080
          weight: 5
```

Hành vi thực tế phụ thuộc Gateway implementation, policy và health handling. Kiểm tra status/conditions của HTTPRoute và Gateway, controller events, backend health và metric tại dataplane.

## 8. Metric và truy vấn để tính observed share

Tên metric dưới đây là minh họa theo mô hình Prometheus. Thay bằng metric thật và xác minh semantics trước khi sử dụng.

### 8.1. Request count theo version

```promql
sum by (executed_version) (
  increase(http_requests_total{
    service="checkout-api",
    route="checkout",
    environment="production"
  }[10m])
)
```

### 8.2. Tỷ lệ candidate trên tổng request matched

```promql
100 *
sum(increase(http_requests_total{
  service="checkout-api",
  route="checkout",
  executed_version="candidate"
}[10m]))
/
sum(increase(http_requests_total{
  service="checkout-api",
  route="checkout"
}[10m]))
```

Mẫu số phải chứa đúng cùng route/scope với tử số. Nếu có request không gắn `executed_version`, cần truy vấn series thiếu label riêng; không âm thầm loại chúng khỏi mẫu số rồi tuyên bố tỷ lệ chính xác.

### 8.3. Tỷ lệ theo region và caller group

```promql
100 *
sum by (region, caller_group) (
  increase(http_requests_total{
    service="checkout-api",
    route="checkout",
    executed_version="candidate"
  }[10m])
)
/
sum by (region, caller_group) (
  increase(http_requests_total{
    service="checkout-api",
    route="checkout"
  }[10m])
)
```

Kết quả cho biết candidate share theo từng nhóm. Nhóm không có request phải hiển thị `no data`, không hiển thị 0% nếu mẫu số bằng 0.

### 8.4. So sánh routing decision và backend attempt

Nếu gateway phát metric `route_selected_total` và backend phát `http_requests_total`, hãy tính share riêng ở hai điểm:

- Gateway selected share: router đã chọn destination nào?
- Backend observed share: version nào thực sự nhận request?
- Completed share: version nào trả kết quả hoàn tất?

Nếu gateway selected share đúng 5% nhưng backend share 8%, kiểm tra request retry/forwarding sau điểm đo, các gateway khác hoặc label attribution. Nếu gateway selected share đã 8%, kiểm tra route config, rule priority, affinity và cách tính scope tại gateway.

## 9. Structured log để đối chiếu từng request

Một log event hữu ích có thể chứa:

```json
{
  "timestamp": "2026-11-30T10:15:22.481Z",
  "request_id": "req-7f2a",
  "attempt_id": "attempt-2",
  "release_id": "rel-checkout-0042",
  "route": "/checkout",
  "caller_group": "partner",
  "region": "region-a",
  "routing_revision": "route-config-18",
  "desired_candidate_weight": 5,
  "selected_destination": "candidate",
  "executed_version": "v2.5.0",
  "retry_attempt": 2,
  "outcome": "success",
  "duration_ms": 240
}
```

`request_id` giữ nguyên qua retry của cùng request logic; `attempt_id` khác nhau cho từng upstream attempt. Không đưa request ID hoặc user ID vào metric label vì cardinality cao; chúng phù hợp hơn trong log/trace có kiểm soát truy cập.

Nếu gateway không thể truyền release ID hoặc desired weight đến backend, giữ mapping giữa routing revision và release record ở telemetry pipeline. Không yêu cầu ứng dụng tự khai báo version theo alias nếu runtime có thể cung cấp version thực thi chính xác hơn.

## 10. Tình huống thực hành: cấu hình 5% nhưng observed share là 8%

Giả sử trong 10 phút, route `/checkout` có 10.000 matched request. Cấu hình VirtualService là stable 95, candidate 5. Dashboard backend cho thấy:

| Version | Backend requests | Observed share |
|---|---:|---:|
| Stable | 9.200 | 92% |
| Candidate | 800 | 8% |
| Tổng | 10.000 | 100% |

Ở 10.000 request, candidate kỳ vọng khoảng 500 request và độ lệch chuẩn khoảng 21,8 nếu chọn độc lập theo request. 800 request cao hơn kỳ vọng khoảng 13,8 độ lệch chuẩn; không nên giải thích là dao động ngẫu nhiên thông thường nếu mẫu số và mô hình đã đúng.

Quy trình điều tra:

1. **Xác nhận scope:** dashboard chỉ tính `/checkout`, production, cùng region và cùng 10 phút; loại health check và route không tham gia Canary.
2. **Kiểm tra gateway counter:** gateway selected share thực tế là 5,1%, gần desired weight.
3. **Đối chiếu backend attempts:** backend candidate ghi 800 attempts nhưng gateway selected chỉ ghi khoảng 510 request candidate.
4. **Kiểm tra retry:** trace cho thấy candidate timeout ở một nhóm request; gateway retry sang candidate thêm một lần trước khi fallback stable. Backend metric đếm cả hai attempts.
5. **Tính lại logical request share:** theo request ID duy nhất ở gateway, candidate được chọn ban đầu 510/10.000 = 5,1%; backend attempt share không phải routing share.
6. **Đánh giá chất lượng candidate:** candidate timeout cao ở caller group `partner`; dù initial routing share đúng, retry làm tăng tải và latency.
7. **Quyết định:** giữ hoặc giảm candidate weight theo hard guardrail, sửa timeout/downstream behavior và retry policy, sau đó chạy lại Canary.

Nếu gateway selected share cũng là 8%, điều tra tiếp route predicate, sticky session, hash distribution, config revision và các router khác. Không áp dụng kết luận về retry cho mọi trường hợp; dùng metric tại từng hop để xác định chính xác điểm sai lệch xuất hiện.

## 11. Phân biệt sai lệch do affinity với sai lệch do cấu hình

Một bài test đơn giản có thể giúp phân biệt:

| Thử nghiệm | Kết quả gợi ý | Hướng điều tra |
|---|---|---|
| Gửi nhiều request từ một client/session | Tỷ lệ lệch mạnh nhưng nhiều client độc lập gần 5% | Sticky session hoặc connection affinity |
| Mở nhiều connection mới, mỗi connection ít request | Tỷ lệ gần weight hơn | Connection-level routing/keep-alive |
| Gửi traffic cân bằng theo caller group | Một nhóm lệch lớn | Hash key, route rule hoặc caller cohort |
| Gửi cùng route qua từng region | Chỉ một region lệch | Config drift, locality hoặc endpoint health |
| So gateway selection với backend version | Gateway đúng, backend lệch | Retry, forwarding, label hoặc route ở hop sau |
| Tăng sample size nhưng tỷ lệ vẫn lệch ổn định | Không phải dao động ngẫu nhiên đơn thuần | Cấu hình, affinity, health hoặc measurement |

Nếu muốn phân phối theo request độc lập, xem xét giảm sticky behavior cho route Canary nếu không phá session semantics. Nếu cần cohort ổn định, hãy chấp nhận tỷ lệ theo caller/session có thể khác request share và đánh giá riêng theo cohort.

## 12. Xử lý khi observed share thấp hơn desired weight

Candidate có thể nhận ít traffic hơn cấu hình vì:

- Candidate endpoints chưa Ready hoặc bị outlier ejection.
- Route predicate chỉ khớp một phần traffic.
- Một số region chưa nhận config mới.
- Sticky session giữ nhiều client cũ ở stable.
- Connection reuse khiến weight mới chỉ áp dụng với connection mới.
- Candidate bị giới hạn concurrency hoặc upstream connection pool.
- Candidate request timeout và retry/failover sang stable.
- Cache hoặc gateway policy bypass candidate.
- Telemetry không ghi nhận đủ candidate version.

Đừng tự động tăng weight để bù. Nếu candidate ít traffic vì health hoặc capacity, tăng weight có thể làm tình trạng xấu hơn. Trước tiên xác định candidate có đủ endpoint healthy, capacity và quyền nhận traffic hay không.

Nếu mục tiêu là kiểm thử candidate với một sample tối thiểu, có thể tăng thời gian quan sát hoặc dùng controlled test cohort. Chỉ tăng exposure khi health và hard guardrail đạt.

## 13. Quyết định vận hành: Go, Hold, Reduce hoặc Abort

| Trạng thái | Khi dùng | Hành động |
|---|---|---|
| GO/PROMOTE | Observed share phù hợp với semantics, đủ mẫu, health/quality đạt | Tăng weight theo checkpoint và ghi config revision mới |
| HOLD | Sample nhỏ, telemetry stale, config propagation chưa hoàn tất hoặc nguyên nhân lệch chưa rõ | Giữ weight, không mở rộng, tiếp tục thu thập evidence |
| REDUCE | Candidate đang nhận traffic vượt mức an toàn hoặc có dấu hiệu regression nhưng chưa cần dừng toàn bộ | Giảm weight/đóng cohort theo runbook và xác minh observed share sau thay đổi |
| ABORT | Hard guardrail vi phạm, dữ liệu/side effect nguy hiểm, security issue hoặc candidate gây outage | Đưa candidate về 0%/route an toàn theo cơ chế đã kiểm chứng, mở incident và xác minh |

Quyết định cần dựa trên cả traffic share và chất lượng candidate. Một tỷ lệ đúng 5% không chứng minh candidate khỏe; một tỷ lệ 8% cũng không tự động chứng minh lỗi router nếu metric đang đếm retry attempts.

### 13.1. Khi giảm candidate weight về 0%

Đặt candidate weight về 0 là một thay đổi desired state. Nó không nhất thiết làm mọi request đang chạy lập tức chuyển về stable:

- Request/in-flight attempt đã được gửi đến candidate có thể tiếp tục.
- Connection hoặc session sticky có thể tồn tại.
- Config cần thời gian propagate đến mọi router/region.
- Retry policy có thể tiếp tục chọn candidate nếu route khác còn hiệu lực.
- Cache hoặc DNS có thể giữ đường đi cũ tùy kiến trúc.

Sau khi đặt 0%, kiểm tra route config đã được nhận, backend candidate request rate về mức dự kiến, endpoint/connection đã drain và không còn route khác gửi traffic đến candidate. Nếu cần chặn khẩn cấp, dùng kill switch/deny route đã được thử nghiệm, không chỉ dựa vào một con số weight.

## 14. Runbook điều tra tỷ lệ Canary lệch

### Thu thập bằng chứng

1. Ghi release ID, rollout ID, routing revision, desired weights và thời gian áp dụng.
2. Chốt route, method, region, caller group và định nghĩa request logic.
3. Lấy request count tại edge, gateway selection, backend attempt và completed response.
4. Đối chiếu executed version/digest ở backend.
5. Lấy retry, timeout, failover và attempt count.
6. Lấy endpoint health, readiness, ejection, concurrency và capacity.
7. Kiểm tra sticky session, hash key, HTTP/2/gRPC/keep-alive và cache.
8. Kiểm tra metric freshness, missing labels, scrape coverage và dashboard filter.

### Khoanh vùng

- Nếu gateway selection sai: kiểm tra route rule, weight, precedence, config propagation và router instances.
- Nếu gateway selection đúng nhưng backend attempts sai: kiểm tra retry, forwarding, route ở hop sau và version attribution.
- Nếu lệch theo region: kiểm tra locality, region config, failover và endpoint health.
- Nếu lệch theo caller/session: kiểm tra affinity, hash key, connection reuse và traffic mix.
- Nếu chỉ metric sai: kiểm tra telemetry pipeline, labels, counter reset, sampling và query denominator.

### Phục hồi

1. Giữ hoặc giảm exposure tùy mức rủi ro; không promote khi chưa rõ sai lệch.
2. Nếu có hard failure, abort candidate theo emergency route procedure.
3. Sửa đúng nguyên nhân: route rule, retry, health, affinity, capacity hoặc telemetry.
4. Chạy controlled test với sample đủ và scope xác định.
5. Xác nhận desired weight, gateway selection và backend observed share phù hợp semantics.
6. Mở lại Canary theo checkpoint nhỏ; ghi decision và evidence.

### Đóng incident

- Ghi nguyên nhân gốc và điểm đầu tiên xuất hiện sai lệch.
- Lưu desired/observed counts, denominator, time window và confidence.
- Ghi các thay đổi routing/retry/health/affinity đã thực hiện.
- Xác minh stable/candidate version và traffic thực tế sau phục hồi.
- Tạo action item về dashboard, alert, config validation hoặc test automation.

## 15. Những anti-pattern cần tránh

- **So sánh khác mẫu số:** lấy incoming traffic chia với backend attempts.
- **Kết luận từ sample nhỏ:** coi 8% trên 100 request là lỗi chắc chắn.
- **Chỉ xem dashboard toàn cầu:** bỏ qua region/caller/route có tỷ lệ bất thường.
- **Dùng alias thay executed version:** gắn request theo config hiện tại dù request chạy ở version khác.
- **Bỏ qua retry:** đếm nhiều attempts như nhiều request logic.
- **Không kiểm tra sticky connection:** thay weight nhưng giữ connection lâu dài.
- **Dùng một Kubernetes Service cho cả hai version mà không có routing layer:** kỳ vọng Service tự phân phối 95/5.
- **Tăng weight để bù candidate share thấp:** trong khi candidate bị health ejection hoặc thiếu capacity.
- **Giảm weight nhưng không xác minh propagation:** một số router vẫn gửi traffic theo config cũ.
- **Đặt candidate về 0 nhưng quên route khác:** preview/header/region rule vẫn gửi request vào candidate.
- **Chỉ nhìn request count:** bỏ qua concurrency, bytes, latency và business transactions.
- **Sửa weight liên tục khi chưa ghi evidence:** làm mất baseline và khó truy nguyên.

## 16. Checklist điều tra Canary traffic share

### Desired routing và scope

- [ ] Ghi desired weight, routing revision, release ID và thời điểm áp dụng.
- [ ] Xác định router/layer thực sự thực hiện traffic split.
- [ ] Xác định route, method, host, region, caller group và request type thuộc Canary.
- [ ] Thống nhất denominator: incoming, matched, assigned, attempts hay completed requests.
- [ ] Kiểm tra route precedence, fallback và các routing rule khác.

### Observed traffic và thống kê

- [ ] Đếm candidate/stable tại cùng một điểm đo và cùng cửa sổ thời gian.
- [ ] Hiển thị numerator, denominator, expected count và observed share.
- [ ] Đánh giá độ dao động thống kê theo sample size.
- [ ] Hiển thị khoảng tin cậy hoặc trạng thái sample insufficient.
- [ ] Phân tầng theo region, route, caller group và client type.
- [ ] Xác minh executed version bằng runtime/backend metadata.

### Nguyên nhân hạ tầng và ứng dụng

- [ ] Kiểm tra sticky session, hash, keep-alive, HTTP/2, gRPC và WebSocket.
- [ ] Đối chiếu logical request với retry/hedged/failover attempts.
- [ ] Kiểm tra Pod readiness, EndpointSlice, outlier ejection và circuit breaker.
- [ ] Kiểm tra region/locality routing, cache hit và endpoint count.
- [ ] Theo dõi concurrency, latency, queue, throttling và downstream saturation.
- [ ] Kiểm tra HPA/autoscaling và cách router chọn subset/endpoint.

### Telemetry và quyết định

- [ ] Kiểm tra missing version labels, ingestion lag, scrape coverage và counter reset.
- [ ] Đối chiếu metric với gateway logs, backend logs và traces.
- [ ] Ghi Promote/Hold/Reduce/Abort cùng reason, owner và evidence.
- [ ] Nếu weight về 0%, xác minh propagation, in-flight requests và mọi route khác.
- [ ] Chỉ mở rộng lại sau controlled test và xác nhận observed share theo đúng semantics.
- [ ] Lưu incident timeline và action item để ngăn tái diễn.

Tỷ lệ Canary thực tế lệch so với trọng số cấu hình không tự động có nghĩa router sai. Hãy xác định weight được áp dụng ở đâu, request nào thuộc scope, observed share được đếm tại điểm nào và mẫu số có nhất quán không. Sau đó kiểm tra thống kê, affinity, retry, health, region, cache, capacity và telemetry theo từng hop. Chỉ điều chỉnh routing sau khi đã xác định nguyên nhân và luôn xác minh traffic thực tế sau thay đổi; nếu candidate vượt exposure an toàn hoặc vi phạm hard guardrail, giảm hoặc dừng traffic theo runbook đã kiểm chứng.
