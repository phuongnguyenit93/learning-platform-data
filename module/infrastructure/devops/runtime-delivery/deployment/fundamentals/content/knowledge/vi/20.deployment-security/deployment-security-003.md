# Thông tin xác thực ngắn hạn và giới hạn theo môi trường

Pipeline triển khai cần danh tính để đọc artifact, truy cập registry, cập nhật workload, lấy cấu hình hoặc gọi API của nền tảng đích. Nếu dùng một access key hoặc mật khẩu có thời hạn dài cho mọi job và mọi môi trường, một lần lộ credential có thể cho phép kẻ tấn công tiếp tục truy cập sau khi job kết thúc, thậm chí vượt từ môi trường thử nghiệm sang production.

Thông tin xác thực ngắn hạn (short-lived credentials) giới hạn khoảng thời gian một credential có thể được sử dụng. Giới hạn theo môi trường (environment-scoped access) giới hạn nơi credential được phép tác động. Hai cơ chế bổ trợ nhau: credential có thời hạn ngắn giảm cửa sổ sử dụng khi bị lộ; quyền theo môi trường và tài nguyên giới hạn phạm vi thiệt hại.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, nội dung này kết nối CI/CD với bảo mật môi trường đích. Mục tiêu là cấp danh tính đúng cho từng job, chỉ trao quyền khi cần, ràng buộc credential với nguồn triển khai được tin cậy và ghi nhận đầy đủ hoạt động thay đổi hệ thống.

## 1. Vì sao credential dài hạn tạo ra rủi ro?

Credential dài hạn là khóa, token, mật khẩu hoặc chứng thư có thể tiếp tục được sử dụng trong thời gian dài cho đến khi bị thu hồi hoặc thay đổi. Ví dụ gồm access key tĩnh, service account key, token cá nhân, mật khẩu database và kubeconfig chứa credential lâu dài.

Rủi ro thường gặp:

- Credential bị ghi nhầm vào repository, log, cache hoặc artifact.
- Một dependency hoặc action bên thứ ba đọc được biến môi trường chứa secret.
- Runner bị xâm nhập và để lộ credential cho job khác.
- Một token bị sao chép ra ngoài rồi tiếp tục được sử dụng sau khi pipeline hoàn tất.
- Cùng một key được chia sẻ giữa development, staging và production.
- Không rõ hệ thống hoặc người nào đang sử dụng một credential cũ.
- Việc xoay vòng cần cập nhật nhiều nơi và có thể làm gián đoạn deployment.

Một khóa dài hạn có thể vẫn hợp lệ nhiều tháng sau khi người tạo nó đã rời nhóm hoặc workflow sử dụng nó đã bị xóa. Nếu không có inventory và audit, nhóm khó xác định credential nào còn cần thiết.

Không phải mọi credential dài hạn đều có thể loại bỏ ngay. Một số hệ thống cũ hoặc thiết bị đặc thù chỉ hỗ trợ key tĩnh. Khi phải dùng, cần giới hạn quyền, lưu trong secret manager, xoay vòng theo lịch và theo dõi việc sử dụng.

## 2. Credential ngắn hạn là gì?

Credential ngắn hạn là thông tin xác thực có thời gian hiệu lực giới hạn và thường được cấp theo nhu cầu của một job, workload hoặc phiên truy cập.

Các dạng phổ biến:

- Access token có thời hạn vài phút hoặc vài giờ.
- Temporary cloud credentials được cấp qua Security Token Service (STS).
- Chứng thư workload được cấp tự động và hết hạn theo policy.
- Database credential động do secret manager tạo.
- Session token được cấp sau khi xác thực qua identity provider.
- Token trao đổi từ một assertion OIDC của CI/CD.

Vòng đời thường gồm:

1. Job hoặc workload xác thực danh tính gốc.
2. Identity provider hoặc STS kiểm tra danh tính và policy.
3. Hệ thống cấp credential tạm thời với scope và expiration.
4. Job dùng credential để gọi đúng API hoặc tài nguyên.
5. Credential hết hạn hoặc bị thu hồi theo khả năng của nền tảng.
6. Audit ghi nhận danh tính, phạm vi và hoạt động.

Credential ngắn hạn không tự động có quyền thấp. Nếu STS cấp một role quản trị rộng trong 12 phút, credential đó vẫn có thể gây thiệt hại lớn trong 12 phút. Thời hạn và phạm vi quyền phải được thiết kế cùng nhau.

## 3. Phân biệt identity, assertion và access credential

Các thuật ngữ thường bị dùng lẫn nhau:

- **Identity:** danh tính của actor, chẳng hạn repository workflow, service account, người dùng hoặc workload.
- **Assertion:** bằng chứng do một identity provider phát hành, mô tả danh tính và ngữ cảnh xác thực. OIDC ID token là một ví dụ.
- **Access credential:** thông tin mà một dịch vụ đích chấp nhận để cho phép truy cập, chẳng hạn cloud access token, temporary key hoặc client certificate.
- **Authorization policy:** quy tắc xác định identity được phép thực hiện hành động nào trên tài nguyên nào.

Một OIDC ID token từ CI/CD thường là assertion để trao đổi lấy credential của cloud provider. Nó không nhất thiết là access token có thể gọi trực tiếp mọi API cloud.

Quy trình có thể mô tả như sau:

~~~mermaid
sequenceDiagram
    participant Job as CI/CD job
    participant IdP as OIDC Identity Provider
    participant STS as Cloud STS
    participant API as Target API
    Job->>IdP: Yêu cầu ID token cho audience cụ thể
    IdP-->>Job: ID token có claims
    Job->>STS: Gửi token để trao đổi
    STS->>STS: Kiểm tra issuer, audience, subject và trust policy
    STS-->>Job: Temporary access credential
    Job->>API: Gọi API trong scope được cấp
    API-->>Job: Kết quả
    Note over Job,API: Credential hết hạn theo TTL được cấp
~~~

Cần xác định rõ token nào được gửi đến dịch vụ nào. Không đưa ID token hoặc access token vào log, output công khai, artifact hay thông điệp không cần thiết.

## 4. OIDC federation cho CI/CD

OpenID Connect (OIDC) cho phép một hệ thống CI/CD chứng minh danh tính workflow với một cloud provider hoặc dịch vụ hỗ trợ federation. Thay vì lưu cloud access key tĩnh trong repository, job nhận một assertion OIDC và trao đổi nó lấy credential ngắn hạn.

Các thành phần chính:

- **Issuer:** identity provider phát hành token.
- **Audience:** dịch vụ hoặc bên nhận mà token được tạo ra để sử dụng.
- **Subject:** danh tính cụ thể được token mô tả, thường có thể gắn với repository, branch, tag hoặc environment.
- **Claims:** các thuộc tính khác về repository, workflow, actor, ref hoặc ngữ cảnh.
- **Trust policy / federated credential:** cấu hình phía cloud xác định assertion nào được chấp nhận.
- **STS / token exchange:** dịch vụ xác minh assertion và cấp credential đích.

OIDC federation loại bỏ việc lưu một số loại secret dài hạn trong CI/CD, nhưng không loại bỏ nhu cầu bảo vệ workflow. Nếu workflow không tin cậy được phép yêu cầu token có subject được trust policy chấp nhận, nó vẫn có thể lấy credential tạm thời.

## 5. Ràng buộc trust policy bằng claims

Trust policy cần giới hạn chính xác nguồn có thể nhận credential. Tùy nền tảng, policy có thể kiểm tra:

- Issuer chính xác.
- Audience được mong đợi.
- Repository hoặc project.
- Organization hoặc tenant.
- Branch hoặc tag.
- Environment đã được bảo vệ.
- Workflow identity hoặc reusable workflow.
- Ref đã được bảo vệ.
- Actor hoặc ngữ cảnh chạy nếu policy cần phân biệt.

