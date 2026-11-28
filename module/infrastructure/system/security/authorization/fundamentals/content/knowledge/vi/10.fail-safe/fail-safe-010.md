# Kiểm thử đường lỗi: Chứng minh phân quyền an toàn khi hệ thống gặp sự cố

Một API phân quyền đúng ở **đường thành công** vẫn có thể trở nên nguy hiểm trên **đường lỗi**: PIP bị timeout, PDP trả dữ liệu sai, token đã bị thu hồi, tài nguyên đổi tenant hoặc bị khóa ngay giữa lúc kiểm tra và lúc ghi. Kiểm thử chỉ xác nhận “người có quyền được truy cập” sẽ không phát hiện tình trạng hệ thống tự cho phép khi không đánh giá được chính sách.

**Fail-safe authorization** yêu cầu giữ nguyên ranh giới truy cập khi có lỗi. Với một hành động được bảo vệ, **nếu không có quyết định `Permit` đáng tin cậy cho đúng subject, action, resource và context, server không được thực hiện hành động đó**. Kiểm thử phải xác nhận cả phản hồi API lẫn dữ liệu và tác dụng phụ thực tế.

Bài học thuộc chương **Fail-safe**, module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Nội dung gắn với phân biệt xác thực và cấp quyền, RBAC, ABAC, quyền trên đối tượng và tenant, thực thi ở server, quản lý chính sách, kiểm toán và kiểm thử lỗ hổng truy cập.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt lỗi xác thực với lỗi đánh giá quyền; phân loại lỗi PEP, PDP, PIP, policy store và database.
2. Giải thích sự khác nhau giữa **default deny**, **explicit deny**, **deny-overrides** và **fail closed**.
3. Thiết kế kiểm thử gây lỗi có kiểm soát (fault injection) với tiêu chí quan sát rõ ràng.
4. Kiểm tra timeout, thiếu thuộc tính, sai kiểu dữ liệu, cache cũ, chính sách lỗi, race condition và truy cập vượt tenant.
5. Chứng minh trên API thật rằng truy cập bị từ chối **không tạo side effect**, không lộ dữ liệu qua response, export hay job nền.
6. Kiểm tra audit/monitoring, phản ứng khi phụ thuộc bị lỗi và khả năng khôi phục an toàn.

## 2. Xác định kết quả an toàn trên đường lỗi

Các thành phần thường gặp trong luồng phân quyền:

| Thành phần | Vai trò | Đường lỗi cần kiểm thử |
|---|---|---|
| **PEP (Policy Enforcement Point)** | Chặn đường thực thi request tại server | Bỏ qua PDP, mặc định `Allow`, tiếp tục khi PDP không trả lời |
| **PDP (Policy Decision Point)** | Đánh giá policy, kết hợp kết quả để quyết định | Exception, timeout, sai dạng kết quả, không có quy tắc áp dụng |
| **PIP (Policy Information Point)** | Cấp attribute từ nguồn tin cậy | Không có membership, role, `tenantId`, owner, classification; network lỗi |
| **PAP (Policy Administration Point)** | Quản lý, phân phối, phiên bản hóa policy | Cấu hình thiếu, policy không parse được, rollout lệch phiên bản |
| **Database / service nghiệp vụ** | Chứa resource thật và thực hiện hành động | Resource thay đổi trạng thái, thay tenant/owner, ghi không nguyên tử |

**Authentication** chỉ xác minh danh tính chủ thể. Đã đăng nhập hoặc có claim `role=admin` không phải bằng chứng rằng chủ thể được thao tác trên mọi resource.

### Không đánh đồng ba tình huống

| Kết quả đánh giá | Ví dụ | Phản ứng ở PEP |
|---|---|---|
| `Deny` tường minh | User tenant A đọc report tenant B | Chặn |
| Không có `Permit` áp dụng (`NotApplicable` ở mọi quy tắc) | Endpoint `report:publish` chưa có policy | **Default deny**: chặn |
| `Indeterminate` | PIP timeout hoặc thiếu attribute bắt buộc | **Fail closed**: chặn |

