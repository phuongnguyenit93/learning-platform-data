# Lựa chọn Recreate có kế hoạch cho thay đổi không hỗ trợ đa phiên bản

Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, Recreate là chiến lược triển khai phù hợp khi phiên bản cũ và phiên bản mới không thể cùng chạy trong một khoảng thời gian. Tình huống này thường xuất hiện khi thay đổi giao thức nội bộ không tương thích, thay đổi schema dữ liệu theo cách phá vỡ khả năng đọc/ghi của phiên bản cũ, nâng cấp runtime hoặc thư viện có trạng thái dùng chung không tương thích, hay chuyển đổi một thành phần chỉ cho phép một phiên bản hoạt động.

Recreate dừng các Pod của phiên bản cũ trước khi tạo Pod mới. Đổi lại, dịch vụ có một khoảng gián đoạn có chủ đích. Vì vậy lựa chọn Recreate cần đi kèm kế hoạch downtime, kiểm soát traffic, dừng producer/consumer, hoàn tất hoặc drain công việc đang chạy, sao lưu và migration dữ liệu, triển khai phiên bản mới, xác minh health rồi mới mở traffic lại. Nếu không thể chấp nhận downtime, cần xem xét lại thiết kế thay đổi để hỗ trợ tương thích nhiều phiên bản hoặc tạo ranh giới cô lập khác.

Bài học này giúp người học nhận diện trường hợp thực sự cần Recreate, phân biệt giới hạn tương thích với lựa chọn vận hành, lập kế hoạch downtime có thể đo lường, thực hiện rollout trên Kubernetes, bảo vệ dữ liệu và side effect, xác định điều kiện rollback/roll-forward và tổ chức diễn tập trước khi thực hiện trên production.

## 1. Vì sao có thay đổi không hỗ trợ đa phiên bản?

Trong nhiều chiến lược rollout, phiên bản cũ và mới cùng tồn tại trong một khoảng thời gian. Điều này chỉ an toàn khi hai phiên bản có thể cùng đọc/ghi dữ liệu, giao tiếp với nhau và xử lý trạng thái đang hoạt động.

Một thay đổi không hỗ trợ đa phiên bản có thể xảy ra khi:

- Phiên bản mới đổi wire protocol mà phiên bản cũ không parse được, hoặc ngược lại.
- Database migration đổi kiểu dữ liệu, rename/drop column hoặc thay semantics khiến binary cũ lỗi ngay khi truy vấn.
- Hai phiên bản dùng chung file/state/lock nhưng định dạng hoặc thuật toán không tương thích.
- Nâng cấp runtime/native library làm extension hoặc shared memory không thể cùng tồn tại.
- Thay đổi encryption/signing format khiến một phiên bản không thể đọc token hoặc ciphertext do phiên bản kia tạo.
- Chỉ có một leader/worker được phép chạy một loại tác vụ và hai phiên bản cùng hoạt động có thể tạo duplicate side effect.
- Thiết bị, agent hoặc protocol downstream chỉ cho phép một phiên bản client/server hoạt động tại một thời điểm.

Ví dụ: phiên bản `orders-api:v3` lưu `amount` bằng integer cents, còn phiên bản `v4` thay trường này thành decimal với semantics mới và bỏ logic đọc format cũ. Nếu `v3` còn chạy trong lúc migration đã chuyển dữ liệu sang format mới, request đến Pod cũ có thể lỗi hoặc ghi sai dữ liệu. Nếu `v4` chạy trước migration, nó cũng có thể không đọc được schema hiện tại. Khi không thể tạo giai đoạn tương thích, cần dừng workload cũ, chuyển dữ liệu có kiểm soát rồi mới chạy workload mới.

### 1.1. Đừng chọn Recreate chỉ vì muốn đơn giản

Việc old/new cùng chạy được thường đem lại lợi ích về availability và rollback. Trước khi chọn Recreate, hãy xác minh:

1. Có thể dùng expand-contract migration để old/new cùng hoạt động không?
2. Có thể thêm API/protocol version mới mà vẫn giữ endpoint cũ không?
3. Có thể dual-read/dual-write trong một giai đoạn có kiểm soát không?
4. Có thể tách candidate sang database, queue hoặc namespace riêng rồi cutover không?
5. Có thể chuyển state qua một adapter tương thích không?

Nếu có cách tương thích an toàn, Rolling Update, Blue-Green hoặc Canary thường giúp giảm downtime và giảm rủi ro cutover. Chọn Recreate khi đã xác định được điều kiện không thể chạy đồng thời và downtime được chấp nhận, đo lường, thông báo cũng như diễn tập.

## 2. Nhận diện incompatibility và đánh giá phạm vi ảnh hưởng

Không phải mọi thay đổi schema hoặc API đều buộc phải Recreate. Cần phân biệt thay đổi additive với thay đổi breaking.

