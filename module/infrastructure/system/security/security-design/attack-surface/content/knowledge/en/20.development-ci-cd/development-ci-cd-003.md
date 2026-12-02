# CI runner: bảo vệ môi trường thực thi pipeline

CI runner là máy, container, pod hoặc tiến trình worker nhận job từ hệ thống Continuous Integration/Continuous Delivery (CI/CD) rồi thực thi các bước như checkout source code, cài dependency, build, test, scan, đóng gói artifact và triển khai ứng dụng. Runner thường có quyền đọc repository, truy cập package registry, lấy secret, gọi cloud API và kết nối đến các hệ thống nội bộ. Vì vậy, runner là một điểm thực thi có quyền cao trong chuỗi cung ứng phần mềm.

CI runner mở rộng **development và CI/CD attack surface** vì nó chạy code được lấy từ repository, pull request, dependency, build script và pipeline definition. Một runner bị chiếm quyền có thể làm lộ credential, sửa artifact, chèn mã vào build, truy cập mạng nội bộ hoặc dùng identity của pipeline để thay đổi hạ tầng production. Rủi ro đặc biệt cao khi runner dùng chung giữa nhiều repository hoặc job có mức độ tin cậy khác nhau, giữ workspace/cache lâu dài hoặc được cấp quyền cloud quá rộng.

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, cần kiểm kê runner theo owner, loại hạ tầng, phạm vi repository/project, trust level của job, identity, secret, network, cache, artifact và vòng đời. Mục tiêu là bảo đảm code không tin cậy chạy trong môi trường cách ly, credential chỉ được cấp đúng job và thời điểm, artifact có thể xác minh nguồn gốc, đồng thời runner có thể được thay mới và thu hồi nhanh khi nghi ngờ compromise.

## 1. CI runner là gì?

CI runner là thành phần thực thi job được điều phối bởi một nền tảng CI/CD. Nền tảng thường lưu pipeline definition, nhận sự kiện từ source control, xếp job vào queue và giao job cho runner phù hợp. Runner tải source, thực thi lệnh và gửi trạng thái/log/artifact trở lại nền tảng.

Một job có thể thực hiện:

- Checkout branch, commit hoặc pull request.
- Cài compiler, SDK, package và toolchain.
- Chạy unit test, integration test, lint và static analysis.
- Build container image, package hoặc binary.
- Quét dependency, secret, license và container image.
- Tạo SBOM, ký artifact hoặc phát hành provenance/attestation.
- Đẩy package/image lên registry.
- Deploy ứng dụng hoặc hạ tầng qua cloud/API.
- Chạy migration, smoke test hoặc release automation.

Runner vì thế không chỉ là máy build. Nó là một principal có khả năng thực thi code và sử dụng các quyền được pipeline cấp. Nếu job chạy code do người ngoài kiểm soát, mọi credential, file, network route và process mà job có thể truy cập đều cần được xem xét như tài sản có thể bị lạm dụng.

### 1.1. Các loại runner

| Loại | Đặc điểm | Rủi ro cần đánh giá |
|---|---|---|
| Hosted runner do provider quản lý | Provider cấp máy/VM hoặc môi trường thực thi theo job | Mức cô lập giữa job, image lifecycle, vùng chạy, quyền mặc định và dữ liệu provider lưu |
| Self-hosted persistent runner | Tổ chức tự vận hành máy runner lâu dài | Workspace, process, credential, cache và cấu hình có thể tồn tại qua nhiều job |
| Ephemeral runner | Runner được tạo cho một job hoặc một nhóm job ngắn hạn rồi hủy | Bootstrap, registration token, image integrity, cleanup và quyền của controller |
| Container runner | Job chạy trong container trên host runner | Container không tự động cô lập hoàn toàn; Docker socket, host mount và kernel vẫn có thể tạo đường thoát |
| Kubernetes runner | Job chạy trong Pod trên cluster | Pod security, service account, node isolation, network policy, secret mount và quyền tạo Pod |
| Autoscaled runner | Tạo runner theo nhu cầu rồi scale về 0 | Quyền của autoscaler, image template, startup script và xử lý runner bị bỏ lại |
| Specialized runner | Có tool, network hoặc phần cứng riêng, ví dụ mobile signing hoặc hardware test | Quyền truy cập thiết bị, signing key, network đặc quyền và dữ liệu build |

Tên gọi và cơ chế cụ thể khác nhau giữa GitHub Actions, GitLab CI, Jenkins, Azure Pipelines, Buildkite và các nền tảng khác. Không giả định mọi hosted runner đều có cùng mức cô lập hoặc mọi self-hosted runner đều chạy theo cùng mô hình. Cần xác minh cấu hình của nền tảng và cách tổ chức triển khai runner thực tế.

## 2. Runner nằm ở đâu trong CI/CD architecture?

Một luồng pipeline điển hình:

~~~mermaid
flowchart TD
    Dev["Developer / external contributor"] --> SCM["Source control repository"]
    SCM --> Event["Push / pull request / tag / schedule"]
    Event --> CI["CI orchestrator"]
    CI --> Policy["Workflow permissions and approvals"]
    Policy --> Queue["Job queue and runner selection"]
    Queue --> Runner["CI runner"]
    Runner --> Source["Checkout source and dependencies"]
    Source --> Build["Build / test / scan"]
    Build --> Artifact["Artifact and provenance"]
    Artifact --> Registry["Package / container registry"]
    Registry --> Deploy["Deployment job with scoped identity"]
    Deploy --> Target["Staging / production"]
    Runner --> Logs["Job logs and audit events"]
    CI --> Logs
~~~

Các trust boundary cần được xác định:

- Developer nội bộ và contributor bên ngoài.
- Repository source code và pipeline definition.
- Pull request code và branch/tag đã được bảo vệ.
- CI orchestrator và runner.
- Runner image/template và code được thực thi.
- Runner với package registry, artifact store và cloud API.
- Build/test job với deployment job.
- Development/staging với production.
- Runner host với container/Pod của job.
- Runner với network nội bộ, metadata endpoint và secret manager.

Runner thường nhận job từ orchestrator nhưng job script có thể được định nghĩa trong repository. Nếu contributor có thể sửa pipeline hoặc đưa code vào pull request, họ có thể tác động đến lệnh được chạy trên runner. Vì vậy, source event và trust level của code là đầu vào bảo mật quan trọng khi chọn runner và cấp credential.

