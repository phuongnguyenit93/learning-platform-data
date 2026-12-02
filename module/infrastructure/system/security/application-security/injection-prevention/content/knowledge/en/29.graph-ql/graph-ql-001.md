# GraphQL input validation: kiểm soát dữ liệu, truy vấn và quyền trong API GraphQL

## 1. GraphQL input validation là gì?

**GraphQL** là ngôn ngữ truy vấn và runtime API cho phép client mô tả những trường dữ liệu muốn đọc hoặc thao tác muốn thực hiện. Một GraphQL server thường có **schema** với kiểu dữ liệu, trường, argument, input object, enum, scalar và quan hệ. Trước khi chạy resolver, engine có thể kiểm tra document có đúng cú pháp, kiểu có tồn tại, argument nào hợp lệ và giá trị biến có thể được chuyển thành kiểu đầu vào tương ứng hay không.

Tuy nhiên, **GraphQL input validation không dừng ở việc query hợp lệ theo schema**. Một yêu cầu có thể hoàn toàn hợp lệ về kiểu nhưng vẫn:

- Tìm hoặc sửa một bản ghi **không thuộc tenant** của caller.
- Cung cấp danh sách ID hoặc chuỗi tìm kiếm quá dài, khiến cơ sở dữ liệu quá tải.
- Gửi một chuỗi có ý nghĩa cú pháp ở **SQL/NoSQL, LDAP, OS command hoặc template** mà resolver sử dụng phía sau.
- Chọn sort/filter ngoài quy tắc nghiệp vụ, dù giá trị đó có dạng `String` đúng schema.
- Gọi nhiều trường, alias và fragment hợp lệ để tạo một workload lớn hơn ngân sách API.
- Truyền biến có cấu trúc đúng nhưng gây **mass assignment** nếu ứng dụng map thẳng vào entity nội bộ.

Bài **“GraphQL input validation”**, thuộc chương **GraphQL** của mô-đun **Injection Prevention**, xem GraphQL như **một ranh giới nhận dữ liệu và yêu cầu thực thi**, liên hệ với phòng vệ SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection. Quy tắc cốt lõi là: **một giá trị được GraphQL chấp nhận không có nghĩa được phép trở thành cú pháp ở sink tiếp theo, và một field có trong schema không có nghĩa caller được quyền truy cập nó**.

### Mục tiêu học tập

Sau bài này, người đọc có thể:

1. Phân biệt **syntax validation**, **schema validation**, **input coercion**, **business validation** và **authorization**.
2. Chọn `InputObject`, `Enum`, `ID`, scalar tùy chỉnh và default values theo hợp đồng API.
3. Dùng **GraphQL variables** thay vì ghép input thành source của GraphQL document.
4. Xây resolver với type/range/length checks, tenant scope và query database được tham số hóa.
5. Giới hạn nested input, danh sách, pagination, aliases, fragments, depth và query complexity.
6. Hiểu cơ chế error handling, file upload, custom JSON scalar, persisted operations và các biện pháp vận hành.
7. Viết kiểm thử chứng minh dữ liệu xấu không gây injection, truy cập trái quyền hoặc tiêu thụ tài nguyên ngoài ngân sách.

## 2. Các bước xử lý một GraphQL request

Một request thường mang **query document** và **variables** dưới dạng JSON. GraphQL engine xử lý document và dữ liệu theo nhiều bước:

```mermaid
flowchart TD
    A["HTTP request: query, variables, operationName"] --> B["HTTP body/size/rate controls"]
    B --> C["Parse document thành GraphQL AST"]
    C --> D["Validate document theo schema"]
    D --> E["Variable/input coercion + custom scalar"]
    E --> F["Validate complexity, aliases, pagination"]
    F --> G["Resolver: business rules và authorization"]
    G --> H["DB/API với query binding và resource policies"]
    H --> I["GraphQL result + safe errors"]
    A -.-> J["Untrusted query và input data"]
    J -.-> C
```

Sơ đồ là cách mô tả **logic trách nhiệm**, không bắt buộc mọi GraphQL framework thực hiện các bước đúng theo thứ tự trong sơ đồ. Ví dụ: validation rule custom có thể chạy cùng lượt validate GraphQL document; xác thực principal có thể diễn ra ở HTTP middleware trước khi parse; chi phí thực thi phải được kiểm soát trong resolver chứ không chỉ ước lượng trước.

### Những lớp kiểm tra khác nhau

| Lớp | Câu hỏi | Ví dụ | Không thay thế |
| --- | --- | --- | --- |
| HTTP/transport | Body, request rate, content type có hợp lệ? | Max body bytes | Kiểm tra schema/permission |
| GraphQL parser | Document có đúng cú pháp GraphQL? | Đóng đủ dấu `{ }` | Chống SQL injection ở resolver |
| Schema validation | Field/argument/type có tồn tại và đúng vị trí? | `products(first: ...)` | Authorization theo bản ghi |
| Input coercion | Giá trị biến/literal chuyển được sang GraphQL type? | `Int!` không nhận `null` | Giới hạn nghiệp vụ nếu `0` vẫn hợp lệ |
| Custom scalar/input rule | Giá trị có đúng format/range riêng? | `PageSize` từ 1 đến 100 | Kiểm tra tenant và quyền |
| Resolver/service | Caller có quyền làm hành động với object này? | Product thuộc tenant hiện tại | Query binding ở DB |
| Database/backend sink | Dữ liệu có bị parse thành SQL/NoSQL command? | SQL placeholders | Business authorization |
| Workload policy | Tài nguyên yêu cầu có nằm trong quota? | Query cost/depth/timeout | Validation về nội dung |

**Một query được GraphQL validate không phải bằng chứng mọi resolver được triển khai an toàn.** Schema chỉ mô tả hợp đồng, trong khi resolver thường có quyền gọi database, service khác hoặc filesystem.

## 3. Những kiểu input chuẩn của GraphQL và giới hạn của chúng

### 3.1. Scalar, enum, list và non-null

GraphQL có các scalar nền tảng như `Int`, `Float`, `String`, `Boolean` và `ID`.

| Kiểu | Điều GraphQL đảm bảo ở mức cơ bản | Điều ứng dụng vẫn phải quyết định |
| --- | --- | --- |
| `String` | Giá trị là chuỗi theo coercion được hỗ trợ | Không rỗng? Max length? Unicode? Nội dung nào hợp lệ? |
| `Int` | Số nguyên có dấu 32 bit theo GraphQL spec | Miền giá trị 1–100? Có được âm/0? |
| `Float` | Số dạng double theo GraphQL | Độ chính xác nghiệp vụ, khoảng, tiền tệ; tránh float cho tiền |
| `Boolean` | Giá trị true/false | Caller có quyền bật tùy chọn đó? |
| `ID` | Định danh được biểu diễn như scalar ID | Không tự xác minh UUID/owner/tenant/existence |
| `Enum` | Chỉ nhận thành viên được khai báo | Người dùng có quyền chọn mọi thành viên đó không? |
| `[ID!]` | Danh sách phần tử không-null | Danh sách dài bao nhiêu, được trùng ID không? |
| `[ID!]!` | Danh sách bắt buộc, không-null; phần tử không-null | Vẫn có thể là **danh sách rỗng** |
| `String!` | Không chấp nhận null theo hợp đồng input | **Chuỗi rỗng** vẫn là String hợp lệ |

