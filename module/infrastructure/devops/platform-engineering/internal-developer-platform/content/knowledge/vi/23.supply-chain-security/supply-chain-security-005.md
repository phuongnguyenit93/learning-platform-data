# Cô lập tác vụ build và tác vụ có quyền tạo tài nguyên

## 1. Vì sao một pipeline build không nên giữ quyền tạo tài nguyên production?

Một developer tạo service `orders-api` từ **Internal Developer Platform (IDP)**. Template sinh repository và workflow CI. Khi pull request được mở, runner checkout source, cài dependencies, chạy tests, build image và đẩy artifact. Sau đó cùng workflow dùng một token có quyền tạo database, đăng ký service, cấp IAM và triển khai lên Kubernetes.

Thoạt nhìn, đây là cách tự động hóa thuận tiện: một pipeline làm mọi việc từ code tới production. Nhưng có một vấn đề về ranh giới tin cậy. **Source code và dependency trong pull request là đầu vào có thể không tin cậy**, trong khi quyền cấp tài nguyên có thể gây tác động lớn. Nếu code trong PR chạy trong job giữ token provisioning, một thay đổi độc hại có thể đọc credential từ environment, gọi API cloud, tạo tài nguyên ngoài scope hoặc thay đổi hạ tầng production.

Vấn đề này không được giải quyết chỉ bằng cách ký image hoặc thêm một scanner. Ngay cả khi artifact cuối cùng có chữ ký hợp lệ, **runner đã build nó có thể đã được cấp quá nhiều quyền trong lúc chạy mã chưa được tin cậy**. Tương tự, nếu task tạo resource chạy shell script do template hoặc repository cung cấp với admin token, một golden path có thể biến thao tác tự phục vụ thành đường leo thang đặc quyền.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP được thiết kế như **một sản phẩm nội bộ** giúp developer tự tạo service, cấp tài nguyên và triển khai qua các *golden paths*, dựa trên service catalog, template, self-service API, guardrail, vận hành nền tảng và đo trải nghiệm developer. Do đó, nền tảng cần thiết kế **hai miền thực thi với mức tin cậy và quyền khác nhau**:

- **Tác vụ build/validate:** xử lý source, dependency, template output và build scripts; mặc định xem input là không tin cậy, dùng runner cô lập, quyền ngắn hạn và không có quyền provisioning production.
- **Tác vụ provisioning/privileged:** thao tác với cloud, cluster, IAM, database, repository và platform control plane; nhận yêu cầu có cấu trúc đã được xác thực, policy-check và phê duyệt, dùng identity hẹp theo từng operation.

**Nguyên tắc trung tâm:** mã build không được tự mang quyền tạo tài nguyên chỉ vì nó nằm trong cùng pipeline. Build tạo ra **artifact và bằng chứng**; một control plane riêng xác minh yêu cầu rồi cấp quyền cho **provisioner** thực hiện side effect. Mối liên hệ giữa hai phần phải qua hợp đồng dữ liệu có thể kiểm tra, không qua việc chia sẻ token hoặc chạy chung một script có quyền rộng.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Nhận diện rủi ro khi untrusted build code và privileged provisioning dùng chung runner, token hoặc network.
2. Thiết kế trust boundary giữa source/build plane và resource control plane.
3. Tách runner, identity, filesystem, network, cache, secret và artifact handoff.
4. Xây provisioning broker nhận intent có cấu trúc, áp policy và cấp quyền ngắn hạn.
5. Thiết kế workflow plan/approve/apply có idempotency, audit, concurrency và cleanup.
6. Bảo vệ multi-tenant IDP khỏi cross-team access, confused deputy và privilege escalation.
7. Kiểm thử negative cases, sự cố runner, partial provisioning và thu hồi quyền.
8. Đo mức cô lập, độ tin cậy và thời gian developer nhận được tài nguyên sử dụng được.

## 2. Phân biệt build, release và provisioning

Ba hoạt động thường nằm cạnh nhau trong pipeline nhưng có **mục đích và mức quyền khác nhau**.

| Hoạt động | Mục tiêu | Đầu vào chính | Quyền thường cần |
| --- | --- | --- | --- |
| **Build/validate** | Kiểm tra source, chạy tests, tạo artifact | Code, dependency, build config | Đọc source/registry; ghi output vào workspace/artifact staging |
| **Release/publish** | Phát hành artifact bất biến và bằng chứng | Source revision đã duyệt, build output | Publish vào namespace được phép, ký/attest theo pipeline tin cậy |
| **Provision/apply** | Tạo/sửa/xóa tài nguyên và kết nối capability | Intent đã validate, plan, approval | Scoped cloud/platform/IAM permissions theo target |
| **Deploy/reconcile** | Đưa artifact vào môi trường và quan sát kết quả | Artifact digest, deployment spec | Quyền deploy giới hạn theo service/environment |
| **Operate/cleanup** | Điều chỉnh, backup, rotate, decommission | Resource identity và operation policy | Quyền vận hành riêng, có audit/approval theo rủi ro |

**Build không đồng nghĩa release.** Một PR có thể build để kiểm tra nhưng chưa đủ điều kiện phát hành. **Release không đồng nghĩa provision.** Artifact được phát hành không cần quyền tạo database hoặc thay đổi IAM. **Provision không nên chạy source code tùy ý** chỉ để thực hiện vài thao tác cloud.

### Ví dụ luồng service

- PR job: compile, unit test, SAST/SCA, tạo artifact thử nghiệm; không có cloud admin token.
- Trusted release job: build từ commit đã duyệt, tạo digest, SBOM/provenance/signature và publish artifact.
- Provisioning workflow: nhận request database từ IDP API, kiểm tra owner/quota/policy, tạo plan và thực thi qua adapter.
- Deployment workflow: xác minh digest và release evidence, triển khai vào namespace/service được cấp quyền.

Có thể dùng cùng một CI/CD orchestrator để điều phối các job, nhưng **mỗi job cần identity, runner, secret và quyền riêng**. Việc ở chung một sản phẩm CI không có nghĩa phải chung ranh giới bảo mật.

## 3. Threat model: điều gì có thể xảy ra khi hai miền dùng chung quyền?

Giả sử một workflow có token `cloud-admin` và chạy lệnh `npm install` trên source PR. Một package có install script độc hại có thể đọc biến môi trường hoặc filesystem, sau đó gửi token ra ngoài hoặc gọi cloud API. Không cần chiếm máy chủ CI; chỉ cần mã được pipeline thực thi trong context quá quyền.

| Đường tấn công | Nguyên nhân | Hậu quả có thể |
| --- | --- | --- |
| **Credential theft** | Build runner giữ token provisioning | Tạo/sửa/xóa cloud resource ngoài ý định |
| **Command injection** | Input template ghép vào shell script có quyền | Chạy lệnh tùy ý trong privileged job |
| **Dependency compromise** | Package install/build script chạy cùng credential | Exfiltrate secret hoặc sửa artifact |
| **Runner persistence** | Workspace/cache/daemon tái sử dụng giữa job | Mã độc tồn tại qua nhiều build |
| **Cache poisoning** | Cache từ PR không tin cậy được job release tin cậy dùng lại | Thay binary/dependency hoặc tool |
| **Artifact substitution** | Build output/tag bị đổi giữa scan và deploy | Deploy artifact chưa được đánh giá |
| **Confused deputy** | Provisioner dùng quyền service account rộng theo target do client gửi | Tạo resource cho team khác |
| **Cross-tenant access** | Không ràng buộc identity với service/team/environment | Đọc dữ liệu hoặc thay tài nguyên tenant khác |
| **Network pivoting** | Runner có egress vào control plane/metadata endpoint | Truy cập service nội bộ hoặc cloud metadata |
| **Approval bypass** | Build job tự gửi request apply và tự đánh dấu approved | Bỏ qua người duyệt và guardrail |
| **Partial failure abuse** | Retry provisioning không idempotent | Tạo resource trùng, tăng chi phí hoặc để lại quyền |
| **Cleanup failure** | Resource tạm không có TTL/owner | Tài nguyên tồn tại, tiếp tục phát sinh chi phí |

### Các tài sản cần bảo vệ

- Cloud credentials, Kubernetes service account, signing key, workload identity.
- Control plane API, policy bundles, quota/budget và approval records.
- Artifact registry, build caches, provenance/SBOM và release metadata.
- Repository, service catalog, tenant/team ownership.
- Production data, IAM policies, network, databases và secret stores.
- Audit trail, operation state và inventory resource.
- Runner host, container runtime, build workers và orchestrator credentials.

**Cần giả định source PR, dependency scripts, template input và generated code có thể độc hại.** Trust chỉ tăng khi revision, publisher, review và build path đáp ứng điều kiện cụ thể. Không mặc định mọi repository nội bộ đều an toàn.

## 4. Kiến trúc hai miền: untrusted build plane và privileged control plane

~~~mermaid
flowchart TD
    Dev["Developer / Pull Request"] --> Git["Source Repository"]
    Git --> BuildCtl["Build Orchestrator"]
    BuildCtl --> Runner["Ephemeral Isolated Build Runner"]
    Runner --> Tests["Tests / SAST / SCA"]
    Runner --> Artifact["Artifact + digest"]
    Tests --> Evidence["Scan evidence"]
    Artifact --> Evidence
    Evidence --> Registry["Artifact Registry / Evidence Store"]
    Registry --> Verify["Release / Artifact Verifier"]
    Dev --> API["IDP Self-service API"]
    API --> Auth["Identity + Authorization"]
    Auth --> Intent["Validated Capability Intent"]
    Intent --> Policy["Policy / Quota / Approval"]
    Policy --> Plan["Plan / Change Preview"]
    Plan --> Approve["Approval when required"]
    Approve --> Queue["Durable Provisioning Workflow"]
    Queue --> Broker["Privileged Provisioning Broker"]
    Broker --> Adapter["Scoped Resource Adapter"]
    Adapter --> Infra["Cloud / Kubernetes / IAM / DB"]
    Verify --> DeployGate["Deployment Admission"]
    DeployGate --> Runtime["Runtime / GitOps"]
    Queue --> Audit["Operation State + Audit"]
    Broker --> Audit
    Runtime --> Audit
