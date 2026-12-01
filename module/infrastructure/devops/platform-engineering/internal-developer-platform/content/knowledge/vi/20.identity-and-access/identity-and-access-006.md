# Thiết kế ủy quyền để tránh nền tảng dùng quyền cao thay người không được phép

Internal Developer Platform (IDP) thường có các controller và service account được cấp quyền rộng để tạo hạ tầng, cập nhật workload, đọc cấu hình hoặc gọi API của nhà cung cấp cloud. Developer sử dụng portal, CLI và API với quyền hạn hẹp hơn. Khoảng cách giữa quyền của người yêu cầu và quyền kỹ thuật của nền tảng tạo ra một rủi ro quan trọng: nền tảng có thể vô tình dùng quyền của chính nó để thực hiện hành động mà người yêu cầu không được phép làm.

Đây là dạng **confused deputy problem**. Một thành phần có quyền cao được nhờ thực hiện hành động, nhưng không xác minh đầy đủ người yêu cầu có quyền đối với hành động và tài nguyên đích. Khi đó, quyền của nền tảng trở thành con đường vượt qua kiểm soát truy cập.

**Ủy quyền (delegation)** là cơ chế cho phép một principal trao cho principal khác quyền thực hiện một tập hành động giới hạn trong một phạm vi xác định. Ủy quyền an toàn cần giữ được nguồn gốc của yêu cầu, giới hạn quyền được chuyển giao và xác minh lại điều kiện trước khi hành động xảy ra.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, thiết kế ủy quyền cần làm rõ ai yêu cầu, ai sở hữu tài nguyên, nền tảng thực thi bằng danh tính nào, quyền nào đang được sử dụng và bằng chứng nào cho phép hành động. Mục tiêu là để platform automation có đủ năng lực kỹ thuật thực hiện công việc được giao mà không biến service account quyền cao thành đại diện mặc định cho mọi developer.

## Confused deputy problem trong IDP

Một deputy là dịch vụ được giao thực hiện công việc thay mặt một caller. Deputy có thể có quyền cao hơn caller vì cần thao tác với hạ tầng hoặc hệ thống khác. Vấn đề xuất hiện khi deputy không ràng buộc hành động với quyền và phạm vi của caller.

Ví dụ, một developer thuộc Team A gọi API yêu cầu platform controller xóa một database. Controller sử dụng cloud service account có quyền xóa database trong toàn bộ organization. Nếu controller chỉ kiểm tra rằng request có cấu trúc hợp lệ rồi gọi cloud API, developer có thể tác động đến database của Team B dù bản thân không có quyền đó.

Luồng nguy hiểm:

~~~mermaid
sequenceDiagram
    participant A as Developer Team A
    participant API as IDP API
    participant C as Privileged Controller
    participant Cloud as Cloud API

    A->>API: Request delete database B
    API->>C: Forward request
    Note over C: Uses broad platform identity
    C->>Cloud: Delete database B
    Cloud-->>C: Success
    C-->>API: Success
    API-->>A: Resource deleted
~~~

Cloud API nhìn thấy platform service account có quyền, nên thao tác được chấp nhận. Cloud không biết developer ban đầu là ai hoặc developer đó có quyền đối với database B hay không.

Vấn đề không nằm ở việc controller có quyền kỹ thuật để gọi cloud API. Nền tảng có thể cần quyền đó để vận hành. Vấn đề là quyền kỹ thuật của controller đã thay thế quyết định authorization đối với caller và tài nguyên.

### Một số biến thể thường gặp

- Developer sửa resource ID trong request để trỏ sang tài nguyên của team khác.
- Pipeline của service A truyền một secret reference thuộc production của service B.
- Worker xử lý queue dùng service account toàn quyền nhưng không kiểm tra actor đã tạo job.
- API cho phép caller yêu cầu một operation hợp lệ nhưng thay đổi tham số sau khi approver duyệt.
- Controller nhận một URL hoặc tên resource do caller cung cấp rồi dùng credential quản trị để truy cập endpoint đó.
- Một service trung gian được phép tạo workload nhưng không kiểm tra namespace, owner hoặc quota.
- Job được lên lịch từ lâu vẫn chạy sau khi quyền của requester đã bị thu hồi.

Những trường hợp này có chung đặc điểm: deputy có quyền cao, nhưng thiếu liên kết đáng tin cậy giữa actor, intent, target resource và policy decision.

## Phân biệt các danh tính trong một hành động

