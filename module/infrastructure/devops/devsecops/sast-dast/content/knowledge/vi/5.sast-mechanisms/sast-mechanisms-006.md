# Phân biệt so khớp mẫu với phân tích ngữ nghĩa

## 1. Vì sao cần phân biệt hai cách phát hiện lỗi trong SAST?

**SAST (Static Application Security Testing)** phân tích chương trình mà không cần chạy ứng dụng để tìm những cấu trúc và đường đi có thể gây lỗi bảo mật. Người mới học thường thấy công cụ báo một dòng mã nguy hiểm rồi cho rằng nó “đã hiểu chương trình”. Nhưng có nhiều cấp độ phân tích, từ tìm một chuỗi ký tự xuất hiện trong file đến xác định đầu vào không đáng tin có thể truyền qua nhiều hàm tới thao tác nhạy cảm.

Trong mô-đun **DEVSECOPS_SAST_DAST**, việc phân biệt **so khớp mẫu** (*pattern matching*) với **phân tích ngữ nghĩa** (*semantic analysis*) giúp chọn kỹ thuật phù hợp, đọc kết quả Semgrep/CodeQL, xác minh cảnh báo sai và bổ sung phép kiểm DAST bằng OWASP ZAP trong CI/CD. Không phải mọi kết quả của một công cụ SAST đều dùng cùng cơ chế; **Semgrep có khả năng so khớp cấu trúc và phân tích taint theo cấu hình**, còn **CodeQL có thể biểu diễn quan hệ ngữ nghĩa, luồng điều khiển và luồng dữ liệu bằng truy vấn**. Mức độ chính xác luôn phụ thuộc ngôn ngữ, bộ quy tắc, mô hình thư viện và cách cấu hình thực tế.

Ví dụ, khi tìm chuỗi `query(` trong repository, ta có thể gặp cả truy vấn SQL được tham số hóa an toàn và truy vấn ghép trực tiếp input của người dùng. Một kết quả khớp mẫu mới chứng minh **có cấu trúc cần xem xét**; muốn đánh giá khả năng SQL Injection, ta còn phải hiểu giá trị input, cách dựng truy vấn và cách thư viện SQL xử lý tham số.

Sau bài này, người học có thể:

- Phân biệt tìm kiếm văn bản, so khớp AST và phân tích dựa trên ngữ nghĩa.
- Giải thích vai trò của tên/kiểu, CFG, call graph, data flow, taint và ngữ cảnh gọi hàm.
- Đọc một phát hiện như **giả thuyết cần kiểm tra**, xác định false positive hoặc false negative dựa trên bằng chứng.
- Chọn quy tắc nhanh trong pull request và truy vấn sâu hơn theo rủi ro, sau đó đối chiếu với DAST/kiểm thử API.
- Thiết kế tiêu chí chặn và lưu bằng chứng trong pipeline DevSecOps.

## 2. Ba mức phân tích dễ bị gọi chung là “tìm mẫu”

Thuật ngữ *pattern* có thể nói đến biểu thức chính quy trên văn bản hoặc cấu trúc cú pháp trong AST. Hai trường hợp khác nhau đáng kể.

| Mức | Đầu vào công cụ quan sát | Điều có thể nhận ra | Điều **chưa đủ** để kết luận |
|---|---|---|---|
| **Tìm kiếm văn bản / regex** | Các ký tự trong file | Từ khóa, tên hàm, chuỗi trông giống secret, mẫu văn bản | Cú pháp thực sự là lời gọi hay chỉ ở comment/string; dữ liệu có nguy hiểm không |
| **So khớp cấu trúc cú pháp (AST)** | Các nút biểu diễn lệnh, biểu thức, lời gọi, tham số, khối mã | Mẫu code tương đương về cấu trúc dù thay tên biến/định dạng | Ràng buộc runtime, các lời gọi gián tiếp, độ tin cậy của dữ liệu và tác dụng thực của hàm |
| **Phân tích ngữ nghĩa** | Cú pháp kết hợp thông tin tên/kiểu, luồng điều khiển, truyền dữ liệu, lời gọi và mô hình chương trình | Liên hệ source–sink, các nhánh và điều kiện, hành vi qua nhiều hàm, tác dụng của một số phép kiểm | Có thể vẫn thiếu thông tin runtime, quyền nghiệp vụ, cấu hình hoặc các đường đi không được mô hình hóa |

Ranh giới không phải ba ngăn tách biệt. Một **quy tắc kết hợp** có thể bắt đầu từ mẫu AST để xác định source/sink rồi dùng thuật toán lan truyền taint, hoặc dùng truy vấn CodeQL tìm loại lời gọi và ràng buộc bằng phân tích dữ liệu. *Semantic* cũng không phải một chế độ bật/tắt duy nhất: công cụ có thể hiểu tên hàm nhưng chưa phân tích liên thủ tục, hoặc có data flow nhưng chưa xét khả năng thực thi của tất cả đường đi.

### 2.1. Tìm chuỗi giống code dễ khớp sai

```js
// FIXME: đánh giá db.query dùng chuỗi ghép trước khi phát hành.
const example = "db.query(req.query.id)";

// Một lời gọi thật với tham số hóa (theo driver PostgreSQL):
const rows = await db.query('SELECT id FROM users WHERE id = $1', [id]);
```

Tìm `db.query(` theo văn bản có thể khớp **comment**, **string literal** và lời gọi hợp lệ. Regex có thể hữu ích để tìm dấu hiệu đơn giản trên nhiều file, nhưng tự nó không biết thành phần nào là code được thực thi. Những giới hạn này rõ hơn với mã được xuống dòng, đổi alias, tạo động hoặc nhúng trong template string.

### 2.2. AST giúp nhận biết cấu trúc lệnh

Với đoạn mã:

```js
const output = executeCommand(userInput);
```

AST giản lược có dạng:

```text
VariableDeclaration
└── CallExpression
    ├── callee: Identifier(executeCommand)
    └── arguments[0]: Identifier(userInput)
```

Một mẫu cú pháp “lời gọi `executeCommand` với một đối số” có thể khớp bất kể khoảng trắng, xuống dòng hoặc tên biến đối số. Nhưng AST của một dòng lệnh **không tự trả lời** `userInput` lấy từ request hay hằng số, `executeCommand` là hàm nào khi có nhiều định nghĩa, và liệu lời gọi có thực sự xảy ra trên nhánh chạy được hay không.

## 3. So khớp mẫu: cơ chế, lợi ích và ranh giới

Một rule dựa trên mẫu đặt câu hỏi tương tự: **“Có đoạn mã với cấu trúc này không?”** Mẫu có thể chỉ định lời gọi hàm, biểu thức, một khối `if`, hoặc quan hệ cú pháp giữa các phần code. Mức độ cụ thể của mẫu quyết định số kết quả và mức độ nhiễu.

### 3.1. Ví dụ từ một mẫu Semgrep

Giả sử đội phát triển muốn rà soát việc sử dụng `exec(...)` trong JavaScript vì đây là vị trí nhạy cảm khi tham số có thể chứa dữ liệu không tin cậy. Một quy tắc Semgrep **cấu trúc đơn giản** được minh họa như sau:

```yaml
rules:
  - id: review-exec-call
    languages: [javascript]
    severity: WARNING
    message: Rà soát lời gọi exec và nguồn tạo câu lệnh.
    pattern: exec($COMMAND, ...)
```

Lệnh quét minh họa sau giả định quy tắc trên được lưu trong `rules/review-exec.yml`:

```bash
semgrep scan --config rules/review-exec.yml .
```

`$COMMAND` là **metavariable** đại diện cho một biểu thức; `...` đại diện cho những đối số có thể có. Mẫu giúp phát hiện một lời gọi có tên phù hợp, nhưng không tự chứng minh injection:

```js
import { exec } from 'node:child_process';

exec('echo ready');             // Câu lệnh hằng: vẫn khớp mẫu.
exec(req.query.command);        // Đầu vào HTTP không tin cậy: đáng kiểm tra.
```

Vì cùng khớp, rule này nên tạo **đầu việc rà soát**, không nên mặc định gán mọi phát hiện là lỗ hổng đã xác minh. Ngoài ra, một alias `const run = exec; run(input);` hoặc framework đặc thù có thể không được nhận diện bằng mẫu tên `exec(...)` đơn giản. Khả năng mô hình binding và alias phụ thuộc loại phân tích thực hiện.

> Phạm vi minh họa là rule phát hiện vị trí sử dụng API nhạy cảm, không phải bộ quy tắc bảo mật hoàn chỉnh cho shell command injection. Ứng dụng thực cần phân biệt hàm chuẩn `child_process.exec`, hàm khác trùng tên, nguồn dữ liệu, validation, quyền và cơ chế gọi tiến trình.

### 3.2. Kết hợp nhiều mẫu để tăng độ chọn lọc

Nhiều công cụ cho phép kết hợp các điều kiện như **pattern phải có**, **pattern loại trừ**, **nằm trong một đoạn mã nhất định** hoặc **giá trị metavariable phải thỏa một điều kiện**. Chẳng hạn, muốn rà soát chỗ tạo SQL bằng template string và truyền tới hàm query, có thể hạn chế mẫu vào module truy vấn thay vì tìm mọi `query(`. Việc thêm điều kiện có thể giảm cảnh báo sai, nhưng cũng có thể tạo **false negative** nếu biến đổi tên hàm, dùng wrapper hoặc có đường gọi khác.

Khi soạn rule, nên dùng một tập mẫu nhỏ gồm **ví dụ cần phát hiện** và **ví dụ cần bỏ qua**; xác minh rule không chỉ khớp đúng đoạn code đã dùng để viết nó. Cần quản lý version rule vì một thay đổi nhỏ có thể làm khác số lượng cảnh báo trên cả repository.

### 3.3. Khi nào so khớp mẫu đặc biệt hữu ích?

- Cấm hoặc rà soát một API được xác định rõ, ví dụ một hàm mật mã đã ngừng dùng.
- Phát hiện cấu hình hoặc anti-pattern có cấu trúc ổn định trong mã.
- Kiểm tra quy ước bảo mật nội bộ, chẳng hạn mọi endpoint nhạy cảm phải đăng ký middleware phù hợp (kèm review vì mẫu có thể bỏ sót luồng động).
- Cảnh báo nhanh khi developer tạo pull request, giúp sửa lỗi gần vị trí mã.
- Tìm điểm bắt đầu cho triage trước khi chạy phân tích ngữ nghĩa đắt hơn.

Điểm mạnh là dễ giải thích và thường chạy nhanh trên những mẫu đã xác định. Hạn chế là kết quả có thể quá rộng nếu rule mơ hồ, hoặc quá hẹp nếu code được viết theo cấu trúc không dự đoán trước.

## 4. Phân tích ngữ nghĩa: công cụ cần biết thêm điều gì?

**Ngữ nghĩa** là thông tin giúp hiểu mã đang tham chiếu đối tượng nào và có thể thực hiện hành vi nào, vượt ra ngoài hình dạng cú pháp. Các lớp phân tích thường phối hợp:

| Lớp phân tích | Câu hỏi | Vai trò đối với phát hiện bảo mật |
|---|---|---|
| **Name/binding resolution** | Tên `query` hay `exec` trỏ đến hàm nào? | Giảm nhầm lẫn hàm trùng tên, tìm lời gọi qua import hoặc alias khi được hỗ trợ |
| **Type inference / type information** | Giá trị là chuỗi, số, đối tượng hoặc kiểu thư viện nào? | Phân biệt API, phương thức và thao tác hợp lệ theo kiểu |
| **Control-Flow Graph (CFG)** | Nhánh, vòng lặp, `return`, `throw` nào có thể được đi qua? | Kiểm tra guard có thực sự chặn đường đến thao tác nhạy cảm |
| **Call graph** | Hàm nào có thể gọi hàm nào? | Nối HTTP handler, service, repository, thư viện và callback |
| **Data flow** | Giá trị và phép biến đổi nào dẫn từ điểm A đến B? | Xác định input có ảnh hưởng đến tham số của một sink không |
| **Taint analysis** | Dữ liệu không đáng tin có thể tới sink khi chưa xử lý an toàn không? | Tìm các khả năng injection, rò rỉ dữ liệu và các luồng nguy hiểm |
| **Path/context sensitivity** | Điều kiện đường đi và ngữ cảnh gọi hàm có được phân biệt không? | Giảm nhánh bất khả thi và nhầm lẫn giữa nhiều lời gọi cùng hàm |
| **Library/framework modeling** | Công cụ hiểu `db.query`, router, sanitizer và API riêng ra sao? | Nhận diện sink và hành vi không viết trực tiếp trong code dự án |

Không phải bộ phân tích nào cũng có tất cả các lớp, và mỗi lớp có nhiều cấp độ chi tiết. *Hiểu ngữ nghĩa* không có nghĩa là tái tạo đầy đủ một lần chạy thực tế. Chương trình có reflection, dynamic dispatch, native module, plugin hoặc mã sinh tại runtime có thể khiến đồ thị thiếu cạnh hay suy luận quá rộng.

### 4.1. CFG giúp kiểm tra nhánh bảo vệ

Xét đoạn code cố ý thiếu `return`:

```js
async function getOrder(req, res) {
  const order = await repo.load(req.params.id);
  if (!order) return res.sendStatus(404);

  if (order.ownerId !== req.user.id) {
    auditDenied(req.user.id, order.id);
  }

  return res.json(order);
}
```

Mẫu cú pháp có thể thấy một `if` kiểm tra chủ sở hữu, nhưng **luồng điều khiển** chỉ ra hai nhánh đều nhập lại tại `res.json(order)`:

```mermaid
flowchart TD
    A([Entry]) --> B["Tải order"]
    B --> C{"Tìm thấy order?"}
    C -- Không --> D["return 404"]
    C -- Có --> E{"Khác chủ sở hữu?"}
    E -- Có --> F["auditDenied(...)"]
    E -- Không --> G["res.json(order)"]
    F --> G
    D --> H([Exit])
    G --> H
```

Đường đi khác chủ sở hữu vẫn có thể trả dữ liệu. Sửa bằng cách **kết thúc yêu cầu** ở nhánh từ chối, ví dụ `return res.sendStatus(403)` theo hợp đồng API. Tuy nhiên CFG tự nó chưa biết `req.user` đã xác thực hay hàm `auditDenied` có ném lỗi; phải kiểm tra các hàm liên quan và mô hình runtime.

### 4.2. Data flow theo dõi giá trị, không chỉ tên biến

Xét đoạn sau:

```js
const raw = req.query.userId;
const copied = raw;
const sql = `SELECT id FROM users WHERE id = ${copied}`;
await db.query(sql);
```

Một mẫu chỉ tìm `db.query(req.query.userId)` sẽ **không khớp**, vì mã dùng nhiều biến trung gian. Phân tích data flow có thể nối `req.query.userId → raw → copied → sql → db.query`. Đây là lý do một lỗi có thể được nhận diện dù không xuất hiện dưới một cấu trúc trực tiếp. Phân tích vẫn cần hiểu cách `db.query` xử lý chuỗi SQL và môi trường thực thi.

### 4.3. Taint analysis thêm khái niệm nguồn, sink và sanitizer

Trong mô hình phổ biến:

- **Source**: nơi xuất hiện dữ liệu không tin cậy, ví dụ query param, body, header hoặc giá trị đến từ hệ thống ngoài.
- **Propagation**: cách dữ liệu được chuyển qua phép gán, ghép chuỗi, hàm, thuộc tính và giá trị trả về.
- **Sink**: vị trí thao tác nhạy cảm, ví dụ tạo câu SQL động, thực thi lệnh hệ thống, xuất HTML hoặc ghi log có dữ liệu nhạy cảm.
- **Sanitizer/validator**: bước xử lý được mô hình tin là đủ để làm dữ liệu an toàn **cho sink cụ thể**, không phải một hàm “làm sạch” dùng được cho mọi ngữ cảnh.

Đường dữ liệu từ source tới sink được gọi là **taint path** nếu phân tích xác định đầu vào không tin cậy vẫn có thể ảnh hưởng tới sink theo mô hình. Nhưng có đường đi tĩnh không có nghĩa đường đó chắc chắn khả thi; có bước validate không bảo đảm an toàn nếu validation sai ngữ cảnh hoặc bị bỏ qua trên nhánh khác.

```mermaid
flowchart LR
    SRC["req.query.userId (source)"] --> A["raw"]
    A --> B["copied"]
    B --> C["Nối thành chuỗi SQL"]
    C --> SINK["db.query(sql) (sink)"]
    B --> P["SQL parameter binding"]
    P --> SAFE["Truy vấn tham số hóa"]
```

Hai nhánh cuối minh họa hai cách sử dụng cùng một input: **ghép vào cú pháp truy vấn** có rủi ro, còn **truyền làm giá trị tham số** giúp tách dữ liệu khỏi câu SQL theo API của driver phù hợp.

## 5. Ví dụ xuyên suốt: cùng một API, ba mức kết luận khác nhau

