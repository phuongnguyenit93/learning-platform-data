# Quyền trên portal không khớp quyền thực tế của hệ thống thực thi

Một developer đăng nhập vào Internal Developer Platform (IDP), nhìn thấy nút tạo database và gửi request thành công. Tuy nhiên, workflow phía sau lại dùng một service account có quyền rộng hơn quyền của developer. Ở tình huống khác, portal cho biết người dùng có quyền deploy nhưng Kubernetes hoặc cloud provider từ chối thao tác vì identity thực thi thiếu role. Cũng có trường hợp người dùng không thấy nút xóa trên giao diện nhưng vẫn gọi trực tiếp API và xóa được resource.

Đây là nhóm sự cố xảy ra khi quyền được hiển thị hoặc kiểm tra ở portal khác với quyền được thực thi tại API, workflow worker và hệ thống đích. Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Vì nền tảng có thể điều phối nhiều hệ thống và credential, mô hình authorization phải nhất quán từ danh tính người yêu cầu đến principal thực hiện side effect. Bài viết phân tích các lớp quyền, nguyên nhân lệch, rủi ro confused deputy và privilege escalation, cách thiết kế delegation an toàn, kiểm tra effective permissions, phát hiện drift, kiểm thử và xử lý sự cố.

## 1. Hiểu đúng vấn đề: portal permission và execution permission

Portal thường hiển thị capability dựa trên role, group, entitlement hoặc policy mà nó biết. Nhưng hành động thực tế được thực hiện qua nhiều thành phần: API gateway, backend service, workflow engine, worker, provider adapter và hệ thống đích như Git provider, Kubernetes hoặc cloud API.

Mỗi thành phần có thể dùng một identity và permission set khác nhau. Nếu chỉ kiểm tra quyền ở portal, hệ thống có thể cho phép một hành động mà backend không nên thực hiện; hoặc từ chối nhầm một hành động mà policy thực tế cho phép.

### 1.1. Phân biệt các khái niệm

| Khái niệm | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| Authentication | Ai đang gọi? | Developer đăng nhập qua SSO |
| Authorization | Actor này được phép làm gì trên resource nào? | Thành viên team A được tạo service trong staging |
| Delegation | Backend được phép hành động thay actor trong phạm vi nào? | Worker tạo repository theo request đã được kiểm tra |
| Execution identity | Principal nào thực sự gọi hệ thống đích? | Workload identity hoặc cloud role của worker |
| Effective permission | Tập quyền thực tế sau khi áp dụng group, role, policy, scope và deny rules | Role được assume nhưng bị permission boundary giới hạn |
| UI visibility | Portal có hiển thị action hay không? | Nút Delete bị ẩn với viewer |

Ẩn nút chỉ cải thiện trải nghiệm. Nó không phải security boundary. Mọi API và workflow có side effect đều phải tự xác minh authorization theo ngữ cảnh tin cậy.

### 1.2. Một request có nhiều principal

Trong một journey có thể xuất hiện:

- **Human principal:** developer hoặc approver khởi tạo/duyệt request.
- **Portal/API principal:** identity của frontend hoặc client gọi API.
- **Backend workload principal:** service account mà API dùng để xử lý request.
- **Workflow worker principal:** identity của worker thực hiện một bước cụ thể.
- **Provider principal:** role, service account hoặc token được dùng khi gọi hệ thống đích.
- **Target resource owner:** team/service được gắn ownership và chịu trách nhiệm với resource.

Các principal này có thể khác nhau. Hệ thống phải ghi nhận ai yêu cầu, ai phê duyệt, ai thực thi và quyền nào cho phép side effect.

### 1.3. Không suy ra quyền từ một màn hình

Portal có thể dùng cache group membership, role mapping hoặc catalog metadata. Những dữ liệu này có thể stale, thiếu scope hoặc không phản ánh policy của provider. Quyết định cuối phải được kiểm tra ở server side, gần nơi thực hiện hành động nhất và theo nguồn quyền có thẩm quyền.

## 2. Authorization phải xuyên suốt toàn bộ execution path

Một mô hình an toàn cần xác định policy enforcement point tại từng ranh giới. Không có một lần kiểm tra ở UI hoặc API gateway nào thay thế được mọi kiểm tra sau đó.

### 2.1. Luồng kiểm tra quyền tham khảo

```mermaid
flowchart TD
    A[Developer authenticates with SSO] --> B[Portal builds capability view]
    B --> C[API receives request and actor context]
    C --> D[Authorize actor, action, resource and environment]
    D -->|Denied| X[Return safe denial and audit]
    D -->|Allowed| E[Create scoped operation]
    E --> F[Worker validates operation and delegation]
    F --> G[Assume constrained execution identity]
    G --> H[Target provider enforces its own policy]
    H -->|Denied| Y[Record provider denial and reconcile]
    H -->|Allowed| I[Perform side effect and audit]
    I --> J[Update operation and catalog]
```

