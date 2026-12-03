# Review data exposure qua interface

Một nền tảng SaaS quản lý hợp đồng có endpoint GET /documents/{id}. Đội phát triển đã kiểm tra quyền theo tenant và chỉ trả tài liệu khi người dùng được phép xem. Sau một lần cập nhật ORM, đối tượng Document được bổ sung trường internalReviewNotes (ghi chú điều tra nội bộ), storageKey (đường dẫn file riêng tư) và signingProviderToken (token dành cho một integration). Controller vẫn trả trực tiếp entity bằng JSON; ba trường mới xuất hiện trong response mà không có thay đổi nào ở policy đọc tài liệu. Ở đường khác, export CSV đúng quyền sở hữu tài liệu nhưng lại chứa email cá nhân chưa được chấp thuận chia sẻ. Sự cố xảy ra không phải vì thiếu login, mà vì **giao diện công khai đã làm lộ nhiều dữ liệu hơn mục đích được cấp phép**.

Đó là bài toán **review data exposure qua interface**: xem xét toàn bộ dữ liệu và năng lực nhạy cảm có thể bị lộ khi một thành phần trao đổi với thành phần khác, kể cả khi request hợp lệ, qua cả output thành công, lỗi, metadata, cache, event, log, link tải và đường truyền gián tiếp. Một interface có thể được bảo vệ bằng authentication và object-level authorization nhưng vẫn lộ trường nhạy cảm, dữ liệu tenant khác hoặc token có thể dùng để truy cập tài sản bổ sung.

Trong chương **Encapsulation**, nguyên tắc quan trọng là **không để chi tiết trạng thái và năng lực đặc quyền thoát khỏi ranh giới sở hữu một cách ngẫu nhiên**. Thành phần sở hữu dữ liệu cần cung cấp **hợp đồng output có chủ đích**, còn bên tiêu thụ chỉ nhận nội dung tối thiểu cho chức năng được phép. Bài học này đặt việc rà soát interface trong bối cảnh **Secure Design Principles**: least privilege, secure defaults, defense in depth, fail secure, complete mediation, trust boundary, attack surface reduction và quyết định kiến trúc trước khi triển khai.

Sau bài học, người đọc có thể:

1. Xác định các interface và đường dữ liệu có nguy cơ lộ thông tin.
2. Phân loại dữ liệu, nhận diện nơi dữ liệu đi qua ranh giới tin cậy và bên có thể quan sát.
3. Rà soát quyền ở cả **đối tượng, trường dữ liệu, phép tổng hợp và hành động**.
4. Thiết kế DTO/view và output projection hạn chế thay vì serialize entity nội bộ.
5. Phân tích sự cố rò rỉ qua REST, GraphQL, event, log, search, cache, file export, URL ký sẵn và plugin.
6. Viết negative test và review checklist có thể chứng minh rằng response không vượt phạm vi quyền.
7. Ghi nhận quyết định, đánh đổi và rủi ro còn lại trong ADR.

## 1. Data exposure là gì trong ngữ cảnh interface?

**Data exposure (phơi lộ dữ liệu)** là việc dữ liệu hoặc thông tin suy ra từ dữ liệu trở nên có thể quan sát, sao chép, sử dụng hay suy đoán bởi một chủ thể **không nằm trong phạm vi dự kiến hoặc được phép**. Không phải mọi lần gửi dữ liệu đều là sự cố: API trả tên tài liệu cho chủ sở hữu là hoạt động hợp lệ. Vấn đề là **đối tượng nhận, nội dung được nhận và mục đích sử dụng không khớp với policy**.

Một **interface** là ranh giới trao đổi thông tin hoặc năng lực giữa các thành phần. Nó có thể là:

- REST/GraphQL/gRPC/WebSocket API.
- Data transfer object (DTO), serializer, model mapper hoặc SDK.
- Event, command, webhook, message queue và stream CDC.
- Database view/query interface, search API, cache và CDN.
- Export file, attachment, presigned URL hoặc download endpoint.
- Plugin capability API, browser extension message bridge, IPC.
- Log, trace, metric label, crash report, debug interface và support tool.
- Hàm/library trả reference đến object hoặc secret nội bộ.
- API vận hành/configuration, metadata và error response.

Do đó, **“public API” không phải giới hạn của cuộc review**. Nếu một worker có thể publish event chứa token vào topic có nhiều subscriber, topic đó cũng là interface cần đánh giá.

### 1.1. Ba kiểu phơi lộ chính

| Kiểu exposure | Ví dụ | Vì sao cần review |
|---|---|---|
| **Trực tiếp** | JSON trả passwordHash, bankAccount, internalNotes. | Caller đọc được nội dung không thuộc response contract. |
| **Gián tiếp** | Response cho biết “tài liệu tồn tại”, count, timestamp, độ dài hoặc khác biệt lỗi. | Attacker có thể suy ra metadata, trạng thái hoặc sự tồn tại của tài nguyên. |
| **Phơi lộ năng lực** | API trả bearer token, presigned URL hoặc raw storage client. | Dữ liệu trả về cho phép caller truy cập thêm tài sản/hành động ngoài mục đích ban đầu. |

Có trường hợp exposure không phải mất bí mật nghiêm trọng; ví dụ tên hiển thị công khai vốn được chủ sở hữu công bố. **Mức độ rủi ro phải căn cứ vào dữ liệu, đối tượng nhận, khả năng ghép nối và hậu quả**, không chỉ vì một trường có tên nghe “nhạy cảm”.

## 2. Encapsulation là lớp bảo vệ dữ liệu tại interface

Encapsulation tổ chức trạng thái và operation dưới một owner có trách nhiệm, hạn chế truy cập tùy ý qua giao diện đã định nghĩa. Trong review exposure, câu hỏi không chỉ là **field có private hay không**, mà là:

- Ai sở hữu giá trị và quyết định field đó có thể rời component không?
- Caller cần **biểu diễn nào** của dữ liệu, ở độ chi tiết nào?
- Dữ liệu có được **lọc và chuyển đổi theo policy** trước khi truyền không?
- Có đường lấy raw entity, raw event hoặc mutable object khác bypass projection không?
- Một thay đổi schema/ORM có thể tự xuất hiện ngoài interface hay không?

Một object có private field nhưng có toJSON() trả toàn bộ trạng thái vẫn có thể lộ dữ liệu. Một repository có getter an toàn nhưng expose adminDb.query() cho consumer sẽ khiến giới hạn bị bỏ qua. **Encapsulation có hiệu lực khi output được kiểm soát tại đúng ranh giới tin cậy và không có đường đọc trực tiếp ngoài phạm vi.**

### 2.1. Interface hợp lệ vẫn có thể trả quá nhiều

Ví dụ một user được đọc tài liệu D:

- **Object authorization:** có thể đọc tài liệu D hay không?
- **Field authorization:** có thể đọc content, ownerEmail, billingCode, reviewerNotes và accessPolicy của D hay không?
- **Purpose limitation:** có được dùng dữ liệu để export, gửi vendor, hiển thị preview hoặc log không?
- **Output enforcement:** API có thực sự gửi đúng những trường được phép không?

ALLOW cho document.read không nhất thiết tương đương ALLOW cho document.exportFullWithInternalMetadata. Một interface rõ phải phản ánh những khác biệt này.

### 2.2. Mục tiêu không phải “ẩn càng nhiều càng tốt”

Che dữ liệu không cần thiết là hợp lý, nhưng **giấu thông tin cần thiết cho chức năng** cũng có thể tạo lỗi nghiệp vụ. Thiết kế nên có contract cụ thể theo audience và operation: người xem thông thường, chủ sở hữu, kế toán, nhân viên hỗ trợ, service đồng bộ hoặc bên thứ ba có thể cần những view khác nhau. Mọi khác biệt phải được định nghĩa và kiểm chứng.

## 3. Xác định tài sản và phân loại dữ liệu trước khi review

Trước khi mở code serializer, phải biết tài sản nào quan trọng và hậu quả nếu lộ. Phân loại là một công cụ phân tích, không phải nhãn cứng có ý nghĩa giống nhau ở mọi tổ chức.

| Nhóm dữ liệu | Ví dụ | Câu hỏi trước khi phát ra interface |
|---|---|---|
| **Công khai** | Tên sản phẩm đã công bố, hướng dẫn sử dụng. | Đã được phép công bố, có dữ liệu nội bộ trộn vào không? |
| **Dữ liệu nghiệp vụ riêng** | Hợp đồng, invoice, report, giá nội bộ. | User/tenant/role nào được xem, xuất, chia sẻ? |
| **Thông tin cá nhân** | Họ tên, email, địa chỉ, thông tin nhân sự. | Có cần cho operation không? Có thể giảm độ chi tiết không? |
| **Bí mật xác thực** | Session cookie, access/refresh token, API key, mật khẩu. | Có lý do hợp lệ để lộ cho caller này không? Hạn, scope và cách lưu? |
| **Bí mật hạ tầng** | Private key, KMS secret, DB credential, signing material. | Có thể thay bằng operation broker không trả secret không? |
| **Thông tin bảo mật nội bộ** | ACL, risk score, policy internals, audit flags. | Có thể giúp attacker né kiểm soát hay lộ người được cấp quyền không? |
| **Metadata có tính liên kết** | Object key, userId, correlation ID, event timestamp. | Có trở nên nhạy cảm khi ghép với tài nguyên khác không? |
| **Dữ liệu suy diễn** | Count, existence flag, histogram, search snippet. | Có tiết lộ một sự kiện hoặc đối tượng bị cấm truy cập không? |

