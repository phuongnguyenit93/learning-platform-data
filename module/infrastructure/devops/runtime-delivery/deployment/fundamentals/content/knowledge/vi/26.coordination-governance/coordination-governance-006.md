# Phối hợp và quản trị

## Truy vết ai triển khai gì, ở đâu, khi nào và kết quả ra sao

Một lần triển khai không chỉ là một lệnh chạy thành công. Đó là chuỗi sự kiện có thể đi qua người yêu cầu, pipeline, hệ thống phê duyệt, registry, controller, cluster, load balancer và các bước xác minh sau phát hành. Khi có sự cố hoặc cần kiểm toán, nhóm phải trả lời được: ai khởi tạo thay đổi, ai phê duyệt, artifact nào được triển khai, cấu hình nào được áp dụng, mục tiêu ở đâu, các bước diễn ra lúc nào và kết quả thực tế ra sao.

**Deployment traceability** (khả năng truy vết triển khai) là khả năng liên kết các sự kiện và bằng chứng đó thành một lịch sử có thể kiểm tra. Nó giúp điều tra incident, xác định phạm vi ảnh hưởng, chứng minh thay đổi đã được kiểm soát, so sánh trạng thái giữa môi trường và khôi phục đúng phiên bản khi cần.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, truy vết triển khai nối CI/CD, artifact, approval, môi trường đích, rollout và post-deployment verification. Một hồ sơ tốt không chỉ ghi “deploy thành công”; nó phải chỉ ra danh tính, đối tượng, phạm vi, thời gian, quyết định và trạng thái quan sát được sau thao tác.

### 1. Năm câu hỏi mà một deployment record phải trả lời

Một bản ghi triển khai có thể được thiết kế quanh năm câu hỏi:

1. **Ai?** Ai yêu cầu, khởi chạy, phê duyệt, thực thi hoặc tự động điều phối thao tác?
2. **Triển khai gì?** Artifact, source revision, manifest, cấu hình, migration và feature flag nào liên quan?
3. **Ở đâu?** Service, môi trường, cluster, namespace, region, zone, tenant hoặc nhóm traffic nào bị tác động?
4. **Khi nào?** Thời điểm yêu cầu, phê duyệt, bắt đầu, kết thúc, chuyển traffic và xác minh là khi nào?
5. **Kết quả ra sao?** Lệnh được chấp nhận, workload hội tụ, traffic chuyển, verification đạt hay có lỗi/ngoại lệ nào?

Các câu hỏi này cần được trả lời bằng dữ liệu có thể liên kết, không chỉ bằng phần mô tả tự do. Ví dụ, tên người trong một dòng log không đủ chứng minh danh tính; tên image tag không đủ xác định artifact nếu tag có thể bị ghi đè; trạng thái pipeline xanh không đủ chứng minh production đang chạy đúng phiên bản.

### 2. Deployment record, audit log và release record

Ba loại hồ sơ thường liên quan nhưng phục vụ mục đích khác nhau:

| Hồ sơ | Mục đích | Nội dung tiêu biểu |
|---|---|---|
| Release record | Mô tả một phiên bản hoặc release được chuẩn bị để phát hành | Release ID, service, artifact digest, source revision, change summary |
| Deployment record | Ghi lại một lần áp dụng release vào một mục tiêu cụ thể | Deployment ID, target, actor, thời gian, trạng thái rollout và verification |
| Audit log | Ghi nhận hành động và quyết định có ý nghĩa kiểm soát | Ai đã thay đổi, phê duyệt, truy cập, từ chối hoặc thực hiện thao tác nào |

Một release có thể được triển khai nhiều lần, vào nhiều môi trường hoặc nhiều region. Vì vậy, release ID không nên thay thế deployment ID. Audit log có thể ghi nhiều sự kiện trong vòng đời của một deployment: yêu cầu tạo, phê duyệt, bắt đầu, retry, pause, promote, rollback và đóng.

Không nên dùng một bản ghi tổng hợp duy nhất để ghi đè trạng thái qua từng bước. Giữ các sự kiện theo thời gian giúp tái dựng lịch sử và biết trạng thái đã thay đổi như thế nào.

