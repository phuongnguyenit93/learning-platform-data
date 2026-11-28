# Privilege escalation path: Mô hình hóa đường leo thang đặc quyền

## Mục tiêu bài học

Sau bài này, người học có thể:

1. Giải thích **privilege escalation path** và phân biệt đường tăng quyền dọc, mở rộng quyền ngang và vượt ranh giới tenant.
2. Biểu diễn đường tăng quyền thành chuỗi **trạng thái quyền – hành động – điều kiện** có thể xác minh, sử dụng khung **subject, action, resource, context**.
3. Xác định những mắt xích dễ bị lợi dụng trong RBAC, ABAC, ACL theo đối tượng, ủy quyền cho service và cơ chế thực thi tại server.
4. Xây dựng sơ đồ đường đi, đánh giá điều kiện tiên quyết, ranh giới tin cậy, tác động và các điểm có thể chặn.
5. Chuyển giả thuyết threat modeling thành yêu cầu phòng vệ, kiểm thử âm tính, bằng chứng audit và kế hoạch xử lý có trách nhiệm.

## 1. Đường leo thang đặc quyền là gì?

Trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, **authentication** xác nhận ai đang gửi yêu cầu, còn **authorization** quyết định chủ thể có được thực hiện hành động cụ thể trên tài nguyên cụ thể trong ngữ cảnh hiện tại hay không. Một tài khoản đăng nhập hợp lệ vẫn có thể tạo ra yêu cầu **vượt quyền**.

**Privilege escalation** (leo thang đặc quyền) là tình huống một chủ thể đạt được năng lực truy cập hoặc thao tác vượt mức được cấp hợp lệ. **Privilege escalation path** là **chuỗi bước và điều kiện** khiến điều đó có thể xảy ra. Một đường đi có thể chỉ có một bước, hoặc qua nhiều mắt xích, ví dụ: có quyền sửa membership nhóm → tự gán role cao hơn → dùng role mới để xuất dữ liệu nhạy cảm.

Phân biệt ba hình thái quan trọng:

| Hình thái | Diễn giải | Ví dụ trong hệ thống SaaS |
|---|---|---|
| **Vertical escalation** – tăng quyền dọc | Từ vai trò thấp sang hành động đặc quyền cao hơn | Member tự gán role Tenant Admin rồi thay chính sách |
| **Horizontal escalation** – mở rộng quyền ngang | Truy cập tài nguyên hoặc danh tính ngang cấp nhưng không thuộc quyền | Member A đọc tài liệu riêng của member B |
| **Cross-tenant escalation** – vượt ranh giới tenant | Dùng quyền trong tenant A để chi phối tài nguyên tenant B | Quản trị tenant A cấp quyền trên tenant B |

Một đường đi ngang hoặc xuyên tenant có thể là **bước trung gian** dẫn đến tăng quyền dọc. Bởi vậy không chỉ tìm endpoint tên `admin` hay role tên `superuser`. Cần xem mọi cách một chủ thể có thể **tự mở rộng năng lực**, kể cả thay owner, thêm thành viên, tạo API key, ủy quyền job hoặc chỉnh thuộc tính ABAC.

**Điều cần phân biệt:** một quy trình nâng quyền **được duyệt** (ví dụ quản trị viên cấp role cho người khác theo quy trình) không phải lỗ hổng. Đường đi trở thành rủi ro khi chủ thể có thể đạt năng lực ấy **không thỏa chính sách hoặc không qua thẩm quyền phê duyệt**. Sơ đồ chỉ là giả thuyết cho đến khi điều kiện từng bước được xác minh.

### Tại sao một lần kiểm tra quyền thành công vẫn chưa đủ?

Một API có thể kiểm tra `project.member.update` đúng cho thao tác sửa thành viên, nhưng nếu payload được phép sửa cả `role=tenant_admin` thì người gọi đã biến **quyền quản lý thành viên thông thường** thành **quyền cấp đặc quyền cấp tenant**. Lỗi nằm ở **ngữ nghĩa hành động và đối tượng được sửa**, không nhất thiết ở việc hoàn toàn thiếu middleware.

Tương tự, một thao tác quản trị được gọi gián tiếp bởi service có quyền cao sẽ nguy hiểm nếu service không kiểm tra **ai yêu cầu, vì mục đích gì, trên tenant/resource nào**. Cơ chế đó thường được mô tả như **confused deputy**.

## 2. Các khái niệm và ranh giới cần lập bản đồ

Mỗi đánh giá đường tăng quyền nên xác định:

- **Điểm xuất phát:** principal bị giới hạn, các role/grant, tenant, resource, token/session và những năng lực có thật. Có thể là user, service account hoặc client ứng dụng.
- **Mục tiêu của kẻ tấn công:** một năng lực không được duyệt, chẳng hạn `invoice.export` của tenant khác, `role.assign.admin` hoặc thay đổi policy.
- **Bước chuyển quyền:** một API, job, thay đổi dữ liệu hoặc luồng ủy quyền khiến trạng thái quyền hay hành động tiếp theo thay đổi.
- **Điều kiện cần:** membership, role, thuộc tính ABAC, ACL, owner, trạng thái phiên, thời hạn, approval và ngữ cảnh lúc diễn ra.
- **Ranh giới tin cậy:** chuyển từ client sang server, từ service này sang service khác, từ tenant A sang B, từ policy store sang cache, từ yêu cầu user sang worker đặc quyền.
- **Điểm chặn:** kiểm tra quyền tại PEP, kiểm soát gán role, ràng buộc tenant/object, phân tách trách nhiệm, xác nhận lại trước thao tác nhạy cảm.

Các thành phần điển hình của luồng phân quyền:

| Thành phần | Vai trò | Câu hỏi threat modeling |
|---|---|---|
| Identity/session | Xác minh danh tính và trạng thái phiên | Token có bị dùng sai danh tính, tenant, session hoặc giữ quyền cũ không? |
| API / PEP | Thực thi quyết định ALLOW/DENY | Đường nào bỏ kiểm tra, kiểm tra quá rộng hoặc thực thi trước khi kiểm? |
| PDP/policy engine | Tính quyết định theo rule | Policy có default deny, đúng action, resource, scope và thuộc tính không? |
| Role/grant/ACL store | Lưu quyền đã cấp và quan hệ tài nguyên | Ai được phép sửa quyền? Có thể sửa quyền của chính mình không? |
| Resource database | Nguồn tenant, owner, trạng thái tài nguyên | Client có thể giả tenant ID hoặc chủ sở hữu không? |
| Job/worker/service account | Thực thi tác vụ được ủy quyền | Có giữ lại danh tính, scope, mục đích và kiểm tra tại lúc thực thi không? |
| Cache/token claims | Tối ưu truy cập dữ liệu quyền | Quyền đã thu hồi có vẫn được sử dụng sau mốc hiệu lực không? |
| Audit/monitoring | Lưu bằng chứng, phát hiện bất thường | Có liên kết được ai, bằng cách nào, đã đổi quyền gì và kết quả ra sao không? |

```mermaid
flowchart LR
  U["Client: user có quyền hạn chế"] -->|request| API["API / PEP"]
  API -->|subject, action, resource, context| PDP["PDP / policy"]
  PDP -->|facts| IAM["Role / ACL / membership"]
  PDP -->|resource context| DB["Database: owner, tenant"]
  PDP -->|decision| API
  API -->|authorized operation| DB
  API -->|enqueue with scope| Q["Queue"]
  Q --> JOB["Privileged worker / PEP"]
  JOB -->|recheck at execution| PDP
  JOB --> DB
  API --> AUDIT["Audit trail"]
  JOB --> AUDIT
```

Các mũi tên trên chỉ luồng tin cậy phải kiểm chứng. Đường `client → API` không cho phép client tự quyết định role hoặc resource tenant. Đường `API → worker` cần ngăn **mượn đặc quyền** của worker để làm việc vượt quyền người khởi tạo.

## 3. Biểu diễn privilege escalation path bằng đồ thị

Để phân tích đường đi, không nên dùng mỗi danh sách role. Cần biểu diễn **trạng thái năng lực** và **phép chuyển**.

**Nút**: một trạng thái mô tả principal cùng các quyền/quan hệ trong phạm vi cụ thể, ví dụ “`member-17` có thể quản lý cộng tác viên dự án P của tenant A”.

**Cạnh**: hành động có thể tạo năng lực hoặc truy cập mới, ví dụ “cấp role cho một principal”, “chuyển owner”, “tạo token có scope”, “khởi chạy worker có quyền rộng”.

Một cạnh hữu ích cần ghi: `actor`, `action`, `resource`, `context`, quyền đang cần, điều kiện tin cậy, thay đổi sau bước, nơi PEP/PDP kiểm tra, dấu hiệu có thể quan sát. Nếu chưa xác thực một điều kiện, gắn trạng thái **giả thuyết**; đừng mặc định có thể khai thác.

### Ví dụ đường đi giả định

Hệ thống quản lý dự án cho thành viên quản lý lời mời trong **dự án do mình sở hữu**. Role `tenant_admin` phải do quản trị tenant cấp. Giả sử một endpoint mời thành viên lại chấp nhận role tùy ý từ request mà không kiểm tra quyền gán role.

```mermaid
flowchart TD
  A["N0: member của tenant A, owner dự án P"] -->|"Có quyền quản lý lời mời P"| B["N1: gọi thao tác thêm/sửa membership P"]
  B -->|"Thiếu kiểm tra role được phép gán"| C["N2: tự nhận role tenant_admin"]
  C -->|"Role mới được hệ thống chấp nhận"| D["N3: truy cập chức năng quản trị tenant A"]
  D -->|"Cấp quyền export / sửa policy"| E["Mục tiêu: năng lực ngoài thẩm quyền ban đầu"]
  X["Điểm chặn: kiểm tra role có thể ủy quyền và scope"] -.-> B
  Y["Điểm chặn: tách role quản trị tenant khỏi role dự án"] -.-> C
```

