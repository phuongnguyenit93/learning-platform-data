# Từ phân tích cú pháp đến cây cú pháp trừu tượng AST

Khi công cụ SAST cảnh báo một câu lệnh truy vấn có nguy cơ SQL injection, công cụ không nhất thiết tìm chuỗi ký tự `SELECT` hay `req.query` bằng biểu thức chính quy. Nhiều bộ phân tích trước hết **hiểu cấu trúc cú pháp của mã**: đâu là lời gọi hàm, đâu là đối số, biểu thức nối chuỗi nằm trong biến nào và dữ liệu đi qua những phép toán nào. Một biểu diễn phổ biến cho bước này là **cây cú pháp trừu tượng** (*Abstract Syntax Tree, AST*).

Bài học thuộc chương **Cơ chế SAST** của module **DEVSECOPS_SAST_DAST**. Ta sẽ đi từ mã nguồn, token và phân tích cú pháp đến AST; thực hành đọc cây cho chương trình JavaScript; sau đó xem cách AST hỗ trợ các quy tắc bảo mật của **Semgrep**, làm nền cho phân tích sâu hơn trong **CodeQL** và liên hệ với **DAST** bằng **OWASP ZAP**. Mục tiêu là hiểu **công cụ phát hiện được gì, chưa chứng minh được gì**, để kiểm tra và xử lý cảnh báo có căn cứ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả các bước **phân tích từ vựng → phân tích cú pháp → tạo AST** và vai trò của từng bước trong SAST.
2. Phân biệt **văn bản mã nguồn**, **token**, **cây cú pháp cụ thể** (*concrete syntax tree, CST*) và **AST**.
3. Đọc một số loại nút AST thường gặp như `CallExpression`, `MemberExpression`, `BinaryExpression`, `VariableDeclaration`, `IfStatement` và `FunctionDeclaration`.
4. Giải thích vì sao quy tắc dựa trên AST chính xác hơn cách tìm chuỗi thuần túy trong nhiều tình huống, đồng thời hiểu giới hạn của việc chỉ đối chiếu cấu trúc.
5. Truy từ **nguồn dữ liệu không tin cậy** (*source*) tới **thao tác nhạy cảm** (*sink*) và phân biệt AST, đồ thị luồng điều khiển (CFG) và luồng dữ liệu (*data flow*).
6. Thiết kế ca kiểm thử cho quy tắc SAST, phân loại cảnh báo sai và chọn bước xác minh bổ sung bằng kiểm thử ứng dụng đang chạy.

## 2. Vì sao máy cần phân tích cú pháp trước khi tìm lỗi bảo mật?

Hãy xem hai đoạn JavaScript:

```js
// A: Câu truy vấn được xây bằng cách nối một giá trị từ request.
db.query("SELECT * FROM users WHERE id = " + req.query.id);

// B: Dữ liệu được chuyển thành tham số của truy vấn PostgreSQL.
db.query("SELECT * FROM users WHERE id = $1", [req.query.id]);
```

Cả hai đoạn đều chứa `db.query`, `SELECT` và `req.query.id`. Một quy tắc kiểu “dòng nào chứa `db.query` cùng `req.query` thì cảnh báo” có thể đánh đồng A với B. Tuy nhiên, trong **A**, dữ liệu do người dùng điều khiển tham gia tạo chuỗi SQL; trong **B**, driver nhận câu SQL với placeholder và dữ liệu ở một đối số tham số riêng. Nếu dùng thư viện PostgreSQL `pg` đúng cách, B tránh việc dữ liệu của `id` bị diễn giải thành cú pháp SQL ở chỗ này.

Để phân biệt, công cụ cần biết `+` là **phép nối trong đối số thứ nhất**, trong khi mảng `[req.query.id]` của B là **đối số thứ hai** của lời gọi. Đây là thông tin **cấu trúc cú pháp**, không phải sự xuất hiện của các từ khóa đơn lẻ.

Một ví dụ khác:

```js
const description = "db.query(req.query.id)"; // Chỉ là nội dung chuỗi.
// db.query(req.query.id);                 // Chỉ là chú thích.
```

Tìm chuỗi thô có thể báo động trên nội dung chuỗi và chú thích, nhưng AST biểu diễn `description` là một khai báo biến chứa giá trị chuỗi; đoạn chú thích thường không trở thành một nút thực thi. Sự phân biệt này là một lý do SAST dùng parser.

**Điều kiện quan trọng:** AST giúp hiểu **hình dạng mã**, chưa tự biết biến có thực sự nhận dữ liệu nguy hiểm hay đoạn mã có nằm trên đường chạy của bản triển khai hay không. Các bước phân tích sau phải cung cấp bối cảnh đó.

## 3. Từ ký tự tới AST: pipeline thu gọn

```mermaid
flowchart TD
    A[Mã nguồn: ký tự và tệp] --> B[Lexer / tokenizer: chuỗi token]
    B --> C[Parser: kiểm tra và ghép cấu trúc theo ngữ pháp]
    C --> D[AST: chương trình dưới dạng các nút cú pháp]
    D --> E[Liên kết tên, kiểu và phân tích ngữ nghĩa]
    E --> F[CFG / data flow / taint / quy tắc bảo mật]
    F --> G[Finding: vị trí, bằng chứng và mức tin cậy]
```

Đây là **mô hình khái niệm**, không phải pipeline cứng cho mọi công cụ. Một số parser tích hợp bước tách token; một số công cụ phân tích trực tiếp trên AST, số khác xây thêm biểu diễn trung gian (IR), bảng ký hiệu hoặc cơ sở dữ liệu quan hệ. Cùng một công cụ có thể hỗ trợ cả quy tắc theo mẫu cú pháp và quy tắc theo luồng dữ liệu.

### 3.1. Phân tích từ vựng: tokenization / lexical analysis

**Lexer** tách chuỗi ký tự thành các phần tử có vai trò trong ngôn ngữ lập trình: từ khóa, định danh, toán tử, dấu phân cách, số, chuỗi ký tự. Ví dụ:

```js
const total = price + tax * quantity;
```

Có thể diễn giải các token chính như sau:

| Thứ tự | Ký tự trong mã | Loại token minh họa |
| --- | --- | --- |
| 1 | `const` | Từ khóa khai báo |
| 2 | `total` | Định danh |
| 3 | `=` | Toán tử gán/khởi tạo |
| 4 | `price` | Định danh |
| 5 | `+` | Toán tử cộng |
| 6 | `tax` | Định danh |
| 7 | `*` | Toán tử nhân |
| 8 | `quantity` | Định danh |
| 9 | `;` | Dấu kết thúc câu lệnh |

Khoảng trắng và chú thích có thể được lexer xử lý riêng; một số parser giữ chúng để phục vụ định dạng, một số bỏ qua ở cấu trúc ngữ nghĩa. Token cho ta biết các **đơn vị ngôn ngữ**, nhưng chưa nói chắc `tax * quantity` là biểu thức con của phép cộng.

### 3.2. Phân tích cú pháp: parsing

**Parser** dựa trên ngữ pháp của ngôn ngữ để xác định token nào ghép thành biểu thức, câu lệnh, hàm, lớp và cấu trúc lồng nhau. Với JavaScript, parser cần biết độ ưu tiên toán tử: `*` có độ ưu tiên cao hơn `+`, nên ví dụ tương ứng với:

```js
const total = price + (tax * quantity);
```

Nếu viết:

```js
const total = (price + tax) * quantity;
```

thì cây thay đổi: toán tử `*` trở thành gốc biểu thức, còn phép `+` nằm trong một nhánh con. **Dấu ngoặc làm thay đổi cấu trúc**, nên một bộ phân tích chỉ cắt dòng theo ký tự không thể suy luận đúng mọi trường hợp.

Với mã sai cú pháp, ví dụ `const total = price + ;`, parser có thể trả lỗi và vị trí lỗi. Một số công cụ hỗ trợ khôi phục một phần cây để tiếp tục quét, nhưng khả năng này **phụ thuộc parser và chế độ phân tích**; không được coi báo cáo sạch của một file không parse được là bằng chứng mã an toàn.

### 3.3. Tạo cây cú pháp trừu tượng

**AST** là cây mà mỗi nút thể hiện một thành phần cú pháp có ý nghĩa cho việc phân tích: khai báo, phép toán, lời gọi, điều kiện, định danh, giá trị literal... Các nhánh thể hiện quan hệ **cha–con** trong cú pháp.

Ví dụ với `const total = price + tax * quantity`, cây được **đơn giản hóa** như sau:

```text
Program
└── VariableDeclaration (const)
    └── VariableDeclarator
        ├── Identifier: total
        └── BinaryExpression: +
            ├── Identifier: price
            └── BinaryExpression: *
                ├── Identifier: tax
                └── Identifier: quantity
```

Điểm đáng chú ý: từ cây, ta xác định được rõ `+` là toán tử gốc trong biểu thức khởi tạo, còn `*` là một biểu thức con. AST bỏ qua nhiều chi tiết trình bày như số lượng khoảng trắng, kiểu xuống dòng hoặc một số dấu ngoặc **không thay đổi ý nghĩa cấu trúc**. Tuy nhiên, AST của những parser khác nhau có thể giữ hoặc loại bỏ dấu ngoặc và các metadata khác theo cách khác nhau.

## 4. CST và AST không phải cùng một thứ

Trong quá trình phân tích, bạn có thể gặp hai loại cây:

| Khía cạnh | CST — *Concrete Syntax Tree* | AST — *Abstract Syntax Tree* |
| --- | --- | --- |
| Mục tiêu | Ghi nhận cấu trúc gần với **cú pháp gốc** theo ngữ pháp, thường giữ thông tin phục vụ biểu diễn chính xác | Biểu diễn **các thành phần cú pháp quan trọng** để phân tích và xử lý |
| Dấu ngoặc, dấu phẩy, token phụ | Thường có hoặc được liên kết để dựng lại văn bản | Có thể được lược bỏ hoặc lưu qua thuộc tính phụ |
| Khoảng trắng/chú thích | Tùy parser, thường được bảo toàn để phục vụ tooling/formatter | Thường không nằm trong cây nút thực thi; có thể được gắn qua metadata |
| Trường hợp sử dụng | Formatter, refactoring giữ nguyên định dạng, IDE | Phân tích cấu trúc, tìm mẫu mã, biến đổi hoặc làm đầu vào cho phân tích dữ liệu |

Ví dụ hai cách viết `a+b` và `a + b` có thể cho **cấu trúc AST phép cộng tương đương**, dù văn bản khác. Không nên tuyệt đối hóa rằng “AST không bao giờ giữ chú thích hoặc vị trí”: nhiều thư viện vẫn gắn `loc`, `range`, `comments`, `tokens` để hiển thị cảnh báo tại dòng, cột tương ứng.

## 5. Đọc các loại nút AST thường gặp

Trong JavaScript, các tên nút sau xuất hiện trong những hệ AST quen thuộc như ESTree hoặc Babel (có khác biệt chi tiết giữa công cụ):

| Loại nút | Mã ví dụ | Ý nghĩa với người phân tích SAST |
| --- | --- | --- |
| `Identifier` | `userId` | Một tên biến/hàm/thuộc tính có thể cần liên kết tới định nghĩa |
| `StringLiteral` / `Literal` | `"hello"` | Giá trị chuỗi cố định; tên nút tùy parser |
| `MemberExpression` | `req.query.id` | Truy cập thuộc tính trên đối tượng; cần phân biệt dữ liệu từ request với giá trị đáng tin |
| `CallExpression` | `db.query(sql)` | Lời gọi có các đối số; có thể là *sink* nhạy cảm |
| `BinaryExpression` | `prefix + input` | Thể hiện phép toán; nối chuỗi SQL có thể là dấu hiệu cần rà soát |
| `VariableDeclarator` | `const sql = expr` | Nơi một biểu thức gán cho biến để sử dụng về sau |
| `IfStatement` | `if (!allowed) return;` | Nhánh điều kiện; cấu trúc có thể liên quan đến kiểm tra quyền |
| `FunctionDeclaration` | `function getOrder() {}` | Ranh giới hàm; cần xét tham số, lời gọi và cách truyền dữ liệu |
| `ReturnStatement` | `return result;` | Đường trả về từ hàm; dữ liệu nhạy cảm có thể đi ra response |