Không nên chỉ kiểm tra issuer chung của một nền tảng CI/CD. Nhiều repository và workflow có thể dùng chung issuer; nếu không ràng buộc subject và các claim khác, trust policy có thể tin cậy rộng hơn dự định.

Cần kiểm tra giá trị claim thực tế mà nền tảng phát hành. Cấu trúc subject có thể thay đổi khi workflow gắn với environment; một số nền tảng cung cấp claim tùy chỉnh hoặc claim về workflow identity. Không tự suy đoán chuỗi subject từ tên branch.

Ví dụ policy giả định:

~~~yaml
federation:
  issuer: https://ci.example.invalid
  audience: cloud-deploy
  subject:
    repository: company/service-api
    ref: refs/heads/main
    environment: production
  allowed_workflow: release-deploy
  credential:
    duration: 15m
    role: service-api-production-deployer
~~~

Đây là mô hình minh họa, không phải schema cấu hình dùng trực tiếp cho một cloud provider. Tên claim, cú pháp và khả năng kết hợp điều kiện phải được đối chiếu với tài liệu của identity provider và cloud provider đang dùng.

## 6. Cấp credential đúng lúc và đúng job

Không nên cấp credential ngay từ đầu cho mọi bước trong pipeline. Mỗi job nên có danh tính riêng và chỉ yêu cầu credential tại thời điểm cần thực hiện hành động.

Một cách phân tách:

| Job | Quyền cần thiết thường gặp | Credential production |
|---|---|---|
| Lint / unit test | Đọc source và chạy test | Không |
| Build artifact | Đọc dependency, ghi artifact vào registry thử nghiệm | Không |
| Security scan | Đọc artifact và metadata | Không |
| Integration test | Truy cập dịch vụ test với secret test | Không |
| Promote artifact | Đọc/ghi đúng repository hoặc channel artifact | Tùy policy, scope hẹp |
| Deploy staging | Cập nhật tài nguyên staging | Không |
| Deploy production | Cập nhật tài nguyên production được chỉ định | Chỉ cấp sau gate |
| Post-deploy verify | Đọc trạng thái và gọi smoke test | Ưu tiên read-only |

Nếu nhiều job dùng chung một credential, khó xác định hành động nào đã sử dụng nó và job nào thực sự cần quyền. Credential riêng theo job giúp giảm phạm vi và hỗ trợ audit.

Không truyền credential qua job output hoặc artifact nếu không cần. Job downstream nên tự xác thực bằng identity riêng sau khi các điều kiện phụ thuộc đã đạt.

## 7. Giới hạn quyền theo môi trường

Environment-scoped access giới hạn credential theo môi trường đích. Ví dụ, role staging chỉ có thể cập nhật tài nguyên staging; role production chỉ có thể cập nhật service production được chỉ định.

Nên tách riêng:

- Cloud account, subscription hoặc project nếu kiến trúc cho phép.
- IAM role hoặc service principal.
- Kubernetes cluster, namespace và RBAC.
- Secret store và key vault.
- Database identity và quyền schema.
- Container registry hoặc repository.
- Network path và endpoint.
- Environment approval và deployment policy.

Không nên chỉ dựa vào tên environment trong pipeline. Quyền thực tế phải được thực thi ở hệ thống đích. Một job có tên deploy-staging nhưng sử dụng role có quyền trên toàn bộ production vẫn có thể thay đổi production.

Mỗi môi trường nên có danh tính và policy riêng. Khi có thể, production credential không nên tồn tại trong ngữ cảnh của job staging, kể cả dưới dạng biến môi trường chưa được sử dụng.

## 8. Least privilege: giới hạn hành động và tài nguyên

Least privilege yêu cầu cấp quyền nhỏ nhất cần thiết để hoàn thành nhiệm vụ.

