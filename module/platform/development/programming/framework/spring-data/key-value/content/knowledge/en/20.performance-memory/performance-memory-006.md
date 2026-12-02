# Chi phí SpEL và điều kiện sử dụng biên dịch biểu thức

Spring Expression Language (SpEL) cho phép biểu diễn điều kiện và truy cập thuộc tính bằng chuỗi biểu thức. Cách viết này linh hoạt, nhưng có chi phí phân tích cú pháp, tạo evaluation context, truy cập thuộc tính/phương thức và thực thi biểu thức. Với đường xử lý nóng, có thể giảm chi phí bằng cách phân tích biểu thức một lần, tái sử dụng `Expression`, giới hạn context và cân nhắc biên dịch SpEL khi biểu thức được đánh giá thường xuyên, có kiểu dữ liệu ổn định và nằm trong tập cú pháp compiler hỗ trợ.

Trong module `SPRING_DATA_KEY_VALUE`, SpEL có thể xuất hiện ở những thành phần ứng dụng hoặc tích hợp Spring Data có sử dụng expression parser, chẳng hạn logic tùy chỉnh để tạo key, chọn namespace hoặc áp dụng điều kiện. Không nên mặc định mọi thao tác CRUD của `KeyValueTemplate` hay mọi `KeyValueAdapter` đều phân tích và biên dịch SpEL. Chỉ tối ưu đường thực thi thực sự có đánh giá biểu thức.

## 1. Chi phí của SpEL đến từ đâu?

Một lời gọi SpEL thường gồm nhiều giai đoạn, và mỗi giai đoạn có chi phí khác nhau:

| Giai đoạn | Công việc | Tác động hiệu năng |
|---|---|---|
| Parse | Đọc chuỗi, phân tích token và tạo cây biểu thức (AST) | Tốn chi phí khởi tạo; không nên lặp lại cho cùng một biểu thức |
| Chuẩn bị context | Thiết lập root object, variables, property accessors, method resolvers và type converter | Tốn chi phí theo mỗi context nếu tạo mới liên tục |
| Evaluate | Duyệt AST, đọc thuộc tính, gọi phương thức, thực hiện toán tử và chuyển kiểu | Chi phí lặp lại trên mỗi lần đánh giá |
| Compile | Sinh bytecode cho biểu thức đủ điều kiện | Có chi phí khởi tạo và sinh class; có thể giảm chi phí các lần đánh giá sau |
| JIT/runtime | JVM tối ưu bytecode được chạy thường xuyên | Hiệu quả phụ thuộc warm-up, kiểu dữ liệu và hành vi runtime |

Ví dụ, đoạn mã sau parse biểu thức mỗi lần gọi:

```java
import org.springframework.expression.Expression;
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;

public String createKey(CustomerKeyInput input) {
    ExpressionParser parser = new SpelExpressionParser();
    Expression expression = parser.parseExpression("tenant + ':' + customerId");
    return expression.getValue(input, String.class);
}
```

Nếu `createKey` được gọi hàng nghìn lần, ứng dụng phải lặp lại công việc parse không cần thiết. Thường nên parse một lần rồi tái sử dụng `Expression`:

```java
import org.springframework.expression.Expression;
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;

public class CustomerKeyFactory {

    private final Expression expression;

    public CustomerKeyFactory() {
        ExpressionParser parser = new SpelExpressionParser();
        this.expression = parser.parseExpression("tenant + ':' + customerId");
    }

    public String createKey(CustomerKeyInput input) {
        return expression.getValue(input, String.class);
    }
}
```

Ví dụ này loại bỏ parse khỏi đường gọi lặp lại. Nó chưa bật compiler; việc tái sử dụng expression thường là bước tối ưu đầu tiên và cần được đo trước khi thêm biên dịch.

## 2. Phân biệt parse một lần với compile biểu thức

Parse và compile là hai việc khác nhau:

- **Parse một lần:** chuỗi được chuyển thành đối tượng `Expression`/AST một lần. Các lần gọi sau tái sử dụng cây biểu thức nhưng vẫn có thể đánh giá theo chế độ interpreted.
- **Compile:** SpEL compiler dùng thông tin kiểu thu được trong quá trình đánh giá để sinh bytecode cho một số biểu thức. Các lần đánh giá sau có thể chạy mã đã biên dịch thay vì đi qua toàn bộ cơ chế interpreted.

Vì vậy, không cần bật compiler chỉ để tránh parse lặp lại. Nếu ứng dụng chỉ parse một lần nhưng đánh giá ít, interpreted mode có thể đã đủ. Compiler phù hợp hơn khi cùng một biểu thức được đánh giá rất nhiều lần và chi phí evaluate thực sự đáng kể.

## 3. Ba chế độ của SpEL compiler

SpEL cung cấp enum `SpelCompilerMode` với ba chế độ chính:

| Chế độ | Hành vi khái quát | Khi cân nhắc |
|---|---|---|
| `OFF` | Không biên dịch biểu thức; đánh giá theo interpreted mode | Biểu thức ít được gọi, không ổn định kiểu hoặc cần hành vi interpreted dễ dự đoán |
| `IMMEDIATE` | Cố gắng biên dịch sớm sau khi có đủ thông tin từ quá trình đánh giá | Biểu thức có kiểu ổn định và ứng dụng muốn nhận lỗi nếu đường compiled không thực thi được |
| `MIXED` | Ban đầu đánh giá interpreted, sau đó thử biên dịch khi đạt điều kiện nội bộ; có thể quay lại interpreted nếu compiled execution thất bại | Đường nóng cần tối ưu nhưng muốn có cơ chế fallback |

`OFF` là lựa chọn mặc định nếu không cấu hình compiler mode. Với `MIXED`, ngưỡng và chi tiết thử biên dịch là hành vi implementation; không nên viết logic ứng dụng phụ thuộc vào một số lần đánh giá cố định.

### Khác biệt quan trọng giữa `IMMEDIATE` và `MIXED`

Trong `MIXED`, nếu biểu thức đã biên dịch không chạy được trong một tình huống runtime, SpEL có thể quay về interpreted mode. Trong `IMMEDIATE`, lỗi khi thực thi biểu thức compiled được chuyển lên caller thay vì tự động chạy lại interpreted theo cùng cách. Khác biệt này quan trọng với biểu thức có side effect: chạy lại một biểu thức sau khi compiled execution đã bắt đầu có thể lặp lại một phần tác động.

Vì vậy, biểu thức dùng cho compiler nên có tính toán thuần, không ghi dữ liệu, không tăng bộ đếm, không gửi thông điệp và không gọi phương thức có side effect. SpEL thường phù hợp nhất với việc đọc dữ liệu và tính giá trị.

## 4. Cấu hình compiler bằng `SpelParserConfiguration`

Có thể cấu hình compiler mode khi tạo `SpelExpressionParser`:

```java
import org.springframework.expression.Expression;
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.SpelCompilerMode;
import org.springframework.expression.spel.SpelParserConfiguration;
import org.springframework.expression.spel.standard.SpelExpressionParser;

public class CustomerKeyFactory {

    private final Expression expression;

    public CustomerKeyFactory() {
        SpelParserConfiguration configuration =
                new SpelParserConfiguration(
                        SpelCompilerMode.MIXED,
                        CustomerKeyInput.class.getClassLoader()
                );

        ExpressionParser parser = new SpelExpressionParser(configuration);
        this.expression = parser.parseExpression("tenant + ':' + customerId");
    }

    public String createKey(CustomerKeyInput input) {
        return expression.getValue(input, String.class);
    }
}
```

`CustomerKeyInput` là lớp dữ liệu đầu vào do ứng dụng định nghĩa, có getter `getTenant()` và `getCustomerId()`. ClassLoader được truyền vào để compiler có thể tạo và nạp class bytecode tương ứng. Trong ứng dụng có classloader riêng, plugin hoặc môi trường container, cần bảo đảm classloader nhìn thấy các kiểu mà biểu thức tham chiếu.

