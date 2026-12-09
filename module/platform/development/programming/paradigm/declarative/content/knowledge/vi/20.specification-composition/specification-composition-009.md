# Giữ thông tin nguồn để truy vết lỗi qua nhiều đặc tả con

Trong lập trình khai báo, một đặc tả có thể được hợp thành từ nhiều đặc tả nhỏ: schema được import, rule được kế thừa, macro được mở rộng, policy được ghép, query được sinh từ DSL hoặc cấu hình được chuyển thành các resource con. Executor thường không chạy trực tiếp văn bản ban đầu. Nó parse, chuẩn hóa, mở rộng và biến đổi đặc tả thành một biểu diễn trung gian hoặc nhiều đặc tả con trước khi kiểm tra và thực thi.

Khi một đặc tả con phát sinh lỗi, vị trí lỗi trong biểu diễn đã biến đổi có thể không còn tương ứng trực tiếp với dòng trong file mà người dùng viết. Nếu quá trình composition làm mất nguồn gốc của node, thông báo chỉ còn kiểu “constraint không hợp lệ tại generated-spec-17” hoặc “operator không hỗ trợ ở bước 4”. Người dùng không biết phải sửa file, rule hay macro nào.

Để chẩn đoán được lỗi, mỗi phần của đặc tả sau composition cần giữ thông tin nguồn gốc (*source provenance*): nó đến từ tài liệu nào, vị trí nào, qua những phép biến đổi nào và liên quan đến những đặc tả cha nào. Khi executor báo lỗi ở một node con, hệ thống dùng thông tin đó để ánh xạ lỗi ngược về nguồn authoring, đồng thời giữ đủ ngữ cảnh để giải thích chuỗi composition.

## 1. Vấn đề: lỗi xuất hiện ở đặc tả con nhưng người dùng sửa đặc tả cha

Giả sử người dùng viết một policy tổng thể:

```yaml
policy: order-access
imports:
  - common/tenant-scope.yml
  - common/role-check.yml
rules:
  - use: owner-can-update
    with:
      resource: order
  - use: finance-approval
    with:
      amount-limit: 50000000
```

Compiler có thể mở rộng policy này thành các rule con, gắn điều kiện tenant, kiểm tra role và tạo biểu thức thực thi. Một rule con có thể thất bại vì biến `resource.ownerId` không tồn tại trong schema của `order`, hoặc vì kiểu của `amount-limit` không tương thích.

Thông báo chỉ nói lỗi trong rule đã mở rộng là chưa đủ. Người dùng cần biết:

- Rule con nào phát sinh lỗi?
- Rule đó đến từ file import, macro, template hay dòng khai báo trong policy cha?
- Tham số nào của lời gọi `use` đã tạo ra giá trị sai?
- Có nhiều nguồn cùng đóng góp vào node lỗi không?
- Lỗi xuất hiện ở bước parse, type-check, planning hay runtime?

Giữ nguồn gốc xuyên suốt composition giúp trả lời những câu hỏi này. Đây là một phần của hợp đồng công cụ: biến đổi đặc tả không được làm mất khả năng giải thích lỗi cho người viết đặc tả.

## 2. Source provenance khác với data lineage và distributed tracing

Ba khái niệm thường có liên quan nhưng trả lời những câu hỏi khác nhau:

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Source provenance | Node hoặc rule này được viết ở đâu và được tạo ra bằng phép biến đổi nào? | `policy.yml`, dòng 12, lời gọi macro `owner-can-update` |
| Data lineage | Giá trị hoặc kết quả dữ liệu này được tính từ nguồn dữ liệu nào? | Cột `net_revenue` được tính từ `orders.amount` trừ `refunds.amount` |
| Distributed tracing | Request hoặc execution này đi qua những service/span nào? | `request-123` đi qua API, policy engine và database |

Source provenance gắn với cấu trúc và nguồn authoring của đặc tả. Data lineage theo dõi nguồn dữ liệu và phép biến đổi dữ liệu. Distributed tracing theo dõi một lần thực thi qua các thành phần runtime.

Một lỗi runtime có thể cần cả ba: trace ID để tìm request, data lineage để biết bản ghi nào tham gia và source provenance để chỉ ra rule hoặc biểu thức nào đã tạo truy vấn gây lỗi.

## 3. Mô hình Origin: thông tin tối thiểu cần giữ

Một node của đặc tả sau composition nên có thể tham chiếu đến một hoặc nhiều origin. Một origin có thể chứa:

| Trường | Ý nghĩa |
|---|---|
| `sourceId` | Định danh ổn định của tài liệu nguồn |
| `sourceUri` | URI hoặc đường dẫn logic để mở tài liệu |
| `revision` | Commit, version hoặc content digest của tài liệu |
| `range` | Vị trí bắt đầu/kết thúc trong nguồn |
| `path` | JSON Pointer, YAML path hoặc đường dẫn node trong DSL |
| `nodeId` | ID ổn định của node authoring nếu có |
| `relation` | Vai trò nguồn: trực tiếp, import, macro call, inherited, generated |
| `transformId` | Phép biến đổi đã tạo node hiện tại |
| `parentOrigins` | Chuỗi nguồn cha hoặc tham chiếu tới origin cha |

Không phải hệ thống nào cũng cần mọi trường. Nhưng chỉ giữ số dòng là thường không đủ: file có thể được đổi tên, nội dung có thể được sửa, nhiều node có thể nằm trên cùng một dòng và node con có thể được tạo từ nhiều nguồn.

Một cấu trúc minh họa:

```json
{
  "sourceId": "policy:order-access",
  "sourceUri": "workspace://policies/order-access.yml",
  "revision": "sha256:7a1...",
  "range": {
    "start": {"line": 8, "column": 5},
    "end": {"line": 11, "column": 31}
  },
  "path": "/rules/0",
  "relation": "macro-call",
  "transformId": "expand-rule-template"
}
```

Đây là định dạng minh họa, không phải chuẩn chung. Điều quan trọng là origin đủ ổn định để chẩn đoán có thể mở lại đúng revision và đúng vùng nguồn.

## 4. Source range và quy ước vị trí

Thông tin vị trí cần có quy ước rõ. Các công cụ khác nhau có thể đếm cột theo byte UTF-8, Unicode code point, UTF-16 code unit hoặc grapheme cluster. Nếu parser đếm theo byte nhưng editor hiểu cột UTF-16, dấu tiếng Việt hoặc ký tự ngoài ASCII có thể làm vị trí bị lệch.

Một source range nên xác định:

- Đếm dòng từ 0 hay từ 1.
- Đếm cột từ 0 hay từ 1.
- Đơn vị cột là byte, code point hay UTF-16 code unit.
- Range có dạng nửa mở `[start, end)` hay bao gồm cả vị trí cuối.
- Offset tính theo byte của file gốc hay theo chuỗi đã decode.
- Quy tắc xử lý CRLF và LF.

Một quy ước nội bộ tốt là lưu byte offset trên nội dung nguồn bất biến, sau đó chuyển sang quy ước của editor khi hiển thị. Nếu dùng line/column trực tiếp, hãy lưu rõ encoding và đơn vị cột.

### 4.1. Dùng source snapshot hoặc content digest

Vị trí dòng 20 chỉ có ý nghĩa đối với một phiên bản tài liệu. Nếu người dùng sửa hoặc format file, dòng đó có thể trỏ sang nội dung khác. Gắn `revision` hoặc content digest giúp xác định lỗi được phát hiện trên snapshot nào.

Khi giao diện mở một file đã thay đổi kể từ lúc lỗi xảy ra, có thể cảnh báo rằng diagnostic thuộc revision cũ hoặc dùng stable node ID để tìm vị trí tương ứng trong revision mới nếu có mapping đáng tin cậy.

## 5. Composition graph: giữ quan hệ cha-con

Composition không chỉ là nối chuỗi văn bản. Nó tạo ra một đồ thị quan hệ giữa tài liệu, node nguồn, phép biến đổi và node con.

Ví dụ:

```mermaid
flowchart TD
    A[order-access.yml] -->|imports| B[tenant-scope.yml]
    A -->|imports| C[role-check.yml]
    A -->|calls macro| D[owner-can-update]
    D -->|expands to| E[generated owner predicate]
    B --> F[composed policy AST]
    C --> F
    E --> F
    F --> G[execution plan]
    G --> H[runtime diagnostic]
```

Mỗi cạnh nên biểu diễn quan hệ có ý nghĩa, chẳng hạn `imports`, `extends`, `references`, `expands`, `overrides`, `generates` hoặc `lowers-to`. Khi có lỗi tại H, hệ thống lần theo graph để tìm node nguồn và các bước composition đã tạo ra nó.

### 5.1. DAG và chu trình

