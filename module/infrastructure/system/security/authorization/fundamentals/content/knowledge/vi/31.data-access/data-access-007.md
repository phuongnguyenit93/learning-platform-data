# Data export authorization — Phân quyền xuất dữ liệu

> **Chương:** Data access  
> **Học phần:** `SECURITY_AUTHORIZATION_FUNDAMENTALS` — nền tảng phân quyền theo chủ thể, hành động, tài nguyên và ngữ cảnh; thực hành RBAC, ABAC, quyền ở cấp đối tượng và tenant, thực thi trên server, kiểm toán và kiểm thử truy cập trái phép.

Một người dùng có quyền **xem** đơn hàng trên giao diện chưa chắc có quyền **xuất** toàn bộ đơn hàng thành CSV. Xem dữ liệu thường diễn ra qua một truy vấn giới hạn và một giao diện do ứng dụng kiểm soát. Sau khi xuất, một bản sao dữ liệu có thể được lưu trên thiết bị, chia sẻ, tải lên dịch vụ khác hoặc tồn tại vượt thời hạn phiên đăng nhập. Vì vậy, **xuất dữ liệu là một hành động cần quyết định cấp quyền riêng, xuyên suốt vòng đời của tệp xuất**.

Bài học này giải thích cách thiết kế quyền xuất dữ liệu an toàn khi ứng dụng có nhiều tenant, quyền theo dòng/cột, job chạy nền và đường dẫn tải xuống.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt quyền đọc dữ liệu (`read`) với quyền tạo, thực thi, tải và chia sẻ bản xuất (`export`).
2. Xác định đầy đủ **subject, action, resource, context** khi đánh giá quyền xuất.
3. Kết hợp RBAC, ABAC, quyền trên từng đối tượng, giới hạn tenant, dòng và trường dữ liệu.
4. Đặt điểm kiểm tra quyền tại API, worker và luồng tải tệp; xử lý thu hồi quyền và job bất đồng bộ.
5. Thiết kế kiểm toán và kiểm thử để phát hiện xuất quá phạm vi, IDOR/BOLA và rò rỉ liên tenant.

## 2. Quyền xuất dữ liệu khác quyền đọc ở đâu?

Ví dụ: nhân viên kinh doanh được xem các đơn hàng thuộc khu vực miền Nam, mỗi lần 50 dòng. Nếu API xuất cho phép tải 2 triệu đơn hàng của toàn công ty, người này đã vượt phạm vi được cấp dù vẫn đang đăng nhập hợp lệ.

| Khía cạnh | Đọc trên giao diện | Xuất dữ liệu |
|---|---|---|
| Hành động | `orders:read` | `orders:export:create`, `orders:export:download` |
| Khối lượng | Có thể phân trang, lọc trên server | Có thể chứa hàng nghìn đến hàng triệu bản ghi |
| Dữ liệu trả về | Thường là những cột màn hình cần | Có thể gồm các cột nhạy cảm không hiển thị |
| Thời gian truy cập | Trong phiên yêu cầu hiện tại | Có thể tạo job, sinh tệp và tải vào thời điểm khác |
| Khả năng kiểm soát | Server kiểm soát truy vấn sau mỗi yêu cầu | Bản sao đã tải có thể được sử dụng bên ngoài hệ thống |
| Rủi ro | Truy cập trái phép một tập dữ liệu | Trích xuất hàng loạt, chia sẻ hoặc lưu trữ trái quy định |

Không nên suy luận `read = true` thì `export = true`. Một chính sách có thể cho phép xem bản ghi nhưng từ chối xuất, hoặc cho xuất một tập cột nhỏ hơn tập cột được xem. Ngược lại, người dùng không thể dùng quyền `export` để vượt giới hạn dòng/cột vốn ràng buộc họ.

Để tránh quyền quá rộng, có thể tách các hành động:

- `export:create`: yêu cầu sinh bản xuất.
- `export:execute`: worker được phép thực thi job đã được phê duyệt trong phạm vi xác định.
- `export:status`: xem trạng thái job.
- `export:download`: nhận tệp đã sinh.
- `export:share`: cấp quyền tải cho một chủ thể khác, nếu sản phẩm hỗ trợ.
- `export:cancel`: dừng job hoặc yêu cầu xóa tệp.

