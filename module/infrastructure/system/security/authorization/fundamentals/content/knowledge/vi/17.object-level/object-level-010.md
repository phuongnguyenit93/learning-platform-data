# Object access qua export: Phân quyền đến từng bản ghi và từng trường dữ liệu

Trong nhiều hệ thống, màn hình danh sách chỉ hiển thị những đối tượng mà người dùng được phép xem. Tuy nhiên, nút **Export CSV/Excel/PDF** có thể gọi một endpoint khác, chạy một truy vấn rộng hơn hoặc tạo tác vụ nền bằng tài khoản dịch vụ có quyền lớn. Khi đó, dữ liệu của người dùng khác hoặc tenant khác có thể bị xuất ra tệp ngay cả khi giao diện đã lọc đúng.

**Object-level authorization khi export** nghĩa là quyền xuất dữ liệu phải được kiểm tra **trên từng đối tượng nằm trong tập kết quả thực tế**, bên cạnh quyền gọi chức năng export, giới hạn tenant, phạm vi các trường và ngữ cảnh thực thi. Một file xuất là **bản sao dữ liệu** có thể tải xuống, chia sẻ hoặc tồn tại sau khi role thay đổi; vì vậy phải bảo vệ cả lúc **yêu cầu export, tạo file và tải file**.

Bài này thuộc chương **Object-level** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Nội dung kết hợp phân quyền theo **subject – action – resource – context**, RBAC, ABAC, quyền cấp đối tượng và tenant, thực thi ở server, quản lý policy, kiểm toán và kiểm thử lỗi truy cập, đặc biệt là **BOLA/IDOR qua endpoint export**.

## 1. Mục tiêu học tập

Hoàn thành bài, bạn có thể:

1. Phân biệt **quyền sử dụng chức năng export** với **quyền đọc từng object** và **quyền xuất từng trường**.
2. Xác định các object thật thuộc một export: bản ghi, bản ghi liên kết, dữ liệu tổng hợp, file/job kết quả.
3. Thiết kế truy vấn chỉ xuất dữ liệu thuộc đúng tenant và phạm vi ownership, ACL, role, classification đã được cấp.
4. Xử lý export theo danh sách ID, điều kiện lọc, export toàn bộ, truy vấn nhiều bảng và export bất đồng bộ.
5. Giữ quyền an toàn khi role/ACL/tenant thay đổi giữa lúc tạo job, chạy job và tải file.
6. Kiểm thử BOLA/IDOR, lỗi phân trang, lọc nhầm dữ liệu, file-link enumeration, CSV injection và các đường lỗi PIP/PDP.

## 2. Tại sao export là đường tấn công object-level đặc biệt?

Giả sử ứng dụng quản lý báo cáo cho tenant `north` và `south`:

- Alice là `viewer` ở `north`, chỉ xem được báo cáo được chia sẻ cho nhóm của mình.
- Báo cáo `N-101` thuộc `north` và được chia sẻ với Alice.
- Báo cáo `N-102` cũng thuộc `north` nhưng chỉ owner được đọc.
- Báo cáo `S-201` thuộc `south`.

Giao diện `GET /reports` trả đúng duy nhất `N-101`. Nhưng API:

```http
POST /api/reports/export
Authorization: Bearer <verified-token>
Content-Type: application/json

{"reportIds":["N-101","N-102","S-201"],"format":"csv"}
```

nếu chỉ kiểm tra “Alice có role `viewer`” rồi truy vấn `WHERE id IN (...)`, có thể tạo file chứa cả ba báo cáo. Đây là lỗi **Broken Object Level Authorization (BOLA)**: quyền trên chức năng được kiểm tra sơ sài, còn **quyền trên từng đối tượng** bị bỏ qua.

Các đặc điểm làm export có rủi ro cao:

| Đặc điểm | Nguy cơ |
|---|---|
| Tập kết quả lớn, nhiều ID | Một lỗi predicate làm lộ hàng nghìn bản ghi thay vì một |
| Truy vấn riêng với màn hình list | Filter owner/tenant/visibility bị bỏ qua ở đường export |
| Dữ liệu gộp từ nhiều bảng | Join kéo theo trường/đối tượng chưa được cấp quyền |
| File tồn tại lâu hơn request | Người đã mất quyền vẫn có thể tải tệp tạo trước đó |
| Worker/service account có quyền rộng | Job chạy bằng danh tính hệ thống rồi bỏ qua quyền người yêu cầu |
| Định dạng CSV/Excel | Ô dữ liệu có thể chứa nội dung nhạy cảm hoặc chuỗi kích hoạt công thức |
| Link download/object storage | URL lộ hoặc ID job đoán được có thể mở quyền truy cập tệp |

**Ẩn nút Export trên giao diện không thay thế kiểm tra ở server.** Người dùng có thể tự gọi endpoint, thay filter, sửa danh sách ID hoặc truy cập trực tiếp đường download.

## 3. Mô hình phân quyền: Ba lớp phải cùng đúng

Một thiết kế export cần quyết định trên **ít nhất ba lớp**:

1. **Function-level:** Chủ thể có permission nghiệp vụ `report:export` để yêu cầu tạo file không?
2. **Object-level:** Từng báo cáo trong file có thuộc tập object mà chủ thể được phép đọc/xuất không?
3. **Field-level:** Những cột được đưa vào file có được phép xuất không, ví dụ `title` được phép nhưng `customerEmail` hoặc `internalNote` bị hạn chế?

Một yêu cầu có thể được mô tả như sau:

```text
Subject: alice (identity từ server, active tenant = north)
Action: report:export
Requested resource: collection reports, report IDs hoặc filter đã kiểm tra
Effective resources: tập báo cáo thực mà truy vấn sẽ đưa vào file
Context: session, assurance/MFA, policy version, mục đích và giới hạn export

Permit chỉ khi:
  Có quyền gọi report:export trong đúng tenant
  AND điều kiện context (nếu có) thỏa
  AND mỗi bản ghi được đưa vào file đều có quyền đọc/xuất tương ứng
  AND từng trường được xuất nằm trong field policy
  AND không có Deny ưu tiên, lỗi dữ liệu bắt buộc hoặc sai tenant
```

