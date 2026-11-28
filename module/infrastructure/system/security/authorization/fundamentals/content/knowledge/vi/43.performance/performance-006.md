# List filtering cost: chi phí lọc danh sách theo quyền truy cập

## 1. Vì sao lọc danh sách theo quyền vừa khó vừa tốn kém?

Một API trả **một tài liệu** có thể lấy resource, gọi policy engine rồi cho phép hoặc từ chối. Nhưng khi trả **danh sách tài liệu**, server phải bảo đảm *từng phần tử* đều được phép xuất hiện trong kết quả. Với hàng trăm nghìn bản ghi, việc đánh giá lần lượt cho từng object có thể tạo ra nhiều truy vấn, chậm phân trang và khiến cache/search/index khó đồng bộ.

Trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, quyết định phân quyền xét **subject (chủ thể), action (hành động), resource (tài nguyên), context (ngữ cảnh)**. Việc một người đã xác thực không đồng nghĩa họ được xem mọi hàng. RBAC, ABAC, quyền sở hữu/chia sẻ object và ranh giới tenant phải được thực thi **ở server**, kể cả với `GET /documents`, tìm kiếm, export hay API thống kê.

**List filtering cost** là tổng chi phí cần bỏ ra để trả về *chỉ những phần tử chủ thể được phép xem*; bao gồm I/O database, số lần gọi PDP, truy xuất role/ACL/thuộc tính, bộ nhớ, CPU, phân trang, tính tổng số kết quả và đồng bộ cache. Bài toán không chỉ là tối ưu độ trễ: **lọc nhanh nhưng làm rò rỉ dữ liệu không phải một kết quả đúng**.

Ví dụ giả định:

- Database có 1.000.000 tài liệu thuộc nhiều tenant; user có quyền xem 1.000 tài liệu.
- Frontend yêu cầu 20 tài liệu mới nhất.
- Nếu service tải toàn bộ 1.000.000 dòng, kiểm tra quyền từng dòng rồi chọn 20 dòng, hiệu năng rất kém và tiêu thụ bộ nhớ lớn.
- Nếu service chỉ lấy 20 dòng đầu tiên từ DB **trước** khi kiểm tra quyền, có thể nhận 0–3 dòng hợp lệ dù còn nhiều tài liệu hợp lệ ở các trang sau; đồng thời `totalCount` có thể làm lộ số tài liệu chưa được phép xem.

**Mục tiêu đúng:** thực thi authorization đủ sớm để không lộ dữ liệu, nhưng tổ chức điều kiện/truy vấn sao cho chi phí tăng theo lượng dữ liệu *có liên quan* thay vì toàn bộ bảng khi có thể.

## 2. Phân biệt lọc nghiệp vụ, lọc tenant và lọc quyền đối tượng

Một danh sách có thể có nhiều điều kiện, nhưng không nên đánh đồng:

| Tầng lọc | Ví dụ | Yêu cầu bảo mật |
|---|---|---|
| Lọc nghiệp vụ | `status=ACTIVE`, `type=DOCUMENT`, tìm theo tiêu đề | Thường phục vụ nhu cầu người dùng; không tạo quyền truy cập. |
| Lọc tenant | `resource.tenant_id = authorized_tenant_id` | Chỉ dùng tenant đã xác minh và kiểm tra membership; không tin query param. |
| RBAC | Role `viewer` được đọc tài liệu loại `INTERNAL` trong tenant | Role phải có phạm vi và hiệu lực đúng; không áp dụng role tenant A cho B. |
| ABAC | `classification=RESTRICTED` đòi hỏi MFA cấp 2 | Dùng context/thuộc tính đáng tin và đúng thời điểm. |
| Object-level / ACL | `owner_id = subject.id` hoặc có grant đọc cụ thể | Kiểm tra từng object hoặc quan hệ được biểu diễn bằng truy vấn tương đương. |
| Policy composition | Explicit deny, rule ưu tiên, quan hệ cha–con | Bộ lọc phải có cùng ngữ nghĩa với PDP; không tự đơn giản hóa sai rule. |

Lọc `WHERE tenant_id = ...` là **điều kiện cần** của một ứng dụng multi-tenant thông thường, chưa đủ để cấp quyền đọc mọi hàng trong tenant đó. Ngược lại, chỉ lọc theo owner mà không kiểm tra tenant có thể sai nếu ID hoặc dữ liệu quyền được tái sử dụng qua các tenant.

### Một chính sách mẫu xuyên suốt bài

Cho phép `document:list` hiển thị document khi:

1. Subject đã xác thực và được xác minh thuộc `tenant-A` đang hoạt động.
2. Resource thuộc `tenant-A`, trạng thái `ACTIVE`.
3. Subject là **owner**, được cấp ACL `document:read`, **hoặc** có role `viewer` trong tenant và tài liệu `INTERNAL`.
4. Nếu `classification=RESTRICTED`, yêu cầu `mfaLevel >= 2` kể cả khi là owner hoặc được cấp ACL.
5. Các điều kiện explicit deny khác (nếu có) vẫn phải được áp dụng; mọi trường hợp không hợp lệ bị từ chối.

