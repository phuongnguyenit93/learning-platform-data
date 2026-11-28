# Decision advice: thông tin khuyến nghị đi kèm quyết định phân quyền

Khi một hệ thống đánh giá quyền, kết quả quan trọng nhất là **có cho phép thực hiện hành động hay không**. Tuy nhiên, cùng một quyết định `DENY` có thể hữu ích hơn nếu policy engine gửi thêm một mã gợi ý như “cần người quản lý phê duyệt yêu cầu cấp quyền”; cùng một quyết định `PERMIT` có thể đi kèm lời nhắc “tài liệu thuộc nhóm dữ liệu nội bộ”. Những thông tin bổ sung đó thường được gọi là **decision advice**.

**Decision advice** là thông tin hướng dẫn hoặc giải thích **không bắt buộc thực thi** được trả cùng một quyết định authorization. Nó có thể giúp hệ thống hiển thị thông báo phù hợp, bổ sung ngữ cảnh cho hoạt động hỗ trợ hoặc đề xuất bước tiếp theo. Tuy nhiên, advice **không thay thế kết quả cấp quyền**, cũng không tạo ra quyền truy cập mới.

Bài thuộc chương **Policy decision** trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Người học sẽ kết nối khái niệm advice với mô hình **subject – action – resource – context**, RBAC, ABAC, quyền theo đối tượng và tenant, Policy Decision Point (PDP), Policy Enforcement Point (PEP), kiểm toán và kiểm thử chính sách tại server.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Mô tả **decision advice** và phân biệt nó với quyết định `PERMIT/DENY`, **obligation**, điều kiện policy và lỗi thực thi.
- Xác định thành phần tạo advice, thành phần tiếp nhận và cách xử lý khi advice không được hỗ trợ.
- Thiết kế dữ liệu advice có cấu trúc, có phạm vi áp dụng, không làm lộ thông tin nhạy cảm.
- Triển khai việc diễn giải advice ở server và giao diện mà vẫn bảo đảm **deny by default** và thực thi authorization độc lập.
- Hiểu cách advice được dùng cho thông báo, UX, hỗ trợ vận hành và điều hướng quy trình cấp quyền.
- Viết kiểm thử để chứng minh advice có thể bị bỏ qua mà **không làm thay đổi quyết định hoặc bỏ qua nghĩa vụ bắt buộc**.

## 2. Decision advice nằm ở đâu trong mô hình authorization?

Một request được đánh giá dựa trên bốn đầu vào cốt lõi:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **Subject** | Chủ thể có danh tính đã xác thực | `user-17` là `viewer` trong tenant A |
| **Action** | Hành động cần được cấp quyền | `document:publish` |
| **Resource** | Đúng tài nguyên bị tác động | `document-42`, trạng thái `IN_REVIEW` |
| **Context** | Thuộc tính liên quan đến quyết định | Membership, trạng thái tài liệu, chính sách tenant |

Giả sử một editor yêu cầu xuất bản tài liệu nhưng chưa có role `publisher`. PDP trả:

```json
{
  "effect": "DENY",
  "policyVersion": "documents-v4",
  "advice": [
    {
      "id": "suggest_permission_request",
      "version": 1,
      "parameters": {
        "permission": "document:publish",
        "helpTopic": "request-publisher-access"
      }
    }
  ]
}
```

Trong ví dụ này:

1. `effect: DENY` mới là kết quả quyết định quyền.
2. `suggest_permission_request` chỉ gợi ý rằng người dùng có thể tìm hiểu quy trình xin quyền.
3. PEP **vẫn phải chặn xuất bản** dù UI có hiển thị gợi ý hay không.
4. Gợi ý chỉ có thể được hiển thị khi nội dung không làm lộ tài nguyên hoặc chính sách nội bộ mà người gọi chưa được phép biết.

Ví dụ trên là **định dạng JSON minh họa**, không phải một wire format bắt buộc của mọi policy engine. Trong XACML, advice được mô hình hóa qua `AdviceExpression` và có thể gắn với hiệu lực `Permit` hoặc `Deny`; PEP không bắt buộc thực thi advice. Sản phẩm khác có thể dùng tên trường hoặc cơ chế khác. Điểm chung cần giữ là **advice có tính khuyến nghị**.

### Quyết định, lý do và advice không phải một

