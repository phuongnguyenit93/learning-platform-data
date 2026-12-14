# Xác minh trạng thái sau triển khai và lưu dấu vết hành động

Triển khai một thay đổi có đặc quyền chưa kết thúc khi API trả về thành công hoặc pipeline chuyển sang màu xanh. Hệ thống đích có thể chưa hội tụ về trạng thái mong muốn, workload có thể chạy với quyền rộng hơn dự kiến, một controller có thể ghi đè cấu hình, hoặc một bước hậu triển khai có thể thực hiện thêm hành động ngoài phạm vi phê duyệt. Với thay đổi có quyền truy cập node, cluster, cloud account, secret, registry hoặc môi trường production, cần xác minh trạng thái thực tế sau triển khai và lưu lại đầy đủ dấu vết của hành động.

Trong `DEVSECOPS_PIPELINE_SECURITY`, mỗi lần triển khai đặc quyền phải nối được bốn phần: **ai hoặc workload nào yêu cầu hành động**, **hành động nào đã được phê duyệt**, **artifact/cấu hình nào đã được áp dụng**, và **trạng thái thực tế sau khi hệ thống xử lý thay đổi**. Dấu vết cần đến từ cả pipeline và control plane/runtime, có thể đối chiếu bằng một deployment ID hoặc correlation ID chung. Log của pipeline một mình không chứng minh được tài nguyên đích đã đạt cấu hình an toàn.

## 1. Vì sao phải xác minh sau triển khai

Triển khai đặc quyền thường thay đổi những thành phần có ảnh hưởng rộng: quyền IAM, RBAC, service account, admission policy, runner permission, network route, firewall, secret access, node configuration hoặc workload chạy privileged. Một thay đổi sai có thể tạo quyền truy cập lâu dài hoặc mở đường di chuyển ngang.

Các tình huống cần phát hiện sau khi deploy:

- API chấp nhận request nhưng controller không hội tụ, rollout bị treo hoặc một phần replica chưa cập nhật.
- Manifest yêu cầu image theo digest nhưng workload thực tế chạy image khác hoặc tag đã bị thay.
- Pod được triển khai nhưng admission mutation hoặc defaulting làm thay đổi security context.
- RoleBinding mới vô tình cấp quyền rộng, hoặc service account cũ vẫn còn quyền không cần thiết.
- Một deployment job tạo thêm credential, runner, user, role hoặc token nhưng không thu hồi sau khi hoàn tất.
- Cloud resource được tạo đúng nhưng network/storage/IAM policy thực tế khác với cấu hình đã review.
- Bước hậu triển khai thực hiện lệnh ngoài change scope hoặc dùng identity khác với identity được phê duyệt.
- Audit log bị thiếu, chậm, ghi sai actor hoặc không thể liên kết với pipeline run.

Xác minh sau triển khai giúp phát hiện chênh lệch giữa trạng thái mong muốn và trạng thái đang chạy, đồng thời cung cấp bằng chứng để điều tra khi có sự cố.

## 2. Phân biệt trạng thái mong muốn, trạng thái được chấp nhận và trạng thái thực tế

Ba trạng thái này cần được ghi riêng:

- **Desired state:** cấu hình hoặc artifact mà change request và pipeline dự định áp dụng.
- **Accepted state:** thay đổi đã được API/control plane chấp nhận hoặc ghi nhận.
- **Observed state:** tài nguyên và workload thực tế sau khi controller, scheduler, runtime và các hệ thống phụ thuộc xử lý xong.

Ví dụ, Kubernetes API chấp nhận Deployment manifest không có nghĩa tất cả Pod mới đã sẵn sàng. Cloud API trả về `200` không có nghĩa IAM propagation đã hoàn tất ở mọi service. Một lệnh `systemctl restart` trả mã `0` không chứng minh tiến trình mới đang chạy đúng binary và đúng quyền.

Chỉ đánh dấu triển khai hoàn tất khi trạng thái quan sát được đáp ứng điều kiện của change. Nếu hệ thống hội tụ bất đồng bộ, chờ theo thời hạn hữu hạn, kiểm tra điều kiện cụ thể và ghi lại timeout/partial state. Không coi “request accepted” là “deployment verified”.

| Lớp | Bằng chứng | Câu hỏi cần trả lời |
|---|---|---|
| Pipeline | Run ID, job, actor, command, exit code | Workflow đã thực hiện bước nào? |
| Control plane | API audit event, resource version, operation ID | Hệ thống đích đã nhận và ghi thay đổi nào? |
| Desired configuration | Commit, manifest/plan digest, approved diff | Nội dung nào đã được duyệt? |
| Runtime | Pod/process/image digest, identity và security context | Điều gì thực sự đang chạy? |
| Security policy | Admission/authorization result, policy version | Quy tắc nào đã cho phép hành động? |
| Operational health | Readiness, health check, service behavior | Thay đổi có hoạt động đúng sau khi triển khai? |

## 3. Định nghĩa trước điều kiện hậu kiểm

Không nên đợi đến sau deployment mới quyết định thế nào là thành công. Mỗi change cần xác định trước các điều kiện có thể kiểm tra và bằng chứng tương ứng.

Một kế hoạch hậu kiểm nên nêu:

- Tài nguyên/cluster/account/environment nằm trong scope.
- Artifact digest, image index hoặc package version cần triển khai.
- Cấu hình bảo mật dự kiến sau thay đổi.
- Quyền đặc quyền được cấp, phạm vi và thời hạn.
- Điều kiện rollout/health cần đạt.
- Các quyền hoặc credential tạm thời phải được thu hồi.
- Audit source phải xuất hiện và trường dữ liệu bắt buộc.
- Timeout, retry limit và người nhận cảnh báo.
- Điều kiện rollback hoặc hành động khắc phục.

