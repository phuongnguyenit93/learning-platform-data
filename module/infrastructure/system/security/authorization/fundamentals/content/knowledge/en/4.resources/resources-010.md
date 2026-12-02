# Derived resource: tài nguyên dẫn xuất và cách kiểm soát quyền truy cập

Trong hệ thống thực tế, dữ liệu người dùng đọc thường không phải bản ghi gốc. Một tài liệu được tạo thành bản xem trước PDF; nhiều hóa đơn được xuất thành một file CSV; dữ liệu đơn hàng được tổng hợp thành biểu đồ; một bản ghi được lập chỉ mục tìm kiếm. Những sản phẩm tạo ra từ một hoặc nhiều tài nguyên nguồn như vậy có thể được xem là **derived resource** (tài nguyên dẫn xuất).

Vấn đề bảo mật là: **một người không được quyền xem dữ liệu gốc cũng không nên lấy được dữ liệu đó chỉ bằng cách truy cập bản dẫn xuất**. Nếu API kiểm tra quyền khi mở tài liệu nhưng bỏ qua quyền khi tải bản preview hoặc file export, toàn bộ cơ chế phân quyền có thể bị vượt qua.

Bài học **Derived resource** thuộc chương **Resource (bổ sung 2)** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Nội dung kết nối mô hình **subject – action – resource – context** với RBAC, ABAC, quyền theo đối tượng và tenant, chính sách tại server, vòng đời dữ liệu, kiểm toán và kiểm thử các lỗ hổng truy cập.

> **Phạm vi thuật ngữ:** “Derived resource” ở đây là cách gọi trong thiết kế bảo mật ứng dụng cho một tài nguyên được tạo hoặc tính toán từ tài nguyên khác; không phải tên một loại đối tượng chuẩn hóa chung cho mọi framework. Chính sách áp dụng phụ thuộc sản phẩm, mức nhạy cảm của dữ liệu và loại phép biến đổi.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện tài nguyên gốc và tài nguyên dẫn xuất trong API, storage, cache, tìm kiếm và báo cáo.
2. Phân tích nguồn dữ liệu, owner, tenant, hành động và ngữ cảnh để xác định quyền truy cập trên kết quả dẫn xuất.
3. Phân biệt **kế thừa phạm vi truy cập**, **kiểm tra tất cả nguồn**, **lọc theo người xem** và **công bố có chủ đích**.
4. Thiết kế việc thực thi quyền ở server cho preview/export, kể cả khi chính sách hoặc dữ liệu nguồn thay đổi.
5. Viết các ca kiểm thử chống IDOR/BOLA, rò rỉ qua URL tải xuống, cache, tìm kiếm và tổng hợp nhiều tenant.

## 2. Tài nguyên dẫn xuất là gì?

**Resource** là đối tượng mà ứng dụng muốn bảo vệ: file, bản ghi, hóa đơn, hợp đồng, tập dữ liệu, kết quả truy vấn hoặc API response. **Derived resource** được tạo ra từ một hoặc nhiều tài nguyên khác thông qua biến đổi, trích xuất, biểu diễn lại, lọc, tổng hợp hoặc tính toán.

| Tài nguyên nguồn | Phép biến đổi | Tài nguyên dẫn xuất |
| --- | --- | --- |
| Tài liệu DOCX | Render | PDF preview, hình thumbnail |
| Hóa đơn trong cơ sở dữ liệu | Kết xuất nhiều bản ghi | File CSV/XLSX export |
| Hồ sơ khách hàng | Đánh chỉ mục | Search index, snippet kết quả |
| Nhiều đơn hàng | Tổng hợp | Dashboard doanh thu, biểu đồ |
| Video nội bộ | Chuyển mã | Các bản video chất lượng khác nhau |
| Nhiều báo cáo | Tạo tài liệu | Báo cáo tổng hợp tự động |
| Bản ghi được bảo vệ | Tạo biểu diễn tạm | Cache response hoặc file tải xuống trong object storage |