### 3. Phân biệt người yêu cầu, người phê duyệt và danh tính thực thi

Một deployment có thể có nhiều actor với trách nhiệm khác nhau:

- **Requester/initiator:** người hoặc hệ thống tạo yêu cầu release.
- **Approver:** người có thẩm quyền chấp thuận thay đổi hoặc ngoại lệ.
- **Executor:** pipeline, deployment controller hoặc service identity thực hiện thao tác.
- **Operator:** người can thiệp thủ công, pause, resume hoặc xử lý sự cố.
- **Verifier:** người hoặc automation xác nhận kết quả sau triển khai.

Không nên gộp tất cả thành một trường username. Người nhấn nút chạy pipeline có thể không phải danh tính mà cluster nhìn thấy khi API được gọi. Một controller có thể tự reconcile sau khi người dùng đã rời phiên làm việc. Hồ sơ cần lưu cả actor khởi tạo lẫn identity thực thi.

Với automation, ghi tên service account/workload identity, issuer, subject hoặc principal ID theo khả năng của nền tảng. Với người dùng, ưu tiên immutable user ID hoặc identity provider subject thay vì chỉ lưu display name có thể đổi. Nếu một người dùng quyền impersonation hoặc assume role, cần ghi cả principal ban đầu và principal được sử dụng.

### 4. Ghi nhận ai đã phê duyệt và phê duyệt điều gì

Approval chỉ có ý nghĩa khi gắn với đúng thay đổi và đúng phạm vi. Một bản ghi approval nên có:

- Approval ID và trạng thái quyết định.
- Người phê duyệt cùng identity ID và vai trò tại thời điểm phê duyệt.
- Release ID, deployment request hoặc change record được phê duyệt.
- Artifact digest và source revision.
- Môi trường, region và phạm vi rollout.
- Policy version và các gate đã được đánh giá.
- Thời điểm yêu cầu, quyết định và thời hạn hiệu lực.
- Lý do từ chối, waiver hoặc điều kiện bổ sung nếu có.

Nếu artifact, config, migration hoặc target scope thay đổi sau khi phê duyệt, cần xác định approval còn hiệu lực hay phải yêu cầu lại. Không tái sử dụng approval chỉ vì tên branch hoặc release label vẫn giống nhau.

Với thay đổi rủi ro cao, separation of duties có thể yêu cầu người phê duyệt độc lập với người tạo release. Hệ thống phải lưu được mối quan hệ này để kiểm tra sau đó.

### 5. Xác định chính xác “triển khai gì”

Tên phiên bản hoặc image tag thường không đủ để xác định nội dung thực tế. Một deployment record nên liên kết các định danh bất biến hoặc có thể xác minh:

- Source repository và commit/revision.
- Build run ID và pipeline definition version.
- Artifact/package/container image digest.
- Provenance/attestation và chữ ký nếu được yêu cầu.
- SBOM hoặc dependency inventory tương ứng.
- Manifest, chart, bundle hoặc deployment package version.
- Config version/checksum và feature flag snapshot.
- Database migration ID/version.
- Policy version dùng để đánh giá release.

Với container, digest xác định chính xác nội dung image được triển khai. Tag như latest, stable hoặc 2.4.0 có thể bị thay đổi hoặc trỏ đến nội dung khác nếu registry không áp dụng immutability. Nếu dùng package manager, ghi checksum hoặc artifact identifier tương đương.

Không lưu toàn bộ cấu hình nhạy cảm vào audit record. Ghi config revision, checksum an toàn hoặc reference đến snapshot được bảo vệ; tuyệt đối không đưa password, token, private key hay secret plaintext vào log.

### 6. Xác định “triển khai ở đâu”

Một tên môi trường như production có thể chưa đủ. Một hệ thống có nhiều cluster, region, namespace hoặc tenant cần ghi rõ target:

- Service/application và component.
- Environment: development, test, staging, production hoặc tên môi trường nội bộ.
- Cloud account/project/subscription hoặc data center.
- Region và availability zone nếu có.
- Cluster, namespace, node pool hoặc deployment group.
- Workload/resource name và revision.
- Tenant, cohort, route hoặc tỷ lệ traffic nếu rollout có phân nhóm.