## 3. Inventory cho CI runner

Một inventory hữu ích phải nối runner với repository, job type, identity và tài nguyên mà job có thể truy cập.

| Trường | Nội dung cần ghi |
|---|---|
| Runner ID/name | Định danh runner hoặc runner group |
| Owner | Nhóm platform, DevOps hoặc nhóm sản phẩm chịu trách nhiệm |
| Provider/platform | CI orchestrator và dịch vụ runner |
| Runner type | Hosted, self-hosted, ephemeral, container, Kubernetes hoặc specialized |
| Host/image | OS, image version, base image, architecture và patch level |
| Scope | Organization, project, repository, runner group và environment |
| Trust class | Job nội bộ, external PR, release, deployment hoặc signing |
| Isolation | VM/container/Pod boundary, ephemeral lifecycle và cleanup |
| Labels/tags | Runner labels, queue selector và policy quản lý |
| Identity | Runner host identity, job identity, service account và federation |
| Permissions | Repository token, cloud role, registry role và API scope |
| Secrets | Secret references, source, scope, expiry và consumer |
| Network | Inbound/outbound route, DNS, proxy, private endpoint và metadata access |
| Workspace | Checkout path, cleanup policy, mounted volume và persistence |
| Cache | Cache scope, key, writer/reader và retention |
| Artifacts | Output, registry, signing identity, provenance và retention |
| Toolchain | Compiler, SDK, Docker/build engine, package manager và plugins |
| Lifecycle | Provisioning, registration, patching, rotation và decommission |
| Telemetry | Job logs, host logs, process/network events và audit |
| Evidence | Image digest, config snapshot, owner và last review |

Không ghi giá trị secret, access token, private key hoặc nội dung artifact nhạy cảm vào inventory. Dùng identity ID, secret reference, image digest, runner group và link đến hệ thống quản lý chính thức.

### 3.1. Nguồn phát hiện runner

- CI organization/project settings và runner administration API.
- Runner groups, labels/tags, registration records và autoscaler configuration.
- VM, container host, Kubernetes namespace, Pod và node inventory.
- IaC repository, runner image build pipeline và startup script.
- Source repository, workflow file, reusable workflow và protected environment.
- Secret manager, cloud IAM, OIDC federation và registry permissions.
- Network inventory, firewall, proxy, DNS và egress logs.
- Artifact/cache store và retention configuration.
- Job log, runner diagnostic log, audit event và change ticket.

Chỉ xem danh sách runner trong CI portal là chưa đủ. Một máy có thể vẫn giữ runner agent sau khi bị xóa khỏi group, một autoscaler có thể tạo runner ngoài inventory hoặc một runner cũ có thể còn registration token/credential. Cần đối chiếu control plane của CI với compute inventory và network telemetry.

## 4. Trust level của job và source event

Không phải mọi job có cùng mức độ tin cậy. Một job build từ protected branch nội bộ khác với job chạy code từ pull request của contributor bên ngoài. Runner selection và secret access phải phản ánh khác biệt đó.

### 4.1. Các nhóm job thường gặp

- **Untrusted validation:** lint/test cho pull request, có thể chạy code từ fork hoặc contributor chưa được tin cậy.
- **Trusted CI:** build/test sau khi code đã được review và merge vào branch được bảo vệ.
- **Release:** đóng gói, ký và publish artifact đã được kiểm tra.
- **Deployment:** triển khai vào staging/production bằng identity có quyền trên môi trường đích.
- **Maintenance:** cập nhật dependency, tạo release note, cleanup hoặc chạy scheduled job.
- **Security scanning:** quét code, image, dependency và secret; có thể cần quyền đọc repository hoặc artifact.
- **Signing:** sử dụng signing identity hoặc hardware-backed key để ký artifact.

Một pipeline có thể chạy nhiều loại job. Không nên để job untrusted pull request dùng cùng runner, workspace, cache hoặc credential với job release/deploy.

### 4.2. Pull request từ fork

Pull request từ fork có thể chứa code, test, build script hoặc workflow thay đổi do contributor bên ngoài kiểm soát. Nếu job chạy trên runner có secret hoặc network access rộng, code đó có thể đọc environment, gửi dữ liệu ra ngoài hoặc sửa workspace để ảnh hưởng job tiếp theo.

Nguyên tắc:

- Không cấp production secret cho job chạy code từ fork hoặc nguồn chưa tin cậy.
- Không dùng persistent self-hosted runner có quyền nội bộ cho untrusted PR.
- Chạy validation trên hosted/ephemeral runner cách ly nếu phù hợp.
- Giới hạn token permission ở mức read-only cần thiết.
- Review thay đổi workflow trước khi chạy job có quyền cao.
- Tách job kiểm thử không tin cậy khỏi job publish/deploy.
- Không cho phép approval của một bước sau đó tự động làm code chưa review trở nên đáng tin.

Tên event hoặc trigger không đủ để kết luận job an toàn. Cần xác minh commit/branch thực sự được checkout, workflow definition nào đang chạy và dữ liệu nào được truyền vào script.

### 4.3. Workflow injection

Workflow injection xảy ra khi dữ liệu do contributor kiểm soát như branch name, commit title, pull request title, comment hoặc input được đưa trực tiếp vào shell command, expression hay template mà không được xử lý an toàn.

Ví dụ không an toàn:

~~~yaml
steps:
  - name: Print pull request title
    run: echo "${{ github.event.pull_request.title }}"
~~~

Nếu title chứa cú pháp shell, giá trị có thể được diễn giải thành lệnh. Cách an toàn hơn là đưa dữ liệu vào biến môi trường hoặc file dữ liệu rồi xử lý như chuỗi:

~~~yaml
steps:
  - name: Print pull request title
    env:
      PR_TITLE: ${{ github.event.pull_request.title }}
    run: |
      printf '%s\n' "$PR_TITLE"
~~~

Đây là ví dụ minh họa theo cú pháp GitHub Actions; cần kiểm tra expression context và quoting theo shell thực tế. Không dùng dữ liệu untrusted để tạo lệnh, tên file hoặc URL có thể thực thi. Với dữ liệu cấu trúc, ưu tiên parse JSON bằng công cụ phù hợp và validate schema.

