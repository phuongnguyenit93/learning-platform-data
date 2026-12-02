# GraphQL complexity limit: kiểm soát chi phí truy vấn và phòng chống DoS

## 1. GraphQL complexity limit là gì?

**GraphQL complexity limit** là cơ chế ước lượng và giới hạn lượng công việc mà một GraphQL operation có thể tạo ra **trước khi thực thi**, nhằm ngăn các truy vấn hợp lệ về cú pháp nhưng quá tốn tài nguyên làm cạn CPU, RAM, kết nối database, downstream APIs hoặc băng thông. Khác một REST endpoint thường có shape tương đối cố định, GraphQL cho phép client chọn trường, mối quan hệ, số lần lặp thông qua aliases, fragments và đối số phân trang. Vì thế một HTTP request ngắn không nhất thiết tương ứng với một thao tác rẻ.

Bài thuộc chương **Performance và DoS** của mô-đun **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Mô-đun nghiên cứu injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi, bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; các biện pháp tương ứng gồm parameterization, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Với GraphQL, complexity limiting là lớp **kiểm soát tài nguyên và phạm vi công việc** ở ranh giới query, có liên quan tới injection prevention nhưng **không thay thế** việc chống GraphQL input injection, SQL/NoSQL injection hay object-level authorization.

Một GraphQL operation có thể:

- Yêu cầu quá nhiều root fields và aliases trong cùng request.
- Duyệt quan hệ lồng nhau, tạo fan-out rất lớn.
- Lấy danh sách phân trang mà `first`, `last` hoặc `limit` vượt ngân sách.
- Dùng fragments lặp nhiều lần để che số field executions.
- Chạm các field tốn CPU (search, full-text, analytics), network calls hoặc database joins.
- Bị batching, retries hay nhiều requests đồng thời nhân chi phí tổng.
- Trả response rất lớn dù query AST không đặc biệt sâu.

**Nguyên tắc cốt lõi:** kiểm soát cả **estimated worst-case cost** trước execution và **actual resource consumption** trong resolvers, database, network, response generation và orchestration.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **depth**, breadth, field count, alias count, estimated cost và actual cost.
2. Giải thích tại sao nested lists làm chi phí nhân lên.
3. Thiết kế **field weights**, list multipliers, pagination bounds và cost budgets.
4. Phân tích GraphQL AST sau parse/validate, không đánh giá bằng regex.
5. Xử lý aliases, fragments, inline fragments, variables và multiple operations.
6. Đặt limits trước execution cùng authorization/rate limiting theo tenant.
7. Dùng GraphQL.js minh họa một bộ estimator fail-closed cho schema giới hạn.
8. Tổ chức resolver-specific timeouts, DataLoader batching, DB limits và cancellation.
9. Kiểm tra batching, persisted queries, introspection, mutations, subscriptions và incremental delivery.
10. Viết regression tests có **oracle về cost lẫn side effects**.
11. Giám sát drift giữa estimated và actual resource cost.
12. Nhận diện các giới hạn của static complexity analysis.

## 2. GraphQL tạo ra chi phí ở những ranh giới nào?

```mermaid
flowchart TD
  A["Untrusted GraphQL document + variables"] --> B["Transport byte/JSON limits"]
  B --> C["Parse AST with token budget"]
  C --> D["Validate schema + authorization preconditions"]
  D --> E["Cost/depth/alias/list-size estimator"]
  E --> F{"Within budget?"}
  F -->|"No"| R["Reject safely: no resolver invocation"]
  F -->|"Yes"| G["Admission control: principal/tenant rate budget"]
  G --> H["GraphQL execution"]
  H --> I["Resolvers + DataLoader + DB/services"]
  I --> J["Bounded response + telemetry"]
  H --> K["Deadline/cancellation/resource quotas"]
  I --> K
```

Có ít nhất năm lớp tiêu thụ tài nguyên:

| Lớp | Resource cost | Ví dụ DoS |
| --- | --- | --- |
| Request parsing | Bytes, JSON/GraphQL tokens, memory/CPU | Query text quá dài, AST quá lớn |
| Schema validation | CPU, AST traversal, fragment/type analysis | Hàng nghìn selections/variables |
| Query planning | Recursion/depth, cost model computation | Repeated fragment spreads |
| Execution | Resolver calls, DB queries, object allocations | Nested lists, aliases, N+1 |
| Output/downstream | Serialization, network bytes, logging, caching | JSON rất lớn, export/download |

**Complexity estimator tự nó cũng phải bounded.** Nếu chỉ đặt giới hạn sau khi parse và validate một document rất lớn, attacker có thể làm service mất tài nguyên **trước khi guard chạy**.

### Không đồng nhất complexity với injection

Query có cost thấp vẫn có thể bị SQL injection nếu resolver ghép input vào SQL source. Query có cost cao cũng có thể hoàn toàn hợp lệ và được phép dùng nếu thực hiện theo một workflow được thiết kế và cấp đủ ngân sách. Hai trục cần kiểm soát độc lập: **cú pháp/ủy quyền** và **chi phí tài nguyên**.

## 3. Ví dụ nested lists làm workload nhân lên

Giả sử schema:

```graphql
type Query {
  viewer: User!
}

type User {
  id: ID!
  friends(first: Int = 10): [User!]!
}
```

Một operation:

```graphql
query NestedFriends {
  viewer {
    friends(first: 20) {
      friends(first: 20) {
        friends(first: 20) {
          id
        }
      }
    }
  }
}
```

Nếu mỗi danh sách thực tế trả 20 phần tử, riêng leaf `id` có thể được resolve trên tới:

\[
20 \times 20 \times 20 = 8{,}000
\]

phần tử. Chưa tính các object allocations, database queries, serialization và chi phí tải danh sách. Nếu các resolvers fan-out qua network hoặc database mà không batch, workload còn lớn hơn nhiều.

**Chỉ kiểm tra `depth = 4` hoặc độ dài query text không phát hiện đầy đủ chi phí này.** Cần chi phí của từng field và **list-size multipliers**.

### Phải phân biệt upper-bound với thực tế

Ước lượng `20^3` là **upper bound theo quota được bảo đảm**. Nếu resolver tự ý trả 100 records khi argument yêu cầu 20, estimator không còn đúng. Vì thế **resolver phải enforce pagination bounds** và actual output count; estimator không thể chỉ tin input.

## 4. Độ sâu, độ rộng và chi phí không thay thế nhau

| Chỉ số | Đo điều gì? | Ví dụ rủi ro bị bỏ sót |
| --- | --- | --- |
| Query byte length | Kích thước nguồn | Query ngắn nhưng `first` rất lớn |
| AST token count | Số token/độ phức tạp parse | Nested list fan-out nhỏ AST |
| Depth | Số cấp field lồng nhau | Nhiều root fields cùng độ sâu 2 |
| Field count | Số selections được yêu cầu | Cost khác nhau giữa `id` và `fullSearch` |
| Alias count | Số alias/field variations | Aliases với arguments khác nhau |
| Root field count | Số operation entry points | Hàng trăm root searches |
| List-size bounds | Upper bound cardinality | Nested pagination nhân nhau |
| Weighted cost | Tổng công việc theo policy | Không thể luôn đo DB thực tế |
| Actual work | Resolver/DB/network/time/bytes | Query planner underestimates |

### Ví dụ depth nhỏ nhưng breadth lớn

```graphql
query ShallowButBroad {
  a: user(id: "demo_1") { id }
  b: user(id: "demo_2") { id }
  c: user(id: "demo_3") { id }
  d: user(id: "demo_4") { id }
}
```

Mỗi selection chỉ sâu hai cấp, nhưng mỗi alias có thể gây một truy vấn DB riêng. Schema nên được thiết kế với lookup batches/dedup phù hợp; estimator phải tính **số selections khác nhau** và chi phí của resolver.

### Ví dụ sâu nhưng tương đối rẻ

Một chuỗi field object đơn thuần `viewer { profile { settings { theme } } }` có thể ít tốn tài nguyên nếu mọi object đã nằm trong memory và không kích hoạt I/O. Bởi vậy **depth limit là guardrail**, còn **weighted complexity** mới cho độ phân biệt tốt hơn.

## 5. Mô hình tính điểm: base cost cộng child cost

Một công thức minh họa:

\[
C(f) = b(f) + m(f, args, context) \times C(children(f))
\]

Trong đó:

- `b(f)` là **base weight** của resolver hoặc field.
- `m(f, args, context)` là **multiplier**: với scalar/object thường là 1; với list là upper bound số items.
- `C(children)` là tổng cost của các fields con theo AST sau khi đã xử lý fragments/aliases.
- Với operation nhiều root fields, cost thường là tổng cost các roots.
- Nếu một field có cost tốn I/O đặc biệt, base weight phải lớn hơn scalar trong memory.

Ví dụ chính sách:

| Field | Base cost | Multiplier |
| --- | ---: | --- |
| `Query.viewer` | 2 | 1 |
| `User.id` | 1 | 1 |
| `User.name` | 1 | 1 |
| `User.friends(first)` | 3 | bounded `first` |
| `Query.search(first)` | 8 | bounded `first` |
| `Item.title` | 1 | 1 |
| `Query.reportAnalytics` | 50 | Theo policy riêng |

### Tính bằng ví dụ

```graphql
query Example {
  viewer {
    friends(first: 5) {
      id
      friends(first: 3) {
        name
      }
    }
  }
}
```

Dùng policy trên:

\[
\begin{aligned}
C(\mathrm{friends}(3)) &= 3 + 3 \times 1 = 6\\
C(\mathrm{friends}(5)) &= 3 + 5 \times (1+6)=38\\
C(\mathrm{viewer}) &= 2 + 38 = 40
\end{aligned}
\]

Đây là **đơn vị cost do ứng dụng định nghĩa**, không phải 40 ms, 40 SQL queries hay 40 CPU instructions. Muốn cost có ích, phải **calibrate** weights bằng telemetry và worst-case fixtures.

## 6. Cardinality: upper bound phải được thực thi

Một field list cần biết **tối đa bao nhiêu phần tử** có thể xuất hiện dưới một parent. Các nguồn cardinality gồm:

- `first`/`last` của cursor pagination.
- `limit`/`pageSize` đã được validate.
- Số phần tử cố định theo schema/business contract.
- Hard cap per user/tenant/role.
- Policy cho các quan hệ không phân trang.
- Upper bound theo database/business domain khi có chứng minh.

### Anti-pattern

```graphql
type Query {
  orders: [Order!]!
}

type Order {
  items: [OrderItem!]!
}
```

Nếu không có limit ở `orders` hoặc `items`, cost analysis khó có upper bound đáng tin. Dùng một số mặc định nhỏ trong estimator nhưng resolver trả danh sách không giới hạn là **underestimation nguy hiểm**.

### Bổ sung contract

```graphql
type Query {
  orders(first: Int = 20): [Order!]!
}

type Order {
  items(first: Int = 20): [OrderItem!]!
}
```

Tuy nhiên SDL `first: Int = 20` **không tự đặt maximum**. Resolver phải từ chối hoặc clamp theo một policy rõ, và estimator phải dùng **cùng bounds**. Nếu silently clamp, các clients có thể không biết request bị thay đổi; với security-sensitive workloads nên trả validation error minh bạch.

