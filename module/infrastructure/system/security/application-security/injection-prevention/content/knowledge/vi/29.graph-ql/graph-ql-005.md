# Query depth limit trong GraphQL: giới hạn độ sâu truy vấn để bảo vệ tài nguyên và ranh giới thực thi

> **Chương:** GraphQL  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Chủ đề trực tiếp:** Query depth limit — định nghĩa, đo và cưỡng chế độ sâu của GraphQL operation trước khi thực thi; kết hợp với giới hạn độ phức tạp, kích thước danh sách, phân quyền và chống injection tại resolver.

## Mục tiêu học tập

Sau khi hoàn thành bài này, bạn có thể:

1. Giải thích vì sao một GraphQL schema có quan hệ đệ quy hoặc nhiều tầng quan hệ có thể khiến client gửi truy vấn gây tiêu tốn tài nguyên dù truy vấn **đúng cú pháp và hợp lệ theo schema**.
2. Định nghĩa rõ **query depth** theo đường đi của các field trong AST, kể cả selection set lồng nhau, fragment spread, inline fragment, alias và directive.
3. Phân biệt **độ sâu**, **độ rộng**, **số alias**, **số field được mở rộng**, **list cardinality**, **query complexity**, **DB cost**, **thời gian chạy** và **quyền truy cập**.
4. Đặt depth validation ở **trước bước execute/resolver**, sau khi parse và validate tài liệu GraphQL bằng các quy tắc chuẩn.
5. Hiểu nguy cơ khi bỏ qua fragment spreads, chỉ đo braces bằng regex, tính mỗi fragment một lần hoặc chỉ kiểm tra query từ HTTP GET mà quên batch/worker.
6. Triển khai một ví dụ TypeScript với `graphql-js` dùng GraphQL AST, giới hạn depth và số field sau mở rộng fragment, báo lỗi có kiểm soát.
7. Đặt giới hạn bổ sung cho list args, aliases, pagination, batch, rate, timeout, database queries và authorization tại từng resolver.
8. Xây bộ kiểm thử gồm truy vấn hợp lệ, quá sâu, fragment cycle, alias breadth, directives, introspection, variable list bounds và nhiều operation.
9. Đánh giá cách chọn threshold theo dữ liệu đo thực tế mà không biến một con số “max depth = N” thành lời bảo đảm an toàn tuyệt đối.

## 1. Query depth limit là gì?

**GraphQL** là ngôn ngữ truy vấn API cho phép client mô tả cấu trúc dữ liệu muốn nhận. Server cung cấp schema với các type và relationship fields; client chọn một **selection tree** gồm các field và nested selection sets.

Ví dụ:

```graphql
query GetTeam {
  team(id: "team-1001") {
    id
    name
    members(first: 10) {
      id
      manager {
        id
        name
      }
    }
  }
}
```

Một truy vấn như vậy có thể hợp lệ về mặt GraphQL, nhưng mỗi field lồng có thể kích hoạt resolver, truy vấn database, gọi service hoặc tải thêm dữ liệu.

**Query depth limit** là chính sách **giới hạn số tầng field selection tối đa** mà một operation được phép yêu cầu. Thay vì để client tạo đường đi quan hệ dài tùy ý, server tính độ sâu trên **document đã parse** và **từ chối operation vượt ngưỡng trước khi thực thi**.

### 1.1. Vì sao phù hợp với module Injection Prevention?

Điểm giao với injection không phải “GraphQL depth tự thân là SQL injection”. Vấn đề chung là **dữ liệu từ client quyết định cấu trúc xử lý mà server thực hiện**:

- Với SQL injection, dữ liệu làm thay đổi cú pháp SQL.
- Với command/template injection, dữ liệu bị diễn giải như lệnh hoặc biểu thức.
- Với GraphQL, client vốn được phép chọn selection tree **theo schema**, nhưng nếu không có **giới hạn cấu trúc và tài nguyên**, selection tree có thể buộc server làm công việc quá lớn.

Đây chủ yếu là rủi ro **resource exhaustion/denial of service (DoS)** và đôi khi khuếch đại lỗi authorization hoặc downstream injection ở resolver. **Depth limit là cơ chế giảm chi phí thực thi**, không phải bộ encode cho SQL, không thay authentication và không khắc phục XSS.

### 1.2. Khi schema có quan hệ đệ quy

Giả sử schema:

```graphql
type User {
  id: ID!
  name: String!
  manager: User
  reports(first: Int = 10): [User!]!
}

type Query {
  user(id: ID!): User
}
```

Một type `User` có thể dẫn tới `User` khác qua `manager` và `reports`. Schema đệ quy **không tự gây lỗi**; đây là mô hình phổ biến của tổ chức, cây bình luận, thư mục, danh mục sản phẩm hoặc mạng xã hội.

Nhưng client có thể gửi:

```graphql
query NestedManagers {
  user(id: "u-1") {
    manager {
      manager {
        manager {
          manager {
            id
          }
        }
      }
    }
  }
}
```

Nếu mỗi tầng làm một resolver call tốn kém, số tầng tăng sẽ tăng độ trễ, truy vấn backend hoặc số lần truy cập remote service. Nếu các field trả danh sách thay vì một object, số phần tử ở mỗi tầng còn có thể **nhân lên**.

### 1.3. GraphQL validation chuẩn chưa đủ để bảo vệ chi phí

Một GraphQL document có thể vượt qua kiểm tra cú pháp và validation theo schema mà vẫn gây công việc quá lớn. Những validation rules chuẩn đảm bảo nhiều tính chất về cấu trúc/type, nhưng **không tự áp một ngân sách tài nguyên phù hợp với ứng dụng**.

Cần bổ sung **query depth limit** và các resource policies khác phù hợp GraphQL server thực tế.

## 2. Định nghĩa chính xác độ sâu: đếm field trên đường dài nhất

Không có một con số chuẩn bắt buộc cho mọi framework về cách đếm depth. Trong bài này ta **định nghĩa minh bạch**:

> **Độ sâu của operation = số `Field` nodes lớn nhất trên một đường đi từ field gốc đến field lá. Root field được tính là 1; alias không làm tăng số tầng; fragment và inline fragment chỉ nối selection, không tự cộng một tầng.**

Ví dụ:

```graphql
query Example {
  viewer {
    id
    team {
      name
      owner {
        id
      }
    }
  }
}
```

Các đường đi:

| Đường field | Depth |
|---|---:|
| `viewer → id` | 2 |
| `viewer → team → name` | 3 |
| `viewer → team → owner → id` | **4** |

Vậy theo quy ước trên, `Example` có **max depth = 4**.

### 2.1. Vì sao phải nêu rõ root = 1?

Một số thư viện hoặc bài viết có thể đếm **nested selection levels** khác, ví dụ coi root = 0. Khi chuyển công cụ/phiên bản, ngưỡng `maxDepth = 8` không có ý nghĩa nếu không biết cách đếm.

Khi triển khai, hãy lưu:

- Thuật toán và cách đếm root/leaf.
- Có hay không tính introspection fields.
- Cách xử lý fragments, aliases và directives.
- Phiên bản thư viện và cấu hình plugin/rule.
- Test mẫu xác định số đếm mong đợi.

### 2.2. Leaf fields vẫn được tính

Trong ví dụ `viewer { id }`, `viewer` là tầng 1 và `id` là tầng 2. Một field scalar lá vẫn là `Field` node; theo định nghĩa bài này, ta tính nó.

Không được lẫn với **số dấu ngoặc nhọn `{`**. Ngoặc dùng để nhóm selection set; field lá không tự có một dấu `{` mở riêng. Đếm ngoặc sẽ dễ lệch một tầng và hoàn toàn bỏ qua logic fragment.

### 2.3. Sibling fields không cộng dồn thành depth

```graphql
query WideButShallow {
  viewer {
    id
    name
    email
    locale
    avatarUrl
  }
}
```

Các field `id`, `name`, `email`, `locale`, `avatarUrl` là **siblings**. Mọi đường đều dài 2, nên max depth = 2, **không phải 6**. Tuy nhiên, năm field vẫn có thể tạo chi phí khác nhau; depth không đo số field/độ rộng.

### 2.4. Alias đổi tên response key, không tạo tầng

```graphql
query Aliases {
  first: user(id: "u-1") { id }
  second: user(id: "u-2") { id }
  third: user(id: "u-3") { id }
}
```

Depth = 2, bất kể có ba alias. Nhưng server có thể phải chạy resolver `user` nhiều lần. Vì vậy **alias count/field breadth** cần giới hạn riêng, không thể đặt depth limit rồi coi như xong.

## 3. Fragment spreads và inline fragments phải được mở rộng khi đo

GraphQL cho phép tái sử dụng selection sets qua fragment.

### 3.1. Named fragment

```graphql
query UserOverview {
  viewer {
    ...UserDetails
  }
}

fragment UserDetails on User {
  team {
    owner {
      id
    }
  }
}
```

Nếu chỉ đi qua AST nodes nằm trực tiếp trong `query UserOverview`, ta có thể tưởng depth chỉ là 1. Nhưng khi mở rộng `UserDetails`, đường đi là:

```text
viewer (1)
  → team (2)
    → owner (3)
      → id (4)
```

**Depth = 4**. Chính sách chỉ đếm selection sets trong operation mà bỏ qua `FragmentSpread` sẽ đo thiếu.

### 3.2. Inline fragment

```graphql
query SearchResult {
  node(id: "n-1") {
    ... on User {
      team {
        owner {
          id
        }
      }
    }
  }
}
```

`... on User` là điều kiện type/nhánh selection, **không phải field**. Depth vẫn tính `node → team → owner → id` = 4 theo quy ước này.

### 3.3. Fragment được dùng nhiều lần

```graphql
query Twice {
  first: user(id: "u-1") { ...UserName }
  second: user(id: "u-2") { ...UserName }
}

fragment UserName on User {
  id
  name
}
```

`UserName` được dùng dưới hai root fields. Depth = 2, nhưng số field **sau mở rộng** nhiều hơn một lần xuất hiện của fragment.

Nếu muốn đếm field executions/expanded field occurrences để có thêm budget, không được chỉ duyệt mỗi **fragment definition đúng một lần trên toàn document**. Fragment cần được xét theo **mỗi vị trí spread**; mặt khác có thể dùng cache/memoization để tránh thuật toán quá tốn CPU, miễn không đếm thiếu context.

### 3.4. Fragment cycle không phải điều kiện hợp lệ để đo sâu vô hạn

Ví dụ mô tả một cycle:

```graphql
fragment A on User {
  manager { ...B }
}
fragment B on User {
  manager { ...A }
}
```

GraphQL document có **fragment cycle như vậy không hợp lệ** theo các quy tắc validation chuẩn. Pipeline an toàn nên:

1. Giới hạn kích thước/tokens trước parsing.
2. Parse và chạy **GraphQL validation rules**, bao gồm quy tắc không cho fragment cycle.
3. Chỉ chạy depth analysis sau validation.
4. Trong depth walker vẫn có guard/defensive limit để tránh treo nếu được gọi không đúng điều kiện.