## 5. Isolation giữa job và runner

Isolation là kiểm soát quan trọng nhất đối với runner. Mỗi job nên có môi trường riêng, không thể đọc file, process, token hoặc workspace của job khác.

### 5.1. Ephemeral runner

Ephemeral runner được cấp cho một job hoặc một phạm vi rất hẹp rồi hủy. Cách này giảm nguy cơ dữ liệu còn sót lại và hạn chế persistence sau khi job chạy code không tin cậy.

Một vòng đời tốt:

1. Provision runner từ image đã được kiểm tra và pin digest/version.
2. Cấp registration/connection credential ngắn hạn và scope hẹp.
3. Gắn runner vào đúng group/repository/job class.
4. Nhận một job duy nhất hoặc một nhóm job có cùng trust level.
5. Thực thi trong workspace riêng và thu thập log/artifact theo policy.
6. Thu hồi credential, xóa compute và ephemeral disk.
7. Xác minh runner đã deregister và không còn process/resource liên quan.

Ephemeral không tự động bảo đảm an toàn. Nếu bootstrap token quá rộng, image bị thay đổi hoặc job được cấp cloud role admin, runner ngắn hạn vẫn có thể gây compromise ngay trong thời gian chạy.

### 5.2. Persistent runner

Persistent runner có thể tiết kiệm chi phí và hỗ trợ toolchain đặc thù, nhưng workspace, cache, process, daemon và credential có thể tồn tại qua nhiều job.

Nếu bắt buộc dùng:

- Chỉ phục vụ job cùng trust level và cùng nhóm sở hữu.
- Không chạy untrusted PR trên runner có thể chạy trusted release/deploy.
- Dọn workspace, temp file, process, Docker image và credential sau mỗi job.
- Tách OS user và quyền filesystem theo job.
- Reimage định kỳ hoặc sau sự kiện có mức độ tin cậy thấp.
- Giới hạn quyền host và quyền quản trị runner.
- Theo dõi process, network egress và thay đổi agent configuration.
- Không giữ production secret trên host giữa các job.

Cleanup script là lớp bổ sung; nó không tương đương với hủy máy và tạo mới. Một process nền, kernel state hoặc credential ngoài workspace có thể sống sót sau cleanup.

### 5.3. Container không tự động là ranh giới bảo mật

Container giúp đóng gói toolchain và giới hạn filesystem/process ở mức nhất định, nhưng container dùng chung kernel với host. Các cấu hình như privileged mode, host PID/network, hostPath, device access, Docker socket hoặc capability rộng có thể phá vỡ ranh giới dự kiến.

Không coi một container job là sandbox mạnh nếu nó:

- Mount Docker socket hoặc socket điều khiển container runtime.
- Chạy privileged hoặc có Linux capability không cần thiết.
- Mount filesystem host, thư mục credential hoặc thư mục runner khác.
- Dùng host network/PID namespace.
- Có quyền tạo container/Pod khác với cấu hình yếu hơn.
- Có thể truy cập metadata service hoặc socket quản trị host.

Với job không tin cậy, ưu tiên VM/instance isolation hoặc sandbox được thiết kế cho workload không tin cậy. Nếu dùng container, cần đánh giá runtime hardening và quyền host thực tế.

### 5.4. Kubernetes runner

Khi job chạy trong Kubernetes:

- Dùng namespace riêng theo runner group hoặc trust class.
- Service account riêng và RBAC chỉ cho tài nguyên cần thiết.
- Tắt automount service account token nếu job không cần gọi Kubernetes API.
- Không chạy privileged; giới hạn hostPath, hostNetwork, hostPID và capability.
- Dùng Pod Security Admission/standard và admission policy cho runner Pod.
- Áp dụng NetworkPolicy và egress control.
- Tách node pool cho job không tin cậy và workload production.
- Giới hạn quyền runner controller tạo Pod, Secret, RoleBinding và ServiceAccount.
- Dọn Pod, volume, workspace và credential sau job.

Một runner controller có quyền tạo Pod trên cluster có thể trở thành đường cấp phát workload. Nếu controller hoặc job identity có quyền tạo privileged Pod, attacker có thể mở rộng từ runner đến node/cluster.

## 6. Identity của runner và job

Runner thường có ít nhất hai loại identity:

- **Runner/host identity:** dùng để kết nối với CI orchestrator, lấy job hoặc đăng ký runner.
- **Job identity:** dùng để truy cập repository, registry, cloud API, secret manager hoặc môi trường triển khai.

Không nên dùng một credential dài hạn có quyền rộng cho cả host và mọi job. Identity cần được cấp theo job, thời gian, repository và environment.

### 6.1. OIDC và workload identity federation

Nhiều CI provider hỗ trợ cấp OIDC token cho job để đổi lấy credential ngắn hạn ở cloud hoặc registry. Thay vì lưu access key dài hạn trong CI secret, job nhận token có claim như issuer, audience, subject, repository, branch, environment hoặc workflow identity.

Khi cấu hình federation:

- Chỉ tin issuer chính thức của CI provider.
- Giới hạn audience đúng resource nhận token.
- Ràng buộc subject/repository/branch/environment cụ thể.
- Không chấp nhận mọi repository hoặc mọi branch trong organization nếu không cần.
- Tách role cho build, publish và deploy.
- Đặt permission tối thiểu và thời gian sống ngắn.
- Bảo vệ ai có quyền sửa trust policy và workflow.
- Audit token exchange và role assumption.

OIDC token không tự bảo đảm job đáng tin. Nếu workflow untrusted có thể yêu cầu token với subject được phép và role có quyền rộng, attacker vẫn có thể lấy credential. Trust condition phải phản ánh chính xác nguồn code và môi trường.

### 6.2. Tách quyền theo job

Ví dụ phân quyền:

| Job | Quyền phù hợp | Quyền nên tránh |
|---|---|---|
| Pull request lint/test | Read source, tải dependency được phép | Production secret, cloud admin, registry write |
| Trusted build | Read source, write artifact vào vùng staging/build | Deploy production, thay đổi IAM |
| Image scan | Read artifact/image và ghi scan result | Sửa artifact nguồn hoặc cấp cloud role |
| Release publish | Publish artifact đã được kiểm tra, ký bằng identity được quản lý | Đọc mọi secret hoặc quản trị runner fleet |
| Staging deploy | Deploy vào staging bằng role hẹp | Production database/admin |
| Production deploy | Deploy vào workload/resource được phê duyệt, có approval | Organization-wide owner/admin nếu không cần |