Tên quyền do từng hệ thống quy định; điểm cốt lõi là mỗi hành động có kiểm tra quyền trên server và ranh giới rõ ràng.

## 3. Mô hình hóa quyết định cấp quyền

Một quyết định xuất nên trả lời **ai** muốn **làm gì**, với **tài nguyên nào**, trong **ngữ cảnh nào**, và cuối cùng được xuất **phạm vi nào**.

| Thành phần | Ví dụ trong hệ thống quản lý đơn hàng |
|---|---|
| **Subject (chủ thể)** | `user_42`, thuộc `tenant_A`, vai trò `sales_analyst`, trạng thái tài khoản đang hoạt động |
| **Action (hành động)** | `orders:export:create` hoặc `orders:export:download` |
| **Resource (tài nguyên)** | Bộ dữ liệu `orders`, một báo cáo đã lưu, job `export_731` hoặc tệp kết quả |
| **Context (ngữ cảnh)** | Mục đích được phê duyệt, phân loại dữ liệu, MFA gần đây, thời gian, trạng thái phê duyệt |
| **Effective scope (phạm vi hiệu lực)** | Tenant A, khu vực `VN-SOUTH`, đơn hàng trong khoảng ngày cho phép, cột `id/date/amount` |
| **Obligations (nghĩa vụ đi kèm)** | Ghi audit log, giới hạn số dòng, mã hóa, thời hạn giữ tệp, watermark nếu cần |

Quyết định an toàn không chỉ là `allow: true`; nó cần mang theo phạm vi và ràng buộc mà tầng truy vấn, tạo tệp, lưu trữ và tải xuống phải thực thi. Cần có một nơi xác định chính sách (policy decision point — PDP) và các nơi áp dụng chính sách (policy enforcement point — PEP) ở server.

### RBAC, ABAC và quyền trên đối tượng phối hợp thế nào?

- **RBAC:** chỉ các vai trò thích hợp được yêu cầu xuất. Ví dụ `viewer` chỉ xem, `analyst` có thể xuất dữ liệu thông thường.
- **ABAC:** xét thuộc tính của người dùng, dữ liệu và hoàn cảnh. Ví dụ, dữ liệu `restricted` cần MFA mới xác nhận và một mục đích sử dụng đã được duyệt.
- **Object-level authorization:** một job cụ thể chỉ được xem/tải bởi người tạo hoặc người đã được cấp quyền chia sẻ hợp lệ.
- **Tenant isolation:** dữ liệu của tenant B không thể được xuất thông qua tài khoản tenant A, kể cả biết ID của report hoặc job.
- **Row/column-level authorization:** quyền xuất bị thu hẹp theo khu vực, phòng ban, chủ sở hữu bản ghi, nhãn phân loại và các trường được phép.

Không có vai trò nào mặc nhiên bỏ qua tenant hoặc phân loại dữ liệu. Ngay cả vai trò `tenant_admin` cũng phải tuân theo ranh giới tenant và chính sách dữ liệu nhạy cảm.

### Ví dụ về ma trận chính sách

Giả định một ứng dụng quản lý đơn hàng có các tập dữ liệu thông thường và nhạy cảm. Đây là **chính sách minh họa**, không phải quy tắc bắt buộc cho mọi tổ chức.

| Vai trò | Xem danh sách | Xuất dữ liệu thông thường | Xuất cột nhạy cảm |
|---|---|---|---|
| `viewer` | Được, trong phạm vi đã cấp | Không | Không |
| `sales_analyst` | Được, trong khu vực đã cấp | Được, trong khu vực đã cấp | Không |
| `data_steward` | Theo phạm vi phân công | Được với mục đích hợp lệ | Chỉ khi có phê duyệt và kiểm tra bổ sung |
| `tenant_admin` | Trong tenant quản trị | Theo chính sách tenant | Không mặc nhiên được phép |
| `security_auditor` | Chỉ metadata/audit cần thiết | Không mặc nhiên được phép | Không mặc nhiên được phép |

**Tình huống:** An thuộc `tenant_A`, có vai trò `sales_analyst`, được phụ trách khu vực `VN-SOUTH`. An yêu cầu xuất đơn hàng quý này gồm `order_id`, `created_at`, `amount`. Hệ thống có thể cho phép nếu khoảng thời gian và mục đích hợp lệ, nhưng chỉ xuất đơn hàng của tenant A tại `VN-SOUTH`. Nếu An thêm cột `customer_phone` hoặc đổi khu vực sang `VN-NORTH`, hệ thống phải từ chối phần yêu cầu vượt quyền; lựa chọn từ chối toàn bộ là cách dễ kiểm chứng và tránh hiểu nhầm về phạm vi tệp.

