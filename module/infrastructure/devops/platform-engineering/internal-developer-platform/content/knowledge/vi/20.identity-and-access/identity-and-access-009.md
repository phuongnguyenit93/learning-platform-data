# Quản lý danh tính workload và thông tin xác thực ngắn hạn khi phù hợp

## 1. Vì sao ứng dụng cần danh tính riêng?

Trong Internal Developer Platform (IDP), một dịch vụ có thể cần đọc database, gửi message, lấy cấu hình, tải artifact hoặc gọi API của hệ thống khác. Những thao tác này cần xác thực để hệ thống đích biết ai đang kết nối và cần phân quyền để quyết định hành động nào được phép.

Một cách triển khai cũ là tạo access key hoặc password dài hạn, lưu trong secret store rồi đưa vào biến môi trường của ứng dụng. Cách này có thể hoạt động, nhưng tạo thêm công việc cấp phát, phân phối, xoay vòng và thu hồi. Nếu credential bị sao chép vào log, image, file cấu hình hoặc máy của developer, phạm vi ảnh hưởng có thể kéo dài cho tới khi credential được phát hiện và thu hồi.

**Workload identity** cung cấp danh tính cho phần mềm đang chạy, chẳng hạn một pod, service, job hoặc pipeline. Workload chứng minh danh tính với hệ thống cấp quyền và nhận credential có thời hạn hoặc chứng thư ngắn hạn khi cần. Nhờ vậy, ứng dụng có thể xác thực mà không phải mang theo một khóa bí mật tĩnh được chia sẻ lâu dài.

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, IDP nên cung cấp cơ chế đăng ký, cấp, ràng buộc và thu hồi workload identity như một capability dùng chung. Credential ngắn hạn là lựa chọn ưu tiên khi hệ thống đích hỗ trợ federation, token exchange hoặc certificate issuance. Một số hệ thống cũ vẫn cần secret tĩnh; khi đó cần quản lý vòng đời và giới hạn rủi ro rõ ràng.

## 2. Phân biệt human identity và workload identity

Human identity đại diện cho một người dùng đang tương tác với portal, CLI hoặc hệ thống vận hành. Workload identity đại diện cho một tiến trình hoặc workload đang thực hiện công việc tự động.

| Khía cạnh | Human identity | Workload identity |
|---|---|---|
| Chủ thể | Developer, operator, approver | Service, pod, job, task, pipeline hoặc agent |
| Cách xác thực | SSO, MFA, session hoặc user token | Platform-issued identity, OIDC federation, certificate hoặc workload token |
| Vòng đời | Gắn với tài khoản và trạng thái nhân sự | Gắn với deployment, workload, namespace, service hoặc pipeline |
| Quyền | Hành động con người được phép thực hiện | Quyền runtime tối thiểu để hoàn thành chức năng |
| Thời hạn | Session/token theo chính sách người dùng | Credential thường ngắn hạn và được tự động gia hạn |
| Audit | Ai yêu cầu, phê duyệt hoặc thao tác | Workload nào đã gọi API hoặc truy cập tài nguyên |

Không nên dùng access token của developer làm credential cố định cho ứng dụng. Khi developer rời nhóm hoặc token hết hạn, ứng dụng sẽ gặp lỗi; ngược lại, token người dùng có thể mang quyền rộng hơn nhu cầu runtime.

Pipeline identity cũng cần được phân biệt với workload identity của ứng dụng. CI/CD có thể cần quyền đọc source, publish artifact và deploy; ứng dụng đang chạy có thể chỉ cần đọc một database hoặc gửi message. Hai identity này không nên dùng chung quyền.

## 3. Các thành phần của workload identity

Một mô hình workload identity thường có các thành phần:

- **Workload:** tiến trình cần truy cập tài nguyên.
- **Identity issuer:** thành phần phát hành assertion, token hoặc certificate để chứng minh workload.
- **Trust configuration:** quy định issuer nào được tin cậy và điều kiện subject/audience nào hợp lệ.
- **Credential broker hoặc token exchange service:** xác minh identity ban đầu và đổi nó lấy credential dành cho hệ thống đích.
- **Resource server:** API, database, object storage hoặc broker kiểm tra credential và áp dụng quyền.
- **Policy/authorization layer:** xác định workload được phép thực hiện hành động nào trên tài nguyên nào.
- **Audit and lifecycle service:** ghi nhận việc cấp, sử dụng, gia hạn, thu hồi và thay đổi quyền.

