# Build server

Build server là thành phần điều phối hoặc thực thi các bước biến source code, dependency và cấu hình thành artifact có thể kiểm thử, đóng gói hoặc triển khai. Nó có thể là máy chủ CI truyền thống, dịch vụ CI/CD được quản lý, build agent tự host, runner trong Kubernetes, máy build tạm thời hoặc hệ thống build phân tán. Build server thường được cấp quyền đọc repository, tải dependency, truy cập registry, sử dụng secret và tạo artifact; một số pipeline còn có quyền triển khai thẳng lên production. Vì vậy, build server là một phần quan trọng của attack surface và là mục tiêu có giá trị cao trong chuỗi cung ứng phần mềm.

**Build server** là hệ thống điều phối và/hoặc máy thực thi các job build. Phạm vi này bao gồm control plane quản lý project, pipeline, credential và runner; execution plane chạy script và toolchain; các cache và workspace; kết nối tới source control, package registry, artifact repository, signing service và môi trường triển khai. Khi đánh giá bảo mật, cần phân biệt quyền của hệ thống điều phối với quyền của từng job, đồng thời xác định liệu một pipeline không đáng tin cậy có thể tác động tới job khác hoặc lấy credential của hệ thống hay không.

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, kiểm kê build server giúp xác định code nào có thể được thực thi, trên runner nào, bằng identity nào, truy cập được secret và network nào, tạo ra artifact gì và ai có thể phê duyệt hoặc triển khai artifact đó. Mục tiêu là cô lập job, thu hẹp quyền, bảo vệ credential, duy trì tính toàn vẹn của build và tạo bằng chứng có thể xác minh về nguồn gốc artifact.

## 1. Build server nằm ở đâu trong kiến trúc CI/CD?

Một pipeline thường bắt đầu từ sự kiện source control như push, pull request, merge hoặc tag. Control plane xác định pipeline và runner phù hợp; runner lấy source, tải dependency, chạy script, tạo artifact, lưu log và gửi kết quả về hệ thống điều phối. Artifact có thể được ký, kiểm tra rồi chuyển tới môi trường test hoặc production.

Các thành phần thường gặp:

- **CI/CD control plane:** quản lý project, pipeline, workflow, job, approval, credential và runner registration.
- **Build agent/runner:** máy hoặc container thực thi job.
- **Executor:** cách job được chạy, ví dụ process, container, virtual machine hoặc Kubernetes pod.
- **Workspace:** thư mục chứa source, dependency, intermediate file và output của job.
- **Toolchain:** compiler, SDK, build tool, package manager, linter và test runner.
- **Dependency source:** package registry, Git repository, container registry và binary mirror.
- **Build cache:** cache dependency, compiler output, layer image hoặc kết quả build.
- **Artifact repository:** nơi lưu binary, package, container image, report và SBOM.
- **Secret provider:** vault, cloud secret manager hoặc cơ chế cấp credential cho job.
- **Signing/provenance service:** ký artifact, phát hành attestation và lưu bằng chứng build.
- **Deployment integration:** pipeline hoặc service chuyển artifact tới staging/production.
- **Observability:** log, metric, trace, audit event và cảnh báo.

### Luồng build khái niệm

~~~~mermaid
flowchart LR
    SC["Source control event"] --> CP["CI/CD control plane"]
    CP --> R["Isolated build runner"]
    R --> SRC["Checkout source"]
    SRC --> DEP["Fetch dependencies"]
    DEP --> BUILD["Build and test"]
    BUILD --> ART["Artifact repository"]
    ART --> VERIFY["Verify / sign / attest"]
    VERIFY --> REL["Release approval"]
    REL --> DEPLOY["Deployment environment"]
    SEC["Secret and identity provider"] --> R
    CACHE["Build cache"] <--> R
    R --> LOG["Logs / metrics / audit"]
    CP --> LOG
    VERIFY --> LOG
    classDef control fill:#eaf2ff,stroke:#4776b8,color:#16365c
    classDef execution fill:#fff4e5,stroke:#b7791f,color:#553300
    classDef supply fill:#eaf7ef,stroke:#43845a,color:#17452a
    class CP,SEC,LOG control
    class R,SRC,DEP,BUILD,CACHE execution
    class SC,ART,VERIFY,REL,DEPLOY supply
~~~~

Sơ đồ thể hiện một luồng điển hình. Một nền tảng có thể dùng nhiều runner pool, build service, cache, registry và deployment controller. Inventory phải ghi cả thành phần được quản lý bởi nhà cung cấp và thành phần do tổ chức tự vận hành.

## 2. Vì sao build server là tài sản có giá trị cao?

Build server xử lý code và dependency từ nhiều nguồn, thường có kết nối rộng và được cấp quyền tự động để thực hiện công việc. Nếu một job bị điều khiển, attacker có thể tìm cách đọc secret, sửa artifact, thay đổi pipeline, chiếm runner hoặc sử dụng credential để truy cập hệ thống khác.

Các rủi ro chính:

- Pipeline chạy script do contributor hoặc fork không đáng tin kiểm soát.
- Runner dùng chung workspace, filesystem, process hoặc cache giữa các job.
- Runner tự host có quyền truy cập mạng nội bộ hoặc cloud metadata.
- Secret được đưa vào environment, log, command line hoặc file tạm.
- Job có thể sử dụng token vượt quá repository hoặc environment cần thiết.
- Dependency bị thay thế, package bị chiếm quyền hoặc registry bị giả mạo.
- Build cache bị đầu độc và tái sử dụng giữa project/branch không cùng mức tin cậy.
- Artifact bị thay sau khi build hoặc tải từ nguồn không xác minh.
- Signing key nằm trực tiếp trên runner và có thể bị lấy cắp.
- Pipeline có quyền deploy production mà thiếu approval hoặc provenance verification.
- Runner registration token hoặc webhook secret bị lộ.
- Log và artifact lưu dữ liệu nhạy cảm quá lâu.
- Build server có thể trở thành điểm pivot tới source control, registry hoặc cloud account.

Tác động phụ thuộc vào quyền thực tế của runner và pipeline. Runner chỉ build một project công khai khác biệt đáng kể với runner có thể đọc secret production, publish package chính thức và triển khai workload.

## 3. Control plane và execution plane

