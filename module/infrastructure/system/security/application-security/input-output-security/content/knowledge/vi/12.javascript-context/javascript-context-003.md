# Không ghép chuỗi thành code hoặc expression

## Mục tiêu

JavaScript có thể xử lý dữ liệu dưới dạng chuỗi, số, object và array. Khi ứng dụng ghép dữ liệu không tin cậy vào một chuỗi rồi chuyển chuỗi đó cho bộ thông dịch JavaScript, dữ liệu có thể trở thành mã hoặc biểu thức được thực thi. Lỗi này thường xuất hiện trong các tính năng tìm kiếm, lọc dữ liệu, công thức tùy chỉnh, template, callback, tác vụ hẹn giờ hoặc mã được tạo động.

Sau bài học này, bạn có thể:

- Nhận diện các API và mẫu lập trình biến chuỗi thành mã JavaScript.
- Giải thích vì sao kiểm tra đầu vào hoặc escape chuỗi không đủ để làm an toàn cho `eval` và `Function`.
- Thay việc tạo code động bằng dữ liệu có cấu trúc, callback và allowlist.
- Thiết kế parser/evaluator giới hạn khi sản phẩm thực sự cần biểu thức do người dùng khai báo.
- Kiểm tra các đường truyền dữ liệu vào JavaScript và giảm nguy cơ code injection.

## 1. Ranh giới giữa dữ liệu và mã thực thi

Một chuỗi như `price > 100` chỉ là dữ liệu nếu ứng dụng lưu trữ, hiển thị hoặc so sánh nó theo một quy tắc văn bản. Chuỗi đó trở thành mã khi ứng dụng đưa nó vào một API biên dịch hoặc thực thi JavaScript.

Ví dụ nguy hiểm:

```javascript
const expression = "price > " + request.query.minimum;
const isMatch = eval(expression);
```

Ứng dụng đang xây dựng mã từ dữ liệu của request. Nếu người gọi kiểm soát được một phần chuỗi, họ có thể thay đổi ý nghĩa biểu thức và thực thi logic ngoài dự kiến. Vấn đề không nằm ở phép nối chuỗi đơn thuần; vấn đề là chuỗi kết quả được đưa vào bộ thông dịch như mã nguồn.

Hãy phân biệt các thao tác:

| Thao tác | Dữ liệu được hiểu như thế nào? | Rủi ro chính |
| --- | --- | --- |
| `element.textContent = value` | Nội dung văn bản | Trình duyệt không phân tích giá trị thành HTML |
| `JSON.parse(value)` | Dữ liệu theo cú pháp JSON | JSON không phải JavaScript; vẫn cần kiểm tra schema và giới hạn tài nguyên |
| `eval(value)` | Mã nguồn JavaScript | Thực thi biểu thức hoặc câu lệnh do chuỗi điều khiển |
| `new Function(value)` | Thân hàm JavaScript được biên dịch | Tạo và thực thi mã động |
| `setTimeout(value, delay)` với `value` là chuỗi | Mã JavaScript được thực thi sau thời gian chờ | Biến chuỗi dữ liệu thành mã |
| `setTimeout(callback, delay)` | Tham chiếu hàm đã được định nghĩa | Thực thi callback đã chọn trong code tin cậy |

Nguyên tắc cần giữ xuyên suốt là: **đầu vào không tin cậy phải tiếp tục là dữ liệu**. Không nối nó vào mã nguồn, không biên dịch nó và không đưa nó cho một API có nhiệm vụ diễn giải chuỗi như code.

## 2. Các API và mẫu dễ biến chuỗi thành code

### 2.1. `eval()`

`eval()` phân tích và thực thi chuỗi như mã JavaScript trong môi trường hiện tại. Tùy cách gọi, mã có thể truy cập biến hoặc quyền của ngữ cảnh gọi. Nếu dữ liệu người dùng đi vào chuỗi được truyền cho `eval`, lỗi có thể dẫn tới thực thi mã với quyền của ứng dụng.

```javascript
// Không an toàn
const userExpression = request.body.expression;
const result = eval(userExpression);
```

