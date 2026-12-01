# Parameterize data: tách dữ liệu khỏi cú pháp để phòng chống injection

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **parameterization** là gì, vì sao nó giảm nguy cơ injection và tại sao một chuỗi đã đi qua validation vẫn cần được truyền dưới dạng dữ liệu.
2. Viết truy vấn SQL bằng **prepared statements/bind parameters**; phân biệt giá trị có thể bind với định danh SQL hoặc cấu trúc truy vấn phải được chọn bằng mã nguồn đáng tin cậy.
3. Xử lý an toàn các trường hợp tìm kiếm với `LIKE`, danh sách `IN`, bộ lọc tùy chọn, sắp xếp động và truy vấn được sử dụng lại trong job.
4. Áp dụng cùng nguyên tắc phân tách dữ liệu và cú pháp cho NoSQL, OS command, LDAP, XPath, template, HTML và hệ thống dùng LLM, đồng thời nhận biết sự khác biệt của từng API.
5. Thiết kế kiểm thử xác minh dữ liệu không làm đổi cấu trúc lệnh/truy vấn, kể cả dữ liệu chứa ký tự đặc biệt, dữ liệu từ database và dữ liệu sau nhiều bước decode.

Bài thuộc chương **Nguyên tắc phòng thủ** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Phạm vi module là phòng tránh tình huống dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi, bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection. Ở đây, trọng tâm là nguyên tắc **Parameterize data**: thành phần đáng tin cậy quyết định cấu trúc, còn giá trị do bên ngoài kiểm soát được chuyển riêng như dữ liệu.

## 1. Parameterization là gì?

Giả sử một ứng dụng tra cứu sản phẩm theo tên. Câu truy vấn có hai loại thông tin:

- **Cấu trúc:** câu lệnh `SELECT`, bảng `products`, điều kiện `WHERE`, tên cột `name` và cách kết hợp các điều kiện.
- **Dữ liệu:** tên sản phẩm mà người dùng muốn tìm, chẳng hạn `O'Neil notebook`.

Nếu ứng dụng nối tên sản phẩm trực tiếp vào chuỗi SQL, ký tự nháy đơn có thể bị SQL parser hiểu như dấu kết thúc chuỗi. Nội dung đầu vào được đặt vào **cùng miền cú pháp** với mã truy vấn.

Parameterization giải quyết vấn đề bằng cách giữ cấu trúc truy vấn do code xác định và truyền giá trị riêng biệt đến driver hoặc API của bộ thông dịch. Trong SQL, cách này thường gọi là **bind parameter**, **parameterized query** hoặc **prepared statement** tùy API và cơ chế thực thi.

~~~text
Mẫu truy vấn do code quyết định:
SELECT id, name FROM products WHERE name = $1

Giá trị được bind:
$1 = "O'Neil notebook"

Kết quả:
SQL parser áp dụng cú pháp của mẫu truy vấn;
giá trị bind được dùng làm dữ liệu để so khớp.
~~~

Với API parameterization đúng, những ký tự như dấu nháy, dấu chấm phẩy, ngoặc hoặc từ khóa SQL **không được phép biến cấu trúc truy vấn đã chuẩn bị thành cú pháp khác**. Chúng vẫn có thể là dữ liệu không hợp lệ theo nghiệp vụ; việc đó được quyết định bởi validation riêng.

### Ba khái niệm cần tách biệt

| Cơ chế | Câu hỏi cơ chế giải quyết | Ví dụ |
|---|---|---|
| **Input validation** | Giá trị có đúng kiểu, định dạng, độ dài, tập lựa chọn và quy tắc nghiệp vụ không? | `quantity` là số nguyên từ 1 đến 99 |
| **Parameterization** | Giá trị có bị bộ thông dịch xem thành cú pháp của lệnh/truy vấn không? | `name = $1` với `[name]` |
| **Authorization** | Người gọi có quyền truy cập tài nguyên hoặc thực hiện thao tác không? | `tenant_id` lấy từ phiên đã xác thực |

Một tên người có dấu nháy đơn có thể hợp lệ; việc cấm dấu nháy không phải giải pháp cốt lõi cho SQL injection. Ngược lại, một câu SQL được parameterize đúng vẫn có thể trả dữ liệu của tenant khác nếu thiếu điều kiện phân quyền.

## 2. Trust boundary: dữ liệu có thể đi từ đâu đến đâu?

Không chỉ form input mới là dữ liệu không tin cậy. Một giá trị được lưu trong database, đồng bộ từ API đối tác, nhận từ queue hay trích xuất từ tài liệu vẫn có thể được tái sử dụng trong ngữ cảnh mới.

~~~mermaid
flowchart LR
    A["Form / API / CSV / đối tác"] --> B["Parse và kiểm tra kiểu"]
    B --> C["Service nghiệp vụ"]
    D[("Database / cache / queue")] --> C
    C --> E{"Nơi sử dụng"}
    E --> F["SQL: giá trị bind"]
    E --> G["NoSQL: query builder"]
    E --> H["OS: executable + arguments"]
    E --> I["HTML/template: dữ liệu được encode"]
    E --> J["Agent/LLM: dữ liệu có giới hạn quyền"]
    F --> K["Kiểm tra quyền tại backend"]
    G --> K
    H --> K
    I --> K
    J --> K