Control plane quyết định job nào được chạy, trên runner nào, với identity và cấu hình nào. Execution plane thực thi source code, dependency hook, build script và test. Hai plane có trust boundary khác nhau.

### Control plane cần bảo vệ

- Project, repository connection và pipeline definition.
- Workflow trigger, branch/tag filter và event mapping.
- Runner registration, labels, tags, pool và scheduling policy.
- Secret store, variable group và credential binding.
- Environment protection, approval và deployment permission.
- Organization/team membership và administrative role.
- Webhook, integration app và service connection.
- Artifact retention, package publishing và signing configuration.
- Audit log, policy và backup cấu hình.

### Execution plane cần bảo vệ

- Host, VM, container hoặc Kubernetes pod chạy job.
- Kernel, container runtime, executor và orchestration agent.
- Workspace, temporary directory và mounted volume.
- Toolchain, package manager và dependency cache.
- Process environment, file descriptor và network connection.
- Credential được cấp trong lúc job chạy.
- Artifact, test report, core dump và build log.
- Cache, local image layer và dữ liệu còn sót sau job.

Một runner bị compromise có thể cố lấy token của agent để gọi control plane, đọc dữ liệu job khác hoặc thay đổi kết quả build. Vì vậy, control plane cần giới hạn lệnh và quyền runner; execution plane cần cô lập process, identity và filesystem.

## 4. Discovery và inventory build server

Không chỉ tìm máy có tên build hoặc CI. Build server có thể là SaaS tenant, runner pool, autoscaling group, Kubernetes namespace, cloud build project, self-hosted agent hoặc máy build của nhà cung cấp.

### Nguồn khám phá

- CI/CD organization, project, pipeline và workflow inventory.
- Runner/agent pool, labels, tags và registration records.
- Cloud account/project, build service và autoscaling configuration.
- Kubernetes cluster, namespace, runner controller, pod và service account.
- Source control webhook, application integration và deploy key.
- Package registry, artifact repository và container registry.
- Secret manager, variable group và service connection.
- Network security group, firewall, route và egress policy.
- VM image, container image và runner bootstrap script.
- IaC, pipeline-as-code và build configuration repository.
- Audit log, runner heartbeat, job history và build metrics.
- Vendor/SaaS integration và external build provider.

### Trường inventory nên ghi

| Trường | Nội dung cần ghi |
|---|---|
| Build system ID | Tên, provider, organization và project |
| Plane | Control plane, runner pool hoặc execution host |
| Owner | Team platform, application hoặc vendor |
| Environment | Development, staging, production |
| Runner type | Hosted, self-hosted, ephemeral, VM, container hoặc pod |
| Executor | Process, container, VM hoặc Kubernetes |
| Trust tier | Public/untrusted PR, internal CI, protected release |
| Source scope | Repository, branch, tag và trigger |
| Identity | Runner identity, job token, service account và cloud role |
| Permissions | Repository, registry, secret, cloud và deployment access |
| Network | Subnet, egress, DNS, proxy và private endpoint |
| Toolchain | OS image, compiler, SDK, package manager và version |
| Cache/workspace | Scope, persistence, cleanup và sharing policy |
| Artifact | Destination, retention, signing và provenance |
| Secret handling | Source, injection, scope, TTL và masking |
| Logging | Job log, audit, retention và access control |
| Lifecycle | Image patch, runner update, owner review và decommission |

Đối chiếu runner được khai báo với runner đang đăng ký và job thực tế. Một runner đã mất owner vẫn có thể nhận job; một pipeline đã xóa có thể để lại token, webhook hoặc cache.

## 5. Trust tier của pipeline và runner

Không phải mọi source change có mức tin cậy giống nhau. Pull request từ fork công khai, branch của contributor mới, branch nội bộ đã được review và release tag được bảo vệ cần có quyền khác nhau.

### Ví dụ trust tier

| Tier | Nguồn job | Quyền phù hợp |
|---|---|---|
| T0: Public/untrusted | Fork, pull request bên ngoài, sample code | Không có production secret; runner cách ly; egress hạn chế |
| T1: Internal contribution | Branch nội bộ chưa merge | Quyền đọc cần thiết; secret test giới hạn |
| T2: Protected integration | Branch được bảo vệ, commit đã review | Có thể dùng credential staging theo scope |
| T3: Release | Protected tag hoặc release workflow | Publish artifact và ký qua service được kiểm soát |
| T4: Production deploy | Artifact đã xác minh và approval | Deploy identity giới hạn environment/resource |

Đây là mẫu phân tầng, cần điều chỉnh theo tổ chức. Một pull request nội bộ vẫn có thể chứa code chưa tin cậy; nguồn trigger, người phê duyệt và khả năng thay đổi pipeline đều quan trọng.

### Quy tắc

- Không đưa secret production vào job chạy code từ fork hoặc contributor chưa tin cậy.
- Dùng runner pool riêng cho public/untrusted và protected release.
- Không chia sẻ workspace hoặc cache giữa trust tier khác nhau.
- Chỉ cấp quyền publish/deploy cho protected workflow.
- Kiểm tra trigger thực tế thay vì chỉ dựa vào tên branch.
- Re-evaluate trust sau khi pipeline được sửa hoặc workflow được gọi gián tiếp.

## 6. Runner isolation và ephemeral execution

Runner là nơi thực thi code, vì vậy mức cô lập của nó quyết định job có thể ảnh hưởng tới host hoặc job khác hay không.

### Các mô hình

- **Hosted runner:** nhà cung cấp vận hành host và thường tái tạo môi trường theo job hoặc phiên chạy.
- **Self-hosted persistent runner:** tổ chức quản lý máy chạy lâu dài; cần quản lý cleanup, patch và credential.
- **Ephemeral runner:** runner được tạo cho một job hoặc một lần chạy rồi bị hủy.
- **Container executor:** mỗi job chạy trong container; mức cô lập phụ thuộc runtime và host.
- **VM executor:** job chạy trong VM riêng; có thể cung cấp ranh giới mạnh hơn container nếu cấu hình đúng.
- **Kubernetes runner:** job chạy trong pod; cần kiểm soát namespace, service account, security context và node isolation.

### Biện pháp cô lập