| Thay đổi | Có thể tương thích nhiều phiên bản? | Cách tiếp cận thường dùng |
|---|---|---|
| Thêm nullable column hoặc field tùy chọn | Thường có, nếu code cũ bỏ qua field mới và code mới xử lý dữ liệu thiếu | Expand migration, deploy dần |
| Thêm endpoint/API version mới | Thường có nếu endpoint cũ vẫn tồn tại | Versioned API, route theo client |
| Thêm enum value | Phụ thuộc client có xử lý unknown value không | Kiểm tra tolerant reader; có thể cần rollout theo thứ tự |
| Đổi tên hoặc xóa column đang được code cũ dùng | Thường không nếu không có compatibility layer | Expand-contract hoặc Recreate nếu không thể duy trì cả hai |
| Đổi kiểu dữ liệu với semantics khác | Thường không nếu old/new cùng đọc ghi trực tiếp | Backfill/transform có kiểm soát; Recreate khi không thể dual-format |
| Đổi message schema phá vỡ consumer cũ | Không nếu producer mới gửi format consumer cũ không đọc được | Versioned topic/schema hoặc dừng producer-consumer theo thứ tự |
| Thay encryption/signing format | Có thể không nếu key/format cũ bị loại ngay | Key rotation có overlap hoặc planned cutover |
| Thay đổi singleton job/leader protocol | Có thể không nếu hai phiên bản cùng chạy tạo split-brain/duplicate | Quiesce, fence old leader, chuyển quyền rồi start new |

### 2.1. Lập compatibility matrix

Trước khi quyết định, lập ma trận giữa binary và trạng thái dữ liệu/protocol:

| Binary | Schema hiện tại | Schema sau migration | Message cũ | Message mới |
|---|---|---|---|---|
| Old | Pass | Fail | Pass | Fail |
| New | Fail | Pass | Fail | Pass |

Nếu ma trận thực tế giống ví dụ này, không thể cho old và new cùng xử lý dữ liệu sau migration hoặc message mới. Recreate có thể cần thiết, nhưng vẫn phải xác định khoảng dừng giữa lúc old ngừng hoạt động và new bắt đầu.

### 2.2. Xác định phạm vi cần dừng

Không chỉ Deployment API chính có thể cần dừng. Kiểm tra các thành phần phụ thuộc:

- Worker/background job đang đọc hoặc ghi cùng schema.
- Consumer queue/stream có thể nhận message mới trong lúc migration.
- CronJob hoặc scheduled task có thể khởi chạy giữa cửa sổ cutover.
- Admin tool, batch process, data pipeline và integration service.
- Replica, read model, cache warmer, CDC connector hoặc search indexer.
- Client/agent cũ còn gửi request theo protocol trước đó.

Một Recreate chỉ dừng API Pod nhưng để worker cũ tiếp tục chạy trên schema mới vẫn có thể gây lỗi dữ liệu. Phạm vi dừng phải bao gồm mọi writer/reader không tương thích, không chỉ workload có tên trong Deployment.

## 3. Recreate hoạt động thế nào trên Kubernetes?

Kubernetes Deployment hỗ trợ `strategy.type: Recreate`. Khi Pod template thay đổi, Deployment controller scale các ReplicaSet cũ về 0 trước, sau đó mới scale ReplicaSet mới lên. Không có giai đoạn chủ đích chạy đồng thời Pod cũ và Pod mới như Rolling Update.

```mermaid
flowchart TD
    A[Stable version đang phục vụ] --> B[Đưa hệ thống vào maintenance / chặn traffic mới]
    B --> C[Drain request và dừng producer / worker]
    C --> D[Scale down ReplicaSet cũ]
    D --> E[Xác nhận old process đã dừng]
    E --> F[Chạy backup / migration / state conversion]
    F --> G[Scale up ReplicaSet mới]
    G --> H[Startup và readiness checks]
    H --> I{Health và dữ liệu đạt?}
    I -->|Không| J[Giữ traffic đóng, xử lý rollback hoặc roll-forward]
    I -->|Có| K[Mở traffic và giám sát]
    K --> L[Hoàn tất release]
```

Recreate giúp tránh overlap của Pod thuộc các ReplicaSet revision trong Deployment. Nó không tự động:

- Chặn mọi request ở ingress/API gateway.
- Dừng worker, CronJob hoặc workload khác nằm ngoài Deployment.
- Đảm bảo request đang xử lý đã hoàn tất trước khi Pod bị terminate.
- Chạy database migration đúng thứ tự.
- Backup hoặc tự khôi phục dữ liệu.
- Đảm bảo client bên ngoài đã ngừng dùng protocol cũ.
- Tự rollback khi Deployment không tiến triển.

Các bước này cần được điều phối bằng runbook, pipeline hoặc release controller.

### 3.1. Recreate và downtime

Khoảng downtime thực tế không chỉ là thời gian Pod mới khởi động. Có thể mô hình hóa:

\[
T_{downtime}=T_{quiesce}+T_{terminate}+T_{migration}+T_{startup}+T_{health}+T_{route}
\]

Trong đó:

- `T_quiesce`: dừng nhận request/job mới và drain công việc đang chạy.
- `T_terminate`: shutdown graceful và xác nhận old process đã dừng.
- `T_migration`: backup/checkpoint, schema/data transformation và validation.
- `T_startup`: schedule, image pull, init container và application startup.
- `T_health`: readiness và smoke test.
- `T_route`: mở lại traffic, propagation của ingress/gateway/DNS nếu có.

Đây là ngân sách lập kế hoạch. Một số bước có thể chạy song song trước maintenance window, nhưng bước phụ thuộc phải giữ đúng thứ tự. Đo thời gian p50/p95/p99 từ các lần diễn tập thay vì chỉ cộng ước lượng lý thuyết.

## 4. Khi nào Recreate là lựa chọn hợp lý?

Recreate có thể phù hợp khi đồng thời thỏa các điều kiện:

- Old và new thực sự không thể cùng chạy hoặc cùng truy cập trạng thái dùng chung.
- Không có đường tương thích đơn giản, an toàn và đã kiểm thử.
- Downtime có thể được chấp nhận theo SLO/SLA hoặc maintenance window.
- Có thể dừng mọi producer/consumer/writer liên quan.
- Có backup, migration plan, validation và quyết định rollback/roll-forward rõ ràng.
- Client có thể được drain, chuyển sang maintenance response hoặc retry an toàn.
- Có owner, approver, thời điểm bắt đầu/kết thúc và điều kiện abort.

Không nên dùng Recreate nếu hệ thống cần zero-downtime tuyệt đối mà chưa có cơ chế phục vụ thay thế, nếu migration không thể hoàn thành trong downtime cho phép hoặc nếu không có cách khôi phục dữ liệu sau migration phá vỡ.

## 5. Lập kế hoạch downtime và maintenance window

### 5.1. Xác định downtime budget

Đặt mục tiêu downtime dựa trên SLO, business calendar và dependency. Ví dụ:

| Giai đoạn | Ngân sách ví dụ | Điều kiện hoàn thành |
|---|---:|---|
| Quiesce và drain | 2 phút | Không còn request/job mới; in-flight giảm về 0 hoặc ngưỡng được chấp nhận |
| Shutdown old workload | 1 phút | Pod cũ terminated; process/leader cũ không còn hoạt động |
| Backup/checkpoint | 3 phút | Backup/snapshot hoặc checkpoint được xác nhận |
| Data migration | 5 phút | Migration exit 0 và validation đạt |
| Start new workload | 2 phút | Pod mới khởi động và startup probe pass |
| Readiness/smoke test | 2 phút | Đủ replica Available và smoke/business check pass |
| Reopen traffic | 1 phút | Router/gateway nhận config mới và synthetic request thành công |
| Tổng ngân sách | 16 phút | Có thêm buffer theo kết quả diễn tập |

Con số trên chỉ là ví dụ. Migration thực tế có thể lâu hơn nhiều; nếu không thể đáp ứng downtime budget, hãy tối ưu migration hoặc thiết kế lại tương thích trước khi đặt lịch.

### 5.2. Thông báo và điều phối

Maintenance plan cần ghi:

- Dịch vụ, endpoint, region và caller bị ảnh hưởng.
- Bắt đầu/kết thúc dự kiến, timezone và maintenance response.
- Những thao tác bị tạm dừng: checkout, write API, queue consumer, scheduled job.
- Người điều phối, operator, database owner và approver.
- Kênh thông báo trạng thái và điều kiện kéo dài cửa sổ.
- Điều kiện abort, rollback/roll-forward và escalation.

Nếu client tự retry, đặt retry budget/backoff và idempotency để tránh retry storm khi traffic mở lại. Không để hàng nghìn client retry đồng thời sau maintenance.

### 5.3. Đo downtime thực tế

Đo bằng synthetic request từ bên ngoài service và metric ở ingress/gateway. Ghi thời điểm:

1. Bắt đầu chặn traffic.
2. Request cuối cùng được xử lý thành công bởi old version.
3. Old process cuối cùng dừng.
4. Migration bắt đầu và kết thúc.
5. New version đầu tiên Ready/Available.
6. Request đầu tiên thành công sau khi mở traffic.
7. Hệ thống đạt lại SLO bình thường.

Phân biệt thời gian “đã có Pod Ready” với thời gian “khách hàng có thể sử dụng dịch vụ”. Route có thể vẫn đang ở maintenance hoặc chưa propagate sau khi Pod Ready.

## 6. Quiesce traffic và dừng công việc đang chạy

Trước khi dừng old version, cần ngăn công việc mới đi vào và xử lý công việc đang chạy an toàn.

### 6.1. HTTP/API

- Đưa ingress/gateway vào maintenance mode hoặc trả response 503/maintenance có `Retry-After` phù hợp.
- Chặn write request mới trước khi chạy migration.
- Nếu có read-only mode, xác định route nào còn phục vụ được với schema hiện tại.
- Drain connection và request đang chạy; đặt timeout có giới hạn.
- Xác nhận load balancer không còn gửi request đến Pod cũ.
- Kiểm tra client retry/idempotency để tránh duplicate khi request bị ngắt.