~~~

Đây là sơ đồ logic; các thành phần có thể được triển khai trong một số dịch vụ hoặc nền tảng orchestration khác nhau. Những nguyên tắc không nên mất:

- Build runner không có credential provisioning production.
- Provisioner không checkout và chạy arbitrary source scripts từ PR.
- Artifact và evidence đi qua **digest-bound handoff**.
- Provisioner nhận intent/schema, không nhận shell command tùy ý.
- Quyền được xác định từ identity, service ownership, environment và policy.
- Mọi side effect có operation ID, audit, retry semantics và cleanup plan.
- Deploy admission xác minh artifact và target riêng với thao tác build.

### Không cần chia thành nhiều microservice bằng mọi giá

Một hệ thống nhỏ có thể dùng chung control plane process hoặc workflow engine, nhưng phải giữ **boundary ở identity, execution environment, API contract và quyền**. Tách process mà chia sẻ cùng admin token, network rộng và writable filesystem không tạo được isolation có ý nghĩa.

## 5. Trust boundary theo dữ liệu và quyền, không chỉ theo tên job

Một job tên `build` có thể đang giữ quyền publish hoặc deploy; một job tên `provision` có thể chạy template script. Đặt tên không tạo ranh giới.

### Bốn câu hỏi ở mỗi boundary

1. **Ai khởi tạo?** Human identity, CI workload, GitOps controller hay service account?
2. **Dữ liệu nào đi qua?** Source, artifact digest, plan, manifest, secret reference hay free-form script?
3. **Quyền nào đi cùng?** Read/write, cloud role, repository scope, network, secret và TTL?
4. **Ai thực thi?** Runner, broker, provider adapter, controller hay external service?

| Ranh giới | Điều được phép đi qua | Điều cần chặn |
| --- | --- | --- |
| PR → build runner | Source revision, build config, fixture | Production secret, admin token, host mounts |
| Build runner → artifact store | Artifact output, scan result, provenance request | Credential có thể ghi đè artifact đã phát hành |
| Release verifier → release record | Digest và evidence references đã xác minh | Metadata tự khai làm bằng chứng |
| Developer/CI → IDP API | Intent có schema, target, request identity | Shell command và actor tự khai |
| IDP API → provisioner | Validated plan, policy decision, scoped grant | Raw source repository hoặc token của người dùng |
| Provisioner → provider | API calls đã giới hạn resource/action | Quyền admin dùng chung và target không kiểm chứng |
| Runtime → audit | Operation/action/result metadata | Secret và payload nhạy cảm không cần thiết |

**Không chuyển credential qua boundary như dữ liệu thông thường.** Nếu một bước thực sự cần token, cấp token cho đúng workload identity, đúng audience, scope và thời hạn.

## 6. Chọn mức cô lập cho build runner

Build runner xử lý code có thể không tin cậy. Cách cô lập phụ thuộc threat model, độ nhạy của workload và hạ tầng hiện có.

| Mô hình | Đặc điểm | Phù hợp khi | Giới hạn cần đánh giá |
| --- | --- | --- | --- |
| **Shared long-lived worker** | Nhiều job dùng chung host/workspace | Chỉ với job cùng mức tin cậy rất hẹp | Persistence, cross-job contamination, cache và credential |
| **Ephemeral container** | Tạo container mới theo job | Workload tiêu chuẩn, cần tốc độ | Chia sẻ kernel; cấu hình mount/capabilities quan trọng |
| **Ephemeral VM** | VM riêng cho job, lifecycle ngắn | Mức cô lập cao hơn, code bên ngoài team | Chi phí, boot time, image maintenance |
| **MicroVM/sandbox runtime** | Boundary nhẹ hơn VM truyền thống tùy implementation | Build đa tenant với risk cao | Cần xác minh threat model và escape mitigations |
| **Dedicated runner pool** | Pool riêng theo trust tier | Workload nhạy cảm hoặc yêu cầu network riêng | Isolation giữa pool, lifecycle và capacity |
| **Remote build service** | Build thực thi ở dịch vụ riêng | Chuẩn hóa toolchain và policy tập trung | Trust provider, data residency, identity và egress |

### Chọn theo trust tier

- PR từ contributor chưa được tin cậy: ephemeral runner, không secrets, network giới hạn.
- Build từ protected branch: runner riêng và workload identity chỉ publish staging/artifact.
- Release signing: job riêng, chỉ nhận artifact đã được xác minh, có signing authority giới hạn.
- Build của plugin có độ tin cậy thấp: sandbox mạnh hơn, không mount host credentials.
- Workload có yêu cầu compliance: runner pool, logs, retention và network được quản trị riêng.

Không khẳng định container luôn không an toàn hoặc VM luôn an toàn tuyệt đối. **Cần xác minh cấu hình và khả năng cô lập thực tế**, gồm host mounts, privileged mode, kernel, daemon socket, device access, namespace, seccomp/AppArmor/SELinux hoặc cơ chế tương ứng.

## 7. Ephemeral runner: tạo mới, thực thi, hủy và chứng minh đã dọn

Runner tồn tại lâu có thể mang theo file tạm, process nền, credential cache, package manager cache và cấu hình bị thay đổi từ job trước.

### Lifecycle tham khảo

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> ALLOCATED
    ALLOCATED --> INITIALIZED
    INITIALIZED --> RUNNING
    RUNNING --> COLLECTING_OUTPUTS
    COLLECTING_OUTPUTS --> DESTROYING
    RUNNING --> DESTROYING: timeout / cancel / failure
    INITIALIZED --> DESTROYING: initialization failure
    DESTROYING --> DESTROYED
    DESTROYING --> CLEANUP_FAILED
    CLEANUP_FAILED --> RETRY_CLEANUP
    RETRY_CLEANUP --> DESTROYED
~~~

### Điều kiện cần có

- Runner được tạo từ image/toolchain có version và provenance.
- Mỗi job có workspace, identity và execution ID riêng.
- Không tái sử dụng writable filesystem hoặc process namespace giữa trust tiers.
- Credentials được cấp muộn, thu hồi/hết hạn sớm.
- Có timeout, CPU/memory/disk/PID quotas và giới hạn log.
- Kết quả cần giữ được copy ra artifact/evidence store trước khi hủy.
- Cleanup chạy cả khi cancel, timeout hoặc worker crash.
- Nếu cleanup thất bại, có inventory và cảnh báo để operator xử lý.
- Có thể đối chiếu runner ID → job → source revision → artifact digest.

**Ephemeral không có nghĩa tự động sạch.** Nếu runner tạo disk, volume, cloud resource hoặc credential ngoài lifecycle của chính nó, phải có cleanup controller và inventory riêng.

## 8. Không đưa secret provisioning vào build job

Một nguyên tắc đơn giản: **build job không cần token để tạo database hoặc thay đổi production IAM**. Nếu pipeline hiện tại cần token đó, hãy xem lại cách chia trách nhiệm.

### Các loại credential thường bị trộn lẫn

| Credential | Job có thể cần | Phạm vi nên giới hạn |
| --- | --- | --- |
| Source checkout token | PR/build | Read repository/commit cụ thể |
| Dependency registry token | Build | Read package namespace cần thiết |
| Artifact staging token | Build output | Write staging path riêng, không overwrite release |
| Release signing identity | Trusted release job | Sign/attest artifact đã xác minh |
| Provisioning identity | Privileged provisioner | Resource/action/team/environment cụ thể |
| Deployment identity | Deploy controller | Namespace/service/environment cụ thể |
| Cleanup identity | Cleanup controller | Chỉ xóa resource có owner/operation metadata hợp lệ |

### Những điều nên tránh

- Một token có cả quyền đọc source, publish image, tạo IAM và deploy production.
- Secret được truyền thành environment variable cho job chạy untrusted dependency install.
- Token của developer được lưu lâu dài trong CI.
- Runner mount file credential host hoặc container runtime socket không cần thiết.
- Dùng cloud instance metadata credentials mà mọi process trong runner đều truy cập được.
- Credential không có audience/TTL và không thể revoke theo job.

Nếu cần truy cập một service để kiểm tra integration, hãy dùng **mock/test identity** hoặc broker có scope hẹp. Đừng cấp credential production chỉ để chạy test.

## 9. Workload identity ngắn hạn cho từng job và operation

Workload identity giúp gắn quyền với **job/service identity** thay vì secret tĩnh dùng chung. Nhưng identity chỉ hữu ích khi trust policy kiểm tra đúng claims.

### Claims có thể cần ràng buộc

- Issuer/audience đúng cho service đích.
- Subject/workflow identity chính xác, không dùng wildcard rộng.
- Repository/project và immutable revision hoặc protected ref khi phù hợp.
- Environment/job context và runner pool.
- Actor/requester nếu workflow được khởi tạo bởi người.
- Expiry ngắn và cơ chế revoke.
- Permission scope gắn với action/resource.

### Hai identity khác nhau

**Build workload identity** có thể đọc source, dependency registry và ghi artifact vào staging namespace. **Provisioning workload identity** có thể gọi capability broker để tạo database cho một service cụ thể trong staging sau policy approval.

Không nên để build token được dùng trực tiếp trên cloud provider. Provisioner cần **identity riêng**, được cấp theo operation và resource target đã xác minh.

### Ví dụ mô hình claims minh họa

~~~json
{
  "iss": "https://issuer.example.internal",
  "aud": "idp-provisioning-broker",
  "sub": "workflow:platform/provisioner:environment:staging",
  "jobId": "job-6150",
  "operationId": "op-6150",
  "serviceRef": "team-commerce/orders-api",
  "environment": "staging",
  "exp": 1796112900
}
~~~

Các giá trị chỉ minh họa, không phải token thật. Không tự tin vào `serviceRef` hoặc `environment` chỉ vì chúng xuất hiện trong token; verifier phải kiểm tra chữ ký, issuer, audience, claims mapping và ràng buộc với request/approval phía backend.

