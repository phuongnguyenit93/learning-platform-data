# Vẽ luồng dữ liệu, danh tính và ranh giới tin cậy của một pipeline mẫu

Một pipeline CI/CD an toàn cần thể hiện rõ dữ liệu đi từ đâu, đi qua thành phần nào, được xử lý bởi danh tính nào và vượt qua ranh giới tin cậy nào. Sơ đồ chỉ có các hộp “build”, “test” và “deploy” chưa đủ để đánh giá bảo mật: cùng một job có thể đọc source, lấy secret, tải dependency, tạo artifact và gọi API production bằng nhiều quyền khác nhau. Khi không nhìn thấy các luồng này, đội kỹ thuật khó xác định nơi credential có thể bị lộ, nơi dữ liệu không tin cậy được xử lý, hoặc nơi một artifact chưa được kiểm chứng có thể đi vào môi trường quan trọng.

Bài thực hành này sử dụng một dịch vụ giả lập tên `payments-api`. Người học sẽ dựng mô hình pipeline từ sự kiện SCM đến build, scan, ký artifact, promotion và deployment; lập bản đồ actor/workload identity; đánh dấu các trust boundary; rồi kiểm tra xem dữ liệu, quyền và bằng chứng có đi qua từng ranh giới theo đúng chính sách hay không. Kết quả là một bộ sơ đồ và bảng kiểm có thể dùng trong design review hoặc threat modeling của `DEVSECOPS_PIPELINE_SECURITY`.

## 1. Mục tiêu thực hành

Sau bài tập, người học có thể:

- Vẽ luồng điều khiển và luồng dữ liệu riêng biệt của một pipeline CI/CD.
- Xác định actor, service account, workload identity và effective principal tại từng bước.
- Đánh dấu trust boundary giữa SCM, CI control plane, runner, registry, scanner, signing service và môi trường triển khai.
- Phân biệt source code, workflow definition, dependency, secret, artifact, report và deployment configuration.
- Phân tích quyền đọc/ghi/gọi API của từng job theo nguyên tắc least privilege.
- Chỉ ra điểm dữ liệu không tin cậy có thể tác động tới bước có quyền cao hơn.
- Xác định bằng chứng cần có để chứng minh artifact được tạo, scan, ký và triển khai đúng.
- Đề xuất thay đổi để giảm quyền, cô lập thực thi và ngăn bypass security gate.

## 2. Bối cảnh hệ thống mẫu

Nhóm phát triển duy trì `payments-api`, một dịch vụ đóng gói thành container image. Source code nằm trong SCM. Mỗi pull request (PR) chạy kiểm tra tự động; khi thay đổi được merge vào protected branch, pipeline tạo image, chạy scan, phát hành provenance, ký artifact và triển khai lên staging. Sau khi được phê duyệt, cùng artifact digest được promotion sang production.

Các thành phần giả định:

| Thành phần | Vai trò | Dữ liệu chính |
|---|---|---|
| SCM | Lưu repository, PR, branch protection và workflow definition | Source, commit, review, trigger event |
| CI control plane | Nhận event, lập lịch job và lưu trạng thái pipeline | Run/job metadata, permission grant, approval |
| Ephemeral runner | Thực thi job trong môi trường tạm thời | Checkout source, toolchain, workspace, log |
| Dependency registry | Cung cấp package/module/image đầu vào | Dependency, version, digest, registry metadata |
| Secret broker | Cấp credential ngắn hạn hoặc secret reference | OIDC exchange, token, secret lease |
| Build service | Tạo container image từ source và dependency | Build context, image layers, build metadata |
| Artifact registry | Lưu image và package phát hành | Image digest, tag, manifest |
| Scanner service | Đánh giá source, dependency và image | Scan request, report, finding, coverage |
| Policy gate | Đánh giá bằng chứng theo policy | Report reference, policy decision |
| Signing/provenance service | Phát hành chữ ký và attestation | Artifact digest, builder identity, provenance |
| Deployment controller | Promotion và triển khai vào cluster | Release bundle, manifest, target environment |
| Runtime platform | Chạy workload và cung cấp trạng thái sau triển khai | Pod/image digest, resource state, telemetry |

Các thành phần là giả định phục vụ bài tập. Khi áp dụng vào hệ thống thật, thay chúng bằng service và trust domain đang sử dụng; không suy luận rằng mọi tổ chức đều có một service riêng cho từng vai trò.

## 3. Phạm vi và giả định bảo mật

Để bài tập có ranh giới rõ, dùng các giả định sau:

1. PR có thể đến từ contributor bên ngoài tổ chức hoặc fork không tin cậy.
2. Nội dung source, script build, test, dependency manifest và workflow thay đổi trong PR được xem là dữ liệu không tin cậy cho tới khi được review/merge theo policy.
3. Runner của PR không được truy cập production secret hoặc credential ghi vào registry phát hành.
4. Protected branch chỉ được cập nhật qua review và branch protection.
5. Release pipeline tạo artifact bất biến theo digest; tag chỉ là nhãn dễ đọc.
6. Scanner report và policy decision phải gắn với đúng source revision hoặc artifact digest.
7. Signing service chỉ ký artifact sau khi xác minh builder identity và gate decision.
8. Production deployment chỉ nhận artifact đã được promotion và xác minh digest/provenance.
9. Quyền của người dùng, CI job và deployment controller là các danh tính khác nhau.

Nếu một giả định không đúng trong hệ thống thực tế, ghi rõ sự khác biệt và tác động. Không sửa sơ đồ để che một luồng quyền đang tồn tại.

## 4. Bài toán cần hoàn thành

Hãy tạo một mô hình có thể trả lời được các câu hỏi sau:

- Ai hoặc điều gì đã kích hoạt pipeline?
- Source revision và workflow revision nào được thực thi?
- Job nào có thể chạy code do PR cung cấp?
- Job nào được phép đọc dependency registry hoặc secret broker?
- Credential nào được cấp, cho principal nào và có thời hạn bao lâu?
- Artifact nào được tạo từ commit nào, bởi builder nào?
- Report nào đã đánh giá chính digest đó?
- Ai hoặc service nào phát hành policy decision và chữ ký?
- Deployment controller đã triển khai digest nào vào môi trường nào?
- Khi một ranh giới bị vượt qua, kiểm soát nào xác minh dữ liệu và danh tính?

