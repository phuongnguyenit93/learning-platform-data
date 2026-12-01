# Xác minh kiểm soát mạng, nguồn artifact và danh tính triển khai

Một dịch vụ có thể có code đã review và pipeline build xanh nhưng vẫn chưa sẵn sàng production nếu workload có thể gọi mọi địa chỉ mạng, image được kéo từ registry không đáng tin cậy hoặc pipeline triển khai dùng credential quản trị dùng chung. Một lỗi ở bất kỳ lớp nào cũng có thể đưa mã độc vào production, làm lộ dữ liệu, cho phép di chuyển ngang giữa các workload hoặc khiến đội vận hành không thể xác định ai đã triển khai phiên bản đang chạy.

**Xác minh kiểm soát mạng, nguồn artifact và danh tính triển khai** là quá trình chứng minh ba điều kiện của đường phát hành và vận hành: kết nối mạng được giới hạn theo nhu cầu; artifact được xây dựng, lưu trữ và phân phối từ nguồn có thể xác minh; và mỗi hành động triển khai được thực hiện bởi danh tính có thẩm quyền, phạm vi quyền tối thiểu và audit đầy đủ.

Ba lớp này tạo thành một chuỗi tin cậy. Network control giới hạn workload và pipeline có thể kết nối đến đâu. Artifact provenance xác nhận phần mềm đến từ quy trình build nào, dựa trên source và dependency nào, có bị thay đổi hay không. Deployment identity xác định ai hoặc thành phần tự động nào được phép đưa artifact vào môi trường và thay đổi tài nguyên. Trong module DevOps Reliability Operations, đội cần kiểm tra các lớp này trước production, ghi bằng chứng và chuẩn bị runbook cho trường hợp xác minh thất bại. Operational Readiness Review (ORR) cần xác nhận rằng các kiểm soát hoạt động thực tế, không chỉ tồn tại trong tài liệu hoặc cấu hình.

## 1. Xác định chuỗi tin cậy từ source đến workload đang chạy

Một release thường đi qua nhiều ranh giới:

1. Developer thay đổi source code hoặc cấu hình.
2. Source được review và merge vào nhánh hoặc revision được phép.
3. CI runner lấy source và dependency để build.
4. Build tạo image, package, binary hoặc manifest.
5. Artifact được scan, ký và lưu vào registry/repository.
6. Release pipeline xác minh artifact và promotion approval.
7. Deployment identity truy cập cluster, platform hoặc cloud API.
8. Admission policy và runtime policy kiểm tra workload.
9. Workload chạy và gọi các dependency qua network.
10. Telemetry và audit ghi nhận phiên bản, danh tính và hành động.

Mỗi bước có thể tạo hoặc tiêu thụ bằng chứng. Nếu không liên kết các bước bằng revision, digest, build ID, provenance, signature và deployment record, tổ chức khó chứng minh image đang chạy thực sự được tạo từ source đã review.

### Các câu hỏi phải trả lời

| Lớp | Câu hỏi xác minh | Bằng chứng điển hình |
|---|---|---|
| Network | Workload được phép nhận kết nối từ đâu và gọi ra đâu? | Network policy, firewall rule, flow log, connectivity test |
| Artifact source | Artifact đến từ repository và builder nào? | Source revision, build record, provenance/attestation |
| Artifact integrity | Artifact có đúng nội dung đã được build và phê duyệt không? | Digest, signature verification, immutable registry record |
| Artifact security | Thành phần có dependency hoặc lỗ hổng ngoài policy không? | SBOM, vulnerability scan, exception approval |
| Deployment identity | Ai hoặc service account nào triển khai? | OIDC identity, workload identity, IAM/RBAC binding |
| Authorization | Identity đó có quyền đúng scope không? | Role/policy, denied-action test, access review |
| Runtime | Workload có chạy đúng artifact đã xác minh không? | Image digest, admission result, runtime inventory |
| Audit | Có thể truy vết ai triển khai phiên bản nào, lúc nào không? | Deployment event, actor, approval và change reference |

### Trust boundary

Trust boundary là ranh giới giữa các miền có mức tin cậy hoặc quyền kiểm soát khác nhau. Ví dụ:

- Developer workstation và source control.
- Source control và CI runner.
- CI runner và artifact registry.
- Artifact registry và production cluster.
- Production workload và external dependency.
- Human operator và cloud control plane.
- Application namespace và platform/system namespace.

Mỗi ranh giới cần xác định danh tính, giao thức, quyền, dữ liệu đi qua, cách xác minh và log cần lưu. Không nên xem mạng nội bộ, runner nội bộ hoặc registry cùng tổ chức là đáng tin cậy mặc định.

## 2. Xác minh kiểm soát mạng theo nguyên tắc least privilege

Network security cần giới hạn luồng kết nối theo nguồn, đích, port, protocol, identity và mục đích. Mục tiêu là giảm blast radius khi một workload bị xâm nhập và giữ cho các dependency thiết yếu vẫn truy cập được.

### Phân vùng mạng và trust zones

Có thể chia môi trường thành các vùng:

- **Public ingress:** điểm tiếp nhận traffic từ người dùng hoặc đối tác.
- **Application zone:** workload xử lý request nghiệp vụ.
- **Data zone:** database, cache, object storage và message broker.
- **Management zone:** API quản trị, bastion, deployment control plane.
- **Build zone:** CI runner, build cache và công cụ phát hành.
- **Observability zone:** collector, metrics, logs và tracing backend.
- **External services:** payment provider, identity provider hoặc SaaS.

Phân vùng không nhất thiết tương ứng với subnet riêng trong mọi nền tảng. Có thể dùng security group, firewall, Kubernetes NetworkPolicy, service mesh authorization, private endpoint hoặc cloud policy. Điều quan trọng là luồng được thực thi và có thể kiểm tra.

