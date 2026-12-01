# Introspection policy

## Mục tiêu học tập

Sau khi học bài này, bạn có thể:

- Giải thích **GraphQL introspection** là khả năng truy vấn metadata về schema đang hoạt động: các type, fields, arguments, enums, interfaces, directives và những quan hệ kiểu.
- Phân biệt các meta-fields `__schema`, `__type`, `__typename`; hiểu điều gì thực sự bị chặn khi một server “tắt introspection”.
- Xác định **introspection policy** theo môi trường, danh tính caller, vai trò, phạm vi mạng và nhu cầu sử dụng công cụ; không biến cờ môi trường thành cơ chế bảo mật duy nhất.
- Giải thích vì sao **ẩn introspection không tương đương authorization** và không sửa những field/resolver đã lộ hoặc SQL/NoSQL injection ở backend.
- Cấu hình hoặc thiết kế enforcement bằng **GraphQL validation rule**, endpoint/gateway policy và operation registry; hiểu giới hạn của filter dựa vào raw query text.
- Phân tích tác động với IDE, code generation, schema registry, CI, persisted queries, federation/subgraphs, public developer API và GraphQL clients.
- Viết kiểm thử cho `__schema`, `__type`, aliases, fragments, directives, multiple operations, `__typename`, quyền giữa các principal và lỗi lộ metadata.
- Đánh giá trade-off giữa **khả năng khám phá**, **bảo mật**, **khả năng vận hành**, **compatibility** và **developer experience**; xây ma trận chính sách rõ ràng.

Bài thuộc chương **GraphQL** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module tìm hiểu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi; phạm vi rộng gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng kỹ thuật tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Với bài này, GraphQL introspection là **cơ chế khám phá metadata**, còn trust boundary bảo mật nằm tại **query document → GraphQL parser/validator → schema/resolvers → backend**. SPECIAL_NOTE được giao rỗng nên không có ràng buộc nội dung bổ sung.

## 1. Introspection trong GraphQL là gì?

GraphQL thường cho phép client hỏi server về schema mà server đang chạy. Ví dụ một client có thể yêu cầu:

~~~graphql
query InspectRoot {
  __schema {
    queryType {
      name
    }
  }
}
~~~

Với schema có root `Query`, response minh họa:

~~~json
{
  "data": {
    "__schema": {
      "queryType": {
        "name": "Query"
      }
    }
  }
}
~~~

Đây không phải một truy vấn đọc dữ liệu khách hàng. Nó là truy vấn **metadata** về kiểu gốc của GraphQL schema.

Lợi ích của introspection gồm:

- GraphQL IDE có thể hiện gợi ý fields/arguments và kiểm tra kiểu.
- GraphQL clients có thể tạo type definitions và typed operations.
- Các công cụ schema diff/validation có thể phát hiện breaking changes.
- Developer có thể tự khám phá public API mà không cần tài liệu ngoài.
- Monitoring hoặc tooling tích hợp có thể kiểm API contract.

Tuy nhiên, cùng metadata đó cũng có thể cho người không mong muốn biết **tên types, fields và mô hình dữ liệu**. Vì vậy tổ chức cần quyết định **ai có quyền khám phá phần metadata nào, ở đâu, bằng cơ chế nào**.

## 2. Ba tên bắt đầu bằng hai dấu gạch dưới không giống nhau

Trong GraphQL cần phân biệt:

| Meta-field | Ý nghĩa chính | Phạm vi |
| --- | --- | --- |
| `__schema` | Truy vấn thông tin tổng quan schema, type catalog, directives | Metadata schema |
| `__type(name: "...")` | Truy vấn metadata của type theo tên | Metadata type |
| `__typename` | Trả tên runtime GraphQL object type trong selection | Meta-field phục vụ client/cache/fragments |

Ví dụ `__type`:

~~~graphql
query InspectProductType {
  __type(name: "Product") {
    name
    kind
    fields {
      name
    }
  }
}
~~~

Ví dụ `__typename`:

~~~graphql
query ProductView($id: ID!) {
  product(id: $id) {
    __typename
    id
    title
  }
}
~~~

`__typename` rất quan trọng cho **polymorphic results, union/interface fragments và normalized client caching**. Nhiều quy tắc “tắt schema introspection” chặn `__schema`/`__type` nhưng vẫn cho phép `__typename`; hành vi cụ thể phụ thuộc thư viện và cách cấu hình. **Không suy rằng vô hiệu hóa introspection sẽ tự ẩn mọi tên kiểu**.

## 3. Introspection trả gì và không trả gì?

Một introspection response có thể mô tả:

- Các object/input/interface/union/enum/scalar types.
- Tên các fields và arguments.
- Kiểu input/output, nullability, list wrappers.
- Enum values và descriptions.
- Directives, deprecations và một số metadata được schema công bố.
- Những root types như Query, Mutation, Subscription.

Nhưng introspection thông thường **không trực tiếp trả** dữ liệu dòng trong database, session tokens hoặc nội dung object của người dùng.

Phân biệt:

~~~text
Schema metadata:
  type Customer {
    id: ID!
    email: String!
  }

Business data:
  Customer(id="c_1", email="person@example.test")
~~~

Vấn đề metadata exposure là **information disclosure ở mức thiết kế API**; việc một type `Customer.email` tồn tại **không tự cho phép** client đọc email của người khác. Nếu resolver trả email trái quyền, đó là **authorization failure** bất kể introspection đang bật hay tắt.

## 4. Vì sao cần một introspection policy?

Các tổ chức có những ngữ cảnh rất khác nhau:

1. **Public developer API**: schema công khai là một phần của sản phẩm; introspection có thể là tính năng được chủ động hỗ trợ.
2. **Internal API**: schema chứa cả những chức năng chỉ dùng trong tổ chức; có thể giới hạn introspection cho developer/service identity.
3. **Customer-facing private API**: người dùng chỉ cần các operations ứng dụng cung cấp; có thể tắt hoặc hạn chế schema enumeration công khai.
4. **Staging/QA**: công cụ kiểm schema, IDE và test cần introspection, nhưng môi trường thường chứa dữ liệu kiểm thử/đường đi nội bộ.
5. **CI/CD hoặc schema registry**: cần schema contract nhưng có thể lấy từ build artifact, **không cần production anonymous introspection**.
6. **GraphQL gateway/federation**: public schema, subgraph schema và metadata composition có các đường tiếp cận riêng.

**Không có một quy tắc “luôn tắt introspection” phù hợp cho mọi API.** Chính sách cần xuất phát từ threat model, mức độ công khai của contract, độ tin cậy của caller và nhu cầu tooling.

## 5. Lưu đồ ra quyết định

~~~mermaid
flowchart TD
  A["Xác định endpoint GraphQL và đối tượng dùng"] --> B{"Schema contract có được chủ động public?"}
  B -->|"Có"| C["Cân nhắc mở introspection công khai"]
  B -->|"Không"| D{"Có nhu cầu IDE/codegen/runtime discovery?"}
  D -->|"Không"| E["Từ chối public introspection"]
  D -->|"Có"| F["Cấp quyền cho trusted principals hoặc tooling channel"]
  C --> G["Authorization + cost limits + safe errors"]
  E --> G
  F --> G
  G --> H["Kiểm gateway/subgraph, cache, tests và logging"]
~~~

Cách thực hiện cụ thể phải trả lời:

- Ai được gọi `__schema`/`__type`?
- Một caller đã xác thực nhưng không có quyền đặc biệt có được introspection không?
- Chính sách có phụ thuộc vào endpoint hoặc API product/tier không?
- Schema có được export riêng cho CI/client code generation không?
- Có cần bảo vệ cả gateway và subgraph endpoints không?
- Nếu tắt introspection, IDE/SDK/build sẽ lấy schema như thế nào?
- Ai chịu trách nhiệm review khi schema thay đổi?