Giả sử API Node.js nhận ID người dùng từ request và truy vấn PostgreSQL. Các ví dụ sau chỉ dùng để phân tích mã tại môi trường thử.

### 5.1. Trường hợp A — Ghép trực tiếp vào truy vấn

```js
async function findUser(req, db) {
  const userId = req.query.id;
  const sql = `SELECT id, email FROM users WHERE id = ${userId}`;
  return db.query(sql);
}
```

Một regex tìm `SELECT` hoặc `db.query` sẽ thấy dấu hiệu nhưng có độ chọn lọc thấp. Một mẫu AST tìm **template string được truyền trực tiếp** vào `db.query(...)` có thể bỏ sót vì code đã gán SQL vào biến `sql`. Phân tích data flow/taint có thể theo `req.query.id → userId → sql → db.query` và nêu giả thuyết **SQL Injection** vì input quyết định một phần cú pháp SQL. Muốn xác nhận ảnh hưởng thật, cần biết loại dữ liệu, driver và đường gọi có được kích hoạt trong ứng dụng hay không.

### 5.2. Trường hợp B — Có lớp service và repository

```js
async function handleUser(req, res) {
  const rows = await userService.findById(req.query.id);
  return res.json(rows);
}

const userService = {
  findById(id) {
    return userRepository.runLookup(id);
  },
};

const userRepository = {
  runLookup(id) {
    return db.query(`SELECT id FROM users WHERE id = ${id}`);
  },
};
```

Ở đây, một mẫu tìm `req.query` ngay trong lệnh SQL không khớp; phân tích liên thủ tục phải nối các lời gọi `handleUser → userService.findById → userRepository.runLookup → db.query`, sau đó truyền thông tin taint qua đối số và giá trị trả về. **Call graph** cho biết khả năng gọi hàm nào, còn **data flow** cho biết giá trị nào đi qua từng cạnh. Chỉ có call graph không đủ kết luận input của request đến SQL.

### 5.3. Trường hợp C — Tham số hóa đúng cách

```js
async function findUserSafe(req, db) {
  const raw = req.query.id;
  if (typeof raw !== 'string' || !/^[1-9]\d*$/.test(raw)) {
    throw new Error('Invalid user ID');
  }

  return db.query(
    'SELECT id, email FROM users WHERE id = $1',
    [raw]
  );
}
```

Với driver PostgreSQL hỗ trợ placeholder `$1`, dữ liệu được truyền dưới dạng **giá trị tham số**, không được ghép vào cú pháp SQL. Một mẫu chỉ tìm `db.query` hoặc tên biến `raw` vẫn có thể cảnh báo, nhưng một phân tích phù hợp ngữ nghĩa API có thể phân biệt **giá trị được bind** với **chuỗi câu lệnh dựng động**. Đoạn code còn cần chuyển lỗi validation thành phản hồi hợp đồng API hợp lệ và **kiểm tra quyền truy cập** nếu dữ liệu riêng tư; tham số hóa không giải quyết các yêu cầu đó.

| Trường hợp | Kết quả tìm chuỗi/mẫu đơn giản | Điều phân tích ngữ nghĩa bổ sung | Kết luận hợp lý |
|---|---|---|---|
| A: input vào SQL qua biến | Thấy `db.query`, có thể bỏ sót chuỗi ghép gián tiếp | Truy nguồn HTTP và lan truyền qua biến | Có rủi ro cần xác minh và sửa |
| B: input qua hai lớp hàm | Dễ bỏ sót nếu mẫu chỉ xét một hàm | Call graph + data flow liên thủ tục | Có rủi ro nếu mô hình gọi/SQL phù hợp |
| C: input bind qua `$1` | Vẫn thấy `db.query` nên có thể báo nhiễu | Hiểu vị trí tham số của API database | Tham số hóa giúp loại bỏ kiểu ghép SQL này |

**Không suy ra** một công cụ cụ thể luôn tìm ra A/B hoặc loại bỏ hoàn toàn C. Phát hiện thực tế thay đổi theo rule/query pack, phiên bản, cấu hình và hỗ trợ thư viện. Ví dụ cũng không có nghĩa chỉ cần đầu vào là chữ số thì một truy vấn ghép chuỗi trở nên an toàn trong mọi môi trường: **tham số hóa** vẫn là biện pháp chính khi truyền giá trị vào SQL.

## 6. Điều kiện, kiểu và ngữ cảnh làm thay đổi kết quả

### 6.1. Đường đi có trong CFG nhưng không khả thi

```js
function check(value) {
  if (value > 100) {
    if (value < 0) {
      sensitiveOperation(value);
    }
  }
}
```

Khi `value` được bảo đảm là số thông thường, không có giá trị nào đồng thời lớn hơn `100` và nhỏ hơn `0`. Một phân tích chỉ dùng reachability trong CFG có thể xem điểm gọi `sensitiveOperation` là có thể đến; phân tích **path-sensitive** có suy luận điều kiện có thể loại bỏ đường đi mâu thuẫn. Với JavaScript không khai báo kiểu, còn phải xét ép kiểu và loại dữ liệu runtime để xác nhận giả định đầu vào là số.

### 6.2. Cùng tên hàm nhưng binding khác nhau

```js
function exec(command) {
  return `Preview only: ${command}`;
}

exec(req.query.command);
```

Một mẫu AST bắt tên `exec(...)` có thể báo cảnh báo như ví dụ shell command, nhưng tại đây `exec` là hàm nội bộ chỉ trả chuỗi, không thực thi lệnh hệ điều hành. **Name resolution** giúp giảm nhầm lẫn này khi công cụ xác định được định nghĩa thực. Ngược lại, nếu `exec` thực sự được import từ `node:child_process`, rủi ro cần đánh giá khác. Hàm nội bộ có thể thay đổi về sau, nên người triage vẫn cần xem binding trên commit đang quét.

