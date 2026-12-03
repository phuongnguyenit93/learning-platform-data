# Ranh giới trách nhiệm giữa các layer

Giả sử một nền tảng quản lý tài liệu có tính năng **chia sẻ tài liệu cho đồng nghiệp**. Giao diện chỉ hiển thị nút *Chia sẻ* cho chủ sở hữu. API Gateway xác minh access token. Service ứng dụng ghi quyền chia sẻ vào database, sau đó worker gửi email cho người nhận.

Một lập trình viên bổ sung endpoint nội bộ để xử lý hàng loạt và gọi trực tiếp repository ghi quyền mà không đi qua service ứng dụng. Một worker khác dùng lại repository đó. Trong khi đó, tệp đính kèm có URL object storage có thể truy cập trực tiếp, không qua API. Hệ thống có đủ “các lớp” trên sơ đồ, nhưng **không còn một điểm thực thi nhất quán** ngăn người không có quyền chia sẻ hoặc tải tài liệu.

Vấn đề này xuất phát từ **ranh giới trách nhiệm giữa các layer chưa rõ**: lớp nào xác thực danh tính, lớp nào quyết định quyền, lớp nào giữ bất biến nghiệp vụ, lớp nào giới hạn dữ liệu và lớp nào đảm bảo những đường thực thi khác không bỏ qua các kiểm soát bắt buộc?

Trong chương **Modularity và layering**, việc phân định trách nhiệm giúp các thành phần **nhỏ, có hợp đồng rõ và có thể kiểm thử độc lập**, đồng thời vẫn phối hợp tạo thành thiết kế bảo mật nhiều lớp. Đây là một phần của *Secure Design Principles*: vận dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống**, xác định **ranh giới tin cậy**, giảm **bề mặt tấn công** và đánh giá kiến trúc trước khi triển khai.

> **Nguyên tắc xuyên suốt:** mỗi layer có trách nhiệm bảo vệ phù hợp với thông tin và quyền mà nó sở hữu; **không layer nào được dùng sự tồn tại của layer khác để mặc định bỏ qua kiểm tra bắt buộc**.

## 1. Layer, module và trust boundary là ba khái niệm khác nhau

### 1.1. Layer: nhóm trách nhiệm theo vai trò

**Layer (lớp)** là cách tổ chức những phần của hệ thống theo trách nhiệm, chẳng hạn:

- Presentation/API: tiếp nhận và trình bày request/response.
- Application/use case: điều phối một tác vụ nghiệp vụ, kiểm tra quyền đối với tác vụ đó.
- Domain: bảo vệ các quy tắc và bất biến cốt lõi của nghiệp vụ.
- Data access/persistence: lưu và truy vấn dữ liệu theo phạm vi, ràng buộc lưu trữ.
- Infrastructure/integration: quản lý mạng, broker, secret, database, nhà cung cấp và các cổng tích hợp.

Trong hệ thống phân tán có thêm edge, identity provider, worker, data platform và control plane. **Danh sách layer không có một chuẩn duy nhất**; điều quan trọng là tổ chức định nghĩa hợp đồng và chịu trách nhiệm cho từng quyết định.

### 1.2. Module: đơn vị đóng gói và thay đổi

**Module** nhóm các chức năng liên quan với API/hợp đồng rõ, có thể được triển khai trong một process hoặc nhiều process.

Ví dụ `DocumentSharing` là một module nghiệp vụ có thể gồm `ShareDocumentUseCase`, `SharingPolicy`, domain entity và các interface lưu trữ. Nó không nhất thiết cần một microservice riêng.

Một module tốt có ranh giới đủ rõ để:

- Hạn chế thành phần bên ngoài phụ thuộc vào chi tiết nội bộ.
- Kiểm thử hành vi và điều kiện bảo mật của module.
- Thay implementation mà không phá hợp đồng.
- Phân biệt ai được **gọi** một khả năng với ai được **sửa** trạng thái nội bộ của khả năng ấy.

### 1.3. Trust boundary: nơi mức tin cậy thay đổi

**Trust boundary (ranh giới tin cậy)** là nơi dữ liệu, danh tính hoặc lệnh đi từ một ngữ cảnh tin cậy sang ngữ cảnh khác và phải được xác minh lại theo yêu cầu.

Ví dụ:

- Trình duyệt → API công khai.
- Gateway → service nội bộ.
- Service → message queue → worker.
- Workload ứng dụng → database hoặc secret manager.
- Development CI → quy trình triển khai production.

**Một layer logic không tự tạo trust boundary.** Hai class trong cùng process có thể đều chạy với một credential DB toàn quyền. Ngược lại, hai workload cùng layer ứng dụng nhưng thuộc tenant/môi trường khác nhau có thể cần ranh giới IAM, mạng và dữ liệu riêng.

| Thuộc tính | Layer | Module | Trust boundary |
| --- | --- | --- | --- |
| Mục đích chính | Phân trách nhiệm kỹ thuật | Đóng gói năng lực và hợp đồng | Phân biệt nơi thông tin/quyền phải được xác minh |
| Ví dụ | Application, domain, persistence | DocumentSharing | Client không đáng tin → backend |
| Luôn tách process? | Không | Không | Không, nhưng phải có enforcement phù hợp |
| Có tự tạo ranh giới bảo mật? | Không | Không | Chỉ khi có cơ chế thực thi thật |
| Câu hỏi review | Việc này thuộc layer nào? | Ai sở hữu thay đổi/trạng thái? | Ai có thể vượt qua kiểm soát và bằng quyền nào? |

## 2. Tại sao ranh giới trách nhiệm rõ giúp bảo mật?

Một ranh giới rõ không chỉ giúp code “sạch” mà còn giảm các loại lỗi sau.

### 2.1. Tránh lỗ hổng do trách nhiệm mơ hồ

Nếu gateway nghĩ service đã kiểm tra quyền, còn service nghĩ gateway đã làm đủ, kết quả có thể là **không nơi nào kiểm tra quyền theo tài nguyên**. Ngược lại, nếu cả ba nơi có những luật khác nhau không được quản lý, nhóm dễ tạo nhánh ngoại lệ và hành vi không nhất quán.

Giải pháp là ghi rõ **ai chịu trách nhiệm chính, ai thực thi, ai làm lớp bảo vệ bổ sung**, thay vì khái niệm chung chung “có security middleware”.

### 2.2. Giảm đường bypass khi thay đổi kiến trúc

Khi module có use-case API rõ, một HTTP controller, worker hoặc CLI có thể **gọi cùng hợp đồng bảo vệ**. Nếu repository expose trực tiếp `setOwner`, `addAdmin` hoặc `deleteAll` cho mọi caller nội bộ, các đường mới có thể bỏ qua chính sách.

### 2.3. Giới hạn phạm vi khi một lớp bị xâm nhập

Nếu service chỉ có quyền database cần thiết, bị chiếm service đó không tự cấp quyền chỉnh cấu hình IAM hoặc đọc dữ liệu service khác. Đây là sự phối hợp giữa **modularity, least privilege và compartmentalization**.

### 2.4. Làm rõ và kiểm thử các giả định an toàn

Một module có thể công bố hợp đồng:

> `shareDocument(actor, documentId, recipientId)` chỉ tạo grant khi actor được quyền chia sẻ document, recipient hợp lệ và document không bị cấm chia sẻ.

Hợp đồng này có thể kiểm thử từ nhiều kênh vào mà không phụ thuộc việc controller có ẩn nút giao diện hay không.

## 3. Bản đồ trách nhiệm bảo mật theo layer

Bảng dưới đây là **mô hình tham khảo**, không phải quy định cứng mọi sản phẩm phải có đúng số lớp này.

