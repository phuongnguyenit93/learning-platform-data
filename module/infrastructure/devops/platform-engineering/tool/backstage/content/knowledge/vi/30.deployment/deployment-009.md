# Triển khai cập nhật và xác minh khả năng tương thích dữ liệu

## 1. Mục tiêu bài học

Trong module **DEVOPS_BACKSTAGE**, Backstage kết hợp **Software Catalog**, metadata sở hữu, **Software Templates** và **TechDocs** thành một developer portal tự phục vụ. Portal chạy bằng backend plugin, dùng database để lưu trạng thái và metadata, đồng thời kết nối với SCM, CI/CD, Kubernetes, hệ thống xác thực và các dịch vụ nội bộ. Khi phát hành phiên bản mới, đội Platform phải cập nhật ứng dụng mà vẫn bảo toàn dữ liệu và duy trì khả năng phục vụ request.

Một lần triển khai thành công không chỉ là container mới chuyển sang trạng thái Running. Phiên bản mới cần đọc được dữ liệu đã tồn tại, ghi dữ liệu theo schema mà các instance đang chạy có thể hiểu, xử lý được cấu hình hiện hành và tiếp tục giao tiếp với các dịch vụ phụ thuộc. Trong rolling update, nhiều phiên bản ứng dụng có thể cùng tồn tại trong một khoảng thời gian. Nếu chúng không tương thích với cùng schema, quá trình cập nhật có thể gây lỗi đọc/ghi, mất dữ liệu hoặc buộc phải dừng portal.

Sau bài học, người học có thể:

1. Lập release contract cho image, source revision, cấu hình và schema.
2. Đánh giá tương thích dữ liệu giữa phiên bản ứng dụng cũ và mới.
3. Chọn rolling update, canary, blue-green hoặc recreate theo đặc điểm plugin.
4. Sắp xếp migration, backfill và rollout theo thứ tự an toàn.
5. Cấu hình startup, readiness và liveness probes cho Backstage.
6. Xác minh dữ liệu, API, plugin và workload sau triển khai.
7. Phân biệt rollback ứng dụng với rollback schema/database.
8. Thiết lập rollout gate, monitoring và runbook phục hồi.

## 2. Triển khai Backstage có trạng thái ở đâu?

Backstage backend thường được triển khai như ứng dụng stateless, còn dữ liệu bền vững được lưu trong dịch vụ bên ngoài như PostgreSQL. Có thể chạy nhiều backend replica sau load balancer; các replica cùng sử dụng database và các dịch vụ chia sẻ được cấu hình. Vì vậy, cập nhật một Pod không đồng nghĩa cập nhật hoặc thay thế database.

Các thành phần có vòng đời khác nhau:

| Thành phần | Ví dụ | Điều cần xác minh khi cập nhật |
| --- | --- | --- |
| Application image | Frontend, backend và plugin packages | Image đúng digest, đúng source revision |
| Database | PostgreSQL, plugin tables, migration ledger | Schema tương thích, dữ liệu còn nguyên |
| Search/index | Search engine hoặc index do plugin quản lý | Index có thể rebuild hoặc tương thích phiên bản |
| File/object storage | TechDocs artifacts, file upload nếu có | Storage tồn tại qua rollout và đúng quyền |
| Configuration | app-config, environment, secret references | Key còn hợp lệ, giá trị phù hợp phiên bản mới |
| Authentication | OAuth/OIDC provider, signing keys | Callback, issuer, audience và secret còn đúng |
| Background tasks | Catalog processing, scheduled plugin tasks | Không chạy trùng hoặc bỏ sót công việc |
| External integrations | SCM, CI/CD, Kubernetes, cloud API | Token, API contract, rate limit và quyền truy cập |

Backstage app nên được coi là một workload stateless có database ngoài. Không lưu dữ liệu nghiệp vụ duy nhất trên filesystem tạm của container vì Pod có thể bị thay thế bất cứ lúc nào. Nếu plugin cần lưu file, phải dùng storage bền vững hoặc object storage phù hợp.

### 2.1. Phân biệt application version và data version

Release thường có ít nhất bốn định danh:

- **Application version:** phiên bản code/plugin được đóng gói.
- **Source revision:** Git commit đã tạo ra artifact.
- **Image digest:** định danh chính xác image được triển khai.
- **Schema/data version:** trạng thái migration và quy tắc dữ liệu mà code yêu cầu.

Một image mới có thể chạy trên schema cũ nếu code hỗ trợ tương thích ngược. Ngược lại, migration có thể đã chạy nhưng image mới chưa được triển khai. Vì vậy, pipeline cần ghi nhận app version và schema state riêng.

### 2.2. Release contract

Trước khi triển khai, ghi nhận các thông tin tối thiểu:

| Trường | Nội dung |
| --- | --- |
| Release ID | Mã release của pipeline |
| Image reference | Registry path kèm digest |
| Source revision | Full Git SHA |
| Application version | Version hoặc build identifier |
| Required schema | Migration/schema version tối thiểu |
| Supported schema | Khoảng schema mà app có thể đọc/ghi |
| Configuration revision | Config bundle hoặc GitOps commit |
| Database backup | Backup/snapshot ID và thời điểm |
| Rollout strategy | Rolling, canary, blue-green hoặc recreate |
| Rollback target | Image digest và điều kiện schema tương thích |

Release contract giúp người vận hành trả lời được: image nào đang chạy, image đó yêu cầu schema nào, database hiện tại ở trạng thái nào và có thể quay lại phiên bản trước hay không.

