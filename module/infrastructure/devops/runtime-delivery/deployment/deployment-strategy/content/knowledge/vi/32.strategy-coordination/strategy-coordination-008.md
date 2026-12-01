# So sánh các phương án theo mục tiêu, điều kiện, chi phí và khả năng phục hồi

**Chương: Phối hợp chiến lược**

Bài học thuộc dịch vụ DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY. Nội dung tổng hợp cách chọn và phối hợp Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên, rủi ro và khả năng phục hồi. Người học vận hành trên Kubernetes hoặc cloud, chuyển traffic, kiểm tra health, quan sát release, bảo đảm tương thích dữ liệu và rollback.

Không có chiến lược triển khai tốt nhất cho mọi hệ thống. Recreate giảm độ phức tạp và nhu cầu chạy hai pool lâu dài nhưng thường tạo downtime. Rolling Update thay thế dần workload và thường phù hợp với service stateless có readiness tốt. Blue-Green giữ hai môi trường để chuyển traffic nhanh nhưng cần thêm capacity và kỷ luật dữ liệu. Canary giới hạn exposure ban đầu để quan sát tác động thật, đổi lại cần routing, telemetry và quy trình đánh giá đủ tin cậy.

Việc lựa chọn phải bắt đầu từ mục tiêu phục vụ và phục hồi, sau đó mới đến công cụ. Một chiến lược chỉ an toàn khi workload, database, queue, config, identity, traffic routing và monitoring đều hỗ trợ cách chuyển đổi đó. Bài học cung cấp một framework để ra quyết định, đánh giá chi phí toàn vòng đời release và xác minh phương án đã chọn bằng diễn tập.

## 1. Bắt đầu từ mục tiêu vận hành

Trước khi chọn chiến lược, xác định điều gì quan trọng nhất với service:

- **Availability:** có chấp nhận downtime hay phải duy trì request liên tục?
- **Recovery time:** cần quay lại trạng thái ổn định trong bao lâu?
- **Blast radius:** có thể giới hạn số người dùng hoặc workload bị ảnh hưởng không?
- **Change confidence:** cần quan sát Candidate trên traffic thật đến mức nào?
- **Capacity:** có đủ compute, database connection, IP và quota cho các version cùng tồn tại không?
- **Data safety:** code cũ và mới có đọc/ghi cùng schema, event và dữ liệu được không?
- **Operational simplicity:** đội vận hành có thể quản lý routing, controller và runbook phức tạp đến đâu?
- **Cost:** ngân sách cho overlap capacity và thời gian giữ rollback reserve là bao nhiêu?

Đặt mục tiêu định lượng. Ví dụ: downtime tối đa 2 phút, RTO rollback dưới 5 phút, không mất job đã nhận, Candidate bắt đầu ở 5% traffic, giữ Stable đủ nhận 100% tải và không vượt ngân sách node-hour đã duyệt.

Nếu mục tiêu mâu thuẫn, ghi rõ trade-off. Ví dụ muốn rollback traffic trong vài giây nhưng không muốn giữ capacity dự phòng sẽ đòi hỏi autoscaling rất nhanh; điều này phải được benchmark, không thể giả định.

## 2. Bốn chiến lược giải quyết các bài toán khác nhau

| Chiến lược | Cách thay thế | Downtime thường gặp | Nhu cầu tài nguyên overlap | Cách phục hồi chính |
|---|---|---|---|---|
| Recreate | Dừng version cũ rồi tạo version mới | Có thể có downtime trong lúc chuyển | Thấp hơn nếu chỉ một pool chạy tại một thời điểm | Dựng lại version cũ hoặc failover |
| Rolling Update | Thay Pod/instance theo từng đợt | Có thể gần zero nếu capacity và readiness đủ | Tăng theo surge và Pod terminating | Rollout undo hoặc apply manifest cũ |
| Blue-Green | Dựng pool mới song song rồi chuyển route | Thường rất thấp khi cutover được chuẩn bị tốt | Cao; thường giữ gần hai pool đủ tải | Chuyển route về pool cũ |
| Canary | Chuyển một phần traffic/job sang Candidate rồi tăng dần | Thường rất thấp nếu Stable còn phục vụ | Phụ thuộc traffic share, min replicas và rollback reserve | Giảm Candidate exposure về 0 và phục hồi Stable |

Các mô tả là đặc tính điển hình, không phải cam kết tuyệt đối. Downtime còn phụ thuộc startup, readiness, session, database migration, routing propagation, DNS cache, connection drain và dependency.

## 3. Recreate: chọn sự đơn giản khi downtime chấp nhận được

Recreate dừng workload cũ trước khi tạo workload mới. Nó thường phù hợp khi:

- Ứng dụng nội bộ có maintenance window được chấp thuận.
- Workload batch có thể dừng giữa hai chu kỳ.
- Service có failover ở lớp khác.
- Không thể chạy hai version đồng thời do giới hạn license, thiết bị hoặc exclusive lock.
- Thay đổi runtime/OS yêu cầu dừng hẳn instance cũ.
- Capacity quá hạn chế để duy trì hai pool.

Ưu điểm:

- Quy trình dễ hiểu và ít trạng thái version cùng tồn tại.
- Không cần duy trì hai pool đầy đủ trong toàn bộ rollout.
- Tránh một số vấn đề mixed-version khi ứng dụng không tương thích giữa hai version.

Chi phí và rủi ro:

- Có thể có downtime trong lúc shutdown, startup, warm-up và health check.
- Request/session đang xử lý có thể bị ngắt nếu không drain.
- Worker có thể mất job in-flight hoặc hết lease.
- Rollback cần dựng lại version cũ, không nhất thiết tức thời.
- Nếu database migration đã destructive, dựng lại code cũ vẫn có thể không chạy được.

Recreate không có nghĩa là không cần rollback plan. Cần lưu image/config cũ, capacity để dựng lại, data recovery plan và cách chuyển traffic/failover.

## 4. Rolling Update: cân bằng availability và chi phí

Rolling Update thay Pod hoặc instance theo từng đợt. Version cũ và mới cùng tồn tại trong một khoảng ngắn, nhưng không nhất thiết phải giữ hai pool độc lập đủ tải trong thời gian dài.

Phù hợp khi:

- Service stateless hoặc có session externalized.
- Readiness probe phản ánh đúng khả năng nhận traffic.
- Version mới và cũ tương thích trong thời gian overlap.
- Cluster có đủ capacity cho surge.
- Có thể quan sát health theo từng Pod/ReplicaSet.

Ưu điểm:

- Thường giữ service hoạt động trong lúc thay thế.
- Chi phí overlap có thể thấp hơn Blue-Green.
- Deployment controller hỗ trợ tiến triển và rollback Pod template.
- Phù hợp với nhiều service Kubernetes tiêu chuẩn.

Rủi ro:

- Pod cũ và mới có thể xử lý request đồng thời; schema/config phải tương thích.
- maxSurge tăng nhu cầu placement; maxUnavailable có thể giảm capacity phục vụ.
- Pod Terminating vẫn có thể giữ tài nguyên và connection.
- Readiness sai có thể đưa Pod chưa sẵn sàng vào Service.
- Rollback Deployment không hoàn tác database hoặc side effect.

Ví dụ Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 8
  revisionHistoryLimit: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 25%
      maxUnavailable: 0
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api@sha256:0123456789abcdef
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
          resources:
            requests:
              cpu: 500m
              memory: 1Gi
~~~

Với 8 replica, maxSurge 25% tương đương tối đa 2 Pod surge sau khi làm tròn lên. Cấu hình maxUnavailable bằng 0 giữ mục tiêu availability trong rollout nhưng đòi hỏi chỗ schedule cho Pod mới. Cần tính thêm terminating overlap, sidecar và node constraints.

## 5. Blue-Green: đổi môi trường bằng một lần chuyển route

Blue-Green duy trì hai môi trường:

- Blue đang phục vụ production.
- Green được triển khai, kiểm tra và warm-up độc lập.
- Khi Green đạt gate, traffic được chuyển từ Blue sang Green.
- Blue được giữ lại trong rollback window nếu cần chuyển traffic ngược.

Phù hợp khi:

- Cần cutover nhanh và rollback traffic nhanh.
- Có capacity để chạy hai pool.
- Routing có thể chuyển giữa hai target rõ ràng.
- Candidate cần kiểm thử trong môi trường gần production trước cutover.
- Muốn tách quá trình tạo workload khỏi thời điểm chuyển traffic.

Ưu điểm:

- Có thể xác minh Green trước khi nhận production traffic.
- Cutover traffic đơn giản khi routing đã chuẩn bị.
- Blue có thể là rollback target nếu vẫn healthy và đủ capacity.
- Giới hạn sự phụ thuộc vào rollout từng Pod tại thời điểm cutover.

Rủi ro và chi phí:

- Compute có thể gần gấp đôi trong thời gian overlap.
- Hai pool có thể làm tăng database connection, cache, queue và telemetry load.
- Session, sticky routing và connection dài hạn có thể tiếp tục đến Blue sau cutover.
- Blue có thể không tương thích với dữ liệu do Green ghi.
- Nếu scale-down Blue quá sớm, rollback không còn tức thời.