Một derived resource có thể **được lưu lâu dài** (ví dụ PDF trong object storage), **được cache** hoặc **chỉ tồn tại trong thời gian xử lý request** (ví dụ JSON trả về từ một truy vấn tổng hợp). Việc không lưu xuống database **không làm mất yêu cầu phân quyền**: thông tin vẫn có thể bị lộ qua response, log, URL, cache hoặc mạng.

### 2.1. Quan hệ nguồn và tài nguyên dẫn xuất

```mermaid
flowchart LR
    A[Hóa đơn A - tenant T1] --> E[Export CSV]
    B[Hóa đơn B - tenant T1] --> E
    C[Hợp đồng C - tenant T1] --> P[PDF preview]
    C --> I[Search index và snippet]
    E --> D[File tải xuống]
    P --> S[Object storage / CDN]
    I --> Q[API tìm kiếm]
```

Mũi tên thể hiện **dòng dữ liệu**. Mỗi đường đến người dùng cuối — API tải xuống, URL file, CDN, endpoint tìm kiếm — đều là đường truy cập cần chính sách tương ứng. Kiểm tra quyền ở thao tác tạo tài nguyên dẫn xuất chưa đủ nếu tài nguyên đó có thể được tải lại sau này bằng một đường riêng.

### 2.2. Một tài nguyên dẫn xuất có thể nhạy cảm ngang hoặc hơn nguồn

- Bản preview có thể giữ toàn bộ nội dung của tài liệu gốc, kể cả trang bị ẩn trên giao diện.
- File CSV có thể gom nhiều bản ghi riêng lẻ thành một tập dữ liệu có giá trị cao hơn.
- Metadata như tên file, nhãn, tên khách hàng, số lượng kết quả và snippet cũng có thể tiết lộ dữ liệu hạn chế.
- Thống kê tổng hợp có thể cho phép suy luận thông tin về một cá nhân nếu tập dữ liệu quá nhỏ hoặc có thể truy vấn lặp theo nhiều bộ lọc.

Vì vậy, **không được mặc định rằng “dữ liệu đã qua xử lý” là dữ liệu công khai**.

## 3. Quyết định authorization cho derived resource

Mô hình cơ bản vẫn là:

```text
authorize(subject, action, resource, context, policy) → ALLOW | DENY
```

Điểm khác biệt là `resource` lúc này có thể mang **quan hệ phụ thuộc vào tài nguyên nguồn**. Server cần biết đối tượng dẫn xuất được tạo từ đâu và chính sách truy cập áp dụng với mối quan hệ đó.

Giả sử An thuộc tenant `T1`, có role `analyst` và permission `report:read`. An yêu cầu tải file báo cáo `R-12`, được tạo từ ba hóa đơn `I-1`, `I-2`, `I-3`.

| Thành phần | Thông tin phải xét |
| --- | --- |
| **Subject** | An được xác thực; role/permission hiện hành trong `T1` |
| **Action** | `report:download` (có thể khác `report:read` hoặc `report:create`) |
| **Resource** | `R-12`, tenant sở hữu, kiểu file, nguồn `I-1..I-3`, trạng thái tạo file |
| **Context / Environment** | Phiên còn hợp lệ, yêu cầu từ kênh được phép, thời điểm và trạng thái chia sẻ |
| **Policy** | Điều kiện nào cho phép tải `R-12`? Có cần quyền đọc tất cả hóa đơn nguồn không? |

**Có `report:read` không mặc nhiên có `report:download`**, và có quyền tải một báo cáo không mặc nhiên có quyền tải mọi báo cáo khác. Quyền còn phụ thuộc nguồn dữ liệu, tenant, chủ sở hữu, chính sách và mức độ nhạy cảm.

## 4. Bốn mô hình kiểm soát truy cập thường gặp

Không có một công thức duy nhất cho mọi derived resource. Cần chọn và ghi rõ **quy tắc kế thừa/quy tắc công bố** tùy cách tài nguyên được tạo ra và sử dụng.

### 4.1. Kế thừa quyền từ một nguồn

