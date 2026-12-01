# Directive validation trong GraphQL: Ràng buộc cú pháp, vị trí và hành vi bảo mật

## 1. Directive validation là gì?

Trong **GraphQL**, *directive* là một cấu trúc bắt đầu bằng ký tự `@`, được gắn vào vị trí cụ thể của tài liệu GraphQL để cung cấp **thông tin bổ sung hoặc điều chỉnh hành vi** theo đặc tả và cách triển khai. Ví dụ, `@include(if: ...)` và `@skip(if: ...)` quyết định một field hoặc fragment có được thực thi trong kết quả hay không. Ngoài ra, các hệ thống có thể định nghĩa directives riêng như `@requiresRole`, `@cacheControl` hoặc `@cost`.

**Directive validation** là bước kiểm tra những directive được sử dụng trong một GraphQL document có **được khai báo, được đặt đúng vị trí, có arguments hợp lệ, tuân thủ quy tắc lặp lại và phù hợp với type system** hay không. Đối với executable documents, quá trình này là một phần của **GraphQL document validation** dựa trên schema, trước khi thực thi các resolvers.

Nhưng có một ranh giới rất quan trọng:

> **Directive hợp lệ theo GraphQL schema không đồng nghĩa hành vi của directive an toàn, người gửi có quyền sử dụng dữ liệu hay directive đã được server thực thi đúng chính sách.**

Bài thuộc chương **GraphQL** trong module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module tìm hiểu injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi: SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng phòng vệ bằng tham số hóa, output encoding, kiểm thử và kiểm soát đúng ngữ cảnh. Với GraphQL, cần phân biệt **cú pháp directive trong tài liệu**, **GraphQL validator**, **bộ thực thi/resolvers** và những **interpreter downstream** như SQL hay template engine.

### 1.1. Mục tiêu sau bài học

Bạn có thể:

1. Phân biệt **directive definitions**, **directive usages**, và executable document với Schema Definition Language (SDL).
2. Kiểm tra **tên directive, vị trí, argument name/type/value, required arguments, duplicate arguments, repeatability và variables**.
3. Hiểu `@skip`/`@include` và lý do chúng **không thay authentication, authorization hoặc query cost limits**.
4. Thiết kế custom directives an toàn, không biến chuỗi từ client thành **class name, SQL, URL, shell hoặc quyền truy cập**.
5. Phân biệt **static validation**, **runtime variable coercion** và **business-level enforcement**.
6. Triển khai ví dụ bằng **GraphQL.js**, sử dụng schema do server kiểm soát và authorization trong resolver.
7. Đánh giá fragments, aliases, batching, persisted queries, gateway/federation và incremental delivery.
8. Xây test matrix, logging và checklist review cho directive validation tại API boundary.

## 2. Directive là metadata có ngữ cảnh, không phải câu lệnh tự do

Một executable GraphQL document có thể dùng directive để điều kiện hóa selection:

~~~graphql
query OrderDetails($showTotal: Boolean!) {
  order(id: "ORD-42") {
    id
    total @include(if: $showTotal)
  }
}
~~~

Ở đây:

- `query` khai báo operation.
- `$showTotal: Boolean!` khai báo biến kiểu Boolean không null.
- `total` là một field của kiểu `Order` trong schema ví dụ.
- `@include(if: $showTotal)` là **directive sử dụng tại một field selection**.
- Khi biến có giá trị `true`, field có thể được include nếu không bị điều kiện `@skip` khác loại trừ.
- Nếu biến `false`, field không được include theo nghĩa của directive chuẩn.

Directive không phải cú pháp JavaScript và không tạo quyền truy cập mới. Nó chỉ có ý nghĩa theo **GraphQL specification, schema và implementation**.

### 2.1. Directive definition khác directive usage

Một schema có thể khai báo custom directive:

~~~graphql
enum Role {
  VIEWER
  ADMIN
}

directive @requiresRole(role: Role!) on FIELD_DEFINITION

type Query {
  publicInfo: String!
  auditLog: [String!]! @requiresRole(role: ADMIN)
}
~~~

Phần `directive @requiresRole(...) on FIELD_DEFINITION` là **definition trong SDL**. Phần `@requiresRole(role: ADMIN)` trên `auditLog` là **usage trên định nghĩa field của schema**.

Điều này khác với client cố gắn directive vào query:

~~~graphql
query {
  auditLog @requiresRole(role: ADMIN)
}
~~~

Nếu `@requiresRole` chỉ khai báo tại `FIELD_DEFINITION`, cách sử dụng trên executable field (`FIELD`) **không hợp lệ về vị trí**. Hơn nữa, kể cả khi schema cho phép một directive trong executable document, **client không được tự cấp quyền bằng cách đính kèm `@requiresRole`**.

### 2.2. GraphQL SDL không đồng nghĩa executable query

Một số directive locations dành cho **Schema Definition Language** như `OBJECT`, `FIELD_DEFINITION`, `INPUT_FIELD_DEFINITION` hoặc `ENUM_VALUE`. Các locations khác dành cho **executable document** như `QUERY`, `FIELD`, `FRAGMENT_SPREAD` hoặc `INLINE_FRAGMENT`.

Không nên dùng một rule kiểm directive tùy tiện kiểu “nếu tên tồn tại thì được dùng mọi nơi”. Schema validation phải hiểu **loại tài liệu và AST node location**.

## 3. Bốn ranh giới khác nhau trong một GraphQL request

~~~mermaid
flowchart TD
    A["Client input: GraphQL source + variables"] --> B["HTTP body size / authentication / rate policy"]
    B --> C["GraphQL parse: xây AST"]
    C --> D["Document validation against trusted schema"]
    D --> E{"Valid directive names, locations, args, types, variables?"}
    E -->|"Không"| R["Reject / report GraphQL validation error"]
    E -->|"Có"| F["Variables coercion + execution policy"]
    F --> G["Resolver-level authorization + domain validation"]
    G --> H["Data access qua parameterized/safe APIs"]
    H --> I["GraphQL response / output security policy"]
~~~

**Từng bước giải quyết một bài toán khác nhau:**

| Lớp | Câu hỏi | Không thay thế |
| --- | --- | --- |
| HTTP/parser boundary | Dữ liệu có vượt kích thước, độ sâu hoặc cú pháp GraphQL hợp lệ không? | Không kiểm được quyền tenant. |
| GraphQL document validation | Field/directive/argument/fragment/variable có tuân schema không? | Không kiểm được record ownership. |
| Variable coercion | Giá trị runtime có đúng input type, required/non-null và input object contract không? | Không kiểm được quyền dùng giá trị. |
| Execution policy | Operation được cho phép về chi phí, features, persisted query và thời gian không? | Không thay resolver authorization. |
| Resolver/business authorization | Actor được phép làm gì với resource cụ thể? | Không thay downstream SQL/HTML safety. |
| Downstream interpreter | Value có bị hiểu thành cú pháp SQL, shell, template, URL ... không? | Không tự chứng minh query GraphQL là authorized. |

**Một truy vấn đi qua GraphQL validator vẫn có thể tạo lỗi bảo mật trong resolver** nếu value được đưa vào raw SQL string, shell command hoặc được dùng để chọn tenant/role không kiểm soát.

## 4. Những directive có sẵn và tính mở rộng

GraphQL định nghĩa các directives như:

- `@skip(if: Boolean!)` và `@include(if: Boolean!)`: điều kiện thực thi field hoặc fragment selection.
- `@deprecated(reason: String)`: thông tin deprecation trong schema cho một số definition locations.
- `@specifiedBy(url: String!)`: metadata cho một scalar definition.
- Một số phiên bản và hệ sinh thái GraphQL còn có những directive chuyên biệt liên quan đến schema, federation hoặc incremental delivery. **Không giả định mọi engine có cùng bộ directives hoặc cùng cơ chế runtime.**

### 4.1. Ví dụ @skip và @include

~~~graphql
query CustomerView($showEmail: Boolean!, $skipPhone: Boolean!) {
  customer(id: "C-42") {
    id
    email @include(if: $showEmail)
    phone @skip(if: $skipPhone)
  }
}
~~~

Với `showEmail = false`, `email` không được include. Với `skipPhone = true`, `phone` không được include. Tuy nhiên **việc có xuất field hay không không thay đổi việc client có quyền đọc field nếu nó được yêu cầu**; resolver hoặc một cơ chế authorization đã được kiểm chứng vẫn phải thực thi chính sách.

### 4.2. Hai directive đồng thời

~~~graphql
query Conditional($a: Boolean!, $b: Boolean!) {
  customer(id: "C-42") {
    email @skip(if: $a) @include(if: $b)
  }
}
~~~

Field chỉ được include khi **không bị skip** và **được include**; thứ tự xuất hiện `@skip` và `@include` không nên được dùng để thay đổi semantics chuẩn.

| `a` (skip) | `b` (include) | Field được include? |
| --- | --- | --- |
| false | true | Có, nếu việc đọc field được phép. |
| true | true | Không. |
| false | false | Không. |
| true | false | Không. |