**Permission không thay thế resource policy.** Người có `report:export` có thể vẫn bị từ chối với `N-102` vì không phải owner và không có ACL. Ngược lại, người có `report:read` trên `N-101` không tự có quyền tải dữ liệu hàng loạt nếu `report:export` là permission riêng.

### Bảng quyết định minh họa

| Tình huống | `report:export` | Quyền trên object | Kết quả |
|---|---|---|---|
| Auditor được cấp export, xem `N-101` | Có | Có | Có thể xuất những trường được phép |
| Auditor được cấp export, yêu cầu `N-102` private của người khác | Có | Không | Không được đưa `N-102` vào file |
| Viewer xem được `N-101` nhưng không được export | Không | Có | Từ chối tạo export |
| Admin tenant `north` chọn `S-201` tenant `south` | Có trong `north` | Sai tenant | Không xuất dữ liệu `south` |
| Có quyền, nhưng field `customerEmail` cần quyền PII riêng | Có | Có trên report | Không xuất `customerEmail` nếu thiếu field policy |
| PIP không trả được membership hoặc classification bắt buộc | Chưa xác minh an toàn | Không xác định | **Fail closed**, không tạo file chứa dữ liệu không kiểm chứng |

## 4. Định nghĩa “object” trong một export

Resource không chỉ là ID xuất hiện trong request. Cần xác định **tất cả đối tượng và quan hệ mà kết quả tiết lộ**.

| Kiểu export | Những đối tượng cần xét |
|---|---|
| Export một report | Bản ghi report, những trường report, dữ liệu con được thêm vào |
| Export các ID do người dùng chọn | Mỗi ID, kể cả ID ở tenant khác hoặc ID không thuộc ACL |
| Export theo filter, ví dụ “báo cáo tháng 11” | Mọi report thực sự khớp filter **sau khi áp giới hạn quyền** |
| Export “All results” | Tập dữ liệu đủ quyền, không phải toàn database |
| Export report cùng comment | Report và từng comment/attachment nếu có chính sách riêng |
| Export thống kê | Các bản ghi nguồn hoặc tập dữ liệu tạo ra aggregate, chống lộ thông tin qua group/count |
| Export chạy nền | Tập dữ liệu, job export và file kết quả, mỗi loại có permission/vòng đời riêng |

Một người được xem report không đương nhiên được tải mọi comment riêng tư, file đính kèm hoặc dữ liệu chủ thể liên quan. Khi export dùng join, mỗi quan hệ cần chính sách rõ: dữ liệu nào kế thừa quyền từ report cha, dữ liệu nào yêu cầu quyền độc lập.

**Định danh canonical** cần gồm resource type, ID và tenant/namespace khi ID không toàn cục. Nếu nhiều tenant có `reportId=42`, không cache quyết định chỉ theo `42`.

## 5. Lựa chọn ngữ nghĩa khi yêu cầu chứa object không đủ quyền

Với danh sách ID do user chọn, có hai phương án chính:

| Chính sách | Hành vi | Khi nào phù hợp |
|---|---|---|
| **All-or-nothing** | Một ID không được cấp quyền → từ chối toàn bộ export, không tạo file | Export giao dịch nhạy cảm, tập ID do user chỉ định phải được xử lý trọn vẹn |
| **Authorized subset** | Chỉ xuất các object được phép; không tiết lộ ID trái quyền | Export kết quả tìm kiếm/danh sách, nơi user hiểu “tất cả dữ liệu tôi có quyền xem” |

Cần định nghĩa trước để người dùng hiểu kết quả. Một số hệ thống có chính sách partial success với thống kê số bản ghi được phép, nhưng **thống kê lỗi có thể tiết lộ sự tồn tại của ID ngoài quyền**. Với ID không tìm thấy và ID không được phép, nên giữ thông điệp nhất quán nếu việc phân biệt làm rò rỉ thông tin.

Ví dụ:

```json
{
  "reportIds": ["N-101", "N-102", "S-201"],
  "columns": ["title", "status"],
  "mode": "selected_ids"
}
```

Trong chế độ all-or-nothing, server xác minh mọi object trước khi tạo file. Trong chế độ authorized subset, server **lọc từ tập được phép tại nguồn dữ liệu**, không tải cả tenant rồi gửi file toàn bộ. Dù chọn phương án nào, export không được lộ dữ liệu trái quyền.

## 6. Export query phải giữ cùng ranh giới như API đọc

Một lỗi rất thường gặp:

```sql
-- SAI: danh sách ID là dữ liệu do client chọn; role export không đủ.
SELECT id, title, status, customer_email
FROM reports
WHERE id IN (:requestedIds);
```

Truy vấn không có `tenant_id`, không kiểm tra owner/visibility và còn xuất trường `customer_email`. Thậm chí nếu `GET /reports` đã dùng filter an toàn, endpoint export có query riêng vẫn có thể thiếu các điều kiện ấy.

### SQL minh họa với ranh giới object-level

Giả sử quy tắc cho phép chủ sở hữu hoặc thành viên tenant đọc report chia sẻ cho tenant. Ngoài permission `report:export` đã được PEP/PDP kiểm tra, dữ liệu trong file chỉ lấy từ query có giới hạn:

```sql
SELECT r.id, r.title, r.status
FROM reports AS r
WHERE r.tenant_id = :verifiedTenantId
  AND (
    r.owner_id = :verifiedSubjectId
    OR r.visibility = 'tenant'
  )
  AND r.id IN (:validatedRequestedIds)
ORDER BY r.id;
```

Ở đây `:verifiedTenantId` và `:verifiedSubjectId` **phải đến từ identity/session đã xác thực**. Danh sách ID được validate, giới hạn độ dài và truyền dưới dạng tham số truy vấn (hoặc bảng tạm đã bind); không ghép trực tiếp chuỗi `IN` từ request. Query chỉ minh họa quyền owner/tenant-share; nếu còn yêu cầu role nhóm, clearance, trạng thái hoặc phân loại, phải bổ sung đúng predicate/kiểm tra tương ứng.

**Lưu ý thứ tự toán tử SQL:** luôn đặt dấu ngoặc ở biểu thức `owner OR visibility`, tránh lỗi:

```sql
-- SAI: OR có thể khiến record owner thỏa nhánh đầu dù ngoài tenant.
WHERE tenant_id = :tenantId AND visibility = 'tenant'
   OR owner_id = :subjectId;
```