Nhiều hệ thống yêu cầu đồ thị import hoặc kế thừa là DAG để có thứ tự xử lý rõ. Nếu có chu trình, compiler cần báo lỗi ngay tại các cạnh tạo chu trình, không chỉ báo “recursion detected” ở node cuối.

Một số ngôn ngữ cho phép recursion có kiểm soát. Khi đó, cần phân biệt chu trình hợp lệ theo semantics với chu trình import không được hỗ trợ. Origin graph vẫn cần giữ các cạnh để giải thích chuỗi phụ thuộc.

### 5.2. Giữ edge, không chỉ giữ node cuối

Nếu chỉ gắn source file trực tiếp vào node con, ta có thể biết node đến từ macro nhưng không biết macro được gọi từ policy nào. Cần giữ cả origin trực tiếp và chuỗi quan hệ cha-con, hoặc một tham chiếu có thể truy ngược qua composition graph.

## 6. Propagate origin qua các phép biến đổi

Mỗi bước parse, normalize, inline, macro expansion, desugar, optimize hoặc lower cần quy định cách chuyển origin sang node mới.

Một nguyên tắc thực tế:

- Node giữ nguyên từ nguồn: giữ nguyên origin và range.
- Node được đổi hình dạng nhưng có một nguồn trực tiếp: trỏ về range nguồn đó và ghi transform.
- Node được tạo từ nhiều node: giữ tập origin liên quan.
- Node tổng hợp do compiler tự sinh: đánh dấu `generated` và giữ origin của các node đầu vào đã khiến nó được tạo.
- Node bị loại bỏ: không cần mang origin vào AST cuối, nhưng diagnostic của phép biến đổi có thể vẫn cần origin trước khi loại bỏ.

Ví dụ một biểu thức:

```text
price * quantity + tax
```

có thể được chuẩn hóa thành:

```text
add(multiply(price, quantity), tax)
```

Các node `multiply` và `add` không có trong văn bản gốc theo đúng hình thức đó. Chúng cần trỏ về range của biểu thức tương ứng hoặc các token đã tạo ra chúng.

### 6.1. OriginSet thay vì một source location đơn

Một node được tạo từ nhiều nguồn cần tập origin:

```text
ComposedNode {
  semanticNode: ...
  origins: [
    Origin(source = "base-policy.yml", path = "/rules/2"),
    Origin(source = "tenant-policy.yml", path = "/overrides/0"),
    Origin(source = "role-macro.yml", path = "/predicate")
  ]
}
```

Nếu chỉ chọn một origin, thông báo có thể chỉ vào một bên của xung đột và che mất nguồn còn lại. OriginSet cho phép diagnostic hiển thị vị trí chính và các vị trí liên quan.

### 6.2. Không gộp origin quá sớm

Trong giai đoạn tối ưu, nhiều node có thể được gộp thành một biểu thức. Nếu loại bỏ mapping trước khi mọi bước có thể phát sinh diagnostic kết thúc, lỗi từ bước sau sẽ không thể truy về source. Chỉ nén hoặc loại origin khi chắc chắn không còn cần ánh xạ, hoặc giữ side table có vòng đời đủ dài.

## 7. Source map cho đặc tả đã biến đổi

Source map là bảng ánh xạ từ vị trí trong biểu diễn được sinh/biến đổi về vị trí trong nguồn gốc. Khái niệm này thường thấy trong compiler, transpiler, minifier và source map của JavaScript, nhưng có thể áp dụng cho bất kỳ DSL nào.

Một mapping đơn giản có thể gồm:

```text
GeneratedRange: [120, 148)
OriginalSource: policies/order-access.yml
OriginalRange: [245, 273)
Transform: expand-owner-rule
```

Nếu executor báo lỗi tại offset 132 của generated expression, source map xác định vùng nguồn ban đầu `[245, 273)`.

### 7.1. Mapping một-một, một-nhiều và nhiều-một

- **Một-một:** node được copy hoặc chuyển đổi trực tiếp.
- **Một-nhiều:** một macro call tạo nhiều node con; tất cả có thể trỏ về cùng range lời gọi, kèm vị trí trong macro definition.
- **Nhiều-một:** một node hợp thành từ nhiều nguồn; mapping phải giữ nhiều origin.
- **Không có nguồn trực tiếp:** compiler tạo node phụ trợ; diagnostic cần trỏ đến nguyên nhân gần nhất hoặc giải thích rằng node được sinh tự động.

Không phải mọi mapping đều là một đoạn liên tục. Có thể cần ánh xạ token-level hoặc node-level thay vì chỉ một range cho cả biểu thức.

