# Một phần bản sao cập nhật và nhiều trạng thái cùng tồn tại

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, một lần rollout thường không thay thế tất cả bản sao ứng dụng cùng một thời điểm. Trong giai đoạn chuyển tiếp, replica cũ và mới có thể cùng chạy, cùng nhận traffic hoặc cùng xử lý message. Đây là hành vi bình thường của rolling deployment, nhưng trở thành sự cố khi các phiên bản không tương thích, trạng thái cấu hình không đồng nhất hoặc nhóm vận hành không xác định được bản sao nào đang phục vụ request.

Một rollout một phần có thể xuất hiện khi Pod mới không khởi động, không đạt readiness, thiếu tài nguyên để schedule, không tải được image hoặc bị chặn bởi policy. Trong lúc đó, một số replica mới đã chạy còn replica cũ vẫn tồn tại. Control plane có thể vẫn đang cố đạt desired state, trong khi người dùng quan sát thấy hành vi khác nhau tùy request được định tuyến đến phiên bản nào.

Bài học này giải thích cách phân biệt trạng thái mong muốn, trạng thái replica thực tế và traffic thực tế; cách nhận diện một rollout bị mắc kẹt; cách đánh giá rủi ro khi nhiều phiên bản cùng tồn tại; và cách ổn định hệ thống trước khi tiếp tục, tạm dừng, rollback hoặc roll-forward. Trọng tâm là quản lý trạng thái hỗn hợp như một tình huống vận hành có thể quan sát và kiểm soát.

Sau bài học này, người học có thể:

- Phân biệt rollout một phần có chủ đích với rollout bị mắc kẹt hoặc thất bại.
- Đọc đúng desired, updated, ready, available replicas và endpoint thực tế.
- Xác định nguyên nhân khiến một phần bản sao không cập nhật hoặc không sẵn sàng.
- Đánh giá tương thích giữa phiên bản cũ và mới trong API, schema, config, cache, session và queue.
- Khoanh vùng traffic và containment mà không làm giảm thêm capacity.
- Quyết định tiếp tục, pause, rollback hoặc roll-forward dựa trên bằng chứng.
- Điều tra và xác minh trạng thái sau phục hồi bằng release ID, revision và telemetry.

## 1. Trạng thái hỗn hợp là gì?

Trạng thái hỗn hợp (mixed-version state) xảy ra khi nhiều phiên bản của cùng một workload cùng tồn tại trong một khoảng thời gian. Trong rolling update, controller thường tạo bản sao mới, chờ chúng sẵn sàng rồi giảm dần bản sao cũ. Vì vậy, trong một cửa sổ chuyển tiếp, cả V1 và V2 đều có thể chạy.

Trạng thái hỗn hợp không tự động là lỗi. Nó được chấp nhận khi các phiên bản có thể cùng làm việc với dữ liệu, giao thức, cấu hình và dependency hiện tại. Sự cố xảy ra khi một phiên bản ghi dữ liệu mà phiên bản kia không hiểu, các replica xử lý cùng request theo quy tắc khác nhau hoặc rollout không thể đạt trạng thái cuối.

| Trạng thái | Mô tả | Đánh giá |
|---|---|---|
| Mixed version có kiểm soát | V1 và V2 cùng chạy theo rolling/canary plan, có compatibility và metric riêng | Bình thường trong thời gian chuyển tiếp |
| Partial rollout đang tiến triển | Replica mới lần lượt Ready, replica cũ giảm theo kế hoạch | Theo dõi tiến độ |
| Partial rollout bị mắc kẹt | Updated replicas tăng không đủ, Pod mới Pending/NotReady hoặc rollout hết deadline | Cần điều tra |
| Mixed version ngoài kế hoạch | Nhiều revision cùng phục vụ lâu hơn cửa sổ dự kiến hoặc traffic không theo weight | Có nguy cơ |
| Split behavior | Cùng một request hoặc workflow có kết quả khác nhau tùy backend | Sự cố cần containment |

Điều cần xác định không chỉ là có bao nhiêu Pod mới. Phải biết phiên bản nào đang nhận traffic, phiên bản nào đang xử lý job, chúng dùng schema/config nào và dữ liệu có tương thích với cả hai hay không.

