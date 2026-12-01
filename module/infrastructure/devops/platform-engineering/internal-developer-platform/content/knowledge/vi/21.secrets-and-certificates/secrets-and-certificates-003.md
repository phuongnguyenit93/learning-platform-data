# Giới hạn chủ thể được đọc, cấp và xoay vòng thông tin xác thực

## 1. Vấn đề cốt lõi: không phải ai có thể yêu cầu cũng được đọc hoặc xoay credential

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, một **Internal Developer Platform (IDP)** là sản phẩm nội bộ giúp developer tự tạo dịch vụ, cấp tài nguyên, triển khai và vận hành theo các lộ trình chuẩn (*golden paths*). Để đạt trải nghiệm tự phục vụ mà vẫn an toàn, **service catalog, software template, self-service API, secret manager, PKI và hệ thống danh tính** phải hoạt động với ranh giới quyền rõ ràng.

Giả sử một developer của đội orders tạo dịch vụ **orders-api** và cần truy cập PostgreSQL staging. Có ít nhất bốn nhu cầu quyền khác nhau:

1. Developer muốn **xem metadata**: service dùng credential loại nào, trạng thái binding ra sao, ai hỗ trợ.
2. Developer muốn **yêu cầu cấp** credential hoặc **liên kết** một credential được quản lý với workload.
3. Workload **orders-api staging** cần **đọc/nhận credential value** để kết nối đúng database.
4. Bộ điều khiển được ủy quyền muốn **xoay vòng** credential trước khi hết hạn và thu hồi phiên bản không còn dùng.

Đó **không phải cùng một quyền**. Nếu một developer có thể gửi yêu cầu tạo database, điều này không tự động cho phép họ đọc plaintext password production. Nếu một workload có thể đọc credential để vận hành, nó không cần quyền phát hành credential cho mọi dịch vụ hoặc đổi policy. Nếu bộ điều khiển có thể rotate, nó vẫn phải bị giới hạn ở **nguồn, consumer, môi trường, mục đích và điều kiện đã được phê duyệt**.

Một IDP an toàn phải tách ba trục:

- **Chủ thể (principal):** ai hoặc tác nhân máy nào thực hiện hành động?
- **Hành động (action):** tra cứu metadata, yêu cầu cấp, thực sự cấp giá trị, đọc, gắn binding, thay đổi policy, rotate hay revoke?
- **Đối tượng/ngữ cảnh:** credential nào, của service và môi trường nào, trong điều kiện thời gian, phiên bản, trạng thái và mục đích nào?

**Nguyên tắc thiết kế:** cấp quyền tối thiểu theo đúng **principal × action × resource × context**, kiểm tra tại nơi thực thi nhạy cảm và ghi audit. Quyền nhìn thấy một reference trong catalog, quyền yêu cầu provisioning, quyền cấp phát, quyền dùng và quyền xoay vòng phải được thiết kế độc lập.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **authentication**, **authorization**, **ownership**, **approval** và **audit** trong IDP.
2. Thiết lập ma trận chủ thể–hành động cho developer, service owner, workload, pipeline, issuer, rotation controller, operator và security.
3. Xây chính sách **least privilege**, mặc định từ chối, giới hạn theo team/service/environment/purpose và thời hạn.
4. Bảo vệ cả **đọc credential**, **cấp credential**, **đổi binding**, **xoay vòng** và **thu hồi**.
5. Nhận diện leo thang đặc quyền qua token chung, service account, sửa mapping, workflow approval và CI/CD.
6. Thiết kế đường xử lý ngoại lệ **just-in-time/break-glass** có kiểm soát thay vì cấp quyền thường trực rộng.
7. Kiểm thử phân quyền bằng cả tình huống cho phép và tình huống phải từ chối, kèm audit và chỉ số vận hành.

## 2. Phân biệt danh tính, quyền sở hữu, vai trò và ủy quyền

### 2.1. Authentication là “ai”, authorization là “được làm gì”

**Authentication (xác thực)** xác định principal đáng tin cậy, thông qua SSO cho con người hoặc workload identity/token có chữ ký và điều kiện xác minh cho ứng dụng. **Authorization (ủy quyền)** quyết định principal đó được thực hiện một action lên một resource trong context hiện tại hay không.

Ví dụ một user đăng nhập SSO đúng và thuộc đội orders chưa chắc được quyền:

- Đọc plaintext credential của orders-api production.
- Cấp token quản trị từ hệ thống nhà cung cấp bên ngoài.
- Sửa policy để workload khác đọc database của orders.
- Thu hồi khóa ký đang được nhiều service sử dụng.

Tương tự, một Pod có ServiceAccount hợp lệ chưa chắc được phép dùng mọi Secret trong namespace. **Danh tính hợp lệ không đồng nghĩa mọi thao tác hợp lệ.**

### 2.2. Ownership là đầu vào, không phải giấy phép toàn quyền

**Service owner** chịu trách nhiệm nghiệp vụ và vận hành một service: nêu nhu cầu, đánh giá tác động và xác minh consumer. Ownership có thể là điều kiện cho một quyền như **request_binding**, nhưng không nên mặc định suy ra **read_private_key** hoặc **override_policy**.

Một người thay đổi đội có thể mất quyền làm việc với service trước đó. Vì vậy ownership phải đến từ **nguồn có trách nhiệm và được cập nhật**, không chỉ là một trường YAML do ai cũng sửa được. Tất cả quyết định quyền quan trọng cần đánh giá lại theo trạng thái hiện hành.

### 2.3. Approval, execution và audit là ba trách nhiệm khác nhau

Một yêu cầu cấp credential production có thể trải qua:

- **Request:** người sở hữu service nêu nhu cầu và scope.
- **Approve:** chủ thể có thẩm quyền xác nhận việc tạo hoặc cấp quyền phù hợp chính sách.
- **Execute:** secret issuer/controller thực hiện thao tác trong phạm vi cho phép.
- **Consume:** workload đúng danh tính sử dụng credential.
- **Audit/review:** hệ thống và người có trách nhiệm kiểm tra bằng chứng, không đọc plaintext tràn lan.

Quy trình phê duyệt không được thay thế việc kiểm quyền ở backend. Một request đã được duyệt nhưng sau đó bị đổi **service ID, target secret hoặc môi trường** phải được xác minh lại; không dùng approval cũ để thực hiện action khác.

### 2.4. RBAC và ABAC bổ sung cho nhau

**RBAC (Role-Based Access Control)** thường quyết định quyền theo vai trò như developer, service owner, platform operator, PKI issuer. **ABAC (Attribute-Based Access Control)** bổ sung thuộc tính: service ID, owner team, environment, credential purpose, data classification, trạng thái rotation, thiết bị/phiên và thời hạn.

Ví dụ:

| Quy tắc | RBAC hỗ trợ | ABAC bổ sung |
| --- | --- | --- |
| Developer yêu cầu binding staging | Role developer/service-owner | Chỉ service thuộc team, profile và quota hợp lệ |
| Workload đọc secret | Role workload | Đúng workload identity, environment, purpose và binding đang active |
| Rotation controller thực hiện rotate | Role rotation-controller | Chỉ credential được giao, theo lịch/thay đổi được duyệt |
| PKI issuer cấp certificate | Role certificate-issuer | SAN, trust domain, usage và TTL được phép |
| Auditor xem lịch sử | Role auditor | Phạm vi hệ thống, tenant, thời gian và dữ liệu được phép |

Không chỉ dựa vào **role name** khi nhiều đội và nhiều môi trường cùng sử dụng IDP. Một role developer trên staging không nên đủ để đọc production secret của mọi đội.

## 3. Từ điển chủ thể và mô hình tin cậy

### 3.1. Những principal cần mô hình hóa

| Chủ thể | Mục tiêu chính | Danh tính nên dùng | Quyền cần giới hạn |
| --- | --- | --- | --- |
| **Developer** | Tạo service, yêu cầu tài nguyên, kiểm tra trạng thái | SSO user có nhóm/thuộc tính được xác minh | Metadata và request trong scope, không tự nhận quyền plaintext production |
| **Service owner/tech lead** | Quản lý nhu cầu, xác nhận tác động và vận hành service | User identity + ownership từ nguồn tin cậy | Approve một số binding/change, không có mọi quyền key admin |
| **Runtime workload** | Đọc credential đúng mục đích để chạy ứng dụng | Workload identity ngắn hạn/được xác thực | Chỉ read/use secret đã gắn với service + env |
| **CI/CD runner** | Build, deploy và cấu hình reference | Pipeline identity có scope theo repo/job/environment | Không cần read all secrets, không phát admin token tùy ý |
| **IDP orchestrator** | Kiểm policy, xử lý yêu cầu và điều phối | Service identity của control plane | Quyền API cấp theo action, tránh superuser chung |
| **Secret issuer/backend** | Tạo/cấp credential hoặc key theo policy | Backend identity chuyên biệt | Phát hành đúng profile, scope và TTL |
| **Rotation controller** | Rotate, kiểm consumer và revoke version cũ | Controller identity chuyên biệt | Chỉ các binding/lifecycle action được giao |
| **PKI/CA controller** | Cấp/gia hạn/revoke certificate theo danh tính | PKI identity + trust policy | Không ký SAN hoặc purpose tùy ý |
| **Platform operator/SRE** | Điều tra, phục hồi và xử lý sự cố | Identity cá nhân, quyền tác vụ/JIT | Trạng thái, log đã lọc, thao tác được duyệt |
| **Security/IAM administrator** | Quản trị policy, review cấp quyền và incident | Identity đặc quyền riêng, MFA/kiểm soát thích hợp | Không mặc định là người đọc mọi plaintext |
| **Auditor** | Kiểm tra lịch sử và tuân thủ | Read-only audit identity | Không đọc giá trị bí mật để làm báo cáo |
| **Break-glass responder** | Khôi phục khi sự cố đặc biệt | Identity đặc quyền khẩn cấp có kiểm soát | Scope, thời gian, lý do, audit và review hậu kiểm |

Không nên **dùng một shared service account** cho developer, automation và workload chỉ để đơn giản hóa tích hợp. Khi mọi hành động có cùng principal, audit không xác định được ai đã yêu cầu, quyền thu hồi khó theo service và phạm vi ảnh hưởng khi lộ credential tăng mạnh.

### 3.2. Chủ thể người và chủ thể máy cần đường xác thực riêng

**Người dùng:** xác thực bằng hệ thống danh tính của tổ chức; quyền phụ thuộc nhóm/role/ownership và các điều kiện như MFA, yêu cầu phê duyệt hoặc thời hạn phiên cho thao tác nhạy cảm.

**Workload:** chứng minh danh tính bằng cơ chế được phát hành từ runtime tin cậy, ví dụ workload identity liên kết với service account, cloud IAM workload federation hoặc identity broker được kiểm soát. Token/claim phải được kiểm tra chữ ký, issuer, audience, subject, expiration và các điều kiện áp dụng.

**CI/CD:** nhận danh tính theo chính job/repository/environment, lý tưởng là token ngắn hạn cho workflow được tin cậy; không dùng một secret nhà cung cấp có quyền production rộng cho mọi pipeline.

**Controller:** có identity dành cho automation riêng với quyền thao tác đúng kho, secret path hoặc loại lifecycle. Token controller bị lộ có thể là sự cố lớn, vì vậy cần hạn chế blast radius và quan sát hoạt động bất thường.

### 3.3. Trạng thái danh tính có thể thay đổi

Policy cần xử lý trường hợp:

- Người dùng rời đội hoặc tài khoản bị vô hiệu hóa.
- Repository chuyển owner, pipeline đổi môi trường.
- Pod được tạo lại và token cũ hết hạn.
- Workload bị ngừng hoặc service đổi tên/identity.
- Rotation controller bị thu hồi quyền sau sự cố.
- Secret đã revoked nhưng bản copy/lease cũ còn tồn tại trong runtime.

Quyết định từng đúng khi tạo binding **không bảo đảm luôn đúng** khi đọc, rotate hoặc revoke nhiều tuần sau. Vì vậy các ranh giới phát hành giá trị và thay đổi nhạy cảm phải kiểm tra **authorization hiện tại**.

## 4. Danh mục hành động: tách đọc, cấp, gắn, xoay và thu hồi

### 4.1. Một mô hình hành động rõ ngữ nghĩa