### Scalar cũng có chi phí

Một string field `content` hoặc `description` có thể trả nhiều MB. Ngoài list count cần **field output byte limits**, database row/materialization budgets và response size quotas.

## 7. Pagination variables, defaults, null và coercion

Các trường hợp dễ ước lượng sai:

```graphql
query Paged($n: Int = 5) {
  viewer {
    friends(first: $n) { id }
  }
}
```

- Nếu client truyền `{"n": 20}`, cost phải dùng 20, không dùng default 5.
- Nếu không truyền `n`, GraphQL variable definition có default 5.
- Nếu client truyền `{"n": null}`, đây **không giống** biến bị bỏ qua. Policy nên reject null hoặc có semantics rõ.
- Nếu field argument mặc định 20 và operation bỏ argument, estimator phải dùng default **khớp với execution**.
- Nếu biến bị truyền kiểu string `"20"` thay vì integer, không dựa vào type coercion tùy tiện.
- Với `-1`, `0`, float hoặc số quá lớn, reject theo business contract.
- Nếu schema dùng custom scalar pagination, bảo đảm **cost estimator và resolver dùng cùng parser/coercer**.

### Quy trình khuyến nghị

1. Parse và validate document với schema.
2. Coerce variables/arguments theo GraphQL schema và policy.
3. Reject missing/null/out-of-range values hoặc dùng defaults đã xác định.
4. Dùng **effective coerced arguments** để tính cost.
5. Chỉ sau cost/admission PASS mới thực hiện resolvers.
6. Resolver **lặp lại enforcement** của maximum page size để giữ upper bound.
7. Không để một execution path bypass validation rồi vẫn tin estimator.

**Raw variable map không phải nguồn thẩm quyền đã được validate.** Với thư viện production, dùng API/coercion semantics của framework hoặc bộ validator được kiểm chứng.

## 8. Aliases: một field có thể bị gọi nhiều lần

```graphql
query RepeatedLookup {
  first: user(id: "demo_a") { id }
  second: user(id: "demo_b") { id }
  third: user(id: "demo_c") { id }
}
```

Aliases cho phép chọn cùng field với arguments khác nhau trong một selection set. Một AST estimator chỉ đếm **field name duy nhất** có thể đánh giá quá thấp. Mỗi alias/selection có thể gây công việc riêng.

### Những điều cần lưu ý

- Aliases không bị coi là injection chỉ vì client được quyền đặt tên.
- Same field selections có thể được GraphQL execution **merge** nếu response key/arguments/type compatible. Một estimator cộng cost cho mỗi AST occurrence có thể **overestimate**, nhưng thường an toàn hơn undercount.
- Nếu implementation đếm alias trong AST, giới hạn số alias phải thực thi trên **operation được chọn và fragment expansion**, không đơn thuần count text trong query.
- Fragments có thể lặp cùng selections ở nhiều nơi; cost algorithm cần hiểu **đường thực thi**, không chỉ số fragment definitions.
- Mỗi resolver có thể dùng DataLoader/cache làm chi phí thực giảm, nhưng limit không được dựa vào một cache “có thể hit”.
- Multi-query batching ở transport có thể cộng thêm số lần execution ngoài aliases.

### Hai giới hạn khác nhau

**Alias count** giúp chặn quá nhiều variations và response key overhead. **Weighted cost** đánh giá tổng công việc; không thay thế nhau.

## 9. Fragments và inline fragments: không đếm bằng regex

```graphql
fragment BasicUser on User {
  id
  name
}

query ReuseFragment {
  viewer {
    friends(first: 10) {
      ...BasicUser
    }
  }
}
```

Một phép đếm tìm `id`/`name` trong text có thể thấy fields chỉ một lần, nhưng thực tế fields được resolve trên tối đa 10 users.

### Checklist xử lý AST fragments

1. Parse/validate toàn bộ document trước khi estimation.
2. Xây registry theo tên fragment definition.
3. Khi gặp fragment spread, đi theo selection set của fragment ở **vị trí sử dụng**.
4. Phân biệt inline fragment và type condition trên interface/union/concrete types.
5. Ngăn hoặc reject fragment cycles ngay cả khi chuẩn validation đã phát hiện, như defense in depth.
6. Không tính một fragment definition chưa được sử dụng như root work; trừ khi policy muốn tính parsing/validation overhead riêng.
7. Với mutually exclusive type conditions, estimator có thể tính **max branch**, nhưng một estimator đơn giản có thể **cộng các nhánh** để bảo thủ.
8. Tránh một thuật toán quá đắt khi một fragment được dùng lặp: đặt AST/expansion/compute budgets.
9. Đối chiếu operationName; multiple operations không đồng nghĩa execute tất cả trong một request.
10. Nếu parser/framework hỗ trợ GraphQL incremental delivery, tính cả fragments được defer/stream như tổng chi phí cuối cùng.

**Không suy một fragment đã được “tính cost một lần” nghĩa mọi nơi nó được spread đều miễn phí.**

## 10. Interfaces, unions và type-conditioned selections

```graphql
interface Node {
  id: ID!
}

type User implements Node {
  id: ID!
  friends(first: Int = 10): [User!]!
}

type Article implements Node {
  id: ID!
  body: String!
}

type Query {
  nodes(first: Int = 10): [Node!]!
}
```

Một client có thể query:

```graphql
query AbstractItems {
  nodes(first: 10) {
    id
    ... on User {
      friends(first: 10) { id }
    }
    ... on Article {
      body
    }
  }
}
```

### Cost policy

- Mỗi item trong list có thể là một runtime concrete type.
- Một estimator có type awareness có thể dùng **maximum eligible branch cost** cho từng item.
- Nếu mỗi field cùng selection set thuộc các mutually exclusive type conditions, việc cộng cả branches là overestimate nhưng có thể chấp nhận nếu documented.
- Không nên đánh giá thấp chỉ vì **schema declared type là interface** và field nặng chỉ xuất hiện bên dưới `... on User`.
- Khi schema có custom abstract types, library estimator phải hiểu GraphQL type semantics; nếu không, **fail closed** hoặc bảo thủ tính worst case.
- Authorization và field-level privacy vẫn phải chạy trong resolver, kể cả query cost PASS.

## 11. Depth và recursion guardrails

Một schema self-referential có thể cho query đi rất sâu:

```graphql
type Category {
  id: ID!
  children(first: Int = 10): [Category!]!
}
```

### Tại sao cần depth limit riêng?

- Chặn stack recursion và planner traversal quá sâu.
- Dễ giải thích và đo tương đối ổn định.
- Giảm nguy cơ một query làm parser/validator/estimator tốn quá nhiều recursion.
- Giúp loại bỏ inputs có nested structures vô lý với use case.

Nhưng depth limit cần định nghĩa:

- Depth bắt đầu từ **operation root** hay từ field đầu?
- Fragment spreads có tính thêm depth nhân tạo hay chỉ fields bên trong?
- `__typename`, introspection và directives được tính thế nào?
- Có xử lý fields được skip/include do variables không?
- Với subscriptions, root field đặc biệt có semantics gì?
- Có nhất quán giữa cost tool và GraphQL execution không?

### Guardrails khác cần đi cùng

- Max total AST tokens.
- Max selection nodes / field occurrences.
- Max expanded fragment visits.
- Max alias count.
- Max depth theo **field nesting**.
- Max pagination per list.
- Max total estimated cost.
- Max response bytes và runtime limits.

Một parser “safe” nhưng tạo AST rất lớn vẫn có thể tiêu tài nguyên nếu request bytes/tokens chưa bị chặn.

## 12. Truy vấn đa operation, batching và transport

GraphQL document có thể chứa **nhiều operation definitions**, nhưng một GraphQL request thường thực thi **một operation được chọn bằng operationName**. Nếu document có nhiều operations mà không chỉ định đúng operation, GraphQL runtime phải báo lỗi chứ không tự execute toàn bộ.

```graphql
query Lightweight {
  viewer { id }
}

query Heavy {
  viewer {
    friends(first: 50) {
      friends(first: 50) { id }
    }
  }
}
```

### Những tình huống cần review

- Nếu attacker chỉ định `operationName: "Heavy"`, estimator phải tính **Heavy**, không lấy operation đầu tiên.
- Nếu operationName thiếu hoặc không hợp lệ, không đo một operation rồi execute operation khác.
- Với GraphQL **HTTP batching** (ví dụ body array chứa nhiều operations), mỗi item có cost riêng và **tổng batch phải chịu giới hạn**.
- Một client có thể gửi nhiều requests đồng thời; per-request budget không chặn distributed/parallel DoS.
- Nếu API gateway/GraphQL server hỗ trợ APQ/persisted queries, phải xác minh hash/operation/variables trước execution.
- Nếu có query deduplication, cache và batching, chúng là performance optimizations, không thay hard quotas.

### Admission policy phân tầng

```text
Per operation: cost <= 200
Per HTTP batch: sum(costs) <= 500
Per principal: cost-token budget / time window
Per tenant: aggregate cost-token budget
Per service: global concurrency + CPU/DB pool quotas
```

Các số trong ví dụ **không phải khuyến nghị universal**; cần đo workload, nhu cầu người dùng và tài nguyên thực tế.

## 13. Introspection, persisted queries và trusted clients

**Introspection** giúp tooling/schema discovery, nhưng các introspection fields `__schema`/`__type` có thể tạo nhiều output và chi phí. Một số deployment giới hạn introspection ở production vì policy; song **tắt introspection không phải biện pháp chặn DoS hoặc injection đầy đủ**.

### Persisted queries

Một mô hình hữu ích là:

- Server sở hữu **allowlist các operation texts/hashes đã review**.
- Client chỉ gửi operation ID/hash và variables.
- Server đối chiếu hash với đúng persisted document và version.
- Cost của operation có thể được precompute, **nhưng runtime multipliers từ variables vẫn cần validate**.
- Có cache invalidation/versioning khi schema, resolvers hoặc cost policy thay đổi.
- Auth/field-level permissions vẫn phải áp cho mỗi execution.

### APQ không tự là allowlist

**Automatic Persisted Queries (APQ)** trong một số framework cho phép client **đăng ký query mới** bằng cách gửi full document khi hash chưa biết. Nếu tất cả clients đều có thể đăng ký query tùy ý, APQ giảm bandwidth nhưng **không tạo allowlist security**. Muốn allowlist phải kiểm soát việc **đăng ký và chấp thuận** operation ở server/CI.

### Cẩn trọng về hash

Hash query text xác minh identity của một chuỗi bytes/canonical representation nhất định, không chứng minh query thuộc quyền principal. Không coi `sha256` đúng format là một authorization token.

## 14. GraphQL input injection không biến mất nhờ complexity limit

Cost guard chỉ ngăn query quá tốn. Các ranh giới injection vẫn phải được kiểm tra:

| GraphQL input | Rủi ro downstream | Defense cần có |
| --- | --- | --- |
| `userId`/`tenantId` | BOLA/IDOR, mass read | Authenticated principal + object ACL |
| `search` | SQL full-text/query fragments | Parameterized SQL/typed query builder |
| `filter` object | NoSQL operator injection | Allowlisted fields/operators |
| `sort` enum/string | Raw SQL identifier | Map enum → server-owned column |
| `filePath` | Path traversal/command injection | Opaque ID + authorization + safe APIs |
| `url` | SSRF/open redirect | Resource registry/URL/DNS/egress policy |
| `html`/description | Stored XSS | Context-aware output encoding/sanitizer |
| `template` | Server-side template injection | Trusted template source + data binding |
| `xml` | XXE/XPath injection | Hardened XML parser + XPath binding |
| `instructions`/tool output | Prompt injection | Broker, provenance, tool permissions |

**Hai check độc lập:** một operation cost `50` có thể bị từ chối vì caller không có quyền; một operation cost `500` phải bị từ chối vì vượt ngân sách dù caller được phép xem mọi records.

### Thứ tự quan trọng

Không chạy một resolver trước khi complexity, authorization admission và variable coercion đạt điều kiện. Nếu framework có custom directives/hooks/validation rules chạy code có side effects, cần audit chúng riêng và đảm bảo không có pre-execution I/O ngoài ý định.

## 15. Thiết kế cost policy gắn với schema, không gắn với raw query text

Để tránh ước lượng theo keyword, một chính sách có thể gắn cost vào **tên type + field**:

```graphql
type Query {
  viewer: User!
  search(first: Int = 10): [Item!]!
}

type User {
  id: ID!
  name: String!
  friends(first: Int = 10): [User!]!
}

type Item {
  id: ID!
  title: String!
}
```

Giả sử application-defined policy:

```json
{
  "Query.viewer": { "base": 2 },
  "Query.search": {
    "base": 8,
    "list": true,
    "arg": "first",
    "default": 10,
    "max": 50
  },
  "User.id": { "base": 1 },
  "User.name": { "base": 1 },
  "User.friends": {
    "base": 3,
    "list": true,
    "arg": "first",
    "default": 10,
    "max": 50
  },
  "Item.id": { "base": 1 },
  "Item.title": { "base": 1 }
}
```

**Contract của policy:**

- Mọi field có thể truy vấn phải có rule rõ. Không biết cách tính thì **reject trước execution**, không gán cost bằng 0.
- Cost của các list fields dùng upper bound `first` và **resolver phải enforce max 50**.
- Cost ước tính độc lập với cache hit/miss; nếu cần discount cho cached operation, phải có guarantee và monitoring đáng tin.
- Chính sách phải cập nhật khi thêm field, đổi resolver sang remote service, thay DB query plan hoặc pagination semantics.
- Root query fields, mutations và subscriptions có mô hình chi phí riêng.
- Không để client tự gửi trọng số cost hoặc sửa `max` qua GraphQL variables.
- Với abstract types, directive-driven selections và multi-runtime providers, dùng estimator/schema annotations được kiểm chứng thay vì copy một ví dụ giản lược.

### Chọn limits trên nhiều tầng

Một policy có thể gồm `maxCost`, `maxDepth`, `maxSelections`, `maxAliases`, `maxTokens` và `maxInputBytes`. **Cost là một số tổng hợp; các giới hạn cấu trúc giúp bảo vệ chính estimator**.

## 16. GraphQL.js: chuẩn bị schema và chính sách ví dụ

Đoạn code minh họa sử dụng các khái niệm công khai của **GraphQL.js** như `parse`, `validate`, `getOperationAST`, `getNamedType` và `valueFromASTUntyped`. Đây là một **estimator học thuật** chỉ hỗ trợ các concrete object types của schema nhỏ, query operations, fragments trên đúng concrete type và `@include`/`@skip` bằng cách **tính cả nhánh**. Những ca khác phải fail closed hoặc dùng thư viện estimator hỗ trợ đầy đủ.

```js
// complexity.js
import {
  buildSchema,
  getNamedType,
  getOperationAST,
  isObjectType,
  Kind,
  parse,
  validate,
  valueFromASTUntyped,
} from "graphql";

export const schema = buildSchema(`
  type Query {
    viewer: User!
    search(first: Int = 10): [Item!]!
  }

  type User {
    id: ID!
    name: String!
    friends(first: Int = 10): [User!]!
  }

  type Item {
    id: ID!
    title: String!
  }

  type Mutation {
    noop: Boolean!
  }
`);

const RULES = Object.freeze({
  "Query.viewer": { base: 2 },
  "Query.search": {
    base: 8, list: true, arg: "first",
    defaultFirst: 10, maxFirst: 50,
  },
  "User.id": { base: 1 },
  "User.name": { base: 1 },
  "User.friends": {
    base: 3, list: true, arg: "first",
    defaultFirst: 10, maxFirst: 50,
  },
  "Item.id": { base: 1 },
  "Item.title": { base: 1 },
});

const LIMITS = Object.freeze({
  maxSourceBytes: 16 * 1024,
  maxTokens: 1000,
  maxDepth: 8,
  maxSelections: 120,
  maxAliases: 24,
  maxCost: 200,
});

export class QueryRejected extends Error {
  constructor(code) {
    super(code);
    this.name = "QueryRejected";
  }
}

function fail(code) {
  throw new QueryRejected(code);
}
```

**Lưu ý về template literal:** dấu backtick của JavaScript trong code trên biểu diễn SDL string literal, không liên quan dynamic SQL/template injection; schema là **trusted constant**. Khi đặt code trong module thực, import của thư viện `graphql` và phiên bản của framework phải phù hợp.

### Quy tắc fail-closed

Vì estimator dưới đây **không hỗ trợ mutation/subscription/abstract type selection**, nó sẽ từ chối những operation đó. Production **không được tự fallback sang execution không có cost guard** nếu gặp một case không hỗ trợ.

## 17. GraphQL.js: đọc page size và variables nhất quán

Trước khi ước lượng, phải xác định **effective variables**. Ví dụ này đọc defaults của operation variables và **reject biến không khai báo hoặc thiếu giá trị**. Nó không thay GraphQL variable coercion hoàn chỉnh; production cần dùng đúng validation/coercion API của framework.

```js
// Thêm vào complexity.js

function effectiveVariables(operation, supplied) {
  if (supplied === null || typeof supplied !== "object" ||
      Array.isArray(supplied)) {
    fail("INVALID_VARIABLE_MAP");
  }

  const result = Object.create(null);
  const definitions = operation.variableDefinitions ?? [];
  const known = new Set();

  for (const def of definitions) {
    const name = def.variable.name.value;
    known.add(name);

    if (Object.hasOwn(supplied, name)) {
      result[name] = supplied[name];
    } else if (def.defaultValue != null) {
      result[name] = valueFromASTUntyped(def.defaultValue);
    } else {
      // Conservative: từ chối cả nullable variable bỏ trống.
      fail("VARIABLE_NOT_PROVIDED");
    }
  }

  for (const key of Object.keys(supplied)) {
    if (!known.has(key)) {
      fail("UNKNOWN_VARIABLE");
    }
  }

  return result;
}

function pageMultiplier(node, rule, vars) {
  const argument = node.arguments?.find(
    (arg) => arg.name.value === rule.arg
  );

  let requested = rule.defaultFirst;

  if (argument != null) {
    const valueNode = argument.value;
    if (valueNode.kind === Kind.VARIABLE) {
      const variableName = valueNode.name.value;
      if (!Object.hasOwn(vars, variableName)) {
        fail("VARIABLE_NOT_PROVIDED");
      }
    }
    requested = valueFromASTUntyped(valueNode, vars);
  }

  if (!Number.isSafeInteger(requested) ||
      requested < 1 || requested > rule.maxFirst) {
    fail("PAGE_SIZE_OUT_OF_RANGE");
  }
  return requested;
}
```

### Những trường hợp chủ động bị từ chối

- `first: null`, `first: 0`, negative, float, over-limit.
- Biến pagination không được cung cấp và không có operation default.
- Biến thừa, để tránh caller và estimator hiểu hai sets variables khác nhau.
- Boolean/string/object thay số nguyên.

### Một số giới hạn đã biết

1. Việc không cho omitted nullable variables là **policy conservative**, không phải yêu cầu của GraphQL specification.
2. Nếu schema có default argument khác `defaultFirst`, hoặc resolver dùng một max khác, policy phải được đồng bộ. Trong ví dụ cả hai là 10 và 50.
3. GraphQL variable coercion xử lý input object/custom scalar/enum semantics; đoạn code này chỉ minh họa `Int` pagination trong schema nhỏ.
4. `valueFromASTUntyped` tạo giá trị không gắn hoàn toàn với type; production cần dùng **effective coerced variable values** của GraphQL execution cùng validator.
5. Các biến thuộc argument khác nhưng không ảnh hưởng list size có thể cần kiểm tra riêng theo schema và authorization.
6. `Number.isSafeInteger` là invariant ở JavaScript runtime; đừng dùng một check truthiness để thay thế.

**Nếu cost estimator không biết chắc giá trị nhân, dùng upper bound hoặc reject. Đừng dùng zero/default thấp có thể gây underestimation.**

## 18. GraphQL.js: traversal có quota và kiểm tra fragments

Đoạn tiếp theo tiếp tục cùng module `complexity.js`. Nó **cộng cost của tất cả selections** (kể cả fields bị `@skip` hoặc `@include` loại ở runtime). Đây là overestimate có chủ đích để không dựa vào directive condition chưa được thực thi.

```js
// Thêm vào complexity.js

function addCost(a, b) {
  if (!Number.isSafeInteger(a) ||
      !Number.isSafeInteger(b) ||
      a < 0 || b < 0 ||
      a > LIMITS.maxCost ||
      b > LIMITS.maxCost - a) {
    fail("COMPLEXITY_LIMIT");
  }
  return a + b;
}

function multiplyCost(n, childCost) {
  if (!Number.isSafeInteger(n) || n < 1 ||
      !Number.isSafeInteger(childCost) || childCost < 0 ||
      childCost > Math.floor(LIMITS.maxCost / n)) {
    fail("COMPLEXITY_LIMIT");
  }
  return n * childCost;
}

function estimateSelectionSet(
  set, parentType, fragments, vars, state, depth, stack
) {
  if (!isObjectType(parentType)) {
    fail("UNSUPPORTED_ABSTRACT_OR_NON_OBJECT_TYPE");
  }

  let cost = 0;

  for (const selection of set.selections) {
    state.visited += 1;
    if (state.visited > LIMITS.maxSelections) {
      fail("SELECTION_LIMIT");
    }

    if (selection.kind === Kind.FIELD) {
      const fieldName = selection.name.value;
      const nextDepth = depth + 1;
      if (nextDepth > LIMITS.maxDepth) {
        fail("DEPTH_LIMIT");
      }

      if (selection.alias) {
        state.aliases += 1;
        if (state.aliases > LIMITS.maxAliases) {
          fail("ALIAS_LIMIT");
        }
      }

      if (fieldName === "__typename") {
        if (selection.selectionSet) {
          fail("INVALID_TYPENAME_SELECTION");
        }
        cost = addCost(cost, 1);
        continue;
      }

      const def = parentType.getFields()[fieldName];
      const rule = RULES[parentType.name + "." + fieldName];
      if (def == null || rule == null) {
        fail("NO_COST_RULE");
      }

      let childCost = 0;
      if (selection.selectionSet) {
        const childType = getNamedType(def.type);
        if (!isObjectType(childType)) {
          fail("UNSUPPORTED_CHILD_TYPE");
        }
        childCost = estimateSelectionSet(
          selection.selectionSet, childType,
          fragments, vars, state, nextDepth, stack
        );
      }

      const multiplier = rule.list
        ? pageMultiplier(selection, rule, vars)
        : 1;

      cost = addCost(
        cost,
        addCost(rule.base, multiplyCost(multiplier, childCost))
      );
      continue;
    }

    if (selection.kind === Kind.FRAGMENT_SPREAD) {
      const name = selection.name.value;
      const fragment = fragments.get(name);
      if (fragment == null || stack.has(name)) {
        fail("INVALID_FRAGMENT");
      }

      // Scope intentionally supports only exact concrete types.
      if (fragment.typeCondition.name.value !== parentType.name) {
        fail("UNSUPPORTED_FRAGMENT_TYPE_CONDITION");
      }

      const nextStack = new Set(stack);
      nextStack.add(name);
      cost = addCost(cost, estimateSelectionSet(
        fragment.selectionSet, parentType, fragments,
        vars, state, depth, nextStack
      ));
      continue;
    }

    if (selection.kind === Kind.INLINE_FRAGMENT) {
      if (selection.typeCondition &&
          selection.typeCondition.name.value !== parentType.name) {
        fail("UNSUPPORTED_INLINE_FRAGMENT_TYPE");
      }
      cost = addCost(cost, estimateSelectionSet(
        selection.selectionSet, parentType,
        fragments, vars, state, depth, stack
      ));
      continue;
    }

    fail("UNSUPPORTED_SELECTION");
  }

  return cost;
}
```

