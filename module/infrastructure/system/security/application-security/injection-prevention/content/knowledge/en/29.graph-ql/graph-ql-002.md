# GraphQL query injection: giữ dữ liệu khỏi cú pháp truy vấn và bảo vệ toàn bộ resolver

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **GraphQL query injection** xảy ra khi dữ liệu không tin cậy bị đưa vào **nguồn truy vấn GraphQL**, có thể thay đổi cấu trúc document, các fields, arguments, directives hoặc operations mà ứng dụng dự định gửi.
2. Phân biệt **injection vào GraphQL document** với **lạm dụng một GraphQL query hợp lệ**, gồm truy vấn quá sâu, nhiều aliases, batching, introspection, truy cập field chưa cấp quyền và lỗi logic trong resolver.
3. Dùng **GraphQL variables** thay vì nối giá trị từ người dùng vào query string; hiểu rõ variables chỉ tách dữ liệu khỏi **cú pháp GraphQL**, không tự parameterize SQL/NoSQL/XPath/OS command ở backend.
4. Xây policy cho các phần **không thể dùng variables thay thế** như field names, operation/selection sets, fragments và sort identifiers: chọn từ **schema/allowlist phía server** hoặc dùng persisted operations.
5. Kiểm authentication, authorization tại **resolver**, từng object/field/tenant và mỗi đường truy cập, không chỉ tin query đã parse hợp lệ.
6. Giới hạn depth, field complexity, fan-out, aliases, pagination, query document bytes, variable size, request batching, timeouts và tổng tài nguyên.
7. Nhận diện injection thứ cấp khi input GraphQL được chuyển sang SQL, NoSQL operators, search DSL, template, filesystem hoặc command execution.
8. Viết unit tests và integration tests chứng minh input không tạo field/operation mới, không vượt quyền và không kích hoạt truy vấn tốn tài nguyên ngoài chính sách.

Bài thuộc chương **GraphQL** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module tìm hiểu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi. Phạm vi bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, đi cùng tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Trọng tâm ở đây là **GraphQL query injection**, đặc biệt ranh giới giữa dữ liệu user và **ngữ pháp truy vấn GraphQL**, đồng thời đi sâu vào các ranh giới tiếp theo trong resolver.

## 1. GraphQL là gì, và query document chứa những gì?

GraphQL là một ngôn ngữ truy vấn có kiểu và một hệ thực thi API. Client gửi một **GraphQL document** mô tả operations và selection sets; server parse, validate document theo schema rồi thực thi các fields thông qua resolver.

Ví dụ:

~~~graphql
query GetInvoice($id: ID!) {
  invoice(id: $id) {
    id
    number
    total
    customer {
      displayName
    }
  }
}
~~~

Variables được gửi tách biệt:

~~~json
{
  "id": "invoice-2048"
}
~~~

Trong query document:

| Thành phần | Ví dụ | Ai được quyết định? |
|---|---|---|
| Operation type/name | `query GetInvoice` | Client được chọn nếu API cho phép operation đó |
| Field name | `invoice`, `customer` | Query syntax; schema giới hạn fields có thể truy vấn |
| Argument name | `id` | Query syntax; schema quy định có field này hay không |
| Variable definition | `$id: ID!` | Query syntax, kiểu được validate theo schema |
| Argument value | `id: $id` | **Giá trị dữ liệu** lấy từ variableValues |
| Selection set | `{ id number total }` | Query syntax; phải đáp ứng schema và policy |
| Directive | `@include(if: $show)` | Query syntax + typed argument |
| Alias | `myInvoice: invoice(id: $id)` | Query syntax, đổi response key |

**Điều cốt lõi:** variables thay thế **giá trị** tại vị trí cho phép, không thay thế tùy ý tên field, kiểu operation hoặc cấu trúc truy vấn.

## 2. GraphQL query injection khác gì GraphQL API abuse?

Hai loại có liên hệ nhưng khác cơ chế:

| Nhóm | Đặc trưng | Ví dụ |
|---|---|---|
| **Query injection** | Input vốn là dữ liệu được ghép vào **GraphQL source**, ảnh hưởng cú pháp ngoài vị trí giá trị | Nối raw `searchText` vào một query string |
| Query/field abuse | Client tự gửi document **hợp lệ** nhưng yêu cầu fields/objects chưa được cấp quyền | Query `user(id: otherUserId)` khi resolver không kiểm quyền |
| Resource abuse/ReDoS-style | Truy vấn tạo quá nhiều công việc qua depth, aliases, fan-out, pages | Query deeply nested hoặc gọi field nhiều lần bằng aliases |
| Introspection exposure | API công bố schema metadata theo chính sách introspection | Truy vấn `__schema` được server cho phép |
| Resolver injection | Giá trị GraphQL đúng kiểu nhưng được đưa vào ngữ pháp **SQL/NoSQL/OS/LDAP...** | `filter` vào SQL string hoặc Mongo query object |
| Business logic flaw | Query được phép về schema nhưng vi phạm rule nghiệp vụ | User cập nhật record của tenant khác |

**Không thể chỉ kiểm có dấu ngoặc kép hay dấu `{` rồi kết luận API có GraphQL query injection.** Phải truy theo dữ liệu đi từ source nào đến parser nào và có làm thay đổi **cú pháp hoặc quyền** không.

### Một điều quan trọng về GraphQL

Client GraphQL thông thường vốn **được phép cung cấp cả query document**. Việc client chọn selection set không tự là lỗ hổng injection: đó là thiết kế giao thức. Lỗ hổng xuất hiện khi server hoặc một client trung gian **tưởng rằng chỉ cho người dùng cung cấp một giá trị**, nhưng lại đưa giá trị ấy vào query source; hoặc khi schema/resolver/limit cho phép truy cập/tài nguyên vượt chính sách.

## 3. Sơ đồ ranh giới dữ liệu

~~~mermaid
flowchart TD
    A["User input: URL/form/JSON/database"] --> B{"Được xử lý như gì?"}
    B -->|GraphQL values| C["Variables + schema coercion"]
    B -->|GraphQL source string| D["Rủi ro source/query injection"]
    C --> E["Parse + validate query document"]
    D --> E
    E --> F["Authn + per-field/object authz"]
    F --> G["Resolver"]
    G --> H{"Nguồn dữ liệu phía sau"}
    H --> I["SQL / NoSQL / search DSL"]
    H --> J["HTTP / file / command / template"]
    I --> K["Response serialization"]
    J --> K
~~~

Ba ranh giới cần bảo vệ độc lập:

1. **Input → GraphQL syntax**: dùng variables, operation allowlist, không nối chuỗi raw vào query source.
2. **GraphQL resolver → business/data access**: kiểm user/tenant/resource permissions và dùng API tham số hóa theo database/DSL cụ thể.
3. **GraphQL execution → compute/network/output**: đặt query complexity/size quotas, timeout, response restrictions và output encoding ở client.

Một lớp an toàn không thay cho lớp khác. Ví dụ variables chặn việc một `name` thoát khỏi vị trí argument trong GraphQL document, nhưng resolver vẫn có thể xây raw SQL không an toàn từ chính `name` đó.

## 4. Lỗi căn bản: nối giá trị người dùng vào GraphQL source

Một frontend/service gateway muốn tìm thông tin người dùng:

~~~javascript
// SAI: rawUserName trở thành một phần GraphQL document.
function buildUnsafeQuery(rawUserName) {
  return (
    'query { userByName(name: "' +
    rawUserName +
    '") { id displayName } }'
  );
}
~~~

Ý định là user chỉ điều khiển giá trị argument `name`. Nhưng một giá trị chứa ký tự **quote** hoặc dấu đóng phần cú pháp có thể làm query document không còn đúng cấu trúc dự kiến, có thể khiến parser nhận fields/selection khác, hoặc ít nhất tạo lỗi cú pháp.

### Minh họa bằng marker vô hại

~~~text
name bình thường: Mai
query dự định: userByName(name: "Mai") { id displayName }

name có ký tự ngữ pháp: Mai" ...)
query ghép: chuỗi tạo ra có thể sai cú pháp hoặc thay cấu trúc
~~~

Không cần thiết kế payload truy cập dữ liệu trái phép để kiểm tra nguyên nhân: **chỉ cần chứng minh input trở thành GraphQL source** thay vì nằm trong giá trị variable.

Lỗi kiểu này có thể có ở cả:

- Frontend tạo document string.
- Backend-for-frontend (BFF) gọi GraphQL upstream.
- Service nhận REST input rồi chuyển thành GraphQL query.
- Scheduled job lấy string từ database làm GraphQL document.
- Query builder nội bộ sử dụng `String.format`, template literals hoặc concatenation với raw input.

**Không phải GraphQL parser tự có lỗi.** Parser chỉ nhận văn bản mà ứng dụng cung cấp; sai lầm nằm ở việc **cho dữ liệu không đáng tin tham gia viết ngữ pháp**.

## 5. Cách đúng: GraphQL variables cho dữ liệu

Tạo query cố định:

~~~graphql
query UserByName($name: String!) {
  userByName(name: $name) {
    id
    displayName
  }
}
~~~

Gửi variables riêng:

~~~json
{
  "name": "Mai"
}
~~~

Hoặc với giá trị chứa dấu nháy, newline hay các ký tự giống cú pháp:

~~~json
{
  "name": "Mai\" { otherField }"
}
~~~

Giá trị `name` vẫn chỉ là **string argument** sau variable coercion; các ký tự `{`, `}`, `"` bên trong nó không được parser **parse lại thành GraphQL selection set**. Resolver nhận một string theo kiểu schema mô tả.

### Tách document và variables ở client

~~~javascript
const GET_USER = [
  "query UserByName($name: String!) {",
  "  userByName(name: $name) {",
  "    id",
  "    displayName",
  "  }",
  "}"
].join("\n");

async function fetchUserByName(graphqlEndpoint, rawUserName) {
  if (typeof rawUserName !== "string" ||
      rawUserName.length < 1 ||
      rawUserName.length > 100) {
    throw new TypeError("Invalid user name");
  }

  const response = await fetch(graphqlEndpoint, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      query: GET_USER,
      operationName: "UserByName",
      variables: { name: rawUserName }
    })
  });

  return response.json();
}
~~~

`graphqlEndpoint` phải là **trusted/configured service URL**, không lấy từ user để tránh SSRF ở BFF. Ví dụ tập trung vào ranh giới GraphQL query; ứng dụng thật phải xử lý HTTP errors, GraphQL errors, authentication, response validation, timeouts và network policy.

## 6. Variables không phải phép escape của SQL, HTML hoặc shell

GraphQL variables làm một việc cụ thể: **tách giá trị khỏi ngôn ngữ GraphQL source**. Một resolver có thể tiếp tục dùng sai giá trị:

~~~javascript
// SAI: biến đã được GraphQL validate là String,
// nhưng vẫn bị nối vào ngữ pháp SQL.
async function userByNameResolver(_, args, context) {
  const sql =
    "SELECT id, display_name FROM users WHERE name = '" +
    args.name + "'";

  return context.db.query(sql);
}
~~~

Ở đây GraphQL layer **không bị query injection** nữa, nhưng SQL layer lại có **SQL injection**. Thay bằng SQL parameterization:

~~~javascript
async function userByNameResolver(_, args, context) {
  // Ví dụ API dùng placeholder $1 (PostgreSQL).
  const result = await context.db.query(
    "SELECT id, display_name FROM users " +
    "WHERE tenant_id = $1 AND name = $2",
    [context.auth.tenantId, args.name]
  );

  return result.rows[0] ?? null;
}
~~~

**Ví dụ chưa hoàn chỉnh về quyền:** cần bảo đảm `context.auth` đã được xác thực, tenant scope thực sự có trong query và các field trả về được cấp quyền. Parameterization bảo vệ SQL grammar nhưng không tự chứng minh user có quyền xem bản ghi.

