# Invalidate khi resource đổi: vô hiệu hóa cache quyết định phân quyền

## 1. Vấn đề: quyền truy cập có thể đổi dù người dùng không đổi

Trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, quyết định phân quyền được tạo từ **subject** (chủ thể), **action** (hành động), **resource** (tài nguyên) và **context** (ngữ cảnh). Quyền có thể dựa trên RBAC (vai trò), ABAC (thuộc tính), quyền của từng đối tượng và ranh giới tenant. Để giảm số lần gọi policy engine hoặc truy vấn dữ liệu, ứng dụng thường cache kết quả `ALLOW`/`DENY` hay metadata dùng để tính quyền.

Nhưng **resource có thể thay đổi trong lúc cache còn sống**. Một tài liệu chuyển chủ sở hữu, chuyển tenant hợp lệ qua quy trình được kiểm soát, đổi trạng thái từ `DRAFT` sang `CONFIDENTIAL`, hoặc bị thu hồi danh sách chia sẻ. Nếu service tiếp tục lấy `ALLOW` cũ từ cache, nó có thể cho phép truy cập trái quyền. Vì vậy, **invalidation khi resource đổi** là yêu cầu an toàn của hệ thống phân quyền, không chỉ là tối ưu hiệu năng.

Ví dụ:

1. Lúc 09:00, `user-A` là chủ tài liệu `doc-42`, thuộc `tenant-T`; policy cho phép `document:read`. Service cache `ALLOW` trong 10 phút.
2. Lúc 09:02, chủ tài liệu đổi thành `user-B`; theo policy hiện hành, `user-A` không còn quyền đọc.
3. Lúc 09:03, `user-A` đọc lại tài liệu. Nếu dùng `ALLOW` từ 09:00 mà không kiểm tra phiên bản resource mới, server có thể tiết lộ dữ liệu.

**Yêu cầu đúng:** mọi quyết định dùng sau khi thay đổi có hiệu lực phải đánh giá trên trạng thái tài nguyên mới theo mức nhất quán mà hệ thống cam kết. Với hành động nhạy cảm như xuất dữ liệu, duyệt thanh toán hoặc chuyển tenant, cần ưu tiên bảo đảm thu hồi quyền trước khi phục vụ thao tác tiếp theo.

## 2. Phân biệt những thứ đang được cache

Không phải cache nào cũng mang cùng mức rủi ro. Cần xác định dữ liệu nguồn và mọi yếu tố ảnh hưởng tới quyết định.

| Loại cache | Ví dụ giá trị | Khi resource đổi cần làm gì? |
|---|---|---|
| **Authorization decision cache** | `(user-A, document:read, doc-42) -> ALLOW` | Không được sử dụng quyết định tính từ resource cũ. |
| **Resource authorization metadata** | `owner_id`, `tenant_id`, `classification`, `status`, `acl_version` | Làm mới metadata hoặc dùng bản có phiên bản còn hợp lệ. |
| **Effective permissions / ACL cache** | Danh sách user/group được đọc `doc-42` | Cập nhật khi chia sẻ hoặc kế thừa quyền thay đổi. |
| **Resource response/data cache** | Nội dung tài liệu hoặc bản export | Xóa/cập nhật theo thay đổi dữ liệu **và** bảo đảm kiểm tra quyền trước khi trả. |
| **Policy/role/subject cache** | Nhóm, vai trò, thuộc tính subject, phiên bản policy | Cần cơ chế làm mới riêng khi quyền, nhóm hoặc policy thay đổi. |

Cache **quyết định quyền** khác với cache **kết quả nghiệp vụ**. Xóa decision cache không xóa được dữ liệu nhạy cảm đã được cache ở CDN, gateway hoặc application. Ngược lại, xóa response cache cũng không sửa được `ALLOW` cũ trong policy cache. Phải quản lý từng lớp theo cùng một chuỗi thay đổi.

## 3. Những thay đổi nào làm một quyết định cũ mất hiệu lực?

Thay đổi resource có thể trực tiếp hoặc gián tiếp ảnh hưởng chính sách:

| Thay đổi | Ví dụ | Hậu quả đối với cache phân quyền |
|---|---|---|
| **Chủ sở hữu** | `owner_id: A -> B` | Thu hồi `ALLOW` theo owner cũ, có thể cấp quyền mới cho B. |
| **Tenant / tổ chức** | Di chuyển `doc-42` từ tenant T1 sang T2 | Vô hiệu hóa quyết định trong cả phạm vi cũ và mới; bắt buộc kiểm tra chống truy cập chéo tenant. |
| **ACL / chia sẻ** | Bỏ `user-A` khỏi danh sách được xem | Mọi effective permission dựa trên ACL cũ phải được đánh giá lại. |
| **Trạng thái nghiệp vụ** | `DRAFT -> APPROVED`, `PUBLIC -> PRIVATE` | Rule ABAC theo trạng thái có thể thay đổi `ALLOW` thành `DENY` hoặc ngược lại. |
| **Phân loại nhạy cảm** | `INTERNAL -> RESTRICTED` | Làm mới quyết định theo mức phân loại và yêu cầu MFA/điều kiện bổ sung. |
| **Quan hệ cha/con** | Chuyển document sang folder có ACL khác | Quyền kế thừa thay đổi; xử lý phạm vi con bị ảnh hưởng. |
| **Xóa hoặc vô hiệu hóa** | Resource bị xóa/khóa | Không dùng bản ghi metadata, `ALLOW` hoặc response cache cũ để phục vụ đối tượng. |
| **Thành viên / nhóm / policy thay đổi** | User rời nhóm, role bị thu hồi, policy version mới | Dù resource không đổi, cache quyết định vẫn có thể sai; cần invalidation theo *subject* hoặc *policy* tương ứng. |

Điểm cuối là giới hạn của chỉ số `resource_version`: việc resource không đổi **không bảo đảm** quyết định quyền còn hợp lệ. Cache key hoặc quy trình xác nhận phiên bản phải bao quát **mọi dependency** của policy: subject, role/group membership, resource, tenant, policy và thuộc tính ngữ cảnh có thể thay đổi.

## 4. Nguyên tắc thiết kế cache key và phiên bản

Một cache key nguy hiểm là:

```text
authz:document:read:doc-42
```

Key đó bỏ qua subject và tenant. User B có thể dùng lại kết quả cho user A. Key khác `authz:user-A:doc-42` vẫn thiếu action, phiên bản tài nguyên và các biến tác động tới policy.

Một mô hình đầy đủ hơn:

```text
authz:{schemaVersion}:{policyVersion}:{tenantId}:{subjectId}:{subjectEntitlementVersion}:{action}:{resourceType}:{resourceId}:{resourceAuthzVersion}:{contextFingerprint}
```

Trong đó:

- `resourceAuthzVersion` tăng khi **bất kỳ thuộc tính tài nguyên có ảnh hưởng tới quyền** thay đổi, như owner, tenant, ACL, classification, trạng thái, quan hệ kế thừa.
- `subjectEntitlementVersion` tăng khi vai trò, group membership hoặc quyền riêng của subject thay đổi. Nếu policy còn phụ thuộc quyền tenant, cần tính thêm phiên bản tương ứng.
- `policyVersion` đại diện phiên bản quy tắc đang áp dụng, tránh dùng lại quyết định của policy cũ.
- `contextFingerprint` chỉ có ý nghĩa nếu được xây dựng có quy tắc từ **những thuộc tính ngữ cảnh liên quan**; ví dụ trạng thái MFA có thể thay đổi giữa các request. Context biến động quá nhanh thì nên bỏ cache hoặc cache thời gian rất ngắn.

**Điều kiện bắt buộc:** phiên bản được đưa vào key phải đến từ nguồn **đủ mới và đáng tin cậy**. Nếu `resourceAuthzVersion` cũng được đọc từ một metadata cache stale, việc thêm nó vào key không sửa được lỗi. Khi không thể chứng minh phiên bản đủ mới, cần kiểm tra nguồn authoritative hoặc tránh tái sử dụng quyết định `ALLOW`.