## 2. Phân biệt desired state, replica state và traffic state

Một nguồn nhầm lẫn phổ biến là coi số replica trong Deployment là số bản sao đang phục vụ. Trên thực tế, có nhiều trạng thái khác nhau:

- **Desired replicas:** số bản sao mà controller cần đạt.
- **Updated replicas:** số bản sao thuộc revision mới.
- **Ready replicas:** số bản sao đã qua readiness check.
- **Available replicas:** số bản sao đáp ứng điều kiện availability của workload.
- **Observed replicas:** số bản sao controller đã quan sát.
- **Serving endpoints:** endpoint thực sự được Service, Gateway hoặc load balancer đưa vào pool.
- **Traffic distribution:** tỷ lệ request thực tế đến từng revision.

Ví dụ Deployment mong muốn 10 replicas. Có 10 Pod tồn tại, trong đó 6 Pod thuộc V2 và 4 Pod thuộc V1. Nhưng chỉ 5 Pod V2 và 4 Pod V1 Ready. Service có thể chỉ công bố 9 endpoint; một số endpoint có thể còn bị gateway loại bỏ bởi health check riêng. Traffic vì thế không nhất thiết chia theo tỷ lệ 6:4.

| Chỉ số | Ví dụ | Câu hỏi |
|---|---:|---|
| Desired replicas | 10 | Controller cần bao nhiêu bản sao? |
| Updated replicas | 6 | Bao nhiêu bản sao đã dùng template mới? |
| Ready replicas | 9 | Bao nhiêu bản sao qua readiness? |
| Available replicas | 8 | Bao nhiêu bản sao đạt điều kiện availability? |
| Serving endpoints | 8 | Bao nhiêu backend thực sự có thể nhận traffic? |
| Traffic V2 | 38% | Bao nhiêu request thực tế đến phiên bản mới? |

Các con số có thể khác nhau do readiness, minReadySeconds, endpoint propagation, load balancer health, sticky session, connection pooling hoặc traffic policy. Cần lấy dữ liệu từ controller, Service/Gateway và telemetry ứng dụng để hiểu trạng thái thật.

## 3. Vì sao nhiều phiên bản cùng tồn tại?

Một số trường hợp là thiết kế có chủ đích:

- Rolling update tạo phiên bản mới theo từng nhóm.
- Canary giữ một phần traffic trên phiên bản thử nghiệm.
- Blue-green duy trì hai môi trường trong thời gian chuyển traffic.
- Worker consumer được nâng cấp theo từng nhóm để tránh dừng toàn bộ queue.
- Nhiều region được cập nhật lệch thời điểm để giảm blast radius.
- Autoscaling tạo thêm Pod từ ReplicaSet cũ hoặc mới trong lúc rollout.

Các trường hợp ngoài kế hoạch thường gồm:

- Pod mới Pending do thiếu CPU, memory, quota hoặc node không phù hợp.
- Image pull thất bại do tag sai, registry lỗi hoặc thiếu imagePullSecret.
- Startup hoặc readiness probe cấu hình sai.
- ConfigMap, Secret hoặc environment variable khác nhau giữa revision.
- Admission policy hoặc quota chặn Pod mới.
- Controller bị pause, rollout vượt progress deadline hoặc deployment liên tục bị cập nhật bởi pipeline khác.
- Node drain, eviction hoặc autoscaler làm Pod bị thay thế trong lúc rollout.
- Gateway hoặc service mesh vẫn giữ route đến backend cũ.

Cần phân biệt nguyên nhân khiến Pod không được tạo, Pod không thể schedule, Pod không khởi động và Pod chạy nhưng không được đưa vào traffic. Mỗi trạng thái cần cách xử lý khác nhau.

## 4. Cơ chế rolling update và cửa sổ mixed version

Trong Kubernetes Deployment, RollingUpdate dùng các giới hạn như maxSurge và maxUnavailable để điều khiển số Pod được tạo thêm và số Pod có thể không sẵn sàng trong quá trình cập nhật.