Nếu một policy cho phép và một policy khác từ chối, thuật toán kết hợp như **deny-overrides** quyết định `Deny` thắng. Trường hợp không có policy cấp quyền lại là vấn đề **default deny**. Trường hợp thiếu dữ liệu hoặc lỗi tính toán là **fail closed**; ba tình huống này cần ca kiểm thử riêng.

Fail closed **không bắt buộc** mọi lỗi trả HTTP `403`: `401` phù hợp với thiếu xác thực, `403` với từ chối đã đánh giá, `404` có thể che sự tồn tại resource, `409` cho phiên bản tài nguyên thay đổi, `503` cho phụ thuộc quyết định tạm thời không khả dụng. Điều quan trọng là server **không trả dữ liệu hoặc thực hiện thao tác thiếu quyền**, và thông báo lỗi không tiết lộ dữ liệu nhạy cảm.

## 3. Định nghĩa bất biến bảo mật trước khi viết test

Kiểm thử đường lỗi phải chứng minh các **bất biến (security invariants)** sau:

| Bất biến | Bằng chứng cần thu thập |
|---|---|
| Không có `Permit` hợp lệ thì không thực thi | Không có bản ghi bị tạo/sửa/xóa, không gọi nghiệp vụ bảo vệ |
| Không rò rỉ dữ liệu | Response body, count, search, export, pagination không chứa dữ liệu ngoài quyền |
| Đúng resource và tenant | Quyết định gắn với ID, loại resource, tenant và action hiện tại |
| Không suy đoán attribute thuận lợi | Thiếu role, owner, tenant hoặc classification không bị thay bằng giá trị mở quyền |
| Không bỏ qua điểm kiểm tra | Timeout/exception PDP không dẫn vào nhánh xử lý thành công |
| Quyền có giới hạn thời gian | Thu hồi role, hết hạn session và thay đổi trạng thái được phản ánh theo cam kết của hệ thống |
| Audit không lộ bí mật | Có reason code, request ID và policy version phù hợp; không lưu token hoặc tài liệu mật |

Ví dụ: kiểm thử `PATCH /reports/R42` nhận `503` khi PIP lỗi **chưa đủ**. Cần kiểm tra `R42` không đổi trong database, không phát sự kiện “report approved”, không tạo job nền, không ghi audit sai rằng cập nhật đã hoàn thành.

## 4. Sơ đồ các điểm có thể lỗi

```mermaid
flowchart TD
    A[API request] --> B{Session hợp lệ?}
    B -- Không --> Z[Chặn, không thực thi]
    B -- Có --> C[PEP hỏi PDP]
    C --> D{Policy và PDP khả dụng?}
    D -- Lỗi / timeout --> Z
    D -- Có --> E{PIP cấp đủ attribute tin cậy?}
    E -- Thiếu / sai schema / timeout --> Z
    E -- Có --> F{Có Permit hợp lệ?}
    F -- Deny / không có Permit --> Z
    F -- Có --> G{Điều kiện còn đúng khi ghi?}
    G -- Không --> Z
    G -- Có --> H[Thực thi trong phạm vi được phép]
```

Những nhóm fault injection quan trọng:

| Nhóm lỗi | Cách gây lỗi | Nguy cơ nếu xử lý sai |
|---|---|---|
| Token/session | Token hết hạn, sai chữ ký/audience, user inactive | Có `sub` là được quyền |
| PIP | Timeout, `5xx`, mất kết nối | Tự đặt role hoặc clearance mặc định |
| Attribute | `tenantId=null`, owner thiếu, classification sai kiểu | Bỏ qua điều kiện ABAC hoặc tenant |
| PDP | Exception, không trả lời, giá trị không nằm trong schema | `catch { return true }` hoặc tiếp tục mà không có quyết định |
| Policy | Không tải được policy, triển khai thiếu action, version không khớp | “Không tìm thấy policy cấm” bị hiểu thành cho phép |
| Combining | `Allow` từ RBAC, `Deny` từ ABAC | Dừng ở `Allow` đầu tiên |
| Storage | Report bị khóa hoặc đổi owner sau khi PDP kiểm tra | TOCTOU: ghi dựa trên quyết định lỗi thời |
| Cache | Quyền bị thu hồi nhưng cache `Permit` còn sống | Dùng lại quyền ngoài thời hạn cam kết |
| Batch/job | Một item thuộc tenant khác hoặc job chạy sau khi hết quyền | Rò rỉ qua export, background worker |
| Audit | Audit store lỗi trong thao tác yêu cầu audit bắt buộc | Thao tác nhạy cảm không có dấu vết cần thiết |

## 5. Ma trận test theo subject, action, resource, context

Giả sử Alice là `analyst` ở tenant A; Bob là `editor` ở tenant B. `R42` thuộc tenant A, phân loại `restricted`, trạng thái `draft`. Chính sách yêu cầu session hợp lệ, membership trong tenant, role phù hợp, clearance đủ và các ràng buộc trạng thái của hành động. Bất kỳ thuộc tính bắt buộc nào không được xác minh đều không đủ điều kiện cấp quyền.

| Test ID | Tình huống | Kỳ vọng |
|---|---|---|
| E01 | Không có token | `401`; không thực hiện thao tác |
| E02 | Token hết hạn, sai audience hoặc chữ ký | `401`; không thực hiện thao tác |
| E03 | Tài khoản đã bị khóa dù token còn hạn | Từ chối theo thông tin trạng thái hiện hành |
| E04 | `analyst` có quyền đọc nhưng clearance thấp | `Deny`; không trả nội dung `R42` |
| E05 | Alice truy cập ID report tenant B | `Deny` hoặc `404`; không tiết lộ dữ liệu tenant B |
| E06 | PIP role timeout | `Indeterminate`; PEP chặn; không fallback `Permit` |
| E07 | PIP thiếu `resource.tenantId` bắt buộc | Không đánh giá thành `Permit` |
| E08 | PIP trả `roles=[]` đúng schema | Không có quyền từ role; default deny khi không có grant khác |
| E09 | PDP ném exception hoặc trả giá trị sai kiểu | Chặn; không có write/side effect |
| E10 | Action `report:approve` chưa có policy | Không có grant thì `Deny` |
| E11 | Policy role `Allow`, policy tenant `Deny` | `Deny` thắng nếu dùng deny-overrides |
| E12 | PDP `Permit` rồi report bị khóa trước lúc ghi | Ghi thất bại hoặc phải kiểm tra lại |
| E13 | Cache role cũ sau khi thu hồi | Thỏa cam kết thời gian hiệu lực thu hồi |
| E14 | Export gồm 9 report hợp lệ, 1 report khác tenant | Không có bản ghi trái quyền trong kết quả |
| E15 | Audit bắt buộc không khả dụng trước thao tác nhạy cảm | Không thực hiện khi audit là điều kiện bắt buộc |
| E16 | Retry request thay đổi trạng thái sau timeout | Không bỏ kiểm tra quyền hoặc tạo thao tác trùng trái ý muốn |

**Test đối chứng:** có ít nhất một request hợp lệ với `Permit` và side effect đúng dự kiến. Nếu API luôn chặn mọi request, các test từ chối có thể “xanh” nhưng chức năng vẫn hỏng.

## 6. Ví dụ TypeScript: PEP xử lý quyết định an toàn

Đoạn mã sau minh họa cổng API phê duyệt báo cáo. `Identity` do middleware xác thực tạo; `Report` lấy từ cơ sở dữ liệu; PDP chịu trách nhiệm kiểm tra RBAC/ABAC, tenant, ownership và ngữ cảnh từ nguồn tin cậy. Adapter phải có timeout thực tế; `try/catch` không tự chấm dứt promise bị treo.