### Những invariants quan trọng

- Mỗi field occurrence và mỗi fragment expansion đều được tính; repeated aliases không miễn phí.
- `state.visited` giới hạn số lần duyệt **sau mở rộng fragments**, ngoài token limit khi parse.
- Fragment cycles bị từ chối; GraphQL schema validation cũng cần chạy trước estimator.
- Chỉ chấp nhận fragment type condition đúng bằng concrete `parentType.name`.
- Nếu gặp interfaces/unions hoặc conditional abstract branches, **reject** thay vì đánh giá thấp.
- `__typename` cost 1, nhưng introspection fields `__schema` và `__type` không có rule nên bị reject theo policy ví dụ.
- `@include`/`@skip` **không giảm cost** trong estimator, tức ước lượng bảo thủ.
- Một field selection trùng có thể được GraphQL execution merge; cộng cả occurrences tạo overestimate nhưng hạn chế undercount.
- `addCost` và `multiplyCost` ngăn **integer overflow** hoặc cost vượt ngưỡng bằng bounded arithmetic.
- Một parent field list có thể có cardinality thực tế ít hơn multiplier; cost được coi như **ngân sách upper bound**.
- `state` phải được tạo **mới mỗi operation**, không dùng global mutable counters giữa requests.

**Không copy thuật toán này như một estimator tổng quát cho mọi GraphQL schema.** Các type conditions, directives khác, custom scalars, @defer/@stream, schema changes và resolver behavior cần giải pháp riêng hoặc thư viện được kiểm chứng.

## 19. GraphQL.js: điểm chặn trước execution

Chỉ sau khi document parse, GraphQL validate và estimator pass, hệ thống mới được **xem xét** cấp phép execution. Broker/HTTP layer vẫn phải thực thi user/tenant cost budget, authentication và limits khác.

```js
// Thêm vào complexity.js

export function estimateQueryCost(
  source, suppliedVariables = {}, operationName = undefined
) {
  if (typeof source !== "string" ||
      Buffer.byteLength(source, "utf8") === 0 ||
      Buffer.byteLength(source, "utf8") > LIMITS.maxSourceBytes) {
    fail("SOURCE_SIZE_LIMIT");
  }

  let document;
  try {
    document = parse(source, {
      maxTokens: LIMITS.maxTokens,
    });
  } catch {
    fail("INVALID_DOCUMENT");
  }

  // Guard AST shape trước khi chạy schema validation tốn CPU.
  assertAstShapeBudget(document);
  const validationErrors = validate(schema, document);
  if (validationErrors.length !== 0) {
    fail("GRAPHQL_VALIDATION_FAILED");
  }

  const operation = getOperationAST(document, operationName);
  if (operation == null) {
    fail("MISSING_OR_AMBIGUOUS_OPERATION");
  }
  if (operation.operation !== "query") {
    fail("ONLY_QUERY_SUPPORTED");
  }

  const vars = effectiveVariables(operation, suppliedVariables);

  const fragments = new Map();
  for (const definition of document.definitions) {
    if (definition.kind === Kind.FRAGMENT_DEFINITION) {
      fragments.set(definition.name.value, definition);
    }
  }

  const state = { visited: 0, aliases: 0 };
  const cost = estimateSelectionSet(
    operation.selectionSet,
    schema.getQueryType(),
    fragments,
    vars,
    state,
    0,
    new Set()
  );

  return Object.freeze({
    cost,
    visits: state.visited,
    aliases: state.aliases,
  });
}
```

### Đặt vào pipeline đúng chỗ

```js
// Pseudocode orchestration: minh họa thứ tự,
// không phải server đã được dựng đầy đủ.
const assessed = estimateQueryCost(
  request.query, request.variables, request.operationName
);

await costLimiter.reserve({
  principalId: trustedPrincipal.id,
  tenantId: trustedPrincipal.tenantId,
  units: assessed.cost,
});

await enforceApplicationAuthorization(trustedPrincipal);
const result = await executeGraphqlWithDeadline(request);
```

Những tên `costLimiter`, `enforceApplicationAuthorization`, `executeGraphqlWithDeadline` là **interfaces giả định**. Trong code thật phải đảm bảo GraphQL execution dùng **chính document/operation/variables đã kiểm tra**, không parse một request khác sau admission.

### Những trường hợp code từ chối có chủ đích

- Unknown schema fields hoặc invalid GraphQL syntax.
- Multiple operations không có `operationName` hợp lệ.
- Mutation/subscription (cần policy riêng).
- Introspection fields chưa được gán cost.
- Fragment type condition khác concrete object type hiện tại.
- Abstract child type hoặc field chưa có cost rule.
- Out-of-range pagination, invalid/missing variables.
- Cost/depth/selection/alias vượt budget.

### Giới hạn đặc biệt của example

- Không có resolver implementation; code chỉ **ước lượng AST**.
- Không hỗ trợ application-level `@defer`/`@stream` và extension directives có processing semantics khác.
- Không tự enforce authorization, SQL parameterization, response byte limit hoặc timeouts.
- Không làm token bucket thực tế, distributed concurrency control hay counters atomically.
- Không bảo đảm GraphQL library version đang dùng expose mọi API giống snippet; pin và kiểm thử trên exact version.
- **Validation cũng tốn CPU**; cần ingress limits và concurrency guard trước parse/validate.

## 20. GraphQL.js: test cost, aliases, fragments và variables

Sau khi lưu estimator ở `complexity.js`, có thể viết unit tests bằng Vitest. Đây là **ví dụ học thuật**, không được thực thi trong Step 4.

```js
// complexity.test.js
import { describe, expect, it } from "vitest";
import { estimateQueryCost } from "./complexity.js";

describe("GraphQL complexity limit", () => {
  it("tính chi phí list lồng nhau", () => {
    const source = `
      query Example {
        viewer {
          friends(first: 5) {
            id
            friends(first: 3) { name }
          }
        }
      }
    `;

    expect(estimateQueryCost(source).cost).toBe(40);
  });

  it("từ chối fan-out nested vượt ngân sách", () => {
    const source = `
      query Expensive {
        viewer {
          friends(first: 50) {
            friends(first: 50) { id }
          }
        }
      }
    `;
    expect(() => estimateQueryCost(source))
      .toThrow("COMPLEXITY_LIMIT");
  });

  it("đếm aliases như các selections riêng", () => {
    const source = `
      query Aliases {
        a: viewer { id }
        b: viewer { id }
        c: viewer { id }
      }
    `;
    expect(estimateQueryCost(source).cost).toBe(9);
  });

  it("đếm fragment được spread tại nơi dùng", () => {
    const source = `
      fragment Basic on User { id }
      query ViaFragment {
        viewer {
          friends(first: 5) { ...Basic }
        }
      }
    `;
    expect(estimateQueryCost(source).cost).toBe(10);
  });

  it("dùng giá trị variable thực thay vì default", () => {
    const source = `
      query Paged($n: Int = 5) {
        viewer { friends(first: $n) { id } }
      }
    `;

    expect(estimateQueryCost(source, { n: 12 }).cost)
      .toBe(2 + 3 + 12);
    expect(estimateQueryCost(source, {}).cost)
      .toBe(2 + 3 + 5);
  });

  it.each([0, -1, 51, null, "20", 2.5])(
    "reject page size không hợp đồng: %s",
    (n) => {
      const source = `
        query Paged($n: Int) {
          viewer { friends(first: $n) { id } }
        }
      `;
      expect(() => estimateQueryCost(source, { n }))
        .toThrow();
    }
  );

  it("không tự đo operation đầu tiên rồi chạy operation sau", () => {
    const source = `
      query Cheap { viewer { id } }
      query Selected { viewer { friends(first: 3) { id } } }
    `;

    expect(() => estimateQueryCost(source))
      .toThrow("MISSING_OR_AMBIGUOUS_OPERATION");
    expect(
      estimateQueryCost(source, {}, "Selected").cost
    ).toBe(8);
  });

  it("reject introspection chưa có policy", () => {
    const source = `
      query SchemaInfo {
        __schema { queryType { name } }
      }
    `;
    expect(() => estimateQueryCost(source))
      .toThrow("NO_COST_RULE");
  });

  it("reject mutation hợp lệ vì policy chỉ cho query", () => {
    const source = "mutation { noop }";
    expect(() => estimateQueryCost(source))
      .toThrow("ONLY_QUERY_SUPPORTED");
  });
});
```

### Kiểm tra test oracle

- Nested first `5` và `3`: `2 + (3 + 5 × (1 + 3 + 3 × 1)) = 40`.
- Alias 3 lần: `3 × (2+1)=9`.
- Fragment `Basic` qua 5 users: `2 + (3+5 × 1)=10`.
- Variable `n=12`: `2+3+12=17`.
- Missing operationName với two operations: reject.
- Introspection: GraphQL schema validation có thể cho phép introspection, nhưng **cost policy không có rule** nên reject.
- Mutation example dùng field `noop` hợp lệ trong schema của demo, nên test xác nhận **operation-type policy** từ chối trước execution bằng reason `ONLY_QUERY_SUPPORTED`, không bị lẫn với lỗi GraphQL validation.

**Không dùng kết quả test trên để kết luận mọi schema/operation được bảo vệ.** Đây là test của estimator nhỏ, không thay resolver integration và actual workload budgets.

## 21. Kiểm tra output size và response serialization

Ngay cả query cost nhỏ có thể trả text rất lớn nếu field content không bị giới hạn. Ví dụ:

```graphql
query BigText {
  viewer {
    name
  }
}
```