| Dữ liệu | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Decision/effect** | Cho phép hay từ chối theo policy | `PERMIT`, `DENY` |
| **Reason code** | Phục vụ phân tích lý do chính sách, thường dành cho hệ thống tin cậy | `ROLE_NOT_ALLOWED` |
| **Advice** | Hướng dẫn có thể sử dụng hoặc bỏ qua | `suggest_permission_request` |
| **Obligation** | Công việc **bắt buộc hoàn thành** khi thực thi quyết định | `write_audit`, `mask_fields` |
| **Policy condition** | Điều kiện được đánh giá để tính quyết định | `resource.state == "APPROVED"` |

Advice đôi khi mang một mã giải thích dễ dùng, nhưng **reason code và advice không nhất thiết đồng nghĩa**. Một hệ thống có thể không công khai lý do từ chối, trong khi vẫn trả lời nhắc tổng quát. Đồng thời, các thuộc tính dùng để **ra quyết định** không tự trở thành dữ liệu được phép đưa ra phía client.

## 3. Decision advice khác obligation thế nào?

Đây là ranh giới quan trọng nhất.

| Tiêu chí | **Advice** | **Obligation** |
| --- | --- | --- |
| Ý nghĩa | Gợi ý/hướng dẫn bổ sung | Nghĩa vụ bắt buộc gắn với quyết định |
| PEP có được bỏ qua? | **Có**, nếu hệ thống không hỗ trợ hoặc không cần | **Không**, nếu obligation áp dụng và bắt buộc theo hợp đồng |
| Thất bại có làm thay đổi quyền? | Không nên làm `DENY` thành `PERMIT` hay ngược lại | Phải xử lý an toàn; không thực thi `PERMIT` theo cách vi phạm nghĩa vụ |
| Ví dụ hợp lệ | Đề xuất đọc hướng dẫn xin quyền, hiển thị banner dữ liệu nội bộ | Che số định danh trước khi trả response, ghi audit bắt buộc |
| Mục tiêu chính | Trải nghiệm, giải thích, điều hướng và hỗ trợ | Bảo đảm cách thực thi đáp ứng ràng buộc policy |

Xét quyết định:

```json
{
  "effect": "PERMIT",
  "obligations": [
    {
      "id": "mask_fields",
      "parameters": { "fields": ["personalId"] }
    }
  ],
  "advice": [
    {
      "id": "show_internal_data_notice",
      "parameters": { "messageKey": "data.internal_notice" }
    }
  ]
}
```

Với quyết định này, PEP phải **che trường `personalId`** theo obligation trước khi gửi dữ liệu. Thông báo nội bộ chỉ là advice; UI có thể không hiển thị banner mà kết quả cấp quyền vẫn đúng, miễn là không có chính sách khác quy định banner là bắt buộc.

**Quy tắc thiết kế:** nếu một bước là điều kiện cần để bảo đảm an toàn, bảo mật hoặc tuân thủ, **không biểu diễn nó chỉ bằng advice**. Chẳng hạn:

- “Gợi ý người dùng liên hệ quản trị viên” có thể là advice.
- “Bắt buộc xác nhận MFA trước khi sửa thông tin ngân hàng” phải là điều kiện/luồng xác thực bổ sung có thực thi đáng tin, không chỉ là advice.
- “Gợi ý xem thông báo dữ liệu mật” có thể là advice khi không có yêu cầu bắt buộc.
- “Bắt buộc watermark file xuất” cần obligation hoặc bước bắt buộc trong pipeline.
- “Nên ghi audit” không đủ để đáp ứng yêu cầu bắt buộc phải có audit.

Không thể dùng việc phát sinh advice để “bù” cho một quyết định quyền sai. Nếu actor thuộc tenant A gửi request tới tenant B, một lời nhắc như “Hãy cẩn thận với dữ liệu khác tenant” **không hợp thức hóa truy cập**.

## 4. Advice trong kết quả Permit, Deny và các kết quả khác

Nhiều mô hình PDP có các trạng thái rộng hơn `PERMIT` và `DENY`:

| Kết quả | Ý nghĩa | Hành vi PEP an toàn |
| --- | --- | --- |
| `PERMIT` | Policy cho phép theo đầu vào đã đánh giá | Kiểm tra các obligation bắt buộc; chỉ thực hiện trong đúng phạm vi |
| `DENY` | Policy từ chối hành động | Chặn thao tác; có thể xử lý advice không nhạy cảm |
| `NOT_APPLICABLE` | Không có chính sách/rule nào áp dụng | Không mặc định cho phép; xử lý theo thuật toán kết hợp và quy tắc hệ thống |
| `INDETERMINATE` | Không đánh giá được do lỗi/thiếu dữ liệu | Fail closed ở điểm thực thi; ghi nhận lỗi phù hợp |

