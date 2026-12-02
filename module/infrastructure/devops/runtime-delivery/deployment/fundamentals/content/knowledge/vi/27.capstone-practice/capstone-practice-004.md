# Xây dựng quy trình có kiểm tra trước, áp dụng và xác minh sau

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, một quy trình triển khai đáng tin cậy phải chứng minh được ba điều: hệ thống đã sẵn sàng trước khi thay đổi, thay đổi được áp dụng đúng kế hoạch đã chấp thuận và dịch vụ thực sự hoạt động sau khi rollout. Việc một lệnh deploy trả về thành công hoặc controller báo đã cập nhật resource chưa đủ để kết luận release hoàn tất.

Capstone này mô phỏng một nhóm triển khai phiên bản mới của **Checkout API** lên Kubernetes. Nhóm phải kiểm tra artifact và cấu hình, đánh giá migration dữ liệu, tạo execution plan, xin approval, áp dụng thay đổi theo canary, xác minh DNS/TLS/routing và business flow, rồi ghi lại bằng chứng. Nếu một health gate không đạt, nhóm phải dừng đúng chỗ và chọn hành động phục hồi phù hợp.

Bài thực hành kết nối các chủ đề của module: artifact bất biến, cấu hình và secret, môi trường đích, predeployment checks, rollout, database migration, feature flag, CI/CD, GitOps, health checks, observability, rollback/roll-forward, incident response và governance.

Sau bài học này, người học có thể:

- Chuyển yêu cầu release thành kế hoạch có phạm vi, owner, tiêu chí và bằng chứng.
- Kiểm tra artifact digest, provenance, cấu hình, secret reference và môi trường đích.
- Xác minh migration tương thích với phiên bản cũ và mới.
- Tạo plan/diff trước khi áp dụng và gắn approval với đúng release identity.
- Thực hiện rollout có giới hạn blast radius và health gate.
- Kiểm thử đường truy cập thực từ client đến backend.
- Quyết định continue, pause, rollback hoặc roll-forward theo dữ liệu quan sát.
- Hoàn thiện release record có thể truy vết và kiểm toán.

## 1. Tình huống capstone và mục tiêu

Checkout API phiên bản 4.2.0 bổ sung phương thức thanh toán mới, cải thiện kiểm tra trạng thái đơn hàng và thêm trường payment_reference vào bảng orders. Dịch vụ chạy trên Kubernetes, dùng PostgreSQL, message queue và một nhà cung cấp thanh toán bên ngoài.

Nhóm cần phát hành thay đổi theo canary để giới hạn tác động. Phiên bản cũ vẫn phải hoạt động trong giai đoạn chuyển tiếp. CI tạo image; CD pipeline xác minh release và cập nhật desired state; GitOps controller reconcile workload; IaC sở hữu cluster và tài nguyên cloud. Service owner chịu trách nhiệm kết quả dịch vụ, approver chấp thuận production release và on-call theo dõi rollout.

Mục tiêu release:

- Triển khai đúng image digest đã qua test và scan.
- Cấu hình production được xác minh và secret chỉ được tham chiếu từ secret manager.
- Migration mở rộng schema theo hướng tương thích.
- Canary bắt đầu ở phạm vi nhỏ, chỉ tăng khi health gate đạt.
- Request đi qua DNS, TLS, gateway và backend đúng phiên bản.
- Business flow thanh toán hoạt động và không tạo giao dịch trùng.
- Có kế hoạch dừng và phục hồi nếu bất kỳ gate nào thất bại.

Phạm vi bài thực hành là một release có kiểm soát. Các giá trị như tỷ lệ canary, ngưỡng metric và thời gian chờ dưới đây là ví dụ; nhóm phải điều chỉnh theo SLO, traffic, năng lực và policy thực tế.

## 2. Kiến trúc và ranh giới trách nhiệm

Kiến trúc minh họa:

~~~mermaid
flowchart TD
    A["Application repository"] --> B["CI: test, scan, build"]
    B --> C["Artifact registry: immutable image digest"]
    C --> D["CD: validate release and create config change"]
    D --> E["Protected config repository / approval"]
    E --> F["GitOps controller"]
    F --> G["Kubernetes Deployment / Service / Gateway"]
    G --> H["Checkout API V4.2.0"]
    H --> I["PostgreSQL"]
    H --> J["Payment provider"]
    H --> K["Message queue"]
    L["IaC pipeline"] --> M["Network / cluster / IAM / database"]
    M --> F
    N["Synthetic probe and observability"] --> G
    N --> H
~~~

Phân công ownership:

| Thành phần | Owner | Trách nhiệm |
|---|---|---|
| Source code và test | Checkout team | Thay đổi code, contract và test |
| Artifact | CI/release pipeline | Build, scan, digest, provenance |
| Environment config | Checkout service owner | Desired state theo môi trường |
| Kubernetes workload | GitOps controller | Reconcile Deployment, Service và route |
| Cluster/network/IAM | Platform/IaC owner | Cấp phát và vận hành nền tảng |
| Database schema/data | Data owner và Checkout team | Migration, integrity và recovery |
| Production approval | Release approver | Chấp thuận plan và bằng chứng |
| Rollout monitoring | Primary on-call | Theo dõi, pause và escalation |
| Incident coordination | Incident commander khi cần | Điều phối nhiều nhóm và timeline |

Mỗi resource cần có một owner điều khiển desired state. CI không được tùy tiện cập nhật trực tiếp resource mà GitOps đang quản lý. Pipeline thay đổi cấu hình đã được phê duyệt trong Git; GitOps controller thực hiện reconcile trong cluster.

## 3. Đầu vào và đầu ra cần chuẩn bị

Trước khi bắt đầu, xác định đầu vào và kết quả mong đợi của workflow.

| Đầu vào | Ví dụ | Cách xác minh |
|---|---|---|
| Service | checkout-api | Khớp service catalog |
| Environment | production | Account, cluster, namespace và region đúng |
| Release ID | checkout-4.2.0-2026-12-02 | Duy nhất, có thể truy vết |
| Artifact digest | sha256:... | Registry metadata và provenance |
| Config revision | Commit ID của environment config | Protected branch và review |
| Migration ID | 20261202_add_payment_reference | Migration history và compatibility review |
| Feature flag | checkout.new-payment | Default, targeting, owner và expiry |
| Rollout plan | 5% → 20% → 50% → 100% | Canary policy và health gates |
| Approver | Production release approver | Quyền và approval record |
| On-call | Primary/secondary rotation | Coverage trong change window |

Đầu ra của workflow phải gồm:

- Release record gắn với artifact digest và config revision.
- Preflight report và execution plan.
- Approval event và người chấp thuận.
- Migration result và data validation.
- Rollout status theo revision.
- Synthetic test, health gate và business verification.
- Recovery decision nếu có.
- Audit trail và kết quả cuối cùng.

Nếu thiếu một đầu vào bắt buộc, workflow phải dừng trước khi thay đổi production.

## 4. Xác định release contract và tiêu chí thành công

Release contract mô tả chính xác điều gì sẽ được thay đổi và cách xác nhận thành công. Nó giúp implementer, approver và on-call cùng hiểu một kế hoạch.

Một release contract tối thiểu:

~~~yaml
release:
  id: checkout-4.2.0-2026-12-02
  service: checkout-api
  environment: production
  artifact:
    image: registry.example/checkout-api
    digest: sha256:REPLACE_WITH_VERIFIED_DIGEST
  config:
    repository: environment-config
    revision: REPLACE_WITH_REVIEWED_COMMIT
  migration:
    id: 20261202_add_payment_reference
    strategy: expand
  rollout:
    strategy: canary
    stages:
      - traffic: 5
        observation_minutes: 10
      - traffic: 20
        observation_minutes: 15
      - traffic: 50
        observation_minutes: 20
      - traffic: 100
        observation_minutes: 30
  verification:
    readiness_required: true
    synthetic_checkout_required: true
    business_success_metric: checkout_success_rate
~~~

