# Cách ly máy chạy và giữ dữ liệu phục vụ điều tra

Runner, build agent và deployment host là những máy thực thi mã và thường được cấp quyền truy cập source code, registry, signing service, secret manager hoặc môi trường triển khai. Nếu một máy chạy pipeline bị xâm nhập, kẻ tấn công có thể đánh cắp credential, sửa artifact, thay đổi log, sử dụng lại workspace/cache hoặc lợi dụng quyền của runner để di chuyển sang hệ thống khác. Cách xử lý vội vàng như xóa runner, reimage host hoặc dọn workspace có thể làm mất bằng chứng cần thiết để xác định phạm vi và nguyên nhân.

Trong `DEVSECOPS_PIPELINE_SECURITY`, ứng phó sự cố trên máy chạy cần đạt hai mục tiêu song song: **ngăn máy tiếp tục gây tác động** và **giữ được dữ liệu đủ tin cậy để điều tra**. Cần cô lập có kiểm soát ở lớp scheduler, network hoặc control plane; thu thập trạng thái volatile và persistent theo thứ tự phù hợp; ghi lại mọi hành động ứng phó; bảo vệ bằng chứng khỏi sửa đổi; và chỉ khôi phục runner sau khi đã xác định nguyên nhân, làm sạch trust boundary và thay credential liên quan.

Không mặc định tắt nguồn hoặc xóa máy ngay khi phát hiện dấu hiệu xâm nhập. Với máy đang hoạt động, RAM, process, kết nối, token tạm thời và dữ liệu trong workspace có thể biến mất khi shutdown. Ngược lại, giữ máy kết nối không kiểm soát có thể cho phép attacker tiếp tục exfiltrate dữ liệu hoặc dùng credential. Quyết định containment phải dựa trên mức độ nguy hiểm, khả năng cô lập network, giá trị của volatile evidence và yêu cầu an toàn vận hành.

## 1. Xác định máy chạy thuộc trust boundary nào

Trước khi cách ly, cần biết máy nào đang bị ảnh hưởng và nó có quyền gì. “Runner” có thể là một VM self-hosted lâu dài, máy vật lý, Kubernetes runner Pod, autoscaling instance, container executor, build farm agent hoặc deployment host. Mỗi loại có lifecycle và cách giữ bằng chứng khác nhau.

Inventory cần thu thập:

- Runner/agent ID, hostname, instance ID, node UID hoặc machine identity.
- Runner group/pool, project/repository được phép sử dụng và trust level.
- Hệ điều hành, image/version, agent version và thời điểm tạo.
- Job/run ID, workflow revision, commit/ref và actor gần nhất.
- Credential/identity có thể được cấp: job token, OIDC role, registry credential, signing permission, deployment role.
- Network path: subnet, security group, firewall, proxy, DNS và các service có thể truy cập.
- Workspace, cache, artifact staging và volume được mount.
- Workload khác có dùng chung host, executor hoặc cache không.
- Log/audit source, retention và nơi lưu evidence.

Không chỉ dựa vào tên hiển thị của runner. Tên có thể bị trùng hoặc thay đổi; hãy dùng ID từ control plane và liên kết với cloud instance/node/resource ID thực tế.

## 2. Nhận diện dấu hiệu máy chạy bị xâm nhập

Sự cố có thể được phát hiện bởi EDR, SIEM, cloud audit, CI provider, registry, secret manager hoặc người vận hành. Dấu hiệu thường gặp:

- Process lạ chạy dưới user runner, service account hoặc quyền root/Administrator.
- Runner kết nối tới domain/IP không nằm trong baseline, nhất là sau job không cần truy cập Internet.
- Shell, script hoặc binary được tải từ nguồn không được phê duyệt.
- Token/secret được đọc hoặc sử dụng ngoài job window.
- Job tạo artifact hoặc sửa workspace sau khi bước build kết thúc.
- Runner đăng ký lại, đổi label/group hoặc nhận job từ project không liên quan.
- Cache thay đổi bất thường hoặc chứa executable không rõ nguồn.
- EDR bị tắt, log agent ngừng gửi, audit configuration bị thay đổi.
- Có hành động assume role, đọc secret, push image hoặc deploy ngoài lịch sử dự kiến.
- Hash của agent, toolchain, image hoặc file hệ thống không khớp baseline.

Một finding riêng lẻ chưa đủ kết luận host đã bị chiếm quyền. Ghi nhận nguồn phát hiện, timestamp, độ tin cậy và các chỉ báo liên quan; sau đó đối chiếu với job, process, identity và network telemetry.

## 3. Mở incident và xác định người chỉ huy ứng phó

Khi có dấu hiệu đáng tin, mở incident theo quy trình của tổ chức và xác định người chịu trách nhiệm điều phối. Sự cố runner có thể ảnh hưởng nhiều repository hoặc environment, vì vậy cần phối hợp security, platform/DevOps, cloud operations, owner của service và nhóm quản lý CI.

Incident record ban đầu nên có:

- Incident ID, người phát hiện và thời điểm phát hiện.
- Runner/host/resource ID và trust domain.
- Alert/evidence ban đầu, nguồn và mức độ tin cậy.
- Job/run, repository, commit/ref và artifact liên quan.
- Quyền/credential mà máy có thể sử dụng.
- Hành động containment đã thực hiện và người phê duyệt.
- Các nguồn log/evidence cần giữ và retention hiện tại.
- Người phụ trách acquisition, custody và quyết định khôi phục.