### 3.1. Phân loại theo ngữ cảnh và đối tượng nhận

Một email công việc có thể hiển thị trong danh bạ nội bộ nhưng không được gửi sang công cụ phân tích của vendor. Một object ID có thể an toàn khi hiển thị cho chủ sở hữu nhưng nguy hiểm khi gắn với URL tải không yêu cầu xác thực. **Classification không thay cho authorization theo ngữ cảnh.**

### 3.2. Định nghĩa phạm vi dữ liệu tối thiểu

Với mỗi use case, ghi ra **các trường thật sự cần**. Ví dụ màn hình danh sách tài liệu:

- Cần: id hiển thị, title, updatedAt, trạng thái được phép.
- Có thể cần tùy chức năng: ownerDisplayName, quyền hiện tại.
- Thường không cần: documentBody, internalReviewNotes, secret token, raw storageKey, toàn bộ access control list.

Một API list trả full entity “để frontend chọn field cần dùng” thường mở rộng attack surface và có thể tăng rủi ro leak qua logging/browser storage.

## 4. Lập inventory các interface và consumer

**Không thể review thứ chưa biết tồn tại.** Bắt đầu bằng data-flow inventory, không chỉ OpenAPI của một service.

| Interface | Producer/owner | Consumer | Dữ liệu và quyền | Điểm nguy hiểm |
|---|---|---|---|---|
| Document REST GET | Document service | Browser, mobile SDK | View tài liệu | Entity serialization, BOLA/BFLA. |
| Search API | Index/search service | Browser, assistant | Kết quả, snippet, count | Index chưa lọc theo ACL. |
| GraphQL | GraphQL gateway/resolvers | Web client | Field và nested relation tùy truy vấn | Field-level auth, batching. |
| Export job/event | Report API | Queue, worker | Report scope, requester, output | Token/user context trong message. |
| Output download | Storage/download broker | Browser, partner | File, URL ký sẵn | URL rò và sai ownership. |
| Customer webhook | Workflow service | Đối tác ngoài | Payload sự kiện khách hàng | Gửi trường nhạy cảm ngoài hợp đồng. |
| Logs/traces | API, worker, library | SRE, vendor observability | Context, lỗi, request metadata | Token, PII trong log/trace. |
| Plugin bridge | Host | Plugin/extension | Selected document, capability | Truyền host objects hoặc secret. |
| Admin/support tool | Backend | Operator | User, policy, tài liệu | Chế độ raw/internal không kiểm soát. |

### 4.1. Hỏi thêm về consumers gián tiếp

Dữ liệu trả từ API có thể được tiếp tục lưu ở browser local storage, crash reporter, analytics SDK, screenshot, ticket hỗ trợ hoặc log của reverse proxy. Event có thể được nhiều subscriber đọc; một data lake có thể ingest toàn bộ topic. **Điểm phát dữ liệu ban đầu phải được review theo tập consumer thực tế và quyền đọc topic/storage**, không chỉ tên người nhận dự kiến.

### 4.2. Không coi internal API là không cần review

Một service nội bộ có thể bị chiếm hoặc gửi request sai. Workload đã xác thực bằng mTLS chỉ chứng minh danh tính kênh theo mô hình được cấu hình; nó không tự cho phép nhận toàn bộ PII hay secret của tenant khác. Phải phân quyền giữa các service và chọn dữ liệu tối thiểu.

## 5. Vẽ trust boundary và các luồng ra khỏi owner

Sơ đồ giúp nhận diện dữ liệu thoát khỏi vùng kiểm soát nào. Cần có mũi tên cho **response, event và dữ liệu phái sinh**, không chỉ request.

~~~mermaid
flowchart LR
    U["User tenant A / browser"]
    V["Vendor / integration ngoài tổ chức"]
    subgraph EDGE["Boundary B1: Client → SaaS"]
      API["Document API + response projector"]
      DL["Download broker"]
    end
    subgraph CORE["Boundary B2: App → domain/data"]
      DOC["DocumentAccess owner + policy"]
      DB[("Multi-tenant DB")]
      Q["Export queue"]
      W["Export worker"]
      OUT[("Private object storage")]
    end
    subgraph AUX["Boundary B3: Secondary consumers"]
      SEARCH["Search index"]
      OBS["Logs / tracing"]
      PLUGIN["Plugin broker"]
    end
    U -->|"documentId"| API
    API --> DOC
    DOC --> DB
    DOC -->|"approved view"| API
    API -->|"restricted JSON"| U
    DOC -->|"approved jobId"| Q
    Q --> W
    W --> DB
    W --> OUT
    U --> DL
    DL -->|"authorized file/URL"| U
    DL --> OUT
    DOC -->|"minimized index data"| SEARCH
    API -->|"sanitized telemetry"| OBS
    PLUGIN -->|"scoped read"| DOC
    API -->|"approved webhook payload"| V
~~~

Sơ đồ cho thấy một document có thể bị lộ trên nhiều cạnh khác nhau. **Một API chính có response filtering đúng không chứng minh search, logs, export và webhook cũng đúng**. Cần xem những route trực tiếp tới DB/storage, job replay, API cũ và quyền IAM thực tế; nếu sơ đồ chỉ diễn tả thiết kế mong muốn, phải kiểm chứng lại với triển khai.

### 5.1. Biên giới dữ liệu khác biên giới tiến trình

Cùng một service có thể xử lý dữ liệu public và private. Cùng một object storage có thể chứa file nhiều tenant. Phân tách trust còn ở **quyền truy cập và chính sách field/row**, không chỉ ở Docker container hay Kubernetes namespace.

## 6. Lỗi nền tảng: serialize entity nội bộ ra công khai

Một mô hình ORM thường chứa nhiều field hơn API cần. Nếu handler trả thẳng entity, **schema nội bộ được biến thành hợp đồng public không chủ đích**.

### 6.1. Ví dụ sai

~~~typescript
type DocumentEntity = {
  id: string;
  tenantId: string;
  title: string;
  content: string;
  ownerEmail: string;
  internalReviewNotes: string;
  storageKey: string;
  signingProviderToken: string | null;
};

async function getDocument(req: AuthenticatedRequest) {
  const doc = await documentRepository.findById(req.params.id);
  if (!doc) return { status: 404 };

  await requireDocumentRead(req.principal, doc.id);
  return { status: 200, body: doc }; // Lộ mọi field hiện tại/tương lai.
}
~~~

Ngay cả khi requireDocumentRead kiểm tra đúng quyền trên object, nó không quyết định trường nào được trả. Thêm cột vào entity có thể thay đổi response mà không sửa controller.

### 6.2. Dùng allowlist projection có chủ đích

~~~typescript
type DocumentReaderView = Readonly<{
  id: string;
  title: string;
  content: string;
  updatedAt: string;
}>;

function toReaderView(
  doc: DocumentEntity & { updatedAt: Date }
): DocumentReaderView {
  return {
    id: doc.id,
    title: doc.title,
    content: doc.content,
    updatedAt: doc.updatedAt.toISOString()
  };
}
~~~

**Allowlist field** giúp dữ liệu nội bộ mới không tự xuất hiện trong response. Tuy nhiên, projection chỉ giới hạn field; vẫn cần xác minh **người nhận có quyền trên document, content và các field được xuất**. Nếu policy cho phép đọc title nhưng không cho content, toReaderView trên vẫn quá rộng.

### 6.3. Phân biệt view theo action

Một lựa chọn rõ hơn là các view có chủ đích:

- DocumentListItem: id, title, updatedAt, status.
- DocumentPreview: id, title, previewExcerpt có giới hạn.
- DocumentContent: id, content, allowedMetadata.
- DocumentAdminAudit: chỉ cho operator được phép, gồm một số trường audit.
- DocumentExport: trường theo chính sách export, không đồng nghĩa full entity.

Đừng dùng một InternalDocumentDTO cho mọi client chỉ vì tiện tái sử dụng. **Mỗi view nên có audience, action, data classification và owner rõ.**

## 7. Authorization hai chiều: object và field

Những lỗi thông dụng trong API xuất hiện khi có **object-level authorization** nhưng không có **property-level authorization**.

### 7.1. Một user có thể đọc object nhưng không phải mọi field

Ví dụ một nhân viên được phép xem thông tin hợp đồng nhưng không được xem số tài khoản thanh toán hoặc ghi chú điều tra gian lận. Decision cần cho biết **resource nào và field set nào** được đọc.

Một chính sách có thể trả:

~~~json
{
  "effect": "ALLOW",
  "subjectId": "user-a",
  "resourceId": "document-a-17",
  "action": "document.read",
  "allowedFields": ["id", "title", "updatedAt"],
  "policyVersion": "p-42"
}
~~~

