# Phân quyền tối thiểu cho người dùng, máy chạy và ứng dụng

Một pipeline có thể build đúng artifact, kiểm thử đầy đủ và triển khai đúng target nhưng vẫn tạo ra rủi ro lớn nếu danh tính thực thi có quyền quá rộng. Ví dụ, một runner chỉ cần đọc image từ registry và cập nhật một Deployment nhưng lại được cấp quyền quản trị toàn bộ cloud account; một ứng dụng chỉ cần đọc một secret nhưng có thể truy cập mọi secret trong project; hoặc nhiều kỹ sư dùng chung một tài khoản production nên không xác định được ai đã thực hiện thay đổi.

Nguyên tắc đặc quyền tối thiểu (least privilege) yêu cầu mỗi người dùng, máy chạy và ứng dụng chỉ có quyền cần thiết để hoàn thành nhiệm vụ được giao, trong phạm vi tài nguyên và khoảng thời gian cần thiết. Quyền phải có chủ sở hữu, mục đích, thời hạn hoặc điều kiện sử dụng, đồng thời có thể kiểm tra và thu hồi.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, bài học này trình bày cách áp dụng least privilege xuyên suốt vòng đời triển khai: từ người viết code và người phê duyệt, đến CI runner, CD controller, workload identity và các service giao tiếp với nhau. Mục tiêu là giới hạn tác động khi credential bị lộ hoặc pipeline bị xâm nhập, đồng thời giữ quy trình phát hành có thể vận hành và kiểm toán.

## 1. Đặc quyền tối thiểu trong triển khai là gì?

Least privilege là nguyên tắc thiết kế quyền truy cập sao cho một danh tính chỉ được phép thực hiện những hành động cần thiết đối với các tài nguyên cần thiết. Quyền nên được giới hạn theo:

- **Who:** danh tính nào được phép hành động.
- **What:** hành động nào được phép, ví dụ read, update, deploy hoặc approve.
- **Which resource:** tài nguyên, service, namespace, repository hoặc môi trường nào được tác động.
- **When:** thời gian hoặc điều kiện quyền có hiệu lực.
- **How:** kênh, workload, network, device hoặc policy nào được phép sử dụng quyền.

Một quyền như “quản trị toàn bộ production” thường quá rộng nếu nhiệm vụ chỉ là cập nhật một service trong một namespace. Một quyền như “đọc secret” cũng cần giới hạn cụ thể: secret nào, từ workload identity nào, ở môi trường nào và trong thời gian nào.

### 1.1. Authentication và authorization

Hai khái niệm cần được phân biệt:

- **Authentication (xác thực):** xác minh danh tính đang truy cập là ai hoặc workload nào.
- **Authorization (phân quyền):** quyết định danh tính đó được phép làm gì trên tài nguyên nào.

Đăng nhập thành công không có nghĩa người dùng được quyền deploy production. Một token hợp lệ cũng không chứng minh token có phạm vi phù hợp. Hệ thống phải xác thực danh tính và sau đó kiểm tra quyền cho từng thao tác.

### 1.2. Quyền hiệu lực mới là điều cần kiểm soát

Một danh tính có thể nhận quyền từ nhiều nguồn: role trực tiếp, group, project, inherited policy, service account hoặc token scope. Vì vậy, cần xem xét **effective permissions** (quyền hiệu lực), không chỉ kiểm tra một role riêng lẻ.

Khi đánh giá quyền hiệu lực, cần biết:

- Quyền được gán trực tiếp hay kế thừa từ group/project/account?
- Có policy khác cấp thêm quyền không?
- Có quyền quản trị cho phép tự cấp thêm role không?
- Có service account hoặc token nào được danh tính đó sử dụng không?
- Có quyền gián tiếp thông qua tạo workload, gắn role hoặc đọc secret không?

Một role có vẻ chỉ cho phép triển khai ứng dụng vẫn có thể tạo đường leo thang đặc quyền nếu nó cho phép tạo Pod dùng service account mạnh, mount secret nhạy cảm hoặc sửa cấu hình của admission controller.

## 2. Những danh tính tham gia vòng đời triển khai

Trong một hệ thống CI/CD, quyền truy cập không chỉ thuộc về kỹ sư. Nhiều loại identity khác nhau tương tác với source, registry, cloud, cluster và runtime.