Không để nhiều người cùng thực hiện thao tác không điều phối trên host. Mỗi hành động có thể thay đổi state; ghi actor, thời điểm, mục đích và kết quả để tránh làm sai lệch timeline.

## 4. Ưu tiên containment nhưng không phá hủy bằng chứng

Containment nhằm giảm khả năng attacker tiếp tục thực thi, truy cập secret hoặc lan sang hệ thống khác. Cần chọn biện pháp ít làm thay đổi evidence nhất mà vẫn kiểm soát được rủi ro.

Thứ tự cân nhắc thường gồm:

1. Ngăn scheduler cấp thêm job cho runner.
2. Tạm dừng hoặc vô hiệu hóa registration/agent identity ở control plane.
3. Chặn network path tới production, secret manager, signing service và registry theo mức độ cần thiết.
4. Thu thập volatile evidence nếu an toàn và có quy trình được phê duyệt.
5. Snapshot disk/volume và thu thập log, metadata từ control plane.
6. Thu hồi/revoke credential có nguy cơ bị lộ từ hệ thống quản trị độc lập.
7. Quyết định giữ host ở trạng thái cách ly, shutdown có kiểm soát hoặc chuyển sang forensic environment.

Nếu attacker đang exfiltrate dữ liệu, phá hoại hoặc thực hiện hành động nguy hiểm, ngăn tác động có thể được ưu tiên hơn việc thu thập toàn bộ volatile state. Ghi lại lý do vì sao chọn biện pháp đó và bằng chứng nào có thể đã mất.

## 5. Dừng nhận job mới từ control plane

Runner cần được ngăn nhận thêm workload ngay cả khi host chưa bị tắt. Với runner pool, có thể disable runner, remove khỏi scheduling group, pause queue hoặc đặt trạng thái maintenance theo tính năng của CI platform.

Trước và sau thao tác, ghi:

- Runner ID và trạng thái ban đầu.
- Project/group/labels/tags hoặc queue mà runner có thể nhận.
- Job đang chạy và job pending được gán.
- Actor thực hiện disable/pause và thời điểm.
- API/control-plane event ID và trạng thái xác nhận.
- Có job nào vẫn tiếp tục chạy trên host sau khi disable hay không.

Disable runner không đồng nghĩa process trên host đã dừng. Nó chỉ ngăn scheduler cấp việc mới theo cơ chế của nền tảng. Cần kiểm tra agent process, executor và child process để xác định trạng thái thực tế. Không xóa registration record trước khi thu thập metadata cần thiết.

## 6. Cô lập network ở lớp hạ tầng

Nếu host bị nghi compromise, network containment thường hiệu quả hơn việc chỉ dừng agent. Ưu tiên kiểm soát từ network control plane hoặc hypervisor/cloud firewall để giảm phụ thuộc vào host có thể đã bị attacker kiểm soát.

Các lựa chọn:

- Chuyển VM/instance sang quarantine security group hoặc subnet.
- Chặn egress tới Internet, SCM, registry, secret manager, signing service và production API.
- Chỉ giữ một đường quản trị/forensic được xác thực và giám sát nếu cần thu thập evidence từ xa.
- Chặn east-west traffic tới runner pool, control plane và workload khác.
- Với máy vật lý, dùng switch/VLAN/NAC hoặc firewall upstream theo quy trình.
- Với Kubernetes node, áp dụng biện pháp ở network/control plane đã được kiểm thử; NetworkPolicy không phải lúc nào cũng kiểm soát được node traffic hoặc host-level process.

Quarantine rule cần có owner, thời điểm, scope và thời hạn review. Không để rule cách ly vô thời hạn mà không có người quản lý. Trước khi thay security group/firewall, lưu cấu hình hiện tại và audit event; sau khi thay, xác minh rule hiệu lực và đường kết nối còn mở.

## 7. Giữ kênh forensic riêng và kiểm soát truy cập

Đôi khi cần truy cập host để thu thập memory, process list hoặc disk evidence. Nếu giữ một kênh quản trị, hãy tách nó khỏi đường truy cập thông thường của runner.

Kênh forensic nên:

- Chỉ cho phép responder được phê duyệt truy cập.
- Dùng identity cá nhân/workload có MFA hoặc strong authentication.
- Không tái sử dụng credential có thể đã bị lộ trên runner.
- Ghi session, command, thời gian và output cần thiết.
- Hạn chế egress và chỉ cho phép destination thu thập evidence.
- Dùng công cụ acquisition từ nguồn tin cậy, đã kiểm tra integrity.
- Không cho host quay lại nhận job trong thời gian forensic.

Nếu không thể đảm bảo kênh quản trị an toàn, cân nhắc thu thập qua hypervisor/cloud provider hoặc snapshot offline. Không đăng nhập bằng credential production thông thường vào một host đang bị nghi kiểm soát.

## 8. Thu thập volatile evidence trước khi mất

Volatile evidence là dữ liệu có thể biến mất khi process dừng hoặc máy reboot/shutdown. Tùy hệ điều hành và sự cố, dữ liệu có giá trị gồm:

- Memory/RAM image hoặc acquisition output được công cụ forensic hỗ trợ.
- Process tree, command line, user/session và loaded modules.
- Network connections, listening sockets, routing và DNS cache.
- Logged-in sessions, open files và mounted volumes.
- Runtime/container state, active job process và executor state.
- Temporary credentials, token metadata hoặc credential cache; không đọc/ghi plaintext secret ngoài quy trình được phê duyệt.
- Kernel/module/driver state, scheduled task và service đang chạy.
- System time, uptime và clock offset.

Thứ tự thu thập phụ thuộc tình huống và công cụ. Việc chạy lệnh trên host sẽ thay đổi một phần state; ghi rõ công cụ, phiên bản, command, operator và thời điểm. Nếu có thể, thu thập qua snapshot/memory acquisition được phê duyệt và lưu output trực tiếp vào evidence store riêng.

Không trì hoãn containment nguy hiểm chỉ để lấy memory. Nếu phải ngắt mạng ngay, ghi lại thời điểm và lý do, sau đó thu thập disk/log còn lại.

## 9. Thu thập disk và volume snapshot

Disk evidence có thể chứa workspace, build output, shell history, package cache, toolchain, agent config, log local, temporary file và dấu vết persistence. Snapshot nên được tạo bằng cơ chế của hypervisor/cloud/storage provider khi có thể, sau khi đánh giá tác động và thứ tự thu thập.

Lưu ý:

- Ghi instance/volume ID, device mapping, filesystem và trạng thái encryption.
- Ghi thời điểm snapshot theo UTC và người yêu cầu.
- Không mount bản gốc read-write trên máy phân tích.
- Tạo working copy từ snapshot và giữ bản evidence gốc bất biến.
- Tính hash cho image/file evidence sau acquisition.
- Ghi rõ snapshot là crash-consistent hay application-consistent nếu nền tảng cung cấp.
- Bảo vệ snapshot bằng IAM/access policy riêng; tránh copy vào bucket dùng chung.
- Nếu có nhiều volume, ghi thứ tự và quan hệ mount để tái dựng.

Snapshot không nhất thiết chứa RAM và có thể không đồng bộ giữa nhiều volume. Ghi rõ giới hạn này trong incident record; không mô tả snapshot disk như bản sao đầy đủ trạng thái máy.

## 10. Khi nào nên shutdown, pause hoặc giữ máy hoạt động

Không có một lựa chọn đúng cho mọi sự cố. Quyết định phụ thuộc mức độ attacker đang hoạt động, nguy cơ exfiltration, yêu cầu bảo toàn volatile evidence, loại host và khả năng cách ly ngoài host.

| Lựa chọn | Khi phù hợp | Tác động cần cân nhắc |
|---|---|---|
| Disable scheduling | Cần ngăn job mới và giữ host chạy để thu thập | Process hiện tại có thể vẫn hoạt động |
| Network quarantine | Cần chặn attacker giao tiếp hoặc truy cập resource khác | Có thể mất kênh quản trị/telemetry nếu rule quá chặt |
| Pause/suspend VM | Cần đóng băng trạng thái trong một số môi trường hỗ trợ | Không phải nền tảng nào cũng bảo toàn mọi volatile state; cần kiểm tra semantics |
| Memory acquisition rồi shutdown | Cần giữ RAM và sau đó bảo vệ disk | Acquisition có thể làm thay đổi memory; cần tool/process chuẩn |
| Graceful shutdown | Cần giảm rủi ro vận hành khi evidence đã thu thập đủ hoặc không thể giữ máy | Mất RAM/process/socket state; một số log được flush khi shutdown |
| Immediate power-off | Tác động đang diễn ra nguy hiểm và không thể cô lập bằng cách khác | Mất volatile evidence và có thể gây filesystem inconsistency |

Không chạy `reimage`, `terminate`, `delete runner` hoặc `clean workspace` như bước đầu mặc định. Chỉ thực hiện sau khi quyết định evidence đã được ghi nhận và người có thẩm quyền phê duyệt.

## 11. Xử lý runner ephemeral và autoscaling

Runner ephemeral thường tự hủy sau job; autoscaler có thể terminate instance khi queue thay đổi. Điều này làm evidence biến mất nhanh nếu không có cơ chế giữ máy.

Khi phát hiện incident:

- Pause autoscaler/scale-down cho instance bị ảnh hưởng theo cơ chế đã phê duyệt.
- Đánh dấu instance/runner ID cần giữ và ngăn tái sử dụng.
- Tách instance khỏi pool nhưng không xóa metadata registration.
- Thu thập instance metadata, boot log, image ID, job ID và lifecycle event.
- Tạo snapshot hoặc forensic copy trước khi cleanup.
- Bảo vệ log từ orchestrator, cloud-init/user-data và provisioning service.
- Xác định các instance khác được tạo từ cùng image/template và cùng job.

Không tắt autoscaler toàn bộ nếu gây ảnh hưởng production mà không đánh giá blast radius. Có thể chỉ quarantine một instance hoặc một pool/label cụ thể. Tuy nhiên, nếu image/template dùng chung có dấu hiệu compromise, cần ngăn scale-out từ image đó và đánh giá toàn bộ instance cùng lineage.

## 12. Xử lý runner trong Kubernetes