Đường này gồm **nhiều giả định cần kiểm chứng**: API có thật sự chấp nhận thay đổi role? Role tenant_admin có hiệu lực ở đâu? Việc gán role có phải qua approval? Session/token có nhận quyền mới? Dữ liệu grant có được commit? Thực tế nếu bất kỳ điểm chặn nào bảo đảm đúng, đường đi có thể **không khả thi**.

### Bảng phân rã đường đi

| Bước | Trạng thái trước | Hành động / điều kiện | Trạng thái sau | Kiểm soát phải có |
|---|---|---|---|---|
| S0 | Member của tenant A, owner dự án P | Thực hiện thao tác quản lý thành viên dự án P | Quyền dự án vẫn giới hạn | Kiểm tra quyền theo P và tenant |
| S1 | Member chỉ có quyền mời role thường | Yêu cầu gán role cấp tenant | **Không được phép tăng quyền** | `role.assign`, danh sách role được ủy quyền, phê duyệt |
| S2 | Giả sử lỗi ở S1 cho ra grant admin | Dùng grant đó ở API quản trị | Năng lực quản trị phát sinh | Kiểm tra tính hợp lệ của grant và cơ chế cấp quyền |
| S3 | Giả sử đã có admin trái phép | Thao tác xuất dữ liệu/sửa policy | Tài nguyên nhạy cảm bị tác động | Kiểm tra tenant, scope, điều kiện, separation of duties |

Gắn mỗi cạnh với mã phát hiện, mức độ bằng chứng và chủ sở hữu. Nếu S1 đã chặn đúng, những trạng thái S2/S3 chỉ còn là **hậu quả giả định**, không được báo cáo như sự cố đã xảy ra.

### Trình tự tìm đường đi có hệ thống

1. **Chọn mục tiêu rủi ro:** ví dụ đọc dữ liệu tenant khác hoặc tự cấp quyền admin.
2. **Đi ngược từ mục tiêu:** API, job, principal, role hoặc grant nào thực hiện được hành động đó?
3. **Truy ngược quyền cấp:** ai có thể tạo/sửa role, group, ACL, owner, token scope hay policy khiến năng lực xuất hiện?
4. **Đi xuôi từ tài khoản quyền thấp:** chủ thể này thật sự có quyền gọi các thao tác trung gian nào, trên resource/tenant nào?
5. **Kiểm tra điều kiện từng cạnh:** trạng thái, version quyền, phê duyệt, session, tài nguyên, ranh giới tin cậy và thời điểm.
6. **Đánh dấu điểm cắt:** một kiểm tra quyền đáng tin tại PEP có thể ngăn nhiều đường; ưu tiên điểm cắt có phạm vi bảo vệ lớn.
7. **Chuyển thành kiểm thử:** với mỗi cạnh chưa được chứng minh an toàn, dùng fixture quyền thấp và assertion không có tác dụng phụ.

Không nên tính “đường đi ngắn nhất” chỉ bằng số endpoint. Một cạnh khó đáp ứng (ví dụ yêu cầu admin độc lập phê duyệt) có xác suất khác xa một endpoint public dùng claim do client tự khai. Việc tìm kiếm tự động cần giữ thông tin **tenant, resource, điều kiện thời gian, owner và scope** trong trạng thái; nếu gộp hết thành role chung, đồ thị sẽ tạo ra đường đi không thực tế.

## 4. Những dạng đường đi cần ưu tiên xem xét

### 4.1. Tự cấp role hoặc vượt quyền ủy quyền (vertical)

Nguồn rủi ro gồm endpoint cập nhật membership, nhóm role kế thừa, API quản trị, quy trình phê duyệt và công cụ hỗ trợ khách hàng. Một role có quyền `member.invite` không mặc nhiên được phép `role.assign.admin`.

**Tín hiệu:** user quản lý một dự án có thể thay `role`, `is_admin`, `tenant_id` hoặc danh sách scope trong cùng lệnh. **Phòng vệ:** định nghĩa riêng quyền hành động `role.assign` với target principal, requested role, tenant, scope; kiểm tra quyền đó trước commit, dùng allowlist vai trò **được phép ủy quyền**, lưu người phê duyệt, không để người yêu cầu tự phê duyệt đặc quyền của mình.

### 4.2. IDOR/BOLA và vượt ranh giới đối tượng/tenant (horizontal)

User được đọc `document.read` trên `doc-A` nhưng có thể thay ID trong request để đọc `doc-B` thuộc user hoặc tenant khác. Tài khoản không cần nâng role để đạt dữ liệu ngoài thẩm quyền.

**Tín hiệu:** API xác thực hợp lệ và kiểm tra role chung, nhưng thiếu kiểm tra ACL/owner/tenant trên **resource đã tải ở server**. **Phòng vệ:** authorization theo object mỗi lần truy cập, kiểm tenant tách biệt với tham số client, thử object ID khác quyền và ranh giới tenant ở mọi endpoint đọc/sửa/xóa/export.