Với bản PDF preview, thumbnail hay bản video chuyển mã từ **một** tài liệu nguồn, quy tắc thông thường là: muốn đọc bản dẫn xuất, người dùng phải có quyền đọc tài liệu nguồn; nếu thao tác là tải file hoặc chia sẻ, có thể cần thêm permission riêng.

```text
ALLOW preview:read IF
    canRead(subject, originalDocument, context)
    AND subject.canPerform(preview:read)
```

Ví dụ `DOC-42` thuộc tenant `T1` và chỉ chủ sở hữu được đọc. Bản preview `PREVIEW-42` cũng chỉ được phục vụ cho những chủ thể có quyền đọc `DOC-42`, dù file preview nằm ở đường dẫn storage dễ đoán.

### 4.2. Dẫn xuất từ nhiều nguồn: chính sách tất cả nguồn

Nếu file export chứa **nguyên vẹn** nhiều đối tượng, một chính sách an toàn là chỉ cho tải khi chủ thể được đọc **tất cả nguồn** (quy tắc giao, *intersection*), ngoài permission tải/xuất file:

```text
ALLOW export:download IF
    canDownloadExport(subject)
    AND every(source in export.sources, canRead(subject, source))
```

Nếu trong năm hóa đơn có một hóa đơn không được xem, **không thể chỉ vì xem được bốn hóa đơn còn lại mà cho tải file chứa cả năm**. Quy tắc “chỉ cần đọc được ít nhất một nguồn” (*union*) thường gây rò rỉ trong trường hợp export giữ đầy đủ nội dung.

Đây là **một chính sách minh họa** dành cho artifact chứa toàn bộ dữ liệu đầu vào. Có hệ thống tạo một bản dẫn xuất đã **lọc các phần không được phép** trước khi trả kết quả; khi đó phải có chính sách và cách xây dựng đầu ra phù hợp như mục tiếp theo.

### 4.3. Derived resource được lọc theo chủ thể

Kết quả tìm kiếm hoặc danh sách có thể được dựng **riêng cho người yêu cầu**: chỉ lấy bản ghi được phép rồi mới tạo snippet, tổng số và biểu diễn trả về.

```text
Các tài liệu tồn tại: A, B, C, D
An được đọc:            A, C
Kết quả cho An:         dữ liệu/snippet của A, C
```

Ở mô hình này, điều kiện là **mọi phần thực sự xuất hiện trong response phải được phép**; không cần An có quyền đọc cả B và D vì chúng không xuất hiện. Tuy nhiên, cần kiểm soát cả `totalCount`, facet, autocomplete, highlight và nội dung snippet, nếu không metadata vẫn có thể tiết lộ đối tượng bị cấm.

Tránh cache response theo mỗi query chung cho mọi người dùng khi kết quả phụ thuộc vào quyền; cache key và chính sách tái sử dụng phải xét đủ tenant, chủ thể/nhóm quyền, phiên bản policy và mức độ nhạy cảm.

### 4.4. Dữ liệu được công bố có chủ đích

Đôi khi doanh nghiệp muốn công bố một báo cáo đã tổng hợp, biên tập hoặc khử nhận dạng với phạm vi rộng hơn tài nguyên nguồn. Đây là **quyết định công bố/declassification riêng**, cần chính sách, người chịu trách nhiệm, quy trình duyệt và kiểm tra nguy cơ suy luận; không phải thuộc tính tự phát của mọi phép tổng hợp.

Ví dụ một báo cáo “tổng doanh thu tháng của toàn công ty” có thể chia sẻ cho hội đồng quản trị dù từng hóa đơn vẫn chỉ dành cho bộ phận kế toán. Việc mở rộng phạm vi cần được **ủy quyền rõ ràng** và kiểm soát số lượng mẫu, bộ lọc, độ chi tiết hoặc các quy tắc bảo vệ dữ liệu thích hợp.