Các tên trên là cách mô tả phổ biến, tương tự tập decision của XACML. Không phải mọi sản phẩm đều dùng đúng bốn giá trị. **Kết quả không xác định không được biến thành `PERMIT` chỉ vì advice đề xuất “thử tiếp”**.

Advice trong một số chuẩn được gắn với effect cụ thể: `Permit` hoặc `Deny`. Không nên suy rằng mọi quyết định lỗi đều có advice. Nếu PDP không trả advice, PEP phải xử lý được **danh sách rỗng** mà vẫn chặn/cho phép dựa trên decision và nghĩa vụ bắt buộc.

### Advice nên gắn với quyết định nào?

Một vài loại advice thường gặp:

| Effect | Advice | Cách sử dụng phù hợp |
| --- | --- | --- |
| `DENY` | `suggest_permission_request` | Dẫn tới tài liệu hướng dẫn hoặc quy trình xin quyền, không tự cấp quyền |
| `DENY` | `suggest_switch_workspace` | Nhắc xem lại workspace đang chọn **nếu không tiết lộ tenant bí mật** |
| `DENY` | `show_generic_access_denied_help` | Trợ giúp chung cho các lỗi thiếu quyền |
| `PERMIT` | `show_internal_data_notice` | Hiển thị cảnh báo dữ liệu nội bộ theo mã bản địa hóa |
| `PERMIT` | `suggest_optional_review` | Gợi ý review tự nguyện cho nội dung không thuộc workflow bắt buộc |
| `PERMIT` | `show_expiration_hint` | Hiển thị thời hạn đã được chính sách xác nhận và cho phép tiết lộ |

Không dùng advice để cấp role, cập nhật ACL, tự chuyển trạng thái resource hoặc vượt quy trình phê duyệt. Những hành động đó cần **action, policy và enforcement riêng**.

## 5. Luồng xử lý PDP – PEP – client

```mermaid
flowchart TD
    A["Client gửi request"] --> B["Authentication: xác thực identity"]
    B --> C["PEP tạo subject, action, resource, context tin cậy"]
    C --> D["PDP đánh giá chính sách"]
    D --> E{"Effect?"}
    E -- "DENY" --> F["PEP chặn action"]
    E -- "NOT_APPLICABLE / INDETERMINATE" --> G["Fail closed theo policy hệ thống"]
    E -- "PERMIT" --> H{"Thực thi được obligation bắt buộc?"}
    H -- "Không" --> G
    H -- "Có" --> I["PEP thực thi thao tác trong phạm vi quyền"]
    F --> J["Chọn advice an toàn để trình bày nếu cần"]
    I --> J
    G --> K["Trả lỗi an toàn và ghi telemetry"]
    J --> L["Response đúng quyền + gợi ý tùy chọn"]
    L --> M["UI có thể hiển thị hoặc bỏ qua advice"]
```

Sơ đồ nhấn mạnh một số trách nhiệm:

1. **Authentication** xác thực danh tính. Chưa đăng nhập mà endpoint yêu cầu đăng nhập thì trả lỗi xác thực phù hợp.
2. **PEP** nằm ở server, không dựa vào UI để chặn quyền. Nó xây dựng yêu cầu authorization từ identity, tenant principal, action và resource đã được kiểm chứng.
3. **PDP** đánh giá chính sách và trả decision cùng dữ liệu bổ sung (obligations/advice nếu hệ thống hỗ trợ).
4. **PEP** thực thi quyết định và obligations bắt buộc; chỉ sau đó mới cân nhắc dùng advice cho thông báo/hướng dẫn.
5. **Client/UI** có thể bỏ qua advice. Kết quả cấp quyền và giới hạn dữ liệu không được phụ thuộc vào việc client đã xử lý advice hay chưa.

Việc tách PDP/PEP là một mô hình kiến trúc; ứng dụng nhỏ có thể gộp thành phần kiểm tra chính sách và thực thi trong cùng service. Nguyên tắc về hiệu lực của advice vẫn giữ nguyên.

## 6. Hợp đồng dữ liệu advice