**Lưu ý về tính tương thích:** tên nút không phải chuẩn chung cho mọi ngôn ngữ. Java có AST cho `MethodInvocation`, Python có `Call`, JavaScript có `CallExpression` tùy bộ phân tích. Ngay giữa ESTree và Babel, literal và một số cú pháp mở rộng cũng được biểu diễn khác nhau. Khi đọc output của Semgrep hoặc CodeQL, hãy tra đúng mô hình cú pháp của **ngôn ngữ và phiên bản công cụ**.

### 5.1. Minh họa AST cho lời gọi có rủi ro

Xem mã:

```js
const sql = "SELECT * FROM users WHERE id = " + req.query.id;
db.query(sql);
```

Một cây **khái niệm** có thể được phác họa như sau:

```text
Program
├── VariableDeclaration
│   └── VariableDeclarator
│       ├── Identifier(sql)
│       └── BinaryExpression(+)
│           ├── StringLiteral("SELECT * FROM users WHERE id = ")
│           └── MemberExpression
│               ├── MemberExpression
│               │   ├── Identifier(req)
│               │   └── Identifier(query)
│               └── Identifier(id)
└── ExpressionStatement
    └── CallExpression
        ├── MemberExpression
        │   ├── Identifier(db)
        │   └── Identifier(query)
        └── Identifier(sql)
```

Trong cây, ta thấy **một phép cộng** tạo giá trị gán cho `sql`, và **một lời gọi** `db.query` sử dụng biến `sql`. Nhưng hai vị trí `Identifier(sql)` chưa tự có liên kết luồng dữ liệu trong cây cấu trúc thuần túy. Công cụ còn phải nhận ra chúng trỏ tới cùng biến, và giá trị không tin cậy từ `req.query.id` có thể đi tới đối số mà driver diễn giải là câu SQL.

Nếu thay câu lệnh thứ hai bằng `db.query("SELECT * FROM users WHERE id = $1", [req.query.id])`, biểu diễn AST cho `CallExpression` sẽ có **hai đối số**: chuỗi SQL cố định chứa placeholder và mảng dữ liệu. Cách tạo cú pháp SQL đã đổi, dù văn bản vẫn chứa `req.query.id`.

### 5.2. Thực hành xem AST bằng parser JavaScript

Một cách học trực quan là dùng `@babel/parser` trên dự án thử nghiệm đã cài dependency và chủ động xem loại nút. Ví dụ dưới đây **chỉ phân tích chuỗi mã**, không chạy chương trình được phân tích:

```js
// inspect-ast.mjs; cần cài @babel/parser trong môi trường thử nghiệm.
import { parse } from '@babel/parser';

const source = 'const total = price + tax * quantity;';
const ast = parse(source, { sourceType: 'module' });
const declaration = ast.program.body[0].declarations[0];
const expr = declaration.init;

console.log(declaration.id.name); // total
console.log(expr.type);            // BinaryExpression
console.log(expr.operator);        // +
console.log(expr.right.type);      // BinaryExpression
console.log(expr.right.operator);  // *
```

Để chạy trong project thử nghiệm có Node.js:

```bash
npm install --save-dev @babel/parser
node inspect-ast.mjs
```

Trên mã TypeScript hoặc JSX, parser cần các plugin cú pháp tương ứng; nếu dùng bộ parse khác thì API và tên nút có thể đổi. Mục đích thí nghiệm là **quan sát quan hệ lồng nhau**, không dùng trực tiếp đoạn log này làm công cụ phát hiện lỗ hổng.

## 6. AST giúp SAST tìm mẫu theo cấu trúc như thế nào?

### 6.1. Đối chiếu cấu trúc khác tìm chuỗi ký tự

Quy tắc dựa trên cú pháp có thể diễn đạt: “Tìm lời gọi thuộc tính `query` trên một đối tượng, mà đối số câu truy vấn là một `BinaryExpression` dùng phép `+`”. Khi so với AST, công cụ nhận ra cấu trúc tương tự dù mã có xuống dòng hoặc thêm khoảng trắng:

```js
db.query("SELECT * FROM users WHERE id = " + req.query.id);

db
  .query(
    "SELECT * FROM users WHERE id = " + req.query.id
  );
```

Ngược lại, chỉ có ký tự `db.query(...)` trong một comment hoặc string literal không tạo ra nút `CallExpression` tương ứng. Quy tắc cấu trúc cũng phân biệt đối số đầu tiên với đối số thứ hai, và dấu ngoặc có thể thay đổi cách các biểu thức lồng nhau.

Tuy nhiên, AST-only vẫn có thể báo sai nếu đoạn nối chỉ gồm chuỗi cố định, hoặc bỏ sót khi câu truy vấn được dựng trong hàm khác rồi truyền qua biến. Tên `query` cũng có thể là một phương thức **không thực thi SQL**, tùy framework.

### 6.2. Ví dụ quy tắc Semgrep theo mẫu cú pháp

Một quy tắc Semgrep tối giản cho **JavaScript**:

```yaml
rules:
  - id: demo-direct-sql-concatenation
    languages: [javascript]
    severity: WARNING
    message: "Kiểm tra nối chuỗi trực tiếp trong đối số truy vấn SQL."
    pattern: $DB.query($LEFT + $RIGHT)
```

