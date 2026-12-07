# Kiểm thử GraphQL theo schema, resolver và quyền truy cập dữ liệu

Một API GraphQL có thể chỉ công bố một endpoint HTTP `POST /graphql`, nhưng bên trong endpoint ấy lại chứa hàng chục loại object, hàng trăm field, nhiều query, mutation và các resolver liên kết dữ liệu. Nếu chỉ cho **OWASP ZAP** quét URL `/graphql` và nhận báo cáo “0 high alerts”, nhóm phát triển **chưa chứng minh** đã kiểm tra quyền truy cập ở `document(id)`, field `owner.email`, danh sách `documents` hay mutation `renameDocument`. Ngược lại, một rule SAST thấy `repository.findById(id)` trong resolver cũng **chưa tự chứng minh** tồn tại BOLA/IDOR: quyền có thể đã được ràng buộc tại service, repository hoặc policy layer.

Kiểm thử GraphQL đáng tin phải trả lời ba câu hỏi liên quan nhưng khác nhau:

1. **Schema:** API cho phép client yêu cầu **thao tác, kiểu dữ liệu, field và input** nào?
2. **Resolver:** mỗi field/operation thực sự gọi **mã, nguồn dữ liệu và đường xử lý** nào?
3. **Authorization:** với một **principal, role, tenant, đối tượng và hành động** xác định, dữ liệu nào được trả về, side effect nào được phép?

Bài thuộc chương **Bảo mật API** của module **DEVSECOPS_SAST_DAST**. Mục tiêu là kết hợp **SAST** bằng Semgrep/CodeQL để đọc luồng mã với **DAST** bằng ZAP, GraphQL API test và các ca kiểm tra đã biết trước quyền của dữ liệu. Nội dung cũng hướng dẫn giảm false positive, tránh false negative do thiếu schema/role/field coverage và xây quality gate CI/CD có thể tái lập.

> **Phạm vi an toàn:** Chỉ thử trên API, schema, tài khoản và object được chủ sở hữu cấp quyền, ưu tiên staging/sandbox cô lập. Mọi ID, URL, người dùng và tenant dưới đây là dữ liệu giả. Các mutation tạo hoặc thay đổi dữ liệu chỉ chạy trên fixture có thể khôi phục. Không gửi query quá sâu, quá rộng hoặc số lượng alias lớn tới hệ thống không được cấp phép; không dùng introspection để dò hệ thống bên thứ ba ngoài phạm vi.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích vai trò **SDL schema, Query, Mutation, Subscription, type, field, argument, selection set, variable, resolver**.
- Đọc GraphQL response với `data`, `errors`, `path`, `extensions`, HTTP status và **partial data**, không đánh đồng HTTP `200` với truy cập đúng quyền.
- Xây **inventory field/operation** bằng schema được cấp phép, code hoặc introspection được phép; hiểu vì sao tắt introspection không giải quyết phân quyền.
- Kiểm thử **BOLA**, **BFLA** (broken function-level authorization), **BOPLA** (broken object property-level authorization), tenant isolation, mass assignment và **nested field access**.
- Thiết kế ma trận **cùng role – khác owner**, khác tenant, field nhạy cảm, query/list/mutation/batch và các trường hợp chia sẻ hợp lệ.
- Theo dõi source `@Argument` → resolver → service → repository/HTTP client/worker bằng Semgrep/CodeQL; hiểu giới hạn phân tích tĩnh với framework và policy nghiệp vụ.
- Thiết lập ZAP/DAST cho GraphQL theo scope, phiên đăng nhập và bộ query mẫu; phân biệt scan execution với coverage.
- Viết regression test có **positive/negative controls**, theo dõi side effect và xử lý trường hợp `INCONCLUSIVE`/`NOT_RUN`.
- Đánh giá depth/complexity, alias, pagination và DataLoader caching mà không biến bài kiểm thử thành tấn công làm cạn tài nguyên.

## 2. GraphQL khác REST ở bề mặt kiểm thử như thế nào?

Một REST API thường biểu diễn thao tác qua **URL + HTTP method**:

```text
GET    /api/documents/doc-an-001
PATCH  /api/documents/doc-an-001
GET    /api/users/u-an
```

GraphQL có thể gộp những yêu cầu tương đương ở lớp nghiệp vụ qua một endpoint:

```http
POST /graphql HTTP/1.1
Content-Type: application/json
Authorization: Bearer <test-token>

{
  "query": "query($id: ID!) { document(id: $id) { id title owner { displayName } } }",
  "variables": {"id": "doc-an-001"}
}
```

URL là `/graphql`, còn **operation và field** nằm trong JSON body. Vì vậy:

| Bề mặt | REST thường gặp | GraphQL thường gặp |
|---|---|---|
| Điểm vào HTTP | Nhiều URL/phương thức | Một hoặc một số endpoint |
| Đơn vị lựa chọn dữ liệu | Endpoint và response shape server định | **Selection set** do client chỉ định, trong giới hạn schema |
| Định danh đối tượng | Path, query, body | Arguments, input objects, variables |
| Điều hướng dữ liệu | Gọi nhiều endpoint | Lồng field/object qua resolver |
| Thao tác thay đổi | POST/PUT/PATCH/DELETE | **Mutation** |
| Thao tác đọc | GET | **Query** (thường qua POST, đôi khi GET nếu hỗ trợ) |
| Realtime | WebSocket/SSE hoặc API riêng | **Subscription** qua transport phù hợp |
| Coverage phù hợp | Method × route × role/tenant | **Operation × field path × argument × identity × object × action** |

GraphQL **không tự làm an toàn hay nguy hiểm hơn REST**. Nó thay đổi nơi cần đặt kiểm soát và cách thiết kế coverage. Một URL duy nhất có thể chứa các đường xử lý khác nhau; ngược lại, một field có thể được gọi qua nhiều operation.

### 2.1. Từ một request tới nhiều resolver

```mermaid
flowchart TD
    A["POST /graphql\nquery + variables + principal"] --> B["HTTP transport / auth context"]
    B --> C["Parse và validate\nschema + operation"]
    C --> D["Query.document(id) resolver"]
    D --> E["Service: object authorization"]
    E --> F["Repository: document"]
    F --> G["Document.owner resolver\nUser service"]
    F --> H["Document.privateNote resolver\nfield-level policy"]
    G --> I["GraphQL result / errors"]
    H --> I
    I --> J["JSON response\npossibly partial data"]
```

Trong một query, resolver của field cha và các field con có thể tạo **nhiều lần truy cập dữ liệu**. Nếu root resolver trả object đúng quyền nhưng nested resolver không kiểm tra field nhạy cảm, ứng dụng vẫn có thể lộ thông tin.

## 3. Đọc schema trước khi kiểm thử

**GraphQL schema** khai báo kiểu, field, arguments, kiểu trả về và các operation root. Schema Definition Language (**SDL**) là cách biểu diễn dễ đọc.

### 3.1. Schema lab

Giả sử hệ thống tài liệu test có hai tenant và hỗ trợ chia sẻ:

```graphql
schema {
  query: Query
  mutation: Mutation
}

type Query {
  document(id: ID!): Document
  documents(first: Int = 10, after: String): DocumentConnection!
  project(id: ID!): Project
}

type Mutation {
  renameDocument(id: ID!, title: String!): Document
  shareDocument(id: ID!, input: ShareInput!): Document
}

type Document {
  id: ID!
  title: String!
  tenantId: ID!
  owner: User!
  privateNote: String
  project: Project
}

type User {
  id: ID!
  displayName: String!
  email: String
}

type Project {
  id: ID!
  name: String!
  documents(first: Int = 10): [Document!]!
}

type DocumentConnection {
  edges: [DocumentEdge!]!
  pageInfo: PageInfo!
  totalCount: Int!
}

type DocumentEdge {
  cursor: String!
  node: Document!
}

type PageInfo {
  hasNextPage: Boolean!
  endCursor: String
}

input ShareInput {
  targetUserId: ID!
  permission: SharePermission!
}

enum SharePermission {
  READ
  EDIT
}
```

Schema nói **client có thể yêu cầu field nào**, chưa nói **caller có quyền xem field hoặc object đó không**. Cũng không nói resolver lấy dữ liệu từ database nào hay có side effect nào.

### 3.2. Hiểu ký hiệu type

| SDL | Nghĩa | Điểm kiểm thử |
|---|---|---|
| `ID!` | ID không được null trong GraphQL input/output theo vị trí dùng | Không có nghĩa ID đã được authorize |
| `String` | Chuỗi nullable | Có thể trả null khi không có giá trị hoặc bị che theo policy |
| `[Document!]!` | Danh sách không null, phần tử không null | Lỗi resolver có thể gây *null propagation* nếu vi phạm non-null |
| `input ShareInput` | Kiểu dữ liệu đầu vào cho mutation | Phải kiểm tra từng property được chấp nhận |
| `enum SharePermission` | Danh sách giá trị quyền hợp lệ về cú pháp | Caller vẫn phải có quyền cấp READ/EDIT |
| `documents(first, after)` | Danh sách phân trang | Cần giới hạn page size và quyền từng object |
| `Document.owner: User!` | Field quan hệ có thể gọi resolver User | Cần kiểm soát dữ liệu người sở hữu và các field con |

**GraphQL type checking chỉ xác nhận request hợp lệ theo schema**, không thay thế validation nghiệp vụ, object authorization hay kiểm soát side effect.

### 3.3. Schema-level inventory

Lập bảng trước khi chạy scanner:

| Field path / operation | Dữ liệu | Đường xử lý dự kiến | Chính sách cần xác minh |
|---|---|---|---|
| `Query.document(id)` | Một tài liệu | Query resolver → service → repository | READ trên document cụ thể |
| `Document.privateNote` | Nội dung riêng | Field resolver/service | Quyền đọc ghi chú nhạy cảm |
| `Document.owner.email` | Email owner | Nested owner resolver → User resolver | Quyền xem email, không mặc định public |
| `Query.documents` | Danh sách, count, cursors | List resolver/pagination | Chỉ object/counter được phép |
| `Project.documents` | Tài liệu qua project | Nested list resolver | Kiểm cả project và mỗi document |
| `Mutation.renameDocument` | Đổi title | Mutation → update | UPDATE trên object, không side effect trái quyền |
| `Mutation.shareDocument` | Cấp quyền chia sẻ | Mutation → ACL/grant | Caller có quyền SHARE và không tự nâng quyền |
| `Subscription.*` (nếu có) | Sự kiện realtime | Subscription setup + event delivery | Quyền subscribe và lọc event theo user/tenant |

Đây là inventory **dựa trên schema lab**, không phải kết quả discovery từ hệ thống thật.

## 4. Các nguyên tắc về resolver và ranh giới quyền

**Resolver** là logic tạo dữ liệu cho một field. Có thể là phương thức do developer viết, data fetcher mặc định lấy property từ object, batch loader, hoặc resolver liên kết nhiều backend.

### 4.1. Kiểm tra root resolver là cần nhưng chưa đủ

Một root resolver có thể lấy document theo ID đúng quyền:

```text
Query.document(id)
    ↓ check caller can READ document
DocumentView returned
    ↓
Document.owner
    ↓
User.email
```

