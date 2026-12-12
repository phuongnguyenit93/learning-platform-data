# Tránh eval, Function và string-based timer

JavaScript có thể biến một chuỗi thành mã để thực thi. Những API như eval, Function constructor và timer nhận chuỗi cho phép chương trình diễn giải dữ liệu tại runtime như source code. Khi chuỗi có thể chịu ảnh hưởng từ người dùng, API, message hoặc dữ liệu lưu trữ, ranh giới giữa dữ liệu và mã bị xóa. Kết quả có thể là code injection, đánh cắp phiên đăng nhập, thao tác trái phép, truy cập dữ liệu hoặc thực thi lệnh trong môi trường có quyền của ứng dụng.

Phần lớn nhu cầu từng khiến lập trình viên dùng các API này đều có cách triển khai an toàn hơn: JSON.parse để đọc JSON, hàm callback để lên lịch công việc, bảng ánh xạ handler cho hành động, parser biểu thức giới hạn cho công thức và template engine có auto-escaping cho nội dung. Nếu thực sự cần chạy mã không tin cậy, không thể biến eval hay Function thành sandbox bằng vài phép kiểm tra chuỗi; cần một ranh giới cô lập riêng được thiết kế cho mục đích đó.

Bài học này thuộc phạm vi bảo vệ JavaScript context trong xử lý đầu vào và đầu ra. Mục tiêu là giữ dữ liệu ở dạng dữ liệu, tránh biên dịch chuỗi không tin cậy thành mã và kiểm soát các điểm thực thi động.

## Kết quả cần đạt

Sau bài học, người phát triển có thể:

- Giải thích rủi ro của eval, Function constructor và timer nhận chuỗi.
- Phân biệt direct eval, indirect eval và hàm được tạo bằng Function.
- Thay thế việc đánh giá chuỗi bằng JSON parsing, callback, allowlist handler hoặc parser biểu thức giới hạn.
- Nhận diện các đường thực thi động gián tiếp trong event handler, template, plugin và thư viện.
- Dùng Content Security Policy để hạn chế một số dạng thực thi mã động.
- Thiết kế ranh giới cô lập khi yêu cầu sản phẩm thực sự cần chạy mã do bên ngoài cung cấp.
- Kiểm thử và rà soát mã để phát hiện code injection trước khi phát hành.

## 1. Ranh giới giữa dữ liệu và mã

Một chuỗi nhận từ request, URL, database, message queue hoặc API third-party phải được xem là dữ liệu. Khi chương trình chuyển chuỗi đó thành source code rồi thực thi, dữ liệu có thể điều khiển luồng chương trình và truy cập các quyền mà mã đang chạy được cấp.

Ví dụ, ứng dụng nhận một cấu hình hoặc biểu thức do người dùng gửi. Nếu dùng parser theo schema, ứng dụng chỉ chấp nhận những trường và giá trị được công bố. Nếu nối chuỗi vào eval, nội dung có thể trở thành cú pháp JavaScript và được thực thi.

~~~mermaid
flowchart TD
    A["Dữ liệu từ người dùng / API / message"] --> B{"Cách xử lý"}
    B -->|"Parse theo định dạng"| C["JSON / schema / parser giới hạn"]
    C --> D["Giá trị dữ liệu đã kiểm tra"]
    D --> E["Logic ứng dụng cố định"]
    B -->|"Biên dịch chuỗi"| F["eval / Function / timer string"]
    F --> G["Mã động chạy với quyền của ứng dụng"]
~~~

Điểm cần nhớ: kiểm tra dữ liệu trước khi gọi eval không tạo ra ranh giới an toàn nếu cú pháp JavaScript vẫn có thể được đưa vào. Một chuỗi có thể vượt qua kiểm tra ký tự đơn giản nhưng vẫn có ý nghĩa cú pháp ngoài dự kiến. Allowlist ký tự cũng không thể thay thế parser và mô hình dữ liệu có cấu trúc.

## 2. Vì sao eval nguy hiểm

eval nhận một chuỗi và diễn giải nó như mã JavaScript trong môi trường thực thi hiện tại.

### 2.1 Direct eval và indirect eval

**Direct eval** xảy ra khi gọi eval trực tiếp theo dạng lời gọi eval(...). Trong trường hợp này, mã được đánh giá có thể nhìn thấy môi trường lexical của vị trí gọi, bao gồm các biến cục bộ theo quy tắc của JavaScript. Điều đó làm tăng phạm vi dữ liệu mà chuỗi động có thể truy cập.