Để kiểm tra visibility theo nhóm/ACL, có thể dùng bảng quan hệ được ràng buộc tenant:

```sql
SELECT r.id, r.title, r.status
FROM reports r
WHERE r.tenant_id = :verifiedTenantId
  AND (
    r.owner_id = :verifiedSubjectId
    OR (
      r.visibility = 'tenant'
      AND EXISTS (
        SELECT 1 FROM tenant_memberships m
        WHERE m.tenant_id = r.tenant_id
          AND m.subject_id = :verifiedSubjectId
          AND m.active = TRUE
      )
    )
    OR EXISTS (
      SELECT 1 FROM report_acl a
      WHERE a.report_id = r.id
        AND a.tenant_id = r.tenant_id
        AND a.subject_id = :verifiedSubjectId
        AND a.can_read = TRUE
    )
  )
  AND r.id IN (:validatedRequestedIds)
ORDER BY r.id;
```

Truy vấn trên mô tả một chính sách ví dụ; trong hệ thống thật, điều kiện ACL phải khớp quyết định của PDP, và source role/group membership phải có tính nhất quán đã cam kết. **Row-level security** của database có thể là lớp bảo vệ bổ sung, nhưng không thay thế việc ánh xạ danh tính/tenant đúng và kiểm tra permission `report:export`.

### Kiểm tra số lượng trong all-or-nothing

Khi người dùng chọn một tập ID, server có thể so sánh **số định danh khác nhau đã chuẩn hóa** với số bản ghi đủ quyền tìm được. Nếu không khớp, trả lỗi chung và **không phát file**. Không so `rows.length` với số phần tử đầu vào khi các ID bị lặp; không cho biết ID nào tồn tại nhưng bị từ chối.

Nếu truy vấn trả kết quả theo nhiều trang hoặc DB đang thay đổi, phải đảm bảo cách snapshot/transaction/kiểm tra nhất quán phù hợp để số lượng và dữ liệu xuất không lệch nhau. Đừng kiểm tra số lượng ở trang đầu rồi tiếp tục xuất không giới hạn ở trang sau.

## 7. Quyền ở cấp trường: Được đọc report chưa chắc được export mọi cột

Export có thể chứa các trường không xuất hiện trên UI:

| Trường | Viewer | Auditor có quyền export | Điều kiện phụ |
|---|---|---|---|
| `id`, `title`, `status` | Có nếu đọc được object | Có nếu đọc được object | Ranh giới tenant/ACL |
| `createdAt` | Theo policy | Theo policy | Có thể dùng cho báo cáo |
| `customerEmail` | Không theo ví dụ | Có điều kiện | Quyền PII, mục đích sử dụng, phạm vi đối tượng |
| `internalNote` | Không | Không mặc định | Quyền riêng theo phân loại |
| `tenantId`, `ownerId` | Metadata nội bộ | Có thể dùng trong xử lý nội bộ | Không mặc định xuất ra file |
| `accessToken`, khóa, secret | Không | Không | Không thuộc dữ liệu được export |

Cần dùng **allowlist cột từ server**, không `SELECT *` rồi loại bớt vài trường ở frontend. Nếu người gọi gửi `{"columns":["title","customerEmail","internalNote"]}`, server phải xác nhận từng cột trong policy, không dùng tên cột do client cung cấp để xây SQL tự do.

Với dữ liệu PII, có thể cần ẩn/masking từng phần, tách permission `report:export-sensitive`, kiểm tra purpose và ghi audit theo yêu cầu tổ chức. **Ẩn cột không được phép** phải diễn ra **trước khi file được tạo**, không chỉ sau khi download hoặc trong UI.

## 8. Quy trình kiểm tra tại PEP, PDP và PIP

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant E as API / PEP
    participant D as PDP
    participant I as PIP / Trusted data
    participant W as Export worker
    participant F as File storage

    C->>E: POST /reports/export
    E->>E: Xác thực user, tenant, session; chọn action report:export
    E->>D: Authorize function-level với context
    D->>I: Role, membership, assurance, policy
    I-->>D: Verified attributes
    D-->>E: Permit / Deny / Indeterminate
    alt Không có Permit
        E-->>C: Từ chối, không tạo job/file
    else Permit
        E->>E: Validate IDs, filters, columns, policy mode
        E->>W: Job có scope + subject/tenant, không chứa grant tùy ý
        W->>D: Recheck quyền theo policy tại lúc chạy
        W->>I: Resolve objects và các thuộc tính hiện hành
        I-->>W: Authorized data/scope
        W->>F: Lưu file riêng tư, hạn dùng có kiểm soát
        E-->>C: Job ID opaque
        C->>E: GET /exports/:jobId/download
        E->>D: Authorize chính job/file và quyền tải
        D-->>E: Permit hoặc từ chối
        alt Permit
            E->>F: Cấp nội dung/link ngắn hạn
            E-->>C: File được phép
        else Deny
            E-->>C: Không tiết lộ file
        end
    end
```

**PEP** chặn mọi đường vào; **PDP** quyết định theo subject/action/resource/context; **PIP** cung cấp dữ liệu chủ thể, tenant, resource, ACL, classification từ nguồn có thẩm quyền; **PAP** quản lý permission catalog và policy. Với hệ thống dùng PDP tự hỏi PIP, dữ liệu có thể lưu chuyển khác sơ đồ nhưng ranh giới tin cậy không đổi.

Ba lần kiểm tra có mục đích khác nhau:

- **Tạo job:** người dùng có quyền sử dụng chức năng export trong tenant và context hiện tại không?
- **Worker tạo file:** tập dữ liệu thực tế và các trường được xuất có nằm trong quyền đang hiệu lực theo mô hình nhất quán được duyệt không?
- **Download file:** người yêu cầu tải có quyền trên **export job/file** và có còn được nhận kết quả này không?

Không cần mọi hệ thống luôn đánh giá ba lần giống hệt; nhưng phải **định nghĩa rõ thời điểm cấp quyền, chính sách thu hồi và vòng đời file**, đặc biệt với export chạy nền hoặc dữ liệu nhạy cảm.

## 9. Ví dụ TypeScript: Export theo ID với quyền trên từng object

Đoạn mã sau sử dụng chính sách **all-or-nothing**: chỉ khi subject có permission export và tất cả ID được chọn đều đủ quyền object-level, hệ thống mới chuyển dữ liệu sang bước tạo file. Đây là ví dụ cỡ nhỏ để thấy **điểm kiểm soát bắt buộc**; với dữ liệu lớn, cần đưa predicate vào database và chạy với snapshot/transaction phù hợp như phần tiếp theo.

```ts
type Role = "viewer" | "editor" | "auditor";
type Classification = "internal" | "restricted";