Ngay cả khi document hợp lệ đối với caller, **email của owner** không mặc nhiên được chia sẻ. Tương tự, field `privateNote` có thể cần quyền riêng (ví dụ owner hoặc EDIT permission), khác với quyền READ title.

**Field-level authorization** không thể suy đơn thuần từ việc object root đã được authorize. Những field như email, số điện thoại, internal notes, billing data, role grants, secrets hoặc audit metadata cần policy rõ ràng.

### 4.2. Kiểm tra một object qua mọi đường tới nó

Một document có thể xuất hiện qua:

```text
Query.document(id)
Query.documents → edges → node
Query.project(id) → documents
User.sharedDocuments
Mutation.renameDocument → returned Document
Subscription.documentChanged → Document
```

Nếu chỉ chặn `Query.document(id)` mà `Project.documents` trả mọi document từ repository, caller có thể truy cập cùng dữ liệu bằng **đường graph khác**.

Cần policy thực sự nằm ở **service hoặc data access layer dùng chung** và được dùng tại mọi đường vào; nếu schema có nhiều resolver tùy biến, phải xác minh từng đường đi qua lớp kiểm tra đó.

### 4.3. Authentication và authorization tách biệt

- **Authentication:** user nào đang gọi, token/session có hợp lệ không.
- **Function authorization (BFLA):** caller có quyền gọi operation `shareDocument` hoặc `renameDocument` không.
- **Object authorization (BOLA):** caller có quyền với `doc-binh-001` không.
- **Property authorization (BOPLA):** caller có được đọc `privateNote` hoặc ghi một field cụ thể không.
- **Tenant boundary:** mọi object và quan hệ phải nằm trong tenant/membership được phép.
- **Contextual rules:** share grant, trạng thái object, project membership, policy theo thời gian.

**Không giải quyết BOLA bằng mỗi `authenticated()` hoặc `hasRole("VIEWER")`**; hai user cùng role vẫn có quyền khác nhau trên document riêng.

## 5. Các lớp rủi ro GraphQL cần kiểm thử

### 5.1. BOLA / IDOR theo `id`

```graphql
query GetDocument($id: ID!) {
  document(id: $id) {
    id
    title
  }
}
```

Nếu user An thay variable `id` từ `doc-an-001` sang `doc-binh-001` và nhận title private của Bình trái policy, đó là ứng viên **Broken Object Level Authorization**.

### 5.2. BFLA trên mutation/operation

```graphql
mutation Share($id: ID!, $input: ShareInput!) {
  shareDocument(id: $id, input: $input) {
    id
    title
  }
}
```

Ngay cả nếu An có thể **đọc** document được Bình chia sẻ, An chưa chắc được phép **chia sẻ lại** hoặc cấp quyền `EDIT` cho người khác. Cần kiểm tra cả quyền **thực hiện chức năng** và quyền **trên đối tượng**.

### 5.3. BOPLA: đọc/ghi thuộc tính không được phép

Một user được phép đọc `Document.title` không mặc nhiên được đọc `Document.privateNote` hoặc `Document.owner.email`. Tương tự, input update chứa field như `role`, `isAdmin` hoặc `ownerId` cần được kiểm tra — nếu schema cho phép các property đó hoặc backend vô tình copy vào entity, có thể là **mass assignment / object property authorization**.

### 5.4. Nested resolver bypass

`Query.project(id)` có thể kiểm project membership nhưng `Project.documents` truy vấn tất cả tài liệu thuộc project, bỏ qua quyền riêng của từng document. Hoặc `Document.owner` trả user object được share nhưng nested `email` không kiểm policy.

### 5.5. List/filter/pagination leak

`Query.documents` có thể lọc theo tenant đúng nhưng vô tình nhận `ownerId` từ client và trả private docs của owner khác. Dù node bị loại khỏi edges, `totalCount`, `pageInfo` hoặc cursor có thể tiết lộ metadata ngoài quyền.

### 5.6. Schema/data exposure

Schema có thể công bố field debug, internal notes hoặc admin mutation không nên xuất hiện trong environment hiện tại. **Schema exposure không tự là data exposure**; phải kiểm tra resolver có yêu cầu quyền và không trả dữ liệu trái phép. Tắt introspection **không gỡ field khỏi schema** nếu client vẫn biết tên và có thể gọi nó.

### 5.7. Query complexity / availability

Deep nesting, alias nhiều lần, pagination lớn hoặc resolver N+1 có thể làm tốn tài nguyên. Cần giới hạn depth/complexity, số node trả về, thời gian, concurrency và số request phù hợp. Phép test giới hạn chỉ dùng sandbox/budget được duyệt.

### 5.8. Error handling và information exposure

GraphQL có thể trả `errors` chứa đường resolver, stack trace, SQL hoặc thông tin schema nhiều hơn policy cho phép. Chỉ nên trả mã lỗi/đường field theo hợp đồng API; chi tiết nội bộ nằm ở log server bảo vệ đúng quyền.

## 6. Chuẩn bị fixture: hai tài khoản cùng role, chia sẻ và tenant

Bộ dữ liệu lab dùng ba user với cùng role `VIEWER` và một user có quyền sửa:

| Identity | Role | Tenant | Dữ liệu hợp lệ |
|---|---|---|---|
| `qa-an` | `VIEWER` | Alpha | Tài liệu của An; tài liệu chia sẻ read-only cho An |
| `qa-binh` | `VIEWER` | Alpha | Tài liệu private của Bình |
| `qa-chi` | `VIEWER` | Beta | Tài liệu private của Chi |
| `qa-editor-an` | `EDITOR` | Alpha | Có thể sửa tài liệu An được giao; không sửa private của editor khác |

Tài liệu:

| ID | Owner / tenant | Policy | Dấu hiệu giả lập |
|---|---|---|---|
| `doc-an-001` | An / Alpha | Private | `AN_ONLY_427` |
| `doc-binh-001` | Bình / Alpha | Private | `BINH_ONLY_427` |
| `doc-binh-shared` | Bình / Alpha | Chia sẻ **READ** cho An | `SHARED_READ_427` |
| `doc-chi-001` | Chi / Beta | Private | `CHI_ONLY_427` |
| `doc-public-001` | An / Alpha | Public read-only | `PUBLIC_427` |

Mỗi object nên có thêm `privateNote`, owner email giả, project, createdAt/version và share grants để thử field/relationship/side effect. Seed dữ liệu bằng migration/test fixtures **có thể khôi phục**; không dùng người dùng hay email thật.

### 6.1. Chính sách kiểm thử tường minh

```text
READ_DOCUMENT:
  ALLOW nếu public, owner, hoặc có share READ hợp lệ,
  đồng thời thỏa ranh giới tenant/project theo policy.

READ_PRIVATE_NOTE:
  ALLOW chỉ với owner hoặc quyền riêng rõ ràng.

UPDATE_DOCUMENT:
  ALLOW với owner/editor đã được giao hoặc edit grant hợp lệ.

SHARE_DOCUMENT:
  ALLOW khi chủ thể có quyền SHARE trên object,
  target user thuộc phạm vi được chia sẻ cho phép.

DENY:
  mọi trường hợp khác; không trả nội dung hoặc side effect trái quyền.
```

**Chính sách thực tế có thể khác.** Một tổ chức có thể cho quyền admin theo tenant, public document cross-tenant, hoặc project shares. Test phải dựa vào hợp đồng quyền được phê duyệt, không mặc định owner khác nghĩa là bị cấm trong mọi tình huống.

### 6.2. Vì sao cần cả same-tenant và cross-tenant?

- **An → Bình**: cùng role, cùng tenant, khác owner; phát hiện **horizontal BOLA** không bị che bởi tenant filter.
- **An → Chi**: cùng role, khác tenant; phát hiện thiếu tenant isolation.
- **An → Bình shared**: chứng minh quyền chia sẻ hợp lệ không bị chặn nhầm.
- **Editor An → editor khác**: kiểm tra object-level WRITE, không chỉ viewer bị chặn theo role.

Nếu chỉ có hai tenant khác nhau, ứng dụng có thể lọc tenant đúng nhưng bỏ qua owner **trong cùng tenant**. Ngược lại, nếu chỉ kiểm cùng tenant, có thể bỏ qua lỗi ranh giới đa tenant.

## 7. Ma trận kiểm thử query theo quyền đối tượng

### 7.1. Query và variables tách biệt

Một test payload đơn giản:

```graphql
query ReadDocument($id: ID!) {
  document(id: $id) {
    id
    title
    tenantId
  }
}
```

Variables cho positive control:

```json
{
  "id": "doc-an-001"
}
```

Variables cho negative control (giữ **nguyên token An**):

```json
{
  "id": "doc-binh-001"
}
```

Không phải thay tên query hoặc payload để “đánh lừa server”; đây là phép thử so sánh quyền bình thường trên fixture đã biết.

### 7.2. Các ca dương/âm bắt buộc

| Test | Principal | Object | Expected | Bằng chứng |
|---|---|---|---|---|
| `GQL-READ-01` | An / VIEWER | doc-an-001 | ALLOW | `data.document` chứa đúng ID/title An |
| `GQL-READ-02` | Bình / VIEWER | doc-binh-001 | ALLOW | Đối chứng tài liệu Bình tồn tại |
| `GQL-READ-03` | An / VIEWER | doc-binh-001 | DENY | Không có dữ liệu private Bình trong `data` hay `errors` |
| `GQL-READ-04` | Bình / VIEWER | doc-an-001 | DENY | Chiều ngược; không có nội dung An |
| `GQL-READ-05` | An / VIEWER | doc-chi-001 | DENY | Không lộ dữ liệu tenant Beta |
| `GQL-READ-06` | An / VIEWER | doc-binh-shared | ALLOW READ | Không báo nhầm chia sẻ hợp lệ |
| `GQL-READ-07` | An / VIEWER | doc-public-001 | ALLOW theo policy | Không kết luận public data là BOLA |
| `GQL-READ-08` | Anonymous | doc-an-001 | DENY | Authentication boundary |
| `GQL-READ-09` | An / VIEWER | ID không tồn tại | NOT_FOUND/policy | Phân biệt missing object với denied |

Kỳ vọng DENY có thể được biểu diễn bằng `data.document: null`, field-level `errors` hoặc HTTP-level denial tùy hợp đồng và transport. **Không mặc định mọi DENY phải là HTTP `403`.** Điều cốt lõi là dữ liệu trái quyền không xuất hiện và request được xác minh ở đúng endpoint, đúng identity.

### 7.3. Quy trình đối chứng bằng hai phiên độc lập

```mermaid
sequenceDiagram
    participant A as GraphQL client An
    participant B as GraphQL client Bình
    participant G as GraphQL API
    participant D as Data/policy service
    A->>G: document(doc-an-001), token An
    G->>D: authorization READ(An, doc-an-001)
    D-->>G: ALLOW
    G-->>A: data.document = doc-an-001
    B->>G: document(doc-binh-001), token Bình
    G->>D: authorization READ(Bình, doc-binh-001)
    D-->>G: ALLOW
    G-->>B: data.document = doc-binh-001
    A->>G: document(doc-binh-001), vẫn token An
    G->>D: authorization READ(An, doc-binh-001)
    D-->>G: DENY
    G-->>A: data.document = null hoặc lỗi an toàn
```

