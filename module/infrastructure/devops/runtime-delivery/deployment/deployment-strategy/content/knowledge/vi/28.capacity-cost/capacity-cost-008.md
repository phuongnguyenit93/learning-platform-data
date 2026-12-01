# Kiểm soát tài nguyên thử nghiệm còn sót sau triển khai bị hủy

> **Chương:** Năng lực và chi phí  
> **Mô-đun:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY  
> **Phạm vi:** nhận diện tài nguyên tạm được tạo trong quá trình deploy/test nhưng còn tồn tại sau khi pipeline bị cancel, timeout hoặc abort; thiết kế ownership, tagging, TTL, cleanup idempotent, orphan detection và kiểm soát chi phí trên Kubernetes/cloud mà không xóa nhầm tài nguyên dùng chung hoặc dữ liệu cần lưu.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao hủy deployment không đồng nghĩa mọi tài nguyên thử nghiệm đã được thu hồi.
2. Inventory tài nguyên được tạo bởi từng release, pipeline run và ephemeral environment.
3. Thiết kế nhãn ownership, expiration, cost center và retention class để truy vết.
4. Phân biệt tài nguyên tạm, tài nguyên dùng chung, dữ liệu cần lưu và tài nguyên production.
5. Thiết kế cleanup theo thứ tự dependency, có thể chạy lặp lại và chịu được retry.
6. Xử lý cancellation, timeout, abort, runner crash và cleanup job thất bại.
7. Dùng TTL controller/janitor để phát hiện và thu hồi tài nguyên mồ côi.
8. Kiểm soát Kubernetes namespace, workload, Service, Ingress, PVC, snapshot và cloud resource.
9. Đo chi phí phát sinh từ tài nguyên còn sót và thiết lập cảnh báo/quota.
10. Xây dựng runbook cleanup an toàn, có audit và cơ chế bảo vệ dữ liệu.

## 2. Vì sao tài nguyên thử nghiệm còn sót sau khi deployment bị hủy?

Một pipeline có thể tạo nhiều tài nguyên trước khi hoàn tất phát hành:

- Namespace hoặc ephemeral environment.
- Deployment, ReplicaSet, Pod, Job và CronJob.
- Service, Ingress, Gateway, load balancer và public IP.
- PVC, PV, disk, snapshot và backup.
- Database/schema/user thử nghiệm.
- Queue, topic, subscription và event source mapping.
- Secret, ConfigMap, IAM role, service account và policy.
- DNS record, certificate và secret sync object.
- Container registry image, build artifact và log storage.
- Cloud network interface, security group, NAT gateway hoặc rule.
- Temporary bucket, object prefix, cache hoặc test dataset.

Việc hủy pipeline có thể xảy ra ở bất kỳ thời điểm nào: trước khi tạo tài nguyên, giữa lúc provisioning, sau khi deploy nhưng trước smoke test, hoặc khi rollout đã chạy một phần. Cleanup step trong pipeline có thể chưa được thực thi nếu runner bị kill, timeout, mất quyền, mất kết nối hoặc process bị crash.

Một lệnh cancel thường chỉ dừng hoặc đánh dấu trạng thái thực thi của pipeline. Nó không đảm bảo mọi API call đã gửi tới cloud provider đều bị hủy. Một request tạo load balancer hoặc disk có thể hoàn tất sau khi pipeline đã dừng; tài nguyên vẫn được tạo dù job không nhận được kết quả.

Vì vậy, cần thiết kế cleanup như một vòng đời tài nguyên độc lập, có inventory và cơ chế thu hồi dự phòng.

## 3. Phân biệt trạng thái pipeline với trạng thái tài nguyên

Không dùng trạng thái pipeline làm bằng chứng duy nhất để quyết định xóa.

| Pipeline state | Resource state có thể gặp | Hành động cần xem xét |
|---|---|---|
| Running | Tài nguyên đang được tạo | Tiếp tục theo dõi owner và dependency |
| Succeeded | Tài nguyên test có thể cần giữ trong thời gian review | Áp dụng TTL/retention theo policy |
| Cancelled | Một phần tài nguyên đã tạo vẫn còn | Chạy cleanup theo inventory |
| Failed | Tài nguyên có thể còn dù bước deploy lỗi | Thu hồi phần ephemeral, giữ evidence cần điều tra |
| Timed out | Provisioning request có thể hoàn tất muộn | Reconcile inventory sau grace period |
| Aborted by rollout gate | Candidate, route và test data có thể còn | Dọn Candidate theo policy và kiểm tra traffic |
| Runner crashed | Không có finally/cleanup callback | Dùng janitor độc lập phát hiện orphan |

Cần phân biệt thêm:

- **Pipeline cancellation:** người dùng hoặc hệ thống yêu cầu dừng workflow.
- **Deployment abort:** release controller dừng promotion và chuyển trạng thái rollout.
- **Resource deletion:** API/provider thực sự xóa tài nguyên.
- **Data cleanup:** xóa dữ liệu hoặc state bên trong resource.
- **Ownership release:** resource được chuyển sang owner khác hoặc trở thành shared resource.

Các hành động này không đồng nghĩa và có thể hoàn tất ở những thời điểm khác nhau.

## 4. Xác định ownership ngay khi tạo tài nguyên

Cleanup chỉ an toàn khi biết tài nguyên thuộc về ai, được tạo cho mục đích gì và ai có quyền thu hồi.

