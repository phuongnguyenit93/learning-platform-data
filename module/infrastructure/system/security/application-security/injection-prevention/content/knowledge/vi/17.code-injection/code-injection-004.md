# Runtime compilation: biên dịch lúc chạy và phòng chống code injection

## 1. Runtime compilation là gì?

**Runtime compilation** là việc chuyển **mã nguồn, biểu thức hoặc một ngôn ngữ trung gian thành mã/biểu diễn thực thi trong lúc ứng dụng đang chạy**, thay vì chỉ biên dịch toàn bộ chương trình khi build hoặc triển khai. Một ứng dụng có thể làm điều này để hỗ trợ plugin, luật nghiệp vụ, biểu thức tính toán, template động, báo cáo hoặc script do quản trị viên định nghĩa.

Các cơ chế liên quan có thể rất khác nhau:

- **Biên dịch mã nguồn:** Java `javax.tools.JavaCompiler`, C# Roslyn, một số trình biên dịch JavaScript/WASM hoặc runtime cho phép biên dịch plugin.
- **Đánh giá một đoạn mã/biểu thức:** JavaScript `eval`/`Function`, Python `eval`/`exec`/`compile`, scripting engine, dynamic expression evaluator.
- **Nạp mã đã biên dịch:** class loader, dynamic module import hoặc plugin loader.
- **Biên dịch một DSL (domain-specific language):** parser chuyển bộ lọc/luật nghiệp vụ thành AST, bytecode hoặc một chương trình nội bộ.

Những cơ chế này **không có mức rủi ro giống nhau**. Một chương trình JIT tự biên dịch code đã được nhà phát triển viết và kiểm soát **không mặc nhiên là code injection**. Rủi ro xuất hiện khi **dữ liệu từ nguồn ít tin cậy trở thành mã nguồn, biểu thức điều khiển, đường dẫn/module hoặc lựa chọn có thể làm thay đổi quyền thực thi**.

Trong chương **Code injection** của mô-đun **Injection Prevention**, mục tiêu là nhận diện ranh giới **data → source code → compiler/evaluator/loader → quyền thực thi**. Đây là cùng nguyên lý với SQL, NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection: dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hay cú pháp có hiệu lực. Tuy nhiên, phòng vệ phải đúng **ngữ cảnh của sink**; không thể dùng SQL escaping hay HTML encoding để “bảo vệ” một JavaScript compiler.

### Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Phân biệt runtime compilation, dynamic evaluation, class loading và JIT thông thường.
2. Tìm được điểm code injection khi ghép input thành source string hoặc cho caller gửi đoạn mã hoàn chỉnh.
3. Hiểu vì sao **compile thành công**, kiểu dữ liệu `string`, regex kiểm tra ký tự hay sandbox đơn giản **không chứng minh mã an toàn**.
4. Ưu tiên chuyển yêu cầu thành **dữ liệu có schema**, enum/allowlist, hàm đã biên dịch sẵn hoặc một DSL bị giới hạn.
5. Xác định trường hợp thật sự phải chạy mã không tin cậy và thiết kế **isolation, cấp quyền, quota và quan sát** thích hợp.
6. Viết kiểm thử bảo đảm input không đi vào code template, compiler option, plugin loader hoặc eval sink ngoài chính sách.

## 2. Ranh giới tin cậy của một hệ thống biên dịch động

Một luồng không an toàn thường bắt đầu từ nhu cầu “cấu hình linh hoạt”: người dùng nhập một biểu thức, backend nối nó vào source, biên dịch rồi gọi kết quả dưới quyền service.

```mermaid
flowchart TD
    A["HTTP/JSON/file/config từ nguồn ít tin cậy"] --> B{"Nguồn input được sử dụng thế nào?"}
    B -->|"Nối thành source / script"| C["Compiler / eval / loader"]
    C --> D["Code có quyền của service"]
    D --> E["File, mạng, dữ liệu, secret, tài nguyên"]
    B -->|"Validate schema / enum"| F["Hàm/AST đã được cho phép"]
    F --> G["Thực thi nghiệp vụ có giới hạn"]
    G --> H["Authorization + quota + output encoding"]
```

Từng giai đoạn có rủi ro riêng:

| Giai đoạn | Ví dụ | Rủi ro cần đánh giá |
| --- | --- | --- |
| Nhận đầu vào | JSON `formula`, file script, plugin URL | Người gửi có quyền xác định loại chương trình nào? |
| Tạo source | Ghép chuỗi vào JavaScript/Python/C# | Input thoát khỏi vị trí literal hoặc thay đổi biểu thức. |
| Compile/parse | `JavaCompiler`, Roslyn, scripting compiler | Lỗi compiler, tài nguyên, annotation processor/plugin/hook nếu được bật. |
| Nạp module | Class loader, dynamic import, assembly load | Chạy static initializer, module top-level code, hook khi load. |
| Evaluate/execute | `eval`, `exec`, gọi function đã compile | Đọc/ghi dữ liệu, gọi OS/network, truy cập secret, gây DoS. |
| Trả kết quả | XML/HTML/JSON/template/log | Tiếp tục gây injection tại output sink khác nếu xử lý sai. |

