# Quay lui bằng đổi tuyến đường, thay instance hoặc khôi phục cấu hình

## 1. Ba cách quay lui và mục tiêu của từng cách

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; đồng thời thực hành chuyển traffic, kiểm tra sức khỏe, quan sát release, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

Khi bản phát hành gặp lỗi, từ “rollback” có thể chỉ nhiều hành động khác nhau. Ba cách phổ biến là:

1. **Đổi tuyến đường (route rollback):** chuyển request từ phiên bản đang lỗi về một backend hoặc pool phiên bản ổn định.
2. **Thay instance (instance rollback):** thay các Pod/VM/container đang chạy bản lỗi bằng artifact của phiên bản trước.
3. **Khôi phục cấu hình (configuration rollback):** đưa cấu hình ứng dụng hoặc hạ tầng về một phiên bản đã biết là tốt.

Mỗi cách tác động vào một lớp khác nhau. Route rollback thay đổi nơi request được xử lý. Instance rollback thay đổi code đang chạy. Configuration rollback thay đổi các tham số điều khiển hành vi của ứng dụng hoặc hạ tầng.

Ba cách có thể kết hợp trong một incident. Ví dụ, với Blue-Green, có thể chuyển traffic về pool Blue trước, sau đó giữ Green để điều tra. Với Rolling Update, có thể dùng Deployment revision để thay Pod candidate bằng image cũ. Nếu lỗi do feature flag hoặc route policy, khôi phục cấu hình có thể đủ mà không cần thay image.

Không có cách nào tự động hoàn tác mọi tác động đã xảy ra. Request đã hoàn tất, giao dịch đã ghi, event đã phát, session đã đổi schema và side effect ở hệ thống ngoài vẫn cần được đánh giá riêng.

Sau bài học, người học có thể:

1. Phân biệt route rollback, instance rollback và configuration rollback.
2. Chọn phương án quay lui theo chiến lược triển khai và loại lỗi.
3. Chuyển traffic về backend ổn định bằng load balancer, ingress hoặc service mesh.
4. Thay image/instance bằng artifact bất biến và đã được xác minh.
5. Khôi phục cấu hình ứng dụng, feature flag và hạ tầng theo phiên bản.
6. Phối hợp health check, capacity, sticky session và connection draining.
7. Kiểm tra tương thích database, event, cache và session trước khi rollback.
8. Xác minh kết quả bằng telemetry và business metric.
9. Viết runbook quay lui có thứ tự, owner và điều kiện dừng.

## 2. Route rollback: chuyển request về backend ổn định

### 2.1. Cách hoạt động

Route rollback thay đổi quy tắc định tuyến để request mới đi tới một backend khác. Backend cũ có thể vẫn đang chạy và sẵn sàng phục vụ; thao tác rollback chủ yếu thay đổi traffic policy.

Ví dụ Blue-Green:

- Blue đang phục vụ production.
- Green là phiên bản mới, đã warm-up và được kiểm thử.
- Sau cutover, Green nhận 100% traffic.
- Phát hiện lỗi ở Green.
- Router chuyển traffic về Blue.
- Green được giữ lại để điều tra hoặc sửa lỗi.

Ví dụ Canary:

- Stable nhận 95% traffic.
- Candidate nhận 5%.
- Candidate vi phạm error-rate guardrail.
- Giảm candidate weight về 0 và chuyển toàn bộ traffic về stable.
- Giữ candidate ở trạng thái không nhận traffic cho tới khi quyết định tiếp theo.

Route rollback thường nhanh khi pool ổn định vẫn còn hoạt động, đủ capacity và đã được kiểm tra health. Nó đặc biệt hữu ích khi hai phiên bản chạy song song.

### 2.2. Các lớp có thể thực hiện route rollback

| Lớp định tuyến | Cách quay lui | Điểm cần chú ý |
|---|---|---|
| Cloud load balancer | Đổi target group hoặc backend weight | Target cũ phải healthy và còn capacity |
| Ingress controller | Đổi service backend hoặc traffic weight | Cần chờ controller và proxy cập nhật |
| Service mesh | Đổi VirtualService/route policy hoặc subset weight | Cấu hình có thể phân phối không đồng thời tới mọi proxy |
| Kubernetes Service | Đổi selector hoặc endpoint target | EndpointSlice và data plane cần thời gian hội tụ |
| API gateway | Đổi upstream, route hoặc version mapping | Kiểm tra cache cấu hình và kết nối keep-alive |
| DNS | Đổi record về endpoint cũ | Resolver/client có thể cache theo TTL; không phù hợp cutover tức thời |

### 2.3. Route rollback bằng weighted routing

Ví dụ policy minh họa cho gateway:

~~~yaml
routes:
  - match:
      pathPrefix: /api
    backends:
      - service: orders-stable
        weight: 100
      - service: orders-candidate
        weight: 0
~~~

Đây là cấu trúc giả định để giải thích ý tưởng, không phải schema chuẩn của một ingress hoặc service mesh cụ thể. Trong công cụ thật, cần kiểm tra đúng trường weight, thứ tự route, policy mặc định và thời gian propagation.