### 4.3. Directive mặc định không phải bộ kiểm tra quyền

Nếu client có thể truyền `$showEmail: Boolean!` là `true`, biến đó chỉ thể hiện **ý định yêu cầu field**. Backend phải có **authorization** đối với `Customer.email` theo actor, relationship và trường hợp dùng.

## 5. Kiểm tra tên directive (Known directives)

Một executable document phải chỉ sử dụng directives có definition trong **schema mà validator dùng**, kể cả các directives chuẩn mà schema hỗ trợ.

~~~graphql
query {
  publicInfo @unknownSecurityDirective
}
~~~

Nếu schema không có directive `@unknownSecurityDirective`, đây là lỗi validation. **Không cho parser mặc định “bỏ qua mọi @unknown...” rồi thực thi query** nếu policy đòi hỏi validation chuẩn.

### 5.1. Tên là định danh, không tự suy nghĩa

Các tên `@authorize`, `@auth` và `@requiresRole` không tự là cơ chế authentication. Việc chỉ đặt tên an ninh cho directive **không tạo một security check**. Nếu backend chưa triển khai semantic handler hoặc resolver authorization, SDL annotation có thể chỉ là metadata.

### 5.2. GraphQL names phân biệt chữ hoa/thường

`@include` và `@Include` là hai identifier khác nhau. Không tự lowercase tên directive nếu không có hợp đồng riêng được kiểm chứng, vì việc đó có thể khiến validator và executor hiểu khác nhau.

### 5.3. Đừng áp blacklist tên duy nhất

Chặn những tên trông “nguy hiểm” không thay được schema validation. Một custom directive có tên rất bình thường như `@format` vẫn có thể nguy hiểm nếu handler dùng arguments để chọn template source, class, URL fetch hoặc SQL fragment.

**Đúng hơn:** schema định nghĩa tập directive, locations và arguments; application bổ sung **feature-policy allowlist** ở entry point nếu cần.

## 6. Kiểm tra vị trí (Directive locations)

Directive definitions quy định **ở đâu được dùng**.

Ví dụ:

~~~graphql
directive @trace(level: Int = 1) on QUERY | FIELD

directive @requiresRole(role: Role!) on FIELD_DEFINITION
~~~

`@trace` có thể dùng ở **operation loại query** hoặc **field trong executable document**, nhưng không tự được dùng trên `OBJECT` trong SDL. `@requiresRole` có thể annotate một **field definition trong schema**, không phải field selection trong request.

### 6.1. Ví dụ hợp lệ về vị trí

~~~graphql
query FetchPublic @trace(level: 1) {
  publicInfo @trace(level: 2)
}
~~~

Giả định schema định nghĩa `@trace` như trên và đồng thời có field `publicInfo`.

### 6.2. Ví dụ sai vị trí

~~~graphql
fragment PublicPart on Query @trace(level: 1) {
  publicInfo
}
~~~

Nếu `@trace` chỉ khai báo cho `QUERY | FIELD`, không được gắn vào **FRAGMENT_DEFINITION**. Validator phải từ chối; không “ép” location thành `FIELD` cho tiện.

### 6.3. Location của @skip và @include

Các directive chuẩn `@skip` và `@include` được dùng ở những vị trí như:

- `FIELD`
- `FRAGMENT_SPREAD`
- `INLINE_FRAGMENT`

**Không tự cho phép** `@skip` trên `QUERY` operation, `OBJECT` SDL definition hoặc `VARIABLE_DEFINITION` trừ khi một đặc tả/extension riêng thực sự có rule như vậy. Đừng dùng một “directive handler toàn cục” bỏ qua allowed locations.

## 7. Uniqueness và repeatable directives

GraphQL áp quy tắc về việc **một directive có thể xuất hiện nhiều lần ở cùng vị trí hay không**.

### 7.1. Directive thông thường không repeatable

~~~graphql
query DuplicateFlag($flag: Boolean!) {
  publicInfo @include(if: $flag) @include(if: $flag)
}
~~~

`@include` không được định nghĩa repeatable, vì vậy cách sử dụng lặp tại cùng một field là **không hợp lệ** theo quy tắc validation. Tương tự, client không được lặp một non-repeatable custom directive rồi kỳ vọng server lấy cái đầu/cái cuối.

### 7.2. Repeatable là một thuộc tính phải khai báo

~~~graphql
directive @tag(value: String!) repeatable on FIELD_DEFINITION

type Article {
  title: String!
    @tag(value: "public")
    @tag(value: "indexed")
}
~~~

Hai `@tag` được phép lặp tại cùng definition location vì directive đã được khai báo **repeatable**. Tuy nhiên, nếu handler xử lý các tags như một tập nhãn, ứng dụng phải quy định:

- Có cho duplicate values không?
- Thứ tự các tags có mang ý nghĩa không?
- Có giới hạn số lần lặp không?
- Mỗi value có cần allowlist không?
- Annotation có ảnh hưởng policy hoặc cache behavior không?

**GraphQL-valid repeatability không tự đảm bảo các quy tắc nghiệp vụ đó.**

### 7.3. Không dùng last-wins/first-wins im lặng

Một proxy hoặc custom runtime tự lấy instance directive đầu/cuối khi lặp một non-repeatable directive có thể tạo sai khác với validator chuẩn. Nếu không repeatable, **reject**, không tự hợp nhất.

## 8. Kiểm tra tên, số lượng và tính duy nhất của arguments

Directive có thể có input arguments được định nghĩa cùng tên và kiểu:

~~~graphql
directive @trace(level: Int = 1, label: String) on FIELD
~~~

Các cách sử dụng cần kiểm tra:

~~~graphql
query Valid {
  publicInfo @trace(level: 2, label: "summary")
}
~~~

~~~graphql
query UnknownArgument {
  publicInfo @trace(debug: true)
}
~~~

~~~graphql
query DuplicateArgument {
  publicInfo @trace(level: 1, level: 2)
}
~~~

Ví dụ thứ hai dùng argument không được khai báo; ví dụ thứ ba lặp tên `level` tại một invocation. **Cả hai phải bị từ chối theo document validation** thay vì tự chọn một value.

### 8.1. Arguments có default values

Với `level: Int = 1`, việc không cung cấp `level` có thể dùng default. Với một argument không null **không có default**, yêu cầu bắt buộc phải được thực thi. Đừng kết luận tất cả `Int!` luôn phải xuất hiện tường minh nếu definition có default phù hợp.

### 8.2. Validation phụ thuộc kiểu GraphQL

- `Int` không tự nhận mọi string số.
- `Boolean` không được truyền string `"true"` rồi âm thầm ép kiểu nếu không có custom input coercion phù hợp.
- `ID` có coercion rules riêng, **không đồng nghĩa user có quyền truy cập ID đó**.
- Enum values phải là các giá trị thuộc schema enum, không phải arbitrary class names.
- Lists/input objects phải được kiểm theo GraphQL input type/coercion rules.

**Không áp quy tắc nhập kiểu của JavaScript hay SQL lên GraphQL một cách tùy tiện.**

## 9. Required arguments và @include(if: Boolean!)

Directive chuẩn `@include` yêu cầu `if` kiểu `Boolean!`; `@skip` cũng vậy.

~~~graphql
query MissingRequired {
  publicInfo @include
}
~~~

Đây là lỗi vì thiếu `if` bắt buộc.

~~~graphql
query WrongValue {
  publicInfo @include(if: "true")
}
~~~

Đây cũng không phải Boolean literal hợp lệ.

~~~graphql
query CorrectLiteral {
  publicInfo @include(if: true)
}
~~~

Ví dụ cuối hợp lệ về directive argument nếu schema có `publicInfo` và không có vi phạm khác.

### 9.1. Một directive có schema đúng vẫn cần runtime check

Nếu `if` đến từ variable, static validation kiểm **variable definition và nơi dùng**; giá trị cụ thể đến khi runtime **variable coercion**. Không thể coi việc document đã validate một lần là bằng chứng giá trị biến của mọi request đều hợp lệ.

## 10. Variables in directive arguments

GraphQL variables giúp truyền **giá trị dữ liệu** mà không phải ghép lại raw GraphQL source mỗi request.

~~~graphql
query Detail($showTotal: Boolean!) {
  order(id: "ORD-42") {
    id
    total @include(if: $showTotal)
  }
}
~~~

Và request variables:

~~~json
{"showTotal": true}
~~~

### 10.1. Static validation và runtime coercion khác nhau

**Static validation** kiểm `$showTotal` được khai báo, có type phù hợp vị trí `if: Boolean!` và tuân các quy tắc variable usages.

**Runtime variable coercion** kiểm giá trị `true` thực sự là Boolean hợp lệ, hoặc từ chối khi missing/null/kiểu không phù hợp. Chỉ có schema được validate **không đủ**; mỗi request vẫn cần giá trị variables được coerced/validated trước execution.

### 10.2. Nullability và mặc định