Tách job theo quyền làm giảm khả năng một bước build/test bị xâm phạm có thể trực tiếp triển khai hoặc sửa hạ tầng production.

### 6.3. Token permission

Token của CI platform thường có quyền đọc repository, tạo check/status, tải artifact, quản lý package hoặc gọi API. Cần:

- Đặt permission mặc định read-only nếu nền tảng hỗ trợ.
- Chỉ nâng quyền ở job cần thao tác cụ thể.
- Giới hạn token theo repository và thời hạn.
- Không truyền token qua command line hoặc log.
- Không lưu token trong artifact/cache.
- Không cho untrusted job truy cập token có quyền write.
- Thu hồi token và runner registration credential khi có sự cố.

## 7. Secrets trên runner

Runner có thể nhận secret qua CI secret store, secret manager, OIDC exchange, environment variable, file mount hoặc credential helper. Job code có thể đọc mọi secret mà process của job được phép truy cập.

### 7.1. Không cấp secret cho code không tin cậy

- Không cấp production secret cho pull request từ fork hoặc branch chưa review.
- Tách environment và secret theo repository/job.
- Dùng approval gate cho deployment environment nhạy cảm.
- Chỉ inject secret vào step cần dùng.
- Không để secret trong global runner environment hoặc host filesystem.
- Không dùng cùng credential cho build và deploy.
- Ưu tiên token ngắn hạn thay cho key tĩnh.

### 7.2. Log masking không phải biện pháp bảo vệ duy nhất

CI platform có thể che một số giá trị secret trong log, nhưng masking không ngăn code đọc hoặc gửi secret ra ngoài. Giá trị được encode, chia nhỏ, transform hoặc ghi qua kênh khác có thể không bị nhận diện. Không chạy code không tin cậy trong job có secret rồi trông chờ masking bảo vệ.

Không bật shell debug/trace trong job chứa secret trừ khi có kiểm soát phù hợp. Tránh in environment, command arguments, HTTP headers, full exception hoặc response body có credential.

### 7.3. Credential trên host

Runner host có thể chứa:

- CI runner registration token hoặc agent credential.
- Cloud instance role/managed identity.
- Package registry credential.
- SSH key, signing certificate hoặc client certificate.
- Docker/container registry login state.
- Kubernetes kubeconfig hoặc service account token.
- Cache và credential helper.

Job có thể truy cập host credential qua filesystem, process, socket hoặc metadata service nếu ranh giới không chặt. Không để host identity có quyền rộng chỉ để runner dễ bootstrap. Ưu tiên credential ngắn hạn và giới hạn audience/scope.

## 8. Network egress và đường đến hệ thống nội bộ

Runner thường cần Internet để tải dependency, gọi source control và publish artifact. Self-hosted runner có thể đồng thời nằm trong mạng nội bộ, VPN hoặc subnet có quyền truy cập database, control plane và dịch vụ quản trị. Một job bị xâm phạm có thể dùng runner làm điểm pivot.

### 8.1. Egress control

- Chỉ cho phép destination cần thiết: source control, package registry, artifact store, CI provider và deployment endpoint.
- Dùng proxy/egress gateway để ghi log và kiểm soát domain khi phù hợp.
- Giới hạn DNS, port và protocol; không cho arbitrary outbound nếu không cần.
- Tách egress của untrusted build khỏi deployment runner.
- Không cho job untrusted truy cập mạng quản trị hoặc production database.
- Theo dõi kết nối đến IP private, metadata endpoint và domain mới.
- Kiểm soát redirect và DNS resolution khi tool tải URL từ input.

Allowlist domain cần được quản lý cẩn thận vì domain có thể phục vụ nhiều tenant hoặc redirect sang host khác. Có thể cần kết hợp domain allowlist, TLS validation, DNS/IP policy và proxy inspection theo mô hình tổ chức.

### 8.2. Metadata service và SSRF

Cloud VM có thể cung cấp metadata endpoint để workload lấy token của instance identity. Nếu job có thể gửi request đến metadata service, code không tin cậy có thể cố lấy token của runner host. Cần dùng cơ chế bảo vệ metadata của provider, giới hạn route, không cấp role host quá quyền và tách runner khỏi workload production.

Các bước build/test tự động tải URL từ repository, package manifest hoặc test data cũng có thể tạo SSRF. Chỉ fetch destination cần thiết, kiểm tra scheme/host/port, xử lý DNS rebinding và redirect, chặn metadata/private IP theo policy, giới hạn response size và timeout.

### 8.3. Inbound access

Runner thông thường nên nhận kết nối từ orchestrator qua cơ chế outbound polling hoặc control channel được thiết kế, thay vì mở SSH/RDP công khai. Nếu cần quản trị host:

- Dùng bastion/zero-trust access hoặc session manager.
- MFA và identity riêng cho operator.
- Không mở port quản trị cho toàn Internet.
- Ghi lại session và thao tác admin.
- Hạn chế quyền sudo/local administrator.
- Tắt remote access khi không cần.

## 9. Workspace, cache và artifact

Workspace, cache và artifact là các vùng lưu trữ có thể mang dữ liệu từ job này sang job khác. Nếu không phân tách, chúng có thể trở thành kênh persistence hoặc cache poisoning.

### 9.1. Workspace

Workspace thường chứa source code, file build, test output, credential tạm và script. Trên persistent runner, job sau có thể đọc file còn sót nếu cleanup không đầy đủ.

Kiểm soát:

- Dùng workspace riêng theo job.
- Dọn file tạm và credential sau khi job kết thúc.
- Không chạy job có trust level khác nhau trên cùng workspace.
- Hạn chế symlink/path traversal khi cleanup.
- Không mount host directory nhạy cảm vào workspace.
- Kiểm tra disk snapshot và backup có giữ workspace không.
- Hủy ephemeral disk khi runner bị thu hồi.

### 9.2. Cache poisoning

Cache giúp giảm thời gian cài dependency và build, nhưng cache có thể được ghi bởi job không tin cậy rồi đọc bởi job trusted. Attacker có thể đưa binary, package hoặc file build độc hại vào cache để ảnh hưởng pipeline sau.