~~~

Ở mỗi điểm cuối, dữ liệu cần được truyền qua cơ chế phù hợp với ngữ pháp và quyền của thành phần tiêu thụ. Một API có tham số không tự động bảo đảm an toàn nếu tham số ấy lại đại diện cho **mã nguồn**, **tên cột**, **biểu thức**, **đường dẫn thực thi** hoặc **lời chỉ dẫn có quyền cao**.

## 3. SQL injection: nối chuỗi và bind parameter

Xét một API tìm tên người dùng theo tenant. Đây là cách viết dễ gây injection:

~~~javascript
// SAI: userName và tenantId bị nối trực tiếp vào chuỗi SQL.
const userName = req.body.userName;
const tenantId = req.auth.tenantId;

const sql =
  "SELECT id, user_name FROM users WHERE tenant_id = " +
  tenantId + " AND user_name = '" + userName + "'";

const result = await pool.query(sql);
~~~

Ngay cả khi `tenantId` do server tạo, một trường được nối vào câu SQL theo cách tương tự sẽ khiến việc duy trì truy vấn an toàn trở nên mong manh. Một giá trị có dấu nháy đơn cũng đủ làm lỗi cú pháp. Đừng đánh giá an toàn dựa vào việc đã kiểm tra một danh sách ký tự cấm.

Với PostgreSQL và thư viện `pg`, dùng mẫu SQL cố định và mảng giá trị:

~~~javascript
const userName = req.body.userName;
if (typeof userName !== "string" || userName.length > 100) {
  return res.status(400).json({ error: "Invalid userName" });
}

// req.auth là kết quả xác thực phía server, không lấy từ trường hidden.
const tenantId = req.auth.tenantId;

const result = await pool.query(
  "SELECT id, user_name FROM users " +
    "WHERE tenant_id = $1 AND user_name = $2",
  [tenantId, userName]
);
~~~

Trong ví dụ này:

1. SQL text chứa các placeholder `$1`, `$2` tại vị trí **giá trị**.
2. `tenantId` và `userName` nằm trong một mảng riêng, theo đúng thứ tự placeholder.
3. Driver truyền các tham số theo giao thức/API của database; không cần developer tự thêm nháy đơn.
4. Giá trị `O'Neil` sẽ được so sánh như chuỗi văn bản.
5. Phạm vi tenant được ràng buộc bằng điều kiện truy vấn, song backend vẫn phải xác thực người gọi có quyền sử dụng tenant đó.

**Lưu ý kỹ thuật:** một API parameterized query có thể dùng statement chuẩn bị ở server, binding theo giao thức driver hoặc cơ chế tương đương do driver triển khai. Không nên coi mọi thư viện đều giữ một prepared statement lâu dài trên server. Điều quan trọng đối với chống injection là **API đảm bảo tách giá trị khỏi cấu trúc SQL**, không phải việc đặt tên hàm là `prepare` hay `execute`.

### Chu trình chuẩn bị và thực thi

~~~mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant Driver as Database driver
    participant DB as SQL engine
    App->>Driver: query(SQL cố định, danh sách giá trị)
    Driver->>DB: Chuẩn bị/parse cấu trúc truy vấn
    DB-->>Driver: Biết vị trí tham số và kiểu
    Driver->>DB: Bind giá trị và thực thi
    DB-->>Driver: Hàng kết quả
    Driver-->>App: Hàng kết quả
~~~

Sơ đồ mô tả các bước **về mặt khái niệm**; driver hoặc hệ quản trị có thể gộp hoặc thực hiện bước này theo giao thức riêng. Nó thể hiện ranh giới quan trọng: giá trị được truyền như tham số, không được lập trình viên dùng để xây lại mã SQL.

## 4. Parameterization không thay thế tên bảng, tên cột và từ khóa SQL

Một điểm dễ nhầm là cố bind một tên cột:

~~~javascript
// SAI VỀ NGỮ NGHĨA: $1 là giá trị, không phải tên cột.
await pool.query(
  "SELECT id, name FROM products ORDER BY $1",
  ["created_at"]
);
~~~

Trong PostgreSQL, `ORDER BY $1` không làm cho `$1` trở thành định danh cột `created_at`. Nó là một biểu thức giá trị, nên không thực hiện sắp xếp theo cột mà ứng dụng mong muốn. Với các SQL dialect khác, API có thể báo lỗi hoặc có hành vi khác; không nên dựa vào sự suy đoán.

Vì identifier và từ khóa thuộc **cú pháp**, ứng dụng cần chọn chúng từ một tập hằng số đáng tin cậy:

~~~javascript
const SORT_COLUMNS = Object.freeze({
  newest: "created_at",
  name: "name",
  price: "price"
});

const SORT_DIRECTIONS = Object.freeze({
  asc: "ASC",
  desc: "DESC"
});

const { sortBy, direction } = req.body;

if (
  typeof sortBy !== "string" ||
  !Object.prototype.hasOwnProperty.call(SORT_COLUMNS, sortBy) ||
  typeof direction !== "string" ||
  !Object.prototype.hasOwnProperty.call(SORT_DIRECTIONS, direction)
) {
  return res.status(400).json({ error: "Invalid sort options" });
}