~~~graphql
query MaybeFlag($showTotal: Boolean) {
  order(id: "ORD-42") {
    total @include(if: $showTotal)
  }
}
~~~

Trong hợp đồng bình thường, `Boolean` có thể null **không phù hợp với vị trí đòi `Boolean!`**, trừ trường hợp các điều kiện default/non-null trong variable usage rules của đặc tả cho phép. Cách rõ ràng là khai báo `$showTotal: Boolean!` hoặc sử dụng variable default phù hợp theo schema và use case.

### 10.3. Variables không thay directive names hoặc locations

Variables có thể truyền **input values**, chứ không được dùng như token để tự tạo identifier directive.

~~~graphql
# Không phải cú pháp GraphQL để chọn tên directive bằng variable:
# field @$directiveName
~~~

Nếu ứng dụng cần bật/tắt feature, hãy định nghĩa một **argument/value allowlist** của directive đã biết hoặc tạo một operation khác đã được server phê duyệt. Không nối chuỗi tên directive lấy từ user để sinh query text.

## 11. Fragments và directives: validate toàn bộ tài liệu

GraphQL cho phép **fragment spreads** và **inline fragments**. Directive có thể xuất hiện tại những vị trí này nếu definition cho phép.

~~~graphql
query CustomerCard($withContact: Boolean!) {
  customer(id: "C-42") {
    id
    ...ContactFields @include(if: $withContact)
  }
}

fragment ContactFields on Customer {
  email
  phone
}
~~~

Ở đây, `@include` áp dụng cho **fragment spread**, không trực tiếp cho từng field trong fragment definition. Validator phải kiểm cả tên fragment, type condition, directive arguments và variable usages theo những rules tương ứng.

### 11.1. Không chỉ kiểm field nodes rồi bỏ qua fragments

Một custom cost checker hoặc directive allowlist tự viết mà chỉ duyệt `Field` có thể bỏ sót:

- Directive trên `FragmentSpread`.
- Directive trên `InlineFragment`.
- Directive từ các fragments được tái sử dụng.
- Những field được chọn thông qua aliases và nested fragments.

**GraphQL document validation chuẩn** vẫn cần được chạy; những custom security policies nên duyệt AST đầy đủ và giải quyết fragment references đúng cách.

### 11.2. Fragment cycles

GraphQL document validation có quy tắc ngăn fragment spreads tạo **cycles không hợp lệ**. Nếu viết riêng AST walker để tính chi phí hoặc thu thập directives, vẫn cần **visited-set/budget** để không tự tạo vòng đệ quy trong logic của ứng dụng. Việc compiler chính validate fragments không tự sửa mọi custom analyzer.

### 11.3. Điều kiện bỏ qua fragment không là quyền truy cập

Một actor không có quyền đọc `email` không được phép đọc field đó **khi biến `withContact` thành true**. Authorization check phải nằm ở resolver/policy cho field/resource, không phụ thuộc việc client “hứa” sẽ skip field.

## 12. GraphQL syntax injection khi ghép dynamic query strings

**GraphQL variables** giữ giá trị dữ liệu tách khỏi cấu trúc query document. Nếu ứng dụng tự ghép GraphQL source từ input, input có thể được diễn giải thành **field, argument, directive hoặc selection** ngoài ý định.

### 12.1. Anti-pattern: nội suy input thành cú pháp GraphQL

~~~javascript
// KHÔNG NÊN: userInput được nối vào GraphQL source.
const queryText =
  'query { article(search: "' + userInput +
  '") { id title } }';
~~~

Nếu `userInput` chứa các ký tự có nghĩa trong GraphQL source, developer đang phụ thuộc vào escaping thủ công và có thể làm đổi document được parser đọc. **Lỗi nằm ở việc dữ liệu được đưa vào cú pháp**, không cần payload khai thác để thấy sự sai ranh giới.

### 12.2. Dùng document cố định và variables

~~~javascript
const queryText = `
  query FindArticle($search: String!) {
    article(search: $search) {
      id
      title
    }
  }
`;

const variables = { search: userInput };
~~~

Client không thể thay tên directive, chèn field hoặc điều chỉnh query structure chỉ bằng value của `$search`. GraphQL transport và runtime nhận **document** và **variables** ở những kênh logic riêng.

### 12.3. GraphQL variables không phải SQL parameters

Khi resolver nhận `$search`, giá trị vẫn do user kiểm soát. Nếu resolver viết:

~~~javascript
// KHÔNG NÊN: GraphQL value hợp lệ bị nối vào SQL source.
const sql = "SELECT id FROM articles WHERE title = '" +
            args.search + "'";
~~~

đó là **SQL injection tại interpreter downstream**. Dùng prepared statements/query builder với parameter binding. GraphQL document validation **không tự encode hoặc parameterize dữ liệu cho SQL**.

### 12.4. Không build directive name/location từ biến

Nếu client cần bật/tắt field, dùng `@include(if: $show)` hoặc chọn **persisted operation** được server phê duyệt. Đừng tạo source string từ `directiveName` gửi qua request rồi yêu cầu GraphQL validator tự xử lý mọi semantic risk của directive mới.

## 13. Schema-level directives và executable directives có mức tin cậy khác nhau

Một schema do tổ chức deploy có thể annotate:

~~~graphql
directive @requiresRole(role: Role!) on FIELD_DEFINITION
directive @cacheScope(scope: CacheScope!) on FIELD_DEFINITION

enum Role {
  VIEWER
  ADMIN
}

enum CacheScope {
  PUBLIC
  PRIVATE
}

type Query {
  publicInfo: String! @cacheScope(scope: PUBLIC)
  myProfile: String! @cacheScope(scope: PRIVATE)
  auditLog: [String!]! @requiresRole(role: ADMIN)
}
~~~

Annotations này đến từ **SDL do developer/hệ thống cấu hình kiểm soát**, khác với client-provided executable directives.

### 13.1. Định nghĩa không đồng nghĩa handler được chạy

Một số GraphQL servers **lưu directives trong schema AST/metadata** nhưng **không tự thực thi authentication, authorization hoặc caching** chỉ vì có tên `@requiresRole` hay `@cacheScope`. Việc thực thi custom directive cần schema transformer, middleware, instrumentation, directive wiring hoặc resolver code tùy framework.

Nếu thiếu phần đó, annotation có thể **chỉ là nhãn**, và một query hợp lệ vẫn truy cập dữ liệu trái phép nếu resolver không kiểm quyền.

### 13.2. Không cho client quyền sửa trusted SDL

Nếu ứng dụng cho upload GraphQL SDL để tạo schema động, nội dung đó có thể chứa:

- Custom directive definitions mới;
- Annotations ảnh hưởng resolver/policy;
- Mở rộng `Query`/`Mutation` hoặc input fields;
- Type metadata được dùng làm keys/paths/execution hooks.

Lúc này **SDL là dữ liệu chưa tin cậy ở một trust boundary khác**. Không tự merge client SDL vào production schema hoặc coi một annotation do client tạo là control an ninh đáng tin.

### 13.3. Schema policy vẫn cần tests

Đối với field được annotate yêu cầu ADMIN, phải có test **actor VIEWER thật sự không thể lấy dữ liệu**, ngay cả khi query hoàn toàn hợp lệ. Test chỉ nhìn SDL metadata chưa đủ.

## 14. Custom directives: tránh trao quyền mạnh cho arguments

Một directive có thể nhận:

~~~graphql
directive @format(style: FormatStyle!) on FIELD

enum FormatStyle {
  SHORT
  FULL
}
~~~

Các values `SHORT`/`FULL` là enum hẹp; server có thể map chúng sang formatter cố định.

### 14.1. String quá rộng dẫn đến rủi ro downstream

Một custom directive như:

~~~graphql
directive @render(templateName: String!) on FIELD
~~~

không sai cú pháp. Nhưng nếu handler lấy `templateName` từ client rồi đọc arbitrary local file, import class/module, dựng template source động có code execution, fetch URL hoặc chèn giá trị vào SQL/shell source thì đã tạo **injection/resource trust boundary** phía sau GraphQL validator.

**Schema type `String!` không phải allowlist cho file path, URL, class name hoặc cú pháp interpreter khác.**

### 14.2. Chọn enum/ID và xử lý bằng mapping

~~~graphql
enum RenderStyle {
  SUMMARY
  DETAIL
}

directive @render(style: RenderStyle!) on FIELD
~~~

Ứng dụng map enum sang **chức năng cố định do server viết**. Nếu template hoặc file thực sự có thể được user chọn, dùng **server-issued IDs** rồi kiểm ownership/path/network policy; không build arbitrary template/source path từ string.

### 14.3. Client không được tự cấp role/tenant

Nếu một custom executable directive có syntax `@asRole(role: ADMIN)` và handler coi argument đó là identity, thiết kế đã vi phạm ranh giới tin cậy. Role, tenant, scopes và permissions phải đến từ **authenticated context + server authorization**, không phải một directive value tự khai.

