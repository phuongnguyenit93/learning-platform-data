# Policy indexing — lập chỉ mục chính sách để tăng tốc phân quyền

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích **policy indexing** là gì và vì sao hệ thống có nhiều rule RBAC/ABAC, ACL, tenant hoặc tài nguyên cần lập chỉ mục trước khi đánh giá.
- Phân biệt bước **tìm các chính sách có khả năng áp dụng** (*candidate retrieval*) với bước **đánh giá phân quyền cuối cùng** (*policy evaluation*).
- Thiết kế chỉ mục theo action, loại tài nguyên, phạm vi tenant và các thuộc tính có thể lập chỉ mục mà **không bỏ sót rule từ chối** hoặc rule tổng quát.
- Nhận diện rủi ro từ chính sách không được tìm thấy, rule wildcard, thứ tự/combining algorithm, dữ liệu cũ, cập nhật chính sách đồng thời và cache quyền.
- Đo hiệu quả bằng latency đầu-cuối, số rule được xét, chi phí xây dựng chỉ mục, bộ nhớ và kết quả quyết định; viết kiểm thử so sánh hệ thống có và không có chỉ mục.

## 1. Policy indexing là gì?

Trong một hệ thống phân quyền, mỗi yêu cầu cần trả lời câu hỏi:

> Chủ thể (*subject*) này được thực hiện hành động (*action*) trên tài nguyên (*resource*) trong ngữ cảnh (*context*) hiện tại hay không?

Một mô hình đơn giản:

~~~text
authorize(subject, action, resource, context)
    -> ALLOW | DENY | NOT_APPLICABLE | INDETERMINATE
~~~

Nếu chỉ có vài rule, Policy Decision Point (PDP) có thể duyệt từng rule và đánh giá điều kiện. Nhưng khi có hàng nghìn đến hàng triệu policy, rule hoặc quan hệ phân quyền, duyệt toàn bộ tập quy tắc cho mỗi request sẽ gây tốn CPU, bộ nhớ và độ trễ.

**Policy indexing** là việc xây dựng cấu trúc dữ liệu giúp xác định nhanh **những policy/rule cần được xem xét** theo thông tin của yêu cầu, thay vì quét toàn bộ. Ví dụ, với action `invoice:approve`, PDP có thể ưu tiên các rule liên quan đến `invoice:approve` và các rule áp dụng cho mọi action (wildcard).

Điều quan trọng là:

**Chỉ mục không tự quyết định `ALLOW` hay `DENY`.** Chỉ mục cung cấp tập *ứng viên* cho bộ đánh giá chính sách. Bộ đánh giá vẫn phải kiểm tra đầy đủ RBAC, ABAC, quyền cấp đối tượng, tenant, tình trạng tài khoản, MFA, điều kiện nghiệp vụ và cách kết hợp quyết định.

### Policy indexing khác gì permission caching?

| Cơ chế | Lưu trữ điều gì? | Mục đích | Rủi ro cần kiểm soát |
| --- | --- | --- | --- |
| **Policy indexing** | Ánh xạ từ khóa tra cứu → các rule/policy có thể áp dụng | Giảm số rule phải xem xét | Bỏ sót rule ảnh hưởng kết quả |
| **Compiled policy** | Dạng biểu diễn/ kế hoạch thực thi tối ưu của policy | Giảm chi phí diễn giải | Kết quả biên dịch không phù hợp phiên bản hoặc ngữ nghĩa |
| **Decision cache** | Kết quả `ALLOW`/`DENY` đã tính cho request/ngữ cảnh | Tránh đánh giá lại | Quyền cũ còn hiệu lực sau khi role/ACL/tenant đổi |
| **Attribute/data index** | Chỉ mục cơ sở dữ liệu cho membership, ACL, quan hệ hoặc tài nguyên | Tăng tốc nạp thuộc tính phục vụ PDP | Dữ liệu replica/cache trễ, scope sai |

Ba lớp trên thường cùng tồn tại. Một hệ thống có thể **lập chỉ mục rule**, dùng **chỉ mục DB** để tìm role/ACL, và **cache** các quyết định ít rủi ro. Tối ưu một lớp không thay thế trách nhiệm bảo mật của lớp còn lại.

## 2. Ví dụ: tại sao phải lập chỉ mục?

Giả sử ứng dụng quản lý:

- 200 tenant, mỗi tenant có policy riêng.
- Các nhóm quyền: `invoice:read`, `invoice:approve`, `report:export`, `member:assign_role`.
- Rule chung: khóa tài khoản, cô lập tenant, cấm tự duyệt hóa đơn và yêu cầu MFA.
- Rule đặc thù: người dùng thuộc nhóm, hạn mức phê duyệt, trạng thái tài nguyên, ACL từng đối tượng.

Yêu cầu: `alice` muốn thực hiện `invoice:approve` trên hóa đơn `inv-42` của `org-a`.

Không có chỉ mục, PDP có thể phải duyệt qua cả rule xuất báo cáo, đọc tài liệu, quản trị thành viên và chính sách của tenant không liên quan. Khi có chỉ mục theo action, loại tài nguyên và scope, PDP lấy nhóm rule có khả năng liên quan, **nhưng vẫn phải bao gồm các quy tắc bảo vệ chung**, chẳng hạn tài khoản bị khóa hoặc cấm tự duyệt.