Đây là cấu trúc minh họa, không phải schema chuẩn của một công cụ cụ thể. Digest và commit phải được thay bằng giá trị thực đã xác minh; không dùng tag mutable làm định danh duy nhất cho artifact.

Tiêu chí thành công nên đo được. Ví dụ:

- Không có lỗi startup hoặc readiness của revision mới.
- Error rate không vượt ngưỡng release policy.
- p95 latency không suy giảm vượt giới hạn đã định.
- Tỷ lệ checkout thành công không thấp hơn baseline ngoài biên chấp nhận.
- Payment provider error và timeout không tăng bất thường.
- Queue lag, database connection và replication lag nằm trong giới hạn.
- Synthetic transaction đi qua public route và hoàn tất đúng nghiệp vụ.

Không chọn ngưỡng chỉ vì chúng xuất hiện trong ví dụ. Dùng baseline lịch sử, SLO và đặc tính traffic của dịch vụ.

## 5. Bước 1 — Xác minh artifact và provenance

Artifact phải là đúng gói đã được kiểm tra. Build lại ở production stage có thể tạo binary khác với gói đã qua test.

Preflight artifact:

1. Xác minh image tồn tại trong registry.
2. Lấy digest bất biến, không chỉ đọc tag.
3. Đối chiếu digest với release record.
4. Xác minh chữ ký hoặc provenance theo policy.
5. Kiểm tra scan result và exception đã được phê duyệt.
6. Xác minh artifact được build từ commit dự kiến.
7. Kiểm tra kiến trúc image, base image và runtime compatibility.
8. Bảo đảm deploy identity chỉ có quyền đọc artifact cần thiết.

Ví dụ truy vấn registry hoặc công cụ xác minh phụ thuộc nền tảng. Kết quả cần lưu lại digest, signer/provenance reference, thời điểm kiểm tra và trạng thái policy.

Nếu digest không khớp hoặc provenance không xác định được, dừng release. Không sửa bằng cách đổi sang một tag gần giống mà không chạy lại kiểm tra.

## 6. Bước 2 — Xác minh cấu hình, secret và môi trường đích

Cấu hình cần đúng môi trường và tương thích với artifact. Một image tốt vẫn có thể lỗi nếu endpoint, port, feature flag, resource limit hoặc secret reference sai.

Kiểm tra:

- Service, cluster, namespace, region và account đúng.
- Config revision là commit đã review.
- Endpoint của database, queue và payment provider đúng production.
- Secret reference tồn tại và identity có quyền đọc đúng secret path.
- Không có secret plaintext trong repository, manifest hoặc log.
- Resource requests/limits và replica count phù hợp capacity.
- Probe path, port và timeout phù hợp startup behavior.
- Feature flag có default và targeting rõ ràng.
- Config key bắt buộc có giá trị; không dùng fallback vô tình.
- Network policy, DNS và certificate reference phù hợp.

Nên validate cấu hình trước khi merge và kiểm tra lại các điều kiện runtime ngay trước apply. Secret không nên được in ra để xác minh; chỉ kiểm tra reference, version ID và khả năng truy cập bằng identity được cấp.

## 7. Bước 3 — Preflight môi trường và dependency

Preflight xác minh môi trường có đủ điều kiện nhận thay đổi. Nó cần đọc trạng thái hiện tại mà không tạo side effect.

| Nhóm kiểm tra | Câu hỏi | Bằng chứng |
|---|---|---|
| Cluster | API server và node pool khỏe không? | Cluster health, node capacity |
| Workload | Deployment hiện tại ổn định không? | Replica availability và rollout status |
| Capacity | Có đủ surge capacity không? | CPU, memory, quota và autoscaler |
| Database | Connection, storage và migration readiness đạt không? | DB health, lock/lag và backup status |
| Queue | Consumer và lag hiện tại ổn định không? | Queue depth, consumer health |
| Network | DNS, gateway và target health đạt không? | Resolver result, listener và backend health |
| Security | Identity và policy hợp lệ không? | RBAC, OIDC claims, scan result |
| Change governance | Owner, approver và on-call đã sẵn sàng chưa? | Approval route và coverage |