Không dùng `eval` để tính toán biểu thức, chọn thuộc tính, xử lý cấu hình hoặc gọi hàm theo tên. Hãy phân tích dữ liệu theo một định dạng được xác định và thực hiện thao tác bằng code đã có sẵn.

### 2.2. `Function()` và constructor hàm

`Function()` biên dịch các chuỗi tham số và thân hàm thành một hàm JavaScript mới. Dữ liệu được ghép vào thân hàm có thể thay đổi code được thực thi:

```javascript
// Không an toàn
const source = "return " + request.body.formula;
const calculate = new Function("price", source);
const total = calculate(25);
```

Không coi `Function()` là lựa chọn an toàn hơn `eval`. Nó vẫn biên dịch chuỗi thành code. Các wrapper hoặc thư viện tạo hàm động có thể che giấu cùng rủi ro nếu chúng nhận chuỗi do người dùng kiểm soát.

### 2.3. Timer nhận chuỗi

Một số môi trường JavaScript cho phép truyền chuỗi vào `setTimeout` hoặc `setInterval`; chuỗi đó được xử lý như mã. Dùng callback thay thế:

```javascript
// Không an toàn
setTimeout("refreshDashboard(" + userDelay + ")", 1000);

// An toàn hơn: callback đã được định nghĩa trong code
const delay = parseAllowedDelay(userDelay);
setTimeout(() => refreshDashboard(delay), 1000);
```

`parseAllowedDelay` cần xác nhận giá trị là số hữu hạn và nằm trong khoảng nghiệp vụ. Callback chỉ gọi hàm có sẵn; dữ liệu được truyền dưới dạng đối số.

### 2.4. Template hoặc cấu hình được biên dịch động

Một template có thể là dữ liệu văn bản cho đến khi ứng dụng đưa nó vào template compiler. Nếu người dùng được phép chỉnh sửa template và template có biểu thức hoặc lệnh, việc biên dịch có thể cho phép họ truy cập biến, gọi hàm hoặc thực thi logic ngoài phạm vi dự kiến.

Không cho phép người dùng cung cấp template JavaScript tùy ý trong cùng quyền với ứng dụng. Nếu cần template tùy chỉnh, dùng ngôn ngữ template giới hạn có cú pháp khai báo, danh sách biến và helper cho phép; không cung cấp khả năng thực thi code tùy ý. Các helper cũng phải kiểm tra quyền và giới hạn tài nguyên.

### 2.5. Các điểm thực thi gián tiếp

Rà soát cả wrapper và tiện ích nội bộ. Một hàm có tên như `calculate`, `compile`, `runRule`, `renderExpression` hoặc `executeFormula` có thể gọi `eval`, `Function` hoặc một engine biểu thức phía sau. Không chỉ tìm tên API nguy hiểm; hãy theo luồng dữ liệu tới điểm thực thi cuối cùng.

Ngoài ra, `document.write`, `innerHTML` và các API DOM phân tích HTML có rủi ro injection ở HTML context. Chúng không phải `eval`, nhưng vẫn có thể khiến trình duyệt diễn giải dữ liệu như markup hoặc kích hoạt nội dung chủ động. Nếu chỉ hiển thị văn bản, dùng `textContent` hoặc API tạo node an toàn.

## 3. Vì sao escape hoặc validation không làm `eval` an toàn

Output encoding bảo vệ dữ liệu trong một ngữ cảnh cụ thể. HTML encoding dành cho HTML; JavaScript string encoding chỉ áp dụng cho một vị trí chuỗi JavaScript cụ thể. Không có một phép escape chung biến mọi chuỗi tùy ý thành một biểu thức JavaScript an toàn.

Một chuỗi có thể được kiểm tra độ dài, chỉ chứa ký tự ASCII hoặc không có dấu chấm phẩy nhưng vẫn mang ý nghĩa cú pháp trong một biểu thức. Ngược lại, một biểu thức hợp lệ có thể gọi hàm hoặc truy cập thuộc tính mà ứng dụng không muốn cho phép. Lọc một số ký tự nguy hiểm bằng regex không xác định được ngữ nghĩa của JavaScript.