## 6. Bảng chính sách mẫu theo đối tượng

| Bối cảnh | Chính sách tham khảo | Kiểm soát quan trọng |
| --- | --- | --- |
| Public documented API | Có thể bật | Chỉ public fields, resolver auth, query cost |
| Public app backend | Cân nhắc hạn chế | Không xem ẩn schema là access control |
| Admin/internal API | Chỉ principal có quyền công cụ | Strong auth và principal scope |
| Staging/test | Có thể bật cho nhóm phát triển | Không dùng staging như production data leak |
| CI schema tooling | Schema từ build artifact/registry | Artifact access control và version |
| Federation subgraph | Service-to-service access | Auth giữa services và network isolation |
| Production anonymous | Quyết định theo sản phẩm | Rate limits, errors, log privacy |
| Security testing được cấp phép | Có thể dùng môi trường/test principal riêng | Tài liệu hóa và auditing |

Đây là **ma trận gợi ý**, không thay policy của tổ chức. Một sản phẩm công khai có thể giữ introspection mở vì đó là yêu cầu chính đáng; một backend riêng có thể chọn chặn cho anonymous và cho nhóm tooling truy cập theo kênh riêng.

## 7. Introspection khác authorization như thế nào?

Giả sử schema chứa:

~~~graphql
type Query {
  product(id: ID!): Product
}

type Product {
  id: ID!
  title: String!
  internalCost: Int
}
~~~

Nếu server tắt introspection, client không hỏi được danh sách fields bằng `__type`. Nhưng nếu `internalCost` vẫn tồn tại trên public schema và resolver không kiểm quyền, request sau vẫn có thể hoạt động:

~~~graphql
query {
  product(id: "p_123") {
    internalCost
  }
}
~~~

Ẩn metadata không loại field khỏi schema, không chặn resolver và **không thay field/resource authorization**.

Đúng hướng:

1. **Không đưa field internal** vào public schema nếu không cần.
2. Nếu field được expose có chủ đích cho nhiều role, kiểm quyền tại resolver/data service.
3. Kiểm principal, tenant, resource và action ở backend.
4. Áp authorization cho nested fields, aliases, fragments và entry points khác.
5. Dùng introspection policy như một lớp kiểm soát **khả năng khám phá**, không như lớp kiểm quyền chính.

## 8. Introspection và injection là hai nhóm rủi ro khác nhau

GraphQL introspection **không tự thực thi** SQL, OS command hoặc JavaScript của server. Nó cho client đọc một phần metadata GraphQL schema. Các lỗi injection xảy ra nếu resolver hoặc downstream code biến untrusted arguments thành cú pháp backend.

Ví dụ **không nên**:

~~~js
// Sai: GraphQL argument được nối vào SQL source.
const sql =
  "SELECT * FROM products WHERE id = '" + args.id + "'";
~~~

Hướng phù hợp:

~~~js
const result = await db.query(
  "SELECT id, title FROM products WHERE tenant_id = $1 AND id = $2",
  [ctx.tenantId, args.id]
);
~~~

Dù introspection bị chặn, input của query `product(id: ...)` vẫn phải được validate và parameterize ở backend. Ngược lại, một public API bật introspection có thể hoàn toàn hợp lý nếu schema, authorization, input handling và resource controls được thiết kế đúng.

**Đừng dùng tắt introspection để che dấu việc thiếu prepared statements, NoSQL operator allowlists hoặc field-level authorization.**

## 9. Introspection có làm lộ tên field nhạy cảm không?

Có thể. Nếu một field nhạy cảm đã nằm trong schema được introspection, metadata có thể cho biết:

~~~graphql
type User {
  id: ID!
  email: String!
  recoveryContact: String
  internalFlag: Boolean
}
~~~

Tuy nhiên cần phân biệt:

- **Metadata discovery:** người ngoài biết API có field `internalFlag`.
- **Data exposure:** resolver thực sự trả giá trị `internalFlag` trái quyền.
- **Authorization:** kiểm caller có quyền đọc trường này trên user record cụ thể không.
- **Schema design:** có nên đưa field đó vào public schema ngay từ đầu không.

Tắt introspection có thể **giảm một con đường khám phá thuận tiện**, nhưng client vẫn có thể đọc tài liệu công khai, ứng dụng client code, error messages hoặc tên field từ các nguồn khác. Không nên biến “đoán tên khó” thành security boundary.

## 10. Không che schema bằng cách chỉ giấu GraphiQL/Playground

GraphiQL và các IDE khác là **giao diện sử dụng GraphQL API**. Ẩn `/graphiql` hoặc tắt một trang explorer không có nghĩa backend đã ngừng hỗ trợ các introspection queries.

Ví dụ:

~~~text
GET /graphiql → 404
POST /graphql → vẫn chấp nhận __schema
~~~

Nếu chính sách là từ chối introspection đối với caller public, cần **enforce ở tầng server request/GraphQL validation**, không chỉ gỡ giao diện IDE.

Ngược lại, nếu cho dev dùng IDE nhưng chặn introspection trên endpoint chính, phải cấp **nguồn schema khác** (registry, local introspection được xác thực, SDL artifact), nếu không autocomplete và codegen có thể bị hỏng.

## 11. Introspection fields và introspection types

Introspection thường sử dụng những type nội bộ của GraphQL như:

~~~text
__Schema
__Type
__Field
__InputValue
__EnumValue
__Directive
__TypeKind
__DirectiveLocation
~~~

Ví dụ truy vấn metadata:

~~~graphql
query TypeInfo {
  __type(name: "Product") {
    name
    kind
    description
    fields(includeDeprecated: true) {
      name
      isDeprecated
      deprecationReason
      type {
        kind
        name
      }
    }
  }
}
~~~

Server có thể thay đổi các metadata descriptions theo schema và công cụ build. **Không đặt secrets, credentials, API keys hoặc tài liệu nội bộ quá nhạy cảm trong schema descriptions**, kể cả khi hiện tại introspection được hạn chế; descriptions có thể bị đưa vào artifacts, registry hoặc developer tooling.

## 12. `__typename` và client compatibility

Một GraphQL client có thể yêu cầu:

~~~graphql
query {
  search(query: "áo") {
    __typename
    ... on Product {
      id
      title
    }
    ... on Category {
      id
      name
    }
  }
}
~~~

`__typename` giúp client biết runtime type của một element thuộc interface/union. Nhiều client còn dùng `__typename` làm một phần normalized cache key.

**Policy cần nêu rõ**:

- Có chặn schema introspection `__schema`/`__type` không?
- `__typename` có được cho phép không? Thông thường nên cân nhắc giữ để tránh phá client, nhưng tùy threat model.
- Có cần chặn việc trả runtime type names ở một vài endpoint đặc biệt không?
- Các schema/version changes có gây khác biệt về `__typename` và cache không?

Một rule chặn **mọi identifier bắt đầu bằng `__`** là cách làm thô, dễ phá introspection được phép hoặc `__typename` hợp lệ. Ưu tiên GraphQL validation rule nhận thức đúng AST/type semantics.

## 13. Các field cần xem khi thiết kế policy

Để định nghĩa phạm vi, đừng chỉ liệt kê chuỗi `__schema`. Ví dụ:

~~~graphql
query {
  __schema {
    queryType { name }
    mutationType { name }
    subscriptionType { name }
    directives { name }
    types { name kind }
  }
}
~~~

và:

~~~graphql
query {
  __type(name: "Product") {
    name
    fields { name }
  }
}
~~~