const orderColumn = SORT_COLUMNS[sortBy];
const orderDirection = SORT_DIRECTIONS[direction];

const result = await pool.query(
  "SELECT id, name, price FROM products " +
    "WHERE tenant_id = $1 ORDER BY " +
    orderColumn + " " + orderDirection,
  [req.auth.tenantId]
);
~~~

Phép nối chuỗi cuối cùng chỉ sử dụng **hằng số do mã nguồn cung cấp**; hai lựa chọn từ request không bao giờ được chèn nguyên văn vào SQL. Với tên bảng phân vùng, schema, cột báo cáo hoặc điều kiện động, cần áp dụng cùng nguyên tắc. Một số driver có hàm quote identifier, nhưng quoting không thay thế **kiểm soát lựa chọn được phép** và kiểm tra quyền.

## 5. Dữ liệu trong LIKE: SQL injection khác với wildcard

Với truy vấn tìm kiếm dạng chứa chuỗi, có thể dùng:

~~~javascript
const keyword = req.body.keyword;
if (typeof keyword !== "string" || keyword.length > 100) {
  return res.status(400).json({ error: "Invalid keyword" });
}

const result = await pool.query(
  "SELECT id, name FROM products " +
    "WHERE tenant_id = $1 AND name ILIKE $2",
  [req.auth.tenantId, "%" + keyword + "%"]
);
~~~

Giá trị `keyword` đã tách khỏi cú pháp SQL, nhưng ký tự `%` và `_` mang ý nghĩa *wildcard* trong `LIKE/ILIKE`. Nếu người dùng nhập `%`, ứng dụng có thể trả nhiều kết quả hơn ý nghĩa "tìm nguyên văn" mà sản phẩm mong muốn. Đây là vấn đề **ngữ nghĩa pattern**, không phải bằng chứng parameterization thất bại.

Khi muốn tìm substring **nguyên văn**, hãy escape các wildcard trong **giá trị pattern** theo quy tắc của SQL dialect, đồng thời vẫn bind pattern:

~~~javascript
// Ví dụ PostgreSQL: dùng ! làm ký tự escape trong pattern.
function escapeLikeLiteral(value) {
  return value.replace(/[!%_]/g, (char) => "!" + char);
}

const safePattern = "%" + escapeLikeLiteral(keyword) + "%";

const result = await pool.query(
  "SELECT id, name FROM products " +
    "WHERE tenant_id = $1 AND name ILIKE $2 ESCAPE '!'",
  [req.auth.tenantId, safePattern]
);
~~~

Nhớ phân biệt hai lớp: bind parameter chống việc thay đổi cấu trúc SQL; escape wildcard kiểm soát cách toán tử `LIKE` hiểu **dữ liệu pattern**.

## 6. Danh sách IN, array và bộ lọc tùy chọn

Một API có thể cho phép lọc theo nhiều SKU hoặc nhiều trạng thái. Nếu người dùng gửi `ids`, không nối các phần tử vào chuỗi `IN (...)` bằng `join(",")`.

Với PostgreSQL, một phương án là bind mảng có kiểu rõ ràng:

~~~javascript
const ids = req.body.productIds;
if (
  !Array.isArray(ids) ||
  ids.length === 0 ||
  ids.length > 50 ||
  !ids.every((id) => typeof id === "string" && /^[A-Z0-9-]{1,40}$/.test(id))
) {
  return res.status(400).json({ error: "Invalid productIds" });
}

const result = await pool.query(
  "SELECT id, name FROM products " +
    "WHERE tenant_id = $1 AND product_code = ANY($2::text[])",
  [req.auth.tenantId, ids]
);
~~~

Nếu database hoặc driver không hỗ trợ bind array trực tiếp, query builder có thể tạo **số lượng placeholder tương ứng với danh sách đã được giới hạn**, rồi bind từng phần tử. Placeholder là cú pháp do ứng dụng sinh ra; giá trị vẫn truyền riêng. Đừng tự tạo chuỗi gồm các giá trị đã quote bằng tay.

### Ví dụ bộ lọc tùy chọn

Giả sử API cho phép `status` và `minPrice`. Xây dựng câu SQL từ **những mảnh cú pháp tĩnh**, trong khi giá trị được đưa vào danh sách bind:

~~~javascript
function makeProductQuery(tenantId, filters) {
  const where = ["tenant_id = $1"];
  const values = [tenantId];

  if (filters.status !== undefined) {
    if (!["active", "archived"].includes(filters.status)) {
      throw new Error("Invalid status");
    }
    values.push(filters.status);
    where.push("status = $" + values.length);
  }

  if (filters.minPrice !== undefined) {
    if (
      typeof filters.minPrice !== "number" ||
      !Number.isFinite(filters.minPrice) ||
      filters.minPrice < 0 ||
      filters.minPrice > 1000000000
    ) {
      throw new Error("Invalid minPrice");
    }
    values.push(filters.minPrice);
    where.push("price >= $" + values.length);
  }

  return {
    text:
      "SELECT id, name, price FROM products WHERE " +
      where.join(" AND "),
    values
  };
}