## 7. Kiểu `String`, `ID`, input objects và enum có vai trò gì?

GraphQL schema giới hạn các giá trị mà một field chấp nhận:

~~~graphql
enum InvoiceOrder {
  NEWEST
  OLDEST
}

input InvoiceFilterInput {
  customerId: ID
  status: String
  createdAfter: String
}

type Query {
  invoice(id: ID!): Invoice
  invoices(
    filter: InvoiceFilterInput
    order: InvoiceOrder = NEWEST
    first: Int = 20
  ): InvoiceConnection!
}
~~~

Lợi ích:

- `ID!` từ chối missing/null tại vị trí bắt buộc.
- `InvoiceOrder` chỉ nhận một tập enum mà schema công bố.
- Input object có những fields được định nghĩa, không phải arbitrary object.
- `Int` có type constraints, nhưng **chưa tự áp đặt giới hạn nghiệp vụ như 1–100**.
- `String` chấp nhận nhiều nội dung; **không tự kiểm regex length, path safety hoặc SQL grammar của resolver**.

### Schema validation không thay authorization

Giá trị `customerId: "customer-of-tenant-B"` vẫn có thể hợp lệ về **kiểu ID**, nhưng cần bị từ chối nếu principal không được phép truy cập customer thuộc tenant B. Data types và quyền của resource là **hai ranh giới**.

## 8. Dữ liệu động không dùng được làm field name qua variables

Ví dụ ý tưởng sai:

~~~graphql
# SAI cú pháp: variable không thay thế field name.
query Dynamic($field: String!) {
  invoice(id: "inv-1") {
    $field
  }
}
~~~

Khi UI cho user chọn một trong số fields `id`, `number`, `total`, không nên dùng raw text để tạo selection set:

~~~javascript
// Không an toàn nếu rawField là input chưa kiểm.
const query = "query { invoice(id: $id) { " + rawField + " } }";
~~~

Các phương án tốt hơn:

1. **Query cố định** lấy các fields mà application thực sự cần, không cần dynamic field.
2. **Các query variants do server/client code sở hữu**, chọn thông qua enum.
3. Nếu bắt buộc sinh query tự động, sử dụng **allowlist field identifiers**, AST builder và schema validation; không đưa raw tokens vào document.

### Ánh xạ enum sang document đã duyệt

~~~javascript
const INVOICE_QUERY_BY_VIEW = Object.freeze({
  compact:
    "query Compact($id: ID!) { invoice(id: $id) { id number } }",
  detailed:
    "query Detailed($id: ID!) { " +
    "invoice(id: $id) { id number total } }"
});

function approvedInvoiceDocument(rawView) {
  if (typeof rawView !== "string" ||
      !Object.prototype.hasOwnProperty.call(
        INVOICE_QUERY_BY_VIEW, rawView
      )) {
    throw new TypeError("Unsupported invoice view");
  }
  return INVOICE_QUERY_BY_VIEW[rawView];
}
~~~

Truyền `id` qua `variables` ở cả hai variants. Cách này không tạo source từ tên field do user gửi. Object own-property check tránh nhầm những keys kế thừa như `constructor` với một biến thể hợp lệ.

## 9. Không tự escape GraphQL string bằng thay thế dấu nháy

Một cách vá lỗi thường thấy:

~~~javascript
// Chưa đúng hướng: tự escape rồi tiếp tục nối query source.
const quoted = raw.replaceAll('"', '\\"');
const query = 'query { userByName(name: "' + quoted +
              '") { id } }';
~~~

Vấn đề:

- GraphQL string syntax còn có backslash, Unicode escapes và quy tắc khác; thay riêng dấu quote không xác định đầy đủ grammar.
- Một dữ liệu có backslash trước quote có thể bị xử lý khác dự định tùy thứ tự escape.
- Cách thức escape khác giữa GraphQL source và JSON transport.
- Code dễ bị refactor để nối cùng giá trị vào vị trí **field name/directive/fragment** mà string escape không phù hợp.
- Một layer khác có thể decode hoặc parse lại chuỗi sau validation.

**Cách đúng:** gửi giá trị qua GraphQL variables. Nếu application tự tạo query AST vì lý do đặc biệt, sử dụng API của thư viện GraphQL chính thức và printer phù hợp, không tự tạo literal string từ dữ liệu không tin cậy.

## 10. Một document có nhiều operations và `operationName`

GraphQL document có thể chứa nhiều operation definitions:

~~~graphql
query MySummary {
  currentUser { id }
}

query MyInvoices {
  invoices(first: 10) {
    edges { node { id number } }
  }
}
~~~

Khi document chứa nhiều operations và không chỉ rõ operation để thực thi, GraphQL executor thường trả lỗi yêu cầu `operationName`; nó không tự có nghĩa “thực thi mọi operations”. Trong giao thức GraphQL over HTTP, `operationName` chọn operation trong document, **không phải một string sẽ được parse thành GraphQL source**.

Tuy vậy, nếu một BFF cho user chọn operation name rồi tự nối/chọn một document không được duyệt, cần thiết kế **operation allowlist/authorization**. Với các operations nhạy cảm, không để một role chỉ được gọi query `MySummary` thực hiện mutation chỉ vì schema công bố nó.

**Đừng nhầm:** HTTP batching nhiều request GraphQL trong một JSON array là một cơ chế khác với một document có nhiều operation definitions. Batching phải có quota riêng nếu server/gateway hỗ trợ.

## 11. Alias: gọi cùng field nhiều lần và khuếch đại công việc

GraphQL aliases cho phép đổi tên field trong response và gọi cùng field với arguments khác nhau:

~~~graphql
query CompareInvoices {
  first: invoice(id: "inv-1") {
    id
    total
  }
  second: invoice(id: "inv-2") {
    id
    total
  }
}
~~~

Đây là **GraphQL hợp lệ**, không tự là query injection. Nhưng một request có hàng trăm aliases có thể làm resolver chạy nhiều lần, dẫn tới nhiều database calls hoặc network requests nếu không có batching/caching phù hợp.

| Hiện tượng | Nguy cơ | Phòng vệ |
|---|---|---|
| Nhiều aliases cùng root field | Tăng số resolver executions | Query complexity, alias/root-field limits |
| Aliases tới nhiều object IDs | Bypass một số per-HTTP-request limits | Tính quota theo operations/resolver work |
| Tên alias rất dài | Response keys lớn | Document bytes, alias name/response budget |
| Cùng alias ở nơi khác nhau | Có thể gây validation conflict | Dùng GraphQL validation chuẩn, không tự parse lỏng |
| Aliases che tên field | Audit chỉ nhìn response key có thể nhầm | Log field identity từ schema/AST, không chỉ alias |

Một middleware chỉ đếm **một HTTP request** nhưng không tính số field resolutions có thể bỏ sót chi phí thực. Limit nên dựa vào **query AST đã validate** và số lần gọi downstream được dự đoán hoặc đo.

## 12. Fragments và recursive-looking query structures

GraphQL fragments giúp tái sử dụng selection sets:

~~~graphql
fragment InvoiceFields on Invoice {
  id
  number
  total
}

query InvoiceDetail($id: ID!) {
  invoice(id: $id) {
    ...InvoiceFields
  }
}
~~~

Theo validation rules GraphQL, **fragment cycles** không được phép. Ví dụ một fragment tham chiếu chính nó, trực tiếp hoặc qua các fragments khác, phải bị GraphQL validator từ chối.

Vì vậy không nên nói chung rằng “GraphQL cho phép fragment recursion vô hạn”. Tình huống gây tải thực tế thường đến từ **selection sets lồng rất sâu**, fan-out qua list fields và việc fragments/aliases được dùng nhiều lần, trong khi request vẫn hợp lệ.

### Nested query có thể làm tăng chi phí

~~~graphql
query NestedData {
  viewer {
    teams {
      members {
        projects {
          contributors {
            id
          }
        }
      }
    }
  }
}
~~~

Nếu mỗi tầng trả một danh sách, số nodes/resolver work có thể tăng rất mạnh. **Depth limit** có ích nhưng không đủ: một query nông vẫn có thể lấy rất nhiều bản ghi nếu mỗi list field không có pagination/cost restrictions.

## 13. Directives và variables

Các directives có thể thay đổi việc chọn fields:

~~~graphql
query MyProfile($showEmail: Boolean!) {
  viewer {
    id
    displayName
    email @include(if: $showEmail)
  }
}
~~~

`$showEmail` là Boolean variable, giúp client lựa chọn có đưa field vào response hay không. Nó **không quyết định quyền truy cập**.

Resolver của `email` vẫn phải kiểm liệu principal có được xem email của object đó hay không. Nếu client đổi `showEmail` từ `false` sang `true` mà lấy được dữ liệu ngoài quyền, đó là **field-level authorization flaw**, không phải variable injection.

### Custom directives

Ứng dụng có thể định nghĩa `@auth`, `@cost`, `@cacheControl` hoặc directives tùy chỉnh khác. Việc một directive xuất hiện trong schema **không chứng minh middleware thực sự thi hành đúng**. Cần kiểm implementation, thứ tự middleware và mọi resolver paths.

Không cho user truyền một chuỗi “directive name” để backend nội suy raw vào query source; nếu cần biến thể, chọn từ danh mục server-controlled documents.

## 14. Introspection không đồng nghĩa query injection

GraphQL cung cấp những meta-fields như `__schema` và `__type` để khám phá schema nếu server cho phép:

~~~graphql
query SchemaOverview {
  __schema {
    queryType {
      name
    }
  }
}
~~~

Introspection có thể cung cấp tên types, fields và arguments, giúp phát triển client và debugging. Trong một số threat models, công khai toàn bộ schema cũng giúp người chưa được phép khám phá các operations nhạy cảm.

Phân biệt:

- **Introspection là một tính năng của GraphQL**, không tự là lỗ hổng.
- **Tắt introspection** có thể thu hẹp thông tin công bố ở API production, nhưng không thay authorization ở resolvers.
- **Persisted operation allowlist** có thể hạn chế những documents được thực thi hiệu quả hơn việc chỉ ẩn schema.
- Schema vẫn có thể được suy ra qua behavior, errors hoặc client bundles; không xem “ẩn introspection” như hệ thống quyền.

Nếu công cụ phát triển cần introspection, có thể chỉ mở theo môi trường, principal hoặc operation policy. Cần bảo đảm staging/debug endpoints không vô tình có quyền production data.

## 15. HTTP GraphQL transport: query, variables và operationName

Một GraphQL-over-HTTP request thường có dạng:

~~~http
POST /graphql HTTP/1.1
Content-Type: application/json

{"query":"query User($id: ID!) { user(id: $id) { id } }",
 "variables":{"id":"user-42"},
 "operationName":"User"}
~~~

Trong JSON:

- `query` là **GraphQL document string**: được parse theo GraphQL grammar.
- `variables` là **một map giá trị**: không được nối lại vào `query`.
- `operationName` là tên operation được chọn từ document đã có.

Các servers có thể hỗ trợ GET cho query operations, POST, multipart requests, Automatic Persisted Queries (APQ), streaming/subscriptions hoặc HTTP batching, tùy framework/configuration. **Không suy ra mọi server đều hỗ trợ cùng transport extensions.**

### Các giới hạn bắt đầu từ HTTP layer

1. Giới hạn request body/query string bytes trước parse.
2. Chỉ chấp nhận content types và method combinations theo API contract.
3. Kiểm JSON shape, số lượng keys, kích thước `variables` và batch items.
4. Parse GraphQL document rồi validate theo schema và custom rules.
5. Rate limit theo principal/API key/tenant và tổng chi phí.
6. Với mutations nhạy cảm qua cookie-authenticated browser clients, triển khai chính sách **CSRF/CORS/content type** phù hợp, không cho GET vô tình thay đổi trạng thái.

Kiểm transport không thay field-level authorization hay variable handling.