Ví dụ, change nâng cấp một deployment có thể yêu cầu: tất cả replica mới Ready; image digest khớp release record; container chạy UID không đặc quyền; không có privileged flag hoặc hostPath mới; service account giữ đúng RBAC; rollout không tạo Pod ngoài namespace dự kiến; audit event có đúng deployment identity và change ID.

Điều kiện phải phù hợp với loại tài nguyên. Không dùng một health check HTTP để kết luận IAM policy an toàn, và không dùng một policy scan tĩnh để chứng minh workload đã chạy đúng image.

## 4. Liên kết hành động với một change/deployment identity duy nhất

Mỗi deployment nên có định danh duy nhất được tạo bởi pipeline hoặc deployment controller. Định danh này giúp liên kết run, approval, artifact, API event, log runtime và hậu kiểm.

Các trường thường dùng:

- `change_id`: ticket/change request hoặc incident reference.
- `deployment_id`: định danh của lần triển khai cụ thể.
- `pipeline_run_id` và `job_id`: run/job tạo yêu cầu.
- `correlation_id` hoặc `trace_id`: giá trị truyền qua các hệ thống liên quan.
- `artifact_digest`: digest của artifact thực tế được triển khai.
- `source_revision`: commit hoặc revision tạo artifact.
- `target`: account/project, cluster, namespace, host group hoặc environment.
- `policy_revision`: policy version dùng để authorize và verify.

Không tái sử dụng một deployment ID cho nhiều lần retry nếu mỗi lần retry có thể tạo tác động riêng. Có thể dùng parent change ID chung và một attempt/deployment ID riêng cho từng lần thực thi. Khi retry, giữ quan hệ giữa các attempt để audit có thể tái dựng thứ tự.

## 5. Xác minh danh tính actor và workload thực hiện

Pipeline log có thể ghi tên người bấm nút, nhưng control plane thường ghi principal hoặc service account đã thực hiện API call. Hai danh tính này cần được nối với nhau.

Ghi nhận tối thiểu:

- Người khởi tạo hoặc yêu cầu triển khai.
- Người phê duyệt change/environment nếu có.
- Workload identity, service account hoặc role được pipeline sử dụng.
- Issuer/audience/subject hoặc principal ID theo nền tảng.
- Session ID, token issuance context hoặc credential reference không chứa secret.
- Runner/agent identity và pool/host thực thi.
- Vai trò được assume và phạm vi quyền tại thời điểm deploy.

Không ghi access token, private key, password hoặc session cookie. Lưu ID của credential/session hoặc claim không nhạy cảm đủ để tra cứu audit. Nếu một người khởi tạo nhưng pipeline dùng workload identity để gọi API, record cần thể hiện rõ cả hai và quan hệ ủy quyền.

## 6. Kiểm tra scope thực tế của hành động đặc quyền

So sánh những gì được yêu cầu với những gì đã thay đổi. Scope có thể được xác định bởi resource IDs, namespace, cloud account, role, repository, environment, node group hoặc danh sách host.

Hậu kiểm nên phát hiện:

- Resource được tạo/sửa/xóa ngoài danh sách phê duyệt.
- Role hoặc binding mới có principal/resource rộng hơn change request.
- Quyền `*`, quyền quản trị hoặc quyền impersonation xuất hiện ngoài dự kiến.
- Secret được đọc hoặc thay đổi bởi identity không nằm trong allowlist.
- Deployment chạm vào cluster/account/environment khác.
- Runner hoặc agent mới được đăng ký nhưng không có owner/expiry.
- Network rule mở thêm nguồn/cổng hoặc đường egress không có trong diff.

Nếu hệ thống tạo tài nguyên phụ tự động, hãy xác định trước các tài nguyên đó và cách nhận diện. Một deployment có thể tạo ReplicaSet/Pod mới theo thiết kế; chúng không phải lúc nào cũng là drift trái phép. Điều quan trọng là phân biệt tài nguyên phát sinh hợp lệ với thay đổi ngoài scope.

## 7. Xác minh artifact thực tế sau triển khai

Trước deploy, release gate có thể xác minh signature, provenance và digest. Sau deploy, cần kiểm tra runtime đang dùng đúng artifact đã được phê duyệt.

Với container:

- Đọc image reference của workload sau admission mutation.
- Xác định digest của image được runtime kéo/chạy, bao gồm image index và platform manifest khi cần.
- So sánh với digest trong release/deployment record.
- Kiểm tra signature/provenance đã xác minh gắn với đúng digest.
- Kiểm tra image không bị thay bằng tag mutable hoặc init/sidecar container ngoài dự kiến.

Với package/binary trên VM hoặc host:

- Xác minh digest file đã cài đặt hoặc package version/build ID theo cơ chế tin cậy.
- Đối chiếu path, owner, mode và nguồn package repository.
- Kiểm tra process đang chạy có dùng binary mới đúng path hay vẫn giữ process cũ.
- Ghi nhận service version và restart/activation result.

Không chỉ kiểm tra manifest hoặc tag. Hãy kiểm tra trạng thái runtime mà nền tảng có thể cung cấp và ghi rõ giới hạn nếu runtime không phơi bày digest chính xác.

## 8. Xác minh security context và đặc quyền của workload

Một deployment đặc quyền có thể làm thay đổi cách workload truy cập host, kernel, metadata service, secret hoặc control plane. Hậu kiểm cần đọc cấu hình hiệu lực sau khi admission/defaulting và controller xử lý.

