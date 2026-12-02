# Large policy set: Tối ưu hiệu năng khi số lượng chính sách phân quyền lớn

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao **large policy set** gây tăng độ trễ và chi phí khi đánh giá phân quyền, kể cả trong hệ thống đã xác thực người dùng thành công.
2. Phân biệt số lượng policy rule, số lượng grant/ACL, số principal và số tài nguyên để tìm đúng nút thắt.
3. Thiết kế cách **thu hẹp tập rule ứng viên**, biên dịch policy, chuẩn hóa truy vấn thuộc tính và cache nhưng vẫn giữ nguyên ngữ nghĩa cấp quyền.
4. Đánh giá tác động của RBAC, ABAC, quyền theo object và multi-tenant đối với độ phức tạp, chỉ mục, tính nhất quán và bảo mật.
5. Đo hiệu năng theo từng công đoạn, kiểm thử tương đương quyết định và thử sức chịu tải, đồng thời triển khai thay đổi an toàn cho server.

## 1. Vấn đề: chính sách càng nhiều, quyết định càng khó mở rộng

Trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, **authentication** xác minh chủ thể là ai, còn **authorization** xác định chủ thể (`subject`) có được thực hiện hành động (`action`) trên tài nguyên (`resource`) trong ngữ cảnh (`context`) hiện hành hay không. Token hợp lệ không thay thế việc kiểm tra quyền. Mỗi lần một API đọc, sửa, xóa, xuất dữ liệu, gán role hoặc thao tác trên tenant, hệ thống vẫn phải thực thi authorization tại server.

Khi hệ thống còn nhỏ, một bộ chính sách có thể gồm vài chục quy tắc. Khi mở rộng SaaS đa tenant, số lượng rule, vai trò, grant, thuộc tính ABAC và quan hệ ACL có thể tăng nhanh. Nếu mỗi request phải quét tất cả rule, truy vấn quyền theo từng điều kiện và tạo một decision mới, latency của API có thể tăng mạnh.

**Large policy set** là tình huống số chính sách hoặc tập quyền/quan hệ cần xét đủ lớn để cách đánh giá đơn giản không còn đáp ứng yêu cầu tải, độ trễ hoặc chi phí. **Không có ngưỡng “nhiều” cố định** như 1.000 rule: mức ảnh hưởng còn tùy cấu trúc rule, độ chọn lọc, kích thước dữ liệu, số request, engine, cache, truy vấn PIP và yêu cầu nhất quán.

| Bề mặt tăng trưởng | Ví dụ | Nút thắt thường gặp |
|---|---|---|
| **Policy rule count** | Hàng nghìn rule cho từng action/tenant | Engine phải chọn và đánh giá nhiều rule |
| **Role/permission count** | Role kế thừa, tập quyền lớn | Tính quyền hiệu lực, duyệt đồ thị vai trò |
| **Grant/ACL count** | Nhiều triệu bản ghi chia sẻ object | Truy vấn quan hệ/ACL, chỉ mục, join |
| **Tenant count** | Một nền tảng cho hàng nghìn tenant | Lọc scope, cô lập dữ liệu và cache key |
| **Attribute complexity** | ABAC cần department, classification, time, approval | Truy xuất PIP, nhiều lời gọi mạng, dữ kiện thay đổi |
| **Request volume** | Hàng trăm hoặc hàng nghìn request/s tùy môi trường | CPU, bộ nhớ, pool kết nối, PDP saturation |
| **Decision fan-out** | API list trả nhiều tài nguyên, GraphQL có nhiều resolver | N+1 authorization hoặc kiểm từng object |

Ví dụ một tenant có 200 role, mỗi role mang nhiều quyền và 100.000 tài liệu với ACL riêng. Không thể chỉ “thêm cache” rồi mặc định đáp ứng yêu cầu: **phân quyền đúng đối tượng/tenant vẫn là điều kiện bắt buộc**, ngay cả khi ngân sách độ trễ chỉ vài mili giây.

### Các ngữ nghĩa an toàn không được thay đổi khi tối ưu

Tối ưu tốt phải giữ nguyên các bất biến:

- **Default deny:** không có căn cứ cho phép hợp lệ thì từ chối; không mặc định ALLOW vì thiếu dữ liệu hoặc đánh giá timeout.
- **Đúng subject/action/resource/context:** cache hay chỉ mục không thể dùng quyết định của user A, tenant A, object A để trả cho user B hoặc object B.
- **Đúng thứ tự và thuật toán kết hợp rule:** nếu áp dụng `deny-overrides` thì tìm thấy một ALLOW **chưa đủ** để bỏ qua những rule DENY liên quan.
- **Đúng thời điểm hiệu lực:** sau khi revoke role/ACL hoặc cập nhật policy, quyết định cũ không được tiếp tục ALLOW quá giới hạn hệ thống cam kết.
- **Thực thi tại server:** PDP trả quyết định nhanh không giúp ích nếu API/worker bỏ qua PEP hoặc để lọt dữ liệu qua cache nội dung.

Một thay đổi giúp p95 giảm nhưng vô tình cho phép user ở tenant A truy cập tenant B là **thất bại về bảo mật**, không phải cải thiện hiệu năng.

## 2. Phân rã thời gian một lần authorization

Một quyết định thường đi qua nhiều bước:

```mermaid
flowchart LR
    A["API / worker: PEP"] --> B["Xác thực principal và scope"]
    B --> C["Đọc tài nguyên / tenant / context"]
    C --> D["Lấy role, grant, ACL, ABAC từ PIP"]
    D --> E["Chọn policy candidates"]
    E --> F["PDP evaluate / combine"]
    F --> G["ALLOW / DENY + policy revision"]
    G --> H["PEP thực thi hoặc chặn"]
    H --> I["Audit + metrics"]
```

Độ trễ đường quan trọng có thể xem gần đúng là:

```text
T_authz ≈ T_authentication_or_session
        + T_resource_lookup
        + T_attribute_fetch
        + T_candidate_selection
        + T_rule_evaluation
        + T_combination
        + T_cache_or_network
        + T_enforcement_overhead
```

Đây là cách phân tích **thành phần**, không phải mô hình cộng đúng tuyệt đối: các bước có thể chạy song song, dùng cache, chia sẻ dữ liệu hoặc chồng lấp network. Khi đo, nên có trace để nhìn được critical path thực tế.

| Chỉ số | Ý nghĩa | Đọc thế nào cho đúng |
|---|---|---|
| `authz_duration_ms` p50/p95/p99 | Độ trễ quyết định tại PDP hoặc PEP | Phân theo action và loại resource, tránh một con số trung bình chung |
| `attribute_fetch_ms` | Thời gian truy xuất role, ACL, thuộc tính | Phát hiện N+1, join nặng hoặc phụ thuộc mạng |
| `candidate_count` | Số rule phải đánh giá sau lọc | Đo hiệu quả indexing và partition |
| `policy_evaluation_ms` | Thời gian tính rule và kết hợp kết quả | Phân biệt CPU engine với truy vấn dữ liệu |
| `cache_hit_ratio` | Tỷ lệ hit của lớp cache | Phải theo dõi stale decision, version và cách invalidation |
| `policy_bundle_load_ms` | Thời gian nạp/compile policy | Rủi ro deploy/restart, không chỉ hot-path |
| `PDP_errors` / timeout | Lỗi và giới hạn thời gian xử lý | Không được biến lỗi thành ALLOW |
| `authorization_denied` | Tỷ lệ DENY theo action/scope | Tăng có thể là chính sách đúng, không tự coi là lỗi |