## 10. Artifact handoff: chuyển kết quả build, không chuyển quyền của runner

Sau khi build, runner nên xuất ra **artifact và evidence** qua một kênh có integrity, rồi kết thúc. Provisioner không cần chạy lại script trong workspace của build runner.

### Hợp đồng handoff

| Trường | Mục đích |
| --- | --- |
| Artifact kind/name | Loại output: image, package, chart, bundle |
| Immutable digest | Định danh byte thực |
| Source revision | Truy vết source đã build |
| Build identity/provenance | Chứng minh builder/workflow theo policy |
| SBOM/scan refs | Inventory và kết quả kiểm tra gắn digest |
| Signature/attestation refs | Evidence có thể xác minh |
| Build status | Pass/fail/unknown và các checks bắt buộc |
| Producer/job ID | Liên kết audit |
| Retention/expiry | Chính sách lưu trữ |
| Consumer eligibility | Scope/environment được phép sau policy |

### Không handoff bằng cách chia sẻ workspace

- Không mount cùng thư mục writable giữa build job và privileged provisioner.
- Không để provisioner chạy `./deploy.sh` từ repo do PR tạo nếu script đó có thể thay đổi tùy ý.
- Không tin `buildSucceeded=true` do runner tự gửi nếu không có CI attestation/record đáng tin.
- Không dùng tag mutable làm khóa duy nhất.
- Không cho build runner sửa release record hoặc approval state.

Provisioner hoặc deployment controller nên lấy artifact theo **digest**, xác minh evidence và thực hiện hành động theo schema/adapter được quản lý.

## 11. Tách provisioning API khỏi shell execution

Một API tự phục vụ không nên nhận một chuỗi shell tùy ý rồi chạy bằng quyền cloud admin.

### Anti-pattern

~~~http
POST /v1/admin/execute
Content-Type: application/json

{
  "command": "terraform apply -auto-approve && kubectl ..."
}
~~~

Request như vậy không mô tả rõ tài nguyên, quyền, tác động, trạng thái hay rollback. Việc kiểm tra input trở nên khó; client có thể gửi lệnh vượt phạm vi.

### Hợp đồng theo capability

~~~http
POST /v1/capability-requests
Authorization: Bearer <workload-token>
Idempotency-Key: orders-db-staging-184
Content-Type: application/json

{
  "capability": "managed-relational-database",
  "serviceRef": "team-commerce/orders-api",
  "environment": "staging",
  "intent": {
    "profile": "small",
    "storageGiB": 20,
    "dataClass": "internal"
  }
}
~~~

Đây là ví dụ thiết kế. Backend phải lấy owner, tenant, quota, target và quyền từ nguồn tin cậy; payload chỉ thể hiện intent được schema cho phép. Provisioning adapter lựa chọn Terraform/provider/API phù hợp ở phía server.

### Tại sao API có cấu trúc tốt hơn?

- Policy hiểu được **action, resource và environment**.
- Có thể tạo plan/diff trước khi apply.
- Có thể cấp quyền chỉ cho đúng capability.
- Có operation ID và retry semantics.
- Có thể audit và đo kết quả.
- Không thực thi arbitrary code do developer gửi.
- Provider implementation có thể thay đổi mà contract sản phẩm vẫn ổn định.

## 12. Provisioning broker: một cổng thực thi quyền hẹp

**Provisioning broker** là thành phần tiếp nhận yêu cầu đã xác thực, kiểm tra quyền/policy và điều phối adapter có quyền giới hạn.

### Trách nhiệm của broker

1. Xác thực actor/workload identity.
2. Resolve service ownership, team, environment và resource scope.
3. Validate capability schema và domain invariants.
4. Kiểm tra quota, budget, policy, network/data classification.
5. Tạo plan và hiển thị tác động.
6. Yêu cầu approval nếu rule cần.
7. Tạo operation bền vững và cấp scoped grant.
8. Gọi adapter có quyền giới hạn.
9. Theo dõi kết quả, reconcile partial failure và cleanup.
10. Ghi audit và thu hồi quyền khi operation kết thúc.

### Adapter không nên trở thành admin proxy chung

Adapter database có thể chỉ có quyền tạo database trong project/namespace đã được chỉ định; adapter IAM chỉ cấp role nằm trong allowlist; adapter repository chỉ tạo repo trong namespace của team. Nếu mọi adapter dùng chung một credential admin, broker chỉ là một lớp API trước một quyền quá rộng.

### Tách quyền theo capability

| Adapter | Quyền tối thiểu gợi ý |
| --- | --- |
| Repository adapter | Create repo trong namespace/team đã xác thực |
| Database adapter | Create/update DB trong account/project/environment được cấp |
| Kubernetes adapter | Quản lý resource trong namespace/cluster scope phù hợp |
| IAM adapter | Cấp binding theo role allowlist, không tự tạo quyền admin |
| DNS adapter | Quản lý zone/record theo service ownership |
| Secret binding adapter | Tạo secret reference/role binding, không trả plaintext secret |
| Cleanup adapter | Xóa resource đã gắn owner/operation tag hợp lệ |

## 13. Plan/preview: cho thấy tác động trước khi cấp quyền thực thi

Một yêu cầu cấp database có thể tạo subnet/security group, instance, secret binding, backup policy và chi phí. Developer cần thấy **plan** và platform cần xác minh plan trước apply.

### Plan nên thể hiện

- Resource CREATE/UPDATE/DELETE/REPLACE.
- Service/team/environment và owner.
- Profile/size/region/retention và các assumptions.
- Network/IAM permissions cần cấp.
- Quota/budget check và cost estimate nếu có dữ liệu.
- Policy checks và approval requirements.
- Dependencies và ordering.
- Plan ID/revision, expiry và input hash.
- Những thay đổi nào làm plan mất hiệu lực.

### Ví dụ plan minh họa

~~~json
{
  "planId": "plan-6150",
  "serviceRef": "team-commerce/orders-api",
  "environment": "staging",
  "expiresAt": "2026-12-01T10:00:00Z",
  "changes": [
    {"action": "CREATE", "kind": "database", "name": "orders-db"},
    {"action": "CREATE", "kind": "secret-binding", "name": "orders-db-credentials"},
    {"action": "CREATE", "kind": "backup-policy", "name": "orders-db-backup"}
  ],
  "policy": {
    "decision": "ALLOWED",
    "checks": ["OWNER_VALID", "QUOTA_OK", "DATA_CLASS_ALLOWED"]
  },
  "approvalRequired": false
}
~~~

Đây là dữ liệu giả định, không phải plan thực tế. Cost estimate nếu không chắc phải ghi rõ unavailable/assumptions, không mặc định bằng 0.

### Plan không phải quyền vĩnh viễn

Nếu quota, owner, policy, input, artifact digest hoặc environment thay đổi, plan cần được đánh giá lại. Approval nên gắn với **plan hash/revision**, không chỉ với tên capability.

## 14. Approval và separation of duties

Không phải mọi thao tác đều cần người duyệt. Nhưng những hành động ảnh hưởng production, dữ liệu nhạy cảm, IAM rộng, xóa resource hoặc chi phí cao thường cần policy quyết định.

| Hành động | Ví dụ policy |
| --- | --- |
| Tạo preview namespace TTL ngắn | Có thể tự phục vụ trong quota |
| Tạo database staging profile chuẩn | Có thể tự động nếu data class/quota đạt |
| Tạo production database | Có thể yêu cầu owner/security/operations approval |
| Cấp quyền IAM đặc biệt | Review độc lập, scope hẹp, expiry |
| Public network exposure | Review theo risk policy |
| Xóa database có dữ liệu | Approval/backup/retention confirmation |
| Thay đổi cluster-wide policy | Chỉ platform/security roles có quyền |

### Approval phải gắn với đúng hành động

Một reviewer cần thấy target, plan diff, data class, environment, cost/impact và permission scope. **Approval của plan A không được tái sử dụng cho plan B** nếu tác động đã đổi. Build job không được tự phê duyệt request do chính nó tạo; approval identity cần tách khỏi requester khi policy yêu cầu.

## 15. Provisioner không được chạy code từ build workspace

Một lỗi kiến trúc phổ biến là dùng cùng workspace:

1. Build runner checkout repository.
2. Chạy dependency install và tests.
3. Tạo file `deploy.sh` từ template hoặc PR.
4. Chuyển cùng workspace cho job có cloud admin credentials.
5. Job chạy script đó để provision/deploy.

Đây là **đường truyền quyền qua filesystem**. Script có thể bị sửa hoặc được sinh từ input không tin cậy.

### Thay bằng handoff có cấu trúc

- Build runner xuất artifact/digest và evidence.
- IDP API nhận intent riêng và tạo plan.
- Provisioner chỉ xử lý request schema đã validate.
- Deployment controller lấy artifact theo digest và policy.
- Nếu cần cấu hình do repo cung cấp, parse/validate bằng schema và policy; không chạy arbitrary shell với quyền provisioning.
- Các thao tác có side effects thực hiện qua adapter/API có authorization.

**Không truyền script để truyền ý định.** Hãy truyền intent có thể hiểu và kiểm tra được.

## 16. Cô lập filesystem, workspace và container runtime

Build runner có thể ghi nhiều file và sinh output. Cần giới hạn nơi code có thể đọc/ghi.

### Kiểm soát filesystem

- Workspace riêng cho mỗi job và trust tier.
- Không mount host root, Docker socket hoặc credential directories trừ khi có threat model/biện pháp bảo vệ cụ thể.
- Root filesystem read-only khi phù hợp; writable temp volume có quota.
- Chặn symlink/path traversal khi unpack artifact.
- Giới hạn disk, inode, file count và archive expansion.
- Không chia sẻ writable volume giữa PR runner và release/provisioner.
- Tách cache writable khỏi cache được job đặc quyền tin cậy sử dụng.
- Cleanup cả file tạm và volume sau job.
- Không để runner tự mount secret store hoặc cloud metadata endpoint.

### Container runtime