Không chỉ vẽ đường đi của job. Mỗi mũi tên cần có loại dữ liệu, producer, consumer, giao thức/kênh, identity, quyền cần thiết và bằng chứng được ghi nhận.

## 5. Chuẩn bị inventory trước khi vẽ

Lập danh sách tài sản và chủ sở hữu. Nếu thiếu thông tin, đánh dấu `UNKNOWN` và ghi câu hỏi cần xác minh; không tự điền giá trị giả như thể đó là cấu hình đang chạy.

| ID | Tài sản | Owner | Mức quan trọng | Câu hỏi cần xác minh |
|---|---|---|---|---|
| A1 | Repository `payments-api` | Application team | Cao | Ai được merge và sửa workflow? |
| A2 | Workflow definition | Platform/application team | Cao | Revision nào được thực thi? Có thể gọi workflow tái sử dụng nào? |
| A3 | CI control plane | Platform team | Rất cao | Ai có quyền sửa runner pool và permission policy? |
| A4 | Runner pool | Platform team | Cao | Runner có ephemeral không? Có chia sẻ workspace/cache không? |
| A5 | Dependency registry | Platform/supply-chain team | Cao | Có phân biệt read và publish credential không? |
| A6 | Secret broker | Security/platform team | Rất cao | Điều kiện cấp token dựa trên issuer, audience, subject nào? |
| A7 | Artifact registry | Release/platform team | Rất cao | Ai được push, retag, delete hoặc promote? |
| A8 | Scanner/report store | Product security team | Cao | Report có target digest và producer identity không? |
| A9 | Signing/provenance service | Security/release team | Rất cao | Điều kiện nào cho phép ký? |
| A10 | Deployment controller | Platform/SRE team | Rất cao | Controller xác minh digest và approval ở đâu? |
| A11 | Production cluster | SRE/service owner | Rất cao | Workload identity và admission policy là gì? |
| A12 | Audit/evidence store | Security/platform team | Cao | Log có immutable retention và access audit không? |

Mức quan trọng trong bảng là giả định của bài tập. Hãy thay đổi theo phân loại dữ liệu, tác động kinh doanh và kiến trúc thực tế.

## 6. Phân biệt luồng điều khiển và luồng dữ liệu

Luồng điều khiển mô tả ai ra lệnh hoặc quyết định bước tiếp theo. Luồng dữ liệu mô tả nội dung nào được truyền hoặc lưu. Hai loại này thường đi qua cùng hệ thống nhưng có mục đích và quyền khác nhau.

Ví dụ:

- SCM gửi webhook trigger tới CI control plane: luồng điều khiển kèm metadata event.
- CI control plane cấp job cho runner: luồng điều khiển kèm job specification và permission context.
- Runner checkout source: luồng dữ liệu chứa source snapshot.
- Runner yêu cầu OIDC token: luồng xác thực/định danh.
- Secret broker trả credential ngắn hạn: luồng dữ liệu nhạy cảm.
- Builder đẩy image digest lên registry: luồng artifact.
- Scanner gửi report về evidence store: luồng bằng chứng.
- Policy gate phát quyết định: luồng điều khiển có evidence reference.
- Deployment controller kéo image digest: luồng artifact vào runtime.

Trên sơ đồ, dùng nét/kiểu mũi tên khác nhau hoặc nhãn rõ ràng. Không gộp “CI gọi registry” thành một mũi tên duy nhất nếu có cả pull dependency, push artifact và promotion; mỗi hành động có principal và quyền khác nhau.

## 7. Vẽ sơ đồ luồng tổng thể

Bắt đầu bằng sơ đồ mức cao dưới đây. Sau đó bổ sung ID luồng, trust boundary và các điểm kiểm soát.

```mermaid
flowchart LR
    U[Developer or external contributor] -->|PR and source change| SCM[SCM repository]
    SCM -->|Signed event and revision metadata| CI[CI control plane]
    CI -->|Untrusted PR job assignment| PRR[Ephemeral PR runner]
    PRR -->|Checkout source and read dependencies| SRC[Source and dependency inputs]
    SRC --> PRTEST[Lint and test]
    SCM -->|Protected branch merge event| CI
    CI -->|Protected release job| RR[Ephemeral release runner]
    RR -->|Read-only dependency access| DEP[Dependency registry]
    RR -->|Build request and materials| BUILD[Isolated builder]
    BUILD -->|Image digest| REG[Artifact registry]
    REG -->|Digest-pinned target| SCAN[Scanner service]
    SCAN -->|Report and coverage evidence| EV[Evidence store]
    EV --> GATE[Policy gate]
    GATE -->|Approved digest decision| SIGN[Signing and provenance]
    SIGN -->|Signed artifact reference| REG
    REG -->|Verified digest| STAGE[Staging deployment]
    STAGE -->|Approval and promotion| PROD[Production deployment]
    PROD --> RUNTIME[Runtime platform]
```

Sơ đồ chỉ là điểm khởi đầu. Trong bản của nhóm, phải thể hiện rõ đường PR không tin cậy và đường release được bảo vệ; không cho PR runner có mũi tên tới signing service hoặc production secret broker.

## 8. Gắn ID cho từng luồng dữ liệu

Đặt ID ổn định cho các luồng để bảng phân tích và sơ đồ tham chiếu thống nhất.