### 6.3. Cùng một hàm được gọi trong ngữ cảnh khác nhau

```js
function render(value) {
  return `<span>${value}</span>`;
}

render('public status');
render(req.query.message);
```

Hai lời gọi tới cùng hàm `render` có nguồn dữ liệu khác nhau. Phân tích **context-sensitive** có thể phân biệt ngữ cảnh lời gọi và nguồn đầu vào khi tìm đường đến sink, giảm việc gắn cùng một kết luận cho mọi lần gọi. Tuy nhiên để đánh giá XSS thực tế, còn cần biết chuỗi HTML được đưa vào DOM ra sao, có cơ chế escaping nào theo ngữ cảnh hay không và trình duyệt có thực thi nội dung đó không.

### 6.4. Không có sanitizer chung cho mọi sink

Một giá trị an toàn khi bind làm tham số SQL không tự động an toàn khi nhúng vào HTML, URL, shell command hoặc đường dẫn tệp. Ví dụ `encodeURIComponent(value)` phục vụ mã hóa thành phần URL, không phải cơ chế thoát lệnh shell. Cũng vậy, `escapeHtml(value)` không thay thế kiểm soát truy vấn SQL. Rule tĩnh khai báo sai sanitizer có thể tạo **false negative nguy hiểm**; cần mô hình theo từng sink và framework.

## 7. Giới hạn, chi phí và đánh đổi khi phân tích sâu hơn

| Khía cạnh | So khớp mẫu cấu trúc | Phân tích ngữ nghĩa có data/control flow |
|---|---|---|
| Câu hỏi trực tiếp | Cấu trúc code cần lưu ý xuất hiện ở đâu? | Giá trị/hành vi có thể đi qua những nhánh và hàm nào? |
| Dễ triển khai rule | Thường nhanh nếu mẫu đơn giản | Cần mô hình source/sink, framework và truy vấn hoặc cấu hình phù hợp |
| Tốc độ và tài nguyên | Thường nhẹ hơn cho các pattern cục bộ | Có thể tốn thời gian/bộ nhớ hơn với liên thủ tục và đường đi lớn |
| Ngữ cảnh | Chủ yếu quanh cấu trúc được khớp | Có thể nối nhiều lệnh/hàm và ràng buộc khi được hỗ trợ |
| False positive | Dễ xảy ra khi cùng cú pháp nhưng ý nghĩa khác | Giảm được một số nhiễu, vẫn có đường đi giả và model sai |
| False negative | Bỏ sót cách viết/alias/biến trung gian ngoài mẫu | Bỏ sót khi thiếu source/sink, thư viện, cạnh gọi hoặc giới hạn phân tích |
| Giải thích kết quả | Dễ chỉ ra đoạn code và mẫu khớp | Cần trình bày path, assumptions và bước biến đổi để người đọc xác minh |
| Trường hợp phù hợp | Guardrail nhanh, anti-pattern, deprecated API | Injection qua nhiều lớp, rò rỉ dữ liệu, logic phụ thuộc nhiều bước |

**Độ phức tạp không bảo đảm chính xác tuyệt đối.** Một truy vấn ngữ nghĩa xây sai model có thể bỏ sót lỗ hổng; một mẫu cấu trúc được thiết kế cho anti-pattern cụ thể lại rất hiệu quả. Ngược lại, một rule kiểm tra bảo mật mang tính liên thủ tục nhưng không mô hình được framework có thể vừa báo sai vừa bỏ sót. Mức độ tin cậy phải được đánh giá qua **test case, false-positive rate, độ bao phủ và kinh nghiệm triage** trên chính codebase.

### 7.1. Phân tích “sound” và “complete” trong thực hành

Trong lý thuyết, một phân tích **sound** đối với một lớp thuộc tính có thể yêu cầu không bỏ sót trường hợp mà mô hình đã định nghĩa, thường đánh đổi bằng kết quả dư thừa. **Complete/precise** theo nghĩa không báo kết quả sai lại là mục tiêu khác. Với ngôn ngữ và framework thực tế, công cụ phải giới hạn thời gian, phạm vi, mô hình runtime và chi phí, nên **không thể đánh đồng nhãn “semantic analysis” với cam kết không false positive/false negative**.

Đối với bảo mật ứng dụng, điều quan trọng hơn là biết **giả định của phép phân tích**: phiên bản ngôn ngữ, dependency có được phân tích không, callback có được nhận diện không, cấu hình build nào được dùng và loại source/sink nào được hỗ trợ.

## 8. Semgrep và CodeQL trong bức tranh này

### 8.1. Semgrep: từ mẫu AST đến chế độ taint

Semgrep thường được biết đến với **mẫu cú pháp có metavariable** dễ đọc. Tùy sản phẩm, chế độ, phiên bản và cấu hình, nó còn có khả năng phân tích luồng dữ liệu, gồm **taint mode**. Vì vậy không nên nói “Semgrep chỉ có regex” hoặc “mọi rule Semgrep đều hiểu ngữ nghĩa”.

Một rule taint minh họa có thể khai báo nguồn từ query parameter và sink là một lời gọi hàm nhạy cảm:

```yaml
rules:
  - id: review-user-input-to-exec
    languages: [javascript]
    mode: taint
    severity: ERROR
    message: Dữ liệu từ request có thể đi tới exec; cần xác minh.
    pattern-sources:
      - pattern: req.query.$FIELD
    pattern-sinks:
      - pattern: exec($COMMAND, ...)
```