Nguyên tắc:

- Tách cache theo repository, branch/trust level và toolchain.
- Không chia sẻ cache từ untrusted PR sang release/deploy.
- Dùng cache key có dependency lockfile, OS và tool version.
- Không cache secret, credential hoặc file cấu hình chứa token.
- Giới hạn ai có thể ghi cache dùng cho release.
- Xem cache là dữ liệu không tin cậy; xác minh integrity trước khi thực thi.
- Có retention và cleanup cho cache cũ.

Cache key khó đoán hoặc có hash không tự bảo đảm cache an toàn nếu writer có thể thay nội dung. Quyền ghi cache và ranh giới giữa job mới là yếu tố quyết định.

### 9.3. Artifact integrity và provenance

Artifact có thể là package, binary, container image, SBOM, test report hoặc deployment bundle. Cần bảo đảm artifact được tạo từ source/commit và pipeline đã được kiểm tra.

Các kiểm soát:

- Ghi commit SHA, source repository, build workflow và toolchain version.
- Dùng immutable artifact version hoặc digest.
- Tách quyền publish khỏi quyền overwrite/delete artifact.
- Ký artifact bằng signing identity được quản lý riêng.
- Tạo provenance/attestation về builder, source và build process.
- Xác minh signature/provenance trước khi deploy.
- Giới hạn quyền đọc artifact có dữ liệu nhạy cảm.
- Không đưa secret hoặc debug dump vào artifact.
- Lưu SBOM và scan result liên kết với đúng digest.

Một artifact có chữ ký chỉ chứng minh nó được ký bởi key tương ứng; cần xác minh signer, provenance, source và policy trước khi tin. Nếu runner hoặc signing identity bị compromise, attacker có thể ký artifact độc hại bằng một quy trình hợp lệ về mặt kỹ thuật.

## 10. Dependency, package manager và toolchain

Runner tải compiler, action/plugin, package và container base image. Dependency có thể chạy install script hoặc code trong quá trình build/test. Một package bị chiếm quyền có thể thực thi trên runner và lấy secret.

Kiểm soát:

- Pin dependency version và dùng lockfile.
- Kiểm tra package registry, namespace và nguồn package.
- Dùng private registry/mirror có kiểm soát khi phù hợp.
- Tránh dependency confusion và typosquatting.
- Pin CI action/plugin/reusable workflow theo immutable commit hoặc digest khi nền tảng hỗ trợ.
- Review thay đổi toolchain, runner image và build script.
- Quét dependency, license và known vulnerability.
- Hạn chế quyền và network của install/build process.
- Theo dõi package mới, maintainer change và dependency update bất thường.

Không phải mọi package đều có thể pin bằng một cú pháp giống nhau. Cần dùng cơ chế của từng package manager và giữ lockfile được review. Scan không thay thế xác minh nguồn package và quyền thực thi của build job.

### 10.1. CI action/plugin và reusable workflow

Action/plugin hoặc reusable workflow có thể chạy code với quyền của job gọi nó. Nếu dependency này bị thay đổi hoặc bị chiếm quyền, nó có thể truy cập token/secret được cấp cho job.

Nên:

- Chỉ dùng action/plugin từ nguồn được review.
- Pin theo full commit SHA hoặc immutable digest khi có thể.
- Review permission cần thiết và code của action có quyền cao.
- Tách job gọi action bên thứ ba khỏi job chứa production secret.
- Hạn chế input/output nhạy cảm.
- Theo dõi release, maintainer và security advisory.
- Dùng allowlist cho action/plugin trong tổ chức nếu nền tảng hỗ trợ.

## 11. Docker, build engine và privileged operation

Nhiều pipeline build container image bằng Docker, BuildKit, Podman hoặc builder service. Build tool có thể cần quyền cao để tạo image hoặc truy cập daemon.

Rủi ro:

- Mount Docker socket cho phép job điều khiển daemon trên host.
- Privileged container có thể truy cập thiết bị hoặc host namespace.
- Build context có thể chứa secret/file không cần thiết.
- Dockerfile có thể chạy lệnh tùy ý trong build stage.
- Build cache có thể chứa layer hoặc dữ liệu nhạy cảm.
- Build argument/environment có thể bị lưu trong image history hoặc metadata.
- Runner có thể tải image base không tin cậy.

Biện pháp:

- Ưu tiên builder rootless hoặc dịch vụ build cô lập khi phù hợp.
- Không mount Docker socket vào job không tin cậy.
- Dùng build context tối thiểu và file .dockerignore.
- Không truyền secret bằng build ARG; dùng secret mount của builder được hỗ trợ.
- Dùng base image tin cậy, pin digest và cập nhật định kỳ.
- Tách quyền push registry khỏi quyền build/test.
- Scan image và ký digest sau khi build.
- Giới hạn privileged mode và host access.

Nếu pipeline bắt buộc dùng Docker daemon trên host, chỉ chạy job cùng trust level trên host đó và đánh giá kỹ quyền daemon. Docker socket thường tương đương quyền điều khiển container runtime, không nên xem như một file socket thông thường.

## 12. Runner image và host hardening

Runner image là nền tảng thực thi. Image không được kiểm soát có thể chứa package lỗi thời, credential, agent độc hại hoặc cấu hình yếu.

### 12.1. Golden image

- Xây image từ base OS chính thức và được hỗ trợ.
- Pin version/digest và ghi provenance của image.
- Cài tối thiểu toolchain cần thiết.
- Không bake secret, SSH private key hoặc CI token vào image.
- Tắt service và port không cần.
- Bật disk encryption và secure boot khi nền tảng hỗ trợ.
- Cấu hình logging, time sync và endpoint security phù hợp.
- Quét vulnerability trước khi publish image.
- Có owner và lịch rebuild/patch.
- Dùng image immutable; thay image bằng version mới thay vì sửa thủ công lâu dài.

### 12.2. Quyền trên host

- Runner agent chạy dưới user riêng, không phải root/local administrator nếu không cần.
- Giới hạn sudo, local admin, service control và package installation.
- Tách credential runner khỏi user job.
- Bảo vệ file cấu hình agent, registration token và service account.
- Hạn chế truy cập process memory và filesystem của runner service.
- Giám sát thay đổi binary, service, startup item và scheduled task.
- Tắt interactive login khi không cần.

