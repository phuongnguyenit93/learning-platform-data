# Phối hợp migration, phê duyệt production và đường quay lui

## Mục tiêu học tập

Sau bài học thuộc chương **Tích hợp CI/CD** của **DEVOPS_BACKSTAGE**, bạn có thể:

1. Thiết kế release flow kết hợp database/schema migration, triển khai ứng dụng và kiểm tra sau deploy.
2. Phân biệt migration tương thích ngược với migration phá vỡ tương thích, đồng thời áp dụng chiến lược expand-contract.
3. Lập thứ tự thực thi migration cho nhiều service có quan hệ phụ thuộc.
4. Thiết lập production approval gate với reviewer, owner, change record và bằng chứng kiểm thử.
5. Tích hợp Backstage Software Catalog, Scaffolder và TechDocs để hiển thị trạng thái release và liên kết quy trình vận hành.
6. Phân biệt vai trò của Backstage với CI/CD platform, migration tool và deployment controller.
7. Triển khai canary, blue-green hoặc progressive delivery với health checks và điều kiện dừng rõ ràng.
8. Xây dựng rollback plan cho application, traffic, feature flag và database.
9. Nhận biết khi nào rollback database không an toàn và cần roll-forward.
10. Kiểm thử pipeline, approval, migration và recovery trong staging trước khi dùng production.

## 1. Vì sao phải phối hợp migration, production approval và rollback?

Một lần phát hành thường thay đổi nhiều thành phần cùng lúc: application code, database schema, dữ liệu, API contract, cấu hình, feature flag và hạ tầng. Nếu các bước chạy sai thứ tự, service có thể ngừng hoạt động dù từng job riêng lẻ đều thành công.

Ví dụ, phiên bản mới của payments-api yêu cầu cột payment_status trong database. Nếu pipeline triển khai application trước khi cột được tạo, request mới có thể lỗi. Nếu pipeline xóa cột status ngay trong cùng release, phiên bản application cũ có thể không còn hoạt động và việc rollback code trở nên nguy hiểm.

Một release an toàn cần trả lời:

- **Migration:** thay đổi schema hoặc dữ liệu nào cần chạy trước, trong hoặc sau khi deploy?
- **Approval:** ai chịu trách nhiệm chấp thuận thay đổi production và dựa trên bằng chứng nào?
- **Deployment:** phát hành cho bao nhiêu instance hoặc phần trăm traffic trước khi mở rộng?
- **Rollback:** khi health check thất bại, có thể quay về phiên bản trước bằng cách nào?
- **Data safety:** migration đã thay đổi dữ liệu theo cách không thể đảo ngược chưa?
- **Coordination:** các service phụ thuộc có tương thích với phiên bản mới trong suốt quá trình rollout không?

Với DEVOPS_BACKSTAGE, developer cần nhìn thấy service owner, release run, migration status, approval, deployment state và runbook từ một điểm truy cập thống nhất.

## 2. Vai trò của Backstage trong release workflow

Backstage là developer portal. Software Catalog mô tả Component, owner, dependency và link tới công cụ vận hành. Scaffolder có thể khởi tạo quy trình hoặc yêu cầu pipeline thực hiện một công việc. Plugin CI/CD và deployment tích hợp giúp người dùng theo dõi build, release, deployment và các hệ thống liên quan.

Backstage không phải migration engine hoặc production deployment controller. Hệ thống chuyên trách vẫn thực thi lệnh migration, kiểm tra approval, chuyển traffic và rollback.

| Thành phần | Trách nhiệm chính |
| --- | --- |
| Backstage Software Catalog | Lưu ownership, dependency, metadata và link vận hành |
| Backstage Scaffolder | Tạo repository, mở change request hoặc yêu cầu CI/CD workflow |
| CI/CD platform | Chạy build, test, migration job, approval gate và release workflow |
| Migration tool | Quản lý version schema, thứ tự migration, checksum và trạng thái migration |
| Deployment controller | Triển khai canary/blue-green, theo dõi health và chuyển traffic |
| Observability platform | Cung cấp metrics, logs, traces và alert cho quyết định rollout |
| Incident/change process | Ghi nhận người phê duyệt, rủi ro, thời điểm và kết quả thay đổi |

Một nguyên tắc quan trọng: Backstage hiển thị và kết nối quy trình; CI/CD platform và deployment platform thực thi policy. Không chỉ ẩn nút Deploy trên giao diện để bảo vệ production.

### 2.1. Release flow tổng thể

~~~mermaid
flowchart TD
    PR["Pull Request"] --> CI["Build, test, dependency checks"]
    CI --> STAGE["Deploy staging"]
    STAGE --> VERIFY["Integration, migration và smoke tests"]
    VERIFY --> READY{"Release evidence đạt?"}
    READY -- "No" --> FIX["Sửa lỗi / tạo release mới"]
    READY -- "Yes" --> APPROVAL["Production approval"]
    APPROVAL --> EXPAND["Production expand migration"]
    EXPAND --> CANARY["Deploy canary / blue-green"]
    CANARY --> HEALTH{"Metrics và health đạt?"}
    HEALTH -- "No" --> STOP["Stop rollout"]
    STOP --> ROLLBACK["Rollback app/traffic hoặc roll-forward"]
    HEALTH -- "Yes" --> FULL["Complete rollout"]
    FULL --> CONTRACT["Contract migration ở release sau"]
    FULL --> CATALOG["Cập nhật release evidence trong Catalog"]
~~~

Flow trên là mẫu tổng quát. Không phải mọi release đều cần migration hoặc manual approval. Hãy chọn các gate theo mức độ rủi ro và chính sách của tổ chức.

## 3. Phân loại migration trước khi viết pipeline

Migration là thay đổi có phiên bản đối với schema hoặc dữ liệu. Trước khi chọn thứ tự job, cần xác định migration thuộc loại nào.