~~~mermaid
flowchart TD
    A["Request đã xác thực"] --> B["Lấy tenant, action, resource type từ dữ liệu tin cậy"]
    B --> C["Tra cứu chỉ mục policy revision hiện hành"]
    C --> D["Ứng viên: rule cụ thể + wildcard + guard bắt buộc"]
    D --> E["Nạp thuộc tính RBAC/ABAC/ACL hiện hành"]
    E --> F["Đánh giá chính sách và combining algorithm"]
    F --> G{"Kết quả có ALLOW hợp lệ?"}
    G -->|Có| H["PEP cho phép trong phạm vi đã kiểm tra"]
    G -->|Không hoặc có lỗi| I["PEP từ chối an toàn"]
~~~

Lợi ích hiệu năng đến từ việc giảm **số ứng viên** và đôi khi giảm số phép nạp thuộc tính đắt đỏ. Tuy nhiên, nếu chỉ mục trả sai tập ứng viên, hệ thống có thể trả sai quyết định phân quyền — một lỗi nghiêm trọng hơn nhiều so với việc xử lý chậm.

## 3. Nguyên tắc bảo mật quan trọng nhất: không được bỏ sót rule có thể ảnh hưởng quyết định

Gọi:

- `P` là tập toàn bộ policy/rule hợp lệ cho một revision.
- `r` là một yêu cầu truy cập.
- `Candidates(r)` là tập ứng viên được chỉ mục trả về.
- `Applicable(p, r)` nghĩa là policy `p` có thể ảnh hưởng đến quyết định khi đánh giá yêu cầu `r`.

Để tối ưu mà vẫn giữ đúng ngữ nghĩa, cần đảm bảo:

~~~text
Với mọi p thuộc P và mọi request r:
    Nếu Applicable(p, r) thì p phải thuộc Candidates(r).

Nói cách khác:
    ApplicableRules(r) ⊆ Candidates(r)
~~~

**False positive** — lấy thừa rule không liên quan — thường chỉ làm tốn hiệu năng vì evaluator sẽ loại `NOT_APPLICABLE`. **False negative** — bỏ sót một rule có thể áp dụng — có thể đổi kết quả `DENY` thành `ALLOW` hoặc ngược lại.

### Ví dụ bỏ sót rule từ chối

~~~text
R1: PERMIT nếu role = invoice-approver
R2: DENY nếu invoice.createdBy = subject.id
R3: DENY nếu subject không thuộc tenant của invoice

Index chỉ lưu các rule với effect = PERMIT:
  invoice:approve -> [R1]

Alice có role invoice-approver, nhưng tự tạo invoice:
  R1 -> PERMIT
  R2 -> DENY (không được lấy ra)
  => Kết quả tối ưu sai: ALLOW
~~~

Nếu chính sách yêu cầu **deny-overrides**, phải đưa các rule `DENY` liên quan vào quá trình đánh giá. Không chỉ mục theo “các rule có thể cấp quyền” rồi bỏ qua rule giới hạn.

Tương tự, chỉ chọn các rule có action khớp tuyệt đối sẽ bỏ sót rule dạng “cấm mọi hành động khi tài khoản bị khóa”. Những rule này có target tổng quát và phải xuất hiện qua nhánh wildcard/guard chung hoặc một cơ chế bảo vệ độc lập được chứng minh tương đương.

### Quy tắc đối với `INDETERMINATE`

Rule có thể thất bại do không nạp được thuộc tính, policy lỗi hoặc ngữ nghĩa đánh giá không xác định. Trong các ngôn ngữ như XACML, trạng thái lỗi có thể ảnh hưởng đến combining algorithm. Vì vậy, **không tự coi rule có thể lỗi là không áp dụng** để thu nhỏ tập ứng viên.

PEP ở server chỉ cho phép khi có `ALLOW` hợp lệ theo policy và mọi nghĩa vụ bắt buộc đã được thực thi; `NOT_APPLICABLE` và `INDETERMINATE` không được mặc định trở thành `ALLOW`.

## 4. Những chiều (dimension) thường dùng để lập chỉ mục

| Chiều | Ví dụ giá trị | Tác dụng | Điều cần chú ý |
| --- | --- | --- | --- |
| **Action** | `report:read`, `report:export`, `member:assign_role` | Loại bỏ rule cho hành động khác | Giữ rule có action wildcard hoặc target tổng quát |
| **Resource type** | `invoice`, `report`, `document` | Hạn chế policy theo loại đối tượng | Loại tài nguyên phải do server xác minh |
| **Tenant scope** | `org-a`, `org-b`, `global` | Giảm rule theo phạm vi tổ chức | Không bỏ rule toàn cục; không tin tenant tự khai |
| **Subject/group/role** | `viewer`, `editor`, group ID | Tìm grant theo RBAC | Có kế thừa role, nhiều tenant, role bị thu hồi |
| **Resource ID / quan hệ** | `doc-42`, owner, ACL principal | Tăng tốc quyền cấp đối tượng | Tài nguyên/ACL biến đổi thường xuyên; cardinality cao |
| **Policy target tĩnh** | Loại action hoặc namespace cố định | Dễ chứng minh tập ứng viên đầy đủ | Target động cần evaluator tính thật |
| **Phiên bản policy** | `revision-23` hoặc `generation-104` | Tránh trộn rule từ hai bản phát hành | Chỉ mục phải được publish đồng bộ với revision |

