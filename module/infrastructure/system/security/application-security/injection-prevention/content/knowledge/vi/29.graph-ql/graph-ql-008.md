# Custom scalar validation: Kiểm soát giá trị GraphQL tại ranh giới input và resolver

## 1. Custom scalar validation là gì?

Trong GraphQL, **custom scalar** là kiểu dữ liệu đơn do ứng dụng định nghĩa ngoài các scalar chuẩn `String`, `Int`, `Float`, `Boolean` và `ID`. Ví dụ gồm `DateTime`, `UUID`, `EmailAddress`, `URL`, `Decimal` hoặc một định danh có ngữ pháp riêng như `SafeDocumentId`.

Một schema minh họa:

```graphql
scalar SafeDocumentId

type Document {
  id: SafeDocumentId!
  title: String!
}

type Query {
  document(id: SafeDocumentId!): Document
}
```

GraphQL server yêu cầu đối số `id` tuân hợp đồng scalar trước khi đưa giá trị vào resolver. Tuy nhiên, **scalar validation không phải sanitizer cho mọi ngôn ngữ phía sau**. Nó không tự cấp quyền đọc file, không thay SQL parameterization, không ngăn SSRF nếu URL được backend fetch, và không bảo vệ HTML nếu client đưa text vào DOM nguy hiểm.

Bài thuộc chương **GraphQL** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module tìm hiểu injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi, bao quát SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Với custom scalar, ranh giới chính là **GraphQL value coercion**; resolver và những sinks tiếp theo có ranh giới an toàn riêng.

### Mục tiêu học tập

Sau bài, người đọc có thể:

1. Phân biệt scalar, enum, input object, document validation và business authorization.
2. Giải thích `parseValue`, `parseLiteral` và `serialize`.
3. Đảm bảo variables và inline literals tuân cùng hợp đồng kiểu/giá trị.
4. Viết một custom scalar thuần, fail-closed, có giới hạn độ dài và canonical form.
5. Nhận diện những trường hợp scalar không phải nơi thích hợp để làm resource lookup hoặc network I/O.
6. Kiểm soát URL, DateTime, ID, decimal và JSON scalar theo domain semantics.
7. Hiểu vì sao GraphQL variables không thay prepared SQL hoặc NoSQL typed query.
8. Test input/output coercion, Unicode, nullability, list/default và quyền tài nguyên.
9. Giới hạn ReDoS, query complexity, aliases, pagination và input size.
10. Review scalar trong bối cảnh gateway, schema stitching, queue/worker và version upgrades.

## 2. GraphQL type system có những ranh giới nào?

Một request dùng GraphQL variables:

```json
{
  "query": "query Read($id: SafeDocumentId!) { document(id: $id) { title } }",
  "variables": {"id": "DOC_42"}
}
```

Một request có thể qua các bước:

1. HTTP adapter giới hạn body bytes, giải mã JSON envelope.
2. GraphQL parser tạo AST của document.
3. GraphQL validator kiểm tra schema, tên field, argument và type compatibility.
4. Input coercion gọi custom scalar hoặc thực hiện coercion wrapper/input object.
5. Resolver nhận đối số được coerce.
6. Service kiểm tra principal, action, resource, tenant và nghiệp vụ.
7. Downstream dùng SQL/NoSQL/HTTP/filesystem APIs đúng ngữ cảnh.
8. GraphQL serialize output (custom scalar có `serialize`).
9. Adapter trả JSON data/errors.

| Lớp | Câu hỏi được trả lời | Điều không được bảo đảm |
| --- | --- | --- |
| Document parser | GraphQL source có đúng cú pháp? | Input có quyền truy cập tài liệu không? |
| Schema validation | Field/argument/type có tồn tại và tương thích? | SQL/URL/path phía sau an toàn không? |
| Scalar coercion | Giá trị có đúng grammar/type của scalar? | Chủ sở hữu, role, tenant và side effects |
| Resolver/service | Hành động nghiệp vụ có hợp lệ và được phép? | Phải thực thi kiểm tra trong code |
| Database/network/file sink | Cách parser downstream xử lý input? | Cần parameter/builder/ACL riêng |
| Output serialization | Kiểu dữ liệu trả về có đúng schema? | Không thay HTML/DOM escaping |
| Query cost controls | Request có trong resource budget? | Không thay validation/authorization |

```mermaid
flowchart TD
    A["Query document + JSON variables"] --> B["Parse + document validation"]
    B --> C{"Input được cung cấp thế nào?"}
    C -->|"Variable"| D["Custom scalar parseValue"]
    C -->|"Inline literal"| E["Custom scalar parseLiteral"]
    D --> F["Resolver receives coerced value"]
    E --> F
    F --> G["Authorization + business validation"]
    G --> H["Typed/parameterized downstream calls"]
    H --> I["Custom scalar serialize"]
    I --> J["GraphQL JSON response"]
    K["Body/complexity/rate limits"] --- B
    K --- F
```

**Một giá trị đã qua scalar vẫn là dữ liệu từ nguồn chưa tin cậy.** Resolver không được coi nó là chuỗi SQL, shell, HTML hoặc filesystem đã an toàn.

## 3. Ba phương thức của custom scalar

Với GraphQL.js, `GraphQLScalarType` thường khai báo:

| Hàm | Dữ liệu đến từ đâu? | Nhiệm vụ |
| --- | --- | --- |
| `parseValue` | Runtime value trong GraphQL variables | Kiểm tra kiểu và domain contract |
| `parseLiteral` | AST node của inline literal trong document | Kiểm tra AST `Kind` và domain contract |
| `serialize` | Value do resolver trả về | Xuất representation đúng hợp đồng |

**Variables:**

```graphql
query Read($id: SafeDocumentId!) {
  document(id: $id) {
    title
  }
}
```

```json
{"id": "DOC_42"}
```

**Inline literal:**

```graphql
{
  document(id: "DOC_42") {
    title
  }
}
```

Hai cách truyền này phải được chấp nhận hoặc từ chối **nhất quán**. Một ứng dụng chỉ kiểm tra `parseValue` nhưng để `parseLiteral` nhận mọi AST kind có thể có hành vi khác nhau giữa variable và literal.

### 3.1. Vì sao cần kiểm tra AST Kind?

Một query:

```graphql
{
  document(id: 42) {
    title
  }
}
```

chứa GraphQL `IntValue`, không phải `StringValue`. Một string-only scalar phải từ chối, không được lấy `ast.value` rồi ép sang string chỉ vì nó trông giống ID.

### 3.2. Scalar nên thuần, không có side effects

GraphQL implementations có thể gọi `parseLiteral` khi validation hoặc execution; không giả định nó chỉ chạy đúng một lần. Scalar nên:
- Không gửi email, query DB hoặc fetch URL.
- Không thay đổi global mutable state.
- Không kiểm tra resource authorization theo principal ở đây.
- Không chạy regex tốn CPU trên input không giới hạn.
- Trả cùng kết quả đối với cùng giá trị và cùng policy.
- Từ chối sai format bằng lỗi rõ, không âm thầm sửa dữ liệu.

### 3.3. `serialize` không phải formatter tùy tiện