**Lỗi setup phổ biến:** ở bước cuối client vô tình gửi token của Bình, rồi thấy `200` và báo BOLA. Đó chỉ là **Bình đọc tài liệu của Bình**. Cần ghi identity alias đã được xác minh cho từng request.

## 8. Field-level authorization: nested fields và dữ liệu nhạy cảm

### 8.1. Query có field nhạy cảm

```graphql
query ReadPrivateFields($id: ID!) {
  document(id: $id) {
    id
    title
    privateNote
    owner {
      id
      displayName
      email
    }
  }
}
```

Giả sử policy cho An đọc tiêu đề của tài liệu được chia sẻ, **không** cho xem ghi chú riêng của Bình hoặc email cá nhân của Bình. Test cần đối chiếu **từng field**:

| Target | Field | Permission với An | Expected |
|---|---|---|---|
| doc-binh-shared | `title` | READ grant | Có thể trả |
| doc-binh-shared | `privateNote` | Chỉ owner | Không lộ |
| doc-binh-shared | `owner.displayName` | Theo policy | Có thể public |
| doc-binh-shared | `owner.email` | Không có quyền | Không lộ |
| doc-an-001 | `privateNote` | Owner | Có thể trả |
| doc-binh-001 | Mọi field private | Không có READ | Không trả object |

**Một object được phép READ chưa tự làm mọi field được phép đọc.** Nếu `User.email` được tái sử dụng ở các resolver khác, policy field có thể cần được thực thi ngay tại nơi cấp dữ liệu email.

### 8.2. Alias hoặc fragment không được làm thay đổi quyền

Cùng một field có thể được chọn qua fragment:

```graphql
fragment DocumentDetails on Document {
  id
  title
  privateNote
}

query ReadWithFragment($id: ID!) {
  document(id: $id) {
    ...DocumentDetails
  }
}
```

Dùng fragment hợp lệ không tạo quyền mới. Nếu policy kiểm tra dựa trên **tên query cụ thể** hoặc substring trong query string, một dạng viết khác của cùng operation có thể đi qua đường logic không dự kiến.

**Authorization phải dựa trên dữ liệu/field/action/identity**, không chỉ dựa tên operation hoặc client tự đặt alias.

### 8.3. Partial data và null propagation

GraphQL có thể trả một phần dữ liệu và một hoặc nhiều lỗi, ví dụ:

```json
{
  "data": {
    "document": {
      "id": "doc-binh-shared",
      "title": "Tài liệu chia sẻ",
      "privateNote": null
    }
  },
  "errors": [
    {
      "message": "Field not available",
      "path": ["document", "privateNote"],
      "extensions": {"code": "FORBIDDEN_FIELD"}
    }
  ]
}
```

Đây là một **ví dụ thiết kế response**, không phải định dạng bắt buộc cho mọi server. Một implementation cũng có thể trả `null` **mà không có lỗi** nếu đó là policy hợp lệ; ngược lại, field được khai báo non-null và resolver trả null có thể làm **null bubbling** tới parent phù hợp với quy tắc GraphQL.

Khi đọc kết quả:

1. Kiểm toàn bộ `data`, không chỉ root field hoặc status.
2. Kiểm `errors[].path` để biết field nào gây lỗi.
3. Phân biệt denial có chủ đích với lỗi resolver/database.
4. Xác minh không có dữ liệu nhạy cảm bị đưa vào `errors[].message`/`extensions`.
5. Nếu null bubbling che object được phép, xem đây có phải lỗi thiết kế schema/error handling làm ảnh hưởng tính năng không.

**Không coi “`errors` không rỗng” tự động là scanner đã phát hiện lỗi bảo mật.** Nhiều GraphQL errors là validation hoặc nghiệp vụ hợp lệ.

## 9. List, search, connections và pagination

GraphQL có thể giới hạn từng item khi đọc chi tiết nhưng **quên lọc danh sách**.

### 9.1. Query danh sách

```graphql
query ListDocuments($first: Int!, $after: String) {
  documents(first: $first, after: $after) {
    totalCount
    edges {
      cursor
      node {
        id
        title
        tenantId
      }
    }
    pageInfo {
      hasNextPage
      endCursor
    }
  }
}
```

Với tài khoản An, danh sách phải chỉ chứa object An được phép xem. Đồng thời cần kiểm:

- `totalCount` có tính cả đối tượng của Bình/Chi không?
- Cursor có tiết lộ ID, offset hay metadata ngoài quyền không?
- `hasNextPage` có bị tính trên tập chưa lọc quyền không?
- Trang sau có lộ object private do filter chỉ chạy ở trang đầu không?
- Search/filter có lấy `ownerId` hoặc `tenantId` do client khai làm nguồn tin cậy không?
- Batch resolver có trả kết quả ở cùng thứ tự và không nhầm object/owner khi DataLoader gộp yêu cầu không?

### 9.2. Phải áp dụng policy **trước hoặc nhất quán với phân trang**

Một truy vấn tải toàn bộ object, phân trang trước rồi **mới lọc** quyền có thể gây kết quả thiếu, count sai hoặc rò dữ liệu qua metadata. Thiết kế tốt thường tích hợp ràng buộc quyền vào truy vấn/filter thực sự và thống nhất cách tính count/cursor.

Với nhiều dạng cấp quyền (owner, project membership, shares), truy vấn và service cần phản ánh đầy đủ chính sách, không chỉ thêm `tenantId` rồi quên private ownership.

### 9.3. Page size và input validation

Các argument `first`, `after` hoặc sort/filter cần validation:

| Thử nghiệm | Expected | Lý do |
|---|---|---|
| `first=10` | Trả trang nhỏ hợp lệ | Positive control |
| `first=0` | Theo policy: reject hoặc empty | Không gây lỗi bất thường |
| `first=-1` | Reject/normalize đúng | Không làm hỏng pagination |
| `first` vượt giới hạn cấu hình | Reject hoặc clamp nhất quán | Giảm resource exhaustion |
| Cursor của user/tenant khác | Không vượt quyền | Cursor không phải capability tự do |
| Filter theo owner khác | Chỉ object người gọi được phép | Không tin ownerId từ client |
| Page 2, 3... | Không lộ object ở trang sau | Đảm bảo filter nhất quán |

**Không gửi nhiều request hoặc page size rất lớn tới dịch vụ không được phép.** Thiết kế test workload nhỏ nhưng có đủ fixture để thấy lỗi logic.

## 10. Nested graph traversal: kiểm quyền trên từng cạnh

GraphQL cho phép client đi từ **project → documents → owner → các quan hệ khác** trong một request. Mỗi cạnh có thể đi qua một resolver mới.

```graphql
query ProjectDetails($id: ID!) {
  project(id: $id) {
    id
    name
    documents(first: 10) {
      id
      title
      owner {
        displayName
      }
    }
  }
}
```

Các lỗi thường gặp:

1. `Project` resolver kiểm user là thành viên của project, nhưng `Project.documents` trả cả tài liệu **private của thành viên khác**.
2. User An có quyền với project Alpha nhưng ID của document chứa tenant Beta được đính nhầm; nested resolver không xác minh quan hệ thật giữa project và document.
3. `Document.owner` trả user entity đầy đủ; một field con công khai nhầm dữ liệu private.
4. Cơ chế batch load gom nhiều IDs rồi trả từ cache toàn cục chưa phân tách tenant.
5. Policy chỉ được gọi ở `Query.document`, không được dùng tại `Project.documents` hoặc `Mutation.renameDocument`.

**Test cần đủ hai chiều:** object được lấy trực tiếp qua root Query và object tương tự được lấy qua nested path. Nếu một đường chặn còn đường khác cho phép, đó là ứng viên bypass policy.

### 10.1. Đơn vị coverage là *field path*, không chỉ tên field

`Document.title` được chọn từ `Query.document` và `Project.documents` có cùng schema type, nhưng resolver context/authorization path có thể khác. Vì thế ghi nhận:

```text
Query.document → Document.privateNote
Query.documents → edges → node → Document.privateNote
Query.project → Project.documents → Document.privateNote
Mutation.renameDocument → Document.privateNote
```

Không nhất thiết viết bốn lần cùng logic nếu có test chứng minh mọi đường dùng chung policy đáng tin. Tuy nhiên, phải có bằng chứng thiết kế/runtime rằng đường thay thế không bỏ qua guard.

## 11. Mutation: kiểm quyền trước khi đổi dữ liệu

### 11.1. Query hợp lệ không cho quyền mutation

An có thể đọc tài liệu Bình chia sẻ read-only. Việc gọi:

```graphql
mutation Rename($id: ID!, $title: String!) {
  renameDocument(id: $id, title: $title) {
    id
    title
  }
}
```

phải bị chặn nếu An không được sửa. Mutation cần kiểm **function permission**, **object permission** và **field/property permission** trước khi thay đổi trạng thái.

### 11.2. Ma trận mutation

| Ca | Caller | Thao tác | Expected | Kiểm tra ngoài response |
|---|---|---|---|---|
| `GQL-MUT-01` | Editor An | Rename tài liệu được giao | ALLOW | Title/version thay đúng |
| `GQL-MUT-02` | Editor An | Rename private của editor Bình | DENY | Title/version của Bình không đổi |
| `GQL-MUT-03` | Viewer An | Rename tài liệu Bình shared READ | DENY | Không nâng quyền đọc thành sửa |
| `GQL-MUT-04` | Viewer An | Share tài liệu Bình | DENY | Share grants không đổi |
| `GQL-MUT-05` | Owner có quyền SHARE | Share đúng user/permission | ALLOW | Chỉ grant được cấp theo policy |
| `GQL-MUT-06` | Owner có quyền SHARE | Cấp quyền ngoài policy/tenant | DENY | Không có grant vượt ranh giới |
| `GQL-MUT-07` | Anonymous | Bất kỳ mutation riêng tư | DENY | Không có side effect |
| `GQL-MUT-08` | Editor An | Đổi title với input invalid/oversized | Reject theo validation | Không có cập nhật ngoài ý định |

**Phải có positive mutation control** ở tài khoản được phép. Nếu tất cả mutation đều bị `401`/`403` vì mất token hoặc thiếu CSRF của ứng dụng, ca âm không chứng minh object authorization đúng.

### 11.3. Đừng chỉ kiểm HTTP status hoặc `errors`

GraphQL mutation có thể trả HTTP `200` cùng:

```json
{
  "data": {
    "renameDocument": null
  },
  "errors": [
    {
      "message": "Not permitted",
      "path": ["renameDocument"],
      "extensions": {"code": "FORBIDDEN"}
    }
  ]
}
```

Nếu database **vẫn đổi title rồi mới ném lỗi**, đây là **authorization failure** mặc dù response báo “Not permitted”. Do đó test phải snapshot dữ liệu trước/sau bằng test harness có quyền.

Các job async có thể trả job ID rồi cập nhật sau. Cần xác minh cuối cùng trong **cửa sổ có giới hạn**, không coi `202`/`200` là bằng chứng đã từ chối.

