# Làm quen truy vấn cấu trúc và truy vấn luồng dữ liệu

## Mục tiêu bài học

Một ứng dụng Java có thể chứa lời gọi **Runtime.exec(...)**, một câu SQL ghép chuỗi hoặc một điểm hiển thị HTML từ dữ liệu ngoài. Với SAST, người học thường bắt đầu từ câu hỏi: **mã nguồn có sử dụng một cấu trúc nhạy cảm hay không?** Khi kỹ năng nâng lên, câu hỏi quan trọng hơn là: **dữ liệu không đáng tin đến từ đâu, đi qua những hàm nào, có được kiểm soát đúng cách trước khi đi tới điểm nhạy cảm không?**

**CodeQL** hỗ trợ cả hai hướng. Truy vấn **cấu trúc (structural/AST query)** tìm thực thể và quan hệ trong chương trình: phương thức, lời gọi, biểu thức, kiểu hoặc phép gán. Truy vấn **luồng dữ liệu (dataflow query)** nghiên cứu khả năng giá trị lan truyền từ **source** đến **sink**; tùy mô hình, nó có thể phân tích bên trong một hàm hoặc qua nhiều phương thức, file và thư viện. **Taint tracking** mở rộng tư duy này cho dữ liệu bị ảnh hưởng dù có biến đổi về mặt giá trị.

Bài thuộc chương **SAST với CodeQL** của module **DEVSECOPS_SAST_DAST**. Theo mục tiêu module, chúng ta phân biệt SAST với DAST, chọn kỹ thuật phù hợp, thực hành đọc, xác minh và triage cảnh báo sai, đưa các phép kiểm tra vào CI/CD bằng **Semgrep, CodeQL và OWASP ZAP**. Nội dung tập trung vào **cách đọc, viết, chạy thử và giải thích truy vấn CodeQL sơ cấp**, chưa phải chứng nhận rule đã phát hiện được mọi kiểu lỗ hổng trong sản phẩm.

Sau bài này, bạn có thể:

- Giải thích vai trò của **CodeQL database**, bộ trích xuất ngôn ngữ, thư viện mô hình chương trình và truy vấn QL.
- Viết/trình bày một **structural query** tìm lời gọi phương thức Java bằng AST và hiểu giới hạn của nó.
- Phân biệt **local dataflow, global dataflow, taint tracking** và **path query**.
- Thiết kế source, sink, barrier/sanitizer models và tránh các kết luận vượt quá bằng chứng tĩnh.
- Hiểu đường dataflow từ HTTP request tới một API thực thi lệnh; nhận diện trường hợp an toàn và false positive.
- Đọc metadata query, vị trí finding, path trace và file SARIF mà không nhầm với log runtime.
- Chuẩn bị database, chạy query, dùng test fixture, so kết quả khi thay engine/query pack và tích hợp vào CI/CD.
- Xây dựng ma trận kiểm thử, triage coverage và quyết định khi nên bổ sung Semgrep hoặc DAST.

## 1. CodeQL nhìn chương trình như một tập thực thể có thể truy vấn

Trong CodeQL, người viết đặt câu hỏi với mã chương trình thông qua **ngôn ngữ QL** và các thư viện mô hình hóa cú pháp/ngữ nghĩa theo từng ngôn ngữ. Cách hình dung hữu ích:

~~~mermaid
flowchart LR
    A["Source code + build context"] --> B["CodeQL extractor"]
    B --> C["CodeQL database"]
    D["QL query + language libraries"] --> E["Query engine"]
    C --> E
    E --> F["Result locations / dataflow paths"]
    F --> G["SARIF / review / quality gate"]
~~~

**Database** ở đây không phải cơ sở dữ liệu nghiệp vụ (PostgreSQL, MySQL) mà là **biểu diễn chương trình được CodeQL tạo để phân tích**. Bộ trích xuất có thể cần build command, dependency, thông tin ngôn ngữ và cấu hình đúng; cách tạo database phụ thuộc ngôn ngữ và mode của CLI/workflow.

Ví dụ với Java, CodeQL có thể mô hình:

- **Class, interface, method, constructor, field**.
- **Expression**, ví dụ lời gọi phương thức, literal, biến, phép nối chuỗi.
- **Type relation**, ví dụ một lời gọi trỏ tới phương thức thuộc kiểu nào.
- **Control-flow/dataflow nodes** và các quan hệ dòng dữ liệu khi dùng đúng thư viện.

Một truy vấn QL dùng các quan hệ này để tạo **tập kết quả**. Nó không cần chạy ứng dụng hay gọi một endpoint HTTP.

### Điều CodeQL có thể và không thể quan sát

| Có thể phân tích qua mô hình tĩnh | Không thể tự suy ra chỉ từ mã |
| --- | --- |
| Các lời gọi API, source/sink và nhiều đường truyền dữ liệu | Một request thật đã đến server ở production |
| Cấu trúc lớp/phương thức/biểu thức | Một role cụ thể được cấp quyền tại runtime |
| Một số control flow, thư viện và framework được hỗ trợ | Gateway/WAF/egress đã chặn hành vi ở bản deploy |
| Những vị trí code cần review và cách dữ liệu có thể tới sink | Exploit chắc chắn thành công, dữ liệu khách hàng thật bị lộ |

Vì vậy CodeQL là **SAST**, còn **ZAP** là **DAST** quan sát ứng dụng chạy; hai loại evidence bổ sung nhau.

## 2. Hai câu hỏi bảo mật dẫn tới hai kiểu truy vấn

Đặt một đoạn Java:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import java.io.IOException;

class DiagnosticsController {
    void run(HttpServletRequest request) throws IOException {
        String cmd = request.getParameter("cmd");
        Runtime.getRuntime().exec(cmd);
    }
}
~~~

Đây là **mã cố ý không an toàn để học SAST**. Đừng đưa vào hệ thống thật hoặc triển khai endpoint chạy shell. Không cần payload thử tấn công để phân tích điều kiện bảo mật.

Hai câu hỏi:

1. **Structural:** Có bao nhiêu lời gọi tới phương thức tên **exec**, hoặc cụ thể là phương thức **java.lang.Runtime.exec**?
2. **Dataflow:** Có đường dữ liệu từ **request.getParameter(...)** tới **đối số đầu tiên của Runtime.exec(...)** không?

Đoạn mã an toàn hơn, nếu nghiệp vụ chỉ cho phép một số tác vụ cố định, có thể **không cho client chọn lệnh**:

~~~java
class ApprovedTaskRunner {
    void executeApprovedTask(String taskId) {
        if (!"refresh-cache".equals(taskId)) {
            throw new IllegalArgumentException("Unsupported task");
        }
        // Thực thi logic nội bộ cho một tác vụ đã định nghĩa,
        // không chuyển taskId thành chuỗi shell command.
        refreshCacheSafely();
    }

    void refreshCacheSafely() {
        // Implementation do server kiểm soát.
    }
}
~~~

Không nên sửa chỉ bằng **lọc vài ký tự đặc biệt** trong cmd rồi vẫn cho người dùng quyết định lệnh. Mục tiêu là chuyển từ **lệnh tùy ý** sang **nghiệp vụ có tên được phê duyệt**.

### Bảng quyết định truy vấn

| Câu hỏi | Loại truy vấn | Cần model source? | Phải theo đường truyền dữ liệu? |
| --- | --- | --- | --- |
| Tìm một lời gọi API bị cấm ở source | Cấu trúc/AST | Không | Không |
| Tìm phương thức có annotation nhạy cảm | Cấu trúc/AST | Không | Không |
| Xem giá trị từ một biểu thức đi tới sink trong cùng hàm | Local dataflow | Có | Có, trong phạm vi cục bộ |
| Tìm HTTP request value đi qua nhiều helper tới SQL/command sink | Global dataflow/taint | Có | Có, theo mô hình liên hàm |
| Hiển thị source → step → sink trong finding | Path query | Có | Có và tạo đường đi |

## 3. Bộ khung một truy vấn QL

Một truy vấn CodeQL có thể dùng cấu trúc:

~~~ql
/**
 * @name Review calls named exec
 * @description Find method calls with name exec for manual review.
 * @kind problem
 * @problem.severity warning
 * @id java/example/review-exec-name
 */

import java

from MethodAccess call
where call.getMethod().hasName("exec")
select call, "Review this exec() invocation and its context."
~~~

Đây là **ví dụ nhập môn QL cho Java**; cần kiểm tra API thư viện, query metadata, compilation và output trên **CodeQL CLI/query pack version thực tế**. Nó chỉ nhìn **tên phương thức**; những lớp không liên quan vẫn có thể có phương thức tên exec.

Giải thích từng phần:

| Thành phần | Vai trò |
| --- | --- |
| **Metadata comment** | Tên, mô tả, loại query, severity và rule ID cho code scanning |
| **import java** | Nhập thư viện QL cho Java, cung cấp các lớp/quan hệ |
| **from MethodAccess call** | Khai báo biến kết quả kiểu lời gọi phương thức |
| **where ...** | Điều kiện lọc — ở đây tên phương thức là exec |
| **select call, "..."** | Chọn vị trí/lời nhắn xuất hiện trong kết quả |

**QL không phải SQL truy vấn dữ liệu nghiệp vụ.** Dù có **from/where/select** quen thuộc, đây là ngôn ngữ truy vấn trên **mô hình chương trình** với type, predicate, class và các thư viện dữ liệu riêng.

### 3.1. Tập kết quả là gì?

Nếu repository có:

~~~java
class Example {
    void a() { new JobExecutor().exec(); }
    void b() throws Exception { Runtime.getRuntime().exec("echo demo"); }
}
~~~

truy vấn **chỉ lọc tên exec** có thể báo cả hai lời gọi nếu được trích xuất và giải quyết method đúng. Nó **không tự chứng minh cả hai đều là OS command execution**.

### 3.2. Khi nào query không tạo finding?

- Code không chứa đúng cấu trúc mà query tìm.
- File không nằm trong database được trích xuất.
- Phương thức tên khác hoặc thông qua wrapper/alias khác.
- Query chưa được thực thi vì lỗi compile/database/timeout.
- API/class model hoặc bản framework khác kỳ vọng.

**Một danh sách rỗng chỉ là kết quả có ý nghĩa khi database/query/coverage được xác minh hoàn tất.**