### 4.1. Bộ metadata tối thiểu

Mỗi tài nguyên tạm nên có metadata truy vết nhất quán:

| Metadata | Mục đích | Ví dụ |
|---|---|---|
| app/service | Nhận diện workload | checkout-api |
| environment | Phân biệt production/staging/ephemeral | pr-482 |
| owner/team | Người hoặc nhóm chịu trách nhiệm | team-checkout |
| pipeline_run_id | Liên kết với lần chạy tạo resource | ci-88421 |
| deployment_id/release_id | Liên kết với release | checkout-v42 |
| managed_by | Hệ thống tạo và quản lý | ci-pipeline |
| resource_scope | ephemeral/shared/protected | ephemeral |
| created_at | Thời điểm tạo | timestamp UTC |
| expires_at | Hạn dự kiến thu hồi | timestamp UTC |
| cost_center/project | Phân bổ chi phí | platform-dev |
| retention_class | Chính sách giữ/xóa | short-lived-test |
| cleanup_policy | Cách thu hồi | delete-after-run |

Tên label/key thực tế cần tuân thủ giới hạn của Kubernetes hoặc cloud provider. Dùng annotation/metadata khi giá trị dài hoặc không phù hợp làm label selector.

### 4.2. Ví dụ label và annotation cho Kubernetes

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: checkout-pr-482
  labels:
    app.kubernetes.io/part-of: checkout
    environment: ephemeral
    resource-scope: ephemeral
    managed-by: ci-pipeline
    owner-team: team-checkout
  annotations:
    delivery.example.com/pipeline-run-id: "ci-88421"
    delivery.example.com/release-id: "checkout-v42"
    delivery.example.com/created-at: "2026-11-30T09:00:00Z"
    delivery.example.com/expires-at: "2026-11-30T21:00:00Z"
    delivery.example.com/retention-class: "short-lived-test"
