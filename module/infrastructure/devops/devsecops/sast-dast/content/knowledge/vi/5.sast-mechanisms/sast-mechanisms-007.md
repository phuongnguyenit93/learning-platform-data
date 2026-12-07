# Phân tích trong một hàm và xuyên qua nhiều hàm

Trong thực tế, dữ liệu không tin cậy hiếm khi được đưa thẳng từ một HTTP request vào một thao tác nguy hiểm ngay trong cùng một dòng mã. Một route có thể gọi service, service gọi helper để biến đổi dữ liệu, rồi repository mới gửi câu truy vấn xuống cơ sở dữ liệu. Nếu công cụ SAST chỉ nhìn bên trong từng hàm, một đường đi **nguồn dữ liệu không tin cậy → thao tác nhạy cảm** có thể bị chia thành nhiều đoạn và không được phát hiện đầy đủ.

Bài học thuộc chương **Cơ chế SAST** của module **DEVSECOPS_SAST_DAST**. Chúng ta sẽ tìm hiểu **phân tích trong một hàm** (*intraprocedural analysis*) và **phân tích xuyên qua nhiều hàm** (*interprocedural analysis*), cách sử dụng đồ thị luồng điều khiển, đồ thị lời gọi, tóm tắt hàm và phân tích dữ liệu/taint; sau đó liên hệ đến Semgrep, CodeQL, việc kiểm chứng bằng ZAP và tổ chức kiểm tra trong CI/CD.

Hai phương pháp **không tương ứng đơn giản với “quét một file” và “quét nhiều file”**. Ranh giới quan trọng là **lời gọi hàm**, còn file chỉ là cách tổ chức mã nguồn.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Phân biệt phạm vi **nội hàm** (*intraprocedural*) và **liên hàm** (*interprocedural*), kể cả khi nhiều hàm nằm trong cùng một file.
2. Giải thích vai trò của **AST**, **CFG**, **call graph**, **data flow**, **taint analysis** và **function summary** trong SAST.
3. Theo dõi một giá trị từ nguồn không tin cậy qua tham số, biến cục bộ, giá trị trả về và nhiều lớp gọi hàm đến sink.
4. Nhận biết tác động của callback, lời gọi động, bí danh, ngoại lệ, nhánh điều kiện và thư viện bên ngoài đến độ chính xác của phân tích.
5. Đọc và xác minh cảnh báo Semgrep/CodeQL, xác định trường hợp **false positive**, **false negative** hoặc **chưa đủ bằng chứng**.
6. Thiết kế các phép kiểm tra hồi quy và phân bổ mức phân tích phù hợp giữa pull request, CI/CD và môi trường kiểm thử DAST.

## 2. Hai phạm vi phân tích khác nhau ở đâu?

### 2.1. Phân tích trong một hàm (intraprocedural)

Phân tích nội hàm xét các câu lệnh, biểu thức, đường đi điều khiển và sự biến đổi giá trị **bên trong một hàm hoặc một đơn vị thủ tục đang được phân tích**. Công cụ có thể xác định biến `sql` nhận giá trị từ `req.query.id`, sau đó dùng trong `db.query(sql)`, miễn các bước đó nằm trong cùng hàm và mô hình luồng dữ liệu hỗ trợ cú pháp đang dùng.

Ví dụ:

```js
function listUsers(req, db) {
  const id = req.query.id;
  const sql = "SELECT * FROM users WHERE id = " + id;
  return db.query(sql);
}
```

Tất cả bước quan trọng đều xuất hiện trong `listUsers`: nguồn `req.query.id`, phép gán `id`, phép tạo chuỗi SQL và sink `db.query`. Một bộ phân tích luồng dữ liệu/taint **nội hàm** có mô hình phù hợp có thể nối các bước này mà không cần đi vào hàm khác.

Nhưng hãy xem:

```js
function makeQuery(id) {
  return "SELECT * FROM users WHERE id = " + id;
}

function listUsers(req, db) {
  return db.query(makeQuery(req.query.id));
}
```

Từ bên trong `listUsers`, công cụ nhìn thấy lời gọi `makeQuery(...)`, nhưng để biết giá trị trả về có chứa dữ liệu request ở vị trí cú pháp SQL, nó phải hiểu **hành vi liên quan của `makeQuery`**. Một số bộ phân tích nội hàm có mô hình đặc biệt cho hàm thư viện; không nên hiểu “nội hàm” là không thể hiểu bất kỳ lời gọi nào. Tuy nhiên, **phân tích tổng quát đường dữ liệu xuyên qua thân các hàm do dự án định nghĩa** là nhiệm vụ liên hàm.

### 2.2. Phân tích xuyên qua nhiều hàm (interprocedural)

Phân tích liên hàm đưa tác động của lời gọi vào bài toán: **đối số tại nơi gọi** liên hệ với **tham số trong hàm được gọi** thế nào, **giá trị trả về** đi đâu, và hàm có thể thay đổi đối tượng, trạng thái hoặc gọi sink nào.

Trong ví dụ `makeQuery`, nếu phân tích xác định giá trị từ `req.query.id` đi vào tham số `id`, sau đó đi qua phép nối SQL và quay về `db.query`, công cụ có thể chỉ ra một luồng rủi ro vượt qua ranh giới hàm.

Một bộ phân tích liên hàm cũng không mặc nhiên hoàn hảo: nó còn phụ thuộc mô hình thư viện, khả năng giải quyết lời gọi động, giới hạn số bước, độ nhạy theo ngữ cảnh và việc công cụ có thực sự phân tích được toàn bộ mã liên quan hay không.

### 2.3. Bảng so sánh

| Khía cạnh | Nội hàm (*intra*) | Liên hàm (*inter*) |
| --- | --- | --- |
| Ranh giới phân tích chính | Bên trong một hàm/thủ tục | Vượt qua các lời gọi và điểm trả về giữa các hàm |
| Đường dữ liệu thường theo dõi | Gán biến, phép toán, nhánh, vòng lặp trong cùng hàm | Tham số, giá trị trả về, lời gọi lồng nhau, đôi khi hiệu ứng lên trạng thái |
| Thành phần điển hình | AST, CFG của một hàm, data flow/taint cục bộ | Call graph, mô hình gọi/trả về, tóm tắt hàm và data flow toàn cục |
| Độ phức tạp | Thường ít trạng thái và nhanh hơn | Thường cần xử lý nhiều đường gọi, bối cảnh và giới hạn chi phí |
| Nguy cơ bỏ sót | Đường source → sink bị chia qua nhiều hàm | Đường gọi động, thư viện chưa mô hình, vượt ngân sách phân tích |
| Nguy cơ cảnh báo nhiễu | Mô hình cục bộ quá rộng hoặc thiếu kiểm soát | Nối nhầm các ngữ cảnh gọi, xấp xỉ giá trị/đường thực thi quá rộng |
| Khi phù hợp | Feedback nhanh trên mã mới, rule cú pháp, hàm có đường dữ liệu rõ | Codebase nhiều lớp, wrapper, service/repository, chuỗi truyền dữ liệu phức tạp |