Không nên xử lý một fragment cycle bằng việc “dừng duyệt và trả depth thấp” rồi tiếp tục execute.

### 3.5. Directive và runtime type condition

```graphql
query Conditional($includeManager: Boolean!) {
  viewer {
    id
    manager @include(if: $includeManager) {
      team { id }
    }
  }
}
```

Một **static depth policy** an toàn thường tính nhánh `manager` dù variable hiện tại là `false`. Bởi vì chính operation text có thể được gọi lại với variable khác và vì phụ thuộc vào variables trong depth analysis làm cache/policy khó nhất quán.

Tương tự, nếu inline fragment có type condition mà runtime object không khớp, static checker vẫn có thể tính nhánh đó như worst case. Đây là **bảo thủ có chủ đích**: một số query thực tế nhẹ vẫn có thể bị từ chối. Nếu muốn depth analysis nhạy với runtime types/variables, phải thiết kế mô hình và cache key riêng, không vô tình nới quyền.


## 4. Vì sao một truy vấn GraphQL sâu có thể gây quá tải?

### 4.1. Resolver chaining và N+1

Một truy vấn:

```graphql
query OrgGraph {
  organization(id: "org-1001") {
    teams(first: 30) {
      members(first: 30) {
        manager {
          team {
            name
          }
        }
      }
    }
  }
}
```

Theo quy ước đếm field:

```text
organization (1)
  → teams (2)
    → members (3)
      → manager (4)
        → team (5)
          → name (6)
```

Depth = 6. Nhưng chi phí không chỉ là số 6. Nếu một organization có 30 teams và mỗi team có 30 members, chỉ riêng hai tầng list có thể tạo tới **900 member objects** trước khi chạm đến manager/team resolver. Nếu từng resolver tự query database, N+1 có thể khuếch đại tổng truy vấn.

**Chú ý:** `30 × 30 = 900` là **ví dụ minh họa upper-bound của list cardinalities**, không phải chi phí được đảm bảo. Dữ liệu thực tế, pagination, caching, DataLoader và cách resolver batch ảnh hưởng mạnh.

### 4.2. Nested list branching

Mỗi lần đi qua một list field có thể nhân số object được xử lý với kích thước danh sách.

Giả sử mỗi tầng list có tối đa `b` phần tử và lồng `d` tầng, upper-bound theo mô hình đơn giản có thể tăng cỡ `b^d`. Tại `b = 20`, `d = 4`, số leaf object trong trường hợp đầy đủ là `20^4 = 160.000`.

Đây là **mô hình rủi ro**, không phải công thức chi phí chính xác cho một GraphQL server. Query depth limit giúp ngăn một trục phát triển, nhưng vẫn cần **pagination, list length bounds, query complexity và execution quotas**.

### 4.3. Không phải field nào cũng có giá như nhau

`id` lấy từ object đang có thường rẻ; `relatedDocuments` có thể gọi storage hoặc external API; `computeStatistics` có thể chạy aggregation nặng; `search` có thể quét nhiều record.

Vì vậy một query depth 3 vẫn có thể gây tốn tài nguyên nếu một field ở depth 2 kích hoạt tác vụ nặng. Không nên dùng “depth ≤ 8” như lời bảo đảm CPU/DB safe.

### 4.4. DoS khác dữ liệu nhạy cảm và injection ở resolver

Một query sâu có thể góp phần làm lộ nhiều quan hệ nếu resolver bỏ qua **field/object-level authorization**. Nhưng **depth limit không thay phân quyền**: ở depth 2 vẫn có thể truy cập dữ liệu tenant khác nếu resolver sai quyền.

Tương tự, một resolver có thể lấy `search(text: "...")` rồi ghép trực tiếp thành SQL/LDAP/regex/shell query. Đó là downstream injection; phải xử lý bằng **parameterization, allowlist structure hoặc API an toàn theo sink**.

## 5. Threat model: client kiểm soát điều gì?

Một GraphQL endpoint thông thường nhận:

- **Document source:** tên field, lựa chọn quan hệ, fragment, aliases, directives, operation names.
- **Variables:** giá trị arguments được khai báo type trong GraphQL document.
- **Operation name:** chọn operation sẽ execute nếu tài liệu chứa nhiều operations.
- **Extensions:** ví dụ persisted-query hash, metadata hoặc custom protocol theo server.
- **Transport:** HTTP GET/POST, WebSocket, multipart upload hoặc gateway/batch request nếu được bật.

GraphQL schema hạn chế loại field có thể yêu cầu, nhưng **không tự áp resource budget** thích hợp cho tất cả các cách ghép field.

### 5.1. Các lối lách khi chỉ kiểm tra request.query

| Điểm dễ bỏ qua | Vì sao quan trọng |
|---|---|
| Fragments | Nested fields có thể nằm trong fragment definition. |
| Inline fragments | Không tăng depth nhưng có selection sâu bên trong. |
| Aliases | Nhiều root fields cùng depth thấp vẫn có thể tốn kém. |
| Field arguments | `first: 100000`/`limit` có thể làm mỗi tầng list nặng. |
| Variables | `first: $n` có thể lớn dù source string bất biến. |
| Multiple operations | Operation được chọn theo `operationName`; phải validate đúng operation thực thi. |
| HTTP batching | Mỗi operation nhỏ nhưng tổng cả batch vượt ngân sách. |
| Persisted queries | Document được lấy từ hash/cache; vẫn phải có policy và version. |
| WebSocket/subscriptions | Mỗi subscription và mỗi event có thể có cost liên tục. |
| Introspection | Tooling có nhu cầu query riêng; không được mặc định bypass vô hạn. |
| Federation/gateway | Gateway depth không tự đo chi phí các downstream subgraphs. |
| Nhiều endpoint/worker | Chỉ harden HTTP router không tự bảo vệ các điểm gọi `execute` khác. |

### 5.2. Depth là tính chất cấu trúc, không phải giá trị JSON

Một operation với variable `$max: Int!` không thay depth khi client đổi `max`. Nhưng variable này có thể thay **số object** mà resolver trả về, nên hệ thống cần hai lớp:

1. **Static structural depth** trên GraphQL document.
2. **Argument/list/complexity quota** có thể tính hoặc kiểm tra theo variable values và policy của user.

Không trộn hai thành một “số depth” khó giải thích.

### 5.3. Query, mutation và subscription

Depth policy có thể áp cho **mọi operation type**, nhưng tác động và threshold có thể khác nhau:

- **Query:** rủi ro tải nhiều object và relation traversal.
- **Mutation:** selection set của response có thể rất sâu; mutation input còn có thể tạo side effect và cần quota riêng.
- **Subscription:** selection của event có thể lặp lại theo nhiều thông điệp; depth thấp chưa đủ nếu số connections/events không giới hạn.

Không được để mutation/subscription bypass toàn bộ depth check chỉ vì chúng không bắt đầu bằng keyword `query`.

## 6. Thiết kế pipeline GraphQL: chặn trước khi resolver chạy

Luồng lý tưởng:

```mermaid
flowchart TD
    A["HTTP/WS request"] --> B["Authentication, body bytes, rate limit"]
    B --> C["Parse GraphQL source với token limit"]
    C --> D["GraphQL standard validation theo schema"]
    D --> E["Chọn operation/operationName"]
    E --> F["Static depth check trên AST"]
    F --> G["Alias/field count, complexity, list bounds"]
    G --> H["Variable coercion + argument validation"]
    H --> I["Context, object-level authorization"]
    I --> J["Execute resolvers với timeout/DB quotas"]
    D --> X["Lỗi syntax/schema"]
    F --> X
    G --> X
    H --> X
    J --> K["Response và audit/observability an toàn"]
```

**Đây là mô hình thứ tự về nguyên tắc**, không phải API cố định của mọi framework. Một GraphQL server có thể coerce variables hoặc tạo context ở thời điểm khác; bất biến quan trọng là **không execute resolver khi depth/cost/authorization policy cần thiết chưa được chấp nhận**.

### 6.1. Phải validate GraphQL document chuẩn trước depth traversal

GraphQL validation phát hiện nhiều lỗi, gồm:

- Field không tồn tại hoặc không hợp lệ với type.
- Fragment type condition không tương thích.
- Fragment spread không xác định.
- Fragment cycles.
- Operation name/variable usage không hợp lệ.

Nếu chạy depth walker **trên AST chưa validate**, code phải tự bảo vệ khỏi cycle, missing fragment, unusual nodes và số lần mở rộng quá lớn. Cách an toàn là **standard validation trước, defensive checks trong walker**.

### 6.2. Kích thước và số token trước parse

Ngay cả khi depth limit được tính trước resolver, GraphQL source rất lớn vẫn có thể tốn CPU/RAM khi tokenize/parse/validate. Do đó:

- Giới hạn HTTP body/`query` source bytes ở gateway/framework.
- Cân nhắc parser token cap nếu thư viện/version hỗ trợ.
- Giới hạn số operation/fragments/AST nodes, aliases và kích thước variables.
- Có time/memory/concurrency limits cho request handling.
- Không đo depth bằng regex trên raw source vì source có comments, strings, fragments và GraphQL grammar riêng.

### 6.3. Chọn đúng operation

Một document có thể chứa nhiều named operations:

```graphql
query Summary {
  viewer { id }
}

query Detailed {
  viewer {
    manager {
      manager {
        manager { id }
      }
    }
  }
}
```

Nếu request có `operationName: "Detailed"`, depth checker phải đo operation **Detailed** trước execution. Nếu không chỉ định operation trong document có nhiều operations, server phải tuân semantics GraphQL và từ chối request mơ hồ.

Một chính sách khác có thể chọn **đo tất cả operations trong document**, dù chỉ một operation được thực thi. Cả hai có thể hợp lý, nhưng phải thống nhất với cách server chọn operation; đừng đo nhầm operation đầu tiên rồi execute operation thứ hai.

### 6.4. Fail closed nếu validation không chạy được

Nếu validation plugin bị lỗi, depth analyzer ném exception, operation document không được resolve hoặc framework nâng version làm hook không còn chạy, ứng dụng không nên tự chuyển sang `execute` không giới hạn để “giữ availability”. Cần **fail closed**, có alert/correlation ID và test đường lỗi.

## 7. Thuật toán depth analysis theo GraphQL AST

Một thuật toán cơ bản cho một operation:

1. Xây map từ tên named fragment sang `FragmentDefinitionNode`.
2. Bắt đầu từ `operation.selectionSet` với `currentDepth = 0`.
3. Với mỗi `Field`: tăng depth lên 1, cập nhật maximum, rồi duyệt `selectionSet` của field ở depth mới.
4. Với mỗi `InlineFragment`: duyệt `selectionSet` **không tăng depth**.
5. Với mỗi `FragmentSpread`: tìm definition; duyệt selection của fragment **không tăng depth**.
6. Nếu gặp fragment cycle/missing definition hoặc vượt budget mở rộng, **từ chối**.
7. Trả về maximum trên **mọi đường field** của operation đã chọn.

### 7.1. Tại sao không tăng depth cho named fragment?