Rule này là **minh họa mô hình source–sink**, có giới hạn rõ: chưa xử lý mọi cách lấy request parameter, alias, các hàm thực thi khác, các mô hình callback, hoặc kiểm tra danh tính của hàm `exec`. Nó không phải cấu hình production hoàn chỉnh và không tự chứng minh rủi ro có thể khai thác. Đặc biệt, cách chọn sanitizer phải dựa trên **ngữ nghĩa đúng với sink** chứ không phải đưa đại một hàm tên `sanitize` vào danh sách rồi tin rằng dữ liệu luôn an toàn.

Lệnh chạy minh họa trên repository khi đã lưu rule trong `rules/taint-exec.yml`:

```bash
semgrep scan --config rules/taint-exec.yml --json --output semgrep-report.json .
```

Nên pin phiên bản Semgrep và rule set trong CI, chạy thử rule trên **mẫu code có cảnh báo mong muốn và mẫu không được cảnh báo**, rồi đối chiếu với cách công cụ thực sự diễn giải pattern/taint. Tính năng và cách hoạt động có thể khác theo phiên bản, ngôn ngữ và cấu hình.

### 8.2. CodeQL: mô hình và truy vấn ngữ nghĩa

**CodeQL** cho phép xây dựng truy vấn trên cơ sở dữ liệu biểu diễn mã nguồn. Với ngôn ngữ và thư viện truy vấn phù hợp, có thể tìm các cấu trúc, các quan hệ lời gọi hoặc dòng dữ liệu từ source tới sink, và xuất đường đi giúp người đọc triage. Kết quả cũng phụ thuộc vào cách **query pack** định nghĩa nguồn, sink, propagation, barrier và framework model.

Một truy vấn **khái niệm** (không phải mã QL chạy trực tiếp) về SQL Injection có thể mô tả:

```text
SOURCE:  input lấy từ HTTP request
FLOW:    phép gán, nối chuỗi, truyền tham số, return và lời gọi trung gian
SINK:    đối số dựng câu SQL động đưa vào API truy vấn
GUARD:   nhận diện các thao tác tham số hóa hoặc kiểm soát phù hợp
REPORT:  các đường source → sink chưa được chứng minh an toàn
```

Trong GitHub code scanning, các alert CodeQL có thể có đường đi dữ liệu, thông tin file, vị trí và phiên bản phân tích. Khi dùng GitHub Actions hoặc CodeQL CLI, phải chọn các phiên bản và cách xây cơ sở dữ liệu phù hợp với repository hiện tại; không suy ra CodeQL tự hiểu mọi framework, plugin hoặc custom query layer nếu chưa có model.

### 8.3. Không chọn công cụ chỉ theo nhãn “pattern” hay “semantic”

Việc chọn công cụ nên dựa vào **ngôn ngữ dự án, loại lỗi, chất lượng rule/query, cách tích hợp và năng lực triage**. Có thể dùng Semgrep để kiểm soát anti-pattern nhanh trên PR, CodeQL cho các truy vấn chuyên sâu về data flow, và rule riêng khi cần giám sát API nội bộ. Tùy loại lỗi, một rule Semgrep taint có thể cũng cung cấp phân tích cần thiết; không nên giả định mọi yêu cầu liên thủ tục đều bắt buộc phải chuyển sang công cụ khác.

## 9. Triage cảnh báo: từ kết quả công cụ đến kết luận có bằng chứng

Khi SAST tạo phát hiện, người phụ trách nên thực hiện các bước theo thứ tự:

1. **Ghi ngữ cảnh:** commit SHA, file/dòng, rule ID, phiên bản công cụ, framework, môi trường áp dụng và mức độ ưu tiên ban đầu.
2. **Đọc giả thuyết:** mẫu nào khớp, hoặc source/sink nào tạo nên luồng nghi ngờ? Có đường đi dữ liệu được cung cấp không?
3. **Kiểm tra binding và kiểu:** lời gọi là hàm nào, import từ đâu, có wrapper/alias hay overload không?
4. **Kiểm tra đường đi:** xét nhánh CFG, điều kiện, lời gọi trung gian, validation và các đường thoát sớm. Đường bị báo có khả thi theo dữ liệu/hợp đồng không?
5. **Xác minh tác động:** review code, unit/integration test và khi cần, kiểm thử DAST có kiểm soát trên staging với dữ liệu giả.
6. **Quyết định:** lỗi đã xác minh, cảnh báo sai, chưa đủ bằng chứng hoặc rủi ro chấp nhận có giới hạn. Gắn owner, nguyên nhân và thời hạn xử lý.
7. **Đóng vòng:** sửa nguyên nhân gốc, bổ sung regression test, quét lại đúng bản build, lưu bằng chứng sau sửa.

### 9.1. Hai ví dụ false positive

**Ví dụ 1: trùng tên hàm.** Rule bắt `exec(...)` nhưng binding thực tế là hàm preview nội bộ không gọi shell. Nếu đã xác minh định nghĩa và toàn bộ đường gọi liên quan, cảnh báo của rule tên hàm có thể không áp dụng.

**Ví dụ 2: đường đi thiếu điều kiện khả thi.** Công cụ cho thấy nhánh `value > 100` rồi `value < 0` dẫn tới sink, nhưng giá trị đã được đảm bảo là số và không có đường nào thoát khỏi ràng buộc đó. Phải ghi rõ giả định kiểu và nhánh kiểm tra trước khi đóng cảnh báo sai.

### 9.2. Hai ví dụ false negative

**Ví dụ 1: alias.** Rule chỉ nhận diện `exec(value)`, trong khi mã thực tế gọi `const run = exec; run(value)` và rule không có phân tích binding. Phát hiện bị bỏ sót do mẫu quá hẹp.

**Ví dụ 2: framework model thiếu.** Dữ liệu từ HTTP request truyền qua adapter hoặc callback mà công cụ không mô hình hóa; đường taint bị đứt dù ở runtime input vẫn đến sink. Cần bổ sung query/rule/mô hình thư viện và test đặc thù.