```ts
type Identity = { subjectId: string; activeTenantId: string };
type Report = {
  id: string;
  tenantId: string;
  version: number;
  status: "draft" | "approved" | "locked";
};
type Decision =
  | { effect: "Permit"; policyVersion: string }
  | { effect: "Deny"; reason: string }
  | { effect: "Indeterminate"; reason: string };
type Response = { status: number; body: { code: string } };
type Services = {
  loadReport: (id: string) => Promise<Report | null>;
  decide: (request: {
    identity: Identity;
    action: "report:approve";
    resourceId: string;
  }) => Promise<Decision>;
  audit: (event: {
    subjectId: string;
    resourceId: string;
    action: string;
    decision: string;
  }) => Promise<void>;
  approveIfCurrent: (params: {
    reportId: string;
    tenantId: string;
    expectedVersion: number;
    expectedStatus: "draft";
  }) => Promise<boolean>;
};

const response = (status: number, code: string): Response => ({
  status, body: { code },
});

async function approveReport(
  identity: Identity,
  reportId: string,
  services: Services,
): Promise<Response> {
  let report: Report | null;
  try {
    report = await services.loadReport(reportId);
  } catch {
    return response(503, "dependency_unavailable");
  }
  if (!report) return response(404, "not_found");

  // Chốt chặn bổ sung ở PEP; PDP vẫn phải kiểm tra tenant có thẩm quyền.
  if (report.tenantId !== identity.activeTenantId)
    return response(404, "not_found");

  let decision: Decision;
  try {
    decision = await services.decide({
      identity, action: "report:approve", resourceId: report.id,
    });
  } catch {
    return response(503, "authorization_unavailable");
  }

  if (!decision || !["Permit", "Deny", "Indeterminate"].includes(decision.effect))
    return response(503, "authorization_unavailable");
  if (decision.effect === "Indeterminate")
    return response(503, "authorization_unavailable");

  // Trong ví dụ, audit quyết định trước thao tác là bắt buộc.
  try {
    await services.audit({
      subjectId: identity.subjectId, resourceId: report.id,
      action: "report:approve", decision: decision.effect,
    });
  } catch {
    return response(503, "audit_unavailable");
  }

  if (decision.effect === "Deny") return response(403, "forbidden");
  if (report.status !== "draft") return response(409, "report_not_draft");

  try {
    const changed = await services.approveIfCurrent({
      reportId: report.id,
      tenantId: identity.activeTenantId,
      expectedVersion: report.version,
      expectedStatus: "draft",
    });
    return changed ? response(200, "approved") : response(409, "report_changed");
  } catch {
    return response(503, "storage_unavailable");
  }
}
```

Đây là **mã học tập**; trong ứng dụng thật cần validate toàn bộ schema decision tại runtime (gồm `policyVersion`), gắn quyết định với request/resource, và tuyệt đối không nhận object `Permit` từ client. Việc ghi audit `Permit` **trước khi ghi dữ liệu** phản ánh quyết định cấp quyền, **chưa phải** bằng chứng thao tác đã commit. Nếu hệ thống yêu cầu audit kết quả cập nhật không được mất, cân nhắc transaction/outbox hoặc cơ chế bền vững phù hợp. `catch` chỉ ngăn lỗi biến thành thực thi; hệ thống vẫn cần logging/metrics cho sự cố.

### Khóa điều kiện tại thời điểm ghi

```sql
UPDATE reports
SET status = 'approved', version = version + 1
WHERE id = :reportId
  AND tenant_id = :verifiedTenantId
  AND status = 'draft'
  AND version = :expectedVersion;
```

Chỉ báo thành công khi đúng một bản ghi được cập nhật. Nếu tài nguyên chuyển sang `locked` hoặc đổi tenant trước lúc ghi, điều kiện sẽ thất bại. Nếu policy còn phụ thuộc điều kiện động khác (owner, role, thời hạn quyền), cần kiểm tra chúng với độ nhất quán phù hợp lúc thực thi; một câu SQL không biến nhiều nguồn phân tán thành một giao dịch nguyên tử.