**Lưu ý về `ID`:** trong GraphQL, giá trị integer input có thể được chuyển thành biểu diễn ID string theo cơ chế input coercion. `ID!` không có nghĩa ID luôn thỏa regex UUID hoặc đã được server cấp.

**Lưu ý về `Int`:** nếu dữ liệu thực là số nguyên 64 bit hoặc tiền với precision đặc biệt, `Int` mặc định không đủ. Cần scalar có contract rõ hoặc truyền decimal string được parse/validate theo định dạng hẹp; không im lặng làm tròn dữ liệu tiền tệ.

### 3.2. Non-null không thay business validation

```graphql
input RegisterUserInput {
  displayName: String!
  email: String!
}
```

Schema này từ chối `null` cho hai field, nhưng không tự từ chối:

- `displayName = ""`.
- `displayName` dài hàng triệu ký tự nếu transport/parser chưa giới hạn.
- `email = "not-an-email"`.
- Email đã có trong tenant hay không.
- Người gọi có quyền tạo user thuộc organization khác hay không.

Cần đặt **format/range/length checks** và uniqueness/authorization tại lớp phù hợp; không biến regex email đơn giản thành lời hứa xác minh địa chỉ có thật.

### 3.3. Default values, omitted và null

Một argument hoặc input field có default value sẽ được điền theo quy tắc coercion của GraphQL khi **không được cung cấp**. `null` tường minh không phải lúc nào cũng tương đương với omitted.

```graphql
input SearchInput {
  sort: ProductSort = NEWEST
  first: Int = 20
}
```

Nếu `first` nullable, client vẫn có thể gửi `null` và vượt qua logic mặc định do bạn viết sai. Nếu contract yêu cầu một giá trị không-null kể cả khi không truyền, hãy dùng `Int! = 20` hoặc scalar hẹp với default, rồi **kiểm tra ở resolver/service** theo môi trường dùng thực tế.

Trong mutation cập nhật một phần, phân biệt **“không gửi field”**, **“gửi null để xóa field”** và **“gửi giá trị”** là phần của hợp đồng; không tự suy ra từ một object mapper thiếu kiểm soát.

## 4. Dùng InputObject và Enum để đóng bề mặt cú pháp

Giả sử ứng dụng cung cấp tính năng tìm sản phẩm. Thay vì nhận `filter` là một chuỗi JSON tùy ý hoặc tên cột sort do client quyết định, định nghĩa input cụ thể:

```graphql
scalar PageSize

enum ProductSort {
  NAME_ASC
  NEWEST
}

input ProductFilterInput {
  keyword: String
  categoryIds: [ID!]
}

input ProductSearchInput {
  filter: ProductFilterInput
  sort: ProductSort! = NEWEST
  first: PageSize! = 20
}

type Product {
  id: ID!
  name: String!
  priceCents: Int!
}

type Query {
  products(input: ProductSearchInput!): [Product!]!
}
```

Các quyết định bảo mật:

1. `ProductSort` là enum gồm **hai lựa chọn rõ ràng**, không phải chuỗi tên cột SQL.
2. `PageSize` được thiết kế để kiểm soát **kích thước danh sách**, ngoài kiểu `Int`.
3. `categoryIds` có kiểu danh sách nhưng **chưa giới hạn số phần tử, nội dung ID hoặc quyền trên category**.
4. `keyword` vẫn cần max length, chính sách Unicode/normalization và semantics literal search.
5. Query trả những trường đã khai báo; nhưng việc **field tồn tại trong schema không tự cho phép mọi user đọc mọi product**.
6. Muốn thêm khả năng filter, hãy sửa schema/mapping có review, không mở rộng thành `JSON` hoặc `String` nhận expression tùy ý.

### Vì sao không dùng một scalar JSON tổng quát?

```graphql
# Dễ mở rộng nhưng mở rộng cả trust boundary:
scalar JSON

type Query {
  products(filter: JSON): [Product!]!
}
```

`JSON` có thể phù hợp với một số dữ liệu phi cấu trúc nhưng **không tự validate cấu trúc filter**. Nếu resolver chuyển nguyên object nhận được thành MongoDB query, ORM options hoặc predicate DSL, người gửi có thể ảnh hưởng tới toán tử hay key ngoài chính sách. Với filter có cấu trúc rõ ràng, **InputObject + Enum + rules** dễ kiểm chứng và kiểm thử hơn.

## 5. Variables: truyền dữ liệu, không nối source GraphQL

### 5.1. Anti-pattern: nội suy input thành GraphQL document

Một client có thể tự dựng query như:

```js
// KHÔNG NÊN: rawSku trở thành source GraphQL.
const query =
  `query { productBySku(sku: "${rawSku}") { id name } }`;
```

Nếu `rawSku` chứa dấu quote, dấu đóng ngoặc hoặc cú pháp GraphQL, document cuối cùng có thể sai cú pháp hoặc thay đổi ý nghĩa. Cách đặt dữ liệu trực tiếp trong source cũng dễ tạo lỗi escaping giữa JavaScript, JSON transport và GraphQL grammar.

### 5.2. Đúng: document tĩnh + variable values riêng

```js
const query = `
  query FindProduct($sku: String!) {
    productBySku(sku: $sku) {
      id
      name
    }
  }
`;

const response = await fetch("/graphql", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({
    query,
    variables: { sku: rawSku },
    operationName: "FindProduct",
  }),
});
```

GraphQL engine parse `query` như source do developer định nghĩa, còn `variables.sku` được chuyển kiểu và truyền vào resolver như **giá trị**. Dấu quote hoặc ký tự `}` bên trong `rawSku` không biến thành field/selection trong GraphQL document.

**Đây chỉ là một biện pháp ngăn GraphQL document injection.** Biến GraphQL **không tự biến thành SQL parameter** ở database. Nếu resolver sau đó nối `sku` thành SQL text thì vẫn có SQL injection. Mỗi ranh giới cần tách cú pháp/dữ liệu bằng API tương ứng.

### 5.3. Không cho input quyết định selection set tùy ý bằng string concatenation

Các phần `fieldName`, `sortField`, `fragment` hoặc `directive` nếu được nối thẳng từ client vào query source vẫn là **syntax injection**, ngay cả khi argument values đã dùng variables. Client GraphQL có thể chủ ý chọn nhiều trường trong query (đúng thiết kế GraphQL), nhưng backend phải thực thi **schema, quyền, complexity budgets** chứ không dựa vào một danh sách field “client sẽ chỉ chọn ít thôi”.

Nếu UI chỉ có vài truy vấn hợp lệ, có thể dùng **query documents/persisted operations** do developer đăng ký thay vì chấp nhận raw document được ghép từ tham số.

## 6. Custom scalar: kiểm tra giá trị cả variable và inline literal

Một `custom scalar` cho phép kiểm tra input theo hợp đồng riêng. Ví dụ `PageSize` chỉ nhận số nguyên từ 1 đến 100.