Một request có thể liên quan đến nhiều principal. Nếu hệ thống chỉ lưu một trường user hoặc service account, audit và authorization dễ bị nhầm lẫn.

| Danh tính | Vai trò | Ví dụ |
|---|---|---|
| Requester / actor | Người hoặc hệ thống khởi tạo yêu cầu | Developer, CI pipeline |
| Subject | Principal mà hành động được thực hiện thay mặt | User hoặc workload owner |
| Resource owner | Chủ sở hữu tài nguyên đích | Team sở hữu database |
| Platform executor | Thành phần thực hiện thao tác | Provisioning controller |
| Workload identity | Danh tính của workload đang chạy | orders-api-production |
| Delegation issuer | Bên cấp quyền ủy nhiệm | Authorization service hoặc STS |
| Approver | Người chấp thuận thay đổi rủi ro | Production service owner |

Requester và executor không nhất thiết là cùng một principal. Ví dụ developer gửi yêu cầu tạo database; controller thực hiện API cloud bằng workload identity riêng. Hệ thống cần giữ cả hai danh tính để giải thích ai yêu cầu và thành phần nào đã thực thi.

Cũng cần phân biệt **acting as** và **acting for**:

- Acting as: service giả danh principal khác. Cách này có thể làm mất dấu nguồn thực thi nếu không giữ actor chain rõ ràng.
- Acting for: service thực hiện công việc thay mặt principal, nhưng vẫn ghi nhận danh tính service và principal gốc.

Trong đa số workflow của IDP, mô hình acting for dễ kiểm toán hơn. Không nên thay thế danh tính controller bằng tên người dùng rồi bỏ mất identity thực thi thực tế.

## Ba mô hình thực thi và ủy quyền

Không phải mọi thao tác đều cần chuyển token người dùng đến hệ thống đích. Có thể chọn mô hình phù hợp với loại hành động, hệ thống đích và ranh giới tin cậy.

### Platform-mediated execution

Nền tảng dùng workload identity của controller để gọi provider. Trước khi gọi, IDP tự đánh giá quyền của requester, quyền sở hữu tài nguyên, policy, quota và phạm vi operation. Controller chỉ thực hiện các thao tác đã được API cho phép trong một contract hẹp.

Mô hình này phù hợp khi:

- Provider không hỗ trợ delegation theo người dùng.
- Platform chịu trách nhiệm quản lý tài nguyên và policy.
- Operation có thể được biểu diễn bằng một tập hành động định trước.
- Controller có thể giới hạn resource scope và tham số.

Điều kiện quan trọng: platform identity chỉ cung cấp năng lực kỹ thuật. Nó không tự chứng minh requester có quyền. Authorization phải được thực thi trước khi controller sử dụng quyền đó, và controller không nhận các lệnh quản trị tùy ý.

### User-delegated execution

Người dùng hoặc workload ủy quyền một tập quyền cho platform hoặc service đích. Platform nhận token hoặc capability đã được giới hạn và dùng nó để gọi tài nguyên thay mặt principal.

Mô hình này phù hợp khi hệ thống đích hỗ trợ OAuth delegation, token exchange, delegated credential hoặc cơ chế tương đương. Ví dụ, một service cần truy cập API của nhà cung cấp SaaS theo quyền mà người dùng đã cấp.

Delegated token nên có scope, audience, resource, thời hạn và actor chain giới hạn. Không chuyển access token rộng của người dùng qua nhiều service nếu có thể đổi sang token hẹp hơn cho từng resource.

### Capability-based delegation

Một authorization service cấp một capability mô tả chính xác hành động được phép. Capability có thể là token có chữ ký hoặc một grant ID tra cứu phía server.

Ví dụ capability cho phép controller restart một workload cụ thể trong namespace cụ thể, với giới hạn số replica unavailable và thời hạn ngắn. Capability không cấp quyền đọc mọi workload hoặc thực hiện shell command tùy ý.

Capability hữu ích cho workflow bất đồng bộ vì queue có thể mang grant ID và operation ID thay vì bearer token dài hạn. Tuy nhiên, nếu capability là bearer token thì ai nắm được token có thể sử dụng nó trong phạm vi được cấp; cần bảo vệ, ràng buộc và thu hồi phù hợp.

### So sánh các mô hình