Đây là **policy minh họa**. Một hệ thống thật phải bổ sung logic khi có group, ACL kế thừa, trạng thái chia sẻ, tenant override và những quy tắc deny khác. Danh sách và endpoint đọc chi tiết nên có cùng định nghĩa quyền xem từng tài liệu, trừ khi sản phẩm có action `list`/`read` khác nhau được mô tả rõ.

## 3. Ba chiến lược lọc và chi phí tương ứng

| Chiến lược | Cách hoạt động | Độ phức tạp/rủi ro chính | Khi nào phù hợp |
|---|---|---|---|
| **Filter-after-fetch** | DB lấy candidate, app/PDP kiểm tra từng object rồi bỏ phần tử không hợp lệ | I/O lớn, N+1, phân trang không đầy, có nguy cơ lọt metadata/count | Tập ứng viên rất nhỏ; dùng có kiểm soát, **không** tải toàn bảng. |
| **Query pushdown** | Biên dịch điều kiện quyền thành `WHERE`, `EXISTS`, JOIN/RLS ngay trên DB | Cần bảo đảm tương đương ngữ nghĩa policy; query/index phức tạp | Quyền có thể diễn đạt chính xác bằng dữ liệu quan hệ đáng tin cậy. |
| **Hybrid / candidate + PDP** | DB áp dụng các điều kiện chắc chắn, PDP kiểm tra chi tiết nhóm ứng viên | Có thể phải quét nhiều batch, khó tính count/page ổn định | ABAC/policy phức tạp không thể chuyển toàn bộ xuống DB. |

Một **bộ lọc trước (prefilter)** trong chiến lược hybrid phải được thiết kế cẩn thận: để giữ đủ kết quả, prefilter cần là một **điều kiện cần** của mọi `ALLOW` (tập ứng viên là **superset** của các hàng được phép), không được tự ý lọc bỏ hàng hợp lệ. Ví dụ tenant và trạng thái là điều kiện cần trong policy ở phần trên; `owner_id = user` **không** phải điều kiện cần vì user có thể đọc qua ACL hoặc role.

Đồng thời, prefilter **không được thay thế bước PDP cuối** nếu nó mới kiểm tra được một phần điều kiện. Hai trường hợp phải phân biệt:

- **Exact pushdown:** truy vấn thực thi toàn bộ policy với ngữ nghĩa tương đương, có thể trả thẳng những hàng đã được cho phép.
- **Conservative candidate pushdown:** DB chỉ giảm ứng viên; mỗi hàng cuối cùng phải qua policy đầy đủ trước khi được đưa vào response.

## 4. Mô hình hóa chi phí để chọn phương án

Có thể ước lượng chi phí khái niệm:

\[
T_{list} \approx T_{db} + T_{entitlements} + N_{eval}\,t_{eval} + T_{serialize} + T_{network}
\]

Trong đó `N_eval` là số object cần PDP đánh giá và `t_eval` là chi phí đánh giá trung bình; tổng thực tế còn phụ thuộc chạy song song, cache, contention, network và độ lệch dữ liệu. Nếu mỗi object còn gọi DB riêng để tìm ACL/owner, chi phí xuất hiện dạng **N+1 queries**: một truy vấn lấy danh sách cộng khoảng `N` truy vấn phụ. Độ trễ có thể tăng mạnh khi `N` lớn và có tranh chấp kết nối.

Giả sử mật độ tài liệu được phép trong tập candidate là `p = 0,001` (0,1%) và kết quả phân bố ngẫu nhiên đồng đều. Để tìm được 20 bản ghi hợp lệ bằng cách quét tuần tự, số candidate kỳ vọng khoảng `20 / p = 20.000`. **Đây chỉ là minh họa toán học**, không phải benchmark; dữ liệu thực có thể tập trung theo tenant hoặc thời điểm nên số quét khác hẳn. `LIMIT 20` **trước** khi lọc quyền thường không cho ra 20 kết quả hợp lệ.

Với exact query pushdown, DB có thể tận dụng index để chỉ đọc phần nhỏ dữ liệu. Tuy nhiên, `OR`, join ACL lớn, thuộc tính ABAC thay đổi và sort phức tạp có thể khiến query chậm; cần xem execution plan thực tế, không mặc định mọi điều kiện SQL đều hiệu quả.

### Các chỉ số chi phí cần phân biệt

