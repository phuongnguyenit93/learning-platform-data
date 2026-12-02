# Decision obligations: nghĩa vụ bắt buộc đi kèm quyết định phân quyền

Một nhân viên được phép xem báo cáo nhân sự, nhưng chỉ được xem **tên và phòng ban**, không được xem **mức lương**. Hệ thống kiểm tra và trả kết quả `ALLOW` cho action `report.read`. Nếu API gửi nguyên bản JSON, dữ liệu lương vẫn bị lộ mặc dù quyết định phân quyền đã đúng về mặt “được xem báo cáo”.

Vấn đề này được giải quyết bằng **decision obligations**: cùng với quyết định cho phép hoặc từ chối, chính sách có thể yêu cầu thành phần thực thi hoàn thành **những nghĩa vụ bắt buộc**. Trong ví dụ trên, kết quả có thể là `PERMIT` **kèm nghĩa vụ loại bỏ trường lương trước khi trả dữ liệu** và **ghi sự kiện truy cập**. Nếu không thể thực hiện nghĩa vụ bắt buộc, hệ thống không được tiếp tục thao tác như thể đã được cấp phép đầy đủ.

Bài học thuộc mô hình authorization: **authentication** xác minh người gọi là ai; **policy decision** xét subject, action, resource và context để xác định quyền; **policy enforcement** thi hành kết quả cùng nghĩa vụ. Đăng nhập hợp lệ hoặc nhận một kết quả `PERMIT` chưa đủ nếu quy trình yêu cầu nghĩa vụ mà server chưa đáp ứng.

## 1. Decision obligation là gì?

Mô hình quyết định cơ bản:

```text
authorize(subject, action, resource, context) -> ALLOW | DENY
```

Khi có obligations, kết quả mang thêm dữ liệu điều khiển:

```text
evaluatePolicy(subject, action, resource, context) ->
  {
    effect: PERMIT | DENY | INDETERMINATE,
    obligations: [...],
    policyVersion: "...",
    reasonCode: "..."
  }
```

- **Effect**: hiệu lực của quyết định. `PERMIT` tương đương “có thể cho phép nếu toàn bộ điều kiện thực thi được đáp ứng”; `DENY` là từ chối. Trong một số policy engine, kết quả nội bộ còn có `NotApplicable` và `Indeterminate`.
- **Obligation**: chỉ thị **bắt buộc thực hiện** gắn với hiệu lực quyết định phù hợp. Nếu nghĩa vụ an toàn không thể hoàn thành, điểm thực thi không được cho yêu cầu tiếp tục.
- **Policy Decision Point (PDP)**: thành phần đánh giá chính sách và trả quyết định, kèm nghĩa vụ.
- **Policy Enforcement Point (PEP)**: thành phần tại API/server/gateway/worker nhận và **thực hiện** nghĩa vụ, quyết định có tiếp tục hành động hay không.

Obligation không phải là “quyền bổ sung” của subject. Đó là trách nhiệm mà **hệ thống thực thi** phải hoàn thành khi xử lý một yêu cầu đã được đánh giá.

Ví dụ một quyết định:

```json
{
  "effect": "PERMIT",
  "policyVersion": "payroll-access-v4",
  "obligations": [
    {
      "type": "omitFields",
      "fields": ["salary", "nationalId"]
    },
    {
      "type": "audit",
      "event": "PAYROLL_REPORT_READ"
    }
  ]
}
```

Các tên field và cấu trúc JSON chỉ là **hợp đồng minh họa** giữa PDP và PEP. Hệ thống sử dụng OPA, Cedar, XACML hoặc một policy engine tự xây dựng có thể biểu diễn và kết hợp thông tin theo cách khác. Đừng giả định rằng mọi engine tự động sinh hay thực thi obligation từ một đoạn policy thông thường.

### Obligation có thể đi kèm cả quyết định DENY

Một chính sách có thể trả `DENY` kèm nghĩa vụ ghi sự kiện bị từ chối để phục vụ giám sát. Nghĩa vụ đó **không biến DENY thành ALLOW**:

```json
{
  "effect": "DENY",
  "reasonCode": "CROSS_TENANT_REQUEST",
  "obligations": [
    {
      "type": "audit",
      "event": "ACCESS_DENIED"
    }
  ]
}
```

Tùy giao thức và policy engine, nghĩa vụ được gắn với hiệu lực `Permit` hoặc `Deny` tương ứng. PEP cần biết obligation nào áp dụng cho nhánh nào; **không lấy nghĩa vụ của một nhánh không được chọn** để thực hiện tùy tiện.

## 2. Phân biệt obligations, policy conditions và advice

Ba khái niệm này liên quan nhưng có trách nhiệm khác nhau:

| Khái niệm | Vai trò | Ví dụ | Khi không thỏa |
| --- | --- | --- | --- |
| **Policy condition** | Điều kiện để PDP quyết định có cấp quyền hay không | Người dùng thuộc đúng tenant và có `document.read` | PDP trả DENY hoặc không thể cấp phép |
| **Obligation** | Hành động PEP **phải** làm khi xử lý kết quả nhất định | Xóa trường lương khỏi response; ghi nhật ký trước khi tiết lộ dữ liệu | Không tiếp tục thao tác được cấp phép nếu chưa đáp ứng |
| **Advice** | Gợi ý không bắt buộc cho PEP hoặc UI | Hiển thị cảnh báo “Tài liệu có thông tin nội bộ” | Việc không hiển thị lời khuyên không tự làm mất hiệu lực Permit |

Ví dụ: “phải là thành viên tenant A” là **điều kiện phân quyền**. “Khi đọc tài liệu confidential phải ghi audit” có thể là **obligation**. “Nên hiển thị nhắc nhở không chia sẻ” có thể là **advice**.

**Đừng mã hóa kiểm soát bảo mật bắt buộc dưới dạng advice.** Nếu việc che trường nhạy cảm là điều kiện để tránh lộ dữ liệu, không được gắn nó vào kênh mà PEP có thể bỏ qua.

Một nghĩa vụ đôi khi cần sự tham gia của người dùng, chẳng hạn xác thực bổ sung (*step-up authentication*) hoặc nhận phê duyệt trước khi xuất dữ liệu. Cần thiết kế rõ luồng: PEP dừng yêu cầu, thu thập bằng chứng mới và **đánh giá lại chính sách**. Không nên gửi dữ liệu trước rồi mới yêu cầu hoàn thành bước bổ sung.

## 3. Các nhóm decision obligations thường gặp

| Nhóm nghĩa vụ | Tác dụng | Ví dụ | Điểm thực thi |
| --- | --- | --- | --- |
| **Audit** | Lưu dấu truy cập hoặc thay đổi có ý nghĩa | Ghi actor, action, resource ID, decision, policy version | Trước hoặc cùng giao dịch với tác động được bảo vệ theo hợp đồng |
| **Redact / mask** | Loại bỏ hoặc che trường dữ liệu nhạy cảm | Bỏ `salary`, chỉ trả 4 ký tự cuối của một mã định danh | Trước serialize, stream, cache hoặc export |
| **Watermark / label** | Đánh dấu dữ liệu đã cấp phát | Đóng dấu “Confidential”, định danh người nhận trên PDF | Trước khi file được phát hành |
| **Data minimization** | Giới hạn tập dữ liệu được trả | Chỉ các bản ghi thuộc tenant A, giới hạn trường và phạm vi ngày | Tại truy vấn hoặc lớp xây response |
| **Usage restriction** | Ràng buộc cách sử dụng một kết quả | URL tải file sống 5 phút, chỉ được sử dụng đúng audience | Nơi cấp token/URL và nơi xác minh khi sử dụng |
| **Business recording** | Ghi trách nhiệm nghiệp vụ | Lưu ai đã phê duyệt, revision và chính sách đã áp dụng | Trong transaction cập nhật bản ghi |
| **Notification** | Thông báo sự kiện quan trọng | Gửi thông báo sau khi phê duyệt | Outbox/worker, với semantics giao hàng rõ ràng |
| **Extra assurance** | Yêu cầu bằng chứng hoặc quy trình bổ sung | MFA gần đây trước export, thêm người phê duyệt | Dừng thao tác và đánh giá lại khi đã đủ điều kiện |

**Không phải mọi ví dụ đều nhất thiết phải triển khai dưới dạng obligation.** Chẳng hạn giới hạn tenant thông thường nên là điều kiện bắt buộc của policy **và** được áp dụng tại truy vấn. Rate limit có thể phù hợp hơn ở gateway; quy tắc chuyển trạng thái có thể nằm trong transaction nghiệp vụ. Thiết kế obligation khi PDP cần **ra lệnh thực thi một hành động có thể kiểm chứng**, với ngữ nghĩa lỗi rõ ràng.

Một số tác vụ như gửi email có thể diễn ra bất đồng bộ. Cần xác định **nghĩa vụ bắt buộc là gì**: “đặt sự kiện vào outbox và commit thành công” khác với “người nhận chắc chắn đã nhận email”. Không đánh dấu nghĩa vụ đã hoàn thành chỉ vì đã gọi hàm gửi email mà không biết có kết quả hay không.

## 4. PDP trả quyết định, PEP phải hoàn tất nghĩa vụ

Luồng cho phép đọc báo cáo nhân sự:

```mermaid
flowchart TD
    A["Yêu cầu đọc report R-17"] --> B["Xác thực và nạp membership/resource từ server"]
    B --> C["PDP: xét subject + action + resource + context"]
    C --> D{"Hiệu lực cuối cùng?"}
    D -- "DENY" --> E["Không trả dữ liệu; xử lý nghĩa vụ của DENY nếu có"]
    D -- "INDETERMINATE / không rõ" --> F["Không thực thi; báo lỗi phù hợp"]
    D -- "PERMIT" --> G["PEP xác minh toàn bộ obligation PERMIT được hỗ trợ"]
    G --> H{"Đủ dữ liệu và khả năng thực thi?"}
    H -- "Không" --> F
    H -- "Có" --> I["Tải/phân chiếu dữ liệu có kiểm soát, mask/omit field"]
    I --> J["Thực hiện và xác nhận nghĩa vụ audit bắt buộc"]
    J --> K{"Tất cả thành công?"}
    K -- "Không" --> F
    K -- "Có" --> L["Trả phần dữ liệu được phép"]
```

Điều mấu chốt: **PEP là nơi đảm bảo obligation được thực hiện**. Nếu policy trả `PERMIT` kèm `omitFields: ["salary"]` nhưng API chưa triển khai loại nghĩa vụ này, API phải **không phát response gốc**.

PEP cũng phải bảo vệ các đường truy cập khác ngoài endpoint minh họa: GraphQL field resolver, API bulk, export PDF/CSV, file download, WebSocket, queue consumer và background job. Cùng một action/resource phải được xử lý nhất quán, tránh một kênh bỏ qua obligation.

### Thứ tự thực thi có ý nghĩa bảo mật

Một thứ tự an toàn thường là:

1. Xác minh danh tính, tenant và nguồn thuộc tính đáng tin cậy.
2. Nhận hiệu lực cuối cùng từ PDP.
3. Với `PERMIT`, **kiểm tra khả năng thực thi tất cả nghĩa vụ bắt buộc** trước khi thực hiện tác động không thể thu hồi.
4. Tạo kết quả theo phạm vi đã cho phép, áp dụng lọc trường và dữ liệu dẫn xuất.
5. Hoàn thành nghĩa vụ cần thiết trước khi tiết lộ hoặc commit dữ liệu.
6. Chỉ sau đó mới trả response hoặc ghi nhận thao tác thành công.

Không bắt đầu streaming các byte nhạy cảm rồi mới mask hoặc mới phát hiện hệ thống audit không ghi được. Với file lớn, có thể cần tạo và xác minh bản xuất trong kho tạm được bảo vệ, sau đó mới cấp URL tải hoặc công bố kết quả.

Đối với `DENY`, nghĩa vụ audit có thể được thực hiện **mà không đọc hoặc phát nội dung bị cấm**. Nếu không ghi được audit của Deny, PEP vẫn tuyệt đối không được cho phép action. Việc chọn mã lỗi phản hồi phải phản ánh hợp đồng API và chính sách vận hành, không biến lỗi audit thành quyền truy cập.

## 5. Obligations phải xét đúng subject, action, resource và tenant

Giả sử Lan có role `viewer` của tenant A và được xem báo cáo tổng hợp R-17. Báo cáo bao gồm `title`, `department` và `salary`.

| Tình huống | Kết quả PDP | Nghĩa vụ phải thi hành |
| --- | --- | --- |
| Lan xem R-17 thuộc tenant A | PERMIT | Bỏ trường `salary`; audit lượt đọc |
| Mai có quyền payroll xem R-17 tại tenant A | PERMIT | Audit đầy đủ; chính sách có thể cho thấy `salary` |
| Lan xuất CSV của R-17 nhưng chỉ có `report.read` | DENY | Có thể audit lượt export bị cấm; không tạo CSV |
| Lan đọc R-99 thuộc tenant B | DENY | Không trả metadata hoặc trường nào của R-99 |
| Lan xem R-17 nhưng PEP chưa hỗ trợ `omitFields` | Không được tiếp tục Permit | Trả lỗi an toàn; không tiết lộ `salary` |
| Mai xem R-17 nhưng kho audit bắt buộc không khả dụng | Không được tiếp tục Permit | Dừng phát dữ liệu, thông báo lỗi phù hợp |
| Worker tạo PDF chứa nhiều báo cáo | Phụ thuộc từng resource | Phải bảo toàn nghĩa vụ đối với mọi báo cáo đưa vào PDF |

**Obligation không thay thế authorization cấp đối tượng.** Nếu Lan không có quyền `report.read` trên R-99, không thể “cho xem rồi ẩn trường lương” để bỏ qua ranh giới tenant. Trước hết cần có quyết định hợp lệ cho **đúng resource**.