Một advice có cấu trúc dễ xử lý và kiểm thử hơn chuỗi văn bản tự do. Ví dụ:

```json
{
  "id": "suggest_permission_request",
  "version": 1,
  "parameters": {
    "permission": "document:publish",
    "helpTopic": "request-publisher-access"
  }
}
```

Hợp đồng có thể gồm:

| Trường | Mục đích |
| --- | --- |
| `id` | Loại gợi ý trong danh sách hỗ trợ của PEP/UI |
| `version` | Bảo đảm tương thích khi cấu trúc advice thay đổi |
| `parameters` | Giá trị có schema rõ ràng, được validate |
| `appliesTo` (nếu cần) | Ràng buộc effect mà advice hợp lệ |
| `audience` (nếu cần) | Định hướng sử dụng nội bộ hay được phép hiển thị |
| `messageKey` (nếu cần) | Mã thông điệp để dịch/ngữ cảnh hóa phía client |

Đây là mô hình minh họa, không bắt buộc mọi công cụ phải trả đủ trường. Một số hệ thống dùng `AdviceId` và danh sách thuộc tính theo chuẩn, một số chỉ trả metadata riêng.

**Không cho phép advice đến từ client tự quyết định quyền.** Advice phải có nguồn gốc từ policy engine hoặc một thành phần đã được xác thực, và người sử dụng phải kiểm tra schema trước khi đưa vào UI hoặc log. Giá trị `id` hoặc `parameters` không phải code cần thực thi, lệnh SQL, URL tự mở hay HTML có thể render trực tiếp.

### Dùng mã, không dùng HTML tùy ý

Thay vì policy gửi:

```json
{ "messageHtml": "<a href='https://unknown.example'>Click here</a>" }
```

có thể gửi:

```json
{
  "id": "show_access_help",
  "version": 1,
  "parameters": { "messageKey": "authz.request_access_help" }
}
```

Ứng dụng ánh xạ `messageKey` sang thông điệp bản địa hóa đã có trong hệ thống. Nếu cần đường dẫn, dùng **allowlist route/help topic**, không tự điều hướng đến URL do policy hoặc dữ liệu đối tượng cung cấp mà chưa kiểm chứng. Điều này giảm rủi ro HTML injection, XSS, điều hướng độc hại và lộ metadata.

## 7. Ví dụ triển khai phía server

Giả sử một người dùng gọi API xuất bản tài liệu:

```http
POST /api/tenants/tenant-A/documents/doc-42/publish
Authorization: Bearer <access-token>
```

Actor có thể là `editor` thuộc tenant A, nhưng policy yêu cầu `publisher` và tài liệu ở trạng thái `APPROVED`. Kết quả sẽ là `DENY` nếu thiếu quyền. PDP có thể gửi advice đề xuất tìm hiểu quy trình xin quyền, song server vẫn phải dừng thao tác.

### Kiểu dữ liệu và xử lý advice

```ts
type Effect = "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";

type Advice =
  | {
      id: "suggest_permission_request";
      version: 1;
      parameters: {
        permission: "document:publish";
        helpTopic: "request-publisher-access";
      };
    }
  | {
      id: "show_internal_data_notice";
      version: 1;
      parameters: { messageKey: "data.internal_notice" };
    };

type Obligation =
  | { id: "write_audit"; version: 1; eventType: string }
  | { id: "watermark_file"; version: 1; templateId: string };

type Decision = {
  effect: Effect;
  advice?: unknown[];       // Payload bên ngoài phải validate ở runtime.
  obligations?: unknown[];  // Cũng cần validate và thực thi bắt buộc.
  policyVersion?: string;
};

const DISPLAY_ADVICE = {
  suggest_permission_request: {
    messageKey: "authz.request_publisher_access",
    helpTopic: "request-publisher-access"
  },
  show_internal_data_notice: {
    messageKey: "data.internal_notice",
    helpTopic: null
  }
} as const;

function safeAdviceForClient(rawAdvice: unknown[] | undefined) {
  const output: Array<{
    messageKey: string;
    helpTopic: string | null;
  }> = [];

  for (const item of rawAdvice ?? []) {
    const advice: Advice | null = validateKnownAdvice(item);
    if (!advice) continue; // Advice không hỗ trợ được phép bỏ qua.

    // Server quyết định thông điệp/route bằng allowlist cố định.
    const display = DISPLAY_ADVICE[advice.id];
    output.push({
      messageKey: display.messageKey,
      helpTopic: display.helpTopic
    });
  }
  return output;
}
```