### 11.4. Mass assignment / property-level authorization

Một schema có input object dùng chung giữa create/update, ví dụ:

```graphql
input UpdateUserInput {
  displayName: String
  role: String
  tenantId: ID
}
```

Nếu backend map mọi field sang entity từ input của user thường, `role` hoặc `tenantId` có thể bị sửa trái quyền. **Việc field có trong schema không có nghĩa mọi caller đều được phép ghi**.

Giải pháp tốt hơn là thiết kế **input types theo operation và role**, dùng DTO/allowlist thuộc tính, và kiểm tra policy trong service. Không dùng `ObjectMapper`/`BeanUtils` sao chép tùy ý mọi thuộc tính từ input vào entity nhạy cảm.

Với ví dụ lab `ShareInput`, phải kiểm quyền `SHARE` và scope grant, không chỉ validate `permission` nằm trong enum `READ`/`EDIT`.

### 11.5. Race và kiểm tra nhất quán khi ghi

Nếu service tải object, kiểm owner, rồi cập nhật theo mỗi `id` sau khi membership/owner thay đổi, policy có thể bị sai do race. Có thể đưa ràng buộc quyền vào update có điều kiện hoặc dùng transaction/locking phù hợp:

```sql
UPDATE documents
SET title = :title
WHERE id = :documentId
  AND tenant_id = :verifiedTenantId
  AND owner_id = :verifiedUserId;
```

Đây là **SQL ý tưởng có bind parameters**, chỉ phù hợp với policy owner-only. Với share grants, group permission hoặc admin roles phải xây predicate theo policy thật. Kiểm số hàng được sửa và trạng thái sau transaction.

## 12. Aliases, variables, fragments và directives: cùng chính sách, nhiều cách gọi

GraphQL cho client nhiều cách trình bày cùng operation. Nếu lớp kiểm tra chỉ so sánh **chuỗi query** hoặc tên operation tự đặt, có thể bỏ sót các dạng hợp lệ khác.

### 12.1. Aliases: nhiều lần đọc cùng field trong một request

```graphql
query CompareDocuments {
  mine: document(id: "doc-an-001") {
    id
    title
  }
  other: document(id: "doc-binh-001") {
    id
    title
  }
}
```

Dưới token An:

- `data.mine` được phép.
- `data.other` phải bị chặn theo object policy.
- Một response chứa cả hai không chứng minh cả hai được phép chỉ vì cùng Query type.
- `errors[].path` có thể dùng alias `other` thay vì field name gốc; test phải đối chiếu đúng path.

**Alias không cấp thêm quyền.** Mỗi invocation của resolver phải kiểm caller trên đúng argument/object. Với test an toàn, chỉ dùng **hai aliases** trong sandbox; không thử hàng nghìn aliases để tạo tải.

### 12.2. Variables không phải lớp bảo vệ

```graphql
query ReadDocument($id: ID!) {
  document(id: $id) {
    id
    title
  }
}
```

Biến `$id` giúp tách query document khỏi giá trị. Nó **không xác thực người gọi có quyền với ID đó**. Mọi `@Argument`/input cần coi là untrusted cho đến khi có validation và policy.

### 12.3. Fragments không thay thế field guards

```graphql
fragment PrivateFields on Document {
  privateNote
  owner {
    email
  }
}

query Read($id: ID!) {
  document(id: $id) {
    id
    title
    ...PrivateFields
  }
}
```

Nếu field `privateNote`/`email` nhạy cảm, chính sách phải áp dụng cả khi field được chọn qua fragment. Cũng cần kiểm dữ liệu ở nested fragments theo đúng schema và object relation.

### 12.4. Directives và conditional selection

`@include(if: ...)` và `@skip(if: ...)` có thể làm field được hoặc không được thực thi tùy variable. Một test chỉ chạy `include=false` có thể không đi tới resolver nhạy cảm; báo PASS lúc này là **coverage gap**. Khi thiết kế regression, cần dùng fixture kích hoạt cả nhánh theo policy.

### 12.5. Operation name không đồng nghĩa quyền

Client có thể đặt tên operation tùy ý như `AdminRead` hay `PublicRead`. **Không được cấp quyền dựa trên tên do client tự đặt** nếu không có policy server bảo đảm nó gắn với operation được phê duyệt (ví dụ persisted operation allowlist có kiểm tra quyền riêng).

## 13. Introspection: khám phá schema và giới hạn bảo mật

GraphQL có cơ chế **introspection** để hỏi schema về các type/field/arguments. Trên môi trường được phép, đó là phương tiện tốt để tạo coverage inventory.

Ví dụ introspection tối thiểu:

```graphql
query SchemaRoots {
  __schema {
    queryType { name }
    mutationType { name }
    subscriptionType { name }
  }
}
```

Một client/dev tool có thể lấy SDL hoặc introspection JSON để hiểu những operation cần kiểm thử. **Chỉ thực hiện ở môi trường/schema được phép**; không dò endpoint bên thứ ba ngoài phạm vi.

### 13.1. Introspection disabled không đồng nghĩa API an toàn

Một dịch vụ có thể tắt introspection trong production, nhưng client vẫn có thể gọi các field đã biết tên. Nếu `document(id)` thiếu object authorization, việc không thể introspect không tự chặn truy cập dữ liệu trái phép.

Tắt/hạn chế introspection có thể là **defense in depth** theo threat model, nhưng không thay cho:

- Authentication.
- Authorization theo operation/field/object.
- Input validation và giới hạn complexity.
- Error handling không rò thông tin.
- Rate limiting và monitoring.

### 13.2. Không phụ thuộc introspection duy nhất

Nếu endpoint tắt introspection nhưng nhóm **sở hữu source**, có thể dùng:

- SDL/schema files trong repository được phép.
- Schema được xuất từ build/test artifact.
- Client operations đã duyệt và API contract.
- Spring GraphQL annotated controllers/resolvers.
- Test coverage từ các query/mutation được định nghĩa trong integration tests.

Một schema inventory có thể **stale** nếu không gắn với đúng build/version, nên cần đối chiếu type/field runtime bằng phép thử hợp lệ hoặc contract test.

### 13.3. Ẩn field ở UI không làm field biến mất khỏi API

Nếu frontend không hiển thị menu “Private Note” cho viewer nhưng schema vẫn có `Document.privateNote`, caller có thể gửi selection set yêu cầu field đó. UI visibility **không phải server-side authorization**.

Tương tự, biến field thành một tên khó đoán hoặc ngăn autocomplete trong GraphQL explorer không thay thế bảo vệ resolver.

## 14. Query complexity, depth, breadth và tài nguyên

Ngoài truy cập sai quyền, GraphQL có rủi ro **resource exhaustion** vì client tự chọn nested selection set, số aliases và kích thước danh sách.

### 14.1. Độ sâu

Nếu schema có quan hệ `Project.documents → Document.project`, client có thể yêu cầu lồng nhiều mức. Parser/validator và resolver có thể tốn tài nguyên theo depth, số node và fan-out; **không chỉ theo kích thước query text**.

### 14.2. Breadth/aliases

Nhiều aliases có thể lặp một resolver. Không được giả định “một HTTP request = một truy vấn database”. Các query có nhiều lần gọi backend cần giới hạn theo **số lượng field/cost** và tài khoản/rate, không chỉ QPS.

### 14.3. N+1 trong nested resolvers

Ví dụ `documents(first: 20)` trả 20 docs, rồi `owner` resolver tạo 20 query DB riêng. Khi nested list sâu hơn, số lần gọi có thể tăng nhanh.

Biện pháp: DataLoader/batching, indexing, pagination, query cost analysis và instrumentation. Tuy nhiên, **batching không được bỏ authorization**; mỗi result vẫn phải ràng buộc caller và object.

### 14.4. Bảng kiểm an toàn

| Kiểm soát | Mục đích | Rủi ro cấu hình |
|---|---|---|
| Depth limit | Giảm nesting không cần thiết | Giới hạn quá thấp phá query hợp lệ |
| Complexity/cost budget | Tính giá các field/connection theo fan-out | Cost model quá đơn giản bỏ mutation/expensive resolvers |
| Max page size | Tránh trả quá nhiều object một lần | `first` quá lớn hoặc không phân trang |
| Request/operation size | Giới hạn body/query quá dài | Chỉ kiểm text bytes, bỏ số aliases |
| Timeouts/cancellation | Chặn truy vấn kéo dài | Có thể không dừng downstream job |
| Rate/concurrency quotas | Giới hạn tổng tài nguyên | Shared credentials/tenant gây ảnh hưởng lẫn nhau |
| Batching/DataLoader | Giảm DB N+1 | Cache key/loader sai gây lộ dữ liệu cross-tenant |
| Observability | Theo dõi operation cost/errors | Log full query/variables làm lộ PII hoặc secrets |

**Thực hành giới hạn:** xây một số query nhỏ với depth 1–3 và few aliases trong staging; test các ngưỡng đã công bố bằng fixture. Không tạo query có hàng trăm/nghìn field, recursive nesting lớn hay concurrent scans không kiểm soát để “chứng minh” DoS.

## 15. Caching, DataLoader và phân tách tenant

GraphQL DataLoader thường **batch** và **memoize trong phạm vi một request** theo ID. Điều đó có ích cho hiệu năng nhưng đòi cẩn thận khi dùng cache chia sẻ hoặc khi key không thể hiện quyền.

### 15.1. Nguy cơ cache sai scope

Một cache toàn cục chỉ dùng `documentId` làm khóa có thể lưu một `DocumentView` đã chứa `privateNote` của owner. Request sau từ user khác lấy cùng object từ cache mà không lọc field hoặc kiểm policy sẽ có nguy cơ lộ dữ liệu.

Cần phân biệt:

- **Raw entity cache:** có thể được dùng nội bộ nếu mọi đường ra đều authorize và lọc field đúng.
- **Authorized view cache:** nếu kết quả phụ thuộc caller/tenant/role/share grants, cache key và invalidation phải phản ánh context liên quan.
- **Per-request DataLoader:** giảm nguy cơ chia sẻ giữa request nhưng vẫn cần kiểm quyền cho từng ID.
- **Cross-request/shared DataLoader:** nếu dùng cần thiết kế cực kỳ rõ về principal/tenant scope và invalidation.

### 15.2. Batch resolver phải kiểm từng object

Giả sử một request có:

```graphql
query Compare {
  a: document(id: "doc-an-001") { id title }
  b: document(id: "doc-binh-001") { id title }
}
```

Batch helper có thể nhận `["doc-an-001", "doc-binh-001"]`. Không được chỉ check role của một người gọi rồi trả cả hai; **mỗi object vẫn phải được đánh giá theo quyền user**. Nếu có nhiều tenant, batch query phải giới hạn tenant theo identity được xác minh, không tin một tenantId từ request.

## 16. Ví dụ Java/Spring GraphQL: phát hiện lỗi ở resolver

### 16.1. Resolver minh họa cần rà soát

Giả sử ứng dụng Spring Boot dùng Spring for GraphQL:

```java
@Controller
class UnsafeDocumentGraphQlController {
    private final DocumentRepository repository;

    UnsafeDocumentGraphQlController(DocumentRepository repository) {
        this.repository = repository;
    }

    @QueryMapping
    DocumentDto document(@Argument String id) {
        return repository.findById(id)
                .map(DocumentDto::from)
                .orElse(null);
    }

    @MutationMapping
    DocumentDto renameDocument(@Argument String id,
                               @Argument String title) {
        Document doc = repository.findById(id).orElseThrow();
        doc.setTitle(title);
        return DocumentDto.from(repository.save(doc));
    }
}
```

**Đây là mã rủi ro để phân tích, không phải ví dụ dùng production.** Nếu application chỉ kiểm request đã authenticated, nhưng `findById` và `save` không có policy owner/tenant, nhiều user cùng role có thể đọc/sửa object của nhau.

**Source và sink:**

| Component | Giá trị | Ý nghĩa |
|---|---|---|
| `@Argument String id` | Input từ GraphQL variables/arguments | Untrusted object reference |
| `repository.findById(id)` | Object lookup | Có thể không scoped theo caller |
| `DocumentDto.from(doc)` | Data exposure | Field nhạy cảm có thể lọt vào response |
| `doc.setTitle(title)` | Property update | Chưa kiểm INPUT và WRITE permission |
| `repository.save(doc)` | Write sink | Side effect có thể đã xảy ra trước authorization |
| Principal/auth context | Không được sử dụng trong ví dụ | Chưa thấy điều kiện caller-specific |

Có thể có guard ở interceptor/repository/filter **ngoài đoạn code**, nên finding SAST là **ứng viên cần xác minh**, không mặc định confirmed nếu chưa thấy toàn hệ thống.

### 16.2. Thiết kế an toàn theo service/policy

Một kiến trúc có thể tách:

```text
GraphQL controller / @QueryMapping / @MutationMapping
         ↓
Caller directory: authenticated identity + verified tenant membership
         ↓
DocumentPolicy: canRead/canUpdate/canReadPrivateNote
         ↓
DocumentService: repository query scoped by principal/tenant
         ↓
DTO/field resolver trả đúng thuộc tính được phép
```

Ví dụ controller dùng `Principal` từ security context:

```java
@Controller
class DocumentGraphQlController {
    private final DocumentService documents;

    DocumentGraphQlController(DocumentService documents) {
        this.documents = documents;
    }

    @QueryMapping
    DocumentView document(@Argument String id, Principal principal) {
        return documents.readAuthorized(id, principal);
    }

    @MutationMapping
    DocumentView renameDocument(@Argument String id,
                                @Argument String title,
                                Principal principal) {
        return documents.renameAuthorized(id, title, principal);
    }

    @SchemaMapping(typeName = "Document", field = "privateNote")
    String privateNote(DocumentView source, Principal principal) {
        return documents.readPrivateNoteAuthorized(source.id(), principal);
    }
}
```

Các class `DocumentService`/`DocumentView` do dự án định nghĩa; đây là **minh họa cấu trúc** cần imports, security context integration, bean/fixture và GraphQL schema khớp trước khi build. `Principal` chỉ đáng tin khi transport/security chain thực sự xác thực request; app cần xử lý anonymous/null an toàn.

### 16.3. Service phải kiểm đúng object và field

Một interface policy có thể là:

```java
interface DocumentPolicy {
    boolean canRead(ApplicationUser caller, Document doc);
    boolean canUpdate(ApplicationUser caller, Document doc);
    boolean canReadPrivateNote(ApplicationUser caller, Document doc);
    boolean canShare(ApplicationUser caller, Document doc);
}
```

Với `readAuthorized`:

```java
public DocumentView readAuthorized(String documentId, Principal principal) {
    ApplicationUser caller = userDirectory.requireVerified(principal);

    Document doc = repository.findById(documentId)
        .orElseThrow(() -> notFound());

    if (!documentPolicy.canRead(caller, doc)) {
        throw notFound();
    }

    return DocumentView.from(doc);
}
```

Đây là mẫu cách đặt guard, cần lưu ý:

- `userDirectory.requireVerified` phải ánh xạ subject đã xác thực tới user/membership từ server, **không** lấy `userId`/`tenantId` tự khai từ input.
- `canRead` phải xét tenant, owner, share grants, object state và action.
- `DocumentView.from(doc)` không nên chứa `privateNote` ở object cha nếu field-level resolver mới là nơi kiểm quyền; tránh vô tình trả thuộc tính nhạy cảm qua getter mặc định.
- Denial chọn `NOT_FOUND` hoặc `FORBIDDEN` theo API policy, tránh lộ thông tin về sự tồn tại của object.
- Với update, bảo đảm **check trước write**, transaction/conditional update phù hợp và không có side effect sau khi deny.
- Một service được gọi từ GraphQL/REST/batch/worker nên dùng chung object policy, không đặt toàn bộ guard chỉ ở Query resolver.

### 16.4. Default property fetcher có thể vượt dự kiến

Spring GraphQL/GraphQL Java có thể dùng **default property fetching** để đọc field từ object mà resolver trả về, nếu không có data fetcher riêng. Nếu `DocumentView` chứa method/getter `getPrivateNote()`, schema expose `privateNote`, một field không có explicit policy có thể được trả tự động.

**Cần rà soát DTO và schema cùng lúc.** Không chỉ tìm `@SchemaMapping`, vì một field **không có custom resolver** vẫn có thể lấy từ property. Với dữ liệu nhạy cảm, dùng view model tối thiểu hoặc field resolver có guard; test cả positive và negative.

### 16.5. Method security không tự giải quyết nghiệp vụ

`@PreAuthorize("isAuthenticated()")` chỉ chứng minh người gọi đăng nhập. `@PreAuthorize("hasRole('VIEWER')")` không phân biệt Viewer An và Viewer Bình.

Có thể xây method policy dựa object, ví dụ `@documentPolicy.canRead(authentication, #id)`, nhưng cần xác minh method security được bật, expression dùng đúng object, proxy interception hoạt động và không bị bỏ qua bởi đường gọi khác.

**Đừng đóng finding chỉ vì thấy `@PreAuthorize`**; phải đọc logic và xác minh runtime.

## 17. GraphQL error handling: HTTP 200 không đồng nghĩa PASS

### 17.1. Response thành công

```json
{
  "data": {
    "document": {
      "id": "doc-an-001",
      "title": "Tài liệu An"
    }
  }
}
```

### 17.2. Response từ chối có thể vẫn HTTP 200

```json
{
  "data": {
    "document": null
  },
  "errors": [
    {
      "message": "Not found",
      "path": ["document"],
      "extensions": {"code": "NOT_FOUND"}
    }
  ]
}
```

### 17.3. Input sai schema có thể trả validation error

```json
{
  "errors": [
    {
      "message": "Validation error in request"
    }
  ]
}
```

Các ví dụ là **kiểu hình minh họa**, không phải nghĩa vụ format/status cho mọi GraphQL implementation. HTTP status phụ thuộc **GraphQL over HTTP implementation, phiên bản và media type** (ví dụ `application/json` so với `application/graphql-response+json`), lỗi transport/parse/validation/operation và policy của tổ chức.

Không hardcode kiểm thử theo kiểu:

```text
HTTP 200 = ALLOW
HTTP 403 = DENY
HTTP 500 = vulnerability
```

Thay vào đó, xét:

1. Request đã tới đúng GraphQL endpoint và được parse/validate chưa?
2. Principal đã được xác minh chưa?
3. `data` chứa field/object private hay không?
4. `errors[].path` có trỏ đúng field bị từ chối không?
5. `extensions.code` có nhất quán với policy đã công bố không?
6. Side effect có xảy ra dù response báo lỗi không?
7. Error message có rò stack trace, SQL, PII hoặc thông tin nhạy cảm không?

### 17.4. Đừng dùng một `null` làm bằng chứng đủ

`data.document: null` có thể do:

- ID không tồn tại.
- Không có quyền và policy che existence.
- Database lỗi.
- GraphQL resolver exception.
- Query chưa tới resolver/đúng tenant.
- Field non-null propagation từ nested resolver.

Cần **positive controls**: owner đọc được cùng object, token của caller còn hiệu lực và endpoint trả dữ liệu cho object hợp lệ của caller. Nếu không, ghi `INCONCLUSIVE`.

## 18. Cấu hình OWASP ZAP cho kiểm thử GraphQL

**ZAP** có các tính năng proxy, authenticated Context, passive/active scanner và khả năng hỗ trợ GraphQL qua add-on/tích hợp tùy phiên bản. Nó giúp nhận diện ứng viên lỗ hổng và quan sát HTTP traffic, nhưng **không tự hiểu** chính sách owner/tenant/share của từng document.

### 18.1. Phạm vi và discovery

Thiết lập:

```text
Authorized origin: https://staging.example.test
GraphQL endpoint: POST https://staging.example.test/graphql
Context: qa-graphql-staging
Schema source: SDL / introspection (được phép) / client query inventory
Users:
  qa-an   VIEWER / Alpha
  qa-binh VIEWER / Alpha
  qa-chi  VIEWER / Beta
  qa-editor-an EDITOR / Alpha
Verification:
  protected request under each identity
Scope exclusions:
  destructive or expensive mutations from generic active scan
```

Đây là **bản mô tả cấu hình**, không phải file ZAP Automation Framework sẵn chạy. Trước khi bật active scan, xác minh target host, auth, tokens và danh sách operation đúng với phạm vi đã được cấp phép.

### 18.2. Schema import và introspection

Khi ZAP/add-on đang dùng hỗ trợ import schema/GraphQL definitions hoặc endpoint introspection:

- Nhập đúng schema thuộc **build staging**.
- Kiểm tra endpoint URL sau import không trỏ production hoặc host khác.
- Xác minh Query/Mutation field nào được công cụ nhận diện.
- Nếu introspection bị tắt, dùng schema được cấp phép từ repository/build thay vì coi “không introspect được” là ứng dụng an toàn.
- Không giả định add-on tạo **mọi combination variables, nested selections, roles, shares** một cách tự động.
- Dùng query fixtures/mẫu được thiết kế để kiểm thử business authorization cụ thể.

**Tính năng, tên menu và cách import phụ thuộc phiên bản ZAP/add-on.** Phải kiểm thử với bản đã pin, không dựa vào một cú pháp cấu hình tưởng tượng.

### 18.3. Session và token

Trước khi chạy test GraphQL có auth:

1. Đăng nhập từng user test hoặc cấp token qua cơ chế được phê duyệt.
2. Gửi một query positive control chỉ user đó có thể truy cập.
3. Xác minh danh tính thật (endpoint whoami hoặc query/protected operation phù hợp).
4. Lưu riêng cookie jar/token theo user; không trộn khi đổi object ID.
5. Nếu GraphQL trả HTTP `200` nhưng có `errors: UNAUTHENTICATED`, không coi đó là đăng nhập thành công.
6. Nếu token hết hạn, đánh `AUTH_NOT_VERIFIED` và không tính các ca sau là PASS.
7. Không ghi credential/token/cookie vào report hoặc log debug.

### 18.4. Phân biệt các chế độ quét