Runner có thể chạy dưới dạng Pod, Job, Deployment hoặc controller quản lý pool. Cần xác định cả Pod bị ảnh hưởng lẫn node, service account, namespace, persistent volume và controller đã tạo nó.

Thông tin nên giữ:

- Pod UID, namespace, owner reference, node name và container ID.
- Image digest, init container/sidecar và runtime class.
- Service account, projected token settings và RBAC binding.
- SecurityContext, volume mounts, hostPath và network policy.
- Job/run ID, labels/annotations và event timeline.
- Container logs, node logs, audit events và controller logs.
- PVC/PV, workspace/cache volume và snapshot reference.

Có thể `cordon` node để ngăn scheduler đặt Pod mới lên node, nhưng thao tác này không dừng Pod đang chạy và không cô lập network. `drain` có thể evict Pod và làm mất volatile state; không thực hiện trước khi đánh giá evidence và owner. Cần phối hợp Kubernetes administrator để quarantine node/namespace và giữ log từ control plane.

Ví dụ các lệnh chỉ đọc để ghi nhận inventory ban đầu:

```sh
kubectl get pod -n ci-runners runner-abc -o yaml
kubectl describe pod -n ci-runners runner-abc
kubectl get events -n ci-runners --sort-by=.metadata.creationTimestamp
kubectl get node worker-07 -o yaml
```

Các lệnh trên có thể trả metadata nhạy cảm; lưu output vào evidence store có kiểm soát. Không xóa Pod hoặc PVC để “làm sạch” trước khi thu thập. Nếu Pod đã kết thúc, lấy container logs, node/runtime logs và controller events trước khi retention tự xóa.

## 13. Xử lý máy build dùng chung và workspace/cache chung

Một host dùng chung có thể thực thi job từ nhiều repository hoặc trust level khác nhau. Khi host bị compromise, phạm vi điều tra không dừng ở job đã phát hiện.

Xác định:

- Các job đã chạy trên host trong khoảng thời gian nghi ngờ.
- Repository, branch/ref, commit, actor và workflow của từng job.
- Workspace/cache/artifact có thể được job khác đọc hoặc ghi.
- Credential/secret được expose cho từng job.
- Process tồn tại qua nhiều job hoặc service chạy nền.
- Các runner/agent khác dùng chung image, cache backend, network hoặc service account.

Nếu cache có thể chứa executable hoặc package metadata bị đầu độc, quarantine cache namespace và xác minh artifact được build từ cache đó. Không xóa cache trước khi snapshot/hash nếu nó có giá trị điều tra. Sau containment, tạo cache mới từ nguồn đã xác minh; không tái sử dụng cache cũ chỉ vì job mới chạy trên runner khác.

## 14. Thu hồi credential từ control plane độc lập

Máy chạy bị compromise có thể đã đọc hoặc sử dụng credential được cấp cho job. Thu hồi credential nên thực hiện từ control plane hoặc máy quản trị sạch, không phụ thuộc vào runner bị nghi xâm nhập.

Đánh giá và thu hồi theo mức độ:

- CI job token và runner registration token.
- OIDC trust relationship, cloud session và role assumption.
- PAT/service token hoặc deploy key có thể được đọc trên host.
- Registry push/pull credential.
- Signing key access, KMS permission hoặc signing service identity.
- Secret manager access và secret version mà job có thể đọc.
- Kubernetes service account token và RBAC.
- SSH key, certificate hoặc agent credential.

Không nhất thiết rotate mọi secret trong tổ chức nếu host chỉ có quyền đọc một tập nhỏ. Hãy xác định quyền thực tế, thời gian tồn tại và audit access. Tuy nhiên, nếu không thể xác định token nào đã bị truy cập, cần mở rộng phạm vi rotation theo risk assessment và quy trình incident commander.

## 15. Đánh giá token tạm thời và workload identity

OIDC token hoặc cloud session có thể ngắn hạn nhưng vẫn có giá trị trong thời gian hiệu lực. Nếu attacker có thể đọc token từ process memory, environment hoặc metadata endpoint, họ có thể dùng token từ một host khác.

Kiểm tra:

- Issuer, audience, subject và claims của workload token.
- Thời điểm phát hành, expiry và session duration.
- Role/permission được assume và resource scope.
- API audit event sử dụng principal/session đó.
- Có token exchange hoặc session khác được tạo từ credential bị lộ hay không.
- Trust policy có cho phép workflow/ref ngoài dự kiến không.
- Có thể revoke session hiện tại hoặc chỉ chờ TTL hết hạn.

Không ghi token value vào incident notes. Lưu claim không nhạy cảm, token ID/session ID hoặc reference từ identity provider. Nếu token không thể revoke tức thời, chặn network/API scope và chờ hết hạn theo kế hoạch, đồng thời kiểm tra có credential dài hạn nào được tạo trong thời gian đó.

## 16. Giữ log từ CI provider và control plane

Log trên host có thể bị xóa hoặc sửa bởi attacker. Lấy thêm bằng chứng từ các hệ thống bên ngoài:

- CI job/run logs và job metadata.
- Runner registration, assignment, status và group/label change events.
- Workflow/repository audit log, branch protection và secret access metadata.
- SCM push, tag, pull request, release và permission events.
- Cloud control-plane audit, IAM assume-role và resource API events.
- Registry push/pull/delete, manifest digest và tag mutation events.
- Signing service/KMS request, key usage và attestation issuance.
- Secret manager access, version read/rotation và policy change.
- Kubernetes API audit, scheduler/controller events và node logs.
- EDR/SIEM alerts, DNS/proxy/firewall/flow logs.

