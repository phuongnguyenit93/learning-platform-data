# Release credential

Quy trình release thường cần credential để lấy dependency, đẩy image hoặc package lên registry, ký artifact, tạo release, cập nhật hạ tầng và triển khai ứng dụng. Những credential này có thể là access token, API key, SSH key, client certificate, signing key, cloud role, workload identity hoặc token do CI platform cấp. Chúng nối pipeline với các hệ thống có quyền cao và vì vậy tạo thành một phần quan trọng của development và CI/CD attack surface.

**Release credential** là thông tin xác thực hoặc danh tính máy được dùng trong quá trình build, ký, phát hành, promotion và triển khai phần mềm. Credential có thể đại diện cho một người, pipeline, runner, release service, package publisher hoặc deployment workload. Mỗi credential cần có owner, mục đích, phạm vi quyền, thời hạn, nơi lưu, cách sử dụng, cơ chế rotation và quy trình thu hồi.

Nếu credential phát hành bị lộ, attacker có thể publish package độc hại, thay image, ký artifact giả, tạo release trái phép hoặc triển khai mã vào production. Rủi ro không chỉ đến từ secret bị commit vào repository. Credential có thể bị lộ trong log, build output, cache, runner bị xâm nhập, artifact, debug session hoặc qua một workflow không tin cậy được cấp quyền quá rộng.

Thiết kế an toàn nên ưu tiên danh tính workload và credential ngắn hạn, giới hạn quyền theo từng bước, tách môi trường và nhiệm vụ, bảo vệ runner, yêu cầu xác minh artifact trước khi triển khai, đồng thời ghi audit để biết credential nào đã được sử dụng ở đâu.

## 1. Release credential trong chuỗi cung ứng phần mềm

Một release pipeline có thể sử dụng nhiều credential khác nhau. Không nên gộp tất cả thành một token có quyền đọc source, ghi registry, ký artifact và deploy production.

Các giai đoạn thường gặp:

1. Source checkout: truy cập repository và submodule.
2. Dependency retrieval: tải package từ registry riêng hoặc kho artifact.
3. Build: truy cập cache, builder và tài nguyên cần thiết.
4. Artifact publish: đẩy package hoặc container image.
5. Signing: ký image, package, manifest hoặc provenance.
6. Release management: tạo release, tag hoặc metadata.
7. Promotion: đưa cùng artifact qua staging và production.
8. Deployment: cập nhật workload hoặc hạ tầng.
9. Post-deploy: kiểm tra sức khỏe, telemetry và rollback.

Mỗi bước nên dùng identity riêng nếu có thể. Credential của bước build không nhất thiết được phép deploy production; credential đọc dependency không cần quyền publish package; signing identity không nên có quyền sửa source.

### 1.1. Các loại credential phổ biến

| Loại | Mục đích | Rủi ro chính |
|---|---|---|
| Repository token | Checkout source hoặc cập nhật release metadata | Đọc/ghi repository ngoài phạm vi |
| Package registry token | Pull hoặc publish package | Package poisoning, thay artifact |
| Container registry credential | Pull/push image | Thay image hoặc đọc image nội bộ |
| Cloud access key | Truy cập tài nguyên cloud | Credential dài hạn, quyền rộng |
| OIDC workload token | Liên kết CI identity với cloud role | Trust policy quá rộng |
| SSH key/certificate | Truy cập host hoặc deployment target | Pivot, truy cập máy ngoài scope |
| Client certificate | Xác thực service-to-service | Private key bị lộ hoặc trust quá rộng |
| Artifact signing key | Ký package, image hoặc release | Ký mã độc như artifact đáng tin |
| Release API token | Tạo release, tag hoặc deploy | Phát hành ngoài quy trình |
| Database migration credential | Thay đổi schema production | Truy cập hoặc phá hủy dữ liệu |

### 1.2. Credential không đồng nghĩa secret file

Một credential có thể là token ngắn hạn được cấp khi job chạy, certificate được phát hành theo workload identity, quyền IAM được gắn với runner hoặc chữ ký được tạo qua signing service. Mục tiêu là quản lý quyền và danh tính, không chỉ tìm các chuỗi bí mật trong file.

Một runner có thể không lưu secret lâu dài nhưng vẫn có quyền gọi API để lấy credential mới. Vì vậy, phải kiểm soát identity của runner, điều kiện federation, workflow được phép yêu cầu token và target role được cấp.

## 2. Luồng credential qua release pipeline

~~~mermaid
flowchart LR
  source["Source repository"] --> ci["CI workflow"]
  ci --> runner["Isolated runner identity"]
  runner --> deps["Read dependency registry"]
  runner --> build["Build artifact"]
  build --> publish["Publish identity"]
  publish --> registry["Artifact registry"]
  registry --> attest["Signing / attestation service"]
  attest --> promote["Promotion approval"]
  promote --> deploy["Deployment identity"]
  deploy --> prod["Production environment"]
  runner --> audit["Credential and release audit"]
  publish --> audit
  attest --> audit
  deploy --> audit
~~~

Luồng trên cần có trust boundary giữa source, workflow, runner, registry, signing service và production. Một bước bị xâm phạm không nên tự động có quyền điều khiển mọi bước còn lại.

### 2.1. Trust boundary theo giai đoạn