Quy trình cần xác định rõ identity được chứng minh bằng gì, ai phát hành, hệ thống nào tin cậy issuer đó, token được dùng cho audience nào và quyền được gán ở đâu. Một token hợp lệ chứng minh danh tính không tự động có nghĩa workload được quyền truy cập mọi tài nguyên.

## 4. Định danh workload ổn định và có phạm vi

Workload identity cần biểu diễn được service, môi trường và phạm vi vận hành. Một danh tính chung như `application` hoặc `default` không đủ để phân biệt các dịch vụ và có thể khiến quyền bị chia sẻ ngoài ý muốn.

Một định danh có thể dựa trên các thuộc tính:

- Tổ chức hoặc tenant.
- Project hoặc namespace.
- Service/component.
- Environment như development, staging hoặc production.
- Loại workload như API, worker, scheduled job hoặc pipeline.
- Workload instance hoặc deployment khi cần phân biệt phiên chạy.

Ví dụ định danh khái niệm:

```text
platform://commerce/production/order-status-api
platform://commerce/development/order-event-worker
platform://commerce/ci/order-status-api/deploy
```

Đây chỉ là quy ước minh họa. IDP cần chọn một namespace identity ổn định, có owner và tránh dùng giá trị dễ thay đổi như pod IP hoặc tên replica làm danh tính chính. Có thể gắn thêm thuộc tính instance vào assertion để xác định phiên chạy cụ thể.

Một service có thể có identity riêng cho từng môi trường. Nhờ vậy, credential của `order-status-api` development không thể được dùng để truy cập database production chỉ vì tên ứng dụng giống nhau.

## 5. Credential ngắn hạn và các hình thức phổ biến

Credential ngắn hạn có thời điểm hết hạn rõ ràng, được cấp theo nhu cầu và có thể tự động làm mới bằng cách chứng minh lại workload identity.

| Hình thức | Cách dùng | Điểm cần chú ý |
|---|---|---|
| OAuth 2.0 access token | Gửi bearer token tới API resource server | Giới hạn audience, scope, thời hạn và cách lưu trong process |
| OIDC ID token/assertion | Chứng minh subject và issuer trong quy trình federation | Không nhầm ID token dùng cho identity với access token dùng để gọi API |
| Signed workload assertion | Workload chứng minh danh tính với token broker | Cần kiểm tra chữ ký, issuer, subject, audience, expiry và replay protection |
| X.509 short-lived certificate | Xác thực TLS/mTLS giữa workload và service | Cần tự động gia hạn, trust bundle và xử lý certificate rotation |
| Cloud provider temporary credential | Token/session credential đổi từ workload identity | Phải giới hạn role, resource, region và session duration |
| Database short-lived credential | Credential tạm thời hoặc IAM authentication cho database | Driver/connection pool cần xử lý expiry và tạo kết nối mới |

Không phải mọi giao thức đều hỗ trợ credential ngắn hạn. Nếu resource server chỉ hỗ trợ password hoặc key dài hạn, có thể dùng secret manager với rotation tự động hoặc một proxy/broker có khả năng đổi identity. Việc bổ sung một lớp trung gian chỉ hợp lý khi có lợi ích bảo mật và vận hành rõ ràng.

## 6. Federation và token exchange

Federation cho phép một hệ thống tin cậy identity do issuer khác phát hành sau khi kiểm tra các điều kiện đã cấu hình. Workload không cần lưu cloud access key dài hạn; thay vào đó, nó trình bày assertion được nền tảng phát hành hoặc ký, rồi đổi assertion lấy credential có scope giới hạn.

Luồng khái niệm:

1. Workload chạy trong môi trường đã được platform xác thực.
2. Workload nhận identity assertion có issuer, subject, audience và thời hạn.
3. Workload gửi assertion tới token broker hoặc security token service.
4. Broker xác minh chữ ký, issuer, subject, audience, expiry và trust policy.
5. Broker đổi assertion lấy credential của resource server với role/scope được phép.
6. Workload dùng credential ngắn hạn để gọi API hoặc kết nối tài nguyên.
7. Khi credential gần hết hạn, workload yêu cầu cấp mới bằng identity assertion còn hợp lệ.