| Flow ID | Nguồn → đích | Dữ liệu | Mục đích |
|---|---|---|---|
| F01 | SCM → CI control plane | Event ID, repo ID, PR/commit/ref, actor | Kích hoạt workflow |
| F02 | CI control plane → runner | Job spec, workflow revision, permission context | Lập lịch thực thi |
| F03 | SCM → runner | Source snapshot, submodule references | Checkout code |
| F04 | Runner → dependency registry | Package request, dependency coordinates | Tải dependency |
| F05 | Runner → secret broker | OIDC assertion hoặc workload token request | Xin credential theo scope |
| F06 | Secret broker → runner/job | Credential ngắn hạn hoặc secret reference | Truy cập dịch vụ cần thiết |
| F07 | Runner → builder | Build context, parameters, dependency digests | Tạo artifact |
| F08 | Builder → artifact registry | Image/package layers, digest, metadata | Lưu artifact candidate |
| F09 | Registry → scanner | Artifact digest và scan request | Quét đúng artifact |
| F10 | Scanner → evidence store | Report, coverage, tool identity, report digest | Lưu bằng chứng |
| F11 | Evidence store → policy gate | Report references và metadata đã xác minh | Đánh giá policy |
| F12 | Policy gate → signing service | Decision ID, digest, allowed action | Cho phép ký |
| F13 | Signing service → registry/evidence store | Signature, provenance/attestation | Gắn bằng chứng nguồn gốc |
| F14 | Registry → deployment controller | Digest và release manifest | Lấy artifact để triển khai |
| F15 | Approval service → deployment controller | Approval/change reference | Cho phép production action |
| F16 | Deployment controller → runtime | Image digest, manifest/config | Thay đổi workload |
| F17 | Runtime/control plane → evidence store | Deployment ID, resolved digest, rollout result | Ghi bằng chứng triển khai |

Nếu có luồng khác như cache restore, submodule fetch, reusable workflow, action download, artifact upload, log forwarding hoặc deployment rollback, thêm flow ID riêng.

## 9. Đánh dấu trust boundary

Trust boundary là nơi dữ liệu hoặc quyền đi từ một miền kiểm soát sang miền khác. Đánh dấu boundary tại thay đổi về owner, principal, mức tin cậy của input, quyền truy cập hoặc enforcement point.

| Boundary | Hai phía | Rủi ro chính | Kiểm soát cần thể hiện |
|---|---|---|---|
| TB1 | Contributor ↔ SCM | Source/PR có nội dung độc hại | Authentication, review, branch protection, signed event |
| TB2 | SCM ↔ CI control plane | Event giả, workflow revision sai | Webhook validation, repo identity, immutable revision |
| TB3 | CI control plane ↔ runner | Job spec hoặc permission bị lạm dụng | Runner attestation, ephemeral assignment, job-scoped token |
| TB4 | Untrusted PR job ↔ protected release domain | Code PR chiếm quyền release | Runner pool separation, no privileged secrets, no shared writable state |
| TB5 | Runner/builder ↔ dependency/artifact registry | Dependency tampering hoặc artifact overwrite | Read/push scope, digest pinning, registry audit |
| TB6 | Scanner ↔ evidence/policy services | Report giả, thiếu hoặc sai target | Producer identity, schema, digest, target validation |
| TB7 | Gate/signing ↔ release registry | Ký hoặc phát hành artifact chưa được duyệt | Decision-bound signing, key isolation, immutable digest |
| TB8 | Release domain ↔ production environment | Deploy nhầm artifact hoặc vượt approval | Environment identity, approval, digest verification, audit |

Một boundary có thể gồm nhiều control. Đừng chỉ vẽ đường viền quanh “cloud” hoặc “network”; phải ghi lý do trust thay đổi và ai có quyền cho phép crossing.

## 10. Phân loại dữ liệu theo mức tin cậy

Phân loại nội dung để biết bước downstream có thể tin và sử dụng nó đến mức nào.

| Dữ liệu | Mức tin cậy ban đầu | Điều kiện nâng mức tin cậy |
|---|---|---|
| PR source và build script | Không tin cậy | Review/merge theo policy; build trong runner cách ly |
| Workflow từ PR | Không tin cậy | Workflow revision protected được phê duyệt |
| Dependency metadata | Chưa xác minh | Lockfile, source allowlist, digest/signature/provenance validation |
| Build output | Candidate | Builder identity, isolated build, digest và provenance |
| Scan report | Chưa xác minh | Scanner producer, schema, target digest, coverage và integrity validation |
| Policy decision | Chưa xác minh | Gate service identity, policy revision, action/digest scope |
| Signature/attestation | Chưa xác minh | Trust root, signer identity, subject digest và policy verification |
| Deployment manifest | Candidate | Review, policy validation và digest pinning |
| Runtime observation | Dữ liệu từ control plane | Authenticated source, resource identity và timestamp |

Không biến mọi output của job thành “trusted” chỉ vì CI platform đã lưu nó. Nguồn gốc, producer identity và nội dung phải được xác minh.

## 11. Lập bản đồ actor và workload identity

Danh tính người dùng và danh tính workload cần được tách. Người tạo PR không phải principal mà runner dùng để gọi registry; service account của scanner không phải identity ký artifact.

| Identity ID | Principal | Dùng ở đâu | Quyền tối thiểu giả định |
|---|---|---|---|
| I01 | Developer | Tạo PR, review, merge theo vai trò | Quyền SCM theo repository/team |
| I02 | External contributor | Gửi PR/fork | Không có quyền release hoặc đọc secret nội bộ |
| I03 | SCM webhook identity | Gửi event đã xác thực | Chỉ trigger event cho repo được cấu hình |
| I04 | CI control-plane identity | Lập lịch và quản lý run | Tạo job, cấp permission theo workflow policy |
| I05 | PR runner workload identity | Chạy PR code | Checkout/read dependency public hoặc scope cho phép; không có publish/deploy |
| I06 | Release runner workload identity | Build từ protected revision | Read dependency; gửi build request; không giữ signing key |
| I07 | Builder identity | Tạo image/package | Đọc build input, ghi artifact candidate theo run |
| I08 | Scanner identity | Đọc artifact/source cần scan | Read target và publish report vào evidence namespace riêng |
| I09 | Policy evaluator identity | Đọc report/policy | Phát gate decision; không sửa artifact |
| I10 | Signing identity | Ký digest được phê duyệt | Sign subject cụ thể sau khi kiểm tra gate |
| I11 | Promotion identity | Promote artifact giữa channel | Promote digest đã ký; không rebuild |
| I12 | Deployment controller identity | Thay đổi workload | Deploy vào environment được ủy quyền |
| I13 | Runtime workload identity | Truy cập runtime dependency | Quyền ứng dụng trong runtime; không dùng CI credential |

Nếu một hệ thống hiện dùng chung một service account cho nhiều vai trò, ghi rõ các operation và quyền hợp nhất. Đó là một finding của design review cần đánh giá, không phải lý do để gộp các identity trong sơ đồ.

## 12. Bảng quyền theo job

Liệt kê quyền đọc, ghi, gọi API và sử dụng secret. Dùng `-` khi không cần quyền; dùng `UNKNOWN` khi chưa xác minh.