**p95/p99** hữu ích vì nhiều rule nặng chỉ chạy cho các action nhất định. Một request `invoice.read` có thể nhanh, nhưng `invoice.export` phải đánh giá ACL, approval, loại dữ liệu, tenant và user-specific exception nên trở thành “đuôi dài” latency. Không giảm nghĩa vụ kiểm quyền chỉ để làm đẹp p95.

### Vì sao Big-O chỉ là điểm khởi đầu?

Giả sử có `P` rule, `A` thuộc tính cần lấy và `R` resource trong một list. Bộ đánh giá ngây thơ có thể duyệt `O(P)` rule cho mỗi decision, và API list có thể gọi `O(R)` decision riêng lẻ dẫn đến `O(R×P)` vòng đánh giá cộng nhiều truy vấn I/O.

Nhưng policy engine thực tế có thể compile/index rule, skip nhánh không liên quan, dùng quan hệ DB hoặc partial evaluation. Độ phức tạp phụ thuộc **cấu trúc bài toán**; không kết luận engine đang quét tuyến tính khi chưa đo bằng profiler hoặc trace. Số rule **có thể xem xét** không bằng số rule **thật sự được thực thi**.

## 3. Thu hẹp tập ứng viên mà vẫn giữ đúng chính sách

### 3.1. Lọc theo action, resource type, policy scope và tenant

Phần lớn policy chỉ liên quan một tập action/resource nhất định. Ví dụ rule `invoice.export` không cần được xét khi request là `project.comment.read`. Có thể xây registry/index:

```text
Index(action, resourceType, policyScope) -> candidate rule IDs

invoice.read    + invoice + global     -> [r01, r02, r08]
invoice.export  + invoice + tenant-a   -> [r12, r18, r20]
member.assign   + membership + global  -> [r30, r35]
```

Tuy vậy, **không được lọc mất các rule có khả năng chi phối kết quả**:

- Rule **toàn cục** áp dụng cho mọi tenant, như `account.disabled` hoặc `deny_if_sensitive_resource`.
- Rule **theo tenant** và các ngoại lệ được phê duyệt.
- Rule **theo resource/subject** phụ thuộc thuộc tính hoặc quan hệ ACL.
- Rule **DENY ưu tiên cao hơn** một ALLOW theo thuật toán kết hợp hiện tại.
- Rule có wildcard, kế thừa, nhóm action/resource hoặc điều kiện phủ nhiều scope.

Một phép lọc an toàn phải giữ tính **soundness**: tất cả rule có thể ảnh hưởng tới quyết định đều có mặt trong tập ứng viên. Thu hẹp sai sẽ dễ tạo **false ALLOW** (bỏ rule từ chối) hoặc **false DENY** (bỏ rule cấp quyền). Vì vậy, so sánh candidate evaluator với evaluator đầy đủ là **test bảo mật**, không chỉ test tối ưu.

Ví dụ ứng viên thực tế:

```mermaid
flowchart TD
  A["Request: invoice.export, tenant A"] --> B["Exact action/type rules"]
  A --> C["Global wildcard / guard rules"]
  A --> D["Tenant A scoped rules"]
  A --> E["Resource/ACL-specific policies"]
  B --> F["Union + dedupe rule IDs"]
  C --> F
  D --> F
  E --> F
  F --> G["Evaluate + combine with original semantics"]
  G --> H["Decision, policy revision, evidence"]
```

**Quan trọng:** Đoạn union là ý tưởng **candidate selection**. Không thể tự ý lấy “first matching ALLOW” nếu engine dùng deny-overrides hoặc các rule có thứ tự ưu tiên. Danh sách cần giữ ngữ nghĩa order/priority khi engine yêu cầu.

### 3.2. Phân vùng policy theo miền nghiệp vụ

Khi chính sách lớn, có thể chia theo:

- Service và resource family: billing/invoice, project/document, identity/membership.
- Action namespace: `invoice.read`, `invoice.export`, `role.assign`.
- Phạm vi tenant: bundle toàn cục kết hợp bundle riêng tenant.
- Loại rule: security guardrails toàn cục, rule cấp quyền nghiệp vụ, exception có hạn.

Phân vùng giúp giảm số rule cần nạp trên mỗi service và đơn giản hóa ownership. Nhưng **ranh giới phân vùng phải phản ánh đúng phạm vi bảo vệ**. Một bundle riêng của billing không được làm mất rule toàn cục cấm truy cập khi tài khoản đã khóa; policy của tenant A không được vô tình áp dụng cho tenant B.

Nếu tách thành nhiều PDP hoặc bundle, phải quy định rõ **policy combination**. Ví dụ:

```text
Decision:
  if global_guardrails == DENY: DENY
  else evaluate scoped policy using documented combining algorithm
  if a required input/policy is unavailable: apply explicit fail policy
```

Đây là một **chiến lược thiết kế minh họa**, không phải semantics mặc định của mọi policy engine. Một hệ thống có explicit DENY, priority, obligations hoặc kết quả `INDETERMINATE` cần quy định cách kết hợp đầy đủ, không thay mọi kết quả bằng boolean rồi đoán.

### 3.3. Biên dịch, chuẩn bị sẵn rule và partial evaluation

Một số policy engine hỗ trợ compile policy, indexing hoặc **partial evaluation**: áp dụng trước những dữ kiện ổn định, chỉ để lại điều kiện cần input tại request. Ví dụ phần policy không đổi và action cố định có thể được chuẩn bị trước, trong khi `subject.tenant_id`, `resource.owner_id` và trạng thái ACL hiện hành phải được đưa vào lúc quyết định.

Lưu ý:

1. **Không đưa thuộc tính động thành hằng số một cách vô ý**, như thời điểm cấp role, `valid_until` hoặc tenant của resource đã chuyển.
2. Tập dữ kiện đã “đóng băng” phải có version và invalidation phù hợp.
3. Cùng chính sách và cùng dữ kiện, evaluator đã tối ưu phải cho **cùng kết quả** với evaluator tham chiếu.
4. Benchmark **hot-path** và cả chi phí compile/load/reload; compile nhanh ở startup không bù được tình trạng policy stale kéo dài.

Khi policy được triển khai qua nhiều instance, artifact và revision cần bất biến. “Compile một lần” chỉ an toàn nếu evaluator thực sự dùng đúng revision đang có hiệu lực, không tiếp tục chạy logic cũ sau khi thay đổi policy đã được kích hoạt.

## 4. Tối ưu dữ liệu quyền: RBAC, ABAC, ACL và tenant

### 4.1. RBAC: tính quyền hiệu lực có kiểm soát

Khi có nhiều role và role kế thừa, một quyết định có thể yêu cầu mở rộng role graph. Các cách cải thiện:

- Duy trì biểu diễn quan hệ role/permission có chỉ mục theo `subject_id`, `role_id`, `permission` và `tenant_id` phù hợp.
- Tránh truy vấn một lần cho mỗi role; batch-read role membership và role-permission mapping theo request.
- Nếu tính trước effective permissions, cần invalidation khi role membership hoặc quan hệ role kế thừa thay đổi.
- Giữ scope tenant/organization và resource trong dữ liệu quyền, không biến `admin` của tenant A thành `admin` toàn hệ thống.
- Kiểm soát đồ thị role kế thừa để tránh vòng lặp và quyền được cấp gián tiếp không chủ ý.

**Trade-off:** Materialized permissions giúp giảm phép nối/duyệt role nhưng có thể bị **stale grant** sau revoke. Với hành động nhạy cảm, phải đáp ứng hợp đồng hiệu lực revoke, không đơn thuần chờ cache hết hạn.