Đây là định dạng minh họa, không phải chuẩn. Nếu response chứa content hoặc ownerEmail ngoài allowedFields thì **enforcement thất bại dù decision là ALLOW**.

### 7.2. Hợp đồng projection tại PEP

~~~typescript
const ALLOWED_PUBLIC_FIELDS = new Set(["id", "title", "updatedAt"]);

function projectDocument(
  document: DocumentEntity & { updatedAt: Date },
  decision: {
    effect: "ALLOW" | "DENY" | "INDETERMINATE";
    allowedFields?: readonly string[];
  }
): Record<string, unknown> {
  if (decision.effect !== "ALLOW") {
    throw new Error("READ_NOT_AUTHORIZED");
  }
  if (!decision.allowedFields) {
    throw new Error("MISSING_FIELD_POLICY");
  }

  const fields = decision.allowedFields;
  if (fields.some(field => !ALLOWED_PUBLIC_FIELDS.has(field))) {
    throw new Error("UNSUPPORTED_FIELD_GRANT");
  }

  const source: Record<string, unknown> = {
    id: document.id,
    title: document.title,
    updatedAt: document.updatedAt.toISOString()
  };
  return Object.fromEntries(
    fields.map(field => [field, source[field]])
  );
}
~~~

Ví dụ chủ ý dùng tập field công khai nhỏ. Hệ thống thật cần schema output cụ thể, tránh trả undefined hoặc serialization sai kiểu, xử lý masking theo ngữ cảnh và bảo vệ decision lấy từ nguồn đáng tin. **Không để client tự gửi allowedFields rồi coi đó là quyền đã cấp**.

### 7.3. Quyền ghi field là chuyện khác quyền đọc

API update cũng có nguy cơ exposure theo chiều ngược: cho caller thay ownerId, tenantId, isAdmin, approvalStatus hoặc storageKey bằng mass assignment. Một interface có DTO đọc không nên mặc định sử dụng DTO đó làm payload ghi.

### 7.4. Metadata có thể cần quyền riêng

Việc user được biết title không mặc nhiên cho họ biết danh sách những người đã chia sẻ, điểm rủi ro nội bộ, policy expression hay email riêng của người sở hữu. Review theo **trường có ý nghĩa nghiệp vụ**, không dựa vào tên biến private/public của ORM.

## 8. Output schema là biên giới, không phải tài liệu trang trí

Một API schema (OpenAPI, JSON Schema, protobuf, GraphQL schema) chỉ có ích nếu **được liên kết với validation/projection runtime** và kiểm tra thay đổi.

### 8.1. Output validation theo deny-by-default

Có thể dùng schema công khai ở dạng chỉ nhận đúng các field đã liệt kê. Với dữ liệu response nhạy cảm, **không trả field lạ ngoài schema**. Một số serializer mặc định giữ nguyên property không khai báo; phải kiểm tra cấu hình cụ thể.

~~~typescript
const DocumentListItemResponse = schema.object({
  id: schema.string(),
  title: schema.string(),
  updatedAt: schema.string()
}).strict();

async function listDocumentItems(
  principal: VerifiedPrincipal
): Promise<unknown[]> {
  const rows = await documentReader.findVisibleTo(principal);
  return rows.map(row =>
    DocumentListItemResponse.parse({
      id: row.id,
      title: row.title,
      updatedAt: row.updatedAt.toISOString()
    })
  );
}
~~~

Đây là mã giả dùng schema library để minh họa. **Schema parse không thay quyền theo hàng**; findVisibleTo phải thực sự kiểm tra row-level authorization hoặc các giới hạn dữ liệu phù hợp.

### 8.2. Tránh serialize exception, class instance và ORM relation

Một object trả về có thể mang field ẩn qua getter, nested relation, lazy loader hoặc decorator. Một kiểu TypeScript chỉ nêu ba field **không giới hạn tất cả property runtime** nếu controller trả entity có nhiều field hơn. Cần có kiểm thử serialization thực tế, không chỉ kiểm tra kiểu lúc biên dịch.

### 8.3. Version hóa response

Thêm field vào v2 có thể hợp lý, nhưng không nên khiến v1 hoặc response cũ lộ dữ liệu mới chỉ vì shared entity mapper đổi. Mỗi version cần có contract field và test regression. **Thay đổi schema phải được review theo data classification** trước triển khai.

## 9. REST, GraphQL và gRPC: mỗi interface có hình thức rò khác nhau

### 9.1. REST: không chỉ response JSON

Review cả:

- Query parameters và path IDs có thể lộ trong logs/history.
- Body JSON, file attachment, header, cookies, redirect Location và error details.
- API list vs detail vs export: các action và phạm vi khác nhau.
- HTTP caching: Cache-Control, Vary, shared proxy/CDN.
- API cũ, debug endpoints, batch routes và internal endpoints.
- Method HEAD/OPTIONS nếu phản hồi tiết lộ existence hoặc metadata nhạy cảm.

Tình huống trả 403 cho tài nguyên ngoài quyền không đủ nếu response kèm tên khách hàng hoặc ETag của object đó.

### 9.2. GraphQL: chọn field linh hoạt không phải quyền đọc field

GraphQL cho client chỉ định field cần lấy, có nested relation và các đường traversal khác nhau. Nếu schema cho phép truy vấn document.owner.privateEmail nhưng resolver không kiểm tra quyền field, attacker có thể đi qua relation dù endpoint document detail đã dùng DTO hạn chế.

Ví dụ truy vấn minh họa:

~~~graphql
query ExploreDocument {
  document(id: "doc-a-17") {
    id
    title
    owner {
      privateEmail
      securityNotes
    }
    sharedWith {
      userId
      accessLevel
    }
  }
}
~~~

**Ẩn introspection không phải biện pháp authorization.** Field không hiển thị trong giao diện frontend vẫn có thể được yêu cầu nếu schema/backend cho phép. Mỗi resolver/field cần phân quyền phù hợp; batching/DataLoader phải giữ subject/tenant context và cache key đúng. Ngoài confidentiality, còn có DoS qua query depth, complexity, aliases và pagination.

### 9.3. gRPC/protobuf: kiểm tra cả default và compatibility

Proto message chứa field nội bộ nhưng client cũ có thể vẫn deserialize hoặc chuyển tiếp dữ liệu không mong muốn. Phân biệt message cho internal transport và public API. Kiểm tra interceptor xác thực, authorization ở method/resource, metadata/trailers và status details; **không gửi internal exception hoặc secret qua gRPC status**.

### 9.4. WebSocket và streaming

Một kết nối được xác thực lúc mở chưa chắc mãi được phép subscribe mọi topic. Cần phân quyền **lúc đăng ký kênh**, khi đổi tenant, khi nhận event nhạy cảm và theo chính sách thu hồi. Streaming nhiều bản ghi nên kiểm tra quyền cho đúng tập dữ liệu; lỗi giữa stream không được khiến phần chưa được phép bị gửi tiếp.

## 10. Excessive data exposure qua list, search và phép tổng hợp

Không chỉ content mới nhạy cảm. Một endpoint search trả count hoặc snippet ngoài quyền có thể tiết lộ thông tin.

Ví dụ user A không thể mở tài liệu B-93, nhưng GET /search?q=merger trả tên file, số lần xuất hiện từ khóa và tác giả. Điều này có thể làm lộ sự tồn tại của một dự án bí mật.

### 10.1. Đặt authorization trước bước aggregate

Với list/search/analytics, cần xác định tập bản ghi **người gọi được phép thấy**, sau đó mới tính count, group by, ranking hoặc snippet phù hợp. Nếu tính tổng toàn hệ thống rồi chỉ lọc record trước khi trả, count và facet có thể vẫn lộ.

### 10.2. Các kênh suy diễn cần xét

| Kênh | Dữ liệu có thể lộ | Gợi ý kiểm soát |
|---|---|---|
| **Count/facet** | Số hồ sơ theo trạng thái nhạy cảm. | Aggregate trên tập đã authorize; giới hạn truy vấn. |
| **Autocomplete** | Tên khách hàng hoặc hợp đồng không được xem. | Index/query theo ACL, field whitelist. |
| **Pagination cursor** | Tổng số và ID/order của bản ghi ẩn. | Cursor không chứa metadata thừa; scope theo principal. |
| **Sorting/ranking** | Thứ tự và trọng số nhạy cảm. | Không dùng unauthorized rows để ảnh hưởng trực tiếp output riêng. |
| **Existence check** | Tài nguyên bí mật có tồn tại không. | 403/404 theo chính sách và response không lộ nội dung. |
| **Timing/size** | Khác biệt thời gian hoặc độ dài do đối tượng nhạy cảm. | Đánh giá rủi ro theo threat model; không hứa loại hết side channel. |

### 10.3. Không tuyệt đối hóa khả năng che tồn tại

Trong một số sản phẩm, một user có thể được phép biết object tồn tại nhưng không được xem nội dung. Khi đó 403 hợp lý. Với tài nguyên bí mật, 404 hoặc thông điệp chung có thể giảm disclosure. **Chọn policy rõ cho từng dữ liệu và đối tượng nhận**, thay vì mặc định mọi 403 là lỗ hổng.

