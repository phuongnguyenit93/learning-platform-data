# Chạy đối chứng toàn phạm vi khi nghi ngờ kết quả tăng dần

Phân tích tĩnh Java có thể tiết kiệm nhiều thời gian bằng cách **tái sử dụng kết quả cũ và chỉ phân tích lại phần chịu ảnh hưởng của thay đổi**. Cơ chế này thường được gọi là *phân tích tăng dần* (*incremental analysis*). Trong dự án có hàng nghìn class, nhiều module, đồ thị lời gọi phức tạp và các luật phân tích dữ liệu liên phương thức, việc không phải tính lại toàn bộ sau mỗi lần sửa source đem lại lợi ích rất lớn.

Tuy nhiên, một thay đổi nhỏ trong **thân phương thức**, **contract/annotation**, **source-sink model**, **classpath**, **cấu trúc kế thừa** hoặc **cấu hình luật** có thể làm những facts đã lưu trở nên lỗi thời. Nếu không vô hiệu hóa và tính lại đúng các phần phụ thuộc, analyzer có thể **bỏ sót cảnh báo** (*false negative*) hoặc **giữ cảnh báo không còn hợp lệ** (*stale finding*). Khi nghi ngờ điều đó, phép kiểm tra đáng tin cậy là **chạy đối chứng toàn phạm vi** (*full-scope control run*) trên cùng phiên bản mã.

Bài học thuộc chương **Tối ưu phân tích**, mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Chúng ta sẽ tìm hiểu quan hệ giữa incremental compilation và incremental static analysis, cách nhận diện cache invalidation sai, thiết kế phép đối chứng có kiểm soát, đọc chênh lệch findings, rồi quyết định thời điểm cần quét toàn phạm vi trong IDE, build và CI.

**Nguyên tắc xuyên suốt:** Tốc độ chỉ là một chiều của tối ưu. Để dùng incremental analysis cho những quyết định chất lượng hoặc bảo mật, cần có bằng chứng rằng **kết quả quan trọng của nó tương đương kết quả full-scope trong phạm vi và điều kiện được cam kết**.

## 1. Mô hình hóa hai chế độ phân tích

Giả sử:

- `C` là revision mã nguồn và bytecode cần kiểm tra.
- `E` là môi trường: JDK, dependency, classpath, generated source và entry points.
- `R` là bộ rule cùng model, threshold và cấu hình.
- `P` là phạm vi gồm những file, class và method thuộc trách nhiệm phân tích.

Một phép phân tích toàn phạm vi có dạng khái niệm:

~~~text
FULL(C, E, R, P)
    -> raw findings trong P
~~~

Phép phân tích tăng dần sử dụng thêm state từ lần trước và tập thay đổi:

~~~text
INCREMENTAL(C, E, R, P, previousState, changeSet)
    -> findings hoặc delta findings
~~~

Sau khi **tái dựng tập findings đầy đủ** nếu đầu ra là delta, và **chuẩn hóa identity** của từng finding, một tính chất mong muốn là:

~~~text
normalize(INCREMENTAL(...)) ~= normalize(FULL(...))
~~~

Ký hiệu `~=` nghĩa là **tương đương theo hợp đồng của bộ phân tích**, không bắt buộc chuỗi JSON giống nhau từng byte. Timestamp, thứ tự bản ghi, vị trí hiển thị hoặc fingerprint có thể khác; quan trọng là các vấn đề được phát hiện có khác biệt về ý nghĩa hay không.

Nếu một tool cố ý cam kết rằng chế độ incremental chỉ kiểm tra file đổi, không cung cấp reconstructed full set, ta **không được** đòi nó trả full results như một công cụ có incremental dependency tracking. Trước khi so sánh, phải đọc **phạm vi được cam kết của từng chế độ**.

## 2. Ba loại “tăng dần” dễ bị nhầm

| Thuật ngữ | Thứ được tái sử dụng | Điều không tự bảo đảm |
| --- | --- | --- |
| **Incremental compilation** | Artifact biên dịch, thông tin phụ thuộc compile | Những facts phân tích nullness/taint của caller đã được cập nhật |
| **Incremental static analysis** | CFG, data-flow facts, method summaries, call graph hoặc findings | Invalidation mọi dependency đã đúng |
| **Incremental reporting** | Baseline và trạng thái issue để chỉ hiển thị mới/thay đổi | Số cảnh báo hiển thị chính là số raw findings toàn repo |

Ví dụ, Gradle có thể không biên dịch lại một caller vì chữ ký callee không đổi, trong khi một taint checker vẫn cần tính lại caller do **giá trị trả về của callee đã thay đổi về mặt ngữ nghĩa**.

Một nền tảng CI có thể đã phân tích toàn bộ bytecode nhưng chỉ hiển thị **new-code findings**. Việc trang pull request hiện 0 warning không nói được analyzer đã quét bao nhiêu class, hoặc toàn repo có bao nhiêu finding cũ.

### Chốt cách so trước khi đo

Phải phân biệt:

~~~text
A. Analyzer raw full result set
B. Analyzer delta: added / removed / updated
C. Reconstructed full set after applying delta
D. UI result after baseline / suppression / filters
E. Quality-gate violations
~~~

Chỉ so A với A, hoặc so C với A khi đã xác minh cách tái dựng. **Không lấy D hoặc E để làm bằng chứng trực tiếp về mức đầy đủ của data-flow analysis.**

## 3. Phép tối ưu thực sự dựa vào dependency tracking

Một phân tích Java có thể tính:

- AST, symbol, type resolution.
- Đồ thị luồng điều khiển (CFG).
- Use-def chains, SSA hoặc các data-flow facts.
- Return/exception/side-effect summaries của phương thức.
- Call graph, targets của lời gọi đa hình, callback.
- Points-to/alias và trạng thái field/heap.
- Taint source, propagation, sanitizer và sink.
- Typestate như OPEN/CLOSED của tài nguyên.
- Findings cùng rule, location, trace, fingerprint.

Phân tích tăng dần cố giữ kết quả **không bị ảnh hưởng** và tính lại phần có dependency với `changeSet`.

~~~mermaid
flowchart LR
    C["Revision trước"] --> A["Phân tích và lưu facts"]
    A --> K["Cache summaries / results"]
    D["Change set hiện tại"] --> I["Xác định ảnh hưởng"]
    K --> V["Tái sử dụng phần còn hợp lệ"]
    I --> V
    V --> N["Recompute phần invalidated"]
    N --> F["Findings của revision hiện tại"]
~~~

Điểm khó là **xác định đúng quan hệ phụ thuộc**, chứ không chỉ phát hiện file nào mới có timestamp khác.

### Bất biến của việc tái sử dụng

Một fact chỉ nên được dùng lại nếu những giả định cần thiết của nó vẫn đúng:

~~~text
summary(method) có thể phụ thuộc:
  source body + resolved symbols
  annotation + external contracts
  callee summaries
  reachable implementations / call graph
  heap and alias assumptions
  source-sink/sanitizer models
  rule configuration + analyzer version
  JDK/classpath and generated artifacts
~~~

Đây là **danh mục khái niệm**, không phải mọi checker đều có đúng tất cả các dependency. Một rule AST thuần cục bộ có thể chỉ cần nút syntax và symbol; một taint analyzer liên phương thức có thể cần nhiều tầng summary.

## 4. Khi một file thay đổi, finding ở file khác có thể đổi

Xét hai class Java:

~~~java
// NameProvider.java — revision 1
final class NameProvider {
    static String load(boolean missing) {
        return "ready";
    }
}
~~~

~~~java
// NameController.java — KHÔNG thay đổi giữa hai revision
final class NameController {
    static int length(boolean missing) {
        return NameProvider.load(missing).length();
    }
}
~~~

Ở revision 1, `NameProvider.load` luôn trả non-null, nên call site `length()` không gây NPE do giá trị trả về trong mô hình này.

Bây giờ developer **chỉ sửa `NameProvider.java`**:

~~~java
// NameProvider.java — revision 2
final class NameProvider {
    static String load(boolean missing) {
        return missing ? null : "ready";
    }
}
~~~

Với `missing == true`, method trả `null`, rồi `NameController.length` dereference null. **Caller không hề sửa nhưng nguy cơ mới nằm trong caller.**

Một analyzer nullness liên phương thức có thể mô hình hóa:

~~~mermaid
flowchart TD
    A["NameProvider.load thay đổi"] --> B["Return nullness summary đổi"]
    B --> C["Invalidate facts ở caller"]
    C --> D["Analyze NameController.length lại"]
    D --> E["Potential NPE tại .length()"]
~~~

Nếu cache tăng dần vẫn giữ summary `always non-null` và không invalidate caller, finding có thể bị bỏ sót. Nếu full-scope analysis dùng cùng checker phát hiện NPE mà incremental không phát hiện, đó là một **chênh lệch cần điều tra**.

**Không nên tuyên bố mọi analyzer đều có thể tìm ra NPE này.** Một checker chỉ kiểm tra trong cùng method có thể bỏ qua nó ở cả hai chế độ; điều đó nói về **năng lực của rule**, không tự là lỗi incremental.

## 5. Đường ngược: warning vẫn tồn tại sau khi đã sửa

Giả sử revision 2 ở trên đã bị analyzer báo lỗi ở caller. Developer sửa callee thành:

~~~java
final class NameProvider {
    static String load(boolean missing) {
        return missing ? "unknown" : "ready";
    }
}
~~~

Nếu cả hai đường đều trả non-null, warning NPE cũ ở `NameController.length` không còn phù hợp với model.

Một incremental engine giữ nguyên warning vì không xóa kết quả phụ thuộc có thể tạo **stale finding**; full-scope analysis hoàn chỉnh có thể không báo nữa.

| Thay đổi code | Full đúng theo ví dụ | Incremental lỗi thời |
| --- | --- | --- |
| Callee bắt đầu trả null | Báo NPE ở caller | Không báo: nguy cơ FN |
| Callee thôi trả null | Không báo NPE đó | Vẫn báo: stale FP |
| Rule bị tắt | Không có finding của rule | Giữ finding cũ |
| File bị xóa | Không còn finding trong file | Vẫn hiển thị marker cũ |
| Severity rule đổi | Mức mới | Giữ severity cũ |

Như vậy phép đối chứng cần kiểm tra **cả finding bị thiếu và finding thừa**, chứ không chỉ tổng số findings có tăng hay không.

## 6. Thân method thay đổi dù ABI không đổi

Chữ ký:

~~~java
static String load(boolean missing)
~~~

không đổi trước và sau khi chỉnh `return`. Một incremental compiler có thể chỉ biên dịch class được sửa mà không biên dịch lại consumer vì **binary/API signature** vẫn tương thích.

Nhưng một phân tích nullness hoặc taint quan tâm **ngữ nghĩa** của callee:

- Có trả null không?
- Có thể ném exception mới không?
- Có thay đổi field của object caller sở hữu không?
- Có chuyển ownership của stream không?
- Có trả dữ liệu chưa tin cậy không?
- Có gọi callback hoặc method khác không?

Do đó, **phụ thuộc của static analysis không nhất thiết trùng phụ thuộc ABI của compiler**. Không thể dùng việc caller không cần recompile để kết luận caller không cần reanalyze.

## 7. Class hierarchy và lời gọi đa hình cũng phải invalidate

Một Java interface:

~~~java
interface Processor {
    String process(String input);
}

final class DefaultProcessor implements Processor {
    @Override
    public String process(String input) {
        return "ok";
    }
}
~~~

Sau đó có implementation mới:

~~~java
final class NullableProcessor implements Processor {
    @Override
    public String process(String input) {
        return null;
    }
}
~~~

Một caller làm:

~~~java
static int processLength(Processor processor, String input) {
    return processor.process(input).length();
}
~~~

có thể bị NPE nếu runtime receiver là `NullableProcessor`. Thêm class mới có thể làm thay đổi **tập possible call targets** của những lời gọi cũ.

Nếu incremental call graph không đưa implementation mới vào tập reachability phù hợp, phân tích liên phương thức có thể bỏ sót đường lỗi. Ngược lại, một công cụ với mô hình open-world hoặc contract đặc biệt có thể xử lý khác.

**Khi đối chứng:** ghi rõ call graph resolution, entry points và assumptions về các implementation runtime. Không phải mọi class có mặt trên classpath đều chắc chắn reachable trong ứng dụng.

## 8. Taint: thay đổi helper làm biến động cảnh báo ở SQL sink

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class InputService {
    static String normalize(String input) {
        return input.trim();
    }
}

final class QueryService {
    static void find(Statement statement, String fromRequest)
            throws SQLException {
        String name = InputService.normalize(fromRequest);
        String sql = "SELECT id FROM users WHERE name = '" + name + "'";
        statement.executeQuery(sql);
    }
}
~~~

Giả sử `fromRequest` bắt nguồn từ HTTP request chưa tin cậy. Đường dữ liệu đi từ source qua helper rồi nối thành SQL ở sink.

Việc gọi `trim()` **không phải bảo vệ chống SQL injection**: nó chỉ loại khoảng trắng đầu/cuối, không ngăn dữ liệu trở thành cú pháp SQL. Cần dùng parameter binding, ví dụ `PreparedStatement` với placeholder cho giá trị dữ liệu.

Những thay đổi có thể làm taint finding đổi dù `QueryService` không sửa:

1. Helper bắt đầu trả nguyên input thay vì hằng an toàn.
2. Một annotation hoặc source model xác định input chưa tin cậy.
3. Sanitizer model bị chỉnh vì trước đây quá lạc quan.
4. Sink model bắt đầu nhận diện overload của `executeQuery`.
5. Call graph kết nối thêm một callback tới helper.
6. Library version thay semantics hoặc hợp đồng xử lý dữ liệu.

Cache taint có thể phụ thuộc **model và contract** ngoài source. Khi model thay đổi, việc chỉ kiểm tra file vừa sửa là không đủ.

### Full-vs-incremental không tự phát hiện mọi lỗ hổng

Nếu cả hai chế độ cùng sử dụng **model sanitizer sai**, cả hai có thể cùng bỏ sót SQL injection. Sự bằng nhau của hai tập finding chỉ chứng minh **tính nhất quán theo model**, không bảo đảm model an toàn.

## 9. Annotation, bytecode và generated artifacts

Các thay đổi không nằm trong thân method cũng có thể ảnh hưởng facts:

| Nguồn thay đổi | Ví dụ | Ảnh hưởng |
| --- | --- | --- |
| Annotation | `@Nullable` ở return type | Nullness ở caller |
| External model | Đổi contract thư viện | Data flow/taint/ownership |
| Generated source | Sinh lại OpenAPI client | API, call targets và logic |
| Dependency JAR | Nâng version | Bytecode, method bodies, annotations |
| JDK/toolchain | Đổi compiler hoặc API library | Types, AST/bytecode, semantics |
| Rule pack | Bật checker mới | Toàn bộ phạm vi rule |
| Config threshold | Đổi mức cảnh báo | Findings và quality gate |
| Source set | Chuyển class giữa main/test | Scope và entry points |

Ví dụ một contract:

~~~java
// Cần dependency annotation và checker hỗ trợ semantics tương ứng.
import org.jspecify.annotations.Nullable;

interface Lookup {
    @Nullable String find(String key);
}
~~~

JSpecify `@Nullable` không tự động khiến javac cưỡng chế nullness. Một checker hiểu annotation này có thể cần phân tích lại các call sites, dù class caller không đổi.

Generated source cũng cần được đồng bộ với bytecode. Full scan trên `.class` cũ và incremental scan trên `.java` mới **không phải hai run cùng đầu vào**.

## 10. Dấu hiệu nào khiến cần chạy đối chứng?

Một số tín hiệu thường gặp:

- Cảnh báo lẽ ra phải xuất hiện ở caller sau khi callee đổi contract nhưng vẫn vắng mặt.
- Cảnh báo vẫn còn dù đường gây lỗi đã bị loại bỏ.
- IDE và CI có khác biệt lớn sau cùng một thay đổi.
- Kết quả đổi mạnh khi build sạch hoặc làm mới index.
- Thêm override/implementation nhưng analysis không cập nhật call graph.
- Nâng dependency, JDK, generator hoặc rule pack và số finding biến động bất thường.
- Analyzer log cảnh báo cache schema mismatch hoặc incomplete state.
- Thay annotation/sanitizer model nhưng findings ở nơi phụ thuộc không đổi.
- Xóa file hoặc method mà báo cáo vẫn giữ warning.
- Đổi một dòng source làm mất hàng loạt findings không có lý do rõ ràng.
- Kết quả chỉ xuất hiện sau khi developer mở hoặc sửa đúng file chứa sink.
- PR report ghi 0 new issues nhưng quét full raw report phát hiện rủi ro quan trọng.

**Tuy vậy:** mỗi dấu hiệu cũng có thể do **khác JDK, source set, rule profile, classpath, baseline, suppression hoặc timeout**. Không nên quy trách nhiệm cho cache trước khi kiểm tra những biến ấy.

## 11. Full-scope control run phải được định nghĩa rõ

Một **full-scope control run** là phép phân tích **revision được cố định**, trên **phạm vi cần bảo đảm**, với cơ chế vận hành bảo đảm nó **không phụ thuộc vào trạng thái tăng dần đang bị nghi ngờ**.

Cần trả lời:

1. Full ở mức **file, module, toàn repo hay toàn artifact runtime**?
2. Đây là analyzer đọc **source, bytecode** hay cả hai?
3. Công cụ hỗ trợ **full mode**, **disable incremental** hoặc **isolated analysis cache** không?
4. Run có tái tạo đúng **generated source và dependency** không?
5. Rule pack, models, call graph entry points có giống incremental run không?
6. Có xuất **raw full findings** chứ không chỉ new-code delta không?
7. Có logs chứng minh quét hoàn tất, không timeout hoặc skip quan trọng không?

**Không đồng nhất clean build với full analysis.** Build tool có thể xóa output compilation, nhưng analyzer vẫn dùng cache riêng, hoặc analyzer chưa chạy trong build task được gọi.

## 12. Thiết kế thí nghiệm có kiểm soát trên cùng revision

~~~text
Revision R, source và environment cố định

I — incremental:
  Có state/cache từ revision trước.
  Áp change set để cập nhật.
  Lưu raw findings và thông tin completeness.
  Nếu output là delta, tái dựng full state.

F — full control:
  Dùng cùng revision R.
  Dùng mode/reset được tool hỗ trợ để loại reuse nghi ngờ.
  Quét đúng cùng scope và rule profile.
  Lưu raw findings và thông tin completeness.
~~~

~~~mermaid
flowchart TD
    R["Revision R + manifest đầu vào"] --> I["Run I: incremental"]
    R --> F["Run F: full control"]
    I --> N1["Normalize / reconstruct I"]
    F --> N2["Normalize F"]
    N1 --> D["Match logical findings"]
    N2 --> D
    D --> M["Missing in I / extra in I / uncertain"]
    M --> T["Triage nguyên nhân và kiểm tra lại"]
~~~

**Chỉ thay một biến chính:** cách tái sử dụng trạng thái phân tích. Nếu giữa I và F ta đổi source, JDK hoặc rule version, kết quả khác nhau không chứng minh lỗi incremental.

### Không coi full là chân lý tuyệt đối

Full analysis vẫn có thể:

- Không hỗ trợ một loại bug.
- Không mô hình hóa reflection hoặc native code.
- Bỏ đường do budget hoặc timeout.
- Tạo false positive do xấp xỉ bảo thủ.
- Chạy trên classpath thiếu.

Full run là **đối chứng cùng thuật toán/rule ở chế độ không reuse cache**, không phải bằng chứng tuyệt đối về mọi lỗi trong chương trình Java.


## 13. Manifest: cố định đúng những điều kiện cần so

Trước khi chạy phép đối chứng, ghi lại những thông tin sau:

~~~text
Revision / source hash:
Working tree state:
Module / source sets / generated source paths:
Build profile:
JDK vendor and version:
Gradle/Maven version:
Analyzer version and integration plugin version:
Rule IDs / rule profile hash:
Nullness and external annotation models:
Taint source / sanitizer / sink models:
Dependency lock / classpath hash:
Entry points / call graph settings:
Include / exclude patterns:
Time and memory budgets:
Cache identity / schema version:
Raw report format and baseline filters:
~~~

Đây là **mẫu metadata**, không phải tệp bắt buộc của mọi bộ phân tích.

### Vì sao Git commit chưa đủ?

Hai lần chạy cùng `HEAD` nhưng khác **working tree chưa commit**, generated code hoặc dependency resolution có thể phân tích **hai chương trình khác nhau**. Tương tự, một dự án dùng source của revision mới nhưng bytecode từ lần compile trước sẽ không có đầu vào nhất quán.

Nếu có thể, lưu hash những artifact được quét. Không nhất thiết hash mọi thư mục hệ thống; chỉ cần những đầu vào **có thể ảnh hưởng kết quả** theo model của analyzer.

### Một tập điều kiện cần giữ cố định

| Điều kiện | Nếu khác thì sao? |
| --- | --- |
| Source revision | Một finding mới có thể do thay code thật |
| JDK | Type resolution, bytecode hoặc thư viện chuẩn có thể khác |
| Classpath | Overload, target và annotation model có thể đổi |
| Rule configuration | Một rule có thể bật/tắt hoặc thay severity |
| Source/sink model | Taint findings có thể đổi |
| Source sets/modules | Full thấy thêm class mà I không quét |
| Budgets | Một run có thể timeout hoặc skip method |
| Reporting filters | Raw findings bằng nhau nhưng giao diện khác |

Nếu phát hiện khác điều kiện, nên **sửa phép thử và chạy lại** thay vì kết luận incremental engine sai.

## 14. Có nhiều tầng cache, cần reset đúng tầng

Một build Java thường có nhiều loại trạng thái:

| Tầng | Nội dung | Ý nghĩa với đối chứng |
| --- | --- | --- |
| Compiler outputs | `.class`, resources, generated files | Có thể là đầu vào cho bytecode analyzer |
| Build cache / up-to-date tracking | Kết quả của các task | Task phân tích có thể không được chạy lại |
| Incremental compiler metadata | Phụ thuộc phục vụ compile | Không đồng nhất với data-flow dependencies |
| Analyzer facts cache | CFG, summaries, points-to, taint facts | **Đối tượng cần đối chứng** |
| IDE index | Symbol và inspection state | Làm IDE khác CLI nếu đã cũ |
| CI issue baseline | Lịch sử findings | Ảnh hưởng hiển thị, không nhất thiết detection |
| Dependency cache | JAR đã tải và metadata | Có thể làm classpath khác nếu không khóa version |
| Generated output cache | Source sinh từ annotation/schema | Có thể tạo artifact không đúng revision |

Khi thử nghiệm, **ưu tiên dùng cache namespace hoặc workspace độc lập có thể kiểm soát**. Không xóa toàn bộ cache trên máy một cách tùy tiện, vì có thể gây hại cho những dự án khác hoặc làm thay đổi môi trường.

Một công cụ có thể duy trì cache trên server riêng; chạy `clean` trong thư mục project **không tự động** xóa trạng thái đó. Cần dùng cách reset hoặc force full được **chính analyzer hỗ trợ và tài liệu hóa**.

## 15. Gradle: tái chạy task không đương nhiên quét full

Trong một dự án có Gradle Wrapper trên Windows, lệnh minh họa:

~~~powershell
# Chạy lại các task liên quan thay vì dùng output của build cache.
.\gradlew.bat --no-build-cache --rerun-tasks clean compileJava
~~~

Ý nghĩa chính:

- `--no-build-cache` không sử dụng Gradle build cache cho lần build này.
- `--rerun-tasks` yêu cầu thực thi lại tasks trong graph dù trước đó được coi là up-to-date.
- `clean` loại những output do build clean task quản lý.
- `compileJava` compile source main theo cấu hình dự án.

**Cảnh báo:** Đây **không phải lệnh force full scan chuẩn cho mọi static analyzer**. Nếu analyzer có cache facts riêng hoặc là một service không được gọi bởi `compileJava`, nó có thể vẫn dùng trạng thái trước hoặc không chạy.

Một quy trình mang tính khái niệm:

~~~text
1. Chọn đúng JavaCompile hoặc analyzer task đã cấu hình.
2. Xác nhận task ấy thực sự chạy analyzer trên source set mong muốn.
3. Lưu raw incremental results và scan statistics.
4. Kích hoạt full-scope mode hoặc reset analyzer state theo tài liệu của tool.
5. Chạy lại đúng analyzer task với cùng source và config.
6. Lưu raw full findings, không chỉ warning trên console.
~~~

Không nên tự đoán tên task như `analyzeAll` trong một dự án chưa tạo task đó. Với codebase nhiều module, một `compileJava` ở module đơn lẻ không bao phủ tất cả module.

## 16. Maven: clean verify cũng cần xác minh plugin

~~~powershell
mvn clean verify
~~~

Lệnh trên chạy lifecycle theo cấu hình Maven của project. Chỉ những plugin goals được **bind vào lifecycle** hoặc được gọi riêng mới tham gia.

Nếu static analyzer:

- Chưa được khai báo trong effective build.
- Chỉ chạy khi profile đặc biệt bật.
- Chỉ phân tích source, không phân tích bytecode.
- Chỉ bao phủ một module.
- Có cache server riêng.
- Bị `skip` bởi property.
- Không được bind vào `verify`.

thì `mvn clean verify` **không chứng minh** đã có full-scope static analysis.

Cần kiểm tra version plugin, effective goal execution, source set, module reactor, JDK của Maven và chế độ phân tích của tool. Tương tự với Gradle: **full build** và **full analysis** là hai thuộc tính cần kiểm chứng độc lập.

## 17. IDE: rebuild chưa chắc làm mới mọi inspection

Một IDE có thể phân tích:

- File đang mở hoặc những file vừa sửa.
- Project/module ở nền.
- Symbol index và call graph của workspace.
- Source theo compiler riêng thay vì task Gradle/Maven.
- Những inspection có rule khác so với CI.
- Chỉ findings mới hoặc findings trong editor.

Nếu developer thấy NPE warning trong CI nhưng không có trong IDE:

1. Kiểm tra cùng commit và working tree.
2. Đối chiếu JDK, dependencies và generated source.
3. Xác định IDE dùng **cùng checker** hay dùng inspection khác.
4. Kiểm tra phạm vi: file đang mở, module hay toàn project?
5. Dùng chức năng reanalyze/reindex/reset cache được IDE hoặc plugin hỗ trợ nếu cần.
6. Dùng một lần CLI full scan **có thể tái lập** làm phép đối chiếu bổ sung.

**Không tự khẳng định** một nút “Rebuild Project” trong IDE sẽ reset toàn bộ cache của mọi plugin SAST. Cũng không nên dùng giao diện IDE có 0 warning để kết luận full CI scan sẽ không có finding.

## 18. Tái dựng full result set từ báo cáo delta

Incremental analyzer có thể trả:

~~~text
Previous full findings: {A, B, C}

Incremental delta:
  add D
  remove B

Reconstructed full result:
  {A, C, D}
~~~

Trong khi full scan của cùng revision trả:

~~~text
Full result: {A, C, D}
~~~

Hai chế độ **khớp nhau** theo ví dụ, mặc dù bản tin delta chỉ có hai thay đổi. Nếu so trực tiếp `{+D, -B}` với `{A,C,D}` thì phép so không có ý nghĩa.

Có hai cách làm hợp lệ:

- Yêu cầu tool xuất **full reconstructed set** sau incremental nếu được hỗ trợ.
- Tự áp delta lên **baseline state có identity và version phù hợp** để dựng lại full set.

Nếu mất `previousState`, hoặc bộ delta không đủ để tái dựng chính xác, phải ghi **comparison incomplete** thay vì tự kết luận có lỗi.

### Raw findings khác quality-gate results

Một pipeline có thể quét mọi file nhưng dashboard chỉ hiện vấn đề mới và mức nghiêm trọng. Với đối chứng, cần lấy **raw findings trước suppression/baseline/UI filtering** nếu có thể. Nếu không, phải ghi rõ rằng chỉ so được **tập được hiển thị**.

## 19. So khớp theo identity thay vì lấy hiệu hai tổng

Một finding có thể thay đổi:

- Dòng/cột do thêm import hoặc comment.
- Tên method/class do refactor.
- Message do cập nhật version rule.
- Severity do policy.
- Fingerprint do thay thuật toán sinh hash.

Khi so I và F, nên dùng **rule ID, logical symbol, call site, source context, trace** và fingerprint tương thích để nhận diện vấn đề.

| Kết quả sau matching | Nghĩa | Hướng điều tra |
| --- | --- | --- |
| Cùng issue ở I và F | Matched | Kiểm tra metadata nếu có thay đổi |
| Có trong F, thiếu ở I | `F \ I` | Nguy cơ incremental bỏ sót |
| Có trong I, thiếu ở F | `I \ F` | Nguy cơ stale finding hoặc full incomplete |
| Có vẻ giống nhau nhưng không chắc | Ambiguous | Review thủ công |
| Hai run khác scope/rule | Not comparable | Cố định lại đầu vào |
| Một run timeout | Incomplete | Không tuyên bố fixed hoặc safe |

Sự khác biệt `F \ I` chỉ có ý nghĩa sau khi chuẩn hóa dữ liệu và bảo đảm cả hai run đủ khả năng đánh giá cùng loại lỗi.

### Không gộp hai call sites độc lập

~~~java
static int nameLength(String name) {
    return name.length();
}

static int addressLength(String address) {
    return address.length();
}
~~~

Nếu cả hai tham số có thể null, hai lệnh `length()` là hai vị trí tiềm ẩn lỗi. Không nên gộp chỉ vì cùng rule “possible null dereference”. Ngược lại, cùng call site bị dời dòng không nên bị đếm thành hai lỗi.

Đối với taint, hai nguồn đi vào cùng SQL sink có thể là **hai trace** của một nhóm sửa, nhưng phải giữ trace từng nguồn trong raw report.

## 20. Bảng ví dụ: tổng warning bằng nhau vẫn có sai lệch

Giả sử hai chế độ có kết quả:

| Finding logic | Incremental I | Full F | Diễn giải |
| --- | --- | --- | --- |
| `K1`: NPE tại caller | Không | Có | Bị thiếu trong I |
| `K2`: leak cũ đã sửa | Có | Không | Có thể stale trong I |
| `K3`: SQL injection | Có | Có | Khớp |
| `K4`: collection mismatch | Có | Có | Khớp |
| `K5`: path traversal | Có | Có | Khớp |

~~~text
|I| = 4
|F| = 4

Matched      = {K3, K4, K5}  = 3
Missing in I = {K1}          = 1
Extra in I   = {K2}          = 1
~~~

**Hai tổng bằng 4 không có nghĩa hai kết quả tương đương.** Một warning có thể bị bỏ sót và một warning khác bị giữ lại sai.

Để biến chênh lệch thành kết luận, phải chứng minh:

- `K1` thực sự nằm trong scope và rule của cả I/F.
- F hoàn tất đường phân tích có finding.
- Kết quả I đã tái dựng full set, không chỉ new-code view.
- `K2` đã được sửa theo code/contract và không tồn tại đường lỗi tương ứng.
- Hai finding cùng label không bị matcher gộp nhầm.

## 21. Cache invalidation cần lan theo dependency graph

Giả sử:

~~~text
A.foo() thay đổi
   |
   v
B.bar() dùng summary(A.foo)
   |
   v
C.run() dùng summary(B.bar)
   |
   v
Finding ở C.run()
~~~

Nếu summary của `A.foo` đổi, `B.bar` và `C.run` có thể cần cập nhật dù không sửa source.

Một thuật toán invalidation khái niệm:

~~~text
queue = changedNodes
invalidated = {}

while queue not empty:
    node = pop(queue)
    if node not in invalidated:
        add node to invalidated

        for each dependent of node:
            if dependent result may rely on node:
                push dependent to queue

recompute invalidated facts
propagate changed summaries
recompute findings of affected locations
~~~

**Pseudocode này chưa đủ để xây analyzer thật.** Với đệ quy, CFG vòng lặp và dữ liệu liên phương thức, cần giải **fixed point** hoặc cấu trúc phụ thuộc thích hợp. Khi một summary sau tính lại **không đổi**, một bộ phân tích có thể tránh lan truyền tiếp nếu có bằng chứng hợp lệ. Đây là tối ưu tốt.

Điểm quan trọng là **không được quên dependent** chỉ vì source của nó không thay đổi. Dependency graph phải phản ánh **loại fact mà rule thực sự sử dụng**, không chỉ quan hệ compile.

## 22. Nguyên nhân chênh lệch cần phân loại theo tầng

| Nguyên nhân | Dấu hiệu | Kiểm tra |
| --- | --- | --- |
| Cache invalidation sai | Chênh lệch mất khi reset analyzer cache | Reuse logs, dependency tracking |
| Scope không giống | F quét thêm method/module | Source sets, include/exclude, entry points |
| Rule profile khác | Rule chỉ hiện ở F | Rule IDs, config hash, thresholds |
| Model khác | Source/sink/nullness assumptions đổi | External annotations và model versions |
| Artifacts khác | JAR/source generated không giống | Classpath và output hashes |
| Timeout/UNKNOWN | Một run incomplete | Execution metrics và skipped paths |
| Reporting khác | Raw khớp nhưng UI khác | Baseline, suppression, filters |
| Fingerprint thay | Hai records là cùng issue bị coi khác | Logical site và trace |
| Checker semantics khác | Chế độ incremental cố ý hạn scope | Contract tài liệu hóa của tool |
| Non-determinism | F1/F2 hoặc I1/I2 không ổn định | Parallelism, model, timing, cache races |

Nếu I thiếu nhiều findings bảo mật còn F tìm được, nên ưu tiên điều tra vì **quality gate PR có thể đang nhận tín hiệu chưa đầy đủ**. Nếu chỉ khác vị trí gạch chân do source mapping, cần sửa cách so hoặc exporter, không vội sửa thuật toán taint.

## 23. Cách xác định loại lỗi bằng một thí nghiệm nhỏ

Với ví dụ `NameProvider` và `NameController`:

1. Ở revision cũ, lưu analyzer state khi `NameProvider.load` luôn trả non-null.
2. Sang revision mới, chỉ sửa callee để có khả năng trả `null`.
3. **Không thay `NameController`**.
4. Chạy incremental; lưu raw report/đủ delta và scan metadata.
5. Chạy full control trên **cùng revision mới**, dùng cơ chế full/reset state của tool.
6. So finding ở call site `NameController.load(...).length()` (theo mã thực tế là `NameProvider.load(...).length()`).
7. Nếu F báo và I không, kiểm tra call graph, summary invalidation và rule configuration.
8. Sửa callee để luôn trả non-null và thử chiều ngược: stale warning có được xóa không?
9. Ghi kết quả thành regression test nếu đã xác định nguyên nhân.

Các bước trên là **thiết kế thí nghiệm**, không phải lệnh chạy trực tiếp trong dự án production. Nên tạo fixture hoặc branch thử nghiệm để không tạo lỗi chủ đích trong mã triển khai.

### Ba kết luận có thể có

- **F có, I không, cùng scope và run complete:** bằng chứng nghi ngờ missed invalidation hoặc giới hạn mode I.
- **Cả F và I đều không báo:** không chứng minh incremental sai; có thể checker không phân tích NPE qua callee.
- **Cả F và I đều báo:** hai chế độ nhất quán trên case này; không chứng minh mọi case khác đều đúng.

## 24. Một phép so phải ghi rõ điều gì được coi là “complete”?

Một run được đánh dấu success hoặc exit code 0 vẫn có thể:

- Skip một số class vì thiếu dependency.
- Timeout trên đường gọi quá sâu.
- Chỉ chạy file đổi.
- Chạy thiếu rule vì plugin disabled.
- Không phân tích generated source.
- Có solver UNKNOWN.
- Không có entry point framework cần thiết.

Do đó báo cáo nên ghi:

~~~text
Run mode:
Code revision:
Artifacts analyzed:
Rules executed:
Methods/classes analyzed:
Methods/classes skipped:
Timeouts / unknown / errors:
Raw findings:
Scope completeness assessment:
Comparison completeness assessment:
~~~

Nếu công cụ không cung cấp một trường, hãy ghi **not reported** và mô tả giới hạn, thay vì mặc định số bị skip bằng 0.

**Chỉ khi cả hai run có phạm vi đủ tương đương mới được dùng việc finding biến mất làm bằng chứng về sự thay đổi trong kết quả phân tích.**


## 25. Khác biệt do source mapping hay do thuật toán?

Xét hai bản ghi:

~~~text
Run I:
  Rule: NULL_DEREFERENCE
  Method: UserService.read
  Marker: UserService.java:17

Run F:
  Rule: NULL_DEREFERENCE
  Method: UserService.read
  Marker: UserService.java:19
~~~

Nếu chúng chỉ đến cùng một expression và cùng đường gây NPE, chênh lệch có thể nằm ở **vị trí hiển thị hoặc fingerprint**, không phải kết quả data flow.

Nhưng nếu:

~~~text
Run I: warning at foo.length()
Run F: warning at bar.length()
~~~

thì đây có thể là **hai call sites khác nhau**, dù cùng method. Một matcher chỉ dùng `rule + method` có thể gộp nhầm hai lỗi.

Quy trình phù hợp:

1. Tách **identity** khỏi **trường quan sát**.
2. Nhận diện rule và logical call site.
3. Dùng source context, AST/symbol và trace để so khớp.
4. Chỉ gộp nếu đủ bằng chứng cùng vấn đề.
5. Đánh dấu trường hợp không chắc là **needs review**.
6. Giữ raw findings của cả I và F để kiểm toán.

Đối với cảnh báo bảo mật, **over-merge** có thể che lỗi thật, còn **under-merge** làm dashboard báo nhiều “lỗi mới” giả. Cả hai đều làm giảm độ tin cậy của phép đối chứng.

## 26. Chênh lệch sau nâng phiên bản analyzer

Một bản nâng cấp rule có thể:

- Đổi tên rule ID.
- Phát hiện thêm các bug patterns mà phiên bản cũ chưa hỗ trợ.
- Đổi logic call graph hoặc nullness.
- Sửa source/sink/sanitizer model.
- Thay severity mặc định.
- Thay cách sinh fingerprint.
- Thay chiến lược chọn primary location.

Nếu Run I sử dụng analyzer version A còn Run F dùng version B, **không thể tự quy chênh lệch cho incremental state**.

Cách làm đúng:

1. Chạy cả hai chế độ trên **cùng analyzer version mới**.
2. Nếu muốn đo tác động nâng cấp, làm một **thí nghiệm riêng** so version cũ/mới ở cùng chế độ.
3. Giữ bảng rule migration khi có bằng chứng đổi tên/tách/gộp.
4. Ghi finding **newly detected by analyzer upgrade** tách khỏi finding **introduced by code change**.

Ví dụ một rule cũ về nullness được tách thành hai rule mới có thể tăng số findings dù code không đổi. Một report dựa vào tổng warning hoặc match rule ID nguyên văn sẽ dễ diễn giải sai.