Chỉ scale Deployment về 0 không đảm bảo người dùng nhận maintenance response có kiểm soát. Nếu không chặn ingress trước, request có thể nhận connection reset/502 trong thời gian Pod biến mất.

### 6.2. Queue và background worker

- Tạm dừng producer hoặc route message vào buffer/queue phù hợp.
- Dừng consumer nhận message mới.
- Chờ in-flight message hoàn tất hoặc checkpoint an toàn.
- Kiểm tra visibility timeout, lease, offset và retry state.
- Ghi nhận queue depth, oldest message age và số message đang xử lý.
- Chỉ chạy migration khi không còn worker cũ ghi schema/format không tương thích.

Nếu không thể dừng producer, cần có buffer và cơ chế giữ message an toàn trong cửa sổ migration. Không xóa queue hoặc reset offset chỉ để làm rollout “sạch”.

### 6.3. CronJob và scheduled task

Tạm suspend CronJob hoặc scheduler ngoài cluster trước cửa sổ migration; kiểm tra không có job đang chạy. Sau khi new version ổn định, bật lại lịch và xác minh không bỏ sót hoặc chạy trùng lịch.

## 7. Shutdown graceful và xác nhận old process đã dừng

Kubernetes gửi SIGTERM đến container khi Pod bị terminate và chờ trong `terminationGracePeriodSeconds` trước khi gửi SIGKILL nếu process chưa thoát. `preStop` hook có thể dùng để bắt đầu drain, nhưng thời gian hook tiêu thụ nằm trong grace period.

Ví dụ cấu hình:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 3
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
        version: v4
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: api
          image: registry.example.com/orders-api:v4.0.0
          ports:
            - name: http
              containerPort: 8080
          lifecycle:
            preStop:
              exec:
                command: ["/app/drain", "--timeout=40s"]
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 500m
              memory: 512Mi
            limits:
              cpu: "2"
              memory: 1Gi
```

Lệnh `/app/drain` là chương trình minh họa do ứng dụng cung cấp; Kubernetes không có executable này mặc định. Ứng dụng cần xử lý SIGTERM, ngừng nhận việc mới, hoàn tất hoặc checkpoint công việc đang chạy và thoát trước grace period. `preStop` không thay thế logic shutdown trong ứng dụng.

### 7.1. Kiểm tra process cũ đã dừng

Với workload có leader hoặc worker singleton, chỉ nhìn Pod phase `Terminating` chưa đủ. Xác minh:

- Pod cũ đã biến mất hoặc container đã exited.
- Process/leader lease đã được release hoặc fencing token cũ mất hiệu lực.
- Không còn worker ngoài cluster dùng credential/schema cũ.
- Connection đến database/queue từ identity cũ đã đóng.
- Không còn scheduled job cũ hoặc process ngoài Kubernetes.

Nếu cần đảm bảo tuyệt đối không có old writer, dùng fencing/lease/version epoch ở tầng dữ liệu hoặc service control plane. Tránh dựa duy nhất vào thời gian chờ cố định.

## 8. Backup, migration và xác minh dữ liệu

### 8.1. Chọn loại backup phù hợp

Backup phải có thể khôi phục trong thời gian và mức mất dữ liệu cho phép. Xác định:

- Snapshot/database backup có nhất quán transaction không.
- WAL/binlog/point-in-time recovery có được bật và kiểm tra không.
- File/object store và database có cần snapshot đồng bộ không.
- Encryption key/credential để restore có sẵn và được kiểm soát không.
- Backup có được thử restore gần đây không.
- RPO/RTO thực tế so với yêu cầu.

Một dòng log “backup succeeded” không chứng minh backup có thể restore. Nếu migration destructive, cần xác minh restore path hoặc có snapshot/clone để rehearsal.

### 8.2. Chạy migration một lần, có kiểm soát

Không nên để mọi Pod mới tự chạy destructive migration trong init container. Khi nhiều replica cùng khởi động, migration có thể chạy đồng thời, tranh lock hoặc dừng giữa chừng. Dùng một Job hoặc migration runner riêng có lock/ownership rõ ràng:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: orders-schema-migration-v4
  namespace: production
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 900
  template:
    spec:
      restartPolicy: Never
      serviceAccountName: orders-migration
      containers:
        - name: migrate
          image: registry.example.com/orders-migrator@sha256:0123456789abcdef
          args: ["migrate", "--target", "v4"]
          envFrom:
            - secretRef:
                name: orders-migration-credential
```

Job trên chỉ minh họa cấu trúc. Cần cấu hình resource requests/limits, secret provider, database lock, timeout, audit và policy của môi trường. Migration runner phải kiểm tra schema version hiện tại, tránh chạy lặp ngoài ý muốn và trả exit code rõ ràng.

### 8.3. Migration có thể resume hoặc không?

Một migration dài nên có checkpoint và trạng thái rõ ràng:

- `PENDING`: chưa bắt đầu.
- `RUNNING`: đang chuyển đổi.
- `SUCCEEDED`: đã hoàn tất và validation đạt.
- `FAILED_SAFE`: dừng ở checkpoint an toàn, có thể resume.
- `FAILED_UNSAFE`: trạng thái dữ liệu chưa xác định; cần điều tra/restore.

Không chạy lại migration khi chưa biết nó có idempotent hay không. Nếu migration không thể resume, rehearsal và backup/restore plan càng quan trọng.

### 8.4. Kiểm tra sau migration

Không chỉ kiểm tra Job exit 0. Xác minh:

- Schema version và constraint/index đã đúng.
- Row count, checksum, aggregate và invariant nghiệp vụ.
- Null/duplicate/orphan records trong phạm vi thay đổi.
- Referential integrity và dữ liệu partition.
- Read/write test với phiên bản mới.
- Message/event schema và consumer compatibility.
- Encryption/signature/key version nếu có thay đổi.

Nếu validation thất bại, giữ traffic đóng. Không mở ứng dụng mới chỉ vì migration process kết thúc.

## 9. Triển khai Recreate trên Kubernetes

Một Deployment có thể khai báo:

```yaml
spec:
  strategy:
    type: Recreate
```

Khi cập nhật Pod template, controller dừng các Pod thuộc ReplicaSet cũ rồi mới scale ReplicaSet mới. `maxSurge` và `maxUnavailable` là tham số của RollingUpdate; chúng không điều khiển Recreate.

Lệnh quan sát:

```bash
# Xem strategy và replica counts
kubectl get deployment orders-api -n production -o wide

# Xem trạng thái, condition, event và ReplicaSet
kubectl describe deployment orders-api -n production

# Theo dõi revision đang triển khai
kubectl rollout status deployment/orders-api -n production --timeout=10m

# Xem Pod và node
kubectl get pods -n production -l app=orders-api -o wide

# Xem ReplicaSet lịch sử
kubectl get rs -n production -l app=orders-api -o wide

# Xem events gần đây
kubectl get events -n production --sort-by=.lastTimestamp
```

`kubectl rollout status --timeout` là timeout của client chờ trạng thái. Nếu timeout, Deployment vẫn có thể tiếp tục. Đọc `Progressing` condition và `ProgressDeadlineExceeded` để xác định rollout stalled.

### 9.1. Recreate không tự chèn migration giữa hai phiên bản

`strategy: Recreate` chỉ điều khiển thứ tự thay Pod: dừng ReplicaSet cũ rồi mới tạo Pod của ReplicaSet mới. Nó không cung cấp hook để chạy database migration sau khi Pod cũ dừng nhưng trước khi Pod mới khởi động. Nếu migration bắt buộc phải chạy trong khoảng đó, release pipeline/orchestrator phải chia cutover thành các bước riêng:

1. Chặn traffic và dừng producer/consumer/CronJob theo runbook.
2. Tạm dừng cơ chế tự reconcile replica count của HPA/GitOps theo quy trình môi trường.
3. Scale Deployment về 0 và chờ Pod cũ biến mất.
4. Chạy migration Job một lần, chờ hoàn tất và xác minh dữ liệu.
5. Cập nhật Pod template sang artifact mới và khôi phục desired replicas.
6. Chờ Pod mới Ready/Available, chạy smoke test rồi mở traffic.

Ví dụ lệnh minh họa sau khi maintenance gate đã bật và owner đã xác nhận phạm vi:

```bash
# Dừng workload cũ
kubectl scale deployment/orders-api -n production --replicas=0

# Chờ Pod thuộc workload cũ biến mất; kiểm tra label selector đúng trước khi chạy
kubectl get pods -n production -l app=orders-api -w

# Chạy migration Job đã được review và lưu trong release artifact
kubectl apply -f orders-schema-migration-v4.yaml
kubectl wait -n production --for=condition=complete job/orders-schema-migration-v4 --timeout=15m
kubectl logs -n production job/orders-schema-migration-v4

# Sau khi validation pass, apply manifest new version với replicas mong muốn
kubectl apply -f orders-api-v4.yaml
kubectl rollout status deployment/orders-api -n production --timeout=10m
```

Các lệnh trên là trình tự tham khảo, không phải script tự động có đủ mọi guardrail. `kubectl get pods -w` cần operator xác nhận không còn Pod cũ; pipeline nên có điều kiện máy đọc được thay vì chỉ dựa vào quan sát thủ công. Manifest `orders-api-v4.yaml` phải chứa Pod template mới và số replicas mong muốn. Đừng apply manifest cũ trong lúc đang chờ migration nếu manifest đó sẽ scale workload lên lại.

Nếu HPA tiếp tục điều khiển Deployment, nó có thể scale Pod lên trong khoảng migration; nếu GitOps tiếp tục reconcile replicas hoặc manifest cũ, nó cũng có thể đảo thao tác scale về 0. Dùng cơ chế pause/suspend được hỗ trợ bởi autoscaler và GitOps controller, ghi nhận cấu hình ban đầu, rồi khôi phục và xác minh chúng sau cutover. Không chỉ dựa vào `kubectl scale` khi còn controller khác sở hữu replica count.