### 4.2. ABAC: tránh gọi PIP tuần tự và đọc thuộc tính sai nguồn

Một policy ABAC có thể phụ thuộc `department`, `employment_status`, `resource.classification`, `tenant`, `business_hours` và `approval`. Nếu mỗi điều kiện gọi một microservice, thời gian chờ có thể lớn hơn thời gian engine tính rule.

Các lựa chọn:

- **Batch/fetch có kế hoạch:** nạp những thuộc tính cần thiết trong ít lời gọi hơn, có giới hạn.
- **Memoization trong cùng request:** một thuộc tính cùng nguồn/version có thể dùng lại, tránh N+1.
- **Schema theo action:** chỉ nạp thuộc tính cần cho những rule có thể áp dụng, nhưng vẫn bao phủ global deny.
- **Nguồn có thẩm quyền:** thông tin tenant, owner, trạng thái account không được nhận tùy ý từ client.
- **Ngữ nghĩa thiếu thuộc tính:** thiếu `classification` không được tự coi là `public`; phải xử lý theo policy, thường là không cấp quyền.

Nếu có caching thuộc tính ABAC, key phải chứa phạm vi thích hợp (subject/resource/tenant, version, locale/time nếu ảnh hưởng) và thời hạn không vượt qua ranh giới hiệu lực như `grant.valid_until`. Không cache quyết định phụ thuộc ngữ cảnh thời gian đến sau điểm hết hạn.

### 4.3. ACL theo object: truy vấn quan hệ thay vì tải tất cả

Trong hệ thống tài liệu, mỗi resource có thể được share với nhiều user/group. Không khả thi nếu tải toàn bộ ACL của mọi tài liệu vào bộ nhớ rồi mới lọc. Truy vấn thường nên bắt đầu từ **object hiện tại** hoặc từ **tập object được phép** theo ràng buộc đáng tin cậy.

Ví dụ SQL minh họa quyền đọc trực tiếp theo user hoặc group:

```sql
SELECT EXISTS (
  SELECT 1
  FROM document_acl a
  WHERE a.tenant_id = :tenant_id
    AND a.document_id = :document_id
    AND a.action = 'document.read'
    AND (
      a.subject_user_id = :user_id
      OR a.subject_group_id IN (
        SELECT gm.group_id
        FROM group_memberships gm
        WHERE gm.user_id = :user_id
          AND gm.tenant_id = :tenant_id
      )
    )
) AS has_direct_or_group_read;
```

Đây là **một kiểm tra ACL**, không phải toàn bộ authorization. Hệ thống vẫn cần đánh giá account/session, policy global, tenant của **document thật**, hạn hiệu lực grant, deny rule và các điều kiện nghiệp vụ. Tham số `:tenant_id` phải được xác định từ bối cảnh đáng tin cậy; không lấy từ input client mà chưa kiểm.

Chỉ mục có thể cân nhắc trên `document_acl(tenant_id, document_id, action)`, `group_memberships(tenant_id, user_id, group_id)`, thêm chỉ mục theo subject/filter thực tế tùy plan. Cần dùng `EXPLAIN (ANALYZE)` trong môi trường kiểm thử phù hợp để kiểm số row scan, selectivity và thời gian truy vấn; không áp dụng cứng một bộ index cho mọi DB.

### 4.4. Multi-tenant: phân vùng không được phá vỡ isolation

Với tenant lớn, tách partition/index theo tenant có thể giúp hạn chế dữ liệu cần quét. Tuy nhiên:

- Mỗi request cần xác định principal thuộc tenant nào và resource thực thuộc tenant nào.
- Query/filter phải ràng buộc **tenant của dữ liệu**, không chỉ có `tenant_id` trong token hoặc URL.
- Cache key phải phân biệt tenant và resource; không dùng ALLOW từ tenant A cho tenant B.
- Các rule toàn cục (khóa tài khoản, classification nhạy cảm, deny theo rủi ro) vẫn áp dụng sau partition.
- Quyền ngoại lệ xuyên tenant phải có scope, approver, thời hạn và audit; không “thay tenant ID” để bỏ qua logic.

Tối ưu dữ liệu bằng partition có thể giảm thời gian truy vấn, nhưng **không phải biện pháp authorization tự thân**. Quy tắc quyền vẫn phải được kiểm chứng trước khi trả hoặc sửa dữ liệu.

## 5. Tối ưu API danh sách: tránh N+1 và lọc sau phân trang

Một trong những lỗi hiệu năng và phân quyền phổ biến là API danh sách:

1. Truy vấn 100 tài nguyên không kèm ràng buộc quyền.
2. Với từng tài nguyên, gọi PDP/PIP riêng.
3. Bỏ các object bị DENY và trả về những object còn lại.

Việc này có thể gây **N+1** truy vấn hoặc hàng chục/hàng trăm lời gọi RPC. Nghiêm trọng hơn, nếu ứng dụng **phân trang trước khi lọc theo quyền**, user có thể thấy page rỗng, bỏ sót tài nguyên hợp lệ, hoặc bị lộ thông tin qua count/cursor và thời gian phản hồi.

### 5.1. Đưa predicate được phép xuống tầng truy vấn

Nếu một rule có thể biểu diễn an toàn bằng SQL (ví dụ cùng tenant, owner hoặc ACL), có thể dùng prefilter ở database để chỉ truy xuất object ứng viên. Ví dụ minh họa:

```sql
SELECT d.id, d.title, d.tenant_id
FROM documents d
WHERE d.tenant_id = :effective_tenant_id
  AND (
    d.owner_id = :subject_user_id
    OR EXISTS (
      SELECT 1
      FROM document_acl a
      WHERE a.document_id = d.id
        AND a.tenant_id = d.tenant_id
        AND a.subject_user_id = :subject_user_id
        AND a.action = 'document.read'
        AND a.revoked_at IS NULL
    )
  )
ORDER BY d.created_at DESC, d.id DESC
LIMIT :page_size;
```

**Giới hạn quan trọng:** Truy vấn này mới mô tả **một phần** policy giả định. Nó chưa biểu diễn group grants, explicit deny, policy toàn cục, điều kiện ABAC, hết hạn ACL hoặc session. Chỉ được sử dụng làm tập kết quả cuối khi đã chứng minh predicate SQL **tương đương đầy đủ** với quyền đọc theo policy có hiệu lực; nếu chỉ là prefilter, các object còn lại **vẫn phải qua PDP/PEP** để không trả dữ liệu trái phép.

Để **không bỏ sót** các tài nguyên được phép, một prefilter trung gian cần là **superset** của tập ALLOW (mọi object có thể được phép đều lọt qua); sau đó PDP lọc chính xác. Prefilter chặt quá có thể gây **false DENY**. Ngược lại, query có explicit deny/wildcard phức tạp không được tự “dịch đại” thành SQL mà bỏ qua các điều kiện quan trọng.

Trong các bài toán danh sách lớn, có thể:

- Dùng query compiler được kiểm thử để sinh predicate tương đương khi tập policy cho phép.
- Dùng batch `authorizeMany` thay cho gọi một lần cho mỗi object.
- Tách dữ liệu dùng để kiểm quyền khỏi payload nhạy cảm: chưa được phép thì không tải/serialization nội dung bí mật.
- Giữ phép sắp xếp ổn định và thiết kế phân trang trên tập được phép; không lấy 20 row rồi trả 3 row sau lọc và coi đó là một page đầy đủ.
- Cẩn thận với `COUNT(*)` và cursor: metadata có thể làm lộ số tài nguyên ngoài quyền nếu tính trên toàn bảng.
- Với search/full-text indexing, filter kết quả theo authorization trước khi trả snippet, facet, highlight và tổng số kết quả.