| Layer / thành phần | Trách nhiệm bảo mật chính | Không nên tự cho rằng mình đã giải quyết |
| --- | --- | --- |
| **UI / client** | Trình bày quyền cho trải nghiệm, kiểm tra biểu mẫu, tránh tiết lộ dữ liệu không cần, bảo vệ phiên ở client | Client-side check **không phải** authorization tin cậy |
| **Edge / Gateway** | TLS, hạn chế lưu lượng, giới hạn kích thước, định tuyến, có thể xác minh token sơ bộ | Không tự biết quyền trên mọi object và trạng thái nghiệp vụ |
| **Identity / Authn** | Xác minh principal, issuer/audience/expiry, vòng đời phiên/credential | Principal hợp lệ chưa được phép làm mọi hành động |
| **Application / Use case** | Điều phối yêu cầu, áp policy cho **actor + action + resource + context**, giới hạn tác vụ được tạo | Không thay toàn bộ domain invariant, quyền DB hoặc kiểm soát các đường khác |
| **Domain** | Bất biến nghiệp vụ, chuyển trạng thái hợp lệ, giới hạn nội dung/phạm vi nghiệp vụ | Không tự biết token, IP, HTTP header hay nguồn tin cậy nếu không được truyền qua hợp đồng phù hợp |
| **Persistence / Data** | Phạm vi truy vấn, transaction, constraint, role DB, RLS khi phù hợp | Không tự hiểu mọi chính sách người dùng chỉ từ một câu SQL |
| **Infrastructure / Integration** | Identity workload, mTLS/kênh truyền, broker ACL, IAM, secret, storage, nhà cung cấp | Kết nối nội bộ hay message hợp lệ không tự chứng minh quyền nghiệp vụ |
| **Worker / Async entrypoint** | Xác minh loại job, nguồn, phạm vi, quyền tại thời điểm thực thi; xử lý replay | Không tin vì request đã từng đi qua API |
| **Observability / Audit** | Ghi dấu vết quyết định, thay đổi, lỗi; tránh lộ bí mật; hỗ trợ phát hiện sai lệch | Log không chặn được hành động trái phép trước khi xảy ra |
| **Control plane / CI/CD** | Quyền thay deployment, role, policy và secret, bảo vệ đường phát hành | Runtime layer không bảo vệ được nếu actor ít quyền có thể sửa chính sách bảo vệ |

Một thao tác nhạy cảm thường đi qua **nhiều điểm enforcement có nhiệm vụ khác nhau**. Điều này không phải duplication vô ích nếu mỗi lớp có thể chặn một loại đường tấn công mà lớp khác không nhìn thấy.

## 4. Ví dụ xuyên suốt: chia sẻ một tài liệu trong SaaS nhiều tenant

Giả sử hệ thống có:

- Tenant A, tenant B.
- Tài liệu `D1` thuộc tenant A, do user A sở hữu.
- User B là đồng nghiệp thuộc tenant A.
- User C thuộc tenant B.
- Quy tắc: chỉ người có quyền `document.share` trên `D1` mới được tạo grant; tài liệu phân loại `RESTRICTED` không được chia sẻ qua tính năng này; grant gắn đúng người nhận, action, tài liệu và thời hạn khi chính sách yêu cầu.

Tính năng có những đường xử lý:

1. Người dùng nhấn *Chia sẻ* ở UI.
2. API nhận `POST /documents/:id/shares`.
3. Backend xác minh danh tính và quyết định quyền trên `D1`.
4. Domain xác nhận trạng thái và phân loại cho phép tạo grant.
5. Database ghi grant và audit trong transaction.
6. Worker gửi thông báo từ sự kiện đã commit.
7. Người nhận tải tài liệu qua API hoặc link capability được cấp có chủ đích.

### Sơ đồ layer và đường truy cập

```mermaid
flowchart TD
    UI[UI / Client] --> GW[Edge / Gateway]
    GW --> API[API Controller]
    API --> UC[Application: ShareDocumentUseCase]
    UC --> PDP[Policy: actor + action + document]
    UC --> DOM[Domain: canShare / grant invariants]
    UC --> REPO[Repository interface]
    REPO --> DB[(DB: constraints / tenant scope)]
    UC --> OUT[(Transactional outbox)]
    OUT --> Q[Broker]
    Q --> W[Notification worker]
    W --> N[Email provider]
    UI --> DL[Download API]
    DL --> DP[Authorization for document.read]
    DP --> ST[(Private object storage)]
```

Không có mũi tên trực tiếp từ UI đến database. Nhưng **việc vẽ thiếu mũi tên không đủ**: cần kiểm tra IAM, đường storage trực tiếp, CLI, worker, GraphQL, cache và các service khác có thể ghi grant không.

## 5. Layer giao diện: hỗ trợ đúng, nhưng không tự quyết định quyền

UI có thể ẩn nút *Chia sẻ* cho user không có quyền; hiển thị lý do thao tác bị khóa; kiểm tra hạn dùng hoặc validate dữ liệu nhập để người dùng đỡ mắc lỗi.

**UI không phải nơi quyết định quyền cuối cùng** vì:

- Người dùng có thể gọi HTTP request trực tiếp, không dùng giao diện.
- Mã JavaScript và trạng thái client có thể bị sửa.
- Ứng dụng mobile hoặc client cũ có thể không dùng cùng logic UI.
- Người dùng có thể thay `tenantId`, `ownerId`, `isAdmin` trong payload.
- Trạng thái quyền và tài liệu có thể đổi sau khi UI tải dữ liệu.

Ví dụ sai về mặt thiết kế:

```ts
// Sai nếu server dựa vào UI để xác định quyền.
if (currentUser.role === "admin") {
  showButton("share-document");
}

// Server sau đó chỉ lưu request:
await grantRepository.insert(request.body);
```

Đúng hơn là **server luôn thực thi quyền** khi nhận hành động. UI chỉ là lớp trải nghiệm. Nếu UI cần biết capability để ẩn/hiện thao tác, server có thể cung cấp tập quyền hiển thị đã được tính có scope; tập quyền hiển thị đó **không thay** kiểm tra khi thực hiện request.

### Hợp đồng request rõ ràng

Ví dụ API chỉ cho client đề xuất người nhận và quyền cần cấp:

```json
{
  "recipientId": "user_B",
  "permission": "document.read",
  "expiresAt": "2026-12-31T12:00:00Z"
}
```

Không cho client tự điền các thuộc tính **có thẩm quyền** như `ownerId`, `tenantVerified`, `approvedBy` hoặc `policyAllow`. Những giá trị này phải được lấy từ nguồn đáng tin ở backend.

## 6. Edge và Gateway: bảo vệ cửa vào, không sở hữu toàn bộ nghiệp vụ

Gateway có thể đảm nhận:

1. Kết thúc TLS hoặc chuyển tiếp TLS theo kiến trúc.
2. Chặn loại kết nối, phương thức hoặc payload không hợp lệ ở mức tổng quát.
3. Kiểm soát rate limit, kích thước request, timeouts và một số dạng lạm dụng.
4. Xác minh access token ở mức phù hợp hoặc chuyển yêu cầu đến thành phần xác thực.
5. Định tuyến đến service được phép, bảo vệ đường admin bằng network policy khi cần.

Tuy nhiên, nếu gateway chỉ biết token của user có role `viewer`, nó thường **không biết D1 thuộc tenant nào, trạng thái phân loại ra sao hoặc người nhận có được chia sẻ không**.

### Anti-pattern: tin rằng có JWT là đã được phép

```text
Gateway:
  JWT signature valid -> forward request

Service:
  "Gateway đã auth rồi" -> grant document.share cho mọi documentId
```

Đây là chỗ nhầm **authentication** với **authorization trên tài nguyên**.

### Không tin header danh tính không được bảo vệ

Nếu gateway gắn header `X-Authenticated-User` cho backend, phải bảo đảm client không thể tự gửi header đó để giả danh. Thông thường cần **xóa/ghi đè header từ phía client**, giới hạn nguồn kết nối backend và bảo vệ danh tính giữa các thành phần.

Ngay cả vậy, service vẫn nên xác minh **hợp đồng tin cậy** của thông tin nhận được và quyền thực thi action. Một đường gọi bypass gateway, như message queue hoặc internal API, có thể có identity khác và yêu cầu enforcement riêng.

## 7. Identity layer: xác minh ai, không quyết định mọi hành động