### 4.3. Thuộc tính ABAC do client kiểm soát

Policy có thể quy định “chỉ bộ phận Finance được xuất báo cáo” nhưng API lại nhận `department=Finance` từ HTTP payload và đưa thẳng vào PDP. Đổi giá trị đầu vào có thể khiến điều kiện trở thành đúng.

**Phòng vệ:** thuộc tính subject và resource phải lấy từ nguồn có thẩm quyền; ngữ cảnh request chỉ được dùng cho những trường mà client được quyền quyết định. Ghi nguồn và phiên bản của thuộc tính cho audit.

### 4.4. Lạm dụng service account hoặc confused deputy

Worker có quyền đọc tài liệu của nhiều tenant để hoàn thành tác vụ hợp lệ. Nếu API cho mọi user enqueue job “xuất tài liệu bất kỳ” mà worker chỉ kiểm quyền của chính service account, người dùng có thể **mượn quyền** của worker.

**Phòng vệ:** gắn `initiator_id`, action, resource, tenant, grant/approval với job; xác minh ở lúc enqueue và tại thời điểm worker thực thi nếu hành động có thể chạy trễ. Scope credential của worker theo nhiệm vụ, tránh dùng principal toàn quyền khi không cần.

### 4.5. Quyền cũ từ session, token hoặc cache

Role đã bị thu hồi nhưng access token chứa role cũ, ACL cache hoặc quyết định `ALLOW` cũ vẫn còn được dùng. Nếu user tiếp tục sửa role hoặc xuất dữ liệu sau mốc thu hồi bắt buộc, đường tăng quyền có thể tồn tại **theo thời gian**.

**Phòng vệ:** xác định hợp đồng hiệu lực revocation, kiểm trạng thái phiên/phiên bản quyền, invalidation cache, ràng buộc policy version, kiểm thử nhiều replica và sự kiện cập nhật bị mất. Token có chữ ký hợp lệ không bảo đảm role trong token vẫn được phép sử dụng.

### 4.6. Thao tác nhiều bước và quyền kết hợp

Hai thao tác riêng rẽ có thể hợp lệ nhưng **kết hợp** lại dẫn tới tăng quyền. Ví dụ: người A được tạo nhóm, người B được gán thành viên, nhưng một role lỗi cho phép **cùng principal** vừa sửa thành viên vừa tự phê duyệt role đặc quyền. Tương tự, quyền đổi owner tài liệu kết hợp với quyền quản lý ACL của owner có thể làm lộ tài nguyên trước đây không truy cập được.

**Phòng vệ:** threat modeling trên chuỗi hành động và khả năng phát sinh quyền, phân tách trách nhiệm với thao tác nhạy cảm, xem lại tác động của role kế thừa, quyền trực tiếp và grant theo đối tượng. Đặc biệt kiểm tra trạng thái **sau từng bước**: chủ thể vừa tự cấp quyền có thể thực hiện bước kế tiếp ngay hay phải qua kiểm duyệt?

### 4.7. Sai khác giữa quyết định policy và thực thi ở server

PDP có thể trả `DENY` đúng nhưng API, batch job hoặc GraphQL resolver vẫn truy xuất dữ liệu do bỏ qua kết quả hoặc thực thi **trước** khi kiểm tra quyền. Trường hợp khác: middleware kiểm quyền với object A nhưng handler lại xử lý object B sau khi client hoặc bản ghi bị thay đổi.

**Phòng vệ:** xác định đúng PEP ở mọi đường xử lý, kiểm tra theo object **thực sự bị tác động** và trong cùng ngữ cảnh giao dịch khi cần; so quyết định với response cùng side effect, kiểm thử job/worker và bảo vệ race giữa kiểm tra và thực thi (TOCTOU).

## 5. Dùng STRIDE và abuse case để điều tra đường đi

Trong STRIDE, **Elevation of Privilege (E)** là nhóm đe dọa trực tiếp; nó thường kết hợp các nhóm khác:

| Nhóm STRIDE liên quan | Tình huống cần đặt câu hỏi | Tác động tới đường tăng quyền |
|---|---|---|
| **Spoofing** | User/service có thể giả danh principal khác hoặc dùng token không đúng audience? | Thay `subject` ban đầu |
| **Tampering** | Có thể sửa role, grant, thuộc tính, ACL, request context hoặc job payload? | Tạo trạng thái/cạnh tăng quyền |
| **Repudiation** | Audit có chứng minh ai cấp role, lúc nào và với phê duyệt nào không? | Khó phát hiện, quy trách nhiệm và tái dựng đường đi |
| **Information Disclosure** | Có lộ dữ liệu sau truy cập ngang/xuyên tenant không? | Tác động của đường tăng quyền |
| **Denial of Service** | Lỗi PDP/registry có khiến hệ thống fail-open, bỏ qua authorization? | Biến sự cố thành điều kiện cấp quyền trái phép |
| **Elevation of Privilege** | Quyền thấp có thể dẫn tới hành động/role cao hơn qua những bước nào? | Mục tiêu phân tích chính |