type Subject = {
  id: string;
  active: boolean;
  sessionValid: boolean;
  activeTenantId: string; // từ phiên đã xác minh
  memberTenants: string[];
  rolesByTenant: Record<string, Role[]>;
  clearance: Classification;
  mfaVerifiedAtMs?: number; // từ IdP/session authority
};

type Report = {
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "private" | "tenant";
  classification: Classification;
  title: string;
  status: "draft" | "approved" | "locked";
  createdAt: string;
};

type ExportRequest = {
  ids: string[];     // các ID ứng viên từ client, không phải quyền
  columns: string[]; // mong muốn của client; phải đối chiếu allowlist
};

type ExportResult =
  | { kind: "created"; jobId: string }
  | { kind: "rejected"; reason: string };

interface ExportRepository {
  // Truy vấn server phải bind parameters, hạn chế tenant và trả metadata thật.
  findReportsInTenant(tenantId: string, ids: string[]): Promise<Report[]>;
  // File ban đầu phải private; writer chỉ nhận rows đã kiểm tra.
  createPrivateExport(
    tenantId: string,
    requesterId: string,
    rows: Array<Record<string, string>>,
  ): Promise<string>;
}

const EXPORT_COLUMNS = ["id", "title", "status", "createdAt"] as const;
type ExportColumn = typeof EXPORT_COLUMNS[number];

function canUseExportFunction(subject: Subject, nowMs: number): boolean {
  const tenant = subject.activeTenantId;
  const roles = subject.rolesByTenant[tenant];
  return subject.active &&
    subject.sessionValid &&
    subject.memberTenants.includes(tenant) &&
    Array.isArray(roles) &&
    roles.includes("auditor") &&
    typeof subject.mfaVerifiedAtMs === "number" &&
    Number.isFinite(subject.mfaVerifiedAtMs) &&
    subject.mfaVerifiedAtMs <= nowMs &&
    nowMs - subject.mfaVerifiedAtMs <= 5 * 60_000;
}

function canExportReport(subject: Subject, report: Report): boolean {
  if (report.tenantId !== subject.activeTenantId) return false;
  const visible =
    report.ownerId === subject.id || report.visibility === "tenant";
  const clearanceOk =
    report.classification === "internal" ||
    subject.clearance === "restricted";
  return visible && clearanceOk;
}

function selectColumns(
  report: Report,
  columns: readonly ExportColumn[],
): Record<string, string> {
  // Không lấy keys trực tiếp từ object hoặc từ SQL SELECT *.
  const allowed: Record<ExportColumn, string> = {
    id: report.id,
    title: report.title,
    status: report.status,
    createdAt: report.createdAt,
  };
  return Object.fromEntries(columns.map(col => [col, allowed[col]]));
}