Điều này đặc biệt quan trọng ở hệ thống nhiều tenant: metadata nghĩa vụ có thể chứa `tenantId` hoặc IDs; PEP phải ràng buộc với tài nguyên và membership được nạp từ server, không tin payload hoặc header mà client tự khai.

### Nghĩa vụ ở cấp trường và cấp tập hợp

Một response nhiều bản ghi có thể có các obligation khác nhau. Ví dụ báo cáo R-17 cần ẩn `salary`, trong khi báo cáo R-18 chỉ được dùng cho mục đích thống kê và không được xuất toàn bộ. Không thể áp dụng ngẫu nhiên obligation của bản ghi đầu tiên cho cả danh sách.

Có thể thiết kế:

- PDP đánh giá theo từng resource; PEP ghép kết quả và nghĩa vụ đúng phạm vi.
- PDP đánh giá cả tập kết quả với policy chuyên biệt cho list/export.
- Tầng truy vấn ràng buộc tenant/ownership và phân loại dữ liệu, rồi lớp xuất file áp dụng thêm nghĩa vụ bắt buộc.

Lựa chọn nào cũng phải đảm bảo **không một bản ghi hoặc trường nào bị phát ra ngoài quyền**. Tổng hợp, tìm kiếm, log, cache và thông báo lỗi có thể làm lộ thông tin ngay cả khi phần body chính đã được mask.

## 6. Hợp đồng obligations giữa PDP và PEP

Một obligation chỉ thực sự an toàn khi **có tên, tham số, phạm vi và ngữ nghĩa lỗi rõ ràng**. Ví dụ cấu trúc:

```json
{
  "effect": "PERMIT",
  "requestId": "req-784",
  "policyVersion": "reports-v7",
  "obligations": [
    {
      "type": "omitFields",
      "fields": ["salary", "nationalId"],
      "appliesTo": "report:R-17"
    },
    {
      "type": "audit",
      "event": "REPORT_READ",
      "appliesTo": "report:R-17"
    }
  ]
}
```

PEP nên xác minh:

| Yếu tố | Câu hỏi kiểm tra |
| --- | --- |
| **Nguồn và tính toàn vẹn** | Quyết định có đến từ PDP đáng tin cậy qua kênh bảo vệ phù hợp không? |
| **Đúng yêu cầu** | Quyết định được tính cho subject, action, resource, tenant và phiên bản cần thiết của yêu cầu đang xử lý không? |
| **Loại nghĩa vụ** | PEP có handler rõ ràng cho từng `type` bắt buộc không? |
| **Tham số** | Tên field, định dạng event, ID resource, phạm vi áp dụng có hợp lệ không? |
| **Thứ tự và phụ thuộc** | Nghĩa vụ nào phải hoàn tất trước khi đọc, trả dữ liệu hoặc commit? |
| **Xử lý thất bại** | Nếu mask/audit/outbox lỗi, hệ thống có dừng hành động được bảo vệ không? |
| **Khả năng chống lặp** | Retry có gây nhân đôi tác dụng phụ hoặc bản ghi duyệt không? |
| **Phiên bản hợp đồng** | PDP mới có trả obligation mà PEP cũ chưa biết xử lý không? |

Một `type` lạ, tên trường không được hỗ trợ hoặc tham số sai định dạng **không được bị bỏ qua âm thầm** khi effect là `PERMIT`. Nếu không thể xác nhận toàn bộ nghĩa vụ bắt buộc được hoàn thành thì không cho phép kết quả đi ra.

**Không biến nội dung obligation thành mã có thể thực thi tùy ý**, truy vấn SQL không kiểm soát hoặc URL gửi dữ liệu đến bên thứ ba. Chỉ hỗ trợ tập thao tác đã được định nghĩa và kiểm tra dữ liệu đầu vào tại ranh giới PDP–PEP.

### Khi chính sách thay đổi

PDP và PEP cần thống nhất phiên bản, nhất là trong hệ thống nhiều service triển khai độc lập. Nếu chính sách mới thêm `watermark` cho báo cáo `restricted` mà worker cũ không hiểu, worker cũ phải từ chối phát bản PDF thay vì tiếp tục theo hợp đồng cũ.

Cần cân nhắc thời điểm quyết định được tính: quyền thành viên, độ nhạy cảm, chủ sở hữu và trạng thái tài nguyên có thể thay đổi giữa lúc đánh giá và lúc thực thi. Các thao tác quan trọng cần giải pháp nhất quán như **version check, giao dịch hoặc đánh giá lại quyền tại điểm thực thi**.

## 7. Ví dụ TypeScript: policy trả Permit kèm nghĩa vụ, PEP thi hành