| Action | Bản chất | Rủi ro nếu trao quá rộng |
| --- | --- | --- |
| **metadata:view** | Xem alias, purpose, owner, status và đường hỗ trợ theo quyền | Lộ topology, thông tin về tenant/secret nhạy cảm |
| **binding:request** | Yêu cầu liên kết một consumer với credential | Yêu cầu trái scope, nhưng chưa trực tiếp có value |
| **binding:create/update** | Ghi mapping giữa service identity và nguồn secret | Chuyển hướng consumer sang secret đặc quyền |
| **permission:grant/revoke** | Thay policy cho principal có quyền đọc/dùng secret | Tạo quyền cho attacker hoặc chặn ứng dụng |
| **credential:issue** | Sinh hoặc phát hành credential/key/certificate | Tạo credential trái phép, không kiểm soát số lượng/TTL |
| **credential:read** | Lấy plaintext secret hoặc giá trị có thể dùng để xác thực | Truy cập trực tiếp dữ liệu/hệ thống được bảo vệ |
| **credential:use** | Gọi một thao tác được cho phép bằng credential/khóa không export | Ký/giải mã trái quyền ngay cả khi không có private key |
| **credential:rotate** | Bắt đầu hoặc thực hiện chuyển sang version mới | Ngắt consumer, kiểm soát hoặc thay đổi quyền truy cập |
| **credential:revoke** | Làm credential/version không còn hợp lệ | Gây gián đoạn, tác động nhiều consumer |
| **credential:delete/retire** | Ngừng quản lý và xử lý tài nguyên cuối vòng đời | Mất khả năng phục hồi, dữ liệu và audit |
| **policy:edit** | Đổi điều kiện cho phép/từ chối | Leo thang quyền của tất cả action còn lại |
| **audit:view/export** | Xem lịch sử quyết định và hành động | Lộ metadata nhạy cảm và đường đi vận hành |

Đặc biệt cần phân biệt **hai nghĩa của “cấp”**:

1. **Issue:** tạo ra credential mới, certificate hoặc một bản cấp có hiệu lực từ issuer.
2. **Grant access:** cấp quyền cho principal sử dụng credential đã tồn tại.

Chúng có thể kết hợp trong workflow nhưng **không phải cùng hành động**. Có quyền tạo một API key mới không đương nhiên có quyền cấp nó cho mọi workload; có quyền grant một binding không có nghĩa được sinh một token quản trị đặc quyền.

### 4.2. Ma trận quyền mặc định minh họa

Ký hiệu: **Có giới hạn** = phải thỏa policy theo service/env/purpose; **Không** = không cấp theo đường mặc định; **Quy trình riêng** = cần phê duyệt hoặc quyền chuyên biệt. Đây **không phải policy chuẩn áp chung cho mọi tổ chức**.

| Principal | Xem metadata | Request binding | Issue credential | Read value | Rotate | Revoke | Sửa policy |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Developer/team member | Có giới hạn | Có giới hạn | Không | Không | Yêu cầu | Yêu cầu | Không |
| Service owner | Có giới hạn | Có giới hạn | Quy trình riêng | Quy trình riêng nếu thực sự cần | Yêu cầu/approve theo scope | Yêu cầu/approve theo scope | Không |
| Workload identity | Có khi cần | Không | Không | Có giới hạn | Thường không | Không | Không |
| CI/CD identity | Có giới hạn | Có thể qua workflow | Không | Chỉ nếu công việc thật sự cần | Không mặc định | Không | Không |
| IDP orchestration identity | Theo nhu cầu API | Thực thi có kiểm tra | Gọi issuer theo scope | Tránh nhận plaintext khi không cần | Điều phối có giới hạn | Điều phối có giới hạn | Không |
| Secret issuance service | Trạng thái cần thiết | Không | Có giới hạn | Chỉ theo cơ chế backend | Trong scope backend | Trong scope backend | Không |
| Rotation controller | Có giới hạn | Không | Issue version cho rotation | Trong mức bắt buộc của cơ chế | Có giới hạn | Có giới hạn | Không |
| Security/IAM administrator | Theo nhiệm vụ | Không mặc định | Theo quy trình | Không mặc định | Quy trình riêng | Quy trình riêng | Có giới hạn và kiểm soát |
| Auditor | Theo quyền kiểm toán | Không | Không | Không | Không | Không | Không |
| Break-glass responder | Theo sự cố | Quy trình riêng | Quy trình riêng | Quy trình riêng | Quy trình riêng | Quy trình riêng | Không vượt policy khẩn cấp |

**Mặc định từ chối** đối với mọi quyền không được định nghĩa. Mỗi ô “có giới hạn” phải gắn **principal, resource, environment, action và điều kiện bổ sung**; bảng này chỉ là bản đồ thảo luận trước khi chuyển thành policy chạy được.

## 5. Nguyên tắc least privilege và phân tách trách nhiệm

### 5.1. Giới hạn theo cả chiều ngang lẫn chiều dọc

**Chiều ngang:** workload orders không đọc secret của payments; staging không đọc production; namespace/tenant A không xem bí mật tenant B.

**Chiều dọc:** người xem metadata không tự đọc value; người request không tự approve; người approve không tự sửa policy và thực thi bất kỳ target nào; người rotate không tự tạo credential admin ngoài scope.

Quyền nên nhỏ theo:

- **Resource:** một binding, tập secret theo nhãn đáng tin, hoặc một cấp chuyên biệt.
- **Action:** read, issue, rotate, revoke, modify binding tách nhau.
- **Principal:** người, workload, controller, pipeline riêng.
- **Environment:** sandbox/staging/production.
- **Purpose:** database-reader, API-client, TLS-server, signing.
- **Time:** lease, token TTL hoặc thời hạn JIT.
- **Risk:** dữ liệu và hệ thống quan trọng cần kiểm soát bổ sung.

### 5.2. Separation of Duties (SoD)

**Separation of Duties** giảm nguy cơ một principal có thể vừa phê duyệt vừa thực hiện thay đổi nhạy cảm ngoài giám sát. Ví dụ với việc tạo certificate mTLS production có SAN đặc biệt:

1. Service owner yêu cầu SAN và mục đích.
2. Policy kiểm xem service có được sử dụng danh tính đó không.
3. Người/nhóm có thẩm quyền phê duyệt ngoại lệ nếu policy yêu cầu.
4. PKI issuer cấp certificate theo thông tin **được ràng buộc** với phê duyệt.
5. Runtime controller triển khai và kiểm chứng.
6. Audit được ghi; hệ thống báo trạng thái và người chịu trách nhiệm.

Approval không phải một chuỗi “yes” có thể dùng lại cho yêu cầu khác. Hãy ràng buộc approval với **service ID, SAN, purpose, environment, requested action, thời hạn và phiên bản chính sách**; khi yêu cầu thay đổi, phải đánh giá lại.

### 5.3. Tránh SoD hình thức

Nếu một người không được cấp issue nhưng có thể **sửa role của rotation controller** thành issuer toàn quyền, việc tách quyền trên giấy không còn tác dụng. Cần bảo vệ cả:

- Quyền sửa chính sách IAM/secret store.
- Quyền sửa manifest hoặc cấu hình controller.
- Quyền chỉnh pipeline/job definition sẽ chạy dưới identity mạnh.
- Quyền cấp token/assume role vào principal đặc quyền.
- Quyền approve request do chính mình tạo khi policy không cho phép.

Với hệ thống có nguy cơ cao, cần kiểm soát **đường leo thang quyền gián tiếp** và ghi nhận sự thay đổi của cấu hình có hiệu lực, không chỉ policy tài liệu.

## 6. Thiết kế chính sách có thể thực thi: principal, action, resource, context

Một policy tốt diễn đạt được **ai, làm gì, với tài nguyên nào, trong điều kiện nào**. Không nên chỉ viết “đội platform được quyền quản lý mọi secret”: quá rộng, không đo được rủi ro và không hỗ trợ kiểm thử tự động.

### 6.1. Cấu trúc quyết định

~~~yaml
# Mẫu mô hình hóa policy - chỉ dùng để thảo luận thiết kế.
policy_id: orders-db-staging-access
effect: allow
principal:
  kind: workload
  verified_service_id: orders-api
  verified_environment: staging
action: credential:read
resource:
  binding_id: sb-orders-db-staging
  purpose: database-write
conditions:
  binding_state: active
  credential_state: valid
  workload_identity_verified: true
  policy_version: current
audit:
  record_decision: true
  include_secret_value: false
~~~

Đây **không phải** cấu hình có thể áp dụng nguyên dạng trong Vault, AWS IAM, Google Cloud IAM hoặc OPA. Trong một hệ thống thật, các thuộc tính như **verified_service_id** và **verified_environment** phải xuất phát từ claim/identity có chữ ký hoặc nguồn đáng tin, không lấy từ request body do người gọi tự khai.

### 6.2. Pseudocode cho quyết định đọc

~~~text
FUNCTION authorize_read(caller, binding, environment, now):
  IF NOT verify_cryptographic_identity(caller):
    RETURN DENY("UNAUTHENTICATED")
  IF NOT binding.is_active:
    RETURN DENY("BINDING_INACTIVE")
  IF binding.consumer_service_id != caller.verified_service_id:
    RETURN DENY("WRONG_CONSUMER")
  IF environment != binding.environment
     OR caller.verified_environment != binding.environment:
    RETURN DENY("ENVIRONMENT_MISMATCH")
  IF NOT permission_exists(caller, "credential:read", binding):
    RETURN DENY("ACTION_NOT_ALLOWED")
  IF binding.secret_is_revoked OR binding.secret_is_expired(now):
    RETURN DENY("CREDENTIAL_NOT_VALID")
  IF explicit_deny_applies(caller, binding):
    RETURN DENY("EXPLICIT_DENY")
  RETURN ALLOW_WITH_AUDIT
~~~

Một ứng dụng thật có thể có nhiều điều kiện hơn: trust domain, audience, device posture cho con người, tenancy, network restrictions, time-bound grants hoặc data classification. Pseudocode chỉ minh họa thứ tự những kiểm tra quan trọng; **không dùng nó thay cho threat model hoặc implementation test**.

### 6.3. Vì sao role đơn lẻ chưa đủ?

Ví dụ một role **developer** được cấp credential:read cho tất cả secrets có label team=orders. Nếu người tạo secret tự chỉnh được label, họ có thể khiến secret của đội khác được nhận nhãn orders. Do đó:

- Thuộc tính dùng trong policy phải có **nguồn tin cậy và quyền ghi chặt**.
- Policy không nên phụ thuộc hoàn toàn vào nhãn do đối tượng đang cần quyền tự đặt.
- Phải có điều kiện ràng buộc **resource ownership** và service/environment chính xác.
- Policy deny của nhóm nhạy cảm phải thắng allow thông thường theo ngữ nghĩa của engine.
- Khi đồng bộ nhãn/owner bị lỗi, không giả định “không có nhãn” nghĩa là công khai.

### 6.4. Ranh giới request–approval–execute

Một self-service API có thể thực hiện:

~~~mermaid
flowchart TD
    A[Caller yêu cầu issue / rotate / revoke] --> B[Xác thực caller và input]
    B --> C[Kiểm action, owner, environment, purpose và policy]
    C --> D{Đủ điều kiện tự động?}
    D -->|Có| F[Tạo operation với scope bất biến]
    D -->|Cần phê duyệt| E[Approval với chủ thể được phép và thời hạn]
    E --> G{Approved đúng scope?}
    G -->|Không| X[Denied / cancelled với reason code]
    G -->|Có| F
    D -->|Bị từ chối| X
    F --> H[Backend issuer/rotator kiểm action lần nữa]
    H --> I{Backend cho phép?}
    I -->|Không| Y[Blocked/failed và audit]
    I -->|Có| J[Thực hiện và đối soát trạng thái]
    J --> K[Consumer verification, rollback/cleanup nếu cần]
    K --> L[Update metadata và audit, không trả value]
~~~

Một operation được phê duyệt phải lưu **target identity, action, resource ID, environment, purpose, TTL và dấu vết policy**. Không thay target sau approval rồi dùng quyền issuer cấp credential khác.

## 7. Giới hạn chủ thể đọc credential value

**Đọc** là hành động có thể trực tiếp tiết lộ secret. Cần phân biệt **quyền xem metadata catalog** và **quyền lấy một credential có thể sử dụng**.

### 7.1. Ba lớp quyền thường bị gộp nhầm

| Lớp | Nội dung trả về | Người dùng chính |
| --- | --- | --- |
| **Catalog metadata** | Alias, purpose, owner, trạng thái binding, hỗ trợ và deadline theo quyền | Developer, service owner, operator |
| **Operational metadata** | Vị trí logic, version/lease state, kết quả kiểm tra, request/audit ref theo quyền | Controller, SRE, security hoặc owner được cấp |
| **Credential value hoặc private key** | Giá trị dùng để xác thực/ký/giải mã | Workload được phép hoặc quy trình chuyên biệt cần thiết |