**Chú ý:** một file có thể chứa hàng chục hàm; phân tích xuyên qua hai hàm trong file ấy **vẫn là liên hàm**. Ngược lại, một hàm rất dài nằm trong file riêng vẫn có thể được phân tích hoàn toàn ở mức **nội hàm**. “Liên file” (*interfile*) nói về ranh giới tệp/module; “liên hàm” nói về ranh giới lời gọi. Hai thuộc tính thường đi cùng nhưng **không đồng nghĩa**.

## 3. Những biểu diễn chương trình cần hiểu

Tùy ngôn ngữ và công cụ, phân tích tĩnh có thể sử dụng các biểu diễn sau. Mỗi biểu diễn trả lời một loại câu hỏi.

### 3.1. AST: các thành phần cú pháp

**Cây cú pháp trừu tượng** (*Abstract Syntax Tree, AST*) mô tả các cấu trúc như khai báo biến, lời gọi hàm, biểu thức, toán tử và nhánh điều kiện. Nó giúp phân biệt `db.query(sql)` là lời gọi hàm với một chuỗi hoặc comment tình cờ chứa chữ `db.query`.

Với:

```js
const sql = prefix + req.query.id;
db.query(sql);
```

AST cho thấy biểu thức cộng/nối chuỗi được gán vào biến `sql`, sau đó có lời gọi `db.query`. Tuy nhiên, một cây AST thuần túy **chưa tự chứng minh** dữ liệu của `req.query.id` đi tới sink; cần liên kết các lần sử dụng biến và xét luồng dữ liệu.

### 3.2. CFG: các đường có thể thực thi trong một hàm

**Đồ thị luồng điều khiển** (*Control-Flow Graph, CFG*) biểu diễn câu lệnh/khối lệnh và những chuyển tiếp có thể xảy ra khi chương trình thực thi. Với nhánh `if`, CFG ghi lại các lối đi khác nhau:

```js
function readOrder(req, db) {
  if (!req.user) return null;
  const orderId = req.params.id;
  return db.query("SELECT * FROM orders WHERE id = " + orderId);
}
```

CFG giúp thấy truy vấn chỉ nằm trên nhánh `req.user` có giá trị. Điều đó là thông tin về **đường tiếp cận**, không phải bằng chứng đã xử lý an toàn câu SQL. Người dùng đã đăng nhập vẫn có thể điều khiển `req.params.id`; kiểm tra xác thực không thay thế tham số hóa truy vấn hoặc phân quyền cấp đối tượng.

### 3.3. Call graph: hàm nào có thể gọi hàm nào?

**Đồ thị lời gọi** (*call graph*) có các nút biểu diễn hàm/phương thức và cạnh biểu diễn một lời gọi có thể xảy ra. Xét luồng:

```text
routeHandler
   └── userService.findUser
          └── queryBuilder.makeSql
                 └── ... trả câu SQL cho repository
   └── userRepository.execute
          └── db.query
```

Đồ thị lời gọi giúp tìm các thân hàm cần phân tích, nhưng **chỉ biết A gọi B chưa đủ**. Công cụ phải biết đối số nào truyền vào B, giá trị/đối tượng nào quay trở lại A và điều kiện nào khiến đường dữ liệu đi đến sink.

Đặc biệt trong JavaScript, phương thức được chọn theo biến đối tượng, callback, hàm bậc cao, dynamic import hoặc dependency injection có thể khiến một lời gọi có **nhiều đích khả dĩ**. Call graph khi đó phải xấp xỉ hoặc bổ sung mô hình framework.

### 3.4. Data flow và taint

**Data-flow analysis** nghiên cứu cách dữ liệu hoặc thông tin về giá trị lan truyền qua các phép gán và thao tác. **Taint analysis** là kiểu phân tích phục vụ an toàn thông tin: đánh dấu giá trị đến từ *source* không tin cậy, theo dõi sự lan truyền, xét các phép xử lý làm dữ liệu trở nên an toàn cho ngữ cảnh đang kiểm tra, rồi tìm đường tới *sink* nhạy cảm.

| Vai trò | Ví dụ trong ứng dụng web | Câu hỏi quan trọng |
| --- | --- | --- |
| Source | `req.query.id`, `req.body.filter`, header, dữ liệu file tải lên | Giá trị có chịu điều khiển của chủ thể không tin cậy không? |
| Propagator | `const x = y`, phép nối chuỗi, truyền đối số, trả về, lưu/đọc trường đối tượng | Dữ liệu từ source có thể lan qua những bước nào? |
| Sanitizer/barrier | Truy vấn có tham số, hàm escape đúng ngữ cảnh, allowlist đáng tin cậy | Biện pháp này có thực sự cắt đường đến sink **với đúng loại lỗ hổng** không? |
| Sink | SQL statement, thực thi lệnh, đường dẫn file, HTML response, giải tuần tự hóa nguy hiểm | Dữ liệu có bị diễn giải theo cách có thể gây mất an toàn không? |

**Không mọi phép kiểm tra là sanitizer đúng.** Kiểm tra đã đăng nhập không khiến dữ liệu đầu vào an toàn để nối vào SQL; HTML escaping không bảo vệ SQL; kiểm tra ID là số nguyên giúp thu hẹp đầu vào nhưng vẫn nên dùng tham số hóa. Ngược lại, một biến chứa dữ liệu từ request **không tự nguy hiểm** nếu dùng làm **giá trị tham số** trong API an toàn.

## 4. Phân tích nội hàm từng bước: từ source đến sink

Xét chương trình rút gọn trong cùng một hàm:

```js
function search(req, db) {
  const raw = req.query.keyword;
  const keyword = raw.trim();
  const statement = "SELECT * FROM products WHERE name = '" + keyword + "'";
  return db.query(statement);
}
```

Đặt giả thuyết **`req.query.keyword` là dữ liệu do client điều khiển** và **`db.query(statement)` nhận câu SQL để thực thi**. Bộ phân tích taint nội hàm có thể suy luận:

```text
Source: req.query.keyword
  │
  ▼
raw                [tainted]
  │ trim()          [không mặc nhiên khử nguy cơ SQL injection]
  ▼
keyword            [tainted]
  │ nối với literal để tạo SQL
  ▼
statement          [tainted]
  │
  ▼
Sink: db.query(statement)
```

Ở đây, ta có **đường dữ liệu đáng ngờ**. `trim()` chỉ loại bỏ một số khoảng trắng đầu/cuối, không phải biện pháp vô hiệu hóa ký tự đặc biệt trong cú pháp SQL. Công cụ có thể tạo finding nếu quy tắc nhận diện phù hợp.

### 4.1. Vai trò của nhánh điều kiện

Thêm kiểm tra đầu vào:

```js
function search(req, db) {
  const keyword = req.query.keyword;
  if (typeof keyword !== 'string' || keyword.length > 40) {
    throw new Error('Invalid keyword');
  }
  return db.query("SELECT * FROM products WHERE name = '" + keyword + "'");
}
```