## 15. Ví dụ GraphQL.js: parse, validate rồi mới execute

Ví dụ Node.js với **GraphQL.js** cho thấy **directive/document validation** và **authorization** là hai lớp riêng.

### 15.1. Schema có directive metadata

~~~graphql
enum Role {
  VIEWER
  ADMIN
}

directive @requiresRole(role: Role!) on FIELD_DEFINITION

type Query {
  publicInfo: String!
  auditLog: [String!]! @requiresRole(role: ADMIN)
}
~~~

Directive `@requiresRole` khai báo cho SDL field definition. **GraphQL.js không tự biết rằng tên này phải kiểm role theo business logic.** Trong ví dụ, resolver áp quyền tường minh.

### 15.2. Mã GraphQL.js minh họa

~~~javascript
import {
  buildSchema,
  parse,
  validate,
  specifiedRules,
  execute,
  GraphQLError
} from "graphql";

const schema = buildSchema(`
  enum Role { VIEWER ADMIN }

  directive @requiresRole(role: Role!)
    on FIELD_DEFINITION

  type Query {
    publicInfo: String!
    auditLog: [String!]! @requiresRole(role: ADMIN)
  }
`);

const rootValue = {
  publicInfo: () => "public",
  auditLog: (_args, context) => {
    // Actor phải được auth middleware xác minh,
    // KHÔNG lấy từ GraphQL variables hoặc client headers tự khai.
    if (!context?.actor?.roles?.includes("ADMIN")) {
      throw new GraphQLError("Forbidden", {
        extensions: { code: "FORBIDDEN" }
      });
    }
    return ["audit-event-example"];
  }
};

async function runGraphqlOperation({
  source, variables, operationName, actor
}) {
  if (typeof source !== "string" ||
      Buffer.byteLength(source, "utf8") > 8192) {
    throw new TypeError("Invalid query size");
  }

  if (variables != null &&
      (typeof variables !== "object" ||
       Array.isArray(variables))) {
    throw new TypeError("Variables must be an object");
  }

  // 1. Parse GraphQL grammar.
  const document = parse(source);

  // 2. Validation theo schema và specified rules.
  const errors = validate(schema, document, specifiedRules);
  if (errors.length > 0) {
    return { errors };
  }

  // 3. Execution sẽ coerce variables và gọi resolvers.
  // Cần bổ sung cost/operation allowlists cho public APIs.
  return await execute({
    schema,
    document,
    rootValue,
    contextValue: { actor },
    variableValues: variables ?? {},
    operationName
  });
}
~~~

### 15.3. Những bảo đảm và giới hạn

- `parse` chuyển source thành **AST**; đây mới là kiểm tra cú pháp.
- `validate(schema, document, specifiedRules)` áp các GraphQL rules, gồm directive locations, arguments, variables và fragments.
- `execute` **không thay thế document validation**. Khi dùng pipeline tách bước như ví dụ, server phải luôn validate trước `execute`.
- GraphQL execution **coerce runtime variables** theo types của operation; thiếu required values/invalid values không được làm hợp lệ giả.
- Resolver `auditLog` kiểm role từ **authenticated context**, không từ directive/client-provided argument.
- Schema `@requiresRole` là annotation; resolver code mới là enforcement trong ví dụ. Production nên kiểm rằng **mọi field nhạy cảm đều được bảo vệ**, không phụ thuộc nhớ thêm check bằng tay.
- HTTP middleware cần **byte limits trước body parse, authentication, timeouts, cost limits, error masking và logging redaction**.
- Khi `parse` ném syntax error, HTTP adapter phải chuyển thành lỗi an toàn, không trả raw stack trace.
- `actor` phải được cung cấp bởi **trusted authentication layer**, không lấy từ user variables.
- `rootValue` thích hợp cho demo `buildSchema`; server thực có thể dùng resolver map/framework tương ứng.

### 15.4. Truy vấn hợp lệ nhưng actor không có quyền

~~~graphql
query {
  publicInfo
  auditLog
}
~~~

Đây là query **hợp lệ theo schema**. Với actor VIEWER, resolver `auditLog` trả lỗi quyền; với ADMIN đủ quyền, nó trả dữ liệu. **GraphQL document validation không tự từ chối chỉ vì actor là VIEWER**, bởi actor authorization thuộc execution/business layer.

### 15.5. Directive sai vị trí bị chặn trước execution

~~~graphql
query {
  auditLog @requiresRole(role: ADMIN)
}
~~~

Vì `@requiresRole` chỉ được định nghĩa trên `FIELD_DEFINITION`, không phải `FIELD`, validation phải báo lỗi. Query không được thực thi qua pipeline minh họa.

## 16. Application directive allowlist sau schema validation

Một API có thể định nghĩa nhiều directives trong schema phục vụ tooling, nhưng **chỉ muốn client sử dụng một tập nhỏ trong executable documents**.

Ví dụ chỉ cho clients dùng `skip` và `include`:

~~~javascript
import {
  parse, validate, specifiedRules, visit,
  GraphQLError
} from "graphql";

const ALLOWED_EXECUTABLE_DIRECTIVES = new Set([
  "skip",
  "include"
]);

function validateClientDirectivePolicy(schema, source) {
  const document = parse(source);
  const schemaErrors = validate(schema, document, specifiedRules);
  if (schemaErrors.length > 0) {
    return { document, errors: schemaErrors };
  }

  const policyErrors = [];
  visit(document, {
    Directive(node) {
      const name = node.name.value;
      if (!ALLOWED_EXECUTABLE_DIRECTIVES.has(name)) {
        policyErrors.push(
          new GraphQLError(
            "Directive is not enabled for clients",
            { nodes: [node] }
          )
        );
      }
    }
  });

  return { document, errors: policyErrors };
}
~~~

### 16.1. Không dùng custom allowlist thay GraphQL validation

Hàm trên chạy **specified rules trước**, rồi kiểm feature-policy. Nếu chỉ kiểm tên mà không dùng `validate`, một `@include` có thể vẫn đặt **sai vị trí** hoặc thiếu argument `if`.

### 16.2. Tập directives tùy deployment

Nếu API có hỗ trợ `@defer`, `@stream` hoặc custom client directives, chúng phải nằm trong **schema/feature policy được phê duyệt**, kèm execution/cost limits. Không copy hai tên `skip`/`include` thành chính sách bất biến cho mọi deployment.

### 16.3. Duyệt toàn AST

Visitor trong ví dụ tìm `Directive` trên field, fragment spread, inline fragment hoặc operation. Nếu viết cost analyzer cần đi sâu vào fragment definitions/references, phải tránh **double-counting hoặc bỏ sót fragment usage**; AST traversal đơn giản không tự tính chi phí theo semantics GraphQL.

## 17. Validation không tự áp quyền truy cập field

Xét query:

~~~graphql
query Customer($id: ID!, $showEmail: Boolean!) {
  customer(id: $id) {
    id
    email @include(if: $showEmail)
  }
}
~~~

Cả field `email` lẫn directive `@include` có thể hoàn toàn hợp lệ. Nhưng application có thể quy định:

- Người dùng chỉ được đọc email của chính mình.
- Nhân viên hỗ trợ cần một scope phù hợp và audit.
- Tenant A không được đọc record tenant B.
- Dữ liệu email có chính sách retention/masking.

### 17.1. Quyền phải xác minh bằng context đáng tin

~~~text
GraphQL document validation
    |
    v
Resolver for customer(id)
    |
    v
Actor/tenant-constrained data lookup
    |
    v
Field-level email access policy
    |
    v
Return, mask hoặc deny theo schema contract
~~~

Nếu client đặt `showEmail = false`, resolver email có thể không chạy. Nhưng đó **không chứng minh actor có quyền**; khi giá trị là `true`, backend phải kiểm tra actor như bình thường.

### 17.2. Không đưa quyền vào directive từ query

Một giá trị `@asTenant(id: "tenant-b")` hay `@requiresRole(role: ADMIN)` do client gửi **không thể** tự biến thành nguồn xác thực. Nếu sản phẩm cho chọn tenant hiện hành, server phải xác nhận actor có quyền sử dụng tenant được yêu cầu.

### 17.3. Directive SDL cũng cần enforcement

Một annotation `@requiresRole(role: ADMIN)` do developer khai báo có thể hữu ích để wiring. Nhưng nếu resolver/service khác đọc dữ liệu mà không áp chính sách, metadata không cứu được. **Bảo vệ ở data/service layer** nếu tài nguyên nhạy cảm, không chỉ dựa vào GraphQL annotation.

## 18. Fragments, aliases và directives: giới hạn chi phí truy vấn

GraphQL có thể tổ hợp **nhiều selections, aliases, fragments và nested lists**. `@skip`/`@include` khiến chi phí thực thi phụ thuộc variables runtime, còn một tài liệu đã schema-valid vẫn có thể đắt.

### 18.1. Không tin biến client "hứa" sẽ bỏ qua field

