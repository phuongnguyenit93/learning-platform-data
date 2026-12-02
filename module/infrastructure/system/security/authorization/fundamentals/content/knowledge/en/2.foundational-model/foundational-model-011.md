# Advice — Khuyến nghị đi kèm quyết định phân quyền

Trong mô hình nền tảng của **SECURITY_AUTHORIZATION_FUNDAMENTALS**, hệ thống phân quyền trả lời câu hỏi: **chủ thể (subject) có được thực hiện hành động (action) trên tài nguyên (resource) trong ngữ cảnh (context) hiện tại hay không?** Ngoài kết quả cho phép hoặc từ chối, bộ máy chính sách đôi khi còn trả về thông tin hướng dẫn cho thành phần thực thi. Thông tin đó được gọi là **Advice**.

Advice giúp hệ thống giải thích hoặc hỗ trợ cách xử lý một quyết định, nhưng **không tự tạo ra quyền truy cập**. Hiểu đúng Advice đặc biệt hữu ích khi triển khai RBAC, ABAC, quyền theo từng đối tượng, nhiều tenant, chính sách tập trung và kiểm toán quyết định truy cập.

## 1. Advice là gì?

**Advice** là thông tin tư vấn hoặc khuyến nghị được trả về **kèm theo một quyết định phân quyền** để bên tiêu thụ quyết định có thể thực hiện một hành vi bổ sung, chẳng hạn hiển thị thông báo, gợi ý quy trình xin quyền hoặc bổ sung dữ liệu quan sát. Advice mang tính **không bắt buộc**: thành phần thực thi có thể bỏ qua Advice mà vẫn xử lý kết quả cấp quyền theo quyết định gốc.

Trong hệ thống dùng thuật ngữ của **XACML (eXtensible Access Control Markup Language)**, Advice là một loại thông tin có cấu trúc mà **Policy Decision Point (PDP)** có thể trả về cùng kết quả đánh giá chính sách. Mục đích của Advice là hỗ trợ **Policy Enforcement Point (PEP)**, không phải thay thế hiệu lực của quyết định.

```text
authorizationRequest = (subject, action, resource, context)

authorizationResult = {
  decision: Permit | Deny | NotApplicable | Indeterminate,
  advice: [ ... ],       // thông tin có thể xử lý hoặc bỏ qua
  obligations: [ ... ]  // yêu cầu bắt buộc nếu chính sách quy định
}
```

Đoạn trên là **mô hình khái niệm**, không phải API hay JSON bắt buộc của mọi thư viện. Một hệ thống đơn giản có thể chỉ dùng `allow: true/false`; một bộ máy chính sách theo chuẩn có thể dùng nhiều trạng thái quyết định. Dù cách biểu diễn khác nhau, Advice vẫn là thông tin phụ đi cùng quyết định.

Ví dụ, một nhân viên được phép xem tài liệu nội bộ. PDP trả `Permit` và Advice `SHOW_CLASSIFICATION_NOTICE` để giao diện hiển thị nhãn “Tài liệu nội bộ”. Nếu giao diện không hiển thị nhãn, quyết định `Permit` **không tự đổi thành `Deny`**. Ngược lại, một người không được phép xem tài liệu có thể nhận `Deny` và Advice `SHOW_ACCESS_HELP` để thấy đường dẫn trợ giúp; Advice đó **không cho người ấy quyền xem tài liệu**.

> **Ghi nhớ:** Quyết định cho biết **có được truy cập không**; Advice cho biết **có thể làm gì thêm khi tiếp nhận quyết định**.

## 2. Advice nằm ở đâu trong kiến trúc phân quyền?

Trong kiến trúc tách chính sách khỏi mã nghiệp vụ, một số thành phần thường gặp là:

| Thành phần | Trách nhiệm chính | Quan hệ với Advice |
| --- | --- | --- |
| **PEP — Policy Enforcement Point** | Chặn/cho phép thao tác tại API, service hoặc cổng truy cập | Nhận quyết định, thực thi hiệu lực và **có thể** xử lý Advice |
| **PDP — Policy Decision Point** | Đánh giá chính sách theo subject, action, resource, context | Tạo quyết định và trả Advice phù hợp với quy tắc đã áp dụng |
| **PAP — Policy Administration Point** | Quản lý, phiên bản hóa và phê duyệt chính sách | Có thể quản lý cấu hình tạo Advice cùng chính sách |
| **PIP — Policy Information Point** | Cung cấp thuộc tính, quan hệ và dữ liệu ngữ cảnh | Cung cấp đầu vào để PDP đánh giá; không tự cấp quyền bằng Advice |

```mermaid
flowchart TD
    A[Client yêu cầu truy cập] --> B[PEP tại server]
    B --> C[PDP đánh giá policy]
    D[PIP: identity, membership, resource, context] --> C
    C --> E{Kết quả quyết định}
    E -->|Permit + Advice| F[PEP cho phép thao tác]
    E -->|Deny + Advice| G[PEP từ chối thao tác]
    E -->|Indeterminate / NotApplicable| H[PEP áp dụng mặc định an toàn]
    F --> I[Có thể xử lý Advice phù hợp]
    G --> I
    H --> J[Không tự suy ra quyền từ Advice]
```

Luồng xử lý phù hợp thường là:

1. **Server xác thực yêu cầu** và dựng subject từ danh tính đã xác minh; lấy resource, thuộc tính và quan hệ từ nguồn đáng tin cậy.
2. **PDP đánh giá** tổ hợp `(subject, action, resource, context)` theo các chính sách áp dụng, có thể tạo Advice gắn với kết quả.
3. **PEP thực thi quyết định**: chỉ tiếp tục thao tác bảo vệ nếu quyết định cuối cùng cho phép và các điều kiện bắt buộc đã được xử lý.
4. **PEP hoặc lớp trình bày có thể xử lý Advice**, chẳng hạn ánh xạ mã khuyến nghị sang thông báo an toàn; việc xử lý này không được nâng quyền hoặc bỏ qua bước thực thi.
5. **Hệ thống kiểm toán** ghi lại quyết định và các metadata cần thiết, với mức chi tiết phù hợp để tránh lộ dữ liệu nhạy cảm.

Không nên gửi nguyên toàn bộ đối tượng kết quả của PDP tới client. PEP cần quyết định rõ dữ liệu nào an toàn để lộ ra bên ngoài, đặc biệt với kết quả `Deny` hoặc tài nguyên thuộc tenant khác.

## 3. Advice khác Obligation như thế nào?

Đây là phân biệt quan trọng nhất của bài học. Trong mô hình XACML, **Obligation** là hành động hoặc yêu cầu **bắt buộc** đi kèm quyết định mà PEP phải đáp ứng khi thực thi quyết định đó; nếu không thể đáp ứng một Obligation áp dụng, PEP không được thực thi truy cập như thể các điều kiện bắt buộc đã thỏa mãn. **Advice** có thể được PEP bỏ qua mà không làm thay đổi hiệu lực quyết định.

| Tiêu chí | **Advice** | **Obligation** |
| --- | --- | --- |
| Vai trò | Khuyến nghị, hướng dẫn hoặc bổ sung thông tin | Điều kiện/hành động bắt buộc để thực thi quyết định |
| Có thể bỏ qua? | Có, nếu không cần cho quyết định bảo mật | Không, khi Obligation áp dụng và phải thực hiện |
| Nếu không xử lý được | Quyết định ban đầu vẫn giữ nguyên | Không được mặc nhiên cho truy cập; cần xử lý lỗi an toàn |
| Ví dụ `Permit` | Gợi ý hiển thị nhãn “Nội bộ” | Ghi nhật ký kiểm toán bắt buộc trước khi tiết lộ dữ liệu |
| Ví dụ `Deny` | Hiển thị hướng dẫn xin quyền | Ghi một sự kiện từ chối bắt buộc, nếu chính sách quy định |
| Nơi xử lý | PEP, UI hoặc dịch vụ phụ trợ tùy thiết kế | PEP và các thành phần thực thi tin cậy do PEP điều phối |