Nếu dùng weight 0, cần xác minh backend candidate thực sự không còn nhận request mới. Một số connection đã mở hoặc request đã được proxy chọn trước thời điểm cập nhật có thể tiếp tục tới candidate.

### 2.4. Ưu điểm

- Có thể chuyển traffic nhanh nếu backend ổn định vẫn sẵn sàng.
- Không cần build hoặc khởi động lại toàn bộ instance cũ.
- Phù hợp với Blue-Green và Canary.
- Có thể quay lui theo route, tenant, region hoặc cohort nếu routing hỗ trợ.
- Giữ candidate để thu thập log, trace và điều tra.
- Có thể giảm blast radius trước khi quyết định thay image.

### 2.5. Giới hạn

- Cần duy trì hai pool hoặc backend tương thích trong thời gian chuyển tiếp.
- Phiên bản cũ có thể không còn đủ capacity nếu đã scale down.
- Session hoặc dữ liệu trong memory của candidate không tự chuyển sang stable.
- Connection đang mở có thể tiếp tục tới backend candidate.
- Cấu hình routing có độ trễ hội tụ.
- Request đã được xử lý bởi candidate không thể được “chuyển ngược” về stable.
- Database hoặc event đã bị candidate ghi vẫn tồn tại.

Route rollback chỉ đổi nơi xử lý request mới. Nó không đưa database, queue, cache hay side effect về trạng thái trước release.

## 3. Điều kiện cần trước khi chuyển traffic về backend cũ

Trước khi chuyển traffic, xác minh:

1. Backend cũ vẫn tồn tại và có đúng artifact đã được phê duyệt.
2. Readiness và health check của backend cũ đang đạt.
3. Backend cũ có đủ capacity cho lượng traffic sẽ nhận.
4. Schema database hiện tại vẫn tương thích với code cũ.
5. Event/message mới phát ra vẫn được consumer cũ xử lý an toàn.
6. Session, cookie, token và cache format tương thích.
7. Route policy không tạo vòng lặp hoặc đưa traffic sang vùng lỗi.
8. TLS certificate, secret và network policy của backend cũ còn hợp lệ.
9. Có metric phân biệt stable và candidate.
10. Có kế hoạch drain candidate sau khi ngừng nhận request mới.

Nếu backend cũ đã bị dừng hoặc image không còn trong registry, route rollback không thể hoàn tất chỉ bằng đổi weight. Khi đó cần khôi phục instance trước hoặc dùng phương án khác.

### 3.1. Kiểm tra capacity

Giả sử stable ban đầu phục vụ 100% traffic với 6 replica. Trong quá trình Blue-Green, stable đã scale xuống còn 2 replica để tiết kiệm tài nguyên. Nếu chuyển 100% traffic về stable ngay lập tức, CPU, connection pool hoặc database có thể quá tải.

Trước cutover ngược:

- Kiểm tra số replica và node capacity.
- Tăng capacity nếu cần.
- Chờ Pod mới Ready và backend healthy.
- Kiểm tra autoscaler có thể scale trong thời gian cần thiết không.
- Đánh giá connection pool và downstream capacity.
- Sau đó mới chuyển traffic theo mức phù hợp.

Không nên dùng route rollback như một thao tác tức thời nếu backend đích chưa đủ sức nhận tải.

### 3.2. Kiểm tra state và compatibility

Nếu candidate đã ghi dữ liệu theo schema mới, stable phải có khả năng đọc dữ liệu đó. Những vùng cần kiểm tra:

- Database schema và dữ liệu mới.
- Event đã phát tới broker.
- Session và token.
- Cache key hoặc serialization format.
- File/object đã tạo.
- Job và workflow đang chạy.
- Side effect ở payment hoặc hệ thống bên ngoài.

Nếu stable không thể hiểu trạng thái hiện tại, route rollback có thể khiến lỗi lan rộng hơn. Khi đó cần roll forward, adapter hoặc chuyển đổi dữ liệu có kiểm soát.

## 4. DNS rollback và giới hạn của cache

DNS có thể được dùng để chuyển một hostname về endpoint cũ, nhưng không nên xem DNS như một công tắc rollback tức thời.

Các vấn đề thường gặp:

- Resolver có thể cache record tới hết TTL.
- Client hoặc proxy có thể giữ DNS cache riêng.
- Một số connection tiếp tục dùng IP đã resolve trước đó.
- DNS propagation khác nhau giữa mạng và khu vực.
- TTL thấp không bảo đảm mọi client lập tức cập nhật.
- Chuyển DNS có thể ảnh hưởng cả hostname dùng chung nhiều route.

Nếu yêu cầu rollback nhanh và có kiểm soát theo request, thường nên dùng load balancer, gateway hoặc service mesh. DNS phù hợp hơn cho failover ở mức endpoint/region khi đã thiết kế health-aware routing và chấp nhận thời gian hội tụ.

Khi dùng DNS failover, cần kiểm thử TTL thực tế, resolver behavior, connection reuse và khả năng quay về endpoint cũ.

## 5. Instance rollback: thay phiên bản đang chạy bằng artifact trước

