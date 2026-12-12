# Kiểm tra dynamic identifier bằng allowlist

Ứng dụng thường cần tạo câu truy vấn có một phần thay đổi theo lựa chọn của người dùng, chẳng hạn sắp xếp theo cột, chọn một báo cáo, hoặc truy cập một bảng thuộc shard đã được hệ thống xác định. Prepared statement và bind parameter bảo vệ giá trị dữ liệu, nhưng thông thường không thể thay thế tên bảng, tên cột, schema hoặc từ khóa SQL. Nếu ghép trực tiếp identifier do client gửi vào câu lệnh, input có thể thay đổi cấu trúc SQL và tạo SQL injection.

Trong phạm vi SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, bài học thuộc chương **Output cho database** và tập trung vào cách xử lý dynamic identifier. Nguyên tắc là nhận một khóa logic có tập giá trị hữu hạn, ánh xạ khóa đó sang identifier hoặc biểu thức SQL cố định do ứng dụng quản lý, từ chối khóa không hợp lệ, rồi tiếp tục bind mọi giá trị dữ liệu. Identifier được chọn phải nằm trong allowlist đúng với use case và quyền của actor.

## 1. Phân biệt SQL value và SQL identifier

SQL có các thành phần với vai trò khác nhau:

- **Value:** dữ liệu như email, tên, số tiền, ngày tháng hoặc ID được so sánh trong điều kiện.
- **Identifier:** tên đối tượng trong database như schema, table, column, view hoặc alias.
- **Keyword/operator:** từ khóa hoặc toán tử như ASC, DESC, AND, LIKE hoặc COUNT.
- **Expression:** biểu thức SQL được parser hiểu, có thể gồm identifier, function, operator và literal.

Bind parameter được thiết kế để truyền value. Database driver gửi value tách khỏi SQL structure, vì vậy chuỗi dữ liệu không trở thành cú pháp SQL. Nhưng một placeholder không đại diện cho tên cột hoặc tên bảng trong phần lớn prepared statement:

~~~sql
SELECT id, title
FROM app.records
WHERE tenant_id = $1
ORDER BY $2;
~~~

Trong ví dụ, $1 có thể là tenant_id value. $2 thường được hiểu là một value expression, không phải tên cột để database thay vào cấu trúc ORDER BY. Kết quả có thể là sắp xếp theo cùng một giá trị hằng cho mọi dòng hoặc lỗi tùy database/driver; nó không có nghĩa placeholder đã bind một identifier.

Nếu ứng dụng thay $2 bằng cách nối chuỗi từ request, identifier trở thành một phần của SQL source và cần policy riêng. Không nhầm lẫn parameterization với việc cho phép client chọn tùy ý cú pháp SQL.

## 2. Dynamic identifier thường xuất hiện ở đâu?

Các tình huống phổ biến:

| Thành phần động | Use case | Rủi ro nếu dùng input trực tiếp |
|---|---|---|
| Column name | Sắp xếp, lọc hoặc chọn trường báo cáo | Chèn biểu thức, subquery hoặc cột ngoài phạm vi. |
| Table name | Chọn bảng theo loại báo cáo hoặc shard | Truy cập bảng khác, metadata hoặc dữ liệu tenant khác. |
| Schema name | Chọn schema theo tenant hoặc môi trường | Thoát khỏi schema dự kiến hoặc truy cập object khác. |
| Sort direction | ASC hoặc DESC | Thay đổi SQL grammar hoặc nối thêm biểu thức. |
| Aggregate/function | COUNT, SUM, AVG hoặc hàm thống kê | Chọn function ngoài allowlist hoặc expression không mong muốn. |
| Grouping field | GROUP BY hoặc partition key | Truy vấn dữ liệu ngoài quyền hoặc làm tăng chi phí. |
| Conflict target | Cột/constraint trong ON CONFLICT | Thay đổi logic cập nhật hoặc constraint được dùng. |
| Index/partition hint | Tên index hoặc partition | Ép database dùng object hoặc đường truy cập ngoài policy. |