Nếu `name` do bug/legacy data trả string hàng megabytes, field cost = 1 không phản ánh network bytes/serialization. Do đó:

- Giới hạn size của data fields theo business/schema contract.
- Dùng pagination hoặc truncation policy cho long-form content.
- Đặt response byte budget trước/đang serialize khi runtime hỗ trợ.
- Giới hạn `errors[].message` và GraphQL `extensions`; không echo raw SQL, stack hoặc secret.
- Nếu response đã viết partial bytes, **cancellation và error semantics** phải được xét theo transport.
- Với file export, dùng job/workflow có quota riêng thay vì “GraphQL query trả mọi bytes” trong memory.
- Nếu sử dụng compression, giới hạn cả compressed và uncompressed bytes; không coi gzip size nhỏ là ít work.

### Error envelope cũng là output sink

```json
{
  "errors": [
    {
      "message": "GraphQL operation exceeds the permitted cost.",
      "extensions": {
        "code": "QUERY_COMPLEXITY_LIMIT"
      }
    }
  ]
}
```

Không trả raw query text/variables chứa PII vào public errors hoặc logs. Status HTTP và GraphQL errors semantics phụ thuộc server implementation và protocol contract; ổn định hóa **internal reason code** và không tiết lộ field names nhạy cảm.

## 22. Rate limit theo estimated cost, không chỉ request count

Một HTTP request với cost 180 và một request cost 3 không tiêu tốn tương đương. Vì thế **rate limiter đếm số request đơn thuần không bảo vệ tốt trước expensive operations**.

### Cost-token bucket (khái niệm)

```text
Principal budget: 4000 cost units / minute
Tenant budget:    20000 cost units / minute
Global capacity:  concurrent execution slots

Request:
  estimatedCost = 150
  authenticate principal and tenant
  reserve 150 units atomically
  if budget insufficient -> reject before resolver
  else execute within deadline and per-resource limits
```

### Những vấn đề vận hành

1. Rate budget theo **principal và tenant**, không chỉ IP (NAT/shared proxies có thể gây sai).
2. Có **global concurrency/backpressure** để tránh hàng nghìn request rẻ chạy đồng thời.
3. Distributed limiter phải có atomic reservation hoặc cơ chế chống overspend, tránh race giữa server replicas.
4. Một query chi phí thấp nhưng backend bị lỗi/cache-miss vẫn có thể chậm; giữ timeout/DB quotas.
5. Dynamic quotas theo role/subscription có thể hợp lý, nhưng **role chỉ lấy từ trusted auth**, không từ GraphQL variables.
6. Có chính sách xử lý reserved cost khi request fail/cancel; tránh kiểu trả lại token không kiểm soát khiến attacker spam miễn phí.
7. Nếu bù trừ actual cost sau execution, không để client khai actualCost.
8. Không dùng query hash như principal identity.
9. Separate quotas cho introspection/tracing/export nếu các APIs được cấp riêng.
10. Có circuit breaker/retry policy với downstream services.

**Per-request limit + per-tenant cost rate + concurrency quota + timeout** là các lớp bổ sung, không có lớp nào thay được tất cả lớp khác.

## 23. Resolver execution: DataLoader và N+1 query problem

GraphQL nested fields có thể gây N+1 database calls:

```graphql
query Orders {
  orders(first: 50) {
    id
    customer { name }
  }
}
```

Nếu `customer` resolver gọi DB cho từng order, một request có thể tạo hàng chục truy vấn. **DataLoader batching** có thể gom nhiều loads trong một execution tick và cache theo request, nhưng:

- Không nên cache xuyên tenant nếu key không có authorization scope.
- Cache hits không được dùng như bảo đảm tuyệt đối để giảm cost upper bound.
- Batch DB calls vẫn có thể trả rất nhiều rows/bytes.
- Complex filters, joins và sort có query plan tốn kém.
- Một resolver gọi HTTP service khác cần timeout, retry budget và circuit breaker.
- GraphQL resolver code cần dùng parameterized SQL/typed NoSQL predicates; cost limit không chữa injection.
- Nested list budgets phải được enforce trong resolver, không chỉ estimator.
- DB user account nên least-privileged và có statement/lock/query timeout hợp lý.
- Request context nên mang deadline và cancellation tới downstream khi hỗ trợ.

### Ví dụ DataLoader theo request (pseudocode)

```js
function makeRequestLoaders({ db, trustedTenantId }) {
  return {
    userById: new DataLoader(async (ids) => {
      // Query với typed IDs và tenant scope.
      // Trả kết quả đúng thứ tự keys cho DataLoader.
      return batchFetchUsers(db, trustedTenantId, ids);
    }),
  };
}
```

`DataLoader` và `batchFetchUsers` là **dependencies/helper giả định**; ví dụ không phải implementation tự chạy được. Điểm quan trọng là **mỗi request có loader riêng**, và query logic vẫn phải enforce tenant scope.

### Đo actual cost

Theo dõi resolver invocation counts, DB query count/time, remote-call count/time và response bytes. Nếu estimated cost 20 nhưng actual DB calls thường 500, đó là **dấu hiệu policy drift hoặc N+1** cần sửa, không nên chỉ nâng maxCost để che vấn đề.

## 24. Bảo vệ cả parser và schema validator trước khi tính cost

Ở mục 19, sau khi `parse` trả AST, application gọi `validate(schema, document)`. Bước validation có thể tốn CPU/memory nếu document chứa quá nhiều selections. Vì vậy thêm một **pre-validation structural guard** không cần resolve type/fragment semantics, chỉ giới hạn AST shape trước khi gọi GraphQL schema validation.

```js
// Thêm vào complexity.js.
// Function declarations được hoist nên estimateQueryCost()
// ở trên có thể gọi hàm này.
function assertAstShapeBudget(document) {
  let selectionCount = 0;
  let aliasCount = 0;

  for (const definition of document.definitions) {
    if (!definition.selectionSet) {
      continue;
    }

    const pending = [{
      set: definition.selectionSet,
      depth: 0,
    }];

    while (pending.length !== 0) {
      const { set, depth } = pending.pop();

      for (const selection of set.selections) {
        selectionCount++;
        if (selectionCount > LIMITS.maxSelections) {
          fail("AST_SELECTION_LIMIT");
        }

        if (selection.kind === Kind.FIELD) {
          const fieldDepth = depth + 1;
          if (fieldDepth > LIMITS.maxDepth) {
            fail("AST_DEPTH_LIMIT");
          }

          if (selection.alias) {
            aliasCount++;
            if (aliasCount > LIMITS.maxAliases) {
              fail("AST_ALIAS_LIMIT");
            }
          }

          if (selection.selectionSet) {
            pending.push({
              set: selection.selectionSet,
              depth: fieldDepth,
            });
          }
          continue;
        }

        if (selection.kind === Kind.INLINE_FRAGMENT) {
          // Fragment wrapper không tự thêm field depth.
          pending.push({
            set: selection.selectionSet,
            depth,
          });
          continue;
        }

        if (selection.kind === Kind.FRAGMENT_SPREAD) {
          // Chỉ count spread ở preflight. Expanded visits
          // được giới hạn ở estimator sau validation.
          continue;
        }

        fail("UNSUPPORTED_AST_SELECTION");
      }
    }
  }
}
```

### Những gì guard này bảo vệ

- Giới hạn tổng **selection occurrences** trong toàn bộ document parsed, kể cả unused fragments/operations.
- Giới hạn depth trực tiếp trong selection sets, trước schema validation.
- Giới hạn alias occurrences.
- Dùng **iterative traversal** để không tạo call stack sâu ở chính guard.
- Không chạy resolver, không gọi network hoặc DB.
- Sau validation, cost estimator vẫn có guard **fragment expansion** riêng.

### Những điều chưa được bảo vệ

- Parser vẫn phải parse trước khi có AST; `maxSourceBytes` và `maxTokens` phải được áp trước/trong parse.
- Guard không duyệt đầy đủ mọi **argument values**, list/object literal nesting hay directive complexity; token budget giúp giới hạn tổng kích thước nhưng không thay mọi CPU/memory limit.
- Fragment spreads không được mở ở preflight. Complexity traversal sau validation chịu trách nhiệm mở và tính đúng cost.
- Với GraphQL schema rất lớn, validation vẫn có chi phí theo schema; cần concurrency/admission quotas.
- Nếu có custom validation rules với network/DB side effects, đó là một **thiết kế cần sửa**, không phải chi phí estimator có thể tự ngăn.
- Nếu GraphQL.js/framework version thay đổi parser options, cần kiểm chứng chính xác API trước deployment.

**Preflight AST guard + schema validation + cost estimator** bảo vệ ba lớp riêng, không nên chỉ giữ lớp cuối.

## 25. Mutation và side-effect workloads: có policy riêng

Mutation thường có chi phí và tác động khác query thông thường:

```graphql
type Mutation {
  createOrders(input: [CreateOrderInput!]!): [Order!]!
  sendNotifications(userIds: [ID!]!): NotificationReceipt!
}
```

Một mutation có input list chứa 1000 items có thể phát sinh 1000 database writes hoặc outbound messages dù selection set trả về chỉ một scalar.

### Cần cost model cho mutations

- Kiểm tra **số input records** và kích thước nested input objects.
- Weight theo loại write, expected database statements/rows, external calls và downstream jobs.
- Phân biệt transaction atomicity và partial-success semantics.
- Không cho mutation chạy trước permission/approval validation.
- Giới hạn **retries và idempotency** tránh duplicate writes.
- Tách high-impact actions khỏi generic query budget; có thể yêu cầu queue/background job hoặc approval.
- Nếu một request chứa nhiều root mutation fields, GraphQL execution thường thực hiện chúng **tuần tự** ở root, nhưng tổng side effects và cost vẫn cộng dồn.
- Nếu một client gửi many mutation operations qua HTTP batching, phải có **batch-level admission**.
- Ngay cả khi mutation cost PASS, field-level permissions và authorization vẫn áp ở từng record.

### Vì sao sample ở mục 16–19 reject mutations?

Code minh họa chỉ có `Query` và field policy đọc. Chấp nhận mutation không có policy sẽ khiến estimator đánh giá sai side effects. Production phải triển khai một cost path riêng hoặc **không cấp tính năng đó** cho endpoint này.

## 26. Subscriptions và WebSocket: không chỉ tính cost ban đầu

Một subscription có thể giữ connection rất lâu và phát ra nhiều events:

```graphql
type Subscription {
  messageAdded(roomId: ID!): Message!
}
```

Một lần subscription registration rẻ **không nghĩa** tổng chi phí thực hiện rẻ. Cần tính:

| Chi phí | Control |
| --- | --- |
| Connection setup/auth | Connection limit, authentication |
| Number of subscriptions | Per-principal/per-tenant quotas |
| Event fan-out | Max recipients/events per interval |
| Resolver per event | Bounded execution cost and deadlines |
| Payload size | Output bytes/event and stream quotas |
| Backpressure | Bounded buffers, slow-consumer disconnect |
| Connection lifecycle | Idle timeout, heartbeat, expiry/reauth |
| Authorization changes | Invalidate subscription when access revoked |
| Retry/reconnect | Rate limit and replay budgets |
| Storage/queues | Lag, retention, dead-letter policies |

