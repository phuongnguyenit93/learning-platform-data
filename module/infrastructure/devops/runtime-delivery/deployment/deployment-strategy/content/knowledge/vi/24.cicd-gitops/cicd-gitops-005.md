# Quản lý hủy, tiếp tục và chạy lại quy trình sau khi bị gián đoạn

> **Phạm vi bài học:** CI/CD và GitOps trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. Bài học hướng dẫn điều khiển vòng đời pipeline khi người dùng hủy, workflow bị timeout, runner mất kết nối, bước triển khai bị gián đoạn hoặc một lần chạy mới thay thế lần chạy cũ. Trọng tâm là phân biệt cancel, resume và rerun; xác định trạng thái từng bước; bảo đảm thao tác có thể retry an toàn; giữ nguyên artifact/release identity; và phối hợp pipeline với GitOps controller để tránh triển khai nửa chừng hoặc ghi đè trạng thái ngoài ý muốn.

## 1. Vì sao pipeline cần cơ chế hủy, tiếp tục và chạy lại?

Một pipeline triển khai có nhiều bước và có thể kéo dài từ vài phút đến hàng giờ:

~~~text
Commit
  |
  v
Validate -> Test -> Build -> Scan -> Publish artifact
                                      |
                                      v
                              Approval / Change gate
                                      |
                                      v
                           Deploy candidate to staging
                                      |
                                      v
                              Integration tests
                                      |
                                      v
                         Production rollout / GitOps sync
                                      |
                                      v
                          Observe -> Promote / Complete
~~~

Pipeline có thể bị gián đoạn tại bất kỳ điểm nào:

- Người dùng bấm Cancel vì phát hiện commit sai.
- Một commit mới làm lần chạy cũ không còn cần thiết.
- Runner/agent bị mất kết nối hoặc hết tài nguyên.
- Job vượt timeout.
- Registry, cluster, cloud API hoặc secret manager tạm thời không truy cập được.
- Approval bị thu hồi hoặc change window kết thúc.
- Pipeline deploy đã cập nhật desired state nhưng chưa nhận được kết quả từ controller.
- Một migration hoặc external operation đã thành công nhưng job chết trước khi ghi nhận trạng thái.

Nếu chỉ bấm Run lại toàn bộ pipeline, hệ thống có thể build artifact khác, publish lại tag, chạy migration hai lần hoặc gửi một lệnh deploy trùng. Nếu chỉ bấm Cancel, deployment hoặc GitOps reconciliation có thể vẫn tiếp tục ở phía cluster.

Vì vậy, pipeline cần quản lý được trạng thái bền vững của từng bước, biết bước nào đã hoàn tất, bước nào đang chạy, bước nào có side effect chưa xác định và điều kiện nào cho phép tiếp tục.

## 2. Phân biệt Cancel, Resume, Rerun và Retry

Bốn thao tác này có mục đích khác nhau:

| Thao tác | Ý nghĩa | Phạm vi |
| --- | --- | --- |
| **Cancel** | Yêu cầu dừng một lần chạy hoặc công việc đang thực thi | Run, job hoặc deployment operation |
| **Resume** | Tiếp tục một workflow từ checkpoint hợp lệ sau khi gián đoạn | Các bước còn lại trong cùng release context |
| **Rerun** | Tạo lần thực thi mới cho một phần hoặc toàn bộ workflow | Job, stage hoặc toàn pipeline |
| **Retry** | Thử lại một thao tác thất bại do lỗi tạm thời | Một operation cụ thể, theo policy |

Ví dụ:

- Unit test lỗi do runner tạm thời không tải được dependency: retry job test có thể phù hợp.
- Pipeline đã build và scan artifact, chờ approval: resume sau khi approval được cấp.
- Một deploy job timeout nhưng cluster có thể đã nhận manifest: reconcile trạng thái cluster trước khi retry deploy.
- Commit mới thay thế commit cũ trước khi publish: cancel run cũ và tạo run mới cho commit mới.
- Migration đã commit nhưng runner mất kết nối: không chạy lại mù quáng; kiểm tra migration ledger rồi mới resume.

Cancel không đồng nghĩa rollback. Resume không đồng nghĩa bỏ qua mọi bước trước đó. Rerun không mặc định an toàn nếu bước trước có side effect. Retry cần biết operation có idempotent hay không.

## 3. Mô hình trạng thái của pipeline

Một pipeline nên có trạng thái rõ ràng ở cấp run và cấp job/step.

| Trạng thái | Ý nghĩa | Hành động thường gặp |
| --- | --- | --- |
| QUEUED | Đang chờ runner hoặc concurrency slot | Chờ hoặc cancel |
| RUNNING | Đang thực thi | Theo dõi, cancel theo policy |
| WAITING_APPROVAL | Đang chờ người phê duyệt | Approve, reject hoặc cancel |
| PAUSED | Tạm dừng có chủ đích tại checkpoint | Resume khi điều kiện đạt |
| SUCCEEDED | Tất cả gate bắt buộc hoàn tất | Lưu release record |
| FAILED | Có bước thất bại | Phân loại lỗi và retry/rerun |
| CANCELED | Run đã được hủy | Kiểm tra side effect và cleanup |
| TIMED_OUT | Vượt thời hạn cho phép | Kiểm tra operation đang dở |
| UNKNOWN | Không xác định được kết quả operation | Reconcile trước khi retry |
| SUPERSEDED | Run cũ bị thay thế bởi revision mới | Đóng run cũ, tạo run mới có kiểm soát |

