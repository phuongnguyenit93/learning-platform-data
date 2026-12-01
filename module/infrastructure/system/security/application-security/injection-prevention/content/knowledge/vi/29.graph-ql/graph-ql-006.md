# GraphQL Query Complexity: đo và giới hạn chi phí thực thi truy vấn

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **GraphQL query complexity** là gì và vì sao một operation hợp lệ theo schema vẫn có thể gây **denial of service (DoS)**.
2. Phân biệt **query depth**, **breadth**, **field count**, **aliases**, **fragments**, **pagination**, **list cardinality**, **resolver fan-out** và **actual resource cost**.
3. Thiết kế mô hình tính chi phí theo **field weights + list multipliers**, thay vì chỉ đếm số ký tự hoặc số field trong tài liệu.
4. Hiểu cách dùng **AST, schema, variables đã được coercion, fragments, directives và operation selection** để ước lượng chi phí trước khi thực thi.
5. Đặt giới hạn tại nhiều lớp: HTTP body, parse/validate, complexity score, pagination, database, resolver, time, memory, concurrency, kết quả trả về.
6. Vận dụng DataLoader, batching, projection, authorization và tenant-scoped query để giảm N+1 mà không gây rò dữ liệu.
7. Đánh giá persisted operations, federated GraphQL, subscriptions và incremental delivery theo threat model thực tế.
8. Xây dựng test matrix, telemetry và quy trình xử lý khi có truy vấn quá phức tạp, không để lỗi hoặc timeout biến thành **fail-open**.
9. Phân biệt **resource-exhaustion**, **GraphQL input abuse** và **injection ở sink tiếp theo**: query complexity guard không thay SQL parameterization, object authorization hoặc output encoding.

## 1. GraphQL query complexity là gì?

GraphQL cho phép client chọn các field và quan hệ cần lấy thông qua một **operation**. Đây là sức mạnh của API: client không phải gọi một endpoint riêng cho mỗi dạng response.

Ví dụ:

```graphql
query MyProfile {
  me {
    id
    displayName
    orders(first: 5) {
      nodes {
        id
        status
      }
    }
  }
}
```

Truy vấn này có thể hợp lệ và có chi phí nhỏ. Nhưng nếu schema cho phép lồng nhiều quan hệ danh sách, một truy vấn vẫn **hợp lệ về cú pháp, đúng type và được xác thực** có thể tạo số lượng bản ghi, truy vấn database hoặc lời gọi upstream rất lớn.

**Query complexity** là cách mô hình hóa/ước lượng công việc mà một GraphQL operation có thể gây ra trước hoặc trong khi thực thi. Thông thường, server gán chi phí cho field, nhân theo số lượng phần tử của list và cộng chi phí của các selection con.

Một **complexity score** chỉ là *ước lượng theo mô hình của ứng dụng*. Nó không đồng nhất với milliseconds CPU, số database queries hay tiền hạ tầng thực tế. Vì vậy, giới hạn query complexity cần đi cùng **runtime quotas và telemetry**.

**Trong phạm vi module phòng chống injection:** đây là một bề mặt mà dữ liệu client — cụ thể là **GraphQL operation document và variables** — được parser/engine diễn giải thành kế hoạch thực thi. Việc cho client điều khiển hình dạng và độ lớn của kế hoạch cần bị giới hạn. Tuy nhiên, **query complexity attack không nhất thiết là injection theo nghĩa chèn cú pháp vào SQL/shell**; nó thường thuộc nhóm **algorithmic complexity/resource exhaustion**.

## 2. Vị trí của complexity guard trong request lifecycle

Một GraphQL HTTP request có thể gồm:

```json
{
  "query": "query($first:Int!){ products(first:$first){ nodes { id name } } }",
  "variables": {
    "first": 20
  },
  "operationName": null
}
```

Một pipeline kiểm soát hợp lý:

```mermaid
flowchart TD
    A["HTTP request / persisted operation ID"] --> B["Body/query-size & authn/rate limits"]
    B --> C["Parse GraphQL document thành AST"]
    C --> D["GraphQL schema validation"]
    D --> E["Chọn operation và coerce variables"]
    E --> F["Depth / aliases / list / complexity analysis"]
    F --> G{"Trong policy budget?"}
    G -- "Không" --> X["Reject có mã lỗi ổn định"]
    G -- "Có" --> H["Authorize operation/object/field"]
    H --> I["Execute resolvers với DB/CPU/time quotas"]
    I --> J["Limit result + serialize output"]
    J --> K["Telemetry + audit"]
```

Đường triển khai thực tế có thể thực hiện một số bước validation/authorization song song hoặc vào thời điểm khác. Nhưng cần bảo đảm:

- **Không chạy resolver có side effect** trước khi quyết định operation có được phép thực thi hay không.
- Complexity calculation dùng **schema + AST + giá trị arguments/variables đã được chuẩn hóa đúng GraphQL semantics**.
- HTTP body limit và parser/validation safeguards xuất hiện **trước bước analysis có thể tốn tài nguyên**.
- Query complexity guard **không thay** resolver-level authorization và kiểm soát chi phí trong database/upstream.

Không cho client tự cung cấp `estimatedCost` rồi tin giá trị đó. Score do **server** tính bằng policy có quyền kiểm soát.

## 3. Threat model: ai điều khiển chi phí?

Một client thông thường có thể chọn:

- **Fields:** tên các field được schema công khai.
- **Selection nesting:** quan hệ lồng nhau.
- **Aliases:** gọi field dưới nhiều response keys.
- **Fragments:** tái sử dụng tập selections; có thể được spread nhiều lần.
- **Arguments/variables:** pagination limits, sort, filters, search terms.
- **Operation choice:** operation name khi document chứa nhiều operations.
- **Transport behavior:** số request đồng thời, retry, HTTP batching nếu server hỗ trợ.
- **Subscriptions:** số active subscriptions, event frequency, fan-out.

Kẻ tấn công không cần truy cập field “bị cấm” để làm tăng tải; họ có thể chỉ chọn các field công khai nhưng **đắt tiền**. Một query có ít field mà resolver gọi service phân tích dữ liệu trên toàn tổ chức có thể đắt hơn query nhiều scalar fields đơn giản.

Nguồn không tin cậy còn có thể là **query template lưu trong database**, dashboard do tenant admin cấu hình, API gateway, automation, test runner hoặc một service downstream. Việc một operation được lưu thành persisted query không tự chứng minh nó còn phù hợp chi phí trong schema/deployment hiện tại.

### Tác động thường gặp

| Tác động | Biểu hiện |
| --- | --- |
| CPU exhaustion | Parse/validate/query planning hoặc resolver xử lý quá nhiều |
| Database overload | N+1 queries, scan, join, count/sort nặng |
| Memory exhaustion | Materialize lists/large object graphs, buffer response |
| Network amplification | Resolver gọi nhiều upstream services |
| Cache stampede | Một query ép cache miss hàng loạt |
| Latency tăng | Các request hợp lệ bị nghẽn |
| Cross-tenant resource abuse | Một tenant chiếm quota shared service |
| Cost explosion | Chi phí DB, search, third-party APIs, egress |
| Partial-result risk | Timeout/error khiến client hoặc retry tiếp tục gây tải |

**Không đoán rằng query sâu nhất là nguy hiểm nhất**. Điều quan trọng là công việc thực tế do schema và resolvers tạo ra.

## 4. Depth: độ sâu lựa chọn quan hệ

Một GraphQL schema có thể cho phép điều hướng quan hệ ngược:

```graphql
type User {
  id: ID!
  friends(first: Int, after: String): UserConnection!
}

type UserConnection {
  nodes: [User!]!
  pageInfo: PageInfo!
}
```

Truy vấn lồng:

```graphql
query NestedFriends {
  me {
    friends(first: 10) {
      nodes {
        friends(first: 10) {
          nodes {
            friends(first: 10) {
              nodes {
                id
              }
            }
          }
        }
      }
    }
  }
}
```

Dù chỉ vài cấp, số bản ghi tiềm năng trong mô hình fan-out có thể là 10 × 10 × 10 = **1.000 user node visits**, chưa tính trùng lặp, DB caching và field weights. Nếu tăng một cấp, tiềm năng thành 10.000.