Một introspection policy đủ rõ nên nói:

1. Có cho `__schema` không?
2. Có cho `__type` không?
3. Có cần cho `__typename` không?
4. Có giới hạn **schema visibility** theo role, hoặc chỉ cho/từ chối toàn bộ introspection?
5. Có cho một **introspection operation đã duyệt** qua tooling channel không?
6. Đường nào có thể bypass validation rule: WebSocket/subscriptions, batch requests, federation subgraphs, internal HTTP, worker?
7. Có hỗ trợ deprecation metadata/code generation trong CI không?

Không mặc định các cơ chế “partial schema masking” được GraphQL engine hỗ trợ chính xác nếu không có implementation và test cụ thể.

## 14. Mô hình bề mặt metadata

~~~mermaid
flowchart TD
  C["GraphQL clients / tools"] --> G["HTTP/WebSocket GraphQL endpoint"]
  G --> Auth["Trusted identity + access policy"]
  Auth --> Parse["GraphQL parse"]
  Parse --> Val["Schema validation + introspection rule"]
  Val --> Cost["Cost / size / rate limits"]
  Cost --> Exec["Execution / resolver authorization"]
  Exec --> R["Business data hoặc metadata response"]
  Val -. "Forbidden introspection" .-> Deny["Reject trước khi execute"]
  Build["CI schema artifact"] --> Registry["Schema registry / developer docs"]
  Registry --> Tool["Authorized tooling"]
~~~

Một chính sách tốt không dừng ở “cờ disabled” mà có:

- **Enforcement point:** nơi request bị từ chối, trước execution.
- **Identity source:** principal được xác minh, không tự khai qua GraphQL variables.
- **Consistency:** toàn bộ transports và entry points áp cùng policy thích hợp.
- **Compatibility:** developer tooling có nguồn schema phù hợp.
- **Evidence:** tests chứng minh metadata query bị chặn hoặc cho phép đúng vai trò.

## 15. Chọn chính sách theo rủi ro chứ không theo lời đồn

Không đúng khi nói:

> “Introspection luôn phải tắt trong production vì bật sẽ tự tạo lỗ hổng.”

Điều này trộn lẫn **khả năng khám phá metadata** và **khả năng khai thác một resolver sai**. Với GraphQL public developer API, bật introspection có thể là yêu cầu thiết kế. Với API private, hạn chế introspection anonymous có thể giảm schema enumeration không cần thiết.

Thay vì một quy tắc áp đặt, sử dụng câu hỏi:

| Câu hỏi | Tác động tới quyết định |
| --- | --- |
| API là public contract hay internal? | Mức kỳ vọng khám phá |
| Schema có chứa field chỉ dành nội bộ không? | Cần review schema exposure trước |
| Client codegen cần introspection runtime không? | Có thể dùng build artifact/registry |
| Có service accounts tin cậy để cấp quyền? | Có thể cho phép có điều kiện |
| Có gateway và subgraph endpoints? | Phải kiểm nhiều đường truy cập |
| Có operation registry? | Có thể giảm ad-hoc query surface |
| Có cost/rate limits? | Tránh enumeration rất tốn tài nguyên |
| Có logs/errors làm lộ schema? | Cần kiểm disclosure ngoài introspection |

**Kết luận phần nền tảng:** Introspection policy là quyết định **quyền đọc schema metadata và khả năng vận hành**, không phải cơ chế thay thế kiểm quyền hoặc phòng chống injection trong resolvers.

## 16. Enforcement đúng chỗ: GraphQL validation thay vì regex

Một anti-pattern:

~~~js
// KHÔNG AN TOÀN VỀ CHÍNH SÁCH.
if (request.body.query.includes("__schema")) {
  throw new Error("Blocked");
}
~~~

Vì sao không nên dựa vào `includes`?

- Có thể xuất hiện từ khóa trong **string literal, tên operation hoặc comment** dù không truy cập metadata.
- GraphQL hỗ trợ **aliases**, nên response name không còn là field name.
- Một introspection field có thể nằm trong **fragment**, không ở selection trực tiếp.
- Có nhiều operations trong cùng document; một check chỉ áp vào operation mặc định có thể không đủ.
- Query có nhiều cách xuống dòng/format/whitespace; chuỗi không đại diện cho semantics của AST.
- Với `__type` và các introspection types, blacklist vài chuỗi có thể bị thiếu.
- Một code path khác có thể bỏ qua middleware tự viết.

Dùng **GraphQL parser + schema-aware validation rule** của thư viện và kiểm trên đúng document mà executor sẽ chạy. Nếu chỉ cần bật/tắt introspection theo endpoint, tùy framework có sẵn configuration chuẩn — vẫn phải test hiệu lực.

## 17. graphql-js: NoSchemaIntrospectionCustomRule

Trong hệ sinh thái `graphql-js`, thư viện cung cấp validation rule `NoSchemaIntrospectionCustomRule` để hạn chế schema introspection.

Ví dụ thực thi tối giản:

~~~js
const {
  buildSchema,
  parse,
  validate,
  execute,
  specifiedRules,
  NoSchemaIntrospectionCustomRule
} = require("graphql");

const schema = buildSchema(`
  type Query {
    publicMessage: String!
  }
`);

const rootValue = {
  publicMessage: () => "Hello"
};

async function runWithIntrospectionPolicy(source, allowIntrospection) {
  const document = parse(source);

  const rules = allowIntrospection
    ? specifiedRules
    : [...specifiedRules, NoSchemaIntrospectionCustomRule];

  const problems = validate(schema, document, rules);

  if (problems.length > 0) {
    return {
      errors: problems.map(() => ({
        message: "GraphQL document rejected"
      }))
    };
  }

  return execute({schema, document, rootValue});
}
~~~

Điểm đáng chú ý:

1. Cả `parse` và `validate` đều chạy **trước `execute`**.
2. Cấu hình rule được chọn theo **quyết định policy đáng tin**, không theo argument/variable từ client.
3. `specifiedRules` gồm các validation rules chuẩn; custom rule được thêm vào, **không thay thế toàn bộ validation**.
4. Rule này chủ đích hạn chế các introspection selections; `__typename` thường vẫn được cho phép vì nó trả tên type runtime và không trả introspection object type.
5. Đoạn ví dụ **không phải HTTP server hoàn chỉnh**: cần giới hạn bytes, xử lý parse errors, xác thực principal, quotas, error sanitization và hỗ trợ variables/operation name.

Cần kiểm behavior của **phiên bản `graphql` package đang dùng**, đặc biệt nếu server framework tự xây một pipeline validation khác.

## 18. Quyết định allow/deny phải dựa vào principal đã xác thực

Không cho client tự bật introspection như sau:

~~~graphql
query EnableIt($isAdmin: Boolean!) {
  __schema @include(if: $isAdmin) {
    types { name }
  }
}
~~~

Hoặc trong JSON HTTP body:

~~~json
{
  "query": "query { __schema { types { name } } }",
  "allowIntrospection": true
}
~~~

Các biến `isAdmin`, `allowIntrospection` từ caller là **dữ liệu**, không phải authority. Quyết định phải đến từ context đã được server xây dựng, ví dụ:

~~~js
function mayInspectSchema(principal) {
  return Boolean(
    principal &&
    principal.authenticated === true &&
    principal.scopes instanceof Set &&
    principal.scopes.has("graphql:schema:read")
  );
}
~~~

Đây là **policy predicate minh họa**; `principal` phải được xác thực và cấp scope bởi cơ chế trusted identity trước đó. Không tin `X-Role: admin`, `tenantId` hoặc `scopes` trong GraphQL variables nếu không được hệ thống xác minh.

