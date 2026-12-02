# Resolver authorization — kiểm soát quyền truy cập ở từng trường và tài nguyên GraphQL

> **Chương:** GraphQL  
> **Bài học:** Resolver authorization  
> **Phạm vi:** Application Security — Injection Prevention  
> **Trọng tâm:** Tất cả các đường đọc/ghi tài nguyên qua GraphQL đều phải tuân theo chính sách **authentication, authorization, tenant isolation** và nguyên tắc **least privilege**; cú pháp GraphQL hợp lệ không đồng nghĩa truy cập hợp lệ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao GraphQL **resolver** là ranh giới thực thi nghiệp vụ và cần kiểm soát quyền ở cấp **operation, field, object, relationship và tenant**.
2. Phân biệt **authentication (AuthN)**, **authorization (AuthZ)**, validation của schema, input validation, bảo vệ injection ở data layer và giới hạn độ phức tạp truy vấn.
3. Tìm các đường **BOLA/IDOR**, **BFLA**, field-level data exposure và cross-tenant leaks qua `Query`, `Mutation`, `node(id)`, nested fields và aliases.
4. Thiết kế **principal/context đáng tin**, service-level policy, fail-closed decisions và query/repository đã được scope theo người gọi.
5. Bảo vệ **list/pagination**, relation traversal, field nhạy cảm, mutations, subscriptions, DataLoader, caching và GraphQL federation.
6. Dùng **parameterized SQL/NoSQL APIs** trong resolvers, không ghép GraphQL arguments thành truy vấn của một interpreter khác.
7. Triển khai ví dụ thực tế bằng TypeScript/GraphQL server, Python, Java hoặc Go và hiểu vị trí đặt kiểm tra quyền.
8. Viết ma trận **multi-user, multi-tenant, multi-path** cùng integration tests để chứng minh dữ liệu không thể đọc hoặc sửa qua bất kỳ resolver nào ngoài quyền.

## 1. Resolver authorization là gì?

GraphQL cho phép client mô tả dữ liệu muốn nhận hoặc thao tác muốn thực hiện qua một schema. Server triển khai các **resolver functions** để lấy dữ liệu, thực thi nghiệp vụ và dựng kết quả trả về.

Ví dụ:

```graphql
query InvoiceDetails($id: ID!) {
  invoice(id: $id) {
    id
    number
    totalAmount
    customer {
      id
      displayName
    }
  }
}
```

Mỗi trường có thể được xử lý bởi resolver riêng hoặc default resolver. Một request có thể đi qua nhiều bước:

```text
Query.invoice
  ↓
Invoice.totalAmount
  ↓
Invoice.customer
  ↓
Customer.displayName
```

**Resolver authorization** bảo đảm ở từng điểm truy cập, server chỉ cung cấp thông tin hoặc cho thực thi hành động nếu **principal hiện tại được phép đối với tài nguyên và trường cụ thể**.

Nó **không chỉ là check token tại HTTP endpoint `/graphql`**. Một request được xác thực vẫn có thể xin hóa đơn của tenant khác, đọc field chỉ dành cho kế toán, hoặc cập nhật record của người khác.

## 2. Vì sao GraphQL tạo nhiều đường truy cập hơn một endpoint REST?

Một API REST có thể tách các route `GET /invoices/:id`, `GET /customers/:id` và `PATCH /invoices/:id`. Trong GraphQL, client có thể yêu cầu nhiều loại dữ liệu trong **một operation**, gồm nested relationships.

```graphql
query {
  me {
    id
    organization {
      invoices(first: 5) {
        nodes {
          id
          totalAmount
          internalNotes
        }
      }
    }
  }
}
```

Nếu developer chỉ thêm authorization ở `Query.invoice` mà bỏ qua `Organization.invoices`, client có thể đi **đường nested** để đọc cùng tài nguyên.

Ngược lại, nếu chỉ kiểm tra ở resolver `Organization.invoices` mà có `Query.node(id)` hoặc `Invoice.customer` dẫn đến tài nguyên tương tự, vẫn có đường truy cập khác.

**Một đối tượng GraphQL có thể được đi tới qua nhiều cạnh (edges).** Chính sách không được phụ thuộc vào việc client dùng đường truy vấn “dễ thấy” nào.

## 3. Các thành phần GraphQL cần nhận diện

| Thành phần | Vai trò | Câu hỏi an ninh |
| --- | --- | --- |
| **Schema** | Khai báo type, fields, operations | Field nào tồn tại và có thể chọn? |
| **Query** | Operation đọc dữ liệu | Ai được đọc tập tài nguyên nào? |
| **Mutation** | Operation thay đổi state | Ai được thực hiện hành động gì trên object nào? |
| **Subscription** | Nhận sự kiện liên tục | Ai được đăng ký và còn quyền tại thời điểm event? |
| **Resolver** | Lấy/biến đổi dữ liệu cho field | Có kiểm tra quyền đúng scope không? |
| **Parent/source** | Object đầu vào của field resolver | Có đáng tin về tenant/owner và trường được phép không? |
| **Args/variables** | Giá trị do client điều khiển | Có validate kiểu, quota và ngữ nghĩa? |
| **Context** | Principal, tenant, request dependencies | Có được tạo từ identity đã xác thực? |
| **DataLoader** | Batch/cache đọc dữ liệu | Cache có tách theo principal/tenant và AuthZ không? |
| **Repository/service** | Query DB hoặc gọi downstream | Có enforce data scope và policy ở mọi entrypoint? |
| **Directives/middleware** | Logic tái sử dụng | Có thật sự thực thi, không chỉ gắn annotation? |

Schema validation xác nhận input **phù hợp kiểu GraphQL**. Nó **không biết** caller có quyền đối với `invoice(id: "i-481")` hay không.

## 4. AuthN, AuthZ và input validation khác nhau

Một request có thể:

- Có JWT hợp lệ nhưng không thuộc tenant của hóa đơn.
- Có quyền xem hóa đơn nhưng không được đọc `internalNotes`.
- Có quyền đọc nhưng không được mutation `approveInvoice`.
- Có field arguments đúng schema nhưng chứa giá trị mà DB query builder không được nối thẳng vào SQL.
- Có truy vấn hợp lệ nhưng depth/aliases quá lớn, dẫn tới DoS.

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Authentication** | Caller là ai? | Kiểm tra JWT/session trên server |
| **Operation authorization** | Được thực hiện hành động này không? | Chỉ finance role được approve |
| **Object authorization** | Có quyền với object này không? | Invoice thuộc tenant hiện tại |
| **Field authorization** | Có quyền đọc/sửa trường này không? | Ẩn `internalNotes` |
| **Relation authorization** | Có được duyệt cạnh/nested list này không? | Chỉ được xem invoices thuộc organization |
| **Validation** | Dữ liệu đúng kiểu/giá trị/range không? | `first` từ 1–50 |
| **Injection prevention** | Dữ liệu có bị biến thành cú pháp của sink khác không? | SQL bind params |
| **Resource limits** | Chi phí thực thi có trong ngân sách không? | Depth/complexity/alias budgets |

**Không được thay một lớp bằng lớp khác.** Đặc biệt, “GraphQL variables đã type-check” không phải “SQL được parameterized”, và “đã authenticated” không phải “được xem mọi object”.

## 5. Threat model: các nguồn và sink

Một client có thể kiểm soát:

- Operation selection: `Query`, `Mutation`, `Subscription`.
- GraphQL document, aliases, fragments, operation name (nếu cho ad hoc queries).
- Arguments và variable values: `id`, `tenantId`, `filter`, `sort`, `first`, `cursor`.
- Global ID được lấy từ một màn hình, log hoặc một tenant khác.
- Các field input object dùng cho mutation.
- Subscription filter, pagination và batch request envelope nếu được hỗ trợ.

Một resolver có thể đọc/ghi:

- Database qua ORM/SQL/NoSQL.
- Object storage, files và report exports.
- Internal REST/gRPC services.
- Cache, DataLoader và search index.
- Payment/notification/workflow services.
- AI tools hoặc command/template systems phía sau.

```mermaid
flowchart LR
    A[GraphQL document + variables] --> B[Parse + validate schema]
    B --> C[Authenticate principal]
    C --> D[Root field resolver]
    D --> E[Object / nested field resolvers]
    E --> F[Service policy]
    F --> G[Scoped data access]
    G --> H[DB / cache / external service]
    D -. Không AuthZ .-> X[IDOR / BFLA / cross-tenant]
    E -. Không AuthZ .-> X
    H --> I[Response field serialization]
```

**Điểm tin cậy:** Dữ liệu input chỉ trở thành **tham số**, không tự là bằng chứng quyền. Context server phải xác định identity và policy; repository phải giữ data scope.

## 6. BOLA/IDOR trong GraphQL

**Broken Object Level Authorization (BOLA)**, thường gặp dưới dạng IDOR, xảy ra khi client có thể tham chiếu một object bằng ID và server trả hoặc thao tác lên object mà không xác minh quyền.

Ví dụ:

```graphql
query GetInvoice($id: ID!) {
  invoice(id: $id) {
    id
    number
    totalAmount
  }
}
```

Resolver không an toàn:

```typescript
const resolvers = {
  Query: {
    invoice: (_parent: unknown, args: { id: string }, ctx: Context) => {
      // KHÔNG AN TOÀN: tìm theo ID mà không xét principal/tenant.
      return ctx.db.invoice.findUnique({ where: { id: args.id } });
    }
  }
};
```

Client chỉ cần thay `id`. ID có thể là UUID ngẫu nhiên, nhưng **khó đoán không đồng nghĩa được phép truy cập**.

Cách đúng: **tìm object trong phạm vi dữ liệu được phép**, sau đó áp chi tiết policy nếu cần.

```typescript
const resolvers = {
  Query: {
    invoice: async (
      _parent: unknown,
      args: { id: string },
      ctx: Context
    ) => {
      const principal = requirePrincipal(ctx);

      return ctx.db.invoice.findFirst({
        where: {
          id: args.id,
          tenantId: principal.tenantId
        }
      });
    }
  }
};
```

Ví dụ chỉ minh họa scope tenant; trong hệ thống có invoices chia sẻ hoặc ACL phức tạp, cần kiểm tra thêm **owner, membership, assignment, resource status và policy**. Truy vấn scoped không tự thay toàn bộ logic quyền.

## 7. BFLA: một mutation hợp lệ không đồng nghĩa được gọi

**Broken Function Level Authorization (BFLA)** xảy ra khi caller truy cập một chức năng lẽ ra chỉ dành cho role/privilege khác.

Schema:

```graphql
type Mutation {
  approveInvoice(id: ID!): Invoice!
  deleteTenant(id: ID!): Boolean!
}
```

Schema nói hàm **tồn tại**, không quyết định user được gọi.

Anti-pattern:

```typescript
Mutation: {
  approveInvoice: (_: unknown, { id }: { id: string }, ctx: Context) =>
    ctx.billingService.approve(id)
}
```

Cần kiểm tra **action + resource + principal**:

```typescript
Mutation: {
  approveInvoice: async (
    _: unknown,
    { id }: { id: string },
    ctx: Context
  ) => {
    const principal = requirePrincipal(ctx);
    const invoice = await ctx.invoiceService.requireVisibleInvoice(
      principal, id
    );

    await ctx.authorization.require(
      principal, "invoice:approve", invoice
    );

    return ctx.invoiceService.approveAuthorized(
      principal, invoice.id
    );
  }
}
```

Các phương thức `requireVisibleInvoice`, `require` và `approveAuthorized` là **API thiết kế minh họa**, không phải built-in GraphQL. Implementation thật phải bảo vệ **time-of-check/time-of-use**, state transitions, concurrency và DB constraints trong service/transaction, không chỉ check một lần trong resolver.

## 8. Field-level data exposure: trường nhạy cảm cần quyền riêng

Một schema có thể có:

```graphql
type User {
  id: ID!
  displayName: String!
  email: String
  phoneNumber: String
  securityNotes: String
}
```

Khả năng đọc một `User` object **không đồng nghĩa** được đọc `email` hoặc `securityNotes`. Nếu parent object có thuộc tính `securityNotes` và GraphQL dùng **default field resolver**, field đó có thể được trả mà không đi qua policy custom.

Ví dụ không an toàn về thiết kế:

```typescript
// GraphQL default resolver có thể đọc user.securityNotes
// nếu schema expose field đó mà không có resolver kiểm quyền.
return ctx.db.user.findUnique({ where: { id } });
```

Hướng thiết kế tốt:

- Mỗi field nhạy cảm có explicit resolver gọi policy/service.
- Hoặc service trả **DTO đã được project** chỉ gồm fields caller được phép.
- Cân nhắc bỏ hẳn field không nên công bố khỏi schema public.
- Nếu field có thể bị từ chối tùy user, thiết kế GraphQL nullability/error semantics phù hợp.
- Test truy cập field qua **mọi parent path** và mọi role, không chỉ một query.

### Field resolver minh họa

```typescript
User: {
  email: async (user: UserRecord, _args: unknown, ctx: Context) => {
    const principal = requirePrincipal(ctx);
    if (!ctx.policy.canReadEmail(principal, user)) {
      return null;
    }
    return user.email;
  }
}
```

Cần nêu rõ trong API contract khi một field có thể null do **không có dữ liệu** hoặc do **không có quyền**. Một số sản phẩm muốn trả `FORBIDDEN` error thay vì null; lựa chọn ảnh hưởng UX, GraphQL null propagation và khả năng tiết lộ sự tồn tại của dữ liệu.

## 9. Định nghĩa schema làm ví dụ xuyên suốt

Giả sử nền tảng quản lý hóa đơn đa tenant:

```graphql
scalar DateTime

type Query {
  me: User
  invoice(id: ID!): Invoice
  customer(id: ID!): Customer
  invoices(first: Int = 20, after: String): InvoiceConnection!
  node(id: ID!): Node
}

type Mutation {
  updateInvoiceNote(id: ID!, note: String!): Invoice!
  approveInvoice(id: ID!): Invoice!
}

interface Node {
  id: ID!
}

type Invoice implements Node {
  id: ID!
  number: String!
  totalAmount: Float!
  status: String!
  customer: Customer!
  internalNotes: String
}

type Customer implements Node {
  id: ID!
  displayName: String!
  privateEmail: String
  invoices(first: Int = 20): [Invoice!]!
}

type User implements Node {
  id: ID!
  displayName: String!
  email: String
}

type InvoiceConnection {
  nodes: [Invoice!]!
  pageInfo: PageInfo!
}

type PageInfo {
  endCursor: String
  hasNextPage: Boolean!
}
```

Ở schema này:

- `invoice(id)` và `node(id)` cần object-level AuthZ.
- `invoices` và `Customer.invoices` phải lọc theo quyền ngay trong dữ liệu đầu ra.
- `Invoice.internalNotes`, `Customer.privateEmail`, `User.email` có field-level policy.
- `approveInvoice` cần business action authorization và state validation.
- Pagination phải được áp **trên tập đã scope**, tránh rò qua list/filter/cursor.
- `Customer` được truy cập qua nested field vẫn phải được bảo vệ.

Schema không tự có policies. Chúng phải nằm trong resolver, service, repository, directive middleware **được triển khai và kiểm thử**.

## 10. Context chứa principal thế nào cho đáng tin?

GraphQL `context` thường mang thông tin request-level, ví dụ principal, tenant, locale, database connection, per-request loaders và logger.

**Không để client tự viết context**:

```typescript
// KHÔNG AN TOÀN:
const context = {
  userId: req.body.userId,
  tenantId: req.body.tenantId,
  role: req.body.role
};
```

Thay bằng: middleware xác thực token/session, sau đó tạo principal từ identity đã xác minh.

```typescript
type Principal = {
  userId: string;
  tenantId: string;
  roles: readonly string[];
};

type Context = {
  principal: Principal | null;
  db: DatabaseClient;
  policy: PolicyService;
  loaders: RequestLoaders;
};

function requirePrincipal(ctx: Context): Principal {
  if (!ctx.principal) {
    throw new GraphQLError("Authentication required", {
      extensions: { code: "UNAUTHENTICATED" }
    });
  }
  return ctx.principal;
}
```

`GraphQLError` đến từ `graphql` package; `DatabaseClient`, `PolicyService`, `RequestLoaders` là interfaces của ứng dụng.

**Quy tắc:**

1. Validate token/signature, issuer, audience, expiry và session status theo auth stack.
2. Tạo context phía server, không từ GraphQL variables.
3. Tenant selection của user phải được kiểm tra dựa trên membership/authorization.
4. Không sử dụng một mutable singleton context cho nhiều requests.
5. Tránh log raw token hoặc toàn bộ context có credentials.
6. Nếu context bị thiếu principal ở resolver yêu cầu quyền, **fail closed**.
7. Đối với subscriptions/long-lived connections, có chính sách re-auth/revoke riêng.

## 11. Một policy service thay vì tự lặp kiểm tra role rời rạc

Một ứng dụng phát triển có thể có hàng trăm resolvers. Nếu mỗi resolver tự kiểm tra `role === "admin"` hoặc `tenantId` theo cách khác nhau, dễ tạo bypass và khó audit.

Một service chung có thể định nghĩa:

```typescript
interface AuthorizationPolicy {
  canReadInvoice(principal: Principal, invoice: InvoiceRecord): boolean;
  canReadCustomer(principal: Principal, customer: CustomerRecord): boolean;
  canReadInternalNotes(principal: Principal, invoice: InvoiceRecord): boolean;
  canUpdateInvoiceNote(principal: Principal, invoice: InvoiceRecord): boolean;
  canApproveInvoice(principal: Principal, invoice: InvoiceRecord): boolean;
}
```

Quyết định phụ thuộc:

- Principal identity và tenant membership.
- Action `read`/`update`/`approve`.
- Resource ownership, tenant, ACL và status.
- Business attributes: project, department, assignment hoặc approval state.
- Chính sách môi trường/feature gate khi thực sự có tác dụng bảo mật.

**Policy service không miễn trừ việc gọi nó.** Nếu một resolver khác truy cập repository trực tiếp và bỏ qua policy, vẫn có lỗ hổng. Một kiến trúc mạnh đưa **scoped data access và authorization** xuống service/repository, đồng thời áp field rules ở GraphQL boundary.

## 12. Default deny và object fetch có scope

Có hai kiểu thiết kế phổ biến:

**A. Fetch tùy ý rồi kiểm tra:**

```typescript
const invoice = await db.invoice.findUnique({ where: { id } });
if (!invoice || invoice.tenantId !== principal.tenantId) {
  return null;
}
return invoice;
```

**B. Fetch trong scope được phép:**

```typescript
return db.invoice.findFirst({
  where: {
    id,
    tenantId: principal.tenantId
  }
});
```

B thường giảm khả năng dữ liệu vượt tenant đi sâu vào call stack. Nhưng nếu chính sách phức tạp hơn tenant equality, có thể phải dùng scoped query **và** policy decision riêng.

Một số trường hợp authorization phụ thuộc record state cần đọc metadata tối thiểu trước khi quyết định. Khi đó, phương thức `requireAuthorized...` trong service phải giữ data access **nội bộ** và không lộ object chưa được phép ra resolver/response.

**Default deny:** Nếu không tìm thấy principal, policy không rõ, ACL service unavailable hoặc tenant không khớp, **không tự cho phép**. Cần có handling rõ cho availability mà không mặc định mở rộng quyền.

## 13. Global IDs và `node(id)`: opaque ID không là mật khẩu

Một số GraphQL clients sử dụng global IDs, đôi khi mã hóa type và database ID thành Base64, ví dụ một giá trị có ý nghĩa tương tự `Invoice:481`.

**Base64 không mã hóa và không xác thực quyền**. Ngay cả ID ngẫu nhiên cũng không chứng minh caller được đọc object.

Ví dụ query:

```graphql
query NodeLookup($id: ID!) {
  node(id: $id) {
    id
    ... on Invoice {
      number
      totalAmount
    }
    ... on Customer {
      displayName
      privateEmail
    }
  }
}
```

Resolver tổng quát nguy hiểm nếu decode type/id rồi gọi `findById` và trả object ngay.

Cách đúng:

1. Parse ID theo grammar hẹp; từ chối type/format không hỗ trợ.
2. Ánh xạ `type` sang **allowlist resolver/service** do server sở hữu.
3. Tra object trong tenant scope và kiểm tra quyền đọc cho type đó.
4. Khi field nhạy cảm được chọn, field resolver tiếp tục kiểm tra quyền tương ứng.
5. Từ chối ID quá dài hoặc malformed; không lấy path/SQL/table name từ raw decoded string.
6. Tránh tiết lộ sự tồn tại object qua thông báo lỗi khác nhau nếu policy muốn ẩn.
7. Test cùng object qua `Query.invoice`, `Query.node` và nested routes.

### Registry khái niệm

```typescript
const nodeLoaders = {
  Invoice: loadAuthorizedInvoice,
  Customer: loadAuthorizedCustomer
} as const;

// KHÔNG truy cập database table bằng raw type input.
// Chỉ dispatch qua registry đã review.
```

**ID chỉ định danh. Quyền truy cập là một quyết định độc lập.**

## 14. Tenant isolation phải được áp ở mọi query/relation

Giả sử tenant A và B đều có invoices.

Một API không an toàn:

```typescript
invoices: (_: unknown, args: { first: number }, ctx: Context) =>
  ctx.db.invoice.findMany({ take: args.first });
```

Nó trả dữ liệu từ nhiều tenants nếu DB query không tự scope.

Cách tốt hơn:

```typescript
invoices: async (_: unknown, args: { first?: number }, ctx: Context) => {
  const principal = requirePrincipal(ctx);
  const first = validatePageSize(args.first, 20, 50);

  // Scope dựa vào cả tenant và assignment/role.
  const where = principal.roles.includes("finance")
    ? { tenantId: principal.tenantId }
    : { tenantId: principal.tenantId, assignedUserId: principal.userId };

  // Repository API minh họa: phải trả InvoiceConnection,
  // lọc theo where TRƯỚC sort/cursor/pagination/count.
  return ctx.invoiceRepository.listConnection({
    where,
    first,
    orderBy: [{ createdAt: "desc" }, { id: "desc" }]
  });
}
```