### 7.2. Source map cần được cập nhật sau mỗi transform

Nếu transform thay đổi cấu trúc hoặc sắp xếp node, offset generated cũ có thể không còn đúng. Mỗi pass cần tạo mapping mới hoặc giữ node ID ổn định xuyên pass. Không được dùng offset của AST trước tối ưu để tra vào văn bản sau tối ưu nếu không có phép chuyển đổi tương ứng.

## 8. Import, include và reference từ tài liệu khác

Một đặc tả có thể tham chiếu tài liệu ngoài:

```yaml
schema:
  $ref: "./common/order.schema.yml#/definitions/Order"
```

Khi lỗi xảy ra trong definition được tham chiếu, diagnostic nên trỏ đến file `order.schema.yml` và JSON Pointer `/definitions/Order`, đồng thời ghi lại nơi tham chiếu từ tài liệu cha.

### 8.1. Giữ cả nơi định nghĩa và nơi sử dụng

Thông báo tốt có thể có:

```text
Type mismatch in referenced definition
  definition: common/order.schema.yml#/definitions/Order/amount
  referenced from: api/create-order.yml#/requestBody/schema
  expected: Decimal
  actual: String
```

Vị trí định nghĩa giúp sửa nội dung gốc. Vị trí tham chiếu giúp hiểu vì sao definition đó tham gia vào đặc tả hiện tại.

### 8.2. URI resolution và revision

Reference tương đối phải được giải quyết theo base URI của tài liệu chứa reference, không theo working directory ngẫu nhiên của process. Nếu reference có thể tải từ mạng, cần xác định version hoặc digest để cùng một đặc tả không âm thầm trỏ tới nội dung khác ở lần build sau.

### 8.3. Chu trình và reference lỗi

Nếu A import B, B import C và C quay lại A, compiler cần báo chu trình với chuỗi reference và vị trí từng cạnh. Nếu file không tồn tại hoặc digest không khớp, diagnostic phải chỉ ra reference gây lỗi và base URI dùng để resolve.

## 9. Macro expansion và template instantiation

Macro giúp tái sử dụng một đặc tả mẫu. Khi mở rộng macro, node con có thể đến từ hai nơi:

1. Vị trí gọi macro trong tài liệu cha.
2. Vị trí định nghĩa macro trong thư viện.

Ví dụ:

```text
rule owner-can-update(resource) {
  subject.id == resource.ownerId
}

policy order-access {
  allow owner-can-update(order)
}
```

Nếu `order` không có trường `ownerId`, lỗi có thể được trình bày tại `order` trong lời gọi, tại `resource.ownerId` trong macro definition, hoặc cả hai. Người viết cần biết lỗi đến từ đối số truyền vào hay từ macro không tương thích với kiểu resource.

### 9.1. Expansion stack

Khi macro lồng nhau, giữ expansion stack:

```text
policy order-access
  -> macro owner-can-update(order)
      -> macro require-owner(resource)
          -> expression resource.ownerId
```

Diagnostic có thể chỉ ra vị trí lỗi sâu nhất và các frame gọi macro phía trên, tương tự stack trace nhưng ở cấp đặc tả.

### 9.2. Tham số macro cũng có origin

Giá trị đối số được thay vào template phải giữ origin của nơi truyền đối số. Nếu macro dùng `amountLimit` và giá trị đến từ `finance-policy.yml`, lỗi không nên chỉ trỏ đến template chung.

## 10. Merge, override và xung đột giữa nhiều nguồn

Composition thường có quy tắc merge hoặc override. Ví dụ một policy cơ sở đặt timeout 5 giây, policy theo môi trường ghi đè thành 2 giây. Khi giá trị cuối không hợp lệ, hệ thống cần biết giá trị nào thắng và nguồn nào đã cung cấp nó.

Một merged field có thể lưu:

```text
effectiveValue: 2s
selectedOrigin: production-policy.yml#/timeout
overriddenOrigins:
  - base-policy.yml#/timeout
mergeRule: last-wins-by-priority
```

### 10.1. Last-wins không nên xóa lịch sử nguồn

Quy tắc last-wins có thể tạo ra một giá trị cuối duy nhất, nhưng diagnostic vẫn có thể cần hiển thị giá trị bị ghi đè. Nếu người dùng hỏi tại sao timeout là 2 giây, cần biết nguồn nào đã ghi đè mặc định 5 giây.