Blue-Green chỉ là rollback nhanh ở lớp traffic khi dữ liệu và dependency tương thích. Nếu Green đã thay schema hoặc ghi event mà Blue không hiểu, chuyển route về Blue có thể làm service lỗi hoặc dữ liệu sai.

## 6. Canary: giới hạn exposure để học từ production

Canary đưa một phần traffic hoặc một nhóm workload đến Candidate. Nếu metrics và business checks đạt, tăng tỷ lệ theo từng wave; nếu không, giảm exposure hoặc rollback.

Ví dụ wave:

~~~text
0% -> 1% -> 5% -> 10% -> 25% -> 50% -> 100%
~~~

Phù hợp khi:

- Release có rủi ro hành vi hoặc hiệu năng chưa chắc chắn.
- Có traffic routing theo version/cohort.
- Metrics có thể phân biệt Stable và Candidate.
- Có đủ sample để đánh giá.
- Stable còn capacity nhận lại traffic khi rollback.
- Nhóm có người trực và quyền quyết định trong observation window.

Ưu điểm:

- Giới hạn blast radius ban đầu.
- Quan sát Candidate với traffic thực tế.
- Có thể dừng tăng exposure khi có dấu hiệu xấu.
- Hữu ích cho thay đổi query, cache, runtime, API và business logic.

Rủi ro và chi phí:

- Cần routing control và telemetry theo version.
- Candidate traffic nhỏ có thể chưa đủ sample để phát hiện lỗi hiếm.
- Traffic cohort có thể không đại diện toàn bộ người dùng.
- Stable và Candidate có thể cùng ghi database/queue.
- Stable cần rollback reserve hoặc scale-up đủ nhanh.
- Thời gian quan sát kéo dài làm tăng chi phí overlap.

Canary không phải chỉ deploy 2 Pod rồi gắn 5% traffic. Cần xác định request nào được chọn, sample size, thời gian quan sát, điều kiện tăng/giảm và cách xử lý in-flight request.

## 7. Chọn theo downtime và recovery objective

| Nhu cầu | Recreate | Rolling Update | Blue-Green | Canary |
|---|---|---|---|---|
| Có maintenance window | Rất phù hợp | Có thể dùng | Có thể dư thừa | Có thể dư thừa |
| Downtime rất thấp | Cần failover ngoài | Phù hợp nếu probe/capacity tốt | Phù hợp nếu cutover tốt | Phù hợp nếu Stable luôn phục vụ |
| Cutover nhanh | Không phải ưu thế | Theo từng Pod | Ưu thế rõ | Tăng theo wave |
| Rollback traffic trong vài giây | Không nếu phải dựng lại | Phụ thuộc rollout | Có thể nếu pool cũ sẵn sàng | Có thể giảm weight nhanh |
| Quan sát Candidate theo exposure | Hạn chế | Quan sát theo Pod | Có thể test trước cutover | Ưu thế rõ |
| Không có spare capacity | Có thể phù hợp nếu downtime chấp nhận | Cần surge hoặc unavailable budget | Thường khó | Cần Candidate min và Stable reserve |

Đặt RTO cho từng lớp:

- **Traffic RTO:** thời gian route về version ổn định.
- **Application RTO:** thời gian workload ổn định có đủ replica.
- **Data RTO:** thời gian phục hồi tính toàn vẹn dữ liệu.
- **Business RTO:** thời gian nghiệp vụ thực sự hoạt động lại.

Không dùng thời gian đổi route làm đại diện cho toàn bộ RTO.

## 8. Chọn theo rủi ro và blast radius

Rủi ro có thể được phân tích theo xác suất, mức ảnh hưởng và khả năng phát hiện sớm.

| Rủi ro | Recreate | Rolling Update | Blue-Green | Canary |
|---|---|---|---|---|
| Downtime khi startup lỗi | Cao hơn nếu không có failover | Thấp hơn nếu còn Pod available | Thấp nếu Blue giữ traffic | Thấp nếu Stable giữ traffic |
| Mixed-version compatibility | Ít overlap app | Cần kiểm soát chặt | Cần kiểm soát giữa hai pool | Cần kiểm soát trong thời gian dài hơn |
| Blast radius của lỗi logic | Có thể toàn bộ sau cutover | Tăng theo tốc độ rollout | Có thể toàn bộ sau cutover | Giới hạn ban đầu theo exposure |
| Routing complexity | Thấp | Thấp đến vừa | Vừa | Cao hơn |
| Capacity pressure | Thấp hơn | Surge có kiểm soát | Cao | Tùy reserve và Candidate size |
| Rollback data risk | Có | Có | Có | Có |

Canary thường giảm blast radius của lỗi có thể quan sát qua metrics. Nó không bảo vệ khỏi lỗi chỉ xảy ra với một loại dữ liệu hiếm, lỗi delayed job hoặc side effect không thể đảo ngược nếu sample không chạm vào tình huống đó.