const query = makeProductQuery(req.auth.tenantId, req.body);
const result = await pool.query(query);
~~~

Trong ví dụ, các đoạn `"status = $..."` và `"price >= $..."` được code quyết định. Số placeholder xuất phát từ số lượng phần tử đã được đưa vào `values`, không phải một chuỗi SQL bất kỳ lấy từ client. Với filter lồng nhau phức tạp, dùng thư viện query builder hoặc schema validation rõ ràng để tránh lỗi khi tự lắp ghép điều kiện.

## 7. ORM và query builder: có hỗ trợ parameterization nhưng vẫn phải đọc đúng API

ORM thường giúp lập trình viên biểu diễn truy vấn dưới dạng hàm hoặc object:

~~~javascript
// Ví dụ về ý tưởng dùng ORM/query builder:
const products = await productRepository.find({
  tenantId: req.auth.tenantId,
  status: "active"
});
~~~

Tuy nhiên, các API `raw`, `executeRaw`, `whereRaw`, `literal` hoặc chuỗi truy vấn tự xây có thể bỏ qua cơ chế bind của ORM. Những tên API chỉ mang tính minh họa, vì cú pháp, mức an toàn và cơ chế binding phụ thuộc thư viện và phiên bản.

Khi review, hãy kiểm tra:

- Truy vấn có dùng **placeholders và tham số** hay nối trực tiếp input vào SQL?
- Template/tag của thư viện có bind nội suy thành **giá trị**, hay có API cố ý chèn **SQL fragment**?
- Các lệnh raw query có dùng phương thức an toàn và ràng buộc quyền không?
- Có đoạn code tạo `ORDER BY`, tên bảng, `LIMIT` hoặc điều kiện bằng input không?
- Có tự dùng hàm `quote`, thay dấu nháy bằng dấu nháy kép hoặc escape thủ công không?

Việc database driver thực hiện escaping một cách có kiểm soát trong API parameterization là chi tiết triển khai của thư viện; người viết ứng dụng không nên tự tái tạo logic quote/escape theo cách ghép chuỗi.

## 8. Những điều parameterization không tự giải quyết

Parameterization là một **biện pháp mạnh ở ranh giới truy vấn**, nhưng vẫn còn các vấn đề độc lập:

| Vấn đề | Vì sao bind parameter chưa đủ | Kiểm soát bổ sung |
|---|---|---|
Truy cập chéo tenant | Truy vấn hợp lệ vẫn có thể chọn sai phạm vi | Xác thực và authorization; lọc tenant ở server |
| Tên cột / thứ tự sắp xếp | Identifier không phải giá trị bind | Allowlist cú pháp do code định nghĩa |
| Wildcard `LIKE` | `%` và `_` là toán tử bên trong pattern | Escape wildcard khi cần so khớp nguyên văn |
| Dữ liệu quá lớn | Query có bind vẫn có thể tốn CPU/I/O | Giới hạn độ dài, kết quả, timeout, pagination |
| Lọc sai nghiệp vụ | Một giá trị hợp lệ về cú pháp có thể không được phép | Schema validation và kiểm tra quan hệ |
| Stored XSS | HTML parser không dùng tham số SQL | Output encoding, DOM API, sanitizer phù hợp |
| OS command | SQL parameterization không ảnh hưởng shell | Argument array và API không qua shell |
| Prompt injection | Văn bản được chuyển thành ngữ cảnh mô hình | Tách quyền, ràng buộc tool, kiểm tra hành động ở server |

Đặc biệt, nếu ứng dụng có chức năng **cho phép người dùng viết SQL tùy ý**, bind parameters cho các giá trị không thể loại bỏ các hành vi được biểu diễn trong chính SQL mà người dùng viết. Đó là một tính năng có mô hình quyền hạn khác: cần giới hạn ngôn ngữ, bảng/column được truy cập, quyền DB, quota và môi trường thực thi.

## 9. NoSQL: tự xây truy vấn từ field và toán tử do code lựa chọn

Trong các database NoSQL, injection có thể xảy ra khi một object hoặc cấu trúc người dùng cung cấp được đưa thẳng vào query engine. Ví dụ MongoDB:

~~~javascript
// SAI: req.body.filter được dùng nguyên vẹn như MongoDB query.
const users = await collection.find(req.body.filter).toArray();
~~~

Nếu API dự định tìm theo `username` nhưng nhận object như `{"$ne": ""}` thay cho string, query có thể đổi ý nghĩa. Một số parser của form hoặc JSON tạo nested object khác với kiểu frontend dự kiến.

Hãy áp dụng schema validation, rồi tạo query từ những **field/toán tử tĩnh**:

~~~javascript
const username = req.body.username;
if (typeof username !== "string" || username.length > 80) {
  return res.status(400).json({ error: "Invalid username" });
}

const query = {
  tenantId: { $eq: req.auth.tenantId },
  username: { $eq: username }
};

const user = await collection.findOne(query);
~~~

Ở đây `$eq` là cú pháp do code tin cậy tạo ra; `username` được xác thực là string trước khi đưa vào vị trí **giá trị**. Không nên chấp nhận nguyên object `filter` hoặc object có tên field bắt đầu bằng `$` từ client nếu tính năng không được thiết kế để hỗ trợ.