`validateKnownAdvice` là một hàm kiểm tra runtime cần triển khai bằng schema hợp lệ. Ví dụ chỉ mô tả nguyên tắc; không thể bảo đảm an toàn chỉ bằng ép kiểu TypeScript. Tham số advice từ nguồn ngoài **không được đưa thẳng vào HTML, câu truy vấn hoặc URL**.

Hàm `safeAdviceForClient` có chủ đích **bỏ qua advice không hỗ trợ**. Nó chỉ xuất thông điệp/route đã có trong allowlist. Các trường như role nội bộ, email quản trị viên hoặc trạng thái tài liệu nhạy cảm không được tự chuyển sang response client.

### PEP thực thi quyết định

```ts
async function publishDocument(req: Request, res: Response) {
  const actor = requireAuthenticatedActor(req); // 401 nếu chưa đăng nhập
  const tenantId = parseTenantId(req.params.tenantId);
  const documentId = parseDocumentId(req.params.documentId);

  // Server xác minh tenant principal đang hoạt động.
  const principal = await principals.findActive({
    actorId: actor.id,
    tenantId
  });
  if (!principal) throw new ForbiddenError();

  // Lookup theo tenant; không chỉ tải bằng document ID.
  const document = await documents.findOne({
    id: documentId,
    tenantId
  });
  if (!document) throw new NotFoundError();

  const rawDecision: unknown = await pdp.evaluate({
    subject: {
      actorId: actor.id,
      tenantPrincipalId: principal.id,
      tenantId,
      roles: principal.roles
    },
    action: "document:publish",
    resource: {
      id: document.id,
      tenantId: document.tenantId,
      state: document.state,
      ownerPrincipalId: document.ownerPrincipalId
    },
    context: { policyScope: "document-workflow" }
  });

  // Validate decision và obligations/advice, không tin mù dữ liệu mạng.
  const decision: Decision = parseDecision(rawDecision);

  if (decision.effect !== "PERMIT") {
    await auditAuthorizationDecision(actor, tenantId, documentId, decision);

    // Advice chỉ được thêm nếu policy cho phép tiết lộ.
    const hints = safeAdviceForClient(decision.advice);
    return res.status(403).json({
      error: "ACCESS_DENIED",
      hints
    });
  }

  // Hàm thực thi bảo đảm transaction, resource state, quyền hiện hành
  // và tất cả obligation bắt buộc. Không dùng advice để quyết định quyền.
  const result = await documentService.publishWithEnforcement({
    actor,
    principal,
    documentId,
    tenantId,
    obligations: parseRequiredObligations(decision.obligations)
  });

  return res.status(200).json({
    id: result.id,
    state: result.state,
    hints: safeAdviceForClient(decision.advice)
  });
}
```

Đây là mã minh họa. `parseDecision`, `parseRequiredObligations` và `publishWithEnforcement` phải có triển khai cụ thể. Một hệ thống thực tế cần phân biệt `DENY` với `NOT_APPLICABLE/INDETERMINATE` để trả mã lỗi nội bộ/HTTP phù hợp; đoạn mã trả `403` chung nhằm làm nổi bật nguyên tắc **không cấp quyền khi effect khác `PERMIT`**. Với quyết định `PERMIT`, các obligation không được hỗ trợ hoặc không thể hoàn thành phải xử lý an toàn trước khi phát tài nguyên.

**Lưu ý về dữ liệu và thời gian:** thao tác publish thực tế phải kiểm tra role, tenant, object và state ngay thời điểm cập nhật bằng transaction/conditional update phù hợp, tránh TOCTOU. Advice không đóng vai trò là bằng chứng rằng các điều kiện này đã được thỏa.

## 8. Khi nào nên dùng advice?

### Trợ giúp sau khi bị từ chối

Một người có `document:read` nhưng không có `document:publish` có thể nhận `DENY` với `suggest_permission_request`. Giao diện hiển thị một câu trung tính như “Bạn chưa được phép thực hiện thao tác này. Xem hướng dẫn yêu cầu quyền.” Đường dẫn giúp user đến quy trình được quản trị; **việc cấp quyền thực tế vẫn đòi hỏi action quản trị riêng** và kiểm tra quyền tại server.

Không dùng lời nhắc “Hãy nhờ quản trị viên tenant B cấp quyền” khi chính việc tenant B tồn tại đã là thông tin cần bảo vệ. Trong trường hợp này, có thể dùng thông báo chung.