| Danh tính | Nhiệm vụ điển hình | Quyền nên giới hạn |
|---|---|---|
| Developer | Đọc source, tạo branch/PR, chạy test | Repository và môi trường phát triển |
| Reviewer/approver | Review thay đổi và phê duyệt release | Quyền approve trong phạm vi được giao |
| CI runner | Build, test, scan và publish artifact | Source read, dependency read, artifact push vào repository cụ thể |
| CD controller | Promote và deploy artifact | Pull artifact và cập nhật resource thuộc service/target được chỉ định |
| Migration job | Thực hiện schema/data migration | Quyền database cụ thể, trong cửa sổ và phạm vi migration |
| Runtime workload | Gọi dependency và đọc secret cần thiết | Identity riêng theo workload và môi trường |
| Operator/on-call | Điều tra và xử lý sự cố | Quyền vận hành theo vai trò, có audit và thời hạn |
| Security/audit service | Đọc log, policy và evidence | Read-only trên dữ liệu cần kiểm tra |

Không nên dùng một credential chung cho developer, CI, CD và runtime. Nếu một credential bị lộ, phạm vi tác động sẽ bao gồm mọi nhiệm vụ mà credential đó có thể thực hiện.

### 2.1. Tách danh tính theo nhiệm vụ

Ví dụ, pipeline build có thể cần:

- Đọc source repository.
- Đọc dependency từ package registry.
- Push image vào repository của service.
- Ghi build metadata và attestation.

Pipeline deploy có thể cần:

- Pull artifact theo digest.
- Đọc deployment configuration.
- Cập nhật workload của một service.
- Đọc trạng thái rollout để xác minh.

Ứng dụng đang chạy có thể cần:

- Đọc một số secret runtime.
- Gọi một hoặc hai dependency.
- Ghi dữ liệu nghiệp vụ vào database được chỉ định.

Ba nhiệm vụ này nên có ba identity và policy riêng. CI không cần quyền ghi database production; runtime không cần quyền push image; CD không cần quyền đọc toàn bộ secret của tổ chức.

## 3. Thiết kế role theo nhiệm vụ

Role-based access control (RBAC) gán quyền thông qua role. Người dùng hoặc workload nhận role theo nhiệm vụ, thay vì cấp từng quyền tùy ý cho từng danh tính.

### 3.1. Role nên nhỏ và có mục đích rõ

Ví dụ một bộ role triển khai:

- **Source Reader:** đọc repository và metadata source.
- **Artifact Publisher:** push artifact vào repository của service được chỉ định.
- **Artifact Consumer:** pull artifact và đọc metadata.
- **Deployment Operator:** cập nhật workload cụ thể và xem rollout status.
- **Release Approver:** phê duyệt promotion theo môi trường.
- **Incident Responder:** thực hiện một tập thao tác khẩn cấp được định nghĩa.
- **Auditor:** đọc release record, policy decision và audit log.

Role cần có mô tả, owner, resource scope, hành động được phép, quy trình cấp quyền và ngày review. Tránh role tên chung như “power-user” hoặc “admin-helper” mà không rõ nhiệm vụ.

### 3.2. Tách quyền triển khai và quyền phê duyệt

Người hoặc identity thực hiện deploy không nhất thiết là người phê duyệt production. Separation of duties giúp giảm nguy cơ một thay đổi không được review vẫn được đưa lên môi trường quan trọng.

Ví dụ:

1. Developer tạo pull request.
2. Reviewer kiểm tra thay đổi.
3. CI build và tạo artifact evidence.
4. CD chạy test và staging.
5. Người có thẩm quyền phê duyệt production release.
6. CD controller triển khai theo digest và config đã được duyệt.

Tùy quy mô tổ chức, cùng một người có thể giữ nhiều vai trò, nhưng các thao tác nhạy cảm cần policy rõ và audit. Với thay đổi có rủi ro cao, có thể yêu cầu hai người phê duyệt hoặc approval độc lập.

### 3.3. RBAC và ABAC

Attribute-based access control (ABAC) quyết định quyền dựa trên thuộc tính của identity, resource và context. Ví dụ policy có thể cho phép CD controller deploy khi:

- Identity thuộc pipeline đã xác thực.
- Repository nằm trong danh sách được phép.
- Artifact có signature hợp lệ.
- Target là staging hoặc production được chỉ định.
- Release có approval còn hiệu lực.
- Thời điểm nằm trong change window.