Với thiết kế **versioned key**, quyết định của phiên bản cũ không còn được truy cập sau khi version mới đã được xác nhận. Entry cũ sẽ hết hạn bằng TTL hoặc được dọn dẹp bất đồng bộ. Cơ chế này giảm nhu cầu xóa theo prefix trên Redis, vốn có thể đắt và dễ bỏ sót key.

## 5. Luồng vô hiệu hóa dựa trên phiên bản và sự kiện

Một chiến lược thực tế là kết hợp **versioning**, **domain event** và **transactional outbox**. Writer cập nhật resource và tăng `authz_version` trong cùng transaction cơ sở dữ liệu; ghi outbox event trong transaction đó; worker sau commit gửi event để các cache node chủ động loại bỏ entry liên quan.

```mermaid
sequenceDiagram
  participant W as Resource write service
  participant DB as Database + outbox
  participant P as Event publisher
  participant C as Cache subscribers
  participant R as Authorization PEP

  W->>DB: BEGIN; sửa owner / ACL / trạng thái
  W->>DB: Tăng authz_version + ghi outbox event
  DB-->>W: COMMIT thành công
  P->>DB: Đọc outbox chưa phát
  P->>C: ResourceAuthorizationChanged(id, version)
  C->>C: Loại bỏ entry cũ / cập nhật version marker
  R->>DB: Lấy authorization snapshot hiện hành
  DB-->>R: version mới + attributes
  R->>R: Dùng key theo version mới hoặc đánh giá lại
```

Event có thể như sau:

```json
{
  "event_id": "9e62fc03-7465-4e6e-b5fa-e16f9a188c90",
  "type": "ResourceAuthorizationChanged",
  "occurred_at": "2026-11-28T10:45:12Z",
  "resource_type": "document",
  "resource_id": "doc-42",
  "previous_authz_version": 7,
  "authz_version": 8,
  "changed_fields": ["owner_id", "acl"],
  "tenant_scope": "tenant-T",
  "trace_id": "trace-a91f"
}
```

Event dùng để **kích hoạt làm mới hoặc tăng tốc invalidation**, không nhất thiết là nguồn chân lý cuối cùng. Đặc biệt, một queue bất đồng bộ có thể chậm hoặc gửi lặp: nếu mô hình yêu cầu thu hồi ngay sau commit, phải có thêm bước kiểm tra phiên bản ở đường đọc hoặc cơ chế đồng bộ có đảm bảo. Nếu người dùng được phép đổi tenant cho resource, event cần phạm vi cũ và mới theo thiết kế riêng, tránh để cache của tenant cũ tồn tại và bị dùng lại.

### Mốc nhất quán phải được định nghĩa rõ

**Eventual consistency:** chấp nhận khoảng thời gian ngắn mà các cache node chưa nhận event. Đây có thể là thỏa hiệp hiệu năng với dữ liệu ít nhạy cảm, nhưng phải ghi rõ độ trễ thu hồi quyền tối đa được chấp nhận và đo lường nó. Một TTL 5 phút **không đáp ứng** yêu cầu thu hồi gần như tức thì.

**Kiểm tra phiên bản tại đường đọc:** đọc snapshot/epoch từ nguồn authoritative trước khi dùng cached decision. Khi đọc thấy version mới, key cũ lập tức không còn phù hợp. Cách này đảm bảo cập nhật được nhìn thấy theo tính nhất quán của nguồn đọc, với chi phí thêm truy vấn hoặc tra cứu nhất quán.

**Cơ chế chặn/phiên bản đồng bộ:** đối với thao tác cực kỳ nhạy cảm, đồng bộ điểm xác thực phiên bản hoặc truy vấn chính sách trong cùng transaction/thời điểm sử dụng. Nếu không thể đáp ứng yêu cầu consistency, bỏ cache cho thao tác đó.

`TTL` vẫn hữu ích để giới hạn tồn đọng và làm lớp bảo vệ bổ sung; **TTL đơn độc không phải cơ chế invalidation có bảo đảm**.