## 4. Truy vấn cấu trúc: từ tên phương thức tới đúng API

Query mục 3 có **false positives theo tên**. Hãy bổ sung điều kiện về **kiểu khai báo phương thức**:

~~~ql
/**
 * @name Review Runtime exec calls
 * @description Find direct calls to java.lang.Runtime.exec.
 * @kind problem
 * @problem.severity warning
 * @precision medium
 * @id java/example/runtime-exec
 */

import java

from MethodAccess call, Method method
where
  method = call.getMethod() and
  method.hasName("exec") and
  method.getDeclaringType().hasQualifiedName("java.lang", "Runtime")
select call, "Review OS command execution and its inputs."
~~~

Truy vấn này **minh họa cách ghép điều kiện AST/type**; phương thức/trường của thư viện QL có thể khác ở bản CodeQL đang dùng nên cần compile và chạy thử trước khi đưa vào rule pack production.

### Vì sao thêm kiểu quan trọng?

~~~java
class JobExecutor {
    void exec() {
        // Một method nghiệp vụ bình thường.
    }
}

class TaskRunner {
    void a() { new JobExecutor().exec(); }

    void b() throws Exception {
        Runtime.getRuntime().exec("echo demo");
    }
}
~~~

Kỳ vọng theo hợp đồng **“tìm direct Runtime.exec calls”**:

- **b()** là positive.
- **a()** là negative vì **JobExecutor.exec** không phải **Runtime.exec**.

Tuy nhiên, nếu JobExecutor.exec **bên trong** lại gọi Runtime.exec, mục tiêu code review có thể cần phân tích đến **body của wrapper** hoặc dataflow liên hàm. Một structural rule nhắm API trực tiếp **không mặc nhiên cho biết caller gián tiếp**.

### 4.1. Khi muốn kiểm tra method signature

Một API có thể overload nhiều biến thể; đôi khi cần biết:

- Tên phương thức.
- Class/qualified name khai báo phương thức.
- Số lượng/kiểu tham số.
- Receiver có thể được resolve đến kiểu nào.
- Method có overload kế thừa, wrapper hoặc dynamic dispatch không.

Không kiểm tra chỉ bằng **substring trong source text**. Phương thức cùng tên ở lớp khác có ngữ nghĩa khác; overload hoặc import có thể dẫn tới những lời gọi khác nhau.

### 4.2. Khi muốn giảm false positives

| Loại câu trả lời | Query đơn giản | Query tinh chỉnh |
| --- | --- | --- |
| Có method tên exec? | Tìm theo name | Có thể báo API ngoài ý định |
| Có direct Runtime.exec? | Lọc declaring type | Hẹp hơn theo API nhạy cảm |
| Có user input tới đối số command? | Không trả lời được | Cần dataflow/taint và source/sink |
| Có OS command thực sự chạy khi request được gửi? | Không trả lời được | Cần runtime/integration evidence phù hợp |

**Đừng tinh chỉnh đến mức bỏ sót trường hợp cần bắt.** Nếu hợp đồng là “mọi API thực thi command”, chỉ nhắm Runtime.exec sẽ bỏ ProcessBuilder, wrapper/nền tảng khác. Hãy viết nhiều rule/query hoặc models phù hợp và kiểm thử.

## 5. Khái niệm QL cần biết trước khi đọc query dài

| Khái niệm | Ý nghĩa | Ví dụ từ bài |
| --- | --- | --- |
| **Type/class** | Loại thực thể mô hình hóa chương trình | MethodAccess, Method, Expr |
| **Variable** | Biến duyệt các phần tử thuộc type | call, method |
| **Predicate** | Điều kiện hoặc quan hệ trả kết quả/boolean | getMethod(), hasName(...) |
| **Conjunction** | Nhiều điều kiện phải cùng đúng | and |
| **Disjunction** | Một trong các điều kiện có thể đúng | or |
| **Exists** | Ràng buộc bằng việc tồn tại một phần tử | exists(MethodAccess c \| ...) |
| **Select** | Dữ liệu/vị trí được xuất ra từ query | select call, "..." |
| **Query metadata** | Thông tin nhận diện quy tắc | @id, @kind, @name |
| **Module** | Thành phần/khai báo cấu hình dùng trong thư viện dataflow | DataFlow::ConfigSig |

### Ví dụ QL với exists

~~~ql
import java

from Method m
where
  m.hasName("run") and
  exists(MethodAccess call |
    call.getMethod() = m
  )
select m, "This run() method is called somewhere in the database."
~~~

Ý tưởng: tìm phương thức tên run **có lời gọi tĩnh giải quyết được**. Đây **không** phải query bảo mật hoàn chỉnh và không chứng minh method reachable từ request. **CodeQL QL select** cho phép trả một location và message; chất lượng security finding phụ thuộc điều kiện và metadata.

### Lưu ý về ngôn ngữ

Các lớp **MethodAccess/Method/Expr** trong ví dụ dùng thư viện **Java QL**. Query cho JavaScript/TypeScript, Python, C#, Go hoặc các ngôn ngữ khác có class/library và semantics riêng. Không copy nguyên import/lớp Java sang QL cho Python rồi mong hoạt động.

## 6. Giới hạn của truy vấn cấu trúc

Một structural query có thể rất có ích để:

- Tìm API bị cấm hoặc không khuyến nghị.
- Xác định lời gọi chưa được di chuyển khi nâng cấp thư viện.
- Tìm annotation hoặc kiểu cấu hình nhạy cảm.
- Phát hiện pattern thiếu guard rõ ràng ở một đoạn source.
- Lọc candidates để AppSec/developer review nhanh.

Nhưng nó khó trả lời:

1. Giá trị đối số đến từ **request** hay **hằng do server chọn**?
2. Input qua bao nhiêu hàm trung gian?
3. Query SQL có **parameter binding** hay ghép chuỗi động?
4. Sanitize/validation áp dụng ở đúng chỗ và đúng loại sink?
5. Đường đi có thực sự bị chặn trong phiên bản deploy?

Đó là lý do CodeQL có thêm các **dataflow/taint libraries**. Chuyển sang dataflow không làm mọi câu trả lời tự nhiên đúng hơn: cần **source/sink models**, phạm vi phân tích và kiểm thử.

## 7. Dataflow: dữ liệu di chuyển từ đâu tới đâu?

Xem ví dụ:

~~~java
String requestValue = request.getParameter("cmd");
String copy = requestValue;
String modified = copy.trim();
Runtime.getRuntime().exec(modified);
~~~

Đường dữ liệu khả dĩ:

~~~mermaid
flowchart LR
    A["request.getParameter(...)"] --> B["requestValue"]
    B --> C["copy"]
    C --> D["trim()"]
    D --> E["Runtime.exec(argument)"]
~~~

Ở đây cần phân biệt:

- **Source:** điểm nhận dữ liệu có thể bị ảnh hưởng bởi bên ngoài.
- **Propagation:** phép gán, return, argument/parameter, một số phép biến đổi.
- **Sink:** nơi việc dữ liệu không tin cậy có thể dẫn tới tác động nguy hiểm.
- **Barrier/sanitizer:** kiểm soát chứng minh dòng dữ liệu **không còn nguy hiểm với sink cụ thể**.

Tuy nhiên, cần tách hai quan hệ:

### 7.1. Value-preserving dataflow

Theo mô hình luồng **giá trị**, một biến được gán trực tiếp từ biến khác có thể mang **cùng giá trị**. Một thao tác thay đổi chuỗi (ví dụ **trim()**) có thể làm **giá trị không còn giống hệt**, dù vẫn chịu ảnh hưởng của user input.

### 7.2. Taint tracking

**Taint** dùng để mô hình **ảnh hưởng của input không đáng tin**. Khi user input đi qua phép biến đổi như nối chuỗi, cắt chuỗi hoặc format, kết quả có thể vẫn bị xem là **tainted**, cho dù không phải cùng giá trị nguyên bản. Không phải mọi phép biến đổi đều được engine/model tự động hỗ trợ.

| Code | Luồng giá trị | Ý nghĩa taint |
| --- | --- | --- |
| b = a | Có thể cùng giá trị | Ảnh hưởng của a truyền sang b |
| b = a.trim() | Chuỗi có thể đổi | b vẫn có thể bị ảnh hưởng bởi a |
| b = "prefix-" + a | Giá trị khác | b phụ thuộc a |
| b = constant | Không phụ thuộc a | Thường không có flow từ a |
| b = strongValidatedMapping(a) | Tùy implementation | Chỉ là barrier nếu policy thực sự đúng |

**Lưu ý:** Taint analysis có thể **overapproximate**: mô hình nói “dữ liệu có thể chảy” không nhất thiết chứng minh có đường runtime được kích hoạt. Và nếu mô hình thư viện thiếu, có thể tạo **false negatives**.

## 8. Local dataflow: bắt đầu trong một hàm

**Local dataflow** tìm quan hệ dòng dữ liệu bên trong phạm vi cục bộ được mô hình hóa, thường phù hợp khi source và sink thuộc cùng callable và không cần theo qua những method calls tùy ý. Nó dễ bắt đầu hơn và thường ít tốn kém hơn phân tích global.

Giả sử:

~~~java
class DemoController {
    void a(jakarta.servlet.http.HttpServletRequest req) throws Exception {
        String input = req.getParameter("cmd");
        String alias = input;
        Runtime.getRuntime().exec(alias);
    }

    void b() throws Exception {
        Runtime.getRuntime().exec("echo fixed");
    }
}
~~~

Một query local **mang tính định hướng cho người mới**:

~~~ql
/**
 * @name Local request value to exec
 * @description Explore local dataflow from getParameter to exec.
 * @kind problem
 * @problem.severity warning
 * @id java/example/local-request-to-exec
 */

import java
import semmle.code.java.dataflow.DataFlow

from MethodAccess getParam, MethodAccess execCall,
     DataFlow::Node source, DataFlow::Node sink
where
  getParam.getMethod().hasName("getParameter") and
  execCall.getMethod().hasName("exec") and
  source.asExpr() = getParam and
  sink.asExpr() = execCall.getArgument(0) and
  DataFlow::localFlow(source, sink)
select execCall, "A value from getParameter() may reach exec() locally."
~~~

Điểm cần hiểu:

- **source.asExpr()** liên kết node dataflow với biểu thức lời gọi **getParameter()**.
- **sink.asExpr()** liên kết node sink với biểu thức **đối số thứ nhất** của lời gọi exec.
- **DataFlow::localFlow(source, sink)** hỏi có quan hệ dòng dữ liệu local theo mô hình hay không.
- Điều kiện **chỉ xét tên phương thức** là quá rộng cho một rule sản xuất: nhiều API khác cũng có tên getParameter/exec. Cần siết kiểu khai báo/method receiver và model thư viện.
- Vì đây là **value-preserving local flow**, không nên kết luận nó bao phủ mọi biến đổi chuỗi hoặc đường đi qua các method khác.

**Đây là query học tập:** khi dùng trên CodeQL phiên bản cụ thể, phải compile và test; API mô hình Java và query library có thể thay đổi theo version. Không gắn nhãn “đã phát hiện mọi command injection” cho câu hỏi local đơn giản này.

### Ví dụ phân biệt structural với local flow

| Đoạn code | Structural Runtime.exec | Local request-to-exec |
| --- | --- | --- |
| exec("echo fixed") | Có thể báo theo contract cấm API | Không báo nếu không có source |
| input=req.getParameter(...); exec(input) cùng hàm | Báo | Có thể báo theo model |
| input=req.getParameter(...); exec(input.trim()) | Báo | Value-preserving flow có thể không thấy, cần taint |
| input đọc ở Controller rồi đi qua Service khác | Báo ở sink | Có thể thiếu liên hàm |
| input=req.getParameter(...); log(input) | Không có Runtime.exec | Không có exec sink |

**Một query “không báo” chỉ là một kết quả trong mô hình và phạm vi của nó.** Nếu source ở hàm khác hoặc đi qua phép biến đổi, cần đánh giá tiếp.

## 9. Global dataflow: xem dòng dữ liệu xuyên callable

Global dataflow mở rộng khả năng theo đường dữ liệu **qua các phương thức và mô hình thư viện được hỗ trợ**. Ví dụ ba lớp:

~~~java
class HttpController {
    private final CommandService service;

    HttpController(CommandService service) {
        this.service = service;
    }

    void submit(jakarta.servlet.http.HttpServletRequest request) throws Exception {
        String name = request.getParameter("cmd");
        service.handle(name);
    }
}

class CommandService {
    private final Runner runner;

    CommandService(Runner runner) {
        this.runner = runner;
    }

    void handle(String input) throws Exception {
        runner.run(input.trim());
    }
}

class Runner {
    void run(String command) throws Exception {
        Runtime.getRuntime().exec(command);
    }
}
~~~

Đây là **mã không an toàn để học**, không sử dụng trong ứng dụng thật. Nếu mô hình dataflow hiểu lời gọi giữa các method và phép trim, đường có thể được mô tả:

~~~mermaid
flowchart LR
    A["HTTP getParameter"] --> B["HttpController.submit"]
    B --> C["CommandService.handle"]
    C --> D["trim()"]
    D --> E["Runner.run"]
    E --> F["Runtime.exec(command)"]
~~~

Global analysis **không có nghĩa vô hạn hoặc bao phủ mọi trường hợp**. Độ chính xác phụ thuộc:

- Database đã trích xuất đủ những module/file có liên quan.
- Call graph và dynamic dispatch được mô hình hóa đến mức nào.
- Framework/library models có mặt và chính xác không.
- Query chọn **value-preserving dataflow** hay **taint tracking**.
- Có barrier được đặt đúng không; có reflection/native/external code không.
- Timeout/nguồn lực và query performance.

### Local, global và taint là hai chiều khác nhau

Một lỗi diễn giải thường gặp là xem **global** đồng nghĩa **taint**. Thực tế có hai câu hỏi:

1. **Phạm vi:** local hay global (có qua nhiều callable không)?
2. **Quan hệ flow:** giá trị bảo toàn hay dữ liệu bị ảnh hưởng/taint?

| | Value-preserving | Taint tracking |
| --- | --- | --- |
| **Local** | Phù hợp với phép gán/giá trị trong hàm | Có thể theo một số phép biến đổi trong hàm |
| **Global** | Theo giá trị qua nhiều hàm theo mô hình | Theo ảnh hưởng của input qua nhiều hàm và phép biến đổi |

Không phải mọi tính năng có cùng mức hỗ trợ trên mọi ngôn ngữ, phiên bản hoặc edition. Lựa chọn theo **kiểu lỗ hổng** và kiểm thử rule.

## 10. Taint tracking hiện đại: cấu hình source và sink

Với câu hỏi “request input có thể ảnh hưởng tới argument của Runtime.exec hay không?”, **TaintTracking** thường hợp lý hơn local value-preserving flow. Hình thức hiện đại của các thư viện CodeQL cho nhiều ngôn ngữ dùng cấu hình kiểu **ConfigSig** cùng module phân tích.

### 10.1. Một path query minh họa, tương đối đầy đủ

~~~ql
/**
 * @name HTTP input may reach Runtime exec
 * @description Track potential flows from getParameter to Runtime.exec.
 * @kind path-problem
 * @problem.severity warning
 * @precision medium
 * @id java/example/request-to-runtime-exec
 */

import java
import semmle.code.java.dataflow.DataFlow
import semmle.code.java.dataflow.TaintTracking

module RequestToExecConfig implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node source) {
    exists(MethodAccess getParam |
      getParam.getMethod().hasName("getParameter") and
      source.asExpr() = getParam
    )
  }

  predicate isSink(DataFlow::Node sink) {
    exists(MethodAccess execCall |
      execCall.getMethod().hasName("exec") and
      execCall.getMethod().getDeclaringType()
        .hasQualifiedName("java.lang", "Runtime") and
      sink.asExpr() = execCall.getArgument(0)
    )
  }
}

module RequestToExecFlow =
  TaintTracking::Global<RequestToExecConfig>;

import RequestToExecFlow::PathGraph

from RequestToExecFlow::PathNode source,
     RequestToExecFlow::PathNode sink
where RequestToExecFlow::flowPath(source, sink)
select
  sink.getNode(), source, sink,
  "Data influenced by an HTTP parameter may reach a command argument."
~~~

**Phạm vi và độ tin cậy:** đây là **mẫu học cách cấu trúc query theo API Java CodeQL hiện đại**, chưa được biên dịch/chạy trên một version cụ thể trong bài này. Tên các API QL, kiểu phương thức và cấu trúc module cần được xác nhận bằng việc **compile/query test trên CodeQL CLI và language library đã pin**. Rule hiện tại **cố ý tìm getParameter theo tên quá rộng**, có thể match method không thuộc HTTP request; chưa bao phủ tất cả kiểu nhận input hoặc OS command APIs. Không dùng ngay làm blocking rule production.

### 10.2. Vai trò của các thành phần

| Thành phần | Chức năng |
| --- | --- |
| **DataFlow::ConfigSig** | Giao diện định nghĩa source, sink và các điều kiện theo mô hình |
| **isSource** | Chọn node do input không tin cậy tạo ra |
| **isSink** | Chọn node biểu thức đối số command ở API nhạy cảm |
| **TaintTracking::Global** | Phân tích dòng ảnh hưởng dữ liệu qua phạm vi toàn cục được mô hình hóa |
| **PathGraph** | Cung cấp quan hệ để hiển thị đường dataflow trong path query |
| **PathNode** | Node trên đường dẫn mô hình hóa cho source/sink |
| **flowPath(source, sink)** | Yêu cầu một đường flow theo model từ source tới sink |
| **select sink.getNode(), source, sink, message** | Cột cho primary location, source path node, sink path node và mô tả |

Điểm quan trọng: **source là node biểu thức trả về của getParameter**, không phải bản thân token string trong HTTP request thực tế; **sink là đối số exec**, không phải một shell process đã được quan sát. Đây là đường **tĩnh**.

### 10.3. Cách đọc output path query

Một kết quả **minh họa**, không phải output thực đã chạy:

~~~text
Rule ID     : java/example/request-to-runtime-exec
Revision    : example-commit-18
Source      : HttpController.java:12 request.getParameter("cmd")
Step 1      : name = getParameter(...)
Step 2      : service.handle(name)
Step 3      : input.trim()
Step 4      : runner.run(...)
Sink        : Runner.java:28 Runtime.getRuntime().exec(command)
Confidence  : model-defined, needs review
Limitations : no runtime request/execution demonstrated
~~~

Trong cùng ví dụ, một **structural query** chỉ biết có Runtime.exec; **path query** cố gắng giúp reviewer giải thích **dữ liệu đi tới đó như thế nào**. Cả hai vẫn cần kiểm tra code, build scope, source/sink model và quyền runtime.

## 11. Truy vấn vấn đề (problem query) và truy vấn đường đi (path query)

Một query báo:

~~~text
Potential command execution at Runner.java:28
~~~

có thể rất hữu ích nếu policy cấm API. Nhưng để điều tra dữ liệu đầu vào, reviewer thường muốn:

~~~text
HTTP request -> Controller -> Service -> Runner.exec(argument)
~~~

Hai loại query có mục tiêu khác:

| Thuộc tính | **Problem query** | **Path query** |
| --- | --- | --- |
| @kind | problem | path-problem |
| Select chính | Vị trí và message | Vị trí + path source/sink + message |
| Mục tiêu | Thông báo vấn đề tại một điểm | Giải thích đường dữ liệu tới sink |
| Cần path graph? | Không nhất thiết | Có, theo thư viện path analysis |
| Triage | Review code tại vị trí | Theo các bước source–sink và guards |
| Nguy cơ | Thiếu ngữ cảnh input | Người đọc hiểu nhầm path là runtime trace |

### 11.1. Path query không phải “log đã chạy”

Một path do CodeQL dựng từ mô hình tĩnh có thể gồm:

- Những lời gọi xảy ra dưới các nhánh/điều kiện khác nhau.
- Các bước tổng quát hóa hành vi thư viện.
- Những đường đi có khả năng theo mô hình nhưng chưa được kích hoạt.
- Các đoạn thiếu implementation do API ngoài/native/reflective.

Vì thế khi báo một finding:

> “CodeQL mô hình hóa một đường dữ liệu từ source HTTP tới sink thực thi lệnh.”

chính xác hơn:

> “Kẻ tấn công chắc chắn đã chạy lệnh trên server.”

Muốn kết luận tác động runtime, cần môi trường test có quyền, kiểm tra xác thực/authorization và hành vi thật bằng **integration tests/DAST**, không chạy thử trên hệ thống ngoài phạm vi.

## 12. Mô hình source: rộng quá thì nhiễu, hẹp quá thì bỏ sót

Source phải phản ánh **đúng loại dữ liệu không đáng tin** mà rule tìm.

### 12.1. Source theo tên phương thức là quá tổng quát

~~~ql
// Chỉ là điều kiện mang tính minh họa trong ConfigSig.
getParam.getMethod().hasName("getParameter")
~~~

Nhiều thư viện có method **getParameter**, không nhất thiết nhận input HTTP. Một query production nên ràng buộc thêm **declaring type, receiver type, framework API**, hoặc sử dụng sẵn **remote source models** đáng tin cậy của query pack/ngôn ngữ đang dùng.

### 12.2. Source có thể xuất hiện dưới nhiều dạng

| Nguồn input | Ví dụ | Điều phải làm rõ |
| --- | --- | --- |
| Servlet request | getParameter, headers, body | Có đúng API/version servlet không? |
| Spring controller | @RequestParam, @RequestBody | Framework annotation, binding và DTO |
| Message queue | message payload | Ai phát message, có kiểm soát trước đó? |
| Database field | Dữ liệu từng lưu từ user | Có second-order flow không? |
| File upload | Filename, file body, metadata | Input và phần nào được tin cậy? |
| Environment/config | Endpoint/secret setting | Được admin kiểm soát hay user có quyền đổi? |

Không phải mọi dữ liệu từ database đều tin cậy; một giá trị lưu từ request trước có thể là **second-order taint source**. Ngược lại, một resource ID được server tạo rồi kiểm tra quyền không thể tự quy là attacker-controlled chỉ vì kiểu dữ liệu string.

### 12.3. Cách mở rộng source có kỷ luật

1. Định nghĩa threat model và source list.
2. Viết **positive fixture** cho từng framework/API nguồn.
3. Viết **negative fixture** có cùng tên method ở class không liên quan.
4. Chạy query tests theo đúng language pack/version.
5. Pilot trên repository và xem false positives/false negatives.
6. Chỉ gộp source mới vào rule khi có lý do và regression coverage.

**Không biến mọi String thành source**, vì sẽ làm mọi sink thành cảnh báo và phá khả năng triage.

## 13. Mô hình sink: API nào thực sự chuyển dữ liệu thành hành động?

Sink là điểm mà dữ liệu được dùng theo ngữ nghĩa có thể gây rủi ro:

| Nhóm rủi ro | Sink tiêu biểu | Điều cần kiểm tra |
| --- | --- | --- |
| OS command | Runtime.exec, ProcessBuilder và wrappers | Command vs argument, shell semantics, quyền tiến trình |
| SQL injection | API thực thi query text động | Dữ liệu có được bound như parameter không? |
| XSS | Raw HTML/DOM parsing, template unsafe rendering | Output encoding/sanitizer đúng context? |
| SSRF | HTTP client, URLConnection, socket | URL/host/DNS/redirect/egress restrictions |
| Path traversal | Files.read/write, filesystem API | Root, symlink/TOCTOU, resource authorization |
| Deserialization | API đọc đối tượng từ dữ liệu ngoài | Input trust, allowlist, object type/method side effect |

**Một lời gọi nhạy cảm có thể chấp nhận được trong một số ngữ cảnh**. Đối với rule “cấm mọi Runtime.exec”, nó là finding. Đối với rule “user input chảy vào Runtime.exec”, nếu command là hằng và không bị ảnh hưởng user, query taint **không nên báo**. Hai contract khác nhau.

### 13.1. Sink theo đúng đối số

Trong ví dụ:

~~~java
Runtime.getRuntime().exec(command);
~~~

Đối số đầu tiên chứa command. Nhưng ở API khác, **argument list** hoặc **shell flag** có thể quyết định semantics. Đừng đánh đồng tất cả tham số cùng một ý nghĩa.

### 13.2. Wrapper không tự an toàn

~~~java
final class CommandExecutor {
    void run(String cmd) throws Exception {
        Runtime.getRuntime().exec(cmd);
    }
}
~~~

Nếu request value đi vào **CommandExecutor.run**, cần phân tích hoặc model wrapper. Đừng loại khỏi source–sink chỉ vì tên helper là **approvedRunner** hay **safeExec**; phải xem implementation.

## 14. Sanitizer và barrier: cần chứng minh theo từng sink

**Sanitizer/barrier** không phải bất kỳ lời gọi hàm nào chứa chữ **validate** hay **sanitize**. Một phép kiểm soát chỉ được mô hình như barrier khi nó **ngăn đúng kiểu dữ liệu nguy hiểm đến sink đúng ngữ cảnh**.

### Mẫu không đủ bảo vệ

~~~java
String cmd = request.getParameter("cmd");
cmd = cmd.trim().replace("\n", "");
Runtime.getRuntime().exec(cmd);
~~~

**trim()** và **replace()** không biến một command tùy ý thành thao tác đã được phê duyệt. Nếu custom query coi chúng là sanitizers, nó có thể **bỏ sót lỗi thật**.

### Mẫu thiết kế thay thế

~~~java
enum Task {
    REFRESH_CACHE,
    REBUILD_INDEX
}

void handle(String taskInput) {
    Task task = Task.valueOf(taskInput); // Cần xử lý input sai.
    switch (task) {
        case REFRESH_CACHE:
            refreshCache();
            break;
        case REBUILD_INDEX:
            rebuildIndex();
            break;
    }
}
~~~

Trong code thật phải có **authorization** theo action, quota và xử lý enum/input lỗi; ví dụ nhằm minh họa **tác vụ cố định do server sở hữu** thay vì chuyển nguyên văn input thành shell command. Nếu role USER không được REBUILD_INDEX, enum validation vẫn **không** thay phân quyền.

### Với SQL, parameter binding là điểm mấu chốt

~~~java
// RỦI RO: nối dữ liệu ngoài vào SQL text.
String sql = "SELECT id FROM users WHERE name='" + name + "'";
jdbcTemplate.queryForList(sql);

// HƯỚNG AN TOÀN HƠN: SQL template cố định và bind value.
String sqlSafe = "SELECT id FROM users WHERE name=?";
jdbcTemplate.queryForList(sqlSafe, name);
~~~

Việc dùng **?** trong chuỗi thôi chưa chứng minh an toàn: phải dùng overload/API **thực sự bind giá trị như dữ liệu**, không tự nối tiếp thành SQL. Query rules cần mô hình hóa **argument tương ứng** và JDBC/helper semantics.

### Khi custom CodeQL query dùng barrier

Cấu hình taint/dataflow hiện đại có thể cung cấp hook để chỉ định node cần ngừng flow. Ở mức tư duy:

~~~text
isSource(node):
  node là dữ liệu HTTP bên ngoài đã được xác minh

isSink(node):
  node là argument đi vào API thực thi lệnh

isBarrier(node):
  chỉ những biến đổi/giới hạn đã được chứng minh
  khiến input không còn nguy hiểm với sink ấy

flowPath(source, sink):
  tìm đường flow theo model sau khi áp ranh giới
~~~

Đây là **pseudocode về chính sách**, không phải QL có thể compile. Khi cần thêm **isBarrier** hoặc flow-step model, phải đọc API của library/edition và test cả **negative fixture an toàn** lẫn **positive fixture không được chặn nhầm**. Chỉ một sanitizer model sai có thể khiến nhiều findings biến mất khỏi report.

## 15. Ba trường hợp cùng API nhưng verdict khác nhau

Đừng gán mọi lời gọi Runtime.exec cùng một verdict trong **rule theo taint**.

### Trường hợp A — Có source HTTP tới sink

~~~java
void runA(jakarta.servlet.http.HttpServletRequest request) throws Exception {
    String untrusted = request.getParameter("cmd");
    Runtime.getRuntime().exec(untrusted);
}
~~~

**Kỳ vọng:** structural query báo direct Runtime.exec; taint query nhận request input như source và command argument như sink, nên có thể báo flow nếu mô hình đầy đủ.

### Trường hợp B — Có API nhạy cảm nhưng không có source đã định nghĩa

~~~java
void runB() throws Exception {
    Runtime.getRuntime().exec("echo diagnostics");
}
~~~

**Kỳ vọng:** structural query vẫn báo theo hợp đồng review API. Taint query chỉ nhắm **request input → exec** không nên báo nếu command thật sự là constant và không chịu ảnh hưởng input. **Điều này không chứng minh dùng OS command trong sản phẩm là ý tưởng tốt**; có thể vẫn bị rule khác cấm.

### Trường hợp C — Có input HTTP nhưng không đi vào command sink

~~~java
void runC(jakarta.servlet.http.HttpServletRequest request) {
    String name = request.getParameter("name");
    if (name != null) {
        System.out.println(name);
    }
}
~~~

**Kỳ vọng:** không có flow tới Runtime.exec. Vẫn có thể có vấn đề khác như log injection hoặc lộ dữ liệu tùy ngữ cảnh, nhưng chúng **nằm ngoài query contract** đang dạy.

### Ma trận kiểm thử tối thiểu

| Case | Structural Runtime.exec | HTTP→Runtime.exec taint |
| --- | --- | --- |
| A. request → exec | Positive | Positive |
| B. literal → exec | Positive | Negative |
| C. request → print | Negative | Negative |
| D. request → helper → exec | Positive ở sink | Positive **nếu** interprocedural model hỗ trợ |
| E. request → trim → exec | Positive ở sink | Positive **nếu** taint step phù hợp |
| F. request → approved operation, không exec | Negative | Negative |

Khi rule không match D hoặc E, hãy phân biệt **điều kiện query sai** với **khả năng engine chưa mô hình hóa**. Đừng xóa expected positive nếu security contract vẫn yêu cầu nó.

## 16. Kỹ thuật xây truy vấn từng bước thay vì viết path query quá lớn

Một lỗi học tập phổ biến là viết ngay một query 100 dòng với source, sink, barriers và paths, rồi không biết vì sao nó trả 0 kết quả. Cách tiếp cận tốt hơn:

### Bước 1 — Xác nhận database có code cần tìm

Chạy một query cấu trúc rất rộng:

~~~ql
import java

from MethodAccess c
where c.getMethod().hasName("exec")
select c, "Call named exec."
~~~

Nếu không có kết quả dù fixture rõ ràng chứa lời gọi, kiểm tra **database extraction, Java language model, build scope**, không vội đổ lỗi cho taint.

### Bước 2 — Siết chính xác sink

Thêm loại phương thức:

~~~ql
import java

from MethodAccess c
where
  c.getMethod().hasName("exec") and
  c.getMethod().getDeclaringType()
    .hasQualifiedName("java.lang", "Runtime")
select c, "Direct Runtime.exec call."
~~~

Nếu kết quả biến mất, xem method resolution/declaring type và có phải code gọi wrapper hoặc ProcessBuilder không.

### Bước 3 — Xác nhận source có trong database

~~~ql
import java

from MethodAccess c
where c.getMethod().hasName("getParameter")
select c, "Potential input source; verify declaring type."
~~~

Đây vẫn chỉ là **candidate source by name**; nó có thể match API ngoài HTTP. Chỉ khi biết source/sink đều được query riêng tìm thấy mới ghép flow.

### Bước 4 — Thử localFlow ở ví dụ cùng hàm

Với fixture A, dùng dataflow nodes và **DataFlow::localFlow** ở mục 8. Nếu query không báo, xem argument index, node.asExpr, source expression location và semantics dataflow.

### Bước 5 — Thử taint/global và path query

Với fixture D/E, thêm module ConfigSig, global TaintTracking và PathGraph. Nếu runtime/query performance không phù hợp, đo scope, ưu tiên model đúng và giảm kết quả không liên quan.

### Bước 6 — Thử negative cases rồi mới mở rộng

Kiểm chứng literal, phương thức cùng tên ở class khác, parameterized SQL hoặc operation fixed. Một query chỉ phát hiện positive nhưng báo mọi negative sẽ tốn review và không đủ chất lượng làm blocking gate.

**Quy trình này tách riêng các lỗi cấu hình, AST, source, sink và dataflow**, giúp debug nhanh hơn so với chỉ thấy “0 results” ở một query phức tạp.

## 17. Chuẩn bị CodeQL database, query pack và CLI

### 17.1. Những thành phần cần có

- **CodeQL CLI** được cài đặt từ nguồn tin cậy, ghim phiên bản theo chính sách.
- Ngôn ngữ hỗ trợ và **language query pack/library** tương thích.
- Repository và môi trường build/extraction thích hợp cho ngôn ngữ.
- Query **.ql** hoặc query pack do đội phát triển quản lý.
- Thư mục fixture/test và quy trình benchmark.
- CI runner đủ CPU/RAM/disk và nơi lưu báo cáo có quyền truy cập phù hợp.

**Không có database hợp lệ thì QL query không thể chứng minh phần mã đó đã được phân tích.** Đặc biệt với Java, build/dependency setup có thể ảnh hưởng độ phủ và khả năng giải quyết type/method.

### 17.2. Các lệnh CodeQL CLI tiêu biểu

~~~bash
# Kiểm tra bản CLI, không thay cho xác nhận query packs.
codeql version

# Khởi tạo database cho một dự án Java đã có build hợp lệ.
# Đây là lệnh minh họa; chọn language/build mode theo version dự án.
codeql database create ./build/codeql-db \
  --language=java-kotlin \
  --source-root=. \
  --command="mvn -q -DskipTests compile"

# Biên dịch query của đội trước khi chạy trên database.
codeql query compile ./security/queries/ReviewRuntimeExec.ql

# Chạy một query và xuất kết quả trung gian BQRS.
codeql query run ./security/queries/ReviewRuntimeExec.ql \
  --database=./build/codeql-db \
  --output=./security-reports/runtime-exec.bqrs

# Giải mã BQRS để kiểm tra các hàng kết quả.
codeql bqrs decode ./security-reports/runtime-exec.bqrs \
  --format=csv \
  --output=./security-reports/runtime-exec.csv
~~~

Đây là **các lệnh mẫu**, không phải những lệnh đã được thực thi trong bài. Các đường dẫn queries, reports, Maven project và build output là **giả định**. Với CodeQL CLI cụ thể, cần kiểm tra **codeql ... --help**, supported languages, query pack/library APIs, phiên bản Java và build command thật trước khi sử dụng. Môi trường không dùng Maven phải chọn build command hợp lệ riêng; không tự áp Maven cho Gradle hoặc mixed-language projects.

Một số môi trường CodeQL dùng **no-build/autobuild/manual build** tùy ngôn ngữ và khả năng tool. Quan trọng là xác minh **bản database đã chứa mã mà query phải kiểm tra**, không chỉ thấy lệnh tạo database trả exit 0.

### 17.3. Query run khác database analyze

| Thao tác | Mục tiêu | Đầu ra điển hình |
| --- | --- | --- |
| **codeql query compile** | Kiểm tra query QL có biên dịch được | Thành công/lỗi cú pháp/library |
| **codeql query run** | Chạy một query trên database | Kết quả BQRS |
| **codeql bqrs decode** | Xem dữ liệu hàng kết quả để debug | CSV/JSON/text theo options |
| **codeql database analyze** | Chạy query/query suite/pack và xuất kết quả code scanning | SARIF/format tương ứng |
| **codeql test run** | Chạy tests cho QL query trên fixture | Test pass/fail/expected mismatches |

Không phải mọi lệnh làm cùng công việc. **Query compile PASS** chỉ chứng minh cú pháp/library resolve ở bản đang dùng, **chưa chứng minh source/sink model đúng**. **Query run không có rows** không tự nói mã an toàn; database có thể thiếu module hoặc query hẹp.

### 17.4. Ví dụ xuất SARIF có ngữ cảnh

~~~bash
# Ví dụ, với database và query location đã được chuẩn bị.
codeql database analyze ./build/codeql-db \
  ./security/queries \
  --format=sarif-latest \
  --output=./security-reports/codeql-custom.sarif
~~~

Khi dùng query pack/custom queries để đưa kết quả vào code scanning UI, cần có **metadata hợp lệ**, query ID ổn định, quyền publish phù hợp và liên kết đúng **source revision**. Lệnh phân tích có thể có tham số khác giữa phiên bản CLI; không nên copy vào production trước khi xác thực môi trường.

## 18. Tổ chức project và kiểm thử truy vấn CodeQL

Một layout **đề xuất minh họa**, không phải cấu trúc bắt buộc:

~~~text
security/
  codeql/
    codeql-pack.yml
    queries/
      ReviewRuntimeExec.ql
      RequestToExecPath.ql
    tests/
      runtime-exec/
        Test.ql
        Test.java
        Test.expected
      request-to-exec/
        Test.ql
        Test.java
        Test.expected
ci/
  security/
    build-codeql-db.sh
    test-codeql-queries.sh
    analyze-codeql.sh
~~~

**Lưu ý:** file naming, query references (**.qlref** có thể được dùng trong một số layout), cấu trúc qlpack và quy trình tạo test database phụ thuộc vào **cách tổ chức CodeQL test** của version/pack đang dùng. Layout trên để minh họa tách queries khỏi test fixtures, **không bảo đảm codeql test run tự nhận toàn bộ file** nếu không cấu hình phù hợp. Phải kiểm tra thực tế số tests được tìm thấy.

### 18.1. Test input tích cực (positive)

~~~java
class CodeQlPositive {
    void requestToExec(
        jakarta.servlet.http.HttpServletRequest request
    ) throws Exception {
        String userValue = request.getParameter("cmd");
        Runtime.getRuntime().exec(userValue);
    }
}
~~~

Với structural rule, kỳ vọng match ở Runtime.exec. Với taint/path query, kỳ vọng có source/getParameter và sink/exec nếu database/flow model hỗ trợ.

### 18.2. Test input âm tính (negative)

~~~java
class CodeQlNegative {
    void noRequestSource() throws Exception {
        Runtime.getRuntime().exec("echo fixed");
    }

    void sourceWithoutSink(
        jakarta.servlet.http.HttpServletRequest request
    ) {
        String name = request.getParameter("name");
        System.out.println(name);
    }
}
~~~

**Theo structural contract** “tìm Runtime.exec”, trường hợp literal vẫn **dương tính**; theo **taint contract** “HTTP→Runtime.exec”, nó là **âm tính**. Nếu đánh nhãn sai hợp đồng, mọi kết luận precision/recall đều sai ngay từ đầu.

### 18.3. Test fixtures không phải source production

Trên CodeQL, query tests thường cần **test code**, **query được kiểm thử** và **expected results** dưới định dạng/test runner được hỗ trợ. Khác với Semgrep dùng marker **ruleid/ok** trong nhiều bộ rule tests, CodeQL có thể dùng **.expected** và test database để xác định kết quả mong đợi. **Không copy marker Semgrep vào Java fixture rồi nghĩ CodeQL sẽ tự hiểu**.

Lệnh tham khảo:

~~~bash
# Chỉ dùng sau khi query pack và test layout đã được setup.
codeql test run ./security/codeql/tests
~~~

### 18.4. Kiểm thử query như kiểm thử chương trình

| Loại ca | Kỳ vọng |
| --- | --- |
| Structural Runtime.exec direct | Báo vị trí API |
| Method khác cùng tên exec | Không báo nếu query đã lọc type |
| HTTP getParameter → exec cùng hàm | Taint/path query báo |
| HTTP → helper → exec | Báo nếu global model đầy đủ |
| HTTP → trim → exec | Taint query vẫn cần xem xét |
| Literal → exec | Không báo theo taint-only contract |
| HTTP → không có sink | Không báo |
| SQL value bind bằng parameter | Không báo theo SQL injection contract đúng |
| Một file test thiếu Java dependency | Ghi build/extraction issue, không coi negative |
| Query lỗi compile hoặc timeout | TEST_FAILURE/INCOMPLETE, không coi no-findings |

**Khi một test mới fail:** xem expected contract, database extraction, CodeQL API, source/sink flow, barrier model, query version và result location. **Không tự sửa expected file** để khớp output nếu chưa hiểu lý do.

## 19. Đọc SARIF, path steps và giới hạn bằng chứng