Nếu resolver trả number cho scalar có contract string-only, `serialize` phải phát hiện thay vì tự gọi `String(number)`. Nó giúp phát hiện backend sai kiểu và tránh vô tình mất số 0 đầu của ID.

Output `serialize` lỗi có thể tạo GraphQL `errors`, null propagation và partial data theo `NonNull` semantics. Giám sát loại lỗi này như **server-side contract violation**.

## 4. Định nghĩa hợp đồng `SafeDocumentId`

Để review được chính xác, ta định nghĩa:

- Chỉ nhận/trả **string**.
- Dài từ **1 đến 64 ký tự**.
- Chỉ chứa ASCII chữ `A–Z`, `a–z`, số `0–9`, dấu gạch ngang `-` và gạch dưới `_`.
- Không chứa CR/LF/NUL, slash, backslash, dấu chấm, khoảng trắng hay Unicode ngoài tập.
- Không trim, lowercase hay percent-decode ngầm.
- Không ép number hoặc object thành string.
- Không kiểm tra file tồn tại, DB row hay ownership trong scalar.
- Sai format thì từ chối, không cắt ngắn.

Một số ví dụ:

| Input | Kỳ vọng | Lý do |
| --- | --- | --- |
| `DOC_42` | Chấp nhận | Đúng grammar |
| `RPT-2026` | Chấp nhận | Đúng grammar |
| `../private` | Từ chối | Dấu chấm và slash |
| `DOC/42` | Từ chối | Slash |
| `DOC%2F42` | Từ chối | Percent không nằm trong grammar |
| `DOC 42` | Từ chối | Whitespace |
| `DOC\n42` | Từ chối | Line break |
| `42` (number) | Từ chối | Sai kiểu |
| `DÒC` | Từ chối | Ngoài ASCII |
| Chuỗi dài hơn 64 | Từ chối | Vượt length |

Đây là domain ID giả định. Với tên người, tiêu đề, URL hoặc email, không nên dùng cùng một grammar chỉ vì nó dễ kiểm soát.

## 5. GraphQL.js: triển khai scalar chuẩn có ba đường coercion

```javascript
import {
  GraphQLScalarType,
  GraphQLError,
  Kind,
} from "graphql";

// Lấy prefix hợp lệ và so sánh với toàn bộ string để bảo đảm
// match thực sự kết thúc tại cuối input, kể cả có newline cuối.
const ID_PREFIX = /^[A-Za-z0-9_-]{1,64}/u;

export function coerceSafeDocumentId(value) {
  if (typeof value !== "string") {
    throw new TypeError("SafeDocumentId must be a string");
  }

  const match = ID_PREFIX.exec(value);
  if (match === null || match[0] !== value) {
    throw new TypeError("Invalid SafeDocumentId");
  }

  return value;
}

export const SafeDocumentId = new GraphQLScalarType({
  name: "SafeDocumentId",
  description: "ASCII document ID, 1-64 characters",

  serialize(value) {
    return coerceSafeDocumentId(value);
  },

  parseValue(value) {
    return coerceSafeDocumentId(value);
  },

  parseLiteral(ast) {
    if (ast.kind !== Kind.STRING) {
      throw new GraphQLError(
        "SafeDocumentId requires a string literal",
        { nodes: ast }
      );
    }
    return coerceSafeDocumentId(ast.value);
  },
});
```

Các điểm quan trọng:

1. `typeof` từ chối number/object/array/null thay vì ép kiểu.
2. Regex đơn giản và có length bound.
3. So sánh `match[0] !== value` để xác nhận **toàn chuỗi**. Một vài engine cho phép anchor kết thúc nhận vị trí ngay trước final newline; không được coi một regex trông như full match là bằng chứng đủ.
4. `Kind.STRING` từ chối numeric/enum/object literals.
5. `parseValue` và `parseLiteral` dùng **cùng một policy**.
6. `serialize` cũng giữ đúng kiểu output.
7. Không có file/network/database I/O.
8. Lỗi không đưa raw input ra response.

Ví dụ dùng GraphQL.js hiện đại (chẳng hạn v16); chữ ký `GraphQLError` thay đổi theo version, nên kiểm tra framework thực tế khi triển khai.

## 6. Gắn scalar vào schema thực thi

Một object scalar chưa đủ; phải gắn vào schema và kiểm tra resolver nhận giá trị sau coercion.

```javascript
import {
  GraphQLSchema,
  GraphQLObjectType,
  GraphQLNonNull,
  GraphQLString,
} from "graphql";
import { SafeDocumentId } from "./safe-document-id.mjs";

export const schema = new GraphQLSchema({
  query: new GraphQLObjectType({
    name: "Query",
    fields: {
      documentTitle: {
        type: GraphQLString,
        args: {
          id: { type: new GraphQLNonNull(SafeDocumentId) },
        },
        async resolve(_source, { id }, context) {
          await context.requireDocumentRead(id);
          const record = await context.documents.getById(id);
          return record?.title ?? null;
        },
      },
    },
  }),
});
```

`requireDocumentRead` và `getById` là abstractions minh họa. Trong sản phẩm thật:
- Principal lấy từ session/token đáng tin.
- Quyền được kiểm tra theo **subject/action/resource/tenant**.
- Truy vấn DB có parameter binding và tenant scope.
- Không xem scalar ID hợp lệ như proof user sở hữu resource.
- Nested resolvers, DataLoader và cache cần quyền riêng khi trả dữ liệu nhạy cảm.

## 7. GraphQL variables không thay SQL parameterization

Một GraphQL client không nên nối text user vào query source:

```javascript
// KHÔNG NÊN: dữ liệu user trở thành GraphQL syntax.
const query =
  'query { search(term: "' + userTerm + '") { id } }';
```

Thay vào đó, tách query cố định và variables:

```javascript
const query =
  "query Search($term: String!) { search(term: $term) { id } }";

const variables = { term: userTerm };
const result = await graphqlClient.request(query, variables);
```

**Variables bảo vệ GraphQL syntax**, không thay SQL prepared statements. Ở resolver:

```javascript
// KHÔNG NÊN:
const sql = "SELECT * FROM documents WHERE id = '" + id + "'";

// NÊN: DB driver parameter binding theo cú pháp của driver.
const result = await db.query(
  "SELECT id, title FROM documents WHERE id = ?",
  [id]
);
```

Các parser nằm ở **hai ranh giới khác nhau**. GraphQL variable string được nhập đúng kiểu vẫn có thể là giá trị không đáng tin trong SQL, NoSQL, OS shell, XPath, template hoặc một URL fetch.

## 8. Scalar input và business authorization là hai việc khác nhau

Một request:

```graphql
query {
  documentTitle(id: "DOC_42")
}
```

có ID đúng grammar nhưng tài liệu có thể thuộc tenant khác. Nếu resolver không kiểm tra quyền, đó là **BOLA/IDOR**, không phải lỗi validator scalar.

Ví dụ service:

```javascript
async function getReadableDocument(principal, id) {
  const resource = await repository.findById(id);

  if (!resource || !policy.canRead(principal, resource)) {
    throw new AccessDeniedError();
  }

  return resource;
}
```

`policy`, `repository` và `AccessDeniedError` là interfaces minh họa; production cần xác minh account, tenant, role, resource ownership, trạng thái chia sẻ và action. Tùy security policy, có thể không tiết lộ khác biệt giữa file không tồn tại và file không được phép.