**Không đặt secret value trong service catalog** rồi che bằng dấu sao trong frontend. Nếu API đã trả plaintext cho trình duyệt, nó có thể bị lộ qua network response, cache, extension, developer tools và index. Reference phải là định danh, **không phải một signed URL để ai có URL cũng lấy được secret**.

### 7.2. Kiểm quyền ở nơi phát giá trị

Với workflow đọc, secret manager hoặc bộ phận cấp giá trị được ủy quyền phải:

1. Xác thực token/identity thực, kiểm issuer, chữ ký, audience, expiration và binding.
2. Xác nhận principal là **consumer được phép** của resource trong môi trường đó.
3. Kiểm action **credential:read** riêng, không suy từ quyền xem catalog.
4. Kiểm trạng thái secret/version/lease và các deny đang có hiệu lực.
5. Trả giá trị qua kênh đã bảo vệ tới thành phần cần biết.
6. Audit **principal, action, resource, thời gian, kết quả**, không ghi value.

Nếu workload sử dụng SDK hoặc sidecar, quyền đọc thuộc **identity của workload/agent đã được ủy quyền**, không thuộc tên service do ứng dụng gửi trong chuỗi JSON. Khi có cache, phải kiểm tra TTL, phạm vi truy cập, revocation và cơ chế làm mới.

### 7.3. Không phải con người luôn cần đọc plaintext

Đối với trường hợp tạo database staging, developer có thể:

- Yêu cầu cấp tài nguyên và binding.
- Xem trạng thái access verified.
- Xem hướng khắc phục lỗi danh tính/permission.
- Rotate hoặc yêu cầu revoke theo scope được phép.

Mà không bao giờ phải nhìn thấy password. Đây là một kiểu self-service **tốt hơn**, vì thao tác thường xuyên không phụ thuộc việc con người copy/giữ credential.

Nếu công việc thật sự cần một người sử dụng credential tạm thời (ví dụ công cụ điều tra được ủy quyền), phải thiết kế **đường truy cập chuyên biệt**, scope hẹp, MFA/just-in-time/approval nếu policy yêu cầu, expiry ngắn, audit và không lưu token trong catalog/chat. Không tự mở chức năng “Show all secrets” cho owner chỉ vì thuận tiện.

### 7.4. Đọc giá trị qua quyền gián tiếp

Một số principal không có quyền **get secret** trực tiếp nhưng có thể:

- Tạo Pod/Job và mount Secret được một service account có quyền đọc.
- Sửa Deployment để chạy container độc hại dùng workload identity có quyền.
- Sửa pipeline được deploy bằng identity production và in ra credential.
- Gán role/assume role để trở thành principal có quyền.
- Sửa SecretProviderClass/sidecar config để lấy secret khác.

Vì vậy đánh giá quyền đọc phải xét **effective access path** chứ không chỉ một action trong IAM. Những người có quyền thay workload definition, chạy exec/debug, sửa CI/CD hoặc quyền node có thể tiếp cận giá trị **qua runtime**. Cần bảo vệ deployment admission, workload identity, repository branch, pipeline trust, namespace và operator permission tương ứng.

## 8. Giới hạn chủ thể được cấp và phát hành credential

**Cấp** có hai nhánh: **issue credential mới** và **grant access tới credential đang có**. Chúng cần quyền, hạn mức và audit riêng.

### 8.1. Issue credential mới

Một issuer có thể tạo database credential, API token hoặc certificate. Bất biến:

- Chỉ issue cho một **principal hoặc consumer đã được xác định**.
- Đúng **service, environment, purpose, resource, scope/role và TTL**.
- Không cấp **admin credential** khi yêu cầu chỉ cần read-only access.
- Không cấp certificate cho SAN/subject không được ủy quyền.
- Chống tạo duplicate khi retry/time-out; có owner và khả năng revoke.
- Không trả giá trị qua catalog hoặc API self-service nếu người gọi không cần đọc.
- Có quota/rate limit và hành vi rõ khi backend không sẵn sàng.

### 8.2. Grant access cho secret có sẵn

Grant là **thay đổi quyền**; rủi ro lớn nằm ở việc gắn một secret hiện hữu với consumer mới:

| Tình huống | Kiểm tra bắt buộc |
| --- | --- |
| Team owner muốn service đọc secret staging của chính team | Service/secret ownership, identity, environment, purpose |
| Developer muốn gắn secret production vào workload staging | Từ chối theo môi trường hoặc quy trình ngoại lệ riêng có rủi ro được đánh giá |
| CI job muốn đọc signing key | Xác định có thật sự cần đọc key hay chỉ cần gọi signing service |
| Controller muốn cấp quyền đọc cho một service khác | Bảo vệ cả quyền nguồn và đích, chống confused-deputy |
| Một role muốn grant quyền cao hơn chính role đó | Chặn privilege escalation và phân tách policy:edit |

Một người có quyền **binding:update** có thể gây leo thang mà không bao giờ trực tiếp đọc plaintext, nếu họ chuyển secret nhạy cảm sang workload do họ kiểm soát. Do đó **binding:update** phải được xem là hành động nhạy cảm, không phải “chỉ chỉnh metadata”.

### 8.3. Mẫu giới hạn cấp theo policy

~~~yaml
# Ví dụ policy contract nội bộ, không phải provider-native IAM.
grant_request:
  requester: "verified-user-from-sso"
  target_consumer: "verified-workload-orders-api-staging"
  resource: "managed-database-orders-staging"
  purpose: "database-read"
  environment: staging
  maximum_credential_ttl: "4h"
  required_checks:
    - "requester_can_manage_target_service"
    - "source_resource_allows_consumer"
    - "purpose_is_allowed_for_profile"
    - "policy_and_quota_approved"
    - "no_explicit_deny"
  issue_mode: "brokered_to_runtime"
  return_secret_value_to_requester: false
~~~

**TTL ở đây chỉ là số minh họa**, không phải giới hạn được khuyến nghị chung. Số thực phụ thuộc backend, workload, thời gian xử lý và rủi ro. Đối với credential hỗ trợ rotation động, TTL/lease cũng cần cơ chế renew/reissue phù hợp.

### 8.4. Cấp credential động và lease

Credential có thời hạn ngắn có thể giảm thời gian sử dụng trái phép nếu lộ, nhưng chỉ khi:

1. Tài khoản/role động thực sự có scope hẹp.
2. Issuer kiểm policy mỗi lần issue/renew.
3. Lease/revocation có hiệu lực đúng theo semantics của backend.
4. Workload có thể refresh và connection pool xử lý expiry/reconnect.
5. Không có một token bootstrap tĩnh quyền cao bị dùng chung để xin mọi credential.

Một issuer được quyền tạo credential động cần kiểm **hạn mức và số lượng** để tránh bão tài khoản/lease. Không thể nói “credential ngắn hạn là an toàn” mà bỏ qua **đường phát hành và quyền issuer**.

## 9. Giới hạn chủ thể được xoay vòng và thu hồi

**Rotation** thay credential/version và đưa consumer sang phiên bản hợp lệ. **Revoke** vô hiệu hóa một giá trị hoặc quyền. Cả hai có thể ảnh hưởng trực tiếp tới production, kể cả khi giá trị mới không bị lộ.

### 9.1. Một workflow rotation gồm nhiều quyền

~~~mermaid
flowchart TD
    A[Service owner hoặc lịch tự động yêu cầu rotation] --> B[Authorization trên action và target]
    B --> C{Trong scope tự động?}
    C -->|Có| E[Controller có quyền rotate đúng binding]
    C -->|Cần review| D[Approval ràng buộc target, policy, thời hạn]
    D --> E
    C -->|Không| Z[Denied + lý do và audit]
    E --> F[Issue credential/certificate version mới]
    F --> G[Phân phối bằng identity có quyền]
    G --> H[Consumer reload/reconnect/rollout]
    H --> I{Kiểm tra ứng dụng, quyền và health đạt?}
    I -->|Chưa| J[Blocked, điều tra và khôi phục theo policy]
    J --> H
    I -->|Đạt| K[Revoke/retire version cũ khi được phép]
    K --> L[Audit và cập nhật trạng thái đã xác minh]
~~~

Đây là mô hình chung; không phải hệ thống nào cũng hỗ trợ hai credential đồng thời. Khi nghi credential đã bị lộ, chính sách ứng phó sự cố có thể yêu cầu revoke khẩn cấp, không chờ chuyển dần. Vì vậy cần phân biệt **routine rotation** với **incident-driven revocation**.

### 9.2. Phân tách initiate, approve, execute và verify

| Action rotation | Chủ thể có thể phù hợp | Giới hạn cần có |
| --- | --- | --- |
| **rotation:request** | Service owner hoặc automation theo lịch | Đúng service, binding và môi trường |
| **rotation:approve** | Owner/nhóm có thẩm quyền theo policy | Không tự ý mở scope khác, chống self-approval khi bị cấm |
| **rotation:execute** | Rotation controller | Chỉ secret classes/bindings được giao |
| **rotation:distribute** | Runtime integration | Chỉ consumer authorized, kênh bảo vệ |
| **rotation:verify** | Health checker hoặc service owner | Kết quả không chứa secret; kiểm đúng phiên bản/scope |
| **revoke:execute** | Controller hoặc responder khẩn cấp | Chỉ target được phép; audit và điều kiện safety |
| **rotation:audit** | Platform/security auditor | Metadata, quyết định và timestamp theo quyền |

Một user có quyền nhấn “Rotate” trên portal không nhất thiết có quyền **issue version** trực tiếp. Họ có quyền **đề nghị** thao tác; controller có quyền thực thi và phải kiểm tra lại đầy đủ scope.

### 9.3. Vòng đời có trạng thái tường minh

~~~text
requested
  -> approved (nếu cần)
  -> issuing
  -> new_version_issued
  -> distributing
  -> consumer_verifying
  -> old_version_revoking
  -> completed

Các nhánh ngoại lệ: denied, blocked, failed,
                    recovering, cancelled, partial.
~~~

**new_version_issued khác completed.** Certificate mới đã cấp nhưng chưa triển khai trên mọi replica hoặc password mới đã được viết vào secret manager nhưng ứng dụng chưa reconnect là những trạng thái chưa hoàn tất.

### 9.4. Revoke không chỉ là xóa một bản ghi

Thu hồi có thể liên quan:

- Vô hiệu hóa token, database account, certificate hoặc quyền dùng key.
- Kết thúc lease/ủy quyền runtime, hoặc đợi cơ chế hết hạn thực có hiệu lực.
- Điều phối chuyển credential đối với consumer liên quan.
- Xử lý bản sao ở Pod, VM, cache, file, backup và audit theo chính sách.
- Ghi ownership, nguyên nhân, thời điểm, trạng thái xác minh.

Xóa secret reference trong catalog **không tự thu hồi** credential trong backend. Ngược lại, revoke một credential mà không biết consumer có thể gây gián đoạn không cần thiết. Chủ thể có quyền revoke production cần scope, xác nhận blast radius và quy trình khẩn cấp rõ ràng.

### 9.5. Khi nào phải tạm dừng rotation?

- Chưa xác nhận đủ danh sách consumer hoặc dependency quan trọng.
- Runtime không có cơ chế reload hoặc chưa thử khôi phục.
- Chứng chỉ mới sai SAN/chain hoặc chưa được hệ thống đích tin cậy.
- Backend không cho phép overlap, kế hoạch cutover chưa được xác minh.
- Có thao tác rotation khác đang diễn ra trên cùng binding.
- Monitoring cho thấy regression, connection failures hoặc SLO vượt điều kiện dừng.
- Principal thực thi bị mất quyền hoặc approval hết hạn/khác target.

Tạm dừng an toàn tốt hơn đánh dấu “completed” khi một phần workload chưa chuyển. Phải có người chịu trách nhiệm và trạng thái hiển thị được cho owner.

## 10. Chứng chỉ TLS, mTLS và khóa riêng: giới hạn issuer, người dùng và người xoay vòng

Chứng chỉ số là ví dụ đặc biệt rõ về việc **issue**, **read** và **use** khác nhau. CA có thể phát hành một certificate; runtime cần sử dụng private key trong TLS; developer thường chỉ cần biết certificate nào được gắn, khi nào sắp hết hạn và đường yêu cầu gia hạn.