CFG có thể giúp xác định nhánh chỉ tiếp tục nếu `keyword` là chuỗi đủ ngắn. Nhưng chỉ giới hạn **kiểu và độ dài** không ngăn dữ liệu được diễn giải thành cú pháp SQL. Với truy vấn kiểu này, cách xử lý thích hợp là **tham số hóa**:

```js
function search(req, db) {
  const keyword = req.query.keyword;
  if (typeof keyword !== 'string' || keyword.length > 40) {
    throw new Error('Invalid keyword');
  }
  return db.query(
    'SELECT * FROM products WHERE name = $1',
    [keyword]
  );
}
```

Trong ví dụ sử dụng PostgreSQL và driver có hỗ trợ placeholder `$1`, dữ liệu từ client đi vào **mảng tham số**, không trở thành một phần chuỗi câu lệnh SQL. Một rule chỉ báo khi có ghép chuỗi vào đối số chứa câu SQL nên phân biệt cách này với đoạn mã trước.

### 4.2. Khi phân tích nội hàm là đủ

Khi source, phép biến đổi và sink đều ở cùng hàm, phân tích nội hàm thường có đủ thông tin để chỉ ra đường truyền dữ liệu. Nó hữu ích cho:

- Nhận diện lời gọi nguy hiểm xuất hiện trực tiếp trong route hoặc handler.
- Theo dõi biến cục bộ, phép nối chuỗi, một số nhánh và vòng lặp.
- Kiểm tra quy ước dùng API an toàn hoặc cấm các hàm đã lỗi thời.
- Phản hồi sớm khi lập trình viên chỉnh sửa một hàm trong pull request.

Tuy vậy, nếu `sanitize()`, `executeQuery()` hoặc `getInput()` là hàm **do dự án định nghĩa**, công cụ nội hàm có thể phải dùng mô hình/tóm tắt được khai báo trước. Nếu không biết nghĩa của hàm ấy, kết luận có thể thiếu hoặc không chắc chắn.

## 5. Phân tích liên hàm: nối chuỗi lời gọi và trả về

Xét tình huống Node.js có các tầng ứng dụng khác nhau. Các hàm nằm trong cùng đoạn minh họa để dễ đọc, nhưng trên thực tế có thể nằm ở route, service, repository riêng.

```js
function getUserId(req) {
  return req.query.id;
}

function makeUserSql(id) {
  return "SELECT id, email FROM users WHERE id = " + id;
}

function executeUserQuery(statement, db) {
  return db.query(statement);
}

function handleGetUser(req, db) {
  const id = getUserId(req);
  const sql = makeUserSql(id);
  return executeUserQuery(sql, db);
}
```

Đường dữ liệu rủi ro nằm **xuyên qua ba lời gọi**:

```mermaid
flowchart TD
    A[req.query.id: HTTP source] --> B[getUserId(req): giá trị trả về]
    B --> C[id trong handleGetUser]
    C --> D[makeUserSql(id): tham số id]
    D --> E[Biểu thức nối SQL: giá trị trả về]
    E --> F[sql trong handleGetUser]
    F --> G[executeUserQuery(sql, db): tham số statement]
    G --> H[db.query(statement): sink SQL]
```

Một bộ phân tích chỉ xét riêng từng hàm có thể thấy:

| Hàm | Có thể quan sát cục bộ | Điều chưa biết nếu không phân tích qua lời gọi |
| --- | --- | --- |
| `getUserId` | Trả `req.query.id` | Ai nhận giá trị trả về và dùng ở đâu? |
| `makeUserSql` | Nối một tham số vào SQL | Tham số `id` có nguồn không tin cậy không? |
| `executeUserQuery` | Đưa tham số `statement` vào `db.query` | Câu SQL được tạo thế nào và dữ liệu bắt nguồn từ đâu? |
| `handleGetUser` | Gọi ba hàm rồi truyền biến giữa chúng | Các hàm con có truyền nguyên dữ liệu từ request tới SQL không? |

**Phân tích liên hàm** nối các mảnh đó bằng cách ánh xạ đối số với tham số, thông tin trả về và mô hình tác động của hàm. Nó giúp phát hiện việc dữ liệu từ request đi tới sink SQL dù không có dòng mã đơn lẻ nào chứa cả source và sink.

### 5.1. Các cạnh quan trọng trong đồ thị liên hàm

Hình dung dòng:

```text
handleGetUser:
  req ───────► getUserId(req) ──return──► id
                                           │
                                           ▼
                    makeUserSql(id) ──return──► sql
                                                │
                                                ▼
                       executeUserQuery(sql, db)
                                    │ statement
                                    ▼
                              db.query(statement)
```

Công cụ cần biết ở đâu là **call site**, **actual argument**, **formal parameter**, **return site**, và có thể là **heap/global side effect**. Chỉ suy luận từ tên hàm như `getUserId` hay `makeUserSql` là không đủ, vì tên hàm không bảo đảm ngữ nghĩa thực sự.

### 5.2. Tóm tắt hàm (function summary)

Việc phân tích lại toàn bộ thân hàm mỗi khi gặp lời gọi có thể rất tốn kém. Một phương pháp là tạo **tóm tắt tác động có liên quan đến phân tích** của từng hàm:

```text
getUserId(req):
  return phụ thuộc vào thuộc tính req.query.id

makeUserSql(id):
  return phụ thuộc vào id
  id được nối vào biểu thức tạo chuỗi SQL

executeUserQuery(statement, db):
  đối số statement được đưa đến sink db.query(...)
```

Khi phân tích `handleGetUser`, hệ thống có thể ghép các tóm tắt thay vì mở rộng từng thân hàm liên tục. Đây là **mô hình khái niệm**; dạng summary, thuật toán xử lý, khả năng nhớ ngữ cảnh và việc mở rộng qua thư viện phụ thuộc công cụ.

### 5.3. Mô hình hàm thư viện không có mã nguồn

Rất nhiều đường dữ liệu đi qua framework, SDK, ORM hoặc package biên dịch. Ví dụ, nếu không có thân hàm `db.query` trong codebase, công cụ cần mô hình rằng **đối số thứ nhất** được thư viện diễn giải là câu SQL, còn đối số danh sách tham số được xử lý khác.

Với hàm làm sạch/biến đổi dữ liệu do dự án viết, công cụ phải biết phép biến đổi ấy có làm dữ liệu an toàn **cho sink cụ thể** hay không. Không nên đánh dấu một hàm là sanitizer chỉ vì tên của nó có chữ `escape`, `safe` hoặc `validate`.

Khi mô hình thiếu, các kết quả có thể sai theo cả hai hướng: giả định tất cả lời gọi đều truyền taint tạo **cảnh báo nhiễu**; giả định lời gọi không truyền dữ liệu tạo **bỏ sót đường thực**.

## 6. Ví dụ thực hành: sửa đúng lỗi SQL injection xuyên hàm