**Scalar chỉ biết format, không biết danh tính và quyền của người gọi.** Đừng thực hiện resource lookup trong `parseLiteral` rồi cho rằng đã giải quyết authorization.

## 9. Nullability, list coercion và defaults

GraphQL wrapper types làm việc cùng scalar:

```graphql
type Query {
  optional(id: SafeDocumentId): Document
  required(id: SafeDocumentId!): Document
  many(ids: [SafeDocumentId!]!): [Document!]!
}
```

- `SafeDocumentId!` từ chối null/missing theo `NonNull` semantics.
- `SafeDocumentId` có thể nhận null thông qua wrapper coercion, không nhất thiết scalar `parseValue(null)` được gọi.
- Với GraphQL input list, một single non-list value có thể được coerce thành list một phần tử theo specification trong trường hợp tương ứng.
- Scalar kiểm tra từng phần tử, **không biết tổng list length hoặc tổng số DB queries**.
- Default argument/input field values cũng phải đúng type contract; test omitted/null/default/provided riêng.

Nếu client bắt buộc truyền JSON array theo transport contract hoặc batch ID không quá 50 phần tử, hãy kiểm tra **ở boundary thích hợp hoặc resolver/service**. Không giả định `[SafeDocumentId!]!` tự cưỡng chế mọi shape/size mong muốn.

## 10. Dùng enum hoặc input object khi phù hợp hơn scalar

Tập hữu hạn:

```graphql
enum Priority {
  LOW
  MEDIUM
  HIGH
}
```

Cấu trúc có nhiều thành phần:

```graphql
enum CurrencyCode {
  VND
  USD
  EUR
}

input MoneyInput {
  currency: CurrencyCode!
  minorUnits: BigIntString!
}
```

Những kiểu này có khả năng diễn đạt business API tốt hơn một scalar nhận chuỗi tự do như `"USD:12.30"` nếu ứng dụng cần kiểm tra từng thành phần.

GraphQL `Int` là signed 32-bit. Với số tiền lớn hoặc decimal cần độ chính xác tuyệt đối, không nên dựa vào `Float` hoặc JavaScript number rounding. Cần fixed-point/decimal policy và giới hạn range/precision rõ.

## 11. UUID, ID và canonical representation

Với UUID:

```text
550e8400-e29b-41d4-a716-446655440000
```

Scalar cần nêu rõ:
- Chỉ chấp nhận lowercase hay cho uppercase?
- Có cho `urn:uuid:` hoặc dấu ngoặc không?
- Có giới hạn UUID version không?
- Có normalize rồi trả canonical string không?
- Có giữ nguyên case để tránh identity mismatch không?
- Có giới hạn length và reject whitespace/control không?

Nếu dùng canonicalization, thực hiện **trước khi so sánh/lookup** một cách nhất quán, không âm thầm đổi ID của người dùng khi contract yêu cầu giữ nguyên.

`ID` built-in có input coercion khác một scalar custom string-only trong một số trường hợp. Nếu số 0 đầu là bắt buộc, đừng ép `"00123"` thành numeric `123`.

## 12. DateTime scalar: format khác calendar validity

Một timestamp:

```text
2026-11-30T10:15:00Z
```

có thể được parse thành một instant. Nhưng một regex mô tả `YYYY-MM-DDTHH:mm:ss` chưa chứng minh ngày tháng hợp lệ.

Hợp đồng cần quyết định:
- RFC 3339 hay ISO 8601 subset nào?
- Bắt buộc `Z`/offset hay cho local time?
- Có hỗ trợ fractional seconds/leap seconds?
- Giới hạn range thế nào?
- Có chuẩn hóa UTC hay giữ offset?
- Dùng milliseconds/microseconds/nanoseconds?
- Ngăn parsing lenient tự sửa invalid date?

Nên kiểm tra **string + size → strict date parser → calendar/offset validation → canonical output**. Ngay cả một thời điểm đúng format cũng chưa chứng minh request được phép thực hiện booking/refund trong khoảng đó — điều này thuộc business service.

## 13. URL scalar và SSRF

URL hợp lệ về cú pháp **không tự an toàn để backend fetch**. Một URL có thể trỏ loopback, private IP, host khác chính sách hoặc redirect đến network nội bộ.

Ví dụ policy hẹp:

```javascript
function parseApprovedDocsUrl(value) {
  if (
    typeof value !== "string" ||
    value.length === 0 ||
    value.length > 2048 ||
    /[\u0000-\u001F\u007F]/u.test(value)
  ) {
    throw new TypeError("Invalid URL");
  }

  let parsed;
  try {
    parsed = new URL(value);
  } catch {
    throw new TypeError("Invalid URL");
  }

  if (
    parsed.protocol !== "https:" ||
    parsed.origin !== "https://docs.example.com" ||
    parsed.username !== "" ||
    parsed.password !== ""
  ) {
    throw new TypeError("URL outside policy");
  }

  return parsed.href;
}
```

Đây là **allowed-origin URL value policy**, chưa phải SSRF protection hoàn chỉnh. Một HTTP consumer thực sự còn cần DNS/IP checks tại lúc connect, egress firewall, redirect policy, response limits, timeout và credential isolation.

Nếu API chỉ cần tài liệu nội bộ, **resource ID** thường là hợp đồng an toàn và ổn định hơn arbitrary URL.

## 14. EmailAddress scalar: đúng format không chứng minh quyền gửi

Một scalar `EmailAddress` có thể yêu cầu string, length bound, parser hợp lệ, Unicode/IDN policy và kiểm soát control chars. Nhưng:
- Nó không xác minh hộp thư tồn tại.
- Nó không chứng minh caller sở hữu email đó.
- Nó không cho phép gửi thông tin nhạy cảm đến địa chỉ tùy ý.
- Nó không thay anti-spam, recipient permission hay consent.
- Nó không tự mã hóa RFC 5322/MIME email headers.

Dùng email verification flow và recipient authorization ở **service layer**; dùng mailer APIs để tạo headers. Không nên dùng regex email phức tạp có ReDoS rồi coi đó là đủ.

## 15. Decimal scalar: precision và semantics

Một hợp đồng decimal string có thể nhận:

```text
"0.00"
"12.30"
"125000.50"
```

Nên quy định:
- Chỉ string; không ép số floating-point.
- Decimal separator cố định, không phụ thuộc locale.
- Số chữ số integer/fraction cố định hoặc có bound.
- Không exponent, whitespace hoặc dấu ngoài contract.
- Dùng decimal/fixed-point arithmetic.
- Min/max, currency units, rounding ở business layer.

Một value đúng format vẫn có thể vượt refund limit hoặc vi phạm điều kiện giao dịch. Scalar không tự phê duyệt action.

## 16. JSON scalar làm rộng trust boundary

Schema:

```graphql
scalar JSON

type Query {
  orders(filter: JSON): [Order!]!
}
```

Nếu resolver chuyển nguyên JSON object thành NoSQL filter:

```javascript
// KHÔNG NÊN: user input là raw database query object.
async function orders(_source, { filter }, context) {
  return context.db.collection("orders")
    .find(filter)
    .toArray();
}
```

thì client có thể quyết định query keys/operators ngoài business API, gây NoSQL operator injection, thiếu tenant scope hoặc heavy query.