Ví dụ mẫu này chỉ nhắm đến **lời gọi `.query(...)` với phép cộng trực tiếp ở đối số**. Semgrep sẽ đối chiếu mẫu theo cấu trúc cú pháp và sử dụng metavariable `$DB`, `$LEFT`, `$RIGHT` để khớp các biểu thức tương ứng. Quy tắc **không biết chắc** đối tượng nào thực sự là kết nối DB và dữ liệu nào không tin cậy. Đây là quy tắc **minh họa học thuật**, không phải một rule bảo mật production hoàn chỉnh.

Cho mã thử nghiệm:

```js
function direct(req, db) {
  // Dấu hiệu cần kiểm tra: dữ liệu đầu vào tham gia xây SQL.
  return db.query("SELECT * FROM users WHERE id = " + req.query.id);
}

function indirect(req, db) {
  const sql = "SELECT * FROM users WHERE id = " + req.query.id;
  return db.query(sql); // Có thể bị bỏ sót bởi mẫu trực tiếp trên.
}

function parameterized(req, db) {
  return db.query("SELECT * FROM users WHERE id = $1", [req.query.id]);
}

function constant(db) {
  return db.query("SELECT " + "1"); // Có thể bị cảnh báo dù dữ liệu cố định.
}
```

Nhận xét dự kiến:

| Hàm | Khả năng khớp quy tắc mẫu | Diễn giải |
| --- | --- | --- |
| `direct` | Có | Có nối chuỗi trực tiếp ở đối số của `.query()`; cần xác minh source và sink |
| `indirect` | Không, với mẫu trực tiếp | Dữ liệu đi qua biến `sql`; cần phân tích luồng dữ liệu hoặc quy tắc mở rộng |
| `parameterized` | Không | Đối số SQL là chuỗi cố định, dữ liệu ở mảng tham số riêng |
| `constant` | Có thể có | Mẫu thấy phép nối, nhưng cả hai toán hạng là hằng; đây là ví dụ cảnh báo cần loại bỏ bằng bối cảnh |

Giả sử lưu quy tắc vào file `demo-semgrep.yml` trong một project thử nghiệm, có thể chạy:

```bash
semgrep scan --config demo-semgrep.yml path/to/test-files
```

Đây là lời gọi minh họa: đường dẫn, phiên bản CLI và tập file cần phù hợp môi trường thực tế. Khi xây rule thật, nên tạo **bộ ca dương tính/âm tính** và kiểm tra kết quả ở phiên bản Semgrep đã chọn. Các pattern đơn giản giúp học AST nhưng **chưa đủ để đưa ra kết luận SQL injection**.

### 6.3. Metavariable và dấu chấm lửng

Trong ngôn ngữ quy tắc Semgrep, những phần như `$X` thường được dùng làm **metavariable** để khớp biểu thức hoặc thành phần phù hợp, còn `...` có thể đại diện cho phạm vi cú pháp không cần cố định chi tiết ở vị trí được hỗ trợ. Khác với tìm chuỗi văn bản, metavariable gắn với **một cấu trúc cú pháp có quan hệ ngữ nghĩa về vị trí**.

Ví dụ ý tưởng `foo($X)` tập trung vào một lời gọi có đối số cụ thể; `foo(...)` có thể tập trung vào lời gọi mà không cần biết đầy đủ danh sách đối số, tùy cơ chế khớp của công cụ. Không tự coi dấu `...` trong pattern là biểu thức chính quy `.*`: quy tắc Semgrep có cú pháp và ngữ nghĩa riêng.

## 7. Từ AST đến luồng dữ liệu: nơi phát hiện thực sự trở nên hữu ích

Một kết quả SAST đáng tin thường cần trả lời nhiều câu hỏi hơn “có lời gọi `.query` không?”:

1. **Source:** dữ liệu có thực sự đến từ nơi kẻ tấn công điều khiển như HTTP body/query/header hoặc dữ liệu bên ngoài không?
2. **Propagation:** dữ liệu đã đi qua gán biến, nối chuỗi, trả về từ hàm, tham số hàm, biến đổi hay container nào?
3. **Sanitizer / validation:** có bước xử lý phù hợp với **đúng loại sink** không? Ví dụ dữ liệu cho SQL cần tham số hóa hoặc cách tạo truy vấn an toàn thích hợp.
4. **Sink:** giá trị có thực sự đi vào vị trí có thể ảnh hưởng cú pháp SQL, lệnh hệ thống, đường dẫn file, HTML response hoặc thao tác quyền không?
5. **Control/context:** đường mã có thể chạy không, vai trò nào truy cập được, nhánh điều kiện nào bảo vệ, và ứng dụng bản nào được triển khai?

### 7.1. AST, symbol resolution, CFG và data flow bổ trợ nhau

| Biểu diễn / phân tích | Trả lời được điều gì? | Không thể kết luận chỉ nhờ nó |
| --- | --- | --- |
| **AST** | Đoạn mã có biểu thức, lời gọi, điều kiện và cấu trúc lồng nhau nào? | Dữ liệu có đi đến sink trên mọi nhánh hay có thể bị tấn công không? |
| **Name/symbol resolution** | Mỗi lần dùng tên biến/hàm liên quan đến định nghĩa nào? | Giá trị của biến ở từng đường chạy là gì? |
| **CFG — Control-Flow Graph** | Các khối lệnh/nhánh có thể được thực thi theo trật tự nào? | Một giá trị có phải do đầu vào không tin cậy tạo ra hay không? |
| **Data-flow analysis** | Giá trị hoặc thông tin có thể lan truyền qua phép gán, tham số, lời gọi như thế nào? | Đường dữ liệu đó có thực sự khai thác được ở ứng dụng chạy thật không? |
| **Taint analysis** | Giá trị từ source không tin cậy có thể đến sink nhạy cảm mà thiếu biện pháp xử lý phù hợp không? | Chắc chắn có PoC hoặc ảnh hưởng thực tế; mô hình source/sink/sanitizer có thể chưa đầy đủ |

Ví dụ:

```js
function makeSql(request) {
  return "SELECT * FROM users WHERE id = " + request.query.id;
}

function getUser(req, db) {
  const statement = makeSql(req);
  return db.query(statement);
}
```