### 2.2. Những điểm cần enforcement

1. **Portal/API boundary:** xác thực actor, tenant, action và resource scope.
2. **Backend operation creation:** lưu actor context và authorization decision có version.
3. **Workflow dispatch:** chỉ worker đúng loại được nhận operation; message không tự mang quyền vô hạn.
4. **Worker execution:** xác minh operation, delegation scope, expiry và execution identity.
5. **Provider boundary:** provider IAM/RBAC tiếp tục áp dụng quyền thực tế.
6. **Resource access sau provisioning:** workload identity và owner permissions được kiểm tra riêng.

### 2.3. Fail closed ở thao tác nhạy cảm

Nếu policy service, identity provider hoặc permission mapping không khả dụng, hành động tạo/sửa/xóa production resource nên bị từ chối hoặc chuyển sang trạng thái chờ theo policy. Không tự động chuyển sang service account rộng quyền để “giúp request chạy tiếp”.

### 2.4. Kiểm tra quyền gần side effect

Quyền có thể bị thu hồi sau khi request được nhận nhưng trước khi worker thực thi. Với thao tác nhạy cảm, worker cần kiểm tra lại điều kiện authorization hoặc xác minh delegation còn hiệu lực ngay trước side effect. Cách xử lý operation đã được chấp nhận khi quyền thay đổi phải được định nghĩa rõ.

## 3. Mô hình authorization: subject, action, resource và context

Một quyết định authorization không nên chỉ dựa trên role name. Cần xác định actor, hành động, resource, environment và các điều kiện liên quan.

### 3.1. Bốn thành phần cơ bản

- **Subject:** user, group, workload identity hoặc service principal.
- **Action:** create, read, update, delete, deploy, approve, rotate hoặc decommission.
- **Resource:** service, repository, database, namespace, secret reference hoặc environment.
- **Context:** owner team, tenant, environment, region, classification, request risk và thời điểm.

Ví dụ: `developer` có thể `create` một `database` trong project thuộc `team-orders` ở `staging`, nhưng không có quyền `delete` database production.

### 3.2. RBAC và ABAC

RBAC (Role-Based Access Control) gán quyền qua role như `service-developer`, `service-owner`, `platform-operator` hoặc `security-approver`. Nó dễ hiểu và quản lý khi role set ổn định.

ABAC (Attribute-Based Access Control) đánh giá thuộc tính của subject, resource và context, ví dụ owner team, environment, data classification, resource tag hoặc thời gian. ABAC hữu ích khi quyền phụ thuộc nhiều điều kiện, nhưng policy cần dễ giải thích và kiểm thử.

Một IDP có thể kết hợp RBAC để xác định capability chung và ABAC để giới hạn scope. Tránh tạo role quá rộng chỉ để giảm số lượng policy.

### 3.3. Resource scope phải rõ

Quyền `deploy` không đủ nếu không biết deploy service nào, namespace nào và environment nào. Scope có thể gồm organization, project, team, service, resource, region và environment. Nếu thiếu scope, backend có thể vô tình áp dụng quyền ở phạm vi rộng hơn dự kiến.

### 3.4. Deny, inheritance và permission boundary

Effective permission có thể chịu ảnh hưởng của group inheritance, organization policy, explicit deny, permission boundary, resource policy và role assumption. UI không nên tự tính một tập quyền đơn giản từ role label rồi xem đó là kết quả cuối.

### 3.5. Decision cần giải thích được

Policy decision nên có `allow/deny`, reason code, policy version, subject/resource scope và thời điểm đánh giá. Thông tin chi tiết có thể được giới hạn theo quyền, nhưng cần đủ để developer biết hành động tiếp theo và operator điều tra.

## 4. Các nguyên nhân thường làm quyền bị lệch

Quyền trên portal và quyền thực thi có thể khác nhau vì nhiều hệ thống cập nhật và diễn giải identity không đồng nhất.

### 4.1. Group/role mapping bị stale

Developer vừa được thêm vào team nhưng portal chưa refresh group claim; hoặc user đã rời team nhưng cache vẫn cho phép action. Sync SCIM, directory hoặc identity provider có thể có độ trễ.

### 4.2. Portal dùng role khác với backend

Portal hiểu `service-owner` là có quyền deploy, trong khi API chỉ nhận `deployment-admin`. Ngược lại, backend có thể tin một claim `platform-admin` mà portal không hiển thị.

### 4.3. Backend dùng credential quá rộng

API hoặc worker dùng một service account có quyền admin trên nhiều project. Nếu backend chỉ xác minh user đã đăng nhập mà không kiểm tra user có quyền trên resource cụ thể, mọi user có thể gián tiếp sử dụng quyền của service account.

### 4.4. Scope bị mất khi đi qua queue

