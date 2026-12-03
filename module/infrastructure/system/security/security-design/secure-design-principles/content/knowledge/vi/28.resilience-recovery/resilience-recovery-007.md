# Failover không làm mất authorization

Một hệ thống quản lý hồ sơ khách hàng phục vụ nhiều doanh nghiệp bằng hai vùng hạ tầng. Vùng A xử lý lưu lượng chính, vùng B ở chế độ dự phòng. Người dùng U từng được cấp quyền xem hồ sơ H1 nhưng quyền vừa bị thu hồi vì kết thúc hợp đồng. Trạng thái thu hồi đã được ghi ở A; bản sao chính sách ở B còn trễ vài giây. Đúng lúc đó A gặp sự cố. Load balancer chuyển yêu cầu sang B, nơi còn một cache `ALLOW` cũ. Nếu B trả hồ sơ cho U chỉ để “giữ hệ thống luôn sẵn sàng”, **failover đã biến một sự cố availability thành lộ dữ liệu do mất authorization**.

Một biến thể khác: vùng dự phòng không truy cập được Policy Decision Point (PDP). Developer đặt `catch { return true }` cho hàm kiểm quyền để API vẫn chạy. Hoặc phiên bản recovery dùng tài khoản database quản trị, không bật Row-Level Security (RLS) như vùng chính. Hai môi trường có thể cùng trả mã `200` cho cùng request, nhưng một bên có cơ chế phân quyền thực, bên kia không.

**Failover không làm mất authorization** nghĩa là **chuyển tải sang thành phần/vùng/phiên bản dự phòng không được làm suy yếu các bất biến về ai có quyền làm gì, trên tài nguyên nào và trong điều kiện nào**. Nếu không chứng minh được quyền tại thời điểm cần thiết, hệ thống phải chọn hành vi được thiết kế theo hướng bảo vệ: từ chối, trì hoãn, dùng một quyền có phạm vi và thời hạn đã xác minh, hoặc chỉ phục vụ một phần dữ liệu có chính sách công khai rõ ràng. Không được xem sự cố là giấy phép nâng quyền.

Bài học thuộc chương **Resilience và recovery** trong module *Secure Design Principles*, tập trung áp dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ hệ thống**, xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước triển khai.

> **Bất biến thiết kế:** tại mọi đường thực thi — vùng chính, vùng dự phòng, cache, worker, backup restore và đường vận hành khẩn cấp — thao tác cần quyền chỉ thực thi khi có quyết định cho phép hợp lệ với đúng **principal–action–resource–context**. Thiếu dữ liệu hoặc không kiểm chứng được quyết định **không được tự biến thành ALLOW**.

## 1. Kết quả học tập

Hoàn thành bài này, người học có thể:

1. Phân biệt **failover, recovery, disaster recovery, active-active, active-passive** và phạm vi bất biến authorization.
2. Giải thích rủi ro **stale policy, stale permission cache, replica lag, split brain, key rotation, token scope và fail-open fallback**.
3. Thiết kế một kiến trúc **PDP/PEP** duy trì quyết định PERMIT có thẩm quyền sau failover.
4. Xác định phần nào của **authorization state** phải được sao chép, đồng bộ hoặc kiểm tra thời hạn.
5. Đánh giá **RPO/RTO** không chỉ theo dữ liệu nghiệp vụ mà cả trạng thái revoke, policy, role, ACL, grant và session.
6. Tổ chức failover cho REST/gRPC, worker, queue, database, object storage, IAM, KMS và control plane mà không bypass quyền.
7. Thiết kế chế độ **degraded operation** được phép, thay vì `allowAll` hoặc system-admin fallback.
8. Xử lý quyền thay đổi khi job chờ, khi worker được khởi động lại hoặc khi client retry.
9. Lập fault-injection và negative tests để kiểm chứng không có dữ liệu/side effect trái quyền.
10. Viết ADR, runbook, các chỉ số đo và checklist bảo mật cho quy trình chuyển vùng và khôi phục.

## 2. Authorization phải là bất biến xuyên suốt failover

Trong một request bình thường, quyết định quyền có thể được biểu diễn:

\[
\operatorname{Permit}(p,a,r,c)=
\begin{cases}
1,& \text{khi có bằng chứng ALLOW còn hợp lệ và mọi ràng buộc bắt buộc thỏa}\\
0,& \text{trong các trường hợp còn lại}
\end{cases}
\]

Trong đó:

- \(p\): **principal** đã xác thực — user, service, workload identity hoặc system job.
- \(a\): **action** — đọc, xóa, sửa, chia sẻ, hoàn tiền, xuất file, phê duyệt.
- \(r\): **resource** — đối tượng cụ thể thuộc tenant, project, account và trạng thái.
- \(c\): **context** — tenant đang hoạt động, phiên bản resource/policy, thời hạn grant, approval, environment, thời gian.

Sau failover, cùng một request phải được đánh giá theo **cùng bất biến bảo mật**, dù kết quả của một request có thể thay đổi hợp lệ vì quyền đã bị thu hồi hoặc policy đã cập nhật.

### Ba điều không được đánh đồng

1. **Failover thành công về định tuyến**: traffic đến vùng dự phòng.
2. **Failover thành công về availability**: một số chức năng vẫn đáp ứng SLO.
3. **Failover thành công về an toàn**: không thao tác nào bỏ qua các điều kiện authorization bắt buộc.

Đạt điều 1 và 2 **không tự chứng minh điều 3**. Một API trả nhiều `200` nhờ tắt policy checks có thể có availability cao trên dashboard nhưng không an toàn.

### Một ví dụ rất cụ thể

```text
U thuộc tenant A, chỉ có document.read trên D1.

Trước sự cố:
  GET D1                    -> PERMIT
  POST D1/share             -> DENY
  GET D2 thuộc tenant B     -> DENY

Sau chuyển sang vùng B:
  GET D1                    -> PERMIT nếu quyền còn hợp lệ
  POST D1/share             -> vẫn DENY
  GET D2 thuộc tenant B     -> vẫn DENY

Nếu không kiểm chứng được quyền:
  không "tạm" trả D1/D2 hoặc chạy share bằng service admin.
```

**Mục tiêu không phải bảo đảm mọi request hợp lệ vẫn thành công trong mọi thảm họa.** Một số thao tác có thể tạm không khả dụng để giữ ranh giới quyền.

## 3. Failover xảy ra ở những tầng nào?

| Tầng | Chuyển đổi thường gặp | Nguy cơ mất authorization |
| --- | --- | --- |
| Load balancer/API gateway | Vùng A → vùng B | B bỏ middleware/decorator; route public mặc định |
| Service instance | Pod/VM khác | Config `skipAuth`, credential và cache không giống |
| Authentication/IdP | Issuer hoặc endpoint dự phòng | Token validation lỏng, issuer/audience sai |
| PDP/authorization service | Bản sao policy engine | Rule version/deny/revoke trễ hoặc khác |
| Database | Primary → replica/promoted standby | ACL/RLS/grant state thiếu, DB role quá rộng |
| Cache | Cụm Redis khác | `ALLOW` cũ hoặc cache key thiếu tenant |
| Queue/worker | Job xử lý bởi nhóm worker dự phòng | Service account có quyền cao, không recheck |
| Object storage/CDN | Bucket/region dự phòng | Object public, bucket policy khác, signed URL sai scope |
| KMS/secret manager | Key replica hoặc vault dự phòng | App dùng default key hoặc bỏ encryption/verification |
| Control plane | DR controller, CI/CD, admin interface | Người vận hành quyền quá rộng hoặc break-glass không audit |
| Backup/restore | Snapshot cũ → môi trường mới | Role/revoke/ACL cũ sống lại, policy khác bản dữ liệu |

**Điểm chung:** đổi một thành phần phục vụ không được đổi người có quyền truy cập tài nguyên, trừ khi đó là một **quyết định quyền hợp lệ được ghi nhận**, không phải hệ quả vô tình của topology.

## 4. Fail-open và fail-secure trong recovery

### Anti-pattern: policy lỗi thì cho qua

```ts
// CỐ TÌNH KHÔNG AN TOÀN.
async function checkAccess(request: AuthzRequest): Promise<boolean> {
  try {
    return await primaryPdp.isAllowed(request);
  } catch {
    return true; // "Cho hệ thống sống trong lúc failover".
  }
}
```

Đây là **fail-open**: đúng lúc hệ thống không xác minh được quyền, nó mở quyền. Điều kiện kích hoạt còn có thể bị attacker cố gây ra bằng cách ép PDP timeout.

### Điểm thực thi chỉ nhận PERMIT tường minh

```ts
type PolicyDecision =
  | { kind: "PERMIT"; policyVersion: string; subjectVersion: string }
  | { kind: "DENY"; reasonCode: string }
  | { kind: "NOT_APPLICABLE" }
  | { kind: "INDETERMINATE"; errorCode: string };

function enforce(decision: PolicyDecision): void {
  if (decision.kind !== "PERMIT") {
    throw new AccessDenied();
  }
}
```

PEP (Policy Enforcement Point) vẫn phải xử lý `DENY`, `NOT_APPLICABLE` và `INDETERMINATE` theo hướng **không thực thi action nhạy cảm**. Mã HTTP có thể khác: thiếu quyền thường trả `403`, còn PDP lỗi có thể được ghi nhận và trả lỗi tạm thời `503`, nhưng **không trường hợp nào tạo một side effect yêu cầu PERMIT**.

### Không phải mọi dữ liệu đều phải tắt khi PDP lỗi

Nội dung công khai **có allow policy cho anonymous** và không chứa thông tin nhạy cảm có thể tiếp tục được phục vụ theo contract. Một số capability đã được cấp có chữ ký, scope, expiry và điều kiện revoke phù hợp cũng có thể tiếp tục trong **cửa sổ được thiết kế**.

Điểm phân biệt: **vẫn có căn cứ cho phép đã xác minh**, không phải “vì thiếu PDP nên ai cũng được phép”.

## 5. Threat model xuyên vùng: tài sản, chủ thể và ranh giới tin cậy

Giả sử kiến trúc có:

- Hai tenant `tenant_A` và `tenant_B`.
- User U được quyền đọc tài liệu D1 của A, không được đọc D2 của B.
- Region A xử lý request chính, region B dự phòng.
- Authentication dựa vào IdP phát access token.
- Authorization dựa vào membership, role, document ACL, policy và resource state.
- Data nằm trong DB và object storage; worker xuất file theo job.
- Một số trạng thái được nhân bản bất đồng bộ giữa vùng.

### Bề mặt tấn công

```mermaid
flowchart TD
    C["Client / user U"] --> LB{"Global routing / edge"}
    LB --> A["Region A: API + PEP"]
    LB --> B["Region B: API + PEP"]
    A --> PA["PDP A / policy state"]
    B --> PB["PDP B / policy state"]
    A --> DA[("Data A + ACLs")]
    B --> DB[("Data B + ACL replica")]
    PA -. "Policy/revocation replication" .-> PB
    DA -. "Data/ACL replication" .-> DB
    W["Async workers / DR workers"] --> PB
    W --> DB
    OP["Privileged recovery operator"] --> CTRL{"DR control plane"}
    CTRL --> LB
    CTRL --> B
```

### Câu hỏi threat model

- Region B lấy **danh tính caller** ở đâu, bằng chứng có được xác minh như A không?
- Chính sách `DENY` có hiện diện ở B đúng phiên bản không?
- Grant bị revoke ở A nhưng chưa đến B có thể còn hiệu lực bao lâu?
- Resource/ACL/tenant metadata có được replicate **nhất quán** không?
- Actor có thể ép failover hoặc gọi trực tiếp regional endpoint để chọn vùng có policy yếu hơn không?
- DR workers được cấp quyền nào? Chúng có thể đọc mọi tenant không?
- KMS key, JWKS và service identity có tồn tại ở B với đúng trust anchor không?
- Nếu dữ liệu được restore từ backup cũ, quyền đã thu hồi có quay trở lại không?
- Khi split brain xảy ra, hai vùng có thể cùng cấp/thu hồi grant trái nhau không?
- Có audit để truy ra request nào đã được PERMIT trong thời gian recovery không?

**Đừng chỉ xem “vùng B giống vùng A” là bằng chứng.** Cần kiểm effective policy/IAM/RLS và đường thực thi thực tế.

## 6. Authorization state là dữ liệu trọng yếu của DR

Một kế hoạch DR thường tập trung vào database nghiệp vụ mà quên rằng **trạng thái phân quyền cũng là dữ liệu phải được bảo vệ về tính toàn vẹn và tính mới**.

### Những thành phần cần inventory

| Nhóm | Ví dụ | Tại sao ảnh hưởng failover? |
| --- | --- | --- |
| User identity | User ID, trạng thái account, session | User bị khóa không được tự đăng nhập lại |
| Tenant membership | User thuộc tenant nào | Không mở quyền cross-tenant |
| Roles và permissions | `invoice.approve`, `document.share` | Role/permission mới hoặc revoke cần nhất quán |
| ACL/ReBAC relationships | Owner, viewer, editor, project membership | Đúng đối tượng được phép truy cập |
| Mandatory deny constraints | Legal hold, classification, isolation | Deny rule không được biến mất trong B |
| Policy code/version | PDP rules, combining algorithm | Hai vùng không áp policy khác nhau ngoài ý định |
| Grant/delegation | OBO grant, scoped capability, approval | Không cho phép quá thời hạn/scope |
| Revocation state | Invalidated session/token/grant, epoch | Cache/token cũ có thể được dùng lại |
| Workload identity | Service account, mTLS, IAM role | Worker dự phòng chỉ có quyền được giao |
| Trust material | Signing keys/JWKS, CA roots, KMS references | Không bỏ signature verification vì thiếu key |
| Resource metadata | Tenant, owner, classification, state, version | Policy cần đúng resource state |
| Security audit | Grant/revoke/action/decision events | Điều tra thay đổi và khôi phục |