### 10.2. Conflict cần chỉ ra cả hai phía

Nếu hai đặc tả cùng khai báo một field không được override, lỗi nên nêu cả hai vị trí:

```text
Conflicting definition for retry.maxAttempts
  first defined at: base.yml#/retry/maxAttempts
  conflicting definition at: service.yml#/retry/maxAttempts
  merge policy: duplicate values are forbidden
```

Chỉ báo vị trí thứ hai khiến người dùng phải tự tìm khai báo đầu tiên; chỉ báo vị trí đầu tiên lại che mất nơi gây xung đột. Hai origin liên quan là thông tin tối thiểu.

## 11. Generated child specifications và nguồn gốc của node tự sinh

Một compiler có thể biến một đặc tả cha thành nhiều đặc tả con cho executor khác nhau. Ví dụ một policy tổng hợp được tách thành:

- Predicate kiểm tra tenant.
- Predicate kiểm tra role.
- Predicate kiểm tra ownership.
- Constraint kiểm tra trạng thái đơn hàng.
- Query hoặc plan thực thi.

Các file hoặc node con có thể không tồn tại trong source repository. Nếu diagnostic chỉ ghi `generated/child-3.yml:18`, người dùng không có file đó để mở.

### 11.1. Gắn origin ngay lúc sinh

Generator nên nhận origin từ node cha và gắn vào mọi node con được tạo. Không nên cố tái dựng nguồn sau khi đã sinh output bằng cách so sánh chuỗi hoặc tìm đoạn text giống nhau; cách đó dễ sai khi có nội dung trùng hoặc format thay đổi.

### 11.2. Generated node có thể có nhiều nguyên nhân

Một node con có thể được sinh bởi:

- Cấu hình mặc định của compiler.
- Một macro call.
- Một rule import.
- Một override.
- Một option của executor.

Nếu node gây lỗi, diagnostic nên nêu nguồn authoring gần nhất và lý do node được tạo. Node do default compiler sinh có thể trỏ tới tài liệu cấu hình hoặc mô tả default, thay vì giả vờ rằng nó nằm trong file người dùng.

### 11.3. Tách generated artifact khỏi provenance metadata

Có thể lưu origin metadata trong sidecar file, embedded annotation hoặc bảng trong memory. Cách chọn phụ thuộc output có cần được truyền qua process, cache hoặc remote executor không. Nếu artifact được cache, provenance metadata tương ứng cũng cần được version hóa và lưu cùng artifact hoặc được tái tạo chắc chắn.

## 12. Diagnostic cần giữ cả vị trí con và vị trí nguồn

Một diagnostic tốt không chỉ chứa một chuỗi thông báo. Nó nên là cấu trúc có thể hiển thị ở IDE, CLI, API hoặc log.

Ví dụ:

```json
{
  "code": "TYPE_MISMATCH",
  "message": "Expected Decimal but found String",
  "severity": "error",
  "primary": {
    "sourceUri": "workspace://policies/order-access.yml",
    "path": "/rules/1/with/amount-limit",
    "range": {"start": {"line": 14, "column": 22}}
  },
  "related": [
    {
      "label": "Expanded by this rule template",
      "sourceUri": "workspace://templates/finance-approval.yml",
      "path": "/parameters/amount-limit"
    }
  ],
  "generatedNode": "child-spec:rule-82/condition-4",
  "transformStack": ["resolve-import", "instantiate-template", "type-check"]
}
```

Diagnostic nên có:

- Mã lỗi ổn định để máy có thể xử lý.
- Thông điệp dành cho người dùng.
- Mức độ severity.
- Primary location.
- Related locations và nhãn giải thích quan hệ.
- Generated node hoặc execution node nếu hữu ích.
- Transform/import/expansion stack.
- Expected/actual khi lỗi liên quan kiểu hoặc capability.

### 12.1. Chọn primary location

Primary location nên là nơi người dùng có khả năng sửa nguyên nhân trực tiếp nhất. Với lỗi đối số macro, đó có thể là lời gọi macro; với lỗi template, đó có thể là định nghĩa template; với xung đột merge, có thể chọn vị trí ghi đè và đính kèm vị trí ban đầu.

Không có quy tắc duy nhất cho mọi lỗi. Quan trọng là related locations giữ đủ nguồn còn lại và thông điệp giải thích vì sao chúng liên quan.

### 12.2. Phân biệt lỗi nguồn với lỗi phát sinh trong executor