Thay bằng typed filter:

```graphql
enum OrderStatus {
  NEW
  PAID
  SHIPPED
}

input OrderFilterInput {
  status: OrderStatus
  createdAfter: DateTime
}

type Query {
  orders(filter: OrderFilterInput, first: Int = 20): [Order!]!
}
```

Resolver chỉ tạo operator do server quyết định:

```javascript
async function orders(_source, { filter, first }, context) {
  await context.requirePermission("orders:list");

  if (!Number.isInteger(first) || first < 1 || first > 100) {
    throw new Error("Invalid pagination");
  }

  const criteria = {
    tenantId: context.authenticatedTenantId,
  };

  if (filter?.status) {
    criteria.status = filter.status;
  }
  if (filter?.createdAfter) {
    criteria.createdAt = { $gte: filter.createdAfter };
  }

  return context.orders.findAuthorized(criteria, first);
}
```

`$gte` là operator **server viết**, không phải key client tự cấp. `findAuthorized` còn cần kiểm tra resource scope trong repository.

Nếu thực sự cần `JSON` scalar cho extension metadata:
1. Đặt max bytes/depth/key count/array length.
2. Giới hạn key names và value types.
3. Validate object với schema ở service.
4. Không deep-merge dữ liệu vào privileged object.
5. Không truyền trực tiếp sang DB/shell/template/policy engine.
6. Áp tenant authorization và quota.
7. Test second-order use trong queue, cache và worker.

## 17. Unicode, decoding và canonicalization

Một scalar cần xác định **representation nào được chấp nhận**. Dữ liệu có thể qua JSON string decoding, GraphQL literal escape decoding, URL decoding ở một tầng khác, Unicode normalization hoặc DB driver conversion.

Ví dụ một scalar cho phép text `"DOC%2F42"`, nhưng service phía sau gọi `decodeURIComponent`, có thể tạo slash `/` và làm thay đổi ngữ nghĩa ở path/URL sink.

Phòng vệ:
- Không decode nhiều lần vô điều kiện.
- Chọn canonical form theo domain và tài liệu hóa.
- Validate **giá trị cuối trước khi dùng**.
- Không trim/lowercase untrusted IDs âm thầm.
- Với Unicode, quyết định normalization/case sensitivity và confusables.
- Test CR/LF, NUL, Unicode separators và percent-encoded representations.
- Sử dụng builder/parameterization ở downstream sink.

**GraphQL không mặc nhiên percent-decode mọi string variable thành URL/path.** Nếu một bước khác decode sau coercion, chính bước đó phải chịu trách nhiệm giữ contract.

## 18. ReDoS và tài nguyên trong scalar

Scalar có thể bị gọi nhiều lần trong validation/execution, trong input lists và qua nhiều aliases. Nếu sử dụng regex có nested repetitions mơ hồ hoặc parser quá nặng, request có thể tiêu tốn CPU bất thường.

Ví dụ một cấu trúc regex dễ cần review:

```regex
^(a+)+$
```

Với một số backtracking engines và input gần khớp nhưng thất bại, số phương án match có thể tăng nhanh. Không cần chạy thử input rất dài trên production.

Biện pháp:
- Dùng simple character class cho ID.
- Hạn length **trước regex**.
- Dùng parsers chuyên dụng cho URL/email/DateTime.
- Tránh side effects trong `parseLiteral`/`parseValue`.
- Hạn query document size, depth, field count, aliases và tổng query cost.
- Hạn list input, pagination và per-tenant request rate.
- Dùng timeout/worker isolation nếu cần xử lý regex user-controlled.
- Theo dõi p95/p99 và event loop delay khi dùng Node.js.

**Scalar tốt không thay hệ thống chống GraphQL DoS.**


## 19. GraphQL query complexity, aliases và batching

Ngay cả khi mọi scalar đều từ chối input sai format, client vẫn có thể gửi một document với nhiều selection sets, aliases, fragments, pagination lớn hoặc nhiều operations. Ví dụ:

```graphql
query {
  first: documentTitle(id: "DOC_1")
  second: documentTitle(id: "DOC_2")
  third: documentTitle(id: "DOC_3")
}
```

Ba aliases là bình thường. Nhưng **không giới hạn alias/field count và downstream cost** có thể dẫn tới resource exhaustion.

Cần có:
1. Giới hạn HTTP body bytes và GraphQL document size.
2. Query depth/complexity limit phù hợp schema.
3. Field/alias count và operation batching policy.
4. Pagination max, nesting/cyclic relationship budget.
5. Rate/concurrency limits theo principal/tenant.
6. Timeout, cancellation và DB query budgets.
7. Persisted operations hoặc allowlist documents khi phù hợp.
8. Monitoring request cost, latency, backend calls.
9. Không dùng tắt introspection làm thay thế authorization.
10. Chi phí tính trên nested resolvers, không chỉ số scalar input.

**Scalar validation là một lớp dữ liệu; query cost là một lớp availability khác.**

## 20. Error handling: fail-closed nhưng không lộ thông tin

Khi scalar reject dữ liệu, GraphQL server thường trả `errors` theo schema/execution contract. Cần phân biệt:

- **Input coercion error:** client truyền giá trị sai kiểu hoặc sai format.
- **Document validation error:** query không đúng schema.
- **Authorization error:** principal không có quyền thực hiện hành động.
- **Output serialization error:** resolver trả giá trị sai kiểu.
- **Downstream error:** database/network/service xử lý lỗi.

Không nên trả nguyên:
- Secret/token/PII trong arguments.
- Raw GraphQL variables chứa dữ liệu nhạy cảm.
- Database query kèm parameters riêng tư.
- Stack trace, filesystem path, internal service addresses.
- Mã nguồn hoặc object state.

Nên log tối thiểu: request/operation ID, scalar name, error code, size bucket, tenant/principal ID theo policy, latency và query cost. Một input bị reject không nhất thiết là tấn công; client cũ hoặc schema mismatch cũng tạo lỗi.

### 20.1. Partial `data` và `errors`

GraphQL response có thể chứa **`data` một phần** cùng `errors`, tùy `NonNull` propagation và field errors. HTTP 200 không tự chứng minh mọi field đã hoạt động đúng. Kiểm thử cần kiểm tra cấu trúc response và thông tin không được lộ khi authorization thất bại.

## 21. Python/graphql-core: triển khai `parse_value` và `parse_literal`

Trong Python, thư viện `graphql-core` có API `GraphQLScalarType` tương đương về nguyên lý nhưng thường dùng tên hàm snake_case.

```python
import re
from graphql import GraphQLError, GraphQLScalarType
from graphql.language.ast import StringValueNode

SAFE_ID = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")

def coerce_safe_document_id(value: object) -> str:
    if type(value) is not str:
        raise GraphQLError("SafeDocumentId requires a string")

    if SAFE_ID.fullmatch(value) is None:
        raise GraphQLError("Invalid SafeDocumentId")

    return value

def parse_safe_id_literal(node, _variables=None) -> str:
    if not isinstance(node, StringValueNode):
        raise GraphQLError(
            "SafeDocumentId requires string literal",
            nodes=[node],
        )

    return coerce_safe_document_id(node.value)

SafeDocumentId = GraphQLScalarType(
    name="SafeDocumentId",
    description="ASCII document identifier, 1-64 characters",
    serialize=coerce_safe_document_id,
    parse_value=coerce_safe_document_id,
    parse_literal=parse_safe_id_literal,
)
```