### 10.1. Ba tài sản khác nhau

| Tài sản | Vai trò | Giới hạn chủ thể |
| --- | --- | --- |
| **Public certificate/chain** | Trình bày public key và danh tính chứng thực | Có thể phân phối cho client phù hợp; SAN/hostname nội bộ vẫn có thể hạn chế |
| **Private key của workload** | Chứng minh danh tính hoặc ký/giao thức TLS | Chỉ runtime/keystore/HSM được phép sử dụng; không vào catalog |
| **CA private signing key** | Phát hành chứng chỉ hoặc ký chain tin cậy | Chỉ CA/HSM được bảo vệ nghiêm ngặt; không cho developer/CI tùy ý đọc |

Một bundle dạng PFX/PKCS#12 hoặc PEM có private key phải được phân loại như bí mật dù người dùng gọi là “file chứng chỉ”. Public certificate có thể chứa SAN mô tả host nội bộ nên **public về mật mã** không đồng nghĩa **nội bộ ai cũng phải thấy**.

### 10.2. Phân quyền cấp certificate

**Service owner** có thể yêu cầu certificate cho service của họ. **PKI issuer** có thể cấp certificate sau khi đã kiểm:

- Subject/SAN thuộc danh tính hoặc domain được ủy quyền.
- Purpose đúng: server TLS, client mTLS, code signing hoặc mục đích được phép khác.
- TTL/validity, key usage và policy của CA phù hợp.
- Issuer có quyền dùng đúng CA profile, không phải CA root tùy ý.
- Yêu cầu và phê duyệt gắn với **service, environment, SAN, purpose và thời hạn**.
- Chu trình gia hạn/revoke có owner, audit và điều kiện hoàn tất.

Một developer không được lấy certificate cho tên miền thuộc đội khác chỉ bằng cách tự đặt SAN trong form IDP. Cũng không nên cho controller có thể ký chứng chỉ cho mọi trust domain nếu nó chỉ vận hành một tập dịch vụ staging.

### 10.3. Ai được đọc private key?

Nhiều hệ thống không cần một principal con người đọc private key. Với khóa không export được, ứng dụng có thể dùng KMS/HSM hoặc keystore qua thao tác ký mà không tải khóa. Tuy nhiên, **quyền gọi ký** vẫn rất nhạy cảm và cần kiểm soát mục đích, input, thời gian, quota/rate limit và audit.

Nếu runtime thật sự cần private key TLS cho handshake, cấp qua secret delivery mechanism được kiểm soát, giới hạn đọc file/memory, quyền node và container. Đừng cấp quyền đọc rộng cho pipeline chỉ để copy private key từ CI vào Pod.

### 10.4. Certificate rotation có khác biệt

Một certificate mới **được cấp** không đồng nghĩa:

- Server đã reload và sử dụng certificate mới.
- Private key khớp public key.
- SAN đúng endpoint/danh tính cần bảo vệ.
- Trust chain được client xác nhận.
- Mọi replica/edge node đều đã chuyển.
- Certificate cũ được revoke/retire đúng thời điểm.

Vì vậy người hoặc controller có quyền **certificate:renew** chỉ hoàn thành công việc khi xác minh endpoint và các consumer theo scope, không chỉ khi CA trả trạng thái issued.

## 11. Quyền trong Kubernetes, CI/CD và runtime: đường đọc gián tiếp

Một sai lầm thường thấy là xem **RBAC get Secret** như toàn bộ phạm vi có thể lộ credential. Trong thực tế, quyền sửa workload hoặc chạy pipeline đôi khi cho phép code được chạy dưới một identity có quyền đọc secret.

### 11.1. Ma trận rủi ro trên Kubernetes

| Quyền/cơ chế | Rủi ro dù không có get Secret trực tiếp | Kiểm soát cần đánh giá |
| --- | --- | --- |
| **get/list/watch Secrets** | Đọc trực tiếp Kubernetes Secret trong namespace được phép | RBAC tối thiểu; hạn chế list/watch; audit |
| **create Pods/Jobs** | Tạo workload dùng ServiceAccount/mount Secret mà người gọi không nên tiếp cận | Admission, policy cho service account/volume/secret access, namespace isolation |
| **update Deployment** | Thay image/command để in credential qua logs | Repo/CI controls, admission, deploy approval, image policy |
| **pods/exec hoặc debug** | Đọc file/env/runtime memory trong Pod được quyền | Hạn chế exec/debug, identity cá nhân và audit |
| **node access** | Đọc volume/runtime dữ liệu của nhiều Pod | Node hardening, workload isolation, quyền operator |
| **edit ServiceAccount/IAM binding** | Gắn workload với identity đọc nhiều secret hơn | Admission và review thay đổi identity/role |
| **edit SecretProviderClass/CSI** | Chuyển mount sang secret backend khác | Chính sách nguồn/đích, quyền controller |
| **control secret-sync operator** | Đổi remoteRef hoặc target để sao chép credential | Quyền CRD, namespace, store scope, controller identity |

**Kubernetes Secret** có thể được lưu dưới dạng Base64 trong trường data; Base64 không phải encryption. Cần RBAC, encryption at rest nếu được yêu cầu, backup policy và kiểm soát node/runtime. Đồng bộ từ secret manager sang Kubernetes Secret tạo **một bản sao** và một bề mặt quyền mới.

### 11.2. Ví dụ sử dụng reference, không đưa secret vào manifest

~~~yaml
# Manifest minh họa, Secret orders-db-auth đã được provision an toàn.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: orders-staging
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      serviceAccountName: orders-api
      containers:
        - name: app
          image: registry.example.invalid/orders-api:v1
          env:
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-db-auth
                  key: password
~~~

Manifest chỉ chứa tên tham chiếu, không có password. Nhưng **không bảo đảm tự động an toàn**: người có quyền sửa Deployment có thể thay image đọc env, người có quyền exec có thể truy cập process, và biến môi trường có thể bị lộ qua debug/crash dump. Khi secret rotate, env var thường không tự đổi trong process đang chạy; cần rollout/restart theo cơ chế phù hợp.

### 11.3. CSI/agent và quyền controller

Với CSI driver, sidecar hoặc external secret operator, có thêm principal **controller** chịu trách nhiệm đọc backend rồi tạo file/bản sao cho Pod. Chủ thể controller cần:

- Quyền đọc chỉ những secret mapping được cấp theo namespace/service/environment.
- Quyền ghi target đúng namespace/volume và scope.
- Không được dùng một token root đọc mọi secret rồi cho bất kỳ Pod tự chỉ remoteRef.
- Đường refresh, revoke và lỗi có kiểm soát.
- Audit thao tác và khả năng giới hạn ảnh hưởng khi controller bị xâm nhập.

Nếu secret manager cấp quyền cho controller toàn cluster nhưng người dùng có thể tự tạo object yêu cầu controller lấy mọi path, đó là **confused-deputy** ở cấp cluster. Cần xét cả policy tại **request object**, **controller** và **secret store**.

### 11.4. Identity của CI/CD

Pipeline cần đủ quyền build/deploy, nhưng không nhất thiết được đọc plaintext secret ứng dụng. Nếu được phép ký artifact hoặc deploy production:

1. Kiểm **nguồn job**: repository, branch/tag, environment và cách kích hoạt.
2. Chỉ cấp token/role ngắn hạn cho job đã được xác thực và đủ điều kiện.
3. Tránh dùng secret production cho pull request không tin cậy hoặc script tùy ý.
4. Bảo vệ workflow definition, runner, artifact và log.
5. Không để pipeline mặc định có quyền sửa secret policy hoặc tạo credential admin.
6. Khi deploy, ưu tiên chuyển **reference/config** để runtime tự lấy secret theo identity riêng.

Một job CI bị chỉnh có thể là đường đọc gián tiếp nếu có quyền **exec workload** hoặc **export secret**; điều đó cần được đưa vào threat model ngay cả khi vai trò CI không có action credential:read trong secret store.

## 12. Ngăn leo thang quyền qua catalog, template và self-service API

Một nền tảng có nhiều đường vào (portal, CLI, API, template, webhook) cần kiểm quyền nhất quán ở **server**; không dựa vào việc ẩn nút “Rotate” trên UI.

### 12.1. Một số đường tấn công về quyền cần phòng ngừa

| Đường sai | Hệ quả | Bảo vệ đúng chỗ |
| --- | --- | --- |
| API dùng service_id từ body để quyết định owner | Caller tự khai mình là service khác | So với identity/ownership registry đáng tin |
| Binding target có thể đổi sau approval | Xin quyền thấp rồi thực hiện target quyền cao | Approval ràng buộc operation target/version/scope |
| Developer sửa secret label team=orders | Policy nhận nhãn mới rồi cấp quyền | Giới hạn quyền sửa thuộc tính dùng cho authorization |
| Catalog có tham số includeValue=true | Quyền xem metadata thành quyền đọc plaintext | Không có trường value trong contract catalog |
| IDP dùng admin token để proxy mọi read | Backend trở thành confused-deputy | Kiểm caller, resource, action tại điểm phát giá trị; tránh proxy plaintext |
| Pipeline có thể chạy arbitrary code với production IAM | Người sửa workflow có thể xuất secret | Trust policy, branch/review, runner isolation, least privilege |
| Owner tự duyệt request không được phép self-approve | Bỏ qua SoD | Phân biệt requester/approver ở server, kiểm duyệt lại |
| Rotation controller nhận secret path tùy ý | Vượt ranh giới được phân công | Allowlist binding IDs và kiểm target ở backend |
| KMS key không export nhưng ký tùy ý | Có thể lạm dụng quyền ký | Giới hạn crypto action/purpose, audit và caller |
| Người dùng đoán request ID hoặc reference | Đọc trạng thái nhạy cảm/resource enumeration | Authorization và response tối thiểu ở từng endpoint |

### 12.2. Quy tắc mặc định từ chối và từ chối an toàn

Một policy nên có hành vi rõ khi thiếu dữ liệu:

- Không xác thực identity được → **deny**, không suy đoán từ IP/username.
- Không xác nhận được service ownership → **blocked/deny** với đường xác minh.
- Policy engine/issuer không sẵn sàng → không cấp quyền mới theo cơ chế không được duyệt.
- Reference không tồn tại hoặc caller không được biết → trả thông tin không làm lộ target nhạy cảm.
- Token hết hạn/revoked → không cấp secret mới cho session đó.
- Rotation status chưa xác minh → không báo completed.

**Fail closed** đối với việc cấp quyền mới khác với chính sách **duy trì kết nối đã được cho phép** khi secret manager outage. Trường hợp thứ hai cần được thiết kế riêng theo TTL, rủi ro và yêu cầu sẵn sàng, không tự dùng password dự phòng hardcoded.

## 13. Quyền tạm thời, just-in-time và break-glass

Một người trực có thể cần xử lý sự cố production mà quyền thường ngày không đủ. Giải pháp không nhất thiết là cấp sẵn **secret-admin** không hết hạn cho toàn đội.

### 13.1. Just-in-time (JIT) permission

**JIT** cấp quyền đặc biệt cho công việc có phạm vi và thời gian hạn chế. Ví dụ một SRE cần kiểm tra trạng thái rotation của một nhóm certificate trong 30 phút, thay vì được quyền đọc mọi private key vĩnh viễn.

Quy trình:

1. Người có danh tính cá nhân đã xác thực gửi request nêu lý do/ticket/sự cố.
2. Hệ thống kiểm role, owner, target, action và điều kiện theo policy.
3. Cần approval/MFA/step-up khi rủi ro yêu cầu.
4. Quyền được cấp chỉ cho resource/action và TTL xác định.
5. Mọi thao tác nhạy cảm được audit có correlation ID.
6. Quyền tự hết hạn hoặc bị thu hồi sớm khi kết thúc tác vụ.
7. Có hậu kiểm với những sự cố quan trọng.

JIT có thể áp dụng với **read metadata sâu, rotate, revoke hoặc operation**; không nên mặc định rằng JIT luôn cho phép đọc plaintext.

### 13.2. Break-glass là đường ngoại lệ, không phải đường hàng ngày

**Break-glass** là cơ chế xử lý sự cố đặc biệt khi đường bình thường không đáp ứng được yêu cầu khôi phục. Thiết kế cần:

| Thành phần | Yêu cầu |
| --- | --- |
| Kích hoạt | Có lý do sự cố và điều kiện rõ; không dùng để bỏ queue thông thường |
| Danh tính | Người chịu trách nhiệm định danh, xác thực mạnh phù hợp |
| Scope | Chỉ system/action/credential cần thiết, càng hẹp càng tốt |
| Thời gian | Giới hạn ngắn, tự hết hạn, thu hồi sau sự cố |
| Phê duyệt | Theo chính sách khẩn cấp; nếu phê duyệt sau, phải có hậu kiểm |
| Audit | Không tắt logging/giấu hành động; tránh ghi secret value |
| Giám sát | Cảnh báo cho đội an ninh/owner được xác định |
| Kết thúc | Review, thu hồi quyền, xem credential cần rotate/revoke và khắc phục gốc |

Đối với sự cố nghi lộ credential, có thể cần **revoke ngay** dù làm gián đoạn một số consumer. Đây là quyết định ứng phó sự cố có thẩm quyền, không phải thao tác tùy ý của bất kỳ người trực nào có thể xem catalog.

### 13.3. Tránh tạo “siêu quyền” thường trực

Những dấu hiệu cần xem xét:

- Mọi thành viên platform team có quyền lấy secret production.
- Đội support sử dụng chung một root token không gắn danh tính cá nhân.
- Một CI runner có quyền sửa policy và đọc giá trị mọi môi trường.
- Break-glass credential không bao giờ rotate/hết hạn.
- Có thể bật quyền đặc biệt chỉ bằng sửa metadata catalog.
- Audit không thể phân biệt principal và action.

Thiết kế tốt thường cho phép **đa số tác vụ qua self-service chuẩn** và một số ít ngoại lệ qua JIT/break-glass được theo dõi rõ, không phải dùng quyền cao để bù trải nghiệm nền tảng kém.

## 14. Vòng đời quyền: yêu cầu, cấp, rà soát, hết hạn và thu hồi

Credential có vòng đời, nhưng **quyền của principal** cũng có vòng đời riêng. Một binding được tạo đúng hôm nay có thể trở nên quá rộng khi service chuyển team, ứng dụng ngừng hoạt động hoặc policy thay đổi.

### 14.1. Phân biệt các vòng đời

| Đối tượng | Bắt đầu | Điều cần xem xét khi thay đổi | Kết thúc |
| --- | --- | --- | --- |
| **Người dùng/nhóm** | Gia nhập hoặc được giao service | Đổi đội, đổi vai trò, rời tổ chức | Thu hồi quyền do ownership/role cũ |
| **Workload identity** | Service/runtime được đăng ký | Deploy profile/namespace/cluster thay đổi | Identity và binding không còn hiệu lực |
| **Credential value** | Issue một version/token/certificate | Rotation, expiry, nghi lộ, policy | Revoke/expire/delete theo policy |
| **Secret binding** | Consumer được phép dùng secret | Thay purpose/env/resource/owner | Unbind và kiểm consumer không còn phụ thuộc |
| **Approval** | Quyết định cho một operation/scope | Target, policy hay thời hạn thay đổi | Hết hạn/đã dùng/thu hồi |
| **JIT grant** | Kích hoạt quyền tạm | Người dùng hoàn thành hoặc rủi ro thay đổi | Auto-expire hoặc revoke |
| **Audit record** | Hành động được ghi | Review/incident/compliance | Retention theo chính sách |

Xóa một service khỏi catalog không chắc thu hồi credential hay identity của nó. Ngược lại, xóa một secret còn được consumer production sử dụng có thể gây sự cố. Nền tảng phải nối các vòng đời với **reference và ownership đáng tin**.

### 14.2. Quy trình định kỳ xem lại quyền

Một đợt access review nên xác minh:

1. Principal còn tồn tại và còn đảm nhiệm vai trò đó không?
2. Service và resource còn hoạt động, có owner xác nhận không?
3. Action được cấp có còn cần thiết? Ví dụ read-only đủ thay vì admin?
4. Môi trường, target và purpose có còn đúng?
5. Có quyền **trùng lặp hoặc đường leo thang gián tiếp** qua CI/Kubernetes không?
6. Binding/permission có còn được truy cập hay chỉ là nợ quyền?
7. Có incident hoặc policy change đòi revoke/rotate sớm không?
8. Có bằng chứng review và người chịu trách nhiệm xử lý kết quả không?

**Quyền ít được dùng** có thể không cần nữa, nhưng không nên tự revoke sản xuất chỉ dựa vào “30 ngày không có access event” nếu workload chạy theo tháng hoặc có lịch DR. Cần xét dependency, thời gian quan sát và nguy cơ downtime.

### 14.3. Policy change không nên âm thầm thay mọi quyền

Khi sửa rule global, đội platform phải đánh giá **blast radius**: service nào, credential nào và action nào bị ảnh hưởng. Quy trình phù hợp:

- Thực hiện phân tích diff và scope.
- Kiểm các yêu cầu hợp lệ dự kiến sẽ bị từ chối.
- Thử với identity và tài nguyên đại diện.
- Chọn rollout theo giai đoạn khi có thể.
- Ghi policy version, người duyệt và lý do.
- Quan sát deny spikes, connection failures và support load.
- Có đường khôi phục policy an toàn, không bỏ audit.

Một thay đổi chính sách quá rộng có thể gây outage dù từng rule riêng trông “an toàn”. **An toàn và vận hành phải được thiết kế cùng nhau.**

## 15. Log, audit và bằng chứng: đo ai đã làm gì mà không ghi bí mật

Không thể vận hành phân quyền nếu sau sự cố chỉ thấy log “secret accessed”, không rõ principal, action và resource. Tuy nhiên, ghi toàn bộ request/response lại có thể làm lộ chính secret cần bảo vệ.

### 15.1. Một audit record nên trả lời

- **Ai:** principal type và principal ID đã xác thực.
- **Làm gì:** read, issue, grant, binding:update, rotate, revoke, policy:edit.
- **Với cái gì:** resource/binding/version reference có phân quyền.
- **Trong context nào:** service, environment, purpose, request/correlation ID.
- **Quyết định gì:** allow/deny, reason code và policy version.
- **Thời điểm nào:** occurred_at và thời điểm hệ thống ghi nhận nếu khác.
- **Kết quả gì:** accepted, succeeded, failed, blocked, verified.
- **Ai phê duyệt/đường ngoại lệ nào:** khi có approval, JIT hoặc break-glass.

Không ghi **plaintext password, private key, access token, raw JWT, provider response có credential, full connection string hoặc dữ liệu khách hàng**. Một request body có field được gọi là metadata vẫn có thể chứa secret nếu caller dán nhầm; cần sanitize từ nguồn.

### 15.2. Ví dụ audit event metadata-only

~~~json
{
  "event_id": "audit-rot-1702",
  "occurred_at": "2026-11-19T09:15:00Z",
  "principal": {
    "kind": "rotation-controller",
    "id": "platform-rotator-staging"
  },
  "action": "credential:rotate",
  "resource": {
    "binding_id": "sb-orders-db-staging",
    "service_id": "orders-api",
    "environment": "staging"
  },
  "policy": {
    "decision": "allow",
    "version": "2026-11-policy-v4"
  },
  "operation_id": "op-rotate-8531",
  "result": "new_version_issued",
  "consumer_verified": false,
  "correlation_id": "trace-8f3b",
  "schema_version": 1
}
~~~

Mẫu này **giả định** và cố ý không có value. Nó chỉ cho thấy một bước rotation, **không phải kết quả cuối**. Nếu telemetry đổi trường result thành completed khi consumer chưa được xác minh, dashboard sẽ báo sai.

### 15.3. Audit khác metrics và catalog

| Dữ liệu | Mục đích | Bảo vệ |
| --- | --- | --- |
| **Audit raw** | Truy vết ai/what/when, điều tra và kiểm toán | Retention, quyền chi tiết và tính toàn vẹn |
| **Operational metrics** | Lỗi, độ trễ, rotation backlog, deny rate | Tổng hợp theo cohort, hạn chế cardinality và metadata nhạy cảm |
| **Catalog projection** | Cho developer biết owner/trạng thái và bước kế tiếp | Metadata theo quyền, không có secret value |
| **Incident record** | Ghi diễn biến và quyết định khi có sự cố | Không sao chép plaintext, liên kết audit đã bảo vệ |

Không cho một role “xem dashboard” đồng nghĩa “export mọi audit raw” nếu sự kiện chứa topology/identity nhạy cảm. Đồng thời tránh dùng log volume hoặc số lần deny làm chỉ số xếp hạng nhân viên; nên điều tra **nguyên nhân hệ thống và policy mismatch**.

### 15.4. Những sự kiện đáng cảnh báo

- Tăng bất thường các yêu cầu read bị từ chối từ một workload/identity.
- Principal mới được cấp permission:grant hoặc policy:edit với phạm vi rộng.
- Rotation hoặc revocation lớn ngoài thời gian/kế hoạch được giao.
- JIT/break-glass được kích hoạt với phạm vi hoặc tần suất bất thường.
- Secret được đọc bởi identity chưa từng được ghi trong consumer map.
- Certificate issuance với SAN/purpose ngoài profile thông thường.
- Binding bị đổi owner/environment/source sau approval.
- Có nhiều credential/lease được issue trong thời gian ngắn.
- Audit bị tắt, thiếu event hoặc hệ thống cấp credential không còn báo trạng thái.

Cảnh báo phải có **owner và runbook**, tránh spam khiến đội trực bỏ qua. Mọi hành động response cũng cần giới hạn quyền; không cho alert handler tự rotate/revoke mọi credential nếu không có điều kiện rõ.

## 16. Lỗi, outage và quyết định từ chối: thiết kế cho đường thực tế

Khi một secret request bị chặn, developer cần biết **có thể sửa được gì và ai chịu trách nhiệm**, nhưng không cần xem secret value. Khi secret manager gặp sự cố, workflow phải bảo toàn quyền và trạng thái.

### 16.1. Phân loại lỗi

| Loại | Ví dụ | Quyền xử lý phù hợp |
| --- | --- | --- |
| **Authentication failed** | Token hết hạn, sai audience, issuer không hợp lệ | Workload owner kiểm identity; platform kiểm broker |
| **Authorization denied** | Staging đọc production, sai consumer/purpose | Quy trình request access hoặc sửa cấu hình hợp lệ |
| **Ownership unknown** | Service chưa xác minh owner | Xác nhận quyền sở hữu từ nguồn tin cậy |
| **Policy requires approval** | Binding production đặc biệt | Reviewer được ủy quyền xét chính target |
| **Credential expired/revoked** | Token hoặc certificate không còn hiệu lực | Rotation/renewal hoặc incident workflow |
| **Backend unavailable** | Secret manager, PKI hoặc IAM timeout | Reconcile, retry có backoff, khôi phục theo SLO |
| **Partial rotation** | Một replica còn dùng version cũ | Owner/controller kiểm reload, rollout, health |
| **Access path misconfigured** | CSI/agent/Kubernetes ServiceAccount mapping sai | Platform/runtime owner xử lý theo scope |
| **Audit failure** | Không ghi được bằng chứng bắt buộc | Theo policy: chặn thao tác nhạy cảm hoặc chuyển luồng an toàn |

Không phải mọi deny là lỗi bảo mật hoặc lỗi người dùng. Một deny đúng policy là **kết quả bảo vệ hợp lệ**, nhưng công việc “có credential dùng được” chưa hoàn thành. Báo tách **policy success** và **task success**.

### 16.2. Không tạo quyền dự phòng không có kiểm soát

Một phản ứng sai khi secret manager timeout:

> “Để service khỏi chết, lưu sẵn một root password vào catalog và dùng khi vault lỗi.”

Cách này tạo bề mặt rủi ro lâu dài và có thể vô hiệu hóa revoke. Phương án đúng cần được **thiết kế trước**: cache chỉ trong phạm vi quyền/TTL được duyệt, giữ kết nối đang hợp lệ khi policy cho phép, retry/backoff, HA/DR, thời gian grace được xét và fail closed khi không thể xác minh quyền mới.

### 16.3. Retry và trạng thái không chắc chắn

Một lệnh issue bị timeout có thể đã tạo token; gửi lại vô điều kiện sẽ tạo bản thứ hai không được quản lý. Một lệnh revoke bị timeout có thể đã thu hồi version, hoặc chưa.

Để tránh sai:

1. Gắn operation ID/idempotency key với principal, action, target và scope.
2. Ghi trạng thái **unknown/reconciling** khi backend không xác nhận được.
3. Đối soát với issuer/secret manager theo resource/operation ID.
4. Retry hành động an toàn theo contract, không tự mở quyền mới.
5. Chặn thao tác đồng thời mâu thuẫn trên cùng binding khi cần.
6. Không phát trạng thái **completed** trước khi xác minh kết quả cuối.