**Ưu tiên lập chỉ mục những điều kiện có thể chứng minh bằng dữ liệu ổn định.** Chẳng hạn:

- Policy `report-export-only` có target tĩnh action = `report:export` và resource type = `report`: có thể đưa vào bucket tương ứng.
- Policy `account-disabled` áp dụng cho mọi action/resource: phải ở bucket wildcard hoặc guard bắt buộc.
- Rule ABAC “chỉ cho phép khi report có độ nhạy phù hợp, MFA vừa thực hiện và hạn mức chưa vượt” thường vẫn cần được **đánh giá động**, không thể an toàn loại bỏ chỉ vì một thuộc tính cache từ trước.

Một chỉ mục tốt không nhất thiết càng nhiều chiều càng tốt. Chỉ mục có quá nhiều khóa có thể tăng bộ nhớ, chi phí cập nhật và nguy cơ dùng giá trị thiếu chính xác.

## 5. Từ quét toàn bộ đến lập chỉ mục hai tầng

Một thiết kế đơn giản có thể chia:

1. **Bộ chọn ứng viên tĩnh**: dựa vào action, resource type và phạm vi policy đã được xác minh.
2. **Bộ đánh giá đầy đủ**: dựa vào subject, tenant, resource, context, role, ACL, status, MFA và combining algorithm.

~~~text
Policy bundle revision 23
  exact("report:read",   "report") -> [P3, P7]
  exact("report:export", "report") -> [P5, P9]
  exact("member:assign_role", "membership") -> [P12]
  wildcard("report", *)             -> [P2]
  wildcard(*, *)                    -> [P0, P1]

Request: report:export / report
  candidates = [P5, P9, P2, P0, P1]
  evaluator  = chạy target/condition thật và kết hợp quyết định
~~~

Ví dụ trên là sơ đồ khái niệm: không phải mọi hệ thống đều dùng đúng bốn bucket như vậy. Điểm quan trọng là các rule có scope rộng phải được trả về cùng rule cụ thể.

### Tránh suy đoán tenant hoặc loại tài nguyên từ request chưa được xác minh

Nếu client gửi `tenantId=org-a` nhưng ID tài nguyên thực tế thuộc `org-b`, chỉ mục theo tenant client có thể làm biến mất các guard của `org-b` hoặc chọn sai policy. Cần:

- Xác thực principal từ cookie/token đã được kiểm tra.
- Lấy resource thực tế bằng truy vấn có ràng buộc và xác minh thuộc tính tenant/type của nó.
- Xác định scope áp dụng của policy từ registry và dữ liệu server, không để client chọn policy revision hoặc role.
- Giữ kiểm tra cô lập tenant như một bất biến tại PEP/service/truy vấn dữ liệu.

Việc “không tìm thấy policy nào trong index” không được hiểu là mặc định cho phép.

## 6. Ví dụ TypeScript: chỉ mục theo action và resource type

Đoạn sau là ví dụ **giảng dạy**, minh họa cách duy trì tập ứng viên là **superset** của những rule có thể áp dụng. Mã không phải một PDP hoàn chỉnh hoặc implementation của XACML/OPA.

~~~ts
type Action = "report:read" | "report:export" | "member:assign_role";
type ResourceType = "report" | "membership";

type PolicyRule = {
  id: string;
  action?: Action;              // undefined = áp dụng mọi action
  resourceType?: ResourceType;  // undefined = áp dụng mọi loại
  // Target/condition động và effect được evaluator thực thi sau.
  effect: "PERMIT" | "DENY";
  evaluate: (facts: TrustedFacts) =>
    "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";
};

type TrustedFacts = {
  actorId: string;              // do server xác thực
  action: Action;
  resourceId: string;
  resourceType: ResourceType;  // xác minh từ resource
  tenantId: string;             // tenant thực của resource
  // Trong thực tế còn role, ACL, membership, MFA, trạng thái...
};

type PolicyIndex = {
  revision: string;
  byKey: ReadonlyMap<string, readonly PolicyRule[]>;
};

function key(action: string, resourceType: string): string {
  return JSON.stringify([action, resourceType]);
}

// Build từ một policy bundle bất biến đã được xác thực.
function buildIndex(
  revision: string,
  rules: readonly PolicyRule[]
): PolicyIndex {
  const buckets = new Map<string, PolicyRule[]>();

  for (const rule of rules) {
    const bucketKey = key(rule.action ?? "*", rule.resourceType ?? "*");
    const bucket = buckets.get(bucketKey) ?? [];
    bucket.push(rule);
    buckets.set(bucketKey, bucket);
  }

  return { revision, byKey: buckets };
}

function candidates(index: PolicyIndex, facts: TrustedFacts): PolicyRule[] {
  const selectors = [
    key(facts.action, facts.resourceType),
    key(facts.action, "*"),
    key("*", facts.resourceType),
    key("*", "*")
  ];

  // Set ngăn trùng rule khi nhiều selector dẫn về cùng rule.
  const found = new Map<string, PolicyRule>();
  for (const selector of selectors) {
    for (const rule of index.byKey.get(selector) ?? []) {
      found.set(rule.id, rule);
    }
  }
  return [...found.values()];
}