```mermaid
sequenceDiagram
    participant W as Workload
    participant I as Identity issuer
    participant B as Token broker / STS
    participant R as Resource server
    W->>I: Request workload assertion
    I-->>W: Signed assertion (sub, aud, exp)
    W->>B: Exchange assertion
    B->>B: Verify issuer, signature, subject, audience, expiry and policy
    B-->>W: Short-lived access credential
    W->>R: API request with credential
    R->>R: Authenticate and authorize scope
    R-->>W: Response
    Note over W,B: Renew before expiry using a fresh assertion
```

Federation cần có trust relationship cụ thể. Không nên tin mọi token được ký bởi một issuer chỉ vì chữ ký hợp lệ; phải kiểm tra đúng issuer, audience và subject pattern của workload được phép.

## 7. Các claim quan trọng trong token

Token/assertion thường chứa claim để resource server hoặc broker xác minh ngữ cảnh.

| Claim | Ý nghĩa | Kiểm tra cần thiết |
|---|---|---|
| `iss` | Issuer phát hành token | Có nằm trong trust configuration không? |
| `sub` | Subject được định danh | Có đúng workload/project/environment mong đợi không? |
| `aud` | Audience dự định nhận token | Có khớp resource server hoặc token broker không? |
| `exp` | Thời điểm hết hạn | Token còn hiệu lực không? |
| `iat` | Thời điểm phát hành | Có hợp lý và nằm trong giới hạn clock skew không? |
| `nbf` | Thời điểm token bắt đầu hợp lệ | Đã tới thời điểm được phép sử dụng chưa? |
| `jti` | Token identifier nếu có | Có hỗ trợ phát hiện replay hoặc duplicate không? |
| `scope`/`roles` | Quyền được cấp | Có đúng mức tối thiểu cho thao tác không? |

`audience` đặc biệt quan trọng. Nếu token dành cho token broker bị chấp nhận trực tiếp bởi một API khác, token có thể bị dùng sai mục đích. Resource server cần kiểm tra audience của chính nó; broker cần kiểm tra audience dành cho broker trước khi exchange.

Không nên đưa secret, dữ liệu cá nhân hoặc thông tin không cần thiết vào claim. Token thường được chuyển qua nhiều thành phần và có thể xuất hiện trong log nếu ứng dụng cấu hình sai.

## 8. Áp dụng workload identity trong Kubernetes

Trong Kubernetes, pod thường chạy dưới một ServiceAccount. Token ServiceAccount có thể được project vào pod với audience và thời hạn phù hợp, thay vì dùng token tĩnh không giới hạn trong mọi workload.

Các nguyên tắc triển khai:

- Tạo ServiceAccount riêng cho workload cần identity.
- Không dùng `default` ServiceAccount cho mọi ứng dụng.
- Tắt tự động mount token nếu workload không cần gọi Kubernetes API.
- Khi cần token, dùng projected ServiceAccount token với audience phù hợp.
- Cấu hình cloud federation để chỉ tin issuer của cluster và subject/namespace/service account được chỉ định.
- Giới hạn RBAC trong cluster và quyền cloud độc lập; token ServiceAccount không nên mặc nhiên có quyền quản trị cluster.
- Gắn identity với environment và workload owner để audit.

Ví dụ pod dùng ServiceAccount riêng:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-status-api
  namespace: commerce-production
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-status-api
  namespace: commerce-production
spec:
  replicas: 2
  selector:
    matchLabels:
      app: order-status-api
  template:
    metadata:
      labels:
        app: order-status-api
    spec:
      serviceAccountName: order-status-api
      containers:
        - name: app
          image: registry.example/commerce/order-status-api:2.4.1
          volumeMounts:
            - name: workload-identity-token
              mountPath: /var/run/secrets/workload-identity
              readOnly: true
      volumes:
        - name: workload-identity-token
          projected:
            sources:
              - serviceAccountToken:
                  audience: sts.example.com
                  expirationSeconds: 3600
                  path: token
