# Đã có audit review: kiểm chứng khả năng truy vết phân quyền trước production

Một nhóm chuẩn bị phát hành API cấp và thu hồi quyền truy cập tài liệu. Hệ thống đã có log HTTP, dashboard đếm lỗi 403 và kết quả kiểm thử chức năng đều xanh. Nhưng khi được hỏi “ai đã thu hồi role của người dùng này, thay đổi đã thực sự commit chưa và bằng chứng có còn nguyên vẹn không?”, nhóm không thể đưa ra câu trả lời đáng tin. Một màn hình hiển thị log không đồng nghĩa đã thực hiện **audit review**.

Trong checklist production, **“Đã có audit review”** có nghĩa là người có thẩm quyền đã **xác minh bằng chứng** cho các quyết định và thay đổi phân quyền quan trọng, đối soát kết quả thật với sự kiện kiểm toán, đánh giá các khoảng trống, xác nhận cảnh báo và đưa ra kết luận go/no-go có thể truy xuất.

Bài thuộc chương **Checklist production** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Kiến thức dựa trên mô hình **subject–action–resource–context**, RBAC/ABAC, quyền cấp đối tượng và tenant, PEP/PDP ở server, quản lý policy, kiểm toán và kiểm thử BOLA/IDOR.

**Điểm cần nhớ trước tiên:** audit review là một **cổng kiểm soát dựa trên chứng cứ**, không phải sự cho phép bổ sung. Review không thay thế kiểm tra tenant, ownership, membership, policy hoặc ràng buộc an toàn trong repository.

## 1. Phân biệt logging, audit trail và audit review

| Khái niệm | Câu hỏi | Kết quả |
|---|---|---|
| Logging kỹ thuật | Request chạy bao lâu, lỗi gì, span nào chậm? | Log/trace/metric |
| Audit trail về phân quyền | Ai yêu cầu, quyết định thế nào, hành động nào thực sự diễn ra? | Sự kiện cấu trúc có correlation và thời gian |
| Audit review | Bằng chứng có đầy đủ, đúng, bảo mật, đối soát được và được kiểm tra chưa? | Review record, findings, sign-off |
| Security testing | Nếu đổi user, role, object, tenant hoặc context thì có vượt quyền không? | Test ALLOW/DENY và xác minh state |
| Risk governance | Residual risk nào còn lại và ai có quyền xử lý? | Remediation hoặc quyết định rủi ro trong thẩm quyền |

Có log `authorization.decision=ALLOW` không chứng minh database đã cập nhật; có audit event `permission.grant.committed` không chứng minh người cấp role có thẩm quyền; có một test API trả 403 không chứng minh database không bị sửa. Audit review phải **nối ba nguồn**: yêu cầu và quyết định, kết quả thực thi, bằng chứng ghi nhận.

Một số mục tiêu riêng của review:

- **Completeness:** sự kiện bắt buộc có mặt cho mọi đường thực thi thuộc phạm vi.
- **Accuracy:** actor, target, tenant, action, resource, decision và outcome đúng nguồn thật.
- **Integrity:** event không bị sửa/xóa tùy tiện, có provenance, retention và quyền truy cập thích hợp.
- **Timeliness:** event đến kho audit đúng giới hạn đã cam kết; có phát hiện backlog và mất event.
- **Reviewability:** reviewer độc lập có thể chọn mẫu, đối soát, giải thích findings và lưu bằng chứng.
- **Response:** khi có hành vi bất thường hoặc pipeline lỗi, có người chịu trách nhiệm và runbook.

Audit không đồng nghĩa ghi đầy đủ nội dung request. Ghi quá nhiều token, cookie, thông tin tài liệu hoặc dữ liệu cá nhân có thể tạo thêm lỗ hổng.

## 2. Định nghĩa thế nào là PASS trong checklist production

Một mục “Đã có audit review” chỉ nên được đánh dấu **PASS** khi chứng minh được:

1. Những service, API, worker, tenant, action, loại resource và policy version nào được review.
2. Các event **bắt buộc** và event chỉ dùng telemetry/best-effort được phân loại rõ.
3. Actor được xác thực, target, action và verified tenant không lấy mù quáng từ body/URL.
4. ALLOW, DENY, lỗi đánh giá và business commit không bị nhập thành một trạng thái.
5. Mọi thay đổi role/ACL/delegation/ownership thuộc diện bắt buộc có đường audit đáng tin.
6. DENY và lỗi PDP/PIP không tạo tác động nghiệp vụ trái quyền, kể cả job và cache.
7. Audit sink/outbox có thể truy vấn; độ trễ, retry, duplicate và mất event được kiểm soát.
8. Quyền xem, export, sửa, xóa và retention của audit được giới hạn; không có raw secret.
9. Reviewer phù hợp đã thực hiện sampling, reconciliation và ghi finding hoặc xác nhận không phát hiện trong phạm vi mẫu.
10. Biên bản gắn với commit/artifact/policy và môi trường **thực sự định phát hành**.

Không có một thời hạn lưu log, thời gian giao event hoặc tỷ lệ lấy mẫu mặc định phù hợp mọi hệ thống. Cần dựa trên risk classification, yêu cầu pháp lý/hợp đồng, chính sách nội bộ và mức độ nhạy cảm. **Không tự mặc định mọi sự kiện GET ít rủi ro phải lưu vô hạn, cũng không tùy tiện sampling sự kiện cấp quyền bắt buộc.**

## 3. Xác định scope audit theo subject–action–resource–context

Ví dụ hệ thống có hai tenant:

| Principal | Vai trò | Tenant | Tài nguyên |
|---|---|---|---|
| Alice | editor active | A | Chủ sở hữu `doc-A1` |
| Bob | editor active | A | Chủ sở hữu `doc-A2` |
| Carol | admin active | A | Có quyền quản trị role trong phạm vi A |
| David | editor active | B | Chủ sở hữu `doc-B1` |
| Export worker | service identity | Được giới hạn theo job | Xử lý xuất báo cáo sau kiểm tra quyền |

Policy minh họa: editor chỉ được sửa bản nháp do mình sở hữu, nếu còn membership active trong tenant. Quyền cấp role khác quyền sửa tài liệu và cần policy riêng.

| Chiều | Giá trị phải kiểm chứng | Lỗi thường gặp |
|---|---|---|
| Subject | ID user từ authentication hoặc workload identity đã xác thực | Tin `X-User-Id` do client gửi |
| Action | `document.update`, `permission.grant`, `report.export` | Gộp mọi action thành scope `write` |
| Resource | Object thực, owner, tenant, trạng thái | Tin owner/tenant từ request body |
| Context | Membership, role, ACL, policyVersion, step-up, thời gian | Dùng role cache đã thu hồi |
| Decision | ALLOW, DENY hoặc evaluation error | Ghi timeout thành DENY thật |
| Enforcement outcome | Blocked, committed, rolled back, queued, failed | Ghi committed trước transaction |

**Tenant từ URL là tenant được yêu cầu, chưa phải tenant đã xác minh.** Nếu Alice yêu cầu `/tenants/A/documents/{id-cua-B}`, không được ghi rằng tài liệu thuộc tenant A. Với object không hiện diện trong scope đã xác minh, event dùng reason trung tính và không tự suy đoán tài nguyên của tenant khác tồn tại.

## 4. Những sự kiện reviewer cần xem

| Nhóm | Ví dụ | Mục đích review |
|---|---|---|
| Role và membership | Granted/revoked, promoted/demoted, suspended | Ai làm, cho ai, tenant nào, trước/sau |
| Quyền theo object/ACL | Document share/revoke, owner transfer | Ranh giới object và scope, hiệu lực revoke |
| Policy lifecycle | Bundle published/activated/rolled back, rule changed | Policy version, approval, artifact |
| Privileged action | Admin export, delete tenant, emergency grant | Step-up, approval, hành động được phép |
| Delegation | Delegate granted/used/revoked/expired | Grantor, grantee, action, thời hạn, replay |
| Access DENY | BOLA/IDOR, tenant mismatch, thiếu role | Phát hiện lạm dụng hoặc sai thiết kế |
| Evaluation ERROR | PDP/PIP unavailable, thiếu thuộc tính, invalid policy | Fail closed và availability |
| Sensitive access | Download dữ liệu nhạy cảm, batch export | Dấu vết truy cập phù hợp data policy |
| Worker/job | Job enqueued/executed/failed | Liên kết người khởi tạo và service principal |
| Audit control changes | Writer role, retention, sink, reviewer access thay đổi | Chống làm yếu hoặc xóa bằng chứng |

**Coverage phải gắn với từng đường thực thi:** HTTP, GraphQL/gRPC, service nội bộ, worker, scheduled job, batch, search/export, console quản trị và migration. Một route qua Gateway có audit không đồng nghĩa các đường nội bộ không đi qua Gateway cũng có.

### Decision, command và outcome là ba dữ kiện khác nhau

~~~text
permission.grant.requested    -> Yêu cầu/chủ ý thay đổi
authorization.decision        -> PDP ALLOW hoặc DENY
permission.grant.committed    -> Mutation đã commit thật
permission.grant.failed       -> Không commit vì validation/DB/error
~~~

Tương tự, `export.enqueued` không phải `export.completed`. Sự kiện quyết định ALLOW không phải bằng chứng thành công nghiệp vụ. Reviewer phải biết hệ thống ghi event **tại thời điểm nào** và dựa trên nguồn nào.

## 5. Đường đi từ PEP tới kho audit và reviewer

~~~mermaid
sequenceDiagram
    participant C as Caller
    participant E as API / PEP
    participant P as PDP
    participant DB as Repository / DB
    participant O as Durable outbox
    participant S as Audit sink
    participant R as Reviewer

    C->>E: Request có action + object ID
    E->>P: Subject/action/resource/context đã xác minh
    P-->>E: ALLOW, DENY hoặc ERROR
    alt DENY / ERROR
        E-->>C: Không thực thi business action
        E->>S: Audit deny/error theo chính sách
    else ALLOW
        E->>DB: Mutation có tenant/owner/version guard
        DB->>O: Ghi business audit event cùng transaction
        DB-->>E: Commit hoặc rollback
        O->>S: Deliver, retry và deduplicate
        E-->>C: Response theo outcome thực
    end
    S->>R: Evidence cho review window
    R->>R: Reconcile, investigate, sign-off
~~~

Thiết kế cụ thể có thể khác:

- **Transactional outbox** giúp mutation và bản ghi chờ audit trong cùng database có tính nguyên tử. Nó **không** tự đảm bảo sink nhận event ngay.
- Với DENY không có transaction nghiệp vụ, audit path có thể riêng. Nếu event DENY bắt buộc, cần thiết kế độ tin cậy tương ứng.
- Nếu một hành động high-risk phải có audit bền vững trước khi báo thành công, cần bảo đảm đó tại transaction/workflow phù hợp, không chấp nhận “fire-and-forget” thiếu xác nhận.
- Khi PDP/PIP lỗi, service **fail closed**; không có trạng thái “audit pipeline đang lỗi nên cho qua”.
- Mọi sự kiện phải qua writer identity và schema validation, không dùng một client-provided JSON làm bằng chứng quyền.

## 6. Event schema: đủ để truy vết, tránh ghi bí mật

Ví dụ một event **DENY** minh họa:

~~~json
{
  "eventId": "evt-3104",
  "eventType": "authorization.decision",
  "schemaVersion": 2,
  "eventTime": "2026-11-28T12:10:40.123Z",
  "requestId": "req-188",
  "decisionId": "dec-77",
  "service": "document-service",
  "environment": "production",
  "actor": {
    "type": "user",
    "id": "user-alice"
  },
  "action": "document.update",
  "resource": {
    "type": "document",
    "id": "doc-A2"
  },
  "verifiedTenantId": "tenant-A",
  "decision": "DENY",
  "reasonCode": "RESOURCE_NOT_VISIBLE_OR_NOT_FOUND",
  "policyVersion": "documents-v9",
  "enforcementOutcome": "blocked"
}
~~~

Trường cần thiết phụ thuộc action và data policy:

| Trường | Dùng để | Cần chú ý |
|---|---|---|
| `eventId` | Định danh, dedup | Unique trong scope có thể kiểm tra |
| `eventTime` | Thời điểm phát sinh | UTC, đồng hồ lệch, phân biệt ingest time |
| `requestId/operationId/decisionId` | Nối các tầng | Client gửi ID không phải identity proof |
| `actor` | Ai thực hiện, người hay service | Lấy từ authentication đáng tin |
| `targetSubject` | Ai được cấp/thu hồi quyền | Không nhầm actor với target |
| `action/resource` | Thao tác và đối tượng cụ thể | Hạn chế tên chứa nội dung nhạy cảm |
| `verifiedTenantId` | Ranh giới tenant xác minh | Không sao chép mù từ URL/body |
| `decision` | ALLOW hoặc DENY | Không giả DENY khi PDP timeout |
| `policyVersion` | Phiên bản thực ra quyết định | Không ghi chữ “latest” chung chung |
| `enforcementOutcome` | Blocked, committed, rolled back, queued | Không ghi success trước commit |
| `source/schemaVersion` | Provenance, đọc event theo version | Kiểm tra sender, schema, integrity |

**Không log raw JWT, refresh token, cookie, OTP, API key, toàn bộ tài liệu hoặc các thuộc tính ABAC nhạy cảm không cần thiết.** Với permission mutation, before/after nên giới hạn vào role, scope, trạng thái grant và thông tin bắt buộc cho điều tra, không nhân bản toàn bộ hồ sơ cá nhân.

### Access control của audit store

Event có thể chứa ID tài liệu hoặc người dùng không được phép lộ cho nhân viên ngoài nhiệm vụ. Vì vậy:

- Writer service chỉ có quyền cần thiết để **append**, không mặc nhiên có quyền sửa/xóa history.
- Reviewer có quyền đọc theo vai trò, tenant, mục đích và thời gian cần thiết.
- Quyền sửa retention, chính sách lưu trữ hoặc tắt sink cần kiểm soát đặc quyền riêng.
- Có integrity/immutability và backup/restore theo yêu cầu; chỉ đặt hash trong cùng nơi có thể bị sửa toàn bộ **chưa đủ** gọi là tamper-proof.
- Audit event cho việc thay đổi audit config và quyền reviewer cũng cần được kiểm tra.

## 7. Review chi tiết thay đổi role, ACL và delegation

Đối với `permission.grant`, `permission.revoke`, `role.assign`, `ownership.transfer` hoặc grant delegation, reviewer cần trả lời:

1. Actor có danh tính đã xác thực là gì? Có quyền trên **tenant và target** đó không?
2. Target là user, group, service principal hay document nào?
3. Quyền trước và sau gồm những action/resource/context nào?
4. Policy đã dùng version gì? Có kiểm tra self-grant, grant cao hơn authority của người cấp không?
5. Có yêu cầu step-up, approval hoặc separation of duties không?
6. Mutation commit hay rollback? Số hàng ảnh hưởng có phù hợp?
7. Event có `operationId` và dấu mốc liên kết với transaction không?
8. Sau revoke, cache, token, ACL và worker có dừng dùng quyền đúng thời hạn chính sách không?
9. Có sự kiện đi qua API, job, admin console hoặc migration ngoài đường thông thường không?
10. Có phát hiện bất thường như cấp admin liên tiếp, cấp chéo tenant, sử dụng break-glass hoặc grant rồi revoke ngay không?

**Một event hiện diện không chứng minh quyền đã được cấp hợp lệ.** Ví dụ Carol là admin A nhưng `role.assign` ghi target ở tenant B: cần kiểm tra lại chính sách và state, không chỉ tick “đã có audit”.

## 8. Ví dụ PostgreSQL: mutation và audit outbox nguyên tử

Mẫu sau chỉ minh họa **thu hồi role assignment**; API đã xác thực principal và PEP kiểm tra quyền `role.revoke`. Các bảng/cột là ví dụ, không phải schema tiêu chuẩn.

~~~sql
-- $1 = verified tenant ID
-- $2 = role assignment ID
-- $3 = verified actor ID
-- $4 = unique event ID
-- $5 = operation ID tạo ở server
WITH revoked AS (
    UPDATE tenant_role_assignments AS ra
    SET revoked_at = NOW(),
        revoked_by = $3
    WHERE ra.tenant_id = $1
      AND ra.id = $2
      AND ra.revoked_at IS NULL
    RETURNING ra.id, ra.tenant_id, ra.user_id, ra.role,
              ra.revoked_at
),
audit_event AS (
    INSERT INTO audit_outbox (
        event_id, operation_id, event_type, tenant_id,
        actor_id, object_type, object_id, payload, created_at
    )
    SELECT $4, $5, 'authorization.role_revoked', r.tenant_id,
           $3, 'role_assignment', r.id,
           jsonb_build_object(
             'targetUserId', r.user_id,
             'role', r.role,
             'beforeStatus', 'active',
             'afterStatus', 'revoked',
             'revokedAt', r.revoked_at
           ),
           NOW()
    FROM revoked AS r
    RETURNING event_id
)
SELECT r.id AS assignment_id, a.event_id
FROM revoked AS r
JOIN audit_event AS a ON TRUE;
~~~