## 11. Error response, exception và debug interface

Lỗi là một interface dữ liệu. Một lỗi SQL có thể lộ tên bảng, truy vấn, connection string; một lỗi HTTP có thể lộ host nội bộ hoặc resource ID; một stack trace có thể lộ đường dẫn, secret hoặc dữ liệu người dùng.

### 11.1. Anti-pattern

~~~typescript
async function handle(req: HttpRequest) {
  try {
    return await exportService.run(req.body);
  } catch (err) {
    return {
      status: 500,
      body: {
        message: String(err),
        stack: err instanceof Error ? err.stack : null,
        request: req.body
      }
    };
  }
}
~~~

Nếu request body mang token, số tài khoản hoặc tài liệu, API vừa trả dữ liệu nhạy cảm cho caller vừa có thể khiến reverse proxy hoặc APM lưu chúng.

### 11.2. Public error contract và internal diagnostic

~~~typescript
type PublicError = {
  code: "INVALID_REQUEST" | "NOT_FOUND" | "TEMPORARY_FAILURE";
  requestId: string;
};

function toPublicError(
  error: unknown,
  requestId: string
): PublicError {
  // Phân loại lỗi theo policy; không trả stack/raw exception.
  const code = classifyPublicError(error);
  return { code, requestId };
}
~~~

Log nội bộ có thể cần chi tiết để điều tra, nhưng cũng phải có phân loại, redaction, access control và retention. **Request ID nên là giá trị không nhạy cảm và không biến thành quyền truy cập dữ liệu**; không đưa raw token vào correlation ID.

### 11.3. Lỗi đôi khi là side channel có chủ đích

Khác biệt “user không tồn tại” với “sai password” có thể tạo user enumeration. Response lỗi đối với tài nguyên nhạy cảm cần thiết kế theo threat model, nhưng vẫn giữ mã nội bộ và audit đủ để vận hành. Tránh trả cùng một mã lỗi cho mọi thứ nếu làm mất khả năng chẩn đoán và không giảm rủi ro thực tế.

## 12. Log, trace, metric, crash report và support ticket

Một interface thường bị bỏ sót là **observability**. Developer có thể bảo vệ response nhưng ghi toàn bộ request, JWT, PII hoặc token vào logs; logs sau đó được chuyển tới vendor và được nhiều vai trò đọc.

### 12.1. Những nguồn leak đặc biệt phổ biến

- Log Authorization header, Cookie, Set-Cookie, bearer token và refresh token.
- Ghi nguyên request/response body chứa PII hoặc nội dung tài liệu.
- Trace attributes đặt query string, SQL parameters hoặc form data nhạy cảm.
- Error stack có secret environment hoặc URL query chứa credential.
- Metric labels chứa user email, invoiceId hoặc token làm tăng cardinality và lộ metadata.
- Crash dump hoặc support bundle chứa bộ nhớ nhạy cảm.
- Screenshot/ticket hỗ trợ chứa thông tin tài khoản khác tenant.

### 12.2. Thiết kế structured logging có allowlist

~~~typescript
function auditDocumentRead(event: {
  requestId: string;
  actorId: string;
  tenantId: string;
  documentId: string;
  outcome: "ALLOW" | "DENY" | "ERROR";
}) {
  logger.securityEvent({
    eventType: "DOCUMENT_READ",
    requestId: event.requestId,
    actorId: event.actorId,
    tenantId: event.tenantId,
    documentRef: stableAuditReference(event.documentId),
    outcome: event.outcome
  });
  // Không log documentBody, token, email riêng hoặc raw request.
}
~~~

Reference audit có thể vẫn là metadata nhạy cảm nếu người đọc log có thể liên kết với khách hàng. Mức biến đổi, retention và ACL phải phù hợp nhu cầu điều tra. **Redaction sau khi đã đẩy dữ liệu ra vendor không chắc xóa được mọi bản sao**, nên giảm dữ liệu từ lúc phát sự kiện.

### 12.3. Audit riêng vẫn cần tối thiểu hóa

Audit cần xác định ai đã thực hiện gì, trên tài nguyên nào, theo quyết định nào và outcome ra sao. Nhưng **audit không nhất thiết giữ nguyên plaintext của mọi tài liệu**. Quyền đọc/xóa audit nên tách khỏi quyền runtime ứng dụng theo mức rủi ro.

## 13. Cache, CDN và response reuse

Một API có thể trả đúng payload lần đầu nhưng lộ cho người khác qua cache dùng chung.

### 13.1. Response cache sai ngữ cảnh

~~~text
Request A:
  GET /api/documents/doc-17
  Authorization: token-A
  Response: tài liệu riêng của user A
  Cache key: chỉ có URL

Request B:
  GET /api/documents/doc-17
  Authorization: token-B
  Cache hit cùng URL, trả body của A.

Lỗ hổng:
  Cache đã chuyển quyền đọc thông qua shared state.
~~~

Đây là một kịch bản mô hình; cache thật có nhiều cơ chế khác nhau. Điều cần review là **dữ liệu riêng có bị coi là public/shared không, cache key và policy có xét danh tính/ngữ cảnh hay không**.

### 13.2. Điểm cần kiểm tra

- Public/private và no-store theo độ nhạy dữ liệu.
- Cache key, Vary, authorization/session context và tenant isolation.
- CDN rule và response headers, không chỉ cấu hình backend.
- Signed URLs, redirects và proxy response caching.
- Invalidation khi role, owner, sharing hoặc policy đổi.
- Cache decision ALLOW có subject/action/resource/context/TTL và policy version phù hợp.
- Cache error responses chứa metadata không được lưu shared ngoài ý muốn.

**Một field đã bị xóa khỏi response mới vẫn có thể còn trong cache cũ.** Thay đổi privacy contract có thể cần purge/invalidate theo cơ chế lưu trữ hiện hữu.

## 14. Event, queue và CDC: dữ liệu rời owner qua kênh gián tiếp

Trong kiến trúc event-driven, một entity nội bộ có thể được serialize thành event cho nhiều subscriber. Nếu event chứa full CustomerRecord hoặc DocumentEntity, mỗi consumer có thể nhận nhiều dữ liệu hơn cần thiết.

### 14.1. Event schema tối thiểu

Thay vì:

~~~json
{
  "type": "DocumentUpdated",
  "fullDocument": {
    "id": "doc-a-17",
    "title": "Báo cáo nội bộ",
    "content": "Nội dung nhạy cảm...",
    "internalReviewNotes": "Ghi chú bảo mật...",
    "ownerEmail": "private@example.test",
    "storageKey": "tenant-a/private/doc-a-17"
  }
}
~~~

có thể dùng:

~~~json
{
  "type": "DocumentUpdated",
  "eventId": "evt-92",
  "documentId": "doc-a-17",
  "tenantScope": "tenant-a",
  "version": 8
}
~~~

Consumer cần nội dung chi tiết phải dùng API đọc có quyền theo service, purpose và tài nguyên. **Ít dữ liệu trong message giảm exposure nhưng không tự thay authorization**; tenantScope vẫn là dữ liệu phải kiểm chứng provenance.

### 14.2. Topic ACL và retention

Kiểm tra ai có thể subscribe, replay, export, chuyển DLQ, thay schema hoặc đọc dữ liệu cũ; broker giữ message bao lâu; có topic dùng chung giữa tenant không; kênh phân tích hoặc data lake có copy toàn bộ event không. **Quyền đọc topic là một phần của data exposure model**.

### 14.3. CDC và snapshot database

CDC thường chuyển các thay đổi ở mức hàng/cột, có thể bao gồm field mới theo schema DB. Nếu dữ liệu được replicate tới analytics hoặc search, cần lọc/bảo vệ ở pipeline; đừng mặc định schema nội bộ được phép phát toàn bộ. Backup/snapshot của topic/DB cũng là interface vận hành với chính sách truy cập riêng.

### 14.4. Event provenance khác quyền xử lý

Message ở queue nội bộ không phải bằng chứng rằng consumer được phép thực thi mọi lệnh; người dùng/producers có thể kiểm soát payload. Cần xác minh nguồn, job registry, resource, version và chính sách side effect độc lập với việc giảm dữ liệu event.

## 15. File export, attachment, archive và download URL

File là một dạng response khác với JSON nhưng có thể chứa **nhiều dữ liệu hơn trang hiển thị**.

### 15.1. Export có hợp đồng riêng

Một user được xem tên báo cáo không tự có quyền tải CSV đầy đủ gồm số tài khoản, email liên hệ hoặc ghi chú nội bộ. Quyền export có thể khác quyền preview, và trường export phải theo một **profile được phê duyệt**.

Ví dụ:

| Operation | Phạm vi dữ liệu hợp lệ | Rủi ro nếu tái sử dụng full entity |
|---|---|---|
| List reports | Tiêu đề, ngày, trạng thái được phép. | Lộ nội dung hoặc metadata. |
| Preview report | Trích đoạn/field đã cho phép. | Lộ cột nhạy cảm qua preview. |
| Export CSV | Chỉ trường đã duyệt cho quyền export. | Tự xuất toàn bộ PII/notes. |
| Download attachment | Đúng file/job/tenant và version. | Đọc object người khác. |
| Share to partner | Subset được phép gửi cho partner cụ thể. | Phát tán dữ liệu ra ngoài tổ chức. |