Với container/Kubernetes, kiểm tra các thuộc tính phù hợp:

- `privileged` và `allowPrivilegeEscalation`.
- `runAsUser`, `runAsGroup`, `runAsNonRoot`.
- Linux capabilities được add/drop.
- Seccomp profile và AppArmor/SELinux profile nếu nền tảng hỗ trợ.
- Host PID/network/IPC namespace.
- HostPath, device mount, runtime socket và volume nhạy cảm.
- Root filesystem writable hay read-only.
- Service account token auto-mount và workload identity.
- Resource limits, process limits và runtime class.

Ví dụ truy vấn trạng thái Deployment/Pod:

```sh
kubectl rollout status deployment/service-api \
  --namespace production --timeout=5m

kubectl get pods --namespace production \
  --selector app=service-api -o wide

kubectl get deployment service-api --namespace production \
  -o jsonpath='{.spec.template.spec.containers[*].image}'
```

Các lệnh này giúp kiểm tra rollout và image reference, nhưng chưa chứng minh toàn bộ cấu hình runtime an toàn. Cần truy vấn Pod spec thực tế, admission result và trạng thái container; lệnh `kubectl` chỉ là một nguồn bằng chứng. Quyền đọc API phải được giới hạn và log đầu ra cần tránh dữ liệu nhạy cảm.

## 9. Xác minh RBAC sau khi thay đổi

Một manifest Role/RoleBinding hợp lệ về cú pháp có thể cấp quyền lớn hơn dự kiến. Sau deploy, đọc trạng thái RBAC đã được lưu trong cluster và so sánh với policy.

Kiểm tra:

- Role/ClusterRole mới hoặc thay đổi rule.
- RoleBinding/ClusterRoleBinding và subject thực tế.
- `verbs`, `resources`, `apiGroups`, `resourceNames` và namespace scope.
- Quyền `get/list/watch secrets`, tạo Pod, exec/attach, port-forward.
- Quyền sửa RoleBinding/ClusterRoleBinding, `impersonate`, `bind` hoặc `escalate`.
- Service account được gắn vào workload và token có được mount hay không.
- Quyền cũ cần thu hồi nhưng vẫn còn tồn tại.

Có thể dùng `kubectl auth can-i` để kiểm tra một quyền cụ thể cho principal, nếu người chạy có quyền impersonation cần thiết. Kết quả phải được diễn giải trong đúng context cluster và namespace. Không cấp thêm quyền impersonation rộng chỉ để chạy hậu kiểm; ưu tiên một audit identity được kiểm soát.

## 10. Xác minh quyền cloud/IAM và credential tạm thời

Cloud deployment có thể tạo hoặc thay IAM role, trust policy, workload identity mapping, instance profile, KMS permission hoặc secret access. Hậu kiểm cần so sánh policy hiệu lực, principal và resource scope.

Đặc biệt kiểm tra:

- Role trust chỉ cho phép workload/repository/ref/environment dự kiến.
- Không có wildcard principal hoặc điều kiện assume role quá rộng.
- Quyền quản trị tạm thời đã hết hạn hoặc bị thu hồi.
- Session/token lifetime và audience phù hợp.
- KMS decrypt/encrypt chỉ cấp cho service cần thiết.
- Secret manager access được giới hạn theo secret/resource cụ thể.
- Deployment job không để lại access key dài hạn hoặc credential trong user data.
- Quyền write registry, sign artifact và deploy không bị gộp ngoài chủ đích.

Không chỉ kiểm tra policy document được lưu trong Git. Đọc policy/role đã được control plane áp dụng và xem audit event cho thao tác assume role, attach policy, create access key hoặc grant permission.

## 11. Xác minh thay đổi network và ranh giới môi trường

Một deployment có thể mở cổng quản trị, thay ingress, thêm egress hoặc kết nối hai network trước đây bị phân tách. Hậu kiểm nên so sánh effective firewall/security group/NetworkPolicy/route với approved diff.

Kiểm tra:

- Nguồn và đích của ingress/egress.
- Port/protocol và CIDR hoặc identity selector.
- Public IP/load balancer exposure.
- Route, peering, transit gateway và subnet association.
- Egress tới metadata endpoint, control plane và service nhạy cảm.
- NetworkPolicy được CNI thực sự enforce.
- TLS/listener và backend target sau thay đổi.
- Không có kết nối chéo môi trường ngoài change scope.

Khi cần active probe, dùng test connection đã được phê duyệt, có giới hạn tốc độ và chỉ nhắm tới endpoint thuộc scope. Không thực hiện scan mạng rộng hoặc thử khai thác trong bước hậu kiểm triển khai nếu chưa có authorization riêng.

## 12. Xác minh secret và credential sau triển khai

Deployment có thể tạo secret version mới, mount credential, đổi workload identity hoặc vô tình để credential tạm tồn tại. Hậu kiểm nên kiểm tra metadata và quyền, không đọc/ghi secret value vào log.

Kiểm tra:

- Secret reference/version được workload sử dụng có đúng change không.
- Secret mới được tạo bởi identity nào và được cấp cho principal nào.
- Không có secret được ghi vào image layer, manifest, annotation, command line hoặc log.
- Credential tạm thời của deploy job đã hết hạn/thu hồi.
- Secret cũ được rotate/revoke nếu change yêu cầu.
- Audit event ghi lại access metadata và actor mà không chứa giá trị bí mật.
- Workload chỉ mount secret cần thiết và không chia sẻ credential không liên quan.