| Loại đầu ra | Quy tắc tiếp cận ban đầu | Khi cần mở rộng quyền |
| --- | --- | --- |
| Preview từ một tài liệu | Kế thừa quyền đọc nguồn | Chỉ theo chính sách chia sẻ riêng được phê duyệt |
| Export gồm nhiều bản ghi nguyên vẹn | Quyền tải và quyền đọc tất cả nguồn | Lọc nguồn trước khi tạo hoặc dùng chính sách xuất dữ liệu rõ ràng |
| Danh sách/search response theo người xem | Trả về chỉ các mục được phép | Không công bố count/snippet của mục bị cấm |
| Báo cáo thống kê chia sẻ rộng | Chính sách báo cáo riêng, hạn chế suy luận | Quy trình duyệt công bố và xác định mức chi tiết được phép |

## 5. Tenant, owner và quan hệ nguồn phải được giữ đúng

Trong ứng dụng đa tenant, nguy cơ phổ biến là **cross-tenant data leak** khi hệ thống tạo báo cáo hoặc lập chỉ mục bằng truy vấn không giới hạn tenant.

Giả sử mỗi hóa đơn chứa `tenantId`. Nếu một job xuất dữ liệu nhận danh sách ID từ client:

```text
POST /exports
{ "invoiceIds": ["I-T1-100", "I-T2-200"] }
```

Server **không** được tin rằng mọi ID client gửi đều thuộc tenant của người gọi. Với một export tenant-scoped, cần xác minh tất cả nguồn tồn tại và thuộc tenant được phép, rồi kiểm tra quyền trên từng nguồn. Tương tự, việc client khai `ownerId` hoặc `tenantId` cho file export không chứng minh quyền sở hữu.

Một metadata hữu ích của derived resource có thể gồm:

```json
{
  "id": "EXPORT-12",
  "kind": "invoice_csv_export",
  "tenantId": "T1",
  "createdBy": "usr_an",
  "sourceIds": ["I-1", "I-2"],
  "sourcePolicyVersions": {
    "I-1": 7,
    "I-2": 3
  },
  "status": "ready",
  "storageKey": "tenants/T1/exports/EXPORT-12.csv"
}
```

Các trường trên là ví dụ thiết kế, không phải định dạng bắt buộc. `storageKey` là **địa chỉ lưu trữ nội bộ**, không phải bằng chứng authorization; đường dẫn chứa `T1` cũng không tự tạo ra ranh giới bảo mật nếu backend/storage cho phép truy cập sai.

> **Nguyên tắc:** Nguồn gốc (*lineage/provenance*) của dữ liệu dẫn xuất cần đủ để hệ thống áp dụng đúng policy, điều tra sự cố, xử lý khi nguồn bị xóa hoặc thay đổi quyền và xác định phạm vi tenant.

## 6. Ví dụ TypeScript: phân quyền tải file export từ nhiều nguồn

Hàm sau minh họa **quyết định quyền tại thời điểm tải**. Nó yêu cầu principal đã được server xác thực, role/permission được xác minh trong tenant, dữ liệu nguồn lấy từ repository tin cậy. Ở chính sách minh họa này, file chứa nguyên vẹn các hóa đơn nên phải đọc được **tất cả** hóa đơn nguồn; thêm một quyền `invoice:export` cho thao tác tải.