Tính chất cần kiểm thử:

- `UPDATE` ảnh hưởng 0 hàng ⇒ không phát event “role revoked committed” giả. Attempt/deny nếu cần là event khác.
- Insert outbox thất bại ⇒ statement/transaction thất bại, không được cập nhật role mà mất bản ghi outbox.
- Worker gửi outbox lên audit sink có retry/dedup bằng event ID ổn định. DB commit không đồng nghĩa audit sink đã ingest.
- Ví dụ giả định `revoked_at IS NULL` là trạng thái active; nếu schema thật có suspended/expired cần đổi điều kiện và before/after.
- Việc kiểm tra quyền ở PEP phải nhất quán với tenant/role guard ở DB; không đưa actor ID từ client vào tham số `$3`.

Không suy rằng mọi sự kiện đọc đều cần nằm trong một transaction với tài liệu. Đây là ví dụ cho **thay đổi quyền có rủi ro cao**.

## 9. Reconciliation: từ thay đổi thật đến event đã nhận

Audit review không nên chỉ tìm ngẫu nhiên vài dòng log. Một cách là so sánh **ledger những mutation đã commit** với **audit event đã ingest** theo operation ID và loại action.

Giả sử dữ liệu kiểm toán thử nghiệm có bảng `permission_change_ledger` và `audit_events`; truy vấn minh họa:

~~~sql
SELECT
    c.operation_id,
    c.tenant_id,
    c.actor_id,
    c.change_type,
    c.changed_at
FROM permission_change_ledger AS c
LEFT JOIN audit_events AS a
  ON a.operation_id = c.operation_id
 AND a.event_type = c.expected_audit_event_type
 AND a.enforcement_outcome = 'committed'
WHERE c.changed_at >= $1
  AND c.changed_at < $2
  AND a.event_id IS NULL
ORDER BY c.changed_at;
~~~

Một row bị thiếu có thể là **delivery còn pending**, schema mismatch, operationId sai, event bị mất hoặc audit pipeline bị lọc. Reviewer cần xem **delivery watermark/cutoff**, thời gian nhận và mức lag được phép trước khi kết luận mất event.

Không dùng điều kiện “count mutation bằng count event” như phép chứng minh duy nhất: retry, duplicate, một business operation phát nhiều event hoặc backfill có thể làm số lượng khác nhau hợp lệ. Cần correlation, cardinality và source-of-truth được đặc tả.

Kiểm tra duplicate ingestion minh họa:

~~~sql
SELECT event_id, COUNT(*) AS copies
FROM audit_events
WHERE event_time >= $1
  AND event_time < $2
GROUP BY event_id
HAVING COUNT(*) > 1;
~~~

Một event giao lại hai lần **không tự động** nghĩa role bị sửa hai lần. Mục tiêu là bảo vệ tính đúng của audit view và cơ chế dedup, không chỉ tạo biểu đồ đẹp.

## 10. Phân biệt lỗi chính sách, lỗi PDP và business outcome

| Tình huống | Kết quả thực | Cách audit đúng |
|---|---|---|
| Không có token hợp lệ | Authentication failure | Authn failure theo hợp đồng, không bịa PDP DENY |
| User có token nhưng thiếu quyền object | Policy DENY | Decision DENY; PEP blocked |
| ID không hiển thị hoặc không tồn tại | Có thể 404 | Reason trung tính, không xác nhận private object |
| PDP/PIP timeout | Evaluation ERROR | Ghi error/timeout; PEP fail closed |
| PDP ALLOW, DB owner/version đổi | Không commit | Phân biệt decision và write failure |
| PDP ALLOW, transaction commit | Committed | Event committed bền vững đúng transaction |
| Worker export được enqueue | Queued | Không ghi export completed |
| Worker export thực thi thất bại | Failed | Không ghi successful download |

Nếu PEP ghi DENY nhưng database thực sự sửa tài liệu thì **audit review FAIL**, ngay cả khi tất cả log đều hợp lệ về mặt JSON. Ranh giới subject–action–resource–context phải đúng ở tầng thực thi, chứ không chỉ trên dashboard.

**Chốt phần kiểm tra kỹ thuật:** cần chứng minh event có nguồn đáng tin, đúng semantics, không làm lộ dữ liệu và có thể đối soát với state hoặc outcome thực. Audit review là công việc có người nhận trách nhiệm, không chỉ một pipeline chạy tự động.

## 11. Kiểm thử API: audit chính xác và không có side effect khi DENY

Ví dụ minh họa với TypeScript, Vitest và Supertest; `createIsolatedAuthorizationFixture`, `fx.audit` và repository là **test harness giả định**, không phải hàm có sẵn trong mọi dự án.

~~~typescript
import request from "supertest";
import { describe, expect, it } from "vitest";