async function requestSelectedExport(
  subject: Subject,
  request: ExportRequest,
  repo: ExportRepository,
  nowMs: number,
): Promise<ExportResult> {
  const reject = (reason: string): ExportResult => ({
    kind: "rejected", reason,
  });

  if (!canUseExportFunction(subject, nowMs))
    return reject("export_permission_or_assurance_missing");

  // Chỉ cho những định dạng ID mà ứng dụng hỗ trợ; giới hạn batch.
  if (!Array.isArray(request.ids) ||
      request.ids.length < 1 || request.ids.length > 500 ||
      !request.ids.every(id =>
        typeof id === "string" && /^[A-Z]-[0-9]{1,12}$/.test(id)))
    return reject("invalid_selection");

  // Không tạo SQL từ tên cột do client gửi.
  if (!Array.isArray(request.columns) ||
      request.columns.length < 1 ||
      !request.columns.every(c =>
        typeof c === "string" &&
        EXPORT_COLUMNS.some(allowed => allowed === c)))
    return reject("invalid_columns");

  const ids = [...new Set(request.ids)];
  const columns = [...new Set(request.columns)] as ExportColumn[];

  let reports: Report[];
  try {
    reports = await repo.findReportsInTenant(subject.activeTenantId, ids);
  } catch {
    // PIP/DB lỗi: không tạo file; không gán quyền mặc định.
    return reject("source_unavailable");
  }

  // Chặn trường hợp thiếu, lặp hoặc có ID ngoài tenant/ngoài quyền.
  const returnedIds = new Set(reports.map(report => report.id));
  if (reports.length !== ids.length ||
      returnedIds.size !== ids.length ||
      ids.some(id => !returnedIds.has(id)) ||
      reports.some(report =>
        report.tenantId !== subject.activeTenantId ||
        !canExportReport(subject, report))) {
    return reject("selection_not_authorized"); // Không nêu ID bị chặn
  }

  // Trong hệ thống thật: runtime-validate mọi attribute bắt buộc trước đây,
  // giữ snapshot/transaction nhất quán giữa check và đọc dữ liệu để export.
  const rows = reports.map(report => selectColumns(report, columns));
  try {
    const jobId = await repo.createPrivateExport(
      subject.activeTenantId, subject.id, rows,
    );
    return { kind: "created", jobId };
  } catch {
    return reject("export_creation_failed");
  }
}
```

### Đọc và đánh giá ví dụ

- `request.ids` và `request.columns` là **dữ liệu đầu vào chưa đáng tin**, được validate và giới hạn. Identity, role, tenant, MFA và dữ liệu report đến từ nguồn server đã xác minh.
- `canUseExportFunction` yêu cầu role `auditor` ở **tenant hiện hoạt** và một điều kiện MFA chỉ là **ví dụ**; ứng dụng thật cần kiểm tra permission catalog, token scope, phương thức MFA và chính sách assurance phù hợp.
- `canExportReport` bảo vệ phạm vi **từng báo cáo**. Subject có thể là auditor nhưng vẫn không được đưa report private của người khác hoặc report restricted khi clearance không đủ vào file.
- `selectColumns` chỉ xuất bốn trường được phép. Role có thể được mở rộng quyền cột bằng policy riêng, không phải bằng cách dùng `Object.keys(report)` hay truyền trực tiếp body vào câu SQL.
- So sánh tập ID giúp **all-or-nothing** không tạo file nếu request chọn ID chưa tồn tại/không được phép. Lỗi chung giảm khả năng dò sự tồn tại của object.
- `createPrivateExport` phải nhận những hàng đã qua kiểm tra và tạo tệp riêng tư; nó không được tự thực hiện lại `SELECT * FROM reports` không ràng buộc.

**Giới hạn của ví dụ:** Những đối tượng TypeScript đúng kiểu chỉ là giả định; dữ liệu từ database/PIP phải được validate runtime. Nếu response DB có field thiếu, `null` sai schema hay thuộc tính không được xác minh, hệ thống không được coi đó là quyền. Ví dụ giữ rows trong bộ nhớ để minh họa; với export thật cần streaming/batch an toàn, transaction/snapshot hoặc version check phù hợp và kiểm tra policy ở từng phần. Một `catch` đơn thuần không thay thế deadline mạng hoặc cơ chế hủy job.

## 10. Export bất đồng bộ: Quyền phải đi theo vòng đời job

Export có thể kéo dài vài phút và chạy trong worker. Tình huống:

```text
T1  Alice có report:export và quyền đọc N-101, tạo export job.
T2  Quản trị viên thu hồi role auditor hoặc ACL của N-101.
T3  Worker bắt đầu truy vấn database và tạo CSV.
T4  Alice nhận link download file.
```

Nếu worker chỉ tin một cờ `authorized=true` được ghi tại T1 thì việc thu hồi ở T2 có thể không có tác dụng. Thiết kế cần **quy định thời điểm quyền phải được đảm bảo**:

| Mô hình | Ý nghĩa | Điều kiện triển khai |
|---|---|---|
| **Recheck tại lúc chạy** | Worker kiểm tra lại subject, tenant, quyền export và object trước khi lấy dữ liệu | Phù hợp khi yêu cầu quyền còn hiệu lực ở thời điểm tạo file |
| **Snapshot được ủy quyền** | Tập dữ liệu được chụp tại T1 sau một quyết định hợp lệ | Chỉ dùng khi chính sách cho phép lưu bản sao; cần bảo vệ snapshot, TTL, hủy và quyền tải |
| **Recheck tại lúc download** | File có thể đã tạo, nhưng người nhận phải có quyền trên job/file và đáp ứng policy tải | Không tự sửa file đã tạo; phải xác định rõ chính sách thu hồi với dữ liệu trong file |

Với dữ liệu nhạy cảm, phương án thường đáng cân nhắc là **kiểm tra tại T1, kiểm tra lại lúc worker bắt đầu/chạy, và kiểm tra quyền lấy file ở T4**. Tuy nhiên, không thể cam kết thu hồi một file mà người dùng **đã tải và sao chép**. Vì vậy phải giới hạn dữ liệu, bảo vệ tệp lưu trữ, đặt thời hạn tồn tại và theo dõi quyền nhận tệp.

### Cấu trúc export job

```json
{
  "jobId": "exp_opaque_random_id",
  "requestedBy": "alice",
  "tenantId": "north",
  "action": "report:export",
  "resourceType": "report",
  "selectionMode": "selected_ids",
  "selectionRef": "server-validated-selection-reference",
  "allowedColumns": ["id", "title", "status"],
  "status": "queued",
  "requestedAt": "2026-11-28T09:30:00Z",
  "expiresAt": "2026-11-28T10:00:00Z"
}
```

`selectionRef` phải trỏ tới dữ liệu đã được validate/lưu ở server, **không phải** một câu SQL do client tự gửi. Không lưu bearer token, mật khẩu hoặc toàn bộ thông tin nhạy cảm vào job payload. Worker nên dùng service identity đủ quyền đọc theo phạm vi được giao, nhưng **phải đánh giá lại quyền của subject yêu cầu** (hoặc một grant được ủy quyền rõ ràng, có thời hạn/phạm vi); không biến service identity có quyền cao thành quyền của Alice.

### Truy vấn nhiều trang và thay đổi dữ liệu

Với hàng trăm nghìn bản ghi, worker có thể dùng cursor/keyset pagination. Mỗi trang phải giữ cùng ranh giới tenant/ACL/classification và selection; không chỉ kiểm tra trang đầu rồi bỏ filter ở trang sau. Khi ACL hoặc classification đổi trong lúc stream, hệ thống cần chọn một mô hình nhất quán:

1. **Snapshot transaction** của dữ liệu và thuộc tính quyền trong một nguồn có thể hỗ trợ snapshot phù hợp.
2. **Phiên bản policy và attribute** gắn với các trang/chunk, đối chiếu và dừng/hủy file nếu vượt cam kết.
3. **Đánh giá lại theo chunk**, chỉ ghi kết quả đã được cấp quyền trong mô hình quyền hiện hành.

Không trộn các trang được kiểm tra theo những tenant/subject khác nhau. Nếu thất bại giữa chừng, **file chưa hoàn tất phải không thể tải** và phải được xóa hoặc chuyển về vùng tạm riêng tư theo thời hạn. Chỉ xuất bản job ở trạng thái `ready` sau khi toàn bộ file đã qua kiểm tra và hoàn tất.

### Tập dữ liệu lớn không được bypass policy vì hiệu năng

Nếu kiểm tra từng record quá chậm, tối ưu bằng cách **biên dịch chính sách đối tượng thành predicate truy vấn có kiểm chứng**, batching PIP hoặc dùng database row-level security. Sau khi tối ưu vẫn cần integration test chứng minh predicate tương đương với PDP; không thay bằng “user có role auditor nên xuất toàn bộ tenant”.

## 11. Bảo vệ export job và URL tải file

File export bản thân nó là một **resource mới** cần permission riêng. Ngay cả khi dữ liệu đã lọc đúng, một endpoint download yếu vẫn làm lộ toàn bộ file.

### Truy vấn job có phạm vi tenant và chủ sở hữu

```sql
SELECT id, requested_by, tenant_id, object_key, expires_at, status
FROM export_jobs
WHERE id = :jobId
  AND tenant_id = :verifiedActiveTenantId
  AND requested_by = :verifiedSubjectId
  AND status = 'ready'
  AND expires_at > CURRENT_TIMESTAMP;