## 27. Full run lặp lại không ổn định: kiểm tra tính tái lập trước

Khi I và F khác nhau, thử thêm:

~~~text
I1: incremental, trên cache có lịch sử revision trước
F1: full control trên revision mới
F2: full control lặp lại cùng revision và config
I2: incremental chạy lại không đổi source
~~~

Phép so:

- **F1 so F2:** Nếu full run tự không ổn định về tập findings, cần điều tra nondeterminism hoặc giới hạn tài nguyên trước.
- **I1 so F1:** Phép đối chứng chính của incremental reuse.
- **I1 so I2:** Nếu kết quả đổi khi không đổi source, có thể nghi cache race, task scheduling hoặc asynchronous analysis.
- **I2 so F2:** Kiểm tra trạng thái sau khi hệ đã chạy lại có hội tụ về full hay không.

Những nguyên nhân có thể gây khác:

- Parallel analysis hoặc race trong cache.
- Generated source phụ thuộc thứ tự hay dữ liệu ngoài.
- Solver timeout khác nhau giữa runs.
- Caches có state ngầm không được ghi vào manifest.
- Classpath thay vì dependency được resolve không cố định.
- Exporter thay thứ tự finding hoặc source positions.

Khác **thứ tự JSON** không nhất thiết là khác **tập vấn đề**. Hãy chuẩn hóa trước khi so.

## 28. Đo tốc độ nhưng không bỏ qua chất lượng

| Metric | Incremental I | Full F | Mục đích |
| --- | --- | --- | --- |
| Elapsed time | `tI` | `tF` | Đo hiệu quả thời gian |
| CPU / peak memory | `cI, mI` | `cF, mF` | Đo chi phí tài nguyên |
| Analyzed classes/methods | `aI` | `aF` | Xem mức tái phân tích |
| Cache hits/misses | `hI` | Có thể không áp dụng | Kiểm tra tối ưu được dùng |
| Normalized findings | `rI` | `rF` | So kết quả |
| Missing in I | Số `F \ I` | — | Phát hiện sai lệch quan trọng |
| Extra in I | Số `I \ F` | — | Stale/mismatch |
| Unknown matches | `u` | `u` | Chất lượng matching |
| Incomplete paths | `qI` | `qF` | Mức hoàn tất |

Công thức:

~~~text
Speedup   = tF / tI      (khi tI > 0)
TimeSaved = tF - tI
~~~

Nếu full mất 12 phút và incremental mất 3 phút, speedup là `4 lần`. Nhưng nếu I bỏ sót một finding SQL injection mà F phát hiện hợp lệ, **tối ưu 9 phút không thể được đánh giá chỉ bằng throughput**.

Đối với benchmark hiệu năng:

- Chạy nhiều lần trên tập thay đổi đại diện.
- Giữ workload và môi trường ổn định.
- Đo median hoặc phân bố nếu có nhiều mẫu.
- Ghi cache warm/cold và phần trăm reuse.
- Không sử dụng một benchmark nhỏ để suy ra lợi ích cho cả monorepo.
- Tách hiệu năng build khỏi hiệu năng analyzer nếu có thể.

Với **độ khớp kết quả**, số liệu quan trọng là **những vấn đề nào mất hoặc thừa**, không chỉ tỷ lệ khớp tính từ tổng warning.

## 29. Khi nào nên kích hoạt full control trong CI?

Không phải mọi dự án có khả năng chạy full scan trên mỗi PR. Một chính sách theo rủi ro có thể kích hoạt full khi:

1. Nâng **analyzer, plugin hoặc rule pack**.
2. Đổi **JDK, compiler hoặc dependency lock** quan trọng.
3. Thay **source/sink/sanitizer model**.
4. Thay **nullness annotation/contract** của API dùng rộng.
5. Thêm implementation hoặc callback framework quan trọng.
6. Tạo lại lượng lớn **generated Java/bytecode**.
7. Đổi **incremental cache schema hoặc invalidation algorithm**.
8. Phát hiện số warnings giảm/tăng bất thường sau thay đổi nhỏ.
9. Có report incomplete, timeout hoặc cache consistency error.
10. Có bằng chứng một finding bảo mật bị incremental bỏ sót.
11. Trước release hoặc định kỳ, theo ngân sách dự án.

Một **policy giả lập**:

~~~yaml
# PSEUDOPOLICY — KHÔNG PHẢI cú pháp GitHub/Gradle/Maven/SAST.
staticAnalysis:
  pullRequestMode: incremental
  requireFullStateReconstruction: true

  fullControlTriggers:
    - analyzer-or-rule-upgrade
    - dependency-or-jdk-change
    - generated-source-update
    - source-sink-model-update
    - suspected-incremental-discrepancy
    - scheduled-regression-check

  comparison:
    requireSameRevision: true
    requireComparableScope: true
    onMissingSecurityFinding: investigate
    onIncompleteFullRun: unknown
    preserveRawReports: true
~~~

Đây chỉ là cách biểu đạt **quyết định quản trị**, không phải file có thể chép nguyên vào CI. Phải dùng cú pháp và khả năng mà công cụ thật hỗ trợ.

### Một lần full định kỳ không thay thế CI hằng ngày

Full control định kỳ có thể phát hiện một vấn đề tồn tại nhiều ngày sau lần PR gây lỗi. Vì thế những rule có hậu quả cao có thể cần trigger full ngay khi thay đổi **contract, source/sink model hoặc dependency quan trọng**, thay vì chỉ trông chờ lịch định kỳ.

## 30. Kiến trúc ba tầng: IDE, PR và đối chứng

~~~mermaid
flowchart TD
    A["IDE / pre-commit: kiểm tra nhanh"] --> B["PR CI: incremental + raw results"]
    B --> C{"Có trigger full control?"}
    C -->|Không| G["Quality gate theo policy"]
    C -->|Có| D["Full-scope control cùng revision"]
    D --> E["Normalize + compare finding identity"]
    E --> F{"Có chênh lệch quan trọng?"}
    F -->|Không| G
    F -->|Có| H["Triage: scope/config/cache/model/report"]
    H --> I["Regression test + khắc phục"]
    I --> B
~~~

- **IDE** ưu tiên phản hồi nhanh, nhưng phải minh bạch nếu chỉ xét file đang mở hoặc một số checkers.
- **PR CI** có thể dùng incremental, nhưng cần lưu metadata, raw results và quyền chạy đối chứng.
- **Full-scope control** chạy khi có trigger hoặc theo lịch, xác minh độ nhất quán của tối ưu.
- **Triage** phải có khả năng phân biệt lỗi nội bộ của analyzer với sai khác ở reporting/filter.

Một dự án nhỏ có thể chọn full ở mọi PR nếu thời gian quét thấp. Một monorepo lớn có thể dùng phân tầng. **Không có nhịp quét full cố định đúng cho mọi hệ thống.**

## 31. Phân loại chênh lệch theo trạng thái xử lý

| Trạng thái | Tiêu chí |
| --- | --- |
| **Confirmed incremental omission** | F có, I thiếu; cùng scope/rules, full complete, đường finding được xác minh và nguyên nhân liên quan reuse/invalidation |
| **Confirmed stale incremental finding** | I giữ finding đã hết hiệu lực, F không báo và code/trace chứng minh |
| **Reporting difference** | Cùng vấn đề, khác line/message/fingerprint |
| **Configuration mismatch** | JDK, source scope, rules hoặc artifacts khác |
| **Incomplete comparison** | Một run timeout, thiếu raw full set hoặc skip code |
| **Expected mode difference** | Chế độ incremental được thiết kế chỉ trả delta/subset, chưa reconstruct |
| **Unresolved** | Chưa có đủ bằng chứng để xác định nguyên nhân |

Không nên gắn nhãn “đã xác minh lỗi incremental” khi mới chỉ thấy count khác. Nhãn ấy nên được dùng **sau điều tra**.

Đặc biệt, nếu F không tìm một finding của I nhưng F có timeout, không được tự gọi finding I là false positive. **Một đối chứng không hoàn tất không đủ chứng minh cảnh báo sai.**