### 5.1. Cách hoạt động

Instance rollback thay Pod, container, VM hoặc package đang chạy candidate bằng artifact của release trước đó.

Trong Kubernetes Deployment, mỗi thay đổi Pod template có thể tạo một ReplicaSet revision. Có thể xem lịch sử và quay về revision trước nếu revision còn được lưu.

Ví dụ:

~~~bash
kubectl rollout history deployment/orders-api
kubectl rollout undo deployment/orders-api
kubectl rollout status deployment/orders-api
~~~

Các lệnh trên là ví dụ thao tác. Trước khi chạy trong production, cần xác định đúng context, namespace, Deployment và revision mục tiêu. **rollout undo** khôi phục Pod template của revision trước; nó không tự hoàn tác database migration, ConfigMap/Secret độc lập, ingress route hoặc side effect bên ngoài.

### 5.2. Rollback bằng image digest

Nên tham chiếu artifact bằng digest bất biến:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  template:
    spec:
      containers:
        - name: app
          image: registry.example.com/orders-api@sha256:PREVIOUS_APPROVED_DIGEST
~~~

Digest giúp xác định chính xác nội dung image. Tag như *stable*, *previous* hoặc *latest* có thể bị thay đổi và không đủ để chứng minh đang deploy lại đúng artifact.

Cần giữ artifact cũ trong registry theo thời gian rollback cần thiết. Nếu registry đã garbage-collect image, revision cũ có thể tồn tại trong Deployment history nhưng Pod mới không pull được image.

### 5.3. Rolling rollback

Khi dùng Rolling Update, rollback về image cũ thường cũng là một rollout mới theo chiều ngược:

1. Cập nhật Pod template về image digest cũ.
2. Tạo Pod cũ mới.
3. Chờ startup và readiness.
4. Đưa Pod cũ vào Service.
5. Giảm dần Pod candidate.
6. Drain request và connection.
7. Xác nhận toàn bộ replica đã chạy artifact cũ.

Điều này có thể mất thời gian tương tự một rollout bình thường. Nếu candidate đang gây lỗi nghiêm trọng, cần kết hợp pause rollout, route policy hoặc giới hạn traffic để giảm tác động trong lúc instance rollback diễn ra.

### 5.4. Recreate rollback

Với Recreate, phiên bản cũ có thể đã bị dừng hoàn toàn. Cần tạo lại instance từ artifact cũ, chờ warm-up và readiness rồi mới mở traffic. Downtime có thể kéo dài trong thời gian khởi động.

Cần chuẩn bị:

- Artifact cũ.
- Cấu hình và secret tương thích.
- Database/schema compatibility.
- Capacity để khởi động.
- Health check và warm-up.
- Kế hoạch thông báo downtime nếu cần.

### 5.5. Blue-Green rollback

Trong Blue-Green, nếu Blue vẫn còn hoạt động, route rollback thường là cách nhanh nhất. Instance rollback chỉ cần thiết khi pool Blue đã bị xóa, không còn healthy hoặc cần dựng lại từ artifact cũ.

Giữ Blue trong rollback window có thể tốn tài nguyên nhưng rút ngắn thời gian phục hồi. Thời gian giữ pool cũ cần được quyết định theo mức độ quan trọng, chi phí và khả năng khôi phục khác.

### 5.6. StatefulSet và workload có persistent data

Rollback StatefulSet cần thận trọng hơn Deployment:

- Pod ordinal và identity ổn định.
- PersistentVolumeClaim có thể giữ dữ liệu đã được phiên bản mới thay đổi.
- Image cũ có thể không đọc được format trên volume đã được nâng cấp.
- Partitioned rolling update có thể để một số ordinal ở phiên bản mới.
- Stateful application có thể yêu cầu quorum hoặc thứ tự upgrade/downgrade riêng.

Không giả định rollback Pod template sẽ rollback dữ liệu trên persistent volume. Cần kiểm tra compatibility của file format, database engine, replication protocol và state đã ghi.

### 5.7. Job, worker và consumer

Rollback web Deployment không tự rollback background worker hoặc Job. Cần xác định:

- Worker nào đang chạy image candidate.
- CronJob có thể tạo Job mới bằng image nào.
- Job đang chạy có thể tiếp tục hay cần dừng.
- Message được consume theo schema mới có thể xử lý lại bằng worker cũ không.
- Offset, checkpoint và idempotency có được giữ đúng không.

Một release thường có nhiều workload; rollback cần bao phủ toàn bộ thành phần tham gia vào cùng thay đổi.

## 6. Configuration rollback: khôi phục cấu hình đã biết là tốt

### 6.1. Cấu hình có thể làm thay đổi hành vi release

Cấu hình bao gồm nhiều lớp:

- Environment variables và application config.
- ConfigMap và Secret trong Kubernetes.
- Feature flag và experiment assignment.
- Ingress, Gateway API hoặc service mesh route policy.
- Resource requests/limits và autoscaling.
- Timeout, retry, circuit breaker và connection pool.
- IAM/RBAC, network policy và security settings.
- Cloud load balancer target group hoặc health check policy.