### 6.1. GraphQL.js scalar an toàn về range

```js
import {
  GraphQLScalarType,
  GraphQLError,
  Kind,
} from "graphql";

function parsePageSize(value) {
  if (typeof value !== "number" ||
      !Number.isInteger(value) ||
      value < 1 ||
      value > 100) {
    throw new GraphQLError(
      "PageSize must be an integer from 1 to 100"
    );
  }
  return value;
}

export const PageSize = new GraphQLScalarType({
  name: "PageSize",
  description: "Số phần tử của một trang, từ 1 đến 100",
  serialize: parsePageSize,
  parseValue: parsePageSize,
  parseLiteral(ast) {
    if (ast.kind !== Kind.INT) {
      throw new GraphQLError("PageSize must be an integer");
    }
    return parsePageSize(Number(ast.value));
  },
});
```

- `parseValue` xử lý input truyền qua **variables**.
- `parseLiteral` xử lý giá trị literal trong GraphQL document và một số vị trí áp dụng phù hợp.
- `serialize` kiểm soát giá trị trả về của scalar, vì output server cũng cần đúng contract.
- `Number.isInteger` cùng min/max loại `NaN`, `Infinity` và giá trị không nằm trong khoảng; miền 1–100 cũng tránh vấn đề integer precision.
- Không có side effect trong scalar parser: trong một số engine/phase, việc parse literal có thể xảy ra nhiều lần; không ghi DB hoặc thực hiện network call trong scalar validation.

**Cần đăng ký implementation `PageSize` vào executable schema/resolver map của GraphQL server**, không chỉ khai báo `scalar PageSize` trong SDL. Cách đăng ký phụ thuộc framework; integration test phải xác nhận request thật dùng chính `parseValue`/`parseLiteral` trên.

**Đừng chỉ kiểm tra `parseValue` mà quên `parseLiteral`.** Khi API cho phép vừa dùng variables vừa inline arguments, hai đường phải áp **cùng chính sách**. Test nên kiểm tra cả hai.

### 6.2. Giới hạn của custom scalar

`PageSize` ràng buộc một giá trị, nhưng không kiểm soát:

- Số lần field `products` được gọi bằng aliases.
- Số truy vấn được gửi trong HTTP batching.
- Độ sâu relation nested và tổng số resolver chạy.
- Khả năng user đọc dữ liệu ngoài tenant.
- Tính hợp lệ của `keyword` hoặc `categoryIds`.
- SQL/NoSQL query phía sau.

Vì vậy, custom scalar là **một lớp validation**, không phải giải pháp tổng quát chống mọi GraphQL injection hay DoS.

## 7. Validation ở resolver: từ kiểu dữ liệu sang quy tắc nghiệp vụ

Xét input tìm kiếm đã định nghĩa. GraphQL schema giúp đảm bảo field và kiểu cơ bản; resolver còn phải kiểm tra **dữ liệu nghiệp vụ**.

### 7.1. Xây hàm kiểm tra có giới hạn

```js
import { GraphQLError } from "graphql";

function invalid(message) {
  return new GraphQLError(message, {
    extensions: { code: "BAD_USER_INPUT" },
  });
}

export function validateProductSearch(input) {
  const keywordRaw = input.filter?.keyword;

  let keyword = null;
  if (keywordRaw != null) {
    if (typeof keywordRaw !== "string" ||
        keywordRaw.length > 120) {
      throw invalid("Invalid keyword");
    }
    keyword = keywordRaw.trim();
    if (keyword.length === 0) {
      throw invalid("Keyword must not be blank");
    }
  }

  const rawIds = input.filter?.categoryIds;
  let categoryIds = null;

  if (rawIds != null) {
    if (!Array.isArray(rawIds) ||
        rawIds.length === 0 ||
        rawIds.length > 20) {
      throw invalid("Invalid category list");
    }
    categoryIds = rawIds.map((id) => {
      if (typeof id !== "string" ||
          !/^cat_[A-Za-z0-9_-]{1,48}$/.test(id)) {
        throw invalid("Invalid category ID");
      }
      return id;
    });
    if (new Set(categoryIds).size !== categoryIds.length) {
      throw invalid("Duplicate category IDs");
    }
  }

  const sort = input.sort ?? "NEWEST";
  if (sort !== "NEWEST" && sort !== "NAME_ASC") {
    throw invalid("Invalid sort");
  }

  const first = input.first ?? 20;
  if (!Number.isInteger(first) || first < 1 || first > 100) {
    throw invalid("Invalid page size");
  }

  return { keyword, categoryIds, sort, first };
}
```

**Chú ý:**

- GraphQL `ID` có thể được coercion thành string; regex ID kiểm soát **định dạng nghiệp vụ**, không xác minh category tồn tại hoặc caller có quyền xem nó.
- GraphQL thường có các quy tắc coercion riêng cho **list input** (ví dụ nhận một giá trị đơn ở nơi schema mong đợi list và chuyển thành list có một phần tử). Không suy diễn “client chắc chắn đã gửi JSON array” chỉ từ kết quả resolver. Nếu contract đòi đúng JSON array ở transport, cần validation ở layer đó hoặc quy ước chặt hơn.
- Dùng `String.length` trong JS đo UTF-16 code units. Nếu chính sách yêu cầu **byte length** hoặc code point count, phải áp đúng phép đo và kiểm tra ở transport.
- `trim` là quyết định nghiệp vụ: nếu khoảng trắng đầu/cuối có ý nghĩa (ví dụ mã sản phẩm), không tự normalize khiến kết quả khác nhau giữa các hệ thống.
- `new Set` loại trường hợp lặp ID; nếu nghiệp vụ cho phép lặp, policy có thể khác.
- Kiểm tra ở resolver có thể lặp lại scalar `PageSize` có chủ ý để **fail closed** nếu code được gọi không qua GraphQL engine trong test/worker.

### 7.2. Cross-field validation

Một input có thể có nhiều field riêng lẻ hợp lệ nhưng **kết hợp không hợp lệ**. Ví dụ API chỉ cho tìm bằng **hoặc email, hoặc phone**, không cho cả hai:

```graphql
input FindCustomerInput {
  email: String
  phone: String
}
```

Resolver/service kiểm tra số trường được cung cấp:

```js
function validateOneContact(input) {
  const hasEmail = input.email != null;
  const hasPhone = input.phone != null;

  if (Number(hasEmail) + Number(hasPhone) !== 1) {
    throw invalid("Provide exactly one contact field");
  }
}
```

Một số phiên bản GraphQL hỗ trợ cơ chế input `@oneOf`, nhưng mức hỗ trợ ở server/framework/tooling phải được xác minh. Nếu chưa dùng tính năng đó, kiểm tra cross-field trong service vẫn phải có. Chú ý phân biệt **field bị bỏ qua** với **field được gửi `null`** theo hợp đồng update/search.

## 8. Resolver chống SQL injection: GraphQL variables chưa đủ

GraphQL thường đứng trước một database. Một API có schema rất chặt vẫn có thể bị SQL injection nếu resolver ghép dữ liệu thành SQL source.

### 8.1. Anti-pattern