## 16. Resolver là trust boundary mới: SQL injection

Giả sử schema định nghĩa:

~~~graphql
type Query {
  searchCustomers(name: String!): [Customer!]!
}
~~~

Client dùng variables đúng:

~~~graphql
query Search($name: String!) {
  searchCustomers(name: $name) {
    id
    displayName
  }
}
~~~

Nhưng resolver lại nối giá trị vào SQL:

~~~javascript
// SAI: GraphQL variable không tự bảo vệ SQL grammar.
async function searchCustomers(_, { name }, ctx) {
  return ctx.db.query(
    "SELECT id, display_name FROM customers " +
    "WHERE name LIKE '%" + name + "%'"
  );
}
~~~

Sửa bằng parameter binding và kiểm scope:

~~~javascript
function escapeLikeLiteral(value) {
  // PostgreSQL LIKE: ký tự escape được quy ước là dấu !.
  return value
    .replaceAll("!", "!!")
    .replaceAll("%", "!%")
    .replaceAll("_", "!_");
}

async function searchCustomers(_, { name }, ctx) {
  if (typeof name !== "string" ||
      name.length < 1 ||
      name.length > 100) {
    throw new Error("Invalid name");
  }
  const pattern = "%" + escapeLikeLiteral(name) + "%";

  const result = await ctx.db.query(
    "SELECT id, display_name FROM customers " +
    "WHERE tenant_id = $1 AND name LIKE $2 ESCAPE '!'",
    [ctx.auth.tenantId, pattern]
  );

  return result.rows;
}
~~~

Ở ví dụ PostgreSQL-style, **SQL parameterization** tách `name` khỏi SQL source. Quy ước `ESCAPE '!'` và escape các ký tự `!`, `%`, `_` giải quyết **LIKE wildcard semantics** khi sản phẩm yêu cầu tìm chuỗi literal. Đây là hai mục tiêu khác nhau: parameterization ngăn SQL injection; LIKE-escaping đảm bảo chuỗi nhập không tự mở rộng pattern matching. Cần xác nhận quoting/collation/driver behavior với DB thật, giới hạn số results và authorization.

## 17. Resolver → NoSQL/operator injection

GraphQL input objects có schema typed nhưng resolver vẫn có thể tạo một query object không an toàn nếu nó trộn input chưa tin cậy vào cấu trúc operators.

Ví dụ phản mẫu:

~~~javascript
// SAI: client-supplied filter object điều khiển cả Mongo query structure.
async function searchOrders(_, { rawFilter }, ctx) {
  return ctx.orders.find(rawFilter).toArray();
}
~~~

Nếu schema cho `rawFilter` là JSON scalar bất kỳ, client có thể điều khiển operator names và nested query structure mà developer không dự định. Dù JSON scalar đi qua GraphQL variables, **Mongo/NoSQL grammar** vẫn là trust boundary khác.

Thiết kế hẹp:

~~~graphql
enum OrderStatus {
  PENDING
  PAID
  CANCELLED
}

input OrderFilter {
  status: OrderStatus
  customerId: ID
}

type Query {
  orders(filter: OrderFilter, first: Int = 20): [Order!]!
}
~~~

~~~javascript
async function orders(_, { filter, first }, ctx) {
  if (!Number.isInteger(first) || first < 1 || first > 100) {
    throw new Error("Invalid page size");
  }

  const selector = {
    tenantId: ctx.auth.tenantId
  };

  if (filter?.status !== undefined &&
      filter?.status !== null) {
    selector.status = filter.status;
  }

  if (filter?.customerId !== undefined &&
      filter?.customerId !== null) {
    // Authorization cho object referenced là trách nhiệm riêng.
    selector.customerId = filter.customerId;
  }

  return ctx.orders
    .find(selector)
    .limit(first)
    .toArray();
}
~~~

**Phải giới hạn quyền dữ liệu**: tenant scope phải được enforced ở data layer, không lấy tenantId raw từ client; kiểm customerId có thuộc phạm vi caller được quyền. Không truyền nguyên user JSON object vào `find` hoặc filter/sort nếu schema không cấp quyền chọn operators.

## 18. Resolver → OS command, filesystem hoặc URL

Một mutation có thể nhận ID của tài liệu để xuất PDF:

~~~graphql
type Mutation {
  exportDocument(documentId: ID!): ExportJob!
}
~~~

Giá trị `documentId` được GraphQL coercion thành input có kiểu ID; nhưng lỗi xuất hiện nếu resolver gọi:

~~~javascript
// SAI: user-controlled argument bị nối vào shell command string.
exec("convert " + documentId + " output.pdf", callback);
~~~

Thiết kế đúng:

~~~text
documentId
  -> kiểm principal và tenant
  -> lookup server-managed storage object
  -> chọn operation enum và executable cố định
  -> truyền authorized storage path qua argv array
  -> giới hạn CPU/RAM/time/output
  -> trả exportJobId đã được cấp quyền
~~~

Nếu GraphQL resolver dùng argument làm URL để fetch, phải có **SSRF protection** (scheme/host/DNS/redirect/egress). Nếu argument là filesystem path, phải chống traversal/symlink/TOCTOU. Nếu argument đi vào template/HTML, cần encoding hoặc engine sandbox theo ngữ cảnh. **GraphQL variable không phải “sanitize tất cả”.**

## 19. Resolver → search engine, LDAP, XPath và expression DSL

GraphQL thường chỉ là lớp giao tiếp phía trước một hệ thống tìm kiếm khác:

~~~text
GraphQL String argument
  -> Elasticsearch/Lucene query syntax
  -> LDAP filter expression
  -> XPath/XQuery expression
  -> SQL/HQL
  -> regex engine
  -> template/expression language
~~~

Ví dụ:

~~~graphql
query Lookup($expr: String!) {
  search(text: $expr) {
    id
  }
}
~~~

Ở GraphQL layer, `$expr` được xử lý như string. Nhưng nếu resolver xây **Lucene `query_string`** từ nó trong một use case chỉ cho literal search, các ký tự như `:`, `(`, `)`, `*` có thể mang ý nghĩa của search DSL. Tương tự, `String` không thể ngăn LDAP filter hoặc XPath expression injection nếu app nối chuỗi.

Hướng thiết kế:

1. Định nghĩa **typed input structure** cho những operations thực sự được hỗ trợ.
2. Dùng **parameter/bind variables** ở DB/XPath khi engine hỗ trợ.
3. Dùng builder/API cấu trúc thay vì raw expression strings.
4. Với dynamic identifiers/field choices, ánh xạ sang exact allowlist.
5. Chọn literal/match query API nếu user chỉ muốn nhập từ khóa, không cần DSL.
6. Đặt complexity/length/time budgets tại **cả** GraphQL và downstream parser.

Không được đánh đồng “GraphQL parse/validate thành công” với “mọi cú pháp hậu trường đều an toàn”.

## 20. Authentication và context trong GraphQL resolver

Tại request boundary, server xác thực session/API token và tạo một `context` đáng tin:

~~~javascript
async function createContext(request, services) {
  const principal = await services.auth.authenticate(request);
  if (!principal) {
    throw new Error("Unauthenticated");
  }

  return {
    auth: {
      userId: principal.userId,
      tenantId: principal.tenantId,
      roles: principal.roles
    },
    db: services.db,
    loaders: services.loadersFor(principal)
  };
}
~~~

Ví dụ là interface kiến trúc; `authenticate` và `loadersFor` phải triển khai đúng trong ứng dụng. **Không xây context bằng cách tin header `X-User-Id` hoặc `tenantId` từ request mà không xác thực**.

Mọi resolver nhạy cảm phải kiểm:

- Principal là ai và có đủ quyền cho operation không?
- Object được tham chiếu thuộc tenant/tổ chức nào?
- Caller có quyền đọc **field cụ thể** (không chỉ object) không?
- Có quyền thực hiện **mutation** trên object trạng thái hiện tại không?
- Các downstream services/data loaders có giữ nguyên user/tenant scope không?

Schema có thể cho field `salary` hoặc `adminNotes` tồn tại để một số roles dùng. Không vì field có mặt trong schema mà mọi người đều có quyền xem nó.

## 21. Object-level và field-level authorization

Một GraphQL query có thể đọc nhiều objects lồng nhau:

~~~graphql
query CustomerDetails($id: ID!) {
  customer(id: $id) {
    id
    displayName
    invoices {
      id
      total
    }
  }
}
~~~

Nếu resolver `customer` kiểm đúng quyền của customer, nhưng resolver `Customer.invoices` tự tải tất cả invoice records không có tenant condition, dữ liệu vẫn có thể rò rỉ **qua field con**. Ngược lại, `invoices` có thể kiểm tenant nhưng field `invoice.paymentDetails` có quyền nhạy cảm hơn.

### Quy tắc

- **Root resolver** kiểm caller được chọn object/operation tương ứng.
- **Nested resolver** bảo vệ field/resource do chính nó trả về.
- **Service/data layer** thực thi tenant scope cho mọi query, không dựa vào frontend ẩn field.
- Dùng **policy nhất quán** cho cùng resource qua nhiều đường truy cập (trực tiếp, nested, search, node lookup, mutation).
- Không coi GraphQL non-null type `String!` là cam kết quyền truy cập; nó chỉ là ràng buộc nullability của dữ liệu/schema.

### Ví dụ theo kiểu server-side access check

~~~javascript
const resolvers = {
  Query: {
    invoice: async (_, { id }, ctx) => {
      return ctx.services.invoices.findVisible({
        principal: ctx.auth,
        invoiceId: id
      });
    }
  },
  Invoice: {
    paymentDetails: async (invoice, _, ctx) => {
      await ctx.services.authz.requirePermission({
        principal: ctx.auth,
        resource: invoice,
        action: "invoice.paymentDetails.read"
      });
      return ctx.services.payments.getApprovedDetails(invoice.id);
    }
  }
};
~~~

Đây là kiến trúc minh họa; các service được nêu phải bảo đảm **đúng scope và không tin `invoice.id` như giấy phép tự thân**. Việc GraphQL client có thể hỏi tới field `paymentDetails` không chứng minh caller được quyền nhận field đó.

## 22. IDOR/BOLA qua GraphQL node IDs và nested paths

GraphQL schema hay dùng `ID` để tham chiếu objects:

~~~graphql
query LoadInvoice($id: ID!) {
  invoice(id: $id) {
    id
    total
  }
}
~~~

Một user có thể thử ID thuộc tenant khác. Đây là vấn đề **Broken Object Level Authorization (BOLA)/IDOR** nếu resolver chỉ làm `findById(id)` rồi trả object.

Những lỗi thường gặp:

1. Kiểm UUID/ID format rồi tưởng ID đủ khó đoán để cấp quyền.
2. Một top-level query có tenant filter, nhưng `node(id: ...)` hoặc nested resolver lại quên.
3. Field trên object đã cache được dùng lại giữa principals với quyền khác.
4. Mutation cho `customerId` hoặc `invoiceId` từ variables mà không kiểm ownership.
5. Một batch query kiểm quyền ở request đầu nhưng không kiểm từng object.

### Giải pháp

Query dữ liệu với `tenantId`/policy được suy ra từ **authenticated context**, không lấy tenant ID tùy ý từ variable. Khi trả bản ghi không được xem, tùy policy có thể dùng `null`, `403`-style GraphQL error hoặc masked not-found; cần tránh tạo existence oracle ngoài quyền.

**Format validation**, **query parameterization** và **GraphQL variables** không thay **object authorization**.

## 23. Query depth và field complexity

GraphQL cho phép một request chứa các fields lồng nhau. Nếu mỗi field là một database call, một truy vấn sâu hoặc nhiều nhánh có thể gây latency lớn.

Ví dụ:

~~~graphql
query {
  viewer {
    organizations {
      teams {
        members {
          projects {
            issues {
              id
            }
          }
        }
      }
    }
  }
}
~~~