Với tính năng báo cáo nâng cao, có thể định nghĩa một DSL giới hạn, chẳng hạn `{field: "status", operator: "equals", value: "active"}`. Sau validation, server ánh xạ `field` và `operator` sang tập cú pháp cho phép. **DSL và cấu trúc query engine là hai mức tin cậy khác nhau**.

## 10. OS command: executable và argument là những vị trí khác nhau

Shell cũng có ngữ pháp: khoảng trắng, dấu nháy, ký tự điều khiển và các toán tử có thể làm đổi cấu trúc lệnh. Tương tự SQL, việc nối input vào một chuỗi shell làm dữ liệu đi vào miền cú pháp:

~~~javascript
import { exec, execFile } from "node:child_process";

// SAI: tên archive do client quyết định nằm trong chuỗi shell.
exec("tar -czf /srv/export/" + req.body.name + ".tgz /srv/reports");
~~~

Thay bằng executable cố định, danh sách đối số và tên file đã kiểm tra:

~~~javascript
const name = req.body.name;
if (typeof name !== "string" || !/^[A-Za-z0-9_-]{1,40}$/.test(name)) {
  return res.status(400).json({ error: "Invalid export name" });
}

const archivePath = "/srv/export/" + name + ".tgz";

execFile(
  "/usr/bin/tar",
  ["-czf", archivePath, "-C", "/srv/reports", "."],
  { shell: false },
  (error) => {
    if (error) {
      // Xử lý lỗi theo chính sách vận hành, không làm lộ đường dẫn nhạy cảm.
    }
  }
);
~~~

Trong ngữ cảnh này, `execFile` với `shell: false` đưa đối số tới tiến trình mà không để shell parse chúng thành toán tử. Tuy nhiên, **argument separation không đồng nghĩa loại bỏ mọi command injection ở tầng chương trình**: nếu một giá trị bắt đầu bằng `-` và chương trình hiểu nó là option, hoặc ứng dụng cho người dùng chọn executable, hành vi vẫn có thể bị đổi.

Vì vậy cần kiểm tra các option theo tài liệu của executable, dùng dấu kết thúc option `--` khi công cụ hỗ trợ, giới hạn đường dẫn và không cấp quyền filesystem cao hơn cần thiết.

## 11. LDAP và XPath: binding phụ thuộc API và ngữ pháp

### LDAP filter

Tình huống không an toàn:

~~~text
filter = "(uid=" + form.username + ")"
~~~

Nếu `form.username` được đưa vào cú pháp LDAP filter, các ký tự có ý nghĩa trong filter có thể làm đổi điều kiện tìm kiếm. Khi thư viện hỗ trợ **builder hoặc parameterized filter**, hãy dùng API đó. Nếu phải làm việc với chuỗi filter, escape giá trị theo quy tắc **LDAP search filter** của RFC 4515.

Không nhầm escape cho **LDAP filter** với escape cho **LDAP distinguished name (DN)** theo RFC 4514; đó là hai vị trí cú pháp khác nhau. Search base, scope và quyền tra cứu cũng phải được server quyết định.

### XPath

Tình huống tương tự:

~~~text
xpath = "//user[name='" + form.name + "']"
~~~

Với XPath engine hỗ trợ **variable binding**, truyền tên như một biến có giá trị, thay vì lắp ráp nó vào biểu thức. Nếu một thư viện không hỗ trợ variable binding ở vị trí cần thiết, phải dùng API hoặc một builder có ngữ nghĩa rõ ràng, hoặc tạo biểu thức từ các thành phần đáng tin cậy đã được kiểm soát.

Trong hai trường hợp, **không có một cú pháp placeholder chung cho mọi LDAP/XPath library**. Tên hàm có chữ `filter` hoặc `evaluate` không tự bảo đảm rằng mọi đối số đều được escape an toàn.

## 12. HTML, template và XSS: dữ liệu được truyền qua ngữ cảnh render

Khi hiển thị một chuỗi, nguyên tắc giữ dữ liệu khỏi cú pháp vẫn hữu ích, nhưng cơ chế chính là **output encoding theo ngữ cảnh** và API render an toàn:

~~~javascript
// description có thể đến từ form, database hoặc dịch vụ khác.
const description = report.description;

// Phù hợp để hiển thị nội dung thuần văn bản:
document.querySelector("#description").textContent = description;

// RỦI RO: giá trị đi qua HTML parser như markup:
document.querySelector("#description").innerHTML = description;
~~~

Các template engine thường có cú pháp đưa dữ liệu vào biến, đồng thời auto-escape ở ngữ cảnh HTML text/attribute. Tuy nhiên, tính năng **render unescaped HTML**, các đoạn template được biên dịch động và việc nối chuỗi HTML vẫn có thể gây XSS hoặc server-side template injection.

Hai tình huống cần phân biệt:

1. **Truyền nội dung như dữ liệu:** template cố định do developer quản lý, biến `title` chỉ là string được render với escaping phù hợp.
2. **Biên dịch nội dung như template source:** một string do bên ngoài cung cấp có thể chứa biểu thức của template engine và bị đánh giá thành cú pháp có quyền thực thi.