- Pull request từ fork hoặc branch không tin cậy không được nhận secret production.
- Build runner không nên có quyền publish release nếu chưa qua policy.
- Publisher chỉ ghi vào repository/package namespace được chỉ định.
- Signing service chỉ ký artifact từ builder/workflow đã xác minh.
- Promotion service kiểm tra digest và evidence trước khi cấp quyền deploy.
- Deployment identity chỉ thay đổi tài nguyên thuộc ứng dụng và môi trường được phép.

### 2.2. Quyền đọc và quyền ghi

Tách read và write permission. Một pipeline chỉ cần tải dependency nên dùng token read-only. Job publish cần quyền ghi vào một package namespace cụ thể. Không dùng token có quyền quản trị toàn tổ chức chỉ vì một thao tác publish cần write access.

### 2.3. Credential theo từng job

Credential nên được cấp trong thời gian job chạy và hết hạn sau khi hoàn thành. Không truyền credential qua artifact, cache hoặc output để job sau dùng lại. Nếu cần chuyển trạng thái giữa các job, truyền reference hoặc artifact đã xác minh rồi cấp credential mới cho job tiếp theo.

## 3. Nguyên tắc thiết kế credential

### 3.1. Least privilege

Mỗi credential chỉ được phép thực hiện action cần thiết trên resource cụ thể. Phạm vi cần giới hạn theo:

- Repository, project hoặc package namespace.
- Cloud account, subscription, project hoặc resource group.
- Cluster, namespace, workload hoặc deployment target.
- Artifact type, signing purpose và release channel.
- Environment: development, staging hoặc production.
- Action: read, write, publish, sign, promote hoặc deploy.

Tránh wildcard trên repository, package, resource hoặc environment nếu không có lý do được review.

### 3.2. Short-lived credential

Credential ngắn hạn làm giảm cửa sổ sử dụng khi bị lộ. Ưu tiên token có thời hạn ngắn, certificate ngắn hạn hoặc temporary cloud credentials thay cho access key dài hạn.

Thời hạn cần đủ cho tác vụ và có thể refresh theo một flow được xác minh. Không đặt expiry quá ngắn đến mức job phải lưu credential vào file hoặc log để tiếp tục hoạt động.

### 3.3. Workload identity thay cho static key

Nếu CI platform và cloud provider hỗ trợ OIDC federation hoặc workload identity, ưu tiên cơ chế này. CI job nhận token gắn với workflow identity; cloud provider xác minh issuer, subject và audience rồi cấp credential tạm thời.

Federation giảm nhu cầu lưu cloud access key lâu dài trong CI secret store. Tuy nhiên, trust policy quá rộng vẫn cho phép workflow không tin cậy nhận role. Cần giới hạn repository, branch/tag, workflow, environment và audience theo khả năng nền tảng.

### 3.4. Tách nhiệm vụ

Tách người viết code, người phê duyệt release, signing service và deployment identity khi mức độ rủi ro yêu cầu. Không để một token vừa tạo artifact vừa tự phê duyệt và triển khai artifact đó vào production.

### 3.5. Không chia sẻ credential

Credential dùng chung làm khó xác định ai hoặc job nào đã sử dụng và khiến thu hồi ảnh hưởng nhiều hệ thống. Tạo identity riêng theo ứng dụng, môi trường, pipeline và mục đích.

### 3.6. Credential có owner và vòng đời

Mỗi credential cần owner chịu trách nhiệm, ngày tạo, mục đích, scope, expiry, nơi lưu, nơi được sử dụng và kế hoạch thu hồi. Credential không có owner hoặc không có lần sử dụng hợp lệ trong thời gian dài cần được review và loại bỏ theo quy trình.

## 4. CI runner và workflow identity

Runner là nơi credential được sử dụng. Một runner bị xâm nhập có thể đọc environment, filesystem, process memory, workspace hoặc token mà job được cấp.

### 4.1. Runner isolation

- Dùng runner ephemeral cho release và job có quyền cao.
- Tách runner của pull request không tin cậy khỏi runner release.
- Không tái sử dụng workspace giữa job có trust level khác nhau.
- Không chạy job không tin cậy trên runner persistent có secret hoặc credential cache.
- Giới hạn network egress tới registry, identity provider và service cần thiết.
- Cập nhật runner image, agent, plugin và toolchain.
- Hủy runner sau job nhạy cảm.

### 4.2. Workflow permissions

CI platform có thể cấp token mặc định cho workflow. Cấu hình quyền rõ ràng ở mức tối thiểu; không để mọi workflow có quyền write repository, publish package hoặc tạo release.

Tách workflow build, test, publish, sign và deploy. Một workflow chạy từ pull request không nên có cùng permission set với workflow phát hành production.

### 4.3. Trigger và nguồn workflow

Xem xét các trigger như pull_request, push, tag, release, workflow_dispatch, schedule và repository_dispatch. Một workflow có quyền cao nhưng có thể được kích hoạt từ branch hoặc event không tin cậy sẽ tạo đường chiếm credential.

Review:

- Ai có thể tạo hoặc sửa workflow file?
- Ai có thể tạo tag hoặc release?
- Pull request từ fork có thể truy cập secret không?
- Workflow có chạy mã từ branch không được bảo vệ không?
- Reusable workflow hoặc action bên ngoài có thể nhận token nào?
- Có thể truyền input tùy ý vào script đặc quyền không?