Một preflight thất bại phải trả về lý do có thể hành động. Ví dụ “capacity insufficient” cần chỉ rõ node pool hoặc quota nào không đáp ứng; “dependency unhealthy” cần nêu dependency và tín hiệu tương ứng.

Không tiếp tục chỉ vì một check bị bỏ qua hoặc không có dữ liệu. Phân biệt PASS, FAIL và UNKNOWN; với điều kiện bắt buộc, UNKNOWN phải chặn apply cho đến khi được xác minh.

## 8. Bước 4 — Kiểm tra migration và tương thích dữ liệu

V4.2.0 cần thêm cột payment_reference. Migration phải theo hướng expand để phiên bản cũ tiếp tục hoạt động trong rolling deployment.

Ví dụ DDL minh họa:

~~~sql
ALTER TABLE orders
ADD COLUMN payment_reference VARCHAR(128);
~~~

Trước khi chạy cần đánh giá database engine, lock behavior, kích thước bảng và tác động workload. Nếu cần index hoặc constraint, chọn cách thực hiện phù hợp với database và dữ liệu hiện có.

Compatibility gate cần xác nhận:

- V1 vẫn đọc/ghi được schema sau expand.
- V2 hoạt động khi cột mới chưa được backfill.
- Worker cũ và mới xử lý được event trong thời gian overlap.
- Không có enum hoặc semantic change mà V1 không hiểu.
- Backfill có batch, checkpoint, retry và điều kiện tránh ghi đè dữ liệu mới.
- Có validation cho record thiếu hoặc sai định dạng.
- Rollback target đã được thử trên schema hiện tại.

Nếu migration có thể phá vỡ phiên bản cũ, dừng trước rollout và tách thành các release tương thích. Không chạy contract migration trong cùng bước với expand khi V1 vẫn còn hoạt động.

## 9. Bước 5 — Tạo execution plan và review diff

Plan cần cho approver biết chính xác những gì sẽ thay đổi. Không chỉ ghi “deploy version 4.2.0”.

Plan nên hiển thị:

- Resource sẽ tạo, cập nhật hoặc xóa.
- Image digest và config revision.
- Replica count, resource request và rollout strategy.
- Route/traffic weight thay đổi.
- Migration sẽ chạy và tác động dữ liệu.
- Feature flag sẽ giữ hoặc thay đổi trạng thái.
- Secret reference hoặc identity permission thay đổi.
- Thời gian dự kiến và blast radius.
- Health gate và điều kiện dừng.
- Recovery action và giới hạn rollback.

Với IaC, dùng plan/diff của công cụ tương ứng và kiểm tra resource destruction/replacement. Với Kubernetes/GitOps, render manifest và xem diff desired state. Không apply khi diff có resource ngoài phạm vi hoặc xóa dữ liệu chưa được giải thích.

Plan là snapshot của dự định. Nếu config revision hoặc artifact digest thay đổi sau review, cần tạo plan mới và chạy lại approval theo policy.

## 10. Bước 6 — Approval gắn với release identity

Approver cần xem release contract, artifact digest, test/scan evidence, migration plan, diff, capacity, health gates và recovery plan.

Approval record tối thiểu:

- Người yêu cầu và thời điểm.
- Service, environment và release ID.
- Artifact digest và config revision.
- Migration ID và kết quả compatibility review.
- Phạm vi rollout và blast radius.
- Test, scan và preflight result.
- Approver và policy áp dụng.
- Quyết định approve/reject cùng lý do.
- Thời điểm approval hết hiệu lực nếu có.

Nếu digest, config revision, migration hoặc phạm vi thay đổi sau approval, kiểm tra lại tính hợp lệ của approval. Không tái sử dụng một approval cũ cho một execution plan khác.

Separation of duties có thể yêu cầu người tạo release và người duyệt production là hai principal khác nhau. Pipeline cần xác minh approval trước khi lấy production credential hoặc áp dụng thay đổi.

## 11. Bước 7 — Áp dụng thay đổi theo thứ tự an toàn