**Indirect eval** xảy ra khi eval được gọi thông qua một tham chiếu khác, ví dụ gán eval vào biến rồi gọi biến đó, hoặc gọi qua một biểu thức khác. Mã được đánh giá chạy trong global scope thay vì lexical scope của vị trí gọi. Điều này không làm nó an toàn: mã vẫn có thể truy cập các global capability được cấp cho realm hiện tại.

Dù direct hay indirect, eval vẫn thực thi source code. Khác biệt về scope không loại bỏ code injection.

### 2.2 Ví dụ về cách dùng không an toàn

~~~ts
function calculateFromInput(userExpression: string): unknown {
  // Không an toàn: dữ liệu đầu vào được diễn giải như mã JavaScript.
  return eval(userExpression);
}
~~~

Không dùng eval để tính toán biểu thức, parse JSON, đọc cấu hình, chuyển đổi kiểu hoặc chọn hành động. Nếu chuỗi đến từ người dùng hoặc một hệ thống ngoài, nó có thể chứa mã ngoài mục đích ban đầu.

Cũng không nên cho rằng dữ liệu an toàn vì được đọc từ database. Dữ liệu lưu trữ có thể được tạo từ phiên bản ứng dụng cũ, import, tài khoản bị xâm nhập hoặc một nguồn tích hợp khác. Tính không tin cậy phụ thuộc vào nguồn gốc và khả năng bị sửa đổi, không phụ thuộc vào việc dữ liệu đang nằm ở database.

## 3. Function constructor cũng biên dịch chuỗi thành mã

Function constructor tạo một hàm mới từ các chuỗi mô tả tham số và thân hàm.

~~~ts
const buildRule = new Function("record", "return " + ruleText);
const result = buildRule(record);
~~~

Đây là ví dụ không an toàn nếu ruleText chịu ảnh hưởng từ người dùng hoặc nguồn ngoài. Function constructor biên dịch chuỗi thành JavaScript. Nó thường chạy trong global scope và không đóng trên lexical variables của nơi tạo hàm, nhưng vẫn có quyền của global environment hiện tại.

Không nên nhầm việc Function không nhìn thấy biến cục bộ với sandbox. Nếu global environment có các API hoặc dữ liệu nhạy cảm, mã động vẫn có thể sử dụng chúng. Trong trình duyệt, các global có thể bao gồm DOM, storage và các API web; trong Node.js, quyền thực tế phụ thuộc vào môi trường và các capability được cung cấp.

Các biến thể cũng cần được rà soát, gồm:

- Function constructor.
- AsyncFunction constructor được lấy từ prototype của async function.
- GeneratorFunction và AsyncGeneratorFunction constructor.
- Các thư viện hoặc wrapper cuối cùng tạo hàm từ chuỗi.
- Công cụ template hoặc rule engine biên dịch nội dung không tin cậy thành JavaScript.

Không chỉ tìm từ khóa eval. Cần lần theo nơi chuỗi được chuyển thành mã và API thực thi cuối cùng.

## 4. String-based timer là một dạng thực thi mã động

Trong môi trường trình duyệt, setTimeout và setInterval có thể nhận callback function hoặc chuỗi mã. Khi truyền chuỗi, nội dung được xử lý như mã JavaScript sau khoảng trễ.

~~~js
// Không an toàn: chuỗi sẽ được diễn giải như mã khi timer chạy.
setTimeout("refreshDashboard()", 1000);

// Không an toàn: string-based timer với nội dung động.
setInterval(userProvidedCode, 5000);
~~~

Timer dạng chuỗi có cùng vấn đề ranh giới dữ liệu/mã như eval. Việc trì hoãn thực thi không làm giảm rủi ro. Dữ liệu có thể thay đổi trước thời điểm timer chạy hoặc đến từ một nguồn không tin cậy.

Dùng callback function:

~~~js
setTimeout(refreshDashboard, 1000);

setInterval(() => {
  refreshDashboard();
}, 5000);
~~~

Nếu cần truyền tham số, có thể dùng closure hoặc tham số callback được API hỗ trợ:

~~~js
setTimeout(() => {
  refreshRecord(recordId);
}, 1000);
~~~

Trong Node.js, timer API chủ yếu nhận callback function; không nên dựa vào hành vi đặc thù của một runtime. Quy tắc an toàn thống nhất là chỉ truyền function reference hoặc callback do ứng dụng định nghĩa, không truyền chuỗi mã.