- **Số candidate được quét** khác **số hàng trả về**, nhất là khi dùng hybrid.
- **Số lần đánh giá policy** khác **số lần gọi mạng**: một batch request vẫn có thể thực hiện N phép kiểm tra hoặc N lần lookup bên trong.
- **Chi phí count** khác **chi phí lấy một trang**: `COUNT(*)` trên tất cả hàng hợp lệ có thể phải quét nhiều hơn truy vấn trả 20 hàng.
- **Tỉ lệ cache hit** chỉ có ích nếu kết quả cache còn hợp lệ khi role, resource, policy hoặc context đổi.
- **P95/P99** và dữ liệu tenant có ACL rộng thường quan trọng hơn latency trung bình trong đo lường thực tế.

## 5. Sai lầm phổ biến: phân trang trước rồi mới lọc quyền

Mã sau có vẻ đơn giản nhưng tạo ra cả rủi ro hiệu năng lẫn tính đúng đắn:

```ts
// KHÔNG PHÙ HỢP CHO LIST LỚN: phân trang candidate rồi mới authorize.
async function listDocumentsUnsafe(user: User, page: number) {
  const rows = await db.documents.findMany({
    skip: page * 20,
    take: 20,
    orderBy: { updatedAt: "desc" }
  });

  const visible = [];
  for (const row of rows) {
    if (await policyEngine.canRead(user, row)) visible.push(row);
  }

  return {
    data: visible,
    totalCount: await db.documents.count() // NGUY HIỂM: có thể tiết lộ count tổng.
  };
}
```

Vấn đề gồm: (1) không lọc tenant ở DB; (2) `take: 20` chạy trước authorization khiến trang thưa hoặc rỗng giả; (3) `skip` trên dữ liệu chưa được phép xem có thể làm thông tin phân trang và kết quả biến đổi khó giải thích; (4) N lần PDP gọi có thể chậm; (5) trả `totalCount` toàn hệ thống có thể tiết lộ quy mô dữ liệu khác tenant; (6) vòng lặp load toàn bộ row, kể cả trường nhạy cảm, vào tầng app trước khi kiểm tra quyền.

Một số hệ thống dùng **giải pháp tệ hơn**: tải toàn bộ bảng về memory rồi `.filter(...)`. Cách này còn gây áp lực RAM, GC, kết nối DB, response timeout và làm tăng phạm vi dữ liệu nhạy cảm mà service xử lý. Không thể “sửa” bằng cách ẩn bớt kết quả ở frontend vì response server đã chứa dữ liệu.

## 6. Query pushdown: lọc quyền ngay trong truy vấn SQL

Với policy mẫu ở mục 2, một truy vấn PostgreSQL có thể diễn đạt chính xác các điều kiện owner, ACL, role và MFA **nếu các predicate phản ánh đầy đủ policy hiện hành**:

```sql
-- :authorized_tenant_id, :subject_id, :has_viewer_role, :mfa_level
-- đều do server xác minh; KHÔNG đọc quyền trực tiếp từ body/query client.
SELECT d.id, d.title, d.updated_at
FROM documents AS d
WHERE d.tenant_id = :authorized_tenant_id
  AND d.status = 'ACTIVE'
  AND (
       d.owner_id = :subject_id
       OR EXISTS (
            SELECT 1
            FROM document_acl AS a
            WHERE a.tenant_id = d.tenant_id
              AND a.document_id = d.id
              AND a.subject_id = :subject_id
              AND a.permission = 'document:read'
              AND a.revoked_at IS NULL
       )
       OR (:has_viewer_role = TRUE AND d.classification = 'INTERNAL')
  )
  AND (d.classification <> 'RESTRICTED' OR :mfa_level >= 2)
ORDER BY d.updated_at DESC, d.id DESC
LIMIT :page_size_plus_one;
```

Điều kiện `tenant_id`, `status`, owner/ACL/role và MFA được kiểm tra trước khi đưa hàng vào kết quả. `EXISTS` thường tránh nhân bản hàng như một JOIN ACL một-nhiều, nhưng hiệu năng phụ thuộc index và thống kê dữ liệu. `:page_size_plus_one` dùng để xác định còn trang tiếp theo; **không** cấp quyền trả những hàng chưa qua policy.

**Điều kiện áp dụng:** truy vấn này chỉ là exact pushdown đối với **policy mẫu đã nêu**, khi ACL lưu đầy đủ và role/MFA đã xác minh đúng phạm vi; nếu policy còn explicit deny, group membership, owner thuộc namespace khác, quyền kế thừa từ folder hay giới hạn theo workflow thì phải thêm các điều kiện tương ứng hoặc dùng bước PDP bổ sung. Không được mặc nhiên coi SQL là đủ chỉ vì nó chứa `tenant_id` và `owner_id`.

### Từ `EXISTS` đến index

Index cần dựa trên query plan và tần suất truy cập. Các lựa chọn **để bắt đầu thử nghiệm** có thể là:

```sql
CREATE INDEX idx_documents_tenant_status_updated
  ON documents (tenant_id, status, updated_at DESC, id DESC);

CREATE INDEX idx_document_acl_subject_permission
  ON document_acl (tenant_id, subject_id, permission, document_id)
  WHERE revoked_at IS NULL;

CREATE INDEX idx_documents_tenant_owner
  ON documents (tenant_id, owner_id, updated_at DESC, id DESC);
```

Đây **không phải bộ index bắt buộc**; chúng tăng chi phí ghi, storage và bảo trì. Các truy vấn nhiều `OR` có thể không dùng index như kỳ vọng. Cần đánh giá `EXPLAIN (ANALYZE, BUFFERS)` trên **dữ liệu thử nghiệm không nhạy cảm** có phân bố tương tự production, kiểm tra số hàng quét, heap fetch, sort và khả năng kế hoạch bị lệch khi tenant lớn/nhỏ khác nhau. Chỉ chạy phân tích tác động cao trên production khi có quy trình vận hành phù hợp.

### Row-Level Security (RLS) và tenant

RLS của database có thể là lớp bảo vệ bổ sung: ngăn query vô ý trả hàng thuộc tenant khác, kể cả khi một endpoint quên điều kiện WHERE. Nhưng RLS chỉ an toàn khi **DB role không bypass RLS**, tenant/subject context được thiết lập từ server đáng tin và được reset đúng khi kết nối tái sử dụng. Nó cũng cần quy tắc cập nhật, kiểm toán và kiểm thử riêng.

RLS **không tự thay thế** policy cấp chức năng (ví dụ chỉ `admin` mới được `report:export`) hoặc các điều kiện ABAC phụ thuộc MFA/request context mà DB không biết. Khi dùng RLS, kiểm thử phải bao phủ pool connection, transaction, đường background job và thao tác bulk.

## 7. Khi không thể chuyển toàn bộ policy xuống database

Có những điều kiện khó biểu diễn chính xác trong SQL: quan hệ quyền ở external authorization service, chính sách ABAC phức tạp, quyết định dựa trên chứng thực MFA mới nhất hoặc rule phụ thuộc engine khác. Khi đó, **hybrid filtering** là hướng thực tế:

```mermaid
flowchart TD
  A[Request list từ subject đã xác thực] --> B[Resolve tenant, roles, policy/context]
  B --> C[DB prefilter theo điều kiện cần đáng tin]
  C --> D[Candidate batch có sort ổn định]
  D --> E[Batch PDP evaluate: subject/action/resource/context]
  E --> F{ALLOW?}
  F -->|Có| G[Thêm vào trang kết quả]
  F -->|DENY| H[Không trả row cho client]
  F -->|ERROR| X[Fail closed, báo lỗi hoặc dừng theo hợp đồng]
  G --> I{Đủ page hoặc hết candidate?}
  H --> I
  I -->|Chưa| C
  I -->|Đủ| J[Response chỉ gồm authorized rows + cursor an toàn]
```

Tối ưu thường dùng **batch evaluate** để giảm overhead mạng và tránh N+1 load metadata. Tuy nhiên, batch API phải bảo đảm policy đánh giá **riêng từng resource**, không dùng kết quả cho object đầu tiên để cấp quyền cả batch. Giới hạn batch size và concurrency để tránh PDP/DB bị quá tải khi tỷ lệ hàng hợp lệ thấp.

### Skeleton TypeScript cho phương án hybrid

```ts
type Candidate = { id: string; tenantId: string; updatedAt: string };
type Verdict = "ALLOW" | "DENY" | "ERROR";

async function listVisibleDocuments(
  principal: VerifiedPrincipal,
  pageSize: number,
  cursor: DbCursor | null
) {
  const safePageSize = Math.min(Math.max(pageSize, 1), 50);
  const results: Candidate[] = [];
  let scanCursor = cursor; // cursor trỏ tới candidate cuối ĐÃ XÉT.
  let exhausted = false;

  while (results.length < safePageSize && !exhausted) {
    // Phần prefilter phải là tập bao của mọi resource có thể ALLOW.
    const batch = await documentRepository.listCandidates({
      authorizedTenantId: principal.activeTenantId,
      status: "ACTIVE",
      after: scanCursor,
      limit: 100
    });

    if (batch.length === 0) {
      exhausted = true;
      break;
    }

    // PDP nhận thông tin resource đáng tin và đánh giá từng candidate.
    // evaluateBatch phải trả verdict theo đúng ID/version đầu vào.
    const decisions: Map<string, Verdict> =
      await policyEngine.evaluateBatch(principal, "document:read", batch);

    for (const row of batch) {
      scanCursor = { updatedAt: row.updatedAt, id: row.id };
      const verdict = decisions.get(row.id);
      if (!verdict || verdict === "ERROR") {
        throw new AuthorizationUnavailableError(); // fail closed
      }
      if (verdict === "ALLOW") results.push(row);
      if (results.length === safePageSize) break;
    }

    // Có thể còn candidate trong batch chưa xét nếu trang đã đầy.
    // Không kết luận hết dữ liệu chỉ dựa trên batch ngắn lúc đó.
    if (results.length === safePageSize) break;
    if (batch.length < 100) exhausted = true;
  }

  return {
    items: results,
    // Cursor phía client phải được mã hóa/đóng gói an toàn ở API layer.
    nextCursor: exhausted ? null : scanCursor
  };
}
```