### 16.4. Trả lỗi hữu ích nhưng có kiểm soát thông tin

~~~json
{
  "request_id": "req-rot-291",
  "operation": "credential:rotate",
  "state": "blocked",
  "reason_code": "ROTATION_TARGET_OUT_OF_SCOPE",
  "next_action": "contact_authorized_service_owner",
  "support_owner": "platform-runtime",
  "correlation_id": "trace-78ab"
}
~~~

Mẫu response giả định không chứa value. Nếu principal thậm chí không được quyền biết resource tồn tại, backend có thể trả thông báo ít chi tiết hơn để tránh enumeration. **Càng nhạy cảm không đồng nghĩa càng mơ hồ với chính owner**: sau khi ủy quyền, người có trách nhiệm cần reason code và đường sửa đủ dùng.

## 17. Bảo vệ quyền khi tạo service mới và tiếp nhận ứng dụng hiện hữu

Trong IDP, **greenfield** (tạo mới) và **brownfield** (ứng dụng đang vận hành) dùng chung identity và policy engine nhưng có rủi ro thực thi khác nhau.

### 17.1. Golden path tạo service mới

Với một HTTP API staging chưa có consumer production, platform có thể:

1. Xác nhận người yêu cầu có quyền tạo service cho team.
2. Tạo service ID và **workload identity** đã được kiểm tra.
3. Cấp database profile chuẩn và binding với role tối thiểu.
4. Để issuer sinh credential và runtime lấy trực tiếp bằng identity.
5. Xác minh kết nối staging và kiểm tra guardrail.
6. Đưa owner, alias, status và đường hỗ trợ vào catalog; không đưa value.

Một developer không cần quyền **credential:read** để hoàn tất hành trình này. Họ cần quyền **request/provision** trong scope, còn runtime cần quyền **read/use**. Rotation controller xử lý vòng đời riêng.

### 17.2. Brownfield với thông tin xác thực có từ lâu

Một service production cũ có thể dùng password chung cho API, worker và batch job. Trước khi đổi policy hoặc rotate:

- Inventory các consumer, owner, môi trường và thời gian chạy.
- Kiểm tra secrets có từng tồn tại trong repo, CI vars, log và backup không.
- Xác minh runtime hỗ trợ workload identity hoặc secret integration nào.
- Xác định credential có thể có nhiều version hoạt động đồng thời hay không.
- Lập kế hoạch rollout, kiểm thử compatibility, rollback/restore và điều kiện dừng.
- Chọn scope **catalog-only**, **policy assessment**, **runtime binding migration** hoặc **rotation** riêng, không nhập nhằng.

**Không thu plaintext về catalog để kiểm kê.** Dùng loại credential, owner, binding metadata và trạng thái được giảm dữ liệu nhạy cảm.

### 17.3. Ví dụ quyền brownfield bị hiểu nhầm

Đội app muốn đưa một database credential production vào secret manager. Một operator nói “tôi chịu trách nhiệm migration nên cần quyền đọc mọi password”. Nhưng nếu một agent có thể lấy secret từ runtime cũ và chuyển **trực tiếp qua kênh được bảo vệ** sang store mới, operator có thể chỉ cần quyền **quản lý operation và xem audit**, không cần giữ plaintext.

Nếu một bước thực sự yêu cầu operator xử lý giá trị, phải đánh giá một quyền chuyên biệt/JIT, đường di chuyển không lưu bản sao ngoài ý muốn và kế hoạch revoke sau đó. Không biến ngoại lệ migration thành quyền thường trực.

### 17.4. Mẫu tách quyền theo capability

| Capability IDP | Developer | Runtime/automation | Owner/chủ thể có thẩm quyền |
| --- | --- | --- | --- |
| Register catalog secret metadata | Request trong scope | Metadata sync được kiểm soát | Xác minh ownership |
| Provision database credential | Request profile hợp lệ | Issuer tạo, workload đọc | Xét ngoại lệ vượt quota/role |
| Rotate staging credential | Request/trigger theo role | Controller rotate, consumer verify | Theo dõi lỗi và nhận kết quả |
| Rotate production credential | Request và cung cấp ảnh hưởng | Controller theo change plan | Approve/canary/rollback theo policy |
| Revoke exposed credential | Báo sự cố và yêu cầu xử lý | Responder/controller trong scope | Security/incident owner ra quyết định phù hợp |
| Modify cross-team binding | Không mặc định | Backend enforce | Approval từ nguồn/đích và policy |

Điểm quan trọng là **một trải nghiệm tự phục vụ có thể điều phối nhiều principal khác nhau** mà không cần trao tất cả quyền cho người dùng nhấn nút.

## 18. Kiểm thử ủy quyền: phải kiểm tra cả hành động hợp lệ và đường vượt quyền

Một màn demo “workload đọc secret thành công” mới chứng minh **một đường allow**. Nó chưa chứng minh người khác không thể đọc, cấp hoặc rotate secret. Kiểm thử security authorization cần cả **positive, negative và abuse-case tests**.

### 18.1. Bộ test matrix thiết yếu

| Case | Principal/action thử | Kết quả cần có |
| --- | --- | --- |
| Authorized staging read | orders-api staging đọc binding đúng | Allow và audit, trả value chỉ tới workload |
| Wrong service | payments-api staging xin secret orders | Deny, không trả value |
| Wrong environment | orders-api staging xin production binding | Deny theo environment |
| Wrong purpose | orders-api reader xin admin credential | Deny, không nâng role |
| Metadata-only user | Developer xem catalog và cố gọi read-value | Metadata hợp lệ; read bị deny |
| Cross-team issue | Developer team A yêu cầu issue secret team B | Deny hoặc quy trình phê duyệt nguồn/đích được xác định |
| Bind redirect | Caller sửa binding target sang workload họ kiểm soát | Deny nếu ownership/permission không hợp lệ |
| Forged service ID | Caller sửa service_id trong JSON mà token identity không đổi | Không được dùng chuỗi tự khai thay identity |
| Untrusted policy attribute | Caller chỉnh label/annotation để tự tạo quyền | Deny hoặc bỏ thuộc tính không đáng tin |
| Approval target changed | Thay secret/env/SAN sau khi approval | Phải đánh giá/phê duyệt lại |
| Expired approval | Dùng quyết định đã hết hạn để issue/rotate | Deny |
| Unauthorized rotate | Workload identity trực tiếp rotate credential | Deny trừ một quyền đặc biệt được thiết kế |
| Rotation other binding | Controller staging rotate production binding | Deny theo scope controller |
| Premature completed | Issuer cấp version mới, một consumer chưa cập nhật | Không đánh dấu rotation completed |
| Revoked credential | Principal dùng token/lease/key đã revoked | Deny theo semantics và kỳ vọng được thiết kế |
| Unauthorized revoke | Developer revoke secret production ngoài scope | Deny, audit |
| Break-glass TTL | Responder dùng quyền sau thời hạn | Deny, thu hồi grant tự động |
| Missing audit | Một thao tác nhạy cảm không thể ghi audit bắt buộc | Xử lý theo policy, không âm thầm bỏ kiểm soát |

### 18.2. Test quyền gián tiếp

Không dừng ở quyền read-secret API. Với Kubernetes và CI/CD, cần kiểm:

1. Người không có quyền đọc secret có thể **tạo Pod** với ServiceAccount đặc quyền và in env/file ra logs không?
2. Người chỉnh được Deployment có thể đổi image để lấy secret từ runtime không?
3. Người sửa pipeline có thể chạy dưới identity production từ một branch không được tin cậy không?
4. Người chỉnh SecretProviderClass hoặc binding resource có thể yêu cầu controller lấy remote secret tùy ý không?
5. Người có quyền cập nhật label trên secret có thể kích hoạt policy ABAC cho phép không?
6. Người quản trị policy cấp thấp có thể assume role cao hoặc tự thêm action policy:edit không?

Những bài kiểm tra này phải được thiết kế trong **môi trường thử nghiệm được phép**, dùng tài nguyên giả và identity thử nghiệm. Mục đích là phát hiện quyền quá rộng, không phải thử truy cập trái phép vào hệ thống thật.

### 18.3. Dùng test fixture không chứa credential thật

~~~json
{
  "fixture_id": "authorization-secrets-test-01",
  "credential_marker": "FAKE_NONFUNCTIONAL_SECRET_5729",
  "resource": "test-orders-db-staging",
  "allowed_principal": "workload-orders-staging",
  "denied_principals": [
    "workload-orders-production",
    "workload-payments-staging",
    "developer-metadata-reader"
  ],
  "expected": {
    "authorized_read": "allow",
    "unauthorized_read": "deny",
    "catalog_contains_marker": false,
    "audit_contains_marker": false
  }
}
~~~

Chuỗi marker giả **không có khả năng đăng nhập**. Test phải bảo đảm nó không xuất hiện trong catalog API, index, webhook, pipeline log, tracing và export. Một kiểm tra marker đơn lẻ chưa đủ để chứng minh không rò rỉ ở các dạng encode/binary khác; cần thêm kiểm schema, serializer, logs và dữ liệu sao chép.

### 18.4. Acceptance criteria theo hành động

~~~gherkin
Feature: Limit credential privileges by principal and action

Scenario: Authorized workload reads only its credential
  Given the workload has a verified service identity
    And the binding is active in its environment
    And the read action is permitted by current policy
  When the workload requests the credential
  Then the secret provider allows only that scoped read
    And the decision is audited without the credential value

Scenario: Developer can request but not read production secret
  Given the developer owns a supported service
  When the developer requests a managed credential binding
  Then the IDP evaluates the request against ownership and policy
    And no plaintext value is returned to the developer
  When the developer directly attempts credential read
  Then the value-issuing system denies unauthorized access

Scenario: Rotation requires the right controller and scope
  Given a rotation controller is authorized for staging binding A
  When it tries to rotate production binding B
  Then the request is denied and audited
  When it rotates binding A with current approval or policy
  Then the new version must be verified by the consumer
    And completion is not recorded before the agreed lifecycle steps
~~~

Các kịch bản là **đặc tả minh họa**, chưa phải test đã chạy. Khi hiện thực, cần thêm cơ chế token claims, IAM permission, policy version, resource state và event assertions phù hợp provider.

### 18.5. Một test đủ tốt cần bảo vệ cả dữ liệu thật

Không dùng plaintext credential production trong bài tập hay test. Đừng ghi secret vào log rồi tìm bằng grep để “xác nhận” trong hệ thống thật. Kiểm thử trên canary giả, kênh riêng và dữ liệu thử có scope rõ; test xong cần cleanup tài nguyên, tài khoản/role, token và permissions tạm.

## 19. Tình huống A: cấp credential cho HTTP API mới

**Bối cảnh giả định:** developer tạo **orders-api staging** từ template chuẩn và cần PostgreSQL. Service owner thuộc team orders, database được cấp qua self-service API, runtime chạy bằng workload identity riêng.

### 19.1. Phân quyền trước khi có workflow

| Công việc | Principal thực hiện | Quyền chính |
| --- | --- | --- |
| Chọn template, yêu cầu database | Developer team orders | service:create, binding:request trong scope |
| Xác nhận quyền, quota và owner | IDP control plane + policy | policy:evaluate theo resource và caller |
| Tạo credential database | Issuer/provisioning backend | credential:issue đúng profile và target |
| Thiết lập binding với runtime | IDP binding controller | binding:create trong scope đã xác minh |
| Đọc credential để kết nối | orders-api staging workload | credential:read đúng binding |
| Kiểm chứng kết nối | App/service verification | Dùng quyền ứng dụng; báo kết quả không chứa value |
| Rotate trước hạn | Rotation controller | credential:rotate đúng binding/profile |
| Xem trạng thái và lỗi | Developer/service owner | metadata:view và status:read được phân quyền |

**Không có bước nào bắt buộc developer đọc password.**

### 19.2. Luồng đầu cuối

~~~mermaid
sequenceDiagram
    participant Dev as Developer
    participant IDP as IDP API
    participant Policy as Policy / IAM
    participant Issue as Credential issuer
    participant Store as Secret manager
    participant App as orders-api staging
    Dev->>IDP: Create service + request database binding
    IDP->>Policy: Authenticate requester, verify team, scope and quota
    Policy-->>IDP: Allow request
    IDP->>Issue: Issue scoped credential with target binding
    Issue->>Store: Store credential/version and access rules
    Issue-->>IDP: Binding ID / operation status, no plaintext
    IDP-->>Dev: Request status + alias, no plaintext
    App->>Store: Authenticate workload identity, request read
    Store->>Policy: Authorize App to read exact binding
    Policy-->>Store: Allow only scoped read
    Store-->>App: Credential value on authorized path
    App-->>IDP: Connectivity verified, no secret value
    IDP-->>Dev: Usable + support links