Blue-Green giúp chuyển traffic nhanh nhưng không tự làm database trở nên reversible. Rolling Update giữ availability nhưng mixed-version có thể kéo dài. Recreate giảm thời gian mixed-version nhưng đổi lại downtime.

## 9. Chọn theo workload: stateless API, stateful service và worker

| Workload | Cân nhắc chính | Phương án thường phù hợp |
|---|---|---|
| Stateless HTTP API | Readiness, capacity, schema compatibility | Rolling Update; Canary nếu cần kiểm chứng hành vi |
| API có rủi ro cao | Routing theo version, metrics và rollback reserve | Canary hoặc Blue-Green |
| WebSocket/gRPC dài hạn | Connection drain, session affinity, graceful shutdown | Rolling với drain kỹ hoặc Blue-Green có connection migration |
| Stateful service | Volume, leader, quorum, data migration | Stateful rollout có thứ tự; có thể cần maintenance |
| Queue consumer | Partition, lease, ack/commit, idempotency | Rolling có drain; Canary bằng stream/partition isolation |
| Batch job | Lịch chạy, checkpoint, duplicate job | Recreate giữa chu kỳ hoặc versioned job |
| Database/schema | Expand-contract, backward compatibility, restore | Migration riêng có gate; không coi là app rollout đơn giản |
| Node/OS/runtime upgrade | Eviction, disruption budget, capacity | Node pool replacement hoặc staged drain |

Một chiến lược có thể khác nhau giữa API và worker trong cùng một release. API dùng Canary 5%, worker dùng staged consumer group migration, còn schema dùng expand-contract. Release plan phải phối hợp chúng theo thứ tự dependency.

## 10. Điều kiện tiên quyết về dữ liệu và schema

Mọi chiến lược có overlap version đều cần tương thích dữ liệu. Ngay cả Recreate cũng có thể rollback code về schema đã thay đổi.

Dùng Expand-Contract:

1. **Expand:** thêm cột/bảng/index mới theo cách code cũ vẫn hoạt động.
2. **Compatible release:** triển khai code đọc/ghi tương thích với schema cũ và mới.
3. **Backfill:** chuyển dữ liệu theo batch có checkpoint.
4. **Switch:** chuyển read/write sang cấu trúc mới và kiểm tra invariant.
5. **Retire old version:** xác minh không còn Pod, worker hoặc consumer cần schema cũ.
6. **Contract:** xóa cấu trúc cũ trong một release riêng sau rollback window.

Trước khi rollback, hỏi:

- Candidate đã ghi dữ liệu theo semantics mới chưa?
- Code cũ có đọc được dữ liệu hiện tại không?
- Message/event mới có consumer cũ hiểu được không?
- Migration có thể reverse thật sự hay chỉ có script down?
- Có transaction hoặc side effect bên ngoài cần compensation không?
- Backup/PITR có restore test và reconcile plan không?

Nếu code cũ không tương thích, roll-forward hoặc compensation có thể an toàn hơn application rollback.

## 11. Điều kiện về traffic routing và session

Rolling Update có thể dùng Service selector để gửi traffic đến Pod Ready. Blue-Green và Canary thường cần routing theo pool/version, ingress, gateway hoặc service mesh.

Kiểm tra:

- Route weight có được cập nhật nhất quán không.
- DNS TTL và client cache có làm traffic tiếp tục đến endpoint cũ không.
- Sticky session có giữ user ở version cũ không.
- HTTP keep-alive, HTTP/2, gRPC và WebSocket có được drain không.
- Request đang xử lý được hoàn tất hay bị ngắt.
- Internal service-to-service traffic có đi theo cùng policy không.
- Background worker có được điều khiển riêng không.

Đưa Candidate weight về 0 ngăn request mới theo routing policy, nhưng không tự kết thúc connection cũ, job đang chạy hoặc consumer đang giữ lease.

## 12. Điều kiện về health check và observability

Một chiến lược chỉ có thể tự động tiến triển nếu health gate đáng tin.

| Loại kiểm tra | Câu hỏi cần trả lời |
|---|---|
| Startup | Ứng dụng đã khởi tạo xong chưa? |
| Readiness | Pod có thể nhận request/job không? |
| Liveness | Process có cần restart không? |
| Dependency | DB, cache, broker và API có hoạt động trong ngưỡng không? |
| Synthetic | Luồng nghiệp vụ quan trọng có thành công không? |
| SLI/SLO | Availability, latency, error và saturation có đạt không? |
| Data integrity | Record, event, ordering và invariant có đúng không? |
| Telemetry | Metrics/log/trace còn fresh và đủ sample không? |