Nếu cần xác minh secret đã cập nhật, dùng version ID, checksum được thiết kế an toàn hoặc một health check chức năng không tiết lộ giá trị. Không in plaintext secret để so sánh.

## 13. Xác minh health và rollout convergence

Một deployment có thể đúng về cấu hình nhưng ứng dụng không hoạt động; hoặc ứng dụng vẫn trả HTTP 200 trong khi workload chạy sai image/quyền. Health verification cần kết hợp trạng thái vận hành và security posture.

Các kiểm tra phổ biến:

- Rollout/controller condition đạt trong timeout.
- Replica mới đủ số lượng và Ready.
- Không có crash loop, image pull error hoặc restart bất thường.
- Readiness/liveness/startup probe phản ánh đúng trạng thái service.
- Service endpoint/load balancer trỏ đến đúng backend.
- Synthetic check chỉ thực hiện hành động an toàn, không ghi dữ liệu thật.
- Metrics/error rate/latency không vượt ngưỡng sau deploy.
- Workload chạy đúng digest và security context dự kiến.

Không dùng một probe thành công làm bằng chứng duy nhất. Một ứng dụng có thể khỏe nhưng chạy với quyền admin; một Pod Ready có thể vẫn dùng image sai. Hậu kiểm cần các assertion độc lập cho health, identity, artifact và privilege.

## 14. Ghi nhận trạng thái trước và sau thay đổi

Để chứng minh điều gì đã thay đổi, lưu snapshot hoặc diff có chọn lọc trước deployment và sau khi hệ thống hội tụ. Snapshot phải đủ để tái dựng cấu hình nhưng không chứa secret value.

Ví dụ dữ liệu trước/sau:

| Thuộc tính | Trước | Sau | Kết quả |
|---|---|---|---|
| Image digest | `sha256:old...` | `sha256:new...` | Đúng digest release |
| Container UID | `10001` | `10001` | Không tăng quyền |
| Privileged | `false` | `false` | Giữ nguyên |
| Service account | `service-api` | `service-api` | Đúng identity |
| RBAC role | `read-config` | `read-config` | Không thêm quyền ngoài scope |
| Secret version | `v12` | `v13` | Đúng rotation request |
| Deployment replicas | `3/3` | `3/3` | Hội tụ |

Đây là dữ liệu minh họa. Trong thực tế, lưu resource UID/version, digest và field cần thiết thay vì chỉ lưu bảng text. Với resource nhạy cảm, snapshot có thể được mã hóa và giới hạn người đọc.

## 15. Lưu dấu vết lệnh và API action

Một record chỉ ghi “deployment succeeded” không đủ để kiểm toán hành động đặc quyền. Cần biết hành động cụ thể đã được thực hiện và nguồn nào xác nhận nó.

Tùy nền tảng, thu thập:

- Pipeline run/job, workflow revision và step name.
- Actor khởi tạo, approver và workload principal.
- Lệnh/operation hoặc API method, resource type/ID và scope.
- Request/operation ID từ control plane.
- Exit code, response status và error code.
- Thời gian bắt đầu/kết thúc và attempt number.
- Change ID, deployment ID, correlation ID.
- Artifact digest, config revision và policy version.
- Kết quả hậu kiểm và link tới report.

Không dựa hoàn toàn vào shell history. History có thể bị tắt, sửa, không flush khi process bị kill hoặc không ghi được lệnh từ SDK/API. Dùng CI step logs cùng audit log của control plane và hệ điều hành. Với thao tác đặc quyền, audit nguồn của nền tảng thường là bằng chứng quan trọng để xác định principal thực sự gọi API.

## 16. Kết hợp pipeline log với control-plane audit

Pipeline log cho biết workflow đã định thực hiện gì; control-plane audit cho biết nền tảng đã ghi nhận hành động nào. Hai nguồn bổ sung cho nhau.

Ví dụ:

- CI log ghi `kubectl apply` chạy thành công.
- Kubernetes audit log ghi principal, verb, resource, namespace, request URI và response code.
- Deployment controller ghi rollout revision và trạng thái replica.
- Runtime inventory ghi image digest và container security context.

Nếu CI log nói đã cập nhật Role nhưng audit log không có event tương ứng, cần điều tra identity, endpoint, log pipeline hoặc việc thao tác được thực hiện qua một kênh khác. Nếu audit log ghi một principal khác, kiểm tra credential delegation và session mapping.

Không mặc định mọi control plane đều ghi đầy đủ request body. Một số hệ thống loại bỏ field nhạy cảm hoặc chỉ ghi metadata. Hãy hiểu mức audit detail của nền tảng và bổ sung evidence từ deployment controller khi cần.

## 17. Thiết kế audit event có cấu trúc

Event có cấu trúc giúp truy vấn và tương quan chính xác hơn log văn bản tự do. Một schema nội bộ có thể gồm:

```json
{
  "event_type": "privileged_deployment.postcheck",
  "event_time": "2026-12-14T12:30:00Z",
  "change_id": "CHG-20481",
  "deployment_id": "dep-7f3a9c",
  "correlation_id": "corr-91d02a",
  "actor": {
    "initiator": "user:release-operator",
    "approver": "user:change-approver",
    "workload_identity": "ci://release/production"
  },
  "target": {
    "environment": "production",
    "cluster": "prod-cluster-a",
    "namespace": "payments"
  },
  "artifact": {
    "reference": "registry.example.internal/payments/api",
    "digest": "sha256:<full-digest>"
  },
  "policy": {
    "revision": "prod-deploy-policy-12",
    "decision": "ALLOW"
  },
  "verification": {
    "rollout": "COMPLETED",
    "artifact_digest_match": true,
    "privilege_posture": "PASS",
    "audit_events_correlated": true
  },
  "result": "VERIFIED"
}
```

