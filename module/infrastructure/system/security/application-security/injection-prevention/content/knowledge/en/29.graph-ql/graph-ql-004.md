# Field allowlist

## Mục tiêu học tập

Sau khi hoàn thành bài học, bạn có thể:

- Giải thích **field allowlist** trong GraphQL: chỉ cho phép client yêu cầu, lọc, sắp xếp hoặc cập nhật các trường đã được ứng dụng cho phép **ở đúng vị trí, loại đối tượng, vai trò và thao tác**.
- Phân biệt bốn phạm vi: **GraphQL schema fields**, **field-level authorization**, **allowlist cho input/filter/sort/update**, và **operation allowlist** (tập truy vấn đã đăng ký).
- Hiểu vì sao **GraphQL schema validation** ngăn chọn field không tồn tại, nhưng **không tự ngăn truy cập field có thật mà caller không có quyền**.
- Nhận ra các cách biểu diễn selection tương đương bằng **aliases, fragments, inline fragments, directives và nested selections**, để không nhầm việc lọc chuỗi hoặc regex với kiểm tra AST đúng.
- Xây lớp ánh xạ **field được phép → field/column do code quản lý** khi lấy dữ liệu từ SQL/NoSQL; dùng parameter binding cho giá trị, không nối GraphQL field name vào cú pháp query.
- Thiết kế resolver có **principal/tenant/resource/field/action authorization**, kiểm soát data minimization, alias amplification, depth/cost limits và error handling.
- Viết ví dụ Schema Definition Language (SDL), JavaScript/TypeScript, SQL, test GraphQL thực tế và checklist code review.

Bài thuộc chương **GraphQL** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module nghiên cứu các lỗi injection khi dữ liệu không tin cậy bị diễn giải thành cú pháp, truy vấn hoặc lệnh (SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection), cùng kỹ thuật tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Trong GraphQL, điểm nhấn là **selection/argument từ client → GraphQL execution → resolver → truy vấn và thao tác backend**. GraphQL có schema và parser riêng, nhưng dữ liệu vẫn phải được kiểm soát ở từng ranh giới.

## 1. Một truy vấn GraphQL chọn các field

Ví dụ schema cho sản phẩm:

~~~graphql
type Query {
  product(id: ID!): Product
}

type Product {
  id: ID!
  title: String!
  price: Int!
  inventory: Int!
}
~~~

Client yêu cầu:

~~~graphql
query ProductView($id: ID!) {
  product(id: $id) {
    id
    title
    price
  }
}
~~~

Variables truyền riêng:

~~~json
{
  "id": "p_123"
}
~~~

GraphQL cho phép caller **chọn các field có trong schema**, nhưng **không có nghĩa caller có quyền đọc mọi field trong schema**. Một quản trị viên có thể được phép xem `inventory`; khách vãng lai có thể chỉ được phép xem `id`, `title`, `price`.

Một vấn đề khác: nếu resolver biến danh sách field được chọn thành chuỗi SQL bằng phép nối, tên field do client kiểm soát có thể ảnh hưởng đến **SQL projection** hoặc các biểu thức xử lý phía sau.

## 2. Field allowlist là gì?

**Field allowlist** là tập những field names hoặc **field paths được phép** tại một ranh giới xác định. Chính sách cần mô tả **field nào, đối tượng nào, hành động nào, principal nào** có thể sử dụng.

Ví dụ:

~~~text
PublicProduct fields được chọn:
  id, title, price

InventoryManagerProduct:
  id, title, price, inventory

Search filters từ client:
  categoryId, priceMin, priceMax

Sort keys từ client:
  PRICE_ASC, PRICE_DESC, NEWEST

Update fields của owner:
  title, description

Server-managed fields:
  ownerId, tenantId, costPrice, internalStatus
  → không được client tự cập nhật
~~~

Có các điểm khác nhau:

1. **Selection allowlist**: field được yêu cầu trong response.
2. **Input allowlist**: field được phép xuất hiện trong filter/sort/create/update.
3. **Field-level authorization**: một field có thể thuộc schema nhưng caller cụ thể vẫn bị từ chối.
4. **Operation allowlist**: chỉ chấp nhận các query/mutation/subscription documents đã được phê duyệt.

Không gộp bốn loại này thành một boolean `allowGraphQL=true`.

## 3. Trust boundary của một request GraphQL

~~~mermaid
flowchart TD
  U["Client query + variables"] --> P["GraphQL lexer/parser"]
  P --> V["Schema validation + operation policy"]
  V --> C["Complexity/depth/alias cost limits"]
  C --> E["GraphQL executor"]
  E --> F["Field resolver"]
  F --> A{"Principal có quyền field + resource?"}
  A -->|"Không"| X["Deny/redact theo contract"]
  A -->|"Có"| M["Field mapping cố định + typed arguments"]
  M --> Q["Parameterized SQL/NoSQL query"]
  Q --> O["Projection tối thiểu và response"]
  U -. "Không được bypass" .-> B["String-built SQL/JS/query/command"]
  B -. "Rủi ro injection" .-> Q
~~~

**Từng tầng có trách nhiệm riêng:** parser đọc syntax; schema validator kiểm field/argument có hợp lệ với type; authorization kiểm người gọi; projection mapping kiểm cú pháp backend; cost control giới hạn lượng công việc.

Một câu query đã vượt qua schema validation vẫn có thể sai quyền, quá tốn tài nguyên hoặc gây injection tại resolver dùng chuỗi không an toàn.

## 4. Schema field khác backend model field

Một bảng cơ sở dữ liệu có thể chứa:

~~~text
products
  id
  tenant_id
  title
  price_cents
  supplier_cost_cents
  internal_memo
  deleted_at
~~~

Không nên đơn giản expose tất cả columns thành GraphQL fields.

Schema public nên có những field được lựa chọn có chủ đích:

~~~graphql
type Product {
  id: ID!
  title: String!
  price: Int!
}
~~~

`tenant_id`, `supplier_cost_cents`, `internal_memo`, `deleted_at` vẫn có thể tồn tại trong backend nhưng **không phải field public**. Với field nội bộ cần cho một nhóm quyền, cân nhắc schema/types khác, hoặc resolver có field authorization rõ ràng.

**Schema là một allowlist tĩnh về những field có thể được chọn qua API**, không tự chứng minh rằng tất cả fields đó phù hợp với mọi user, tenant hoặc ngữ cảnh.

## 5. Ma trận các lớp bảo vệ

| Lớp | Câu hỏi được trả lời | Không thay được |
| --- | --- | --- |
| SDL/schema validation | Field có tồn tại trên type không? | User có quyền đọc field? |
| Selection field policy | Field này có được phép trong operation/role không? | Quyền với record cụ thể? |
| Field-level authorization | User có quyền xem field của resource này? | SQL identifier safety? |
| Input/filter allowlist | User được chọn điều kiện và sort fields nào? | Value validation và query parameters? |
| Operation allowlist | Document này có thuộc tập operation được duyệt? | Authorization tại resolver? |
| SQL/NoSQL safe query APIs | Data có bị diễn giải như backend syntax? | Chính sách fields trong response? |
| Depth/cost/rate limits | Request có nằm trong ngân sách tài nguyên? | Kiểm trường nhạy cảm và tenant isolation? |
| Output encoding | Giá trị có an toàn khi đưa vào HTML/DOM? | Quyền GraphQL hoặc truy vấn backend? |

Những lớp này **bổ trợ**, không có lớp đơn lẻ giải quyết mọi loại injection và information disclosure.

## 6. Schema validation chỉ ngăn field không tồn tại