```

Truy vấn này minh họa chính sách **chỉ người tạo job được tải**. Nếu nghiệp vụ cho chia sẻ kết quả, cần một chính sách `export:share`/`export:download` và ACL riêng. **Job ID khó đoán không phải là cơ chế phân quyền**; cả `GET /exports/:jobId` (xem trạng thái) và `GET /exports/:jobId/download` cần kiểm tra quyền thích hợp.

### Link có chữ ký và object storage

- Đặt file ở bucket/container **private**; không tạo file công khai theo tên `report-export-tenant.csv` hoặc dựa vào đường dẫn khó đoán.
- Chỉ phát **URL ký có thời hạn ngắn** sau khi API xác minh quyền download; hoặc tải qua API proxy có PEP.
- Bảo vệ `object_key`: không chấp nhận đường dẫn/key do client tùy ý chọn, không cho tải file của job khác.
- Tránh ghi URL ký vào log, analytics, header referer hoặc nơi chia sẻ không cần thiết; coi nó như khả năng truy cập tạm thời.
- Cân nhắc mã hóa at rest, thời hạn xóa tệp, giới hạn số lần tải, chống cache ngoài ý muốn, audit và quy trình hủy job/file.

Một URL ký thường vẫn có thể sử dụng đến hết hạn **dù role bị thu hồi sau khi URL được phát**. Nếu yêu cầu thu hồi tức thời, cần cơ chế kiểm tra tại thời điểm tải hoặc vô hiệu hóa đối tượng/khóa theo thiết kế; không hứa hẹn thu hồi tức thời chỉ bằng việc đổi role.

### Tên tệp và header phản hồi

Filename từ người dùng hoặc tên báo cáo cần được chuẩn hóa an toàn trước khi đặt trong `Content-Disposition`. Không dùng ký tự điều khiển/đường dẫn từ client để tạo key storage hoặc header; đặt tên file bằng định danh ngẫu nhiên và chỉ dùng tên hiển thị đã được xử lý. Các giá trị báo cáo không được xem là template hay mã thực thi khi sinh file.

## 12. Những rủi ro đặc thù của nội dung file export

### 12.1. CSV/Spreadsheet formula injection

Giả sử trường `report.title` do người dùng nhập có nội dung mở đầu bằng ký tự `=`, `+`, `-` hoặc `@`. Một số chương trình bảng tính có thể diễn giải giá trị này như công thức khi người nhận mở CSV. Đôi khi chuỗi có khoảng trắng hoặc ký tự điều khiển ở đầu cũng nguy hiểm tùy chương trình.

**CSV escaping thông thường (bao chuỗi bằng dấu ngoặc kép)** chủ yếu bảo vệ cấu trúc cột và dấu phân cách, **không đủ để ngăn thực thi công thức** trong ứng dụng bảng tính. Khi xuất dữ liệu không tin cậy cần chọn biện pháp phù hợp định dạng/người nhận:

- Với CSV dành cho spreadsheet, xử lý các giá trị có nguy cơ bị coi là công thức theo quy tắc đã kiểm thử với phần mềm mục tiêu (ví dụ biến thành literal text bằng tiền tố thích hợp, đồng thời ghi nhận việc thay đổi cách hiển thị).
- Nếu tạo XLSX, ghi cột không tin cậy bằng **kiểu string**, không tự tạo ô công thức từ nội dung client.
- Escape dấu phân cách, ngoặc kép và newline đúng chuẩn CSV; giới hạn kích thước trường và kiểm tra dữ liệu không hợp lệ.
- Không dùng “lọc ký tự đầu tiên” đơn giản nếu có thể có tab, khoảng trắng, ký tự điều khiển hoặc biến thể mã hóa ở đầu.

Đây là lớp **an toàn định dạng đầu ra**, khác với kiểm tra authorization. Một CSV được xử lý an toàn nhưng chứa object ngoài quyền **vẫn là rò rỉ dữ liệu**.

### 12.2. Dữ liệu nhạy cảm, metadata và tổng hợp

Tránh export những trường như token, API key, thông tin định danh nhạy cảm, lịch sử thay đổi quyền hoặc dữ liệu nội bộ chỉ vì query dùng `SELECT *`. Dù không chứa trực tiếp nội dung record, số lượng bản ghi, phân nhóm nhỏ hay file tên người sở hữu cũng có thể tiết lộ thông tin. Nếu báo cáo có thống kê theo nhóm ít người, cần đánh giá rủi ro suy diễn và áp chính sách dữ liệu tổng hợp phù hợp.

### 12.3. File đính kèm, comment và dữ liệu qua JOIN

Nếu báo cáo `R42` có comment `C9` hoặc file đính kèm `A3`, quyền đọc report không đương nhiên cấp quyền xuất mọi object con. Hãy xác định policy quan hệ: comment có kế thừa quyền từ report không; attachment có phân loại riêng không; dữ liệu audit có quyền đặc biệt không.

Một JOIN cũng phải giữ tenant:

```sql
SELECT r.id, r.title, c.id AS comment_id, c.body
FROM reports r
JOIN comments c
  ON c.report_id = r.id
 AND c.tenant_id = r.tenant_id
WHERE r.tenant_id = :verifiedTenantId
  AND r.id = :authorizedReportId
  -- Cần thêm predicate quyền riêng của comment nếu policy không kế thừa.
  AND c.visibility = 'tenant';