Identity layer cung cấp **principal đã được xác minh** và những thuộc tính có nguồn tin cậy, ví dụ user ID, workload identity, session ID, tenant memberships hoặc token scopes.

Một hợp đồng nên biểu diễn rõ:

```ts
type VerifiedPrincipal = {
  id: string;
  kind: "user" | "workload";
  verified: true;
  memberships: ReadonlyArray<{ tenantId: string; role: string }>;
  tokenAudience?: string;
};

type TrustedRequestContext = {
  principal: VerifiedPrincipal;
  requestId: string;
  receivedAt: Date;
};
```

Đây là **kiểu minh họa**, không làm cho request tự trở nên đáng tin nếu code có thể tự tạo object `verified: true` từ body/header. Cần hạn chế nơi có quyền tạo `VerifiedPrincipal` trong codebase và dùng cơ chế xác thực thực tế ở entrypoint.

Xác thực token cần kiểm tra các thuộc tính phù hợp với loại token và hệ thống: chữ ký/thuật toán được cho phép, issuer, audience, thời hạn, cấu hình khóa và trạng thái phiên/thu hồi theo mô hình. Không được nhầm một token có chữ ký hợp lệ nhưng được cấp cho audience khác thành token dành cho service này.

### Ranh giới giữa identity và quyền nghiệp vụ

**Identity layer trả lời:** “caller là ai, các thuộc tính nào đã xác minh?”

**Application policy trả lời:** “caller này có quyền `document.share` trên `D1` với người nhận B trong trạng thái hiện tại không?”

Tách hai trách nhiệm này giúp tránh tình huống **role admin tổng quát** được hiểu như quyền vô hạn trên mọi tenant hoặc mọi loại dữ liệu.

## 8. Application layer: sở hữu use case và điểm thực thi quyền

**Application/use-case layer** là nơi phù hợp để điều phối hành động ở mức nghiệp vụ:

- Lấy principal đã xác minh.
- Xác định action và tài nguyên cần thao tác.
- Tải metadata tài nguyên từ nguồn có thẩm quyền theo phạm vi phù hợp.
- Gọi policy để kiểm tra object-level authorization.
- Điều phối domain rules, repository transaction, audit/outbox.
- Kiểm soát những tác dụng phụ được khởi tạo và trạng thái kết quả.
- Xác định cách báo lỗi cho entrypoint mà không tiết lộ thông tin không cần thiết.

Hợp đồng của use case không nên nhận tham số `isAuthorized: true` từ controller hoặc worker. Nó phải có khả năng **tự bảo vệ bất biến quyền** bằng các thành phần đáng tin.

### TypeScript pseudocode cho use case chia sẻ tài liệu

```ts
type ShareDocumentCommand = {
  documentId: string;
  recipientId: string;
  permission: "document.read";
  expiresAt: Date | null;
};

class ShareDocumentUseCase {
  constructor(
    private readonly transactions: TransactionManager,
    private readonly policy: SharingPolicy
  ) {}

  async execute(
    context: TrustedRequestContext,
    command: ShareDocumentCommand
  ): Promise<{ shareId: string }> {
    const actor = context.principal;

    return this.transactions.run(async (tx) => {
      // Metadata phải đến từ DB có thẩm quyền, không lấy từ body.
      const doc = await tx.documents.findForUpdate(command.documentId);
      if (!doc) throw new ResourceUnavailable();

      const recipient = await tx.users.find(command.recipientId);
      if (!recipient) throw new InvalidRecipient();

      const decision = await this.policy.evaluate({
        actor,
        action: "document.share",
        document: doc,
        recipient,
        permission: command.permission,
        expiresAt: command.expiresAt
      });
      if (decision !== "ALLOW") throw new AccessDenied();

      // Domain bảo vệ quy tắc trạng thái/phân loại.
      const grant = DocumentSharing.createGrant({
        document: doc,
        recipient,
        permission: command.permission,
        expiresAt: command.expiresAt,
        createdBy: actor.id
      });

      await tx.shares.insertUnique(grant);
      await tx.audit.append({
        actorId: actor.id,
        action: "document.share",
        resourceId: doc.id,
        decision: "ALLOW",
        requestId: context.requestId
      });
      await tx.outbox.append({
        type: "DocumentShared",
        shareId: grant.id,
        documentId: doc.id
      });
      return { shareId: grant.id };
    });
  }
}
```

**Giới hạn của ví dụ:** đây là pseudocode để diễn tả ranh giới trách nhiệm, không phải implementation hoàn chỉnh. Cần thiết kế xử lý lỗi transaction, permission của recipient, chính sách dữ liệu nhạy cảm, chống spam, idempotency và cách truyền context giữa runtime. Nếu policy cần gọi dịch vụ ngoài hoặc permission có thể bị thu hồi đồng thời, phải xác định tính nhất quán tại thời điểm ghi.

### Vì sao use case phải có quyền thay vì chỉ middleware?

Middleware có thể kiểm tra authentication và quyền thô như `documents.write`, nhưng **quyền chia sẻ D1 với user B** cần biết trạng thái D1, actor, recipient và chính sách tổ chức. Use case hoặc một thành phần authorization gần use case thường có đủ ngữ cảnh để kiểm tra điều đó.

Tuy nhiên, không có quy tắc “mọi quyền phải nằm trong một class use case”. Một hệ thống có thể dùng **PDP trung tâm** hoặc policy engine; điều kiện bắt buộc là **PEP tại đường thực thi không thể bị bỏ qua** và đầu vào cho quyết định là đáng tin.

## 9. Domain layer: bảo vệ bất biến nghiệp vụ

**Domain layer** sở hữu những quy tắc phải đúng **bất kể thao tác đến từ HTTP, CLI, worker hay scheduler**.

Ví dụ với chia sẻ tài liệu:

- Tài liệu bị phân loại `RESTRICTED` không được chia sẻ bằng tính năng này.
- Tài liệu đã `DELETED` hoặc `ARCHIVED_LOCKED` không được tạo grant mới.
- Grant chỉ được cấp cho action nằm trong tập hành động hỗ trợ.
- Không được tạo một grant hết hạn trước lúc bắt đầu.
- Không được cấp quyền mạnh hơn chính sách của loại tài liệu hoặc trạng thái hiện tại.

Pseudocode:

```ts
class DocumentSharing {
  static createGrant(input: {
    document: Document;
    recipient: User;
    permission: "document.read";
    expiresAt: Date | null;
    createdBy: string;
  }): ShareGrant {
    if (input.document.classification === "RESTRICTED") {
      throw new DomainRuleViolation("SHARING_FORBIDDEN");
    }
    if (input.document.status !== "ACTIVE") {
      throw new DomainRuleViolation("DOCUMENT_NOT_SHAREABLE");
    }
    if (input.expiresAt && input.expiresAt <= new Date()) {
      throw new DomainRuleViolation("EXPIRED_AT_CREATION");
    }
    return ShareGrant.create(input);
  }
}
```

Trong code production, nên truyền **đồng hồ được kiểm soát/inject** để test thời gian và xác định chính sách thời điểm nhất quán, thay vì gọi `new Date()` tùy ý.

### Domain invariant khác object-level authorization

Ví dụ:

- “User A có quyền chia sẻ D1?” là **authorization** phụ thuộc principal và quan hệ.
- “Tài liệu RESTRICTED không được chia sẻ qua chức năng này” là **bất biến nghiệp vụ** áp cho mọi actor trong use case tương ứng.
- “Grant không được tồn tại nếu document đã bị xóa” có thể cần cả quy tắc domain và ràng buộc lưu trữ.

Có trường hợp domain cần biết khái niệm *người phê duyệt*, *người tạo* hoặc *vai trò nghiệp vụ*. Điều đó không có nghĩa domain phải giải mã JWT, đọc HTTP cookie hay truy cập IAM. Thay vào đó, domain nhận các thông tin nghiệp vụ đã được kiểm chứng thông qua hợp đồng rõ.

### Đừng để domain bất lực trước đường gọi trực tiếp