Fragment là cơ chế reuse syntax, không phải resolver field. Nó chỉ chèn selection của mình vào cây query, nên cộng một tầng cho fragment sẽ làm méo số đo so với query viết inline.

### 7.2. Tại sao alias không tăng thêm tầng?

Alias đổi **response name** của field; underlying field vẫn ở cùng tầng. `first: user { id }` vẫn có hai field trên đường đi: `user → id`.

### 7.3. Tại sao phải có guard đối với fragment cycles?

GraphQL standard validation đã từ chối cycles, nhưng một tiện ích depth được gọi tách khỏi validation hoặc một upstream thay behavior vẫn có thể bị treo nếu code duyệt đệ quy vô hạn. Guard là **defense in depth**, và cycle phải gây reject, không trả depth thấp giả.

### 7.4. Nếu mở rộng fragment quá nhiều?

Một document nhỏ có thể reuse fragments nhiều lần; số field được duyệt sau mở rộng có thể lớn hơn số AST nodes gốc. Vì vậy walker nên:

- Có **expanded-field/visit budget**.
- Có giới hạn depth được kiểm tra ngay khi đi xuống.
- Có cap parser tokens/AST nodes trước đó.
- Có runtime timeout/resource caps.
- Trong hệ thống throughput lớn, cân nhắc memoization theo (fragment, depth context) hoặc analysis DAG mà **không đếm thiếu** số field executions/aliases.

**Depth limit không đồng nghĩa expanded field count limit.** Hai chỉ số có thể được đo cùng lúc nhưng mục đích khác nhau.


## 8. TypeScript với graphql-js: đo depth và expanded-field budget

Ví dụ dùng package `graphql` (GraphQL.js). Đây là **mẫu triển khai mang tính học tập**, cần kiểm tra phiên bản thư viện và tích hợp đúng lifecycle của GraphQL server đang dùng. Nó không tự thay thế rate limit, complexity analysis hoặc authorization.

### 8.1. Kiểu lỗi và bộ duyệt AST

```ts
import {
  Kind,
  type DocumentNode,
  type FragmentDefinitionNode,
  type OperationDefinitionNode,
  type SelectionSetNode,
} from "graphql";

type BudgetCode =
  | "QUERY_TOO_DEEP"
  | "QUERY_TOO_MANY_FIELDS"
  | "QUERY_FRAGMENT_INVALID";

class QueryBudgetError extends Error {
  constructor(readonly code: BudgetCode) {
    super(code);
    this.name = "QueryBudgetError";
  }
}

type Limits = {
  maxDepth: number;
  maxExpandedFields: number;
};

type DepthMetrics = {
  maxDepth: number;
  expandedFields: number;
};

export function measureOperationDepth(
  document: DocumentNode,
  operation: OperationDefinitionNode,
  limits: Limits
): DepthMetrics {
  const fragments = new Map<string, FragmentDefinitionNode>();

  for (const definition of document.definitions) {
    if (definition.kind === Kind.FRAGMENT_DEFINITION) {
      fragments.set(definition.name.value, definition);
    }
  }

  const activeFragments = new Set<string>();
  let deepest = 0;
  let expandedFields = 0;

  function walk(
    selections: SelectionSetNode,
    parentDepth: number
  ): void {
    for (const selection of selections.selections) {
      switch (selection.kind) {
        case Kind.FIELD: {
          const nextDepth = parentDepth + 1;
          expandedFields += 1;

          if (nextDepth > limits.maxDepth) {
            throw new QueryBudgetError("QUERY_TOO_DEEP");
          }
          if (expandedFields > limits.maxExpandedFields) {
            throw new QueryBudgetError("QUERY_TOO_MANY_FIELDS");
          }

          deepest = Math.max(deepest, nextDepth);

          // Field không có selectionSet là scalar/leaf.
          if (selection.selectionSet) {
            walk(selection.selectionSet, nextDepth);
          }
          break;
        }

        case Kind.INLINE_FRAGMENT:
          // Inline fragment không phải Field, không cộng depth.
          walk(selection.selectionSet, parentDepth);
          break;

        case Kind.FRAGMENT_SPREAD: {
          const name = selection.name.value;
          const fragment = fragments.get(name);

          // Standard GraphQL validation phải chạy trước;
          // đây là guard khi helper bị gọi sai.
          if (!fragment || activeFragments.has(name)) {
            throw new QueryBudgetError("QUERY_FRAGMENT_INVALID");
          }

          activeFragments.add(name);
          try {
            // Spread tái sử dụng selections tại context depth hiện tại.
            walk(fragment.selectionSet, parentDepth);
          } finally {
            activeFragments.delete(name);
          }
          break;
        }
      }
    }
  }

  // Quy ước: root Field = depth 1.
  walk(operation.selectionSet, 0);

  return {
    maxDepth: deepest,
    expandedFields,
  };
}
```

### 8.2. Những điều thuật toán làm đúng

- Với `Field`, depth được tăng **đúng một**. Field scalar lá cũng tính.
- Với `InlineFragment`, type condition không thêm tầng.
- Với `FragmentSpread`, thuật toán duyệt definition được tham chiếu **ở depth hiện tại**.
- Một fragment được spread hai lần sẽ được duyệt hai lần; metric `expandedFields` phản ánh số **field occurrences trong cây sau mở rộng**, không phải số tên field duy nhất.
- `activeFragments` chỉ theo dõi **nhánh đệ quy hiện tại**, do đó dùng lại một fragment ở hai siblings hợp lệ không bị nhầm với cycle.
- Nếu depth hoặc số field vượt budget thì **throw trước execution**.
- Alias không được tính là thêm tầng. Một alias vẫn là một `Field` và góp vào expanded-field count.

### 8.3. Giới hạn chính xác của `expandedFields`

Metric trong hàm này **không phải một cost estimator đầy đủ**. Nó đếm field nodes sau mở rộng fragment theo đường duyệt tĩnh:

- Không nhân với số object trong list.
- Không biết field nào truy vấn database hoặc có cached resolver.
- Không cộng một chi phí khác nhau cho `id` và `exportStatistics`.
- Không loại nhánh bị skip bởi `@skip`/`@include` hoặc không phù hợp runtime type condition.
- Không tự mô phỏng field merging/duplicate selection behavior của execution engine.
- Không tính chi phí variable coercion, parsing, validation hoặc remote subgraph work.

Nó hữu ích như **một bộ hạn chế cấu trúc bổ sung**; trong production cần thuật toán complexity/cost theo schema và đo thực tế.

### 8.4. Vì sao cần validate document trước khi gọi helper?

Hàm `measureOperationDepth` giả định AST operation phù hợp GraphQL document/schema. Khi chưa validate, một AST có fragment cycle hoặc spread không tồn tại có thể khiến bộ phân tích bị lỗi hoặc lãng phí thời gian. Ở đây cycle/missing fragment được từ chối bằng guard, nhưng **không thay** các GraphQL validation rules chuẩn (type condition, fields, arguments, variable types, operation semantics...).

## 9. GraphQL request preflight: syntax → schema → budget

Một ví dụ preflight kết hợp `parse`, `validate`, `getOperationAST` và hàm đo ở mục trước:

```ts
import {
  parse,
  validate,
  getOperationAST,
  type GraphQLSchema,
  type DocumentNode,
} from "graphql";

const MAX_QUERY_BYTES = 16_384;
const MAX_PARSE_TOKENS = 5_000;

// Chỉ là ví dụ minh họa; số thực phải theo đo đạc của ứng dụng.
const LIMITS = {
  maxDepth: 8,
  maxExpandedFields: 300,
};

type PreflightResult = {
  document: DocumentNode;
  metrics: { maxDepth: number; expandedFields: number };
};

type PublicQueryCode =
  | "GRAPHQL_SYNTAX_INVALID"
  | "GRAPHQL_SCHEMA_INVALID"
  | "GRAPHQL_OPERATION_INVALID"
  | "GRAPHQL_QUERY_TOO_LARGE";

class PublicQueryError extends Error {
  constructor(readonly code: PublicQueryCode) {
    super(code);
  }
}

export function preflightGraphQL(
  schema: GraphQLSchema,
  querySource: string,
  operationName?: string
): PreflightResult {
  if (typeof querySource !== "string" ||
      Buffer.byteLength(querySource, "utf8") > MAX_QUERY_BYTES) {
    throw new PublicQueryError("GRAPHQL_QUERY_TOO_LARGE");
  }

  let document: DocumentNode;
  try {
    // maxTokens có trên các GraphQL.js versions hỗ trợ
    // ParseOptions.maxTokens; hãy verify version thực tế.
    document = parse(querySource, {
      maxTokens: MAX_PARSE_TOKENS,
    });
  } catch {
    // Không phản chiếu raw parser exception cho client.
    throw new PublicQueryError("GRAPHQL_SYNTAX_INVALID");
  }

  // Chạy đầy đủ validation rules theo GraphQL schema.
  // Invalid fragments/fields/types không được execute.
  const errors = validate(schema, document);

  if (errors.length > 0) {
    throw new PublicQueryError("GRAPHQL_SCHEMA_INVALID");
  }

  const operation = getOperationAST(
    document,
    operationName
  );
  if (!operation) {
    // Nhiều operations không có tên được chọn, hoặc tên sai.
    throw new PublicQueryError("GRAPHQL_OPERATION_INVALID");
  }

  const metrics = measureOperationDepth(
    document,
    operation,
    LIMITS
  );

  return { document, metrics };
}
```

Đây là **preflight, không phải một GraphQL HTTP server đầy đủ**. Cần tích hợp ở thời điểm trước khi GraphQL engine gọi `execute`; nếu GraphQL framework tự `parse/validate/execute` ngay trong một hàm không cho chèn bước policy, phải dùng plugin/validation rule/lifecycle hook được framework đó hỗ trợ.

### 9.1. Những giả định trong code

- `Buffer.byteLength` phù hợp với môi trường Node.js. HTTP gateway/framework phải còn giới hạn **toàn bộ body JSON/variables** trước khi cấp phát chúng, không chỉ `querySource`.
- `parse` có thể ném cả lỗi cú pháp và token limit. Ví dụ gộp chúng vào public `GRAPHQL_SYNTAX_INVALID`; production có thể phân loại `QUERY_TOO_LARGE` riêng theo policy.
- `validate(schema, document)` chạy standard rules; nếu dùng `rules` tùy chỉnh, không được vô tình **bỏ hết `specifiedRules`**.
- `getOperationAST` chọn operation theo tên; cần dùng **chính operationName đó** trong bước execute.
- `LIMITS.maxDepth = 8` và `maxExpandedFields = 300` **không phải giá trị chuẩn hoặc đủ cho mọi dịch vụ**. Phải đo từ workload/field costs, tránh sao chép không suy xét.
- Mặc dù preflight ở đây nhận `operationName?`, nếu GraphQL transport cho phép body chứa nhiều operations hoặc batching, phải bảo vệ **từng operation được execute** và ngân sách tổng của một HTTP request.

### 9.2. Tích hợp `execute` theo mô hình an toàn