Không dùng liveness probe để kiểm tra mọi dependency vì một dependency chập chờn có thể gây restart storm. Readiness có thể loại Pod khỏi traffic khi dependency bắt buộc không đáp ứng, nhưng phải tránh làm toàn bộ replicas cùng unready do một dependency dùng chung.

Với Canary, metrics phải được phân tách theo version. Với Blue-Green, cần kiểm tra Green trước cutover và quan sát Blue/Green sau cutover. Với Rolling, cần quan sát ReplicaSet mix và Pod condition. Với Recreate, cần có synthetic check trước khi mở lại traffic.

## 13. So sánh chi phí toàn vòng đời

Chi phí của chiến lược gồm compute, dependency, vận hành và rủi ro.

| Thành phần chi phí | Recreate | Rolling Update | Blue-Green | Canary |
|---|---|---|---|---|
| Compute overlap | Thường thấp | Vừa, theo surge | Cao, thường gần hai pool | Vừa đến cao tùy reserve |
| Network/LB | Thấp đến vừa | Thấp đến vừa | Thêm target/routing | Thêm policy/telemetry |
| Database/cache | Warm-up và startup | Mixed-version load | Hai pool có thể cùng tạo tải | Candidate cộng Stable |
| Tooling | Đơn giản hơn | Kubernetes native thường đủ | Cần pool và switch control | Cần progressive delivery/analysis |
| Nhân lực trực | Tập trung vào downtime/cutover | Theo dõi rollout | Theo dõi cutover/rollback | Cần quan sát từng wave |
| Chi phí lỗi | Có thể cao do downtime | Tăng theo rollout | Có thể cao nếu lỗi sau cutover | Thường giảm exposure ban đầu |

Tính chi phí theo thời gian overlap:

~~~text
C_rollout =
  C_compute
  + C_storage
  + C_network
  + C_load_balancer
  + C_database_cache_broker
  + C_observability
  + C_license
  + C_operations
~~~

Không nhân đơn giá Pod với số replica rồi coi là bill. Cloud có thể tính theo node-hour, instance-hour, IOPS, egress, LB rule, telemetry ingestion và license. Pod surge có thể không tăng bill nếu còn capacity trên node; ngược lại một Pod Pending có thể kích hoạt node mới.

So sánh thêm chi phí kỳ vọng của downtime và incident. Chiến lược rẻ nhất về compute không nhất thiết rẻ nhất cho doanh nghiệp.

## 14. Ma trận điều kiện lựa chọn nhanh

| Điều kiện chính | Ưu tiên xem xét | Lý do |
|---|---|---|
| Downtime được chấp nhận, capacity rất hạn chế | Recreate | Đơn giản và ít overlap |
| Service stateless, readiness tốt, cluster còn surge | Rolling Update | Cân bằng availability và vận hành |
| Cần cutover/rollback traffic nhanh, có spare capacity | Blue-Green | Hai pool tách biệt |
| Thay đổi có bất định cao, cần giới hạn exposure | Canary | Tăng traffic theo bằng chứng |
| Cần thử Candidate trước khi nhận production traffic | Blue-Green hoặc Canary 0% | Health/smoke test độc lập |
| Lỗi chỉ phát hiện qua traffic cohort | Canary | Quan sát nhóm nhỏ có kiểm soát |
| Không thể chạy hai version cùng lúc | Recreate hoặc staged maintenance | Tránh mixed-version |
| Worker có ordering/lease phức tạp | Staged consumer migration | Điều khiển ownership riêng |
| Schema có thay đổi phá tương thích | Không chọn strategy để che vấn đề | Cần expand-contract hoặc data recovery |

Ma trận là điểm bắt đầu. Phải xác minh điều kiện thực tế của service trước khi chốt.

## 15. Kết hợp chiến lược thay vì ép toàn bộ release vào một mẫu

Một release lớn có thể dùng nhiều cách:

- Dùng Blue-Green cho gateway hoặc control plane để chuẩn bị môi trường mới.
- Dùng Canary cho API có traffic lớn để đánh giá hành vi.
- Dùng Rolling Update cho stateless internal service.
- Chuyển worker theo consumer group/partition với drain và checkpoint.
- Chạy schema expand trước khi deploy code.
- Chỉ contract schema sau khi hết rollback window.

Ví dụ release catalog:

~~~mermaid
flowchart TD
    A["Expand database schema"] --> B["Deploy Candidate API at 0%"]
    B --> C["Health and synthetic checks"]
    C --> D["Canary 5% then 20%"]
    D --> E["Promote API to 100%"]
    E --> F["Roll workers in controlled waves"]
    F --> G["Observe data and queue invariants"]
    G --> H["End rollback window"]
    H --> I["Contract old schema"]