Ở đây:
- `re.fullmatch` kiểm tra toàn string, không bỏ qua trailing newline.
- Không dùng `str(value)` để ép number/object thành string.
- `StringValueNode` là yêu cầu cho inline literal.
- Input và output cùng contract.
- Không DB/network/file calls trong coercion.

Ví dụ dựa trên các API phổ biến của `graphql-core` 3; kiểm tra phiên bản và cách framework Graphene, Strawberry, Ariadne hoặc adapter khác đăng ký scalar.

### 21.1. Không dùng `str(value)` như một sanitizer

`str(None)` tạo `"None"`, `str(True)` tạo `"True"` và `str(123)` tạo `"123"`. Nếu API định nghĩa ID chỉ là string, việc ép âm thầm làm khác nghĩa và khó phát hiện client sai.

### 21.2. Kiểm tra loại lỗi

Trong production tests, nên assert `GraphQLError`/coercion exception tương ứng, không bắt `Exception` quá rộng. Một test đi qua GraphQL execution còn giúp xác minh scalar đã thực sự được schema wiring sử dụng.

## 22. Java/graphql-java: `Coercing` và thay đổi API theo phiên bản

Trong hệ sinh thái Java, `graphql-java` dùng `GraphQLScalarType` với implementation của `Coercing`. Ba ý nghĩa vẫn giống nhau:
- `serialize` cho output.
- `parseValue` cho variables.
- `parseLiteral` cho GraphQL AST literals.

**Lưu ý version:** chữ ký `Coercing` thay đổi theo phiên bản, có những tham số như `GraphQLContext`, `Locale` và `CoercedVariables`. Đừng copy một mẫu implementation ở phiên bản khác rồi bỏ qua phần truyền context/variables hoặc exception types.

Một helper kiểm tra data-only:

```java
// PSEUDOCODE helper; class exception dùng để minh họa.
String parseSafeDocumentId(Object value) {
    if (!(value instanceof String text)) {
        throw new InvalidScalarValue("Expected string");
    }

    if (text.length() == 0 || text.length() > 64) {
        throw new InvalidScalarValue("Invalid length");
    }

    for (int i = 0; i < text.length(); i++) {
        char c = text.charAt(i);
        boolean valid =
            (c >= 'A' && c <= 'Z') ||
            (c >= 'a' && c <= 'z') ||
            (c >= '0' && c <= '9') ||
            c == '_' || c == '-';

        if (!valid) {
            throw new InvalidScalarValue("Invalid character");
        }
    }

    return text;
}
```

Trong `Coercing` thực tế, dùng exception thích hợp như `CoercingParseValueException`, `CoercingParseLiteralException` và `CoercingSerializeException` cho từng đường. `InvalidScalarValue` trên là tên minh họa, không phải class bắt buộc của graphql-java.

Một implementation tốt:
1. Kiểm tra kiểu `String` đúng.
2. Kiểm tra chiều dài và từng ký tự ASCII.
3. Kiểm tra `StringValue` AST ở `parseLiteral`.
4. Giữ code thuần/đồng bộ.
5. Throw lỗi tương ứng.
6. Test GraphQL execution với scalar thực được đăng ký.

## 23. .NET GraphQL frameworks: cùng hợp đồng, adapter khác

Các GraphQL frameworks .NET như Hot Chocolate hoặc GraphQL.NET có API khai báo custom scalar riêng. Không nên giả định một implementation JavaScript hoặc Python có thể copy nguyên API.

Cần xác minh:
- Scalar nhận/serialize kiểu CLR nào?
- Xử lý GraphQL literal AST và variable values ở đâu?
- Value coercion có default fallback hoặc implicit conversions không?
- Nullable/list wrappers có kiểm soát đúng không?
- Conversion có gọi database/DI services trong scalar không?
- Exceptions được map thành GraphQL errors ra sao?
- Có tự nhận một string date/time/URL bằng parser quá lenient không?
- Custom scalar còn hoạt động sau schema stitching/federation không?

**Nguyên tắc chung:** domain value có grammar rõ, parse literal/variable đồng nhất, output contract nghiêm, authorization ở resolver. Khi API framework thay đổi, test trên đúng runtime đã triển khai.

## 24. Federation, gateway và ranh giới giữa các dịch vụ

Trong GraphQL federation, gateway hoặc router có thể validate query ở schema chung rồi gửi subqueries xuống services. Tuy nhiên:
- Một subgraph có thể expose field dùng scalar tương tự nhưng implementation khác.
- Một service có thể nhận dữ liệu qua REST/queue, bypass GraphQL scalar.
- Gateway và subgraph có thể xử lý custom scalar values khác nhau.
- Authorization có thể nằm ở nhiều tầng; một check duy nhất ở gateway có thể thiếu resource-level context.
- Query cost ở router không tự giới hạn mọi downstream DB query.
- Federation entity references có thể dùng IDs đúng syntax nhưng vẫn sai tenant.

### 24.1. Đừng dùng scalar như trust marker giữa services

Nếu gateway thấy `SafeDocumentId` hợp lệ, subgraph vẫn phải:
- Kiểm tra principal/tenant/action.
- Dùng typed repository API.
- Không tự decode lại ID trái contract.
- Không tin client-supplied owner/role/tenant ID.
- Không truyền ID tới filesystem hoặc URL parser mà thiếu sink policy.

Một GraphQL schema là **giao ước dữ liệu**, không thay service-to-service authentication và authorization.

## 25. Unit tests GraphQL.js: test cả ba hàm

Với `SafeDocumentId` ở mục 5:

```javascript
import test from "node:test";
import assert from "node:assert/strict";
import { Kind } from "graphql";
import {
  SafeDocumentId,
  coerceSafeDocumentId,
} from "./safe-document-id.mjs";

test("accepts allowed IDs", () => {
  assert.equal(coerceSafeDocumentId("DOC_42"), "DOC_42");
  assert.equal(coerceSafeDocumentId("RPT-2026"), "RPT-2026");
});

test("rejects malformed variable values", () => {
  const invalid = [
    "",
    "a".repeat(65),
    "../secret",
    "DOC/42",
    "DOC%2F42",
    "DOC\n42",
    "DOC\r42",
    "DOC\u000042",
    "DOC\u2028",
    "DÒC",
    42,
    null,
    ["DOC_42"],
    { id: "DOC_42" },
  ];

  for (const value of invalid) {
    assert.throws(() => SafeDocumentId.parseValue(value));
  }
});

test("literal AST kind must be string", () => {
  assert.equal(
    SafeDocumentId.parseLiteral({
      kind: Kind.STRING,
      value: "DOC_42",
    }),
    "DOC_42"
  );

  assert.throws(() =>
    SafeDocumentId.parseLiteral({
      kind: Kind.INT,
      value: "42",
    })
  );

  assert.throws(() =>
    SafeDocumentId.parseLiteral({
      kind: Kind.STRING,
      value: "DOC/42",
    })
  );
});

test("output contract is strict", () => {
  assert.equal(SafeDocumentId.serialize("DOC_42"), "DOC_42");
  assert.throws(() => SafeDocumentId.serialize(42));
  assert.throws(() => SafeDocumentId.serialize("DOC/42"));
});
```

