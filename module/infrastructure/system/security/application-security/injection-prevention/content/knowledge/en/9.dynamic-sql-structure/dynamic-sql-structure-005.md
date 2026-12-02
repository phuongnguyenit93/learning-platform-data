# Dynamic ORDER BY: xây dựng thứ tự sắp xếp động mà không mở đường cho SQL injection

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao `ORDER BY` là một phần của **cấu trúc SQL** và tại sao bind parameter không thể thay thế tùy ý tên cột, biểu thức hay từ khóa `ASC`/`DESC`.
2. Thiết kế hợp đồng API sắp xếp dựa trên các khóa nghiệp vụ có **allowlist**, ánh xạ sang cột hoặc biểu thức SQL cố định và kiểm tra riêng chiều sắp xếp.
3. Viết truy vấn an toàn với một hoặc nhiều khóa sắp xếp, `NULLS FIRST/LAST`, bộ lọc và giới hạn phân trang; bảo đảm kết quả có thứ tự ổn định khi cần phân trang.
4. Nhận diện rủi ro khi sử dụng ORM raw SQL, nhận tên cột từ database, cấu hình đã lưu, hoặc ghép trực tiếp dữ liệu từ client vào `ORDER BY`.
5. Thiết kế kiểm thử xác minh **đúng thứ tự, đúng quyền và tính bất biến của SQL**, không chỉ kiểm tra HTTP status hay ký tự đặc biệt.

Bài thuộc chương **SQL cấu trúc động** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module bao quát các lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi, cùng kỹ thuật tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Chủ đề trực tiếp ở đây là **Dynamic ORDER BY** trong SQL injection: cho phép người dùng chọn cách sắp xếp nhưng giữ quyền quyết định cú pháp SQL ở phía ứng dụng.

## 1. Vì sao ứng dụng cần ORDER BY động?

Một trang danh sách sản phẩm có thể cho phép người dùng chọn:

- **Mới nhất:** sắp theo thời điểm tạo.
- **Tên A–Z/Z–A:** sắp theo tên.
- **Giá thấp đến cao/cao đến thấp:** sắp theo giá.
- **Bán chạy:** sắp theo điểm xếp hạng do hệ thống tính.

Từ góc nhìn người dùng, các lựa chọn chỉ là giá trị biểu mẫu như `sortBy=name` và `direction=asc`. Từ góc nhìn SQL, chúng quyết định **biểu thức nào** được đặt sau `ORDER BY` và **toán tử sắp xếp nào** được sử dụng.

~~~sql
-- Cách sắp xếp mới nhất:
SELECT id, name, price
FROM products
WHERE tenant_id = $1
ORDER BY created_at DESC, id ASC;

-- Cách sắp xếp tên:
SELECT id, name, price
FROM products
WHERE tenant_id = $1
ORDER BY name ASC, id ASC;
~~~

Hai câu SQL có **cấu trúc khác nhau** ở `ORDER BY`. Việc thay đổi cấu trúc có thể là yêu cầu hợp lệ của sản phẩm. Mục tiêu bảo mật là chỉ cho phép các biến thể được lập trình viên định nghĩa, đồng thời giữ mọi **giá trị dữ liệu** đi qua cơ chế bind parameters.

## 2. Cấu trúc của ORDER BY

Trong SQL, một mục sắp xếp có thể bao gồm biểu thức, chiều sắp xếp và quy tắc xử lý giá trị NULL:

~~~sql
SELECT id, name, price
FROM products
ORDER BY price ASC NULLS LAST, id ASC;
~~~

Ở PostgreSQL, ví dụ trên có các thành phần:

| Thành phần | Vai trò | Nguồn được phép trong ứng dụng |
|---|---|---|
| `price` | Cột hoặc biểu thức làm khóa sắp xếp | Chọn từ allowlist do server định nghĩa |
| `ASC` / `DESC` | Chiều tăng/giảm | Chọn từ enum/hằng số cố định |
| `NULLS FIRST` / `NULLS LAST` | Vị trí của NULL | Chọn theo chính sách cố định hoặc enum được kiểm soát |
| `, id ASC` | Khóa phụ để phá hòa | Quy định trong mã nguồn để có thứ tự ổn định |

SQL cũng có thể hỗ trợ alias, số thứ tự biểu thức trong danh sách SELECT, collation hoặc hàm trong `ORDER BY`. Các tính năng đó **không nên được biến thành đầu vào SQL tự do** nếu người gọi chỉ được phép chọn một vài cách sắp xếp.

### Trust boundary

~~~mermaid
flowchart LR
    A["Client: sortBy, direction"] --> B["HTTP parser"]
    B --> C["Schema: kiểu và enum"]
    C --> D["Allowlist: khóa -> biểu thức SQL cố định"]
    D --> E["Query builder tạo ORDER BY"]
    F["Giá trị filter, tenant, limit"] --> G["Bind parameters"]
    E --> H["SQL text"]
    G --> I["DB driver"]
    H --> I
    I --> J[("Database")]
~~~

Nguồn yêu cầu sắp xếp do client kiểm soát; **quy tắc ánh xạ** được kiểm soát trong server. Database nhận câu SQL do code tạo ra và các giá trị được bind riêng.

## 3. Ví dụ dễ bị SQL injection

Đoạn code dùng PostgreSQL và Node.js dưới đây minh họa cách làm nguy hiểm:

~~~javascript
// SAI: sortBy và direction do client gửi.
const sortBy = req.query.sortBy;
const direction = req.query.direction;

const sql =
  "SELECT id, name, price FROM products WHERE tenant_id = $1 " +
  "ORDER BY " + sortBy + " " + direction;

const result = await pool.query(sql, [req.auth.tenantId]);
~~~