Từ AST, ta thấy `makeSql` tạo chuỗi và `getUser` gọi `db.query(statement)`. Nhưng để phát hiện nguồn `req` tác động tới đối số truy vấn, công cụ cần theo dõi **quan hệ truyền tham số `req → request`**, giá trị trả về từ `makeSql` và việc gán cho `statement`. Một mẫu cú pháp nhìn riêng lời gọi `db.query` sẽ không thấy phép nối trực tiếp; **phân tích dữ liệu liên hàm** mới có cơ hội nối các đoạn lại.

### 7.2. Khi nào CFG giúp ích?

Xét:

```js
function find(req, db) {
  if (!req.user?.canSearch) {
    throw new Error('Forbidden');
  }
  return db.query("SELECT * FROM users WHERE id = " + req.query.id);
}
```

AST cho biết có `IfStatement` rồi đến `CallExpression`; CFG giúp phân tích các **đường thực thi** tương ứng với điều kiện. Kiểm tra `req.user?.canSearch` có thể hạn chế ai tới được truy vấn, nhưng **không biến việc nối SQL thành phép tham số hóa an toàn**. Đường khai thác có thể yêu cầu quyền nhất định, song điểm yếu vẫn cần đánh giá.

Ngược lại, nếu một nhánh không thể tới được theo ngữ nghĩa chương trình hoặc một phép xử lý bảo đảm sink chỉ nhận dữ liệu an toàn, việc phân tích ngữ nghĩa có thể giúp giảm cảnh báo. Trên thực tế, phân tích tĩnh thường phải **xấp xỉ** các đường có thể xảy ra để cân bằng độ bao phủ, độ chính xác và thời gian chạy.

### 7.3. Tại sao phân tích tĩnh có false positive và false negative?

Các nguyên nhân thường gặp:

- **Mô hình chưa đầy đủ:** công cụ không biết một wrapper tự viết đã tham số hóa SQL hoặc không biết nguồn dữ liệu mới của framework.
- **Gọi hàm động:** reflection, dynamic import, callback, dispatch qua interface hoặc runtime-generated code khiến đường gọi khó suy luận.
- **Luồng dữ liệu phức tạp:** giá trị đi qua nhiều lớp, hàng đợi, serialization, template engine hoặc hàm thư viện không có mô hình.
- **Điều kiện runtime:** cấu hình, feature flag, vai trò, secret và giá trị trong DB quyết định một đoạn có chạy hay không.
- **Mức độ xấp xỉ:** phân tích quá rộng có thể báo đường không khả thi; phân tích quá hẹp có thể bỏ sót đường thực.
- **Bảo vệ phù hợp với từng ngữ cảnh:** HTML escaping không thay thế SQL parameterization; kiểm tra role không thay thế kiểm tra quyền sở hữu đơn hàng.

Khi gặp cảnh báo, cần xác minh **đường dữ liệu, điều kiện, API thực thi và phiên bản**. Một finding là tín hiệu kỹ thuật đáng xem xét, **không tự động là bằng chứng lỗ hổng đã khai thác**.

## 8. Semgrep và CodeQL sử dụng biểu diễn mã như thế nào?

### 8.1. Semgrep: mẫu cú pháp, quy tắc và taint

Semgrep cho phép tìm những cấu trúc mã bằng các pattern gần với cú pháp của ngôn ngữ được quét. Với quy tắc phù hợp, nó có thể nhận ra lệnh gọi, gán biến, biểu thức điều kiện hoặc các khối code bất kể khoảng trắng và xuống dòng. Semgrep cũng hỗ trợ **taint analysis** ở những cấu hình và ngôn ngữ được hỗ trợ, nơi người viết rule khai báo sources, sinks và các bước xử lý liên quan.

Ba tình huống điển hình:

- **Syntactic pattern:** tìm lời gọi API nguy hiểm, ví dụ một hàm giải tuần tự hóa với tham số không được xem xét.
- **Structural conditions:** kết hợp pattern và điều kiện để tìm đoạn gọi hàm có dạng cụ thể nhưng thiếu một thuộc tính/điều kiện.
- **Taint rule:** theo dõi dữ liệu đầu vào không tin cậy tới sink qua phép gán, lời gọi hoặc biến đổi trong phạm vi khả năng của bộ máy phân tích.

**Không mặc định mọi rule Semgrep đều có phân tích liên hàm đầy đủ**. Phạm vi dữ liệu, các ngôn ngữ được hỗ trợ và tính năng có thể khác giữa loại rule, phiên bản và chế độ chạy. Hãy xem mô tả rule và bằng chứng cụ thể của finding.

### 8.2. CodeQL: biểu diễn mã để truy vấn cấu trúc và quan hệ

CodeQL dùng công cụ trích xuất (*extractor*) theo ngôn ngữ để tạo **cơ sở dữ liệu phân tích mã**. Người viết truy vấn sử dụng ngôn ngữ **QL** và các thư viện của CodeQL để tìm những quan hệ như **biểu thức gọi nào dùng đối số gì**, **biến nào tham chiếu tới định nghĩa nào**, hoặc **dữ liệu có thể đi qua đường nào từ source đến sink**. Các thư viện AST và data flow là những lớp cung cấp khả năng phân tích khác nhau.

Hình dung truy vấn như sau — **mã giả, không phải truy vấn QL có thể chạy**:

```text
FROM source = HTTP_REQUEST_INPUT
     sink   = SQL_QUERY_TEXT_ARGUMENT
WHERE source CAN_FLOW_TO sink
      AND no_effective_sql_parameterization_on_this_path
REPORT source, sink, relevant_path
```

Trong thực tế, một truy vấn cần sử dụng **API QL đúng theo ngôn ngữ**, định nghĩa source/sink/sanitizer/barrier và phân tích luồng phù hợp. Không thể dùng một truy vấn giả định chung cho mọi ngôn ngữ. Việc xây dựng database và trích xuất mã cũng phải khớp với dự án; một database thiếu phần mã được build hoặc trích xuất lỗi sẽ tạo **khoảng trống bao phủ**.

