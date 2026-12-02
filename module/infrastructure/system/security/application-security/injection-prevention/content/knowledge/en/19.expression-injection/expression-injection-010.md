# Expression timeout: giới hạn thời gian đánh giá biểu thức để giảm rủi ro injection và DoS

Một ứng dụng có thể đánh giá **biểu thức** để tính chiết khấu, lọc dữ liệu, quyết định quyền, xử lý template, tìm kiếm theo regex hoặc thực hiện rule trong workflow. Những biểu thức ấy đôi khi do backend định nghĩa, đôi khi được tạo từ JSON, file cấu hình, công thức đã lưu hoặc nội dung do người dùng nhập.

Nếu dữ liệu không tin cậy bị biến thành cú pháp của expression engine, ứng dụng có thể mắc **expression injection**: biểu thức tính toán bị thay đổi, truy cập hàm/thuộc tính ngoài ý định, thực hiện thao tác có side effect hoặc làm quá tải CPU, bộ nhớ và các tài nguyên phụ thuộc. Ngay cả khi một biểu thức nằm trong ngôn ngữ được cho phép, việc đánh giá vẫn có thể rất tốn kém.

**Expression timeout** là cơ chế đặt **ngân sách thời gian hữu hạn** cho một lần đánh giá biểu thức và xử lý có kiểm soát khi ngân sách hết. Nó là lớp **giảm thiểu ảnh hưởng** đối với biểu thức chạy lâu, treo hoặc tiêu thụ tài nguyên. Nhưng một timeout không tự chặn code injection, không xóa quyền mà engine đã có, không bảo đảm ngắt được tác vụ CPU-bound và không hoàn tác những side effect đã xảy ra.

Bài này thuộc chương **Expression injection** của module phòng chống injection. Trọng tâm là thiết kế timeout đúng theo **trust boundary** và **khả năng hủy của runtime**, kết hợp với AST/DSL allowlist, giới hạn độ phức tạp, cách ly tiến trình, quyền tối thiểu, retry budget, quan sát và kiểm thử an toàn.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích sự khác nhau giữa **request timeout**, **evaluation timeout**, **deadline**, **CPU time**, **wall-clock time** và **resource quota**.
- Chỉ ra vì sao **timeout trả lỗi cho client không đồng nghĩa evaluator đã dừng**.
- Xác định những bước parse, compile, evaluate, gọi helper, truy vấn dữ liệu và serialize output cần nằm trong một ngân sách tổng.
- Thiết kế **absolute deadline** truyền qua các bước xử lý, tránh cấp lại toàn bộ thời gian sau mỗi lần retry.
- Nhận diện cancellation **cooperative** và **preemptive**, khả năng hủy thread so với khả năng kết thúc tiến trình riêng.
- Áp dụng mô hình worker process cô lập và xử lý timeout có kiểm soát trên Python, Node.js hoặc JVM, hiểu rõ giới hạn từng cách.
- Kết hợp timeout với **DSL/AST giới hạn**, độ dài, depth, node count, step count, quota bộ nhớ và quyền hệ điều hành.
- Viết các ca kiểm thử chứng minh không chỉ HTTP response đúng mà **tác vụ thực sự được dừng hoặc cô lập**, không tạo side effect và không làm nghẽn pool.
- Phân biệt expression timeout với phòng ngừa **SSTI, regex ReDoS, SQL/NoSQL injection** và các lỗ hổng truy cập dữ liệu.

## 2. Expression injection và timeout giải quyết hai vấn đề khác nhau

Giả sử API cho phép client gửi một biểu thức:

~~~json
{
  "formula": "subtotal * 0.9"
}
~~~

Nếu backend đưa chuỗi trực tiếp vào một evaluator có thể gọi hàm hoặc truy cập object runtime, người dùng có thể tác động tới **cú pháp được thực thi**. Đây là vấn đề **ràng buộc quyền và khả năng của ngôn ngữ**, không phải riêng vấn đề thời gian.

Trong một hệ thống khác, API nhận JSON rule có cấu trúc:

~~~json
{
  "field": "subtotalCents",
  "operator": "gte",
  "value": 100000
}
~~~

Backend tự xử lý bằng phép so sánh có kiểu, không dùng generic evaluator. Rủi ro injection nhỏ hơn nhiều, nhưng một rule lớn gồm hàng nghìn nút lồng nhau hoặc gọi nhiều phép tính vẫn có thể gây quá tải nếu không giới hạn kích thước.

Hai nhóm phòng vệ cần triển khai song song:

| Mối đe dọa | Câu hỏi | Kiểm soát trọng tâm |
| --- | --- | --- |
| **Expression injection** | Input có trở thành cú pháp, function call hoặc property path không? | Không dùng generic eval; bind data; grammar và AST allowlist |
| **Unauthorized capability** | Expression có đọc secret, file, network, DB hoặc gọi method không? | Context tối thiểu, function allowlist, sandbox, least privilege |
| **Resource exhaustion** | Expression có chạy lâu, tạo dữ liệu lớn hoặc làm treo worker không? | Complexity budget, execution deadline, CPU/memory/process limits |
| **Business logic abuse** | Rule có quyết định quyền hoặc hành động ngoài policy không? | Authorization độc lập, giới hạn loại rule và side effect |
| **Partial side effects** | Khi timeout, dữ liệu có thể đã bị thay đổi không? | Transaction, idempotency, tách pure evaluation khỏi action |

**Timeout không phải sanitizer.** Nếu evaluator đủ quyền để làm một thao tác nguy hiểm trong vài mili-giây, việc đặt thời gian 500 ms không ngăn hành động đó.

## 3. Phân biệt các loại giới hạn thời gian

Thuật ngữ **timeout** có thể mô tả nhiều cơ chế khác nhau. Cần gọi đúng tên và nêu rõ điều gì xảy ra khi hết hạn.

| Cơ chế | Đo điều gì? | Thường áp ở đâu? | Giới hạn |
| --- | --- | --- | --- |
| **Request timeout** | Thời gian request được chờ | HTTP server, gateway | Client hết chờ nhưng job nền có thể vẫn chạy |
| **Queue timeout** | Thời gian chờ nhận worker | Task queue | Không tính riêng CPU khi đang chạy |
| **Evaluation timeout** | Thời gian dành cho evaluator | Rule engine, expression worker | Có thể chỉ là timeout chờ kết quả |
| **Wall-clock deadline** | Thời gian trôi qua từ mốc đến hạn | Toàn bộ request/job | Bao gồm chờ I/O, scheduler và queue |
| **CPU time limit** | Thời gian CPU thực sự đã tiêu thụ | OS/process/container | Không giới hạn mọi thời gian chờ I/O |
| **DB statement timeout** | Thời gian một truy vấn database được phép chạy | SQL/NoSQL service | Không bao trùm evaluator tại application |
| **RPC/client timeout** | Thời gian chờ dịch vụ phụ thuộc | HTTP/DB clients | Hủy ở client không nhất thiết hủy side effect server |
| **Memory/process quota** | Bộ nhớ hoặc số tiến trình | cgroups, Job Objects, sandbox | Không trực tiếp thay thế deadline |

### 3.1. Wall-clock time khác CPU time

Một biểu thức có thể:

- Chạy vòng tính toán trên CPU liên tục;
- Chờ network call của helper;
- Chờ lock hoặc connection pool;
- Tạo hàng chục task con;
- Parse đầu vào lớn;
- Gọi dịch vụ database đang chậm.

**Wall-clock deadline** nhận thấy tất cả khoảng thời gian trôi qua. **CPU time** chỉ phản ánh CPU đã sử dụng theo cơ chế đo. Một tác vụ chờ I/O có wall-clock rất lớn nhưng dùng ít CPU; một tác vụ bận tính toán có thể nhanh chóng tiêu hết cả hai.

Nếu yêu cầu là “trả kết quả trong tối đa 700 ms”, dùng **wall-clock deadline**. Nếu mục tiêu là “không được đốt quá nhiều CPU”, cần thêm **CPU quota** hoặc giới hạn thực thi của worker.

### 3.2. Timeout và deadline