~~~

Thứ tự cần phản ánh dependency. Nếu Candidate API cần field mới, schema phải được expand trước. Nếu worker mới phát event mà API cũ không hiểu, consumer/producer compatibility phải được xử lý trước khi bật write path.

## 16. Quy trình ra quyết định có thể lặp lại

Dùng chuỗi câu hỏi:

1. Downtime có được phép không? Nếu có, Recreate có thể là lựa chọn.
2. Workload có stateless và mixed-version compatible không? Nếu có, Rolling Update là ứng viên tốt.
3. Có đủ capacity để giữ hai pool và cần cutover nhanh không? Xem Blue-Green.
4. Cần quan sát Candidate với traffic thật và giới hạn blast radius không? Xem Canary.
5. Có thể đo health, SLI và business result theo version không? Nếu không, chưa nên tự động tăng wave.
6. Data/schema có tương thích và rollback được không? Nếu không, xử lý migration trước.
7. Stable có đủ capacity nhận lại traffic không? Nếu không, tính scale-up time và RTO.
8. Team có thể vận hành routing/controller và incident runbook không? Nếu không, giảm độ phức tạp hoặc đầu tư automation.

~~~mermaid
flowchart TD
    A["Xác định SLO, RTO, downtime và data constraints"] --> B{"Downtime chấp nhận được?"}
    B -->|Có| C{"Hai version có thể cùng chạy?"}
    C -->|Không| R["Recreate"]
    C -->|Có| D{"Cần kiểm chứng traffic thật?"}
    D -->|Không| W["Rolling Update"]
    D -->|Có| K["Canary"]
    B -->|Không| E{"Có đủ capacity cho hai pool?"}
    E -->|Có| F{"Cần cutover nhanh hay exposure tăng dần?"}
    F -->|Cutover nhanh| G["Blue-Green"]
    F -->|Exposure tăng dần| K
    E -->|Không| H{"Có thể cấp surge hoặc reserve?"}
    H -->|Có| W
    H -->|Không| I["Thiết kế lại capacity/failover hoặc maintenance window"]
    R --> J["Kiểm tra data, health và recovery gates"]
    W --> J
    G --> J
    K --> J
    I --> J
~~~

Nếu thiếu observability hoặc data compatibility, kết quả không phải chọn một strategy khác để né điều kiện đó; cần khắc phục prerequisite trước release.

## 17. Ví dụ chấm điểm theo mục tiêu

Giả sử service có yêu cầu:

- Downtime gần 0.
- Release có thay đổi business logic mới.
- Có thể phân tách traffic theo version.
- Có capacity giữ Stable đủ 100% traffic.
- Có SLI theo version và synthetic transaction.
- Database migration theo expand-contract.

Có thể dùng ma trận chấm điểm 1–5, trong đó 5 là phù hợp hơn với mục tiêu. Trọng số phải do owner xác nhận.

| Tiêu chí | Trọng số | Recreate | Rolling | Blue-Green | Canary |
|---|---:|---:|---:|---:|---:|
| Downtime thấp | 25% | 1 | 4 | 5 | 5 |
| Giới hạn blast radius | 25% | 1 | 3 | 3 | 5 |
| Chi phí capacity | 15% | 5 | 4 | 2 | 3 |
| Đơn giản vận hành | 10% | 5 | 4 | 3 | 2 |
| Rollback traffic nhanh | 15% | 2 | 3 | 5 | 4 |
| Quan sát Candidate theo wave | 10% | 1 | 2 | 3 | 5 |

Tính điểm tổng theo trung bình có trọng số: điểm tổng = Σ(trọng số_i × điểm_i) / Σ(trọng số_i). Với thang điểm 1–5 và tổng trọng số 100%, kết quả vẫn nằm trong khoảng 1–5. Đây chỉ là ví dụ minh họa; điểm số không thay thế kiểm tra prerequisite. Các điều kiện như data compatibility, capacity tối thiểu, rollback target và observability là hard gate: nếu một gate bắt buộc chưa đạt, loại phương án đó hoặc giữ release ở trạng thái hold dù điểm tổng cao. Nếu Candidate không tương thích schema, Canary vẫn có thể gây hỏng dữ liệu dù điểm tổng cao.

## 18. Các tình huống chọn sai và bài học