Phạm vi phải phản ánh thực tế. Nếu release được triển khai vào ba region nhưng chỉ hai region hoàn tất, không ghi một trạng thái production chung là success. Cần một deployment target record cho từng đơn vị có thể độc lập thành công hoặc thất bại, rồi tổng hợp kết quả ở cấp release.

### 7. Ghi thời gian theo một quy ước thống nhất

Một deployment có nhiều mốc thời gian:

- Request created.
- Approval requested và approved/rejected.
- Pipeline queued và started.
- Artifact fetched và deployment applied.
- Workload rollout started và completed.
- Traffic shifted hoặc promotion occurred.
- Verification started và completed.
- Deployment closed hoặc rollback initiated/completed.

Nên lưu timestamp theo UTC ở định dạng chuẩn, kèm độ chính xác và nguồn phát sinh nếu cần. Giao diện có thể hiển thị theo múi giờ người xem, nhưng dữ liệu gốc phải có quy ước thống nhất để đối chiếu giữa pipeline, cluster và hệ thống audit.

Đồng hồ giữa các host có thể lệch. NTP hoặc cơ chế đồng bộ thời gian giúp giảm sai số, nhưng không nên giả định timestamp của mọi hệ thống hoàn toàn đồng nhất. Với điều tra cần thứ tự sự kiện, lưu event sequence, operation ID hoặc nguồn thời gian có thẩm quyền; phân biệt event time (thời điểm xảy ra) với ingest time (thời điểm log được nhận).

### 8. Ghi kết quả theo từng giai đoạn

Trạng thái triển khai nên mô tả rõ mức độ hoàn tất:

| Trạng thái | Ý nghĩa |
|---|---|
| REQUESTED | Yêu cầu đã được tạo |
| PENDING_APPROVAL | Đang chờ phê duyệt |
| REJECTED | Yêu cầu bị từ chối |
| QUEUED | Đang chờ executor |
| RUNNING | Thao tác đang thực hiện |
| APPLIED | Control plane đã nhận cấu hình/thay đổi |
| ROLLING_OUT | Workload đang thay thế hoặc hội tụ |
| PAUSED | Đã tạm dừng để chờ điều kiện hoặc điều tra |
| VERIFYING | Đang kiểm tra sau triển khai |
| SUCCEEDED | Các điều kiện bắt buộc đã đạt |
| FAILED | Có bước bắt buộc thất bại |
| ROLLED_BACK | Đã thực hiện thao tác rollback; cần lưu riêng kết quả verification |
| UNKNOWN | Không đủ bằng chứng để kết luận |

Tên trạng thái có thể khác theo công cụ, nhưng ngữ nghĩa phải rõ. APPLIED không đồng nghĩa SUCCEEDED; ROLLED_BACK không tự chứng minh dịch vụ đã phục hồi. Nếu operation timeout hoặc mất kết nối, trạng thái có thể UNKNOWN cho đến khi đọc lại actual state.

Nên ghi kết quả từng gate, lỗi, warning, retry count, thời gian chờ và hành động tiếp theo. Một trạng thái tổng hợp có thể hữu ích cho dashboard, nhưng không được làm mất các sự kiện chi tiết.

### 9. Mô hình sự kiện deployment

Một sự kiện nên có envelope chung để các hệ thống khác nhau có thể trao đổi và truy vấn:

~~~yaml
eventId: evt-01J2ABCDEF
eventType: deployment.rollout.completed
schemaVersion: 1
eventTime: "2026-12-02T09:15:30Z"
ingestedAt: "2026-12-02T09:15:31Z"
correlationId: release-2026-12-02-014
causationId: evt-01J2ABCDE0
actor:
  type: service
  id: deploy-controller-production
  initiatedBy: user-1842
action:
  verb: rollout
  result: succeeded
subject:
  service: orders-api
  releaseId: release-2026-12-02-014
  artifactDigest: "sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
target:
  environment: production
  region: region-a
  cluster: cluster-prod-a
  namespace: commerce
  workload: orders-api
outcome:
  desiredRevision: "deployment-revision-42"
  actualRevision: "deployment-revision-42"
  readyReplicas: 6
  desiredReplicas: 6
  verification: passed