## 6. Ví dụ triển khai kiểm tra version tại server

Giả sử chính sách ví dụ: chủ tài liệu được đọc nếu tài liệu thuộc tenant hiện hành và có trạng thái `ACTIVE`. Ví dụ cố ý giới hạn ở quyền chủ sở hữu để minh họa phụ thuộc tài nguyên; nếu chính sách thực tế có vai trò `admin`, nhóm, MFA hoặc quyền chia sẻ, chúng cũng phải đi vào đánh giá và phiên bản tương ứng.

```ts
type ResourceSnapshot = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "ACTIVE" | "SUSPENDED";
  authzVersion: number;
};

type RequestPrincipal = {
  userId: string;        // server đã xác thực
  activeTenantId: string; // server đã kiểm tra tenant
};

type Decision = "ALLOW" | "DENY";

async function readDocument(
  principal: RequestPrincipal,
  documentId: string
) {
  // Đọc snapshot hiện hành từ nguồn có mức nhất quán đáp ứng yêu cầu.
  // Tuyệt đối không tin ownerId / tenantId client gửi.
  const resource: ResourceSnapshot | null =
    await resourceRepository.readAuthorizationSnapshot(documentId);

  if (!resource) throw new NotFoundError();

  const policyVersion = "document-read-v3";
  const cacheKey = [
    "authz", "v1", policyVersion,
    principal.activeTenantId,
    principal.userId,
    "document:read", documentId,
    resource.authzVersion
  ].join(":");

  let decision: Decision | null = await decisionCache.get(cacheKey);
  if (decision === null) {
    decision =
      resource.tenantId === principal.activeTenantId &&
      resource.ownerId === principal.userId &&
      resource.status === "ACTIVE"
        ? "ALLOW"
        : "DENY";
    await decisionCache.put(cacheKey, decision, { ttlSeconds: 30 });
  }

  if (decision !== "ALLOW") throw new ForbiddenError();

  // Bắt buộc bảo vệ lúc sử dụng dữ liệu: owner/tenant/status/version
  // có thể đã đổi sau khi đọc snapshot (TOCTOU).
  const document = await documentRepository.readWithPredicates({
    id: documentId,
    tenantId: principal.activeTenantId,
    ownerId: principal.userId,
    status: "ACTIVE",
    authzVersion: resource.authzVersion
  });

  if (!document) throw new ForbiddenError();
  return document;
}
```

Lớp `readWithPredicates` có thể triển khai bằng truy vấn giới hạn đồng thời những điều kiện kiểm soát quyền:

```sql
SELECT id, title, body
FROM documents
WHERE id = :document_id
  AND tenant_id = :active_tenant_id
  AND owner_id = :user_id
  AND status = 'ACTIVE'
  AND authz_version = :checked_authz_version;
```

Đây là ví dụ về **tầng enforcement thứ hai**: nếu chủ sở hữu đổi từ A sang B sau lúc cache trả `ALLOW` nhưng trước truy vấn, câu SQL không trả dữ liệu cho A. Nếu chính sách có nhiều nhánh quyền, predicate hoặc cơ chế giao dịch cần phản ánh **đầy đủ các nhánh thực sự được cấp**. Không được đơn giản thay toàn bộ policy phức tạp bằng một điều kiện owner thiếu chính xác.

Trong ví dụ, mỗi request vẫn đọc snapshot, vì mục tiêu là bảo đảm không dùng metadata stale. Với hệ thống có nhu cầu throughput lớn, có thể dùng một authorization epoch store có consistency mạnh, nhưng phải đánh giá kỹ thời điểm cập nhật, cache partition, replica lag và trường hợp store không sẵn sàng. Tốc độ nhanh hơn chỉ có ý nghĩa nếu giữ được cam kết thu hồi quyền.

### Ví dụ thao tác cập nhật resource

Khi đổi chủ tài liệu, cập nhật metadata và tăng phiên bản **trong cùng transaction**, đồng thời ghi outbox để các instance biết có thay đổi:

```sql
BEGIN;

UPDATE documents
SET owner_id = :new_owner_id,
    authz_version = authz_version + 1
WHERE id = :document_id
  AND tenant_id = :tenant_id;

-- Ứng dụng phải kiểm tra đúng số hàng được cập nhật và lấy authz_version mới.
INSERT INTO outbox_events(event_id, event_type, aggregate_id, payload)
VALUES (:event_id, 'ResourceAuthorizationChanged', :document_id, :event_json);

COMMIT;
```

`event_json` phải chứa phiên bản được lấy từ transaction cập nhật; producer không được tự đoán. Đoạn SQL minh họa luồng ghi, chưa bao gồm logic kiểm tra quyền **đối với chính thao tác đổi chủ**. Mọi thay đổi owner/ACL/tenant phải được cho phép trước khi cập nhật và lưu audit theo yêu cầu. Trường hợp update thất bại hoặc rollback không được phát event mô tả một thay đổi chưa xảy ra.

## 7. Cạnh tranh, sự kiện trễ và hệ thống nhiều instance

Trong production, invalidation thường không diễn ra đúng một lần và đúng thứ tự. Cần chủ động xử lý các tình huống sau.

### 7.1. Sự kiện đến sai thứ tự

Resource tăng version từ `7 -> 8 -> 9`, nhưng consumer có thể nhận event version `9` trước event `8`. Nếu consumer lưu `currentVersion = event.version` mà không kiểm tra, event `8` đến sau sẽ **hạ phiên bản** và có thể làm sống lại cache cũ. Hãy dùng cập nhật đơn điệu `max(storedVersion, event.version)` với thao tác atomic/compare-and-set, và giữ tính chính xác khi xử lý event lặp. Bản ghi bị xóa cần trạng thái/tombstone hoặc version cao hơn để tránh hồi sinh dữ liệu đã xóa.

### 7.2. Cache nhiều cấp và nhiều vùng

Một hệ thống có thể có local in-memory cache trong mỗi pod, Redis cache chung, cache của policy engine và cache response ở gateway/CDN. Xóa Redis **không tự động xóa** local cache. Cần bản đồ rõ ràng các lớp cache chứa dữ liệu/phán quyết liên quan, cơ chế phát tín hiệu cập nhật tới từng lớp và fallback khi một node mất kết nối.

### 7.3. Khoảng trống giữa commit và sự kiện

Transactional outbox giúp tránh mất event do app crash giữa commit và publish, nhưng publisher/consumer vẫn có độ trễ. Nếu quyết định cũ chỉ bị xóa khi consumer nhận event, trong khoảng trễ một `ALLOW` stale có thể lọt qua. Hệ thống nhạy cảm phải dùng **nguồn version authoritative trên đường đọc**, điều kiện tại truy vấn dữ liệu hoặc cơ chế đồng bộ có mức consistency tương ứng.

### 7.4. Cache stampede và lỗi phụ thuộc

Sau invalidation, nhiều request cùng đánh giá lại policy dễ gây quá tải. Có thể dùng single-flight, request coalescing, TTL ngẫu nhiên hợp lý và giới hạn tải; nhưng không được phục hồi `ALLOW` stale để vượt qua sự cố policy engine. Với yêu cầu bảo mật, lỗi truy xuất snapshot/version cần **fail closed** hoặc chuyển sang con đường kiểm tra không cache mà vẫn đáng tin cậy. Cần tách mã lỗi hệ thống khỏi `DENY` thật để theo dõi.

### 7.5. ABA và cập nhật đè

Owner có thể đổi `A -> B -> A`. Nếu key chỉ chứa giá trị `owner_id=A`, entry cũ trông vẫn hợp lệ dù resource đã trải qua hai lần cập nhật, trong khi ACL/trạng thái khác có thể thay đổi. **Version tăng đơn điệu** giúp phân biệt lịch sử thay đổi. Khi nhiều writer đồng thời, nên dùng optimistic locking hoặc transaction với điều kiện phiên bản để tránh mất cập nhật.

## 8. Phạm vi invalidation: key đơn, tập con và cây kế thừa