Truy vấn có bind parameter cho `tenant_id`, nhưng **toàn bộ phần ORDER BY** vẫn nhận chuỗi tùy ý. Nếu `sortBy` chứa một biểu thức SQL ngoài thiết kế, database có thể diễn giải nó như cấu trúc truy vấn. Dù kết nối database không cho phép nhiều statement trong một lần gọi, việc chèn biểu thức hoặc thay đổi logic sắp xếp vẫn có thể ảnh hưởng đến tính bảo mật và tài nguyên. Không nên coi giới hạn multi-statement là biện pháp phòng ngừa đủ.

Ngoài SQL injection, việc cho phép sắp xếp theo bất kỳ cột nào còn tạo nguy cơ lộ thông tin về trường nội bộ, lỗi phân quyền hoặc truy vấn quá tốn kém.

Một cách khắc phục sai thường gặp:

~~~javascript
// Không giải quyết được vấn đề lựa chọn identifier.
const result = await pool.query(
  "SELECT id, name FROM products ORDER BY $1",
  [req.query.sortBy]
);
~~~

Trong PostgreSQL, `$1` đại diện **giá trị của biểu thức**; nó không tự biến chuỗi `"name"` thành định danh cột `name`. Truy vấn kiểu này không thực hiện sắp xếp theo cột mà người viết kỳ vọng, hoặc có thể bị database từ chối tùy trường hợp. Bind parameters chỉ thay thế những vị trí **giá trị**, không thay thế cú pháp SQL tùy ý.

## 4. Nguyên tắc chính: ánh xạ khóa sắp xếp sang hằng số đáng tin cậy

Thay vì nhận một tên cột SQL, API nên nhận một **khóa nghiệp vụ** có số lượng giới hạn. Ví dụ:

~~~json
{
  "sortBy": "newest",
  "direction": "desc"
}
~~~

Ứng dụng ánh xạ `newest` thành `p.created_at`, `name` thành `p.name`, `price` thành `p.price`. Người dùng không thể gửi một biểu thức SQL mới và buộc server sử dụng nó.

### Ví dụ Node.js và PostgreSQL

~~~javascript
const SORT_COLUMNS = Object.freeze({
  newest: "p.created_at",
  name: "p.name",
  price: "p.price"
});

const SORT_DIRECTIONS = Object.freeze({
  asc: "ASC",
  desc: "DESC"
});

function buildProductQuery({
  tenantId,
  sortBy = "newest",
  direction = "desc",
  limit = 20,
  offset = 0
}) {
  if (
    typeof sortBy !== "string" ||
    !Object.prototype.hasOwnProperty.call(SORT_COLUMNS, sortBy)
  ) {
    throw new Error("Invalid sortBy");
  }
  if (
    typeof direction !== "string" ||
    !Object.prototype.hasOwnProperty.call(SORT_DIRECTIONS, direction)
  ) {
    throw new Error("Invalid direction");
  }
  if (!Number.isInteger(limit) || limit < 1 || limit > 100) {
    throw new Error("Invalid limit");
  }
  if (!Number.isSafeInteger(offset) || offset < 0 || offset > 10000) {
    throw new Error("Invalid offset");
  }

  // Chỉ nội suy các hằng số được chọn từ mapping tĩnh.
  const column = SORT_COLUMNS[sortBy];
  const order = SORT_DIRECTIONS[direction];

  return {
    text:
      "SELECT p.id, p.name, p.price, p.created_at " +
      "FROM products AS p WHERE p.tenant_id = $1 " +
      "ORDER BY " + column + " " + order +
      " NULLS LAST, p.id ASC " +
      "LIMIT $2 OFFSET $3",
    values: [tenantId, limit, offset]
  };
}

const query = buildProductQuery({
  tenantId: req.auth.tenantId,
  sortBy: req.query.sortBy ?? "newest",
  direction: req.query.direction ?? "desc",
  limit: 20,
  offset: 0
});

const result = await pool.query(query);
~~~

Tại đây, `column` và `order` là một trong các **hằng số do mã nguồn quyết định**. Dữ liệu `tenantId`, `limit`, `offset` được bind riêng. Các biểu thức trong `ORDER BY` không nhận nội dung SQL tùy ý từ request.

Lưu ý chi tiết:

1. `Object.prototype.hasOwnProperty.call` đảm bảo chỉ nhận **own key** của mapping, không chấp nhận những tên được kế thừa từ prototype như `constructor`.
2. `sortBy` và `direction` phải có kiểu string; array, object và chuỗi trống đều bị từ chối khi không nằm trong schema.
3. `NULLS LAST` là cú pháp PostgreSQL được ứng dụng cố định trong ví dụ. Nếu cần hỗ trợ database khác, xác định rõ cú pháp và hành vi NULL của hệ đó.
4. `p.id ASC` bổ sung **tie-breaker** khi nhiều sản phẩm có cùng tên, giá hoặc thời điểm tạo. `id` phải là khóa duy nhất trong tập kết quả.
5. `tenantId` phải đến từ phiên/tài khoản được xác thực, không lấy từ hidden form field. Binding chống injection; xác thực quyền là bước độc lập.
6. Các giới hạn `limit` và `offset` nhằm kiểm soát tài nguyên. Với nhiều truy vấn, offset lớn gây tốn chi phí; không nên chỉ dựa vào mức giới hạn trong ví dụ.

### Nếu muốn cho phép chiều mặc định theo từng khóa

Một thiết kế rõ ràng là định nghĩa mỗi lựa chọn sắp xếp thành một cặp `column` và `defaultDirection` cố định. Ví dụ `newest` mặc định `DESC`, `name` mặc định `ASC`. Tránh dùng cùng một quy tắc ngầm khiến UI hiển thị "Mới nhất" nhưng truy vấn chạy `created_at ASC`.