Nếu repository công khai `insertShareGrant` cho mọi module và nhiều nơi gọi thẳng, một nhánh có thể bỏ `DocumentSharing.createGrant` và toàn bộ các bất biến.

Biện pháp có thể gồm:

- Chỉ expose operation cấp quyền qua module/application API đã bảo vệ.
- Giới hạn quyền truy cập repository nội bộ ở mức package/module.
- Dùng database constraint và quyền ghi có phạm vi như một lớp bổ sung.
- Kiểm thử các entrypoint thực tế, không chỉ unit test của domain class.
- Xem xét audit hoặc policy enforcement tại điểm lưu trữ đối với hành động rủi ro cao.

**Ranh giới code** và **ranh giới quyền runtime** cần phối hợp; private method trong TypeScript không thay thế quyền database.

## 10. Persistence layer: bảo vệ dữ liệu và trạng thái bền vững

Repository có nhiệm vụ truy vấn và ghi dữ liệu đúng cấu trúc, transaction và các ràng buộc lưu trữ. Nó có thể hỗ trợ authorization bằng cách chỉ trả dữ liệu trong phạm vi đã xác minh.

Những trách nhiệm thường gặp:

1. **Query scoping:** giới hạn `tenantId`, `documentId`, owner và các điều kiện phù hợp.
2. **Transaction:** bảo đảm các thay đổi liên quan có tính nhất quán phù hợp.
3. **Constraints:** unique, foreign key, check constraint, optimistic version.
4. **Database permissions:** role riêng, thao tác và bảng chỉ đủ cho nhiệm vụ.
5. **Data-layer policy:** RLS/column protections khi phù hợp, hiểu rõ các đường bypass.
6. **Không chuyển quyền từ payload thành sự thật:** resource metadata phải được lấy từ kho có thẩm quyền.

Ví dụ truy vấn giới hạn scope:

```sql
SELECT id, tenant_id, classification, status, version
FROM documents
WHERE id = $1
  AND tenant_id = $2;
```

Giá trị `$2` phải đến từ **tenant scope đã được xác minh**, không trực tiếp từ header không tin cậy.

### RLS có thể là phòng vệ chiều sâu

Một PostgreSQL policy có thể giới hạn các hàng theo tenant:

```sql
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;

CREATE POLICY document_tenant_select ON documents
FOR SELECT
USING (
  tenant_id::text = current_setting('app.tenant_id', true)
);
```

**Không áp dụng nguyên văn mà không đánh giá.** Ví dụ chỉ minh họa `SELECT`. Hệ thống thật cần xác định policy cho `INSERT`, `UPDATE`, `DELETE`, `WITH CHECK` và quyền của database role; đặc biệt tránh dùng superuser/`BYPASSRLS` cho đường ứng dụng thông thường.

Nếu connection pool tái sử dụng kết nối, phải bảo vệ cách đặt/khôi phục tenant context giữa transaction. Nếu workload bị chiếm có thể đặt `app.tenant_id` thành bất kỳ tenant nào, RLS dựa trên biến do chính workload cung cấp **không thể một mình chặn toàn bộ nguy cơ**.

### Database không thể thay thế toàn bộ application policy

Database có thể biết hàng thuộc tenant A, nhưng không nhất thiết biết **user A đang chia sẻ D1 với ai, ticket phê duyệt nào đang hiệu lực hoặc dữ liệu có được xuất dạng CSV hay không**. Vì vậy tránh hai cực đoan:

- “Đã kiểm tra ở application thì không cần giới hạn DB.”
- “Có RLS thì application không cần authorization nghiệp vụ.”

Hai lớp có khả năng chặn các loại bypass khác nhau.

## 11. Infrastructure layer: kiểm soát kết nối và quyền kỹ thuật

Infrastructure layer thường triển khai:

- Workload identity và giới hạn IAM.
- Kênh kết nối có TLS/mTLS khi phù hợp.
- API Gateway, ingress/egress, firewall và service discovery.
- Quyền publish/consume trên broker.
- Database credential và secret rotation.
- Object storage bucket/prefix và access policies.
- Lịch chạy, deployment, queue retry, timeouts và observability.
- Quyền control plane và CI/CD.

Điểm khác biệt:

**Infrastructure kiểm soát khả năng kết nối và thực thi kỹ thuật.** Nó có thể chặn user worker truy cập privileged queue hoặc một service kết nối DB không cần thiết.

**Application/domain kiểm soát khả năng thực hiện hành động nghiệp vụ.** Một service được phép kết nối payments API vẫn không tự được quyền hoàn tiền cho mọi giao dịch.

### Ma trận ví dụ

| Workload | Kết nối/quyền nên có | Không nên có |
| --- | --- | --- |
| `documents-api` | Đọc metadata tài liệu, ghi grant trong DB đúng phạm vi, publish outbox | Đọc private key của hệ thanh toán |
| `notification-worker` | Consume `DocumentShared`, lấy thông tin tối thiểu để gửi email | Tạo grant, xóa tài liệu, đọc toàn bộ nội dung tài liệu |
| `download-api` | Kiểm tra `document.read` và cấp luồng tải hợp lệ | Cấp public URL không thời hạn |
| `admin-deploy` | Triển khai phần quản trị theo quy trình | Tự sửa IAM tất cả tenant nếu không cần |
| `user-web` | Gọi documents API | Đọc trực tiếp database hoặc secret store |

**Cảnh báo:** tách các layer thành service nhưng dùng cùng service account admin và cho các service gọi chéo không hạn chế sẽ làm yếu hiệu quả phân tách. **Cần enforcement thật**, không chỉ phân chia thư mục hoặc container.

## 12. Những lỗi xuyên layer thường gặp

### 12.1. Authorization chỉ ở controller

```ts
// Sai về kiến trúc khi application service được gọi từ nơi khác.
router.post("/documents/:id/shares", requireAdmin, async (req) => {
  return shareRepository.insert(req.body);
});
```

Controller có kiểm tra role nhưng không kiểm tra quyền trên document cụ thể. Worker hoặc CLI gọi repository trực tiếp có thể bỏ qua cả role check. Đường đúng là mọi entrypoint đi qua **use case/policy được bảo vệ**, còn data layer giới hạn quyền phù hợp.

### 12.2. Domain xử lý HTTP/JWT

```ts
// Mùi thiết kế: domain phụ thuộc framework/transport.
class Document {
  share(httpRequest) {
    const jwt = httpRequest.headers.authorization;
    // ...
  }
}
```

Domain khó kiểm thử ngoài HTTP và dễ bỏ xử lý worker. Domain nên nhận **thông tin nghiệp vụ**, application/identity layer cung cấp principal và policy decision đáng tin.

### 12.3. Repository chứa toàn bộ quyền theo người dùng

Nếu repository vừa parse token, vừa gọi email, vừa quyết định ai được chia sẻ, code khó thay đổi và khó chứng minh các bất biến. Repository nên quản lý **truy xuất và ràng buộc lưu trữ**; service/policy quản lý **authorization nghiệp vụ**. Đôi khi data-access guard là cần thiết, nhưng nên có hợp đồng rõ thay vì logic phân quyền phân tán không thể review.

### 12.4. Bỏ domain invariant vì “UI đã chặn”

Nút bị khóa không ngăn API hoặc job sửa trạng thái. Bất biến quan trọng phải được bảo vệ ở phía server và tại điểm ghi, tùy yêu cầu nhất quán.

### 12.5. Cùng một kiểm tra được sao chép không nhất quán

HTTP dùng `role === 'admin'`, worker dùng `scope.includes('write')`, GraphQL dùng `ownerId === user.id`. Mỗi đường có thể cấp quyền khác nhau. Cần **một hợp đồng quyết định chung** và PEP ở các entrypoint, nhưng không xóa các kiểm soát độc lập ở data/infrastructure.

### 12.6. Lớp hạ tầng quá đặc quyền

Một job báo cáo chỉ cần đọc view tổng hợp nhưng được dùng credential DB superuser; bug ở application có thể truy xuất mọi bảng. Layer logic đẹp không thay được least privilege tại runtime.