~~~graphql
query Report($minimal: Boolean!) {
  report {
    summary
    expensiveAnalytics @skip(if: $minimal)
  }
}
~~~

Nếu cost checker giả định `minimal = true` nhưng client gửi `false`, resolver đắt vẫn chạy. Cần **ước lượng worst-case** khi chấp nhận một persisted operation, hoặc kiểm chi phí theo **variables đã được coerce**, kèm hard limits.

### 18.2. Aliases có thể tạo nhiều resolver calls

~~~graphql
query SeveralViews {
  one: report(id: "A") { summary }
  two: report(id: "B") { summary }
  three: report(id: "C") { summary }
}
~~~

Các aliases cho phép gọi cùng field với arguments khác nhau. Nếu cost analyzer chỉ đếm **field name duy nhất**, có thể đánh giá thấp workload. Tính theo **field occurrences, cardinality và resolver cost model** phù hợp.

### 18.3. Fragments được dùng nhiều lần

Nếu một fragment chứa nhiều fields đắt và được spread tại nhiều chỗ, **số lần dùng và ngữ cảnh dữ liệu** ảnh hưởng tổng chi phí. Không chỉ đếm một fragment definition rồi bỏ qua các spreads.

### 18.4. Lists lồng nhau

Một query yêu cầu danh sách users, mỗi user có orders, mỗi order có items có thể tạo fan-out lớn. Một directive conditional không tự giới hạn số records mà mỗi resolver trả.

Phòng vệ:

- Giới hạn depth và expanded field selections đúng cách.
- Complexity/cost budget có ước lượng list cardinality.
- Pagination, max page size và input-size limits.
- Per-actor/tenant concurrency, rate và resolver deadlines.
- Batching/DataLoader cho N+1 queries khi phù hợp; **batching không thay quotas**.

## 19. Repeatable directives và business semantics

Nhắc lại:

~~~graphql
directive @tag(value: String!) repeatable on FIELD_DEFINITION
~~~

Schema cho phép nhiều `@tag` trên cùng field, nhưng ứng dụng phải quy định **ngữ nghĩa của tags**.

### 19.1. Khi tag là metadata

Labels như `"searchable"` hoặc `"public"` có thể chỉ để mô tả schema. Nhưng nếu downstream dùng tag để generate cache rules, indexing, routing hoặc authz policy, giá trị này đã trở thành **configuration input** cần kiểm soát.

### 19.2. Khi tag được dùng cho quyền

Một field vừa gắn `@tag(value: "private")` và `@tag(value: "public")` có thể tạo chính sách mơ hồ. Không dùng quy tắc "tag cuối cùng thắng" vô tình. Chính sách cần xác định **conflicts, precedence, actor và fail-closed behavior**.

### 19.3. Repeatable không miễn giới hạn

Nếu handler lặp lại một network call, transform hoặc audit event cho mỗi directive instance, một vị trí có nhiều directives có thể tăng chi phí. **Giới hạn số usages và values** ngay cả khi directive được khai báo repeatable.

## 20. Custom directives và cache security

Một số triển khai GraphQL sử dụng directives để điều khiển caching theo schema hoặc theo executable document.

~~~graphql
enum CacheScope {
  PUBLIC
  PRIVATE
}

directive @cacheScope(scope: CacheScope!) on FIELD_DEFINITION
~~~

Dù `scope` là enum, vẫn cần hỏi:

- Field nào thực sự được cache công khai?
- Response có dữ liệu riêng tư/tenant-specific không?
- Cache key có chứa actor/tenant/scope khi cần?
- Client có được tự tăng TTL hoặc đổi `PRIVATE` thành `PUBLIC` không?
- Gateway/backend dùng cùng schema version và policy không?
- Khi schema thay đổi, cache cũ có bị invalidated?

### 20.1. Không cho client tự nâng cache scope

Một custom executable directive như `@cache(ttl: 3600, scope: PUBLIC)` **không nên cho client quyết định cache policy đối với dữ liệu nhạy cảm**. Nếu API cho người dùng gửi caching preference, server phải giới hạn trong **policy đã xác định**, không biến dữ liệu cá nhân thành public vì một argument type-correct.

### 20.2. Metadata trong schema là nguồn cấu hình có độ tin cậy riêng

`@cacheScope(scope: PRIVATE)` trong SDL có thể được gateway đọc. Nhưng khi deploy nhiều subgraphs/services, **schema version và quy tắc hợp nhất metadata** phải được kiểm chứng. Nếu một tầng làm mất annotation hoặc hiểu default khác, cache policy có thể sai.

### 20.3. Không dùng boolean directive để lách key

Nếu response thay đổi theo `@include(if: $flag)`, request variables có thể ảnh hưởng tập fields nhận được. Một shared cache phải cân nhắc **operation, variables, actor và dữ liệu riêng tư**, không chỉ raw path `/graphql`. Nếu không có chính sách cache key an toàn, **không cache shared** responses mang quyền/data cá nhân.

## 21. Directive arguments không thay downstream validation

Một directive có thể nhận `url`, `template`, `pattern` hoặc `filter` theo use case cụ thể.

| Argument | GraphQL type ví dụ | Cần kiểm ở downstream |
| --- | --- | --- |
| URL/link | `String` hoặc custom scalar | Scheme, origin, path và SSRF/browser URL sink policy. |
| Template ID | `ID` hoặc enum | Template allowlist/ownership, không dynamic evaluation. |
| Regex filter | `String` | Pattern ownership, engine và ReDoS budgets. |
| SQL-like filter | Structured input hay `String` | Parameterized query builder, không raw SQL concatenation. |
| File asset ID | `ID` | File/asset ownership, path resolution, no traversal. |
| Tenant ID | `ID` | Actor được phép thao tác tenant/resource. |
| Role enum | `Role` | Không coi role do client chọn là authentication evidence. |
| Limit/count | `Int` | Business max, overflow và resource quota. |

GraphQL type checking ngăn nhiều lỗi định dạng, nhưng **không thay policy chuyên biệt của interpreter nhận dữ liệu**. Custom scalar validation cũng phải được audit về performance, side effects và quyền; không nên coi custom scalar là “sanitize mọi ngữ cảnh”.

## 22. Incremental delivery: @defer và @stream theo khả năng triển khai

Một số GraphQL implementations/spec versions hỗ trợ hoặc thử nghiệm cơ chế **incremental delivery**, thường được liên hệ với directives như `@defer` và `@stream`. **Không mặc định chúng hiện diện trong tất cả schema, servers hoặc clients**, hay có cùng subscription/multipart transport behavior.

### 22.1. Rủi ro về work budget

Nếu một API cho phép defer/stream trên những fields/collections tốn kém, chi phí không biến mất mà **dịch sang những pha xử lý hoặc chunks khác nhau**. Một query có thể tạo nhiều patches, giữ resources lâu hơn hoặc khiến subscription-like state kéo dài.

### 22.2. Validation và runtime phải đi cùng nhau

- Chỉ hỗ trợ directive đã được schema/feature policy cho phép.
- Kiểm arguments, locations và required variables theo rules đúng version.
- Đặt max pending patches/items, total execution time và response budget.
- Áp authorization **trên tất cả field/resolver**, kể cả phần đến muộn.
- Kiểm việc đóng kết nối, cancellation, cleanup khi client ngắt.
- Không coi phần response được defer là công khai hoặc bỏ qua per-tenant quota.

### 22.3. Không vô hiệu hóa cost limit vì dữ liệu trả dần

Một query có thể gửi data thành nhiều chunks nhưng tổng CPU, DB queries, network và memory vẫn lớn. Cần cả **budget mỗi pha** và **budget tổng operation**.

## 23. Gateway, federation và nhiều schema layers

Trong một hệ thống GraphQL federation/gateway, validation có thể diễn ra ở gateway, còn resolvers thực thi trong subgraphs/services. Các tầng có thể có **schema, directive definitions, transforms và policies riêng**.

### 23.1. Những sai khác cần kiểm soát

- Gateway biết directive nhưng subgraph không có handler.
- Một field có `@requiresRole` annotation ở schema nguồn, nhưng metadata bị mất khi composition/transform.
- Client gửi directive mà gateway chấp nhận; subgraph/execution layer hiểu khác.
- Schema versions không đồng bộ giữa gateway và backend.
- Cost checker dùng schema cũ nhưng resolver có thêm phần đắt.
- Cached response được xác định theo actor/tenant khác với field policy hiện hành.

**Không giả định một directive có tên giống nhau ở hai hệ thống sẽ có cùng semantics.** Cần xác định version, directive ownership và nơi thực thi.

### 23.2. Một request được gateway validate không cấp quyền bên trong subgraph

Gateway có thể kiểm syntax, fields và một số coarse-grained policies, nhưng subgraph vẫn phải có ranh giới **identity provenance và authorization**. Nếu gateway gửi identity headers, subgraph chỉ tin qua connection/mTLS/claims đã xác minh theo topology, không tin bất kỳ client nào tự gửi cùng tên.