| Loại migration | Ví dụ | Rủi ro chính |
| --- | --- | --- |
| Schema additive | Thêm nullable column, table hoặc index mới | Lock, dung lượng, index build và tương thích |
| Schema destructive | Xóa column/table, đổi kiểu dữ liệu không tương thích | Phiên bản cũ không còn chạy được |
| Data migration | Backfill dữ liệu, chuẩn hóa trạng thái | Thời gian chạy, dữ liệu sai hoặc cập nhật lặp |
| Permission migration | Đổi role, grant hoặc ownership | Service mất quyền hoặc quyền bị mở rộng |
| Infrastructure migration | Đổi database host, storage hoặc network | Downtime, consistency và cutover |
| API/event contract migration | Đổi field hoặc message format | Producer/consumer không cùng phiên bản |

Không phải mọi thay đổi schema đều an toàn chỉ vì câu lệnh là ALTER TABLE ADD. Thêm column NOT NULL không có default, tạo index lớn hoặc đổi kiểu dữ liệu có thể khóa bảng hoặc làm migration kéo dài.

### 3.1. Kiểm tra trước migration

Trước khi chạy, cần xác định:

- Database engine và phiên bản.
- Kích thước bảng và tốc độ ghi.
- Lock behavior của câu lệnh migration.
- Có hỗ trợ online/concurrent index build không.
- Migration có nằm trong transaction không.
- Có thể chạy lại an toàn không.
- Có cần backfill theo batch không.
- Có thể pause/resume không.
- Backup/restore và point-in-time recovery đã được kiểm tra chưa.
- Application phiên bản cũ và mới có cùng chạy được trong giai đoạn chuyển tiếp không.

Đối với migration dài, tránh giữ transaction hoặc lock lớn trong suốt quá trình nếu database không hỗ trợ cách đó an toàn. Kiểm thử trên dữ liệu gần production và đo thời gian thực tế.

## 4. Dùng expand-contract để giữ tương thích

Expand-contract là chiến lược thay đổi schema qua nhiều release để phiên bản cũ và mới cùng hoạt động trong giai đoạn chuyển tiếp.

Giả sử database có column status, và application muốn chuyển sang payment_status.

~~~mermaid
flowchart LR
    A["Release 1<br/>Add payment_status"] --> B["Release 2<br/>Dual write / backfill"]
    B --> C["Release 3<br/>Read payment_status"]
    C --> D["Release 4<br/>Stop using status"]
    D --> E["Release 5<br/>Drop status"]
~~~

### 4.1. Giai đoạn Expand

Thêm cấu trúc mới mà không phá cấu trúc cũ:

~~~sql
ALTER TABLE payments
ADD COLUMN payment_status VARCHAR(32);
~~~

Ở giai đoạn này:

- Application cũ vẫn đọc/ghi status.
- Application mới có thể bắt đầu ghi cả hai cột.
- Chưa xóa hoặc đổi tên column cũ.
- Migration cần có guard nếu pipeline có thể chạy lại.

Đối với database lớn, kiểm tra cách thêm column có default ảnh hưởng tới table rewrite hay lock tùy engine/version.

### 4.2. Backfill dữ liệu

Đồng bộ dữ liệu cũ sang column mới theo batch:

~~~sql
UPDATE payments
SET payment_status = status
WHERE payment_status IS NULL;
~~~

Đây là ví dụ đơn giản. Với bảng lớn, không nên mặc định chạy một câu UPDATE duy nhất trong giờ cao điểm. Hãy chia batch theo primary key hoặc cursor, giới hạn tốc độ và theo dõi replication lag.

Backfill nên:

- Có checkpoint để tiếp tục sau lỗi.
- Có điều kiện chỉ cập nhật row chưa được chuyển.
- Không ghi đè dữ liệu mới hơn.
- Có metric về số row đã xử lý và còn lại.
- Có thể chạy lại mà không tạo sai lệch.
- Có kiểm tra số lượng và tính nhất quán sau khi hoàn tất.

Nếu application vẫn ghi vào status trong lúc backfill, cần dual-write hoặc một chiến lược đồng bộ khác để không bỏ lỡ update mới.

### 4.3. Giai đoạn Switch Read

Khi backfill và validation đạt, triển khai application đọc payment_status.

Trong thời gian chuyển tiếp:

- Có thể vẫn dual-write cả hai field.
- Theo dõi lỗi đọc và dữ liệu null.
- Dùng feature flag để bật hành vi mới theo từng nhóm.
- Giữ khả năng quay về code cũ khi schema vẫn tương thích.

### 4.4. Giai đoạn Contract

Sau khi xác nhận mọi instance và consumer đã ngừng dùng column cũ, mới xóa:

~~~sql
ALTER TABLE payments
DROP COLUMN status;
~~~

Contract thường nên là một migration riêng ở release sau. Không gộp drop column vào cùng release đầu tiên thay đổi code đọc/ghi, vì rollback application cũ sẽ không còn tương thích.

### 4.5. Compatibility matrix

| Application | Schema cũ | Schema sau Expand | Schema sau Contract |
| --- | --- | --- | --- |
| Phiên bản cũ | Hoạt động | Hoạt động nếu thay đổi additive | Có thể lỗi |
| Phiên bản chuyển tiếp | Không nên deploy trước Expand | Hoạt động | Không còn tương thích nếu vẫn cần column cũ |
| Phiên bản mới | Không nên giả định tương thích | Hoạt động | Hoạt động nếu không còn dùng column cũ |

Lập ma trận này trước khi tạo pipeline. Mỗi release phải ghi rõ phiên bản application nào tương thích với schema hiện tại.

## 5. Migration nhiều service và dependency order

Một hệ thống có thể gồm payments-api, billing-worker và reporting-service cùng dùng dữ liệu hoặc event contract. Khi migration ảnh hưởng nhiều consumer, cần phối hợp theo dependency graph.

Ví dụ đổi event từ payment.status sang payment.state:

1. Consumer được cập nhật để đọc cả field cũ và mới.
2. Producer bắt đầu phát cả hai field.
3. Xác minh tất cả consumer đọc field mới thành công.
4. Producer ngừng phát field cũ.
5. Consumer ngừng hỗ trợ field cũ.
6. Xóa compatibility code ở một release sau.