```ts
import { execute, type GraphQLSchema } from "graphql";

async function executeApprovedRequest(
  schema: GraphQLSchema,
  query: string,
  operationName: string | undefined,
  variables: Record<string, unknown>,
  trustedContext: object
) {
  const { document } = preflightGraphQL(
    schema, query, operationName
  );

  // Trước khi execute cần thêm limits theo variables/list args,
  // rate/complexity budgets và authentication/authorization context.
  return await execute({
    schema,
    document,
    operationName,
    variableValues: variables,
    contextValue: trustedContext,
  });
}
```

**Điểm thiết kế:** `trustedContext` nên được dựng từ identity/session được server xác minh, không copy raw `tenantId` từ variables. `execute` vẫn cần resolvers kiểm tra quyền riêng đối với từng object và field.

Đoạn ví dụ cố ý không thay thế toàn bộ business middleware; `preflightGraphQL` chỉ đảm bảo **đã kiểm tra syntax/schema và depth/expanded-field budget theo mô hình đã định nghĩa**.

### 9.3. Tránh check–execute mismatch

Những lỗi tích hợp nguy hiểm:

```text
Preflight query A → execute query B
Preflight operation "Summary" → execute operation "Detailed"
Preflight persisted hash h1 → resolve lại thành document khác lúc execute
Preflight schema version v1 → execute theo schema v2 không được kiểm tra
Preflight chỉ HTTP GET → POST/WebSocket bypass
```

Muốn đảm bảo, dùng **cùng parsed DocumentNode, operationName, schema/policy context** giữa preflight và execute, hoặc cache analysis bằng key gồm đầy đủ các thông tin cần thiết. Nếu thay source hay schema sau check, phải kiểm tra lại.

## 10. Chọn cách tích hợp: validation rule, plugin hay gateway

### 10.1. Validation rule trong GraphQL.js

GraphQL.js có extension point cho `ValidationRule` để duyệt AST và thêm lỗi trước execution. Nhiều ứng dụng/framework cũng cung cấp plugin hoặc thư viện depth-limit. Khi dùng chúng, phải xác minh:

- Rule được đăng ký cho **mọi operation type** mà service hỗ trợ?
- Có duyệt named fragments và inline fragments đúng hay không?
- Cách đếm root/leaf/introspection khác quy ước bài này không?
- Missing fragment/cycle được standard validation từ chối không?
- Rule chạy trên selected operation hay toàn document?
- Rule có được gọi trên persisted queries, request batching, WebSocket và federation không?
- Thư viện xử lý resolver field cost/complexity hay chỉ đo depth?
- Khi rule lỗi, framework có **fail closed** không?

Có thể chọn custom AST walker như trên để minh họa algorithm, nhưng trong sản phẩm phải bảo trì nó qua test và version upgrades. Sử dụng thư viện chuyên dụng được duy trì cũng cần audit semantics thay vì chỉ đọc tên “depthLimit”.

### 10.2. GraphQL server plugins

Những framework như Apollo Server, Yoga hoặc server có plugin/hooks có thể cho phép thực hiện request policy trước execution. **Tên hook/cấu hình cụ thể phụ thuộc phiên bản**, nên không giả định một đoạn sample plugin sẽ hoạt động trên mọi phiên bản.

Bất biến cần giữ:

```text
on incoming request:
  transport limits + authentication
  parse and validate GraphQL document
  calculate depth/complexity on executable operation
  reject on budget failure
  execute only if accepted
  enforce per-resolver authz and DB quotas
```

Đừng đặt depth check trong resolver `Query.viewer`. Khi resolver đó được gọi, server đã bắt đầu execute; một số field/resolver khác có thể đã chạy trước khi check hoàn tất.

### 10.3. API gateway/federation

GraphQL gateway có thể bảo vệ document trước khi phân phối tới subgraphs, nhưng:

- Subgraph có thể bị gọi trực tiếp nếu không bị hạn chế network/authn.
- Gateway query plan có thể chuyển một field thành nhiều remote requests.
- Depth ở public schema không tự phản ánh cost tại subgraph database.
- Một subgraph schema update có thể tăng cost của field không làm thay đổi public depth.
- Gateway phải hiểu aliases, fragments và operation semantics chính xác.

Nên có **budget ở edge** và **quota/authorization tại resolver/subgraph/backend** theo nhu cầu, không dựa một lớp đơn độc.


## 11. Độ sâu không thay giới hạn độ rộng, alias và chi phí resolver

### 11.1. Một query nông vẫn có thể rất rộng

```graphql
query ManyAliases {
  a: user(id: "u-1") { id }
  b: user(id: "u-2") { id }
  c: user(id: "u-3") { id }
  d: user(id: "u-4") { id }
  e: user(id: "u-5") { id }
}
```

Depth chỉ bằng **2**, nhưng số lần resolver `user` cần làm việc có thể tăng với số alias và cách GraphQL executor group field response keys.

Vì vậy cần một hoặc nhiều quota:

- Số aliases tối đa.
- Số root fields/field nodes sau fragment expansion.
- Tổng query complexity points.
- Số database calls/backend requests.
- Tổng bytes response hoặc số objects trả về.
- Request rate/concurrency theo actor/tenant.

### 11.2. Fragment repetition làm AST source trông nhỏ hơn execution tree

```graphql
query MultipleUsers {
  first: user(id: "u-1") { ...UserProfile }
  second: user(id: "u-2") { ...UserProfile }
  third: user(id: "u-3") { ...UserProfile }
}

fragment UserProfile on User {
  id
  name
  team {
    id
    name
  }
}
```

`UserProfile` xuất hiện một lần ở phần definitions, nhưng được dùng ba lần. Nếu cost analyzer chỉ cộng chi phí fragment definition một lần, nó có thể **đếm thiếu**.

Metric `expandedFields` trong ví dụ AST walker tăng cho mỗi spread. Tuy nhiên, nếu client sử dụng aliases, các field khác nhau với cùng arguments, GraphQL execution có thể thực hiện công việc khác với cách đơn giản đếm field; **query complexity nên phản ánh behavior của resolver**.

### 11.3. Một field list lớn ở depth thấp

```graphql
query ShallowButLarge {
  users(first: 100000) {
    id
  }
}
```

Depth = 2, nhưng `first: 100000` có thể làm database hoặc response lớn. **Depth limit không bảo vệ** trường hợp này.

Ngay cả khi query chỉ có `users { id }`, nếu `users` trả toàn bộ database vì không có pagination/limit, chi phí vẫn có thể rất lớn. Server phải **giới hạn từ schema + resolver**, không chỉ hy vọng client chọn giá trị hợp lý.

## 12. Giới hạn list arguments, variables và pagination

### 12.1. Cho client chọn trong miền hợp lệ

Một field GraphQL:

```graphql
type Query {
  users(first: Int = 20, after: String): UserConnection!
}

type UserConnection {
  edges: [UserEdge!]!
  pageInfo: PageInfo!
}

type UserEdge {
  node: User!
  cursor: String!
}

type PageInfo {
  hasNextPage: Boolean!
  endCursor: String
}
```

GraphQL `Int` đảm bảo dữ liệu input có kiểu integer hợp lệ theo hệ GraphQL, nhưng **không tự biết** `first=100000` là quá lớn cho server. Cần policy:

```text
first omitted -> default 20
first >= 1 and <= 50 -> chấp nhận
first <= 0 or first > 50 -> reject với code phù hợp
```

**Giá trị 50 chỉ minh họa**. Threshold phải dựa trên field cost, workload, quyền người gọi và khả năng database.

### 12.2. TypeScript resolver áp bounds

```ts
type PageArgs = {
  first?: number | null;
  after?: string | null;
};

function requirePageSize(value: number | null | undefined): number {
  const result = value ?? 20;

  if (!Number.isSafeInteger(result) ||
      result < 1 ||
      result > 50) {
    throw new Error("PAGINATION_LIMIT_INVALID");
  }
  return result;
}

const resolvers = {
  Query: {
    users: async (
      _parent: unknown,
      args: PageArgs,
      context: TrustedContext
    ) => {
      const limit = requirePageSize(args.first);

      // Hàm DB phải áp tenant scope và cursor validation;
      // không tin raw tenant ID từ GraphQL variables.
      return context.repositories.users.findPage({
        tenantId: context.identity.tenantId,
        limit,
        after: args.after ?? undefined,
      });
    },
  },
};
```

`TrustedContext`, database repository và cursor contract là abstractions minh họa. Resolver cần thực sự áp `LIMIT`/pagination ở storage layer, không fetch hàng triệu bản ghi rồi `slice(0, limit)` trong memory.

### 12.3. Variables không thay depth nhưng thay cost

```graphql
query Users($n: Int!) {
  users(first: $n) {
    edges {
      node {
        id
        name
      }
    }
  }
}
```

Depth của document không đổi khi `$n` là 5 hay 50000, nhưng cost thay đổi mạnh. Vì vậy một complexity estimator có thể cần **variableValues đã được coerce/validate**, còn depth rule tĩnh đo từ operation.

Không nên coi client đã khai báo `$n: Int!` là đủ; type check chỉ biết `Int`, không biết miền giá trị business.

### 12.4. Các list nested có thể nhân nhau

```graphql
query TeamMembers($teams: Int!, $members: Int!) {
  organization(id: "org-1") {
    teams(first: $teams) {
      members(first: $members) {
        id
      }
    }
  }
}
```

Nếu cho `teams <= 50` và `members <= 50` thì tối đa lý thuyết `50 × 50 = 2500` members được chọn, trước khi tính thêm field cost. Một query có depth 4 vẫn có thể nặng.

Thực hành tốt: complexity analyzer **nhân chi phí subtree theo estimated/max list cardinality**, thay vì chỉ cộng một điểm cho list field; có thể chọn cost cap thấp hơn khi lồng nhiều collection.

### 12.5. Hạn chế input list và filter complexity

Ngoài output lists, GraphQL arguments cũng có thể là list hoặc nested input object:

```graphql
query ManyIds($ids: [ID!]!) {
  usersByIds(ids: $ids) { id }
}
```

Kiểu `[ID!]!` không tự giới hạn `ids.length`. Resolver cần max items, dedup, total byte limits, validation từng ID và tenant authorization. Những filter có nhiều `or`/`and` cũng cần giới hạn số clauses và tránh nối input thành SQL query string.

## 13. Query complexity: mô hình chi phí thay cho một con số depth

### 13.1. Complexity budget theo schema

Ví dụ mô hình **khái niệm**:

```text
cost(scalar field) = 1
cost(object field) = base weight + cost(child selections)
cost(list field) = base weight + maxListSize * cost(children)
total operation cost = tổng cost root selections
```

Đây chỉ là mô hình minh họa. Một schema thực tế có thể dùng:

- Trọng số khác nhau theo field.
- Maximum number of items theo argument và server policy.
- Một số resolver có cache hoặc DataLoader.
- Operation type/role-specific budgets.
- Estimated database/cross-service fan-out.
- Actual execution time và dữ liệu đo vận hành.

Cần kiểm tra complexity implementation với **fragments, aliases, directives, variables, repeated nested lists, field merging** và runtime schema.