RBAC giúp tổ chức quyền theo vai trò; ABAC bổ sung điều kiện theo ngữ cảnh. Nhiều hệ thống kết hợp cả hai. Cú pháp và thứ tự ưu tiên giữa allow/deny tùy policy engine; cần hiểu semantics của nền tảng và kiểm thử quyết định thực tế.

## 4. Giới hạn quyền theo tài nguyên và môi trường

Một quyền được cấp trên toàn account hoặc toàn cluster có thể vượt xa phạm vi cần thiết. Nên giới hạn theo ranh giới quản trị:

- Repository hoặc package namespace.
- Cloud account/project/subscription.
- Region hoặc resource group.
- Kubernetes cluster, namespace và resource type.
- Database/schema/table hoặc stored procedure.
- Secret path hoặc secret identifier.
- Bucket, topic, queue hoặc API audience.
- Môi trường development, test, staging và production.

Ví dụ, CD identity của **orders-api** chỉ cần cập nhật Deployment, Service và ConfigMap trong namespace **orders-production**. Nó không nên có quyền tạo ClusterRole, sửa admission policy hoặc đọc secret của **payments-api**.

### 4.1. Quyền theo môi trường

| Môi trường | Người dùng | CI | CD |
|---|---|---|---|
| Development | Developer có thể triển khai theo quyền cá nhân | Build/test | Deploy service dev |
| Test | Nhóm QA và developer được phân công | Build/test/scan | Deploy vào namespace test |
| Staging | Nhóm release và QA | Đọc evidence | Deploy artifact đã qua gate |
| Production | Operator/approver theo vai trò | Không cần quyền deploy trực tiếp | Deploy bằng identity giới hạn và approval |

Không nên để CI runner tùy ý chọn production target bằng một input không được xác thực. Target cần được ràng buộc với pipeline definition, environment policy và approval.

### 4.2. Tránh quyền wildcard

Các quyền wildcard như *, admin, Owner hoặc quyền quản trị toàn cluster thường cho phép nhiều hành động ngoài nhiệm vụ. Nếu nền tảng bắt buộc một role rộng, cần:

- Xác định lý do kỹ thuật và giới hạn thời gian.
- Tách identity chỉ dùng cho thao tác đó.
- Thêm điều kiện theo resource scope hoặc network.
- Giám sát và audit toàn bộ hành động.
- Đánh giá khả năng thay thế bằng role hẹp hơn.

Không nên sao chép role administrator từ môi trường dev sang production chỉ để pipeline chạy được.

## 5. Danh tính con người và quyền truy cập tạm thời

Quyền của con người thay đổi theo nhiệm vụ, ca trực và thời gian. Việc cấp quyền production cố định cho tất cả thành viên trong nhóm làm tăng bề mặt tấn công và gây khó khăn khi nhân sự đổi vai trò.

### 5.1. Named account và MFA

Mỗi người nên dùng danh tính cá nhân có thể truy vết. Không dùng tài khoản chung cho thao tác production. MFA nên được yêu cầu cho các hành động quản trị hoặc truy cập nhạy cảm theo chính sách tổ chức.

Tài khoản cá nhân hỗ trợ:

- Xác định actor trong audit log.
- Thu hồi quyền khi nhân sự rời nhóm.
- Review quyền theo owner.
- Phân biệt hành động của người dùng với pipeline/workload.

### 5.2. Just-in-time access

Just-in-time (JIT) access cấp quyền khi có nhu cầu và tự hết hạn sau một khoảng thời gian. Ví dụ, on-call có thể yêu cầu quyền đọc log production trong một giờ hoặc quyền restart một workload cụ thể trong cửa sổ xử lý sự cố.

Một quy trình JIT có thể gồm:

1. Người dùng chọn nhiệm vụ và resource scope.
2. Hệ thống xác minh danh tính và MFA.
3. Policy kiểm tra vai trò, incident/change ticket và lý do.
4. Quyền được cấp trong thời hạn ngắn.
5. Hành động được audit.
6. Quyền tự hết hạn và được xác minh đã thu hồi.

JIT giảm quyền thường trực, nhưng cần thiết kế quy trình cấp quyền đủ nhanh cho tình huống vận hành. Với tác vụ không khẩn cấp, approval có thể được yêu cầu; với sự cố nghiêm trọng, có thể dùng break-glass được kiểm soát.