| Biện pháp | Hữu ích cho | Không giải quyết được |
| --- | --- | --- |
| Validation kiểu/độ dài | Xác nhận dữ liệu theo hợp đồng | Không biến chuỗi thành code an toàn |
| Allowlist ký tự | Định dạng đơn giản như mã số hoặc slug | Không chứng minh một biểu thức là an toàn |
| HTML/JS escaping | Ngữ cảnh đầu ra cụ thể | Không hạn chế quyền và hành vi của mã đã được thực thi |
| JSON serialization | Truyền dữ liệu có cấu trúc | Không làm an toàn cho việc đưa JSON vào `eval` hoặc `innerHTML` |
| CSP | Giảm một số đường thực thi script trong trình duyệt | Không sửa lỗi server-side `eval` và không thay thế việc giữ dữ liệu ngoài code |

Nếu một tính năng cần nhận công thức hoặc điều kiện do người dùng tạo, hãy định nghĩa một ngôn ngữ biểu thức nhỏ và có giới hạn thay vì nhận JavaScript.

## 4. Thay code động bằng dữ liệu và callback

### 4.1. Dùng allowlist để chọn hành động

Nếu người dùng cần chọn một hành động trong số các hành động đã biết, gửi một mã định danh rồi ánh xạ mã đó tới hàm cố định:

```javascript
const actions = new Map([
  ["refresh", () => refreshDashboard()],
  ["export", () => exportCurrentReport()],
  ["close", () => closeCurrentPanel()]
]);

const action = actions.get(request.body.action);
if (!action) {
  throw new Error("Unsupported action");
}

action();
```

Ứng dụng chỉ gọi các hàm đã được định nghĩa trong code. Client chọn một khóa trong allowlist; nó không cung cấp tên hàm tùy ý hoặc thân hàm mới. Nếu mỗi hành động cần tham số, hãy parse và kiểm tra từng tham số theo schema của hành động đó.

Không dùng `window[userInput]()` hoặc `globalThis[userInput]()` như một cách thay thế `eval`. Cách truy cập động này có thể cho phép người dùng chọn những hàm toàn cục hoặc phương thức không dự định công khai. Ánh xạ rõ ràng bằng `Map` hoặc object allowlist sẽ dễ rà soát hơn.

### 4.2. Dùng object/JSON thay cho chuỗi code

Thay vì gửi một biểu thức JavaScript, client có thể gửi dữ liệu có cấu trúc:

```json
{
  "operation": "greaterThan",
  "field": "price",
  "value": 100
}
```

Máy chủ parse JSON, kiểm tra schema và ánh xạ `operation` cùng `field` sang các lựa chọn được phép. JSON parser chỉ tạo dữ liệu; ứng dụng vẫn phải kiểm tra kiểu, độ dài, số phần tử, quyền truy cập và miền giá trị trước khi thực hiện.

Ví dụ xử lý:

```javascript
const operators = new Map([
  ["greaterThan", (left, right) => left > right],
  ["equals", (left, right) => left === right]
]);

const fields = new Set(["price", "quantity"]);
const operator = operators.get(rule.operation);

if (!operator || !fields.has(rule.field)) {
  throw new Error("Unsupported rule");
}

const actualValue = record[rule.field];
const result = operator(actualValue, rule.value);
```

Trong code thực tế, cần xác nhận `rule` là object hợp lệ, kiểm tra `rule` không có cấu trúc thừa nguy hiểm, kiểm tra kiểu của `rule.value`, và chỉ đọc các thuộc tính dữ liệu được cho phép. Với object không tin cậy, tránh dựa vào kế thừa prototype để tìm trường; dùng schema, `Object.hasOwn()` hoặc cấu trúc dữ liệu có allowlist phù hợp.

### 4.3. Truyền dữ liệu bằng tham số

Nếu cần gọi hàm với dữ liệu động, hãy giữ hàm là code cố định và truyền dữ liệu qua tham số:

```javascript
function formatGreeting(displayName) {
  return `Xin chào, ${displayName}`;
}

const greeting = formatGreeting(user.displayName);
```