Ví dụ, Deployment có 10 replicas, maxSurge là 2 và maxUnavailable là 1. Controller có thể tạo tối đa 2 Pod vượt desired count và cho phép tối đa 1 Pod không available theo chiến lược rollout. Khi Pod mới Ready và Available, controller tiếp tục giảm Pod cũ.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
spec:
  replicas: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 1
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: api
          image: registry.example/checkout-api@sha256:REPLACE_WITH_DIGEST
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
            failureThreshold: 3
~~~

Đây là ví dụ minh họa. Giá trị phải được điều chỉnh theo thời gian khởi động, capacity, SLO và dependency của dịch vụ. maxSurge cao cần thêm tài nguyên; maxUnavailable cao có thể làm giảm capacity phục vụ. progressDeadlineSeconds giúp phát hiện rollout không tiến triển, nhưng không tự sửa nguyên nhân hoặc bảo đảm rollback an toàn.

Khi rollout đang diễn ra, HPA có thể thay đổi desired replicas. Vì vậy, tổng Pod và capacity cần được đánh giá theo dải autoscaling có thể đạt, không chỉ theo số replica lúc bắt đầu release.

## 5. Tính tương thích là điều kiện để trạng thái hỗn hợp an toàn

Trong thời gian V1 và V2 cùng chạy, chúng có thể đọc cùng database, ghi cùng record, gọi cùng API hoặc xử lý cùng message. Cần bảo đảm các phiên bản hiểu dữ liệu và giao thức theo cách tương thích.

Các chiều tương thích:

- **API compatibility:** request/response, header, status code và contract giữa service.
- **Schema compatibility:** cột, kiểu dữ liệu, constraint và migration.
- **Semantic compatibility:** cùng giá trị mang cùng ý nghĩa nghiệp vụ.
- **Event compatibility:** producer và consumer hiểu schema message.
- **Configuration compatibility:** cả hai phiên bản chấp nhận config hiện tại.
- **Cache/session compatibility:** serialized value, cookie và cache key được hiểu đúng.
- **Operational compatibility:** worker, cron và admin tool có thể cùng hoạt động.

Một rollout có thể thành công ở cấp Pod nhưng thất bại ở cấp nghiệp vụ nếu V2 ghi enum mới mà V1 không hiểu. Do đó, compatibility cần được kiểm tra trước khi bắt đầu rollout, không chờ đến khi một phần replica đã cập nhật.

## 6. Tương thích database và thay đổi dữ liệu

Schema migration cần theo mô hình tương thích khi nhiều phiên bản cùng chạy. Expand-contract giúp thêm cấu trúc mới trước, triển khai code tương thích, chuyển dữ liệu, rồi chỉ xóa cấu trúc cũ khi không còn consumer phụ thuộc.

Trước và trong rollout cần xác minh:

- V1 có đọc được schema sau expand không.
- V2 có hoạt động khi dữ liệu chưa backfill xong không.
- V1 và V2 có thể cùng ghi mà không ghi đè dữ liệu của nhau không.
- Enum hoặc status mới có khiến V1 lỗi không.
- Migration có chạy đồng thời với request hoặc worker không.
- Backfill có thể ghi đè cập nhật mới phát sinh không.
- Rollback target có tương thích với schema và dữ liệu hiện tại không.

Không nên chạy migration phá hủy cùng thời điểm với rolling update nếu phiên bản cũ vẫn còn chạy. Nếu dữ liệu mới đã được ghi và V1 không hiểu, rollback image có thể làm sự cố rộng hơn. Trong tình huống đó, cần compatibility release, adapter hoặc roll-forward.

## 7. Cấu hình, secret và feature flag giữa các revision

Hai Pod thuộc hai revision có thể nhận config khác nhau. Sự khác biệt có thể là chủ ý trong canary, nhưng cần biết chính xác config revision nào đang được dùng.

Các vấn đề thường gặp:

- Pod cũ dùng Secret hoặc ConfigMap cũ, Pod mới dùng giá trị mới.
- Secret rotation diễn ra trong lúc rollout, khiến một số replica xác thực được còn replica khác thất bại.
- Feature flag được cập nhật nhưng SDK cache chưa đồng bộ.
- Một config key mới có default khác giữa V1 và V2.
- Environment variable được đổi nhưng Pod cũ chưa restart.
- Endpoint hoặc credential cũ đã bị thu hồi khi một số replica vẫn cần chúng.