```js
// KHÔNG AN TOÀN: keyword và sort từ input vào SQL syntax.
const sql =
  "SELECT * FROM products WHERE name LIKE '%" +
  input.filter.keyword + "%' ORDER BY " + input.sort;
```

Tách dữ liệu ở GraphQL request **không sửa** phép nối SQL này.

### 8.2. Thiết kế có parameter binding và sort allowlist

Ví dụ minh họa PostgreSQL qua thư viện `pg` (giả định `db.query(sql, values)` là API truy vấn tham số hóa). Bảng `products` có cột `id`, `name`, `price_cents`, `tenant_id`, `category_id`, `is_visible` và `created_at`.

```js
const SORT_SQL = Object.freeze({
  NAME_ASC: "p.name ASC, p.id ASC",
  NEWEST: "p.created_at DESC, p.id DESC",
});

export async function findProducts(db, context, rawInput) {
  if (!context?.principalId || !context?.tenantId) {
    throw new Error("UNAUTHENTICATED");
  }

  const input = validateProductSearch(rawInput);
  const values = [context.tenantId];
  const conditions = [
    "p.tenant_id = $1",
    "p.is_visible = TRUE",
  ];

  if (input.keyword !== null) {
    values.push(input.keyword);
    // strpos tìm literal substring, không biến %, _ thành wildcard.
    conditions.push(
      `strpos(lower(p.name), lower($${values.length})) > 0`
    );
  }

  if (input.categoryIds !== null) {
    values.push(input.categoryIds);
    conditions.push(
      `p.category_id = ANY($${values.length}::text[])`
    );
  }

  if (!Object.hasOwn(SORT_SQL, input.sort)) {
    throw new Error("UNSUPPORTED_SORT");
  }
  const orderBy = SORT_SQL[input.sort];

  values.push(input.first);

  const sql = `
    SELECT p.id, p.name, p.price_cents AS "priceCents"
    FROM products p
    WHERE ${conditions.join(" AND ")}
    ORDER BY ${orderBy}
    LIMIT $${values.length}
  `;

  const result = await db.query(sql, values);
  return result.rows;
}
```

### Phân tích ranh giới

1. `tenantId` lấy từ **authentication context đã xác minh**, không lấy tùy ý từ biến GraphQL.
2. `keyword` và `categoryIds` đi qua `values`; chúng là **query parameters**, không bị ghép như cú pháp SQL.
3. `sort` được map vào **SQL fragment cố định do developer viết**. Không thể dùng SQL placeholder để thay thế tên cột hoặc `ORDER BY` expression tùy ý trong mọi driver; cần allowlist cấu trúc.
4. `strpos(lower(p.name), lower($n)) > 0` tìm literal substring; không dùng wildcard `LIKE`, vì `%` và `_` trong `LIKE` có semantics riêng. Nếu cần `LIKE`, phải quy định cách escape wildcard và `ESCAPE` theo dialect.
5. `ANY($n::text[])` giả định cột `category_id` có kiểu text; với UUID thật, dùng kiểu parameter và policy phù hợp. Không biến array thành chuỗi SQL `IN (...)` bằng phép nối.
6. `LIMIT` có parameter là số nguyên đã validate và scalar có giới hạn.
7. Vì ví dụ dùng `priceCents: Int!`, dữ liệu trả về phải nằm trong miền GraphQL `Int`. Nếu giá có thể vượt 32-bit integer, cần sửa schema/serializer, không ép giá trị sai.
8. Đây chưa phải toàn bộ API: còn cần kiểm tra **quyền trên từng bản ghi**, số lượng bản ghi backend được scan, transaction consistency và độ phức tạp của query.

Một ví dụ SQL an toàn về cú pháp vẫn có thể vi phạm quyền nếu `WHERE p.tenant_id = $1` bị thiếu ở một code path khác, hoặc nếu `context.tenantId` thực chất đến từ header client chưa xác thực.

## 9. NoSQL, filter JSON và toán tử do client kiểm soát

Với MongoDB hoặc các hệ thống NoSQL dùng object-based query, một nguồn rủi ro khác là nhận **cả object predicate** do client gửi rồi pass thẳng tới driver.

```js
// KHÔNG AN TOÀN nếu rawFilter là JSON bất kỳ từ client.
const docs = await db.collection("orders").find(rawFilter).toArray();
```

Nếu rawFilter chứa toán tử như `$ne`, `$or`, `$where` hoặc một field không được phép, client có thể điều khiển semantics query mạnh hơn “tìm order theo ID”. Đó là **NoSQL operator injection/query manipulation**, không phải tính năng hợp lệ của một scalar JSON chỉ vì JSON parse được.

**Thiết kế có cấu trúc:**

```graphql
input OrderLookupInput {
  orderId: ID!
}

type Query {
  order(input: OrderLookupInput!): Order
}
```

```js
async function findOrder(db, context, input) {
  if (!context?.tenantId || !context?.principalId) {
    throw new Error("UNAUTHENTICATED");
  }
  if (typeof input.orderId !== "string" ||
      !/^ord_[A-Za-z0-9_-]{1,48}$/.test(input.orderId)) {
    throw invalid("Invalid order ID");
  }

  const doc = await db.collection("orders").findOne({
    tenantId: context.tenantId,
    orderId: { $eq: input.orderId },
  });

  if (!doc) return null;

  // Nếu còn ACL chi tiết hơn tenant, kiểm tra trước khi trả.
  return doc;
}
```

Đây là một query object **do code xây dựng**; user chỉ điều khiển giá trị ID trong toán tử `$eq` đã cố định. Nếu schema dùng `JSON` để nhận một bộ lọc động, phải đưa qua parser/allowlist grammar riêng rồi build predicate tin cậy, không pass nguyên object.

**GraphQL injection không biến mất khi đổi SQL thành NoSQL.** Mỗi backend có cú pháp riêng: operator, field paths, aggregation pipeline, regex expression, update modifiers, shell/template/filter DSL. Cần chặn dữ liệu trở thành cú pháp theo **đúng engine đích**.

## 10. Authorization là biên riêng, kể cả khi input hợp lệ

Một điểm mạnh của GraphQL là client chọn trường dữ liệu muốn lấy. Điều này đòi hỏi **authorization ở đúng resolver và tài nguyên**, thay vì chỉ kiểm tra endpoint `POST /graphql`.

### 10.1. IDOR/BOLA trên `ID!`

```graphql
type Query {
  invoice(id: ID!): Invoice
}
```

`id: ID!` chỉ đảm bảo input có thể biểu diễn dưới dạng ID; nó **không đảm bảo** invoice thuộc caller.

```js
async function invoice(_, { id }, context) {
  if (!context?.tenantId || !context?.principalId) {
    throw new Error("UNAUTHENTICATED");
  }

  // Query phải scope theo tenant/owner đã được xác thực.
  return context.db.invoice.findFirst({
    where: {
      id,
      tenantId: context.tenantId,
    },
  });
}
```

Trong thực tế, có thể phải kiểm tra ACL theo **owner, project membership, record state và action**; tenant scope là một ví dụ, không phải phép thay thế universal cho authorization.

### 10.2. Nested field và field-level authorization

Một query có thể hợp lệ:

```graphql
query {
  customer(id: "cus_42") {
    id
    displayName
    paymentMethods {
      last4
    }
  }
}
```

Không đủ nếu chỉ resolver `customer` kiểm tra rằng caller có quyền xem tên khách hàng, rồi `paymentMethods` tự truy xuất tất cả payment methods. Field nhạy cảm có thể cần scope/permission bổ sung.

**Quy tắc:** kiểm tra quyền ở mỗi đường truy cập dữ liệu nhạy cảm, bao gồm **nested resolvers, mutations, subscriptions, loaders và data sources**. Dùng shared service/authorization policy để tránh triển khai lệch giữa REST và GraphQL.

### 10.3. DataLoader và cache

DataLoader/request cache giúp tránh N+1 queries, nhưng key cache phải tôn trọng **principal/tenant/scope**:

- Với cache request-scoped, xác minh loader không được chia sẻ nhầm giữa hai user.
- Với cache cross-request, key phải chứa security scope hoặc chỉ chứa dữ liệu public được phép chia sẻ.
- Batch lookup vẫn phải áp tenant/authorization cho **từng key**.
- Không được trả một cached object chỉ vì key ID khớp nếu object thuộc tenant khác.

GraphQL schema validation không biết một object đã được cache với quyền của user nào.

## 11. Mutation input: không bind thẳng vào entity nội bộ

Một mutation thường có các trường liên quan tới trạng thái đặc quyền. Ví dụ user được sửa `displayName` và `bio`, không được tự sửa `isAdmin` hay `tenantId`.

**Thiết kế tốt:**

```graphql
input UpdateProfileInput {
  displayName: String
  bio: String
}

type Mutation {
  updateMyProfile(input: UpdateProfileInput!): Profile!
}
```

Trong service:

```js
async function updateMyProfile(_, { input }, context) {
  if (!context?.principalId) {
    throw new Error("UNAUTHENTICATED");
  }

  const changes = {};

  if (Object.hasOwn(input, "displayName")) {
    if (typeof input.displayName !== "string" ||
        input.displayName.trim().length < 1 ||
        input.displayName.length > 80) {
      throw invalid("Invalid display name");
    }
    changes.displayName = input.displayName.trim();
  }

  if (Object.hasOwn(input, "bio")) {
    if (input.bio !== null &&
        (typeof input.bio !== "string" ||
         input.bio.length > 500)) {
      throw invalid("Invalid bio");
    }
    changes.bio = input.bio; // null: xóa bio nếu contract cho phép
  }

  if (Object.keys(changes).length === 0) {
    throw invalid("No changes provided");
  }

  return context.profileService.updateAuthorized(
    context.principalId,
    changes
  );
}
```

Lợi ích:

1. InputObject chỉ công khai field client được phép gửi.
2. Resolver map **tường minh** từng field; không spread toàn bộ `input` lên ORM/database entity.
3. Không nhận `tenantId` hoặc `role` từ request như dữ liệu có thẩm quyền.
4. Validation phân biệt omitted, string, `null` tùy contract.
5. Lớp `updateAuthorized` vẫn phải kiểm tra người được sửa và trạng thái hợp lệ; **schema không thay thế authorization**.

Với scalar/input tùy chỉnh, cần xét **constructor, default value và resolver mapping**. Một custom directive `@validate` chỉ có tác dụng nếu framework thực sự thi hành logic; tên directive trong SDL tự nó không đảm bảo behavior.

## 12. Query depth, field count và execution cost

GraphQL cho phép client chọn graph dữ liệu sâu. Một query hợp lệ có thể buộc server thực hiện lượng công việc rất lớn nếu schema có relation đệ quy.

```graphql
query {
  viewer {
    projects {
      members {
        projects {
          members {
            id
          }
        }
      }
    }
  }
}
```

Các lớp kiểm soát bổ sung:

| Giới hạn | Bảo vệ điều gì? | Giới hạn của biện pháp |
| --- | --- | --- |
| Max query document bytes | Chặn input document rất lớn trước parse | Không đo được chi phí resolver |
| Max AST tokens/nodes | Hạn chế parse/validate workload | Không chặn N+1 ở backend |
| Max selection depth | Hạn chế graph lồng sâu | Query nông vẫn có thể gọi nhiều field |
| Max aliases/field selections | Hạn chế fan-out cùng level | Cần xem fragments và paths |
| Operation cost budget | Ước lượng effort theo field/list multipliers | Cost estimate không luôn bằng chi phí DB thực |
| Max list/page size | Tránh trả danh sách quá lớn mỗi field | Nhiều list qua aliases vẫn tốn nhiều |
| Backend timeout | Ngăn một query giữ DB/worker quá lâu | Phải cancel operation thực, không chỉ HTTP |
| Per-user/tenant rate & concurrency | Giảm tổng khối lượng đồng thời | Không thay semantic validation |
| Output bytes/stream cap | Chặn response quá lớn | Không hoàn nguyên CPU đã dùng trước đó |

Một nguyên tắc vận hành quan trọng là dùng **nhiều ngân sách kết hợp**, không coi “đã giới hạn depth 8” là an toàn. Một query depth 2 có thể truy xuất hàng trăm alias, mỗi alias yêu cầu 100 record, mỗi record lại làm một query DB.

### Cost model phải tính multiplier của list

Nếu field `products(first: PageSize)` được cấp tối đa 100 và item có nested relations, có thể ước tính chi phí dựa trên `first` hoặc các số lượng dự kiến. Nhưng một chiến lược N+1 không được batch, hoặc dữ liệu thực có fan-out cao, có thể tốn nhiều hơn model. Nên đo telemetry thực, dùng DataLoader/batching đúng cách và giới hạn số record xử lý.

### Complexity calculation nên fail closed

Nếu server không phân tích được operation hoặc gặp field có chi phí chưa định nghĩa, không tự gán `0` cost rồi cho chạy tùy ý. Một số framework hỗ trợ validation rules hoặc query-cost plugins, nhưng API/config thay đổi theo phiên bản; lựa chọn phải được kiểm thử trên stack thật.

## 13. Aliases, fragments, batching và persisted operations

### 13.1. Aliases có thể nhân số lần gọi resolver

```graphql
query MultipleProducts {
  a: products(input: { first: 100 }) { id }
  b: products(input: { first: 100 }) { id }
  c: products(input: { first: 100 }) { id }
}
```

Từng `first` hợp lệ trong range nhưng **tổng workload** có thể gấp nhiều lần một lời gọi. Cần giới hạn aliases hoặc dự toán chi phí theo **số instance field thực thi**, không chỉ tên field duy nhất.

### 13.2. Fragments và directives

Một GraphQL document có thể dùng fragment để tái sử dụng selection sets, thậm chí có fragment phức tạp. GraphQL validation chuẩn có quy tắc phát hiện fragment cycles, nhưng một query hợp lệ vẫn có thể mở rộng selection thành lượng công việc lớn. Cost analyzer phải xem **fragment spreads, inline fragments, aliases và directives** đúng cách.

Các directive `@include`/`@skip` và variable conditions có thể thay đổi nhánh thực thi. Nếu validator ước lượng theo worst-case, giải thích trade-off; nếu ước lượng theo biến, phải tính chính xác sau coercion và không để user lách quota.