### 13.2. Static estimate và actual cost có thể khác nhau

Một static query with `users(first: 50)` có thể trả 0 user khi filter không match, hoặc 50 user khi nhiều dữ liệu. Cost estimate thường chọn **upper-bound hoặc một trọng số bảo thủ** vì không biết kết quả trước khi chạy.

Nếu dùng actual runtime cost để cắt giữa chừng, cần lưu ý **một phần resolver có thể đã có side effects**. Với query read-only, runtime budgets vẫn hữu ích, nhưng static validation trước execution mới chặn được những operation vượt giới hạn rõ ràng.

### 13.3. DataLoader và caching không thay quota

DataLoader/batched fetching giảm N+1 và DB roundtrips, nhưng không tự hạn chế **tổng số object** hoặc số lần client gửi query. Đừng bỏ depth/complexity/list caps chỉ vì các resolver đã dùng DataLoader.

### 13.4. Query complexity cũng chưa phải bảo đảm tuyệt đối

Một field được gán weight 10 có thể tốn gấp 100 lần sau khi data distribution thay đổi. Do đó cần kết hợp:

- Query/argument validation trước execution.
- Database statement timeout, connection pool limits và index.
- Backend request timeouts/circuit breakers.
- Rate/concurrency limit theo user/tenant/IP tùy threat model.
- Response payload/streaming limits.
- Telemetry p95/p99, slow fields và query shape.
- Access controls trên expensive operations.

## 14. Request batching, aliases và persisted queries

### 14.1. HTTP batching

Một số GraphQL server/gateway hỗ trợ một HTTP request chứa **mảng nhiều operations**. Tùy implementation, batching có thể là extension chứ không phải mọi GraphQL endpoint đều hỗ trợ giống nhau.

Nếu bật batching, áp:

1. **Per-operation depth/cost checks**.
2. Maximum operations per batch.
3. **Aggregate cost budget** cho toàn batch.
4. Tổng request bytes/variables/response bytes.
5. Cùng authentication/tenant scope cho mỗi operation.
6. Concurrency/rate quotas theo actor.

Nếu không có nhu cầu batching, **tắt** tính năng này tại transport thay vì để client đóng gói vô số query nhỏ.

### 14.2. Alias quota

```graphql
query AliasFanout {
  u1: user(id: "u-1") { id }
  u2: user(id: "u-2") { id }
  u3: user(id: "u-3") { id }
}
```

Aliases hợp lệ trong GraphQL và hữu ích cho client, nhưng có thể tăng số resolver branches. Limit alias count/breadth riêng, không đếm alias thành depth giả.

### 14.3. Persisted queries và allowlisted operations

**Persisted queries** cho phép client gửi hash/ID thay vì toàn bộ document; server tìm lại document đã đăng ký hoặc cache (semantics tùy implementation).

Ưu điểm bảo mật:

- Có thể **chỉ cho phép những operation đã được review** với chi phí biết trước.
- Giảm việc nhận arbitrary query text khi dùng **persisted operation allowlist** ở production.
- Cache preflight metrics theo document/schema/policy version.

Nhưng cần phân biệt:

- **APQ (automatic persisted queries)** thường cho phép client upload/register query khi cache miss; nó không mặc nhiên là một **security allowlist**.
- Một hash khớp document vẫn không bảo vệ variable `first=100000` hoặc user thiếu authorization.
- Cần chống hash/key mismatch, cache poisoning và chính sách cập nhật schema/query version.
- Khi cache kết quả depth/cost phải gắn key với **document content, schema version, analyzer version và policy**; khi variables ảnh hưởng cost, phải kiểm tra phần variable-dependent tương ứng.
- Persisted IDs không có nghĩa là quyền truy cập; per-field/per-object authorization vẫn cần.

### 14.4. Introspection và tooling

GraphQL introspection cần cho IDE/schema explorer/code generation, có thể có nested `ofType`. Một depth limit quá thấp có thể làm hỏng tooling hợp lệ.

Các lựa chọn có thể gồm:

- Chọn một threshold chung đủ cho tooling đã kiểm thử.
- Dùng persisted/allowlisted introspection operation được review với identity/role riêng.
- Cung cấp schema registry/documentation qua kênh chuyên dụng.
- Hạn chế introspection ở môi trường production nếu sản phẩm thực sự không cần nó, đồng thời biết đây **không phải** biện pháp chính chống depth/authorization flaws.

Không bật “unlimited depth cho mọi query có `__schema` hoặc `__type`” như một bypass thô; người gửi có thể kết hợp các field hoặc alias khác trong cùng operation. Ngoại lệ phải gắn với **operation đã được định danh/chấp thuận**, không chỉ một substring.

### 14.5. Subscriptions và chi phí lâu dài

Subscriptions có thể có selection set depth thấp nhưng chạy lại theo nhiều sự kiện:

```graphql
subscription LatestEvents {
  newMessage {
    id
    sender { name }
  }
}
```

Cần giới hạn:

- Số active subscriptions per identity/tenant.
- Event rate/backpressure.
- Chi phí xử lý mỗi event.
- Duration/lifecycle cleanup.
- Depth/complexity của selection set.
- Quyền đọc event và field cho từng recipient.

Đừng chỉ validate một lần lúc kết nối rồi quên resource budgets cho sự kiện phát sinh sau đó.


## 15. Bảo vệ resolver: depth limit không thay parameterization và authorization

### 15.1. GraphQL variables không tự parameterize SQL

Ví dụ GraphQL operation:

```graphql
query SearchUsers($name: String!) {
  usersByName(name: $name) {
    id
    name
  }
}
```

Việc dùng GraphQL variable `$name` giúp truyền giá trị qua GraphQL protocol đúng kiểu, nhưng **không tự parameterize SQL ở database**. Resolver sau vẫn nguy hiểm:

```ts
// KHÔNG NÊN: raw GraphQL argument bị ghép vào SQL.
async function usersByName(
  _parent: unknown,
  args: { name: string },
  ctx: Context
) {
  const sql = "SELECT id, name FROM users WHERE name = '" +
    args.name + "'";
  return ctx.db.query(sql);
}
```

Thay bằng prepared/parameterized query và tenant filter:

```ts
async function usersByName(
  _parent: unknown,
  args: { name: string },
  ctx: Context
) {
  const name = requireBoundedName(args.name);
  const tenantId = ctx.identity.tenantId;

  return ctx.db.query(
    "SELECT id, name FROM users " +
    "WHERE tenant_id = $1 AND name = $2 LIMIT 51",
    [tenantId, name]
  );
}
```

`ctx.db.query` trong ví dụ giả định dùng driver có syntax placeholders `$1`/`$2` (ví dụ một driver PostgreSQL). Cần kiểm tra API/placeholder syntax của driver thật; không chuyển nguyên ví dụ sang một backend khác.

### 15.2. Depth không bảo vệ field-level permissions

```graphql
query SmallButUnauthorized {
  user(id: "other-tenant-user") {
    email
  }
}
```

Depth = 2, nhưng nếu caller không có quyền đọc email của user đó thì truy vấn vẫn phải bị **từ chối hoặc không trả dữ liệu trái quyền**. Không áp authz chỉ ở root rồi cho nested resolvers tự truy cập arbitrary object IDs.

Các quyền cần xem:

- Authentication: caller là ai?
- Tenant scope: dữ liệu thuộc tenant nào?
- Object-level authorization: có được đọc ID này không?
- Field-level authorization: có quyền đọc `email`, `salary`, `privateNote` không?
- Action-level authorization: mutation nào được phép?
- Data minimization: resolver có trả thêm field so với selection và quyền không?
- Rate/cost per role: field nặng có cần role riêng không?

### 15.3. Alias và introspection không được bypass authz

Một field dù được gọi dưới alias khác vẫn chạy cùng authorization policy. Không phân quyền theo **response key** như `a: salary` vì alias có thể do client đổi tên; phải gắn policy với **field definition và object**.

Introspection có thể giúp client biết schema, nhưng ngay cả khi tắt introspection, caller vẫn có thể gọi các field có sẵn nếu biết tên; **không dùng introspection disable như biện pháp thay authz**.

### 15.4. Mutation cần kiểm tra side effects độc lập

Một mutation depth 1 hoặc 2 vẫn có thể gây thay đổi quan trọng:

```graphql
mutation DeleteFile($id: ID!) {
  deleteFile(id: $id) {
    success
  }
}
```

Depth = 2. Vấn đề an ninh chính là quyền xóa, ID ownership, idempotency/transaction và tác dụng phụ. Depth budget có ích cho response selection, nhưng không đủ để quyết định có được thực hiện mutation.

### 15.5. Resolver có thể chứa các injection sink khác

| Resolver xử lý | Rủi ro độc lập | Biện pháp |
|---|---|---|
| Tìm kiếm database | SQL/NoSQL injection | Bind values, type/schema, allowlist operators. |
| Lọc directory | LDAP injection | Context-safe encoding/binding theo LDAP API. |
| Tìm node trong XML | XPath/XQuery injection | Parameter binding, static XPath. |
| Tạo report shell | OS command/argument injection | Executable cố định, argv tách biệt, option allowlist. |
| Render mô tả | XSS/template injection | Output encoding, template source cố định. |
| Tải URL | SSRF | URL scheme/host/redirect/egress policy. |
| Lấy file | Path traversal | Opaque ID, root confinement và quyền file. |
| Gọi AI/tool | Prompt/tool injection | Tách dữ liệu/chỉ thị, công cụ giới hạn và authz. |

**Query depth limit là một rào chắn chống lạm dụng tài nguyên, không phải một “injection sanitizer” tổng quát.**

## 16. Thiết kế schema để giảm đường đi chi phí cao

### 16.1. Relationship fields đệ quy cần mục tiêu rõ

Với một type có thể trỏ lại chính nó:

```graphql
type Category {
  id: ID!
  name: String!
  parent: Category
  children(first: Int = 10, after: String): CategoryConnection!
}
```

Schema không sai; cần:

- Query depth cap và list cap.
- Complexity weight cho `children`.
- Giới hạn pagination và stable sort/cursor.
- Resolver batching/caching khi phù hợp.
- Phân quyền từng node/danh mục.
- Database index/statement timeout.

Đối với business use case chỉ cần 1–2 level, có thể thiết kế **endpoint/field chuyên dụng** thay vì mở một graph traversal chung có chi phí khó đoán.

### 16.2. Bounded connection thay vì unbounded arrays

Một field:

```graphql
users: [User!]!
```

nếu trả tất cả users trong database có thể tốn kém ngay ở depth 1. Phương án:

```graphql
users(first: Int = 20, after: String): UserConnection!
```

với resolver luôn áp **max page size**, ngay cả khi client không gửi `first`. Nhưng pagination vẫn có thể bị gọi nhiều lần; cần rate/concurrency limits.

### 16.3. Không expose expensive actions như generic fields

Các field như `calculateGlobalStats`, `exportAllRecords`, `deepSearch` hoặc `generateLargeReport` cần resource-specific budgets/authorization. Không dựa vào depth limit để bảo vệ vì một field ở depth 1 vẫn có thể kích hoạt tác vụ nặng.