Một role deploy có thể chỉ cần:

- Đọc metadata của artifact đã duyệt.
- Cập nhật image digest của một workload.
- Đọc trạng thái rollout.
- Thay đổi một số cấu hình được cho phép.
- Ghi log deployment hoặc release record.

Role đó có thể không cần:

- Xóa cluster hoặc namespace.
- Tạo IAM user hoặc role mới.
- Đọc toàn bộ secret store.
- Truy cập database dữ liệu người dùng.
- Thay đổi network policy.
- Quản lý billing hoặc tài khoản cloud.
- Sửa trust policy cấp credential cho chính nó.

Quyền nên được giới hạn theo cả hành động (action) và tài nguyên (resource). Nếu nền tảng hỗ trợ điều kiện theo tag, namespace, label hoặc resource path, hãy dùng chúng để thu hẹp scope.

Định kỳ xem lại policy dựa trên audit log. Nếu một quyền không được sử dụng trong thời gian dài, xác minh trước khi thu hồi; nếu một job thường xuyên cần quyền rộng ngoài dự kiến, tìm nguyên nhân thay vì mở rộng policy ngay.

## 9. Thời hạn credential và thời gian deployment

TTL (time to live) cần đủ để hoàn thành công việc dự kiến, nhưng không nên dài hơn mức cần thiết. TTL quá ngắn có thể làm deployment dài bị lỗi giữa chừng; TTL quá dài mở rộng cửa sổ sử dụng nếu credential bị lộ.

Khi chọn TTL, xét:

- Thời gian xếp hàng và khởi động runner.
- Thời gian pull artifact và cập nhật workload.
- Thời gian rollout và readiness.
- Thời gian smoke test.
- Retry do lỗi mạng hoặc API throttling.
- Thời gian chờ approval (thường không nên giữ credential trong lúc chờ).
- Khả năng cấp lại credential khi cần.

Một pattern tốt là chờ approval trước, sau đó mới cấp credential. Nếu deployment dài hơn TTL, job có thể lấy credential mới qua identity federation khi vẫn thỏa trust policy. Không lưu credential cũ để tiếp tục dùng sau khi hết hạn.

TTL là giới hạn thời gian truy cập, không phải thời gian triển khai tối đa. Job có thể tiếp tục chạy sau khi credential hết hạn, nhưng các API yêu cầu credential đó sẽ từ chối yêu cầu mới.

## 10. Credential rotation, expiration và revocation

Ba cơ chế này khác nhau:

- **Expiration:** credential tự hết hiệu lực sau thời gian được cấp.
- **Rotation:** thay credential hoặc khóa bằng giá trị mới theo quy trình có kiểm soát.
- **Revocation:** vô hiệu hóa credential trước thời hạn nếu nền tảng hỗ trợ.

Credential ngắn hạn giảm nhu cầu xoay vòng thủ công vì mỗi phiên được cấp lại thường xuyên. Tuy nhiên, vẫn cần quản lý vòng đời của:

- OIDC trust configuration.
- Signing keys của identity provider.
- Root CA và certificate authority.
- Secret manager credentials.
- Service account hoặc role policy.
- API key tĩnh còn tồn tại trong hệ thống cũ.

Không phải mọi access token đều có cơ chế thu hồi tức thời. Một số token tự chứa (self-contained JWT) có thể được chấp nhận đến khi hết hạn nếu resource server không kiểm tra revocation hoặc introspection. Khi xảy ra sự cố, cần biết cách hệ thống thực sự xử lý token bị thu hồi.

Với credential tĩnh không thể loại bỏ, dùng quy trình overlap: tạo credential mới, cập nhật consumer, xác minh hoạt động, rồi thu hồi credential cũ. Tránh đổi key đồng thời ở mọi thành phần mà không có kế hoạch chuyển tiếp.

## 11. Secret manager và dynamic credentials