Không thay đổi producer trước khi consumer có khả năng đọc format mới. Với schema database dùng chung, xác định rõ service nào sở hữu schema và migration.

### 5.1. Một migration owner

Mỗi schema nên có một owner có quyền quyết định:

- Migration version.
- Thứ tự chạy.
- Compatibility window.
- Backfill strategy.
- Validation và cutover.
- Contract timing.
- Recovery plan.

Tránh để nhiều service tự chạy cùng một migration script trên cùng database khi không có cơ chế coordination. Dùng một migration job có quyền riêng và ghi nhận migration version trong hệ thống migration tool.

### 5.2. Migration dependency graph

~~~mermaid
flowchart TD
    DB["Database schema"] --> API["payments-api"]
    API --> WORKER["billing-worker"]
    API --> REPORT["reporting-service"]
    CONTRACT["Event contract v2"] --> API
    CONTRACT --> WORKER
    CONTRACT --> REPORT
~~~

Khi thay đổi schema hoặc event contract, xác định thứ tự deploy theo graph và kiểm tra cả consumer không nằm trong cùng release train.

### 5.3. Tránh migration chạy song song

Nếu hai pipeline chạy đồng thời trên cùng database, có thể xảy ra:

- Cùng cố chạy migration version kế tiếp.
- Một job giữ lock khiến job khác chờ.
- Backfill và application ghi đè dữ liệu nhau.
- Release cũ chạy migration sau release mới.
- Migration history không phản ánh đúng trạng thái.

Dùng migration tool có version table và locking phù hợp với database engine. Nếu pipeline cần một distributed lock riêng, dùng lock bền vững và có timeout/lease; không dựa vào một biến trong memory của runner.

## 6. Migration job trong CI/CD

Migration nên là một job rõ ràng, có quyền truy cập database được giới hạn và log/audit đầy đủ.

Ví dụ command với Flyway:

~~~bash
export FLYWAY_URL="$DATABASE_URL"
export FLYWAY_USER="$MIGRATION_USER"
export FLYWAY_PASSWORD="$MIGRATION_PASSWORD"

flyway validate
flyway migrate
~~~

Các biến môi trường là ví dụ; trong production hãy inject chúng từ secret manager hoặc workload identity. Không echo giá trị secret hoặc bật shell tracing có thể làm lộ credential. Kiểm tra cấu hình Flyway của phiên bản đang dùng để xác nhận tên biến môi trường và precedence.

### 6.1. Tách quyền migration và quyền runtime

Application runtime thường không cần quyền ALTER/DROP schema. Nên dùng:

- Migration identity: quyền DDL/DML cần thiết cho migration.
- Runtime identity: quyền đọc/ghi dữ liệu mà application cần.
- Read-only verification identity: quyền kiểm tra schema hoặc dữ liệu sau migration.

Không dùng cùng một database superuser cho CI, application và developer workstation.

### 6.2. Preflight và validation

Trước khi chạy migration:

- Kiểm tra database target đúng environment.
- Kiểm tra application version và release ID.
- Kiểm tra migration version hiện tại.
- Kiểm tra backup/PITR và khả năng restore.
- Kiểm tra lock/replication lag và dung lượng.
- Kiểm tra maintenance window nếu cần.
- Kiểm tra migration có được phê duyệt.
- Dừng nếu target hoặc schema version không đúng kỳ vọng.

Sau migration:

- Xác minh migration version.
- Kiểm tra schema và constraint.
- Chạy smoke query.
- Kiểm tra số row, null, duplicate và invariant nghiệp vụ.
- Kiểm tra application compatibility.
- Ghi kết quả và timestamp vào release evidence.

### 6.3. Migration không nên chạy trong mọi replica lúc startup

Nếu mỗi application replica tự chạy migration khi khởi động, rolling deployment có thể khiến nhiều instance cùng chạy DDL. Điều này tạo race condition và khiến application readiness phụ thuộc vào migration.

Ưu tiên một migration job riêng trong pipeline hoặc deployment workflow. Nếu framework bắt buộc migration lúc startup, cần bảo đảm có locking và hành vi concurrency được tài liệu hóa, kiểm thử.

## 7. Phê duyệt production

Production approval là gate có người chịu trách nhiệm chấp thuận thay đổi trước khi pipeline thực hiện bước nhạy cảm.

Approval không chỉ là nút bấm. Người phê duyệt cần biết:

- Release nào sẽ được triển khai.
- Source commit và image digest nào sẽ chạy.
- Migration nào sẽ được áp dụng.
- Database/service nào bị ảnh hưởng.
- Test và scan nào đã pass.
- Rollback hoặc roll-forward plan là gì.
- Ai là owner và người on-call.
- Thời gian triển khai và cách liên lạc khi có sự cố.

### 7.1. Tách các loại approval

| Gate | Người/phạm vi phê duyệt | Bằng chứng |
| --- | --- | --- |
| Code review | Code owner/maintainer | PR diff, test và security checks |
| Migration review | Database owner/service owner | SQL, compatibility matrix, lock analysis, restore plan |
| Production change | Release manager/on-call/approver | Change record, release evidence và rollout plan |
| Security approval | Security/platform team khi policy yêu cầu | Scan, SBOM, exception và risk acceptance |
| Emergency change | Incident commander hoặc người được ủy quyền | Incident ID, mitigation và post-incident review |

Không yêu cầu mọi release phải qua tất cả gate nếu chính sách không cần. Migration destructive, thay đổi permission, data retention hoặc ảnh hưởng nhiều service thường cần review sâu hơn.

### 7.2. GitHub Environments làm approval gate

GitHub Actions có thể gắn job với Environment:

~~~yaml
jobs:
  production-release:
    name: Production release
    runs-on: ubuntu-latest
    environment: production
    steps:
      - name: Run approved release
        run: ./scripts/release-production.sh
~~~

Required reviewers, wait timer, deployment branch restrictions và environment secrets được cấu hình trong GitHub repository/environment settings theo khả năng plan và chính sách hiện tại. Chỉ khai báo environment: production trong YAML không tự tạo reviewer policy.