Không phải mọi giá trị có vẻ giống identifier đều cần dynamic SQL. Ví dụ sort direction có thể ánh xạ từ enum; filter value luôn nên bind; danh sách cột export có thể ánh xạ từ khóa API sang projection cố định. Trước khi cho phép identifier động, hãy xem có thể thiết kế query tĩnh hoặc một tập query tĩnh thay thế không.

## 3. Allowlist phải ánh xạ khóa logic sang identifier cố định

Client chỉ nên gửi một khóa logic thuộc API contract, ví dụ createdAt, title hoặc priority. Server tra khóa đó trong bảng ánh xạ do ứng dụng định nghĩa. Giá trị phía phải của mapping là identifier SQL cố định, đã được review và phù hợp với dialect database.

Không nhận trực tiếp column name từ client rồi kiểm tra bằng regex kiểu chỉ cho chữ, số và dấu gạch dưới. Một chuỗi hợp lệ về hình thức vẫn có thể trỏ đến cột nhạy cảm hoặc object không được phép. Allowlist cần kiểm soát cả cú pháp lẫn ý nghĩa nghiệp vụ.

### 3.1. Ví dụ Node.js với PostgreSQL

~~~js
const SORT_COLUMNS = Object.freeze({
  createdAt: '"created_at"',
  title: '"title"',
  priority: '"priority"'
});

const SORT_DIRECTIONS = Object.freeze({
  ascending: "ASC",
  descending: "DESC"
});

async function listRecords(pool, tenantId, sortKey, directionKey, limit) {
  const columnSql = SORT_COLUMNS[sortKey];
  const directionSql = SORT_DIRECTIONS[directionKey];

  if (!columnSql || !directionSql) {
    throw new TypeError("Tiêu chí sắp xếp không được hỗ trợ");
  }

  if (!Number.isInteger(limit) || limit < 1 || limit > 100) {
    throw new RangeError("Limit nằm ngoài phạm vi cho phép");
  }

  const sql = [
    "SELECT id, title, created_at, priority",
    "FROM app.records",
    "WHERE tenant_id = $1",
    "ORDER BY " + columnSql + " " + directionSql,
    "LIMIT $2"
  ].join("\n");

  return pool.query(sql, [tenantId, limit]);
}
~~~

Trong ví dụ, columnSql và directionSql chỉ có thể nhận một trong các literal do source code định nghĩa. Chúng được nội suy vào SQL vì identifier và keyword không phải bind value. tenantId và limit vẫn được truyền qua parameter. Không thêm fallback như columnSql = sortKey khi mapping thất bại; khóa lạ phải bị từ chối.

Các tên cột trong mapping phải được kiểm tra theo schema và database thực tế. Ví dụ dùng cú pháp quote identifier của PostgreSQL; không sao chép dấu quote này sang database khác nếu dialect khác. Nếu query cần null ordering, collation hoặc expression, mỗi lựa chọn cũng phải là một cấu hình cố định được review.

### 3.2. Không dùng tên cột trực tiếp làm khóa API

API có thể dùng khóa ổn định như createdAt thay vì tên cột nội bộ created_at. Lớp mapping giúp database schema có thể thay đổi mà không làm lộ cấu trúc nội bộ hoặc buộc client gửi tên SQL.

~~~js
const REPORT_FIELDS = Object.freeze({
  customerName: '"customer_name"',
  invoiceDate: '"invoice_date"',
  netAmount: '"net_amount"'
});

function resolveReportField(fieldKey) {
  const identifier = REPORT_FIELDS[fieldKey];
  if (!identifier) {
    throw new TypeError("Trường báo cáo không được hỗ trợ");
  }
  return identifier;
}
~~~