## 3. Tương thích dữ liệu giữa phiên bản cũ và mới

Khi cập nhật ứng dụng dùng chung database, cần xem xét hai chiều tương thích:

- **Backward compatibility:** code mới hoạt động với schema dữ liệu cũ.
- **Forward compatibility:** code cũ vẫn hoạt động với schema đã được mở rộng bởi release mới.

Trong rolling update, hai điều kiện này thường cùng quan trọng vì Pod cũ và Pod mới có thể cùng truy cập một database.

### 3.1. Ma trận tương thích

Giả sử app v1 dùng cột `environment_name` và app v2 muốn dùng `environment`:

| Ứng dụng | Schema S1 (cũ) | Schema S2 (mở rộng) | Schema S3 (đã contract) |
| --- | --- | --- | --- |
| App v1 | Hỗ trợ | Hỗ trợ nếu cột cũ còn nguyên | Không hỗ trợ nếu cột cũ đã bị xóa |
| App v2 | Chỉ hỗ trợ nếu có fallback | Hỗ trợ | Hỗ trợ nếu code không còn đọc cột cũ |
| App v3 | Không yêu cầu | Hỗ trợ | Hỗ trợ |

S2 chứa cả cột cũ và cột mới. Điều này cho phép v1 tiếp tục hoạt động trong lúc v2 được rollout. Chỉ sau khi không còn instance v1 và thời gian rollback đã kết thúc mới xóa cột cũ để tạo S3.

### 3.2. Các thay đổi có thể phá vỡ tương thích

| Thay đổi schema/dữ liệu | Rủi ro khi triển khai đồng thời | Cách giảm rủi ro |
| --- | --- | --- |
| Xóa hoặc rename cột | Code cũ truy vấn cột không còn tồn tại | Thêm cột mới, dual-read/write, contract ở release sau |
| Thêm cột NOT NULL không có default | Code cũ insert thiếu giá trị sẽ thất bại | Thêm nullable/default, backfill, sau đó mới siết constraint |
| Đổi kiểu dữ liệu | Code cũ/new có thể parse hoặc ghi sai | Thêm cột mới và chuyển đổi theo giai đoạn |
| Đổi ý nghĩa enum/status | Code cũ không hiểu giá trị mới | Mở rộng reader trước, rồi mới cho phép writer phát sinh giá trị |
| Thay JSON structure | Reader cũ có thể không hiểu field hoặc shape mới | Giữ field cũ, version payload hoặc dùng tolerant reader |
| Thay đổi uniqueness/constraint | Dữ liệu hiện tại có thể vi phạm constraint mới | Kiểm tra và xử lý duplicate trước khi áp constraint |
| Xóa dữ liệu cũ | Rollback app có thể không còn dữ liệu cần thiết | Chỉ xóa sau retention window và xác minh consumer |

Không chỉ kiểm tra schema. Cần kiểm tra cả **ngữ nghĩa dữ liệu**. Ví dụ, đổi status từ `pending` sang `queued` có thể không làm migration lỗi, nhưng frontend hoặc plugin cũ có thể coi giá trị mới là trạng thái không hợp lệ.

### 3.3. Expand–migrate–contract

Chiến lược này chia thay đổi phá vỡ tương thích thành các release nhỏ:

~~~mermaid
flowchart LR
  A["S1: old schema + app v1"] --> B["Expand S2: add new nullable field"]
  B --> C["Deploy app v2: read old/new, dual-write"]
  C --> D["Backfill and verify old rows"]
  D --> E["Deploy app v3: read new field"]
  E --> F["Wait for v1 removal and rollback window"]
  F --> G["Contract S3: remove old field"]
~~~

**Expand:** chỉ thêm cấu trúc mà code cũ có thể bỏ qua, như bảng mới, cột nullable hoặc index được tạo theo cách phù hợp với database engine.

**Migrate:** triển khai code hiểu cả cấu trúc cũ và mới. Nếu cần, dual-write trong một khoảng thời gian; backfill dữ liệu cũ theo batch và đối chiếu kết quả.

**Contract:** chỉ xóa cột, bảng hoặc giá trị cũ khi không còn code hay consumer nào sử dụng chúng. Phải tính cả thời gian rollback, job nền, worker, công cụ báo cáo và phiên bản frontend còn được phục vụ từ cache.

Chi tiết viết migration Knex, transaction, lock và backfill thuộc quy trình quản lý migration của plugin. Ở bước triển khai, điều quan trọng là bảo đảm từng release chỉ phụ thuộc vào schema đã được chuẩn bị và mọi phiên bản đang chạy cùng đọc/ghi được dữ liệu.

## 4. Chuẩn bị trước khi cập nhật

Không bắt đầu rollout chỉ vì image build thành công. Một release cần có preflight để phát hiện sớm vấn đề tương thích.

### 4.1. Kiểm tra artifact và cấu hình

- Xác nhận image reference dùng digest đã được pipeline phát hành.
- Đối chiếu Git SHA, release ID và image labels.
- Kiểm tra cấu hình mới theo schema của phiên bản ứng dụng.
- Xác nhận secret reference tồn tại và workload có quyền đọc.
- Kiểm tra endpoint, callback URL, issuer, audience và external integration.
- Xác nhận plugin packages và backend/frontend assets thuộc cùng release dự kiến.
- Kiểm tra resource requests/limits và dung lượng cluster cho surge Pods.