### 9.2. Lưu ý về PDB

PodDisruptionBudget chủ yếu bảo vệ voluntary eviction qua eviction API, ví dụ node drain. PDB không phải cơ chế bảo đảm Deployment Recreate giữ lại một số Pod cũ trong quá trình rollout. Với Recreate, Deployment chủ động scale ReplicaSet cũ về 0 theo strategy; PDB không thay thế maintenance gate hoặc traffic drain.

### 9.3. HPA và Recreate

HPA có thể tiếp tục thay đổi desired replica count trong khi Deployment rollout. Cần xác định HPA có nên được giữ hoạt động, tạm giữ ở mức an toàn hay suspend theo release procedure. Nếu HPA scale up trong lúc Recreate đang chuyển phiên bản, điều đó không loại bỏ downtime vì old ReplicaSet vẫn phải dừng trước new ReplicaSet. Tránh để GitOps và HPA cùng ghi đè `spec.replicas`.

## 10. Trình tự cutover khuyến nghị

Một trình tự Recreate có kế hoạch có thể gồm các giai đoạn:

| Giai đoạn | Hành động | Gate để đi tiếp |
|---|---|---|
| Prepare | Kiểm tra artifact, config, backup, migration, capacity, owner và rollback plan | Tất cả preflight pass |
| Announce | Bật maintenance mode, thông báo client và operator | Traffic mới bị chặn hoặc xử lý theo maintenance policy |
| Quiesce | Dừng producer, consumer, CronJob và write path | Không còn công việc mới đi vào phạm vi migration |
| Drain | Hoàn tất/checkpoint request, job, transaction và message | In-flight count về 0 hoặc ngưỡng đã phê duyệt |
| Stop old | Scale down old workload và xác nhận process/leader cũ đã dừng | Không còn old writer/consumer |
| Backup/migrate | Tạo checkpoint/backup, chạy migration và validation | Data invariant đạt; migration state `SUCCEEDED` |
| Start new | Cập nhật Pod template và scale new ReplicaSet | Startup probe pass; Pod Ready/Available |
| Verify | Smoke, integration, business, security và dependency checks | Error/latency/business guardrail đạt |
| Reopen | Mở traffic, producer và consumer theo thứ tự | Synthetic request thành công; queue/traffic ổn định |
| Observe | Theo dõi release trong cửa sổ sau cutover | SLO và business metrics duy trì ổn định |

Không mở producer/consumer cùng lúc nếu thứ tự tạo message và xử lý phụ thuộc schema. Ví dụ, consumer mới cần sẵn sàng trước khi producer bắt đầu gửi message format mới.

## 11. Rollback khi migration không tương thích

Với Recreate, rollback không đơn giản là scale lại Pod cũ. Nếu migration đã thay đổi schema hoặc dữ liệu theo cách binary cũ không đọc được, chạy lại image cũ có thể khiến hệ thống hỏng ngay lập tức.

Trước khi chọn rollback, trả lời:

- Migration đã bắt đầu chưa? Đã commit transaction hay thay đổi nhiều batch?
- Schema mới có còn giữ dữ liệu/field mà old version cần không?
- Dữ liệu mới được ghi bởi new version có thể được old version đọc không?
- Message mới đã publish ra queue/topic chưa?
- Có side effect bên ngoài như payment, email, shipment hoặc webhook không?
- Có backup/snapshot và restore time nằm trong RTO không?
- Có migration ngược đã được rehearsal hay cần roll-forward?

### 11.1. Ba hướng phục hồi

| Hướng | Khi phù hợp | Rủi ro/điều kiện |
|---|---|---|
| Rollback binary + schema | Có migration ngược đã kiểm thử và dữ liệu mới có thể chuyển về format cũ | Có thể mất dữ liệu hoặc cần downtime bổ sung; migration ngược không phải lúc nào khả thi |
| Restore backup/snapshot | Trạng thái dữ liệu không thể phục hồi bằng migration ngược và RPO cho phép | Có thể mất write sau snapshot; cần xác minh consistency và restore time |
| Roll-forward hotfix | Dữ liệu mới không thể quay lại an toàn hoặc migration đã irreversible | Cần sửa lỗi tiến về phía trước, giữ traffic đóng/giới hạn và kiểm chứng kỹ |

### 11.2. `kubectl rollout undo` có giới hạn

Lệnh `kubectl rollout undo deployment/orders-api` đưa Pod template về revision trước. Nó không hoàn tác database migration, queue message, external side effect, secret rotation hoặc thay đổi cloud resource. Chỉ dùng sau khi xác nhận old binary tương thích với trạng thái hiện tại.

Nếu old binary không tương thích, không khởi động lại chỉ để “thử xem”. Giữ maintenance mode, đánh giá restore hoặc roll-forward. Với dữ liệu tài chính/đơn hàng, cần reconciliation và audit trước khi mở lại traffic.