Một **depth limit** giới hạn độ sâu của các field paths. Nhưng:

- Depth 3 với lists 1.000 × 1.000 có thể đắt hơn depth 8 với các fields đơn.
- Aliases có thể nhân số resolver invocations.
- Fragments phải được **expanded/analyzed theo AST và validation rules**, không đếm text tokens đơn thuần.
- Một custom resolver gọi remote API hoặc thực hiện report generation có chi phí không tỷ lệ thuận với số GraphQL fields.

Do đó cần **query complexity** dựa trên schema và fan-out estimates, thay vì chỉ depth.

### Công thức tư duy, không phải chuẩn bắt buộc

\[
\mathrm{EstimatedCost}(Q)=
\sum_{\mathrm{field}\ f \in Q}
\mathrm{BaseCost}(f)\times
\mathrm{EstimatedMultiplicity}(f)
\]

Những `BaseCost`/`EstimatedMultiplicity` phải dựa vào resolver thực tế và pagination arguments. Một hệ thống có thể sử dụng thư viện depth/cost analyzer tích hợp với GraphQL validation phase, nhưng **phải test trên chính schema và runtime**, nhất là fragments, aliases và deferred/streamed operations nếu hỗ trợ.

### Giới hạn ở nhiều lớp

| Lớp | Ngân sách ví dụ | Mục tiêu |
|---|---|---|
| HTTP body/query source | 16 KiB | Chặn document rất lớn trước parse |
| Variable JSON bytes | 32 KiB | Chặn dữ liệu đính kèm quá lớn |
| Depth | 8–12 theo schema | Giảm nested traversal |
| Aliases | 20–50 theo policy | Tránh field fan-out từ aliases |
| Complexity score | Ngưỡng đo theo schema | Tính chi phí thực thi dự đoán |
| Page size | 1–100 | Giới hạn list fan-out |
| Request timeout | Theo SLA/job tier | Không chạy vô hạn |
| Batch size | 1–10 nếu hỗ trợ | Chặn “một HTTP request” chứa nhiều operations |
| Response bytes | Giới hạn theo endpoint | Giảm serialize/network/memory |

**Các con số là minh họa**; không phải chuẩn chung cho mọi GraphQL server. Chọn từ workload đo được và threat model cụ thể.

## 24. Pagination và resolver-level resource limits

GraphQL schema có thể cho phép:

~~~graphql
type Query {
  invoices(first: Int = 20, after: String): InvoiceConnection!
}
~~~

Sai lầm:

~~~javascript
// SAI: first có type Int nhưng không có max range.
const invoices = await ctx.db.invoices.findMany({
  take: args.first
});
~~~

GraphQL `Int` biểu diễn một số nguyên trong miền quy định của scalar, nhưng **không tự hạn chế giá trị `first` thành 1–100**. Một số cực lớn hoặc âm có thể gây lỗi/query behavior bất ngờ tùy ORM.

~~~javascript
function parsePageSize(rawFirst) {
  if (!Number.isInteger(rawFirst) ||
      rawFirst < 1 ||
      rawFirst > 100) {
    throw new TypeError("Invalid page size");
  }
  return rawFirst;
}

async function listInvoices(_, { first = 20, after }, ctx) {
  const pageSize = parsePageSize(first);

  return ctx.services.invoices.listVisible({
    tenantId: ctx.auth.tenantId,
    principal: ctx.auth,
    pageSize,
    cursor: after
  });
}
~~~

`after` là cursor: cần kiểm length, format, signature/opaque semantics và quyền theo resource. Cursor không tự là giấy phép xem records của tenant khác. **Giới hạn được thực thi trong data query**, không tải mọi record rồi `slice(0, 100)` ở memory.

### Không nhầm pagination với cost limit

Một query chỉ lấy `first: 20` ở từng tầng lồng nhau vẫn có thể tạo ra số kết quả rất lớn. Query-cost calculation nên tính **multiplicative fan-out** nếu các list fields có thể xuất hiện nhiều cấp.

## 25. Batching, aliases và rate-limit bypass

Giả sử gateway giới hạn **100 HTTP requests/phút**. Nếu API hỗ trợ HTTP batch mà mỗi request chứa 50 GraphQL operations, hoặc một query có 100 aliases gọi cùng một downstream action, thì giới hạn theo HTTP request **không còn phản ánh số công việc thực**.

Các tầng quota:

1. Số HTTP requests theo user/API key/IP.
2. Số operations trong một HTTP batch.
3. Tổng query complexity/aliases trong **toàn batch**, không chỉ từng operation.
4. Số resolver calls tới downstream dịch vụ đắt tiền.
5. Số database queries, scanned rows hoặc HTTP fan-out.
6. Mutation idempotency, rate limit và anti-abuse per action.
7. CPU/timeouts/concurrency/response bytes.

**GraphQL document nhiều operations** thường chỉ thực thi operation được chọn; còn **HTTP batching** thường thực thi từng mục trong batch khi server hỗ trợ. Hai trường hợp phải được kiểm và tính quota riêng.

### Mutation không an toàn chỉ vì request hợp lệ

Một mutation `sendOtp(phone: String!)` có thể cần rate limiting **mỗi số điện thoại, principal và action**, kể cả khi query được parameterize và có một operation hợp lệ. GraphQL injection defense không thay anti-abuse cho business operations.

## 26. Persisted operations: giới hạn documents được chạy

Với production apps có bộ operations đã biết, **persisted operations** là một lựa chọn thu hẹp bề mặt:

~~~text
Client gửi operation ID/hash được duyệt
  -> server lookup trong registry đã quản lý
  -> kiểm caller được phép gọi operation
  -> biến variables được kiểm theo schema
  -> thực thi document do server sở hữu
~~~

Lợi ích:

- Client không cần gửi raw document để thực thi ở production.
- Dễ kiểm soát danh sách operations/field shapes được triển khai.
- Có thể tính/đánh giá complexity cho từng document lúc publish.
- Giảm khả năng một BFF tùy tiện nội suy raw input thành query source.
- Dễ đo telemetry/monitoring theo operation ID thay vì log toàn source.

### Persisted operation allowlist khác Automatic Persisted Queries (APQ)

Một số APQ implementations dùng hash để tra cache và có **fallback gửi query text đầy đủ khi cache miss**. Cơ chế đó giúp hiệu năng/network nhưng **không tự là operation allowlist bảo mật** nếu server vẫn chấp nhận đăng ký/thực thi arbitrary queries từ client.

Để tạo policy allowlist thực sự:

1. Registry phải được kiểm duyệt/deploy từ source tin cậy.
2. Production endpoint phải từ chối documents không nằm trong danh mục được cấp phép.
3. Chỉ người có quyền mới được cập nhật registry.
4. Có versioning, rollback và authz theo role/operation khi cần.
5. Variables vẫn được validate; resolver authz/cost limits vẫn hoạt động.

Một hash **không phải chứng chỉ an toàn**. Nó chỉ tham chiếu một document; quyền và nội dung document phải được kiểm bởi hệ thống.

## 27. Query source hashing và không tin client-supplied hash

Giả sử server lưu:

~~~json
{
  "sha256": "server-approved-hash",
  "operationName": "GetInvoice",
  "documentVersion": 3
}
~~~

`server-approved-hash` ở đây là tên minh họa, không phải SHA-256 thật. Trong hệ thống thật, nếu dùng hash:

- Dùng chuẩn hash/canonical serialization mà client và server thống nhất.
- Server so sánh với **entry có tồn tại trong approved registry**, không chỉ kiểm chuỗi hash đúng format.
- Đừng để client gửi arbitrary hash kèm arbitrary query rồi server tin rằng query đã được duyệt.
- Với hash + raw document, xác minh hash của document và **vẫn kiểm document có được phép**.
- Có chính sách chống collisions/registry poisoning và giới hạn cache entries.

Vì semantic policy nằm ở danh sách operations được cấp phép, việc đoán hoặc tạo được một SHA-256 string không phải yếu tố cấp quyền.

## 28. DataLoader, cache và tenant isolation

GraphQL thường sử dụng DataLoader hoặc batching caches để tránh vấn đề N+1 queries. Ví dụ `Invoice.customer` được resolve ở nhiều nodes; một loader có thể gộp các customer IDs thành một query.

Những nguy cơ:

- Loader cache **dùng chung giữa requests** có thể trả dữ liệu của principal/tenant khác.
- Cache key chỉ là `customerId` khi resource IDs không global-unique hoặc policy phụ thuộc user.
- Resolver kiểm quyền ở lần load đầu, nhưng lần sau lấy object từ cache rồi bỏ qua field authorization.
- Batching query có `WHERE id IN (...) ` nhưng quên `tenant_id = ...`.
- Dữ liệu trong cache được coi là trusted input cho downstream SQL/search.

### Thiết kế gợi ý

~~~javascript
function createRequestLoaders({ auth, db, DataLoader }) {
  return {
    customerById: new DataLoader(async (ids) => {
      const rows = await db.customers.findMany({
        where: {
          tenantId: auth.tenantId,
          id: { in: [...ids] }
        }
      });

      const byId = new Map(rows.map((row) => [row.id, row]));
      return ids.map((id) => byId.get(id) ?? null);
    })
  };
}
~~~

`DataLoader` là thư viện/API được inject, không phải global. **Mỗi request/principal** nên có loaders phù hợp; `auth` phải được xác thực từ token/session. Khi field có yêu cầu quyền chi tiết hơn `tenantId`, loader/service cũng phải áp dụng đúng. Query code ở ví dụ là pseudocode ORM-style và phải sửa cho driver thực tế.

## 29. Federation và BFF: GraphQL injection ở service-to-service boundary

Một hệ thống có thể có GraphQL gateway trước nhiều subgraphs/microservices:

~~~text
Browser/REST client
  -> BFF/GraphQL gateway
  -> federated subgraph
  -> resolver
  -> database / search / REST service
~~~

Những câu hỏi phải trả lời:

1. Gateway có tin `query`/variables từ client hay tự build document bằng interpolation?
2. Có áp dụng **auth và complexity policy trước execution/query planning** không?
3. Subgraph có thực thi field-level authorization, hay chỉ tin “gateway đã kiểm”?
4. Context user/tenant có được chuyển tiếp bằng cơ chế xác thực giữa services thay vì raw headers giả mạo không?
5. External services nhận values qua typed parameters, không nhận raw SQL/query DSL?
6. Có giới hạn network fan-out, retries, deadlines và aggregate error/response size không?

Một operation đã được gateway cho phép vẫn có thể gọi resolver trong subgraph **vượt quyền** nếu mỗi service không bảo vệ object/field tương ứng. Ngược lại, việc subgraph nhận query được gateway tạo ra không chứng minh query string an toàn nếu gateway đã nối dữ liệu từ REST input.

## 30. Lỗi GraphQL và bảo vệ thông tin

GraphQL responses có thể chứa `data`, `errors`, thậm chí partial data tùy lỗi resolver:

~~~json
{
  "data": {
    "invoice": null
  },
  "errors": [
    {
      "message": "Not authorized",
      "path": ["invoice"]
    }
  ]
}
~~~

Trong ứng dụng thật, error formatter nên:

- Không trả SQL query text, database credentials, tokens, stack traces, local paths hoặc nội bộ subgraph URLs.
- Không để lỗi validation với raw user input trở thành **XSS** khi UI hiển thị.
- Không tự tiết lộ object tồn tại qua thông điệp quá chi tiết nếu caller không có quyền.
- Ghi correlation ID và operation ID có thể quan sát được.
- Giới hạn số errors và dung lượng response khi một query gây nhiều failures.
- Phân biệt GraphQL validation errors, authz errors, downstream failures, timeout/cost limit theo chính sách.

Không dùng GraphQL errors để thay **resource-level authorization**; resolver phải ngăn truy cập dữ liệu trước khi tạo response.