Nếu schema chỉ có `Product.title` và `Product.price`, request:

~~~graphql
query {
  product(id: "p_123") {
    secretAdminPassword
  }
}
~~~

phải bị từ chối trong bước **GraphQL validation** vì `secretAdminPassword` không tồn tại trên `Product`.

Nhưng nếu schema có:

~~~graphql
type Product {
  id: ID!
  title: String!
  supplierCost: Int
}
~~~

thì request đọc `supplierCost` sẽ **hợp lệ về mặt schema**. Nếu field chỉ dành cho nhân viên, cần field authorization ở resolver/policy layer. Đừng suy rằng “GraphQL tự validate” đồng nghĩa dữ liệu nhạy cảm sẽ được bảo vệ.

Đặc biệt, nếu backend gắn object database chứa nhiều thuộc tính và để **default field resolver** đọc trực tiếp thuộc tính trùng tên, các fields được expose nhầm trong schema có thể trở thành đường rò rỉ dữ liệu.

## 7. Thiết kế schema theo dữ liệu tối thiểu

Một lựa chọn là tách public view ra khỏi internal view:

~~~graphql
type PublicProduct {
  id: ID!
  title: String!
  price: Int!
}

type InventoryProduct {
  id: ID!
  title: String!
  price: Int!
  quantityOnHand: Int!
}

type Query {
  product(id: ID!): PublicProduct
  inventoryProduct(id: ID!): InventoryProduct
}
~~~

Ở đây:

- `product` là entry point public; nó trả `PublicProduct`.
- `inventoryProduct` là entry point có auth policy riêng.
- `InventoryProduct` phải có resolver xác minh quyền khi truy cập, không chỉ vì tên type chứa `Inventory`.
- Nếu object lồng nhau được truy cập từ một path khác, **authorization không được chỉ kiểm một entry point**.
- Public và internal types chia sẻ dữ liệu backend là được, nhưng **không chia sẻ quyền mặc định**.

Tách type giúp review rõ field exposure, nhưng không thay field/resource authorization đối với toàn bộ execution graph.

## 8. Introspection không phải cơ chế cấp hoặc thu hồi quyền

GraphQL có các cơ chế introspection để client khám phá schema được server công bố, ví dụ:

~~~graphql
query {
  __schema {
    types {
      name
    }
  }
}
~~~

Một số server tắt hoặc hạn chế introspection trong production. Điều này có thể giảm khả năng khám phá schema theo một đường thông thường, nhưng:

- **Không xóa** field nhạy cảm khỏi schema.
- **Không ngăn** một request có tên field đã biết.
- **Không thay** authorization trong resolver.
- Có thể ảnh hưởng công cụ phát triển/khả năng tương thích.
- Cần xem yêu cầu sản phẩm trước khi bật/tắt introspection.

Nên xem schema exposure như một quyết định thiết kế và truy cập fields như một quyết định authorization. **Bảo mật bằng cách chỉ giấu tên field không phải bảo mật đủ.**

## 9. Alias: tên hiển thị không phải tên field gốc

GraphQL cho phép aliases:

~~~graphql
query {
  publicName: product(id: "p_123") {
    shownTitle: title
    shownPrice: price
  }
}
~~~

Kết quả có thể có keys `publicName`, `shownTitle`, `shownPrice`, nhưng fields thực là `product`, `title`, `price`.

Một kiểm tra kiểu string:

~~~js
// KHÔNG ĐỦ: tìm substring trong raw query.
if (queryText.includes("supplierCost")) reject();
~~~

có thể **false positive** hoặc **bị bypass** khi người dùng đổi cấu trúc query, fragments, comments, hoặc khi kiểm tra chỉ nhìn response key.

Chính sách field phải dựa trên **validated GraphQL AST và schema field definition**, phân biệt `alias` (response name) với `name` (field thật). Một alias không tạo quyền mới và không được dùng làm tên cột SQL.

## 10. Fragments và inline fragments

Một truy vấn có thể dùng fragment:

~~~graphql
fragment ProductSummary on PublicProduct {
  id
  title
  price
}

query ProductCard($id: ID!) {
  product(id: $id) {
    ...ProductSummary
  }
}
~~~

Hoặc inline fragment theo runtime type:

~~~graphql
query {
  search(query: "áo") {
    ... on PublicProduct {
      id
      title
    }
    ... on PublicCategory {
      id
      name
    }
  }
}
~~~

Nếu một lớp field policy chỉ đi qua selections trực tiếp của operation mà **bỏ qua `FragmentSpread`/`InlineFragment`**, nó có thể **bỏ sót field**. Cần resolve fragment definitions theo document, xác định type conditions đúng với schema và tính cả việc fragment dùng lặp.

Giải pháp ổn định thường là **field authorization tại resolver/schema** và **query policy/AST traversal** đã được kiểm thử đúng GraphQL spec, không phải tự parse bằng regex.

## 11. Directives, variables và execution conditions

GraphQL có execution directives:

~~~graphql
query ProductView($id: ID!, $showPrice: Boolean!) {
  product(id: $id) {
    title
    price @include(if: $showPrice)
  }
}
~~~

Và:

~~~graphql
query ProductView($id: ID!, $hideTitle: Boolean!) {
  product(id: $id) {
    title @skip(if: $hideTitle)
    price
  }
}
~~~

Khi tính policy/cost:

- Không suy rằng `@skip` sẽ luôn bỏ field trước bước security enforcement.
- Một operation allowlist thường cần xem **document shape** và constraints trên variables.
- Authorization phải đúng **khi field thực sự được resolve**.
- Một cost analyzer có thể cần đánh giá conservative worst-case hoặc các rules theo variable values đáng tin cậy.
- Không dùng biến boolean `showSensitive` do client chọn làm **quyền xem field**.

`@include` và `@skip` quyết định **chọn field hay không**, không quyết định user được phép xem nội dung field.

## 12. Nested field paths cần chính sách theo type và resource

Ví dụ:

~~~graphql
query {
  order(id: "o_123") {
    id
    status
    customer {
      id
      email
    }
    lines {
      product {
        id
        supplierCost
      }
    }
  }
}
~~~

Nếu `supplierCost` nhạy cảm, không đủ kiểm ở root operation `order` rồi tin mọi nested selections an toàn. Cần xét:

- `Order.customer.email` có phù hợp role và tenant không?
- `Order.lines.product.supplierCost` có phải field internal không?
- Có path nào khác trả về cùng `Product` object với quyền khác không?
- Resolvers nested có kiểm ownership/tenant hay chỉ tin parent đã được lọc?
- Đối tượng được DataLoader/cache tải từ nhiều tenant có mang principal scope không?

**Field allowlist không chỉ là flat array `["id","name"]`.** Trong GraphQL, field thuộc một **type** và có thể xuất hiện trên nhiều **paths**. Chính sách phải ổn định theo type, action, principal và resource.

## 13. Field-level authorization phải chạy nơi dữ liệu được truy cập

Một ví dụ resolver JavaScript:

~~~js
const resolvers = {
  Query: {
    product: async (_, { id }, ctx) => {
      return ctx.services.products.findVisibleById({
        principal: ctx.principal,
        tenantId: ctx.tenantId,
        productId: id
      });
    }
  },
  Product: {
    supplierCost: async (product, _, ctx) => {
      const allowed = await ctx.permissions.canReadSupplierCost({
        principal: ctx.principal,
        tenantId: ctx.tenantId,
        productId: product.id
      });

      if (!allowed) {
        throw new Error("FORBIDDEN");
      }

      return ctx.services.products.getSupplierCost(product.id);
    }
  }
};
~~~