Không phải mọi CI engine có đúng các tên trạng thái này. Đây là mô hình khái niệm để tổ chức workflow và dashboard.

### 3.1. Trạng thái cấp run không đủ

Một run có thể được đánh dấu FAILED dù artifact đã publish thành công, hoặc CANCELED dù deployment controller vẫn đang rollout. Cần ghi trạng thái từng bước:

~~~text
Run: release-482 / commit abc123

validate          SUCCEEDED
unit-test         SUCCEEDED
build             SUCCEEDED
security-scan     SUCCEEDED
publish-artifact  SUCCEEDED
approval          APPROVED
deploy-staging    SUCCEEDED
integration-test  SUCCEEDED
deploy-production UNKNOWN
post-deploy-check NOT_STARTED
~~~

Trong ví dụ này, không được build/publish lại ngay. Cần kiểm tra cluster và GitOps controller để biết production deploy đã được áp dụng hay chưa.

### 3.2. Terminal state và state có thể tiếp tục

SUCCEEDED, FAILED, CANCELED và TIMED_OUT thường là trạng thái kết thúc của một run. Resume có thể tạo một continuation run tham chiếu run gốc, hoặc dùng cơ chế resume của workflow engine. Không tự ý đổi trạng thái lịch sử thành RUNNING; cần giữ audit trail của lần chạy trước và liên kết continuation với release identity ban đầu.

## 4. Xác định ranh giới checkpoint

Checkpoint là mốc bền vững chứng minh một phần công việc đã hoàn tất và có thể được dùng lại.

Checkpoint tốt nên ghi:

- Pipeline run ID và workflow version.
- Commit SHA và source repository.
- Artifact digest hoặc immutable artifact reference.
- Config/manifest revision.
- Environment, region và target cluster.
- Job/step đã hoàn tất.
- Kết quả validation và test report.
- Migration ID/ledger state nếu có.
- Approval identity, thời điểm và phạm vi.
- Side effect/reference ID của external system.
- Timestamp và trạng thái reconciliation.

Ví dụ:

~~~json
{
  "run_id": "release-482",
  "commit_sha": "abc123def456",
  "artifact": "registry.example.com/checkout@sha256:...",
  "config_revision": "checkout-config-v2",
  "environment": "production",
  "completed_stage": "deploy-staging",
  "test_report": "artifact://reports/release-482/integration.xml",
  "status": "SUCCEEDED"
}
~~~

Đây là dữ liệu minh họa; checkpoint thực tế phải được lưu trong CI platform, release database hoặc artifact metadata có quyền truy cập phù hợp. Không ghi secret value vào checkpoint.

### 4.1. Checkpoint phải bền vững

Log của runner hoặc filesystem tạm thời không phải checkpoint đáng tin cậy. Runner có thể bị xóa sau khi job kết thúc. Lưu artifact, test report, deployment reference và operation ledger ở nơi có retention phù hợp.

### 4.2. Checkpoint phải gắn với đúng input

Một test report chỉ có thể tái sử dụng nếu nó thuộc đúng commit, dependency lockfile, build configuration và test suite version. Một artifact chỉ có thể deploy lại nếu digest và provenance khớp với release đã được kiểm tra.

Không dùng kết quả build của commit cũ để đại diện cho commit mới chỉ vì branch name giống nhau.

## 5. Cancel an toàn: dừng điều gì và giữ điều gì?

Cancel là yêu cầu dừng công việc mới hoặc đang chạy. Hành vi cụ thể phụ thuộc loại job.

| Loại công việc | Hành vi khi cancel |
| --- | --- |
| Lint/unit test | Có thể dừng process ngay sau khi lưu log cần thiết |
| Build chưa publish | Có thể dừng và xóa workspace tạm |
| Security scan | Dừng scan; giữ report nếu đã hoàn tất |
| Publish artifact | Kiểm tra upload/tag đã commit chưa; không ghi đè artifact |
| Approval wait | Hủy yêu cầu hoặc đánh dấu expired/rejected theo policy |
| Database migration | Chỉ dừng ở boundary an toàn; kiểm tra transaction/ledger |
| Kubernetes rollout | Pause/abort theo controller và xác minh trạng thái cluster |
| GitOps sync | Dừng pipeline không tự hủy desired state đã commit |
| Traffic shift | Dừng tăng traffic; chuyển về stable chỉ theo quyết định rõ |
| Data repair | Dừng giữa batch có checkpoint và audit; không giả định rollback |
| External API call | Ghi operation UNKNOWN nếu không biết phía ngoài đã xử lý chưa |

### 5.1. Cooperative cancellation