- Ưu tiên runner ephemeral cho job xử lý source không đáng tin.
- Không chạy job không tin cậy trên host chứa secret hoặc job production.
- Tách runner theo project, trust tier và environment.
- Dùng OS image tối thiểu, được patch và có version rõ.
- Chạy process bằng user không đặc quyền.
- Hạn chế privileged container, hostPath, host network và Docker socket.
- Không mount home directory hoặc credential của operator.
- Dọn workspace, temp file, process và credential sau job.
- Hủy VM/runner sau khi hoàn thành nếu thiết kế cho phép.
- Giới hạn CPU, memory, disk, process và runtime.
- Bảo vệ metadata service và host management interface.

Container không tự động là ranh giới đủ mạnh nếu job có quyền truy cập Docker socket, host filesystem hoặc Kubernetes service account đặc quyền. Đánh giá quyền host và runtime cùng với cấu hình container.

## 7. Self-hosted runner và host hardening

Self-hosted runner thường cần truy cập repository nội bộ, package registry hoặc private service. Điều này khiến nó trở thành một host có vị trí mạng và credential đáng chú ý.

Kiểm tra:

- OS version, patch level và image baseline.
- Local administrator/root access.
- SSH/RDP hoặc remote management exposure.
- Agent service account và quyền trên host.
- Runner binary, update channel và auto-update policy.
- Container runtime, kernel module và privileged mode.
- Mounted path, shared folder và temporary volume.
- Local cache, package cache và credential store.
- Host firewall, DNS, proxy và egress.
- Endpoint detection, vulnerability management và log forwarding.

Biện pháp:

- Dùng image immutable hoặc rebuild từ image chuẩn thay vì sửa thủ công kéo dài.
- Tắt dịch vụ và port không cần thiết.
- Hạn chế quyền quản trị host.
- Cập nhật runner agent và toolchain theo lịch.
- Bảo vệ bootstrap token và registration secret.
- Dùng endpoint monitoring và central logging.
- Kiểm tra drift và tái tạo host khi có dấu hiệu compromise.
- Không đặt runner trên workstation hoặc server production dùng cho mục đích khác.

## 8. Pipeline definition và source of truth

Pipeline-as-code có thể được lưu trong repository cùng source. Điều này giúp review và versioning nhưng cũng có nghĩa contributor có thể sửa script, trigger, permission hoặc cách lấy secret.

Các điểm cần kiểm tra:

- Ai có quyền sửa pipeline definition và reusable workflow?
- Có protected branch và required review không?
- Pipeline có thể được gọi từ fork hoặc tag không?
- Có thể thay runner label để chuyển job sang runner đặc quyền không?
- Reusable workflow có pin theo commit hoặc immutable reference không?
- Có pipeline template dùng chung với quyền quá rộng không?
- Có thể override variable, environment hoặc secret reference không?
- Trigger theo path/tag/branch có thể bị giả mạo hoặc mở rộng không?
- Workflow có thực thi script từ pull request trước approval không?

### Kiểm soát

- Bảo vệ pipeline definition như source code quan trọng.
- Review thay đổi workflow và permission cùng với code.
- Dùng required reviewers hoặc CODEOWNERS cho file pipeline, runner và release policy.
- Pin reusable workflow và action/plugin vào commit SHA đã xác minh khi nền tảng hỗ trợ.
- Hạn chế quyền mặc định của job token.
- Không cho untrusted workflow gọi privileged reusable workflow mà không có boundary rõ.
- Dùng policy-as-code để kiểm tra permission, runner class và deployment target.
- Theo dõi thay đổi pipeline và runner label.

Không xem commit đã được merge là bằng chứng duy nhất cho phép release. Cần xác minh branch protection, approval, build identity và artifact provenance.

## 9. Pull request từ fork và untrusted code

Pull request từ fork hoặc contributor bên ngoài có thể chứa build script, test, package hook hoặc dependency thay đổi. Khi runner chạy pipeline, code đó có thể thực thi với quyền của job.

Rủi ro:

- Script đọc environment variable hoặc file credential.
- Dependency install hook thực thi code tùy ý.
- Test process đọc token của agent hoặc workspace khác.
- Job gửi secret qua network.
- Pipeline sửa artifact, report hoặc status để che giấu kết quả.
- Job khai thác runner host hoặc metadata endpoint.

Biện pháp:

- Chạy untrusted PR trên runner riêng, ephemeral và không có secret nhạy cảm.
- Hạn chế permission của job token xuống read-only nếu đủ dùng.
- Không cấp quyền write repository, publish package hoặc deploy.
- Không dùng secret staging/production trong fork workflow.
- Hạn chế egress tới destination được duyệt.
- Tách bước kiểm tra untrusted code khỏi bước release có quyền.
- Yêu cầu maintainer review trước khi chạy workflow cần secret.
- Không chuyển artifact chưa tin cậy sang pipeline đặc quyền mà thiếu kiểm tra.

Nếu cần test cần credential, tạo credential test có dữ liệu giả lập và scope hẹp, dùng môi trường riêng. Không tái sử dụng secret thật chỉ để làm CI tiện hơn.

## 10. Job token, service identity và permission model

CI platform thường cấp token tự động cho job để checkout source, cập nhật status, tải artifact hoặc gọi API. Token này có thể được cấp theo repository, project, organization hoặc environment.

### Câu hỏi cần kiểm tra

- Token có read hay write repository?
- Có quyền tạo release, tag hoặc package không?
- Có thể sửa workflow, secret, variable hoặc runner không?
- Token có thể truy cập repository khác trong organization không?
- Token có TTL và tự thu hồi khi job kết thúc không?
- Token được truyền qua environment, file hay credential helper?
- Job nào có thể yêu cầu token với scope cao hơn?
- Service connection có quyền trên cloud account/project nào?

### Biện pháp

- Đặt permission mặc định ở mức thấp nhất.
- Cấp permission theo từng job, không theo toàn pipeline nếu không cần.
- Dùng identity riêng cho build, publish và deploy.
- Giới hạn repository, environment, resource và operation.
- Dùng token ngắn hạn thay cho personal access token dài hạn.
- Thu hồi token khi job kết thúc hoặc runner bị hủy.
- Không in token hoặc command chứa token vào log.
- Review token scope định kỳ và khi pipeline thay đổi.

## 11. Secret injection và credential hygiene

Build job có thể cần credential để tải private dependency, ký artifact hoặc triển khai. Secret là mục tiêu có giá trị cao vì runner thường thực thi code do repository kiểm soát.

### Rủi ro