Một suppression nên **hẹp** theo rule và vị trí, có lý do, người chịu trách nhiệm và ngày rà soát lại. Không tắt toàn bộ bộ quy tắc chỉ để tránh nhiễu. Khi kết quả “không phát hiện vấn đề”, hãy ghi **phạm vi đã phân tích** thay vì coi đó là chứng minh toàn bộ ứng dụng an toàn.

## 10. DAST kiểm chứng điều gì mà SAST không biết chắc?

SAST quan sát mã và mô hình, còn **DAST (Dynamic Application Security Testing)** tác động tới ứng dụng đang chạy và đọc phản hồi. Với các lỗi nhạy đường đi, DAST giúp kiểm tra điều kiện runtime có thực sự dẫn đến hành vi sai hay không. Tuy nhiên một bài quét tự động thông thường không bảo đảm đã khám phá toàn bộ endpoint, phiên đăng nhập hoặc luồng nghiệp vụ.

Ví dụ lỗi phân quyền từ phần 4: để kiểm chứng, tạo **khách A**, **khách B** và **đơn B** hoàn toàn tổng hợp trên staging. Gửi yêu cầu với token A đến ID đơn B rồi xác minh API từ chối và không tiết lộ dữ liệu B. Nếu ứng dụng chỉ được cấu hình để ZAP quét các URL chưa đăng nhập, **không có alert** không nói được gì về ca phân quyền này.

```gherkin
Feature: Phân quyền đọc đơn hàng

  Scenario: Chủ tài nguyên được đọc đơn của mình
    Given tài khoản A đăng nhập và sở hữu orderA
    When A gửi GET /api/orders/orderA
    Then API trả 200 với thông tin được phép của orderA

  Scenario: Người dùng khác bị từ chối
    Given B sở hữu orderB và A không có quyền đọc orderB
    When A gửi GET /api/orders/orderB
    Then API từ chối theo hợp đồng phân quyền
    And phản hồi không chứa dữ liệu riêng tư của orderB
    And trạng thái orderB không đổi
```

**OWASP ZAP** phù hợp để kiểm tra nhiều hành vi HTTP và cấu hình trên staging. Có thể dùng ZAP Baseline như bước quan sát thụ động ban đầu, nhưng các luồng cần phiên/tài khoản và kiểm thử phân quyền phải được cấu hình hoặc viết test riêng. Quét chủ động chỉ thực hiện trên mục tiêu được phép, có giới hạn tải và dữ liệu tổng hợp. Phát hiện SAST cho biết **nơi nên điều tra trong mã**; test runtime cho biết **hành vi quan sát được trên bản triển khai**. Hai loại bằng chứng bổ sung cho nhau.

## 11. Đưa hai cơ chế phân tích vào quy trình CI/CD

Pipeline có thể kết hợp tốc độ của rule cục bộ với phân tích sâu và phép kiểm động:

```mermaid
flowchart TD
    A["Pull request / commit"] --> B["So khớp mẫu AST và rule bảo mật nhanh"]
    B --> C{"Phát hiện mới cần rà soát?"}
    C -- Có --> D["Triage, sửa và bổ sung test"]
    D --> A
    C -- Không --> E["Build, unit và integration test"]
    E --> F["Phân tích ngữ nghĩa/data flow theo chính sách"]
    F --> G["Triển khai staging với dữ liệu tổng hợp"]
    G --> H["DAST ZAP và test API theo rủi ro"]
    H --> I{"Đủ bằng chứng cho gate phát hành?"}
    I -- Chưa --> D
    I -- Có --> J["Đánh giá và phê duyệt phát hành"]
```

Sơ đồ là **một cách bố trí minh họa**; trong hệ thống thật, có thể chạy CodeQL song song với build hoặc trên lịch riêng tùy ngân sách tính toán và cách hỗ trợ ngôn ngữ. Không phải mọi cảnh báo mới đều làm build thất bại ngay; chính sách chặn cần gắn với **mức độ ảnh hưởng, độ tin cậy, bằng chứng đã xác minh và yêu cầu phát hành**.

| Bước | Công việc | Tiêu chí/bằng chứng |
|---|---|---|
| **PR nhanh** | Semgrep pattern/AST, kiểm tra secret và test quy tắc mới | Rule, vị trí, commit; cảnh báo mới có owner |
| **Phân tích sâu** | Semgrep taint hoặc CodeQL data/control flow theo loại rủi ro | Đường truyền, source/sink, phiên bản query/rule và mô hình thư viện |
| **Unit test** | Kiểm tra nhánh guard, xử lý lỗi và giá trị biên | Test case xác định, phân biệt hành vi hợp lệ/bị từ chối |
| **Staging** | API integration test và DAST trên các endpoint được phép | Báo cáo gắn URL, account thử và build; HTTP response đã làm sạch |
| **Release gate** | Tổng hợp phát hiện đã xác minh, ngoại lệ và khoảng trống | `PASS`, `FAIL`, `BLOCKED`, `NEEDS_REVIEW` với lý do và người quyết định |

Để tránh pipeline “xanh giả”, cần lưu **commit SHA, phiên bản công cụ, cấu hình rule/query, phạm vi mã, số test bị bỏ qua, môi trường và bằng chứng kiểm tra lại**. Nếu công cụ lỗi hoặc không quét được file, job phải báo **BLOCKED** hoặc lỗi tương ứng, không biến thành kết quả 0 findings. Báo cáo chứa trace HTTP, token hay cookie phải được làm sạch và giới hạn quyền xem.

### 11.1. Chọn đúng độ sâu theo rủi ro