### Ingress control

Ingress là luồng kết nối đi vào service hoặc network zone. Cần xác định:

- Nguồn được phép: public internet, CDN, load balancer, API gateway, partner network hay service nội bộ.
- Port và protocol được mở.
- TLS termination ở đâu.
- Có xác thực và authorization ở gateway hoặc service không.
- Health check có bị phơi ra ngoài không.
- Management endpoint có bị public không.
- Có giới hạn request, connection và kích thước payload không.
- Có log cho allow/deny và nguồn kết nối không.

Chỉ mở endpoint thực sự cần thiết. Management API, debug endpoint, metrics endpoint hoặc admin console không nên được public chỉ để thuận tiện cho vận hành.

### Egress control

Egress là kết nối đi từ workload ra ngoài. Egress thường bị bỏ qua nhưng rất quan trọng để hạn chế data exfiltration và command-and-control traffic.

Cần xác định:

- Workload gọi dependency nào.
- Đích được nhận diện bằng FQDN, IP range, service identity hoặc private endpoint nào.
- Có cần truy cập public internet không.
- DNS resolver và proxy nào được dùng.
- Có cho phép kết nối trực tiếp đến mọi IP/port không.
- Có kiểm soát upload dữ liệu và egress volume không.
- Khi dependency không khả dụng, workload retry hoặc fail theo cách nào.

Default-deny egress có thể giảm rủi ro nhưng cần lập dependency inventory trước. Nếu chặn thiếu chuẩn bị, service có thể mất kết nối đến DNS, identity provider, telemetry, payment provider hoặc certificate authority. Thay đổi cần có rollout, test và rollback plan.

### East-west traffic

East-west là lưu lượng giữa các workload trong môi trường. Không nên mặc định mọi service trong cùng cluster hoặc VPC đều được tin cậy.

Cần kiểm tra:

- Service A có thể gọi service B hay chỉ các caller được phép?
- Namespace hoặc workload identity có được dùng trong authorization không?
- Có mTLS hoặc cơ chế xác thực service-to-service phù hợp không?
- Database chỉ nhận kết nối từ workload cần thiết không?
- Pod hoặc container bị xâm nhập có thể quét toàn cluster không?
- Có giới hạn kết nối đến control plane và metadata endpoint không?

Network segmentation và service authorization nên kết hợp. Network policy giới hạn khả năng kết nối; application authorization vẫn phải kiểm tra danh tính và quyền của request.

### Bảng kiểm soát luồng mạng

| Luồng | Chính sách mong đợi | Cách xác minh |
|---|---|---|
| Internet → public API | Chỉ qua ingress/gateway được phê duyệt, TLS và rate limit | External scan, gateway config và request test |
| Internet → database | Deny | Kết nối thử từ nguồn ngoài bị từ chối |
| App → database | Chỉ service/port cần thiết | Network policy và allow/deny test |
| App → payment provider | Chỉ endpoint/protocol được phép | Egress rule, DNS/proxy log và integration test |
| App → metadata service | Chặn hoặc giới hạn theo nền tảng | Egress policy và test từ workload |
| App → cluster control plane | Chỉ thành phần quản trị được phép | Firewall/RBAC và denied-action test |
| CI runner → registry | Chỉ registry/repository được phê duyệt | Runner egress policy và registry audit |
| CI runner → production API | Chỉ release identity qua đường triển khai được kiểm soát | IAM/RBAC và network path test |
| Workload → observability | Chỉ collector/backend cần thiết | Network policy và telemetry test |
| Namespace A → Namespace B | Chỉ service path đã khai báo | NetworkPolicy/service mesh authorization test |

## 3. Kiểm tra DNS, TLS và quản lý chứng thư

Network control phụ thuộc vào DNS và TLS. Một firewall rule có thể đúng nhưng service vẫn kết nối nhầm đích do DNS bị chiếm hoặc cấu hình certificate validation bị tắt.

### DNS

Cần xác định:

- Resolver được workload và pipeline sử dụng.
- Internal zone và public zone được quản lý bởi ai.
- Có split-horizon DNS hoặc private zone không.
- Ai có quyền thay đổi record.
- DNS query có được log và giám sát không.
- Có kiểm soát domain allowlist cho egress không.
- Hành vi khi resolver lỗi hoặc trả về địa chỉ không mong đợi.
- TTL và cache ảnh hưởng thế nào khi failover.

Không nên dựa vào IP tĩnh nếu dependency sử dụng địa chỉ động mà không có cơ chế cập nhật. Cũng không nên cho phép mọi domain chỉ vì một vài dependency cần truy cập internet.

### TLS và mTLS

TLS bảo vệ dữ liệu trên đường truyền và xác thực server theo certificate. Mutual TLS (mTLS) bổ sung xác thực certificate của client. Với service-to-service, mTLS có thể giúp workload xác minh peer và giảm nguy cơ giả mạo service.

Cần kiểm tra:

- TLS version và cipher policy theo chuẩn tổ chức.
- Certificate chain và hostname verification.
- Private key được lưu và truy cập ra sao.
- Certificate expiry và rotation.
- Revocation hoặc cách xử lý certificate bị lộ.
- mTLS identity có được ánh xạ vào authorization policy không.
- Client có từ chối certificate không hợp lệ không.
- Alert trước thời điểm certificate hết hạn.

Không tắt certificate verification để xử lý lỗi kết nối trong production. Nếu cần thay certificate, phải có quy trình rotation và kiểm thử tương thích.

### Quản lý vòng đời certificate

Inventory certificate cần ghi owner, subject/SAN, issuer, location, expiry, purpose, renewal method và workload sử dụng. Certificate không có owner hoặc không có cảnh báo hết hạn có thể gây outage bất ngờ.