~~~javascript
const SORT_OPTIONS = Object.freeze({
  newest: { column: "p.created_at", defaultDirection: "DESC" },
  name: { column: "p.name", defaultDirection: "ASC" },
  price: { column: "p.price", defaultDirection: "ASC" }
});

function resolveSortOption(sortKey) {
  if (!Object.prototype.hasOwnProperty.call(SORT_OPTIONS, sortKey)) {
    throw new Error("Unknown sort option");
  }
  return SORT_OPTIONS[sortKey];
}
~~~

Giá trị mặc định do code quyết định; nếu API cho phép đảo chiều, vẫn phải kiểm tra `ASC` hoặc `DESC` qua allowlist riêng.

## 5. Vì sao quote identifier chưa đủ?

Một số thư viện cung cấp hàm quote identifier như dấu nháy kép cho tên cột trong PostgreSQL. Quoting đúng cách có thể giữ một chuỗi ở vai trò identifier, nhưng không quyết định **người dùng có được phép chọn identifier ấy hay không**.

Ví dụ, một chức năng cho client lựa chọn mọi tên cột sau khi quote có thể làm lộ cột nhạy cảm qua cách sắp xếp hoặc cho phép truy vấn thực hiện việc không thuộc phạm vi tính năng. Quoting cũng không thể biến một biểu thức SQL tùy ý thành một lựa chọn nghiệp vụ có kiểm soát.

Khi chỉ hỗ trợ ba lựa chọn `newest`, `name`, `price`, cách đơn giản và dễ review nhất là **allowlist khóa nghiệp vụ**. Nếu nghiệp vụ cần tên cột động từ metadata có nguồn đáng tin cậy, hãy sử dụng API identifier của thư viện và kiểm tra cả quyền truy cập cột; phần SQL động vẫn phải được xem là thay đổi cấu trúc.

## 6. Sắp xếp theo nhiều trường

Một bảng quản trị có thể cho phép sắp xếp nhiều cấp: ưu tiên trạng thái, rồi ngày tạo. Khi đó request có thể là:

~~~json
{
  "sort": [
    { "field": "status", "direction": "asc" },
    { "field": "newest", "direction": "desc" }
  ]
}
~~~

Không nối mảng này bằng cách lấy `field` và `direction` nguyên văn. Cần giới hạn **độ dài danh sách**, **trường được phép**, **chiều sắp xếp**, **trùng khóa** và **các field chỉ xuất hiện với quyền phù hợp**.

~~~javascript
const MULTI_SORT_COLUMNS = Object.freeze({
  status: "p.status",
  newest: "p.created_at",
  name: "p.name",
  price: "p.price"
});

const MULTI_SORT_DIRECTIONS = Object.freeze({
  asc: "ASC",
  desc: "DESC"
});

function buildOrderBy(sortList) {
  if (
    !Array.isArray(sortList) ||
    sortList.length < 1 ||
    sortList.length > 3
  ) {
    throw new Error("Invalid sort list");
  }

  const fieldsSeen = new Set();
  const parts = [];

  for (const item of sortList) {
    if (
      item === null ||
      typeof item !== "object" ||
      Array.isArray(item)
    ) {
      throw new Error("Invalid sort item");
    }
    const keys = Object.keys(item);
    if (
      keys.length !== 2 ||
      !keys.includes("field") ||
      !keys.includes("direction")
    ) {
      throw new Error("Unknown sort property");
    }

    const { field, direction } = item;
    if (
      typeof field !== "string" ||
      !Object.prototype.hasOwnProperty.call(MULTI_SORT_COLUMNS, field) ||
      typeof direction !== "string" ||
      !Object.prototype.hasOwnProperty.call(MULTI_SORT_DIRECTIONS, direction) ||
      fieldsSeen.has(field)
    ) {
      throw new Error("Unsupported or duplicate sort");
    }

    fieldsSeen.add(field);
    parts.push(
      MULTI_SORT_COLUMNS[field] + " " +
      MULTI_SORT_DIRECTIONS[direction] + " NULLS LAST"
    );
  }

  // id không phải lựa chọn tự do từ client; luôn là khóa phụ duy nhất.
  parts.push("p.id ASC");
  return "ORDER BY " + parts.join(", ");
}
~~~

Sau khi hàm trả về `ORDER BY` đã được xây từ cú pháp tĩnh, có thể đưa nó vào query builder của server. Giá trị trong `WHERE`, `LIMIT` và `OFFSET` vẫn phải được bind. Với API public, tốt nhất còn có schema validation chuyên dụng trước khi gọi hàm để từ chối nested object/array bất thường.

Nếu mỗi khóa sort có chính sách riêng, ví dụ trường chỉ dùng trong báo cáo tài chính, hãy áp dụng **phân quyền cho sort key**, không chỉ kiểm tra nó tồn tại trong một allowlist toàn hệ thống.

## 7. Tie-breaker: vì sao thứ tự ổn định quan trọng?

SQL **không cam kết thứ tự giữa những hàng có cùng giá trị trong toàn bộ các biểu thức ORDER BY**. Chẳng hạn có 200 sản phẩm cùng giá 100.000; câu `ORDER BY price ASC` chưa quy định sản phẩm nào xuất hiện trước trong nhóm bằng giá.

Với phân trang:

~~~sql
SELECT id, name, price
FROM products
WHERE tenant_id = $1
ORDER BY price ASC
LIMIT 20 OFFSET 20;
~~~

