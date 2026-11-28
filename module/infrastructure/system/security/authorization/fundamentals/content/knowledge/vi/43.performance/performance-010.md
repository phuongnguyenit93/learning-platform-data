# Performance không làm yếu policy

Một API có thể phải kiểm tra quyền trước hàng nghìn yêu cầu mỗi giây. Nếu mỗi lần kiểm quyền đều truy vấn cơ sở dữ liệu, gọi dịch vụ policy và tải toàn bộ tài nguyên, độ trễ có thể tăng mạnh. Tuy nhiên, **cải thiện performance không được biến một yêu cầu đáng lẽ bị từ chối thành được phép**.

Trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, phân quyền được quyết định từ **chủ thể (subject), hành động (action), tài nguyên (resource) và ngữ cảnh (context)**. RBAC xác định quyền theo vai trò, ABAC xét thuộc tính, quyền cấp đối tượng xét từng bản ghi và kiểm tra tenant ngăn truy cập chéo khách hàng. Tối ưu hiệu năng phải giữ nguyên các ranh giới này ở server, kể cả khi giảm số lần đọc dữ liệu, tái sử dụng kết quả hoặc chuyển logic xuống database.

Bài học đặt câu hỏi thực tế: **Làm thế nào để kiểm quyền nhanh hơn, nhưng mọi quyết định Allow/Deny vẫn đúng, có thể thu hồi và có thể kiểm toán?**

## 1. Xác định các bất biến an toàn trước khi tối ưu

Trước khi đo thời gian, phải viết ra điều gì **không được thay đổi** dù áp dụng cache, batch hay truy vấn tối ưu.

| Bất biến | Ý nghĩa khi vận hành |
| --- | --- |
| **Complete mediation** | Mọi đường thực hiện thao tác được bảo vệ đều phải đi qua điểm thực thi phân quyền (PEP), kể cả API, job nền, export và thao tác hàng loạt. |
| **Default deny** | Không tìm được policy Allow phù hợp, thiếu dữ liệu thiết yếu hoặc không đánh giá được quyền thì không được thực hiện hành động. |
| **Định danh tin cậy** | Principal lấy từ credential/session đã xác minh. Header/body do client tự khai không được thay thế quá trình xác thực. |
| **Đúng chủ thể – hành động – tài nguyên – ngữ cảnh** | `document:read` không đồng nghĩa `document:delete`; quyền trên tài liệu A không tự áp dụng sang B. |
| **Cách ly tenant** | Vai trò và membership phải có phạm vi tenant; điều kiện tenant áp dụng cả khi truy vấn, cập nhật và tổng hợp dữ liệu. |
| **Có quy tắc thu hồi** | Khi role, ACL, trạng thái tài khoản hoặc policy thay đổi, thời gian một quyền cũ còn hiệu lực phải được quy định và thực thi. |
| **Tôn trọng thuật toán kết hợp policy** | Ví dụ hệ thống chọn `deny-overrides` thì một policy Deny khớp vẫn thắng các Allow; không thể trả Allow chỉ vì tìm được một policy sớm. |
| **Có bằng chứng kiểm tra** | Thay đổi tối ưu cần test correctness và test các trường hợp vượt quyền, không chỉ benchmark thời gian. |

Điều quan trọng là **ngữ nghĩa quyết định phải được xác định trước**. Nếu chính sách yêu cầu thu hồi quyền có hiệu lực ngay, một cache Allow sống thêm 60 giây là sai, cho dù tỷ lệ cache hit rất cao. Nếu chính sách chấp nhận độ trễ thu hồi tối đa được quy định, cache chỉ hợp lệ khi thực sự đáp ứng giới hạn đó và các cơ chế bảo vệ bổ sung.

Cần phân biệt: **authentication** xác minh danh tính/credential; **authorization** kiểm quyền đối với hành động và tài nguyên. Cache kết quả xác thực không tự cho phép bỏ qua đánh giá quyền hiện hành.

## 2. Performance của phân quyền thường chậm ở đâu?

Một quyết định phân quyền có thể cần nhiều công đoạn:

~~~mermaid
flowchart LR
    A["Request"] --> B["PEP tại server"]
    B --> C["Xác thực credential"]
    C --> D["Nạp membership,<br/>role, policy"]
    D --> E["Nạp tài nguyên,<br/>ACL, context"]
    E --> F["PDP đánh giá chính sách"]
    F --> G{"Allow?"}
    G -->|Có| H["Thực hiện thao tác<br/>trong phạm vi được phép"]
    G -->|Không| I["Từ chối"]
~~~

Chi phí thường đến từ những nguyên nhân sau:

1. **N+1 queries:** Một danh sách 100 tài liệu gọi 100 lần kiểm tra membership và 100 lần đọc ACL, thay vì truy vấn theo tập.
2. **Remote PDP latency:** Mỗi lần gọi dịch vụ quyết định quyền phải trả chi phí mạng, TLS, serialization, timeout và queue.
3. **Policy evaluation lặp lại:** Policy DSL được parse/compile lại cho mỗi request; lặp đi lặp lại việc tìm role inheritance hoặc action group.
4. **Thiếu index:** Truy vấn membership/ACL theo `(tenant_id, subject_id, resource_id)` phải quét nhiều hàng.
5. **Kiểm tra sau khi lấy quá nhiều dữ liệu:** API truy xuất mọi bản ghi rồi lọc ở tầng ứng dụng; vừa tốn tài nguyên vừa dễ rò rỉ count, pagination hoặc dữ liệu tạm.
6. **I/O và logging:** Ghi log đồng bộ cho mọi phép match, tải claims/attributes quá lớn hoặc gọi nhiều dịch vụ khi thuộc tính có thể lấy cùng một lượt.

Đừng mặc định policy engine là nút thắt. Trước khi thay đổi, tách đo thời gian xác thực, truy vấn membership, truy vấn tài nguyên, đánh giá chính sách, đi lại mạng và thao tác nghiệp vụ. Đường tối ưu đúng phụ thuộc thành phần chiếm p95/p99 lớn nhất.

## 3. Cách ưu tiên tối ưu mà vẫn giữ nguyên policy

Một trình tự thường an toàn là:

1. **Giữ kiểm quyền tại server**, dùng cùng bộ action canonical và cùng semantics policy trên mọi endpoint.
2. **Giảm I/O không cần thiết:** Chỉ lấy thuộc tính phục vụ quyết định; chọn index phù hợp; gom truy vấn membership và ACL.
3. **Tái sử dụng dữ liệu đáng tin trong phạm vi một request:** Tránh tải cùng role/policy hai lần khi dữ liệu không thay đổi trong request.
4. **Biên dịch/cấu trúc policy một lần theo phiên bản:** Parse DSL, chuẩn hóa action group và lập index theo role/action/resource type khi policy được publish.
5. **Áp dụng kiểm tra theo tập và ở database:** Lọc bản ghi theo tenant và các điều kiện quyền được chứng minh tương đương với policy.
6. **Chỉ cache xuyên request khi xác định được tính đúng, độ mới, invalidation và trường hợp không được cache.**
7. **Đo lại cả hiệu năng lẫn kết quả Allow/Deny** dưới thay đổi quyền đồng thời, lỗi hạ tầng và tải lớn.

Không nên bắt đầu bằng cách bỏ qua phân quyền ở endpoint đọc, đưa `isAdmin` của frontend vào quyết định, hoặc giữ Allow trong cache vô thời hạn. Những cách này làm thay đổi hành vi bảo mật chứ không chỉ giảm thời gian thực thi.

## 4. Batch authorization và kiểm tra theo tập

### 4.1. Tránh N+1 khi liệt kê bản ghi

Giả sử người dùng truy cập `GET /tenants/t1/documents` và hệ thống tìm được 200 tài liệu. Cách đơn giản nhưng tốn kém:

~~~ts
// Minh họa anti-pattern: mỗi tài liệu lại truy vấn quyền riêng.
const documents = await documentRepository.listAllByTenant(tenantId);

const visible = [];
for (const document of documents) {
  const membership = await membershipRepository.find(
    principal.id,
    tenantId
  );
  const canRead = await authorizationService.canRead(
    principal,
    membership,
    document
  );
  if (canRead) visible.push(document);
}
~~~

Membership giống nhau bị lấy 200 lần; việc đánh giá từng object có thể làm hàng trăm lượt đi database. Có thể cải thiện bằng cách lấy membership một lần và batch input cho PDP:

~~~ts
const membership = await membershipRepository.findActive({
  subjectId: principal.id,
  tenantId,
});

if (!membership) return []; // Không có membership thì không có dữ liệu.

// Tài nguyên vẫn được ràng buộc tenant từ lúc truy vấn.
const candidates = await documentRepository.listByTenant(tenantId);

const decisions = await authorizationService.evaluateBatch(
  candidates.map((document) => ({
    principal,
    membership,
    action: "document:read",
    resource: document,
    context: { tenantId },
  }))
);

// Mỗi kết quả phải gắn đúng resource tương ứng, không ghép lệch thứ tự.
const visible = candidates.filter(
  (document) => decisions.byResourceId[document.id] === "allow"
);
~~~

`evaluateBatch` là API minh họa: một lần gọi có thể trả nhiều quyết định nhưng **không được chỉ kiểm một quyết định rồi áp cho cả lô**, trừ khi chứng minh các tài nguyên có cùng mọi thuộc tính liên quan đến policy. Bản ghi A do người dùng sở hữu không chứng minh người đó được đọc bản ghi B.