Không sửa trực tiếp cấu hình của Pod đang chạy để hoàn thành rollout. Cập nhật ConfigMap/Secret hoặc GitOps source theo release đã review, sau đó rollout có kiểm soát. Secret value không được đưa vào image hoặc log.

### 4.2. Kiểm tra database

Trước migration hoặc deploy:

1. Xác nhận database endpoint, engine version và connection capacity.
2. Kiểm tra migration history so với schema thực tế.
3. Xác định migration nào cần chạy trước app mới.
4. Kiểm tra dữ liệu hiện tại có vi phạm constraint sắp áp dụng không.
5. Đánh giá lock duration, dung lượng bảng và replication lag.
6. Xác nhận backup gần nhất và đã thử restore theo quy trình.
7. Xác định app version cũ có tương thích với schema sau migration hay không.
8. Kiểm tra connection pool để database không bị quá tải khi tăng replica.

Backup chỉ hữu ích khi có thể restore. Với release có thay đổi dữ liệu lớn hoặc thao tác phá hủy, hãy kiểm tra restore trên môi trường phù hợp trước khi production rollout.

### 4.3. Xác định thứ tự triển khai

Một trình tự thường dùng:

1. Tạo backup/snapshot theo policy.
2. Chạy migration mở rộng schema bằng một migration job có kiểm soát, hoặc dùng startup migration theo chiến lược replica phù hợp.
3. Xác minh migration hoàn tất và dữ liệu cũ vẫn đọc được.
4. Triển khai application version mới.
5. Chờ readiness và rollout hoàn tất.
6. Chạy smoke test và data integrity checks.
7. Bắt đầu backfill hoặc bật feature mới theo từng bước nếu cần.
8. Theo dõi lỗi, latency, database load và plugin metrics.
9. Contract schema ở một release riêng sau khi hết thời gian tương thích.

Nếu migration được plugin chạy ngay trong startup, không để nhiều replica cùng khởi động migration mà chưa có kế hoạch. Helm chart Backstage khuyến nghị dùng `Recreate` hoặc `RollingUpdate` với `maxSurge: 0` để bảo đảm chỉ có một Pod Backstage chạy tại một thời điểm khi migration chạy lúc startup. Phương án khác là chạy migration job riêng trước khi rollout app.

## 5. Chọn chiến lược rollout

Không có một chiến lược duy nhất phù hợp mọi plugin. Quyết định dựa trên việc các phiên bản có thể cùng chạy hay không, migration chạy ở đâu và mức downtime chấp nhận được.

| Chiến lược | Cách hoạt động | Ưu điểm | Điều kiện/rủi ro |
| --- | --- | --- | --- |
| Rolling update | Thay Pod cũ dần bằng Pod mới | Cập nhật liên tục, không cần nhân đôi toàn bộ môi trường | App cũ/mới phải cùng tương thích schema và API |
| Canary | Cho một phần nhỏ traffic tới phiên bản mới | Phát hiện lỗi với blast radius nhỏ | Cần routing/metrics và kiểm soát side effects |
| Blue-green | Chạy môi trường mới song song rồi chuyển traffic | Có thể chuyển traffic nhanh và giữ môi trường cũ để phục hồi | Hai môi trường cùng truy cập database; schema vẫn phải tương thích |
| Recreate | Dừng Pod cũ rồi mới tạo Pod mới | Không có hai app version cùng chạy | Có downtime trong thời gian chuyển đổi |

### 5.1. Rolling update

Kubernetes Deployment mặc định dùng `RollingUpdate`, thường với `maxSurge: 25%` và `maxUnavailable: 25%` nếu không cấu hình khác. `maxSurge` giới hạn số Pod bổ sung trong lúc rollout; `maxUnavailable` giới hạn số Pod có thể không sẵn sàng.

Ví dụ ba replica, rollout tạo thêm tối đa một Pod và không cho phép Pod nào unavailable trong quá trình cập nhật:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: devops-backstage
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  selector:
    matchLabels:
      app: devops-backstage
  template:
    metadata:
      labels:
        app: devops-backstage
    spec:
      containers:
        - name: backstage
          image: ghcr.io/my-business-shop/devops-backstage@sha256:REPLACE_WITH_RELEASE_DIGEST
          ports:
            - name: http
              containerPort: 7007
~~~

Đây là khung Deployment minh họa; bổ sung ConfigMap, Secret, service account, resources, security context và probes phù hợp môi trường. Digest placeholder phải được thay bằng output thật của pipeline.

Rolling update chỉ an toàn khi:

- Schema hỗ trợ cả code cũ và mới trong thời gian overlap.
- Plugin background tasks không tạo side effect trùng hoặc không tương thích.
- Frontend assets và backend API giữ tương thích trong thời gian cache/rollout.
- Readiness probe chỉ cho traffic vào Pod đã sẵn sàng.
- Database đủ connection capacity cho số replica tạm thời tăng lên.

Nếu migration chạy trong startup của từng replica, cân nhắc migration job riêng hoặc cấu hình update strategy tránh nhiều Pod cùng chạy migration. Rolling update với `maxSurge: 1` có thể tạo Pod mới trong khi Pod cũ vẫn chạy; không chọn cấu hình này một cách máy móc cho migration-on-startup.

### 5.2. Canary deployment

Canary đưa một phần nhỏ traffic tới version mới trước khi rollout rộng. Có thể triển khai bằng service mesh, ingress routing hoặc progressive delivery controller.

Canary phù hợp khi:

- API và schema đã tương thích với version cũ.
- Có metrics tách biệt theo version.
- Có thể giới hạn traffic hoặc nhóm người dùng.
- Background job, Catalog processing và scheduler không chạy trùng ngoài ý muốn.

Theo dõi error rate, latency, database connection, plugin task failures và kết quả nghiệp vụ. Với Backstage, nên kiểm tra các luồng chính như Catalog entity lookup, Software Template task, TechDocs page và authentication.

Không chỉ định canary 5% traffic nếu toàn bộ scheduled task vẫn chạy trên cả hai version. Tách scheduler/worker hoặc dùng cơ chế leader/lock phù hợp để tránh thực hiện cùng một tác vụ hai lần.

### 5.3. Blue-green deployment

Blue-green duy trì hai môi trường:

- **Blue:** version hiện đang phục vụ traffic.
- **Green:** version mới được triển khai và kiểm tra trước khi chuyển traffic.

Trình tự:

1. Chuẩn bị schema tương thích với cả blue và green.
2. Deploy green bằng image digest mới.
3. Chạy smoke test qua endpoint nội bộ hoặc test route.
4. Kiểm tra database read/write, auth và plugin integrations.
5. Chuyển traffic sang green.
6. Theo dõi sau cutover.
7. Giữ blue trong thời gian rollback được cho phép.
8. Xóa blue sau khi hết thời gian giữ lại và xác nhận không còn cần rollback.

Blue-green không tự giải quyết data compatibility. Nếu green ghi dữ liệu mà blue không hiểu, quay traffic về blue có thể gây lỗi dù blue Pod vẫn còn chạy.

### 5.4. Recreate deployment

Recreate dừng các Pod cũ trước khi tạo Pod mới. Cách này tạo khoảng downtime nhưng bảo đảm không có hai phiên bản ứng dụng cùng chạy.

Chọn Recreate khi:

- Plugin không hỗ trợ hai version đồng thời.
- Migration chỉ an toàn khi không có app instance cũ truy cập database.
- Một thay đổi cấu hình hoặc runtime không thể overlap.
- Tổ chức chấp nhận maintenance window.

Recreate không thay thế backup, migration verification hoặc data compatibility review. Database vẫn tồn tại sau khi Pod bị thay thế; dữ liệu phải được giữ độc lập với lifecycle của container.

## 6. Health probes và readiness của Backstage

Kubernetes sử dụng probe để quyết định khi nào container đã khởi động, có thể nhận traffic và cần restart hay không. Ba loại probe có vai trò khác nhau:

| Probe | Câu hỏi | Khi thất bại |
| --- | --- | --- |
| Startup | Ứng dụng đã hoàn tất khởi động chưa? | Kubelet restart container nếu vượt ngưỡng |
| Readiness | Pod có thể nhận request lúc này không? | Pod bị loại khỏi endpoint nhận traffic |
| Liveness | Process có còn hoạt động và cần tiếp tục chạy không? | Kubelet restart container nếu vượt ngưỡng |

Với Backstage backend system mới từ phiên bản 1.29, Root Health Service cung cấp:

- `/.backstage/health/v1/readiness`: backend đã sẵn sàng phục vụ request.
- `/.backstage/health/v1/liveness`: process/backend còn sống.

Ở backend cũ hoặc ứng dụng đã tùy biến, endpoint có thể khác. Xác minh endpoint thực sự tồn tại trong phiên bản Backstage của mình trước khi cấu hình probe. Không giả định `/healthcheck` hoặc đường dẫn của chart là có sẵn trong mọi app.

Ví dụ cấu hình:

~~~yaml
containers:
  - name: backstage
    image: ghcr.io/my-business-shop/devops-backstage@sha256:REPLACE_WITH_RELEASE_DIGEST
    ports:
      - name: http
        containerPort: 7007
    startupProbe:
      httpGet:
        path: /.backstage/health/v1/liveness
        port: http
      periodSeconds: 10
      failureThreshold: 30
      timeoutSeconds: 2
    readinessProbe:
      httpGet:
        path: /.backstage/health/v1/readiness
        port: http
      periodSeconds: 5
      failureThreshold: 3
      timeoutSeconds: 2
    livenessProbe:
      httpGet:
        path: /.backstage/health/v1/liveness
        port: http
      periodSeconds: 10
      failureThreshold: 3
      timeoutSeconds: 2
~~~

Giá trị ở đây là điểm khởi đầu để điều chỉnh theo thời gian startup và tải thực tế. `startupProbe` cho ứng dụng đủ thời gian khởi động trước khi liveness/readiness bắt đầu. Readiness cần phản ánh khả năng nhận request; liveness nên phát hiện process bị treo hoặc không thể tiến triển.

Không để liveness phụ thuộc trực tiếp vào mọi dịch vụ ngoài như SCM, search hoặc database nếu một outage tạm thời của dependency sẽ khiến tất cả Pod liên tục restart. Điều đó có thể tạo vòng lặp restart và tăng tải lên hệ thống đang gặp sự cố. Readiness có thể kiểm tra dependency bắt buộc nếu app không thể phục vụ request khi dependency đó không khả dụng; các integration tùy chọn nên được giám sát riêng.

### 6.1. Graceful termination

Khi Kubernetes thay Pod, process cũ cần có thời gian dừng nhận traffic và hoàn tất request đang xử lý:

- Cấu hình `terminationGracePeriodSeconds` đủ cho request/job cần hoàn tất.
- Đảm bảo ứng dụng xử lý `SIGTERM` và đóng HTTP server, connection pool, worker.
- Không bắt đầu công việc mới trong giai đoạn shutdown.
- Kiểm tra readiness/endpoint removal khi Pod bị terminate.
- Tránh thời gian drain ngắn hơn request dài nhất được phép.

Với task nền, xác định rõ task nào có thể retry và task nào cần checkpoint. Một Pod bị terminate giữa chừng không được để lại trạng thái dữ liệu nửa hoàn tất mà không có cách phục hồi.

## 7. Triển khai migration cùng release

Migration thay đổi schema hoặc chuyển đổi dữ liệu. Quy trình triển khai phải biết migration được chạy ở đâu và khi nào.

### 7.1. Migration job riêng

Với production nhiều replica, migration job riêng thường dễ kiểm soát:

~~~mermaid
flowchart TD
  A["Backup / preflight"] --> B["Run one migration job"]
  B --> C{"Migration succeeded?"}
  C -- "No" --> D["Stop rollout and investigate"]
  C -- "Yes" --> E["Verify schema and old-app compatibility"]
  E --> F["Roll out new Backstage image"]
  F --> G["Readiness + smoke tests"]
  G --> H["Backfill / verify data"]
  H --> I["Observe and close release"]
~~~

Migration job phải dùng cùng migration artifact/release đã được kiểm tra, có timeout và log riêng, đồng thời chỉ chạy một lần cho database đích. Nếu job thất bại, dừng rollout code phụ thuộc schema mới.

### 7.2. Migration trong plugin startup

Một số plugin gọi Knex migration khi khởi tạo. Khi đó:

- Xác định plugin nào chạy migration và migration có idempotent không.
- Kiểm tra lock behavior của migration framework.
- Tránh tạo nhiều startup migration process đồng thời nếu chart/plugin không thiết kế cho việc đó.
- Cấu hình `Recreate` hoặc `RollingUpdate` với `maxSurge: 0` theo khuyến nghị chart Backstage khi cần bảo đảm một Pod chạy tại một thời điểm.
- Theo dõi startup duration và readiness timeout.

Migration lock là lớp bảo vệ quan trọng nhưng không thay thế release coordination. Hai app version vẫn có thể không tương thích với schema mới dù chỉ có một process chạy migration.

### 7.3. Chỉ contract sau khi hết thời gian tương thích

Không xóa cột/bảng cũ ngay trong release đầu tiên chuyển code sang schema mới. Chỉ contract khi:

1. Không còn Pod, worker hoặc job chạy code cũ.
2. Không còn client/reporting process đọc cấu trúc cũ.
3. Backfill đã hoàn tất và dữ liệu được đối chiếu.
4. Không còn tính năng cần fallback.
5. Thời gian rollback về app cũ đã kết thúc.
6. Backup/restore policy đáp ứng yêu cầu lưu giữ.

Nếu không thể đáp ứng các điều kiện trên, giữ schema tương thích và trì hoãn contract.

## 8. Xác minh dữ liệu sau triển khai

Sau rollout, cần chứng minh cả ứng dụng và dữ liệu hoạt động đúng. Kiểm tra readiness chỉ chứng minh backend đạt health policy; nó không xác nhận dữ liệu nghiệp vụ đã được chuyển đổi đúng.

### 8.1. Xác minh migration state

Đọc migration ledger và schema state bằng tài khoản vận hành có quyền phù hợp. Với Knex, migration history thường được lưu trong bảng `knex_migrations`, nhưng tên bảng và schema có thể được plugin tùy chỉnh.

Kiểm tra:

- Migration bắt buộc đã được áp dụng.
- Không có migration pending ngoài kế hoạch.
- Không có lock bị giữ bất thường.
- Bảng/cột/index/constraint mong đợi tồn tại.
- Không có migration chạy lặp hoặc batch chưa hoàn tất.

Không sửa migration ledger bằng tay chỉ để làm trạng thái trông như đã hoàn tất. Nếu ledger khác schema thật, cần điều tra và đối chiếu trước khi tiếp tục.

### 8.2. Xác minh tính toàn vẹn dữ liệu

Chọn phép kiểm tra theo thay đổi cụ thể:

| Kiểm tra | Ví dụ |
| --- | --- |
| Row count | So sánh số release/entity trước và sau migration |
| Nullability | Đếm số row còn thiếu giá trị ở cột mới |
| Mapping | So sánh giá trị cột cũ và cột mới sau backfill |
| Uniqueness | Tìm duplicate trước khi bật unique constraint |
| Referential integrity | Kiểm tra foreign key hoặc quan hệ owner/component |
| State transition | Xác minh trạng thái mới ánh xạ đúng từ trạng thái cũ |
| Recent writes | Tạo và đọc lại một bản ghi kiểm thử qua API |

Ví dụ kiểm tra cột mới đã được backfill:

~~~sql
SELECT
  COUNT(*) AS total_rows,
  COUNT(environment) AS rows_with_new_value,
  COUNT(*) FILTER (WHERE environment IS NULL) AS rows_missing_value
FROM release_history;
~~~

Đây là cú pháp PostgreSQL. Điều chỉnh query cho database engine thực tế và chỉ chạy trên bảng/field thuộc plugin đang triển khai. Không lấy dữ liệu nhạy cảm ra log hoặc report.

Nếu thực hiện dual-write, đối chiếu giá trị hai cột trong một tập dữ liệu đại diện:

~~~sql
SELECT COUNT(*) AS mismatched_rows
FROM release_history
WHERE environment IS DISTINCT FROM environment_name;
~~~

Kết quả mong đợi phụ thuộc quy tắc chuẩn hóa dữ liệu. Nếu có mapping, hãy so sánh sau khi áp dụng mapping thay vì đòi hỏi hai cột giống từng byte.

### 8.3. Smoke test các luồng Backstage

Sau khi Pod Ready, kiểm tra các luồng quan trọng bằng user/service account kiểm thử:

1. Đăng nhập qua authentication provider.
2. Mở Catalog entity đã biết và kiểm tra metadata, owner, relations.
3. Tìm kiếm component và xác minh kết quả.
4. Mở TechDocs của một component đã có tài liệu.
5. Chạy một Software Template an toàn trên repository thử nghiệm.
6. Xem task log và kết quả publish.
7. Kiểm tra CI/CD plugin đọc trạng thái build/deploy.
8. Kiểm tra Kubernetes plugin đọc cluster/namespace được phép.
9. Kiểm tra plugin nội bộ truy cập dữ liệu đã tồn tại.
10. Xác minh thao tác ghi thử có thể đọc lại và cleanup được.

Không dùng smoke test có thể tạo repository, deploy hoặc xóa resource production. Chuẩn bị fixture và target test được kiểm soát.

### 8.4. So sánh trước/sau

Lưu baseline trước rollout và so sánh sau rollout:

- Số lượng Catalog entities và processing errors.
- Số task Scaffolder thành công/thất bại.
- Tỷ lệ HTTP 4xx/5xx và latency theo plugin.
- Database connection count, query latency và lock wait.
- Search indexing lag và kết quả truy vấn.
- Số background task đang chạy hoặc pending.
- Lỗi authentication, permission và external integration.

Backstage có metrics cho Catalog processing và Scaffolder task; tên metric cụ thể có thể khác theo plugin/version. So sánh cùng cửa sổ thời gian và lưu ý traffic thay đổi để tránh kết luận sai.

## 9. Rollout commands và quan sát

Các lệnh sau minh họa cách quan sát Kubernetes Deployment. Nếu tổ chức dùng Helm/GitOps, thay đổi manifest qua nguồn quản lý đã review và để controller thực hiện apply.

~~~sh
kubectl rollout status deployment/devops-backstage -n backstage
kubectl get pods -n backstage -l app=devops-backstage -o wide
kubectl describe deployment/devops-backstage -n backstage
kubectl logs -n backstage <pod-name> --since=15m
kubectl rollout history deployment/devops-backstage -n backstage
kubectl get pods -n backstage -l app=devops-backstage -o jsonpath='{range .items[*]}{.metadata.name}{": "}{.status.containerStatuses[0].imageID}{"\n"}{end}'
~~~

Nếu rollout không tiến triển:

1. Kiểm tra Pod Pending, ImagePullBackOff hoặc CrashLoopBackOff.
2. Kiểm tra readiness/startup probe và container logs.
3. Kiểm tra ConfigMap/Secret reference và quyền truy cập.
4. Kiểm tra database connection, migration error và lock.
5. Kiểm tra `Progressing` condition, ReplicaSet và Kubernetes events.
6. Xác định Pod mới đã nhận traffic hay chưa.
7. Dừng rollout hoặc phục hồi theo release runbook nếu data compatibility bị ảnh hưởng.

`kubectl rollout undo` chỉ đổi Deployment về revision trước. Lệnh này không hoàn tác database migration, không phục hồi dữ liệu đã bị ghi theo format mới và không tự đổi external configuration.

## 10. Rollback ứng dụng và phục hồi dữ liệu

Rollback cần được quyết định dựa trên trạng thái schema và dữ liệu hiện tại.

| Tình huống | Hướng xử lý |
| --- | --- |
| App mới lỗi, schema vẫn backward-compatible | Rollback app về digest cũ và giữ schema mở rộng |
| Readiness fail trước khi nhận traffic | Dừng rollout, kiểm tra config/dependency; rollback app nếu cần |
| App mới ghi dữ liệu theo format mới | Chỉ rollback nếu app cũ hiểu format đó; nếu không, forward-fix |
| Migration chỉ thêm nullable column/table | Thường có thể giữ schema mới khi rollback app |
| Backfill đã hoàn tất | Giữ dữ liệu mới nếu tương thích; kiểm tra mapping trước khi đổi app |
| Contract đã xóa cột cũ | Không rollback về app còn truy cập cột đó nếu chưa phục hồi schema |
| Dữ liệu bị ghi sai hoặc mất | Dừng ghi liên quan, đánh giá restore/repair và đối chiếu audit |

### 10.1. Rollback app trước, schema sau

Trong giai đoạn expand, schema mới vẫn chứa cấu trúc cũ nên rollback app thường chỉ cần đổi image về digest đã biết. Đây là lý do không nên contract trong cùng release với lần chuyển code đầu tiên.

Nếu schema đã contract hoặc dữ liệu mới không tương thích app cũ, rollback app có thể làm tình hình tệ hơn. Khi đó:

- Giữ traffic ở phiên bản có thể đọc schema hiện tại nếu có.
- Ưu tiên forward-fix để khôi phục tương thích.
- Nếu phải restore database, xác định rõ mất dữ liệu phát sinh sau backup.
- Chỉ chạy migration down khi đã hiểu tác động lên dữ liệu và đã thử trên bản sao.