### 15.2. Kênh leak qua định dạng file

- **CSV:** trường thừa; công thức spreadsheet injection từ giá trị do attacker điều khiển nếu file được mở bằng phần mềm bảng tính.
- **PDF:** metadata tác giả, comment, layer/hidden text, embedded attachment.
- **Office document:** comments, tracked changes, hidden sheets/columns, document properties.
- **ZIP/archive:** file không mong muốn, đường dẫn chứa ID nhạy cảm hoặc cấu trúc nhầm tenant.
- **Images:** EXIF/location hoặc thông tin khác không thuộc yêu cầu chức năng.
- **Logs attached to support case:** stack trace hoặc token còn nguyên.

Xóa một trường khỏi bảng hiển thị không đủ nếu **file export vẫn chứa trường đó**. Kiểm tra kết quả được tạo bởi thư viện thực tế và metadata của file.

### 15.3. Presigned URL là bearer capability

Nếu trả URL ký sẵn cho object private, người có URL có thể sử dụng operation đã ký trong thời hạn hiệu lực theo semantics của storage provider. Do đó review:

1. URL ký đúng object, method, scope và TTL.
2. Người được cấp URL có quyền tải theo chính sách hiện hành.
3. URL có bị ghi vào log, trace, analytics hoặc gửi cho bên thứ ba không?
4. Có thể thu hồi ngay khi role bị đổi không, hay chỉ chờ hết hạn?
5. File và key có bị tái sử dụng cho tenant/job khác không?
6. Link được gửi qua kênh nào, recipient có được phép xem không?

Không hứa “thu hồi tức thời” nếu provider và kiến trúc không hỗ trợ. Với yêu cầu kiểm soát mọi lần tải, **download broker/proxy có authorization tại điểm sử dụng** có thể phù hợp hơn một URL dài hạn.

## 16. Plugin, extension và interface giữa miền tin cậy khác nhau

Plugin được cài vào ứng dụng không tự trở thành code đáng tin. Một plugin xử lý tài liệu được chọn không cần biết host API token, raw storage key, account profile của mọi user hay policy internals.

### 16.1. Anti-pattern: giao toàn bộ host context

~~~typescript
// KHÔNG AN TOÀN đối với plugin ít tin cậy.
await plugin.run({
  adminDb,
  secretManager,
  storageClient,
  currentUserEntity,
  allTenantConfig
});
~~~

Một plugin bị chiếm có thể đọc/báo cáo dữ liệu không thuộc job hoặc lấy capability mạnh để thực hiện hành động gián tiếp.

### 16.2. Capability API và view giới hạn

~~~typescript
type PluginInputView = Readonly<{
  documentHandle: string;
  title: string;
  selectedContent: string;
}>;

async function runPluginForDocument(
  verifiedInvocation: VerifiedInvocation
) {
  const view = await pluginBroker.readSelectedDocumentView(
    verifiedInvocation
  );
  return isolatedRunner.execute({
    pluginId: verifiedInvocation.pluginId,
    input: view,
    allowedOperations: ["output.write"]
  });
}
~~~

Đây là thiết kế minh họa; pluginBroker phải xác minh action/resource/job/tenant/TTL, runner cần sandbox và quota thích hợp, còn allowedOperations trong input **không phải cơ chế enforcement tự thân**. Hệ thống phải chặn các đường trực tiếp tới DB/storage/network bằng quyền runtime và host API thực tế.

### 16.3. Browser extension và UI bridge

Nếu content script đọc DOM, dữ liệu trang có thể do website hoặc attacker điều khiển. PostMessage giữa iframe và host phải xác minh origin/source/schema, nhưng **origin đúng không chứng minh user được đọc documentId**. Không truyền raw session token hoặc secret qua DOM, message, URL/query hay storage có quyền truy cập rộng. Đánh giá host permissions và phạm vi site extension cần truy cập.

## 17. Secrets, cryptographic material và interface của KMS

Một interface dễ làm lộ **năng lực** thay vì chỉ plaintext.

### 17.1. Tránh trả raw token hoặc secret getter

API getProviderToken() tạo một đường cho caller lưu, log, sao chép hoặc gửi token đi nơi khác. Nếu mục đích là gửi hóa đơn qua provider, cung cấp operation sendApprovedInvoiceToProvider(invoiceId) ở service có quyền phù hợp thường ít nguy cơ hơn.

### 17.2. KMS giữ key không thay business authorization

KMS/HSM có thể ngăn xuất private key nhưng một service với quyền Sign payload tùy ý vẫn có thể bị dùng như **confused deputy**. Interface cần quyết định operation nào được phép ký, nội dung nào, key nào, trạng thái phê duyệt nào và hạn mức nào.

### 17.3. Masking trong UI không thay data minimization

Hiển thị token dưới dạng •••••• nhưng gửi full token trong JSON tới browser không phải kiểm soát confidentiality đối với client. Nếu cần hiển thị giá trị cuối hoặc trạng thái kết nối, server nên trả **representations đã giảm độ nhạy**, không gửi secret rồi nhờ frontend che.

### 17.4. Secret có thể lộ qua cấu hình và diagnostics

Environment dump, config endpoint, plugin manifest, logs và error traces có thể chứa credential dù API nghiệp vụ không trả. Review quyền đọc configuration, backup, runtime diagnostics và control plane cùng với dữ liệu sản phẩm.

## 18. Data exposure qua field mutation, ownership và shared references

Encapsulation cũng liên quan đến **ai có thể làm thay đổi dữ liệu được trả cho người khác**.

### 18.1. Mutable reference được trả qua getter

Một module trả rolesArray hoặc permissionMap trực tiếp có thể để caller chỉnh state nội bộ dù field được khai báo private. Nếu object được chia sẻ giữa request, thay đổi đó có thể làm user khác nhận quyền hoặc dữ liệu sai. Dùng snapshot, immutable view, operation cấp quyền có kiểm soát và test state không thay đổi sau khi caller sửa bản sao.

### 18.2. Mass assignment là đường mở rộng quyền qua input interface

Một endpoint profile cho phép sửa displayName nhưng vô tình chấp nhận isAdmin, tenantId hoặc verifiedEmail sẽ biến input thành thay đổi state bảo mật. Review cả **read DTO, write DTO và field-level authorization**. Một field xuất hiện trong response không có nghĩa caller có quyền cập nhật.

### 18.3. Bảo vệ state ở nhiều tiến trình

Object-level private không ngăn worker khác có admin DB role sửa record trực tiếp. Ranh giới phải đi kèm database permissions, constraints, workflow state/version và quyền cập nhật theo action.

## 19. Thời gian, thu hồi quyền và tính nhất quán của dữ liệu phát ra

Exposure có thể xảy ra khi quyền đúng tại thời điểm tạo dữ liệu nhưng sai tại thời điểm **đọc, tải hoặc chia sẻ**.

### 19.1. Export bất đồng bộ

Ví dụ:

1. User A được phép tạo export của tài liệu D lúc 10:00.
2. Worker tạo file lúc 10:05.
3. Quyền của user A bị thu hồi lúc 10:06.
4. Link tải file còn hiệu lực tới 11:00.

Cần định nghĩa trước: file có được tiếp tục tạo không, user có được tải sau thu hồi không, cache hay presigned URL có thể bị vô hiệu trong bao lâu và ai có quyền dọn output. **Không có một câu trả lời duy nhất**; phải bám chính sách dữ liệu và mức rủi ro.

### 19.2. TOCTOU cho field masking

Một quyết định ALLOW với allowedFields ở resource version 5 không tự bảo đảm chính sách còn đúng sau khi tài liệu chuyển owner/tenant ở version 6. Có thể dùng version binding, recheck tại điểm sử dụng, transaction hoặc scope snapshot được phê duyệt. Đừng mặc định một quyết định có hiệu lực vô thời hạn.

### 19.3. Dữ liệu đã gửi cho vendor khó thu hồi

Thu hồi OAuth token ngăn một số truy cập mới nhưng **không xóa những bản sao dữ liệu vendor đã nhận**. Với interface gửi dữ liệu ra tổ chức khác, cần thỏa thuận xử lý, purpose, retention, minimization, monitoring và quyền xóa theo quy định áp dụng.

## 20. Case study: review toàn bộ đường exposure cho Document SaaS

Một SaaS có tenant A và B, tài liệu D-A17 thuộc A và D-B93 thuộc B. User A được quyền xem tiêu đề và nội dung D-A17; chỉ nhân viên compliance được xem internalReviewNotes. Nền tảng có REST API, GraphQL, search, export worker, plugin OCR, webhook notification và observability vendor.

### 20.1. Thiết kế ban đầu