```

Ví dụ chỉ minh họa schema metadata. Các label như environment và resource-scope cần được kiểm soát bằng policy/admission rule để workload không tự gắn nhãn bảo vệ hoặc nhãn owner tùy ý nhằm né cleanup.

### 4.3. Không dựa vào tên resource đơn thuần

Tên có prefix pr-, test- hoặc preview- không đủ chứng minh resource có thể xóa. Tên có thể được tái sử dụng, resource có thể đã được chuyển sang shared, hoặc một môi trường tạm có thể chứa dữ liệu cần giữ.

Trước khi xóa, đối chiếu ít nhất:

- Provider resource ID.
- Owner/project/account/subscription.
- Pipeline run và release ID.
- Tag/label managed-by.
- Thời điểm tạo và expiry.
- Dependency và reference từ resource khác.
- Trạng thái hiện tại của owner.

Nếu metadata thiếu hoặc mâu thuẫn, đưa resource vào hàng chờ review thay vì xóa tự động.

## 5. Phân loại tài nguyên trước khi cleanup

Không áp dụng một chính sách xóa cho mọi loại tài nguyên.

| Nhóm | Ví dụ | Chính sách thường dùng |
|---|---|---|
| Ephemeral compute | Pod, Job, temporary Deployment | Xóa sau khi run kết thúc và hết grace period |
| Ephemeral routing | Candidate Service, test Ingress/route | Drain traffic, xác minh không còn caller rồi xóa |
| Shared platform | Cluster, ingress controller, shared gateway | Không xóa theo pipeline run |
| Stateful test data | PVC, database, bucket chứa test data | Xóa theo retention/data policy riêng |
| Evidence | Logs, traces, test reports, crash dump đã redact | Giữ đủ thời gian điều tra/audit |
| Credential | Temporary secret, IAM role/key | Revoke theo dependency và security policy |
| Cloud network | ENI, security group, temporary LB | Xóa sau khi detach dependency |
| Artifact | Image, package, chart | Retention theo rollback/audit window |

### 5.1. Ephemeral không có nghĩa là có thể xóa ngay

Một namespace test có thể chứa log cần phân tích, dữ liệu tái hiện lỗi hoặc artifact phục vụ review. Cần xác định thời gian lưu evidence và data owner trước khi cleanup.

### 5.2. Shared resource cần ownership riêng

Cluster, namespace dùng chung, gateway, registry, database instance hoặc monitoring stack không nên mang cùng ownership với một pipeline run. Nếu nhiều release dùng chung một resource, pipeline tạo ra resource không có quyền xóa nó khi run bị cancel.

### 5.3. Stateful resource cần policy dữ liệu

PVC, database, bucket và snapshot có thể chứa dữ liệu quan trọng dù môi trường mang tên test. Tách rõ:

- Có thể xóa ngay.
- Chỉ xóa sau retention window.
- Cần approval.
- Phải snapshot/export trước khi xóa.
- Không được xóa tự động.

## 6. Vòng đời tài nguyên tạm

Một vòng đời dễ quản lý gồm các trạng thái:

1. **Requested:** pipeline yêu cầu tạo tài nguyên.
2. **Provisioning:** provider đang tạo resource.
3. **Active:** resource được sử dụng cho test/deployment.
4. **Cancelled/Aborted:** workflow bị hủy hoặc rollout dừng.
5. **Cleanup pending:** resource được đánh dấu cần thu hồi.
6. **Deleting:** cleanup controller đang xóa theo dependency.
7. **Deleted:** provider xác nhận resource không còn tồn tại.
8. **Retained/Transferred:** resource được giữ lại hoặc chuyển owner theo quyết định rõ.

~~~text
Requested
    |
    v
Provisioning ---> Failed/Timed out
    |                    |
    v                    v
  Active             Cleanup pending
    |                    |
    +-- Cancelled -------+
    |                    |
    +-- Aborted ---------+
                         |
                         v
                   Dependency check
                         |
                  +------+------+
                  |             |
                Safe          Blocked
                  |             |
                  v             v
               Deleting      Review/Retry
                  |
                  v
                Deleted

Active / Cancelled
       |
       +--> Retained or transferred (explicit owner decision)
~~~

Resource chỉ được đánh dấu Deleted sau khi provider xác nhận đã xóa. Một API delete trả về operation ID hoặc trạng thái Accepted không nhất thiết có nghĩa tài nguyên đã biến mất hoàn toàn.

## 7. Cleanup phải idempotent và chịu được retry

Một cleanup job có thể chạy nhiều lần vì timeout, retry, webhook trùng hoặc controller restart. Do đó, thao tác cleanup cần idempotent: chạy lại không gây hỏng thêm hoặc xóa nhầm tài nguyên khác.

### 7.1. Nguyên tắc idempotency

- Nếu resource đã không tồn tại, xem đó là trạng thái đã hoàn tất.
- Nếu resource đang xóa, theo dõi operation hiện tại thay vì tạo hành động phá hủy mới.
- Nếu resource có owner khác, dừng và báo conflict.
- Nếu dependency chưa detach, retry có backoff.
- Nếu resource chuyển sang shared/protected, không xóa.
- Lưu trạng thái từng resource để resume sau khi worker crash.
- Mỗi lần cleanup có operation ID và audit record.

### 7.2. Thứ tự dependency

Thường cần thu hồi theo thứ tự ngược với tạo resource, nhưng phải dựa vào dependency graph thực tế.

Ví dụ một môi trường preview:

1. Dừng nhận traffic mới và drain request.
2. Tắt trigger, schedule hoặc event source mapping riêng của môi trường.
3. Dừng Job/worker và đợi in-flight task theo policy.
4. Xóa route/Ingress/Gateway backend riêng.
5. Xóa Service và workload compute.
6. Thu hồi network interface, load balancer và IP sau khi detach.
7. Xử lý PVC/database/bucket theo data retention policy.
8. Thu hồi secret, service account, IAM role và credential tạm.
9. Xóa namespace hoặc resource group cuối cùng nếu phù hợp.
10. Xác minh không còn orphan và ghi kết quả.

Không xóa IAM role hoặc secret trước khi xác nhận resource còn chạy không cần chúng cho quá trình drain/cleanup. Với một số provider, thứ tự xóa phụ thuộc dependency và API cụ thể.

### 7.3. Cleanup có trạng thái

Mỗi resource có thể có record:

| Field | Ý nghĩa |
|---|---|
| resource_id | ID duy nhất của provider |
| owner_run_id | Pipeline run sở hữu |
| cleanup_state | pending/running/blocked/deleted/retained |
| attempt_count | Số lần thử |
| last_error | Lỗi gần nhất đã redact |
| next_retry_at | Thời điểm retry |
| deleted_at | Thời điểm xác nhận xóa |
| reviewer | Người xử lý nếu cần approval |

Không chỉ ghi một dòng “cleanup failed” chung. Cần biết chính xác resource nào thất bại và bước tiếp theo là gì.

## 8. Xử lý cancellation trong CI/CD

Cleanup trong cùng pipeline là lớp thu hồi đầu tiên, nhưng không phải lớp duy nhất.

### 8.1. Luôn có cleanup/finally step

Một pipeline nên có bước cleanup chạy khi job thành công, thất bại hoặc bị cancel nếu hệ thống CI hỗ trợ cơ chế finally/always. Bước này nên gọi cleanup controller bằng pipeline run ID thay vì tự suy đoán danh sách tài nguyên từ log.

Ví dụ pseudocode:

```text
run_id = current_pipeline_run()

try:
    provision_ephemeral_environment(run_id)
    deploy_candidate(run_id)
    run_tests(run_id)
    promote_if_approved(run_id)
finally:
    mark_run_finished_or_cancelled(run_id)
    request_cleanup(run_id)