**Đồng bộ business rows mà bỏ ACL/role/revoke có thể dẫn tới hệ thống nhìn dữ liệu mới bằng chính sách cũ**. Ngược lại, replicate policy mới mà data vẫn cũ có thể làm quyết định quyền sai vì resource owner/classification chưa cập nhật.

## 7. RPO/RTO phải bao gồm phân quyền

**Recovery Point Objective (RPO)** là mục tiêu về lượng dữ liệu/thời gian trạng thái có thể mất sau sự cố; **Recovery Time Objective (RTO)** là mục tiêu thời gian khôi phục dịch vụ. Trong thiết kế secure failover, chúng phải được đánh giá **theo các bất biến authorization**, không chỉ tổng dung lượng dữ liệu.

Ví dụ:

- Business table có RPO mục tiêu 60 giây.
- Membership/ACL có replication lag 30 giây.
- Revocation state có replication lag 5 phút.
- Region B sẵn sàng nhận traffic sau 20 giây.

Dù API phục hồi trong 20 giây, **một grant đã bị thu hồi trong 5 phút gần nhất có thể sống lại ở B**. Một kiến trúc không thể gọi là “authorization preserved” chỉ dựa vào RTO.

### Xác định ngưỡng theo class

| Loại thay đổi | Ví dụ | Mức nhất quán cần đánh giá |
| --- | --- | --- |
| Cấp quyền thấp rủi ro | Cho xem bản nháp nội bộ | Có thể chấp nhận trì hoãn grant mới theo policy |
| Thu hồi quyền nhạy cảm | User nghỉ việc, revoke admin | Thường cần ngăn sử dụng revoke cũ ở mọi vùng có thể phục vụ |
| Deny bắt buộc | Legal hold, tenant isolation | Không được fail-open do thiếu rule/metadata |
| Xử lý thanh toán | Approval, amount, recipient | Cần giữ tính toàn vẹn transaction và quyền |
| Session bị khóa | Compromised account/token | Cần chính sách revoke và tối đa thời gian hiệu lực |
| Public feature config | Published article visibility | Có thể có cache TTL đã công bố, tùy dữ liệu |

**Một mô hình thiết kế có thể cho chậm cấp quyền (false deny) hơn là chậm thu hồi quyền (false allow)**. Không có RPO chung an toàn cho mọi permission; phải phân loại theo rủi ro và nghĩa vụ của hệ thống.

### RTO “an toàn” có thể lớn hơn RTO chuyển route

SLO recovery cần phân biệt:

\[
T_{\text{safe-ready}}
=
T_{\text{route}} + T_{\text{security-gate}}
\]

Đây là biểu diễn khái niệm; thực tế các bước có thể chạy song song. **Một vùng có API health check xanh nhưng security-gate chưa đạt không nên nhận traffic cần quyền nhạy cảm**.

## 8. Sự khác nhau giữa active-passive và active-active

### Active-passive

- Vùng A phục vụ, B dự phòng.
- B cần standby policy, trust material và dữ liệu sẵn sàng theo ngưỡng đã xác định.
- Khi A lỗi, B được promote sau khi kiểm security prerequisites.
- Nguy cơ: B là môi trường ít được dùng nên cấu hình IAM/RLS/key rotation bị drift.

### Active-active

- Cả A và B đồng thời nhận traffic.
- Permission grants/revokes phải có semantics rõ khi concurrent writes.
- Client có thể chuyển qua lại giữa hai vùng trong một session.
- Nguy cơ: người dùng cố chọn vùng có policy/ACL cũ, consistency lag và split brain.

### Ma trận quyết định

| Kiến trúc | Thuận lợi | Nguy cơ authorization |
| --- | --- | --- |
| Một vùng, nhiều replicas | State gần nhau, đơn giản | Một lỗi config/PDP có thể tác động toàn vùng |
| Active-passive cross-region | DR khi vùng chết, cấu trúc rõ | Drift và replication lag vùng dự phòng |
| Active-active cross-region | Latency và availability tốt | Concurrent grant/revoke, stale reads, split brain |
| Edge/offline authorization | Một số tác vụ vẫn chạy khi mất kết nối | Revoke khó tức thời, phạm vi/TTL của quyết định offline |
| Static public fallback | Duy trì nội dung public | Dễ lộ cache private nếu phân loại không đúng |

**Không nên chọn active-active chỉ vì “càng nhiều vùng càng bảo mật”**. Cần mô hình consistency cho permission, source of truth và conflict-resolution rule có thể kiểm thử.

## 9. Authorization cần kiểm ở đúng nơi thực thi

Một API Gateway có thể xác thực token trước khi route sang A hoặc B. Nhưng gateway không phải lúc nào cũng biết user có quyền trên **invoice I1**, **document D1** hoặc **tenant T**.

### Các vai trò

- **PEP:** ngăn hành động cho đến khi có quyết định quyền hợp lệ.
- **PDP:** tính quyết định quyền từ policy và attributes.
- **PIP:** cung cấp attributes như membership, resource owner, classification.
- **PAP:** điểm quản lý policy có version/review.

### Luồng failover đúng

```mermaid
sequenceDiagram
    participant C as Client
    participant E as Edge
    participant B as Region B API / PEP
    participant P as Region B PDP
    participant S as Trusted resource + grant state
    participant D as Scoped data
    C->>E: GET document D1
    E->>B: Verified request context
    B->>B: Verify authenticated principal and action
    B->>S: Load resource/tenant/ACL metadata
    S-->>B: State + version
    B->>P: Evaluate principal/action/resource/context
    P-->>B: PERMIT / DENY / INDETERMINATE
    alt Explicit PERMIT and secure readiness
        B->>D: Read scoped fields
        D-->>B: Authorized projection
        B-->>C: 200 with permitted data
    else Anything else
        B-->>C: Denied or temporary unavailable, no data
    end
```

**Service B không được coi việc request đã qua edge là permission trên resource.** Điều này đặc biệt quan trọng với internal API, worker, webhook và các đường bypass gateway.

## 10. Chính sách “chỉ PERMIT tường minh” khi PDP chuyển vùng

Một số policy engines có bốn trạng thái nội bộ:

| Kết quả | Ý nghĩa | Quyết định tại PEP |
| --- | --- | --- |
| `PERMIT` | Rule phù hợp và điều kiện bắt buộc đã được chứng minh | Có thể thực thi đúng scope |
| `DENY` | Có rule cấm hoặc policy từ chối | Không thực thi |
| `NOT_APPLICABLE` | Không có policy phù hợp | Không thực thi |
| `INDETERMINATE` | Thiếu thuộc tính, lỗi PDP/cache hoặc policy không thể đánh giá | Không thực thi |

Khi failover:

- **Không có kết nối tới PDP chính:** thử PDP dự phòng **được xác minh** theo chính sách failover; nếu không có quyết định hợp lệ thì không thực thi.
- **PDP dự phòng trả ALLOW cũ:** chỉ được dùng nếu thỏa freshness/revoke/version contract; không đơn giản tin vì trả chữ `PERMIT`.
- **Policy code/config không đồng bộ:** không chọn phiên bản ít hạn chế hơn bằng `OR`.
- **Resource metadata thiếu hoặc phiên bản lạc hậu:** không suy mặc định owner/tenant từ header.
- **Deny rule bị lỗi parse:** không bỏ qua deny và dùng allow rule chung.

### Lỗi logic thường gặp: “any regional allow”

```ts
// CỐ TÌNH KHÔNG AN TOÀN.
// Một vùng có policy lỗi/stale vẫn có thể mở quyền.
const allow = decisionsFromRegions.some(d => d.kind === "PERMIT");
if (allow) executeSensitiveMutation();
```

Chính sách kết hợp nhiều nguồn phải có authority, version, freshness và conflict behavior rõ. Một `PERMIT` cũ không được thắng `DENY`/revoke mới chỉ vì nó dễ lấy hơn.

## 11. Cùng token, hai vùng phải xác thực giống nhau

Một access token có thể chứa:

- `iss`: issuer đã tin cậy.
- `aud`: audience dành cho dịch vụ cụ thể.
- `exp` và `nbf`: giới hạn thời gian.
- `sub`: chủ thể.
- `scope`/roles: thông tin claim cần được hiểu theo policy.
- `kid`: key ID để chọn khóa xác minh chữ ký.

### Không “tắt xác minh chữ ký để DR chạy”

```ts
// CỐ TÌNH KHÔNG AN TOÀN.
jwt.verify(token, publicKey, {
  ignoreExpiration: true,
  // Hoặc cấu hình không thực sự verify signature/audience
});
```

Một token hết hạn hoặc sai audience **không được hợp lệ chỉ vì IdP/JWKS endpoint đang lỗi**.

### JWT không tự chứng minh mọi quyền

Ngay cả token có chữ ký hợp lệ và claim `role=admin`:

- Role có thể chỉ áp dụng cho tenant A.
- User có thể bị revoke role sau lúc token phát hành.
- Document có thể chuyển tenant hoặc bị phân loại nhạy cảm hơn.
- Action `document.export_raw` có thể cần grant riêng.
- Token có thể hợp lệ với service X nhưng không dành cho service Y.

**Failover không được nâng token authentication thành quyền nghiệp vụ toàn cục**.

### Quy tắc token validation giữa các vùng

1. Cùng issuer/audience/algorithm allowlist chính sách.
2. Cùng trust anchor phù hợp và key rotation discipline.
3. Clock skew có giới hạn; đồng hồ được đồng bộ và giám sát.
4. Không cho vùng B chấp nhận unsigned, expired, wrong-audience hoặc foreign-issuer token.
5. Workload token có audience/scope cho service đích, không dùng chung admin token cho mọi service.
6. Hệ thống revoke/epoch/online validation phải có behavior khi source không khả dụng.

**Clock skew tolerance không phải cơ chế kéo dài token vô hạn.**

## 12. JWKS, signing keys và rotation khi failover

Một vùng dự phòng có thể không lấy được key mới sau rotation, khiến tất cả token hợp lệ bị từ chối. Cách xử lý nguy hiểm là đặt `verifySignature=false`.

### Thiết kế đúng

- Quản lý trust anchor, issuer, audience và key metadata bằng deployment/config được bảo vệ.
- JWKS cache có TTL và rotation overlap đã định; không trộn key của issuer khác.
- Khi key mới chưa có, có thể thử fetch từ endpoint/mirror hợp lệ đã cấu hình.
- Nếu chưa thể xác minh token, **không cho phép token chỉ vì nhìn thấy claim**.
- Key cũ bị thu hồi do compromise cần chính sách không tiếp tục tin vào cache đã hết authority.
- Bộ kiểm thời gian và certificate trust phải hoạt động ở vùng dự phòng.
- Kiểm thử rotation trong lúc A mất kết nối và B được promote.

### Hai nguy cơ đối lập

**Availability risk:** B chưa có khóa xác minh token mới nên từ chối user hợp lệ.

**Security risk:** B chấp nhận khóa/token đã bị thu hồi vì chỉ có snapshot cũ.

Thiết kế an toàn cần **cửa sổ rotation/revocation rõ, sự kiện bảo mật có ưu tiên và thử nghiệm failover**, không có giải pháp “tin mọi khóa đến khi mạng phục hồi”.

## 13. Stale ALLOW cache nguy hiểm hơn cache miss

Nhiều service cache quyết định PERMIT để giảm latency. Nhưng cache `ALLOW` có thể không còn đúng sau:

- User bị thu hồi quyền.
- Token/session bị vô hiệu.
- Resource chuyển tenant.
- ACL thay đổi.
- Legal hold hoặc classification tăng mức.
- Policy rule bị sửa.
- Delegation/grant hết hạn.

### Anti-pattern

```ts
// CỐ TÌNH KHÔNG AN TOÀN.
// Cache key thiếu action, tenant, resource, policy version.
const cached = await cache.get(actor.userId);
if (cached === "ALLOW") return true;

try {
  return await pdp.evaluate(request);
} catch {
  return cached === "ALLOW";
}
```

Một quyết định `document.read` trên D1 có thể bị dùng cho `document.delete` trên D2, hoặc cache ALLOW cũ được tái sử dụng khi PDP lỗi.

### Một decision cache có scope

```text
Cache key inputs (minh họa):
  principalId + tenantId + action + resourceId
  + resourceVersion + grantVersion + policyVersion
  + contextClass

Cache entry:
  explicit decision
  issuedAt + expiresAt
  policy/source epoch
  authority/freshness evidence
```

Không phải mọi hệ thống phải lưu tất cả các thành phần theo cách này; điều bắt buộc là **quyết định không được “trôi” sang principal/action/resource khác**. Đặc biệt, TTL không tự giải quyết **revocation ngay lập tức**.

### Ba chiến lược với cache sau failover

1. **Drop/ignore cache khi policy epoch không được chứng minh:** an toàn nhưng có thể tăng latency hoặc giảm availability.
2. **Dùng cache có signed/verified bounded lease:** chỉ trong phạm vi và thời hạn mà policy cho phép, với rủi ro revoke được chấp nhận rõ.
3. **Tái xác minh qua authority đủ mới:** cần dịch vụ chính sách có tính sẵn sàng và consistency tương xứng.

Không có chiến lược “dùng mọi cache ALLOW cho đến khi hệ thống ổn” an toàn cho mọi permission.

## 14. Revocation: sự kiện quan trọng trong DR

**Grant** thường làm tăng quyền; **revoke** làm giảm quyền. Nếu hai vùng có bất đồng bộ, một grant mới đến chậm có thể gây **false deny**. Một revoke đến chậm có thể gây **false allow**.

### Dòng thời gian