**Timeout tương đối**: cho phép chạy trong 500 ms kể từ khi bắt đầu bước hiện tại.

**Deadline tuyệt đối**: toàn bộ thao tác phải hoàn tất trước một mốc thời gian nhất định.

Ví dụ:

~~~text
Tổng ngân sách yêu cầu: 900 ms

Parse + schema:        30 ms
Authorization:        20 ms
Chờ worker:          100 ms
Evaluation:          400 ms
Serialize response:   50 ms
Dự phòng:            300 ms
--------------------------
Tổng:                900 ms
~~~

Các giá trị chỉ để minh họa. Nếu sau thời gian chờ worker đã tiêu 600 ms, không nên cho evaluation thêm 900 ms như một request hoàn toàn mới.

### 3.3. Monotonic clock

Để đo khoảng thời gian trôi qua, ưu tiên đồng hồ **monotonic** của runtime (ví dụ **time.monotonic()** trong Python, **System.nanoTime()** trong Java hoặc **performance.now()** trong Node.js).

Không dựa hoàn toàn vào **wall-clock timestamp** chịu ảnh hưởng chỉnh giờ hệ thống để đo thời gian giữa hai bước trong cùng tiến trình. Khi truyền deadline qua nhiều máy, có thể cần deadline dựa trên timestamp kèm thời gian còn lại và xử lý sai lệch đồng hồ một cách cẩn thận.

## 4. Trust boundary: timeout phải bao quanh đúng sink

~~~mermaid
flowchart TD
    A["HTTP/queue/saved rule<br/>dữ liệu không tin cậy"] --> B["Parse, schema, size limit"]
    B --> C["Authentication, authorization"]
    C --> D["Chọn template/DSL đã duyệt<br/>AST allowlist và cost budget"]
    D --> E["Thiết lập deadline còn lại"]
    E --> F["Worker với quyền tối thiểu<br/>compile và evaluate"]
    F --> G["Kiểm tra kết quả, output quota"]
    G --> H["Trả kết quả có kiểm soát"]
    E --> X{"Hết deadline?"}
    X -->|"Có"| Y["Hủy tác vụ hoặc chấm dứt<br/>worker/process cô lập"]
    Y --> Z["Dọn tài nguyên, audit,<br/>không retry nâng quyền"]
    F -.-> I["Helper: DB, network,<br/>regex, file, template"]
    I -.-> X
~~~

Các điểm cần review:

1. **Dữ liệu bắt nguồn từ đâu?** Request, saved formula, webhook, config hay queue đều có thể không tin cậy.
2. **Ai quyết định grammar?** Người dùng chỉ chọn enum/value, hay gửi hẳn expression string?
3. **Có compile trước khi tính timeout không?** Parser/optimizer cũng có thể rất tốn tài nguyên.
4. **Engine có gọi helper ngoài không?** DB/network/helper riêng phải có timeout và quyền độc lập.
5. **Khi request hết hạn, process đánh giá còn chạy không?**
6. **Có giới hạn output và bộ nhớ không?** Expression có thể tạo kết quả khổng lồ rất nhanh.
7. **Điều kiện tenant/owner có bị bỏ qua nếu timeout/fallback không?**

**Đặt timeout ở reverse proxy chỉ chặn thời gian client được chờ.** Nếu backend vẫn tiếp tục đánh giá sau khi proxy trả lỗi, worker pool có thể bị nghẽn và tài nguyên vẫn bị tiêu thụ.

## 5. Nguyên tắc ưu tiên: giảm sức mạnh của expression trước

Một evaluator an toàn nên bắt đầu bằng **khả năng tối thiểu**, không bắt đầu bằng “cho user viết bất kỳ code nào nhưng timeout ngắn”.

### 5.1. Dùng typed operation nếu chỉ cần phép toán đơn giản

~~~json
{
  "operation": "multiply",
  "left": 15,
  "right": 4
}
~~~

Backend có thể xử lý trực tiếp:

~~~typescript
function calculate(
  operation: "add" | "subtract" | "multiply",
  left: number,
  right: number
): number {
  if (!Number.isSafeInteger(left) ||
      !Number.isSafeInteger(right)) {
    throw new Error("invalid_operand");
  }

  let result: number;

  switch (operation) {
    case "add":
      result = left + right;
      break;
    case "subtract":
      result = left - right;
      break;
    case "multiply":
      result = left * right;
      break;
    default:
      throw new Error("unsupported_operation");
  }

  if (!Number.isSafeInteger(result) ||
      Math.abs(result) > 1_000_000) {
    throw new Error("result_out_of_range");
  }

  return result;
}
~~~

**Lưu ý:** TypeScript union type chỉ có hiệu lực ở compile time. JSON từ mạng cần được validate runtime theo schema để không nhận object, null, string hoặc tên operation tùy ý.

Ví dụ không gọi **eval/new Function**, vì thế input không có cơ hội trở thành JavaScript grammar. Với ba phép đơn giản này, timeout cho mỗi phép tính thường không cần thiết; request-level budget và giới hạn tài nguyên vẫn hữu ích ở cấp service.

### 5.2. Rule có cấu trúc tốt hơn chuỗi expression tự do

~~~json
{
  "all": [
    {
      "field": "status",
      "op": "eq",
      "value": "paid"
    },
    {
      "field": "totalCents",
      "op": "gte",
      "value": 100000
    }
  ]
}
~~~

Một DSL JSON có thể cho phép đúng những trường và toán tử đã được server công bố. Với dạng này, cần kiểm tra:

- Loại node **all/any/comparison**;
- Tổng số node và độ sâu;
- Danh sách field theo quyền;
- Toán tử tương ứng kiểu field;
- Kiểu, precision và range của value;
- Chi phí ước tính và số phần tử mảng;
- Hành động mà kết quả rule được phép kích hoạt.

**Deadline chỉ là hàng rào sau cùng:** ngay cả AST đúng schema vẫn cần giới hạn công việc; nhưng AST allowlist giúp loại bỏ các năng lực khó kiểm soát như gọi hàm, truy cập thuộc tính tự do hoặc eval lồng nhau.

## 6. Các mức cost budget cho expression

Một ngôn ngữ biểu thức nhỏ cho phép kiểm soát chi phí ngay từ cấu trúc, trước khi cần ngắt tiến trình.

| Ngân sách | Ví dụ minh họa | Ý nghĩa |
| --- | --- | --- |
| Input byte length | Tối đa 4 KiB | Chặn payload cực lớn trước parser |
| AST node count | Tối đa 100 node | Giới hạn độ lớn cây |
| AST depth | Tối đa 12 tầng | Hạn chế recursion/nesting |
| Evaluation steps | Tối đa 1.000 bước | Giới hạn công việc interpreter tự triển khai |
| Value size | Tối đa 128 ký tự mỗi string | Hạn chế phép so sánh/transform |
| Collection size | Tối đa 50 phần tử | Ngăn nhân chi phí qua vòng lặp |
| Numeric magnitude | Trong range nghiệp vụ | Tránh số trung gian quá lớn |
| Regex pattern | Chỉ literal/prefix hoặc regex DSL hạn chế | Giảm ReDoS |
| External calls | Mặc định 0 | Không đưa IO vào evaluator thuần |
| Result bytes | Tối đa 16 KiB | Không tạo output vô hạn |
| Wall-clock budget | Ví dụ 200 ms cho một job nhỏ | Cắt tác vụ chậm |
| CPU/memory budget | Theo worker và hạ tầng | Giảm tác động lên service khác |

Các giá trị đều là **ví dụ**, không phải tiêu chuẩn cứng. Cần đo trên dữ liệu, runtime và hạ tầng thật để chọn budget thích hợp.

### 6.1. Chi phí không luôn tỷ lệ với số node

Một AST chỉ gồm một node **regexMatch** có thể rất chậm nếu pattern và input xấu. Một node **fetchAllCustomers** có thể trả hàng triệu bản ghi. Một phép lũy thừa có thể tạo số cực lớn.

Vì vậy, đếm node **không thay thế** việc kiểm soát chức năng của từng node. Nên từ chối các operation không cần, đặt hạn mức riêng cho hàm phức tạp, tránh IO trong evaluator và đo chi phí trên môi trường thực.