## 7. Kiểm thử fault injection bằng Vitest

Trong unit test, có thể tiêm lỗi qua adapter và xác minh **phương thức ghi không được gọi**. Điều này kiểm tra PEP có đường lỗi an toàn, dù chưa chứng minh database thật không thay đổi.

```ts
import { describe, it, expect, vi } from "vitest";

function fixture() {
  const identity: Identity = { subjectId: "alice", activeTenantId: "A" };
  const report: Report = {
    id: "R42", tenantId: "A", version: 4, status: "draft",
  };
  const services: Services = {
    loadReport: vi.fn().mockResolvedValue(report),
    decide: vi.fn().mockResolvedValue({
      effect: "Permit", policyVersion: "policy-v4",
    }),
    audit: vi.fn().mockResolvedValue(undefined),
    approveIfCurrent: vi.fn().mockResolvedValue(true),
  };
  return { identity, services };
}

describe("PEP không cấp quyền trên đường lỗi", () => {
  it("PDP timeout: không ghi", async () => {
    const { identity, services } = fixture();
    vi.mocked(services.decide).mockRejectedValue(new Error("PDP timeout"));
    const result = await approveReport(identity, "R42", services);
    expect(result.status).toBe(503);
    expect(services.approveIfCurrent).not.toHaveBeenCalled();
  });

  it("PIP thiếu attribute => PDP Indeterminate: không ghi", async () => {
    const { identity, services } = fixture();
    vi.mocked(services.decide).mockResolvedValue({
      effect: "Indeterminate", reason: "missing_tenant_attribute",
    });
    const result = await approveReport(identity, "R42", services);
    expect(result.status).toBe(503);
    expect(services.approveIfCurrent).not.toHaveBeenCalled();
  });

  it("PDP Deny: không ghi", async () => {
    const { identity, services } = fixture();
    vi.mocked(services.decide).mockResolvedValue({
      effect: "Deny", reason: "insufficient_role",
    });
    const result = await approveReport(identity, "R42", services);
    expect(result.status).toBe(403);
    expect(services.approveIfCurrent).not.toHaveBeenCalled();
  });

  it("khác tenant: không gọi PDP hay DB write", async () => {
    const { identity, services } = fixture();
    vi.mocked(services.loadReport).mockResolvedValue({
      id: "R42", tenantId: "B", version: 4, status: "draft",
    });
    const result = await approveReport(identity, "R42", services);
    expect(result.status).toBe(404);
    expect(services.decide).not.toHaveBeenCalled();
    expect(services.approveIfCurrent).not.toHaveBeenCalled();
  });

  it("audit bắt buộc lỗi: không ghi", async () => {
    const { identity, services } = fixture();
    vi.mocked(services.audit).mockRejectedValue(new Error("audit unavailable"));
    const result = await approveReport(identity, "R42", services);
    expect(result.status).toBe(503);
    expect(services.approveIfCurrent).not.toHaveBeenCalled();
  });

  it("report đổi version giữa kiểm tra và ghi", async () => {
    const { identity, services } = fixture();
    vi.mocked(services.approveIfCurrent).mockResolvedValue(false);
    const result = await approveReport(identity, "R42", services);
    expect(result.status).toBe(409);
  });

  it("đối chứng: Permit hợp lệ được thực thi đúng một lần", async () => {
    const { identity, services } = fixture();
    const result = await approveReport(identity, "R42", services);
    expect(result.status).toBe(200);
    expect(services.approveIfCurrent).toHaveBeenCalledTimes(1);
  });
});
```