Với danh sách lớn, tải toàn bộ candidates rồi lọc trong ứng dụng vẫn có thể rất tốn bộ nhớ, lộ metadata hoặc làm phân trang sai. Phương án tốt hơn thường là dịch phần điều kiện quyền phù hợp xuống truy vấn database.

### 4.2. Predicate phân quyền tại tầng truy vấn

Nếu policy của hệ thống là “thành viên còn hiệu lực của tenant được đọc tài liệu thuộc tenant khi tài liệu không bị hạn chế hoặc người dùng là chủ sở hữu”, có thể biểu diễn một phần trong truy vấn:

~~~sql
-- Ví dụ minh họa: params phải bind, tuyệt đối không nối chuỗi từ client.
SELECT d.id, d.title, d.owner_id
FROM documents AS d
WHERE d.tenant_id = :tenant_id
  AND (
    d.visibility = 'tenant'
    OR d.owner_id = :subject_id
  )
ORDER BY d.created_at DESC, d.id DESC
LIMIT :page_size;
~~~

Trước khi chạy câu SQL trên, hệ thống vẫn phải xác thực principal và kiểm membership hiện hành của `subject_id` trong `tenant_id`, cùng các điều kiện bổ sung theo chính sách. Nếu membership cho phép nhiều phạm vi, role quyết định khả năng đọc từng tài liệu hoặc có explicit deny, predicate phải biểu diễn **đầy đủ và tương đương** các điều kiện đó. SQL ví dụ không phải policy chung cho mọi ứng dụng.

Các nguyên tắc khi push down authorization:

- Đưa `tenant_id` vào **WHERE/JOIN và điều kiện UPDATE/DELETE**; không chỉ lọc kết quả sau khi lấy.
- Dùng bind parameters; định danh principal do server lấy từ phiên/token đã xác minh.
- Chỉ push down điều kiện ABAC/ACL có thể biểu diễn chính xác; nếu không chứng minh tương đương, giữ kiểm tra ở PDP hoặc xây dựng predicate tương đương có kiểm thử.
- Tính `COUNT`, tổng hợp, phân trang và con trỏ (cursor) trên **tập đã được phép xem**, tránh lộ số bản ghi của tenant khác hoặc gây trang thiếu dữ liệu.
- Với một truy vấn nối nhiều bảng, mọi cạnh JOIN cần giữ đúng khóa tenant/owner/ACL; một JOIN thiếu tenant predicate có thể làm lộ bản ghi dù WHERE chính có tenant.
- Kiểm tra riêng các API tìm kiếm, báo cáo, export và xử lý hàng loạt. Các đường này thường chứa truy vấn khác endpoint xem chi tiết.

### 4.3. Index phục vụ kiểm quyền

Những index hữu ích phải dựa trên truy vấn thực tế, ví dụ:

~~~sql
-- Ví dụ, cú pháp có thể cần điều chỉnh theo DBMS.
CREATE INDEX idx_memberships_tenant_subject_status
  ON memberships (tenant_id, subject_id, status);

CREATE INDEX idx_documents_tenant_owner
  ON documents (tenant_id, owner_id);

CREATE INDEX idx_acl_tenant_resource_subject
  ON resource_acl (tenant_id, resource_id, subject_id);
~~~

Index tăng tốc đọc điều kiện nhưng làm tăng chi phí ghi và dung lượng lưu trữ. Xem execution plan, selectivity, cardinality và đo kết quả với dữ liệu đại diện trước khi thêm. Index không làm một predicate thiếu điều kiện tenant trở nên an toàn.

## 5. Cache quyết định: đúng khóa, đúng thời hạn, đúng invalidation

Cache phân quyền có ít nhất hai loại cần phân biệt:

- **Cache dữ liệu policy/thuộc tính:** Lưu phiên bản policy đã parse, role definitions, action groups hoặc metadata tài nguyên. Mỗi lần quyết định vẫn áp đầy đủ chính sách lên request hiện hành.
- **Cache kết quả quyết định:** Lưu `Allow/Deny` cho một tổ hợp subject/action/resource/context. Tiết kiệm nhiều hơn nhưng khó giữ đúng khi quyền thay đổi.

### 5.1. Không tạo cache key quá rộng

**Sai:**

~~~ts
// Sai: một kết quả áp cho mọi tài nguyên và tenant.
const key = principal.id + ":" + action;
~~~

Nếu người dùng được `document:read` trên tài liệu của tenant A, key này có thể tái sử dụng Allow cho tài liệu tenant B. Ngay cả trong một tenant, quyền xem tài liệu có thể phụ thuộc chủ sở hữu, trạng thái, nhãn bảo mật hoặc ACL riêng.

Các yếu tố **có thể** ảnh hưởng cache key và tính hợp lệ:

| Thành phần | Câu hỏi phải trả lời |
| --- | --- |
| Identity | Có cần cả `issuer + subject` để tránh trùng `sub` giữa các issuer? |
| Tenant | Membership và tài nguyên đang thuộc tenant nào? |
| Action | Có phân biệt `read`, `export`, `approve`, `delete`? |
| Resource | ID, loại tài nguyên, ACL, owner và trạng thái nào có thể đổi? |
| Policy | Phiên bản policy/role/group action hiện đang được áp dụng là gì? |
| Membership | Role, membership, trạng thái tài khoản thay đổi được phát hiện thế nào? |
| Context | Thời gian, thiết bị, mạng, MFA, workflow, IP hoặc thuộc tính động nào quyết định policy? |
| Credential/session | Logout, revocation và mức xác thực của phiên có ảnh hưởng quyết định không? |

**Một cache key đầy đủ không tự bảo đảm cache đúng** nếu không có cơ chế xác minh phiên bản hoặc giới hạn độ cũ. Ví dụ key có `policyVersion` nhưng service vẫn lấy phiên bản cũ từ cache thì quyền vừa bị thu hồi có thể tiếp tục được chấp nhận.

### 5.2. Phân loại phần nào được cache

| Kết quả/dữ liệu | Hướng xử lý |
| --- | --- |
| Cấu trúc policy đã biên dịch, action registry | Cache theo phiên bản, bất biến trong thời gian phiên bản đó còn được dùng |
| Membership/role ít thay đổi | Cache có TTL + version hoặc thông báo invalidation theo yêu cầu thu hồi |
| Quyền đọc tài nguyên ổn định | Có thể memoize theo request, hoặc cross-request khi có resource/policy/membership version và độ cũ được kiểm soát |
| Quyền phụ thuộc giờ, IP, MFA, risk score, trạng thái workflow | Không cache kết quả chung; hoặc đưa đầy đủ thuộc tính động và hiệu lực theo thời gian vào điều kiện cache, với giới hạn rõ |
| Quyền ghi/xóa/duyệt nhạy cảm | Thường cần kiểm tra gần thời điểm thao tác, ràng buộc điều kiện ngay tại transaction |
| Quyền đang bị thu hồi, user bị khóa hoặc tenant bị đình chỉ | Không dùng Allow cũ khi policy yêu cầu chặn ngay |

Cache Deny cũng cần chính sách: Deny cũ có thể làm người vừa được cấp quyền vẫn bị từ chối. Điều này thường gây lỗi tính sẵn sàng/chức năng hơn là vượt quyền, nhưng vẫn phải đặt TTL/invalidation và đảm bảo không phủ nhận quyền theo cách không mong muốn.

### 5.3. Ví dụ an toàn hơn: memoization trong một request đọc

Ví dụ sau chỉ tái sử dụng quyết định trong **một request**, với input đã được server xác minh và snapshot các thuộc tính ảnh hưởng policy. Hàm `check` là PDP thực sự; lớp memoization **không cấp quyền thay PDP**:

~~~ts
type Principal = { issuer: string; subject: string };
type Membership = {
  tenantId: string;
  active: boolean;
  version: number;
  roles: readonly string[];
};
type Document = {
  id: string;
  tenantId: string;
  policyRelevantVersion: number;
  ownerId: string;
  classification: string;
};

type DecisionRequest = {
  principal: Principal;
  membership: Membership;
  action: "document:read";
  resource: Document;
  policyVersion: string;
  tenantId: string;
};

type PolicyDecisionPoint = {
  check(request: DecisionRequest): Promise<boolean>;
};

function makeRequestScopedAuthorization(pdp: PolicyDecisionPoint) {
  // Phải tạo Map mới cho mỗi HTTP request / job step độc lập.
  const memo = new Map<string, boolean>();

  return async function canRead(input: DecisionRequest): Promise<boolean> {
    const { principal, membership, resource, tenantId } = input;

    if (!membership.active || membership.tenantId !== tenantId) {
      return false;
    }
    if (resource.tenantId !== tenantId) return false;

    // Phải có invariant: mọi trường ảnh hưởng policy đều đổi
    // policyRelevantVersion; membership.version và policyVersion
    // phản ánh đúng snapshot đã chọn trong request.
    const key = JSON.stringify([
      principal.issuer,
      principal.subject,
      tenantId,
      input.action,
      resource.id,
      resource.policyRelevantVersion,
      membership.version,
      input.policyVersion,
    ]);

    const hit = memo.get(key);
    if (hit !== undefined) return hit; // Cả false cũng được cache.

    const allowed = await pdp.check(input);
    memo.set(key, allowed);
    return allowed;
  };
}
~~~