Ta tiếp tục ví dụ liên hàm, nhưng thay giao diện hàm để không truyền một chuỗi SQL động từ service xuống repository.

**Mã có nguy cơ:**

```js
function makeUserSql(id) {
  return "SELECT id, email FROM users WHERE id = " + id;
}

function findUser(req, db) {
  const query = makeUserSql(req.query.id);
  return db.query(query);
}
```

**Mã sửa để truyền dữ liệu dưới dạng tham số:**

```js
function makeUserQuery(id) {
  return {
    text: 'SELECT id, email FROM users WHERE id = $1',
    values: [id],
  };
}

async function findUser(req, db) {
  const id = Number(req.query.id);
  if (!Number.isSafeInteger(id) || id <= 0) {
    throw new Error('Invalid user id');
  }

  const query = makeUserQuery(id);
  return db.query(query); // Dạng query config của thư viện pg.
}
```

Ở ví dụ dùng driver `pg` của PostgreSQL, `db.query({ text, values })` là một dạng gọi có hỗ trợ tham số hóa. Dữ liệu từ request vẫn đi qua `makeUserQuery`, nhưng không bị **nối vào chuỗi SQL**. Đây là điểm cần lưu ý khi đọc taint path: **có luồng dữ liệu đến database không tự đồng nghĩa SQL injection**; vấn đề là dữ liệu đi vào **vị trí và cơ chế xử lý nào** của driver.

Ví dụ chỉ tập trung vào nguy cơ SQL injection. Nếu `findUser` là API trả hồ sơ người khác, ứng dụng vẫn phải kiểm tra **quyền đọc đối tượng**. Một sửa chữa an toàn ở lớp SQL không tự bổ sung authorization cho luồng nghiệp vụ.

### 6.1. Phân tích so sánh trước và sau

| Tiêu chí | Trước khi sửa | Sau khi sửa |
| --- | --- | --- |
| Dữ liệu từ request | Đi qua tham số và giá trị trả về | Vẫn đi qua tham số và giá trị trả về |
| Cấu trúc SQL | Được tạo bằng nối chuỗi với `id` | Chuỗi SQL có placeholder `$1` cố định |
| Vị trí dữ liệu không tin cậy | Trực tiếp trong SQL text | Trong mảng `values` riêng |
| Đặc điểm SAST cần nhận ra | Taint đi tới **SQL text sink** qua lời gọi hàm | Data flow còn tồn tại nhưng sink nhận tham số theo cơ chế an toàn |
| Kiểm chứng bổ sung | Rà code và thử hành vi ở môi trường được phép | Kiểm thử chức năng, kiểu dữ liệu, phân quyền và quét hồi quy |

### 6.2. Vì sao không chỉ thêm một hàm “sanitize”?

Đôi khi người phát triển viết:

```js
function sanitize(value) {
  return String(value).replaceAll("'", "");
}
```

Với mục tiêu tạo câu SQL bằng nối chuỗi, phép thay thế tự viết không nên được coi là biện pháp đảm bảo an toàn chung: SQL có nhiều cú pháp, kiểu dữ liệu và cách diễn giải khác nhau giữa các driver. Nếu một rule SAST được cấu hình xem `sanitize` này là **barrier tuyệt đối**, công cụ có thể bỏ sót rủi ro. Ưu tiên API có **tham số hóa đúng ngữ cảnh**, ràng buộc kiểu đầu vào và nguyên tắc đặc quyền tối thiểu cho tài khoản DB.

## 7. Những tình huống làm phân tích liên hàm khó hơn

### 7.1. Một hàm được gọi trong nhiều ngữ cảnh

```js
function executeStatement(statement, db) {
  return db.query(statement);
}

function listActiveUsers(db) {
  return executeStatement('SELECT id FROM users WHERE active = true', db);
}

function findUser(req, db) {
  return executeStatement('SELECT id FROM users WHERE id = ' + req.query.id, db);
}
```

`executeStatement` nhận cả câu SQL hằng và câu SQL chứa đầu vào không tin cậy. Nếu bộ phân tích **gộp thông tin từ mọi nơi gọi** mà không phân biệt ngữ cảnh, nó có thể liên hệ nhầm luồng nguy hiểm tới `listActiveUsers` và tạo cảnh báo không chính xác.

**Phân tích nhạy ngữ cảnh** (*context-sensitive analysis*) cố gắng phân biệt các lần gọi của cùng một hàm theo một số thông tin về nơi gọi hoặc trạng thái. **Phân tích không nhạy ngữ cảnh** (*context-insensitive*) có thể nhanh hơn nhưng dễ gộp các tình huống khác nhau. Đây là một trục đánh đổi **hiệu năng ↔ độ chính xác**, không phải cam kết tuyệt đối rằng một cách phân tích luôn tốt hơn mọi trường hợp.

### 7.2. Nhánh điều kiện và điều kiện đường đi

```js
function safeOrUnsafe(req, db) {
  const id = req.query.id;
  if (req.user?.isAdmin) {
    return db.query('SELECT id FROM users WHERE id = $1', [id]);
  }
  return db.query('SELECT id FROM users WHERE id = ' + id);
}
```

Hai nhánh xử lý đầu vào khác nhau. Một bộ phân tích **nhạy theo đường đi** (*path-sensitive*) có thể giữ các điều kiện nhánh để mô tả nơi nguy cơ tồn tại. Nếu công cụ gộp trạng thái quá sớm, báo cáo có thể mất bối cảnh hoặc mô tả một đường dữ liệu rộng hơn thực tế.

Với nhánh không an toàn, việc người gọi không có vai trò quản trị **không loại bỏ nguy cơ**; vẫn cần xác minh request có thể tới nhánh này và tài khoản DB có quyền gì. Nên sửa cả đường xử lý thay vì dựa vào giả định mọi người dùng sẽ luôn đi qua nhánh an toàn.

### 7.3. Bí danh và thay đổi đối tượng (aliasing / mutation)

```js
function attachFilter(options, req) {
  options.filter = req.query.filter;
}

function getOptions(req) {
  const opts = { filter: 'active' };
  attachFilter(opts, req);
  return opts;
}
```

Đường dữ liệu truyền qua **tác động lên đối tượng được chia sẻ** chứ không qua giá trị trả về trực tiếp. Một phân tích chỉ theo dõi `return` có thể bỏ sót `opts.filter`. Để xử lý, công cụ cần mô hình **heap/object field**, aliasing và các hiệu ứng ngoài thân hàm. Với ngôn ngữ có tham chiếu đối tượng, con trỏ hoặc trạng thái toàn cục, vấn đề này có thể phức tạp hơn nhiều so với gán biến cục bộ.

Ví dụ riêng về object mutation **chưa phải lỗ hổng**. Cần xem trường `filter` về sau có được đưa vào thao tác nhạy cảm như câu truy vấn SQL hay không và có được xử lý an toàn không.

### 7.4. Callback, promise và code bất đồng bộ