Một runtime error như timeout hoặc connection failure có thể xảy ra khi thực thi node được sinh từ một source range. Diagnostic nên ghi cả vị trí nguồn và runtime context, nhưng không nên nói rằng người viết đặc tả chắc chắn gây ra sự cố hạ tầng.

## 13. Truy vết lỗi qua nhiều giai đoạn compiler/executor

Đặc tả có thể đi qua nhiều giai đoạn:

```mermaid
flowchart TD
    A[Source documents] --> B[Parse]
    B --> C[Resolve imports]
    C --> D[Compose and merge]
    D --> E[Expand macros]
    E --> F[Type and semantic check]
    F --> G[Lower to child specs]
    G --> H[Plan]
    H --> I[Execute]
    I --> J[Runtime diagnostic]
    J --> K[Map through provenance chain]
    K --> L[Original source location + related origins]
```

Mỗi giai đoạn có thể tạo diagnostic. Parser thường có range trực tiếp; resolver có URI và reference edge; composer có nhiều origin; macro expander có expansion stack; planner có node mapping; runtime cần correlation ID và mapping từ execution node về plan node.

Nếu một giai đoạn thay node mà không cập nhật provenance, chuỗi truy vết bị đứt ở đúng nơi cần nhất.

## 14. Truy vết lỗi runtime trong hệ thống phân tán

Một đặc tả con có thể được gửi đến worker hoặc service khác để thực thi. Khi lỗi quay về, response cần mang định danh đủ để phía gọi tra provenance:

- `specificationId` và revision.
- `childSpecId` hoặc execution node ID.
- `planId` hoặc operation ID.
- `diagnosticCode` và structured details.
- `traceId`/`spanId` nếu cần liên kết distributed trace.

Không nhất thiết gửi toàn bộ source text trong message runtime. Có thể gửi source ID, revision và node ID rồi tra metadata ở registry có kiểm soát. Điều này giảm payload và tránh phát tán nội dung đặc tả nhạy cảm.

### 14.1. Revision phải khớp với artifact đang chạy

Nếu child spec được tạo từ revision A nhưng registry hiện đã cập nhật lên revision B, tra vị trí theo dòng của B có thể dẫn tới nội dung sai. Artifact, provenance map và revision cần được gắn với nhau bằng content digest hoặc build ID.

### 14.2. Retry và duplicate diagnostic

Một execution có thể retry nhiều lần và phát cùng lỗi. Hệ thống nên gắn operation ID, attempt number và execution node ID để phân biệt lỗi lặp của cùng một lần chạy với nhiều lần chạy độc lập.

## 15. Truyền provenance qua cache và build artifact

Nếu compiler cache kết quả composition, provenance map phải được xem là một phần của output có liên quan. Một cache hit chỉ khôi phục child spec mà không khôi phục mapping nguồn sẽ tạo lỗi không thể truy vết.

Cache key nên phản ánh:

- Nội dung và revision của mọi source document.
- Phiên bản grammar và semantic rules.
- Phiên bản macro/template và extension.
- Cấu hình composition và transform.
- Phiên bản compiler nếu ảnh hưởng node mapping.

Artifact có thể gồm cặp:

```text
compiled-child-spec.bin
compiled-child-spec.provenance.json
```

Hai file phải cùng revision/cache key. Không được ghép artifact mới với source map cũ hoặc ngược lại.

## 16. Stable node ID và truy vết qua chỉnh sửa

Line/column thay đổi khi người dùng chèn dòng hoặc format tài liệu. Stable node ID có thể giúp giữ liên hệ giữa các revision nếu hệ thống có cách xác định node tương ứng.

Một node ID có thể được tạo từ:

- ID do authoring tool cấp.
- ID khai báo tường minh trong DSL.
- ID dựa trên cấu trúc và parent path.
- Fingerprint từ nội dung và ngữ cảnh.

Không có chiến lược nào hoàn hảo. ID dựa trên dòng sẽ đổi khi chèn dòng; ID dựa trên nội dung có thể đổi khi format hoặc rename; ID dựa trên vị trí cấu trúc có thể đổi khi reorder. Hãy xác định stable nghĩa là ổn định qua loại chỉnh sửa nào.

Nếu không thể giữ ID, diagnostic vẫn phải gắn với revision cũ và hiển thị nguồn snapshot tương ứng. Không được âm thầm chuyển một lỗi cũ sang node mới chỉ vì nó có cùng dòng hoặc tên.

## 17. Nhiều nguồn cùng đóng góp: conflict và ambiguity