~~~

Đây là schema minh họa, không phải định dạng bắt buộc của một nền tảng cụ thể. Giá trị định danh phải lấy từ hệ thống thực tế; không dùng ví dụ làm dữ liệu production. Các trường cần được chuẩn hóa và version hóa để consumer có thể xử lý khi schema thay đổi.

### 10. Liên kết các sự kiện bằng ID

Một release có thể tạo nhiều pipeline run, deployment request, approval và target operation. Nếu chỉ dựa vào timestamp hoặc tên service, rất khó ghép đúng các sự kiện.

Nên dùng các ID riêng:

- **Release ID:** định danh bản phát hành logic.
- **Build ID:** định danh lần tạo artifact.
- **Artifact digest:** định danh nội dung artifact.
- **Deployment ID:** định danh một lần triển khai.
- **Target operation ID:** định danh thao tác tại một cluster/region.
- **Approval ID:** định danh quyết định phê duyệt.
- **Incident ID:** liên kết deployment với sự cố nếu có.
- **Correlation ID:** nối các sự kiện thuộc cùng một luồng.
- **Causation ID:** chỉ ra sự kiện nào trực tiếp gây ra sự kiện hiện tại.

Không dùng một ID duy nhất cho mọi khái niệm. Release có thể được triển khai nhiều lần; một deployment có thể tác động nhiều target; một target operation có thể retry. Giữ quan hệ cha/con và liên kết nhân quả giúp điều tra chính xác.

### 11. Deployment trace trong CI/CD pipeline

Pipeline nên phát sự kiện ở những điểm có ý nghĩa, không chỉ khi job cuối cùng hoàn tất:

1. Source revision được chọn và build bắt đầu.
2. Artifact được tạo, ký hoặc attestation.
3. Test, scan và policy gate hoàn tất.
4. Release record được tạo.
5. Approval được yêu cầu và quyết định.
6. Deployment request được gửi đến target.
7. Controller bắt đầu reconcile/rollout.
8. Workload và traffic đạt trạng thái mong muốn.
9. Post-deployment verification chạy.
10. Release được đánh dấu thành công, thất bại, pause hoặc rollback.

Mỗi bước cần phát event hoặc cập nhật một record có lịch sử. Không chỉ ghi log tự do trong console vì log có thể bị cắt, hết hạn hoặc không đủ trường để truy vấn.

### 12. GitOps và dấu vết reconcile

Trong GitOps, người dùng có thể merge một commit và controller tự động reconcile sau đó. Người merge không nhất thiết là người thực thi API apply; controller là executor. Một record đầy đủ cần liên kết:

- Git repository, commit SHA và pull request/change reference.
- Identity của người tạo và người review/merge.
- GitOps application/source revision.
- Controller identity và reconcile operation.
- Cluster, namespace và resource được quản lý.
- Kết quả sync, health assessment và drift.
- Thời điểm controller quan sát commit và hoàn tất reconcile.

Một commit có thể được reconcile nhiều lần. Mỗi lần reconcile không nhất thiết là một release mới; có thể chỉ là controller sửa drift hoặc retry sau lỗi. Cần phân biệt release event với reconciliation event để không đếm nhầm số lần phát hành.

Nếu có thao tác khẩn cấp trực tiếp trên cluster, audit log cần ghi actor, lệnh hoặc API action, resource thay đổi và lý do. Sau đó phải liên kết với commit cập nhật desired state để tránh mất dấu thay đổi thủ công.

### 13. Ghi nhận artifact provenance và chuỗi cung ứng

Để biết artifact được tạo từ đâu và có đáng tin cậy hay không, cần liên kết deployment record với bằng chứng supply chain:

- Source repository và commit.
- Build system, pipeline identity và builder version.
- Dependency lockfile hoặc SBOM.
- Build parameters không nhạy cảm.
- Provenance/attestation.
- Signature và danh tính signer.
- Artifact digest tại registry.
- Kết quả vulnerability/policy scan.

Provenance giúp xác định artifact được tạo bởi quy trình nào và từ source nào. Signature xác minh artifact hoặc attestation đến từ danh tính ký được tin cậy. Chỉ ghi tên build pipeline không đủ nếu không thể xác minh nội dung artifact được triển khai có khớp với artifact đã kiểm thử.