### 6.2. Complexity limit nên fail closed

Khi parser phát hiện expression vượt độ sâu hoặc số node cho phép:

~~~text
Input → parse giới hạn → AST vượt quota
                         → REJECT
                         → không gọi evaluator khác
~~~

Không tự động chuyển sang **generic eval**, sandbox nới quyền hoặc một chế độ “compatibility” chỉ vì rule cũ không vượt qua giới hạn. Nếu cần migration, hãy xây quy trình chuyển đổi dữ liệu theo version và review riêng.

## 7. Hủy hợp tác và hủy cưỡng bức

### 7.1. Cooperative cancellation

Evaluator có thể kiểm tra một tín hiệu **cancelled** hoặc **deadline exceeded** ở những checkpoint:

~~~text
for mỗi node AST:
    nếu đã quá deadline → hủy
    nếu đã quá step budget → hủy
    xử lý node được allowlist
~~~

Đây là **cooperative cancellation**: chương trình tự kiểm tra điều kiện dừng. Nó hoạt động tốt khi mỗi bước bị giới hạn và không có phép toán đơn lẻ treo quá lâu.

Nhưng nếu một node gọi regex engine backtracking, native library hoặc network helper không hợp tác, thread có thể bị kẹt trước khi quay lại checkpoint.

### 7.2. Preemptive termination

Một **worker process riêng** có thể bị hệ điều hành kết thúc khi hết budget. Điều này giúp khoanh vùng tác vụ không hợp tác tốt hơn việc chỉ chờ hoặc gửi cờ cancellation trong cùng thread.

Tuy nhiên:

- Kết thúc process không tự hoàn tác file đã ghi hoặc HTTP request đã gửi.
- Một process có thể tạo thêm child/grandchild; chỉ kill parent chưa chắc dọn được toàn bộ.
- Resource cleanup có thể không chạy đầy đủ khi bị kill cưỡng bức.
- Worker có thể chia sẻ database credentials hoặc filesystem; phải giảm quyền trước khi xử lý input.
- Tạo process cho từng request có overhead; production có thể cần prewarmed worker pool và cơ chế thay thế worker bị timeout.

### 7.3. So sánh thực tế

| Cơ chế | Có bảo đảm dừng code CPU-bound không? | Rủi ro còn lại |
| --- | --- | --- |
| HTTP timeout | **Không** | Backend có thể tiếp tục |
| Promise.race timeout | **Không** | Promise bên thua vẫn chạy |
| Java Future.get(timeout) | **Không** | Chỉ hết chờ; task có thể tiếp tục |
| Future.cancel(true) | **Không chắc** | Phụ thuộc thread tôn trọng interrupt |
| AbortSignal | **Phụ thuộc API** | Không ngắt JavaScript đồng bộ đang chiếm event loop |
| Checkpoint trong AST interpreter | **Có điều kiện** | Một operation đơn lẻ có thể không hợp tác |
| Terminate dedicated process | **Mạnh hơn cho process đó** | Side effects/descendant/host resources |
| OS CPU/memory/process limits | **Giảm hậu quả** | Không sửa logic hoặc quyền data |

**Không dùng từ “hủy thành công” chỉ vì caller đã nhận TimeoutError.** Cần bằng chứng rằng evaluator đã dừng, worker đã được thay thế hoặc tác vụ vẫn bị cô lập và tính vào quota.

## 8. Python: deadline và step budget cho evaluator AST thuần

Đối với một evaluator nhỏ do ứng dụng sở hữu, có thể kết hợp **allowlist AST**, **giới hạn số bước** và **monotonic deadline**.

Ví dụ chỉ hỗ trợ số nguyên và phép cộng/trừ/nhân. Nó **không chạy eval() hoặc exec()**:

~~~python
import ast
import operator
import time

BINARY_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
}

UNARY_OPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

MAX_LENGTH = 128
MAX_AST_NODES = 60
MAX_DEPTH = 16
MAX_STEPS = 100
MAX_ABS = 1_000_000

class ExpressionBudgetExceeded(Exception):
    pass

def safe_evaluate(expression: str, timeout_ms: int = 100) -> int:
    if not isinstance(expression, str):
        raise ValueError("expression must be text")

    if not (1 <= len(expression) <= MAX_LENGTH):
        raise ValueError("expression length is invalid")

    if not (1 <= timeout_ms <= 1000):
        raise ValueError("invalid timeout")

    deadline_ns = time.monotonic_ns() + timeout_ms * 1_000_000

    def check_deadline() -> None:
        if time.monotonic_ns() >= deadline_ns:
            raise ExpressionBudgetExceeded("evaluation timeout")

    check_deadline()
    try:
        tree = ast.parse(expression, mode="eval")
    except (SyntaxError, ValueError, RecursionError) as exc:
        raise ValueError("invalid syntax") from exc
    check_deadline()

    nodes = list(ast.walk(tree))
    if len(nodes) > MAX_AST_NODES:
        raise ExpressionBudgetExceeded("too many AST nodes")

    visited = 0

    def checked(value: int) -> int:
        if type(value) is not int:
            raise ValueError("only integers are allowed")
        if abs(value) > MAX_ABS:
            raise ValueError("numeric range exceeded")
        return value

    def walk(node: ast.AST, depth: int) -> int:
        nonlocal visited
        check_deadline()

        visited += 1
        if visited > MAX_STEPS or depth > MAX_DEPTH:
            raise ExpressionBudgetExceeded("complexity limit")

        if isinstance(node, ast.Constant):
            if type(node.value) is not int:
                raise ValueError("only integer constants allowed")
            return checked(node.value)

        if isinstance(node, ast.UnaryOp):
            fn = UNARY_OPS.get(type(node.op))
            if fn is None:
                raise ValueError("unsupported unary operator")
            return checked(fn(walk(node.operand, depth + 1)))

        if isinstance(node, ast.BinOp):
            fn = BINARY_OPS.get(type(node.op))
            if fn is None:
                raise ValueError("unsupported binary operator")
            left = walk(node.left, depth + 1)
            right = walk(node.right, depth + 1)
            return checked(fn(left, right))

        raise ValueError("unsupported expression node")

    return walk(tree.body, 0)
~~~

### 8.1. Điều gì được kiểm soát?

- **Không có Name, Attribute, Call, Subscript, Lambda, List hoặc Dict**: chỉ một tập AST node cụ thể được chấp nhận.
- **Không có exponentiation, division, recursion do user yêu cầu hay function call**.
- **Độ dài** được kiểm tra trước parser.
- **Node count và depth** giới hạn độ phức tạp của cây.
- **Step count** giới hạn lượt xử lý interpreter.
- **Giá trị số nguyên** bị giới hạn ở mọi bước trung gian.
- **Deadline monotonic** được kiểm tra trước/sau parse và trong mỗi node.

### 8.2. Vì sao ví dụ này vẫn chưa phải hard timeout?

Nếu **ast.parse()** hoặc một operation native chiếm CPU rất lâu, checkpoint ở Python chỉ được kiểm tra **sau khi** operation ấy trả về. Tương tự, nếu evaluator được mở rộng để gọi regex hoặc HTTP helper, một bước không hợp tác có thể bỏ qua deadline.

Đây là **soft timeout với bounded DSL**, phù hợp minh họa cho các phép tính đơn giản đã bị giới hạn. Nếu phải xử lý biểu thức phức tạp hoặc engine không tin cậy, cần **dedicated worker process** và resource limits bên ngoài.

**Đừng tự dùng signal.alarm() như một lời giải đa nền tảng hoàn chỉnh**: signal handling phụ thuộc Unix/main thread, tương tác native code và timeout ở callback. Một process cô lập dễ xác định ranh giới hơn khi threat model cao.

## 9. Python: tách evaluator sang một process có thể kết thúc

Giả sử công thức phải được đánh giá trong worker khác, còn tiến trình web chỉ chờ trong một khoảng có hạn.

Ví dụ dưới đây là **kiến trúc minh họa**, không phải production sandbox. Hàm worker chỉ gọi **safe_evaluate()** từ mục 8; không eval mã bất kỳ của người dùng.