Một biểu thức sau composition có thể được tạo từ nhiều policy hoặc schema. Khi có ambiguity, diagnostic cần giải thích tập nguồn liên quan.

Ví dụ hai schema cùng định nghĩa `Customer.status` với enum khác nhau. Một compiler có thể:

- Báo conflict với hai definition.
- Áp dụng merge rule đã khai báo.
- Chọn một definition theo precedence và ghi nhận definition bị override.

Không nên chọn tùy tiện theo thứ tự file hệ thống hoặc thứ tự scan thư mục. Nếu precedence là một phần của semantics, phải khai báo và giữ lại trong provenance.

### 17.1. Nguồn trực tiếp và nguồn gián tiếp

Diagnostic có thể phân loại:

- Primary origin: node khai báo trực tiếp giá trị gây lỗi.
- Contributing origin: node khác tham gia tạo kết quả.
- Overridden origin: nguồn đã bị ghi đè.
- Transform origin: quy tắc hoặc macro tạo node.
- Generated origin: compiler sinh mặc định.

Phân loại giúp giao diện không hiển thị một danh sách file dài không có ý nghĩa.

## 18. Hiệu năng và kích thước của provenance metadata

Giữ đầy đủ nguồn gốc làm tăng bộ nhớ và kích thước artifact. Có thể tối ưu mà vẫn bảo toàn khả năng truy vết:

- Dùng source table để mỗi tài liệu chỉ lưu một lần.
- Dùng integer index tham chiếu origin thay vì copy URI/range vào mọi node.
- Intern string và transform ID lặp lại.
- Nén range liền kề khi có thể chứng minh cùng nguồn.
- Dùng side table hoặc source map ngoài AST nếu không cần truy cập liên tục.
- Tạo mapping chi tiết theo mức diagnostic cần thiết.
- Giữ revision/digest thay vì nhúng toàn bộ source text.
- Lazy-load nội dung nguồn khi người dùng mở diagnostic.

Không nên loại bỏ provenance chỉ để giảm vài byte nếu runtime cần nó để giải thích lỗi. Có thể đặt chính sách retention theo vòng đời artifact: source map phải tồn tại ít nhất lâu bằng thời gian artifact có thể chạy hoặc được điều tra.

## 19. Bảo mật và quyền truy cập khi hiển thị nguồn

Provenance có thể chứa đường dẫn nội bộ, tên tenant, tên policy hoặc vị trí trong cấu hình bí mật. Diagnostic cần tôn trọng quyền đọc source.

Các nguyên tắc:

- Không trả đường dẫn filesystem tuyệt đối cho caller không có quyền.
- Dùng URI logic hoặc source ID đã được kiểm soát.
- Kiểm tra authorization trước khi mở source range.
- Che secret và giá trị nhạy cảm trong thông điệp lỗi.
- Không gửi toàn bộ source text qua event hoặc log nếu không cần.
- Giới hạn truy cập vào provenance registry và audit việc đọc dữ liệu nhạy cảm.

Một người dùng có thể được phép biết policy nào từ chối request nhưng không được phép đọc nội dung rule nội bộ. Hệ thống có thể hiển thị mã policy và vị trí logic đã được cấp quyền, đồng thời ẩn source text.

## 20. Kiểm thử source provenance

Provenance phải được kiểm thử như một phần của compiler output, không chỉ kiểm tra nội dung lỗi bằng chuỗi.

Có thể duy trì một **provenance conformance suite** dùng chung cho mọi compiler backend hoặc executor adapter. Mỗi implementation nhận cùng fixture composition và phải trả về diagnostic có source ID, revision, primary range và related origins tương đương theo hợp đồng. Suite này giúp phát hiện một backend mới vô tình bỏ mapping mà các backend khác vẫn giữ.

Các nhóm test nên có:

1. **Parse mapping:** token và AST node trỏ đúng dòng/cột nguồn.
2. **Import mapping:** lỗi trong tài liệu được tham chiếu trỏ về file định nghĩa và nơi reference.
3. **Macro mapping:** lỗi trong node mở rộng giữ cả macro definition và call site.
4. **Merge mapping:** conflict hiển thị hai hoặc nhiều origin.
5. **Transform mapping:** sau normalize/lower/optimize, node vẫn truy ngược được.
6. **Generated node:** lỗi ở node compiler sinh chỉ ra nguyên nhân authoring hoặc default tương ứng.
7. **Revision mapping:** diagnostic cũ mở đúng snapshot đã biên dịch.
8. **Unicode/range:** vị trí đúng với tiếng Việt, emoji, CRLF và UTF-8.
9. **Cache round-trip:** cache hit khôi phục đúng child artifact và provenance map.
10. **Distributed runtime:** lỗi từ worker trả đúng spec ID, revision và node ID.
11. **Security:** caller không có quyền không đọc được source nhạy cảm.
12. **Property-based:** sinh nhiều chuỗi transform và xác minh mọi node có origin hoặc được đánh dấu generated rõ ràng.