### 12.7. Exception bị biến thành allow

Nếu policy engine timeout, service dùng `catch { return true; }` để “tránh downtime”. Đây là fail-open. Hợp đồng lỗi cần phân biệt **không có quyền** và **không xác minh được quyền**, nhưng không được tự cấp quyền trong cả hai trường hợp.

## 13. “Không bypass” khi có nhiều entrypoint

Trong kiến trúc thực tế, cùng một use case có thể được kích hoạt qua:

- HTTP REST/GraphQL.
- Command line hoặc admin console.
- Event handler và message queue.
- Scheduled job.
- Webhook đối tác.
- Migration/batch và đường khôi phục.

Vì vậy **entrypoint không đồng nghĩa với nơi duy nhất chứa security logic**.

### Sơ đồ đúng về ý tưởng

```mermaid
flowchart TD
    REST[REST Controller] --> UC[Share Document Use Case]
    GQL[GraphQL Resolver] --> UC
    CLI[Admin CLI được bảo vệ] --> UC
    EVENT[Worker có identity riêng] --> UC
    UC --> P[Policy + Domain]
    P --> TX[Transaction / Repository]
    TX --> DB[(Scoped data)]
    DIRECT[Truy cập trực tiếp không được phép] -. X .-> DB
```

Không nhất thiết mọi worker gọi đúng một method nếu nhiệm vụ khác nhau. Nhưng các đường thực hiện **cùng hành động nhạy cảm** phải duy trì cùng bất biến và quyền, có thể bằng use case chung hoặc PEP tương đương.

**Không được tin rằng một event từ queue đã được API xác thực.** Worker cần xác minh producer/job record, principal/scope, hạn dùng và quy tắc quyền tại thời điểm thực thi theo thiết kế. Broker ACL là lớp bổ sung, không thay authorization trên resource.

### Khi có thao tác hệ thống riêng

Một scheduler tự động thu hồi grant hết hạn không nhất thiết phải giả làm user từng tạo grant. Nó có thể là **system-owned use case** với workload identity, phạm vi dữ liệu và quyền rõ. Tuy nhiên, job đó không được dùng như “API ẩn” để người dùng tự gửi lệnh thu hồi grant của bất kỳ ai.

## 14. Validation theo layer: không phải lặp lại vô nghĩa

Từ “validation” có thể chỉ các yêu cầu rất khác nhau. Phân trách nhiệm sẽ giúp tránh khoảng trống và sao chép.

| Vị trí | Kiểu kiểm tra | Ví dụ |
| --- | --- | --- |
| UI | Hỗ trợ trải nghiệm | Định dạng email người nhận |
| Edge | Protocol và giới hạn tài nguyên | Method, kích thước body, rate limit |
| API/controller | Parse và schema | `documentId` hợp lệ, `permission` thuộc enum hỗ trợ |
| Identity | Tính xác thực của principal | Token hợp lệ, đúng audience |
| Application policy | Quyền trên hành động/tài nguyên | Actor có `document.share` trên D1? |
| Domain | Bất biến nghiệp vụ | Không chia sẻ document `RESTRICTED` |
| Repository/DB | Tính nhất quán dữ liệu | Unique share, foreign key, version, tenant filter |
| Integration | Hợp đồng đối tác và quyền kết nối | Destination được phép, chữ ký webhook, credential scope |

Một chuỗi có định dạng đúng **chưa chắc được quyền sử dụng**. Một user có quyền chia sẻ một document **chưa chắc được chia sẻ document thuộc lớp dữ liệu cấm**. Một bản ghi thỏa domain invariant **chưa chắc được phép ghi bởi một DB role bất kỳ**.

### Cần xác minh tại thời điểm sử dụng

Kiểm tra trạng thái document lúc đọc mà không bảo vệ việc ghi đồng thời có thể tạo **TOCTOU (time-of-check to time-of-use)**. Với mutation quan trọng, nên dùng transaction/locking, version hoặc update có điều kiện phù hợp. Nếu có side effect bên ngoài DB, cần chiến lược idempotency/đối soát, không mặc định transaction SQL bao phủ email hoặc thanh toán.

## 15. Thiết kế hợp đồng rõ giữa các layer

Một hợp đồng tốt xác định **dữ liệu vào, dữ liệu ra, lỗi, nguồn tin cậy và side effect**.

Ví dụ:

```text
Use case:
  ShareDocument(actor: VerifiedPrincipal,
                documentId,
                recipientId,
                permission,
                expiresAt)
    -> ShareId | AccessDenied | DomainViolation | OperationalError

Preconditions:
  - actor được xác minh qua entrypoint tin cậy
  - document và recipient được lấy từ nguồn có thẩm quyền
  - policy cho phép actor thực hiện document.share trên document
  - document và scope cho phép tạo grant

Postconditions nếu thành công:
  - một grant hợp lệ được lưu
  - phiên bản/trạng thái liên quan nhất quán
  - audit và outbox record được commit đúng hợp đồng

Postconditions nếu bị từ chối:
  - không có grant hoặc thông báo chia sẻ trái quyền được tạo

Failure policy:
  - không có ALLOW => không thực thi
  - timeout policy hoặc nguồn dữ liệu => lỗi vận hành an toàn
```

**Hợp đồng phải mô tả nơi quyền được thực thi**, không chỉ là signature của function.

### Dependency direction và dependency inversion

Một sơ đồ phụ thuộc mã nguồn có thể là:

```mermaid
flowchart LR
    CTRL[Controller / Adapter] --> UC[Application Use Case]
    UC --> DOM[Domain Model]
    UC --> IF[Repository / Policy Ports]
    ADAPTER[DB / IAM Adapters] --> IF
    ADAPTER --> DOM
```

Ý nghĩa: application/domain phụ thuộc vào **hợp đồng/abstraction**, không phụ thuộc trực tiếp framework HTTP hoặc DB driver. Adapter hạ tầng triển khai port phù hợp.

Nhưng **dependency inversion không tự là ranh giới bảo mật**. Nếu adapter có quyền đọc mọi tenant và caller được tự tạo `VerifiedPrincipal`, design vẫn có thể bị bypass. Cần bảo vệ việc tạo principal, giới hạn capability, policy enforcement và quyền runtime.

## 16. Phân vai mã nguồn: tái sử dụng mà không làm mất kiểm soát

Một câu hỏi thực tế: *Nên đặt security middleware/policy/validator ở shared library hay nhân bản cho từng module?*

Hướng thực hành:

- Tái sử dụng **logic thuần đã được kiểm chứng**: xác minh token, chuẩn hóa lỗi, kiểm tra schema, hàm chính sách dùng chung, tạo correlation ID.
- Đặt **quyết định có ngữ cảnh nghiệp vụ** gần use case/tài nguyên: quyền trên D1, trạng thái document, người nhận, hạn dùng.
- Giữ **PEP tại mỗi đường thực thi** cần bảo vệ, không vì có một PDP chung mà cho mọi caller được bypass.
- Tránh một `SecurityUtils.isAdmin()` kiểm tra global role được gọi ở mọi nơi như giấy phép vạn năng.
- Tránh “thư viện chung” mang credential của nhiều service hoặc trạng thái session đa tenant.
- Xem xét version policy và kiểm thử tương thích nếu nhiều service triển khai độc lập.

Đây là điểm cần cân bằng:

**Economy of mechanism** khuyến khích cơ chế đơn giản, ít logic trùng lặp.

**Least common mechanism** cảnh báo dùng chung quá nhiều **trạng thái, quyền và tài nguyên đặc quyền** giữa những chủ thể không nên ảnh hưởng lẫn nhau.

Có thể **dùng chung policy code**, nhưng cấp identity/DB role/broker ACL riêng và bảo vệ các điểm thực thi.

## 17. Luồng bất đồng bộ: ranh giới chịu trách nhiệm có thay đổi

Khi API ghi outbox và worker gửi email, có ít nhất ba trách nhiệm:

1. **Application tạo sự kiện đúng sau một hành động được phép.**
2. **Worker xác thực nguồn công việc, chỉ làm nhiệm vụ được cấp và xử lý retry an toàn.**
3. **Integration gửi dữ liệu đúng người nhận, không lộ thêm thông tin nhạy cảm.**

Ví dụ anti-pattern:

```ts
// Sai: worker lấy quyền từ cờ payload.
async function onDocumentShared(event) {
  if (event.isTrusted === true) {
    const doc = await documents.findAnyTenant(event.documentId);
    await email.send(event.email, doc.fullContent);
  }
}
```

Worker tin `isTrusted` và `email` mà không có ràng buộc từ nguồn dữ liệu có thẩm quyền; đồng thời gửi **toàn bộ nội dung tài liệu** dù nghiệp vụ có thể chỉ cần email thông báo.

Thiết kế tốt hơn:

- Event chứa `shareId` hoặc `jobId` và metadata tối thiểu.
- Worker được xác thực bởi broker/workload identity và chỉ có quyền đọc những bảng/thông tin cần cho email.
- Worker xác minh grant hoặc job còn hợp lệ theo contract, người nhận thực tế được xác định từ dữ liệu đã lưu.
- Nội dung email không chứa dữ liệu nhạy cảm nếu người nhận chỉ cần đường vào ứng dụng để tự xác thực và kiểm tra quyền.
- Retry, deduplication và audit bảo đảm không gửi nhầm/lặp ngoài ý muốn.
- Link tải nếu được gửi phải có mô hình authorization/capability và thời hạn phù hợp, không dựa vào việc URL khó đoán.

**Chuyển công việc sang async không chuyển hết trách nhiệm bảo mật sang API ban đầu.** Worker có ranh giới tin cậy và điểm thực thi riêng.

## 18. Download và object storage: layer dữ liệu có thể bị gọi trực tiếp

Nếu controller bảo vệ `GET /documents/D1` nhưng object trong bucket được public theo khóa `documents/D1.pdf`, kẻ tấn công có thể tải file mà không đi qua application.

Đây là ví dụ **đường bypass lớp ứng dụng**. Giải pháp phụ thuộc mô hình:

- Giữ bucket private, chỉ workload được phép truy cập.
- Download API xác thực và kiểm tra `document.read` theo object trước khi stream.
- Hoặc cấp **signed URL/capability token** có scope nhỏ, thời hạn phù hợp và cơ chế thu hồi/kiểm soát theo mức nhạy cảm.
- Không log token/link nhạy cảm ở nơi truy cập rộng; cẩn trọng referrer, history và cache.
- Đánh giá CDN, thumbnail, preview, export và backup như các đường dữ liệu riêng.

Một signed URL là **bearer capability**: ai có nó có thể dùng trong phạm vi và thời hạn đã cấp, không nhất thiết gọi lại authz ở mỗi lần tải. Đây là quyết định kiến trúc phải được mô tả rõ; không được ngầm suy ra “thu hồi role user ở application thì mọi URL cũ lập tức vô hiệu”.

## 19. Error handling: layer nào quyết định lỗi bảo mật?

Một lỗi có thể đi qua nhiều layer, nhưng **không nên biến lỗi kỹ thuật thành cho phép**.

| Tình huống | Tầng phát hiện | Trách nhiệm chính | Hành vi an toàn |
| --- | --- | --- | --- |
| Token sai audience | Identity/gateway | Từ chối xác thực | Không chuyển request thành authenticated |
| Không có quyền `document.share` | Application policy | Từ chối thao tác | Không tạo grant/side effect |
| Document `RESTRICTED` | Domain | Giữ bất biến | Không tạo grant bất kể role |
| Version tài liệu đã đổi | Repository/domain | Phát hiện conflict | Không ghi theo trạng thái cũ |
| DB timeout | Persistence | Báo lỗi kỹ thuật | Không khẳng định thao tác thành công |
| Outbox publish lỗi | Integration | Retry theo trạng thái đã commit | Không tự gửi lại gây side effect sai |
| Policy engine không phản hồi | Application/PEP | Xử lý không xác định quyền | Không quy đổi thành `ALLOW` |
| URL object storage sai quyền | Infrastructure/storage | Chặn truy cập | Không trả dữ liệu từ đường phụ |

### Phản hồi cho client khác log vận hành

API có thể trả `401`, `403`, `404`, `409` hoặc `5xx` tùy hợp đồng; không nên lộ stack trace, SQL, secret hay xác nhận sự tồn tại của tài liệu ngoài quyền khi chính sách không cho phép.

Ở bên trong, log cần đủ để điều tra: `requestId`, actor/service identity, action, resource scope, policy version hoặc mã quyết định, outcome. **Không ghi credential hoặc dữ liệu nhạy cảm không cần thiết**. Việc làm lỗi “trông như 404” không thay thế kiểm tra quyền thực sự.

## 20. Kiểm thử theo layer và kiểm thử xuyên layer

Một bộ unit test cho `SharingPolicy` có thể đúng, nhưng hệ thống vẫn lộ dữ liệu nếu GraphQL resolver đi thẳng repository. Vì vậy cần cả **kiểm thử cô lập** và **kiểm thử đường end-to-end**.

### 20.1. Unit test theo trách nhiệm

| Layer | Test quan trọng |
| --- | --- |
| UI | Quyền hiển thị đúng, không render thông tin không cần |
| API | Input schema, mapping lỗi, không nhận thuộc tính quyền tự khai |
| Identity | Token sai signature/audience/expiry bị từ chối |
| Application | Actor đúng/sai tenant, action, object, grant và trạng thái |
| Domain | Document RESTRICTED/DELETED không được chia sẻ |
| Repository | Tenant scope, version, constraint và transaction |
| Worker | Message giả, job hết hạn, retry và deduplication |
| Storage | Tệp riêng tư, quyền tải và TTL capability |
| Infrastructure | Broker ACL, IAM/DB role, network policy và quyền CI |

### 20.2. Ma trận test xuyên layer

| Tình huống | Hành vi mong đợi |
| --- | --- |
| User A chia sẻ D1 đúng quyền với B | Grant và audit được ghi, notification hợp lệ |
| User A biết ID D2 thuộc tenant B | Không tạo grant hoặc lộ dữ liệu D2 |
| User A tự gửi `isAdmin: true` | Server bỏ qua, không cấp quyền admin |
| User có `document.read` nhưng không có `document.share` | Không được tạo grant |
| Admin tenant A chia sẻ document tenant B | Từ chối nếu không có ủy quyền đúng phạm vi |
| Document đổi sang `RESTRICTED` giữa đọc và ghi | Không tạo grant trái bất biến |
| GraphQL resolver gọi use case với D2 | Từ chối theo cùng chính sách với REST |
| Worker nhận message giả `DocumentShared` | Không gửi dữ liệu/link trái quyền |
| User tải trực tiếp object key không có token/quyền | Storage không cấp dữ liệu |
| Signed URL hết hạn | Không còn quyền tải theo hợp đồng |
| Database role của notification worker thử ghi grant | DB/IAM từ chối |
| Policy service timeout | Không tạo grant, ghi lỗi phù hợp |
| Một event nhận hai lần | Không tạo hiệu ứng trùng không mong muốn |
| Một lỗi tại layer ứng dụng | DB/storage vẫn giới hạn tác động bằng role/policy riêng |

### 20.3. Gherkin minh họa