Nếu API cho phép client gửi danh sách field, kiểm tra từng khóa, giới hạn số lượng, loại bỏ hoặc từ chối duplicate theo hợp đồng, và xác minh actor có quyền xem từng field. Allowlist kỹ thuật không thay thế authorization: một cột hợp lệ với hệ thống vẫn có thể không được phép xuất hiện trong báo cáo của một vai trò cụ thể.

## 4. Identifier quoting hữu ích nhưng không thay thế allowlist

Database có cú pháp quote identifier để xử lý tên reserved word, chữ hoa/thường hoặc ký tự đặc biệt. Một số query builder cung cấp API như quoteIdentifier hoặc composable Identifier. Chúng giúp tạo identifier hợp lệ theo dialect, nhưng không tự quyết định identifier đó có được phép dùng hay không.

Ví dụ, quote đúng một tên bảng do client gửi có thể khiến database hiểu nó là một identifier đơn lẻ. Điều đó không ngăn client yêu cầu một bảng nhạy cảm khác mà tài khoản database có quyền đọc. Quoting chủ yếu bảo vệ cú pháp; allowlist kiểm soát lựa chọn và ý nghĩa.

Thứ tự nên là:

1. Nhận khóa logic theo API contract.
2. Kiểm tra khóa có trong allowlist.
3. Ánh xạ sang identifier đã được định nghĩa hoặc dùng API identifier composition của driver/query builder.
4. Xây dựng query theo dialect đúng.
5. Bind toàn bộ value riêng biệt.
6. Kiểm tra authorization và giới hạn chi phí truy vấn.

Không tự viết hàm quote identifier bằng cách thay dấu quote hoặc escape một vài ký tự nếu driver đã có API chuyên dụng. Cách escape khác nhau giữa PostgreSQL, MySQL, SQL Server, SQLite và các database khác. Nếu dùng ORM/query builder, xác minh API nào bind value và API nào chèn raw SQL/identifier; tên hàm có chữ escape hoặc safe không đủ chứng minh an toàn.

## 5. Allowlist cho từng loại identifier

### 5.1. Sort column và sort direction

Sắp xếp là trường hợp thường gặp nhất. Tạo mapping riêng cho column và direction. Không cho client gửi chuỗi như created_at DESC hoặc một expression SQL hoàn chỉnh. Nếu cần nhiều tiêu chí, nhận mảng các object gồm key và direction enum; giới hạn số tiêu chí và kiểm tra từng phần tử.

~~~js
const SORTABLE = Object.freeze({
  createdAt: '"created_at"',
  title: '"title"',
  amount: '"amount"'
});

function buildOrderBy(sortOptions) {
  if (!Array.isArray(sortOptions) || sortOptions.length > 3) {
    throw new TypeError("Danh sách sắp xếp không hợp lệ");
  }

  const clauses = sortOptions.map(({ field, direction }) => {
    const column = SORTABLE[field];
    const dir = direction === "desc"
      ? "DESC"
      : direction === "asc"
        ? "ASC"
        : null;

    if (!column || !dir) {
      throw new TypeError("Tiêu chí sắp xếp không được hỗ trợ");
    }
    return column + " " + dir;
  });

  return clauses.length > 0 ? clauses.join(", ") : '"created_at" DESC';
}
~~~

Mọi phần SQL được nội suy trong ví dụ đều xuất phát từ literal cố định hoặc enum đã ánh xạ. Không thay field bằng chính chuỗi client gửi. Trong triển khai, cần quyết định có cho phép field lặp hay không và có yêu cầu tie-breaker ổn định cho pagination không.

### 5.2. Table và schema

Nếu có thể, dùng một bảng chung với tenant_id được bind thay vì tạo bảng theo tenant và chọn table bằng input. Nếu kiến trúc shard hoặc partition thực sự cần chọn object, map một khóa shard đã được xác định phía server sang một tập schema/table cố định.

Không để client gửi schema.table hoặc table name tùy ý. Không ghép tenant ID trực tiếp thành tên bảng. Tenant ID là dữ liệu; dùng bind parameter để lọc hàng. Nếu hệ thống nội bộ có mapping shard, chỉ lấy mapping từ cấu hình/database metadata được kiểm soát, xác minh quyền và giới hạn tập object.