### 20.1. Golden diagnostic

Có thể lưu fixture gồm source documents, composition graph, lỗi mong đợi và structured diagnostic. So sánh code, primary range, related locations và transform stack. Không nên chỉ so sánh nguyên văn message vì nội dung có thể được cải thiện hoặc bản địa hóa.

### 20.2. Kiểm tra không làm mất origin

Một invariant hữu ích cho compiler pipeline:

```text
For every executable node:
  origins is not empty
  OR generatedReason is present
```

Điều kiện này không áp dụng máy móc cho mọi node nội bộ, nhưng giúp phát hiện node thực thi không có nguồn giải thích. Với node tổng hợp, `generatedReason` phải trỏ về transform hoặc các node đầu vào đã tạo ra nó.

## 21. Ví dụ truy vết một lỗi qua nhiều đặc tả con

Giả sử:

- `service-policy.yml` gọi macro `require-owner(order)`.
- `common/ownership.rule` định nghĩa macro.
- Macro được mở rộng thành `order.ownerId == subject.id`.
- Type checker phát hiện `ownerId` không tồn tại trong schema `Order`.

Một diagnostic tốt có thể là:

```text
TYPE_UNKNOWN_FIELD: Field 'ownerId' does not exist on type Order

Primary location:
  service-policy.yml:12:28
  argument 'order' passed to require-owner(order)

Related location:
  common/ownership.rule:4:20
  macro accesses resource.ownerId here

Schema origin:
  schemas/order.yml#/properties

Expansion path:
  service-policy.yml
    -> require-owner(order)
    -> ownership.rule:4
    -> generated predicate #child-18

Revision:
  service-policy: sha256:...
  ownership.rule: sha256:...
  order schema: sha256:...
```

Thông báo cho biết lỗi xuất hiện trong macro, đối số được truyền từ policy nào và schema nào xác định kiểu `Order`. Người viết có thể quyết định sửa tên field trong macro, sửa schema hoặc truyền một resource type khác.

## 22. Checklist giữ provenance khi composition

1. Mỗi source document có ID, URI và revision ổn định chưa?
2. Parser có lưu range với quy ước byte/column rõ ràng không?
3. Node AST có origin trực tiếp hoặc stable node ID không?
4. Import/reference có giữ cả definition location và call/reference location không?
5. Macro expansion có giữ expansion stack và origin của tham số không?
6. Merge/override có lưu selected origin và các origin bị ghi đè không?
7. Node tạo từ nhiều nguồn có OriginSet thay vì một vị trí tùy tiện không?
8. Mỗi transform có propagate hoặc cập nhật source map không?
9. Generated node có generated reason và contributing origins không?
10. Source map có gắn với đúng compiler version, artifact và revision không?
11. Runtime diagnostic có thể ánh xạ execution node về plan node và source node không?
12. Cache có lưu/khôi phục provenance metadata cùng artifact không?
13. Distributed worker có trả spec revision, child node ID và diagnostic code không?
14. Diagnostic có primary location, related locations và transform stack rõ không?
15. Quy ước Unicode, line/column và range đã được kiểm thử không?
16. Provenance có được bảo vệ theo quyền đọc source và chính sách che secret không?
17. Có golden, property-based, cache và runtime tests để phát hiện mất origin không?

Khi một đặc tả được hợp thành từ nhiều nguồn, lỗi ở node con phải có đường truy ngược đến nơi người dùng khai báo nguyên nhân. Source ID và revision xác định đúng snapshot; range và path chỉ ra vị trí; composition graph giữ quan hệ import, macro, merge và transform; source map đưa node đã biến đổi về node nguồn; structured diagnostic trình bày vị trí chính cùng các nguồn liên quan. Giữ provenance xuyên suốt pipeline giúp executor vừa tối ưu và sinh đặc tả con, vừa duy trì khả năng giải thích và sửa lỗi ở cấp đặc tả gốc.