Job sẽ chờ các protection rules của environment trước khi bắt đầu. Sau khi được phê duyệt, job mới có thể truy cập environment secrets được bảo vệ.

Không để người phê duyệt tự approve thay đổi do chính họ tạo nếu separation of duties là yêu cầu của tổ chức. Kiểm tra reviewer eligibility và quyền admin bypass.

### 7.3. GitLab protected environments

Trong GitLab, protected environments và deployment approvals có thể giới hạn ai được deploy và yêu cầu approval trước production deployment. Quy tắc chính xác phụ thuộc GitLab tier/version và cấu hình project/group.

Hãy kiểm tra:

- Environment production đã được protect chưa.
- Allowed to deploy có đúng nhóm không.
- Required approvals có đúng số lượng không.
- Approver có tách biệt với người triển khai không.
- Approval có gắn với deployment job và audit event không.
- Emergency bypass có được ghi nhận không.

### 7.4. Approval evidence

Một approval record nên lưu:

~~~yaml
release:
  id: payments-api-2026.12.01-rc3
  commit: 4f2c8b7
  image: registry.example.internal/payments-api@sha256:RELEASE_DIGEST
  migration:
    from: 041
    to: 043
    strategy: expand
  environment: production
  approvers:
    - group:default/platform-operations
  evidence:
    stagingRun: https://ci.example.internal/runs/4821
    migrationReport: https://artifacts.example.internal/releases/rc3/migration.json
    securityReport: https://security.example.internal/reports/payments-api
    rollbackRunbook: https://backstage.example.internal/docs/default/component/payments-api/rollback
~~~

Đây là cấu trúc metadata minh họa. Không lưu secret hoặc token trong approval record. Giữ evidence bất biến hoặc có audit history để truy vết quyết định.

## 8. Tích hợp approval và release status với Backstage

### 8.1. Software Catalog làm điểm vào vận hành

Component entity nên có owner và link tới pipeline, dashboard, migration guide và runbook:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  title: Payments API
  description: Payment processing service
  annotations:
    github.com/project-slug: acme/payments-api
  links:
    - url: https://ci.example.internal/projects/payments-api
      title: CI/CD pipeline
    - url: https://grafana.example.internal/d/payments-api
      title: Production dashboard
    - url: https://backstage.example.internal/docs/default/component/payments-api/runbook
      title: Operations runbook
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  dependsOn:
    - resource:default/payments-db
~~~

Catalog link giúp người dùng truy cập evidence. Không hardcode trạng thái production approved trong entity descriptor vì trạng thái đó sẽ stale sau lần deploy tiếp theo.

### 8.2. Hiển thị release evidence

Một entity page có thể hiển thị:

- Current deployed version và image digest.
- Release run gần nhất.
- Migration version hiện tại.
- Production approval status.
- Canary percentage và health status.
- Last successful deployment.
- Link tới rollback runbook.
- Open incidents và pending change.

Mỗi trạng thái cần có timestamp và source. Nếu CI/CD API không phản hồi, hiển thị trạng thái unknown/stale thay vì tiếp tục hiển thị pass cũ như trạng thái hiện tại.

### 8.3. Dùng Scaffolder để yêu cầu release

Scaffolder có thể:

- Tạo release request hoặc Pull Request.
- Kiểm tra metadata/owner trước khi yêu cầu deploy.
- Gọi workflow dispatch hoặc release API đã được allowlist.
- Trả link tới pipeline run.
- Ghi release metadata vào Catalog hoặc hệ thống release record qua integration có kiểm soát.

Scaffolder không nên giữ database admin credential rồi tự chạy migration production trực tiếp. Hãy để CI/CD identity và approval policy kiểm soát lệnh production.

### 8.4. Quyền truy cập và audit

- Chỉ nhóm được phép mới thấy hoặc kích hoạt production release action.
- Backend kiểm tra permission; không chỉ ẩn nút trên frontend.
- Service token chỉ có quyền dispatch workflow cần thiết.
- Workflow tự kiểm tra branch, artifact digest và environment protection.
- Mọi trigger, approval, cancel và rollback cần có audit record.
- Không truyền secret qua template input hoặc task output.

## 9. Progressive delivery sau approval

Sau khi approval và migration additive hoàn tất, có thể triển khai theo từng giai đoạn để giới hạn blast radius.

### 9.1. Rolling deployment

Thay instance cũ bằng instance mới theo từng batch. Cần bảo đảm cả hai phiên bản cùng hoạt động được với schema và API contract trong thời gian rollout.

### 9.2. Blue-green deployment

Duy trì hai environment:

- Blue: phiên bản hiện đang phục vụ traffic.
- Green: phiên bản mới được deploy và kiểm thử.

Sau khi green đạt health checks, chuyển traffic sang green. Nếu có lỗi, chuyển traffic về blue nếu schema và dữ liệu vẫn tương thích.

### 9.3. Canary deployment

Bắt đầu với một phần traffic nhỏ:

~~~text
5% traffic → 10 phút quan sát
25% traffic → 10 phút quan sát
50% traffic → 15 phút quan sát
100% traffic → hoàn tất
~~~

Các tỷ lệ và thời gian chỉ là ví dụ. Điều chỉnh theo traffic, service criticality, thời gian quan sát cần thiết và khả năng phát hiện lỗi.

### 9.4. Điều kiện tiếp tục rollout

Theo dõi:

- Error rate và HTTP 5xx.
- Latency p95/p99.
- Saturation CPU/memory/thread pool.
- Queue lag và retry rate.
- Database connection/lock/replication lag.
- Business metrics như payment success rate.
- Dependency error và timeout.
- Log/traces có lỗi mới.

Không chỉ dựa vào CPU hoặc HTTP 200. Một payment service có thể trả HTTP 200 nhưng tỷ lệ giao dịch thất bại tăng.

### 9.5. Automated rollback

Deployment controller có thể tự dừng hoặc rollback khi metrics vượt ngưỡng. Cần định nghĩa:

- Metric nào là gate.
- Ngưỡng và cửa sổ đánh giá.
- Bao nhiêu lần vi phạm thì rollback.
- Có bỏ qua alert đã biết không.
- Ai được phép override.
- Sau rollback có cần mở incident không.