```

Đây là pseudocode. Một số CI runner bị terminate cứng hoặc mất kết nối nên khối finally không được đảm bảo chạy. Vì vậy phải có TTL janitor độc lập.

### 8.2. Phân biệt cancel và timeout

- Cancel do người dùng: lưu actor và lý do nếu có.
- Timeout: ghi stage và resource operation đang chạy.
- Runner crash: dùng lease/heartbeat để nhận diện run không còn owner.
- Deployment abort: liên kết rollout ID và candidate resource.
- Pipeline retry: không tạo ownership mới cho resource cũ nếu run ID/release ID được tái sử dụng sai cách.

Một pipeline retry nên có attempt ID riêng, đồng thời liên kết với parent run để cleanup đúng tài nguyên của từng attempt.

### 8.3. Không dựa vào shell trap duy nhất

Trap hoặc finally block hữu ích để cleanup nhanh, nhưng không thay thế inventory bên ngoài. Process có thể bị kill -9, host mất điện, runner bị thu hồi hoặc API call vẫn đang chạy ở cloud sau khi process dừng.

Dùng cleanup callback kết hợp janitor/TTL controller để có khả năng phục hồi sau lỗi.

## 9. TTL và Orphan Janitor

TTL cho biết tài nguyên tạm có hạn sử dụng. Janitor là worker/controller định kỳ tìm resource quá hạn hoặc không còn owner hợp lệ và xử lý theo policy.

### 9.1. TTL cần được ghi từ lúc tạo

Không chờ tới lúc hủy mới gắn expiry. Resource nên có expires_at ngay khi provision. Nếu pipeline quên cleanup, janitor vẫn có thể phát hiện.

TTL có thể được gia hạn khi:

- Pipeline vẫn active và heartbeat hợp lệ.
- Owner chủ động gia hạn theo policy.
- Resource được chuyển thành retained/shared với approval.
- Có incident hoặc investigation hold.

Gia hạn cần có owner, lý do và thời hạn mới; không cho phép tài nguyên tự gia hạn vô hạn.

### 9.2. Orphan detection

Một resource có thể được coi là orphan candidate khi:

- Owner pipeline đã terminal hoặc lease/heartbeat hết hạn.
- Resource quá TTL và không có approved extension.
- Không có reference hợp lệ từ release/environment đang hoạt động.
- Tag/label chỉ rõ ephemeral scope.
- Resource không thuộc protected/shared scope.
- Không có legal/data retention hold.
- Dependency graph cho phép cleanup.

Không xóa chỉ vì resource cũ hơn một ngưỡng thời gian. Một môi trường staging dài hạn có thể vẫn đang được dùng; cần kiểm tra owner và state.

### 9.3. Hai pha: detect rồi delete

Đối với resource cloud có chi phí hoặc stateful:

1. Janitor phát hiện candidate.
2. Ghi vào cleanup queue với evidence.
3. Chờ grace period.
4. Kiểm tra lại owner, heartbeat, dependency và protection.
5. Thực hiện dry-run/report.
6. Xóa theo policy tự động hoặc yêu cầu approval.
7. Poll tới khi provider xác nhận deleted.
8. Ghi audit và cập nhật cost inventory.

Hai pha giúp tránh xóa nhầm khi pipeline vừa bị pause hoặc owner đang gia hạn resource.

### 9.4. Lease và heartbeat

Một lease có thể giúp janitor biết môi trường còn được sử dụng:

- Pipeline/controller gia hạn lease theo chu kỳ.
- Lease có owner và expiry.
- Janitor chỉ xem là orphan khi lease hết hạn và quá grace period.
- Nếu heartbeat bị mất tạm thời do network outage, grace period giảm nguy cơ cleanup nhầm.
- Nếu pipeline terminal rõ ràng, cleanup có thể bắt đầu sớm hơn theo policy.

TTL và lease phải có giới hạn tối đa để tránh tài nguyên bị giữ vô thời hạn.

## 10. Cleanup trên Kubernetes

### 10.1. Namespace ephemeral

Một cách cô lập preview environment là tạo namespace theo pull request hoặc pipeline run. Namespace chứa Deployment, Service, ConfigMap, Secret reference, Job và route riêng.

Trước khi xóa namespace:

- Xác nhận label owner/run ID.
- Kiểm tra resource nằm trong namespace.
- Kiểm tra PVC/PV và reclaim policy.
- Kiểm tra external resource do controller tạo như load balancer hoặc DNS.
- Kiểm tra finalizer và operator có cleanup riêng không.
- Lưu logs/test report cần giữ.

Ví dụ lệnh chỉ đọc để inventory namespace có nhãn ephemeral:

```bash
kubectl get namespaces \
  -l environment=ephemeral,managed-by=ci-pipeline \
  --show-labels