**Giới hạn minh họa quan trọng:** ví dụ chỉ cho thấy ý tưởng quét candidate rồi PDP đánh giá; chưa có transaction/snapshot, chưa có giới hạn **tổng lượng quét**, chưa xử lý policy/role đổi giữa request, và chưa tính chính xác `hasNextPage`. Nếu batch 100 hàng có hàng chưa được xét do trang đã đầy, dùng `scanCursor` từ **candidate cuối đã xét**, không phải cuối batch; batch có thể được quét lại từ đúng vị trí ở request sau. Logic `exhausted` và `nextCursor` cần được kiểm thử khi batch nhỏ hơn limit, khi vừa đủ trang và khi quyền thay đổi.

**Không trả trực tiếp** `id`/timestamp của candidate chưa được phép xem trong cursor JSON. Cursor có thể mang thông tin tài nguyên bị từ chối; cần token cursor **opaque có bảo mật tính toàn vẹn và bảo mật nội dung** (ví dụ mã hóa xác thực) hoặc trạng thái phía server. **Chỉ ký HMAC** bảo vệ chống sửa nhưng không che giấu thông tin bên trong. Cursor nên ràng buộc subject, tenant, filter, sort, policy/entitlement snapshot và thời hạn; nếu các điều kiện thay đổi, có thể từ chối và yêu cầu lấy lại từ đầu.

Đối với hệ thống có SLA nghiêm ngặt, cần cơ chế **scan budget** và hành vi khi vượt ngưỡng. Có thể giới hạn lượng quét rồi trả lỗi/trạng thái có thể tiếp tục theo hợp đồng, nhưng không được trả các phần tử chưa qua PDP hoặc nói trang đã hết khi chưa biết. Đừng sử dụng cached `ALLOW` stale để đạt mục tiêu latency.

## 8. Phân trang an toàn, sắp xếp ổn định và tổng số kết quả

### 8.1. Pagination phải diễn ra trên tập đã được cấp quyền

Nếu exact SQL pushdown, `ORDER BY` và `LIMIT` được áp dụng trên những hàng đã thỏa quyền, nên dễ duy trì kích thước trang chính xác. Nếu hybrid, service có thể cần nhiều batch candidate để lấp đầy trang và phải nhớ **vị trí cuối đã đánh giá**, không lấy offset theo số kết quả đã trả.

Sắp xếp bằng khóa **xác định và duy nhất**, ví dụ `(updated_at DESC, id DESC)`. Keyset pagination thường hiệu quả hơn `OFFSET` lớn vì tránh bỏ qua nhiều hàng trước đó, nhưng **không tự giải quyết** việc quyền/nguồn dữ liệu thay đổi khi người dùng đi qua các trang. Khi dữ liệu hoặc policy đổi giữa các request, cần xác định nhất quán theo snapshot, phiên bản hoặc chấp nhận có thể thiếu/lặp theo hợp đồng API.

Ví dụ tiếp tục exact SQL với keyset cursor chỉ khi có cursor hợp lệ:

```sql
-- Thêm vào truy vấn lọc quyền ở mục 6, cùng tập WHERE đã được xác minh:
AND (d.updated_at, d.id) < (:cursor_updated_at, :cursor_id)
ORDER BY d.updated_at DESC, d.id DESC
LIMIT :page_size_plus_one;
```

Đoạn SQL là **phần nối của truy vấn ở mục 6**, không phải câu SELECT độc lập. Không đưa predicate cursor từ dữ liệu người dùng chưa được xác thực; kiểm tra cursor ràng buộc với filter, tenant, sort và phiên bản policy.

### 8.2. `totalCount`, facets và autocomplete có thể làm lộ dữ liệu

Không trả `COUNT(*)` toàn bảng rồi lọc `items` riêng; con số đó có thể tiết lộ sự tồn tại của dữ liệu ở tenant khác. Nếu API thực sự cần `totalCount`, truy vấn đếm phải thực thi **cùng điều kiện quyền** như danh sách; với hybrid, tính count chính xác có thể tốn chi phí tương đương quét và kiểm tra toàn bộ candidate. Facet (`classification`, `owner`, `status`) và autocomplete cũng phải tính trên dữ liệu được phép xem.

Các lựa chọn giao diện thường hợp lý hơn: chỉ trả `hasNextPage`, cho biết số item *trong trang hiện tại*, hoặc trì hoãn count chính xác khi cần. Nếu dùng count xấp xỉ, phải giải thích sai số và **không làm lộ thống kê từ tập tài nguyên không được cấp quyền**. Với thống kê công khai/đa tenant, cần policy riêng về nội dung tổng hợp được phép công bố; không tự giả định aggregated data là an toàn.