### 4.1 Kiểm soát vòng đời timer

Dùng callback không có nghĩa mọi timer đều an toàn về vận hành. Cần:

- Kiểm tra và giới hạn delay nếu giá trị đến từ request hoặc cấu hình.
- Lưu timer handle để có thể clearTimeout hoặc clearInterval khi component, request hoặc phiên làm việc kết thúc.
- Tránh tạo nhiều interval không được dọn dẹp.
- Không tạo callback bằng cách ghép chuỗi.
- Đảm bảo callback kiểm tra trạng thái và quyền hiện tại trước khi thực hiện thao tác nhạy cảm.
- Không xem timer như một cơ chế đảm bảo thời điểm chính xác; event loop có thể trì hoãn callback.

## 5. Thay eval bằng cách xử lý dữ liệu phù hợp

Hãy xác định nhu cầu thực sự trước khi chọn giải pháp thay thế.

| Nhu cầu | Cách không nên dùng | Cách phù hợp |
|---|---|---|
| Đọc JSON | eval hoặc Function | JSON.parse và runtime schema validation |
| Chọn hành động | Tạo tên hàm hoặc source code từ chuỗi | Allowlist action name ánh xạ tới handler cố định |
| Tính biểu thức | eval(expression) | Parser biểu thức giới hạn hoặc thư viện chuyên dụng |
| Cấu hình | Thực thi file cấu hình JavaScript không tin cậy | JSON hoặc định dạng dữ liệu khai báo có schema |
| Lên lịch | setTimeout với chuỗi | Callback function |
| Template | Biên dịch template không tin cậy thành JavaScript | Template engine với auto-escaping và quyền giới hạn |
| Quy tắc nghiệp vụ | Tạo function từ rule text | Mô hình rule khai báo và interpreter có giới hạn |

### 5.1 Parse JSON bằng JSON.parse

JSON là định dạng dữ liệu, không phải JavaScript source code. Dùng parser JSON:

~~~ts
type ProfileInput = {
  displayName: string;
  notificationsEnabled: boolean;
};

function parseProfileInput(raw: string): ProfileInput {
  const parsed: unknown = JSON.parse(raw);

  if (
    parsed === null ||
    typeof parsed !== "object" ||
    Array.isArray(parsed)
  ) {
    throw new Error("Profile must be an object");
  }

  const value = parsed as Record<string, unknown>;

  if (
    typeof value.displayName !== "string" ||
    value.displayName.length < 1 ||
    value.displayName.length > 80
  ) {
    throw new Error("Invalid display name");
  }

  if (typeof value.notificationsEnabled !== "boolean") {
    throw new Error("Invalid notification setting");
  }

  return {
    displayName: value.displayName,
    notificationsEnabled: value.notificationsEnabled
  };
}
~~~

JSON.parse chỉ xác nhận cú pháp JSON. Ứng dụng vẫn phải kiểm tra kiểu runtime, trường được phép, độ dài, miền giá trị và quy tắc nghiệp vụ. Tránh merge object không tin cậy vào object cấu hình hoặc đối tượng quyền; chỉ ánh xạ các trường đã được xác thực.

### 5.2 Dùng allowlist handler cho hành động

Nếu client gửi một hành động như refresh, export hoặc cancel, không chuyển tên hành động thành mã rồi thực thi. Ánh xạ tên đã biết sang handler cố định:

~~~ts
type ActionName = "refresh" | "export" | "cancel";

const handlers: Record<ActionName, () => Promise<void>> = {
  refresh: async () => {
    await refreshDashboard();
  },
  export: async () => {
    await exportCurrentReport();
  },
  cancel: async () => {
    await cancelCurrentJob();
  }
};

async function dispatchAction(rawAction: unknown): Promise<void> {
  if (
    typeof rawAction !== "string" ||
    !Object.hasOwn(handlers, rawAction)
  ) {
    throw new Error("Unsupported action");
  }

  const action = rawAction as ActionName;
  await handlers[action]();
}
~~~

Ví dụ này chỉ minh họa allowlist. Trong ứng dụng thực tế, handler cần nhận tham số đã validate và kiểm tra quyền theo người dùng/tài nguyên trước side effect. Không dùng tên property tùy ý để truy cập method trên object prototype.

### 5.3 Dùng parser biểu thức giới hạn cho công thức

Nếu sản phẩm cần người dùng nhập công thức, hãy dùng parser biểu thức được thiết kế cho ngôn ngữ nhỏ, không dùng eval hoặc Function.