Tránh đặt ngưỡng quá nhạy khiến release liên tục bị rollback do noise. Dùng baseline và alert đã được kiểm thử.

## 10. Thiết kế đường quay lui

Rollback không phải một hành động duy nhất. Cần phân biệt bốn lớp:

| Lớp | Ví dụ rollback | Giới hạn |
| --- | --- | --- |
| Application | Deploy lại image digest trước | Phiên bản cũ phải tương thích schema hiện tại |
| Traffic | Chuyển load balancer về blue hoặc stable revision | Phiên bản đích phải còn healthy |
| Feature flag | Tắt tính năng mới | Không đảo ngược dữ liệu đã ghi |
| Database/data | Restore backup, point-in-time recovery hoặc compensating migration | Có thể mất dữ liệu mới, downtime và cần phối hợp nhiều service |

### 10.1. Rollback application

Lưu image digest bất biến của release trước. Khi canary thất bại:

1. Dừng rollout.
2. Giữ lại evidence và logs.
3. Chuyển traffic về revision ổn định.
4. Xác minh health và business metrics.
5. Ghi nhận release đã rollback.
6. Mở incident/change record nếu cần.

Không dùng lại tag mutable như latest để rollback. Lưu digest đã deploy thực tế.

### 10.2. Rollback traffic

Với blue-green, có thể chuyển traffic về blue nếu blue vẫn tương thích với schema. Với canary, đưa tỷ lệ traffic của revision mới về 0 và xác minh stable revision.

Traffic rollback thường nhanh hơn database restore. Tuy nhiên, nó không sửa dữ liệu đã bị application mới ghi theo format mới.

### 10.3. Rollback feature flag

Feature flag hữu ích để vô hiệu hóa behavior mới mà không cần rebuild/deploy. Nhưng flag chỉ đảo behavior, không tự phục hồi dữ liệu hoặc side effect đã tạo.

Flag cần:

- Owner.
- Default value rõ.
- Audit khi thay đổi.
- Kill switch đã được test.
- Ngày xóa flag sau khi rollout ổn định.

### 10.4. Database rollback có thể không an toàn

Sau khi application mới ghi dữ liệu vào column mới, xóa column đó hoặc restore database có thể làm mất dữ liệu. Migration destructive thường không có reverse script an toàn.

Trước production migration, xác định:

- Có thể reverse schema không?
- Có thể map dữ liệu mới về schema cũ không?
- Dữ liệu mới đã được consumer khác sử dụng chưa?
- Backup có restore được không?
- Point-in-time recovery mất bao nhiêu thời gian?
- Có cần maintenance mode hoặc write freeze không?
- Roll-forward có an toàn hơn không?

Đối với migration additive, thường nên rollback application và giữ schema mới. Schema mới vẫn tương thích với application cũ, nên không cần chạy reverse migration ngay.

### 10.5. Roll-forward thay vì rollback

Khi dữ liệu đã thay đổi không thể đảo ngược, phương án an toàn có thể là:

- Giữ application mới nhưng tắt feature bằng flag.
- Phát hành patch sửa lỗi.
- Chạy compensating migration.
- Sửa dữ liệu theo batch có audit.
- Tạm dừng consumer để ngăn lỗi lan rộng.
- Restore từ backup khi tổn thất dữ liệu có thể chấp nhận và đã có quyết định rõ.

Không tự động chạy down migration sau mọi lỗi deploy. Down migration có thể phá dữ liệu hoặc làm schema không còn tương thích với application đang chạy.

## 11. Backup, restore và recovery rehearsal

Backup chỉ có giá trị khi restore được kiểm chứng.

Trước migration có rủi ro cao:

- Xác minh backup gần nhất và retention.
- Kiểm tra point-in-time recovery.
- Thử restore trên environment riêng.
- Ghi thời gian RTO/RPO thực tế.
- Kiểm tra consistency sau restore.
- Xác định ai được quyền khởi động restore.
- Xác định ảnh hưởng của restore tới các service dùng chung database.

Nếu database được dùng chung bởi nhiều service, restore toàn bộ có thể làm mất dữ liệu của service không liên quan. Cần xem xét database-level isolation, logical restore hoặc compensating recovery theo kiến trúc.

### 11.1. Recovery rehearsal

Diễn tập định kỳ các kịch bản:

1. Migration bị lỗi giữa chừng.
2. Migration chạy thành công nhưng app deploy thất bại.
3. Canary có error rate cao.
4. Schema mới không tương thích với consumer cũ.
5. Backfill chạy quá lâu và gây replication lag.
6. Rollback application thành công nhưng dữ liệu đã thay đổi.
7. Database primary failover trong lúc migration.
8. Approval bị từ chối hoặc hết maintenance window.

Ghi lại thời gian phát hiện, thời gian dừng rollout, thời gian khôi phục và các bước runbook cần sửa.

## 12. Ví dụ GitHub Actions workflow

Workflow dưới đây minh họa thứ tự build → staging → production approval → expand migration → canary → health verification → full rollout.

Required reviewers và environment protection phải được cấu hình trong GitHub repository settings. Các script migration/deploy/verify là script do repository cung cấp và cần được review riêng.

~~~yaml
name: payments-api-release

on:
  push:
    tags:
      - "payments-api-v*"
  workflow_dispatch:

permissions:
  contents: read