Nếu mỗi principal có schema visibility khác nhau, có thể dùng **schema variants hoặc access-controlled schema registry** thay vì cố sửa object schema dùng chung cho từng request.

## 19. graphql-js: một pipeline HTTP/transport đáng tin hơn

Pseudo-adapter bên dưới nhận `trustedPrincipal` **từ middleware xác thực**, không từ request JSON:

~~~js
const {
  parse,
  validate,
  execute,
  specifiedRules,
  NoSchemaIntrospectionCustomRule
} = require("graphql");

const MAX_QUERY_BYTES = 32 * 1024;

async function handleGraphQLPayload({
  schema,
  source,
  variables,
  operationName,
  trustedPrincipal,
  contextValue
}) {
  if (typeof source !== "string" ||
      Buffer.byteLength(source, "utf8") > MAX_QUERY_BYTES) {
    return {errors: [{message: "Invalid GraphQL document"}]};
  }

  let document;
  try {
    document = parse(source);
  } catch {
    return {errors: [{message: "Invalid GraphQL document"}]};
  }

  const allowIntrospection = mayInspectSchema(trustedPrincipal);
  const rules = allowIntrospection
    ? specifiedRules
    : [...specifiedRules, NoSchemaIntrospectionCustomRule];

  const errors = validate(schema, document, rules);
  if (errors.length) {
    // Production cần thiết kế error formatting/codes phù hợp.
    return {errors: [{message: "GraphQL request rejected"}]};
  }

  // Ở đây còn cần cost/depth/rate policy trước execution.
  // Không truyền caller-supplied role/tenant như authority.
  return execute({
    schema,
    document,
    variableValues: variables,
    operationName,
    contextValue
  });
}
~~~

**Những phần còn thiếu có chủ đích**:

- Authentication/authorization thực tế, HTTP GET/POST, CSRF/CORS policy.
- Batching, subscriptions/WebSocket, persisted operation handling.
- Query cost, nesting/aliases, timeouts, concurrency và cancellation.
- Exception/GraphQL execution error masking an toàn.
- Resource/field authorization trong resolvers.

Quan trọng nhất: **không gọi `execute()` sau khi validation báo introspection bị từ chối**. Nếu có code path gọi executor trực tiếp mà bỏ validation, policy có thể không được thực thi trên đường đó.

## 20. Apollo Server: cấu hình introspection theo bối cảnh

Với các phiên bản Apollo Server hỗ trợ cấu hình `introspection`, một ví dụ cấu hình endpoint cố định:

~~~js
const {ApolloServer} = require("@apollo/server");

const server = new ApolloServer({
  typeDefs,
  resolvers,
  introspection: false
});
~~~

Đây là **minh họa cấu hình**, không phải ứng dụng chạy độc lập; `typeDefs`, `resolvers`, middleware auth và server bootstrap cần được cung cấp. Tùy phiên bản Apollo Server, chế độ introspection mặc định có thể khác giữa môi trường.

Những điểm cần review:

1. `introspection: false` có thực sự được áp ở server/process/endpoint triển khai không?
2. IDE vẫn xuất hiện có nghĩa gì? UI availability khác schema introspection.
3. Có gateway hoặc endpoint thứ hai không áp config tương tự không?
4. Nếu cần IDE nội bộ, có schema registry/build artifact hoặc **đường riêng đã xác thực** không?
5. Validation/error behavior có cho phép `__typename` không?
6. Bật/tắt theo environment có phù hợp yêu cầu sản phẩm và trust boundary thật không?

Không biến biến môi trường `NODE_ENV` thành cơ chế identity. Nếu chọn policy theo role, cần cơ chế per-request có hỗ trợ chính thức và được test; đừng sửa config toàn cục trong lúc nhiều requests đang chạy.

## 21. Policy theo môi trường: có ích nhưng không đủ

Một cấu hình hay gặp:

~~~js
const introspection = process.env.NODE_ENV !== "production";
~~~

Nó có ích khi sản phẩm **chủ động quyết định** không mở metadata ở production. Nhưng:

- Staging có thể mở ra internet.
- Production có thể cần public introspection theo API contract.
- Biến môi trường có thể sai hoặc bị override khi deploy.
- Có nhiều deployment/canary/gateway/subgraph không đồng bộ.
- Một principal developer có thể cần schema trong production để codegen/debug.
- Một test thường cần kiểm endpoint thực tế, không chỉ đọc env.

Đề xuất: viết policy bằng **cấu hình rõ ràng và kiểm thử deployment**, ví dụ `schemaDiscoveryMode: "PUBLIC" | "AUTHORIZED" | "DISABLED"`, cùng scope/endpoint rules tương ứng. Cấu hình này là policy dữ liệu do operator quản trị, không nhận từ GraphQL request.

## 22. Policy theo role: tránh tạo một “bật/tắt” thay đổi toàn cục

Một lỗi nguy hiểm về tính đúng:

~~~js
// KHÔNG NÊN: thay đổi global setting theo mỗi request.
app.post("/graphql", async (req, res) => {
  server.introspection = req.user?.isAdmin === true;
  // Race giữa các requests của nhiều users.
});
~~~

Khi có concurrent requests, một config chung có thể bị đổi vì một caller rồi ảnh hưởng caller khác.

Đúng hướng:

- Role/scope được xác định từ **trusted request context**.
- Validation rules được chọn riêng cho document/request.
- Hoặc triển khai **separate endpoint/schema visibility** cho tooling và clients.
- Không mutate shared schema/server instance tùy theo người dùng.
- Cache của query planning/schema metadata phải có scope đúng.
- Test concurrent request cho user có và không có quyền.

**Role-based introspection** là policy ở request boundary, không phải một biến global được bật tắt động.

## 23. Vì sao không thể chỉ chặn top-level `__schema`?

Một document có thể chứa aliases:

~~~graphql
query {
  catalog: __schema {
    queryType { name }
  }
}
~~~

Hoặc type introspection:

~~~graphql
query {
  detail: __type(name: "Product") {
    fields { name }
  }
}
~~~

Việc kiểm `response.data.__schema` sẽ bỏ qua alias (`catalog`), còn blacklist chỉ `__schema` bỏ `__type`.

Thay vì quét response keys, chặn tại **validation/execution pipeline** với hiểu biết về **field definitions**. Lưu ý: `__schema` và `__type` là các meta-fields cấp root Query trong GraphQL introspection; chúng không phải bất kỳ string nào xuất hiện bên trong biến hoặc description.

## 24. Fragments có thể chứa introspection selections?

GraphQL query shape có thể chứa selections thông qua fragments. Ví dụ này chỉ dùng field bình thường:

~~~graphql
fragment PublicFields on Product {
  id
  title
}

query {
  product(id: "p_123") {
    ...PublicFields
  }
}
~~~

Một introspection query phức tạp cũng có thể dùng **fragments trên introspection types**, ví dụ:

~~~graphql
fragment TypeBasics on __Type {
  kind
  name
}

query {
  __type(name: "Product") {
    ...TypeBasics
  }
}
~~~

Nếu policy chỉ kiểm **một số field names tại operation root** hoặc chỉ theo text pattern, có thể bỏ qua fragment shapes và các alias khác.

GraphQL validation rules thích hợp được áp lên **AST document** bằng visitor và type information, cho phép phát hiện lựa chọn introspection theo semantics. Các fragments không tự cấp quyền mới, nhưng ảnh hưởng cách security analyzer đi qua document.

## 25. Multiple operations trong một document

Một GraphQL document có thể chứa:

~~~graphql
query PublicMessage {
  publicMessage
}

query InspectSchema {
  __schema {
    queryType { name }
  }
}
~~~

Client thường dùng `operationName` để chọn operation cần thực thi khi document chứa nhiều operations. Cần xác định policy:

- Validation rule về introspection được áp lên **toàn document** hay chỉ chosen operation?
- Có cho một document chứa introspection không được chạy không?
- Operation registry tính hash toàn document hay một operation riêng?
- Batching HTTP hoặc persisted query cache có thay cách policy được áp không?
- Có code path `execute()` trực tiếp, bỏ qua parse/validate vì “đã được cache” không?

Một policy chặt và dễ audit có thể **từ chối mọi document chứa introspection selections cho caller không có quyền**, kể cả khi một operation khác được chọn. Cần test behavior thực tế của framework và phối hợp với operation allowlisting nếu sử dụng.

## 26. Directives: đừng coi @skip như permission

Một query:

~~~graphql
query InspectSometimes($inspect: Boolean!) {
  __schema @include(if: $inspect) {
    queryType { name }
  }
}
~~~

Nếu caller không có quyền introspection, không nên cho phép document chỉ vì variable `inspect=false` tại một lần gọi. Client có thể đổi variable vào lần khác. Trong thiết kế **schema introspection validation rule**, việc truy cập field bị chặn theo **document structure**, không phụ thuộc một điều kiện boolean từ client.

Tương tự:

~~~graphql
query {
  __schema @skip(if: true) {
    queryType { name }
  }
}
~~~

Với policy default deny, coi đây là **chứa introspection selection** mặc dù directive có thể ngăn resolver thực thi trong một lần chạy.

Một client thật có thể cần conditional fragments để chọn business fields; đó là behavior hợp lệ khác với quyền đọc schema metadata.

## 27. Operation allowlist không đồng nghĩa introspection disable

**Operation allowlist** (chỉ cho các GraphQL documents/operation IDs đã được duyệt) có thể ngăn anonymous clients gửi introspection queries tùy ý nếu registry không chứa chúng.

Nhưng phải phân biệt:

| Cơ chế | Chức năng |
| --- | --- |
| Introspection validation rule | Từ chối schema introspection selection |
| Approved operation registry | Chỉ chấp nhận documents được phê duyệt |
| Automatic persisted queries (APQ) | Cache/query transport optimization theo hash trong nhiều triển khai |
| Field-level authorization | Kiểm user có quyền đọc/sửa field/record không |
| Query complexity limits | Giới hạn chi phí thực thi |
| Authentication | Xác thực người gọi |
| Schema registry/artifact | Cung cấp schema cho tooling có thể ngoài runtime API |

**APQ không tự là operation allowlist.** Nếu server nhận một GraphQL document lạ rồi đăng ký hash mới, caller vẫn có thể gửi introspection query ad hoc dù dùng APQ.

Đối với approved operation registry, cần từ chối **unknown documents/hash registrations** và bảo đảm cùng policy áp lên mọi request transports.

## 28. Query size, depth, complexity và introspection

Một schema lớn có thể tạo introspection response đáng kể. Ngay cả với policy cho phép introspection, vẫn cần:

- Max request bytes và số operations/requests trong batch.
- GraphQL query depth và complexity/cost.
- Rate limits cho anonymous/caller roles.
- Timeout, memory và response size limits.
- HTTP body/parser quotas và concurrency constraints.
- Control alias amplification, fragments và nested selections.
- Caching response metadata thích hợp theo endpoint/principal/schema version.
- Không cho schema enumeration tiêu thụ tài nguyên vô hạn.

Một introspection query có thể hợp lệ về schema nhưng vẫn quá tốn tài nguyên. **Cho phép metadata discovery không đồng nghĩa bỏ các giới hạn vận hành.**

## 29. Introspection và persisted schema artifacts

Nếu tắt runtime introspection cho public clients nhưng vẫn cần tooling, có thể chuyển sang workflow **schema artifact**:

~~~text
CI build application schema
   ↓
Generate validated SDL artifact / schema snapshot
   ↓
Security review + versioning
   ↓
Publish to access-controlled schema registry
   ↓
Developer CLI / codegen / IDE lấy schema qua registry
   ↓
Client build tạo typed operations
~~~

Các nguyên tắc:

- Registry access phải theo nhóm/product, tránh public bucket ngoài ý định.
- Schema artifact không chứa secrets trong descriptions/directives.
- Có version, checksum, provenance và kiểm breaking changes.
- Nếu client build dùng schema snapshot, cần kiểm artifact tương ứng production version.
- CI không phụ thuộc vào việc anonymous clients có quyền gọi `__schema` production.
- Release pipeline phải xử lý federation/composed schema và subgraph SDL nếu có.

**Tắt introspection không buộc cấm schema tooling**; cần tách **schema distribution cho developer** khỏi **runtime API public query execution**.

## 30. Federation: chặn introspection tiêu chuẩn chưa đủ

Một kiến trúc GraphQL federation có thể có:

~~~text
Internet client
   ↓
Public GraphQL gateway/router
   ├── Accounts subgraph
   ├── Products subgraph
   └── Orders subgraph
~~~

Có nhiều schema views khác nhau:

- **Public composed schema** mà client được phép query.
- **Subgraph schema** dùng cho service-to-service composition.
- **Federation metadata** như entity keys, directives hoặc service SDL.
- **Schema artifacts** từ CI/build hoặc registry.

Ví dụ trong một số phiên bản Apollo Federation subgraph có thể cung cấp một field nội bộ giống:

~~~graphql
query {
  _service {
    sdl
  }
}
~~~

Đây **không phải** meta-field `__schema`/`__type` chuẩn. Vì vậy một validation rule chỉ chặn standard schema introspection **không tự bảo vệ `_service { sdl }`**, nếu endpoint đó vẫn được truy cập công khai.

Phòng vệ:

1. Không expose trực tiếp subgraph endpoint ra internet trừ khi thiết kế chủ động yêu cầu.
2. Có service authentication/mTLS/network policy phù hợp.
3. Giới hạn những federation fields phục vụ composition theo trusted callers.
4. Kiểm quyền của subgraph resolvers kể cả nếu gateway đã kiểm một phần quyền.
5. Nếu public gateway tắt introspection, kiểm subgraph cũng có metadata disclosure paths khác.
6. Đảm bảo schema registry/build artifacts không được phân phối sai audience.

**Chính sách introspection cần bao quát các cơ chế khám phá metadata ngoài `__schema`**, nhưng không vì thế mà tự viết blacklist tên field thiếu kiến thức về federation.

## 31. Public schema và internal schema là hai sản phẩm khác nhau

Một tổ chức có thể sử dụng cùng dữ liệu backend cho hai API:

~~~graphql
# Public API
type Product {
  id: ID!
  title: String!
  price: Int!
}

# Internal API
type InternalProduct {
  id: ID!
  title: String!
  price: Int!
  supplierCost: Int!
  internalMemo: String
}
~~~

Nếu server chỉ có **một schema chứa mọi fields** rồi quyết định hiển thị docs theo role, vẫn phải kiểm field authorization cho mọi đường.

Một giải pháp kiến trúc có thể là:

- Deploy một schema public tối thiểu trên endpoint public.
- Deploy một schema internal riêng sau strong auth.
- Hoặc tạo schema variants từ cùng source, version và test contract cho mỗi variant.
- Nếu muốn role-dependent introspection trên cùng endpoint, dùng tooling được framework hỗ trợ, không sửa shared schema object theo từng request.
- Xác định những thay đổi nào phải được công bố trong public docs/SDK.

**Tối thiểu hóa schema public** là biện pháp rõ ràng hơn chỉ cố ẩn những field nội bộ bằng introspection policy.

## 32. Validation errors có thể tiết lộ tên field

Một server có thể từ chối truy vấn unknown field với message dạng:

~~~text
Cannot query field "prce" on type "Product".
Did you mean "price"?
~~~

Gợi ý kiểu “Did you mean…” hữu ích cho developer, nhưng chúng cũng có thể giúp caller **suy ra các field names** khi introspection đã tắt.

Điều này tạo câu hỏi policy:

- Public API có cho phép validation errors đầy đủ để hỗ trợ developer không?
- Internal API có cần format errors chung cho caller không có quyền không?
- Có field errors, stack traces, debug extensions hoặc logger tiết lộ schema không?
- Liệu việc ẩn gợi ý có gây ảnh hưởng đến client debugging chính đáng không?

Trong production, có thể format errors theo trust level/endpoint, giảm thông tin backend nhạy cảm và tắt debug traces. **Không dùng error masking thay field authorization**; field nhạy cảm phải được bảo vệ khi client đoán đúng tên.

Cũng không nên trả cùng một thông điệp generic trong mọi trường hợp nếu việc đó làm hỏng contract client mà không có lợi ích bảo mật rõ ràng. Mục tiêu là **chính sách disclosure nhất quán**.

## 33. Metadata cũng có thể lộ qua những nơi khác

Ngay cả khi `__schema` và `__type` bị chặn:

- Client-side JavaScript bundle có thể chứa GraphQL operation documents.
- Public docs/SDK có thể công bố GraphQL type names.
- Error suggestions có thể giúp khám phá fields.
- Schema registry/storage bucket có thể bị cấu hình public.
- Federation composition endpoint có thể cung cấp SDL.
- Development IDE/GraphiQL endpoint khác vẫn bật introspection.
- Source maps hoặc debug extensions có thể đưa ra tên type/field.
- Cache/CDN có thể giữ lại response introspection từ session khác.

Điều này không có nghĩa phải ngăn mọi người học tên schema bằng mọi giá. Nó chứng minh rằng **schema name secrecy không phải một authorization boundary đáng tin**.

Rủi ro chính của các fields nhạy cảm vẫn là **được expose và resolve không đúng quyền**. Chỉnh sửa schema, field resolvers và backend permissions quan trọng hơn làm cho việc đoán tên khó hơn.

## 34. HTTP methods, WebSocket và query batching

Một GraphQL service có thể hỗ trợ:

~~~text
POST /graphql
GET  /graphql?query=...
WebSocket /graphql
Batch of GraphQL operations
Persisted operation ID / hash
Internal subgraph/gateway forwarding
~~~

Nếu chính sách được đặt ở một middleware chỉ chạy với `POST /graphql`, các đường khác có thể vô tình bypass.

Với từng transport:

1. Xác thực principal trước khi chọn introspection policy.
2. Enforce GraphQL parser/validation hoặc operation registry một cách nhất quán.
3. Phân biệt GET requests, caching và CSRF/security policy theo operation type.
4. Xử lý mọi entry trong batch, không chỉ phần tử đầu.
5. Nếu WebSocket protocol có subscriptions hoặc execute operations, có policy với mỗi operation/message.
6. Với persisted documents, vẫn kiểm quyền/cost theo principal và variables.
7. Với subgraph calls, biết rõ metadata queries nào được router/registry cần dùng.
8. Không để healthcheck/debug endpoints phát tán đầy đủ schema ngoài policy.

**Một test POST bị từ chối chưa chứng minh toàn bộ GraphQL surface bị hạn chế introspection.**

## 35. Caching schema metadata cần kiểm audience

Introspection có thể tạo response phần lớn **không phụ thuộc vào user** nếu schema public và cố định. Nhưng với role-based schema visibility hoặc các endpoints internal:

- Metadata response có thể khác giữa principals.
- Cache key chỉ dựa vào URL/query string có thể gây cross-role disclosure.
- CDN/shared cache không nên publicize internal schema snapshot.
- `Authorization`/identity headers không được tùy tiện bỏ qua khi caching sensitive metadata.
- Đọc cached operation/query plan không được làm mất per-request auth.
- Khi rollout schema mới, cache invalidation cần tránh lỗi version/client compatibility.

Các lựa chọn:

~~~text
Public schema + public introspection:
  cache có thể thiết kế theo schema version và hợp đồng public.

Authorized schema introspection:
  private cache / no-store hoặc cache tách audience và quyền.

Internal schema artifact:
  registry access control + versioned immutable artifact.
~~~

Không cần mặc định tất cả introspection response phải `no-store`; quyết định theo **độ nhạy metadata và cache isolation**. Nhưng tránh dùng shared cache mà không phân biệt principal khi response phụ thuộc quyền.

## 36. Introspection, query complexity và chỉ số vận hành

Để biết policy có thực sự hoạt động, có thể thu telemetry dạng metadata có giới hạn:

- Operation ID/name hoặc approved persisted hash.
- Caller category: anonymous, user, internal tooling account.
- Number of attempted introspection queries.
- Allowed vs denied count theo endpoint/environment.
- Request size/depth/complexity và response size.
- Rate-limit and cost-limit rejections.
- Schema version được phục vụ cho tooling.
- Những vi phạm quyền truy cập subgraph hoặc schema registry.

Tránh:

- Log raw Authorization header, API keys hoặc session tokens.
- Log toàn bộ variables chứa PII để “bắt introspection”.
- Trả toàn bộ schema SDL trong exception/crash report công khai.
- Khẳng định “không có introspection traffic” chỉ từ việc dashboard của một transport không thấy requests.

Monitoring giúp phát hiện policy drift, nhưng **logs/telemetry không thay enforcement và negative tests**.

## 37. Unit test cho graphql-js validation rule

Với function `runWithIntrospectionPolicy` ở mục 17, có thể kiểm trực tiếp:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("introspection bị chặn khi policy deny", async () => {
  const result = await runWithIntrospectionPolicy(`
    query {
      __schema {
        queryType { name }
      }
    }
  `, false);

  assert.ok(result.errors?.length);
  assert.equal(result.data, undefined);
});

test("__type cũng bị chặn", async () => {
  const result = await runWithIntrospectionPolicy(`
    query {
      __type(name: "Query") {
        name
        fields { name }
      }
    }
  `, false);

  assert.ok(result.errors?.length);
});

test("alias không bypass policy", async () => {
  const result = await runWithIntrospectionPolicy(`
    query {
      catalog: __schema {
        queryType { name }
      }
    }
  `, false);

  assert.ok(result.errors?.length);
});

test("fragment trên __Type không bypass policy", async () => {
  const result = await runWithIntrospectionPolicy(`
    fragment Basics on __Type {
      name
      kind
    }

    query {
      __type(name: "Query") {
        ...Basics
      }
    }
  `, false);

  assert.ok(result.errors?.length);
});

test("introspection được phép khi policy allow", async () => {
  const result = await runWithIntrospectionPolicy(`
    query {
      __schema {
        queryType { name }
      }
    }
  `, true);

  assert.equal(result.errors, undefined);
  assert.equal(result.data.__schema.queryType.name, "Query");
});
~~~

Đây là unit tests của **GraphQL validation** chứ chưa phải test authentication/authorization HTTP. Chỉ chạy những test này ở môi trường được kiểm soát; không cần payload nguy hiểm hoặc truy vấn dữ liệu thật.

## 38. Test `__typename`, bình thường và directive behavior

Cần bảo đảm policy không phá các truy vấn hợp lệ:

~~~js
test("truy vấn business field vẫn hoạt động", async () => {
  const result = await runWithIntrospectionPolicy(`
    query {
      publicMessage
    }
  `, false);

  assert.equal(result.errors, undefined);
  assert.equal(result.data.publicMessage, "Hello");
});