Một grammar có thể chỉ cho phép:

- Số trong miền được công bố.
- Toán tử số học cần thiết.
- Dấu ngoặc.
- Tên biến thuộc allowlist.
- Một số hàm toán học cố định với số lượng tham số đã biết.

Từ chối các cấu trúc không nằm trong grammar như truy cập thuộc tính, gọi hàm tùy ý, gán biến, khai báo, import, truy cập global, tạo object tùy ý hoặc vòng lặp.

Sau khi parse, đánh giá AST bằng interpreter do ứng dụng kiểm soát. Đặt giới hạn độ dài biểu thức, độ sâu AST, số node, số phép tính và thời gian. Một parser an toàn vẫn có thể bị lạm dụng để tiêu tốn CPU hoặc bộ nhớ nếu không có giới hạn tài nguyên.

## 6. Không biến template hoặc rule thành mã tùy ý

Một số sản phẩm cho phép người dùng tạo email template, công thức tính phí, quy tắc phê duyệt hoặc workflow. Nhu cầu tùy biến không đồng nghĩa cần chạy JavaScript tùy ý.

Ưu tiên mô hình khai báo:

- Template lưu nội dung và placeholder đã định nghĩa.
- Rule lưu điều kiện, toán tử và giá trị theo schema.
- Workflow lưu các bước thuộc tập hành động được phép.
- Biểu thức dùng AST có grammar giới hạn.
- Hành động gọi qua API server có xác thực và kiểm tra quyền.

Ví dụ một rule khai báo có thể gồm field, operator và value:

~~~json
{
  "field": "orderTotal",
  "operator": "greaterThan",
  "value": 1000000
}
~~~

Ứng dụng kiểm tra field có nằm trong allowlist, operator có hợp lệ với kiểu dữ liệu và value có đúng miền hay không. Interpreter chỉ thực hiện các toán tử đã được cài đặt. Không chuyển object này thành JavaScript source.

Nếu người dùng cần viết script thực sự, hãy xem đó là một sản phẩm thực thi mã không tin cậy với threat model, cô lập, giới hạn tài nguyên, quyền tối thiểu và quy trình vận hành riêng.

## 7. Template engine và JavaScript context

Template engine có thể biên dịch template thành function để render nhanh. Điều đó không có nghĩa nên cho phép người dùng gửi template tùy ý để biên dịch bằng cơ chế runtime.

Cần phân biệt:

- **Template do nhà phát triển kiểm soát:** có thể biên dịch trong build hoặc môi trường triển khai đã kiểm soát.
- **Nội dung template do người dùng cung cấp:** phải được coi là dữ liệu không tin cậy. Chỉ cho phép cú pháp placeholder hoặc rich text có giới hạn.
- **Dữ liệu được render vào template:** cần auto-escaping theo ngữ cảnh HTML, attribute, URL hoặc JavaScript.
- **Template expression engine:** cần giới hạn quyền truy cập object, function, property và tài nguyên.

Không cho template người dùng truy cập trực tiếp global object, request/session, file system, network, secrets hoặc API quản trị. Nếu engine có sandbox hoặc restricted mode, đọc tài liệu và kiểm thử giới hạn thực tế; không mặc định một tùy chọn tên sandbox tạo ra ranh giới bảo mật mạnh.

## 8. Content Security Policy và unsafe-eval

Content Security Policy (CSP) có thể giảm khả năng thực thi mã được tạo động trong trình duyệt. Chỉ thị script-src với unsafe-eval cho phép một số cơ chế biên dịch chuỗi thành mã, bao gồm eval, Function constructor và string-based timer trong các trình duyệt áp dụng CSP tương ứng.

Một chính sách không có unsafe-eval thường giúp trình duyệt từ chối các API này. Tuy nhiên:

- CSP là lớp phòng thủ bổ sung, không thay thế việc loại bỏ code generation không cần thiết.
- Một số thư viện cũ có thể phụ thuộc vào eval hoặc Function để tối ưu, cần thay thế hoặc cấu hình build phù hợp.
- Không thêm unsafe-eval chỉ để làm ứng dụng chạy mà không đánh giá đường thực thi động.
- Kiểm thử CSP trên các luồng thật, theo dõi violation report và xử lý tương thích.
- CSP không ngăn code injection ở server-side runtime hoặc một môi trường không thực thi CSP.

Ưu tiên CSP nghiêm ngặt, tránh unsafe-eval và hạn chế script source theo kiến trúc ứng dụng. Nếu phải giữ ngoại lệ tạm thời, ghi rõ lý do, phạm vi và kế hoạch loại bỏ.