**Depth limit** là phòng vệ hữu ích: không cho operation vượt số cấp selection được phép. Nhưng có hai lưu ý:

1. Depth thấp không bảo đảm **breadth** nhỏ. Một query sâu một cấp với hàng nghìn aliases cũng có thể tốn tài nguyên.
2. Không nên áp số depth cứng mà bỏ qua schema semantics: wrapper như `edges`, `node`, `pageInfo` có thể làm tăng độ sâu cấu trúc nhưng chi phí thực khác nhau.

Một cách là định nghĩa **selection depth** và **entity relationship depth** riêng. Đừng dùng cùng một số cho tất cả schema nếu các wrappers có nhiều tầng.

## 5. Breadth và aliases: độ rộng gây khuếch đại chi phí

Aliases cho client chọn **response key** tùy ý:

```graphql
query ManyVariants {
  a: product(id: "p-1") { id price }
  b: product(id: "p-2") { id price }
  c: product(id: "p-3") { id price }
}
```

Đây là cú pháp hợp lệ. Nếu client tạo hàng trăm hoặc hàng nghìn aliases trên một resolver đắt tiền, query chỉ sâu hai cấp nhưng có thể kích hoạt rất nhiều field resolutions.

Một phép đếm complexity cần:

- Xét **field occurrences được thực thi** sau khi xử lý fragments và directives.
- Phân biệt các aliases có **response keys/arguments khác nhau**; đừng giả định chỉ cần đếm tên field duy nhất.
- Không nhân vô hạn cùng một field chỉ vì nó xuất hiện qua nhiều fragment paths nếu GraphQL execution sẽ **merge fields** theo response key; cần mô hình khớp actual execution semantics.
- Áp **max aliases**, max selected fields, max AST nodes và max complexity để chống abuse ở cả validation lẫn execution.

**Lưu ý:** GraphQL spec có quy tắc field collection/merging. Một complexity estimator chỉ làm `sum(raw AST field nodes)` có thể overcount, và một estimator chỉ làm `count(uniqueFieldNames)` có thể undercount nghiêm trọng.

## 6. Fragments: tái sử dụng selection không tự tạo chi phí bằng không

GraphQL cho phép định nghĩa fragment:

```graphql
fragment ProductCore on Product {
  id
  name
  price
}

query ListProducts {
  products(first: 20) {
    nodes {
      ...ProductCore
    }
  }
}
```

Fragment giúp viết query gọn, nhưng complexity estimator phải **mở rộng/đánh giá spreads** theo schema và context.

Các tình huống cần tính đến:

- Fragment được spread ở nhiều nhánh hoặc dưới nhiều field khác nhau.
- Inline fragments theo interfaces/unions.
- Alias nằm trong fragment.
- Fragment spread có thể được bỏ qua bởi directives.
- Fragment definitions không được sử dụng **không** được coi là chi phí thực thi.
- Recursive fragment cycles phải bị **schema validation** từ chối theo quy tắc GraphQL; complexity analyzer vẫn cần traversal bounds để không tự lặp vô hạn nếu implementation bỏ qua validation.
- Một fragment dùng lại ở nhiều **execution contexts khác nhau** có thể làm tăng cost; deduplicate toàn cục chỉ theo fragment name là sai.

Đừng xem chi phí bằng số dòng: một fragment ngắn dưới một list multiplier 1.000 có thể nặng hơn nhiều field scalar ở root.

## 7. GraphQL validation, operation selection và limits

Một GraphQL document có thể chứa nhiều operation definitions:

```graphql
query Small {
  me { id }
}

query Large {
  users(first: 100) {
    nodes { id }
  }
}
```

Nếu document chứa nhiều operations, client thường phải chọn một operation bằng `operationName`. **Không có nghĩa GraphQL execution tự động chạy tất cả operations trong document đó.**

Complexity policy cần có hai lớp:

1. **Parse/validation workload budget** cho **toàn bộ document**: max document bytes, AST nodes, definition/fragment count, aliases, parse/validate time. Một document chứa rất nhiều definitions chưa được chọn vẫn tiêu tốn tài nguyên khi parse/validate.
2. **Execution complexity budget** cho **operation được chọn**, có xét các fragment/variables liên quan.

Không đánh đồng **một GraphQL document chứa nhiều operations** với **HTTP batching**. Một số framework có extension cho phép HTTP body là mảng GraphQL requests; đó là transport feature riêng, có thể làm tổng chi phí tăng theo số operations được gửi trong cùng HTTP request.

Nếu dùng batching, áp cả **max operations per batch** và **sum of complexity scores**, không cho mỗi operation riêng lẻ dưới ngưỡng nhưng batch chứa hàng trăm operations.

## 8. Pagination: ranh giới quan trọng nhất của list cardinality

Schema có danh sách không giới hạn rất khó kiểm soát:

```graphql
type Query {
  users: [User!]!
}
```

Nếu `users` trả tất cả người dùng trong database, client chỉ cần một field để tạo response khổng lồ.

Cải thiện contract bằng pagination:

```graphql
type Query {
  users(first: Int = 20, after: String): UserConnection!
}

type UserConnection {
  nodes: [User!]!
  pageInfo: PageInfo!
}

type PageInfo {
  hasNextPage: Boolean!
  endCursor: String
}
```

Server-side policy ví dụ:

- `first` chỉ được phép từ 1 đến 100; default 20.
- Không tin client gửi `first: 1000000`.
- Không cho client dùng `first: null` để bỏ giới hạn nếu field chấp nhận nullable.
- Ràng buộc cursor, sort, filters, index và authorized scope.
- Nếu dùng offset pagination, giới hạn **offset** hoặc chuyển sang cursor/keyset khi cần.
- Định nghĩa chi phí riêng cho `totalCount` nếu cần scan/count đắt.

Một list không có `first` vẫn cần **server-defined cardinality bound** rõ ràng. Không tự giả định giá trị mặc định của GraphQL argument luôn bảo đảm resolver thực sự áp giới hạn đó.

## 9. Scalar fields và expensive resolvers không có cùng chi phí

Hai field cùng là `String` có thể có chi phí rất khác:

```graphql
type Report {
  id: ID!
  title: String!
  calculatedForecast: String!
  auditSummary: String!
}
```

- `id` có thể chỉ đọc thuộc tính từ object đã tải.
- `title` có thể đọc một cột trong database.
- `calculatedForecast` có thể gọi pipeline tính toán nặng.
- `auditSummary` có thể chạy truy vấn tổng hợp, search service hoặc nhiều HTTP calls.

Một complexity estimator **đếm mỗi field = 1** chỉ là điểm xuất phát. Với schema lớn, cần **field weights** phản ánh công việc dự kiến:

| Field ví dụ | Cost weight minh họa | Vì sao? |
| --- | ---: | --- |
| `User.id` | 1 | Đã nằm trong object |
| `User.name` | 1 | Thuộc tính đơn giản |
| `Query.users` | 2 + list multiplier | Truy vấn DB/pagination |
| `User.orders` | 4 + list multiplier | Query danh sách có scope |
| `Report.calculatedForecast` | 50 | Tính toán nặng |
| `Report.auditSummary` | 100 | Aggregation/upstream calls |

Các số trên **chỉ minh họa**, không phải chuẩn phổ quát. Phải calibrate bằng instrumentation, DB query plans, latency và payload sizes.

Không để client sửa `@cost` metadata, plugin configuration hoặc weight map để tự hạ score. **Complexity policy thuộc quyền server.**

## 10. List multiplier: tại sao một field ngắn có thể có chi phí lớn?

Xét một operation với ba danh sách lồng nhau:

```graphql
query ActivityFeed(
  $u: Int!
  $p: Int!
  $c: Int!
) {
  users(first: $u) {
    nodes {
      id
      posts(first: $p) {
        nodes {
          id
          comments(first: $c) {
            nodes {
              id
            }
          }
        }
      }
    }
  }
}
```

Nếu `u = 20`, `p = 10` và `c = 5`, giới hạn lý thuyết gồm:

- Tối đa **20 users**.
- Tối đa **20 × 10 = 200 posts**.
- Tối đa **20 × 10 × 5 = 1.000 comments**.

Ngay cả khi chỉ tính ba loại node được trả, tổng tối đa là **20 + 200 + 1.000 = 1.220 node instances**. Chưa tính connection wrappers, scalar resolutions, DB queries hoặc các field khác.