Nếu muốn kiểm tra baseline interpreted, đổi `SpelCompilerMode.MIXED` thành `SpelCompilerMode.OFF`. Chỉ nên chuyển sang `IMMEDIATE` hoặc `MIXED` sau khi đã đo và xác minh biểu thức thuộc tập được compiler hỗ trợ.

## 5. Điều kiện để biểu thức có thể biên dịch hiệu quả

SpEL compiler không phải trình biên dịch cho toàn bộ ngôn ngữ SpEL. Nó hỗ trợ một tập biểu thức nhất định và dựa vào thông tin kiểu thu được trong quá trình interpreted evaluation.

Những điều kiện thuận lợi gồm:

- Root object có kiểu ổn định giữa các lần đánh giá.
- Thuộc tính được truy cập có kiểu nhất quán và có thể xác định.
- Method được gọi có chữ ký ổn định, không thay đổi kiểu đối số/kết quả giữa các lần.
- Property accessor và method resolution tương thích với cách compiler tạo mã.
- Biểu thức dùng các toán tử/cấu trúc nằm trong tập compiler hỗ trợ.
- Các lớp được tham chiếu có thể truy cập từ classloader của compiler.
- Biểu thức không phụ thuộc vào thay đổi runtime khiến giả định kiểu đã biên dịch mất hiệu lực.

Biểu thức đơn giản như truy cập property, thực hiện phép toán số học/logic hoặc kết hợp chuỗi thường là ứng viên dễ đánh giá hơn biểu thức phụ thuộc resolver tùy chỉnh, cấu trúc động hoặc thao tác phức tạp. Tuy nhiên, không nên coi ví dụ cú pháp là danh sách bảo đảm hỗ trợ cho mọi phiên bản Spring Framework.

Compiler có thể từ chối một biểu thức không hỗ trợ hoặc không thể tạo bytecode tương thích. Khi đó, ứng dụng cần chấp nhận interpreted execution hoặc thay đổi cách biểu diễn biểu thức. Hãy kiểm tra tài liệu đúng phiên bản Spring Framework trong dự án.

## 6. Kiểu dữ liệu thay đổi có thể làm compiled expression thất bại

Compiler sử dụng thông tin kiểu thu được từ quá trình đánh giá. Nếu lần đầu root object có một kiểu hoặc property trả về một kiểu, nhưng lần sau kiểu đó thay đổi, mã compiled có thể không còn phù hợp.

Ví dụ một biểu thức truy cập `customer.address.city` có thể được đánh giá với `address` luôn là `Address`. Nếu một lần đánh giá khác đưa vào object có kiểu không tương thích hoặc `address` là null ở một vị trí không được xử lý phù hợp, compiled execution có thể thất bại.

Các yếu tố cần kiểm tra:

1. Cùng một `Expression` có được dùng cho nhiều loại root object khác nhau không?
2. Property có thể đổi kiểu theo dữ liệu runtime hoặc proxy class không?
3. Property lồng nhau có thể null không?
4. Method overload có thể được chọn khác nhau theo kiểu đối số không?
5. Property accessor tùy chỉnh có hành vi khác reflection accessor mặc định không?
6. Biểu thức có sử dụng biến hoặc function với kiểu giá trị thay đổi không?

Nếu kiểu đầu vào không ổn định, có thể tách expression theo loại root, chuẩn hóa dữ liệu trước khi evaluate hoặc giữ `OFF`. Không nên dùng một compiled expression chung cho nhiều shape dữ liệu khác nhau mà không kiểm thử.

## 7. Dùng `EvaluationContext` đúng cách

`EvaluationContext` cung cấp root object, variables, functions, property accessors, method resolvers và type converter cho quá trình đánh giá. Tạo context phức tạp cho mỗi lần gọi cũng có chi phí.

Ví dụ với variable:

```java
import java.math.BigDecimal;

import org.springframework.expression.Expression;
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.StandardEvaluationContext;

public class CustomerPolicyEvaluator {

    private final Expression expression;

    public CustomerPolicyEvaluator() {
        ExpressionParser parser = new SpelExpressionParser();
        this.expression = parser.parseExpression("balance >= #minimum");
    }

    public boolean canProceed(CustomerBalance customer, BigDecimal minimum) {
        StandardEvaluationContext context =
                new StandardEvaluationContext(customer);
        context.setVariable("minimum", minimum);

        Boolean result = expression.getValue(context, Boolean.class);
        return Boolean.TRUE.equals(result);
    }
}
```