### 5.3. Access review

Định kỳ rà soát:

- Người dùng còn thuộc nhóm và dự án được cấp quyền không?
- Role có còn cần cho nhiệm vụ hiện tại không?
- Quyền production có thời hạn và owner không?
- Có tài khoản không hoạt động hoặc không còn owner không?
- Có quyền trùng lặp hoặc quyền wildcard không?
- Quyền tạm đã hết hạn và được thu hồi chưa?

Việc review nên dựa trên effective permissions và lịch sử sử dụng, không chỉ danh sách role được gán trực tiếp.

## 6. Danh tính máy và CI/CD runner

CI runner thường xử lý source code, dependency và artifact. Nếu runner có quyền production quá rộng, một pull request độc hại hoặc dependency bị xâm nhập có thể sử dụng runner để lấy credential và thay đổi production.

### 6.1. Runner identity riêng

Mỗi pipeline hoặc nhóm nhiệm vụ nên có identity riêng. Cần tách:

- Runner build/test không có quyền production deploy.
- Runner publish chỉ có quyền push vào repository được chỉ định.
- Runner deploy staging có quyền trên staging target.
- Runner deploy production chỉ được kích hoạt bởi workflow và approval hợp lệ.

Nếu runner dùng chung cho nhiều repository hoặc tenant, cần đánh giá nguy cơ dữ liệu và credential còn sót giữa các job. Có thể dùng ephemeral runner hoặc workspace sạch cho job nhạy cảm.

### 6.2. Không cấp production credential cho job không tin cậy

Các pull request từ fork, branch chưa review hoặc workflow có thể chạy code do contributor cung cấp không nên nhận production secret. Cần kiểm tra:

- Trigger nào có quyền truy cập secret?
- Workflow có thể thay đổi script trước khi chạy không?
- Runner có lưu token hoặc file credential sau job không?
- Job có thể truy cập metadata service hoặc host socket không?
- Artifact có được xác minh trước khi CD sử dụng không?

Không dùng việc ẩn secret khỏi log làm biện pháp bảo vệ duy nhất. Code chạy trong job vẫn có thể gửi secret ra network nếu identity được cấp quyền.

### 6.3. Short-lived credential và workload identity federation

Thay vì lưu access key dài hạn trong CI secret store, có thể dùng identity federation để runner nhận credential ngắn hạn sau khi được xác thực bởi issuer tin cậy. Policy cần ràng buộc issuer, subject, audience, repository, workflow hoặc environment theo khả năng nền tảng.

Ưu điểm:

- Giảm thời gian credential có thể bị lạm dụng.
- Giảm nhu cầu lưu secret dài hạn.
- Có thể thu hẹp quyền theo pipeline identity.
- Hỗ trợ audit nguồn phát hành token.

Token ngắn hạn vẫn có thể bị lạm dụng trong thời gian hiệu lực. Vì vậy, cần scope hẹp, audience đúng, thời hạn ngắn và tránh đưa token vào log hoặc artifact.

### 6.4. Bảo vệ runner và build environment

- Cập nhật runner image và toolchain.
- Giới hạn network egress tới nguồn cần thiết.
- Không mount Docker/container runtime socket vào job không cần.
- Không chạy job không tin cậy trên runner đang giữ credential nhạy cảm.
- Dọn workspace và credential sau mỗi job.
- Giới hạn quyền truy cập metadata service của host.
- Pin action/plugin và dependency theo policy.
- Lưu log/audit nhưng không ghi secret value.

## 7. Danh tính workload và quyền của ứng dụng đang chạy

Ứng dụng cần identity để gọi database, object storage, queue, secret manager hoặc API nội bộ. Không nên nhúng credential dùng chung vào image hoặc file cấu hình không được bảo vệ.

### 7.1. Workload identity

Workload identity gắn danh tính với workload đang chạy, ví dụ Kubernetes ServiceAccount, cloud workload identity hoặc identity được cấp bởi service mesh. Nền tảng xác thực workload và cấp token/credential theo policy.

Mỗi service nên có identity riêng. Ví dụ:

- **orders-api** đọc secret database của orders.
- **invoice-worker** đọc message từ queue invoice và ghi kết quả vào storage invoice.
- **catalog-api** chỉ đọc catalog database và cache.

Nếu mọi workload dùng cùng một service account có quyền rộng, một container bị xâm nhập có thể truy cập tài nguyên của các service khác.

