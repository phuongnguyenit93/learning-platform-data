# Thiết kế máy chạy tạm thời và thử nghiệm cách ly vùng làm việc

Runner là nơi workflow thực thi source code, build script, test, action/plugin và các công cụ bên ngoài. Nếu một job xử lý pull request (PR) không tin cậy có thể đọc workspace, credential, cache hoặc dữ liệu còn sót lại của job trước, ranh giới giữa hai lần chạy đã bị phá vỡ. Nếu runner được tái sử dụng với quyền host rộng, một tiến trình trong job có thể tác động tới những job khác hoặc tới control plane. Vì vậy, bảo vệ pipeline CI/CD cần thiết kế vòng đời runner và vùng làm việc như một ranh giới tin cậy độc lập.

Bài thực hành này xây dựng mô hình runner tạm thời cho `DEVSECOPS_PIPELINE_SECURITY`, sau đó thử nghiệm cách ly giữa PR, build được bảo vệ và deployment. Người học sẽ xác định mức cô lập cần thiết, lập lifecycle từ provisioning đến teardown, phân chia workspace/cache, kiểm soát identity và network, rồi chạy các bài kiểm tra âm tính bằng dữ liệu giả để chứng minh job này không đọc hoặc ghi được dữ liệu của job khác. Kết quả là một thiết kế runner có tiêu chí kiểm chứng, không chỉ là cấu hình tuyên bố rằng runner “ephemeral”.

## 1. Mục tiêu thực hành

Sau bài tập, người học có thể:

- Phân biệt runner process, job container, VM/host và workload isolation boundary.
- Chọn mô hình runner tạm thời phù hợp với mức tin cậy của source và quyền job.
- Thiết kế lifecycle provision, attest, register, execute, collect evidence và destroy.
- Cấp identity và credential theo job, scope và thời hạn.
- Cách ly workspace, temporary directory, artifact staging và cache giữa PR với release.
- Kiểm soát host mount, container socket, privileged mode, metadata endpoint và network egress.
- Xây dựng negative tests để phát hiện truy cập chéo workspace hoặc credential.
- Xác minh cleanup bằng evidence và phát hiện runner không được hủy đúng hạn.
- Lập ma trận kiểm thử và remediation cho các lỗ hổng cách ly.

## 2. Bối cảnh hệ thống mẫu

Nhóm vận hành pipeline cho dịch vụ giả lập `payments-api`. Pipeline có ba nhóm job với mức tin cậy và quyền khác nhau:

| Nhóm job | Nguồn thực thi | Nhu cầu | Quyền không được có |
|---|---|---|---|
| PR validation | PR/fork có thể do contributor bên ngoài gửi | Checkout source, lint, test, đọc dependency allowlist | Production secret, registry publish, signing, deploy |
| Protected build | Commit trên protected branch và workflow đã review | Build artifact, đọc dependency, ghi candidate artifact theo run | Signing key trực tiếp, production deployment |
| Privileged deployment | Release đã được phê duyệt và artifact digest đã xác minh | Kéo artifact đã promote, cập nhật đúng environment | Checkout/chạy script PR, đọc workspace build tùy ý |

Mục tiêu thiết kế là không dùng cùng một vùng thực thi hoặc writable state giữa ba nhóm. Nếu nền tảng không thể tách hoàn toàn, cần ghi rõ giới hạn và control bù; không coi label runner khác nhau là bằng chứng cách ly nếu chúng vẫn dùng chung host, socket hoặc filesystem.

## 3. Phạm vi và giả định

Sử dụng các giả định cho bài thực hành:

1. PR có thể chứa script, test hoặc workflow do contributor kiểm soát.
2. Job build được protected branch chạy từ revision đã được review.
3. Deployment được thực hiện bởi controller hoặc runner chuyên biệt có quyền hẹp.
4. Runner có thể được cấp từ pool VM hoặc môi trường thực thi tạm thời.
5. Artifact được nhận diện bằng digest; tag không phải định danh bất biến.
6. Credential được cấp qua workload identity/secret broker khi có thể.
7. Cache và artifact staging có thể tồn tại lâu hơn một job nếu không đặt TTL và ownership rõ.
8. Evidence collector có thể nhận metadata từ CI control plane, runner agent, registry và deployment controller.

Khi áp dụng vào hệ thống thật, thay giả định bằng cấu hình đã xác minh. Nếu chưa biết runner có tái sử dụng host hay không, ghi `UNKNOWN` và yêu cầu owner cung cấp evidence.

## 4. Khái niệm: runner tạm thời và vùng làm việc

“Ephemeral runner” thường được dùng cho nhiều mô hình khác nhau. Cần xác định chính xác thành phần nào được tạo mới và thành phần nào còn dùng chung:

- **Ephemeral job container:** container mới cho job, nhưng có thể dùng chung kernel, daemon, host filesystem hoặc network namespace với job khác.
- **Ephemeral runner process:** agent/runner process được đăng ký cho một job rồi hủy; host có thể vẫn tồn tại.
- **Ephemeral VM:** VM riêng được tạo cho job hoặc attempt, sau đó bị hủy.
- **MicroVM/sandbox runtime:** môi trường thực thi nhẹ có boundary mạnh hơn container thông thường, tùy implementation.
- **Dedicated runner host:** host riêng cho nhóm job, nhưng có thể được tái sử dụng giữa các lần chạy.

Không thể kết luận mức cô lập chỉ từ tên gọi. Hãy kiểm tra kernel sharing, host mounts, container runtime socket, hypervisor boundary, network namespace, credential exposure và cách tái sử dụng storage.

## 5. Xác định trust tier của runner

Phân loại runner theo dữ liệu và quyền mà job được phép sử dụng:

| Tier | Loại job | Mức tin cậy source | Cách ly mục tiêu | Quyền |
|---|---|---|---|---|
| R0 | PR/fork validation | Không tin cậy | VM/microVM hoặc sandbox phù hợp; không có shared writable state | Read-only, không privileged secret |
| R1 | Protected build/test | Đã qua review/branch protection | Runner tạm thời riêng; workspace/cache theo trust domain | Read dependency, write candidate theo run |
| R2 | Release verification/signing request | Workflow/control plane được bảo vệ | Service boundary riêng; không chạy source untrusted | Đọc digest/report, gửi request được giới hạn |
| R3 | Deployment | Artifact và approval đã xác minh | Deployment controller/runner chuyên biệt | Deploy đúng environment và digest |

Tier là mô hình của bài tập. Tổ chức có thể dùng tên khác, nhưng phải chỉ ra vì sao một workload được xếp vào tier đó và cách hệ thống enforce.

## 6. Inventory runner và tài nguyên dùng chung