**Câu hỏi chọn loại nào:** “Nếu hành động phụ này thất bại, hệ thống vẫn được phép thực hiện quyết định mà không vi phạm chính sách bảo mật hoặc yêu cầu tuân thủ chứ?” Nếu câu trả lời là **không**, hành động đó phải được thiết kế dưới dạng Obligation hoặc một điều kiện thực thi bắt buộc khác, không thể chỉ gắn nhãn Advice.

Ví dụ: “Hiển thị gợi ý liên hệ quản trị viên” là Advice hợp lý. “Phải ghi audit log trước khi xuất dữ liệu nhạy cảm” là yêu cầu bắt buộc, nên được xử lý như Obligation hoặc cơ chế kiểm soát tương đương. Nếu chỉ đặt việc ghi log vào Advice, hệ thống có thể cho phép truy cập dù bước kiểm toán bị bỏ qua.

## 4. Advice được gắn với kết quả quyết định như thế nào?

Trong **XACML 3.0**, chính sách có thể định nghĩa **AdviceExpression** với một `AdviceId` và thuộc tính `AppliesTo` để xác định Advice áp dụng cho kết quả `Permit` hay `Deny`. Khi các quy tắc và chính sách được đánh giá, PDP tổng hợp Advice có liên quan theo ngữ nghĩa đánh giá của chính sách và trả về cùng quyết định. Advice không phải một điều kiện mới để biến `Deny` thành `Permit`.

Ví dụ **giả mã chính sách** (dùng để giải thích, không phải cú pháp XACML hợp lệ):

```yaml
policy: read-internal-document
target:
  action: document:read
rules:
  - when: subject.hasActiveMembership(resource.tenantId)
          && subject.canRead(resource)
    effect: Permit
    advice:
      - id: SHOW_INTERNAL_NOTICE
        appliesTo: Permit

  - when: subject.hasActiveMembership(resource.tenantId)
          && !subject.canRead(resource)
    effect: Deny
    advice:
      - id: SHOW_ACCESS_HELP
        appliesTo: Deny
```

Các quy tắc trên chỉ mô tả ý định. Một chính sách thực tế còn phải xác định cách kết hợp các rule, cách xử lý trường hợp không khớp (`NotApplicable`) và lỗi đánh giá (`Indeterminate`). Advice được gửi ra phải nhất quán với **quyết định cuối cùng** sau khi kết hợp, tránh hiển thị thông điệp “được phép” trong khi kết quả thực sự là từ chối.

### Advice nên có cấu trúc ổn định

Thay vì trả chuỗi thông báo tự do từ PDP, có thể định nghĩa Advice bằng mã có kiểm soát:

```json
{
  "decision": "Deny",
  "advice": [
    {
      "code": "SHOW_ACCESS_HELP",
      "messageKey": "authorization.accessHelp"
    }
  ]
}
```

Ứng dụng ánh xạ `messageKey` sang văn bản được duyệt theo ngôn ngữ của người dùng. Cách này giúp đổi nội dung giao diện mà không cần đổi logic phân quyền, đồng thời giảm nguy cơ đưa dữ liệu từ policy vào HTML hoặc log theo cách không an toàn. `messageKey` không phải bằng chứng cấp quyền và không nên được dùng làm đầu vào quyết định truy cập.

## 5. Ví dụ xuyên suốt: đọc tài liệu trong hệ thống nhiều tenant

Giả sử ứng dụng quản lý tài liệu có hai cấp phân loại `internal` và `restricted`. Mỗi người dùng có thể là `viewer`, `editor` hoặc `tenant_admin` trong một hoặc nhiều tenant. Chính sách đọc được xác định như sau:

- Chủ thể phải có membership còn hiệu lực **trong tenant của tài liệu**.
- Thành viên mọi role được đọc tài liệu `internal` thuộc tenant của mình.
- Chỉ `editor` và `tenant_admin` được đọc tài liệu `restricted` trong tenant đó; đây là **giả định nghiệp vụ của ví dụ**, không phải quy tắc RBAC áp dụng chung.
- Với mọi quyết định từ chối, ứng dụng có thể hiển thị một hướng dẫn trợ giúp chung nếu việc hiển thị không tiết lộ thông tin tài nguyên.
- Khi cho phép đọc tài liệu `restricted`, ứng dụng có thể hiển thị nhãn giải thích phân loại. Vì nhãn chỉ có mục đích hướng dẫn, ví dụ này xem đó là Advice. Nếu nhãn là yêu cầu bắt buộc, phải chuyển sang cơ chế bắt buộc.