- Secret được khai báo thành environment variable cho mọi job.
- Secret bị in ra khi bật debug hoặc shell tracing.
- Secret xuất hiện trong process arguments, command history hoặc build log.
- Secret được ghi vào file artifact, cache hoặc workspace.
- Pull request không đáng tin có thể truy cập secret.
- Một credential dùng chung cho nhiều project và môi trường.
- Secret có quyền dài hạn và không có rotation.
- Masking bị vượt qua do encode, split hoặc transform.

### Biện pháp

- Chỉ cấp secret cho job và environment cần dùng.
- Dùng secret provider có audit và policy.
- Ưu tiên workload identity/federation để nhận credential ngắn hạn.
- Dùng secret test riêng cho build/test.
- Không bật shell tracing khi có secret.
- Tránh truyền secret trong command line hoặc URL.
- Không lưu secret trong artifact, cache, test report hoặc debug dump.
- Mask log nhưng không dựa vào masking làm lớp bảo vệ duy nhất.
- Thu hồi và rotate credential khi nghi ngờ runner bị compromise.
- Tách quyền đọc secret khỏi quyền thay đổi secret policy.

### Workload identity và OIDC federation

Khi CI platform hỗ trợ OIDC federation, job có thể nhận identity token có claims về repository, branch, workflow, environment hoặc job. Cloud provider xác minh issuer, audience và claims rồi cấp credential tạm thời.

Điều cần giới hạn:

- Trust policy chỉ chấp nhận repository/project và workflow cụ thể.
- Audience khớp với dịch vụ cần truy cập.
- Branch/tag/environment được bảo vệ.
- Token có thời hạn ngắn và scope tối thiểu.
- Không dùng wildcard claims rộng cho toàn organization nếu không cần.
- Audit role assumption và cloud API action.

OIDC federation giảm nhu cầu lưu access key dài hạn, nhưng trust policy sai vẫn có thể cấp quyền cho pipeline không đáng tin.

## 12. Network egress và build server pivot

Runner thường cần truy cập source control, package registry, artifact repository và cloud API. Nếu egress không giới hạn, code độc hại có thể gửi dữ liệu ra ngoài hoặc dùng runner làm điểm pivot vào mạng nội bộ.

Kiểm tra:

- Runner có route tới production subnet hoặc database không?
- Có thể truy cập cloud metadata endpoint không?
- DNS resolver cho phép truy vấn tùy ý không?
- Proxy có xác thực và log request không?
- Egress có cho phép mọi port/destination không?
- Runner có thể truy cập control plane của Kubernetes hoặc hypervisor không?
- Private package registry có bị truy cập từ job untrusted không?
- Có thể gọi internal admin API từ runner không?

Biện pháp:

- Dùng egress allowlist theo trust tier và job purpose.
- Tách runner subnet khỏi production data plane.
- Chặn metadata endpoint nếu không cần và dùng cơ chế bảo vệ provider.
- Hạn chế DNS, proxy và outbound protocol.
- Chỉ mở private endpoint cần thiết.
- Dùng firewall/security group và network policy theo workload.
- Ghi flow log và phát hiện destination mới.
- Không cho runner truy cập production database chỉ vì tiện test.
- Dùng test environment có dữ liệu giả lập.

## 13. Dependency, package manager và build-time execution

Build thường tải dependency từ registry hoặc Git. Package manager và build tool có thể thực thi script trong quá trình cài đặt hoặc compile. Vì vậy, dependency là code được chạy trong trust boundary của runner.

Rủi ro:

- Package bị chiếm quyền maintainer hoặc bị thay thế.
- Typosquatting hoặc dependency confusion.
- Version range không khóa chính xác.
- Git dependency trỏ branch thay vì commit bất biến.
- Package install script thực thi lệnh ngoài dự kiến.
- Registry mirror bị sửa hoặc trả artifact khác.
- Build tool/plugin tự tải code từ Internet.
- Dependency transitive không được inventory.

Biện pháp:

- Dùng lockfile và kiểm tra lockfile trong review.
- Pin version hoặc commit theo chính sách.
- Dùng registry nội bộ/proxy có kiểm soát và audit.
- Verify checksum/signature khi có hỗ trợ.
- Dùng dependency scanning và SBOM.
- Hạn chế package manager lifecycle script khi phù hợp.
- Review plugin, build extension và toolchain.
- Theo dõi package namespace và nguồn registry.
- Có quy trình quarantine dependency đáng ngờ.
- Tách dependency cache theo project và trust tier.

Dependency scanning không thay thế provenance và review. Một package không có CVE vẫn có thể chứa hành vi độc hại hoặc bị thay đổi sau khi được duyệt.

## 14. Build cache và cache poisoning

Build cache tăng tốc pipeline bằng cách tái sử dụng dependency, compiler output, image layer hoặc task result. Nếu cache được chia sẻ giữa job không cùng mức tin cậy, attacker có thể tác động tới dữ liệu mà job đặc quyền sử dụng.

Các rủi ro:

- Untrusted PR ghi cache mà release job đọc.
- Cache key thiếu branch, toolchain, dependency lock hoặc trust tier.
- Runner persistent giữ file và credential từ job trước.
- Remote cache cho phép client ghi tùy ý.
- Cache artifact không có integrity check.
- Một project có thể đọc cache của project khác.

Biện pháp:

- Tách cache theo repository, trust tier và environment.
- Không cho untrusted job ghi cache được protected release sử dụng.
- Dùng key có version và input digest phù hợp.
- Giới hạn writer và reader.
- Xác minh integrity của cache artifact.
- Xóa cache khi phát hiện compromise hoặc thay đổi trust.
- Không cache secret, credential hoặc file nhạy cảm.
- Dọn local cache trên runner ephemeral.

Cache hit không chứng minh dữ liệu cache đáng tin. Release build cần xác định nguồn cache và kiểm tra tính toàn vẹn theo policy.

## 15. Artifact repository và tính toàn vẹn output

Artifact là kết quả mà downstream test, deploy hoặc customer sử dụng. Artifact có thể là binary, package, container image, firmware, static bundle, report hoặc SBOM.

Các rủi ro:

- Job không đáng tin ghi đè artifact release.
- Tag container có thể bị di chuyển.
- Artifact repository cho phép delete/overwrite quá rộng.
- Deploy pipeline tải artifact bằng tên thay vì digest bất biến.
- Artifact bị thay sau khi ký hoặc sau approval.
- Repository public ngoài ý muốn.
- Retention hoặc cleanup xóa nhầm artifact cần điều tra.