Nên tự động hóa renewal khi nền tảng hỗ trợ, nhưng vẫn cần xác minh certificate mới đã được phân phối và workload đã reload. Một certificate được gia hạn ở secret store nhưng pod không reload có thể vẫn tiếp tục dùng certificate cũ.

## 4. Xác minh nguồn gốc artifact

Artifact là đầu ra có thể triển khai của quá trình build: container image, binary, package, chart, bundle hoặc manifest. Việc xác minh nguồn gốc giúp chứng minh artifact đến từ source và quy trình build được chấp thuận.

### Source provenance

Cần ghi nhận:

- Repository và project nguồn.
- Commit hoặc immutable source revision.
- Branch/tag và quy tắc bảo vệ branch.
- Pull request hoặc change review liên quan.
- Người phê duyệt.
- Dependency và lockfile version.
- Build workflow và builder identity.
- Build parameters và toolchain version.
- Thời điểm build và build run ID.
- Artifact digest được tạo ra.

Không dùng tên tag như v1.2.3 làm bằng chứng duy nhất. Tag có thể bị thay đổi hoặc trỏ sang nội dung khác. Digest xác định nội dung cụ thể của artifact.

### Build provenance và attestation

Provenance mô tả cách artifact được tạo: source, builder, build process và tham số liên quan. Attestation là tuyên bố có cấu trúc được một identity ký hoặc xác thực, gắn với subject như artifact digest.

Khi xác minh provenance, cần kiểm tra:

- Subject digest có khớp artifact sắp triển khai không.
- Builder identity có nằm trong danh sách được tin cậy không.
- Source repository và revision có đúng policy không.
- Build workflow có được bảo vệ và review không.
- Dependency/toolchain có nằm trong policy không.
- Attestation có chữ ký hợp lệ và issuer được tin cậy không.
- Thời điểm và trạng thái build có hợp lệ không.
- Các predicate hoặc trường bắt buộc có đầy đủ không.

Một file provenance tồn tại không tự chứng minh nó đáng tin cậy. Phải xác minh ai tạo, ai ký, chữ ký có hợp lệ và dữ liệu có gắn với đúng artifact digest.

### Artifact signing

Signing giúp xác minh artifact không bị thay đổi sau khi ký và có nguồn ký được chấp thuận. Cần xác định:

- Signing identity hoặc key thuộc ai.
- Key được bảo vệ và rotation thế nào.
- Chữ ký gắn với digest nào.
- Verification diễn ra ở CI, release pipeline hay admission controller.
- Artifact không có signature hoặc signature sai sẽ bị xử lý ra sao.
- Có audit cho ký, verify và key rotation không.

Nên dùng identity và key management phù hợp với nền tảng. Tránh lưu signing private key dạng plaintext trong repository hoặc runner image. Với workload federation, ưu tiên credential ngắn hạn và policy giới hạn theo repository/workflow.

## 5. Kiểm soát artifact registry và quá trình promotion

Registry/repository là nơi lưu artifact đã build và phân phối đến môi trường. Nó cần bảo đảm integrity, availability, access control và khả năng truy vết.

### Registry control

Cần kiểm tra:

- Registry/repository được phê duyệt.
- Authentication và authorization theo project/team.
- Push và pull role được tách biệt.
- Production chỉ pull từ namespace/repository được phép.
- Tag mutation có bị hạn chế không.
- Artifact digest và metadata được giữ.
- Retention/cleanup không xóa artifact đang được production sử dụng.
- Audit ghi lại push, delete, overwrite và pull.
- Replication/mirror có giữ digest và signature không.
- Registry backup và recovery có được kiểm thử không.

Build identity có thể được phép push vào repository build, nhưng không nên có quyền sửa policy production hoặc triển khai trực tiếp. Runtime identity chỉ cần pull artifact mà workload được phép sử dụng.

### Promotion qua môi trường

Một artifact nên được build một lần và promote cùng digest qua các môi trường nếu quy trình phát hành cho phép. Nếu mỗi môi trường build lại từ source, cần xác minh artifact cuối cùng có cùng source và quy trình tương đương.

Ví dụ:

~~~text
source revision
      |
      v
trusted CI build
      |
      v
artifact digest + provenance + signature + SBOM
      |
      v
development verification
      |
      v
staging verification
      |
      v
production approval and verification
      |
      v
deploy exact verified digest
~~~

Promotion record nên ghi artifact digest, môi trường, người hoặc identity phê duyệt, thời điểm và kết quả policy check. Không chỉ dựa vào tag mutable được cập nhật giữa các môi trường.

### Pin theo digest

Triển khai theo digest giúp xác định chính xác nội dung image:

~~~yaml
image: registry.example.internal/commerce/order-api@sha256:0123456789abcdef...
~~~

Digest trong ví dụ chỉ minh họa. Cần dùng digest thật do registry cung cấp và xác minh signature/provenance tương ứng. Nếu manifest production chỉ tham chiếu tag, registry có thể trả về nội dung khác khi tag bị di chuyển.

## 6. Sử dụng SBOM và vulnerability policy

Software Bill of Materials (SBOM) là danh sách thành phần phần mềm trong artifact, bao gồm package, version và thông tin liên quan theo định dạng được hỗ trợ. SBOM giúp đội vận hành xác định artifact nào chịu ảnh hưởng khi một dependency có lỗ hổng hoặc bị thu hồi.

### SBOM cần liên kết với artifact

Cần kiểm tra:

- SBOM được tạo cho đúng artifact digest.
- Tool và phiên bản tạo SBOM được ghi nhận.
- Package và version có độ bao phủ phù hợp.
- Dependency trực tiếp và gián tiếp được thể hiện.
- SBOM được lưu cùng artifact metadata hoặc có liên kết bất biến.
- Có thể truy vấn SBOM theo digest đang chạy.
- SBOM được cập nhật khi artifact thay đổi.