**Đây là pseudocode nghiệp vụ**: `ctx.services` và `ctx.permissions` phải được triển khai với owner/tenant isolation, safe DB queries và identity đã xác thực phía server.

Chú ý:

- Query resolver kiểm quyền với **record**, field resolver kiểm quyền đọc **field**.
- Nếu `supplierCost` không nên xuất hiện trên public schema thì tốt hơn **không expose nó** ở type public.
- Resolver phải phản ứng an toàn khi không có principal; không tin role/tenant từ GraphQL variables.
- Không mặc định `supplierCost` được trả vì nó là property có sẵn trên database object.
- Chọn GraphQL nullability/error behavior phù hợp nếu field có thể bị từ chối (xem mục 14).

## 14. GraphQL nullability, error và thông tin nhạy cảm

Giả sử:

~~~graphql
type Product {
  title: String!
  supplierCost: Int
}
~~~

Nếu caller không được xem `supplierCost`, server có thể trả `null` kèm lỗi hoặc định nghĩa một policy che field; cách xử lý phải nhất quán với API contract.

Nếu field khai báo `Int!` (non-null) nhưng resolver phát sinh lỗi, GraphQL execution có thể **null-bubble** lên parent có nullable boundary, đôi khi làm mất cả object. Điều này không phải bypass authorization, nhưng có thể gây tác động đến UX hoặc data availability.

Các điểm cần kiểm:

1. Không trả exception với stack trace, SQL query hoặc raw backend data nhạy cảm.
2. Error code phân biệt hợp lý: `FORBIDDEN`/`NOT_FOUND` theo chính sách tránh enumeration.
3. Không hiển thị internal fields trong messages khi validation lỗi.
4. Không che lỗi ở resolver rồi trả một giá trị giả làm sai nghiệp vụ.
5. Nếu field chỉ dành cho admin, cân nhắc không expose nó trong schema public.
6. Test behavior khi permissions thay đổi, field nullable/non-null và nested objects.

**Quy tắc:** `null` không phải cơ chế quyền; **permission check trong resolver/backend** mới là cơ chế quyền.

## 15. Tên field của GraphQL không phải SQL identifier an toàn mặc định

Một resolver có thể cố giảm số cột được đọc bằng cách lấy trực tiếp những tên field do client gửi:

~~~js
// CỐ Ý KHÔNG AN TOÀN về thiết kế SQL projection.
const columns = rawSelectedFields.join(", ");
const sql = "SELECT " + columns +
  " FROM products WHERE id = '" + productId + "'";
~~~

Đây là việc trộn **GraphQL selection syntax** với **SQL source**. Có hai lỗi độc lập:

1. `rawSelectedFields` có thể chứa tên chưa được ánh xạ hoặc không phải backend column hợp lệ.
2. `productId` bị nối trực tiếp vào SQL thay vì dùng parameter binding.

**Parameter placeholders thường chỉ đại diện cho giá trị dữ liệu**, không đại diện cho tên cột, tên bảng hay từ khóa `ORDER BY`. Vì thế cần **allowlist SQL identifiers/order structures** từ code, song song với parameterized values.

GraphQL field name được validate theo schema là một tín hiệu hữu ích nhưng **không tự cho phép** nó trở thành SQL column name. Schema field có thể là calculated field, alias, field cần join hoặc property chỉ có trong service khác.

## 16. SQL projection: ánh xạ field → cột được định nghĩa trước

Ví dụ backend PostgreSQL:

~~~js
const PUBLIC_COLUMNS = Object.freeze({
  id: "p.id",
  title: "p.title",
  price: "p.price_cents"
});

function projectionForPublicProduct(fieldNames) {
  const names = [...new Set(fieldNames)];
  if (names.length === 0 || names.length > 3) {
    throw new Error("Invalid projection");
  }

  const expressions = names.map(name => {
    if (!Object.hasOwn(PUBLIC_COLUMNS, name)) {
      throw new Error("Field not allowed");
    }

    // Ký hiệu SQL được tạo từ literal do code quản lý,
    // không phải từ raw query text.
    return PUBLIC_COLUMNS[name] + ' AS "' + name + '"';
  });

  return expressions.join(", ");
}

async function loadPublicProduct(db, tenantId, productId, fields) {
  const selectClause = projectionForPublicProduct(fields);
  const sql = "SELECT " + selectClause +
    " FROM products p WHERE p.tenant_id = $1 AND p.id = $2";

  const result = await db.query(sql, [tenantId, productId]);
  return result.rows[0] ?? null;
}
~~~

Trong ví dụ, `fields` **phải là logical field names thu được từ một đường xử lý GraphQL đã validate/chính sách kiểm soát**, không phải raw strings từ query hoặc aliases.

Điều kiện bổ sung:

- `tenantId` lấy từ **authenticated server context**, không từ caller tùy chọn.
- `productId` là value, được truyền qua `$2` và kiểm quyền theo record.
- SQL identifiers chỉ đến từ `PUBLIC_COLUMNS` hardcoded.
- Nếu cần `supplierCost`, **không thêm nó vào PUBLIC_COLUMNS** của endpoint public.
- `__typename` là GraphQL meta field, không phải cột `products` để tự mapping.
- Không suy projection bằng regex hoặc chỉ lấy `info.fieldNodes[0].selectionSet`: fragments, aliases, directives và nested selections có thể khiến kết quả sai.
- Code này minh họa cách **serialize SQL identifiers**, không phải implementation hoàn chỉnh của GraphQL AST projection.

Với ORM/query builder, cùng quy tắc: **field/property references phải là những lựa chọn được code cho phép**, không chỉ vì API có hàm `select()` mà raw string đã an toàn.

## 17. Tách public mapping khỏi internal mapping

Một mapping quá rộng:

~~~js
// Không nên dùng chung cho caller public.
const ALL_PRODUCT_COLUMNS = {
  id: "p.id",
  title: "p.title",
  price: "p.price_cents",
  supplierCost: "p.supplier_cost_cents",
  internalMemo: "p.internal_memo"
};
~~~

Dù code dùng SQL literals hardcoded, việc expose cả `supplierCost` và `internalMemo` cho một endpoint public vẫn là **authorization/information disclosure failure**.

Lựa chọn tốt hơn:

~~~js
const PUBLIC_PRODUCT_FIELDS = new Set([
  "id", "title", "price"
]);

const INVENTORY_MANAGER_FIELDS = new Set([
  "id", "title", "price", "quantityOnHand"
]);
~~~

Danh sách field hợp lệ còn phải được **kết hợp với permissions thực**. Ví dụ inventory manager chỉ có quyền trên kho thuộc tenant được phân công; membership role không cấp quyền đọc mọi sản phẩm.

**Type/property allowlist là chính sách có phạm vi**: `Product.price` cho khách có thể hợp lệ trong khi `Product.supplierCost` không hợp lệ, dù cả hai đều ánh xạ tới cột SQL cố định.

## 18. Vì sao tự trích field selections từ AST dễ sai?

Nhiều code thử đọc:

~~~js
// KHÔNG ĐẦY ĐỦ: chỉ thấy selections cấp trực tiếp,
// bỏ fragment spreads, inline fragments và field nodes khác.
const selections = info.fieldNodes[0].selectionSet.selections;
~~~

Đây chỉ là một phần cấu trúc GraphQL. Những phần cần xét khi làm projection/cost/field policy:

- Fragment spreads: `...ProductFields`.
- Inline fragments: `... on Product { ... }`.
- Aliases: `shown: supplierCost` có field thật là `supplierCost`.
- Directives `@include`/`@skip`.
- Các field nodes được merge trong GraphQL execution.
- Type conditions của unions/interfaces và concrete runtime types.
- Nested selection sets và variables.
- Recursive/cyclic fragment definitions phải được GraphQL validator xử lý theo spec.

Cần dùng **GraphQL parser/validator và AST traversal hiểu schema/type context**, hoặc để schema resolvers xác định field nào được thực thi. Không triển khai filter security bằng regex và không tin một traversal thủ công chưa test sẽ bao quát mọi biến thể.

Nếu tối ưu SQL projection là không cần thiết, **cố định danh sách cột ở repository** rồi để GraphQL chọn response fields là một tradeoff có thể dễ audit hơn. Tuy nhiên, vẫn chỉ tải các **cột đã được phê duyệt** và kiểm quyền với dữ liệu nhạy cảm.

## 19. Input fields: filter cho phép field nào?

Ví dụ một API sản phẩm:

~~~graphql
input ProductSearchFilter {
  categoryId: ID
  priceMin: Int
  priceMax: Int
}

type Query {
  products(filter: ProductSearchFilter, first: Int = 20): [Product!]!
}
~~~

Đây là **allowlist tĩnh các input fields**. Client không tự gửi:

~~~graphql
query {
  products(filter: { internalStatus: "HIDDEN" }) {
    id
    title
  }
}
~~~

nếu `internalStatus` không tồn tại trong `ProductSearchFilter`.

Nhưng schema chỉ là điểm đầu:

- `priceMin`/`priceMax` phải được kiểm range và quan hệ `min <= max`.
- `categoryId` phải được kiểm quyền truy cập nếu ID có thể chỉ tới tenant khác.
- `first` phải có maximum rõ, không chỉ default.
- Nếu input là arbitrary JSON scalar, schema không còn mô tả được nested filter fields; cần schema parser/allowlist riêng.
- Không chuyển raw GraphQL filter object trực tiếp thành MongoDB operators, SQL WHERE source hoặc search-engine DSL.

## 20. Sort key allowlist: không ghép tên trường vào ORDER BY

Một schema dùng enum:

~~~graphql
enum ProductSort {
  PRICE_ASC
  PRICE_DESC
  NEWEST
}

type Query {
  products(
    filter: ProductSearchFilter
    sort: ProductSort = NEWEST
    first: Int = 20
  ): [Product!]!
}
~~~

Trong resolver/repository:

~~~js
const SORT_SQL = Object.freeze({
  PRICE_ASC: "p.price_cents ASC",
  PRICE_DESC: "p.price_cents DESC",
  NEWEST: "p.created_at DESC"
});

function orderClause(sort) {
  if (!Object.hasOwn(SORT_SQL, sort)) {
    throw new Error("Unsupported sort");
  }
  return SORT_SQL[sort];
}

async function searchProducts(db, tenantId, {
  sort = "NEWEST",
  first = 20
}) {
  if (!Number.isInteger(first) || first < 1 || first > 100) {
    throw new Error("Invalid pagination size");
  }

  const sql =
    "SELECT p.id, p.title, p.price_cents" +
    " FROM products p WHERE p.tenant_id = $1" +
    " ORDER BY " + orderClause(sort) +
    " LIMIT $2";

  return (await db.query(sql, [tenantId, first])).rows;
}
~~~

Điểm quan trọng: `ORDER BY` lấy **literal SQL fragment đã review**, còn `tenantId`, `first` là **bound values**. Không viết:

~~~js
// KHÔNG AN TOÀN về cấu trúc query.
const sql = "SELECT ... ORDER BY " + args.sortBy;
~~~

Ngay cả khi `sortBy` có dạng `title`, nó không tự được phép sort theo internal field; GraphQL selection allowlist và sort allowlist là **hai danh sách khác nhau**.

## 21. NoSQL: field allowlist vẫn cần dù không có SQL string

Một resolver dùng MongoDB hoặc search DSL có thể chấp nhận:

~~~json
{
  "sortBy": "price",
  "filters": {
    "categoryId": "c_123"
  }
}
~~~

Một anti-pattern là biến toàn bộ object của client thành MongoDB query/projection/sort:

~~~js
// KHÔNG NÊN: raw input shape quyết định backend operators/fields.
collection.find(args.filter).sort(args.sort);
~~~

Nếu client được gửi operator-like keys hoặc arbitrary nested object, có thể xảy ra **NoSQL query injection, query semantics abuse hoặc quyền truy cập field sai**, tùy API.

Thiết kế hẹp:

~~~js
const SORT_MONGO = Object.freeze({
  PRICE_ASC: {priceCents: 1},
  PRICE_DESC: {priceCents: -1},
  NEWEST: {createdAt: -1}
});

function buildMongoProductQuery({categoryId, priceMin}, tenantId) {
  const query = {tenantId, deletedAt: null};

  if (categoryId !== undefined) {
    if (typeof categoryId !== "string" ||
        !/^c_[A-Za-z0-9_-]{1,48}$/u.test(categoryId)) {
      throw new Error("Invalid category");
    }
    query.categoryId = categoryId;
  }

  if (priceMin !== undefined) {
    if (!Number.isSafeInteger(priceMin) ||
        priceMin < 0 || priceMin > 1_000_000_000) {
      throw new Error("Invalid price");
    }
    query.priceCents = {$gte: priceMin};
  }

  return query;
}
~~~

`{$gte: priceMin}` là **operator cố định do code tạo**, còn value được validate thành number. Không spread raw input thành query object. Các field cho projection/sort cũng phải lấy từ mapping do server định nghĩa.

## 22. Mutation input allowlist ngăn mass assignment

Một mutation:

~~~graphql
input UpdateProductInput {
  title: String
  description: String
}

type Mutation {
  updateProduct(id: ID!, input: UpdateProductInput!): Product!
}
~~~

Một client có thể được phép đổi tên sản phẩm, **không** được tự đổi `ownerId`, `tenantId`, `supplierCost` hoặc `isApproved`.

Sai:

~~~js
// KHÔNG AN TOÀN: update cả object raw có thể ghi server-managed fields.
await db.products.update({id}, args.input);
~~~

Ngay cả khi GraphQL input schema đã giới hạn keys, resolver vẫn cần kiểm object/version, và **không dùng một generic DTO chung chứa internal fields** cho mọi role.

Hướng đúng:

~~~js
async function updateProduct(_, {id, input}, ctx) {
  await ctx.permissions.assertCanEditProduct(ctx.principal, id);

  const changes = {};

  if (input.title !== undefined) {
    if (typeof input.title !== "string" ||
        input.title.length < 1 ||
        input.title.length > 120) {
      throw new Error("Invalid title");
    }
    changes.title = input.title;
  }

  if (input.description !== undefined) {
    if (typeof input.description !== "string" ||
        input.description.length > 5000) {
      throw new Error("Invalid description");
    }
    changes.description = input.description;
  }

  // Repository phải thêm tenant/owner constraint ở UPDATE.
  return ctx.services.products.updateAllowedFields({
    id, tenantId: ctx.tenantId, changes
  });
}
~~~

Client không kiểm soát keys ngoài `title`/`description`; handler chỉ chuyển các fields cho phép sang repository. **Kiểm field và action đều cần thiết** để tránh mass assignment.

## 23. Input types khác output types

Một quan niệm sai: nếu người dùng được **đọc** `Product.price`, họ đương nhiên được **sửa** `price`.

Thực tế:

| Field | Có thể đọc? | Có thể filter/sort? | Có thể sửa? |
| --- | --- | --- | --- |
| `id` | Có với resource hợp lệ | Filter theo ID nếu API cho | Không |
| `title` | Có | Có thể filter/sort theo policy | Chủ sở hữu có thể sửa |
| `price` | Có | Có thể sort | Chỉ nhóm quyền phù hợp mới sửa |
| `supplierCost` | Nhân viên được phân quyền | Có thể không cho filter | Có thể chỉ finance mới sửa |
| `tenantId` | Có thể không expose | Chỉ lấy từ context | Không |
| `isApproved` | Có thể expose trạng thái | Có thể không cho sort | Chỉ workflow server |

Tạo **schema/input types riêng** cho create/update/search thay vì truyền raw output DTO ngược lại qua mutation. GraphQL field allowlist phải mô tả **quyền theo thao tác**, không chỉ theo tên.

## 24. GraphQL variables: data binding đúng chỗ

Với một request:

~~~graphql
query ProductById($id: ID!) {
  product(id: $id) {
    id
    title
  }
}
~~~

Variables:

~~~json
{
  "id": "p_123"
}
~~~

GraphQL variables giúp gửi **giá trị** tách khỏi document syntax. Nhưng:

- Variables **không** đại diện cho field names trong selection sets.
- Variables không tự parameterize SQL bên trong resolver.
- Type `ID!` kiểm GraphQL scalar coercion, **không xác minh ID thuộc tenant**.
- Custom scalars có thể có validators, nhưng không thay authorization.
- Không ghép raw user input để tạo dynamic GraphQL document từ client/server khi có thể dùng static query và variables.

Sai:

~~~js
// Không nên ghép user input vào một document GraphQL mới.
const doc = "{ product(id: \"" + rawId + "\") { title } }";
~~~

Đúng hướng:

~~~js
const doc = `
  query ProductById($id: ID!) {
    product(id: $id) { id title }
  }
`;

const variables = {id: rawId};
~~~

**GraphQL variables** bảo vệ ranh giới dữ liệu/document; repository vẫn phải dùng parameterized SQL hoặc structured query và kiểm quyền.

## 25. Operation allowlist và persisted queries

Một hệ thống có thể chỉ cho phép một tập operations đã review, ví dụ:

~~~text
hashA → query ProductCard($id: ID!) { ... }
hashB → query ProductSearch($filter: ProductSearchFilter) { ... }
hashC → mutation UpdateProduct(...) { ... }
~~~

Đó là **operation allowlist**: client chỉ được yêu cầu document có trong registry. Ưu điểm có thể là:

- Giảm bề mặt query shape tùy ý.
- Dễ đặt chi phí tối đa cho operation đã biết.
- Dễ kiểm thay đổi schema và kiểm thử theo operation.
- Có thể giới hạn introspection và arbitrary ad-hoc operations ở production.

**Không nhầm automatic persisted queries (APQ) với enforcement allowlist.** Một triển khai APQ có thể cho client gửi document mới để đăng ký/lưu hash khi cache miss; nếu vẫn cho phép thao tác đó, nó **không** ngăn query tùy ý. Muốn operation allowlisting phải **từ chối những operation chưa được phê duyệt** ở đường nhận request.

Một operation đã được phê duyệt vẫn có thể nhận variables khác nhau: mọi resolver tiếp tục cần authorization, schema/value validation và quota.

## 26. Alias và query batching có thể khuếch đại công việc

GraphQL cho phép nhiều aliases:

~~~graphql
query {
  a: product(id: "p_101") { id title }
  b: product(id: "p_102") { id title }
  c: product(id: "p_103") { id title }
}
~~~

Tất cả field names đều được allowlist, nhưng một request có thể yêu cầu nhiều database reads. Nếu có nhiều nested lists, total work có thể lớn hơn nhiều so với query depth đơn thuần.

Cần:

- Limit số top-level fields, aliases hoặc **execution cost** theo schema.
- Giới hạn `first`, `last`, pagination window; cursor validity.
- Cost theo list multipliers/nesting chứ không chỉ chiều sâu.
- Kiểm request batching, HTTP query arrays và client operation count nếu server hỗ trợ.
- Rate limiting theo principal/API key/tenant và resource action.
- Timeouts, DB query budgets, concurrency/memory limits.
- DataLoader/batching có thể giảm N+1, nhưng không thay data/permission policy.

**Field được phép không đồng nghĩa query được phép chạy với mọi quy mô.**

## 27. Fragments, unions và interfaces trong field policy

Ví dụ:

~~~graphql
interface Node {
  id: ID!
}

type Product implements Node {
  id: ID!
  title: String!
}

type Customer implements Node {
  id: ID!
  email: String!
}

type Query {
  node(id: ID!): Node
}
~~~

Một client:

~~~graphql
query NodeView($id: ID!) {
  node(id: $id) {
    id
    ... on Customer {
      email
    }
  }
}
~~~

`node` là entry point có thể trả nhiều concrete types. Nếu auth chỉ kiểm `Node.id` và quên `Customer.email`, dữ liệu riêng tư có thể bị expose qua inline fragment dù mỗi field đều hợp lệ theo schema.

Cần kiểm quyền **trong resolver cho `Customer.email`** và kiểm tenant/record tại `node` lookup. Không được dựa vào việc caller “không biết type cụ thể” để giấu field; type conditions là syntax chuẩn của GraphQL.

## 28. Federation, subgraphs và các đường truy cập khác

Trong hệ thống có GraphQL gateway/federation:

~~~text
Client
   ↓
GraphQL gateway/schema composition
   ├── Products subgraph
   ├── Orders subgraph
   └── Accounts subgraph
~~~

Các điểm cần kiểm:

1. Public composed schema có chỉ expose những fields cần thiết không?
2. Gateway có field/operation policy theo client không?
3. Các subgraph endpoints có thể được gọi trực tiếp, bỏ qua gateway không?
4. Subgraph có tự xác minh principal/service identity/tenant/quyền không?
5. Header identity/role truyền giữa services có được xác thực, không lấy từ client trực tiếp?
6. Field `Product.supplierCost` có thể được fetch bằng một đường khác mà không có authorization không?
7. Cache và DataLoader có scope principal/tenant đúng không?
8. Schema composition hoặc federation metadata có làm lộ field nội bộ ngoài dự kiến không?

**Không chỉ đặt quyền ở gateway rồi mặc định mọi đường subgraph an toàn** nếu subgraph có thể được gọi độc lập hoặc có nhiều producer. Authorization cần được cưỡng chế ở ranh giới mà dịch vụ còn có thể bị truy cập.

## 29. DataLoader và cache: field được phép nhưng dữ liệu sai principal

GraphQL thường sử dụng DataLoader hoặc cache để giảm số query. Khi đó, một key chỉ chứa `productId` có thể không đủ nếu cùng ID được xử lý dưới **tenant/quyền khác nhau** hoặc dữ liệu từ nhiều nguồn.

Ví dụ rủi ro:

~~~text
Request A: principal=manager, tenant=A
   → load Product p_1 with supplierCost
   → cache shared key "p_1"

Request B: principal=guest, tenant=B
   → load same cache key "p_1"
   → nhận object đã được lưu, field khác biệt về quyền
~~~

Biện pháp:

1. Request-scoped DataLoader nếu thích hợp; không dùng cache toàn cục không phân quyền cho dữ liệu nhạy cảm.
2. Key hoặc cache namespace phải tính đến **tenant, principal hoặc capability scope** khi kết quả phụ thuộc vào chúng.
3. Nếu object cache chứa internal fields, resolver vẫn phải kiểm quyền **trước khi trả field**.
4. Không cho default resolver vô tình lộ toàn bộ object cached qua những fields được expose.
5. Cache invalidation theo thay đổi quyền, tài nguyên và data freshness.
6. Test luân phiên hai user/tenant, thay đổi thứ tự requests và cache warming.