Một container có thể bị cấu hình quá quyền qua `privileged`, host network, host PID, hostPath, capabilities hoặc socket mount. Chỉ dùng container isolation khi **cấu hình runtime** thực sự giới hạn các đường ấy. Với build code có mức tin cậy thấp, cân nhắc VM/microVM hoặc runner pool riêng theo threat model.

## 17. Cô lập network: build cần Internet không có nghĩa cần control plane

Build thường cần tải dependencies. Provisioner cần gọi cloud APIs. Hai nhu cầu không nên dùng chung một network policy rộng.

| Workload | Network access phù hợp |
| --- | --- |
| PR build | Git read, approved dependency proxies, artifact staging; không vào production control plane |
| Trusted release | Registry publish, signing/evidence endpoints được phép |
| SBOM/scanner | Artifact/evidence store và advisory source theo policy |
| Provisioner | Control plane/provider APIs cần thiết cho capability; không chạy arbitrary code |
| Deployment controller | Registry pull, cluster API trong environment scope |
| Cleanup controller | Resource APIs giới hạn theo owner/operation inventory |

### Những điểm cần kiểm soát

- Egress allowlist hoặc proxy theo workload.
- Chặn cloud metadata endpoints với build jobs không cần.
- Chặn network path tới Kubernetes API/production database từ untrusted runners.
- DNS/redirect/SSRF protection cho endpoint do user hoặc template cung cấp.
- Không dùng chung network namespace giữa trust tiers.
- Giới hạn inbound access vào runner, không expose debug ports.
- Kiểm soát service-to-service authentication và audience.
- Theo dõi egress bất thường, nhưng tránh ghi payload nhạy cảm.

**Network segmentation hỗ trợ least privilege**, nhưng không thay authorization. Nếu build runner gọi được provisioning broker, broker vẫn phải từ chối identity không đúng scope.

## 18. Cache và dependency reuse: nhanh nhưng không lây nhiễm giữa trust tiers

Cache có thể chứa package, compiler output, generated code, tool binary hoặc build layer. Một cache được PR không tin cậy ghi vào rồi release job tin cậy dùng lại có thể trở thành đường **cache poisoning**.

### Quy tắc cache

- Namespace theo repository/project, trust tier, toolchain và dependency lock hash.
- PR không tin cậy không được ghi vào cache mà release/signing job tin cậy đọc trực tiếp.
- Cache key không chỉ dùng branch hoặc package name; cần content identity và version.
- Xác minh integrity khi restore và pin registry/source.
- Không cache secret hoặc credential-bearing files.
- Giới hạn retention và cleanup cache.
- Có thể bỏ cache trong job đặc quyền nếu không chứng minh được provenance.
- Ghi cache hit/miss để đánh giá hiệu năng và nguồn.
- Khi toolchain/base image đổi, invalidation phải rõ.
- Kiểm thử malicious cache entry và archive metadata.

### Ví dụ phân tách

~~~text
cache/
  pr-untrusted/team-commerce/orders-api/
  protected-build/team-commerce/orders-api/
  trusted-release/platform/
  provisioner-tools/platform/
~~~

Tên thư mục chỉ là minh họa. **Quyền đọc/ghi phải được cưỡng chế bằng storage policy**, không chỉ phân chia prefix trong key.

## 19. Cô lập multi-tenant: serviceRef không phải bằng chứng quyền

IDP có thể phục vụ nhiều team trên cùng control plane. Provisioner phải xác minh target từ catalog/ownership backend và quyền của actor.

### Rủi ro cross-tenant

- Developer đổi `serviceRef` trong request thành service của team khác.
- CI workload identity từ repo A yêu cầu provision tài nguyên cho team B.
- Cache hoặc workspace chứa dữ liệu giữa hai tenant.
- Token broker phát token scope toàn cluster thay vì namespace.
- Adapter tin `team` trong payload thay vì tra ownership thật.
- Log/evidence của team này lộ sang team khác.
- Cleanup job xóa resource chỉ dựa trên tên có thể trùng.

### Kiểm soát

1. Xác thực issuer/audience/subject của actor/workload.
2. Resolve service owner/team từ nguồn authoritative.
3. Kiểm tra relationship actor ↔ repository ↔ service ↔ environment.
4. Gắn tenant/resource scope vào operation record.
5. Cấp token theo target đã resolve, không theo raw client input.
6. Adapter kiểm tra resource identity và ownership lần cuối.
7. Có negative tests cross-tenant cho read/write/delete.
8. Audit actor, service, operation và provider resource ID.
9. Cô lập cache, logs, artifact namespace và secret references.
10. Tránh IDOR qua endpoint tra operation/resource ID.

## 20. Tách control plane và data plane trong provisioning

**Control plane** quyết định ai được yêu cầu điều gì, policy nào áp dụng, plan nào được duyệt và workflow nào được thực hiện. **Data plane/adapter** thực hiện hành động trên cloud, cluster, Git provider hoặc database.

### Ranh giới đề xuất

| Control plane | Privileged executor/adapter |
| --- | --- |
| AuthN/AuthZ, service ownership | Workload identity giới hạn theo provider |
| Capability schema/domain validation | API calls có cấu trúc |
| Policy/quota/approval | Chỉ thực thi decision/grant hợp lệ |
| Plan/diff/approval record | Apply exact approved plan |
| Operation state/orchestration | Provider step execution và reconciliation |
| Audit/telemetry | Emit resource IDs, result và action evidence |
| Revocation/disable decisions | Stop/cancel/cleanup theo khả năng provider |

Không để adapter tự nhận raw request rồi tự quyết định có được phép hay không mà thiếu policy context. Ngược lại, control plane không nên lưu cloud admin credential hoặc thực hiện mọi provider call trực tiếp trong request handler.

### Một quy tắc hữu ích

**Control plane quyết định; executor thực thi trong giới hạn được cấp; provider vẫn là nơi xác nhận side effect.** Mỗi lớp cần xác minh đầu vào của mình, không dựa vào một quyết định boolean truyền qua nhiều tầng mà không có scope.

## 21. Workflow provisioning bền vững: request, plan, approve, apply, verify

Provisioning có thể kéo dài từ vài giây tới nhiều phút, có thể chờ approval, provider throttling hoặc resource readiness. Không nên giữ HTTP request mở để chạy toàn bộ công việc.

### Vòng đời tham khảo

~~~mermaid
sequenceDiagram
    participant Dev as Developer / CI
    participant API as IDP API
    participant Policy as Policy + Quota
    participant WF as Durable Workflow
    participant Broker as Privileged Broker
    participant Cloud as Resource Provider
    Dev->>API: Submit capability intent
    API->>Policy: Validate actor, target, quota
    Policy-->>API: Decision + plan
    API-->>Dev: Plan / approval requirements
    Dev->>API: Confirm approved plan
    API->>WF: Create operation
    WF->>Broker: Request scoped execution grant
    Broker->>Cloud: Apply exact planned changes
    Cloud-->>Broker: Resource IDs / provider result
    Broker-->>WF: Step result
    WF->>Cloud: Verify observed resource state
    WF-->>API: Operation status + resource refs
    API-->>Dev: READY / FAILED / WAITING
~~~

### Các giai đoạn cần phân biệt

1. **Submit:** ghi nhận ý định, actor và request identity.
2. **Validate:** schema, owner, environment, quota, policy.
3. **Plan:** dự kiến tác động, dependency, cost và approval.
4. **Approve:** quyết định có thẩm quyền gắn với plan revision.
5. **Apply:** cấp quyền tạm và thực thi các bước cần thiết.
6. **Verify:** kiểm tra trạng thái thực tế của resource.
7. **Bind:** đăng ký service binding/secret reference/metadata cần thiết.
8. **Complete:** chỉ báo thành công khi completion contract đạt.
9. **Reconcile:** xử lý drift, partial failure và retry.
10. **Cleanup/decommission:** có workflow riêng, có kiểm soát dữ liệu và ownership.

**HTTP 202 Accepted chỉ có nghĩa yêu cầu đã được tiếp nhận**, không có nghĩa database đã sẵn sàng hoặc resource đã được tạo thành công.

## 22. Operation ID và trạng thái có thể phục hồi

Mỗi provisioning request nên có **request ID** và **operation ID** ổn định. Khi client timeout hoặc pipeline restart, nó có thể truy lại trạng thái mà không gửi lệnh tạo resource mới.

### Operation record gợi ý

~~~json
{
  "operationId": "op-6150",
  "requestId": "req-6150",
  "type": "managed-database.provision",
  "serviceRef": "team-commerce/orders-api",
  "environment": "staging",
  "actor": {
    "type": "workload",
    "id": "workflow:orders-api"
  },
  "state": "RUNNING",
  "planRevision": "plan-6150-v3",
  "steps": [
    {"id": "create-database", "state": "SUCCEEDED"},
    {"id": "create-secret-binding", "state": "RUNNING"},
    {"id": "verify-connectivity", "state": "PENDING"}
  ],
  "resourceRefs": [],
  "createdAt": "2026-12-01T08:15:00Z",
  "updatedAt": "2026-12-01T08:16:00Z"
}
~~~

Đây là ví dụ cấu trúc, không phải operation thực. State cần được lưu bền vững; không chỉ nằm trong memory của worker.

### Operation status và resource readiness khác nhau

| Operation state | Resource state | Ý nghĩa |
| --- | --- | --- |
| RECEIVED | Chưa tồn tại | Đã ghi nhận request |
| WAITING_APPROVAL | Chưa thay đổi | Đang chờ review |
| RUNNING | PROVISIONING | Workflow đang tạo resource |
| VERIFYING | NOT_READY | Resource tồn tại nhưng chưa đạt điều kiện dùng |
| SUCCEEDED | READY | Completion contract của operation đạt |
| FAILED | PARTIAL | Một phần side effect đã xảy ra |
| SUCCEEDED | DEGRADED về sau | Operation lịch sử đã hoàn tất, resource hiện suy giảm |

Một operation tạo PR có thể SUCCEEDED khi PR được tạo; operation deploy có thể SUCCEEDED khi rollout/health đạt. **Định nghĩa success theo loại operation**, không dùng chung một nhãn cho mọi giai đoạn.