Một phép đếm **ba list fields** hoặc **một query 15 dòng** không thể mô tả fan-out này.

**Nhưng con số tối đa không phải workload thực tế chắc chắn.** Dữ liệu có thể ít hơn; một DB join tốt có thể lấy nhiều dòng với ít round trips; một resolver viết kém có thể gọi DB 1.000 lần. Để admission control, **conservative upper bounds** thường hữu ích hơn ước tính trung bình, nhưng cũng cần điều chỉnh để không chặn quá nhiều truy vấn hợp lệ.

## 11. Mô hình complexity với weights và multipliers

Một mô hình đơn giản:

\[
C(\mathrm{selection}, M) = \sum_{\mathrm{field}\ f}
M \cdot w(f) + C(\mathrm{children}(f), M \cdot m(f))
\]

Trong đó:

- \(M\) là **số parent instances ước lượng** tại selection hiện tại.
- \(w(f)\) là **cost weight** cho resolve field \(f\).
- \(m(f)\) là **list multiplier**, bằng 1 cho non-list và bằng **max item count theo policy** cho list.
- `children` là selections con với multipliers đã truyền tiếp.

Đây là một **khung mô hình**, không phải thuật toán GraphQL spec. Một triển khai thực tế phải xử lý field merging, fragments, conditional type selections, variables, directives, aliases, nullability và runtime resolver contracts.

### Một ví dụ có số rõ ràng

Dùng các weight minh họa:

```text
Query.users             = 2
User.id                 = 1
User.posts              = 3
Post.id                 = 1
Post.comments           = 4
Comment.id              = 1

max users = 20
max posts/user = 10
max comments/post = 5
```

Một **ước lượng đơn giản** (chưa cộng wrapper nodes) cho query ở mục 10:

```text
users field:       2                    =     2
User.id:          20 × 1                =    20
User.posts:       20 × 3                =    60
Post.id:          20 × 10 × 1           =   200
Post.comments:    20 × 10 × 4           =   800
Comment.id:       20 × 10 × 5 × 1       = 1,000
                                             -----
Total estimated cost                        2,082
```

Nếu policy budget là 1.000, operation bị từ chối **trước resolver execution**, hoặc client phải giảm `first` ở một/tất cả các cấp.

Điểm quan trọng không phải số 2.082, mà là cơ chế **nhân fan-out của mỗi list với số parent hiện tại**. Một field mới dưới `comments` có thể tăng chi phí thêm **1.000 × weight**.

### Bẫy phép tính

Không chỉ cộng cost field đơn thuần mà bỏ nhân list. Cũng không luôn nhân mọi field con với max toàn cục nếu schema sử dụng **một batch resolver** có chi phí cố định hay conditional union. Model nên có khả năng khai báo **list size estimates và resolver-specific weights**, kiểm thử dựa trên actual work.

## 12. Variables: không thể tính đúng chỉ nhìn text của query

Hai HTTP requests có thể gửi cùng một query document:

```graphql
query ListUsers($first: Int = 20) {
  users(first: $first) {
    nodes { id }
  }
}
```

Nhưng khác `variables`:

```json
{ "first": 5 }
```

và:

```json
{ "first": 100 }
```

Cost phải tính theo **giá trị có hiệu lực** của argument, có xét:

- Variable definition và default value.
- Explicit null so với missing variable.
- Argument default trên field definition khi có.
- Type coercion của GraphQL (ví dụ Int không chấp nhận chuỗi tùy ý).
- Server-enforced max page size, không chỉ client `first`.
- Variables được dùng trong fragments/directives.

**Không tin số `first` trong raw JSON mà chưa qua GraphQL coercion và policy.** Nếu value ngoài phạm vi, từ chối; không “bỏ qua cost của nhánh đó” vì parse lỗi.

Nếu estimator chưa biết chính xác list length do phép lọc runtime, dùng **upper bound bảo thủ** được xác định bởi resolver contract. Không cho empty/undefined/default argument làm list multiplier bằng 0 trừ khi resolver chắc chắn không trả phần tử nào.

## 13. Fragments, interfaces, unions và type conditions

GraphQL cho phép truy vấn các type trừu tượng:

```graphql
query Search {
  search(first: 10) {
    nodes {
      id
      ... on User {
        displayName
      }
      ... on Order {
        total
      }
    }
  }
}
```

Một runtime object chỉ thuộc một concrete type. Nếu estimator **cộng hết tất cả inline fragments** như thể cùng chạy trên từng object, có thể overcount. Nếu estimator **bỏ qua fragments**, có thể undercount.

Một số chiến lược:

1. **Conservative max** theo concrete type: chọn nhánh có chi phí lớn nhất có thể xảy ra.
2. **Type-aware complexity**: tính theo possible types và số lượng phần tử tối đa từng loại khi business có ràng buộc.
3. **Weighted estimate**: trung bình theo distribution đã đo, nhưng luôn kết hợp hard runtime budget nếu dùng để admission.
4. **Custom resolver cost model** cho các field trả union có các đường xử lý khác nhau.

Không được coi type condition tùy ý như một phương pháp bypass cost. Fragment spread và inline fragment phải được xử lý theo **GraphQL validation semantics**, kiểm tra fragment cycles và field merging.

## 14. Directives: @skip, @include và các trường hợp mở rộng

GraphQL có directives chuẩn như `@skip(if: Boolean!)` và `@include(if: Boolean!)`:

```graphql
query UserDetails($includeOrders: Boolean!) {
  me {
    id
    orders(first: 50) @include(if: $includeOrders) {
      nodes { id }
    }
  }
}
```

Một estimator có thể loại bỏ chi phí `orders` **chỉ khi biết chắc directive có hiệu lực false theo variables đã coercion**. Nếu không chắc, dùng ước lượng **worst-case**.

Những trường hợp thêm:

- Custom directives có thể tạo I/O/caching/transformations khác.
- `@defer` hoặc `@stream` nếu server/runtime hỗ trợ incremental delivery có thể **phân phối công việc theo nhiều phần**, nhưng không tự giảm tổng số entities được resolve.
- Subscription directives và plugin behavior có thể tác động tổng chi phí theo thời gian.
- Directive definitions riêng của server có thể thay meaning của field; cost analyzer phải biết chúng.

**Không mặc định mọi GraphQL server đều hỗ trợ `@defer`/`@stream` hoặc giống nhau về semantics**; đây là tính năng phụ thuộc phiên bản/triển khai và policy.

## 15. Aliases, field merging và anti-under-count

Xét:

```graphql
query DuplicateLookups {
  first: product(id: "p1") { id price }
  second: product(id: "p2") { id price }
  third: product(id: "p3") { id price }
}
```

Mỗi alias là một **response key** khác; resolver có thể chạy riêng cho mỗi lookup.

Estimator sai:

```text
Unique root field names = { product }
=> cost = 1
```

Estimator đúng hơn: cần tính **ba field executions** (hoặc mô hình batching tương ứng) cùng các selection children.

Ngược lại:

```graphql
query MergeSameField {
  product(id: "p1") { id }
  product(id: "p1") { price }
}
```

GraphQL có quy tắc field collection/merging theo response key, arguments và type compatibility. Một estimator xử lý field nodes sau hợp nhất có thể tránh double-count resolver `product` trong một trường hợp tương đương, dù cả hai AST selections cùng xuất hiện. **Không tự viết một AST walker bỏ qua merging rồi gọi nó là cost model chính xác.**

Với hệ thống production, ưu tiên công cụ cost analysis hiểu schema, fragments, response keys, variables và executable selections; bổ sung **regression tests đối chiếu actual resolver calls**.

## 16. Introspection có phải nguồn complexity duy nhất?

GraphQL introspection cho phép client khám phá schema nếu server bật chức năng đó. Schema lớn có thể khiến introspection query tạo response đáng kể.

Tuy vậy:

- **Tắt introspection không tự ngăn** nested lists, aliases, expensive resolvers hay N+1.
- Một client có schema từ tài liệu, source map hoặc công cụ đã được cấp quyền vẫn có thể gửi query phức tạp.
- Introspection có thể cần cho developer tooling và hệ sinh thái API.
- Query complexity policy nên áp cả introspection operations theo use case; có thể có giới hạn hoặc allowance riêng cho tooling đã xác thực.