### 5.2. Phân biệt batch check và batch authorize

**Batch check** gom nhiều câu hỏi thành một lời gọi để giảm round trip; **batch authorize** phải bảo đảm mỗi cặp `(subject, action, resource, context)` vẫn được xét độc lập về mặt chính sách. Không được lấy một `ALLOW` ở item đầu rồi mặc nhiên chấp nhận cả batch.

Ví dụ một batch 100 tài liệu:

```json
{
  "subject_id": "user-42",
  "action": "document.read",
  "resources": [
    { "id": "doc-a", "tenant_id": "tenant-a" },
    { "id": "doc-b", "tenant_id": "tenant-b" }
  ]
}
```

Trường `tenant_id` trong ví dụ chỉ có thể được tin nếu API/PDP **đã nạp nó từ nguồn server**, không phải cho client tự xây toàn bộ danh sách rồi coi là sự thật.

Kết quả batch có thể là:

```json
{
  "policy_revision": "v42",
  "decisions": [
    { "resource_id": "doc-a", "effect": "ALLOW" },
    { "resource_id": "doc-b", "effect": "DENY" }
  ]
}
```

PEP chỉ được trả dữ liệu của `doc-a` khi quyết định còn hiệu lực; không được dùng `ALLOW` của cả batch để truy cập `doc-b`. Nếu bundle policy hoặc nguồn quyền thay đổi giữa các item, cần định nghĩa snapshot/consistency cho batch và xử lý đúng theo hợp đồng.

## 6. Thiết kế bộ chọn rule ứng viên có thể kiểm chứng

Một cách tiếp cận là **tạo index theo revision của policy**, chọn candidate theo action/resource/tenant, sau đó đưa toàn bộ candidate vào evaluator giữ nguyên ngữ nghĩa. Ví dụ dưới là **pseudo-TypeScript**, không phải API mặc định của engine cụ thể:

```ts
type Effect = "ALLOW" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";
type RequestContext = {
  subjectId: string;
  action: string;
  resourceId: string;
  resourceType: string;
  tenantId: string;
};

type PolicyBundle = {
  revision: string;
  index: CandidateIndex;
  allRules: readonly Rule[];
};

async function authorize(
  request: RequestContext,
  bundle: PolicyBundle
): Promise<"ALLOW" | "DENY"> {
  const facts = await loadAuthoritativeFacts(request);
  // Verify resource tenant, membership, grant and account state.
  if (!facts.isTrustedAndComplete) return "DENY";

  const candidates = bundle.index.findUnion({
    action: request.action,
    resourceType: facts.resource.type,
    tenantId: facts.resource.tenantId,
    includeGlobalGuards: true,
    includeWildcardRules: true,
    includeResourceRules: true
  });

  // Combine all relevant effects by the policy's documented semantics.
  // This evaluator understands explicit DENY, no-match, error and priorities.
  const effect: Effect = await evaluateWithOriginalSemantics({
    request, facts, candidates, policyRevision: bundle.revision
  });

  // Example fail policy for sensitive endpoints:
  // indeterminate/not-applicable cannot grant access.
  return effect === "ALLOW" ? "ALLOW" : "DENY";
}
```

Đoạn mã giả định `CandidateIndex.findUnion` đã được xây đúng và `evaluateWithOriginalSemantics` thực hiện đầy đủ thuật toán kết hợp được phê duyệt. Điều kiện `isTrustedAndComplete` chỉ là abstraction: trong một policy thực, có thể có thuộc tính **không bắt buộc**; phải phân biệt dữ kiện nào bắt buộc với dữ kiện nào có giá trị mặc định được quy định. Không nên bắt mọi attribute có mặt nếu rule không cần nó.

**Nguyên tắc thiết kế index:**

1. **Không bỏ wildcard/global deny.** Rule áp dụng cho mọi action hoặc mọi tenant phải luôn được đưa vào nếu có thể ảnh hưởng quyết định.
2. **Không lấy tenant từ client.** Chọn candidate theo resource tenant và principal membership đáng tin cậy.
3. **Không bỏ thứ tự.** Với first-applicable hoặc priority-based policy, thứ tự từ index phải tương đương tập đầy đủ.
4. **Không chuyển INDETERMINATE thành ALLOW.** Timeout hoặc thiếu rule/attribute phải theo fail policy đã định nghĩa.
5. **Có version bất biến.** Index và policy bundle phải có **cùng revision/digest**; không dùng index v42 với rule của v43.
6. **Đo và kiểm tra tương đương.** So kết quả với evaluator tham chiếu trên cả trường hợp cấp quyền và từ chối, không chỉ một vài request “happy path”.

### 6.1. Vì sao tìm thấy ALLOW sớm có thể sai?

Giả sử:

```text
r1: ALLOW document.read nếu có role viewer của tenant A
r2: DENY document.read nếu document.classification = secret
combining algorithm: deny-overrides
```

Nếu index ưu tiên `r1` và trả ALLOW ngay, người dùng có thể đọc tài liệu secret dù `r2` có hiệu lực. Tương tự, nếu partition chỉ theo tenant A mà `r2` là rule toàn cục, `r2` có thể bị loại khỏi candidates.

**Thiết kế đúng** phải gom cả `r1` và `r2` (nếu cùng phạm vi hành động/tài nguyên), đánh giá các điều kiện liên quan rồi kết hợp. Nếu engine hỗ trợ short-circuit thì chỉ được dùng khi **đúng semantics**, ví dụ gặp một explicit DENY quyết định trong cấu hình deny-overrides có thể dừng theo quy tắc engine nếu không có nghĩa vụ/side-effect giải thích cần xét thêm. Không tự đưa short-circuit vào ngoài engine chỉ vì nhanh.

### 6.2. Kết quả giải thích và obligation

Một số policy trả thêm `reason_codes`, `matched_rule_ids`, `obligations` hoặc `advice`. Hai engine cùng trả ALLOW có thể vẫn **khác ngữ nghĩa** nếu một bên bỏ nghĩa vụ mask dữ liệu hoặc ghi audit bổ sung.

Vì vậy, khi test tính tương đương cần so **toàn bộ output có ý nghĩa bảo mật**, không chỉ boolean:

```text
reference: DENY, reason=CLASSIFICATION_BLOCK, revision=v42
optimized: DENY, reason=CLASSIFICATION_BLOCK, revision=v42
=> tương đương cho case này

reference: ALLOW, obligation=MASK_PII
optimized: ALLOW, obligation=NONE
=> KHÔNG tương đương, dù đều ALLOW
```

Không log nguyên dữ liệu nhạy cảm hoặc toàn bộ policy trace trong môi trường production nếu người xem log không có quyền. Có thể dùng reason ID và revision để phục vụ kiểm toán, còn trace chi tiết chỉ bật ở môi trường/luồng được kiểm soát.

## 7. Cache giúp nhanh nhưng có thể làm sai quyền

Những lớp cache thường gặp:

| Lớp | Có thể cache gì? | Rủi ro cần kiểm tra |
|---|---|---|
| Compiled policy | AST, bytecode, index theo revision | Index/rule lệch revision, rollout chưa đồng bộ |
| Role/grant cache | Effective roles/permissions của user theo tenant | Revoke role nhưng cache chưa mất hiệu lực |
| Attribute cache | Department, tenant membership, object owner/status | ABAC dùng thuộc tính cũ |
| ACL/relationship cache | Quyền trên object hoặc group | Object được chuyển owner, user bị gỡ share |
| Decision cache | ALLOW/DENY trên request tương đương | Sai key, stale ALLOW, bỏ context/time |
| HTTP/content cache | Response đã qua authorization | Trả dữ liệu riêng tư cho principal/tenant khác |

### Khóa cache phải phản ánh phạm vi quyết định

Một key kiểu `userId + action` **không đủ** cho object-level authorization. Nói chung cần phân biệt được:

```text
subject / session or relevant authz version
action
resource identity + resource tenant
policy revision
grant/ACL/attribute versions (nếu quyết định phụ thuộc)
context dimensions ảnh hưởng quyết định (time/approval/classification...)
```

Không nhất thiết nối tất cả trường thô vào cache key; một cơ chế **version/epoch** hoặc validation trước khi dùng cache có thể thay thế. Điều quan trọng là không tái sử dụng `ALLOW` cho **hai yêu cầu có kết quả policy khác nhau**.

### TTL và thời điểm thu hồi

Khi user mất role ở `t_commit`, mọi request mới từ `t_effective` phải theo quyền mới theo hợp đồng. Nếu hệ thống cam kết thu hồi tức thời, cache không được giữ ALLOW cho đến khi hết TTL dài; cần invalidation/version check đủ mạnh. Nếu chấp nhận trễ `W`, phải đo và đảm bảo không có stale ALLOW **sau** giới hạn đó.

Giả sử một grant chỉ hiệu lực đến 11:00, cache quyết định ALLOW được tạo lúc 10:59 với TTL 10 phút. Cache vẫn phải hết hiệu lực đối với grant đó **không muộn hơn 11:00** (theo semantics `valid_until`). TTL kỹ thuật không thể làm tăng quyền đã hết hạn.

### Race: invalidation đến trước kết quả cũ được ghi cache

```mermaid
sequenceDiagram
    participant P as PDP A
    participant S as Policy / grant source
    participant C as Decision cache
    participant B as API B
    P->>S: Read grant version 10
    Note over P,S: PDP A chậm trước khi cache write
    S-->>C: Revoke grant v11 + invalidate
    P->>C: Store ALLOW(v10) sau invalidate
    B->>C: Authorize request mới
    C-->>B: ALLOW(v10) cũ - lỗi
```

Chỉ “xóa key trên revoke” chưa xử lý race này. Các lựa chọn phòng vệ gồm monotonic version/epoch, kiểm version lúc ghi **và** đọc, fencing hoặc cơ chế nhất quán tương đương. Khi lỗi Redis, event bus hoặc kho quyền, cần có **fail policy** rõ cho endpoint nhạy cảm; không được tự dùng bản ALLOW cũ vô hạn.

### Cache theo tenant và tránh rò rỉ dữ liệu

Trong multi-tenant SaaS, một cache dùng `resourceId` trùng giữa hai tenant có thể trả nhầm dữ liệu hoặc quyết định. Sử dụng định danh resource không đụng nhau hoặc key bao gồm tenant phù hợp; **vẫn xác minh resource thật**. Cache nội dung cần xét danh tính, tenant, role, dữ liệu riêng tư và HTTP cache headers; quyết định authorization đúng ở origin không giải quyết một CDN chia sẻ response sai.

**Tóm lại:** tối ưu bằng cache chỉ thành công khi có **ngữ nghĩa hiệu lực** và cách kiểm chứng tương đương như khi gọi PDP trực tiếp.

## 8. Triển khai phân tán và độ tin cậy dưới tải

Một policy set lớn còn có chi phí **phân phối và nạp**. Nếu mỗi instance tải một bundle lớn khi khởi động, có thể xảy ra memory spike, cold start kéo dài, tải registry hoặc không đồng bộ revision.

### Chuẩn bị và kích hoạt policy có phiên bản

Chu trình khuyến nghị:

1. Build artifact có `policy_revision` và digest bất biến.
2. Kiểm tra cú pháp, tính đúng đắn, compatibility và benchmark trong CI/staging.
3. Nạp/compile **bên cạnh** phiên bản đang hoạt động ở từng instance, theo giới hạn bộ nhớ.
4. Sau khi xác minh thành công, chuyển active revision **nguyên tử trên từng instance**.
5. Cập nhật index/cache cùng version; tránh trộn index cũ với rule mới.
6. Canary một nhóm instance/tenant có kiểm soát; quan sát latency lẫn decision delta.
7. Sau mốc hiệu lực, bảo đảm mọi PEP liên quan không phục vụ decision từ phiên bản không còn được chấp nhận.

Chuyển nguyên tử ở từng process **không đồng nghĩa** toàn hệ thống đổi cùng lúc. Cần có hợp đồng propagation, dấu thời gian, metric revision lag và cách xử lý replica stale. Với policy **thu hẹp quyền khẩn cấp**, không tiếp tục route hành động nhạy cảm vào replica cũ khi nó có thể trả ALLOW trái phép.

### Kiểm soát tài nguyên hệ thống

Các chiến thuật vận hành:

- **Giới hạn request concurrency** tới PDP/PIP, queue có giới hạn và timeout được xác định theo mức rủi ro; không biến timeout thành ALLOW.
- **Prefetch/batch** những thuộc tính hay quan hệ được dùng cùng nhau, nhưng tránh đọc thừa dữ liệu nhiều tenant.
- **Backpressure** khi PDP bão hòa; ưu tiên đảm bảo tính đúng và tính sẵn sàng của hành động thiết yếu hơn việc bỏ kiểm quyền.
- **Warm-up an toàn** compiled bundle/index; không cần warm decision ALLOW của user thật khi không có căn cứ.
- **Capacity planning:** đo CPU, heap, GC pause, pool DB/RPC, thời gian build index và đồng bộ policy khi số rule tăng.
- **Phân tách cache và policy data:** không dùng chung cache key namespace giữa môi trường hoặc tenant có isolation khác nhau.

Một hệ thống tách PDP trung tâm có thể tăng số replica và cân bằng tải; PDP nhúng có thể tránh network hop nhưng làm tăng bộ nhớ của mọi API/worker. Đánh giá cả **tổng chi phí cụm**, không chỉ thời gian một request khi load thấp.

## 9. Benchmark có ý nghĩa: đo nhanh hơn nhưng không đổi kết quả

### 9.1. Xác định workload trước khi tối ưu

Không thể tối ưu tốt nếu chỉ chạy cùng một request ALLOW lặp lại trong cache nóng. Workload phải đại diện cho:

- **Kích thước policy:** bộ nhỏ, vừa và lớn (chẳng hạn 100, 1.000, 10.000 rule trong tập dữ liệu **mô phỏng**, không phải ngưỡng chuẩn).
- **Tỷ lệ action:** read, write, delete, export, share, role assignment và các action đặc quyền.
- **Kết quả:** đủ ca ALLOW, explicit DENY, default DENY và lỗi thiếu thuộc tính.
- **Tenant:** tenant nhỏ/lớn, tenant không có rule riêng, tenant có nhiều exception, nhiều tenant chạy đồng thời.
- **Độ chọn lọc:** action mà chỉ vài rule khớp, action có wildcard/global guard hoặc policy phức tạp.
- **Quan hệ ACL:** object không có ACL, ACL lớn, membership nhóm lồng nhau, resource chuyển owner.
- **Context ABAC:** các thuộc tính động, grant có thời hạn và policy phụ thuộc giờ.
- **Cache:** cold, warm, cache miss, invalidation, policy reload, instance restart.
- **Mức tải:** 1 request, nhiều request đồng thời, đỉnh tải kéo dài, request burst và tỷ lệ lỗi phụ thuộc.
- **Luồng fan-out:** list, search, GraphQL resolver, export job và batch check.

