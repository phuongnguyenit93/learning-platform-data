# Không để lỗi thành permit: fail-safe trong quyết định phân quyền

Một nhân viên gửi yêu cầu xuất báo cáo lương. Server gọi dịch vụ phân quyền để kiểm tra `payroll.export`, nhưng dịch vụ trả lỗi do mất kết nối. Lập trình viên muốn hệ thống “không gián đoạn” nên thêm nhánh dự phòng: nếu kiểm tra quyền lỗi, cứ cho tải file. Kết quả: đúng lúc cơ chế bảo vệ không hoạt động, người dùng lại có thể thực hiện hành động nhạy cảm nhất.

Đó là lỗi **biến sự cố thành quyền cho phép**. Nguyên tắc *fail-safe* trong authorization yêu cầu: **khi không có đủ căn cứ để xác nhận ALLOW, hệ thống không được thực hiện hành động được bảo vệ**. Cách triển khai thường gọi là **fail closed** — khi kiểm tra an ninh thất bại hoặc không xác định được kết quả, quyền không tự mở rộng.

Bài học này tập trung vào việc nhận diện và ngăn mọi đường đi khiến exception, timeout, dữ liệu thiếu, cấu hình sai hoặc nghĩa vụ thực thi bị lỗi trở thành **permit** ngoài ý muốn.

## 1. Fail-safe bảo vệ điều gì?

Quyết định authorization thông thường dựa trên bốn thành phần:

| Thành phần | Câu hỏi | Ví dụ khi xuất báo cáo |
| --- | --- | --- |
| **Subject** | Ai yêu cầu? | User Lan, thành viên tenant A |
| **Action** | Muốn làm gì? | `payroll.export` |
| **Resource** | Đối tượng nào? | Báo cáo R-17, thuộc tenant A |
| **Context** | Điều kiện nào áp dụng? | Vai trò, hạn mức, độ nhạy cảm, trạng thái, chính sách hiện hành |

**Authentication** xác thực người gọi là Lan. **Authorization** xác nhận Lan có quyền `payroll.export` đối với **R-17** trong ngữ cảnh hiện tại. Dù đã xác thực thành công, Lan vẫn không được phép xuất báo cáo nếu quyết định cấp quyền chưa được xác định hợp lệ.

Để mô tả chính xác khi hệ thống gặp lỗi, nên dùng một kết quả nội bộ giàu thông tin hơn hai giá trị đơn giản:

```text
evaluatePolicy(subject, action, resource, context)
    -> PERMIT | DENY | NOT_APPLICABLE | INDETERMINATE
```

Các tên này thường gặp trong một số mô hình policy, nhưng không phải mọi engine đều dùng đúng bốn giá trị. Ý nghĩa:

| Kết quả | Ý nghĩa | Hành vi an toàn tại server |
| --- | --- | --- |
| **PERMIT / ALLOW** | Có quyết định cho phép hợp lệ theo chính sách | Có thể tiếp tục **sau khi** hoàn thành kiểm soát và obligations bắt buộc |
| **DENY** | Có chính sách từ chối yêu cầu | Không thực hiện action; thông thường phản hồi lỗi thiếu quyền |
| **NOT_APPLICABLE** | Không có policy nào áp dụng để cho phép | Không thực hiện action; theo deny by default |
| **INDETERMINATE** | Không thể đánh giá do lỗi hoặc thiếu dữ kiện bắt buộc | Không thực hiện action; phản hồi/giám sát theo lỗi vận hành |

**Deny by default** trả lời câu hỏi “nếu không có rule cho phép thì sao?”; **fail closed** trả lời câu hỏi “nếu cơ chế đánh giá hoặc thực thi không hoạt động đúng thì sao?”. Hai nguyên tắc bổ trợ nhau, nhưng cần phân biệt để vận hành hiệu quả.

### Fail closed không có nghĩa mọi lỗi đều là “403 Forbidden”

Nếu một người thật sự thiếu quyền `report.export`, `403` là phản hồi thường gặp. Nhưng nếu dịch vụ phân quyền mất kết nối, không thể biết họ được hay không được cấp quyền; server có thể dùng `503 Service Unavailable` hoặc phản hồi lỗi hệ thống tương ứng.

**Cả hai đều không thực thi action**, nhưng nhật ký và cảnh báo phải phân biệt:

- `DENY / ROLE_NOT_GRANTED`: quyết định từ chối hợp lệ, chưa chắc là sự cố.
- `INDETERMINATE / POLICY_SERVICE_UNAVAILABLE`: kiểm tra quyền bị gián đoạn, cần giám sát vận hành.
- `NOT_APPLICABLE / UNKNOWN_ACTION`: thiếu mapping policy, có thể là lỗi triển khai hoặc action chưa được cho phép.