```js
async function getKeyword(req) {
  return req.query.keyword;
}

async function handle(req, db) {
  const keyword = await getKeyword(req);
  return db.query('SELECT * FROM products WHERE name = $1', [keyword]);
}
```

Một bộ phân tích cần biết cách giá trị được đóng gói và mở qua `Promise`/`await`. Tương tự, callback hoặc các API sự kiện có thể chuyển dữ liệu qua hàm được lưu ở biến. Phân tích liên hàm tốt cần mô hình những cấu trúc này; nhưng **bản chất bất đồng bộ không tự tạo lỗ hổng**, và ví dụ trên vẫn tham số hóa SQL đúng.

### 7.5. Dynamic dispatch và dependency injection

```js
function deliver(input, handler) {
  return handler.process(input);
}
```

Nếu `handler` có thể là nhiều loại đối tượng, công cụ phải tìm xem `.process()` có thể trỏ đến những implementation nào. Nếu chọn thiếu đích, ta có **false negative**; nếu coi mọi implementation đều có thể gọi trong mọi bối cảnh, ta có thể có **false positive**.

Trong ứng dụng dùng framework route/middleware, call graph có thể còn phải mô hình cách framework đăng ký và kích hoạt handler. Một lần chạy phân tích tĩnh chỉ đọc code do dự án viết mà **không biết hợp đồng của framework** có thể mất một số cạnh lời gọi quan trọng.

### 7.6. Đệ quy, thư viện và mã sinh tự động

Hàm đệ quy, lệnh gọi lồng sâu, vòng lặp, reflection, `eval`, code tạo lúc runtime hoặc package không có mã nguồn làm tăng chi phí và độ không chắc chắn. Để tránh chạy vô hạn, bộ phân tích dùng **fixed point**, giới hạn đường đi, tóm tắt hàm hoặc cắt bớt trạng thái theo cách triển khai riêng.

Khi vượt ngân sách thời gian/bộ nhớ hoặc gặp mã không thể phân tích, một công cụ có thể trả **kết quả không đầy đủ**. Không đồng nhất “không thấy alert” với “đường mã đã được chứng minh an toàn” nếu extraction, parsing hoặc analysis bị lỗi.

## 8. Độ nhạy của phân tích: hiểu thuật ngữ để đọc finding

Các khái niệm sau có thể xuất hiện trong tài liệu SAST hoặc mô tả truy vấn:

| Thuật ngữ | Ý nghĩa thực hành | Ví dụ hệ quả |
| --- | --- | --- |
| **Context-sensitive** | Phân biệt các lần gọi của cùng hàm theo ngữ cảnh nhất định | Tránh trộn gọi `executeStatement` bằng SQL hằng với SQL động |
| **Path-sensitive** | Xét điều kiện nhánh trên từng đường thực thi ở một mức độ nào đó | Biết dữ liệu đi qua nhánh kiểm tra/không kiểm tra |
| **Flow-sensitive** | Quan tâm thứ tự cập nhật giá trị trong luồng điều khiển | Phân biệt giá trị trước/sau một phép gán lại |
| **Field-sensitive** | Phân biệt các thuộc tính/trường của một đối tượng | `obj.safe` và `obj.unsafe` không bị gộp không cần thiết |
| **Interprocedural** | Theo dõi quan hệ giữa các hàm | Nối `route → service → repository` |
| **Interfile** | Theo dõi/đọc mã qua tệp hoặc module | Hàm nằm ở tệp service khác tệp route |

Các trục này **không thay thế nhau**. Một phân tích có thể vừa liên hàm vừa không nhạy ngữ cảnh; hoặc nội hàm nhưng nhạy theo luồng và theo đường đi. Mức hỗ trợ có thể phụ thuộc ngôn ngữ, phiên bản, loại quy tắc và ngân sách phân tích, vì vậy hãy đọc mô tả chính xác của công cụ đang dùng.

## 9. Semgrep và CodeQL: lựa chọn theo đường dữ liệu

### 9.1. Semgrep: pattern và taint analysis

Semgrep hữu ích để tìm **mẫu cấu trúc mã nguồn** và tạo cảnh báo sớm trên pull request. Với **taint rule**, người viết quy tắc khai báo nguồn (*sources*), sink (*sinks*) và các bước truyền/loại bỏ taint phù hợp. Tùy engine, phiên bản, ngôn ngữ và cấu hình, mức theo dõi dữ liệu có thể khác nhau.

Ví dụ, một quy tắc **chỉ đối chiếu mẫu** có thể tìm phép nối SQL ngay trong lời gọi:

```yaml
rules:
  - id: demo-inline-sql-concatenation
    languages: [javascript]
    severity: WARNING
    message: "Rà soát phép nối trực tiếp trong đối số câu SQL."
    pattern: $DB.query($LEFT + $RIGHT)
```

Quy tắc trên nhằm mục đích dạy **đối chiếu cấu trúc**, không phải rule production. Nó có thể khớp `db.query('SELECT ' + value)` ngay cả khi `value` là hằng an toàn; đồng thời bỏ sót trường hợp dữ liệu được nối trong `buildSql()` rồi mới chuyển qua `db.query(statement)`.

Khi muốn theo dõi dữ liệu xuyên hàm, cần kiểm tra **engine và kiểu phân tích đang chạy** có hỗ trợ đường liên hàm cụ thể hay không. Không nên ghi chung “Semgrep luôn phân tích liên hàm” hoặc “Semgrep không bao giờ phân tích liên hàm”: khả năng này phụ thuộc sản phẩm, chế độ, bản phát hành và cấu hình. Đối với rule nội hàm, đừng kỳ vọng tự động phát hiện mọi đường `route → helper → DB`.

### 9.2. CodeQL: phân tích dữ liệu trong và giữa các lời gọi

CodeQL trích xuất chương trình thành **cơ sở dữ liệu phân tích** và cho phép dùng truy vấn QL với các thư viện phân tích theo từng ngôn ngữ. Ở mức cơ chế, các thư viện **local data flow** giúp theo dõi luồng trong phạm vi cục bộ, còn các API/phân tích **global data flow hoặc taint tracking** phù hợp có thể theo dõi đường qua lời gọi và trả về giữa nhiều hàm, trong giới hạn mô hình được cung cấp.

Một truy vấn taint liên hàm thường cần xác định:

```text
Source: HTTP request data (framework/language-specific)
Sink: tham số được driver diễn giải thành SQL statement
Propagation: gán biến, lời gọi, giá trị trả về, mô hình thư viện
Barriers/sanitizers: tham số hóa hoặc xử lý phù hợp đúng vị trí
Result: source -> ... -> sink, kèm vị trí và đường truyền dữ liệu
```

Khối này là **đặc tả ý tưởng, không phải cú pháp QL có thể chạy**. Khi viết truy vấn thật phải sử dụng các class và data-flow API đúng ngôn ngữ/phiên bản CodeQL, tránh suy diễn một API dùng chung cho JavaScript, Java, Python hoặc C#.