Ví dụ khái niệm:

~~~js
const SHARD_TABLES = Object.freeze({
  regionA: '"shard_a"."records"',
  regionB: '"shard_b"."records"'
});

function tableForTrustedShard(shardKey) {
  const table = SHARD_TABLES[shardKey];
  if (!table) {
    throw new Error("Shard không hợp lệ");
  }
  return table;
}
~~~

shardKey phải do routing layer đáng tin cậy xác định từ cấu hình tenant, không lấy nguyên văn từ query parameter. Nếu database hỗ trợ partitioning minh bạch, ưu tiên để database chọn partition qua predicate đã bind thay vì tự tạo table name.

### 5.3. Function, expression và grouping

Không cho client gửi tên function hoặc biểu thức SQL tùy ý. Dùng mapping từ khóa API sang expression đã review:

~~~js
const METRICS = Object.freeze({
  total: "COUNT(*)",
  averageAmount: 'AVG("amount")',
  highestAmount: 'MAX("amount")'
});
~~~

Những expression này là SQL source cố định trong code, không phải input. Nếu cần thêm metric, review function, quyền truy cập dữ liệu, chi phí và semantics null/type trước khi thêm mapping. Không nhận chuỗi như AVG(amount) từ client rồi cố kiểm tra bằng regex.

## 6. Allowlist kỹ thuật phải đi cùng authorization

Allowlist chỉ nói identifier nào được ứng dụng hỗ trợ. Nó không xác định người dùng cụ thể có quyền sử dụng identifier đó hay xem dữ liệu được truy vấn.

Ví dụ:

- Một cột internalRiskScore có thể là identifier hợp lệ cho dashboard quản trị nhưng không được phép với người dùng thông thường.
- Một schema có thể hợp lệ cho service analytics nhưng không được truy cập bởi endpoint public.
- Một shard có thể tồn tại nhưng actor không thuộc tenant tương ứng.
- Một báo cáo có thể chứa field cá nhân chỉ được phép với role hoặc purpose nhất định.

Do đó, chọn allowlist theo use case và quyền:

1. Xác thực actor.
2. Xác định tenant, role và quyền trên resource.
3. Chọn tập field/table/function được phép cho use case.
4. Ánh xạ logical key sang identifier.
5. Bind tenant/resource ID và mọi dữ liệu filter.
6. Giới hạn kết quả và ghi audit metadata phù hợp.

Không dựa vào việc identifier khó đoán hoặc tên cột không được công bố như một cơ chế authorization. Không dùng tên cột client gửi để quyết định quyền; quyền phải được kiểm tra ở server.

## 7. Dynamic identifier từ metadata hoặc database vẫn không đáng tin mặc định

Một số ứng dụng lưu report definition, custom field name hoặc table mapping trong database. Dữ liệu này không tự động trở nên an toàn chỉ vì đã được lưu nội bộ. Nếu người dùng có thể tạo hoặc chỉnh sửa metadata, attacker có thể đưa SQL fragment vào đó rồi kích hoạt ở lần chạy báo cáo sau. Đây là dạng second-order injection.

Nếu cần cấu hình identifier trong database:

- Chỉ role quản trị được phép tạo hoặc sửa mapping.
- Khi lưu, kiểm tra identifier bằng schema-aware allowlist và quyền của người tạo.
- Lưu logical key tách khỏi SQL identifier.
- Khi chạy query, resolve lại mapping từ registry được kiểm soát; không tin một raw SQL string trong database.
- Phiên bản hóa cấu hình và audit thay đổi.
- Không cho metadata chứa expression tùy ý trừ khi đó là chức năng quản trị SQL riêng, có quy trình review và quyền cao.