`CustomerBalance` là kiểu ứng dụng có property `balance`. Ví dụ tạo context riêng cho mỗi lần gọi để không chia sẻ biến `minimum` có thể thay đổi giữa các luồng.

Nếu context có cấu hình tĩnh, có thể tối ưu bằng cách tái sử dụng phần cấu hình bất biến hoặc factory tạo context. Tuy nhiên, không nên chia sẻ một `StandardEvaluationContext` mutable giữa nhiều luồng khi mỗi lần gọi cần gán variables khác nhau. Việc tái sử dụng context phải có quy tắc thread-safety rõ ràng.

## 8. `StandardEvaluationContext` và `SimpleEvaluationContext`

Hai loại context phục vụ các mức tính năng khác nhau:

| Context | Đặc điểm | Khi phù hợp |
|---|---|---|
| `StandardEvaluationContext` | Cung cấp nhiều khả năng SpEL, gồm truy cập type, method và cơ chế resolver có thể mở rộng | Biểu thức nội bộ cần tính năng đầy đủ và được kiểm soát chặt |
| `SimpleEvaluationContext` | Giới hạn các tính năng để phục vụ data binding/property access an toàn hơn | Biểu thức chỉ cần đọc hoặc cập nhật property theo tập khả năng giới hạn |

Không nên chọn `StandardEvaluationContext` chỉ vì nó có nhiều tính năng hơn. Nếu biểu thức chỉ đọc một số property, context giới hạn giúp thu hẹp bề mặt thực thi. Cần cấu hình đúng property accessor và quyền đọc/ghi cần thiết.

Biên dịch biểu thức không làm context an toàn hơn. Nếu expression được tạo từ input không tin cậy, việc bật compiler không ngăn người dùng gọi phương thức hoặc truy cập kiểu ngoài ý muốn. Hãy giới hạn cú pháp, resolver, accessor và kiểu dữ liệu ngay từ đầu.

## 9. Cache Expression và giới hạn kích thước cache

Parse một lần là tối ưu cơ bản. Nếu ứng dụng có nhiều biểu thức cấu hình, có thể lưu `Expression` trong cache theo chuỗi biểu thức hoặc mã cấu hình.

Một cache nên có các thuộc tính:

- Key ổn định, ví dụ expression string đã chuẩn hóa hoặc ID cấu hình.
- Kích thước giới hạn để tránh người dùng tạo vô hạn biểu thức và làm tăng heap.
- Chính sách hết hạn hoặc invalidation khi cấu hình thay đổi.
- Phân tách expression có root type hoặc context semantics khác nhau nếu cần.
- Metrics về hit/miss, số expression và lỗi parse.

Không nên cache `EvaluationContext` có state theo request cùng với `Expression`. Thông thường cache expression đã parse, còn root object và variables được cung cấp theo lần đánh giá. Nếu expression phụ thuộc root type cụ thể, có thể dùng cache riêng theo loại hoặc compile mode phù hợp.

## 10. Khi nào compiler đáng sử dụng?

Biên dịch có chi phí khởi tạo. Lợi ích chỉ xuất hiện khi tiết kiệm ở các lần evaluate sau đủ bù chi phí compile và class generation.

| Tình huống | Khuyến nghị |
|---|---|
| Expression chỉ chạy một lần khi khởi động | Giữ interpreted; compiler thường không đáng chi phí |
| Expression được parse lại mỗi request | Parse một lần/cache trước; chưa cần bật compiler ngay |
| Expression đơn giản, chạy rất thường xuyên, root type ổn định | Đo thử `MIXED` hoặc `IMMEDIATE` |
| Expression có root object thay đổi kiểu liên tục | Ưu tiên `OFF` hoặc tách expression theo kiểu |
| Expression dùng resolver/accessor tùy chỉnh phức tạp | Kiểm tra compiler support; thường cần benchmark kỹ hoặc giữ interpreted |
| Expression chứa side effect | Tránh compile/fallback có thể làm thay đổi số lần tác động |
| Expression do người dùng cung cấp | Không dùng compile như biện pháp bảo mật; giới hạn khả năng và xác thực input |
| Expression ít được gọi hoặc không nằm trong hot path | Giữ cấu hình đơn giản, chưa bật compiler |