| Mô hình | Danh tính gọi hệ thống đích | Nơi kiểm tra quyền caller | Trường hợp phù hợp |
|---|---|---|---|
| Platform-mediated | Platform workload identity | IDP policy engine/API | Provisioning và thao tác hạ tầng do platform quản lý |
| User-delegated | Token được ủy quyền từ user/workload | Authorization service và resource server | Truy cập SaaS/API theo quyền principal |
| Capability-based | Capability hoặc grant hẹp | Delegation issuer và executor | Job bất đồng bộ, thao tác một lần, target cụ thể |

Các mô hình có thể kết hợp. Ví dụ, IDP xác thực và authorize developer, sau đó cấp capability có thời hạn cho controller; controller dùng platform workload identity để gọi provider nhưng chỉ thực hiện hành động trong capability đó.

## Quy trình authorization trước khi ủy quyền

Một request cần được đánh giá theo actor, action, resource và context. Không nên chỉ kiểm tra role chung như developer hoặc admin.

Một policy decision thường cần:

- Actor ID và danh tính đã xác thực.
- Team, organization và tenant.
- Action được yêu cầu.
- Resource ID và resource owner.
- Environment và classification.
- Trạng thái resource và version hiện tại.
- Tham số có ảnh hưởng đến blast radius.
- Delegation chain và approval nếu có.
- Thời gian, source, device hoặc workload context khi policy yêu cầu.

Ví dụ, quyền tạo database không đồng nghĩa quyền tạo database trong mọi tenant, mọi region và mọi tier. Policy có thể cho phép developer tạo instance development trong project của team, nhưng yêu cầu approval cho production hoặc loại dữ liệu nhạy cảm.

### Authorization phải gắn với object cụ thể

Một lỗi phổ biến là kiểm tra quyền ở cấp endpoint nhưng không kiểm tra quyền với từng object. API có thể xác thực caller là member của Team A, nhưng vẫn nhận bất kỳ database ID nào từ request.

Quy trình đúng cần:

1. Resolve resource ID thành resource thực tế.
2. Lấy owner, tenant, environment và classification từ nguồn tin cậy.
3. Xác minh actor có quyền với đúng object và action.
4. Kiểm tra policy constraints và trạng thái resource.
5. Tạo một authorization decision có thể truy vết.
6. Chỉ sau đó mới tạo delegation grant hoặc gửi operation đến controller.

Không dùng owner hoặc tenant do client tự khai làm dữ kiện authorization. Nếu caller gửi owner=team-a nhưng resource thuộc team-b, server phải dùng metadata của resource để từ chối.

## Delegation grant cần giới hạn điều gì?

Một grant là bằng chứng rằng một principal được phép thực hiện một số hành động thay mặt principal khác. Grant nên được thiết kế theo nguyên tắc quyền tối thiểu và phạm vi nhỏ nhất có thể.

Các thuộc tính quan trọng:

| Thuộc tính | Ý nghĩa |
|---|---|
| Issuer | Bên phát hành grant |
| Subject | Principal được đại diện hoặc chủ thể của quyền |
| Actor | Service hoặc principal được phép thực thi |
| Audience | Service đích được phép chấp nhận grant |
| Resource | Tài nguyên hoặc tập tài nguyên cụ thể |
| Action/scope | Hành động được phép |
| Tenant/owner | Ranh giới tổ chức và quyền sở hữu |
| Constraints | Điều kiện như max replicas, region, environment hoặc amount |
| Issued-at/expiry | Thời điểm cấp và hết hạn |
| Grant ID/JTI | Định danh để audit, replay protection và revocation |
| Delegation depth | Có được ủy quyền tiếp hay không |
| Approval reference | Quyết định phê duyệt liên quan |

Một grant không nên có scope rộng hơn quyền mà issuer có thể ủy quyền. Nếu developer chỉ có quyền restart workload A, grant không được cho controller restart mọi workload trong namespace. Nếu operation được duyệt cho replicas=4, grant không nên cho phép controller đổi target thành 20.

### Ví dụ grant có giới hạn

~~~yaml
apiVersion: platform.example/v1
kind: DelegationGrant
metadata:
  id: grant-7f31
spec:
  issuer: idp-authorization-service
  subject:
    type: user
    id: user-184
    team: team-commerce
  actor:
    workloadIdentity: runtime-operations-controller
  audience: runtime-api
  resource:
    type: workload
    id: orders-api-production
    environment: production
    owner: team-commerce
  actions:
    - workload.restart
  constraints:
    maxUnavailable: 1
    maintenanceWindow: sunday-01:00-03:00
    requireHealthyQuorum: true
  approvalReference: approval-551
  issuedAt: 2026-12-01T03:00:00Z
  expiresAt: 2026-12-01T03:10:00Z
  delegationDepth: 0