### 4.4. Workflow pinning

Pin reusable workflow, action, plugin và tool theo commit hoặc version đã xác minh khi nền tảng hỗ trợ. Tag mutable có thể bị di chuyển sang code khác, khiến job tiếp theo thực thi nội dung ngoài dự kiến.

## 5. Secret store và cách truyền credential

Secret store giúp tập trung quản lý nhưng không tự bảo đảm credential an toàn. Cần giới hạn ai có thể đọc secret, workflow nào có thể yêu cầu và nơi credential được sử dụng.

### 5.1. Secret manager

Dùng secret manager hoặc CI secret store được phê duyệt thay cho hardcode trong source, Dockerfile, script hoặc manifest. Chia secret theo environment và project; không dùng một secret chung cho toàn tổ chức.

### 5.2. Inject secret trong runtime của job

Chỉ cấp secret cho step cần dùng. Tránh đặt secret ở global environment của toàn workflow nếu nhiều step không cần. Hạn chế process và script con có thể đọc environment.

### 5.3. Truyền qua file

Một số tool yêu cầu credential dưới dạng file. Tạo file tạm với permission tối thiểu, đặt trong thư mục riêng của job và xóa sau khi dùng. Không đưa file credential vào artifact, cache hoặc workspace dùng lại.

Xóa file không bảo đảm xóa sạch khỏi snapshot hoặc filesystem backing store. Với credential nhạy cảm, ưu tiên mount/in-memory mechanism hoặc credential helper có vòng đời ngắn.

### 5.4. Masking và log

CI masking có thể che một số giá trị secret trong log nhưng không phải ranh giới bảo mật hoàn chỉnh. Encoding, substring, base64, transform, debug output hoặc ghi file có thể làm lộ credential.

Không in environment, shell trace, HTTP request headers hoặc command line có token. Không dùng masking thay cho quyền tối thiểu và runner isolation.

### 5.5. Secret trong cache và artifact

Không cache thư mục chứa credential, kubeconfig, .npmrc, .pypirc, netrc hoặc cloud config nếu không có lý do và kiểm soát rõ. Kiểm tra artifact và cache trước khi chia sẻ giữa job hoặc project.

## 6. OIDC federation và cloud workload identity

OIDC federation cho phép CI job chứng minh danh tính thông qua token do CI platform phát hành thay vì lưu access key cloud lâu dài.

### 6.1. Các claim cần kiểm tra

Trust policy nên kiểm tra:

- Issuer: hệ thống phát hành token.
- Audience: bên nhận được phép sử dụng token.
- Subject: repository, project, branch, tag hoặc environment.
- Workflow identity: workflow hoặc reusable workflow cụ thể khi provider hỗ trợ.
- Repository owner hoặc project namespace.
- Event hoặc ref condition nếu có.
- Thời hạn token và quy trình xác minh chữ ký.

Không chỉ kiểm tra issuer. Nếu mọi workflow từ cùng issuer đều có thể nhận production role, trust policy vẫn quá rộng.

### 6.2. AWS, Azure và Google Cloud

Các nền tảng cloud có cách ánh xạ OIDC token và policy khác nhau. Khi triển khai, cần dùng tài liệu provider và kiểm tra điều kiện cụ thể:

- AWS thường dùng IAM OIDC provider và role trust policy với condition trên audience và subject.
- Azure có thể dùng federated identity credential gắn issuer, subject và audience với identity trong Microsoft Entra.
- Google Cloud có thể dùng Workload Identity Federation provider và attribute condition để giới hạn principal.

Không sao chép trust policy mẫu mà chưa thay repository, branch, environment và audience. Điều kiện wildcard quá rộng có thể cho phép fork hoặc branch không được bảo vệ nhận role production.

### 6.3. Tách role theo environment

Tạo role riêng cho development, staging và production. Production role chỉ được cấp từ workflow và environment được bảo vệ; không dùng chung role có quyền deploy tất cả môi trường.

### 6.4. Token exchange

Token OIDC của CI và credential cloud được cấp sau exchange là hai credential khác nhau. Không ghi raw token hoặc temporary credential vào log. Hạn chế token audience, thời hạn, permission và nơi có thể sử dụng.

## 7. Package registry và artifact publishing

Credential publish package hoặc image có thể cho phép thay đổi artifact mà downstream tin cậy.

### 7.1. Tách pull và push

Dùng token read-only cho dependency retrieval. Chỉ release job đã được phê duyệt mới có quyền push package. Không cấp quyền delete hoặc overwrite nếu không cần.

### 7.2. Namespace và repository scope

Giới hạn credential vào package namespace, project hoặc repository cụ thể. Tránh token có quyền publish mọi package của organization.

### 7.3. Immutable release

Bảo vệ release tag và version khỏi overwrite. Gắn artifact với digest và source revision. Nếu registry hỗ trợ immutable tag, bật policy cho release artifact.

### 7.4. Dependency confusion

Credential đọc registry nội bộ cần được cấu hình để package manager ưu tiên đúng nguồn. Không để package nội bộ bị thay bằng package public cùng tên hoặc version cao hơn ngoài dự kiến.

### 7.5. Publish provenance

Gắn artifact với source commit, builder identity, workflow run, dependency materials và build provenance. Consumer cần xác minh evidence trước khi tin package.