Một thứ tự tham khảo:

1. Xác minh release lock để tránh hai deployment cạnh tranh.
2. Chạy expand migration đã được duyệt.
3. Xác minh schema và database health.
4. Cập nhật desired state với image digest mới.
5. Chờ controller reconcile và Pod mới Ready.
6. Chạy smoke test nội bộ.
7. Bật canary traffic theo giai đoạn.
8. Đánh giá health gate trước mỗi lần tăng traffic.
9. Mở rộng đến 100% khi tất cả gate đạt.
10. Giữ phiên bản cũ trong khoảng quan sát theo policy.
11. Ghi release completion và lên lịch contract migration ở release riêng nếu cần.

Nếu dùng GitOps, pipeline cập nhật config repository qua PR/merge. GitOps controller pull desired state và reconcile. Tránh dùng kubectl set image đồng thời với GitOps ownership vì controller có thể ghi đè thay đổi thủ công.

## 12. Bước 8 — Theo dõi rollout và quyết định continue/pause

Trong canary, theo dõi riêng revision mới và baseline.

| Tín hiệu | Continue khi | Pause/stop khi |
|---|---|---|
| Readiness | Pod mới Ready ổn định | Pod Pending/NotReady hoặc restart |
| Error rate | Trong ngưỡng release gate | Tăng vượt ngưỡng hoặc lỗi tập trung ở V2 |
| Latency | p95/p99 trong biên cho phép | Tail latency tăng kéo dài |
| Business metric | Checkout success ổn định | Payment/checkout failure tăng |
| Dependency | DB, queue, provider ổn định | Timeout, lag hoặc saturation tăng |
| Resource | CPU/memory có headroom | OOM, throttling hoặc capacity cạn |
| Traffic | Đến đúng revision theo plan | Route lệch, sticky session hoặc backend lỗi |

Khi gate không đạt:

- Pause rollout để ngăn mở rộng blast radius.
- Giữ capacity của phiên bản khỏe.
- Chụp trạng thái và telemetry trước khi thay đổi.
- Xác định lỗi nằm ở artifact, config, dependency hay traffic routing.
- Chọn fix, rollback hoặc roll-forward theo compatibility.
- Không tăng traffic chỉ vì Pod đã Ready nếu business metric chưa đạt.

## 13. Bước 9 — Xác minh đường truy cập thực

Sau khi rollout, kiểm tra từ các vantage point đại diện. Request cần đi qua hostname và network path mà client thật sử dụng.

Các lớp cần xác minh:

1. DNS A/AAAA và resolver trả đúng endpoint.
2. TCP listener và firewall cho phép kết nối.
3. TLS handshake, certificate SAN/chain, SNI và expiry hợp lệ.
4. CDN/WAF/load balancer chuyển tiếp đến origin đúng.
5. Gateway route theo host/path/method đúng.
6. Service/EndpointSlice có backend Ready.
7. Service mesh mTLS và policy cho phép đúng workload.
8. Backend version đúng với release.
9. Synthetic transaction hoàn tất đúng nghiệp vụ.

Ví dụ kiểm tra HTTPS:

~~~bash
curl -v --connect-timeout 5 --max-time 15 https://api.example.com/health/ready
~~~

Kiểm tra certificate và hostname:

~~~bash
openssl s_client -connect api.example.com:443 -servername api.example.com -verify_return_error -verify_hostname api.example.com
~~~

Không bỏ qua certificate verification để probe pass. Test từ trong cluster không thay thế test public hoặc VPN nếu đó là đường truy cập người dùng thực.

## 14. Bước 10 — Xác minh business flow và side effect

Health endpoint chỉ xác nhận một phần khả năng phục vụ. Với Checkout API, cần synthetic hoặc acceptance test có dữ liệu và danh tính test an toàn.

Ví dụ luồng:

1. Tạo checkout session thử nghiệm.
2. Yêu cầu payment intent bằng test provider hoặc sandbox được phê duyệt.
3. Xác minh idempotency key ngăn tạo giao dịch trùng khi retry.
4. Nhận callback/webhook test và xác minh chữ ký.
5. Kiểm tra trạng thái order và payment reference.
6. Xác minh event được publish đúng schema.
7. Kiểm tra consumer xử lý message và không tăng dead-letter queue.
8. Đối chiếu dữ liệu lưu trữ với kết quả nghiệp vụ.
9. Xóa hoặc đánh dấu dữ liệu thử nghiệm theo policy.

Không dùng thẻ thật hoặc tạo giao dịch tài chính thật trong synthetic test trừ khi có quy trình được phê duyệt. Test phải tránh side effect không thể đảo ngược.

## 15. Bước 11 — Xử lý lỗi và chọn recovery path

Khi release thất bại, phân loại lỗi trước khi chọn hành động.

| Lỗi | Hướng xử lý |
|---|---|
| Artifact không đúng hoặc scan không đạt | Dừng trước apply, build/approve lại artifact |
| Config sai nhưng code tương thích | Sửa config qua source of truth và chạy lại gate |
| Pod mới không Ready do resource/probe | Pause, điều tra startup/capacity và sửa cấu hình |
| Route/TLS sai | Khắc phục ở DNS, listener, certificate hoặc gateway owner |
| V2 lỗi nhưng V1 tương thích schema/data hiện tại | Rollback workload về digest cũ sau compatibility check |
| V2 đã ghi dữ liệu V1 không hiểu | Roll-forward hoặc compatibility release |
| Migration thất bại một phần | Kiểm tra migration state và dữ liệu trước khi retry |
| Dependency ngoài lỗi | Mitigate dependency; rollback app chỉ khi giảm được tác động |

Rollback image không đảo ngược migration, payment, webhook hoặc message đã phát. Nếu schema đã thay đổi hoặc dữ liệu mới không tương thích, cần roll-forward hoặc adapter. Restore/PITR chỉ được dùng sau khi đánh giá mất giao dịch và external side effect.

Recovery cần có owner, thời điểm, bằng chứng và health gate sau khi thực hiện. Không kết thúc incident chỉ vì deployment controller báo rollout complete.

## 16. Bước 12 — Lưu release evidence và audit trail

Release record phải đủ để người khác tái dựng điều gì đã được triển khai và tại sao quyết định đó được chấp thuận.

Một cấu trúc evidence minh họa:

~~~yaml
release_record:
  release_id: checkout-4.2.0-2026-12-02
  service: checkout-api
  environment: production
  artifact_digest: sha256:REPLACE_WITH_VERIFIED_DIGEST
  source_commit: REPLACE_WITH_COMMIT
  config_revision: REPLACE_WITH_CONFIG_COMMIT
  migration_id: 20261202_add_payment_reference
  preflight: PASS
  plan_review: PASS
  approval:
    decision: APPROVED
    approver: production-release-approver
  rollout:
    strategy: canary
    final_traffic: 100
    result: SUCCEEDED
  verification:
    readiness: PASS
    synthetic_access: PASS
    business_flow: PASS
    slo_gate: PASS
  recovery_action: NONE
~~~

Đây là ví dụ về dữ liệu cần lưu, không phải schema bắt buộc. Audit không được chứa token, secret, private key hoặc dữ liệu cá nhân không cần thiết.

Lưu kèm link đến dashboard, log query, test report, migration result, approval event và incident record nếu có. Ghi thời gian theo chuẩn thống nhất và xác định owner của từng evidence.

## 17. Tự động hóa workflow có precondition và trạng thái

Một workflow nên biểu diễn rõ từng bước và điều kiện chuyển trạng thái.

~~~mermaid
flowchart TD
    A["Release request"] --> B["Validate inputs and identity"]
    B --> C["Preflight environment"]
    C --> D{"Preflight PASS?"}
    D -->|No| X["Stop: record blocker"]
    D -->|Yes| E["Generate plan and diff"]
    E --> F["Review and approval"]
    F --> G{"Approved?"}
    G -->|No| X
    G -->|Yes| H["Apply expand migration"]
    H --> I["Verify schema/data"]
    I --> J["Apply workload desired state"]
    J --> K["Wait for readiness"]
    K --> L["Canary and health gates"]
    L --> M{"All gates PASS?"}
    M -->|No| R["Pause and recovery decision"]
    M -->|Yes| N["Increase traffic"]
    N --> O{"100% and stable?"}
    O -->|No| L
    O -->|Yes| P["Real-path and business verification"]
    P --> Q["Release record and completion"]