CodeQL có lợi khi cần điều tra chuỗi dữ liệu đi qua nhiều lớp, nhưng cũng chịu giới hạn: hàm không được trích xuất, lời gọi động khó phân giải, framework/SDK chưa có mô hình hoặc thuật toán giảm độ chính xác vì chi phí. Một finding có path là **lập luận từ mô hình tĩnh**; vẫn cần đọc mã và xác minh điều kiện thực tế.

### 9.3. Chọn công cụ theo mục tiêu

| Nhu cầu | Hướng ưu tiên | Điều cần kiểm tra thêm |
| --- | --- | --- |
| Cấm một API nguy hiểm xuất hiện ở route | Semgrep pattern có quy tắc rõ | Ngoại lệ hợp lệ và đường gọi wrapper |
| Tìm nối chuỗi SQL trực tiếp tại sink | Semgrep pattern hoặc taint rule | Hằng số an toàn, ORM/driver và positional arguments |
| Điều tra source từ HTTP qua helper/service/repository | CodeQL global data flow/taint hoặc engine Semgrep có hỗ trợ tương ứng | Mô hình source/sink, scope, số bước, runtime reachability |
| Kiểm tra phân quyền cấp đối tượng/tenant | Rà code, test API nhiều danh tính; SAST hỗ trợ tìm policy | Tài nguyên thật, quan hệ sở hữu, tác động và vai trò |
| Xác minh hành vi ứng dụng chạy thật | DAST (ZAP) và kiểm thử tích hợp theo ngữ cảnh | Phạm vi, session, quyền quét, dữ liệu giả, độ bao phủ endpoint |

Không công cụ nào đơn lẻ đủ để khẳng định mọi luồng bảo mật đều an toàn. Nên lựa chọn **bằng chứng cần thu thập**, sau đó mới chọn mức phân tích và công cụ.

## 10. Từ finding SAST đến xác minh DAST

Giả sử CodeQL báo đường dữ liệu:

```text
req.query.id
  → getUserId(req)
  → makeUserSql(id)
  → executeUserQuery(statement)
  → db.query(statement)
```

Đây là bằng chứng rằng **mô hình phân tích tìm thấy khả năng dữ liệu request ảnh hưởng đối số SQL**. Để phân loại chính xác:

1. Xác minh những hàm/đường gọi ấy có nằm trong **commit và bản triển khai** cần kiểm tra không.
2. Kiểm tra `db.query` thực chất nhận câu SQL raw hay wrapper áp dụng tham số hóa ở tầng sâu; xác định loại driver và ý nghĩa từng đối số.
3. Xem điều kiện truy cập route, vai trò và dữ liệu đầu vào có thể điều khiển được; tách vấn đề **khả năng tiếp cận** với việc mã có điểm yếu.
4. Nếu cần kiểm chứng runtime, dùng **môi trường được phép và dữ liệu giả**, xác nhận route có hoạt động và thu bằng chứng tối thiểu về hành vi liên quan.
5. Đưa kết quả vào một trạng thái có căn cứ: **confirmed**, **needs review**, **false positive**, hoặc **not applicable**; ghi rõ phạm vi đã kiểm chứng.

**ZAP** là công cụ DAST quan sát request/response từ ứng dụng đang chạy. Nó không đọc call graph hoặc thân hàm theo cách SAST làm; nó chỉ nhìn thấy những đường đã được khám phá và kích hoạt trong môi trường đã cấu hình. Nếu không có quyền đăng nhập hoặc không tới được endpoint cần kiểm tra, việc ZAP không báo SQL injection **không đủ** để bác bỏ đường taint SAST.

Ngược lại, một response HTTP `500` hoặc thời gian phản hồi khác thường khi thử một request **chưa đủ chứng minh SQL injection**; cần xem bối cảnh, khả năng lặp lại và bằng chứng tác động. Với kiểm thử phân quyền, thường phải sử dụng **ít nhất hai chủ thể có quyền khác nhau** và tài nguyên giả có chủ sở hữu rõ ràng; một tài khoản quản trị quét toàn hệ thống có thể bỏ sót lỗi BOLA.

## 11. Phân loại false positive và false negative xuyên hàm

### 11.1. Ví dụ false positive do gộp sai ngữ cảnh

Một hàm `executeStatement` được sử dụng ở cả nơi truyền SQL hằng và nơi truyền SQL tạo từ request. Nếu phân tích **không nhạy ngữ cảnh**, kết quả có thể gán nhầm đường dữ liệu nguy hiểm cho lời gọi dùng SQL hằng. Cách kiểm tra là truy từng call site và đối số, xem source có thực sự đi qua **đúng đường gọi** được báo không.

### 11.2. Ví dụ false positive do wrapper an toàn chưa có mô hình

Một hàm `queryWithParams(sql, values)` có thể thực thi truy vấn tham số, nhưng rule đơn giản thấy dữ liệu từ request “đến hàm query” và báo nguy hiểm. Cần xem dữ liệu đi vào **SQL text** hay **giá trị tham số**, và wrapper có thực sự dùng driver đúng cách hay không. Nếu chứng minh biện pháp bảo vệ áp dụng, có thể tinh chỉnh sink/barrier hoặc ghi nhận false positive có bằng chứng.

### 11.3. Ví dụ false negative do mất đường gọi

Nếu `source()` trả dữ liệu người dùng rồi `service()` chuyển qua helper và thư viện, bộ phân tích không mô hình giá trị trả về hoặc lời gọi động có thể bỏ sót. Phép kiểm tra phù hợp là so sánh finding với **đường dữ liệu đã đọc thủ công**, mở rộng mô hình nếu công cụ hỗ trợ và thêm test cho biến thể có thật.

### 11.4. Đừng nhầm rủi ro thấp với false positive

Đường SQL động có thật nhưng route chỉ dành cho nhân viên quản trị có thể **khó khai thác hơn**. Tuy nhiên, độ khó khai thác **không làm đường dữ liệu tĩnh trở thành sai**. Việc đánh giá ưu tiên phải tách khỏi kết luận “finding chính xác hay không”. Một lỗ hổng cần quyền cao vẫn có thể nghiêm trọng khi bị kết hợp với các điểm yếu khác.

### 11.5. Quy trình xác minh ngắn

| Câu hỏi | Cách tìm bằng chứng | Nếu chưa xác định được |
| --- | --- | --- |
| Source có bị tác nhân không tin cậy điều khiển? | Đọc route, middleware, dữ liệu từ request/message | Gắn `needs review`, không khẳng định nguồn nguy hiểm |
| Mỗi tham số/giá trị trả về có nối đúng call site? | Đối chiếu chuỗi gọi trong path và các hàm thực tế | Kiểm tra context/call graph, có thể là path xấp xỉ |
| Dữ liệu đến đúng sink nhạy cảm? | Xem implementation, driver, argument position | Xác minh hoặc bổ sung mô hình sink |
| Có barrier/sanitizer đúng ngữ cảnh? | Xem API tham số, escaping, chính sách và thứ tự xử lý | Chưa được đánh dấu an toàn chỉ vì tên hàm “sanitize” |
| Code có được triển khai và tới được không? | Kiểm tra commit, feature flag, route và quyền | Tách khả năng khai thác khỏi tính đúng của finding mã nguồn |
| Đã có bằng chứng runtime? | Test API/ZAP trong phạm vi được phép | Ghi “chưa xác minh runtime” thay vì “không có lỗ hổng” |