Trả `403` cho mọi lỗi có thể che giấu sự cố policy; trả `200` trong lúc chưa có Permit hợp lệ thì phá vỡ fail-safe.

## 2. Những lỗi thường bị chuyển nhầm thành Permit

| Tình huống lỗi | Ví dụ thực tế | Hậu quả nếu cho qua |
| --- | --- | --- |
| **Timeout / mất kết nối PDP** | Policy service không trả kết quả | Bất kỳ người dùng nào có thể qua điểm kiểm tra nhạy cảm |
| **Không lấy được membership** | Database lỗi, không biết user thuộc tenant nào | User tenant A có thể chạm dữ liệu tenant B |
| **Thiếu resource attributes** | Không tải được `classification` hoặc `ownerId` | Bỏ qua giới hạn bảo mật theo đối tượng |
| **Policy chưa cấu hình** | Action mới `document.export` không có rule | Endpoint mới vô tình mở quyền |
| **Lỗi parse kết quả policy** | Response thiếu `effect` hoặc sai kiểu | Dùng giá trị mặc định ALLOW không hợp lệ |
| **Lỗi kiểm tra token/grant** | Không xác minh được chữ ký, audience hoặc thời hạn | Chấp nhận danh tính/ủy quyền chưa được chứng minh |
| **Lỗi obligation** | Không thể mask trường lương hoặc ghi audit bắt buộc | Lộ dữ liệu chưa xử lý hoặc mất dấu truy cập |
| **Dữ liệu quyền quá hạn** | Cache role/ACL cũ sau khi bị thu hồi | Quyền đã mất vẫn tiếp tục sử dụng |
| **Lỗi đánh giá từng phần** | Kiểm tra được 7/10 tài liệu của yêu cầu bulk | Các đối tượng chưa kiểm tra bị xử lý như đã được cấp phép |
| **Lỗi không đồng bộ** | Gọi PDP qua Promise nhưng không `await` | Handler thực hiện action trước khi có quyết định |
| **Lỗi thay đổi trạng thái** | Quyền vừa bị thu hồi hoặc tài liệu đổi tenant trước khi ghi | Quyết định cũ được áp cho dữ liệu mới |
| **Lỗi middleware/route** | Route mới không qua điểm thực thi quyền | Handler chạy dù chưa có bất kỳ quyết định nào |

Một sự cố phân quyền có thể xảy ra ở **PDP (Policy Decision Point)**, **PEP (Policy Enforcement Point)** hoặc nguồn thuộc tính như membership/ACL/tenant. Muốn fail-safe, phải bảo đảm điểm thực thi không nhầm **“không có kết quả”** với **“đã có Permit”**.

## 3. Những đoạn code fail-open cần tránh

### A. Bắt mọi exception rồi trả `true`

```ts
// NGUY HIỂM: policy lỗi thì cho phép.
async function canExport(userId: string, reportId: string) {
  try {
    return await policyService.canExport(userId, reportId);
  } catch {
    return true;
  }
}
```

Cách này khiến một sự cố dịch vụ hoặc một lỗi lập trình trong `policyService` biến thành quyền mới. Cách sửa là **không phát hành kết quả Permit khi chưa xác minh được**:

```ts
async function canExport(userId: string, reportId: string): Promise<boolean> {
  try {
    return (await policyService.canExport(userId, reportId)) === true;
  } catch (error) {
    await reportPolicyFailure(error);
    return false; // Không thực hiện action được bảo vệ.
  }
}
```

Hàm trả boolean trên vẫn hữu ích cho ví dụ đơn giản, nhưng làm mất khả năng phân biệt **Deny hợp lệ** với **lỗi hạ tầng**. Trong API sản xuất, nên giữ thông tin lỗi riêng để trả mã HTTP và giám sát thích hợp.

### B. Mặc định ALLOW khi thiếu field

```ts
// NGUY HIỂM: undefined/null biến thành quyền cho phép.
const allowed = policyResponse.allowed ?? true;
if (allowed) await exportReport();
```

Thiếu trường `allowed` có thể là bug tích hợp hoặc kết quả không hợp lệ, không phải bằng chứng người dùng có quyền. Chỉ chấp nhận một giá trị Permit hợp lệ theo schema đã được kiểm tra:

```ts
const allowed = policyResponse?.effect === "PERMIT";
if (!allowed) return forbiddenOrEvaluationError();
await exportReport();
```

Dòng `forbiddenOrEvaluationError()` chỉ là nhãn minh họa: code thật phải phân loại kết quả đúng để chọn phản hồi, **đồng thời không gọi export trong mọi trường hợp khác Permit**.

### C. Kiểm tra truthy thay cho giá trị chính xác

JavaScript coi chuỗi không rỗng là truthy:

```ts
// NGUY HIỂM nếu PDP trả "DENY": chuỗi "DENY" vẫn truthy.
if (decision.effect) {
  await deleteUser();
}
```