Có thể tách expensive operations thành mutation/job endpoint với queue, quota, audit, timeout và download authorization thay vì thực thi đồng bộ trong resolver.

### 16.4. Schema changes phải đi kèm budget review

Khi thêm một relationship field mới tạo đường đi ngược, ví dụ `Project → Owner → Projects`, client có thêm khả năng xây nested graph. Cần:

- Review khả năng recursion mới.
- Test depth/complexity threshold hiện tại.
- Cập nhật field weights và list bounds.
- Kiểm thử authorization trên đường mới.
- Đo độ trễ/DB calls bằng queries tiêu biểu.
- Xác nhận persisted-operation allowlists/versioning nếu có.

## 17. Chọn ngưỡng depth: dựa workload, không sao chép số

Ví dụ `maxDepth = 8` trong code là **giá trị để minh họa**, không phải “giới hạn chuẩn GraphQL” hoặc con số OWASP bắt buộc cho mọi API.

### 17.1. Đo workload hợp lệ

Một quy trình triển khai:

1. Ghi nhận các operation thực sự được client chính thức sử dụng, có quyền và không chứa PII trong telemetry.
2. Tính depth theo **cùng thuật toán** sẽ chạy production.
3. Phân tích phân phối depth theo operation kind, role, client/app version, use case.
4. Đo đồng thời số aliases/expanded fields, list arguments, complexity score, p95/p99 duration, DB calls.
5. Chọn threshold đủ cho workflows hợp lệ, từ chối truy vấn bất thường và có cơ chế review exception được kiểm soát.
6. Chạy thử ở chế độ **observe-only** trong môi trường an toàn nếu muốn phát hiện false positives, rồi mới bật enforcement.
7. Test edge cases/persisted queries/introspection/batch qua framework thật.
8. Theo dõi policy sau deploy và khi thêm schema fields.

### 17.2. Không ngoại lệ theo raw operationName

Tên operation trong GraphQL do client gửi:

```graphql
query AdminApprovedQuery {
  ...
}
```

Caller có thể tự đổi tên một query bất kỳ thành `AdminApprovedQuery`. Vì vậy không nên cho unlimited depth chỉ vì `operationName` khớp một string.

Ngoại lệ cần dựa trên **document hash/allowlisted operation được review**, identity/role đáng tin và policy version, không phải một label do client tự chọn. Cần kiểm tra variables/cost authorization riêng.

### 17.3. Có thể đặt nhiều lớp limit theo vai trò

Ví dụ chính sách minh họa:

| Caller | Depth | Complexity | Ghi chú |
|---|---:|---:|---|
| Public/anonymous | 5 | Ngân sách thấp | Chỉ dữ liệu công khai, rate limit chặt. |
| Authenticated user | 8 | Ngân sách theo quota | Tenant/field authz bắt buộc. |
| Internal report worker | 10 | Ngân sách riêng | Chỉ persisted operations được phê duyệt, job quotas. |
| Admin tooling | Theo allowlist | Theo operation đã duyệt | Không cho mọi raw query từ admin bypass. |

Các số trong bảng là **giả định minh họa**, không phải đề xuất copy nguyên. Một depth 5 có thể đủ cho API đơn giản, nhưng một schema connection-based có `edges → node` cần thêm tầng. Một depth 10 có thể vẫn quá cao nếu list fanout lớn.

### 17.4. Không đánh đổi an toàn bằng unlimited fallback

Nếu client hợp lệ bị reject vì query quá sâu, những hướng xử lý tốt hơn:

- Thay nested traversal bằng pagination và các truy vấn phẳng.
- Thêm field chuyên dụng tối ưu cho use case.
- Dùng server-owned aggregation/report endpoint.
- Đăng ký persisted operation đã kiểm thử với policy scoped.
- Điều chỉnh threshold dựa trên metrics và quyền thực tế.

Không tự tắt limit cho mọi request khi một client gặp lỗi; đây là **downgrade do vận hành**.

## 18. Phản hồi lỗi, logging và telemetry

### 18.1. Public error ổn định

GraphQL error response có thể bao gồm `errors` và `extensions.code`. Ví dụ minh họa:

```json
{
  "errors": [
    {
      "message": "Truy vấn vượt giới hạn độ sâu được hỗ trợ.",
      "extensions": {
        "code": "QUERY_DEPTH_LIMIT_EXCEEDED",
        "requestId": "req-demo-001"
      }
    }
  ]
}
```

GraphQL over HTTP có quy tắc khác nhau về **HTTP status** tùy media type, lỗi xảy ra ở parse/validation/execute và phiên bản/framework. Một số trường hợp bị từ chối trước execution dùng 4xx; các API GraphQL cũ có thể trả HTTP 200 với `errors`. Hãy tuân theo **hợp đồng GraphQL over HTTP/framework thực tế** và kiểm thử, thay vì khẳng định mọi depth violation phải có cùng HTTP status.

### 18.2. Không phản chiếu thông tin nội bộ

Không đưa vào public response:

- Full GraphQL document chứa variables/PII.
- Stack trace, schema internals không công khai, database SQL hoặc query plan.
- Tên field nội bộ/permissions nhạy cảm không thuộc public contract.
- Tenant ID hoặc dữ liệu object ngoài quyền.
- Chi tiết implementation/caching policy có thể hỗ trợ abuse.

Một `maxDepth` và `actualDepth` có thể được công bố cho client trong những API có contract rõ; nhưng cần xem threat model. Nếu không cần thông tin chi tiết, trả code và message ổn định.

### 18.3. Structured audit/metrics

Ví dụ sự kiện log giảm dữ liệu:

```json
{
  "event": "graphql_query_rejected",
  "requestId": "req-demo-001",
  "operationKind": "query",
  "reason": "QUERY_DEPTH_LIMIT_EXCEEDED",
  "measuredDepth": 11,
  "policyMaxDepth": 8,
  "expandedFieldCount": 72,
  "accepted": false
}
```

Chỉ ghi `measuredDepth`/`expandedFieldCount` nếu analyzer thật sự tính được. Không đặt giá trị giả trong production; không log nguyên query chứa dữ liệu nhạy cảm để “làm phong phú” metric.

Các metric hữu ích:

| Metric | Ý nghĩa |
|---|---|
| `graphql_request_total{result}` | Tỉ lệ thành công/từ chối. |
| `graphql_rejected_total{code}` | Lý do bị chặn: depth, size, cost, authz. |
| `graphql_depth_observed` | Phân phối depth của operation đã phân tích. |
| `graphql_complexity_estimate` | Phân phối cost estimate theo schema policy. |
| `graphql_expanded_fields` | Số field occurrences sau fragment expansion. |
| `graphql_operation_duration_ms` | Thời gian thực thi p95/p99. |
| `graphql_db_queries_per_operation` | Chỉ báo N+1/DB fanout. |
| `graphql_active_subscriptions` | Số subscription đang hoạt động. |

Không dùng raw query text, variables, user-supplied operationName hoặc arbitrary field strings làm **metric labels** không kiểm soát vì high cardinality và rủi ro PII. Dùng enum/error code/operation ID tin cậy đã được chuẩn hóa.

### 18.4. Cảnh báo có ý nghĩa

- Depth rejection tăng đột ngột: có thể là abuse hoặc client mới vừa deploy query không phù hợp.
- Complexity tăng nhưng depth ổn định: kiểm tra aliases, lists, heavy resolvers.
- p99 latency cao: kiểm tra N+1, backend hotspots và query shape.
- Validation errors nhiều: có thể do client không tương thích schema hoặc probing.
- Rule/plugin không chạy sau upgrade: **fail closed** hoặc health check báo lỗi, không silently allow requests.

## 19. Case study: GraphQL cho sơ đồ tổ chức

Giả sử một nền tảng quản lý nhân sự cung cấp các field:

```graphql
type Query {
  organization(id: ID!): Organization
  user(id: ID!): User
}

type Organization {
  id: ID!
  name: String!
  departments(first: Int = 20): [Department!]!
}

type Department {
  id: ID!
  name: String!
  members(first: Int = 20): [User!]!
}

type User {
  id: ID!
  name: String!
  manager: User
  directReports(first: Int = 20): [User!]!
  department: Department
}
```

User muốn hiển thị sơ đồ tổ chức; nhiều quan hệ dẫn từ `User` tới `User`, hoặc từ `User → Department → members → User`.

### 19.1. Truy vấn hợp lệ nhưng có thể quá sâu

```graphql
query OrganizationPeople {
  organization(id: "org-1") {
    departments(first: 20) {
      members(first: 20) {
        manager {
          department {
            members(first: 20) {
              manager {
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

Theo quy ước root = 1, đường đi dài nhất:

```text
organization (1)
  → departments (2)
    → members (3)
      → manager (4)
        → department (5)
          → members (6)
            → manager (7)
              → id (8)