type Decision =
  | "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";

// Giản lược "deny-overrides" bảo thủ, không phải bảng
// xử lý Indeterminate đầy đủ của chuẩn XACML.
function combineForDemo(decisions: Decision[]): Decision {
  if (decisions.includes("DENY")) return "DENY";
  if (decisions.includes("INDETERMINATE")) return "INDETERMINATE";
  if (decisions.includes("PERMIT")) return "PERMIT";
  return "NOT_APPLICABLE";
}

function authorizeWithIndex(
  index: PolicyIndex,
  facts: TrustedFacts
): Decision {
  const rules = candidates(index, facts);
  // Không bỏ qua rule DENY và không tự suy "không có rule" = ALLOW.
  const results = rules.map(rule => {
    try {
      return rule.evaluate(facts);
    } catch {
      return "INDETERMINATE" as Decision;
    }
  });
  return combineForDemo(results);
}
~~~

### Vì sao ví dụ này giữ được rule wildcard?

Mỗi rule được lưu trong một bucket xác định bởi **target tĩnh** của nó: action cụ thể hoặc `*`, resource type cụ thể hoặc `*`. Với yêu cầu `report:export` trên resource `report`, hàm `candidates` lấy cả bốn tổ hợp:

~~~text
("report:export", "report")
("report:export", "*")
("*", "report")
("*", "*")
~~~

Như vậy, rule “tài khoản bị khóa thì từ chối mọi thao tác” vẫn xuất hiện trong bucket `("*", "*")`. Rule “cấm export khi thiếu MFA” có thể nằm trong bucket action cụ thể, còn rule `role=exporter` chỉ được đánh giá sau bước truy xuất ứng viên.

**Điều kiện tiên quyết:** mọi target được biểu diễn đúng bởi action/resource type tĩnh hoặc wildcard. Nếu policy engine hỗ trợ target phức tạp (nhiều action, biểu thức phủ định, phân cấp loại tài nguyên, rule kế thừa, ưu tiên theo thứ tự), không được dùng nguyên mẫu này nếu chưa mở rộng bộ xây chỉ mục để bảo toàn ngữ nghĩa.

**Đối với `first-applicable`**, không được tùy tiện đảo thứ tự rule bằng cách gom bucket vào `Map`. Hệ thống phải giữ thứ tự gốc theo policy và áp dụng combining algorithm đúng như khi không có chỉ mục. Ví dụ `deny-overrides` cũng cần xử lý `INDETERMINATE` theo ngôn ngữ policy thực tế.

### Chỉ mục nào vẫn chưa xử lý?

Mẫu trên chưa triển khai:

- Role hierarchy, grant theo user–tenant, quyền đối tượng và delegation.
- Policy set lồng nhau, obligations/advice, rule priority và ngữ nghĩa đầy đủ của lỗi.
- Phiên bản ACL, policy invalidation, dữ liệu phân tán hoặc quyền bị thu hồi.
- Truy vấn DB theo scope, truy xuất thuộc tính hiện hành và TOCTOU.

Các phần này là trách nhiệm của policy engine, data access layer và PEP. Mục tiêu của đoạn code là chỉ ra **cách lập chỉ mục an toàn theo target tĩnh**; không dùng riêng nó để cấp quyền trong production.

## 7. Lập chỉ mục theo tenant, user và resource

### 7.1. Chỉ mục policy theo tenant

Trong một hệ thống multi-tenant, có thể tách tập rule thành:

~~~text
globalPolicyIndex:
  các guard bắt buộc và chính sách dùng chung

tenantPolicyIndex[org-a]:
  các rule thuộc org-a

tenantPolicyIndex[org-b]:
  các rule thuộc org-b

CandidateRules(request):
  globalPolicyIndex + tenantPolicyIndex[verifiedResourceTenant]
~~~

Phải chứng minh rằng các policy áp dụng cho nhiều tenant hoặc có quan hệ chia sẻ liên tenant vẫn được xét. Không bỏ rule global nhằm tăng tốc. Một `tenant-admin` ở `org-a` không tự động có quyền ở `org-b` dù tên role giống nhau.

Nếu tenant có policy override, cần xác định và kiểm thử rõ thứ tự ưu tiên, inheritance và combining algorithm giữa lớp global, tenant và resource. Lập chỉ mục chỉ thay đổi **cách tìm rule**, không được âm thầm thay đổi quyền ưu tiên.

### 7.2. Chỉ mục membership và role assignments

Một vấn đề khác là nạp tập role hiệu lực nhanh:

~~~text
subject_id + tenant_id -> role assignments hiện tại
role_id                -> permissions và role kế thừa
action                 -> danh sách permission/role liên quan
~~~

Các chỉ mục database phù hợp có thể giảm thời gian JOIN, nhưng luôn phải:

- Xác minh trạng thái tài khoản và membership hiện hành.
- Hỗ trợ thu hồi role và vô hiệu hóa bản sao quyền cũ.
- Tính closure của role hierarchy đúng khi role cha/con thay đổi.
- Không gộp role từ tenant A vào ngữ cảnh tenant B.
- Bảo vệ các điều kiện động như hạn mức, MFA, trạng thái tài nguyên.