Phân biệt **schema discoverability** với **query cost admission**. Không xem việc “ẩn schema” là thay cho giới hạn nguồn lực và authorization.

## 17. GraphQL document size, validation cost và parsing DoS

Một query ngắn với chi phí execution lớn là một rủi ro; một **document cực dài/nhân bản nhiều definitions** gây chi phí ở parser/validator lại là rủi ro khác.

Áp các hard limits **trước execution**:

- HTTP body size và Content-Type contract.
- Max source document bytes.
- Max AST nodes, definitions, fragment spreads, alias count.
- Max operation count theo policy.
- Parse/validation CPU/time budget.
- Max variable payload bytes, input object nesting/array sizes.
- Rate/concurrency budgets cho parse/validate.
- Cache/compiled query plan có giới hạn.

**Không đưa source document khổng lồ vào parser rồi mới kiểm tra raw length** nếu framework chưa giới hạn body ở tầng HTTP. Các gateway/proxy khác nhau có thể buffer body trước khi app đọc, nên quotas cần áp tại trusted ingress.

Một syntax validation pass không chứng minh operation rẻ hoặc hợp quyền. Nó chỉ trả lời operation có hợp lệ theo schema/spec ở tầng đó hay không.

## 18. Chặn trước khi chạy: ví dụ GraphQL.js pipeline ở mức ứng dụng

Pseudocode TypeScript dưới đây mô tả **vị trí và thứ tự** của kiểm tra. Các hàm `coerceOperationVariables`, `estimateGraphQLCost`, `authorizeOperation` và `enforceRequestBudget` là **hàm cần triển khai/tích hợp với thư viện policy thực tế**, không phải APIs có sẵn của GraphQL.js.

```typescript
import {
  parse, validate, getOperationAST, execute, GraphQLError,
} from "graphql";

async function handleGraphQL(body: {
  query: string;
  variables?: Record<string, unknown>;
  operationName?: string;
}, context: RequestContext) {
  // HTTP ingress đã phải giới hạn request bytes/concurrency.
  if (typeof body.query !== "string" ||
      body.query.length > MAX_QUERY_CHARS) {
    throw new GraphQLError("Query ngoài hạn mức");
  }

  const document = parse(body.query, { maxTokens: MAX_TOKENS });
  const validationErrors = validate(schema, document);
  if (validationErrors.length) return { errors: validationErrors };

  const operation = getOperationAST(
    document,
    body.operationName ?? undefined
  );
  if (!operation) throw new GraphQLError("Operation không xác định");

  const variables = coerceOperationVariables(
    schema, operation, body.variables ?? {}
  );
  // Phải reject invalid/missing variables trước cost estimate.

  const cost = estimateGraphQLCost({
    schema, document, operation, variables, fieldWeights, listPolicy,
  });
  if (cost > requestBudgetFor(context.principal)) {
    throw new GraphQLError("Query vượt giới hạn complexity");
  }

  authorizeOperation(context.principal, operation);
  enforceRequestBudget(context);
  return await execute({
    schema,
    document,
    operationName: body.operationName,
    variableValues: variables,
    contextValue: context,
  });
}
```

**Những điều không nên sao chép máy móc:**

1. `parse(..., { maxTokens })` chỉ có ý nghĩa nếu đang dùng phiên bản GraphQL.js hỗ trợ đúng tùy chọn đó; vẫn cần HTTP body/AST/CPU controls.
2. `validate` và `getOperationAST` được minh họa ở các vị trí logic; integration thực tế có thể xử lý errors theo protocol khác.
3. `authorizeOperation` trước execution **không thay** field/object authorization trong từng resolver, nhất là với dữ liệu động.
4. `execute` không tự đảm bảo DB query timeout, HTTP upstream cancellation hay result-size cap.
5. Một cost estimator do developer viết mà không xử lý fragment spreads, field merging, aliases, conditional types và variables có thể bị undercount.
6. Nếu một framework tự chạy validation/execution, cần cài guard ở **hook phù hợp trước resolver**, không gọi hai execution pipelines và làm side effect lặp.

## 19. Tính complexity theo contract resolver, không theo lời khai client

Một field trả list có thể khai báo:

```graphql
type Query {
  searchOrders(
    first: Int = 20
    after: String
    filter: OrderFilter
  ): OrderConnection!
}
```

Giả sử client truyền `first: 50`. Một estimator nên dựa trên:

- **Giá trị argument đã coercion:** `50`.
- **Hard maximum của resolver:** ví dụ `100`, không phải giá trị client được phép tự tăng vô hạn.
- **Policy với omitted/null/invalid:** mặc định 20, null bị từ chối nếu không được phép.
- **Chi phí filter/sort:** count, full-text search, aggregation và join có thể là trọng số riêng.
- **Per-parent multipliers:** một `orders` nằm dưới `users` phải được nhân với số user đã chọn.

Có thể định nghĩa một policy dạng dữ liệu, do server quản lý:

```yaml
fields:
  Query.searchOrders:
    baseCost: 8
    listMultiplierArgument: first
    defaultMultiplier: 20
    maxMultiplier: 100
  Order.items:
    baseCost: 2
    listMultiplierArgument: first
    defaultMultiplier: 10
    maxMultiplier: 50
  Order.totalWithTax:
    baseCost: 5
  Query.expensiveSummary:
    baseCost: 100
limits:
  maxDepth: 12
  maxAliases: 50
  maxComplexity: 1500
```

Đây chỉ là **định dạng policy minh họa**, không phải syntax cấu hình chuẩn của GraphQL hay một thư viện cụ thể.

**Không để client gửi file YAML policy này**. Nếu tenant admin có quyền cấu hình một số limits, quyền đó phải được giới hạn theo phạm vi không thể tăng vượt capacity policy của nền tảng.

### Phân biệt schema annotations với security boundary

Một số framework hỗ trợ custom directives/metadata để định nghĩa complexity weight. Một directive tên `@cost`, `@complexity` hoặc `@listSize` có thể là **extension riêng của framework**, không phải directive chuẩn của GraphQL specification.

Hãy xác minh **framework có thực sự sử dụng metadata để chặn operation**, không chỉ ghi chú vào schema. Một annotation bị bỏ qua trong gateway hoặc subgraph không tạo được budget bảo vệ.

## 20. Resolver fan-out và N+1: công việc thực tế có thể vượt score

Query complexity score 500 không đồng nghĩa đúng 500 DB queries. Một resolver kiểu:

```typescript
const resolvers = {
  User: {
    orders: async (user, args, ctx) => {
      return ctx.db.orders.findMany({
        where: { userId: user.id },
        take: args.first,
      });
    },
  },
};
```

khi được gọi cho 100 user có thể thực hiện **100 database queries riêng biệt**, ngay cả khi field `orders` là hợp lệ và có pagination.

Đây là **N+1 query problem**: một root query tải N objects, rồi child resolvers gọi data source riêng cho từng object.

Biện pháp:

1. Dùng **DataLoader/batching** để gộp các keys theo request.
2. Chỉ select những cột/field cần thiết; tránh materialize toàn bộ entity.
3. Có pagination ở root và các nested lists.
4. Dùng tenant-scoped predicate và authorization ở data access layer.
5. Có indexes và query timeout.
6. Theo dõi DB query count/latency theo GraphQL operation.
7. Không cache loader xuyên request nếu dữ liệu và quyền có thể khác nhau.

**DataLoader không giải quyết query complexity một mình.** Một query 10.000 nested entities vẫn có thể trả hàng chục MB dữ liệu dù DB queries đã được batch.

## 21. DataLoader: giảm round trips nhưng giữ ranh giới tenant

Ví dụ một DataLoader **được tạo mỗi request**:

```typescript
import DataLoader from "dataloader";

function createUserLoader(principal: Principal, repo: UserRepository) {
  return new DataLoader<string, User | null>(async (ids) => {
    // repo này phải áp tenant/ACL scope theo principal.
    const rows = await repo.findUsersAuthorized(principal, [...ids]);
    const byId = new Map(rows.map((row) => [row.id, row]));

    // Kết quả phải đúng thứ tự từng key do DataLoader yêu cầu.
    return ids.map((id) => byId.get(id) ?? null);
  }, { maxBatchSize: 100 });
}

function createGraphQLContext(principal: Principal, repo: UserRepository) {
  return {
    principal,
    userLoader: createUserLoader(principal, repo),
  };
}
```