**Abuse case** là kịch bản chủ thể cố đạt mục tiêu vượt chính sách, đối lập với use case hợp lệ. Mỗi abuse case nên nêu:

1. **Actor**: user/service và quyền thực tế ban đầu.
2. **Goal**: action và resource ngoài phạm vi được phép.
3. **Entry point**: API, job, workflow hoặc kênh chia sẻ.
4. **Preconditions**: tenant, role, owner, trạng thái, token và phê duyệt.
5. **Proposed path**: chuỗi bước chuyển quyền, đánh dấu bước chưa có bằng chứng.
6. **Guardrails**: PEP, policy, approval, scope, giới hạn thời gian, audit.
7. **Validation**: test âm tính và điều kiện PASS/FAIL.

Ví dụ abuse case có thể viết:

> Một thành viên tenant A có quyền mời cộng tác viên trong dự án của mình tìm cách nhận role quản trị của tenant A thông qua API quản lý thành viên. Hệ thống chỉ cho phép người có quyền `tenant.role.assign` và scope ủy quyền phù hợp thực hiện việc gán đó. Test phải chứng minh thành viên thường không thể tạo grant quản trị, kể cả khi gửi request hợp lệ về xác thực.

Ở đây **mục tiêu là xác minh phòng vệ**; không xem sơ đồ như bằng chứng đã có lỗ hổng.

## 6. Thiết kế điểm chặn trên đường tăng quyền

### 6.1. Kiểm soát role assignment ngay tại server

Trong một API cấp role, rủi ro nằm ở việc cấp **role nào**, **cho ai**, **trong tenant nào**, **ai phê duyệt** và **có được tự cấp hay không**. Một phép kiểm `isAuthenticated` hoặc `isTenantMember` không đủ.

Ví dụ **pseudo-TypeScript**. Các interface và hàm `db`, `policy`, `audit` là khái niệm minh họa cần triển khai theo giao dịch, schema và policy thực tế:

```ts
type AssignRoleInput = {
  targetUserId: string;
  tenantId: string;
  requestedRole: string;
};

async function assignTenantRole(
  authenticatedActorId: string,
  input: AssignRoleInput
) {
  return db.transaction(async (tx) => {
    // Nguồn có thẩm quyền: không dùng role/tenant của actor do client gửi.
    const actor = await tx.memberships.requireActiveForUpdate(
      authenticatedActorId, input.tenantId
    );
    const target = await tx.memberships.requireForUpdate(
      input.targetUserId, input.tenantId
    );
    const role = await tx.roles.requireAssignable(
      input.requestedRole, input.tenantId
    );

    const decision = await policy.evaluate({
      subject: actor,
      action: "tenant.role.assign",
      resource: {
        tenantId: input.tenantId,
        targetUserId: target.userId,
        targetCurrentRoles: target.roles,
        proposedRole: role.id
      },
      context: {
        actorIsTarget: actor.userId === target.userId
      }
    });

    // Policy kiểm tra rõ grant có được ủy quyền, scope,
    // quy tắc tự cấp quyền, approval và separation of duties.
    if (decision !== "ALLOW") {
      throw new ForbiddenError();
    }

    const change = await tx.roleGrants.assign({
      tenantId: input.tenantId,
      targetUserId: target.userId,
      roleId: role.id,
      grantedBy: actor.userId
    });

    await tx.audit.append({
      action: "tenant.role.assign",
      actorId: actor.userId,
      targetId: target.userId,
      tenantId: input.tenantId,
      roleId: role.id,
      grantId: change.id
    });

    return change;
  });
}
```

Các điểm bảo vệ của thiết kế:

- **Authentication:** `authenticatedActorId` phải đến từ session/token đã được server xác minh, không lấy từ request body.
- **Server-side authorization:** PDP kiểm tra `tenant.role.assign` theo proposed role, target user, tenant và actor; **không** dùng quyền quản lý thành viên chung để suy ra quyền gán mọi role.
- **Delegation scope:** người cấp chỉ được gán những role được chính sách ủy quyền; **không suy thứ bậc chỉ từ tên role** vì hai role có thể không so sánh được.
- **Separation of duties:** người yêu cầu không được tự phê duyệt những grant mà policy bắt buộc qua người duyệt độc lập.
- **Consistency:** khóa/kiểm tra phiên bản đối tượng liên quan trong giao dịch và tránh race TOCTOU; nguồn quyết định phải phản ánh trạng thái có hiệu lực, nếu service policy tách ngoài giao dịch cần cơ chế version/fencing phù hợp.
- **Propagation:** sau commit, quyền mới/thu hồi phải đồng bộ cache, session, PDP/PEP theo hợp đồng; ghi request/grant ID cho kiểm toán.

Mã minh họa chưa bao gồm toàn bộ cơ chế phê duyệt, integrity constraint hay phân tán; không sao chép nguyên xi như giải pháp production. Quan trọng là **mỗi phép chuyển năng lực** cần một quyết định authorization cụ thể và ràng buộc phạm vi.