## 4. Kiểm tra quyền tại từng giai đoạn

Một bản xuất bất đồng bộ có ít nhất ba thời điểm đáng chú ý: lúc yêu cầu, lúc worker thực sự truy vấn và lúc người dùng tải tệp.

```mermaid
flowchart TD
    U[Người dùng yêu cầu export] --> A[API xác thực subject]
    A --> B{Cho phép tạo export?}
    B -->|Không| D[403 và audit từ chối]
    B -->|Có| C[Lưu job, phạm vi yêu cầu và người tạo]
    C --> Q[Hàng đợi]
    Q --> W[Worker tải lại subject và chính sách]
    W --> E{Còn đủ quyền và phạm vi?}
    E -->|Không| X[Hủy hoặc từ chối job, audit]
    E -->|Có| F[Truy vấn theo tenant, dòng và cột được phép]
    F --> G[Lưu tệp vào vùng lưu trữ riêng tư]
    G --> H[Người dùng yêu cầu tải]
    H --> I{Được phép tải job và dữ liệu hiện tại?}
    I -->|Không| D
    I -->|Có| J[Stream tệp hoặc phát URL thời hạn ngắn]
```

### 4.1. API tạo yêu cầu xuất

Ví dụ endpoint `POST /v1/exports` nhận:

```json
{
  "datasetId": "orders",
  "columns": ["order_id", "created_at", "amount"],
  "filters": {
    "region": "VN-SOUTH",
    "from": "2026-07-01",
    "to": "2026-10-01"
  },
  "format": "csv",
  "purposeId": "approved_sales_report_15"
}
```

Server cần:

1. Lấy `userId`, `tenantId`, vai trò và thuộc tính tin cậy từ phiên/token đã xác thực kết hợp dữ liệu server; không tin `tenantId`, vai trò hoặc `isAdmin` do client khai.
2. Tải dataset/report theo định danh trong **phạm vi tenant đã xác thực**; từ chối nếu đối tượng không tồn tại hoặc không thuộc tenant.
3. Gọi bộ đánh giá quyền với hành động `export:create`, phân loại dữ liệu, mục đích đã được xác minh và các điều kiện liên quan.
4. Kiểm tra tất cả các cột, khoảng thời gian, khu vực, định dạng và hạn mức của yêu cầu. Phạm vi xuất thực tế phải là giao của phạm vi yêu cầu với phạm vi chính sách cho phép.
5. Lưu job với `creatorId`, `tenantId`, loại tài nguyên, dữ liệu yêu cầu đã chuẩn hóa, metadata chính sách cần thiết và trạng thái `queued`; ghi audit cho phép/từ chối.

Không nên nhận SQL, biểu thức lọc tùy ý, tên bảng hoặc đường dẫn đích do client tự gửi. Nếu cần bộ lọc linh hoạt, hãy dùng ngôn ngữ bộ lọc giới hạn với allowlist và tham số hóa.

### 4.2. Worker thực thi

Worker là tiến trình có quyền kỹ thuật đọc dữ liệu nhưng **không được coi quyền kỹ thuật đó là quyền nghiệp vụ của người dùng**. Worker phải nạp lại chủ thể, tenant, chính sách và đối tượng; bảo đảm người tạo vẫn hợp lệ hoặc job đã có một cơ chế phê duyệt độc lập, được thiết kế rõ ràng.

Nếu quyền bị thu hồi sau khi xếp hàng, chính sách thay đổi, tenant bị khóa hoặc một cột vừa được đánh dấu nhạy cảm, worker phải từ chối/hủy job hoặc buộc xử lý lại theo chính sách mới. Một snapshot về quyết định lúc tạo job chỉ có giá trị truy vết; không thay thế kiểm tra quyền lúc thực thi.