- Với mẫu code bị cấm rõ ràng, rule AST nhanh trên từng PR có thể là đủ để **phát hiện cần sửa**.
- Với input đi qua nhiều lớp, phân tích taint liên thủ tục có giá trị hơn chỉ khớp một câu lệnh.
- Với quyền truy cập phụ thuộc vai trò, tenant hoặc trạng thái nghiệp vụ, phải bổ sung **test có account và dữ liệu phù hợp**, vì chỉ nhìn syntax/data flow không hiểu toàn bộ chính sách.
- Với cấu hình reverse proxy, CORS, cookie hoặc HTTP security header, DAST/kiểm tra cấu hình thực tế giúp thấy hành vi của bản đã triển khai.

Không có công thức “phân tích ngữ nghĩa luôn tốt hơn”; lựa chọn phải dựa trên câu hỏi cần chứng minh, thời gian phản hồi, độ bao phủ và khả năng xác minh của nhóm.

## 12. Bài thực hành: dự đoán kết quả trước khi chạy công cụ

Xem ba đoạn JavaScript sau:

```js
// Đoạn 1: cấu trúc trực tiếp.
db.query(`SELECT id FROM users WHERE id = ${req.query.id}`);

// Đoạn 2: dữ liệu truyền qua hàm.
function buildQuery(id) {
  return `SELECT id FROM users WHERE id = ${id}`;
}
db.query(buildQuery(req.query.id));

// Đoạn 3: có tham số hóa.
db.query('SELECT id FROM users WHERE id = $1', [req.query.id]);
```

**Câu hỏi thực hành:**

1. Một mẫu chỉ tìm từ khóa `db.query` sẽ khớp bao nhiêu đoạn? Nó có thể kết luận SQL Injection không?
2. Một mẫu AST tìm **template literal truyền trực tiếp** tới `db.query(...)` có thể bỏ sót đoạn nào?
3. Để phân tích đoạn 2, cần biết call graph và data flow nào? Nếu `buildQuery` được đổi thành hàm trả về truy vấn đã tham số hóa thì kết luận có thay đổi không?
4. Vì sao đoạn 3 có `req.query.id` nhưng không được đánh đồng với việc nối input vào cú pháp SQL? Điều kiện gì khiến cách dùng placeholder `$1` hợp lệ?
5. Viết ít nhất một ca API test với input không hợp lệ và một ca phân quyền để bổ sung bằng chứng SAST; lưu lại commit và phiên bản ứng dụng đã chạy.

**Định hướng đáp án:** mẫu từ khóa khớp cả ba và không đủ chứng minh lỗi. Mẫu AST chỉ tìm template literal làm đối số trực tiếp có thể thấy đoạn 1 nhưng bỏ sót đoạn 2; nó có thể không xem đoạn 3 là SQL động. Phân tích liên thủ tục của đoạn 2 phải theo `req.query.id → buildQuery(id) → chuỗi SQL trả về → db.query`, còn đoạn 3 truyền giá trị tách khỏi cấu trúc SQL nhờ API driver tham số hóa phù hợp. Xác minh động cần xác định đầu vào và kết quả kỳ vọng cụ thể; một response không báo lỗi SQL chưa đủ chứng minh an toàn toàn bộ endpoint.

## 13. Checklist khi đánh giá một quy tắc SAST

- [ ] Quy tắc đang tìm **chuỗi văn bản, cấu trúc AST hay quan hệ ngữ nghĩa**?
- [ ] Nó hiểu tên/kiểu của API thực tế, hay chỉ khớp một identifier trùng tên?
- [ ] Source, sink và propagation có phù hợp với framework và phiên bản thư viện không?
- [ ] Có nhánh bảo vệ, ngoại lệ, callback hoặc lời gọi liên thủ tục nào chưa được mô hình hóa?
- [ ] Đã kiểm tra mẫu dương tính và âm tính khi viết/chỉnh rule chưa?
- [ ] Sanitizer có đúng **ngữ cảnh sink** không, hay chỉ dựa vào tên hàm gợi ý?
- [ ] Có thể tái hiện và đánh giá tác động trên staging bằng dữ liệu/tài khoản thử không?
- [ ] Kết quả triage có ghi đủ lý do, commit, người xử lý và bằng chứng sửa lỗi không?
- [ ] Kết quả `0 findings` có ghi rõ phạm vi quét, phiên bản công cụ và trường hợp bị bỏ qua không?
- [ ] Pipeline có phân biệt lỗi đã xác minh, cảnh báo sai, chưa đủ bằng chứng và job bị chặn không?

## 14. Tổng kết

**So khớp mẫu** trả lời liệu mã có cấu trúc đáng chú ý hay không; **phân tích ngữ nghĩa** tiến xa hơn bằng cách suy luận tên gọi, điều kiện, đường đi và sự lan truyền dữ liệu. AST là bước tiến lớn so với tìm regex trên văn bản, nhưng vẫn không đồng nghĩa hiểu đầy đủ hành vi. Ngữ nghĩa giúp phát hiện các lỗi đi qua nhiều biến/hàm và giảm một số cảnh báo sai, đồng thời có giới hạn từ model, độ phức tạp và thông tin runtime không biết trước.

Trong **DEVSECOPS_SAST_DAST**, lựa chọn hiệu quả là dùng **Semgrep/CodeQL** theo loại lỗi, chất lượng quy tắc và nhu cầu phản hồi, đọc kỹ bằng chứng source–sink hoặc mẫu khớp, rồi bổ sung **DAST/kiểm thử API bằng ZAP và các kịch bản xác thực/phân quyền** khi cần. Mục tiêu của DevSecOps là chuỗi quyết định có thể kiểm chứng — **phát hiện, xác minh, sửa, kiểm thử hồi quy và đưa vào CI/CD** — thay vì chỉ tích lũy cảnh báo hoặc suy rằng một lượt quét sạch đồng nghĩa ứng dụng đã an toàn.