Một client có thể mở nhiều subscriptions giống nhau trên cùng WebSocket hoặc nhiều connections. **Per-operation query complexity** không thay **connection/subscription lifecycle limits**.

### Đối với live queries/GraphQL over SSE

Nếu framework có live query/incremental transport, kiểm tra số lần re-execution, events phát ra và memory buffered; không chỉ ước lượng cost của một lần đọc.

## 27. @defer, @stream và incremental response delivery

Một framework có thể hỗ trợ **incremental delivery** qua `@defer` hoặc `@stream`. Chúng thay **thời điểm và cách gửi response**, nhưng không tự giảm **tổng lượng công việc**.

### Chính sách cần có

1. Tính **total eventual cost**, không chỉ initial response.
2. Giới hạn `initialCount`, total stream items và concurrent patches.
3. Đặt maximum duration/patch count/response bytes.
4. Với deferred fragment, tính chi phí khi fragment được thực hiện; không miễn phí vì đến muộn.
5. Nếu request bị disconnect, cancellation phải được propagate đến pending resolvers/jobs khi runtime hỗ trợ.
6. Đánh giá response cache, memory buffers và transport backpressure.
7. Kiểm tra introspection/cost library có hiểu semantics của directives không.
8. Nếu estimator không hỗ trợ incremental directives, **reject fail closed** cho endpoint đó hoặc dùng một implementation đã được kiểm chứng.

**Ví dụ GraphQL.js ở mục 16–19 không hỗ trợ chính sách incremental delivery.** Đừng tự bật @defer/@stream trong runtime mà giữ nguyên cost guard không biết tổng output.

## 28. GraphQL federation và nhiều subgraphs

Trong GraphQL federation hoặc schema stitching, một operation có thể được gateway phân phối thành nhiều subgraph requests. Complexity tại gateway không trực tiếp bằng tổng resource cost của tất cả downstream services.

### Rủi ro đặc thù

- Gateway nhìn một field nhưng phải gọi nhiều subgraphs để resolve representations.
- N+1 qua network ở entity resolution.
- Query planner sinh nhiều fetch groups.
- Field cost metadata giữa các teams không nhất quán.
- Một subgraph trả list lớn hơn bound mà gateway dùng.
- Error/retry ở gateway tạo duplicate network calls.
- Cache ở gateway làm latency dao động, khó chọn static weights.
- Client chỉ nhìn một HTTP request nhưng tạo multiple downstream requests.

### Thiết kế budget phân cấp

```text
Client operation
  -> gateway AST cost / tenant admission
  -> query plan cost budget
  -> subgraph A: its own depth + DB/CPU quotas
  -> subgraph B: its own request/timeout quotas
  -> gateway aggregate timeout and output byte limit
```

Cần tránh **tin cost của gateway thay cho local limits**. Subgraphs có thể được gọi từ client/service khác. Mỗi nơi sở hữu tài nguyên phải có authorization, input validation và execution budget phù hợp.

### Cân nhắc cost metadata

Nếu schema annotations truyền weight cho fields, hãy version chúng cùng schema và review khi resolver implementation thay đổi. GraphQL gateway không nên chấp nhận “cost: 0” do client gửi.

## 29. Resource budgets: database, process, HTTP và cache

Cost estimator là admission control; khi execution bắt đầu vẫn cần **hard runtime controls**.

| Resource | Ví dụ control |
| --- | --- |
| HTTP request | Body/header size, read timeout |
| GraphQL parser | Max source bytes/tokens/AST nodes |
| Cost analyzer | Depth/alias/fragment expansion/compute budget |
| Query execution | Deadline/cancellation, concurrency |
| Database | Statement timeout, connection pool cap, row limits |
| NoSQL | `maxTimeMS` hoặc driver-specific limits, bounded pipeline |
| External service | Request timeout, retry budget, circuit breaker |
| Cache | Key size, TTL, stampede protection, per-tenant scope |
| Memory | Worker limits, response size and pagination |
| CPU | Process/container CPU quotas, bounded algorithms |
| Logging | Log bytes and label cardinality limits |
| Queues | Job concurrency, retry and backlog quotas |

### Điều cần nhấn mạnh

- **Timeout của HTTP gateway không đảm bảo** một DB query hoặc background task đã dừng.
- GraphQL JS context cancellation tùy server framework; downstream API/DB driver phải nhận deadline nếu hỗ trợ.
- Ngắt connection không tự rollback side effects của mutation.
- ORM có parameterized values vẫn có thể thực hiện query rất đắt.
- DataLoader giảm N+1 nhưng không thay query cost limit.
- Query plan cache có thể cải thiện performance nhưng không tạo authorization.
- Nếu query bị từ chối vì cost, không nên có resolver call nào trước thời điểm reject.

## 30. Nhiều tenants và công bằng tài nguyên

Một tenant có thể hợp lệ yêu cầu analytics tốn tài nguyên, trong khi tenant khác chỉ cần lookup đơn giản. Nếu tất cả chia chung database/concurrency, một client có thể gây **noisy neighbor DoS**.

### Thiết kế quota

1. Xác thực principal/tenant **trước khi đặt per-tenant budget**.
2. Per-principal limits ngăn một user tạo quá nhiều operations.
3. Per-tenant aggregate limits tránh nhiều users cùng tenant vượt budget.
4. Global concurrency limit bảo vệ application/DB trong mọi tình huống.
5. Separate budgets cho queries, mutations, subscriptions và exports.
6. Có fairness/priority policy cho traffic hệ thống hoặc business critical.
7. Low-priority jobs có thể đưa sang queue với worker pool tách biệt.
8. Không để GraphQL variables quyết định `tenantId` của limiter.
9. Nếu một admin có quota cao, vẫn cần **hard max per operation** và timeouts.
10. Theo dõi per-tenant saturation có **cardinality controls** để không lộ IDs hoặc làm metric backend DoS.
11. Tránh cấp quota vô hạn cho một internal service chỉ vì nó nằm trong private network.
12. Khi nhiều gateway replicas, dùng distributed coordination phù hợp để tránh double spending cost tokens.

### Case

Một query `search(first:50)` có cost 58; 100 requests đồng thời có estimated total 5800. Nếu chỉ kiểm tra `cost <= 200` trên từng request, toàn bộ 100 requests đều pass. **Concurrency admission** và tenant/global budgets xử lý phần còn lại.

## 31. Calibrate field weights từ telemetry, không đoán mãi

Static weights như `User.id=1`, `search=8` chỉ là khởi điểm. Chúng cần được so với **actual resource measurements**.

### Những trường nên đo

| Signal | Giải thích |
| --- | --- |
| Estimated cost | Điểm trước execution |
| Resolver calls | Số lượt mỗi field được resolve |
| DB statements | Số query thực tế |
| DB execution time | Latency của DB, không chỉ client time |
| Returned rows/items | Cardinality thực so với bound |
| External HTTP calls | Fan-out và retry |
| Serialized response bytes | Memory/network impact |
| CPU time | Ước lượng actual compute |
| Peak heap/memory | Outliers |
| End-to-end latency | p50/p95/p99 |
| Timeout/cancellation | Resource limit hits |
| Query fingerprint | Nhóm operations không lộ raw values |
| Tenant/role tier | Phân tích fairness không lộ identity |

### Cách điều chỉnh

1. Thu thập dữ liệu từ workload **hợp lệ** và test fixtures worst-case.
2. Gom theo **operation shape/fingerprint**, không theo raw variables chứa PII.
3. Tìm operations có **actual cost / estimated cost** bất thường.
4. Kiểm tra resolver implementation: N+1, thiếu pagination, cache misses, slow joins.
5. Sửa code/DB indices trước khi chỉ tăng allowed cost.
6. Cập nhật field weights/version policy và chạy regression suite.
7. Theo dõi false rejects của người dùng hợp lệ.
8. Thử load/soak tests trong staging với quotas và mô hình concurrency thực tế.
9. Khi schema thay đổi, đặt rule mới là **review-required**, không tự gán 0.
10. Giữ giới hạn **hard upper bounds** ngay cả khi telemetry trung bình thấp.

### Không đồng nhất cost units với milliseconds

Một query có estimated cost 100 có thể nhanh khi cache hit và chậm khi DB load cao. Vì thế điều chỉnh cost là bài toán **capacity/risk calibration**, không phải chuyển đổi tuyến tính một-một sang thời gian.

## 32. Observability cho complexity limit

Một error “too complex” chỉ có ích khi service có telemetry để xác định điều gì đang bị chặn và có đang ảnh hưởng user hợp lệ hay không.

### Metrics đề xuất

| Metric | Ý nghĩa |
| --- | --- |
| `graphql_operations_received_total` | Volume theo operation type |
| `graphql_parse_rejected_total` | Source/token/AST errors |
| `graphql_validation_rejected_total` | Schema/variable errors |
| `graphql_complexity_rejected_total` | Cost/depth/alias/selections limits |
| `graphql_estimated_cost` histogram | Phân bố chi phí dự đoán |
| `graphql_actual_resolver_calls` | Work thực sau admission |
| `graphql_db_query_count` | N+1/fan-out indicator |
| `graphql_response_bytes` | Output size |
| `graphql_operation_duration_seconds` | p50/p95/p99 latency |
| `graphql_timeout_total` | Deadline/rate/resource violations |
| `graphql_rate_budget_rejected_total` | Per-principal/tenant/global admission |
| `graphql_subscription_count` | Long-lived resources |
| `graphql_batch_operation_count` | Multiple operations per transport request |
| `graphql_policy_version` metadata | Drift/rollback comparison |

### Structured log tối giản

```json
{
  "event": "graphql_query_rejected",
  "requestId": "req_demo_07",
  "operationName": "NestedFriends",
  "operationType": "query",
  "reasonCode": "COMPLEXITY_LIMIT",
  "estimatedCost": 260,
  "allowedCost": 200,
  "queryFingerprint": "sha256:synthetic-example",
  "policyVersion": "graphql-complexity-v3",
  "durationMs": 2
}
```

Đây là **giá trị giả**, không phải output đo từ code. Không ghi nguyên GraphQL variables, auth tokens, PII hoặc query text chứa secrets vào logs. Hãy tính query fingerprint từ một representation đã xác định và **không dùng fingerprint thay quyền truy cập**.

### Ngưỡng cần phản ứng

- Cost rejection rate tăng đột ngột sau schema release.
- Resolver calls/DB statements tăng trên mỗi cost unit.
- Tỷ lệ timeouts/slow operations tăng dù estimated cost nhỏ.
- Introspection/batched operations xuất hiện ngoài policy.
- Bị gửi quá nhiều operations cost sát limit trong thời gian ngắn.
- Tỷ lệ người dùng hợp lệ bị từ chối tăng ở một tenant tier.
- Response bytes vượt budget dù cost thấp.
- Cost analyzer gặp unsupported field/type sau schema update.

**Một query bị từ chối vì cost chưa chứng minh attacker đang tấn công.** Cần đối chiếu user workflow, request rates, auth context và performance measurements.

## 33. Security regression tests cho complexity guard

Một bộ tests cần kiểm tra cả **positive path** và **negative path**:

| Fixture | Expected result |
| --- | --- |
| Query nhỏ, authorized | PASS cost, execute allowed |
| Nested list fan-out lớn | Reject trước resolver |
| Nhiều aliases | Alias/cost guard |
| Fragment spread lặp | Expanded cost tăng |
| Fragment cycle | GraphQL validation reject |
| Unknown field | GraphQL validation reject |
| Missing operationName với multi-ops | Reject |
| OperationName chỉ heavy op | Heavy cost, không tính cheap op |
| Huge source document | Reject bytes/token limit |
| Deep fields | Depth preflight reject |
| Nhiều root fields | Selection/cost limit |
| `first` over-limit | Reject argument policy |
| `first` null/float/string | Reject type/range |
| Variable default và supplied value | Cost dùng effective value |
| Input list rất lớn trong mutation | Separate mutation policy |
| `@defer`/`@stream` unsupported | Reject fail-closed |
| Abstract type branch unsupported | Reject/no silent execution |
| Introspection unsupported | Policy reject |
| HTTP batch nhiều queries | Aggregate batch budget reject |
| Many concurrent cheap queries | Principal/global admission limit |
| Cross-tenant field | Authorization deny dù cost PASS |
| SQL/NoSQL filter injection | Query builder binds/typed predicates |
| Resolver slow/DB timeout | Deadline/cancellation enforced |
| Huge text/response field | Output bytes limit |
| Query-specific cache hit/miss | Cost policy không dựa vào cache may rủi |
| Repeated subscription events | Stream/connection budget |
| Estimator throws/unsupported type | No execution fallback |

### Oracle bắt buộc

Một test chỉ kiểm tra `throws QueryRejected` có thể PASS vì syntax không hợp lệ, **không chứng minh đúng cost guard**. Ghi **reasonCode chính xác** và đối chiếu với expected path. Với operations rejected trước execution, dùng fake resolver hoặc audit để assert **resolverInvocations === 0**.

### Sự khác nhau giữa unit và integration

- Unit estimator test kiểm tra math, AST và code path.
- HTTP integration test kiểm tra guard được **gắn trước GraphQL execution**.
- Database integration test kiểm tra SQL/NoSQL input binding và resource limits.
- Staging load test kiểm tra concurrency, p95/p99, pool saturation và cancellation.
- Security tests kiểm tra auth/tenant boundary và không có bất kỳ side effect trái phép.

**Không chạy stress tests gây tải cao trên production hoặc shared environments ngoài phạm vi được phép.**

## 34. Benchmark chi phí mà không tự gây DoS

### Phương pháp thử nghiệm

1. Chọn query shapes representative và synthetic test tenants.
2. Xác định test environment với DB snapshot giả và queue/remote stubs.
3. Cài **hard stop**: time, concurrency, operations, memory và cost budget.
4. Chạy một operation từng lần để đo baseline.
5. Tăng có kiểm soát aliases/list bounds/concurrency, **không tạo payload vô hạn**.
6. Capture estimated cost, resolver calls, DB time, bytes và memory.
7. Tìm outliers; kiểm tra N+1, cartesian joins, missing indexes hoặc caching.
8. Chỉnh weights/limits, rerun positive workflow và negative fixtures.
9. Dừng khi sát quota, không đợi một node thật OOM.
10. Không cho test traffic đi tới production database hoặc external services.

### So sánh hai operations giả

| Shape | Estimated | Resolver calls observed | Nhận xét |
| --- | ---: | ---: | --- |
| Viewer ID | 3 | 2 | Lightweight |
| 5 friends with ID | 10 | 7 | Chấp nhận được |
| Nested friends 5×3 | 40 | 20 | Chi phí tăng |
| Nested friends 50×50 | >200 | 0 (rejected) | Bị chặn trước execution |

Các số về resolver calls **chỉ minh họa**, phụ thuộc implementation và dữ liệu thực; không phải phép tính chuẩn của GraphQL specification.

### Benchmark và budgets phải đồng bộ

Nếu benchmark thấy một operation hợp lệ cost 220 là thiết yếu, không nhất thiết nâng limit toàn hệ thống từ 200 lên 500. Có thể tạo **trusted persisted operation** với budget/authorization riêng, dùng pagination nhỏ hơn hoặc đưa tác vụ sang async export.

## 35. Resolver mẫu: thực thi pagination và parameterization thực sự

Estimator ở mục 16–19 chỉ dùng `first` để **dự đoán** số records. Resolver phải bảo vệ **cùng upper bound** và authorization. Nếu không, giả định của cost model sẽ không còn đúng.

```js
// Resolver minh họa cho Query.search trong GraphQL.js.
// ctx.db là DB adapter trusted; ctx.tenantId được lấy
// từ verified authentication context.
export const resolvers = {
  Query: {
    search: async (_parent, args, ctx) => {
      if (!ctx?.authenticated || !ctx?.tenantId) {
        throw new Error("UNAUTHENTICATED");
      }

      if (args.first === null) {
        throw new Error("INVALID_PAGE_SIZE");
      }
      const first = args.first ?? 10;
      if (!Number.isSafeInteger(first) ||
          first < 1 || first > 50) {
        throw new Error("INVALID_PAGE_SIZE");
      }

      const result = await ctx.db.query(
        "SELECT id, title FROM items " +
        "WHERE tenant_id = $1 " +
        "ORDER BY created_at DESC LIMIT $2",
        [ctx.tenantId, first]
      );

      return result.rows;
    },
  },
};
```

### Giới hạn của ví dụ

- `resolvers` là object theo cách nhiều GraphQL frameworks nhận resolver maps; tên hook/registration cụ thể khác nhau theo framework.
- Đây chỉ là **read-only search**, không phải `Query.viewer` hoặc `User.friends` implementation.
- `ctx.tenantId` phải là trusted auth state; property check `ctx?.tenantId` tự nó không chứng minh đã xác thực tenant.
- Không cho người dùng chỉ định raw SQL `WHERE`/`ORDER BY`.
- `LIMIT $2` là một parameter value trong PostgreSQL driver thích hợp. Với DB khác, cú pháp placeholder và limit semantics khác.
- Bảng database có thể rất lớn; cần indexes/query timeout, pagination ổn định và row/byte limits.
- `first = args.first ?? 10` coi null như missing, vì vậy ví dụ kiểm tra `args.first === null` trước khi default; đồng bộ hành vi này với estimator.
- Một resolver có thể trả ít hơn `first`, nhưng không được trả nhiều hơn upper bound của policy.
- Resolver kiểm tra một lần không thay việc giới hạn resource trong nested resolvers, database và serialization.

### Đồng bộ policy rất quan trọng

Nếu estimator nhận `first = null` là invalid mà resolver tự thay thành 10, hệ thống vẫn an toàn nếu guard luôn chạy trước, nhưng **semantics không thống nhất**. Với production, thống nhất schema defaults, variable coercion, estimator và resolver, sau đó có tests cho absent, null, zero và over-limit.

## 36. Case study: API mạng xã hội bị nested-list fan-out

### Bối cảnh

Một GraphQL API cho phép người dùng lấy hồ sơ và danh sách bạn bè. Lúc đầu endpoint được tối ưu cho vài màn hình frontend nhưng schema cho phép `friends` tham chiếu lại `User`:

```graphql
type Query {
  viewer: User!
}
type User {
  id: ID!
  friends(first: Int = 10): [User!]!
}
```

Một client hợp lệ có thể yêu cầu 5 friends với ID. Nhưng một operation lồng `friends` ba cấp với `first: 50` sẽ tạo fan-out tiềm năng rất lớn. Nếu mỗi item resolver thực hiện database lookup riêng, query gây độ trễ cao và pool saturation dù request không chứa SQL injection hay cú pháp bất thường.

### Threat model

- Attacker có GraphQL access hợp lệ với quyền tối thiểu.
- Họ có thể chọn selection sets, aliases, list sizes và variables.
- Endpoint dùng chung worker pool và database pool với tenants khác.
- Một request đắt hoặc nhiều requests đồng thời có thể làm hệ thống chậm.
- Truy vấn đắt không nhất thiết vi phạm authorization để gây DoS.

### Kế hoạch kiểm soát

```mermaid
flowchart TD
  A["GraphQL request"] --> B["Bound bytes + tokens + AST shape"]
  B --> C["GraphQL schema/variables validation"]
  C --> D["Cost model: field weights + fan-out"]
  D --> E{"Cost <= operation cap?"}
  E -->|"No"| R["Reject, no resolvers invoked"]
  E -->|"Yes"| F["Per-user/tenant cost tokens + global slots"]
  F --> G["Execute: bounded list + DataLoader"]
  G --> H["DB timeout + row/connection budgets"]
  H --> I["Bounded JSON response"]
  I --> J["Estimated vs actual telemetry"]
```

### Ví dụ policy

| Bảo vệ | Mức minh họa |
| --- | --- |
| Raw GraphQL document | Max 16 KiB |
| Parse tokens | Max 1.000 |
| AST field nesting | Max depth 8 |
| AST selection visits | Max 120 |
| Aliases | Max 24 |
| Pagination | `1 <= first <= 50` |
| Estimated cost | Max 200 |
| User/tenant cost | Token budget theo time window |
| DB query | Statement timeout và pool cap |
| Response | Max bytes/chars theo endpoint |

Các con số minh họa cần dựa trên đo đạc của service thật.

### Hai loại test không được thiếu

1. **Negative:** nested `friends(first:50)` khiến estimator reject **trước khi resolver hoặc DB chạy**, ghi reason `COMPLEXITY_LIMIT`.
2. **Positive:** truy vấn UI hợp lệ `friends(first:5) { id }` vẫn được chạy và kết quả đúng quyền; không chặn tất cả để đạt security test xanh.

Sau khi triển khai, theo dõi latency, DB statement counts và tỷ lệ false rejects. Nếu người dùng hợp lệ có use case analytics sâu, đưa sang **background export/aggregation** với budget riêng, không cho phép GraphQL nested reads không giới hạn.

## 37. Incident response khi có nghi ngờ GraphQL complexity DoS

### Dấu hiệu

- P95/p99 latency của GraphQL endpoint tăng.
- DB pool chờ lâu hoặc connection exhaustion.
- Nhiều requests có aliases, nested `friends`/`search`, pagination sát maximum.
- CPU/heap cao ở parse/validate hoặc response serialization.
- Client đồng thời phát nhiều cheap queries vượt global budget.
- Resolver/DB call count tăng nhanh so với request count.
- Rate-limiter logs không phản ánh query cost.

### Triage an toàn

1. Xác định route, operation names/fingerprints, account/tenant tiers và thời gian.
2. So sánh estimated cost với actual work, không chỉ count requests.
3. Xác minh có đúng **cost guard đang được gọi trước execution** hay không.
4. Kiểm tra mutation/subscription/HTTP batch bypasses.
5. Xác định nguyên nhân: nested lists, aliases, N+1, missing pagination, slow DB, retries hay large payload.
6. Nếu cần containment, giảm concurrency/hard page cap hoặc chặn operation có rủi ro đã được xác minh, theo quy trình vận hành.
7. Không log/raw-share variables chứa secrets/PII chỉ để debug.
8. Không chạy lại exact high-load query trên production để tái hiện incident.
9. Tạo synthetic fixtures trong staging/test tenant, giữ upper bounds thấp và budgets cứng.
10. Sửa root cause, thêm regression case, rollout canary và theo dõi false rejects.