Nếu nhiều sản phẩm bằng giá, kế hoạch truy vấn hoặc biến động dữ liệu có thể khiến các hàng ở ranh giới trang thay đổi. Hậu quả có thể là phần tử lặp hoặc bị bỏ sót khi người dùng chuyển trang.

Thêm khóa duy nhất:

~~~sql
SELECT id, name, price
FROM products
WHERE tenant_id = $1
ORDER BY price ASC NULLS LAST, id ASC
LIMIT $2 OFFSET $3;
~~~

Ở đây, `id` dùng làm **tie-breaker** để tạo thứ tự xác định tại một ảnh chụp dữ liệu nhất định. Nhưng nếu dữ liệu thay đổi giữa các request, `OFFSET` vẫn có thể bị dịch vị trí. Với bảng có lưu lượng ghi cao, hãy xem xét **keyset/cursor pagination**, quy tắc snapshot/transaction phù hợp và cách xử lý hàng được thêm, xóa hoặc cập nhật.

### Lưu ý khi dùng keyset pagination

Nếu thứ tự là `created_at DESC, id DESC` và hai cột đều NOT NULL, truy vấn trang tiếp theo có thể dùng cặp giá trị cuối cùng của trang hiện tại:

~~~sql
SELECT id, name, created_at
FROM products
WHERE tenant_id = $1
  AND (created_at, id) < ($2, $3)
ORDER BY created_at DESC, id DESC
LIMIT $4;
~~~

Điều kiện tuple ở đây phù hợp với **hai khóa đều giảm dần, không NULL** trên PostgreSQL. Với chiều trộn lẫn, NULLS FIRST/LAST, collation đặc biệt hoặc khóa có thể thay đổi, điều kiện con trỏ phải được xây lại đúng ngữ nghĩa, không sao chép công thức một cách máy móc. Cursor cần mang giá trị sort đã được xác minh, được ràng buộc với bộ lọc/người dùng và chống sửa đổi khi có yêu cầu bảo mật.

## 8. NULLS FIRST/LAST: chính sách sắp xếp cũng là cú pháp

Giả sử giá của một số sản phẩm chưa được công bố (`price IS NULL`). Theo PostgreSQL, thứ tự mặc định đặt NULL **cuối với ASC** và **đầu với DESC**, nếu không khai báo `NULLS FIRST/LAST`.

Nếu giao diện luôn muốn đưa giá chưa có xuống cuối, câu lệnh nên quy định rõ:

~~~sql
ORDER BY price ASC NULLS LAST, id ASC
ORDER BY price DESC NULLS LAST, id ASC
~~~

Tùy hệ quản trị, cú pháp và thứ tự mặc định của NULL có thể khác. Nếu API cho phép người dùng chọn vị trí NULL, cũng phải cho chọn qua enum hoặc mapping hằng số, ví dụ `last → NULLS LAST`, `first → NULLS FIRST`. Không nối nguyên `req.query.nulls` vào SQL.

Một cách khác là xây biểu thức `CASE WHEN price IS NULL THEN ...` do server xác định. Tuy nhiên, cần đánh giá chi phí, khả năng dùng index và hành vi với các kiểu dữ liệu khác.

## 9. Biểu thức sắp xếp, collation và alias

Không phải mọi lựa chọn sắp xếp đều tương ứng với một tên cột đơn giản. Có thể cần:

~~~sql
-- Sắp tên không phân biệt hoa thường theo biểu thức cố định:
ORDER BY lower(name) ASC, id ASC;

-- Sắp theo điểm đã tính trong truy vấn:
SELECT id, name, (views * 2 + sales * 3) AS popularity_score
FROM products
ORDER BY popularity_score DESC, id ASC;
~~~

Khi hỗ trợ các lựa chọn này, ánh xạ khóa API đến **biểu thức do code viết sẵn**, chẳng hạn `nameInsensitive → lower(p.name)` hoặc `popular → popularity_score`. Không chấp nhận một field mang tên `expression` rồi chèn SQL tùy ý.

Các vấn đề cần thiết kế rõ:

- **Collation:** thứ tự chữ có thể phụ thuộc locale và cấu hình database. Nếu ứng dụng hỗ trợ locale, chỉ cho phép một tập collation đã cấu hình và được kiểm soát; không bind một tên collation như một giá trị rồi kỳ vọng nó trở thành cú pháp.
- **Alias:** tên alias chỉ nên được chọn trong truy vấn do code tạo; bảo đảm alias tồn tại ở đúng scope.
- **Biểu thức tốn kém:** sắp xếp theo hàm phức tạp có thể khiến database không dùng được index thường; cân nhắc index biểu thức hoặc cột đã tính trước.
- **Giá trị nhạy cảm:** không cho người dùng sắp theo một cột mà họ không có quyền truy cập chỉ vì cột tồn tại.
- **Portability:** cú pháp `NULLS LAST`, collation, cách xử lý alias hoặc function khác nhau giữa SQL dialect.

Nếu một hệ thống hỗ trợ nhiều dialect, nên dùng query builder/ORM có khả năng tạo cấu trúc tương ứng thay vì ghép chuỗi đặc thù của một hệ trong mọi backend.

## 10. Ví dụ với SQLAlchemy: dùng column expression thay vì ghép SQL thô

SQLAlchemy có thể tạo biểu thức ORDER BY bằng các đối tượng cột do ứng dụng kiểm soát. Ví dụ Python (SQLAlchemy Core):

~~~python
from sqlalchemy import (
    create_engine, MetaData, Table, Column,
    Integer, String, Numeric, DateTime, select
)

metadata = MetaData()
products = Table(
    "products",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("tenant_id", Integer),
    Column("name", String),
    Column("price", Numeric),
    Column("created_at", DateTime),
)

SORT_COLUMNS = {
    "newest": products.c.created_at,
    "name": products.c.name,
    "price": products.c.price,
}