Template literal ở đây chỉ tạo chuỗi đầu ra. Nó không thực thi nội dung của `displayName` như JavaScript. Tuy nhiên, nếu chuỗi kết quả được đưa vào HTML, URL hoặc một sink khác, vẫn phải áp dụng biện pháp theo ngữ cảnh đích.

## 5. Nếu cần biểu thức do người dùng định nghĩa

Một số sản phẩm cần bộ lọc, công thức, quy tắc tính điểm hoặc điều kiện tự động hóa. Yêu cầu này không đồng nghĩa với việc phải cho người dùng gửi JavaScript.

### 5.1. Thiết kế DSL nhỏ

Một domain-specific language (DSL) nên chỉ hỗ trợ các phép toán mà sản phẩm cần. Ví dụ, bộ lọc báo cáo có thể hỗ trợ:

- So sánh: `equals`, `greaterThan`, `lessThan`, `contains`.
- Kết hợp điều kiện: `and`, `or`, `not`.
- Trường dữ liệu: `price`, `quantity`, `status` trong allowlist.
- Giá trị: số, chuỗi ngắn, boolean hoặc ngày theo định dạng đã công bố.

Không hỗ trợ truy cập global object, gọi hàm tùy ý, vòng lặp không giới hạn, tạo hàm, truy cập prototype hoặc thực thi câu lệnh hệ thống. Parser chuyển đầu vào thành abstract syntax tree (AST) chỉ chứa các node được định nghĩa.

Ví dụ AST dạng JSON:

```json
{
  "op": "and",
  "args": [
    { "op": "greaterThan", "field": "price", "value": 100 },
    { "op": "equals", "field": "status", "value": "active" }
  ]
}
```

Evaluator duyệt AST và thực hiện từng node bằng các hàm cố định. Nó không chuyển AST thành chuỗi JavaScript, không gọi `eval` và không tạo `Function`.

### 5.2. Giới hạn parser và evaluator

Một DSL vẫn có thể bị lạm dụng để tiêu thụ tài nguyên. Hãy giới hạn:

- Kích thước request và độ dài biểu thức.
- Độ sâu AST và tổng số node.
- Số toán tử, số tham số và kích thước từng literal.
- Kiểu dữ liệu, độ lớn số và số chữ số thập phân.
- Số bước evaluator được phép thực hiện.
- Thời gian xử lý và số lần truy cập dữ liệu.

Parser phải từ chối cú pháp không biết hoặc node ngoài schema. Evaluator phải dừng khi vượt ngân sách và không được truy cập tài nguyên ngoài phạm vi được cấp. Nếu biểu thức có thể kích hoạt truy vấn hoặc lời gọi dịch vụ, hãy giới hạn số lần gọi và kiểm tra quyền trên dữ liệu được tham chiếu.

### 5.3. Không tự viết parser bằng regex

Biểu thức có dấu ngoặc, chuỗi escape, toán tử ưu tiên và cú pháp lồng nhau không thể được phân tích chính xác bằng một vài regex. Dùng parser cho grammar được định nghĩa hoặc một thư viện expression language có cấu hình giới hạn. Rà soát các tính năng được bật, đặc biệt là hàm tùy chỉnh, truy cập thuộc tính, reflection và khả năng gọi API.

Không mặc định rằng một thư viện expression evaluator an toàn chỉ vì nó không dùng tên `eval`. Cần đọc tài liệu về sandbox, quyền truy cập, giới hạn tài nguyên và các escape hatch của thư viện. Nếu thư viện cho phép gọi bất kỳ hàm nào hoặc truy cập object toàn cục, hãy giới hạn lại hoặc chọn công cụ phù hợp hơn.

## 6. Dữ liệu JSON không phải JavaScript

JSON và JavaScript có một số hình thức giống nhau nhưng là hai ngôn ngữ khác nhau. `JSON.parse()` chỉ chấp nhận cú pháp JSON và tạo dữ liệu; nó không thực thi biểu thức JavaScript. Đây là cách truyền dữ liệu có cấu trúc phù hợp hơn so với gửi code.

```javascript
const parsed = JSON.parse(requestBody);
validateRuleSchema(parsed);
evaluateAllowedRule(parsed);
```

Không làm bước tiếp theo như:

```javascript
// Không an toàn: JSON text lại bị thực thi như JavaScript
const result = eval("(" + requestBody + ")");
```

Sau `JSON.parse`, vẫn cần kiểm tra schema, giới hạn depth/cardinality, loại bỏ trường không được hỗ trợ theo chính sách và xác thực quyền. Một JSON hợp lệ có thể chứa giá trị sai nghiệp vụ, object quá sâu hoặc trường mà ứng dụng không dự kiến.

Khi gửi dữ liệu JSON từ server tới trình duyệt, dùng response JSON chuẩn và `fetch().json()`. Tránh nhúng chuỗi JSON trực tiếp vào mã JavaScript bằng phép nối chuỗi. Nếu framework cần nhúng trạng thái ban đầu vào HTML, dùng cơ chế serializer chuyên dụng có xử lý đúng cả ngữ cảnh JSON và HTML.

## 7. Template, DOM và các ranh giới thực thi khác

### 7.1. Template hiển thị và template thực thi

Template hiển thị như HTML thường có các placeholder để đưa dữ liệu vào vị trí văn bản hoặc thuộc tính. Hãy dùng template engine auto-escape theo ngữ cảnh và tránh helper biên dịch biểu thức tùy ý. Nếu template do người dùng chỉnh sửa, giới hạn nó vào cú pháp khai báo, danh sách biến và helper được phép.

Không nhầm việc thay thế placeholder bằng dữ liệu với việc biên dịch một chuỗi template do người dùng kiểm soát. Nếu engine hỗ trợ expression, directive, include hoặc helper động, các tính năng đó có thể mở rộng quyền của template.

### 7.2. DOM APIs

Đối với nội dung văn bản, dùng `textContent`. Đối với phần tử mới, dùng `document.createElement()` và gán từng thuộc tính đã được kiểm tra. Tránh `innerHTML`, `outerHTML`, `insertAdjacentHTML` và `document.write` cho dữ liệu không tin cậy, trừ khi nội dung đã được sanitizer chuyên dụng và sink được kiểm soát.

Khi cần gắn sự kiện, dùng `addEventListener()` với callback đã định nghĩa:

```javascript
button.addEventListener("click", () => {
  submitSelectedRecord(record.id);
});
```

Không tạo thuộc tính `onclick` bằng chuỗi hoặc chèn mã vào HTML. Dữ liệu như `record.id` vẫn phải được xác thực và quyền thao tác phải được kiểm tra ở máy chủ.

### 7.3. Module và mã được tải động

Không để người dùng cung cấp đường dẫn module hoặc URL script tùy ý rồi dùng `import()` hoặc cơ chế tải script để thực thi. Nếu cần chọn một plugin hoặc module, ánh xạ mã plugin sang một danh sách module cố định do ứng dụng quản lý. Kiểm tra quyền, nguồn gốc, tính toàn vẹn và phiên bản của mã được tải.

## 8. Sandbox không phải biện pháp thay thế thiết kế an toàn

Đưa `eval` vào iframe, worker hoặc một môi trường VM không tự động biến việc thực thi JavaScript không tin cậy thành an toàn. Một sandbox có thể có escape hatch, quyền truy cập tài nguyên, lỗi cấu hình hoặc lỗ hổng trong engine. Các runtime server-side cũng có thể cung cấp API hệ thống hoặc object nhạy cảm nếu môi trường không được cô lập đúng.

Nếu sản phẩm bắt buộc thực thi code do người dùng cung cấp, đây là một tính năng có rủi ro cao cần kiến trúc riêng: tiến trình hoặc dịch vụ cô lập, danh tính/quyền tối thiểu, không có bí mật hoặc thông tin xác thực trong môi trường chạy, giới hạn CPU/bộ nhớ/thời gian, kiểm soát mạng và filesystem, giám sát và cơ chế dừng. Không coi `vm` hoặc một context JavaScript riêng là ranh giới bảo mật đầy đủ nếu tài liệu runtime không bảo đảm điều đó.

Trong hầu hết tính năng lọc, tính toán hoặc tự động hóa, DSL giới hạn và evaluator chỉ có các phép toán được phép sẽ dễ kiểm soát hơn việc thực thi JavaScript tùy ý.