## 8. Artifact signing và signing credential

Signing key có giá trị cao vì chữ ký khiến artifact được nhận diện là phát hành bởi một identity đáng tin. Nếu attacker có thể sử dụng signing identity, họ có thể ký artifact độc hại.

### 8.1. Bảo vệ private key

- Không lưu private signing key trong repository hoặc container image.
- Không đưa key vào runner persistent.
- Ưu tiên HSM, KMS hoặc signing service.
- Giới hạn principal được yêu cầu ký.
- Giới hạn artifact type và digest được ký.
- Ghi audit cho mọi yêu cầu ký.
- Có quy trình rotation, revocation và incident response.

### 8.2. Keyless signing

Keyless signing có thể dùng identity OIDC ngắn hạn và chứng thư tạm thời để ký artifact. Mô hình này giảm quản lý private key dài hạn nhưng phụ thuộc vào trust policy, identity issuer, transparency log và verifier policy.

Consumer phải xác minh signer identity và source/workflow claim, không chỉ kiểm tra rằng artifact có một chữ ký hợp lệ.

### 8.3. Signing policy

Policy cần xác định:

- Ai hoặc workflow nào được ký.
- Loại artifact nào được ký.
- Digest nào được ký.
- Provenance nào phải có.
- Issuer và subject nào được chấp nhận.
- Khi nào phải từ chối ký.
- Cách xử lý khi key hoặc identity bị xâm phạm.

### 8.4. Tách ký và deploy

Signing service không nên tự deploy artifact. Deployment service xác minh signature và provenance rồi mới thực hiện promotion. Tách hai identity giúp giảm khả năng một credential duy nhất vừa tạo bằng chứng tin cậy vừa triển khai artifact.

## 9. Deployment credential

Deployment credential có thể cập nhật production workload, thay đổi hạ tầng hoặc chạy migration. Đây là một trong những credential có tác động lớn nhất.

### 9.1. Scope theo target

Giới hạn deployment identity theo:

- Ứng dụng hoặc service.
- Cluster và namespace.
- Cloud resource group hoặc project.
- Deployment action.
- Artifact repository và release channel.
- Environment và thời gian.

Không cấp cluster-admin hoặc cloud administrator cho pipeline chỉ cần cập nhật một Deployment.

### 9.2. Environment protection

Production deployment nên yêu cầu branch/tag được bảo vệ, approval hoặc environment gate theo mức rủi ro. Credential production chỉ được cấp sau khi điều kiện được đáp ứng.

### 9.3. Migration credential

Database migration có thể cần quyền DDL hoặc thay đổi dữ liệu. Tách credential migration khỏi runtime application identity; cấp trong thời gian migration; giới hạn database/schema; lưu audit và backup/rollback plan.

### 9.4. Kubernetes deployment

Dùng service account hoặc workload identity riêng cho deploy controller. RBAC chỉ cho phép cập nhật resource cần thiết trong namespace cụ thể. Không dùng một kubeconfig admin chung trong CI.

### 9.5. Rollback credential

Rollback cũng cần quyền nhưng không nên là credential không giới hạn. Định nghĩa action rollback, artifact digest đã được xác minh và target scope; ghi audit như một release action bình thường.

## 10. Separation of duties và release approval

Tách nhiệm vụ giúp ngăn một actor hoặc workflow tự tạo, ký và triển khai thay đổi không được review.

### 10.1. Vai trò

Có thể phân tách:

- Developer: thay đổi source.
- Reviewer: review code và workflow.
- Release approver: phê duyệt phát hành.
- Publisher: đưa artifact vào registry.
- Signer: ký artifact.
- Deployer: triển khai artifact đã được xác minh.
- Security/platform administrator: quản lý policy và trust.

Với team nhỏ, một người có thể giữ nhiều vai trò, nhưng production release nên có kiểm soát bù phù hợp như protected branch, signed provenance, approval độc lập hoặc audit.

### 10.2. Approval gắn với artifact

Approval cần gắn với digest, source revision, environment và release metadata cụ thể. Không phê duyệt chung một workflow mà không biết artifact nào sẽ được triển khai.

Nếu artifact thay đổi sau approval, cần đánh giá lại. Cùng tag không có nghĩa cùng nội dung; digest mới cần qua kiểm tra và approval tương ứng.

### 10.3. Emergency release

Emergency release có thể rút ngắn quy trình nhưng cần identity riêng, lý do, target, thời hạn và audit. Review sau sự kiện và thu hồi quyền tạm thời.

## 11. Release credential trong các event và workflow không tin cậy

Một trong những rủi ro phổ biến là workflow đặc quyền chạy code do contributor hoặc dependency không tin cậy kiểm soát.

### 11.1. Pull request từ fork

Không cấp secret production cho workflow chạy code từ fork hoặc pull request không tin cậy. Tách kiểm tra build/test không có secret khỏi publish/deploy workflow.

### 11.2. Script và build hook

Dependency có thể chạy install script, build hook hoặc plugin trong runner. Nếu runner có token publish hoặc cloud credential, mã dependency có thể đọc và sử dụng chúng.

Giảm quyền của job build; chỉ cấp credential sau khi các bước xử lý dependency không tin cậy đã hoàn tất, hoặc dùng runner/step tách biệt và cơ chế artifact promotion đã xác minh.

### 11.3. Reusable workflow