Nên ghi nhận release ID, config revision và secret version theo cách an toàn. Không ghi giá trị secret vào log. Với thay đổi cấu hình quan trọng, cần có thời gian overlap để cả hai phiên bản hoạt động, sau đó mới thu hồi cấu hình hoặc credential cũ.

Feature flag có thể giới hạn traffic vào code path mới, nhưng tắt flag không hoàn tác dữ liệu hoặc side effect đã phát sinh. Cần theo dõi cả trạng thái flag và dữ liệu thực tế.

## 8. Routing và traffic khi nhiều phiên bản cùng phục vụ

Service thường đưa các endpoint Ready vào pool, nhưng cách phân phối traffic còn phụ thuộc load balancer, gateway, service mesh và client connection.

Một số nguyên nhân traffic không phản ánh tỷ lệ Pod:

- Một số endpoint Ready nhưng bị health check của load balancer loại bỏ.
- Sticky session giữ client ở một backend trong thời gian dài.
- HTTP keep-alive hoặc connection pool giữ connection tới Pod cũ.
- Service mesh dùng weight hoặc subset routing riêng.
- Gateway cache endpoint hoặc chưa nhận cấu hình mới.
- DNS hoặc external load balancer chưa hội tụ.
- Long-lived connection tiếp tục dùng backend cũ sau traffic shift.

Do đó, không suy ra tỷ lệ traffic từ số Pod. Dùng telemetry server-side theo revision, route metrics, access log và request ID để đo backend thực tế xử lý request.

Trong canary, cần xác minh cả tỷ lệ request và số lượng người dùng/session. Nếu chỉ gửi nhiều request từ một client sticky, phép thử có thể luôn đi vào cùng một phiên bản.

## 9. Nguyên nhân rollout một phần bị mắc kẹt

| Nhóm nguyên nhân | Dấu hiệu | Kiểm tra |
|---|---|---|
| Scheduling/capacity | Pod Pending, Unschedulable | CPU/memory request, node capacity, quota, taint/toleration |
| Image/registry | ImagePullBackOff, ErrImagePull | Digest, registry reachability, imagePullSecret |
| Startup | Container restart hoặc startup timeout | Entrypoint, dependency, startup probe, log |
| Readiness | Pod Running nhưng NotReady | Probe path/port, dependency check, warm-up |
| Configuration | CrashLoopBackOff hoặc lỗi xác thực | Config revision, Secret reference, env vars |
| Admission/policy | Pod bị từ chối tạo | Admission webhook, policy, quota |
| Networking | Pod Ready nhưng không nhận traffic | Service selector, EndpointSlice, NetworkPolicy, mesh |
| Controller contention | Revision thay đổi liên tục | Pipeline khác, GitOps reconcile, HPA, manual patch |
| Dependency | V2 Ready nhưng error/latency cao | Database, queue, downstream API, connection pool |

Không nên xử lý mọi Pod NotReady bằng cách tăng timeout. Probe có thể sai, ứng dụng có thể không khởi động hoặc dependency thực sự lỗi. Tăng timeout chỉ kéo dài thời gian phát hiện nếu nguyên nhân không được giải quyết.

## 10. Nhận diện rollout một phần bằng trạng thái Kubernetes

Các lệnh sau giúp quan sát Deployment, ReplicaSet và Pod:

~~~bash
kubectl rollout status deployment/checkout-api -n checkout
kubectl get deployment checkout-api -n checkout -o wide
kubectl describe deployment checkout-api -n checkout
kubectl get rs -n checkout -l app=checkout-api
kubectl get pods -n checkout -l app=checkout-api -o wide
kubectl get events -n checkout --sort-by=.lastTimestamp
~~~

Khi đọc kết quả, cần trả lời:

- Deployment đang theo revision nào?
- Updated replicas đã đạt desired replicas chưa?
- Available replicas có dưới ngưỡng không?
- ReplicaSet cũ còn bao nhiêu Pod?
- Pod mới đang Pending, ContainerCreating, Running hay CrashLoopBackOff?
- Có event báo FailedScheduling, FailedMount, ImagePull hoặc probe failure không?
- Rollout có vượt progress deadline hoặc bị pause không?