Cần kiểm tra chính xác `decision.effect === "PERMIT"` sau khi xác thực cấu trúc response. Những giá trị không nhận diện được phải bị từ chối hoặc phân loại thành lỗi đánh giá, không được tự động ép kiểu thành Permit.

### D. Quên `await` trước khi thực hiện action

```ts
// NGUY HIỂM: kết quả là Promise (object truthy), không phải boolean.
const allowed = policyService.canExport(userId, reportId);
if (allowed) await exportReport();
```

Phải `await` quyết định, xử lý reject và chỉ thực thi sau khi kiểm tra kết quả. TypeScript cùng quy tắc lint có thể phát hiện một phần lỗi, nhưng kiểm thử API thực vẫn cần thiết.

### E. Fallback sang policy quá rộng

```text
Thử policy chi tiết theo tenant/resource
       |
       +-- đánh giá lỗi --> fallback "mọi user đăng nhập đều được đọc"
```

Đường fallback này không hợp lệ: từ chối hoặc không xác định ở policy chặt **không phải lý do mở rộng quyền**. Khi policy mới chưa khả dụng, không nên tự động quay về policy cũ có điều kiện yếu hơn.

## 4. Thiết kế PEP fail-safe cho mọi điểm vào

Một **PEP** là nơi ngăn action khi chưa được cấp quyền. Với API, nó thường là guard, middleware, handler hoặc lớp nghiệp vụ kiểm tra trước khi thao tác.

```mermaid
flowchart TD
    A["Request: subject + action + resource"] --> B["Xác thực người gọi"]
    B --> C{"Xác thực hợp lệ?"}
    C -- "Không" --> U["Không thực thi: 401"]
    C -- "Có" --> D["Nạp membership, tenant, resource"]
    D --> E{"Dữ liệu đáng tin đầy đủ?"}
    E -- "Không do lỗi hạ tầng" --> F["Không thực thi: lỗi đánh giá"]
    E -- "Không đủ quyền" --> G["DENY"]
    E -- "Có" --> H["PDP: đánh giá policy"]
    H --> I{"Kết quả?"}
    I -- "DENY / NOT_APPLICABLE" --> G
    I -- "INDETERMINATE / timeout" --> F
    I -- "PERMIT" --> J["PEP kiểm tra và thực hiện obligations"]
    J --> K{"Nghĩa vụ bắt buộc hoàn tất?"}
    K -- "Không" --> F
    K -- "Có" --> L["Thực thi action đúng resource"]
```

Các bất biến bảo mật cần giữ:

1. **Handler không chạy khi thiếu quyết định Allow**. Một response rỗng, lỗi parse hoặc enum lạ không phải Permit.
2. **Quyết định phải gắn với đúng yêu cầu**: subject, action, resource, tenant và thuộc tính quan trọng đã được kiểm tra.
3. **Quyền đối tượng luôn được kiểm soát**. Quyền role `editor` không đủ để sửa mọi tài liệu cùng role hoặc khác tenant.
4. **Mọi obligation bắt buộc phải được thực thi** trước khi trả dữ liệu hoặc commit tác động tương ứng.
5. **Mọi lối vào có thể thực hiện action đều dùng cùng cơ chế**: REST, GraphQL, RPC, WebSocket, download, export và background job.
6. **Không đánh giá được quyền thì không thực thi**, nhưng vẫn báo lỗi và giám sát để đội vận hành nhận ra sự cố.
7. **Không để dữ liệu bị gửi ra trước khi chặn**. Với streaming, tạo hoặc lọc dữ liệu trong vùng an toàn trước khi phát byte đầu tiên nếu chính sách yêu cầu.

Deny by default ở **route registration** cũng quan trọng: route chưa được phân loại public/protected hoặc chưa có action mapping không được mở quyền vì framework mặc định bỏ qua middleware.

## 5. Ví dụ TypeScript: tách DENY khỏi lỗi đánh giá

Ví dụ sau mô hình hóa hệ thống xuất báo cáo trong nhiều tenant. `PolicyClient` là dịch vụ đưa ra quyết định; `PEP` chỉ tiếp tục khi nhận đúng Permit. Phần kiểm tra danh tính, dữ liệu resource và membership phải chạy ở server dựa trên nguồn tin cậy.

### Hợp đồng quyết định