## 9. Rà soát và kiểm thử code injection

Khi rà soát code, tìm các điểm có thể biên dịch hoặc thực thi chuỗi:

- `eval`, `new Function`, constructor hàm và các wrapper gọi chúng.
- `setTimeout`/`setInterval` nhận chuỗi thay vì callback.
- Template compiler hoặc expression engine nhận nội dung do người dùng sửa.
- `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write` và event handler tạo bằng chuỗi.
- `import()` hoặc tải script với module specifier/URL do người dùng kiểm soát.
- Hàm tiện ích có tên `compile`, `execute`, `run`, `calculate` hoặc `render` có thể gọi engine thực thi bên dưới.

Kiểm thử tối thiểu:

| Trường hợp | Cách kiểm tra | Kết quả mong đợi |
| --- | --- | --- |
| Dữ liệu chứa dấu nháy và dấu ngoặc | Truyền chuỗi có ký tự cú pháp vào trường dữ liệu | Giá trị vẫn được xử lý như dữ liệu, không đổi luồng thực thi |
| Chuỗi giống biểu thức | Gửi `price > 100` vào API | Chỉ được chấp nhận nếu schema/DSL hỗ trợ; không đưa vào `eval` |
| Payload có cú pháp JavaScript | Gửi chuỗi chứa lời gọi hàm hoặc truy cập global | Bị từ chối hoặc giữ nguyên như văn bản |
| Tên hành động không biết | Gửi action ngoài allowlist | Request bị từ chối, không gọi hàm tùy ý |
| AST quá sâu/quá lớn | Gửi nhiều node hoặc lồng nhiều cấp | Dừng theo ngân sách parser/evaluator |
| Trường không được phép | Thử truy cập `constructor`, `prototype` hoặc thuộc tính ngoài allowlist | Không truy cập được thuộc tính/hành vi ngoài phạm vi |
| Timer | Kiểm tra timer được gọi bằng callback | Không có chuỗi code được biên dịch |
| Template | Chèn cú pháp ngoài tập placeholder cho phép | Không biên dịch hoặc thực thi directive ngoài policy |
| Module động | Chọn module không nằm trong danh sách cố định | Không tải hoặc thực thi module đó |

Rà soát cả client và server. Một ứng dụng có thể không dùng `eval` ở trình duyệt nhưng vẫn thực thi biểu thức động ở backend hoặc trong tác vụ nền. Kiểm tra log và xử lý lỗi để chắc chắn payload không bị đưa lại vào một evaluator trong đường ghi nhận sự cố.

## 10. Danh sách rà soát khi triển khai

- Có dữ liệu không tin cậy nào được nối vào chuỗi đưa cho `eval` hoặc `Function` không?
- Timer có dùng callback thay vì chuỗi code không?
- Hành động động có được ánh xạ qua allowlist hàm cố định không?
- Dữ liệu có được truyền bằng object/JSON và được kiểm tra schema không?
- Nếu cần biểu thức, grammar và AST có giới hạn operator, field, depth, node và bước thực thi không?
- Parser có từ chối cú pháp hoặc node không được hỗ trợ không?
- Template engine và expression evaluator có cho phép gọi hàm, truy cập global hoặc reflection không?
- DOM có dùng `textContent`, `createElement` và `addEventListener` thay cho chuỗi HTML/code không?
- Module hoặc script tải động có được chọn từ danh sách tin cậy không?
- Sandbox, CSP và các lớp phòng vệ bổ sung có được xem là defense-in-depth thay vì giải pháp thay thế không?
- Bộ kiểm thử có xác minh payload không thể thay đổi luồng thực thi ở cả client và server không?

Không ghép chuỗi thành code hoặc expression giúp ứng dụng duy trì ranh giới rõ ràng giữa dữ liệu do người dùng kiểm soát và logic đã được lập trình, giảm nguy cơ JavaScript injection và thực thi mã ngoài dự kiến. Hãy ưu tiên dữ liệu có cấu trúc, callback và allowlist; chỉ xây dựng evaluator khi có grammar, quyền và ngân sách thực thi được giới hạn rõ ràng.