```

Depth = 8. Nếu policy cho depth 8 thì operation **không bị chặn bởi depth**. Nhưng các list `departments`, `members` và `members` tiếp theo có thể nhân cost rất cao.

### 19.2. Chỉ tăng depth limit không giải quyết được vấn đề

Nếu client yêu cầu depth 9 để thêm `manager.name`, tăng limit từ 8 lên 9 có thể hợp lý cho use case nhưng phải đánh giá:

- `departments(first)` và `members(first)` tối đa bao nhiêu?
- GraphQL complexity score có nhân list cardinality không?
- DataLoader có giảm DB roundtrips?
- Dữ liệu user/manager có thuộc cùng tenant/quyền caller không?
- Số aliases/operations trong cùng request có bị giới hạn không?
- Quá trình render UI có cần tải tất cả quan hệ trong một operation không?

### 19.3. Thiết kế lại theo dữ liệu UI thực sự cần

Thay vì một query rất sâu, UI có thể gọi:

```graphql
query DepartmentOverview($orgId: ID!) {
  organization(id: $orgId) {
    id
    name
    departments(first: 20) {
      id
      name
    }
  }
}
```

Khi người dùng chọn một department, client gọi operation khác:

```graphql
query DepartmentMembers($id: ID!) {
  department(id: $id) {
    id
    name
    members(first: 20) {
      id
      name
      manager { id name }
    }
  }
}
```

Để dùng ví dụ thứ hai, schema thực tế cần có `Query.department(id: ID!)`; đây là **thay đổi thiết kế API có chủ đích**, không mặc định field ấy có sẵn trong schema ban đầu.

Lợi ích: UI tải dữ liệu theo tương tác, dễ áp pagination/caching, giảm một truy vấn lồng sâu gây fanout và giúp đo chi phí theo operation.

### 19.4. Kiểm soát quyền dữ liệu nhân sự

Ngay cả một operation depth 2 có `user { salary }` cũng có thể là vi phạm nếu user không có quyền xem lương. Depth chỉ giới hạn **cấu trúc request**, không thay tenant/role/field-level authorization. Ở case study này, quyền đọc `manager`/`directReports` và một số thông tin nhân sự phải được áp tại resolver hoặc data-access layer.


## 20. Ma trận kiểm thử query depth limit

Kiểm thử nên xác nhận đồng thời **cách đếm cấu trúc**, **thời điểm từ chối trước resolver** và tính nhất quán giữa các đường vận chuyển.

| Nhóm | Input/tình huống | Kỳ vọng |
|---|---|---|
| Root scalar | `query { health }` | Depth 1 theo quy ước root = 1. |
| Root object + scalar | `viewer { id }` | Depth 2. |
| Nested object | `viewer { team { owner { id } } }` | Depth 4. |
| Sibling fields | `viewer { id name }` | Depth 2, không cộng siblings. |
| Aliases | `a: user { id }`, `b: user { id }` | Depth 2; field occurrences tăng. |
| Named fragment | Fragment có nested selection | Đếm field đầy đủ qua spread. |
| Fragment reuse | Một fragment được dùng nhiều lần | Không chỉ cộng một lần cho mọi occurrence. |
| Inline fragment | `... on User` chứa selection | Không tính fragment như Field. |
| Nested fragment spreads | Fragment A spread B | Mở rộng selection đúng context depth. |
| Fragment cycle | A spread B, B spread A | GraphQL validation từ chối; không treo. |
| Missing fragment | Spread fragment không tồn tại | Standard validation từ chối. |
| Unknown field | Schema không có field | Standard validation từ chối. |
| Missing argument | Field thiếu required arg | Standard validation từ chối. |
| Invalid selection | Scalar field có subselection | Standard validation từ chối. |
| `@include` | Biến tắt nhánh sâu | Static depth vẫn tính worst-case. |
| `@skip` | Biến bỏ nhánh sâu | Static depth vẫn tính worst-case. |
| Type condition | Inline fragment có runtime type khác | Chính sách tĩnh có thể tính nhánh. |
| Boundary | Depth bằng `maxDepth` | Cho phép nếu các budget khác đạt. |
| Vượt giới hạn | Depth = `maxDepth+1` | Reject trước execute. |
| Alias fanout | Hàng trăm aliases nông | Alias/expanded-field/cost limit từ chối. |
| List quá lớn | `first: 100000` | Argument quota từ chối dù depth thấp. |
| Variables lớn | `first: $n` và n quá cao | Variable-dependent limit từ chối. |
| Nested lists | `teams → members` | Complexity tính fanout. |
| Multi-operation | Document có 2 named operations | Check đúng operationName được execute. |
| Missing operationName | Document có nhiều operations | Reject vì lựa chọn không xác định. |
| Persisted query | Đọc document theo hash | Cùng depth/cost policy và cache version. |
| HTTP batch | Nhiều operations trong request | Per-operation + aggregate budget. |
| Introspection | `__schema`/`ofType` nhiều tầng | Policy/tooling allowlist rõ, không bypass tràn lan. |
| Mutation | Query depth thấp nhưng action nặng | Authz/quota/transaction riêng. |
| Subscription | Đăng ký/event streaming | Depth + active-connection/event budget. |
| Federation | Gateway và subgraph | Edge check + downstream budgets. |
| Oversized source | Document nhiều bytes/tokens | Cap trước parse/validate tốn CPU. |
| Excessive spreads | Fragment reuse lớn | Expanded-field/time budget. |
| Analyzer failure | Hook/plugin throw hoặc bị bỏ qua | Fail closed, cảnh báo, không execute. |
| Cross-tenant ID | Depth 2 yêu cầu tài nguyên người khác | Field/object authorization từ chối. |
| SQL sink | GraphQL string được đưa vào DB | Parameterization độc lập với depth. |
| Errors/logs | Query chứa input nhạy cảm | Không lộ raw query/variables/stack trace. |

### 20.1. Unit test GraphQL.js: field depth

Ví dụ dùng hàm `measureOperationDepth` và `QueryBudgetError` đã định nghĩa ở mục 8.

```ts
import assert from "node:assert/strict";
import {
  buildSchema,
  getOperationAST,
  parse,
  validate,
} from "graphql";

const schema = buildSchema(`
  type Query {
    viewer: User
    user(id: ID!): User
  }
  type User {
    id: ID!
    name: String!
    team: Team
    manager: User
  }
  type Team {
    id: ID!
    name: String!
    owner: User
  }
`);

function checkedDepth(
  source: string,
  maxDepth = 8,
  maxExpandedFields = 300
) {
  const document = parse(source);
  const errors = validate(schema, document);
  assert.equal(errors.length, 0);

  const operation = getOperationAST(document);
  assert.ok(operation);

  return measureOperationDepth(document, operation, {
    maxDepth,
    maxExpandedFields,
  });
}

const shallow = checkedDepth(`
  query Shallow {
    viewer { id name }
  }
`);
assert.equal(shallow.maxDepth, 2);

const nested = checkedDepth(`
  query Nested {
    viewer {
      team {
        owner { id }
      }
    }
  }
`);
assert.equal(nested.maxDepth, 4);

const reused = checkedDepth(`
  query Reuse {
    first: user(id: "a") { ...UserName }
    second: user(id: "b") { ...UserName }
  }

  fragment UserName on User {
    id
    name
  }
`);
assert.equal(reused.maxDepth, 2);
assert.equal(reused.expandedFields, 6);

const inline = checkedDepth(`
  query Inline {
    viewer {
      ... on User {
        team { owner { id } }
      }
    }
  }
`);
assert.equal(inline.maxDepth, 4);

assert.throws(
  () => checkedDepth(`
    query TooDeep {
      viewer { manager { manager { id } } }
    }
  `, 3),
  (error: unknown) =>
    error instanceof QueryBudgetError &&
    error.code === "QUERY_TOO_DEEP"
);
```

`expandedFields = 6` vì hai root alias `user` mỗi cái có `id` và `name` qua spread: `2 + 2×2 = 6`. Đây là field occurrences sau fragment expansion, **không phải số DB calls**.

### 20.2. Fragment cycle và unknown field phải bị validation từ chối

```ts
const cyclic = parse(`
  query Cyclic {
    viewer { ...A }
  }
  fragment A on User {
    manager { ...B }
  }
  fragment B on User {
    manager { ...A }
  }
`);

assert.ok(validate(schema, cyclic).length > 0);

const unknown = parse(`
  query InvalidField {
    viewer { secretInternalField }
  }
`);

assert.ok(validate(schema, unknown).length > 0);
```

Không gọi depth walker để “chữa” một document sai GraphQL. Mọi lỗi syntax/schema/fragment cycle phải được chặn **trước execution**.

### 20.3. Static depth với directives

```ts
const conditional = checkedDepth(`
  query Conditional($include: Boolean!) {
    viewer {
      manager @include(if: $include) {
        team {
          owner { id }
        }
      }
    }
  }
`);

assert.equal(conditional.maxDepth, 5);
```

Bộ đo tĩnh vẫn tính nhánh `manager` ngay cả khi runtime variable là `false`. Nếu sản phẩm chọn logic khác, phải công bố rõ cách cache/version/test để một lần preflight không đo thiếu ở lần execute khác.

### 20.4. Kiểm tra đúng operationName

```ts
const multi = parse(`
  query Summary {
    viewer { id }
  }
  query Detailed {
    viewer {
      manager {
        manager { id }
      }
    }
  }
`);

assert.equal(validate(schema, multi).length, 0);

const summary = getOperationAST(multi, "Summary");
const detailed = getOperationAST(multi, "Detailed");

assert.ok(summary);
assert.ok(detailed);

const limits = { maxDepth: 8, maxExpandedFields: 300 };
assert.equal(
  measureOperationDepth(multi, summary, limits).maxDepth,
  2
);
assert.equal(
  measureOperationDepth(multi, detailed, limits).maxDepth,
  4
);
assert.equal(getOperationAST(multi), null);
```

Điểm quan trọng là **cùng operationName** được dùng cho preflight và execute. Không đo operation đầu tiên rồi chạy operation thứ hai.

### 20.5. Expanded-field budget phát hiện query nông mà rộng

```ts
const manyAliases = parse(`
  query Repeated {
    a: user(id: "a") { id }
    b: user(id: "b") { id }
    c: user(id: "c") { id }
  }
`);

assert.equal(validate(schema, manyAliases).length, 0);
const operation = getOperationAST(manyAliases);
assert.ok(operation);

assert.throws(
  () => measureOperationDepth(manyAliases, operation, {
    maxDepth: 3,
    maxExpandedFields: 5,
  }),
  (error: unknown) =>
    error instanceof QueryBudgetError &&
    error.code === "QUERY_TOO_MANY_FIELDS"
);
```

Query này depth 2, nhưng `expandedFields = 6` vượt budget 5. Đó là minh họa vì sao không nên chỉ có depth limit.

### 20.6. Test không có resolver call khi reject

Một integration test cần đặt counter vào resolver, gửi **query quá sâu qua endpoint thật**, rồi xác minh:

```ts
let resolverCalls = 0;

// Pseudocode test harness, không phải server chạy được ngay.
const resolvers = {
  Query: {
    viewer: () => {
      resolverCalls += 1;
      return demoUser;
    }
  }
};

// Gửi request vượt depth qua HTTP adapter/framework.
// Sau khi nhận QUERY_DEPTH_LIMIT_EXCEEDED:
assert.equal(resolverCalls, 0);
```

Đoạn này là **pseudocode** và không chạy độc lập. Test end-to-end nên kiểm tra cả DB queries, HTTP outbound calls, log/response và fail-closed behavior khi plugin bị lỗi. Một status 400 chưa chứng minh resolver chưa chạy.

### 20.7. Test mọi transport server hỗ trợ

- HTTP POST body gồm query, variables và operationName.
- HTTP GET nếu được bật.
- Persisted query/APQ lookup và registration.
- HTTP batch nếu server cho phép.
- WebSocket subscriptions nếu bật.
- Gateway/federation/subgraph routes.
- Internal jobs gọi GraphQL execution trực tiếp.

Mọi đường execute phải đi qua **cùng loại kiểm soát** phù hợp quyền và ngân sách tài nguyên. Không mặc định một cổng “internal” là trusted nếu vẫn có producer có thể kiểm soát document.


## 21. Bài tập tự đánh giá

### Bài A — Đếm độ sâu theo đúng quy ước

```graphql
query Account {
  viewer {
    id
    team {
      owner {
        manager {
          name
        }
      }
    }
  }
}
```

**Câu hỏi:** Theo quy ước root field = 1, depth tối đa là bao nhiêu?

**Đáp án:** Đường dài nhất `viewer → team → owner → manager → name` có **5 field**, nên depth = 5. `id` là sibling lá ở depth 2; không cộng depth của mọi branch.

### Bài B — Fragment có làm tăng depth không?

```graphql
query UserWithTeam {
  viewer {
    ...Details
  }
}