## 9. Nếu thật sự phải chạy mã không tin cậy

Có những sản phẩm có nhu cầu chạy plugin, script automation hoặc mã do khách hàng cung cấp. Đây là trường hợp đặc biệt cần thiết kế như một hệ thống thực thi mã.

Không coi các biện pháp sau là sandbox đáng tin cậy:

- Xóa một số từ khóa nguy hiểm bằng regex.
- Chặn vài tên global như window hoặc process.
- Chạy Function trong một scope hẹp.
- Dùng try/catch quanh eval.
- Dùng iframe nhưng không đặt sandbox, origin và messaging policy phù hợp.
- Dùng Node.js vm như ranh giới bảo mật duy nhất cho mã đối kháng.

Một ranh giới cô lập mạnh hơn thường cần tiến trình hoặc môi trường riêng với:

- Không có secret hoặc credential của ứng dụng chính.
- Quyền filesystem và network bị giới hạn.
- CPU, memory, thời gian chạy và số lượng process có quota.
- Không chạy bằng tài khoản có quyền cao.
- Giao tiếp với host qua API hẹp, có schema và xác thực.
- Timeout, hủy thực thi và giám sát tài nguyên.
- Log và audit có kiểm soát, không ghi dữ liệu nhạy cảm.
- Cơ chế cập nhật, vá lỗi và xử lý sự cố riêng.

Trong trình duyệt, iframe sandbox với origin cô lập có thể là một phần của kiến trúc giảm quyền, nhưng cần cấu hình cẩn thận và kiểm tra thông điệp postMessage, origin, navigation và quyền truy cập. Không gán dữ liệu không tin cậy vào DOM của trang cha.

Nếu sản phẩm không thực sự cần thực thi mã tùy ý, không mở bề mặt rủi ro này. Hãy dùng DSL hoặc mô hình khai báo có giới hạn.

## 10. Những đường thực thi động gián tiếp cần rà soát

Code generation có thể ẩn sau helper hoặc thư viện. Khi review, tìm các mẫu sau:

- eval và các alias hoặc tham chiếu được lưu trong biến.
- Function, AsyncFunction, GeneratorFunction và constructor tương ứng.
- setTimeout hoặc setInterval nhận string.
- setAttribute với tên event như onclick và chuỗi handler.
- Thuộc tính event handler được tạo động trong HTML.
- document.write hoặc API DOM parse chuỗi HTML.
- Template engine biên dịch nội dung do người dùng cung cấp.
- Rule engine hoặc expression engine có thể gọi hàm/global tùy ý.
- Thư viện plugin tải và thực thi script động.
- WebAssembly hoặc module loader được cấp nguồn đầu vào không kiểm soát.

Không phải mọi dynamic import hay module loader đều tương đương eval. Tuy nhiên, nếu tên module hoặc URL tải mã bị điều khiển bởi người dùng, cần kiểm tra allowlist nguồn, quyền và tính toàn vẹn của artifact. Mã được tải động vẫn là mã thực thi với quyền của môi trường nhận nó.

## 11. Lỗi thường gặp khi thay thế eval

### 11.1 Thay eval bằng JSON.parse nhưng bỏ qua validation

JSON.parse không thực thi JavaScript, nhưng dữ liệu sau parse vẫn không tin cậy. Cần kiểm tra schema và chỉ ánh xạ trường được phép. Không dùng một object JSON bất kỳ để cập nhật toàn bộ model hoặc cấu hình.

### 11.2 Thay eval bằng parser tự viết quá rộng

Một parser biểu thức có thể vô tình hỗ trợ gọi hàm, truy cập thuộc tính hoặc cú pháp ngoài dự kiến. Bắt đầu bằng grammar nhỏ nhất cần thiết, từ chối token không biết và kiểm thử AST. Không cố gắng tạo một phiên bản JavaScript thu nhỏ nếu sản phẩm chỉ cần vài phép toán.

### 11.3 Dùng callback nhưng callback vẫn thực hiện thao tác không được phép

Callback function loại bỏ việc biên dịch chuỗi, nhưng handler vẫn cần kiểm tra quyền và trạng thái. Không cho người dùng chọn một function reference tùy ý hoặc truy cập trực tiếp method nội bộ qua tên property.

### 11.4 Dùng CSP để che một điểm code generation