Tài liệu có thể kế thừa quyền từ folder, project hoặc organization. Khi ACL của folder thay đổi, các tài liệu con cũng bị ảnh hưởng ngay cả khi bản thân `document.authz_version` chưa đổi. Có vài hướng tiếp cận:

1. **Dependency version:** cache key gồm `folder_acl_version`, `project_policy_version` hoặc `tenant_membership_version` từ nguồn đáng tin cậy. Khi ancestor đổi, mọi key phụ thuộc version cũ không còn được tra cứu.
2. **Version cho tập con:** tăng phiên bản hiệu lực của descendants bị ảnh hưởng, theo transaction/queue đủ bền vững và có cơ chế chặn cửa sổ stale.
3. **Invalidation theo dependency index:** lưu ánh xạ `folder -> dependent cache keys`, phát sự kiện xóa. Cần xử lý thất bại một phần, số lượng key lớn và khoảng thời gian truyền sự kiện.
4. **Không cache ở nhánh rủi ro cao:** chính sách dựa trên nhiều quan hệ động hoặc mức thu hồi gần tức thì có thể không phù hợp với decision cache.

Tránh dùng `KEYS authz:*` để quét và xóa toàn bộ Redis trên đường request. Nó có thể tốn tài nguyên, vô tình ảnh hưởng tenant khác và vẫn không bao trùm cache in-memory. Namespace, versioning và cơ chế theo dõi dependency rõ ràng giúp giới hạn phạm vi.

## 9. Audit và quan sát hiệu quả invalidation

Khi resource đổi, nên ghi một **audit event thay đổi quyền** chứa actor, hành động, resource, phiên bản trước/sau, tenant/phạm vi liên quan, lý do thay đổi và correlation ID; hạn chế dữ liệu nhạy cảm. Event audit phục vụ điều tra, còn outbox event phục vụ đồng bộ cache; hai loại có thể dùng chung metadata nhưng mục đích và thời hạn lưu khác nhau.

Các chỉ số đáng theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| `authz_cache_hit_ratio` | Cache có giúp giảm tải không; chia theo action/policy nếu cần. |
| `authz_invalidation_lag_ms` | Độ trễ từ commit tới khi consumer áp dụng invalidation. |
| `authz_stale_decision_detected` | Số lần kiểm tra phiên bản/predicate phát hiện quyết định cũ. |
| `outbox_backlog`, `consumer_error_count` | Có sự kiện chưa đến tất cả cache node hay không. |
| `authz_policy_evaluation_error` | Tần suất lỗi engine/metadata source sau cache miss. |
| `authz_denied_after_change` | Tần suất từ chối sau khi owner/ACL/tenant đổi; dùng để điều tra bất thường. |

Ví dụ phát hiện truy cập sau đổi chủ: tìm `ResourceAuthorizationChanged(doc-42, version=8)`, xác định thời điểm commit, rồi tìm mọi authorization decision/request đọc `doc-42` sau mốc này. Nếu thấy quyết định `ALLOW` dựa trên version `7` được thực thi sau thời điểm thay đổi có hiệu lực, đó là dấu hiệu **stale authorization** cần điều tra; đối chiếu thêm log đọc dữ liệu để xác định có rò rỉ thực tế hay không.

## 10. Kiểm thử các trường hợp thay đổi resource

Hãy kiểm tra đồng thời **decision**, **HTTP response**, **kết quả truy xuất dữ liệu** và **event invalidation**. Test chỉ nhìn cache miss/hit chưa đủ chứng minh phân quyền an toàn.