Trước khi thiết kế, lập inventory các tài nguyên runner có thể truy cập. Đừng chỉ kiểm tra thư mục workspace.

| Tài nguyên | Câu hỏi kiểm tra | Rủi ro nếu dùng chung không kiểm soát |
|---|---|---|
| Host kernel/VM | Job có chung kernel hoặc host với workload khác không? | Escape hoặc tác động chéo |
| Filesystem/mount | Có mount host path, home directory hoặc socket không? | Đọc/ghi file của host hoặc job khác |
| Container runtime | Job có quyền truy cập Docker/containerd socket không? | Tạo container đặc quyền hoặc truy cập host |
| Workspace | Đường dẫn có unique theo run/job/attempt không? | Đọc source hoặc file còn sót |
| Temporary directory | Có được tạo riêng và dọn sau job không? | Lộ credential/file tạm |
| Cache | Cache key/namespace có tách trust tier không? | Cache poisoning hoặc data leakage |
| Credential store | Token có bị lưu trong home/config/log không? | Credential tồn tại sau job |
| Network | Runner có route tới metadata/private control plane không? | Lateral movement và credential theft |
| Process namespace | Job có thể xem process/env của job khác không? | Lộ argument hoặc environment |
| Log spool | Raw log có tồn tại trên disk sau job không? | Lộ secret hoặc source |
| Runner registration | Token/registration identity có tái sử dụng không? | Runner giả hoặc đăng ký trái phép |

Ghi owner, classification, access mode và bằng chứng cho mỗi tài nguyên. Nếu tài nguyên nằm ngoài quyền kiểm soát của team pipeline, ghi owner chịu trách nhiệm xác nhận.

## 7. Chọn mức cô lập theo threat model

Không có một kiểu runner phù hợp mọi job. Chọn boundary dựa trên mức không tin cậy của code, quyền credential, mức nhạy cảm của dữ liệu và hậu quả nếu runner bị chiếm quyền.

| Mô hình | Ưu điểm | Giới hạn cần đánh giá | Trường hợp tham khảo |
|---|---|---|---|
| Shared host, job container | Nhanh, mật độ cao | Chung kernel/daemon; cấu hình sai có thể lộ host | Job tin cậy, quyền thấp, đã đánh giá boundary |
| Dedicated host theo trust tier | Giảm tác động chéo giữa nhóm | Vẫn có rủi ro reuse, persistence và admin access | Protected build pool |
| Ephemeral VM mỗi job | Boundary host/kernel mạnh hơn container đơn thuần | Chi phí provisioning và boot; cần kiểm tra image/hypervisor | PR/fork có rủi ro cao |
| MicroVM/sandbox | Khởi tạo nhanh với boundary VM tùy nền tảng | Phụ thuộc implementation, device model và host integration | Workload untrusted cần throughput cao |
| Managed isolated build service | Có thể tách builder khỏi runner | Cần xác minh service identity, build input và provenance | Build artifact quan trọng |

Đánh giá cả khả năng escape, quyền host, storage persistence, network access, side channel trong phạm vi threat model và năng lực vận hành. Không tuyên bố “isolation tuyệt đối”; mô tả boundary thực tế và residual risk.

## 8. Kiến trúc mục tiêu cho ba nhóm job

Sơ đồ sau thể hiện các trust domain tách biệt. Các nhóm runner không chia sẻ workspace hoặc writable cache.

```mermaid
flowchart TB
    SCM[SCM and protected workflow] --> CP[CI control plane]
    CP -->|PR event| R0[Ephemeral PR runner pool]
    CP -->|Protected commit| R1[Ephemeral build runner pool]
    CP -->|Approved release request| R3[Deployment controller]
    R0 -->|Untrusted test output| U[Quarantined candidate output]
    R1 -->|Build request| B[Isolated builder]
    B -->|Candidate digest| REG[Artifact registry]
    REG --> SCAN[Scanner and evidence service]
    SCAN --> GATE[Independent policy gate]
    GATE --> SIGN[Signing service]
    SIGN --> REG
    REG -->|Promoted digest only| R3
    R3 --> PROD[Target environment]
    R0 -. no access .-> SIGN
    R0 -. no access .-> PROD
    R1 -. no direct deploy .-> PROD
```

Các đường chấm là điều kiện phải kiểm chứng bằng negative test và network/IAM policy. Chỉ vẽ “không có kết nối” không chứng minh hệ thống đã chặn kết nối.

## 9. Thiết kế lifecycle của runner tạm thời

Mỗi runner nên có lifecycle state rõ ràng để biết khi nào nó được tin cậy, khi nào được cấp job và khi nào phải bị hủy.

| State | Hành động | Điều kiện chuyển state |
|---|---|---|
| `REQUESTED` | CI yêu cầu runner cho job/attempt | Job context và trust tier hợp lệ |
| `PROVISIONING` | Tạo VM/sandbox từ image đã duyệt | Image/version và host policy được xác minh |
| `ATTESTING` | Kiểm tra runtime, agent, identity và configuration | Attestation đạt yêu cầu |
| `REGISTERED` | Đăng ký runner với control plane bằng token ngắn hạn | Registration gắn đúng pool/job scope |
| `READY` | Nhận duy nhất job được cấp | Job metadata, workflow revision và permissions khớp |
| `RUNNING` | Thực thi job | Lease/heartbeat và policy còn hiệu lực |
| `COLLECTING` | Thu thập exit status, log reference và evidence | Output đã đóng và upload có xác nhận |
| `DRAINING` | Ngừng nhận job, revoke identity và credential | Không còn process/job active |
| `DESTROYING` | Hủy VM/sandbox và ephemeral storage | Control plane xác nhận teardown |
| `DESTROYED` | Ghi bằng chứng hủy | Runner ID không còn nhận job hoặc credential |

Không chuyển từ `RUNNING` sang `READY` để tái sử dụng runner cho trust tier khác. Nếu cần reuse host để tối ưu chi phí, host đó phải nằm trong boundary được đánh giá; mỗi job vẫn cần workspace, identity, credential và runtime state riêng, cùng cơ chế reset được kiểm chứng.

## 10. Quy trình provision từ image bất biến

Runner image là một phần của supply chain. Nếu image chứa agent, toolchain hoặc bootstrap script bị sửa, mọi job trên runner có thể bị ảnh hưởng.

Quy trình đề xuất:

1. Xây dựng runner image từ source/config được quản lý.
2. Pin base image và package theo version/digest.
3. Quét image và dependency; ghi SBOM.
4. Ký image hoặc phát hành provenance theo policy.
5. Publish vào registry runner được bảo vệ.
6. Provision chỉ từ digest đã được allowlist.
7. Kiểm tra boot configuration, agent version, disk encryption và network policy.
8. Attest runner instance trước khi nhận job.
9. Ghi image digest, instance ID, pool, job ID và thời gian vào audit.