SBOM không tự chứng minh artifact an toàn. Nó cung cấp inventory để vulnerability scanner và security review đánh giá.

### Vulnerability policy

Policy cần phân biệt severity, exploitability, exposure và khả năng khắc phục. Không phải mọi finding đều có cùng mức rủi ro. Cần xác định:

- Severity threshold chặn release.
- Có xét exploit đang được khai thác hay không.
- Package có nằm trong runtime image hay chỉ build-time không.
- Có đường network exposure đến thành phần bị ảnh hưởng không.
- Có bản vá hoặc workaround không.
- Exception có owner, lý do, thời hạn và compensating control không.
- Cách theo dõi finding sau khi deploy.

Không nên đặt exception vô thời hạn. Exception cần ngày hết hạn và review trước khi gia hạn.

### Base image và dependency

Cần kiểm soát:

- Base image đến từ nguồn được phê duyệt.
- Image được pin theo digest hoặc version immutable.
- Dependency lockfile được review.
- Package được lấy từ repository tin cậy.
- Build không tải script ngẫu nhiên từ internet.
- Toolchain và build plugin có version rõ.
- Artifact được scan trước khi promotion.
- Rebuild khi base image hoặc dependency có lỗ hổng nghiêm trọng.

## 7. Xác minh danh tính CI/CD và deployment

Deployment identity là danh tính mà pipeline, controller hoặc con người sử dụng để thay đổi môi trường. Nếu mọi pipeline dùng chung một credential quản trị, một pipeline bị xâm nhập có thể triển khai mã độc hoặc thay đổi tài nguyên ngoài phạm vi.

### Phân biệt các loại identity

- **Human identity:** developer, release manager, operator và approver.
- **CI build identity:** pipeline đọc source, lấy dependency và tạo artifact.
- **Artifact publishing identity:** push artifact và metadata vào registry.
- **Deployment identity:** cập nhật workload hoặc hạ tầng trong môi trường cụ thể.
- **Runtime workload identity:** workload truy cập database, secret hoặc cloud API khi đang chạy.
- **Platform/controller identity:** scheduler, GitOps controller hoặc orchestrator thực hiện reconcile.
- **Break-glass identity:** truy cập khẩn cấp theo quy trình đặc biệt.

Không nên gộp các identity này nếu nhiệm vụ và blast radius khác nhau. Ví dụ, build job không cần quyền xóa production database; runtime workload không cần quyền deploy phiên bản mới.

### Ưu tiên credential ngắn hạn và federation

Có thể sử dụng OIDC/workload federation để CI runner lấy credential ngắn hạn từ cloud hoặc platform dựa trên claims đã xác minh, thay vì lưu access key dài hạn trong secret store.

Policy cần giới hạn theo:

- Issuer và audience.
- Repository/project.
- Branch, tag hoặc protected environment.
- Workflow identity hoặc pipeline definition.
- Environment đích.
- Thời hạn credential.
- Role được cấp.

Cần xác minh claims thực tế. Chỉ cho phép issuer đúng mà không giới hạn repository/workflow có thể khiến nhiều pipeline khác lấy được cùng role.

### Tách build và deploy permission

Một mô hình phân quyền tham khảo:

| Identity | Quyền cần thiết | Quyền không nên mặc định có |
|---|---|---|
| CI build | Đọc source, dependency, chạy build/test | Deploy production, xóa registry |
| Artifact publisher | Push vào repository build được chỉ định | Sửa IAM hoặc deploy |
| Release approver | Phê duyệt promotion theo scope | Sửa artifact hoặc ký thay builder |
| Deployment pipeline | Deploy digest đã xác minh vào environment được giao | Quản trị toàn bộ cloud organization |
| Runtime workload | Truy cập dependency nghiệp vụ cần thiết | Deploy, quản trị registry hoặc đọc secret không liên quan |
| GitOps controller | Reconcile namespace/cluster được giao | Quyền cluster-admin toàn cục nếu không cần |
| Break-glass operator | Hành động khẩn cấp có giới hạn và audit | Quyền thường trực dùng hàng ngày |

### Human approval và separation of duties

Với production, cần xác định ai được yêu cầu deploy, ai phê duyệt và identity nào thực hiện. Một người không nên tự phê duyệt thay đổi đặc quyền của chính mình nếu policy yêu cầu separation of duties.

Approval cần gắn với artifact digest, release/change ID và environment. Nếu approval chỉ gắn với tên tag, tag có thể bị thay đổi sau khi duyệt.

## 8. RBAC, policy và quyền trên control plane

Role-Based Access Control (RBAC) cấp quyền theo vai trò. Cần xác định role ở từng lớp: source control, CI platform, registry, cloud IAM, Kubernetes API, secret manager và deployment tool.

### Least privilege

Đối với mỗi identity, hãy ghi:

- Tài nguyên được truy cập.
- Action được phép: read, write, create, update, delete, approve.
- Scope: repository, namespace, project, account, cluster hoặc environment.
- Thời hạn quyền.
- Cách cấp, review và thu hồi.
- Owner phê duyệt.
- Audit source.

Tránh role quá rộng như Owner, Administrator hoặc cluster-admin nếu chỉ cần deploy một namespace. Với quyền có thể phá hủy hoặc thay đổi security control, cần phê duyệt riêng và cảnh báo.

### Policy as code và admission control

Policy as code cho phép mô tả điều kiện triển khai thành rule có thể review, version và test. Admission control có thể từ chối workload không đạt policy trước khi chạy.

Ví dụ policy:

- Chỉ chấp nhận image từ registry được phê duyệt.
- Image phải pin digest.
- Signature và provenance phải hợp lệ.
- Không cho phép privileged container nếu không có exception.
- Không dùng host network hoặc host path ngoài policy.
- Workload phải khai báo resource requests/limits.
- Không chạy root nếu không cần.
- Chỉ dùng service account được phê duyệt.
- Secret phải tham chiếu secret manager hoặc cơ chế được chấp nhận.
- Network policy phải có cho workload cần cô lập.