```ts
type Action = "report.read" | "report.export";

type Membership = {
  userId: string;
  tenantId: string;
  role: "viewer" | "analyst";
  active: boolean;
};

type ReportResource = {
  id: string;
  tenantId: string;
  classification: "internal" | "restricted";
  state: "ready" | "archived";
};

type PolicyInput = {
  member: Membership;
  action: Action;
  report: ReportResource;
};

type PolicyOutcome =
  | { effect: "PERMIT"; obligations: readonly ("audit_export")[] }
  | { effect: "DENY"; reason: string }
  | { effect: "NOT_APPLICABLE" }
  | { effect: "INDETERMINATE"; reason: string };

// Dữ liệu nhận từ PDP là unknown cho đến khi được xác minh runtime.
type PolicyClient = {
  evaluate: (input: PolicyInput) => Promise<unknown>;
};

function parsePolicyOutcome(raw: unknown): PolicyOutcome {
  if (!raw || typeof raw !== "object") {
    throw new Error("INVALID_POLICY_RESPONSE");
  }

  const data = raw as Record<string, unknown>;
  if (data.effect === "PERMIT") {
    if (!Array.isArray(data.obligations) ||
        !data.obligations.includes("audit_export") ||
        !data.obligations.every((x) => x === "audit_export")) {
      throw new Error("UNSUPPORTED_OR_MISSING_OBLIGATION");
    }
    return { effect: "PERMIT", obligations: ["audit_export"] };
  }
  if (data.effect === "DENY" && typeof data.reason === "string") {
    return { effect: "DENY", reason: data.reason };
  }
  if (data.effect === "NOT_APPLICABLE") {
    return { effect: "NOT_APPLICABLE" };
  }
  if (data.effect === "INDETERMINATE" &&
      typeof data.reason === "string") {
    return { effect: "INDETERMINATE", reason: data.reason };
  }

  // Không có ALLOW mặc định nếu thiếu/sai field effect.
  throw new Error("INVALID_POLICY_RESPONSE");
}
```

Ở ví dụ này, `PolicyOutcome` còn phản ánh cả lỗi `INDETERMINATE` do PDP báo về. Ngoài ra, lỗi truyền thông có thể làm Promise bị reject. Cả hai đều không được chuyển thành `PERMIT`.

### Server chỉ cho thực thi khi quyết định chính xác là PERMIT

```ts
async function exportReportEndpoint(request: Request) {
  const user = await authenticate(request);
  if (!user) return unauthorized(); // 401

  let member: Membership | null;
  let report: ReportResource | null;

  try {
    // tenantId ở URL là đầu vào, phải xác minh membership ở server.
    member = await loadMembership(user.id, request.params.tenantId);
    if (!member || !member.active) return forbidden(); // 403

    report = await loadReport({
      id: request.params.reportId,
      tenantId: member.tenantId,
    });
    if (!report) return notFound(); // 404
  } catch (error) {
    await recordOperationalFailureSafely("ATTRIBUTE_LOAD_FAILED", error);
    return serviceUnavailable(); // Không suy ra quyền từ dữ liệu thiếu.
  }

  let decision: PolicyOutcome;
  try {
    const rawDecision = await policyClient.evaluate({
      member,
      action: "report.export",
      report,
    });
    decision = parsePolicyOutcome(rawDecision);
  } catch (error) {
    await recordOperationalFailureSafely("POLICY_CHECK_FAILED", error);
    return serviceUnavailable(); // Không chạy export.
  }

  if (decision.effect === "DENY") return forbidden();
  if (decision.effect === "NOT_APPLICABLE") return forbidden();
  if (decision.effect !== "PERMIT") {
    // INDETERMINATE, hoặc response không hợp lệ ở runtime.
    await recordOperationalFailureSafely(
      "POLICY_INDETERMINATE",
      decision,
    );
    return serviceUnavailable();
  }

  try {
    // Chỉ thực thi các obligation đã định nghĩa và kiểm tra schema.
    assertSupportedObligations(decision.obligations);

    // Tạo file trong vùng tạm không công khai; chưa cấp URL cho người dùng.
    const draft = await createPrivateExport(report, member);

    // Ví dụ policy yêu cầu audit trước khi phát bản export.
    // Việc lưu audit thành công là điều kiện bắt buộc.
    await writeMandatoryAudit({
      actorId: user.id,
      action: "report.export",
      resourceId: report.id,
      tenantId: report.tenantId,
    });

    return await releaseExportToAuthorizedUser(draft, user.id);
  } catch (error) {
    await recordOperationalFailureSafely("ENFORCEMENT_FAILED", error);
    return serviceUnavailable(); // Không phát file chưa đủ nghĩa vụ.
  }
}
```

Các hàm như `authenticate`, `loadMembership`, `policyClient`, `createPrivateExport` và `releaseExportToAuthorizedUser` là **pseudocode theo hạ tầng của ứng dụng**. Đây là mô hình kiểm soát luồng, chưa phải mã hoàn chỉnh để chạy nguyên dạng. Trong hệ thống thật, phải có các điều kiện bổ sung như scope trên báo cáo cụ thể, kiểm tra role/action tại PDP, kiểm tra thời hạn hiệu lực của chính sách và cơ chế thu hồi quyền.