describe("authorization audit review evidence", () => {
  it("DENY trên tài liệu của user khác không tạo update", async () => {
    const fx = await createIsolatedAuthorizationFixture();
    const before = await fx.db.documents.getRaw(fx.documents.bobDraft);
    const updatesBefore = await fx.db.businessOutbox
      .countForDocument(fx.documents.bobDraft);

    const response = await request(fx.app)
      .patch("/tenants/" + fx.tenants.A +
             "/documents/" + fx.documents.bobDraft)
      .set("Authorization", "Bearer " + fx.tokens.alice)
      .send({
        title: "Unauthorized update",
        expectedVersion: before.version
      });

    expect(response.status).toBe(404); // Contract minh họa.
    expect(await fx.db.documents.getRaw(fx.documents.bobDraft))
      .toEqual(before);
    expect(await fx.db.businessOutbox.countForDocument(
      fx.documents.bobDraft
    )).toBe(updatesBefore);

    const events = await fx.audit.findByRequestId(
      fx.lastRequestId()
    );
    expect(events).toContainEqual(expect.objectContaining({
      eventType: "authorization.decision",
      action: "document.update",
      decision: "DENY",
      enforcementOutcome: "blocked"
    }));
    expect(events).not.toContainEqual(expect.objectContaining({
      eventType: "document.updated",
      enforcementOutcome: "committed"
    }));
  });

  it("PDP timeout được ghi là ERROR và không commit", async () => {
    const fx = await createIsolatedAuthorizationFixture({
      pdpMode: "timeout"
    });
    const before = await fx.db.documents.getRaw(
      fx.documents.aliceDraft
    );

    const response = await request(fx.app)
      .patch("/tenants/" + fx.tenants.A +
             "/documents/" + fx.documents.aliceDraft)
      .set("Authorization", "Bearer " + fx.tokens.alice)
      .send({
        title: "Should not commit",
        expectedVersion: before.version
      });

    expect(response.status).toBe(503); // Contract ví dụ.
    expect(await fx.db.documents.getRaw(fx.documents.aliceDraft))
      .toEqual(before);

    const events = await fx.audit.findByRequestId(
      fx.lastRequestId()
    );
    expect(events).toContainEqual(expect.objectContaining({
      eventType: "authorization.evaluation_error",
      reasonCode: "PDP_TIMEOUT"
    }));
    expect(events).not.toContainEqual(expect.objectContaining({
      enforcementOutcome: "committed"
    }));
  });
});
~~~

Một test đọc event ngay sau HTTP chỉ hợp lệ nếu fixture có **audit adapter đồng bộ/flush có bảo đảm**. Với pipeline bất đồng bộ cần chờ **điều kiện cụ thể** đến khi watermark hoặc timeout, không dùng `sleep` ngẫu nhiên. Test chỉ mock logger chưa chứng minh sự kiện sống sót qua database/outbox/queue/sink.

### Các ca cần thêm cho role grant/revoke

- Carol cấp role hợp lệ trong tenant A: xác nhận committed state và event có actor, target, role, scope, operation ID.
- Carol cố cấp admin cho tenant B: bị DENY, không có assignment hoặc committed event.
- User tự gửi `role=admin` trong JSON body: role tự khai không trở thành verified role.
- Thu hồi role đang active: event revoked xuất hiện khi commit và quyền thực tế được thu hồi theo chính sách.
- Thu hồi lại cùng assignment: xử lý idempotency, không ghi thành công giả.
- Transaction rollback sau PDP ALLOW: không có event committed; chỉ có attempt/error nếu chính sách yêu cầu.
- Worker chết sau commit nhưng trước ACK audit: retry không làm mất event hoặc tạo committed business mutation thứ hai.
- Cache còn ALLOW sau revoke: kiểm tra dữ liệu/tenant guard và độ trễ revoke được bảo đảm.
- Đường batch, GraphQL, worker, admin console, migration: phải có cùng yêu cầu audit cho thay đổi quyền quan trọng.

## 12. Privacy, retention và kiểm soát quyền audit

Audit store cũng là tài sản nhạy cảm; nếu reviewer tenant A có thể truy vấn audit của tenant B hoặc log chứa token, chính hệ thống kiểm toán đã tạo rủi ro.

| Câu hỏi kiểm tra | Bằng chứng mong đợi |
|---|---|
| Secret có bị ghi không? | Redaction/allowlist test; không có JWT, cookie, OTP, API key |
| Reviewer có xem quá scope không? | Audit API/repository kiểm tra role, purpose, tenant và object khi cần |
| Writer có sửa/xóa event cũ không? | Quyền append riêng với quyền admin/retention |
| Ai có thể thay đổi retention? | IAM/RBAC hạn chế, change control và event ghi nhận |
| Event có bền vững sau crash/restore không? | Outbox/backup/restore drills và integrity verification |
| Dữ liệu cá nhân được lưu bao lâu? | Retention schedule theo nghĩa vụ áp dụng, loại event/data class |
| Có thể export audit ra ngoài không? | Quyền export, approval, audit truy cập audit và quy trình bảo mật |
| Review finding chứa nội dung nhạy cảm? | Evidence link được phân quyền, redacted excerpt hoặc tokenized ID |

**Retention không có một giá trị mặc định phổ quát.** Cần tính các yêu cầu hợp đồng, luật/quy định, data residency, nhu cầu điều tra, legal hold và quyền riêng tư. Một bản hash được cất cùng database do một admin toàn quyền có thể sửa chưa tự tạo bảo đảm chống giả mạo; phải xem trust boundary, key management và quyền vận hành.

### Phân quyền cho người kiểm toán

Nhóm quản trị audit nên tách những quyền:

- `audit.event.append` cho writer workload được xác thực.
- `audit.event.read` theo nhiệm vụ và tenant/data scope phù hợp.
- `audit.event.export` riêng, có kiểm soát phạm vi và mục đích.
- `audit.retention.manage` hoặc `audit.sink.configure` cho admin đặc quyền với approval.
- `audit.review.approve` chỉ cho reviewer có thẩm quyền, độc lập với người tự triển khai kiểm soát khi quy trình yêu cầu.

Đây là **tên permission khái niệm**, không phải API có sẵn của mọi cloud. Một viewer đủ quyền đọc audit để điều tra không mặc nhiên được phép xem mọi dữ liệu khách hàng hoặc sửa hệ thống phân quyền production.