### 8.3. So sánh vai trò ở mức cơ chế

| Câu hỏi | Semgrep (rule cấu trúc) | CodeQL (truy vấn có thư viện mã) |
| --- | --- | --- |
| Có mẫu lời gọi hoặc biểu thức cụ thể không? | Thường phù hợp, rule viết gần cú pháp mã | Có thể truy vấn AST và quan hệ liên quan |
| Dữ liệu request đi qua nhiều hàm đến SQL không? | Cần rule taint phù hợp, tùy chế độ và phạm vi hỗ trợ | Có thể dùng thư viện data flow/taint để truy vết khi mô hình đầy đủ |
| Dòng mã và cách trình bày có ảnh hưởng lớn không? | Không khi pattern được phân tích theo cú pháp đúng | Truy vấn cấu trúc dựa trên mã đã trích xuất, ít phụ thuộc định dạng |
| Công cụ có tự hiểu chính sách tenant của sản phẩm không? | Không, cần cấu hình/rule và kiểm chứng | Không, cần mô hình hóa chính sách và kiểm chứng |
| Có thể kết luận lỗ hổng có thể khai thác ngay không? | Không chỉ từ finding | Không chỉ từ finding |

Phân biệt quan trọng: cả hai đều nằm trong nhóm **SAST** nhưng có những cách viết quy tắc và phân tích khác nhau; không nên khẳng định chúng dùng **cùng một định dạng AST** hoặc có cùng khả năng truy vết dữ liệu cho mọi ngôn ngữ.

## 9. Mối liên hệ giữa AST trong SAST và DAST

SAST hoạt động với mã, cú pháp và các biểu diễn phân tích nên có thể phát hiện một số vấn đề **trước khi ứng dụng chạy**. DAST hoạt động với **hành vi của ứng dụng đã triển khai** bằng request/response, có thể xác nhận sự khác biệt khi dữ liệu kiểm thử đi qua các ranh giới thực tế như reverse proxy, xác thực và cơ sở dữ liệu.

| Câu hỏi kiểm thử | SAST dựa trên AST/data flow | DAST (ví dụ ZAP) |
| --- | --- | --- |
| Có đoạn mã xây dựng SQL bằng phép nối chuỗi từ đầu vào không? | Thấy biểu thức và đường dữ liệu đáng ngờ | Không nhìn trực tiếp AST hay dòng mã; quan sát phản hồi ứng dụng |
| Có endpoint thực sự phục vụ một request chưa xác thực không? | Có thể thấy route/middleware, nhưng ngữ cảnh chạy có thể thiếu | Có thể thử request trong môi trường có quyền |
| API có rò rỉ dữ liệu khách A cho khách B không? | Có thể giúp rà chỗ thiếu kiểm tra quyền | Cần kiểm thử nhiều phiên/tài khoản và dữ liệu cụ thể; ZAP mặc định có thể không tự bao phủ nghiệp vụ |
| Cảnh báo SAST có áp dụng cho bản staging này không? | So sánh commit, đường mã, lời gọi, kiểm soát | Xác nhận tuyến thực thi và hành vi trong điều kiện triển khai cụ thể |
| Một lần quét không báo lỗi có chứng minh an toàn không? | Không: phụ thuộc rule, parse, extractor, mô hình dữ liệu | Không: phụ thuộc phạm vi crawl, xác thực, dữ liệu và dạng phép kiểm tra |

Ví dụ, kết quả Semgrep phát hiện nối chuỗi SQL trong `searchUsers` cần được kiểm tra liệu chức năng có còn được gọi hay không, có tham số hóa ở lớp khác hay không và phiên bản staging có chứa mã đó hay không. Nếu có nghi vấn thật, có thể xác nhận bằng **kiểm thử an toàn trong môi trường được cho phép**. Với ZAP, cần cấu hình đúng đích, phạm vi, danh tính và dữ liệu; passive scan không thay thế active scan, và active scan không được chạy tùy tiện trên hệ thống thật.

## 10. Thực hành phân loại cảnh báo dựa trên AST

### Tình huống A: tìm chuỗi trong bình luận

```js
// TODO: từng có db.query("SELECT ..." + userInput), đã thay thế.
const sql = "SELECT * FROM users WHERE id = $1";
db.query(sql, [req.query.id]);
```

**Nhận định:** lời nhắc trong comment không phải lời gọi đang thực thi; đoạn code còn lại dùng tham số PostgreSQL đúng vị trí. Quy tắc tìm chuỗi thô có thể gây nhiễu; quy tắc cú pháp đúng sẽ nhận dạng lời gọi và phân biệt comment. Cần kiểm tra driver và cơ chế tham số hóa thực tế nếu chưa chắc.

### Tình huống B: phép nối nằm trong biến trung gian

```js
const statement = "SELECT * FROM users WHERE id = " + req.query.id;
db.query(statement);
```

**Nhận định:** rule cấu trúc chỉ tìm nối chuỗi ngay trong `.query(...)` có thể bỏ sót. Nhưng theo **luồng dữ liệu** từ `req.query.id` qua `statement` tới đối số chứa SQL của `db.query`, đây là mẫu đáng xác minh. Không xếp “an toàn” chỉ vì một rule không nêu finding.

### Tình huống C: tạo truy vấn có tham số

```js
const statement = "SELECT * FROM users WHERE id = $1";
db.query(statement, [req.query.id]);
```

**Nhận định:** `req.query.id` nằm trong mảng tham số, không được nối vào câu SQL. Nếu cảnh báo phát sinh từ rule quá rộng, có thể là **false positive** với vị trí này; cần ghi căn cứ và giữ kiểm tra đầu vào/kiểu dữ liệu theo yêu cầu nghiệp vụ. Điều này **không kết luận** các chức năng khác an toàn.

### Tình huống D: kiểm tra quyền xuất hiện trong AST