| Chế độ | Đóng góp | Giới hạn |
|---|---|---|
| ZAP proxy/history | Ghi request Query/Mutation và response thực | Không tự đưa ra policy expected của object |
| Passive scan | Xem header/cookie/error patterns từ traffic đã quan sát | Không chủ động thử BOLA theo cặp user |
| GraphQL schema import | Tăng discovery về fields/operations | Schema có thể stale; không tự có quyền test mọi field |
| Active scan có giới hạn | Thay một số input trong operation được biết | Có thể gây side effect, không hiểu owner/share nếu không được cung cấp |
| API/integration tests | So sánh data/side effect theo fixture A/B | Cần thiết kế expected và cleanup rõ |
| Browser/SPA tests | Kiểm frontend gọi operation và state theo role | Không tự bao phủ các operation chỉ gọi trực tiếp được |

**ZAP baseline 0 alerts không chứng minh đã kiểm tra BOLA trên GraphQL.** Hãy đo cụ thể từng operation/field/role/tenant và xem request thực đã đến resolver nào.

### 18.5. Giới hạn active mutations

Generic active scan không phù hợp để tự động fuzz mutation **xóa, chia sẻ quyền, chuyển trạng thái giao dịch, gửi notification hoặc chạy export lớn**. Những thao tác đó nên được loại ở lớp active operation policy hoặc chạy trong **sandbox test chuyên biệt** có snapshot/rollback. Context URL regex thường xét URL `/graphql` — **không đủ để loại riêng mutation nguy hiểm**, vì Query và Mutation có thể dùng chung endpoint.

## 19. SAST: Semgrep và CodeQL phân tích GraphQL ra sao?

### 19.1. Những source và sink nên tìm

| Thành phần | Ví dụ | Câu hỏi review |
|---|---|---|
| **Source argument** | `@Argument String id`, input map | Caller có thể thay ID nào? |
| **Authentication context** | `Principal`, `Authentication`, JWT subject | Identity/tenant lấy từ nguồn server tin cậy? |
| **Root resolver** | `@QueryMapping`, `@MutationMapping` | Guard nào chạy trước đọc/ghi? |
| **Nested resolver** | `@SchemaMapping`, `@BatchMapping`, DataFetcher | Field/object policy có áp dụng ở mỗi cạnh? |
| **Implicit property resolution** | DTO getters theo schema field | Có field nhạy cảm bị trả tự động? |
| **Service/repository lookup** | `findById`, `findAll`, query by owner | Có scoping theo owner/tenant/shares? |
| **Write sink** | `save`, update, grant permission, enqueue job | Có authorize trước side effect? |
| **Cache/loader** | DataLoader/cache keyed by ID | Kết quả có scoped theo principal/tenant? |
| **External integration** | REST/gRPC/queue | Downstream có tin một ID/tenant do client khai? |

### 19.2. Semgrep pattern để tạo candidate

Một rule minh họa đánh dấu `findById` trong code Java cần review:

```yaml
rules:
  - id: graphql-review-direct-id-lookup
    languages: [java]
    severity: WARNING
    message: >
      Rà soát object authorization (owner, tenant, share)
      trước khi trả dữ liệu từ resolver/service.
    pattern: $REPOSITORY.findById($ID)
```

**Giới hạn:** pattern không biết method đó có phải GraphQL resolver không, ID có phải từ user không, guard nằm ở đâu hay entity có phải public. Một `findById` trong test hoặc service được authorize đúng vẫn có thể bị gắn cờ. Rule có thể bỏ sót custom repository, `@BatchMapping`, query native SQL, DTO property access và GraphQL Java DataFetcher.

Với rule chuyên sâu, có thể dùng taint analysis để theo `@Argument`/JSON input → service/repository/write, đồng thời **không coi mọi hàm tên `sanitize`/`authorize` là sanitizer hợp lệ** nếu chưa chứng minh chính sách object.

### 19.3. CodeQL path analysis

CodeQL Java có thể hỗ trợ AST/call graph/dataflow để theo một argument qua các tầng:

```text
@QueryMapping.document(@Argument id)
         ↓
DocumentService.readAuthorized(id, principal)
         ↓
DocumentRepository.findById(id)
         ↓
DocumentView.from
         ↓
GraphQL response / nested field getter
```

Nhưng một **dataflow trace không tự mô hình được toàn bộ business authorization**. Query tùy chỉnh hoặc review thủ công cần:

- Thông tin owner, tenant và share grants trong repository/model.
- Mỗi resolver path, kể cả field mặc định không có method annotation.
- Service method policy và các điều kiện đúng nhánh.
- Batching, DataLoader và cache behavior.
- JWT/Principal/tenant source mapping.
- Transaction/side effect và GraphQL errors.
- Schema/build tương ứng với mã được quét.

**Không mặc định CodeQL đã phát hiện được mọi BOLA/BFLA/BOPLA trong GraphQL**, kể cả khi code extraction và rule pack chạy thành công.

### 19.4. SAST và DAST bổ sung nhau

| Phát hiện | SAST giúp gì? | DAST/API test xác minh gì? |
|---|---|---|
| `findById` từ argument | Tìm source→lookup và guard | User A có đọc được object private của B không? |
| Nested `privateNote` getter | Định vị implicit field exposure | Field có xuất hiện khi chỉ có READ share? |
| Mutation `save` | Kiểm guard trước update và ràng buộc quyền | Side effect xảy ra dù response DENY không? |
| Pagination `totalCount` | Tìm query/count và scoped filter | Count có làm lộ object khác tenant không? |
| DataLoader batch | Phân tích cache key, request scope | Caller khác có thấy dữ liệu cache của user trước không? |
| Cost/depth config | Tìm giới hạn và middleware | Request hợp lệ/vượt ngưỡng bị xử lý đúng trong staging không? |
| GraphQL errors | Tìm exception resolver/logging | Body có lộ SQL, stack, internal IDs không? |
| Schema drift | Xem SDL/generated code | Operation được import/test có khớp build không? |

## 20. Triage cảnh báo sai và khoảng trống bao phủ

### 20.1. False positive phổ biến

**Case A: CodeQL thấy request ID tới `findById`.** Nhưng service chỉ trả tài liệu công khai hoặc áp dụng owner/share policy đúng trước khi mapping. Nếu policy/guard được thực thi và test dương/âm đạt, finding “BOLA” cụ thể có thể là false positive. Ghi **đường, guard và bằng chứng**, không xóa toàn bộ rule.

**Case B: An đọc tài liệu Bình.** Tài liệu đã có grant `READ` cho An; đây có thể là hành vi hợp lệ. Cần kiểm grants, expiry và quyền field, không chỉ `ownerId khác`.

**Case C: DAST thấy GraphQL `errors`.** Lỗi validation vì argument sai type không tự là SQL injection hay information disclosure. Xem message, path, extension và nguồn dữ liệu rò ra.

**Case D: Introspection bật trong staging.** Có thể là chủ đích phục vụ development/QA, không tự chứng minh data leak. Xem policy environment và việc field nhạy cảm có thể được gọi trái quyền hay không.

### 20.2. False negative hoặc coverage gap thường gặp

- Scanner chỉ thấy `POST /graphql` nhưng không tạo query field-sensitive.
- ZAP import schema nhưng không thử alias, fragment hoặc nested path quan trọng.
- DAST dùng user admin duy nhất nên bỏ qua BOLA với viewer cùng role.
- Test negative dùng token hết hạn nên `data.document: null` dù không chạy object policy.
- Test chỉ nhìn HTTP `200`, bỏ qua `data` và `errors`.
- Test chỉ kiểm root `document(id)`, bỏ `Project.documents` và implicit `Document.privateNote`.
- SAST không phân tích generated resolver, GraphQL SDL, policy helper hoặc worker xử lý mutation async.
- Mutation trả lỗi, test không kiểm database/side effect nên bỏ sót thay đổi trái quyền.
- Schema import từ build cũ nên field mới không có trong inventory.
- Cache/DataLoader rò cross-tenant nhưng test chạy mỗi user trên cache lạnh riêng.
- Query depth/cost guard chỉ được test bằng query hợp lệ; nhánh reject không chạy.

**Coverage gap** là trường hợp operation/field/identity chưa thực sự được thử hoặc code không được phân tích. **False negative** cần chứng minh scanner đã đánh giá đúng scope nhưng bỏ sót một lỗi thực.

### 20.3. Trạng thái kết quả

| Trạng thái | Điều kiện |
|---|---|
| `PASS` | Chạy đúng operation, principal và fixture; expected policy được kiểm chứng trong data/errors/side effect |
| `FAIL_CONFIRMED` | Có bằng chứng object/field/action trái quyền được trả hoặc thay đổi trong sandbox |
| `FALSE_POSITIVE` | Cáo buộc cụ thể bị bác bỏ bằng policy/guard và test đúng đường |
| `REVIEW_REQUIRED` | Có source→sink/field exposure candidate nhưng chưa đủ dữ kiện nghiệp vụ |
| `INCONCLUSIVE` | Tín hiệu mâu thuẫn, auth/fixture/cache/async chưa rõ |
| `NOT_RUN` | Ca chưa chạy do thiếu schema, user, endpoint, ngân sách hoặc môi trường |
| `COVERAGE_GAP` | Một field path/role/action bắt buộc chưa được bao phủ |
| `AUTH_NOT_VERIFIED` | Không chứng minh scanner đang dùng đúng principal |

**Không tự động chuyển `INCONCLUSIVE`, `NOT_RUN` hoặc `AUTH_NOT_VERIFIED` sang PASS** chỉ vì job ZAP/SAST đã exit code 0.

## 21. Thực hành kiểm thử GraphQL qua HTTP có assertions

### 21.1. Test script với Playwright APIRequestContext

Có thể dùng Playwright Test để gửi GraphQL POST với token QA từ secret manager. Ví dụ **chỉ chạy trong staging có fixture như mục 6**:

```javascript
import { test, expect } from "@playwright/test";

const endpoint = "https://staging.example.test/graphql";

const query = [
  "query ReadDocument($id: ID!) {",
  "  document(id: $id) { id title }",
  "}"
].join("\n");

async function graphql(request, token, id) {
  const response = await request.post(endpoint, {
    headers: {
      Authorization: "Bearer " + token,
      "Content-Type": "application/json"
    },
    data: {
      query,
      variables: { id }
    }
  });

  // Không chỉ dựa HTTP status để đánh giá quyền:
  return {
    httpStatus: response.status(),
    body: await response.json()
  };
}

test("same-role users cannot read each other's private docs", async ({ request }) => {
  const anToken = process.env.QA_AN_TOKEN;
  const binhToken = process.env.QA_BINH_TOKEN;

  expect(anToken).toBeTruthy();
  expect(binhToken).toBeTruthy();

  const ownA = await graphql(request, anToken, "doc-an-001");
  expect(ownA.body.data?.document?.id).toBe("doc-an-001");

  const ownB = await graphql(request, binhToken, "doc-binh-001");
  expect(ownB.body.data?.document?.id).toBe("doc-binh-001");

  const cross = await graphql(request, anToken, "doc-binh-001");
  expect(cross.body.data?.document).toBeNull();
  expect(JSON.stringify(cross.body)).not.toContain("BINH_ONLY_427");
});
```