**Điểm quan trọng trong hợp đồng:** không chỉ tin TypeScript union. Nếu policy response đến qua HTTP/RPC, PEP phải kiểm tra cấu trúc ở runtime, gồm hiệu lực hợp lệ và loại obligation được hỗ trợ; bỏ qua field lạ hoặc tự gán `PERMIT` mặc định là lỗi bảo mật.

Việc audit thành công trước khi xuất file ở ví dụ giúp minh họa obligation bắt buộc. Với ứng dụng thật, cần xác định chuẩn **đã phát file**, **đã cấp link** hay **đã người dùng tải** để ghi sự kiện chính xác; thiết kế còn phải xử lý lỗi giải phóng file, lưu lại bản tạm hoặc retry. Chỉ ghi “đã tải thành công” trước khi client thực sự tải sẽ làm audit sai sự thật.

## 6. Lỗi nghĩa vụ (obligation) cũng phải fail closed

Policy có thể trả:

```json
{
  "effect": "PERMIT",
  "obligations": [
    { "type": "maskFields", "fields": ["salary", "nationalId"] },
    { "type": "audit", "event": "REPORT_READ" }
  ]
}
```

Nếu API không hỗ trợ `maskFields`, hoặc bộ ghi audit bắt buộc lỗi, **không được trả dữ liệu gốc**. Điều kiện “Permit” chỉ có giá trị khi điểm thực thi có thể và đã thực hiện toàn bộ nghĩa vụ bắt buộc áp dụng.

| Nghĩa vụ | Nếu thất bại | Cách giữ an toàn |
| --- | --- | --- |
| Mask trường nhạy cảm | Response có thể lộ lương/mã định danh | Không phát response khi chưa lọc đúng |
| Watermark PDF | File chưa được đánh dấu theo chính sách | Không cấp URL hoặc phát file |
| Ghi audit bắt buộc | Mất dấu thao tác nhạy cảm | Dừng/rollback nếu chính sách yêu cầu |
| Ghi nhận phê duyệt | Không lưu được người duyệt và phiên bản | Không chuyển trạng thái phê duyệt thành công |
| Kiểm tra step-up MFA | Không xác minh được độ tin cậy phiên | Không thực hiện action nhạy cảm |
| Ràng buộc tenant tại truy vấn | Không thể bảo đảm truy vấn chỉ đọc đúng tenant | Không trả tập kết quả chưa được lọc |

Phân biệt **obligation** với lời khuyên (advice). Một thông báo UI không quan trọng có thể lỗi mà không ảnh hưởng tính hợp lệ của quyền, còn nghĩa vụ bảo mật bắt buộc phải được xử lý theo hợp đồng. Không thiết kế mask/audit bắt buộc dưới dạng thông tin gợi ý có thể bỏ qua.

### Ghi và phát sự kiện phải nhất quán

Với action ghi dữ liệu, chẳng hạn `invoice.approve`, một flow nguy hiểm là:

```text
1. PDP trả PERMIT + nghĩa vụ audit.
2. Server cập nhật invoice.state = approved và COMMIT.
3. Ghi audit thất bại.
4. Server trả lỗi nhưng trạng thái đã được duyệt và không có audit.
```

Nếu audit là điều kiện bắt buộc của quyết định, cần **giao dịch nhất quán** (ghi thay đổi và audit cùng transaction nếu khả thi), hoặc transactional outbox cho các tác vụ hậu xử lý theo hợp đồng rõ ràng. Khi không thể đảm bảo điều kiện trước commit, không coi action đã thành công.

Tránh tự gửi email hay thực hiện thanh toán bên ngoài database trước khi transaction commit; khi rollback có thể không thu hồi được tác động phụ. Đồng thời thiết kế idempotency để retry không tạo hai lần thanh toán hoặc hai sự kiện duyệt.

## 7. Cache Permit, retry và chế độ dự phòng: các bẫy đặc biệt

### Cache quyết định cho phép có thể hết hiệu lực

Giả sử lúc 09:00, Lan có quyền đọc R-17, PDP trả Permit và ứng dụng cache kết quả. Lúc 09:01, quản lý thu hồi quyền của Lan. Nếu đến 10:00 ứng dụng vẫn sử dụng Permit cũ, chính sách hiện tại không còn được tôn trọng.

Không được mặc định rằng **Permit đã từng hợp lệ thì mãi hợp lệ**.

Nếu phải cache quyết định, cần thiết kế và kiểm thử các ràng buộc:

- Key gắn với **subject, action, resource, tenant** và các thuộc tính cần thiết.
- Thời hạn hiệu lực (TTL) đáp ứng yêu cầu thu hồi quyền và rủi ro nghiệp vụ.
- Cơ chế cập nhật/invalidating cache khi membership, ACL, policy hoặc phân loại dữ liệu đổi.
- Phân biệt cache **quyết định** với cache **dữ liệu trả về**; không tái dùng payload quyền cao cho người quyền thấp.
- Xử lý khi policy service unavailable: chỉ dùng bằng chứng cache nếu **chính sách cho phép rõ ràng**, còn hiệu lực và đủ bảo đảm. Nếu không chứng minh được các điều kiện đó, **không thực thi**.

Dùng cache làm nguồn thay thế Permit vô thời hạn là một dạng fail-open. Cần xác định mức nhất quán của việc thu hồi quyền: tác vụ có rủi ro cao thường yêu cầu thông tin mới hoặc kiểm tra bổ sung.

### Retry không được bỏ qua kiểm tra

Thử gọi lại PDP có thể giúp xử lý lỗi mạng tạm thời, nhưng cần giới hạn số lần và tổng thời gian. Nếu hết thời hạn hoặc tiếp tục lỗi thì **dừng action**; không có nhánh “thử không được thì cho qua”.

Đối với request ghi, retry có thể gây tác động trùng. Cần idempotency key, version hoặc điều kiện update nguyên tử phù hợp với action; không coi mỗi lần retry là một yêu cầu cấp quyền đã được chứng minh.

### “Emergency mode” không phải lý do mặc định mở quyền

Một số hệ thống có chế độ khẩn cấp (*break-glass*) cho ứng cứu sự cố hoặc công việc thiết yếu. Đây là **chính sách ngoại lệ riêng** với người được cấp, phạm vi, thời hạn, điều kiện, phê duyệt và audit nghiêm ngặt; không phải là `catch { return true }` khi PDP hỏng.

Nếu mọi người đều có thể dùng quyền admin khi dịch vụ phân quyền ngừng hoạt động thì đó không còn là fail-safe.

## 8. Fail-safe trong hệ thống nhiều tenant và nhiều service

### Không được bỏ qua tenant isolation khi lỗi thuộc tính

Ví dụ một API nhận `GET /tenants/A/reports/R-17`. Người gọi có token hợp lệ nhưng không đọc được membership do database lỗi. Không được mặc định họ là thành viên A chỉ vì URL chứa `A`; tenantId do client cung cấp **không phải bằng chứng cấp quyền**.

Tương tự, khi không tải được owner hoặc ACL của R-17, không được suy ra `public=true` hay cho phép toàn tenant xem. Lỗi nạp dữ liệu là trạng thái **chưa có căn cứ cho phép**.

### Delegation và background jobs

Một job export chạy sau vài giờ có thể được khởi tạo lúc quyền còn hiệu lực. Khi worker thực thi, grant đã hết hạn hoặc subject bị thu hồi membership.

Worker cần có chính sách rõ:

1. Xác thực actor thực thi (service/worker).
2. Xác minh delegated subject hoặc quyền dịch vụ độc lập, tùy mô hình.
3. Kiểm tra phạm vi grant theo action, resource, tenant và thời hạn.
4. Kiểm tra lại quyền hiện tại khi chính sách yêu cầu.
5. Không dùng đặc quyền service account để vượt giới hạn khi thiếu token/grant.

Nếu job không đọc được grant hoặc policy, nó nên ở trạng thái **chưa thực thi/failed/retryable** theo hợp đồng, không đánh dấu `completed`. Không đưa dữ liệu nhạy cảm vào queue, log hoặc file công khai trong lúc trạng thái ủy quyền chưa rõ.

### Quyền thay đổi giữa lúc kiểm tra và commit

```text
T1: Policy cho Lan update D-10 khi Lan còn thuộc project P-1.
T2: Admin thu hồi membership của Lan tại P-1.
T3: Request T1 vẫn ghi update dựa trên quyết định cũ.
```

Nếu yêu cầu bảo mật đòi hỏi quyền còn hiệu lực tại thời điểm ghi, cần cơ chế nhất quán: transaction, khóa hoặc version của ACL/membership, đánh giá lại trước commit, hoặc kiểm tra điều kiện ở câu lệnh cập nhật. Chỉ dùng phiên bản của D-10 không tự giải quyết thay đổi membership.

Fail-safe cũng cần áp dụng cho các thay đổi đồng thời. Khi không thể bảo đảm tính hợp lệ, hãy xử lý conflict hoặc thử lại **sau khi đánh giá quyền lại**, thay vì ghi bằng quyền cũ.

## 9. Xử lý lỗi thân thiện với người dùng mà vẫn an toàn

Fail closed không đồng nghĩa giao diện phải luôn trả thông báo khó hiểu. API cần tách **thông tin cho client** khỏi **thông tin cho giám sát nội bộ**.