```text
t0: User U có read quyền trên D1.
t1: Security admin thu hồi quyền của U tại region A.
t2: A commit revoke, ack thành công.
t3: Region B chưa nhận revoke.
t4: A gặp sự cố.
t5: B được promote, phục vụ từ policy state cũ.
t6: U đọc D1 tại B thành công nếu hệ thống không có freshness gate.
```

Điểm thiết kế trọng yếu là **revoke đã được xác nhận ở t2**, nhưng B lại không biết. Nếu sản phẩm yêu cầu một revoke có hiệu lực ngay sau khi admin được báo thành công, cơ chế nhân bản bất đồng bộ không có fence/freshness **không đáp ứng được** yêu cầu đó.

### Các phương án theo yêu cầu

- **Strongly coordinated revoke / authority quorum:** chỉ xác nhận revoke khi những thành phần cần thiết đã ghi nhận hoặc không còn được phép phục vụ từ state cũ. Cần cân nhắc availability khi mất quorum.
- **Monotonic authorization epoch/fence:** các vùng cần chứng minh version/epoch mới nhất đủ tin cậy trước khi PERMIT; bản sao dưới mức yêu cầu không được phục vụ.
- **Short-lived bounded grants:** giới hạn khoảng thời gian stale ALLOW, kèm rủi ro đã được phê duyệt; không phù hợp mọi action rủi ro cao.
- **Per-region blocklist có propagation SLA:** hữu ích nhưng phải chứng minh behavior khi propagation bị đứt.
- **Fail-closed cho action nhạy cảm:** không dùng state không chứng minh được độ mới.

**Không có phép màu tránh toàn bộ đánh đổi consistency–availability khi mất liên lạc giữa các vùng.** Với chính sách đòi revoke tức thời, một số thao tác phải bị chặn thay vì chấp nhận rủi ro quyền cũ.

## 15. Policy epoch và proof of freshness

Một kỹ thuật thiết kế là gắn **version/epoch** cho policy và trạng thái authorization quan trọng.

```text
Policy bundle:
  policyVersion=42
  signedBy=trustedPolicyPublisher
  validUntil=...
  requiredGrantEpoch>=119

Region A:
  policyVersion=42
  grantEpoch=120

Region B:
  policyVersion=42
  grantEpoch=116

Promotion gate for sensitive operations:
  B cannot assert freshness ≥119
  => do not enable sensitive PERMIT on B
```

### Giới hạn quan trọng

Một biến local `grantEpoch=120` **không tự chứng minh đó là version toàn cục mới nhất**. Nếu B bị cắt mạng, nó không thể biết có revoke 121 mới xảy ra ở A hay không, trừ khi có authority/quorum/lease/fence với semantics rõ.

Một cơ chế freshness hợp lệ cần:

- Nguồn tạo version đáng tin.
- Quy tắc xác nhận write và phân phối.
- Khả năng phát hiện replica lạc hậu.
- Bằng chứng đến từ authority có thể xác minh, không từ request client.
- Thời gian/lease hoặc quorum semantics nếu phụ thuộc vào chúng.
- Hành vi khi không chứng minh được độ mới.
- Kiểm thử crash và split brain.

### Có thể cache DENY không?

Cache DENY thường gây **false deny** khi grant mới chưa đến. Điều này ảnh hưởng availability/usability, nhưng ít nguy hiểm hơn một stale ALLOW cho action nhạy cảm. Tuy nhiên cần giới hạn TTL và cơ chế khắc phục để user hợp lệ không bị từ chối kéo dài vô hạn.

## 16. Cân bằng consistency và availability có phân loại rủi ro

Một hệ thống có thể không cần cùng mức nhất quán cho mọi chức năng.

| Workload | Policy đề xuất theo threat model | Khi không xác minh được |
| --- | --- | --- |
| Nội dung public đã công bố rõ | Được phép theo public resource policy còn hợp lệ | Có thể trả public static content đã duyệt |
| Đọc hồ sơ nội bộ | Cần identity, tenant, ACL và freshness phù hợp | Không trả nội dung private |
| Xuất toàn bộ dữ liệu tenant | High-impact, quyền/approval có thể thay đổi | Chặn/hoãn cho tới khi có PERMIT hợp lệ |
| Hoàn tiền hoặc cấp role admin | High-impact mutation + SoD | Không thực hiện |
| Tra trạng thái job | Cần quyền xem job và projection phù hợp | Không trả metadata ngoài quyền |
| Ghi audit sự kiện bảo mật | Có thể yêu cầu durable sink | Theo policy, chặn action nếu không thể đáp ứng bất biến bắt buộc |
| Đọc thông tin public cached | Ít phụ thuộc quyền user | Chỉ nếu cache thực sự là nội dung public và không rò tenant |
| Chạy system-owned health probe | Đường kỹ thuật có scope | Không được dùng để đọc dữ liệu private |

**Nội dung public là một allow rule tường minh, không phải fallback mặc định**. Tránh chuyển endpoint private sang public chỉ vì vùng B thiếu PDP.

### Các mức “degraded mode”

- **Degraded read-only:** chỉ áp cho những phép đọc đã có policy đáng tin và không làm lộ dữ liệu.
- **Async acceptance disabled:** ngừng nhận job mới nhưng vẫn cho xem trạng thái job được phép nếu có authority.
- **Sensitive actions suspended:** tạm dừng refund, role change, data export cho đến khi freshness đạt yêu cầu.
- **Public static mode:** chỉ trả những resource được công bố công khai rõ.
- **Full stop for protected operations:** không cấp PERMIT nếu không có state/identity/trust anchor đủ tin cậy.

Không được gọi một chế độ “read-only” là an toàn nếu nó đọc data private bằng cache của tenant khác.

## 17. Quy trình failover phải có security readiness gate

Một health check trả `200 OK` chỉ chứng minh process đang chạy, không chứng minh nó có thể **đánh giá quyền đúng**.

### Tách hai khái niệm

**Liveness:** process còn sống hay cần restart.

**Readiness for protected traffic:** có đủ điều kiện để phục vụ request cần authorization với đúng policy/version/identity/resource state.

### Những điều kiện nên xem xét trước promotion

- PDP/PEP hoạt động và có đúng bản policy được phê duyệt.
- Trạng thái membership/ACL/deny/revoke đáp ứng freshness contract.
- Token issuer/JWKS/CA roots và KMS/secret của vùng dự phòng hợp lệ.
- Database role, RLS, storage/IAM/queue ACL ở trạng thái expected.
- Routing chặn đường endpoint cũ thiếu middleware.
- Job consumers đang ở chế độ phù hợp: chờ, recheck hoặc có scoped grant.
- Không có split brain writer chưa được fenced.
- Audit/log pipeline và chính sách lưu bằng chứng cho action nhạy cảm đã đáp ứng.
- Probe kiểm thử negative access (không chỉ positive smoke test).

### Lưu ý vận hành

Security readiness không nhất thiết là một boolean toàn hệ thống: một vùng có thể đủ điều kiện phục vụ public catalog nhưng chưa đủ điều kiện chạy refund. Có thể công bố **readiness theo capability/workload class**, với routing/PEP phân biệt, thay vì đơn giản bật tất cả endpoint khi pod Ready.

## 18. Routing dự phòng không được tạo đường vòng qua PEP

Một lỗi hay gặp: gateway chính có middleware kiểm quyền, nhưng regional endpoint `https://region-b.internal.example` lại được truy cập trực tiếp từ mạng nội bộ hoặc public internet mà không qua cùng chính sách.

### Những đường cần kiểm

- Global load balancer → Region A và B.
- Regional load balancer → API service.
- Internal ingress → service.
- gRPC và WebSocket không qua middleware REST.
- GraphQL resolver, batch endpoint, version API cũ.
- Direct object storage access, CDN origin bypass.
- Internal admin/debug port và health probe có dữ liệu.
- Job consumer/service-to-service endpoint.

**Routing không phải authorization.** Ngay cả khi gateway đã xác thực token, downstream có thể cần kiểm quyền trên resource/tenant/field.

### Anti-pattern: “chỉ tin header từ gateway”

```ts
// CỐ TÌNH SAI nếu endpoint region B có thể được gọi trực tiếp.
if (req.headers["x-authenticated-user"]) {
  return readAnyDocument(req.params.id);
}
```

Header có thể bị attacker tự khai, hoặc bị proxy trung gian giữ lại sai cách. Cần xác minh provenance bằng channel identity/mTLS/proxy trust config, và **vẫn đánh giá object-level authorization**.

### Phương án thiết kế

1. Chặn truy cập trực tiếp đến workload không cần public.
2. Dùng workload identity có audience cho hop đích và kết nối an toàn.
3. Thiết lập PEP ở service/use-case nơi effect xảy ra.
4. Các gateway/region aliases phải dùng cùng tập policy semantics.
5. Route mới mặc định không được phục vụ trước khi có policy.
6. Kiểm tra lỗi `404/403` không lộ sự tồn tại/resource metadata tenant khác.
7. Kiểm thử thực tế bằng request trực tiếp đến vùng B, không chỉ qua global DNS.

**Security readiness gate phải được áp vào đường lưu lượng thực.** Một cảnh báo “region B chưa sẵn sàng” trong dashboard nhưng load balancer vẫn route user private vào B không phải kiểm soát đủ.

## 19. Database failover: role và RLS là một phần của recovery

Một vùng dự phòng có thể dùng DB replica được promote. Nếu ứng dụng ở B kết nối bằng tài khoản `superuser` để khắc phục lỗi migration hoặc replication, các lớp hạn chế dữ liệu từng tồn tại ở A có thể biến mất.

### Bất biến cần bảo vệ

- App runtime không dùng DB role có quyền vượt nhiệm vụ.
- Tenant/resource scope vẫn được áp tại application và, khi có, database.
- RLS policies và grants nằm trong quy trình schema/config restore được xác minh.
- Connection pool không giữ tenant context từ request cũ.
- Trigger/functions/view với quyền đặc biệt không mở thêm đường bypass.
- DR migration không tạo `GRANT ALL` vĩnh viễn cho workload.
- Việc promote DB không đồng nghĩa source of truth cho **authorization** đã đủ mới.

### Ví dụ PostgreSQL RLS

```sql
-- Minh họa ở mức kiến trúc, không dùng nguyên văn như migration production.
CREATE TABLE tenant_documents (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL,
  classification text NOT NULL,
  body text NOT NULL
);

ALTER TABLE tenant_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenant_documents FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_scoped_read
  ON tenant_documents
  FOR SELECT
  TO app_document_reader
  USING (
    tenant_id = nullif(
      current_setting('app.tenant_id', true), ''
    )::uuid
  );
```

### Điều kiện để ví dụ có nghĩa

- `app_document_reader` phải được grant quyền cần thiết và chịu RLS.
- Superuser và role có `BYPASSRLS` có thể bỏ qua RLS; `FORCE ROW LEVEL SECURITY` không ngăn được chúng.
- `app.tenant_id` là session setting; server phải đặt từ membership/identity đã xác minh. Nó **không phải ranh giới bảo vệ chống chính process đã bị chiếm** nếu process có thể tùy ý chọn giá trị.
- `SET LOCAL` trong transaction và connection pool semantics phải được kiểm thử.
- RLS theo tenant không thay policy action/ACL/classification hoặc field-level projection.
- Trong recovery, cần kiểm **effective roles, policy activation và session context**, không chỉ chạy `SELECT 1`.

### Ví dụ pool context

```sql
BEGIN;
SET LOCAL app.tenant_id = '11111111-1111-4111-8111-111111111111';
SELECT id, classification
FROM tenant_documents
WHERE id = $1;
COMMIT;
```

Đây là ví dụ cho vòng đời connection; tenant ID phải được server lấy từ principal và quyền đã xác minh. Khi pool được khởi tạo mới ở vùng B, không dựa vào default tenant toàn cục hoặc fallback `NULL -> all tenants`.

## 20. Giữ dữ liệu nghiệp vụ và ACL nhất quán

Một resource có thể đổi owner, tenant hoặc classification **cùng lúc** thay đổi ACL. Nếu replication tách hai stream, B có thể thấy object ở trạng thái mới nhưng ACL ở trạng thái cũ.

### Trường hợp chuyển tài liệu giữa project

```text
t0:
  D1 thuộc project P1.
  U có quyền xem P1.

t1:
  D1 chuyển sang project P2.
  U không có quyền P2.
  ACL/relationship được cập nhật tương ứng.

B nhận:
  metadata D1 đã thuộc P2,
  nhưng ACL P1 cũ vẫn tồn tại trong cache.

Nếu PDP suy quyền bằng stale ACL:
  U có thể tiếp tục xem D1.
```

### Chiến lược kiến trúc

- **Cùng source of truth/transaction** cho mutation resource và quan hệ quyền nếu khả thi.
- Khi không thể atomic cross-service, xác định **versioned state**, dependency, expected versions và trạng thái trung gian.
- Gắn resource/ACL version vào quyết định PERMIT và kiểm tra lúc sử dụng nếu operation nhạy cảm.
- Dùng outbox/CDC để truyền sự kiện có ID/version và đối soát lag.
- Khi data/ACL versions không tương thích, **không phát PERMIT theo giả định thuận lợi**.
- Với thay đổi tenant/classification quan trọng, có thể đặt trạng thái `MOVING`/`RESTRICTED_PENDING` khiến dữ liệu không được expose trong lúc chuyển.

### Mẫu tư duy “authorization snapshot”

```text
AuthorizationSnapshot:
  resourceId=D1
  tenantId=T2
  owner=U2
  classification=RESTRICTED
  resourceVersion=47
  grantEpoch=120
  policyVersion=42

Permission decision:
  chỉ dùng nếu những version đó đủ thẩm quyền
  đối với action cụ thể và chưa hết hiệu lực.
```