| Tình huống | Kỳ vọng |
|---|---|
| `ALLOW` được cache, owner đổi A sang B | A bị chặn sau khi thay đổi có hiệu lực theo cam kết consistency; B được đánh giá quyền mới. |
| ACL thu hồi user hoặc group | Quyền cũ không được tái sử dụng; descendant phụ thuộc ACL cũng thay đổi. |
| Resource chuyển tenant T1 sang T2 | T1 không còn truy cập; T2 chỉ được truy cập theo policy mới; không có cache leakage xuyên tenant. |
| Trạng thái chuyển `ACTIVE -> SUSPENDED` | Quyết định theo trạng thái cũ bị loại bỏ; repository không trả dữ liệu khi trạng thái mới không hợp lệ. |
| Resource bị xóa trong khi cache có `ALLOW` | Kết quả là không tìm thấy/không được phép; không trả response cache cũ. |
| Policy hoặc subject role đổi, resource không đổi | Cache vẫn được làm mới theo policy/entitlement version hoặc không cache. |
| Event đến theo thứ tự version 9 rồi 8 | Consumer không hạ `currentVersion` về 8. |
| Publisher bị chậm, một pod bỏ lỡ event | Thiết kế bảo mật vẫn giữ cam kết thu hồi; có backlog/cảnh báo và cơ chế bắt kịp. |
| Cache mất kết nối hoặc policy engine lỗi | Không dùng `ALLOW` cũ trái chính sách; xử lý fail closed hoặc đường không cache an toàn. |
| Hai request đồng thời: một đổi owner, một đọc | Không có đọc dữ liệu dựa trên quyền đã thu hồi sau mốc nhất quán cam kết; kiểm thử TOCTOU. |
| Resource đổi A -> B -> A | Key theo version không vô tình dùng lại snapshot đầu tiên. |

### Bài thực hành: tìm lỗi trong cache key

Một service dùng:

```ts
const key = `canRead:${userId}:${documentId}`;
const cached = await cache.get(key);
if (cached === true) return repository.getDocument(documentId);
```

Trong một đợt kiểm thử, quyền xem bị thu hồi khi tài liệu đổi `owner_id`, nhưng user cũ vẫn lấy được nội dung trong 5 phút.

**Hãy chỉ ra ít nhất bốn vấn đề** và cách sửa.

**Gợi ý đáp án:** key thiếu tenant, action, resource authorization version và policy/entitlement version (khi policy phụ thuộc chúng); decision dùng lại mà không kiểm tra metadata mới; `repository.getDocument` không enforce tenant/owner; chỉ trông chờ TTL nên tồn tại cửa sổ `ALLOW` stale. Hãy tăng `authz_version` trong cùng transaction khi đổi owner/ACL/trạng thái, phát outbox event, kiểm tra phiên bản đáng tin cậy trước khi lấy cached decision, dùng query có predicate bảo vệ lúc đọc, và theo dõi độ trễ invalidation. Nếu không có cơ chế xác nhận đủ mới thì không cache `ALLOW` cho luồng nhạy cảm.

## 11. Checklist triển khai

1. **Liệt kê dependency:** mọi trường resource, subject, tenant, role, ACL, policy và context mà một quyết định phân quyền phụ thuộc.
2. **Phiên bản hóa:** tăng resource authorization version khi thuộc tính ảnh hưởng quyền đổi; đưa các phiên bản phụ thuộc vào cache key và đọc chúng từ nguồn phù hợp.
3. **Đồng bộ sự kiện:** cập nhật dữ liệu và outbox trong transaction; xử lý retry, event trễ, trùng và sai thứ tự.
4. **Cam kết consistency:** xác định thời điểm quyền bị thu hồi có hiệu lực; nếu cần tức thì, xác thực version hoặc enforcement tại nơi truy xuất dữ liệu.
5. **Bảo vệ nhiều lớp:** invalidation phủ hết decision cache, metadata/ACL cache và cache nội dung; luôn kiểm tra quyền trên server và trong truy vấn nhạy cảm.
6. **Thử nghiệm và giám sát:** kiểm thử chuyển owner, ACL, tenant, status, delete, role/policy update và race; theo dõi lag, stale decision, cache error và audit event.

**Invalidate khi resource đổi** là điều kiện để tăng tốc kiểm tra quyền mà vẫn giữ ranh giới bảo mật. Quyết định `ALLOW` chỉ có thể được tái sử dụng khi toàn bộ dữ liệu và phiên bản làm căn cứ cho nó vẫn hợp lệ; khi không chứng minh được điều đó, server phải đánh giá lại hoặc từ chối thao tác thay vì dựa vào cache cũ.