Policy cần được thử ở chế độ audit trước khi enforce rộng nếu môi trường hiện tại có nhiều workload legacy. Khi chuyển sang enforce, cần rollout theo namespace hoặc service, có exception owner và kế hoạch xử lý.

### Deny phải rõ và có thể điều tra

Khi policy từ chối deployment, thông báo nên cho biết rule nào không đạt, artifact digest, identity, environment và remediation. Nếu chỉ trả lỗi chung, đội release có thể tìm cách bypass policy. Bypass cần được kiểm soát và audit, không nên là thao tác ngầm.

## 9. Quản lý secrets và credential triển khai

Credential có thể tồn tại trong pipeline, runner, registry, cloud API, cluster, secret manager và workload. Cần biết chúng được tạo ở đâu, ai có thể đọc và cách rotation.

### Secret inventory

Ghi nhận:

- Secret name/reference, không ghi giá trị secret.
- Owner và service sử dụng.
- Loại credential và quyền.
- Nơi lưu trữ.
- Cách workload lấy secret.
- Rotation interval hoặc expiry.
- Audit và alert.
- Quy trình revoke khi lộ.
- Dependency khi rotate.
- Cách kiểm thử credential mới.

Không ghi giá trị secret, private key hoặc token vào inventory, log, Markdown, ticket hoặc pipeline output.

### Nguyên tắc bảo vệ

- Dùng secret manager hoặc workload identity.
- Ưu tiên short-lived token.
- Không hardcode secret trong source hoặc image.
- Không truyền secret qua command-line nếu có thể lộ trong process list hoặc log.
- Hạn chế quyền đọc secret theo service và environment.
- Tách secret production khỏi dev/staging.
- Redact secret trong logs.
- Rotate khi có nghi ngờ compromise.
- Thu hồi credential của runner hoặc user không còn hoạt động.
- Kiểm thử rotation mà không gây outage.

### Credential compromise

Runbook cần xác định cách:

1. Vô hiệu hóa hoặc revoke credential bị lộ.
2. Ngăn pipeline/workload tiếp tục lấy credential mới bằng identity bị xâm nhập.
3. Kiểm tra audit log để xác định hành động đã thực hiện.
4. Xác minh artifact, deployment và network change có bị thay đổi không.
5. Tạo credential mới với scope phù hợp.
6. Redeploy hoặc restart workload nếu cần.
7. Đối soát trạng thái và đóng incident theo phê duyệt.

Không chỉ rotate secret mà bỏ qua kiểm tra những hành động đã được thực hiện bằng credential cũ.

## 10. Xác minh runtime workload khớp artifact được duyệt

Artifact có thể được xác minh ở CI nhưng runtime lại chạy một digest khác do tag mutable, manifest override hoặc thay đổi ngoài pipeline.

Cần đối chiếu:

- Artifact digest trong release record.
- Digest được khai báo trong deployment manifest.
- Digest thực tế của image đang chạy.
- Signature/provenance verification result.
- Admission policy result.
- Deployment actor và change reference.
- Runtime namespace, cluster và environment.
- Rollout history và thời điểm thay đổi.

Với hệ thống dùng GitOps, cần phân biệt người thay đổi desired state trong Git với controller identity thực hiện reconcile. Cả hai đều cần audit. Không nên coi controller là actor duy nhất nếu không truy được commit và approval đã làm thay đổi desired state.

### Runtime drift

Drift xảy ra khi trạng thái thực tế khác cấu hình hoặc desired state đã được phê duyệt. Có thể bao gồm:

- Image digest bị thay.
- Container được tạo thủ công.
- Network policy bị nới.
- Service account hoặc role binding thay đổi.
- Secret reference trỏ sang nguồn khác.
- Admission policy bị tắt.
- Public endpoint hoặc port mới được mở.

Cần có detection, owner và quy trình xử lý. Không phải mọi drift đều cần tự động revert ngay; thay đổi khẩn cấp có thể được phê duyệt sau theo break-glass process. Nhưng drift phải được ghi nhận và đối soát.

## 11. Kiểm thử kiểm soát bằng tình huống allow và deny

Chỉ xem cấu hình không đủ chứng minh policy được thực thi. Cần thử cả trường hợp hợp lệ và không hợp lệ.

### Network tests

- Kết nối từ public internet đến database phải bị từ chối.
- Workload A chỉ gọi được dependency đã khai báo.
- Workload không được gọi metadata endpoint nếu policy cấm.
- DNS chỉ phân giải theo resolver/zone được phép.
- Certificate không hợp lệ phải bị từ chối.
- Egress tới domain không được phê duyệt bị chặn.
- Pipeline runner không truy cập trực tiếp production API nếu không qua deployment identity.

### Artifact tests

- Artifact đã ký và provenance hợp lệ được chấp nhận.
- Artifact không có signature bị từ chối.
- Signature từ identity không tin cậy bị từ chối.
- Provenance có source revision không được phép bị từ chối.
- Digest trong manifest không khớp attestation bị từ chối.
- Image từ registry ngoài allowlist bị từ chối.
- Artifact có vulnerability vượt ngưỡng bị chặn hoặc yêu cầu exception hợp lệ.
- Tag bị thay đổi không làm deployment dùng digest ngoài release record.

### Identity tests

- CI build identity không thể deploy production.
- Artifact publisher không thể xóa hoặc ghi đè artifact đã promote nếu policy cấm.
- Deployment identity chỉ deploy vào namespace/environment được giao.
- Runtime workload không thể đọc secret của service khác.
- Human user ngoài release approver group không thể approve production.
- Credential hết hạn hoặc issuer/audience sai bị từ chối.
- Break-glass được audit, cảnh báo và thu hồi sau thời hạn.
- Người không có quyền không thể sửa network policy hoặc admission rule.