### 10.2. Roll-forward

Roll-forward là phát hành phiên bản sửa lỗi mới hoặc migration bổ sung để đưa hệ thống về trạng thái hợp lệ. Đây thường là hướng an toàn hơn khi migration đã ghi dữ liệu mới hoặc thao tác không thể đảo ngược.

Mọi hành động restore/repair cần ghi lại:

- Thời điểm và release ID.
- Image digest trước/sau.
- Schema state trước/sau.
- Backup/snapshot được sử dụng.
- Phạm vi dữ liệu bị ảnh hưởng.
- Kết quả integrity checks và smoke tests.

Không dùng `down` hoặc `rollback --all` làm phản xạ mặc định trên production.

## 11. Frontend, backend và cấu hình cùng phiên bản

Backstage frontend và backend thường được build thành cùng release image, nhưng browser có thể giữ static assets trong cache trong khi backend đã được cập nhật. Nếu API response hoặc config contract thay đổi không tương thích, user có thể tải frontend cũ và gọi backend mới.

Khi phát hành:

- Giữ API contract tương thích trong khoảng cache/rollout.
- Dùng asset hashing/versioning và cache policy phù hợp.
- Tránh đổi tên API field hoặc enum mà frontend cũ còn dùng.
- Nếu frontend/backend được triển khai riêng, định nghĩa compatibility matrix giữa hai version.
- Kiểm tra config public/frontend không chứa secret và không bị lệch với backend config.

Configuration cũng là một phần của release. Một image tương thích database vẫn có thể không khởi động nếu config key bị xóa, secret reference sai hoặc callback URL đổi trước khi provider được cập nhật.

## 12. Background tasks và nhiều replica

Backstage backend có thể chạy Catalog processing, Scaffolder tasks, scheduler và plugin workers. Khi rollout nhiều replica, cần hiểu tác vụ nào chạy trên từng instance và tác vụ nào được điều phối qua database/lock.

Trước khi tăng replica hoặc canary:

- Xác minh task có cơ chế lock/coordination phù hợp.
- Không để cùng một event bị xử lý hai lần nếu handler không idempotent.
- Đảm bảo task cũ và mới dùng chung payload/schema trong giai đoạn overlap.
- Kiểm tra job đang chạy có thể hoàn tất hoặc resume sau Pod termination.
- Theo dõi retry, queue depth và dead-letter/error state nếu có.
- Không xóa bảng/trạng thái task cũ khi worker phiên bản trước còn cần đọc.

Nếu cần thay đổi payload hoặc task state format, dùng versioned payload hoặc reader tương thích nhiều phiên bản trước khi chuyển writer.

## 13. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Pod mới Ready nhưng API trả lỗi dữ liệu | Readiness chỉ kiểm tra backend, migration/backfill chưa hoàn tất | Chạy data integrity checks và kiểm tra migration state |
| Pod cũ lỗi sau khi migration | Migration xóa/rename cấu trúc cũ quá sớm | Giữ schema backward-compatible hoặc forward-fix |
| Rolling update tạo nhiều Pod cùng chạy migration | Migration được kích hoạt trong startup và maxSurge cho phép overlap | Dùng migration job riêng hoặc update strategy phù hợp |
| Pod mới CrashLoopBackOff | Config thiếu key, database connection lỗi hoặc migration fail | Kiểm tra startup logs, config và DB |
| Readiness fail nhưng liveness pass | Backend chưa sẵn sàng hoặc dependency bắt buộc chưa khả dụng | Kiểm tra readiness detail và dependency |
| Liveness restart liên tục khi database outage | Liveness phụ thuộc vào database/external API | Tách process health khỏi dependency readiness |
| Rollout bị stalled | Pod mới không Ready, image pull fail hoặc thiếu resource | Xem Deployment conditions, events, probes và capacity |
| Catalog entity count giảm | Processing error, migration mapping sai hoặc filter thay đổi | So sánh baseline, logs và dữ liệu nguồn |
| Search trả kết quả cũ | Index chưa rebuild hoặc indexing lag | Theo dõi indexing task và rebuild theo runbook |
| Scaffolder task bị lặp | Hai scheduler/worker cùng xử lý hoặc retry không idempotent | Kiểm tra lock, task state và deduplication |
| Rollback app vẫn lỗi | Schema đã contract hoặc dữ liệu đã đổi format | Đánh giá forward-fix/restore, không lặp rollback mù |
| Database quá tải khi rollout | Surge replica làm tăng connection và query load | Giảm surge, điều chỉnh pool và rollout theo đợt |
| Smoke test pass nhưng user vẫn lỗi | Test không bao phủ auth, cache, plugin hoặc nhóm quyền | Mở rộng test theo persona và plugin quan trọng |

### Quy trình chẩn đoán

1. Ghi nhận release ID, image digest, Git SHA và schema version.
2. Xác định Pod nào đang chạy version cũ/mới và Pod nào nhận traffic.
3. Kiểm tra Deployment conditions, readiness, liveness và events.
4. Đọc log backend theo plugin và correlation ID.
5. Đối chiếu migration history với schema thực tế.
6. Kiểm tra null/mapping/constraint và dữ liệu mới ghi.
7. Xác định rollback app có tương thích với schema hiện tại không.
8. Chọn rollback, forward-fix hoặc restore theo runbook.
9. Chạy lại smoke tests và integrity checks trước khi mở traffic toàn bộ.

## 14. Bài tập thực hành