Request ban đầu chứa team/project/environment nhưng worker chỉ nhận service ID. Worker tự suy ra project hoặc dùng default account, dẫn đến resource được tạo sai tenant hoặc sai environment.

### 4.5. Token audience, issuer hoặc subject không đúng

Backend có thể chấp nhận token dành cho service khác, trust issuer không đúng hoặc không kiểm tra subject. Token hợp lệ về chữ ký chưa chắc được phát hành cho API và action hiện tại.

### 4.6. Cache authorization không có invalidation

Portal, API gateway và backend có cache riêng. Nếu revoke role nhưng cache còn hiệu lực quá lâu, quyền cũ vẫn hoạt động. Cache key thiếu tenant/environment có thể làm decision của một scope bị dùng nhầm cho scope khác.

### 4.7. Provider IAM thay đổi độc lập

Cloud role, Kubernetes RoleBinding, Git organization team hoặc secret policy có thể được thay đổi trực tiếp ngoài IDP. Portal vẫn hiển thị permission snapshot cũ.

### 4.8. Policy drift giữa các environment

Staging có role mapping khác production; sandbox có quyền rộng hơn thật; một plugin dùng service account riêng chưa được đưa vào inventory. Điều này khiến PoC pass nhưng production bị deny hoặc ngược lại.

### 4.9. Implicit trust trong workflow

Worker tin payload từ queue hoặc message metadata do caller kiểm soát. Nếu attacker có thể sửa `ownerTeam`, `environment`, `providerAccount` hoặc `roleArn`, họ có thể chuyển request sang scope khác.

## 5. Rủi ro confused deputy và privilege escalation

IDP thường có quyền tạo resource thay developer. Điều này khiến nền tảng trở thành một deputy có quyền cao. Nếu nó không giữ đúng ranh giới giữa quyền người yêu cầu và quyền của worker, một request hợp lệ ở lớp ngoài có thể kích hoạt hành động vượt quyền.

### 5.1. Confused deputy là gì?

Confused deputy xảy ra khi một thành phần có quyền hợp pháp bị lừa hoặc bị yêu cầu sử dụng quyền đó cho một actor không được phép. Ví dụ worker có quyền tạo database trong mọi project. Developer không có quyền production nhưng gửi request với `project=prod-payments`; nếu backend không kiểm tra actor scope và chỉ dùng credential worker, worker trở thành confused deputy.

### 5.2. Ví dụ privilege escalation

- Developer sửa payload để thay `ownerTeam` thành team khác.
- User gọi trực tiếp endpoint bị ẩn trên portal.
- Worker dùng role admin thay cho identity đã được giới hạn theo service.
- Plugin cho phép truyền tên role hoặc provider account tùy ý.
- API nhận resource ID nhưng không kiểm tra object thuộc tenant của actor.
- Approval được ghi nhận cho một request nhưng có thể tái sử dụng cho request khác.
- Token của một service được dùng tại API audience khác.

### 5.3. BOLA/IDOR trong API

Broken Object Level Authorization xảy ra khi API kiểm tra người dùng đã đăng nhập nhưng không xác minh họ có quyền trên object được tham chiếu. Đổi `serviceId`, `operationId`, `namespace` hoặc `secretRef` trong URL/body có thể làm lộ hoặc sửa resource của team khác.

### 5.4. Quyền của worker không được truyền ngược thành quyền của user

Một worker có thể cần quyền kỹ thuật để tạo resource. Quyền đó phải bị ràng buộc bằng delegation do backend tạo sau khi authorization thành công. Không cho user tự khai báo role, account, project hoặc credential mà worker sẽ assume.

### 5.5. Tác động có thể xảy ra

Rủi ro gồm tạo resource trái phép, đọc hoặc ghi dữ liệu team khác, deploy artifact không được duyệt, tiết lộ secret, xóa resource production, vượt quota/budget, phá audit trail và làm mất niềm tin vào self-service platform.

## 6. Thiết kế delegation an toàn cho workflow

Delegation cho phép backend thực hiện một thao tác thay mặt user trong phạm vi cụ thể. Nó phải được tạo từ một authorization decision đáng tin, có giới hạn và có thể audit.

### 6.1. Hai mô hình thường gặp

**User-delegated identity:** backend lấy token/credential có delegation từ identity provider và gọi target service trong quyền được user ủy quyền. Mô hình này giúp target system nhìn thấy actor, nhưng cần quản lý token exchange, audience, expiry và scope.

**Constrained workload identity:** worker dùng identity của chính nó, nhưng backend kiểm tra actor và tạo operation/delegation record giới hạn resource/action. Worker chỉ có quyền kỹ thuật tối thiểu cần thiết; policy engine bảo đảm request hợp lệ trước khi thực thi. Target audit cần liên kết worker principal với actor gốc.

Hai mô hình có thể kết hợp. Không có mô hình nào tự động an toàn nếu scope không được kiểm tra.

### 6.2. Delegation record

Một record nội bộ có thể chứa:

- Actor ID và identity issuer.
- Operation ID và request ID.
- Action được phép.
- Resource scope: tenant, team, service, environment và resource type.
- Policy decision ID/version.
- Approver identity nếu cần.
- Execution identity được phép sử dụng.
- Issued time, expiry và revocation state.
- Idempotency key và correlation ID.

Record cần được tạo phía server và bảo vệ khỏi sửa đổi bởi client. Không nhúng credential dài hạn hoặc secret value vào queue message.

### 6.3. Giới hạn thời gian và phạm vi

Delegation nên có thời hạn ngắn phù hợp với operation, action cụ thể và resource scope cụ thể. Ví dụ cho phép `create` database cho `orders-api` trong `staging` ở project đã xác định; không cho phép `delete` bất kỳ database nào.

### 6.4. Kiểm tra lại trước side effect

Worker xác minh delegation còn hiệu lực, operation chưa bị cancel, resource scope không thay đổi và policy version đáp ứng yêu cầu. Với thao tác nguy hiểm hoặc approval-sensitive, có thể cần reauthorize gần thời điểm thực thi.

### 6.5. Không tin các trường do caller tự chọn

`ownerTeam`, `tenantId`, `environment`, `providerAccount`, `roleArn` và `namespace` phải được resolve/validate từ context tin cậy. Nếu caller gửi các trường này để chọn scope, server phải kiểm tra actor có quyền trên scope đó.

## 7. Least privilege cho API, worker và provider adapter

Ngay cả khi authorization logic có lỗi, execution identity bị giới hạn sẽ giảm blast radius.

### 7.1. Tách identity theo chức năng

Không dùng một service account admin cho portal API, workflow engine, repository provisioner, database provisioner và deployment controller. Tách identity theo nhiệm vụ và provider boundary.

### 7.2. Giới hạn theo resource và environment

Worker database staging không cần quyền trên production. Plugin tạo repository không cần quyền đọc secret. Deployment worker chỉ nên deploy vào namespace/environment được phân công.

### 7.3. Short-lived credentials

Ưu tiên token hoặc role session ngắn hạn, cấp theo operation. Tránh static key lâu dài trong config hoặc environment variable. Rotation và revocation phải có test.

### 7.4. Permission boundary và deny policy

Khi provider hỗ trợ, dùng permission boundary, organization policy, resource policy hoặc explicit deny để giới hạn quyền tối đa. Một role được assume không thể vượt qua boundary dù policy gắn trực tiếp có allow rộng.

### 7.5. Tách requester và approver

Với production, destructive action hoặc resource nhạy cảm, policy có thể yêu cầu separation of duties. Người yêu cầu không tự phê duyệt request của chính mình nếu policy yêu cầu độc lập.

### 7.6. Plugin trust boundary

Plugin không nên kế thừa toàn bộ credential của host. Cấp capability theo plugin, giới hạn API/secret access, kiểm tra publisher/version và audit các thao tác. Một plugin bị compromise không được phép sử dụng identity của mọi worker.

## 8. Đồng bộ identity, group membership và role mapping

Identity lifecycle là nguồn drift phổ biến. Cần có quy tắc provisioning, update và deprovision rõ ràng.

### 8.1. Identity source có thẩm quyền

Xác định hệ thống nào là nguồn chính cho user, group, employment status và team membership. Portal không nên tự tạo role membership độc lập nếu directory hoặc identity governance system mới là nguồn có thẩm quyền.

### 8.2. SCIM và group synchronization

Nếu dùng SCIM hoặc đồng bộ group, theo dõi sync status, last successful sync, error và lag. Xử lý membership removal và nested group theo semantics rõ. Không giả định group claim trong token luôn được cập nhật tức thời.

### 8.3. Token claim freshness

Token có thể còn hiệu lực sau khi user bị thu hồi role. Với action nhạy cảm, cân nhắc token lifetime ngắn, revocation/session check hoặc policy lookup gần thời điểm thực thi. Ghi rõ mức trễ revoke tối đa được chấp nhận.

### 8.4. Role mapping có version

Mapping giữa IdP group, IDP role và provider role cần được quản lý như cấu hình có version. Thay đổi mapping phải có review, test và rollout; không sửa thủ công ở production mà không audit.

### 8.5. Reconciliation

Job định kỳ đối chiếu portal entitlements với group source, provider IAM/RBAC và execution identities. Kết quả cần phân loại drift: expected, transient, stale projection hoặc unauthorized change. Reconciliation không tự động cấp thêm quyền để ép các hệ thống khớp nhau.

## 9. Policy decision và permission preview

Developer cần hiểu vì sao một action được phép hoặc bị từ chối. Operator cần có bằng chứng về policy đã áp dụng. Một policy decision contract rõ giúp giảm khác biệt giữa UI và execution.

### 9.1. Decision input