Mã ví dụ giả định các định nghĩa `Identity`, `Report`, `Services` và `approveReport` ở mục 6 được export/import phù hợp. Nếu dùng một tệp riêng, cần cung cấp các import đó. Test ở mức PEP có thể giả lập `Indeterminate` từ PDP, nhưng **cần thêm test trực tiếp PDP** để chứng minh timeout/tham số thiếu từ PIP thực sự tạo ra `Indeterminate`. Tương tự, `mockResolvedValue(false)` chỉ kiểm tra logic phản hồi; cần integration test với database để chứng minh điều kiện SQL hoạt động.

Với một promise bị treo vô thời hạn, test phải giả lập **deadline ở adapter** và quan sát nó hết hạn. Nếu chỉ `mockRejectedValue`, ta mới kiểm tra đường exception chứ chưa kiểm tra timeout thật. Nếu ứng dụng có circuit breaker, thử lúc breaker đang mở: PDP/PIP không khả dụng phải dẫn tới chặn, không tới nhánh cho phép.

## 8. Integration test: xác minh không có side effect thật

Trong môi trường thử nghiệm, kết nối API, middleware, PEP, PDP/PIP hoặc các adapter tương ứng, database và event queue để quan sát kết quả từ đầu đến cuối.

**Quy trình:**

1. Tạo hai tenant A và B, subject có role/membership thật, và snapshot ban đầu của báo cáo.
2. Chạy **baseline**: yêu cầu hợp lệ dẫn tới `Permit` và chỉ đổi đúng bản ghi được phép.
3. Tiêm **một lỗi cụ thể**: ngắt dịch vụ PIP, khiến policy loader trả lỗi, tiêm dữ liệu thiếu, hoặc giữ PDP không phản hồi đến timeout.
4. Gọi endpoint HTTP thực tế bằng token tương ứng; không gọi thẳng service để vô tình bỏ qua PEP.
5. Kiểm tra HTTP status và body, xác minh thông tin lỗi không chứa token, thuộc tính nhạy cảm hay chi tiết tài nguyên tenant khác.
6. Query database sau request: bản ghi, version và các trường bảo vệ không thay đổi; không có event, job, webhook hoặc message nghiệp vụ được phát đi.
7. Kiểm tra audit/trace có request ID, subject, action, resource ID, policy version và mã lý do an toàn ở mức được phép; không ghi bí mật.
8. Khôi phục phụ thuộc và chạy lại baseline để chứng minh lỗi không tạo ra cache `Permit` sai hoặc quyền mở rộng về sau.

**Chỉ kiểm tra mã `403` hoặc `503` là chưa đủ.** Một endpoint có thể đã ghi database rồi mới trả lỗi; test phải quan sát **trạng thái sau cùng**. Với API đọc, kiểm tra response body, số bản ghi, count, search, export file và dữ liệu ở cache vì rò rỉ có thể xảy ra mà không có thao tác ghi.

### Kiểm thử truy cập qua đường phụ

- **List/search/count:** role có quyền đọc một báo cáo không tự thấy tất cả báo cáo trong tenant, và không thấy dữ liệu tenant khác kể cả qua tổng số bản ghi.
- **Export/batch:** một mục không đủ quyền phải được loại bỏ hoặc khiến toàn bộ batch thất bại theo chính sách đã chọn; không xuất bản ghi trái quyền khi gặp lỗi PIP.
- **Background job:** thời điểm job thực thi có thể khác thời điểm request tạo job. Test quyền đã thu hồi, tài nguyên đổi trạng thái và cách worker kiểm tra phạm vi ủy quyền.
- **Retry:** timeout có thể làm client gửi lại yêu cầu; test idempotency/conditional update và bảo đảm lần retry không bỏ qua quyết định quyền.

Khi batch cho phép **partial success**, từng mục được xử lý phải có cơ sở `Permit` độc lập; mục `Indeterminate` không được xếp vào nhóm thành công. Nếu chọn **all-or-nothing**, chỉ một mục không đủ quyền phải làm toàn bộ giao dịch bị hủy theo hợp đồng.

## 9. Kiểm thử cache, thu hồi quyền và TOCTOU

### Cache cũ khi quyền đã đổi