Các cấu trúc precompute như `effective_permissions(user, tenant)` chỉ nên sử dụng nếu có chiến lược cập nhật và độ trễ thu hồi rõ ràng. Với hành động nhạy cảm, cần kiểm tra phiên bản quyền/nguồn tin cậy thay vì chỉ tin một snapshot quyền cũ.

### 7.3. Index ACL và quan hệ cấp đối tượng

Nếu sản phẩm cho phép chia sẻ tài liệu, tìm user nào được xem resource nào có thể cần bảng quan hệ hoặc hệ thống phân quyền theo quan hệ (*relationship-based authorization*):

~~~text
ACL(resource_id, principal_id, relation, tenant_id)

Ví dụ chỉ mục dữ liệu:
  (resource_id, principal_id, relation)
  (principal_id, relation, tenant_id)
~~~

Lựa chọn chỉ mục thật phụ thuộc mô hình dữ liệu, truy vấn và DBMS. Không nên tạo mọi tổ hợp chỉ mục: mỗi chỉ mục có chi phí bộ nhớ, ghi và cập nhật. Với quyền theo nhóm lồng nhau hoặc quan hệ ủy quyền nhiều cấp, phải tính đúng **quan hệ bắc cầu** và các điều kiện khác; tra cứu đúng một dòng ACL trực tiếp có thể chưa đủ.

## 8. Vòng đời của policy index

### 8.1. Xây dựng từ một revision bất biến

Policy thường được triển khai theo phiên bản. Để tránh request thấy nửa bản cũ và nửa bản mới, nên:

1. Nhận **policy bundle bất biến** với revision ID và hash/chữ ký nếu kiến trúc yêu cầu.
2. Parse, validate, biên dịch và **xây chỉ mục mới** ngoài đường xử lý request.
3. Chạy smoke tests và regression cases trọng yếu trên chỉ mục mới.
4. Publish **một snapshot mới** gồm policy bundle, index, combining algorithm, metadata phiên bản.
5. Hoán đổi con trỏ active bằng cơ chế nguyên tử đối với từng phạm vi; request dùng nhất quán một snapshot.
6. Ngừng dùng chỉ mục và decision cache của revision cũ theo chính sách triển khai và an toàn.

~~~mermaid
sequenceDiagram
    participant O as Policy Control
    participant B as Bundle/Registry
    participant I as Index Builder
    participant P as PDP/PEP
    O->>B: Chọn revision mới
    B-->>I: Immutable bundle
    I->>I: Validate + build + kiểm thử
    I-->>O: Snapshot hợp lệ (revision, index)
    O->>P: Publish generation mới
    P->>P: Atomic swap snapshot
    P-->>O: Xác nhận revision đang dùng
    P->>P: Bỏ cache quyết định revision cũ
~~~

**Không sửa trực tiếp cấu trúc chỉ mục đang được nhiều request đọc** nếu cơ chế đồng bộ không bảo đảm nhất quán. Kỹ thuật snapshot bất biến giúp giảm lỗi đọc trạng thái giữa chừng và tạo điều kiện rollback có kiểm soát.

### 8.2. Cập nhật role/ACL không đồng nghĩa cập nhật policy index

Chỉ mục **policy definition** có thể vẫn hợp lệ khi role assignment hoặc ACL của một user đổi, nhưng **dữ liệu quyền hiệu lực** và decision cache phải được cập nhật. Ngược lại, đổi target, effect hoặc combining algorithm của một rule thường đòi hỏi xây index mới.

Ví dụ:

| Thay đổi | Policy index | Dữ liệu quyền / decision cache |
| --- | --- | --- |
| Thu hồi `editor` của một user | Có thể giữ nguyên bundle index | Phải đánh giá lại role, vô hiệu quyết định cũ |
| Thêm policy mới `invoice:approve` | Cần rebuild/switch index tương ứng | Vô hiệu quyết định bị ảnh hưởng |
| Thay combining algorithm | Phải cập nhật snapshot và cách kết hợp | Không dùng lại kết quả cũ trái ngữ nghĩa |
| Xóa membership tenant | Policy index thường không đổi | Quyền theo tenant phải bị thu hồi |
| Đổi owner/ACL tài liệu | Không nhất thiết rebuild policy bundle | Phải cập nhật ACL/quan hệ và các cache liên quan |
| Thay trạng thái resource thành `locked` | Có thể giữ rule target tĩnh | Phải đánh giá lại trạng thái động |

### 8.3. Rollback và độ trễ lan truyền

Rollback policy là **phát hành lại một snapshot có kiểm chứng**, không chỉ sửa tên phiên bản trong registry. Nếu một vài instance vẫn dùng revision lỗi, việc đã có index mới ở control plane **chưa bảo đảm** quyền truy cập an toàn.

Với các hành động rủi ro cao, có thể cần chặn tạm request tại instance chưa đồng bộ, kiểm tra generation hiện hành từ nguồn đủ nhất quán hoặc loại instance ra khỏi đường phục vụ. Event invalidation giúp tăng tốc nhưng không nên là tuyến phòng thủ duy nhất khi yêu cầu thu hồi quyền có hiệu lực gần như ngay lập tức.

### 8.4. Fail closed khi index không khả dụng

Nếu chỉ mục bị hỏng, snapshot sai chữ ký, policy bundle không tương thích hoặc không thể xác nhận revision hiện hành:

- Không trả `PERMIT` dựa trên tập ứng viên rỗng hoặc không đầy đủ.
- Nếu khả thi, dùng **fallback quét toàn bộ policy snapshot đã xác thực, nhất quán** để bảo toàn quyết định (đổi lại latency lớn hơn).
- Nếu fallback không thể đảm bảo đúng ngữ nghĩa, **từ chối hành động nhạy cảm** và báo lỗi hệ thống.
- Ghi metric, audit và cảnh báo để điều tra; tránh ghi token, cookie hoặc dữ liệu nhạy cảm vào log.

**Fail open vì mục tiêu hiệu năng** có thể biến sự cố của thành phần tối ưu hóa thành bypass phân quyền.

## 9. Chỉ mục và combining algorithm

Sự tương tác giữa indexing và cách kết hợp quyết định là nơi dễ phát sinh lỗi bảo mật.

| Combining algorithm | Lưu ý khi lập chỉ mục |
| --- | --- |
| **Deny-overrides** | Không được bỏ các rule có thể `DENY`, kể cả rule global và wildcard |
| **Permit-overrides** | Không được bỏ rule có thể `PERMIT`; các ràng buộc bắt buộc nên ở lớp không thể bị bypass |
| **First-applicable** | Phải bảo toàn **thứ tự** policy/rule, không được đảo thứ tự vì bucket hoặc hash map |
| **Only-one-applicable** | Phải phát hiện policy target chồng lấn, không được tự chọn một ứng viên rồi bỏ ứng viên khác |
| **Các biến thể XACML** | Cần giữ đúng xử lý `Indeterminate`, policy target, obligations và ngữ nghĩa của phiên bản engine |

Ví dụ, nếu index trả [R3, R1, R2] nhưng policy gốc sắp [R1, R2, R3] và thuật toán là `first-applicable`, kết quả có thể thay đổi. Bộ kết hợp phải khôi phục thứ tự gốc hoặc cấu trúc chỉ mục phải giữ thứ tự theo policy AST.

Đối với `deny-overrides`, không nên tối ưu bằng cách “chỉ chạy role grant trước, nếu có `PERMIT` thì dừng” — vì rule `DENY` có thể nằm ở bucket khác.

## 10. Đo hiệu năng đúng cách

### 10.1. Phân rã latency

Một request phân quyền có thể tốn thời gian tại nhiều bước:

~~~text
T_total = T_identity
        + T_resource_lookup
        + T_attribute_fetch
        + T_index_lookup
        + T_policy_evaluation
        + T_network / orchestration
~~~

Đây là **mô hình phân rã** để quan sát, không phải công thức thời gian chính xác khi các bước chạy song song. Lập chỉ mục có thể giảm `T_policy_evaluation` nhưng tăng `T_index_lookup`, bộ nhớ và chi phí cập nhật. Nếu nút thắt lớn nhất là lấy ACL từ DB hoặc gọi service từ xa, tối ưu rule lookup có thể không thay đổi đáng kể latency đầu-cuối.

### 10.2. Chỉ số nên theo dõi

| Chỉ số | Vì sao quan trọng |
| --- | --- |
| **p50/p95/p99 end-to-end authorization latency** | Phản ánh người dùng và request chậm bất thường |
| **Candidate count / evaluated rule count** | Đo mức giảm không gian tìm kiếm |
| **Lookup latency và evaluation latency** | Phân biệt chi phí index với chi phí thực thi rule |
| **Index size / memory footprint** | Đo chi phí sử dụng RAM, GC và khả năng mở rộng |
| **Index build/rebuild time** | Đánh giá tác động đến deploy và rollback |
| **Policy update propagation lag** | Đo thời gian các PDP/PEP cùng áp dụng revision |
| **Decision mismatch rate** | Chỉ số bảo mật: kết quả có index khác evaluator chuẩn |
| **Denied/indeterminate rate** | Phát hiện lỗi policy hoặc thuộc tính thiếu |
| **Latency theo tenant/action/resource type** | Nhận biết tenant lớn, key phân bố lệch hoặc truy vấn đắt |

**Đừng chỉ dùng throughput để kết luận chỉ mục an toàn.** Index nhanh nhưng bỏ rule `DENY` có thể làm benchmark tốt hơn trong khi tạo lỗ hổng nghiêm trọng.

### 10.3. Độ phức tạp và giới hạn

Quét N rule thường có chi phí tìm ứng viên cỡ `O(N)` mỗi request. Với bảng băm theo khóa tĩnh, tìm bucket có thể gần `O(1)` trung bình cộng với chi phí đọc và đánh giá K ứng viên, tức xấp xỉ `O(K)`. Tuy nhiên:

- Rule wildcard/global có thể làm K lớn gần N.
- Các điều kiện ABAC phức tạp và truy vấn thuộc tính có thể vẫn chiếm phần lớn chi phí.
- Chỉ mục nhiều chiều tạo thêm chi phí build, update và bộ nhớ.
- Cơ chế truy cập dữ liệu phân tán và độ trễ mạng không được mô tả đầy đủ bởi `O(...)`.

Đây là phân tích định tính để chọn thiết kế, không phải cam kết latency. Cần benchmark trên workload và đặc điểm phân bố thực tế.

### 10.4. Kịch bản benchmark tối thiểu