```gherkin
Scenario: UI không quyết định quyền
  Given người dùng A không có quyền document.share trên tài liệu D1
  When A gọi trực tiếp POST /documents/D1/shares
  Then backend từ chối
  And không có grant hoặc notification trái quyền

Scenario: Domain giữ bất biến khi gọi từ entrypoint khác
  Given tài liệu D2 có classification RESTRICTED
  And job nội bộ cố tạo share cho D2
  When use case tạo grant được gọi từ worker
  Then domain từ chối
  And database không lưu grant mới

Scenario: API hợp lệ không cho tải dữ liệu ngoài phạm vi
  Given A có quyền đọc tài liệu D1 thuộc tenant A
  And D3 thuộc tenant B
  When A yêu cầu GET /documents/D3/download
  Then không có nội dung hoặc capability tải D3 được phát hành

Scenario: Database role giới hạn trách nhiệm
  Given notification-worker chỉ cần gửi thông báo
  When worker dùng credential của mình để INSERT share grant
  Then database từ chối thao tác

Scenario: Lỗi policy không mở quyền
  Given policy service không trả kết quả xác minh được
  When A yêu cầu chia sẻ tài liệu
  Then hệ thống không tạo grant
  And ghi nhận lỗi vận hành phù hợp
```

**Tiêu chí quan trọng:** với thao tác bị từ chối, hãy kiểm tra **không có side effect** tại DB, queue, email, storage hoặc hệ thống ngoài. Chỉ kiểm tra HTTP status là chưa đủ; đôi khi endpoint đã tạo job rồi mới trả `403`.

## 21. Review security architecture: phát hiện lệch trách nhiệm

Trong review trước triển khai, có thể duyệt từng đường truy cập qua các câu hỏi:

1. **Entry point:** request/message đến từ đâu, đã xác minh nguồn chưa?
2. **Actor:** principal nào thực sự được xác thực, ai được phép tạo `VerifiedPrincipal`?
3. **Action:** hành động nghiệp vụ cụ thể là gì, có bị gộp sai với quyền chung `admin` không?
4. **Resource:** object/tenant nào được tác động, nguồn metadata có đáng tin không?
5. **Policy:** PEP ở đâu; nếu entrypoint khác được thêm, nó có còn thực thi quyền không?
6. **Domain invariant:** điều kiện nào phải đúng bất kể caller, và ở đâu bảo vệ?
7. **Persistence:** truy vấn và ghi có scope/version/transaction, DB role có quyền rộng quá không?
8. **Async:** job/event có giữ scope và kiểm tra lại tại điểm thực thi không?
9. **Storage:** dữ liệu cuối cùng có đường tải trực tiếp nào bỏ qua API không?
10. **Failure:** khi thiếu quyền, lỗi policy hoặc lỗi hạ tầng, có xảy ra side effect trái phép không?
11. **Control plane:** ai được sửa policy, role, route hoặc source code của các lớp bảo vệ?
12. **Evidence:** test nào chứng minh đường hợp lệ và đường bị cấm ở mỗi điểm?

Không nên dùng câu “đã có middleware” như bằng chứng kết luận. Cần chỉ rõ **middleware kiểm tra cái gì, dựa trên nguồn nào và có những đường nào không đi qua nó**.

## 22. ADR mẫu: ranh giới trách nhiệm cho chia sẻ tài liệu

```text
Decision: Bảo vệ tính năng Document Sharing bằng các layer rõ trách nhiệm

Context:
  SaaS nhiều tenant có REST, GraphQL và worker;
  document có classification, owner và ACL;
  kết quả chia sẻ có notification và attachment storage.

Security invariants:
  - Không actor nào chia sẻ document ngoài quyền.
  - Document RESTRICTED không được chia sẻ qua chức năng này.
  - Không có grant được tạo trước khi quyền và bất biến hợp lệ.
  - Không có đường tải document ngoài quyền/capability hợp lệ.

Decision:
  - UI chỉ hỗ trợ trải nghiệm; không là trust boundary.
  - Gateway xác minh request/token mức tổng quát; không thay object authz.
  - Application use case sở hữu PEP trên document.share.
  - Domain bảo vệ trạng thái và classification.
  - Repository dùng transaction, tenant scope, constraint.
  - Broker/worker có identity riêng và xác minh job/event.
  - Private storage có authz hoặc capability TTL phù hợp.
  - DB/IAM giới hạn quyền từng workload.
  - Audit/outbox gắn transaction hoặc hợp đồng nhất quán rõ.

Alternatives:
  A. Đặt toàn bộ logic trong controller.
  B. Đặt mọi quyền trong một database stored procedure.
  C. Dùng use case + policy + domain + data/infrastructure defense.

Chosen:
  C, do có nhiều entrypoint và cần tách ngữ nghĩa quyền,
  bất biến nghiệp vụ, ràng buộc lưu trữ và runtime.

Tradeoffs:
  Thêm interface, policy contract và test xuyên layer;
  đổi lại giảm bypass và tăng khả năng xác định nguyên nhân lỗi.

Acceptance tests:
  Sai tenant/action, document RESTRICTED, worker event giả,
  policy timeout, direct storage read, version conflict;
  luồng hợp lệ vẫn hoạt động.
```

Đây là một ADR minh họa. Với hệ thống nhỏ, các lớp có thể cùng process và cùng repository codebase; với hệ thống lớn, chúng có thể triển khai phân tán. **Tiêu chí là ranh giới có hiệu lực và kiểm chứng được**, không phải số lượng service.

## 23. Khi nào nên gộp hoặc tách layer?

Quá nhiều layer có thể làm hệ thống khó hiểu, tăng độ trễ và tạo nhiều đường trạng thái. Quá ít layer có thể khiến authorization, nghiệp vụ và hạ tầng trộn lẫn, khó xác minh.

### Nên giữ trong cùng process khi

- Hợp đồng giữa module rõ ràng và không cần cách ly runtime độc lập.
- Quyền của workload có thể giới hạn phù hợp.
- Dữ liệu và consistency cần transaction đơn giản.
- Chia process không giảm đáng kể blast radius nhưng làm tăng độ phức tạp phân tán.

### Nên cân nhắc tách runtime/identity khi

- Một module xử lý input không đáng tin hoặc mã plugin có nguy cơ cao.
- Một chức năng có quyền truy cập dữ liệu/secret đặc biệt nhạy cảm.
- User plane và admin plane có mức quyền hoặc nhu cầu giám sát rất khác nhau.
- Lỗi một workload có thể làm ảnh hưởng nghiêm trọng đến hệ thống khác.
- Yêu cầu tuân thủ, isolation hoặc vận hành độc lập đòi ranh giới mạnh hơn.

**Không nên nhầm tách source code với tách quyền.** Hai service khác nhau nhưng cùng role `db_admin` và cùng quyền sửa policy vẫn có blast radius rộng.

### Đánh đổi tham khảo

| Quyết định | Lợi ích | Rủi ro/chi phí |
| --- | --- | --- |
| Dùng chung policy library | Logic nhất quán, giảm duplication | Cần quản lý version và ngữ nghĩa chính sách |
| Use case rõ ràng | Tạo điểm bảo vệ tái sử dụng cho entrypoint | Thêm abstraction và kiểm thử |
| Mọi logic trong controller | Ít lớp ban đầu | Khó tái sử dụng, worker/GraphQL dễ bypass |
| Tách privileged worker | Thu hẹp quyền giữa mức tin cậy | Thêm deployment và IAM/queue cần duy trì |
| Data-layer constraint và RLS | Giới hạn hậu quả lỗi application | Cấu hình role/context/transaction phức tạp hơn |
| DB/account riêng theo rủi ro | Cô lập dữ liệu/secret mạnh hơn | Migration, backup và vận hành tăng |

## 24. Các anti-pattern cần tránh

**“Phân lớp nghĩa là giao việc bảo mật cho lớp thấp nhất.”** Database không thể tự hiểu mọi điều kiện phê duyệt nghiệp vụ; application vẫn cần object-level authorization.

**“Gateway đã có JWT check nên service nội bộ tin mọi request.”** Authentication không thay quyền trên action/resource; request nội bộ có thể bị giả mạo hoặc đi từ workload bị chiếm.

**“Domain không cần kiểm tra vì controller đã validate.”** Bất biến nghiệp vụ phải được giữ khi use case có thêm caller mới, không phụ thuộc UI hoặc HTTP.

**“Có nhiều lớp kiểm tra là luôn thừa.”** Một kiểm tra quyền theo object ở service và quyền DB tối thiểu chặn các kiểu lỗi khác nhau; đó có thể là phòng vệ chiều sâu hợp lệ.