Với job dài, ứng dụng nên nhận tín hiệu cancel và dừng ở điểm an toàn:

1. Ngừng nhận công việc mới.
2. Hoàn tất hoặc checkpoint đơn vị đang xử lý.
3. Ghi trạng thái operation.
4. Đóng tài nguyên.
5. Trả exit code phản ánh CANCELED.
6. Giữ artifact/report đã hoàn tất.

Không phải mọi process đều có thể dừng tức thì. Một build có thể dừng ngay; một migration DDL hoặc data repair có thể cần chờ transaction kết thúc.

### 5.2. Cancel timeout không có nghĩa operation thất bại

Nếu pipeline gọi cloud API, database hoặc deployment controller rồi timeout, operation có thể đã thành công. Đánh dấu UNKNOWN và truy vấn trạng thái đích trước khi retry.

Không biến “client không nhận response” thành “server chưa thực hiện”.

### 5.3. Cleanup phải có giới hạn

Cleanup có thể xóa workspace tạm, credential session hoặc namespace test riêng của run. Không xóa artifact đã phát hành, ConfigMap/Secret dùng chung, database record hay tài nguyên production nếu chưa xác định owner và release state.

## 6. Resume từ checkpoint hay rerun từ đầu?

Resume chỉ an toàn khi các input và trạng thái nền vẫn còn phù hợp. Nếu có thay đổi quan trọng, cần invalidation checkpoint và chạy lại phần phụ thuộc.

| Thay đổi sau khi gián đoạn | Cách xử lý |
| --- | --- |
| Runner restart, commit và dependency không đổi | Resume hoặc retry job bị gián đoạn |
| Source commit thay đổi | Tạo run mới; không resume artifact/test cũ cho commit mới |
| Lockfile/dependency thay đổi | Chạy lại dependency install, test và build liên quan |
| Build config/toolchain thay đổi | Build và scan lại |
| Artifact digest không xác định | Kiểm tra registry/provenance trước khi publish/deploy |
| Config revision thay đổi | Revalidate compatibility và approval |
| Target environment/cluster thay đổi | Chạy lại preflight, policy và approval |
| Approval hết hạn | Yêu cầu approval mới |
| Schema/database state thay đổi | Kiểm tra migration ledger và compatibility |
| Security policy/baseline thay đổi | Chạy lại scan/gate theo policy mới |

### 6.1. Rerun failed job

Rerun một job thất bại có thể tiết kiệm thời gian, nhưng cần biết CI engine chạy lại toàn job hay tiếp tục từ step lỗi. Nhiều hệ thống chạy lại toàn bộ job từ đầu, không tiếp tục đúng instruction cuối cùng.

Nếu job có các bước:

~~~text
1. Create cloud resource
2. Configure resource
3. Register endpoint
4. Verify endpoint
~~~

và thất bại ở bước 4, rerun job có thể chạy lại bước 1. Nếu bước 1 không idempotent, có thể tạo resource trùng. Thiết kế job cần query resource theo stable operation key hoặc chia checkpoint theo stage.

### 6.2. Rerun toàn pipeline

Chỉ rerun toàn pipeline khi:

- Input commit/release được xác định rõ.
- Side effect trước đó đã được kiểm tra.
- Artifact có thể tái sử dụng hoặc build mới được gắn digest riêng.
- Migration và external operation có idempotency/reconciliation.
- Concurrency lock và approval được áp dụng lại.
- Các gate cần thiết không bị bỏ qua.

Rerun toàn pipeline không phải cách sửa mọi lỗi transient. Nó có thể tạo tải, duplicate publish hoặc triển khai lại vào môi trường đã thay đổi.

## 7. Idempotency cho từng bước CI/CD

Một bước idempotent có thể chạy lại mà không tạo trạng thái sai hoặc side effect trùng. Pipeline cần thiết kế điều này cho cả cloud resource, artifact, migration và traffic.

### 7.1. Ví dụ idempotent và không idempotent

| Thao tác | Thiết kế kém an toàn | Thiết kế an toàn hơn |
| --- | --- | --- |
| Publish image | Ghi đè tag mutable latest | Publish theo digest/tag bất biến |
| Tạo namespace | Tạo namespace mới theo random ID mỗi lần | Dùng tên gắn với release/test run và kiểm tra tồn tại |
| Database migration | Chạy SQL không có ledger | Migration version + lock + transaction/checkpoint |
| Tạo cloud resource | Tạo mới mỗi retry | Upsert/reconcile theo stable resource ID |
| Traffic shift | Gửi lệnh tăng weight tương đối nhiều lần | Set weight tuyệt đối về giá trị mong muốn |
| Gửi notification | Gửi lại mỗi khi job retry | Idempotency key theo release/event |
| Ghi deployment record | Insert bản ghi mới không kiểm tra | Upsert theo release ID và environment |
| Promote artifact | Copy/overwrite không xác minh | Promote đúng digest đã scan và ký |

### 7.2. Dùng stable operation key

Một operation key có thể tạo từ:

~~~text
operation_key =
  pipeline_run_id
  + environment
  + stage
  + target_resource
~~~

Nếu rerun một operation cùng mục đích, giữ key để downstream deduplicate. Nếu đây là một release mới hoặc hành động nghiệp vụ mới, tạo operation ID mới có chủ đích.

Không đưa secret vào key. Key phải ổn định nhưng không chứa thông tin nhạy cảm.

### 7.3. Desired-state operation

Ưu tiên lệnh mô tả trạng thái đích:

- Set replicas = 6 thay vì tăng replicas thêm 1.
- Set traffic weight = 10% thay vì “tăng thêm 10%”.
- Apply manifest version cụ thể thay vì tạo resource mới mỗi lần.
- Ensure migration version V đã applied thay vì chạy lại SQL vô điều kiện.

Desired-state operation thường dễ retry và reconcile hơn imperative side effect.

## 8. Giữ artifact và release identity khi chạy lại

Pipeline nên tách **build once, promote many**:

1. Build artifact từ commit đã khóa.
2. Scan/test artifact đó.
3. Ghi digest bất biến và provenance.
4. Publish một lần.
5. Promote cùng digest qua staging và production.
6. Ghi config/manifest revision riêng theo environment.

Ví dụ:

~~~text
Commit abc123
    |
    v
Build image
    |
    v
checkout@sha256:7f...
    |
    +--> Security scan PASS
    |
    +--> Staging deploy
    |
    +--> Approval
    |
    +--> Production deploy
             |
             v
        Same image digest
~~~

Nếu rerun chỉ để tiếp tục production deploy, dùng cùng digest đã được kiểm tra. Nếu source thay đổi, đó là release input mới và phải build/scan lại.

### 8.1. Không dùng tag mutable làm checkpoint

Tag như latest, stable hoặc main có thể trỏ sang digest khác. Release record cần lưu digest. Tag có thể hỗ trợ người dùng nhưng không phải định danh artifact duy nhất.

### 8.2. Provenance và attestation

Khi pipeline resume hoặc promote artifact, xác minh:

- Digest khớp release record.
- Build đến từ commit/repository được tin cậy.
- Scan/test report gắn đúng digest.
- Signature/attestation hợp lệ nếu policy yêu cầu.
- Artifact chưa bị thu hồi hoặc đánh dấu compromised.

Không reuse report của artifact khác chỉ vì version string giống nhau.

## 9. Cancel và resume khi đang chờ approval

Approval là một gate có trạng thái riêng, không chỉ là một bước chờ vô hạn.

Cần lưu:

- Người/nhóm có quyền approve.
- Release ID, commit SHA và image digest.
- Environment/region được phê duyệt.
- Config/manifest revision.
- Risk summary và test evidence.
- Thời điểm yêu cầu, expiry và quyết định.
- Lý do reject/cancel nếu có.

Nếu pipeline bị hủy trong WAITING_APPROVAL, yêu cầu approval nên chuyển thành canceled/expired theo policy. Không tái sử dụng approval cũ cho artifact, config hoặc environment khác.

### 9.1. Approval phải gắn với đúng release

Nếu digest hoặc manifest thay đổi sau khi approve, approval có thể mất hiệu lực. Pipeline cần yêu cầu review lại khi thay đổi ảnh hưởng nội dung được duyệt.

### 9.2. Resume sau approval

Khi approval được cấp, workflow có thể tiếp tục từ checkpoint trước gate. Trước khi deploy, chạy preflight ngắn:

- Release identity vẫn đúng.
- Artifact tồn tại và không bị thu hồi.
- Approval chưa hết hạn.
- Environment vẫn trong change window.
- Concurrency lock đã được cấp.
- Policy và health của cluster vẫn đạt.

Không giả định trạng thái môi trường vẫn giống lúc pipeline vào WAITING_APPROVAL.

## 10. Concurrency và hủy run cũ khi có run mới

Hai pipeline cùng deploy một environment có thể ghi đè lẫn nhau. Cần lock hoặc concurrency group theo service/environment.

### 10.1. Serialize deployment

Ví dụ:

~~~text
lock_key = deployment:{service}:{environment}

Acquire lock
  |
  +-- Nếu đang có deploy khác:
  |      wait / reject / require operator decision
  |
  +-- Nếu lock được cấp:
         verify release identity
         deploy
         verify health
         release lock
~~~

Lock cần có lease/expiry và cơ chế xử lý owner chết. Không giữ lock vô thời hạn nếu runner biến mất; cũng không cho lock hết hạn quá sớm khi deployment vẫn đang diễn ra.

### 10.2. Cancel-in-progress policy

Có thể hủy các run cũ khi có commit mới, nhưng không phải job nào cũng nên bị hủy:

- Lint/test/build chưa publish: thường có thể cancel nếu run mới thay thế.
- Security scan: có thể cancel khi artifact không còn là candidate, nhưng giữ report đã hoàn tất.
- Production migration: không cancel giữa transaction hoặc batch không có checkpoint.
- Production rollout: cần policy pause/abort rõ và xác minh controller.
- Data repair: chỉ dừng ở batch boundary đã định nghĩa.
- Approval: có thể expire khi release bị supersede.