## 23. Idempotency: retry không tạo resource trùng

Provisioning có side effect và có thể thất bại sau khi provider đã thực hiện thao tác nhưng trước khi client nhận response. Nếu client retry mà không có idempotency, có thể tạo hai database hoặc hai binding.

### Hợp đồng idempotency

- Client gửi `Idempotency-Key` ổn định cho **một ý định**.
- Backend lưu key trong scope actor/tenant/capability, cùng payload fingerprint.
- Cùng key + cùng payload trả lại request/operation đã có.
- Cùng key + payload khác trả conflict, không thay đổi request cũ.
- Concurrent requests với cùng key được xử lý atomic.
- Thời hạn lưu key và hành vi sau expiry được công bố.
- Workflow từng bước có idempotency/reconciliation riêng với provider.
- Nếu provider timeout không rõ side effect, đọc/đối soát resource trước khi thử lại.
- Retry không được tạo grant hoặc resource trùng.
- Audit giữ request ID, operation ID và provider reference.

### Key phản ánh điều gì?

Nếu mỗi PR cần một preview environment riêng, key cần gắn với PR/commit theo ý định đó. Nếu một service chỉ có một database staging lâu dài, key cần phản ánh resource identity hoặc desired operation, không phải mỗi lần build. **Thiết kế key theo semantics**, không chỉ nối timestamp ngẫu nhiên.

### Minh họa retry

~~~text
CI gửi request (key=orders-db-staging)
        |
Backend ghi nhận req-6150 / op-6150
        |
Provider tạo database nhưng response bị mất
        |
CI retry cùng key + payload
        |
Backend tìm op-6150 và reconcile provider state
        |
Trả lại op-6150; không tạo database thứ hai
~~~

## 24. Concurrency và plan freshness: approval phải gắn với điều được duyệt

Hai developer có thể đồng thời thay đổi cùng resource. Một plan tạo lúc quota còn 10 GiB hoặc resource version 17 có thể không còn đúng khi apply.

### Các điều kiện gắn với plan

- **Input fingerprint:** hash/canonical representation của intent.
- **Resource version/ETag:** trạng thái target lúc plan.
- **Policy version:** rule set đã đánh giá.
- **Quota/budget snapshot:** thời điểm và phạm vi.
- **Environment/owner:** service và team được xác minh.
- **Approval identity/scope:** người duyệt và quyền phê duyệt.
- **Expiry:** thời điểm plan/approval không còn dùng được.
- **Artifact digest:** nếu provisioning/deployment liên quan artifact.
- **Side-effect summary:** resource create/update/delete.

### Khi apply

1. Kiểm tra plan ID và revision.
2. So sánh request fingerprint.
3. Đọc lại resource version/ETag và ownership.
4. Đánh giá lại policy/quota nếu dữ liệu đã thay đổi.
5. Xác minh approval còn hiệu lực và đúng scope.
6. Nếu plan stale, trả về yêu cầu tạo plan mới hoặc review lại.
7. Không tự apply plan cũ như thể lỗi chỉ là timeout.

**Approval là quyết định về một diff cụ thể.** Nếu diff thay đổi, phải đánh giá lại; không chỉ dựa vào tên resource hoặc ticket ID.

## 25. Cấp quyền tạm theo operation, không gắn quyền vĩnh viễn vào runner

Provisioner có thể cần quyền gọi cloud API trong một khoảng ngắn. Nên cấp quyền **sát thời điểm thực thi** và giới hạn theo operation.

### Execution grant nên ràng buộc

- Operation ID và plan revision.
- Workload identity của provisioner.
- Actor/requester đã được xác thực.
- Service/team/tenant và resource target.
- Allowed actions và resource selectors.
- Cloud account/project/cluster/namespace.
- Audience của API đích.
- Expiry, revocation và maximum duration.
- Approval/evidence reference khi cần.
- Nonce hoặc execution context chống reuse theo khả năng hệ thống.

### Ví dụ scope minh họa

~~~json
{
  "grantId": "grant-6150",
  "operationId": "op-6150",
  "audience": "database-provisioner",
  "actions": ["database.create", "database.describe"],
  "resources": ["project/staging/team-commerce/orders-api/*"],
  "environment": "staging",
  "expiresAt": "2026-12-01T08:25:00Z"
}
~~~

Dữ liệu là ví dụ, không phải credential thật. Provider IAM có thể không hỗ trợ chính xác các selectors này; khi đó cần adapter/broker enforce phần scope còn lại và ghi rõ giới hạn.

### Thu hồi khi workflow kết thúc

- Token/grant hết hạn hoặc revoke.
- Không để runner cache credential cho job tiếp theo.
- Nếu operation bị cancel, ngừng cấp thêm step grants và revoke grants còn hiệu lực khi an toàn.
- Nếu worker crash, grant vẫn phải hết hạn theo TTL độc lập với process.
- Nếu incident, có cơ chế revoke theo operation/component/identity.
- Ghi audit grant issued/used/denied/revoked mà không log token.

## 26. Adapter và provider API: chia quyền theo action/resource

Một broker có thể điều phối nhiều adapter. Mỗi adapter cần một contract nhỏ, rõ và kiểm tra target.

### Ví dụ adapter database

**Input:** capability intent đã validate, operation ID, target project/environment, grant.

**Allowed operations:** create database theo profile, describe, bind approved network, tạo secret reference, kiểm tra readiness.

**Không tự làm:** tạo IAM admin role tùy ý, đổi network toàn project, đọc toàn bộ secret, thực thi Terraform script do client gửi.

### Ví dụ adapter IAM

- Chỉ cấp role trong allowlist.
- Chỉ bind principal đã được xác thực.
- Không tự tạo custom role quyền wildcard nếu không có approval đặc biệt.
- Kiểm tra resource hierarchy và tenant ownership.
- Có expiry/revoke nếu provider hỗ trợ.
- Ghi actual role binding và provider request ID.

### Ví dụ Kubernetes adapter

- Chỉ thao tác namespace/resource được cấp.
- Không mặc định dùng cluster-admin.
- Admission policies vẫn áp dụng khi adapter gửi manifest.
- Giới hạn CRD/cluster-scoped resources.
- Không mount hostPath hoặc privileged pod ngoài policy.
- Kiểm tra rollout và actual image digest.

**Adapter không phải một shell proxy.** Nếu cần Terraform/Helm/kubectl ở backend, code và module thực thi phải được platform quản lý, pin version, review và chạy trong boundary riêng.

## 27. Terraform/IaC execution: state và provider credentials cần boundary riêng

Một số IDP dùng Terraform, Pulumi, Crossplane hoặc IaC engine khác để provision. Những công cụ này có thể thực thi provider/plugin code, đọc state và giữ thông tin nhạy cảm.

### Rủi ro cần kiểm soát

- State file chứa secret hoặc metadata nhạy cảm.
- Provider plugin chạy code trong quá trình plan/apply.
- Backend state bị đọc/ghi sai tenant.
- Một job có thể apply workspace của team khác.
- Plan file cũ được áp dụng sau khi input/policy thay đổi.
- Module source/tag mutable hoặc dependency không được pin.
- Apply runner có credential vượt phạm vi module.
- State lock không được giải phóng sau crash.
- Output chứa password/token bị đưa vào log hoặc CI artifact.

### Biện pháp

- Workspace/state partition theo tenant/service/environment.
- Backend encryption, access control và audit.
- Provider/module version pinning và nguồn được duyệt.
- Runner cô lập riêng cho plan/apply, identity theo operation.
- Plan artifact có integrity, revision, expiry và target binding.
- Apply kiểm tra plan đúng bản đã duyệt và state version còn hợp lệ.
- Redact sensitive outputs; không xuất raw state cho developer không có quyền.
- Có state lock, recovery và runbook khi worker crash.
- Không chạy module do PR thay đổi trong job có quyền production trước khi qua review/policy.

**Plan cũng có thể thực thi một phần logic provider/data source.** Không mặc định plan là hoàn toàn vô hại; cần xem provider behavior và quyền của runner.

## 28. Quản lý secret: broker cấp reference, không đưa plaintext đi khắp pipeline

Provision database có thể cần password, certificate hoặc connection string. Tác vụ build không cần nhận secret này.

### Mô hình an toàn hơn

1. Provisioner tạo resource và yêu cầu secret broker sinh/đăng ký credential.
2. Secret được lưu trong secret manager theo path/identity được quản lý.
3. Service nhận **secret reference hoặc workload identity binding**.
4. Runtime workload lấy secret trực tiếp khi được phép.
5. Provisioning workflow chỉ nhận metadata cần để hoàn thành binding, tránh in plaintext.
6. Rotation/revoke được quản lý theo lifecycle.
7. CI/build runner chỉ nhận mock credentials hoặc test secret không có quyền production.

### Những điều cần tránh

- Password xuất hiện trong Terraform output, plan log hoặc operation response.
- Secret truyền qua build artifact hoặc repository generated.
- Build runner mount secret store production.
- Provisioner ghi plaintext vào tag/annotation hoặc error message.
- Secret được copy vào env của mọi workflow step.
- Secret không có owner/rotation policy.
- Cleanup resource nhưng quên revoke credential hoặc service binding.

### Secret reference minh họa

~~~yaml
connection:
  endpoint: "db-staging.example.internal"
  credentialRef:
    provider: internal-secret-manager
    path: "teams/team-commerce/services/orders-api/staging/database"
    accessMode: workload-identity
~~~

Đây là schema giả định. Tên provider/path không đại diện hệ thống thực. Quan trọng là **service runtime có quyền lấy credential theo identity**, còn build runner không cần thấy giá trị bí mật.

## 29. Provisioning workflow phải chịu được partial failure

Provisioning nhiều tài nguyên không phải một transaction nguyên tử. Database có thể tạo thành công nhưng secret binding lỗi; IAM binding có thể xong nhưng DNS chưa cập nhật.

### Phân loại kết quả