Đây là schema minh họa, không phải chuẩn chung. Không đưa token, private key, secret value hoặc dữ liệu cá nhân không cần thiết vào event. Trường actor cần dùng ID ổn định có thể tra cứu; tên hiển thị có thể thay đổi theo thời gian.

## 18. Ghi lại hành động bị từ chối và hành động một phần

Audit không chỉ ghi hành động thành công. Hành động bị từ chối có thể cho thấy policy đang hoạt động hoặc có người thử vượt quyền. Hành động một phần có thể tạo trạng thái nguy hiểm nếu pipeline dừng giữa chừng.

Ghi lại:

- Authorization deny và policy/rule liên quan.
- API call thất bại, timeout hoặc conflict.
- Resource được tạo trước khi một bước tiếp theo thất bại.
- Credential được cấp nhưng không được thu hồi.
- Rollback hoặc compensating action.
- Manual intervention và break-glass.
- Hậu kiểm không chạy hoặc không thể xác minh.

Nếu deployment thất bại sau khi đã tạo một role đặc quyền, không được chỉ đánh dấu pipeline failed rồi kết thúc. Cần xác định role có tồn tại không, có principal nào sử dụng không và có cần thu hồi hay không. Trạng thái cuối phải phản ánh cả phần thay đổi đã thành công lẫn phần chưa hoàn tất.

## 19. Bảo vệ tính toàn vẹn của audit trail

Người thực hiện deployment không nên có quyền xóa hoặc sửa dấu vết do chính hành động của họ tạo ra. Log nên được chuyển tới hệ thống audit tập trung với quyền ghi tách biệt và retention phù hợp.

Các biện pháp:

- Gửi log tới account/project hoặc logging service riêng.
- Dùng identity ghi log chỉ có quyền append/create, không có quyền delete/alter nếu nền tảng hỗ trợ.
- Bật immutable retention/WORM hoặc cơ chế chống sửa tương ứng cho loại log quan trọng.
- Kiểm soát quyền thay đổi audit configuration và log sink.
- Ghi cảnh báo khi audit source ngừng gửi, mất event hoặc có gap bất thường.
- Đồng bộ thời gian giữa runner, control plane, host và log collector.
- Bảo vệ checksum/signature của evidence bundle nếu cần chuyển qua nhiều hệ thống.
- Lưu metadata về nguồn, thời gian ingest và trạng thái parser.

Hash chain hoặc chữ ký có thể giúp phát hiện thay đổi, nhưng không tự chứng minh event gốc là chính xác hoặc đầy đủ. Cần bảo vệ nguồn phát sinh event, cấu hình audit và đường vận chuyển. Không gọi log là “immutable” nếu tài khoản vận hành vẫn có quyền sửa/xóa mà không có kiểm soát.

## 20. Đồng bộ thời gian và thứ tự sự kiện

Để tái dựng chuỗi hành động, timestamp cần có timezone rõ và đồng hồ các hệ thống cần được đồng bộ. Runner, API server, cloud audit service, node và log collector có thể ghi thời gian theo các nguồn khác nhau.

Thực hành:

- Lưu timestamp UTC theo định dạng chuẩn, kèm source timestamp nếu hệ thống có.
- Dùng NTP/time synchronization được quản trị.
- Giữ event ID, request ID và sequence/version của resource khi có.
- Phân biệt event time với ingest time.
- Xử lý sự kiện đến trễ hoặc không theo thứ tự bằng correlation ID và resource version.
- Cảnh báo clock skew vượt ngưỡng vận hành.

Không suy luận thứ tự tuyệt đối chỉ từ timestamp nếu đồng hồ có thể lệch. Kết hợp operation ID, resource version, event sequence và trạng thái trước/sau để xác định quan hệ.

## 21. Giảm thiểu dữ liệu nhạy cảm trong log

Audit cần đủ chi tiết nhưng không nên trở thành nơi lưu secret. Request body, command line hoặc environment có thể chứa token, connection string, secret path hoặc dữ liệu khách hàng.

Trước khi ghi:

- Redact token, password, private key, session cookie và secret value.
- Không ghi toàn bộ environment dump của runner.
- Không log nội dung file secret hoặc Terraform state nhạy cảm.
- Dùng resource ID, secret version hoặc reference thay cho giá trị.
- Giới hạn dữ liệu request body theo loại API và policy.
- Bảo vệ log có thông tin về kiến trúc, account, network và identity.
- Phân quyền truy cập audit theo nhiệm vụ và lưu access log.

Redaction cần được kiểm thử; một regex chung có thể bỏ sót token hoặc xóa nhầm dữ liệu quan trọng. Ưu tiên không đưa secret vào command/log ngay từ đầu. Nếu phát hiện secret đã bị ghi, xử lý như sự cố lộ credential: thu hồi/rotate, giới hạn truy cập log và lưu bằng chứng điều tra.

## 22. Lưu evidence bundle cho mỗi deployment

Một evidence bundle giúp người kiểm toán hoặc responder tái dựng lần triển khai mà không cần ghép thủ công nhiều hệ thống.

Nội dung có thể gồm:

- Change request và approval reference.
- Pipeline run/job metadata và workflow revision.
- Actor/workload identity và credential/session reference đã loại secret.
- Artifact digest, signature/provenance references và SBOM/scan reports.
- Policy revision và decision record.
- Desired configuration digest và approved diff.
- Control-plane audit event IDs.
- Before/after snapshot hoặc normalized diff.
- Runtime verification report và health status.
- Credential/privilege cleanup result.
- Rollback/compensating action nếu có.