Một concurrency group chỉ điều khiển pipeline runner; nó không tự dừng deployment controller hoặc cloud operation đã khởi tạo.

### 10.3. Latest commit không luôn là release nên deploy

Nếu commit mới chỉ cập nhật tài liệu hoặc thay đổi không liên quan service, không nhất thiết hủy một release đã được phê duyệt. Chính sách supersede cần dựa trên branch/ref, path filter, release train và dependency graph.

## 11. GitOps: cancel pipeline không tự hủy reconciliation

Trong GitOps, pipeline thường cập nhật Git repository hoặc tạo Pull Request; controller như Argo CD/Flux quan sát desired state và reconcile cluster độc lập.

~~~text
CI pipeline
    |
    v
Validate / Build / Scan
    |
    v
Update Git desired state
    |
    v
Commit / Merge
    |
    v
GitOps controller observes revision
    |
    v
Reconcile Kubernetes cluster
    |
    v
Health / sync status
~~~

Nếu pipeline bị cancel sau khi commit desired state, GitOps controller vẫn có thể tiếp tục sync. Cancel job chỉ dừng runner, không xóa commit và không đảm bảo cluster quay về revision trước.

### 11.1. Hủy trước khi commit

Nếu pipeline chưa merge/commit desired state, cancel thường chỉ cần dừng job và đóng PR/draft theo policy. Kiểm tra không có bot hoặc workflow khác đã merge thay đổi.

### 11.2. Hủy sau khi commit

Nếu desired state đã commit:

- Xác định commit/revision đã được controller quan sát chưa.
- Kiểm tra sync/reconcile status.
- Xác định resource nào đã được áp dụng.
- Nếu cần rollback, revert commit hoặc tạo commit mới khôi phục desired state.
- Chờ controller reconcile và kiểm tra health.
- Không giả định cancel pipeline sẽ dừng cluster.

### 11.3. Reconciliation là vòng lặp

GitOps controller liên tục so sánh actual state với desired state. Nếu sửa cluster bằng lệnh imperative nhưng Git vẫn chứa cấu hình lỗi, controller có thể đưa cluster trở lại trạng thái lỗi. Rollback bền vững cần sửa desired state trong Git theo đúng quy trình.

### 11.4. Sync wave và hook

Nếu deployment dùng sync waves hoặc hooks:

- Xác định hook nào đã chạy.
- Kiểm tra Job/Hook có side effect hay không.
- Xác định resource nào đã apply trước khi cancel.
- Không rerun hook không idempotent.
- Dùng hook delete policy và operation ID phù hợp.
- Verify trạng thái từng wave trước khi resume.

## 12. Resume deployment trên Kubernetes

Kubernetes controller có thể tiếp tục reconcile desired state sau khi client/pipeline bị ngắt. Cần phân biệt rollout controller với CI job.

### 12.1. Kiểm tra trước khi tiếp tục

~~~bash
kubectl -n production get deployment checkout
kubectl -n production rollout status deployment/checkout --timeout=30s
kubectl -n production rollout history deployment/checkout
kubectl -n production get replicasets -l app=checkout
kubectl -n production get pods -l app=checkout -L version
kubectl -n production get events --sort-by=.lastTimestamp
~~~

Nếu rollout vẫn đang tiến triển, pipeline continuation có thể chờ và xác minh thay vì apply lại. Nếu rollout bị kẹt, đọc conditions, events, Pod readiness và image pull errors trước khi quyết định.

### 12.2. Pause và resume Deployment

Trong môi trường không bị GitOps controller quản lý trực tiếp hoặc khi thao tác đã được điều phối qua desired state:

~~~bash
kubectl -n staging rollout pause deployment/checkout
kubectl -n staging rollout status deployment/checkout --timeout=30s
kubectl -n staging rollout resume deployment/checkout
kubectl -n staging rollout status deployment/checkout --timeout=300s
~~~

Pause dừng tiến trình rollout của Deployment controller; nó không tự dừng request đang chạy, không chuyển traffic về phiên bản cũ và không tự rollback. Resume cho controller tiếp tục tiến trình dựa trên Pod template hiện tại.

Nếu GitOps quản lý Deployment, thao tác imperative pause/resume có thể bị controller reconcile lại. Thực hiện qua desired state hoặc quy trình được phép của tổ chức.

### 12.3. Rollback khi không thể resume

~~~bash
kubectl -n production rollout history deployment/checkout
kubectl -n production rollout undo deployment/checkout --to-revision=12
kubectl -n production rollout status deployment/checkout --timeout=300s
~~~

Revision 12 chỉ là ví dụ. Xác minh revision/image digest và compatibility trước khi rollback. Trong GitOps, thay desired state trong Git thay vì chỉ dùng rollout undo trên cluster.

### 12.4. Pipeline status phải phản ánh cluster status