### 12.3. Patch và vulnerability management

Runner thường cài compiler, browser, SDK và package có bề mặt tấn công lớn. Cần cập nhật OS, runner agent, container runtime, language runtime và toolchain. Với image ephemeral, rebuild image định kỳ và thay runner; với persistent runner, có quy trình patch, reboot và xác minh.

Không chỉ cập nhật agent mà bỏ quên host kernel, runtime, browser và dependency được cài trong image. Theo dõi end-of-life và loại bỏ image không còn được hỗ trợ.

## 13. Runner registration và autoscaling

Runner cần đăng ký với CI orchestrator. Registration token hoặc credential bootstrap có thể cho phép thêm runner vào organization/project/group. Nếu token bị lộ, attacker có thể đăng ký runner giả hoặc chiếm luồng thực thi tùy quyền nền tảng.

Kiểm soát:

- Dùng registration token ngắn hạn và scope hẹp.
- Không bake token vào image hoặc user data có thể đọc rộng.
- Cấp token ngay trước khi provision và thu hồi sau khi đăng ký.
- Xác minh runner group, repository scope và label khi registration.
- Theo dõi runner mới, runner offline bất thường và runner xuất hiện ngoài change window.
- Hạn chế ai có quyền tạo runner group hoặc thay runner labels.
- Autoscaler chỉ có quyền tạo/thu hồi compute cần thiết.
- Dọn runner và credential khi job hoàn tất hoặc khi autoscaler lỗi.

Runner label/tag thường là cơ chế định tuyến job, không phải ranh giới authorization độc lập. Nếu người sửa workflow có thể chọn label của runner đặc quyền, họ có thể đưa job đến môi trường có network hoặc credential nhạy cảm. Cần bảo vệ quyền sử dụng runner group và điều kiện workflow.

## 14. Approval và deployment environment

Deployment job thường cần quyền lớn hơn build/test. Approval gate giúp yêu cầu người có thẩm quyền xác nhận trước khi job dùng production credential hoặc deploy.

Thiết kế:

- Tách deployment job khỏi job build/test.
- Chỉ dùng artifact đã được xác minh digest/provenance.
- Yêu cầu protected environment hoặc approval cho production.
- Giới hạn ai có thể approve và ai có thể sửa workflow.
- Ràng buộc branch/tag được phép deploy.
- Cấp OIDC role/token sau khi approval và chỉ cho resource cần thiết.
- Dùng concurrency control để tránh hai deployment xung đột.
- Có rollback và audit record.

Approval không đủ nếu người approve không biết commit/artifact nào sẽ được deploy. Giao diện approval nên hiển thị source, commit, artifact digest, environment và thay đổi dự kiến. Không để một job untrusted sửa pipeline để tự bỏ qua approval.

## 15. Runner và môi trường production

Runner build/test không nên nằm trong cùng trust boundary với production workload. Một runner có quyền truy cập private subnet, database hoặc cluster production có thể trở thành điểm pivot.

Nếu cần deploy vào môi trường private:

- Dùng deployment runner riêng, chỉ chạy trusted workflow.
- Đặt runner trong subnet/network zone được thiết kế cho deployment.
- Hạn chế route đến control plane và database chỉ theo endpoint/port cần.
- Dùng identity riêng và token ngắn hạn.
- Không chạy pull request code trên deployment runner.
- Không cho job build arbitrary command truy cập production secret.
- Dùng jump host/session manager hoặc deployment agent có kiểm soát khi phù hợp.
- Theo dõi mọi kết nối và thao tác thay đổi production.

Một phương án khác là để orchestrator/cloud deployment service nhận artifact đã xác minh và triển khai bằng identity riêng, giảm nhu cầu runner giữ network access lâu dài. Dù dùng mô hình nào, cần kiểm tra toàn bộ quyền hiệu lực.

## 16. Logging, audit và phát hiện hành vi bất thường

Runner cần có telemetry ở cả CI orchestrator và host/runtime. Job log một mình không đủ vì code trong job có thể xóa file, tắt process hoặc che giấu hành vi trên host.

### 16.1. Sự kiện cần ghi

- Runner registration, deregistration, label/group change và runner image update.
- Job assignment, repository, commit, branch, trigger và actor.
- Workflow file/version và reusable workflow/action reference.
- Job identity, token permission, role assumption và secret reference access.
- Runner host startup/shutdown, process execution và privilege escalation.
- Network egress, DNS query, metadata endpoint attempt và private network connection.
- Workspace/cache/artifact creation, read, write và deletion.
- Artifact digest, signature, provenance và registry push.
- Approval, environment access và deployment event.
- Runner agent update, configuration change và administrator session.
- Job timeout, cancellation, retry và runner cleanup failure.

### 16.2. Không đưa secret vào log

- Không echo environment hoặc toàn bộ command line có token.
- Redact Authorization header, query token, password và private key.
- Không upload crash dump hoặc workspace archive chưa được lọc.
- Giới hạn ai có thể đọc job log và artifact.
- Đặt retention theo yêu cầu và bảo vệ audit khỏi bị runner xóa.
- Không coi masking là bằng chứng secret không thể bị exfiltrate.

### 16.3. Tín hiệu bất thường

- Runner mới đăng ký hoặc thay label ngoài quy trình.
- Job untrusted được xếp vào runner group có quyền nội bộ.
- Runner host truy cập metadata service hoặc private endpoint không thuộc baseline.
- Job yêu cầu scope/token permission cao bất thường.
- Secret production được đọc bởi pull request hoặc branch không được bảo vệ.
- Outbound traffic tăng hoặc đến domain/IP chưa từng dùng.
- Cache/artifact bị ghi bởi job không tin cậy rồi đọc trong release job.
- Runner không deregister hoặc compute không bị hủy sau job.
- Signing key được sử dụng ngoài release workflow.
- Workflow/action reference thay đổi sang nguồn chưa review.
- Nhiều lần đăng nhập admin hoặc sửa runner configuration bất thường.
- Job tải toolchain hoặc dependency từ registry không được phê duyệt.

Kết hợp event từ CI platform, cloud IAM, host monitoring, firewall/proxy, registry và source control. Cần liên kết theo job ID, runner ID, commit SHA, workflow run và identity để dựng timeline.