Không lưu private signing key hoặc credential registry trong record. Chỉ lưu key ID, signer identity, verification result và reference đến bằng chứng được bảo vệ.

### 14. Ghi nhận cấu hình mà không làm lộ secret

Một deployment có thể dùng cùng artifact nhưng hành vi khác nhau vì config khác. Vì vậy, cần ghi:

- Config repository và revision.
- Manifest/chart/Kustomize bundle version.
- Config checksum hoặc snapshot ID.
- Feature flag version và targeting scope.
- Secret reference/version ID nếu provider hỗ trợ.
- Policy version và admission decision.
- Các giá trị không nhạy cảm có ảnh hưởng đến rollout.

Không đưa secret value, token, private key hoặc credential vào audit event. Với secret, ghi reference, version identifier hoặc trạng thái resolve; quyền đọc giá trị phải được quản lý trong secret manager. Với config snapshot có trường nhạy cảm, lưu trong kho có kiểm soát và chỉ ghi URI/ID tham chiếu trong deployment record.

Nếu cần so sánh config trước/sau, dùng diff đã redact. Một checksum có thể giúp nhận biết nội dung thay đổi nhưng không thay thế quyền truy cập và audit đối với snapshot gốc.

### 15. Approval, policy gate và waiver cần có bằng chứng

Khi pipeline dừng ở một approval gate, cần biết:

- Gate nào được đánh giá và policy version nào áp dụng.
- Điều kiện nào PASS, FAIL hoặc UNKNOWN.
- Bằng chứng nào được dùng: test report, scan, metric, change record.
- Ai được yêu cầu phê duyệt và ai đã quyết định.
- Quyết định có gắn đúng artifact/target không.
- Approval có hết hạn hoặc bị vô hiệu khi đầu vào thay đổi không.

Với waiver, ghi điều kiện được miễn, lý do, rủi ro còn lại, biện pháp giảm thiểu, owner, approver và thời hạn. Không ghi waiver như một PASS thông thường. Khi policy version thay đổi, giữ lại version đã áp dụng cho quyết định lịch sử để có thể tái dựng lý do tại thời điểm đó.

### 16. Deployment record cho rollout nhiều target

Một release triển khai vào nhiều region hoặc cluster có thể có kết quả không đồng nhất. Ví dụ region A thành công, region B đang rollout và region C bị chặn do thiếu capacity.

Không nên chỉ lưu một trạng thái chung SUCCEEDED/FAILED. Hãy lưu trạng thái theo target và tổng hợp:

| Target | Artifact | Trạng thái | Verification |
|---|---|---|---|
| production/region-a | digest X | SUCCEEDED | PASS |
| production/region-b | digest X | ROLLING_OUT | PENDING |
| production/region-c | digest X | PAUSED | UNKNOWN |

Release tổng thể có thể ở trạng thái PARTIAL hoặc IN_PROGRESS cho đến khi tất cả target bắt buộc đạt hoặc có quyết định dừng. Dashboard cần chỉ rõ target nào đã nhận traffic, target nào chưa và có cần rollback từng phần hay không.

### 17. Ghi nhận retry, pause, resume và rollback

Một lần deploy có thể retry do network timeout hoặc controller tạm thời không sẵn sàng. Retry phải liên kết với operation gốc và không làm mất lần thất bại trước.

Các sự kiện nên ghi:

- Attempt number và operation ID.
- Lý do retry và loại lỗi.
- Thao tác có idempotent hay không.
- Thời điểm pause/resume và người hoặc policy khởi tạo.
- Gate nào khiến rollout bị hold.
- Artifact/config/target có thay đổi giữa các attempt không.
- Rollback target revision và kết quả verification.

Nếu operation timeout, không thể kết luận thao tác không xảy ra. Đọc actual state và operation status trước khi retry. Dùng idempotency key hoặc cơ chế deduplication khi API hỗ trợ.

Rollback cần được ghi thành một operation mới có liên kết đến deployment gốc, không ghi đè lịch sử deployment lỗi. Record rollback cần có artifact/config được khôi phục, actor, lý do, target và post-rollback verification.