~~~

Đây là cấu trúc khái niệm, không phải schema chuẩn. Grant chỉ cho phép controller restart đúng workload được chỉ định, trong giới hạn và thời hạn đã duyệt. Controller vẫn phải xác minh chữ ký hoặc tra cứu grant từ nguồn tin cậy, audience, trạng thái thu hồi và resource version.

## Token exchange và downscoping

Trong kiến trúc OAuth, một service thường nhận access token có audience dành cho API của chính nó. Khi cần gọi service khác, không nên chuyển nguyên token ban đầu nếu token đó không dành cho resource server đích.

**OAuth 2.0 Token Exchange (RFC 8693)** định nghĩa cách một client đổi token đầu vào lấy token mới cho một ngữ cảnh khác. Hệ thống có thể dùng token exchange để tạo token ngắn hạn với audience và scope hẹp hơn. Cách triển khai cụ thể phụ thuộc authorization server và resource server.

Một luồng khái niệm:

1. API nhận token của requester dành cho IDP API.
2. API xác minh issuer, signature, audience, expiry và caller.
3. Authorization service đánh giá quyền của requester với resource cụ thể.
4. Token exchange service nhận subject token cùng actor identity và yêu cầu scope hẹp.
5. Authorization server phát hành token mới dành cho runtime API hoặc provider cụ thể.
6. Controller dùng token mới và resource server xác minh mọi claim.
7. Audit liên kết token exchange với request ban đầu.

### Các claim cần kiểm tra

Với JWT hoặc token có claim tương đương, resource server cần kiểm tra:

- **iss:** issuer nằm trong trust configuration.
- **sub:** subject đúng với principal được đại diện.
- **aud:** audience khớp chính xác service nhận token.
- **exp/nbf:** token còn hiệu lực theo thời gian.
- **scope/permissions:** chỉ gồm hành động cần thiết.
- **tenant/resource:** ràng buộc đúng phạm vi dữ liệu.
- **act hoặc actor context:** service đang thực thi thay mặt ai, nếu cơ chế hỗ trợ.
- **jti:** định danh token để phát hiện replay hoặc thu hồi khi cần.

Chữ ký hợp lệ chưa đủ. Một token được ký bởi issuer tin cậy nhưng có audience không đúng hoặc scope quá rộng vẫn phải bị từ chối. Resource server không nên tự suy ra quyền từ tên service account hoặc chỉ kiểm tra token có tồn tại.

### Downscoping và không mở rộng quyền

Downscoping là thu hẹp quyền của token hoặc grant so với quyền nguồn. Ví dụ, token gốc cho phép IDP API quản lý workload của team; token mới chỉ cho phép runtime API restart một workload cụ thể.

Một quy tắc an toàn là:

- Tập action của grant phải là tập con của action được phép.
- Resource phải bị giới hạn theo object và tenant.
- Audience phải là resource server dự kiến.
- Thời hạn grant không dài hơn policy cho phép.
- Constraints của request và approval phải được giữ nguyên.
- Actor không được tự nâng scope hoặc tạo delegation chain mới nếu không được cho phép.

Nếu một service cần quyền rộng hơn, nó phải xin một quyết định authorization mới từ authority có trách nhiệm. Nó không thể tự mở rộng grant đã được cấp.

## Tránh ambient authority trong controller

Ambient authority là quyền có sẵn trong môi trường thực thi mà code có thể sử dụng mà không cần nhận một capability cụ thể cho từng hành động. Ví dụ controller có cloud role toàn quyền hoặc Kubernetes cluster-admin được gắn thường trực.

Ambient authority làm code dễ viết nhưng khiến lỗi authorization trở nên nghiêm trọng: chỉ cần một đường code quên kiểm tra caller, controller có thể dùng toàn bộ quyền của mình.

Các cách giảm rủi ro:

- Tách controller theo capability và domain thay vì một controller toàn quyền.
- Dùng workload identity riêng cho từng service.
- Giới hạn cloud IAM theo project, account, resource tag hoặc API action.
- Dùng Kubernetes Role/RoleBinding theo namespace và verb/resource cụ thể.
- Không mount credential quản trị vào mọi worker.
- Cấp credential ngắn hạn cho operation khi provider hỗ trợ.
- Bọc provider API bằng adapter chỉ công bố thao tác allowlist.
- Đưa policy check vào service layer và controller, không chỉ ở portal.
- Tách quyền provision, read secret, deploy và delete.
- Dùng admission policy hoặc policy-as-code làm lớp kiểm soát bổ sung.