Truy vấn cuối cùng phải áp đặt bộ lọc trên server **ngay tại tầng truy cập dữ liệu**. Không truy vấn toàn bảng rồi mới lọc trong mã xuất vì điều đó có thể gây rò rỉ trong bộ nhớ, log, cache hoặc nhánh xử lý lỗi. Với dữ liệu lớn, nên phân trang theo cursor/stream dưới cùng ràng buộc tenant và quyền, đồng thời thực thi giới hạn số bản ghi, chi phí và thời gian chạy.

### 4.3. Tải xuống hoặc chia sẻ

`GET /v1/exports/{exportId}/download` là một lần **truy cập tài nguyên mới**. Server phải xác thực lại người tải, kiểm tra tenant, quyền trên job (người tạo hoặc chia sẻ hợp lệ), trạng thái job, thời hạn tệp và quyền tải dữ liệu tương ứng.

Đừng cho rằng người biết `exportId` hoặc có URL tệp là người được phép. ID khó đoán giảm khả năng dò quét, nhưng không thay được kiểm tra quyền ở cấp đối tượng (IDOR/BOLA).

Tệp nên được lưu trong bucket/container riêng tư, khóa lưu trữ do server tự tạo và không lộ tên đường dẫn nội bộ. Có hai cách giao tệp thường gặp:

- **Stream qua API:** API kiểm tra quyền rồi truyền nội dung qua kết nối đã xác thực, hỗ trợ kiểm soát từng lần tải.
- **URL ký tạm thời:** API kiểm tra quyền rồi cấp URL có thời hạn ngắn và giới hạn đúng đối tượng. URL ký thường hoạt động như một bearer token: ai có URL có thể dùng nó cho tới khi hết hạn, và việc thu hồi quyền ở ứng dụng có thể **không** hủy ngay URL đã phát. Cần TTL ngắn, bảo vệ URL khỏi log/referrer và khả năng thu hồi tệp/khóa khi cần.

Nếu có chức năng chia sẻ, kiểm tra `export:share` riêng, người nhận, tenant, phạm vi dữ liệu và thời hạn. Không chuyển quyền sử dụng dữ liệu nhạy cảm chỉ bằng thao tác chia sẻ liên kết thông thường.

## 5. Ví dụ triển khai chính sách và truy vấn an toàn

Đoạn TypeScript dưới đây là **mã giả có kiểu**, nhằm làm rõ thứ tự thực thi. Tên hàm hạ tầng như `loadUser`, `saveJob`, `db.query` là giao diện minh họa, cần được hiện thực theo ứng dụng thực tế.

```ts
type ExportRequest = {
  datasetId: string;
  columns: string[];
  regions: string[];
  from: string;
  to: string;
  purposeId: string;
};

type Subject = {
  id: string;
  tenantId: string;
  active: boolean;
  permissions: string[];
  allowedRegions: string[];
  mfaFresh: boolean;
};

type Dataset = {
  id: string;
  tenantId: string;
  classification: "internal" | "restricted";
};

const EXPORT_COLUMNS = ["order_id", "created_at", "amount"] as const;

function authorizeExportCreate(
  subject: Subject,
  dataset: Dataset,
  request: ExportRequest,
  purposeApproved: boolean
) {
  if (!subject.active || dataset.tenantId !== subject.tenantId)
    return { allow: false as const, reason: "tenant_or_account" };
  if (!subject.permissions.includes("orders:export:create"))
    return { allow: false as const, reason: "missing_permission" };
  if (!purposeApproved)
    return { allow: false as const, reason: "purpose_unapproved" };
  if (dataset.classification === "restricted" && !subject.mfaFresh)
    return { allow: false as const, reason: "additional_auth_required" };

  const columnsValid =
    request.columns.length > 0 &&
    request.columns.every(c => EXPORT_COLUMNS.includes(c as typeof EXPORT_COLUMNS[number]));
  const regionsValid =
    request.regions.length > 0 &&
    request.regions.every(r => subject.allowedRegions.includes(r));
  if (!columnsValid || !regionsValid)
    return { allow: false as const, reason: "scope_exceeded" };

  // Kiểm tra from/to, giới hạn ngày, hạn mức job và định dạng ở server.
  return {
    allow: true as const,
    scope: {
      tenantId: subject.tenantId,
      regions: request.regions,
      columns: request.columns,
      maxRows: 100_000
    }
  };
}

async function createExport(authenticatedUserId: string, request: ExportRequest) {
  const subject = await loadUser(authenticatedUserId);
  // Dataset được tra theo tenant của subject, không theo tenantId client gửi.
  const dataset = await loadDatasetInTenant(request.datasetId, subject.tenantId);
  if (!dataset) throw new HttpError(404, "Dataset not found");

  const purposeApproved = await verifyApprovedPurpose(subject, request.purposeId);
  const decision = authorizeExportCreate(subject, dataset, request, purposeApproved);
  if (!decision.allow) throw new HttpError(403, decision.reason);

  validateDateRangeAndQuota(request); // Server kiểm tra độ dài và giới hạn.
  return saveJob({
    creatorId: subject.id,
    tenantId: subject.tenantId,
    datasetId: dataset.id,
    requestedScope: decision.scope,
    requestedFilters: { from: request.from, to: request.to },
    status: "queued"
  });
}
```