**Tình huống:** DEVOPS_BACKSTAGE chạy ba Backstage backend replicas sau Kubernetes Service và dùng PostgreSQL bên ngoài. Release v1 lưu môi trường release trong cột `environment_name`. Release v2 thêm cột `environment`, thay đổi một plugin Catalog và cập nhật cấu hình SCM. Hiện tại deployment dùng RollingUpdate mặc định.

**Yêu cầu:**

1. Lập release contract gồm image digest, source revision, app version, schema version, config revision và backup ID.
2. Xác định app v1 có thể chạy trên schema sau migration v2 hay không.
3. Thiết kế expand migration thêm cột `environment` nullable.
4. Cập nhật app v2 đọc fallback và dual-write theo quy tắc nhất quán.
5. Chạy migration bằng một job riêng và xác minh migration history.
6. Backfill dữ liệu cũ theo batch; so sánh giá trị hai cột.
7. Chọn RollingUpdate với readiness/startup/liveness probes phù hợp.
8. Kiểm tra health endpoints của đúng phiên bản Backstage đang chạy.
9. Rollout một canary hoặc một nhóm Pod và theo dõi error rate, latency, DB load.
10. Chạy smoke test Catalog, TechDocs, Scaffolder, SCM integration và authentication.
11. Đối chiếu entity count, task state và dữ liệu release trước/sau.
12. Thử rollback app v2 về v1 trong khi schema S2 vẫn giữ cột cũ.
13. Chỉ thiết kế contract migration sau khi không còn v1 và rollback window kết thúc.
14. Viết runbook xử lý migration fail, readiness fail, stalled rollout và data mismatch.

**Tiêu chí hoàn thành:** Không có thời điểm app v1 truy cập schema đã xóa cột cũ; migration chỉ chạy theo quy trình có kiểm soát; Pod mới chỉ nhận traffic khi Ready; dữ liệu được đối chiếu sau rollout; rollback app không đòi hỏi rollback schema trong giai đoạn expand.

## 15. Checklist trước và sau deployment

### Trước deployment

- [ ] Release contract có image digest và source revision.
- [ ] Application version và required schema version được ghi riêng.
- [ ] Đã kiểm tra backward/forward compatibility giữa app versions.
- [ ] Migration và backfill có thứ tự thực hiện rõ ràng.
- [ ] Backup/snapshot đã được xác nhận và có restore procedure.
- [ ] Config schema, environment và secret references hợp lệ.
- [ ] SCM, auth, Kubernetes và cloud integrations đã được kiểm tra.
- [ ] Chọn rollout strategy phù hợp với migration lifecycle.
- [ ] Nếu migration chạy startup, đã kiểm soát số Pod khởi chạy.
- [ ] Startup/readiness/liveness probes trỏ tới endpoint tồn tại.
- [ ] Resource/connection capacity đủ cho surge replicas.
- [ ] Có rollback target và điều kiện schema compatibility.

### Sau deployment

- [ ] Rollout status hoàn tất và toàn bộ Pod mong muốn Ready.
- [ ] Pod imageID khớp digest được phát hành.
- [ ] Không có migration pending ngoài kế hoạch hoặc lock bất thường.
- [ ] Row count, nullability, mapping và constraint checks đạt.
- [ ] Catalog, Search, TechDocs và Scaffolder hoạt động.
- [ ] Authentication và permission hoạt động theo nhóm user.
- [ ] SCM/CI/CD/Kubernetes integrations hoạt động.
- [ ] Background task không bị lặp hoặc mắc kẹt.
- [ ] HTTP error rate, latency và database load nằm trong ngưỡng.
- [ ] Không có data mismatch hoặc lỗi processing tăng bất thường.
- [ ] Release record và deployment record được cập nhật.
- [ ] Contract migration được trì hoãn tới khi hết thời gian tương thích.

## 16. Ghi nhớ

Triển khai cập nhật Backstage là thay đổi đồng thời giữa application, schema, cấu hình và các dependency. Trong rolling update, app cũ và mới có thể cùng truy cập database; do đó schema phải tương thích với cả hai. Hãy chuẩn bị schema theo expand–migrate–contract, chạy migration có kiểm soát, dùng readiness để điều khiển traffic, và xác minh dữ liệu bằng migration state, integrity checks cùng smoke tests của các plugin. Rollback Deployment chỉ đổi image, không tự phục hồi database. Với DEVOPS_BACKSTAGE, release contract, rollout gate, monitoring và runbook giúp mỗi lần nâng cấp giữ được dữ liệu Catalog, TechDocs, Scaffolder và trạng thái tích hợp trong khi portal tiếp tục phục vụ lập trình viên.

## Tài liệu tham khảo

- [Backstage — Deploying Backstage to production](https://backstage.io/docs/next/golden-path/deployment/)
- [Backstage — Deploying with Kubernetes](https://backstage.io/docs/deployment/k8s/)
- [Backstage — Monitoring your deployment](https://backstage.io/docs/golden-path/deployment/monitoring/)
- [Backstage — Root Health Service](https://backstage.io/docs/next/backend-system/core-services/root-health/)
- [Backstage Helm Chart — Deployment strategy and probes](https://github.com/backstage/charts/blob/main/charts/backstage/values.yaml)
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes — Update a Deployment Without Downtime](https://kubernetes.io/docs/tasks/run-application/update-deployment-rolling/)
- [Kubernetes — Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/)
- [Kubernetes — Managing Workloads](https://kubernetes.io/docs/concepts/workloads/management/)