| Job | Source | Dependency registry | Secret broker | Artifact registry | Scanner/evidence | Signing | Production |
|---|---|---|---|---|---|---|---|
| PR validation | Read PR snapshot | Read allowlisted dependencies | Không | Không | Submit scan nếu policy yêu cầu | Không | Không |
| Protected build | Read protected commit | Read pinned dependencies | Token read-only nếu cần | Write candidate namespace | Không tự phát gate | Không | Không |
| Image scan | Không cần source nếu scan image | Không | Không | Read digest cụ thể | Write report riêng | Không | Không |
| Policy evaluation | Không | Không | Không | Read metadata/digest | Read report, write decision | Không | Không |
| Signing | Không | Không | Không lấy secret thủ công | Read subject digest, attach signature | Read gate decision | Sign đúng digest | Không |
| Promotion | Không | Không | Không | Promote digest | Read verification evidence | Verify signature | Không |
| Production deploy | Không | Không | Runtime/deploy credential theo scope | Read promoted digest | Verify gate/provenance | Verify signature | Deploy được phê duyệt |

Đây là ma trận mục tiêu. Nếu một job có quyền rộng hơn, ghi principal, resource, action, thời hạn và lý do; sau đó xác định có thể thu hẹp bằng token job-scoped hoặc service tách biệt không.

## 13. Phân tích luồng PR không tin cậy

PR có thể thay đổi source, test, build script, package manifest và đôi khi workflow. Một test step có thể chạy lệnh do PR kiểm soát. Vì vậy, PR runner phải được xem là môi trường có thể bị chiếm quyền trong thời gian job.

Kiểm tra các điểm sau:

- PR runner có nhận secret repository/org không?
- PR runner có token ghi vào repository hoặc registry không?
- PR job có thể yêu cầu OIDC token với audience/subject của release không?
- Runner có dùng chung host, workspace, Docker socket hoặc cache với release job không?
- PR có thể thay workflow để thêm step upload dữ liệu hoặc đổi output path không?
- Job có thể truy cập metadata service, cloud identity endpoint hoặc internal network không?
- Artifact từ PR có bị downstream protected job thực thi hoặc dùng như release input không?

Mô hình mục tiêu: PR job chạy trong runner ephemeral, không có privileged secret, không dùng chung writable cache với release, không có route tới production control plane và chỉ phát kết quả/artefact được phân loại là untrusted candidate.

## 14. Phân tích workflow definition như một đầu vào bảo mật

Workflow là code có thể điều khiển runner, permission, action/plugin, secret access và artifact publication. Không chỉ source application mới là đầu vào cần review.

Trong inventory workflow, ghi:

- Repository/path và commit revision của workflow.
- Trigger types và branch/tag/PR filters.
- Reusable workflow hoặc external action được tham chiếu.
- Permission mặc định và permission từng job.
- Secret/context được expose cho step nào.
- Runner label/pool và isolation level.
- Conditional expression có thể skip gate hay không.
- Artifact/cache read/write path.
- Environment approval và deployment protection rule.

Workflow release nên lấy từ protected revision đã được review. Pin action/dependency theo version hoặc digest được quản lý; tránh để PR code thay đổi policy hoặc workflow đặc quyền trong cùng run có quyền production.

## 15. Theo dõi dependency và cache như luồng dữ liệu

Dependency có thể đến từ public registry, private registry, git URL, submodule, action marketplace hoặc build plugin. Cache có thể chứa package đã tải, compiler output và đôi khi credential/config không mong muốn.

Với từng nguồn dependency, ghi:

- Source registry/host và owner.
- Package/module/action name, version và digest.
- Lockfile hoặc manifest revision.
- Authentication method và principal.
- Quyền read/write của job.
- Cache key, namespace, trust scope và retention.
- Cơ chế xác minh checksum/signature/provenance.

Không dùng cache ghi bởi PR untrusted trong release build nếu không có validation và namespace separation. Không cache home directory hoặc auth config chỉ vì nó giúp build nhanh hơn.

## 16. Mô hình secret và credential lifecycle

Vẽ secret broker như một trust service riêng. Ghi rõ ai xin credential, điều kiện cấp, audience, scope, TTL, cách sử dụng và nơi credential có thể xuất hiện.

Ví dụ luồng mong muốn:

1. Release runner nhận workload identity token từ CI control plane.
2. Token được phát hành với issuer, audience và subject gắn với repo/workflow/job protected.
3. Secret broker xác minh claims và policy.
4. Broker cấp credential ngắn hạn, chỉ đọc dependency registry hoặc chỉ ghi candidate artifact theo nhu cầu.
5. Job dùng credential qua cơ chế không ghi vào command line/log.
6. Credential hết hạn hoặc bị revoke sau job.

Không ghi token value vào sơ đồ hoặc tài liệu. Ghi secret reference, credential class, scope và TTL. PR runner không được lấy credential phát hành chỉ bằng cách thay workflow input hoặc tự khai branch name.

## 17. Phân biệt build identity và signing identity

Builder tạo artifact; signer chứng nhận digest. Nếu cùng một job có thể tùy ý build code và đọc signing key, việc ký có thể bị lạm dụng bởi source độc hại.

Thiết kế mục tiêu:

- Builder identity chỉ có quyền tạo candidate artifact và ghi provenance input/output.
- Signing service giữ key trong KMS/HSM hoặc signing boundary riêng.
- Signing service xác minh source/workflow/builder identity và gate decision.
- Request ký phải chứa digest cụ thể, không phải tag mutable.
- Signer không thực thi script do repository cung cấp.
- Signature và attestation được lưu với subject digest, issuer và signer identity.

Nếu dùng keyless signing/OIDC, vẫn phải kiểm tra issuer, subject, audience, workflow identity và trust policy. Keyless không có nghĩa là không cần kiểm soát identity.

## 18. Xác minh report và policy gate

Scanner report phải gắn với target được phát hành. Với container image, target thường là image digest; với source scan, là commit SHA; với IaC, là plan/snapshot digest.

Policy gate cần kiểm tra:

- Producer/scanner identity và tool version.
- Report schema, content digest và completion status.
- Target digest/commit khớp request.
- Coverage và freshness đáp ứng policy.
- Findings được đánh giá bằng policy revision hiện hành.
- Exception nếu có đúng owner, scope, expiry và approval.
- Gate decision được phát hành bởi identity riêng và có ID/audit.

Nếu report thiếu, scanner lỗi hoặc target mismatch, decision là `UNKNOWN`/`HOLD`; không suy ra pass từ finding count bằng 0. Gate decision cần bị ràng buộc với artifact digest và action cụ thể như `sign`, `promote` hoặc `deploy`.

## 19. Xác minh artifact và promotion

Artifact registry là trust boundary quan trọng vì nó lưu input được runtime triển khai. Tách namespace candidate, staging và production nếu kiến trúc cần, đồng thời hạn chế quyền mutation.

Kiểm tra:

- Builder chỉ ghi candidate artifact theo run/job scope.
- Tag không được xem là định danh bất biến.
- Digest được tính từ nội dung và ghi trong manifest.
- Signature/provenance subject khớp digest.
- Promotion giữ nguyên digest nếu chỉ chuyển registry/channel.
- Nếu transform làm digest đổi, tạo lineage và evidence mới.
- Deployment controller pull đúng digest đã được phê duyệt.
- Registry audit ghi push, pull, retag, delete và promotion.

Không rebuild ở bước promotion nếu yêu cầu là đưa cùng artifact đã test/scan vào production. Nếu cần rebuild, đó là artifact mới và cần scan/provenance/gate tương ứng.

## 20. Mô hình approval và production deployment

Approval là một quyết định có danh tính và scope, không chỉ là một nút bấm không có audit. Xác định approver, change reference, artifact digest, environment và thời điểm.

Deployment controller cần xác minh:

- Gate decision còn hiệu lực và cho phép action/environment đó.
- Signature/provenance hợp lệ theo trust policy.
- Bundle manifest tham chiếu digest đã xác minh.
- Approver có quyền và không vi phạm separation of duties.
- Target cluster/account/namespace đúng.
- Deployment identity có quyền tối thiểu.
- Rollout/post-deploy checks được ghi lại.
- Runtime đã resolve đúng digest, không chỉ tag.

Không để application build job giữ quyền trực tiếp thay đổi production nếu có thể giao cho deployment controller chuyên biệt.

## 21. Phân tích trust boundary theo câu hỏi kiểm tra

Với mỗi boundary TB1–TB8, trả lời cùng một nhóm câu hỏi:

1. Dữ liệu nào đi qua boundary?
2. Dữ liệu đến từ principal/producer nào?
3. Consumer xác thực producer bằng cách nào?
4. Dữ liệu được validate, sanitize hoặc verify như thế nào?
5. Principal có quyền gì sau khi crossing?
6. Có thể replay, sửa, thay thế hoặc chuyển hướng dữ liệu không?
7. Bằng chứng/audit nào được tạo?
8. Nếu validation thất bại, hành động tiếp theo là gì?

Ghi rõ `UNKNOWN` nếu chưa có bằng chứng. Một boundary không có control được xác minh phải được đánh dấu là gap, không tô màu “trusted” theo kỳ vọng.

## 22. Ví dụ threat analysis cho từng boundary

| Boundary | Kịch bản | Tác động có thể có | Câu hỏi/kiểm soát cần xác minh |
|---|---|---|---|
| TB1 | Contributor gửi PR chứa script độc hại | Code chạy trong CI | Review policy, fork restrictions, no secrets |
| TB2 | Event giả hoặc ref bị diễn giải sai | Chạy workflow với source không mong muốn | Webhook signature, repo/ref/commit validation |
| TB3 | Job token có quyền rộng hoặc runner bị tái sử dụng | Lạm dụng quyền CI hoặc đọc dữ liệu job khác | Job-scoped token, ephemeral runner, cleanup |
| TB4 | PR runner truy cập cache/secret của release | Credential theft hoặc cache poisoning | Pool separation, cache namespace, egress control |
| TB5 | Dependency bị thay hoặc artifact bị retag | Build/deploy nội dung không được kiểm tra | Lock/digest pinning, registry ACL/audit |
| TB6 | Report giả hoặc report cũ được dùng | Gate pass sai | Producer identity, target digest, freshness, schema |
| TB7 | Signing service ký digest không được duyệt | Artifact giả mạo được tin cậy | Decision-bound signing, signer isolation |
| TB8 | Deployment dùng tag mutable hoặc sai environment | Release ngoài ý muốn | Approval scope, digest verification, controller audit |

Đây là threat prompts để điều tra, không khẳng định hệ thống mẫu đang tồn tại các lỗ hổng đó.

## 23. Thực hành 1: vẽ data flow diagram

**Nhiệm vụ:** Tạo sơ đồ có ít nhất các thành phần SCM, CI control plane, PR runner, release runner, dependency registry, secret broker, builder, artifact registry, scanner, evidence store, policy gate, signing service, deployment controller và runtime.

Yêu cầu:

- Vẽ riêng PR flow và protected release flow.
- Đặt trust boundary TB1–TB8.
- Gắn Flow ID F01 trở đi cho mọi luồng dữ liệu quan trọng.
- Ghi loại dữ liệu trên từng mũi tên.
- Dùng đường khác nhau cho control flow, data flow và identity/token flow.
- Thể hiện log/audit/evidence được phát sinh ở đâu.
- Thể hiện error path khi scanner, registry hoặc secret broker lỗi.

**Tiêu chí đạt:** Người review có thể lần theo source commit tới image digest, report, signature và deployment mà không phải đoán luồng bị ẩn.

## 24. Thực hành 2: lập identity map

**Nhiệm vụ:** Dùng identity I01–I13 hoặc ID tương đương để ghi principal cho từng operation.

Với mỗi job/service, điền:

- Issuer và loại identity: user, service account, workload identity hoặc runner identity.
- Subject/audience hoặc resource scope nếu dùng OIDC.
- Permission/action: read, write, sign, promote, deploy hoặc approve.
- Thời hạn credential và cơ chế revoke.
- Resource mà principal có thể truy cập.
- Nguồn authoritative để audit operation.

Đánh dấu mọi trường hợp một principal có thể vừa tạo artifact vừa ký nó, vừa chạy code untrusted vừa đọc secret, hoặc vừa yêu cầu vừa tự approve production.