Cần kiểm tra thêm:

- Caller có quyền **list** loại tài nguyên này không?
- Tenant có ACL/role filters khác nhau không?
- Có record “shared with user” và logic union ACL không?
- Filter do user cung cấp có thể loại bỏ/ghi đè tenant predicate không?
- Cursor có thể bị thay để lấy dữ liệu tenant khác không?
- Count/aggregate có scope tương tự không?

**Tenant ID trong GraphQL arguments không phải source of truth.** Nếu ứng dụng hỗ trợ chuyển tenant, principal phải được kiểm tra membership trước khi chọn active tenant.

## 15. List filtering phải diễn ra trước pagination và counting

Anti-pattern:

```typescript
const rows = await db.invoice.findMany({ take: 20 });
return rows.filter(row => canReadInvoice(principal, row));
```

Nó có thể khiến:

- Page thiếu số phần tử và pagination sai.
- `totalCount` tiết lộ số record ngoài quyền.
- Cursor tiến qua records không được phép.
- Bộ nhớ/DB workload tăng khi cố tìm thêm phần tử được phép.
- Record sorting/search ảnh hưởng đầu ra dù data bị lọc sau đó.

**Ưu tiên apply auth scope ngay trong query** trước `ORDER BY`, `LIMIT`, cursor, count và aggregate.

```text
Đúng:
Authorized scope → Business filters → Sort → Pagination → Response

Dễ sai:
All records → Sort → Limit → Filter unauthorized → Response
```

Đối với policy rất phức tạp cần post-filter, phải thiết kế một thuật toán paging giữ giới hạn tài nguyên và không tiết lộ counts/cursors ngoài scope; không chỉ thêm `filter` ở cuối.

## 16. Nested resolver không được tin quyền từ parent một cách mù quáng

Ví dụ:

```graphql
query {
  customer(id: "c-12") {
    invoices(first: 20) {
      id
      number
    }
  }
}
```

Ngay cả nếu `customer` được truy cập hợp lệ, caller **không nhất thiết có quyền đọc tất cả invoices của customer**.

Anti-pattern:

```typescript
Customer: {
  invoices: (customer: CustomerRecord, _args: unknown, ctx: Context) =>
    ctx.db.invoice.findMany({
      where: { customerId: customer.id }
    })
}
```

Nên bổ sung scope theo tenant và policy của invoices:

```typescript
Customer: {
  invoices: async (
    customer: CustomerRecord,
    args: { first?: number },
    ctx: Context
  ) => {
    const principal = requirePrincipal(ctx);
    await ctx.policy.requireReadCustomer(principal, customer);

    return ctx.invoiceService.listReadableForCustomer({
      principal,
      customerId: customer.id,
      limit: validatePageSize(args.first, 20, 50)
    });
  }
}
```

Khi một nested resolver được tái sử dụng qua `node` hoặc một query khác, nó vẫn giữ check. **Không phụ thuộc client đã đi qua root resolver nào trước đó.**

## 17. Relation edges có thể lộ thông tin ngay cả khi field bị null

Một application có thể trả `customer { invoices { id } }` hoặc counts `customer { invoiceCount }`.

Dù trường nhạy cảm `totalAmount` bị ẩn, caller có thể học:

- Có bao nhiêu hóa đơn.
- Những IDs nào tồn tại.
- Status của business process.
- Thời điểm tài liệu được tạo.
- Liên hệ giữa user và organization.

**Authorization cần xét chính các edges, counts và metadata** chứ không chỉ raw PII.

Ví dụ:

```graphql
query {
  customer(id: "c-12") {
    invoiceCount
    invoices(first: 1) { id }
  }
}
```

Nếu caller không được liệt kê invoices, cả `invoiceCount` cũng không nên lấy từ **all records** rồi trả số chính xác. Các aggregation resolvers thường bị bỏ sót khi review BOLA.

## 18. Mutations: quyền đọc khác quyền sửa, và input không được mass assign

Ví dụ:

```graphql
mutation UpdateNote($id: ID!, $note: String!) {
  updateInvoiceNote(id: $id, note: $note) {
    id
    internalNotes
  }
}
```

Một người có quyền đọc hóa đơn **không mặc định** được sửa ghi chú. Resolver phải xác minh:

- Caller được phép `invoice:edit_note`.
- Invoice thuộc tenant/ACL hợp lệ.
- Business state cho phép chỉnh sửa.
- `note` có type, length, content policy.
- Không cho client ghi tùy ý fields như `tenantId`, `approvedBy`, `status`.

Anti-pattern:

```typescript
// KHÔNG NÊN: mass assignment từ GraphQL input.
await db.invoice.update({
  where: { id },
  data: args.input
});
```

Hướng tốt hơn:

```typescript
await ctx.invoiceService.updateNote({
  principal,
  invoiceId: id,
  note: validateNote(args.note)
});
```

`invoiceService.updateNote` phải kiểm tra quyền **trong transaction/mutation workflow** hoặc dùng một update có điều kiện đủ để giảm TOCTOU; không để resolver là lớp bảo vệ duy nhất nếu service có nhiều callers.

## 19. Role-based, attribute-based và relationship-based authorization

Không phải ứng dụng nào cũng phù hợp check role đơn giản.

| Mô hình | Quyết định dựa trên | Ví dụ |
| --- | --- | --- |
| **RBAC** | Role của principal | Role finance được approve |
| **ABAC** | Thuộc tính subject/resource/context | Tenant + status + department |
| **ReBAC** | Mối quan hệ giữa subject và object | Member của project được đọc file |
| **Ownership** | Chủ sở hữu tài nguyên | Creator được sửa draft của mình |
| **Capability/delegation** | Quyền được cấp có scope và TTL | Link chia sẻ có thời hạn |

Một policy hỗn hợp có thể là:

```text
allow invoice:read khi:
    principal.tenant_id == invoice.tenant_id
    và (
        principal có role finance
        hoặc principal được assignment đến invoice
        hoặc principal có share permission hợp lệ
    )
    và invoice không thuộc trạng thái bị khóa theo policy
```

**Không cần đưa toàn bộ logic RBAC/ABAC vào từng resolver.** Resolver nên gọi một service policy nhất quán, được kiểm thử cho từng action, resource và principal.

## 20. Aliases: một operation có thể thử nhiều object IDs

GraphQL hỗ trợ aliases cho cùng field:

```graphql
query CheckSeveralObjects {
  first: invoice(id: "i-101") { id number }
  second: invoice(id: "i-102") { id number }
  third: invoice(id: "i-103") { id number }
}
```

Nếu resolver `invoice` đã có AuthZ theo từng object, các aliases vẫn bị chặn đúng. Nhưng nếu ứng dụng chỉ kiểm tra một biến `invoiceId` ở middleware trước request hoặc chỉ nhìn operation name, những lựa chọn khác có thể bị bỏ qua.

**Quy tắc:** Quyền không được kiểm tra theo assumption “một HTTP request chỉ truy cập một object”. Một document có thể chứa nhiều aliases, fragments và nested selections; **mọi đường truy cập đến tài nguyên** cần policy.

### Aliases không phải bypass tự động

Aliases là tính năng hợp lệ. Rủi ro xuất hiện khi AuthZ chỉ ở root/wrapper sai chỗ hoặc khi aliases được dùng để tăng số lần gọi dữ liệu. Vì vậy cần đồng thời:

- Authorization trong resolvers/services.
- Cost analysis và giới hạn aliases/fields/operations.
- Rate limit theo caller/tenant.
- Audit phù hợp khi một request chứa nhiều hành động.

**Đừng khắc phục bằng cách vô hiệu mọi aliases nếu sản phẩm cần chúng** mà bỏ qua lỗi authorization gốc.

## 21. Fragments và type conditions: bảo vệ field dù được chọn gián tiếp

GraphQL fragments có thể yêu cầu cùng trường qua nhiều chỗ:

```graphql
fragment ConfidentialInvoiceFields on Invoice {
  internalNotes
  totalAmount
}

query Example($id: ID!) {
  invoice(id: $id) {
    id
    ...ConfidentialInvoiceFields
  }
}
```

Một cách bảo vệ sai là xem tên field trong text query hoặc blacklist một đoạn ký tự. Client có thể dùng fragments, aliases, inline fragments và operation khác.

**Nên kiểm tra quyền ở resolver của `Invoice.internalNotes`** và, khi cần, ở service đọc giá trị nhạy cảm, bất kể field được chọn theo cú pháp nào.

Với interfaces/unions:

```graphql
query {
  search(term: "report") {
    ... on Invoice { internalNotes }
    ... on Customer { privateEmail }
  }
}
```

Mỗi concrete type field cần policy riêng; logic search/result filtering cũng cần scope. Fragment chỉ thay **cách chọn fields**, không tạo quyền.

## 22. DataLoader: hiệu năng và rủi ro cache cross-user

DataLoader thường gom nhiều lần tải object thành một batch và cache kết quả để giảm N+1 queries. Nhưng cache sai scope có thể rò dữ liệu:

```typescript
// KHÔNG NÊN: singleton loader toàn ứng dụng, chỉ cache theo ID.
const invoiceLoader = new DataLoader(ids =>
  db.invoice.findMany({ where: { id: { in: [...ids] } } })
);
```

Nếu kết quả được cache theo `id` mà không gắn principal/tenant/permission, một user có quyền cao có thể làm cache chứa object rồi user khác nhận lại object đó.

### Thiết kế loader per request

```typescript
function createRequestLoaders(
  principal: Principal,
  db: DatabaseClient
): RequestLoaders {
  return {
    invoiceById: new DataLoader<string, InvoiceRecord | null>(
      async (ids) => {
        const rows = await db.invoice.findMany({
          where: {
            id: { in: [...ids] },
            tenantId: principal.tenantId
          }
        });

        // Tenant scope chưa đủ cho staff chỉ xem invoice được giao.
        // Áp thêm policy object trên batch trước khi cache kết quả.
        const permitted = rows.filter(row => canReadInvoice(principal, row));
        const byId = new Map(permitted.map(row => [row.id, row]));
        return ids.map(id => byId.get(id) ?? null);
      }
    )
  };
}
```

Các interfaces là của ứng dụng; `DataLoader` đến từ thư viện `dataloader`. Trong callback, **kết quả phải trả đúng thứ tự keys** và có placeholder cho ID không tồn tại/không được phép, vì batch query của DB không bảo đảm thứ tự.

**Per-request scope** giảm nguy cơ cross-user cache, nhưng:

- Nếu context của một request hỗ trợ chuyển tenant/impersonation, cần invalidate/rebuild loader đúng principal.
- Record có thể còn bị hạn chế bởi ACL ngoài tenant equality.
- Loader batch service có thể cần permission-filtering per object.
- Cache có thể chứa data trước mutation; cần invalidate/clear phù hợp.
- Không dùng shared Redis cache theo `id` cho dữ liệu đã projection theo quyền, trừ khi cache key và access policy bao quát principal/scope.

**DataLoader giải bài toán N+1, không phải authorization engine.**

## 23. DataLoader trả object nội bộ: phải kiểm tra field-level policy