## 11. Áp dụng trong ứng dụng Spring Data KeyValue

Trong ứng dụng KeyValue, trước khi tối ưu SpEL, hãy xác định chính xác biểu thức được đánh giá ở đâu:

- Nếu custom keyspace resolver dùng SpEL để tạo namespace, đo số lần resolver được gọi và khả năng cache kết quả theo kiểu entity/tenant.
- Nếu custom repository dùng SpEL cho policy hoặc điều kiện, xác định expression có được đánh giá mỗi lần truy vấn hay chỉ khi khởi tạo cấu hình.
- Nếu custom adapter dùng SpEL để tạo key, kiểm tra expression có nằm trên mọi thao tác `get`/`put`/`delete` hay không.
- Nếu Spring Data module khác sử dụng SpEL trong annotation hoặc query, kiểm tra module đó có cung cấp parser/compiler configuration cho expression tương ứng hay không.

Không phải mọi annotation có thể chứa chuỗi hoặc placeholder đều là SpEL. Cũng không phải mọi expression do Spring Data nội bộ tạo đều sử dụng parser mà ứng dụng tự cấu hình. Trước khi bật compiler, xác định đúng `ExpressionParser` và điểm cấu hình có hiệu lực.

Ví dụ custom component dùng expression đã parse một lần để tạo key:

```java
import org.springframework.expression.Expression;
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.SpelCompilerMode;
import org.springframework.expression.spel.SpelParserConfiguration;
import org.springframework.expression.spel.standard.SpelExpressionParser;

public class TenantKeyResolver {

    private final Expression keyExpression;

    public TenantKeyResolver() {
        SpelParserConfiguration configuration =
                new SpelParserConfiguration(
                        SpelCompilerMode.MIXED,
                        TenantKeyInput.class.getClassLoader()
                );

        ExpressionParser parser = new SpelExpressionParser(configuration);
        this.keyExpression = parser.parseExpression("tenantId + ':' + entityId");
    }

    public String resolve(TenantKeyInput input) {
        return keyExpression.getValue(input, String.class);
    }
}
```

`TenantKeyInput` cần có getter cho `tenantId` và `entityId`. Đây là ví dụ custom code; Spring Data KeyValue không tự động tạo hoặc áp dụng resolver này. Ứng dụng phải đăng ký component và gọi nó trong adapter/resolver của mình.

## 12. Đo hiệu năng đúng cách

Không nên quyết định bật compiler chỉ dựa trên cảm giác hoặc một lần chạy stopwatch. Benchmark cần so sánh cùng biểu thức, cùng input, cùng context và cùng JVM conditions.

Một phép đo có ý nghĩa nên tách riêng:

1. Chi phí parse một expression.
2. Chi phí evaluate interpreted sau khi parse.
3. Chi phí evaluate với compiler `MIXED` sau warm-up.
4. Chi phí evaluate với compiler `IMMEDIATE` nếu phù hợp.
5. Chi phí tạo `EvaluationContext` và gán variables.
6. Chi phí lookup trong cache expression nếu ứng dụng có nhiều expression.

Khi benchmark:

- Dùng JMH hoặc harness có warm-up và nhiều iteration.
- Giữ input tương đương giữa các mode.
- Tránh benchmark một lần ngay sau khi JVM khởi động.
- Tách compile/warm-up khỏi throughput steady-state.
- Đo allocation và GC, không chỉ thời gian trung bình.
- Thử cả kiểu dữ liệu bình thường, null và kiểu đầu vào thay đổi nếu nghiệp vụ có các trường hợp đó.
- Đo toàn bộ request/repository path để biết SpEL chiếm bao nhiêu phần trăm latency thực tế.