Đây là các unit tests của scalar; chưa kiểm tra GraphQL runtime thực sự dùng scalar ở fields mong muốn.

### 25.1. Vì sao có negative test trailing newline?

Nếu app dùng regex với end-anchor nhưng không kiểm tra full-match semantics, một engine có thể có quy tắc cho ký tự newline cuối. Test `"DOC\n"`, `"DOC\r"`, Unicode line separators và NUL giúp phát hiện sai lầm này.

### 25.2. Giá trị sai phải bị từ chối, không biến đổi

Không viết:

```javascript
// KHÔNG NÊN cho định danh: âm thầm đổi input.
function normalizeId(raw) {
  return String(raw).trim().slice(0, 64);
}
```

`" DOC_42 "` và `"DOC_42"` sẽ bị đồng nhất. Với một domain ID có quyền truy cập, canonicalization phải là **quyết định contract có chủ đích**, không phải giải pháp “làm sạch” chung.

## 26. Integration tests: GraphQL runtime với variables

Để xác minh resolver **không bị gọi** khi scalar reject:

```javascript
import test from "node:test";
import assert from "node:assert/strict";
import {
  graphql,
  GraphQLSchema,
  GraphQLObjectType,
  GraphQLNonNull,
  GraphQLString,
} from "graphql";
import { SafeDocumentId } from "./safe-document-id.mjs";

function makeSchema(calls) {
  return new GraphQLSchema({
    query: new GraphQLObjectType({
      name: "Query",
      fields: {
        documentTitle: {
          type: GraphQLString,
          args: {
            id: { type: new GraphQLNonNull(SafeDocumentId) },
          },
          resolve(_source, { id }) {
            calls.push(id);
            return "Demo title";
          },
        },
      },
    }),
  });
}

test("valid variable reaches resolver, invalid does not", async () => {
  const calls = [];
  const schema = makeSchema(calls);
  const source =
    "query Q($id: SafeDocumentId!) { documentTitle(id: $id) }";

  const accepted = await graphql({
    schema,
    source,
    variableValues: { id: "DOC_42" },
  });

  assert.equal(accepted.errors, undefined);
  assert.equal(accepted.data.documentTitle, "Demo title");
  assert.deepEqual(calls, ["DOC_42"]);

  const rejected = await graphql({
    schema,
    source,
    variableValues: { id: "DOC/42" },
  });

  assert.ok(rejected.errors?.length);
  assert.deepEqual(calls, ["DOC_42"]);
});
```

Điểm kiểm chứng: một giá trị variable sai không chạy resolver. Nhưng integration test này không có authorization vì resolver chỉ là spy. Production phải có test quyền riêng.

## 27. Integration tests: literal cũng không bypass

```javascript
test("inline literal follows the same policy", async () => {
  const calls = [];
  const schema = makeSchema(calls);

  const invalid = await graphql({
    schema,
    source: '{ documentTitle(id: "DOC/42") }',
  });

  assert.ok(invalid.errors?.length);
  assert.deepEqual(calls, []);

  const wrongKind = await graphql({
    schema,
    source: "{ documentTitle(id: 42) }",
  });

  assert.ok(wrongKind.errors?.length);
  assert.deepEqual(calls, []);

  const valid = await graphql({
    schema,
    source: '{ documentTitle(id: "DOC_42") }',
  });

  assert.equal(valid.errors, undefined);
  assert.deepEqual(calls, ["DOC_42"]);
});
```

Trong thực tế, import/test setup phải chia sẻ `makeSchema` và các imports ở mục 26. Đoạn trên là phần tiếp của cùng test module.

**Đừng chỉ test helper**. Một framework có thể có schema wiring khác, scalar được thay bằng default resolver, hoặc một mutation dùng `String` thay vì `SafeDocumentId` mà test helper không phát hiện.

### 27.1. Test output `serialize` ở runtime

Bổ sung schema field trả `SafeDocumentId` nhưng resolver có chủ đích trả number. Kỳ vọng GraphQL error và behavior `data`/null đúng schema. Điều này phát hiện backend contract lỗi, không chỉ input lỗi.

### 27.2. Test authorization độc lập

Với hai principals:
- Principal A được phép đọc `DOC_42` → thành công.
- Principal B không có quyền với `DOC_42` dù ID hợp lệ → từ chối.
- Không có private field hoặc download URL trong response của B.
- DataLoader/cache không dùng result của A cho B khi quyền khác nhau.

## 28. Python tests: strict string-only coercion

Với scalar `graphql-core` ở mục 21:

```python
import pytest
from graphql import GraphQLError
from graphql.language.ast import StringValueNode, IntValueNode

@pytest.mark.parametrize("value", [
    "",
    "a" * 65,
    "../private",
    "DOC/42",
    "DOC%2F42",
    "DOC\n42",
    "DOC\r42",
    "DÒC",
    42,
    None,
    ["DOC_42"],
])
def test_invalid_variable_values(value):
    with pytest.raises(GraphQLError):
        SafeDocumentId.parse_value(value)

def test_valid_literal():
    node = StringValueNode(value="DOC_42")
    assert SafeDocumentId.parse_literal(node) == "DOC_42"

def test_literal_wrong_kind():
    node = IntValueNode(value="42")
    with pytest.raises(GraphQLError):
        SafeDocumentId.parse_literal(node)

def test_serialize_output_contract():
    assert SafeDocumentId.serialize("DOC_42") == "DOC_42"
    with pytest.raises(GraphQLError):
        SafeDocumentId.serialize(42)
```

Các tests trên chỉ kiểm tra scalar functions. Cần dùng `graphql_sync` hoặc `graphql` với schema thật để chứng minh GraphQL argument coercion, null/list và resolver execution path.

## 29. Ma trận kiểm thử đầy đủ

| Trường hợp | Boundary | Kỳ vọng |
| --- | --- | --- |
| Variable `"DOC_42"` | `parseValue` | Chấp nhận |
| Literal `"DOC_42"` | `parseLiteral` | Chấp nhận |
| Number variable `42` | `parseValue` | Từ chối |
| Int literal `42` | AST kind | Từ chối |
| Boolean/enum/object literal | AST kind | Từ chối |
| Object/array variable | Runtime type | Từ chối |
| Empty string | Grammar | Từ chối |
| String trên 64 ký tự | Length | Từ chối |
| Trailing CR/LF/Unicode separator | Exact match | Từ chối |
| Path-like `../` | ID grammar | Từ chối |
| Encoded `%2F` | Representation | Không tự decode |
| Unicode confusables | Character policy | Từ chối với ASCII-only ID |
| Missing non-null argument | GraphQL wrapper | Từ chối |
| Null non-null argument | GraphQL wrapper | Từ chối |
| Nullable argument nhận null | Wrapper | Theo schema contract |
| List single-value coercion | GraphQL list | Theo specification |
| Danh sách hàng nghìn IDs | Resource budget | Giới hạn |
| Input object nested | GraphQL coercion | Scalar vẫn chạy đúng |
| Default value | Schema default coercion | Nhất quán |
| Output resolver trả number | `serialize` | GraphQL error |
| DateTime invalid calendar date | Date parser | Từ chối |
| DateTime thiếu offset | Date contract | Từ chối nếu bắt buộc timezone |
| URL ngoài origin allowlist | URL policy | Từ chối |
| URL redirect vào private IP | Fetch sink | SSRF defense riêng |
| Email đúng format nhưng chưa verify | Business workflow | Không coi là sở hữu |
| Decimal overflow/rounding | Numeric contract | Từ chối hoặc xử lý theo spec |
| JSON scalar có operator-like fields | NoSQL sink | Không forward raw filter |
| GraphQL query nối raw user text | GraphQL syntax | Thay bằng variables |
| SQL nối raw ID | DB syntax | Dùng prepared/bind parameters |
| ID của tenant khác | Authorization | Từ chối |
| Nhiều aliases/fragments | GraphQL query cost | Giới hạn |
| Regex pathological input | Scalar CPU budget | Không gây ReDoS |
| Error chứa secret | Logging/response | Không lộ |
| Gateway/subgraph policies khác nhau | Federation | Hợp đồng nhất quán |
| Framework/scalar library nâng cấp | Regression | Chạy lại toàn bộ test |