### 7.2. Quyền trong Kubernetes

Kubernetes RBAC thường dùng:

- **Role:** quyền trong một namespace.
- **ClusterRole:** quyền ở phạm vi cluster hoặc có thể được bind vào namespace.
- **RoleBinding:** gắn role vào subject trong namespace.
- **ClusterRoleBinding:** gắn ClusterRole ở phạm vi cluster.
- **ServiceAccount:** danh tính cho workload trong cluster.

Ví dụ Role chỉ cho phép đọc và cập nhật Deployment trong một namespace:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-deployer
  namespace: orders-production
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch", "patch", "update"]
~~~

Đây là ví dụ minh họa. Cần bổ sung resource và verb đúng theo công cụ deploy thực tế; không cấp thêm quyền chỉ để khắc phục lỗi mà chưa hiểu nguyên nhân.

Một quyền tưởng như hẹp vẫn có thể dẫn đến leo thang đặc quyền. Ví dụ, quyền tạo Pod có thể cho phép chọn ServiceAccount mạnh hoặc mount Secret mà người tạo Pod không được đọc trực tiếp, tùy cấu hình cluster và policy. Cần đánh giá quyền gián tiếp và dùng admission policy để giới hạn service account, volume, host namespace, privileged container và image source.

### 7.3. Tắt hoặc giới hạn service account token không cần thiết

Workload không gọi Kubernetes API thường không cần token tự động mount. Có thể tắt automount hoặc chỉ cấp token cho workload cần, với audience và thời hạn phù hợp nếu nền tảng hỗ trợ. Điều này giảm khả năng token bị lấy từ container rồi dùng để gọi API.

### 7.4. Secret access theo workload

Nếu workload cần secret, chỉ cấp quyền đọc đúng secret hoặc secret path. Không cấp quyền liệt kê và đọc toàn bộ secret store nếu không cần. Nên dùng secret manager, CSI integration hoặc cơ chế cấp secret runtime được nền tảng hỗ trợ.

Không đưa secret vào:

- Container image layer.
- Source repository.
- Helm values hoặc manifest công khai.
- Log, trace hoặc error message.
- Build artifact hoặc SBOM.
- Environment variable được dump ra diagnostics không kiểm soát.

## 8. Service-to-service authorization

Trong kiến trúc nhiều service, mỗi service cần xác minh danh tính của service gọi đến và kiểm tra quyền đối với hành động được yêu cầu.

### 8.1. mTLS và workload identity

Mutual TLS (mTLS) cho phép hai phía xác thực certificate của nhau trong quá trình thiết lập kết nối. Nó có thể chứng minh danh tính workload ở lớp kết nối khi certificate được cấp và kiểm tra theo trust policy phù hợp.

mTLS không tự quyết định service A được phép gọi endpoint nào của service B. Ứng dụng hoặc policy layer vẫn cần authorization theo identity, method, route và resource.

### 8.2. Token audience và scope

Nếu dùng token bearer, cần kiểm tra:

- Issuer có được tin cậy không?
- Audience có đúng service nhận không?
- Subject/workload identity có được phép không?
- Scope hoặc role có đủ hẹp không?
- Token còn hạn và chưa bị thu hồi theo cơ chế hệ thống không?

Không dùng một token audience rộng cho nhiều service nếu có thể cấp token riêng theo đích. Service không nên chấp nhận token chỉ vì chữ ký hợp lệ mà không kiểm tra issuer, audience và quyền.

### 8.3. Network policy không thay thế authorization

Network policy giúp giới hạn workload nào có thể kết nối đến workload hoặc endpoint khác. Tuy nhiên, cho phép kết nối mạng không có nghĩa request được phép thực hiện mọi thao tác. Cần kết hợp network segmentation, authentication và application-level authorization.

## 9. Quản lý secret và vòng đời credential

Credential là password, API key, token, certificate private key hoặc thông tin xác thực khác. Least privilege cần đi cùng quản lý vòng đời credential.

### 9.1. Ưu tiên credential ngắn hạn

Khi nền tảng hỗ trợ, dùng token hoặc certificate ngắn hạn được cấp theo workload identity. Credential ngắn hạn giảm cửa sổ lạm dụng nếu bị lộ. Với credential dài hạn không thể thay thế, cần scope hẹp, lưu trong secret manager, có owner và rotation schedule.