**Giới hạn quan trọng:** Mẫu này chỉ đúng nếu input cùng key thực sự tương đương theo toàn bộ policy, bao gồm version và trạng thái liên quan. `membership.version` phải thay đổi nếu role/membership quyết định quyền thay đổi; `policyRelevantVersion` phải thay đổi nếu owner/classification/ACL/thuộc tính tài nguyên ảnh hưởng policy thay đổi. Nếu policy còn dựa vào `MFA`, IP, thời điểm hoặc trạng thái phiên mà key không phản ánh, phải bổ sung hoặc bỏ memoization cho loại policy đó. Không dùng mẫu request-scope để bỏ bước kiểm quyền ngay trước thao tác ghi nhạy cảm khi dữ liệu có thể thay đổi.

Trong môi trường nhiều instance, cache Redis hoặc cache phân tán cần thêm đảm bảo về tính nhất quán và cơ chế vô hiệu hóa. **Cache miss, cache lỗi hoặc phiên bản không xác định phải quay về đánh giá có thẩm quyền nếu còn thực hiện được; nếu không thể đánh giá thì từ chối hoặc trả lỗi tạm thời, tuyệt đối không mặc định Allow.**

### 5.4. Thu hồi quyền và giới hạn stale

Một kịch bản cụ thể:

~~~text
12:00:00  user-42 có role editor; cache lưu Allow cho document:update.
12:00:05  quản trị viên thu hồi role editor.
12:00:06  user-42 gửi PATCH document.
~~~

Nếu hệ thống quy định role revoke có hiệu lực ngay, sử dụng cache Allow còn TTL là vi phạm chính sách. Có thể lựa chọn:

- Đọc membership hiện hành hoặc revision đáng tin trước thao tác nhạy cảm.
- Tăng `membershipVersion`/`policyVersion` theo giao dịch cập nhật, invalidation tất cả quyết định liên quan và bảo đảm request không dùng revision cũ theo semantics đã cam kết.
- Dùng phiên bản trong key cùng một nguồn phiên bản đủ mới, TTL ngắn làm lớp bảo vệ bổ sung.
- Với quyền ít nhạy cảm, tuyên bố rõ giới hạn độ trễ thu hồi và kiểm thử rằng hệ thống đáp ứng giới hạn; không dùng giới hạn này cho thao tác yêu cầu chặn ngay.

Tránh tạo cảm giác an toàn giả từ “TTL 30 giây”. TTL chỉ giới hạn một dạng stale cache nếu cơ chế xử lý đúng; nó không bảo đảm một quyền yêu cầu revoke tức thì bị chặn, cũng không bảo vệ khi cache/phiên bản nguồn liên tục trả dữ liệu cũ.

## 6. Tối ưu điều kiện ABAC mà không làm sai semantics

Điều kiện ABAC có thể phụ thuộc thuộc tính của subject, object và environment:

~~~text
allow document:publish
  if role == "publisher"
  and membership.tenant_id == document.tenant_id
  and document.state == "approved"
  and subject.id != document.approved_by
  and session.mfa_level >= required_level
~~~

Nếu hệ thống chỉ cache `role == publisher` rồi kết luận Allow, các điều kiện còn lại đã bị bỏ qua. Một vài kỹ thuật cải thiện:

**Biên dịch policy:** Parse/validate expression khi publish policy, lưu AST hoặc bytecode an toàn theo `policyVersion`. Runtime chỉ nạp/đánh giá, tránh parse từng request. Validate loại thuộc tính và ngữ nghĩa mỗi phiên bản.

**Chỉ lấy thuộc tính cần thiết:** Nếu policy chỉ cần `document.state` và `approved_by`, lấy projection hai trường từ cùng bản ghi đáng tin, nhưng phải bảo đảm các thuộc tính khác cần cho quyết định vẫn sẵn có. Không lấy thuộc tính từ client khi chúng có thể bị giả mạo.

**Sắp xếp các điều kiện thuần túy, không có side effect:** Kiểm tra tenant mismatch hoặc resource type trước có thể giảm truy vấn tốn kém. Tuy nhiên không được thay đổi cách kết hợp policy; nếu có explicit Deny thì không thể trả Allow sớm trước khi xét Deny áp dụng. Giữ thống nhất trạng thái snapshot cho các thuộc tính phụ thuộc nhau.

**Cache theo từng lớp:** Thuộc tính gần như bất biến (ví dụ nhóm hành động theo phiên bản) có thể cache lâu hơn thuộc tính biến đổi nhanh (trạng thái tài liệu, độ tin cậy phiên, số lần xác thực gần đây). Đừng lấy TTL của dữ liệu tĩnh áp cho mọi thuộc tính.