### Negative test phải an toàn

Thực hiện test deny trong môi trường được phê duyệt hoặc với tài nguyên thử nghiệm. Không thử xóa artifact production, phá policy đang bảo vệ dịch vụ thật hoặc tạo network disruption chỉ để chứng minh kiểm soát.

## 12. Monitoring và cảnh báo cho ba lớp kiểm soát

Security control cần có telemetry để phát hiện drift, bypass hoặc lỗi xác minh.

### Network telemetry

Theo dõi:

- Firewall allow/deny count.
- Network policy deny events.
- Egress destinations mới hoặc bất thường.
- DNS query failure và domain bất thường.
- TLS handshake failure và certificate expiry.
- Public endpoint/service mới.
- Flow volume hoặc data egress bất thường.
- Security group/firewall rule change.

### Artifact telemetry

Theo dõi:

- Artifact push/delete/overwrite.
- Signature verification failure.
- Provenance/attestation missing or invalid.
- SBOM missing hoặc không khớp digest.
- Vulnerability finding vượt ngưỡng.
- Registry policy change.
- Artifact pull từ nguồn không được phép.
- Image digest runtime khác release record.

### Identity telemetry

Theo dõi:

- Login hoặc token issuance bất thường.
- OIDC federation claim không mong đợi.
- Role binding/IAM policy change.
- Privileged deployment.
- Deployment ngoài release window hoặc thiếu approval.
- Secret access bất thường.
- Credential hết hạn hoặc rotation thất bại.
- Break-glass activation.
- Denied API action và privilege escalation attempt.

### Alert cần có owner và hành động

Một alert hữu ích cần nêu identity, resource, environment, thời điểm, policy bị vi phạm, change reference và runbook. Ví dụ, alert “signature verification failed” cần dẫn đến bước quarantine artifact, xác minh digest và builder, không chỉ báo lỗi chung.

## 13. Quy trình xác minh trước production

Có thể tổ chức kiểm tra theo chuỗi từ network đến runtime:

1. **Lập trust-boundary map.** Ghi các vùng mạng, source control, builder, registry, deployment platform và runtime.
2. **Inventory network flows.** Xác định ingress, egress, east-west, DNS, TLS và management path.
3. **Xác minh network policy.** Kiểm tra allowlist, default-deny phù hợp, flow logs và negative tests.
4. **Xác định artifact source.** Ghi repository, revision, dependency, builder và build workflow.
5. **Xác minh artifact integrity.** Kiểm tra digest, signature, provenance và SBOM.
6. **Áp dụng vulnerability policy.** Đánh giá finding, exception, owner và expiry.
7. **Inventory deployment identities.** Tách human, build, publish, deploy, runtime và controller identity.
8. **Review authorization.** Kiểm tra RBAC/IAM scope, short-lived credential, JIT và separation of duties.
9. **Review secrets.** Xác minh nơi lưu, quyền truy cập, rotation và revoke procedure.
10. **Kiểm tra admission/runtime.** Xác minh workload chỉ chạy artifact và cấu hình đã duyệt.
11. **Chạy allow/deny tests.** Kiểm tra cả hành vi hợp lệ và các hành động cần bị từ chối.
12. **Kiểm tra audit/alert.** Đối chiếu actor, digest, policy result và deployment event.
13. **Diễn tập sự cố.** Thử revoke credential, quarantine artifact và khôi phục network policy trong môi trường phù hợp.
14. **Ghi bằng chứng vào ORR.** Owner, kết quả, rủi ro còn lại, exception và ngày review.

~~~mermaid
flowchart TD
    A["Map trust boundaries"] --> B["Verify ingress, egress, east-west, DNS and TLS"]
    B --> C["Verify source revision and trusted builder"]
    C --> D["Verify artifact digest, signature, provenance and SBOM"]
    D --> E["Apply vulnerability and promotion policy"]
    E --> F["Verify CI/CD and deployment identities"]
    F --> G["Verify RBAC, secrets and approvals"]
    G --> H["Verify admission and runtime digest"]
    H --> I["Run allow/deny and incident tests"]
    I --> J["Review audit, alerts and ORR evidence"]
~~~

## 14. Mẫu security verification record

Mẫu sau minh họa cách ghi trạng thái kiểm tra cho một dịch vụ. Đây không phải schema chuẩn của cloud provider, registry hoặc cluster.

~~~yaml
deployment_security:
  service: order-api
  owner: commerce-platform
  environment: production

  network:
    ingress:
      allowed_sources:
        - approved-api-gateway
      public_management_endpoint: false
    egress:
      policy: allowlist
      allowed_dependencies:
        - order-database
        - payment-provider
        - observability-collector
    east_west:
      default_policy: deny
      service_authentication: mtls
    dns:
      resolver: approved-internal-resolver
    tls:
      certificate_validation: required
      expiry_alert_days: 30

  artifact:
    source_repository: approved-commerce-repository
    protected_revision_required: true
    trusted_builder: approved-ci-workflow
    immutable_digest_required: true
    signature_verification: required
    provenance_verification: required
    sbom_required: true
    vulnerability_policy: approved-release-policy
    registry: approved-production-registry

  identities:
    build_identity: scoped-ci-build
    publish_identity: scoped-artifact-publisher
    deploy_identity: production-order-api-deployer
    runtime_identity: order-api-workload
    short_lived_credentials: required
    production_approval: required
    least_privilege_review: passed

  runtime:
    admission_policy: enforced
    deployed_digest_matches_release: verified
    runtime_drift_monitoring: enabled

  evidence:
    network_negative_test: "link-to-test"
    signature_verification: "link-to-verification"
    provenance_record: "link-to-attestation"
    sbom_report: "link-to-sbom"
    identity_access_review: "link-to-review"
    deployment_audit: "link-to-audit"
    incident_runbook: "link-to-runbook"

  exceptions:
    count: 0
    owner: null
    expiry: null

  review:
    reviewer: security-and-service-owners
    reviewed_at: "YYYY-MM-DD"
    next_review: "YYYY-MM-DD"