## 17. Phản ứng khi runner bị compromise

Khi nghi ngờ runner bị chiếm quyền, cần coi credential và artifact có thể đã bị truy cập hoặc thay đổi.

Quy trình tham khảo:

1. Xác định runner ID, host/Pod, job, repository, commit, workflow và thời gian ảnh hưởng.
2. Cô lập runner khỏi queue và network theo quy trình; tránh để job mới được giao.
3. Thu thập audit, host telemetry, job log, process/network event và image/config evidence.
4. Thu hồi runner registration credential và job token còn hiệu lực.
5. Rotate/revoke secret, API key, SSH key, cloud credential và signing identity mà runner có thể truy cập.
6. Kiểm tra cloud/IAM, registry, repository và production environment để tìm hoạt động trái phép.
7. Xác định artifact, cache, package hoặc image được tạo trong khoảng thời gian nghi ngờ; quarantine và rebuild từ source sạch.
8. Kiểm tra runner image, autoscaler, bootstrap script, workflow và action/plugin dependency.
9. Hủy runner/volume/cache không tin cậy và provision lại từ image đã xác minh.
10. Xác minh quyền và trust condition trước khi đưa runner trở lại phục vụ.
11. Cập nhật inventory, incident record và biện pháp ngăn tái diễn.

Chỉ xóa runner có thể làm mất bằng chứng. Nếu tình huống cho phép, cô lập trước và bảo toàn telemetry theo incident procedure. Với credential đã được runner đọc, không giả định xóa workspace hoặc hủy VM làm credential mất hiệu lực.

## 18. Ví dụ workflow có quyền tối thiểu

Ví dụ dưới đây minh họa cách tách job test khỏi job deploy. Cần thay action reference bằng commit SHA đã được tổ chức review và xác minh; tên environment/role phải khớp cấu hình thực tế của CI provider và cloud.

~~~yaml
name: build-and-deploy

on:
  pull_request:
  push:
    branches:
      - main

permissions:
  contents: read

jobs:
  test:
    # Runner dùng cho validation, không có production secret hoặc quyền deploy.
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout
        uses: actions/checkout@VERIFIED_FULL_COMMIT_SHA
      - name: Run tests
        run: |
          ./scripts/test.sh

  deploy:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: test
    runs-on: ubuntu-latest
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Checkout reviewed source
        uses: actions/checkout@VERIFIED_FULL_COMMIT_SHA
      - name: Obtain short-lived cloud identity
        run: |
          ./scripts/federated-login.sh
      - name: Deploy approved release
        run: |
          ./scripts/deploy.sh
~~~

Đây là khung minh họa, chưa phải workflow production hoàn chỉnh. Cần bảo đảm deployment job chỉ chạy sau merge vào branch được bảo vệ, environment có approval/rule phù hợp, OIDC trust policy ràng buộc repository/branch/environment và script deploy chỉ dùng artifact đã được xác minh. Nếu job checkout source mới rồi tự build lại, cần kiểm tra artifact/source correspondence; nhiều tổ chức tách build, attest và deploy thành các job/workflow riêng.

Đối với pull request từ fork, job test cần chạy trong runner không có production secret và không có đường mạng nội bộ nhạy cảm. Không cấp quyền id-token: write cho job untrusted nếu không cần.

## 19. Baseline bảo mật cho CI runner

| Miền | Baseline khuyến nghị |
|---|---|
| Ownership | Mỗi runner group có owner, purpose và repository scope |
| Trust class | Phân loại untrusted PR, trusted CI, release, signing và deploy |
| Isolation | Ưu tiên ephemeral runner; không dùng chung host/workspace giữa trust level khác nhau |
| Host image | Immutable, minimal, patched, scanned và có provenance |
| Runner identity | Registration credential ngắn hạn, scope hẹp và có rotation |
| Job identity | OIDC/federation hoặc token ngắn hạn; permission tối thiểu theo job |
| Secrets | Không cấp production secret cho untrusted code; chỉ inject vào step cần dùng |
| Network | Egress allowlist, chặn metadata/private network không cần và tách deploy zone |
| Workspace | Riêng theo job, cleanup hoặc hủy ephemeral disk |
| Cache | Không chia sẻ cache từ untrusted sang trusted/release |
| Artifact | Immutable digest, signature/provenance, SBOM và verification trước deploy |
| Dependencies | Lockfile, pin action/plugin và registry được kiểm soát |
| Build engine | Không mount Docker socket/host path cho job không tin cậy |
| Kubernetes | Namespace/service account riêng, Pod Security và NetworkPolicy |
| Approval | Protected environment, branch/tag rule và approval cho production |
| Monitoring | Runner/job identity, process/network, secret access, artifact và admin change |
| Recovery | Cô lập, revoke credential, quarantine artifact và rebuild runner |
| Lifecycle | Patch, rotate, deregister và decommission có bằng chứng |

Ngoại lệ cần owner, lý do, phạm vi, thời hạn và biện pháp bù trừ. Một runner chuyên dụng có network hoặc signing access cao cần quy trình phê duyệt riêng và không được dùng cho job không cùng trust level.

## 20. Quy trình review CI runner có kiểm soát

Một đợt review có thể thực hiện theo thứ tự:

1. **Chốt phạm vi:** CI organization/project, repository, runner group, cloud account, environment và loại job.
2. **Lập inventory:** runner ID, host/image, owner, labels, lifecycle, workspace, cache và toolchain.
3. **Phân loại trust:** xác định trigger, contributor, branch, workflow source và code có thể chạy.
4. **Kiểm tra isolation:** ephemeral/persistent, VM/container/Pod boundary, node pool, workspace và cleanup.
5. **Kiểm tra identity:** runner registration, job token, OIDC issuer/audience/subject, cloud role và service account.
6. **Kiểm tra secret:** secret scope, injection, masking, log, cache, artifact và rotation.
7. **Kiểm tra network:** egress, metadata endpoint, private route, proxy, inbound admin và DNS.
8. **Kiểm tra supply chain:** action/plugin, dependency, base image, build tool, registry và lockfile.
9. **Kiểm tra artifact/cache:** writer/reader scope, immutable digest, signature, provenance, SBOM và retention.
10. **Kiểm tra deployment gate:** branch protection, environment approval, role scope, concurrency và rollback.
11. **Kiểm tra telemetry:** job audit, host event, process/network, secret access và runner cleanup.
12. **Mô hình hóa attack path:** untrusted source → runner → secret/identity → artifact/registry → production.
13. **Ưu tiên remediation:** xử lý runner dùng chung, secret exposure, host access, OIDC trust rộng và cache/artifact poisoning.
14. **Xác minh lại:** dùng test repository/runner, kiểm tra permission và xác nhận job untrusted không truy cập tài sản trusted.