Một release có thể lỗi vì code mới hoặc vì config thay đổi cùng lúc. Nếu nguyên nhân là cấu hình, khôi phục config có thể phục hồi mà không cần thay image.

### 6.2. Cấu hình cần được version hóa

Mỗi thay đổi cấu hình quan trọng nên có:

- Version hoặc revision.
- Người/automation tạo thay đổi.
- Thời điểm áp dụng.
- Environment và phạm vi.
- Schema validation.
- Diff trước/sau.
- Cách quay về revision trước.
- Audit trail.

Không chỉnh sửa trực tiếp cấu hình production mà không lưu lại trạng thái trước đó. Nếu dùng GitOps, thay đổi nên được thể hiện bằng commit có thể revert và controller sẽ reconcile desired state.

### 6.3. Khôi phục ConfigMap hoặc Secret

Ví dụ dùng ConfigMap có tên gắn version:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-api-config-v17
data:
  REQUEST_TIMEOUT_MS: "1500"
  ENABLE_NEW_CHECKOUT: "false"
~~~

Pod template tham chiếu ConfigMap version cụ thể. Khi rollback, có thể khôi phục Pod template tham chiếu tới ConfigMap revision trước đã được kiểm thử.

Với Secret, không ghi giá trị nhạy cảm vào release record hoặc log. Chỉ lưu version/reference và metadata cần thiết. Cần bảo đảm Secret cũ vẫn tồn tại, quyền truy cập hợp lệ và rotation policy cho phép dùng lại trong khoảng thời gian rollback.

Nếu ConfigMap được sửa tại chỗ bằng cùng tên, Pod đang chạy có thể nhận file mới sau một khoảng thời gian tùy cách mount, nhưng biến môi trường không tự cập nhật. Ứng dụng có thể cần reload hoặc restart. Dùng tên versioned/immutable và Pod template checksum giúp rollout cấu hình có thể kiểm soát hơn.

### 6.4. Feature flag rollback

Feature flag thường là cách giảm blast radius nhanh:

- Tắt một tính năng mới.
- Trả cohort về stable behavior.
- Giới hạn tính năng theo tenant/region.
- Tắt một code path có vấn đề trong khi giữ release.

Tuy nhiên, tắt flag không xóa dữ liệu đã được tạo bởi tính năng đó. Nếu flag mới đã ghi schema/data không tương thích, cần xử lý dữ liệu và compatibility riêng.

Feature flag cần có:

- Owner.
- Default value an toàn.
- Phạm vi bật.
- Audit log.
- Kill switch đã thử.
- Thời hạn dọn flag cũ.
- Quy tắc khi flag service không truy cập được.

### 6.5. Cấu hình hạ tầng và routing policy

Một thay đổi timeout, retry hoặc weight sai có thể gây sự cố dù code không đổi. Configuration rollback cần kiểm tra tác động:

- Retry policy cũ có tạo retry storm không?
- Timeout cũ có quá ngắn với workload hiện tại không?
- Health check path cũ còn hợp lệ không?
- Ingress route cũ có trỏ tới backend đã xóa không?
- Autoscaling target cũ có phù hợp tải không?
- Network policy cũ có mở quá nhiều quyền không?

Khôi phục cấu hình không phải lúc nào cũng an toàn chỉ vì đó là bản trước. Dependency, traffic và code có thể đã thay đổi sau đó.

## 7. GitOps và quản lý desired state

Trong GitOps, Git lưu trạng thái mong muốn. Controller liên tục so sánh trạng thái cluster với desired state và reconcile khi có khác biệt.

Để rollback:

1. Xác định commit chứa cấu hình đã biết là tốt.
2. Tạo revert commit hoặc chọn revision trước theo quy trình.
3. Review diff và các tài nguyên bị ảnh hưởng.
4. Merge/publish thay đổi theo quyền.
5. Chờ controller reconcile.
6. Kiểm tra trạng thái thực tế trong cluster.
7. Chạy health/smoke test.
8. Lưu release/incident record.

Không nên chỉnh tay resource trong cluster rồi giả định thay đổi sẽ tồn tại. GitOps controller có thể ghi đè lại trạng thái đó theo Git. Nếu cần break-glass, phải ghi nhận và đồng bộ thay đổi trở lại desired state.

### 7.1. Phân biệt rollback code và rollback config trong GitOps

Một commit có thể thay cả image tag và ConfigMap. Revert toàn commit có thể đưa cả hai về phiên bản cũ, nhưng nếu chỉ một phần gây lỗi, có thể cần revert có chọn lọc. Trước khi revert, kiểm tra dependency giữa code và config.

Nếu code V2 yêu cầu config key mới, rollback config trước khi rollback code có thể làm V2 crash. Ngược lại, code V1 có thể không hiểu giá trị config mới. Thứ tự phải dựa trên compatibility matrix.

### 7.2. Không dùng mutable tag làm nguồn desired state duy nhất

Nếu Git chỉ tham chiếu tag có thể thay đổi, controller có thể kéo nội dung khác nhau theo thời điểm hoặc node cache. Dùng image digest hoặc quy trình promotion artifact bất biến để bảo đảm rollback tái tạo đúng binary.