## 12. Thiết kế kiểm thử cho chính bộ phân tích

Khi tự viết hoặc tùy chỉnh quy tắc SAST, cần bộ **ca dương tính**, **âm tính** và **tình huống biên** để chứng minh quy tắc nhận ra đường cần tìm mà không báo quá rộng.

### 12.1. Bộ ca mẫu cho SQL injection

| Ca | Đoạn mã/luồng | Kỳ vọng của quy tắc phát hiện nguồn request tới SQL text |
| --- | --- | --- |
| **A — trực tiếp cùng hàm** | `db.query('SELECT ' + req.query.id)` | Có cảnh báo khi source/sink được mô hình đúng |
| **B — qua biến cùng hàm** | `const sql = 'SELECT ' + req.query.id; db.query(sql)` | Có cảnh báo với taint nội hàm |
| **C — qua hàm trả về** | `const sql = makeSql(req.query.id); db.query(sql)` | Có cảnh báo nếu phân tích liên hàm/model wrapper hỗ trợ |
| **D — qua nhiều tầng** | `route → service → repository → db.query` | Có cảnh báo nếu đường gọi, dữ liệu và sink thuộc phạm vi phân tích |
| **E — SQL tham số** | `db.query('SELECT ... WHERE id = $1', [req.query.id])` | Không cảnh báo **SQL injection vì nối chuỗi vào SQL text** |
| **F — dữ liệu cố định** | `db.query('SELECT ' + '1')` | Không xem là dữ liệu HTTP không tin cậy dù có nối chuỗi |
| **G — wrapper an toàn** | `queryWithParams(sql, [req.query.id])` | Không báo nếu wrapper thực sự tham số hóa đúng và được mô hình |
| **H — mất mô hình thư viện** | Thực thi qua ORM hoặc driver custom | Ghi giới hạn hoặc bổ sung mô hình; không mặc định PASS |

Các ví dụ đều là **test cho quy tắc SAST**, chưa phải bằng chứng đã khai thác lỗ hổng. Một số mẫu trên thiếu khai báo hàm/biến để trình bày ngắn; khi đưa vào bộ test tự động cần dựng **fixture hợp lệ** theo ngôn ngữ và công cụ thực tế.

### 12.2. Kiểm tra kết quả ở cấp bằng chứng

Không chỉ so sánh số alert. Với các ca A–D, kiểm tra công cụ có chỉ ra **đúng source, đúng sink, và đường truyền hợp lý** không. Với E–G, xác minh nguyên nhân không có finding là do **biện pháp an toàn được nhận diện**, chứ không phải analyzer bỏ quét file, extractor thất bại hoặc chưa load ruleset.

Nếu công cụ thiếu khả năng liên hàm trong cấu hình hiện tại, ca C/D nên được đánh dấu **giới hạn bao phủ đã biết**. Không coi việc ca D không báo là kiểm thử bảo mật thành công; thay vào đó kết hợp rule khác, phân tích CodeQL phù hợp hoặc kiểm thử ứng dụng có ngữ cảnh.

## 13. Đặt mức phân tích vào CI/CD một cách hợp lý

Một pipeline DevSecOps nên phân bổ phân tích theo giá trị nhận được và chi phí chạy:

```mermaid
flowchart TD
    PR[Pull request / commit] --> LOCAL[Semgrep: pattern / rule taint phù hợp]
    PR --> UNIT[Unit & integration tests cho logic bảo mật]
    LOCAL --> TRIAGE[Phân loại finding mới]
    UNIT --> TRIAGE
    TRIAGE --> DEEP[CodeQL hoặc phân tích sâu liên hàm theo lịch / PR quan trọng]
    DEEP --> BUILD[Build và triển khai staging có dữ liệu giả]
    BUILD --> API[Test API phân quyền và trạng thái]
    BUILD --> ZAP[ZAP theo phạm vi được phép]
    API --> REVIEW[Đối chiếu bằng chứng & quyết định xử lý]
    ZAP --> REVIEW
```

Đây là gợi ý bố trí, **không phải yêu cầu mọi team chạy các bước theo chuỗi đúng như sơ đồ**. CodeQL có thể chạy trên mỗi PR khi hạ tầng đáp ứng; các dự án lớn có thể cần bộ phân tích nhanh trong PR và quét chuyên sâu theo nhánh chính hoặc lịch định kỳ. Điểm cốt lõi là **hiểu giới hạn bao phủ của từng lớp**, không coi phép quét nhanh là đầy đủ.

### 13.1. Chiến lược vận hành cụ thể

1. **Ghi nhận phạm vi:** commit, ngôn ngữ, module, files đã được quét, ruleset/query pack và phiên bản engine.
2. **Xác thực bước phân tích:** parser/extractor/build analysis database phải hoàn tất; nếu lỗi trích xuất hoặc bị timeout, trạng thái là **analysis incomplete**, không phải “không có lỗ hổng”.
3. **Quét nhanh trên PR:** dùng rule cấu trúc, nội hàm hoặc mức liên hàm phù hợp để tìm lỗi mới khi lập trình viên còn ngữ cảnh.
4. **Quét sâu đúng trọng tâm:** ưu tiên source→sink qua tầng route/service/repository, thao tác với tài nguyên nhạy cảm và những khu vực vừa thay đổi lớn.
5. **Xác minh finding:** đọc data-flow path, kiểm tra source, call site, sink và các biện pháp bảo vệ ở đúng ngữ cảnh. Gắn owner cho finding chưa xác nhận.
6. **Sửa và kiểm thử hồi quy:** dùng API tham số hóa, điều chỉnh phân quyền, kiểm soát dữ liệu đầu vào và viết test tái hiện hành vi sai cần ngăn.
7. **DAST có quyền:** kiểm tra runtime trên staging/lab có dữ liệu giả và phiên đăng nhập phù hợp. Active scan của ZAP phải có phạm vi, cường độ và quyền chạy rõ ràng.
8. **Ghi nhận quyết định:** chặn phát hành theo chính sách cho lỗ hổng nghiêm trọng đã xác minh hoặc test bảo mật quan trọng thất bại; không đánh đồng mọi alert mức WARNING với lỗ hổng thực.

### 13.2. Mẫu báo cáo liên hàm