**Ưu tiên thao tác nguyên tử:** Với `document:publish`, kiểm `state='approved'` trong cùng transaction/UPDATE bảo đảm trạng thái không đổi giữa quyết định và ghi. Cần cân nhắc cả thuộc tính membership/policy có thể đổi đồng thời; mức nhất quán phải phù hợp với yêu cầu thu hồi.

## 7. Quyền trên tài nguyên và tenant: tối ưu không được mở rộng phạm vi

Một “tối ưu” nguy hiểm là kiểm role ở đầu endpoint rồi truy vấn mọi tài liệu bằng ID:

~~~ts
// SAI: role editor của một tenant không cấp quyền sửa mọi tài liệu.
if (principal.roles.includes("editor")) {
  return database.documents.update({
    where: { id: documentId },
    data: changes,
  });
}
~~~

Vấn đề gồm: role không gắn tenant, không xác minh membership hiện hành, truy vấn cập nhật thiếu tenant và không kiểm ACL/trạng thái của tài liệu.

Một cách kiểm tra thực tế cần gắn quyền vào truy vấn ghi, chẳng hạn nếu policy đúng là “editor active của tenant được sửa tài liệu chưa khóa”:

~~~sql
-- Chỉ là ví dụ khi membership/role đã được xác nhận đúng tenant;
-- nếu có ACL/ABAC khác phải bổ sung điều kiện tương đương.
UPDATE documents
SET content = :new_content
WHERE id = :document_id
  AND tenant_id = :tenant_id
  AND status <> 'locked'
RETURNING id;
~~~

Nếu kết quả trả về 0 hàng, không được giả định đã cập nhật thành công. Một số hệ thống dùng `403`, số khác dùng `404` để không tiết lộ sự tồn tại tài nguyên; cần chọn nhất quán theo hợp đồng API. Câu SQL là bước ràng buộc resource/tenant và trạng thái; **nó không tự xác thực user, không thay thế kiểm role và không bao hàm mọi policy của ứng dụng**.

Với job nền hoặc export, kiểm quyền lúc tạo job không luôn đủ. Nếu job chạy sau nhiều phút và dữ liệu/quyền thay đổi, cần định nghĩa rõ quyền nào được chụp tại thời điểm tạo, quyền nào phải kiểm lại lúc thực thi và truy cập tệp kết quả. Cách tối ưu “kiểm một lần rồi cho dùng mãi” có thể dẫn đến xuất dữ liệu sau khi membership bị thu hồi.

## 8. Từ chối an toàn khi hệ thống gặp lỗi

Tối ưu performance không chỉ là tình huống nhanh nhất. Hãy mô tả cả hành vi khi không có dữ liệu cần thiết:

| Tình huống | Cách xử lý giữ an toàn |
| --- | --- |
| Cache quyết định bị miss | Gọi PDP/nguồn quyền có thẩm quyền; không tự cho phép |
| Cache Redis không truy cập được | Bypass cache sang PDP khi có thể; nếu không thể đánh giá thì từ chối/tạm lỗi |
| Policy store mất kết nối | Dùng snapshot policy đã được phép dùng theo semantics/độ mới đã cam kết, hoặc fail closed |
| Không nạp được trạng thái membership cần để kiểm quyền | Không dùng membership giả định active; từ chối hoặc tạm lỗi |
| Phiên bản policy không xác định | Không dùng Allow cache không chứng minh được tính hợp lệ |
| PDP timeout | Giới hạn timeout, circuit breaker hợp lý; không mặc định Allow |
| Cache entry không đọc/giải mã được | Coi như miss hoặc lỗi; không biến lỗi thành Allow |
| Không ghi được audit log bắt buộc cho hành động nhạy cảm | Theo chính sách audit, có thể phải từ chối; không âm thầm bỏ dấu vết |

Trong HTTP, thông thường **401** là chưa xác thực/credential không hợp lệ; **403** là đã xác thực nhưng không đủ quyền; **404** có thể dùng để tránh lộ tồn tại tài nguyên; **503** hoặc lỗi hạ tầng phù hợp khi hệ thống không thể đánh giá quyền. Dù trả mã nào, không được thực hiện side effect khi chưa có Allow hợp lệ.

Nếu dùng circuit breaker, mục tiêu là giảm tải dịch vụ và phục hồi ổn định. Circuit breaker cho PDP không đồng nghĩa được bypass PDP khi nó đang mở. Một “fallback allow” biến sự cố hiệu năng thành lỗ hổng truy cập.

## 9. Đo performance gắn với tính đúng của quyền

Các metric nên tách rõ tốc độ và độ chính xác:

| Nhóm | Metric gợi ý | Ý nghĩa |
| --- | --- | --- |
| Độ trễ | p50/p95/p99 thời gian PDP, truy vấn membership, truy vấn resource, tổng latency API | Tìm nút thắt và đuôi phân phối dưới tải |
| Thông lượng | Decisions/second, request/second, batch size | Đo khả năng xử lý thực tế |
| Cache | Hit/miss rate theo loại policy, số invalidation, tuổi entry, stale events | Phát hiện cache hiệu quả và giới hạn độ cũ |
| Database | Query count/request, scan, index usage, rows examined, rows returned | Xác định N+1 và lọc dữ liệu kém |
| Remote policy | Timeout/error rate, retries, queue depth, circuit-breaker transitions | Xử lý khả năng sẵn sàng an toàn |
| Security | Deny/Allow theo action, tenant, reason code; sai khác decision trong shadow comparison | Phát hiện tối ưu làm thay đổi chính sách |
| Thu hồi | Độ trễ từ lúc revoke được xác nhận đến lúc mọi request thuộc phạm vi bắt buộc bị chặn | Kiểm tra yêu cầu về quyền đã bị thu hồi |

Một phép đo đáng tin cậy nên có dữ liệu đại diện cho phân bố tenant, kích thước ACL, số role, độ sâu role inheritance, tỉ lệ Allow/Deny, cả yêu cầu có/không cache hit, và biến động quyền dưới tải. Không chỉ đo sau khi cache đã được warm. Đừng dùng trung bình latency để bỏ qua p99 khi một nhóm khách hàng có policy rất lớn.

### Ví dụ benchmark có kiểm tra kết quả

Giả sử trước tối ưu, endpoint liệt kê 100 tài liệu mất p95 = 180 ms; sau khi gom membership và lọc bằng truy vấn có index, p95 còn 65 ms. Con số minh họa này **chỉ** có ý nghĩa nếu:

1. Các tài liệu được trả về trước/sau đều thỏa policy đối với cùng dữ liệu và phiên bản quyền.
2. Không có tài liệu ngoài tenant, bản ghi bị deny hoặc metadata không được phép lộ.
3. Count, pagination, search, export và thao tác ghi không bị thay đổi semantics.
4. Khi role/ACL/policy đổi đồng thời, các kết quả vẫn đáp ứng yêu cầu độ mới đã định nghĩa.
5. Khi PDP/cache gặp lỗi, không có request bị từ chối trước đây chuyển thành Allow.

Có thể chạy *shadow evaluation* trong môi trường thử nghiệm: pipeline mới và pipeline tham chiếu đánh giá cùng một snapshot request/policy/attributes rồi so sánh quyết định. Đầu vào phải cùng phiên bản; nếu không, khác biệt có thể đến từ quyền thay đổi giữa hai lần đánh giá. Shadow evaluation ghi nhận sai khác, không dùng kết quả phụ để cấp quyền khi chưa được kiểm chứng.

## 10. Kiểm thử hồi quy sau từng tối ưu

| Trường hợp | Mong đợi |
| --- | --- |
| Editor tenant A sửa tài liệu tenant A mà policy cho phép | Allow |
| Editor tenant A sửa tài liệu tenant B | Deny, dù cache từng Allow cho tenant A |
| Người dùng đọc tài liệu A nhưng không có quyền đọc B | Cache/batch không nhân quyền từ A sang B |
| Action `read` đổi thành `export` hoặc `delete` trên cùng resource | Đánh giá riêng và từ chối nếu policy không cho |
| Membership hoặc role bị thu hồi | Bị chặn theo semantics thu hồi được cam kết |
| Resource đổi owner, ACL hoặc status giữa hai lần gọi | Kết quả phản ánh phiên bản/thuộc tính chính xác |
| Một policy Allow và một policy Deny đều khớp | Deny nếu thuật toán đã cấu hình là deny-overrides |
| Chưa có policy cho action mới | Deny mặc định, không tự mở qua wildcard/cache |
| Cache lỗi, PDP không hoạt động hoặc policy không đọc được | Không fail open, không có side effect chưa được phép |
| API list, search, count, pagination hoặc export | Không lộ dữ liệu hay metadata vượt quyền |
| Job đã được xếp hàng rồi membership bị thu hồi | Thực thi theo quy tắc kiểm quyền lại/snapshot đã công bố |
| Hai thao tác đổi quyền và cập nhật tài liệu diễn ra đồng thời | Thỏa yêu cầu consistency/revocation của policy |

Ngoài unit test matcher/PDP, cần integration test qua PEP thực tế (REST, GraphQL, worker, export), test truy cập chéo tenant (IDOR/BOLA), test đồng thời và test khi cache/policy store có sự cố. Một benchmark chỉ xác nhận “nhanh hơn” không đủ làm bằng chứng triển khai an toàn.

## 11. Tình huống thực hành: tối ưu dịch vụ xuất báo cáo

Một hệ thống SaaS có hàng nghìn tenant. API `POST /tenants/{tenantId}/reports/{reportId}/export` dùng action `report:export`. Chính sách yêu cầu:

- Chủ thể đã xác thực và có membership active trong tenant được yêu cầu.
- Chủ thể có permission `report:export` hiệu lực của tenant đó.
- Báo cáo thuộc đúng tenant và chưa bị khóa xuất dữ liệu.
- Với báo cáo nhạy cảm, phiên phải đáp ứng mức MFA được yêu cầu.
- Một số tenant yêu cầu hoàn tất audit trước khi xuất.

Ban đầu service truy vấn membership và policy mỗi lần xử lý từng trang dữ liệu, gây nhiều lượt I/O. Nhóm phát triển đề xuất lưu `canExport = true` theo `userId` trong Redis trong 10 phút, sau đó mọi job export đều tin giá trị này.

**Phân tích:** Đề xuất làm mất tenant, report, context, membership/policy revision và điều kiện MFA. Một Allow cho tenant A có thể tái sử dụng cho tenant B; người mất quyền hoặc báo cáo bị khóa vẫn có thể export.

**Phương án tốt hơn:** Kiểm tra entitlement/tenant/report/MFA tại điểm nhận yêu cầu. Tối ưu bằng cách tải membership một lần theo tenant, compile policy theo version và truy vấn từng trang dữ liệu với điều kiện tenant/resource phù hợp. Với job kéo dài, xác định rõ checkpoint phải đánh giá quyền lại; ví dụ trước khi bắt đầu xuất và trước khi cung cấp tệp kết quả, tùy nghĩa vụ thu hồi. Có thể cache cấu trúc policy versioned và memoize quyết định trong phạm vi một giai đoạn ổn định. Không cache Allow chung theo user. Audit phải có correlation ID nối request, job, policy version và kết quả.

### Câu hỏi tự kiểm tra

1. Vì sao cache key `userId + action` không đủ cho ứng dụng có tenant và quyền cấp đối tượng?
2. Tại sao batch 200 tài liệu thành một lần gọi PDP không cho phép lấy một quyết định đầu tiên áp cho cả 200 tài liệu?
3. Khi một tài liệu chuyển sang `locked` ngay sau khi kiểm quyền cập nhật, kỹ thuật nào tránh ghi trái policy?
4. Nếu Redis lỗi nhưng PDP cũng không truy cập được, hệ thống có thể mặc định Allow để tránh timeout không?
5. Khi cải thiện p99 latency, cần kiểm thêm chỉ số nào để chứng minh việc thu hồi quyền vẫn đúng?

**Gợi ý trả lời:** (1) Thiếu tenant, resource, policy/role/context và phiên bản nên có thể tái sử dụng Allow sai phạm vi. (2) Mỗi object có owner, ACL, trạng thái khác nhau; batch chỉ giảm chi phí gọi, không loại bỏ kiểm quyền riêng. (3) Kiểm điều kiện cần thiết trong transaction hoặc câu lệnh cập nhật nguyên tử và bảo đảm consistency của các thuộc tính quyền liên quan. (4) Không; phải từ chối/tạm lỗi khi không thể xác định Allow hợp lệ. (5) Đo độ trễ revoke/invalidation, so sánh decision và test concurrent update, cùng các chỉ số cache stale.

## 12. Checklist trước khi triển khai thay đổi performance

- [ ] Có mô tả rõ semantics policy, default deny, deny/allow precedence và yêu cầu thu hồi?
- [ ] Principal lấy từ phiên/token đã xác minh, action do server xác định?
- [ ] Mọi truy vấn, JOIN, UPDATE và nguồn dữ liệu có ràng buộc tenant/resource cần thiết?
- [ ] Batch, memoization hoặc cache key có đầy đủ thuộc tính, scope và version quyết định policy?
- [ ] Độ mới, invalidation, lỗi cache, lỗi PDP và thao tác nhạy cảm đã có hành vi fail closed?
- [ ] List, search, export, count, pagination và background job vẫn đi qua kiểm quyền?
- [ ] Điều kiện ABAC động, trạng thái tài nguyên và TOCTOU đã được xử lý?
- [ ] Benchmark p95/p99 có đi kèm test xuyên tenant, hồi quy Allow/Deny và kiểm thử concurrent revoke?
- [ ] Audit còn đủ thông tin về chủ thể, action, resource, tenant, policy version và lý do quyết định, không lộ token?

**Nguyên tắc kết thúc:** Tối ưu phân quyền là giảm chi phí **để ra đúng quyết định**, không phải giảm số điều kiện mà chính sách yêu cầu. Có thể gom truy vấn, lập index, biên dịch policy và cache có kiểm soát; nhưng ở mọi lối thực thi, **chủ thể – hành động – tài nguyên – tenant – ngữ cảnh** vẫn phải được xác minh theo policy hiệu lực tại thời điểm yêu cầu.