## 32. Quy trình xử lý khi có chênh lệch

Một playbook thực tế:

1. **Giữ bằng chứng gốc:** raw I/F reports, logs, metadata version/cache, exit status.
2. **Xác nhận cùng code:** commit, working tree, generated sources, artifact JAR/class.
3. **Xác nhận cùng môi trường:** JDK, classpath, dependencies, entry points.
4. **Xác nhận cùng checkers:** rule IDs, severity, nullness/taint models.
5. **Kiểm tra completeness:** skipped methods, timeouts, UNKNOWN, partial results.
6. **Reconstruct full I set**, nếu nhận delta.
7. **Match findings** bằng rule, logical site, trace; không chỉ line.
8. **Phân loại missing/extra/uncertain** và mức ảnh hưởng.
9. **Truy dependency:** thay đổi callee, override, annotation, heap, model hoặc config nào liên quan?
10. **Thử reset đúng cache/mode**, không xóa tùy tiện tất cả cache.
11. **Chạy lại trên fixture** tối giản để xác nhận vấn đề có tái hiện.
12. **Sửa đúng tầng:** invalidation, model, task scope, report aggregator hoặc policy.
13. **So I/F sau sửa** và lưu regression test.
14. **Ghi giới hạn** nếu chưa giải quyết được mọi trường hợp.

Một sửa chữa tạm thời có thể là chạy full trên scope rủi ro khi cache đang thiếu tin cậy. Nhưng full scan có chi phí; cần ghi người chịu trách nhiệm, tiêu chí gỡ biện pháp tạm và kết quả đánh giá sau sửa.

## 33. Báo cáo đối chứng mẫu

~~~text
Experiment: incremental-vs-full-control
Code revision: <commit-or-content-hash>
Working tree: <clean-or-exact-diff>

Environment:
  JDK and build profile: [...]
  Analyzer version: [...]
  Rule profile and models: [...]
  Classpath/dependency lock: [...]
  Generated source hashes: [...]

Scope:
  Modules/source sets: [...]
  Entry points: [...]
  Include/exclude: [...]

Run I:
  Mode: incremental
  Cache identity: [...]
  Complete: yes / no / unknown
  Findings after reconstruction: [...]
  Skipped/timeout: [...]

Run F:
  Mode: full control
  Analyzer state: fresh or forced-full, per tool
  Complete: yes / no / unknown
  Findings: [...]
  Skipped/timeout: [...]

Comparison:
  Matched: [...]
  Missing in I: [...]
  Extra in I: [...]
  Ambiguous: [...]
  Not comparable: [...]

Notable issue:
  Rule ID: [...]
  Logical location: [...]
  Data/control-flow trace: [...]
  Suspected dependency: [...]
  Evidence: [...]
  Conclusion: [...]
  Owner and follow-up: [...]
~~~

Nếu tool không cung cấp số method đã quét hay trạng thái completeness, hãy ghi **not reported** và không biến điều đó thành “0 skipped”.

Báo cáo này hữu ích để Prime, chủ codebase hoặc người vận hành CI đánh giá việc chọn tối ưu, nhưng nó **không tự là một chứng nhận an toàn cho mọi lỗi Java**.

## 34. Kiểm thử hồi quy cho chính incremental engine

Nếu đang xây hoặc vận hành bộ phân tích có incremental support, cần một bộ kiểm thử so với full:

~~~text
Revision A:
  Callee returns only non-null.
  Caller calls callee().length().

Revision B:
  Callee may return null.
  Caller unchanged.

Assertion for supported rule:
  normalizedIncremental(B) == normalizedFull(B)
~~~

Nên thêm biến thể:

- Callee hết trả nullable: warning cũ biến mất.
- Annotation contract đổi, body không đổi.
- Thêm implementation của interface.
- Thay callee effect trên một field có alias.
- Thay sanitizer model.
- Thay version dependency JAR.
- Bật rule mới rồi chạy lại.
- Đổi source set hoặc generated source.
- Xóa class rồi kiểm tra stale findings.
- Vòng lặp có facts cần cập nhật tới fixed point.
- Callback mới được đăng ký.
- Method được rename/move nhưng vẫn có cùng lỗi.

### Đừng assert bằng so chuỗi JSON

Một test:

~~~text
assert(reportIncrementalJson == reportFullJson)
~~~

có thể thất bại do timestamp hoặc thứ tự record, trong khi tập findings đúng.

Thay vào đó, chuẩn hóa:

~~~text
findingIdentity = (
  effectiveRule,
  logicalSite,
  relevantSourceSinkOrTrace,
  issueKind
)

assertSameScopeAndConfiguration()
assertBothRunsComplete()
assertEquivalent(
    normalize(reconstruct(incremental)),
    normalize(full))
~~~

Nếu analyzer cam kết một quan hệ khác equality, viết assertion theo **hợp đồng tương ứng**. Không ép mọi chế độ có đặc tả khác nhau phải xuất giống nhau từng trường.

## 35. Đặc biệt với dữ liệu không tin cậy và bảo mật

Một incremental false negative có thể ảnh hưởng tới:

- SQL injection: dữ liệu từ source mới không được nối tới sink cũ.
- Command injection: helper mới trả chuỗi không tin cậy.
- Path traversal: validation hoặc allowlist ở callee bị thay đổi.
- Authorization: call graph hoặc guard thay đổi.
- Resource leak: method đổi ownership/close behavior.
- Nullness: return contract bị suy luận từ summary cũ.

Trong những trường hợp này, cần phân biệt:

1. **Lỗi trong code thật.**
2. **Rule hỗ trợ phát hiện lỗi ấy hay không.**
3. **Full scan có phát hiện không.**
4. **Incremental có tái sử dụng state sai không.**
5. **CI có hiển thị raw warning hoặc lọc đi không.**

Không nên dùng một lần I/F khớp nhau như chứng minh không có SQL injection. Nếu rule không có model nguồn/sink đúng thì cả I/F có thể bỏ sót. Đối chứng chỉ giúp đánh giá **tính nhất quán của cơ chế tối ưu trong phạm vi rule đã chọn**.

## 36. Những nhầm lẫn phổ biến

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Chỉ file đổi mới có thể đổi finding.” | Caller, callee, model và call graph ảnh hưởng xuyên file. |
| “Clean build là full static analysis.” | Analyzer có task/cache riêng và cần xác minh mode. |
| “`--rerun-tasks` tự xóa analyzer cache.” | Nó kiểm soát thực thi Gradle tasks, không bắt buộc reset facts nội bộ. |
| “Tổng warnings bằng nhau tức kết quả giống nhau.” | Có thể một missing và một stale bù nhau. |
| “Full scan luôn đúng tuyệt đối.” | Full cũng có model, budget và khả năng false negative. |
| “ABI không đổi nghĩa static facts không đổi.” | Nullness, side effects, taint, exceptions có thể thay. |
| “Không có finding nghĩa analyzer đã quét đủ.” | Có thể thiếu rule, scope, entry point hoặc bị filter. |
| “Một compiler incremental cache và SAST cache là một.” | Chúng phục vụ mục tiêu và dependency khác nhau. |
| “Khác số dòng là khác issue.” | Location khác có thể cùng logical call site. |
| “Cùng rule + method là cùng issue.” | Có thể hai call sites khác nhau. |
| “Full khác I thì chắc chắn I có bug.” | Trước hết so revision, rules, coverage, timeout, reporting. |
| “Reset mọi cache toàn máy là cách đúng nhất.” | Dùng cơ chế reset đúng analyzer, tránh phá môi trường khác. |
| “IDE không báo nên CI cũng phải im lặng.” | Có thể khác checker, JDK, scope, index hoặc mode. |
| “Không cần full nếu incremental nhanh.” | Full đối chứng giúp phát hiện cache invalidation không đúng. |
| “Run F và I khớp nghĩa code không còn bug.” | Chỉ chứng minh tương đương tương đối theo phạm vi/model đã dùng. |