jobs:
  build:
    runs-on: ubuntu-latest
    outputs:
      image_digest: ${{ steps.build.outputs.digest }}
    steps:
      - uses: actions/checkout@VERIFIED_FULL_COMMIT_SHA

      - name: Install and test
        run: |
          yarn install --immutable
          yarn test
          yarn build

      - name: Build and push immutable image
        id: build
        uses: docker/build-push-action@VERIFIED_FULL_COMMIT_SHA
        with:
          context: .
          push: true
          tags: registry.example.internal/payments-api:${{ github.sha }}

  staging:
    needs: build
    runs-on: ubuntu-latest
    environment: staging
    steps:
      - uses: actions/checkout@VERIFIED_FULL_COMMIT_SHA
      - name: Run staging migration
        env:
          IMAGE_DIGEST: ${{ needs.build.outputs.image_digest }}
        run: ./scripts/migrate.sh staging expand

      - name: Deploy staging
        env:
          IMAGE_DIGEST: ${{ needs.build.outputs.image_digest }}
        run: ./scripts/deploy.sh staging "$IMAGE_DIGEST"

      - name: Verify staging
        run: ./scripts/verify-release.sh staging

  production:
    needs: [build, staging]
    runs-on: ubuntu-latest
    environment:
      name: production
    concurrency:
      group: payments-api-production
      cancel-in-progress: false
    steps:
      - uses: actions/checkout@VERIFIED_FULL_COMMIT_SHA

      - name: Verify release artifact
        env:
          IMAGE_DIGEST: ${{ needs.build.outputs.image_digest }}
        run: ./scripts/verify-artifact.sh "$IMAGE_DIGEST"

      - name: Apply additive migration
        run: ./scripts/migrate.sh production expand

      - name: Deploy canary
        env:
          IMAGE_DIGEST: ${{ needs.build.outputs.image_digest }}
        run: ./scripts/deploy-canary.sh production "$IMAGE_DIGEST"

      - name: Verify canary health
        run: ./scripts/verify-canary.sh production

      - name: Complete rollout
        env:
          IMAGE_DIGEST: ${{ needs.build.outputs.image_digest }}
        run: ./scripts/promote-release.sh production "$IMAGE_DIGEST"

      - name: Record release
        run: ./scripts/record-release.sh production
~~~

### 12.1. Các điểm cần điều chỉnh trước production

- Thay VERIFIED_FULL_COMMIT_SHA bằng SHA đầy đủ đã xác minh cho từng action.
- Cấu hình staging/production Environment và required reviewers.
- Xác minh build action trả digest và output được truyền chính xác.
- Cấp quyền registry và deployment theo từng job/environment.
- Dùng OIDC hoặc short-lived credential nếu nền tảng hỗ trợ.
- Xác minh script migration kiểm tra target, version, lock và preflight.
- Thêm timeout, retry policy và health metric threshold.
- Đảm bảo workflow không chạy đồng thời hai migration trên cùng database.
- Ghi release record sau khi rollout thực sự hoàn tất.
- Thêm failure handler/runbook để dừng traffic hoặc roll-forward.

Trong ví dụ, concurrency giới hạn các workflow production cùng group trong GitHub Actions. Nó không thay thế lock của migration tool hoặc database vì các pipeline khác có thể không dùng cùng concurrency group.

### 12.2. Tách destructive migration

Không thêm contract vào cùng job trên. Sau khi phiên bản mới chạy ổn định và mọi consumer đã ngừng dùng schema cũ, tạo change riêng có review:

~~~bash
./scripts/migrate.sh production contract
~~~

Job này cần compatibility evidence và approval phù hợp. Có thể đợi một hoặc nhiều release cycle tùy mức độ rủi ro.

## 13. Liên kết quy trình vào Software Catalog và TechDocs

### 13.1. Component metadata

Một Component nên liên kết tới các tài nguyên vận hành:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  title: Payments API
  description: Payment processing service
  annotations:
    github.com/project-slug: acme/payments-api
  links:
    - url: https://ci.example.internal/payments-api
      title: Release pipeline
    - url: https://grafana.example.internal/d/payments-api
      title: Production dashboard
    - url: https://docs.example.internal/runbooks/payments-api
      title: Rollback runbook
    - url: https://db.example.internal/migrations/payments
      title: Migration history
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  dependsOn:
    - resource:default/payments-db
~~~

Catalog link giúp người dùng truy cập evidence. Không hardcode trạng thái production approved trong entity descriptor vì trạng thái đó sẽ stale sau lần deploy tiếp theo.

### 13.2. TechDocs runbook

Mỗi service quan trọng nên có tài liệu:

- Release prerequisites.
- Migration inventory và dependency.
- Compatibility matrix.
- Preflight queries.
- Approval owners.
- Rollout strategy.
- Health dashboard và alert.
- Rollback application/traffic.
- Database recovery/roll-forward.
- Contact và escalation.

Tài liệu cần có owner và lịch review. Runbook không được chỉ tồn tại trong máy cá nhân hoặc một link không có quyền truy cập.

### 13.3. Scaffolder release request

Template có thể tạo release request với các thông tin:

- Component entity reference.
- Image digest.
- Migration version.
- Environment.
- Change ticket.
- Test evidence.
- Rollback runbook.
- Người chịu trách nhiệm.

Backend action nên dispatch workflow đã được allowlist và trả về URL run. Production approval vẫn được thực hiện bởi CI/CD environment policy hoặc change system. Không để form của Scaffolder tự quyết định rằng người dùng đủ quyền deploy.

## 14. Approval checklist cho người phê duyệt

Trước khi approve production:

| Nhóm | Câu hỏi |
| --- | --- |
| Ownership | Service owner, database owner và on-call đã xác nhận chưa? |
| Artifact | Image digest có đúng artifact đã test và scan không? |
| Tests | Unit, integration, migration và staging smoke tests đã pass chưa? |
| Migration | Expand/contract strategy và compatibility matrix đã rõ chưa? |
| Data | Backfill có checkpoint, validation và giới hạn tải không? |
| Database | Backup/PITR, lock behavior và replication lag đã kiểm tra chưa? |
| Rollout | Canary/blue-green strategy và metric thresholds đã định nghĩa chưa? |
| Rollback | App/traffic rollback và roll-forward plan có thể thực hiện không? |
| Security | Scan, SBOM, signature và provenance đạt policy chưa? |
| Change | Maintenance window, change record và thông báo đã sẵn sàng chưa? |
| Evidence | Runbook, dashboard, migration report và release notes có link không? |

Approval cần được ghi nhận cùng danh tính approver và timestamp. Không dùng một comment trong chat không có audit trail làm bằng chứng duy nhất cho production approval.

## 15. Kiểm thử release workflow