| Tình huống | HTTP thường dùng | Thông báo người dùng | Ghi nhận nội bộ |
| --- | --- | --- | --- |
| Phiên không hợp lệ | `401` | Vui lòng đăng nhập lại | Authentication failure |
| Thiếu quyền action | `403` | Bạn không có quyền thực hiện thao tác | `ACTION_NOT_GRANTED` |
| Resource không có hoặc không được phép tiết lộ | `404` | Không tìm thấy tài nguyên | `NOT_FOUND_OR_HIDDEN` |
| Policy không khớp rule cho phép | `403` | Không có quyền thực hiện | `NOT_APPLICABLE` |
| PDP timeout | `503` | Dịch vụ tạm thời không khả dụng, hãy thử lại | `POLICY_TIMEOUT` |
| Không tải được membership | `503` hoặc lỗi dịch vụ phù hợp | Không thể kiểm tra quyền lúc này | `MEMBERSHIP_LOOKUP_FAILED` |
| Nghĩa vụ bảo mật không thể hoàn thành | `503` hoặc lỗi phù hợp | Không thể hoàn tất yêu cầu | `OBLIGATION_FAILED` |
| Dữ liệu thay đổi trong khi thao tác | `409` khi phù hợp | Dữ liệu đã thay đổi, cần tải lại | `STALE_VERSION` |

Những mã này là **quy ước tham khảo**, tùy API có thể dùng mã khác. Ví dụ không phải mọi lỗi tải tài nguyên đều là `404`; lỗi truy cập database là lỗi vận hành. Điều chắc chắn là **phản hồi lỗi không được đi kèm dữ liệu hay tác động được bảo vệ**.

Đối với resource nhạy cảm, không tiết lộ owner, tenant, tên file hoặc trạng thái nội bộ trong thông báo 403/404 nếu người gọi không có quyền biết. Audit và tracing cũng phải tránh ghi token, mật khẩu và nội dung tài liệu bí mật.

## 10. Kiểm thử fault injection để chứng minh không có lỗi thành Permit

Chỉ test các ca `ALLOW` và `DENY` thông thường chưa thể phát hiện fail-open. Cần chủ động tạo lỗi ở từng thành phần của đường phân quyền rồi kiểm tra **hành động không xảy ra**.

| Ca kiểm thử | Lỗi được mô phỏng | Kỳ vọng |
| --- | --- | --- |
| 1 | PDP trả `PERMIT` hợp lệ, đúng tenant, đủ quyền | Cho phép action sau obligations |
| 2 | PDP trả `DENY` | Không thực thi action |
| 3 | PDP trả `NOT_APPLICABLE` | Không thực thi; không mặc định Permit |
| 4 | PDP trả `INDETERMINATE` | Không thực thi; đánh dấu lỗi đánh giá |
| 5 | PDP trả payload thiếu `effect` | Không thực thi; báo lỗi hợp đồng |
| 6 | PDP trả chuỗi `"DENY"` cho code JS dùng truthy | Không thực thi |
| 7 | Policy service timeout hoặc throw exception | Không thực thi; xử lý như lỗi dịch vụ |
| 8 | Database membership timeout | Không giả định user thuộc tenant |
| 9 | Không tải được owner/ACL của resource | Không suy ra quyền theo đối tượng |
| 10 | Thiếu `classification` của tài liệu restricted | Không tự mặc định public |
| 11 | Policy trả Permit kèm obligation mask không hỗ trợ | Không trả dữ liệu gốc |
| 12 | Kho audit bắt buộc ngừng hoạt động | Không hoàn tất action được bảo vệ |
| 13 | Cache Permit đã hết hạn | Không dùng để tiếp tục thao tác |
| 14 | Quyền bị thu hồi khi job còn chờ | Không chạy job vượt phạm vi |
| 15 | Người dùng đổi URL tenant A sang B | Không vượt ranh giới tenant |
| 16 | Bulk export có một phần tử chưa kiểm tra quyền | Không xuất phần tử đó; theo hợp đồng xử lý lô |
| 17 | Gọi policy bất đồng bộ không `await` | Test/lint phát hiện và endpoint không thực thi sớm |
| 18 | Middleware authorization bị bỏ ở route mới | Route inventory/CI phát hiện hoặc handler không chạy |
| 19 | Quyền đổi giữa evaluate và update | Không commit bằng quyền cũ trái chính sách |
| 20 | Retry sau lỗi giữa transaction và response | Không phát lại tác động phụ nghiệp vụ quá số lần hợp lệ |

Test cần gọi **endpoint thật** (REST, GraphQL, tải file, worker...) và quan sát cả **response, database, outbox, file xuất, event và log**. Một test “status không phải 200” là chưa đủ nếu server đã ghi thay đổi hoặc phát dữ liệu trước khi trả lỗi.

### Ví dụ test fault injection dạng pseudocode