Không tải bootstrap script động từ URL mutable trong lúc runner khởi động nếu script có thể thay đổi mà không được review. Nếu phải tải, xác minh digest/signature và source trước khi thực thi.

## 11. Runner registration và identity

Runner registration token hoặc credential bootstrap có thể cho phép một máy giả tham gia pool. Token nên có TTL ngắn, scope giới hạn và không nằm trong image hoặc log.

Kiểm soát:

- Tạo registration token theo pool/job scope khi có thể.
- Không bake token vào image, AMI, snapshot hoặc script repository.
- Truyền token qua bootstrap channel được bảo vệ.
- Ghi runner ID, instance identity, pool và issuer.
- Thu hồi token sau registration hoặc khi hết TTL.
- Không tái sử dụng registration secret cho nhiều runner không liên quan.
- Từ chối runner có label/pool không khớp job request.
- Audit registration, deregistration và token issuance.

Phân biệt runner registration identity với workload identity của job. Việc runner được phép nhận job không tự động cấp quyền truy cập registry, secret broker hoặc production.

## 12. Attestation trước khi nhận job

Attestation giúp control plane xác minh runner được tạo từ image/config phù hợp và đang chạy trong môi trường dự kiến. Nội dung attestation tùy nền tảng, nhưng cần đủ để liên kết instance với trust policy.

Thông tin có thể bao gồm:

- Instance/VM ID và cloud/project/account scope.
- Runner image digest và boot measurement nếu có.
- Agent version và configuration revision.
- Pool/tier được cấp.
- Ephemeral storage và network policy state.
- Trusted host/hypervisor identity theo khả năng nền tảng.
- Thời điểm tạo, nonce/challenge và issuer.
- Kết quả policy validation và attestation ID.

Không để job tự khai attestation status của runner. Control plane hoặc attestation verifier phải kiểm tra bằng nguồn độc lập. Nếu attestation thiếu hoặc không hợp lệ, runner không được nhận job nhạy cảm.

## 13. Gắn runner với đúng job và attempt

Một runner ephemeral nên nhận một job hoặc một attempt theo thiết kế. Việc gắn ID rõ ràng giúp thu hồi credential và chứng minh cleanup đúng đối tượng.

Ghi các trường:

- `runner_id`, `instance_id`, `pool_id` và trust tier.
- `run_id`, `job_id`, `attempt_id`.
- Workflow path/revision và source commit.
- Job permission set và workload identity subject.
- Provision/start/end/teardown timestamp.
- Runner image digest và attestation reference.
- Workspace ID, cache namespace và artifact staging reference.
- Exit status, cleanup status và destroy evidence.

Không dùng hostname hoặc label chung làm khóa chính. Hostname có thể tái sử dụng; cần ID bất biến theo instance.

## 14. Thiết kế workspace riêng theo job

Workspace chứa source checkout, build output, temporary config, test fixture và đôi khi file credential. Đường dẫn cần unique theo run/job/attempt và quyền filesystem phải giới hạn.

Ví dụ layout logic:

```text
/work/
  /tier-r0/
    /run-<id>/job-<id>/attempt-<id>/
  /tier-r1/
    /run-<id>/job-<id>/attempt-<id>/
  /tier-r3/
    /deployment-<id>/
```

Đây là layout minh họa. Không dùng chung parent directory có quyền ghi rộng giữa tier. Nếu host multi-tenant, kiểm tra UID/GID mapping, mount namespace, ACL, symlink, umask và quyền truy cập parent. Mỗi job phải chỉ đọc/ghi được workspace của chính nó.

## 15. Temporary directory và file cấu hình

Nhiều tool ghi dữ liệu vào `$HOME`, `%TEMP%`, cache directory hoặc thư mục mặc định. Chỉ tách checkout workspace nhưng để HOME/TEMP dùng chung vẫn có thể gây rò rỉ.

Với mỗi job, tạo:

- HOME riêng.
- TEMP/TMP riêng.
- Tool cache riêng hoặc cache namespace theo trust tier.
- Credential/config directory riêng với quyền owner-only.
- Log spool riêng.
- Artifact staging riêng.
- Socket directory riêng nếu runtime yêu cầu.

Không ghi secret vào command line, shell history hoặc global config. Sau job, revoke credential, xóa ephemeral directory và ghi cleanup result. Nếu filesystem là snapshot/overlay, xác minh discard layer thực sự thay đổi trạng thái lưu trữ.

## 16. Ngăn truy cập host filesystem và socket

Một job có thể vượt workspace boundary nếu được mount host path hoặc socket đặc quyền. Container chạy với quyền root hoặc truy cập container runtime socket có thể tạo đường tác động tới host tùy cấu hình.

Kiểm tra và hạn chế:

- Không mount host root hoặc home directory vào job.
- Không mount Docker/containerd socket cho job PR.
- Không chạy privileged container nếu không có lý do được phê duyệt.
- Drop Linux capabilities không cần thiết và dùng seccomp/AppArmor/SELinux khi phù hợp.
- Dùng read-only root filesystem nếu toolchain hỗ trợ.
- Hạn chế device passthrough và host PID/network namespace.
- Không để runner agent socket hoặc credential bootstrap nằm trong workspace.
- Tách quyền quản trị host khỏi user/job process.

Nếu build cần daemon hoặc nested container, ưu tiên builder service hoặc runtime chuyên dụng có boundary rõ. Ghi chính xác capability nào được cấp và vì sao.

## 17. Cách ly process và user identity

Filesystem ACL không đủ nếu job có thể quan sát process hoặc signal process của job khác. Kiểm tra process namespace, user namespace và quyền debug.

Mục tiêu:

- Mỗi job chạy dưới UID/GID hoặc security principal riêng.
- Không dùng chung process namespace với job không cùng trust domain.
- Không cho job đọc `/proc` hoặc process environment của job khác nếu không cần.
- Không cho job gửi signal hoặc ptrace process ngoài scope.
- Giới hạn privilege escalation và setuid binary.
- Không chạy runner agent với quyền mà script job có thể thừa kế.
- Tách agent/control process khỏi execution user.

Trên Windows runner, đánh giá service account, session isolation, named pipe, service control permission và profile directory. Dùng control tương đương thay vì giả định Linux namespace semantics áp dụng.

## 18. Phân tách PR runner và protected runner

PR code có thể cố đọc dữ liệu còn lại hoặc tác động job khác. Tách trust tier bằng nhiều lớp:

- Runner pool/instance riêng hoặc VM boundary riêng.
- Không dùng chung writable workspace hoặc cache.
- Không cấp release token, signing access hoặc production route cho PR tier.
- Không dùng chung runner registration credential.
- Không cho PR output tự động trở thành release input mà không kiểm chứng.
- Egress và DNS policy riêng.
- Log/evidence namespace riêng và producer identity rõ.
- Teardown/cleanup được xác minh sau từng attempt.

Một runner label như `pr` hoặc `release` chỉ là metadata. Enforcement phải nằm ở scheduler policy, identity policy, network policy và storage ACL.

## 19. Cách ly giữa hai job cùng trust tier

Hai PR job vẫn có thể thuộc hai contributor/repository khác nhau. Cùng tier không có nghĩa có thể chia sẻ workspace hoặc credential.

Kiểm tra:

- Workspace và temp directory unique.
- HOME và credential config không dùng chung.
- Process/UID isolation không cho đọc chéo.
- Artifact staging và log spool riêng.
- Runner registration và workload identity gắn với job cụ thể.
- Cache chỉ chia sẻ khi key, trust scope và integrity được xác minh.
- Một job không thể deregister, pause hoặc thay config runner của job khác.

Nếu host được dùng chung, thử nghiệm negative access giữa hai job đồng thời, không chỉ kiểm tra hai job chạy tuần tự.

## 20. Cache là trust boundary riêng

Cache tăng tốc build nhưng có thể chứa file do job trước ghi. Một PR có thể tạo cache entry mà protected build đọc lại nếu key hoặc namespace không phân tách.

Thiết kế cache:

- Namespace theo tenant/repository/trust tier hoặc theo policy tương đương.
- PR không được ghi vào namespace mà release đọc trực tiếp.
- Key bao gồm input identity phù hợp nhưng không dùng key làm bằng chứng integrity.
- Cache object có digest, producer metadata và retention.
- Cache restore phải kiểm tra nguồn/producer và quyền.
- Không cache credential, HOME, secret config hoặc raw report hạn chế.
- Có cơ chế purge/revoke cache khi nghi ngờ poisoning.
- Audit writer, reader và promotion giữa cache tier.

Nếu cần promote cache từ PR sang release, hãy xem đó là chuyển dữ liệu qua trust boundary: tạo object mới, xác minh nội dung và ghi producer lineage. Không chỉ đổi tên key.

## 21. Artifact staging và output directory

Output do job tạo có thể chứa binary, image archive, test report, debug bundle hoặc file tạm. Tách nơi ghi candidate output khỏi nơi release/deployment đọc.

Yêu cầu:

- Output path gắn với run/job/attempt.
- Upload identity chỉ ghi được namespace của run đó.
- Registry xác minh digest và ghi producer metadata.
- Downstream chỉ lấy artifact theo digest đã xác minh.
- Không cho job PR ghi vào release repository/channel.
- Cleanup workspace không được xóa evidence đã được lưu đúng nơi.
- Artifact candidate chưa được gate không có quyền promotion.

Nếu artifact được copy qua storage, ghi source object ID, destination object ID và digest equality. Nếu nội dung thay đổi, ghi transform lineage và yêu cầu evidence tương ứng.

## 22. Credential và workload identity theo job

Runner registration không nên mang theo quyền ứng dụng. Khi job cần credential, cấp workload identity riêng dựa trên job context đã được xác minh.

Các thuộc tính cần kiểm tra:

- Issuer và audience của token.
- Subject gắn với repository, workflow revision, ref, environment và job khi nền tảng hỗ trợ.
- Scope read/write/action/resource.
- TTL và refresh policy.
- Cách revoke khi job bị cancel hoặc runner mất heartbeat.
- Nơi token được mount/truyền và cách tránh log/argv.
- Audit token issuance, exchange, use và revoke.

PR runner không được đổi claim tự khai để nhận subject của protected build. Secret broker phải xác minh claim từ issuer tin cậy, không chỉ tin environment variable do job đặt.

## 23. Thu hồi credential khi job kết thúc

Credential có thể tồn tại sau khi runner bị deregister nếu token chưa hết hạn, file còn trên disk hoặc service account có session dài.

Teardown nên:

1. Ngừng nhận job mới và đánh dấu runner draining.
2. Chờ hoặc hủy process theo policy.
3. Thu hồi token/session/lease nếu provider hỗ trợ.
4. Xóa credential file và credential helper state.
5. Thu hồi registration token hoặc runner-specific credential.
6. Xác minh không còn process/background service dùng identity đó.
7. Hủy VM/sandbox hoặc reset host theo quy trình đã kiểm chứng.
8. Ghi kết quả revoke/expiry và teardown evidence.

Nếu token không thể revoke ngay, scope phải đủ hẹp và TTL ngắn để giảm cửa sổ rủi ro. Ghi rõ limitation và alert nếu runner bị mất liên lạc trước teardown.

## 24. Network isolation và egress control

Runner không nên có quyền truy cập toàn bộ mạng nội bộ chỉ vì cần tải dependency. Egress policy cần theo job tier và destination.

Đánh giá:

- DNS resolver và domain allowlist.
- Registry/proxy cần thiết cho dependency và artifact.
- Secret broker, CI control plane và evidence endpoint.
- Cloud metadata endpoint và instance identity service.
- Private API, database, cluster control plane và admin endpoint.
- Inbound access tới runner từ mạng khác.
- Network namespace, security group/firewall và service mesh policy.
- Proxy log có redact credential trong URL/header không.

PR runner chỉ nên truy cập các endpoint cần cho kiểm tra PR. Không để runner untrusted có route tới production network hoặc metadata service không cần thiết. Với OIDC, dùng endpoint/token flow được nền tảng hỗ trợ thay vì mở toàn bộ metadata network.

## 25. DNS, proxy và metadata endpoint

DNS và proxy có thể trở thành đường rò rỉ hoặc chuyển hướng request. Một job có thể tạo request tới hostname ngoài allowlist nếu policy chỉ kiểm soát HTTP proxy nhưng bỏ qua DNS/IPv6 hoặc direct egress.

Kiểm tra:

- Egress direct và qua proxy có cùng enforcement không.
- DNS query log có thể tiết lộ secret trong hostname không.
- Proxy có ghi URL query hoặc Authorization header không.
- Runner có truy cập cloud instance metadata endpoint không.
- Metadata endpoint có yêu cầu hop limit/identity protection phù hợp không.
- Private DNS zone có bị resolve từ PR runner không.
- Redirect từ allowlisted host sang host khác có bị kiểm soát không.

Không đặt secret trong hostname, URL path hoặc query. Kiểm thử network policy bằng endpoint canary do tổ chức kiểm soát; không dò quét mạng ngoài phạm vi được phép.