Nếu job deploy timeout nhưng Deployment đã đạt Available, continuation nên reconcile kết quả và ghi deployment stage thành SUCCEEDED với bằng chứng. Không chạy lại lệnh deploy chỉ để làm pipeline xanh nếu trạng thái đích đã đúng.

## 13. Database migration và job có side effect khi bị gián đoạn

Migration và data repair là các bước cần quy tắc đặc biệt.

### 13.1. Migration ledger

Mỗi migration cần ID/version và trạng thái được lưu bền vững. Khi pipeline gián đoạn:

- Kiểm tra migration ledger.
- Kiểm tra DDL/data state thực tế.
- Xác định transaction đã commit hay chưa.
- Kiểm tra lock hoặc migration process còn chạy.
- Xác định migration có thể retry hay cần recovery.
- Chỉ resume khi precondition/postcondition rõ.

Không chạy lại SQL chỉ vì CI job được đánh dấu failed. Job có thể đã thực thi migration thành công nhưng mất kết nối trước khi nhận kết quả.

### 13.2. Batch backfill

Với backfill dài:

- Chia thành batch có checkpoint.
- Lưu last processed key/watermark.
- Dùng điều kiện update idempotent.
- Có giới hạn tốc độ và pause boundary.
- Lưu số record thành công/thất bại.
- Reconcile sau khi resume.
- Không bỏ qua batch chỉ vì checkpoint đã ghi nếu transaction chưa commit.

### 13.3. External side effect

Nếu job gọi payment provider, gửi notification hoặc publish event:

- Dùng stable idempotency key.
- Lưu operation state trước/sau call.
- Nếu timeout, đánh dấu UNKNOWN.
- Query hệ thống đích trước retry.
- Không tạo key mới cho cùng logical operation.
- Ghi audit cho replay/manual recovery.

Cancel không thể thu hồi side effect đã được hệ thống ngoài chấp nhận.

## 14. Retry policy, timeout và backoff

Retry chỉ dành cho lỗi có khả năng tạm thời. Một policy tốt xác định:

- Loại lỗi được retry.
- Số lần tối đa.
- Exponential backoff và jitter.
- Timeout cho từng attempt và tổng operation.
- Idempotency requirement.
- Điều kiện chuyển FAILED/UNKNOWN.
- Cách báo alert và yêu cầu can thiệp.

Ví dụ:

~~~text
attempt = 1
while attempt <= max_attempts:
    result = execute_idempotent_operation()

    if result == SUCCESS:
        record_success()
        stop

    if result == PERMANENT_FAILURE:
        record_failure()
        stop

    if result == UNKNOWN:
        reconcile_target_state()
        if still_unknown:
            stop_and_escalate

    wait(min(max_delay, base_delay * 2^(attempt - 1)) + jitter)
    attempt += 1
~~~

Không retry vô hạn các lỗi validation, permission denied hoặc schema mismatch. Những lỗi này cần sửa input/config/policy trước khi chạy lại.

### 14.1. Timeout ở nhiều lớp

Tách rõ:

- Step timeout.
- Job timeout.
- Workflow/run timeout.
- Deployment progress deadline.
- Cloud API request timeout.
- Database statement/transaction timeout.
- Approval expiry.
- Lock lease expiry.

Nếu job timeout trước operation phía ngoài, trạng thái có thể UNKNOWN. Nếu lock lease hết hạn trong khi deployment vẫn chạy, run khác có thể bắt đầu đồng thời. Các timeout phải được thiết kế cùng nhau.

### 14.2. Không nhầm retry với rerun

Retry có thể chạy lại cùng operation key và cùng input. Rerun có thể tạo run ID mới nhưng vẫn cần tham chiếu release ID cũ nếu đang tiếp tục release. Hãy giữ logical operation identity ổn định xuyên các attempt.

## 15. Bảo toàn log, artifact và bằng chứng khi cancel

Khi cancel, không xóa ngay mọi thứ liên quan đến run. Cần giữ đủ bằng chứng để điều tra và tiếp tục.

Nên lưu:

- Run/job/step ID và trạng thái cuối.
- Commit SHA và workflow definition revision.
- Artifact digest và provenance.
- Test/scan reports.
- Deployment revision và cluster events.
- Config/secret version reference không nhạy cảm.
- Migration ledger/checkpoint.
- Approval record.
- Operation IDs và external references.
- Cancel reason, actor và timestamp.

Workspace tạm có thể cleanup sau khi artifact/report đã được lưu. Secret/credential session cần revoke hoặc hết hạn theo policy. Không giữ credential trong log hoặc checkpoint.

## 16. Runbook khi pipeline bị gián đoạn

### Bước 1 — Phân loại nguyên nhân

- User cancel.
- Superseded bởi commit/release mới.
- Runner/agent lost.
- Step/job/workflow timeout.
- Approval expired/rejected.
- Dependency outage.
- Deployment controller/GitOps reconcile vẫn đang chạy.

Ghi run ID, commit SHA, release ID, environment và bước cuối cùng được xác nhận thành công.

### Bước 2 — Xác định side effect đã xảy ra