Lưu raw event hoặc export có provenance, không chỉ screenshot/dashboard summary. Ghi query/filter, time range, timezone và thời điểm export để có thể tái tạo cách thu thập.

## 17. Xây dựng timeline và xác định cửa sổ ảnh hưởng

Timeline giúp nối hành động của attacker với job, credential và artifact. Bắt đầu từ thời điểm sớm nhất có dấu hiệu đáng tin, không chỉ từ thời điểm alert được tạo.

Timeline nên gồm:

- Job start/end, runner assignment và process start.
- Credential issuance/assumption, secret access và token expiry.
- Network connection, DNS lookup và file creation/modification.
- Source commit/ref, workflow change và artifact build/push.
- Signature/attestation creation và release promotion.
- Deployment request, approval và control-plane action.
- Detection, containment, credential revocation và evidence acquisition.

Chuẩn hóa timestamp UTC nhưng giữ source timestamp và ingest timestamp. Ghi clock skew giữa runner, CI provider, cloud API và log collector. Khi không thể xác định chính xác thời điểm compromise, dùng một khoảng thời gian nghi ngờ và đánh giá mọi job/credential/artifact trong khoảng đó.

## 18. Bảo toàn artifact, cache và output do runner tạo

Artifact được tạo trên runner bị compromise không thể được coi là đáng tin chỉ vì build job kết thúc thành công. Cần quarantine output và xác minh lại nguồn gốc.

Các bước:

- Ghi artifact name, repository, tag, digest, size và upload timestamp.
- Giữ registry audit cho push, overwrite, delete và tag movement.
- Snapshot hoặc copy artifact vào quarantine store có quyền ghi hạn chế.
- Tính digest độc lập và so sánh với registry metadata.
- Lưu provenance, SBOM, scan report, signature và build log liên quan.
- Xác định artifact nào được build trên runner/host trong cửa sổ ảnh hưởng.
- Ngăn promotion/deployment các digest bị nghi ngờ cho đến khi đánh giá xong.
- Nếu cần rebuild, dùng builder/runner sạch và source revision đã xác minh.

Không ký lại artifact nghi bị sửa chỉ để làm verification pass. Nếu phải rebuild, digest mới cần provenance mới; ghi rõ quan hệ với artifact cũ và quyết định quarantine/revoke.

## 19. Giữ dữ liệu workspace, package cache và toolchain

Workspace có thể chứa source checkout, generated file, credential tạm, build script, dependency cache, toolchain và dấu vết persistence. Việc dọn workspace ngay sau incident có thể xóa bằng chứng.

Ưu tiên:

- Ghi path, owner, permission, filesystem và mount metadata.
- Snapshot workspace/volume hoặc copy theo quy trình forensic.
- Tính hash cho file evidence và giữ metadata thời gian.
- Thu thập manifest dependency/cache và toolchain version.
- Lưu shell history, CI script output và temporary file nếu có giá trị.
- Không mở file nghi chứa secret trong công cụ không được bảo vệ; giữ nguyên và xử lý theo quy trình secret evidence.
- Không chạy lại build trong workspace nghi bị compromise.

Sau khi acquisition hoàn tất, làm việc trên forensic copy. Nếu cần phân tích archive hoặc binary, dùng môi trường phân tích cô lập, không mount evidence read-write và không thực thi file nghi ngờ trên máy làm việc thông thường.

## 20. Bảo toàn log và audit trail chống sửa đổi

Log có thể bị attacker xóa khỏi host hoặc thay đổi cấu hình forwarding. Cần xác minh nguồn và tính toàn vẹn của bản log đã thu thập.

Thực hành:

- Export log từ hệ thống tập trung với query/time range được ghi lại.
- Giữ raw format và metadata nguồn; tránh chỉ lưu bản đã format.
- Ghi checksum của file export và manifest evidence.
- Lưu trong bucket/vault có access control tách biệt và retention phù hợp.
- Bật immutable retention/WORM nếu tổ chức có cơ chế hỗ trợ.
- Ghi audit cho mọi lần đọc, export, copy và chuyển giao evidence.
- Kiểm tra log gap, ingestion delay, parser failure và thay đổi audit config.
- So sánh host log với CI provider, cloud audit và network telemetry.

Hash chứng minh file không đổi kể từ khi hash được tạo; nó không chứng minh log chưa bị sửa trước đó. Vì vậy, cần giữ provenance từ nguồn phát sinh và đối chiếu nhiều nguồn độc lập.

## 21. Chain of custody cho bằng chứng số

Chain of custody ghi lại ai đã thu thập, truy cập, sao chép, chuyển giao và phân tích bằng chứng. Điều này giúp chứng minh evidence không bị thay đổi tùy tiện và hỗ trợ quá trình điều tra nội bộ hoặc pháp lý.

Mỗi evidence item cần có:

- Evidence ID duy nhất.
- Mô tả, nguồn, resource ID và phương thức acquisition.
- Người thu thập, người chứng kiến/approver nếu quy trình yêu cầu.
- Ngày giờ UTC, timezone/source clock và vị trí lưu.
- Kích thước, hash algorithm và hash value.
- Trạng thái bản gốc/working copy và quan hệ giữa các bản.
- Mọi lần truy cập, transfer, analysis và thay đổi metadata.
- Công cụ/version, command và kết quả acquisition.
- Giới hạn hoặc lỗi trong quá trình thu thập.

Không ghi đè evidence gốc khi phân tích. Tạo working copy, tính hash trước/sau và ghi rõ thao tác. Nếu acquisition thất bại hoặc file thay đổi trong quá trình copy, giữ cả lỗi và bản thu được; không che giấu sự không hoàn hảo của bằng chứng.

## 22. Ví dụ manifest evidence

Manifest có thể dùng JSON hoặc định dạng nội bộ khác để liệt kê các file bằng chứng. Ví dụ:

```json
{
  "incident_id": "IR-2026-0412",
  "evidence_id": "EV-0007",
  "source": {
    "runner_id": "runner-42",
    "instance_id": "i-example-42",
    "volume_id": "vol-example-7"
  },
  "acquisition": {
    "method": "cloud-volume-snapshot",
    "operator": "responder-17",
    "acquired_at": "2026-12-14T13:00:00Z",
    "tool_version": "provider-api-vX"
  },
  "object": {
    "path": "evidence/runner-42-disk.img",
    "size_bytes": 85899345920,
    "hash_algorithm": "SHA-256",
    "sha256": "<computed-digest>"
  },
  "handling": {
    "original_read_only": true,
    "working_copy": "analysis/runner-42-disk-copy.img",
    "custody_record": "custody/EV-0007.json"
  }
}
```

Đây là schema minh họa. Không dùng ID, timestamp, size hoặc digest giả trong evidence thực tế; các giá trị phải được sinh từ quá trình acquisition. Không đặt secret value trong manifest. Bảo vệ manifest và custody record như evidence, có thể ký hoặc lưu trong hệ thống audit bất biến.

## 23. Tính hash và xác minh bản sao evidence

Hash giúp phát hiện file thay đổi trong quá trình lưu trữ/chuyển giao. Với file lớn hoặc disk image, dùng công cụ được phê duyệt và ghi lại phiên bản, thuật toán, command và thời điểm.