| Trạng thái | Ví dụ | Hành động |
| --- | --- | --- |
| **No side effect** | Validation fail trước apply | Trả lỗi, không cleanup |
| **Complete success** | Resource + binding + readiness đạt | Mark operation SUCCEEDED |
| **Partial success** | DB đã tạo, binding lỗi | Lưu resource ref, retry bước phù hợp hoặc cleanup |
| **Unknown outcome** | Provider timeout sau request create | Reconcile trước retry |
| **Compensating action failed** | Cleanup DB không thành công | Cảnh báo, giữ inventory và incident/task |
| **Irreversible side effect** | Dữ liệu đã ghi hoặc external notification đã gửi | Không giả vờ rollback; cần remediation riêng |

### Saga/compensation

Workflow có thể dùng các bước bù trừ thay vì rollback nguyên tử:

- Create database → nếu binding fail, giữ resource trong state PARTIAL và retry binding.
- Create preview namespace → nếu deploy fail, cleanup namespace nếu không có dữ liệu cần giữ.
- Add IAM binding → nếu step sau fail, revoke binding theo operation ID.
- Create external repo → nếu catalog registration fail, có thể retry registration; chỉ xóa repo khi policy xác định an toàn.

**Không tự động xóa mọi resource khi workflow thất bại.** Có thể đã có dữ liệu, side effect không thể đảo hoặc cleanup nguy hiểm. Compensation cần biết resource ownership, data retention và action semantics.

## 30. Cleanup và TTL: tài nguyên tạm phải có vòng đời

Preview environment, ephemeral database và build sandbox có thể bị bỏ quên sau khi PR đóng hoặc operation lỗi.

### Metadata ownership tối thiểu

- Service/team owner.
- Environment và capability.
- Operation ID/request ID tạo ra resource.
- Creator workload identity.
- Creation time và expiry/TTL.
- Policy/profile được áp dụng.
- Resource provider ID.
- Cleanup policy và retention exception.
- Current state và last observed time.

### Quy trình cleanup

1. Xác định resource đã tới expiry/trigger.
2. Resolve resource ID từ inventory đáng tin.
3. Kiểm tra owner, environment, protection/retention policy.
4. Xác nhận không có dependency/consumer còn sử dụng.
5. Tạo cleanup operation có idempotency.
6. Cấp cleanup identity chỉ có quyền xóa resource thuộc scope.
7. Thực hiện delete/disable/secret revoke theo thứ tự an toàn.
8. Verify provider state và ghi kết quả.
9. Nếu cleanup fail, retry có giới hạn và cảnh báo owner/operator.
10. Giữ audit record theo retention; không xóa dấu vết chỉ vì resource đã biến mất.

### TTL không thay thế authorization

Không cho cleanup controller xóa resource chỉ vì label `expiresAt` do client tự ghi. Nó phải kiểm tra owner/operation lineage và policy tại backend; label chỉ là tín hiệu thời gian.

## 31. Cancel và timeout: dừng đúng bước, không bỏ lại quyền

Khi developer hủy operation, workflow có thể đang ở giữa provider call. Hủy process local không đảm bảo provider đã dừng.

### Hợp đồng cancel nên xác định

- Có thể cancel ở state nào?
- Provider call đang chạy có hỗ trợ cancellation không?
- Nếu không cancel được, operation chuyển sang CANCEL_REQUESTED/CANCEL_PENDING?
- Side effects đã tạo được giữ hay cleanup?
- Grants/token còn hiệu lực bao lâu?
- Client nhận được operation status nào?
- Ai chịu trách nhiệm nếu cleanup không thể tự hoàn thành?

### Timeout ở client và timeout workflow khác nhau

- **Client wait timeout:** client ngừng chờ; operation có thể tiếp tục.
- **Step timeout:** một provider step quá thời gian; outcome có thể unknown.
- **Workflow deadline:** tổng thời gian tối đa; phải có policy cho partial effects.
- **Credential expiry:** grant hết hạn; step tiếp theo cần reauthorize.
- **Resource readiness timeout:** resource tồn tại nhưng chưa đạt READY.

Không chuyển mọi timeout thành FAILED rồi gửi create request mới. Với provider timeout, **reconcile actual state trước khi retry**.

## 32. Reconciliation: desired state, observed state và drift

Một provisioning controller có thể lưu desired intent và liên tục đối chiếu provider state.

| Khái niệm | Ví dụ |
| --- | --- |
| Desired state | Database profile `standard`, backup enabled |
| Observed state | Provider hiện có profile `small`, backup disabled |
| Drift | Hai trạng thái khác nhau |
| Reconciliation | Quyết định sửa provider, cập nhật desired state hay yêu cầu review |
| Operation history | Ai yêu cầu thay đổi và operation nào đã tác động |

### Quy tắc quan trọng

- Không tự động "sửa drift" nếu hành động có thể phá dữ liệu hoặc thay đổi security posture mà không có policy.
- Phân biệt drift do thay đổi ngoài IDP với provider normalization.
- Dùng ETag/version để tránh ghi đè cập nhật đồng thời.
- Với resource được GitOps quản lý, xác định nguồn desired state authoritative.
- Ghi operation/reconciliation reason và actor.
- Nếu quyền đã bị revoke, controller không tiếp tục dùng token cũ để reconcile.
- Đưa trạng thái DEGRADED/DRIFTED tới service catalog để developer/operator hiểu.

## 33. GitOps: build không có quyền apply chỉ vì nó tạo ra manifest

Template có thể sinh Kubernetes YAML hoặc Terraform config. Build job nên kiểm tra manifest và tạo artifact/PR; GitOps controller hoặc provisioning control plane mới thực hiện apply sau policy.

### Luồng gợi ý

~~~mermaid
flowchart TD
    PR["Developer PR"] --> Build["Untrusted build / validation"]
    Build --> Check["Policy checks + rendered manifests"]
    Check --> Review["PR review / required checks"]
    Review --> Merge["Approved desired-state commit"]
    Merge --> GitOps["GitOps controller"]
    GitOps --> Admission["Policy + artifact verification"]
    Admission --> Apply["Scoped deployment/provisioner"]
    Apply --> Observe["Observed resource state"]
    Observe --> Catalog["IDP service catalog / operation status"]
~~~

### Điều cần giữ rõ

- PR build không giữ production cluster credentials.
- Merge không tự động bỏ qua admission.
- GitOps controller có identity theo cluster/namespace/environment.
- Manifest có owner/serviceRef và resource scope được kiểm tra.
- Image references dùng digest hoặc cơ chế resolve/pin có kiểm soát.
- Plan/diff và approval gắn với exact revision.
- Controller chỉ quản lý resource mà nó có quyền.
- Resource drift và reconciliation có audit.
- Nếu provisioning resource ngoài GitOps, ownership boundaries giữa API và Git phải rõ.

**Không để hai control plane ghi đè cùng một resource** mà không có ownership contract.

## 34. Durable workflow và queue: worker không giữ state duy nhất

Một queue/job system giúp tách API request khỏi thời gian thực thi. Nhưng nếu state chỉ nằm trong queue message hoặc process memory, restart có thể làm mất operation.

### Thành phần bền vững

- Request/operation database.
- Step state, attempt count và provider request IDs.
- Idempotency records.
- Plan hash/revision và approval references.
- Scoped grant metadata (không lưu plaintext token).
- Resource references và ownership tags.
- Retry schedule/dead-letter state.
- Audit events.
- Cleanup/compensation tasks.

### Quy tắc worker

- Worker có thể restart và tiếp tục từ state đã lưu.
- Mỗi step có idempotency key/reconciliation handler.
- Worker không tự tăng privilege khi retry.
- Queue message chỉ chứa reference cần thiết, không chứa secret.
- Job execution identity không được suy từ user-supplied field.
- Dead-letter queue có owner và quy trình replay có kiểm soát.
- Replayed operation phải revalidate approval/policy nếu đã stale.
- Không chạy cùng payload qua worker pool có trust tier cao hơn nếu chưa kiểm tra.

## 35. Rate limit, quota và giới hạn blast radius

Self-service có thể tạo nhiều resource cùng lúc do bug, loop trong CI hoặc người dùng vô tình submit lặp.

### Các lớp giới hạn

| Lớp | Ví dụ |
| --- | --- |
| Per-user/workload | Số request đồng thời hoặc tốc độ submit |
| Per-team | Database count, CPU/storage quota, budget |
| Per-service | Số preview environments, deployment concurrency |
| Per-environment | Production change window, approval threshold |
| Per-capability | Max storage/profile/region và provider API limits |
| Per-provider | Rate limit, concurrency, retry budget |
| Per-operation | Max steps, max duration, resource count, cost ceiling |

Quota nên được kiểm tra trước plan và revalidate trước apply nếu trạng thái thay đổi. Rate limit cần trả lỗi có cấu trúc/Retry-After. **Không dùng quota như quyền truy cập**; actor vẫn cần authorization riêng.

## 36. Resource naming và ownership metadata để cleanup không nhầm

Tên resource có thể bị trùng, đổi hoặc không duy nhất. Cleanup chỉ dựa trên tên service là nguy hiểm.

### Resource identity cần giữ

- Provider-native immutable ID.
- Resource type và account/project/cluster.
- Tenant/team/service ownership đã xác thực.
- Operation ID tạo ra hoặc nhận quản lý.
- Capability và lifecycle.
- Creation timestamp, expiry và policy.
- Dependencies/relationships.
- Provider tags/labels có thể dùng để tìm kiếm, nhưng cần đối chiếu inventory authoritative.

### Không xóa theo label đơn lẻ

Một user có thể gắn label `owner=team-commerce` lên resource của team khác nếu provider cho phép. Cleanup controller cần đối chiếu provider ID với operation/inventory record, kiểm tra scope và policy trước khi delete. Nếu ownership mơ hồ, chuyển REVIEW_REQUIRED thay vì đoán.

## 37. Audit: ghi cả ai yêu cầu và workload nào thực thi

Một thao tác provisioning thường có nhiều danh tính:

- Người developer yêu cầu.
- CI workload gửi request.
- Platform API xác thực và tạo operation.
- Provisioner workload thực thi.
- Provider ghi nhận service account/role.
- Người duyệt chấp thuận plan.