~~~python
# file rule_process.py — minh họa; các hàm đặt ở cấp module
import multiprocessing as mp

# Giả sử evaluator ở mục 8 được đặt trong một module import được.
from bounded_expression import safe_evaluate, ExpressionBudgetExceeded

def evaluate_in_child(send_conn, formula: str) -> None:
    try:
        value = safe_evaluate(formula, timeout_ms=200)
        send_conn.send(("ok", value))
    except (ValueError, ExpressionBudgetExceeded) as exc:
        send_conn.send(("error", type(exc).__name__))
    finally:
        send_conn.close()

def evaluate_with_hard_boundary(formula: str, timeout_s=0.5):
    ctx = mp.get_context("spawn")
    parent_conn, child_conn = ctx.Pipe(duplex=False)
    process = ctx.Process(
        target=evaluate_in_child,
        args=(child_conn, formula),
    )

    process.start()
    child_conn.close()

    try:
        process.join(timeout_s)

        if process.is_alive():
            process.terminate()
            process.join(0.2)

            if process.is_alive():
                process.kill()
                process.join()

            raise TimeoutError("expression deadline exceeded")

        # Kết quả trong ví dụ luôn nhỏ và được gửi một lần.
        if not parent_conn.poll(0.1):
            raise RuntimeError("worker exited without result")

        status, payload = parent_conn.recv()
        if status != "ok":
            raise ValueError("invalid expression")

        return payload
    finally:
        parent_conn.close()
        if process.is_alive():
            process.terminate()
            process.join()
        process.close()

if __name__ == "__main__":
    result = evaluate_with_hard_boundary("(3 + 4) * 5")
    assert result == 35
~~~

### 9.1. Ý nghĩa và hạn chế

**Process riêng:** Khi vượt thời gian chờ, parent có thể yêu cầu chấm dứt worker. Điều này mạnh hơn chỉ tạo một thread chờ kết quả.

**Kết quả nhỏ:** Ví dụ gửi một tuple rất nhỏ qua Pipe. Với payload hoặc stdout lớn, phải thiết kế giao thức IPC có giới hạn byte và không gây deadlock giữa worker gửi và parent chờ join.

**spawn:** Worker được tạo theo cơ chế spawn nên các hàm cần nằm ở cấp module có thể import được. Không được giả định đoạn code có thể chạy nguyên trạng trong notebook hoặc môi trường không hỗ trợ spawn như một module thông thường.

**Chưa phải sandbox:** Child có thể có cùng UID/GID, credential, network và quyền file với parent. Nếu worker được phép chạy biểu thức không tin cậy có khả năng IO, phải tách identity, filesystem, network và quyền ngoài mã Python.

**Chưa quản lý toàn bộ process tree:** terminate/kill trên worker trực tiếp không chắc xử lý mọi descendant. Cần cgroups, process group/job control hoặc supervisor phù hợp.

**Process creation overhead:** Production throughput cao nên xem xét pool worker tiền khởi động, giới hạn hàng đợi và cơ chế thay thế worker bị timeout. Không tạo vô hạn process theo số request.

### 9.2. Không chạy generic Python eval trong worker rồi coi như an toàn

Một worker có timeout nhưng còn quyền đọc secrets hoặc gọi network vẫn có thể gây hậu quả nhanh chóng. Nếu bài toán chỉ cần số và toán tử hạn chế, hãy dùng **AST interpreter nhỏ**. Nếu sản phẩm thật sự cung cấp **Python code execution**, phải thiết kế thành một dịch vụ chạy code cô lập với quyền, quota và giám sát riêng.

## 10. Node.js: timeout promise không dừng JavaScript đồng bộ

Một anti-pattern thường thấy:

~~~javascript
// KHÔNG cung cấp cơ chế dừng workSync().
const timeout = new Promise((_, reject) => {
  setTimeout(() => reject(new Error("timeout")), 200);
});

await Promise.race([
  Promise.resolve().then(() => workSync(untrustedInput)),
  timeout
]);
~~~

Nếu **workSync()** chạy một vòng tính toán đồng bộ quá lâu trên cùng event loop, callback **setTimeout** không được thực thi trong thời gian event loop đang bị chiếm. Khi callback chạy được, công việc có thể đã hoàn tất hoặc service đã bị nghẽn.

Ngay cả với tác vụ asynchronous, Promise.race chỉ quyết định **promise nào hoàn thành trước**; nó không tự hủy promise hoặc side effect của tác vụ còn lại.

### 10.1. AbortController chỉ hỗ trợ API biết hủy

**AbortController/AbortSignal** giúp truyền tín hiệu cancellation tới các API hỗ trợ. Khi một hàm không kiểm tra signal hoặc đang chạy CPU-bound đồng bộ, tín hiệu không phải preemption.

Cần xác minh API đích có thật sự hỗ trợ signal và tác vụ dừng ở mức nào. Đối với helper HTTP/DB, phải đặt timeout riêng và cân nhắc khả năng server đã xử lý request trước khi client hủy.

### 10.2. Worker threads không phải sandbox bảo mật

**worker_threads** của Node.js có event loop riêng và có thể giúp di chuyển computation khỏi event loop chính. Một worker thread có thể được terminate ở cấp runtime theo API tương ứng, nhưng nó vẫn ở cùng **process** và có thể chia sẻ quyền hệ điều hành cũng như một số tài nguyên của process.

Không coi worker thread là ranh giới bảo mật đủ để chạy JavaScript tùy ý từ user. Nếu threat model gồm code không tin cậy, ưu tiên tiến trình hoặc sandbox có isolation mạnh hơn.

### 10.3. Dedicated child process với watchdog

Một mô hình tốt hơn để giảm ảnh hưởng lên API service:

~~~text
API process
  -> schema/authorization
  -> queue giới hạn
  -> dedicated rule-worker process (quyền thấp)
  -> watchdog theo deadline
      -> success: validate output
      -> timeout: kết thúc worker và thay thế
  -> client nhận kết quả hoặc lỗi có kiểm soát
~~~

Một lớp giám sát có thể dùng **child_process.fork()** hoặc **spawn()** với executable tuyệt đối và argument array, không gọi shell với expression string. Child chỉ nhận dữ liệu JSON có schema, không tự động compile chúng bằng **eval**.

Ví dụ pseudo-code Node.js cho cấu trúc supervision:

~~~javascript
import { fork } from "node:child_process";

// Minh họa: worker module do backend sở hữu.
// Có phần setup identity/sandbox ở tầng triển khai.
function createWorker() {
  return fork("/opt/app/rule-worker.js", [], {
    cwd: "/opt/app",
    env: {
      NODE_ENV: "production"
    },
    execArgv: [],
    stdio: ["ignore", "ignore", "ignore", "ipc"]
  });
}
~~~

Giới hạn kiến trúc:

- **fork** tạo Node.js child process; nó **không tự cấp UID ít quyền**.
- IPC messages phải được validate cả ở parent và child; không dùng message để quyết định executable hoặc arbitrary code.
- Worker cần được gắn deadline, cleanup và resource quota; ví dụ trên chỉ cho thấy cách khởi tạo.
- Không đưa DB/cloud secrets vào **env** nếu worker không cần.
- Production nên quản lý worker pool, thay worker bị kill, giới hạn concurrency, giám sát lỗi và xử lý kết quả trễ.

**Không có sandbox chỉ nhờ fork()**; quyền thực thi cần được cấu hình qua service/container/runtime.

## 11. Java/JVM: Future timeout là timeout chờ, không phải kill thread

Java thường dùng **ExecutorService** để chạy công việc và **Future.get(timeout)** để giới hạn thời gian caller chờ:

~~~java
import java.util.concurrent.*;

public final class RuleTimeoutExample {

    public static boolean evaluateWithTimeout(
        ExecutorService executor,
        Callable<Boolean> safeRuleTask
    ) throws Exception {

        Future<Boolean> future = executor.submit(safeRuleTask);

        try {
            return future.get(200, TimeUnit.MILLISECONDS);
        } catch (TimeoutException ex) {
            future.cancel(true);
            throw new TimeoutException("expression deadline exceeded");
        }
    }
}
~~~