Review workflow được gọi từ repository khác. Xác minh source, version pinning, permission inheritance và secret passing. Không forward toàn bộ secret cho reusable workflow nếu chỉ cần một phần.

### 11.4. Self-hosted runner

Self-hosted runner có thể lưu cache, workspace và credential residue. Tách runner theo trust level; dùng ephemeral VM/container; bảo vệ registration token; giới hạn ai có thể gán job vào runner group.

### 11.5. Pipeline configuration

Workflow file là mã có thể sử dụng credential. Bảo vệ branch chứa workflow, yêu cầu review thay đổi permission, secret reference và deployment target. Theo dõi thay đổi policy của CI platform.

## 12. Rotation, expiry và revocation

Credential cần vòng đời rõ ràng. Rotation không chỉ là đổi chuỗi secret; cần cập nhật consumer, xác minh credential mới và thu hồi credential cũ.

### 12.1. Rotation định kỳ và theo sự kiện

Rotate khi:

- Đến hạn theo policy.
- Nhân sự hoặc service owner thay đổi.
- Runner, repository hoặc endpoint bị xâm phạm.
- Secret có thể đã xuất hiện trong log, artifact hoặc cache.
- Signing key hoặc certificate có dấu hiệu compromise.
- Nhà cung cấp yêu cầu thay credential.

Với workload identity ngắn hạn, rotation thường diễn ra qua việc cấp token mới theo flow thay vì cập nhật static secret. Nhưng issuer key, trust policy và signing identity vẫn cần review.

### 12.2. Quy trình rotation

1. Xác định credential, owner, consumer và quyền hiện tại.
2. Tạo credential mới với scope đã review.
3. Cập nhật secret store hoặc trust configuration.
4. Kiểm thử một job hoặc môi trường canary.
5. Xác minh job dùng credential mới.
6. Thu hồi credential cũ.
7. Kiểm tra không còn consumer phụ thuộc credential cũ.
8. Ghi audit và cập nhật inventory.

### 12.3. Revocation khẩn cấp

Khi credential bị lộ:

- Disable hoặc revoke token/key/certificate.
- Chặn identity hoặc trust relationship có thể cấp credential mới.
- Dừng workflow hoặc runner nghi bị xâm phạm.
- Thu hồi session và temporary credentials khi provider hỗ trợ.
- Kiểm tra package, artifact, release và deployment được tạo trong cửa sổ ảnh hưởng.
- Rotate credential downstream mà credential bị lộ có thể truy cập.

Không chỉ rotate secret gốc nếu attacker vẫn có thể mint credential mới qua OIDC trust policy hoặc workflow bị chiếm.

### 12.4. Credential orphaned

Khi repository, pipeline hoặc service bị decommission, xóa secret, deploy key, registry token, OIDC trust, certificate và signing permission liên quan. Xác minh không còn workflow hoặc runner sử dụng credential trước khi thu hồi.

## 13. Secret leakage trong pipeline

Credential có thể rò rỉ ở nhiều nơi:

- Source code, workflow file hoặc commit history.
- Build log, debug trace và shell history.
- Process arguments hoặc environment dump.
- Workspace, temporary file và runner snapshot.
- Cache, artifact và container layer.
- Test report, crash dump và telemetry.
- Pull request output hoặc workflow summary.
- Notification, chat hoặc issue comment.
- Reusable workflow và third-party action.

### 13.1. Secret scanning

Dùng secret scanning ở repository và commit history. Tích hợp pre-commit hoặc push protection nếu phù hợp. Quét cả artifact, container image và log theo policy.

Secret scanner có thể bỏ sót token tùy biến hoặc credential được encode. Cần kết hợp inventory, pattern detection, audit use và quyền tối thiểu.

### 13.2. Không chỉ xóa secret khỏi commit mới

Nếu credential đã được commit, nó có thể còn trong Git history, fork, clone, cache hoặc artifact. Xem credential là đã lộ; revoke/rotate trước, sau đó xử lý history và bản sao theo incident procedure.

### 13.3. Masking không đủ

Masking chỉ là biện pháp giảm lộ qua log. Một script độc hại có thể gửi secret qua network, encode thành dạng khác hoặc ghi ra artifact. Cần giới hạn egress, runner isolation, workflow trust và credential scope.

## 14. Release provenance và credential chain

Credential cần được liên kết với evidence về artifact. Một release đáng tin phải cho biết source, builder, workflow, signer và deployment identity nào đã tham gia.

### 14.1. Provenance

Provenance có thể ghi:

- Repository và source revision.
- Workflow identity và run ID.
- Builder identity và runner image.
- Dependency materials.
- Build parameters và toolchain.
- Artifact digest.
- Signing identity và attestation.
- Promotion và deployment record.

Không đưa secret hoặc raw token vào provenance. Dùng identity reference, key ID, issuer và verification result.

### 14.2. Digest và artifact identity

Gắn approval, signature, scan result và deployment với digest. Tag hoặc tên file dễ đọc không đủ để chứng minh nội dung không đổi.

### 14.3. Verifier độc lập

Deployment gate nên xác minh signature, provenance, source branch, builder identity và policy bằng verifier độc lập. Không để chính workflow build tự tuyên bố artifact đạt yêu cầu mà không có bằng chứng được xác minh.

## 15. Audit và giám sát release credential