**Điểm quan trọng:** “Biên dịch” và “thực thi” là hai hành động khác nhau về mặt khái niệm, nhưng **biên dịch không đồng nghĩa vô hại**. Một số toolchain có plugin, annotation processor, macro hoặc build hook được chạy **ngay trong giai đoạn compile**. Ngoài ra, compiler nhận dữ liệu lớn có thể tiêu tốn CPU/RAM dù kết quả không bao giờ được thực thi.

## 3. Các anti-pattern điển hình

### 3.1. JavaScript: nối biểu thức rồi tạo function

```js
// KHÔNG AN TOÀN — minh họa anti-pattern, không dùng cho production.
function unsafeCalculate(rawExpression) {
  const fn = new Function("price", "return (" + rawExpression + ");");
  return fn(100);
}
```

Nếu API dự định cho nhập một phép tính giá, chuỗi `rawExpression` đã đi thẳng vào **JavaScript source code**. Caller không còn chỉ cung cấp một giá trị; họ đang được chọn **chương trình** mà `Function` biên dịch. Cơ chế tương tự xảy ra khi dùng `eval` hoặc đưa chuỗi vào một evaluator có quyền truy cập quá rộng.

Không có bảo đảm an toàn chỉ vì đầu vào không chứa dấu chấm phẩy hoặc chỉ dài 100 ký tự. Một biểu thức hợp lệ vẫn có thể truy cập những API mà ngữ cảnh thực thi phơi bày.

### 3.2. Python: `compile` rồi `eval`/`exec`

```python
# KHÔNG AN TOÀN — ví dụ về trust boundary bị phá vỡ.
def unsafe_rule_check(raw_rule: str, price: float) -> bool:
    program = compile(raw_rule, "<user-rule>", "eval")
    return bool(eval(program, {"price": price}))
```

`compile` biến chuỗi thành code object; `eval` thực sự đánh giá code đó. Ở một môi trường Python, tên và đối tượng có thể được truy cập theo global/local/builtins mà evaluator cung cấp; cố giảm namespace theo cách ngây thơ **không phải sandbox đáng tin cậy**. Với `exec`, người dùng còn có thể đưa vào nhiều statement, tùy mode và ngữ cảnh.

**Không nên coi việc gán `{"price": price}` vào globals hoặc xóa vài builtins là ranh giới bảo mật.** Muốn nhận luật nghiệp vụ, hãy dùng DSL đã giới hạn hoặc tính năng lập trình có isolation thực sự.

### 3.3. Java: client được cung cấp source cho `JavaCompiler`

```java
// KHÔNG AN TOÀN — mô hình thiết kế cần tránh.
// userSource lấy từ HTTP/file ít tin cậy.
String userSource = requestBody.get("source");

// Nếu đưa userSource cho JavaCompiler và nạp/chạy class tạo ra,
// ứng dụng đã trao khả năng viết chương trình Java cho người gửi.
// Biên dịch qua javax.tools không biến source không tin cậy thành an toàn.
```

Ngoài code được thực thi sau khi nạp, **javac có thể chạy annotation processor** trong quá trình compilation nếu cấu hình cho phép. Đây là lý do không được chỉ nói “sẽ compile thử, nếu thành công thì chạy”. Việc vô hiệu hóa annotation processing giảm một bề mặt cụ thể, **không biến compiler thành sandbox** và không giải quyết việc thực thi lớp do caller viết.

### 3.4. Template có vẻ cố định nhưng nội suy dữ liệu thành code

```js
// KHÔNG AN TOÀN: userName bị ghép vào source literal.
const generatedSource =
  "function greet(){ return 'Hello " + userName + "'; }";
const greet = new Function(generatedSource + "; return greet;")();
```

Một chuỗi có dấu nháy hoặc cú pháp phù hợp có thể làm vỡ ranh giới literal, khiến parser diễn giải source mới. Đừng chuyển vấn đề từ `eval(userInput)` sang `eval("prefix" + userInput + "suffix")` rồi gọi đó là an toàn.

Nếu đầu vào chỉ là **tên**, nó phải được truyền thành một **giá trị cho function**, không bao giờ được viết vào source.

## 4. Khi nào runtime compilation là hợp lệ?

Runtime compilation không tự là một lỗ hổng. Hãy phân loại nguồn code và mục đích:

| Tình huống | Nguồn chương trình | Hướng triển khai |
| --- | --- | --- |
| JIT của VM/runtime | Code của ứng dụng đã triển khai | Quản lý dependency, cập nhật runtime và quyền; không gán là injection mặc định. |
| Biên dịch template server cố định | Source do developer kiểm soát | Kiểm soát pipeline, source path, plugin/processor và đầu ra. |
| Chọn hàm tính phí | Enum từ API | Gọi hàm đã biên dịch sẵn; **không cần compile** theo request. |
| Biểu thức báo cáo hạn chế | Data fields/operations có schema | Parser/AST/DSL với allowlist và giới hạn độ phức tạp. |
| Plugin nội bộ | Artifact do pipeline đáng tin cung cấp | Xác minh provenance, chữ ký/kiểm soát phát hành, policy cấp quyền. |
| Script do người dùng tự viết | Source không tin cậy theo thiết kế sản phẩm | Xem đây là tính năng **thực thi code của user**; phải cô lập và cấp quyền riêng. |
| Upload file mã nguồn để chấm bài | Source không tin cậy | Isolated worker/container/microVM, giới hạn CPU/RAM/PID/FS/network và dữ liệu. |

Một API bán hàng chỉ cần tính giảm giá không nên nhận `javaSource` hoặc `javascriptFormula`. “Cho phép nhập code” là quyết định về **quyền thực thi**, không phải chỉ là chi tiết triển khai thuận tiện.

## 5. Phòng vệ ưu tiên: không compile dữ liệu từ client

### 5.1. Ánh xạ enum đến hàm đã biên dịch sẵn

Giả sử API hỗ trợ hai cách tính giá cuối cùng: `standard` và `member`. Thay vì biên dịch biểu thức do caller gửi, backend chỉ nhận tên chính sách, giá đầu vào và thực hiện logic cố định:

```java
import java.math.BigDecimal;
import java.util.Map;
import java.util.function.UnaryOperator;

public final class PricePolicy {
    private static final BigDecimal MEMBER_RATE =
            new BigDecimal("0.90");

    private static final Map<String, UnaryOperator<BigDecimal>> POLICIES =
            Map.of(
                "standard", amount -> amount,
                "member", amount -> amount.multiply(MEMBER_RATE)
            );

    public static BigDecimal finalPrice(
            String rawPolicy,
            BigDecimal amount,
            boolean verifiedMember
    ) {
        if (amount == null || amount.signum() < 0) {
            throw new IllegalArgumentException("Invalid amount");
        }
        if ("member".equals(rawPolicy) && !verifiedMember) {
            throw new SecurityException("Member policy not allowed");
        }

        UnaryOperator<BigDecimal> fn = POLICIES.get(rawPolicy);
        if (fn == null) {
            throw new IllegalArgumentException("Unknown price policy");
        }
        return fn.apply(amount);
    }
}
```

**Vì sao an toàn hơn:**

1. Input `rawPolicy` chỉ chọn **một key trong map** của server; nó không được biên dịch thành Java source.
2. Các function đã có trong binary được kiểm thử, versioned và triển khai theo quy trình phát hành thông thường.
3. `amount` là một giá trị số được kiểm tra; ở HTTP boundary cần parser/schema nghiêm ngặt cho kiểu số và kích thước.
4. Quyền dùng chính sách `member` được xác minh **độc lập với việc policy có tồn tại**.
5. Không phát sinh class loading động, compiler options hay output bytecode từ request.

Nếu policy phức tạp hơn, vẫn có thể dùng `Strategy`, rule table, state machine hoặc decision table thay vì cho client viết chương trình.

### 5.2. Khi nào dùng một template cố định?

Có thể compile một template hoàn toàn do **developer/server kiểm soát**, sau đó truyền dữ liệu qua API thực thi. Ví dụ JavaScript:

```js
// Function được viết sẵn, không được tạo từ user input.
function greet(userName) {
  return "Hello " + userName;
}

const userName = validatedNameFromRequest;
const message = greet(userName);
```

Nếu một engine thực sự đòi compile template tại runtime, hãy giữ **toàn bộ source template** cố định/trusted, còn giá trị input ở một **tham số dữ liệu** hoặc môi trường thực thi có kiểu rõ ràng. Không sửa template bằng cách nối raw string, thay thế regex hoặc chèn một “đoạn code nhỏ” từ request.

## 6. DSL có kiểm soát: chuyển ý định thành dữ liệu có schema

Nhiều tính năng được quảng cáo là “custom code” thực chất chỉ cần **bộ lọc, phép so sánh, phép tính hoặc một tập hành động được cho phép**. Trong trường hợp này, định nghĩa một **DSL có cấu trúc** thay vì cho caller viết source JavaScript/Python.

### 6.1. Mô hình dữ liệu thay thế expression tự do

Thay vì nhận:

```json
{
  "expression": "total >= 100 && status === 'paid'"
}
```

Hãy nhận một dạng cấu trúc do API quy định:

```json
{
  "op": "gte",
  "field": "total",
  "value": 100
}
```

Tên field, toán tử và kiểu value đều có thể được kiểm tra tại runtime. Ví dụ TypeScript/Zod:

```ts
import { z } from "zod";

const ruleSchema = z.discriminatedUnion("op", [
  z.object({
    op: z.literal("gte"),
    field: z.literal("total"),
    value: z.number().finite().min(0).max(1_000_000),
  }).strict(),
  z.object({
    op: z.literal("eq"),
    field: z.literal("status"),
    value: z.enum(["paid", "pending"]),
  }).strict(),
]);

type Order = {
  total: number;
  status: "paid" | "pending" | "cancelled";
};

export function matchesOrderRule(
  rawRule: unknown,
  order: Order,
): boolean {
  const rule = ruleSchema.parse(rawRule);

  switch (rule.op) {
    case "gte":
      return order.total >= rule.value;
    case "eq":
      return order.status === rule.value;
  }
}
```

`ruleSchema` chỉ chấp nhận **hai loại thao tác cụ thể**; không có `eval`, `new Function` hoặc quyền chọn property/path tùy ý. Những phép toán dùng `order` cũng phải được phân quyền và đọc từ nguồn dữ liệu đúng tenant.

**Đây không phải một compiler tổng quát**. Nó là interpreter/dispatcher cho một tập nghiệp vụ nhỏ. Chính việc giảm ngôn ngữ về một tập thao tác đã duyệt tạo nên ranh giới bảo mật rõ hơn.

### 6.2. Nếu cần DSL lớn: parser → AST → validator → evaluator

```mermaid
flowchart LR
    A["Input DSL / structured JSON"] --> B["Parser với grammar cố định"]
    B --> C["AST đã được kiểu hóa"]
    C --> D["Semantic validation + allowlist"]
    D --> E["Authorization + complexity budget"]
    E --> F["Interpreter / code generator tin cậy"]
    F --> G["Kết quả có giới hạn"]
```

Một DSL cần các đặc tính rõ ràng:

- **Grammar hẹp:** chỉ những toán tử/field/hàm cần cho nghiệp vụ.
- **AST có kiểu:** không nhận một node `RawCode`, `RawExpression` hay tên hàm bất kỳ từ client.
- **Semantic validation:** mỗi toán tử chỉ được áp dụng cho field và kiểu value phù hợp.
- **Giới hạn độ phức tạp:** số node, độ sâu, số vòng lặp/đệ quy, độ lớn số, số trường và chi phí đánh giá.
- **Không có quyền phụ:** không cung cấp file I/O, network, reflection, import, process spawn hoặc động tác ghi dữ liệu nếu nghiệp vụ không cần.
- **Authorization trên dữ liệu:** user chỉ đánh giá biểu thức trên record/field mình được phép xem.
- **Không tự nới ngôn ngữ:** mỗi khả năng mới của grammar phải qua review như thêm một API có quyền.

Nếu DSL được compile sang bytecode hoặc SQL, compiler vẫn phải chỉ tạo mã từ **AST đã được xác minh** và phân biệt các data values với code. Không lấy lại source raw của client rồi nội suy vào các template code sau validation.

## 7. JavaCompiler: biên dịch nguồn do server kiểm soát

Một số ứng dụng Java thực sự cần biên dịch code phát hành theo yêu cầu. **`javax.tools.JavaCompiler` không phải cơ chế sandbox**; nó là một compiler API. Vì vậy chỉ nên dùng với nguồn và cấu hình **đáng tin cậy** ở ngay ngữ cảnh ứng dụng hiện tại.

Ví dụ rút gọn biên dịch một file Java đã được build pipeline/phía server xác minh. **Không có dữ liệu request trong source hoặc compiler options**:

```java
import java.nio.file.Path;
import javax.tools.JavaCompiler;
import javax.tools.ToolProvider;

public final class TrustedRuntimeCompile {
    public static void compileApprovedSource() {
        Path source = Path.of(
            "/srv/app/approved-source/ApprovedTransform.java"
        );
        Path outputDir = Path.of("/srv/app/compiled-approved");

        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException("JDK compiler unavailable");
        }

        // Những path trên do server quản lý và không được user ghi đè.
        int exitCode = compiler.run(
            null, null, null,
            "-proc:none", // Không chạy annotation processors.
            "-d", outputDir.toString(),
            source.toString()
        );
        if (exitCode != 0) {
            throw new IllegalStateException("Compilation failed");
        }

        // Chưa nạp hoặc gọi class; đó là một quyết định tin cậy riêng.
    }
}
```

Cần làm rõ các giới hạn của ví dụ:

1. `getSystemJavaCompiler()` thường cần môi trường JDK có compiler; không phải mọi runtime Java đều có.
2. `-proc:none` ngăn annotation processing ở javac theo tùy chọn này, giảm một lớp execution tại compile-time. Nó **không sandbox hóa compiler**, không hạn chế việc một class được nạp/chạy sau đó làm gì.
3. `source` và `outputDir` phải là đường dẫn do server kiểm soát, **không chỉ là chuỗi path đã qua regex**. Tạo trước output directory với quyền phù hợp và ngăn thay thế file/symlink ngoài ý muốn.
4. Classpath, module path, compiler plugin, annotation processor, environment và các artifact phụ thuộc đều cần policy. Ví dụ ngắn không hiện thực hóa toàn bộ policy đó.
5. `JavaCompiler.run` thực hiện công việc trong quá trình của ứng dụng và **không có deadline hủy an toàn tự động**. Nếu source ít tin cậy, cần chuyển compilation sang một worker cô lập, giới hạn tài nguyên — và vẫn **không được** xem việc compile thành công là quyền chạy code đó.
6. Việc load class Java có thể kích hoạt logic khởi tạo tại thời điểm sử dụng; chạy một method của class được tạo là **thực thi code**, không phải thao tác đọc dữ liệu.

**Quy tắc:** không thay source cố định bằng `sourceFromRequest` chỉ vì đã bật `-proc:none`, đã hạn chế classpath hoặc đã kiểm tra vài từ khóa. Nếu chức năng cho phép người dùng nộp chương trình Java, đó là một hệ thống chạy **untrusted code** cần kiến trúc cô lập chuyên dụng.

## 8. Những ranh giới phụ khi tạo và nạp code

### 8.1. Source không phải là sink duy nhất

Một hệ thống runtime compilation thường cho phép chỉ định compiler options, path, module name và classpath. Đây cũng là đầu vào nhạy cảm:

| Đầu vào ảnh hưởng trình biên dịch | Nguy cơ | Biện pháp phù hợp |
| --- | --- | --- |
| Source code / expression | Code injection hoặc chạy chương trình ngoài quyền | Chỉ source tin cậy hoặc isolate theo mô hình untrusted-code execution |
| Compiler options | Bật processor/plugin, thay output, đổi classpath | Tập option server cố định, policy theo phiên bản compiler |
| Classpath/module path | Nạp dependency hoặc class do attacker kiểm soát | Artifact registry đáng tin, path cố định, kiểm tra provenance |
| Annotation processor / macro / plugin | **Code chạy trong lúc compile** | Tắt nếu không cần; nếu cần thì chỉ dùng processor/plugin đáng tin |
| Source/output folder | Ghi/đọc ngoài vùng cho phép, symlink/TOCTOU | Workspace riêng, quyền filesystem tối thiểu |
| Class name / package / module | Trỏ tới type không dự kiến, trùng tên | Mapping và namespace do server kiểm soát |
| Dynamic import / class loader | Thực thi module top-level/static initialization | Chỉ load artifact đã duyệt; coi load là ranh giới thực thi |
| Error/diagnostic output | Lộ path, source, secret hoặc gây log injection | Chỉ trả mã lỗi phù hợp; log có redaction/quota |

**Không bao giờ lấy đường dẫn compiler, plugin hay source từ một trường HTTP chỉ vì nó là string hợp lệ về cú pháp.** Validation kiểu giúp ngăn input sai, còn quyền chọn chương trình và tài nguyên phải do server quản lý.

### 8.2. Không lẫn runtime compilation với template/rendering

Một template engine, biểu thức OGNL/SpEL/MVEL, query DSL hoặc engine XSLT có thể parse và đánh giá cú pháp riêng. Không phải công cụ nào trong số đó cũng là compiler của ngôn ngữ đa dụng, nhưng nếu input được đưa vào **vị trí biểu thức có quyền**, rủi ro vẫn là injection theo ngữ cảnh.

Ví dụ một cấu hình giao diện cần chèn tên khách hàng:

- **Đúng:** truyền `customerName` như data variable để template renderer thực hiện output encoding.
- **Sai:** nối `customerName` vào *template source* rồi dùng engine có khả năng thực thi biểu thức hoặc gọi method.
- **Sai ở sink khác:** đã bind data đúng nhưng lại chèn HTML output vào DOM bằng một API không an toàn.

Cần biết **expression engine thực sự cho phép gọi những hàm và đối tượng nào**. Không giả định escape dấu `{`, `}`, `$` hoặc dấu nháy sẽ đủ bảo vệ mọi DSL.

### 8.3. “Chặn từ khóa nguy hiểm” không tạo sandbox

Chặn `import`, `require`, `exec`, `open` hay một vài method name bằng regex không đáng tin cậy: ngôn ngữ có alias, cú pháp tương đương, object graph, Unicode, reflection hoặc nhiều đường gọi API khác. Một chương trình vẫn có thể gây vòng lặp vô hạn hoặc tạo dữ liệu quá lớn mà không cần dùng bất kỳ tên hàm bị cấm nào.

**Xây allowlist về tính năng** mạnh hơn blacklist về chuỗi ký tự. Với code đa dụng do user viết, dùng **isolation bằng quyền và tài nguyên**, không chỉ lọc source.