Không nên chờ tới lần production release đầu tiên mới phát hiện pipeline sai thứ tự.

### 15.1. Test migration

- Chạy migration trên database tạm hoặc snapshot staging.
- Kiểm tra migration history và checksum.
- Chạy lại pipeline để xác minh behavior khi migration đã tồn tại.
- Mô phỏng migration thất bại giữa chừng.
- Kiểm tra lock timeout và retry.
- Xác minh application cũ vẫn hoạt động sau Expand.
- Xác minh application mới hoạt động sau Backfill.
- Xác minh Contract chỉ chạy khi điều kiện hoàn tất.

### 15.2. Test approval gate

- Người không có quyền không thể approve.
- Required reviewer được áp dụng đúng.
- Job không chạy trước approval.
- Approval bị từ chối thì deployment không bắt đầu.
- Approval hết hiệu lực hoặc workflow bị cancel được xử lý rõ.
- Bypass có audit record.
- Environment secrets chỉ được cấp sau gate.

### 15.3. Test rollback

- Canary health thất bại thì rollout dừng.
- Traffic quay về stable revision.
- Image digest cũ vẫn có thể deploy.
- Feature flag kill switch hoạt động.
- Schema vẫn tương thích với application cũ.
- Nếu dữ liệu không thể đảo ngược, roll-forward runbook đã được diễn tập.
- Incident và release record phản ánh đúng trạng thái.

### 15.4. Test pipeline bằng môi trường an toàn

Dùng staging environment, database riêng và credential có phạm vi giới hạn. Không dùng production database để thử migration failure hoặc rollback script.

Có thể dùng ephemeral database cho mỗi Pull Request nếu thời gian và chi phí cho phép. Với migration có ảnh hưởng tới dữ liệu lớn, cần thêm rehearsal trên snapshot có kích thước gần production.

## 16. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| App mới lỗi ngay sau deploy | Migration chưa chạy hoặc chạy sai target | Kiểm tra migration job, database URL và schema version |
| App cũ lỗi sau Expand | Migration additive nhưng constraint/default không tương thích | Kiểm tra compatibility matrix và sửa migration |
| Migration chạy hai lần | Nhiều pipeline hoặc replica cùng thực thi | Dùng migration lock và một migration job duy nhất |
| Migration treo | Lock contention, index build hoặc transaction dài | Kiểm tra database lock/replication lag và timeout |
| Backfill làm database quá tải | Batch quá lớn hoặc không throttling | Giảm batch, thêm checkpoint và rate limit |
| Approval đã được duyệt nhưng job không chạy | Environment rule khác hoặc runner/queue lỗi | Kiểm tra deployment protection và workflow status |
| Người không đúng role approve được | Reviewer policy quá rộng hoặc admin bypass | Thu hẹp reviewer, audit bypass và kiểm tra branch protection |
| Canary không có traffic | Service routing hoặc selector sai | Kiểm tra service/ingress và rollout controller |
| Canary pass nhưng business metric giảm | Chỉ theo dõi infrastructure metrics | Bổ sung payment success rate và metric nghiệp vụ |
| Rollback app thất bại | Schema đã bị contract hoặc data format mới | Giữ schema tương thích; dùng roll-forward nếu cần |
| Restore backup ảnh hưởng service khác | Database dùng chung | Xác định blast radius và phương án logical/point-in-time recovery |
| Image rollback không tái lập | Dùng tag mutable | Lưu và deploy image digest |
| Catalog vẫn hiển thị release cũ | Trạng thái bị hardcode hoặc integration không refresh | Lấy status từ CI/CD API và hiển thị timestamp/stale |
| Scaffolder trigger release không đúng service | Sai entity reference hoặc mapping repository | Validate owner/repository và allowlist workflow |
| Contract migration chạy quá sớm | Chưa kiểm tra consumer/old instances | Hoãn contract, kiểm tra usage và compatibility evidence |
| Không biết ai đã approve | Approval không có audit trail | Bật environment audit/deployment history và ghi approver |

## 17. Bài tập thực hành cho DEVOPS_BACKSTAGE

Platform Engineering chuẩn bị release payments-api có thay đổi database column status sang payment_status. Service có billing-worker và reporting-service cùng đọc dữ liệu.

Hãy xây dựng quy trình staging:

1. Viết compatibility matrix cho application cũ, application chuyển tiếp và application mới.
2. Tạo migration Expand để thêm payment_status.
3. Cập nhật application dual-write hai column.
4. Tạo backfill theo batch có checkpoint.
5. Kiểm tra dữ liệu và metric sau backfill.
6. Deploy phiên bản đọc payment_status ở staging.
7. Xác minh billing-worker và reporting-service vẫn hoạt động.
8. Tạo production approval checklist với service owner và database owner.
9. Cấu hình GitHub Environment hoặc GitLab protected environment.
10. Tạo migration job riêng với identity chỉ có quyền cần thiết.
11. Deploy canary và theo dõi error rate, latency cùng payment success rate.
12. Mô phỏng canary failure và dừng rollout.
13. Rollback application/traffic trong khi giữ schema Expand.
14. Nếu dữ liệu đã được ghi theo format mới, viết roll-forward plan.
15. Cập nhật Catalog entity với pipeline, migration history, dashboard và rollback runbook.
16. Tạo TechDocs runbook cho release và recovery.
17. Chỉ tạo Contract migration sau khi xác minh không còn consumer dùng column cũ.
18. Diễn tập backup/PITR hoặc compensating recovery trên staging.

**Gợi ý đối chiếu:**

- Expand trước, deploy code tương thích, backfill, switch read rồi mới contract.
- Production approval cần bằng chứng về artifact, migration, tests và rollback.
- GitHub Environment YAML chỉ gắn job vào environment; required reviewers phải cấu hình trong repository settings.
- Backstage liên kết và hiển thị release evidence; CI/CD và deployment controller thực thi gate.
- Application rollback không đồng nghĩa database rollback.
- Giữ schema additive khi rollback code về phiên bản cũ.
- Dùng roll-forward khi migration đã thay đổi dữ liệu không thể đảo ngược.
- Contract migration là một change riêng sau compatibility window.