## 37. Bài tập tự kiểm tra kèm đáp án

### Bài 1. Caller không đổi

`NameProvider.load` bắt đầu trả `null` trên một đường, còn `NameController.length` không sửa.

**Hỏi:** Vì sao một checker liên phương thức cần phân tích lại caller?

**Đáp án:** Return summary của callee có thể thay đổi, ảnh hưởng nullness tại call site trong caller. Không thể chỉ nhìn file đổi.

### Bài 2. Chữ ký không đổi

Chữ ký `String load(boolean)` giữ nguyên nhưng implementation thay đổi.

**Đáp án:** Tương thích ABI không đồng nghĩa hợp đồng ngữ nghĩa của static analysis giữ nguyên. Caller có thể cần tính lại.

### Bài 3. Lệnh clean

Developer chạy `gradlew clean compileJava` và nói toàn bộ SAST đã được quét full.

**Đáp án:** Không đủ. Phải xác nhận analyzer thực sự chạy, source scope đúng và analyzer state không tái sử dụng cache nghi ngờ.

### Bài 4. Maven verify

**Hỏi:** `mvn clean verify` có bảo đảm chạy mọi analyzer Java trong project không?

**Đáp án:** Không. Chỉ những plugin goals được bind hoặc invoked tương ứng mới chạy. Cần xem cấu hình và full mode của tool.

### Bài 5. Tập delta

Previous full `{A,B,C}`, incremental báo `+D` và `-B`, full control trả `{A,C,D}`.

**Đáp án:** Reconstructed I full set là `{A,C,D}`; kết quả khớp F, không có bất đồng.

### Bài 6. Đếm warning

I = `{K2,K3,K4}` và F = `{K1,K3,K4}`.

**Đáp án:** Cả hai có ba findings nhưng I thiếu K1, thừa K2. Phải so từng finding logic.

### Bài 7. Hai revision khác nhau

I quét revision A; F quét revision B có thêm mã.

**Đáp án:** Không phải đối chứng hợp lệ về incremental. Phải cố định cùng revision và artifacts.

### Bài 8. Rule khác

F bật thêm một rule SQL injection, I không bật.

**Đáp án:** Khác biệt có thể do rule profile. Cần cùng rule/config trước khi quy lỗi cho cache.

### Bài 9. Timeout

F không báo NPE nhưng đã timeout trong method; I có warning.

**Đáp án:** Không đủ căn cứ gọi warning I là stale. Run F incomplete nên phải điều tra trước.

### Bài 10. Generated code

Generated API client thay đổi sau cập nhật schema, một caller không đổi.

**Đáp án:** Cần phân tích ảnh hưởng lên caller và so source/bytecode hashes. Cache cũ của generated class có thể không còn hợp lệ.

### Bài 11. Implementation mới

Một class implement `Processor` mới có thể trả null.

**Đáp án:** Tập call targets có thể đổi; cần cập nhật call graph và các summaries liên quan theo model analyzer.

### Bài 12. Taint model thay

Chỉ thay file source/sink model, không thay Java.

**Đáp án:** Có thể cần quét lại phạm vi bị ảnh hưởng bởi model; source changes không phải điều kiện duy nhất của invalidation.

### Bài 13. Matching quá thô

Hai cảnh báo NPE cùng rule trong một method nhưng tại hai call sites khác nhau.

**Đáp án:** Không được gộp chỉ bằng rule+method. Cần logical site/trace để phân biệt vấn đề.

### Bài 14. F1 khác F2

Full control chạy hai lần cùng revision nhưng trả tập findings khác.

**Đáp án:** Điều tra nondeterminism, timeout và môi trường trước khi kết luận sự lệch I/F là lỗi incremental.

### Bài 15. Speedup

Full mất 12 phút, incremental mất 3 phút.

**Đáp án:** Speedup `12 / 3 = 4 lần`; tiết kiệm 9 phút. Không đủ kết luận tối ưu an toàn nếu I bỏ warning bảo mật được F phát hiện.

### Bài 16. Checker không hỗ trợ

I và F cùng bỏ NPE qua helper; rule được tài liệu hóa chỉ kiểm tra nội phương thức.

**Đáp án:** Không có bằng chứng incremental omission tương đối. Đây có thể là giới hạn của rule; cần công cụ/checker khác cho mục tiêu sâu hơn.

### Bài 17. Full được trigger khi nào?

**Hỏi:** Một nhóm vừa nâng version analyzer, JDK, classpath và generated sources. Có nên coi kết quả incremental từ cache cũ tương đương đương nhiên?

**Đáp án:** Không. Đây là trigger tốt để tạo full control cùng revision và cấu hình mới, xác minh invalidation/cache compatibility trước khi dựa vào quality gate.

### Bài 18. Chênh lệch SQL injection

Full có đường source → sink mà I không có, trong khi scope và rule tưởng giống nhau.

**Đáp án:** Giữ raw trace và run metadata, xác minh thật sự cùng inputs/complete, xem callee summary, source/sink model, cache dependency và reporting, rồi tạo regression test để tránh tái diễn.

### Bài 19. Scope khác

F quét cả `api`, `core`, `legacy` còn I chỉ quét `api` và `core`.

**Đáp án:** Không so trực tiếp full set toàn repo với kết quả I rồi gọi mọi finding `legacy` là incremental bug. Cần mở scope I hoặc giới hạn so sánh vào phần được cam kết.

### Bài 20. Cả hai cùng báo sai

I và F cùng báo một false positive do sanitizer model sai.

**Đáp án:** Hai mode có thể nhất quán nhưng model sai. Cần sửa rule/model hoặc triage false positive; đối chứng không tự bảo đảm tính đúng đắn tuyệt đối.

## 38. Quy trình nhớ nhanh

~~~text
A. Nghi kết quả incremental bỏ sót hoặc giữ cảnh báo cũ?
B. Xác định finding, rule và code path cần kiểm tra.
C. Cố định revision, source/JAR, JDK, classpath, models và rule config.
D. Lưu incremental full reconstructed set hoặc đủ delta để tái dựng.
E. Chạy full-scope control bằng cơ chế reset cache đúng của analyzer.
F. Xác nhận hai run hoàn tất và scope tương đương.
G. Match rule + logical site + trace, không chỉ tổng warning hoặc số dòng.
H. Phân loại F\I, I\F, matched và unknown.
I. Truy dependency graph, method summary, rule/model, task và report filters.
J. Kiểm thử lại, lưu regression fixture và báo cáo chi phí/tác động.
K. Quyết định giữ incremental, thêm trigger full hoặc tạm dùng full.
~~~

## 39. Ghi nhớ

**Phân tích tăng dần là một phép tối ưu dựa trên việc tái sử dụng những kết quả vẫn hợp lệ.** Khi source, annotation, callee summary, classpath, model, call graph hoặc rule thay đổi, engine phải biết những facts và findings nào cần invalidation. Lỗi ở bước đó có thể khiến một chương trình Java mới phát sinh NPE hoặc SQL injection mà báo cáo tăng dần **không cập nhật**, hoặc khiến cảnh báo đã sửa vẫn tiếp tục xuất hiện.

**Đối chứng toàn phạm vi** là cách kiểm tra một phép tối ưu bằng kết quả độc lập: hai run trên **cùng revision, cùng môi trường, cùng rule và phạm vi**, nhưng khác cơ chế reuse state. Cần phân biệt clean build với full analysis, báo cáo raw với delta, cùng issue với cùng số dòng, và scan complete với pipeline success.

Khi đọc kết quả trong IDE, build hoặc CI, hãy hỏi: **“Công cụ đã invalidate đúng những phụ thuộc nào, có thực sự phân tích lại toàn bộ phần chịu ảnh hưởng, và kết quả tăng dần có khớp với full-scope control khi các điều kiện được giữ cố định không?”** Đây là phương pháp giữ lợi ích tốc độ mà không vô tình đánh đổi khả năng phát hiện lỗi trong giới hạn của công cụ.