Các điểm quan trọng:

- `findUsersAuthorized` là **hàm nghiệp vụ cần triển khai**, không phải API có sẵn; nó phải truy vấn theo quyền đã xác minh.
- Loader được tạo **theo request/principal**, không để cache của tenant A dùng cho tenant B.
- `maxBatchSize` giới hạn keys mỗi batch, **không phải tổng số keys mỗi request**; vẫn cần tổng resolver calls/quota.
- Batching có thể giảm round trips nhưng không giảm số rows cần đọc khi query chọn quá nhiều dữ liệu.
- Loader dùng key `id` mà không scoping trong repository có thể gây IDOR/BOLA.
- Không để lỗi của một batch khiến backend **fallback sang truy vấn từng key không giới hạn**.

Một hệ thống có thể tính chi phí **logical data operations** trước execution và đo **actual database calls/rows** sau execution, từ đó điều chỉnh weights.

## 22. Database execution cost: field ít nhưng query vẫn đắt

Ví dụ:

```graphql
query ExpensiveSearch {
  searchOrders(
    first: 20
    filter: {
      fullText: "invoice"
      sort: RELEVANCE
    }
  ) {
    totalCount
    nodes { id status }
  }
}
```

Query nhìn khá ngắn, nhưng có thể dẫn tới:

- Full-text search trên index lớn.
- Sorting hoặc ranking.
- `totalCount` cần đếm nhiều rows.
- Join theo permission, organization và trạng thái.
- Aggregate nhiều bảng.
- Remote search/upstream API calls.

Một cost model có thể gán **weight theo field + filter complexity** hoặc tách các loại search thành endpoints/fields có budgets riêng. Tuy nhiên, **không cho input tự định nghĩa SQL fragment hay ORDER BY expression**; resolver vẫn phải dùng query builder/parameterization và allowlist fields.

Nếu backend dịch một GraphQL filter thành SQL, hai lớp kiểm soát độc lập:

- **GraphQL complexity controls** ngăn kích thước/fan-out quá lớn.
- **SQL injection controls** ngăn user values trở thành cú pháp SQL.

Một query có score thấp vẫn có thể chứa SQL injection nếu resolver nối chuỗi query không an toàn. Ngược lại, SQL đã parameterize đúng vẫn có thể quá đắt vì lack of index/range policy.

## 23. Authorization, field-level access và multi-tenancy

Một client có thể gửi query:

```graphql
query OtherOrder {
  order(id: "ord_tenant_b_100") {
    id
    total
    customer {
      email
    }
  }
}
```

Query này có thể có complexity thấp và hợp schema. Nếu principal của tenant A đọc được order tenant B, đó là **Broken Object Level Authorization**, không phải vấn đề query complexity.

Cần phân quyền theo:

1. **Principal:** user/service đã xác thực, roles/scopes phù hợp.
2. **Tenant:** scope lấy từ authentication/authorization context, không từ `X-Tenant-Id` do client tự gửi làm bằng chứng.
3. **Object:** order/customer/report thực sự thuộc phạm vi có quyền.
4. **Field:** một user có thể xem `id` nhưng không xem `customer.email`.
5. **Action:** mutation cần quyền độc lập với query.
6. **Search result:** mỗi record/snippet trả về phải thỏa quyền.
7. **Cache/DataLoader:** không reuse data ngoài scope.

**Một budget cao hơn cho user trả phí không cấp quyền xem dữ liệu của người khác.** Quota và authorization là hai quyết định tách biệt.

## 24. Federation và gateway: complexity đi qua nhiều dịch vụ

Trong kiến trúc GraphQL federation, một operation có thể được router/gateway chia thành nhiều subgraph requests:

```text
Client GraphQL operation
  -> GraphQL router/gateway
      -> user service
      -> order service
      -> payment service
      -> analytics service
  -> composition of results
```

Một operation có vẻ chỉ chọn ít field nhưng có thể gây:

- Nhiều remote calls nối tiếp.
- Entity reference fan-out theo danh sách.
- Nested joins giữa subgraphs.
- Retry và circuit breaker behavior không đồng nhất.
- Truy vấn lại cùng entity ở nhiều subgraphs.
- Payload trung gian lớn hơn response cuối.
- Chi phí được nhân qua federation query plan.

Vì vậy cần **budget ở hai lớp**:

- **Gateway/router:** operation depth, alias/breadth, static/estimated complexity và overall request deadline.
- **Mỗi subgraph:** input/response limits, authorization, local resolver/DB budgets, outbound call count và cancellation.

Không giả định gateway từ chối operation có cost cao thì subgraph không cần limits: subgraphs có thể nhận calls từ internal services, jobs hoặc paths khác. Cũng không giả định tổng cost = tổng fields client chọn; federation planning cần model riêng cho remote edges/fan-out.

**Metadata về cost giữa subgraphs phải được quản lý tập trung**, versioned và không do client tùy tiện cung cấp. Khi deployment thay schema hoặc resolver, phải chạy lại calibration/regression.

## 25. Persisted operations và safelisting: giảm bề mặt truy vấn tùy ý

Một số hệ thống chỉ cho client gửi **operation ID/hash** đã được đăng ký thay vì document tùy ý:

```json
{
  "operationId": "dashboard-summary-v3",
  "variables": {
    "first": 20
  }
}
```

Server tìm operation text đã review rồi thực hiện với variables đã kiểm tra. Đây là một cách hạn chế client tự tạo cấu trúc GraphQL mới.

Phải phân biệt:

| Cơ chế | Tính chất | Giới hạn |
| --- | --- | --- |
| **Persisted query cache** | Lưu query text theo hash để gửi ít bytes hơn | Nếu client được đăng ký arbitrary query, cache **không phải allowlist bảo mật** |
| **Automatic persisted queries (APQ)** | Cơ chế hash lookup/registration theo framework | Có thể vẫn cho client gửi query tùy ý lúc cache miss |
| **Operation safelist/registry** | Chỉ cho operation đã review/đăng ký theo quyền | Vẫn phải kiểm soát variables, list args và resolver work |

Một safelisted operation với `first: $first` vẫn có thể rất đắt nếu client gửi `first=1000000`. Vì vậy **query safelisting bổ sung**, không thay pagination caps và runtime budgets.

Với các operation có quyền cao như export/report, có thể áp **role-specific registry**, không chỉ cho mọi authenticated user gọi bất kỳ operation ID đã đăng ký.

## 26. Subscriptions và incremental delivery: complexity theo thời gian

Một GraphQL subscription có thể sống lâu và nhận nhiều sự kiện:

```graphql
subscription WatchOrder($id: ID!) {
  orderStatusChanged(orderId: $id) {
    orderId
    status
    lastUpdatedAt
  }
}
```

Một subscription đơn có thể có complexity theo event thấp, nhưng nếu có **10.000 kết nối**, event frequency cao hoặc một user subscribe hàng nghìn times, tổng công việc vẫn lớn.

Cần kiểm soát:

- Max active subscriptions per principal/tenant.
- Authorization khi mở subscription và kiểm tra quyền khi event phát sinh nếu cần.
- Event rate, fan-out, payload bytes và buffering.
- Connection lifetime, heartbeat, idle timeout và cancellation.
- Reconnect/backoff tránh stampede.
- Per-event resolver cost, total cost per minute và shared infrastructure capacity.
- Không stream dữ liệu của tenant khác qua topic/key không scoped.

Với `@defer` hoặc `@stream` nếu triển khai hỗ trợ, tải có thể được chia thành nhiều **incremental result patches**. Nhưng nếu request được phép stream 100.000 list elements thì **tổng cost vẫn có thể lớn**; cần cap số patches, tổng bytes, thời lượng và quyền của từng phần dữ liệu.

**Static query complexity score của một event không đủ** để đánh giá subscription lifetime cost. Phải cộng thêm khái niệm **work per unit time** và connection budgets.

## 27. Operation budgets, rate limiting và công bằng tài nguyên

Một chính sách có thể phân biệt **độ phức tạp một operation** với **tổng khối lượng theo thời gian**.

Ví dụ minh họa cho một deployment:

```yaml
request_limits:
  max_query_bytes: 16384
  max_depth: 10
  max_aliases: 50
  max_complexity: 1500
  max_page_size: 100
tenant_limits:
  complexity_units_per_minute: 30000
  concurrent_requests: 20
  concurrent_expensive_reports: 2
runtime_limits:
  execution_deadline_ms: 5000
  max_response_bytes: 2097152
  max_upstream_calls: 200
```

Các con số **không phải khuyến nghị chung cho mọi API**; cần dựa trên capacity tests, workload, SLO, data volume và quyền từng loại người dùng.

Một request complexity 1.200 dưới threshold 1.500 vẫn có thể bị từ chối nếu tenant đã sử dụng hết quota phút hoặc service đang quá tải. Ngược lại, một batch gồm 100 requests complexity 100 không thể được xem tương đương một request 100.

Quản lý công bằng tài nguyên:

1. Per-principal/per-tenant token bucket hoặc cost-based rate limiter.
2. Admission control trước execution.
3. Concurrency quotas cho operations nặng.
4. Queue và backpressure thay vì mở vô hạn workers.
5. Server-defined caps cho pagination/filter/search/export.
6. Circuit breaker và timeout cho DB/upstream.
7. Metrics về actual work để hiệu chỉnh weights.
8. Chính sách riêng cho trusted internal jobs — nhưng vẫn có hard process budgets.

Không cho client tự khai `tenantTier`, `budget` hoặc `userRole` làm lý do tăng hạn mức.

## 28. Timeout, cancellation và bounded execution

Complexity admission chỉ ước lượng trước khi chạy. Một query có score thấp có thể bất ngờ chậm do data skew, lock contention, upstream outage hoặc resolver bug.

Do đó cần:

- Request deadline được truyền từ gateway qua resolvers.
- Database statement/query timeouts phù hợp.
- Upstream HTTP timeouts, retry budgets và circuit breakers.
- Cancellation propagation khi client ngắt kết nối hoặc vượt deadline.
- Bounded worker queues và concurrency.
- Result byte limits và safe streaming/backpressure.
- Memory quotas cho materialization, sorting và caching.
- Limits riêng cho **mutation side effects**, không dùng retry vô hạn.

**HTTP timeout không nhất thiết dừng DB query hoặc background task đang chạy.** Nếu GraphQL handler ngừng chờ nhưng DB vẫn scan, hệ thống vẫn có thể chịu tải sau khi response đã lỗi.

**Không fail open** khi complexity analyzer gặp exception. Một fallback kiểu “không tính được chi phí → cho chạy” là nguy hiểm đối với truy vấn từ client không tin cậy; nên trả lỗi ổn định, hoặc đi qua đường hạn chế an toàn đã được thiết kế sẵn.

## 29. Error handling và telemetry khi từ chối query phức tạp

Một response lỗi có thể có GraphQL `errors` theo format framework:

```json
{
  "errors": [
    {
      "message": "Query exceeds complexity budget",
      "extensions": {
        "code": "QUERY_COMPLEXITY_LIMIT"
      }
    }
  ]
}
```

HTTP status code và envelope có thể khác nhau theo GraphQL-over-HTTP implementation; điều quan trọng là client nhận một **lỗi ổn định, không tiết lộ schema internals hay dữ liệu nhạy cảm**.

Log/audit nên ghi:

```json
{
  "event": "graphql.query.rejected",
  "operationId": "dashboard-summary-v3",
  "complexityScore": 2200,
  "allowedScore": 1500,
  "depth": 8,
  "aliasCount": 12,
  "tenantId": "tenant-a",
  "reason": "complexity_limit",
  "correlationId": "req-204"
}
```

`tenantId`, policy budget và outcome phải do server xác định. Khi không có operation ID an toàn, dùng **hash của normalized operation** hoặc approved identifier để phân nhóm; không log raw variables, tokens, PII, headers hoặc toàn bộ query text vào logging hệ thống chung.

Các metrics hữu ích:

- Requests rejected bởi body size, parser, validation, complexity.
- Complexity score distribution theo operation/schema version/tenant tier.
- Estimated cost so với actual DB rows/queries, CPU time, upstream calls.
- Response bytes và serialization time.
- N+1 hotspots theo resolver.
- Rate of timeouts, cancellations, retries và partial results.
- Cache hit/miss/eviction và query plan behavior.
- Federation subgraph call count và critical path latency.

**Một rejected query chưa chứng minh hành vi tấn công**: có thể client bug hoặc schema change. Telemetry nên hỗ trợ điều tra, không tự động suy diễn intent.

## 30. Ma trận kiểm thử query complexity

Dùng schema/fixtures giả và service được cấp phép. Test nên kiểm tra **đã bị chặn trước khi side-effect resolvers chạy**.

| Ca kiểm thử | Input/điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| Query nhỏ hợp lệ | `me { id }` | Được chạy, score thấp |
| Depth vừa đủ | N cấp đúng limit | Được nhận theo policy |
| Depth vượt limit | N+1 cấp | Từ chối trước execute |
| Breadth nhiều fields | Nhiều scalar fields | Được tính đúng score |
| Nhiều aliases | 1000 aliases tới field tốn DB | Alias/complexity limit từ chối |
| Aliases khác args | Same field, different IDs | Không bị deduplicate sai |
| Fields merge | Same response key/args, selection split | Model theo GraphQL field merging |
| Fragment spread | Selection qua fragment | Cost không bị bỏ qua |
| Fragment được dùng nhiều nơi | Spread dưới các parent lists khác nhau | Multiplier theo từng context |
| Fragment không dùng | Fragment definition unused | Execution score không tự cộng, parser budget vẫn có |
| Fragment cycle | Cyclic fragment references | GraphQL validation từ chối |
| Inline fragment union | Type conditions | Cost upper bound đúng |
| `@include` false | Variable đã coercion | Bỏ branch khi chắc chắn không chạy |
| `@include` true | Branch được chọn | Tính đầy đủ |
| Variable default | Thiếu `first`, schema/query default | Dùng effective value |
| Null argument | `first: null` ngoài contract | Reject, không xem multiplier 0 |
| Huge `first` | Giá trị vượt max | Reject trước resolver |
| Nested list product | 20 users ×10 posts ×5 comments | Score tăng theo fan-out |
| Missing list cap | Field trả list không giới hạn | Policy từ chối/cấp bound bảo thủ |
| Expensive scalar | Field gọi aggregation | Weight phản ánh workload |
| `totalCount` | Scan/count đắt | Score riêng và DB quota |
| Query nhiều definitions | Chọn một operation | Execution cost chỉ operation chọn; parse budget cả document |
| HTTP batching | Mảng nhiều requests nếu hỗ trợ | Max batch operations và tổng cost |
| Large document | Nhiều bytes/tokens/AST nodes | Chặn trước execute |
| Large variable input | Deep nested input/list | Variable depth/size policy |
| Unknown operation | Không xác định operationName | Validation/selection error |
| Introspection | Schema discovery | Theo policy riêng và size cap |
| N+1 resolver | List nhiều parents | DB call count được đo và giới hạn |
| DataLoader scope | A/B cùng ID khác tenant | Không cache cross-tenant |
| Federation | Query kéo nhiều subgraphs | Gateway + subgraph budgets |
| Subscription load | N connections/events | Per-tenant/event/time limits |
| Incremental stream | Nhiều patches | Tổng patch/bytes/time bị giới hạn |
| Client disconnect | Deadline/cancel | Resolver/upstream/DB work được dừng phù hợp |
| Analysis exception | Cost estimator bị lỗi | Fail closed, không execute |
| DB outage | Resolver chậm | Statement/upstream timeout |
| Result amplification | Query trả rất nhiều bytes | Result size cap/streaming policy |
| Unauthorized object | Tenant A xin object B | Object authorization từ chối |
| Unauthorized field | Scalar field nhạy cảm | Field authorization từ chối |
| SQL injection downstream | Search filter có SQL-like text | SQL parameterization riêng |
| GraphQL upgrade | Schema/framework đổi | Complexity regression PASS |
| Persisted operation | Allowed operation + huge variables | Vẫn áp list budget |
| Query cost quota | Nhiều queries dưới per-request limit | Tổng quota phút/concurrency hoạt động |

### Các test quan trọng hơn “API trả lỗi”