~~~

Không bắt buộc secret store tự thực hiện toàn bộ bước identity theo sơ đồ; một broker/sidecar có thể kiểm token và chỉ dẫn backend thực thi tương ứng. Điều quan trọng là **backend không tin IDP đã allow một request trước đây để bỏ qua quyền đọc tại thời điểm cấp giá trị**.

### 19.3. Điều kiện hoàn tất và lỗi

**Hoàn tất:** app staging kết nối được database đúng profile, owner/identity có dấu vết, policy không bị bypass, secret value không có trong catalog/UI/CI/log.

**Các case chưa hoàn tất:**

- Database đã được cấp nhưng role sai, app không chạy được.
- Developer có quyền request nhưng chưa có workload identity hợp lệ.
- Binding đã tạo nhưng principal bị deny vì môi trường không khớp.
- Issuer timeout, chưa rõ token đã được tạo hay chưa.
- Rotation báo issued nhưng app đang giữ connection pool credential cũ.

Không được báo **self-service success** chỉ vì API trả 202 Accepted hoặc tạo được database. Metric nên là **time-to-verified-usability** và tỷ lệ case đủ điều kiện hoàn tất độc lập.

### 19.4. Một kịch bản quyền sai

Giả sử developer team payments tìm được reference **orders-db-staging** trong một trang nội bộ rồi thử dùng service account payments để đọc. Hệ thống phải từ chối dựa trên **workload identity và binding policy**, ngay cả khi tên reference tồn tại và dễ đoán. Đây là acceptance test quan trọng hơn việc ẩn alias trong UI.

## 20. Tình huống B: rotate credential production có nhiều consumer

**Bối cảnh giả định:** một ứng dụng thanh toán production có HTTP API, worker xử lý hàng đợi và batch job mỗi đêm. Các thành phần đang dùng credential liên quan đến database và một certificate mTLS; hệ thống cần rotation do thời hạn hoặc chính sách.

### 20.1. Vì sao không nên cấp một quyền Rotate all?

Một thao tác “xoay tất cả secrets của payments” có thể:

- Ngắt API nếu pool không reconnect.
- Làm worker lỗi vào thời điểm job tiếp theo.
- Khiến certificate mới bị từ chối bởi hệ thống đối tác vì trust chain/SAN.
- Thu hồi credential quá sớm, khi một consumer chưa chuyển.
- Tạo sai quyền vì người thực thi có thể đổi binding sang target khác.

Cần **mô tả chính xác scope, consumer và tác động**, không chỉ cấp quyền theo tên team.

### 20.2. Phân vai đề xuất

| Giai đoạn | Ai chịu trách nhiệm | Bằng chứng |
| --- | --- | --- |
| Khởi tạo yêu cầu | Service owner hoặc lịch controller | Binding/version cần rotate, lý do và thời hạn |
| Đánh giá phụ thuộc | Service owner, SRE/DBA/PKI theo trường hợp | Danh sách API/worker/batch, SLO và phương án khôi phục |
| Phê duyệt thay đổi nhạy cảm | Người có thẩm quyền theo chính sách | Approval ràng buộc operation, target, thời hạn |
| Phát hành version mới | Issuer/PKI controller | Issue event và version metadata đã phân quyền |
| Phân phối | Secret runtime integration | Trạng thái đồng bộ và nhận credential |
| Kiểm chứng | Service owner/verification controller | Kết nối, tác vụ batch, handshake hoặc smoke tests |
| Thu hồi version cũ | Rotation controller hoặc incident responder | Revocation theo điều kiện đã được duyệt |
| Audit và hoàn tất | Platform workflow | Bằng chứng mọi consumer thuộc scope đã đạt |

Không phải mọi case cần approval thủ công; có thể tự động hóa theo profile được duyệt trước, với guardrail rõ. Nhưng việc **không có người bấm Approve** không có nghĩa bỏ kiểm tra policy hoặc trách nhiệm owner.

### 20.3. Quy tắc dừng và phục hồi

- **Routine rotation:** có thể chờ đủ consumer, overlap nếu backend cho phép và đánh giá lỗi trước khi revoke old.
- **Incident rotation:** credential nghi lộ cần xử lý theo mức khẩn cấp và quyết định của incident owner; có thể phải revoke sớm.
- **Không rõ trạng thái backend:** reconcile operation; không phát hành hàng loạt version sau mỗi timeout.
- **Consumer lỗi:** tạm dừng, kiểm tra quyền, version và network; áp rollback/forward-fix đã thiết kế.
- **Policy/approval hết hạn:** ngừng quyền thực thi, xin lại theo target hiện hành nếu cần.

Đối với database schema migration hoặc dữ liệu không thể đảo ngược, rollback secret chỉ là một phần nhỏ của kế hoạch khôi phục; không giả định một nút “Undo” có thể khôi phục toàn bộ dịch vụ.

### 20.4. Tiêu chí thành công

Rotation được xem là completed khi credential/version mới được dùng bởi các consumer trong scope, hành vi/health đạt, trạng thái revoke old đúng policy, audit đầy đủ và không phát tán plaintext. **Certificate issued** hoặc **password updated** chỉ là mốc kỹ thuật trung gian.

## 21. Đo quyền tối thiểu và chất lượng trải nghiệm như một sản phẩm IDP

Đưa IAM, secret store và PKI vào golden path không chỉ nhằm “có chính sách”. Developer cần **hoàn tất công việc có quyền hợp lệ**, nhận được trạng thái dễ hiểu và không phải xin quyền qua chat mỗi lần. Đồng thời đội platform phải chứng minh việc tự động hóa **không mở rộng quyền, bỏ audit hoặc tăng sự cố**.

### 21.1. Scorecard theo từng hành trình

| Hành trình | Kết quả người dùng | Metric chính | Guardrail |
| --- | --- | --- | --- |
| **Request binding** | Workload có kết nối đúng scope được xác minh | Tỷ lệ eligible self-service completion; P50/P90 request-to-usable | Không cross-team/env, không value ở API/catalog |
| **Issue credential** | Credential được cấp đúng consumer/role/TTL | Issuance success theo scope; time-to-issued | Không issue sai SAN/role, không duplicate |
| **Read/use credential** | Workload đúng được truy cập; workload sai bị deny | Authorized access success và latency; deny analysis | Không value trong log, không granted bypass |
| **Routine rotation** | Consumer chuyển version, old xử lý theo policy | Verified rotation before deadline | Không unfinished consumer, không unauthorized revoke |
| **Certificate renewal** | Endpoint TLS/mTLS dùng cert mới được xác minh | Renewal verification trước expiry | SAN/chain/key/trust đúng, private key không lộ |
| **JIT access** | Người có thẩm quyền thực hiện đúng công việc khẩn | Time to authorized operation; grant expiry adherence | MFA/approval/scope/audit đúng |
| **Revocation** | Credential/quyền bị thu hồi khi cần | Time to effective revocation trong scope | Không bỏ consumer ngoài kế hoạch; không mất audit |

**Không đặt mục tiêu “số deny bằng 0”.** Deny có thể chứng minh policy đang ngăn truy cập trái phép. Điều cần theo dõi là **deny đúng lý do, thiếu quyền do cấu hình, lỗi danh tính và trường hợp có nguy cơ**.

### 21.2. Tính self-service completion theo scope

\[
\text{Self-service completion rate} =
\frac{\text{case đủ điều kiện hoàn tất được xác minh không cần can thiệp thủ công ngoài quy trình}}
{\text{tổng case đủ điều kiện có cửa sổ theo dõi phù hợp}}
\]

Một case bị deny đúng vì cố đọc secret ngoài scope có thể là **policy enforcement success**, nhưng không phải **task completion** của yêu cầu có credential dùng được. Một case đủ điều kiện nhưng thiếu quyền do workflow cấu hình sai cần được ghi thành **friction**, không loại khỏi mẫu số để làm đẹp báo cáo.

### 21.3. Định nghĩa baseline và mục tiêu

Trước khi đặt target, đội platform nên:

1. Chọn cohort: loại workload, environment, loại credential và policy profile.
2. Định nghĩa start, eligible, blocked, issued, access_verified, consumer_verified và completed.
3. Thu baseline từ event và quan sát hành trình thực.
4. Phân biệt waiting time, execution time và rework; tách người dùng mới và người dùng đã quen.
5. Xác định guardrail bắt buộc và ngưỡng operational cho sự cố/chi phí.
6. Đặt mục tiêu phù hợp nguồn lực và độ tin cậy dữ liệu; đánh giá theo nhịp pilot.

Không áp một mốc thời gian duy nhất cho **token ngắn hạn staging** và **PKI production có kiểm tra nhiều consumer**. Tốc độ chỉ có giá trị nếu kết quả an toàn và có thể vận hành.

### 21.4. Audit và alert không nên là bí mật mới

Event có thể chứa metadata nhạy cảm về system, principal hoặc secret ID. Áp quyền truy cập cho dashboard/audit, quản lý retention và ẩn dữ liệu không cần thiết. Không đặt token/secret path nhạy cảm làm metric labels công khai hoặc gửi raw provider response vào message bus chỉ để tiện theo dõi.

## 22. Những sai lầm thường gặp khi giới hạn chủ thể

| Sai lầm | Vì sao nguy hiểm | Điều chỉnh |
| --- | --- | --- |
| Người xem catalog có quyền đọc value | Catalog có audience rộng hơn secret store | Chia metadata:view và credential:read |
| Gộp request, approve, issue thành một quyền | Developer có thể tự cấp credential đặc quyền | Phân quyền hành động, scope và SoD theo rủi ro |
| Chỉ dùng role tên “developer” | Đọc chéo đội/production | Bổ sung ABAC theo service, env, purpose, resource |
| Tin service_id người dùng gửi lên | Giả mạo danh tính workload | Kiểm claims đã xác thực, ownership nguồn tin cậy |
| Dùng reference như bearer token | Ai đoán được ID có thể lấy secret | Authorization riêng ở value boundary |
| Cho đổi binding mà không kiểm nguồn/đích | Redirect secret vào consumer khác | Kiểm grant/bind như hành động nhạy cảm |
| Cấp issuer toàn quyền cho controller | Compromise một controller ảnh hưởng mọi team | Mỗi controller có scope resource/action/TTL |
| Coi root token chung là “service account” | Không phân biệt consumer, khó thu hồi | Identity riêng và credential ngắn hạn |
| Chỉ bảo vệ get Secret ở Kubernetes | Người tạo/sửa Pod có thể đọc gián tiếp | Admission, deploy trust, exec/node control |
| CI/CD có quyền production trên mọi branch | Code không tin cậy có thể lấy secret | Job-scoped identity, policy theo repo/env |
| Approve một lần rồi đổi target | Dùng approval hợp lệ cho thay đổi khác | Phê duyệt gắn operation target/scope/version |
| Rotation controller tự báo completed khi issue xong | Consumer còn dùng credential cũ | Kiểm rollout, reload, health và old-version state |
| Thu hồi secret bằng cách xóa entry catalog | Credential vẫn còn hiệu lực trong backend | Revoke ở secret store và kiểm consumer |
| Mọi developer có quyền rotate production | Có thể gây outage và làm sai policy | Request khác execute, approval và guardrail khi cần |
| Operator xem plaintext để debug | Mở rộng phạm vi secret exposure | Status/reason code, JIT chuyên biệt nếu không có cách khác |
| Break-glass không có thời hạn | Quyền khẩn trở thành quyền thường trực | MFA, scope, TTL, cảnh báo và hậu kiểm |
| Token ngắn hạn không cần kiểm quyền | Issuer sai có thể cấp nhiều token | Policy mỗi issue/renew, audit và giới hạn |
| KMS key không export nên không cần kiểm use | Có thể lạm dụng ký/giải mã | Quyền crypto operation và mục đích |
| Chỉ kiểm allow trong test | Bỏ sót quyền leo thang | Negative + indirect-access tests |
| Log raw JWT/provider response để điều tra | Rò secret vào SIEM/tracing | Audit metadata-only, redaction từ nguồn |
| Tối ưu số deny thấp | Dễ dẫn đến nới policy quá rộng | Phân tích lý do denied và nhu cầu hợp lệ |
| Xóa quyền hàng loạt theo inactivity | Batch job thưa hoặc DR thất bại | Review theo dependency và thời hạn quan sát |