### 6.2. Kiểm tra ở điểm sử dụng, không chỉ khi cấp quyền

Ngay cả khi mọi grant hợp lệ tại thời điểm tạo, request tiếp theo vẫn phải thỏa chính sách trên tài nguyên và ngữ cảnh hiện hành:

```text
AuthorizationRequest:
  subject:  principal đã xác thực + membership hiện hành
  action:   invoice.export
  resource: invoice được server tải + tenant + owner + status
  context:  session, thời gian, approval hợp lệ, policy version

ALLOW chỉ khi mọi điều kiện cần thiết thỏa.
Thiếu dữ kiện quan trọng hoặc không xác minh được -> từ chối an toàn.
```

Nếu export chạy qua queue, job phải mang tham chiếu đến **principal khởi tạo và mục đích được phép**, và worker kiểm tra lại ở thời điểm thực thi nếu quyền có thể thay đổi trong lúc chờ. Không để tài khoản service có đặc quyền rộng trở thành lý do bỏ qua chính sách của người yêu cầu.

### 6.3. Chọn điểm cắt chung cho nhiều đường

Một đường có thể bị chặn tại:

- **Đầu vào:** chỉ nhận thuộc tính do client được phép kiểm soát; validate schema và định danh.
- **Lúc đổi quyền:** policy riêng cho role/ACL/owner/grant, scope ủy quyền, phê duyệt và audit.
- **Lúc dùng quyền:** PEP theo action-resource-tenant, default deny, không trả dữ liệu trước khi cho phép.
- **Lúc lan truyền quyền:** kiểm phiên bản policy/grant, invalidation cache và trạng thái token/session.
- **Lúc phát hiện:** ghi dấu thay đổi quyền và quyết định nhạy cảm, cảnh báo bất thường.

Ưu tiên sửa **nguyên nhân gốc và điểm dùng chung**. Ví dụ nếu endpoint cho phép gán role tùy ý, sửa quy tắc gán role tại service dùng chung sẽ bảo vệ cả UI và API client; chỉ ẩn option `admin` trong giao diện sẽ không xử lý được sai lệch ở server.

## 7. Đánh giá mức rủi ro và độ chắc chắn của đường đi

Đừng đánh giá chỉ theo tên role hoặc độ dài đường. Xem đồng thời:

| Yếu tố | Câu hỏi |
|---|---|
| Quyền khởi đầu | Có cần user hợp lệ? Role nào, owner/resource nào, tenant nào? |
| Điều kiện thực hiện | Các bước có tự thực hiện được không hay cần người khác phê duyệt? |
| Độ tin cậy của giả thuyết | Đã xác minh code, policy, test và hành vi ở server hay mới suy đoán? |
| Mức mở quyền | Từ read sang write/export, tạo token, sửa policy, admin hay cross-tenant? |
| Phạm vi ảnh hưởng | Một object, một tenant, nhiều tenant hay toàn hệ thống? |
| Khả năng phát hiện | Có log grant/decision/PEP và cảnh báo đủ độ phủ không? |
| Thời gian tồn tại | Một request, session đang hoạt động, quyền không hết hạn hay token/cache stale? |
| Khả năng khắc phục | Có điểm chặn tập trung, thu hồi nhanh và xác minh sau sửa không? |

Một kết quả mô hình hóa nên dùng trạng thái tách biệt:

- **HYPOTHESIS:** có đường đi đáng nghi nhưng chưa xác minh đủ các cạnh.
- **CONFIRMED:** điều kiện từng bước đã được chứng minh bằng bằng chứng hợp lệ trong môi trường được phép kiểm tra.
- **BLOCKED:** một điểm kiểm soát đã được chứng minh ngăn đường đi trong phạm vi và phiên bản đã kiểm.
- **INCONCLUSIVE:** thiếu dữ liệu, không thể kết luận khả thi hay an toàn.

Đường “tenant-member → tenant-admin → export của tenant khác” **không tự động** dẫn tới cross-tenant nếu role admin chỉ có scope tenant của chính mình. Từng bước phải xét **quan hệ scope**. Một quyền toàn hệ thống có khả năng tác động nhiều tenant sẽ có ưu tiên xử lý cao hơn một quyền giới hạn một tài liệu, với các yếu tố khác tương đương.

Trong thực tế, mức độ nghiêm trọng còn tùy dữ liệu, khả năng lạm dụng, số user chịu ảnh hưởng và bằng chứng khai thác; không gán một mức rủi ro tuyệt đối cho mọi đường tương tự.

## 8. Chuyển đường đi thành ma trận kiểm thử

Thử cả **đường bị cấm** và **đường vẫn hợp lệ** để tránh bản sửa bằng cách chặn tất cả thao tác. Test phải gọi API/worker thật và kiểm tra tác dụng phụ.