Bundle nên có manifest liệt kê tên, loại, digest và nguồn của từng file. Nếu bundle được ký, chữ ký phải xác thực đúng manifest và các thành phần theo quy tắc đã định. Evidence bundle không nên chứa secret value; các reference nhạy cảm cần được bảo vệ bằng access control.

## 23. Xác minh credential tạm thời và cleanup sau deployment

Triển khai đặc quyền nên ưu tiên quyền just-in-time và credential ngắn hạn. Sau khi hoàn tất, pipeline cần xác minh các quyền tạm thời đã hết hạn hoặc bị thu hồi.

Các đối tượng cần kiểm tra:

- OIDC token hoặc cloud session được cấp cho job.
- Temporary role/session và trust relationship.
- Runner registration token, deploy key hoặc bootstrap credential.
- Kubernetes service account token hoặc impersonation grant.
- Temporary firewall rule, maintenance account hoặc elevated group membership.
- Secret version/lease được tạo riêng cho deployment.

Token ngắn hạn có thể tự hết hạn nhưng vẫn cần xác minh TTL và không có credential dài hạn thay thế bị tạo ra. Với quyền được cấp tạm thời qua API, ghi cả request tạo và request revoke/expiry. Nếu cleanup thất bại, tạo incident/finding có owner và giữ trạng thái deployment là `VERIFIED_WITH_REMEDIATION_REQUIRED` hoặc trạng thái tương đương.

## 24. Kiểm tra thay đổi đặc quyền trên Linux/VM

Với máy chủ Linux, hậu kiểm có thể xem user/group, sudoers, file capability, systemd unit và trạng thái process. Chỉ chạy lệnh đọc trong phạm vi được phép và tránh in nội dung secret.

Ví dụ kiểm tra systemd service:

```sh
systemctl show service-api \
  -p User -p Group -p NoNewPrivileges \
  -p CapabilityBoundingSet -p AmbientCapabilities

systemctl is-active service-api
systemctl show service-api -p MainPID -p ExecMainStartTimestamp
```

Các lệnh trên cung cấp một phần trạng thái unit/process. Cần đối chiếu unit file hiệu lực, drop-in, process UID/GID, capabilities và package/binary digest bằng công cụ phù hợp. Không chỉ xem file cấu hình trong repository vì host có thể có override tại runtime.

Đối với sudoers hoặc quyền nhóm:

- Kiểm tra file được quản lý và quyền file/owner.
- Xác minh syntax bằng công cụ phù hợp trước khi áp dụng.
- Đối chiếu effective privilege của account liên quan.
- Kiểm tra audit event cho thay đổi group/sudo rule.
- Xác nhận quyền tạm thời đã được thu hồi.

Không dump toàn bộ `/etc/shadow`, private key hoặc secret store vào evidence. Chỉ ghi metadata cần thiết và kết quả policy.

## 25. Kiểm tra trạng thái Kubernetes sau privileged deployment

Kubernetes có nhiều lớp cấu hình: manifest, admission mutation, controller, Pod spec và runtime. Hậu kiểm cần lấy trạng thái thực tế từ API và runtime inventory.

Một số điểm:

- Deployment/DaemonSet/StatefulSet revision và rollout condition.
- Pod UID, node, owner reference và image digest.
- SecurityContext ở Pod và từng container/init container/ephemeral container.
- ServiceAccount, automount token và RBAC bindings.
- Host namespace, hostPath, device và runtime socket mount.
- Admission policy decision và audit annotations nếu có.
- NetworkPolicy, Service/Ingress và external exposure.
- Secret reference/version, không phải secret value.
- Container restart, readiness và event bất thường.

Ví dụ truy vấn read-only:

```sh
kubectl get deployment service-api -n production -o yaml
kubectl get pods -n production -l app=service-api -o json
kubectl get rolebinding,clusterrolebinding -A -o wide
kubectl get networkpolicy -n production
```

Các lệnh có thể trả dữ liệu cấu hình nhạy cảm hoặc rất lớn; giới hạn output, namespace và quyền đọc. Không lưu nguyên output vào nơi công khai. Cần so sánh các trường liên quan với approved diff và giữ lại resource version/UID để chứng minh snapshot thuộc thời điểm hậu kiểm.

## 26. Kiểm tra cloud resource sau triển khai

Cloud control plane thường cung cấp API audit và resource configuration. Hậu kiểm cần kiểm tra cả operation event và trạng thái cuối của resource.

Ví dụ:

- IAM role/policy attachment và trust relationship đã được áp dụng.
- Security group/firewall rule có đúng source, port và target.
- Bucket/database/volume có access control, encryption và logging đúng policy.
- Load balancer/listener/backend và public endpoint đúng change.
- KMS key policy và quyền sử dụng không mở rộng ngoài yêu cầu.
- Audit log/flow log/monitoring vẫn bật sau thay đổi.
- Resource tags/owner/environment giúp truy nguyên change.

Cloud audit event chứng minh API operation được ghi nhận; resource describe/config API cho biết trạng thái hiện tại. Cần dùng cả hai vì operation có thể thành công rồi bị một controller hoặc người khác thay đổi tiếp. Với eventual consistency, chờ propagation theo timeout có giới hạn và ghi trạng thái nếu chưa hội tụ.

## 27. Kiểm tra drift sau khi deployment hoàn tất

Drift có thể xuất hiện ngay sau deployment do controller, automation khác, console change hoặc tác nhân trái phép. Hậu kiểm tức thời xác nhận trạng thái ở một thời điểm; kiểm tra drift định kỳ phát hiện thay đổi về sau.