Có thể xem image và revision theo Pod để xác định phiên bản thực tế. Không chỉ dựa vào tên Pod vì tên không phải bằng chứng đầy đủ về artifact digest hoặc config revision.

## 11. Kiểm tra endpoint và traffic thực tế

Sau khi kiểm tra Pod, cần xác minh Service và endpoint:

~~~bash
kubectl get svc checkout-api -n checkout
kubectl get endpointslice -n checkout -l kubernetes.io/service-name=checkout-api
kubectl describe svc checkout-api -n checkout
kubectl get pods -n checkout -l app=checkout-api --show-labels
~~~

Kiểm tra:

- Selector của Service có khớp labels của cả revision dự kiến không.
- EndpointSlice chứa Pod nào và trạng thái Ready ra sao.
- Pod mới có port và protocol khớp targetPort không.
- NetworkPolicy có cho phép traffic từ gateway hoặc client không.
- Gateway/service mesh có route subset riêng không.
- Load balancer có loại target mới khỏi pool không.

Nếu endpoint có đủ nhưng traffic vẫn lệch, kiểm tra connection reuse, sticky session, retry, circuit breaker và traffic policy. Nếu Pod mới không xuất hiện trong EndpointSlice, kiểm tra readiness và Service selector trước khi thay đổi route.

## 12. Quan sát theo revision thay vì chỉ theo service tổng

Metric tổng có thể che giấu lỗi của phiên bản mới khi phần lớn traffic vẫn đến phiên bản cũ. Cần phân tách telemetry theo revision, image digest hoặc release ID.

Các tín hiệu quan trọng:

| Nhóm | Metric/event | Mục đích |
|---|---|---|
| Rollout | Desired/updated/ready/available replicas | Theo dõi tiến độ controller |
| Pod | Pending, restart, OOMKilled, probe failure | Xác định trạng thái từng replica |
| Traffic | Request count theo revision/backend | Biết phiên bản nào đang nhận request |
| Reliability | Error rate, timeout, retry theo revision | Phát hiện lỗi phiên bản mới |
| Performance | p50/p95/p99 latency, CPU, memory | So sánh hiệu năng |
| Business | Checkout success, payment failure, order transition | Xác minh nghiệp vụ |
| Dependency | DB connection, queue lag, downstream error | Phát hiện lỗi dây chuyền |
| Config | Config revision, flag variant, secret version ID | Xác định khác biệt cấu hình |

Không đưa user ID, token hoặc secret vào metric label. Dùng nhãn có cardinality được kiểm soát như service, revision, region, route và cohort.

## 13. Tác động của mixed version đến session, cache và stateful workflow

Một request có thể bắt đầu ở V1 rồi request tiếp theo đến V2. Nếu session hoặc cache format không tương thích, người dùng có thể gặp lỗi ngẫu nhiên.

Các trường hợp cần kiểm tra:

- Session cookie được ký bằng key hoặc format mới.
- Cache value được serialize bởi V2 nhưng deserialize bởi V1.
- Cache key thay đổi khiến hai phiên bản cập nhật hai entry khác nhau.
- Workflow nhiều bước lưu state trong memory của một replica.
- WebSocket hoặc streaming connection tồn tại qua thời điểm rollout.
- Background job đang chạy dở khi Pod cũ bị terminate.
- Leader election hoặc lease bị thay đổi trong lúc replica mới tham gia.

Thiết kế stateless và externalized state giúp giảm phụ thuộc vào một replica. Nếu cần sticky session, phải đánh giá thời gian giữ session và khả năng chuyển backend khi rollout hoặc rollback.

Với worker stateful, cần graceful shutdown, checkpoint, lease handling và idempotency. Không terminate Pod chỉ vì Pod mới Ready nếu worker cũ đang giữ công việc không thể chuyển giao an toàn.

## 14. Tác động của mixed version đến queue và event

Trong hệ thống event-driven, producer và consumer có thể được cập nhật ở thời điểm khác nhau. V2 có thể phát event mới trong khi consumer V1 vẫn chạy.

Cần kiểm tra:

- Consumer cũ có đọc được schema event mới không.
- Consumer mới có xử lý message cũ đang nằm trong queue không.
- Retry hoặc redelivery có làm side effect trùng không.
- Partition ownership và consumer group rebalance có ổn định không.
- Dead-letter queue có tăng sau khi cập nhật một nhóm consumer không.
- Event ordering có bị thay đổi khi nhiều phiên bản cùng xử lý không.

Nếu consumer V1 không hiểu message V2, cần dừng producer mới, dùng adapter hoặc triển khai consumer tương thích trước. Không xóa queue hoặc bỏ message để làm rollout hoàn tất nếu chưa có quyết định nghiệp vụ.

## 15. Quy trình containment khi phát hiện trạng thái hỗn hợp gây lỗi

Khi có lỗi, mục tiêu đầu tiên là giảm tác động và giữ hệ thống ở trạng thái có thể điều tra.

Một trình tự tham khảo:

1. **Xác nhận phạm vi:** lỗi ảnh hưởng một revision, một region, một route hay toàn service?
2. **Đóng băng thay đổi:** tạm dừng pipeline hoặc automation khác có thể tiếp tục thay đổi cùng workload.
3. **Chụp trạng thái:** lưu Deployment, ReplicaSet, Pod, EndpointSlice, revision, image digest và config revision.
4. **Đo traffic:** xác định backend nào nhận request và tỷ lệ thực tế.
5. **Kiểm tra compatibility:** xác định V1/V2 có thể cùng đọc/ghi dữ liệu và xử lý message không.
6. **Giảm blast radius:** pause rollout, giảm canary weight hoặc loại backend lỗi khỏi traffic nếu an toàn.
7. **Giữ capacity:** không xóa replica cũ khỏe mạnh trước khi biết phiên bản nào an toàn.
8. **Chọn recovery path:** tiếp tục rollout, sửa cấu hình, rollback hoặc roll-forward.
9. **Xác minh:** chạy smoke test và business flow qua đường truy cập thật.
10. **Ghi timeline:** lưu quyết định, actor, thời điểm và kết quả.

Không nên vừa chạy rollback thủ công vừa để pipeline hoặc GitOps controller tiếp tục áp dụng revision mới. Trước khi thay đổi desired state, cần xác định controller sở hữu resource và cập nhật đúng source of truth.

## 16. Quyết định tiếp tục, pause, rollback hay roll-forward

Quyết định phải dựa trên trạng thái phiên bản, compatibility và mức độ ảnh hưởng.

| Điều kiện | Hành động | Lưu ý |
|---|---|---|
| V2 khỏe, compatibility đạt, rollout đang tiến triển | Continue | Theo dõi revision và SLI |
| Thiếu capacity hoặc lỗi tạm thời có thể khắc phục | Pause/Hold | Bổ sung capacity hoặc sửa precondition rồi tiếp tục |
| Một route hoặc cohort lỗi nhưng backend cũ khỏe | Giảm traffic V2 hoặc disable feature path | Xác minh session và side effect |
| V2 lỗi, V1 tương thích schema/data hiện tại | Rollback có kiểm soát | Kiểm thử read/write và consumer trước |
| V2 đã ghi dữ liệu V1 không hiểu | Roll-forward hoặc compatibility release | Tránh rollback image mù quáng |
| Cả hai phiên bản đều lỗi do dependency chung | Mitigate dependency | Rollback code có thể không giải quyết nguyên nhân |
| Không rõ phiên bản nào an toàn | Hold và thu thập bằng chứng | Không tăng traffic hoặc xóa replica khỏe |

Rollback một Deployment không đồng nghĩa rollback database, queue hoặc side effect. Nếu migration đã thay đổi schema hoặc V2 đã phát message mới, phải đánh giá tương thích trước khi đưa V1 trở lại.

## 17. Điều phối với HPA, autoscaler và controller khác

Trong rollout, HPA có thể thay đổi desired replicas dựa trên metric. Cluster Autoscaler có thể thêm hoặc loại node. GitOps controller có thể reconcile manifest. Một pipeline khác có thể cập nhật image hoặc config.

Cần xác định controller nào đang sở hữu từng trường và resource:

- Deployment controller quản lý ReplicaSet và rollout.
- HPA điều chỉnh desired replica count.
- Cluster Autoscaler thay đổi số node theo scheduling/capacity.
- GitOps controller áp dụng desired state từ Git.
- Pipeline phát hành thay đổi artifact hoặc config qua nguồn được chỉ định.

Tránh nhiều automation cùng ghi replica count hoặc image field. Nếu HPA quản lý replicas, manifest GitOps không nên liên tục ghi đè giá trị do HPA điều chỉnh. Nếu GitOps quản lý image, thao tác kubectl set image trực tiếp có thể bị reconcile ngược.

Trong incident, pause đúng controller hoặc pipeline theo runbook và sửa source of truth. Không tắt controller hàng loạt vì có thể làm mất khả năng phục hồi các thành phần khác.

## 18. Ví dụ incident: 4/10 replica mới cập nhật nhưng một số request lỗi

Checkout API đang chạy V1 với 10 replicas. Release V2 thay đổi cách serialize trường payment_status và thêm giá trị REFUND_PENDING. Rolling update bắt đầu với maxSurge 2, maxUnavailable 1.

Sau vài phút, Deployment có 10 desired replicas, 4 updated replicas, 3 Pod V2 Ready và 7 Pod V1 Available. Một số request checkout trả lỗi không ổn định vì gateway phân phối traffic đến cả hai revision. V2 ghi REFUND_PENDING vào database; một worker V1 không nhận diện trạng thái này và retry liên tục.

**Bước 1 — Xác định trạng thái:** kiểm tra Deployment/ReplicaSet/Pod cho thấy rollout không tiến triển vì một Pod V2 NotReady do readiness phụ thuộc một endpoint mới chưa cấu hình. Một Pod V2 khác Ready nhưng có error rate cao.

**Bước 2 — Xác định traffic:** EndpointSlice cho thấy các Pod V1 và V2 đều được đưa vào Service. Telemetry theo revision xác nhận lỗi tập trung ở V2 và worker V1 có lỗi deserialize event.

**Bước 3 — Containment:** pause rollout và giảm traffic đến V2 bằng route policy đã được chuẩn bị. Giữ các Pod V1 khỏe mạnh nhưng không tăng traffic V1 trước khi kiểm tra dữ liệu.

**Bước 4 — Kiểm tra dữ liệu:** query cho thấy đã có record REFUND_PENDING và event mới trong queue. V1 không tương thích với các giá trị này; rollback toàn bộ về V1 không an toàn.

**Bước 5 — Phục hồi:** nhóm sửa config/readiness và triển khai compatibility release cho worker để hiểu event mới. Sau khi kiểm thử trên snapshot và queue replay an toàn, nhóm tiếp tục roll-forward V2 theo canary.

**Bước 6 — Xác minh:** theo dõi updated/ready/available replicas, traffic theo revision, error rate, queue lag, payment reconciliation và checkout success. Chỉ kết thúc incident khi traffic và business flow ổn định trong cửa sổ quan sát.

Tình huống này cho thấy một phần replica đã Ready không chứng minh phiên bản mới an toàn; số replica cũ còn khỏe cũng không chứng minh có thể rollback nếu dữ liệu đã thay đổi.

## 19. Phòng ngừa rollout một phần gây split behavior

Trước release:

- Kiểm tra tương thích giữa phiên bản cũ và mới.
- Dùng artifact digest bất biến và config revision có thể truy vết.
- Kiểm thử startup/readiness với dependency thực tế.
- Tính capacity cho surge và autoscaling.
- Định nghĩa progress deadline và release gate.
- Theo dõi metric theo revision và route.
- Diễn tập pause, rollback và roll-forward.
- Dùng expand-contract cho schema.
- Thiết kế event consumer theo tolerant reader hoặc versioned contract.
- Bảo đảm session/cache có thể được chia sẻ an toàn giữa phiên bản.
- Có graceful shutdown cho worker và long-lived connection.
- Tránh pipeline hoặc controller cạnh tranh quyền sở hữu cùng field.

Trong release design, nên xác định trước điều kiện mixed version được chấp nhận, thời gian tối đa dự kiến và tiêu chí khi nào phải dừng. Một rollout không nên giữ hai phiên bản vô thời hạn mà không có owner hoặc kế hoạch kết thúc.