```ts
type Principal = Readonly<{
  userId: string;
  tenantId: string; // Membership hiện hành của tenant đang xử lý
  active: boolean;
  permissions: readonly string[];
}>;

type Invoice = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "private" | "tenant";
  aclVersion: number;
}>;

type ExportArtifact = Readonly<{
  id: string;
  tenantId: string;
  status: "generating" | "ready" | "expired";
  sourceIds: readonly string[];
  sourceAclVersions: Readonly<Record<string, number>>;
}>;

type Decision =
  | { effect: "ALLOW" }
  | { effect: "DENY"; reason: string };

function canReadInvoice(subject: Principal, invoice: Invoice): boolean {
  if (!subject.permissions.includes("invoice:read")) return false;
  if (subject.tenantId !== invoice.tenantId) return false;
  return invoice.visibility === "tenant" || invoice.ownerId === subject.userId;
}

function authorizeExportDownload(
  subject: Principal | null,
  exportFile: ExportArtifact,
  sourceInvoices: readonly Invoice[],
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });

  if (!subject || !subject.active) return deny("UNAUTHENTICATED_OR_INACTIVE");
  if (subject.tenantId !== exportFile.tenantId) return deny("TENANT_MISMATCH");
  if (!subject.permissions.includes("invoice:export")) return deny("NO_EXPORT_PERMISSION");
  if (exportFile.status !== "ready") return deny("EXPORT_NOT_READY");

  // Export phải có ít nhất một nguồn và không chứa ID trùng lặp.
  const expectedIds = new Set(exportFile.sourceIds);
  if (expectedIds.size === 0 || expectedIds.size !== exportFile.sourceIds.length) {
    return deny("INVALID_SOURCE_LIST");
  }

  // Nguồn phải được server lấy đủ, không được bỏ qua nguồn đang bị cấm.
  const byId = new Map(sourceInvoices.map(invoice => [invoice.id, invoice]));
  if (byId.size !== expectedIds.size || sourceInvoices.length !== expectedIds.size) {
    return deny("SOURCE_SET_MISMATCH");
  }

  for (const id of expectedIds) {
    const invoice = byId.get(id);
    if (!invoice) return deny("SOURCE_NOT_FOUND");
    if (!canReadInvoice(subject, invoice)) return deny("SOURCE_ACCESS_DENIED");

    // Chính sách mẫu không phục vụ bản xuất khi ACL nguồn đã thay đổi.
    if (exportFile.sourceAclVersions[id] !== invoice.aclVersion) {
      return deny("EXPORT_POLICY_STALE");
    }
  }

  return { effect: "ALLOW" };
}
```

Ở ví dụ này, `invoice:export` mô tả **quyền thực hiện hành động**, `canReadInvoice` kiểm tra **quyền cấp đối tượng**, và `sourceAclVersions` là một điều kiện để phát hiện artifact không còn tương ứng với chính sách nguồn. Với ứng dụng thật, mỗi lần thay đổi quyền phải cập nhật phiên bản ACL một cách đáng tin cậy; nếu không bảo đảm điều đó, **không thể dựa vào `aclVersion` đơn lẻ**. Ngoài ACL, thay đổi nội dung, trạng thái xử lý hoặc danh sách nguồn cũng có thể khiến bản xuất cần hủy hay tạo lại.

### 6.1. Gắn quyết định với API server

Mã giả dưới đây minh họa luồng xử lý; `request.principal`, `exportRepository`, `invoiceRepository` và `objectStorage` phải được triển khai bằng các thành phần của ứng dụng thật:

```ts
app.get("/exports/:id/download", requireAuthentication, async (req, res) => {
  // Principal và tenant đến từ phiên/membership đã được server xác minh.
  const subject: Principal = req.principal;
  const exportFile = await exportRepository.findById(req.params.id);
  if (!exportFile) return res.sendStatus(404);

  const sourceInvoices = await invoiceRepository.findAllByIds(
    exportFile.sourceIds,
  );
  const decision = authorizeExportDownload(subject, exportFile, sourceInvoices);
  if (decision.effect !== "ALLOW") {
    auditAuthorizationDecision(subject, exportFile, decision);
    return res.sendStatus(403);
  }

  auditAuthorizationDecision(subject, exportFile, decision);
  return objectStorage.streamPrivateFile(exportFile.id, res);
});
```

**Lưu ý:** Đây là pseudocode cho cấu trúc API. Trong triển khai thật, `findById` và đọc nguồn nên có bộ lọc tenant ở tầng truy vấn khi phù hợp; `streamPrivateFile` phải dùng **khóa lưu trữ lấy từ metadata nội bộ đã kiểm chứng**, không dùng đường dẫn do client tự chỉ định. Phải xử lý `401` trước handler khi chưa được xác thực; `403` hoặc `404` khi không được phép tùy chính sách hạn chế tiết lộ sự tồn tại. Đối với action ghi/tạo export, kiểm tra quyền trước khi job chạy và trước khi xuất dữ liệu là cần thiết, đồng thời giải quyết thay đổi quyền giữa các bước.