Nếu SpEL chỉ chiếm một phần rất nhỏ so với truy cập backend, tối ưu expression có thể không tạo khác biệt đáng kể cho request tổng thể.

## 13. Lỗi và dấu hiệu cần theo dõi

| Dấu hiệu | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Parse lặp lại và CPU tăng | Tạo parser/Expression trong mỗi lần gọi | Parse một lần hoặc cache expression có giới hạn |
| Compiler không tạo được bytecode | Expression dùng cú pháp hoặc accessor ngoài tập hỗ trợ | Giữ interpreted hoặc viết lại biểu thức đơn giản hơn |
| Compiled expression lỗi khi runtime | Kiểu root/property thay đổi so với thông tin lúc compile | Chuẩn hóa kiểu, tách expression theo type hoặc đổi mode |
| `MIXED` quay lại interpreted | Compiled execution thất bại | Kiểm tra log/điều kiện kiểu và biểu thức; không giả định compiler luôn giữ trạng thái compiled |
| Tăng memory/class count | Nhiều expression động được compile hoặc cache không giới hạn | Giới hạn số expression, dùng key cấu hình ổn định và theo dõi classloader |
| Listener hoặc resolver chạy chậm | Context/accessor hoặc method resolver tốn chi phí | Profile từng bước và giảm logic trong expression |
| Kết quả khác nhau giữa môi trường | ClassLoader, kiểu proxy hoặc cấu hình conversion khác nhau | Kiểm tra class visibility và cấu hình evaluation context |

## 14. Bảo mật và độ tin cậy

SpEL có thể cung cấp khả năng truy cập thuộc tính, gọi method, tham chiếu type hoặc thực hiện biểu thức mạnh tùy `EvaluationContext`. Nếu expression đến từ cấu hình do người dùng kiểm soát hoặc input bên ngoài, cần coi nó là một ngôn ngữ có khả năng thực thi.

Các nguyên tắc:

- Không cho phép người dùng gửi biểu thức tùy ý vào `StandardEvaluationContext` đầy đủ quyền.
- Ưu tiên biểu thức được định nghĩa và review trong ứng dụng.
- Dùng `SimpleEvaluationContext` hoặc accessor/resolver giới hạn khi phù hợp với nhu cầu.
- Whitelist property và method được phép truy cập.
- Giới hạn độ dài expression và số lượng expression có thể parse/cache.
- Không đặt secret hoặc object có quyền truy cập tài nguyên nhạy cảm làm root object.
- Không cho phép side effect trong expression dùng cho key resolution hoặc policy evaluation.

Compiler chỉ thay đổi cách thực thi; nó không phải sandbox và không thay thế kiểm soát quyền.

## 15. Ghi nhớ

- SpEL có chi phí parse, tạo context, evaluate và có thể có thêm chi phí compile/class generation.
- Parse expression một lần và tái sử dụng thường là tối ưu đầu tiên; compile là bước riêng để giảm chi phí evaluate lặp lại.
- `OFF` là mặc định; `IMMEDIATE` biên dịch sớm, còn `MIXED` bắt đầu interpreted rồi thử compile và có thể fallback khi compiled execution thất bại.
- Compiler chỉ hỗ trợ một tập biểu thức; nó cần thông tin kiểu ổn định và classloader nhìn thấy các kiểu được tham chiếu.
- Root object, property, method và accessor thay đổi giữa các lần đánh giá có thể làm compiled expression không còn phù hợp.
- Biểu thức nên thuần, tránh side effect; không dựa vào fallback để thực thi lại một hành động nghiệp vụ.
- Cache `Expression` có giới hạn; không chia sẻ context mutable giữa các request/threads nếu variables thay đổi.
- Chỉ tối ưu SpEL tại điểm thực sự được đánh giá trong ứng dụng KeyValue; không mặc định mọi CRUD hoặc adapter đều dùng SpEL.
- Benchmark sau warm-up trên đường chạy thực tế và so sánh latency, allocation cùng chi phí toàn request trước khi bật compiler.
- Biên dịch không phải biện pháp bảo mật; expression không tin cậy cần context và khả năng truy cập được giới hạn.