~~~mermaid
flowchart TD
    USER["User / browser"]
    REST["REST: returns ORM entity"]
    GQL["GraphQL: nested resolvers"]
    DB[("Shared multi-tenant DB")]
    CACHE[("Shared response cache")]
    Q["Export queue: full entity"]
    WORK["Export worker"]
    OUT[("File bucket")]
    PLUGIN["OCR plugin: raw host context"]
    OBS["Observability vendor"]
    USER --> REST
    USER --> GQL
    REST --> DB
    GQL --> DB
    REST --> CACHE
    REST --> Q
    Q --> WORK
    WORK --> OUT
    REST --> OBS
    WORK --> OBS
    PLUGIN --> DB
~~~

Các vấn đề có thể có:

1. REST trả tất cả field, kể cả internalReviewNotes và storageKey.
2. GraphQL resolver owner hoặc sharedWith trả email riêng, có thể bypass route detail.
3. Cache chia sẻ response private giữa user.
4. Job event chứa full entity và được nhiều consumer đọc.
5. Worker export từ DB bằng role rộng, ghi file theo path từ message.
6. Plugin có quyền truy cập raw DB thay vì đúng tài liệu được chọn.
7. Trace nhận raw payload/token qua một vendor ngoài tổ chức.
8. File kết quả được phát bằng URL dài hạn không gắn với quyền tải hiện tại.
9. Search index trả snippet/count của tài liệu ngoài quyền.
10. Legacy endpoint hoặc support tool có thể đọc full entity.

### 20.2. Ma trận hợp đồng dữ liệu theo audience

| Audience/operation | Dữ liệu được phép | Không đưa qua interface |
|---|---|---|
| **User A, list** | id, title, updatedAt của tài liệu thuộc phạm vi. | content đầy đủ, notes, storageKey, secret. |
| **User A, detail** | id, title, content được cấp, metadata công khai. | internalReviewNotes, private owner email, raw ACL. |
| **Compliance reviewer** | View chứa notes với quyền riêng và audit. | Token hạ tầng, raw DB config. |
| **Export worker** | Job scope và trường cho phép xuất. | Session token của user, admin secret, bảng ngoài nhiệm vụ. |
| **OCR plugin** | Selected content và output handle của invocation. | Dữ liệu tenant khác, storage client, secret host. |
| **Notification webhook** | Event ID, document reference và metadata tối thiểu. | Document content/PII nếu hợp đồng không cho phép. |
| **Observability service** | Event type, outcome, correlation ID đã kiểm soát. | Raw token, nội dung tài liệu, signed download URL. |

### 20.3. Kiến trúc đích

~~~mermaid
flowchart LR
    U["User tenant A"]
    subgraph APP["API: verified identity + PEP"]
      REST["REST + schema response"]
      GQL["GraphQL field resolvers"]
      SEARCH["Search authz filter"]
      DL["Download broker"]
    end
    subgraph DOMAIN["Encapsulation / data boundary"]
      DOC["DocumentAccess owner"]
      POLICY["Policy + approved field set"]
      DB[("DB scoped role / RLS")]
      JOB[("Approved export jobs")]
      W["Export worker: limited identity"]
      OUT[("Private output per job")]
    end
    subgraph EXT["Lower-trust interfaces"]
      PLUG["Isolated plugin + capability broker"]
      HOOK["Webhook projector"]
      OBS["Minimal logs/traces"]
    end
    U --> REST
    U --> GQL
    U --> SEARCH
    U --> DL
    REST --> DOC
    GQL --> DOC
    SEARCH --> DOC
    DOC --> POLICY
    DOC --> DB
    DOC --> JOB
    JOB --> W
    W --> DB
    W --> OUT
    DL --> DOC
    DL --> OUT
    PLUG --> DOC
    DOC --> HOOK
    REST --> OBS
    W --> OBS
~~~

**Chú ý:** đây là sơ đồ trách nhiệm. Trong deployment thực, identity, tenant scope, broker ACL, IAM, cache, network path và các entry point phụ vẫn phải được xác minh. Một component tên DocumentAccess không tự tạo ranh giới nếu service khác có raw DB token.

### 20.4. Chuyển kiến trúc thành checklist kiểm soát

- API dùng response schema allowlist theo action và quyền field.
- GraphQL resolver và nested relation dùng cùng nguồn quyền đáng tin; chống cache cross-user.
- Search/index giới hạn dữ liệu và chỉ trả bản ghi/snippet/count thuộc scope.
- Export job record lưu requester, report ID, field set, version, expiry và policy trạng thái.
- Worker không lấy tenant, field set hay approved=true từ message tự do; nhận jobId, đối chiếu nguồn có thẩm quyền.
- File output private, ownership theo tenant/job, download broker có authorization.
- Plugin chỉ nhận selected view, capability và quota; không có raw secret.
- Webhook event schema giảm tối đa, subscriber access được rà soát.
- Log/trace không chứa raw payload, token hoặc URL ký sẵn.
- CI/CD, policy admin và dữ liệu từ backup có quyền riêng.
- Có kiểm thử negative, concurrency, revoke và fault injection.

## 21. Kỹ thuật kiểm thử để bắt exposure không nhìn thấy ở API chính

Một review chỉ đọc file controller thường không đủ. Cần kết hợp nhiều tầng test.

### 21.1. Contract test theo output schema

Tạo entity test chứa **sentinel values** ở trường nhạy cảm:

~~~typescript
const secretSentinels = {
  internalReviewNotes: "SENTINEL_PRIVATE_REVIEW_91",
  storageKey: "SENTINEL_INTERNAL_OBJECT_KEY_92",
  signingProviderToken: "SENTINEL_PROVIDER_TOKEN_93"
};

test("reader response không chứa field nội bộ", async () => {
  const response = await api.getDocument(
    fixtures.userWithReadPermission,
    fixtures.documentWithSentinels
  );

  expect(response.status).toBe(200);
  const serialized = JSON.stringify(response.body);

  for (const sentinel of Object.values(secretSentinels)) {
    expect(serialized.includes(sentinel)).toBe(false);
  }

  expect(Object.keys(response.body).sort()).toEqual(
    ["content", "id", "title", "updatedAt"].sort()
  );
});
~~~

Đây là **mã minh họa**. Fixture thật phải gắn sentinel vào dữ liệu thực và bảo đảm operation ALLOW đi qua serializer thật; tránh test PASS giả vì dữ liệu không bao giờ được nạp.

### 21.2. Negative test theo subject/tenant/field

Với user A và B:

- A đọc document B: không có content hoặc metadata ngoài quyền.
- A đọc document A nhưng chỉ có quyền preview: không có full content.
- Reviewer có quyền notes: được đúng field được cấp, không có raw secret.
- User mới bị thu hồi role: cache/export/download tuân thủ chính sách thời gian.

### 21.3. Kiểm tra secondary consumers

Truy vấn test topic, search index, generated CSV/PDF, object storage, CDN, audit, logs, trace và webhook test receiver. Kiểm tra có sentinel/PII vượt policy hay không. **Không gửi secret thật làm sentinel**.

### 21.4. Test side effect và năng lực gián tiếp

Dù response không chứa raw storageKey, API có thể trả presigned URL có quyền rộng; test phải dùng URL với sai method/object/hết TTL. Nếu plugin không nhận secret nhưng có endpoint gọi KMS Sign tùy ý, vẫn có exposure capability. Kiểm tra **hành động mà interface cho phép**, không chỉ số byte trả về.

## 22. Ma trận kiểm thử data exposure qua interface

Bảng dưới đây là bộ tình huống tham chiếu. Chọn test liên quan kiến trúc thật; thực hiện trong môi trường được phép với fixture và credential thử nghiệm.