Một test negative pass vì server **từ chối mọi request** là vô nghĩa nếu không có positive tests xác nhận chức năng đúng.

## 30. Ví dụ thực tế: tải tài liệu đa tenant qua GraphQL

Một hệ thống quản lý tài liệu cho phép:
- Đọc metadata.
- Đổi tên tài liệu.
- Tải về nội dung.
- Chia sẻ có thời hạn.
- Lọc danh sách theo trạng thái.

Schema:

```graphql
scalar SafeDocumentId

type Document {
  id: SafeDocumentId!
  title: String!
  downloadUrl: String
}

type Query {
  document(id: SafeDocumentId!): Document
}

input RenameDocumentInput {
  id: SafeDocumentId!
  title: String!
}

type Mutation {
  renameDocument(input: RenameDocumentInput!): Document!
}
```

### 30.1. Thiết kế có rủi ro

```javascript
// KHÔNG NÊN: bỏ qua authorization, nối ID thành SQL.
async function document(_source, { id }, context) {
  const sql = "SELECT * FROM documents WHERE id = '" + id + "'";
  return context.db.raw(sql);
}
```

Lỗi:
1. Scalar đúng grammar nhưng SQL vẫn được nối thô.
2. Không có tenant ownership check.
3. Có thể đọc tài liệu của user khác bằng ID đoán được.
4. Không có giới hạn số lần đọc khi aliases được lặp.
5. Nested field `downloadUrl` có thể lộ signed URL.
6. Cache có thể không partition theo quyền.
7. Nếu `title` được đưa vào HTML, XSS vẫn có thể xuất hiện.

### 30.2. Thiết kế đề xuất

```mermaid
flowchart TD
    A["Client: query + variables"] --> B["GraphQL parse + cost limits"]
    B --> C["SafeDocumentId parseValue/parseLiteral"]
    C --> D["Resolver"]
    D --> E["Authenticated principal + tenant"]
    E --> F["Resource/action authorization"]
    F --> G["Parameterized repository query"]
    G --> H["Server-owned storage key / policy"]
    H --> I["GraphQL serialize + JSON response"]
    J["Safe download URL and TTL"] --- H
    K["Monitoring and quotas"] --- B
```

Luồng đúng:
1. HTTP/query limits trước thực thi.
2. Scalar kiểm tra ID grammar.
3. Resolver gọi domain service với principal.
4. Domain service kiểm tra quyền đọc/ghi/chia sẻ.
5. Repository dùng parameters/typed methods, có tenant scope.
6. Storage key do server quản lý, không dùng raw ID làm filesystem path tùy ý.
7. Download URL được phát hành đúng action/scope/expiry.
8. `serialize` bảo đảm output ID hợp kiểu.
9. Frontend dùng DOM text API/output encoding cho `title`.
10. Audit ghi action/resource ID nhưng không log raw secrets.

### 30.3. Vì sao scalar chưa đủ?

Ngay cả khi mọi input đều có ID đúng định dạng:
- User A có thể đoán ID thuộc user B.
- Một mutation có thể yêu cầu rename khi user chỉ có quyền read.
- Nested resolver có thể bỏ qua quyền.
- DataLoader cache có thể trả object sai tenant.
- GraphQL query có thể gọi nhiều aliases và gây quá tải.
- Một URL download có thể lộ data nếu TTL/scope sai.

Mỗi vấn đề thuộc một ranh giới **khác scalar validation**.

## 31. Stored/second-order injection trong GraphQL workflows

Một value được GraphQL scalar chấp nhận có thể được lưu vào DB rồi dùng lại trong:
- Worker tạo PDF/report.
- Email template.
- File path/download name.
- Search index/query builder.
- Admin dashboard HTML.
- CSV export.
- Prompt gửi đến AI service.

Ví dụ `title: String!` chứa text hợp lệ nhưng khi worker dùng làm template expression hoặc CSV cell, một parser mới có thể gán ý nghĩa khác cho dữ liệu ấy.

**Nguyên tắc:** validation tại GraphQL input không chứng minh dữ liệu an toàn cho các **sink xuất hiện sau đó**. Phải encode/serialize đúng ở mỗi sink, kể cả dữ liệu lấy từ database, queue hay cache.

## 32. Code review và kiến trúc phòng vệ theo chiều sâu

Một custom scalar bảo vệ tốt có các đặc điểm:

- **Tên rõ nghĩa:** `SafeDocumentId` tốt hơn `SafeString` chung chung.
- **Contract rõ:** kiểu, length, charset, canonical form, error behavior.
- **Không phép ép kiểu ngầm:** reject wrong runtime/AST types.
- **Literal-variable nhất quán:** cùng hàm/logic.
- **Output check:** `serialize` không tự sửa sai backend.
- **Chi phí thấp:** không I/O, regex đơn giản, bounded input.
- **Versioning:** policy thay đổi có tests cho clients và defaults.
- **Pure functions:** không side effects trước khi authorization.
- **Thích hợp schema:** enum/input object khi domain cần.
- **Sink-specific:** database/query/URL/file/HTML có API riêng.
- **Authorization:** subject/action/resource/tenant ở service.
- **Operational controls:** body, query complexity, rate, timeouts.
- **Observability:** metrics không lộ raw user data.

### 32.1. Ranh giới quyền không nằm trong kiểu dữ liệu

Một tài liệu có ID hợp lệ nhưng thuộc tenant khác cần bị từ chối. Một email có format hợp lệ nhưng recipient không được phép vẫn bị từ chối. Một URL HTTPS hợp lệ nhưng trỏ host bị cấm không nên được fetch.

Nên tách rõ **syntactic validity**, **semantic validity**, **authorization** và **resource budgets**.

## 33. Những anti-pattern thường gặp