Để minh họa cách **ép buộc phạm vi tại database**, giả sử worker đã **đánh giá lại** quyền xuất với vai trò của người tạo job và trả về phạm vi hiện tại. Truy vấn PostgreSQL bên dưới dùng một bộ cột cố định đã được cho phép:

```sql
SELECT order_id, created_at, amount
FROM orders
WHERE tenant_id = $1
  AND region = ANY($2::text[])
  AND created_at >= $3
  AND created_at < $4
ORDER BY created_at, order_id
LIMIT $5;
```

Các tham số lần lượt là `tenantId` do server xác minh, danh sách khu vực **giao giữa yêu cầu và quyền hiện tại**, thời gian bắt đầu, thời gian kết thúc và giới hạn số dòng (thường truy vấn thêm một dòng để phát hiện vượt hạn mức). Nếu không còn khu vực nào được phép hoặc cột yêu cầu vượt chính sách, worker phải từ chối trước khi truy vấn.

Không ghép trực tiếp tên cột hoặc điều kiện SQL từ chuỗi client. Khi cần xuất nhiều cột, ánh xạ mỗi lựa chọn sang danh sách cột được server cho phép. Kiểm tra thời gian hợp lệ và giới hạn số dòng tại nguồn, không dựa vào `LIMIT` như cơ chế phân quyền duy nhất. Nếu dữ liệu có ACL theo từng đối tượng, hãy bổ sung điều kiện ACL vào truy vấn hoặc dùng cơ chế row-level security phù hợp.

Worker có thể sử dụng service account để kết nối database; service account chỉ là **danh tính thực thi kỹ thuật**. Quyết định nghiệp vụ và bộ lọc dữ liệu vẫn phải gắn với chủ thể đã tạo job hoặc một ủy quyền được phê duyệt rõ ràng.

## 6. Chính sách khi quyền thay đổi trong lúc job chạy

Xuất dữ liệu có độ trễ nên dễ gặp lỗi *time of check/time of use* (TOCTOU):

1. 09:00 — An có quyền xuất và tạo job, job ở trạng thái `queued`.
2. 09:01 — Quản trị viên thu hồi quyền xuất của An.
3. 09:02 — Worker bắt đầu xử lý; nếu chỉ dựa vào quyết định lúc 09:00, tệp vẫn có thể được tạo trái chính sách mới.
4. 09:05 — An thử tải tệp. Nếu API chỉ kiểm tra trạng thái `ready`, quyền thu hồi không có tác dụng.

Chính sách mặc định dễ kiểm soát là **đánh giá lại quyền trước khi truy vấn và trước khi tải**. Với job dài, có thể kiểm tra lại theo từng đợt/batch hoặc dựa vào phiên bản chính sách và tín hiệu thu hồi. Nếu quyền bị thu hẹp giữa chừng, hủy job và loại bỏ tệp tạm; không ghép các phần dữ liệu từ nhiều trạng thái quyền mà không có quy tắc rõ ràng.

Một số nghiệp vụ có thể cần bản xuất được phê duyệt, có hiệu lực độc lập với phiên làm việc của người yêu cầu. Khi đó phải mô hình hóa **ủy quyền được phê duyệt** thành tài nguyên riêng với người phê duyệt, phạm vi, hạn sử dụng và khả năng thu hồi. Không tự suy diễn rằng mọi job có trạng thái `approved` luôn được phép chạy.

Job nên có máy trạng thái có kiểm soát, chẳng hạn `queued → running → ready → expired` hoặc `queued/running → denied/cancelled/failed`. Các thao tác đổi trạng thái phải chịu quyền thích hợp và ngăn job chạy lại bằng dữ liệu quyền cũ.