- Subject: actor ID, groups, roles và authentication assurance.
- Action: operation cụ thể.
- Resource: ID, owner, environment, classification.
- Context: time, source, risk, approval và request attributes.
- Policy bundle/version và relevant resource state.

### 9.2. Decision output

Một response có thể gồm `allow/deny`, reason code, policy version, decision ID, scope và `validUntil`. Không trả toàn bộ policy nội bộ hoặc thông tin về resource khác cho caller không có quyền.

### 9.3. Permission preview trong portal

Trước khi submit, portal có thể hiển thị action mà user có thể thực hiện trên resource cụ thể và lý do. Preview chỉ mang tính thông tin tại thời điểm kiểm tra. Server vẫn phải authorize lại khi request thực sự được gửi.

### 9.4. Cùng policy engine hoặc contract

Portal và backend nên dùng cùng policy service/bundle hoặc contract semantics tương thích. Nếu portal có rule riêng để hiển thị nút, cần kiểm tra rằng rule đó không được xem là authorization cuối cùng.

### 9.5. Decision freshness

Decision có thể hết hạn khi group, resource owner, policy hoặc environment thay đổi. Dùng TTL phù hợp và invalidation theo sự kiện. Không cache allow decision dài hơn thời gian revoke mà tổ chức chấp nhận.

## 10. Các kiểu lệch quyền thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Kiểm tra đầu tiên | Hướng khắc phục |
|---|---|---|---|
| Portal cho phép, provider từ chối | Worker thiếu role hoặc provider policy thay đổi | Execution principal, provider denial code | Sửa role scope đúng; cập nhật permission preview |
| Portal từ chối, API vẫn thực thi | UI-only check hoặc endpoint thiếu authorization | Gọi API trực tiếp với actor không đủ quyền | Thêm server-side object/action authorization |
| User team A tạo resource cho team B | Caller kiểm soát owner/tenant field hoặc confused deputy | Request claims, delegation record, resource tags | Resolve owner từ trusted context và enforce scope |
| User bị remove nhưng vẫn có quyền | Token/cache/group sync stale | Token issue time, sync lag, decision cache | Shorten freshness, revoke sessions, reauthorize |
| Staging pass, production fail | Role/policy drift giữa environment | Policy version, provider role, environment mapping | Policy parity test và versioned config |
| Worker có quyền admin rộng | Shared service account | IAM policy và worker inventory | Tách identity, least privilege, boundary/deny |
| Approval có nhưng action bị từ chối | Approval scope/expiry không khớp operation | Approval request ID, resource scope, expiry | Bind approval với payload hash và exact scope |
| Resource tạo sai project | Scope bị mất hoặc default account sai | Queue payload, worker config, provider request | Explicit immutable context và validation |

### 10.1. Portal allow, provider deny

Đây thường là lỗi availability/consistency hoặc mapping. Không tự động tăng quyền provider role cho toàn bộ worker. Xác định chính xác action, resource và principal bị từ chối; sau đó cập nhật mapping hoặc báo lỗi dễ hiểu cho user.

### 10.2. Portal deny, API allow

Đây là dấu hiệu có thể dẫn tới privilege escalation. Ưu tiên chặn đường API thiếu authorization, rà soát log side effect, kiểm tra resource đã thay đổi và đánh giá phạm vi actor có thể khai thác.

### 10.3. User bị thu hồi nhưng operation đang chạy

Policy phải quy định operation đã accepted có được tiếp tục không. Với action rủi ro thấp, có thể cho hoàn tất trong delegation đã cấp; với action nhạy cảm, có thể hủy hoặc yêu cầu reauthorization. Không để behavior phụ thuộc ngẫu nhiên vào thời điểm worker lấy message.

## 11. Kiểm thử quyền ở mọi boundary

Authorization testing phải xác minh cả allow và deny path. Test UI đơn thuần không đủ.

### 11.1. Ma trận subject/action/resource

| Subject | Action | Scope | Kết quả mong đợi |
|---|---|---|---|
| Developer team A | Create service | Team A / dev | Allow |
| Developer team A | Read service | Team B / production | Deny |
| Developer team A | Delete database | Team A / production | Deny hoặc approval theo policy |
| Service owner A | Deploy | Service A / staging | Allow |
| Service owner A | Change policy | Organization | Deny |
| Approver | Approve request | Đúng scope và không tự duyệt | Allow |
| Requester | Approve chính request của mình | Production protected action | Deny nếu separation-of-duties áp dụng |
| Worker identity | Create resource | Scope được delegation cấp | Allow |
| Worker identity | Create resource | Project ngoài delegation | Deny |

### 11.2. Test direct API

Gọi trực tiếp API với token của actor thiếu quyền, thay object ID, đổi tenant, sửa owner/environment và replay request. Xác minh server từ chối trước khi có side effect. Kiểm tra cả GET/list để tránh data leakage.

### 11.3. Test delegation và worker