| Anti-pattern | Vì sao sai? | Thay thế |
| --- | --- | --- |
| Chỉ implement `parseValue` | Literal đi đường khác | Implement/test `parseLiteral` |
| Chỉ implement `parseLiteral` | Variables có thể đi đường khác | Implement/test `parseValue` |
| `parseLiteral = ast.value` | Không check AST kind | Kiểm tra `Kind.STRING`/loại mong muốn |
| Ép `String(value)` mọi input | Sai contract kiểu, có thể collision | Reject wrong runtime type |
| Regex với anchor nhưng không test newline | Có thể match thiếu toàn chuỗi | So sánh toàn match/fullmatch |
| Regex email/URL/DateTime khổng lồ | ReDoS và sai ngữ nghĩa | Parser chuyên biệt |
| Scalar tự gọi DB/network | Side effects, khó predict budget | Pure coercion + service |
| `SafeString` lọc mọi dấu câu | Làm hỏng dữ liệu, sai output context | Domain scalar + sink escaping |
| JSON scalar cho mọi filter | Operator/config injection | Typed input object/enum |
| Nối user input vào GraphQL query | Data thành GraphQL syntax | Variables |
| Tin variables tự bảo vệ SQL | Hai parser khác nhau | SQL bind parameters |
| URL parse được rồi fetch | SSRF vẫn tồn tại | Egress/host/IP/redirect policy |
| ID đúng format nên bỏ authz | BOLA/IDOR | Subject/action/resource ACL |
| Trim/lowercase/decode ngầm | Thay nghĩa ID và bypass | Canonical contract rõ |
| Dùng `Int` cho số tiền rất lớn | Range và precision | Decimal/BigIntString có policy |
| Output serializer tự ép mọi kiểu | Che lỗi backend | Strict `serialize` |
| Bỏ qua list/null/default tests | Sai GraphQL wrapper semantics | Execution tests |
| Không hạn query complexity | DoS dù scalar đúng | Query cost/rate budgets |
| Log raw GraphQL variables | Lộ PII/credentials | Minimal structured logs |
| Chỉ test helper không test schema | Wiring runtime có thể khác | Integration `graphql` tests |

## 34. Checklist code review

1. Scalar định nghĩa **domain value** nào? Có cần enum/input object hơn không?
2. `parseValue` có từ chối sai runtime type không?
3. `parseLiteral` có kiểm tra AST Kind không?
4. Hai hàm input có cùng contract không?
5. `serialize` có kiểm tra đúng output type không?
6. Hợp đồng length/bytes/charset có rõ không?
7. Canonicalization có được mô tả? Có decode/trim/case-fold sau validation không?
8. Có regex phức tạp dễ ReDoS không?
9. Có I/O/side effects trong coercion không?
10. Missing/null/list/default có được test đúng GraphQL spec không?
11. Scalar có được gắn ở mọi schema field tương ứng không?
12. Có input object chứa JSON scalar hoặc nested unrestricted data không?
13. Variables có được dùng thay GraphQL query string concatenation không?
14. SQL có parameters? NoSQL có typed/allowed operators?
15. URL/HTTP fetch có SSRF, egress và redirect policy không?
16. File/path có root confinement và authorization không?
17. HTML/client DOM có output encoding đúng context không?
18. Resolver có subject/action/resource/tenant check không?
19. Nested resolvers/DataLoader/cache có giữ quyền không?
20. Có max query depth/complexity/aliases/pagination/body bytes không?
21. Có metric và error handling không tiết lộ secrets không?
22. Có positive tests cho values hợp lệ không?
23. Có negative tests cho wrong types, overlong, CR/LF, Unicode, encoded input không?
24. Có test literal/variable/output trong GraphQL execution engine thật không?
25. Có test principal khác tenant với ID đúng grammar không?
26. Có regression tests sau nâng GraphQL runtime/scalar library không?

**Một scalar tên `SafeString` không phải bằng chứng input đã an toàn.** Phải kiểm tra cụ thể **coercion contract, parser phía sau và quyền hành động của người gọi**.

## 35. Câu hỏi tự đánh giá

1. Custom scalar khác `String` chuẩn ở điểm nào?
2. `parseValue` thường xử lý đường input nào?
3. `parseLiteral` nhận AST hay raw GraphQL source?
4. Vì sao phải kiểm tra `Kind.STRING` với string-only scalar?
5. `serialize` giữ hợp đồng đầu ra thế nào?
6. Vì sao literal và variable phải tuân cùng policy?
7. Vì sao `String(42)` không phải validation cho ID string-only?
8. Tại sao scalar không nên truy vấn database để lấy owner?
9. GraphQL variables giúp phòng chống injection ở ngôn ngữ nào?
10. GraphQL variables có thay SQL prepared statements không?
11. Vì sao một regex dùng end-anchor cần test final newline?
12. JSON scalar quá rộng có thể gây vấn đề gì ở NoSQL resolver?
13. Khi nào enum tốt hơn custom scalar?
14. Một UUID đúng format có chứng minh user sở hữu object không?
15. DateTime cần gì ngoài một regex định dạng?
16. URL đúng cú pháp có chắc an toàn cho backend fetch không?
17. Email đúng format có chứng minh mailbox đã verify không?
18. GraphQL `Int` có giới hạn gì khi xử lý tiền?
19. Vì sao một biến `"DOC%2F42"` không tự bị GraphQL percent-decode?
20. Scalar nằm trong list có kiểm tra tổng số phần tử không?
21. Nullable và NonNull là trách nhiệm của lớp nào?
22. GraphQL output error có thể tạo partial data không?
23. Vì sao cần query depth/aliases/cost budgets dù scalar strict?
24. Lỗi IDOR/BOLA có còn khi ID đúng grammar không?
25. Tại sao test helper không thay integration test schema?
26. Nếu một input được lưu DB và đi tới HTML sau đó, cần bảo vệ gì?
27. Khi federation gateway và subgraph khác scalar policy, cần test gì?
28. Điều gì chứng minh resolver **không chạy** khi scalar input bị reject?

## 36. Tổng kết

**Custom scalar validation** giúp GraphQL schema buộc các giá trị domain như ID, UUID, DateTime, Email hoặc URL tuân một hợp đồng coercion rõ ràng. Trong GraphQL.js, cần triển khai và kiểm thử nhất quán **`parseValue` cho variables, `parseLiteral` cho inline AST literals và `serialize` cho response values**. Scalar nên **thuần, nhẹ, fail-closed, đúng kiểu và có canonical representation được mô tả**.

GraphQL variables tách input khỏi **GraphQL document syntax**, nhưng **không thay SQL parameterization, typed NoSQL query builder, URL/SSRF policy, filesystem confinement hay HTML output encoding**. Scalar cũng không tự xác minh owner/tenant/action; **business authorization phải chạy ở resolver/service**, kể cả khi ID đã đúng định dạng.

Bảo vệ availability cần thêm body/depth/complexity/alias/pagination/rate limits; kiểm thử phải bao gồm cả literal, variable, output, nullable/list/default, Unicode/controls, downstream actions và principal khác tenant. Nếu một ứng dụng dùng `JSON` scalar hoặc dynamic GraphQL documents, hãy review thêm operator injection và khả năng dữ liệu bị biến thành syntax ở sink kế tiếp.

**Câu hỏi quan trọng nhất khi code review:** “Scalar này có bắt mọi đường input GraphQL tuân cùng một hợp đồng không, và sau khi qua scalar, resolver còn phải kiểm tra những ranh giới **quyền truy cập, tài nguyên và parser phía sau** nào?”