### 8.3. Metadata và timing cũng là bề mặt rò rỉ

Tên file, ID, sort key, cursor, thông báo “found 0 but scanned 20.000”, response size, metrics trả qua API hoặc thông tin lỗi có thể tiết lộ điều gì đó về các đối tượng bị từ chối. Khi thiết kế response, chỉ công bố metadata đã có policy cho phép, và tránh đưa debug info chi tiết ra client. Chênh lệch timing khó loại bỏ tuyệt đối; có thể giảm tác động bằng giới hạn rate, nhất quán xử lý lỗi và không cung cấp oracle truy vấn vô hạn.

## 9. ACL/group membership, chỉ mục quyền và cache

Phương án join ACL trực tiếp có thể khó mở rộng khi hàng trăm nghìn nhóm, quyền kế thừa hoặc quan hệ nhiều tầng. Có thể cân nhắc **authorization index / materialized permission**: lưu tập `(subject_or_group, resource, action, tenant)` được phép để lọc nhanh; hoặc precompute một permission bitmap tùy công nghệ.

Nhưng chi phí sẽ dịch từ **đường đọc** sang **đường cập nhật quyền**. Khi user bị xóa khỏi group, owner đổi, ACL bị thu hồi, resource chuyển tenant, classification đổi hoặc policy version tăng, chỉ mục quyền phải được cập nhật hoặc không còn được dùng. **Một permission index stale vẫn tạo lỗ hổng**, dù query nhanh.

| Tối ưu | Lợi ích | Điều kiện an toàn |
|---|---|---|
| Resolve role/group một lần/request | Giảm lookup lặp | Dữ liệu quyền đúng tenant, còn hiệu lực; xử lý lỗi fail closed. |
| Batch load ACL cho nhiều resource | Giảm N+1 | Match đúng resource ID, tenant, policy, không trộn kết quả. |
| Decision cache | Giảm số lần PDP đánh giá | Cache key chứa dependency và version, TTL/invalidation đáp ứng yêu cầu thu hồi. |
| Materialized permission index | Lọc danh sách nhanh | Có version/invalidation, cơ chế cập nhật an toàn và kiểm tra nhất quán. |
| RLS hoặc query predicate | DB ngăn trả hàng sai phạm vi | Context từ server, policy đúng, DB role/pool cấu hình an toàn. |
| Giảm số trường trong SELECT | Giảm I/O và dữ liệu nhạy cảm trong app | Không lấy thiếu thuộc tính mà PDP cần; chỉ serialize hàng được cấp quyền. |

Với cache **list result**, key phải ràng buộc principal, tenant, filter, sort, action, policy version, entitlement version và các dependency resource phù hợp. Chỉ cache theo `tenantId` dễ trả danh sách của user A cho user B trong cùng tenant khi ACL khác nhau. Với cache **decision**, key cần ít nhất subject, action, resource, tenant và context/policy/entitlement/resource versions thực tế. Nếu không thể chứng minh kết quả `ALLOW` còn mới, không tái sử dụng nó cho dữ liệu nhạy cảm.

## 10. TOCTOU, nhất quán và bước đọc dữ liệu thực tế

List filtering không dừng ở việc tìm các ID được phép; sau đó thường còn truy vấn chi tiết, thumbnail hoặc nội dung. Giữa hai bước này, owner, ACL hoặc trạng thái resource có thể đổi (**time-of-check/time-of-use**).

Một mẫu an toàn là trả dữ liệu trực tiếp từ truy vấn exact pushdown trong cùng snapshot nhất quán; hoặc nếu hybrid cần truy vấn lần hai, ràng buộc `tenant_id`, `resource_authz_version` và những predicate quyền cần thiết tại thời điểm lấy dữ liệu. Với quyền phức tạp, có thể cần transaction/snapshot hoặc một authorization read path thống nhất. Không dùng `SELECT * WHERE id IN (...)` rồi bỏ qua kiểm tra quyền vì các ID đã từng được PDP cho phép.

Nếu policy/role đổi trong lúc phân trang dài, quyết định giữa các batch có thể khác nhau. Thiết kế phải chọn hợp đồng rõ ràng: **policy snapshot cố định trong một request**, giới hạn thời gian của kết quả và kiểm tra quyền hiện hành khi thực thi; hoặc re-evaluate khi active policy version thay đổi. Snapshot không có nghĩa thu hồi quyền được bỏ qua vô thời hạn. Đặc biệt, truy vấn replica bị trễ, cache đa vùng và index bất đồng bộ cần được tính vào cam kết nhất quán.