Secret manager giúp lưu trữ, kiểm soát truy cập, audit và phân phối secret. Dynamic credential là credential được tạo theo yêu cầu, thường có TTL và có thể tự thu hồi hoặc hết hạn.

Ví dụ, thay vì dùng một mật khẩu database cố định cho mọi deployment, workload có thể xác thực với secret manager bằng identity của nó. Secret manager tạo user hoặc lease có quyền truy cập một database cụ thể trong khoảng thời gian ngắn.

Một quy trình:

1. Job xác thực với secret manager bằng OIDC hoặc workload identity.
2. Secret manager kiểm tra identity và policy.
3. Job yêu cầu credential cho một database hoặc service cụ thể.
4. Secret manager cấp credential với TTL.
5. Job dùng credential trong phạm vi công việc.
6. Lease hết hạn hoặc được thu hồi.
7. Audit ghi nhận identity, loại secret và thời điểm truy cập.

Dynamic credential cần được thiết kế cùng connection pool và thời gian chạy ứng dụng. Nếu password hết hạn khi connection pool vẫn cần mở connection mới, ứng dụng phải có cơ chế lấy credential mới và cập nhật pool. Không nhúng dynamic credential vào image hoặc artifact.

## 12. Phân biệt CI identity và runtime workload identity

CI identity là danh tính của job thực hiện build, release hoặc deploy. Runtime workload identity là danh tính của ứng dụng đang chạy trong môi trường đích.

Hai danh tính này nên tách biệt:

- CI deployer có quyền cập nhật workload, nhưng không cần quyền truy cập dữ liệu nghiệp vụ mà ứng dụng xử lý.
- Ứng dụng runtime có quyền truy cập database hoặc object storage cần thiết, nhưng không cần quyền triển khai chính nó.
- Job migration có thể cần quyền schema riêng và chỉ được cấp trong giai đoạn migration.
- Job post-deploy verification có thể dùng quyền đọc trạng thái và gọi endpoint kiểm tra.

Nếu container ứng dụng chạy bằng cùng service account với pipeline deploy, một lỗ hổng trong ứng dụng có thể cho phép kẻ tấn công dùng quyền triển khai để thay đổi hạ tầng. Tách identity giúp giới hạn hậu quả.

Với Kubernetes, workload identity có thể ánh xạ service account trong namespace sang danh tính cloud. Cần kiểm soát quyền tạo hoặc sửa service account, annotation, federated binding và token projection; người có quyền sửa cấu hình pod có thể ảnh hưởng identity mà pod được gán.

## 13. Kubernetes RBAC và namespace scope

Trong Kubernetes, quyền của deployer và quyền của workload được kiểm soát qua RBAC và các cơ chế identity liên quan.

Một deployer cho ứng dụng có thể chỉ cần:

- get, list hoặc watch một số resource để theo dõi rollout.
- patch hoặc update Deployment trong namespace được chỉ định.
- Đọc trạng thái ReplicaSet và Pod cần thiết.
- Đọc Event nếu cần điều tra.

Không nên cấp cluster-admin chỉ để triển khai một Deployment. Cũng cần xem xét quyền gián tiếp: quyền tạo Pod có thể cho phép gắn service account khác; quyền tạo RoleBinding có thể tự cấp thêm quyền; quyền sửa Secret có thể đọc hoặc thay đổi credential của workload.