**Caching là một ranh giới quyền**, không chỉ bài toán hiệu năng. Field allowlist ở schema không tự ngăn rò rỉ từ cache dùng sai scope.

## 30. Query complexity và depth: allowlisted fields vẫn có thể bị lạm dụng

Một query hợp lệ có thể đòi hỏi nhiều công việc:

~~~graphql
query {
  categories(first: 50) {
    products(first: 50) {
      reviews(first: 50) {
        author {
          displayName
        }
      }
    }
  }
}
~~~

Nếu mỗi connection được phép trả 50 elements, số elements trung gian có thể tăng rất nhanh. **Không có field nào nằm ngoài allowlist**, nhưng chi phí có thể quá cao.

Các lớp kiểm soát:

- Depth limit và maximum number of selected fields/aliases.
- Cost analysis có trọng số khác nhau cho field thường, resolver tốn DB, nested list và external service.
- List-size caps và pagination bắt buộc; giới hạn `first`, `last`.
- Rate limit và concurrency theo principal/API key/tenant.
- Timeout, DB statement timeout, memory/CPU budgets.
- DataLoader để giảm N+1 queries mà không làm lộ data.
- Operation allowlist khi phù hợp sản phẩm.

Không đặt **một ngưỡng cost cứng** rồi bỏ hoàn toàn theo dõi thực tế: phải kiểm metrics, traffic và tác động của schema mới.

## 31. Directives quyền truy cập không tự bảo vệ nếu không được thực thi

Một codebase có thể định nghĩa directive tùy chỉnh:

~~~graphql
directive @requiresRole(name: String!) on FIELD_DEFINITION

type Product {
  id: ID!
  supplierCost: Int @requiresRole(name: "inventory-manager")
}
~~~

Directive này chỉ là **metadata trong schema** nếu server không cài đặt logic kiểm quyền. Để có hiệu lực, cần code ở resolver/middleware/schema transformer thực thi policy đúng khi resolve field.

Những điểm phải test:

- Directive được gắn vào schema element thực tế sau build/composition.
- Logic authorization được áp lên mọi invocation, kể cả nested fields và aliases.
- Không có resolver khác hoặc subgraph endpoint bỏ qua wrapper.
- Principal/tenant từ trusted context, không từ arguments tự khai.
- Errors/nullable behavior theo contract.
- Có test negative cho khách chưa đăng nhập và user có role nhưng thuộc tenant khác.

**Không dùng annotation như bằng chứng quyền đã được thực thi.** Tương tự với policy DSL, middleware hay plugin auth: kiểm code path thật.

## 32. Error handling, observability và information disclosure

Một GraphQL server có thể đưa lỗi vào trường `errors`:

~~~json
{
  "data": {
    "product": {
      "title": "Áo sơ mi",
      "supplierCost": null
    }
  },
  "errors": [
    {
      "message": "FORBIDDEN",
      "path": ["product", "supplierCost"]
    }
  ]
}
~~~

Đây chỉ là một cách mô tả behavior; schema nullability và executor sẽ ảnh hưởng shape thực tế. Các chính sách cần:

- Không trả raw SQL errors, stack traces, auth tokens hoặc credentials.
- Phân biệt validation errors/permission errors với backend failures để vận hành.
- Không đưa raw query, variables chứa PII, secrets vào logs mặc định.
- Có safe telemetry về operation name/registered operation ID, principal scope, field cost và error category.
- Cẩn trọng với logging **field paths** nếu chính tên đường dẫn hoặc error details có thể tiết lộ cấu trúc nhạy cảm.
- Không dùng khác biệt lỗi một cách vô tình để cho phép enumeration các record thuộc tenant khác.
- Có test user thiếu quyền, resource không tồn tại và resource của tenant khác.

**Không sửa authorization bằng cách chỉ ẩn lỗi.** Resolver phải không trả dữ liệu mà user không được phép xem.

## 33. Output encoding vẫn là ranh giới riêng

Một field `Product.description` có thể là text hợp lệ và người dùng có quyền đọc. Nhưng nếu frontend đưa giá trị vào HTML parser bằng `innerHTML`, vẫn có nguy cơ **XSS/HTML injection**.

Ví dụ:

~~~js
// Dữ liệu GraphQL là text, không phải markup được tin.
descriptionNode.textContent = data.product.description;
~~~

Không nên:

~~~js
// KHÔNG AN TOÀN với HTML không tin cậy.
descriptionNode.innerHTML = data.product.description;
~~~

Tương tự:

- URL fields cần **scheme/origin policy** trước khi gán `href` hoặc redirect.
- CSS values cần chính sách theo CSS grammar.
- Tên file trả từ GraphQL cần contextual encoding khi đưa vào download header, HTML hoặc CSV.
- Text được đưa vào command/query mới phải dùng safe API ở ngữ cảnh mới.
- GraphQL schema và variables **không tự sanitize HTML, SQL, shell hoặc CSV**.

Một request đi qua GraphQL là **một điểm trong luồng dữ liệu**, không phải nhãn “đã an toàn với mọi sink”.

## 34. Quy trình review một GraphQL resolver

Với mỗi field hoặc mutation mới, trả lời:

1. **Schema exposure:** field đã được chủ động cho vào type/interface/union nào?
2. **Principal:** có identity đã xác thực trong context không?
3. **Resource:** field có thuộc record/tenant mà principal có quyền không?
4. **Field policy:** user/role/scope nào có quyền đọc/sửa field?
5. **Input schema:** arguments, filters, sorts, updates có key/type allowlist hẹp không?
6. **Query backend:** cột SQL/NoSQL operators đến từ literals/mapping nào?
7. **Variables:** data values có dùng bound parameters và validation không?
8. **Nested access:** fragments, aliases và related objects có đường khác không?
9. **Cost:** field có thêm DB/network calls, list expansions, subscriptions không?
10. **Caching:** result/DataLoader có phạm vi tenant/permission đúng không?
11. **Errors:** field từ chối có làm rò chi tiết không?
12. **Tests:** có positive, negative, cross-tenant, alias/fragment, depth/cost không?
13. **Federation:** gateway và subgraphs có cùng ràng buộc auth cần thiết không?
14. **Versioning:** thay đổi schema, resolver, role matrix hoặc persisted operations đã có regression tests chưa?

Một checklist chỉ tìm từ khóa `allowlist` trong code không đủ. Phải đi từ **GraphQL document → executor → resolver → backend data/action**.

## 35. Ví dụ kiểm thử GraphQL execution thật bằng graphql-js

Thay vì chỉ test hàm kiểm string, có thể dùng `graphql` với schema thật, nơi field nhạy cảm có resolver riêng.

~~~js
const { buildSchema, graphql } = require("graphql");
const test = require("node:test");
const assert = require("node:assert/strict");

const schema = buildSchema(`
  type Query {
    product(id: ID!): Product
  }

  type Product {
    id: ID!
    title: String!
    supplierCost: Int
  }
`);

const productFields = schema.getType("Product").getFields();
productFields.supplierCost.resolve = (product, args, ctx) => {
  if (ctx.role !== "inventory-manager") {
    throw new Error("FORBIDDEN");
  }
  return product.supplierCost;
};

const rootValue = {
  product: ({id}) =>
    id === "p_1"
      ? {id: "p_1", title: "Áo sơ mi", supplierCost: 42}
      : null
};

async function runQuery(source, role = "guest") {
  return graphql({
    schema,
    source,
    rootValue,
    contextValue: {role}
  });
}