```text
Finding ID / Rule ID:
Commit / module / language / engine version:
Source: nơi dữ liệu vào, cách đối tượng điều khiển được dữ liệu
Call chain: route -> service -> helper -> repository
Parameter & return mapping: đối số, tham số, giá trị trả về
Sink: thao tác nhạy cảm và vị trí đối số chính xác
Barriers: kiểm soát thật đang có, có hiệu lực ở đâu
Reachability: code có triển khai/được gọi trong môi trường nào
Evidence: static trace + runtime test (nếu đã thực hiện)
Classification: confirmed | needs review | false positive | not applicable
Owner / fix / regression test / rescan:
```

Những trường này giúp người xử lý phân biệt **đường dữ liệu có thật trong code**, **khả năng khai thác trong môi trường** và **ưu tiên khắc phục**. Với finding từ phân tích sâu, báo cáo hữu ích hơn khi chỉ ra được **các bước nối giữa lời gọi**, không chỉ dòng sink ở cuối.

## 14. Bài tập thực hành

### Bài tập 1. Xác định phạm vi tối thiểu

Cho chương trình:

```js
function getValue(req) {
  return req.body.value;
}

function output(req, logger) {
  const value = getValue(req);
  logger.info(value);
}
```

**Câu hỏi:** nếu mục tiêu là phát hiện dữ liệu nhạy cảm từ request có thể bị ghi log, phân tích nội hàm đơn thuần tại `output` có tự chứng minh được `value` lấy từ request không? Đây có chắc chắn là một lỗ hổng không?

**Đáp án:** `output` chỉ thấy `getValue(req)` trả một giá trị, nên muốn kết luận giá trị đó có nguồn từ `req.body.value` cần mô hình hàm `getValue` hoặc phân tích liên hàm. Dữ liệu từ request được ghi log **chưa tự động là lỗ hổng**: cần biết dữ liệu có chứa bí mật/PII, chính sách log, cách che dữ liệu và ai đọc được log.

### Bài tập 2. Đường dữ liệu an toàn qua nhiều hàm

```js
function readId(req) {
  return req.query.id;
}

function makeSafeQuery(id) {
  return { text: 'SELECT * FROM users WHERE id = $1', values: [id] };
}

function find(req, db) {
  return db.query(makeSafeQuery(readId(req)));
}
```

**Câu hỏi:** taint có còn di chuyển xuyên qua `readId` và `makeSafeQuery` không? Vì sao không nên báo SQL injection chỉ vì dữ liệu của client tới lời gọi `db.query`?

**Đáp án:** dữ liệu từ request vẫn được chuyển qua tham số và giá trị trả về, nhưng đi vào trường `values` của cấu trúc truy vấn tham số hóa dành cho driver `pg`. Cần phân biệt **SQL text** với **giá trị tham số**; tham số hóa đúng ngữ cảnh ngăn việc dữ liệu bị diễn giải thành cú pháp SQL. Vẫn cần kiểm tra kiểu dữ liệu và quyền truy cập theo nghiệp vụ.

### Bài tập 3. Vì sao gộp ngữ cảnh làm sai kết luận?

```js
function runSql(text, db) {
  return db.query(text);
}

function healthy(db) {
  return runSql('SELECT 1', db);
}

function suspicious(req, db) {
  return runSql('SELECT * FROM users WHERE id = ' + req.query.id, db);
}
```

**Câu hỏi:** một phân tích không nhạy ngữ cảnh có thể báo nhiễu ở đâu? Cần bổ sung điều gì để phân biệt hai nơi gọi?

**Đáp án:** nếu công cụ gộp nguồn dữ liệu từ `suspicious` sang mọi cách gọi `runSql`, có thể liên hệ sai tới `healthy`. Cần kiểm tra **call site**, ánh xạ đối số và ngữ cảnh gọi; đường trong `healthy` truyền SQL hằng, đường trong `suspicious` truyền SQL có nối input từ request.

### Bài tập 4. Tìm khoảng trống kiểm thử

Một repo dùng Semgrep pattern để tìm `db.query('SELECT ...' + input)`. CI chạy thành công, không có alert. Người phát triển chuyển phần nối SQL vào hàm `makeSql()` và chỉ còn `db.query(makeSql(req.query.id))` tại route.

**Câu hỏi:** vì sao báo cáo sạch không đủ? Bạn sẽ thêm kiểm tra nào?

**Đáp án:** mẫu cú pháp chỉ kiểm tra biểu thức nối ngay tại đối số `.query()` nên **bỏ sót đường dữ liệu xuyên hàm**. Cần mở rộng quy tắc taint có khả năng phân tích phù hợp hoặc dùng CodeQL global data flow với mô hình source/sink, đồng thời thêm test dương tính cho trường hợp `makeSql()` và xác minh hành vi ở môi trường được phép khi cần. Phải kiểm tra CI đã quét đúng file và ruleset trước khi giải thích kết quả.

## 15. Checklist khi đọc một finding xuyên hàm

- [ ] Đã xác định **nguồn dữ liệu không tin cậy**, khả năng tác nhân điều khiển và điểm vào chưa?
- [ ] Các **call site, đối số, tham số và giá trị trả về** có nối đúng đường không?
- [ ] Đường dữ liệu có đi qua **object field, global state, callback, promise** hoặc wrapper mà công cụ có thể không mô hình không?
- [ ] **Sink** có thật sự nhạy cảm trong driver, ORM hoặc framework đang dùng không? Đối số nào được diễn giải thành cấu trúc nguy hiểm?
- [ ] Có biện pháp xử lý dữ liệu **đúng ngữ cảnh**, ví dụ SQL parameterization, hay chỉ có biến/hàm tên “safe”?
- [ ] Đã xem xét **đường nhánh, ngữ cảnh gọi, tenant, vai trò và cấu hình triển khai** chưa?
- [ ] Có nguy cơ phân tích đã **trộn nhiều nơi gọi** và tạo false positive không?
- [ ] Có nguy cơ công cụ **bỏ sót lời gọi động/thư viện** và tạo false negative không?
- [ ] Parser, extractor, database, ruleset/query pack và ngân sách phân tích đã hoạt động đầy đủ chưa?
- [ ] Báo cáo tách được **mẫu đáng ngờ**, **lỗ hổng đã xác minh** và **khả năng khai thác thực tế** chưa?
- [ ] Đã có ca test trực tiếp, qua biến, qua helper, qua nhiều tầng và ca tham số hóa an toàn chưa?
- [ ] Có liên kết finding với commit, người sửa, kiểm thử hồi quy và lần quét xác nhận không?

**Ghi nhớ:** phân tích **nội hàm** theo dõi cấu trúc và dữ liệu bên trong một hàm, còn phân tích **liên hàm** nối các tác động qua lời gọi, tham số và giá trị trả về. AST, CFG, call graph và taint analysis phối hợp để tìm các đường dữ liệu đáng ngờ; mức chính xác phụ thuộc mô hình thư viện, ngữ cảnh và giới hạn phân tích. Hiểu điều đó giúp dùng **Semgrep, CodeQL và kiểm thử DAST bằng ZAP** đúng mục đích, xác minh bằng chứng, giảm cảnh báo sai và xây dựng pipeline DevSecOps đáng tin cậy.