Một controller có quyền tạo workload trong namespace team-commerce không nên có quyền đọc secret của tất cả namespace. Một controller cần restart workload không nên đồng thời có quyền exec vào container hoặc xóa cluster resource.

## Bảo vệ các tham số do caller cung cấp

Ngay cả khi action được phép, tham số của request có thể biến thao tác hợp lệ thành hành động nguy hiểm. Đây là một nguồn confused deputy phổ biến.

Ví dụ:

- Người dùng được phép tạo endpoint integration nhưng nhập URL trỏ tới metadata service hoặc địa chỉ nội bộ nhạy cảm.
- Người dùng được phép tạo backup nhưng chọn bucket thuộc tenant khác.
- Người dùng được phép scale worker nhưng đặt concurrency quá cao khiến database quá tải.
- Người dùng được phép tạo secret binding nhưng trỏ đến path production của team khác.
- Người dùng được phép triển khai image nhưng thay registry hoặc digest sau khi policy đã duyệt.

Nền tảng cần validate tham số theo schema, resolve reference phía server và kiểm tra resource ownership. Với URL hoặc endpoint, cần kiểm soát egress và ngăn SSRF. Với path, cần chuẩn hóa để tránh path traversal hoặc prefix confusion. Với resource selector, cần kiểm tra target set sau khi resolve chứ không chỉ kiểm tra chuỗi đầu vào.

Approval và delegation grant cần gắn với tham số đã duyệt. Nếu requester sửa target, amount, replicas, region hoặc artifact digest sau approval, grant cũ không còn phù hợp.

## Ủy quyền trong workflow bất đồng bộ

Một request tạo resource hoặc deploy có thể được xếp hàng và thực thi sau vài giây hoặc vài giờ. Quyền của requester có thể thay đổi trong khoảng thời gian đó. Đây là bài toán time-of-check to time-of-use (TOCTOU).

Ví dụ, developer có quyền xóa workload khi gửi request. Operation chờ maintenance window. Trong thời gian chờ, developer rời team hoặc quyền bị thu hồi. Nếu worker chỉ tin kết quả authorization lúc request được tạo, nó vẫn thực hiện hành động bằng platform service account.

Một workflow an toàn nên có nhiều điểm kiểm tra:

1. **At request:** xác thực actor, resolve resource và đánh giá policy.
2. **At approval:** phê duyệt đúng action, resource, parameters và thời hạn.
3. **At execution:** xác minh grant còn hiệu lực, chưa bị revoke, resource version vẫn phù hợp và actor vẫn đáp ứng policy hiện tại nếu quy định yêu cầu.
4. **Before side effect:** kiểm tra lại các điều kiện dễ thay đổi như ownership, quota, environment và state.
5. **After execution:** ghi nhận kết quả và actor chain vào audit.

### Không đưa bearer token dài hạn vào queue

Queue message thường tồn tại lâu, được replicate và có thể xuất hiện trong dead-letter store hoặc công cụ debug. Không nên đặt raw access token hay secret value vào payload.

Thay vào đó, message có thể chứa:

~~~json
{
  "operationId": "op-2048",
  "delegationGrantId": "grant-7f31",
  "requestedBy": "user-184",
  "resourceId": "orders-api-production",
  "action": "workload.restart",
  "resourceVersion": "42"
}
~~~

Worker dùng workload identity của chính nó để lấy grant hoặc yêu cầu token ngắn hạn khi bắt đầu thực thi. Authorization service kiểm tra grant và policy hiện tại. Payload queue vẫn phải được xác thực nguồn, chống sửa đổi và giới hạn quyền truy cập.

### Chốt request với resource version

Nếu tài nguyên thay đổi sau lúc request được duyệt, operation có thể không còn an toàn. Grant nên chứa resource version hoặc precondition. Worker chỉ thực thi nếu resource vẫn khớp; nếu version đã thay đổi, nó dừng và yêu cầu đánh giá lại.

Cơ chế này giúp tránh việc một approval cho workload ở trạng thái A bị áp dụng lên trạng thái B sau khi người khác đã thay đổi cấu hình hoặc owner.

## Delegation, approval và separation of duties