**Fail closed:** nếu policy engine, ACL resolver, database authorization metadata hoặc cache version store lỗi, không được trả hàng mà trạng thái quyền chưa xác định. Với hybrid, khi `evaluateBatch` lỗi ở một candidate, cần cách xử lý lỗi toàn request theo hợp đồng hoặc một cơ chế retry an toàn; tuyệt đối không chuyển `ERROR` thành `ALLOW` để lấp đầy trang.

## 11. Đo lường và tối ưu trong môi trường thực

Đánh giá hiệu năng phải dựa trên dữ liệu mô phỏng sự phân bố tenant, tỉ lệ quyền, ACL và truy vấn thực. Một tenant có 10 tài liệu không đại diện cho tenant có hàng triệu tài liệu, group lồng nhau và policy ABAC nhiều rule.

### Thiết lập benchmark có ý nghĩa

1. **Dữ liệu:** tenant nhỏ/lớn, user thấy 0%, 1%, 20%, 100% candidate, owner/ACL/group xen kẽ; chuẩn bị phân bố `updated_at`, trạng thái và classification thực tế.
2. **Workload:** list trang đầu/sâu, search kết hợp filter, export, count/facets; request cold/warm cache và quyền vừa bị thu hồi.
3. **Bảo mật:** so kết quả với một **reference PDP** trên cùng bộ dữ liệu test; không lấy kết quả nhanh nhưng sai quyền làm baseline.
4. **Theo dõi:** DB rows scanned, rows returned, index hit, round trips, PDP calls/row, batch count, CPU/RAM và p50/p95/p99 latency.
5. **Độ mới:** đo `invalidation_lag`, quyền sau role/ACL/tenant/policy update, failure-mode khi cache/PDP unavailable.
6. **Thay đổi có kiểm soát:** so cùng data, query pattern, concurrency, policy version; đối chiếu plan trước/sau khi thêm index hoặc pushdown.

### Metric gợi ý

| Metric | Giải thích |
|---|---|
| `authz_list_candidates_scanned` | Tổng candidate phải xem xét để tạo một trang. |
| `authz_list_visible_rows` | Số item đã được cho phép và thực trả. |
| `authz_policy_evaluations` | Tổng resource policy được đánh giá, kể cả trong batch. |
| `authz_policy_batch_calls` | Số lượt gọi network tới PDP; khác số evaluations. |
| `authz_list_db_duration_ms` | Độ trễ DB cho phần list và count. |
| `authz_list_page_latency_ms` | Độ trễ end-to-end của endpoint; theo dõi p95/p99. |
| `authz_list_scan_budget_exceeded` | Số lần không thể lấp trang trong giới hạn scan an toàn. |
| `authz_permission_index_lag_ms` | Độ trễ đồng bộ permission index/cache sau thay đổi quyền. |
| `authz_filter_consistency_failure` | Số sai khác giữa danh sách và reference policy trong test/đối chiếu. |

Không đưa `subject_id`, `document_id` hoặc tenant ID có độ đa dạng cực cao vào **label của metric** nếu có thể làm nổ cardinality. Truy vết chi tiết dùng log/audit có kiểm soát truy cập; không ghi JWT, nội dung document, danh sách ACL đầy đủ hoặc token vào telemetry. Đo lường hiệu năng không được tạo thêm đường rò rỉ dữ liệu.

## 12. Kiểm thử hiệu năng phải đi kèm kiểm thử authorization

| Tình huống | Kết quả đúng cần kiểm tra |
|---|---|
| User A list trong tenant A | Không có hàng tenant B, dù ID hoặc sort timestamp trùng. |
| User có role `viewer` chỉ ở tenant B | Role B không được dùng để xem tenant A. |
| Owner đọc tài liệu RESTRICTED nhưng MFA thấp | Hàng không xuất hiện, dù owner matcher khớp. |
| ACL cấp quyền cho user không phải owner | Hàng xuất hiện đúng và không bị prefilter owner loại bỏ. |
| ACL thu hồi hoặc owner đổi giữa các trang | Không tiếp tục trả hàng trái quyền theo consistency contract. |
| Policy gồm explicit deny bổ sung | Exact pushdown/permission index không làm mất deny invariant. |
| Candidate đầu tiên bị `DENY`, sau đó có hàng `ALLOW` | Trang hybrid tiếp tục scan; không trả trang rỗng giả do `LIMIT` trước policy. |
| Cursor bị sửa, dùng lại giữa hai user/tenant | Từ chối hoặc reset an toàn; không đọc metadata của người khác. |
| `totalCount` và facets | Chỉ tính trên tập dữ liệu được phép; không tiết lộ thống kê tenant khác. |
| Policy engine timeout ở một candidate | Không trả candidate chưa được xác minh, ghi lỗi và fail closed. |
| Search/export/bulk list và detail endpoint | Cùng chính sách truy cập object, không có đường vào bỏ qua quyền. |
| Concurrent ACL mutation và list pagination | Không có TOCTOU làm xuất bản ghi vượt quyền theo cam kết nhất quán. |
| Tenant rất lớn, user có quyền trên tập cực nhỏ | Không có quét vô hạn, có scan budget/timeout nhưng vẫn đúng quyền. |
| User được phép xem toàn bộ tenant | Tránh PDP N+1 không cần thiết mà không bỏ qua action/context. |