Trước khi đo, xác định **SLO/giới hạn tải** theo nhu cầu sản phẩm: ví dụ `p95 authorization <= 20 ms` tại một workload mô tả rõ (giá trị **minh họa**, không phải tiêu chuẩn chung). Nếu toàn API chỉ có 50 ms budget thì không nên chấp nhận một PDP gọi mạng mất 100 ms; nhưng cũng không được hi sinh yêu cầu deny sau revoke để đạt con số đó.

### 9.2. Phương pháp benchmark có thể lặp lại

Một thử nghiệm nên tách hai loại đo:

**Microbenchmark** đo riêng candidate selection, compile/index, evaluator và cache lookup với dữ liệu giả lập cố định. Có ích để xác định thay đổi code có thực sự giảm CPU/allocations.

**End-to-end load test** chạy từ PEP qua PDP/PIP/DB/cache/worker như production, với dữ liệu phân quyền đã xác định. Chỉ bài test end-to-end mới thể hiện round trip, bottleneck pool kết nối, network và side effect ở đường thực thi.

Quy trình:

1. Cố định policy revision, dữ liệu fixture, seed, cấu hình tài nguyên, phiên bản service/engine và giới hạn connection pool.
2. Tạo dữ liệu có phân bố thực tế: các tenant không đồng đều, role phổ biến và role hiếm, một số object có ACL đặc biệt.
3. Chạy warm-up có kiểm soát; đo riêng cold và warm, không trộn kết quả.
4. Tăng tải theo từng bậc và giữ đủ lâu để thấy GC, cache và pool ổn định; ghi request rate thực tế và số request hoàn tất.
5. Thu thập p50/p95/p99, CPU, memory, network/DB calls, cache hit/miss, `candidate_count`, lỗi timeout và policy revision.
6. **So kết quả với evaluator tham chiếu** và xác minh không có ALLOW sai, không trả dữ liệu trái tenant.
7. Lặp nhiều lần và phân tích dao động; chỉ kết luận nhanh hơn khi điều kiện benchmark tương đương.

Ví dụ cách ghi dữ liệu benchmark **giả định**, không phải số đo của một hệ thống có thật:

| Phiên bản thử nghiệm | Policy rules | Candidates/request (p95) | PDP p95 | API p95 | Sai lệch quyết định |
|---|---:|---:|---:|---:|---:|
| Baseline full scan | 10.000 | 10.000 | 70 ms | 145 ms | 0 trong tập thử |
| Indexed candidates | 10.000 | 64 | 12 ms | 70 ms | 0 trong tập thử |
| Indexed + PIP batch | 10.000 | 64 | 9 ms | 42 ms | 0 trong tập thử |

Điểm cần đọc từ bảng: giảm candidates **chưa chắc** giảm API latency tương ứng vì PIP, DB và network có thể vẫn chiếm phần lớn thời gian. “0 trong tập thử” **không chứng minh** tương đương cho mọi input; cần tăng độ phủ bằng property-based và kiểm thử ranh giới.

### 9.3. Dữ liệu đo phải an toàn

Không đưa token thật, mật khẩu, thông tin người dùng nhạy cảm hoặc policy secret vào trace/benchmark report. Dùng dữ liệu kiểm thử hoặc dữ liệu đã được xử lý theo chính sách. Tách metric ở mức action/tenant bằng **nhãn có giới hạn cardinality**; không biến `user_id`, `resource_id` hay `policy_rule_id` có hàng triệu giá trị thành label Prometheus trực tiếp. Với chi tiết per-request, dùng trace/log đã kiểm quyền và lấy mẫu phù hợp.

## 10. Kiểm thử tính đúng đắn trước, trong và sau tối ưu

### 10.1. Differential testing với evaluator tham chiếu

Khi đổi từ full scan sang candidate-indexed evaluator, cần xác minh **cùng dữ kiện, cùng policy revision, cùng semantics** cho cùng quyết định và obligation. Cách làm hiệu quả là giữ một đường đánh giá tham chiếu trong môi trường test (không nhất thiết dùng trên hot-path production) và so với đường đã tối ưu.

Ví dụ **pseudo-Vitest/TypeScript**; `fixture`, `referenceEngine`, `optimizedEngine` là adapter của dự án:

```ts
import { describe, it, expect } from "vitest";

describe("large policy set optimization", () => {
  it("giữ nguyên quyết định và obligation của policy đầy đủ", async () => {
    const policy = await fixture.policyBundle({
      revision: "v42",
      ruleCount: 10000,
      includeGlobalDeny: true,
      includeTenantOverrides: true
    });

    const testCases = await fixture.authorizationScenarios({
      tenants: ["tenant-a", "tenant-b"],
      includeAllow: true,
      includeExplicitDeny: true,
      includeMissingAttributes: true,
      includeExpiredGrants: true,
      includeResourceOwnershipChanges: true
    });

    for (const scenario of testCases) {
      // Freeze time and input facts so both paths see identical context.
      const snapshot = await fixture.freezeTrustedFacts(scenario);
      const baseline = await referenceEngine.evaluateAll(policy, snapshot);
      const optimized = await optimizedEngine.evaluateIndexed(policy, snapshot);

      expect(optimized.effect).toBe(baseline.effect);
      expect(optimized.obligations).toEqual(baseline.obligations);
      expect(optimized.policyRevision).toBe(baseline.policyRevision);
    }
  });
});
```

Tập test cần bao gồm cả rule **wildcard**, **global deny**, priority, nhiều ALLOW/DENY khớp, grant trực tiếp, group membership, role inheritance, object ACL và rule theo tenant. Nếu engine trả explanation/reason code, so các phần có ngữ nghĩa bắt buộc, đồng thời chấp nhận các khác biệt trình bày vô hại đã được định nghĩa rõ.

### 10.2. Property-based và metamorphic testing

Ngoài fixture cố định, có thể sinh dữ liệu ngẫu nhiên có seed để kiểm các tính chất:

- **Bổ sung một rule không liên quan** đến action/resource không làm đổi quyết định hiện tại.
- **Đổi tenant của resource** từ cùng tenant sang khác tenant không thể biến một request trái phép thành ALLOW khi không có ngoại lệ hợp lệ.
- **Thêm global deny phù hợp** trong cấu hình deny-overrides phải làm kết quả cuối là DENY.
- **Thu hồi grant duy nhất** không thể khiến cùng hành động tiếp tục ALLOW sau mốc hiệu lực.
- **Thay đổi thứ tự dữ liệu index** không làm đổi kết quả nếu semantics rule là không phụ thuộc thứ tự; ngược lại phải bảo toàn thứ tự khi policy dùng priority/first-applicable.
- **Cùng revision và facts snapshot** cho ra cùng quyết định dù đến API A hay B, trừ khác biệt được đặc tả rõ trong thời gian rollout.

Các tính chất cần gắn điều kiện đầy đủ. Ví dụ “thêm rule DENY luôn dẫn đến DENY” chỉ đúng khi rule đó **thực sự áp dụng** và thuật toán kết hợp của policy cho DENY ưu tiên. Không áp một giả định sai lên engine rồi coi kết quả đúng là bug.

### 10.3. Security regression ở API và worker