test("khách chỉ đọc field public", async () => {
  const result = await runQuery(`
    query {
      product(id: "p_1") {
        id
        title
      }
    }
  `);

  assert.equal(result.errors, undefined);
  assert.equal(result.data.product.id, "p_1");
  assert.equal(result.data.product.title, "Áo sơ mi");
});

test("schema từ chối field không được định nghĩa", async () => {
  const result = await runQuery(`
    query {
      product(id: "p_1") {
        internalMemo
      }
    }
  `);

  assert.ok(result.errors?.length);
});

test("field có trong schema nhưng guest không có quyền", async () => {
  const result = await runQuery(`
    query {
      product(id: "p_1") {
        title
        supplierCost
      }
    }
  `);

  assert.ok(result.errors?.length);
  assert.equal(result.data.product.supplierCost, null);
});

test("đổi alias không đổi quyền", async () => {
  const result = await runQuery(`
    query {
      product(id: "p_1") {
        secret: supplierCost
      }
    }
  `);

  assert.ok(result.errors?.length);
  assert.equal(result.data.product.secret, null);
});

test("fragment không bỏ qua field authorization", async () => {
  const result = await runQuery(`
    fragment Sensitive on Product {
      supplierCost
    }

    query {
      product(id: "p_1") {
        title
        ...Sensitive
      }
    }
  `);

  assert.ok(result.errors?.length);
});

test("role có quyền thì field được resolve", async () => {
  const result = await runQuery(`
    query {
      product(id: "p_1") {
        supplierCost
      }
    }
  `, "inventory-manager");

  assert.equal(result.errors, undefined);
  assert.equal(result.data.product.supplierCost, 42);
});
~~~

Đây là **test nhỏ cho nguyên tắc**: permission trong ví dụ chỉ dựa vào role. Production cần thêm principal identity, tenant/resource authorization, schema/value validation, data scoping, cache isolation và cost control. Cũng cần kiểm với framework/server wrapper thực tế (GraphQL Yoga, Apollo, Mercurius hoặc stack đã chọn), không chỉ `graphql()` thuần.

## 36. Kiểm thử SQL mapping và input allowlists

Với functions ở các mục trước:

~~~js
test("public projection chỉ cho những field công khai", () => {
  assert.equal(
    projectionForPublicProduct(["id", "title"]),
    'p.id AS "id", p.title AS "title"'
  );

  assert.throws(() =>
    projectionForPublicProduct(["supplierCost"])
  );

  assert.throws(() =>
    projectionForPublicProduct(["title", "internalMemo"])
  );
});

test("sort chỉ nhận enum hợp lệ", () => {
  assert.equal(orderClause("PRICE_ASC"), "p.price_cents ASC");

  for (const sort of [
    "supplierCost",
    "ASC; DROP",
    "PRICE_ASC DESC",
    "__proto__",
    ""
  ]) {
    assert.throws(() => orderClause(sort));
  }
});

test("NoSQL query chỉ chứa fields được code tạo", () => {
  const query = buildMongoProductQuery(
    {categoryId: "c_123", priceMin: 100},
    "tenant-1"
  );

  assert.deepEqual(query, {
    tenantId: "tenant-1",
    deletedAt: null,
    categoryId: "c_123",
    priceCents: {$gte: 100}
  });
});
~~~

Các chuỗi như `"ASC; DROP"` trong unit test chỉ kiểm **chính sách từ chối unknown sort**, không gửi lệnh độc hại vào database. Test repository thực phải xác minh:

- SQL parameterized values, không string concatenate user values.
- Fields/columns từ mapping hằng số.
- `tenant_id` và resource permissions được cưỡng chế.
- Không có cache hoặc error path trả internal fields.
- Queries không vượt latency/row count budget.

## 37. Kiểm thử negative: GraphQL structure và quyền

Một bộ regression test nên gồm:

1. Field không tồn tại: schema validation từ chối.
2. Field nhạy cảm có tồn tại: guest bị từ chối.
3. Alias đổi response key: vẫn bị từ chối.
4. Fragment spread/inline fragment: vẫn bị từ chối.
5. `@include(if:true)` từ client: không mở quyền.
6. Nested field qua type khác: quyền vẫn áp dụng.
7. Interface/union với type condition: quyền vẫn áp dụng trên concrete type.
8. Truy vấn nhiều aliases: cost/alias limit hoạt động.
9. Variables sai type: không thực thi.
10. `first` quá lớn: bị giới hạn.
11. Unknown sort/filter fields: bị schema/allowlist từ chối.
12. Mutation gửi server-managed fields: không ghi được.
13. User A yêu cầu record của tenant B: không được trả.
14. Role hợp lệ nhưng resource ngoài phạm vi: bị từ chối.
15. Unapproved operation hash: bị từ chối nếu bật operation allowlisting.
16. APQ fallback gửi ad-hoc document: không được phép nếu policy yêu cầu allowlist.
17. Direct subgraph endpoint: không bypass auth.
18. Shared cache/DataLoader sau request admin: không rò dữ liệu cho guest.
19. Error messages không có SQL query, stack hoặc secrets.
20. Schema upgrade thay fields/type conditions: chạy lại tất cả test.

**Test phải đi đến resolver/backend**, không chỉ gọi một regex trên GraphQL source.

## 38. Ma trận kiểm thử Field allowlist

| Ranh giới | Tình huống | Kỳ vọng |
| --- | --- | --- |
| Schema | Field không thuộc type | Validation reject |
| Schema | Field nhạy cảm bị expose nhầm | Schema review/contract test phát hiện |
| Selection | Field public | Cho nếu resource được phép |
| Authorization | Field internal với guest | Deny tại resolver |
| Authorization | Internal field với manager của tenant khác | Deny |
| Alias | `secret: supplierCost` | Không vượt quyền |
| Fragment | `...Sensitive` | Không vượt quyền |
| Inline fragment | Truy cập field qua concrete type | Không vượt quyền |
| Directive | `@include(if:true)` | Không tự mở quyền |
| Nested | `order.customer.email` | Kiểm quyền theo type và resource |
| Introspection | Tắt `__schema` | Không xem là thay auth |
| Query variables | `ID!` từ client | Validate value/tenant theo backend |
| SQL projection | Field string ngoài mapping | Reject |
| SQL values | ID, tenant, pagination | Parameter binding / validated values |
| SQL sort | Raw `ORDER BY` string | Chỉ literal mapping |
| NoSQL | Raw filter object có operator keys | Không đưa trực tiếp xuống DB |
| Search | Unknown filter/sort | Reject |
| Mutation | `ownerId`, `tenantId`, `approved` | Không mass-assign |
| Operation allowlist | Hash chưa duyệt | Reject |
| APQ | Client tự đăng ký query mới | Không được nếu yêu cầu allowlist |
| Cost | Nhiều aliases | Budget/rate control |
| Depth | Nested lists lớn | Depth/cost/pagination limits |
| Federation | Direct subgraph access | Không bypass policy |
| Cache | Admin và guest cùng resource key | Không rò cache dữ liệu |
| Errors | Unauthorized field | Không lộ secret/backend details |
| Output sink | HTML/DOM từ GraphQL string | Contextual output handling |
| Cross-tenant | ID thuộc tenant khác | Deny |
| Schema update | Field mới hoặc union type mới | Contract/regression checks |

## 39. Những anti-pattern dễ mắc