~~~

Các giá trị trong mẫu chỉ minh họa. Danh sách dependency, resolver, registry, identity, policy và trạng thái verification phải được điền từ môi trường thực. Không ghi secret, token hoặc private key vào hồ sơ.

## 15. Runbook cho sự cố network, artifact và identity

Runbook cần cho phép đội trực khoanh vùng, ngăn thay đổi tiếp diễn và phục hồi theo thứ tự an toàn.

### Network policy chặn dependency hợp lệ

- Xác định service, source/destination, port và thời điểm bắt đầu.
- Kiểm tra policy change và flow logs.
- Xác minh DNS, route, certificate và service identity.
- Đối chiếu dependency inventory và change record.
- Nếu cần exception khẩn cấp, giới hạn nguồn/đích/port và thời hạn.
- Kiểm thử kết nối và theo dõi sau thay đổi.
- Thu hồi exception khi policy chuẩn đã được sửa.

Không mở toàn bộ egress để xử lý một dependency bị chặn. Cần xác định chính xác luồng cần thiết.

### Artifact signature hoặc provenance không hợp lệ

- Dừng promotion/deployment của artifact.
- Quarantine digest liên quan nếu có quy trình.
- Xác minh registry, builder identity và signing identity.
- So sánh source revision, build record và digest.
- Kiểm tra key compromise hoặc pipeline modification.
- Tạo lại artifact từ builder tin cậy nếu phù hợp.
- Xác minh signature, provenance, SBOM và vulnerability policy.
- Đánh giá các môi trường đã triển khai digest đó.
- Lưu evidence và mở security incident nếu có dấu hiệu compromise.

Không bypass signature check chỉ để hoàn tất release. Nếu có exception, phải theo quy trình phê duyệt và giới hạn phạm vi.

### Deployment credential bị lộ

- Revoke hoặc disable credential/identity theo quy trình.
- Dừng pipeline hoặc session đang sử dụng identity bị ảnh hưởng.
- Kiểm tra deployment, IAM, network và secret changes trong audit.
- Xác định artifact/digest nào đã được triển khai.
- Đánh giá runtime workload và access log.
- Tạo identity mới với scope tối thiểu.
- Redeploy hoặc rotate workload credential nếu cần.
- Kiểm tra không còn token hoặc role binding cũ.
- Hoàn tất incident review và cập nhật access policy.

### Artifact registry không khả dụng

- Xác định ảnh hưởng đến pull mới và workload đang chạy.
- Kiểm tra registry health, replication và quota.
- Dùng mirror/cache được phê duyệt nếu có.
- Xác minh digest/signature vẫn khớp.
- Tránh chuyển sang registry không tin cậy để tiếp tục deploy.
- Đánh giá RTO của release và khả năng rollback.
- Ghi lại giới hạn phục hồi và thông báo owner.

## 16. Rà soát định kỳ và quản lý thay đổi

Các kiểm soát có thể suy yếu theo thời gian khi thêm service, dependency, registry, runner, identity hoặc môi trường mới. Readiness review một lần không thay thế kiểm tra liên tục.

### Khi nào cần review lại?

- Thêm ingress/egress dependency.
- Thay đổi subnet, VPC, cluster, namespace hoặc service mesh.
- Thay registry, builder, signing service hoặc CI workflow.
- Thay base image, build toolchain hoặc dependency policy.
- Thay deployment identity hoặc IAM role.
- Thay admission policy, network policy hoặc secret manager.
- Mở thêm public endpoint hoặc management path.
- Chuyển region, account hoặc cloud provider.
- Thay đổi quy trình release/approval.
- Phát hiện credential compromise hoặc artifact integrity issue.

### Drift detection

Có thể so sánh cấu hình thực tế với policy đã duyệt:

- Firewall/security group rule drift.
- NetworkPolicy bị xóa hoặc nới.
- IAM/RBAC binding mới.
- Registry allowlist hoặc retention change.
- Admission policy bị tắt.
- Deployment image digest không khớp release record.
- Workload chạy bằng service account ngoài inventory.
- Certificate sắp hết hạn hoặc issuer không hợp lệ.

Mỗi drift cần severity, owner, remediation deadline và quyết định có tự động revert hay cần phê duyệt. Các thay đổi khẩn cấp hợp lệ cần được ghi lại sau khi xử lý theo break-glass policy.

## 17. Đưa kết quả vào Operational Readiness Review

ORR cần xác nhận ba lớp kiểm soát tạo thành một chuỗi có thể kiểm chứng từ nguồn đến workload đang chạy.

Các câu hỏi cần trả lời:

- Trust boundary và dependency map đã rõ chưa?
- Ingress, egress và east-west flows có owner và allowlist không?
- Có default-deny hoặc biện pháp tương đương ở nơi phù hợp không?
- DNS, TLS, certificate rotation và management access có được kiểm tra không?
- Artifact có source revision, builder identity và build record không?
- Digest, signature, provenance và SBOM có khớp cùng một artifact không?
- Vulnerability exception có owner và expiry không?
- Registry có push/pull separation, immutability và audit không?
- Build, publish, deploy và runtime identities đã tách theo nhiệm vụ chưa?
- Credential có ngắn hạn, scope tối thiểu và rotation/revoke procedure không?
- Production approval có gắn với digest và change reference không?
- Admission policy có từ chối artifact hoặc workload không đạt không?
- Runtime digest có khớp release record không?
- Có test chứng minh network deny, unauthorized deployment và invalid artifact bị từ chối không?
- Audit có truy được actor, artifact, approval và environment không?
- Runbook xử lý network block, artifact compromise và credential compromise đã sẵn sàng chưa?
- Exception và residual risk có người phê duyệt, thời hạn và compensating control không?