- Worker từ chối delegation hết hạn hoặc bị revoke.
- Worker không thể thay action/resource scope trong message.
- Queue message không chứa credential có thể replay ngoài operation.
- Worker chỉ assume role được chỉ định từ server-side record.
- Provider audit liên kết execution identity với actor/operation.
- Retry không tạo side effect vượt scope hoặc duplicate.

### 11.4. Test lifecycle và cache

Thêm user vào group, xóa user khỏi group, thay owner, revoke role và cập nhật policy. Đo thời gian portal/API/worker phản ánh thay đổi. Test token cũ, cache stale và event sync delay.

### 11.5. Test environment parity

Chạy cùng authorization suite ở development, staging và production-like environment. So sánh role mapping, provider policies, workload identity và deny rules. Không dùng credential admin của test runner để làm mất tác dụng của test.

### 11.6. Negative tests là bắt buộc

Test phải chứng minh actor không đủ quyền không thể truy cập qua đường vòng: endpoint cũ, plugin API, webhook, retry endpoint, operation status hoặc provider adapter trực tiếp.

## 12. Logging, audit và observability cho authorization

Khi có sự cố quyền, log cần cho biết decision và execution context mà không làm lộ token hoặc secret.

### 12.1. Audit event cần có

- Actor ID và issuer.
- Operation ID, request ID và correlation/trace ID.
- Action, resource ID và scope.
- Decision allow/deny và reason code.
- Policy bundle/version và decision ID.
- Execution principal/role session.
- Provider target/account/project/namespace.
- Approval ID, approver và expiry nếu có.
- Timestamp, result và provider request ID.

### 12.2. Không log credential

Không ghi access token, refresh token, secret value, private key hoặc full authorization header. Redact request payload và provider response nếu có thể chứa thông tin nhạy cảm.

### 12.3. Correlation xuyên suốt

Giữ operation/correlation ID qua API, queue, worker, provider adapter và target system audit. Nếu provider audit dùng request ID riêng, lưu mapping để điều tra.

### 12.4. Metrics cần theo dõi

- Authorization deny rate theo action/resource class.
- Provider permission failure rate.
- Portal/API decision mismatch.
- Permission sync lag và stale decision age.
- Delegation expiry/revocation failure.
- Operation bị chặn ở worker do context mismatch.
- Số execution identities có quyền rộng hơn baseline.
- Số resource được tạo bởi principal không khớp ownership policy.

Không đưa user ID hoặc resource ID có cardinality cao vào metric labels; dùng logs/traces để truy vấn chi tiết.

### 12.5. Alert có ngữ cảnh

Alert khi một worker đột ngột nhận nhiều provider 403, một execution identity thực hiện action ngoài baseline, permission mismatch tăng hoặc một service account dùng ở nhiều tenant bất thường. Alert cần runbook và owner.

## 13. Xử lý sự cố khi quyền hiển thị và quyền thực thi không khớp

Khi phát hiện mismatch, cần bảo vệ resource trước, xác định phạm vi, sau đó khôi phục permission model và đối chiếu side effect.

### 13.1. Phân loại severity

- **Security incident:** user có thể thực hiện action ngoài quyền, truy cập tenant khác hoặc worker dùng quyền vượt scope.
- **Availability/configuration issue:** portal allow nhưng provider deny, không có side effect trái phép.
- **Data consistency issue:** catalog/portal hiển thị quyền hoặc ownership stale.
- **Policy rollout issue:** role mapping hoặc policy version mới gây deny hàng loạt.

Nếu chưa xác định được liệu có unauthorized side effect hay không, xử lý thận trọng như security incident cho đến khi có bằng chứng.

### 13.2. Các bước phản ứng

1. **Contain:** tạm dừng operation type/worker/credential bị nghi ngờ hoặc giới hạn scope bị ảnh hưởng.
2. **Preserve evidence:** giữ audit, operation, provider request và identity logs; không xóa log hoặc sửa lịch sử.
3. **Determine principals:** xác định actor, backend, worker và provider principal.
4. **Reconstruct decision:** xem policy version, group claims, delegation và approval tại thời điểm request.
5. **Check side effects:** liệt kê resource đã tạo/sửa/xóa và quyền đã cấp.
6. **Revoke/rotate:** thu hồi token, role session hoặc credential bị lộ/được cấp sai.
7. **Repair:** sửa mapping, scope, policy enforcement hoặc ownership.
8. **Reconcile:** đối chiếu portal, catalog, provider và desired state.
9. **Validate:** chạy negative/positive authorization tests trước khi mở lại.
10. **Communicate:** thông báo owner và consumer bị ảnh hưởng theo incident process.

### 13.3. Khi provider từ chối hợp lệ

Nếu execution identity thiếu quyền đúng như thiết kế, không nên nâng quyền rộng để bỏ qua lỗi. Cập nhật permission mapping hoặc thay đổi workflow để yêu cầu đúng approval/role. Portal cần hiển thị reason code phù hợp và hướng xử lý.