- Artifact đã build/publish chưa?
- Config/manifest đã commit chưa?
- GitOps controller đã sync chưa?
- Migration đã commit chưa?
- Traffic đã thay đổi chưa?
- External API đã nhận request chưa?
- Job/message đã ACK chưa?
- Approval có còn hợp lệ không?

Nếu không xác định được kết quả, đánh dấu UNKNOWN và reconcile với hệ thống đích.

### Bước 3 — Chọn cancel, resume hay rerun

- Cancel nếu release không còn hợp lệ hoặc có nguy cơ an toàn.
- Resume nếu checkpoint/input/approval vẫn hợp lệ và trạng thái đích đã được kiểm tra.
- Retry nếu lỗi transient và operation idempotent.
- Rerun stage phụ thuộc nếu source/config/toolchain thay đổi.
- Tạo run mới nếu commit hoặc release identity thay đổi.

### Bước 4 — Kiểm tra môi trường đích

- Cluster/namespace/region có khỏe không?
- Deployment/ReplicaSet/Pod đang ở version nào?
- GitOps sync status và desired revision là gì?
- Database migration ledger ra sao?
- Queue lag/DLQ và external operation state thế nào?
- Concurrency lock có owner hợp lệ không?

### Bước 5 — Tiếp tục có kiểm soát

- Khôi phục đúng artifact digest.
- Chạy lại preflight.
- Revalidate approval và policy.
- Acquire deployment lock.
- Resume từ checkpoint hợp lệ.
- Theo dõi health và ghi stage result.
- Giải phóng lock khi kết thúc hoặc chuyển giao owner an toàn.

### Bước 6 — Đóng run cũ

Ghi CANCELED/SUPERSEDED/FAILED/TIMED_OUT đúng nguyên nhân. Liên kết run tiếp tục với run gốc. Không xóa lịch sử chỉ để dashboard hiển thị một run xanh.

## 17. Bài thực hành: gián đoạn pipeline giữa publish và production deploy

### Mục tiêu

- Hủy pipeline ở các stage khác nhau và quan sát trạng thái.
- Phân biệt run canceled với deployment đã dừng.
- Resume từ checkpoint bằng cùng artifact digest.
- Retry operation idempotent.
- Xử lý migration/job có trạng thái UNKNOWN.
- Phối hợp GitOps desired state với continuation pipeline.

### Điều kiện lab

- CI runner hoặc pipeline simulator.
- Git repository thử nghiệm và registry sandbox.
- Kubernetes namespace staging/production mô phỏng.
- GitOps controller nếu có.
- Artifact image có digest bất biến.
- Database sandbox có migration ledger.
- Deployment dashboard và release record.
- Không dùng credential hoặc production environment thật.

### Thực hành A — Cancel trước khi publish

1. Tạo commit và chạy validate/test/build.
2. Cancel khi build chưa hoàn tất.
3. Xác nhận artifact chưa được publish.
4. Chạy lại job build với cùng commit.
5. Ghi run ID mới và xác minh digest artifact.
6. Không reuse report từ build khác.

### Thực hành B — Cancel sau publish, trước deploy

1. Build, scan và publish image.
2. Ghi digest và provenance.
3. Cancel pipeline trước approval/deploy.
4. Resume continuation với cùng release ID/digest.
5. Xác minh không build hoặc ghi đè artifact.
6. Xin approval gắn đúng digest/environment.
7. Deploy staging và kiểm tra health.

### Thực hành C — Runner mất kết nối sau khi apply manifest

1. Pipeline cập nhật desired state hoặc apply Deployment.
2. Giả lập runner mất kết nối trước khi nhận kết quả.
3. Đánh dấu deploy step UNKNOWN.
4. Kiểm tra GitOps sync hoặc Kubernetes Deployment/ReplicaSet.
5. Nếu desired state đã được áp dụng và health đạt, ghi nhận stage thành công.
6. Nếu rollout chưa hoàn tất, chờ/reconcile; không apply một release khác mù quáng.
7. Nếu cần hủy, revert desired state hoặc abort theo controller policy.

### Thực hành D — Migration job timeout

1. Chạy migration có ledger.
2. Giả lập client timeout sau khi database commit.
3. Không chạy SQL lại ngay.
4. Kiểm tra migration ledger và schema/data.
5. Nếu đã hoàn tất, ghi checkpoint và tiếp tục.
6. Nếu dở dang, chạy recovery procedure hoặc retry idempotent.
7. Xác minh không có duplicate hoặc partial state.

### Thực hành E — Supersede bởi commit mới

1. Chạy pipeline cho commit A.
2. Trước production deploy, tạo commit B.
3. Áp dụng concurrency/supersede policy.
4. Cancel run A nếu chưa có side effect cần hoàn tất.
5. Nếu A đã cập nhật GitOps desired state, revert hoặc xử lý theo policy trước khi B deploy.
6. Chạy pipeline B với artifact/digest mới.
7. Xác minh không có hai deployment cạnh tranh cùng environment.

### Nhật ký lab