Ví dụ Role tối giản mang tính minh họa:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: api-deployer
  namespace: staging
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "patch", "update"]
  - apiGroups: ["apps"]
    resources: ["replicasets"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
~~~

Cấu hình thực tế có thể cần quyền bổ sung cho resource khác, nhưng phải thêm theo lỗi cụ thể và nhu cầu thật. Role namespace không tự bảo vệ nếu deployer còn có ClusterRoleBinding rộng hơn hoặc credential khác có quyền cao.

## 14. Tách role theo môi trường và chức năng

Một cấu trúc role có thể được tổ chức theo môi trường và nhiệm vụ:

| Identity / role | Môi trường | Nhiệm vụ | Ví dụ phạm vi |
|---|---|---|---|
| ci-validator | Preview | Chạy kiểm tra | Không có quyền cloud production |
| artifact-publisher | Registry | Đẩy artifact | Một repository hoặc package |
| staging-deployer | Staging | Cập nhật workload | Namespace hoặc service staging |
| production-deployer | Production | Phát hành release | Service production cụ thể |
| migration-runner | Theo môi trường | Chạy migration đã duyệt | Schema/database được chỉ định |
| post-deploy-reader | Theo môi trường | Xác minh sau phát hành | Read-only metrics và rollout status |
| application-runtime | Production | Chạy ứng dụng | Chỉ dependency nghiệp vụ cần thiết |

Tách role giúp mỗi loại công việc có quyền độc lập. Khi cần thu hồi quyền deploy production, có thể vô hiệu hóa role đó mà không ảnh hưởng runtime identity của ứng dụng hoặc job validation.

Tránh dùng role chung deployment-admin cho mọi service. Nếu nhiều ứng dụng dùng chung role, lỗi ở một pipeline có thể ảnh hưởng các ứng dụng khác.

## 15. Approval và cấp quyền just-in-time

Just-in-time (JIT) access là cách cấp quyền gần thời điểm cần sử dụng và thu hồi sau khi công việc hoàn tất. Trong CI/CD, có thể kết hợp:

1. Pipeline build và test không có credential production.
2. Release record cố định commit và artifact digest.
3. Người có thẩm quyền phê duyệt environment.
4. Job deploy bắt đầu sau approval.
5. Job trao đổi OIDC assertion lấy credential ngắn hạn.
6. Credential chỉ có quyền trên tài nguyên của environment được duyệt.
7. Job triển khai, xác minh và kết thúc.
8. Credential hết hạn; audit record được lưu.

Approval cần gắn với đúng artifact, môi trường và phạm vi thay đổi. Nếu artifact hoặc commit thay đổi sau approval, policy nên yêu cầu đánh giá lại.

Không nên cấp credential trước rồi giữ nó trong khi chờ người phê duyệt. Điều này làm tăng thời gian credential tồn tại mà không tạo giá trị cho deployment.

## 16. Tránh rò rỉ credential trong pipeline

Credential có thể bị lộ qua nhiều kênh:

- Console log hoặc debug output.
- Shell tracing như chế độ in từng lệnh.
- Environment dump hoặc process listing.
- Error message từ SDK.
- Core dump và crash report.
- Artifact, cache hoặc test report.
- Docker build argument hoặc image layer.
- File tạm và workspace không được dọn.
- Network request đến endpoint không được kiểm soát.

Biện pháp giảm rủi ro:

- Không in token, secret hoặc toàn bộ environment.
- Tắt debug tracing ở bước xử lý secret.
- Truyền secret qua cơ chế secret input của nền tảng.
- Tránh đặt credential trong command-line argument dễ bị quan sát.
- Không đưa secret vào build context hoặc image layer.
- Xóa file tạm và dọn workspace sau job.
- Giới hạn quyền đọc log và artifact.
- Masking chỉ là biện pháp bổ sung, không phải ranh giới bảo mật.
- Giới hạn network egress của runner.
- Theo dõi việc sử dụng credential bất thường.

Nếu nghi ngờ token đã bị lộ, không chỉ xóa dòng log. Cần xác định token còn hiệu lực hay không, thu hồi hoặc chờ hết hạn theo khả năng nền tảng, kiểm tra audit log và đánh giá tài nguyên đã bị truy cập.

## 17. Cấu hình environment và secret không được thay thế nhau

Environment thường chứa URL, region, feature flag, resource name và các tham số vận hành. Secret chứa giá trị cần bảo mật như password, token và private key. Hai loại cần được quản lý khác nhau.

Không đưa secret vào file cấu hình version control. Cũng không dùng secret để chứa những giá trị không nhạy cảm chỉ vì pipeline đã có cơ chế bảo vệ secret.

Một cấu hình deployment nên tham chiếu đến secret bằng tên hoặc secret reference, để workload lấy giá trị tại runtime với identity riêng. Ví dụ, manifest có thể tham chiếu secret object hoặc external secret provider thay vì nhúng password trực tiếp.

Cần kiểm soát cả quyền sửa environment variable và quyền truy cập secret. Một người không đọc được secret vẫn có thể thay đổi cấu hình để ứng dụng gửi dữ liệu đến endpoint do họ kiểm soát nếu policy không bảo vệ cấu hình đích.

## 18. Theo dõi và audit việc cấp credential

Để điều tra và phát hiện hành vi bất thường, cần ghi nhận:

- Identity đã yêu cầu credential.
- Issuer, subject và audience đã được xác minh.
- Role hoặc policy được áp dụng.
- Environment và resource scope.
- Thời điểm cấp, expiration và thời điểm sử dụng.
- Job/run ID, commit SHA và artifact digest liên quan.
- API/action được thực hiện.
- Kết quả thành công hoặc bị từ chối.
- Thời điểm thu hồi nếu có.

Không ghi raw token hoặc secret vào audit log. Có thể ghi token ID, session ID hoặc fingerprint không nhạy cảm nếu nền tảng hỗ trợ.

Một số cảnh báo hữu ích:

- Production role được yêu cầu từ branch hoặc repository không mong đợi.
- Một workflow nhận credential ngoài khung thời gian deployment.
- Credential được dùng từ IP hoặc runner bất thường.
- Một job staging cố truy cập production resource.
- Số lần cấp token tăng đột biến.
- Role có quyền rộng được dùng cho một hành động hiếm gặp.
- Credential tiếp tục được sử dụng sau khi job đã kết thúc.

Audit nên liên kết được identity của pipeline với release record và deployment event, để biết chính xác phiên bản nào đã thực hiện thay đổi.

## 19. Xử lý khi credential bị lộ hoặc dùng sai scope

Khi phát hiện credential có thể đã bị lộ:

1. Xác định loại credential, identity và môi trường liên quan.
2. Kiểm tra thời hạn còn lại và khả năng revocation.
3. Thu hồi session hoặc vô hiệu hóa trust binding/role nếu cần.
4. Xoay vòng credential dài hạn hoặc signing key bị ảnh hưởng.
5. Tạm dừng pipeline có thể tiếp tục lấy credential.
6. Kiểm tra audit log và API activity trong khoảng thời gian liên quan.
7. Xác định tài nguyên, secret hoặc dữ liệu đã bị truy cập.
8. Cô lập runner/workload nghi ngờ bị xâm nhập.
9. Khôi phục policy tối thiểu và xác minh workflow sạch.
10. Ghi lại nguyên nhân, phạm vi và biện pháp phòng ngừa.

Với token tự hết hạn, chờ expiration có thể giảm khả năng sử dụng tiếp nhưng không thay thế điều tra. Nếu token đã bị dùng để tạo credential khác, thay đổi trust policy hoặc tạo persistence, cần xử lý cả các tài nguyên phát sinh.

## 20. Ví dụ: deploy production bằng OIDC và role riêng

Giả sử một service có ba môi trường preview, staging và production. Nhóm muốn bỏ cloud access key tĩnh khỏi pipeline.

Thiết kế:

- Job pull request chạy trên runner ephemeral, token read-only và không có cloud credential.
- Pipeline từ branch đã bảo vệ build artifact và tạo provenance.
- Artifact được lưu bằng digest bất biến.
- Job deploy staging chỉ được federation sang role staging.
- Job deploy production phải qua environment approval.
- Sau approval, job yêu cầu OIDC token với audience được cấu hình.
- Cloud trust policy chỉ chấp nhận repository, protected ref, workflow và environment production đã định.
- STS cấp credential có TTL ngắn và quyền cập nhật service cụ thể.
- Job deploy dùng digest đã duyệt, kiểm tra rollout và kết thúc.
- Runtime application sử dụng workload identity riêng để truy cập database hoặc object storage.

Trình tự:

1. Merge thay đổi vào branch được bảo vệ.
2. Build release artifact.
3. Verify signature/provenance và required checks.
4. Promote cùng digest qua staging.
5. Chạy smoke test và xác minh.
6. Yêu cầu approval production.
7. Sau approval, exchange OIDC token lấy temporary credential.
8. Deploy artifact digest đã xác minh.
9. Theo dõi rollout, error rate và readiness.
10. Kết thúc job; credential hết hạn theo TTL.

Trust policy cần kiểm tra claim thực tế của nền tảng. Nếu production environment không được đưa vào subject hoặc claim condition, cần dùng claim được hỗ trợ khác hoặc thay đổi cấu hình federation. Không được mở rộng policy cho mọi branch chỉ để làm pipeline hoạt động.

## 21. Checklist thiết kế credential ngắn hạn và environment scope

Về danh tính:

- [ ] Mỗi job và workload có identity riêng.
- [ ] CI deployer và runtime application identity được tách biệt.
- [ ] OIDC issuer, audience và subject được xác minh chính xác.
- [ ] Trust policy giới hạn repository, ref, workflow và environment.
- [ ] Không dùng claim do người dùng tự nhập làm bằng chứng danh tính.

Về quyền:

- [ ] Role được giới hạn theo action và resource.
- [ ] Staging không có quyền production.
- [ ] Production deployer không có quyền quản trị toàn bộ tài khoản nếu không cần.
- [ ] Migration, deploy và post-deploy verification có role riêng.
- [ ] Kubernetes RBAC không dùng cluster-admin cho deployment thông thường.
- [ ] Quyền được cấp just-in-time sau approval.

Về vòng đời:

- [ ] Credential có TTL phù hợp với thời gian công việc.
- [ ] Không giữ credential trong khi chờ approval.
- [ ] Có cách cấp lại credential khi job dài hơn TTL.
- [ ] Có quy trình rotation và revocation.
- [ ] Dynamic secret có TTL và cơ chế refresh phù hợp.

Về vận hành:

- [ ] Secret không xuất hiện trong log, artifact, cache hoặc image.
- [ ] Runner và workspace được cô lập, dọn sau job.
- [ ] Network egress được giới hạn.
- [ ] Audit liên kết identity với release, digest và deployment.
- [ ] Có cảnh báo khi credential được dùng sai môi trường hoặc ngoài workflow dự kiến.
- [ ] Có runbook xử lý token/secret bị lộ.

## Kết luận

Credential ngắn hạn giảm thời gian một thông tin xác thực bị đánh cắp có thể được sử dụng; environment-scoped access giới hạn tài nguyên mà credential có thể tác động. OIDC federation và STS giúp CI/CD nhận credential tạm thời mà không cần lưu cloud key dài hạn, nhưng trust policy vẫn phải kiểm tra issuer, audience, subject và ngữ cảnh workflow. Least privilege, role riêng theo môi trường, JIT approval, secret manager, workload identity và audit giúp kiểm soát toàn bộ vòng đời truy cập.

Một pipeline an toàn chỉ cấp credential sau khi nguồn thay đổi, artifact và approval đã được xác minh. Mỗi job nhận đúng danh tính, đúng phạm vi và đúng thời hạn; ứng dụng runtime có identity riêng để truy cập dependency. Khi kết hợp các lớp này, nhóm có thể triển khai tự động mà vẫn giới hạn đường đi từ một job hoặc môi trường bị xâm nhập đến production.