Biện pháp:

- Tách quyền upload, promote, delete và administer repository.
- Dùng immutable artifact version hoặc digest.
- Không dùng tag mutable làm định danh duy nhất cho release.
- Giới hạn repository và namespace theo project.
- Chỉ protected pipeline được publish release artifact.
- Verify checksum/digest trước khi deploy.
- Áp dụng retention và access policy theo data classification.
- Audit upload, overwrite, delete và download.
- Tách artifact test khỏi artifact production.

## 16. Build provenance, attestation và reproducibility

Build provenance mô tả artifact được tạo từ source, dependency, builder và quy trình nào. Attestation là bằng chứng có cấu trúc được gắn với artifact hoặc subject để bên nhận xác minh các claim.

Thông tin provenance có thể gồm:

- Source repository và immutable commit digest.
- Branch/tag hoặc release reference.
- Builder identity và build platform.
- Workflow/pipeline definition và version.
- Build parameters và environment.
- Dependency/materials và digest.
- Build start/end time.
- Artifact digest.
- Kết quả policy, test và approval liên quan.

### Kiểm soát

- Tạo provenance từ builder hoặc service đáng tin cậy.
- Gắn attestation với artifact digest, không chỉ tên file.
- Xác minh chữ ký và identity của issuer.
- Kiểm tra source commit, builder và workflow có thuộc allowlist.
- Từ chối deploy khi provenance thiếu hoặc không khớp policy.
- Lưu bằng chứng cùng artifact trong thời gian cần thiết.
- Tách quyền tạo artifact khỏi quyền phê duyệt phát hành.

Reproducible build giúp so sánh kết quả khi build lại từ cùng input, nhưng không tự chứng minh input an toàn. Cần quản lý source, dependency, toolchain và builder identity.

## 17. Artifact signing và bảo vệ signing key

Chữ ký giúp xác minh artifact hoặc attestation được ký bởi identity/key được tin cậy và chưa bị thay đổi sau khi ký. Nếu signing key nằm trên runner mà job tùy ý có thể đọc, attacker có thể ký artifact độc hại.

Biện pháp:

- Giữ private signing key trong HSM, KMS hoặc signing service khi phù hợp.
- Runner gửi digest và metadata tới signer; không nhận private key thô.
- Giới hạn signer theo repository, workflow, branch, environment và artifact type.
- Yêu cầu provenance hoặc policy check trước khi ký.
- Tách quyền yêu cầu ký, phê duyệt và quản trị key.
- Audit mọi lần ký và thay đổi key policy.
- Có rotation, revocation và key compromise procedure.
- Verify signature ở bước promote/deploy.

Chữ ký chỉ xác minh nguồn ký và tính toàn vẹn; nó không chứng minh artifact an toàn nếu signer đã tin nhầm pipeline hoặc source.

## 18. Build container image và Docker/Kubernetes privilege

Build container image thường cần truy cập container runtime hoặc build engine. Cấp quyền runtime rộng có thể cho phép job tác động tới host hoặc workload khác.

Các cấu hình cần xem xét:

- Mount Docker socket hoặc container runtime socket.
- Privileged container hoặc capability rộng.
- Host PID/network namespace.
- HostPath mount tới filesystem host.
- Root user trong runner container.
- Kubernetes service account token được mount tự động.
- Quyền tạo pod, secret, service hoặc deployment.
- Build daemon dùng chung giữa nhiều job.
- Registry credential nằm trong Docker config hoặc layer.

Biện pháp:

- Ưu tiên builder không cần privileged Docker daemon khi khả thi.
- Nếu dùng daemon, tách host/VM theo job và giới hạn quyền.
- Không mount Docker socket cho untrusted pipeline.
- Chạy rootless builder hoặc build service cách ly khi phù hợp.
- Dùng Kubernetes service account riêng và RBAC tối thiểu.
- Tắt automount token nếu job không cần Kubernetes API.
- Hạn chế privileged mode, hostPath và host namespace.
- Không đưa credential vào image layer hoặc build argument có thể lưu lại.
- Scan image và kiểm tra base image provenance.

## 19. Toolchain, runner image và build environment

Compiler, SDK, package manager, action/plugin và runner image đều có thể ảnh hưởng kết quả build. Toolchain không được quản lý có thể chứa lỗ hổng, binary bị thay hoặc phiên bản khác nhau giữa các lần build.

Kiểm tra:

- Runner image có immutable version/digest không?
- OS package và toolchain có được patch không?
- Build tool/plugin có được pin và xác minh nguồn không?
- Có cài tool từ Internet trong lúc job chạy không?
- Có script bootstrap tải binary không có checksum không?
- Có runner image khác nhau giữa release và test không?
- Toolchain có chứa credential hoặc config mặc định không?

Biện pháp:

- Dùng golden image có owner, version và build provenance.
- Pin image theo digest hoặc version bất biến.
- Tạo image qua pipeline được bảo vệ.
- Scan vulnerability và kiểm tra cấu hình định kỳ.
- Hạn chế cài tool động trong production release job.
- Verify checksum/signature của toolchain.
- Ghi lại phiên bản compiler, SDK và build tool vào provenance.
- Rebuild image từ source khi có thay đổi bảo mật.

## 20. Log, test report và workspace data leakage

Build log có thể chứa environment, command, path, stack trace, test fixture, token hoặc dữ liệu lấy từ private repository. Test report và crash dump cũng có thể giữ thông tin nhạy cảm.

Biện pháp:

- Mask secret nhưng vẫn tránh truyền secret vào output.
- Tắt shell tracing/debug khi xử lý credential.
- Không dump toàn bộ environment hoặc process list.
- Hạn chế ai có thể xem log và artifact.
- Áp dụng retention theo project và data classification.
- Che dữ liệu cá nhân trong test report.
- Không lưu core dump hoặc memory dump không cần thiết.
- Dọn workspace và temp file sau job.
- Hạn chế upload artifact từ untrusted workflow.
- Ghi audit khi tải log hoặc artifact nhạy cảm.

Masking không phải bảo đảm tuyệt đối; secret có thể bị encode, chia nhỏ hoặc ghi vào file. Thiết kế tốt nhất là không đưa secret vào job không cần nó và không để script tùy ý đọc credential.