### 23.3. Federation directives khác client executable directives

Các directives đặc thù như `@key` hoặc những schema composition annotations thường thuộc **trusted SDL**, không phải cú pháp mà client muốn gắn tùy ý lên query để thay đổi quyền. Cần phân biệt **schema composition metadata** và **executable request directives** theo implementation cụ thể.

### 23.4. Không tự merge SDL từ nguồn không tin cậy vào gateway

Một subgraph do tổ chức quản lý nhưng bị compromise có thể phát hành schema/metadata sai. Những thay đổi schema nhạy cảm cần governance, review, kiểm tra compatibility và triển khai theo quyền. **Trusted deployment artifacts không phải là dữ liệu user upload mặc định đáng tin**.

## 24. Persisted queries: giảm bề mặt nhưng không thay directive validation

Một hệ thống có thể dùng **persisted operations**: client gửi một ID/hash tham chiếu tới document đã đăng ký, thay vì gửi bất kỳ GraphQL source nào.

### 24.1. Lợi ích khi operation do server phê duyệt

- Document đã được parse và **validate trên schema version tương ứng**.
- Directive names/locations/arguments được review trước.
- Query depth, field complexity và các sensitive selections có thể được đánh giá.
- Không cho client tự thêm một directive/field mới nếu chỉ có permission gọi operation ID.
- Dễ áp per-operation budgets, metrics và feature-policy.

### 24.2. Không nhầm automatic persisted query với trusted allowlist

Một số hệ thống **automatic persisted queries (APQ)** dùng hash làm cache key rồi cho client gửi source để đăng ký khi miss. Nếu ai cũng có thể đăng ký bất kỳ source nào, APQ **chỉ đổi cách truyền hoặc cache query**, không tạo allowlist bảo mật.

Nếu mục tiêu là chỉ cho operations đã phê duyệt, bước đăng ký phải có **review/quyền riêng**, không cho người dùng public tự thêm operation rồi được xem là trusted.

### 24.3. Variables vẫn là input chưa tin

Ngay cả khi source query đã được phê duyệt, variables có thể chọn:

- ID của record thuộc tenant khác.
- Page size vượt mức hợp lý.
- Boolean values khiến fields đắt được include.
- Input strings đi vào SQL/filter/template handlers.
- Cấu hình custom directive arguments được truyền bằng variables.

Vẫn cần **runtime variable coercion, domain validation, authorization, cost budgets và safe downstream APIs** cho từng request.

### 24.4. Schema changes làm thay kết quả validation

Persisted query từng hợp lệ với schema v1 chưa chắc hợp lệ với schema v2, hoặc cost của resolver có thể thay đổi. Cần pin/check schema version, revalidation khi deploy và quản lý rollouts. Không dùng hash của document như bằng chứng vĩnh viễn rằng behavior sẽ an toàn ở mọi phiên bản backend.

## 25. Introspection và schema exposure không thay authorization

GraphQL introspection có thể cho client khám phá những schema types, fields và directives theo khả năng của server. Một hệ thống có thể lựa chọn giới hạn introspection trong production như defense in depth.

### 25.1. Nhưng giấu schema không tự giữ dữ liệu bí mật

Nếu `auditLog` resolver không kiểm quyền, việc tắt introspection **không tạo authorization check**. Client vẫn có thể gọi một field mà họ biết tên từ client code, documentation hoặc cách khác. **Authorization phải nằm ở handler/service**.

### 25.2. Directive metadata có thể làm lộ cấu trúc hệ thống

Schema annotations hoặc custom directive definitions có thể tiết lộ policy names, internal features hoặc những biến thể schema. Nếu những thông tin này nhạy cảm, cân nhắc schema exposure policy và governance; nhưng không coi thông tin metadata là secret đủ để bảo vệ tài nguyên.

### 25.3. Một scalar có @specifiedBy không tự fetch URL

`@specifiedBy(url: "...")` trong SDL là metadata mô tả scalar specification. Việc một URL được ghi trong annotation **không mặc định có nghĩa parser phải tải URL ấy**. Nếu một custom tool làm điều đó, nó tạo **URL/network trust boundary** riêng cần HTTPS/origin/network policy và SSRF controls.

## 26. Error handling, logging và side effects

Validation errors và resolver errors khác nhau về ngữ nghĩa. Một GraphQL server có thể trả lỗi trong một GraphQL response theo conventions của framework/protocol thay vì luôn dùng một HTTP status duy nhất. **Không dựa chỉ vào status code để kết luận một resolver đã hoặc chưa chạy.**

### 26.1. GraphQL validation error phải ngăn execution

Một document có unknown directive, sai location hoặc required argument sai phải **không chạy vào business resolvers** qua request pipeline đã định nghĩa. Nếu request bị reject nhưng side effect đã xảy ra, có thể application đã gọi resolver/truy cập tài nguyên **trước validation** hoặc có một đường bypass.

### 26.2. Authorization errors không được rò dữ liệu

Nếu một field hợp lệ nhưng actor không đủ quyền, response không nên chứa:

- Data của record/tenant khác.
- Raw SQL statement hoặc query parameters nhạy cảm.
- Internal stack traces, file paths hoặc connection secrets.
- Thông tin role không cần thiết hoặc sự tồn tại của record bị cấm truy cập.

GraphQL error masking cần phân biệt **thông tin hữu ích cho client** và **diagnostics nội bộ** được giới hạn quyền.

### 26.3. Log metadata đủ để điều tra

~~~json
{
  "requestId": "req-example-007",
  "operationName": "OrderDetails",
  "schemaVersion": "2026-11",
  "decision": "reject",
  "reasonCode": "DIRECTIVE_LOCATION_INVALID",
  "complexityEstimate": 14
}
~~~

Đây là cấu trúc **minh họa**, không phải schema log bắt buộc. Không mặc định log toàn bộ `variables`, authentication headers hoặc raw query nếu chúng chứa PII/secrets. Với persisted query, một **approved operation ID** giúp telemetry giảm dữ liệu cần thu thập.

### 26.4. Không biến error formatter thành interpreter khác

Một resolver/validation exception có thể chứa text do client gửi. Khi hiển thị lỗi trên dashboard HTML, dùng safe DOM/text encoding; khi ghi structured log, không nối raw newline/control chars; không đưa messages vào shell command hoặc SQL string. Đây là những ranh giới injection **sau GraphQL**.

## 27. Điều gì xảy ra nếu custom directive handler có side effects?

Một số framework cho phép custom directives thực hiện biến đổi schema, wrapping resolvers hoặc instrumentation. Việc này là **application code có quyền**, không phải một “chú thích vô hại” nếu handler làm việc với database, network hoặc filesystem.

### 27.1. Phân loại directive handlers

| Loại | Ví dụ | Cách bảo vệ |
| --- | --- | --- |
| Chỉ metadata | `@tag` trên schema field | Chỉ nhận từ trusted SDL, validate values/duplicates. |
| Điều kiện selection | `@skip`/`@include` | Validation chuẩn, runtime coercion, cost policy. |
| Authorization wiring | `@requiresRole` trên field definition | Enforcement thật, default deny, actor context đáng tin. |
| Cache control | `@cacheScope` | Chính sách private/public, tenant-aware cache key. |
| Formatting | `@format(style: ENUM)` | Enum allowlist, formatter không eval. |
| Data fetching | Custom directive yêu cầu URL | URL allowlist, SSRF/network policy, quotas. |
| Transformation/code | Template/expression directives | Không eval untrusted source; sandbox/typed APIs nếu bắt buộc. |
| Observability | `@trace` | Validate label/length, không log secrets, tránh unbounded events. |

### 27.2. Không áp wiring dựa vào tên string trong request

Một handler chỉ nên chạy nếu **schema/feature-policy cho phép directive ở location đó**, và sau document validation. Không đọc raw query bằng regex tìm `@trace` rồi làm side effect trước parse hoặc trước kiểm quyền.

### 27.3. Không tạo subscription hoặc background work chỉ vì một annotation

Nếu custom directive kích hoạt polling, async task hoặc external fetch, cần **action authorization, quota, cancellation và budget**. Directive validation về tên/arguments không tự cho phép tạo job.

## 28. Ma trận kiểm thử directive validation

Các ca sau phải chạy trên **schema và server version thật** của ứng dụng, với dữ liệu giả và môi trường được phép.