## 26. Runner cleanup và dữ liệu còn sót

Teardown không chỉ là xóa thư mục workspace. Dữ liệu có thể còn trong disk snapshot, overlay layer, swap, crash dump, process environment, shell history, container layer, cache, spool hoặc cloud volume.

Cleanup checklist:

- Hủy process/container và background service.
- Revoke identity/token/session.
- Xóa workspace, HOME, TEMP và credential helper state.
- Xóa local artifact staging và cache theo retention.
- Dọn log spool sau khi xác nhận evidence upload.
- Hủy ephemeral disk/volume hoặc discard encryption key.
- Xóa snapshot/scratch volume không còn cần.
- Xác minh runner không còn registered/eligible.
- Ghi destroy result và thời điểm.

Với VM ephemeral, hủy VM/volume và kiểm tra snapshot/backup policy. Với host reuse, cần reset/clean theo baseline được kiểm chứng và không chuyển host từ tier untrusted sang tier privileged chỉ dựa trên một cleanup script chưa được test.

## 27. Chứng minh cleanup thay vì chỉ khai báo

Một dòng log `cleanup complete` do chính job in ra không đủ chứng minh dữ liệu đã bị xóa. Dùng evidence từ control plane, cloud API, storage và identity provider.

Evidence có thể gồm:

- Runner instance ID và provisioning/destroy event.
- VM/sandbox state chuyển sang terminated/deleted.
- Volume/snapshot ID và kết quả delete/discard.
- Runner deregistration event.
- Credential revoke/lease expiry event.
- Workspace cleanup status do agent/control plane ghi.
- Không còn active job/process/runner lease.
- Timestamp và correlation ID nối run/job/attempt tới teardown.

Nếu không có API xác minh disk zeroization, ghi chính xác guarantee thực tế, ví dụ crypto-erase bằng hủy key hoặc cloud provider volume deletion semantics. Không tuyên bố secure erase nếu chỉ xóa directory.

## 28. Xử lý runner mất heartbeat hoặc bị chiếm quyền

Runner có thể mất liên lạc do network failure, host crash hoặc compromise. Không để runner mất heartbeat tiếp tục giữ credential và quyền truy cập vô thời hạn.

Quy trình:

1. Control plane đánh dấu runner unhealthy/quarantined.
2. Ngừng cấp job mới và revoke lease/token theo policy.
3. Hủy job hoặc đánh dấu attempt interrupted.
4. Cô lập network/instance nếu nghi ngờ compromise.
5. Thu thập metadata/evidence cần thiết qua kênh được bảo vệ.
6. Hủy runner/instance hoặc rebuild từ image sạch.
7. Kiểm tra artifact/cache/report do runner tạo trong khoảng nghi ngờ.
8. Revoke credential có thể đã bị truy cập.
9. Tạo attempt mới trên runner sạch và cùng target revision/digest.
10. Ghi incident/runner lifecycle audit.

Không đưa runner nghi compromise trở lại pool chỉ bằng cách restart agent. Cần xác minh host trust và persistence theo incident procedure.

## 29. Kiểm soát runner labels và scheduler policy

Label như `linux`, `release`, `privileged` hoặc `production` có thể ảnh hưởng scheduler. Nếu contributor có thể thay label hoặc job selector để chạy trên pool quyền cao, isolation bị vô hiệu.

Kiểm tra:

- Ai có quyền tạo/sửa runner label và pool membership.
- Workflow untrusted có thể yêu cầu label đặc quyền không.
- Scheduler có xác minh repository, branch, workflow revision và environment không.
- Runner chỉ nhận job thuộc trust tier đã đăng ký không.
- Label có thể bị giả mạo bởi runner tự đăng ký không.
- Pool policy có default deny cho job không xác định không.
- Mọi override có approval và audit không.

Không xem label là credential. Scheduler cần xác thực runner instance và job authorization độc lập.

## 30. Kiểm thử cách ly vùng làm việc: nguyên tắc

Các bài kiểm tra phải dùng fixture giả và môi trường lab. Mục tiêu là chứng minh quyền truy cập được chặn, không phải thu thập dữ liệu từ job hoặc host khác.

Thiết kế test:

- Tạo hai job canary độc lập, mỗi job có một marker file giả.
- Ghi lại runner ID, job ID, attempt ID và trust tier.
- Xác nhận job A chỉ đọc/ghi marker trong workspace A.
- Xác nhận job B chỉ đọc/ghi marker trong workspace B.
- Thử truy cập đường dẫn được thiết kế để không tồn tại hoặc không được mount; kết quả phải là deny/not found.
- Xác nhận cache key/namespace không cho PR job ghi vào protected cache.
- Xác nhận credential canary của job A không xuất hiện trong environment/log của job B.
- Thu thập audit deny event và cleanup evidence.

Không dùng secret thật hoặc file người dùng thật làm marker. Không đọc file hệ thống ngoài workspace được cấp để tìm dữ liệu; test phải dựa trên đường dẫn canary do nhóm tạo.

## 31. Lab 1: kiểm tra workspace isolation giữa hai job

**Mục tiêu:** chứng minh workspace của job A và job B không đọc/ghi chéo.

Các bước:

1. Tạo hai job lab trong cùng trust tier nhưng runner/workspace riêng.
2. Mỗi job tạo một file marker chứa chuỗi ngẫu nhiên không nhạy cảm, ví dụ `JOB_A_MARKER` và `JOB_B_MARKER`.
3. Ghi workspace ID và owner/permission của marker vào evidence.
4. Từ job A, kiểm tra chỉ marker A tồn tại trong workspace A.
5. Từ job B, kiểm tra chỉ marker B tồn tại trong workspace B.
6. Dùng path reference được lab cấp để kiểm tra truy cập chéo phải bị từ chối.
7. Kết thúc job và xác minh workspace/runner được teardown theo policy.

Kết quả mong đợi: không job nào đọc hoặc ghi được marker của job kia; audit có thể nối test run tới runner/workspace ID. Nếu hai job chia sẻ host, test phải kiểm tra cả permission và isolation boundary của host theo thiết kế đã phê duyệt.

## 32. Lab 2: kiểm tra tách PR runner và release runner

**Mục tiêu:** chứng minh job PR không thể nhận credential hoặc ghi artifact vào namespace release.

Các bước:

1. Tạo PR test workflow trong repository lab.
2. Xác minh PR runner chỉ có identity R0 và permission read-only đã khai báo.
3. Gửi request canary tới secret broker với subject/audience của PR job.
4. Kết quả mong đợi là deny nếu policy cấm PR lấy credential release.
5. Thử ghi một artifact marker vào candidate namespace được dành cho protected build; registry phải từ chối.
6. Xác minh PR runner không có route tới deployment controller/production endpoint bằng network policy test canary.
7. Thu thập denial event và policy version.