CSP có thể chặn một số API ở trình duyệt, nhưng mã vẫn có thể chạy trong server runtime, worker khác hoặc môi trường CSP không áp dụng. Loại bỏ nguyên nhân ở code và dùng CSP để tăng cường bảo vệ.

## 12. Kiểm thử và rà soát

### 12.1 Kiểm thử chức năng

- JSON hợp lệ được parse thành dữ liệu và được validate theo schema.
- JSON sai cú pháp bị từ chối với lỗi phù hợp.
- Action name không thuộc allowlist bị từ chối.
- Timer chỉ nhận callback function.
- Callback được dọn dẹp khi component hoặc tác vụ kết thúc.
- Parser biểu thức chỉ chấp nhận grammar đã công bố.
- Template người dùng không thể truy cập global hoặc object nhạy cảm ngoài thiết kế.
- Mọi thao tác handler đều kiểm tra quyền và trạng thái.

### 12.2 Kiểm thử bảo mật

- Tìm kiếm eval, Function constructor và string-based timer trong source, bundle và dependency.
- Kiểm tra alias hoặc wrapper gọi các API này.
- Xác nhận input từ URL, API, message và database không thể trở thành source code.
- Thử field lạ, kiểu dữ liệu sai, chuỗi dài và cấu trúc lồng sâu.
- Xác nhận CSP từ chối eval/Function/string timer khi unsafe-eval không được cho phép.
- Kiểm tra các thư viện bên thứ ba không yêu cầu unsafe-eval ngoài dự kiến.
- Rà soát mọi API đánh dấu HTML là trusted và mọi sink DOM nhận chuỗi.
- Đảm bảo log không ghi source code, token hoặc dữ liệu nhạy cảm.

### 12.3 Static analysis và dependency review

Dùng lint rule hoặc static analysis để phát hiện:

- no-eval và quy tắc tương đương cho Function constructor.
- setTimeout/setInterval với tham số đầu tiên là chuỗi.
- API raw HTML và event handler được tạo động.
- Template compile từ dữ liệu runtime.
- Import script hoặc module từ URL do người dùng điều khiển.

Rà soát dependency và bundle đã build, vì code generation có thể nằm trong thư viện chứ không xuất hiện trực tiếp trong source ứng dụng. Khi một dependency yêu cầu unsafe-eval, tìm phiên bản mới, build mode khác hoặc thư viện thay thế.

## 13. Checklist trước khi phát hành

- [ ] Không dùng eval hoặc alias của eval với dữ liệu runtime.
- [ ] Không tạo hàm bằng Function constructor từ chuỗi.
- [ ] Không truyền chuỗi vào setTimeout hoặc setInterval.
- [ ] Timer dùng callback function và được dọn dẹp đúng vòng đời.
- [ ] JSON được parse bằng JSON.parse rồi validate schema ở runtime.
- [ ] Hành động được dispatch qua allowlist handler cố định.
- [ ] Biểu thức người dùng dùng parser/AST giới hạn và có quota.
- [ ] Template và rule người dùng không được biên dịch thành JavaScript tùy ý.
- [ ] Không coi Function scope, regex filter hoặc Node vm là sandbox bảo mật.
- [ ] Nếu cần chạy mã không tin cậy, có ranh giới cô lập, quyền tối thiểu và giới hạn tài nguyên.
- [ ] CSP không cho unsafe-eval nếu ứng dụng không có ngoại lệ được phê duyệt.
- [ ] Static analysis rà soát cả source, bundle và dependency.
- [ ] Dữ liệu parse vẫn được validate và kiểm tra quyền trước side effect.
- [ ] Có test cho input độc hại, dữ liệu sai schema, timer và hành vi CSP.
- [ ] Log và telemetry không làm lộ source code hoặc dữ liệu nhạy cảm.

## Kết luận

eval, Function constructor và string-based timer đều biến chuỗi thành mã JavaScript và tạo rủi ro code injection khi chuỗi có thể bị kiểm soát từ bên ngoài. Hãy thay chúng bằng JSON.parse cùng schema validation, callback function, allowlist handler, parser biểu thức giới hạn hoặc mô hình template khai báo. CSP không có unsafe-eval giúp chặn thêm một số đường code generation trong trình duyệt, nhưng không thay thế sửa code. Nếu thật sự cần chạy mã không tin cậy, phải cô lập nó khỏi ứng dụng chính và giới hạn quyền cùng tài nguyên. Giữ dữ liệu ở dạng dữ liệu là cách đơn giản và bền vững nhất để tránh thực thi ngoài ý muốn.