### 13.3. HTTP batching và nhiều operations

Một request HTTP có thể mang nhiều GraphQL operations hoặc một số server hỗ trợ **batched requests**; không phải mọi server đều bật tính năng này. Nếu bật, phải giới hạn:

- Số operation trong một batch.
- Tổng cost/bytes/thời gian của cả batch.
- Số alias và nested fields ở từng operation.
- Rate/concurrency theo principal/tenant.
- Chính sách **mutation side effects** và idempotency khi retry.

Không chỉ đếm “một HTTP request” rồi cấp ngân sách như cho một operation nhỏ.

### 13.4. Persisted queries khác operation allowlist

**Persisted queries** có thể lưu query document trên server và để client tham chiếu bằng hash/ID, giảm băng thông. Nhưng **automatic persisted query caching** (APQ) tự nó không chứng minh chỉ những operation được phê duyệt mới chạy: tùy server, client có thể gửi query mới để đăng ký vào cache.

Nếu API yêu cầu chỉ chạy operation biết trước, hãy dùng **strict persisted-operation allowlist** (enforce chỉ document đã duyệt) và kiểm tra authorization/cost/variables riêng. Hash của một document **không** xác minh quyền đối với ID trong variables.

## 14. Introspection, errors và API discovery

GraphQL có introspection giúp công cụ khám phá schema. Một số tổ chức hạn chế introspection trong môi trường production; điều này có thể giảm tiện ích khám phá nhưng **không phải lớp bảo vệ dữ liệu**.

- Một field nhạy cảm có thể vẫn bị gọi nếu caller biết tên, dù introspection tắt.
- Authorization phải kiểm tra ở resolver/service và object-level.
- Không để thông báo lỗi liệt kê SQL source, cấu hình backend, stack trace hoặc secret.
- GraphQL lỗi có thể xuất hiện trong `errors` dù HTTP status là 200 ở một số kiểu execution; client/monitoring phải kiểm tra **GraphQL errors**, không chỉ HTTP code.
- Dùng mã lỗi ổn định (ví dụ `BAD_USER_INPUT`, `UNAUTHENTICATED`, `FORBIDDEN`) mà không tiết lộ chi tiết nhạy cảm về record không có quyền.
- Không dump toàn bộ variables vào log: token, email, query và thông tin khách hàng có thể nằm trong đó.

Một lỗi validation không nên tự động được log như “server bị tấn công”; cần metrics dựa trên mức độ, nguồn và tần suất, tránh để input lỗi tạo log flooding.

## 15. Upload, custom scalars và các ngữ cảnh ngoài GraphQL core

### 15.1. File upload không nằm trong GraphQL core spec

Một số stack hỗ trợ **GraphQL multipart request** và scalar `Upload` thông qua thư viện bổ sung. Cấu hình này tạo một trust boundary **stream/file** bên cạnh GraphQL input types.

Cần kiểm tra:

1. Content type và request/file size tại HTTP layer.
2. Quyền upload theo principal/tenant và số file tối đa.
3. Stream được tiêu thụ một cách có giới hạn, cleanup khi hủy/lỗi.
4. Không dùng filename do client gửi để quyết định filesystem path.
5. Server-generated file ID/storage key, safe create và ACL.
6. MIME/format inspection, AV/sandbox nếu loại file yêu cầu.
7. Chống CSRF phù hợp với cách xác thực và multipart transport của framework; không suy đoán “GraphQL dùng POST nên tự tránh CSRF”.

Nếu không cần upload qua GraphQL, cân nhắc dùng endpoint upload riêng có giới hạn và lifecycle rõ ràng; GraphQL chỉ giữ **file ID đã tạo**.

### 15.2. DateTime, URL, JSON và custom scalar khác

Một scalar được đặt tên `URL` hoặc `DateTime` không tự an toàn. Mọi custom scalar phải định nghĩa:

- Định dạng cú pháp được chấp nhận và normalized output.
- Độ dài/range/precision; timezone/date edge cases.
- Scheme/origin/credential rules với URL theo **sink cụ thể**.
- Hành vi đối với variable/literal và null.
- Những giá trị bị từ chối và cách report lỗi.

Ví dụ một URL hợp lệ cú pháp vẫn có thể gây SSRF nếu resolver đem nó cho backend fetch tùy ý. Scalar URL parsing **không thay thế network/redirect/IP policies ở server**. Tương tự scalar `JSON` có thể nhận object nhưng không xác minh query operator/field authorization.

### 15.3. Input-derived template, regex và shell

Nếu GraphQL resolver chuyển input vào các ngôn ngữ khác:

| Sink tiếp theo | Ví dụ rủi ro | Phòng vệ |
| --- | --- | --- |
| SQL | `where`/`orderBy` nối raw | Bind values, allowlist identifiers/operators |
| NoSQL | Pass raw JSON filter object | Typed predicate builder, operator allowlist |
| Regex | `new RegExp(rawKeyword)` | Literal search hoặc escape đúng regex engine |
| OS command | `exec("tool " + rawValue)` | Argument array và allowlist command/args |
| LDAP/XPath | Ghép raw input vào expression | Binding/escape theo ngữ cảnh, fixed expression |
| HTML/template | Raw string thành markup/template source | Text binding, output encoding/sanitizer theo sink |
| URL/server fetch | URL do caller chọn và backend fetch | Scheme/host/IP/redirect/SSRF policy |
| File path | File name/path từ biến được mở trực tiếp | File ID mapping, root/open-time protections |

**GraphQL type coercion không tự làm các sink này an toàn.** Mỗi bước giải thích input theo một grammar mới cần một ranh giới rõ ràng.

## 16. Logging, audit và schema evolution

### 16.1. Ghi log theo sự kiện có cấu trúc

Nên ghi các field hữu ích như:

```json
{
  "event": "graphql_operation",
  "operationName": "SearchProducts",
  "principalId": "usr_42",
  "tenantId": "tenant_A",
  "documentHash": "sha256:...",
  "estimatedCost": 125,
  "result": "DENIED_LIMIT",
  "durationMs": 12
}
```

Đây là schema minh họa. `principalId` và `tenantId` phải đến từ authentication context; `operationName` là **nhãn do client có thể chọn**, nên chỉ dùng cho telemetry, không tự chứng minh operation có quyền gì.

Không ghi raw variables chứa mật khẩu/token/PII; chỉ ghi field đã được phê duyệt và redaction phù hợp. Log viewer cũng phải encode message đúng HTML/terminal context để tránh log injection/second-order XSS.

### 16.2. Schema evolution có thể mở rộng quyền ngoài dự định

Khi thêm field hoặc enum value:

- Có resolver nào mới trả thông tin nhạy cảm không?
- Một mutation thêm field mới có thể bị mass assignment không?
- `ProductSort` thêm giá trị có chuyển thành raw column/identifier không?
- Custom scalar có thay đổi độ dài/range không?
- Tăng list/page size có khiến cost model lạc hậu không?
- Thêm nested relations có tạo đường truy cập vòng hoặc N+1 mới không?
- Query documents persisted có cần rà lại permission/cost không?