## 8. Chọn phương án theo chiến lược triển khai

| Chiến lược | Cách rollback thường dùng | Tốc độ tương đối | Điều kiện quan trọng |
|---|---|---|---|
| Recreate | Thay instance bằng image cũ; khôi phục config nếu cần | Chậm hơn do phải tạo lại instance và warm-up | Chấp nhận downtime, artifact và schema cũ còn tương thích |
| Rolling Update | Rollout ngược về image/revision cũ | Trung bình; Pod được thay theo batch | Đủ capacity và mixed-version compatibility |
| Blue-Green | Đổi route về pool cũ | Nhanh nếu pool cũ còn healthy | Giữ pool cũ và state tương thích |
| Canary | Đưa candidate weight về 0 hoặc route cohort về stable | Thường nhanh ở lớp routing | Stable đủ capacity; assignment và session được xử lý đúng |

### 8.1. Recreate

Recreate dừng bản cũ trước khi khởi chạy bản mới. Nếu release mới lỗi, phải tạo lại instance cũ. Có thể cần downtime trong quá trình khởi động và warm-up.

Phương án:

- Chuẩn bị image cũ và config cũ.
- Kiểm tra schema hiện tại có hỗ trợ image cũ.
- Dừng hoặc cô lập instance lỗi.
- Tạo instance mới từ artifact cũ.
- Chờ readiness, backend registration và smoke test.
- Mở traffic.
- Kiểm tra business metric.

### 8.2. Rolling Update

Rolling Update thay Pod theo batch. Rollback là một rollout ngược. Cần kiểm tra mỗi batch và có thể pause khi lỗi xuất hiện.

Phương án:

- Dừng promote thêm candidate.
- Chọn revision/image digest cũ.
- Thực hiện rollout ngược.
- Chờ Pod cũ Ready và endpoint cập nhật.
- Theo dõi error rate/latency.
- Xác minh tất cả replica đúng release.

Nếu candidate đang tạo lỗi trên toàn traffic, có thể giảm route hoặc bật feature flag kill switch trước khi rollout ngược hoàn tất.

### 8.3. Blue-Green

Blue-Green có thể chuyển traffic giữa hai pool. Đây là trường hợp route rollback rõ ràng nhất.

Phương án:

- Xác nhận Blue còn healthy và đủ capacity.
- Chuyển route/weight về Blue.
- Xác minh request mới thực sự tới Blue.
- Drain kết nối candidate.
- Giữ Green để điều tra.
- Chỉ xóa Green sau khi incident được xử lý và rollback window đóng.

### 8.4. Canary

Canary giới hạn candidate vào một tỷ lệ hoặc cohort. Khi có lỗi:

- Đặt candidate weight về 0.
- Chuyển assignment cohort về stable.
- Tắt feature flag liên quan nếu phù hợp.
- Kiểm tra request đang chạy và connection dài.
- Xác minh stable chịu được traffic trở lại.
- Giữ candidate để điều tra.

Không chỉ thay weight mà bỏ qua sticky cookie hoặc connection pool; một phần request có thể tiếp tục đi tới candidate cho tới khi connection đóng hoặc affinity hết hạn.

## 9. Ma trận chọn hành động theo loại lỗi

| Dấu hiệu | Hành động đầu tiên để đánh giá | Vì sao |
|---|---|---|
| Candidate có 5xx cao, stable vẫn khỏe | Route rollback hoặc đưa canary weight về 0 | Giảm traffic tới code lỗi nhanh |
| Một feature flag gây lỗi | Configuration rollback/kill switch | Tắt code path mà không thay image |
| Image mới crash hoặc lỗi logic trên mọi Pod | Instance rollback | Thay artifact bằng bản đã biết là tốt |
| Route/weight trỏ sai backend | Configuration rollback routing policy | Sửa đường đi của request |
| Pod mới không Ready do config sai | Khôi phục config hoặc instance rollback tùy nguyên nhân | Chỉ đổi image có thể không sửa được config |
| Schema mới không tương thích code cũ | Roll forward hoặc adapter | Rollback code có thể làm lỗi nặng hơn |
| Database đã ghi dữ liệu mới hợp lệ | Giữ schema và đánh giá code/config rollback | Không drop dữ liệu chỉ để quay về binary cũ |
| Session V2 không đọc được bởi V1 | Roll forward reader hoặc converter | Route về V1 không phục hồi session format |
| Một region lỗi nhưng region khác khỏe | Route/failover region nếu dữ liệu và capacity cho phép | Cô lập blast radius |
| Cấu hình retry gây tải dây chuyền | Khôi phục retry/timeout có kiểm soát | Tránh retry storm tiếp tục khuếch đại lỗi |

Ma trận là hướng dẫn ban đầu. Incident commander cần đánh giá nguyên nhân, phạm vi và trạng thái dữ liệu trước khi quyết định.

## 10. Trình tự quay lui trong incident

Một runbook quay lui cần được chuẩn bị trước release. Khi sự cố xảy ra, trình tự tổng quát:

1. **Xác nhận sự cố:** xác định release, service, region, route và metric bị ảnh hưởng.
2. **Dừng mở rộng:** pause rollout hoặc ngừng tăng candidate weight.
3. **Giới hạn tác động:** tắt feature flag hoặc route candidate về 0 nếu stable còn healthy.
4. **Xác minh đích quay lui:** kiểm tra backend/image/config cũ và capacity.
5. **Kiểm tra compatibility:** database, event, session, cache và external side effect.
6. **Thực hiện hành động:** route rollback, instance rollback hoặc config rollback theo nguyên nhân.
7. **Drain có kiểm soát:** ngừng request mới, xử lý request/connection đang chạy.
8. **Xác minh runtime:** Pod Ready, backend registered, route đúng và smoke test đạt.
9. **Xác minh nghiệp vụ:** error rate, latency, transaction success và data integrity.
10. **Giữ bằng chứng:** lưu log, trace, release metadata và cấu hình trước/sau.
11. **Đóng incident hoặc chuyển sang forward fix:** chỉ khi tiêu chí phục hồi đạt.

Không nên thực hiện nhiều thay đổi lớn cùng lúc nếu chưa biết hành động nào có tác dụng. Thay image, route, config và schema đồng thời làm khó xác định nguyên nhân và có thể tạo trạng thái mới khó phục hồi.

### 10.1. Điều kiện dừng

Tạm dừng thao tác quay lui nếu:

- Backend cũ không healthy hoặc không đủ capacity.
- Schema/data hiện tại không tương thích với code cũ.
- Cấu hình cũ chứa secret đã hết hạn hoặc quyền đã bị thu hồi.
- Route rollback tạo loop hoặc đưa traffic tới region đang lỗi.
- Không xác định được artifact/revision chính xác.
- Có nguy cơ làm mất dữ liệu hoặc side effect chưa được đối chiếu.

Trong trường hợp này, cô lập candidate, giữ traffic ở mức an toàn và lập phương án roll forward hoặc phục hồi chuyên biệt.

## 11. Drain, session và connection khi đổi route

Route policy có thể được cập nhật nhanh, nhưng request và connection đang tồn tại cần thời gian kết thúc.

Cần xử lý:

- HTTP keep-alive connection.
- HTTP/2 và gRPC stream.
- WebSocket.
- Sticky session cookie.
- Session state nằm trong memory.
- Background task được khởi tạo từ request.
- Request ghi database đang chạy.

Quy trình thường gồm:

1. Đưa candidate vào trạng thái không nhận request mới.
2. Cập nhật route/weight.
3. Chờ proxy/LB cập nhật và xác minh traffic mới đã chuyển.
4. Drain request đang chạy.
5. Gửi reconnect signal cho WebSocket/gRPC nếu cần.
6. Flush state và kết thúc process.
7. Giữ candidate instance hoặc log để điều tra.

Không xóa pool candidate ngay khi dashboard hiển thị weight 0. Cần kiểm tra active connection, request count và deregistration state.

### 11.1. Sticky session có thể trì hoãn route rollback

Nếu load balancer cấp cookie affinity, user có thể tiếp tục được pin vào candidate dù weight đã đổi. Cần biết hành vi khi target bị đánh dấu unhealthy, cookie hết hạn hoặc backend bị deregister.

Không nên xóa cookie session ứng dụng để xử lý affinity. Hai loại cookie có mục đích khác nhau. Nếu cần reset affinity cookie, phải dùng cơ chế của gateway/LB và bảo đảm không làm mất authentication session.

### 11.2. Reconnect và resume

Với WebSocket/gRPC, client cần có cơ chế:

- Reconnect với backoff và jitter.
- Gửi session/token hợp lệ.
- Resume từ cursor/sequence nếu hỗ trợ.
- Deduplicate message hoặc thao tác lặp.
- Phát hiện phiên bản/route mới nếu cần.

Route rollback không tự chuyển một connection đang mở sang backend khác.

## 12. Database, event và side effect không quay lui cùng route/code

Đây là giới hạn quan trọng của mọi phương án rollback.

### 12.1. Database

Candidate có thể đã thêm cột, ghi dữ liệu mới hoặc cập nhật trạng thái. Route rollback về stable vẫn để database ở trạng thái hiện tại.

Trước khi đưa stable trở lại, kiểm tra:

- Schema mới có backward compatible không?
- Stable có đọc được dữ liệu candidate đã ghi không?
- Trigger/default/constraint có làm code cũ thất bại không?
- Migration có destructive operation không?
- Có cần forward fix hoặc data repair không?

Không chạy down migration chỉ vì đã route về phiên bản cũ.

### 12.2. Event và queue

Event đã publish không biến mất khi rollback code. Consumer stable có thể nhận event mới được candidate phát trước đó.

Cần kiểm tra:

- Event schema có tương thích không?
- Consumer cũ có xử lý unknown field/type không?
- Event có gây side effect lặp khi replay không?
- Có cần adapter hoặc consumer roll forward không?
- Có thể pause consumer trong khi điều tra không?

### 12.3. Session và cache