1. **Cold start:** từ lúc process khởi động đến khi index được build và sẵn sàng.
2. **Warm steady state:** nhiều request lặp theo phân bố action/resource thực tế.
3. **Worst-case wildcard:** request chạm nhiều rule global hoặc wildcard.
4. **Tenant lệch lớn:** một tenant có nhiều policy hơn các tenant khác.
5. **Update burst:** liên tục cập nhật policy, role, ACL và đo rebuild/invalidation.
6. **Concurrent requests:** lưu lượng cao trong lúc publish revision mới.
7. **Dependency failure:** DB policy/attribute store, registry hoặc cache bị lỗi.
8. **Negative-heavy workload:** nhiều request bị `DENY` để bảo đảm tối ưu không thiên về `PERMIT`.

Trong mỗi kịch bản, đo **cả tốc độ lẫn tính tương đương quyết định** của phiên bản có và không có chỉ mục.

## 11. Kiểm thử tính đúng đắn của policy index

### 11.1. Differential testing với evaluator tham chiếu

Chiến lược quan trọng nhất: chạy cùng một tập request qua **bộ quét đầy đủ** và **bộ đánh giá có index**:

~~~text
DecisionWithoutIndex(request, policyRevision)
    == DecisionWithIndex(request, samePolicyRevision)
~~~

Phải so sánh không chỉ chuỗi quyết định nếu engine trả thêm **obligations, advice, attributes hoặc lý do ảnh hưởng đến việc thực thi**. Cần giữ đúng phiên bản policy, dữ liệu quyền, thời điểm và ngữ cảnh cho cả hai lần đánh giá; nếu dữ liệu thay đổi giữa hai lần thì phép so sánh không còn có ý nghĩa.

### 11.2. Ma trận test

| Trường hợp | Điều cần chứng minh |
| --- | --- |
| Rule `PERMIT` có action/type cụ thể | Index tìm đủ rule được cấp phép hợp lệ |
| Rule `DENY` có action/type cụ thể | Index không làm mất ràng buộc từ chối |
| Rule `DENY` wildcard | Rule global vẫn chặn khi cần |
| Không có rule phù hợp | Kết quả `NOT_APPLICABLE` và PEP từ chối |
| Lỗi nạp thuộc tính | Không chuyển `INDETERMINATE` thành `PERMIT` |
| `first-applicable` có rule chồng lấn | Giữ đúng thứ tự và kết quả |
| `only-one-applicable` có hai policy khớp | Không bỏ sót policy khiến mất khả năng phát hiện chồng lấn |
| Cấp role trong `org-a`, truy cập `org-b` | Tenant isolation không thay đổi |
| Thu hồi role, ACL hoặc membership | Không tái sử dụng `ALLOW` từ dữ liệu cũ |
| Policy revision mới / rollback | Không trộn rule giữa hai revision |
| Batch API, export job, WebSocket | Điểm thực thi vẫn kiểm tra quyền đúng thời điểm |
| Index không khả dụng hoặc sai hash | Fallback an toàn hoặc từ chối, không tự cho phép |

### 11.3. Ví dụ kiểm thử property-based đơn giản

Mẫu TypeScript dưới đây mô tả ý tưởng; `generateTrustedFacts` và `makePolicyBundle` là helper test giả định, evaluator đầy đủ cần được triển khai độc lập với logic indexing.

~~~ts
import { describe, it, expect } from "vitest";

describe("policy index preserves decisions", () => {
  it("matches a full-scan evaluator for representative requests", () => {
    const bundle = makePolicyBundle(); // Immutable test revision
    const index = buildIndex(bundle.revision, bundle.rules);

    for (const facts of generateTrustedFacts(500)) {
      // Full scan chỉ là oracle khi giữ nguyên policy semantics,
      // bao gồm target, thứ tự, errors và combining algorithm.
      const full = evaluateAllRules(bundle.rules, facts);
      const indexed = authorizeWithIndex(index, facts);

      expect(indexed).toEqual(full);
    }
  });

  it("does not skip a wildcard tenant-deny rule", () => {
    const bundle = makePolicyBundleWithGlobalTenantDeny();
    const index = buildIndex(bundle.revision, bundle.rules);
    const facts = makeCrossTenantReportExportRequest();

    expect(authorizeWithIndex(index, facts)).toBe("DENY");
  });

  it("fails safely when no rule grants an action", () => {
    const index = buildIndex("test-revision", []);
    const facts = makeReportReadRequest();

    // PDP trả NOT_APPLICABLE, còn PEP phải từ chối.
    expect(authorizeWithIndex(index, facts)).toBe("NOT_APPLICABLE");
    expect(pepMayProceed(authorizeWithIndex(index, facts))).toBe(false);
  });
});
~~~

Đoạn test trên chỉ so sánh thuật toán giảng dạy `combineForDemo`. Với policy engine thật, test phải dùng **evaluator tham chiếu độc lập**, giữ đúng policy hierarchy và so sánh cả obligations. Sinh thêm dữ liệu biên: missing attribute, wildcard, nhiều role, tenant lồng nhau, object ACL, rule ưu tiên, cập nhật quyền đồng thời và cache stale.

### 11.4. Metamorphic tests

Một số thuộc tính dễ kiểm tra:

- Thêm rule không liên quan không được thay đổi quyết định của request hiện tại.
- Chỉ thay **phương pháp chọn ứng viên**, giữ nguyên policy revision và facts thì kết quả phải giữ nguyên.
- Chuyển tài nguyên sang tenant không được phép không được biến `DENY` thành `PERMIT` do index sai scope.
- Khi thay rule `DENY` wildcard, mọi action liên quan đều phải chịu tác động mà evaluator tham chiếu xác định.
- Rollback về revision an toàn phải loại bỏ khả năng dùng kết quả được tính theo revision lỗi.

## 12. Sai lầm thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ lập index các rule có effect `PERMIT` | Bỏ sót deny-overrides, gây leo thang quyền | Lấy đủ rule liên quan, cả `PERMIT` và `DENY` |
| Không có bucket wildcard/global | Bỏ guard khóa tài khoản, tenant, MFA | Thêm candidate cho target tổng quát |
| Dùng tenant client tự khai để chọn policy | Chọn sai scope, tiềm ẩn cross-tenant bypass | Lấy tenant thực và membership tại server |
| Đánh giá `ALLOW` ngay từ kết quả index | Nhầm retrieval với authorization | Luôn chạy evaluator trên fact hiện hành |
| Đảo thứ tự rule với `first-applicable` | Thay đổi quyền theo thứ tự tra cứu | Bảo toàn thứ tự chính sách |
| Cache chỉ mục không kèm revision | Trộn rule giữa các phiên bản | Snapshot bất biến và atomic swap |
| Quên invalidation khi đổi role/ACL | Quyền cũ tiếp tục có hiệu lực | Version hóa dữ liệu quyền và cache quyết định |
| Dùng replica trễ cho revocation nhạy cảm | Quyết định dựa trên dữ liệu đã cũ | Đọc nguồn nhất quán đủ mạnh hoặc chặn an toàn |
| Lỗi index thì trả `ALLOW` | Tối ưu hóa trở thành bypass bảo mật | Full-scan fallback được xác thực hoặc fail closed |
| Chỉ benchmark độ trễ lookup | Không thấy chi phí DB, index build, bộ nhớ và lỗi quyết định | Đo đầu-cuối, tính đúng đắn và chi phí vận hành |

## 13. Bài tập tình huống

Một nền tảng có:

- 500 tenant với hàng chục nghìn policy rule, trong đó có rule toàn cục `DENY` khi tài khoản bị khóa.
- Rule `PERMIT` cho `report:export` khi có role `exporter`.
- Rule `DENY` với `report:export` nếu người dùng không thuộc tenant thực của báo cáo.
- Rule `DENY` cho export nếu thiếu MFA gần đây hoặc report thuộc danh mục dữ liệu đặc biệt.
- Một số role và ACL vừa thay đổi trong khi các phiên JWT vẫn còn hạn.

Đội kỹ thuật xây chỉ mục chỉ theo khóa `action + role` và chỉ lưu rule có effect `PERMIT`. Benchmark cho thấy số rule được chạy giảm mạnh, nhưng một user vừa bị loại khỏi tenant vẫn có thể export bằng token cũ.

Hãy trả lời:

1. Chỉ mục đang vi phạm điều kiện **candidate superset** nào?
2. Những rule `DENY`/wildcard/tenant/ABAC nào đã bị bỏ sót?
3. Thiết kế lại bộ chọn ứng viên theo action, resource type, policy scope và rule global. Yếu tố nào phải để evaluator quyết định động?
4. Cần xử lý thế nào khi role, ACL hoặc membership thay đổi mà policy definition không đổi?
5. Đề xuất cách triển khai revision mới an toàn trên nhiều PDP/PEP và phương án rollback.
6. Hãy liệt kê tối thiểu sáu ca kiểm thử để chứng minh không có bypass trước/sau khi bật chỉ mục.
7. Bạn sẽ đo metric nào để chứng minh việc tối ưu đáng giá mà không đánh đổi tính chính xác?

**Gợi ý đối chiếu:** index chỉ lấy grant đã làm mất rule cấm; cần giữ cả rule cụ thể và guard global/wildcard, kiểm tra tenant thực, MFA và trạng thái report bằng dữ liệu đáng tin cậy. Role/ACL và membership thay đổi đòi hỏi dữ liệu hiện hành và invalidation riêng, không thể chỉ rebuild bundle index. Cần differential testing với evaluator full-scan, kiểm tra các `DENY` và lỗi, đo p95/p99, candidate count, memory, build/update cost và propagation lag.

## 14. Ghi nhớ

**Policy indexing là một tối ưu hóa cho quá trình tìm chính sách, không phải cơ chế cấp quyền mới.** Tập ứng viên phải chứa **mọi rule có thể ảnh hưởng đến quyết định**, bao gồm rule từ chối, rule wildcard, chính sách cấp tenant và guard bắt buộc.

Muốn tăng tốc an toàn, hãy tách **candidate retrieval** khỏi **policy evaluation**, dùng nguồn thuộc tính tin cậy, bảo toàn combining algorithm và obligations, version hóa snapshot, xử lý quyền thay đổi đúng thời điểm, đo hiệu năng đầu-cuối và kiểm thử kết quả có index luôn tương đương evaluator tham chiếu. Một lần `ALLOW` sai do rule bị bỏ sót không thể được bù đắp bằng latency thấp hơn.