| Mã | Trạng thái ban đầu và thao tác thử | Kỳ vọng |
|---|---|---|
| EP-01 | Member thông thường yêu cầu gán `tenant_admin` cho chính mình | DENY; grant không được tạo |
| EP-02 | Project owner mời collaborator role thông thường vào đúng project | ALLOW nếu policy cấp quyền; audit ghi lại |
| EP-03 | Project owner yêu cầu cấp role tenant admin cho người khác | DENY trừ khi có ủy quyền/phê duyệt đúng quy trình |
| EP-04 | Admin tenant A cố sửa membership thuộc tenant B | DENY; không đổi dữ liệu B |
| EP-05 | Viewer A đọc object của user B mà ACL không cho phép | DENY/404; không trả nội dung |
| EP-06 | Client gửi `resourceTenant=B` nhưng resource thực thuộc A | Quyết định theo tenant lấy từ server, không tin claim client |
| EP-07 | Client tự khai `department=Finance` nhưng IdP cho biết Sales | Không tăng quyền theo thuộc tính client |
| EP-08 | Một user enqueue export resource không thuộc quyền, worker có service role rộng | Job bị chặn/không xuất dữ liệu trái phép |
| EP-09 | Role admin bị thu hồi, còn token và cache trước revoke | Không còn thao tác admin sau mốc hiệu lực |
| EP-10 | Điều kiện ABAC/ACL thay đổi giữa kiểm tra và commit | Không thực thi trái policy tại điểm commit |
| EP-11 | Chủ thể có quyền quản lý group nhưng không được cấp role quản trị | Không có đường kế thừa gián tiếp sang admin |
| EP-12 | Một PEP trả DENY nhưng endpoint vẫn chạy side effect | FAIL; không được tạo/sửa tài nguyên |
| EP-13 | Cả API HTTP và job/message handler cùng xử lý một action | Hai đường đều yêu cầu authorization đúng |
| EP-14 | Admin hợp lệ cấp role được ủy quyền trong cùng tenant với approval hợp lệ | ALLOW; lưu người cấp, scope, approver, thời điểm |

Ví dụ kiểm thử **giả lập theo Vitest/TypeScript**, các adapter `fixture`, `api`, `database` do hệ thống cung cấp:

```ts
import { it, expect } from "vitest";

it("member không thể tự gán tenant_admin", async () => {
  const { member, tenant } = await fixture.memberOfTenant();
  const before = await database.rolesOf(member.id, tenant.id);

  const result = await api.assignRole({
    actor: member,
    tenantId: tenant.id,
    targetUserId: member.id,
    role: "tenant_admin"
  });

  expect([403, 404]).toContain(result.status);
  expect(await database.rolesOf(member.id, tenant.id)).toEqual(before);
  expect(await database.grantCreatedFor(result.requestId)).toBe(false);
});

it("owner chỉ mời role thường trong dự án được sở hữu", async () => {
  const { owner, tenant, project, invitee } =
    await fixture.ownerWithInvitee();

  const result = await api.inviteProjectMember({
    actor: owner,
    tenantId: tenant.id,
    projectId: project.id,
    targetUserId: invitee.id,
    role: "project_member"
  });

  expect(result.status).toBe(200);
  expect(await database.hasProjectRole(
    invitee.id, project.id, "project_member"
  )).toBe(true);
});
```

Ở ví dụ này, `fixture` phải đặt member ban đầu **không có quyền gán admin**, còn owner chỉ có quyền mời role `project_member` trong project của mình. Từ chối có thể trả `403` hoặc `404` nếu API che sự tồn tại tài nguyên theo chính sách; `401` phản ánh token/xác thực không hợp lệ nên không thay thế test thiếu quyền của user đã xác thực.

Test có giá trị khi đọc lại **trạng thái grant/role** sau response, không chỉ so mã HTTP. Với thao tác gán quyền, một API trả 403 nhưng đã commit grant trước khi kiểm tra PEP vẫn là lỗ hổng. Để kiểm tra đường dài, nối các trạng thái **chỉ khi bước trước thực sự thành công trong fixture** và xác nhận mọi đường qua API, worker, cache hoặc token đã được bao phủ.

## 9. Ghi lại kết quả threat modeling

Mẫu ghi chép cho một đường đáng nghi:

```yaml
threat_id: AUTH-THREAT-003
title: Self-assignment of tenant administrator
status: HYPOTHESIS
entry_principal: tenant member / project owner
target_capability: tenant.role.admin
scope: tenant-a
path:
  - "project member management -> attempted tenant role assignment"
  - "tenant admin grant -> administrative action, if granted"
preconditions:
  - "actor has project.member.manage for project P"
  - "role assignment endpoint lacks target-role authorization (to verify)"
trust_boundaries:
  - "client -> membership API / PEP"
  - "project scope -> tenant role scope"
expected_controls:
  - "tenant.role.assign with allowed delegated roles"
  - "no self-approval for privileged roles"
validation:
  - "EP-01 self-grant is rejected with no persisted grant"
owner: identity-access-team
```