Session mới hoặc cache key mới có thể không tương thích với code cũ. Cần giữ reader tương thích, converter hoặc roll forward. Không flush toàn bộ Redis/cache để “làm sạch” candidate nếu việc đó làm mất session và dữ liệu dùng chung.

### 12.4. External side effect

Payment, email, webhook, file và workflow ngoài database cần reconciliation hoặc compensation. Ví dụ, nếu candidate đã gửi yêu cầu thanh toán, route rollback không hoàn tác giao dịch đó. Cần dùng idempotency key và đối soát với provider.

## 13. GitOps, Helm và lịch sử release

### 13.1. Helm rollback

Helm lưu revision của release. Có thể xem lịch sử và rollback về revision trước theo quy trình vận hành:

~~~bash
helm history orders-api -n production
helm rollback orders-api 12 -n production --wait
~~~

Đây là ví dụ; revision 12 chỉ là số giả định. Cần xác nhận chart revision, values, hook và resource ownership. Helm rollback có thể chạy hook hoặc thay Kubernetes resource, nhưng không tự đảo database migration hoặc dữ liệu ứng dụng.

### 13.2. GitOps revert

Với GitOps, rollback thường là revert commit cấu hình hoặc khôi phục desired state về revision trước. Sau khi controller reconcile, cần xác minh cluster đã hội tụ.

Không được giả định revert commit đồng nghĩa tất cả resource đã quay về ngay. Reconciliation, health check, image pull và readiness vẫn cần thời gian.

### 13.3. Giữ lịch sử đủ lâu

Đảm bảo retention của:

- Container image/package.
- Deployment/ReplicaSet revision.
- Helm release history.
- Git commit và tag.
- ConfigMap/Secret version reference.
- Route policy.
- Migration artifact và release record.

Nếu một thành phần bị dọn sớm, runbook rollback có thể không còn đủ đầu vào để thực hiện.

## 14. Quan sát và xác minh sau rollback

Rollback chỉ được xem là thành công khi request và nghiệp vụ đã phục hồi. Cần quan sát:

| Nhóm | Chỉ số/bằng chứng | Điều cần xác nhận |
|---|---|---|
| Routing | Backend weight, route version, target health | Request mới đi tới đúng backend |
| Instance | Image digest, replica availability, restart count | Đúng artifact cũ đang chạy |
| Config | Config revision, flag value, controller sync | Cấu hình mong muốn đã hội tụ |
| Health | 5xx, timeout, latency, readiness | Runtime ổn định |
| Capacity | CPU, memory, pool, queue lag | Backend đích chịu được traffic |
| Session | Login reset, session miss, deserialize error | Phiên người dùng tiếp tục được |
| Data | Transaction consistency, reconciliation | Dữ liệu không sai lệch thêm |
| Events | Publish/consume, retry, DLQ | Message tồn đọng được xử lý đúng |
| Business | Checkout/payment/order success | Kết quả nghiệp vụ đã phục hồi |

### 14.1. So sánh với baseline

Không chỉ xác nhận metric quay về “màu xanh”. So sánh với baseline trước release:

- Error rate theo route và version.
- p95/p99 latency.
- Throughput.
- Tỷ lệ nghiệp vụ thành công.
- Queue lag và thời gian xử lý.
- Tỷ lệ session reset.
- Resource saturation.

Nếu error rate giảm nhưng business success vẫn thấp, rollback chưa hoàn tất.

### 14.2. Giữ candidate để điều tra

Sau route rollback, có thể giữ candidate không nhận traffic để thu thập:

- Log và trace.
- Heap/core dump nếu được phép.
- Runtime metric.
- Config snapshot.
- Release metadata.
- Thời điểm request bắt đầu lỗi.

Trước khi giữ instance lâu, đánh giá chi phí và bảo mật dữ liệu. Nếu cần dừng candidate, hãy lưu bằng chứng cần thiết trước.

## 15. Bài thực hành: quay lui bằng route, instance và config

### Mục tiêu

Mô phỏng dịch vụ orders-api triển khai Blue-Green và Rolling Update. Người học phải xử lý ba sự cố khác nhau và chọn cách quay lui phù hợp, sau đó xác minh request và nghiệp vụ đã phục hồi.

### Chuẩn bị

- Kubernetes cluster hoặc môi trường cloud thử nghiệm.
- Artifact stable V1 và candidate V2 có image digest riêng.
- Hai Deployment hoặc hai pool backend.
- Gateway/Ingress có thể thay đổi route weight.
- ConfigMap/feature flag có version.
- Dashboard phân biệt release và backend.
- Synthetic checkout dùng dữ liệu thử nghiệm.
- Database có schema tương thích V1/V2.
- Runbook và release record mẫu.

### Kịch bản A — Candidate lỗi, Blue vẫn healthy

1. Deploy Blue V1 và Green V2.
2. Xác minh cả hai pool Ready, registered và có đủ capacity.
3. Chuyển 10% traffic sang Green.
4. Mô phỏng 5xx tăng ở Green.
5. Pause promotion và đưa Green weight về 0.
6. Xác minh request mới đi tới Blue.
7. Theo dõi active connection và drain Green.
8. Chạy synthetic checkout và kiểm tra business metric.
9. Giữ Green để điều tra.