```js
app.get('/orders/:id', requireAuthenticated, async (req, res) => {
  const order = await orders.findById(req.params.id);
  return res.json(order);
});
```

**Nhận định:** AST cho thấy middleware `requireAuthenticated` và lời gọi `orders.findById`, nhưng không nói rõ `findById` có kiểm tra **chủ sở hữu, tenant và quyền đọc** trong tầng dữ liệu hay không. Tồn tại authentication không bảo đảm authorization. Cần đọc implementation hoặc chính sách và kiểm thử với hai tài khoản có quyền khác nhau. Nếu tìm thấy phân quyền đúng bên trong `findById`, một cảnh báo “thiếu kiểm tra quyền” ở route có thể là false positive. Nếu không có, có thể là BOLA/IDOR cần xử lý.

### Bảng kết luận

| Tình huống | Loại bằng chứng hiện có | Bước kiểm tra tiếp theo |
| --- | --- | --- |
| A | AST phân biệt lời gọi thực với comment; đối số đã tách | Xác minh driver/placeholder; đóng finding thô nếu có căn cứ |
| B | Đường dữ liệu nghi vấn qua biến trung gian | Dùng data flow, đọc mã, xem đường thực thi; kiểm thử an toàn trên staging |
| C | Mẫu tham số hóa đúng tại sink SQL được xem xét | Ghi lý do nếu rule cảnh báo sai, duy trì rule/test hồi quy |
| D | AST cho thấy authentication nhưng thiếu ngữ cảnh authorization | Rà phân quyền ở tầng sâu; kiểm thử API hai chủ thể |

## 11. Đưa hiểu biết về AST vào quy trình CI/CD

Một quy trình SAST có giá trị cần kiểm soát cả **độ bao phủ phân tích** và **chất lượng quy tắc**. Không nên chỉ đặt tiêu chí “Semgrep/CodeQL chạy không có alert” mà bỏ qua khả năng parser hoặc extractor đã không đọc được một phần mã.

```text
Pull request / commit xác định
  ├─ Kiểm tra danh sách file, ngôn ngữ, generated code và cấu hình scan
  ├─ Parse / extract / build analysis database (nếu công cụ yêu cầu)
  │    └─ Nếu lỗi: báo trạng thái phân tích chưa hoàn tất, không coi là PASS
  ├─ Semgrep: rule cấu trúc và rule taint phù hợp
  ├─ CodeQL: truy vấn AST, data flow/taint phù hợp ngôn ngữ
  ├─ Phân loại finding mới theo source, sink, luồng và kiểm soát
  └─ Sửa mã, bổ sung kiểm thử hồi quy cho lỗ hổng đã xác nhận
                   │
                   ▼
Triển khai cùng commit lên staging được phép
  ├─ Kiểm thử API có ngữ cảnh (ví dụ hai người dùng cho BOLA)
  └─ ZAP passive/active theo phạm vi và dữ liệu giả được phê duyệt
                   │
                   ▼
Tổng hợp finding, quyết định phát hành và lưu bằng chứng
```

### 11.1. Bộ test dành cho chính quy tắc SAST

Khi thêm một quy tắc tìm mẫu theo AST, tạo bộ kiểm tra tối thiểu gồm:

| Nhóm test | Mã thử | Kỳ vọng đối với rule nối chuỗi trực tiếp minh họa |
| --- | --- | --- |
| Dương tính | `db.query("SELECT " + req.query.id)` | Có finding để người đọc xác minh |
| Âm tính cú pháp | `db.query("SELECT * FROM t WHERE id = $1", [req.query.id])` | Không có finding của rule này |
| Cảnh báo sai điển hình | `db.query("SELECT " + "1")` | Rule mẫu có thể báo; cần tinh chỉnh hoặc phân loại |
| Bỏ sót điển hình | `const sql = "SELECT " + req.query.id; db.query(sql)` | Rule mẫu bỏ sót; cần rule/data flow bổ sung |
| Không phải code thực thi | `// db.query("SELECT " + value)` | Không có finding từ đối chiếu AST |
| Khác định dạng | `db.query(\n  "SELECT " + req.query.id\n)` | Có cùng cấu trúc và kỳ vọng khớp |

Không cần biến mọi tình huống trên thành **test hồi quy phát hiện lỗ hổng của ứng dụng**: những ví dụ trên trước hết nhằm kiểm tra **hành vi của rule**. Sau khi xác nhận một lỗ hổng có thật, mới bổ sung kiểm thử ứng dụng về **đầu vào, hành vi mong đợi và hậu quả**.

### 11.2. Thông tin cần giữ cùng một finding

```text
Rule ID: demo-direct-sql-concatenation
Engine / version / ruleset: Semgrep hoặc CodeQL phiên bản xác định
Commit / language / path / line: nơi phát hiện trong bản mã được quét
Evidence: mẫu AST hoặc đường data flow được công cụ nêu
Source / sink / sanitizer: ghi rõ khi bài phân tích có sử dụng
Reachability / runtime context: đã xác minh hay còn thiếu
Disposition: confirmed / suspected / false positive / not applicable
Remediation: sửa nguyên nhân, người phụ trách, commit và test hồi quy
Re-scan / runtime verification: kết quả quét lại và DAST/API test nếu cần
```

Nếu scanner **không parse được mã**, cần ghi thành lỗi bao phủ hoặc lỗi phân tích, không coi đó là không có finding. Khi suppressed/ignored, nên ghi phạm vi và lý do cụ thể; không tắt cả quy tắc toàn dự án chỉ vì một cảnh báo sai.