| ID | Interface / kịch bản | Kỳ vọng có thể kiểm chứng |
|---|---|---|
| **DX-01** | REST detail user A đọc document tenant B. | Không trả content/metadata ngoài quyền. |
| **DX-02** | REST user A đọc document A nhưng thiếu quyền xem notes. | internalReviewNotes không xuất hiện. |
| **DX-03** | Bổ sung field secret mới vào ORM entity. | Response schema vẫn chỉ có allowlist. |
| **DX-04** | Serialize entity có nested owner/privateEmail. | Không lộ field từ relation/lazy loader. |
| **DX-05** | Client yêu cầu field không được cấp qua sparse fields. | Không trả field trái quyền. |
| **DX-06** | GraphQL truy vấn nested owner.privateEmail/securityNotes. | Resolver kiểm tra field/object auth hoặc từ chối. |
| **DX-07** | GraphQL dùng alias/batching/DataLoader nhiều user. | Không tái sử dụng dữ liệu cross-principal. |
| **DX-08** | List/search có tài liệu ngoài quyền. | Record, snippet, count/facet chỉ trong scope. |
| **DX-09** | Pagination/cursor theo ID tài liệu ngoài quyền. | Không rò metadata trái policy. |
| **DX-10** | API 403/404 cho tài nguyên bí mật. | Không có body/header nhạy cảm hoặc side effect trái quyền. |
| **DX-11** | Bật exception/debug trong môi trường thử. | Response không chứa stack, query, token hoặc config. |
| **DX-12** | Request chứa token/sentinel PII được log. | Logs/traces/APM không chứa raw dữ liệu bị cấm. |
| **DX-13** | Error xảy ra khi gọi provider với credential test. | Token/URL bí mật không bị lộ qua lỗi và audit. |
| **DX-14** | A tạo response cache, B gọi cùng URL. | B không nhận dữ liệu A từ cache/CDN. |
| **DX-15** | Thu hồi quyền hoặc đổi owner sau khi cache ALLOW. | Quyền hết hiệu lực theo SLA/TTL đã định. |
| **DX-16** | Export CSV bởi user read-only. | Chỉ field được cấp cho quyền export, không full entity. |
| **DX-17** | Export PDF/Office/ZIP có metadata ẩn. | Không chứa trường/file/metadata bị cấm. |
| **DX-18** | User A dùng jobId/output object của B. | Không thể tải hoặc suy metadata ngoài quyền. |
| **DX-19** | Presigned URL đổi method/key hoặc dùng sau TTL. | Không vượt action/object/thời hạn được cấp. |
| **DX-20** | Log hoặc email chứa presigned URL. | Không có link nhạy cảm trái policy trong secondary channel. |
| **DX-21** | Event DocumentUpdated phát sau thêm field DB. | Topic chỉ chứa event schema tối thiểu được duyệt. |
| **DX-22** | Consumer/analytics role ít quyền đọc topic chứa PII. | ACL/data contract ngăn đọc ngoài scope. |
| **DX-23** | CDC/data lake nhận field mới được phân loại restricted. | Pipeline kiểm soát field và quyền truy cập. |
| **DX-24** | Plugin được cấp selected document A. | Không nhận data B, raw token, host config hoặc DB client. |
| **DX-25** | Plugin dùng stale handle từ job khác. | Capability binding/expiry không cho đọc dữ liệu. |
| **DX-26** | Browser extension/page gửi message giả. | Host không trả privileged data chỉ dựa vào message. |
| **DX-27** | Provider webhook nhận payload. | Không có PII/content ngoài contract vendor đã duyệt. |
| **DX-28** | KMS signing proxy nhận payload tùy ý. | Không cấp chữ ký ngoài operation/key được phép. |
| **DX-29** | Policy trả DENY/INDETERMINATE. | Không serialize, export hoặc gửi data bảo vệ. |
| **DX-30** | Field-level obligation không được hỗ trợ. | Không rơi về full response; fail secure. |
| **DX-31** | Update profile với isAdmin/tenantId/verifiedEmail. | Không mass-assign field đặc quyền. |
| **DX-32** | Shared mutable object/cache được request khác sửa. | Dữ liệu/role tenant khác không thay đổi. |
| **DX-33** | Worker export sau khi requester bị thu hồi quyền. | Hành vi theo revoke/job policy, không có leak ngoài scope. |
| **DX-34** | Data owner đổi version giữa decision và fetch. | Recheck/version guard ngăn dùng quyền sai context. |
| **DX-35** | Worker có quyền DB rộng thử đọc trực tiếp ngoài API. | Data-plane policy/IAM giới hạn blast radius như thiết kế. |
| **DX-36** | Test đối chứng user được quyền hợp lệ. | Chỉ dữ liệu đúng field được trả, hệ thống thử thực sự hoạt động. |

### 22.1. Cách đo một test thành công

Không chỉ kiểm tra HTTP status hoặc schema. Với những luồng phức tạp, cần quan sát **đích thực sự nhận dữ liệu nào**:

- JSON/body/header/cookie/trailer trả tới client.
- Bytes và metadata của file export/download.
- Messages trong topic, DLQ và các subscriber.
- Cache entry/CDN response theo danh tính.
- Log/trace/metric labels, support/crash bundle.
- Provider webhook/outbound HTTP.
- Query thực tế theo tenant/field và capability bị cấp.
- Dữ liệu còn tồn tại sau thu hồi/retention.
- Side effect đã xảy ra trước khi trả DENY/ERROR hay chưa.

**Không có sentinel trong log** chỉ có ý nghĩa khi test chứng minh đường log thật đã chạy và dữ liệu mẫu được đưa vào đúng điểm cần kiểm tra.

## 23. Quy trình review interface theo từng lớp

Một buổi review có thể thực hiện như sau.

### Bước 1. Xác định use case và audience

Ví dụ: user tải preview báo cáo, nhân viên compliance xem notes, worker tạo export và plugin đọc một tài liệu được chọn. Ghi rõ subject, tenant, purpose, action và expected output.

### Bước 2. Liệt kê dữ liệu, classification và owner

Lập field inventory cho entity, nested relation, file metadata và derived data. Chỉ rõ ai sở hữu policy cho từng field, đặc biệt dữ liệu cá nhân, secret và thông tin điều tra nội bộ.

### Bước 3. Kiểm kê mọi interface

REST, GraphQL, gRPC, worker/event, search, cache, file, webhook, plugin, log, support và control plane. Không bỏ các đường cũ hoặc công cụ nội bộ.

### Bước 4. Vẽ trust boundary và đường sao chép

Ghi ai gửi/nhận, kênh xác thực, nơi lưu, bên thứ ba và các bản sao thứ cấp. Lấy deployment/IAM/ACL thực tế làm căn cứ; không dựa hoàn toàn vào sơ đồ lý tưởng.

### Bước 5. Định nghĩa allowlist theo action và field

Ví dụ view list, detail, export, admin audit khác nhau. Xác định điều kiện source data, masking, audience và obligations.

### Bước 6. Kiểm tra enforcement

Object authorization, field authorization, row filtering, output schema projection, tenant isolation, cache key, worker reauthorization, download policy và quyền dữ liệu nền.

### Bước 7. Review lỗi và thời gian

DENY/INDETERMINATE, unknown provider outcome, retry, revocation, stale cache, TOCTOU, URL TTL, log failure, schema migration.

### Bước 8. Kiểm tra side channel và đường phụ

Search count/snippet, error differences, metadata PDF, nested GraphQL, support tools, direct DB/storage, event subscriber mới và data lake.

### Bước 9. Viết negative test và đối chứng ALLOW

Dùng user A/B, field sentinel, object ID ngoài quyền, plugin scope hẹp, kiểm thử với dữ liệu xuất và logs; test đối chứng cho luồng hợp lệ.

### Bước 10. Ghi quyết định và quy trình đổi schema

Owner của mỗi data contract, người review thay đổi, test CI cần chạy, policy retention, exception được duyệt, rủi ro còn lại và ngày đánh giá lại.

## 24. Checklist ngắn để dùng trong pull request hoặc design review

- [ ] Interface có định nghĩa **audience, action, data purpose, tenant/resource scope**?
- [ ] Response là DTO/view allowlist, không trả trực tiếp entity hoặc ORM relation nhạy cảm?
- [ ] Có kiểm soát object-level và field-level authorization cho những trường phân quyền khác nhau?
- [ ] Các trường mới của schema nội bộ không tự xuất hiện ở public output?
- [ ] List/search/aggregate/count/snippet chỉ dùng dữ liệu được phép?
- [ ] GraphQL nested resolver, DataLoader và gRPC response có cùng semantics quyền?
- [ ] Error/header/redirect/stack trace không lộ dữ liệu hoặc capability?
- [ ] Log/tracing/metrics/crash/report/support được tối thiểu hóa và kiểm soát quyền xem?
- [ ] Cache/CDN phân tách theo principal/tenant/context, TTL/revoke phù hợp?
- [ ] Event, CDC, webhook, topic/subscriber được giới hạn dữ liệu và quyền?
- [ ] Export/attachment kiểm tra cả content lẫn metadata, file/output ownership?
- [ ] URL ký sẵn có action/object/TTL đúng và rủi ro thu hồi được nêu rõ?
- [ ] Plugin/extension chỉ nhận capability và selected view, không nhận raw secret?
- [ ] Secret, KMS key và signing operation không bị phơi lộ vô ý?
- [ ] Policy timeout, unsupported field mask hoặc thiếu metadata không biến thành full output?
- [ ] Thu hồi quyền, race, retry và job đến muộn có chính sách rõ?
- [ ] Có test A/B, sentinel, side effect, secondary consumers và đối chứng ALLOW?
- [ ] Người sở hữu data contract và điều kiện cần re-review đã được ghi?

Checklist không thay thế threat modeling. Nó giúp tránh một lỗi phổ biến: code đã review authorization ở controller nhưng **những đường phát dữ liệu thứ cấp không có người chịu trách nhiệm**.

## 25. Mẫu ADR: giới hạn data exposure của Document interface

~~~text
Tiêu đề:
  Data exposure contract cho Document API và các đường phát dữ liệu

Bối cảnh:
  ORM DocumentEntity chứa field public, internal và secret.
  REST, GraphQL, export, search, plugin, log và event có thể
  sử dụng cùng entity; việc thêm field mới có nguy cơ tự lộ.

Tài sản:
  Nội dung document, PII owner, internalReviewNotes,
  storage key/URL, integration credentials, tenant boundaries.

Threat model:
  User hợp lệ có thể đoán documentId và tùy biến truy vấn.
  Một plugin hoặc consumer ít quyền có thể bị chiếm.
  Cache, observability vendor, topic subscriber và CI/CD
  là các kênh có quyền truy cập khác nhau.