### 18. Audit log phải chống sửa đổi trái phép

Deployment trace chỉ hữu ích khi người có quyền triển khai không thể tùy ý sửa hoặc xóa lịch sử để che dấu thao tác. Tùy yêu cầu, có thể dùng:

- Log tập trung ngoài cluster triển khai.
- Quyền append-only hoặc write-once cho event store.
- Storage immutability/object lock theo retention policy.
- Chữ ký hoặc hash chain để phát hiện sửa đổi.
- Phân tách quyền deploy khỏi quyền quản trị audit storage.
- Audit access và export đối với chính hệ thống log.
- Backup độc lập và kiểm thử khả năng truy xuất.

Không phải mọi hệ thống đều cần blockchain hoặc một cơ chế phức tạp. Mức bảo vệ cần phù hợp với threat model, yêu cầu kiểm toán và thời gian lưu. Điều cốt yếu là xác định ai có thể tạo, đọc, sửa, xóa và thay đổi chính sách retention của bằng chứng.

### 19. Retention, truy cập và bảo vệ dữ liệu trong audit

Deployment record có thể chứa user ID, IP, repository path, topology, vulnerability findings và thông tin vận hành nhạy cảm. Cần áp dụng:

- Retention theo loại dữ liệu và yêu cầu pháp lý/kiểm toán.
- RBAC cho người xem, xuất và quản trị log.
- Encryption at rest và in transit.
- Audit việc đọc hoặc export record nhạy cảm.
- Redaction secret và dữ liệu cá nhân không cần thiết.
- Phân vùng dữ liệu theo tổ chức, tenant hoặc môi trường khi cần.
- Quy trình legal hold hoặc bảo toàn bằng chứng khi có incident.

Không giữ dữ liệu vô thời hạn nếu không có căn cứ. Ngược lại, không xóa log quan trọng trước khi kết thúc thời hạn điều tra hoặc kiểm toán. Chính sách retention cần được xác định và quản trị như một phần của hệ thống.

### 20. Correlation với metrics, logs và traces

Deployment ID và release ID nên xuất hiện trong telemetry để nối thay đổi với hành vi runtime:

- Log có release ID, service version, environment và trace ID.
- Metric có nhãn release/version/region phù hợp.
- Trace span có service version và deployment metadata.
- Dashboard có marker tại thời điểm bắt đầu rollout, traffic shift và rollback.
- Alert có thể liên kết với release đang hoạt động trên target.

Không đưa request ID hoặc user ID có cardinality cao vào metric label. Dùng trace/log cho chi tiết từng request và metric cho tổng hợp. Tránh ghi secret hoặc payload nhạy cảm vào telemetry.

Một dashboard tốt cho phép so sánh stable và canary theo cùng cửa sổ, route và cohort. Khi có incident, người vận hành có thể chuyển từ alert sang trace, deployment record và commit liên quan mà không phải tìm thủ công nhiều hệ thống rời rạc.

### 21. Dùng deployment trace để điều tra incident

Khi một sự cố xuất hiện, lịch sử triển khai giúp thu hẹp phạm vi:

1. Xác định thời điểm bắt đầu lỗi và service/region/tenant bị ảnh hưởng.
2. Tìm deployment và config change xảy ra trước hoặc trong cửa sổ đó.
3. So sánh artifact digest, source revision và config version giữa stable và affected.
4. Xem ai yêu cầu, ai phê duyệt và identity nào thực thi.
5. Kiểm tra test, scan, policy và approval evidence tại thời điểm release.
6. Đối chiếu rollout/traffic timeline với metric, log và trace.
7. Xác định target đã nhận release và target chưa nhận.
8. Kiểm tra migration, secret rotation, feature flag và dependency change.
9. Liên kết quyết định rollback/roll forward với kết quả sau hành động.
10. Ghi lại bằng chứng, phạm vi ảnh hưởng và hành động phòng ngừa.

Tương quan thời gian không tự chứng minh quan hệ nhân quả. Một deployment diễn ra ngay trước incident là ứng viên điều tra, nhưng cần kiểm tra diff, telemetry và các thay đổi đồng thời khác như dependency outage hoặc network event.