## 12. So sánh Recreate với Rolling Update, Blue-Green và Canary

| Tiêu chí | Recreate | Rolling Update | Blue-Green | Canary |
|---|---|---|---|---|
| Old/new cùng chạy | Không trong cùng Deployment rollout | Có | Có, ở hai môi trường | Có |
| Downtime | Có khoảng dừng nếu không có lớp phục vụ thay thế | Có thể không nếu readiness/capacity tốt | Có thể rất thấp khi cutover nhanh | Có thể rất thấp khi stable tiếp tục phục vụ |
| Tài nguyên | Không cần surge old/new cùng lúc trong Deployment; vẫn cần capacity khởi động new | Cần capacity cho surge | Thường cần gần hai bộ workload | Cần stable cộng candidate và headroom |
| Phù hợp breaking change | Có, nếu old/new không thể tương thích | Không phù hợp khi old/new không thể cùng tồn tại | Chỉ khi Green có thể chạy tách biệt và dữ liệu/side effect được cô lập | Chỉ khi candidate có thể nhận một phần traffic mà không xung đột với stable |
| Rollback | Có thể phức tạp nếu migration irreversible | Nhanh với binary nếu schema tương thích | Chuyển route về Blue nếu dữ liệu tương thích | Đưa weight candidate về 0 nếu side effect cho phép |
| Blast radius | Toàn dịch vụ trong downtime/cutover | Theo batch nhưng có mixed-version risk | Toàn traffic sau cutover | Giới hạn theo candidate exposure |
| Điều kiện then chốt | Downtime được chấp nhận; migration và shutdown có kế hoạch | Old/new tương thích và đủ capacity | Hai môi trường độc lập, route switch và data compatibility | Metric theo version, traffic split và guardrail |

Blue-Green hoặc Canary không tự giải quyết breaking database migration nếu hai version cùng ghi vào một database không tương thích. Chúng chỉ an toàn khi trạng thái dữ liệu và side effect được tách biệt hoặc có cơ chế tương thích. Nếu Green dùng database riêng, cutover dữ liệu và đồng bộ write vẫn là bài toán cần giải quyết.

## 13. Ví dụ thực hành: Orders API đổi schema phá vỡ tương thích

Giả sử `orders-api:v3` dùng schema `orders.amount_cents` và `orders-api:v4` dùng `orders.total_amount` với decimal semantics mới. Binary v3 không biết trường mới; binary v4 không còn đọc trường cũ. Worker v3 cũng ghi vào `amount_cents`.

**Bước 1 — Xác minh incompatibility.** Test matrix cho thấy v3 fail với schema mới và v4 fail với schema cũ. Expand-contract không thể hoàn thành trong release hiện tại do thư viện mapping cũ đã bị loại bỏ và không có dual-write path được kiểm thử.

**Bước 2 — Chốt phạm vi.** Liệt kê API Deployment, worker Deployment, CronJob, admin tool và producer có thể đọc/ghi bảng `orders`. Không chỉ dừng API.

**Bước 3 — Diễn tập.** Restore snapshot vào staging, chạy migration và đo thời gian. Test row count/checksum, decimal conversion, rounding, null và reconciliation với tổng đơn hàng.

**Bước 4 — Bắt đầu maintenance.** Gateway trả maintenance response cho write API; producer ngừng publish; worker dừng nhận message mới và hoàn tất message đang xử lý. Queue giữ nguyên message chưa xử lý.

**Bước 5 — Dừng old workload.** Scale down API/worker v3, suspend CronJob và xác nhận không còn process cũ giữ database connection hoặc leader lease.

**Bước 6 — Backup và migration.** Tạo snapshot/checkpoint, chạy migration Job một lần, kiểm tra schema version, chuyển đổi dữ liệu và xác minh aggregate/invariant.

**Bước 7 — Khởi động v4.** Deploy Recreate cho API và worker v4 theo thứ tự phụ thuộc; chờ startup/readiness, chạy smoke và test đọc/ghi trên dữ liệu đã chuyển.

**Bước 8 — Mở lại traffic có kiểm soát.** Mở read/write API, sau đó bật producer và worker theo thứ tự đã xác định. Theo dõi queue age, error rate, payment/order completion và duplicate.

**Bước 9 — Nếu lỗi.** Nếu migration chưa làm mất format cũ và migration ngược đã được kiểm thử, có thể phục hồi theo runbook. Nếu dữ liệu đã irreversible, giữ maintenance mode và roll-forward hotfix hoặc restore snapshot theo RPO; không chạy v3 trên schema v4 một cách tùy tiện.

## 14. Diễn tập trước production

Một lần diễn tập cần tái hiện cả đường thành công lẫn failure path:

1. Chạy preflight kiểm tra artifact digest, config, migration version, backup và dependency.
2. Bật maintenance mode và kiểm tra client nhận đúng response.
3. Dừng producer/consumer/CronJob và đo drain time.
4. Terminate old Pod, kiểm tra SIGTERM/preStop và thời gian grace period.
5. Chạy migration trên bản sao dữ liệu gần production.
6. Cố tình làm migration fail ở checkpoint giữa chừng để xác minh resume/restore plan.
7. Khởi động new version với startup delay hoặc readiness fail để xác minh traffic vẫn bị giữ.
8. Chạy smoke/business test và kiểm tra dữ liệu.
9. Mở traffic, producer và consumer; đo recovery time.
10. Thử rollback/roll-forward trong môi trường staging và ghi lại giới hạn.

Diễn tập cần đo RTO thực tế, thời gian từng bước, lượng queue backlog, dữ liệu có thể mất và mức độ phụ thuộc vào thao tác thủ công. Không chỉ diễn tập happy path.

## 15. Những anti-pattern cần tránh

- **Chọn Recreate vì dễ cấu hình:** chưa chứng minh old/new không thể tương thích.
- **Chỉ dừng API Deployment:** worker, CronJob hoặc batch cũ vẫn ghi dữ liệu.
- **Scale về 0 mà không chặn ingress:** người dùng nhận reset/502 không có kế hoạch.
- **Không drain in-flight work:** transaction/message có thể bị xử lý dở hoặc duplicate.
- **Chạy migration trong mọi Pod init container:** nhiều Pod có thể chạy migration đồng thời.
- **Không kiểm tra backup restore:** backup tồn tại nhưng không thể phục hồi trong RTO.
- **Mở traffic khi chỉ Pod Ready:** chưa xác minh schema, business invariant và downstream.
- **Cho producer chạy trước consumer mới:** message format mới đến consumer cũ.
- **Giả định PDB bảo vệ Recreate:** PDB không giữ old ReplicaSet trong Deployment rollout.
- **Giả định rollout undo hoàn tác database:** binary rollback không phải data rollback.
- **Không kiểm tra HPA/GitOps:** desired replica/config có thể bị controller khác ghi đè trong cutover.
- **Không có owner và abort criteria:** downtime kéo dài mà không có quyết định rõ ràng.

## 16. Checklist lựa chọn và thực hiện Recreate

### Trước khi chọn chiến lược

- [ ] Có compatibility matrix cho old/new binary, schema, message và state.
- [ ] Đã đánh giá expand-contract, versioned API, dual-read/write và isolated Blue-Green.
- [ ] Xác định rõ lý do kỹ thuật buộc old/new không thể chạy đồng thời.
- [ ] Downtime nằm trong SLO/SLA hoặc maintenance window được phê duyệt.
- [ ] Xác định toàn bộ API, worker, CronJob, producer và consumer phải dừng.

### Trước cutover

- [ ] Artifact digest, config revision và migration version được khóa.
- [ ] Backup/snapshot và restore path đã được thử.
- [ ] Migration có owner, lock, timeout, checkpoint và validation.
- [ ] Maintenance response và ingress gate đã được thử.
- [ ] Client retry/backoff/idempotency được xác minh.
- [ ] Queue, transaction, leader lease và in-flight job có quy trình drain.
- [ ] Graceful shutdown và termination grace period đủ thời gian.
- [ ] Có operator, database owner, approver và abort criteria.

### Trong cutover

- [ ] Chặn traffic mới và dừng producer/consumer/CronJob theo thứ tự.
- [ ] Xác nhận old process/writer/leader đã dừng hoàn toàn.
- [ ] Chạy backup/checkpoint và migration một lần.
- [ ] Xác minh schema, row count, checksum và business invariant.
- [ ] Khởi động new version, startup probe và readiness đạt.
- [ ] Chạy smoke, integration và business verification trước khi mở traffic.
- [ ] Mở traffic và worker theo thứ tự dependency.
- [ ] Theo dõi error, latency, queue age và business outcome.

### Sau cutover

- [ ] Đo downtime thực tế và so với budget.
- [ ] Xác minh không còn process hoặc credential cũ hoạt động.
- [ ] Xác minh queue backlog được xử lý và không có duplicate/mất message.
- [ ] Ghi release decision, migration ID, artifact digest và evidence.
- [ ] Thu hồi maintenance mode, quyền tạm và tài nguyên test theo kế hoạch.
- [ ] Cập nhật runbook với thời gian thực tế và bài học từ diễn tập.

Recreate là lựa chọn có chủ đích cho thay đổi thật sự không hỗ trợ đa phiên bản. Giá trị của nó nằm ở việc tránh old/new cùng truy cập một trạng thái không tương thích; đổi lại, nhóm phải quản lý downtime và cutover như một quy trình có kiểm soát. Hãy chứng minh incompatibility, dừng mọi writer/consumer cũ, drain công việc, backup và migration có validation, khởi động phiên bản mới rồi chỉ mở traffic khi health lẫn dữ liệu đều đạt. Luôn chuẩn bị rollback dữ liệu hoặc roll-forward riêng, vì quay lại image cũ không tự khôi phục schema và side effect.