### 11.1. Cần hiểu đúng Future.cancel(true)

- **get(timeout)** chỉ chờ đến hạn, không làm task ngừng ngay.
- **cancel(true)** có thể yêu cầu ngắt thread đang chạy task.
- Task cần **hợp tác với interruption**; native code, parser, regex hoặc vòng lặp không kiểm tra interrupt có thể vẫn chạy.
- Không có cơ chế an toàn tổng quát để tùy ý dừng một thread Java trong cùng JVM rồi bảo đảm mọi state nhất quán.
- Nếu task bỏ qua interruption, pool thread có thể bị giữ mãi và request mới bị nghẽn.

**Không dùng Thread.stop() để “cưỡng bức” dừng mã chưa tin cậy.** Cách đó có thể để lại trạng thái object và lock không nhất quán, không phải sandbox.

### 11.2. JVM expression engine và extension functions

Các engine như SpEL, OGNL, MVEL, JEXL hoặc template evaluators có thể cho expression truy cập property, method hoặc custom function tùy context. Một expression có thể kết thúc trước timeout nhưng vẫn gây side effect nếu quyền quá rộng.

Phải:

1. Giữ expression template do server sở hữu hoặc sử dụng DSL/AST allowlist.
2. Bind biến giá trị thay vì nối expression.
3. Không expose service object, classloader, reflection hoặc helper IO không cần.
4. Giới hạn node/biểu thức và hàm mở rộng.
5. Với engine không có cancellation đáng tin, chạy trong **JVM worker process** riêng với OS-level limits.

### 11.3. Không dùng cùng thread pool cho tác vụ không kiểm soát

Nếu một pool xử lý cả API quan trọng và expression job, các task bị kẹt có thể chiếm hết thread, gây hiệu ứng domino.

Cần tách pool/worker queue, đặt capacity và concurrency limit, backpressure và chính sách từ chối sớm. Khi timeout, phải biết task có bị dừng thật hay cần thay thế toàn bộ worker.

## 12. Timeout ở expression engine cụ thể

Không phải mọi engine có cùng API timeout hoặc cùng ngữ nghĩa. Khi triển khai, cần đọc tài liệu phiên bản đang dùng và thực nghiệm trên workloads đại diện.

| Loại engine | Cách đánh giá | Kiểm soát nên xét |
| --- | --- | --- |
| Rule DSL do ứng dụng tự viết | Duyệt AST | Step/depth/node budget + deadline check |
| Python expression | ast parser/interpreter | AST allowlist; process isolation nếu không tin cậy |
| JavaScript expression | JS runtime hoặc DSL | Tránh eval; process/worker isolation |
| SpEL/OGNL/JEXL | Expression parser + evaluation context | Bind variable, limit context/capability, external timeout |
| Template engine | Render template, helper/filter | Template source trust, helper allowlist, render budget |
| Regex engine | Khớp pattern trên input | Giới hạn grammar/dữ liệu, engine và resource budget |
| XPath/XQuery | Query engine trên XML | Bind variables, hạn chế expression, query timeout nếu có |
| SQL/NoSQL query | Query plan ở database | Prepared/bind, authorization, statement timeout/index |
| Search/filter service | Query DSL và index | Parse/query complexity, deadline, result limits |

**Không tự suy đoán rằng framework có thuộc tính tên timeout thì toàn bộ evaluation đã an toàn.** Một tùy chọn có thể chỉ điều khiển network read, kết quả chờ, truy vấn DB hoặc render I/O, không tác động tới CPU-bound expression loop.

### 12.1. Template helper và IO

Một template expression gọi helper **lookupProfile(userId)** có thể chờ database lâu hơn render budget. Phải kiểm soát:

- Helper có thuộc allowlist hay không.
- Profile ID và tenant đã được authorize chưa.
- Query có timeout và limit riêng không.
- Cơ chế cancellation có được truyền tới DB client không.
- Nếu render timeout sau khi helper đã update dữ liệu, có cơ chế rollback hoặc idempotency không.

**Cách ít rủi ro hơn** là tải dữ liệu đã được phân quyền **trước khi render**, sau đó render một context DTO thuần với helper không có IO.

### 12.2. Regex/ReDoS trong biểu thức

Một rule có operator **matches** có thể dùng regular expression. Một pattern ngắn nhưng phức tạp hoặc một input dài có thể tiêu tốn rất nhiều CPU trong engine dùng backtracking.

Để phòng vệ:

- Nếu cần tìm văn bản literal, tránh regex grammar hoặc escape literal đúng ngữ cảnh.
- Nếu thực sự hỗ trợ regex, giới hạn dialect và pattern features.
- Chọn engine phù hợp với bảo đảm hiệu năng mong muốn, ví dụ engine có tính chất tuyến tính cho subset được hỗ trợ.
- Giới hạn chiều dài input và chi phí của phép match.
- Chạy trong worker/process có CPU/time limits khi cần.
- Test trên **đúng regex engine** thực thi ở production.

**Timeout cho toàn rule có thể không đánh thức được một regex match đang treo trong cùng thread.** Giới hạn grammar và isolation vẫn rất quan trọng.

## 13. Deadline propagation qua nhiều tầng

Một request có thể đi qua:

~~~text
API gateway
  -> rule service
      -> queue
          -> expression worker
              -> database/helper
                  -> response formatter
~~~

Nếu mỗi tầng được cấp nguyên **2 giây** độc lập, tổng thời gian có thể vượt xa kỳ vọng. Tệ hơn, một tầng retry sau timeout lại bắt đầu đồng hồ từ đầu.

**Thiết kế tốt hơn:**

1. Tại điểm ingress, xác định **overall budget**.
2. Ghi nhận **deadline** hoặc **remaining budget** theo cơ chế phù hợp.
3. Trước mỗi bước, tính phần thời gian còn lại.
4. Mỗi phụ thuộc có timeout **không lớn hơn** phần thời gian còn lại, có margin cho cleanup/response.
5. Khi hết deadline, từ chối thực hiện công việc mới.
6. Hủy hoặc cô lập tác vụ đang chạy, dọn connection/process và ghi reason code.
7. Retry chỉ khi còn ngân sách, với backoff phù hợp và bảo đảm side effect.

### 13.1. Ví dụ tính thời gian còn lại

~~~python
import time

def remaining_seconds(deadline: float) -> float:
    return max(0.0, deadline - time.monotonic())

def process_request():
    deadline = time.monotonic() + 0.9

    validate_input_and_authorize()

    remaining = remaining_seconds(deadline)
    if remaining <= 0.05:
        raise TimeoutError("deadline exceeded before evaluation")

    # Gửi tới worker với budget còn lại trừ margin.
    return call_rule_worker(timeout_seconds=remaining - 0.05)
~~~

**Chú ý:** Đoạn code minh họa cách tính budget, không triển khai đầy đủ worker cancellation hoặc transaction. **call_rule_worker** phải thật sự áp giới hạn và xử lý cancellation, không chỉ dùng tham số timeout để chờ HTTP.

### 13.2. Deadline truyền giữa máy

Nếu hệ thống truyền timestamp deadline qua RPC, đồng hồ các máy có thể lệch nhau. Một cách triển khai là truyền **remaining duration** hoặc giao thức deadline có chuẩn xác phù hợp, đồng thời luôn kẹp giá trị nhận được vào **ngân sách tối đa của service nội bộ**.

Không tin một deadline cực lớn do client gửi. Server phải tự giới hạn thời gian theo policy; client không thể được quyền xin thời gian vô hạn bằng cách thay header.

## 14. Retry, cancellation và side effect

### 14.1. Một lần timeout có thể đã tạo side effect

Giả sử expression engine có helper:

~~~text
when condition is true:
  issueRefund(orderId)
~~~

Nếu job hết deadline **sau khi helper gửi yêu cầu hoàn tiền**, caller có thể trả timeout trong khi giao dịch vẫn được xử lý. Nếu retry không kiểm soát, hoàn tiền có thể bị thực hiện hai lần.

**Thiết kế an toàn hơn:**