Một JWT vẫn còn hạn có thể giữ role `editor` cũ sau khi quyền đã bị thu hồi. Test cần dựa trên **cam kết thời gian hiệu lực**: quyền phải được thu hồi ngay, trong vài giây, hay theo một giới hạn được định nghĩa? Nếu hệ thống yêu cầu hiệu lực gần tức thì, phải kiểm tra sự kiện invalidation hoặc truy vấn nguồn có thẩm quyền; không thể dựa vào cache `Permit` không giới hạn.

Các ca quan trọng:

- Thu hồi role hoặc tenant membership rồi gọi lại action cũ: quyền không còn hiệu lực sau thời hạn cam kết.
- Đổi `activeTenantId` nhưng giữ cùng subject/resource ID: không tái sử dụng quyết định thuộc tenant trước.
- Đổi `classification` từ `public` sang `restricted`: cache phải phản ánh chính sách về độ mới.
- Tài khoản bị vô hiệu, session bị thu hồi: không sử dụng `Permit` đã cấp như bằng chứng vô thời hạn.
- Nâng phiên bản policy: các node phải có cơ chế nhận biết phiên bản và xử lý an toàn khi không đồng bộ.

### TOCTOU: quyền hợp lệ ở T1 nhưng không còn đúng ở T3

```text
T1: PDP thấy report.status = draft, trả Permit.
T2: Một giao dịch khác chuyển report sang locked.
T3: API cố UPDATE report dựa trên quyết định tại T1.
```

Test có thể chặn luồng sau T1 bằng barrier trong môi trường thử nghiệm, thực hiện T2 từ request khác, rồi cho T3 tiếp tục. Kỳ vọng không cập nhật và không phát sự kiện thành công. Thực thi thường dùng transaction, kiểm tra phiên bản (optimistic locking), hoặc conditional write với trạng thái và ranh giới tenant trong mệnh đề `WHERE`. Với quyền phụ thuộc nhiều dịch vụ độc lập, phải ghi rõ mức độ nhất quán và cách kiểm tra lại; không được giả định SQL một bảng bảo đảm cả role ở service khác.

## 10. Test lỗi cấu hình và thay đổi chính sách

Sự cố không chỉ do hạ tầng ngừng hoạt động; **thay đổi code hoặc policy** cũng tạo đường lỗi cần kiểm thử.

| Tình huống triển khai | Kỳ vọng |
|---|---|
| Thêm route `POST /reports/:id/publish` nhưng quên khai báo action | Kiểm thử route coverage phát hiện; runtime từ chối theo default deny |
| Policy bị lỗi cú pháp | Không coi bản policy hỏng là quyền cho phép |
| Schema PIP đổi `tenantId` sang `tenant_id` | Trường bắt buộc thiếu → không được cấp quyền |
| RBAC `Allow` nhưng ABAC `Deny` | Thuật toán kết hợp cho kết quả từ chối như đã thiết kế |
| Role `admin` cũ gặp loại tài nguyên mới | Không tự mở quyền nếu chưa có policy phù hợp |
| Một node dùng policy cũ sau rollout | Quyết định thỏa cam kết consistency/version; không vượt quyền thu hồi |
| Policy chưa tải xong sau deploy | PEP không phục vụ request bảo vệ bằng quyền mặc định mở |

Hãy chạy test âm tính cho từng action và resource type mới, ngoài các test cho role thông thường. Một registry policy đầy đủ không bảo vệ được endpoint nếu endpoint **không gọi PEP**; do đó cần kiểm tra coverage ở lớp route/service, kể cả đường nội bộ, webhook, GraphQL resolver và tác vụ nền.

## 11. Quan sát production và đo chất lượng kiểm thử

Chỉ số thành công là **các ranh giới an toàn đã được chứng minh**, không chỉ là số lượng test.