## 7. Bảo vệ bản xuất sau khi tạo

Phân quyền chỉ hiệu quả khi tệp kết quả được giữ trong vùng kiểm soát:

| Biện pháp | Mục đích |
|---|---|
| Bucket/container riêng tư, mã hóa khi lưu và truyền | Tránh truy cập công khai hoặc lộ nội dung qua kết nối |
| Khóa object do server sinh, không lấy tên tệp từ client | Tránh ghi đè, đoán đường dẫn hoặc truy cập chéo |
| Thời hạn lưu theo độ nhạy và chính sách dữ liệu | Giảm thời gian bản sao tồn tại ngoài nhu cầu nghiệp vụ |
| Hạn mức số dòng, số byte, tần suất và số job đồng thời | Hạn chế xuất hàng loạt ngoài ý muốn và lạm dụng tài nguyên |
| Tên tệp an toàn, header tải phù hợp, `Cache-Control: private, no-store` khi thích hợp | Hạn chế rò rỉ do tải xuống hoặc cache trung gian |
| Không ghi nội dung tệp, PII, đường dẫn có token vào log | Tránh tạo bản sao nhạy cảm ngoài luồng quản lý |
| Thu hồi/xóa tệp tạm và dọn job hết hạn | Giảm khả năng tải dữ liệu đã không còn cần thiết |

**Lưu ý cho CSV/spreadsheet:** dữ liệu do người dùng nhập có thể bắt đầu bằng ký tự mà ứng dụng bảng tính diễn giải thành công thức (`=`, `+`, `-`, `@`). Hãy áp dụng cơ chế chống CSV/spreadsheet formula injection phù hợp với định dạng, công cụ mở tệp và quy tắc escape. Đây là lớp bảo vệ đầu ra bổ sung, không thay thế phân quyền.

Nếu chuyển tệp qua email, webhook hoặc dịch vụ bên thứ ba, đích nhận cũng là một phần ngữ cảnh cần được ủy quyền. Không mặc định rằng được tạo tệp đồng nghĩa với được gửi nó tới địa chỉ bất kỳ.

## 8. Audit log: chứng minh ai đã xuất gì

Ghi nhận **cả quyết định cho phép lẫn từ chối** tại những bước quan trọng: tạo job, bắt đầu thực thi, hủy do thu hồi quyền, tải, chia sẻ, hết hạn và xóa. Một sự kiện audit có thể chứa:

```json
{
  "event": "data_export.download",
  "actorId": "user_42",
  "tenantId": "tenant_A",
  "exportId": "export_731",
  "datasetId": "orders",
  "decision": "allow",
  "policyVersion": "orders-export-v7",
  "rowCount": 2180,
  "columns": ["order_id", "created_at", "amount"],
  "timestamp": "2026-10-15T09:05:00Z",
  "correlationId": "req_a83f"
}
```

Nhật ký cần đủ để trả lời: ai yêu cầu, dữ liệu/tenant/phạm vi nào, chính sách và quyết định gì, có bao nhiêu dòng, tệp có được tải hoặc chia sẻ không. Tránh ghi giá trị hàng dữ liệu, thông tin định danh cá nhân không cần thiết hoặc URL ký có token vào log. Phân quyền đọc audit log và thời gian lưu nhật ký cũng cần chính sách riêng.

## 9. Các lỗi thường gặp và cách kiểm thử

### Lỗi thiết kế

- **Chỉ ẩn nút Export trên giao diện:** người dùng vẫn gọi API trực tiếp. Cần kiểm tra ở server.
- **Dùng chung `read` cho `export`:** người có quyền xem một phần dữ liệu có thể lấy bản sao hàng loạt.
- **Tin `tenantId`/role/filter từ request:** client có thể sửa tham số để xuất liên tenant hoặc vượt quyền theo khu vực.
- **Kiểm tra quyền tại API nhưng bỏ qua worker:** job vẫn chạy sau khi quyền đã bị thu hồi.
- **Chỉ kiểm tra quyền tạo job, bỏ qua quyền tải:** người khác có thể lấy tệp qua ID hoặc link.
- **Kiểm tra vai trò nhưng bỏ qua đối tượng:** người dùng cùng role tải được job của người khác (IDOR/BOLA).
- **Lọc dữ liệu sau khi xuất ra bộ nhớ:** một nhánh xử lý/log/cache có thể chứa dữ liệu ngoài phạm vi.
- **Dùng signed URL quá dài hoặc không giới hạn đối tượng:** link bị lộ vẫn có thể tải dữ liệu sau khi quyền ứng dụng thay đổi.