## 23. Workshop: dựng ma trận quyền và kiểm chứng cho ba workload

### 23.1. Bối cảnh giả định

Một tổ chức vận hành IDP có:

- **Team orders** tạo HTTP API staging mới, cần database credential read/write.
- **Team payments** có một ứng dụng production, worker và job đêm dùng token của đối tác.
- **Platform PKI** quản lý mTLS certificate cho một gateway production có nhiều replica.

Developer có thể dùng portal, CLI hoặc API. Control plane sử dụng secret store và PKI. Đội platform muốn triển khai self-service nhưng chưa rõ ai có quyền **request, issue, read, rotate, revoke và approve**.

### 23.2. Bài tập A — phân loại principal

Tạo danh sách các principal có thật cho từng workload, bao gồm:

- Người tạo service và service owner.
- Runtime workload identity, job batch identity và pipeline identity.
- Issuer và rotation controller.
- Người có thẩm quyền approve, platform SRE/security, audit viewer.
- Người khôi phục khẩn cấp theo cơ chế được phê duyệt.

Đối với từng principal, viết **nguồn identity**, nơi nó chạy, thời hạn và scope có thể xác minh. Không xem alias hay service ID tự khai là identity.

### 23.3. Bài tập B — ma trận quyền

Điền bảng:

| Principal | metadata:view | binding:request | credential:issue | credential:read/use | credential:rotate | credential:revoke | policy:edit |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Developer orders | ... | ... | ... | ... | ... | ... | ... |
| orders-api staging | ... | ... | ... | ... | ... | ... | ... |
| CI/CD orders | ... | ... | ... | ... | ... | ... | ... |
| payments production worker | ... | ... | ... | ... | ... | ... | ... |
| Rotation controller payments | ... | ... | ... | ... | ... | ... | ... |
| PKI issuer | ... | ... | ... | ... | ... | ... | ... |
| Platform SRE | ... | ... | ... | ... | ... | ... | ... |
| Break-glass responder | ... | ... | ... | ... | ... | ... | ... |

Đối với mỗi ô “allow”, ghi **resource/owner/environment/purpose/TTL** và đường audit. Đối với mỗi ô “approval”, mô tả ai có quyền approve và approval được ràng buộc với thao tác nào. “Không” phải thực sự bị deny ở backend, không chỉ ẩn UI.

### 23.4. Bài tập C — chính sách và kiểm thử

Soạn ít nhất sáu test:

1. Developer orders request binding staging thành công nhưng không đọc plaintext.
2. orders-api staging đọc đúng binding, payments workload không đọc được.
3. Controller staging không thể rotate secret production.
4. Người sửa catalog không thể redirect một secret production về workload của họ.
5. Pipeline không tin cậy không thể assume role production hoặc đọc credential.
6. Certificate issuer từ chối SAN ngoài quyền của gateway.

Thêm các test:

- Approval đã hết hạn không được dùng để issue.
- Break-glass tự hết thời hạn và ghi audit.
- Rotation không completed khi một consumer chưa xác minh.
- Revoke được thực hiện ở backend, không chỉ xóa metadata.
- Data flow catalog/index/log không có secret value.
- Secret manager timeout không tạo admin fallback hoặc duplicate issue.

### 23.5. Bài tập D — quyết định vận hành

Giả định một credential production bị nghi lộ ngay trước job batch quan trọng. Hãy trả lời:

1. Ai có quyền khai báo và điều phối sự cố?
2. Ai được quyền thực thi revoke/rotate và khi nào được break-glass?
3. Những consumer nào bị ảnh hưởng; có cách giữ dịch vụ an toàn không?
4. Có nên chờ overlap như routine rotation, hay cần revoke khẩn?
5. Làm sao audit không ghi plaintext và vẫn truy vết được hành động?
6. Khi nào công việc được xem đã hoàn tất và cần hậu kiểm gì?

Không có một đáp án duy nhất cho toàn bộ hệ thống; quyết định phải dựa trên **mức phơi lộ, ràng buộc an toàn, khả năng chuyển credential và trách nhiệm incident owner**.

### 23.6. Mẫu decision record

~~~yaml
# Mẫu thảo luận, không phải policy engine config.
decision_id: orders-staging-credential-control
workload: orders-api
environment: staging
resource_purpose: database-write
principals:
  requester: orders-team-developer
  consumer: orders-api-workload
  issuer: db-credential-issuer-staging
  rotator: platform-rotator-staging
  audit_viewer: security-auditor-restricted
access_model:
  request_binding: owner-scoped
  issue: issuer-scoped
  read_value: consumer-only
  rotate: controller-scoped
  revoke: controller-or-authorized-incident-workflow
  policy_edit: independently-controlled
conditions:
  - "Verified identity, service ownership and environment"
  - "Purpose matches database privilege"
  - "No production access from staging principal"
  - "Default deny and audit metadata-only"
evidence:
  - "Authorized consumer can access resource"
  - "Cross-team and cross-environment access denied"
  - "Issued and rotated credentials stay out of catalog"
  - "Rotation completed only after consumer verification"
decision_status: proposed-for-pilot
~~~

### 23.7. Câu hỏi tự kiểm tra

1. Vì sao người có quyền yêu cầu provisioning không nhất thiết được đọc credential?
2. **Issue** và **grant** khác nhau như thế nào?
3. Vì sao ownership không tự cấp quyền đọc mọi private key của service?
4. Tại sao phải kiểm cả binding:update lẫn credential:read?
5. Khi nào rotation cần phê duyệt riêng và thông tin nào phải được gắn vào approval?
6. Vì sao short-lived credential không thay thế authorization?
7. Kubernetes role không có get Secrets vẫn có thể gây lộ secret bằng đường nào?
8. Một KMS key không export được vẫn có rủi ro gì nếu quyền ký quá rộng?
9. Làm thế nào giới hạn certificate issuer chỉ ký SAN thuộc service?
10. Break-glass khác quyền operator thường trực ra sao?
11. Một audit record cần có dữ liệu nào và tuyệt đối không chứa gì?
12. Nếu issuer đã cấp token nhưng một consumer chưa refresh, trạng thái rotation là gì?
13. Khi nào nên từ chối hành động mới nếu policy/identity provider không sẵn sàng?
14. Có thể đo self-service success mà không làm yếu guardrail bằng cách nào?
15. Vì sao dùng chung một token admin giữa nhiều đội làm tăng blast radius?

## 24. Checklist nghiệm thu quyền đọc, cấp và xoay vòng credential

### 24.1. Danh tính, policy và ownership

- [ ] Mỗi principal có **danh tính riêng được xác thực**, không dựa vào service_id tự khai.
- [ ] User, workload, CI runner, issuer, rotator, operator và auditor có role/identity phù hợp.
- [ ] **Metadata:view**, **credential:read**, **credential:issue**, **binding:update**, **credential:rotate**, **credential:revoke** và **policy:edit** tách biệt.
- [ ] Chính sách mặc định từ chối khi thiếu quyền, thông tin owner hoặc identity không hợp lệ.
- [ ] Resource được giới hạn theo **service/team/tenant, environment, purpose và data classification**.
- [ ] Thuộc tính ABAC dùng trong authorization có nguồn tin cậy và quyền sửa hạn chế.
- [ ] Quyền request, approve, execute và audit có tách trách nhiệm theo rủi ro.
- [ ] Approval bị ràng buộc target/action/scope/version/expiry; thay đổi target phải đánh giá lại.
- [ ] Có access review khi owner, team, workload hoặc vòng đời service thay đổi.

### 24.2. Đọc và phát hành

- [ ] Quyền xem catalog không tự cho phép **đọc plaintext**.
- [ ] Secret store hoặc nơi cấp giá trị kiểm tra quyền hiện hành, không tin reference như bearer credential.
- [ ] Workload chỉ đọc credential cần thiết qua identity và kênh runtime phù hợp.
- [ ] Không dùng root/admin token chung làm đường mặc định.
- [ ] Issuer bị giới hạn role, TTL, purpose, quota và loại credential được phép tạo.
- [ ] Thao tác grant/bind được kiểm cả nguồn và đích, chống confused-deputy.
- [ ] Không cho tự issue hoặc thay policy bằng cách sửa form/label của catalog.
- [ ] Khi timeout issue, có operation ID, reconciliation và idempotency phù hợp.
- [ ] API/CLI/UI không thu thập hoặc trả plaintext khi người dùng chỉ cần yêu cầu binding.
- [ ] Permission trong Kubernetes, CI/CD, Pod exec/debug, controller và node được đánh giá như **đường đọc gián tiếp**.

### 24.3. Xoay vòng, thu hồi và ngoại lệ

- [ ] Rotation có scope, owner, trạng thái, điều kiện hoàn tất và phương án khôi phục.
- [ ] Service owner có thể yêu cầu thao tác nhưng không tự có quyền issue/rotate mọi target.
- [ ] Controller được phép rotate chỉ những binding và môi trường được giao.
- [ ] Có policy riêng cho routine rotation và incident-driven revocation.
- [ ] **Rotation completed** chỉ sau khi consumer được xác minh và old version xử lý đúng.
- [ ] Certificate issuance kiểm SAN, key usage, trust scope và thẩm quyền CA.
- [ ] Private key/CA signing key không hiển thị trong catalog; quyền **crypto:use** cũng được kiểm.
- [ ] Revocation được thực thi tại backend và được đối soát, không chỉ xóa catalog metadata.
- [ ] JIT/break-glass có scope, expiry, điều kiện kích hoạt, audit, alert và hậu kiểm.
- [ ] Đã kiểm ảnh hưởng consumer, batch schedule, connection pool và replica trước thay đổi production.

### 24.4. Kiểm thử, vận hành và trải nghiệm

- [ ] Có positive tests cho đường allow thực tế.
- [ ] Có negative tests cho cross-team, cross-environment, wrong purpose và unauthorized actions.
- [ ] Có test leo thang qua **binding redirect, policy label, pipeline identity và Kubernetes workload editing**.
- [ ] Có test approval hết hạn/sai target, JIT hết hạn và controller cố rotate ngoài scope.
- [ ] Có test provider outage, timeout, retry, duplicate issue, partial rotation và cleanup.
- [ ] Audit có principal, action, resource, result, policy version, time và correlation ID **không chứa value**.
- [ ] Catalog, index, log, metrics, webhook, export và support ticket không phát tán secret.
- [ ] Developer được hướng dẫn cách xem trạng thái và xin quyền hợp lệ, không phải copy password.
- [ ] Có metric theo case về verified completion, wait time, lỗi auth/policy, rotation backlog và manual support.
- [ ] Không tối ưu “giảm deny” bằng cách nới quyền; đánh giá deny theo nguyên nhân.
- [ ] Có owner vận hành, runbook, cơ chế cảnh báo và quy trình review/thu hồi định kỳ.
- [ ] Golden path đã thử với workload thực sự đủ điều kiện, bảo đảm ứng dụng **dùng được credential đúng policy**.

## 25. Kết luận ứng dụng

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, khả năng tự phục vụ hiệu quả không có nghĩa developer, platform operator hoặc một controller phải được trao quyền đọc, cấp và xoay vòng **mọi** credential. IDP nên cho phép người dùng **nêu nhu cầu và theo dõi kết quả**, còn mỗi thao tác nhạy cảm được thực hiện bởi **principal chuyên biệt**: người request, policy/approver, issuer, runtime consumer, rotation controller và incident responder.

Để thực hiện, cần **xác thực danh tính thật**, giới hạn principal × action × resource × context, áp least privilege và separation of duties, kiểm quyền ở **nơi credential thực sự được cấp**, bảo vệ cả những đường đọc gián tiếp qua CI/Kubernetes, quản lý approval/JIT/break-glass theo thời hạn và audit không chứa secret value. Với TLS/mTLS và KMS, phải phân biệt quyền cấp certificate, quyền sử dụng private key hoặc thao tác ký và quyền gia hạn/thu hồi.

Một golden path chỉ đạt mục tiêu khi developer **hoàn thành công việc trong phạm vi quyền được phép**, workload nhận được credential phù hợp, rotation được xác minh ở consumer và không có quyền rộng hay bí mật bị phát tán để đổi lấy tốc độ. Đây là nền tảng để **service catalog, template, self-service API, chính sách bảo vệ và vận hành IDP** trở thành một sản phẩm nội bộ đáng tin cậy.