fragment Details on User {
  team {
    owner {
      id
    }
  }
}
```

**Câu hỏi:** Depth bằng mấy? Vì sao không thể chỉ đếm braces của operation?

**Đáp án:** `viewer → team → owner → id` có depth = **4**. Named fragment chỉ chứa selection được trải vào operation, không tạo tầng. Một checker chỉ xem operation và không mở `Details` sẽ đo thiếu.

### Bài C — Tại sao query nông vẫn gây quá tải?

```graphql
query TooMany {
  users(first: 100000) {
    id
  }
}
```

**Đáp án:** Depth chỉ 2, nhưng list argument có thể yêu cầu rất nhiều records. Cần pagination `first` max, complexity/cost budget, DB limits và authentication/rate quotas.

### Bài D — Alias fanout

```graphql
query AliasFanout {
  a: user(id: "u-1") { id }
  b: user(id: "u-2") { id }
  c: user(id: "u-3") { id }
}
```

**Câu hỏi:** Nếu `maxDepth = 2`, query này có thể được chấp nhận theo depth không? Còn rủi ro gì?

**Đáp án:** Có, depth = 2 theo quy ước. Nhưng aliases có thể kích hoạt nhiều resolver/DB reads. Cần alias/expanded-field/cost limit riêng.

### Bài E — Bỏ qua nhánh `@include`?

```graphql
query MaybeDeep($show: Boolean!) {
  viewer {
    manager @include(if: $show) {
      manager {
        manager { id }
      }
    }
  }
}
```

**Câu hỏi:** Với `$show=false`, static depth checker nên tính nhánh không?

**Đáp án:** Trong policy bài này, **có**. Static worst-case tính depth từ AST độc lập với biến, giúp cache/analyzer nhất quán. Một bộ đo variable-aware khác cũng có thể được thiết kế, nhưng phải tính đúng từng lần execute và tránh cache mismatch.

### Bài F — GraphQL variable có chống SQL injection không?

Resolver nhận `$name` kiểu `String!` rồi ghép `args.name` vào chuỗi SQL.

**Đáp án:** Không. GraphQL variable parsing/typing không thay **SQL prepared statements** trong resolver. Dùng bind parameters, validate field constraints và áp tenant scope.

### Bài G — Hai operations, chỉ đo một

Một request chứa `Summary` depth 2 và `Detailed` depth 9. Framework execute `Detailed` nhưng custom middleware đo `Summary`.

**Đáp án:** Đây là check–execute mismatch. Phải chọn đúng operation bằng `operationName` và sử dụng cùng document/schema/op trong preflight và execute; reject nếu operation bị chọn vượt ngưỡng.

### Bài H — Persisted query có tự an toàn không?

Server cache document theo hash nhưng cho client gửi `first` bất kỳ.

**Đáp án:** Không. Persisted document có thể đã được review về cấu trúc, nhưng variables vẫn có thể làm list/cost tăng. APQ thường không phải allowlist bảo mật; cần phân biệt mode và tiếp tục authz/list quotas.

### Bài I — Mutation có depth nhỏ

Một mutation xóa tài nguyên có response field `success`, depth 2.

**Đáp án:** Depth không quyết định user có quyền xóa. Cần object-level authorization, tenant scope, concurrency/transaction và idempotency phù hợp.

### Bài J — Tác động của `maxDepth = 8` trong production

Một đội ngũ đề xuất đặt max depth 8 cho mọi GraphQL API mà chưa đo workload.

**Đáp án:** Không có ngưỡng phổ quát. Phải xác định quy ước đếm, phân phối depth truy vấn hợp lệ, schema connection patterns, list/alias complexity, introspection/tooling, operation types và budgets theo quyền; sau đó chọn threshold và kiểm thử.

### Bài K — GraphQL fragment cycle

Một AST helper tính depth được gọi trước standard validation trên document có fragment A spread B và B spread A.

**Đáp án:** Có nguy cơ đệ quy vô hạn hoặc tính sai. Chạy **GraphQL standard validation** trước, đồng thời giữ defensive fragment cycle guard trong helper; gặp cycle thì reject, không trả depth giả.

### Bài L — Federation

Gateway áp max depth nhưng subgraph của đội khác expose một field `recommendations` chạy truy vấn DB nặng.

**Đáp án:** Public depth limit không phản ánh hoàn toàn backend cost. Cần gateway complexity budget, subgraph resolver quotas, backend timeout, role/field authorization, monitoring theo field và schema-change review.

## 22. Checklist code review: Query depth limit

### Xác định ngữ cảnh và cách đếm

- [ ] Đã ghi rõ **root Field = depth 1** hay quy ước tương đương; định nghĩa leaf/field/fragment/alias.
- [ ] Đã xác định schema có quan hệ đệ quy, cyclic object relationships hoặc nested lists nào.
- [ ] Đã liệt kê mọi điểm thực thi GraphQL: HTTP GET/POST, batch, persisted, WebSocket, gateway, worker.
- [ ] Chọn max depth dựa trên workload hợp lệ, không copy một số chung từ ví dụ.
- [ ] Đã test named fragments, inline fragments và fragment reuse trong depth analyzer.
- [ ] Đã xử lý fragment cycles/missing spreads qua standard validation và defensive guard.
- [ ] Đo đúng **operationName được execute**; không lấy operation đầu tiên một cách mù quáng.
- [ ] Depth limit được kiểm tra **trước khi execute bất kỳ resolver nào** trong operation cần bảo vệ.
- [ ] Các directives/type conditions được đo theo policy tĩnh/động rõ ràng và có regression tests.

### Giới hạn tài nguyên bổ sung

- [ ] Query source/body bytes, variables bytes, parser tokens/AST nodes, fragment count và runtime memory/CPU có quotas.
- [ ] Số aliases, root fields và expanded field occurrences có giới hạn độc lập khi cần.
- [ ] Query complexity model có field weights, list fanout, arguments/variables và threshold phù hợp.
- [ ] List args như `first`/`limit` được validate thành miền giá trị và áp thật ở database.
- [ ] Các input list, filter AST, sorting và search arguments có giới hạn chiều dài/complexity.
- [ ] DataLoader/batching/caching được dùng đúng nhưng không thay rate, page hoặc cost budgets.
- [ ] Database statement timeout/connection pool, external API timeouts, response size quotas và concurrency controls hoạt động.
- [ ] HTTP batch có limit cho từng operation và tổng batch hoặc được tắt nếu không cần.
- [ ] Subscription có limits cho selection depth, số subscription, event rate/backpressure/lifetime.
- [ ] Expensive fields hoặc report operations có quyền và job quotas riêng.

### Bảo vệ các trust boundaries khác

- [ ] Authentication/tenant identity được dựng từ nguồn đã xác minh, không lấy từ raw variables.
- [ ] Resolvers kiểm tra object-level và field-level authorization, kể cả field được truy cập qua alias.
- [ ] Mutation actions có action-level permission, transaction và idempotency khi cần.
- [ ] GraphQL variables **không được coi là SQL parameterization**; các DB/LDAP/XPath/shell/template sinks được bảo vệ theo ngữ cảnh.
- [ ] Introspection/tooling không được dùng làm bypass unlimited depth theo substring hoặc raw operationName.
- [ ] Persisted query cache có schema/policy/analyzer version, không cho hash bị dùng để bypass validation.
- [ ] APQ registration và arbitrary source documents vẫn qua cùng limit khi được phép.
- [ ] Gateway/subgraph/backend đều có resource quota và authz phù hợp, không giả định gateway đủ bảo vệ mọi thứ.
- [ ] Chính sách đặc biệt theo role/allowlisted operation dựa trên identity và document được duyệt, không dựa vào tên operation do user tự chọn.

### Lỗi, kiểm thử và bảo trì

- [ ] Lỗi depth/cost trả code ổn định; không phản chiếu raw variables, SQL, stack trace hoặc schema details không công khai.
- [ ] Metric dùng mã đã chuẩn hóa, không lấy raw query/operationName làm high-cardinality labels.
- [ ] Có unit test cho depth boundary, siblings, aliases, named/inline fragments, reuse, cycles và directives.
- [ ] Có integration test chứng minh **resolverCalls = 0** khi operation bị từ chối ở preflight.
- [ ] Có test variable/list bounds, nested list fanout và query cost dù depth thấp.
- [ ] Có test request batching, persisted/HTTP/WebSocket paths thực tế nếu sản phẩm hỗ trợ.
- [ ] Có regression test khi thêm schema relationship, plugin/subgraph hoặc nâng GraphQL library.
- [ ] Khi depth analyzer/plugin lỗi hoặc không đăng ký được, **fail closed** và cảnh báo vận hành.
- [ ] Theo dõi p95/p99, DB calls, depth/cost rejection rate và false-positive reports.
- [ ] Không đánh dấu Step 4 viết xong là đã chạy kiểm thử hay QA học thuật; các vòng kiểm tra chuyên môn phải được thực hiện sau theo quy trình.

## 23. Tóm tắt: ba bất biến cần giữ

1. **Độ sâu phải được tính trên GraphQL AST đúng nghĩa.** Đếm số `Field` trên đường dài nhất, qua named/inline fragments; aliases không tạo tầng; standard GraphQL validation loại cycles trước khi đo. Threshold và cách đếm phải được ghi rõ.

2. **Không cho operation vượt ngân sách được thực thi resolver.** Đặt depth/cost checks sau parse/validation nhưng trước execute; xử lý đúng operationName, persisted documents, batches và các transports khác. Khi policy/hook hỏng, fail closed thay vì hạ bảo vệ.

3. **Depth chỉ là một trục của ngân sách an toàn.** Danh sách lớn, aliases, field cost, N+1, mutation side effects, backend load và quyền dữ liệu không được giải quyết bằng một con số depth. Cần list/complexity/rate/time/DB budgets cùng object/field authorization và parameterization ở mọi downstream sink.

## Ghi nhớ

**Query depth limit là cơ chế giới hạn cấu trúc truy vấn GraphQL, giúp từ chối những đường field lồng quá sâu trước khi server thực thi.** Nó có ý nghĩa đặc biệt với schema có quan hệ đệ quy như `User.manager`, `Category.children` hoặc nested organization/member relationships. Một document đúng cú pháp và hợp lệ theo schema vẫn có thể làm resolver/DB quá tải.

Một implementation đáng tin phải đo đúng operation được execute, mở named fragments và inline fragments, xử lý alias theo field và không tự đo bằng regex/ngoặc nhọn. Nhưng **depth thấp không đồng nghĩa chi phí thấp**: một list `first: 100000` hoặc hàng trăm alias vẫn có thể gây tốn kém. Bởi vậy cần kết hợp query complexity, list quotas, rate/concurrency/timeouts, authorization và monitoring.

Trong phạm vi **Injection Prevention**, hãy giữ nguyên tắc: **client được chọn dữ liệu trong khuôn khổ schema nhưng không được vô hạn hóa lượng công việc hoặc điều khiển các sink thực thi trái quyền**. Depth limit không tự làm SQL/NoSQL/LDAP/XPath/shell/template an toàn; các resolver vẫn phải dùng API/encoding/parameterization và kiểm tra quyền theo ngữ cảnh.

**Bất biến cuối cùng:** một operation GraphQL vượt chính sách cấu trúc/tài nguyên **không được đi đến resolver**, và một operation được chấp nhận về depth vẫn phải tuân thủ mọi giới hạn chi phí, quyền dữ liệu và phòng vệ injection ở từng bước xử lý.