### 13.4. Khi phát hiện unauthorized action

Tắt đường khai thác, thu hồi quyền liên quan và xác định mọi operation/resource bị ảnh hưởng trong khoảng thời gian có thể xảy ra. Kiểm tra cả read access và side effects. Nếu có dữ liệu bị truy cập hoặc thay đổi, thực hiện quy trình incident/security disclosure nội bộ tương ứng.

### 13.5. Khôi phục có kiểm soát

Không chỉ sửa UI hoặc cập nhật group cache rồi mở lại worker. Cần xác minh API, delegation, provider IAM, audit và negative tests đồng nhất. Chạy canary trên scope giới hạn trước khi mở rộng.

## 14. Ví dụ sự cố: developer tạo được production database ngoài scope

Giả sử developer thuộc `team-orders` chỉ được tạo database trong development và staging. Portal ẩn lựa chọn production. API workflow dùng một cloud role `idp-provisioner-admin` có quyền tạo database ở mọi project.

### 14.1. Diễn biến

1. Developer gọi API trực tiếp thay vì portal UI.
2. API xác thực token nhưng chỉ kiểm tra user thuộc organization.
3. Request body chứa `environment=production` và `project=payments-prod`.
4. Backend tạo operation mà không kiểm tra user có quyền trên project đó.
5. Worker assume role admin và provider chấp nhận tạo database.
6. Catalog ghi owner team theo payload do caller cung cấp.

Portal không hiển thị production action, nhưng API và worker đã thực thi bằng quyền rộng.

### 14.2. Nguyên nhân gốc

- UI visibility bị nhầm là authorization.
- API thiếu object-level authorization và environment scope check.
- Worker dùng shared admin role.
- `ownerTeam` và `project` được tin từ request body.
- Không có delegation record ràng buộc operation với actor/scope.
- Provider audit không được liên kết với actor gốc trong dashboard.

### 14.3. Containment

- Tạm dừng production database provisioning worker hoặc giới hạn role về project được phép.
- Thu hồi session/token của execution role nếu cần.
- Liệt kê operation và database được tạo bởi role trong thời gian sự cố.
- Xác minh owner, network exposure, encryption, backup và data classification.
- Thông báo security/platform/service owner theo incident process.

### 14.4. Remediation

- Thêm server-side policy kiểm tra actor, action, project, owner và environment.
- Resolve owner/team từ identity/catalog có thẩm quyền.
- Tách execution role theo environment và provider scope.
- Tạo delegation record server-side có expiry và action/resource scope.
- Worker xác minh delegation trước provider call.
- Provider policy thêm boundary/deny để worker không tạo database ngoài project cho phép.
- Catalog ghi actor, execution principal và provider resource ID.

### 14.5. Regression tests

- Developer team-orders tạo database staging: allow.
- Developer team-orders tạo database payments-prod: deny ở API.
- Gọi provider adapter trực tiếp với operation scope giả: deny.
- Thay ownerTeam/project trong payload: deny hoặc server resolve lại giá trị đúng.
- Replay operation sau khi delegation hết hạn: deny.
- Worker role cố tạo database ngoài staging project: provider deny.
- Audit cho thấy actor gốc, worker principal và decision ID liên kết được.

### 14.6. Bài học vận hành

Portal, API, worker và provider phải cùng enforce một ranh giới quyền. UI có thể hướng dẫn và preview; API quyết định actor có quyền khởi tạo; worker chỉ thực thi delegation giới hạn; provider policy tạo lớp bảo vệ cuối cùng.

## 15. Thiết kế contract cho permission check

Một authorization contract thống nhất giúp portal, API và worker dùng cùng semantics, đồng thời làm cho audit/test có thể tự động hóa.

### 15.1. Request decision minh họa

```json
{
  "subject": {
    "id": "user-1042",
    "issuer": "https://identity.example.internal",
    "groups": ["team-orders-developers"]
  },
  "action": "database.create",
  "resource": {
    "ownerTeam": "team-orders",
    "project": "orders-staging",
    "environment": "staging",
    "resourceType": "postgresql"
  },
  "context": {
    "requestId": "req-1042",
    "templateId": "service-go-standard",
    "risk": "standard"
  }
}
```

### 15.2. Decision response minh họa

```json
{
  "decisionId": "pdp-8821",
  "effect": "allow",
  "reasonCode": "TEAM_SCOPE_MATCH",
  "policyVersion": "2026.12.1",
  "scope": {
    "action": "database.create",
    "project": "orders-staging",
    "environment": "staging"
  },
  "validUntil": "2026-12-01T10:05:00Z"
}
```

Đây là ví dụ schema. Decision service cần xác minh claim từ issuer tin cậy, resolve resource ownership từ nguồn có thẩm quyền và không tin các thuộc tính scope chỉ vì caller gửi lên.