| Tình huống | Trạng thái run | Trạng thái đích | Hành động | Kết quả |
| --- | --- | --- | --- | --- |
| Cancel trước publish | CANCELED | Chưa có artifact | Rerun build | Build mới |
| Cancel sau publish | CANCELED | Artifact đã có | Resume cùng digest | Không publish trùng |
| Runner lost sau apply | UNKNOWN | Cluster có thể đã đổi | Reconcile | Xác nhận actual state |
| Migration timeout | TIMED_OUT | DB có thể đã commit | Check ledger | Không chạy trùng |
| Commit mới supersede | SUPERSEDED | Run cũ có thể đã commit desired state | Reconcile/revert rồi chạy B | Một release owner |
| Approval expired | WAITING/EXPIRED | Chưa deploy production | Approve lại đúng release | Gate hợp lệ |

Các trạng thái là ví dụ. Trong lab, ghi run ID, commit SHA, image digest, config revision, migration ID, deployment revision, actor và timestamp.

## 18. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Coi Cancel là rollback deployment | Controller vẫn tiếp tục reconcile | Kiểm tra cluster/GitOps và revert desired state nếu cần |
| Rerun toàn pipeline sau timeout | Publish/migration/side effect bị lặp | Reconcile state và resume checkpoint |
| Không lưu artifact digest | Rerun có thể deploy binary khác | Build once, promote many, pin digest |
| Coi job failed là operation chưa chạy | External operation có thể đã thành công | Trạng thái UNKNOWN và query hệ thống đích |
| Retry không có idempotency | Tạo resource/event/giao dịch trùng | Stable operation key và desired-state operation |
| Hủy migration giữa transaction | Schema/data ở trạng thái không rõ | Migration ledger, lock và recovery boundary |
| Reuse approval cho digest khác | Deploy nội dung chưa được duyệt | Approval gắn artifact/config/environment |
| Hai run deploy cùng environment | Release ghi đè lẫn nhau | Concurrency lock/serialization |
| Cancel run cũ nhưng GitOps commit vẫn tồn tại | Controller tiếp tục triển khai release cũ | Revert/update desired state |
| Dùng mutable tag làm checkpoint | Không tái lập artifact | Digest bất biến và provenance |
| Cleanup xóa report/checkpoint | Không thể audit hoặc resume | Retention và cleanup policy |
| Dùng cache làm checkpoint duy nhất | Runner mất là mất trạng thái | Lưu checkpoint bền vững |
| Bỏ qua config/schema khi resume | Candidate chạy với contract không tương thích | Preflight và compatibility gate |
| Coi rollout status là business success | API có thể Ready nhưng nghiệp vụ lỗi | Post-deploy smoke, SLI và business checks |

## 19. Tự kiểm tra kiến thức

1. Phân biệt Cancel, Resume, Rerun và Retry.
2. Vì sao run CANCELED không chứng minh deployment đã dừng?
3. Một checkpoint tốt cần gắn với những input/release identity nào?
4. Khi nào nên rerun job và khi nào nên tạo run mới?
5. Vì sao CI job timeout sau khi gọi cloud API cần trạng thái UNKNOWN?
6. Làm thế nào để bảo đảm retry không tạo artifact hoặc resource trùng?
7. Vì sao approval cần gắn với image digest và config revision?
8. Nếu GitOps desired state đã commit rồi pipeline bị cancel, controller sẽ làm gì?
9. Vì sao imperative rollback trong cluster có thể bị GitOps reconcile ghi đè?
10. Khi nào nên cancel run cũ khi có commit mới?
11. Vì sao migration và data repair cần checkpoint/ledger?
12. Những gì cần kiểm tra trước khi resume production deployment?

**Gợi ý đối chiếu:** (1) cancel dừng run, resume tiếp từ checkpoint, rerun tạo lần chạy mới cho job/stage/run, retry thử lại operation; (2) deployment controller/GitOps có vòng đời độc lập; (3) commit SHA, workflow version, artifact digest, config/manifest revision, environment và kết quả gate; (4) rerun khi input vẫn đúng và operation an toàn, run mới khi release identity thay đổi; (5) server có thể đã thực hiện nhưng response bị mất; (6) immutable digest, stable operation key và reconcile desired state; (7) tránh approve một nội dung khác với nội dung thực deploy; (8) controller tiếp tục reconcile commit đã merge; (9) desired state trong Git vẫn yêu cầu trạng thái cũ; (10) khi run cũ chưa có side effect cần hoàn tất và commit mới thực sự thay thế release; (11) để biết bước nào đã commit và tiếp tục an toàn; (12) actual cluster state, GitOps revision, migration ledger, artifact/config identity, approval, lock và health.

---

**Nguyên tắc vận hành:** hủy một pipeline không đồng nghĩa hủy mọi operation mà pipeline đã khởi tạo. Trước khi retry hoặc resume, đối chiếu trạng thái đích, giữ nguyên release identity và artifact digest, kiểm tra checkpoint/approval/concurrency, rồi chỉ tiếp tục từ bước có thể chứng minh an toàn. Với GitOps, desired state đã commit vẫn được controller reconcile cho đến khi được thay đổi trong Git.