### 15.1. Sự kiện cần ghi

- Credential created, issued, rotated, revoked và expired.
- Secret read/access event từ secret manager.
- OIDC token request và cloud role assumption.
- Repository token và package publish activity.
- Image push, tag change và artifact delete.
- Signing request, signer identity và digest.
- Release approval, promotion và deployment.
- Runner registration, assignment và configuration change.
- Workflow permission, secret reference và environment protection change.
- Failed authentication hoặc scope violation.

### 15.2. Context cần liên kết

Ghi actor, repository, workflow, run ID, branch/tag, commit, runner identity, environment, target, artifact digest, credential reference và approval. Không ghi raw secret hoặc token.

### 15.3. Dấu hiệu bất thường

- Credential được dùng từ runner hoặc workflow lạ.
- Token publish được dùng ngoài release window.
- Một job test yêu cầu quyền deploy hoặc signing.
- OIDC role được assume từ branch hoặc repository không mong đợi.
- Package hoặc image được publish mà không có release approval.
- Signing request từ builder identity lạ.
- Secret manager access tăng đột biến.
- Runner persistent xuất hiện trên project không thuộc owner.
- Tag release bị overwrite hoặc digest thay đổi.
- Deployment dùng artifact không có provenance hoặc signer hợp lệ.

### 15.4. Bảo vệ audit

Gửi audit tới hệ thống tập trung mà runner và release identity không thể sửa/xóa. Hạn chế quyền truy cập log, thiết lập retention và cảnh báo khi audit stream bị gián đoạn.

## 16. Release credential inventory

Inventory cần bao gồm cả static secret và danh tính có khả năng cấp credential tạm thời.

### 16.1. Trường thông tin nên có

| Trường | Mục đích |
|---|---|
| Credential ID | Reference không chứa secret |
| Type | Token, API key, SSH key, certificate, OIDC role hoặc signing identity |
| Owner | Team hoặc service chịu trách nhiệm |
| Purpose | Read, publish, sign, promote hoặc deploy |
| Issuer | Hệ thống phát hành |
| Subject/workload | Repository, workflow, runner hoặc service |
| Scope | Repository, package, cloud resource, cluster hoặc namespace |
| Environment | Development, staging hoặc production |
| Storage | Secret manager, CI store, KMS hoặc HSM reference |
| Lifetime | Issue time, expiry và rotation interval |
| Consumers | Workflow, job và service sử dụng |
| Approval | Điều kiện phê duyệt |
| Audit source | Nơi ghi hoạt động |
| Last used | Lần sử dụng gần nhất |
| Revocation | Cách disable/revoke |
| Status | Active, expired, revoked hoặc orphaned |
| Last reviewed | Ngày review gần nhất |

### 16.2. Ví dụ inventory

~~~yaml
release_credential:
  id: prod-deploy-oidc-role
  type: oidc_federated_workload_identity
  owner: platform-release
  purpose: deploy-invoice-api
  issuer: https://ci.example.internal
  subject_constraints:
    repository: payments/invoice-api
    ref: refs/tags/v*
    environment: production
  audience: cloud-deployment
  scope:
    project: production-apps
    namespace: billing
    actions:
      - update_deployment
      - read_rollout_status
  lifetime: job_scoped
  storage: no_static_secret
  approval: protected_environment
  status: active
~~~

Các giá trị chỉ minh họa. Trust policy thực tế phải dùng claim và cú pháp mà CI issuer và cloud provider hỗ trợ; wildcard tag cần được giới hạn bởi quy tắc protected tag.

### 16.3. Đối chiếu inventory

Định kỳ so sánh inventory với:

- CI secret store và variable groups.
- Repository deploy keys và access tokens.
- Cloud IAM roles, service principals và federated credentials.
- Registry robot accounts và publish tokens.
- KMS/HSM signing identities.
- Runner groups, self-hosted agents và reusable workflows.
- Deployment controllers và database migration users.
- Audit logs và last-used metadata.

Không chỉ liệt kê secret store. Một role federation không lưu secret tĩnh vẫn là credential path và cần owner, scope, trust policy và review.

## 17. Quy trình thiết kế release credential an toàn

### Bước 1: Liệt kê các bước release

Vẽ từ source checkout tới deploy và rollback. Ghi credential cần thiết ở từng bước, target và owner.

### Bước 2: Chọn identity riêng

Tạo identity theo job, repository, environment và nhiệm vụ. Tách read, publish, sign và deploy.

### Bước 3: Ưu tiên credential ngắn hạn

Dùng OIDC federation, workload identity hoặc certificate ngắn hạn khi phù hợp. Nếu phải dùng static secret, lưu trong secret manager và giới hạn scope.

### Bước 4: Bảo vệ workflow và runner

Tách job không tin cậy khỏi job đặc quyền, dùng runner ephemeral, pin action và review permission.

### Bước 5: Giới hạn quyền

Chỉ cấp resource/action cần thiết. Dùng protected environment, approval và branch/tag policy cho production.

### Bước 6: Bảo vệ signing và artifact

Đưa private key vào KMS/HSM hoặc signing service; ký digest và provenance; không cho runner tự lấy key không giới hạn.

### Bước 7: Kiểm tra trước deployment

Verifier xác minh digest, signature, provenance, scan policy và approval. Deployment identity chỉ chạy sau khi gate thành công.