**SARIF** là định dạng trao đổi kết quả phân tích tĩnh phổ biến cho code scanning. Một CodeQL result có thể có:

- **ruleId** và metadata.
- **locations**: vị trí chính của finding trong source.
- **message**: nhận định/đề xuất của rule.
- **codeFlows**: các steps mô tả source → sink với path query khi có.
- **fingerprints/properties** và dữ liệu hỗ trợ liên kết phiên bản/baseline.

### SARIF rút gọn minh họa

~~~json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "CodeQL",
          "rules": [{"id": "java/example/runtime-exec"}]
        }
      },
      "results": [
        {
          "ruleId": "java/example/runtime-exec",
          "message": {
            "text": "Review OS command execution and its inputs."
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/demo/Runner.java"
                },
                "region": { "startLine": 28 }
              }
            }
          ]
        }
      ]
    }
  ]
}
~~~

Đây là **mẫu minh họa không đại diện toàn bộ fields/metadata của một SARIF CodeQL production run**. Với path queries, trường **codeFlows** có thể được bổ sung tùy kết quả và cách xuất. **Không phải finding nào cũng có codeFlows**; structural rule không tự tạo source/sink path.

### Câu hỏi khi đọc một finding CodeQL

1. Rule ID, tool/version, query pack và **source commit** là gì?
2. Finding đặt tại **source** hay **sink**? Có primary location và related locations?
3. Nếu có **path**, mỗi bước có thực sự phù hợp với mã và control flow không?
4. Source có bị user điều khiển? Sink có đúng API nhạy cảm và đúng argument không?
5. Có sanitizer/barrier hay authorization mà query chưa mô hình hóa?
6. Đường code có được build/deploy trong sản phẩm thật không?
7. Query đã chạy đủ ngôn ngữ/module và không lỗi extraction?
8. Bằng chứng nào còn cần để gọi **true positive / false positive / needs information**?

### CodeQL có thể chưa xác minh điều gì?

- Người dùng có quyền gọi route runtime.
- Biểu thức input có bypass được validation thực sự.
- Dữ liệu đã tới sink trong một request cụ thể.
- Gateway/eBPF/egress policy chặn kết nối trong bản deploy.
- Mọi đường phản ứng không được query model hóa.

**Đừng sao chép path trace từ SARIF thành mô tả “đã khai thác thành công”.**

## 20. False positives, false negatives và chất lượng mô hình

Với SAST, **false positive (FP)** là finding không thỏa điều kiện nguy hiểm như quy tắc mô tả trong bối cảnh đã xác minh. **False negative (FN)** là trường hợp thật sự cần phát hiện nhưng truy vấn bỏ sót. Cả hai có thể xuất phát từ **AST condition, dataflow model, library semantics, database scope** hoặc test data.

### 20.1. False positive điển hình

Giả sử query cấu trúc chỉ tìm tên exec:

~~~java
class Workflow {
    void exec() {
        // Chỉ cập nhật trạng thái nghiệp vụ.
    }
}

class Controller {
    void run() {
        new Workflow().exec();
    }
}
~~~

Nếu mục tiêu là phát hiện **OS command execution**, đây là một FP do **query lọc tên quá rộng**. Khắc phục bằng kiểm tra **declaring type/method signature**, không phải suppress mọi lời gọi tên exec.

Một FP khác có thể đến từ **dataflow model**:

~~~java
String value = request.getParameter("choice");
String taskName = approvedTaskMapper.mapToFixedTask(value);
performInternalTask(taskName);
~~~

Nếu approvedTaskMapper thật sự chỉ trả một giá trị từ **allowlist cố định** và sink không thực thi shell, query “input ảnh hưởng đến taskName” có thể báo nhưng tác động không giống mô tả ban đầu. Phải **đọc implementation và mô hình sink**; không coi tên mapper là bằng chứng an toàn.

### 20.2. False negative điển hình

~~~java
class CommandService {
    void trigger(String command) throws Exception {
        new ProcessBuilder("sh", "-c", command).start();
    }
}
~~~

Query chỉ tìm **Runtime.exec** sẽ **không bao phủ ProcessBuilder**. Nếu policy yêu cầu “phát hiện mọi OS command sink có user input”, đây là một gap cần:

- Thêm sinks tương ứng.
- Mở rộng wrapper/framework model.
- Bổ sung positive fixture cho source qua Service.
- Kiểm tra performance và FP sau khi mở rộng.

Đây là **mẫu minh họa rủi ro**, không phải lệnh cần triển khai hoặc chạy trên hệ thống thật.

### 20.3. Không sửa FP bằng cách tạo FN

Một cách nguy hiểm là thêm điều kiện “bỏ qua method có tên sanitize hoặc approved” chỉ vì một vài FP. Điều này có thể loại mọi luồng thật đi qua helper có tên an toàn nhưng **implementation không an toàn**.

Quy trình tốt hơn:

1. Xem lại **rule contract**: điều kiện chính xác cần phát hiện.
2. Kiểm tra một positive và negative đã được xác minh.
3. Tìm lý do model sai: source, sink, propagation hay barrier.
4. Viết fixture tái hiện FP/FN **trước khi sửa query**.
5. Sửa query rồi rerun toàn bộ positive, negative và holdout cases.
6. Review kết quả trên source revision và query pack version cố định.

### 20.4. Khi nào nên ghi needs-information?

Nếu query cho một path tới sink nhưng chưa biết method helper:

~~~java
String safeValue = ValuePolicy.verifyAndMap(rawInput);
Runtime.getRuntime().exec(safeValue);
~~~

reviewer chưa thể biết **verifyAndMap** đang kiểm tra gì. Nếu chưa có implementation/model hoặc test, kết luận phù hợp có thể là **NEEDS_INFORMATION**, không tự gán TP hoặc FP.

## 21. Đánh giá chất lượng một truy vấn CodeQL

Một query không chỉ phải compile mà còn phải có **tập mẫu dương/âm độc lập và độ phủ đại diện**.

### 21.1. Golden set cơ bản

| ID | Source/Sink pattern | Loại test | Expected |
| --- | --- | --- | --- |
| Q-01 | Direct Runtime.exec literal | Structural | Positive |
| Q-02 | JobExecutor.exec riêng | Structural | Negative sau khi lọc declaring type |
| Q-03 | Servlet getParameter → exec cùng method | Taint | Positive |
| Q-04 | Servlet request → service → exec | Taint/global | Positive nếu model hỗ trợ |
| Q-05 | Servlet request → trim → exec | Taint | Positive nếu model propagation hỗ trợ |
| Q-06 | Literal → Runtime.exec | Taint-only | Negative |
| Q-07 | Servlet request → print, không exec | Taint-only | Negative |
| Q-08 | Request.form/other framework source → exec | Coverage | Thêm model nếu nằm trong contract |
| Q-09 | Request → ProcessBuilder | Coverage | Thêm sink nếu policy yêu cầu |
| Q-10 | Request → fixed task mapping, không shell | Negative | Không báo theo command-injection contract |

**Cần phân biệt:** Q-01 positive đối với structural rule cấm/đánh giá direct Runtime.exec, nhưng Q-06 negative đối với taint rule tìm **input HTTP→exec**. Một bộ nhãn chỉ đúng khi gắn với **một rule contract cụ thể**.

### 21.2. Các chỉ số cơ bản

| | Thực tế vi phạm hợp đồng | Không vi phạm hợp đồng |
| --- | ---: | ---: |
| Query báo | **TP** | **FP** |
| Query không báo | **FN** | **TN** |

\[
\text{Precision} = \frac{TP}{TP+FP}, \qquad
\text{Recall} = \frac{TP}{TP+FN}
\]

Ví dụ một bộ test **40 ca có nhãn độc lập** gồm 15 positive, 25 negative. Query báo đúng 12 positive, bỏ sót 3, báo nhầm 5 negative và bỏ qua đúng 20 negative:

- TP = 12, FN = 3, FP = 5, TN = 20.
- **Precision** = 12 / 17 ≈ **70,6%**.
- **Recall** = 12 / 15 = **80%**.
- **False Positive Rate** = 5 / 25 = **20%**.

Đây chỉ là **con số giả định cho học tập**, không phải hiệu suất CodeQL thực tế. Nếu muốn đo **F1**, dùng trung bình điều hòa của precision và recall; nhưng không thay cho việc đánh giá mức rủi ro của một FN ở sink quan trọng.

### 21.3. Cẩn thận với đơn vị đo

Một root cause có thể tạo nhiều **source–sink paths**. Nếu query báo 5 paths cùng một sink, không tự đếm thành 5 TP độc lập nếu ground truth định nghĩa **một issue/root cause**. Phải quyết định trước:

- **Callsite** nào là đơn vị?
- **Source–sink pair** nào là đơn vị?
- Một **root cause** tương ứng bao nhiêu findings?
- Một **test fixture** có bao nhiêu expected results?

Khi đánh giá query ở scale lớn, kết hợp **precision/recall, reviewer time, duplicate rate, scan completeness, query runtime và false-negative coverage**.

## 22. Hiệu năng, query scope và tính ổn định

Truy vấn cấu trúc ngắn thường nhanh hơn các phân tích global taint phức tạp, nhưng không thể gán tỷ lệ thời gian cố định cho mọi repository. Chi phí thực phụ thuộc lượng mã, extractor, library models, query logic, số kết quả và hardware.

### Những điều làm query đắt

- Source pattern quá rộng, ví dụ coi mọi String là source.
- Sink pattern quá rộng, ví dụ mọi lời gọi method tên execute.
- Global taint không có scope/filters và số source–sink pairs rất lớn.
- Tạo nhiều paths cho cùng một root cause.
- Queries nhiều quan hệ tự nối và không có constraints cần thiết.
- Database chứa quá nhiều generated/build code không liên quan.
- Framework chưa được model đúng, query fallback sang điều kiện tên chuỗi thô.

### Cách tối ưu không làm mất rủi ro cần tìm

1. Xác định **source/sink API đúng** theo loại và quyền.
2. Dùng structural query để khám phá/cô lập candidates.
3. Giữ những source/sink/path loại thực sự nằm trong policy.
4. So performance trên cùng database/version trước/sau đổi.
5. Giữ **positive/negative regressions** để phát hiện FN mới do tối ưu.
6. Chạy query tốn tài nguyên ở **deep scheduled lane** nếu không phù hợp fast PR, nhưng không bỏ hoàn toàn.
7. Báo rõ module/nhánh không được trích xuất hoặc query timeout.