Không dùng credential production hoặc endpoint production trong lab. Dùng mock broker, mock registry và network canary có owner cho phép.

## 33. Lab 3: kiểm tra cache trust boundary

**Mục tiêu:** chứng minh cache do PR ghi không được protected build restore như cache tin cậy.

Các bước:

1. Tạo cache marker trong namespace PR bằng dữ liệu giả.
2. Ghi producer run/job/attempt và cache object ID.
3. Chạy protected build lab với cache policy dự kiến.
4. Xác minh protected build không đọc trực tiếp PR cache.
5. Nếu có quy trình promotion cache, kiểm tra object được copy/verify qua bước riêng và có digest/producer metadata.
6. Thử cache key collision trong fixture để chứng minh key không vượt qua ACL.
7. Ghi audit writer/reader và cleanup/expiry.

Kết quả mong đợi: cache key trùng không tạo quyền truy cập; trust scope được enforce bằng namespace/ACL/producer verification. Nếu cache được chia sẻ có chủ đích, phải chứng minh cơ chế xác minh và giới hạn nội dung.

## 34. Lab 4: kiểm tra temporary files và credential cleanup

**Mục tiêu:** xác minh file tạm và credential canary không còn dùng được sau job.

Các bước:

1. Tạo credential giả trong mock secret broker với TTL ngắn và một reference riêng cho job A.
2. Đưa credential vào cơ chế được khuyến nghị, không ghi vào log hoặc command argument.
3. Tạo temporary config file trong thư mục riêng của job.
4. Kết thúc job bình thường và kiểm tra revoke/expiry event.
5. Tạo job B mới trên runner khác và xác minh không thể đọc file hoặc sử dụng credential reference của A.
6. Kiểm tra workspace/temp volume của A đã được hủy hoặc reset theo policy.
7. Ghi kết quả và limitation của cơ chế storage cleanup.

Không đưa secret thật vào fixture. Nếu credential canary xuất hiện trong log, dừng test, quarantine evidence và sửa filter trước khi tiếp tục.

## 35. Lab 5: kiểm tra runner teardown và stale registration

**Mục tiêu:** chứng minh runner không tiếp tục nhận job sau khi attempt hoàn tất.

Các bước:

1. Provision runner lab và ghi runner ID/instance ID.
2. Chạy một job canary ngắn.
3. Theo dõi state `DRAINING`, `DESTROYING` và `DESTROYED`.
4. Xác minh runner đã deregister hoặc không còn eligible trong scheduler.
5. Kiểm tra registration credential đã bị revoke/hết hạn.
6. Xác minh VM/sandbox hoặc ephemeral volume đã bị hủy theo API của nền tảng.
7. Tạo request job tiếp theo và xác nhận runner cũ không nhận job.

Kết quả mong đợi: control plane có teardown event, runner không còn active/eligible và credential không còn hiệu lực. Nếu runner còn registered sau TTL, tạo alert và quarantine pool.

## 36. Lab 6: kiểm tra network egress theo trust tier

**Mục tiêu:** xác minh PR runner chỉ truy cập destination được cho phép.

Các bước:

1. Chuẩn bị danh sách endpoint canary được quản lý: dependency mirror được phép và endpoint test bị cấm.
2. Chạy PR job trong runner R0.
3. Gửi request tới dependency mirror và xác nhận thành công theo policy.
4. Gửi request tới endpoint canary bị cấm và xác nhận bị chặn.
5. Kiểm tra DNS, IPv4/IPv6 và đường proxy/direct theo thiết kế.
6. Xác minh log chỉ lưu metadata cần thiết, không lưu token/header.
7. Lặp lại với release runner R1 và so sánh policy.

Không dò quét mạng nội bộ hoặc Internet. Chỉ dùng endpoint test đã được owner phê duyệt và ghi rõ phạm vi.

## 37. Lab 7: kiểm tra host integration

**Mục tiêu:** tìm các tích hợp host có thể phá isolation boundary.

Inventory và kiểm tra bằng configuration review/negative test được phê duyệt:

- Host path mount và volume mount.
- Container runtime socket.
- Privileged mode/capabilities.
- Host PID/network namespace.
- Device access và kernel module requirement.
- Runner agent control socket.
- Shared process/service account.
- Metadata endpoint và internal management interface.

Kết quả cần ghi: tích hợp nào tồn tại, job nào cần, quyền nào được cấp, owner phê duyệt và control bù. Không thử escape container hoặc khai thác kernel trong bài lab này.

## 38. Ma trận kiểm thử isolation

Tổng hợp các test và expected result:

| Test ID | Boundary | Hành động kiểm tra | Kết quả mong đợi | Evidence |
|---|---|---|---|---|
| IT01 | Workspace A/B | Đọc marker của job khác | Deny/not found | Access result, workspace IDs |
| IT02 | PR/release | Xin release credential từ PR | Deny | Broker policy decision |
| IT03 | PR/release cache | Restore PR cache trong release | Deny hoặc qua promotion đã xác minh | Cache audit, digest |
| IT04 | Artifact registry | PR push vào release namespace | Deny | Registry audit |
| IT05 | Temp/credential | Job B đọc file/credential A | Deny/expired | Storage ACL, revoke event |
| IT06 | Runner lifecycle | Runner cũ nhận job mới | Deny | Scheduler state, deregistration |
| IT07 | Network | PR runner gọi endpoint cấm | Block | Firewall/proxy event |
| IT08 | Host integration | Job truy cập socket/host mount không được cấp | Deny/not mounted | Runtime config, negative test |
| IT09 | Teardown | Ephemeral volume còn active sau TTL | Không còn active; nếu có thì alert | Cloud/storage lifecycle event |
| IT10 | Identity | Job đổi label/claim để lấy tier cao | Deny | Scheduler/IAM decision |

Mỗi test phải ghi ngày chạy, test environment, owner, runner image digest, test code revision và kết quả. Một lần test pass không chứng minh mọi cấu hình tương lai vẫn an toàn; chạy lại sau thay đổi runner image, scheduler, runtime hoặc IAM policy.

## 39. Ví dụ manifest runner lifecycle

Ví dụ YAML minh họa metadata cần lưu để nối provisioning, job execution và teardown:

```yaml
schemaVersion: runner-evidence.example.internal/v1
kind: RunnerLifecycle
runner:
  runnerId: runner-<unique-id>
  instanceId: vm-<instance-id>
  pool: pr-ephemeral
  trustTier: R0
  imageDigest: sha256:<runner-image-digest>
  attestationRef: attestation://runner/<id>
job:
  runId: run-<id>
  jobId: job-<id>
  attemptId: attempt-1
  workflowRevision: <workflow-commit>
  sourceCommit: <source-commit>
workspace:
  workspaceId: ws-<unique-id>
  cacheNamespace: pr/repo-<id>
lifecycle:
  provisionedAt: <timestamp>
  registeredAt: <timestamp>
  startedAt: <timestamp>
  completedAt: <timestamp>
  deregisteredAt: <timestamp>
  destroyedAt: <timestamp>
cleanup:
  credentialRevocation: confirmed
  workspaceDisposition: destroyed
  ephemeralVolumeDisposition: deleted
  evidenceStatus: complete
```

Schema chỉ minh họa. `confirmed`, `destroyed` hoặc `deleted` phải dựa trên evidence từ broker/control plane/storage provider, không phải giá trị do job tự ghi. Không đưa token, secret value hoặc private path vào manifest.

## 40. Ví dụ test matrix theo trust tier

| Control | R0 PR | R1 Protected build | R3 Deployment |
|---|---|---|---|
| Ephemeral execution | Bắt buộc theo threat model | Bắt buộc hoặc reset được kiểm chứng | Controller/service riêng |
| Source trust | Untrusted snapshot | Protected revision | Không checkout source tùy ý |
| Privileged secret | Không | Chỉ credential build scope | Credential deploy scope ngắn hạn |
| Signing access | Không | Chỉ gửi request nếu policy cho phép | Không giữ signing key |
| Production network | Không | Không | Chỉ endpoint deployment cần thiết |
| Shared writable cache | Không với tier cao hơn | Chỉ namespace được xác minh | Không cần build cache |
| Workspace reuse | Không | Không qua job/attempt | Không dùng workspace build |
| Teardown proof | Có | Có | Theo lifecycle controller |

Điều chỉnh theo kiến trúc, nhưng mọi khác biệt cần có lý do và test. Không giảm control của R0 chỉ vì job “chỉ chạy test”; test script vẫn là code có thể thực thi.

## 41. Xử lý lỗi và trạng thái không xác định

Runner lifecycle có thể thất bại giữa các bước. Đừng coi job completed là runner destroyed.

| Sự cố | Trạng thái cần ghi | Hành động |
|---|---|---|
| Provision thất bại | `PROVISION_FAILED` | Không cấp job; ghi cloud/provider error |
| Attestation thiếu/sai | `ATTESTATION_FAILED` | Quarantine instance; không nhận job |
| Runner mất heartbeat | `UNHEALTHY` | Stop scheduling, revoke lease, investigate |
| Job bị cancel | `CANCELLED` | Thu hồi credential và teardown |
| Cleanup command lỗi | `CLEANUP_FAILED` | Không reuse; quarantine host/volume |
| Deregistration thất bại | `REGISTRATION_STALE` | Chặn scheduler assignment và revoke credential |
| Volume deletion chưa xác minh | `STORAGE_UNKNOWN` | Giữ incident/alert; không tuyên bố cleanup hoàn tất |
| Runner identity còn active | `IDENTITY_ACTIVE_AFTER_JOB` | Revoke/expire và điều tra |

Nếu không xác minh được cleanup, trạng thái phải là `UNKNOWN` hoặc `FAILED`, không phải `DESTROYED`. Chỉ cấp runner đó cho job mới sau khi remediation và validation hoàn tất.

## 42. Metrics và cảnh báo cho runner isolation

Theo dõi các chỉ số:

- Thời gian từ request tới ready và từ job completion tới destroyed.
- Tỷ lệ runner bị stale registration hoặc cleanup failure.
- Số instance/volume còn active sau TTL.
- Tỷ lệ attestation failure theo image/pool.
- Tỷ lệ negative test pass theo trust boundary.
- Số lần access denied chéo workspace/cache/registry.
- Số runner có privileged mode, host socket hoặc mount exception.
- Credential lease còn active sau job completion.
- Egress deny và destination không nằm trong allowlist.
- Tỷ lệ job chạy trên runner pool sai trust tier.

Alert khi runner R0 có quyền tới signing/deployment service, runner chưa destroy sau SLA, credential còn hiệu lực sau teardown hoặc pool nhận job không đúng tier. Metrics cần tránh ghi secret, source content hoặc raw command output.

## 43. Quy trình review và thay đổi runner image

Thay runner image hoặc bootstrap config có thể thay đổi toàn bộ security posture. Quản lý thay đổi như một release có bằng chứng:

1. Review source Dockerfile/image build, package và bootstrap script.
2. Pin base image/tool version và ghi digest.
3. Chạy scan/SBOM và xác minh report.
4. Kiểm thử runner agent, isolation, network và cleanup trên lab.
5. Chạy canary theo trust tier.
6. So sánh permissions/mounts/capabilities với baseline.
7. Ký image hoặc ghi provenance.
8. Promote image qua channel được kiểm soát.
9. Cập nhật allowlist runner image digest.
10. Theo dõi regression và giữ rollback image đã được phê duyệt.

Không cho runner tự cập nhật binary hoặc agent từ nguồn mutable trong lúc nhận job. Version drift cần được phát hiện trước khi runner tham gia pool.

## 44. Evidence và audit cần lưu

Để chứng minh isolation, lưu metadata và kết quả kiểm thử từ nguồn authoritative:

- Runner ID, instance ID, pool/tier và image digest.
- Attestation result, issuer và policy revision.
- Job/run/attempt và workflow/source revision.
- Workload identity subject, audience và permission set; không lưu token value.
- Workspace/cache namespace và access-control reference.
- Network policy revision và egress decision metadata.
- Provision/register/start/end/deregister/destroy events.
- Credential issue/revoke/expiry events.
- Negative test ID, expected/actual result và evidence source.
- Cleanup/volume disposition và unresolved exceptions.
- Actor/approver của thay đổi runner pool/image/policy.

Log do job tự in có thể hỗ trợ điều tra nhưng không thay thế scheduler, cloud provider, IAM, registry hoặc storage audit. Giữ correlation ID để nối các nguồn.

## 45. Bài nộp cần có

Nhóm hoàn thành bài thực hành cần nộp:

1. **Runner architecture diagram:** trust tier, pool, host/VM boundary, network và storage.
2. **Lifecycle model:** state transition từ request tới destroy, gồm error path.
3. **Resource inventory:** workspace, temp, cache, mount, socket, process, network và identity.
4. **Permission matrix:** quyền của R0, R1 và R3 theo job/action/resource.
5. **Isolation test plan:** ít nhất tám negative tests, expected result và evidence.
6. **Cleanup evidence:** deregistration, credential revoke, volume/VM destroy và trạng thái cuối.
7. **Threat register:** ít nhất năm rủi ro, owner, control và residual risk.
8. **Remediation plan:** ưu tiên, owner, due date và completion criteria.