| Chọn sai | Hậu quả | Điều cần kiểm tra trước |
|---|---|---|
| Recreate cho API 24/7 không có failover | Downtime vượt SLO | Maintenance window, failover và RTO |
| Rolling với readiness chỉ kiểm tra process | Pod lỗi vẫn nhận traffic | Readiness theo khả năng phục vụ thực |
| Rolling surge nhưng không đủ node | Pod Pending, rollout treo | Allocatable, quota, topology và image pull |
| Blue-Green nhưng scale-down Blue sớm | Rollback không còn nhanh | Giữ reserve đến hết rollback window |
| Blue-Green với schema destructive | Blue không đọc được dữ liệu Green ghi | Expand-contract và compatibility |
| Canary nhưng sample quá ít | Lỗi hiếm không được phát hiện | Sample size, observation window và cohort |
| Canary chỉ nhìn CPU tổng | Candidate lỗi bị che bởi Stable | Metrics theo release/version |
| Canary worker dùng group riêng trên production topic | Hai group xử lý cùng message | Sandbox, stream copy và side-effect isolation |
| Rollback code nhưng không kiểm tra queue | Duplicate hoặc mất job | Ack/commit, lease, idempotency |
| Tự động tăng wave khi telemetry stale | Mở rộng lỗi khi không có bằng chứng | Gate freshness và UNKNOWN state |

## 19. Release gates dùng chung cho mọi chiến lược

Một release nên có các gate tối thiểu:

| Gate | Điều kiện đạt |
|---|---|
| Artifact | Image/package digest bất biến, provenance đã xác minh |
| Config | Config revision đúng, Secret reference hợp lệ |
| Capacity | Peak overlap, node/quota và dependency đủ |
| Health | Startup/readiness và dependency checks đạt |
| Routing | Traffic/target đúng với checkpoint |
| Observability | Metrics/log/trace fresh, phân tách version |
| Data | Schema/event tương thích, invariant được kiểm tra |
| Async work | Queue, worker, lease và in-flight job được quản lý |
| Recovery | Target rollback, RTO và data recovery plan rõ |
| Approval | Owner và người trực xác nhận gate cần thiết |

Không dùng một lệnh rollout status làm bằng chứng cho tất cả gate. Controller có thể báo hoàn tất trong khi business transaction, queue hoặc data integrity vẫn lỗi.

## 20. Recovery và rollback theo từng chiến lược

| Chiến lược | Hành động phục hồi | Điều kiện cần xác minh |
|---|---|---|
| Recreate | Dựng lại image/config cũ hoặc failover | Capacity, data/schema compatibility, startup time |
| Rolling Update | Rollout undo hoặc apply manifest cũ | Revision còn tồn tại, GitOps state, config và schema |
| Blue-Green | Route về Blue | Blue còn healthy/capacity, connection và data tương thích |
| Canary | Đưa Candidate weight về 0, phục hồi Stable | In-flight request/job, Stable reserve, side effect |

Quy trình chung:

1. Freeze việc tăng exposure.
2. Ghi release ID, image digest, config và schema version.
3. Xác định Candidate đã nhận traffic/job đến đâu.
4. Kiểm tra write, event, transaction và external side effect.
5. Chọn rollback code/route, roll-forward, compensation hoặc data recovery.
6. Thực hiện chuyển traffic và drain connection/worker.
7. Chạy synthetic transaction, kiểm tra SLI/SLO và data invariant.
8. Giữ observation window trước khi đóng incident.
9. Chỉ giải phóng old pool sau khi hết rollback window và có sign-off.

Rollback traffic không đồng nghĩa rollback dữ liệu. Nếu Candidate đã ghi schema hoặc event mới, version cũ phải hiểu được trạng thái hiện tại hoặc cần một phương án recovery riêng.

## 21. Runbook chọn và triển khai chiến lược

**Bước 1 – Viết mục tiêu release**

- Ghi SLO, downtime budget, RTO/RPO và blast radius.
- Xác định workload stateless/stateful/worker.
- Ghi capacity budget và thời gian overlap tối đa.

**Bước 2 – Kiểm tra prerequisite**

- Mixed-version compatibility.
- Database expand-contract và event schema.
- Health/readiness và synthetic tests.
- Routing, session và connection drain.
- Queue/job ownership và idempotency.
- Observability theo version.

**Bước 3 – Chọn strategy**

- Recreate nếu downtime được phép và có recovery plan.
- Rolling Update nếu service hỗ trợ mixed-version và surge.
- Blue-Green nếu cần cutover nhanh và có hai pool.
- Canary nếu cần giới hạn exposure và có đủ sample/telemetry.

**Bước 4 – Tính capacity và chi phí**

- Replica/VM overlap.
- Node allocatable, IP và quota.
- Database connection, cache, broker và storage.
- Rollback reserve và autoscaling latency.
- Chi phí theo thời gian giữ pool cũ.

**Bước 5 – Thực hiện theo checkpoint**

- Deploy Candidate.
- Health/smoke test.
- Chuyển traffic hoặc rollout wave.
- Quan sát SLI, dependency và data.
- Tăng/giữ/dừng/rollback theo gate.