def make_statement(tenant_id, sort_key, direction):
    if sort_key not in SORT_COLUMNS:
        raise ValueError("Invalid sort key")
    if direction not in ("asc", "desc"):
        raise ValueError("Invalid direction")

    column = SORT_COLUMNS[sort_key]
    ordered = column.asc() if direction == "asc" else column.desc()

    # NULLS LAST yêu cầu dialect hỗ trợ tương ứng.
    return (
        select(products.c.id, products.c.name, products.c.price)
        .where(products.c.tenant_id == tenant_id)
        .order_by(ordered.nulls_last(), products.c.id.asc())
        .limit(20)
    )
~~~

Điểm an toàn là `SORT_COLUMNS` chứa **column objects** được định nghĩa sẵn, và `.asc()`, `.desc()` được gọi sau khi kiểm tra enum. SQLAlchemy quản lý việc biên dịch biểu thức và binding các giá trị filter. Không thay bằng `text(request.query["orderBy"])`, `literal_column(untrusted_input)` hoặc các API nhận SQL fragment thô.

Lưu ý kiểu ngày và index, phiên bản thư viện và dialect thực tế của dự án. Khi cần phân quyền theo sort key, xác định allowlist theo endpoint/vai trò trước khi xây statement.

## 11. Ví dụ Java với JDBC PreparedStatement

JDBC `PreparedStatement` thường dùng `?` để bind giá trị, không bind tên cột hay từ khóa `ASC`/`DESC`. Vì vậy, với `ORDER BY`, lập trình viên có thể chọn cột và chiều từ enum:

~~~java
enum SortField {
    NEWEST("created_at"),
    NAME("name"),
    PRICE("price");

    final String sqlColumn;
    SortField(String sqlColumn) {
        this.sqlColumn = sqlColumn;
    }
}

enum SortDirection {
    ASC, DESC
}

// field và direction đã được parse/validate thành enum.
String sql = "SELECT id, name, price FROM products " +
    "WHERE tenant_id = ? ORDER BY " +
    field.sqlColumn + " " + direction.name() +
    " NULLS LAST, id ASC";

try (PreparedStatement stmt = connection.prepareStatement(sql)) {
    stmt.setLong(1, authenticatedTenantId);
    try (ResultSet rs = stmt.executeQuery()) {
        while (rs.next()) {
            // Đọc dữ liệu kết quả.
        }
    }
}
~~~

Ví dụ này dùng cú pháp `NULLS LAST` phù hợp với PostgreSQL; với database khác có thể cần cách xử lý tương đương. `field` và `direction` phải là các enum do server parse từ các lựa chọn hợp lệ; không gán chúng bằng chuỗi SQL tùy ý từ client.

## 12. Có thể giữ SQL hoàn toàn cố định bằng CASE và bind sort key không?

Trong một số trường hợp, có thể dùng `CASE` để chọn một **giá trị biểu thức** từ nhiều cột được viết sẵn:

~~~sql
-- PostgreSQL: hai khóa tùy chọn có kiểu trả về được giữ riêng.
SELECT id, name, created_at
FROM products
WHERE tenant_id = $1
ORDER BY
  CASE WHEN $2 = 'name' THEN name END ASC NULLS LAST,
  CASE WHEN $2 = 'newest' THEN created_at END DESC NULLS LAST,
  id ASC;
~~~

Trong ví dụ, `$2` là giá trị enum được bind; cả `name` và `created_at` nằm sẵn trong SQL cố định. Cách này có thể hữu ích khi số lựa chọn ít và chiều sắp xếp cố định. Tuy nhiên:

- `CASE` quyết định **giá trị dùng để sort**, không thể thay một tên cột tùy ý bằng bind parameter.
- Mỗi nhánh `CASE` trong cùng biểu thức phải có kiểu tương thích theo quy tắc của database; không trộn bừa string và timestamp.
- Nếu muốn cả ASC/DESC động, sẽ cần các biểu thức cố định riêng hoặc nhiều nhánh `CASE`, làm truy vấn dài và khó bảo trì.
- Cách viết này có thể hạn chế việc sử dụng index cho `ORDER BY` so với các truy vấn chuyên biệt; cần kiểm tra kế hoạch thực thi khi có dữ liệu lớn.
- Vẫn cần validate `$2` thuộc allowlist và có tie-breaker.

Trong phần lớn API có vài lựa chọn sort, **allowlist biểu thức SQL** hoặc **column expression của ORM** giúp mã dễ hiểu và kiểm soát hiệu năng hơn. `CASE` là một giải pháp có điều kiện, không phải lý do bỏ validation.

## 13. WHERE, LIMIT và OFFSET: bind đúng vị trí

Sắp xếp thường đi cùng filter và phân trang. Trong PostgreSQL, giá trị dùng trong `WHERE`, `LIMIT` và `OFFSET` có thể được bind; cần xác thực kiểu và miền giá trị trước khi sử dụng:

~~~javascript
const status = req.query.status;
if (typeof status !== "string" || !["active", "archived"].includes(status)) {
  return res.status(400).json({ error: "Invalid status" });
}

const limit = 20;  // Giới hạn do backend quyết định hoặc đã validate.
const offset = 0;

const query = {
  text:
    "SELECT p.id, p.name FROM products AS p " +
    "WHERE p.tenant_id = $1 AND p.status = $2 " +
    "ORDER BY p.created_at DESC, p.id ASC " +
    "LIMIT $3 OFFSET $4",
  values: [req.auth.tenantId, status, limit, offset]
};

const rows = await pool.query(query);
~~~