Không giải quyết XSS bằng cách dùng SQL parameterization trước khi lưu. Nội dung lưu an toàn vào database vẫn có thể tạo **stored XSS** khi trang quản trị render sai. Cũng không nên áp dụng HTML escaping một lần rồi dùng kết quả đó cho SQL, URL, JavaScript hoặc CSS; các ngữ pháp này khác nhau.

## 13. LLM và prompt injection: dữ liệu không được thăng cấp thành chỉ dẫn

Trong hệ thống AI, người dùng có thể đưa văn bản qua form, ticket, tài liệu RAG hoặc kết quả truy vấn. Những chuỗi này có thể mang lời yêu cầu giống mệnh lệnh, nhưng **không được có thẩm quyền thay đổi vai trò hệ thống hoặc quyền gọi công cụ**.

Không có một kiểu bind parameter phổ quát ở LLM giống PostgreSQL. Ứng dụng có thể giúp giữ ranh giới bằng cách:

- Truyền ngữ cảnh và tài liệu như **nguồn dữ liệu** có nhãn và nguồn gốc rõ ràng, không trộn nội dung truy xuất vào chỉ dẫn hệ thống có đặc quyền cao.
- Định nghĩa schema cho các **tool arguments**, validate loại, phạm vi và giá trị trước khi chạy tool.
- Kiểm tra người dùng hiện tại có quyền với mỗi tài nguyên được agent truy xuất hoặc chỉnh sửa.
- Xây SQL và lệnh hệ điều hành từ API đã parameterize ngay cả khi dữ liệu được mô hình sinh ra.
- Áp dụng giới hạn quyền cho tool, mức độ truy cập dữ liệu, mạng và các hành động nhạy cảm.

Ví dụ, một agent được phép tìm báo cáo theo `reportId`. Mô hình có thể đề xuất ID nào đó, nhưng backend phải parse ID theo schema, kiểm tra tenant/quyền, sau đó bind ID vào truy vấn. Một đoạn văn được truy xuất không có quyền làm agent bỏ qua các bước ấy.

Delimiter, role labels và cấu trúc prompt là lớp hỗ trợ, không thay thế ranh giới quyền thực thi được backend kiểm soát.

## 14. Second-order injection: parameterize cả lần đọc sử dụng dữ liệu

Một API có thể lưu nhãn người dùng bằng truy vấn an toàn:

~~~javascript
await pool.query(
  "INSERT INTO labels (tenant_id, label) VALUES ($1, $2)",
  [req.auth.tenantId, req.body.label]
);
~~~

Ngày hôm sau, một background job đọc `label` từ database và tạo truy vấn khác:

~~~javascript
// SAI: dữ liệu lấy từ database lại bị ghép thành SQL.
const savedLabel = row.label;
const sql = "SELECT id FROM products WHERE label = '" + savedLabel + "'";
await pool.query(sql);
~~~

Đây là trường hợp **second-order SQL injection**: lần ghi đầu có thể hoàn toàn an toàn nhưng lần sử dụng sau lại vi phạm ranh giới. Cách sửa giữ câu SQL của job cố định và bind dữ liệu đã lưu:

~~~javascript
await pool.query(
  "SELECT id FROM products WHERE tenant_id = $1 AND label = $2",
  [tenantIdFromJobContext, savedLabel]
);
~~~

Dữ liệu từ database không tự biến thành cấu hình tin cậy. Một giá trị có thể đến từ người dùng, dịch vụ khác, migration, CSV hoặc queue, và đi tới nhiều bộ thông dịch khác nhau. Mỗi điểm sử dụng đều cần phân biệt cấu trúc với giá trị.

## 15. Những cách làm thường tạo cảm giác an toàn sai

| Cách làm | Vấn đề | Hướng sửa |
|---|---|---|
| Thay mọi `'` bằng `''` rồi nối SQL | Dễ sai với encoding, dialect và nhiều ngữ cảnh; phá dữ liệu hợp lệ | Bind parameter theo driver |
| Chỉ dùng regex blacklist cho `SELECT`, `OR`, `--` | Bỏ sót biến thể và từ khóa hợp lệ trong nội dung | Schema validation và phân tách cú pháp/giá trị |
| HTML escape trước khi đưa vào SQL | HTML và SQL có ngữ pháp khác nhau | SQL parameterization tại nơi truy vấn |
| Dùng bind value cho `ORDER BY` identifier | Placeholder không đại diện tên cột | Ánh xạ identifier từ allowlist |
| Nối object JSON từ client vào NoSQL filter | Đối tượng có thể chứa toán tử truy vấn | Validate schema, tự dựng query |
| Dùng `execFile` nhưng cho client chọn executable | Executable là vị trí điều khiển hành vi | Cố định executable, kiểm tra argument/option |
| Gán `innerHTML` vì dữ liệu đã được lưu bằng prepared statement | SQL và HTML là hai bộ thông dịch khác nhau | Output encoding/DOM API tại render |
| Cho ORM `raw` nhận đoạn SQL tùy ý | Có thể bỏ qua cơ chế bind | Dùng API raw có bind và allowlist cú pháp |
| Dùng chuỗi đã được decode/normalize làm "trusted input" | Giải mã chỉ đổi biểu diễn, không xác nhận thẩm quyền | Kiểm tra nguồn, schema, quyền và sink |
| Tin rằng agent sẽ tự chống prompt injection | Mô hình có thể làm theo văn bản không đáng tin | Backend kiểm soát tool và authorization |