Thiết kế drift detection:

- So sánh effective state với desired state đã được phê duyệt.
- Phân biệt controller-generated changes hợp lệ với thay đổi ngoài luồng.
- Ưu tiên theo rủi ro: IAM, public exposure, privileged runtime, secret access và audit configuration.
- Tạo finding có resource ID, observed value, expected value và first-seen time.
- Liên kết drift với audit event/actor nếu có.
- Không tự động revert thay đổi có thể là hotfix khẩn cấp trước khi đánh giá tác động.
- Yêu cầu owner xử lý, ghi exception nếu tạm chấp nhận và đưa sửa đổi trở lại source of truth.

Đối với tài nguyên do controller quản lý, so sánh ở đúng lớp. Ví dụ, không so sánh Pod spec với template trước khi admission mutation nếu policy cho phép sidecar injection; hãy xác định các field được phép mutate và kiểm tra phần còn lại.

## 28. Xử lý hậu kiểm không đạt

Nếu một điều kiện hậu kiểm thất bại, pipeline cần phân loại mức độ và quyết định hành động tiếp theo. Không phải mọi lỗi health đều yêu cầu rollback ngay; nhưng sai digest, quyền vượt scope hoặc audit trail mất là vấn đề kiểm soát cần xử lý rõ.

| Phát hiện | Hành động ưu tiên |
|---|---|
| Artifact digest không khớp | Ngăn traffic/activation theo quy trình, giữ bằng chứng và điều tra nguồn artifact |
| Workload chạy privileged ngoài phê duyệt | Cô lập hoặc rollback cấu hình theo runbook; đánh giá khả năng truy cập host |
| IAM/RBAC rộng hơn change scope | Thu hồi quyền dư thừa an toàn, xác định principal đã sử dụng và lưu audit |
| Credential tạm thời chưa thu hồi | Revoke/disable theo quy trình, kiểm tra access event và rotate nếu cần |
| Rollout chưa hội tụ | Giữ deployment ở trạng thái pending/failed, kiểm tra controller và replica |
| Health check lỗi nhưng posture đạt | Đánh giá rollback theo SLO và blast radius |
| Audit event thiếu hoặc actor không khớp | Giữ trạng thái chưa xác minh, kiểm tra logging/identity chain |
| Drift xuất hiện ngoài scope | Tạo security finding, xác định actor và áp dụng containment phù hợp |

Hậu kiểm thất bại không nên bị ghi đè bởi một lần retry thành công mà không lưu attempt trước. Giữ lịch sử để xác định liệu hệ thống từng ở trạng thái không an toàn trong khoảng thời gian nào.

## 29. Rollback và compensating action

Rollback có thể khôi phục cấu hình trước, nhưng không phải lúc nào cũng xóa được tác động đã xảy ra. Nếu một role đã được cấp và credential đã được sử dụng, rollback role không chứng minh không có dữ liệu bị truy cập.

Phân biệt:

- **Rollback:** đưa resource/configuration về revision trước.
- **Compensating action:** thu hồi credential, revoke token, xóa quyền tạm, rotate secret hoặc đóng network path.
- **Incident response:** điều tra access log, xác định dữ liệu/hệ thống bị ảnh hưởng và thực hiện containment.

Trước rollback, xác định dependency và nguy cơ gián đoạn. Với quyền quá rộng, có thể cần thu hồi ngay nhưng phải lưu snapshot và audit evidence trước khi thay đổi nếu việc đó không làm tăng rủi ro. Ghi actor, lý do, thời điểm và kết quả của mỗi hành động khắc phục.

## 30. Bảo vệ runner và deployment agent

Runner thực hiện deployment thường có quyền cao hơn build/test job. Vì vậy, runner và agent cũng là một phần của bằng chứng và ranh giới tin cậy.

Kiểm tra:

- Runner pool/host được phê duyệt và có owner.
- Runner image/version và agent binary đúng baseline.
- Runner được cô lập theo trust domain/environment.
- Job đặc quyền không chạy trên runner dùng chung với workload không tin cậy.
- Credential chỉ được cấp cho job cần và có TTL giới hạn.
- Workspace/cache không được tái sử dụng giữa job untrusted và privileged.
- Runner ephemeral được hủy hoặc reset sau job theo thiết kế.
- Audit log của runner/agent được chuyển về hệ thống tập trung.
- Không có process hoặc service đặc quyền tồn tại sau khi job kết thúc ngoài allowlist.

Nếu runner self-hosted được giữ lâu dài, cần inventory, patching, hardening và kiểm tra drift. Nếu runner ephemeral, vẫn phải lưu metadata về image, host/pool và lifecycle để điều tra.

## 31. Lưu bằng chứng theo thời hạn và quyền truy cập

Evidence của deployment đặc quyền có thể chứa thông tin nhạy cảm về topology, role, resource, image và hành động quản trị. Cần giữ đủ lâu để hỗ trợ điều tra và kiểm toán nhưng giới hạn người đọc.

Retention policy nên xác định:

- Thời hạn giữ pipeline logs, control-plane audit, runtime snapshots và evidence bundle.
- Nguồn nào là authoritative và cách xử lý bản sao.
- Quyền đọc, export, delete và quản trị retention.
- Mã hóa khi lưu/truyền và vị trí lưu theo yêu cầu tổ chức.
- Cách legal hold hoặc incident hold tạm dừng xóa.
- Cách kiểm tra tính toàn vẹn và phục hồi bằng chứng.
- Quy trình xóa hết hạn mà không xóa audit record đang bị giữ cho điều tra.