## 13. Reviewer, trách nhiệm và phân tách nhiệm vụ

| Vai trò | Trách nhiệm |
|---|---|
| **Service owner** | Liệt kê entrypoint, action và code path cần bảo vệ |
| **Policy owner** | Xác nhận expected decisions và quy tắc tenant/owner/ACL |
| **Audit pipeline owner** | Chứng minh delivery, schema, retention, integrity |
| **Security reviewer** | Kiểm tra BOLA, cross-tenant, privileged actions, misclassification |
| **Data/privacy owner** | Đánh giá dữ liệu audit, quyền truy cập và thời hạn lưu |
| **Release owner** | Quyết định go/no-go dựa trên finding và evidence |
| **Risk reviewer** | Đánh giá residual risk trong thẩm quyền và yêu cầu escalation |

Một người triển khai code/audit **không nên là người duy nhất tự phê duyệt** rằng chính phần mình sửa đã vượt qua kiểm tra. Reviewer độc lập cần được xem bằng chứng gốc có quyền và có khả năng yêu cầu test lại hoặc chặn release khi thấy kết quả thiếu.

Không đồng nhất `reviewedBy` do tác giả đưa vào một YAML với chữ ký/approval từ nguồn có thẩm quyền. Dùng lịch sử approval của hệ Git/GRC/release control và kiểm soát quyền sửa hồ sơ.

## 14. Mẫu biên bản review: có scope, findings, evidence và quyết định

Đây là **mẫu YAML nội bộ minh họa**, không phải cấu hình PDP hay lệnh bật audit; tất cả ID đều giả định:

~~~yaml
reviewId: AUTH-AUDIT-REVIEW-017
service: document-service
environment: production
release:
  artifactDigest: "sha256:<verified-artifact-digest>"
  policyVersion: document-policy-v12
  changeReference: release-example-2026-11
scope:
  actions:
    - document.update
    - permission.grant
    - permission.revoke
    - report.export
  tenantCoverage: "fixture tenant A/B và tenant boundary"
reviewWindow:
  from: "2026-11-27T00:00:00Z"
  to: "2026-11-28T00:00:00Z"
checks:
  permissionMutationReconciliation: pass
  decisionVsOutcome: pass
  deniedRequestNoSideEffect: pass
  pdpErrorClassification: pass
  auditDeliveryAndRetry: pass
  integrityAndRetention: pass
  auditAccessIsolation: pass
  sensitiveDataRedaction: pass
  alertRunbookDrill: pass
findings: []
evidence:
  ciRun: restricted-ci-run-reference
  reconciliationReport: restricted-report-reference
  sampledCorrelation: restricted-evidence-bundle
  ingestionWatermark: restricted-watermark-reference
review:
  serviceOwner: service-owner-role
  securityReviewer: independent-security-reviewer-role
  reviewedAt: "2026-11-28T09:00:00Z"
  recommendation: ready-for-release-review
~~~

Để hồ sơ có giá trị, phải bảo đảm:

1. **Review window** và ingest watermark cho phép phân biệt pending với sự kiện bị mất.
2. **Evidence** được lưu an toàn, người có thẩm quyền mở và đối chiếu được.
3. **Reviewer** được xác nhận theo hệ thống quản trị, không phải chỉ chuỗi text.
4. **Artifact và policy** được đối chiếu với bản **thực sự triển khai**, không nhầm một PR đã thay đổi sau review.
5. **Findings** có severity, owner, ticket, due date, điều kiện block/re-review.
6. **Decision** ghi rõ PASS/FAIL/needs-review hoặc khuyến nghị; không ghi chung “xanh” cho mọi trạng thái.
7. Có **trigger re-review** khi đổi policy/tenant model/schema/retention/entrypoint hoặc có incident.

Không chọn một mẫu nhỏ tùy tiện rồi khẳng định không còn lỗ hổng. Ghi rõ cách lấy mẫu, độ bao phủ và giới hạn kết luận.

## 15. Go/no-go: quyết định phát hành dựa trên bằng chứng

Những phát hiện sau thường phải **chặn hoặc cô lập chức năng trước khi phát hành**, theo chính sách nội bộ:

| Blocker | Vì sao nghiêm trọng |
|---|---|
| DENY nhưng mutation vẫn commit | PEP/enforcement không hoạt động |
| Editor sửa object của user/tenant khác | BOLA/IDOR hoặc tenant boundary hỏng |
| Grant/revoke đặc quyền không có actor/target/commit evidence | Không thể quy trách nhiệm với thay đổi quyền |
| Event bắt buộc có thể mất mà không phát hiện | Audit trail thiếu tin cậy |
| PDP ERROR bị biến thành ALLOW | Fail-open authorization |
| Log chứa credential/secret | Audit trở thành kênh rò bí mật |
| Writer có thể tự sửa/xóa event quan trọng không kiểm soát | Bằng chứng có thể bị thao túng |
| Không biết policy version/artifact thực sự được review | Review không gắn với nội dung được phát hành |
| Audit reader tenant A xem được tenant B | Lộ thông tin qua kênh audit |

Có thể có **gap vận hành** được đánh giá riêng, ví dụ dashboard hiển thị event DENY chậm hơn mục tiêu trong khi outbox vẫn ghi bền vững, alert/đối soát hoạt động và không vi phạm yêu cầu bắt buộc. Một risk acceptance hợp lệ nếu có chỉ nói về **residual risk cụ thể**, có owner, thời hạn và trigger. Nó **không cấp ALLOW**, không cho phép bỏ kiểm tra owner hoặc tenant, và không thay thế required security tests.

### Phân biệt PASS, FAIL và accepted exception