```

Kiểm tra resource trong một namespace cụ thể:

```bash
kubectl get all,ingress,configmap,secret,pvc -n checkout-pr-482
```

Lệnh inventory cần quyền đọc phù hợp. Resource types hiển thị bởi `kubectl get all` không bao gồm mọi custom resource hoặc tài nguyên cluster-scoped; cần bổ sung inventory theo operator đang dùng.

### 10.2. Namespace deletion không có nghĩa mọi cloud resource đã biến mất

Xóa namespace có thể kích hoạt controller cleanup Service LoadBalancer hoặc resource do operator tạo. Việc này có thể diễn ra bất đồng bộ và phụ thuộc finalizer/provider. Cần chờ trạng thái xóa hoàn tất và kiểm tra cloud resource inventory sau đó.

Không xóa namespace rồi kết luận load balancer, IP, disk hoặc DNS đã được thu hồi mà chưa xác minh.

### 10.3. PVC, PV và reclaim policy

PVC có thể gắn với PV có reclaim policy:

- `Delete`: PV/storage asset có thể bị xóa khi claim được xóa, tùy provisioner.
- `Retain`: storage asset được giữ lại và cần xử lý thủ công.

Snapshot, volume backup hoặc cloud disk có thể tồn tại độc lập với namespace. Trước cleanup, xác định data classification và policy. Không tự động xóa PVC/PV chỉ vì namespace là ephemeral nếu dữ liệu cần giữ hoặc volume có thể đang được dùng chung.

### 10.4. Job, CronJob và in-flight work

Job bị xóa không nhất thiết đảo ngược side effect đã hoàn tất. Trước khi thu hồi:

- Dừng tạo invocation mới.
- Chờ hoặc hủy worker theo policy.
- Kiểm tra message in-flight và retry.
- Ghi lại trạng thái batch.
- Đối soát side effect có thể đã phát sinh.

Với CronJob, xóa resource trong namespace có thể ngăn lịch chạy tiếp theo nhưng không tự hoàn tác Job đã tạo.

### 10.5. Finalizer và namespace stuck Terminating

Một resource có finalizer có thể giữ trạng thái Terminating cho tới khi controller thực hiện cleanup. Nếu controller lỗi hoặc mất quyền, resource có thể bị kẹt.

Không xóa finalizer một cách mù quáng. Trước tiên xác định controller nào thêm finalizer, external resource nào cần được giải phóng và cách cleanup thủ công an toàn. Force remove finalizer có thể để lại cloud resource mồ côi.

## 11. Cleanup trên cloud provider

Cloud resource thường tồn tại ngoài vòng đời Kubernetes namespace. Cần dùng tag, project/subscription boundary, IaC state và provider inventory.

### 11.1. Resource tags

Gắn tag nhất quán cho:

- Compute instance/container service.
- Load balancer, target group và public IP.
- Disk, snapshot và backup.
- Database/schema/instance.
- Queue/topic/subscription.
- Bucket/object prefix.
- Network interface, security group, NAT và route.
- IAM role/policy/service principal.
- Log group và artifact repository.

Tag cần phản ánh owner, run ID, environment, expiry, cost center và protection class. Với resource không hỗ trợ tag, lưu mapping resource ID trong inventory ledger.

### 11.2. IaC state và destroy

Nếu resource được tạo bằng Terraform hoặc IaC tool khác:

- Dùng đúng workspace/state/backend của environment.
- Kiểm tra plan trước khi destroy.
- Xác minh resource thuộc state và owner run ID.
- Không chạy destroy trên shared state chỉ vì một pipeline con bị cancel.
- Kiểm tra resource ngoài state do provider tạo gián tiếp.
- Lưu plan/audit và xác nhận dependency.

IaC destroy có thể xóa resource trong state nhưng không nhất thiết thu hồi resource ngoài state hoặc external side effect. Ngược lại, resource đã được chuyển owner hoặc import vào state khác không nên bị destroy bởi pipeline cũ.

### 11.3. Resource được tạo gián tiếp

Ví dụ tạo Kubernetes Service type LoadBalancer có thể sinh cloud load balancer, IP, health check và firewall rule. Xóa Service có thể kích hoạt cleanup nhưng không nên mặc định mọi resource phụ đã biến mất ngay.

Một managed database có thể tạo subnet group, security group hoặc backup. Một deployment tool có thể tạo artifact bucket hoặc log group. Cần inventory theo provider API và quan hệ dependency, không chỉ theo manifest gốc.

### 11.4. Region và account

Một ephemeral environment có thể tạo tài nguyên ở nhiều region/account/project. Cleanup phải biết đầy đủ phạm vi đó.

- Ghi region/account/subscription/project vào resource ledger.
- Không chỉ tìm resource trong region mặc định của CLI.
- Xác thực quyền cleanup đúng account.
- Không dùng credential production rộng cho cleanup job nếu có thể cấp role giới hạn.
- Kiểm tra resource đã được replicate hoặc chuyển owner trước khi xóa.

## 12. Bảo vệ dữ liệu và tài nguyên dùng chung

Cleanup tự động cần fail closed khi không chắc ownership.

### 12.1. Những điều kiện phải chặn auto-delete

- Resource có protection label/class.
- Owner hiện tại không trùng pipeline run.
- Resource được nhiều workload tham chiếu.
- Có PVC/database/bucket chứa dữ liệu chưa phân loại.
- Có backup/retention/legal hold.
- Resource thuộc production/shared account.
- Provider không trả đủ thông tin để xác định owner.
- Resource đang có operation/update/attachment.
- Dependency còn active hoặc chưa drain.
- Resource đã được chuyển sang release/environment khác.

Trong các trường hợp này, chuyển sang review queue thay vì cố xóa.

### 12.2. Reference counting và ownership transfer

Một resource có thể bắt đầu là ephemeral nhưng sau đó được giữ lại làm môi trường demo hoặc shared test. Khi chuyển owner:

1. Ghi owner mới.
2. Gỡ liên kết với pipeline run cũ.
3. Cập nhật retention class và expiry.
4. Xác nhận người nhận đã chấp thuận.
5. Đảm bảo cleanup job cũ không còn quyền xóa.
6. Ghi audit transfer.

Nếu nhiều release dùng chung database hoặc test cluster, có thể cần reference count/lease thay vì gắn một owner duy nhất.

### 12.3. Dữ liệu test cũng cần kiểm soát

Test data có thể chứa dữ liệu thật được sao chép hoặc dữ liệu nhạy cảm. Trước khi cleanup:

- Xác định data classification.
- Redact/anonymize theo policy.
- Không ghi payload nhạy cảm vào cleanup log.
- Giữ evidence đã được phê duyệt.
- Xóa dữ liệu theo retention policy và kiểm tra bản sao/backup liên quan.

## 13. Kiểm soát chi phí và phát hiện rò rỉ tài nguyên

Tài nguyên còn sót có thể phát sinh chi phí dù không còn traffic. Một load balancer rỗng, NAT gateway, disk unattached, public IP, database instance hoặc log retention dài có thể tiếp tục tính phí.

### 13.1. Các nguồn chi phí thường bị bỏ sót

| Resource | Vì sao vẫn tốn phí |
|---|---|
| Load balancer | Có thể tính theo giờ và LCU/capacity |
| Public IP/NAT gateway | Có thể tính phí giữ địa chỉ hoặc xử lý data |
| Disk/PVC/snapshot | Storage vẫn tồn tại sau khi Pod bị xóa |
| Database | Instance, storage, backup và I/O tiếp tục tính |
| Queue/topic | Retention, throughput hoặc request |
| Object storage | Dữ liệu, versioning, replication và request |
| Log/trace | Ingest, indexing và retention |
| Container registry | Image/layer cũ chiếm storage |
| Compute | Node/VM/Cloud Run min instances hoặc worker còn chạy |
| Network | Egress, endpoint, NAT và cross-region traffic |

### 13.2. Ước tính chi phí tài nguyên còn sót

Một mô hình đơn giản:

```text
orphan_cost =
  sum(resource_hourly_rate × orphan_hours)
  + storage_cost
  + request_or_data_transfer_cost
  + backup_or_retention_cost