| Subject, hành động và tài nguyên | Decision | Advice có thể trả về | Ý nghĩa |
| --- | --- | --- | --- |
| `viewer` trong tenant A đọc tài liệu `internal` của A | `Permit` | Không có | Được phép đọc theo chính sách |
| `viewer` trong A đọc tài liệu `restricted` của A | `Deny` | `SHOW_ACCESS_HELP` | Có thể gợi ý cách xin quyền, nhưng không trả nội dung tài liệu |
| `editor` trong A đọc tài liệu `restricted` của A | `Permit` | `SHOW_RESTRICTED_NOTICE` | Được đọc và có thể thấy nhãn cảnh báo |
| `tenant_admin` trong B đọc tài liệu của A | `Deny` | `SHOW_ACCESS_HELP` hoặc không có | Quyền quản trị ở B không có hiệu lực tại A |
| Subject không có membership còn hiệu lực tại A | `Deny` | Gợi ý trợ giúp chung hoặc không có | Không tiết lộ chủ sở hữu, tên hoặc phân loại tài liệu |

### Cài đặt một PDP tối giản bằng TypeScript

Ví dụ dưới đây dùng `Advice` có mã cố định. `subject` được tạo từ phiên xác thực và membership do **server** quản lý; `document` là dữ liệu thực do server tải. Không lấy vai trò, chủ sở hữu hay tenant của tài liệu từ payload tự khai của client.

```ts
type Role = "viewer" | "editor" | "tenant_admin";
type Classification = "internal" | "restricted";

type Membership = {
  tenantId: string;
  role: Role;
  active: boolean;
};

type Subject = {
  id: string;
  memberships: readonly Membership[];
};

type DocumentResource = {
  id: string;
  tenantId: string;
  classification: Classification;
};

type Advice =
  | { code: "SHOW_ACCESS_HELP"; messageKey: "authorization.accessHelp" }
  | {
      code: "SHOW_RESTRICTED_NOTICE";
      messageKey: "authorization.restrictedNotice";
    };

type AuthorizationResult = {
  decision: "Permit" | "Deny";
  advice: readonly Advice[];
  // Chỉ dùng ở server để giải thích và kiểm toán; không mặc định trả cho client.
  reason: "ALLOWED" | "NO_MEMBERSHIP" | "ROLE_RESTRICTED";
};

function evaluateRead(subject: Subject, doc: DocumentResource): AuthorizationResult {
  // Ví dụ giả định tối đa một membership hiệu lực trong mỗi tenant.
  const membership = subject.memberships.find(
    (m) => m.active && m.tenantId === doc.tenantId
  );

  const deny = (reason: "NO_MEMBERSHIP" | "ROLE_RESTRICTED") => ({
    decision: "Deny" as const,
    reason,
    advice: [
      {
        code: "SHOW_ACCESS_HELP" as const,
        messageKey: "authorization.accessHelp" as const,
      },
    ],
  });

  if (!membership) return deny("NO_MEMBERSHIP");
  if (doc.classification === "restricted" && membership.role === "viewer") {
    return deny("ROLE_RESTRICTED");
  }

  return {
    decision: "Permit",
    reason: "ALLOWED",
    advice: doc.classification === "restricted"
      ? [{
          code: "SHOW_RESTRICTED_NOTICE",
          messageKey: "authorization.restrictedNotice",
        }]
      : [],
  };
}
```

Ví dụ cố ý tách **decision** khỏi **advice**. Hàm `evaluateRead` tính quyền dựa trên membership và phân loại tài liệu; Advice chỉ được thêm **sau khi nhánh quyết định đã được xác định**. Quy tắc quan trọng là: xóa toàn bộ trường `advice` trong kết quả không được làm thay đổi `Permit` thành `Deny` hoặc ngược lại.