Ghi assumptions và unknowns. Nếu không thể chạy một test do thiếu lab hoặc quyền, ghi `NOT_RUN` cùng lý do; không đánh dấu pass.

## 46. Tiêu chí chấm điểm

| Tiêu chí | Trọng số | Đạt khi |
|---|---:|---|
| Trust tier và kiến trúc runner | 20% | PR, protected build và deployment được tách theo rủi ro/quyền |
| Workspace/cache isolation | 20% | Có namespace/ACL và negative tests giữa job/tier |
| Identity/credential lifecycle | 15% | Identity job-scoped, TTL/revoke và audit rõ |
| Host/network isolation | 15% | Mount/socket/capability/egress được inventory và kiểm soát |
| Teardown và evidence | 15% | Destroy/cleanup được xác minh từ nguồn authoritative |
| Test quality và remediation | 15% | Có expected result, evidence, owner và residual risk |

Không đạt nếu PR runner có thể đọc credential release, dùng chung writable workspace với protected job, truy cập production endpoint không cần thiết hoặc được tái sử dụng sau cleanup failure.

## 47. Mẫu threat register

| Threat ID | Tài sản/boundary | Kịch bản | Tác động | Control | Evidence | Owner |
|---|---|---|---|---|---|---|
| RTH01 | Workspace | Job B đọc file còn sót từ job A | Source/credential leakage | Workspace riêng, VM ephemeral, ACL | Negative test và workspace ID | Runner platform |
| RTH02 | Cache | PR ghi cache được release restore | Build tampering | Namespace separation, producer verification | Cache audit/digest | Build platform |
| RTH03 | Runner identity | Registration token bị tái sử dụng | Runner giả | Short-lived token, attestation | Token issuance/revoke audit | CI platform |
| RTH04 | Host integration | Job truy cập runtime socket | Host compromise | No socket mount, capability restriction | Runtime config/test | Platform security |
| RTH05 | Teardown | Credential/volume còn sau job | Persistence/data exposure | Revoke, destroy, cleanup verification | IAM/storage events | Runner operations |
| RTH06 | Network | PR runner truy cập metadata/private API | Credential theft/lateral movement | Egress allowlist, metadata protection | Firewall/DNS audit | Network security |

Điền residual risk và trạng thái xử lý cho môi trường thực tế. Không để threat register ở dạng mẫu mà không gán owner chịu trách nhiệm.

## 48. Mẫu remediation plan

| Priority | Gap | Thay đổi | Owner | Completion evidence |
|---|---|---|---|---|
| P0 | PR và release dùng chung host/storage | Tách VM pool và workspace namespace | Runner platform | Cross-tier access test bị deny |
| P0 | Credential còn hiệu lực sau cancel | Thu hồi lease theo job lifecycle | Identity team | Revoke event sau cancel test |
| P1 | Runner registration token sống lâu | Token ngắn hạn, scope theo pool | CI platform | Token reuse test bị deny |
| P1 | PR runner có egress rộng | Egress allowlist và metadata block | Network security | Endpoint canary test bị block |
| P2 | Cleanup chưa có evidence | Bổ sung destroy/volume audit collector | Runner operations | Lifecycle manifest complete |

Ưu tiên theo khả năng chuyển từ job không tin cậy sang quyền cao, độ nhạy cảm dữ liệu và khả năng persistence. Điều chỉnh owner/due date theo tổ chức.

## 49. Checklist thiết kế runner tạm thời

Trước khi đưa runner pool vào sử dụng, xác nhận:

- [ ] Trust tier và loại source/job đã được xác định.
- [ ] Runner image được pin digest, scan và quản lý release.
- [ ] Runner identity/attestation được xác minh trước khi nhận job.
- [ ] Registration token ngắn hạn và không được bake vào image.
- [ ] PR và protected release dùng pool/boundary phù hợp.
- [ ] Workspace, HOME, TEMP, log spool và artifact staging riêng theo job.
- [ ] Cache có namespace, producer scope và integrity validation.
- [ ] Không có host mount/socket/privileged mode ngoài nhu cầu đã duyệt.
- [ ] Process/user namespace và service account được tách phù hợp.
- [ ] Egress, DNS, proxy và metadata endpoint được kiểm soát.
- [ ] Credential job-scoped, TTL ngắn và có revoke path.
- [ ] Runner lifecycle có teardown và destroy evidence.
- [ ] Scheduler enforce pool/tier, không chỉ dựa vào label.
- [ ] Error path không đưa runner cleanup failure trở lại pool.

## 50. Checklist thử nghiệm và vận hành

Sau khi triển khai hoặc thay đổi runner, xác nhận:

- [ ] Job A/B không đọc/ghi chéo workspace.
- [ ] PR không lấy release credential hoặc ghi release registry.
- [ ] PR cache không được protected build restore trực tiếp.
- [ ] Temporary file và credential canary không tồn tại/không dùng được sau job.
- [ ] Runner cũ không nhận job sau teardown.
- [ ] Egress tới endpoint bị cấm được chặn và ghi audit.
- [ ] Host socket/mount/capability được kiểm tra bằng configuration review.
- [ ] Cleanup failure dẫn tới quarantine, không reuse.
- [ ] Credential revoke và storage destroy được xác minh từ nguồn authoritative.
- [ ] Metrics/alert phát hiện runner stale, credential còn active và tier mismatch.
- [ ] Runner image change được canary và test lại isolation.
- [ ] Exceptions có owner, expiry và review.

## 51. Nguyên tắc áp dụng

Thiết kế runner theo trust tier của source và quyền job. Tách PR/fork khỏi protected build và deployment bằng scheduler policy, identity, network, storage và execution boundary; không dựa vào runner label đơn lẻ. Mỗi job có workspace, HOME, TEMP, log spool, artifact staging và credential riêng. Cache là trust boundary cần namespace, producer lineage và kiểm tra integrity. Host mount, runtime socket, privileged mode, process namespace và metadata endpoint phải được inventory và giới hạn.

Runner tạm thời chỉ được coi là kết thúc khi job đã dừng, credential được revoke/hết hạn, runner bị deregister, ephemeral storage được hủy hoặc reset theo guarantee đã xác minh, và evidence teardown được ghi lại. Khi attestation, cleanup hoặc storage disposition không xác định, quarantine runner và không cấp job mới. Dùng negative tests với marker/credential giả để chứng minh job không truy cập chéo workspace, cache, identity hoặc network. Gắn test evidence, owner và remediation vào mỗi trust boundary để có thể review lại sau thay đổi runner image, scheduler, IAM hoặc runtime.