Không dùng `req.query.limit` như một đoạn SQL raw. Nếu nhận từ query string, cần chuyển chuỗi thành số với kiểm tra chặt chẽ, từ chối NaN, số âm, phần thập phân, giá trị quá lớn hoặc ngoài hợp đồng. Việc `LIMIT` được bind không tự ngăn truy vấn quá nặng nếu cho phép giá trị không giới hạn.

Với các hệ quản trị khác, cú pháp phân trang và khả năng bind có thể khác; không chuyển mẫu PostgreSQL sang một dialect khác mà không kiểm tra.

## 14. Dữ liệu từ database và cấu hình báo cáo đã lưu

Một form có thể lưu sở thích sắp xếp vào database:

~~~json
{
  "sortBy": "price",
  "direction": "desc"
}
~~~

Khi job đọc lại bản ghi, **giá trị vẫn là dữ liệu**. Không được lấy `savedReport.sortBy` và `savedReport.direction` rồi nối thẳng vào SQL với lý do dữ liệu đến từ database nội bộ.

Rủi ro **second-order injection** xuất hiện khi dữ liệu bên ngoài được lưu ở thời điểm A và chỉ trở thành cú pháp trong câu SQL tại thời điểm B. Job nên áp dụng lại mapping allowlist theo schema hiện tại, xác minh quyền truy cập tài nguyên và dùng binding cho các giá trị khác.

~~~javascript
// Ví dụ: dữ liệu đã được đọc từ DB nhưng vẫn phải được kiểm tra.
const query = buildProductQuery({
  tenantId: jobTenantId,              // Ngữ cảnh job đã xác thực.
  sortBy: savedReport.sortBy,
  direction: savedReport.direction,
  limit: 50,
  offset: 0
});

await pool.query(query);
~~~

Nếu có nhiều phiên bản cấu hình báo cáo, hệ thống nên chuyển đổi dữ liệu cũ theo schema rõ ràng. Không nên tự lấy một tên cột mới từ cấu hình cũ rồi mặc định rằng nó được phép trong truy vấn hiện tại.

## 15. Alternate encoding và input validation

Client có thể gửi tên sort qua URL query, JSON, form hoặc các API đối tác. Ví dụ `sortBy=%6Eame` qua query URL-encoded có thể được parser giải mã thành `name`. Việc dùng allowlist **sau bước parsing hợp lệ** giúp kiểm tra trên giá trị mà ứng dụng thực sự sử dụng.

Cần chú ý:

- Không tự URL-decode lần nữa sau khi framework đã parse; double encoding có thể làm giá trị đổi nghĩa qua các tầng.
- Chỉ nhận kiểu scalar string cho `sortBy` và `direction`; array, object hoặc duplicate fields phải có chính sách rõ ràng tại parser/schema.
- Không tự trim/lowercase một cách mơ hồ nếu hợp đồng không định nghĩa; nếu cho phép chữ hoa/thường, chuẩn hóa một lần trước khi kiểm tra allowlist.
- Không nhận identifier từ raw JSON object, cấu hình tùy ý hoặc filter DSL mà không ánh xạ lại thành cú pháp tĩnh.
- Tham số hóa các giá trị `WHERE` dù chúng đã qua validation; validation không thay thế SQL binding.

Một chuỗi `"constructor"`, `"__proto__"` hoặc object thay cho string có thể làm lộ lỗi ở code tra cứu mapping không chặt chẽ. Kiểm tra đúng kiểu và own property, hoặc dùng `Map` với các khóa xác định, giúp xử lý nhất quán.

## 16. Phân quyền và hiệu năng của ORDER BY động

### Phân quyền

Khi API cho phép `sortBy`, nó đang cho người dùng chọn **thuộc tính được dùng trong phép so sánh**. Dù câu SQL không trả một cột ra ngoài, việc quan sát thứ tự có thể tiết lộ thông tin tương quan về trường nội bộ. Vì vậy:

1. Chỉ cho phép những trường thực sự cần thiết cho chức năng và quyền của người gọi.
2. Luôn ràng buộc phạm vi tenant hoặc tài nguyên được phép ở `WHERE`.
3. Không chuyển các SQL expression hoặc field names nội bộ thành API public.
4. Với truy vấn đa tenant hoặc các bảng liên kết, dùng tên cột đầy đủ như `p.created_at` để tránh mơ hồ; ràng buộc quyền tại từng join cần thiết.

### Hiệu năng

`ORDER BY` có thể yêu cầu database sort một tập hàng lớn. Tùy điều kiện filter, index, collation và biểu thức, database có thể hoặc không thể dùng index để tránh sort tốn kém.

Ví dụ truy vấn thường gặp:

~~~sql
SELECT id, name, created_at
FROM products
WHERE tenant_id = $1
ORDER BY created_at DESC, id ASC
LIMIT $2;
~~~

Một index có thể cân nhắc cho dạng truy vấn này (PostgreSQL):

~~~sql
CREATE INDEX idx_products_tenant_created_id
ON products (tenant_id, created_at DESC, id ASC);
~~~

Đây là **gợi ý để thử trên dữ liệu thực tế**, không phải lời khẳng định index luôn được dùng hoặc luôn cải thiện hiệu năng. Các truy vấn sort theo `lower(name)` hoặc `price` có thể cần index khác, và việc tạo quá nhiều index làm tăng chi phí ghi dữ liệu.

Khi kiểm tra hiệu năng, dùng `EXPLAIN` hoặc `EXPLAIN ANALYZE` trong môi trường thử nghiệm với tập dữ liệu đại diện; quan sát Sort, Index Scan, rows, thời gian và bộ nhớ. Với PostgreSQL, `EXPLAIN ANALYZE` **thực thi** truy vấn nên chỉ dùng với thao tác thích hợp trên môi trường được phép.