### Cẩn trọng về kết luận

Một query `cost > cap` bị từ chối là **policy violation**, không tự chứng minh attacker có ý định DoS. Một query `cost 20` gây slow response có thể là N+1/DB outage chứ không phải cost model bị tấn công. Báo cáo nên phân biệt nguyên nhân và phạm vi bằng chứng.

## 38. Những anti-pattern thường gặp

| Anti-pattern | Tại sao không đủ | Thay bằng |
| --- | --- | --- |
| Chỉ đặt max depth | Bỏ sót aliases/nested list breadth | Depth + weighted cost + quotas |
| Chỉ limit HTTP bytes | Query ngắn vẫn có huge fan-out | List multipliers + resolver caps |
| Chỉ count AST field names unique | Bỏ sót aliased variations | Count field occurrences/executions |
| Đếm fragment definition một lần | Fragment spread nhiều nơi | Expand/count per use |
| Bỏ qua inline fragments | Abstract type fields nặng | Type-aware conservative cost |
| Chỉ dùng `first` do client khai | Resolver có thể trả quá max | Enforce page cap ở cả hai lớp |
| Không đọc operationName | Có thể cost wrong operation | Select exact operation |
| Đánh giá một item trong batch | Tổng batch vượt capacity | Sum costs + batch cap |
| Cache hits được coi miễn phí | Cache miss tạo workload cao | Conservative weights + runtime limits |
| APQ đồng nghĩa allowlist | Client có thể đăng ký query mới | Trusted registration/allowlist |
| Introspection off là đủ | Normal fields vẫn có fan-out | Cost/depth/alias limits |
| Complexity PASS thay ACL | Cross-tenant leak vẫn xảy ra | Resolver auth/field privacy |
| Cost score thay SQL binding | Low-cost query vẫn SQLi | Parameters/typed builders |
| Gán unknown field cost 0 | New resolver bỏ qua guard | Fail closed until cost assigned |
| Không giới hạn parser | DoS trước estimator | Byte/token/AST guard |
| Tắt runtime deadlines vì có cost | Actual cost có thể cao hơn dự đoán | DB/time/CPU/bytes limits |
| Rate limit theo IP duy nhất | NAT/shared users, tenant fan-out | Principal/tenant/global budgets |
| Không limit concurrent operations | Nhiều cheap requests gây DoS | Global slots/backpressure |
| DataLoader dùng cache chung tenants | Data leak | Request-scoped loaders + auth |
| Mutation dùng query cost như read | Ghi hàng nghìn records | Mutation-specific budget |
| Subscription chỉ tính setup cost | Infinite event streams | Connection/event/bytes quotas |
| `@defer` được coi miễn phí | Tổng work không mất đi | Full eventual cost + patch limits |
| Federation chỉ tính gateway | Subgraph overload | Downstream local budgets |
| Trả raw query/variables trong logs | PII/secret exposure | Fingerprint/reason codes |
| Tool/framework unsupported thì skip | Bypass complexity guard | Fail closed |
| Chỉ test `throws` chung | Bị reject do syntax, không do cost | Exact reason + zero resolver calls |
| Nâng limit mỗi khi có false reject | Che N+1/slow query | Calibrate/fix code first |
| Không pin parser/cost policy version | Drift và khó audit | Versioned rules + regression |
| Tăng load trên production để test | Tự gây DoS | Isolated benchmark + quotas |

**Không áp severity chỉ từ một từ khóa** như `friends` hoặc `alias`. Cần kiểm tra cost path, runtime controls, reachability và ảnh hưởng thực tế.

## 39. CI/CD và rollout an toàn cho complexity policy

### Kiểm tra khi thay schema/resolvers

- Field mới có cost rule, list bounds và authorization chưa?
- Field hiện tại đổi từ memory lookup sang DB/network call?
- Pagination default/max có thay trong SDL, validator hoặc resolver?
- Fragment/abstract type support của estimator có thay?
- Introspection/incremental directives có bị bật mà cost engine không hỗ trợ?
- Mutation input arrays hoặc subscription event rates có budget mới?
- Client persisted operation hashes/schema version có cập nhật?
- Test có assert `reject before execution` và positive path?
- DB query plan có thay, tăng row scan/latency?
- Các backend consumers có giữ response byte ceilings và timeout?

### Giai đoạn rollout

1. **Observe:** chạy estimator ở shadow mode, chỉ ghi aggregate cost, đo false rejects.
2. **Warn:** cảnh báo operations gần budget và hướng dẫn pagination.
3. **Enforce:** chặn các operation vượt hard limits, vẫn để rate/concurrency budgets hoạt động.
4. **Canary:** theo dõi latency, errors, cost distribution và user journeys theo phiên bản policy.
5. **Tune:** hiệu chỉnh weights từ actual work, không thay security boundary tùy tiện.
6. **Maintain:** scheduled cost corpus/benchmarks sau dependency upgrades và incident fixes.

### Shadow mode không phải phòng vệ

Trong giai đoạn observe, query đắt **vẫn có thể chạy**; cần các runtime quotas tối thiểu để bảo vệ hệ thống. Không ghi “complexity protected” chỉ vì shadow estimator đã xuất metrics.

### Tests khi thay đổi policy

Cố định schema version, estimator/cost rules version, query fixtures và effective variables, expected reason codes, resolver/DB test doubles và benchmark thresholds. Một policy exception có cost cao cần owner/expiry/approval và **dedicated budget**, không nâng global limit tùy tiện.

## 40. Checklist triển khai GraphQL complexity limit

1. Có giới hạn raw GraphQL document bytes trước parse không?
2. Có giới hạn JSON request body, variable size/nesting và decompression budget không?
3. GraphQL parser có token budget và error handling bounded không?
4. Có AST preflight guard trước schema validation tốn CPU không?
5. AST guard có depth, selection và alias limits không?
6. Estimator có dùng schema-aware AST traversal, không dựa regex không?
7. GraphQL document có được schema validation trước execution không?
8. Có chọn **chính xác operationName** thay vì mặc định lấy operation đầu không?
9. Multi-operation document bị từ chối nếu không chọn được operation không?
10. HTTP batch có aggregate cost/operation count budgets không?
11. Aliases có được tính theo field occurrences/semantics không?
12. Fragment spreads được tính ở mỗi nơi dùng, không chỉ definition count không?
13. Fragment cycles/invalid spreads có được reject không?
14. Inline fragments/interfaces/unions được xử lý bảo thủ, không undercount không?
15. Directives `@include`/`@skip` có chính sách ước lượng rõ không?
16. Incremental `@defer`/`@stream` có tính toàn bộ eventual work và limits không?
17. Mọi field có cost rule rõ; unknown fields/types không bypass guard không?
18. Các list fields có size multiplier phù hợp với upper bound thực không?
19. Các pagination arguments có minimum/maximum/default policy rõ không?
20. Có phân biệt variable omitted, default, explicit null và wrong types không?
21. Estimator và resolver có dùng cùng coercion/pagination semantics không?
22. Resolver thực sự **enforce max items**, không chỉ estimator ước lượng không?
23. Cost arithmetic có overflow/cap guard không?
24. Cost estimator có budget cho fragment expansion/compute time không?
25. Các expensive fields có trọng số theo DB/network/CPU behavior không?
26. Có max total cost cho một operation không?
27. Có budgets riêng cho mutations và input list writes không?
28. Có subscription count, event fan-out, connection/backpressure budgets không?
29. Introspection có policy riêng, không coi disable introspection là sufficient protection không?
30. Persisted queries có được allowlist/registration kiểm soát, không nhầm APQ với authorization không?
31. Per-principal và per-tenant cost rate quotas có áp từ trusted auth context không?
32. Global concurrency/backpressure có chống nhiều cheap requests đồng thời không?
33. Distributed rate reservations có tránh race/double spending không?
34. Có giới hạn DB statement time, row count và connection pool không?
35. External resolver HTTP requests có timeout/retry/circuit breaker không?
36. Có bounded response bytes, serialization và error logging không?
37. Có request/operation deadline và downstream cancellation khi hỗ trợ không?
38. DataLoader/cache có request/tenant scoping và không phá privacy không?
39. SQL/NoSQL resolvers có bind parameters/typed predicates độc lập với cost guard không?
40. Field/object authorization có kiểm tra principal/tenant cho mọi resource không?
41. Federation subgraphs có budget và auth riêng không?
42. Tests có positive path của UI và negative high-cost queries không?
43. Tests có exact error reason và zero resolver calls khi reject không?
44. Tests có alias, fragment, multi-operation, pagination vars, introspection, batch cases không?
45. Có đo actual resolver/DB/network work theo estimated cost không?
46. Có regression/benchmark sau schema, driver và parser upgrades không?
47. Logging có query fingerprint/reason mà không lộ raw variables/PII không?
48. Rollout có shadow/canary nhưng vẫn giữ runtime quotas trong giai đoạn chưa enforce không?
49. Exceptions có owner, approval, expiry và dedicated budget không?
50. Báo cáo có coverage gaps, residual risk và giới hạn của estimator library không?

## 41. Tổng kết: giới hạn chi phí truy vấn trước khi tài nguyên bị tiêu thụ

Một GraphQL operation có thể hợp lệ về cú pháp, được phép theo ACL nhưng vẫn gây **denial of service** nếu chọn nhiều fields, aliases, nested lists hoặc kích hoạt resolvers tốn tài nguyên. Để kiểm soát rủi ro đó, cần kết hợp:

1. **Bounded parsing:** giới hạn bytes, tokens, AST depth/selections và validation workload.
2. **Schema-aware cost analysis:** field weights, list-size multipliers, fragments, aliases, variables/defaults và operation selection chính xác.
3. **Fail-closed admission:** reject unsupported operation/types/directives; không chạy resolver nếu cost/depth/alias vượt giới hạn.
4. **Fairness budgets:** quotas theo principal/tenant, aggregate HTTP batch cost và global concurrency.
5. **Runtime enforcement:** max list size, DB statement timeout, row/output byte limits, resolver deadlines, cancellation và backpressure.
6. **Independent security controls:** SQL/NoSQL parameterization, authorization, URL/OS/template/HTML safe sinks, tránh coi cost như chống injection.
7. **Verification/operations:** unit/integration/load tests, exact rejection reasons, actual-work telemetry, policy calibration và rollout có kiểm soát.

**Nguyên tắc cốt lõi:** **đánh giá chi phí trước khi GraphQL execution bắt đầu, nhưng không dừng phòng vệ ở đó**. Một ước lượng tốt chỉ có giá trị khi mọi resolver thực thi upper bounds được giả định và hệ thống có quotas cho concurrency, database, network, memory và response. **Depth limit, introspection policy, persisted query hash hoặc “query hợp lệ” không tự bảo vệ khỏi DoS**. Hãy kiểm chứng bằng test rằng query vượt budget bị chặn **trước side effects**, query hợp lệ vẫn hoạt động, và estimated cost không trôi xa actual work khi schema hoặc runtime thay đổi.