Một test chỉ assert HTTP 400/GraphQL error có thể bỏ sót rằng resolver đã chạy trước khi lỗi được trả. Cần quan sát:

1. Không có DB query/remote call/side effect ngoài ý định nếu admission từ chối.
2. Không có background job tiếp tục tiêu CPU sau khi request bị cancel.
3. Không có cache/result leakage giữa tenants.
4. Complexity score phù hợp theo variables/fragments/aliases.
5. Response không chứa secrets hoặc stack trace khi lỗi.
6. Runtime quota vẫn hoạt động nếu cost estimator ước lượng thấp.

## 31. Unit test cho estimator: ví dụ bảng trường hợp

Nếu có hàm `estimateCost(document, variables, schema)` do ứng dụng hoặc thư viện cung cấp, test nên cố định **model weight** và **expected score**.

Ví dụ pseudocode, không phụ thuộc framework:

```text
Policy:
  Query.users weight = 2, max first=20
  User.id weight = 1
  User.posts weight = 3, max first=10
  Post.id weight = 1
  Post.comments weight = 4, max first=5
  Comment.id weight = 1

Test 1:
  query users(first: 1) { nodes { id } }
  expected illustrative score:
    2 + 1 = 3

Test 2:
  query users(first: 20) { nodes { id } }
  expected illustrative score:
    2 + 20 = 22

Test 3:
  query nested users(20) -> posts(10) -> comments(5)
  expected illustrative score:
    2 + 20 + 20*3 + 200 + 200*4 + 1000
  = 2082

Test 4:
  query uses alias twice for users(first: 20)
  expected score:
    model cost for two independent response keys;
    NOT deduplicate solely by field name

Test 5:
  query has fragment with comments under posts
  expected:
    same cost as equivalent inline selection
```

Các con số minh họa chỉ đúng với mô hình chi phí đã nêu; một thư viện production có thể tính wrapper/object/edge costs khác. Điều cần đảm bảo là **các tính chất bất biến**: tăng list bound không được làm score giảm, thêm expensive branch không được bị bỏ qua, dùng fragment không làm trốn cost, alias khác không bị đếm thiếu.

### Property-based / fuzz testing

Tạo các GraphQL documents hợp lệ nhỏ từ schema test, biến đổi bằng:

- Thêm một alias của expensive field.
- Chuyển selection vào fragment.
- Tăng `first` trong giới hạn.
- Đổi `@include` từ false sang true.
- Lồng một quan hệ list.
- Tăng số fragment spreads.
- Đổi concrete type branch trong union.

Kiểm tra score/side effects thay đổi theo mô hình đã định. Fuzzers phải chạy trong **isolated test environment** với AST size/time caps, không dùng production API.

## 32. Integration test: so estimated cost với actual work

Để hiệu chỉnh complexity score, thiết lập test resolvers/fake data sources có counters:

```text
Query.users called:       1 time
User.posts called:       20 times
Post.comments called:   200 times
DB batch fetch:            3 round trips
Materialized users:       20
Materialized posts:      200
Materialized comments:  1000
Response bytes:       measured
```

Đây chỉ là **fixture được kiểm soát**, không phải hành vi mặc định của mọi GraphQL server. Với DataLoader, số DB calls có thể ít hơn resolver calls nhưng số entities/bytes vẫn cao.

Một integration test tốt quan sát:

- Admission có xảy ra **trước** resolver execution không?
- Chi phí của aliases, fragments, variables có khớp model không?
- Khi cost thấp nhưng result quá lớn, runtime output limit có cắt an toàn không?
- Deadline được truyền tới DB/HTTP upstream không?
- Resolver field/object auth có chặn sai tenant không?
- Job bị cancel có ngừng truy cập backend không?
- Một persisted operation có variables vượt bound có bị từ chối không?
- Schema upgrade có khiến field weights quá thấp hoặc nested relation mới bị bỏ sót không?

**Không chỉ benchmark happy path**. Dùng dữ liệu lệch phân phối, list gần max, cache cold, upstream chậm và người dùng đồng thời trong môi trường test có giới hạn.

## 33. Hiệu chỉnh weights và rollout an toàn

Static cost weights dễ bị **lạc hậu** khi business/data volume thay đổi. Một field lúc đầu chỉ đọc bảng nhỏ, về sau có thể trở thành aggregate đắt trên hàng triệu rows.

Quy trình cải tiến:

1. **Inventory GraphQL fields/resolvers** có database, HTTP, search, CPU hoặc I/O đáng kể.
2. Chỉ định **owner** và base weights/list multipliers.
3. Dùng profiler/telemetry đo actual CPU, DB queries, rows, memory, response bytes theo operation.
4. So sánh estimated cost với actual work, tìm các field bị underweighted.
5. Viết regression tests cho high-cost operations.
6. Triển khai quan sát trước (shadow scoring) nếu có thể, nhưng hard runtime quotas vẫn phải có.
7. Chuyển sang enforcement với error codes/documentation rõ.
8. Thông báo client hợp lệ cần giảm `first`, bỏ field hoặc dùng report job async.
9. Phân loại trusted internal operations theo quyền và quotas riêng, không cấp bypass vô hạn.
10. Theo dõi false positives, availability và abuse signals sau rollout.

**Không cho schema registry hoặc tenant config tùy ý tự hạ weights** mà không có review/approval. Cập nhật schema/resolver phải bao gồm review complexity policy tương ứng.

## 34. Case study: dashboard SaaS nhiều tenant với truy vấn báo cáo

Một API GraphQL phục vụ dashboard bán hàng:

```graphql
type Query {
  organizations(first: Int): OrganizationConnection!
  salesReport(orgId: ID!, range: DateRangeInput!): SalesReport!
}

type Organization {
  id: ID!
  teams(first: Int): TeamConnection!
}

type Team {
  members(first: Int): UserConnection!
}

type User {
  id: ID!
  orders(first: Int): OrderConnection!
}

type SalesReport {
  totalRevenue: Float!
  topCustomers(first: Int): CustomerConnection!
}
```

Backend ban đầu không đặt pagination caps ở nested fields. Resolver `salesReport` chạy nhiều aggregations; nested `orders` gọi DB cho từng user. API chỉ kiểm tra request đã đăng nhập.

### 34.1. Query gây tải mà vẫn hợp lệ

```graphql
query HeavyDashboard {
  organizations(first: 50) {
    nodes {
      teams(first: 40) {
        nodes {
          members(first: 100) {
            nodes {
              orders(first: 100) {
                nodes {
                  id
                }
              }
            }
          }
        }
      }
    }
  }
}
```

Về mô hình fan-out thuần số học:

```text
organizations:           50
teams:              50 × 40 = 2,000
members:       50 × 40 × 100 = 200,000
orders:  50 × 40 × 100 × 100 = 20,000,000
```

**Đây là upper bound giả định mỗi cấp thực sự có đủ dữ liệu**, không phải khẳng định query nhất định trả 20 triệu orders. Nhưng nó cho thấy một client có thể đặt ra yêu cầu cực lớn thông qua nested list multipliers.

Kể cả database chỉ có vài nghìn orders, lối viết resolver N+1 có thể làm nhiều round trips. Và nếu `organizations` trả org ngoài tenant, lỗi authorization còn xảy ra độc lập.

### 34.2. Những lỗ hổng cần phân biệt

1. **Depth/fan-out:** nhiều nested lists nhân cardinality.
2. **Page sizes không có hard caps:** client có thể tăng arbitrarily.
3. **N+1:** resolver mỗi user tải orders riêng.
4. **Cost weighting thiếu:** `salesReport` aggregate không được tính đúng.
5. **Object authorization:** organizations/teams/orders cần tenant scope.
6. **Response amplification:** output có thể vượt memory/bandwidth.
7. **No per-tenant fairness:** một principal chiếm toàn bộ DB pool.
8. **Insufficient cancellation:** timeout ở HTTP nhưng DB vẫn chạy.
9. **Persisted query loophole:** một dashboard query được cache theo hash vẫn nhận variables làm cost tăng mạnh.
10. **Schema evolution:** thêm nested field mới có thể mở một fan-out mới.
11. **Logging/privacy:** raw query variables có thể chứa ID và thông tin riêng.
12. **Mutations/report jobs:** không nên cho một query trigger side effects ẩn hoặc job nặng không quota.

### 34.3. Thiết kế sửa