## 12. Những nhầm lẫn thường gặp về AST và SAST

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “AST là một regex nâng cao.” | AST là **biểu diễn cấu trúc cú pháp**; regex xử lý văn bản theo mẫu ký tự, không tự biểu diễn quan hệ lồng nhau của cú pháp tổng quát. |
| “Thấy `db.query` trong AST là SQL injection.” | Cần kiểm tra **dữ liệu vào, cách xây SQL, tham số hóa, đường thực thi và bối cảnh**. |
| “AST có luôn thông tin giá trị biến ở runtime.” | AST biểu diễn mã; cần phân tích ngữ nghĩa/data flow và vẫn có giới hạn trước hành vi thực tế. |
| “SAST báo không có lỗi nghĩa là ứng dụng an toàn.” | Quy tắc, ngôn ngữ, phiên bản, parser, extractor và các phần mã được quét quyết định mức bao phủ. |
| “CodeQL và Semgrep cùng chung một AST.” | Mỗi công cụ có parser, biểu diễn mã, thư viện và quy tắc riêng; không suy tính năng từ tên AST. |
| “DAST sẽ đọc AST để xác nhận finding.” | DAST quan sát **request/response và hành vi ứng dụng chạy thật**, không cần truy cập AST. |
| “Có auth middleware là đã hết lỗi truy cập vượt quyền.” | Xác thực danh tính không thay thế **phân quyền trên từng hành động và đối tượng**. |
| “Cảnh báo sai thì phải xóa toàn bộ rule.” | Trước hết xác minh bằng chứng, giới hạn suppression hoặc cải thiện rule và test. |

## 13. Bài tập thực hành

### Bài 1. Vẽ AST thủ công

Cho đoạn JavaScript:

```js
const result = (base + fee) * count;
```

**Yêu cầu:** cho biết toán tử ở gốc của biểu thức khởi tạo, hai nhánh con và lý do khác với cây của `base + fee * count`.

**Đáp án tham khảo:** gốc là `BinaryExpression(*)`; nhánh trái là `BinaryExpression(+)` với `base`, `fee`; nhánh phải là `Identifier(count)`. Với `base + fee * count`, gốc là `+`, nhánh phải là `*` vì ưu tiên toán tử. Việc đặt ngoặc thay đổi cấu trúc phép tính.

### Bài 2. Chọn loại phân tích phù hợp

Cho mã:

```js
function makeCommand(req) {
  return req.query.file;
}

function run(req, executor) {
  const input = makeCommand(req);
  return executor.runFile(input);
}
```

**Câu hỏi:** AST đơn lẻ biết điều gì? Nếu `runFile` sử dụng đường dẫn file nhạy cảm, cần thêm bước gì để điều tra nguy cơ path traversal hoặc truy cập file ngoài phạm vi?

**Đáp án tham khảo:** AST cho biết có các hàm, phép gọi, biến `input` và nguồn thuộc tính `req.query.file`. Cần giải quyết các liên kết hàm/biến và theo dõi data flow từ request qua `makeCommand` đến `runFile`; sau đó tìm hiểu **ngữ nghĩa thực của `runFile`**, cơ chế chuẩn hóa đường dẫn, kiểm tra thư mục cho phép và quyền của ứng dụng. Không kết luận path traversal chỉ dựa vào tên hàm hoặc việc có `req.query.file`.

### Bài 3. Thiết kế ba kiểm thử cho rule Semgrep

**Yêu cầu:** đề xuất một ca phải có cảnh báo, một ca không nên cảnh báo và một ca chứng minh rule AST đơn giản có thể bỏ sót nguy cơ.

**Đáp án tham khảo:** `db.query("SELECT " + req.query.id)` nên khớp rule nối chuỗi trực tiếp; `db.query("SELECT ... $1", [req.query.id])` không có phép nối ở đối số SQL nên không khớp; `const sql = "SELECT " + req.query.id; db.query(sql)` minh họa nguy cơ qua biến trung gian mà rule chỉ so mẫu tại lời gọi có thể bỏ qua. Với ca thứ ba, dùng rule taint hoặc phân tích luồng dữ liệu để kiểm tra thêm.

## 14. Checklist khi đọc một kết quả SAST dựa trên cú pháp

- [ ] File, ngôn ngữ, phiên bản và parser/extractor đã được phân tích thành công chưa?
- [ ] Finding đề cập đúng **loại nút** và **đường mã** hay chỉ là chuỗi trùng ngẫu nhiên?
- [ ] Mẫu quy tắc có xét đủ **đối số, phép toán, thứ tự thực hiện** và cấu trúc lồng nhau không?
- [ ] Nguồn dữ liệu có thật sự không tin cậy và **đến từ tác nhân nào**?
- [ ] Sink có thật sự nhạy cảm trong framework/driver cụ thể không?
- [ ] Giá trị có đi qua biến, hàm, nhánh điều khiển hoặc thư viện mà rule hiện tại bỏ qua không?
- [ ] Biện pháp xử lý dữ liệu có hiệu lực với **đúng ngữ cảnh** (SQL, HTML, command, path, authorization) không?
- [ ] Đoạn mã có được triển khai và có đường chạy liên quan đến tài sản cần bảo vệ không?
- [ ] Đã phân biệt **mẫu đáng ngờ**, **lỗ hổng xác nhận** và **khả năng khai thác trong runtime** chưa?
- [ ] Có test dương tính, âm tính, false-positive và false-negative điển hình cho rule không?
- [ ] Những nghi vấn cần xác minh runtime đã được đưa vào kiểm thử API hoặc ZAP trong môi trường được phép chưa?
- [ ] Kết luận và suppression (nếu có) đã gắn với bằng chứng, chủ sở hữu và lần kiểm tra lại chưa?

**Ghi nhớ:** parser chuyển các token thành **cấu trúc**, AST giúp SAST hiểu mã gồm những biểu thức và lời gọi nào, còn phân tích ngữ nghĩa, CFG và luồng dữ liệu giúp theo dấu cách giá trị đi qua chương trình. Semgrep và CodeQL sử dụng những cơ chế này theo cách khác nhau để tạo finding; ZAP và kiểm thử API bổ sung bằng chứng từ ứng dụng đang chạy. Hiểu đúng từng lớp phân tích là nền tảng để **viết quy tắc có ích, đọc kết quả chính xác và giảm cảnh báo sai** trong DevSecOps.