**Bước 6 – Phục hồi nếu cần**

- Freeze exposure.
- Xác minh target và data compatibility.
- Rollback/roll-forward/compensate.
- Drain request/job và kiểm tra side effect.

**Bước 7 – Đóng release**

- Xác minh business flow và data integrity.
- Giữ rollback window theo policy.
- Scale-down old pool sau sign-off.
- Ghi actual downtime, peak capacity, cost và bài học.

## 22. Bài thực hành: chọn chiến lược cho ba workload

Thực hiện trong staging/lab với workload mẫu và dữ liệu giả.

**Tình huống A – API nội bộ có maintenance window**

- Service có thể ngừng 5 phút.
- Không có traffic bên ngoài trong cửa sổ.
- Capacity hạn chế.
- Chọn strategy và giải thích vì sao Recreate có thể phù hợp.
- Viết rollback plan nếu startup không đạt.

**Tình huống B – API catalog phục vụ liên tục**

- Yêu cầu downtime gần 0.
- Có Kubernetes Deployment, readiness probe và cluster spare capacity vừa phải.
- Schema thay đổi theo expand-contract.
- So sánh Rolling Update và Blue-Green về surge, peak node và rollback time.
- Chọn strategy phù hợp với budget.

**Tình huống C – Consumer xử lý đơn hàng**

- Message có ordering theo order ID.
- Candidate thay đổi logic tính trạng thái đơn.
- Có queue lag, DLQ và database side effect.
- Thiết kế staged consumer rollout hoặc Canary bằng stream/partition isolation.
- Xác minh idempotency, group ownership, ack/commit và data compatibility.

**Bước thực hiện chung**

1. Ghi mục tiêu, SLO, RTO và data constraints.
2. Chấm ma trận bốn chiến lược theo trọng số đã thống nhất.
3. Tính peak capacity và cost overlap.
4. Vẽ traffic/data flow và checkpoint.
5. Xác định health, telemetry và business gates.
6. Diễn tập pause, resume và rollback.
7. Đo thời gian phục hồi và ghi evidence.
8. Giải thích lựa chọn và điều kiện khiến lựa chọn thay đổi.

### Phiếu ghi nhận

| Nội dung | Kết quả cần ghi |
|---|---|
| Workload | API, stateful service, worker hoặc batch |
| Objectives | Downtime, SLO, RTO/RPO, blast radius |
| Data constraints | Schema, event, compatibility, side effects |
| Capacity | Steady, overlap, rollback reserve, quota |
| Routing | LB/gateway/Service/partition/cohort |
| Observability | Health, SLI, business metrics, sample window |
| Strategy scores | Điểm, trọng số và lý do |
| Recovery | Rollback/roll-forward/compensation |
| Cost | Compute, dependency, tooling và operations |
| Decision | Strategy được chọn và prerequisite còn thiếu |

## 23. Tiêu chí hoàn thành

Một quyết định triển khai đạt yêu cầu khi nhóm vận hành chứng minh được:

- Mục tiêu downtime, SLO, RTO/RPO và blast radius được định lượng.
- Recreate, Rolling Update, Blue-Green và Canary được phân biệt đúng về cơ chế.
- Trade-off giữa availability, overlap capacity, complexity và cost được giải thích.
- Workload stateless, stateful, long-lived connection và background worker được đánh giá riêng.
- Readiness, health, routing và observability đáp ứng chiến lược đã chọn.
- Peak capacity và rollback reserve đã được tính, bao gồm dependency và node quota.
- Database/schema/event tương thích trong thời gian version overlap.
- Session, queue, lease, in-flight job và side effect có kế hoạch xử lý.
- Rollback traffic và data recovery được phân biệt.
- Có checkpoint, release gate, runbook và người chịu trách nhiệm.
- Quyết định có thể thay đổi khi điều kiện capacity, SLO hoặc data compatibility thay đổi.
- Kết quả diễn tập được dùng để cập nhật strategy, capacity model và recovery objective.

Chọn chiến lược triển khai là quyết định phối hợp giữa mục tiêu dịch vụ, đặc điểm workload, dữ liệu, traffic, capacity, chi phí và năng lực vận hành. Recreate ưu tiên sự đơn giản khi downtime được phép; Rolling Update cân bằng availability với surge; Blue-Green ưu tiên cutover nhanh khi có hai pool; Canary ưu tiên giới hạn exposure và quan sát theo wave. Một release an toàn còn cần schema tương thích, health gate đáng tin, rollback reserve và quy trình phục hồi dữ liệu. Khi các điều kiện này được ghi rõ và diễn tập, nhóm có thể chọn phương án phù hợp cho từng service thay vì áp dụng một chiến lược duy nhất cho toàn hệ thống.