```

Ví dụ minh họa: một load balancer và một disk thử nghiệm còn tồn tại 72 giờ sau khi pipeline bị hủy. Tổng chi phí phụ thuộc region, SKU, kích thước disk, lưu lượng và provider pricing. Khi đo thực tế, dùng billing export/cost API và resource ID thay vì chỉ ước tính theo số lượng resource.

### 13.3. Cost attribution

Mỗi resource tạm cần cost center và run ID để truy ngược chi phí về team/pipeline. Dashboard có thể nhóm theo:

- Service/team.
- Environment.
- Pipeline run/release.
- Resource type.
- Region/project.
- Age/TTL status.
- Cleanup status.
- Monthly cost.

Nếu provider không hỗ trợ tag billing cho một loại resource, dùng resource inventory để ánh xạ ID về owner.

### 13.4. Budget và alert

Đặt guardrail:

- Budget tối đa cho một ephemeral environment.
- Số environment đồng thời theo team.
- TTL mặc định và TTL tối đa.
- Alert resource quá hạn.
- Alert resource không có owner tag.
- Alert chi phí tăng đột biến.
- Quota cho public IP, load balancer, disk và database.
- Automatic cleanup sau grace period với allowlist rõ.

Không chỉ cảnh báo tổng bill cuối tháng; phát hiện orphan theo thời gian giúp giảm chi phí trước khi tích lũy.

## 14. Thiết kế Cleanup Controller/Janitor

Một janitor độc lập có thể chạy định kỳ hoặc nhận event khi pipeline kết thúc. Nó cần inventory, policy engine và provider adapter.

### 14.1. Luồng xử lý

1. Lấy danh sách resource có scope ephemeral.
2. Đọc owner/run ID và expiry.
3. Tra trạng thái pipeline/lease.
4. Bỏ qua resource active hoặc được gia hạn hợp lệ.
5. Đợi grace period cho provisioning operation chưa hoàn tất.
6. Xây dựng dependency graph.
7. Kiểm tra protection/data-retention rule.
8. Tạo dry-run plan.
9. Xóa theo dependency order hoặc đưa vào approval queue.
10. Poll trạng thái provider.
11. Retry lỗi transient với backoff.
12. Ghi audit, cost impact và kết quả.

### 14.2. Phân loại lỗi

| Loại lỗi | Ví dụ | Cách xử lý |
|---|---|---|
| Transient | API timeout, throttling, network error | Retry exponential backoff + jitter |
| Dependency | LB còn target, disk còn attachment | Gỡ dependency rồi retry |
| Permission | Thiếu IAM/RBAC | Dừng, báo owner/platform |
| Ownership conflict | Resource đã chuyển owner | Dừng auto-delete, review |
| Protection | Legal hold, protected tag | Giữ lại và audit |
| Unknown | Không xác định loại resource | Fail closed, manual review |
| Provider accepted | Delete request được nhận nhưng chưa xóa xong | Poll operation/resource state |

Không retry vô hạn với lỗi permission hoặc ownership conflict. Cần giới hạn attempt, dead-letter cleanup item và cảnh báo owner.

### 14.3. Dry-run và allowlist

Trước khi bật auto-delete:

- Chạy inventory-only trong một thời gian.
- Xuất danh sách candidate và lý do.
- Đối chiếu với owner/team.
- Thử cleanup trên sandbox.
- Bật allowlist theo resource type/account/namespace.
- Bật denylist cho production/shared/stateful.
- Tăng phạm vi từng bước.

Cleanup job có quyền xóa rộng là một hệ thống có blast radius lớn. Dùng identity riêng, least privilege và giới hạn account/project/namespace.

### 14.4. Không tin metadata do pipeline không đáng tin tự khai

Một pipeline có thể gắn label ephemeral cho resource không thuộc quyền sở hữu. Admission policy hoặc platform API nên kiểm soát ai được tạo resource với owner/run ID nào. Janitor cần đối chiếu provider resource ID và inventory ledger, không chỉ tin tag do workload tự ghi.

## 15. Ví dụ thiết kế cleanup trong CI pipeline

Một pipeline có thể gọi cleanup controller ở cuối run:

```text
run_id = create_pipeline_run()