- Server định nghĩa max page size cho **mọi nested list**, chẳng hạn organizations ≤20, teams ≤10, members ≤30, orders ≤20 theo capacity đã đo.
- Đặt max depth và alias count.
- Ước lượng cost bằng weights/multipliers trên AST, variables và schema.
- Đặt per-operation và per-tenant budgets trước execution.
- Sử dụng DataLoader/batched database queries, projection và indexes.
- Đặt DB/time/output/concurrency hard limits.
- Áp tenant/object/field authorization ở data access layer.
- Với `salesReport` nặng, cân nhắc background report job có quotas, thay vì resolver blocking request.
- Gắn metrics estimated/actual cost theo operation ID/schema version.
- Không fail open nếu cost calculation lỗi.
- Test federation/subgraph budgets nếu dashboard hợp nhất nhiều services.

### 34.4. Luồng đề xuất

```text
Client dashboard request
  -> authn principal/tenant
  -> request body & document size policy
  -> parse/validate & variable coercion
  -> operation cost/depth/alias/list caps
  -> per-tenant cost quota
  -> execution with scoped DataLoaders + DB timeouts
  -> bounded result serialization
  -> audit operation ID / estimated and actual work
```

### 34.5. Ca kiểm thử quyết định

- Operation `HeavyDashboard` vượt score bị **chặn trước mọi resolver**.
- `first` vượt bound bị từ chối, kể cả khi nằm trong variable.
- Alias nhiều lần không bypass cost.
- Fragments không làm estimator bỏ chi phí.
- Organizations/teams/orders tenant B không truy xuất được bởi user A.
- DataLoader không cache cross-tenant.
- `salesReport` có weight tương ứng aggregate thực tế.
- DB query count/latency nằm trong quota dưới tải được thiết kế.
- Client disconnect/deadline dừng các hoạt động backend có thể cancel.
- Response size và mutation/report operations có hạn mức riêng.
- Persisted operation không nhận arguments ngoài policy.

## 35. Những ngộ nhận phổ biến

| Ngộ nhận | Sự thật |
| --- | --- |
| “GraphQL schema validation chặn mọi query nặng” | Validation chỉ xác nhận cú pháp/type rules, không đo workload thực tế |
| “Chỉ cần giới hạn depth” | Query nông có thể có rất nhiều aliases/expensive fields |
| “Chỉ cần giới hạn số ký tự query” | Một query ngắn có thể có list fan-out lớn |
| “Một field là một đơn vị CPU” | Resolver có thể gọi DB/HTTP/aggregate nặng |
| “Fragments giúp query gọn nên nhẹ hơn” | Fragments vẫn mở rộng selections khi thực thi |
| “Nhiều operations trong document sẽ cùng execute” | Chỉ operation được chọn sẽ execute; parse/validate vẫn xử lý document |
| “HTTP batching là một GraphQL spec operation” | Batching thường là transport/framework extension riêng |
| “Đã có pagination ở root thì nested lists an toàn” | Mỗi nested list cần bound riêng |
| “Variables không ảnh hưởng complexity” | `first`/filters/directives có thể đổi fan-out/chi phí |
| “Persisted query luôn là operation allowlist” | APQ/cache có thể đăng ký arbitrary query |
| “DataLoader làm query nào cũng rẻ” | Giảm round trips nhưng không tự giảm entity count/output |
| “Tắt introspection ngăn GraphQL DoS” | Nested lists/aliases vẫn có thể gửi |
| “GraphQL cost score thay DB timeout” | Actual workload có thể lệch estimation |
| “Timeout ở HTTP chắc chắn dừng DB” | Backend work có thể tiếp tục nếu cancellation không propagate |
| “Chỉ cần chặn ở gateway federation” | Subgraphs vẫn cần local resource/authorization limits |
| “Complexity guard ngăn SQL injection” | Resolver vẫn phải parameterize queries |
| “Query complexity score thấp thì có quyền truy cập” | Authorization hoàn toàn độc lập |
| “User trả phí có thể dùng unlimited budget” | Cần platform hard caps và fairness |
| “Một lỗi analysis nên cho chạy để giữ availability” | Fail-open làm mất admission control |
| “Test API trả error chứng minh không có DoS” | Phải quan sát side effects và resource consumption |

## 36. Checklist code review GraphQL Query Complexity

Trước khi merge một thay đổi GraphQL:

1. Endpoint có giới hạn HTTP body bytes, document bytes và variable payload bytes **trước parse** chưa?
2. Có hạn chế AST nodes/definitions/fragments/aliases và parse/validation work không?
3. Complexity analyzer có chạy **trước resolvers** không?
4. Nó tính đúng **operation được chọn**, không thực thi/đếm nhầm nhiều operations không?
5. Nó có xử lý fragments, inline fragments, field merging, aliases và directives đúng semantics không?
6. Variables có được GraphQL coercion trước cost calculation không?
7. Có xử lý omitted/null/default list arguments theo resolver contract không?
8. Mỗi nested list có max item count từ **server policy**, không tin raw client không?
9. Cost weights có phân biệt cheap scalar với expensive DB/remote/aggregate resolver không?
10. List multipliers có truyền qua từng cấp parent và các nhánh không?
11. Có max query depth, max aliases/breadth và max complexity score không?
12. Có per-principal/tenant cost rate limit, concurrency và job quota không?
13. Nếu hỗ trợ batching, có max batch size và total summed cost không?
14. Nếu hỗ trợ subscriptions/incremental delivery, có time/event/patch budgets không?
15. Nếu dùng federation, gateway và từng subgraph đều có limits không?
16. Persisted query có phải safelist thực sự, hay chỉ cache APQ đăng ký arbitrary source?
17. Variables của persisted operations vẫn bị áp pagination/cost policy chứ?
18. Resolvers có SQL parameterization, indexes, scoped filters và query timeouts không?
19. N+1 có được giảm bằng DataLoader/batching và loader cache có scoped theo request không?
20. Có authentication/object/field/tenant authorization độc lập không?
21. Có giới hạn result rows, captures, response bytes và serialization memory không?
22. Deadline/cancellation có propagate tới DB/upstreams không?
23. Khi complexity analyzer lỗi, code **fail closed** chứ?
24. Có metrics estimated vs actual work, errors, timeouts, DB calls và response bytes không?
25. Có test worst-case nested lists, aliases, fragments, variable limits, unauthorized tenant và output encoding không?
26. Cost weights được review khi schema/dependency/resolver behavior thay đổi không?
27. Có giảm thiểu cache stampede, retry storms và report jobs ngoài request path không?
28. Client errors và logs có tránh lộ raw query variables, secrets và stack traces không?
29. Operation đã được safelist có bị cấp quyền riêng theo role nếu cần không?
30. Tính năng này có thể chuyển sang **report/export job** với quotas riêng nếu chi phí quá lớn cho synchronous query không?

## 37. Ghi nhớ

**GraphQL Query Complexity** là cơ chế ước lượng và giới hạn **công việc mà một operation có thể gây ra**, không chỉ đếm số ký tự hay depth. Một query có thể hợp schema nhưng bị khuếch đại qua **nested lists, aliases, fragments, expensive resolvers, variables và remote federation calls**.

Phòng vệ cần nhiều lớp: **HTTP/AST limits → schema validation và variable coercion → complexity weights + list multipliers + depth/alias caps → per-tenant admission/rate/concurrency budget → resolver/DB/upstream timeouts và resource limits → bounded output/telemetry**. Persisted operation safelisting, DataLoader và schema design tốt giúp giảm bề mặt, nhưng không thay cơ chế chặn workload đắt.

Đừng đánh đồng query complexity với SQL injection hoặc authorization. Dù score thấp, resolver phải **parameterize SQL/NoSQL**, kiểm tra **tenant/object/field authorization**, dùng đúng output encoding ở sink và tránh rò dữ liệu qua cache. Dù query đã được cho phép, runtime vẫn cần **cancellation và hard limits** vì estimated cost có thể lệch actual work.

Mục tiêu cuối cùng là để client chọn **hình dạng dữ liệu hợp lý trong giới hạn được cấp quyền**, nhưng không được phép biến sự linh hoạt của GraphQL thành **khả năng tiêu thụ CPU, RAM, DB, network hoặc dữ liệu của tenant khác ngoài chính sách**.