| Ca thử | Input/tình huống | Kết quả mong đợi |
| --- | --- | --- |
| Built-in directive đúng | `@include(if: true)` trên `FIELD` | Được validate; resolver vẫn áp quyền. |
| Unknown directive | `@unregistered` | Document validation từ chối. |
| Sai chữ hoa/thường | `@Include` khi chỉ có `@include` | Từ chối vì tên khác. |
| Sai location | `@requiresRole` (FIELD_DEFINITION only) dùng trên FIELD | Từ chối trước execution. |
| Sai location của @skip | `@skip` trên QUERY | Từ chối. |
| Thiếu required argument | `@include` không có `if` | Từ chối. |
| Sai literal type | `@include(if: "true")` | Từ chối. |
| Duplicate argument | `@include(if: true, if: false)` | Từ chối. |
| Unknown argument | `@include(unknown: true)` | Từ chối. |
| Nonrepeatable lặp | Hai `@include` cùng field | Từ chối. |
| Repeatable hợp lệ | Hai `@tag` trên FIELD_DEFINITION đã cho repeatable | Được phép về cú pháp; vẫn kiểm business policy. |
| Nullable variable | `Boolean` ở chỗ cần `Boolean!` không có default hợp lệ | Từ chối theo variable-position rules. |
| Missing runtime variable | `$flag: Boolean!` không có value/default | Runtime coercion từ chối, không gọi resolver. |
| Null runtime variable | `$flag: Boolean!` nhận null | Runtime coercion từ chối. |
| Wrong runtime variable | `$flag: Boolean!` nhận string | Runtime coercion từ chối. |
| Fragment spread | `@include` trên FragmentSpread | Được validate khi location/type đúng. |
| Fragment invalid | Cycle, unknown fragment hoặc invalid type condition | Document validation từ chối. |
| Unauthorized field | Query valid yêu cầu `auditLog` với VIEWER | Resolver/service từ chối. |
| Client tries elevated role | Client gửi `@requiresRole(role: ADMIN)` ở FIELD | Không tự nâng quyền; sai location bị chặn. |
| Directives control expensive field | `@skip` với variable false làm field được thực thi | Cost budget không bị bỏ qua. |
| Many aliases | Cùng resolver lặp nhiều arguments | Bounded complexity/quota. |
| Repeatable directives fanout | Nhiều tag/handler instances | Business cap và quotas hoạt động. |
| Unknown client custom directive | Directive có trong schema nhưng không thuộc client feature-policy | Bị policy từ chối. |
| Persisted operation | Client chỉ gửi approved ID | Chỉ chạy operation được phê duyệt, variables vẫn kiểm. |
| Invalid persisted operation | ID/hash không được đăng ký | Từ chối theo operation allowlist policy. |
| Gateway/subgraph mismatch | Directive schema version khác | Fail closed/rollout guard, không bỏ authz. |
| Error masking | Invalid directive hoặc unauthorized resolver | Không lộ secrets/raw stack trace. |
| Resolver side effects | Query validation lỗi | Business resolver không được gọi. |
| Parser limits | Source vượt bytes/depth/nodes | Từ chối sớm, không cạn CPU/RAM. |
| Incremental delivery | `@defer`/`@stream` ở server có hỗ trợ | Cả total/per-phase budgets và authz được kiểm. |

### 28.1. Phân biệt negative tests và positive tests

**Negative tests** cần chứng minh **không có execution** khi document/variable sai. **Positive tests** phải đảm bảo queries hợp lệ và được phép vẫn chạy đúng, không bị custom allowlist chặn nhầm.

### 28.2. Test actor/tenant riêng với directive syntax

Một query có `@include(if: true)` hoàn toàn hợp lệ vẫn có thể yêu cầu record tenant khác. Cần test cả **valid schema + unauthorized actor** và **invalid document + powerful actor**. Cả hai phải bị từ chối tại đúng lớp.

### 28.3. Test runtime variables và cost checker theo cùng input

Nếu một query có variables ảnh hưởng `@include`/`@skip`, kiểm tra cost estimate theo cả giá trị true/false, omitted/null error và collection limits. Nếu cost checker dùng variables từ raw request trước coercion, có thể tính sai hoặc xử lý một biểu diễn khác executor.

## 29. Ví dụ kiểm thử GraphQL.js có quyền và directive sai vị trí

Dùng `runGraphqlOperation` và schema ở phần 15:

~~~javascript
import assert from "node:assert/strict";

async function testDirectiveValidationAndAuth() {
  const viewer = { id: "u-1", roles: ["VIEWER"] };
  const admin = { id: "u-2", roles: ["ADMIN"] };

  // Positive: field công khai, document hợp lệ.
  const publicResult = await runGraphqlOperation({
    source: "query { publicInfo }",
    variables: {},
    actor: viewer
  });
  assert.equal(publicResult.data?.publicInfo, "public");

  // Negative: directive chỉ được dùng trong SDL field definition.
  const invalid = await runGraphqlOperation({
    source: "query { auditLog @requiresRole(role: ADMIN) }",
    variables: {},
    actor: admin
  });
  assert.ok(invalid.errors?.length > 0);

  // Negative: đúng schema, nhưng VIEWER không có quyền.
  const forbidden = await runGraphqlOperation({
    source: "query { auditLog }",
    variables: {},
    actor: viewer
  });
  assert.ok(forbidden.errors?.length > 0);

  // Positive: ADMIN được phép.
  const allowed = await runGraphqlOperation({
    source: "query { auditLog }",
    variables: {},
    actor: admin
  });
  assert.equal(allowed.data?.auditLog?.[0], "audit-event-example");

  // Negative: unknown directive.
  const unknown = await runGraphqlOperation({
    source: "query { publicInfo @neverDefined }",
    variables: {},
    actor: admin
  });
  assert.ok(unknown.errors?.length > 0);
}
~~~

### 29.1. Vì sao unit test phải kiểm execution absence?

Một query invalid có thể trả validation error nhưng vẫn gọi một resolver nếu integration path bị viết sai. Trong tests production, có thể thay data service bằng **spy/mock** đếm số lần truy cập. Khi validation fail, counter của business resolver phải bằng **0**.

### 29.2. Test còn thiếu ở ví dụ ngắn

- `@include` với `Boolean!` variable missing/null/wrong type.
- Duplicated/misplaced directives.
- Fragment spread và inline fragment.
- Query cost/depth/aliases.
- Actor tenant A cố truy cập record tenant B.
- Error formatter/log masking.
- Persisted query compatibility sau đổi schema.
- Gateway/subgraph enforcement trong integration environment.

### 29.3. Hạn chế của test

Test dùng GraphQL.js và một demo schema cụ thể, không chứng minh mọi framework thực thi custom directives giống nhau. **Runtime/version khác nhau cần test tương ứng**, đặc biệt với custom schema transforms, federation và incremental delivery.

## 30. Quy trình code review

Một reviewer có thể đi qua đường sau:

~~~text
Incoming request: source + variables + operationName
       |
       v
Byte / rate / authentication checks
       |
       v
GraphQL parse + document validation
       |
       v
Custom executable directive feature-policy
       |
       v
Variable coercion + cost/depth/operation policy
       |
       v
Resolver execution using trusted actor context
       |
       v
Field/resource authorization + safe data access
       |
       v
Response/error/cache controls
~~~

**Những câu hỏi quan trọng:**

1. GraphQL schema có được server kiểm soát và versioned không?
2. Client có được gửi arbitrary query document hay chỉ operation allowlist?
3. Có parse và chạy **specified document validation rules** trước execution không?
4. Unknown/misplaced/duplicate directives có bị từ chối?
5. Directive definitions có locations, repeatability và argument types đúng không?
6. Custom directives được phép dùng ở SDL hay executable document?
7. Có trường hợp client chọn runtime class, template, URL fetch hoặc SQL fragment qua directive argument không?
8. Variable usages có đúng type/nullability/default rules không?
9. Runtime variable coercion có fail closed trước resolvers không?
10. Query/fragment directives và aliased fields có được cost checker tính đủ?
11. Conditional directives có bị dùng để đánh giá thấp worst-case query cost?
12. Có feature-policy cho `@defer`/`@stream` nếu runtime hỗ trợ không?
13. Schema directives dùng cho authz/cache có **handler enforcement thật** không?
14. Actor, tenant, scopes đến từ trusted auth context, không từ directive value?
15. Field authorization có áp đến subgraph/service layer không?
16. Có kiểm ownership/tenant khi dùng `ID` arguments không?
17. Input validation cho URL, regex, template, SQL và file paths ở downstream không?
18. Có strict pagination, max query depth/cost, timeouts, concurrency và quotas không?
19. Cache key/policy có phụ thuộc operation, variables, actor và tenant đúng cách?
20. Persisted query ID có thật sự được allowlisted thay vì auto-register mọi query?
21. SDL/schema composition metadata có thể bị client/producer ít quyền sửa không?
22. GraphQL errors và telemetry có tránh lộ SQL, secrets, raw variables và stack traces không?
23. Invalid document có được chứng minh **không gọi business resolvers** không?
24. Có regression tests sau GraphQL runtime/schema/gateway upgrades không?
25. Có người/chính sách sở hữu từng custom directive và tác động của nó không?

## 31. Những ngộ nhận phổ biến

**“Directive đã có trong schema thì chắc chắn an toàn.”** Không. Nó mới chứng minh được định nghĩa tồn tại; handler/authorization/resource policy còn phải được kiểm.

**“@requiresRole(role: ADMIN) trong query sẽ cấp ADMIN.”** Không. Client không được tự cấp quyền; nếu directive chỉ dành cho `FIELD_DEFINITION` thì usage trên field query còn **sai location**.