## 9. Nếu bắt buộc chạy code do người dùng viết: thiết kế isolation

Một sản phẩm như online judge, notebook, plugin marketplace hoặc công cụ tự động hóa có thể **cố ý** cho người dùng nộp code. Đây không còn là “làm sao escape input để tránh code injection”, mà là **thực thi chương trình không tin cậy theo mô hình quyền đã định nghĩa**.

Một kiến trúc tham khảo:

```mermaid
flowchart TD
    A["User gửi source"] --> B["Authentication / quota / size limit"]
    B --> C["Job queue có giới hạn"]
    C --> D["Worker cô lập, không có secret"]
    D --> E["Compile trong isolation"]
    E --> F{"Compile thành công?"}
    F -->|"Không"| G["Chẩn đoán đã lọc + output cap"]
    F -->|"Có"| H["Thực thi trong isolation + deadline"]
    H --> I["Thu hồi toàn bộ sandbox / cleanup"]
    G --> I
    I --> J["Kết quả giới hạn + audit"]
```

### Các lớp cần đánh giá

| Lớp | Mục đích |
| --- | --- |
| **Boundary riêng** | Không compile/chạy source user ngay trong process chứa session, DB credential và quyền nội bộ. |
| **Identity** | Worker chạy dưới user/role ít quyền; không cấp root hoặc quyền host không cần thiết. |
| **Filesystem** | Workspace tạm riêng, mount read-only khi có thể, quota và ngăn truy cập host filesystem. |
| **Network** | Mặc định chặn egress/ingress nếu bài toán không yêu cầu; hạn chế DNS/metadata endpoint. |
| **Secrets** | Không đưa token, database credentials, cloud metadata hoặc environment của backend vào worker. |
| **System calls** | Seccomp/AppArmor/SELinux/namespace/VM boundary theo threat model và nền tảng. |
| **Resource quota** | CPU, wall time, RAM, PID, disk, file descriptor, file output, log byte và concurrency; sử dụng cgroup/container/job limits hoặc cơ chế tương đương theo nền tảng. |
| **Artifact provenance** | Toolchain, image và dependency được pin/cập nhật; package fetch có chính sách. |
| **Cleanup** | Thu hồi process tree, container/VM, temp files, handles và trạng thái công việc. |
| **Monitoring** | Audit theo job ID, người gọi, mức tài nguyên; không log source/secret vượt chính sách. |

**Container không phải ranh giới tuyệt đối.** Nếu threat model gồm mã cố ý tìm cách vượt sandbox hoặc chạy đa tenant không đáng tin, cân nhắc isolation mạnh hơn như microVM/VM, worker dùng tài nguyên tách biệt, giới hạn syscall, chính sách cập nhật kernel/runtime và defense in depth. Phải kiểm thử những giả định đó trên hạ tầng thực.

### Biên dịch và thực thi đều cần hạn mức

Ngay cả trước khi code chạy, compiler có thể tiêu thụ tài nguyên lớn với input phức tạp, macro/processor, dependency hay module quá nhiều. Giới hạn source size, dependency graph, số file, CPU/memory, disk, số process và wall-clock budget **cho cả compile lẫn run**.

Nếu compile kết thúc sau deadline nhưng descendant còn hoạt động, job vẫn chưa được thu hồi an toàn. Request HTTP timeout hoặc hủy Promise không mặc nhiên kill process của compiler/runtime. Sử dụng supervisor và policy cleanup phù hợp với hệ điều hành/container.

### Quyền hạn đầu vào, kết quả và retry

- Không dùng đầu vào client để quyết định quyền truy cập dataset. Một chương trình chạy trong sandbox chỉ thấy **những file và dịch vụ đã được chủ sở hữu cho phép**.
- Chuyển dữ liệu vào qua giao diện rõ kiểu; không trao credentials production cho mã không tin cậy.
- Giới hạn và kiểm tra output, tránh gửi stack trace tiết lộ host path hoặc secret.
- Với tác vụ có side effect, dùng môi trường staging và chỉ publish kết quả sau khi xác minh hợp lệ.
- Retry job cần idempotency hoặc chính sách xử lý kết quả dở dang; không tự động chạy lại code không tin cậy vô hạn.

## 10. Kiểm thử runtime compilation và code injection

Kiểm thử phải xác nhận **input được xử lý như dữ liệu hoặc quyền thực thi bị cô lập**, không chỉ xác nhận compiler không báo lỗi. Với các ví dụ thử injection, dùng môi trường test có dữ liệu giả và không cấp quyền tới tài nguyên thật.