Tốt nhất lưu một enum hoặc key logic, còn SQL identifier/expression được quản lý trong code hoặc registry có schema validation. Nếu identifier thực sự do quản trị viên định nghĩa, vẫn cần kiểm soát quyền, review và API composition an toàn; không biến cấu hình thành một đường thực thi SQL tùy ý.

## 8. Các lựa chọn thay thế dynamic SQL

Trước khi tạo SQL động, xem xét:

- **Query tĩnh:** viết một câu query riêng cho từng lựa chọn nhỏ.
- **CASE expression:** dùng biểu thức cố định với bind value để chọn logic khi tập lựa chọn đơn giản và database tối ưu được.
- **Projection cố định:** trả về tập cột đã định nghĩa thay vì cho client chọn cột tùy ý.
- **Filter object có schema:** map từng filter key sang predicate cố định và bind value.
- **Database view hoặc stored procedure có interface cố định:** giới hạn object và quyền truy cập.
- **Partition/shard routing phía server:** chọn từ metadata đáng tin cậy, không từ identifier client.

Không nên tạo một query builder tổng quát nhận raw SQL fragment chỉ để giảm số dòng code. Một API linh hoạt quá mức có thể làm mất lợi ích của allowlist và tạo nhiều call site khó review.

## 9. ORM và query builder: phân biệt API an toàn với raw fragment

ORM thường có API riêng để sắp xếp hoặc chọn field. Một số API nhận object key và quote identifier; một số API raw nhận chuỗi SQL. Cần đọc tài liệu của phiên bản cụ thể và xác minh query được tạo ra.

Các nguyên tắc:

- Dùng API bind parameter cho value.
- Dùng API identifier/composable identifier nếu driver hỗ trợ.
- Trước khi gọi API identifier, vẫn kiểm tra logical key trong allowlist.
- Tránh raw(), literal(), unsafe(), queryRaw hoặc template SQL nếu input có thể đi vào chuỗi.
- Không cho client truyền tên method, function hoặc expression để ORM thực thi.
- Test query generation và thực thi trên database test với input ngoài allowlist.

Một số ORM tự quote tên cột nhưng vẫn cho phép truy cập mọi cột. Điều đó có thể không gây SQL syntax injection nhưng vẫn là lỗi data exposure nếu người dùng chọn cột nhạy cảm. Allowlist và authorization vẫn cần thiết.

## 10. Kiểm thử dynamic identifier

Kiểm thử phải xác minh cả query structure và kết quả truy cập dữ liệu. Không chỉ test rằng chuỗi SQL không chứa ký tự lạ:

| Nhóm | Ca kiểm thử | Kết quả mong đợi |
|---|---|---|
| Allowlist | Mỗi logical key được hỗ trợ | Ánh xạ đúng identifier cố định và query chạy đúng. |
| Unknown key | Tên cột/table không tồn tại trong mapping | Từ chối trước khi thực thi SQL. |
| SQL fragment | Input chứa khoảng trắng, dấu phẩy, quote, comment hoặc expression | Không được nội suy; request bị từ chối. |
| Case variation | Key khác hoa/thường hoặc ký tự Unicode tương tự | Chỉ key đúng contract được chấp nhận; không tự normalize thành lựa chọn khác. |
| Sort direction | asc, desc và giá trị khác | Chỉ enum được ánh xạ; giá trị lạ bị từ chối. |
| Multi-sort | Danh sách dài, field lặp, object sai kiểu | Áp giới hạn và policy duplicate; không tạo fragment tùy ý. |
| Table/schema | Shard key không tồn tại hoặc tenant khác | Không truy cập object khác; quyền tenant được kiểm tra. |
| Sensitive column | Identifier hợp lệ nhưng actor không có quyền | Authorization từ chối trước khi trả dữ liệu. |
| Value binding | Filter value chứa quote, comment marker hoặc chuỗi SQL-like | Được truyền như value, không đổi cấu trúc query. |
| Stored metadata | Report definition chứa key lạ hoặc bị sửa sau khi lưu | Resolve lại qua allowlist; không chạy raw SQL từ metadata. |
| Dialect quoting | Tên reserved word hoặc case-sensitive identifier | Driver/query builder quote đúng theo database mục tiêu. |
| Regression | Thay ORM/driver hoặc schema | Query generation và authorization tests tiếp tục pass. |