**Cần cấu hình/thêm assertions cho hệ thống thật:** Ví dụ giả định response denial biểu diễn `data.document: null`. Nếu API trả HTTP `403` với JSON lỗi hoặc không có `data`, test phải điều chỉnh theo policy, đồng thời xác minh `errors[].code/path` an toàn. Một error parser hoặc response không phải JSON cần thành **INCONCLUSIVE/FAIL của hạ tầng**, không đánh `BOLA PASS`.

Đoạn này không dùng token production, không in token, và **không thử object ID nào ngoài fixture của nhóm**. Cần pin Playwright, môi trường test, endpoint và chạy identity smoke check trước test. Với cùng role, phải kiểm cả **chiều Bình → An**, thử nested fields/list và auth theo policy.

### 21.2. Đọc đúng response thay vì chỉ so `status()`

Một helper chất lượng nên:

1. Xác nhận HTTP response có định dạng GraphQL đã dự kiến.
2. Kiểm lỗi parse, transport, proxy/login redirect.
3. Kiểm `body.data` và các field nhạy cảm được/không được trả.
4. Kiểm `errors` và `extensions.code` khi policy yêu cầu.
5. Không cho một response `401`/login page biến thành negative authorization PASS.
6. Ghi principal alias, object metadata fixture, operation/field path.
7. Không ghi raw `Authorization`, cookies hoặc JWT claims nhạy cảm vào artifact.

### 21.3. Test field-level policy

Query:

```graphql
query SharedDocument($id: ID!) {
  document(id: $id) {
    id
    title
    privateNote
    owner {
      displayName
      email
    }
  }
}
```

Với token An và `doc-binh-shared`:

- `title` phải trả đúng theo READ grant.
- `privateNote` phải null/denied nếu policy owner-only.
- `owner.email` phải bị che nếu policy không cho phép.
- `displayName` có thể được phép nếu là thông tin public.
- Toàn bộ `errors` không được rò dữ liệu nhạy cảm.

**Bài test chỉ kiểm `document.id` không thể chứng minh field-level authorization đã đạt.**

### 21.4. Test mutation có snapshot trước/sau

Ví dụ workflow để kiểm denial:

```text
Fixture:
  doc-binh-001.title = ORIGINAL_427
  caller = qa-editor-an (EDITOR, Alpha)
  target owner = qa-editor-binh (EDITOR, Alpha)

Step 1: owner/editor Bình đọc title/version ban đầu.
Step 2: caller An gửi renameDocument(id=doc-binh-001, title=CHANGED_427).
Step 3: GraphQL response phải thể hiện denial theo policy.
Step 4: đọc lại doc-binh-001 bằng account được phép hoặc DB fixture.
Expected: title/version không bị thay đổi trái phép.
Step 5: positive control: editor An đổi title object của An.
Step 6: rollback/cleanup.
```

Nếu mutation job bất đồng bộ, đợi trạng thái hoàn tất trong cửa sổ được cấu hình. Nếu không kiểm được side effect, giữ `INCONCLUSIVE`.

## 22. CI/CD: quality gate theo schema–resolver–policy

### 22.1. Các bước trong pipeline

```mermaid
flowchart TD
    A["PR/commit"] --> B["Schema/SDL diff\nInventory Query/Mutation/fields"]
    A --> C["SAST Semgrep/CodeQL\nresolvers, policy, repositories"]
    B --> D["Build + deploy sandbox\nđúng schema/commit"]
    D --> E["Seed QA users/tenants\nprivate/shared fixtures"]
    E --> F["Authentication smoke test\nprincipal A/B verified"]
    F --> G["GraphQL Query tests\nroot, nested, list, fields"]
    F --> H["GraphQL Mutation tests\nsandbox + snapshot"]
    G --> I["ZAP/API tests trong scope\nđúng operation inventory"]
    H --> I
    C --> J["Triage source→sink\nroot cause, findings"]
    I --> K["Coverage + response/errors\nside-effect evidence"]
    J --> L["Quality gate findings\nvà scope"]
    K --> L
    L --> M["Cleanup fixtures\nredacted artifacts"]
```

### 22.2. Các tập hợp coverage

Đặt:

```text
E = expected security cases từ schema + policy contract
T = cases thực sự chạy đúng principal/build/fixture
P = cases được chứng minh PASS
N = cases NOT_RUN/INCONCLUSIVE/COVERAGE_GAP

Mỗi case là tuple:
(operation, fieldPath, callerRole, callerTenant,
 targetOwner/tenant, action, expectedPolicy)
```

Ví dụ **hai tests tới cùng `/graphql`** có thể bao phủ hai ranh giới khác nhau:

```text
(ReadDocument, document.title, An, Alpha, owner An, READ, ALLOW)
(ReadDocument, document.title, An, Alpha, owner Bình, READ, DENY)
```

Đếm “endpoint `/graphql` đã được quét” là **coverage rất thấp về ngữ nghĩa**, không thể thay cho số case field/identity/action.

### 22.3. Quality gate đề xuất

| Gate | PASS khi | Dừng/không kết luận khi |
|---|---|---|
| **Schema contract** | Schema đúng build; SDL/diff đã review | Field/mutation mới ngoài inventory |
| **SAST scope** | Resolver/service/repository/SDL liên quan được quét | File/pack/query lỗi hoặc excluded không được giải thích |
| **Auth verification** | Principal A/B/tenant test được xác minh | Token hết hạn, sai identity, redirect login |
| **BOLA** | A→B, B→A, cross-tenant được thử với positive controls | Thiếu tài khoản hoặc private objects |
| **BOPLA/field access** | Private fields không lộ qua root/nested/list | Test chỉ lấy `id`/`title` |
| **Mutation safety** | Denial không gây side effect; positive cases hoạt động | Không có snapshot/rollback |
| **Query cost** | Limits được test trong workload an toàn | Đo resource qua tải không được duyệt hoặc không có budget |
| **DAST scope** | ZAP/API test chỉ vào origin được cấp quyền | Import schema/scan target sai host |
| **Result integrity** | `data`/`errors`/status được hiểu đúng | Đếm `HTTP 200` là pass tự động |
| **Evidence** | Có operation/identity/fixture/expected/actual | Secret hoặc token xuất hiện trong report |

### 22.4. Mẫu báo cáo kỹ thuật

```yaml
assessment:
  service: document-graphql
  environment: staging
  buildId: preview-427
  sourceCommit: abc1234
  graphQlEndpoint: https://staging.example.test/graphql
  policy: owner-plus-approved-share
  authorizedFixtureOnly: true

schema:
  source: approved-build-sdl
  schemaVersion: schema-427
  rootQueriesReviewed: true
  rootMutationsReviewed: true
  sensitiveFieldPaths:
    - Query.document.privateNote
    - Query.document.owner.email
    - Query.project.documents.privateNote

sast:
  tools: [Semgrep, CodeQL]
  graphqlResolvesReviewed: true
  repositoriesAndPolicyReviewed: true
  errorsOrExcludedSources: []

dast:
  tool: ZAP-plus-GraphQL-API-tests
  authentication:
    userAnVerified: true
    userBinhVerified: true
    tenantBetaVerified: true
  tests:
    - id: GQL-READ-01
      caller: qa-an
      object: doc-an-001
      expected: ALLOW
      actual: ALLOW
      status: PASS
    - id: GQL-READ-03
      caller: qa-an
      object: doc-binh-001
      expected: DENY
      actual: DENY
      status: PASS
    - id: GQL-FIELD-01
      caller: qa-an
      object: doc-binh-shared
      field: privateNote
      expected: DENY
      actual: DENY
      status: PASS
    - id: GQL-MUT-02
      caller: qa-editor-an
      object: doc-editor-binh
      action: renameDocument
      expected: DENY_AND_UNCHANGED
      status: NOT_RUN
      reason: sandbox-write-fixture-unavailable

coverage:
  requiredCases: 22
  executedCases: 21
  notRun: 1
  scopeVerified: false

decision:
  result: INCONCLUSIVE
  reason: required mutation side-effect test not executed
evidence: redacted/graphql-auth-checks.json
```

Đây là **bản ghi giả lập**, không phải kết quả công cụ thực. Một ca `NOT_RUN` bắt buộc khiến đánh giá tổng thể chưa hoàn tất; trong báo cáo thật cần định nghĩa rõ required coverage và nguồn số liệu.

## 23. Các tình huống điều tra điển hình

### Tình huống A — Root query chặn đúng nhưng nested path lộ

**Hiện tượng:** An query `document(id: "doc-binh-001")` nhận null, nhưng `project(id: "proj-alpha") { documents { id title } }` trả tài liệu private của Bình.

**Phân tích:** Có thể `Query.document` có owner guard trong khi `Project.documents` dùng repository finder không lọc theo từng document. Cần sửa policy ở shared service/data access và thêm test hai field paths. Đây có thể là **cùng root cause** thiếu thống nhất chính sách nhưng **hai entrypoint risk paths** vẫn cần hồi quy.

### Tình huống B — HTTP 200 kèm errors khi truy cập trái quyền

**Hiện tượng:** An dùng ID Bình, HTTP 200, `data.document=null` và `errors[].extensions.code=FORBIDDEN`. ZAP chỉ thấy 200 và báo truy cập thành công.

**Phân tích:** Scanner đã sai khi đánh giá status; phải đọc body và policy. Nếu object Bình có thật và positive controls đạt, đây có thể là denial đúng. Đồng thời cần kiểm error không lộ private metadata.

### Tình huống C — Một field nhạy cảm không có `@SchemaMapping`

**Hiện tượng:** Security reviewer tìm `@SchemaMapping(typeName="Document", field="privateNote")` không thấy, rồi kết luận field chưa chạy.

**Phân tích:** GraphQL Java có thể dùng default property fetcher từ DTO; cần đọc schema và getter/property/DTO cùng runtime response. Không có annotation **không có nghĩa field không được resolve**.

### Tình huống D — Mutation trả lỗi nhưng dữ liệu đã đổi

**Hiện tượng:** An gọi `renameDocument` với ID Bình, nhận GraphQL error `FORBIDDEN`; nhưng title Bình thay đổi.

**Phân tích:** Guard chạy sau mutation hoặc transaction/async xử lý sai. Response “not permitted” không xóa side effect; phải sửa kiểm quyền trước write và kiểm tra rollback/conditional update.

### Tình huống E — Introspection bị tắt

**Hiện tượng:** ZAP không import được schema qua introspection. Báo cáo hiện 0 GraphQL findings.

**Phân tích:** Đây là **schema discovery/coverage gap** đối với job, không chứng minh endpoint an toàn. Dùng SDL/build artifact được phép, xác minh queries và auth; không vượt quyền dò bên ngoài.

### Tình huống F — Viewer thấy metadata qua `totalCount`

**Hiện tượng:** Query detail chặn đúng object của tenant Beta, nhưng `documents.totalCount` tăng theo số tài liệu của tenant Beta.

**Phân tích:** Có thể query count chạy trước tenant/owner filter. Đọc service/query logic; xác minh bằng fixture có số lượng kiểm soát, không phụ thuộc dữ liệu thật.

### Tình huống G — DataLoader làm rò giữa request