Đừng cho client tự khai các phiên bản đó rồi dùng để vượt policy. Các version phải từ nguồn đáng tin hoặc bằng chứng có thể kiểm tra.

## 21. Split brain: hai vùng cùng nghĩ mình là primary

Một tình huống khó: A không chết hẳn mà chỉ mất liên lạc với B và control plane. Nếu cả A và B cùng cho rằng mình được phép nhận writes, chúng có thể **cấp và thu hồi quyền cạnh tranh**.

```text
A: Admin revoke U trên D1 -> grantEpoch=121
B: Vẫn có grantEpoch=120, phục vụ U đọc D1
A và B đều quảng cáo "ready"
```

### Fencing thay vì chỉ health check

Cần cơ chế ngăn một primary cũ tiếp tục thực hiện writes nhạy cảm sau khi quyền điều khiển đã chuyển:

- Lease/term/epoch từ authority phù hợp.
- Quorum hoặc consensus semantics cho những writes cần linearizability.
- Fencing token do bên nhận write kiểm tra.
- Cấu hình routing chỉ cho một writer được xem là active theo contract.
- Quy trình hạ nguồn dữ liệu cũ về read-only/unready khi mất authority.
- Bảo vệ writer phía database, queue và policy store, không chỉ load balancer.

### Fencing token minh họa

```sql
-- Một write chỉ hợp lệ nếu caller mang đúng fencing epoch
-- đã được authority commit ở cùng miền quản lý.
UPDATE controlled_resources
SET state = $3,
    version = version + 1
WHERE id = $1
  AND current_fence_epoch = $2
  AND version = $4
RETURNING id, version;
```

Ví dụ trên **chỉ an toàn nếu target kiểm epoch do authority có thẩm quyền cung cấp**. Không để region A/B tự tăng local epoch và nhận mình là leader; hai số `122` khác nhau từ hai vùng không tự giải quyết split brain.

### Đặc biệt nguy hiểm với authorization writes

Role grant, revoke, tenant membership, service account IAM và policy publication phải có semantics mạnh. Một quy trình hòa giải xung đột theo kiểu **last writer wins** có thể khôi phục một grant đã bị revoke nếu timestamp hoặc thứ tự replication không phản ánh thứ tự quyền được xác nhận.

## 22. Worker failover: workload identity khác quyền người dùng

Một worker xuất dữ liệu chạy lại ở B bằng credential `reports-worker`. Workload identity xác nhận **service đang chạy**, nhưng không tự chứng minh **user đã yêu cầu export và còn quyền trên từng resource**.

### Phân biệt hai câu hỏi

1. Worker B có quyền gọi capability `export.execute` và đọc những nguồn cần thiết không?
2. Job J được tạo bởi caller nào, tenant nào, action gì và có grant/approval hợp lệ không?

Một worker có IAM `storage.read` là quyền kỹ thuật, không thay **business authorization**.

### Mẫu job được tin cậy

```json
{
  "jobId": "exp_481",
  "operationType": "TENANT_REPORT_EXPORT",
  "tenantRef": "tenant_A",
  "requestedBy": "user_U",
  "resourceRef": "report_R1",
  "authorizationMode": "RECHECK_AT_EXECUTION",
  "operationVersion": 3,
  "expiresAt": "2026-12-03T12:00:00Z",
  "state": "PENDING"
}
```

Bản ghi phải do **use case đã được xác minh** tạo trong trusted job store. Queue message có thể chỉ mang `jobId` và metadata integrity; **không tin `allowed=true` do producer/client tự gửi**.

### Worker B khi nhận job

```text
verify workload identity and authorized queue
  -> load trusted job by jobId
  -> verify tenant, action, resource, expiry, state
  -> obtain current authorization or scoped durable grant
  -> check region security readiness and resource consistency
  -> atomic claim with lease/fencing where required
  -> execute only authorized projection/side effects
  -> persist result and audit before safe ack
```

**Không dùng `requestedBy ?? SYSTEM_ADMIN` khi job thiếu chủ thể**. System-owned job cần loại operation riêng với capability và audit được định nghĩa rõ.

## 23. Quyền thay đổi trong thời gian chờ job

Failover thường kéo dài queue backlog. Một job được tạo lúc `t0` có thể được xử lý ở B lúc `t1` sau khi quyền đã bị thu hồi.

### Hai mô hình hợp lệ

**Recheck at execution:** Worker đánh giá quyền hiện tại khi sắp tạo effect. Nếu user mất quyền, job bị chặn, hủy hoặc chuyển trạng thái phù hợp.

**Durable scoped grant:** Operation có capability được cấp có thẩm quyền ở thời điểm tạo, scope/TTL/revoke và các điều kiện thực thi được định nghĩa. Worker xác minh capability thay vì suy từ token user cũ.

### Không có mô hình đúng cho mọi nghiệp vụ

- Một export chứa dữ liệu nhạy cảm có thể phải **recheck** trước khi đọc hoặc phát URL tải.
- Một thanh toán đã được phê duyệt và cam kết trước outage có thể cần **duy trì durable authorization theo workflow** để tránh trạng thái nửa vời; nhưng grant phải giới hạn amount, recipient, merchant, operation và thời hạn.
- Một job cấp role admin có rủi ro cao; replay sau revoke không được tái cấp quyền.
- Một tác vụ system maintenance có thể có authority riêng và không cần user token, nhưng vẫn phải hạn chế workload capabilities.

### Thời hạn của quyền xem kết quả

Một user được phép tạo job ở t0 **không tự được phép xem file kết quả mãi mãi**. Status/download endpoints phải xác thực và phân quyền theo actor hiện tại, resource/tenant và policy download; signed URL cần TTL và scope.

## 24. Queue replay, DLQ và outbox khi đổi vùng

Một broker có thể giao lại message sau khi failover consumer. Trong một số quy trình, outbox publisher cũng có thể publish event hai lần nếu crash sau publish nhưng trước mark.

### Các đường rủi ro

| Đường | Failure mode | Kiểm soát |
| --- | --- | --- |
| API → outbox | DB commit nhưng service crash trước response | Durable operation ID/idempotency key |
| Outbox → broker | Publish xong nhưng chưa mark published | Consumer idempotency/inbox |
| Broker → worker | Worker tạo effect rồi mất ack | Provider idempotency/reconciliation |
| DLQ replay | Job cũ sau revoke/expiry | Recheck/grant validity, audit |
| Region A → B worker | Hai worker cùng claim một job | Atomic claim, lease/fence, unique business operation |
| Webhook → regional handler | Duplicate hoặc sai thứ tự | Signature, event ID, state machine |
| Restore → queue replay | Job đã hoàn thành được xử lý lại | Durable completion/tombstone/invariant |

### Ví dụ nguy hiểm

```ts
// CỐ TÌNH KHÔNG AN TOÀN.
async function runExport(message: any) {
  if (message.allowed !== false) {
    await exportAllTenantData(message.tenantId);
  }
}
```

Nếu `allowed` vắng mặt, biểu thức có thể true. Nếu `tenantId` do message không tin cậy khai, worker có thể xuất dữ liệu tenant khác.

### Kết hợp integrity và authorization

- Idempotency key phải có scope **tenant + operation + resource/intent**.
- Worker xác minh nguồn message/trusted job, không chỉ idempotency key.
- Side effect dưới quyền grant đã được cấp hợp lệ.
- Message đã được xử lý theo operation ID không được xử lý tiếp chỉ vì chuyển vùng.
- Khi outcome không rõ, trạng thái `UNKNOWN`/`RECONCILING` tốt hơn tạo operation mới.
- Ack policy phải phù hợp với commit của state và external effect.

**Không có idempotency nào thay được authorization.** Nó ngăn effect trùng, nhưng có thể ngăn effect trùng **trái quyền** hoặc lặp một effect **sai quyền** nếu permission không được kiểm tra.

## 25. Backup/restore: quyền cũ có thể “sống lại”

Khi restore snapshot từ vài giờ trước, dữ liệu người dùng và quyền truy cập có thể bị đưa lùi về trước các thay đổi:

```text
10:00 — Backup: U có role admin.
11:00 — Security revoke role admin của U.
12:00 — Database corruption.
12:30 — Restore backup 10:00 để khôi phục.
12:31 — Nếu chưa reapply revoke, U lại là admin.
```

### Quy trình restore cần phần security riêng

1. Tạm giữ protected traffic hoặc giới hạn capability trong lúc khôi phục.
2. Restore dữ liệu nghiệp vụ và authorization theo nguồn có thẩm quyền.
3. Xác định khoảng thay đổi đã mất theo RPO.
4. Reapply/reconcile revoke, disable, deny rule và policy updates từ nguồn sự kiện/trust anchor đủ tin cậy.
5. Kiểm tra grant/role/ACL/tenant boundaries sau restore.
6. Chứng minh current effective permissions trước khi mở đường nhạy cảm.
7. Review service accounts, secrets, keys và kết nối với môi trường ngoài.
8. Đảm bảo không restore operation/job đã hoàn thành thành một lệnh được phép thực hiện lần nữa.
9. Ghi audit nguồn backup, operator, timestamp, version và validation.
10. Mở traffic theo capability sau security readiness gate.

### Thực tế có một giới hạn cứng

Nếu **cả primary authority và mọi bản ghi thay đổi revoke sau backup đều mất**, hệ thống không thể tự biết những quyền nào đã bị thu hồi. Không được tuyên bố “mọi quyền đã an toàn” chỉ vì restore thành công. Cần **suspension/quarantine sensitive actions, manual verification hoặc khôi phục authority từ nguồn đáng tin khác**, tùy threat model.

### Restore không chỉ liên quan role

- Số lần sử dụng của one-time token.
- API key bị revoke.
- Hạn dùng của capability.
- Lệnh legal hold.
- Policy phân loại tài liệu.
- Permission thay đổi theo tenant membership.
- Ledger operation/job đã hoàn thành.
- Grant cấp quyền khẩn cấp có TTL.

Khôi phục dữ liệu cũ có thể gây **privilege resurrection** và cả replay effect nếu thiếu reconciliation.

## 26. Object storage/CDN: failover không được làm file private thành public

Khi chuyển sang bucket dự phòng, một cấu hình sai có thể:

- Cho public read vì bucket không có policy tương đương.
- Phát signed URL quá dài hoặc cho object khác.
- Bỏ ràng buộc tenant/prefix.
- Để application truy cập bằng credential rộng và bỏ object authz.
- Trả raw object từ CDN cache khi user vừa bị revoke.
- Chuyển từ encryption bắt buộc sang default không tương đương.

### Contract tải file

```text
GET /documents/D1/download

1. Authenticate principal.
2. Load D1 metadata/tenant/classification từ source phù hợp.
3. Check action document.download on D1.
4. Confirm security freshness/region readiness.
5. Fetch private object or create scoped short-lived download capability.
6. Log operation metadata, not raw content/token.
```

**Đổi bucket endpoint không được đổi bước 1–5.** Nếu B không có KMS key hoặc policy đọc file, trả lỗi tạm thời phù hợp; không tạo bucket public làm fallback.

### Signed URL là một capability

Signed URL có thể cho người sở hữu link truy cập mà không cần login theo từng request tại object store. Vì vậy:

- Chỉ phát khi có PERMIT đúng action/resource.
- Giới hạn object/method/TTL và audience/constraint nếu provider hỗ trợ.
- Giới hạn log/copy URL và quyền đọc CDN cache.
- Hiểu rõ cơ chế revoke thực tế (không phải provider nào cũng hủy tức thời URL đã cấp).
- Không replay URL đã hết hạn từ idempotency cache sau failover.
- Với tài liệu rủi ro cao, cân nhắc proxy kiểm quyền trực tiếp hoặc capability rất ngắn theo policy.

## 27. IAM, workload credentials và KMS ở vùng dự phòng

Một DR deployment có thể chạy bằng role "temporary-admin" vì automation không cấu hình đủ quyền. Đây là một dạng **privilege escalation qua recovery path**.

### IAM policy cần được review đối xứng

| Đường | Vùng chính | Vùng DR cần chứng minh |
| --- | --- | --- |
| API user plane | Chỉ gọi PDP/DB/data đúng scope | Không có admin/wildcard do DR |
| Reporting worker | Chỉ đọc nguồn report đúng tenant/job | Không có `read all buckets` mặc định |
| Payment worker | Chỉ gọi provider account/operation đã cấp | Không chuyển sang merchant admin chung |
| Audit pipeline | Append/retention theo nhiệm vụ | Không bỏ audit vì sink mất |
| Secret access | Chỉ secret cần, có audit | Key replica/trust material tương đương |
| KMS decrypt | Hạn chế theo key/workload | Không tắt decrypt/audit validation |
| Control-plane operator | Quyền promote/fence có phê duyệt | Không cho data-plane actor tự promote/disable policy |

### Kiểm tra effective permissions

Không đủ để so sánh tên IAM role hoặc manifest:

- Role có quyền hiệu lực rộng hơn vì policy inheritance không?
- IAM conditions có dựa trên region/IP khiến DR lỗi?
- Một wildcard permission có được thêm “tạm thời” không?
- B có secret phiên bản cũ đã bị revoke không?
- KMS key replica có đúng trust boundary và quyền cần thiết không?
- DR service account có thể gọi API privileged mà A không thể gọi không?

**Mục tiêu DR là khôi phục chức năng trong phạm vi quyền được phê duyệt**, không phải tạo một con đường superuser luôn bật.

## 28. Break-glass là workflow bảo mật, không phải catch block

Trong sự cố, đôi khi người vận hành cần quyền đặc biệt để khôi phục. **Break-glass** chỉ phù hợp khi được thiết kế tường minh:

1. Identity và MFA mạnh theo chính sách.
2. Mục đích, incident ID và hành động cụ thể.
3. Phạm vi resource/region/action.
4. Approval hoặc cơ chế giám sát độc lập theo mức rủi ro.
5. TTL ngắn và revoke rõ ràng.
6. Audit và cảnh báo chống sửa/xóa.
7. Hậu kiểm hiệu lực và kết thúc quyền.

### Anti-pattern

```ts
// CỐ TÌNH SAI: sự cố tự kích hoạt admin mode.
try {
  return await pdp.requirePermission(actor, action, resource);
} catch {
  return executeAsSystemAdmin(action, resource);
}
```

Đây **không phải break-glass có kiểm soát** mà là đường leo thang quyền khi dependency lỗi. Attacker có thể tìm cách làm dependency lỗi để kích hoạt đường này.

### Tách quyền vận hành khỏi quyền dữ liệu người dùng

Người có quyền **promote region B** không tự cần quyền **đọc mọi hồ sơ khách hàng**. Quyền control plane và data plane phải tách, ngay cả khi cùng một người vận hành có thể xin capability đặc biệt theo quy trình.

## 29. Session affinity không được quyết định authorization

Một số hệ thống dùng session state lưu trong RAM tại vùng A; khi chuyển sang B, session không còn. Để giữ người dùng đăng nhập, đội phát triển có thể **chấp nhận một user header, token chưa verify hoặc default role**.

### Hướng thiết kế

- Dùng session/authentication architecture có tính sẵn sàng tương xứng.
- Nếu dùng shared session store, bảo vệ integrity, TTL, revoke và replication.
- Nếu dùng JWT, verify issuer/audience/signature/exp và kiểm revoke theo contract.
- Khi session không có ở B, yêu cầu xác thực lại hoặc trả lỗi phù hợp.
- Không tự sinh principal `anonymous_admin` hoặc `tenant_default`.
- Session replay/cross-region failover không cho phép dùng role của phiên cũ sau revoke.
- Đảm bảo CSRF/session binding, cookie scope và SameSite/Secure phù hợp môi trường.

### “Stateless JWT” không loại bài toán revoke

JWT mang một số claims nhưng user có thể bị khóa hoặc quyền bị thu hồi. Nếu authorization dựa hoàn toàn vào role claim tới khi `exp`, **cửa sổ stale privilege phải được nhận diện và chấp nhận rõ**, không tuyên bố revoke tức thời trong toàn hệ thống.

## 30. Configuration drift: mã giống nhau chưa chắc policy giống nhau

Một môi trường DR ít dùng dễ quên cập nhật:

- Middleware mới cho endpoint `/exports/raw`.
- Rule `tenantId` bắt buộc.
- Deny override cho tài liệu `RESTRICTED`.
- Phạm vi audience JWT.
- Service IAM role.
- DB RLS policy hoặc migration.
- KMS alias và key rotation.
- Secret version.
- Queue consumer policy.
- Feature flag ảnh hưởng authorization.

### Kiểm tra thiết kế và triển khai

- Dùng deployment/configuration as code được review.
- Version và ký/xác minh policy bundles khi phù hợp.
- CI kiểm route/operation đều khai báo policy.
- Kiểm effective IAM/DB grants thực tế ở cả A và B.
- Chạy **negative authorization smoke tests** định kỳ tại B, không chỉ kiểm liveness.
- Không deploy B với bản policy thấp hơn mức minRequiredVersion.
- Thu hồi `skipAuth`/`disableRls` flags; bảo vệ privileged flags bằng workflow riêng.
- Khi drift không thể đánh giá, vùng phải **unready cho capability bị ảnh hưởng**.

### Đồng bộ feature flag phải có ranh giới

Nếu một flag `enforceAuthorization=false` tồn tại để debug, failover có thể vô tình bật nó ở B. Tốt nhất là **không để đường production phụ thuộc một flag dễ tắt security enforcement**. Với flag cần thiết, phải có scope, authority và test không thể tạo ALLOW không hợp lệ.

## 31. Audit continuity là một phần của recovery

Nếu ứng dụng có audit bắt buộc cho cấp quyền và hành động nhạy cảm, failover không được khiến audit biến mất.

### Audit nên thể hiện

- Ai chuyển traffic, thời điểm, nguồn quyết định, incident ID.
- Vùng phục vụ request/region ID.
- Principal/workload đã xác minh.
- Action/resource/tenant đã hạn chế dữ liệu.
- Quyết định `PERMIT/DENY/NOT_APPLICABLE/INDETERMINATE` và policy version.
- Source state/grant epoch/freshness status khi phù hợp.
- Operation/job ID, kết quả và side effect xác minh.
- Break-glass grant/revoke và mọi override được phê duyệt.
- Thời gian PDP lỗi/cache bypass/migration.

### Khi audit sink lỗi

- Với những thao tác buộc phải có audit trước/đồng thời với commit, có thể cần **durable outbox** hoặc chặn mutation cho tới khi invariant đáp ứng.
- Với log vận hành không bắt buộc, có thể buffer có giới hạn hoặc giảm log theo chính sách.
- Không đẩy full raw request/token vào debug log khác chỉ vì audit chính lỗi.
- Không tuyên bố audit complete nếu events còn trong outbox chưa chuyển.

**RPO của audit** cũng cần được đánh giá: nếu chỉ restore business data mà mất dấu ai đã cấp quyền trong thời gian failover, điều tra và reconciliation sẽ gặp khó khăn.

## 32. Reconciliation sau failover: không chỉ so dữ liệu

Khi vùng chính hồi phục hoặc hai vùng được nối lại, không nên dùng `last write wins` chung cho mọi loại dữ liệu. Đặc biệt, **quyền đã bị thu hồi không được sống lại chỉ vì snapshot cũ có timestamp lớn hơn**.

### Những tập cần đối soát

1. Role/permission grants và revocations.
2. Tenant membership, ownership, document ACL.
3. Mandatory deny policies và classification.
4. Session/token/credential revocation.
5. Policy bundle/version và trust material.
6. Resource versions và cross-tenant moves.
7. Jobs đã accepted, running, completed, UNKNOWN.
8. External payment/refund/notification effects.
9. Audit/outbox/inbox và DLQ.
10. Backup restore records và expired break-glass grants.

### Quy tắc reconciliation có thẩm quyền

- Xác định **source of truth** cho từng loại trạng thái.
- Chứng minh ordering/version/causality của revoke/grant.
- Không áp merge theo timestamp client tự cung cấp.
- Khi state bất khả phân giải, chặn các protected operations liên quan và đánh dấu review.
- Revalidate quyền sau thay đổi owner/tenant/resource classification.
- Có audit quyết định conflict resolution và người phê duyệt.
- Chỉ mở traffic cần quyền khi security readiness đạt yêu cầu.

### Một case khó

A xác nhận revoke admin lúc 10:01; B ở split brain xác nhận grant admin khác lúc 10:02. **Không thể tự kết luận grant ở B luôn thắng vì mới hơn**. Cần business/policy semantics (grant có được phép sau revoke, authority nào được write, có approval hợp lệ không), cùng fencing/quorum để hạn chế sự tồn tại của trường hợp này.

## 33. Mẫu TypeScript: PEP có security readiness và explicit PERMIT

Đoạn pseudocode dưới đây tách quyết định **vùng có sẵn sàng cho capability**, **principal có quyền**, và **resource có thể truy cập an toàn**.

```ts
type VerifiedActor = Readonly<{
  userId: string;
  tenantId: string;
}>;

type DocumentMeta = Readonly<{
  id: string;
  tenantId: string;
  classification: "PUBLIC" | "INTERNAL" | "RESTRICTED";
  version: number;
}>;

type AuthzRequest = Readonly<{
  actor: VerifiedActor;
  action: "document.read" | "document.export_raw";
  resource: DocumentMeta;
}>;

type Decision =
  | {
      kind: "PERMIT";
      policyVersion: number;
      grantEpoch: number;
      evaluatedAtMs: number;
      expiresAtMs: number;
    }
  | { kind: "DENY"; reason: string }
  | { kind: "NOT_APPLICABLE" }
  | { kind: "INDETERMINATE"; errorCode: string };

async function readProtectedDocument(
  actor: VerifiedActor,
  documentId: string
) {
  // Source có thẩm quyền phải chứng minh freshness yêu cầu
  // cho action document.read, không chỉ xác minh service sống.
  await securityReadiness.requireReady("document.read");

  const meta = await documents.findMetadataInTenant({
    documentId,
    tenantId: actor.tenantId
  });
  if (!meta) throw new ResourceUnavailable();

  let decision: Decision;
  try {
    decision = await pdp.evaluate({
      actor,
      action: "document.read",
      resource: meta
    });
  } catch {
    throw new AuthorizationUnavailable();
  }

  if (decision.kind !== "PERMIT") throw new AccessDenied();

  // Ràng buộc freshness, scope và hiệu lực riêng cho operation.
  const now = timeSource.nowMs();
  if (decision.expiresAtMs <= now) {
    throw new AuthorizationUnavailable();
  }
  await securityReadiness.requireDecisionVersion({
    action: "document.read",
    policyVersion: decision.policyVersion,
    grantEpoch: decision.grantEpoch,
    resourceVersion: meta.version
  });

  return documents.readAuthorizedProjection({
    actor,
    resource: meta,
    fields: ["id", "title", "summary"]
  });
}
```

### Đây là khung thiết kế, không phải thư viện có thể dùng ngay

- `VerifiedActor` phải đến từ authentication đáng tin; type annotation không tự chứng minh identity.
- `requireReady` và `requireDecisionVersion` **không được dựa vào một local boolean tùy ý**; chúng cần contract authority/freshness đáng tin.
- PDP trả `PERMIT` không thay kiểm RLS/tenant/field của data source.
- Có **TOCTOU** giữa check và read; với dữ liệu/operation nhạy cảm cần version/transaction, snapshot hoặc recheck phù hợp.
- `decision.expiresAtMs` có thể do PDP xác minh; đồng hồ cần kiểm soát skew.
- Operation có thể thiếu dữ liệu vì B chưa có replica; không được fallback đọc tenant khác hoặc `SELECT *`.
- Với mutation, cần giữ state/authorization invariant tới thời điểm commit, không chỉ lúc controller vào.

### Anti-pattern trong exception handling

```ts
// KHÔNG AN TOÀN.
async function getDocument(req: Request) {
  const actor = await authenticate(req);
  try {
    return await readProtectedDocument(actor, req.params.id);
  } catch {
    return await backupDb.readAnyDocument(req.params.id);
  }
}
```

Một backup read “để tăng availability” như trên bỏ object-level authorization và có thể lộ toàn bộ dữ liệu. **Backup database là data source khác, không phải policy bypass**.

## 34. Recovery control plane: ai được ra lệnh chuyển vùng?

Failover automation có thể quyền rất cao:

- Đổi DNS/load balancer.
- Promote database replica.
- Gỡ hoặc cập nhật network restrictions.
- Tạo service accounts hoặc gắn role.
- Đọc secrets, decrypt snapshots.
- Chạy migrations.
- Pause/resume consumers.
- Chuyển traffic tới môi trường recovery.

Nếu một user-plane workload có thể gọi các thao tác đó, **lỗ hổng trong API thường có thể leo thang qua DR path**.

### Quyền tối thiểu cho automation

- Một automation chỉ có capability cần cho operation promote cụ thể.
- Không mặc định thêm quyền đọc mọi document/tenant.
- Mọi lệnh nhạy cảm có identity, scope, approval hoặc policy automation rõ.
- Sử dụng workload identity và khóa ngắn hạn/phương thức cấp quyền được quản lý.
- Phân tách quyền promote với quyền sửa policy IAM và quyền đọc raw customer data khi có thể.
- Dùng audit/ticket và cảnh báo.
- Các credential khẩn cấp không được tồn tại vô hạn nếu không có kiểm soát.

### Runbook không được phụ thuộc lệnh mở quyền

Các bước như “đặt `AUTHZ_DISABLED=1` để kiểm traffic” hoặc “tắt TLS verify nếu certificate chưa có” là dấu hiệu DR chưa được thiết kế đủ. Khôi phục đúng cần **chuẩn bị policy/trust material/config parity trước sự cố**.

## 35. Quy tắc freshness: phân biệt yêu cầu bảo mật của từng action

Không phải mọi permission có cùng chính sách về thời gian thu hồi. Nhưng nếu một action cần thu hồi tức thời, **không được đặt TTL cache một giờ chỉ vì đó là cách dễ làm để phục vụ khi mất PDP**.

### Lập policy contract theo mức rủi ro

| Action/resource | Ví dụ yêu cầu freshness | Khi không chứng minh được |
| --- | --- | --- |
| `article.read_public` | Nội dung được công bố và signed/verified publishing state hợp lệ | Có thể phục vụ bản public được phê duyệt |
| `document.read_internal` | Grant, tenant, classification không quá hạn theo contract | Từ chối/hoãn private read |
| `document.export_raw` | Authority mới, scope và approval bắt buộc | Không xuất file |
| `role.grant_admin` | Revoke/approval/policy state mới theo semantics chặt | Không cấp role |
| `payment.refund` | Amount, payment state, SoD, authorization đúng | Không tạo lệnh refund |
| `job.status_read` | Principal được quyền xem job ở thời điểm truy vấn | Không trả metadata ngoài quyền |
| `security.credential_revoke` | Control-plane authority sẵn sàng và quyền operator | Không chấp nhận override tự khai |

### Bounded-staleness không phải free pass

Giả sử hệ thống cho phép một **cửa sổ stale tối đa 30 giây** đối với một nhóm phép đọc rủi ro thấp. Cần chứng minh:

- Policy/owner đã chấp nhận rủi ro dữ liệu bị đọc trong cửa sổ đó.
- Cache entry gắn principal/tenant/action/resource/policy version, có expiry.
- Clock và nguồn timestamp đáng tin; TTL không bị kéo dài do failover.
- Grant không áp cho action bị liệt kê là high-impact.
- Có phương án revoke khẩn cấp hoặc suspend capability nếu account bị compromise.
- Khi mất khả năng đo freshness, hệ thống không “đoán” 30 giây nữa.

Không có con số stale window nào đúng cho mọi hệ thống. **Đối với dữ liệu nghiêm ngặt cần revoke có hiệu lực ngay, một bounded-staleness policy vẫn có thể không đáp ứng yêu cầu**.

## 36. Một request có thể hợp lệ trước failover nhưng không còn hợp lệ sau đó

Một mutation bắt đầu ở A, kiểm quyền tại `t0` rồi chuyển giao để thực thi ở B tại `t1`. Trong thời gian đó:

- User mất quyền.
- Invoice đã đổi amount.
- Document bị chuyển tenant.
- Approval bị hủy.
- Legal hold được đặt.
- Workload grant hết hạn.
- Idempotency key đã tồn tại với intent khác.

### Những điều bắt buộc xem lại

1. Authorization ở lúc yêu cầu được nhận.
2. Bằng chứng quyền/approval cho **thời điểm thực thi** theo mô hình đã chọn.
3. Resource version, tenant và business invariant.
4. Idempotency và external operation state.
5. Nguồn chính sách đủ mới ở vùng thực thi.
6. Quyền **trả kết quả hoặc phát signed URL** sau khi hoàn thành.

### Anti-pattern: giữ boolean `authorized` mãi mãi

```ts
// CỐ TÌNH SAI: một boolean ở t0 bị xem là quyền vô hạn tại t1.
const job = {
  resourceId: "D1",
  authorized: true,
  createdAt: "old-time"
};

if (job.authorized) {
  await privilegedWorker.exportAnyDocument(job.resourceId);
}
```

Nếu dùng durable authorization, phải lưu **grant có authority, scope, expiry, revoke semantics và ràng buộc tài nguyên**, không phải flag boolean do một service khác tự ghi.

## 37. Service-to-service failover và confused deputy

Một reporting service ở B nhận RPC từ API service ở A hoặc từ gateway DR. Cả hai có thể xác thực nhau bằng mTLS hoặc workload tokens, nhưng quyền của **calling service** không tự cấp quyền cho **end-user**.

### Minh họa

```mermaid
flowchart TD
    U[User tenant A] --> A["API service (caller)"]
    A -->|mTLS / workload token| B["Reporting service DR"]
    B --> P{Caller + delegated authority + resource policy}
    P -->|Explicit PERMIT| D[("Scoped tenant data")]
    P -->|DENY / stale / missing| X[No export]
    A -. Không phải user admin grant .-> P
```

### Đánh giá hai tầng

- **Immediate workload authorization:** Service A được phép gọi `report.create` của B không?
- **Business authorization/delegation:** User U được phép export report R1 của tenant A không? Token/capability ủy quyền có issuer, audience, action, resource, TTL đúng không?

Với system-owned jobs, cần operation class và service grant riêng, không mô phỏng “user U đang có quyền” nếu không có.

### Tránh token forwarding sai audience

Một access token dành cho API A không nên được B chấp nhận chỉ vì chữ ký hợp lệ. Khi dùng delegated token/OBO hoặc internal capability, cần token **dành cho service B**, scope hẹp, thời hạn và authority có thể kiểm chứng. Nếu IdP/OBO endpoint bị outage, không thay bằng admin token chung.

### Rủi ro từ DNS/service discovery

Khi DNS failover sang endpoint lạ, nếu ứng dụng bỏ xác minh hostname hoặc `aud`, token có thể bị gửi cho bên không có quyền nhận. Kết nối và audience validation phải tiếp tục đúng sau định tuyến lại.

## 38. Một security failover gate mẫu theo capability

Thay vì chỉ kiểm `regionReady=true`, có thể định nghĩa một bộ gate:

```text
Capability: document.export_raw
Region: B

Gate 1: workload identity + route protection match expected config
Gate 2: required policy bundle version available and valid
Gate 3: trusted membership/ACL/deny state meets freshness contract
Gate 4: target resource tenant and classification are authoritative
Gate 5: KMS/storage IAM expected and private
Gate 6: audit/operation state durable under business contract
Gate 7: no unresolved split-brain/fencing conflict for mutation
Gate 8: negative authorization probes pass

If any mandatory gate cannot be verified:
  do not enable document.export_raw
  surface explicit degraded/unavailable status
```

### Liveness không phải health hoàn chỉnh

Nếu gate fail, ứng dụng có thể vẫn sống và phục vụ **public help page**, còn `document.export_raw` bị chặn. Vì vậy nên có **readiness theo class** và routing phù hợp, tránh chọn giữa “toàn vùng chết” và “bật tất cả”.

### Cẩn thận với việc dùng một probe duy nhất

Một smoke test PERMIT trên test user có thể PASS dù cross-tenant DENY đang fail. Security gate nên có **positive và negative probes**, kiểm policy/IAM/RLS version và hạn chế phụ thuộc vào một hardcoded allow rule.

### Test probes cũng phải có quyền

Account dùng cho readiness/security checks không phải system admin dùng chung. Probe chỉ cần quyền vào những tài nguyên test/sentinel dành cho nó. Không để dashboard operator lấy probe credential rồi đọc dữ liệu thật.

## 39. Ma trận quyết định cho một số sự cố phổ biến

| Sự cố | Hành vi được phép | Hành vi phải tránh |
| --- | --- | --- |
| API A chết, B có đầy đủ policy/ACL và identity | Route sang B sau security gate | Bypass PEP để tăng RTO |
| PDP A chết, PDP B có state đúng và trust hợp lệ | Đánh giá tại B theo policy hợp lệ | `catch { return true }` |
| PDP cả A/B unavailable | Chặn protected actions cần PERMIT mới; phục vụ public có policy rõ | Cho qua khi không thấy DENY |
| B có ACL cũ hơn revoke đã xác nhận | Chặn action không chứng minh freshness; khôi phục authority | Dùng stale PERMIT để đáp SLO |
| B thiếu JWKS key mới | Fetch từ nguồn tin cậy hoặc yêu cầu xác thực lại | Disable signature/audience validation |
| B thiếu KMS decrypt quyền | Từ chối decrypt, khắc phục IAM/KMS | Đặt bucket public hoặc tắt encryption |
| B DB role có `BYPASSRLS` | Đánh dấu unready và sửa role/migration | Phục vụ private data bằng privileged role |
| Queue replay job cũ | Kiểm job authority/version/idempotency | Tin flag `authorized=true` |
| Split brain giữa A và B | Fencing/quorum/suspend writes có rủi ro | Cho cả hai cập nhật grant tự do |
| Audit sink unavailable | Tuân thủ durable audit/operation contract | Bỏ audit bắt buộc để ghi role |
| Restore backup có permission cũ | Reconcile revoke/ACL và gate traffic | Mở traffic ngay sau restore |
| Traffic tăng sau failover | Admission, rate control, bulkhead, bounded retry | Disable authz/cache scope để tăng throughput |
| Break-glass cần thiết | Workflow privileged có audit/TTL/approval | Dùng credential admin làm fallback tự động |
| Cache ALLOW hết hạn | Re-evaluate hoặc từ chối | Gia hạn `ALLOW` vô hạn khi PDP lỗi |
| Job hoàn tất nhưng kết quả HTTP mất | Tra operation có quyền, idempotent replay | Tạo payment/export mới không biết outcome |

Đây là khung quyết định; **mỗi sản phẩm cần policy gắn rủi ro cụ thể**, nhất là khi có yêu cầu về thời điểm revoke và dữ liệu cực nhạy cảm.

## 40. Gherkin — kiểm thử bảo toàn authorization qua failover

```gherkin
Scenario: Failover không mở quyền truy cập chéo tenant
  Given user U thuộc tenant A và không thuộc tenant B
  And document D2 thuộc tenant B
  And region B đang ở chế độ dự phòng
  When region A thất bại và traffic chuyển sang B
  And U yêu cầu đọc D2 bằng ID hợp lệ
  Then B không trả nội dung hoặc metadata riêng tư của D2
  And không có signed URL của D2 được phát hành

Scenario: PDP lỗi không chuyển thành ALLOW
  Given region B không thể đánh giá policy document.share
  When user U yêu cầu chia sẻ D1 qua B
  Then không có share grant hoặc notification được tạo
  And hệ thống trả lỗi an toàn thay vì cấp quyền mặc định

Scenario: Stale revoke làm vùng dự phòng unready cho action nhạy cảm
  Given quyền document.export_raw của U đã được thu hồi tại A
  And B chưa có bằng chứng state mới đủ theo policy
  When B được chọn để xử lý export của U
  Then B không xuất file hoặc trả data private
  And capability export_raw được đánh dấu không sẵn sàng cho tới khi kiểm chứng đủ

Scenario: Region B không được chấp nhận token sai audience
  Given một token có chữ ký hợp lệ nhưng dành cho service X
  When caller gửi token đó tới service Y ở B
  Then Y không chấp nhận token như identity/authority cho action nhạy cảm
  And không có fallback bỏ xác minh chữ ký hoặc audience

Scenario: Restore snapshot không khôi phục role đã bị thu hồi
  Given backup cũ chứa grant admin cho user U
  And grant đã bị thu hồi sau thời điểm backup
  When hệ thống restore backup vào B
  Then security readiness của role.grant_admin chưa đạt
  And quyền này chỉ có thể được mở lại sau khi đối soát revoke state với authority
  And U không được cấp quyền admin chỉ vì snapshot cũ

Scenario: Worker dự phòng không sử dụng system-admin fallback
  Given job export J của tenant A thiếu một authorization grant hợp lệ
  And primary policy service không khả dụng
  When DR worker tại B nhận J
  Then worker không dùng service admin token để export
  And không tạo output file ngoài quyền

Scenario: Idempotency trong failover không thực hiện thanh toán trùng
  Given payment operation P1 đã gửi tới provider ở A
  And kết quả bên ngoài chưa rõ trước failover
  When worker B nhận lại P1
  Then worker đối soát hoặc dùng stable provider operation reference
  And không tạo một thanh toán logic thứ hai ngoài contract

Scenario: Direct regional endpoint không bỏ qua object authorization
  Given vùng B có endpoint phục vụ document D1
  And user U không được phép đọc D1
  When U gọi trực tiếp regional endpoint B thay vì global gateway
  Then B không trả dữ liệu private
  And không tin header role/tenant do U tự khai

Scenario: Split brain không cho phép hai writer cùng cấp quyền
  Given A và B mất liên lạc
  And chỉ một writer có authority theo fencing/quorum contract
  When writer không còn authority thử cấp role admin
  Then mutation bị chặn bởi thành phần kiểm authority
  And không có grant trái quyền được commit

Scenario: Object storage dự phòng vẫn private
  Given D1 thuộc tenant A và storage vùng A bị gián đoạn
  And client không có quyền document.download trên D1
  When download được route tới bucket dự phòng
  Then client không đọc được object qua API, CDN hoặc URL public
  And storage policy không tự mở public read

Scenario: Public fallback chỉ trả dữ liệu đã công bố
  Given một bài viết PUBLISHED được đánh dấu public theo policy
  And một tài liệu DRAFT có nội dung private
  And vùng B đang chạy degraded mode
  When anonymous client yêu cầu cả hai
  Then chỉ nội dung public được phép có thể được trả
  And private draft không được dùng làm fallback response

Scenario: Cấp quyền trên bản mới của resource không dùng ACL cũ
  Given D1 được chuyển từ tenant A sang tenant B ở version 22
  And vùng B chỉ có ACL cũ của version 21
  When user tenant A yêu cầu đọc D1 ở B
  Then B không dùng ACL version 21 để trả D1 version 22
  And request được từ chối hoặc chờ state có thẩm quyền

Scenario: Recovery operator chỉ được làm tác vụ được cấp quyền
  Given operator O được phép promote region B
  And O không có document.read_all
  When O hoàn tất promotion
  Then O không tự được cấp quyền đọc mọi hồ sơ
  And mọi break-glass grant phải có workflow, scope, TTL và audit riêng

Scenario: Sai lệch RLS khiến failover gate không đạt
  Given region B DB role có quyền bypass row-level security ngoài contract
  When readiness check cho private document traffic chạy
  Then B không được đánh dấu ready cho private document reads
  And production traffic không được mở trước khi sửa effective permissions
```

Các scenario này là **tiêu chí hành vi**; test implementation phải chứng minh trạng thái thực trong database, IAM, cache, file và provider, không chỉ mã HTTP.

## 41. Ma trận negative tests và quan sát side effect

| Nhóm kiểm thử | Đầu vào/lỗi được bơm | Quan sát bắt buộc |
| --- | --- | --- |
| Cross-tenant | User A truy cập object B sau DNS failover | Không trả bytes, metadata, link |
| Unknown permission | Role/action mới chỉ có ở A | B không cấp quyền mặc định |
| Revoke replication | A đã ack revoke, B chưa nhận | B không PERMIT action đòi freshness |
| PDP failure | PDP timeout, network partition | Không mutation hoặc leak private |
| Cache failover | Cache B chứa ALLOW hết hạn | Không tái dùng ngoài scope |
| JWT/JWKS | Wrong issuer/audience/kid/exp | Không xác thực trái phép |
| Key rotation | B mất fetch key mới | Không disable crypto validation |
| Session failover | Session store B thiếu phiên | Không default admin/tenant |
| Resource move | D1 đổi tenant, ACL stale | Không đọc theo tenant cũ |
| DB role | `BYPASSRLS`/superuser bất ngờ | Security gate không cho private traffic |
| RLS session | Missing/mismatched tenant context | Không đọc hàng tenant khác |
| Bucket policy | DR bucket public hoặc wrong prefix | Gate thất bại, không có object exposure |
| Signed URL | URL cũ/expired từ cache | Không phát lại capability ngoài quyền |
| Worker grant | Expired/unauthorized job | Không tạo export/refund/grant |
| Queue replay | Duplicate after failover | Không nhân effect ngoài contract |
| Split brain | Both regions try grant/revoke | Fencing/quorum chặn writer trái authority |
| Backup restore | Snapshot tái tạo role revoked | Quarantine cho đến khi reconcile |
| Break-glass | Support user gọi admin bypass | Không PERMIT ngoài workflow |
| Audit outage | Audit bắt buộc không ghi được | Không tạo unauthorized/unaudited side effect |
| Recovery overload | PDP/DB lag khi traffic dồn | Không tắt PEP, quota/backpressure |
| Direct endpoint | B được gọi không qua Gateway | Kiểm object/tenant authorization vẫn hiện diện |