### Ma trận kiểm thử tối thiểu

| Trường hợp | Kết quả kỳ vọng |
|---|---|
| `viewer` gọi thẳng `POST /exports` | `403`, không tạo job |
| Analyst tenant A yêu cầu report của tenant B | `404` hoặc `403` theo chính sách che giấu sự tồn tại; không rò rỉ dữ liệu |
| Analyst đổi bộ lọc sang khu vực không được cấp | Từ chối xuất vượt phạm vi |
| Analyst yêu cầu thêm cột `customer_phone` bị cấm | Từ chối; không đưa cột vào tệp |
| Thu hồi quyền sau khi job xếp hàng, trước khi worker chạy | Worker đánh giá lại và từ chối/hủy |
| Thu hồi quyền sau khi tệp tạo xong, trước khi tải | API từ chối tải; xử lý tệp theo chính sách |
| Người dùng khác đoán/nhập `exportId` hợp lệ | Không được xem metadata hoặc tải nếu thiếu quyền trên job |
| Tệp hết hạn hoặc job thất bại | Không cung cấp URL tải |
| Xuất dữ liệu lớn vượt hạn mức | Từ chối, giới hạn hoặc chuyển quy trình phê duyệt đã định nghĩa |
| Dòng thuộc tenant khác xuất hiện trong dataset do phép nối | Không bao giờ có trong tệp, kể cả khi report ID hợp lệ |
| Thử chèn công thức vào một ô CSV | Ô được xuất theo quy tắc an toàn của định dạng đã chọn |

Ngoài test API, nên kiểm tra tệp thật: giải nén/đọc CSV hoặc bảng tính và đối chiếu **số dòng, tập ID, cột, tenant, vùng dữ liệu** với phạm vi đã cấp. Test cả trường hợp tải lặp, tải đồng thời, job chạy lại và thay đổi quyền ngay giữa quá trình xuất.

## 10. Bài thực hành áp dụng

Bạn thiết kế dịch vụ xuất `orders` cho một hệ thống SaaS có nhiều tenant. Quyền:

- `viewer`: chỉ xem đơn hàng được phân công.
- `analyst`: xuất ba cột `order_id`, `created_at`, `amount` của các khu vực được cấp.
- `data_steward`: có thể đề xuất xuất cột nhạy cảm thông qua quy trình phê duyệt.

Hãy xây dựng API `POST /exports`, worker và `GET /exports/{id}/download` sao cho:

1. `tenantId` được lấy từ chủ thể đã xác thực và áp dụng vào mọi truy vấn dữ liệu.
2. Chính sách trả về quyền **và phạm vi hiệu lực**; client không được mở rộng phạm vi đó.
3. Quyền được kiểm tra lại trước khi worker đọc dữ liệu và trước khi tải.
4. Tệp được giữ riêng tư, có thời hạn, được audit mà không ghi nội dung nhạy cảm vào log.
5. Tối thiểu các ca âm tính trong ma trận ở mục 9 đều từ chối đúng và không sinh dữ liệu ngoài quyền.

**Tiêu chí tự kiểm tra:** nếu một người dùng có thể đổi ID report, tenant, khu vực, cột, ID job hoặc thời điểm tải để lấy thêm dữ liệu, thiết kế chưa thực thi đầy đủ phân quyền xuất.

## 11. Những nguyên tắc cần nhớ

Quyết định cấp quyền xuất phải được đưa ra ở **server**, dựa trên subject, action, resource, context và phạm vi dữ liệu cụ thể. Quyền xem không tự động bao hàm quyền xuất. Đối với job chạy nền, quyền tại thời điểm tạo yêu cầu chưa đủ; worker và endpoint tải phải kiểm tra lại khi quyền hoặc dữ liệu có thể thay đổi. Cuối cùng, bản xuất phải chịu quản lý về lưu trữ, thời hạn, chia sẻ và audit, vì dữ liệu đã rời khỏi truy vấn tương tác của ứng dụng.