Chỉ kiểm thử trên runner và repository thuộc phạm vi được phép. Không cố tình exfiltrate secret, chạy payload phá hoại hoặc truy cập production network để chứng minh rủi ro. Dùng test credential, runner cô lập và destination kiểm thử có log.

## 21. Checklist kiểm thử

| Trường hợp | Kết quả mong đợi |
|---|---|
| Pull request từ fork chạy test | Không nhận production secret hoặc deployment identity |
| Job untrusted được chọn runner deploy | Bị policy ngăn hoặc runner group không cho phép |
| Hai job khác trust level chạy liên tiếp trên persistent runner | Không chia sẻ workspace/process/credential |
| Runner ephemeral hoàn tất job | Compute, disk và registration state được thu hồi |
| Job cố đọc host credential/metadata | Bị chặn theo identity/network isolation |
| Job cần một cloud role | Chỉ nhận role scope hẹp và token ngắn hạn |
| OIDC token từ branch/repository ngoài allowlist | Không exchange được cloud credential |
| Workflow đưa PR title vào shell | Input được truyền như dữ liệu, không thực thi shell syntax |
| Job in environment khi có secret | Secret không xuất hiện trong log |
| Untrusted job ghi cache | Release job không đọc cache đó |
| Artifact được publish | Có digest, source commit và provenance/signature theo policy |
| Artifact digest thay đổi sau scan | Verification trước deploy thất bại |
| Action/plugin reference thay đổi | Review phát hiện và xác minh immutable reference |
| Runner truy cập metadata/private subnet | Chỉ endpoint cần thiết được phép |
| Job mount Docker socket hoặc hostPath | Bị từ chối trừ ngoại lệ được phê duyệt |
| Runner registration token hết hạn | Không thể đăng ký runner mới bằng token cũ |
| Runner mới xuất hiện ngoài change window | Có alert và owner xác minh |
| Production deploy | Có approval, branch rule và identity riêng |
| Runner bị nghi compromise | Có thể cô lập, revoke credential và quarantine artifact |
| Secret đã được runner đọc | Được rotate/revoke theo incident procedure, không chỉ xóa host |

Lưu runner ID, job ID, workflow run, commit SHA, test identity, artifact digest, policy result và thời điểm. Không lưu secret value, token hoặc private key vào báo cáo.

## 22. Sai lầm thường gặp

- **Dùng một runner cho mọi job:** code untrusted có thể tác động đến workspace, cache hoặc credential của job trusted.
- **Coi runner label là authorization:** label định tuyến job nhưng không tự tạo ranh giới tin cậy.
- **Cho self-hosted runner quyền truy cập toàn mạng nội bộ:** runner bị compromise có thể trở thành điểm pivot.
- **Dùng persistent runner cho pull request từ fork:** code bên ngoài có thể đọc dữ liệu còn sót hoặc credential host.
- **Cho job untrusted nhận secret rồi trông chờ masking:** code có thể gửi secret ra ngoài mà không in vào log.
- **Dùng static cloud key trong CI:** credential tồn tại lâu và có thể bị sao chép khỏi secret store hoặc runner.
- **Cấp OIDC trust quá rộng:** branch/repository không được dự kiến vẫn có thể nhận cloud role.
- **Chia sẻ cache giữa PR và release:** cache poisoning có thể đưa nội dung độc hại vào build trusted.
- **Tin artifact chỉ vì nằm trong registry:** cần xác minh digest, signer, source và provenance.
- **Pin dependency không đầy đủ:** action/plugin hoặc package mutable có thể thay đổi sau review.
- **Mount Docker socket cho tiện:** job có thể điều khiển container daemon và ảnh hưởng host.
- **Không bảo vệ runner registration token:** attacker có thể đăng ký runner giả hoặc tham gia queue.
- **Dùng container như sandbox tuyệt đối:** shared kernel, hostPath và privileged mode có thể phá vỡ isolation.
- **Không giới hạn egress:** build script có thể gửi credential hoặc source ra ngoài.
- **Chỉ cleanup workspace:** process, credential, cache, disk và host state vẫn có thể tồn tại.
- **Approval nhưng không xác minh artifact:** người duyệt có thể approve nhầm build hoặc commit khác.
- **Không thu hồi credential sau compromise:** hủy runner không làm token đã lộ mất hiệu lực.

## 23. Tự kiểm tra

1. CI runner khác CI orchestrator ở vai trò và quyền như thế nào?
2. Vì sao job chạy code từ pull request của fork cần trust boundary riêng?
3. Ephemeral runner giảm rủi ro gì và không giải quyết được những rủi ro nào?
4. Vì sao container runner không mặc nhiên là sandbox mạnh?
5. Runner identity và job identity khác nhau ra sao?
6. OIDC/workload federation cần ràng buộc issuer, audience, subject và environment như thế nào?
7. Cache poisoning có thể ảnh hưởng release pipeline qua đường nào?
8. Artifact digest, signature và provenance chứng minh những điều gì?
9. Docker socket và cloud metadata endpoint có thể mở rộng quyền của job như thế nào?
10. Vì sao production deployment nên tách khỏi build/test và dùng identity riêng?
11. Khi runner bị compromise, vì sao cần rotate credential và quarantine artifact chứ không chỉ hủy máy?
12. Inventory cần nối runner, repository, trigger, identity, secret, network và artifact như thế nào để dựng attack path?

Khi trả lời được các câu hỏi này, bạn có thể phân loại runner theo trust level, thiết kế isolation phù hợp, giới hạn identity/secret theo job, kiểm soát network và bảo vệ tính toàn vẹn của cache/artifact. CI runner an toàn cần được quản lý xuyên suốt từ provisioning, nhận job, thực thi code, phát hành artifact đến cleanup, patching và incident response.