Nếu audit chỉ ghi `system`, khó điều tra. Cần phân biệt **requester, approver, executor và provider principal**.

### Audit event minh họa

~~~json
{
  "event": "idp.resource.provisioned",
  "requestId": "req-6150",
  "operationId": "op-6150",
  "requester": {
    "type": "workload",
    "id": "ci:team-commerce/orders-api"
  },
  "approver": {
    "type": "human",
    "id": "reviewer-42"
  },
  "executor": {
    "type": "workload",
    "id": "idp:database-provisioner"
  },
  "target": {
    "serviceRef": "team-commerce/orders-api",
    "environment": "staging",
    "providerResourceId": "db-9281"
  },
  "decision": "SUCCEEDED",
  "policyVersion": "provisioning-policy-7",
  "timestamp": "2026-12-01T08:20:00Z"
}
~~~

Dữ liệu giả định. Không log token, password, private key hoặc raw secret output. Audit phải có retention, access control và integrity; cần bảo vệ khỏi sửa bởi chính workload được audit.

## 38. Observability: đo operation và side effect xuyên suốt

Một provisioning workflow cần correlation từ request tới provider resource. Không nên chỉ nhìn CI job xanh.

### Correlation fields

- Request ID, operation ID, idempotency key fingerprint.
- ServiceRef, owner/team, environment, capability.
- Build job/release ID và artifact digest nếu có liên quan.
- Plan ID/revision và policy version.
- Provisioner identity/grant ID (không phải token).
- Provider request ID/resource ID.
- Step name, attempt, timestamps và error code.
- Approval reference và actor.
- Cleanup/reconciliation operation.

### Metric hữu ích

| Metric | Mục đích |
| --- | --- |
| Provision request acceptance rate | API có tiếp nhận request hợp lệ không |
| Time to plan / approval | Chậm ở validation hay review |
| Time to resource READY | Developer chờ bao lâu tới kết quả dùng được |
| Step retry / unknown outcome rate | Provider/API có bất ổn hoặc semantics chưa rõ |
| Partial provisioning rate | Workflow hay lỗi ở đâu |
| Duplicate resource rate | Idempotency có hiệu lực không |
| Privileged grant duration | Quyền tồn tại bao lâu |
| Grant revoke lag | Thu hồi có kịp không |
| Cleanup success / orphan count | Resource tạm có được dọn |
| Cross-tenant denial | Authorization có chặn request sai |
| Runner isolation violations | Có mount/network/credential sai policy |
| Cost per operation | Tác động tài chính của self-service |

Không chỉ tối ưu **request accepted**. Developer cần resource READY; security cần biết quyền và side effects được kiểm soát.

## 39. Khi runner hoặc provisioner gặp sự cố

| Sự cố | Rủi ro | Hành động phù hợp |
| --- | --- | --- |
| Build runner bị compromise | Source/cache/artifact tampering, credential theft | Isolate runner, revoke identity, kiểm tra output và provenance |
| Provisioner worker crash | Operation đang chạy dở | Đọc durable state, reconcile provider, không blind retry |
| Provider timeout | Side effect unknown | Tra provider request/resource ID trước khi retry |
| Grant broker outage | Không cấp quyền mới | Hold operation, không dùng credential dự phòng rộng |
| Queue backlog | Provisioning trễ, approval hết hạn | Hiển thị WAITING/STALE, revalidate khi resume |
| Cleanup failure | Orphan resource/chi phí | Inventory, retry có giới hạn, cảnh báo owner |
| Policy service outage | Không xác minh được quyết định | Fail-safe theo risk tier, không tự ALLOW |
| Registry/evidence outage | Không verify artifact | Giữ deploy/release theo policy |
| Network partition | Worker và control plane không đồng bộ | Durable leases, idempotency, reconciliation |
| Token bị lộ | Privilege abuse | Revoke, rotate, audit operations, incident response |

### Hai runbook khác nhau

**Build runner incident** tập trung vào source, cache, artifact, signing evidence và runner identity. **Provisioner incident** tập trung vào grants, provider principals, resource changes, partial state, cleanup và quyền đã sử dụng. Hai runbook liên kết bằng operation/artifact IDs nhưng không gộp trách nhiệm.

## 40. Kiểm thử kiến trúc tách quyền

Cần kiểm thử không chỉ việc provision thành công mà cả **build code cố gắng sử dụng quyền mà nó không nên có**.

### Negative tests bắt buộc

- PR job không đọc được production secrets.
- PR job không gọi được cloud/Kubernetes provisioning API.
- Dependency install script không lấy được token release/provisioner.
- Runner không đọc workspace/cache của job khác.
- Cache do PR ghi không được release job tin cậy dùng trực tiếp.
- Build output không thể ghi đè artifact release đã publish.
- Provisioner từ chối raw shell command và free-form script.
- Developer đổi serviceRef sang team khác bị backend chặn.
- CI identity từ repository A không provision resource cho service B.
- Approval của plan cũ không được dùng cho plan mới.
- Grant hết hạn không thực hiện được step tiếp theo.
- Provider timeout không tạo resource trùng khi retry.
- Worker restart khôi phục state và reconcile side effects.
- Cancel workflow không để grant/token sống vô thời hạn.
- Cleanup không xóa resource chỉ dựa trên tên/label do client gửi.
- Secret không xuất hiện trong logs, operation response hoặc artifacts.
- Deployment chỉ dùng digest đã được xác minh.
- Provisioner không tự ký/approve artifact do build job gửi nếu không có authority.
- GitOps merge không vượt admission policy.
- Cross-tenant read/write/delete đều bị kiểm tra.
- Runner network không truy cập metadata endpoint/control plane ngoài allowlist.

### Given–When–Then

**Given** một pull request chứa package install script độc hại, **when** PR validation chạy, **then** script chỉ có quyền trong runner cô lập, không đọc được production provisioning credential và không gọi được provider API đặc quyền.

**Given** một build đã tạo artifact digest A, **when** provisioning workflow nhận yêu cầu deploy artifact B nhưng evidence chỉ thuộc A, **then** deployment admission từ chối B và yêu cầu xác minh riêng.

**Given** một developer của team A gửi request tạo database cho service team B, **when** broker resolve ownership, **then** backend từ chối trước khi cấp execution grant hoặc gọi provider.

**Given** provider đã tạo database nhưng response bị mất, **when** workflow retry cùng idempotency key, **then** provisioner reconcile resource hiện có và không tạo bản thứ hai.

**Given** plan đã được duyệt nhưng quota/owner/policy thay đổi trước apply, **when** worker resume, **then** plan được revalidate hoặc chuyển trạng thái cần review; approval cũ không tự bypass.

**Given** cleanup worker nhận một resource ID không thuộc operation inventory, **when** nó chuẩn bị xóa, **then** ownership check chặn thao tác và ghi audit.

## 41. Tình huống thực hành A: PR runner có token cloud vì "cần chạy integration test"

**Bối cảnh:** template Node.js tạo pipeline mà mỗi PR job nhận một cloud service account. Developer giải thích rằng integration tests cần tạo database tạm.

### Phân tích

- Integration test có thể cần resource, nhưng **không cần cloud admin token trực tiếp**.
- PR code và dependencies vẫn là input không tin cậy.
- Credential có thể bị đọc hoặc exfiltrate qua package script/test.
- Một test có thể tạo resource ngoài dự kiến hoặc không cleanup.
- Nếu runner có network tới production, scope bị mở rộng.

### Thiết kế thay thế

1. Cung cấp **test environment broker** với capability giới hạn, chỉ tạo database profile nhỏ trong sandbox.
2. Identity gắn repository/PR/operation, TTL ngắn.
3. Quota giới hạn số database, storage và duration.
4. Chỉ cho runner truy cập endpoint test, không vào production.
5. Resource có operation ID, owner, TTL và cleanup controller.
6. Credential test chỉ có quyền trên database đó.
7. Test không nhận secret production; dữ liệu synthetic.
8. Cleanup được verify, lỗi cleanup tạo ticket/alert theo policy.
9. Integration tests vẫn chạy tự động nhưng không có quyền cloud chung.

**Câu hỏi:** nếu test cần xác minh IAM production policy, có nên cấp production IAM token cho PR không? Cần tìm cách dùng policy simulation, fixture hoặc môi trường staging tách biệt.

## 42. Tình huống thực hành B: provisioner chạy script do template sinh

**Bối cảnh:** template có trường `postProvisionCommand`. Provisioner nhận request, checkout repo mới và chạy lệnh đó bằng service account có quyền tạo DB, network và IAM.

### Điểm sai

- Request trộn intent với executable code.
- Review template không bảo đảm từng giá trị input/script an toàn.
- Runner có quyền rộng và arbitrary shell.
- Không có plan/action schema để policy hiểu side effect.
- Khó audit chính xác script đã làm gì và rollback ra sao.

### Thiết kế lại

- Thay command bằng capability actions có schema như `requestDatabase`, `bindSecretReference`, `registerService`.
- Adapter do platform quản lý thực thi actions đã review.
- Nếu extension script thật sự cần thiết, chạy trong sandbox riêng với quyền không có provisioning; script chỉ tạo **structured output** được validate.
- Privileged executor nhận output đã kiểm tra và áp policy lần nữa.
- Mọi resource action có operation/step ID và idempotency.
- Không cho script trả về credential hoặc target tùy ý.

### Câu hỏi

Một script sandboxed có thể ghi file `plan.json`. Điều gì cần xác minh trước khi privileged executor dùng file đó? Hãy xét schema, origin, integrity, actor, target, plan hash và policy.

## 43. Tình huống thực hành C: retry sau timeout tạo database trùng

**Bối cảnh:** CI gọi API tạo database. Provider tạo resource thành công nhưng network timeout trước khi response về. CI retry bằng request ID mới và tạo database thứ hai.

### Khắc phục