### 22. Truy vấn lịch sử triển khai

Một hệ thống traceability cần hỗ trợ truy vấn theo nhiều chiều:

- Service và môi trường.
- Release ID hoặc deployment ID.
- Artifact digest hoặc source commit.
- Người yêu cầu, người phê duyệt và executor identity.
- Khoảng thời gian.
- Region, cluster, namespace hoặc tenant.
- Trạng thái và loại thao tác.
- Incident/change ticket liên quan.

Ví dụ truy vấn nghiệp vụ:

- Những deployment production nào do một service identity thực thi trong 24 giờ qua?
- Artifact digest X hiện đang chạy ở những cluster nào?
- Release nào đã được phê duyệt nhưng chưa triển khai hết các region?
- Những deployment nào thay đổi config version trong cùng cửa sổ incident?
- Ai đã waiver policy gate và thời hạn waiver là khi nào?
- Có deployment nào FAILED nhưng vẫn còn traffic đến revision lỗi không?

Truy vấn cần trả về record có thể mở đến bằng chứng gốc, đồng thời kiểm soát quyền xem thông tin nhạy cảm.

### 23. Ví dụ: truy vết release orders-api từ commit đến production

Giả sử nhóm phát hành orders-api release 10.4.0.

**Source và build:** commit SHA được merge qua pull request đã review. CI run tạo image digest X, SBOM và provenance. Unit, integration, contract test và security scan được gắn với build ID.

**Release:** hệ thống tạo release ID R-104 và ghi service, digest X, source revision, config revision, migration version cùng change summary.

**Approval:** release manager phê duyệt production target. Approval record lưu identity ID, vai trò, policy version, digest X, region được phép triển khai và thời hạn.

**Execution:** deployment controller với service identity deploy digest X vào cluster production region A. Deployment record lưu initiator, executor, operation ID, namespace, workload revision và thời điểm.

**Rollout:** ba replica mới lần lượt Ready. Controller ghi từng event về rollout progress; traffic manager chuyển 10%, rồi 50%, rồi 100% theo gate.

**Verification:** smoke test và synthetic transaction đạt. Error rate, p95 latency và order success nằm trong guardrail trong stability window. Record cuối liên kết kết quả test, metric window và actual digest.

**Điều tra giả định:** nếu vài giờ sau order success giảm ở region A, nhóm truy vấn release R-104, so sánh digest/config với region B, xem timeline traffic shift và các thay đổi dependency. Nhóm có thể xác định đúng target bị ảnh hưởng và bằng chứng đã dùng để quyết định promote.

Ví dụ này cho thấy release record, deployment record, approval và runtime telemetry phải liên kết được với nhau. Nếu thiếu một ID chung hoặc artifact digest, việc điều tra sẽ tốn thời gian và dễ gán nhầm thay đổi.

### 24. Những sai lầm thường gặp

**Chỉ ghi tên người nhấn nút deploy.** Pipeline hoặc controller mới là identity thực thi API. Lưu cả initiator và executor.

**Chỉ ghi image tag.** Tag có thể bị ghi đè. Lưu digest hoặc checksum bất biến.

**Dùng một release ID cho mọi lần triển khai.** Một release có thể đi đến nhiều target và được triển khai nhiều lần. Dùng deployment/operation ID riêng.

**Chỉ lưu trạng thái cuối.** Không thể biết bước nào đã chạy, retry hay ai đã pause. Lưu event theo thời gian.

**Coi pipeline xanh là production success.** Pipeline có thể kết thúc trước khi traffic và nghiệp vụ được xác minh. Ghi trạng thái actual rollout và post-deployment verification.

**Không ghi target chi tiết.** Tên production chung che giấu region hoặc cluster thất bại. Lưu record theo target.

**Không liên kết approval với artifact.** Người duyệt có thể đã chấp thuận một digest khác. Gắn approval với release snapshot và target.

**Ghi secret vào audit log.** Log có thể được nhiều người truy cập và lưu lâu. Chỉ ghi secret reference/version hoặc trạng thái kiểm tra.