Ủy quyền không thay thế approval. Delegation xác định principal nào được phép thực thi; approval là quyết định chấp thuận một thay đổi hoặc rủi ro cụ thể theo policy.

Một operation production có thể yêu cầu:

- Requester có quyền yêu cầu operation trên resource.
- Policy engine xác nhận action và parameters nằm trong phạm vi.
- Approver độc lập chấp nhận rủi ro.
- Delegation grant được phát hành sau approval.
- Controller thực thi đúng grant và không thay đổi target.

Approval cần gắn với operation ID, resource ID, resource version, parameters, artifact digest nếu có, target environment và policy version. Nếu bất kỳ yếu tố quan trọng nào thay đổi, approval cần được đánh giá lại.

Separation of duties có thể yêu cầu người đề xuất không phải approver duy nhất. Controller không được tự duyệt request chỉ vì nó có quyền thực thi. Người duyệt cũng không nên được cấp quyền runtime rộng hơn chỉ để phê duyệt.

## Thu hồi, hết hạn và thay đổi quyền

Delegation cần có vòng đời. Một grant nên hết hạn nhanh theo thời gian cần thiết để hoàn tất operation. Với workflow dài, có thể cấp grant theo từng bước hoặc refresh bằng cách đánh giá lại policy thay vì cấp một token dài hạn.

Các cơ chế thu hồi gồm:

- Grant ID có trạng thái revoked trong authorization service.
- Token có TTL ngắn để giới hạn thời gian tồn tại.
- Token introspection hoặc revocation check tại resource server khi cần.
- Rotation signing key và xử lý key compromise.
- Hủy job hoặc đánh dấu operation không còn hợp lệ.
- Re-evaluate quyền khi user, team, owner hoặc environment thay đổi.

Không phải JWT tự chứa nào cũng có thể bị thu hồi tức thì nếu resource server chỉ kiểm tra chữ ký và expiry. Nếu cần thu hồi nhanh, dùng token ngắn hạn kết hợp denylist/introspection hoặc grant lookup. Chọn trade-off dựa trên rủi ro và yêu cầu availability.

Khi quyền requester bị thu hồi, policy cần định nghĩa operation đã được chấp thuận có tiếp tục không. Một số operation có thể được coi là cam kết đã phê duyệt và tiếp tục trong cửa sổ ngắn; operation khác cần hủy. Quyết định này phải rõ và có audit, không phụ thuộc ngẫu nhiên vào việc worker đã lấy token lúc nào.

## Audit phải giữ cả requester và executor

Audit chỉ ghi service account là không đủ để biết ai khởi tạo hành động. Audit chỉ ghi user là không đủ để xác định credential nào thực sự gọi provider.

Một event nên liên kết:

- Requester ID và authentication context.
- Subject hoặc principal được đại diện.
- Executor workload identity.
- Delegation grant ID và issuer.
- Action, resource ID, owner và tenant.
- Parameters đã được duyệt.
- Policy decision ID/version và reason.
- Approval ID, approver và thời điểm.
- Token exchange hoặc capability reference, không ghi bearer token.
- Operation ID, correlation ID và execution result.
- Thời điểm bắt đầu, kết thúc và các bước side effect.

Không ghi access token, refresh token, private key hoặc secret value vào audit. Nên ghi ID và metadata đủ để điều tra. Audit cần chống sửa đổi và có quyền truy cập phù hợp.

Khi phát hiện hành động trái phép, tổ chức cần truy ngược được chuỗi: ai yêu cầu, API nào nhận, policy nào cho phép, grant nào được cấp, controller nào thực thi và resource server nào chấp nhận.

## Ví dụ: tạo database bằng controller có quyền cloud

Giả sử developer của team-commerce muốn tạo database cho service orders-api. Controller có cloud role đủ quyền tạo database trong cloud project. Developer chỉ được tạo instance trong project của team-commerce và chỉ được chọn plan development hoặc production theo approval.

Một luồng an toàn:

1. Developer xác thực với IDP và gửi request tạo database.
2. API xác định actor từ token đã xác minh; không tin team hoặc owner do request tự khai.
3. API resolve service ID và project từ service catalog, kiểm tra developer là member có quyền tạo resource.
4. Policy engine kiểm tra environment, plan, region, quota và data classification.
5. Nếu là production, approval service yêu cầu service owner hoặc approver độc lập phê duyệt đúng parameters.
6. Authorization service tạo grant giới hạn action database.create, project team-commerce, region được phép, plan đã duyệt và thời hạn ngắn.
7. Queue chỉ lưu operation ID và grant ID.
8. Worker dùng workload identity của chính nó để lấy grant và kiểm tra trạng thái.
9. Worker xác minh project, resource version, approval và quota vẫn phù hợp.
10. Controller gọi cloud API bằng credential platform có scope hạ tầng tương ứng nhưng chỉ thực hiện lệnh được grant cho phép.
11. Sau khi tạo xong, controller ghi resource ID, operation result và actor chain vào audit.
12. Service catalog cập nhật owner, environment và liên kết database với orders-api.

~~~mermaid
sequenceDiagram
    participant U as Developer
    participant API as IDP API
    participant PDP as Policy Decision Point
    participant AP as Approval Service
    participant GR as Grant Service
    participant Q as Queue
    participant W as Provisioning Worker
    participant Cloud as Cloud API
    participant Audit as Audit Store

    U->>API: Request database for orders-api
    API->>PDP: Authorize actor, action, project and plan
    PDP-->>API: Allow with production approval required
    API->>AP: Request approval for exact parameters
    AP-->>API: Approved
    API->>GR: Issue scoped delegation grant
    GR-->>API: grant-7f31
    API->>Q: Enqueue operationId + grantId
    W->>GR: Resolve and validate grant
    GR-->>W: Scoped action and constraints
    W->>PDP: Revalidate resource, owner, quota and policy
    PDP-->>W: Allow
    W->>Cloud: Create database with platform identity
    Cloud-->>W: Database resource ID
    W->>Audit: Record requester, executor, grant and result
~~~

Cloud API chỉ thấy platform identity, nhưng IDP vẫn có thể chứng minh hành động được cấp phép bởi grant cụ thể, gắn với requester và resource đã được kiểm tra. Nếu developer đổi project sang project của team khác sau approval, worker phải từ chối vì parameters không còn khớp grant.

## Ví dụ: gọi API bên ngoài bằng quyền được người dùng ủy quyền

Một trường hợp khác là IDP tích hợp với một hệ thống SaaS mà mỗi developer có quyền riêng. Người dùng muốn platform tạo một deployment project trong tài khoản SaaS của họ.

Trong trường hợp này, platform không nên dùng một API key quản trị toàn organization nếu mục đích là thao tác trong phạm vi người dùng đã cấp. Có thể sử dụng OAuth authorization code flow để nhận sự đồng ý, sau đó token exchange hoặc provider-specific delegation để cấp access token hẹp cho API đích.

Quy trình cần:

- Lưu refresh token trong secret store với encryption và owner rõ.
- Chỉ token broker có quyền sử dụng credential được ủy quyền.
- Gắn token với user, tenant và SaaS account cụ thể.
- Downscope theo API action và audience.
- Không chuyển refresh token vào queue hoặc worker log.
- Xử lý revoke consent và token expiration.
- Audit cả user và platform client.

Nếu provider chỉ cung cấp API key dùng chung, IDP cần dùng platform-mediated model với policy nội bộ và giới hạn resource. Không được giả định rằng API key của organization có nghĩa mọi user đều được phép thực hiện mọi hành động.

## Kiểm thử chống confused deputy và privilege escalation

Kiểm thử cần tập trung vào những request có cấu trúc hợp lệ nhưng không có quyền thực hiện. Happy-path test không đủ để chứng minh delegation an toàn.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Team A yêu cầu thao tác trên resource Team B | Deny trước side effect |
| Caller đổi resource ID trong payload | Server resolve owner và từ chối nếu không có quyền |
| Token có audience dành cho IDP API được gửi tới runtime API | Resource server từ chối |
| Token hợp lệ nhưng scope không chứa action | Deny |
| Grant hết hạn hoặc bị revoke | Worker không thực thi |
| Approval gắn với parameters A nhưng request gửi parameters B | Deny và yêu cầu duyệt lại |
| User rời team sau khi job được enqueue | Worker revalidate theo policy |
| Queue message bị sửa resource ID | Integrity check hoặc grant binding phát hiện và từ chối |
| Controller cố gọi action ngoài allowlist | Adapter/policy từ chối |
| Service A dùng identity để đọc secret của service B | Secret store từ chối |
| Delegation chain vượt giới hạn | Grant service từ chối |
| Token bị replay | Nonce/JTI/operation state ngăn thực thi lặp |
| Resource version đổi sau approval | Operation dừng và đánh giá lại |
| Authorization service không khả dụng | Mutation nhạy cảm fail closed |
| Caller tự khai owner hoặc tenant khác | Server bỏ qua claim không tin cậy và resolve từ nguồn chuẩn |