1. Client tạo idempotency key ổn định cho intent.
2. Backend lưu request/operation trước khi dispatch.
3. Provider call có idempotency token nếu provider hỗ trợ.
4. Nếu không, adapter gắn operation ID/unique external name vào resource metadata.
5. Khi timeout, workflow query provider/inventory theo key trước retry.
6. Nếu tìm thấy resource, reconcile step state.
7. Nếu không xác định được, chuyển UNKNOWN và xử lý theo runbook; không blind retry.
8. Ghi provider request ID và resource ID vào operation history.
9. Có quota/duplicate detection làm lớp bảo vệ bổ sung.

### Câu hỏi

Nếu provider không hỗ trợ idempotency và resource không cho metadata tùy ý, adapter cần chiến lược nào để giảm nguy cơ trùng? Hãy xem xét deterministic naming, lookup, lock và manual reconciliation khi outcome unknown.

## 44. Tình huống thực hành D: cleanup job xóa nhầm tài nguyên

**Bối cảnh:** cleanup controller tìm mọi resource có label `expiresAt < now` và xóa. Developer có thể sửa label hoặc đặt label trên database không thuộc preview environment.

### Phân tích

- Label do client điều khiển không phải ownership proof.
- Resource có thể đã được promote hoặc chuyển owner.
- Có thể tồn tại dữ liệu cần giữ.
- Delete permission có blast radius cao.
- Một retry cleanup có thể xóa nhầm resource khác nếu chỉ match tên.

### Thiết kế thay thế

1. Inventory authoritative lưu provider resource ID và operation tạo.
2. Cleanup policy chỉ chọn capability/lifecycle được phép.
3. Resolve owner, environment, protection flag và dependencies.
4. Plan delete, yêu cầu approval nếu resource có dữ liệu/production.
5. Cấp cleanup grant giới hạn theo exact resource ID.
6. Gọi provider và xác minh state sau delete.
7. Nếu owner hoặc resource identity không khớp, chuyển review.
8. Audit cả request, plan, grant và provider result.

## 45. Ma trận nghiệm thu end-to-end

| Tình huống | Kết quả mong đợi |
| --- | --- |
| PR từ contributor chưa tin cậy | Runner ephemeral, không có production secret/provisioning role |
| Build cần dependency registry | Chỉ đọc namespace được phép qua proxy/identity hẹp |
| Build cần publish output | Chỉ ghi staging namespace/path, không overwrite release |
| Trusted release cần ký | Job identity riêng, input đã review, signer scope hẹp |
| Provision request từ CI | Intent có schema, actor/target được backend xác thực |
| Client gửi shell command | API từ chối, không chuyển cho privileged executor |
| Build job cố gọi broker | Identity/scope không hợp lệ bị chặn |
| Provisioner nhận artifact tag mutable | Resolve/pin digest và verify trước consume |
| Artifact evidence thuộc digest khác | Admission BLOCK |
| Request target team khác | Cross-tenant authorization DENY |
| Plan đã stale | Yêu cầu replan/reapproval |
| Approval không đúng role/scope | Không cấp grant |
| Grant hết hạn | Provider action bị từ chối hoặc grant refresh có revalidation |
| Provider timeout | UNKNOWN/reconcile, không tạo resource trùng |
| Worker crash giữa workflow | Resume từ durable state, giữ operation ID |
| Partial provisioning | Resource refs/step state được lưu, cleanup/retry đúng policy |
| Cancel khi provider call chạy | Cancel state rõ, reconcile side effects |
| Cleanup job gặp resource lạ | Không xóa; review/audit |
| Cache từ PR | Không được release job đặc quyền tin cậy dùng lại |
| Runner có Docker socket/hostPath không cần | Policy test phát hiện và chặn |
| Build network tới metadata endpoint | Egress policy từ chối |
| Secret binding | Runtime nhận reference/identity, build không thấy plaintext |
| IaC plan chứa sensitive output | Log/plan access được bảo vệ và redacted |
| GitOps PR merge | Admission vẫn verify target/artifact và policy |
| Provider resource đã READY | Operation chỉ SUCCEEDED sau completion checks |
| TTL preview hết hạn | Cleanup operation đúng owner/resource ID |
| Cleanup provider failure | Inventory giữ resource, alert owner, retry có giới hạn |
| Duplicate submit cùng key | Cùng operation được trả lại |
| Same key, payload khác | Conflict, không sửa request cũ |
| Provisioner credential bị revoke | Step mới không được cấp quyền; incident state rõ |
| Audit | Requester, approver, executor và provider principal phân biệt |
| API/portal/CLI | Cùng policy decision và operation status |
| Orphan resource | Có reconciliation/inventory và owner được xác định |

### Given–When–Then

**Given** một pull request chứa package install script độc hại, **when** PR validation chạy, **then** script chỉ có quyền trong runner cô lập, không đọc được production provisioning credential và không gọi được provider API đặc quyền.

**Given** một build đã tạo artifact digest A, **when** provisioning workflow nhận yêu cầu deploy artifact B nhưng evidence chỉ thuộc A, **then** deployment admission từ chối B và yêu cầu xác minh riêng.

**Given** một developer của team A gửi request tạo database cho service team B, **when** broker resolve ownership, **then** backend từ chối trước khi cấp execution grant hoặc gọi provider.

**Given** provider đã tạo database nhưng response bị mất, **when** workflow retry cùng idempotency key, **then** provisioner reconcile resource hiện có và không tạo bản thứ hai.

**Given** plan đã được duyệt nhưng quota/owner/policy thay đổi trước apply, **when** worker resume, **then** plan được revalidate hoặc chuyển trạng thái cần review; approval cũ không tự bypass.

**Given** cleanup worker nhận một resource ID không thuộc operation inventory, **when** nó chuẩn bị xóa, **then** ownership check chặn thao tác và ghi audit.

## 46. Checklist thiết kế tách build và provisioning

- [ ] Phân biệt build/validate, release/publish, provisioning/apply và deploy/reconcile.
- [ ] Xem source PR, dependency scripts, template input và generated code là không tin cậy.
- [ ] Build runner không có cloud admin, production IAM hoặc provisioning credentials.
- [ ] Runner được cô lập theo trust tier; ưu tiên ephemeral cho untrusted code.
- [ ] Workspace/filesystem/process namespace không chia sẻ writable với privileged jobs.
- [ ] Container/VM runtime không mount host socket/credentials hoặc quyền không cần.
- [ ] Có CPU/memory/disk/time/PID quotas và cleanup runner.
- [ ] Build identity có audience, subject, scope và TTL phù hợp.
- [ ] Release signing identity tách khỏi PR job và có trust policy.
- [ ] Artifact handoff qua digest, provenance, SBOM, scan/signature evidence.
- [ ] Không chuyển workspace hoặc arbitrary script từ build sang provisioner.
- [ ] Provisioning API nhận intent có schema, không nhận shell command tùy ý.
- [ ] Service owner/tenant/environment được resolve từ nguồn authoritative.
- [ ] Broker áp authorization, policy, quota, budget và approval trước side effect.
- [ ] Plan/diff gắn input hash, resource version, policy version và expiry.
- [ ] Approval gắn đúng plan revision/target/environment/permission scope.
- [ ] Provisioner identity riêng, grant ngắn hạn theo operation/resource.
- [ ] Adapter có quyền hẹp theo capability, không dùng admin credential chung.
- [ ] Secrets được cấp qua broker/reference; build job không thấy production secret.
- [ ] Network segmentation ngăn untrusted build tới control plane/metadata endpoints.
- [ ] Cache phân tách theo trust tier và có integrity/freshness policy.
- [ ] Multi-tenant authorization kiểm tra actor ↔ repo ↔ service ↔ resource.
- [ ] IaC/provider state, modules và execution tools được quản lý riêng.
- [ ] Workflow có durable operation ID, idempotency và concurrency control.
- [ ] Provider timeout/unknown outcome được reconcile trước retry.
- [ ] Partial failure có compensation policy; không rollback mù.
- [ ] Cancel/timeout thu hồi grants và xử lý side effects.
- [ ] Cleanup dựa trên inventory/provider IDs, owner và lifecycle policy.
- [ ] TTL không được tin chỉ từ label do client gửi.
- [ ] Audit phân biệt requester, approver, executor và provider principal.
- [ ] Runtime inventory ghi actual resource/artifact state.
- [ ] GitOps và API có ownership boundary, không ghi đè lẫn nhau.
- [ ] Có negative tests cho credential theft, cache poisoning, cross-tenant và shell injection.
- [ ] Có runbook riêng cho build runner và provisioning incident.
- [ ] Đo time-to-plan, time-to-ready, partial failures, grant lifetime và orphan resources.
- [ ] Developer thấy trạng thái, owner, lỗi có thể hành động và đường phục hồi.

## 47. Kết luận

**Cô lập tác vụ build và tác vụ có quyền tạo tài nguyên** là nền tảng để một Internal Developer Platform có thể tự phục vụ ở quy mô lớn mà không biến CI runner thành một tài khoản quản trị hạ tầng. Source, dependency và template hooks phải được xử lý trong môi trường có mức tin cậy phù hợp; artifact và bằng chứng được chuyển qua digest bất biến; còn thao tác provisioning đi qua control plane xác thực actor, service ownership, plan, policy và approval trước khi cấp quyền.

Đối với **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, developer vẫn có thể yêu cầu tạo repository, database, namespace và triển khai theo golden path. Nhưng quyền thực thi được đặt trong **provisioning broker và adapter có scope hẹp**, theo operation có trạng thái bền vững, idempotency, audit và cleanup. Build job không cần giữ token production; provisioner không cần chạy arbitrary script từ repository; deployment controller chỉ consume artifact đã xác minh.

Khi ranh giới được thiết kế đúng, nền tảng giảm blast radius của mã độc và lỗi pipeline, dễ điều tra partial failure, kiểm soát chi phí và quyền, đồng thời cung cấp trải nghiệm tự phục vụ có thể dự đoán. **Build trong môi trường cô lập, quyết định ở control plane, thực thi bằng quyền tối thiểu và kiểm chứng side effect ở provider** là các nguyên tắc giúp IDP vừa nhanh vừa vận hành an toàn.