### 9.2. Rotation không được làm gián đoạn rollout

Một kế hoạch rotation nên:

1. Tạo credential mới với quyền và scope đã xác minh.
2. Cập nhật secret manager hoặc identity provider.
3. Cho workload mới dùng credential mới.
4. Xác minh authentication và authorization thành công.
5. Thu hồi credential cũ sau khi không còn consumer.
6. Theo dõi lỗi truy cập sau rotation.

Với certificate hoặc key ký cookie, có thể cần giai đoạn overlap để phiên bản cũ và mới cùng xác minh. Quy tắc giữ key cũ phải dựa trên TTL và rollback window, đồng thời có quy trình thu hồi khẩn cấp nếu key bị lộ.

### 9.3. Phát hiện và xử lý credential bị lộ

- Thu hồi hoặc rotate credential theo mức độ ảnh hưởng.
- Xác định identity, resource scope và thời gian có thể bị truy cập.
- Kiểm tra audit log và network activity.
- Xác minh có dữ liệu bị đọc, thay đổi hoặc exfiltrate không.
- Cấp lại quyền theo scope hẹp hơn.
- Xóa credential khỏi log/artifact/repository theo quy trình.
- Ghi incident record và cập nhật secret scanning/policy.

Xóa secret khỏi source history không tự thu hồi credential đã lộ. Phải rotate hoặc revoke tại hệ thống phát hành credential.

## 10. Break-glass và quyền khẩn cấp

Một số sự cố cần thao tác ngoài quyền thường ngày. Break-glass là cơ chế cấp quyền khẩn cấp có kiểm soát, không phải tài khoản admin dùng hàng ngày.

Một cơ chế break-glass nên có:

- Identity riêng, không dùng chung cho nhiều người.
- MFA hoặc bước xác minh mạnh.
- Lý do và incident/change reference.
- Phạm vi quyền được định nghĩa trước.
- Thời hạn ngắn và tự động hết hạn nếu có thể.
- Audit đầy đủ và cảnh báo khi sử dụng.
- Review sau sự cố bởi người độc lập.
- Quy trình thu hồi và đổi credential nếu có dấu hiệu lộ.

Không nên đặt password break-glass trong wiki hoặc file cấu hình chung. Nếu cần giữ credential khẩn cấp offline, phải có quy trình lưu giữ, truy cập và kiểm kê được kiểm soát.

## 11. Audit và khả năng truy vết

Một hệ thống least privilege cần trả lời được: ai hoặc workload nào đã làm gì, ở đâu, khi nào, theo release nào và dựa trên quyền nào.

Audit event nên ghi:

- Actor identity và loại identity (human, CI, CD, workload).
- Action/API verb.
- Resource và environment.
- Timestamp và request/correlation ID.
- Source pipeline, workflow hoặc session.
- Approval/change/incident reference nếu có.
- Policy decision hoặc role liên quan khi nền tảng cung cấp.
- Kết quả thành công/thất bại.

Không ghi token, password, private key hoặc secret value vào audit log. Log cần được bảo vệ khỏi sửa/xóa bởi chính identity có quyền deploy. Có thể gửi audit đến hệ thống lưu trữ tập trung với quyền ghi tách biệt và retention phù hợp.

### 11.1. Theo dõi hành vi bất thường

Một số dấu hiệu cần điều tra:

- CI runner truy cập production secret ngoài workflow deploy.
- Service account gọi API không thuộc dependency đã khai báo.
- Developer thay đổi IAM role hoặc ClusterRole không có approval.
- Credential dùng ngoài thời gian hoặc region dự kiến.
- Một identity đọc số lượng lớn secret hoặc artifact không liên quan.
- Deployment job thay đổi resource ngoài namespace/service của nó.
- Break-glass được sử dụng nhưng không có incident record.

Alert cần có owner và quy trình phản hồi. Một cảnh báo không được xử lý có thể tạo cảm giác kiểm soát nhưng không giảm rủi ro thực tế.

## 12. Policy as code và kiểm tra quyền trước triển khai

Policy as code mô tả các điều kiện bảo mật dưới dạng có thể kiểm thử và tự động thực thi. Có thể dùng policy engine của cloud, Kubernetes admission, CI policy check hoặc hệ thống authorization tập trung.

### 12.1. Các điều kiện có thể kiểm tra