## 25. Thực hành 3: lập bảng luồng dữ liệu chi tiết

Hoàn thành bảng sau cho tối thiểu 12 luồng. Mỗi dòng phải chỉ ra kiểm soát ở nguồn, trên đường truyền và tại đích.

| Flow ID | Data class | Producer identity | Consumer identity | Transport/storage | Validation | Audit evidence |
|---|---|---|---|---|---|---|
| F01 | Trigger metadata | SCM webhook | CI control plane | Signed webhook | Signature, repo/ref validation | Event ID, signature result |
| F03 | Source snapshot | SCM | PR/release runner | Checkout protocol | Commit/ref verification | Checkout commit, runner ID |
| F05 | Identity assertion | CI workload | Secret broker | OIDC exchange | Issuer/audience/subject | Token exchange audit |
| F08 | Artifact | Builder | Artifact registry | Registry API | Digest, producer identity | Push event, digest |
| F10 | Scan report | Scanner | Evidence store | Authenticated API/object upload | Schema, target, digest | Report ID, validation status |
| F12 | Gate decision | Policy evaluator | Signing service | Authenticated API | Decision scope and expiry | Decision ID, policy revision |
| F16 | Deployment spec | Deployment controller | Runtime API | Cluster control plane | Signature, digest, target | Deployment ID, resolved image |

Các dòng ví dụ chỉ là khởi tạo. Bổ sung cache, logs, approvals, provenance, promotion và rollback theo thiết kế đã chọn.

## 26. Thực hành 4: xác định các đường dữ liệu nhạy cảm

Đánh dấu mọi luồng có thể chứa:

- Secret value hoặc credential reference.
- Source snippet, diff hoặc private dependency metadata.
- Internal URL, hostname, IP, account ID hoặc cluster metadata.
- Build argument, environment variable hoặc command output.
- Scan finding và raw report.
- Signature, attestation và deployment manifest.

Với mỗi luồng, chỉ ra classification, redaction/minimization, encryption, access policy, retention và người được phép export. Không đưa giá trị secret thật vào sơ đồ; dùng placeholder và secret reference.

## 27. Thực hành 5: kiểm tra runner isolation

So sánh PR runner với release runner:

| Thuộc tính | PR runner | Release runner mục tiêu |
|---|---|---|
| Source | PR/fork snapshot | Protected commit |
| Workflow | Có thể chịu ảnh hưởng từ PR | Protected workflow revision |
| Lifetime | Ephemeral | Ephemeral hoặc môi trường build chuyên dụng |
| Secret | Không có privileged secret | Credential ngắn hạn, scope cụ thể |
| Registry | Read allowlisted input nếu cần | Read dependency, write candidate output theo scope |
| Network | Egress giới hạn | Egress allowlist theo build requirement |
| Workspace/cache | Isolated, không dùng chung writable state | Namespace riêng và cache có kiểm soát |
| Production access | Không | Không trực tiếp; deployment controller đảm nhiệm |

Hãy đánh dấu các khác biệt thực tế và giải thích mọi ngoại lệ. Kiểm tra Docker socket, host mount, metadata endpoint, privileged container, shared cache và runner registration token.

## 28. Thực hành 6: kiểm tra secret flow

Vẽ sequence cho một release job cần đọc private dependency registry:

1. CI control plane xác nhận workflow revision và job context.
2. Runner nhận workload identity theo job.
3. Runner xin OIDC assertion với audience phù hợp.
4. Secret broker kiểm tra issuer, subject, audience, repository, ref và environment.
5. Broker cấp token read-only có TTL ngắn.
6. Package manager dùng token qua credential helper hoặc stdin.
7. Log filter ngăn token xuất hiện trong stdout/trace.
8. Token hết hạn/revoke sau job; audit ghi principal và scope.

Trả lời: nếu attacker kiểm soát PR workflow, họ có thể yêu cầu cùng token không? Điều kiện nào ngăn việc đó? Có thể đổi `ref`, `environment` hoặc `audience` để mở rộng quyền không?

## 29. Thực hành 7: kiểm tra artifact lineage

Chọn một image giả định và lần theo:

`repository + commit + workflow revision → build run/job → dependency materials → builder identity → image digest → SBOM/scan report → policy decision → signature/provenance → promotion → deployment ID → runtime digest`.

Ở mỗi bước, ghi ID và digest. Nếu chỉ có tag hoặc tên file, đánh dấu là thiếu bằng chứng. Nếu promotion thay đổi nội dung, ghi transform input/output digest và yêu cầu evidence mới.

## 30. Thực hành 8: thử các tình huống tấn công giả lập

Không thực hiện tấn công vào hệ thống thật. Dùng sơ đồ, dữ liệu giả và policy test để kiểm tra các kịch bản:

**Kịch bản A — PR workflow xin secret phát hành:** xác định boundary nơi request bị chặn; kiểm tra OIDC subject/audience và secret broker policy.

**Kịch bản B — PR runner ghi cache mà release runner đọc:** xác định cache namespace và producer trust; đề xuất tách cache hoặc xác minh digest/source.

**Kịch bản C — Scanner job trả exit code 0 nhưng report thiếu:** xác định ai phát gate decision; kết quả phải là `HOLD`/`UNKNOWN`.

**Kịch bản D — Tag image bị di chuyển sau scan:** xác định deployment controller dùng tag hay digest; yêu cầu digest pinning và registry audit.

**Kịch bản E — Build job tự gọi signing key:** xác định quyền signing nằm ở đâu; chuyển signing sang service độc lập kiểm tra provenance và gate decision.

**Kịch bản F — Deployment dùng artifact khác digest đã phê duyệt:** xác định nơi so sánh digest và hành động khi mismatch; phải chặn rollout và phát audit event.

Với mỗi kịch bản, ghi precondition, entry point, dữ liệu/quyền bị lạm dụng, tác động, control prevent/detect và evidence chứng minh control hoạt động.

## 31. Bộ câu hỏi threat modeling

Áp dụng STRIDE hoặc mô hình threat modeling của tổ chức. Với từng thành phần, xem xét:

| Nhóm | Câu hỏi cho pipeline |
|---|---|
| Spoofing | Ai có thể giả actor, runner, scanner, builder hoặc deployment identity? |
| Tampering | Ai có thể sửa source, workflow, dependency, report, artifact tag hoặc manifest? |
| Repudiation | Có thể chứng minh ai trigger, approve, sign, promote và deploy không? |
| Information disclosure | Secret, source, path hoặc report có thể đi tới log/cache/notification nào? |
| Denial of service | Scanner, registry, runner pool hoặc evidence store có thể bị làm quá tải? |
| Elevation of privilege | PR code có thể lấy token/permission của release hoặc production không? |

Không cần ép mọi threat vào một nhãn nếu mô hình khác phù hợp hơn. Quan trọng là có thể truy nguyên từ threat đến control, owner và bằng chứng.

## 32. Bài nộp cần có

Một nhóm hoàn thành bài tập cần nộp các deliverable sau:

1. **Data flow diagram:** có thành phần, actor, luồng F01… và trust boundary TB1…
2. **Identity map:** actor/workload identity, issuer, audience/subject, scope và TTL.
3. **Permission matrix:** quyền read/write/sign/promote/deploy/approve theo job.
4. **Data classification map:** source, secret, dependency, report, artifact và deployment metadata.
5. **Threat register:** tối thiểu sáu kịch bản, impact, control, owner và residual risk.
6. **Evidence map:** event/report/digest/decision/signature/deployment record cần lưu.
7. **Remediation plan:** ưu tiên, owner, due date và tiêu chí hoàn thành.

Mỗi deliverable cần ghi assumptions và unknowns. Một sơ đồ đẹp nhưng không chỉ ra quyền và bằng chứng không được xem là hoàn thành.

## 33. Tiêu chí chấm điểm

| Tiêu chí | Trọng số | Đạt khi |
|---|---:|---|
| Thành phần và luồng dữ liệu | 20% | Đường đi từ SCM tới runtime đầy đủ, phân biệt control/data/identity flow |
| Trust boundary | 20% | Boundary có lý do, threat và validation control cụ thể |
| Identity và quyền | 20% | Mỗi job/service có principal và scope; PR/release tách biệt |
| Artifact lineage/evidence | 20% | Digest, report, gate, signature và deployment được nối chính xác |
| Threat analysis/remediation | 15% | Có kịch bản, tác động, control, owner và residual risk |
| Tính rõ ràng và khả năng kiểm toán | 5% | Sơ đồ/bảng có ID nhất quán, unknowns và nguồn evidence |

Không cho điểm tối đa nếu PR runner có privileged secret, signing key nằm trong job chạy source untrusted, hoặc production deployment không xác minh artifact digest.

## 34. Mẫu threat register

Sử dụng bảng sau để ghi kết quả phân tích:

| Threat ID | Boundary/asset | Scenario | Impact | Preventive control | Detective evidence | Owner | Residual risk |
|---|---|---|---|---|---|---|---|
| T01 | TB4 / secret broker | PR job xin credential release | Credential compromise | OIDC subject/audience restriction, no PR secret | Token exchange deny audit | Platform security | Ghi sau review |
| T02 | TB5 / dependency cache | PR cache poisoning release build | Build integrity | Cache namespace separation, digest validation | Cache producer/read audit | Build platform | Ghi sau review |
| T03 | TB6 / scanner | Missing report treated as clean | Unsafe artifact release | Independent evidence validator, fail closed | Gate decision and missing report event | Product security | Ghi sau review |
| T04 | TB7 / signing | Builder signs arbitrary digest | Forged trusted artifact | Isolated signer, gate-bound request | Signing audit and attestation | Release security | Ghi sau review |
| T05 | TB8 / deployment | Mutable tag resolves to unexpected image | Wrong code in production | Digest pinning and admission verification | Runtime resolved digest | SRE | Ghi sau review |

Thêm threat cụ thể của hệ thống. Không để “Ghi sau review” trong bản nộp cuối; mỗi residual risk cần owner và kế hoạch xử lý hoặc chấp nhận có thẩm quyền.

## 35. Mẫu evidence map

| Giai đoạn | Evidence | Nguồn authoritative | Khóa liên kết | Kiểm tra |
|---|---|---|---|---|
| Trigger | Event ID, actor, repo/ref | SCM/CI control plane | Event ID, run ID | Signature, repo/ref validation |
| Checkout | Commit thực tế, workflow revision | CI checkout/control plane | Run/job ID | Commit/ref match |
| Build | Builder identity, materials, output digest | Builder/provenance service | Run/job/attempt, digest | Provenance validation |
| Scan | Report, tool version, coverage, target | Scanner/evidence store | Report ID, target digest | Schema/integrity/target |
| Gate | Decision, policy revision, exception | Policy service | Decision ID, digest, action | Scope/expiry/issuer |
| Sign | Signature/attestation | Signing service | Subject digest | Trust root, signer identity |
| Promote | Source/destination, digest, actor | Registry audit | Promotion ID, digest | Digest preserved |
| Deploy | Approval, deployment ID, resolved digest | Deployment control plane | Bundle/digest, environment | Approval and runtime match |

Nếu một evidence source chỉ là log do job tự in ra, đánh dấu nguồn đó là supporting evidence chứ không phải authoritative decision.

## 36. Mẫu remediation plan

| Priority | Gap | Thay đổi | Owner | Completion evidence |
|---|---|---|---|---|
| P0 | PR runner có thể đọc release secret | Tách runner pool và sửa OIDC trust policy | Platform security | Negative test chứng minh PR subject bị deny |
| P0 | Release deploy bằng mutable tag | Pin digest trong release manifest và admission check | Release engineering | Runtime digest khớp approved digest |
| P1 | Scanner report không gắn target digest | Bổ sung report schema/validator | Product security | Mismatch test bị gate chặn |
| P1 | Build job giữ quyền signing | Tách signing service và decision-bound request | Security engineering | Build principal không thể sign trực tiếp |
| P2 | Cache dùng chung giữa PR và release | Tách namespace và kiểm soát producer | Build platform | Poisoned cache test không ảnh hưởng release |

Ưu tiên dựa trên khả năng chuyển từ input không tin cậy sang quyền cao và tác động production. Điều chỉnh owner/due date theo tổ chức thực tế.

## 37. Ví dụ cấu hình permission tối thiểu