Nên có test kiểm tra query plan hoặc log query ở môi trường test để xác minh identifier được lấy từ mapping. Không log dữ liệu nhạy cảm hoặc SQL có bind value đã được nội suy. Với lỗi allowlist, trả thông báo chung và ghi logical key đã được redact/giới hạn nếu cần điều tra.

## 11. Những lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng bind placeholder cho tên cột | Placeholder được hiểu là value, không phải identifier. | Dùng mapping allowlist cho identifier và bind value riêng. |
| Nối tên cột client gửi vào SQL | Có thể thay đổi cấu trúc truy vấn hoặc truy cập cột ngoài ý muốn. | Chỉ nội suy literal từ allowlist. |
| Chỉ quote identifier do client gửi | Cú pháp được quote nhưng object nhạy cảm vẫn có thể được chọn. | Allowlist trước, quote theo dialect sau. |
| Dùng regex để kiểm tra identifier | Chuỗi hợp lệ về ký tự vẫn có thể trỏ đến object không được phép. | Dùng logical key và mapping hữu hạn. |
| Cho client gửi ASC/DESC hoặc expression tùy ý | Có thể chèn keyword hoặc SQL fragment. | Ánh xạ enum direction và expression cố định. |
| Dùng tenant ID để ghép tên bảng | Có thể chọn nhầm shard hoặc tenant object. | Bind tenant ID; nếu shard thật sự cần thiết, map từ routing metadata tin cậy. |
| Tin metadata đã lưu trong database | Có thể xảy ra second-order SQL injection. | Lưu key logic, validate khi ghi và resolve lại khi chạy. |
| Allowlist nhưng không authorization | Người dùng có thể chọn cột hợp lệ nhưng không được phép xem. | Kết hợp allowlist theo use case với quyền actor/tenant. |
| ORM tự quote nên bỏ validation | Có thể lộ field/table hợp lệ nhưng nhạy cảm. | Kiểm tra mapping và quyền; quote không thay allowlist. |
| Fallback raw input khi key không hợp lệ | Đưa lại đường SQL injection khi mapping thất bại. | Fail closed và trả lỗi validation. |

## 12. Checklist thiết kế và review

1. Thành phần động là value, identifier, keyword hay expression?
2. Mọi value có được truyền bằng bind parameter không?
3. Identifier có được chọn qua logical key và allowlist hữu hạn không?
4. Mapping có chứa literal do ứng dụng quản lý, không chứa raw input không?
5. Identifier có được quote bằng API đúng dialect sau khi allowlist không?
6. Sort direction, function, grouping và các keyword khác có được ánh xạ bằng enum không?
7. Table/schema/shard có được xác định từ metadata tin cậy phía server không?
8. Actor có quyền dùng identifier và xem dữ liệu tương ứng không?
9. Metadata lưu trong database có thể bị người dùng sửa và tạo second-order injection không?
10. ORM/query builder có API raw nào đang nhận input không?
11. Unknown key có bị từ chối mà không fallback sang raw input không?
12. Test có bao phủ SQL fragment, key lạ, tenant khác, cột nhạy cảm và thay đổi driver/schema không?

Dynamic identifier chỉ an toàn khi ứng dụng kiểm soát được tập lựa chọn. Hãy nhận khóa logic theo API contract, ánh xạ nó sang identifier cố định trong allowlist, kiểm tra quyền của actor và dùng quoting theo dialect khi cần. Mọi giá trị dữ liệu vẫn phải bind riêng. Nếu không thật sự cần SQL động, ưu tiên query tĩnh hoặc projection cố định; tuyệt đối không dùng chuỗi identifier do client hoặc metadata chưa được kiểm soát làm SQL source.