**Điểm chung:** parameterization bảo vệ ranh giới cụ thể; nó không phải phép "tẩy sạch dữ liệu" để dùng một giá trị tùy ý ở mọi nơi.

## 16. Thiết kế thử nghiệm để chứng minh dữ liệu thực sự được bind

Một bài kiểm thử tốt cần phân biệt **validation**, **đúng nghiệp vụ** và **khả năng thay đổi cú pháp**.

| Ca kiểm thử | Đầu vào/kịch bản | Điều cần khẳng định |
|---|---|---|
| Chuỗi có dấu nháy | `O'Neil` | Tìm chính xác giá trị; query text vẫn cố định |
| Chuỗi giống từ khóa SQL | Một tiêu đề chứa `SELECT` hoặc `OR` | Từ khóa được coi là dữ liệu, không biến thành SQL keyword |
| Ký tự wildcard | Tên chứa `%`, `_` | Parameterized query an toàn; kết quả theo chính sách pattern |
| Sort field không hợp lệ | `sortBy` nằm ngoài allowlist | Trả lỗi, không nhúng identifier từ client |
| Danh sách ID | Array rỗng, quá dài, sai kiểu | Áp dụng giới hạn; bind phần tử/array theo driver |
| JSON filter dạng object | Trường string được gửi thành object `{"$ne": ""}` | Bị schema từ chối; không dùng nguyên object làm NoSQL query |
| Phạm vi tenant | ID tài nguyên thuộc tenant khác | Không trả dữ liệu ngoài quyền dù truy vấn có bind |
| Dữ liệu đọc lại | Label từ database chứa ký tự đặc biệt | Background job vẫn bind label ở truy vấn thứ hai |
| Ký tự sau decode | `O%27Neil` từ query | Parser giải mã theo hợp đồng; truy vấn bind kết quả |
| OS argument | Tên export không hợp lệ | Không dùng shell; không điều khiển option hoặc đường dẫn |
| Hiển thị HTML | Bình luận chứa markup | Render dưới dạng dữ liệu đúng chính sách, không thực thi HTML ngoài ý muốn |
| Công cụ AI | Tool argument do mô hình đề xuất | Schema và quyền được kiểm tra ở backend trước khi thực thi |

### Unit test xác minh hợp đồng của query builder

Đoạn dưới sử dụng `node:test` để kiểm tra output của hàm `makeProductQuery` ở mục 6. Nó xác minh rằng query có placeholder và danh sách bind tách rời, đồng thời từ chối điều kiện sai:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

test("query keeps values separate from SQL syntax", () => {
  const query = makeProductQuery(42, {
    status: "active",
    minPrice: 0
  });

  assert.equal(
    query.text,
    "SELECT id, name, price FROM products WHERE " +
      "tenant_id = $1 AND status = $2 AND price >= $3"
  );
  assert.deepEqual(query.values, [42, "active", 0]);
});

test("rejects unsupported status", () => {
  assert.throws(() =>
    makeProductQuery(42, { status: "archived' OR x" })
  );
});

test("rejects numeric values outside contract", () => {
  assert.throws(() =>
    makeProductQuery(42, { minPrice: "0" })
  );
});
~~~

Các unit test này chứng minh **hàm tạo truy vấn tuân theo hợp đồng đã thiết kế**, nhưng chưa chứng minh việc driver và DB chạy đúng. Với kiểm thử tích hợp, sử dụng database thử nghiệm, chuẩn bị dữ liệu có dấu nháy/wildcard, gửi request qua parser thực tế và khẳng định kết quả truy vấn cũng như phân quyền. Khi có ORM hoặc driver khác, cần xem chính xác API binding đang dùng.

### Phép đo hữu ích trong review

Khi quan sát truy vấn ở môi trường test, ghi nhận **mẫu câu lệnh** và **số lượng/kiểu tham số**, thay vì log toàn bộ dữ liệu nhạy cảm. Việc thấy giá trị đầu vào xuất hiện trong một thông báo debug dạng chuỗi SQL không tự chứng minh ứng dụng đã nối chuỗi, bởi công cụ log có thể hiển thị câu lệnh sau khi thay thế placeholder chỉ để chẩn đoán. Cần xem API thực sự được gọi và kiểm thử tác dụng ở database.

## 17. Quy trình áp dụng trong dự án