### 6.2. Vì sao kiểm tra quyền lúc tạo chưa đủ?

Ví dụ: An tạo một file export vào thứ Hai khi còn là kế toán tenant `T1`. Thứ Ba, quyền truy cập hóa đơn của An bị thu hồi. Nếu URL `/exports/EXPORT-12/download` chỉ kiểm tra ai **đã tạo file**, An vẫn có thể tải dữ liệu cũ dù quyền hiện tại đã bị thu hồi.

Một chính sách bảo vệ chặt yêu cầu **tái kiểm tra quyền ở thời điểm tải** và/hoặc **vô hiệu hóa/xóa artifact** khi quyền nguồn thay đổi. Nếu sản phẩm muốn cho phép người dùng sở hữu một “snapshot” được cấp quyền độc lập với dữ liệu nguồn, phải định nghĩa rõ chính sách snapshot, thời hạn, phạm vi tenant, quyền lưu giữ và việc thu hồi; không coi đó là hành vi mặc định.

## 7. Các đường rò rỉ đặc thù của derived resource

### 7.1. URL trực tiếp, object storage và CDN

Một bản preview được lưu trong bucket private có thể được truy cập qua API kiểm soát quyền, nhưng một link public vô thời hạn hoặc cấu hình bucket sai có thể bỏ qua hoàn toàn kiểm tra đó. Với **signed URL** có thời hạn, người cầm URL thường có khả năng sử dụng nó cho đến khi hết hạn theo cơ chế storage; đó là **bearer capability** có thể bị chuyển tiếp hoặc lộ.

Biện pháp thực tế gồm: bucket private; signed URL hạn ngắn và phạm vi cụ thể; chỉ phát URL **sau khi** kiểm tra quyền; giới hạn cache phù hợp; quản lý khả năng thu hồi hoặc dùng proxy stream qua server khi yêu cầu thu hồi tức thì. Signed URL không tự phản ánh thay đổi membership/ACL sau khi được cấp, vì vậy thời hạn và kịch bản thu hồi phải được xem là quyết định bảo mật.

### 7.2. Cache và nội dung theo người dùng

Cache response đã lọc cho An có thể bị trả nhầm cho Bình nếu key chỉ chứa `/reports?month=11`. Chỉ cache theo **điều kiện đủ để xác định đầu ra và quyền**; với dữ liệu nhạy cảm nên có chính sách `Cache-Control` phù hợp, tách private/public cache và invalidate khi membership/ACL thay đổi. Cache ở client, CDN, reverse proxy và backend đều phải được xem xét.

### 7.3. Search index, snippet và số lượng kết quả

Lập chỉ mục dữ liệu private không làm chỉ mục trở thành public. Trước khi trả **title, snippet, autocomplete, highlight, facet, count** hoặc download từ search result, server phải bảo đảm chính sách của bản ghi nguồn đang được áp dụng. Nếu index phân mảnh theo tenant, vẫn cần kiểm tra object-level authorization bên trong tenant và xử lý khi quyền nguồn thay đổi trước khi index cập nhật.

### 7.4. Báo cáo tổng hợp và suy luận dữ liệu

Báo cáo “tổng giá trị hóa đơn của một khách hàng” có thể lộ giá trị hóa đơn đơn lẻ khi chỉ có một hóa đơn; hai truy vấn với bộ lọc gần giống nhau có thể suy ra giá trị của một cá nhân bằng phép trừ. Khi báo cáo được chia sẻ rộng hơn nguồn, phải có chính sách riêng cho **quyền truy vấn, mức chi tiết, nhóm tối thiểu, tốc độ truy vấn và phê duyệt dữ liệu**. Một con số tổng hợp không tự động là vô hại.