### PEP xử lý quyết định và Advice

Giả mã ở server khi xử lý `GET /documents/:id`:

```ts
const subject = await getAuthenticatedSubject(request); // nguồn đáng tin
if (!subject) return reply.status(401).send({ error: "UNAUTHENTICATED" });

const document = await loadDocumentFromDatabase(request.params.id);
if (!document) return reply.status(404).send({ error: "NOT_FOUND" });

const result = evaluateRead(subject, document);
await recordAuthorizationDecision({
  subjectId: subject.id,
  action: "document:read",
  resourceId: document.id,
  tenantId: document.tenantId,
  decision: result.decision,
  reason: result.reason,
});

if (result.decision !== "Permit") {
  return reply.status(403).send({
    error: "ACCESS_DENIED",
    advice: publicSafeAdvice(result.advice),
  });
}

return reply.status(200).send({
  document: projectReadableFields(document),
  advice: publicSafeAdvice(result.advice),
});
```

Các hàm `getAuthenticatedSubject`, `loadDocumentFromDatabase`, `recordAuthorizationDecision`, `publicSafeAdvice` và `projectReadableFields` là **điểm tích hợp minh họa**, chưa phải mã hoàn chỉnh có thể chạy độc lập. `publicSafeAdvice` chỉ cho phép các mã Advice đã được duyệt để trả về client; phần `reason` ở lại server. Nếu hệ thống muốn che giấu sự tồn tại của tài nguyên, PEP có thể dùng phản hồi `404` thay vì `403` theo một chiến lược nhất quán, tránh làm lộ thông tin qua khác biệt phản hồi.

Một bản ghi kiểm toán **bắt buộc** không nên phụ thuộc vào cơ chế Advice. Nếu thất bại ghi nhật ký phải ngăn truy cập vì yêu cầu tuân thủ, PEP cần thực thi theo cơ chế bắt buộc và xử lý lỗi đóng (fail closed). Việc gọi `recordAuthorizationDecision` trong giả mã chỉ minh họa vị trí kiểm toán, không định nghĩa toàn bộ chính sách xử lý lỗi.

## 6. Advice trong RBAC, ABAC, quyền đối tượng và tenant

Advice có thể đi kèm nhiều mô hình ra quyết định, nhưng **không được thay thế đầu vào hoặc quy tắc phân quyền**.

| Mô hình | Dữ liệu quyết định chính | Advice phù hợp | Điều cần tránh |
| --- | --- | --- | --- |
| **RBAC** | Vai trò và quyền được gán theo phạm vi | Gợi ý liên hệ quản trị viên khi thiếu quyền | Tự gán role mới khi nhận Advice |
| **ABAC** | Thuộc tính subject, resource và context đã được kiểm chứng | Gợi ý bổ sung hồ sơ nếu thiếu thuộc tính phục vụ quy trình | Tin thuộc tính mới do client gửi kèm Advice |
| **Quyền cấp đối tượng** | Chủ sở hữu, danh sách chia sẻ, quan hệ với từng resource | Gợi ý gửi yêu cầu quyền truy cập tới chủ sở hữu qua luồng an toàn | Trả ra tên/chủ sở hữu của tài nguyên mà subject chưa được biết |
| **Multi-tenant** | Membership và policy trong tenant sở hữu tài nguyên | Đưa hướng dẫn về quy trình xin quyền của tenant đã xác định an toàn | Dùng Advice của tenant A để bỏ qua ranh giới tenant B |

Ví dụ ABAC: chính sách có thể từ chối `document:export` vì thuộc tính `subject.trainingCompleted` chưa đáp ứng điều kiện và đưa Advice hiển thị trang đào tạo. Sau khi hoàn thành đào tạo, **server phải xác minh thuộc tính mới và đánh giá lại chính sách**. Việc client khẳng định “đã làm theo Advice” không làm quyết định cũ trở thành `Permit`.

## 7. Thiết kế Advice an toàn và dễ bảo trì

### 7.1. Dùng mã khuyến nghị có kiểm soát