## 17. Kiểm thử ORDER BY động

Đừng chỉ kiểm tra rằng server trả HTTP 200. Một API có thể trả 200 nhưng sắp sai vì `ORDER BY $1` dùng literal, hoặc chỉ đúng với vài bản ghi do dữ liệu trùng khóa.

| Ca kiểm thử | Đầu vào | Kết quả mong đợi |
|---|---|---|
| Khóa mặc định | Không gửi `sortBy` | Dùng `created_at DESC` theo hợp đồng |
| Sắp theo tên | `sortBy=name&direction=asc` | Cột `p.name`, chiều `ASC`, tie-breaker `p.id` |
| Sắp theo giá | `price` + `desc` | Đúng giá giảm dần và chính sách NULL |
| Khóa không tồn tại | `sortBy=private_note` | Từ chối; không đưa chuỗi vào SQL |
| Chuỗi có cú pháp SQL | Một giá trị `sortBy` chứa dấu ngoặc/toán tử | Từ chối vì ngoài allowlist |
| Chiều không hợp lệ | `direction=descending` | Từ chối, không nối raw input |
| Kiểu sai | `sortBy` là array/object/null | Từ chối theo schema |
| Duplicate key | Gửi hai giá trị `sortBy` | Parser/schema xử lý theo chính sách xác định |
| Khóa prototype | `sortBy=constructor` | Không chấp nhận khóa ngoài mapping |
| Nhiều sort key | Danh sách hợp lệ 1–3 khóa | Giữ đúng ưu tiên sắp xếp, thêm id tie-breaker |
| Sort key lặp | Hai mục `name` | Từ chối hoặc chuẩn hóa theo hợp đồng |
| NULL | Giá trị sort có NULL | Kết quả theo `NULLS LAST` đã định nghĩa |
| Hàng trùng giá | Nhiều sản phẩm có giá bằng nhau | Phân biệt bằng khóa `id`, không trôi thứ tự trong cùng snapshot |
| Phân trang | Trang liên tiếp | Không trùng/bỏ sót với tập dữ liệu cố định và thứ tự duy nhất |
| Chéo tenant | Có cùng tên/giá ở hai tenant | Chỉ trả hàng được phép |
| Stored preference | Đọc cấu hình sort từ DB | Vẫn qua allowlist trước khi dựng SQL |
| Đầu vào được encode | `sortBy=%6Eame` qua query URL | Parse thành `name`, kiểm tra allowlist nhất quán |
| Query tốn tài nguyên | Giá trị limit/offset quá lớn | Từ chối hoặc giới hạn theo hợp đồng |

### Unit test cho query builder

Ví dụ sử dụng `node:test`; giả định hàm `buildProductQuery` đã được đưa vào module cần kiểm tra:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

test("maps allowed sort key to fixed SQL fragment", () => {
  const query = buildProductQuery({
    tenantId: 42,
    sortBy: "name",
    direction: "asc",
    limit: 10,
    offset: 0
  });

  assert.match(query.text, /ORDER BY p\.name ASC NULLS LAST, p\.id ASC/);
  assert.match(query.text, /p\.tenant_id = \$1/);
  assert.deepEqual(query.values, [42, 10, 0]);
});

test("rejects arbitrary SQL expression in sortBy", () => {
  assert.throws(
    () => buildProductQuery({
      tenantId: 42,
      sortBy: "lower(p.name)",
      direction: "asc"
    }),
    /Invalid sortBy/
  );
});

test("rejects inherited object property names", () => {
  assert.throws(
    () => buildProductQuery({
      tenantId: 42,
      sortBy: "constructor",
      direction: "asc"
    }),
    /Invalid sortBy/
  );
});

test("rejects unsupported direction", () => {
  assert.throws(
    () => buildProductQuery({
      tenantId: 42,
      sortBy: "price",
      direction: "sideways"
    }),
    /Invalid direction/
  );
});

test("rejects excessive pagination", () => {
  assert.throws(
    () => buildProductQuery({
      tenantId: 42,
      sortBy: "newest",
      direction: "desc",
      limit: 100000
    }),
    /Invalid limit/
  );
});
~~~

Các unit test chỉ kiểm tra hợp đồng của **query builder**. Kiểm thử tích hợp cần dùng database thử nghiệm và dữ liệu được xây có chủ đích: hai bản ghi trùng tên, nhiều giá NULL, giá bằng nhau, hai tenant khác nhau và ít nhất vài trang kết quả. Khi sort theo tên, collation của DB có thể cho thứ tự khác quy tắc sắp chữ của giao diện; kết quả kỳ vọng phải theo đúng cấu hình database hoặc chính sách đã định nghĩa.

### Kiểm tra hành vi cuối

Nên quan sát:

1. SQL text do code tạo chỉ chứa những cột, chiều và biểu thức trong allowlist.
2. Mảng bind chứa đúng tenant, giá trị lọc và tham số phân trang.
3. Kết quả theo đúng chiều và chính sách NULL; tie-breaker có tác dụng.
4. Không thể dùng lựa chọn sort để đọc dữ liệu ngoài tenant hoặc gây truy vấn ngoài phạm vi được phép.
5. Job chạy lại cấu hình báo cáo đã lưu không tạo SQL fragment từ dữ liệu bên ngoài.