### Bước 8: Audit, rotation và revocation

Ghi credential usage, kiểm kê định kỳ, thử rotation và duy trì quy trình thu hồi khẩn cấp.

## 18. Kiểm thử bảo mật release credential

Chỉ kiểm thử repository, runner, cloud account và release environment được phê duyệt. Dùng credential thử nghiệm và artifact vô hại; không thử publish hoặc deploy vào production ngoài phạm vi.

### 18.1. Ma trận kiểm thử

| Hạng mục | Tình huống | Kết quả mong đợi |
|---|---|---|
| Scope | Read token thử publish package | Bị từ chối |
| Repository isolation | Token repo A truy cập repo B | Bị từ chối |
| Environment separation | Dev workflow yêu cầu production role | Federation/policy từ chối |
| OIDC subject | Token từ fork hoặc branch không được phép | Không nhận role |
| Audience | Token có audience sai | Provider từ chối |
| Workflow permissions | Test job yêu cầu write/deploy | Permission không được cấp |
| Pull request | PR từ fork truy cập production secret | Secret không được cung cấp |
| Runner isolation | Job không tin cậy đọc workspace/cache của release job | Không thể truy cập |
| Secret masking | Secret được in hoặc encode trong log | Không xuất hiện; job bị xử lý theo policy |
| Cache | Cache chứa credential được chia sẻ | Policy ngăn cache leakage |
| Registry | Publisher ghi ngoài namespace | Bị từ chối |
| Tag immutability | Release tag bị overwrite | Registry chặn |
| Signing | Workflow lạ yêu cầu ký digest | Signing service từ chối |
| Signature verification | Artifact ký bởi signer không tin cậy | Deployment gate từ chối |
| Provenance | Source/builder không khớp policy | Deployment gate từ chối |
| Approval | Production deploy thiếu approval | Không cấp deploy credential |
| Deployment scope | Identity deploy vào namespace khác | Bị từ chối |
| Rotation | Credential cũ được dùng sau rotation | Bị từ chối sau khi revoke |
| Revocation | Credential bị lộ | Không thể tiếp tục mint hoặc dùng credential |
| Orphan cleanup | Repository bị xóa nhưng token còn active | Review và thu hồi |
| Audit | Publish/sign/deploy event | Có thể truy vết tới workflow và identity |

### 18.2. Kiểm thử quyền hiệu lực

Kiểm tra policy thực tế bằng principal thử nghiệm và audit event. Đừng chỉ đọc cấu hình YAML hoặc giao diện secret store; cần xác minh credential không thể thực hiện action ngoài scope.

### 18.3. Kiểm thử incident drill

Diễn tập tình huống token publish bị lộ, signing identity bị nghi compromise hoặc runner bị chiếm. Đo thời gian phát hiện, revoke, xác định artifact ảnh hưởng và ngăn deploy tiếp.

## 19. Ứng phó khi release credential bị lộ

Khi nghi credential bị lộ hoặc pipeline bị xâm phạm:

1. Xác định credential reference, issuer, owner, scope và thời điểm phát hiện.
2. Dừng workflow hoặc runner nghi bị xâm phạm.
3. Revoke token, key, certificate hoặc trust relationship liên quan.
4. Ngăn workflow lấy credential mới từ federation nếu trust path bị xâm phạm.
5. Xác định repository, package, image, release và cloud resource có thể bị truy cập.
6. Kiểm tra publish, tag, signing, promotion và deployment event trong cửa sổ ảnh hưởng.
7. Xác minh digest, signature, provenance và source revision của artifact liên quan.
8. Cách ly artifact đáng ngờ và chặn deployment mới.
9. Rotate downstream credential mà credential bị lộ có thể truy cập.
10. Khôi phục runner và workflow từ nguồn đã xác minh.
11. Phát hành artifact sạch, ký và promote theo quy trình.
12. Review trust policy, permission, secret store và audit gap.

Nếu signing key bị lộ, không chỉ phát hành key mới. Cần xác định chữ ký nào được tạo trong cửa sổ ảnh hưởng, thu hồi trust của signer theo policy và yêu cầu verifier từ chối artifact không còn đáng tin.

## 20. Những sai lầm thường gặp

- **Dùng một token cho toàn pipeline:** một job bị xâm phạm có thể publish và deploy.
- **Lưu cloud access key dài hạn trong CI:** tăng nguy cơ lộ và khó giới hạn thời gian.
- **Tin OIDC issuer mà không giới hạn subject:** workflow không tin cậy có thể nhận production role.
- **Cấp secret cho pull request từ fork:** mã không tin cậy có thể đọc credential.
- **Dùng runner persistent cho job đặc quyền:** credential residue và workspace có thể bị tái sử dụng.
- **Cho mọi workflow quyền write:** test job có thể sửa repository hoặc release.
- **Để dependency script chạy cùng quyền publish:** dependency bị xâm phạm có thể lấy token.
- **Dùng signing key trên runner:** key có thể bị đọc hoặc sử dụng ngoài ý muốn.
- **Chỉ kiểm tra tag:** tag mutable có thể trỏ tới artifact khác.
- **Bỏ qua provenance:** không biết artifact được build từ source và builder nào.
- **Tin masking là đủ:** secret vẫn có thể bị exfiltrate hoặc encode.
- **Không tách migration credential:** ứng dụng hoặc job thường có thể thay đổi schema production.
- **Không có quy trình revoke:** token đã lộ vẫn có thể hoạt động.
- **Không kiểm kê federated identity:** role không có secret tĩnh vẫn có thể cấp quyền.
- **Không thu hồi credential orphaned:** repository đã ngừng hoạt động vẫn giữ quyền publish hoặc deploy.