Nên có test ở cả API layer, worker/controller layer và resource adapter. Nếu chỉ test API, một đường gọi nội bộ hoặc message giả mạo có thể bỏ qua kiểm tra ban đầu.

## Những sai lầm thường gặp

- **Tin rằng platform service account có quyền nên request hợp lệ:** IAM của controller chỉ chứng minh năng lực kỹ thuật, không chứng minh quyền của requester.
- **Chỉ kiểm tra role chung:** không kiểm tra resource owner, tenant, environment và action cụ thể.
- **Chuyển token gốc qua mọi service:** audience và scope không còn phù hợp, token bị lộ ở nhiều nơi.
- **Dùng token admin dài hạn trong worker:** tăng blast radius và khó thu hồi.
- **Chỉ authorize lúc tạo job:** quyền hoặc resource state có thể đổi trước lúc thực thi.
- **Không ràng buộc grant với parameters:** caller có thể sửa target sau approval.
- **Không giới hạn audience:** token hợp lệ bị dùng nhầm ở resource server khác.
- **Cho phép delegation tiếp không giới hạn:** quyền mở rộng qua nhiều service.
- **Đưa bearer token vào queue:** token bị lưu trong message, retry, dead-letter hoặc debug output.
- **Chỉ audit service account:** mất nguồn gốc requester và approval.
- **Chỉ audit user:** không biết executor hoặc credential nào thực sự gọi provider.
- **Dùng một controller toàn quyền:** lỗi ở một handler có thể ảnh hưởng mọi tenant.
- **Tin owner/tenant do client gửi:** mở đường IDOR và cross-tenant access.
- **Không kiểm tra tham số:** một action hợp lệ có thể trỏ đến URL, bucket, project hoặc secret path trái phép.
- **Cho fail open khi policy engine lỗi:** mutation có thể vượt kiểm soát trong lúc authorization unavailable.

## Checklist thiết kế delegation an toàn

| Nhóm | Câu hỏi cần xác nhận |
|---|---|
| Identity | Actor, subject, resource owner và executor có được phân biệt không? |
| Trust | Token issuer, audience, signature và expiry có được xác minh không? |
| Authorization | Quyền có kiểm tra theo action, object, tenant và environment không? |
| Execution model | Platform-mediated, user-delegated hay capability-based phù hợp với thao tác? |
| Grant | Grant có issuer, actor, subject, audience, resource, scope, constraints và expiry không? |
| Downscoping | Quyền được ủy quyền có là tập con của quyền được phép không? |
| Ambient authority | Controller có quyền tối thiểu và API allowlist không? |
| Parameters | Target và tham số có được resolve, validate và gắn với approval không? |
| Async workflow | Có reauthorize tại thời điểm thực thi và trước side effect không? |
| Queue | Message có dùng grant reference thay bearer token không? |
| Approval | Approval có gắn với operation, resource version và parameters cụ thể không? |
| Revocation | Có grant ID, expiry, revocation check và xử lý quyền thay đổi không? |
| Audit | Có lưu requester, executor, grant, policy, approver và kết quả không? |
| Testing | Có negative tests cho cross-tenant, replay, stale grant và privilege escalation không? |
| Failure mode | Authorization unavailable có từ chối mutation nhạy cảm không? |

## Kết luận

Ủy quyền an toàn trong IDP đòi hỏi nền tảng giữ được ranh giới giữa quyền của requester và năng lực kỹ thuật của executor. Platform service account có thể cần quyền cao để tạo hoặc thay đổi tài nguyên, nhưng mọi hành động phải được gắn với một authorization decision đáng tin cậy và phạm vi được phép cụ thể.

Thiết kế tốt phân biệt actor, subject và executor; chọn platform-mediated, user-delegated hoặc capability-based execution phù hợp; downscope token; giới hạn audience, resource, tenant, action và thời hạn; revalidate workflow bất đồng bộ; ràng buộc approval với parameters; và lưu audit kép. Khi controller chỉ thực hiện capability được cấp và không tự dùng ambient authority cho yêu cầu tùy ý, IDP có thể tự động hóa vận hành mà không trở thành deputy bị lợi dụng để vượt quyền.