- Tách **pure expression evaluation** khỏi **side-effect actions**.
- Evaluation chỉ trả một quyết định dữ liệu có kiểu.
- Backend kiểm tra authorization trước khi thực hiện action.
- Side effect sử dụng idempotency key, transaction/outbox hoặc cơ chế nghiệp vụ phù hợp.
- Khi timeout hoặc trạng thái không rõ, không mặc định retry gây side effect ngay.
- Có reconciliation để phân biệt “chưa thực hiện” và “đã thực hiện nhưng response thất lạc”.

### 14.2. Timeout không rollback tự động

Nếu một expression đã ghi file, update database hoặc gửi HTTP request, kill worker không tự hoàn tác tác động đó. Rollback chỉ có thể áp dụng trong phạm vi transaction hoặc cơ chế bù trừ được thiết kế, và không phải mọi side effect đều rollback được.

Vì thế, **helper có side effect không nên được expose cho biểu thức do user kiểm soát**. Thời gian thực thi là chính sách resource, không phải chính sách quyền hành động.

### 14.3. Lỗi timeout phải fail closed

Với biểu thức làm điều kiện cấp quyền:

~~~text
Rule trả true   -> xét cấp quyền sau khi kiểm tra policy
Rule trả false  -> từ chối
Rule bị timeout -> từ chối hoặc trạng thái "không quyết định"
~~~

Không chuyển timeout thành **true** để “trải nghiệm người dùng không bị gián đoạn”. Quyết định xử lý timeout phải phù hợp bài toán, nhưng với authorization/security-sensitive checks, không được mặc định cấp quyền khi không đánh giá được rule.

Với tính năng ít rủi ro như gợi ý giao diện, có thể hiển thị giá trị mặc định an toàn. Cần xác định và kiểm thử fallback cho từng use case, không dùng một chính sách chung cho mọi biểu thức.

## 15. Resource limits ngoài timeout

### 15.1. CPU, memory và process count

Một biểu thức có thể cấp phát bộ nhớ cực lớn trong thời gian rất ngắn. Timeout 1 giây không ngăn service bị OOM trước khi đồng hồ hết.

Giải pháp bao gồm:

- **cgroups** trên Linux hoặc **Job Objects** trên Windows;
- Resource requests/limits trong container và worker quota;
- Heap/memory limits theo runtime;
- Giới hạn số tiến trình, thread và file descriptor;
- Output/result size limits;
- Queue capacity và concurrency limit;
- Rate limit theo user, tenant và loại workload.

Một tiến trình quyền thấp vẫn có thể gây DoS. Least privilege cần kết hợp **resource privilege** và **data privilege**.

### 15.2. Queue và backpressure

Nếu 1.000 request đều tạo evaluator job rồi chờ timeout, hệ thống có thể tiêu thụ hết bộ nhớ/worker slots ngay cả khi mỗi job có deadline ngắn.

Thiết kế:

~~~text
Ingress rate limit
  -> queue hữu hạn
     -> worker pool hữu hạn
        -> timeout / quota
           -> reject overload trước khi nhận thêm
~~~

Không tạo queue vô hạn hoặc spawn process không giới hạn. Có thể áp quota theo tenant để một tenant không giữ hết worker của các tenant khác.

### 15.3. Isolated worker và bí mật

Một worker bị timeout có thể đã được điều khiển trong thời gian trước đó. Vì thế worker nên:

- Chạy dưới UID/service identity ít quyền;
- Không có DB/cloud/admin credentials nếu không cần;
- Không mount secret hoặc runtime socket nhạy cảm;
- Không có network egress nếu job chỉ tính toán;
- Có filesystem read-only và scratch riêng có quota;
- Có process-group/container lifecycle rõ để dọn descendant;
- Trả kết quả qua một giao thức IPC được validate.

**Timeout ngắn không thay thế quyền tối thiểu.** Một biểu thức được cấp quyền mạng/file rộng có thể hoàn thành hành động nguy hiểm trước timeout.

## 16. Chọn mức timeout theo SLO và loại tác vụ

Không có một con số đúng cho mọi expression evaluator. Thời gian 100 ms có thể đủ cho rule arithmetic nhỏ nhưng không phù hợp một công thức phân tích dữ liệu lớn có chủ đích.

Nên xác định:

1. **Workload class:** Rule đơn giản, template render, regex search, XQuery hoặc report.
2. **SLO tổng:** Thời gian khách hàng chờ cho toàn request, không chỉ evaluator.
3. **Phân vị latency:** p50, p95, p99 trong dữ liệu và hạ tầng đại diện.
4. **Tail behavior:** GC pause, cold start, congestion, network delay.
5. **Safety margin:** Thời gian cho cleanup, serialization, ghi log, trả phản hồi.
6. **CPU/memory limits:** Những nguồn chi phí không được giải quyết bằng một đồng hồ.
7. **Failure semantics:** Timeout trả lỗi nào, có retry không, có side effect không.
8. **Tenant quotas:** Tác vụ đắt tiền không làm nghẽn tài nguyên chung.

Ví dụ phân tầng chính sách minh họa:

| Lớp tác vụ | Thiết kế ưu tiên | Kiểm soát thời gian |
| --- | --- | --- |
| Kiểm tra ngưỡng giá | Typed logic | Request deadline, rất ít CPU |
| Rule JSON 20 node | AST interpreter bounded | Step count + deadline ngắn |
| Template email server-owned | Context tối thiểu, helper pure | Render budget + output quota |
| Regex do user định nghĩa | DSL regex hạn chế hoặc engine phù hợp | Pattern budget + process limits |
| XQuery báo cáo nội bộ | Query template + bind | Query timeout riêng, limit kết quả |
| Mã người dùng tự do | Worker sandbox chuyên dụng | Hard deadline + CPU/memory + network isolation |

Không dùng các con số trong ví dụ làm mức mặc định cho production. Chúng cần được hiệu chỉnh theo profile hạ tầng, tập dữ liệu và mức độ rủi ro.

## 17. Test oracle: cần chứng minh điều gì sau timeout?

Một test timeout đáng tin phải phân biệt:

- **Caller không còn chờ**;
- **Evaluator đã nhận cancellation**;
- **Evaluator đã thực sự dừng**;
- **Worker không còn giữ tài nguyên**;
- **Không có side effect ngoài phép**;
- **Hệ thống có thể tiếp nhận request mới**.

Một HTTP 408/504 hoặc exception TimeoutError chỉ chứng minh một phần của chuỗi trên.

### 17.1. Fixture an toàn

Sử dụng một evaluator chỉ có phép cộng/trừ/nhân với các rule giả lập, không có quyền file/network, cùng dữ liệu test:

~~~json
{
  "principal": "test-user-A",
  "tenant": "tenant-A",
  "order": {
    "totalCents": 125000,
    "status": "paid"
  }
}
~~~

Tạo một worker test có thể:

- Hoàn thành ngay với giá trị hợp lệ;
- Chủ động chờ một khoảng ngắn có giới hạn;
- Giả lập không kiểm tra cancellation bằng một tác vụ cô lập;
- Trả lỗi parse hoặc vượt AST node budget;
- Phát kết quả lớn hơn quota dưới môi trường thử nghiệm.

Không cần thực thi shell thật hoặc đọc bí mật để kiểm tra hành vi timeout.