| Ca kiểm thử | Input/điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| Chọn policy hợp lệ | `policy=standard` | Gọi đúng hàm server, không chạy compiler/eval. |
| Policy không tồn tại | `policy=arbitrary` | Bị enum/registry từ chối trước execution. |
| Chuỗi giống code | `"return 1 + 1"` ở field tên | Là data string hoặc bị schema từ chối; không trở thành function body. |
| Dấu nháy, ngoặc, ký tự đặc biệt | Input chứa `'`, `"`, `(`, `)`, `;` | Không thay đổi source cố định; không làm thoát literal. |
| DSL operator ngoài tập | `op=callFunction` | Bị AST/schema từ chối. |
| DSL field nhạy cảm | `field=secret` | Bị allowlist và policy phân quyền chặn. |
| DSL sai kiểu | So sánh `total` với object/string | Bị runtime schema từ chối. |
| DSL quá sâu/lớn | Nhiều node lồng nhau | Bị giới hạn depth/node count/complexity. |
| Dynamic eval từ request | Caller gửi raw `expression` | Endpoint bình thường không có eval sink; không chạy source. |
| Compiler option bị điều khiển | Client gửi `compilerFlags`/`classpath` | Không thể thay đổi option/path server. |
| Annotation processor không được duyệt | Một source có processor/plugin độc lập | Không được nạp/chạy trong pipeline tin cậy. |
| Plugin/class do caller tải lên | Source/artifact chưa duyệt | Không được nạp trong backend production. |
| Sandbox thử đọc file ngoài quyền | Mã test truy cập file giả nằm ngoài workspace | Bị từ chối theo filesystem policy. |
| Sandbox thử truy cập network | Mã test gọi endpoint giả ngoài allowlist | Bị network policy chặn. |
| Sandbox thử đọc environment | Mã test liệt kê biến môi trường | Không thấy secret/backend credentials. |
| Code chạy vô hạn | Vòng lặp không kết thúc trong worker | Bị wall-clock/CPU timeout, worker được thu hồi. |
| Source cực lớn | Input vượt size/file/dependency limit | Bị chặn trước hoặc trong worker có quota. |
| Output quá lớn | Chương trình tạo log/output liên tục | Áp byte cap, không làm cạn RAM/disk. |
| Process tree | Code spawn các process phụ trong sandbox | Supervisor/VM cleanup xử lý theo policy. |
| Nhiều job đồng thời | Request vượt quota | Hàng đợi và concurrency limit kiểm soát tài nguyên. |
| Output sang HTML | Dữ liệu chứa markup | HTML sink thực hiện context-aware encoding; không tạo XSS. |
| Second-order injection | Một string giống code đã lưu trong DB | Khi lấy lại vẫn là data; không nối vào dynamic compiler. |

### Kiểm thử đặc tính “source không đổi”

Với một tính năng chỉ cần chọn hàm theo policy, unit test có thể assert trực tiếp danh sách function được gọi, **không có lời gọi compile/eval**. Với DSL, assert parser tạo AST đúng tập node, validation từ chối node ngoài danh sách và evaluator chỉ đọc những field được phép.

```text
Given:
  input là tên policy hoặc rule document có schema
When:
  giá trị chứa dấu nháy hoặc text giống code
Then:
  - không tạo/biên dịch source từ raw input
  - không gọi eval/new Function/exec trên chuỗi input
  - chỉ dispatch tới function/AST node trong allowlist
  - quyền user/tenant được áp dụng trước khi đọc dữ liệu
  - kết quả được giới hạn và encode tại output sink
```

Nếu sản phẩm chủ ý chạy untrusted source, integration test phải kiểm tra **isolation thực tế** trên hạ tầng tương ứng: filesystem, network, secret, CPU/RAM/PID, timeouts, process tree, artifact cleanup và multi-tenant separation. Không chỉ mock sandbox API rồi kết luận an toàn.

## 11. Quan sát, ứng phó sự cố và thay đổi thiết kế

Các dấu hiệu cần điều tra có thể gồm:

- Tần suất cao của yêu cầu chứa `source`, `expression`, `script` ngoài hợp đồng.
- Xuất hiện dynamic compiler/evaluator tại endpoint chỉ nên xử lý data.
- Compiler nhận source hoặc options khác với registry đã phê duyệt.
- Tăng đột biến CPU/RAM tại worker, nhiều tiến trình hoặc job timeout.
- Lỗi compile trả chi tiết đường dẫn nội bộ, classpath, module hoặc source nhạy cảm.
- Tác vụ chạy dưới tài khoản có quá nhiều quyền hoặc thừa biến môi trường chứa secret.

Khi phát hiện một đường code injection:

1. **Ngừng** cho nguồn không tin cậy đi vào compiler/eval/load ở đường không được thiết kế cho chạy code.
2. Xác định phạm vi quyền mà source có thể đạt đến: host, DB, filesystem, network, cloud credentials.
3. Thay source generation bằng data binding/enum/DSL nếu nghiệp vụ không cần mã tùy ý.
4. Nếu tính năng phải chạy code, đưa vào isolation riêng và đánh giá lại threat model.
5. Thêm kiểm thử hồi quy ở cả trust boundary, compiler options và output sink.
6. Rà soát log/telemetry với chính sách bí mật; không phát tán source hoặc token qua báo cáo lỗi.