Ví dụ PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath 'E:\Evidence\runner-disk.img'
```

Ví dụ Linux:

```sh
sha256sum /evidence/runner-disk.img
```

Sau khi copy sang evidence vault hoặc forensic workstation, tính hash lại và so sánh. Nếu hash khác, dừng phân tích bản sao đó, kiểm tra quá trình transfer/storage và ghi incident note. Không thay hash gốc bằng hash mới để che sai lệch.

Hash không thay thế access control, encryption, immutable storage hoặc chain of custody. Nếu cần chứng minh nguồn gốc mạnh hơn, dùng chữ ký/attestation của acquisition system và audit event từ control plane.

## 24. Phân loại dữ liệu nhạy cảm trong evidence

Runner có thể chứa source code riêng tư, secret, dữ liệu khách hàng, token, certificate và thông tin kiến trúc. Evidence store cần được bảo vệ tương xứng với mức nhạy cảm của dữ liệu.

Phân loại:

- Public metadata: runner version, OS image ID, job ID không nhạy cảm.
- Internal configuration: network topology, repository names, resource IDs, policy settings.
- Confidential source: source checkout, proprietary binary, build artifact.
- Credential evidence: token cache, private key, secret file hoặc credential material.
- Sensitive operational data: customer data, request payload, production logs.

Giới hạn người truy cập theo nhiệm vụ, mã hóa khi lưu/truyền, bật access audit và đặt retention theo incident/legal requirements. Không copy evidence vào chat, ticket công khai hoặc workspace dùng chung. Nếu cần chia sẻ, tạo bản đã redact hoặc reference có quyền truy cập kiểm soát.

## 25. Xử lý secret được tìm thấy trong máy bị xâm nhập

Nếu acquisition phát hiện token hoặc private key, giữ evidence theo quy trình nhưng không sử dụng credential đó để đăng nhập hoặc xác minh bằng cách gọi API. Ghi metadata cần thiết và xử lý rotation/revocation qua control plane độc lập.

Các bước:

1. Xác định loại credential, owner, scope và nơi phát hành.
2. Xác định job/process nào có thể đọc hoặc sử dụng credential.
3. Thu hồi hoặc rotate theo mức độ và khả năng ảnh hưởng.
4. Tra cứu audit event để xác định việc sử dụng bất thường.
5. Tìm credential copy trong log, artifact, cache, image layer và backup.
6. Quarantine artifact/cache có thể chứa credential.
7. Lưu bằng chứng đã redact cho báo cáo; giữ bản gốc trong vault hạn chế.

Không đưa secret plaintext vào incident timeline hoặc command output. Nếu quy trình pháp lý yêu cầu giữ nguyên credential material, chỉ người được ủy quyền mới xử lý trong evidence vault; không làm giảm biện pháp containment.

## 26. Đánh giá phạm vi ảnh hưởng từ runner tới artifact và deployment

Runner có thể tạo ra output đã được ký hoặc promote, vì vậy cần truy nguyên toàn bộ sản phẩm phát sinh trong cửa sổ nghi ngờ.

Lập danh sách:

- Job/run đã thực thi trên runner.
- Commit/ref/workflow revision và actor tương ứng.
- Dependency, cache và toolchain đã được sử dụng.
- Artifact/image/package digest được tạo hoặc push.
- Signature/attestation/provenance do runner hoặc identity liên quan phát hành.
- Registry tag/manifest có thể bị overwrite.
- Release/promotion và deployment downstream.
- Secret/role/session mà runner có thể truy cập.

Nếu runner có quyền signing, đánh giá mọi chữ ký phát sinh trong thời gian nghi ngờ và trạng thái key/identity. Một chữ ký toán học hợp lệ không chứng minh artifact được build trên host sạch. Có thể cần revoke trust cho signer identity, quarantine digest và rebuild bằng builder đã xác minh.

## 27. Xác định phạm vi lateral movement

Máy chạy có thể truy cập network và credential của các hệ thống khác. Điều tra cần kiểm tra khả năng di chuyển ngang chứ không chỉ file trên runner.

Đối chiếu:

- DNS/proxy/firewall/flow logs để nhận diện kết nối bất thường.
- Cloud audit để tìm role assumption, resource enumeration và API mutation.
- Registry logs để phát hiện pull/push/delete ngoài lịch sử.
- SCM audit để tìm repository access, token creation, branch/tag mutation.
- Secret manager audit để tìm secret read/list/rotation.
- Kubernetes audit để tìm exec, secret access, RBAC changes và Pod creation.
- Signing/KMS audit để tìm signing/decrypt operations.
- Các runner khác dùng chung credential, image, cache hoặc network.

Không kết luận không có lateral movement chỉ vì EDR không phát hiện process lạ. Đối chiếu telemetry nhiều lớp và ghi rõ những nguồn không có hoặc không đủ retention.

## 28. Giữ nguyên hiện trường và tránh làm thay đổi state không cần thiết

Một số thao tác ứng phó vô tình phá hủy hoặc thay đổi evidence:

- Reboot/shutdown trước khi thu thập volatile data.
- Xóa Pod/VM/runner registration làm mất metadata hoặc log.
- Chạy cleanup script, package update hoặc antivirus quarantine trên bản gốc.
- Mở file nghi ngờ bằng công cụ tự động thực thi macro/script.
- Re-run job/build trên workspace cũ.
- Rotate credential bằng cách đăng nhập trực tiếp vào host bị compromise.
- Ghi đè disk snapshot hoặc copy evidence read-write.
- Thay firewall/security group mà không lưu cấu hình trước đó.

Ưu tiên điều khiển từ control plane sạch, lưu snapshot và dùng forensic copy. Nếu cần thực hiện hành động có khả năng thay đổi state, ghi lý do, thời điểm, người thực hiện và tác động dự kiến. An toàn hệ thống vẫn được ưu tiên nếu có nguy cơ đang diễn ra.

## 29. Quyết định khôi phục, rebuild hoặc loại bỏ runner

Không đưa máy trở lại pool chỉ vì alert đã hết hoặc antivirus báo clean. Cần có tiêu chí khôi phục:

- Nguyên nhân compromise đã được xác định hoặc rủi ro tồn dư đã được đánh giá.
- Host/image được rebuild từ baseline tin cậy hoặc đã được forensic clearance theo quy trình.
- Agent, OS, toolchain và dependencies được cập nhật/verify.
- Runner registration/token cũ đã bị thu hồi hoặc rotate.
- Credential có thể bị lộ đã được xử lý.
- Network policy và runner group/labels được kiểm tra.
- Workspace/cache cũ không được tái sử dụng nếu chưa xác minh.
- EDR/logging/monitoring hoạt động và gửi dữ liệu về hệ thống tập trung.
- Owner/security approver chấp thuận đưa runner trở lại.

Với runner ephemeral, thường có thể hủy instance sau khi evidence được giữ và tạo instance mới từ image đã xác minh. Với máy vật lý hoặc host lâu dài, có thể cần rebuild toàn bộ thay vì cố làm sạch từng file nếu không thể chứng minh integrity.

## 30. Rebuild từ nguồn tin cậy và kiểm tra lại trust chain

Sau containment, runner mới phải được tạo từ nguồn đã xác minh. Kiểm tra:

- Golden image/base image có digest và provenance tin cậy.
- Provisioning script, bootstrap package và runner agent có chữ ký/checksum.
- IaC và configuration management revision đã được review.
- Runner identity mới có scope hẹp, TTL và owner.
- Không restore workspace/cache từ host cũ.
- Network egress và secret access đúng allowlist.
- Job permissions, isolation và ephemeral lifecycle đáp ứng baseline.
- Một test job không đặc quyền xác nhận agent hoạt động.
- Một test âm tính chứng minh runner không thể nhận project/environment ngoài phạm vi.

Không copy nguyên cấu hình từ host cũ nếu chưa xác định được attacker có thể sửa gì. Nếu cần khôi phục cache, rebuild cache từ registry/source đã xác minh và tạo digest mới.

## 31. Ghi nhận quyết định và giao tiếp trong incident

Incident record cần tách dữ kiện đã xác minh, giả thuyết và quyết định. Tránh ghi nhận suy đoán như kết luận. Mọi hành động containment hoặc credential revocation nên có owner và thời điểm.

Ghi lại:

- Detection source và confidence.
- Hypothesis về initial access, execution và persistence.
- Evidence ID/hash và chain-of-custody reference.
- Runner/host/job/artifact/credential scope.
- Containment action, approver và kết quả.
- Credential revocation/rotation và audit reference.
- Artifacts/releases bị quarantine hoặc revoke.
- Điều kiện phục hồi và người phê duyệt.
- Các khoảng trống telemetry hoặc evidence bị mất.

Chỉ chia sẻ thông tin theo need-to-know. Không gửi token, private key, raw memory dump hoặc source code nhạy cảm qua kênh không được phê duyệt. Nếu incident ảnh hưởng nhiều nhóm, cung cấp trạng thái và tác động đã xác minh thay vì phát tán raw evidence.

## 32. Checklist containment máy chạy

Khi xác định runner/agent có dấu hiệu compromise, hãy xác nhận:

- [ ] Incident ID, incident commander và người phụ trách evidence đã được chỉ định.
- [ ] Runner/host/instance/node ID và trust boundary đã được xác định.
- [ ] Job đang chạy, queue, repository, commit/ref và actor đã được ghi lại.
- [ ] Scheduler đã ngăn cấp job mới cho runner bị ảnh hưởng.
- [ ] Network containment được áp dụng ở lớp phù hợp và có audit.
- [ ] Kênh forensic nếu giữ lại được xác thực và giám sát.
- [ ] Quyết định về volatile evidence, pause/shutdown được ghi rõ.
- [ ] Credential/token có thể bị lộ đã được đánh giá và revoke/rotate từ control plane sạch.
- [ ] Runner không thể tiếp tục truy cập signing, secret manager hoặc production ngoài phạm vi cần thiết.
- [ ] Autoscaler/controller không tự xóa hoặc tái sử dụng máy bị ảnh hưởng.
- [ ] Các runner/host dùng chung image, cache, identity hoặc network đã được đánh giá.
- [ ] Hành động containment và trạng thái thực tế đã được xác minh.

## 33. Checklist thu thập và bảo vệ evidence

Trước khi release hoặc hủy runner, hãy xác nhận:

- [ ] Volatile evidence được thu thập khi an toàn và phù hợp với quy trình.
- [ ] Disk/volume snapshot, workspace và cache được giữ theo quyết định forensic.
- [ ] CI, SCM, cloud, registry, secret manager, signing và runtime logs được export.
- [ ] Timeline có timestamp UTC, source time và clock-skew note.
- [ ] Artifact, signature, provenance và digest trong cửa sổ nghi ngờ được lập inventory.
- [ ] Evidence có ID, nguồn, acquisition method, operator và timestamp.
- [ ] Hash được tính và xác minh sau transfer.
- [ ] Bản gốc được giữ read-only; phân tích trên working copy.
- [ ] Chain of custody ghi mọi access, copy và transfer.
- [ ] Evidence vault có access control, encryption và retention phù hợp.
- [ ] Secret được redact khỏi report; credential material gốc được bảo vệ riêng.
- [ ] Các giới hạn, lỗi hoặc khoảng trống acquisition được ghi nhận.

## 34. Checklist khôi phục runner an toàn

Trước khi đưa runner trở lại hoạt động:

- [ ] Phạm vi compromise và nguyên nhân đã được điều tra ở mức đủ để quyết định.
- [ ] Host được rebuild/clear theo baseline tin cậy; không tái sử dụng trạng thái nghi ngờ.
- [ ] Runner agent, OS, toolchain và image đã được xác minh version/integrity.
- [ ] Token/credential cũ đã được revoke hoặc rotate; quyền mới được giới hạn.
- [ ] Cache/workspace cũ được quarantine hoặc tái tạo từ nguồn tin cậy.
- [ ] Runner group, label, repository access và environment permission đã được review.
- [ ] Network egress và control-plane access theo allowlist.
- [ ] EDR, audit logging và monitoring đã hoạt động.
- [ ] Test job và negative test đạt.
- [ ] Security/platform owner phê duyệt khôi phục.
- [ ] Incident record giữ evidence, quyết định và action còn mở.

## 35. Nguyên tắc áp dụng

Khi runner hoặc máy chạy bị nghi xâm nhập, trước tiên ngăn nó nhận thêm job và hạn chế kết nối theo mức rủi ro. Thực hiện containment từ scheduler/network/control plane sạch khi có thể; giữ lại volatile state, disk, workspace, cache và log trước khi shutdown, xóa hoặc reimage nếu tình hình cho phép. Thu hồi credential từ control plane độc lập và đánh giá mọi artifact, signature, release và deployment phát sinh trong cửa sổ nghi ngờ.

Mọi evidence phải có nguồn, thời điểm, hash, người thu thập và chain of custody; bản gốc được bảo vệ và phân tích trên working copy. Không coi snapshot disk là toàn bộ trạng thái máy, không coi hash là bằng chứng nguồn gốc tuyệt đối, và không đưa runner trở lại pool chỉ vì alert đã biến mất. Chỉ khôi phục sau khi host/image, identity, credential, cache, network và monitoring được xác minh theo baseline. Cách làm này vừa giảm khả năng sự cố tiếp diễn, vừa giữ được dữ liệu cần thiết để xác định nguyên nhân và phạm vi ảnh hưởng của pipeline.