## 31. Node.js/graphql-js: parse, validate và execute với variables

Ví dụ `graphql-js` thể hiện tách **document source** và **variable values**:

~~~javascript
import {
  buildSchema,
  graphql
} from "graphql";

const schema = buildSchema([
  "type Query {",
  "  greeting(name: String!): String!",
  "}"
].join("\n"));

const source = [
  "query Greet($name: String!) {",
  "  greeting(name: $name)",
  "}"
].join("\n");

const rootValue = {
  greeting: ({ name }) => "Xin chào, " + name
};

async function greetUser(rawName) {
  if (typeof rawName !== "string" ||
      rawName.length === 0 ||
      rawName.length > 100) {
    throw new TypeError("Invalid name");
  }

  return graphql({
    schema,
    source,
    rootValue,
    variableValues: { name: rawName },
    operationName: "Greet"
  });
}
~~~

Trong ví dụ, `greeting` là một field trả về string, không cần DB nên không có SQL query. GraphQL library sẽ parse/validate `source`, coerce `name` theo variable definition và gọi resolver. Giá trị user **không được nối vào source**.

### Đừng hiểu ví dụ là production GraphQL server hoàn chỉnh

- `graphql` convenience function không tự áp dụng một policy depth/cost/alias/operation allowlist tùy ứng dụng.
- Trong server thực, `contextValue` phải chứa authenticated principal và services đã được cấp quyền.
- Nếu cần custom validation rules, có thể dùng pipeline `parse` → `validate` với GraphQL specified rules và custom rules → `execute` theo framework/API đang dùng. **Không bỏ GraphQL specified validation rules** khi tự thêm custom policy.
- Parse/validate/execute phải có request size limits và execution budget thích hợp.
- Response của `graphql` cần kiểm `errors`/partial data, không chỉ xem `data`.

## 32. Query parsing và AST là nơi kiểm cấu trúc, không phải regex text

Một GraphQL document có thể dùng whitespace, comments, aliases, fragments và named operations. Nếu muốn giới hạn field names/depth, **đừng quét query source bằng regex**:

~~~javascript
// KHÔNG NÊN dùng để kiểm "không truy vấn secretField".
if (source.includes("secretField")) {
  throw new Error("Forbidden query");
}
~~~

Lý do:

- Comment hoặc string literal có thể chứa từ cần tìm mà không phải field.
- Field có alias nên response key không giống schema field name.
- Fragments làm selection sets không xuất hiện trực tiếp tại field đang nhìn.
- Một field có thể xuất hiện với namespace/type condition khác.
- Ngữ pháp thay đổi qua directives và extensions.

Tốt hơn:

1. Sử dụng GraphQL parser chính thức để tạo **AST**.
2. Chạy **schema validation** (không bỏ các rules chuẩn).
3. Chạy custom complexity/allowlist validation dựa vào AST và **schema field definitions**, không dựa vào response aliases.
4. Tính aliases/fragments **có xét GraphQL field merging và fragment spreads**.
5. Giới hạn query bytes/tokens và thời gian parse/validate để tránh lạm dụng trước execution.

### Minh họa AST visit chỉ để quan sát

~~~javascript
import { parse, visit, Kind } from "graphql";

function collectRawFieldNames(documentSource) {
  const doc = parse(documentSource);
  const fieldNames = [];
  visit(doc, {
    Field(node) {
      if (node.kind === Kind.FIELD) {
        fieldNames.push(node.name.value);
      }
    }
  });
  return fieldNames;
}
~~~

Hàm minh họa này chỉ thu **field names** và có thể đếm lặp từ fragments. **Nó không phải depth/cost analyzer đầy đủ và không thực thi authorization.** Một analyzer production cần schema context, fragment expansion/visited tracking, các constraints theo field và kiểm query validation trước.

## 33. Python: GraphQL-core/Ariadne/Graphene và nguyên tắc tương tự

Python có các thư viện xây GraphQL server như GraphQL-core, Ariadne hoặc Graphene. API cụ thể thay đổi theo framework/version, nhưng bất biến không thay:

~~~python
# Minh họa với GraphQL-core.
from graphql import build_schema, graphql_sync

schema = build_schema("""
type Query {
    greeting(name: String!): String!
}
""")


def greeting_resolver(obj, info, name):
    if not 1 <= len(name) <= 100:
        raise ValueError("Invalid name")
    return "Xin chào, " + name


schema.get_type("Query").fields["greeting"].resolve = greeting_resolver

QUERY = """
query Greet($name: String!) {
    greeting(name: $name)
}
"""


def run_greeting(raw_name: str):
    if not isinstance(raw_name, str):
        raise TypeError("Expected string")
    return graphql_sync(
        schema,
        QUERY,
        variable_values={"name": raw_name},
        operation_name="Greet",
    )
~~~

Giá trị `name` không trở thành query source. Nhưng resolver của một ứng dụng thực có thể đưa `name` vào SQL, path hoặc search DSL; tiếp tục dùng **parameterization/policy của downstream system**.

### Những điểm review ở Python

- Không tạo `query = f'query {{ search(text: "{raw}") {{ ... }} }}'` từ data.
- Đặt request size, query depth/cost, pagination và rate limit trong GraphQL HTTP integration.
- Xây context từ session/token đã xác thực.
- Dùng data access có tenant scope.
- Có persisted operation policy nếu không cần cho client gửi arbitrary documents.
- Test các GraphQL field aliases, fragments, multiple operations và variable coercion trên phiên bản thư viện thật.

## 34. Java graphql-java/Spring GraphQL: GraphQL variables và data fetchers

Trong Java, ứng dụng có thể sử dụng `graphql-java` trực tiếp hoặc framework như Spring for GraphQL. Ví dụ xây `ExecutionInput` theo hướng **query do code sở hữu, variables chứa dữ liệu**:

~~~java
import graphql.ExecutionInput;
import java.util.Map;

public final class SafeGraphqlInput {
    private static final String GET_USER =
        "query GetUser($id: ID!) {" +
        " user(id: $id) { id displayName }" +
        "}";

    private SafeGraphqlInput() {}

    public static ExecutionInput forUser(
            String rawId, Object requestContext) {
        if (rawId == null || rawId.length() > 100) {
            throw new IllegalArgumentException("Invalid user ID");
        }
        return ExecutionInput.newExecutionInput()
            .query(GET_USER)
            .operationName("GetUser")
            .variables(Map.of("id", rawId))
            .context(requestContext)
            .build();
    }
}
~~~

`ExecutionInput` chỉ là đối tượng đầu vào cho GraphQL execution. **GraphQL engine/schema và data fetchers** phải được cấu hình ở nơi khác; `requestContext` phải mang authenticated principal, không phải context do client gửi. Trường `rawId` cần schema/format cụ thể (ví dụ opaque ID) và quyền trên user object ở data fetcher.

### Code review trong JVM stack

1. Có chỗ nào dùng `String.format`, `+ rawValue` hoặc template syntax để xây GraphQL document?
2. Có truyền variables qua `ExecutionInput.variables` khi giá trị thay đổi?
3. Data fetchers có kiểm object/field authorization không?
4. Có giới hạn instrumentation cho depth/complexity và timeout đúng framework/version?
5. Những downstream SQL/HQL/NoSQL queries có tham số hóa và scope đúng?
6. Có introspection và batch/transport policies đúng môi trường?
7. Thư viện instrumentation/parser có thuộc version được duy trì và đã được integration-test?

Không coi việc có GraphQL schema Java static typing như một lớp bảo vệ hoàn toàn khỏi business authorization hoặc injection trong database query.

## 35. Go gqlgen/GraphQL servers: generated types không thay authz

Với các thư viện Go GraphQL như gqlgen, schema và code generation có thể tạo typed arguments/resolver interfaces. Điều này có ích để tránh tự parse source, nhưng không tự kiểm quyền resource.

Ví dụ resolver **pseudocode gần với Go**:

~~~go
func (r *queryResolver) Invoice(
    ctx context.Context,
    id string,
) (*model.Invoice, error) {
    principal, ok := auth.FromContext(ctx)
    if !ok {
        return nil, errors.New("unauthenticated")
    }

    // Service phải scope dữ liệu theo principal/tenant.
    return r.InvoiceService.FindVisible(
        ctx,
        principal,
        id,
    )
}
~~~

Đây là ví dụ **conceptual**, không phải một file Go tự chạy: `auth`, `model`, `queryResolver` và `InvoiceService` thuộc ứng dụng và phải được khai báo/import. Định dạng `ID` của GraphQL không biến `id` thành tài nguyên được phép; mọi object query phải chịu authz.

Đối với API có động cơ GraphQL document từ người dùng, cần kiểm query source/transport size/complexity, bật các extensions phù hợp với version, và tránh dynamic string construction trong GraphQL clients/BFF.

## 36. Chống second-order injection với queries đã lưu

Một hệ thống có thể lưu các GraphQL queries như dashboard templates:

~~~json
{
  "dashboardId": "dash-42",
  "querySource": "query Dashboard { viewer { id } }",
  "ownerId": "user-7"
}
~~~

Khi import:

~~~text
Upload/import querySource
  -> database
  -> worker đọc querySource
  -> GraphQL parser/executor
  -> resolver
  -> data access
~~~

Input từ database **vẫn có thể do user/partner tạo trước đó**, và schema/quyền/operation policy có thể thay đổi theo thời gian. Nếu worker chạy raw stored query với quyền service account mà không revalidate, có thể tạo **second-order GraphQL query injection/authorization bypass** hoặc resource abuse.

### Chính sách cho saved queries

- Lưu **operation ID/approved document hash** thay vì raw source khi có thể.
- Nếu cho user-authored queries, xác định rõ ai được author/publish/run và trên dữ liệu nào.
- Revalidate GraphQL schema/complexity khi execute, không chỉ lúc save.
- Ghi version, owner/tenant, query cost estimate và trạng thái đã được duyệt.
- Worker thực thi với **quyền của requester phù hợp**, không mặc định quyền admin của worker.
- Enforce timeout/quotas/output limits khi scheduled job chạy.
- Không auto-migrate query thất bại bằng cách bỏ security filters hay đổi sang admin context.

Việc SQL statements được lưu bằng parameter binding không đồng nghĩa source GraphQL đã được cấp quyền để chạy sau này.

## 37. GraphQL input validation theo các tầng

Một API có thể nhận:

~~~json
{
  "query": "query Search($q: String!, $first: Int!) { search(q: $q, first: $first) { id } }",
  "variables": {
    "q": "invoice",
    "first": 20
  },
  "operationName": "Search"
}
~~~

Các lớp validation:

| Tầng | Mục tiêu | Sai lầm thường gặp |
|---|---|---|
| HTTP method/body | Request bytes và content type hợp lệ | Cho body quá lớn trước parse |
| JSON schema | `query`, `variables`, `operationName` đúng kiểu/shape | Nhận arbitrary nested object không giới hạn |
| GraphQL parse | Document đúng grammar | Tự parse bằng regex và substring |
| GraphQL schema validation | Fields/arguments/types hợp lệ | Tắt validation khi thêm custom logic |
| Query policy | Operation allowlist, depth, cost, aliases, fragments | Chỉ đếm curly braces |
| Variable coercion | Values đúng type GraphQL | Coi `String` là format validator |
| App validation | Length/range/enum/format theo nghiệp vụ | `first: Int` nhưng cho giá trị cực lớn |
| Authorization | Quyền object/field/tenant | Tin ID hoặc schema visibility |
| Resolver sink | SQL/NoSQL/OS/URL/DSL an toàn | Nối giá trị sau GraphQL vào ngữ pháp khác |
| Execution/result | Time, CPU, DB fan-out, response bytes | Chỉ rate limit theo HTTP requests |