**“Tách source folder thành modules tự động là isolation.”** Nếu mọi module có thể truy cập repository/write method và cùng dùng một credential admin, việc phân folder chưa ngăn bypass.

**“Cứ đặt `isAdmin` trong request context là domain có thể tin.”** Nếu context được tạo từ header/body chưa xác minh, sự phân lớp che giấu việc tin sai nguồn dữ liệu.

**“Layer bên trong không bao giờ gọi layer khác.”** Quy tắc phụ thuộc phải phục vụ tính đúng và khả năng kiểm thử, không biến thành giáo điều; dùng abstraction rõ để xử lý nhu cầu mà không làm xói mòn enforcement.

**“Khi policy service lỗi, cho phép để hệ thống tiếp tục.”** Thao tác cần quyền phải fail securely, đồng thời trả lỗi vận hành phù hợp và hỗ trợ retry/giám sát.

**“Service-to-service mTLS giải quyết mọi quyền.”** mTLS xác thực peer nhưng không tự cho phép thanh toán, xóa object hoặc cấp role trên tenant bất kỳ.

**“Test unit layer nào cũng pass nên end-to-end an toàn.”** Một bypass tại cache, worker, object storage hoặc GraphQL có thể tồn tại dù các unit test đều xanh.

## 25. Tình huống thực hành

### Tình huống A — Controller kiểm tra quyền, worker bỏ qua

REST API đã kiểm tra `document.share` rồi enqueue job. Worker nhận `documentId` và `recipientId`, đọc DB bằng role rộng và ghi share trực tiếp.

*Yêu cầu:* xác định nơi phát sinh bypass và đề xuất hợp đồng use case/worker, job store, quyền DB và chính sách thời điểm thực thi.

*Gợi ý:* việc job được tạo ở API không tự chứng minh trạng thái quyền hiện tại; message không phải credential.

### Tình huống B — Domain dùng HTTP request

Một class `Invoice` nhận `req.headers` để quyết định người gọi có phải admin không.

*Yêu cầu:* nêu vấn đề coupling và cách đưa principal/policy vào application, giữ bất biến trong domain mà không phụ thuộc framework.

### Tình huống C — Có RLS, nhưng vẫn lộ tenant

Ứng dụng có RLS theo session variable `app.tenant_id`. API đọc tenant từ header do client tự gửi và đặt vào DB connection.

*Yêu cầu:* xác định nguồn tin cậy sai, vai trò identity/application/persistence và cách kiểm thử connection pooling hoặc quyền bypass.

### Tình huống D — URL tải file trực tiếp

API kiểm tra `document.read` nhưng response chứa public object URL mà không có hạn dùng.

*Yêu cầu:* phân tích điểm đường dữ liệu rời application layer, lựa chọn private storage/stream hoặc capability URL có scope/TTL và rủi ro còn lại.

### Tình huống E — Policy ở cả ba nơi

Gateway kiểm tra `role=manager`, application kiểm tra `project.ownerId`, database chỉ dùng tenant scope. Worker xuất dữ liệu chỉ kiểm tra `role=manager`.

*Yêu cầu:* viết một hợp đồng phân quyền thống nhất và chỉ rõ mỗi lớp làm gì; tránh vừa thiếu kiểm tra ở worker vừa bỏ phòng vệ tầng dữ liệu.

### Tình huống F — Quy trình phê duyệt và race condition

Ứng dụng kiểm tra một giao dịch ở trạng thái `DRAFT`, sau đó một request khác chuyển giao dịch sang `FINALIZED`, nhưng transaction đầu vẫn ghi dữ liệu.

*Yêu cầu:* phân biệt quyết định authorization, domain invariant và tính nhất quán ở persistence. Đề xuất version/conditional mutation.

### Tình huống G — Admin console là layer riêng

Đội phát triển cho rằng việc admin có giao diện và service riêng là đủ, dù user service có quyền truy cập admin DB và có thể tạo admin job.

*Yêu cầu:* phân biệt module/layer logic với trust boundary thật; đánh giá IAM, broker ACL, DB role, secret và quyền control plane.

## 26. Checklist review ranh giới layer trước triển khai

1. Đã có sơ đồ **entrypoint → identity → policy → domain → persistence → integration** cho từng action nhạy cảm chưa?
2. Mỗi layer có **trách nhiệm chính, đầu vào, đầu ra, lỗi và side effect** được mô tả không?
3. Những trust boundary thật có được đánh dấu riêng với layer/module logic không?
4. UI có bị hiểu nhầm là nơi thực thi quyền cuối cùng không?
5. Gateway kiểm tra gì; service có đang nhầm “token hợp lệ” với “được phép trên object” không?
6. Principal/tenant/role có được lấy từ nguồn đã xác minh, không từ body/header không tin cậy không?
7. Authorization cho **actor + action + resource + context** được thực thi ở đâu và có thể bị bypass không?
8. Domain invariant quan trọng có được bảo vệ bất kể request đến từ REST, GraphQL, worker hay CLI không?
9. Repository có cho caller ngoài module ghi trực tiếp trạng thái trái hợp đồng không?
10. Query và mutation có tenant scope, constraint, version/transaction khi cần không?
11. Credential DB, IAM và storage có được giới hạn theo nhiệm vụ của workload không?
12. RLS hoặc policy data-layer nếu có đã được kiểm tra role, context và pooling chưa?
13. Queue/worker/webhook có xác minh source/job/authorization và tránh replay/side effect trùng không?
14. Cache, file tải, CDN, export và object storage có đường bỏ qua API không?
15. Những layer cùng dùng policy có cùng ngữ nghĩa, version và không tạo ngoại lệ ngầm không?
16. Khi policy lỗi, hệ thống có **không tự cấp quyền**, đồng thời báo lỗi vận hành phù hợp không?
17. Log/audit có đủ dấu vết nhưng không làm lộ token hoặc dữ liệu nhạy cảm không?
18. Control plane/CI/CD có quyền sửa policy/identity hoặc deployment vượt phạm vi không?
19. Có test unit theo trách nhiệm và **test end-to-end các đường bypass** chưa?
20. Test từ chối có xác minh **không phát sinh tác dụng phụ trái quyền** ở DB, queue và storage không?
21. Có ADR giải thích vì sao gộp/tách layer, nguy cơ giảm được và chi phí thêm không?
22. Chủ sở hữu của mỗi lớp/kiểm soát có được xác định để quản lý thay đổi lâu dài không?

## Ghi nhớ

- **Layer** phân trách nhiệm, **module** đóng gói năng lực, còn **trust boundary** là nơi phải xác minh dữ liệu/quyền theo mức tin cậy; chúng không tự đồng nghĩa.
- **Edge/identity** giải quyết các điều kiện cửa vào và xác thực, nhưng **application policy** cần kiểm tra quyền trên đúng hành động và đối tượng.
- **Domain** giữ bất biến nghiệp vụ, **persistence** giữ nhất quán và quyền dữ liệu, **infrastructure** giới hạn danh tính workload, kết nối, secret và side effect.
- **REST, GraphQL, worker, scheduler, CLI và storage** đều có thể trở thành entrypoint hoặc đường bypass; phải bảo vệ các bất biến ở mọi đường thực thi.
- **Modularity và layering** có giá trị bảo mật khi tạo hợp đồng rõ, dễ kiểm thử và phối hợp được với **least privilege, fail securely, defense in depth và non-bypassability**.
- Đánh giá hiệu quả không dựa vào số folder/service, mà dựa trên việc một thành phần bị xâm nhập hoặc một đường mới được thêm **có thể vượt các kiểm soát bắt buộc hay không**.

Khi review một quyết định kiến trúc, hãy hỏi: **“Nếu ngày mai thêm một worker hoặc GraphQL resolver không đi qua controller hiện tại, những bất biến bảo mật nào vẫn được thực thi, bởi layer nào và bằng chứng kiểm thử nào?”** Câu trả lời rõ ràng chính là dấu hiệu các ranh giới trách nhiệm đã được thiết kế đúng.