- Workload phải dùng ServiceAccount được phê duyệt.
- Container không chạy privileged nếu không có ngoại lệ.
- Không mount hostPath hoặc host socket ngoài policy.
- Image phải đến từ registry được phép và có digest.
- Deployment identity chỉ cập nhật resource trong scope.
- Production release phải có approval.
- Secret reference phải trỏ đến secret thuộc đúng môi trường.
- Service-to-service call phải có identity và scope phù hợp.
- Role mới không được cấp quyền wildcard hoặc quyền quản trị ngoài quy trình.

### 12.2. Kiểm tra trước và sau deploy

Pre-deployment policy kiểm tra manifest, role, secret reference và approval trước khi apply. Post-deployment verification kiểm tra actual state, effective permissions và workload identity thực tế.

Một manifest đạt policy không đảm bảo runtime an toàn nếu:

- Cluster role binding khác với bản đã review.
- Admission controller không hoạt động.
- Workload nhận token ngoài dự kiến.
- Secret được mount qua một đường khác.
- Người vận hành sửa quyền trực tiếp sau deployment.

Vì vậy, cần đối chiếu desired state và actual state, đồng thời audit thay đổi quyền sau phát hành.

## 13. Ví dụ: tách quyền CI, CD và runtime cho orders-api

Giả sử một nhóm triển khai **orders-api** lên Kubernetes và dùng database, queue cùng secret manager.

**CI build identity**

- Đọc repository **orders-api**.
- Đọc dependency từ package registry.
- Push image vào repository **platform/orders-api**.
- Ghi build provenance và SBOM.
- Không có quyền vào cluster production hoặc database production.

**CD production identity**

- Pull image theo digest.
- Đọc release manifest và config revision được phê duyệt.
- Cập nhật Deployment và Service trong namespace **orders-production**.
- Đọc rollout status và Pod state cần thiết.
- Không được tạo ClusterRole, sửa node pool hoặc đọc secret của service khác.

**Runtime identity**

- Đọc secret database của orders-api.
- Kết nối database với database role chỉ có quyền cần cho nghiệp vụ.
- Consume queue orders nếu service cần.
- Gọi API shipping với token có audience và scope phù hợp.
- Không có quyền push image hoặc sửa Kubernetes resource.

**Human approver/operator**

- Reviewer kiểm tra code và release evidence.
- Approver phê duyệt digest và target production.
- On-call nhận JIT permission khi cần xử lý sự cố.
- Break-glass chỉ dùng cho tình huống khẩn cấp, có audit và review sau sự cố.

Nếu CI runner bị xâm nhập, quyền của nó không cho phép sửa production workload hoặc đọc database credential. Nếu **orders-api** bị xâm nhập, runtime identity chỉ giới hạn thiệt hại trong các dependency mà service thực sự cần.

## 14. Những lỗi thường gặp khi phân quyền triển khai

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Dùng chung admin credential cho CI/CD/runtime | Một điểm lộ credential ảnh hưởng toàn hệ thống | Tách identity theo nhiệm vụ |
| Cấp Owner hoặc cluster-admin cho deploy bot | Pipeline có thể sửa tài nguyên ngoài scope | Role hẹp theo namespace/resource/verb |
| Dùng tài khoản con người chung | Không truy vết được actor | Named account và identity riêng |
| Lưu access key dài hạn trong CI secret | Credential có thể bị lấy và dùng lâu dài | Federation và short-lived token |
| Fork/PR không tin cậy được đọc production secret | Code độc hại có thể exfiltrate credential | Tách workflow và runner, không cấp secret cho job không tin cậy |
| Mọi workload dùng cùng ServiceAccount | Một service bị xâm nhập có thể truy cập tài nguyên của service khác | ServiceAccount riêng theo workload |
| Cấp quyền đọc toàn bộ secret store | Lộ bí mật ngoài nhiệm vụ | Secret scope theo path/resource |
| Chỉ dùng network policy | Request được kết nối nhưng có thể vượt quyền nghiệp vụ | Kết hợp mTLS/token và authorization |
| Role không có owner hoặc ngày review | Quyền tồn tại lâu sau khi không còn cần | Access review và expiry |
| Break-glass dùng hàng ngày | Mất khả năng phân biệt thao tác khẩn cấp | Quy trình JIT và audit riêng |
| Chỉ kiểm tra manifest, không kiểm tra actual state | Quyền thực tế có thể drift sau deploy | Post-deploy permission verification |
| Rotation không có overlap plan | Workload cũ bị mất quyền đột ngột | Rotation theo giai đoạn và kiểm tra consumer |