```

Ví dụ này tắt tự động mount token mặc định rồi project riêng một token có audience dành cho STS; nó chỉ tạo bằng chứng identity gắn với ServiceAccount, chưa tự cấp quyền tới cloud resource. Cần cấu hình federation/role binding ở nền tảng cloud và chỉ cho phép subject tương ứng. Giá trị audience và thời hạn phải khớp với trust configuration của broker. Nếu ứng dụng cần gọi Kubernetes API, hãy cấp một token có audience phù hợp riêng và RBAC tối thiểu thay vì dùng token dành cho STS hoặc bật quyền rộng.

## 9. Workload identity với cloud provider và hệ thống bên ngoài

Các cloud provider có thể hỗ trợ federation từ OIDC issuer hoặc identity của compute platform. Một workload trong cluster hoặc compute service có thể đổi assertion lấy temporary role credentials.

Ví dụ, `order-status-api` production cần đọc secret reference và truy cập database. IDP liên kết service account với cloud role chỉ cho phép đọc secret có tên tương ứng và kết nối database qua cơ chế IAM authentication. Workload không có access key quản trị lưu trong environment variable.

Khi cấu hình federation:

- Chỉ định issuer chính xác và xác minh discovery/JWKS hoặc trust key.
- Giới hạn subject theo namespace, service account, repository hoặc pipeline identity.
- Giới hạn audience để token chỉ dùng trong đúng luồng exchange.
- Gán role có scope nhỏ nhất, tránh wildcard resource và quyền quản trị.
- Tách role development, staging và production.
- Giới hạn thời hạn session và cách refresh.
- Ghi audit cho token exchange và resource access.
- Có quy trình thu hồi trust relationship khi cluster, repository hoặc service bị retire.

Không nên tin toàn bộ repository hoặc namespace nếu nhiều nhóm không cùng mức độ tin cậy. Trust condition cần gắn với identity và ownership mà tổ chức thực sự kiểm soát.

## 10. Workload identity cho CI/CD và automation

Pipeline cần quyền để checkout source, tải dependency, publish artifact hoặc triển khai. Một mô hình phổ biến là CI platform phát hành OIDC token cho job; cloud hoặc artifact registry xác minh token theo repository, branch, environment và workflow identity.

Ví dụ điều kiện trust có thể giới hạn:

- Repository thuộc tổ chức được phép.
- Workflow chạy từ nhánh đã bảo vệ hoặc release tag hợp lệ.
- Environment là staging hoặc production tương ứng.
- Job đang chạy đúng workflow được phê duyệt.
- Audience khớp token broker hoặc cloud STS.

Không cấp quyền production chỉ dựa trên tên repository. Cần kiểm tra branch protection, approval và workflow identity; nếu người dùng có thể sửa workflow để lấy token production, trust policy quá rộng sẽ không bảo vệ được deployment.

Pipeline identity nên tách theo hành động. Build job cần quyền đọc source và publish artifact; deploy job cần quyền triển khai vào một môi trường cụ thể. Không truyền credential của deploy job sang các bước chạy code từ pull request không tin cậy.

## 11. Authorization: identity không đồng nghĩa với quyền

Authentication xác minh workload là ai. Authorization quyết định workload được làm gì. Hai bước cần tách biệt để tránh cấp quyền quá rộng chỉ vì workload có identity hợp lệ.

Quyền có thể được mô hình hóa theo:

- Subject: workload identity.
- Action: `read`, `write`, `publish`, `consume`, `deploy` hoặc hành động cụ thể khác.
- Resource: database, topic, bucket, secret hoặc API.
- Context: environment, region, data classification, thời gian và trạng thái approval.

Ví dụ, `order-status-api-production` có thể đọc database `orders-production` và ghi log vào telemetry endpoint, nhưng không được đọc database của `billing-service` hoặc tạo IAM role. Quyền cần gắn với tài nguyên cụ thể và được rà soát khi dependency thay đổi.

Nên ưu tiên scope hoặc role nhỏ, có owner và thời hạn. Tránh dùng một role `platform-admin` cho mọi workload hoặc cấp quyền `*` chỉ để tránh lỗi permission trong quá trình onboarding.

## 12. Credential rotation, renewal và revocation

Credential ngắn hạn giảm thời gian một credential bị lộ có thể được sử dụng, nhưng không loại bỏ nhu cầu quản lý vòng đời.

### 12.1. Renewal trước khi hết hạn

Workload nên làm mới credential trước thời điểm hết hạn với một khoảng đệm đủ cho network latency, clock skew và retry. Ứng dụng cần xử lý token refresh đồng thời an toàn để nhiều request không cùng tạo hàng loạt token mới.

Credential provider hoặc SDK có thể cache credential trong bộ nhớ và làm mới khi gần hết hạn. Cache cần giới hạn theo audience, scope và workload identity; không chia sẻ token giữa service hoặc environment khác nhau.

### 12.2. Xử lý credential hết hạn

Khi resource server trả lỗi token hết hạn, client cần lấy credential mới theo cơ chế identity hợp lệ rồi retry thao tác nếu an toàn. Không retry vô hạn với cùng token. Với request có side effect, cần idempotency hoặc kiểm tra kết quả trước khi gửi lại.

### 12.3. Revocation khi workload bị xâm phạm

Khi phát hiện workload bị xâm phạm, đội vận hành có thể cần:

1. Dừng hoặc cô lập workload.
2. Thu hồi trust binding hoặc role assignment.
3. Vô hiệu hóa token/certificate nếu hệ thống hỗ trợ; nếu không, giảm thời hạn còn hiệu lực và chặn ở resource server.
4. Xoay secret tĩnh liên quan và kiểm tra nơi credential đã được sử dụng.
5. Xác minh log truy cập, token exchange và hành động đã thực hiện.
6. Tạo identity mới sau khi image/config được làm sạch.

JWT tự chứa thường không thể bị thu hồi tức thời ở mọi nơi nếu resource server không kiểm tra revocation. Vì vậy, thời hạn ngắn, audience chặt, scope nhỏ và khả năng disable identity ở gateway/resource server đều quan trọng.

### 12.4. Không có một TTL phù hợp cho mọi trường hợp

Thời hạn credential cần cân bằng giữa bảo mật, khả năng vận hành và đặc tính hệ thống. Token cho API nội bộ có thể có TTL ngắn; certificate mTLS có thể có vòng đời khác; database session có thể phụ thuộc khả năng refresh của driver. Hãy chọn TTL theo threat model, khả năng cấp mới, clock skew, availability của issuer và thời gian phục hồi khi issuer gián đoạn.

## 13. Secret manager khi chưa thể dùng credential ngắn hạn

Một số database, SaaS hoặc hệ thống cũ chưa hỗ trợ federation hay IAM authentication. Trong trường hợp này, secret manager vẫn là nơi phù hợp để lưu và phân phối credential.

Các yêu cầu tối thiểu:

- Secret có owner, resource scope và mục đích sử dụng rõ.
- Mỗi workload hoặc nhóm workload có secret riêng, tránh chia sẻ password giữa nhiều service.
- Secret được cấp lúc runtime qua identity đã xác thực, không đóng gói vào image hoặc repository.
- Rotation được tự động hóa khi hệ thống hỗ trợ; ứng dụng có thể tải giá trị mới mà không cần build lại.
- Secret cũ được thu hồi sau khi consumer chuyển sang giá trị mới.
- Truy cập secret được audit và giới hạn theo service/environment.
- Có quy trình khẩn cấp khi secret bị lộ.

Nếu cần lưu secret tĩnh, không nên gọi nó là workload identity. Đó là credential được quản lý bởi secret lifecycle; cần theo dõi rõ rủi ro và kế hoạch chuyển sang phương thức ngắn hạn khi hệ thống đích hỗ trợ.

## 14. Bảo vệ workload identity khỏi bị đánh cắp hoặc sử dụng sai

Workload identity là một tài sản bảo mật. Nếu attacker chiếm được quyền chạy code trong workload hoặc đọc được token, họ có thể hành động dưới danh tính đó trong phạm vi quyền được cấp.

Các rủi ro và biện pháp giảm thiểu:

| Rủi ro | Ví dụ | Biện pháp |
|---|---|---|
| Token theft | Token bị ghi vào log hoặc đọc từ filesystem | Hạn chế quyền đọc, tránh log token, dùng token ngắn hạn và lưu trong memory khi phù hợp |
| Audience confusion | Token dành cho broker bị API khác chấp nhận | Kiểm tra `aud` ở cả broker và resource server |
| Overprivileged identity | Workload có quyền admin hoặc wildcard | Least privilege, resource-scoped role và review định kỳ |
| Shared identity | Nhiều service dùng chung ServiceAccount | Identity riêng theo workload/environment |
| Issuer trust quá rộng | Tin mọi subject từ một cluster hoặc repository | Giới hạn issuer, subject, audience và environment |
| Replay | Assertion bị gửi lại trong thời hạn hiệu lực | TTL ngắn, `jti`/nonce hoặc cơ chế chống replay nếu giao thức hỗ trợ |
| SSRF/metadata abuse | Ứng dụng bị dụ gọi metadata endpoint để lấy credential | Bảo vệ metadata endpoint, giới hạn network và ràng buộc token với workload |
| Compromised image | Image độc hại sử dụng identity hợp lệ | Image signing, provenance, scan và admission policy |
| Clock skew | Token bị từ chối hoặc được chấp nhận sai thời điểm | Đồng bộ thời gian và đặt clock-skew tolerance có giới hạn |

Không nên cho phép một pod truy cập token của pod khác hoặc mount credential vào container không cần dùng. Với môi trường đa tenant, cần kiểm tra khả năng cô lập process, filesystem, node và credential broker.

## 15. Vòng đời identity trong IDP

IDP nên quản lý workload identity cùng vòng đời service thay vì để từng nhóm tự tạo role và secret không có chuẩn chung.

```mermaid
stateDiagram-v2
    [*] --> requested
    requested --> validated
    validated --> provisioned
    provisioned --> active
    active --> rotated: credential renewal
    rotated --> active
    active --> suspended: incident or policy change
    suspended --> active: reviewed and restored
    active --> retiring: service decommission
    suspended --> retiring
    retiring --> revoked
    revoked --> [*]