## 18. Checklist production

### Migration

- [ ] Có migration owner và schema owner.
- [ ] Migration được phân loại additive/destructive/data/infrastructure.
- [ ] Compatibility matrix được review.
- [ ] Expand-contract được áp dụng khi cần.
- [ ] Backfill có batch, checkpoint và validation.
- [ ] Migration idempotent hoặc có version/lock rõ.
- [ ] Không có nhiều pipeline chạy DDL đồng thời.
- [ ] Lock, runtime, replication lag và database load đã được đo.
- [ ] Backup/PITR và restore rehearsal đã được xác minh.
- [ ] Contract migration được tách khỏi release chuyển đổi ban đầu.

### Production approval

- [ ] Có service owner, database owner và approver.
- [ ] Approval gate được thực thi bởi CI/CD platform.
- [ ] Required reviewer và separation of duties đã cấu hình.
- [ ] Approval gắn với image digest và release ID cụ thể.
- [ ] Test, scan, SBOM và provenance có bằng chứng.
- [ ] Migration plan, maintenance window và change record rõ.
- [ ] Rollback/roll-forward runbook đã review.
- [ ] Manual bypass có audit trail.

### Deployment và recovery

- [ ] Staging verification hoàn tất.
- [ ] Canary/blue-green và health thresholds được định nghĩa.
- [ ] Có business metrics ngoài infrastructure metrics.
- [ ] Có điều kiện dừng rollout và người chịu trách nhiệm.
- [ ] Image digest cũ có thể deploy lại.
- [ ] Feature flag kill switch đã được kiểm tra.
- [ ] Application rollback tương thích schema hiện tại.
- [ ] Database rollback chỉ chạy khi an toàn.
- [ ] Có roll-forward/compensating plan cho thay đổi không đảo ngược.
- [ ] Recovery rehearsal và incident escalation được ghi lại.

### Backstage integration

- [ ] Catalog entity có owner và dependency chính xác.
- [ ] Component có link tới pipeline, dashboard, migration và runbook.
- [ ] Release status lấy từ hệ thống nguồn và có timestamp.
- [ ] Trạng thái stale/unknown được thể hiện rõ.
- [ ] Scaffolder chỉ trigger workflow được allowlist.
- [ ] Backend permission kiểm soát hành động production.
- [ ] Secret không nằm trong template input/output hoặc Catalog metadata.
- [ ] Approval, deployment và rollback có audit evidence.

## 19. Ghi nhớ

- Release an toàn cần phối hợp migration, approval, rollout và recovery.
- Backstage cung cấp ownership, portal và workflow entry point; CI/CD và deployment platform thực thi production policy.
- Expand-contract giữ schema tương thích qua nhiều phiên bản application.
- Backfill cần batch, checkpoint, validation và kiểm soát tải.
- Migration destructive nên được tách thành change riêng sau compatibility window.
- Migration job nên chạy riêng, có identity và database lock phù hợp.
- Production approval cần gắn với release ID, image digest, evidence và approver.
- GitHub/GitLab environment protection phải được cấu hình ở CI/CD platform.
- Canary/blue-green giới hạn blast radius và cần health/business metrics.
- Rollback application hoặc traffic không tự khôi phục database.
- Với dữ liệu không thể đảo ngược, roll-forward có thể an toàn hơn down migration.
- Backup chỉ đáng tin khi restore đã được diễn tập.
- Catalog và TechDocs giúp gắn release evidence, owner và runbook với từng Component.

## Tài liệu tham khảo

1. [Backstage — CI/CD Integrations](https://backstage.io/docs/integrations/cicd/) — tích hợp công cụ CI/CD và liên kết trạng thái build/deployment với developer portal.
2. [Backstage — Software Catalog](https://backstage.io/docs/features/software-catalog/descriptor-format/) — Component metadata, owner, links và dependency.
3. [Backstage — Software Templates](https://backstage.io/docs/features/software-templates/) — Scaffolder workflow và tích hợp automation.
4. [Backstage — TechDocs](https://backstage.io/docs/features/techdocs/) — xây dựng và hiển thị tài liệu vận hành cho service.
5. [GitHub — Managing Environments for Deployment](https://docs.github.com/en/actions/deployment/targeting-different-environments/managing-environments-for-deployment) — required reviewers, protection rules và environment secrets.
6. [GitHub — Reviewing Deployments](https://docs.github.com/en/actions/managing-workflow-runs/reviewing-deployments) — phê duyệt hoặc từ chối deployment đang chờ.
7. [GitHub — Concurrency](https://docs.github.com/en/actions/using-jobs/using-concurrency) — giới hạn workflow/job chạy đồng thời.
8. [GitLab — Deployment Approvals](https://docs.gitlab.com/ci/environments/deployment_approvals/) — approval rules cho protected environments.
9. [GitLab — Protected Environments](https://docs.gitlab.com/ci/environments/protected_environments/) — giới hạn quyền deploy vào environment.
10. [Flyway — Versioned Migrations](https://documentation.red-gate.com/flyway/flyway-concepts/migrations/versioned-migrations) — quản lý migration theo version.
11. [Liquibase — Changesets](https://docs.liquibase.com/concepts/basic/databasechangelog.html) — change log, changeset và lịch sử migration.
12. [Martin Fowler — Parallel Change](https://martinfowler.com/bliki/ParallelChange.html) — kỹ thuật thay đổi schema/API qua giai đoạn tương thích.
13. [Argo Rollouts — BlueGreen](https://argo-rollouts.readthedocs.io/en/stable/features/bluegreen/) — blue-green deployment và traffic switching.
14. [Argo Rollouts — Canary](https://argo-rollouts.readthedocs.io/en/stable/features/canary/) — canary steps, analysis và promotion.
15. [Google SRE — Release Engineering](https://sre.google/sre-book/release-engineering/) — release automation, reproducibility và kiểm soát phát hành.
16. [Google SRE — Reliable Product Launches](https://sre.google/sre-book/reliable-product-launches/) — launch coordination, monitoring và rollback planning.