Ưu tiên `code`/`messageKey` ổn định thay vì văn bản tự do. PEP hoặc UI dùng danh sách mã được phép, thông điệp đã qua kiểm duyệt và giới hạn tham số. Đừng cho một chuỗi trả về từ policy trở thành HTML, URL chuyển hướng hoặc câu lệnh thực thi không được kiểm tra.

### 7.2. Không tiết lộ dữ liệu khi bị từ chối

Một lời khuyên kiểu “Hãy hỏi chủ sở hữu Alice của tài liệu Mật khẩu sản phẩm X” có thể tiết lộ thông tin nhạy cảm ngay cả khi `decision = Deny`. Đặc biệt với đối tượng thuộc tenant khác, chỉ dùng thông báo chung hoặc không trả Advice. Nếu Advice có tham số, phải kiểm tra người nhận có quyền biết từng tham số đó hay không.

### 7.3. Phân biệt hành động tùy chọn và bắt buộc

Nếu đội bảo mật yêu cầu thao tác bắt buộc (ví dụ lưu biên bản đồng ý, áp dụng watermark bắt buộc hoặc ghi audit log có điều kiện), hãy xây **Obligation/cơ chế cưỡng chế** phù hợp. Đặt sai thành Advice dẫn đến nguy cơ người dùng bỏ qua bước thiết yếu.

### 7.4. Đảm bảo quyết định được thực thi ở server

Client có thể hiển thị lời khuyên, nhưng không được dựa vào Advice để mở khóa tài nguyên. Tất cả thao tác bảo vệ phải được kiểm tra tại PEP phía server, kể cả khi nút trên giao diện đã bị ẩn. Khi subject, role, membership, resource hoặc context thay đổi, cần đánh giá lại quyết định phù hợp; Advice đã lưu trong UI không có giá trị như một vé cấp quyền.

### 7.5. Quản lý chính sách và khả năng quan sát

Thay đổi Advice có thể ảnh hưởng trải nghiệm người dùng, cấu trúc API hoặc số liệu vận hành. Nên phiên bản hóa quy ước mã, kiểm soát chủ thể được sửa policy và ghi lại loại quyết định, rule/policy version, Advice ID được sinh (khi có ích). Không ghi token, dữ liệu nhạy cảm của resource hay thông tin riêng tư vào log chỉ để phục vụ việc hiển thị Advice.

## 8. Kiểm thử hành vi của Advice

Khi viết unit test cho PDP và integration test cho PEP, hãy kiểm tra **cả kết quả truy cập lẫn cách xử lý Advice**:

| Trường hợp kiểm thử | Kỳ vọng |
| --- | --- |
| Subject đủ quyền, PDP trả `Permit` không có Advice | API cho phép thao tác nếu các điều kiện bắt buộc khác đáp ứng |
| Subject đủ quyền, PDP trả `Permit` kèm Advice hiển thị nhãn | API vẫn cho phép; nhãn có thể được hiển thị |
| UI/PEP không hỗ trợ một mã Advice tùy chọn | Kết quả cho phép/từ chối không thay đổi vì thiếu Advice |
| Subject không đủ quyền, PDP trả `Deny` kèm `SHOW_ACCESS_HELP` | API từ chối; không có nội dung tài liệu được trả về |
| Client chỉnh sửa hoặc giả mạo Advice thành `Permit` | Không tạo quyền vì PEP chỉ tin kết quả đánh giá phía server |
| Subject ở tenant B truy cập tài liệu tenant A | Bị từ chối, không tiết lộ metadata của tài liệu trong Advice |
| Rule trả Advice nhưng quyết định cuối cùng bị rule khác từ chối | Thông tin trả về phù hợp với quyết định cuối cùng; không có gợi ý sai về quyền |
| Obligation bắt buộc thất bại | Không mặc định cấp truy cập vì lời khuyên tùy chọn khác vẫn xử lý được |
| Membership bị thu hồi sau một quyết định cũ | Lần yêu cầu tiếp theo được đánh giá bằng trạng thái hiện tại theo thiết kế |

Một phép kiểm tra bất biến có giá trị là:

```text
enforce(decision, advice = [])
    == enforce(decision, advice = [optionalAdvice])

// Chỉ xét kết quả cho phép/từ chối; UI/log phụ trợ có thể khác nhau.
```

Nếu hai vế cho ra **quyền truy cập khác nhau** chỉ vì Advice tùy chọn, hệ thống đang gộp sai phần tư vấn với phần cưỡng chế. Ngược lại, với Obligation áp dụng thì khả năng thực hiện yêu cầu bắt buộc **có thể** quyết định việc PEP có được tiến hành thao tác hay không.

## 9. Những nhầm lẫn thường gặp

1. **“Advice là một quyền bổ sung.”** Sai: Advice không cấp phép cho hành động không được policy cho phép.
2. **“Deny kèm Advice nghĩa là được thử lại mà không cần PDP.”** Sai: xin quyền, bổ sung hồ sơ hay chuyển tenant chỉ là các bước trong quy trình; phải xác minh và đánh giá lại bằng dữ liệu cập nhật.
3. **“Bắt buộc hiển thị cảnh báo nhạy cảm cũng chỉ là Advice.”** Không đúng nếu hiển thị là điều kiện pháp lý/bảo mật; phải thiết kế thành yêu cầu bắt buộc.
4. **“Advice luôn có thể đưa thẳng lên giao diện.”** Không: cần lọc theo mức độ nhạy cảm, phạm vi tenant và danh sách mã an toàn.
5. **“Có Advice thì bỏ qua được kết quả `Indeterminate`.”** Không: lỗi đánh giá phải được xử lý an toàn; Advice không hợp thức hóa một kết quả không chắc chắn.
6. **“Ẩn chức năng dựa trên Advice là đã bảo vệ API.”** Không: PEP tại server phải kiểm tra và cưỡng chế chính sách trên từng yêu cầu.

## 10. Tự kiểm tra kiến thức

**Tình huống A.** PDP trả `Deny` và Advice `REQUEST_APPROVAL`. Người dùng nhấn “Đã gửi yêu cầu phê duyệt”. Hệ thống có được trả dữ liệu ngay không?

**Đáp án:** Không. Chỉ khi quyền được cấp và yêu cầu được đánh giá lại thành `Permit` thì mới được truy cập.

**Tình huống B.** Chính sách bắt buộc ghi audit log trước khi xuất dữ liệu. Developer đưa yêu cầu này vào mảng `advice`; dịch vụ ghi log lỗi nhưng API vẫn trả dữ liệu. Vấn đề ở đâu?

**Đáp án:** Đã mô hình hóa một điều kiện bắt buộc bằng Advice tùy chọn. Cần dùng Obligation hoặc cơ chế cưỡng chế tương đương và xử lý lỗi phù hợp.

**Tình huống C.** Người dùng của tenant B đoán được ID tài liệu tenant A. PDP trả `Deny` cùng Advice chứa tiêu đề và tên chủ sở hữu của tài liệu. Quyết định `Deny` có đủ bảo vệ dữ liệu không?

**Đáp án:** Chưa. Advice đã làm lộ metadata của tài nguyên. PEP phải lọc nội dung và chính sách cần giới hạn thông tin được tiết lộ khi từ chối.

## 11. Kết luận

**Advice là thông tin khuyến nghị đi kèm một quyết định phân quyền; nó không phải quyền và không phải điều kiện cưỡng chế.** Trong kiến trúc PDP/PEP, quyết định `Permit` hoặc `Deny` và các yêu cầu bắt buộc quyết định hành vi truy cập; Advice chỉ hỗ trợ thông báo, hướng dẫn hoặc trải nghiệm phụ trợ.

Khi thiết kế chính sách cho RBAC, ABAC, quyền theo đối tượng hay nhiều tenant, hãy xác định rõ ranh giới giữa **quyền truy cập**, **yêu cầu bắt buộc (Obligation)** và **khuyến nghị tùy chọn (Advice)**. Luôn thực thi phân quyền tại server, bảo vệ nội dung Advice khỏi rò rỉ thông tin, kiểm toán có chọn lọc và kiểm thử rằng việc thêm hoặc bỏ Advice không làm thay đổi kết quả cấp quyền.