Ví dụ dùng hệ thống báo cáo lương nhiều tenant. Người xem thường được xem tiêu đề và tên nhân viên, còn nhân viên payroll được phép xem thêm mức lương và mã định danh. **Hai nhóm đều phải được audit**.

Đây là ví dụ triển khai đơn giản để học cách phân biệt **quyết định (PDP)** với **thực thi (PEP)**. Toàn bộ `subject`, `report` và trạng thái membership phải được lấy từ backend, sau khi xác thực; TypeScript type không thay thế xác thực runtime.

```ts
type Action = "payroll_report.read" | "payroll_report.export";
type Role = "viewer" | "payroll";
type Effect = "PERMIT" | "DENY";

type Subject = {
  id: string;
  tenantId: string;
  role: Role;
  membershipActive: boolean;
};

type PayrollReport = {
  id: string;
  tenantId: string;
  title: string;
  staffName: string;
  salary: number;
  nationalId: string;
};

type Obligation =
  | { type: "audit"; event: "READ_GRANTED" | "READ_DENIED" }
  | { type: "omitFields"; fields: readonly ("salary" | "nationalId")[] };

type Decision = {
  effect: Effect;
  reason: string;
  obligations: readonly Obligation[];
};

function deny(reason: string): Decision {
  return {
    effect: "DENY",
    reason,
    obligations: [{ type: "audit", event: "READ_DENIED" }],
  };
}

function evaluatePolicy(
  subject: Subject | null,
  action: Action,
  report: PayrollReport | null,
): Decision {
  if (!subject || !subject.membershipActive) return deny("NO_MEMBERSHIP");
  if (!report) return deny("RESOURCE_NOT_AVAILABLE");
  if (subject.tenantId !== report.tenantId) return deny("TENANT_MISMATCH");
  if (action !== "payroll_report.read") return deny("ACTION_NOT_GRANTED");

  const obligations: Obligation[] = [];

  if (subject.role === "viewer") {
    obligations.push({
      type: "omitFields",
      fields: ["salary", "nationalId"],
    });
  } else if (subject.role !== "payroll") {
    return deny("ROLE_NOT_GRANTED");
  }

  // Hoàn thành bước ẩn trường trước khi ghi sự kiện cấp dữ liệu.
  obligations.push({ type: "audit", event: "READ_GRANTED" });
  return { effect: "PERMIT", reason: "POLICY_MATCHED", obligations };
}

type AuditWriter = {
  write: (data: {
    actorId: string;
    action: Action;
    resourceId: string;
    event: "READ_GRANTED" | "READ_DENIED";
    reason: string;
  }) => Promise<void>;
};

type ApiResponse = {
  status: number;
  body: object;
};

async function enforceRead(
  subject: Subject,
  action: Action,
  report: PayrollReport,
  decision: Decision,
  audit: AuditWriter,
): Promise<ApiResponse> {
  // Với effect DENY, không lấy dữ liệu để trả. Chỉ ghi audit phù hợp.
  if (decision.effect === "DENY") {
    for (const obligation of decision.obligations) {
      if (obligation.type !== "audit") {
        throw new Error("UNSUPPORTED_DENY_OBLIGATION");
      }
      await audit.write({
        actorId: subject.id,
        action,
        resourceId: report.id,
        event: obligation.event,
        reason: decision.reason,
      });
    }
    return { status: 403, body: { error: "Forbidden" } };
  }

  // Sao chép sang đối tượng chỉ dùng cho response, không sửa dữ liệu gốc.
  const response: Partial<PayrollReport> = {
    id: report.id,
    tenantId: report.tenantId,
    title: report.title,
    staffName: report.staffName,
    salary: report.salary,
    nationalId: report.nationalId,
  };

  // Không gửi response khi chưa thi hành đủ nghĩa vụ bắt buộc.
  let audited = false;
  for (const obligation of decision.obligations) {
    switch (obligation.type) {
      case "omitFields":
        for (const field of obligation.fields) {
          if (field === "salary") delete response.salary;
          else if (field === "nationalId") delete response.nationalId;
          else throw new Error("UNKNOWN_SENSITIVE_FIELD");
        }
        break;
      case "audit":
        await audit.write({
          actorId: subject.id,
          action,
          resourceId: report.id,
          event: obligation.event,
          reason: decision.reason,
        });
        audited = true;
        break;
      default: {
        // Bảo vệ runtime khi PDP gửi loại obligation ngoài schema.
        const unsupported: never = obligation;
        throw new Error("UNSUPPORTED_OBLIGATION: " + String(unsupported));
      }
    }
  }

  // Minh họa yêu cầu audit bắt buộc theo policy này.
  if (!audited) throw new Error("MANDATORY_AUDIT_MISSING");

  return { status: 200, body: response };
}
```