### Chú thích khi truy cập được cho phép

Khi `PERMIT` cho phép xem một tài liệu nội bộ, advice `show_internal_data_notice` có thể giúp UI hiển thị nhắc nhở. Nếu chính sách yêu cầu người xem **bắt buộc chấp nhận điều khoản** hoặc file phải được watermark trước tải, cần một cơ chế thực thi bắt buộc khác.

### Hỗ trợ vận hành và điều hướng

Advice có thể gắn mã hướng dẫn khắc phục như `check_access_request_status` hoặc đề xuất liên hệ bộ phận hỗ trợ. Các mã đó phải được thiết kế có kiểm soát: một tài khoản không được phép không nên có thêm khả năng suy luận role, owner, vị trí dữ liệu hoặc membership chỉ qua các message khác nhau.

### Lưu thông tin để phân tích UX

Ở phạm vi tin cậy, hệ thống có thể tổng hợp tần suất advice như `suggest_permission_request` để xem người dùng gặp khó khăn ở workflow nào. Tuy nhiên, việc thu thập phải tôn trọng giới hạn dữ liệu cá nhân, tenant và phân quyền xem báo cáo; không log nguyên token hoặc toàn bộ thuộc tính PDP trả về.

## 9. Các rủi ro bảo mật khi xử lý advice

### Rò rỉ thông tin qua advice

Giả sử user gọi `GET /tenants/B/documents/secret-1` dù chỉ thuộc tenant A. PDP từ chối; nếu lời nhắc là “Tài liệu đang được khóa bởi giám đốc tenant B”, hệ thống đã **tiết lộ metadata** dù request bị `DENY`.

Các nguyên tắc phòng ngừa:

- Chỉ công khai các advice đã **được kiểm tra riêng về mức độ tiết lộ**.
- Không trả thông tin về role cụ thể, owner, nhãn phân loại hoặc tenant khi actor không có quyền biết.
- Có thể sử dụng thông báo lỗi chung và mã nội bộ dành cho hỗ trợ có phân quyền.
- Không đưa advice từ nhiều tenant vào cache hoặc response của tenant khác.

### Dùng advice như chỉ thị có quyền

Một trường `id: "grant_admin"` hoặc `url: "..."` không phải mệnh lệnh cho server. Nếu code nhận advice từ PDP và tự thực hiện thay đổi role, mở liên kết tùy ý hoặc chạy câu lệnh dựa trên nội dung advice, hệ thống tạo bề mặt leo thang đặc quyền. Các tác vụ thay đổi quyền cần **action authorization riêng**, do PEP thực thi.

### Chuyển kiểm soát bảo mật sang client

Ví dụ sai: PDP trả `PERMIT` kèm advice `hide_personal_id`; server gửi nguyên dữ liệu và UI có thể tùy chọn ẩn. Kẻ gọi API trực tiếp vẫn nhận `personalId`. Nếu trường phải được bảo vệ, server cần **field-level authorization** hoặc **obligation redaction bắt buộc**, không chỉ advice.

### Nhầm lỗi advice với lỗi phân quyền

Nếu một thành phần hiển thị advice bị lỗi, PEP không được chuyển `DENY` thành `PERMIT` để “tránh làm gián đoạn trải nghiệm”. Ngược lại, việc hiển thị gợi ý lỗi cũng không được biến một quyết định `PERMIT` an toàn thành thay đổi ACL ngầm. Điều này chỉ áp dụng cho **thất bại của phần advice tùy chọn**; nếu PDP không thể đánh giá hoặc obligation bắt buộc thất bại, phải xử lý theo quy tắc an toàn của authorization.

### Cache và chính sách đã thay đổi

Advice có thể phụ thuộc vào version chính sách, tenant, role hoặc trạng thái resource. Nếu cache kết quả PDP, key và TTL cần tính đến **subject, tenant, action, resource, context và phiên bản chính sách** theo yêu cầu hệ thống. Tránh dùng kết quả của tenant A cho tenant B. Việc quyền bị thu hồi phải có chiến lược invalidation/đánh giá lại; **bộ nhớ đệm của advice không thể quyết định quyền truy cập**.

## 10. Quản lý advice như một giao diện sản phẩm

Advice nên có registry hoặc schema mô tả:

1. **ID và version**: loại advice được chấp nhận; nguyên tắc tương thích.
2. **Effect áp dụng**: `PERMIT` hay `DENY`, tránh gợi ý sai ngữ cảnh.
3. **Audience**: chỉ dùng nội bộ, được phép hiển thị hay cần loại bỏ trước response.
4. **Parameters**: kiểu dữ liệu, giá trị allowlist, kích thước tối đa, xác thực runtime.
5. **Localization**: message key, ngôn ngữ, cách hiển thị thân thiện mà không lộ chính sách.
6. **Fallback**: bỏ qua advice không hỗ trợ; quyết định quyền vẫn có hiệu lực.
7. **Telemetry**: ghi số liệu cần thiết và phiên bản policy khi phù hợp, không phát tán thông tin nhạy cảm.

Khi thay đổi policy, cần kiểm tra rằng PEP cũ xử lý được advice mới mà **không làm thay đổi enforcement**. Advice không hỗ trợ có thể được bỏ qua an toàn về nghĩa quyền, nhưng vẫn nên được ghi nhận trong telemetry nội bộ nếu cần theo dõi chất lượng triển khai.

### Đừng dùng thông điệp UX làm policy

Ví dụ, nhãn “Chỉ admin có thể xuất bản” có thể giúp user hiểu tình huống, nhưng **policy thực tế phải nằm ở server**. Nếu role được cập nhật, bản dịch UI chưa kịp thay đổi không được khiến server cho phép thao tác sai. Đồng thời, câu chữ tư vấn nên tránh khẳng định cứng một chính sách có thể thay đổi theo tenant hoặc đối tượng.

## 11. Kiểm thử Decision advice

Kiểm thử phải xác minh **effect, nghĩa vụ bắt buộc và tác dụng lên dữ liệu** trước khi kiểm tra thông báo UX.

Giả định môi trường:

- Lan là `editor` của tenant A nhưng không có `document:publish`.
- Minh là `publisher` của tenant A; tài liệu `doc-A-1` ở `APPROVED`.
- Tenant B có `doc-B-1`; Lan và Minh không được cấp quyền tại B.
- Policy có thể trả advice `suggest_permission_request` khi thiếu quyền và `show_internal_data_notice` khi được phép xem tài liệu nội bộ.

| Ca kiểm thử | Đầu vào/tình huống | Kỳ vọng |
| --- | --- | --- |
| `DENY` có advice | Lan gọi publish `doc-A-1` | Bị chặn; advice có thể được hiển thị; state không đổi |
| `DENY` không advice | PDP trả `DENY` với danh sách rỗng | Vẫn bị chặn, không cần gợi ý |
| `PERMIT` có advice | Minh publish tài liệu đủ điều kiện | Thao tác hợp lệ; UI có thể hiển thị hoặc bỏ gợi ý |
| Advice không hỗ trợ | PDP thêm `id`/version chưa có handler | Không làm thay đổi effect; bỏ qua gợi ý an toàn |
| Advice không hợp schema | Tham số không đúng kiểu hoặc quá dài | Không render không an toàn; ghi telemetry phù hợp |
| Advice chứa HTML/URL không tin cậy | Payload có thẻ script hoặc URL tùy ý | Không render HTML/chạy script/tự mở URL |
| Thông tin vượt tenant | Lan gọi tài liệu tenant B | Không tiết lộ owner, trạng thái hay tồn tại của resource B |
| Advice khi obligation thất bại | `PERMIT`, obligation mask/audit không thể hoàn tất | Không phát dữ liệu; advice không làm “bỏ qua lỗi” |
| `INDETERMINATE` | PDP timeout hoặc thiếu dữ liệu | Fail closed; không dựa vào advice để cấp quyền |
| Chỉ disable UI | Ẩn nút Publish theo gợi ý nhưng gọi API trực tiếp | API vẫn dùng PEP, chặn user không đủ quyền |
| Role thay đổi | Thu hồi quyền Minh rồi gửi request mới | Quyết định dựa trên quyền hiện hành; advice không bảo lưu quyền |
| Cache chéo tenant | Có dữ liệu cache từ tenant A, yêu cầu tenant B | Không trả advice/metadata của tenant A cho B |
| Localize advice | Một `messageKey` có nhiều ngôn ngữ | Không đổi effect, không phụ thuộc bản dịch |
| Không có bộ xử lý advice | Client hoặc PEP cũ không đọc `advice` | Quyền và obligation bắt buộc vẫn đúng |