~~~

Các trạng thái workflow có thể gồm Pending, Preflight, Planned, WaitingApproval, Applying, Verifying, Paused, RecoveryRequired, Succeeded và Failed. Mỗi bước cần lưu execution ID, input identity, start/end time, result và retry count.

Thiết kế thao tác idempotent hoặc kiểm tra trạng thái trước retry. Nếu client timeout nhưng server có thể đã áp dụng thay đổi, truy vấn trạng thái thực tế trước khi gửi lại lệnh. Retry có giới hạn, backoff và timeout; không retry mù quáng migration hoặc side effect không idempotent.

## 18. Bài tập thực hành theo nhóm

Chia nhóm thành các vai trò: implementer, service owner, approver, data owner, platform owner và on-call. Mỗi nhóm thực hiện cùng một release contract nhưng chịu trách nhiệm cho các quyết định khác nhau.

**Bài tập A — Preflight**

- Xác minh artifact digest và provenance.
- Kiểm tra config revision, secret reference và environment.
- Kiểm tra cluster capacity, dependency, database backup và queue health.
- Đánh dấu từng check PASS, FAIL hoặc UNKNOWN.
- Nêu rõ điều kiện nào phải chặn apply.

**Bài tập B — Plan và approval**

- Render manifest và tạo diff.
- Xác định resource thay đổi, bị xóa hoặc thay thế.
- Đánh giá migration và compatibility.
- Ghi blast radius, rollout stages và recovery plan.
- Approver phải nêu bằng chứng đủ/thiếu và quyết định approve hoặc reject.

**Bài tập C — Rollout**

- Áp dụng expand migration.
- Cập nhật desired state với digest đã duyệt.
- Theo dõi updated/ready/available replicas.
- Mở canary theo tỷ lệ được định nghĩa.
- Đo traffic theo revision và so sánh metric với baseline.

**Bài tập D — Verification**

- Kiểm tra DNS, TLS/SNI, gateway route và backend version.
- Chạy synthetic checkout transaction trong môi trường an toàn.
- Kiểm tra queue, database và business invariant.
- Lưu evidence gắn với release ID.

**Bài tập E — Recovery tabletop**

Giảng viên hoặc người điều phối đưa một trong các tình huống: Pod mới NotReady; certificate sai ở load balancer; V2 ghi enum mới mà V1 không hiểu; payment provider timeout; queue consumer cũ không deserialize được event. Nhóm phải chọn pause, mitigation, rollback hay roll-forward và giải thích bằng chứng cần thu thập.

## 19. Tiêu chí đánh giá capstone

| Tiêu chí | Trọng số tham khảo | Đạt khi |
|---|---:|---|
| Release identity | 10% | Artifact digest, config revision và release ID xác định |
| Preflight | 15% | Check đúng phạm vi, có PASS/FAIL/UNKNOWN và blocker |
| Plan/diff | 10% | Thể hiện resource, data và blast radius |
| Governance | 10% | Owner, approver và on-call đúng vai trò |
| Data compatibility | 15% | Migration và phiên bản cũ/mới tương thích |
| Rollout control | 15% | Có canary, health gate, pause và traffic evidence |
| Real-path verification | 10% | DNS/TLS/routing và synthetic/business flow đạt |
| Recovery | 10% | Chọn đúng rollback/roll-forward theo dữ liệu |
| Audit/evidence | 5% | Release record đầy đủ, có thể truy vết |

Capstone chỉ đạt khi không có lỗi nghiêm trọng ở các gate bắt buộc. Điểm tổng không được dùng để bù cho việc bỏ qua một điều kiện an toàn, ví dụ artifact không xác định, migration phá vỡ phiên bản đang chạy hoặc production approval không hợp lệ.