Cách dùng ở endpoint:

```ts
async function getPayrollReport(request: Request): Promise<ApiResponse> {
  const user = await authenticate(request); // Không hợp lệ -> 401
  const subject = await loadVerifiedMembership(user.id, request.params.tenantId);
  if (!subject) return { status: 403, body: { error: "Forbidden" } };

  const report = await db.payrollReports.findOne({
    id: request.params.reportId,
    tenantId: subject.tenantId,
  });
  if (!report) return { status: 404, body: { error: "Not found" } };

  const action: Action = "payroll_report.read";
  const decision = evaluatePolicy(subject, action, report);

  try {
    return await enforceRead(subject, action, report, decision, auditWriter);
  } catch (error) {
    // Không phát report nếu audit/redaction bắt buộc bị lỗi.
    await recordOperationalFailureSafely(error);
    return { status: 503, body: { error: "Temporarily unavailable" } };
  }
}
```

Những đoạn mã trên là **ví dụ về hợp đồng**, không phải chương trình độc lập có thể chạy ngay: `authenticate`, `loadVerifiedMembership`, `db`, `auditWriter` và `recordOperationalFailureSafely` tượng trưng cho hạ tầng của ứng dụng.

Ở production nên đảm bảo PEP kiểm tra **toàn bộ cấu trúc quyết định được nhận từ mạng tại runtime**, danh sách handler được hỗ trợ, dấu vết nguồn gốc và sự khớp request. Minh họa này dùng tập role và schema đã kiểm soát nên không trình bày đầy đủ phần đó. Đặc biệt, **khi PDP trả obligation loại lạ, không được dùng nhánh mặc định “bỏ qua rồi trả 200”**.

Đối với dữ liệu nhạy cảm, cách an toàn hơn thường là chỉ tạo response từ **allowlist các trường được cấp quyền** hoặc đưa bộ lọc quyền xuống truy vấn, thay vì tải toàn bộ rồi xóa trường; ví dụ trên cố ý dùng `omitFields` để làm rõ nghĩa vụ. Tránh phát bản gốc qua cache, tracing, log hoặc thông báo lỗi trước khi lọc.

## 8. Obligations trên thao tác ghi: transaction, outbox và idempotency

Khi obligation là “ghi bản ghi kiểm toán cùng quyết định approve”, hành động và nghĩa vụ phải nhất quán. Một flow nguy hiểm:

```text
1. Policy trả PERMIT + nghĩa vụ audit.
2. Server chuyển invoice sang approved và commit.
3. Ghi audit thất bại.
4. Server trả lỗi, nhưng invoice đã approved mà không có audit.
```

Nếu “audit đầy đủ” là điều kiện bắt buộc để thực hiện phê duyệt, kết quả trên đã vi phạm hợp đồng. Với dữ liệu và audit trong cùng database, có thể dùng **một transaction** để ghi state và audit cùng lúc:

```text
BEGIN TRANSACTION
  đọc và khóa invoice/phiên bản liên quan
  xác minh hoặc đánh giá lại quyền trong ngữ cảnh nhất quán
  kiểm tra tất cả obligation bắt buộc
  cập nhật invoice có điều kiện theo expected version/state
  ghi bản ghi audit và outbox trong cùng transaction
COMMIT
```

Nếu audit hoặc outbox không ghi được thì rollback. Nếu nghĩa vụ là gửi thông báo qua dịch vụ ngoài database, có thể lưu **sự kiện cần gửi** vào transactional outbox rồi để worker phát sau commit; phải quy định nghĩa vụ được coi là hoàn thành khi **đã commit việc xếp hàng bền vững** hay khi **đã giao thành công**. Hai cách này có đảm bảo khác nhau.

Tình huống retry cần **idempotency**: nếu client gửi lặp cùng yêu cầu, hệ thống không được duyệt hai lần, tạo hai bản xuất hoặc phát tác vụ thanh toán trùng. Idempotency key nên ràng buộc với actor, tenant, action, resource và tham số nghiệp vụ. Audit có thể ghi nỗ lực retry, nhưng tác động chính chỉ xuất hiện đúng theo hợp đồng.

Với giao dịch phân tán, không thể giả định mọi nghĩa vụ ở các dịch vụ khác nhau đều được commit nguyên tử. Cần mô hình trạng thái rõ ràng, cơ chế bù trừ hoặc giữ resource ở trạng thái **pending** đến khi hoàn thành điều kiện cần thiết. Chọn thiết kế tùy rủi ro và yêu cầu hệ thống.

## 9. Khi có nhiều policy và obligations

Hệ thống có thể đánh giá nhiều policy cùng lúc:

- RBAC: `manager` được `invoice.read`.
- ABAC: tài liệu có nhãn `confidential` nên phải watermark.
- Tenant policy: mọi lượt đọc dữ liệu tài chính phải audit.
- Object-level: người dùng chỉ được xem invoice thuộc dự án được phân công.

Nếu quyết định tổng hợp là `PERMIT`, PEP phải nhận **tất cả nghĩa vụ bắt buộc có hiệu lực** theo quy tắc kết hợp của policy engine. Một lỗi thường gặp là chỉ lấy nghĩa vụ từ “policy đầu tiên cho phép”, bỏ mất nghĩa vụ audit hoặc watermark của policy khác.

Ví dụ:

```text
Policy A: PERMIT invoice.read + obligation audit
Policy B: PERMIT invoice.read + obligation watermark
Policy C: DENY khi khác tenant

Cùng tenant, được phân công -> PERMIT + audit + watermark
Khác tenant              -> DENY (không có dữ liệu được đọc)
```

Đây chỉ là **mô hình kết hợp được thiết kế chủ động**. Hành vi thật phụ thuộc thuật toán combining (chẳng hạn deny-overrides) và semantics của policy engine. Cần kiểm tra rõ những obligations nào được giữ lại khi nhiều policy cùng trả Permit hoặc Deny. Không được tự nối mọi nghĩa vụ bất kể policy có áp dụng hay không.

Nếu hai nghĩa vụ mâu thuẫn, ví dụ một policy yêu cầu `omitFields: ["salary"]` còn một policy khác yêu cầu “trả đầy đủ salary”, PEP không nên tự chọn quy tắc mở quyền hơn. Hãy giải quyết xung đột ở tầng chính sách hoặc từ chối thực thi cho đến khi có quyết định không mơ hồ.

### Nhất quán giữa các service

Trong kiến trúc phân tán, PDP có thể ở service trung tâm còn PEP nằm tại API và worker. Khi contract thay đổi, cần xác định rõ:

1. Phiên bản policy và schema obligations.
2. Service nào có trách nhiệm thực thi nghĩa vụ.
3. Cách xác minh nghĩa vụ đã hoàn thành khi chuyển request qua nhiều hop.
4. Cách xử lý PEP đời cũ chưa hiểu nghĩa vụ mới.
5. Trường hợp một bước xử lý bất đồng bộ bị lỗi hoặc bị thu hồi quyền.

Không chuyển một nghĩa vụ nhạy cảm “ngầm hiểu” qua nhiều service mà không có hợp đồng hoặc cơ chế xác minh. Ví dụ giao cho worker tạo PDF có watermark thì **worker phải xác thực obligation và tạo watermark trước khi cấp URL tải**, không chỉ tin rằng gateway phía trước đã thực hiện.

## 10. Kiểm thử nghĩa vụ và các lỗi thường gặp

Unit test cho hàm PDP kiểm tra quyết định và nghĩa vụ đã được trả ra, nhưng **không chứng minh PEP thực sự thi hành**. Cần kiểm thử tích hợp qua endpoint và đường dữ liệu thật.

| Trường hợp kiểm thử | Kỳ vọng |
| --- | --- |
| Viewer tenant A đọc report R-17 thuộc A | Permit và response không chứa `salary`, `nationalId`; audit thành công |
| Payroll tenant A đọc R-17 thuộc A | Permit theo policy; audit thành công; trường được cấp quyền mới xuất hiện |
| Viewer A đọc R-18 thuộc tenant B | Deny; không lộ resource, field hoặc metadata ngoài quyền |
| PDP trả Permit kèm obligation lạ | PEP không phát dữ liệu; thông báo lỗi an toàn |
| PDP trả Permit kèm `omitFields` nhưng field hoặc schema không thể xử lý | Không phát dữ liệu nguyên bản |
| Kho audit bắt buộc không khả dụng | Không trả thành công; không lộ dữ liệu |
| PDP trả Deny kèm audit, audit thất bại | Vẫn không thực thi action bị từ chối |
| Export CSV/PDF hoặc WebSocket từ cùng nguồn | Giữ đúng nghĩa vụ mask, watermark, audit phù hợp |
| Truy vấn list chứa nhiều record có obligation khác nhau | Mỗi dữ liệu được xử lý đúng phạm vi; không áp dụng nhầm obligation |
| Có cache hoặc CDN | Không cấp payload quyền cao cho subject quyền thấp |
| Ghi dữ liệu kèm audit bằng transaction | Không commit nghiệp vụ nếu nghĩa vụ audit bắt buộc thất bại |
| Hai request đồng thời hoặc retry | Không bỏ qua nghĩa vụ, không tạo side effect nghiệp vụ trùng |
| Membership hoặc classification đổi giữa check và commit | Kiểm tra version/đánh giá lại theo tính nhất quán đã quy định |
| PEP nhận decision từ nguồn không đáng tin hoặc không khớp request | Không thực thi Permit |