Giả sử loader nạp toàn bộ DB record có `internalNotes`, `secretTags` và `customerEmail`. Dù `Query.invoice` có tenant check, một default field resolver có thể trả các thuộc tính đó nếu schema expose.

Tùy thiết kế:

1. **DTO projection:** loader chỉ đọc fields an toàn cho phần lớn callers; fields nhạy cảm có loader riêng với AuthZ.
2. **Explicit field resolver:** có `Invoice.internalNotes` gọi policy và nạp riêng nếu được phép.
3. **Policy-aware data service:** trả model/projection phù hợp principal và action.
4. **Data classification:** không gửi secrets vào GraphQL context nếu không cần.

Ví dụ:

```typescript
Invoice: {
  internalNotes: async (invoice: InvoiceRecord, _: unknown, ctx: Context) => {
    const principal = requirePrincipal(ctx);
    if (!ctx.policy.canReadInternalNotes(principal, invoice)) {
      return null;
    }

    return ctx.invoiceRepository.loadInternalNotes({
      invoiceId: invoice.id,
      tenantId: principal.tenantId
    });
  }
}
```

**Repository method cũng phải giữ scope** nếu được dùng ở nơi khác. Nếu permission có thể thay giữa lúc check và read, cần xem yêu cầu transaction/snapshot hoặc backend-enforced policy tương ứng.

## 24. GraphQL variables giúp dữ liệu tách khỏi GraphQL document, nhưng không tự chống SQL injection

Một GraphQL request có thể gửi:

```graphql
query SearchInvoices($term: String!) {
  searchInvoices(term: $term) {
    id
    number
  }
}
```

Variables là cách truyền values thay vì tạo GraphQL document bằng string concatenation. Tuy nhiên resolver vẫn có thể nối `term` vào SQL:

```typescript
// KHÔNG AN TOÀN: GraphQL variable không bảo vệ SQL string.
const sql =
  "SELECT id, number FROM invoices WHERE number LIKE '%" +
  args.term +
  "%'";
return db.unsafeQuery(sql);
```

### Hướng đúng: bind parameters ở data sink

```typescript
const term = validateSearchTerm(args.term);

const rows = await db.query(
  "SELECT id, number FROM invoices " +
  "WHERE tenant_id = $1 AND number ILIKE $2 " +
  "ORDER BY id LIMIT $3",
  [principal.tenantId, "%" + term + "%", pageLimit]
);
```

Cú pháp `$1`/`$2`/`$3` minh họa driver SQL hỗ trợ positional binding, ví dụ PostgreSQL; API `db.query` là giả định. Trong SQL `LIKE`, dấu `%` và `_` vẫn là **wildcard semantics**: nếu mục tiêu là tìm **literal substring**, cần escape LIKE metacharacters đúng database dialect và dùng `ESCAPE` theo driver. Binding chống **SQL syntax injection** nhưng không tự bảo đảm logic tìm kiếm đúng.

**GraphQL schema validation ≠ parameterization của SQL/NoSQL/LDAP/OS command.** Mỗi interpreter phía sau phải có phòng vệ theo ngữ cảnh.

## 25. Filter/sort inputs: không lấy tên cột hoặc field DB từ raw GraphQL arguments

Ví dụ:

```graphql
query {
  invoices(sortBy: "createdAt", direction: DESC) {
    nodes { id number }
  }
}
```

Một anti-pattern là:

```typescript
// KHÔNG NÊN cho user chọn cột/raw ORDER BY expression.
const sql = "SELECT * FROM invoices ORDER BY " + args.sortBy;
```

SQL parameters không dùng trực tiếp để bind **column identifiers** trong `ORDER BY`. Với GraphQL, dùng enum và mapping constant:

```graphql
enum InvoiceSortField {
  CREATED_AT
  NUMBER
}

enum SortDirection {
  ASC
  DESC
}
```

```typescript
const SORT_COLUMNS = {
  CREATED_AT: "created_at",
  NUMBER: "number"
} as const;

const SORT_DIRECTIONS = {
  ASC: "ASC",
  DESC: "DESC"
} as const;

function buildTrustedSort(field: keyof typeof SORT_COLUMNS,
                          direction: keyof typeof SORT_DIRECTIONS) {
  const column = SORT_COLUMNS[field];
  const order = SORT_DIRECTIONS[direction];
  if (!column || !order) throw new Error("Invalid sort");
  return column + " " + order;
}
```

Chỉ đưa `buildTrustedSort` output từ **server-owned maps** vào SQL syntax, và phải kết hợp tenant predicate/limit bindings như mục 24. Tùy ORM, ưu tiên API sort typed thay vì xây raw SQL.

### NoSQL/ORM

Đừng chép raw GraphQL input object thẳng vào NoSQL query operators hoặc ORM `where` nếu input có thể chứa `$ne`, `$or`, nested operator objects, hoặc những field không được lọc. **Project từng field hợp lệ**, kiểm soát operator, limit và tenant predicate tại repository.

## 26. GraphQL input object và mass assignment ở mutations

Một schema có input object:

```graphql
input UpdateInvoiceInput {
  id: ID!
  note: String
  status: String
  tenantId: ID
}
```

Nếu server trực tiếp đưa toàn input vào ORM update, client có thể thử thay `status`, `tenantId` hoặc trường privileged dù UI không hiển thị chúng.

**Tốt hơn:** Thiết kế input theo **ý định nghiệp vụ**.

```graphql
input UpdateInvoiceNoteInput {
  id: ID!
  note: String!
}

type Mutation {
  updateInvoiceNote(input: UpdateInvoiceNoteInput!): Invoice!
}
```

Resolver/service map hẹp:

```typescript
const input = args.input;
const principal = requirePrincipal(ctx);
const note = validateInvoiceNote(input.note);

return ctx.invoiceService.updateNoteAuthorized({
  invoiceId: input.id,
  principal,
  newNote: note
});
```

**Chỉ giảm field trong schema chưa đủ.** Service phải bảo vệ trạng thái/owner/tenant và các callers khác, đặc biệt khi dùng REST/batch job gọi cùng chức năng.

## 27. Authorization của mutations cần an toàn với concurrency

Một pattern dễ có race:

```text
T1: Resolver đọc Invoice.status = DRAFT
T1: Resolver kiểm tra caller được approve
T2: Request khác đổi owner/status hoặc revoke membership
T1: Resolver cập nhật status = APPROVED
```

Nếu policy phụ thuộc trạng thái hiện thời hoặc tenant membership, cần bảo vệ **time-of-check/time-of-use (TOCTOU)**.

Các hướng:

- Đọc/check/update trong transaction với isolation phù hợp.
- Dùng **conditional update** gắn `tenant_id`, `status` và version/optimistic lock.
- Lặp lại kiểm tra policy gần thời điểm commit khi cần.
- Database row-level security hoặc constraints như lớp bổ sung khi phù hợp.
- Side effects (email/payment/webhook) chỉ chạy sau commit hoặc qua outbox được cấp quyền.
- Idempotency và state machine validation.

### SQL conditional update (khái niệm)

```sql
UPDATE invoices
SET status = 'APPROVED', version = version + 1
WHERE id = :invoice_id
  AND tenant_id = :authenticated_tenant
  AND status = 'DRAFT'
  AND version = :expected_version
RETURNING id, tenant_id, status, version;
```

Đây là một phần của solution, không tự thể hiện đầy đủ RBAC: quyền approve vẫn phải được xác định từ principal và policy, không chỉ tenant match.

## 28. Pagination, cursors và counts không được rò scope

Một số GraphQL APIs dùng Relay-style connections:

```graphql
query {
  invoices(first: 20, after: "opaque-cursor") {
    nodes { id number }
    pageInfo { endCursor hasNextPage }
  }
}
```

Cần lưu ý:

- `first` phải có max; không tin unbounded user value.
- Cursor phải được parse/validate, không ghép vào SQL.
- **Cursor không phải authentication token** và có thể được client sửa/nhìn thấy.
- Mọi query dùng cursor phải kèm tenant/ACL scope.
- `totalCount`/aggregates phải đếm trong authorized scope.
- Sorting phải ổn định và deterministic cho pagination.
- Không encode dữ liệu nhạy cảm vào cursor có thể giải mã được nếu API không muốn lộ.
- Nếu cursor có chữ ký để chống tamper, vẫn không bỏ AuthZ.
- Tránh leak qua pageInfo từ dataset ngoài quyền.

### Sai ở thứ tự

```text
Bad: all invoices → global cursor → pagination → tenant filter
Good: authorized invoices → business filters → cursor/pagination
```

Nếu cần hỗ trợ sharing giữa tenants, policy phải quyết định allowed set trước khi counting/paging.

## 29. Error handling: lỗi GraphQL có thể tiết lộ tồn tại tài nguyên

Một server có thể trả:

```json
{
  "data": { "invoice": null },
  "errors": [
    {
      "message": "Forbidden",
      "path": ["invoice"],
      "extensions": { "code": "FORBIDDEN" }
    }
  ]
}
```

GraphQL errors có cấu trúc riêng; một response HTTP có thể mang status 200 khi execution xảy ra errors, tùy server/protocol/config. **Tests phải kiểm tra `data` và `errors`**, không chỉ status HTTP.

Cân nhắc:

- Với object lookup ngoài quyền, trả `null`/`NOT_FOUND` có thể tránh lộ object existence nếu policy cần.
- Với field có quyền khác, có thể trả null hoặc `FORBIDDEN` có kiểm soát.
- Không trả raw stack trace, DB query, SQL errors, internal role names hoặc object owner ID.
- Lỗi không được tự tiết lộ data qua `extensions`, `originalError` hoặc logging middleware.
- Giữ correlation ID an toàn và audit denied decisions trong structured logs.
- Không sử dụng lỗi thật chi tiết để client suy trạng thái giao dịch nhạy cảm nếu có thể tránh.

### GraphQL nullability

Nếu một field khai báo `String!` nhưng resolver trả `null` do thiếu quyền, GraphQL có thể phát sinh error và **null propagation lên parent**, có thể làm mất nhiều phần dữ liệu hơn dự định. Thiết kế field sensitivity và nullability từ đầu; không chỉ thêm `return null` vào field non-null rồi bỏ qua response behavior.

## 30. Introspection và schema visibility không phải AuthZ

GraphQL introspection cho phép client xem schema/type/field information khi server cho phép. Điều này hữu ích cho tooling, nhưng không phải bảo vệ quyền dữ liệu.

**Ngay cả khi tắt introspection ở production**, client có thể:

- Biết field names từ frontend bundle, docs hoặc introspection trước đó.
- Dùng persisted operations đã được chấp nhận.
- Thử queries dựa trên schema đã biết.
- Gọi nested fields qua nhiều đường khác nhau.

**Không thể coi giấu tên field là authorization.** Để bảo vệ thông tin nhạy cảm, field resolver/service phải kiểm tra quyền hoặc field không được nằm trong public schema. Có thể kiểm soát introspection theo môi trường/chính sách sản phẩm, nhưng nó không thay thực thi AuthZ.

## 31. Directives như `@auth`: chỉ hữu ích nếu thực thi thật

Một schema có thể khai báo custom directive:

```graphql
directive @requiresRole(role: String!) on FIELD_DEFINITION

type Mutation {
  approveInvoice(id: ID!): Invoice!
    @requiresRole(role: "FINANCE")
}
```

**Directive declaration không tự tạo kiểm tra quyền.** Server phải có implementation hợp lệ áp policy vào execution path, hoặc build-time schema transform/wrapper.

Các tình huống dễ sai:

1. Directive chỉ check role mà bỏ qua **resource-level AuthZ**.
2. Field từ nested relation không được wrapper.
3. Directive chạy sau resolver đã đọc dữ liệu/side effect.
4. Field inherited/interface/federated bị bỏ qua do schema composition.
5. Resolver ở framework khác không áp chung directive implementation.
6. Developer thêm field mới nhưng quên directive.
7. Query/mutation được xử lý ở một gateway khác không chạy directive.

**Defense-in-depth:** Directive/middleware có thể là lớp enforcement tiện lợi, nhưng **service-level policy** vẫn cần bảo vệ các đường gọi từ GraphQL, REST, jobs và event consumers.

## 32. Persisted queries không thay authorization

**Persisted queries** hoặc operation allowlists giới hạn những documents được phép thực thi, giúp kiểm soát attack surface và query cost. Nhưng một document được allowlist vẫn nhận variables:

```graphql
query ApprovedOperation($id: ID!) {
  invoice(id: $id) { id number }
}
```

Nếu caller thay `$id` thành ID của tenant khác, **operation document vẫn được phép**. Do đó:

- Kiểm tra principal/tenant/object/field ở resolvers.
- Validate variables, IDs, page sizes và business constraints.
- Có per-operation cost/role restrictions khi cần.
- Không coi SHA hash của query là chứng chỉ user có quyền.
- Khi client có nhiều vai trò, allowlist cũng phải áp policy phù hợp.

Persisted queries là **quản lý tài liệu truy vấn**, không phải object-level authorization.

## 33. Query depth/complexity và authorization là hai trục riêng

Một người dùng chỉ được đọc tài nguyên của mình vẫn có thể gửi một query hợp lệ nhưng quá tốn tài nguyên:

```graphql
query {
  me {
    organizations {
      customers {
        invoices {
          customer {
            invoices {
              id
            }
          }
        }
      }
    }
  }
}
```

Rủi ro bao gồm:

- N+1 DB queries.
- CPU/memory/IO quá cao.
- GraphQL aliases tăng số field executions.
- Depth recursion hoặc nhiều fragments.
- List cardinality lớn, pagination không bị giới hạn.
- Expensive aggregations hoặc search terms.
- Repeated authorization service calls cũng gây DoS khi không có budget.

Phòng vệ:

1. Max depth/cost được kiểm tra trước execution.
2. Hạn mức `first`/`limit` và tổng nodes returned.
3. Batching/DataLoader per request, không bỏ AuthZ.
4. Rate/concurrency limit theo user/tenant/operation.
5. Timeouts và cancellation phù hợp với DB/network clients.
6. Persisted operations cho những clients cần kiểm soát chặt.
7. Metrics per resolver/cost và alerts cho bất thường.

**Giới hạn complexity không sửa IDOR**, cũng như AuthZ đúng không tự ngăn DoS.

## 34. Subscriptions: quyền tại kết nối, đăng ký và thời điểm sự kiện

GraphQL subscriptions cho phép gửi dữ liệu liên tục qua WebSocket hoặc cơ chế khác.

Ví dụ:

```graphql
subscription InvoiceUpdates($invoiceId: ID!) {
  invoiceUpdated(invoiceId: $invoiceId) {
    id
    status
    totalAmount
  }
}
```

Kiểm tra một lần lúc handshake có thể không đủ:

- User có thể bị revoke role/tenant membership trong khi kết nối còn sống.
- Invoice đổi owner/tenant hoặc bị xóa.
- Subscription filter do user chọn có thể subscribe object ngoài quyền.
- Message payload có fields nhạy cảm cần policy.
- Shared pub/sub topic có thể trộn events giữa tenants.
- Connection re-authentication và token expiry cần định nghĩa.

### Chính sách nhiều thời điểm

1. AuthN khi tạo connection/session.
2. AuthZ khi đăng ký `invoiceId` hoặc topic.
3. Scope event stream theo tenant/authorized resources.
4. Recheck hoặc invalidate subscription khi quyền thay đổi, dựa trên threat model.
5. Field-level AuthZ khi serialize mỗi event nếu data sensitivity yêu cầu.
6. Rate limits cho subscription count, message rate và payload.
7. Cleanup topics/loaders/context khi disconnect.

**Không coi WebSocket connection đã authenticate là giấy phép vô thời hạn xem mọi sự kiện mới.**

## 35. GraphQL federation: gateway không thể là lớp quyền duy nhất

Trong federated GraphQL, một gateway/router có thể ghép schema và chuyển execution tới subgraphs/services. Một yêu cầu đọc `Invoice.customer` có thể đi qua billing subgraph và customer subgraph.

```mermaid
flowchart LR
    A[GraphQL client] --> B[Router / Gateway]
    B --> C[Billing subgraph]
    B --> D[Customer subgraph]
    C --> E[Billing DB]
    D --> F[Customer DB]
    B --> G[Response]
    H[Signed identity context] --> B
    B -. Scoped propagation .-> C
    B -. Scoped propagation .-> D
```

Các điểm review:

- Router phải xác thực client ở entrypoint phù hợp.
- Subgraphs phải tin danh tính do router/service được xác thực chuyển đến, **không tự tin raw client `X-User-Id`/`X-Tenant-Id`**.
- Dùng mTLS, signed service identity/delegation hoặc cơ chế nội bộ phù hợp.
- Áp AuthZ tại mỗi subgraph/service cho tài nguyên nó sở hữu.
- Dữ liệu representation/reference resolvers như `__resolveReference` cần **object-level authorization**.
- Không cho router chuyển nguyên headers user-controlled vào internal identity headers mà không chuẩn hóa.
- Các fields trong federation có thể được resolve độc lập; AuthZ không được phụ thuộc một root resolver ở subgraph khác đã chạy.
- Cache xuyên subgraph phải gắn scope và policy.

**Gateway có thể chặn thô, nhưng data-owning service vẫn phải thực thi quyền của dữ liệu mình quản lý.**

## 36. Các đường truy cập khác: REST, jobs, DataLoader, exports

Một resolver có thể gọi `invoiceService.getById(id)`. Nếu service này cũng được gọi từ REST, background job, message consumer hoặc admin tool, **chỉ đặt check ở GraphQL resolver** dễ tạo lỗ hổng ở đường khác.

Thiết kế theo hành vi:

```text
GraphQL resolver ─┐
REST controller ──┤
Background worker ┤→ invoiceService.requireAuthorized... → repository
Admin service ────┘
```

Mỗi entrypoint có thể có principal khác: user, service account hoặc scheduled job. Hệ thống cần phân biệt:

- **User principal:** hành động thay người dùng, scope theo membership/quyền.
- **Service principal:** quyền hẹp cho công việc đã được cấp phép.
- **Admin operations:** cơ chế có audit và policy riêng, không coi “internal network” là đủ.
- **Delegation/on-behalf-of:** ai đã yêu cầu và downstream được phép làm gì thay họ.

**Không dùng `system` principal rộng làm mặc định** khi GraphQL context thiếu user. Khi không có principal cho operation yêu cầu quyền, fail closed.

## 37. TypeScript: một authorization policy dễ kiểm thử

Xét một policy tối giản: mọi principal chỉ có thể xem invoice trong tenant mình; finance có thể xem mọi invoice của tenant, còn nhân viên chỉ xem invoice được giao. Chỉ finance được đọc ghi chú nội bộ hoặc approve.

```typescript
type Principal = {
  userId: string;
  tenantId: string;
  roles: readonly string[];
};

type InvoiceRecord = {
  id: string;
  tenantId: string;
  assignedUserId: string | null;
  status: "DRAFT" | "SUBMITTED" | "APPROVED";
};

function canReadInvoice(
  principal: Principal,
  invoice: InvoiceRecord
): boolean {
  if (principal.tenantId !== invoice.tenantId) return false;

  return principal.roles.includes("finance") ||
    invoice.assignedUserId === principal.userId;
}

function canReadInternalNotes(
  principal: Principal,
  invoice: InvoiceRecord
): boolean {
  return principal.tenantId === invoice.tenantId &&
    principal.roles.includes("finance");
}

function canApproveInvoice(
  principal: Principal,
  invoice: InvoiceRecord
): boolean {
  return principal.tenantId === invoice.tenantId &&
    principal.roles.includes("finance") &&
    invoice.status === "SUBMITTED";
}
```

**Đây là chính sách minh họa**, không phải chính sách thực tế phải áp cho mọi hệ thống. Điểm thiết kế:

- Quyết định dựa trên **principal đã xác thực**, không raw GraphQL arguments.
- Có **tenant equality** trước các điều kiện role/assignment.
- Quyền `read`, `read_internal_notes`, `approve` là **các action khác nhau**.
- `approve` còn phụ thuộc trạng thái resource.
- Test được policy riêng mà không khởi động GraphQL server.

Trong nghiệp vụ có sharing hoặc delegated access, phải diễn đạt rõ các ngoại lệ theo policy được duyệt, không thêm `|| isAdmin` rời rạc làm bỏ qua tenant boundary một cách vô tình.

## 38. TypeScript: repository query có scope và resolver dùng policy

Giả sử ứng dụng có repository trả object và service APIs:

```typescript
interface InvoiceRepository {
  findByIdInTenant(
    id: string, tenantId: string
  ): Promise<InvoiceRecord | null>;

  listReadable(
    principal: Principal, first: number, after?: string
  ): Promise<{
    nodes: InvoiceRecord[];
    endCursor: string | null;
    hasNextPage: boolean;
  }>;
}

interface InvoiceService {
  requireVisibleInvoice(
    principal: Principal, id: string
  ): Promise<InvoiceRecord>;

  approveAuthorized(
    principal: Principal, id: string
  ): Promise<InvoiceRecord>;
}
```

Resolver mẫu:

```typescript
const resolvers = {
  Query: {
    invoice: async (
      _: unknown,
      { id }: { id: string },
      ctx: Context
    ) => {
      const principal = requirePrincipal(ctx);
      if (!isValidInvoiceId(id)) return null;

      const invoice = await ctx.invoiceRepository.findByIdInTenant(
        id, principal.tenantId
      );

      if (!invoice || !canReadInvoice(principal, invoice)) return null;
      return invoice;
    },

    invoices: async (
      _: unknown,
      { first = 20, after }: { first?: number; after?: string },
      ctx: Context
    ) => {
      const principal = requirePrincipal(ctx);
      const limit = validatePageSize(first, 20, 50);

      const page = await ctx.invoiceRepository.listReadable(
        principal, limit, after
      );

      return {
        nodes: page.nodes,
        pageInfo: {
          endCursor: page.endCursor,
          hasNextPage: page.hasNextPage
        }
      };
    }
  },

  Invoice: {
    internalNotes: async (
      invoice: InvoiceRecord,
      _: unknown,
      ctx: Context
    ) => {
      const principal = requirePrincipal(ctx);

      if (!canReadInternalNotes(principal, invoice)) return null;

      return ctx.invoiceRepository.loadInternalNotesInTenant(
        invoice.id, principal.tenantId
      );
    }
  }
};
```