Một bản vá chỉ blacklist một từ khóa có thể giảm một biểu hiện của lỗi nhưng thường **không sửa ranh giới data/code**. Sửa kiến trúc là hướng bền vững hơn.

## 12. Những hiểu lầm thường gặp

- **“Compile không phải execute nên luôn vô hại.”** Compile có thể dùng nhiều tài nguyên và chạy processor/plugin/macro tùy toolchain.
- **“Code biên dịch thành công tức là an toàn.”** Compiler kiểm tra cú pháp/kiểu, không xác nhận quyền truy cập hoặc chủ đích của chương trình.
- **“Regex chặn `import`/`exec` là đủ.”** Ngôn ngữ có nhiều cú pháp tương đương; blacklist không tạo sandbox.
- **“Hạn chế globals của Python `eval` là một sandbox.”** Không nên dùng cơ chế namespace đơn giản như ranh giới bảo mật cho untrusted Python code.
- **“Node.js `vm` mặc nhiên cô lập code của attacker.”** `vm` không phải cơ chế bảo mật đầy đủ cho mã không tin cậy; cần isolation thực sự theo threat model.
- **“Mã do admin nhập luôn đáng tin.”** Quyền của admin có thể bị chiếm đoạt; policy cho plugin/runtime code vẫn phải phân tách.
- **“Chỉ cần escape chuỗi trước khi nối vào source.”** Không có một escape chung cho expression, literal, identifier, module path và các ngôn ngữ đích.
- **“Đã dùng AST thì tự an toàn.”** AST có node gọi hàm, raw code hoặc truy cập tài nguyên tùy ý vẫn có thể cấp quyền ngoài hợp đồng.
- **“Container đồng nghĩa an toàn tuyệt đối.”** Isolation phụ thuộc kernel, cấu hình mount/network, quyền và khả năng vượt sandbox.
- **“Timeout ngăn code injection.”** Code không mong muốn có thể gây hậu quả trước timeout.
- **“JSON là dữ liệu nên không thể thành code.”** JSON có thể được mapper đưa vào DSL/compiler/templating sink không an toàn.
- **“Output từ compiler/runtime tin cậy cho mọi sink.”** Kết quả vẫn có thể chứa HTML/SQL/template/prompt độc hại cần phòng vệ theo ngữ cảnh tiếp theo.

## 13. Checklist code review: Runtime compilation

1. Có chỗ nào nhận `source`, `expression`, `formula`, `script`, template, plugin hoặc source fragment từ client/file/DB rồi đưa vào compiler, `eval` hoặc loader không?
2. Nghiệp vụ thật sự cần **chạy code tùy ý**, hay chỉ cần data values, enum, rule table, Strategy hoặc DSL có giới hạn?
3. Nếu dùng DSL, grammar/AST, function, field, operator, type và độ phức tạp có allowlist rõ ràng không?
4. Có nguồn input ít tin cậy nào bị nối vào source string trước khi compile, kể cả qua dữ liệu đã lưu (*second-order injection*) không?
5. Compiler options, classpath/module path, annotation processor, plugin, source/output folder và dependency có do server/pipeline đáng tin kiểm soát không?
6. Có phân biệt ranh giới compile, load và execute; có nhận diện code có thể chạy ngay lúc compile/load không?
7. Khi source user thực sự được phép, quá trình compile và run có diễn ra ngoài backend quyền cao, trong worker cô lập không?
8. Worker có bị giới hạn user/role, filesystem, network, secrets, CPU, RAM, PID, disk, output, deadline và concurrency không?
9. Có kiểm tra quyền user/tenant và quyền đọc tài nguyên độc lập với validation/compilation không?
10. Có quy trình cleanup, hủy process tree, quản lý retry/idempotency và cách xử lý kết quả dở dang không?
11. Diagnostics và logs có tránh lộ secret, internal paths, source nhạy cảm; output sang HTML/SQL/template/prompt có được encode/bind theo sink không?
12. Unit/integration test đã chứng minh data không thành code, toolchain options không bị thay đổi và isolation thực sự chặn tài nguyên ngoài quyền chưa?

**Nguyên tắc cốt lõi:** **đừng để dữ liệu ít tin cậy trở thành mã nguồn để biên dịch hoặc thực thi**. Với nghiệp vụ thông thường, chọn **hàm đã biên dịch sẵn, giá trị có schema, enum hoặc DSL giới hạn**. Nếu sản phẩm chủ đích nhận code từ user, hãy coi đó là **một quyền thực thi đặc biệt**, phải tách khỏi backend và được bảo vệ bởi isolation, cấp quyền, hạn mức cùng kiểm thử trên môi trường thực.