## 21. Webhook, trigger và event authenticity

Pipeline có thể được kích hoạt từ webhook của source control, registry, issue tracker hoặc deployment system. Nếu trigger không được xác minh, attacker có thể gửi event giả, kích hoạt build không mong muốn hoặc lạm dụng quyền tích hợp.

Kiểm tra:

- Webhook có xác minh signature hoặc shared secret không?
- Có chống replay hoặc timestamp quá cũ không?
- Event có xác minh repository, project, branch và sender không?
- Có allowlist event type và action không?
- Token webhook có được rotate và lưu trong secret manager không?
- Một integration có thể trigger pipeline của project khác không?
- Có thể giả mạo tag/release hoặc branch deletion event không?
- Job có xác minh commit SHA thực tế thay vì chỉ tin payload không?

Biện pháp:

- Verify webhook signature và timestamp theo provider.
- Dùng secret riêng cho từng integration.
- Kiểm tra repository/project ID, event type và commit digest.
- Hạn chế quyền trigger và quyền service connection.
- Dedupe event và có idempotency.
- Audit trigger source, actor và workflow được gọi.
- Không lấy target deployment hoặc branch trực tiếp từ payload chưa xác minh.

## 22. Runner registration và lifecycle

Runner registration cho phép máy hoặc agent tham gia nhận job. Registration token hoặc bootstrap credential bị lộ có thể cho phép runner giả tham gia, nhận job hoặc làm rối inventory.

Các điểm cần kiểm tra:

- Ai có thể tạo, đăng ký, xóa hoặc chuyển runner?
- Registration token có TTL và scope không?
- Runner có được giới hạn vào organization/project/repository không?
- Labels/tags có thể được đặt tùy ý để nhận job privileged không?
- Runner offline hoặc không còn owner có bị thu hồi không?
- Runner agent có cập nhật và xác thực control plane không?
- Có thể clone runner image chứa credential đăng ký không?

Biện pháp:

- Dùng registration token ngắn hạn và scope hẹp.
- Tách runner group theo project/trust tier.
- Chỉ admin được duyệt runner mới hoặc thay label nhạy cảm.
- Theo dõi runner mới, runner offline và heartbeat bất thường.
- Xóa runner khi decommission hoặc nghi ngờ compromise.
- Không bake registration token vào image dùng chung.
- Tái tạo ephemeral runner theo job thay vì tái sử dụng lâu dài.

## 23. Deployment credential và release gate

Một số build server được cấp quyền deploy để tự động phát hành. Khi đó, build compromise có thể trở thành production compromise.

Kiểm soát:

- Tách build identity khỏi deploy identity.
- Chỉ release workflow trên protected branch/tag mới có quyền deploy.
- Dùng environment protection và required approver.
- Deploy artifact theo digest đã xác minh.
- Verify signature, provenance, SBOM và policy trước deploy.
- Giới hạn cloud role theo account, namespace, service và action.
- Dùng OIDC federation với trust policy hẹp.
- Hạn chế quyền sửa deployment policy và approval rule.
- Có rollback, canary và post-deploy verification.
- Audit người yêu cầu, approver, artifact digest và target.

Không để mọi job build đều có quyền production chỉ vì pipeline cần triển khai ở bước cuối. Tách job và credential theo trust boundary.

## 24. Cloud build service và shared responsibility

Với cloud build service, provider có thể quản lý host, scheduler hoặc control plane. Khách hàng vẫn chịu trách nhiệm về project configuration, source, buildspec, IAM, secret, network, artifact, approval và logging.

Inventory cần phân biệt:

- Provider-managed infrastructure.
- Customer-managed runner hoặc private worker.
- Project/build configuration.
- IAM role và service account.
- Private network connection.
- Secret integration và KMS key.
- Artifact bucket/repository.
- Log group, retention và export.
- Trigger, webhook và source connection.
- Cross-account deployment role.

Không giả định dịch vụ managed tự động cung cấp isolation theo yêu cầu. Xác minh execution environment có được tái sử dụng hay không, job có thể truy cập private network nào, và quyền được cấp cho build service identity ra sao.

## 25. Logging, monitoring và phát hiện bất thường

Build server cần telemetry để trả lời job nào chạy, source nào được build, runner nào thực thi, identity nào được dùng và artifact nào được tạo.

### Trường metadata nên ghi

- Organization/project/repository và workflow/job ID.
- Trigger type, actor, branch/tag và commit digest.
- Runner ID, pool, image digest và trust tier.
- Job identity, service account và cloud role.
- Secret reference hoặc secret access event, không ghi secret value.
- Dependency source và digest.
- Cache source/key metadata đã được làm sạch.
- Artifact name/digest, signing identity và provenance ID.
- Approval, deployment target và kết quả.
- Start/end time, exit status và correlation ID.

### Cảnh báo

- Runner mới hoặc runner đăng ký ngoài change window.
- Untrusted PR chạy trên runner có secret.
- Job token xin scope rộng hơn baseline.
- Runner truy cập destination network mới.
- Secret được đọc bởi workflow hoặc branch không dự kiến.
- Pipeline definition, runner label hoặc environment protection thay đổi.
- Artifact release được ghi đè hoặc digest thay đổi.
- Signing key được sử dụng ngoài workflow cho phép.
- Cache key hoặc cache writer thay đổi bất thường.
- Job thất bại lặp lại, runtime bất thường hoặc process lạ.
- Deploy không có approval/provenance hợp lệ.
- Log/audit pipeline bị dừng hoặc retention thay đổi.

Không log secret hoặc toàn bộ environment để tăng khả năng quan sát. Dùng identity, reference, digest và event metadata để truy vết.

## 26. Controlled validation và kiểm thử

Kiểm thử chỉ thực hiện trên CI organization, repository, runner, identity và environment được phê duyệt. Dùng fork hoặc repository thử nghiệm, secret giả lập và artifact vô hại. Không cố lấy secret production, thoát container, truy cập mạng ngoài phạm vi hoặc thay đổi runner production để chứng minh rủi ro.

Các bước xác minh:

1. Đối chiếu runner, pool, image và owner với inventory.
2. Xác định trust tier của từng trigger và job.
3. Kiểm tra pull request/fork không nhận production secret hoặc write token.
4. Xác minh job token chỉ có permission cần thiết.
5. Kiểm tra runner job isolation, workspace cleanup và cache separation.
6. Xác minh container/VM không có privileged mount hoặc host credential ngoài nhu cầu.
7. Kiểm tra network egress và metadata endpoint theo policy.
8. Xác minh secret chỉ được inject vào job được duyệt và không xuất hiện trong log/artifact.
9. Kiểm tra dependency lock, registry source, checksum và SBOM.
10. Xác minh cache untrusted không được release job sử dụng.
11. Kiểm tra artifact digest, immutability, signature và provenance.
12. Xác minh signing key không nằm trên runner và signer policy giới hạn.
13. Kiểm tra deployment chỉ nhận artifact đã xác minh và có approval.
14. Đối chiếu audit cho runner registration, pipeline change, secret access và deploy.
15. Kiểm tra runner decommission thu hồi credential và xóa dữ liệu theo policy.

### Tiêu chí hoàn tất

- Build system, runner và pipeline có owner và trust tier.
- Job untrusted được chạy trong môi trường cách ly, không có secret nhạy cảm.
- Identity và token có scope tối thiểu, thời hạn rõ.
- Runner không truy cập network hoặc host resource ngoài nhu cầu.
- Dependency, toolchain và cache có nguồn gốc được kiểm soát.
- Artifact có digest bất biến và provenance/signature được xác minh.
- Signing và deployment permission được tách biệt.
- Log, audit và monitoring có thể truy nguyên mà không lộ secret.

## 27. Xử lý khi build server hoặc runner bị compromise

Khi có dấu hiệu runner hoặc pipeline bị xâm nhập:

1. Xác định runner, job, repository, workflow, commit và thời điểm liên quan.
2. Dừng job và cô lập runner khỏi network theo incident procedure.
3. Thu hồi runner registration token, job token và credential có thể bị lộ.
4. Thu hồi cloud session, deploy token, registry credential và signing authorization liên quan.
5. Bảo toàn log, audit, workspace snapshot và evidence theo quy trình.
6. Kiểm tra pipeline definition, reusable workflow, runner image và bootstrap script.
7. Kiểm tra secret access, outbound connection, process và file bất thường.
8. Xác định artifact được tạo hoặc publish trong khoảng ảnh hưởng.
9. Quarantine artifact nghi ngờ và ngăn deploy/promote.
10. Rebuild artifact từ source và runner image đã xác minh.
11. Rotate key/credential và review trust policy.
12. Kiểm tra persistence qua webhook, runner registration, service account, cache hoặc integration.
13. Khôi phục pipeline từ source of truth và xác minh approval policy.
14. Thực hiện post-incident review và cập nhật inventory/detection.

Xóa runner khỏi giao diện không đủ nếu credential, cache, artifact hoặc token đã được sao chép ra ngoài. Cần đánh giá toàn bộ credential và artifact mà job có thể truy cập hoặc tạo.

## 28. Lỗi thiết kế thường gặp

| Lỗi | Rủi ro | Biện pháp |
|---|---|---|
| Runner dùng chung cho untrusted PR và release | Job không tin cậy có thể tác động job đặc quyền | Tách trust tier và runner pool |
| Persistent runner không cleanup | Credential/file từ job trước còn lại | Ephemeral runner và workspace cleanup |
| Job token mặc định write toàn repository | Pipeline bị lạm dụng để sửa source/release | Permission theo job và least privilege |
| Secret production có trong fork workflow | Contributor không tin cậy có thể lấy credential | Không cấp secret; dùng test secret riêng |
| Runner có Docker socket hoặc privileged mode | Job có thể ảnh hưởng host/runtime | Rootless hoặc VM isolation |
| Runner có quyền truy cập production subnet | Build script có thể pivot tới hệ thống nội bộ | Egress allowlist và network segmentation |
| Cache dùng chung giữa trust tier | Cache poisoning hoặc artifact sai | Cache namespace riêng và writer allowlist |
| Dependency không khóa version | Build có thể nhận code thay đổi ngoài review | Lockfile, pin và verify digest |
| Artifact tag mutable | Deploy có thể lấy binary khác | Digest bất biến và signature verification |
| Signing key nằm trên runner | Runner compromise có thể ký artifact độc hại | External signer/KMS và policy |
| Build và deploy dùng chung identity | Build compromise có thể deploy production | Tách identity và release gate |
| Log lưu secret và environment | Credential leakage | Secret hygiene, redaction và access control |
| Runner registration token dài hạn | Runner giả có thể tham gia pool | Token ngắn hạn và scope hẹp |
| Không có provenance | Khó xác minh nguồn artifact | Attestation và policy verification |

## 29. Ưu tiên rủi ro

Đánh giá dựa trên trust tier, quyền runner, secret, network, artifact và khả năng deploy.

| Tình huống | Tác động tiềm tàng | Ưu tiên |
|---|---|---|
| Public PR chạy trên runner có production secret và deploy permission | Lộ credential và phát hành code trái phép | Rất cao |
| Persistent runner dùng chung nhiều project, có quyền nội bộ rộng | Pivot và truy cập chéo project | Rất cao |
| Signing key có thể đọc trực tiếp từ runner | Ký artifact độc hại sau khi runner bị chiếm | Rất cao |
| Release artifact không có digest/provenance verification | Artifact bị thay mà không phát hiện | Cao |
| Build cache untrusted được release job sử dụng | Cache poisoning ảnh hưởng artifact | Cao |
| Job token có write/admin scope không cần thiết | Sửa repository hoặc pipeline | Cao |
| Runner image cũ nhưng isolated và không có secret | Rủi ro cần xử lý theo mức exposure và exploitability | Trung bình đến cao |
| Build job công khai chỉ dùng runner ephemeral và không có secret | Phạm vi tác động hẹp hơn | Theo dõi |

Không xếp hạng chỉ dựa trên việc dùng SaaS hay self-hosted. Cần xem runner isolation, trust tier, identity, network, secret và quyền publish/deploy thực tế.

## 30. Quản lý thay đổi và vòng đời build server

Build server thay đổi khi thêm repository, runner pool, toolchain, secret, cache, registry, reusable workflow hoặc deployment target. Mỗi thay đổi có thể mở rộng quyền hoặc thay đổi nguồn gốc artifact.