Schema review nên đi cùng kiểm thử quyền và complexity, không chỉ chạy snapshot SDL.

## 17. Kiểm thử GraphQL input validation theo từng lớp

### 17.1. Ma trận kiểm thử

| Ca kiểm thử | Input/điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| Document đúng | Operation hợp lệ, variables đúng | Thực thi theo quyền |
| Sai tên field | Query trường không có trong schema | GraphQL validation từ chối |
| Thiếu argument required | Không truyền `input: ProductSearchInput!` | GraphQL validation từ chối |
| `String!` nhận null | `sku = null` | Variable coercion từ chối |
| Chuỗi rỗng | `keyword = ""` | Business validation từ chối nếu policy cấm |
| `PageSize` hợp lệ | 1, 20, 100 | Coercion thành công |
| `PageSize` ngoài range | 0, 101, số âm | Từ chối ở variable và literal |
| `PageSize` sai type | `"20"`, `1.5`, `null` | Từ chối theo schema/scalar |
| Enum đúng | `NAME_ASC` | Chọn SQL sort fragment trusted |
| Enum sai | `NAME;...` hoặc tên không khai báo | Coercion từ chối |
| Category list rỗng | `[]` | Business validation theo policy |
| Category quá dài | Hơn 20 ID | Business validation từ chối |
| Category sai format | `../secret` | ID validation từ chối |
| Category trùng | Hai ID giống nhau | Từ chối nếu contract yêu cầu unique |
| Filter extra field | `isAdmin` không có trong `InputObject` | GraphQL validation/coercion từ chối |
| Query string có ký tự đặc biệt | Quote, brace, newline trong variable `sku` | Vẫn là giá trị; không đổi query AST |
| SQL-looking keyword | Text giống SQL fragment | Không đổi SQL syntax; parameters được bind |
| SQL wildcard input | `%` hoặc `_` | Literal search theo contract |
| NoSQL operator object | `{ "$ne": null }` cho `ID` | Type coercion từ chối; không pass raw object |
| JSON scalar filter | Query operator lạ | Bị grammar allowlist riêng từ chối |
| Sort identifier injection | Tên cột không thuộc enum | Không đến SQL builder |
| ID thuộc tenant khác | ID hợp lệ về hình thức | Resolver/service từ chối hoặc trả null theo policy |
| Nested sensitive field | `paymentMethods` của customer | Có field-level authorization |
| Mutation privileged field | `role`, `tenantId` thêm vào input | Không map vào entity |
| Omitted vs null | Field update vắng hoặc null | Đúng semantics theo hợp đồng |
| Alias fan-out | Nhiều aliases của list field | Tổng cost/alias quota chặn |
| Deep nesting | Query depth vượt ngưỡng | Reject trước khi chạy resolver |
| Fragments | Nhiều spreads làm tăng field work | Cost model tính đủ |
| Batching | Nhiều operations trong một HTTP call | Giới hạn tổng count/cost |
| High `first` across branches | Mỗi field 100, nhiều field | Tổng cost không vượt quota |
| Query document lớn | Body/AST vượt quota | Chặn trước execution |
| Upload sai/quá lớn | Multipart ngoài policy | Từ chối, cleanup stream |
| Unknown persisted query | Document hash chưa allowlisted | Reject nếu hệ thống yêu cầu strict allowlist |
| Introspection disabled | Query `__schema` | Không được xem là thay thế authorization |
| Error masking | DB query lỗi vì input | Không lộ SQL/stack/connection info |
| Concurrent traffic | Nhiều query nặng một lúc | Rate/cost/concurrency limits có hiệu lực |
| Dependency update | Thay GraphQL/ORM/scalar plugin | Regression test input/permission/cost |

### 17.2. Test custom scalar bằng Vitest

```js
import { describe, expect, it } from "vitest";
import { Kind } from "graphql";
import { PageSize } from "./page-size.js";

describe("PageSize scalar", () => {
  it("chấp nhận khoảng hợp lệ", () => {
    expect(PageSize.parseValue(1)).toBe(1);
    expect(PageSize.parseValue(100)).toBe(100);
  });

  it("từ chối giá trị variable ngoài range", () => {
    expect(() => PageSize.parseValue(0)).toThrow();
    expect(() => PageSize.parseValue(101)).toThrow();
    expect(() => PageSize.parseValue("20")).toThrow();
  });

  it("từ chối inline literal không hợp lệ", () => {
    expect(() => PageSize.parseLiteral({
      kind: Kind.INT,
      value: "101",
    })).toThrow();

    expect(() => PageSize.parseLiteral({
      kind: Kind.STRING,
      value: "20",
    })).toThrow();
  });
});
```

Test này xác nhận scalar có kiểm tra cùng một range ở hai đường parse, nhưng **chưa kiểm tra** service có dùng đúng scalar implementation tại runtime hay không. Cần thêm integration test GraphQL server thật.

### 17.3. Test resolver để đảm bảo SQL parameterization

Với `findProducts` mục 8, có thể dùng DB adapter giả **để quan sát câu query và values** (không dùng để tuyên bố đã kiểm thử DB driver thật):

```js
import { describe, expect, it } from "vitest";
import { findProducts } from "./product-query.js";

describe("product query boundary", () => {
  it("không nối keyword vào SQL text", async () => {
    const calls = [];
    const db = {
      async query(sql, values) {
        calls.push({ sql, values });
        return { rows: [] };
      },
    };

    const keyword = "a' OR '1'='1";
    await findProducts(
      db,
      { principalId: "usr_1", tenantId: "tenant_A" },
      { filter: { keyword }, sort: "NEWEST", first: 20 }
    );

    expect(calls).toHaveLength(1);
    expect(calls[0].sql).not.toContain(keyword);
    expect(calls[0].values).toContain(keyword);
    expect(calls[0].values).toContain("tenant_A");
  });
});
```

**Giới hạn:** đây là unit test cách build query, không khẳng định toàn bộ database injection an toàn. Integration test cần dùng database test với dữ liệu giả, xác nhận scope tenant/owner, câu truy vấn parameterized và lỗi không lộ chi tiết.

### 17.4. Test authorization và complexity

- Dùng ít nhất **hai tenant** với product/customer có ID hợp lệ; query từ tenant A không được lấy dữ liệu của B.
- Kiểm thử nested fields bằng principal có quyền xem object cơ bản nhưng **không có quyền** xem phần nhạy cảm.
- Dùng aliases/fragments tạo nhiều field calls với input hợp lệ và xác nhận **cost gate thực sự từ chối** trước execution.
- Kiểm thử server/batching behavior mà môi trường thật đang hỗ trợ, không giả định mọi framework giống nhau.
- Đối với DataLoader/caching, chạy hai request từ hai principal khác nhau và xác nhận không có cross-user cache leak.
- Với persisted operations, gửi hash không có trong registry và xác nhận đường fallback không cho đăng ký document tùy ý khi policy là strict allowlist.
- Test từ HTTP endpoint, không chỉ gọi scalar/resolver trực tiếp, để bao phủ request size, JSON decode, auth context, GraphQL validation và error masking.

## 18. Fuzzing, monitoring và giới hạn thực thi