test("__typename được phép theo rule trong ví dụ", async () => {
  const result = await runWithIntrospectionPolicy(`
    query {
      __typename
    }
  `, false);

  assert.equal(result.errors, undefined);
  assert.equal(result.data.__typename, "Query");
});

test("client directive không được mở introspection", async () => {
  const result = await runWithIntrospectionPolicy(`
    query {
      __schema @skip(if: true) {
        queryType { name }
      }
    }
  `, false);

  assert.ok(result.errors?.length);
});

test("một document có introspection trong operation khác bị chặn", async () => {
  const result = await runWithIntrospectionPolicy(`
    query Public {
      publicMessage
    }

    query HiddenSchema {
      __schema { queryType { name } }
    }
  `, false);

  assert.ok(result.errors?.length);
});
~~~

Test `__typename` mô tả **behavior mong muốn với rule/phiên bản trong ví dụ**, không phải bắt buộc mọi hệ thống phải cho phép. Nếu tổ chức muốn chặn cả runtime typename, hãy xác định chính sách và test khác; đồng thời đánh giá tác động tới các client phụ thuộc fragments/cache.

Với policy per-principal, cần test **cùng document**, caller có/không có scope khác nhau, kể cả concurrent requests để phát hiện global mutable config.

## 39. Integration test: chính sách trên endpoint thực tế

Một bộ kiểm thử end-to-end nên cover:

1. Public anonymous gọi `__schema`: bị chặn nếu policy yêu cầu.
2. Public anonymous gọi `__type`: bị chặn tương tự.
3. Đổi alias: `x: __schema` không đổi kết quả deny.
4. Fragments trên introspection types: không bypass.
5. `@skip` và `@include`: không tạo ngoại lệ quyền.
6. `__typename`: đúng chính sách và không phá client cache.
7. Business query thường: vẫn chạy khi dữ liệu/role hợp lệ.
8. Tooling principal có scope được phê duyệt: truy cập schema đúng audience nếu policy cho phép.
9. User xác thực nhưng không có scope: không truy cập metadata internal.
10. GET và POST có cùng semantics policy nếu cả hai được hỗ trợ.
11. Batch operations: không lọt introspection vì chỉ kiểm phần tử đầu.
12. WebSocket/graphql-ws: operation policy được áp đúng nếu có đường thực thi.
13. Persisted operations: không được đăng ký ad-hoc query nếu có approved allowlist.
14. Schema registry/artifacts: access control theo nhóm/phiên bản.
15. Federation gateway/subgraph: không lộ `_service.sdl` ngoài service trust.
16. Cache: không dùng cached internal schema response cho public caller.
17. Errors: không trả schema details, SQL stack hoặc secrets vượt policy.
18. Rate/depth/cost: metadata query lớn bị từ chối theo budget.
19. Rollout: staging/canary/production phản ánh chính sách dự kiến.
20. Thay library/framework: test regressions cho rule/validation order.

**Kiểm trên endpoint thật** rất quan trọng: một function unit test đúng có thể bị bỏ qua nếu middleware thực thi khác, transport thay đổi hoặc gateway chuyển request sang một server chưa bật rule.

## 40. Ma trận kiểm thử Introspection policy

| Ranh giới | Trường hợp | Kỳ vọng |
| --- | --- | --- |
| `__schema` | Caller không có quyền | Deny khi policy yêu cầu |
| `__type` | Caller không có quyền | Deny |
| `__typename` | Client hợp lệ | Hoạt động theo policy đã định |
| Alias | `catalog: __schema` | Không bypass |
| Fragment | Introspection trong fragment spread | Không bypass |
| Inline fragment | Selection nằm trong type condition | Validation policy nhất quán |
| Directive | `@skip(if:true)` | Không thay quyền |
| Variables | Client gửi `allowIntrospection=true` | Không được tin |
| Multi-operation | Operation khác chứa introspection | Theo policy trên full document/selection |
| Anonymous | Public endpoint | Đúng mode đã cấu hình |
| Authenticated | User bình thường | Không tự có tooling scope |
| Tooling principal | Scope hợp lệ | Chỉ thấy schema được phê duyệt |
| Role concurrency | Admin và guest gửi đồng thời | Không lẫn policy |
| GraphiQL | IDE bị ẩn | Backend vẫn kiểm introspection |
| GET/POST | Hai methods nếu được hỗ trợ | Không có đường bypass |
| WebSocket | Subscription/execute path | Policy vẫn áp |
| Batch | Nhiều operations | Kiểm từng entry |
| APQ | Ad-hoc query đăng ký được | Không nhầm là operation allowlist |
| Registry | Approved operation hash | Quyền/variables vẫn kiểm |
| Federation | `_service { sdl }` | Bảo vệ qua service trust |
| Subgraph | Endpoint gọi trực tiếp | Không bypass gateway |
| Error hints | Unknown field suggestions | Disclosure theo policy |
| CI artifacts | Schema snapshot | Version/access control |
| Cache | Internal schema response | Không rò cho public caller |
| Cost | Query introspection rất lớn | Limits hoạt động |
| Nested data | Field sensitive business | Auth độc lập introspection |
| Injection | SQL/NoSQL resolver | Safe query construction |
| Rollout | Môi trường cấu hình khác | Contract tests xác nhận |

## 41. Các anti-pattern thường gặp

| Anti-pattern | Tại sao nguy hiểm hoặc không đủ |
| --- | --- |
| “Tắt introspection là đã bảo mật GraphQL” | Không thay resolver authorization/SQL safety |
| Chỉ gỡ GraphiQL UI | `/graphql` vẫn có thể nhận metadata query |
| `query.includes("__schema")` | Regex/substring không hiểu GraphQL AST |
| Chỉ chặn `__schema` | Bỏ `__type` hoặc metadata paths khác |
| Chặn tất cả fields bắt đầu `__` | Có thể phá `__typename` hợp lệ |
| Trust `allowIntrospection` từ body | Client tự khai quyền |
| Trust `X-Role` raw từ request | Identity không được xác minh |
| Mutate shared schema/server config theo request | Race và policy leakage |
| Chỉ dựa vào `NODE_ENV` | Không phản ánh caller hoặc deploy topology |
| Cho APQ tự đăng ký query mà gọi là allowlist | Không enforce approved registry |
| Chỉ kiểm operation đầu tiên | Batch/multi-operation bypass risk |
| Bỏ validation vì document từ cache | Không cưỡng chế policy đúng request |
| Chỉ bảo vệ gateway, quên subgraph | Có thể lộ federation schema |
| Chặn standard introspection nhưng để `_service.sdl` public | Metadata disclosure ngoài rule |
| Không giới hạn query cost/aliases | DoS/resource exhaustion |
| Error messages chứa quá nhiều metadata | Có thể làm lộ tên schema nội bộ |
| Cache response metadata theo URL chung | Cross-principal disclosure |
| Đưa secrets vào schema descriptions | Có thể lộ qua docs/registry/artifacts |
| Tắt introspection làm IDE hỏng rồi mở công khai lại | Thiếu thiết kế nguồn schema cho tooling |
| Không có negative integration tests | Không biết rule có chạy trên transport thực |

## 42. Tình huống tự phân tích

**A — Internal API bật introspection cho anonymous.** Cấu trúc schema chứa nhiều types nội bộ.

*Phân tích:* Cần xem API contract, audience, khả năng lộ metadata và quyền của resolvers. Có thể giới hạn anonymous introspection; **không coi việc tắt là thay permission**.

**B — Product có trường `internalCost` trong schema public.** Team tắt introspection và kết luận người ngoài không thể xem field.

*Phân tích:* Không đúng. Client biết tên field vẫn có thể gửi query. Loại field khỏi public schema hoặc kiểm field authorization.