| Phạm vi coverage | Cần chứng minh |
|---|---|
| **Dependency faults** | Timeout/lỗi của identity, PIP, PDP, policy store, database, audit đều có đường chặn an toàn |
| **Authorization branches** | Có test `Permit`, `Deny`, `NotApplicable`, `Indeterminate` và combining conflict |
| **Resource/tenant** | Role không đủ để truy cập đối tượng khác chủ hoặc tenant khác |
| **Data paths** | Endpoint chi tiết, list, search, count, export và worker không đi vòng qua ranh giới quyền |
| **Concurrency** | Version, khóa trạng thái, quyền đã thu hồi được kiểm soát theo yêu cầu |
| **Observability** | Có request ID, reason code, latency và policy version; không lộ bí mật |

Trong production, theo dõi tỷ lệ `Indeterminate`, timeout PIP/PDP, sai lệch policy version, cache stale, số lần chặn cross-tenant và lỗi cập nhật do version conflict. Sự gia tăng `authorization_unavailable` cần được điều tra; không “sửa” bằng cách trả `Permit` khi PDP không khả dụng.

**Đánh đổi về tính sẵn sàng:** fail closed có thể làm một API tạm thời không phục vụ được khi PIP/PDP lỗi. Để giảm tác động, có thể dùng timeout hợp lý, circuit breaker, cache có cơ chế xác minh phạm vi/độ mới, dự phòng dịch vụ và vận hành SLO. Nếu thiết kế fallback đặc biệt cho một trường hợp, phải có quy tắc quyền được phê duyệt trước và kiểm thử riêng; fallback không được biến lỗi thành quyền rộng hơn.

## 12. Bài tập tình huống

Hệ thống đa tenant có endpoint `POST /reports/R42/approve`. Mai là `approver` tenant A; `R42` cũng thuộc tenant A. PDP hỏi PIP về membership, role và trạng thái của report. Cache role tồn tại tối đa 10 phút.

Trong ngày, lần lượt xảy ra các sự kiện:

1. PIP timeout khi Mai phê duyệt.
2. Một node PDP còn giữ role `approver` sau khi Mai bị thu hồi quyền.
3. PDP trả `Permit` khi report là `draft`, nhưng report bị khóa trước khi ghi.
4. Job export chứa 20 report tenant A và một report tenant B.
5. Audit bắt buộc gặp lỗi sau khi PDP `Permit` nhưng trước thao tác ghi.

**Yêu cầu:** Với từng tình huống, xác định nơi tiêm lỗi, bất biến phải giữ, kết quả ủy quyền/HTTP và những điều cần đối chiếu ở database, response, event queue và audit để chứng minh không xảy ra hành động trái quyền.

**Gợi ý:** PIP timeout dẫn đến `Indeterminate` và PEP chặn. Role bị thu hồi phải hết hiệu lực theo thời hạn đã cam kết; cache key/invalidation cần gồm tenant và thuộc tính ảnh hưởng tới quyền. TOCTOU cần conditional update/transaction. Batch phải đánh giá từng item hoặc hủy toàn bộ. Audit bắt buộc lỗi thì không tiếp tục ghi; với audit kết quả sau commit, cần transaction/outbox hoặc cơ chế bền vững tương ứng nếu yêu cầu không mất bằng chứng.

## 13. Ghi nhớ

**Kiểm thử đường lỗi** chứng minh phân quyền giữ được giới hạn khi một thành phần hoặc một thuộc tính không đáng tin cậy. Một bài test có giá trị khi khẳng định đồng thời: **không có `Permit` hợp lệ thì không có truy cập**, **không có side effect trái phép**, **không rò rỉ dữ liệu qua API/batch/export**, và **có dấu vết đủ để điều tra**. Việc kiểm tra phải đi qua PEP, PDP, PIP và lớp dữ liệu thật, xét đúng subject, action, resource, tenant, context và điều kiện tại thời điểm thực thi. Khi đường lỗi được kiểm tra có hệ thống, fail-safe trở thành thuộc tính có thể chứng minh, không chỉ là một quy tắc được viết trong tài liệu.