## 21. Checklist thiết kế và vận hành

Trước khi phát hành phần mềm, hãy kiểm tra:

- [ ] Có inventory credential và owner cho từng bước release.
- [ ] Read, publish, sign, promote và deploy dùng quyền tách biệt.
- [ ] Credential ngắn hạn được ưu tiên; static secret có lý do rõ.
- [ ] OIDC trust giới hạn issuer, audience, subject, repository, ref và environment.
- [ ] Workflow permission được khai báo tối thiểu.
- [ ] Pull request từ fork và branch không tin cậy không nhận secret production.
- [ ] Runner release được cô lập và ephemeral khi phù hợp.
- [ ] Action, reusable workflow, plugin và tool được pin version.
- [ ] Secret chỉ được cấp cho step cần thiết.
- [ ] Log, artifact, cache và workspace không chứa credential.
- [ ] Registry token giới hạn namespace và tách read/push/delete.
- [ ] Release tag và artifact digest được bảo vệ.
- [ ] Signing key nằm trong KMS/HSM hoặc signing service được bảo vệ.
- [ ] Signing policy xác minh builder, workflow và artifact digest.
- [ ] Deployment verifier kiểm tra signature, provenance và approval.
- [ ] Production identity chỉ truy cập target và action cần thiết.
- [ ] Database migration credential được tách khỏi runtime.
- [ ] Approval gắn với artifact digest và environment.
- [ ] Credential có expiry, rotation, revocation và owner.
- [ ] Audit ghi issuance, use, publish, sign, promote và deploy.
- [ ] Có quy trình xử lý token/key bị lộ và runner bị xâm phạm.
- [ ] Credential orphaned được tìm và thu hồi định kỳ.

## 22. Ví dụ thực hành: phát hành image lên production

Giả sử team phát triển invoice API. Pipeline build container image, push vào private registry, ký image và deploy lên Kubernetes production.

### 22.1. Build và test

1. Pull request chạy trên runner ephemeral không có production secret.
2. Workflow chỉ có quyền đọc source và dependency.
3. Dependency được pin và tải từ registry được phê duyệt.
4. Build tạo image digest, SBOM và provenance.
5. Test job không có quyền publish hoặc deploy.

### 22.2. Publish và sign

1. Protected release tag kích hoạt publisher workflow.
2. OIDC token được cấp với subject gắn repository, ref và release workflow.
3. Cloud/registry policy chỉ cho phép push vào repository invoice-api.
4. Signing service xác minh builder identity và provenance trước khi ký digest.
5. Audit lưu digest, signer identity và workflow run.

### 22.3. Promote và deploy

1. Release approver xác nhận digest và scan result.
2. Promotion job đưa cùng digest vào release channel.
3. Protected production environment yêu cầu approval.
4. Deployment job nhận OIDC token với audience và subject dành riêng cho production.
5. Deployment identity chỉ cập nhật Deployment trong namespace billing.
6. Admission policy xác minh signature và provenance trước khi Pod chạy.

### 22.4. Kiểm thử

- Pull request từ fork không nhận token publisher hoặc deployer.
- Dev workflow không thể assume production role.
- Publisher không thể xóa package hoặc ghi namespace khác.
- Signing service từ chối digest không có provenance hợp lệ.
- Deployment gate từ chối image không có signer được tin cậy.
- Deployment identity không thể sửa ClusterRole hoặc namespace khác.
- Token hết hạn không thể được sử dụng lại.
- Audit liên kết source commit, workflow run, digest, signer, approval và deployment.

Ví dụ này tách credential theo giai đoạn và gắn quyền triển khai với artifact đã được xác minh. Khi một job build hoặc dependency bị xâm phạm, attacker không tự động nhận được quyền publish, ký và deploy production.

## 23. Tự kiểm tra

1. Release credential gồm những loại danh tính và secret nào?
2. Vì sao cần tách read, publish, sign và deploy credential?
3. OIDC federation giảm rủi ro nào và vẫn cần kiểm soát gì?
4. Vì sao pull request từ fork không nên nhận production secret?
5. Runner persistent có thể làm lộ credential qua những đường nào?
6. Signing key nên được bảo vệ và sử dụng ra sao?
7. Vì sao approval cần gắn với artifact digest?
8. Khi credential bị lộ, vì sao cần kiểm tra cả trust policy có thể cấp credential mới?
9. Inventory cần ghi những thông tin nào mà không lưu raw secret?

Release credential là cầu nối quyền lực giữa source code, build system, registry, signing service và production. Thiết kế an toàn dùng identity riêng theo nhiệm vụ, credential ngắn hạn, OIDC trust có điều kiện chặt, runner cô lập, quyền tối thiểu và tách biệt publish, sign, promote, deploy. Khi credential được kiểm kê, audit và có quy trình rotation/revocation, tổ chức có thể hạn chế khả năng một workflow hoặc runner bị xâm phạm biến thành đường phát hành mã độc vào production.