Đường tối ưu vẫn phải được kiểm tại PEP. Dưới đây là ma trận gợi ý:

| Mã | Kịch bản | Kết quả bảo mật bắt buộc |
|---|---|---|
| LP-01 | User tenant A đọc object A có quyền | ALLOW; đúng dữ liệu |
| LP-02 | User A đọc object tenant B | DENY/404, không trả dữ liệu B |
| LP-03 | Viewer thử `invoice.export` không có grant | DENY, không tạo file |
| LP-04 | Role viewer và global deny classification cùng khớp | DENY theo deny-overrides |
| LP-05 | Rule wildcard bị bỏ khỏi index thử nghiệm | Differential test FAIL, không phát hành tối ưu |
| LP-06 | Resource thiếu tenant/owner/attribute bắt buộc | Không ALLOW vì thiếu dữ kiện |
| LP-07 | ACL document A cho phép, document B không | Quyết định độc lập theo từng object |
| LP-08 | User đổi role/tenant khi cache nóng | Không dùng ALLOW vượt mốc hiệu lực |
| LP-09 | Policy v43 siết quyền, instance B còn v42 | B không phục vụ ALLOW stale sau mốc bắt buộc |
| LP-10 | Grant hết hạn trong khi decision cache chưa hết TTL | DENY từ `valid_until` |
| LP-11 | Query list có cả object A/B | Chỉ trả object có quyền, count/cursor không lộ object B |
| LP-12 | Batch `authorizeMany` gồm item được và không được phép | Mỗi item có quyết định độc lập |
| LP-13 | PDP/PIP mất kết nối hoặc timeout | Không tự ALLOW; side effect không xảy ra |
| LP-14 | Revoke quyền sau enqueue trước khi worker export | Worker áp dụng policy theo hợp đồng, không tạo export trái phép |
| LP-15 | Reload policy index v42/v43 trong cùng process | Không trộn revision/index; có audit version |
| LP-16 | Hai tenant có ID resource giống nhau trong fixture | Cache không dùng ALLOW chéo tenant |
| LP-17 | API trả 403 sau khi mutation đã commit | FAIL: không được có side effect |
| LP-18 | Độ tải vượt ngưỡng và circuit breaker hoạt động | Không bỏ kiểm quyền để tăng throughput |

Lưu ý test phải phân biệt `401` (chưa xác thực/token không hợp lệ) với `403` (đã xác thực nhưng không đủ quyền); `404` có thể phù hợp khi che sự tồn tại tài nguyên. Không thay kết quả deny bằng lỗi authentication để che lỗi RBAC/ABAC.

### 10.4. Kiểm thử tính đúng cho danh sách lớn

Một ca rất quan trọng với search/list:

```text
Dataset: 100 documents có cùng truy vấn tìm kiếm.
Document 1..60: user có thể đọc
Document 61..100: user không có quyền
API list: page size 20, sắp xếp ổn định.

Expected:
- Qua các page, user thấy đủ 60 tài liệu được phép, không lặp/thiếu.
- Không có content, highlight hay file URL của 40 tài liệu bị cấm.
- Total count/cursor (nếu công bố) theo tập được phép, không làm lộ 40 tài liệu.
- Mỗi item được kiểm tra theo policy/context còn hiệu lực.
```

Nếu API lấy một page 20 object trước rồi lọc ra 3 object, không có quyền khẳng định trang sau hoạt động đúng chỉ vì “3 object đều hợp lệ”. Đây là khác biệt giữa **bảo mật trên từng item** và **ngữ nghĩa list/pagination đúng**. Khi dữ liệu thay đổi đồng thời, đặc tả cần nói rõ consistency/cursor behavior và kiểm thử các ranh giới.

## 11. Chẩn đoán khi policy set lớn làm hệ thống chậm

Khi có sự cố latency, không nên vội áp dụng cache quyết định trên toàn hệ thống. Dựa trên tracing và metrics để xác định nút thắt:

| Triệu chứng | Giả thuyết nên kiểm chứng | Bước điều tra |
|---|---|---|
| PDP CPU cao, `candidate_count` gần bằng số rule | Rule selection không được index hoặc wildcard quá rộng | Profile evaluator, đo branch/lookup, kiểm độ chọn lọc |
| PIP latency cao, DB/RPC tăng theo số resource | N+1 attribute/ACL lookup | Trace từng resource, batch read, kiểm query plan |
| p99 tăng khi reload policy | Compile/index hoặc GC gây dừng | Đo bundle load, heap, active revision và startup |
| List endpoint chậm và page không đều | Filter quyền sau phân trang | Kiểm SQL, predicate, count và cursor |
| Cache hit cao nhưng vẫn chậm | CPU combine/serialization hoặc backend bottleneck | Trace hot-path sau cache, không chỉ nhìn hit ratio |
| Cache hit cao, xuất hiện ALLOW sai sau revoke | Stale decision / invalidation race | So grant/policy version và từng PEP, tái hiện warm–revoke–assert |
| Nhiều DENY đột ngột sau deploy | Policy semantics, rule precedence hoặc candidate index sai | Differential test trước/sau revision và audit reason |
| Một replica trả ALLOW, replica khác DENY | Version skew, cache nội bộ hoặc nguồn thuộc tính khác nhau | Kiểm digest, revisions, source versions và cache per replica |
| Memory tăng khi số tenant lớn | Mỗi tenant giữ bản policy/bundle trùng lặp | Đo heap theo bundle, dùng shared immutable base khi phù hợp |
| PDP timeout dưới tải | Saturation ở CPU, pool hoặc network | Load test theo bậc, backpressure, capacity planning, fail policy |

### Thứ tự tối ưu thực tế

Một lộ trình giảm rủi ro có thể là:

1. **Xác minh correctness trước:** định nghĩa rõ policy semantics, endpoint nào thực thi, hợp đồng revoke và tenant scope.
2. **Đo bottleneck:** thêm tracing phân tách PIP/DB, selection, evaluation, cache và network; thu profile với workload đại diện.
3. **Sửa N+1 và query path:** batch thuộc tính, thêm index có căn cứ, tránh đọc toàn bộ ACL.
4. **Giảm policy candidates:** index theo action/resource/scope và giữ global/wildcard rules.
5. **Compile/partial evaluation:** tối ưu rule tĩnh nhưng bảo đảm invalidation dữ kiện động.
6. **Cache có kiểm soát:** bắt đầu từ compiled policy và thuộc tính ít thay đổi; decision cache chỉ khi đã có freshness/version phù hợp.
7. **Tăng năng lực xử lý:** scale PDP/PIP, giới hạn concurrency, tối ưu bundle load, không dùng fail-open.
8. **Chứng minh equivalence + rollout:** differential tests, canary, shadow evaluation không gây side effect, giám sát cả latency lẫn ALLOW/DENY sai.

Những thay đổi hiệu năng cần được **review như thay đổi chính sách** khi chúng có thể tác động đến đường ra quyết định. Một cache key mới hoặc phép lọc candidates sai có thể tạo lỗ hổng nghiêm trọng ngang với việc bỏ một điều kiện tenant trong rule.

## 12. Bài tập tổng hợp: Policy set lớn cho SaaS nhiều tenant

### Bối cảnh

Một hệ thống quản lý tài liệu có:

- 2.000 tenant; các tenant có kích thước và số resource khác nhau.
- 20.000 policy rule tổng cộng, gồm global guard, rule theo action/resource và một số ngoại lệ tenant có thời hạn.
- Nhiều ACL trên từng tài liệu, cùng role viewer/editor/admin theo tenant.
- Endpoint `GET /documents` trả danh sách có phân trang; `POST /documents/:id/export` tạo job xuất file.
- Chính sách: user phải có quyền đọc trên từng tài liệu; tài liệu `classification=restricted` không được xuất nếu chưa có phê duyệt phù hợp; service account worker không được bỏ qua quyền của user khởi tạo.

Một bản đo **giả định** cho thấy `GET /documents` có p95 cao vì API gọi PDP cho từng item; PDP lại lấy membership/ACL qua nhiều RPC. Nhóm phát triển đề xuất:

1. Chia policy theo tenant và chỉ nạp rule của tenant mà client gửi trong header.
2. Tạo index theo `action` và trả kết quả ngay khi gặp một ALLOW.
3. Cache `ALLOW` theo `userId + action` trong 10 phút.
4. Lấy 20 tài liệu từ database, lọc qua PDP rồi trả về trang hiện tại.
5. Nếu PDP timeout, cho phép request để tránh downtime.

### Câu hỏi thực hành

1. Với từng đề xuất, xác định **rủi ro bảo mật hoặc tính đúng chức năng**.
2. Thiết kế candidate selection an toàn hơn, trong đó xử lý global deny, rule theo tenant và resource ACL.
3. Nêu ít nhất **bốn chỉ số benchmark** và hai loại workload cần đo.
4. Viết một test trường hợp **ALLOW bị thu hồi** và một test **list phân trang** để chứng minh tối ưu không phá vỡ quyền.
5. Đề xuất một kế hoạch rollout theo giai đoạn và tiêu chí rollback/containment khi policy mới sửa lỗi cấp quyền sai.

### Hướng dẫn lời giải

**Câu 1 – Nhận diện rủi ro:**

| Đề xuất | Vấn đề | Hướng thay thế |
|---|---|---|
| Lọc tenant theo header client | Client có thể tự khai tenant khác; bỏ global guard | Dùng tenant của resource và membership đã xác minh, kết hợp global rules |
| Dừng ở ALLOW đầu tiên | Bỏ explicit DENY/priority; sai combining algorithm | Đánh giá và kết hợp mọi rule có thể ảnh hưởng theo semantics |
| Cache `userId + action` 10 phút | Không phân biệt resource/tenant/context và revoke | Key/version đủ scope, invalidation, giới hạn hiệu lực |
| Page DB rồi mới lọc quyền | Page thiếu item, count/cursor dễ lộ dữ liệu hoặc bỏ sót | Query prefilter sound/tương đương, batch check và phân trang trên tập ALLOW |
| PDP timeout thì ALLOW | Biến lỗi hệ thống thành lỗ hổng quyền | Fail policy không cấp quyền khi không thể xác minh, kiểm tải |

**Câu 2 – Candidate selection:** lấy union các rule đúng action/resource type, wildcard và global deny, rule scope tenant từ nguồn tin cậy, rule theo resource/ACL và ngoại lệ có hiệu lực. Dedupe, giữ priority/combining semantics rồi đánh giá theo facts authoritative. Dùng evaluator tham chiếu để so decision và obligations. Index được xây bất biến theo revision và không dùng lại khi policy cập nhật.

**Câu 3 – Benchmark:** đo p50/p95/p99 latency, candidate count, số PIP/DB RPC, CPU/heap/GC, cache hit và stale decision, số lỗi timeout, effective policy revision. Workload nên bao gồm (a) đọc/list với nhiều object và ACL không đồng đều, (b) export nhạy cảm có global deny/ABAC cùng thay đổi grant, thêm cold/warm cache và tải đồng thời.

**Câu 4 – Kiểm thử:**

```text
Test stale ALLOW:
  Given user có quyền document.export trên doc-A; API/worker cache ALLOW
  When grant bị revoke và nguồn quyền đã commit
  Then sau mốc hiệu lực, mọi PEP/replica/worker phải DENY
  And không tạo export job, file hoặc URL tải trái phép

Test list:
  Given dataset gồm object ALLOW và DENY xen kẽ, nhiều tenant
  When gọi tất cả page với page size cố định
  Then mọi item trả về đều thuộc tập ALLOW
  And các item ALLOW xuất hiện đủ, không lặp/thiếu theo semantics phân trang
  And count/cursor/snippet không làm lộ object bị DENY
```

**Câu 5 – Rollout:** chạy differential tests giữa full evaluator và indexed evaluator trên fixture và dữ liệu đại diện đã được bảo vệ; chạy load test; triển khai staging và canary có đo revision/latency/decision delta; xác minh cache invalidation, export worker và ranh giới tenant. Nếu thay đổi tối ưu gây **ALLOW sai**, dừng hoặc cô lập đường xử lý nhạy cảm, chuyển sang evaluator đã được chứng minh an toàn và kiểm tra tác động. Tránh **rollback mù** về một policy revision cũ đã biết cho phép truy cập trái phép chỉ vì tỷ lệ DENY tăng.

### Bài học từ tình huống

Hiệu năng kém có thể bắt nguồn từ **truy vấn thuộc tính** hoặc **số lần ra quyết định** hơn là bản thân số rule. Kế hoạch tốt phải giảm công việc không cần thiết mà vẫn giữ các **guardrails toàn cục**, kiểm quyền trên đúng đối tượng và đảm bảo việc thu hồi có hiệu lực đúng hạn.

## 13. Checklist cho large policy set

1. **Đo đúng nguồn chi phí:** tách evaluation, candidate selection, PIP/DB/RPC, cache, network và PEP; thu thập p50/p95/p99.
2. **Định nghĩa correctness:** default deny, explicit deny, priority, obligations, scope tenant/object và hợp đồng hiệu lực revoke.
3. **Không lọc sai candidates:** global/wildcard rules, exceptions, rule theo tenant, resource/ACL và deny-overrides vẫn được xét.
4. **Index và compile theo version:** policy artifact, candidate index và evaluator không được trộn các revision.
5. **Tối ưu truy vấn thuộc tính:** batch, memoization trong request, SQL index có kiểm chứng, tránh N+1.
6. **Bảo vệ list/search:** kiểm quyền trước khi trả content, pagination/count/cursor đúng trên tập kết quả được phép.
7. **Cache an toàn:** key đủ scope hoặc có version check; TTL không vượt ranh giới hiệu lực; xử lý revoke và race invalidation.
8. **Multi-tenant isolation:** không tin tenant từ client, tránh cache reuse chéo tenant, ngoại lệ xuyên tenant có phạm vi rõ.
9. **Fail policy rõ ràng:** PDP/PIP lỗi, timeout, thiếu thuộc tính không được tự mở quyền cho thao tác nhạy cảm.
10. **Kiểm thử tính tương đương:** evaluator tham chiếu, property-based, ALLOW/DENY, obligations và negative tests qua API/worker.
11. **Đo ở tải thực tế:** cold/warm, rule set lớn, fan-out, grant/ACL thay đổi, policy reload và nhiều replica.
12. **Triển khai an toàn:** canary/shadow có kiểm soát, quan sát revision lag và security outcomes; có phương án containment nếu phát hiện ALLOW sai.

**Ghi nhớ:** Bài toán **large policy set** không phải “làm sao quét 20.000 rule nhanh hơn bằng mọi giá” mà là **chỉ đánh giá phần chính sách thật sự liên quan trong khi giữ nguyên quyết định và biện pháp bảo vệ**. Tối ưu authorization thành công phải vừa giảm độ trễ và chi phí, vừa chứng minh không mở quyền trái phép theo subject, action, resource, context, object và tenant.