1. **Liệt kê sink:** SQL/NoSQL, OS commands, HTML, template, LDAP/XPath, LLM tools; bao gồm cả background job và đoạn mã chạy sau khi đọc database.
2. **Đánh dấu dữ liệu do bên ngoài kiểm soát:** request, form, header, file, đối tác, queue, database, nguồn RAG.
3. **Định nghĩa schema và quyền:** kiểu, độ dài, enum, số phần tử, tenant, owner, và quan hệ tài nguyên.
4. **Tách cấu trúc khỏi giá trị:** truy vấn cố định với bind parameters, tên cột từ allowlist, query object do code xây, executable cố định và mảng đối số.
5. **Áp dụng phòng vệ riêng cho sink:** output encoding cho HTML, escaping/builder đúng LDAP/XPath, giới hạn template và kiểm tra quyền tool.
6. **Kiểm thử xuyên suốt:** dữ liệu thông thường và dữ liệu đặc biệt, biến thể encoding, đường lưu rồi dùng lại, kiểm tra quyền, log và giới hạn tài nguyên.
7. **Đưa quy tắc vào code review:** cấm ghép input vào chuỗi thực thi, kiểm tra API raw, test các chỗ tạo SQL động và thống nhất thư viện truy vấn được phép.

Thói quen hữu ích là đặt câu hỏi: **"Thành phần nào quyết định cú pháp, và giá trị này có thể sửa cú pháp đó không?"**. Nếu câu trả lời cho phần sau là "có", cần thay API hoặc thiết kế dữ liệu ngay tại ranh giới ấy.

## 18. Bài tập tình huống

Một hệ thống quản lý báo cáo nhận JSON:

~~~json
{
  "keyword": "O'Neil",
  "sort": {
    "field": "newest",
    "direction": "desc"
  },
  "statuses": ["active", "archived"],
  "export": {
    "fileName": "report_nov"
  }
}
~~~

Hệ thống cần dùng `keyword` để tìm dữ liệu, `sort` để sắp xếp, `statuses` để lọc và `export.fileName` để tạo tệp.

Hãy thiết kế:

1. Schema kiểm tra `keyword` là string có giới hạn độ dài, `sort.field` và `sort.direction` thuộc enum, `statuses` là array hữu hạn gồm enum, `fileName` theo allowlist tên tệp.
2. Truy vấn PostgreSQL với các giá trị tìm kiếm, tenant và statuses được bind; tên cột và chiều sort do allowlist lựa chọn.
3. Chức năng tìm substring literal: quyết định có escape wildcard `LIKE` hay chấp nhận pattern search.
4. Export qua API filesystem hoặc công cụ ngoài với đường dẫn do server tạo, không ghép fileName thành chuỗi shell.
5. Trang kết quả render keyword thành văn bản bằng template auto-escaping hoặc DOM text API.
6. Một background job đọc cấu hình báo cáo đã lưu: vẫn validate phiên bản cấu hình, kiểm tra quyền và dùng parameterized query ở lần thực thi mới.

Sau đó thử thêm các biến thể: `keyword` có dấu nháy đơn, `sort.field` không có trong enum, `statuses` bị gửi thành object, `fileName` chứa dấu phân cách thư mục và quyền tenant không đúng. Với mỗi trường hợp, ghi **cấu trúc được phép**, **giá trị được bind**, **kiểm soát quyền**, và **kết quả cuối phải quan sát**.

## 19. Câu hỏi tự kiểm tra

1. Một tên hợp lệ chứa dấu nháy đơn có cần bị từ chối để ngăn SQL injection không? Vì sao?
2. Prepared statement khác việc developer tự thay nháy đơn và ghép giá trị vào chuỗi SQL như thế nào?
3. Tại sao placeholder giá trị không thay thế được tên cột trong `ORDER BY`?
4. Làm sao hỗ trợ điều kiện tìm kiếm tùy chọn mà vẫn giữ toàn bộ giá trị trong bind parameters?
5. Bind parameter có ngăn dấu `%` hoạt động như wildcard trong `LIKE` không?
6. Với MongoDB, khi nào một nested object từ request có thể bị diễn giải thành toán tử truy vấn?
7. Vì sao `execFile` với `shell: false` vẫn cần validate tên file và option?
8. Tại sao quy tắc escape cho LDAP filter không thể tái sử dụng nguyên vẹn cho LDAP DN?
9. Lưu dữ liệu bằng prepared statement có ngăn stored XSS khi đọc lại không?
10. Agent dùng LLM đã đưa ra `reportId` hợp lệ về định dạng. Những kiểm tra nào vẫn phải chạy trước khi truy vấn dữ liệu?
11. Khi code review raw SQL của ORM, bằng chứng nào cho thấy giá trị thực sự được bind?
12. Vì sao một job đọc dữ liệu từ database vẫn cần parameterize truy vấn tiếp theo?

## Kết luận

**Parameterize data** là nguyên tắc giữ **cấu trúc có quyền thực thi** thuộc về mã nguồn đáng tin cậy, còn **giá trị bên ngoài** được truyền qua API ở vai trò dữ liệu. Trong SQL, giải pháp ưu tiên là prepared statements/bind parameters; với identifier cần allowlist. Trong NoSQL, server quyết định field và toán tử; với OS command, dùng executable cố định và đối số riêng; với LDAP/XPath, dùng binding/builder theo thư viện; với HTML/template, dùng encoding và API render đúng ngữ cảnh; với LLM, giới hạn thẩm quyền và kiểm tra tool tại backend. Validation, authorization và kiểm thử nhiều lớp bổ sung cho parameterization, giúp cùng một giá trị không bị biến thành cú pháp hoặc chỉ dẫn trái phép ở bất kỳ bước nào của hệ thống.