## 20. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ kiểm tra Pod Ready | Bỏ sót lỗi DNS, TLS, route và nghiệp vụ | Xác minh end-to-end |
| Dùng image tag mutable | Không chứng minh được artifact thực tế | Pin digest và provenance |
| Apply trước khi xem diff | Có thể thay đổi resource ngoài dự kiến | Plan, review và approval trước apply |
| Chạy migration phá vỡ phiên bản cũ | Mixed-version rollout gây lỗi | Expand-contract và compatibility gate |
| Coi UNKNOWN là PASS | Điều kiện quan trọng chưa được xác minh | Chặn apply với gate bắt buộc chưa rõ |
| Approval không gắn với digest/config | Kế hoạch đổi sau khi được duyệt | Bind approval với release identity |
| CI bypass GitOps | Hai controller tranh quyền sở hữu | Bàn giao qua desired-state repository |
| Tăng canary chỉ dựa vào replica count | Traffic thực tế có thể không đúng tỷ lệ | Đo request theo revision |
| Rollback image mà bỏ qua dữ liệu | Phiên bản cũ không hiểu dữ liệu mới | Compatibility test và roll-forward |
| Không có synthetic business test | Endpoint health xanh nhưng nghiệp vụ lỗi | Kiểm tra transaction an toàn |
| Retry migration mù quáng | Ghi lặp hoặc làm hỏng dữ liệu | Idempotency và migration state |
| Không lưu evidence | Khó audit và điều tra | Release record có owner và reference |

## 21. Checklist hoàn tất release

### Trước khi apply

- [ ] Release ID, service, environment và owner đã xác định.
- [ ] Artifact digest và provenance hợp lệ.
- [ ] Config revision và secret reference được xác minh.
- [ ] Preflight cluster, capacity và dependency đạt.
- [ ] Migration và compatibility gate đạt.
- [ ] Plan/diff được review, không có thay đổi ngoài phạm vi.
- [ ] Approval gắn với đúng artifact, config và execution plan.
- [ ] On-call, dashboard và recovery runbook sẵn sàng.

### Trong khi apply

- [ ] Migration chạy theo thứ tự và có kết quả xác minh.
- [ ] Desired state được cập nhật qua source of truth đúng.
- [ ] Readiness và availability đạt trước khi tăng traffic.
- [ ] Canary stage có cửa sổ quan sát và health gate.
- [ ] Metric được tách theo revision và business flow.
- [ ] Có thể pause và giữ capacity phiên bản ổn định.

### Sau khi apply

- [ ] Rollout đạt trạng thái mong muốn.
- [ ] DNS, TLS, routing và backend version được kiểm tra.
- [ ] Synthetic transaction và business invariant đạt.
- [ ] Error rate, latency và dependency metric ổn định.
- [ ] Release record và audit evidence đầy đủ.
- [ ] Recovery action hoặc ngoại lệ được ghi nhận.
- [ ] Cleanup và contract migration được lên lịch riêng nếu cần.
- [ ] Service owner hoặc người được ủy quyền chấp nhận release.

## 22. Kết luận

Một quy trình triển khai hoàn chỉnh phải liên kết preflight, plan, approval, apply và post-deployment verification thành một chuỗi có thể truy vết. Preflight xác nhận điều kiện đầu vào; plan/diff cho thấy phạm vi thay đổi; approval gắn quyết định với đúng release identity; apply thực hiện theo thứ tự và rollout policy; verification chứng minh người dùng thực sự đi qua đúng đường truy cập và hoàn tất nghiệp vụ.

Khi health gate thất bại, nhóm cần dừng mở rộng, thu thập trạng thái và chọn recovery theo lớp. Rollback chỉ phù hợp khi artifact cũ tương thích với schema và dữ liệu hiện tại; nếu không, compatibility release hoặc roll-forward an toàn hơn. Release chỉ hoàn tất khi runtime, access path, business flow và audit evidence đều đạt tiêu chí đã định.