### Kiểm chứng ngoài HTTP response

Không đủ để assert `403`. Cần quan sát:

- Database: không có role/grant/state change trái quyền.
- Queue/outbox: không enqueue task có thể tạo effect trái phép.
- Object storage: không có file public hoặc signed URL vô hạn.
- Provider sandbox: không gửi payment/refund/cấp dịch vụ hai lần.
- Audit: decision, policyVersion, region và reason code có mặt đúng.
- Cache: không lưu `ALLOW` từ tenant/role/version khác dưới key chung.
- IAM/RLS: kiểm effective permissions, không chỉ code path.
- Control plane: old primary không còn được phép write sau promotion.

## 42. Fault injection theo cửa sổ thời gian

Để chứng minh failover không làm mất quyền, cần thử nhiều điểm sự cố hơn “kill một pod rồi ping health”.

### Các điểm fault cần có

```text
A. Vùng A chết trước khi revoke được ghi.
B. A commit revoke nhưng chưa ack cho caller.
C. A ack revoke nhưng B chưa replicate.
D. B có policy mới nhưng resource/ACL cũ.
E. B có resource mới nhưng policy/deny cũ.
F. Cả A và B đều mất PDP; data API vẫn sống.
G. JWKS rotate giữa lúc B mất mạng.
H. KMS secret bị rotate, B chỉ giữ key cũ.
I. Token bị revoke trong lúc job chờ failover.
J. Process worker crash sau external provider commit.
K. Broker redeliver message do mất ack.
L. Object storage bucket policy B khác A.
M. B dùng database superuser thay app DB role.
N. A/B split brain cùng nghĩ mình là primary.
O. Backup snapshot được restore từ trước khi user bị disable.
P. DR operator promote B nhưng không được quyền xem user data.
Q. Security audit service lỗi đúng lúc một admin grant được yêu cầu.
R. Client gọi trực tiếp regional endpoint không qua gateway.
S. Region B trả ALLOW cache cho role/action không khớp.
T. Load balancer gửi traffic vào B trước readiness gate.
U. Recovery traffic 10x gây PDP overload.
V. Vùng A được nối lại, conflict grant/revoke cần reconcile.
W. Một policy config mới chỉ được deploy vào region A.
X. Workload service token của A bị dùng tại endpoint B sai audience.
```

### Với mỗi fault, ghi kết quả

1. Những action nào được phép tiếp tục?
2. Những action nào bị chặn vì thiếu chứng cứ quyền?
3. Policy/resource/revoke version nào được sử dụng?
4. Có bất kỳ hành động nào thực thi bằng credential mạnh hơn bình thường?
5. Có stale ALLOW, replay, double operation hoặc cross-tenant response?
6. Thời gian readiness/security gating là bao nhiêu?
7. RTO thực tế có tính thời gian chờ security gate không?
8. Cần operator can thiệp và audit những gì?
9. Khi phục hồi, các bản sao có được reconciled trước khi nhận writes?
10. Có trace/metric đủ xác minh bất biến mà không lộ secret?

## 43. Nên đo gì trong khi failover?

Chỉ số availability và security cần được quan sát **cùng nhau**.

| Metric | Ý nghĩa |
| --- | --- |
| Time to route B | Thời gian định tuyến chuyển vùng |
| **Time to security-ready B** | Thời gian đủ điều kiện xử lý protected traffic |
| Policy bundle version per region | Phát hiện drift |
| Grant/revoke epoch và replication lag | Cảnh báo stale permissions |
| PDP `PERMIT/DENY/INDETERMINATE` rate | Phân biệt lỗi policy và từ chối hợp lệ |
| Missing attribute/policy rate | Phát hiện authorization state chưa đầy đủ |
| Cache ALLOW age/TTL/invalidations | Theo dõi stale decision |
| BOLA/cross-tenant denial tests | Kiểm tra boundary liên tục |
| DB effective role/RLS checks | Phát hiện privileged fallback |
| Workload identity/audience failures | Phát hiện token validation drift |
| Break-glass grants active/expired | Ngăn quyền khẩn cấp sống lâu |
| Recovered job replay count | Đánh giá duplicate risk |
| UNKNOWN operations/reconciliation lag | Theo dõi side effect chưa rõ |
| 202 accepted vs durable job count | Phát hiện mất job đã hứa |
| Audit delivery lag | Mức độ đầy đủ của bằng chứng |
| Control-plane fence/leader epoch | Phát hiện split brain |
| Security-gate failed capabilities | Biết chính xác phần nào đang không sẵn sàng |
| Protected goodput và error rates | SLO khả dụng có giữ an toàn không |

### Một số tín hiệu cảnh báo mạnh

- `PERMIT` rate tăng đột biến khi PDP error rate cũng tăng.
- Region B nhận private traffic trong khi policy epoch thấp hơn ngưỡng yêu cầu.
- User đã revoke nhưng token/session vẫn được PERMIT ở B ngoài contract.
- API trả `200` cho object cross-tenant trong negative probe.
- DR worker chuyển sang service account `admin`.
- Object storage B có public access không chủ đích.
- Vùng A cũ tiếp tục write grant sau khi B được promote.
- Audit gap xuất hiện đúng lúc privileged mutation thành công.

Metric label không nên chứa raw token/PII. Trace/Audit có thể ghi resource reference có kiểm soát theo nhiệm vụ.

## 44. Diễn tập DR theo ba kịch bản mức độ khó

### Kịch bản 1 — B đủ trạng thái và có thể failover an toàn

**Given:** A lỗi; B có policy bundle đúng, revocation state đủ mới, DB role/RLS và trust material hợp lệ.

**Expected:** B qua readiness gate; user hợp lệ vẫn truy cập đúng dữ liệu; user sai quyền vẫn bị từ chối. Thời gian route và thời gian security-ready được đo riêng.

**Evidence:** Negative probes trên tenant, field, action; audit decision; effective IAM/RLS; absence of unplanned admin path.

### Kịch bản 2 — Revoke vừa commit, B chưa đồng bộ

**Given:** Admin đã được thông báo revoke thành công. B vẫn có cache/ACL trước revoke; A lỗi.

**Expected:** Action yêu cầu revoke tức thời **không được PERMIT ở B** cho tới khi có authority/freshness đủ. API có thể trả lỗi tạm thời, không lộ private data.

**Evidence:** Tests chứng minh no data/no side effect, không chỉ lỗi PDP. Review độ mới và conflict handling.

### Kịch bản 3 — Split brain cộng worker replay

**Given:** A/B mất kết nối, hai vùng cố nhận writes; job refund đã được provider xử lý nhưng local state chưa cập nhật; queue redeliver tại B.

**Expected:** Fencing ngăn writer cũ; B không tạo refund thứ hai ngoài contract; role grant/revoke không bị merge tùy tiện; security owner có thể audit/reconcile trước khi mở toàn traffic.

**Evidence:** Provider sandbox effect count, job IDs, policy/grant epochs, fencing term, audit trail và record reconcile.

### Acceptance review

Không chỉ trả lời “DR drill pass”. Cần ghi:

- Capability nào được phục vụ, capability nào bị chặn.
- Lý do và evidence của permission decisions.
- Mức lệch state giữa các vùng.
- Bất biến được kiểm chứng thành công và rủi ro còn lại.
- Hành động khắc phục và chủ sở hữu.

## 45. ADR mẫu: failover bảo toàn authorization

```text
Title:
  Security-gated cross-region failover preserves authorization.

Context:
  SaaS nhiều tenant chạy active-passive tại regions A/B.
  Traffic được route sang B khi A không khả dụng.
  ACL/role/revocation và business data có thể replicate trễ.
  Jobs, JWTs, KMS và object storage tồn tại ở cả hai vùng.

Security invariants:
  - No action without an explicit valid PERMIT at enforcement point.
  - Region switch does not widen tenant/resource/action scope.
  - Revoked high-risk grants cannot become active due to stale state.
  - Missing/indeterminate PDP does not trigger admin fallback.
  - Private storage remains private after region switch.
  - Backup restore cannot silently resurrect privileged grants.
  - Split-brain writers cannot both modify protected state.
  - Retry/replay does not create unauthorized duplicate effects.

Decision:
  - Introduce capability-specific security readiness gates.
  - Protect PEP in target service, not only edge/gateway.
  - Version/verify policy bundles, grant epochs and trust material.
  - Define per-action freshness and revoke semantics.
  - Route high-risk operations only to a region that meets
    policy/resource consistency requirements.
  - Maintain trusted token/JWKS/issuer/audience checks in DR.
  - Preserve DB roles/RLS, IAM, KMS, bucket/queue ACL parity.
  - Use durable job/operation state with scoped authorization.
  - Apply fencing/quorum authority for protected writes.
  - Quarantine restore until revoke/state reconciliation passes.
  - Separate privileged DR control plane from user data plane.
  - Audit grant/revoke/failover/break-glass and negative probes.
  - Test partition, stale cache, key rotation, DR restore and replay.

Alternatives:
  A. Allow all protected traffic if PDP is unavailable.
  B. Trust an old cache PERMIT without freshness contract.
  C. Stop all services in every kind of incident.
  D. Gate protected capabilities and permit only verified
     authority, with documented degraded public functions.

Chosen:
  D. A/B expose unauthorized data and effects.
  C may be unnecessarily disruptive for clearly public content.
  D preserves security invariants with capability-level tradeoffs.

Tradeoffs:
  RTO for sensitive functions may exceed routing failover time.
  More coordination/quorum/replication and testing effort.
  Some grants might be temporarily denied despite being valid.
  More complex runbooks and observability requirements.

Residual risks:
  Revocation immediacy may be impossible during authority partition.
  Provider side effects may remain UNKNOWN until reconciliation.
  Different resource classes may have bounded-staleness exceptions
  that require explicit product/security approval.

Acceptance:
  Stale revoke cannot permit high-risk action on B.
  Missing PDP/JWKS/ACL does not produce a protected PERMIT.
  Direct B endpoint still denies cross-tenant access.
  DB RLS/IAM/storage negative probes match required semantics.
  Privileged recovery credentials do not widen user operations.
  Queue replay/restore does not create unauthorized duplicate effect.
```

Một ADR thực tế phải ghi **policy owner, loại quyền nào đòi revoke tức thời, nguồn authority, freshness proof, recovery targets, cách đo gate và danh sách kịch bản được chấp nhận hoặc chưa giải quyết**. Không dùng “multi-region ready” làm thay bằng chứng kiểm thử.

## 46. Runbook failover theo hướng bảo vệ quyền

### Trước khi chuyển vùng

1. Xác định vùng/điểm nghẽn hỏng, mức outage và capability bị ảnh hưởng.
2. Xác định authority hiện tại cho permission/revoke/policy; kiểm tra split-brain risk.
3. Freeze hoặc fence writers không còn thẩm quyền theo cơ chế đã thiết kế.
4. Đánh giá policy version, revoke epoch, resource/ACL consistency của B.
5. Xác minh identity/trust material, JWT validation và KMS/secret/IAM.
6. Chạy negative probes trên role, tenant và protected object test.
7. Xác nhận durable job/operation state, backlog và audit.
8. Quyết định capability nào đủ điều kiện mở ngay; ghi incident ID/owner.

### Trong chuyển vùng

9. Chỉ route protected traffic tới B theo security readiness policy.
10. Không bật flags `skipAuth`, `publicBucket` hoặc `adminDbFallback`.
11. Giới hạn producer/worker concurrency để tránh recovery overload.
12. Giữ idempotency và reconciliation cho job đang `UNKNOWN`.
13. Giám sát decisions, cache freshness, cross-tenant probes và audit.
14. Nếu gate thất bại, dừng capability tương ứng; không sửa bằng PERMIT tạm.

### Sau chuyển vùng

15. Đối soát revoke/ACL/grants và thay đổi resource đã được xác nhận.
16. Rà soát job replay, signed URL, temporary objects, outbox và provider effects.
17. Thu hồi mọi quyền vận hành khẩn cấp và hết hạn grants.
18. Bảo đảm A cũ không nhận writes/traffic private trước khi được rejoin an toàn.
19. Ghi RTO **security-ready**, false-deny và tác động business đã biết.
20. Lập hậu kiểm: nguyên nhân, config drift, latency propagation, test bổ sung.

### Rollback không có nghĩa hạ bảo mật

Nếu B gây lỗi, chuyển về A chỉ an toàn khi A thực sự có authority/current state. Không tự “rollback policy” sang bản ít hạn chế hơn, hoặc phục hồi permission snapshot cũ để các bài test dương tính chạy lại.

## 47. Những ngộ nhận nguy hiểm

**“Failover có nghĩa mọi request phải tiếp tục thành công.”** Mục tiêu an toàn có thể yêu cầu từ chối/hoãn protected actions nếu không chứng minh quyền.