`isValidInvoiceId`, `validatePageSize` và `loadInternalNotesInTenant` là các APIs minh họa. Code cần được kết hợp với schema, context factory và library GraphQL hiện tại.

**Bất biến của repository `listReadable`:** Nó phải làm filtering theo tenant và principal/ACL **trước** pagination và tính `hasNextPage`. Nếu repository chỉ lọc tenant nhưng thiếu assignment role policy ở ví dụ, list sẽ rò những invoice của đồng nghiệp cùng tenant.

**Field-level:** Nếu `internalNotes` không được phép, trả `null` vì schema đã khai báo nullable; khi cần báo lỗi chi tiết, cần thiết kế error semantics phù hợp.

## 39. TypeScript: `node(id)` và nested access không bypass service

Một global node loader có thể dispatch theo type sau khi validate định dạng:

```typescript
const nodeHandlers = {
  Invoice: async (principal: Principal, id: string, ctx: Context) => {
    const invoice = await ctx.invoiceRepository.findByIdInTenant(
      id, principal.tenantId
    );
    return invoice && canReadInvoice(principal, invoice) ? invoice : null;
  },

  Customer: async (principal: Principal, id: string, ctx: Context) => {
    return ctx.customerService.findReadableById(principal, id);
  }
};

async function resolveNode(
  globalId: string,
  ctx: Context
) {
  const principal = requirePrincipal(ctx);
  const decoded = parseTrustedGlobalIdFormat(globalId);

  if (!decoded) return null;
  const handler = nodeHandlers[
    decoded.type as keyof typeof nodeHandlers
  ];

  if (!handler) return null;
  return handler(principal, decoded.id, ctx);
}
```

`parseTrustedGlobalIdFormat` phải kiểm tra length, format, type và value; không được map raw type thành table name hoặc dynamic method invocation. `ctx.customerService.findReadableById` là method giả định **có AuthZ**.

Đối với nested field:

```typescript
const customerResolvers = {
  Customer: {
    invoices: (
      customer: CustomerRecord,
      { first = 20 }: { first?: number },
      ctx: Context
    ) => {
      const principal = requirePrincipal(ctx);

      return ctx.invoiceService.listReadableForCustomer({
        principal,
        customerId: customer.id,
        limit: validatePageSize(first, 20, 50)
      });
    }
  }
};
```

Nếu schema khai báo `Customer.invoices: [Invoice!]!`, service trả **danh sách các invoice được phép**, không connection object. Một customer được phép xem không có nghĩa toàn bộ invoices của họ đều được phép xem.

**Kiểm thử cùng fileId/invoiceId qua root, node và nested** mới chứng minh bảo vệ không phụ thuộc entrypoint.

## 40. TypeScript: mutation có conditional update và authorize

Ví dụ service-level implementation minh họa:

```typescript
async function approveInvoiceAuthorized(
  principal: Principal,
  invoiceId: string,
  db: DatabaseClient
): Promise<InvoiceRecord> {
  if (!isValidInvoiceId(invoiceId)) {
    throw new GraphQLError("Invalid input", {
      extensions: { code: "BAD_USER_INPUT" }
    });
  }

  // Toàn bộ transaction và cách lock là trách nhiệm của DB API.
  return db.transaction(async tx => {
    const invoice = await tx.invoice.findByIdForUpdateInTenant(
      invoiceId, principal.tenantId
    );

    if (!invoice || !canApproveInvoice(principal, invoice)) {
      throw new GraphQLError("Action not allowed", {
        extensions: { code: "FORBIDDEN" }
      });
    }

    return tx.invoice.updateApprovedIfSubmitted({
      id: invoice.id,
      tenantId: principal.tenantId,
      expectedVersion: invoice.version,
      approvedBy: principal.userId
    });
  });
}
```

Các methods ở đây là **pseudocode interfaces**: framework/ORM cần triển khai locking, transaction isolation, affected-row count, version conflict và commit semantics đúng cách. `updateApprovedIfSubmitted` không được tự bỏ `status == SUBMITTED`/tenant predicate khi update.

### Không để resolver trực tiếp gọi privileged service thiếu identity

```typescript
Mutation: {
  approveInvoice: async (
    _: unknown,
    args: { id: string },
    ctx: Context
  ) => approveInvoiceAuthorized(
    requirePrincipal(ctx), args.id, ctx.db
  )
}
```

Nếu một background job cần approve, nó phải có **service principal và policy riêng**, không gọi vào method “không cần quyền” rồi giả định internal network là trusted.

## 41. Python Strawberry: context principal và resolver kiểm tra object

Một ví dụ với **Strawberry GraphQL** thể hiện kiểm tra trước khi trả dữ liệu. Repository/service là thành phần giả định của ứng dụng.

```python
from dataclasses import dataclass

import strawberry
from graphql import GraphQLError

@dataclass(frozen=True)
class Principal:
    user_id: str
    tenant_id: str
    roles: frozenset[str]

@dataclass
class GqlContext:
    principal: Principal | None
    invoice_service: object

def require_principal(info) -> Principal:
    principal = info.context.principal
    if principal is None:
        raise GraphQLError(
            "Authentication required",
            extensions={"code": "UNAUTHENTICATED"},
        )
    return principal

@strawberry.type
class Invoice:
    id: strawberry.ID
    number: str
    total_amount: float

    @strawberry.field
    def internal_notes(self, info: strawberry.Info) -> str | None:
        principal = require_principal(info)

        if not info.context.invoice_service.can_read_notes(
            principal, str(self.id)
        ):
            return None

        return info.context.invoice_service.read_notes(
            principal, str(self.id)
        )

@strawberry.type
class Query:
    @strawberry.field
    def invoice(
        self, info: strawberry.Info, id: strawberry.ID
    ) -> Invoice | None:
        principal = require_principal(info)

        # Method giả định phải enforce tenant + assignment.
        record = info.context.invoice_service.find_readable(
            principal, str(id)
        )
        if record is None:
            return None

        return Invoice(
            id=strawberry.ID(record.id),
            number=record.number,
            total_amount=record.total_amount
        )
```

**Lưu ý:** Đây là ví dụ minh họa API của Strawberry, không chứa ASGI/HTTP integration, token verification hoặc DB implementation. Đặc biệt, `read_notes` nên giữ scope và trả null/an toàn khi không còn quyền; không chỉ dựa vào call `can_read_notes` trước đó nếu policy có thể thay đổi.

Các đặc điểm:

- `info.context` được server tạo từ request, không từ GraphQL variables.
- Principal có tenant/roles đã xác minh.
- `find_readable` kiểm tra quyền ở service.
- Field nhạy cảm có resolver tách riêng.
- Nếu field default resolver lấy thẳng model DB, cần thận trọng về thông tin ngoài ý định.

## 42. Java/Spring GraphQL: bảo vệ ở service, không chỉ controller mapping

Ví dụ trong Spring GraphQL:

```java
import org.springframework.graphql.data.method.annotation.Argument;
import org.springframework.graphql.data.method.annotation.QueryMapping;
import org.springframework.stereotype.Controller;
import java.security.Principal;

@Controller
public class InvoiceGraphqlController {
    private final InvoiceService invoiceService;

    public InvoiceGraphqlController(InvoiceService invoiceService) {
        this.invoiceService = invoiceService;
    }

    @QueryMapping
    public InvoiceDto invoice(
        @Argument String id,
        Principal principal
    ) {
        if (principal == null) {
            throw new AccessDeniedException("Authentication required");
        }

        // Service thực thi object-level policy và tenant scope.
        return invoiceService.findReadableInvoice(principal, id);
    }
}
```

`InvoiceService`, `InvoiceDto` và `AccessDeniedException` là types giả định của ứng dụng (cần import/định nghĩa theo project). GraphQL framework map field `invoice` tới method có tên tương ứng.

**Method-level security** như `@PreAuthorize` có thể bổ sung action-level rules nếu Spring Security được cấu hình đúng, nhưng:

- Kiểm tra role không tự thay object-level checks.
- Proxy/method security không phải luôn áp khi self-invocation hoặc gọi code ngoài proxy.
- Field-level resolver như `@SchemaMapping(typeName="Invoice", field="internalNotes")` vẫn cần policy.
- Cần test security ở đúng GraphQL execution path và service API.
- Downstream data access cần hạn chế tenant, không để resolver lộ entity DB raw.

### Dùng DataFetcher hoặc @SchemaMapping

Với nested relationship, method cần nhận nguồn `InvoiceDto`/`CustomerDto` và principal từ context, rồi gọi service có quyền. **Không tin parent object tự chứng minh caller có quyền đọc mọi quan hệ của nó.**

## 43. Go gqlgen: context principal và scoped service

Trong một ứng dụng sử dụng `gqlgen`, resolver có thể lấy `principal` từ Go `context.Context` (được authentication middleware đưa vào) và gọi service kiểm quyền.

```go
package graph

import (
    "context"
    "errors"
)

type Principal struct {
    UserID   string
    TenantID string
    Roles    []string
}

// Các hàm và types dưới đây là interfaces minh họa,
// không phải API có sẵn của gqlgen.
func (r *queryResolver) Invoice(
    ctx context.Context, id string,
) (*model.Invoice, error) {
    principal, ok := auth.PrincipalFromContext(ctx)
    if !ok {
        return nil, errors.New("authentication required")
    }

    invoice, err := r.invoiceService.FindReadable(
        ctx, principal, id,
    )
    if err != nil {
        return nil, sanitizeGraphQLError(err)
    }
    return invoice, nil
}
```

Đoạn này là **pseudocode định hướng gqlgen**; `queryResolver`, `model.Invoice`, `auth.PrincipalFromContext` và `sanitizeGraphQLError` phải do project/generator cung cấp. Cần dùng đúng resolver signature và error extensions của version đang chạy.

**Cần chú ý:** Go `context.Context` truyền request-scoped principal và cancellation; nó không chứng minh principal hợp lệ nếu middleware bỏ qua token validation. Không để user đưa raw `tenantId` vào context rồi tin đó là scope.

Dùng repository APIs typed với tenant filter/ACL, không tạo SQL string từ `id`, `sortBy` hoặc các GraphQL inputs.

## 44. ASP.NET Core/Hot Chocolate: attribute auth là một lớp, không phải mọi lớp

Một server .NET/Hot Chocolate có thể dùng attribute hoặc authorization middleware để yêu cầu login/role đối với field. Cách này hữu ích để chặn **operation-level** access, nhưng tài nguyên có scope vẫn cần service policy.

Pseudocode C#:

```csharp
public sealed class Query
{
    // Attribute yêu cầu authentication/role có thể được áp
    // tại schema/config; service vẫn phải kiểm tra object.
    public async Task<InvoiceDto?> GetInvoice(
        string id,
        ClaimsPrincipal user,
        IInvoiceService invoices,
        CancellationToken cancellationToken)
    {
        if (user.Identity?.IsAuthenticated != true)
            throw new UnauthorizedAccessException();

        return await invoices.FindReadableAsync(
            user, id, cancellationToken);
    }
}
```