Quyết định:
  Public output dùng DTO/view allowlist theo action/audience.
  Policy trả object/field scope; PEP áp dụng cả content và masking.
  Không serialize raw entity hoặc secret ra API/event/log/plugin.
  Search/filter/aggregate trên dữ liệu trong scope.
  Export và download dùng data contract/ownership riêng.

Trust boundaries:
  Client ↔ API, API ↔ DocumentAccess, worker ↔ storage,
  producer ↔ topic/consumers, host ↔ plugin, SaaS ↔ vendor,
  app runtime ↔ observability, CI/CD ↔ data contract.

Enforcement:
  Verified identity + authorization theo subject/action/resource.
  Field schema allowlist; nested resolver authorization.
  Job registry scope; private output; download broker.
  IAM/DB/storage hạn quyền để giảm đường bypass.
  Redaction/minimal event và log ở nơi phát.
  Cache/CDN theo ngữ cảnh và chính sách TTL/revocation.

Failure/revocation:
  DENY/INDETERMINATE không xuất data nhạy cảm.
  Unsupported field obligation không trả full object.
  Role/owner/policy đổi phải có cache invalidation theo SLA.
  Presigned URL có giới hạn TTL; không hứa revoke tuyệt đối.
  Export đang chạy xử lý theo policy đã thống nhất.

Bằng chứng:
  DX-01..DX-36 phù hợp; sentinel tests, contract tests,
  GraphQL nested tests, secondary consumer scans,
  file metadata checks, cache cross-user và IAM direct-path tests.

Đánh đổi:
  Tăng số response DTO, policy checks, storage/broker controls;
  giảm nguy cơ thay schema vô ý làm lộ dữ liệu.
  Log ít dữ liệu hơn có thể cần correlation ID và audit chuẩn.

Rủi ro còn lại:
  Side channel suy diễn/timing, dữ liệu đã phát sang vendor,
  credential của service bị chiếm, cấu hình IAM sai,
  bản sao cache cũ và quyền truy cập qua control plane.

Quản trị:
  Domain data owner, security reviewer, platform owner.
  Re-review khi thêm field, endpoint, consumer, plugin,
  export format, provider, cache/CDN rule hoặc policy mới.
~~~

## 26. Những ngộ nhận thường gặp

**“Đã kiểm tra quyền đọc document thì trả toàn bộ entity là được.”** Object authorization không tự quyết định quyền của từng field hoặc việc export. Hợp đồng response phải phù hợp operation.

**“Frontend đã giấu trường nhạy cảm nên dữ liệu an toàn.”** Nếu JSON gửi xuống browser vẫn chứa trường đó, người dùng có thể đọc từ network response. Masking cần ở server/owner boundary.

**“Đặt private cho field là đủ.”** ORM serializer, getter hoặc DTO mapping có thể làm field xuất hiện. Private ở compile time không thay runtime permission.

**“Schema được mô tả trong OpenAPI nghĩa là runtime không thể trả thêm field.”** Mô tả API không tự thực thi projection; cần output validation/serialization và regression test.

**“GraphQL introspection đã tắt thì không ai tìm được field.”** Ẩn introspection không phải authorization. Nested resolvers và schema vẫn cần chính sách field.

**“Chỉ có content nhạy cảm, metadata không quan trọng.”** Existence, count, owner, timestamp, search snippet, object key có thể là thông tin đáng bảo vệ.

**“Event chỉ dùng nội bộ nên gửi full entity cho tiện.”** Topic có nhiều consumer, retention, replay và replication. Data minimization ở event giảm phạm vi lộ.

**“Logs và traces không phải interface sản phẩm.”** Observability thường là dữ liệu rời process và đi tới hệ thống/vendor khác. Phải kiểm soát tại nguồn và nơi lưu.

**“Cache chỉ ảnh hưởng hiệu năng.”** Cache key sai context có thể trả data của user khác; dữ liệu cũ có thể vượt SLA thu hồi.

**“Đã dùng presigned URL thì file được kiểm tra quyền mỗi lần tải.”** URL thường là bearer capability trong thời hạn; phải cân nhắc giới hạn chia sẻ và thu hồi.

**“Mọi field trong DTO đều nên cho update.”** Quyền đọc và quyền ghi khác nhau; mass assignment có thể thay role, tenant, state.

**“Deny trả HTTP 403 chứng minh không có exposure.”** File, event, trace hoặc external call có thể đã chứa dữ liệu trước phản hồi; phải kiểm tra dữ liệu đến các đích phụ.

**“Sandbox plugin tự ngăn lộ dữ liệu.”** Nếu plugin được cấp full document/host token, sandbox không cắt khả năng nó đọc/gửi dữ liệu được cấp. Cần capability và data minimization.

**“Càng nhiều redaction regex càng an toàn.”** Redaction có thể bỏ sót hoặc xóa sai dữ liệu; ưu tiên allowlist theo schema, giảm dữ liệu ở nguồn và test thực tế.

## 27. Câu hỏi tự đánh giá

1. Data exposure trực tiếp, gián tiếp và phơi lộ capability khác nhau như thế nào?
2. Vì sao một API đã xác minh người dùng và document ownership vẫn có thể lộ trường internalReviewNotes?
3. Encapsulation đóng vai trò gì trong việc giới hạn dữ liệu rời component sở hữu?
4. Tại sao return ORM entity trực tiếp có thể lộ dữ liệu sau một migration thêm cột?
5. Field-level authorization khác object-level authorization ra sao? Nêu một action cần cả hai.
6. Vì sao một TypeScript interface chỉ có ba field không đảm bảo JSON runtime chỉ có ba field?
7. Dùng response DTO allowlist giúp giảm rủi ro gì? Nó chưa giải quyết loại rủi ro nào?
8. Vì sao không nên tin allowedFields do client gửi làm quyết định được cấp quyền?
9. Trong GraphQL, vì sao nested resolver phải kiểm tra quyền riêng và DataLoader phải quan tâm principal?
10. Tắt introspection có thể thay thế field authorization không?
11. Vì sao một API search không trả documentBody vẫn có thể tiết lộ tài liệu bí mật qua count/snippet?
12. Trả 404 thay 403 có luôn là phương án an toàn nhất không? Cần xét những ngữ cảnh nào?
13. Những dữ liệu nào thường bị lộ qua stack trace, error response và request log?
14. Tại sao redaction tại log sink có thể chưa đủ nếu raw token đã tới vendor?
15. Một cache key chỉ dùng URL có thể làm lộ dữ liệu của user A sang B thế nào?
16. Khi quyền bị thu hồi, TTL và invalidation của cache/URL ký sẵn phải đáp ứng điều kiện gì?
17. Một event DocumentUpdated nên mang full entity hay event ID/object reference? Những đánh đổi gì?
18. Vì sao publish đúng topic không tự chứng minh consumer có quyền đọc mọi PII trong message?
19. Phân biệt quyền preview, export và download. Vì sao không thể tái sử dụng một full entity serializer?
20. Một file PDF có thể lộ gì ngoài nội dung hiển thị bằng mắt?
21. Một presigned URL có thể trở thành capability nhạy cảm như thế nào?
22. Trong plugin host, cần đưa những dữ liệu và operation tối thiểu nào cho chức năng OCR một file?
23. Vì sao một signing service dùng KMS có thể bị lạm dụng dù private key không được export?
24. Read DTO và write DTO khác nhau về kiểm soát field như thế nào?
25. Khi job export chạy sau thời điểm user bị thu hồi role, cần định nghĩa chính sách ở những giai đoạn nào?
26. Một review tốt cần kiểm tra những secondary consumers nào ngoài API JSON?
27. Dùng field sentinel và test đối chứng ALLOW như thế nào để tránh test PASS giả?
28. Những trường hợp nào cần dùng data-plane IAM/RLS để bổ sung cho projection ở ứng dụng?
29. Hãy viết một boundary record cho luồng document → observability vendor: nguồn, dữ liệu, quyền đọc, retention và kiểm thử.
30. Lập một ADR ngắn để chuẩn hóa Document interface cho REST, GraphQL, search và export của SaaS nhiều tenant.

**Kết luận:** **Review data exposure qua interface** là kiểm tra không chỉ **người gọi có quyền truy cập đối tượng hay không**, mà còn **dữ liệu, trường, metadata và capability nào thực sự rời ranh giới sở hữu**, tới ai, bằng kênh nào và tồn tại trong bao lâu. Encapsulation có giá trị khi owner cung cấp những view và operation có mục đích rõ, không phát raw entity/secret, thực thi phân quyền theo đối tượng và trường, và bảo vệ mọi đường phát dữ liệu phụ như event, logs, search, cache, export, URL ký sẵn và plugin. Kết hợp **allowlist output contract, least privilege, secure defaults, fail secure, defense in depth, trust-boundary review và kiểm thử theo kết quả thực tế** giúp giảm lộ dữ liệu ngoài ý muốn ngay từ thiết kế, kể cả khi hệ thống phát triển thêm field, client hoặc integration mới.