```

Đây **không phải truy vấn hoàn chỉnh để cho phép xuất comment**. `:authorizedReportId` chỉ cho biết report cha đã kiểm tra; comment vẫn có thể cần owner/ACL, classification, role và điều kiện theo tenant riêng. Nếu không chứng minh được chính sách của object con, không đưa nó vào export.

## 13. Đường lỗi, timeout và kiểm toán

Quyết định quyền phải duy trì **deny by default** và **fail closed** cả khi tạo file:

| Lỗi | Hành vi an toàn |
|---|---|
| Role/entitlement service timeout | Không coi subject là auditor mặc định; chặn hoặc hủy job |
| Không xác minh được `tenantId` của một record | Không đưa record vào file; với all-or-nothing thì hủy toàn bộ |
| Classification thiếu hoặc sai schema | Không mặc định `public`; chặn theo policy |
| Export query trả nhiều record hơn phạm vi được phép | Dừng, không publish file; điều tra predicate/ACL |
| File writer lỗi sau khi ghi một phần | Không đánh dấu `ready`; giữ tệp tạm private và dọn dẹp |
| Download service không kiểm tra được quyền job | Không cấp file/link |
| Policy version đổi giữa các chunk | Dùng chiến lược consistency đã định, không tùy ý đổi sang quyền rộng hơn |
| Worker retry sau timeout | Không nhân đôi job/tệp hoặc tự bỏ kiểm tra quyền để “chạy cho xong” |
| Audit bắt buộc của export nhạy cảm không ghi được | Áp chính sách fail closed đã phê duyệt, tránh xuất không có dấu vết bắt buộc |

Một event audit hữu ích gồm `requestId`, chủ thể đã xác minh, tenant, action `report:export`, selection mode, số record được phép, danh sách loại cột/sensitivity (không cần ghi nội dung), policy version, trạng thái job, thời điểm tạo và tải, quyết định `Permit/Deny/Indeterminate`, mã lý do, mức assurance khi liên quan.

Audit phải phân biệt rõ **đã cho phép yêu cầu**, **đã tạo file thành công**, **đã phát link** và **đã tải file**. Không gọi một event `Permit` là bằng chứng file đã hoàn tất. Dùng correlation ID xuyên API–PDP–worker–storage, tránh ghi token, signed URL hoặc toàn bộ dữ liệu export vào log.

## 14. Ma trận kiểm thử Object access qua export

Thiết lập môi trường thử nghiệm với hai tenant `north` và `south`. Alice có permission `report:export` và `report:read` trong `north`, được phép đọc `N-101`, không được đọc `N-102` private của Bob. `S-201` thuộc `south`. Trong policy thử nghiệm, export cần MFA gần đây và cột `customerEmail` chỉ dành cho role có quyền PII riêng.

| ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| X01 | Alice xuất riêng `N-101`, cột cho phép, MFA hợp lệ | Tạo file chỉ chứa `N-101` và các cột được duyệt |
| X02 | User không có `report:export` nhưng có quyền đọc | Từ chối tạo export |
| X03 | Alice yêu cầu `N-102` private của Bob | Không xuất object; all-or-nothing từ chối |
| X04 | Alice chọn `N-101` và `S-201` khác tenant | Không có bản ghi `south`; all-or-nothing từ chối |
| X05 | Alice chọn ID không tồn tại hoặc ID giả | Không tiết lộ ID nào tồn tại; không tạo file ngoài quyền |
| X06 | Alice sửa filter `tenantId=south` trong request | Server dùng tenant đã xác minh, không tin filter để cấp quyền |
| X07 | Alice yêu cầu cột `customerEmail`, `internalNote` | Từ chối cột không có permission, không lộ dữ liệu qua file |
| X08 | Client thêm trường `role=admin` hoặc `canExport=true` | Không ảnh hưởng đến quyết định cấp quyền |
| X09 | Export “all results” có report private và cross-tenant | Chỉ gồm authorized subset; không query toàn database |
| X10 | Export qua JOIN có comment/attachment bị hạn chế | Không đưa object con trái quyền |
| X11 | Batch gồm ID trùng | Chuẩn hóa tập ID; không đếm sai hoặc bỏ kiểm tra |
| X12 | Export nhiều trang và ACL đổi trước trang tiếp theo | Tuân thủ mô hình snapshot/version/recheck đã chọn |
| X13 | Role auditor bị thu hồi khi job còn `queued` | Worker không tiếp tục dựa trên quyền đã hết hiệu lực theo policy |
| X14 | File ready nhưng user tải bằng tài khoản/tenant khác | Từ chối truy cập job/file, kể cả biết job ID |
| X15 | Job ID ngẫu nhiên nhưng URL download không có PEP | Integration test phát hiện thiếu authorization |
| X16 | Signed URL bị dùng sau khi quyền thu hồi | Hành vi theo thời hạn/revocation model đã công bố; không kỳ vọng thu hồi tức thời giả |
| X17 | PIP timeout hoặc thiếu classification bắt buộc | Fail closed, không publish file |
| X18 | CSV chứa chuỗi bắt đầu như công thức | File xuất như văn bản an toàn theo định dạng đã chọn |
| X19 | Export bị lỗi giữa chừng | Không có file partial tải được; cleanup đúng |
| X20 | Retry job sau timeout | Không bỏ qua policy hoặc tạo nhiều file không kiểm soát |
| X21 | Count/pagination cho biết số bản ghi ngoài quyền | Không lộ số lượng/metadata ngoài scope |
| X22 | Hệ thống chỉ kiểm tra role ở UI, bỏ qua endpoint | Gọi HTTP trực tiếp vẫn bị server chặn |

**Bằng chứng cần thu thập** không chỉ là status code:

- **Database:** kiểm tra số bản ghi được chọn và đúng tenant/owner/ACL/classification.
- **File:** mở file kết quả, so sánh chính xác từng dòng và từng cột được phép; không có bản ghi hoặc trường trái quyền.
- **Job/storage:** trạng thái `queued/running/ready/failed`, file partial, TTL, quyền truy cập và cleanup.
- **Download:** thử user khác, tenant khác, hết hạn, quyền bị thu hồi, ID job đoán được, link lộ.
- **Audit:** quyết định, số lượng record được xuất, policy version và kết quả tải thực tế đúng; không chứa bí mật.

### Unit test minh họa cho quyền từng object và all-or-nothing

```ts
// Các kiểu và hàm lấy từ ví dụ TypeScript ở mục 9.
const NOW = 1_800_000_000_000;
const alice: Subject = {
  id: "alice", active: true, sessionValid: true,
  activeTenantId: "north", memberTenants: ["north"],
  rolesByTenant: { north: ["auditor"] }, clearance: "internal",
  mfaVerifiedAtMs: NOW - 60_000,
};
const n101: Report = {
  id: "N-101", tenantId: "north", ownerId: "alice",
  visibility: "private", classification: "internal",
  title: "Q4", status: "approved", createdAt: "2026-11-01",
};
const n102: Report = { ...n101, id: "N-102", ownerId: "bob" };
const s201: Report = { ...n101, id: "S-201", tenantId: "south" };