### 17.2. Ma trận kiểm thử

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| ET-01 | Rule đơn giản, dưới deadline | Kết quả chính xác |
| ET-02 | Rule vừa đúng ngưỡng thời gian | Chính sách boundary rõ, không race gây sai quyền |
| ET-03 | Rule vượt deadline | Trả lỗi có kiểm soát, không cấp quyền |
| ET-04 | AST quá nhiều node | Từ chối trước evaluation |
| ET-05 | AST quá sâu | Từ chối theo depth budget |
| ET-06 | String quá dài | Từ chối trước parser |
| ET-07 | Numeric value rất lớn | Chặn theo range/precision |
| ET-08 | Toán tử ngoài allowlist | Từ chối, không gọi eval |
| ET-09 | Function call không được phép | Từ chối dù chạy nhanh |
| ET-10 | Property path đến secret | Không có khả năng truy cập |
| ET-11 | Expression chứa syntax của runtime | Được xử lý như dữ liệu hoặc bị từ chối theo grammar |
| ET-12 | Parser chậm | Budget bao gồm compile/parse |
| ET-13 | Interpreter cooperative | Kiểm tra deadline tại checkpoint |
| ET-14 | Operation native không cooperative | Supervisor dừng/cô lập worker |
| ET-15 | HTTP request timeout | Backend không tiếp tục job vô hạn |
| ET-16 | Promise.race timeout | Test chứng minh công việc không tự bị hủy |
| ET-17 | Java Future timeout | Kiểm tra task ngừng hay còn giữ thread |
| ET-18 | Process timeout | Worker bị terminate/replaced an toàn |
| ET-19 | Worker có descendant process | Cơ chế supervisor dọn đúng process group |
| ET-20 | Worker trả kết quả muộn | Bỏ kết quả sau deadline, không áp dụng side effect |
| ET-21 | Client hủy request | Cancellation đi qua các bước cần thiết |
| ET-22 | DB/helper call chậm | Timeout phụ thuộc không vượt remaining deadline |
| ET-23 | Retry sau timeout | Không cấp lại toàn bộ ngân sách |
| ET-24 | Action đã được phát trước timeout | Không retry gây double action |
| ET-25 | Authorization rule timeout | Fail closed |
| ET-26 | Saved rule từ user | Revalidate trên consumer trước evaluation |
| ET-27 | Rule thuộc tenant B | User tenant A không dùng được context B |
| ET-28 | Biểu thức tạo output lớn | Output quota chặn trước OOM |
| ET-29 | 100 job đồng thời trong staging | Queue/concurrency limit áp dụng |
| ET-30 | Worker pool đầy | Backpressure/reject, không tạo job vô hạn |
| ET-31 | Process tiêu thụ nhiều CPU | CPU quota hạn chế tác động |
| ET-32 | Process dùng nhiều bộ nhớ | Memory limit bảo vệ host |
| ET-33 | Helper gọi network trong sandbox không cần mạng | Egress bị chặn |
| ET-34 | Worker bị kill | Không giữ credential/FD/socket nhạy cảm |
| ET-35 | Log lỗi timeout | Không lộ expression/secret/PII |
| ET-36 | Engine/runtime nâng cấp | Timeout/cancellation regression vẫn PASS |

### 17.3. Kiểm tra kết quả và side effect

Một test có thể kiểm tra:

~~~text
Input: rule hợp lệ nhưng được cấu hình chờ quá hạn
Expected response: timeout_error

Expected side effects:
  Không có record bị thay đổi
  Không có network call ngoài allowlist
  Không tạo file ngoài scratch
  Không có job tiếp tục chạy sau cleanup
  Worker slot được giải phóng
  Request tiếp theo vẫn xử lý bình thường
~~~

Đối với Java/Node in-process cancellation, một test phải quan sát **worker lifecycle** chứ không chỉ trạng thái Promise/Future.

**Các trường hợp kiểm thử tốn tài nguyên nên chạy trong môi trường cô lập, có quota và giới hạn thời gian.** Không chạy stress expression hoặc regex nặng trực tiếp lên production.

### 17.4. Property-based testing

Sinh expression từ grammar được cho phép và xác minh:

- AST được chấp nhận không có node ngoài allowlist.
- Giá trị trung gian nằm trong range.
- Tổng bước xử lý không vượt budget.
- Kết quả bằng reference evaluator thuần trên cùng input.
- Không nhận helper/path ngoài policy.
- Khi deadline đã hết, evaluator không bắt đầu bước mới.
- Mọi trường hợp bị từ chối đều không làm thay đổi dữ liệu/ quyền của tenant.

Property-based tests rất hữu ích nhưng không thay thế kiểm thử khả năng preempt native code hoặc process cleanup.

## 18. Monitoring và xử lý sự cố

### 18.1. Các chỉ số hữu ích

Theo dõi:

- **evaluation_duration_ms** theo loại expression và version;
- **compile_duration_ms**, **queue_wait_ms**, **dependency_wait_ms**;
- Tỷ lệ timeout trên tổng job;
- Số job bị terminate và số worker phải thay;
- CPU/memory peak, OOM kills và process count;
- AST node/depth/step distribution;
- Tỷ lệ rejection do schema, grammar, quota và authorization;
- Số timeout theo tenant/endpoint;
- Số late results và retry attempts;
- Lỗi cleanup hoặc worker vẫn sống sau deadline.

Nên phân biệt **timeout do tải hệ thống** với **timeout do expression phức tạp**, vì cách khắc phục khác nhau. Mọi kết luận phải dựa trên dữ liệu quan sát và cấu hình hạ tầng thực tế.

### 18.2. Logging an toàn

Log có thể ghi:

~~~json
{
  "requestId": "example-req",
  "ruleType": "pricing-rule-v2",
  "tenantScope": "authorized",
  "reason": "evaluation_timeout",
  "budgetMs": 200,
  "elapsedMs": 202,
  "astNodeCount": 37
}
~~~

Không ghi nguyên expression hoặc toàn bộ context nếu có PII, token, secret hay thông tin nhạy cảm. Khi cần forensic, dùng retention và access control riêng.

Không trả stack trace, đường dẫn sandbox, tên hàm nội bộ hoặc chi tiết evaluator cho client.

### 18.3. Cảnh báo timeout hàng loạt

Tỷ lệ timeout tăng đột biến có thể do:

- Một loại rule mới đắt tiền;
- Phiên bản engine thay đổi;
- Helper network/database chậm;
- Worker pool quá nhỏ hoặc queue bị đầy;
- Regex input gây backtracking;
- Một tenant gửi quá nhiều job;
- Lỗi cleanup giữ lại các process cũ.

Các response hợp lệ như 408/504 không phải bằng chứng hệ thống đã dừng tiêu hao tài nguyên. Cần xem worker liveness, CPU và pool occupancy.

## 19. Những sai lầm thường gặp

### “Đặt 200 ms là hết nguy cơ expression injection”

Không đúng. Một expression có quyền gọi API nhạy cảm có thể hành động rất nhanh. Phòng injection bằng grammar/AST, biến được bind và context tối thiểu; timeout chỉ giảm ảnh hưởng về thời gian.

### “Promise.race tạo hard timeout cho eval trong JavaScript”

Không. Promise.race không hủy tác vụ thua cuộc; nếu JavaScript đồng bộ chặn event loop thì timer callback cũng không thể chạy đúng lúc.

### “Future.get(timeout) đã giết thread Java”

Không. Nó chỉ ngừng chờ; cancel(true) yêu cầu interruption và phụ thuộc code hợp tác. Task không hợp tác có thể vẫn giữ thread.

### “Kiểm tra deadline sau mỗi node là đủ với mọi ngôn ngữ”

Không. Một node có thể gọi regex backtracking, native function hoặc IO không hợp tác. Cần hạn chế loại operation và có process-level isolation khi cần.

### “Kết thúc child process là mọi tác động đã rollback”

Không. File write, HTTP request và DB transaction có thể đã xảy ra. Cần tách pure evaluation khỏi action, dùng idempotency và rollback/reconciliation phù hợp.

### “Một timeout cho mỗi dependency là đủ”

Không. Các bước cộng dồn có thể vượt SLO, nhất là khi retry. Cần overall deadline, truyền remaining budget và margin cho cleanup.

### “Timeout ở gateway khiến backend không chạy nữa”

Không nhất thiết. Gateway trả lỗi không tự chấm dứt worker hoặc cancel DB query. Cần propagation và supervisor.

### “Giới hạn số AST node là không cần timeout”

Không. Một node có thể có chi phí lớn, còn parser/native function có thể treo. AST budget và time/resource budget bổ sung cho nhau.

### “Process riêng luôn là sandbox hoàn chỉnh”

Không. Child có thể kế thừa UID, secrets, FD, network và filesystem. Cần least privilege, isolation và OS quotas phù hợp.

### “Timeout rồi retry với worker quyền cao hơn cho chắc”