- **PASS:** đủ bằng chứng các yêu cầu áp dụng đã được kiểm tra, không còn blocker chưa giải quyết.
- **FAIL:** có blocker hoặc thiếu bằng chứng trọng yếu khiến không thể khẳng định kiểm soát.
- **EXCEPTION (nếu được phép):** một control gap cụ thể được duyệt trong scope/timebox, có biện pháp bù đắp và theo dõi; các kiểm soát cốt lõi vẫn bắt buộc.
- **PENDING:** đang đợi ingest, evidence, remediation hoặc review của người có thẩm quyền; không nhầm với PASS.

Không đưa một trạng thái `accepted` trong risk register trực tiếp vào PDP để quyết định `ALLOW`.

## 16. Ma trận kiểm thử audit review production

| # | Kịch bản | Bằng chứng cần thấy |
|---|---|---|
| 1 | Alice sửa draft của chính mình ở A | ALLOW, commit đúng tài liệu, event khớp |
| 2 | Alice sửa draft Bob cùng tenant/role | DENY, no mutation, audit blocked |
| 3 | Editor A cố sửa document ở tenant B | Không lộ dữ liệu B; DENY/404 an toàn |
| 4 | Admin A cấp role đúng tenant | Actor/target/role/tenant, approval và committed outcome |
| 5 | Admin A cố cấp role B | DENY; role assignment không đổi |
| 6 | User gửi `role=admin` trong body | Không ghi hoặc tin role giả là verified |
| 7 | Thu hồi assignment active | Commit và audit revoke đối soát được |
| 8 | Revoke assignment đã bị revoke | Không ghi success mutation giả |
| 9 | Transaction grant rollback | Không có committed event |
| 10 | Outbox worker chết trước ACK | Retry, không mất event |
| 11 | Event giao hai lần | Dedup/correlation, không nhân đôi business action |
| 12 | Audit sink có lag | Watermark, phân biệt pending và mất event |
| 13 | PDP timeout khi update | ERROR và fail closed, không commit |
| 14 | PIP không tìm thấy membership cần thiết | Không dùng client role để ALLOW |
| 15 | Cache ALLOW còn sau role revoke | Test hiệu lực revoke theo contract |
| 16 | Owner đổi sau PDP ALLOW | Conditional UPDATE ngăn TOCTOU |
| 17 | Export job giả tenant/actor | Worker kiểm tra provenance + scope |
| 18 | Delegated grant hết hạn | DENY và audit use/revoke phù hợp |
| 19 | Break-glass được dùng | Approval, phạm vi, expiry và hậu kiểm |
| 20 | Request vô tình chứa JWT trong header | Event redaction loại bỏ token |
| 21 | Reviewer tenant A truy vấn audit tenant B | Audit access layer DENY |
| 22 | Writer thử sửa/xóa event cũ | Không được thực hiện |
| 23 | Thay đổi retention hoặc sink | Change control và audit infrastructure event |
| 24 | Policy version v13 khác bản review v12 | Release gate phát hiện mismatch |
| 25 | CI security checks đỏ, evidence cũ xanh | Không tái sử dụng sign-off |
| 26 | Event DENY nhưng DB đã cập nhật | Review FAIL, cần incident triage |
| 27 | Batch grant nhiều người dùng | Correlation cho từng mutation/outcome |
| 28 | Event sai thứ tự hoặc clock skew | Điều tra dựa IDs và timestamp phù hợp |
| 29 | Restore backup audit store | Kiểm tra integrity và khả năng truy vấn |
| 30 | Người sửa audit tự ký approval | Quy trình SoD phải phát hiện |

Không chỉ assert HTTP status: cần so sánh DB, outbox, object storage, queue, email hoặc external side effects theo phạm vi nghiệp vụ. Test phải có cả case ALLOW để tránh “mọi thứ đều DENY” nhưng security test vẫn xanh.

## 17. Review định kỳ sau phát hành

Review trước production là một **gate đầu vào**, không phải lời cam kết rằng phiên bản tương lai luôn đúng. Những thay đổi sau có thể phá audit:

- Endpoint GraphQL, worker, batch/export hoặc service nội bộ mới không gắn event.
- Policy version mới mở quyền, thay role/ACL/tenant model.
- Đổi event schema, storage, retention, quyền audit hoặc log filtering.
- Cache tiếp tục cho phép truy cập sau revoke.
- Pipeline CI thay đổi, source check hoặc reviewer role bị sửa.
- Vùng hạ tầng failover dùng snapshot quyền và policy cũ.
- Log vẫn ghi nhưng event mất do queue backlog và retention quá ngắn.

Một chương trình review theo rủi ro có thể kết hợp:

| Dịp | Đối tượng review |
|---|---|
| Mỗi release thay đổi phân quyền | Policy diff, security regression, audit schema và sign-off |
| Ca trực/hàng ngày cho high-risk | Permission grant bất thường, outage và mất event |
| Định kỳ theo chuẩn tổ chức | Sampling, phân quyền audit reader, retention, SoD |
| Sau revoke/role migration lớn | Event với hiệu lực quyền ở API/cache/worker |
| Sau incident/outage | Phạm vi tác động, dữ liệu thiếu, remediation |
| Khi thêm tenant hoặc data class | Scope audit, ranh giới truy cập và privacy |

**Tần suất không tự định nghĩa bằng một con số cố định cho mọi sản phẩm.** Người chịu trách nhiệm cần cân nhắc rủi ro nghiệp vụ, độ nhạy cảm và nghĩa vụ áp dụng.

### Những metric hữu ích

- Số mutation quyền không có audit event sau **ingestion watermark**.
- Độ tuổi event lâu nhất chưa giao, audit outbox backlog, delivery failure/retry.
- Lượt PDP/PIP evaluation error, phân biệt với DENY.
- Tỷ lệ event high-risk thiếu operationId hoặc verified tenant.
- Độ trễ từ role revoke commit tới event có thể truy vấn.
- Số finding chưa đóng, risk exception quá hạn, review chậm.
- Thay đổi quyền audit reader/writer, retention hoặc sink ngoài change control.
- Mismatch giữa policy decision và business outcome thực tế.