### 7.5. File cũ, bản sao và xóa nguồn

Xóa tài nguyên nguồn hoặc thu hồi quyền không luôn làm biến mất PDF, CSV, thumbnail, index, cache hay bản sao đã xuất. Hệ thống cần quyết định vòng đời: **hết hạn, xóa, tạo lại, revoke link, invalidation, retention**. Đặc biệt với xóa dữ liệu bắt buộc, danh sách derived resource theo lineage giúp tìm tất cả bản sao cần xử lý.

## 8. Quản lý chính sách và kiểm toán

Khi thiết kế derived resource, mỗi loại nên có **hợp đồng phân quyền** rõ ràng:

1. **Nguồn và dòng dữ liệu:** artifact được tạo từ đối tượng nào? Có thể chứa dữ liệu nhiều tenant không?
2. **Hành động riêng:** `create`, `view`, `download`, `share`, `delete` có dùng cùng permission không?
3. **Quy tắc truy cập:** kế thừa quyền nguồn, giao tất cả nguồn, lọc đầu ra hay chính sách công bố độc lập?
4. **Thời điểm kiểm tra:** lúc tạo job, đọc nguồn, tạo file, cấp URL, tải lại, chia sẻ, truy vấn cache và khi nguồn bị thu hồi.
5. **Nguồn dữ liệu đáng tin cậy:** membership, tenant, quyền nguồn, cấu hình public/private và metadata artifact lấy từ đâu?
6. **Vòng đời và audit:** artifact hết hạn/xóa thế nào; policy version nào dùng để ra quyết định?

Ví dụ event audit khi từ chối tải report:

```json
{
  "subjectId": "usr_an",
  "tenantId": "T1",
  "action": "invoice_export:download",
  "resourceId": "EXPORT-12",
  "resourceKind": "invoice_csv_export",
  "decision": "DENY",
  "reason": "SOURCE_ACCESS_DENIED",
  "policyVersion": "exports-v3",
  "sourceCount": 2
}
```

Audit nên ghi thông tin đủ để tra cứu sự cố nhưng không ghi raw token, signed URL còn hiệu lực, nội dung tài liệu bí mật hoặc dữ liệu cá nhân không cần thiết. Đối với các hệ thống nhạy cảm, phải giới hạn ai có quyền xem log và xử lý mối quan hệ giữa dữ liệu gốc với dẫn xuất theo quy định lưu trữ.

## 9. Kiểm thử các lỗ hổng truy cập

Bên cạnh unit test cho hàm policy, cần có integration test đi qua **API, storage và cache** để xác nhận không có đường tải dữ liệu ngoài kiểm soát.

| Trường hợp | Thao tác kiểm thử | Kỳ vọng |
| --- | --- | --- |
| Preview hợp lệ | Người có quyền đọc `DOC-42` mở preview tương ứng | `ALLOW` |
| IDOR/BOLA qua preview | Đổi `previewId` sang tài liệu riêng tư của người khác | **DENY**; không trả nội dung |
| Export đủ quyền | Có `invoice:export` và được đọc mọi nguồn cùng tenant | `ALLOW` |
| Thiếu một quyền nguồn | Có quyền bốn trong năm hóa đơn trong CSV | **DENY** nếu file chứa cả năm |
| Thiếu quyền export | Đọc được mọi nguồn nhưng không có `invoice:export` | **DENY** |
| Nguồn khác tenant | Gửi kèm ID hóa đơn của tenant khác trong lệnh export | **DENY**; không đọc dữ liệu chéo tenant |
| Thay metadata từ client | Body giả `tenantId`, `createdBy`, `sourceIds`, `visibility` | Không vượt qua policy server |
| Nguồn biến mất | Một nguồn đã bị xóa nhưng export cũ còn file | **DENY** hoặc xử lý theo chính sách snapshot riêng đã duyệt |
| ACL nguồn thay đổi | Role bị thu hồi hoặc `aclVersion` không khớp | Không phục vụ export theo chính sách kế thừa |
| Signed URL cũ | Dùng link đã hết hạn hoặc bị thu hồi theo cơ chế hỗ trợ | Không tải được khi điều kiện revoke/expiry đã có hiệu lực |
| Cache chéo user | An và Bình truy vấn cùng URL nhưng có quyền khác nhau | Không trả kết quả của An cho Bình |
| Search leakage | Người dùng tìm bản ghi private của người khác | Không lộ title, snippet, count hoặc facet trái phép |
| Trạng thái chưa sẵn sàng | Tải export đang tạo hoặc đã hết hạn | Không phục vụ nội dung |
| Aggregate có nguy cơ suy luận | Truy vấn nhóm rất nhỏ hoặc phép trừ giữa hai bộ lọc | Giới hạn hoặc từ chối theo chính sách công bố |
| Thu hồi quyền giữa tạo và tải | Tạo khi còn quyền, tải sau khi bị thu hồi | Tái kiểm tra; không được tải theo chính sách kế thừa |