Nguy hiểm. Việc fallback có thể phá policy và tạo double side effect. Lỗi timeout nên được xử lý như lỗi/quota exhaustion, không như lý do nâng quyền.

### “Nếu rule dùng để cấp quyền bị timeout thì mặc định true”

Sai đối với security-sensitive decision. Khi không đánh giá được, fail closed hoặc trả trạng thái không quyết định theo policy, không tự cấp quyền.

### “Kết quả trễ đến sau timeout vẫn có thể dùng”

Không nên áp dụng kết quả trễ vào state hoặc action khi request/job đã hết deadline nếu không có policy đối soát riêng. Cần request/job ID và trạng thái để loại bỏ stale result hoặc xử lý idempotent.

## 20. Checklist review triển khai Expression timeout

- [ ] Đã xác định expression source, engine, grammar, context và capability thực tế.
- [ ] Không chuyển input chưa tin cậy trực tiếp vào generic eval/exec/Function.
- [ ] Ưu tiên typed operation hoặc AST/DSL với field/operator/function allowlist.
- [ ] Có giới hạn input size, AST node count/depth, step count và numeric/collection range.
- [ ] Timeout bao gồm cả parse/compile/evaluate, không chỉ đợi network response.
- [ ] Dùng monotonic clock để đo khoảng thời gian trong cùng runtime.
- [ ] Có overall deadline và remaining budget, không reset khi retry.
- [ ] Đã phân biệt timeout chờ kết quả với cancellation thật sự.
- [ ] Với cooperative evaluator, mỗi operation được cho phép đều có chi phí giới hạn.
- [ ] Với native/CPU-bound/untrusted code, đã xét dedicated worker process.
- [ ] Có process group/supervisor để dọn child và descendant khi timeout.
- [ ] Có CPU/memory/process/output limits; queue và concurrency được giới hạn.
- [ ] Worker không có secret, network, filesystem hoặc service credential ngoài nhu cầu.
- [ ] Không expose helper có side effect hay dynamic evaluation ngoài policy.
- [ ] Có timeout riêng cho DB/network/helper và truyền cancellation khi API hỗ trợ.
- [ ] Timeout trong authorization/security policy được xử lý fail closed.
- [ ] Side effect được tách khỏi pure evaluation, có transaction/idempotency khi cần.
- [ ] Không tự retry bằng quyền cao hơn hoặc kéo dài timeout vô hạn.
- [ ] Context/cache/result giữa tenant được cô lập, late results không bị áp sai.
- [ ] Regression test đo worker lifecycle và side effects, không chỉ HTTP status.
- [ ] Có metrics về latency, timeout, node/depth, CPU, OOM, queue, cleanup failure.
- [ ] Error/log không làm lộ expression, secrets hoặc nội dung cá nhân.
- [ ] Giới hạn được đo đạc và điều chỉnh trên đúng engine/runtime/hạ tầng.

## 21. Câu hỏi tự đánh giá

**Câu 1.** Tại sao một expression chạy 10 ms vẫn có thể nguy hiểm dù timeout là 200 ms?

**Trả lời:** Vì expression injection có thể gây đọc secret, gọi hàm có side effect hoặc thay đổi logic trong thời gian rất ngắn. Timeout không hạn chế capability; phải dùng AST/DSL allowlist, context tối thiểu và authorization.

**Câu 2.** So sánh **Future.get(timeout)** với việc kết thúc một worker process riêng.

**Trả lời:** Future.get chỉ giới hạn thời gian caller chờ. cancel(true) yêu cầu interruption nhưng task có thể không hợp tác. Kết thúc process riêng cho phép OS dừng process đó mạnh hơn, nhưng vẫn cần dọn descendants, tài nguyên và xử lý side effects.

**Câu 3.** Vì sao không thể coi Promise.race với timer là hard timeout cho JavaScript đồng bộ?

**Trả lời:** Timer cần event loop được chạy. Code đồng bộ CPU-bound có thể chiếm event loop, khiến callback timeout không được gọi đúng hạn; Promise.race cũng không hủy tác vụ còn lại.

**Câu 4.** Nếu engine chỉ cho phép một node regexMatch, có cần resource budget không?

**Trả lời:** Có. Chi phí một regex match có thể rất lớn tùy pattern, input và engine. Cần hạn chế grammar/length, dùng engine phù hợp, time/CPU budget và isolation nếu cần.

**Câu 5.** Vì sao overall deadline tốt hơn việc đặt mỗi bước trong pipeline một timeout cố định?

**Trả lời:** Timeout riêng có thể cộng dồn và bị reset khi retry. Overall deadline giúp các bước dùng phần ngân sách còn lại, tránh vượt giới hạn tổng và chừa thời gian cleanup.

**Câu 6.** Một worker bị kill sau 500 ms nhưng đã gửi HTTP request thay đổi dữ liệu lúc 100 ms. Kill có hoàn tác thay đổi không?

**Trả lời:** Không. Timeout/kill không tự rollback side effect. Cần tách pure evaluation khỏi hành động, authorization độc lập, idempotency, transaction hoặc reconciliation.

**Câu 7.** Khi một rule quyết định quyền bị timeout, nên trả true để tránh ảnh hưởng trải nghiệm người dùng không?

**Trả lời:** Không. Với security-sensitive decision, không thể cấp quyền khi chưa đánh giá được. Nên fail closed hoặc trả trạng thái không quyết định theo chính sách.

**Câu 8.** AST step count có thay thế được timeout không?

**Trả lời:** Không hoàn toàn. Một operation có thể chạy rất lâu hoặc không hợp tác. Step count tốt cho interpreter với primitive operations bị giới hạn, còn timeout và process/OS quota giúp kiểm soát các nguồn chi phí khác.

**Câu 9.** Tại sao một child process riêng vẫn không đủ để chạy expression tùy ý từ user?

**Trả lời:** Child có thể kế thừa UID/GID, secret, socket, filesystem và quyền mạng. Process isolation cần đi cùng least privilege, credential minimization, resource quotas và output validation.

**Câu 10.** Một rule được lưu bằng SQL prepared statement rồi worker chạy lại nhiều ngày sau. Cần kiểm tra gì trước evaluation?

**Trả lời:** Cần revalidate schema/AST, owner/tenant, policy/version, giới hạn độ phức tạp, deadline và context quyền tại thời điểm chạy. Lưu an toàn không khiến expression trở thành trusted code.

**Câu 11.** Tại sao cùng một timeout có thể hiệu quả với một rule arithmetic nhưng không hiệu quả với template gọi network helper?

**Trả lời:** Arithmetic bounded dễ kiểm tra checkpoint và kết thúc nhanh, còn network helper có thể chờ ngoài evaluator và không hỗ trợ cancellation. Cần timeout riêng cho dependency, propagation và giới hạn khả năng helper.

**Câu 12.** Sau khi request trả TimeoutError, những bằng chứng nào còn cần để kết luận hệ thống đã xử lý an toàn?

**Trả lời:** Xác minh evaluator dừng hoặc cô lập, worker slot được giải phóng, không có descendant còn chạy, không có side effect ngoài phép, late result bị bỏ và tài nguyên CPU/memory không tiếp tục bị tiêu hao.

## Kết luận

**Expression timeout là một lớp giới hạn tài nguyên và thời gian, không phải biện pháp trực tiếp ngăn expression injection.** Phòng vệ đúng bắt đầu từ việc **không chuyển dữ liệu chưa tin cậy thành mã**, ưu tiên typed logic hoặc DSL/AST với grammar và capability allowlist, rồi bổ sung **độ phức tạp có giới hạn, monotonic deadline, cancellation được kiểm chứng, worker cô lập và OS resource quotas**.

Đặc biệt, cần nhớ rằng **hết thời gian chờ của caller không đồng nghĩa công việc đã dừng**, còn việc kill process **không tự hoàn tác side effect**. Hệ thống an toàn phải truyền ngân sách thời gian qua các tầng, fail closed cho quyết định quyền, giới hạn retry, theo dõi late jobs và kiểm thử cả tác vụ thực thi lẫn dữ liệu/quyền mà chúng có thể ảnh hưởng.