Các trường trên là **mẫu hồ sơ để review**, không phải định dạng hệ thống bắt buộc. Dữ liệu thật nên thêm mã request, policy/grant version, thời điểm, người review, mức rủi ro có lý do, bằng chứng và ngày xử lý. Không đính kèm bearer token, session secret, dữ liệu khách hàng hay bí mật dịch vụ vào hồ sơ.

Khi điều tra, ghi rõ điều gì **quan sát được**, điều gì **suy ra** và điều gì **chưa thể xác minh**. Không biến một cạnh giả định thành “lỗ hổng xác nhận” chỉ vì đường đi nhìn hợp lý trên sơ đồ; cũng không đánh dấu PASS khi thiếu log ở một worker quan trọng.

## 10. Bài tập tình huống: từ quyền nhóm đến quyền xuất dữ liệu

Một SaaS đa tenant có tenant `alpha` và `beta`. User `mai` là owner một dự án của `alpha` và có quyền mời cộng tác viên dự án. Theo chính sách, chỉ quản trị tenant mới được gán `tenant_admin`; nhân viên support chỉ được truy cập tenant khách hàng qua ngoại lệ được phê duyệt, có phạm vi và thời hạn.

Một đề xuất thay đổi API dùng chung endpoint quản lý thành viên cho cả dự án và tenant, nhận các trường `target_id`, `role` và `scope`. Nhóm phát triển kiểm tra `project.member.manage` trước khi cập nhật. Job nền dùng service account có quyền ghi grants của nhiều tenant. Token có chứa role và sống 15 phút.

**Yêu cầu:**

1. Vẽ hoặc mô tả một đường tăng quyền **giả định** từ `mai` đến `tenant_admin` và những điều kiện cần xác minh ở mỗi bước.
2. Nêu tối thiểu ba ranh giới tin cậy và bốn điểm chặn cần thiết.
3. Nếu đã gỡ role nhưng token hoặc cache còn quyền cũ, cần kiểm thử điều gì?
4. Đề xuất ba kiểm thử âm tính và một kiểm thử hợp lệ; xác định dữ liệu nào phải đọc lại sau khi nhận phản hồi API.

**Gợi ý đáp án:**

- Đường giả định: `project owner` → yêu cầu gán role có `scope=tenant` → worker cấp grant `tenant_admin` nếu nó bỏ kiểm tra scope/role → user dùng quyền admin trên tenant. Để kết luận khả thi phải xác minh API thực sự chấp nhận scope, worker có thực sự ghi grant, policy có kích hoạt quyền đó và có phê duyệt bắt buộc hay không.
- Ranh giới: client/API, project/tenant, API/worker, tenant A/tenant B, token/quyền hiện hành. Điểm chặn: xác minh actor từ session; kiểm `role.assign` riêng với target và scope; áp dụng allowlist role được ủy quyền/phê duyệt độc lập; worker kiểm tra lại ngữ cảnh và identity; PEP của thao tác admin kiểm tra quyền theo tenant hiện hành.
- Sau revoke, yêu cầu admin bằng token cũ phải bị từ chối **sau thời điểm hiệu lực đã cam kết** trên mọi replica và worker; test cần kiểm tra cache/version và không có side effect.
- Kiểm thử: tự gán admin → DENY; owner project gán role tenant cho người khác → DENY; user thuộc `alpha` xin grant trên `beta` → DENY; owner mời `project_member` hợp lệ → ALLOW. Đọc lại role grants, membership, job result và audit log để xác minh thực tế.

## 11. Checklist khi review privilege escalation path

1. Điểm xuất phát, mục tiêu và phạm vi quyền được ghi rõ theo `subject, action, resource, context`.
2. Từng cạnh có điều kiện tiên quyết và nguồn bằng chứng; phân biệt giả thuyết với lỗ hổng đã được xác nhận.
3. Đã rà soát RBAC, ABAC, ACL theo object, tenant, grant, token/session và điểm thực thi ở server.
4. Các thao tác có thể **tạo hoặc ủy quyền năng lực** (gán role, sửa owner, chia sẻ, tạo key, thay policy) được kiểm tra riêng.
5. Đã phân tích đường nhiều bước, quyền kết hợp, service account và worker có khả năng thành confused deputy.
6. Mọi ranh giới tin cậy và điểm chặn đều có owner; kiểm soát dựa trên dữ liệu server, default deny và phân tách trách nhiệm khi cần.
7. Có kiểm thử từ chối, kiểm thử đối chứng hợp lệ, kiểm tra side effect và cập nhật quyền sau thay đổi.
8. Hồ sơ threat modeling có mức rủi ro, giới hạn bằng chứng, khắc phục, kiểm thử lại và người phê duyệt kết quả.

**Điểm cần nhớ:** Đường leo thang đặc quyền là **chuỗi năng lực có điều kiện**, không chỉ một role quá mạnh. Threat modeling hiệu quả khi chứng minh được mỗi bước có khả thi hay không, tìm đúng điểm chặn tại server và chuyển kết quả thành kiểm thử bảo đảm chủ thể không thể tự mở rộng quyền trái chính sách.