### Unit test và integration test phục vụ mục tiêu khác nhau

**Unit test policy** nên kiểm chứng `ALLOW`/`DENY` cho từng kết hợp RBAC/ABAC, tenant, object và action. **Integration test** phải chứng minh query builder thực thi đúng predicate, count/list nhất quán, cursor không làm lộ dữ liệu, repository chặn khi quyền đổi và search/export dùng policy tương đương. **Benchmark** đo chi phí sau khi tính đúng đắn đã được kiểm tra; một test endpoint dưới 100 ms nhưng trả thiếu hoặc lộ dữ liệu là thất bại, không phải tối ưu thành công.

## 13. Bài thực hành: vì sao trang có 2 phần tử dù còn 50 tài liệu hợp lệ?

Một API dùng đoạn logic:

```text
rows = DB.query("SELECT * FROM documents ORDER BY updated_at DESC LIMIT 20")
visible = rows.filter(doc => policy.canRead(user, doc))
return { items: visible, totalCount: DB.countAllDocuments() }
```

User được phép xem 50 tài liệu nhưng chỉ có **2 tài liệu trong 20 bản ghi mới nhất** thỏa policy. API trả `items.length = 2` và `totalCount = 200.000`.

**Câu hỏi:** (1) Lỗi tính đúng đắn nào xuất hiện? (2) Có những nguy cơ bảo mật nào? (3) Sửa bằng hai chiến lược nào và đánh đổi ra sao?

**Gợi ý lời giải:** `LIMIT 20` trước authorization khiến trang thưa dù còn 48 tài liệu hợp lệ ở phía sau; `COUNT(*)` không có filter làm lộ thông tin về tập dữ liệu ngoài quyền; `SELECT *` tải nhiều trường không cần thiết và có thể đưa dữ liệu nhạy cảm vào app. Nếu policy diễn đạt chính xác bằng SQL, **pushdown** tenant/role/ACL/MFA trước `ORDER BY ... LIMIT`, chỉ chọn trường cần thiết và tính count trên cùng predicate (nếu thực sự cần). Nếu policy không thể chuyển hết xuống DB, áp dụng **candidate prefilter an toàn + batch PDP**, quét đủ các batch đến khi lấp trang hoặc đạt giới hạn có hợp đồng rõ, dùng cursor opaque không lộ hàng bị DENY, không trả count toàn bảng. Cần kiểm chứng quyền sau thay đổi ACL/role và đo query plan, PDP evaluations, p95/p99.

## 14. Checklist tối ưu list filtering mà không phá vỡ phân quyền

1. **Định nghĩa policy chính xác:** subject/action/resource/context, RBAC/ABAC, owner/ACL, tenant, explicit deny và default deny.
2. **Chọn điểm lọc đúng:** ưu tiên exact query pushdown/RLS khi có thể chứng minh tương đương policy; nếu hybrid, prefilter là tập bao của mọi `ALLOW` và PDP kiểm tra từng candidate.
3. **Không phân trang sai:** chỉ trả hàng đã được cấp quyền, sắp xếp ổn định và quản lý cursor theo candidate cuối đã xét khi dùng hybrid.
4. **Bảo vệ metadata:** count, facets, cursor, autocomplete, search và export không được tiết lộ hàng hoặc thống kê ngoài phạm vi.
5. **Giảm N+1 và I/O:** batch entitlement/ACL, dùng index đã đo, hạn chế cột trả về, tránh tải toàn bộ tập candidate vào RAM.
6. **Quản lý độ mới:** quyền, policy version, owner/ACL, tenant, classification, context thay đổi phải invalidate cache/index hoặc được kiểm tra lại.
7. **Bảo vệ thời điểm sử dụng:** PEP, repository predicate/transaction và fail closed khi PDP/metadata lỗi, xử lý TOCTOU đúng cam kết consistency.
8. **Đo cả tốc độ lẫn tính đúng:** benchmark tenant nhiều kích thước, tỉ lệ quyền khác nhau, p95/p99 và kiểm thử BOLA/IDOR, cross-tenant, role revocation.

**List filtering cost** là bài toán cân bằng **hiệu năng với tính đúng của authorization**. Tối ưu hiệu quả nhất không đơn thuần là “ít gọi PDP hơn”, mà là **giảm tập dữ liệu phải xét mà không bỏ sót người có quyền, không trả phần tử trái quyền và không tiết lộ metadata ngoài phạm vi**. Mọi cải tiến query/cache/pagination cần được đối chiếu với policy và kiểm chứng tại server trên dữ liệu, tenant và ngữ cảnh thực tế.