## 15. Checklist least privilege cho release

### Human identities

- [ ] Mỗi người dùng thao tác bằng danh tính cá nhân.
- [ ] MFA được áp dụng cho quyền nhạy cảm theo policy.
- [ ] Developer, reviewer, approver và operator có vai trò rõ.
- [ ] Production access có scope, owner và thời hạn.
- [ ] Quyền JIT và break-glass có audit, expiry và review.
- [ ] Access review đã kiểm tra effective permissions.

### CI/CD identities

- [ ] CI build, artifact publish và CD deploy dùng identity riêng.
- [ ] Runner không tin cậy không nhận production credential.
- [ ] Token ngắn hạn/federation được dùng khi nền tảng hỗ trợ.
- [ ] CD chỉ deploy đúng service, namespace và environment.
- [ ] Approval gắn với artifact digest, target và release plan.
- [ ] Runner workspace, token và credential được dọn sau job.

### Runtime workloads

- [ ] Mỗi workload có ServiceAccount/workload identity riêng.
- [ ] Chỉ cấp quyền tới dependency cần thiết.
- [ ] Secret được đọc theo resource/path cụ thể.
- [ ] Service-to-service call xác thực identity, audience và scope.
- [ ] Workload không cần Kubernetes API không nhận token không cần thiết.
- [ ] Network egress và admission policy được giới hạn.

### Audit và vận hành

- [ ] Quyền được gán có owner, mục đích và thời hạn review.
- [ ] Audit log ghi actor, action, resource, target và kết quả.
- [ ] Audit log không chứa secret value.
- [ ] Có cảnh báo cho privilege escalation và truy cập bất thường.
- [ ] Policy được kiểm tra trước deploy và actual state được xác minh sau deploy.
- [ ] Credential rotation và incident revoke đã được diễn tập.

## 16. Đo lường hiệu quả quản lý quyền

Một số chỉ số giúp đánh giá mức độ áp dụng least privilege:

- **Standing privilege count:** số identity có quyền production thường trực.
- **Overprivileged identity count:** số identity có quyền vượt quá nhiệm vụ được xác định.
- **JIT access ratio:** tỷ lệ truy cập nhạy cảm được cấp tạm thời.
- **Credential age:** tuổi của credential dài hạn còn tồn tại.
- **Workload identity coverage:** tỷ lệ workload dùng identity riêng thay vì secret dùng chung.
- **Access review completion:** tỷ lệ quyền được owner rà soát đúng hạn.
- **Stale permission count:** số quyền hết nhu cầu nhưng chưa thu hồi.
- **Privilege escalation events:** số lần thay đổi role/policy có mức đặc quyền cao.
- **Audit coverage:** tỷ lệ thao tác nhạy cảm có event truy vết đầy đủ.
- **Policy violation rate:** số lần release hoặc workload vi phạm policy.

Không nên tối ưu bằng cách giảm số quyền đến mức workload không thể vận hành hoặc sự cố không thể xử lý. Mục tiêu là quyền vừa đủ, có thể giải thích và được cấp theo quy trình. Các ngoại lệ cần có lý do, owner, thời hạn và biện pháp giám sát.

## 17. Kết luận

Least privilege cần được áp dụng cho cả con người, CI/CD runner và ứng dụng đang chạy. Danh tính phải được tách theo nhiệm vụ; quyền phải giới hạn theo action, resource, environment và thời gian. RBAC cung cấp vai trò, ABAC bổ sung điều kiện theo ngữ cảnh; workload identity và credential ngắn hạn giảm phụ thuộc vào secret dài hạn.

Trong quy trình triển khai, CI chỉ cần quyền build và publish artifact; CD chỉ cần quyền promote và cập nhật tài nguyên được giao; runtime chỉ cần quyền truy cập dependency phục vụ nghiệp vụ. Quyền production của con người nên được cấp theo vai trò hoặc JIT, còn break-glass cần thời hạn và audit. Kết hợp policy as code, kiểm tra effective permissions, secret lifecycle và audit giúp giảm phạm vi tác động khi một identity bị xâm nhập và giữ mỗi release có thể truy vết.