## 18. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| `ORDER BY " + req.query.sortBy` | Chuỗi client bị diễn giải thành SQL | Mapping khóa nghiệp vụ sang cột cố định |
| `ORDER BY $1` với giá trị tên cột | Không chọn identifier mong muốn | Allowlist hoặc ORM column expression |
| Chỉ escape dấu nháy trong sortBy | Không giải quyết cú pháp biểu thức ORDER BY | Không chèn raw input vào SQL |
| Chỉ whitelist cột, nối `direction` | Chiều vẫn là điểm nhận cú pháp tùy ý | Kiểm tra riêng `ASC`/`DESC` |
| Whitelist ở root nhưng nhận nested sort array tùy ý | Bỏ sót object, duplicate, nhiều khóa quá mức | Schema đệ quy và giới hạn độ dài |
| Cho phép mọi cột vì đã quote identifier | Mở rộng tính năng vượt quyền và có thể lộ tín hiệu dữ liệu | Allowlist theo endpoint/quyền |
| Dùng `ORDER BY price` khi phân trang nhiều hàng bằng giá | Thứ tự không được xác định hoàn toàn | Thêm khóa duy nhất phá hòa |
| Nối sở thích sort lấy từ database | Second-order injection | Validate/allowlist lại khi dùng |
| Không quy định NULL ordering | Kết quả khác kỳ vọng hoặc khác DB | Chính sách NULL rõ ràng theo dialect |
| Sắp xếp biểu thức quá tốn chi phí | Truy vấn chậm, có thể bị lạm dụng | Chỉ cho phép biểu thức cần thiết; index, quota, limit |
| Cho client gửi `collation` tự do | Dữ liệu đổi thành cú pháp hoặc cách so sánh ngoài thiết kế | Tập collation tĩnh, được kiểm thử |

## 19. Bài tập tình huống

Một ứng dụng quản lý giao dịch có API:

~~~http
GET /transactions?sortBy=amount&direction=desc&pageSize=25
~~~

Cơ sở dữ liệu có các cột `id`, `tenant_id`, `created_at`, `amount`, `status`, `internal_risk_score`. Người dùng thường chỉ được sắp theo `created_at`, `amount`, `status`; riêng nhân viên có quyền phù hợp được phép sắp theo `internal_risk_score`.

Hãy thiết kế:

1. Schema đầu vào: sort key và direction là enum, pageSize nguyên trong khoảng 1–100, cấu trúc request không cho phép giá trị array/object bất ngờ.
2. Allowlist phân theo quyền: user thường không thể chọn `internal_risk_score`; admin có quyền phù hợp có thể chọn qua khóa nghiệp vụ riêng.
3. Query builder: ánh xạ khóa thành cột SQL cố định; dùng bind cho `tenantId` và `pageSize`; không nhận raw identifier.
4. Quy tắc NULL và tie-breaker: `ORDER BY amount DESC NULLS LAST, id ASC` cho trường hợp sort theo số tiền.
5. Kiểm thử: cùng amount, nhiều hàng NULL, request chéo tenant, sort key có nội dung giống biểu thức SQL và trường sort chỉ admin được dùng.
6. Hiệu năng: kiểm tra kế hoạch truy vấn cho ba sort phổ biến, mức dữ liệu lớn và phương án phân trang nếu offset ngày càng sâu.

Sau đó mở rộng API cho hai khóa sắp xếp. Định nghĩa rõ thứ tự ưu tiên, giới hạn số khóa, cách xử lý duplicate và cách sinh một tie-breaker duy nhất. Không để người dùng tự gửi một mảnh `ORDER BY` hoàn chỉnh.

## 20. Câu hỏi tự kiểm tra

1. Vì sao bind parameter cho `WHERE` không tự bảo vệ phần `ORDER BY` nếu phần đó vẫn nối chuỗi từ request?
2. Tại sao `ORDER BY $1` với tham số `"name"` không tương đương `ORDER BY name`?
3. Phân biệt một khóa API `"newest"` và tên cột SQL `p.created_at`. Thành phần nào quyết định ánh xạ?
4. Vì sao phải validate `direction` riêng dù `sortBy` đã thuộc allowlist?
5. Khi `price` có nhiều NULL, cần lựa chọn nào để giao diện có hành vi nhất quán?
6. Nếu có nhiều hàng cùng giá, việc thêm `id` làm tie-breaker cải thiện phân trang ra sao và chưa giải quyết vấn đề nào?
7. Tại sao sort key lấy từ cấu hình đã lưu trong database vẫn cần kiểm tra lại?
8. Vì sao quote identifier đúng cách vẫn không thay thế được giới hạn những cột người dùng có quyền chọn?
9. Với SQLAlchemy, cách dùng column expression khác việc truyền SQL fragment dạng text do client kiểm soát ở điểm nào?
10. `CASE` trong `ORDER BY` có thể dùng bind giá trị thế nào, và giới hạn về kiểu dữ liệu/hiệu năng là gì?
11. Khi nào sắp xếp theo `lower(name)` có thể cần index khác so với sắp theo `name`?
12. Kiểm thử tích hợp nào chứng minh truy vấn vừa tránh SQL injection, vừa sắp đúng với dữ liệu trùng khóa và đúng phạm vi tenant?

## Kết luận

**Dynamic ORDER BY** là nhu cầu hợp lệ nhưng chạm vào **cấu trúc thực thi SQL**. Không thể dùng bind parameters để biến một chuỗi tùy ý thành tên cột hoặc chiều sắp xếp. Hãy nhận khóa nghiệp vụ, kiểm tra schema và quyền, ánh xạ qua allowlist sang cột/biểu thức SQL do code định nghĩa, rồi dùng bind parameters cho các **giá trị** trong filter và phân trang. Với nhiều khóa hoặc dữ liệu có NULL, phải quy định thứ tự, tie-breaker và ngữ nghĩa rõ ràng. Kiểm thử cần theo dõi cả SQL được xây, dữ liệu bind, kết quả sắp xếp, quyền truy cập, hiệu năng và luồng dữ liệu đã lưu được sử dụng lại.