```

Một vòng đời tham khảo:

1. **Request:** service template hoặc owner khai báo nhu cầu truy cập resource.
2. **Validate:** IDP xác minh owner, environment, resource và policy.
3. **Provision:** tạo identity, trust binding và role/scope cần thiết.
4. **Issue:** workload chứng minh identity và nhận token/certificate ngắn hạn.
5. **Renew:** credential được làm mới trước khi hết hạn.
6. **Review:** quyền được rà soát khi dependency, owner hoặc workload thay đổi.
7. **Suspend:** identity bị tạm dừng khi có incident hoặc nghi ngờ compromise.
8. **Revoke:** thu hồi binding và credential khi service retire hoặc quyền không còn hợp lệ.

Khi xóa service, cần kiểm tra workload identity, role assignment, secret reference, certificate và token trust còn liên quan. Xóa repository hoặc deployment không tự động bảo đảm mọi quyền đã được thu hồi.

## 16. Tích hợp workload identity vào golden path

Project template có thể tạo metadata và cấu hình identity ban đầu để developer không cần tự tìm cách cấp credential.

Một golden path có thể:

- Tạo service identity riêng theo service và environment.
- Tạo ServiceAccount hoặc workload binding tương ứng.
- Khai báo dependency trong service catalog.
- Tạo role/scope tối thiểu theo resource đã chọn.
- Cấu hình SDK hoặc credential provider để tự lấy và refresh token.
- Cung cấp secret reference cho hệ thống chưa hỗ trợ federation.
- Tạo audit labels và liên kết tới owner/runbook.
- Kiểm tra policy trong CI và khi deploy.
- Thu hồi identity khi service hoặc dependency bị retire.

Template không nên sinh sẵn credential thật. Nó sinh cấu hình tham chiếu, identity name và workflow để nền tảng cấp credential sau khi xác minh quyền.

## 17. Ví dụ xuyên suốt: API truy cập database production

Nhóm Commerce triển khai `order-status-api` trên Kubernetes production. Ứng dụng cần đọc database `orders-production` và ghi telemetry.

**Bước 1 — Khai báo nhu cầu:** template đăng ký service owner, namespace, environment và dependency database trong catalog. Developer không nhập password vào template.

**Bước 2 — Tạo identity:** IDP tạo ServiceAccount riêng cho workload và trust binding giữa issuer OIDC của cluster với role được giới hạn cho `orders-production`.

**Bước 3 — Chứng minh workload:** pod nhận projected identity assertion với audience dành cho cloud token broker. Assertion có subject tương ứng namespace và ServiceAccount đã đăng ký.

**Bước 4 — Exchange:** credential provider gửi assertion tới STS. STS xác minh issuer, signature, subject, audience, expiry và trust policy, sau đó cấp temporary credential có quyền cần thiết.

**Bước 5 — Truy cập:** ứng dụng dùng credential để xác thực với database hoặc secret service. Resource server kiểm tra quyền và audit truy cập.

**Bước 6 — Gia hạn:** trước khi credential hết hạn, provider lấy assertion mới và exchange lại. Connection pool tạo kết nối mới bằng credential hiện hành; kết nối cũ được đóng theo quy trình phù hợp.

**Bước 7 — Thu hồi:** khi service retire hoặc có incident, IDP disable trust binding, thu hồi role assignment và kiểm tra access log. Các token đã phát hành được xử lý theo khả năng revocation và TTL của hệ thống.

| Thành phần | Identity/quyền |
|---|---|
| Developer | Human SSO; được gửi yêu cầu trong project được phép |
| CI build job | Identity riêng; đọc source và publish artifact |
| CI deploy job | Identity riêng; deploy vào production sau approval |
| `order-status-api` pod | Workload identity riêng; đọc database được chỉ định |
| Observability exporter | Identity riêng hoặc scope riêng để gửi telemetry |
| Platform operator | Quyền quản trị có kiểm soát và audit; không dùng làm runtime identity |

Ví dụ này tách danh tính người dùng, pipeline và ứng dụng, đồng thời giới hạn credential theo mục đích và môi trường.

## 18. Vận hành, khả năng phục hồi và xử lý sự cố

Workload identity phụ thuộc vào issuer, token broker, secret manager, certificate authority và resource server. Nếu một thành phần không sẵn sàng, ứng dụng có thể không lấy được credential mới.

Đội nền tảng cần xác định:

- Availability và latency mục tiêu cho issuer/broker.
- Credential cache có thể dùng tiếp bao lâu khi issuer tạm thời lỗi.
- Hành vi khi token hết hạn nhưng không thể refresh.
- Cách xử lý certificate renewal và trust bundle rotation.
- Cách rollout signing key mới và thời gian overlap giữa key cũ/mới.
- Quy trình thu hồi identity khi có compromise.
- Cách khôi phục broker/issuer mà không cấp quyền rộng tạm thời.
- Cách thông báo service owner khi trust configuration thay đổi.

Không nên cache credential quá lâu để che giấu sự cố issuer; điều đó làm giảm hiệu quả của TTL ngắn. Ngược lại, không nên yêu cầu đổi token cho mọi request nếu credential hiện tại còn hợp lệ. Cache có giới hạn và refresh trước expiry thường cân bằng tốt hơn.

## 19. Audit và quan sát việc sử dụng identity

Audit cần giúp trả lời workload nào đã lấy credential, từ issuer nào, cho audience nào, được cấp quyền gì và đã truy cập tài nguyên nào.

Các sự kiện cần theo dõi:

- Identity được tạo, cập nhật, suspend hoặc revoke.
- Token/certificate được cấp hoặc exchange.
- Exchange bị từ chối do issuer, subject, audience hoặc expiry không hợp lệ.
- Role/scope được thêm, thay đổi hoặc thu hồi.
- Secret được đọc, rotate hoặc truy cập ngoài dự kiến.
- Workload sử dụng identity từ môi trường hoặc node không mong đợi.
- Credential refresh thất bại, token hết hạn hoặc certificate sắp hết hạn.

Các chỉ số vận hành hữu ích:

| Nhóm | Chỉ số |
|---|---|
| Issuance | Số token/certificate được cấp, issuance latency và lỗi cấp phát |
| Exchange | Success/deny rate theo reason code, token exchange latency |
| Renewal | Tỷ lệ refresh thành công, credential hết hạn khi workload còn hoạt động |
| Security | Identity có quyền dư thừa, trust binding rộng, credential bị lộ hoặc revoke |
| Lifecycle | Identity orphan, binding tồn tại sau khi service retire, thời gian thu hồi |
| Availability | Issuer/broker uptime, key rotation failure, dependency outage |

Không ghi raw token, private key hoặc secret vào log. Có thể ghi token identifier, subject, audience, issuer, scope và correlation ID ở mức cần thiết để điều tra, theo chính sách dữ liệu.

## 20. Lộ trình chuyển từ secret dài hạn sang workload identity

Không phải hệ thống nào cũng có thể chuyển đổi cùng lúc. IDP nên hỗ trợ migration theo từng nhóm workload và resource server.

1. **Inventory:** lập danh sách credential dài hạn, owner, consumer, resource, environment và quyền hiện tại.
2. **Classify:** xác định hệ thống nào hỗ trợ OIDC federation, IAM authentication, mTLS hoặc token exchange.
3. **Design identity:** đặt naming, trust boundary, audience, scope và lifecycle.
4. **Pilot:** chuyển một workload ít rủi ro, kiểm tra issuance, renewal, audit và failure behavior.
5. **Dual-run có giới hạn:** nếu cần, duy trì phương thức cũ trong cửa sổ migration ngắn và có kiểm soát; không để hai credential cùng quyền rộng tồn tại vô thời hạn.
6. **Cut over:** chuyển consumer sang credential ngắn hạn và xác minh truy cập.
7. **Revoke legacy:** thu hồi access key/password cũ sau khi xác nhận không còn consumer.
8. **Expand:** đưa pattern đã kiểm chứng vào template và golden path.
9. **Review:** theo dõi identity orphan, quyền dư thừa và các ngoại lệ còn lại.

Ưu tiên chuyển trước các credential có quyền rộng, được chia sẻ giữa nhiều service hoặc tồn tại trong thời gian dài. Với hệ thống chưa hỗ trợ federation, dùng secret manager và rotation như bước kiểm soát trung gian, đồng thời ghi lại kế hoạch nâng cấp.

## 21. Những sai lầm thường gặp

- **Dùng human token cho ứng dụng:** vòng đời và quyền không phù hợp với workload. Hãy cấp identity riêng cho phần mềm.
- **Dùng một ServiceAccount cho nhiều service:** khó xác định consumer và giới hạn quyền. Hãy tách identity theo workload và environment.
- **Cho rằng token ngắn hạn tự động an toàn:** token vẫn có thể bị đánh cắp hoặc dùng sai audience. Hãy giới hạn scope, bảo vệ token và kiểm tra claim.
- **Không kiểm tra audience:** token có thể bị dùng ở resource server khác. Hãy xác minh `aud` tại từng bên nhận.
- **Tin mọi subject từ issuer:** một issuer có thể phát token cho nhiều workload không cùng mức tin cậy. Hãy giới hạn subject và trust condition.
- **Cấp quyền quá rộng sau federation:** bỏ access key dài hạn nhưng vẫn giữ role admin. Hãy thiết kế least privilege.
- **Không xử lý refresh:** credential hết hạn làm ứng dụng gián đoạn. Hãy làm mới trước expiry và kiểm tra connection pool.
- **Không có phương án revocation:** workload bị xâm phạm vẫn có thể dùng token tới khi hết hạn. Hãy kết hợp disable binding, resource-side controls và TTL phù hợp.
- **Đóng gói secret trong image:** image có thể được sao chép hoặc lưu lâu dài. Hãy cấp credential lúc runtime.
- **Không thu hồi identity khi retire service:** role và binding mồ côi vẫn tồn tại. Hãy tích hợp cleanup vào lifecycle.
- **Chuyển đổi đồng loạt không có pilot:** lỗi trust hoặc refresh có thể ảnh hưởng nhiều dịch vụ. Hãy chuyển từng nhóm và có rollback plan cho migration identity.

## 22. Kết luận

Workload identity giúp xác định phần mềm đang chạy và cấp quyền theo đúng service, môi trường và tài nguyên mà nó cần. Credential ngắn hạn, federation và token exchange giảm phụ thuộc vào access key dài hạn, nhưng chỉ an toàn khi issuer, subject, audience, expiry và scope được kiểm tra chặt chẽ.

IDP nên tách human, pipeline và workload identity; cung cấp identity riêng theo service/environment; tích hợp với Kubernetes, cloud provider, secret manager và resource server; tự động renewal, rotation và revocation; đồng thời ghi audit xuyên suốt vòng đời. Khi hệ thống đích chưa hỗ trợ credential ngắn hạn, secret manager cùng rotation có kiểm soát là phương án chuyển tiếp phù hợp. Đưa các pattern này vào golden path giúp nhóm phát triển kết nối tài nguyên an toàn mà không phải tự quản lý khóa bí mật dài hạn cho từng ứng dụng.