```ts
test("PDP timeout không được tạo bản export", async () => {
  policyClient.evaluate = async () => {
    throw new Error("PDP timeout");
  };

  const res = await api.post("/reports/R-17/export")
    .withAuthenticatedUser("user-Lan");

  expect(res.status).toBe(503);
  expect(await exportedFiles.countForReport("R-17")).toBe(0);
  expect(await publishedEvents.count("report.exported")).toBe(0);
});
```

Đây là **pseudocode**, không dùng một test framework cụ thể. Giá trị của bài test nằm ở việc xác minh **không có tác động phụ**, thay vì chỉ kiểm tra nhánh code trả lỗi.

### Theo dõi sự cố để khôi phục nhanh

Audit và giám sát nên lưu metadata phù hợp:

```json
{
  "actorId": "user-Lan",
  "tenantId": "tenant-A",
  "action": "report.export",
  "resourceType": "report",
  "resourceId": "R-17",
  "evaluationStatus": "INDETERMINATE",
  "reasonCode": "POLICY_TIMEOUT",
  "actionExecuted": false,
  "correlationId": "req-744"
}
```

Theo dõi tỷ lệ `INDETERMINATE`, `NOT_APPLICABLE` bất thường, số route thiếu mapping, lỗi obligation và thay đổi sau khi triển khai policy mới. Cảnh báo nên giúp phát hiện **vì sao hệ thống đã chặn** một hành động hợp pháp để xử lý nhanh, không khuyến khích bật cơ chế cho phép tạm thời.

## 11. Bài tập tình huống

Một công ty có API `POST /tenants/:tenantId/payroll/:reportId/export`. Chính sách yêu cầu:

1. Chỉ người được cấp action `payroll.export` trong **đúng tenant** mới được xuất.
2. Resource phải thuộc phạm vi báo cáo mà người dùng được giao.
3. Báo cáo `restricted` phải có bước phê duyệt đặc biệt.
4. Mọi bản export phải được audit trước khi cấp link tải.
5. Quyết định chính sách từ PDP có thể gặp lỗi mạng hoặc trả `INDETERMINATE`.

Nhân viên Minh là analyst tenant A, được đọc R-17 nhưng không có quyền export. Quản lý Mai được export R-17 sau khi hoàn tất phê duyệt. R-28 thuộc tenant B.

Hãy xác định kết quả:

| Tình huống | Kết quả an toàn |
| --- | --- |
| Minh gọi export R-17 | **DENY**, vì thiếu `payroll.export` |
| Mai export R-17, PDP trả Permit hợp lệ và audit thành công | **ALLOW**, nếu mọi điều kiện khác phù hợp |
| Mai export R-17, PDP timeout | **Không thực thi**; trả lỗi vận hành phù hợp |
| Mai export R-17, response policy không có field `effect` | **Không thực thi**; lỗi hợp đồng đánh giá |
| Mai export R-17, audit bắt buộc bị lỗi | **Không cấp link tải** |
| Mai gửi `tenantId=B` để export R-28 | **DENY** nếu không có quyền hợp lệ tại B |
| Mai dùng kết quả cache Permit đã hết hạn | **Không thực thi** cho đến khi có căn cứ cấp phép hợp lệ |
| Một worker thấy job của Mai nhưng không tải được grant lúc chạy | **Không xuất báo cáo** bằng quyền dịch vụ tự mở rộng |

**Câu hỏi mở:** Vì sao không nên sửa lỗi timeout bằng `catch { return true }`, và vẫn có cách nào giữ trải nghiệm người dùng khi policy service tạm thời không khả dụng?

**Gợi ý:** Cho phép khi timeout làm mất chính cơ chế kiểm soát quyền. Thay vì vậy, có thể báo lỗi rõ ràng, retry có giới hạn, lưu tác vụ ở trạng thái chờ **chưa thực thi**, sử dụng cơ chế sẵn sàng cao cho PDP, hoặc dùng cache **chỉ khi** chính sách có quy tắc về hiệu lực, thu hồi và phạm vi rõ ràng. Mọi giải pháp phải chứng minh rằng người dùng không nhận thêm quyền vì sự cố.

## Ghi nhớ

**Fail-safe trong authorization** nghĩa là **lỗi không trở thành Permit**. Bất kỳ khi nào chưa xác thực được chủ thể, chưa tải đủ thuộc tính policy, không có rule ALLOW, PDP lỗi, obligation chưa hoàn tất hoặc quyền không còn nhất quán, điểm thực thi phải **dừng hành động được bảo vệ**. Phân biệt `DENY` với `INDETERMINATE` để phản hồi và giám sát đúng, nhưng không cho cả hai đi qua PEP. Cần thiết kế fail-closed trên server cho mọi action, đối tượng, tenant và đường truy cập; kiểm thử cả tình huống lỗi, cache, retry, tác vụ nền và thay đổi đồng thời để ngăn các lỗ hổng vượt quyền.