| Anti-pattern | Vấn đề |
| --- | --- |
| “GraphQL schema đã validate nên mọi field đều an toàn” | Không kiểm principal/resource |
| Đưa tất cả DB columns vào output type | Lộ internal fields |
| Dùng default resolver đọc private properties | Dễ expose nhầm field |
| Chỉ tắt introspection | Không hạn chế direct field queries |
| Regex tìm tên field trong raw query | Bỏ aliases/fragments/type conditions |
| Lấy `info.fieldNodes[0]` làm toàn bộ projection | Bỏ nhiều selection paths |
| Ghép `selectedFields.join(",")` vào SQL | Field names thành SQL syntax |
| Ghép `args.sortBy` vào `ORDER BY` | Dynamic SQL structure |
| Dùng GraphQL variable để tin SQL đã safe | Backend vẫn cần parameters |
| Spread raw filters sang MongoDB query | Cho client chọn operators/fields |
| Spread raw mutation input vào domain entity | Mass assignment |
| `role` hoặc `tenantId` trong query args là quyền | Client tự khai authority |
| Chỉ kiểm quyền ở root, không nested resolver | Rò related field |
| Tên field được cho phép thì không cần quota | Alias/depth/list amplification |
| APQ tự động đăng ký = operation allowlist | Không có enforcement |
| Cache theo ID nhưng bỏ tenant/scope | Cross-principal disclosure |
| Annotation `@requiresRole` không có executor | Metadata không tự bảo vệ |
| Chỉ đặt quyền tại gateway | Có thể bị bypass qua subgraph |
| Trả raw errors/variables vào logs | Rò dữ liệu nhạy cảm |

## 40. Tình huống tự phân tích

**A — Schema có field `supplierCost` công khai.** Người dùng thường query field này và server trả dữ liệu.

*Phân tích:* Field tồn tại nên GraphQL validation cho qua. Cần loại khỏi public type hoặc field authorization.

**B — Developer dùng `query.includes("supplierCost")`.** Client đổi query sang fragment, alias hoặc representation khác.

*Phân tích:* Regex không hiểu GraphQL semantics. Dùng schema/resolver authorization và AST-aware policy đã kiểm thử.

**C — Resolver tạo `ORDER BY` từ biến `sortBy`.**

*Phân tích:* SQL structure injection/abuse risk. Sort enum được map sang literal SQL do code định nghĩa; values parameterized.

**D — Input cho tìm kiếm là arbitrary JSON object.** Backend chuyển trực tiếp thành MongoDB query.

*Phân tích:* Client có thể điều khiển operators/fields ngoài contract. Dùng typed input fields + backend query builder có allowlist.

**E — Mutation dùng input object làm entity update.**

*Phân tích:* Có thể dẫn tới mass assignment. Tách update input DTO và chỉ map fields được phép, kiểm record quyền.

**F — Query dùng `public: price` và `secret: supplierCost`.**

*Phân tích:* Alias đổi response key, không đổi field authorization. Resolver `supplierCost` vẫn phải deny.

**G — Product thông qua `order.lines.product`.**

*Phân tích:* Auth ở root `Query.product` không áp vào đường nested này. Kiểm quyền tại field/data service.

**H — Server tắt introspection.**

*Phân tích:* Không có nghĩa query tên field đã biết sẽ bị chặn. Cần schema exposure và auth thật.

**I — APQ được bật, nhưng server nhận và ghi cache các query mới.**

*Phân tích:* Đây có thể chỉ là performance caching. Chỉ operation registry **được duyệt và cưỡng chế từ chối ad-hoc operations** mới là allowlist.

**J — Query gồm hàng trăm aliases hợp lệ.**

*Phân tích:* Không có field injection, nhưng cost/DoS risk. Áp cost, depth, aliases, rate, pagination limits.

**K — Gateway kiểm quyền, subgraph nhận request trực tiếp.**

*Phân tích:* Subgraph phải có service auth/field policy hoặc được cô lập mạng đáng tin cậy phù hợp; không mặc nhiên tin gateway là đường duy nhất.

**L — DataLoader dùng cache toàn cục.** Admin vừa xem internal field, guest sau đó có thể nhận cached result.

*Phân tích:* Cache cần scope tenant/principal/permissions; resolver vẫn kiểm quyền khi trả field.

## 41. Checklist cuối bài

- [ ] Các GraphQL types chỉ expose fields thực sự cần thiết.
- [ ] Schema field existence được phân biệt với field-level authorization.
- [ ] Có chính sách cụ thể cho **selection, filter, sort, create/update, operation**.
- [ ] Field nhạy cảm có permission check theo principal/tenant/resource/action.
- [ ] Không tin `role`, `tenantId`, `ownerId` từ variables làm authority.
- [ ] GraphQL SDL output types khác với input/update types.
- [ ] Không cho client chọn DB columns/SQL keywords trực tiếp.
- [ ] SQL identifiers/sort expressions lấy từ mapping code; values dùng parameters.
- [ ] MongoDB/search filters được xây từ allowed keys/operators, không spread raw input.
- [ ] Input fields kiểm type, range, enum, pagination và access control.
- [ ] Mutation chỉ ghi fields nằm trong allowlist; server-managed fields không client-controlled.
- [ ] Không dùng regex để parse GraphQL query.
- [ ] AST/policy layer hiểu aliases, fragments, inline fragments, directives, type conditions.
- [ ] Nested fields/union/interface resolvers có auth không phụ thuộc root path.
- [ ] Không coi tắt introspection là cơ chế authorization.
- [ ] Nếu dùng directives auth, đã thực thi/enforce bằng code và test negative.
- [ ] Nếu dùng persisted operations, có **approved operation registry** và reject ad-hoc operations.
- [ ] Biết APQ có thể không đồng nghĩa operation allowlisting.
- [ ] Query depth, complexity, aliases, pagination, batching và rate được giới hạn.
- [ ] DataLoader/shared cache có principal/tenant/permission scoping.
- [ ] Gateway/federation/subgraphs không có đường bypass field authorization.
- [ ] Có unit test field/SQL mapping và mutation allowlists.
- [ ] Có integration test actual GraphQL executor với alias, fragment, nested field và role.
- [ ] Có negative tests cross-tenant, unknown field, unknown filter, cost abuse.
- [ ] Error handling không lộ SQL, stack, token hoặc PII.
- [ ] GraphQL text fields vẫn được xử lý đúng HTML/URL/CSS/CSV context ở frontend/export.
- [ ] Mọi schema/role/operation registry change đều chạy regression tests.

## 42. Ghi nhớ

- **Field allowlist trong GraphQL** phải được hiểu **theo ngữ cảnh**: field tồn tại trong schema, field được chọn trong response, field được dùng làm filter/sort, field có thể sửa và operation có thể chạy là những quyền khác nhau.
- **GraphQL validation kiểm cú pháp/type, không tự cấp quyền đọc dữ liệu.** Field-level authorization vẫn cần theo principal, tenant, resource và action.
- **Aliases, fragments, inline fragments và directives** làm raw string/regex checks trở nên không đáng tin. Bảo vệ tại schema/resolver và dùng AST-aware tooling khi thật sự cần chính sách theo query shape.
- **Không biến GraphQL field names thành SQL/NoSQL syntax.** Dùng mapping identifiers/operators từ code, bound parameters cho values và allowlist input fields.
- **Operation allowlist khác APQ cache.** Query được phê duyệt vẫn phải kiểm variables, quyền và limits.
- **Allowlisted fields có thể tạo request rất đắt.** Kiểm depth, complexity, pagination, aliases, batching, caching và quota.
- Thiết kế vững chắc là **schema tối thiểu + field/action authorization + input field allowlist + safe backend query construction + complexity budgets + regression tests end-to-end**.