### Kiểm thử bất biến quan trọng

Với cùng một input đã được xác thực, cùng policy và các thuộc tính quyết định, hãy chạy hai trường hợp:

```text
Case A: effect = DENY, advice = [suggest_permission_request]
Case B: effect = DENY, advice = []
Kỳ vọng: cả hai đều không thực hiện action, không ghi dữ liệu trái phép.

Case C: effect = PERMIT, advice = [show_internal_data_notice]
Case D: effect = PERMIT, advice = []
Kỳ vọng: cả hai thực thi cùng quyền và cùng nghĩa vụ bắt buộc.
Sự khác biệt được phép chỉ nằm ở phần gợi ý tùy chọn.
```

Nên kiểm tra response body, HTTP status, trạng thái database, sự kiện phát đi và log/audit. Trên API nhạy cảm, việc một lời nhắc xuất hiện hay không **không chứng minh** authorization đúng; điều quan trọng là dữ liệu và hành động thực tế luôn tuân thủ chính sách.

## 12. Lỗi thiết kế thường gặp

**Dùng advice để thay obligation.** “Nên che dữ liệu” không ngăn server trả dữ liệu gốc. Hãy dùng field-level authorization hoặc nghĩa vụ bắt buộc.

**Biến advice thành lệnh tự động.** Một gợi ý “hãy xin quyền publisher” không đồng nghĩa PEP được tạo role publisher cho user.

**Đưa toàn bộ advice nội bộ ra client.** Dữ liệu lý do từ chối có thể tiết lộ role, tenant, nhãn bảo mật, owner hoặc các điều kiện ẩn.

**Không validate tham số.** Render chuỗi HTML/URL từ policy engine như đầu vào tin cậy có thể tạo lỗ hổng injection hoặc điều hướng.

**Gộp advice với quyết định cache.** Gợi ý được cache trong tenant A có thể vô tình xuất hiện tại tenant B nếu key chỉ gồm action.

**Đổi kết quả khi advice lỗi.** Một handler hiển thị gợi ý bị lỗi không được thay đổi quyết định quyền. Ngược lại, lỗi đánh giá policy không được giả vờ là lỗi advice vô hại.

**Chỉ dựa trên thông báo để bảo vệ giao diện.** UI ẩn nút hoặc hiển thị tooltip nhưng endpoint vẫn phải có kiểm tra quyền tại server.

## 13. Checklist thiết kế Decision advice

- Policy có phân biệt rõ `effect`, `obligations` và `advice` không?
- Khi advice bị bỏ qua hoặc không được hỗ trợ, quyết định quyền có giữ nguyên không?
- Advice nào được phép ra client? Có thể tiết lộ tenant, resource, role hay trạng thái mà actor không được xem không?
- Các `id`, `version`, `parameters` có schema và allowlist ở PEP/UI không?
- Có đang dùng advice để thực hiện một bước **đáng lẽ bắt buộc** như mask, MFA, audit, watermark hoặc cấp quyền không?
- Server có thực thi RBAC, ABAC, tenant và object authorization **độc lập** với advice không?
- Đường xử lý `NOT_APPLICABLE`, `INDETERMINATE` và lỗi PDP có fail closed không?
- Khi chính sách đổi, version, cache, localization và PEP cũ có được kiểm thử tương thích không?
- Có kiểm thử không có advice, advice không hỗ trợ, payload độc hại và truy cập chéo tenant không?
- Có kiểm tra tác dụng phụ và dữ liệu thực tế, không chỉ mã lỗi hoặc sự xuất hiện của lời nhắc không?

## Tổng kết

**Decision advice** là phần thông tin khuyến nghị có thể đi kèm một kết quả đánh giá policy, giúp hệ thống hướng dẫn và giải thích tình huống truy cập. Nó **không cấp quyền, không thay thế `PERMIT/DENY` và không buộc PEP phải thực thi**. Trách nhiệm bảo mật vẫn thuộc về authentication, đánh giá policy theo **subject – action – resource – context**, kiểm tra RBAC/ABAC, object và tenant, cùng việc thực thi các obligation bắt buộc tại server. Khi advice được thiết kế theo schema, lọc thông tin nhạy cảm và dùng như dữ liệu UX tùy chọn, hệ thống sẽ vừa đưa ra phản hồi hữu ích vừa giữ nguyên nguyên tắc **deny by default** và **least privilege**.