**Cho phép người deploy sửa log.** Người có thể thay đổi cả hệ thống và bằng chứng có thể che giấu hành động. Phân tách quyền và dùng storage chống sửa đổi.

**Không đồng bộ thời gian.** Timestamp giữa pipeline, cluster và telemetry có thể lệch. Dùng UTC, đồng bộ clock và giữ event/operation ID.

**Gộp reconcile với release.** Controller có thể reconcile nhiều lần cho cùng commit. Phân biệt reconciliation event và deployment/release event.

**Không ghi thay đổi thủ công.** Hotfix trực tiếp trên cluster làm mất nguồn gốc thay đổi nếu không có audit và commit cập nhật desired state.

### 25. Danh sách kiểm tra xây dựng deployment traceability

Trước khi coi hệ thống truy vết triển khai là đủ tin cậy, nhóm nên xác nhận:

- [ ] Có release ID, deployment ID, operation ID và correlation ID theo vai trò riêng.
- [ ] Record trả lời được ai yêu cầu, ai phê duyệt, ai thực thi và ai xác minh.
- [ ] Human identity và service/workload identity được phân biệt.
- [ ] Artifact được định danh bằng digest/checksum bất biến.
- [ ] Source revision, build run, provenance, SBOM và scan result được liên kết.
- [ ] Config/manifest/migration/feature flag version được ghi nhận an toàn.
- [ ] Secret chỉ được tham chiếu; không có plaintext trong record hoặc log.
- [ ] Target có environment, service, region, cluster, namespace và rollout scope.
- [ ] Timestamp dùng UTC và có phân biệt event time với ingest time.
- [ ] Có lịch sử từng giai đoạn, retry, pause, resume, promote và rollback.
- [ ] Kết quả phân biệt apply, rollout, traffic và post-deployment verification.
- [ ] Multi-target deployment có trạng thái riêng cho từng target.
- [ ] Approval gắn với artifact/target/policy version và có expiry.
- [ ] Waiver có lý do, owner, phạm vi, biện pháp giảm thiểu và thời hạn.
- [ ] GitOps reconcile event được phân biệt với release event.
- [ ] Audit log được lưu tập trung, phân quyền và bảo vệ khỏi sửa/xóa trái phép.
- [ ] Retention, encryption, redaction và access audit đã được định nghĩa.
- [ ] Deployment ID/release ID có thể liên kết metrics, logs, traces và incident.
- [ ] Có truy vấn tìm deployment theo service, actor, digest, target, thời gian và trạng thái.
- [ ] Có quy trình điều tra khi operation timeout hoặc trạng thái UNKNOWN.

### 26. Checklist điều tra một deployment

- [ ] Xác định incident window và target bị ảnh hưởng.
- [ ] Tìm release/deployment/operation ID tương ứng.
- [ ] Xác minh artifact digest và source revision thực tế.
- [ ] Xác định initiator, approver, executor và operator.
- [ ] Đọc approval, policy gate, waiver và test evidence.
- [ ] Dựng timeline từ request đến rollout, traffic shift và verification.
- [ ] So sánh config, secret reference, migration và feature flag version.
- [ ] Xác định region/cluster/replica nào đã nhận release.
- [ ] Liên kết log, metric, trace và alert theo release ID.
- [ ] Ghi nhận rollback/roll forward và kết quả sau hành động.
- [ ] Bảo toàn bằng chứng, xác định khoảng trống và giao owner follow-up.

### Kết luận

Deployment traceability biến một lần phát hành thành lịch sử có thể kiểm tra: ai khởi tạo, ai phê duyệt, identity nào thực thi, artifact và cấu hình nào được dùng, target nào đã nhận thay đổi, các mốc thời gian và kết quả thực tế. Muốn truy vết đáng tin, cần định danh bất biến cho artifact, ID riêng cho release/deployment/operation, record theo từng target, event theo thời gian và liên kết với approval cùng telemetry. Audit log phải được phân quyền, bảo vệ khỏi sửa đổi và không chứa secret plaintext. Khi các dữ liệu này nối được từ commit đến runtime và incident, nhóm có thể điều tra nhanh hơn, chứng minh quyết định và xác định chính xác phạm vi ảnh hưởng của mỗi thay đổi.