Có thể dùng ba trạng thái:

| Trạng thái | Điều kiện liên quan đến security verification |
|---|---|
| **Ready** | Network, artifact provenance/integrity và deployment identity đã được xác minh; deny tests, audit và runbook đạt |
| **Ready with actions** | Còn ngoại lệ có kiểm soát, owner, expiry, compensating control và người có thẩm quyền chấp nhận |
| **Not ready** | Không xác định được artifact đang chạy, deployment dùng credential không kiểm soát, hoặc network exposure trọng yếu chưa được giới hạn |

Một dịch vụ có thể sử dụng công cụ khác nhau cho từng lớp, nhưng cần có bằng chứng tương đương. ORR đánh giá kết quả kiểm soát và khả năng vận hành, không chỉ sự hiện diện của một sản phẩm bảo mật.

## 18. Ví dụ: xác minh release của Order API

Một nhóm chuẩn bị phát hành Order API lên Kubernetes. Source đã được review; CI tạo container image và push vào registry nội bộ; GitOps controller triển khai image vào production.

### Network

Đội xác định:

- Internet chỉ truy cập API qua approved gateway.
- Pod chỉ nhận traffic từ gateway và service được phép.
- Order API chỉ kết nối database, payment provider và telemetry collector đã khai báo.
- Database không public.
- Management endpoint chỉ truy cập từ management zone.
- mTLS được bật cho các service nội bộ theo policy.

Đội chạy connectivity tests để xác nhận luồng được phép hoạt động và luồng đến database từ namespace không liên quan bị từ chối.

### Artifact

Release record ghi source commit, build workflow, builder identity, image digest, provenance, signature và SBOM. Vulnerability scan có một finding được đánh giá và xử lý theo policy trước promotion. Production manifest tham chiếu digest đã xác minh.

Admission policy từ chối image tag-only và image không có signature hợp lệ. Đội xác nhận image được staging kiểm thử có cùng digest với image chuẩn bị deploy production.

### Identity

CI build identity chỉ đọc source và tạo artifact. Artifact publisher chỉ push vào repository build. Deployment identity chỉ cập nhật namespace production của Order API. GitOps controller chỉ reconcile phạm vi cluster được giao. Runtime workload identity chỉ truy cập database và secret cần thiết.

Production promotion cần approval gắn với digest và change reference. Audit ghi approver, deployment actor, revision và rollout result.

### Bằng chứng ORR

ORR xem network flow test, denied connection test, provenance/signature verification, SBOM và vulnerability report, IAM/RBAC review, admission denial test, runtime digest comparison và deployment audit. Đội cũng diễn tập revoke deployment credential trong môi trường thử nghiệm và xác minh pipeline không thể tiếp tục triển khai bằng token cũ.

Nếu tất cả kiểm soát thiết yếu đạt và các exception còn lại được chấp nhận theo thẩm quyền, service owner có thể đưa ra quyết định readiness với evidence rõ ràng.

## 19. Những sai lầm thường gặp

**Tin tưởng toàn bộ mạng nội bộ.** Một workload bị xâm nhập có thể di chuyển ngang. Cần giới hạn east-west và xác thực service identity.

**Chỉ kiểm soát ingress.** Workload vẫn có thể gửi dữ liệu ra ngoài hoặc gọi endpoint không đáng tin cậy. Cần egress inventory và policy.

**Dùng tag làm bằng chứng artifact.** Tag có thể bị thay đổi. Cần digest, signature và provenance.

**Chỉ kiểm tra artifact trong CI.** Manifest hoặc registry có thể bị thay sau build. Cần xác minh lại khi promotion/admission và đối chiếu runtime digest.

**Coi SBOM là chứng nhận an toàn.** SBOM chỉ mô tả thành phần. Cần vulnerability policy, risk assessment và remediation.

**Dùng chung credential cho build và deploy.** Pipeline build bị xâm nhập có thể thay đổi production. Cần tách identity và quyền.

**Lưu access key dài hạn trong runner.** Runner bị xâm nhập có thể làm lộ credential. Ưu tiên federation và token ngắn hạn.

**Dùng quyền admin để giải quyết lỗi deploy.** Điều này mở rộng blast radius. Cần scope theo environment và namespace.

**Không kiểm thử deny path.** Cấu hình nhìn đúng nhưng có thể không được thực thi. Cần test allow và deny ở network, artifact, identity và API.

**Không liên kết approval với digest.** Nội dung được duyệt có thể khác nội dung được deploy. Approval phải gắn artifact immutable.

**Không kiểm tra runtime drift.** Workload có thể chạy image hoặc policy khác release record. Cần inventory runtime và drift alert.

**Không audit break-glass.** Hành động khẩn cấp có thể trở thành quyền thường trực. Cần thời hạn, alert và post-use review.

## Kết luận

Xác minh kiểm soát mạng, nguồn artifact và danh tính triển khai cần chứng minh đường đi từ source đến workload được bảo vệ ở từng ranh giới. Network policy giới hạn kết nối; artifact provenance, signature, digest và SBOM xác nhận nguồn gốc và nội dung; deployment identity, RBAC, credential ngắn hạn và approval kiểm soát ai được phép thay đổi production.

Các kiểm soát chỉ đáng tin khi được thử bằng cả tình huống cho phép và từ chối, có telemetry phát hiện drift và runbook xử lý network, artifact hoặc credential compromise. Khi ORR có thể truy vết dependency, artifact digest, builder, approver, deployment actor và runtime state bằng bằng chứng, đội vận hành có cơ sở rõ ràng để quyết định triển khai và bàn giao dịch vụ an toàn.