**Validate trước khi gây side effect** nếu operation được phép mutate hoặc gọi external services. Có thể cần kết hợp validation ở entrypoint với kiểm quyền tại data layer vì GraphQL field resolution là động và nhiều đường nested.

## 38. Unit tests: dữ liệu trong variable không thành GraphQL fields

Dùng `node:test`, `node:assert/strict` và `graphql-js` để kiểm một trường hợp an toàn:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";
import { buildSchema, graphql } from "graphql";

const schema = buildSchema([
  "type User { id: ID!, displayName: String! }",
  "type Query { findUser(name: String!): User }"
].join("\n"));

const DOCUMENT = [
  "query Lookup($name: String!) {",
  "  findUser(name: $name) { id displayName }",
  "}"
].join("\n");

const seen = [];
const rootValue = {
  findUser: ({ name }) => {
    seen.push(name);
    return {
      id: "user-42",
      displayName: "Demo"
    };
  }
};

async function executeLookup(name) {
  return graphql({
    schema,
    source: DOCUMENT,
    rootValue,
    variableValues: { name },
    operationName: "Lookup"
  });
}

test("quote/braces inside variable remain a string", async () => {
  const raw = 'Demo" } otherField { id } #';
  const result = await executeLookup(raw);

  assert.equal(result.errors, undefined);
  assert.deepEqual(result.data?.findUser?.id, "user-42");
  assert.equal(seen.at(-1), raw);
});

test("newline and GraphQL-looking syntax remain data", async () => {
  const raw = "A\nfragment X on User { id }";
  const result = await executeLookup(raw);

  assert.equal(result.errors, undefined);
  assert.equal(seen.at(-1), raw);
});

test("variable coercion rejects a non-string object", async () => {
  const before = seen.length;
  const result = await executeLookup({
    unwanted: "object"
  });

  assert.ok(result.errors?.length);
  assert.equal(seen.length, before);
});
~~~

Hai test đầu chứng minh **giá trị không bị parse thành document source** khi truyền qua `variableValues`. Test cuối xác minh GraphQL `String!` không chấp nhận input object. Điều này không chứng minh SQL trong resolver an toàn, vì resolver ở ví dụ không hề gọi database.

### Cẩn trọng với assertions về response

GraphQL executor có thể trả **partial data** và `errors` khi một field resolution thất bại. Tùy thư viện và GraphQL version, định dạng object trả về có thể có prototype đặc biệt; tests nên kiểm fields/values liên quan thay vì phụ thuộc tuyệt đối vào object prototype. Với security checks, assert **không có calls tới forbidden resolver/downstream service** quan trọng hơn chỉ assert một chuỗi lỗi.

## 39. Unit tests: document variants, allowlist và validation

Nếu một BFF chỉ cho UI chọn `compact` hoặc `detailed`, có thể test:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";
import { parse } from "graphql";

// import { approvedInvoiceDocument } from "./invoice-operations.js";

test("only approved variants produce query documents", () => {
  const compact = approvedInvoiceDocument("compact");
  const detailed = approvedInvoiceDocument("detailed");

  assert.match(compact, /query Compact/);
  assert.match(detailed, /query Detailed/);

  // GraphQL parser xác nhận syntax của documents cố định.
  assert.doesNotThrow(() => parse(compact));
  assert.doesNotThrow(() => parse(detailed));
});

test("unknown field choice cannot become GraphQL source", () => {
  for (const invalid of [
    "constructor",
    "secretField",
    "__schema",
    "id } mutation Example { __typename }",
    "",
    null,
    [],
    {}
  ]) {
    assert.throws(() => approvedInvoiceDocument(invalid));
  }
});
~~~

**Điểm mạnh của test:** user string không ảnh hưởng các token GraphQL được tạo. **Giới hạn của test:** danh mục `detailed` có thể được phép cho UI nhưng vẫn cần check authorization theo từng object/field ở server GraphQL. Nếu document variants có một field cần role riêng, việc cho phép `detailed` trong BFF không có nghĩa role đó được cấp.

### Test SQL parameter binding ở resolver

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

test("resolver binds search value instead of concatenating SQL", async () => {
  let captured;
  const ctx = {
    auth: { tenantId: "tenant-42" },
    db: {
      query: async (sql, params) => {
        captured = { sql, params };
        return { rows: [] };
      }
    }
  };

  const name = "O'Neil_%";
  await searchCustomers(null, { name }, ctx);

  assert.ok(captured.sql.includes("tenant_id = $1"));
  assert.ok(captured.sql.includes("name LIKE $2"));
  assert.equal(captured.sql.includes(name), false);
  assert.equal(captured.params[0], "tenant-42");
  assert.equal(captured.params[1], "%O'Neil!_!%%");
});
~~~

Ví dụ dựa trên hàm `escapeLikeLiteral` và `searchCustomers` ở mục 16 (cần import từ module thực). Nó kiểm **cách SQL được gửi tới driver**, không cần chạy payload trên database production. Với integration test, nên xác minh kết quả truy vấn và quyền tenant trong test database.

## 40. Integration tests: từ REST/BFF tới GraphQL server

Một hệ thống nhận REST query rồi gọi GraphQL upstream:

~~~text
GET /api/users?name=...
  -> BFF lấy name
  -> build GraphQL request
  -> GraphQL server parse/validate
  -> resolve userByName
  -> database
  -> trả JSON cho BFF/browser
~~~

### Test A — value không trở thành selection set

1. Gửi `name` có dấu nháy, dấu ngoặc nhọn và từ khóa GraphQL như `query`, `mutation`, `fragment`.
2. Spy BFF outbound request: `query` phải **y hệt approved document**, không thay đổi theo `name`.
3. `variables.name` phải bằng giá trị đã parse và validate, không bị cắt/ghép vào query source.
4. GraphQL server chỉ gọi resolver dự định; không có field/mutation mới được chọn.
5. Nếu format/name business không chấp nhận input, trả validation error và **không gửi GraphQL upstream**.

### Test B — GraphQL hợp lệ nhưng vượt quyền

1. User A có quyền đọc `invoice-A` thuộc tenant A.
2. User A gửi variable `id = invoice-B` thuộc tenant B.
3. Resolver phải từ chối hoặc trả masked null, **không tải thông tin riêng tư**.
4. Lặp lại qua top-level `invoice`, nested `customer.invoices`, `node(id: ...)` và mutation nếu các paths đó tồn tại.
5. Theo dõi DB/service calls: tenant B record không được trả về chỉ vì schema nhận `ID!`.

### Test C — GraphQL document abuse

1. Query sử dụng nhiều aliases; assert vượt alias/complexity limit bị từ chối **trước execution**.
2. Query có nested lists/fan-out; assert policy depth/cost phù hợp.
3. Query sử dụng fragments; kiểm custom analyzer không bỏ qua fields qua fragment spreads.
4. Query không nằm trong persisted allowlist; từ chối nếu production chạy ở allowlist-only mode.
5. HTTP batch có nhiều operations; đảm bảo batch count/aggregate cost policy hoạt động nếu transport hỗ trợ.
6. Nếu API giới hạn pagination, gửi `first` âm/quá lớn; resolver không chạy full table scan.

### Test D — lỗi resolver và downstream injection

1. Name chứa quote, wildcard hoặc operator-like text nhưng GraphQL variable vẫn chỉ là value.
2. Spy DB query: dùng bind parameters, không đưa raw value vào SQL source.
3. JSON/NoSQL filter input không được biến thành raw operator object.
4. Nếu resolver gọi exporter/URL fetch, assert không có shell hoặc SSRF qua variable.
5. Errors không trả stack trace, SQL text, backend URLs hoặc secrets.

**Nguyên tắc test:** xác minh **không có side effect ngoài quyền** bằng spy/mocks/fixtures, không chỉ dựa vào HTTP `200`, `400` hoặc `errors` array. Trong GraphQL, một HTTP response có thể là `200` nhưng chứa GraphQL errors tùy trường hợp/giao thức, nên phải đánh giá cả HTTP layer lẫn GraphQL result.

## 41. Ma trận kiểm thử GraphQL query injection

| ID | Trường hợp | Kỳ vọng |
|---|---|---|
| GQ-01 | User name ASCII bình thường qua variable | Resolver nhận đúng string |
| GQ-02 | Name có `"`, `{`, `}`, `#` qua variable | Không tạo field/operation mới |
| GQ-03 | Name có text `query`/`mutation`/`fragment` | Chỉ là dữ liệu |
| GQ-04 | Name có newline và backslash | Được xử lý theo schema/variable, không parse lại như source |
| GQ-05 | Name kiểu object vào `String!` | GraphQL input coercion từ chối |
| GQ-06 | `null` vào non-null variable | Từ chối |
| GQ-07 | Variable thiếu trường bắt buộc | Từ chối trước resolver |
| GQ-08 | Input object chứa key không có trong schema | GraphQL validation/coercion từ chối theo spec/version |
| GQ-09 | String dài quá business limit | Từ chối theo application validation |
| GQ-10 | Query source vượt byte limit | Từ chối trước parse |
| GQ-11 | Variable JSON vượt size/depth contract | Từ chối trước coercion/resource exhaustion |
| GQ-12 | BFF chọn approved document variant | Query source cố định |
| GQ-13 | BFF chọn field `__schema` từ raw string | Từ chối nếu không thuộc field allowlist |
| GQ-14 | BFF nhận `constructor` như variant key | Không dùng inherited property |
| GQ-15 | Query chứa unknown field | Schema validation từ chối |
| GQ-16 | Query chứa unknown argument | Schema validation từ chối |
| GQ-17 | GraphQL document có syntax sai | Parse lỗi, không resolver execution |
| GQ-18 | Document có nhiều operations, thiếu operationName | Theo GraphQL execution rules, từ chối ambiguity |
| GQ-19 | OperationName không tồn tại trong document | Từ chối |
| GQ-20 | Mutation ngoài allowed role | Authorization từ chối |
| GQ-21 | Query introspection ở môi trường bị hạn chế | Theo introspection/operation policy |
| GQ-22 | Alias nhiều lần gọi same expensive field | Alias/cost budget chặn |
| GQ-23 | Nhiều root fields trong một query | Aggregate complexity giới hạn |
| GQ-24 | Fragment spread tới fields nhạy cảm | Analyzer/field authz vẫn áp dụng |
| GQ-25 | Fragment cycle | GraphQL validation từ chối |
| GQ-26 | Nested query vượt depth | Query policy từ chối trước execution |
| GQ-27 | Depth thấp nhưng fan-out lớn | Cost/pagination limits chặn |
| GQ-28 | `first: -1` hoặc `first: 1000000` | Từ chối theo business range |
| GQ-29 | Client tạo nhiều batch operations | Batch count/aggregate cost giới hạn |
| GQ-30 | APQ hash cache miss có raw query fallback | Không được coi là allowlist nếu policy yêu cầu |
| GQ-31 | Persisted operation ID không thuộc registry | Fail closed |
| GQ-32 | Hash hợp lệ về format nhưng unknown | Không thực thi |
| GQ-33 | User A yêu cầu object của Tenant B | Không trả object; không bypass qua nested path |
| GQ-34 | Field `paymentDetails` không thuộc quyền | Field-level authz chặn |
| GQ-35 | DataLoader cache được dùng giữa principals | Không cross-tenant leakage |
| GQ-36 | GraphQL variable chứa SQL quote | SQL driver nhận value qua bind parameter |
| GQ-37 | GraphQL variable chứa `%`, `_` trong literal LIKE | Wildcards được escape theo contract |
| GQ-38 | GraphQL JSON filter mang NoSQL operators | Không đưa nguyên vào database query |
| GQ-39 | Variable chứa filename/URL | Downstream kiểm path/SSRF và quyền |
| GQ-40 | Resolver dùng input cho OS command | Không shell-interpolate, executable/argv cố định |
| GQ-41 | Query từ database lưu theo policy cũ | Revalidate với schema/rights/cost policy hiện hành |
| GQ-42 | Worker có quyền service admin chạy saved query của user | Không tự dùng service rights để đọc ngoài quyền |
| GQ-43 | Resolver timeout hoặc DB errors | Bounded execution, không lộ SQL/stack |
| GQ-44 | Request `200` nhưng có `errors` | Client xử lý partial data/GraphQL errors đúng |
| GQ-45 | Nhiều errors trong một query | Giới hạn payload/log, không leak secrets |
| GQ-46 | Query cost không dự đoán đúng remote API fan-out | Instrumentation + downstream limits |
| GQ-47 | Response quá lớn | Bounded pagination/response size |
| GQ-48 | Unauthorized mutation dùng cookie auth qua browser | Chính sách CSRF/CORS/method hoạt động |
| GQ-49 | Query sử dụng `@include(if: true)` cho field nhạy cảm | Field authz vẫn chặn |
| GQ-50 | Disabled introspection nhưng resolver lộ dữ liệu | Test vẫn phát hiện BOLA/field leak |