## 20. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Coi mixed version luôn là sự cố | Dừng rollout bình thường không cần thiết | Đánh giá compatibility và tiến độ |
| Coi mọi Pod Ready là rollout thành công | Có thể bỏ qua lỗi nghiệp vụ hoặc traffic | Kiểm tra SLI và business flow theo revision |
| Suy ra traffic từ số lượng Pod | Đánh giá sai tỷ lệ backend thực tế | Đo traffic server-side và endpoint |
| Xóa Pod cũ quá sớm | Mất capacity hoặc đường phục hồi | Giữ bản sao khỏe đến khi release gate đạt |
| Tăng maxSurge để chữa mọi lỗi | Tăng áp lực lên node và dependency | Xác định nguyên nhân Pending/NotReady |
| Rollback image mà không kiểm tra dữ liệu | Phiên bản cũ không hiểu schema hoặc enum mới | Chạy compatibility gate |
| Chỉ xem metric tổng service | Lỗi phiên bản mới bị che bởi phiên bản cũ | Phân tách theo revision |
| Để HPA và manifest cùng ghi replicas | Desired state dao động hoặc bị ghi đè | Xác định ownership trường replicas |
| Chạy hai pipeline cùng cập nhật workload | Revision thay đổi liên tục | Serialize deployment và dùng lock |
| Bỏ qua queue/worker | Consumer cũ fail với message mới | Kiểm tra producer-consumer compatibility |
| Tắt readiness để rollout tiếp tục | Traffic đến Pod chưa sẵn sàng | Sửa probe hoặc dependency thực sự |
| Không lưu trạng thái trước containment | Mất bằng chứng để điều tra | Chụp resource, revision và traffic trước thay đổi |

## 21. Checklist xử lý partial rollout và mixed version

### Xác định trạng thái

- [ ] Ghi desired, updated, ready và available replicas.
- [ ] Xác định revision, image digest và config revision của từng nhóm Pod.
- [ ] Kiểm tra ReplicaSet cũ/mới và event liên quan.
- [ ] Xác định endpoint thực tế và backend đang nhận traffic.
- [ ] Đo traffic và error rate theo revision.

### Tương thích

- [ ] V1/V2 tương thích API, schema và semantic data.
- [ ] Enum, message schema và consumer được kiểm tra.
- [ ] Cache, session, token và config tương thích.
- [ ] Migration không phá vỡ phiên bản còn chạy.
- [ ] Side effect và giao dịch đang dở được đối soát.

### Containment và recovery

- [ ] Tạm dừng automation cạnh tranh nếu cần.
- [ ] Pause rollout hoặc giảm traffic theo runbook.
- [ ] Giữ capacity của phiên bản khỏe mạnh.
- [ ] Đánh giá rollback compatibility trước khi chạy image cũ.
- [ ] Chọn continue, pause, rollback, roll-forward hoặc mitigation có owner.
- [ ] Xác minh traffic, SLI và business flow sau thay đổi.

### Phòng ngừa

- [ ] Có rollout deadline, readiness và health gate phù hợp.
- [ ] Capacity surge và autoscaling được tính trước.
- [ ] Có metric theo revision và release ID.
- [ ] Có cơ chế serialize deployment và ownership controller rõ ràng.
- [ ] Có runbook pause/resume/recovery và đã diễn tập.

## 22. Kết luận

Một phần replica cập nhật và nhiều phiên bản cùng tồn tại là đặc điểm tự nhiên của rolling deployment, canary và blue-green. Trạng thái này chỉ an toàn khi các phiên bản tương thích với dữ liệu, cấu hình, API, event và dependency; đồng thời traffic được quan sát và điều phối đúng.

Khi rollout bị mắc kẹt hoặc gây split behavior, cần phân biệt desired state, replica state và serving traffic; tìm nguyên nhân theo từng lớp; giữ lại capacity khỏe; kiểm tra dữ liệu trước rollback; rồi chọn continue, pause, rollback hoặc roll-forward. Bằng chứng theo revision, release ID và business metric giúp đội ngũ phục hồi có kiểm soát và tránh biến một rollout một phần thành sự cố diện rộng.