Metric label nên có cardinality thấp; không dùng raw userId, documentId hoặc token làm nhãn histogram toàn hệ thống. Các ID cụ thể phục vụ điều tra cần lưu trong kho audit được phân quyền.

## 18. Runbook khi audit review phát hiện gap

Nếu reviewer thấy một thay đổi quyền không có evidence hoặc decision/outcome sai:

1. **Dừng kết luận PASS**, định phạm vi service/action/release bị ảnh hưởng; cô lập an toàn nếu cần.
2. **Kiểm chứng enforcement trước:** PEP/PDP/DB có còn chặn cross-tenant, owner bypass và sai role không?
3. **Đối soát nguồn:** API trace, role ledger, transaction, outbox, audit sink, policy version, CI và release.
4. **Phân loại gap:** event không được phát, event pending, lost delivery, duplicate, schema mismatch, clock skew, quyền truy vấn audit sai hoặc event giả.
5. **Đánh giá incident:** nếu có khả năng mutation trái phép hoặc lộ dữ liệu, kích hoạt quy trình ứng phó.
6. **Khắc phục:** sửa policy/PEP, SQL guard, outbox, worker retry, schema, redaction hoặc quyền audit.
7. **Bổ sung test hồi quy:** chứng minh lỗi cũ làm test đỏ và bản sửa làm test xanh.
8. **Thực hiện re-review độc lập:** kiểm tra evidence mới, đóng finding hoặc chuyển cấp theo mức rủi ro.
9. **Ra lại quyết định release:** lưu reviewer, thời điểm, artifact và policy version chính xác.

Không tạo một event giả với thời gian quá khứ để che lỗi. Nếu cần **reconstruct/backfill** bằng chứng sau outage, phải đánh dấu rõ nguồn phục dựng, thời điểm thực hiện, độ tin cậy và liên kết tới record gốc để không làm sai lịch sử.

## 19. Checklist cuối trước khi đánh dấu “Đã có audit review”

- [ ] Phạm vi review gồm service, API, job, action, resource và tenant được xác định.
- [ ] Quy định event **required** và **best-effort** có bằng chứng áp dụng.
- [ ] Schema audit phân biệt actor, target, action, resource, tenant, policy version và outcome.
- [ ] Không nhầm authentication failure, PDP DENY, evaluation ERROR và committed mutation.
- [ ] Role/ACL/delegation/owner/policy changes quan trọng có audit trail đáng tin.
- [ ] Negative tests BOLA/IDOR, cross-tenant, revoked role, PDP timeout và no-side-effect đạt.
- [ ] Có correlation request → PDP/PEP → transaction → outbox/sink.
- [ ] Đối soát dữ liệu với event, tính được watermark và pending/missing.
- [ ] Đã thử retry, dedup, crash, recovery và integrity của audit pipeline.
- [ ] Không log raw secret/PII dư thừa; retention và access đáp ứng nghĩa vụ.
- [ ] Audit writer, reader, export và retention admin được phân quyền tối thiểu.
- [ ] Alert và runbook cho event loss, backlog, quyền tăng bất thường đã được thử.
- [ ] Sampling được giải thích, evidence có nguồn, time window và hạn chế rõ ràng.
- [ ] Findings có severity, owner, remediation, deadline và trạng thái.
- [ ] Reviewer có thẩm quyền, độc lập phù hợp và sign-off được xác minh.
- [ ] Sign-off gắn đúng commit/artifact/policy version và môi trường release.
- [ ] Có trigger re-review sau đổi policy, event schema, tenant model hoặc incident.
- [ ] Không dùng acceptance để bỏ PEP/PDP hoặc tenant/owner guard.

### Tự kiểm tra

1. Vì sao có dashboard 403 chưa đồng nghĩa đã có audit review?
2. Một `authorization.decision=ALLOW` khác `permission.grant.committed` thế nào?
3. Cần gì để chứng minh một event revoke thuộc một transaction thật?
4. Vì sao timeout phải được ghi là evaluation ERROR thay vì DENY?
5. Nếu audit sink chậm, bằng chứng nào phân biệt pending và missing?
6. Vì sao `COUNT(event)=COUNT(mutation)` chưa chắc là phép đối soát đủ?
7. Ai nên có quyền append, đọc hoặc xóa audit history và tại sao cần phân tách?
8. Nếu reviewer chỉ có quyền audit tenant A, việc nhìn thấy log tenant B là loại lỗi gì?
9. Policy v13 được deploy sau khi review v12 thì sign-off cũ còn giá trị không?
10. Nếu PEP trả 404 nhưng DB đã sửa tài liệu của Bob, kết luận release là gì?
11. Khi backfill event, tại sao phải giữ provenance và nhãn reconstructed?
12. Những tình huống nào cần re-review dù lần phát hành trước đã PASS?
13. Vì sao audit review không thay thế kiểm thử thực thi RBAC/ABAC tại server?
14. Risk acceptance có thể tự cấp quyền cho caller khi PDP gặp lỗi không?

**Ghi nhớ:** “Đã có audit review” là một **cổng kiểm tra production dựa trên bằng chứng**: các quyết định và thay đổi quyền được ghi đúng, giữ nguyên vẹn, đối soát với outcome thật, được người có thẩm quyền xem xét và có phương án xử lý gap. Có log chưa phải là đã review; có quyết định ALLOW chưa phải đã commit; có biên bản review **không thay thế** cưỡng chế quyền theo subject–action–resource–context ở service và database.