Câu hỏi: Vì sao route rollback phù hợp hơn việc dựng lại Blue trong tình huống này?

### Kịch bản B — Rolling Update dùng image lỗi

1. Deploy V2 qua Rolling Update.
2. Mô phỏng lỗi logic xuất hiện trên mọi Pod V2.
3. Pause rollout.
4. Xác định revision và digest V1 đã được phê duyệt.
5. Kiểm tra schema và dữ liệu có tương thích V1 không.
6. Thực hiện rollout undo hoặc cập nhật Pod template về digest V1.
7. Chờ Pod V1 Ready và endpoint hội tụ.
8. Kiểm tra toàn bộ replica, error rate và latency.
9. Xác minh background worker cũng đã về phiên bản tương thích.

Câu hỏi: Vì sao rollout undo không tự hoàn tác migration database?

### Kịch bản C — Feature flag hoặc config gây lỗi

1. Deploy image V2 đã qua kiểm thử.
2. Bật feature flag mới cho một cohort.
3. Mô phỏng lỗi checkout chỉ xuất hiện khi flag bật.
4. Tắt flag hoặc khôi phục config revision trước.
5. Xác minh V2 xử lý lại request theo behavior ổn định.
6. Kiểm tra config controller đã reconcile.
7. Đánh giá dữ liệu được ghi trong thời gian flag bật.
8. Nếu config rollback không đủ, lập phương án instance rollback hoặc forward fix.

Câu hỏi: Vì sao tắt feature flag không tự xóa dữ liệu được tạo khi tính năng bật?

### Bảng ghi kết quả

| Kịch bản | Hành động chọn | Trạng thái trước | Kết quả sau | Bằng chứng |
|---|---|---|---|---|
| A: Green lỗi | Route rollback |  |  |  |
| B: Image V2 lỗi | Instance rollback |  |  |  |
| C: Flag/config lỗi | Configuration rollback |  |  |  |

### Tiêu chí hoàn thành

- Phân biệt được ba cách rollback.
- Route rollback xác minh được backend đích healthy và đủ capacity.
- Instance rollback dùng đúng artifact digest/revision.
- Config rollback khôi phục đúng revision và có audit.
- Kiểm tra compatibility database, event, session và cache.
- Có xử lý connection drain và sticky session.
- Smoke test và business metric đạt sau rollback.
- Có release record nêu rõ quyết định và bằng chứng.

## 16. Checklist trước khi phát hành

- [ ] Có backend stable hoặc artifact cũ đã biết là tốt.
- [ ] Artifact cũ được giữ trong registry theo rollback window.
- [ ] Image/package được tham chiếu bằng digest hoặc version bất biến.
- [ ] Backend cũ có thể được khởi động và warm-up.
- [ ] Capacity stable đủ nhận traffic sau route rollback.
- [ ] Route/weight policy có thể được khôi phục và đã thử.
- [ ] DNS không bị dùng như công tắc tức thời nếu TTL/cache chưa được kiểm chứng.
- [ ] ConfigMap/Secret/feature flag có version và audit.
- [ ] GitOps/Helm history đủ để khôi phục desired state.
- [ ] Code cũ tương thích với schema và dữ liệu hiện tại.
- [ ] Event/message mới có consumer tương thích.
- [ ] Session/token/cache format có reader tương thích.
- [ ] WebSocket/gRPC và connection dài có drain/reconnect.
- [ ] Có runbook cho route, instance và config rollback.
- [ ] Có điều kiện dừng nếu backend đích không healthy hoặc dữ liệu không tương thích.
- [ ] Có smoke test và business check sau rollback.
- [ ] Có metric phân biệt release, backend, route và config revision.
- [ ] Candidate được giữ đủ lâu để thu thập bằng chứng nếu cần.
- [ ] Side effect và giao dịch đã phát sinh có phương án reconciliation.
- [ ] Rollback đã được diễn tập trong môi trường tương đương production.

## 17. Tự đánh giá

Người học hoàn thành bài khi có thể nhận diện lỗi nằm ở routing, instance hay configuration và chọn hành động quay lui tương ứng. Người học cần chứng minh backend đích còn healthy, artifact/config revision chính xác, dữ liệu tương thích và traffic thực tế đã chuyển về trạng thái ổn định.

**Sai lầm cần tránh:** đổi route về backend cũ đã bị scale down; dùng mutable image tag; nghĩ Deployment rollback sẽ đảo migration; revert config trước khi code tương thích; xóa candidate ngay khi weight về 0; bỏ qua sticky session và connection dài; hoặc kết luận thành công chỉ dựa trên Pod Ready.

Kết quả cuối cùng là một runbook quay lui có thể thực thi: biết khi nào đổi route, khi nào thay instance, khi nào khôi phục cấu hình; xác minh compatibility trước hành động; drain kết nối; theo dõi runtime và business outcome; và giữ đủ bằng chứng để tiếp tục điều tra hoặc roll forward.