Đoạn YAML dưới đây là mô hình trung lập để thảo luận, không phải cấu hình chạy trực tiếp trên CI vendor cụ thể:

```yaml
workflow:
  default_permissions:
    repository_contents: read
    packages: none
    deployments: none
    id_token: none

  jobs:
    pull_request_validation:
      runner_pool: untrusted-ephemeral
      permissions:
        repository_contents: read
        packages: read_public_or_allowlisted
        id_token: none
        deployments: none

    protected_build:
      runner_pool: protected-ephemeral
      source_ref: protected_commit_only
      permissions:
        repository_contents: read
        packages: read
        artifact_candidate: write_scoped_to_run
        id_token: request_scoped_identity
        deployments: none

    release_signing:
      runner_pool: isolated_release
      permissions:
        artifact_digest: read_specific_subject
        gate_decision: read_specific_decision
        signing_request: submit_approved_digest_only
        repository_contents: none
        deployments: none

    production_deploy:
      actor: deployment_controller
      permissions:
        artifact_digest: read_promoted_subject
        environment: deploy_after_approval
        signing_evidence: verify
```

Tên field và permission chỉ để minh họa. Hệ thống thật cần ánh xạ tới permission model thực tế, xác định default deny, inheritance, token audience, runner labels và cách enforcement. Không copy cấu hình này vào production mà chưa review.

## 38. Ví dụ quyết định gate gắn với digest

Một gate decision cần ràng buộc với subject và hành động:

```json
{
  "decision_id": "gate-2026-0042",
  "subject": {
    "artifact_digest": "sha256:<image-digest>"
  },
  "evidence": {
    "report_ids": ["sast-42", "sca-42", "image-scan-42"],
    "provenance_ref": "attestation://build-42"
  },
  "policy": {
    "id": "production-release",
    "revision": "v7"
  },
  "allowed_actions": ["sign", "promote-to-staging"],
  "decision": "PASS",
  "issued_by": "policy-evaluator",
  "expires_at": "<policy-defined-expiry>"
}
```

Đây là record mẫu. Không dùng decision `PASS` cho mọi environment/action nếu policy chỉ phê duyệt staging. Production có thể cần approval riêng và policy check bổ sung. Nếu digest thay đổi, decision này không còn áp dụng.

## 39. Các lỗi thường gặp khi vẽ pipeline

- **Chỉ vẽ job mà không vẽ principal:** không biết ai đang dùng quyền nào.
- **Gộp PR và release runner:** bỏ qua khác biệt trust level của source.
- **Vẽ secret như một file cấu hình bình thường:** không thể hiện issuer, scope, TTL và nơi credential xuất hiện.
- **Dùng tag thay digest:** không chứng minh artifact được scan chính là artifact được deploy.
- **Coi report rỗng là sạch:** bỏ qua execution failure, coverage và target mismatch.
- **Gộp builder và signer:** một job có thể tự tạo và tự chứng nhận output.
- **Bỏ qua cache, reusable workflow và action:** che các nguồn code/dependency khác.
- **Không vẽ log/evidence flow:** không thể điều tra ai đã làm gì và bằng chứng ở đâu.
- **Không mô hình hóa error/override path:** fail-open có thể ẩn trong điều kiện workflow.
- **Đánh dấu boundary mà không có validation:** sơ đồ thể hiện kỳ vọng chứ không thể hiện control thực.

## 40. Cách review chéo giữa các nhóm

Tổ chức một buổi review ngắn với đại diện application, platform, security và SRE. Mỗi nhóm kiểm tra một góc nhìn:

- Application team: source, workflow, build input và ownership.
- Platform team: runner, CI control plane, cache, registry và workload identity.
- Security team: secret, scanner, policy gate, signer và evidence.
- SRE/release team: promotion, approval, deployment controller và runtime.

Yêu cầu mỗi reviewer chỉ ra ít nhất một luồng họ sở hữu, một boundary họ kiểm soát, một permission họ cấp và một evidence source họ có thể cung cấp. Mọi bất đồng về ownership hoặc semantics được ghi thành action item.

## 41. Checklist hoàn tất bài thực hành

Trước khi kết thúc, xác nhận:

- [ ] Sơ đồ có SCM, CI control plane, runner, dependency, secret, builder, registry, scanner, gate, signer và deployment.
- [ ] PR/untrusted flow được tách khỏi protected release flow.
- [ ] Luồng điều khiển, dữ liệu và identity/token được phân biệt.
- [ ] Mỗi luồng quan trọng có Flow ID, producer, consumer và data class.
- [ ] Trust boundary có ID, lý do và validation control.
- [ ] Mỗi job/service có identity và permission scope.
- [ ] Secret flow có issuer, audience/subject, TTL, usage và revoke lifecycle.
- [ ] Cache và dependency có source, version/digest và trust scope.
- [ ] Artifact lineage nối source commit tới deployment digest.
- [ ] Scan report và gate decision gắn với đúng target/action.
- [ ] Signing identity được tách khỏi build code untrusted.
- [ ] Production deployment xác minh approval, signature và digest.
- [ ] Threat register có owner và residual risk.
- [ ] Evidence map chỉ ra nguồn authoritative và audit record.
- [ ] Unknowns được ghi thành câu hỏi/action item, không tự giả định.

## 42. Nguyên tắc áp dụng

Vẽ pipeline từ event SCM tới runtime bằng các luồng dữ liệu có ID, đồng thời thể hiện luồng điều khiển và identity/token riêng. Đánh dấu trust boundary ở nơi thay đổi owner, principal, mức tin cậy hoặc quyền; với mỗi boundary, ghi dữ liệu đi qua, producer, consumer, validation, permission và audit evidence. Tách PR runner khỏi protected release runner, tách builder khỏi signer, và cấp credential theo workload identity có audience, subject, scope và TTL cụ thể.

Theo dõi artifact bằng digest từ build qua scan, gate, signature, promotion và deployment. Security gate phải kiểm tra report hợp lệ và target chính xác; deployment controller phải xác minh digest thực tế. Khi chưa có bằng chứng về một luồng hoặc quyền, ghi `UNKNOWN` và giao owner xác minh. Bộ sơ đồ, identity map, permission matrix, threat register và evidence map là đầu ra để review kiến trúc, kiểm thử control và ưu tiên remediation cho pipeline CI/CD.