Đặc biệt, nên kiểm tra **mỗi đường truy cập tới cùng artifact**: endpoint download, đường dẫn CDN, signed URL, link chia sẻ, file đính kèm gửi từ job, API tìm kiếm và cache. Một endpoint đã kiểm tra quyền đúng **không chứng minh** mọi đường khác cũng an toàn.

### Bài tập tình huống

Tenant `T1` có ba hóa đơn `I-10`, `I-11`, `I-12`. An có permission `invoice:read` và `invoice:export`, đọc được `I-10` và `I-11` nhưng không được đọc `I-12`. Một job tạo file `EXPORT-A` chứa **đủ cả ba hóa đơn**. Cùng lúc, trang tìm kiếm tạo danh sách riêng cho An chỉ hiển thị `I-10` và `I-11`.

**Câu hỏi:** An có được tải `EXPORT-A` không? Có được xem danh sách tìm kiếm không? Nếu `I-12` được chia sẻ cho An một ngày sau, server cần quan tâm điều gì trước khi cho tải export?

**Đáp án:** Theo chính sách *giao tất cả nguồn* trong bài, An **không được tải `EXPORT-A`** khi thiếu quyền đọc `I-12`. An **được xem** danh sách đã lọc chỉ chứa hai hóa đơn mình được đọc, miễn metadata như count và snippet không lộ hóa đơn bị cấm. Khi An được cấp quyền với `I-12`, server vẫn phải xác minh membership/tenant và quyền **hiện hành** đối với cả ba nguồn, trạng thái/phiên bản của artifact và permission export. Nếu artifact đã cũ hoặc chứa nội dung không còn hợp lệ, phải tạo lại theo chính sách.

## 10. Ghi nhớ

- **Derived resource** là tài nguyên được tạo từ một hoặc nhiều nguồn: preview, export, báo cáo, search index, thumbnail, cache hoặc dữ liệu tính toán.
- **Chính sách nguồn không tự được áp dụng** cho file, URL, cache và endpoint mới. Mọi đường đọc hoặc tải đều cần điểm thực thi authorization phù hợp ở server hoặc lớp lưu trữ tin cậy.
- Với output chứa đầy đủ nhiều nguồn, quy tắc thông thường là phải có quyền đọc **tất cả nguồn**. Với danh sách theo người xem, chỉ trả **các phần được phép**. Công bố rộng hơn nguồn cần **chính sách công bố độc lập**.
- Luôn kiểm tra **role/permission, object-level access, tenant, ngữ cảnh và vòng đời**; không tin `sourceIds`, owner hoặc tenant do client tự khai.
- Kiểm tra **tại thời điểm tạo và sử dụng**, đặc biệt sau khi quyền bị thu hồi, dữ liệu nguồn đổi hoặc artifact/cache/signed URL hết hạn.
- Lưu **lineage, phiên bản chính sách và audit** để điều tra sự cố, vô hiệu hóa artifact cũ và kiểm thử IDOR/BOLA, rò rỉ metadata, cache chéo user và truy cập chéo tenant.