### Dấu vết kiểm toán

Khi ghi nhận quyết định phân quyền, nên có đủ metadata để điều tra:

```json
{
  "actorId": "user-42",
  "tenantId": "tenant-A",
  "action": "payroll_report.read",
  "resourceId": "R-17",
  "effect": "PERMIT",
  "obligationsRequired": ["omitFields", "audit"],
  "obligationsCompleted": ["omitFields", "audit"],
  "policyVersion": "payroll-access-v4",
  "correlationId": "req-784"
}
```

Không ghi access token, dữ liệu lương, mã định danh đầy đủ hoặc nội dung tài liệu nhạy cảm vào log. Trường `obligationsCompleted` chỉ được đánh dấu khi có căn cứ cho việc đã thực hiện thật; không điền cùng danh sách yêu cầu một cách mặc định.

Theo dõi các dấu hiệu như: số lần `PERMIT` bị chặn do obligation chưa hỗ trợ, tỷ lệ audit thất bại, số lần watermark lỗi, bản xuất thiếu giới hạn cần thiết, và không khớp phiên bản PDP–PEP. Những cảnh báo này giúp phát hiện lỗi tích hợp trước khi biến thành rò rỉ dữ liệu.

## 11. Bài tập tình huống

Một ứng dụng quản lý hợp đồng có chính sách:

1. `viewer` được `contract.read` trên hợp đồng thuộc tenant của mình và đã được chia sẻ.
2. Hợp đồng `confidential` khi được đọc phải **ẩn mã định danh cá nhân** và **ghi audit**.
3. Khi xuất PDF hợp đồng `confidential`, người có quyền `contract.export` phải nhận **PDF có watermark định danh người xuất** và hệ thống phải **ghi audit**.
4. Hợp đồng tenant khác luôn bị Deny, dù người gọi có scope đọc hoặc export.
5. Nếu không thể gắn watermark hoặc ghi audit bắt buộc, không được phát file.

Hãy xác định effect, obligation và kết quả thực thi:

| Tình huống | Quyết định phù hợp |
| --- | --- |
| Mai là viewer A đọc C-10 confidential của A, có quyền đối tượng | **PERMIT** + ẩn mã định danh + audit; chỉ trả bản đã ẩn |
| Mai đọc C-20 confidential của B | **DENY**; không trả nội dung hoặc metadata cấm |
| Hùng có `contract.export` ở A, xuất C-10 | **PERMIT** + watermark + audit, nếu mọi điều kiện policy khác hợp lệ |
| Worker PDF không hiểu obligation `watermark` | **Không phát PDF**; lỗi thực thi obligation |
| Gắn watermark thành công nhưng ghi audit bắt buộc thất bại trước khi cấp URL | **Không cấp URL tải**; không coi export đã hoàn tất |
| Hùng chỉ có `contract.read` nhưng gọi export | **DENY**; không thể thay bằng “export rồi mask” |

**Câu hỏi nâng cao:** Nếu một API gom ba hợp đồng trong một file ZIP, một bản có nghĩa vụ watermark, một bản chỉ được đọc trên màn hình, và một bản thuộc tenant khác, có thể sử dụng một decision `PERMIT` chung để xuất cả ZIP không?

**Gợi ý:** Không thể cho xuất toàn bộ bằng một Permit chung thiếu phạm vi. Cần đánh giá quyền `contract.export` cho **từng hợp đồng**, tuân thủ nghĩa vụ áp dụng trên từng dữ liệu, và xác định rõ chính sách từ chối toàn bộ hay xuất một tập con được phép. Bản ngoài tenant và bản chỉ có quyền đọc không được xuất; không được để tên file trong ZIP tiết lộ dữ liệu cấm.

## Ghi nhớ

**Decision obligations** là những hành động **bắt buộc** mà PEP phải thực hiện khi áp dụng kết quả chính sách. Chúng bổ sung cho quyết định `PERMIT/DENY` bằng yêu cầu thực thi như audit, masking, watermark, giới hạn dữ liệu hoặc ghi nhận nghiệp vụ. Để không làm mất hiệu lực cơ chế phân quyền, cần xác định hợp đồng PDP–PEP rõ ràng, chỉ **cho phép khi đã thực hiện đầy đủ nghĩa vụ có hiệu lực**, xử lý lỗi theo hướng không cấp quyền, và kiểm thử toàn bộ đường dữ liệu từ API đến export, cache, job và transaction.