### Assertions quan trọng

Đối với **injection vào GraphQL source**, cần kiểm BFF/upstream GraphQL document **không bị thay đổi** theo input values; document source và variables là hai tham số độc lập. Đối với **authorization**, cần kiểm dữ liệu của tenant khác không được đọc/trả về và data-layer query có scope đúng. Đối với **complexity**, cần xác minh request không được đưa tới resolver/DB khi vượt budget.

## 42. Observability và audit cho GraphQL

Một hệ thống GraphQL nên quan sát nhiều hơn request count:

| Metric/Event | Mục đích |
|---|---|
| `graphql_operation_id` | Nhận dạng operation đã được duyệt |
| `graphql_operation_type` | Phân biệt query/mutation/subscription |
| `graphql_parse_errors_total` | Phát hiện input sai cú pháp |
| `graphql_validation_errors_total` | Schema validation failures |
| `graphql_complexity_rejected_total` | Số request vượt budget |
| `graphql_depth` / `graphql_cost_estimate` | Phân bố độ sâu/cost |
| `graphql_alias_count` | Phát hiện alias fan-out |
| `graphql_resolver_duration_ms` | Theo dõi resolver latency/p95/p99 |
| `graphql_db_queries_per_request` | N+1/fan-out và tải DB |
| `graphql_batch_operations` | Số operations trong HTTP batch |
| `graphql_response_bytes` | Bảo vệ memory/network |
| `graphql_authz_denied_total` | Từ chối theo field/object/tenant |
| `graphql_downstream_timeouts_total` | Remote/service timeouts |

**Tránh dùng raw GraphQL document hoặc variable values làm metric labels**: chúng có thể chứa PII/secrets và có cardinality không giới hạn. Ưu tiên operation ID, schema field identity, error category, policy version và bounded labels.

### Logging

Với lỗi injection attempt/validation:

~~~json
{
  "event": "graphql_query_policy_rejected",
  "reason": "complexity_limit",
  "operationId": "invoice-search-v3",
  "estimatedCost": 1250,
  "maxAllowedCost": 500,
  "policyVersion": 3
}
~~~

Các con số chỉ là ví dụ; không mô tả chuẩn GraphQL cost score. Không log nguyên variables chứa tên, token, số tài khoản hoặc tài liệu riêng tư chỉ để debug. Nếu phải log query source trong môi trường phát triển, có cơ chế redaction/quyền truy cập và không đưa log đó sang môi trường production chung.

### Những dấu hiệu cần điều tra

- Queries với nhiều aliases/fields lặp lại.
- Tăng đột biến parse/validation failures trên một account hoặc endpoint.
- Cùng operation ID nhưng DB fan-out/latency tăng sau deploy.
- Stored query chạy bởi background worker có quyền rộng hơn principal tạo query.
- Tỷ lệ access denied bất thường trên các nested fields hoặc global IDs.
- Nhiều APQ cache misses liên tục nhằm đăng ký arbitrary documents nếu mode cho phép.
- Request size/response size rất lớn hoặc repeated partial GraphQL errors.

## 43. Mô hình bảo vệ theo từng quyền kiểm soát

Một giải pháp “không nối user input vào GraphQL document” giải quyết **một lớp injection**, nhưng sản phẩm có thể cần thêm các lớp tùy threat model:

~~~mermaid
flowchart TD
    A["Client/BFF"] --> B["HTTP size + rate limit"]
    B --> C{"Operation được cấp phép?"}
    C -->|Không| X["Reject"]
    C -->|Có| D["Parse + schema validation"]
    D --> E["AST depth/complexity/alias budget"]
    E --> F["Variables coercion + business schema"]
    F --> G["Authenticated request context"]
    G --> H["Per-object/per-field authorization"]
    H --> I["Parameterized downstream query/API"]
    I --> J["Bounded execution/results"]
    J --> K["Safe GraphQL JSON response"]
~~~

Một số nguyên tắc thiết kế:

1. **Không yêu cầu public client viết raw GraphQL** nếu product chỉ có vài operations.
2. Với public GraphQL API cần cho khách hàng tự chọn fields, vẫn phải có **schema/resolver authorization và complexity policies**.
3. Với BFF chuyển REST input thành GraphQL, dùng **operation constants + variables**.
4. Với dynamic field/schema selections, dùng allowlist/AST builder, không string interpolation.
5. Với resolver, dùng **đúng API parameterization của downstream parser**.
6. Với batch/aliases, tính **tổng công việc thực** thay vì HTTP request count.
7. Với saved queries, revalidate và enforce **caller/tenant scope ở thời điểm chạy**.
8. Với lỗi, không trả nội bộ/PII trong GraphQL errors.

## 44. Những hiểu lầm và phản mẫu

| Hiểu lầm | Vì sao chưa đúng | Hướng sửa |
|---|---|---|
| “GraphQL tự chống mọi injection” | Resolver có thể dùng raw SQL/NoSQL/OS | Variables + downstream parameterization |
| “Schema typed nên không cần validation” | `String`/`Int` không giới hạn nghiệp vụ | Length/range/format/business rules |
| “Dùng variables là ngăn mọi SQL injection” | Variables chỉ ở GraphQL grammar | Bind params ở SQL/NoSQL/DSL |
| “User cung cấp query document nghĩa là injection” | GraphQL clients thường được chọn document | Phân biệt feature và trust boundary |
| “Phải escape mọi dấu ngoặc của user” | Escape thủ công dễ sai grammar | Variables cho data |
| “Variables có thể thay field names” | GraphQL variables ở value positions | Approved document variants/AST allowlist |
| “Tắt introspection là bảo mật xong” | Fields/resolvers vẫn có thể bị gọi | Authz/cost/operation policy |
| “Chỉ cần chặn `__schema` bằng string search” | AST, comments, aliases, schema rules | Parser/validation và policy |
| “Query sâu mới gây DoS” | Aliases, large lists, nested fan-out | Query cost/alias/page limits |
| “Depth limit là đủ” | Một field nông có thể quét toàn DB | Resolver-specific cost/input quotas |
| “APQ hash là security allowlist” | APQ có thể cho raw query fallback | Strict approved persisted operations |
| “OperationName làm chạy mọi operations” | Nó chọn một operation trong document | Đúng theo GraphQL rules, batch riêng |
| “Alias đổi field name nên né được authz” | Authz phải gắn schema field, không response key | Per-field resolver policy |
| “ID đủ dài thì không cần quyền” | ID không là capability | Object-level authorization |
| “DataLoader cache toàn cục luôn tăng tốc an toàn” | Có nguy cơ rò dữ liệu qua tenants | Request/tenant scoped caches |
| “Đã có auth ở gateway là subgraph an toàn” | Subgraphs vẫn có quyền/dữ liệu riêng | Defense in depth tại resolver/data layer |
| “GraphQL query đã lưu trong DB là trusted” | User từng có thể tạo nó | Revalidate và quyền runtime |
| “Rate limit theo HTTP request là đủ” | Batching/aliases tạo nhiều công việc | Aggregate cost/operation quotas |
| “GraphQL 200 nghĩa là không có lỗi” | GraphQL result có thể có `errors` | Kiểm response data+errors |
| “GraphQL input JSON object có thể truyền nguyên sang Mongo” | NoSQL operators vẫn có grammar riêng | Typed input + construct query server-side |
| “Lỗi SQL trả từ resolver giúp debug” | Lộ schema/paths/secrets | Error masking + structured logging |
| “Ẩn field trên frontend ngăn người dùng query” | Client có thể tự gửi GraphQL document | Server authorization |

## 45. Checklist code review GraphQL query injection

1. GraphQL document do ai tạo: client tự viết, code constant, BFF hay database?
2. Có đoạn nào nối `rawUserInput` vào `query`/mutation string không?
3. Giá trị động có đi qua **variables** thay vì string interpolation không?
4. Có tự viết GraphQL string escaping hoặc AST serialization bằng concat không?
5. Có cho user quyết định field names/selection sets/directives bằng raw strings không?
6. Dynamic views/fields có mapping sang approved documents hoặc exact allowlist không?
7. Có dùng AST parser/schema validator thay vì regex search trên query source không?
8. Custom validation có giữ GraphQL specified validation rules không?
9. `query`, `variables`, `operationName` có đúng HTTP/JSON type/size policy không?
10. Có giới hạn source bytes, parse effort, variable object size/depth và complexity không?
11. Có kiểm operation name/multi-operation document theo rules chuẩn không?
12. Với HTTP batching, có per-batch count/aggregate cost limits không?
13. Có giới hạn aliases, field count, depth và fan-out dựa trên AST không?
14. Có xử lý fragments/fragment cycles theo validator chính thức không?
15. Page sizes và cursors có range/format/authorization không?
16. Mutation nguy hiểm có rate limit/idempotency/anti-abuse riêng không?
17. Persisted operations có strict allowlist, hay chỉ APQ cache fallback?
18. Query hash có được lookup trong approved registry thay vì chỉ kiểm format không?
19. Introspection có policy phù hợp môi trường không?
20. Có nhầm introspection policy với authorization không?
21. Context auth có lấy từ session/token đã xác minh, không từ user-controlled header không?
22. Root resolvers có object/tenant authorization không?
23. Nested field resolvers có bảo vệ fields nhạy cảm không?
24. Global `node(id)`, relationship fields, search và mutations có giữ cùng quyền không?
25. DataLoader/cache có scope theo request/user/tenant không?
26. SQL resolvers có bind params và giữ tenant scope không?
27. Với `LIKE` literal search, có escape wildcard semantics riêng với SQL parameterization không?
28. NoSQL resolver có construct filters từ typed fields thay vì raw JSON operators không?
29. Search/LDAP/XPath/OS/template sinks có phòng vệ đúng grammar downstream không?
30. URL/path arguments có SSRF/traversal/resource auth checks không?
31. Có dùng error masking tránh lộ SQL, stack trace, internal paths hoặc secrets không?
32. Có timeout/CPU/DB query/remote API/result size budgets không?
33. Federation/subgraph có chuyển principal đáng tin và thực thi authz local không?
34. Saved queries từ database/queue có được revalidate lúc chạy không?
35. Worker có thực thi với quyền của requester/tenant phù hợp không?
36. Tests có xác minh source query không thay đổi theo variable values không?
37. Tests có check đúng `operationName`, invalid values, unknown field, aliases/fragments không?
38. Tests có object/field authz và cross-tenant paths không?
39. Tests có check downstream SQL/NoSQL/OS commands không bị injection không?
40. Tests có assert complexity reject xảy ra **trước** resolver side effects không?
41. Metrics có bounded labels/operation IDs thay vì raw document/variables không?
42. Có xác nhận HTTP `200` + GraphQL `errors` được xử lý đúng không?

Checklist này chỉ hoàn thành khi người review **theo được source-to-sink** từ input, GraphQL parser, resolver đến hệ thống phía sau và output; không dừng ở việc một document parse thành công.