try:
    environment = provision_ephemeral(run_id)
    deploy_candidate(environment)
    run_smoke_and_integration_tests(environment)
    record_release_result(environment)
finally:
    request_cleanup(
        owner_run_id = run_id,
        scope = "ephemeral",
        preserve_evidence = true
    )
```

Cleanup controller xử lý danh sách resource đã được đăng ký trong ledger. Pipeline không cần tự xóa từng resource theo tên có thể đoán.

### 15.1. Resource ledger

Một record có thể lưu:

```json
{
  "runId": "ci-88421",
  "environment": "checkout-pr-482",
  "state": "cleanup-pending",
  "resources": [
    {
      "provider": "kubernetes",
      "scope": "cluster-a/production",
      "kind": "Namespace",
      "id": "checkout-pr-482",
      "retention": "ephemeral"
    },
    {
      "provider": "cloud",
      "scope": "project-a/region-1",
      "kind": "LoadBalancer",
      "id": "lb-preview-482",
      "retention": "ephemeral"
    }
  ]
}
```

Đây là JSON minh họa, không phải schema chuẩn của provider. Trong thực tế, resource ID cần là ID duy nhất của provider, không chỉ display name. Tránh lưu secret value trong ledger.

### 15.2. Cleanup sau cancellation

Khi nhận cancel event:

1. Xác thực event và run ID.
2. Kiểm tra pipeline state đã terminal.
3. Đánh dấu cleanup requested.
4. Ngăn pipeline attempt mới dùng environment cũ.
5. Dừng traffic/trigger và xử lý in-flight work.
6. Thực hiện cleanup từng resource.
7. Ghi deleted/retained/blocked.
8. Báo kết quả cho pipeline/audit system.

Nếu cancel event đến hai lần, lần sau phải tiếp tục trạng thái cleanup thay vì bắt đầu một thao tác xóa không kiểm soát.

## 16. Runbook: thu hồi môi trường preview sau khi rollout bị hủy

**Bối cảnh:** pipeline tạo namespace preview cho checkout-api, một LoadBalancer, Ingress, Deployment, Job migration test, PVC test và secret tạm. Canary bị abort sau khi metric error tăng. Runner bị cancel trước khi cleanup step chạy.

### Giai đoạn A — Xác định tài nguyên

1. Ghi pipeline run ID, release ID, cluster, account và region.
2. Tra resource ledger theo run ID.
3. Tìm namespace và cloud resource có ownership tag tương ứng.
4. Kiểm tra resource nào đã được tạo thành công và resource nào còn provisioning.
5. Kiểm tra environment có được giữ lại để điều tra hay không.

### Giai đoạn B — Giữ an toàn traffic và dữ liệu

1. Xác minh Canary weight đã về Stable.
2. Dừng route/trigger mới tới Candidate.
3. Kiểm tra Job/worker và in-flight event.
4. Lưu log, trace, metric và test report cần điều tra.
5. Kiểm tra PVC/database test có data hold hoặc cần snapshot không.
6. Xác nhận không có resource nào được chuyển thành shared.

### Giai đoạn C — Cleanup

1. Đưa namespace vào cleanup pending.
2. Dừng Job/CronJob và drain workload theo policy.
3. Xóa route/Ingress và Service riêng sau khi traffic đã rời Candidate.
4. Xóa Deployment/Pod/ReplicaSet/Job.
5. Thu hồi load balancer/IP/network resource sau khi detach.
6. Xử lý PVC/PV/snapshot theo retention policy.
7. Thu hồi secret và IAM role tạm sau khi không còn dependency.
8. Xóa namespace khi resource cleanup đã được xác nhận.
9. Xác minh cloud resource inventory không còn orphan.
10. Cập nhật ledger và ghi cost estimate.

### Giai đoạn D — Hậu kiểm

- Kiểm tra queue/backlog và side effect đã phát sinh.
- Kiểm tra DNS/certificate/route còn tham chiếu resource đã xóa không.
- Kiểm tra registry/log storage theo retention.
- Ghi nhận cleanup item bị blocked hoặc retry.
- Thông báo owner về resource được giữ lại và lý do.
- Cập nhật TTL/automation nếu cleanup bị bỏ sót.

## 17. Bài thực hành: phát hiện và dọn tài nguyên mồ côi

**Bối cảnh:** một pipeline tạo 5 preview environment trong ngày. Hai run thành công, một run bị cancel, một run timeout khi tạo LoadBalancer và một run bị abort sau Canary analysis. Hệ thống phát hiện còn hai LoadBalancer, ba disk và một IAM role có tag environment=ephemeral.

### Nhiệm vụ

1. Thiết kế resource ledger có run ID, provider resource ID, owner và expiry.
2. Phân loại tài nguyên nào có thể auto-delete và tài nguyên nào cần review.
3. Xác định run nào terminal và run nào có lease còn active.
4. Kiểm tra hai LoadBalancer có còn target/traffic hay không.
5. Kiểm tra ba disk có attachment, snapshot hoặc data retention hold không.
6. Xác định IAM role có được workload khác dùng chung không.
7. Tạo dry-run report với candidate, blocked reason và estimated cost.
8. Xây dựng dependency order để cleanup.
9. Mô phỏng provider API timeout sau khi nhận delete request.
10. Chạy cleanup lần hai để kiểm tra idempotency.
11. Mô phỏng resource được chuyển owner trong lúc janitor chạy.
12. Thiết kế alert cho resource thiếu owner tag hoặc quá TTL.
13. Tính orphan cost theo resource-hour và storage.
14. Ghi audit và báo cáo resource còn được giữ lại.

### Ma trận quyết định cleanup

| Điều kiện | Hành động |
|---|---|
| Ephemeral, owner run terminal, TTL hết, không dependency | Có thể cleanup tự động |
| Pipeline active và lease còn hạn | Giữ |
| Owner đã gia hạn hợp lệ | Giữ tới expiry mới |
| Resource chuyển sang shared owner | Chuyển ownership, không xóa |
| PVC/disk có data hold hoặc chưa rõ dữ liệu | Review/retention, không auto-delete |
| LoadBalancer còn route/traffic | Drain/detach trước, rồi cleanup |
| IAM role có principal khác đang dùng | Không xóa; điều tra dependency |
| Provider delete đang pending | Poll operation, không tạo thao tác phá hủy trùng |
| Không xác định được owner | Fail closed và đưa vào review queue |
| Resource thuộc production/shared scope | Chặn auto-delete |

### Câu hỏi tự kiểm tra

1. **Pipeline bị cancel có đồng nghĩa tài nguyên đã được xóa không?**  
   *Không. Request provisioning có thể hoàn tất sau cancel và cleanup step có thể chưa chạy.*

2. **Vì sao cần janitor độc lập với pipeline?**  
   *Runner có thể crash hoặc bị kill trước finally/cleanup; janitor dùng TTL và inventory để phát hiện orphan còn sót.*

3. **Có thể xóa mọi namespace có tên preview- không?**  
   *Không. Phải xác minh ownership, scope, dependency, data retention và trạng thái owner.*

4. **Xóa namespace có chắc chắn xóa load balancer và disk không?**  
   *Không. Cloud controller, finalizer, reclaim policy và external resource có thể khiến cleanup bất đồng bộ hoặc cần xử lý riêng.*

5. **Cleanup idempotent có nghĩa gì?**  
   *Chạy lại không gây tác dụng phụ mới; resource đã xóa được xem là hoàn tất, conflict hoặc protection được giữ lại để review.*

6. **Khi nào không nên auto-delete?**  
   *Khi ownership không rõ, resource dùng chung, có dữ liệu cần giữ, đang có dependency hoặc thuộc protected/production scope.*

## 18. Checklist kiểm soát tài nguyên thử nghiệm còn sót

**Ownership và inventory**

- [ ] Mỗi resource có owner/team, run ID và release ID.
- [ ] Có environment/resource scope và managed-by metadata.
- [ ] Có created_at, expires_at, cost center và retention class.
- [ ] Resource ID/provider scope được lưu trong ledger.
- [ ] Shared/protected resource được đánh dấu và có policy ngăn xóa.

**Cancellation và lifecycle**

- [ ] Cleanup step chạy trên success/failure/cancel nếu CI hỗ trợ.
- [ ] Có cleanup request độc lập khi runner crash.
- [ ] Pipeline retry có attempt ID và owner mapping rõ.
- [ ] Provisioning operation bất đồng bộ được theo dõi.
- [ ] Cleanup có state machine và audit.

**Janitor và safety**

- [ ] Có TTL và grace period.
- [ ] Có lease/heartbeat cho environment đang hoạt động.
- [ ] Detect và delete là hai pha với dry-run.
- [ ] Cleanup idempotent, retry có backoff và giới hạn attempt.
- [ ] Dependency được drain/detach theo thứ tự.
- [ ] Ownership conflict/unknown resource fail closed.
- [ ] Có allowlist và denylist theo account/project/resource type.
- [ ] Cleanup identity dùng least privilege.

**Kubernetes và cloud**

- [ ] Namespace/workload/route/Job được inventory.
- [ ] PVC/PV/snapshot/reclaim policy được kiểm tra riêng.
- [ ] Finalizer và external controller được xử lý đúng.
- [ ] LoadBalancer/IP/DNS/network resource được xác minh sau deletion.
- [ ] IaC state/workspace đúng trước destroy.
- [ ] Secret/IAM role chỉ revoke khi dependency đã dừng.
- [ ] Tất cả region/account/project liên quan được kiểm tra.

**Chi phí và audit**

- [ ] Có cost attribution theo owner/run ID.
- [ ] Có dashboard tuổi tài nguyên và cleanup status.
- [ ] Có budget/quota/alert cho ephemeral environment.
- [ ] Lưu evidence cần điều tra trước khi xóa.
- [ ] Ghi deleted/retained/blocked cùng lý do.
- [ ] Đo orphan cost và cải thiện TTL/automation.

**Kết luận:** deployment bị hủy chỉ là tín hiệu bắt đầu thu hồi, không phải bằng chứng tài nguyên đã biến mất. Hãy gắn ownership và expiry ngay khi tạo resource, lưu inventory theo provider ID, chạy cleanup idempotent theo dependency và dùng janitor độc lập để xử lý trường hợp runner không hoàn tất. TTL chỉ là điều kiện phát hiện; quyết định xóa còn phải kiểm tra owner, lease, traffic, dependency, dữ liệu và retention. Cleanup an toàn cần fail closed khi không rõ quyền sở hữu, đồng thời đo chi phí resource còn sót để ngăn orphan tích lũy qua nhiều lần phát hành.