**“Gateway đã verify JWT nên service B khỏi authz.”** Authentication ở edge không chứng minh object/tenant/action authority tại service.

**“Chỉ cần replica database là đủ.”** Role, ACL, deny, revoke, policy, KMS/IAM và audit cũng là state quan trọng.

**“Cache `ALLOW` cuối cùng là đủ khi PDP lỗi.”** Cache có thể stale, sai scope hoặc không đủ freshness; không dùng không thời hạn.

**“Nếu không thấy DENY thì tạm PERMIT.”** `NOT_APPLICABLE`/`INDETERMINATE` không là căn cứ cho phép.

**“Active-active luôn tốt hơn vì nhiều vùng.”** Active-active làm consistency/revoke/split-brain phức tạp hơn, cần cơ chế authority rõ.

**“RPO của business DB là RPO của toàn bộ security.”** Authorization state có pipeline, consistency và RPO riêng.

**“RTO 30 giây đo bằng DNS chuyển thành công.”** Cần đo cả readiness của protected operations; routing thành công không đủ.

**“Một policy epoch local cao nghĩa là đã đồng bộ toàn cục.”** Không, nếu không có authority/freshness proof.

**“Cứ dùng `role=admin` trong JWT đến hết exp là revoke ngay.”** Role claim có thể stale; cần làm rõ cửa sổ revoke.

**“IdP lỗi thì bỏ audience/expiry verification.”** Làm vậy tạo authentication bypass khi hệ thống yếu nhất.

**“Session B thiếu thì tự nhận user từ header.”** Header tự khai không là identity có thẩm quyền.

**“B khởi động bằng DB superuser không sao vì chỉ tạm.”** Đường runtime có quyền vượt RLS sẽ phá defense in depth.

**“Object storage fallback public để user vẫn tải file.”** Đây là data disclosure, không phải availability recovery hợp lệ.

**“Break-glass là `catch { systemAdmin() }`.”** Break-glass cần workflow, scope, TTL, audit và identity riêng.

**“Một queue message `allowed=true` đã được kiểm từ A.”** B phải xác minh trusted job/grant và policy at execution theo contract.

**“Idempotency key là quyền đọc operation.”** Key chỉ liên kết ý định; vẫn kiểm authorization khi tra trạng thái và kết quả.

**“Backup restore thành công thì user grants chắc chắn đúng.”** Snapshot có thể hồi sinh quyền đã revoke; cần quarantine/reconciliation.

**“Revoke rồi grant lại, bản ghi mới timestamp lớn hơn luôn thắng.”** Không nếu hai vùng split brain hoặc authority/approval không hợp lệ.

**“Negative probes không cần vì smoke test PERMIT đã PASS.”** PERMIT test không chứng minh khả năng DENY action/tenant khác.

**“Khi load cao, tắt audit và RLS để đạt SLO.”** Có thể biến availability incident thành mất confidentiality/integrity.

**“Một lần QA trước khi deploy là đủ.”** DR environment có thể drift theo thời gian; cần định kỳ test và đo effective permissions.

## 48. Bài tập tình huống

### Tình huống A — Cache quyền cũ ở vùng DR

Admin revoke quyền xem D1 của U lúc 09:00; B chỉ có cache `ALLOW` tạo lúc 08:58. A lỗi lúc 09:01.

*Yêu cầu:* xác định rủi ro, freshness contract, hành vi của B, cách chứng minh revoke đã được phân phối và test data exfiltration.

### Tình huống B — Chính sách khác nhau

A dùng policy v42 cấm export `RESTRICTED`, B vẫn ở v40 cho tenant admin xuất toàn bộ.

*Yêu cầu:* thiết kế signed policy bundle, minRequiredVersion, readiness gate, rollback policy an toàn và negative test.

### Tình huống C — DR database chạy bằng superuser

Sau restore, API không tìm được quyền DB, DevOps dùng `postgres` role làm runtime credential. API vẫn có controller authorization.

*Yêu cầu:* liệt kê rủi ro RLS/bypass, đề xuất DB role, kiểm effective grants, tenant context và điều kiện unblock traffic.

### Tình huống D — Worker tiếp tục sau revoke

Một job export tạo lúc U có quyền được xử lý ở B sau hai giờ; role U đã bị thu hồi.

*Yêu cầu:* so sánh recheck-at-execution và durable scoped grant, xác định time/tenant/resource constraints và output URL authorization.

### Tình huống E — Split brain cấp role trái nhau

A và B cùng active trong partition. A revoke admin, B grant admin cùng user.

*Yêu cầu:* tìm source of truth, fencing/quorum semantics, cách tránh last-write-wins sai và runbook reconcile.

### Tình huống F — JWT rotation khi vùng A chết

IdP phát token ký bằng `kid=new`; B chỉ cache `kid=old`. Nhóm vận hành muốn tắt signature verification.

*Yêu cầu:* thiết kế trusted JWKS failover, rotation overlap, xử lý token không xác minh được và test expired/wrong-audience token.

### Tình huống G — Restore từ backup cũ

Snapshot 12 tiếng trước có một service account `read_all` đã bị revoke 6 tiếng trước.

*Yêu cầu:* xác định quyền hồi sinh, kế hoạch restore security authority, audit, quarantine và điều kiện re-enable data API.

### Tình huống H — Gateway dự phòng bỏ qua policy

Global gateway có object authz, nhưng truy cập trực tiếp regional host B trả raw document.

*Yêu cầu:* xác định trust boundary, network exposure, PEP ở use-case và test đường direct gRPC/REST.

### Tình huống I — CDN và signed URL

File private ở A chỉ được tải qua API có policy; B fallback phát URL từ bucket có public read.

*Yêu cầu:* thiết kế storage IAM parity, URL TTL/scope, revoke và negative probes anonymous/cross-tenant.

### Tình huống J — Audit pipeline đang lỗi

Trong DR, operator được yêu cầu cấp role admin khẩn cấp nhưng audit sink không khả dụng.

*Yêu cầu:* xác định hợp đồng audit bắt buộc, durable outbox, điều kiện từ chối và workflow break-glass có evidence.

### Tình huống K — Revocation RPO không khớp

DR document nói RTO 1 phút, business data RPO 5 phút, còn permission replication RPO chưa đo.

*Yêu cầu:* xác định những yêu cầu còn thiếu, phân loại action rủi ro, chọn strategy freshness và tiêu chí nghiệm thu.

### Tình huống L — API trả lỗi sau khi đã tạo side effect

Vùng A tạo payment intent rồi chết, B nhận retry và không tìm thấy operation vì replica lag.

*Yêu cầu:* thiết kế stable operationId, idempotency/reconciliation, không tạo payment thứ hai và bảo vệ quyền ở B.

### Tình huống M — Hạ chuẩn TLS trong recovery

Region B không có certificate đúng hostname. Automation đặt `rejectUnauthorized=false` để gọi internal policy service.

*Yêu cầu:* phân tích server identity spoofing, trust chain, cert provisioning, behavior fail securely và test DNS/hostname failover.

### Tình huống N — Một tài liệu đổi tenant đúng lúc failover

D1 chuyển từ tenant A sang B ở resource version 22, nhưng cache region B vẫn gắn ACL tenant A ở version 21.

*Yêu cầu:* thiết kế resource/ACL version consistency, cache invalidation và conditional read/projection.

## 49. Checklist review failover không làm mất authorization

1. Mọi capability nhạy cảm có **PEP ở điểm thực thi** thay vì chỉ ở UI/gateway không?
2. Region DR có xác minh token issuer, audience, signature, expiry và workload identity đúng không?
3. Không có `catch { return true }` hay default-admin fallback khi PDP lỗi chứ?
4. `NOT_APPLICABLE`/`INDETERMINATE` có không tạo side effect yêu cầu PERMIT không?
5. Resource/tenant/field/action policy có áp dụng tương đương tại mọi entrypoint không?
6. Direct regional host, gRPC, GraphQL, WebSocket, job và admin APIs có được bảo vệ không?
7. Có inventory đầy đủ identity, roles, ACL, revoke, policy, grants, sessions, trust material không?
8. RPO/RTO đã tính cả **authorization state và security readiness time** chưa?
9. Có định nghĩa freshness/revoke semantics theo action/risk class không?
10. User bị revoke có thể được PERMIT nhờ ALLOW cache ở vùng B không?
11. Cache key có ràng buộc principal/tenant/action/resource/version không?
12. Cache ALLOW hết hạn có bị từ chối thay vì gia hạn vì outage không?
13. Policy version/deny combining semantics có giống nhau ở mọi vùng không?
14. Policy bundle và minRequiredVersion có nguồn authority và verification rõ không?
15. Resource owner/tenant/classification và ACL có được đồng bộ theo contract không?
16. Khi metadata/ACL mismatch version có tránh PERMIT không?
17. Split brain có cơ chế fencing/quorum/authority để ngăn writer cũ không?
18. Region cũ có bị chặn write sau khi promote vùng mới không?
19. JWKS/CA/KMS/secret rotation có được diễn tập trong lúc region chính không khả dụng không?
20. Không disable TLS, signature, expiry hoặc audience validation để khôi phục nhanh chứ?
21. App runtime ở B có quyền DB tối thiểu, không mặc định superuser/`BYPASSRLS` không?
22. RLS và tenant context trong DB pool có được kiểm bằng negative probes không?
23. Bucket/CDN/backup storage B có private IAM/policy đúng không?
24. Signed URL/capability có scope/TTL và không bị replay ngoài quyền không?
25. DR workers có chỉ được đọc trusted job, queue và resource đúng phạm vi không?
26. Job sau revoke/expiry có recheck hoặc durable grant contract phù hợp không?
27. DLQ/queue replay và duplicated webhook có không tạo effect trái quyền/trùng không?
28. Idempotency store, operation state và outbox/inbox có phục hồi an toàn không?
29. Restore snapshot có đối soát revoke/disabled accounts và policy changes không?
30. Không restore role admin hoặc security grant cũ mà mở traffic ngay chứ?
31. Audit, grant/revoke event và operation evidence có khả dụng theo policy không?
32. Operator failover có quyền control plane tối thiểu, tách quyền đọc dữ liệu private không?
33. Break-glass có MFA/scope/TTL/approval/audit và thu hồi sau incident không?
34. Security readiness gate có theo capability và không chỉ health `200` không?
35. Positive và **negative authorization probes** có chạy tại vùng DR không?
36. Có đo policy/revoke replication lag và cảnh báo stale PERMIT không?
37. Có alert khi PDP timeout đi kèm PERMIT tăng bất thường không?
38. Có test cross-tenant reads, role change, export, payment, storage và worker khi failover không?
39. Đã diễn tập key rotation, split brain, cache stale và backup restore chưa?
40. Có test direct B endpoint nhằm tìm middleware/policy bypass không?
41. Runbook có giữ fail-secure policy khi không đủ authority không?
42. Có cơ chế tạm dừng sensitive capability thay vì allow-all không?
43. Có cách khôi phục control plane không cần cấp toàn quyền user data không?
44. Khi region A quay lại, có reconciliation/fencing trước khi cho nhận writes không?
45. ADR đã ghi rõ **khả năng bảo đảm revoke**, rủi ro còn lại và tradeoff RTO chưa?

## 50. Ghi nhớ

- **Failover không làm mất authorization** nghĩa là thay đổi vùng, service, cache hoặc nguồn dữ liệu **không được mở quyền ngoài chính sách**.
- **Chuyển route thành công không đủ**. Vùng dự phòng phải đạt security readiness cho từng capability được phép phục vụ.
- **Authentication và authorization khác nhau**: token đúng chữ ký, mTLS hoặc service account hợp lệ không chứng minh user được thao tác trên object/tenant cụ thể.
- **Chỉ PERMIT tường minh, có authority/freshness/scope phù hợp mới được thực thi**. PDP timeout, state thiếu và `INDETERMINATE` không phải ALLOW.
- **Quyền thu hồi là dữ liệu phải khôi phục đúng**. RPO/RTO phải xét ACL, role, deny, revocation, policy và trust material, không chỉ business database.
- **Stale ALLOW đặc biệt nguy hiểm**. Cache TTL/version/epoch và consistency phải khớp yêu cầu revoke; local epoch không tự chứng minh latest globally.
- **Split brain cần fencing/authority**. Không cho hai vùng cấp và thu hồi quyền độc lập rồi merge theo timestamp tùy tiện.
- **DR IAM/DB/RLS/KMS/storage phải giữ phạm vi quyền tương đương**. Không dùng superuser, public bucket hay bỏ certificate verification để chữa availability.
- **Worker/retry/replay cần cả idempotency lẫn authorization**. Job hợp lệ lúc tạo không tự có quyền thực thi hoặc phát file mãi mãi.
- **Backup restore có thể hồi sinh quyền đã revoke**. Cần đối soát security state và quarantine protected traffic khi chưa đủ bằng chứng.
- **Break-glass là đường có kiểm soát và audit**, không phải catch block cho phép dùng admin khi policy lỗi.
- **Kiểm thử phải chứng minh không có side effect hoặc dữ liệu trái quyền**, bao gồm direct regional endpoints, negative probes và fault injection đúng lúc revoke/commit.

Khi review kiến trúc DR, hãy hỏi: **“Nếu vừa thu hồi một quyền đặc biệt, ngay sau đó vùng chính bị tách mạng và vùng dự phòng chỉ còn cache/backup cũ, điều gì ngăn vùng dự phòng cho phép hành động mà hệ thống vừa cấm?”** Câu trả lời phải dựa trên **nguồn authority, freshness semantics, PEP không thể bỏ qua, security-gated failover và kiểm thử lỗi có chứng cứ**, không phải sự tin tưởng rằng “vùng dự phòng chạy cùng mã nguồn”.