Không giữ mọi raw output vô thời hạn. Lọc secret và dữ liệu cá nhân, lưu metadata/digest/reference khi phù hợp, đồng thời giữ raw evidence có kiểm soát nếu yêu cầu điều tra đòi hỏi.

## 32. Chỉ số theo dõi chất lượng hậu kiểm và audit

Đo lường giúp phát hiện việc hậu kiểm bị bỏ qua hoặc audit source suy giảm:

- Tỷ lệ privileged deployment có post-deployment verification hoàn tất.
- Tỷ lệ deployment có digest runtime khớp release record.
- Tỷ lệ workload đạt baseline privilege sau khi deploy.
- Số quyền tạm thời chưa được thu hồi sau TTL.
- Tỷ lệ change có correlation ID nối pipeline với control-plane audit.
- Độ trễ từ hành động đến khi audit event được ingest.
- Số event thiếu actor/resource/change ID hoặc bị parse lỗi.
- Tỷ lệ deployment có before/after snapshot và evidence bundle.
- Số drift nghiêm trọng và thời gian xử lý.
- Tỷ lệ hậu kiểm fail/partial/unknown và thời gian giải quyết.

Không tối ưu bằng cách giảm số finding hoặc đánh dấu hậu kiểm hoàn tất sớm. Theo dõi riêng coverage, freshness, audit ingestion lag và tỷ lệ evidence thiếu sẽ phản ánh chất lượng kiểm soát tốt hơn.

## 33. Ví dụ quy trình hậu kiểm có kiểm soát

Pseudocode dưới đây mô tả một luồng sau khi deployment controller đã nhận yêu cầu:

```text
deployment = load_deployment_record(deployment_id)
assert deployment.approval_status == APPROVED

events = collect_control_plane_events(
    correlation_id=deployment.correlation_id,
    target_scope=deployment.approved_scope
)
verify_actor_and_workload_identity(events, deployment.approved_identity)
verify_operations_within_scope(events, deployment.approved_diff)

observed = read_runtime_and_resource_state(deployment.target)
assert observed.artifact_digest == deployment.approved_artifact_digest
assert observed.privilege_posture satisfies deployment.security_baseline
assert observed.permissions_within(deployment.approved_permissions)
assert observed.rollout_complete

cleanup = verify_temporary_credentials_and_privileges_revoked(deployment)
audit = verify_required_audit_events_ingested(events, deployment)

if all_checks_pass(observed, cleanup, audit):
    record_result("VERIFIED", deployment, observed, events)
else:
    record_result("NOT_VERIFIED", deployment, observed, events)
    trigger_remediation_or_rollback_policy(deployment)
```

Đây là pseudocode, không phải API của một sản phẩm. Các assertion cần được ánh xạ vào dữ liệu thực tế của control plane/runtime. `all_checks_pass` phải trả trạng thái unknown nếu một nguồn bắt buộc không truy cập được; không mặc định thiếu dữ liệu là pass.

## 34. Checklist trước khi đóng một privileged deployment

Trước khi đóng change hoặc đánh dấu deployment đã xác minh, hãy xác nhận:

- [ ] Có change ID, deployment ID và correlation ID duy nhất.
- [ ] Initiator, approver, workload identity, runner và session context được ghi nhận.
- [ ] Artifact digest/source revision khớp release record và runtime.
- [ ] Control-plane audit event khớp principal, operation, resource và scope đã phê duyệt.
- [ ] Desired state, accepted state và observed state được phân biệt.
- [ ] Rollout/controller đã hội tụ trong timeout và health checks đạt.
- [ ] Security context, capabilities, mounts, service account và RBAC đáp ứng baseline.
- [ ] IAM, network, storage và secret access không rộng hơn change scope.
- [ ] Credential, role, token hoặc quyền tạm đã hết hạn/thu hồi.
- [ ] Không có resource hoặc action ngoài scope chưa được giải thích.
- [ ] Before/after snapshot hoặc diff đã được lưu và bảo vệ.
- [ ] Audit event có thể truy vấn bằng correlation ID; không có gap chưa xử lý.
- [ ] Log đã loại secret và dữ liệu nhạy cảm không cần thiết.
- [ ] Evidence bundle có manifest/digest/reference và retention phù hợp.
- [ ] Drift hậu triển khai được kiểm tra hoặc có lịch kiểm tra tiếp theo.
- [ ] Nếu hậu kiểm không đạt, remediation/rollback/incident record có owner và trạng thái rõ.

## 35. Nguyên tắc áp dụng

Chỉ đánh dấu privileged deployment hoàn tất sau khi trạng thái thực tế đáp ứng các điều kiện đã phê duyệt. Đối chiếu desired state với trạng thái control plane và runtime; xác minh artifact digest, privilege posture, RBAC/IAM, network, secret access, health và việc thu hồi credential tạm. Gắn mọi hành động với change ID, deployment ID và correlation ID để nối pipeline logs, control-plane audit, runtime evidence và approval.

Lưu dấu vết cả thành công, thất bại, bị từ chối, retry và hành động một phần. Bảo vệ audit trail khỏi sửa/xóa, đồng bộ thời gian, giới hạn dữ liệu nhạy cảm và giữ evidence theo retention policy. Nếu audit thiếu, scope lệch, artifact sai hoặc hậu kiểm không hoàn tất, trạng thái phải là chưa xác minh và cần remediation phù hợp. Cách làm này giúp tổ chức chứng minh không chỉ rằng pipeline đã gửi một yêu cầu triển khai, mà còn rằng đúng hành động được phép đã xảy ra và hệ thống thực tế vẫn nằm trong ranh giới bảo mật đã định.