**C — Chỉ ẩn GraphiQL.** Backend `/graphql` vẫn cho `__schema`.

*Phân tích:* Tắt IDE UI khác với GraphQL validation rule. Enforce ở server.

**D — Filter bằng substring.** Một query có chuỗi `"__schema"` nằm trong literal argument bị từ chối sai.

*Phân tích:* False positive. Dùng parser và validation theo AST/schema.

**E — `__typename` được client cache sử dụng.** Team chặn mọi `__`-prefixed field.

*Phân tích:* Có thể phá client. Phân biệt introspection metadata và runtime typename, kiểm policy tương thích.

**F — Tooling principal cần codegen trong production.** Anonymous không được introspection.

*Phân tích:* Có thể cấp quyền schema-read cho trusted principal hoặc dùng schema registry/build artifact, không nhất thiết bật public introspection.

**G — APQ cache tự nhận query mới.** Team nói chỉ có persisted queries nên đã chặn schema enumeration.

*Phân tích:* Nếu caller được tự đăng ký documents mới, đó không phải approved operation allowlist. Cần enforce registry thực.

**H — Gateway chặn introspection, subgraph mở `_service.sdl`.**

*Phân tích:* Federation metadata có thể lộ qua đường khác. Bảo vệ service endpoints và registry.

**I — GraphQL caller gửi `allowIntrospection=true`.**

*Phân tích:* Dữ liệu client không được xác định policy. Quyền phải từ trusted identity/scope.

**J — Staging bật introspection và có production-like dữ liệu.**

*Phân tích:* Không giả định staging private. Cần network/auth policy, dữ liệu test và kiểm disclosure tương ứng.

**K — Request có 200 aliases, mỗi alias đọc metadata lớn.**

*Phân tích:* Dù được introspection, vẫn cần cost, depth, rate và response-size limits.

**L — Error formatter tiết lộ field suggestions khi introspection tắt.**

*Phân tích:* Metadata discovery vẫn có thể xảy ra qua validation hints. Đặt error disclosure policy phù hợp, nhưng sửa thiếu authorization ở resolver mới quan trọng.

## 43. Checklist triển khai và code review

- [ ] Có **introspection policy được viết rõ** cho mỗi endpoint/environment/audience.
- [ ] Đã xác định public schema và internal/subgraph schema.
- [ ] Không đồng nhất introspection discovery với authorization.
- [ ] Schema chỉ expose những field cần thiết; nhạy cảm được kiểm quyền ở resolver.
- [ ] `__schema` và `__type` được allow/deny đúng policy.
- [ ] `__typename` được xử lý riêng để tránh phá client fragments/cache.
- [ ] Có GraphQL parser/schema-aware validation, không dùng raw regex/substrings.
- [ ] Mỗi request được kiểm identity/scope từ nguồn đáng tin.
- [ ] Không tin role/tenant/flag trong variables hoặc raw headers chưa xác thực.
- [ ] Không mutate global schema/server introspection config theo request.
- [ ] Các transports GET/POST/WebSocket/batch áp policy tương ứng.
- [ ] Multiple operations, aliases, fragments và directives có negative tests.
- [ ] GraphiQL/Playground visibility không bị dùng làm security control.
- [ ] Nếu tắt introspection public, tooling có schema từ registry/artifacts hoặc đường đã xác thực.
- [ ] CI/codegen/schema diff có version/provenance/access control.
- [ ] Operation registry thực sự từ chối ad-hoc documents nếu policy yêu cầu.
- [ ] Không đánh đồng APQ cache với approved operation allowlisting.
- [ ] Federation gateway/subgraph metadata paths có auth/network isolation.
- [ ] Kiểm `_service.sdl` hoặc các cơ chế metadata riêng nếu framework hỗ trợ.
- [ ] Schema descriptions/docs không chứa secrets hoặc metadata quá nhạy cảm.
- [ ] Validation/error hints có disclosure policy; không trả internal stack/SQL.
- [ ] Query bytes, depth, aliases, complexity, response size và rate được giới hạn.
- [ ] Cache schema metadata được tách audience/permission nếu cần.
- [ ] Backend resolvers vẫn dùng SQL binding, NoSQL allowlist và tenant/resource checks.
- [ ] Có unit test validation rule và integration test trên endpoint thực.
- [ ] Có tests concurrent callers với quyền introspection khác nhau.
- [ ] Có regression tests sau khi đổi framework, schema, gateway hoặc deployment policy.
- [ ] Theo dõi allow/deny metrics và policy drift mà không log secrets.

## 44. Quy trình triển khai thay đổi chính sách

Khi tổ chức quyết định thay đổi trạng thái introspection, có thể làm theo trình tự:

1. **Khảo sát consumer:** GraphQL clients, IDEs, code generators, CI, monitoring, federation và internal scripts.
2. **Phân loại metadata:** public docs, internal types, subgraph composition, descriptions chứa nội dung nhạy cảm.
3. **Chọn mode:** public, authorized hoặc disabled cho từng endpoint.
4. **Chọn enforcement point:** GraphQL validation rule/operation registry/auth gateway; đảm bảo không có code path bypass.
5. **Thiết kế kênh tooling thay thế:** schema registry/SDL artifact hoặc authenticated introspection nếu cần.
6. **Kiểm client compatibility:** đặc biệt `__typename`, persisted operations và schema snapshot versions.
7. **Kiểm quyền resolver:** tránh nghĩ việc tắt introspection chữa được internal fields bị expose.
8. **Áp giới hạn chi phí:** request bytes, depth, aliases, budgets, rate.
9. **Chạy negative/positive tests:** các principal, transports, fragments, gateway/subgraph.
10. **Canary và quan sát:** kiểm tỉ lệ validation errors, build failures, IDE/codegen issues và metadata requests.
11. **Rollout có rollback path:** ghi policy version và deployment configuration.
12. **Tái đánh giá định kỳ:** khi thêm types, subgraphs, tooling hoặc client SDK.

**Đừng tắt vội trên production rồi phát hiện CI/codegen cần introspection và mở lại vô điều kiện.** Chính sách tốt đi cùng phương án cung cấp schema có kiểm soát.

## 45. Ghi nhớ

- **GraphQL introspection** cho phép khám phá **metadata schema**, không trực tiếp đọc dữ liệu nghiệp vụ. Hai meta-fields chính là `__schema` và `__type`; `__typename` có mục đích client/runtime khác và cần được đánh giá riêng.
- **Introspection policy là lựa chọn theo audience và use case.** Public developer API có thể chủ động bật; backend private có thể hạn chế hoặc cho tooling principal được xác thực.
- **Tắt introspection không phải access control.** Resolver phải kiểm principal, tenant, resource và field; schema phải được tối thiểu hóa.
- **Đừng chặn bằng raw string search.** Dùng GraphQL parser/schema validation rule hoặc cơ chế framework phù hợp, test aliases, fragments, directives và multi-operation.
- **Apollo/graphql-js settings phải được kiểm trên transport thật**, không chỉ bằng cờ môi trường hoặc ẩn GraphiQL UI.
- **Operation allowlist khác automatic persisted queries.** Cache hash không tự ngăn ad-hoc introspection nếu còn đường đăng ký document mới.
- **Federation metadata, errors, schema artifacts và cache** là các đường khám phá khác có thể tồn tại ngoài standard introspection.
- **Cho phép introspection vẫn cần cost/rate limits**, còn cấm introspection vẫn cần SQL/NoSQL safe APIs, authorization và contextual output protection.
- Cách làm bền vững là **schema tối thiểu + policy đúng caller + enforcement theo AST/server + tooling path phù hợp + regression tests end-to-end**.