`InvoiceDto` và `IInvoiceService` là types ứng dụng. Inject `ClaimsPrincipal` vào resolver phụ thuộc cơ chế parameter binding của framework/version; production có thể dùng `[GlobalState]`/`[Service]`/context/`IHttpContextAccessor` theo setup được hỗ trợ. **Không copy ví dụ như một method đã đầy đủ DI/schema registration**.

Điều cốt lõi:

- Attribute `[Authorize]` có thể chặn caller chưa login.
- Role-based policy có thể kiểm soát function.
- **Object-level checks** vẫn cần `FindReadableAsync`.
- Field nhạy cảm như `Invoice.internalNotes` cần resolver/field middleware riêng.
- Không trả full EF entity với sensitive properties mà schema lộ mặc định.
- Test GraphQL result `data`/`errors` và multi-tenant queries.

## 45. Ma trận quyền kiểm thử: user, tenant, action, đường query

Dựng fixtures tối thiểu:

- **User A1:** tenant A, role staff, được giao invoice A-1.
- **User A2:** tenant A, role staff, không được giao invoice A-1.
- **User AF:** tenant A, role finance, có quyền xem/approve invoice A.
- **User B1:** tenant B, role finance, không có quyền với invoice A.
- **Anonymous:** không có principal.
- **Service account:** có quyền scoped riêng theo job, không mặc định toàn hệ thống.

| Caller | Tài nguyên | Truy cập | Kỳ vọng |
| --- | --- | --- | --- |
| A1 | A-1 | `Query.invoice` | Xem fields thông thường |
| A2 | A-1 | `Query.invoice` | Không thấy A-1 |
| B1 | A-1 | `Query.invoice` | Không thấy A-1 |
| Anonymous | A-1 | `Query.invoice` | Không truy cập |
| A1 | A-1 | `Invoice.internalNotes` | Null/deny |
| AF | A-1 | `Invoice.internalNotes` | Theo policy finance |
| B1 | A-1 | `Query.node` | Không thấy A-1 |
| A2 | A-1 | Nested `Customer.invoices` | Không thấy A-1 |
| AF | A-1 ở trạng thái SUBMITTED | `approveInvoice` | Cho phép |
| A1 | A-1 | `approveInvoice` | Từ chối |
| B1 | A-1 | `approveInvoice` | Từ chối |
| AF | B-1 | `approveInvoice` | Từ chối |
| AF | A-1 đã APPROVED | `approveInvoice` | Từ chối/idempotency theo policy |
| A1 | Tập invoices | List/pagination | Chỉ records được giao |
| B1 | Tập invoices | Count/aggregate | Không đếm tenant A |

**Quan trọng:** Chạy ma trận trên **các đường truy vấn khác nhau**: `invoice`, `node`, `customer.invoices`, `search`, mutation, subscription và DataLoader batch.

## 46. Jest/Vitest: unit tests cho policy decisions

Các hàm policy ở mục 37 có thể được test độc lập:

```typescript
import { describe, it, expect } from "vitest";

const a1 = {
  userId: "u-a1", tenantId: "tenant-a", roles: ["staff"]
};
const financeA = {
  userId: "u-af", tenantId: "tenant-a", roles: ["finance"]
};
const financeB = {
  userId: "u-bf", tenantId: "tenant-b", roles: ["finance"]
};
const invoiceA = {
  id: "i-a1",
  tenantId: "tenant-a",
  assignedUserId: "u-a1",
  status: "SUBMITTED"
};

describe("invoice policy", () => {
  it("chỉ đọc invoice được giao trong tenant", () => {
    expect(canReadInvoice(a1, invoiceA)).toBe(true);
    expect(canReadInvoice(
      { ...a1, userId: "u-a2" }, invoiceA
    )).toBe(false);
  });

  it("finance khác tenant không đọc được", () => {
    expect(canReadInvoice(financeB, invoiceA)).toBe(false);
    expect(canReadInternalNotes(financeB, invoiceA)).toBe(false);
  });

  it("chỉ finance cùng tenant approve được SUBMITTED", () => {
    expect(canApproveInvoice(financeA, invoiceA)).toBe(true);
    expect(canApproveInvoice(a1, invoiceA)).toBe(false);
    expect(canApproveInvoice(financeB, invoiceA)).toBe(false);
    expect(canApproveInvoice(
      financeA, { ...invoiceA, status: "APPROVED" }
    )).toBe(false);
  });
});
```

**Lưu ý TypeScript:** Trong project bật strict literal unions, cần gán các fixtures theo `Principal`/`InvoiceRecord` hoặc dùng `satisfies` để status/roles được suy đúng kiểu. Code trên minh họa test logic; có thể điều chỉnh typing/import theo dự án.

Unit tests chỉ cho biết **policy function đúng**. Một resolver quên gọi policy vẫn có thể rò dữ liệu; cần integration test GraphQL execution thật.

## 47. Integration test GraphQL: kiểm tra `data`, `errors` và nested paths

Một môi trường test có thể dùng GraphQL `execute/graphql` với schema, resolvers, context thực hoặc server HTTP của framework:

```typescript
import { graphql } from "graphql";
import { describe, it, expect } from "vitest";

// schema và contextFor là fixtures của dự án.
// contextFor("user-b") tạo principal đã xác thực của tenant B.

describe("GraphQL authorization", () => {
  it("từ chối invoice khác tenant", async () => {
    const result = await graphql({
      schema,
      source: [
        "query($id: ID!) {",
        "  invoice(id: $id) { id number totalAmount }",
        "}"
      ].join("\n"),
      variableValues: { id: "i-tenant-a" },
      contextValue: contextFor("user-b")
    });

    expect(result.data?.invoice).toBeNull();
    // Tùy contract, có thể có FORBIDDEN error hoặc không.
    // Không chỉ assert HTTP status 200/403.
  });

  it("không lộ ghi chú qua fragment", async () => {
    const result = await graphql({
      schema,
      source: [
        "query($id: ID!) {",
        "  invoice(id: $id) {",
        "    id",
        "    ...SensitiveFields",
        "  }",
        "}",
        "fragment SensitiveFields on Invoice { internalNotes }"
      ].join("\n"),
      variableValues: { id: "i-assigned-to-a1" },
      contextValue: contextFor("user-a1")
    });

    expect(result.data?.invoice?.internalNotes).toBeNull();
  });

  it("aliases không bỏ qua object authorization", async () => {
    const result = await graphql({
      schema,
      source: [
        "{",
        '  allowed: invoice(id: "i-assigned-to-a1") { id }',
        '  denied: invoice(id: "i-tenant-b") { id }',
        "}"
      ].join("\n"),
      contextValue: contextFor("user-a1")
    });

    expect(result.data?.allowed?.id).toBe("i-assigned-to-a1");
    expect(result.data?.denied).toBeNull();
  });
});
```

Đây là **test blueprint**: cần fixture schema/DB/context, và test data phải tương ứng với chính sách. Nếu schema dùng non-null và field deny tạo error propagation, assertions phải điều chỉnh theo contract. **Chỉ cần một đường trả ID ngoài quyền là test thất bại**, dù các đường khác đã bảo vệ.

## 48. Kiểm thử DataLoader, pagination và cache isolation

Một unit test một resolver riêng lẻ không thể chứng minh cache và list queries đúng scope.

### DataLoader theo request

Test với hai principals:

1. Finance A trong tenant A gọi loader đọc invoice A-1.
2. Finance B trong tenant B gọi loader với cùng ID A-1.
3. Kết quả B phải là null/deny, dù A đã cache trước.
4. Lặp lại khi requests song song và batch loader nhận nhiều IDs.
5. Test shared cache (Redis/memory) nếu application sử dụng.

```typescript
it("loaders do not leak across tenants", async () => {
  const ctxA = contextFor("finance-a");
  const ctxB = contextFor("finance-b");

  expect((await ctxA.loaders.invoiceById.load("i-a1"))?.id)
    .toBe("i-a1");

  expect(await ctxB.loaders.invoiceById.load("i-a1"))
    .toBeNull();
});
```

**Không tạo shared singleton loader** trong production khi dữ liệu/permission phụ thuộc principal. Đồng thời phải tránh dùng DataLoader cache lâu hơn thời hạn của request/session và clear cache sau mutation phù hợp.

### Pagination và aggregates

Với records của tenant A/B được trộn trong thứ tự thời gian:

- Page 1, 2, 3 chỉ chứa records user được phép.
- `totalCount`/`hasNextPage` phản ánh authorized dataset.
- Cursor của tenant B không được dùng để đọc hoặc suy thông tin tenant A.
- `first` âm, 0, quá lớn hoặc sai kiểu bị xử lý theo contract.
- Filter và sort không ghi đè tenant/ACL predicates.
- Không dùng `filter` sau `LIMIT` để giả lập phân quyền.

## 49. Mutation bị từ chối không được gây side effect

Một lỗi nguy hiểm là thực thi write rồi mới check quyền:

```typescript
// KHÔNG AN TOÀN: check xảy ra sau thay đổi state.
const updated = await ctx.invoiceService.approve(args.id);
if (!ctx.policy.canApproveInvoice(principal, updated)) {
  throw new GraphQLError("Forbidden");
}
```

Dù GraphQL trả lỗi, DB có thể đã thay đổi; email/webhook đã phát hoặc outbox đã chứa event.

Test đúng phải nhìn **state và side effects**:

```typescript
it("denied approve leaves state and outbox unchanged", async () => {
  const before = await testDb.invoice.findById("i-a1");
  const oldCount = await testOutbox.count();

  const result = await executeGraphqlAs("staff-a1", {
    query: [
      "mutation($id: ID!) {",
      "  approveInvoice(id: $id) { id status }",
      "}"
    ].join("\n"),
    variables: { id: "i-a1" }
  });

  expect(result.errors?.length).toBeGreaterThan(0);

  const after = await testDb.invoice.findById("i-a1");
  expect(after.status).toBe(before.status);
  expect(after.version).toBe(before.version);
  expect(await testOutbox.count()).toBe(oldCount);
});
```

`executeGraphqlAs`, `testDb`, `testOutbox` là fixtures minh họa, cần kết nối với implementation thật. Nếu API dùng domain result thay vì GraphQL error, kiểm tra contract tương ứng. **Không tạo side effect trái phép** mới là bất biến quan trọng.

Thêm race tests khi role/membership, status hoặc owner thay đổi đồng thời với mutation. Check phải được đảm bảo đủ gần commit bằng transaction/conditional update.

## 50. Subscription và federation: kiểm thử quyền khi ngữ cảnh thay đổi

Đối với subscription `invoiceUpdated(invoiceId)`:

1. User A subscribe invoice A-1 khi có quyền.
2. User B thử subscribe cùng invoice → bị từ chối.
3. Role/membership của user A bị revoke.
4. Một update event mới được phát.
5. User A không tiếp tục nhận dữ liệu nhạy cảm theo chính sách revalidation.
6. Khi disconnect, hệ thống cleanup subscription, context và loader.

Quy tắc revoke có thể dựa vào TTL/re-auth hoặc check từng event. **Phải đặc tả và kiểm thử thời hạn quyền**, không mặc định WebSocket đã authenticate sẽ có quyền vô thời hạn.