| Giai đoạn | Việc cần làm |
|---|---|
| Yêu cầu | Ghi project, owner, source, trust tier và output |
| Thiết kế | Chọn runner, executor, network, identity, secret và cache |
| Review | Kiểm tra pipeline permission, dependency, artifact và release gate |
| Triển khai | Dùng IaC/pipeline được bảo vệ và runner image đã duyệt |
| Xác minh | Test isolation, secret access, provenance và deploy policy |
| Vận hành | Patch runner, review token, theo dõi drift và audit |
| Thay đổi | Review workflow, image, label, cache, registry và trust policy |
| Thu hồi | Xóa runner, revoke token, xóa cache/workspace và xử lý artifact |

Runner tạm thời cần tự hủy sau job. Runner persistent cần owner, patch schedule và thời hạn review. Khi decommission project, cần xóa webhook, service connection, secret, cache, registry permission và runner registration liên quan.

## 31. Ví dụ áp dụng: pipeline build và release container

Một nhóm phát triển dịch vụ thanh toán dùng CI để build container image. Ban đầu, mọi pull request và release job chạy trên cùng self-hosted runner pool. Job token có quyền write repository; cloud access key được lưu trong biến pipeline; Docker socket được mount vào container build. Artifact được publish theo tag có thể ghi đè và deployment job tải tag đó để triển khai.

Nhóm inventory xác định runner có thể truy cập private network, registry và cloud account. Một pull request chưa được review có thể chạy script trong cùng pool với job release, còn cache dùng chung và không có provenance.

Nhóm thiết kế lại:

| Thành phần | Thiết kế | Kiểm soát |
|---|---|---|
| Untrusted PR | Runner ephemeral riêng | Không secret, read-only token và egress hạn chế |
| Protected build | Runner pool theo project | Workspace riêng và cache theo trust tier |
| Runner image | Image versioned, được scan | Rebuild và patch theo lịch |
| Cloud identity | OIDC federation | Trust policy giới hạn repo, branch và workflow |
| Container build | Builder cách ly | Không mount Docker socket vào job không tin cậy |
| Dependency | Lockfile và registry proxy | Verify digest và SBOM |
| Artifact | Repository immutable | Deploy theo digest |
| Signing | External signing service | Policy kiểm tra provenance trước khi ký |
| Release | Protected environment | Approval và deploy identity riêng |
| Audit | Centralized log | Ghi commit, runner, artifact digest và approver |

Nhóm tách build job khỏi deploy job. Build job tạo image và provenance; signer xác minh workflow/source rồi ký digest; release job kiểm tra signature, provenance, vulnerability policy và approval trước khi triển khai. Runner bị hủy sau job, cache của untrusted PR không được protected release đọc và cloud credential chỉ tồn tại trong thời gian job được phép.

Kiểm thử staging xác minh pull request không thể đọc secret, không thể gọi deploy API, không thể ghi cache release và không thể truy cập subnet production. Nhóm thay đổi một byte của artifact thử nghiệm để xác minh digest/signature check thất bại, sau đó kiểm tra audit ghi nhận commit, runner identity, signer và deployment target.

Ví dụ cho thấy bảo vệ build server cần kết hợp source trust, runner isolation, identity, dependency integrity, artifact provenance và release gate. Một pipeline nhanh hoặc xanh không tự chứng minh artifact đáng tin cậy.

## 32. Chỉ số theo dõi

Các chỉ số hữu ích:

- Số build system, project, runner pool và runner theo trust tier.
- Tỷ lệ runner ephemeral và runner có image/version được quản lý.
- Số job untrusted có quyền truy cập secret hoặc network nội bộ.
- Số job token có write/admin scope.
- Số credential dài hạn và thời gian từ phát hiện tới thu hồi.
- Tỷ lệ pipeline dùng lockfile và dependency digest verification.
- Tỷ lệ artifact release có SBOM, provenance và signature hợp lệ.
- Số artifact được deploy không có approval hoặc digest verification.
- Số runner mới, runner offline và runner không owner.
- Tỷ lệ cache được tách theo project/trust tier.
- Số secret leakage finding trong log/artifact.
- Số lần thay đổi pipeline, runner label, signer policy và deploy role.
- Thời gian patch/rebuild runner image sau khi có bản vá quan trọng.

Định nghĩa mẫu số và nguồn telemetry. Tỷ lệ build thành công hoặc tốc độ pipeline không phản ánh mức an toàn nếu thiếu dữ liệu về trust tier, identity, artifact và release verification.

## 33. Danh sách tự kiểm tra

Trước khi coi build server đã được quản lý, hãy kiểm tra:

1. Đã kiểm kê control plane, runner, executor, cache, registry, signer và deployment integration chưa?
2. Mỗi build system và runner có owner, environment và trust tier không?
3. Untrusted PR có runner cách ly và không nhận production secret không?
4. Runner có ephemeral hoặc cleanup đầy đủ sau job không?
5. Job token, service identity và cloud role có scope tối thiểu và TTL rõ không?
6. Secret chỉ được inject vào job cần thiết và không xuất hiện trong log/artifact không?
7. Runner network egress có giới hạn và không thể pivot vào production ngoài nhu cầu không?
8. Docker socket, privileged mode, hostPath và Kubernetes service account có được kiểm soát không?
9. Dependency, toolchain, action/plugin và registry source có được pin/verify không?
10. Build cache có tách theo repository và trust tier không?
11. Artifact có digest bất biến, retention và access control không?
12. Provenance/SBOM/signature có được tạo và xác minh trước release không?
13. Signing key có được giữ ngoài runner và signer policy có giới hạn không?
14. Deployment identity có tách khỏi build identity và cần approval phù hợp không?
15. Webhook, runner registration và integration token có được bảo vệ và xoay vòng không?
16. Audit có thể truy nguyên source, commit, runner, identity, artifact và deployment không?
17. Có quy trình cô lập runner, revoke credential, quarantine artifact và rebuild sau incident không?

Nếu chưa thể trả lời, hãy ghi rõ build system, pipeline, runner, trust tier, identity, secret, network, cache, artifact và người chịu trách nhiệm xác minh. Một build-server inventory hữu ích phải cho biết code nào có thể chạy ở đâu, với quyền gì, truy cập được tài nguyên nào, tạo artifact nào và cách chứng minh artifact đó đến từ một quy trình build được tin cậy.