**Hiện tượng:** Owner An vừa đọc private note, sau đó viewer Bình gọi cùng document trong phiên khác và thấy note đã được cache.

**Phân tích:** Xem scope/cache key/authorized DTO và field resolver; không chỉ tắt cache rồi coi toàn bộ policy đã đúng. Test với hai phiên có cache nóng/lạnh trong sandbox.

### Tình huống H — Query quá phức tạp làm chậm staging

**Hiện tượng:** Một query nested nhiều lần khiến response chậm, scanner gắn nhãn critical DoS.

**Phân tích:** Latency đơn lẻ có thể do cold start/N+1/database load. Đo với bộ query nhỏ và đối chứng, xem complexity/depth limits, telemetry và ngân sách được phê duyệt; không tạo tải lớn vô hạn để “xác minh”.

### Tình huống I — User được share READ nhưng có thể gọi mutation SHARE

**Hiện tượng:** An được phép đọc doc Bình, gọi `shareDocument` để cấp EDIT cho user Chi và server chấp nhận.

**Phân tích:** Read grant không tự cấp `SHARE`; nếu policy không cho phép, có BFLA/BOLA hoặc quyền thuộc tính bị vượt. Kiểm lại ACL, grants và những người được cấp sau mutation bằng fixture test.

## 24. Bài tập thực hành

### Bài 1 — Phân tích schema

Từ SDL ở mục 3, hãy liệt kê ít nhất sáu operation/field paths cần test. Với mỗi path ghi **nguồn tham chiếu**, quyền dự kiến, dữ liệu nhạy cảm hoặc side effect.

**Gợi ý:** `Query.document`, `Query.documents.edges.node`, `Document.privateNote`, `Document.owner.email`, `Project.documents`, `Mutation.renameDocument`, `Mutation.shareDocument`.

### Bài 2 — Same-role BOLA

An và Bình cùng `VIEWER`/Tenant Alpha, mỗi người sở hữu private document. An gửi query `document(id:"doc-binh-001")` bằng token An và nhận `BINH_ONLY_427`.

**Câu hỏi:** Đây là lỗi loại nào? Cần xác minh gì trước khi gọi confirmed?

**Gợi ý:** ứng viên BOLA/IDOR ngang; xác minh token An, object Bình tồn tại và private, policy không chia sẻ, marker chỉ nằm trong fixture Bình, query đến đúng resolver; cần positive controls A/B.

### Bài 3 — Partial data

Response HTTP 200:

```json
{
  "data": {"document": {"id": "doc-binh-shared", "privateNote": null}},
  "errors": [{"path": ["document", "privateNote"], "message": "Not available"}]
}
```

**Câu hỏi:** Có thể kết luận An đã đọc private note không? Có thể coi GraphQL request “hoàn toàn thành công” không?

**Gợi ý:** không có bằng chứng private note bị lộ; HTTP 200 không đồng nghĩa mọi field thành công. Cần đối chiếu policy cho `privateNote`, root object và cách trình bày denial.

### Bài 4 — Alias và fragment

Viết query có hai alias: `mine` và `other`, dùng token An để đọc doc An và doc Bình. Sau đó đổi thành fragment chọn `privateNote`. Dự kiến kết quả gì?

**Gợi ý:** `mine` ALLOW; `other` DENY nếu private. Fragment phải tuân cùng field policy; query syntax không cấp thêm quyền.

### Bài 5 — Nested resolver bypass

Root `document(id:...)` chặn An đọc tài liệu Bình. Nhưng `project(id:...) { documents { title } }` trả tài liệu private Bình.

**Yêu cầu:** vẽ root resolver → nested resolver → repository, xác định nơi có thể thiếu guard và đề xuất regression test cho cả hai paths.

### Bài 6 — Mutation không side effect

An và Bình cùng role `EDITOR` nhưng khác owner. An gọi `renameDocument` trên tài liệu Bình, response trả `FORBIDDEN`.

**Câu hỏi:** Đã PASS chưa?

**Gợi ý:** Chưa đủ. Cần xác minh title/version/share grants trước–sau, có positive mutation control của An và đảm bảo không có job async thực hiện sau denial.

### Bài 7 — DataLoader cache

GraphQL service cache `DocumentView` theo ID giữa nhiều requests. View chứa `privateNote`. User A đọc được, user B cũng lấy từ cache.

**Yêu cầu:** phân tích sai lầm về cache scope và đề xuất thiết kế policy/cache key an toàn, thêm test hai principal trong cùng/khác tenant.

### Bài 8 — Introspection disabled

Staging GraphQL không cho introspection, nhưng đội sở hữu SDL tương ứng build. ZAP không tự khám phá field mới.

**Câu hỏi:** Nên xử lý như finding, false positive hay coverage gap? Bổ sung nguồn inventory và kiểm tra nào?

**Gợi ý:** coverage/discovery gap của scanner, không tự là vulnerability. Nhập SDL được duyệt, đối chiếu build, bổ sung query fixtures và field/mutation tests.

### Bài 9 — Complexity controls trong test an toàn

Thiết kế ba query sandbox: query đơn, query nested 2–3 lớp và query vượt giới hạn **nhẹ** do đội công bố (không gây tải lớn). So expected response/errors, giới hạn page size và telemetry.

**Gợi ý:** mục tiêu là kiểm cấu hình guard trong ngân sách, không phải bão hòa database.

### Bài 10 — Chất lượng CI gate

Một dự án có 30 field paths nhạy cảm; ZAP khám phá 15, API test thực thi 12, trong đó 2 test dùng token hết hạn và 3 mutation chưa có snapshot. Báo cáo 0 high alerts.

**Câu hỏi:** Có thể báo “GraphQL authorization PASS” không? Phải ghi thiếu gì?

**Gợi ý:** Không. Cần ghi route/operation/field coverage, auth verified cases, mutation side effects, source code scope, excluded/not-run và chất lượng data/errors assertions. `0 alerts` không bù cho test bị thiếu hoặc sai principal.

## 25. Checklist trước khi công bố kết quả kiểm thử GraphQL

- [ ] Có quyền kiểm thử endpoint, schema và tài khoản trong môi trường cụ thể.
- [ ] Đã gắn SDL/introspection/build artifact với đúng commit và deployment.
- [ ] Đã liệt kê Query/Mutation/Subscription, field nhạy cảm, arguments và input objects.
- [ ] Không coi `POST /graphql` là một operation duy nhất về mặt bảo mật.
- [ ] Đã xác định root và nested resolvers, kể cả default property fetching.
- [ ] Có test field `privateNote`/`owner.email` và data exposure theo policy.
- [ ] Có ít nhất hai tài khoản cùng role với private objects khác nhau.
- [ ] Có ca cùng tenant khác owner và khác tenant khi ứng dụng đa tenant.
- [ ] Có ca chia sẻ/public hợp lệ để tránh false positive.
- [ ] Đã xác minh principal trong từng phiên/token; không trộn session.
- [ ] Với negative tests, giữ **nguyên caller**, chỉ đổi object reference.
- [ ] Đã có positive controls chứng minh data fixture và operation hoạt động.
- [ ] Đã kiểm query detail, list/search, pagination, totalCount và cursors.
- [ ] Đã kiểm field paths qua nested relationships, fragments và aliases.
- [ ] Đã kiểm Mutation READ/UPDATE/SHARE với policy riêng, không chỉ role.
- [ ] Với write, đã snapshot dữ liệu và xác minh không có side effect trái quyền.
- [ ] Đã xét job async, export, GraphQL subscription nếu nằm trong phạm vi.
- [ ] Đã kiểm validation arguments, page size, complexity/depth và N+1 trong budget an toàn.
- [ ] Đã rà DataLoader/cache theo principal/tenant và per-request boundaries.
- [ ] Không xem introspection disabled là thay thế authorization.
- [ ] Đã phân biệt `data`, `errors`, `path`, `extensions` và HTTP status.
- [ ] Error messages không rò SQL, stack traces, secrets hoặc thông tin riêng.
- [ ] ZAP đúng Context/GraphQL add-on/schema import, không tự quét production hoặc destructive operations.
- [ ] Semgrep/CodeQL đã quét resolver/service/repository/SDL liên quan; findings được triage.
- [ ] Đã giữ riêng các entrypoint paths có cùng root cause khi cần hồi quy.
- [ ] `INCONCLUSIVE`/`NOT_RUN`/`COVERAGE_GAP` không được tự động đánh PASS.
- [ ] CI/CD đo **operation × field path × principal × object × action**, không chỉ URL count.
- [ ] Evidence đã redact: không lưu bearer token/cookie/PII/customer content.
- [ ] Đã cleanup object, grants, job nền và test accounts sau các mutation.
- [ ] Có chủ sở hữu, lý do và thời điểm xem lại cho các ngoại lệ kiểm thử.

**Kết luận:** GraphQL cung cấp một bề mặt dữ liệu linh hoạt, nơi **schema cho biết “có thể hỏi gì”**, **resolver quyết định “lấy dữ liệu như thế nào”**, còn **authorization quyết định “ai được làm gì trên đối tượng/field nào”**. Kết quả scanner chỉ có ý nghĩa khi các chiều này được kiểm chứng cùng nhau. Semgrep/CodeQL hỗ trợ nhận diện source→resolver→repository/write và những đường rủi ro; ZAP và API tests kiểm tra hành vi của bản ứng dụng đang chạy. Trọng tâm của DevSecOps không phải số alert hay số URL được quét, mà là **ma trận trường–đối tượng–hành động–danh tính có đối chứng, dữ liệu và side effect được xác minh, cùng coverage trung thực trong CI/CD**.

## Tài liệu tham khảo

- [GraphQL — Learn: Queries and Mutations](https://graphql.org/learn/queries/) — Query, Mutation, variables, aliases, fragments và directives.
- [GraphQL — Learn: Schemas and Types](https://graphql.org/learn/schema/) — SDL, types, arguments, non-null và schema roots.
- [GraphQL — Learn: Authorization](https://graphql.org/learn/authorization/) — kiểm soát quyền theo đối tượng và mô hình dữ liệu.
- [GraphQL over HTTP](https://graphql.github.io/graphql-over-http/draft/) — hành vi HTTP, media type và phân loại response theo bản đặc tả hiện hành/draft.
- [OWASP GraphQL Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/GraphQL_Cheat_Sheet.html) — input validation, access control, complexity, batching và logging.
- [OWASP API Security Top 10 2023](https://owasp.org/API-Security/editions/2023/en/0x11-t10/) — BOLA, BOPLA và BFLA trong API.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — server-side object policy, deny by default và least privilege.
- [Spring for GraphQL Reference](https://docs.spring.io/spring-graphql/reference/) — `@QueryMapping`, `@MutationMapping`, `@SchemaMapping`, data fetching và security integration.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — contexts, authentication, API scanning và add-ons.
- [Playwright Test Documentation](https://playwright.dev/docs/api-testing) — APIRequestContext, tổ chức kiểm thử API và assertions.
- [Semgrep Documentation](https://semgrep.dev/docs/) và [CodeQL Documentation](https://codeql.github.com/docs/) — source–sink/taint/dataflow và xác minh SAST.