**“GraphQL parse thành công nghĩa là document hợp lệ.”** Sai. Parse kiểm syntax; validation kiểm schema, directive locations, argument types, fragments và variables.

**“Gọi execute() sẽ tự validate mọi document.”** Không nên giả định, đặc biệt trong GraphQL.js khi gọi `execute` trực tiếp. Cần chạy `validate` trước, hoặc dùng một API/server pipeline đảm bảo bước đó.

**“@include(if: 'true') hợp lệ vì JS ép kiểu được.”** Không. GraphQL `Boolean!` đòi giá trị Boolean theo input coercion rules.

**“Variable Boolean có thể null luôn dùng ở Boolean!.”** Không. Phải tuân nullable-to-non-null variable usage rules và default constraints.

**“Một non-repeatable directive có thể lặp, chỉ cần lấy cái cuối.”** Không. Đó là lỗi validation, không tự hợp nhất.

**“Các trường trong fragment đã validate nên cost checker chỉ cần đếm fragment một lần.”** Không. Multiple spreads/aliases và runtime cardinality có thể làm tăng workload.

**“@skip(if: true) làm field không cần authorization.”** Không. Khi field được yêu cầu ở request khác, service vẫn phải kiểm quyền; quyền không dựa lời hứa của client.

**“Dùng GraphQL variables là không thể có SQL injection.”** Không. Variables tách data khỏi GraphQL source, nhưng resolver vẫn có thể nối value vào SQL source.

**“String! là một URL hay file path an toàn.”** Không. Nó chỉ là GraphQL type; cần scheme/origin/path/policy và quyền.

**“Custom @cacheControl cho PUBLIC không gây rủi ro vì đã type-check.”** Không. Policy cache và data classification phải do server quyết định.

**“Một persisted query hash đồng nghĩa được security review.”** Không nếu server cho public clients tự động đăng ký arbitrary queries.

**“Tắt introspection là đủ để bảo vệ field bí mật.”** Không. Resolver authorization mới bảo vệ tài nguyên.

**“Gateway đã validate thì subgraph không cần authz.”** Không. Subgraph phải kiểm quyền hoặc dựa vào một trusted policy layer đã được thiết kế và kiểm chứng chặt chẽ.

**“@defer/@stream chỉ đổi giao diện, không đổi ngân sách.”** Không. Incremental delivery có thể kéo dài execution và tăng chi phí patches/worker state.

**“GraphQL lỗi luôn đi kèm HTTP 400.”** Không thể khẳng định cho mọi protocol/server. Test cần xem error semantics và side effects, không chỉ status.

## 32. Checklist trước khi merge

1. **Source:** Query document, variables, operationName và SDL đến từ ai?
2. **Schema:** Có một approved, versioned schema làm nguồn validation không?
3. **Parser:** Có từ chối syntax malformed và size vượt quota không?
4. **Document validation:** Có dùng GraphQL specified rules trước execution không?
5. **Known directives:** Unknown names bị reject?
6. **Locations:** Executable/SDL directives chỉ xuất hiện nơi được khai báo?
7. **Uniqueness:** Non-repeatable usages không được lặp?
8. **Arguments:** Unknown/duplicate/missing required args bị reject?
9. **Types:** Values/variables được kiểm theo GraphQL input type/nullability?
10. **Runtime coercion:** Values invalid không chạy resolver?
11. **Feature policy:** Client chỉ được dùng các custom directives đã được phê duyệt?
12. **Fragments:** Validator và cost checker không bỏ qua spreads/inline fragments?
13. **Aliases:** Cost/rate limits không chỉ đếm unique field names?
14. **Conditional directives:** Cost model bảo vệ worst-case theo variables?
15. **Custom handlers:** Không eval/interpolate raw source, import class hoặc fetch URL tùy ý?
16. **Schema directives:** Auth/cache annotations có enforcement thực tế?
17. **Identity:** Actor/tenant/roles đến từ trusted auth context?
18. **Authorization:** Resolver/service kiểm field, record, tenant và action?
19. **Downstream:** SQL parameters, safe HTML/URL/template/regex APIs đúng sink?
20. **Persistence:** Persisted query registration có policy nếu dùng như allowlist?
21. **Incremental:** `@defer`/`@stream` được bật chỉ khi supported và bounded?
22. **Federation:** Gateway/subgraphs đồng bộ schema/directive policies?
23. **Cache:** Shared cache không làm lộ dữ liệu private/tenant-specific?
24. **Limits:** Max source bytes, depth, complexity, page size và concurrency?
25. **Errors:** Lỗi validation/execution không lộ secrets/raw stack traces?
26. **Tests:** Invalid documents không gọi resolvers và không có side effects?
27. **Versioning:** Upgrades chạy lại directive validation và runtime tests?
28. **Ownership:** Custom directive definitions/handlers có owner và review process?

## 33. Câu hỏi tự đánh giá

**Câu 1.** Directive validation kiểm tra điều gì?

**Trả lời:** Directive có trong schema, được dùng đúng location, tuân unique/repeatable rules và arguments/variables phù hợp type cùng required constraints. Nó không tự kiểm user có quyền đọc data hay handler có side effects an toàn.

**Câu 2.** Vì sao `@requiresRole(role: ADMIN)` trong query không tự cấp quyền?

**Trả lời:** Client chỉ gửi GraphQL document. Role/tenant phải đến từ authenticated context và authorization policy. Nếu directive chỉ được khai báo tại `FIELD_DEFINITION`, usage trên executable `FIELD` còn bị validator từ chối.

**Câu 3.** Một query có `@include(if: $flag)` và `$flag: Boolean` luôn hợp lệ không?

**Trả lời:** Không. Khi vị trí cần `Boolean!`, variable nullable có thể không phù hợp nếu không thỏa các điều kiện default/variable-usage rules. Cách rõ là `Boolean!` hoặc default hợp lệ.

**Câu 4.** `@include` lặp hai lần trên cùng field có được phép không?

**Trả lời:** Không theo định nghĩa non-repeatable của directive chuẩn. Với custom repeatable directives phải khai báo `repeatable` và vẫn giới hạn theo business policy.

**Câu 5.** Tại sao GraphQL variables không thay SQL parameterization?

**Trả lời:** Variables chỉ tách value khỏi GraphQL source. Nếu resolver nối value thành SQL source, SQL interpreter vẫn có thể hiểu dữ liệu như syntax. Cần prepared queries/query builder.

**Câu 6.** Nếu client dùng `@skip(if: true)` để bỏ field đắt, có thể bỏ cost limit không?

**Trả lời:** Không. Client khác hoặc request khác có thể gửi false; complexity phải budget theo worst-case hoặc variables runtime đã coerce, cùng quotas độc lập.

**Câu 7.** Vì sao schema annotation `@cacheScope(scope: PRIVATE)` chưa chứng minh private caching an toàn?

**Trả lời:** Hệ thống thực thi/cache phải thực sự đọc metadata, dùng key/phân loại dữ liệu đúng actor/tenant, và không mất policy qua gateway/subgraphs.

**Câu 8.** Persisted query hash có đảm bảo query được phê duyệt không?

**Trả lời:** Chỉ khi quy trình đăng ký/allowlist được server kiểm soát. APQ auto-register arbitrary queries không tự trở thành security allowlist.

**Câu 9.** GraphQL validator có kiểm được ID thuộc tenant nào không?

**Trả lời:** Không. GraphQL `ID` là input type; resolver/service phải tra cứu có ràng buộc actor/tenant/resource.

**Câu 10.** Test nào chứng minh directive sai không kích hoạt side effects?

**Trả lời:** Gửi document sai tên/vị trí/arguments, kiểm nhận validation error và mock/spy xác nhận business resolver, DB write hoặc external service không được gọi.

## 34. Ghi nhớ

**Directive validation là rào chắn cú pháp và type-system cho những cấu trúc `@...` trong GraphQL document**, bao gồm tên, location, repeatability, argument values và variable usages. Nó là **một phần của GraphQL document validation**, không đồng nghĩa authentication, authorization, query-cost policy hay kiểm soát side effects của custom handlers.

**Luồng phòng vệ đúng:** parse GraphQL source → validate theo trusted schema và specified rules → áp client directive feature-policy → coerce variables và tính cost/limits → thực thi với actor context đáng tin → kiểm field/resource authorization → sử dụng safe downstream APIs. Với custom directives, schema definitions phải được quản lý và handler phải enforce những điều annotation tuyên bố; persisted queries, gateway và federation cũng phải giữ cùng hợp đồng.

Nguyên tắc của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** là **không để dữ liệu ít tin cậy tự quyết định cú pháp hoặc quyền thực thi của interpreter**. GraphQL directives giúp mô tả query và schema, nhưng **chỉ cấu hình và code có quyền, được kiểm chứng tại đúng ranh giới**, mới quyết định điều gì thực sự được phép xảy ra.