### Timeout không phải “0 findings”

~~~text
Run A:
  database extraction = complete
  structural query     = completed
  path query           = timed-out
  structural results   = 3
  path results         = unknown / incomplete

Sai:
  "CodeQL scan PASS; 3 total findings; path query 0 issues."

Đúng:
  "Structural check completed with 3 results.
   Required path analysis incomplete due to timeout."
~~~

Với quality gate, phải xác định path query **có bắt buộc** ở event PR/release/scheduled hay không. Không coi kết quả chưa hoàn tất là pass.

## 23. Tích hợp CodeQL và truy vấn tùy chỉnh vào CI/CD

Một pipeline chất lượng cần tách:

1. **Build/extract database** đủ scope.
2. **Query tests** kiểm tra custom queries.
3. **Analyze** database bằng bộ query đã phê duyệt.
4. **Publish/report** kết quả và status có integrity.
5. **Triage/gate** theo severity, confidence, root cause, độ phủ.

~~~mermaid
flowchart TD
    A["PR / merge / scheduled"] --> B["Resolve source revision + query pack version"]
    B --> C["Build/extract CodeQL database"]
    C --> D{"Database đủ module/language?"}
    D -->|Không| E["INCOMPLETE / BLOCK hoặc owner alert"]
    D -->|Có| F["Query tests + analysis"]
    F --> G{"Queries completed?"}
    G -->|Không| E
    G -->|Có| H["SARIF + coverage + run manifest"]
    H --> I["Triage new/existing findings"]
    I --> J{"Policy gate"}
    J -->|Cần sửa| K["Fix + retest"]
    J -->|Đạt| L["Merge / release theo scope"]
~~~

### Fast và deep lanes

| Nhịp | CodeQL có thể tham gia thế nào | Điều phải báo |
| --- | --- | --- |
| PR fast | Chạy PR analysis nếu budget hỗ trợ; hiển thị finding mới/liên quan PR | **Không tự gọi là scan chỉ diff** nếu database phân tích rộng |
| Merge/main | Chạy profile được duyệt và cập nhật baseline | Commit/source scope và query status |
| Scheduled deep | Phân tích nhiều module/ngôn ngữ, query suite sâu hơn | Full scope, extraction/query errors, findings tồn đọng |
| Targeted retest | Chạy query và regression test liên quan fix | Đúng query pack và source revision của bản sửa |
| Trước release rủi ro cao | Bắt buộc check theo policy nếu áp dụng | Đầy đủ DB/queries và triage decision |

**PR có 0 new alerts** không có nghĩa CodeQL chỉ phân tích diff; công cụ có thể xây database rộng rồi hệ thống code scanning **so kết quả với base**. Đừng hiểu lầm hiển thị cảnh báo mới thành phạm vi analysis.

### Mẫu hợp đồng kiểm tra nội bộ

~~~yaml
codeql_check:
  schema_version: "example-v1"
  run_id: "ci-demo-ql-061"
  source_revision: "example-commit-61"
  tool_version: "pinned-cli-version"
  query_pack_revision: "security-queries-v2"
  event: "release-candidate"

  extraction:
    required_languages: ["java-kotlin"]
    required_modules: ["orders-api", "shared-auth"]
    completed_modules: ["orders-api", "shared-auth"]
    status: "completed"

  queries:
    structural:
      status: "completed"
      findings: 2
    request_to_exec:
      status: "completed"
      findings: 1

  artifacts:
    sarif_ref: "restricted://ci-demo-ql-061/results.sarif"
    report_valid: true

  gate:
    decision: "REVIEW_REQUIRED"
    owner: "application-security"
    reason: "Query findings require triage"
~~~

Đây là **schema nội bộ minh họa**, không phải file cấu hình native CodeQL. Những ID/số finding không đại diện hệ thống thực. Nếu query chưa chạy được, **findings phải để unknown/null hoặc trạng thái incomplete**, không điền 0.

### Mẫu GitHub Actions theo ý tưởng điều phối

~~~yaml
name: codeql-custom-query-gate

on:
  pull_request:
  schedule:
    - cron: "17 3 * * 3"

permissions:
  contents: read

jobs:
  codeql-custom:
    runs-on: ubuntu-latest
    timeout-minutes: 90
    steps:
      - uses: actions/checkout@v4
      - name: Check CodeQL CLI and query pack
        run: ./ci/security/check-codeql-toolchain.sh
      - name: Build/extract database
        run: ./ci/security/create-codeql-database.sh
      - name: Run custom query tests
        run: ./ci/security/test-codeql-queries.sh
      - name: Analyze and prepare SARIF plus manifest
        run: ./ci/security/analyze-codeql.sh
      - name: Evaluate scan completeness and findings policy
        if: always()
        run: ./ci/security/evaluate-codeql-gate.sh
~~~

Đây là **workflow skeleton**, không thể chạy nếu dự án chưa tạo các script, cài đặt/ghim CodeQL CLI và query packs, cấu hình build và report. Với production, cần cân nhắc **pin actions/scanner theo SHA/digest được review**, giới hạn quyền job và bảo vệ PR workflow. Nếu muốn upload SARIF lên dịch vụ bên ngoài, chỉ cấp quyền chuyên biệt tại job được phép.

**Đặc biệt:** tạo CodeQL database cho một repository có thể **thực thi build scripts** từ source. Không chạy PR chưa tin cậy trong runner có production secrets hoặc quyền mạng rộng; dùng isolation và chính sách approval phù hợp.

## 24. Metadata, query ID và độ tin cậy của report

Một truy vấn QL có thể chạy để khám phá dữ liệu, nhưng để trở thành **code scanning rule** cần metadata và output tuân theo yêu cầu của công cụ.

| Trường | Mục đích | Lưu ý |
| --- | --- | --- |
| **@name** | Tên ngắn người đọc thấy | Không tạo cảm giác “đã exploit” nếu mới là candidate |
| **@description** | Giới thiệu điều kiện và vấn đề | Chỉ nêu bằng chứng đúng của query |
| **@kind problem** | Query trả vị trí và message | Dùng khi không cần code flow path |
| **@kind path-problem** | Query xuất path source–sink | Phải tương ứng cột path theo thư viện |
| **@problem.severity** | Nhãn severity của rule | Không thay triage theo context/impact |
| **@precision** | Tuyên bố chất lượng ước lượng | Phải phản ánh rule đã test |
| **@id** | ID để so sánh/tổng hợp findings | Cần ổn định và tránh va chạm |

Một **query ID** chỉ là định danh, **không phải source code location** và không tự quyết độ ưu tiên. Khi đổi logic phát hiện đáng kể, review khả năng so baseline và semantics của ID để tránh hiểu sai “new/existing”.

### Vì sao report cần query pack version?

~~~text
Before:
  source revision: commit-X
  query pack: org-codeql-1.0
  query: java/example/request-to-runtime-exec
  findings: 2

After:
  source revision: commit-X (không đổi)
  query pack: org-codeql-1.1
  query: java/example/request-to-runtime-exec
  findings: 5
~~~

Ba findings mới có thể do **query/taint models cải thiện**, không phải developer vừa tạo lỗi. Phải so query pack diff, root cause và FP; dùng nhãn **newly detected** khi thích hợp, không tự gán **newly introduced by code**.

### Một report có thể không có lỗi query nhưng vẫn thiếu độ phủ

~~~text
Expected: Java modules = orders-api, admin-api, shared-auth
Observed: Database extracted = orders-api, shared-auth
Queries completed: yes
Findings: 0

Conclusion: Query execution completed for the extracted scope,
but the required application coverage is INCOMPLETE.
~~~

Không suy ứng dụng đã được kiểm tra toàn bộ nếu admin-api không nằm trong database. **Source revision, database coverage và query pack version** là phần bắt buộc của bằng chứng.

## 25. Bài tập 1 — Đọc một structural query

Xét query:

~~~ql
import java

from MethodAccess call
where
  call.getMethod().hasName("exec")
select call, "Review the exec() call."
~~~

Và mã Java:

~~~java
class JobExecutor {
    void exec() {
        System.out.println("Execute a workflow step");
    }
}

class Demo {
    void run() throws Exception {
        new JobExecutor().exec();
        Runtime.getRuntime().exec("echo fixed");
    }
}
~~~

### Câu hỏi

1. Query tìm **phương thức được khai báo** hay **lời gọi phương thức**?
2. Query có thể báo cả hai lời gọi exec nếu database trích xuất đúng không?
3. Vì sao không thể gọi mọi finding là command injection?
4. Hãy mô tả cách thêm điều kiện chỉ chọn **java.lang.Runtime.exec**.
5. Nếu yêu cầu là **“tìm user input tới command argument”**, loại truy vấn nào hợp lý hơn?

### Đáp án tham khảo

**1.** **MethodAccess** biểu diễn một **method invocation/call**, không phải **declaration**; query chọn nơi gọi.

**2.** Có thể báo cả JobExecutor.exec() và Runtime.exec() vì chỉ lọc **method name**, chưa lọc declaring type.

**3.** JobExecutor.exec() có thể là nghiệp vụ; Runtime.exec() với literal chưa có source user. Query là structural candidate finder, không chứng minh lỗi hoặc exploit thành công.

**4.** Ràng buộc **call.getMethod().getDeclaringType().hasQualifiedName("java.lang", "Runtime")** khi API thư viện QL đang dùng hỗ trợ, compile/test để xác minh.

**5.** **Dataflow/taint query** với HTTP source và command argument sink, dùng path query nếu muốn giải thích đường đi.

## 26. Bài tập 2 — Local, global và taint

Cho chương trình:

~~~java
class RequestHandler {
    private final Service service;

    RequestHandler(Service service) {
        this.service = service;
    }

    void handle(jakarta.servlet.http.HttpServletRequest request) throws Exception {
        String input = request.getParameter("cmd");
        service.submit(input);
    }
}

class Service {
    void submit(String raw) throws Exception {
        String modified = raw.trim();
        Runtime.getRuntime().exec(modified);
    }
}
~~~

### Câu hỏi