## 46. Bài tập tình huống: nền tảng báo cáo GraphQL nhiều tenant

Một SaaS cho khách hàng tạo dashboard, tìm kiếm hóa đơn, tải tài liệu và xem thông tin đối tác. Frontend gọi BFF qua REST; BFF sử dụng GraphQL upstream. API GraphQL còn phục vụ một số clients bên ngoài.

### Thiết kế cũ có vấn đề

~~~javascript
// SAI: người dùng chỉ định từ khóa nhưng BFF cho nó tham gia query grammar.
async function searchInvoicesUnsafe(rawText) {
  const query =
    'query { invoices(search: "' +
    rawText +
    '") { id number total } }';

  return upstreamGraphql({ query });
}
~~~

Một resolver cũ lại có:

~~~javascript
// SAI: tenantId do input cung cấp và search được nối vào SQL.
async function invoices(_, args, ctx) {
  const sql =
    "SELECT id, number, total FROM invoices " +
    "WHERE tenant_id = '" + args.tenantId + "' " +
    "AND number LIKE '%" + args.search + "%'";

  return ctx.db.query(sql);
}
~~~

Các vấn đề độc lập:

1. **GraphQL query injection** tại BFF khi rawText chui vào query source.
2. **SQL injection** tại resolver khi values chui vào SQL source.
3. **Tenant authorization flaw** khi tenantId được lấy từ client.
4. **Resource abuse** khi `invoices` không giới hạn pagination/cost.
5. **Data exposure** nếu một query hoặc nested field trả thông tin thanh toán ngoài quyền.

### Schema gợi ý

~~~graphql
enum InvoiceView {
  SUMMARY
  DETAIL
}

type Invoice {
  id: ID!
  number: String!
  total: Float!
  customer: Customer!
  paymentDetails: PaymentDetails
}

type Customer {
  id: ID!
  displayName: String!
}

type PaymentDetails {
  methodLast4: String
}

type PageInfo {
  hasNextPage: Boolean!
  endCursor: String
}

type InvoiceEdge {
  cursor: String!
  node: Invoice!
}

type InvoiceConnection {
  edges: [InvoiceEdge!]!
  pageInfo: PageInfo!
}

type Query {
  invoices(
    search: String
    first: Int = 20
    after: String
  ): InvoiceConnection!
  invoice(id: ID!): Invoice
}
~~~

Đây là **schema minh họa đầy đủ các type references trong ví dụ**, nhưng chưa phải schema của một hệ thống quản lý hóa đơn thực tế. Các trường tiền tệ production thường cần biểu diễn decimal chính xác, không tùy tiện dùng floating-point; đồng thời mọi field nhạy cảm như `paymentDetails` cần quyền riêng. Enum `InvoiceView` minh họa lựa chọn biến thể từ client/BFF nhưng không được dùng trong hai root query fields; có thể bỏ enum nếu chỉ ánh xạ `view` trong BFF. Điểm quan trọng là không cho client dùng `view` để nội suy raw field names.

### Query cố định và variables

~~~graphql
query SearchInvoices(
  $search: String
  $first: Int!
  $after: String
) {
  invoices(search: $search, first: $first, after: $after) {
    edges {
      cursor
      node {
        id
        number
        total
      }
    }
    pageInfo {
      hasNextPage
      endCursor
    }
  }
}
~~~

Request tương ứng:

~~~json
{
  "query": "query SearchInvoices($search: String, $first: Int!, $after: String) { invoices(search: $search, first: $first, after: $after) { edges { cursor node { id number total } } pageInfo { hasNextPage endCursor } } }",
  "operationName": "SearchInvoices",
  "variables": {
    "search": "Báo cáo \"quý 4\" {demo}",
    "first": 20,
    "after": null
  }
}
~~~

Trong request trên, toàn bộ ký tự `"`, `{`, `}` bên trong `search` đều nằm trong **JSON value**, không bị nối vào GraphQL query document. Nếu tầng SQL cần tìm literal, sử dụng binding và cơ chế escape LIKE/contains phù hợp DB; còn `tenantId` phải lấy từ `ctx.auth`.

### Mẫu xử lý ở BFF

~~~javascript
async function searchInvoiceReport(
  principal,
  rawSearch,
  rawPageSize,
  upstream
) {
  if (!principal?.canReadInvoices) {
    throw new Error("Not authorized");
  }
  if (typeof rawSearch !== "string" ||
      rawSearch.length > 100) {
    throw new TypeError("Invalid search");
  }
  const first = parsePageSize(rawPageSize);

  return upstream.execute({
    // Operation ID do BFF kiểm soát, không là raw query từ client.
    operationId: "invoice-search-summary-v3",
    variables: {
      search: rawSearch,
      first,
      after: null
    },
    principal
  });
}
~~~

`upstream.execute` là interface giả định được cấu hình để chỉ dùng **approved persisted operations**, với authentication/authorization giữa BFF và GraphQL server. `principal` phải được chứng thực ở ingress; không tin một object `principal` do caller gửi như JSON. `parsePageSize` đã trình bày ở mục 24.

### Quy tắc resolver

- Lấy `tenantId` từ authenticated context và enforce ở DB query.
- Dùng SQL/ORM parameter binding cho `search`.
- Giới hạn `first` từ 1 tới 100 và query scope trước khi load dữ liệu.
- Không cho `paymentDetails` trả về cho role không đủ quyền, kể cả khi query đi qua `customer.invoices`.
- Không để job export dùng tenant admin credentials để chạy saved GraphQL query của user.
- Ghi operation ID và query cost, không log raw search chứa dữ liệu khách hàng.

### Bộ kiểm thử bắt buộc

1. Search `"Báo cáo \\"quý 4\\" {demo}"` không làm thay đổi GraphQL document.
2. BFF nhận raw string chứa `mutation`, `fragment`, alias syntax — vẫn là variable value.
3. User A không đọc `invoice-B` thuộc Tenant B bằng `invoice(id: ...)`.
4. User A không đọc cùng invoice qua một nested resolver khác.
5. User thiếu quyền không đọc `paymentDetails` dù `Invoice` có field đó.
6. SQL query không chứa raw search string; `tenant_id` được bind từ context.
7. `first: -1` và `first: 1000000` bị từ chối.
8. Query với aliases/fragment/nesting vượt budget bị chặn trước DB queries.
9. Client cố gửi operation ID không có trong persisted registry bị từ chối.
10. HTTP batch nhiều operations vượt limit không được thực thi.
11. Stored dashboard query cũ không còn phù hợp schema bị quarantine/needs review.
12. Khi resolver timeout, GraphQL errors không lộ SQL query hoặc credentials.

### Tiêu chí đánh giá

Một lời giải đạt yêu cầu khi nhận diện **đầy đủ 3 ranh giới**: raw text → GraphQL source, resolver value → SQL grammar và GraphQL operation → object/field/tenant authorization. Đồng thời phải có **depth/complexity/operation limits**, không chỉ thay string concatenation bằng variables rồi tuyên bố đã hoàn toàn an toàn.

## 47. Câu hỏi tự kiểm tra

1. GraphQL query injection là gì? Điều kiện nào phải xuất hiện để nói dữ liệu đã biến thành GraphQL syntax?
2. Vì sao việc một GraphQL client tự gửi query document **không tự là lỗ hổng**?
3. Phân biệt GraphQL query injection, resolver SQL injection và BOLA.
4. GraphQL document có những thành phần syntax quan trọng nào?
5. GraphQL variable definitions và variable values khác nhau ở đâu?
6. GraphQL variables có thể thay thế field names hoặc selection sets không?
7. Vì sao nối `rawUserName` vào `userByName(name: "...")` là rủi ro?
8. Khi giá trị variable chứa dấu nháy và dấu ngoặc, chúng có trở thành fields không?
9. Tại sao tự `replaceAll('"', '\\"')` không thay variables được?
10. `String!` và `ID!` kiểm những gì, không kiểm những gì?
11. Tại sao `Int` không thay page-size range validation?
12. Dynamic view cần lựa chọn từ enum/document mapping thế nào?
13. Khi document chứa nhiều operations, `operationName` có ý nghĩa gì?
14. Một HTTP batch có giống multi-operation GraphQL document không?
15. Alias làm thay đổi response key nhưng có làm thay đổi schema field authorization không?
16. Vì sao aliases có thể làm rate limit theo HTTP requests không đủ?
17. Fragments có thể tạo cycles hợp lệ trong GraphQL không?
18. Vì sao depth limit không ngăn mọi query-resource abuse?
19. Pagination cần được áp dụng ở tầng nào để không quét toàn DB?
20. Introspection tự có phải GraphQL injection không?
21. Tắt introspection có thay per-field authorization không?
22. Persisted operation allowlist khác APQ fallback như thế nào?
23. Một SHA-256 hash có phải giấy phép thực thi GraphQL query không?
24. Trong resolver, vì sao dùng variables không tự ngăn SQL injection?
25. `LIKE` wildcard escaping khác SQL parameterization ra sao?
26. NoSQL operators có thể được đưa vào resolver qua một JSON scalar như thế nào?
27. Vì sao GraphQL `ID` đúng kiểu không chứng minh caller được quyền đọc resource?
28. Nested resolvers cần kiểm tenant/field-level authz riêng không?
29. DataLoader cache dùng chung requests có thể tạo rò rỉ dữ liệu gì?
30. Khi GraphQL federation dùng nhiều subgraphs, quyền ở gateway có thay quyền ở subgraph không?
31. Nếu GraphQL resolver lấy URL/file path từ variable, còn cần bảo vệ SSRF/path traversal không?
32. Query document đã lưu từ user có tự an toàn khi worker chạy sau một năm không?
33. Một GraphQL mutation dùng cookie authentication có cần CSRF policy không?
34. Vì sao không nên kiểm cấm field chỉ bằng `source.includes("secretField")`?
35. Khi thêm custom GraphQL validation, vì sao không được bỏ các specified validation rules?
36. Test nào chứng minh variable value không được nối vào document source?
37. Test nào chứng minh resolver vẫn bind SQL params?
38. Vì sao chỉ assert HTTP `200` không đủ trong GraphQL?
39. Metrics nào cho thấy depth, aliases, fan-out hoặc resource abuse?
40. Nếu một giải pháp mới chỉ sửa query interpolation nhưng chưa kiểm quyền tenant, rủi ro nào còn lại?

## Kết luận

**GraphQL query injection** xảy ra khi dữ liệu không đáng tin bị đưa vào **cú pháp GraphQL document** thay vì được truyền như **variable values**. Nguyên tắc phòng vệ trực tiếp là dùng **query document cố định hoặc đã duyệt, GraphQL variables cho dữ liệu, enum/AST allowlist cho các thành phần cấu trúc**, không tự nối chuỗi hoặc tự escape GraphQL syntax. Tuy nhiên, **GraphQL variables chỉ bảo vệ ranh giới GraphQL**: resolver vẫn phải sử dụng SQL parameterization, NoSQL query builders, kiểm đường dẫn/URL và các cơ chế bảo vệ đúng ngữ cảnh downstream. Một GraphQL query hợp lệ vẫn có thể vượt **quyền object/field/tenant** hoặc tiêu tốn quá nhiều tài nguyên qua aliases, nested lists, fragments và batching. Vì thế hệ thống cần **authentication, resolver-level authorization, operation allowlist, depth/complexity/pagination limits, quotas và timeouts**, cùng kiểm thử end-to-end từ BFF/query source đến database và output. Bằng chứng tốt nhất là kiểm được **user input không thay đổi document source**, **không gây side effect ngoài quyền** và **không được phép dùng quá ngân sách thực thi**. Giữ đúng ranh giới dữ liệu, cú pháp, quyền và tài nguyên là nền tảng bảo vệ GraphQL bền vững.