### 18.1. Fuzz input mà không tạo workload nguy hiểm

Một bộ kiểm thử có thể sinh **những giá trị nhỏ và có giới hạn** để kiểm tra:

- Null/omitted/empty/long string.
- Ký tự quote, newline, Unicode, backslash trong variables.
- Enum sai và number ngoài range.
- Lists có 0, 1, 20, 21 phần tử.
- Nested input thiếu field, extra field, duplicate field.
- Product IDs thuộc user/tenant khác.
- Query aliases/fragments trong phạm vi độ dài nhỏ để đo budget.

Không chạy các query độ sâu hoặc alias count cực lớn trên production. Dùng môi trường cô lập với CPU/DB quota, tài nguyên giả và deadline.

### 18.2. Quan sát vận hành

Theo dõi theo operation hoặc document hash (sau khi bảo vệ thông tin nhạy cảm):

- Tỷ lệ validation/coercion errors và lỗi authorization.
- Query document bytes, aliases, depth và estimated cost.
- Resolver duration, DB query count, số row scan và N+1 patterns.
- Page size thực, response size và timeout.
- Rate/concurrency theo principal/tenant/IP khi thích hợp.
- Upload bytes, số file, stream cleanup.
- Cache hit/miss và cảnh báo cross-scope access.
- Số lượng errors bị mask; không log raw SQL hoặc secrets.

**Theo dõi không thay thế enforcement.** Một dashboard báo query cost cao sau khi server đã bị nghẽn không bảo vệ được request đang chạy; quota cần được áp trước và trong execution.

## 19. Những hiểu lầm thường gặp

- **“GraphQL schema đã validate nên input không thể gây injection.”** Resolver có thể nối giá trị thành SQL/NoSQL/command/template source.
- **“GraphQL variables là SQL parameters.”** Chúng tách data khỏi **GraphQL document syntax**, không tự parameterize backend query.
- **“`String!` có nghĩa chuỗi không rỗng.”** Non-null không cấm `""` hoặc input quá dài.
- **“`ID!` nghĩa record thuộc user.”** ID coercion không làm authorization.
- **“`[ID!]!` nghĩa danh sách phải có phần tử.”** List có thể rỗng.
- **“Enum tự bảo vệ mọi thao tác sort/filter.”** Enum giới hạn lựa chọn nhưng mapping/backend và quyền vẫn phải đúng.
- **“Custom scalar kiểm tra `parseValue` là đủ.”** Inline literals dùng đường `parseLiteral`.
- **“`PageSize <= 100` đảm bảo query rẻ.”** Aliases, fragments, nested lists và batching có thể nhân chi phí.
- **“Tắt introspection là bảo mật schema.”** Caller biết tên field vẫn có thể truy vấn; cần resolver auth.
- **“Chỉ giới hạn query depth là đủ chống DoS.”** Breadth/fan-out/aliases/N+1 vẫn có thể rất lớn.
- **“Persisted query hash nghĩa là operation được duyệt.”** APQ cache khác strict operation allowlist.
- **“JSON scalar cho filter linh hoạt và vẫn an toàn.”** Nếu đưa raw object vào NoSQL/ORM DSL, user có thể chọn operator trái ý định.
- **“Query valid nên mutation không thể mass assign.”** Input mapping sai vẫn có thể sửa trường đặc quyền.
- **“Một authorization middleware ở `/graphql` đủ cho tất cả fields.”** Nested/object-level permissions cần kiểm tra riêng.
- **“DataLoader cache chỉ cải thiện hiệu năng.”** Cache dùng sai scope có thể làm rò dữ liệu giữa tenant.
- **“HTTP status 200 nghĩa GraphQL request thành công.”** Response có thể mang GraphQL `errors`.
- **“Custom URL scalar chặn SSRF.”** URL parser không kiểm soát toàn bộ redirect/network/IP policy.
- **“GraphQL upload có giới hạn theo `String` hoặc `ID`.”** Multipart upload là bề mặt file/stream riêng.
- **“Một unit test scalar PASS nghĩa production an toàn.”** Cần test server, resolver, DB, cache và quota thực tế.

## 20. Checklist code review: GraphQL input validation

1. Mọi GraphQL operation có dùng schema, parser và validation rules chuẩn trước resolver không?
2. Transport có giới hạn request body bytes, content type, số operations và rate/concurrency không?
3. Có ưu tiên `InputObject`/`Enum`/scalar hẹp thay vì `JSON`, `String` chứa raw filter/query DSL không?
4. Các giá trị `String`, `ID`, `Int`, `Float`, `List` có **business length/range/format/collection-size checks** không?
5. Custom scalar có kiểm tra đồng nhất `parseValue`, `parseLiteral` và `serialize` trên version thực không?
6. Default values, omitted, `null` và update semantics có rõ ràng và được test không?
7. Các quy tắc cross-field (ít nhất/mutually exclusive/exactly one) có được enforce trong service/schema không?
8. Client có gửi values qua **GraphQL variables**, tránh nối raw input vào document source không?
9. Nếu client chọn field/sort/filter, mọi lựa chọn cấu trúc có được map từ enum/registry do server duyệt không?
10. Resolver SQL có parameterized queries, còn identifiers/`ORDER BY` fragments đến từ allowlist hằng số không?
11. Resolver NoSQL có xây predicate từ typed values, không pass nguyên JSON operator object từ user không?
12. Field IDs, category IDs, resource IDs có được kiểm tra **owner/tenant/object-level authorization** trước khi trả/sửa không?
13. Nested field resolvers, mutations, subscriptions và DataLoader/cache có áp cùng quyền và isolation không?
14. Mutation DTO có chỉ chứa field client được phép chỉnh, không mass assign entity nội bộ không?
15. Có giới hạn query depth, aliases, field count, fragment expansion, per-operation complexity và list multipliers không?
16. Với HTTP batching, tổng operation count/cost/timeout có được chặn không?
17. Resolver và backend có timeout thực, cancellation, DB query quotas, max rows và response size limits không?
18. Persisted query policy có phân biệt APQ caching với **strict operation allowlist** không?
19. Introspection và lỗi GraphQL có được cấu hình theo nhu cầu nhưng không thay authorization hoặc lộ stack/SQL/secrets không?
20. Upload, URL scalars, file IDs, regex và các sink thứ cấp có chính sách bảo mật **theo đúng ngữ cảnh** không?
21. Logging/telemetry có redaction variables, dùng principal/tenant trusted và giám sát cost/N+1 không?
22. Regression tests có bao phủ malformed values, inline literals/variables, extra fields, aliases, batching, IDOR, nested permission và dependency upgrades không?

**Nguyên tắc cốt lõi:** **GraphQL schema xác định shape, không tự xác định toàn bộ sự cho phép**. Hãy dùng kiểu đầu vào hẹp, enum và variables để giữ dữ liệu không thể trở thành GraphQL source; kiểm tra thêm length/range/cross-field rules và authorization trong resolver/service; parameterize truy vấn backend; giới hạn tổng chi phí document và execution. Một API GraphQL vững chắc phải chứng minh đồng thời **input đúng hợp đồng, dữ liệu được truy cập đúng quyền và workload nằm trong ngân sách**.