1. Structural Runtime.exec query có cần biết HTTP input không?
2. Vì sao localFlow trong Service khó chứng minh được source request.getParameter ở Handler?
3. Vì sao value-preserving global flow và taint tracking có thể khác kết quả ở raw.trim()?
4. Dùng query nào để thấy Handler.handle → Service.submit → Runtime.exec?
5. Nếu query không trả path, ba điều cần kiểm tra là gì?
6. Nếu bỏ Runtime.exec nhưng dùng một API command khác, có cần mở rộng query không?

### Đáp án tham khảo

**1.** Không. Structural query chỉ tìm Runtime.exec trong database, bất kể nguồn command.

**2.** Source thuộc method **handle**, sink ở **submit**; local flow thường không mô hình hóa đường tùy ý xuyên caller/callee.

**3.** trim có thể đổi giá trị nhưng output vẫn chịu ảnh hưởng input. Taint tracking nhắm **ảnh hưởng**, không chỉ quan hệ giữ nguyên giá trị.

**4.** **Global TaintTracking path query** với source/sink đúng, models xuyên method và PathGraph.

**5.** Xác minh database chứa cả hai class; source/sink API và argument index đúng; model engine hiểu call/trim và query đã chạy đủ không.

**6.** Có nếu rule contract gồm **mọi command execution sink**. Cần bổ sung ProcessBuilder/wrapper và fixtures; query chỉ tìm Runtime.exec không thể tự bao phủ API khác.

## 27. Bài tập 3 — Đọc kết quả và chẩn đoán “0 findings”

Một CI job có:

~~~text
CodeQL CLI:       pinned and installed
Source revision:  example-commit-a
Database build:   completed with warnings
Modules expected: api, worker, shared
Modules observed: api, shared
Structural query: completed, 1 result
Path query:       completed, 0 results
SARIF upload:     completed
~~~

Đồng nghiệp kết luận: **“CodeQL chứng minh không có command injection vì path query không báo.”**

### Câu hỏi

1. Kết luận trên có căn cứ không?
2. Vì sao module **worker** bị thiếu quan trọng?
3. Structural finding có bị loại vì path query rỗng không?
4. Nêu ít nhất bốn lý do path query trả 0.
5. Nếu policy yêu cầu cả ba module, trạng thái nào phù hợp?

### Đáp án tham khảo

**1.** Không. Query không có result chỉ nói không tìm thấy đường phù hợp **theo mô hình và phạm vi đã quét**.

**2.** Worker có thể chứa source/sink nhưng **không có trong database**. Bằng chứng thiếu phần scope bắt buộc.

**3.** Không. Structural finding vẫn còn; path query rỗng có thể vì command constant, mô hình thiếu hoặc DB chưa đủ.

**4.** Source chưa model; sink type/argument sai; dataflow qua helper chưa model; module thiếu; barrier đặt sai; database/query version hoặc query chưa chạy đúng.

**5.** **INCOMPLETE_SAST_COVERAGE**; bảo lưu finding có thật trong phần đã phân tích, không cho full gate PASS.

## 28. Bài tập 4 — Chọn SAST và DAST đúng vai trò

Nhóm nhận hai kết quả:

| Observation | Mô tả |
| --- | --- |
| **CodeQL** | HTTP query parameter có thể đi tới lời gọi tạo SQL text không dùng bind parameter, theo mô hình tĩnh |
| **ZAP** | Active DAST trên staging không báo SQL injection ở những route đã thử |

### Câu hỏi

1. Hai kết quả có mâu thuẫn trực tiếp không?
2. Các yếu tố DAST nào có thể khiến ZAP bỏ sót luồng CodeQL báo?
3. Các yếu tố SAST nào có thể khiến CodeQL báo một đường không exploitable?
4. Lập kế hoạch xác minh **không dùng production data hoặc endpoint ngoài scope**.
5. Khi nào ghi false positive, needs information, verified fixed?

### Đáp án tham khảo

**1.** Không nhất thiết. SAST phân tích đường code khả dĩ; DAST quan sát hành vi của một tập request trên bản deploy cụ thể.

**2.** ZAP có thể thiếu authentication/role, operation ngoài scope, fixture không tới đúng sink, active rule chưa chạy, request bị gateway chặn hoặc deployment khác revision.

**3.** Query thiếu sanitizer/parameter binding model, nhầm wrapper, không tính authorization hoặc đường code không reachable/deployed.

**4.** Kiểm tra code diff, SQL API/parameter binding thật, role/operation inventory; deploy bản thử cô lập, dùng dữ liệu tổng hợp và input an toàn, quan sát query behavior bằng integration test có quyền. Lưu source SHA, image digest, scope và retest evidence.

**5.** **False positive** khi chứng minh rule áp dụng sai ngữ nghĩa; **needs information** khi thiếu guard/runtime evidence; **verified fixed** khi code condition đã sửa và regression test trên đúng revision/deploy, không chỉ vì scanner không báo.

## 29. Những sai lầm phổ biến khi học CodeQL

| Sai lầm | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Gọi QL là “SQL cho database khách hàng” | CodeQL DB biểu diễn chương trình | Hiểu extractor/schema/language libraries |
| Chỉ tìm tên method rồi gọi là injection | API khác nhau có thể cùng tên | Lọc declaring type/signature và rule contract |
| Không phân biệt Method với MethodAccess | Khai báo khác lời gọi | Dùng đúng AST class |
| Coi structural finding là dataflow path | Không có nguồn/lan truyền | Tạo source/sink và dataflow query |
| Coi localFlow giải quyết mọi liên hàm | Phạm vi giới hạn | Global flow khi cần |
| Coi global đồng nghĩa taint | Hai chiều scope và semantics khác nhau | Phân biệt value-preserving với taint |
| Coi trim/replace là sanitizer | Không ngăn user chọn command | Kiểm soát sink thật và test |
| Coi method tên safe là barrier | Tên không phản ánh implementation | Review và mô hình hóa semantics |
| Chỉ model request.getParameter | Bỏ @RequestBody, headers, queue và wrapper | Mở rộng sources kèm fixtures |
| Chỉ model Runtime.exec | Bỏ API command khác | Mở rộng sinks theo contract |
| Coi path query là runtime trace | Đường đi là mô hình tĩnh | Tách CodeQL path với DAST observation |
| Coi query compile PASS là không có lỗi | Compile không đo detection | Test fixtures và pilot |
| Coi database create exit 0 đủ mọi module | Build/extraction có thể thiếu | Expected vs observed coverage |
| Đếm nhiều paths là nhiều root causes | Duplicates, precision sai | Dedup theo benchmark unit |
| Sửa .expected theo output để qua test | Giấu FP/FN | Review contract và root cause |
| Tối ưu query bằng bỏ source/sink quan trọng | Giảm runtime nhưng tăng FN | Giữ golden/holdout regression |
| Không pin query pack/tool version | Kết quả khó tái hiện | Ghi CLI/library/query pack/commit |
| DAST không báo thì gọi CodeQL FP | DAST có thể thiếu auth/scope | Xác minh từng evidence source |
| CodeQL báo thì khẳng định đã exploit | Kết luận vượt bằng chứng | Triaged hypothesis và runtime retest |
| Build PR với secrets trong runner đặc quyền | Build script có thể đọc secrets | Sandboxed CI và least privilege |
| Lưu SARIF/source snippets không RBAC | Lộ source/path nội bộ | Redaction, access control, retention |

## 30. Checklist trước khi kết luận truy vấn đủ dùng

**Thiết kế query**

- [ ] Có security question và rule ID/description rõ.
- [ ] Xác định đúng loại: structural, local, global, taint hoặc path.
- [ ] Phân biệt **Method/MethodAccess/Expr** của Java AST.
- [ ] Lọc declaring type/signature khi tên API quá rộng.
- [ ] Source và sink đúng framework/API, argument index và rủi ro.
- [ ] Barrier/sanitizer chỉ được mô hình hóa khi có bằng chứng an toàn.
- [ ] Ghi giới hạn reflection, dynamic dispatch, framework và external code.

**Database và tests**

- [ ] CodeQL CLI, language library/query pack và build tương thích.
- [ ] Database chứa đúng source revision, ngôn ngữ và module bắt buộc.
- [ ] Query biên dịch/chạy trên database đúng version.
- [ ] Có positive/negative/edge fixtures cho structural và taint riêng.
- [ ] Có test qua biến, helper, string transform và wrapper.
- [ ] Query tests được tìm thấy và chạy, không phải “0 tests pass”.
- [ ] Benchmark có nhãn độc lập, đơn vị TP/FP/FN/TN và dedup rõ.
- [ ] Parse/build/scan/query timeout không được coi là 0 findings.

**Evidence và CI/CD**

- [ ] Finding có query ID, source revision, location và path khi có.
- [ ] Không xem SARIF codeFlows là log runtime/exploit thành công.
- [ ] Đối chiếu auth/role/deploy khi xác minh DAST.
- [ ] Có owner triage false positives/false negatives.
- [ ] Lưu tool/ruleset version, scan scope, run ID và query completion.
- [ ] Có chiến lược PR fast, deep scheduled, targeted retest theo rủi ro.
- [ ] SARIF/raw artifacts được bảo vệ, không lộ source/token/PII.
- [ ] Runner không thực thi build PR không tin cậy với secrets đặc quyền.
- [ ] Có rollback khi nâng query pack làm lỗi hoặc giảm coverage.

## Ghi nhớ

**Truy vấn cấu trúc** trong CodeQL trả lời **“mã có dùng API/biểu thức/kiểu này không?”**; **truy vấn luồng dữ liệu** trả lời **“dữ liệu có thể đi từ nguồn nào đến điểm nhạy cảm nào theo mô hình?”**. **Local và global** khác phạm vi; **value-preserving dataflow và taint tracking** khác cách diễn giải lan truyền. Khi cần giải thích source–sink, dùng **path query**, nhưng đọc các bước như **bằng chứng tĩnh, không phải log runtime**. Một custom query đáng tin cần **database đầy đủ, metadata hợp lệ, source/sink/barrier model được kiểm thử, positive/negative fixtures và CI/CD không nuốt lỗi scanner**. Hãy dùng Semgrep cho rule cấu trúc/taint phù hợp, CodeQL khi cần mô hình và đường dataflow chuyên sâu, và ZAP/API tests để xác minh hành vi ứng dụng chạy trong phạm vi được phép.