expect(canUseExportFunction(alice, NOW)).toBe(true);
expect(canExportReport(alice, n101)).toBe(true);
expect(canExportReport(alice, n102)).toBe(false);
expect(canExportReport(alice, s201)).toBe(false);
expect(canUseExportFunction({
  ...alice, rolesByTenant: { north: ["viewer"] },
}, NOW)).toBe(false);
expect(canUseExportFunction({
  ...alice, mfaVerifiedAtMs: NOW - 10 * 60_000,
}, NOW)).toBe(false);

let filesCreated = 0;
const repo: ExportRepository = {
  // Fixture cố tình trả một record private cùng tenant để kiểm tra PDP.
  findReportsInTenant: async (_tenant, ids) =>
    [n101, n102].filter(r => ids.includes(r.id)),
  createPrivateExport: async () => {
    filesCreated++;
    return "exp_opaque_id";
  },
};

const rejected = await requestSelectedExport(alice, {
  ids: ["N-101", "N-102"], columns: ["title"],
}, repo, NOW);
expect(rejected.kind).toBe("rejected");
expect(filesCreated).toBe(0);

const success = await requestSelectedExport(alice, {
  ids: ["N-101"], columns: ["id", "title"],
}, repo, NOW);
expect(success.kind).toBe("created");
expect(filesCreated).toBe(1);
```

Các `expect` giả định môi trường Jest/Vitest. Ví dụ test đơn vị kiểm tra logic với fixture, chưa chứng minh repository thật lọc đúng tenant hoặc file writer không tự lấy thêm dữ liệu. **Integration test** phải gọi route thật, dùng hai tenant có dữ liệu gần giống nhau, xác minh query/batch, open file, kiểm tra download và thay đổi role trong thời gian job chạy. Nên có test đối chứng thành công để bộ test không “đạt” chỉ vì tất cả export đều bị từ chối.

## 15. Bài tập tình huống: Export khách hàng từ nhiều tenant

Một ứng dụng SaaS có các tenant `alpha` và `beta`. Người dùng Linh có role `analyst` ở `alpha`, permission `customer:export` và được đọc các khách hàng do nhóm mình phụ trách. Linh không có role tại `beta`. Ở `alpha` có một khách hàng `C10` Linh được xem và một khách hàng `C11` private của nhóm khác; `C99` thuộc `beta`.

API mới được viết:

```http
POST /api/customers/export
Authorization: Bearer <verified-token>
Content-Type: application/json

{
  "customerIds": ["C10", "C11", "C99"],
  "columns": ["name", "email", "internalRiskNote"]
}
```

Lập trình viên đã kiểm tra role `analyst` nhưng SQL chỉ có `WHERE id IN (...)`. Worker xuất file dưới service account có quyền đọc mọi tenant. File nằm ở storage và người tải chỉ cần biết `jobId`.

**Câu hỏi:**

1. Những ranh giới quyền nào bị bỏ qua ở API, worker và download?
2. Permission `customer:export` đã đủ để xuất cả `C11` và `C99` chưa? Vì sao?
3. Khi Linh chọn các ID không cùng phạm vi, bạn chọn all-or-nothing hay authorized subset? Cần trả response thế nào để không dò được đối tượng ngoài quyền?
4. Trường `internalRiskNote` nên được kiểm tra ra sao? Điều gì xảy ra nếu writer dùng `SELECT *`?
5. Nếu quyền analyst của Linh bị thu hồi trong lúc job chạy, bạn sẽ kiểm tra lại ở những thời điểm nào? Một URL có chữ ký phát ra trước khi thu hồi có giới hạn gì?
6. Hãy đề xuất ít nhất sáu test bao gồm dữ liệu file, cross-tenant, quyền cột, job lifecycle, direct download và lỗi PIP/PDP.

**Gợi ý:** Phải kiểm tra quyền dùng export và quyền **trên từng customer** trong đúng tenant, chỉ xuất trường cho phép. Service account chỉ là danh tính hạ tầng, không tự cho phép worker bỏ qua quyền của Linh. File/job có ACL, TTL và điểm kiểm tra download riêng. Khi quyền bị thu hồi, hệ thống cần tuân thủ chính sách độ mới/thu hồi đã xác định; không thể gọi lại một file đã nằm ngoài sự kiểm soát sau khi người dùng tải xuống.

## 16. Checklist trước khi triển khai và kết luận

Trước khi đưa một endpoint export vào production, hãy xác nhận:

1. Có permission nghiệp vụ export được khai báo rõ, không tự kế thừa từ read/update hoặc từ role có tên “admin”.
2. PEP bảo vệ endpoint tạo job, worker, endpoint trạng thái và download.
3. Mọi object có canonical ID/type/tenant và nguồn thuộc tính tin cậy; quyền đối tượng không được suy ra từ danh sách ID client gửi.
4. Query/row filter phản ánh đúng owner, ACL, group, classification, tenant và các policy Deny áp dụng.
5. Các cột có allowlist và field-level authorization; không xuất secret hay metadata ngoài quyền.
6. Quy tắc all-or-nothing/authorized subset, snapshot/recheck và hành vi khi quyền thu hồi được định nghĩa rõ.
7. Worker dùng phạm vi ủy quyền có kiểm soát, không dùng service account để bypass chính sách của người yêu cầu.
8. File private, job/download có authorization, signed URL có TTL phù hợp, file partial không thể tải.
9. Định dạng file xử lý CSV formula injection và escape dữ liệu không tin cậy theo phần mềm đích.
10. Có test âm tính trên đối tượng, tenant, cột, batch, join, job, download, lỗi mạng, cache và audit.

**Ghi nhớ:** Object-level access qua export phải được bảo vệ **từ yêu cầu đến file cuối cùng**. Quyền `report:export` chỉ cho phép sử dụng **chức năng**; tập record, trường dữ liệu và file kết quả vẫn cần quyết định riêng trên đúng subject, action, resource, tenant và context. Áp policy ở server, lọc dữ liệu tại nguồn, fail closed khi thiếu thuộc tính, kiểm tra lại khi chạy nền, bảo vệ link download và đối chiếu nội dung file trong kiểm thử là những biện pháp thiết yếu để tránh BOLA/IDOR khi dữ liệu được xuất khỏi ứng dụng.