Với federation, test trực tiếp các subgraphs:

- Không có service identity hợp lệ thì subgraph không được trả dữ liệu riêng.
- Header `X-Tenant-Id` giả mạo từ client không thay scope.
- `__resolveReference` trên ID khác tenant trả null/deny.
- Nested field thuộc subgraph khác vẫn áp quyền riêng.
- Cache của các tenants không chia sẻ privileged projection.
- Khi AuthZ dependency unavailable, fail closed.

Gateway authorization và schema composition **không thay** bảo vệ ở data-owning services.

## 51. Property-based tests: đổi cú pháp query không được mở rộng quyền

Một bất biến có thể kiểm chứng:

> Với cùng principal, resource và action, đổi alias/fragment/operation name hoặc đường truy cập tương đương không được biến kết quả **deny** thành **allow**.

Các phép biến đổi hữu ích:

- Đổi alias và thứ tự fields.
- Di chuyển selection vào named/inline fragment.
- Dùng global `node(id)` thay root `invoice(id)`.
- Tới cùng object qua `Customer.invoices`/search relation.
- Thêm một field public vào query.
- Gộp nhiều calls trong một operation.

Không so JSON byte-for-byte, vì aliases đổi key. Hãy chuẩn hóa kết quả thành **tập object IDs, trường nhạy cảm và side effects**. Đặt caps cho aliases/depth/examples để test không tự trở thành DoS.

## 52. Structured audit và giám sát GraphQL AuthZ

Một denied event có thể chứa:

```json
{
  "event_type": "graphql.authorization_denied",
  "operation": "Query.invoice",
  "reason_code": "RESOURCE_NOT_ACCESSIBLE",
  "request_id": "req-481",
  "principal_id": "u-7",
  "tenant_id": "tenant-42",
  "object_type": "Invoice",
  "outcome": "denied"
}
```

Nguyên tắc:

- `principal_id` và `tenant_id` từ auth context.
- `operation`/`object_type` từ schema field do server xác định.
- Không log raw JWT, cookie, GraphQL variables có PII hoặc full query document khi không cần.
- Có metrics query depth, complexity, aliases, timeouts và denied frequency.
- Không để raw input tự chọn severity/event type.
- Bảo vệ log viewer/collector khỏi log injection và áp retention/RBAC.
- Khi policy service unavailable, ghi failure metric nhưng **không fail-open**.

**Structured logs hỗ trợ điều tra**, không thay authorization enforcement. Đừng biến một denied attempt thành việc xuất thông tin nhạy cảm ra log.

## 53. Case study: GraphQL quản lý hóa đơn đa tenant

Một SaaS có staff và finance users trong nhiều doanh nghiệp.

### Thiết kế ban đầu có lỗ hổng

- HTTP middleware chỉ kiểm JWT.
- `Query.invoice` tìm theo ID, không scope.
- `node(id)` decode global ID và query DB không auth.
- `Customer.invoices` trả mọi hóa đơn của khách.
- `Invoice.internalNotes` dùng default property resolver.
- `Query.invoices` filter tenant sau pagination.
- Một DataLoader singleton cache bằng invoice ID.
- `approveInvoice` check role nhưng không check tenant/state.
- Subgraph nhận raw `X-Tenant-Id` như trusted context.
- Tests chỉ có user finance đọc invoice hợp lệ.

### Thiết kế sửa

1. Context/principal từ identity đã xác thực và active tenant được phép.
2. Policy cho `invoice:read`, `invoice:read_notes`, `invoice:approve`.
3. Scoped repository áp tenant/ACL trước sorting, pagination và count.
4. Root, node, nested, search và DataLoader dùng cùng policy.
5. Field nhạy cảm có explicit resolver hoặc DTO projection.
6. Mutation check resource/action/state trong transaction, conditional update.
7. DataLoader tạo theo request; cache invalidation khi thay đổi state.
8. Subscriptions revalidate/revoke theo policy.
9. Federation subgraphs xác thực provenance và enforce quyền.
10. Query complexity, page sizes, aliases, rate limits cùng SQL parameterization.
11. Tests phủ denied mutation side effects, cross-tenant và multi-path.

```mermaid
flowchart TD
    A[GraphQL document + variables] --> B[Parse + schema + cost limits]
    B --> C[Authenticate principal / tenant]
    C --> D[Resolvers]
    D --> E[Policy: action + object + field]
    E --> F[Scoped service / repository]
    F --> G[DB / cache / subgraphs]
    G --> H[Field-level authorization]
    H --> I[Response]
    E --> J[Safe denial + structured audit]
```

**Kết quả:** Mọi đường truy cập đến một invoice đều áp quyền tương đương, dù dữ liệu được chọn từ root, global node, nested field, fragment, alias, cache hay federation.

## 54. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “JWT hợp lệ nên gọi resolver nào cũng được.” | AuthN không thay AuthZ theo action/object/field. |
| “Đã có role admin thì được đọc mọi tenant.” | Cross-tenant admin scope cần chính sách rõ, không tự mặc định. |
| “Schema validate là đủ để input an toàn.” | Còn SQL/NoSQL injection, quyền và quota. |
| “ID dùng UUID/Base64 thì không thể IDOR.” | ID chỉ định danh; quyền độc lập. |
| “Chặn field trong frontend là bảo mật.” | Client có thể gửi GraphQL selection khác. |
| “Có quyền xem Customer thì xem mọi Invoice.” | Relation/child objects có policy riêng. |
| “Ẩn introspection là AuthZ.” | Schema hiding không bảo vệ dữ liệu. |
| “Directive @auth khai báo là tự chạy.” | Cần implementation/enforcement/test. |
| “Persisted query là đã được authorize.” | Variables vẫn chọn object ngoài quyền. |
| “Lọc row sau LIMIT vẫn an toàn.” | Counts, pagination/cursor có thể rò thông tin. |
| “DataLoader chỉ ảnh hưởng hiệu năng.” | Shared cache sai scope có thể rò cross-tenant. |
| “GraphQL variables cũng parameterize SQL.” | Cần bind ở SQL/NoSQL sink. |
| “HTTP 200 nghĩa query không có lỗi quyền.” | GraphQL result có thể có `errors`. |
| “Mutation trả FORBIDDEN thì DB không đổi.” | Cần test state/outbox/side effects. |
| “Subscription login một lần là đủ mãi mãi.” | Quyền có thể bị revoke khi socket còn sống. |
| “Gateway check đủ, subgraph không cần.” | Data owner vẫn phải enforce resource rights. |
| “Depth limits sửa được IDOR.” | Availability controls và AuthZ độc lập. |
| “Một happy-path test chứng minh an toàn.” | Cần phủ denied users, tenants và mọi đường truy cập. |

## 55. Checklist review Resolver authorization

- [ ] Đã inventory mọi Query, Mutation, Subscription, object field resolver, default resolver và global/reference lookup?
- [ ] Context được server tạo từ authentication đã xác minh, không từ user/tenant/role variables?
- [ ] Tenant selection được xác nhận membership; không tin tenant ID tự khai?
- [ ] Có policy theo action + object + field + relation, không chỉ role?
- [ ] Fail closed nếu principal/policy service thiếu hoặc không xác định?
- [ ] `invoice(id)`, `node(id)` và nested relations đều enforce cùng quyền?
- [ ] Fields nhạy cảm có resolver/DTO projection, không phụ thuộc frontend hiding?
- [ ] List scope trước pagination, sorting, count và cursor?
- [ ] Aggregates, counts, search và edges không lộ existence ngoài quyền?
- [ ] Mutations không mass assign; action/resource/state được check trong transaction?
- [ ] Denied mutations không ghi DB, outbox hoặc trigger external side effects?
- [ ] Có optimistic/conditional update hoặc cơ chế kiểm soát TOCTOU?
- [ ] GraphQL variables được bind tiếp ở SQL/NoSQL; sort/filter mapping allowlist?
- [ ] DataLoader per-request hoặc cache key/authorization scope rõ ràng?
- [ ] Shared cache không rò privileged projections giữa principals/tenants?
- [ ] Có kiểm tra quyền khi dùng aliases, fragments, interfaces/unions và nhiều root fields?
- [ ] Directives/middleware có implementation được kiểm thử trên mọi field cần thiết?
- [ ] Introspection và persisted queries không bị coi là AuthZ boundary?
- [ ] Depth/complexity/aliases/first/page size/rate/concurrency có quota?
- [ ] Subscription filters được authorize và quyền được revalidate/revoke theo policy?
- [ ] Subgraphs xác thực service identity, `__resolveReference` có object-level checks?
- [ ] Services dùng chung bởi REST/jobs có quyền riêng, không tin mọi caller là GraphQL?
- [ ] Error response không lộ DB stack, secrets, tenant/object metadata trái phép?
- [ ] Tests kiểm tra `data`/`errors`, không chỉ HTTP status?
- [ ] Có ma trận principal × tenant × resource × action cho allow và deny?
- [ ] Có tests cùng object qua root, node, nested, search, fragment và alias?
- [ ] Có test pagination/cursor/count với datasets nhiều tenant?
- [ ] Có test DataLoader/cache cross-user và khi mutation xảy ra?
- [ ] Có test denied mutation không side effects và quyền revoke/concurrency?
- [ ] Có test subscriptions, federation và spoofed internal identity headers?
- [ ] Structured audit dùng trusted fields, không log JWT hoặc variables nhạy cảm?
- [ ] Có regression khi thêm field/resolver, thay policy, ORM, framework hoặc federation config?

## 56. Ghi nhớ

**Resolver authorization** bảo đảm một GraphQL operation chỉ có thể đọc hoặc thay đổi **những đối tượng, fields và quan hệ được cấp quyền**, dù client dùng root query, global node lookup, nested resolver, alias, fragment, mutation, subscription hay federated subgraph.

Cách tiếp cận đáng tin:

1. **Xác thực principal và tenant** trong context do server kiểm soát.
2. **Policy theo action + resource + field**, không chỉ login/role.
3. **Scoped service/repository** giữ quyền xuyên qua root, nested, lists và DataLoader.
4. **Field-level protection** cho dữ liệu nhạy cảm, không tin default resolver hoặc frontend.
5. **Mutation authorization** gắn với transaction/state, tránh side effects khi deny.
6. **Subscriptions/cache/federation** có scope, authentication provenance và vòng đời quyền.
7. **Injection prevention ở từng sink:** GraphQL variables không thay SQL parameter binding, NoSQL operator control hoặc input validation.
8. **Kiểm thử đa đường:** multi-user/multi-tenant, root/node/nested/fragment/alias, paging/count, denied mutations và subscriptions.
9. **Giới hạn chi phí và audit:** depth/aliases/rate/complexity và structured logging không rò dữ liệu.

**Bất biến quan trọng:** **Client được chọn fields và gửi values theo schema GraphQL, nhưng không được tự cấp quyền đọc/ghi tài nguyên, quyết định tenant scope, truy cập field nhạy cảm hoặc sử dụng quyền của các dịch vụ phía sau. Mọi đường resolver tới cùng một tài nguyên phải áp cùng chính sách.**