### 15.3. Bind decision với operation

Khi tạo operation, lưu decision ID, policy version, actor, action, resource scope và payload hash. Nếu payload thay đổi, approval/delegation phải được đánh giá lại. Không cho một decision `database.create` được dùng lại cho `database.delete` hoặc project khác.

### 15.4. Operation status không tiết lộ quyền quá mức

Người dùng chỉ được đọc operation thuộc scope của họ. Biết operation ID không đồng nghĩa có quyền xem logs, provider response, secret reference hoặc resource metadata của operation đó.

## 16. Những anti-pattern cần tránh

- **Ẩn nút thay cho authorization:** API vẫn có thể bị gọi trực tiếp. Enforce quyền ở server và target boundary.
- **Shared admin service account:** một lỗi authorization có thể ảnh hưởng toàn tổ chức. Tách identity và giới hạn scope.
- **Tin owner/project/environment từ payload:** caller có thể đổi tenant hoặc environment. Resolve/validate từ trusted context.
- **Chỉ kiểm tra quyền lúc submit:** role có thể bị thu hồi trước side effect. Revalidate delegation với action nhạy cảm.
- **Cache allow quá lâu:** revoke không có hiệu lực kịp thời. Đặt TTL và invalidation phù hợp.
- **Coi token có chữ ký hợp lệ là đủ:** token có thể sai audience/issuer/scope. Kiểm tra đầy đủ claims và token exchange.
- **Dùng một role cho mọi worker:** blast radius quá lớn. Tách execution identity theo capability/environment.
- **Bỏ qua provider IAM:** backend decision không thay thế target policy. Duy trì enforcement ở provider.
- **Approval không gắn với payload:** approval có thể bị replay sang resource khác. Bind approval với request hash và scope.
- **Không audit actor gốc:** chỉ thấy worker principal nên không truy được người yêu cầu. Liên kết actor, operation và execution principal.
- **Test bằng admin credential:** che giấu permission gap. Test bằng role thật và negative cases.
- **Tự động nâng quyền khi provider deny:** biến lỗi cấu hình thành privilege escalation. Sửa mapping và scope đúng.
- **Đồng bộ group không có SLA:** role stale kéo dài. Theo dõi sync lag và revoke semantics.
- **Portal và API dùng policy logic riêng:** behavior không nhất quán. Dùng policy contract/bundle chung.

## 17. Checklist phòng ngừa mismatch quyền

Trước khi đưa một self-service capability vào production, hãy xác nhận:

- [ ] Authentication và authorization được phân biệt rõ.
- [ ] Actor, action, resource và context được kiểm tra ở server side.
- [ ] Portal visibility không được xem là security boundary.
- [ ] Mọi API và operation status có object-level authorization.
- [ ] Tenant, owner, project và environment được resolve/validate từ nguồn tin cậy.
- [ ] Mỗi side effect có execution identity được chỉ định và giới hạn.
- [ ] Delegation gắn với actor, action, resource scope, policy version và expiry.
- [ ] Worker kiểm tra delegation và operation state trước side effect.
- [ ] Provider IAM/RBAC có boundary/deny phù hợp và được kiểm tra độc lập.
- [ ] Không dùng shared admin credential cho mọi capability.
- [ ] Token issuer, audience, subject, expiry và scope được xác minh.
- [ ] Group sync, token freshness, cache TTL và revocation behavior có mục tiêu rõ.
- [ ] Role mapping và policy bundle có version, review và audit.
- [ ] Approval tách requester/approver khi policy yêu cầu và gắn với đúng payload.
- [ ] Portal preview và backend enforcement dùng semantics tương thích.
- [ ] Có positive, negative, direct API, cross-tenant và stale-permission tests.
- [ ] Có test cho worker delegation, provider boundary, retry và replay.
- [ ] Có reconciliation để phát hiện drift giữa portal, identity và provider.
- [ ] Audit liên kết actor gốc, operation, worker principal và provider request.
- [ ] Log không chứa token, secret hoặc authorization header.
- [ ] Alert theo dõi provider deny, mismatch, sync lag và execution identity bất thường.
- [ ] Incident runbook có containment, evidence preservation, revocation và validation.
- [ ] Catalog hiển thị owner/management scope chính xác và không tiết lộ tenant khác.

Quyền trên portal không tự động đại diện cho quyền thực tế của hệ thống thực thi. Một IDP an toàn phải kiểm tra actor, action, resource và context ở API; ràng buộc worker bằng delegation có thời hạn; giới hạn execution identity theo capability và environment; đồng thời để provider tiếp tục enforce policy của chính nó. Khi role mapping, token freshness, cache, approval và resource ownership được quản lý nhất quán, platform team có thể phát hiện sớm mismatch, ngăn confused deputy và xử lý sự cố dựa trên audit xuyên suốt từ người yêu cầu đến principal thực thi.
