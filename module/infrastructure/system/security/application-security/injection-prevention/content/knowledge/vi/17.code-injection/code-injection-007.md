# Class name allowlist: không để dữ liệu quyết định lớp mã được nạp và khởi tạo

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **tên lớp** (*class name*) hoặc tên module trong yêu cầu của người dùng có thể trở thành **đầu vào điều khiển mã thực thi** khi ứng dụng dùng reflection, dynamic import, plugin loader hoặc deserialization.
2. Phân biệt **allowlist chính xác** dựa trên các khóa nghiệp vụ với kiểm tra định dạng, blacklist, giới hạn prefix package hay phép nối tên lớp từ chuỗi người dùng.
3. Tạo registry ánh xạ `type`/`strategy` sang **class/factory/bean được mã nguồn phê duyệt**, thay cho `Class.forName(userInput)`, `Type.GetType(userInput)` hoặc `importlib.import_module(userInput)`.
4. Kiểm tra thêm **interface/type compatibility**, constructor/factory, quyền theo hành động, nguồn gốc binary, classloader và tác dụng phụ trong quá trình nạp hoặc khởi tạo.
5. Áp dụng nguyên tắc tương tự khi làm việc với Java/Spring/Jackson, Python, .NET, PHP, JavaScript/TypeScript và hệ thống plugin.
6. Viết kiểm thử chứng minh lớp ngoài allowlist không được nạp/khởi tạo, yêu cầu hợp lệ không mất quyền truy cập, cấu hình đã lưu vẫn được kiểm lại và các lỗi được xử lý an toàn.

Bài thuộc chương **Code injection** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module nghiên cứu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi (SQL/NoSQL, OS command, LDAP, XPath, template, XSS, prompt injection) cùng kỹ thuật tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Chủ đề trực tiếp của tài liệu này là **Class name allowlist**: chỉ cho phép một tập lớp, implementation hoặc factory đã được ứng dụng lựa chọn, tuyệt đối không biến một tên lớp tùy ý thành quyền nạp và chạy mã.

## 1. Vì sao tên lớp có thể là một dạng “code selector”?

Trong các ứng dụng hướng đối tượng, tên lớp không chỉ là một chuỗi mang ý nghĩa hiển thị. Nó có thể được truyền cho cơ chế **reflection**, **module loader**, **dependency injection container** hoặc **deserializer** để tìm mã đã được biên dịch và khởi tạo đối tượng.

Ví dụ ý tưởng:

~~~text
Người dùng yêu cầu xuất báo cáo với format = "pdf"
        |
        v
Ứng dụng chọn PdfReportRenderer đã được duyệt
        |
        v
Khởi tạo renderer và chạy chức năng xuất PDF
~~~

Điều này khác căn bản với API cho phép:

~~~json
{
  "className": "com.example.anything.SomeImplementation",
  "constructorArgs": ["..."]
}
~~~

Trong trường hợp thứ hai, client được tham gia quyết định **lớp mã nào chạy trong tiến trình server**. Nếu bộ nạp có nhiều lớp hơn chức năng được cấp quyền, việc chọn tên lớp có thể tạo:

- Truy cập một implementation dành riêng cho nội bộ hoặc quản trị.
- Kích hoạt constructor, factory, static initializer hay plugin lifecycle có tác dụng phụ.
- Bỏ qua thứ tự kiểm tra quyền khi một lớp khác có hành vi không tương đương.
- Tạo đối tượng có quyền truy cập filesystem, network, database hoặc secret mà người dùng không được phép sử dụng.
- Gây lỗi loại (type confusion), từ chối dịch vụ hoặc thao tác ngoài chức năng.

**Ranh giới bảo mật:** client được chọn **nhiệm vụ nghiệp vụ** đã công bố; backend quyết định **class/factory cụ thể** thực thi nhiệm vụ ấy.

## 2. Từ dữ liệu không tin cậy đến nạp mã

~~~mermaid
flowchart TD
    A["HTTP / JSON / queue / cấu hình lưu trữ"] --> B["Parse và schema validation"]
    B --> C{"Server kiểm tra khóa trong allowlist?"}
    C -->|Không| X["Từ chối; không thử nạp class"]
    C -->|Có| D["Registry: khóa nghiệp vụ → factory/class ref cố định"]
    D --> E["Kiểm quyền đối với action và resource"]
    E --> F["Khởi tạo implementation được duyệt"]
    F --> G["Thực thi trong môi trường ít quyền"]
    G --> H["Kết quả được kiểm tra/encode theo ngữ cảnh"]
~~~

Cách sai thường có luồng:

~~~text
req.body.className
  -> Class.forName / Type.GetType / importlib / dynamic import
  -> constructor hoặc static factory
  -> code được chạy bằng quyền của backend
~~~

Đoạn chuỗi ở đây có thể không chứa ký tự `;`, dấu nháy hay mã source mới. Lỗi không nhất thiết là *injection qua parser string literal*. Nó còn có thể là **unsafe dynamic code selection**, **unsafe class instantiation** hoặc bypass chính sách, vì đầu vào không tin cậy được trao quyền **chỉ định code**.

**Điều quan trọng:** allowlist lớp chỉ chặn một con đường điều khiển mã. Nếu ứng dụng còn dùng `eval`, shell command, unsafe deserialization hay expression evaluator từ dữ liệu user, chúng cần cơ chế phòng vệ riêng.

## 3. Ví dụ sai: Java Class.forName nhận tên lớp từ request

Giả sử một API xử lý báo cáo:

~~~java
// SAI: lớp thực thi được chọn trực tiếp từ request.
String className = request.getParameter("rendererClass");

Class<?> clazz = Class.forName(className);
Object renderer = clazz.getDeclaredConstructor().newInstance();

ReportRenderer selected = (ReportRenderer) renderer;
byte[] report = selected.render(reportData);
~~~

Mã này có nhiều vấn đề:

1. `className` chưa chứng minh lớp đó nằm trong danh sách nghiệp vụ được cho phép.
2. `Class.forName(String)` thường làm class được **initialize** theo cơ chế Java; static initializer có thể chạy trước khi code kiểm tra kiểu ở dòng cast.
3. `getDeclaredConstructor().newInstance()` khởi tạo object và có thể kích hoạt tác dụng phụ trong constructor; class không có constructor phù hợp sẽ gây exception.
4. Cast sang `ReportRenderer` xảy ra **sau** khi việc nạp/khởi tạo đã bắt đầu; cast thất bại không thu hồi những tác động đã xảy ra.
5. Classloader, dependencies và environment của tiến trình quyết định những lớp nào có thể được tìm thấy.
6. Một lớp triển khai `ReportRenderer` chưa chắc được người gọi **cấp quyền** dùng trong hành động hoặc tenant hiện tại.

Ví dụ này dùng để phát hiện luồng không an toàn; nó không hàm ý mọi tên lớp được gửi vào đều có thể tạo hành vi nguy hiểm. Khả năng tác động phụ thuộc classpath, quyền runtime, constructor, static initialization và các tính năng khác trong ứng dụng.

### “Không phải ai cũng đoán được class name” không phải authorization

Tên package/namespace hoặc FQCN không phải bí mật có thể dùng làm bảo vệ. Chúng có thể xuất hiện trong stack trace, source map, tài liệu, log, dependency metadata hoặc bytecode. Kể cả tên không đoán được, lựa chọn class bằng tên do client cung cấp vẫn không phải **mô hình quyền** đáng tin.

## 4. Vì sao blacklist, regex và giới hạn package prefix không đủ?

Các cách phòng vệ yếu:

~~~java
// SAI: tên lớp "trông hợp lệ" không có nghĩa được cấp quyền.
if (className.matches("[A-Za-z0-9_.$]+")) {
    Class.forName(className);
}

// SAI: toàn bộ package có thể chứa những lớp không dành cho client.
if (className.startsWith("com.example.reports.")) {
    Class.forName(className);
}
~~~

Regex chỉ xác nhận một dạng **cú pháp tên**, không xác nhận lớp đó an toàn hoặc được phép. Prefix package có thể chứa lớp nội bộ, lớp thử nghiệm, admin handlers, subclass có hành vi khác hoặc các implementation mới được thêm sau này.

Ngay cả khi chỉ cho phép một package, code vẫn gặp các bẫy:

| Kiểm tra yếu | Sai sót có thể xảy ra | Cách đúng |
|---|---|---|
| `startsWith("com.example.")` | Mở quyền cho lớp mới trong namespace | Registry exact keys/classes |
| Regex FQCN | Chỉ chứng minh định dạng | Chính sách allowlist rõ ràng |
| Blacklist tên nguy hiểm | Không thể liệt kê mọi class và side effect | Chỉ liệt kê những implementation được duyệt |
| `endsWith("Renderer")` | Mọi lớp tên Renderer có thể được gọi | Map alias nghiệp vụ sang class ref cụ thể |
| `Class.forName` rồi cast interface | Class có thể đã initialize trước khi cast | Quyết định class từ registry trước khi load |
| Tự thêm prefix/suffix vào tên từ client | Client vẫn chọn phần còn lại của code selector | Không dựng tên lớp từ input |
| Chỉ chấp nhận FQCN có chữ/số | Không ràng buộc hành động/quyền | Schema + authorization + registry |

**Allowlist tốt** thường không chứa tên class như một phần của API public. Client gửi `"pdf"`, `"csv"`, `"summary"` hoặc một loại nghiệp vụ; server map chúng sang factory đã được review.

## 5. Phương án ưu tiên: factory registry bằng class references

Trong nhiều trường hợp, không cần reflection hoặc dynamic class loading. Ví dụ Java:

~~~java
import java.util.Map;
import java.util.function.Supplier;

interface ReportRenderer {
    byte[] render(ReportData data);
}

final class RendererRegistry {
    private static final Map<String, Supplier<ReportRenderer>> FACTORIES =
        Map.of(
            "csv", CsvReportRenderer::new,
            "pdf", PdfReportRenderer::new
        );

    static ReportRenderer resolve(String requestedFormat) {
        if (requestedFormat == null) {
            throw new IllegalArgumentException("Missing report format");
        }

        Supplier<ReportRenderer> factory = FACTORIES.get(requestedFormat);
        if (factory == null) {
            throw new IllegalArgumentException("Unsupported report format");
        }

        return factory.get();
    }
}
~~~

Các tên `ReportData`, `CsvReportRenderer` và `PdfReportRenderer` đại diện cho các kiểu do dự án định nghĩa. Để biên dịch phải có implementation thực tế tương ứng; đoạn này minh họa **registry có kiểu rõ ràng**, không phải một project Java hoàn chỉnh.

Luồng:

~~~java
String format = validatedRequest.format();  // Chỉ "csv" hoặc "pdf".
authz.requirePermission(authContext, "report:export", reportId);

ReportRenderer renderer = RendererRegistry.resolve(format);
byte[] data = renderer.render(authorizedReportData);
~~~

Điều quan trọng:

1. **Keys** `"csv"` và `"pdf"` là API values, không phải FQCN do client cung cấp.
2. **Factory references** được biên dịch cùng mã nguồn đáng tin.
3. Mọi factory đều tạo `ReportRenderer`; compiler hỗ trợ kiểm tra kiểu.
4. Không có đường `Class.forName(userInput)` nên client không thể tự chọn lớp ngoài registry.
5. `Map.of` không chấp nhận null key; do đó validate null trước khi tra cứu.
6. Quyền export được kiểm tra **riêng** với lựa chọn format. Người dùng có thể được chọn PDF hợp lệ nhưng không có quyền xuất báo cáo đó.

Một registry không tự giới hạn CPU/memory của renderer; khi xử lý tài liệu lớn hoặc dữ liệu không tin cậy, vẫn cần resource limits và error handling.

### Dùng enum thay raw string khi có thể

~~~java
enum ReportFormat {
    CSV, PDF
}

static ReportRenderer newRenderer(ReportFormat format) {
    return switch (format) {
        case CSV -> new CsvReportRenderer();
        case PDF -> new PdfReportRenderer();
    };
}
~~~

`switch` expression trong ví dụ phù hợp các bản Java hiện đại (Java 14+); với phiên bản cũ dùng `switch` statement. API layer vẫn phải parse `format` theo hợp đồng và từ chối unknown values; không mặc định một chuỗi bất kỳ có thể `Enum.valueOf` rồi cho phép mọi quyền. Nếu enum thêm giá trị mới, yêu cầu review policy và kiểm thử cho giá trị ấy.

## 6. Nếu cần reflection: registry exact key → class đã duyệt

Một plugin framework đôi khi cần chọn implementation qua reflection. Vẫn có thể áp dụng class-name allowlist bằng cách **map từ alias nghiệp vụ sang FQCN cố định ở server**, thay vì cho client gửi FQCN:

~~~java
import java.lang.reflect.Constructor;
import java.util.Map;

public final class RendererLoader {
    private static final Map<String, String> ALLOWED_CLASSES = Map.of(
        "csv", "com.example.reports.CsvReportRenderer",
        "pdf", "com.example.reports.PdfReportRenderer"
    );

    private final ClassLoader trustedClassLoader;

    public RendererLoader(ClassLoader trustedClassLoader) {
        this.trustedClassLoader = trustedClassLoader;
    }

    public ReportRenderer instantiate(String format) throws Exception {
        if (format == null || !ALLOWED_CLASSES.containsKey(format)) {
            throw new IllegalArgumentException("Unsupported format");
        }

        String approvedClassName = ALLOWED_CLASSES.get(format);

        // Không yêu cầu initialize ngay lúc lấy Class reference.
        Class<?> loaded = Class.forName(
            approvedClassName,
            false,
            trustedClassLoader
        );

        // Chứng minh tính tương thích kiểu trước khi gọi constructor.
        Class<? extends ReportRenderer> rendererClass =
            loaded.asSubclass(ReportRenderer.class);

        Constructor<? extends ReportRenderer> constructor =
            rendererClass.getConstructor();

        return constructor.newInstance();
    }
}
~~~

**Đây chỉ là một cấu trúc minh họa** với các class do dự án cài đặt, public no-arg constructor và một trusted classloader được chọn/cấu hình an toàn. Cần thay FQCN bằng đúng implementation đã build và kiểm tra trong dự án.

Giải thích theo thứ tự:

1. **Kiểm tra exact alias** trước khi gọi bất kỳ API nạp class nào.
2. Lấy FQCN từ map tĩnh trong code, **không nối hoặc resolve thêm từ input**.
3. `Class.forName(name, false, loader)` yêu cầu **không initialize class ngay ở lời gọi này**; đây là hỗ trợ để kiểm tra kiểu trước, **không** phải sandbox hay bảo đảm không có side effect trong toàn vòng đời.
4. `asSubclass(ReportRenderer.class)` xác nhận tính tương thích về type; exception phải được xử lý an toàn.
5. `getConstructor().newInstance()` vẫn có thể kích hoạt **class initialization, constructor và code phụ thuộc**. Chỉ gọi sau khi class được duyệt và context/quyền hợp lệ.
6. Nếu classloader có thể bị người khác thay cấu hình hoặc nạp bytecode không tin cậy vào cùng FQCN, **một tên class đã allowlist chưa đủ**.

### Vì sao kiểm tra kiểu không đồng nghĩa kiểm tra quyền?

Hai class đều implement `ReportRenderer` có thể có quyền và tác dụng khác nhau: một class chỉ chuyển đổi dữ liệu đã lọc; class khác truy vấn database trực tiếp hoặc ghi file hệ thống. `asSubclass` chỉ xác nhận **kiểu Java**, không xác nhận implementation phù hợp quyền của người dùng.

Trong code production, ưu tiên **injected factories** hoặc DI container khi có thể, để tránh reflection và giảm bề mặt classloading không cần thiết.

## 7. Class initialization và constructor side effects

Trong Java, nhiều thao tác có thể dẫn tới initialization hoặc thực thi mã. Vì vậy thứ tự **validate → authorize → select implementation → instantiate → execute** quan trọng.

~~~java
// SAI: nạp/khởi tạo trước rồi mới xem có đúng loại hay không.
Class<?> candidate = Class.forName(requestedName);
Object instance = candidate.getDeclaredConstructor().newInstance();
if (!(instance instanceof ReportRenderer)) {
    throw new IllegalArgumentException("Wrong type");
}
~~~

Rủi ro:

- Static initializer có thể thực hiện I/O, nạp config hoặc đăng ký tài nguyên.
- Constructor có thể truy cập filesystem, kết nối mạng, tạo thread hoặc thay đổi state.
- Factory method hoặc dependency injection có thể thực thi code khác khi resolve bean.
- Exception không tự rollback file/network side effects.
- Nếu quá trình kiểm quyền thực hiện sau constructor, người gọi có thể kích hoạt tác động trước khi bị từ chối.

Ngay cả overload `Class.forName(name, false, loader)` chỉ hoãn initialization trong điều kiện cụ thể của Java API. Việc instantiate sau đó vẫn khởi chạy logic của class. `ClassLoader.loadClass` cũng không phải lớp bảo vệ quyền. Không tìm “cách load an toàn mọi class”, mà nên **không cho input chưa tin cậy tự chọn class**.

## 8. Java Spring/DI: không biến bean name thành quyền

Spring hoặc một DI container có thể cho lấy component theo tên. Pattern cần thận trọng:

~~~java
// SAI về thiết kế API nếu beanName đến trực tiếp từ client.
String beanName = request.getParameter("handler");
Object bean = applicationContext.getBean(beanName);
~~~

Tên bean có thể trùng với các component nội bộ được đăng ký cho mục đích khác. Dù `getBean` không nạp bytecode tùy ý từ bên ngoài, nó có thể trả hoặc khởi tạo một bean không dành cho client.

Thiết kế thay thế:

~~~java
import java.util.Map;
import org.springframework.stereotype.Service;

@Service
public class ExportService {
    private final Map<String, ReportRenderer> publicRenderers;

    public ExportService(
            CsvReportRenderer csvRenderer,
            PdfReportRenderer pdfRenderer) {
        this.publicRenderers = Map.of(
            "csv", csvRenderer,
            "pdf", pdfRenderer
        );
    }

    public byte[] export(
            String format,
            ReportData report,
            AuthorizationContext auth) {
        if (format == null) {
            throw new IllegalArgumentException("Missing format");
        }
        auth.requireExportPermission(report.id());

        ReportRenderer renderer = publicRenderers.get(format);
        if (renderer == null) {
            throw new IllegalArgumentException("Unsupported format");
        }
        return renderer.render(report);
    }
}
~~~

Ví dụ giả định các implementation là Spring beans và `AuthorizationContext` là API nội bộ. `Map.of` không chấp nhận null khi lookup, vì vậy ví dụ kiểm tra `format == null` trước `get`; controller/service boundary vẫn cần xác nhận giá trị thuộc enum được công bố. Không đưa **toàn bộ bean map của container** ra public API nếu chỉ cần hai implementation.

Nếu resolver/mapping dùng tên bean trong config, config đó phải nằm trong nguồn đáng tin, có schema và quy trình review. Không sử dụng một property từ request để gọi bean name hay bean definition tùy ý.

## 9. Deserialization: khóa type discriminator không nên là FQCN

Các trình deserialize hỗ trợ polymorphism có thể dựng đối tượng theo **type indicator** trong JSON/XML/YAML. Nếu thư viện nhận một FQCN trong payload, nó có thể mở ra lựa chọn type ngoài hợp đồng, tùy cấu hình và phiên bản.

Ví dụ thiết kế API yếu:

~~~json
{
  "@class": "com.example.some.package.ArbitraryType",
  "data": {}
}
~~~

Không nên thiết kế public payload cho phép client chỉ định class name. Trong Jackson, những cơ chế polymorphic type information như `Id.CLASS` hoặc default typing cần được đánh giá đặc biệt cẩn thận khi xử lý dữ liệu không tin cậy. Không kết luận mọi cấu hình/Jackson version đều có cùng khai thác; chính sách type phải xác định rõ các lớp được phép.

### Sử dụng logical type names được duyệt

~~~java
import com.fasterxml.jackson.annotation.JsonSubTypes;
import com.fasterxml.jackson.annotation.JsonTypeInfo;

@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "kind"
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = ReportCsvRequest.class, name = "csv"),
    @JsonSubTypes.Type(value = ReportPdfRequest.class, name = "pdf")
})
interface ReportRequest {
}
~~~

Ở đây `kind` dùng **tên logic** `csv`/`pdf` với các subtype được khai báo trước. Đây là một phần của allowlist type; vẫn cần schema cho field bên trong mỗi DTO, unknown-property policy, authorization, object mapping và kiểm thử trên đúng phiên bản thư viện.

Đừng nhầm **chỉ có hai type names được nhận** với “cả hai thao tác đều được cấp quyền”. Ví dụ user có thể được phép tạo bản preview CSV nhưng không có quyền chạy quy trình xuất PDF đầy đủ.

Với các serializer/deserializer khác hoặc cơ chế truyền object giữa microservices, hãy tránh bật tính năng **auto-instantiation type từ class name** trên input không tin cậy. Type discriminator công khai nên là enum/alias ổn định, không phụ thuộc cấu trúc package nội bộ.

## 10. Python: registry trực tiếp thay vì importlib từ đầu vào

Pattern không nên dùng ở HTTP boundary:

~~~python
import importlib

def build_handler_unsafe(request_json):
    # SAI: client chọn module và class được import/khởi tạo.
    module = importlib.import_module(request_json["module"])
    handler_cls = getattr(module, request_json["className"])
    return handler_cls()
~~~

`importlib.import_module` thực thi quá trình import module Python, có thể chạy **module-level code**. `getattr` và constructor mở thêm những đường chọn mã và side effects. Input được kiểm tra chỉ là một chuỗi module path hợp lệ chưa chứng minh quyền sử dụng.

Một registry rõ ràng:

~~~python
from collections.abc import Callable


class CsvHandler:
    def export(self, report):
        return b"csv output"


class PdfHandler:
    def export(self, report):
        return b"pdf output"


HANDLER_FACTORIES: dict[str, Callable[[], object]] = {
    "csv": CsvHandler,
    "pdf": PdfHandler,
}


def make_handler(raw_format: str, auth, report_id: str):
    if type(raw_format) is not str:
        raise ValueError("Invalid format type")
    if raw_format not in HANDLER_FACTORIES:
        raise ValueError("Unsupported format")
    if not auth.can_export(report_id):
        raise PermissionError("Forbidden report")

    return HANDLER_FACTORIES[raw_format]()
~~~

`CsvHandler`, `PdfHandler` chỉ minh họa kiến trúc, không phải engine PDF/CSV hoàn chỉnh. Ở dự án thật nên khai báo interface/protocol tương ứng và các factory có kiểu rõ ràng. Registry map tới **class objects/callables được import cố định**, không map từ input sang một chuỗi đưa vào `importlib`.

**Không dùng `eval` hay `getattr(__import__(...), rawName)` để “tiện” tạo class.** Nếu cần plugin động, manifest và package phải trải qua quy trình tin cậy; client chỉ được chọn plugin ID trong danh mục server cho phép.

## 11. .NET: không dùng Type.GetType với tên do client tự chọn

Với .NET, pattern cần xem xét:

~~~csharp
// SAI nếu request.HandlerType đến trực tiếp từ client.
Type? type = Type.GetType(request.HandlerType);
object? instance = type is null
    ? null
    : Activator.CreateInstance(type);
~~~

Việc resolve type từ chuỗi và kích hoạt constructor không bảo đảm type phù hợp quyền nghiệp vụ. Khả năng tìm thấy type phụ thuộc assembly, load context và cách giải quyết type name; không giả định chuỗi bất kỳ sẽ nạp được bất kỳ assembly nào.

Registry bằng delegates:

~~~csharp
using System;
using System.Collections.Generic;

public interface IReportHandler {
    byte[] Export(ReportData report);
}

public static class ReportHandlers {
    private static readonly IReadOnlyDictionary<
        string, Func<IReportHandler>> Factories =
        new Dictionary<string, Func<IReportHandler>>(
            StringComparer.Ordinal
        ) {
            ["csv"] = () => new CsvReportHandler(),
            ["pdf"] = () => new PdfReportHandler()
        };

    public static IReportHandler Create(string format) {
        if (format is null ||
            !Factories.TryGetValue(format, out var factory)) {
            throw new ArgumentException("Unsupported format");
        }
        return factory();
    }
}
~~~

`ReportData`, `CsvReportHandler` và `PdfReportHandler` là các kiểu do ứng dụng cung cấp. Nếu cần resolve type bằng reflection trong vùng nội bộ, vẫn kiểm tra exact allowlist, assignability với `IReportHandler`, constructor và nguồn assembly trước khi instantiate; không để client chọn assembly-qualified name.

## 12. PHP và JavaScript/TypeScript: nguyên tắc tương tự

### PHP: dynamic class name có thể kích hoạt autoload

~~~php
<?php
// SAI nếu $rawClass đến trực tiếp từ request.
$rawClass = $_POST['className'] ?? '';
$service = new $rawClass();
~~~

Trong các ứng dụng PHP, class resolution còn có thể đi qua autoloaders; việc kiểm tra `class_exists($rawClass)` không tự làm class đó đáng tin và trong các cấu hình thông dụng có thể kích hoạt autoload. Dùng alias nghiệp vụ và factory do code lựa chọn:

~~~php
<?php
function makeRenderer(string $format): ReportRenderer {
    return match ($format) {
        'csv' => new CsvReportRenderer(),
        'pdf' => new PdfReportRenderer(),
        default => throw new InvalidArgumentException('Unsupported format'),
    };
}
~~~

`match` được hỗ trợ từ PHP 8.0. Các class/interface giả định đã được ứng dụng định nghĩa. Quyền export và dữ liệu report cần được xác thực độc lập trước khi renderer chạy.

### JavaScript: không lấy đường dẫn import từ request

~~~javascript
// SAI nếu moduleSpecifier đến trực tiếp từ client.
const moduleSpecifier = req.body.module;
const plugin = await import(moduleSpecifier);
await plugin.run();
~~~

Với môi trường bundler/Node/browsers, khả năng resolve dynamic import phụ thuộc runtime và cấu hình; nhưng **đầu vào vẫn đang quyết định module được nạp**.

Registry với import cố định:

~~~javascript
import { CsvRenderer } from "./renderers/csv.js";
import { PdfRenderer } from "./renderers/pdf.js";

const RENDERERS = Object.freeze({
  csv: () => new CsvRenderer(),
  pdf: () => new PdfRenderer()
});

function createRenderer(format) {
  if (
    typeof format !== "string" ||
    !Object.prototype.hasOwnProperty.call(RENDERERS, format)
  ) {
    throw new Error("Unsupported format");
  }
  return RENDERERS[format]();
}
~~~

Khi dùng `Object.create(null)` hoặc `Map` cũng phải validate input và chỉ chứa factory được duyệt. `Object.prototype.hasOwnProperty.call` trong ví dụ tránh vô tình truy cập các thuộc tính kế thừa như `constructor`. Không dùng `globalThis[rawName]`, `eval(rawName)` hoặc tạo đường dẫn import bằng việc nối tên client.

## 13. Tên class được duyệt chưa chứng minh bytecode đáng tin

Một allowlist có thể viết:

~~~text
report.pdf -> com.example.reports.PdfReportRenderer
~~~

Nhưng câu hỏi tiếp theo là: **lớp có FQCN đó được lấy từ đâu?**

Lựa chọn một tên class an toàn về policy không bảo đảm binary thực sự được nạp là phiên bản đã được review. Trong các hệ thống hỗ trợ classloader, plugin directory, hot reload hoặc module resolution động, nhiều yếu tố có thể ảnh hưởng nguồn class:

- File JAR/package chứa class có thể đã bị thay đổi bởi người không có quyền.
- Một classloader/plugin loader có thể ưu tiên một nguồn khác so với loader mà lập trình viên mong đợi.
- Mã có thể đến từ dependency mới, artifact bị thay thế hoặc kho package không được kiểm soát.
- Một plugin đã được duyệt ở phiên bản trước có thể được cập nhật với hành vi khác.
- Class có tên hợp lệ có thể nạp dependencies hoặc khởi tạo component có tác dụng phụ.
- Trên Python, `sys.path` và import resolution cũng phụ thuộc môi trường và vị trí package; trên Node.js, module resolution phụ thuộc cấu hình runtime/bundler.

Vì vậy cần phân biệt hai bất biến:

| Bất biến | Câu hỏi | Cơ chế |
|---|---|---|
| **Selection authorization** | Người dùng có được chọn loại handler này không? | Exact allowlist + quyền theo hành động |
| **Code integrity/provenance** | Handler được chọn có phải mã từ nguồn đã duyệt không? | Build provenance, kiểm soát artifact/classloader và dependency |

Registry tĩnh với class references giảm đường đi qua name resolution động. Nếu thật sự cần plugin runtime, phải thiết kế thêm cơ chế tin cậy cho plugin package, nguồn tải, phiên bản và đường dẫn nạp.

### Lưu ý về classloader

`Class.forName(approvedName, false, trustedLoader)` chỉ có ý nghĩa khi **trustedLoader thực sự được kiểm soát**. Đừng để client gửi classloader ID, URL của JAR, plugin directory hoặc đường dẫn code. Không nên coi một classloader tùy ý là “sandbox”: nhiều runtime nạp class vào cùng process hoặc cấp chung quyền truy cập tài nguyên; isolation phải được thiết kế và kiểm chứng.

Nếu ứng dụng buộc phải chạy mã plugin của bên thứ ba có mức tin cậy thấp, cân nhắc **tách tiến trình/container** với giao thức IPC có schema và quyền hạn chế, thay vì chỉ dùng reflection hoặc một interface Java.

## 14. Allowlist các lớp khác với danh sách package được cài đặt

Trong hệ thống lớn có thể tồn tại hàng nghìn class, nhưng API chỉ có vài hành động công khai. Registry nên được thiết kế theo **năng lực nghiệp vụ**:

~~~text
API type  -> implementation/factory được phép
-------------------------------------------
"csv"     -> CsvReportRenderer
"pdf"     -> PdfReportRenderer
~~~

Không:

~~~text
Client className
  -> tìm trong mọi lớp trên classpath
  -> nếu implement interface thì khởi tạo
~~~

Lý do:

1. Interface thường mô tả **hợp đồng kỹ thuật**, không mô tả ai được quyền kích hoạt implementation.
2. Một lớp nội bộ có thể implement cùng interface để chạy migration, debug, tác vụ quản trị hoặc xử lý đặc quyền.
3. Thêm lớp mới trong lần phát hành sau không nên tự động mở thêm hành động công khai.
4. Package prefix thay đổi cùng cấu trúc code, không phải chính sách bảo mật ổn định.
5. Alias nghiệp vụ ổn định hơn FQCN; có thể refactor tên package mà không thay API contract.

Một cách quản trị đơn giản là coi mỗi mục registry như một tính năng cần code review: mục đích, hành động được phép, input schema, quyền tối thiểu, side effects, output và test. Không thêm toàn bộ implementers tự phát hiện bằng classpath scanning rồi cho client chọn tất cả nếu chưa có bước phê duyệt riêng.

## 15. Allowlist phải gắn với quyền theo hành động

Giả sử registry có hai lựa chọn hoàn toàn hợp lệ:

~~~text
previewPdf  -> PreviewPdfHandler
exportPdf   -> ExportPdfHandler
~~~

Người dùng có thể được quyền xem bản preview nhưng không được tải file đầy đủ. Vì vậy `"exportPdf"` **được allowlist** vẫn không có nghĩa user hiện tại được quyền gọi.

Một thiết kế tốt có thể mô tả:

~~~text
CLIENT_ACTION
   |
   v
Schema/allowlist: action tồn tại?
   |
   v
Authorization: user có quyền action trên resource này?
   |
   v
Resolve factory đã duyệt
   |
   v
Khởi tạo và thực thi với dữ liệu đã được cấp quyền
~~~

Ví dụ Java với bảng mô tả quyền tối thiểu:

~~~java
import java.util.Map;
import java.util.function.Supplier;

record HandlerPolicy(
    String permission,
    Supplier<ReportHandler> factory
) {}

final class HandlerDispatcher {
    private static final Map<String, HandlerPolicy> POLICIES = Map.of(
        "previewPdf",
        new HandlerPolicy("report:preview", PreviewPdfHandler::new),
        "exportPdf",
        new HandlerPolicy("report:export", ExportPdfHandler::new)
    );

    static ReportHandler resolve(
            String action,
            String reportId,
            AuthContext auth) {

        if (action == null || !POLICIES.containsKey(action)) {
            throw new IllegalArgumentException("Unsupported action");
        }

        HandlerPolicy policy = POLICIES.get(action);
        auth.requirePermission(policy.permission(), reportId);
        return policy.factory().get();
    }
}
~~~

`ReportHandler`, `PreviewPdfHandler`, `ExportPdfHandler` và `AuthContext` là các thành phần giả định; mã minh họa yêu cầu Java có hỗ trợ `record` và constructor references. Phần then chốt là **kiểm quyền trước khi khởi tạo handler**. Việc `AuthContext` nhận `reportId` chỉ an toàn nếu nó tự xác minh người dùng với tài nguyên thực tế; một ID hợp lệ về regex không phải bằng chứng quyền.

### Quyền khác nhau theo tenant hoặc loại dữ liệu

Một action có thể hợp lệ với tenant A nhưng bị khóa với tenant B, hoặc chỉ được dùng trên báo cáo không chứa PII. Khi đó, policy phải kiểm tra:

- Người gọi đã xác thực là ai; token/session có hợp lệ không?
- Tenant đang hoạt động có được xác minh membership không?
- Action có được vai trò và gói tính năng của tenant cho phép không?
- Resource có thuộc scope và trạng thái phù hợp không?
- Dữ liệu được đưa cho handler đã loại các field mà caller không được đọc chưa?

Đừng dùng `req.body.role` hay `req.body.tenantId` để tự nâng quyền chỉ vì giá trị có enum hợp lệ.

## 16. Tính chính xác của tên lớp, alias và canonicalization

Một class name, type discriminator hoặc plugin ID có thể đi qua URL parsing, JSON decoding, Unicode normalization, key lookup và một hoặc nhiều tầng chuyển đổi. Nguyên tắc là **quyết định trên giá trị cuối cùng**:

1. Parse đúng giao thức theo trách nhiệm của từng tầng; không kiểm tra chuỗi raw rồi decode thêm sau đó.
2. Validate **kiểu scalar**. Không ép object, array hoặc null thành tên class.
3. Định nghĩa chính sách độ dài và enum/alias được phép.
4. So sánh **exact key** theo quy tắc case-sensitive hoặc case-insensitive đã công bố, nhất quán giữa các tầng.
5. Không tự động thêm package prefix/suffix từ đầu vào để tạo FQCN.
6. Không fallback sang tên class, bean name hoặc dynamic import nếu alias lookup thất bại.
7. Khi có alias cũ, ghi rõ mapping và thời hạn hỗ trợ, không dùng fuzzy matching.

Ví dụ một API chỉ hỗ trợ `"pdf"` và `"csv"` có thể chọn **so sánh chính xác, phân biệt chữ hoa/thường**:

~~~json
{
  "format": "pdf"
}
~~~

`"PDF"` hoặc `" Pdf "` có thể bị từ chối theo hợp đồng. Nếu sản phẩm muốn chấp nhận khoảng trắng/viết hoa khác nhau, hãy normalize có kiểm soát **trước allowlist lookup** và chỉ tạo alias chính thức, không normalize thành class path mới. Không áp dụng các quy tắc Unicode normalization khác nhau ở nhiều lớp đến mức một key đã kiểm tra lại đổi nghĩa khi được sử dụng.

### Những chuỗi đặc biệt không được trở thành class selector

Trong Java, biểu diễn runtime của array type, nested/inner class, primitive type và descriptor có quy tắc khác class name thông thường. Không cần cố liệt kê/blacklist mọi dạng ấy nếu API chỉ nhận các alias nghiệp vụ đã được map rõ ràng. Regex FQCN dù đầy đủ vẫn không thể thay vai trò của allowlist.

## 17. Class name không phải nguồn code duy nhất

Một ứng dụng có thể sử dụng tên lớp làm đầu vào cho **một hệ thống diễn giải khác**, chẳng hạn:

- Expression Language có khả năng tham chiếu type, method hoặc property.
- Cấu hình bean definition và dependency injection expression.
- YAML/XML deserialization có type tags hoặc polymorphic type identifiers.
- Template engine cho phép resolve class/helper.
- Plugin manifest nêu entrypoint bằng module/class path.
- DSL phục vụ automation, workflow hoặc scheduled jobs.

Trong những trường hợp này, **lỗ hổng không luôn nằm ở lệnh `Class.forName` hiển thị trực tiếp**. Thư viện hoặc framework có thể làm type resolution ở phía trong.

Ví dụ sai ở mức thiết kế:

~~~text
HTTP request chứa expressionString
  -> framework expression evaluator
  -> expression được phép resolve class/method
  -> đối tượng/method có quyền backend
~~~

Giải pháp không phải chỉ thêm regex cho chữ cái trong `expressionString`. Cần xác định **ngôn ngữ thực sự được engine đánh giá** và giới hạn khả năng của nó. Nếu chỉ cần chọn một hành động, dùng enum/registry. Nếu cần một DSL có kiểm soát, parse thành AST với những node và phép toán được phép; không cho trực tiếp gọi lớp/phương thức tùy ý.

Tương tự, đừng dùng class-name allowlist để biện hộ cho việc nhận source code JavaScript/Python rồi gọi `eval`: đó là **một sink code injection khác**, cần loại bỏ hoặc cô lập theo mô hình thực thi riêng.

## 18. Second-order code selection: tên lớp lấy lại từ database

Một API có thể lưu lựa chọn report type an toàn:

~~~json
{
  "scheduleId": "weekly-sales",
  "renderer": "pdf"
}
~~~

Về sau, một background worker đọc cấu hình và chạy báo cáo. Những sai lầm thường gặp:

~~~java
// SAI: dữ liệu lưu trước được dùng như tên class trực tiếp.
String className = persistedJob.getRendererClass();
Object handler = Class.forName(className)
    .getDeclaredConstructor()
    .newInstance();
~~~

Rủi ro là **second-order injection/unsafe code selection**: dữ liệu có thể từng đến từ người dùng, file import, công cụ quản trị, phiên bản API cũ hoặc hệ thống đối tác. Việc nó đã qua một lần lưu trữ không khiến nó thành code đáng tin.

Thiết kế tốt hơn:

~~~java
String format = persistedJob.getFormat();
authz.requireJobPermission(
    persistedJob.getOwnerId(),
    persistedJob.getReportId(),
    "report:export"
);
ReportRenderer renderer = RendererRegistry.resolve(format);
~~~

Phải kiểm tra lại:

1. `format` thuộc registry **hiện hành**, không phải một giá trị từng được duyệt từ nhiều năm trước.
2. Người/tenant có quyền xuất báo cáo **tại thời điểm job chạy**; quyền có thể đã bị thu hồi.
3. Job không lấy classloader path, plugin URL, output path hoặc executable từ cấu hình raw.
4. Tài liệu đầu vào đã được kiểm scope, không chỉ kiểm quyền chọn renderer.
5. Không có fallback sang `Class.forName` hoặc `importlib` khi plugin ID không còn tồn tại.

Nếu hệ thống hỗ trợ job đã được duyệt bởi administrator, cần phân biệt **quyền quản trị cấu hình** với **quyền người dùng cuối kích hoạt job**. Một job chạy với service account có quyền cao vẫn phải thực thi policy được thiết kế, không coi mọi cấu hình lưu trữ là trusted code.

## 19. Plugin architecture: quy trình tin cậy độc lập với class allowlist

Một ứng dụng plugin có thể cần nạp class mới mà không triển khai lại mọi chức năng. Khi đó, không thể bỏ class loader; nhưng có thể **tách các vai trò**:

| Bên liên quan | Được làm gì? | Không được làm gì? |
|---|---|---|
| Người dùng cuối | Chọn plugin ID đã được bật cho tenant | Gửi arbitrary FQCN/JAR URL/source code |
| Administrator được ủy quyền | Duyệt/bật phiên bản plugin theo policy | Tự động trao toàn bộ quyền OS cho plugin |
| Build/release pipeline | Kiểm tra, ký/xuất bản artifact đáng tin | Chấp nhận artifact bị thay sau kiểm chứng |
| Runtime registry | Ánh xạ plugin ID/version → entrypoint đã duyệt | Fallback tới class tên bất kỳ |
| Plugin worker | Thực thi chức năng trong phạm vi được cấp | Đọc mọi secret/file/network không liên quan |

### Chuỗi kiểm soát đề xuất

~~~text
Plugin package
  -> kiểm tra nguồn cung/cấu phần/phiên bản
  -> review tính năng và permissions
  -> publish artifact có integrity metadata
  -> registry server ghi plugin ID được phép
  -> tenant/admin bật theo quyền
  -> request chọn plugin ID, không chọn class name
  -> runtime kiểm quyền + lấy approved entrypoint
  -> chạy trong môi trường ít quyền
~~~

Các biện pháp như ký artifact, checksum, SBOM, provenance, dependency pinning hoặc môi trường build tin cậy hỗ trợ xác minh **nguồn gốc và tính toàn vẹn**, không tự chứng minh plugin có logic an toàn. Cần đánh giá chức năng plugin, dữ liệu nó được phép truy cập, lifecycle và cách cập nhật/thu hồi.

Với plugin thực sự không đáng tin, **allowlist class name không tạo sandbox**. Cần cân nhắc tiến trình riêng với quyền OS/network/filesystem giới hạn, giao thức IPC đã validate, deadline, quota và audit. Không dựa vào Java SecurityManager như một giải pháp sandbox phổ quát cho các JDK hiện đại.

## 20. Rủi ro của constructor và dependency injection

Ngay cả class nằm trong allowlist cũng có thể tạo side effects khi khởi tạo:

- Constructor truy vấn database hoặc gọi dịch vụ ngoài.
- Static initializer tải cấu hình, tạo file, đăng ký hook, mở connection.
- DI container resolve một graph dependencies có quyền rộng hơn handler cần.
- Factory khởi tạo singleton shared state và lưu dữ liệu từ một tenant để tái sử dụng ở tenant khác.
- Plugin mở thread/background task trước khi kiểm tra quyền.
- Lazy initialization làm code chạy lần đầu tại thời điểm khó dự đoán.

Một thứ tự nghiệp vụ đáng tin:

~~~text
parse request
  -> schema validation
  -> action và class alias allowlist
  -> authorize user + resource + capability
  -> resolve đã duyệt
  -> instantiate với dependencies hạn chế
  -> execute với validated inputs
  -> kiểm output và giới hạn tài nguyên
~~~

Nếu DI container khởi tạo singleton trước khi nhận request, phải bảo đảm constructor không sử dụng dữ liệu không tin cậy hoặc thực hiện thao tác cần authorization theo request. Điều kiện “authorize trước instantiate” áp dụng khi việc instantiate thực sự xảy ra ở request path; đối với singleton eager, phải thiết kế **side effects ở thời điểm bootstrap** riêng.

Không khởi tạo một class ngoài allowlist để “thử xem nó có đúng interface không”. Lỗi cast xảy ra sau đó không đảo ngược tác động trước khi cast.

## 21. Validation, authorization, type compatibility và integrity khác nhau

| Lớp | Câu hỏi | Ví dụ kiểm soát |
|---|---|---|
| Schema validation | Input có đúng kiểu và định dạng không? | `format` là string, không phải array/object |
| Exact allowlist | Key có được ứng dụng công bố không? | `format ∈ {csv,pdf}` |
| Type compatibility | Implementation có đúng interface không? | `asSubclass(ReportRenderer.class)` |
| Authorization | Caller có được làm action với resource không? | `report:export` trên report ID đã kiểm scope |
| Code provenance | Bytecode/package có từ nguồn đáng tin không? | Artifact/loader/dependency được kiểm soát |
| Resource isolation | Code được phép gây tác động đến đâu? | Account ít quyền, sandbox, quota |
| Output safety | Kết quả đưa đi đâu và được diễn giải thế nào? | Encoding HTML, binding SQL, tránh ghi secrets |

Không lớp nào tự thay thế tất cả lớp còn lại. Một class hợp lệ theo type nhưng không thuộc quyền là lỗi authorization; một class được phép nhưng package bị thay thế là lỗi provenance/integrity; một class từ nguồn tin cậy nhưng sử dụng raw SQL có thể vẫn dẫn tới injection khác.

## 22. Kiểm soát lỗi, logging và khả năng quan sát

Khi một alias không nằm trong allowlist, nên **fail closed**: từ chối bằng lỗi API phù hợp, không thử đoán class name hoặc rơi sang reflection fallback.

Ví dụ nguyên tắc:

~~~text
format="pdf"           -> registry hit, kiểm quyền, thực thi
format="unknown"       -> validation error, không instantiate
format=null            -> validation error, không instantiate
format={"class":"..."} -> schema error, không instantiate
~~~

Hạn chế trả về stack trace có tên class nội bộ, đường dẫn JAR, package, assembly hoặc file cấu hình. Cần phân biệt lỗi của khách hàng (`400`/validation) với lỗi runtime (`500`/server) và lỗi quyền (`403` hoặc phản hồi theo policy), nhưng không sử dụng mã HTTP thay cho kiểm tra thực tế.

**Logging nên ưu tiên:** correlation ID, alias đã được chuẩn hóa, action, resource ID đã ẩn danh nếu cần, tên registry/policy, tình trạng allowlist hit/miss, thời gian thực thi và mã lỗi. Không log token, thông tin cá nhân, toàn bộ payload hoặc chi tiết secret mà handler xử lý.

Nếu hệ thống có nhiều lần thử alias sai, đó có thể là input không hợp lệ hoặc dấu hiệu dò chức năng; theo dõi tỷ lệ lỗi hợp lý, áp dụng rate limit và không tiết lộ danh mục class nội bộ cho caller không có quyền.

### Giới hạn chi phí thực thi

Một renderer nằm trong allowlist vẫn có thể xử lý tài liệu lớn, mở nhiều file, tiêu thụ RAM/CPU hoặc sinh dữ liệu output quá mức. Cần giới hạn kích thước input, thời gian, số bản ghi, số job đồng thời và dung lượng output. Nếu code chạy trong cùng process, timeout ở layer HTTP không nhất thiết ngắt được mọi tác vụ bên trong; chọn cơ chế hủy/isolated worker phù hợp workload.

## 23. Ma trận kiểm thử class name allowlist

Những ca kiểm thử nên bao phủ **đầu vào**, **lựa chọn implementation**, **quyền**, **hành vi tải mã** và **kết quả thực thi**. Chỉ assert endpoint trả `200` hay `400` không đủ để phát hiện việc nạp class trước validation.

| Ca kiểm thử | Dữ liệu hoặc điều kiện | Kết quả mong đợi |
|---|---|---|
| Alias hợp lệ | `format="csv"` | Dùng đúng `CsvReportRenderer` |
| Alias hợp lệ khác | `format="pdf"` | Dùng đúng `PdfReportRenderer` |
| Unknown alias | `format="somethingElse"` | Từ chối; không gọi loader/factory nào |
| FQCN từ client | `format="com.example.SomeClass"` | Không được chấp nhận như public alias |
| Tên lớp cùng package | Một FQCN khác có chung prefix | Không được nạp chỉ vì prefix đúng |
| Đuôi tên giống class được duyệt | `MyPdfRenderer` | Không dùng suffix/regex để cho phép |
| Null và kiểu sai | `null`, array, object, số | Schema từ chối trước lookup |
| Khác chữ hoa/thường | `"PDF"`, `"Pdf"` | Theo hợp đồng canonicalization, không fuzzy lookup |
| Dư khoảng trắng | `" pdf "` | Theo hợp đồng, không biến thành FQCN |
| Property kế thừa | `"constructor"`, `"toString"` | Không chọn thuộc tính prototype như factory |
| Cấu trúc lồng nhau | `{"className": "..."}` thay string | Từ chối |
| Class có cùng interface | Class nội bộ implement `ReportRenderer` | Không được phép nếu không trong registry |
| Class khác interface | Type không implement interface | Không instantiate bằng reflection |
| Class có constructor tác dụng phụ | Class test với counter/observer | Input không duyệt không gây constructor call |
| Loader fallback | Alias unknown | Không gọi `Class.forName` hoặc `importlib` làm fallback |
| Quyền preview | User chỉ có `report:preview` | Không được gọi export factory |
| ID ngoài tenant | Report có thật nhưng tenant khác | Từ chối trước khi khởi tạo/đọc dữ liệu |
| Quyền bị thu hồi | Job đã lưu từ trước | Revalidate và từ chối ở lần chạy mới |
| Config cũ | Plugin alias đã bỏ | Fail closed, không tìm class theo raw string |
| Artifact bị thay | Cùng FQCN nhưng package khác provenance | Không được runtime chấp nhận theo policy |
| Classloader khác | Loader không nằm trong cấu hình tin cậy | Không dùng để nạp plugin |
| Dữ liệu output nhạy cảm | Handler hợp lệ nhưng response có PII | Policy projection/output vẫn được áp dụng |
| Chi phí tài nguyên | Input rất lớn hoặc nhiều job | Quota/timeouts có hiệu lực |
| Nhiều request đồng thời | Singleton factory/bean dùng shared state | Không rò rỉ dữ liệu giữa user/tenant |

### Kiểm tra thứ tự: fail trước khi instantiate

Một bài test mạnh nên ghi nhận các sự kiện theo thứ tự:

~~~text
parse -> validate alias -> authorize -> instantiate -> execute
~~~

Với alias không hợp lệ, sự kiện mong muốn chỉ là:

~~~text
parse -> validation failed
~~~

Với người dùng không có quyền nhưng alias hợp lệ:

~~~text
parse -> validation passed -> authorization failed
~~~

**Không có** sự kiện constructor, static factory, plugin load hoặc external I/O trước khi từ chối. Có thể kiểm tra qua mock/spy ở boundary giữa registry và factory; với plugin loader thực, cần thêm integration test chứng minh hệ thống không nạp artifact ngoài danh mục đã phê duyệt.

## 24. Unit test Java: alias chính xác và không fallback

Ví dụ với JUnit 5, giả định các class ở mục 5 đã được định nghĩa và phù hợp test setup:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class RendererRegistryTest {
    @Test
    void csvAliasSelectsCsvRenderer() {
        ReportRenderer renderer = RendererRegistry.resolve("csv");
        assertInstanceOf(CsvReportRenderer.class, renderer);
    }

    @Test
    void pdfAliasSelectsPdfRenderer() {
        ReportRenderer renderer = RendererRegistry.resolve("pdf");
        assertInstanceOf(PdfReportRenderer.class, renderer);
    }

    @Test
    void fqcnCannotChooseArbitraryClass() {
        assertThrows(
            IllegalArgumentException.class,
            () -> RendererRegistry.resolve(
                "com.example.reports.SomeInternalRenderer"
            )
        );
    }

    @Test
    void prefixDoesNotAuthorizeNewImplementation() {
        assertThrows(
            IllegalArgumentException.class,
            () -> RendererRegistry.resolve("com.example.reports.DebugRenderer")
        );
    }

    @Test
    void unknownAndNullAliasesAreRejected() {
        assertThrows(
            IllegalArgumentException.class,
            () -> RendererRegistry.resolve("unknown")
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> RendererRegistry.resolve(null)
        );
    }

    @Test
    void aliasesAreNotFuzzyMatched() {
        assertThrows(
            IllegalArgumentException.class,
            () -> RendererRegistry.resolve(" PDF ")
        );
    }
}
~~~

`assertInstanceOf` yêu cầu phiên bản JUnit phù hợp. Test trên chỉ chứng minh các giá trị cụ thể được map theo contract; nó **chưa đủ** để chứng minh mọi classloader/plugin lifecycle đều an toàn, vì registry dùng class references tĩnh.

Với một loader có reflection, hãy tiêm một **factory/classloader được instrument** rồi kiểm tra rằng:

- Alias không hợp lệ không gọi loader.
- Alias hợp lệ chỉ yêu cầu FQCN trong map tĩnh, không dùng raw `request.className`.
- Type compatibility được kiểm tra trước khi gọi constructor.
- Quyền user bị từ chối trước khi có sự kiện instantiate.
- Loader hoặc artifact ngoài chính sách không thể được chọn.

Không dùng constructor có tác dụng hại thật để chứng minh lỗi; sử dụng counter, mock hoặc test double không có side effects.

## 25. Unit test Python: registry thay cho importlib

Ví dụ dùng `unittest` để kiểm tra phần registry Python ở mục 10. Mã giả định những class/hàm đã được khai báo hoặc import từ module ứng dụng:

~~~python
import unittest


class FakeAuth:
    def __init__(self, allowed_report):
        self.allowed_report = allowed_report

    def can_export(self, report_id):
        return report_id == self.allowed_report


class ClassAllowlistTests(unittest.TestCase):
    def setUp(self):
        self.auth = FakeAuth("report-42")

    def test_csv_uses_exact_class(self):
        handler = make_handler("csv", self.auth, "report-42")
        self.assertIsInstance(handler, CsvHandler)

    def test_pdf_uses_exact_class(self):
        handler = make_handler("pdf", self.auth, "report-42")
        self.assertIsInstance(handler, PdfHandler)

    def test_arbitrary_class_name_is_rejected(self):
        with self.assertRaises(ValueError):
            make_handler(
                "handlers.InternalHandler",
                self.auth,
                "report-42",
            )

    def test_non_string_type_is_rejected(self):
        with self.assertRaises(ValueError):
            make_handler({"module": "handlers"}, self.auth, "report-42")

    def test_unknown_alias_is_rejected(self):
        with self.assertRaises(ValueError):
            make_handler("internalAdmin", self.auth, "report-42")

    def test_valid_alias_cannot_bypass_report_permission(self):
        with self.assertRaises(PermissionError):
            make_handler("pdf", self.auth, "report-99")

    def test_case_change_is_not_automatic(self):
        with self.assertRaises(ValueError):
            make_handler("PDF", self.auth, "report-42")


if __name__ == "__main__":
    unittest.main()
~~~

Đây là mẫu có điều kiện về test setup; để chạy cần bảo đảm các hàm và class từ mục 10 được import đúng. Mục đích là kiểm tra **exact mapping và authorization**, không chạy mã do input lựa chọn.

### Integration test riêng cho deserialization và plugin

Nếu ứng dụng dùng Jackson/Mongoose tương đương, YAML type tags hoặc plugin manifest, cần test trên đúng thư viện/version:

1. Payload có `kind` hợp lệ được chuyển thành DTO/handler được duyệt.
2. Payload có FQCN, type metadata ngoài danh sách, unknown fields hoặc nested object sai kiểu bị từ chối.
3. Không dùng loại polymorphic typing có thể tự instantiate arbitrary class từ dữ liệu không tin cậy.
4. Plugin ID đã được phê duyệt chỉ resolve tới package/version được kiểm soát.
5. Một plugin có cùng alias nhưng artifact không đúng provenance không được chấp nhận.
6. Quyền user/tenant trên tài nguyên không thể bị thay bằng trường `role`/`tenantId` trong JSON.
7. Khi plugin bị thu hồi hoặc disabled, request mới và background jobs không được chạy plugin đó.

Các bài test cần quan sát **object/class thực tế được tạo**, event log của loader/factory và **hành vi trên tài nguyên**. Một phản hồi `400` sau khi constructor đã chạy không đủ chứng minh không có side effects.

## 26. Checklist code review

1. Dữ liệu không tin cậy có thể tới `Class.forName`, `ClassLoader.loadClass`, `Type.GetType`, `Activator.CreateInstance`, `importlib`, `getattr`, `new $className`, `dynamic import` hay một resolver tương đương không?
2. Input là **alias nghiệp vụ** hay class/module/assembly path?
3. Có regex, prefix package, suffix class, blacklist hoặc tự nối FQCN thay vì exact allowlist không?
4. Registry có tập key/factory cố định, chỉ mở rộng qua review, không tự động expose toàn bộ implementers không?
5. Việc lookup không thành công có fail closed hay fallback qua reflection/import không?
6. Kiểu input, null, array/object, ký tự Unicode và alias normalization có được xử lý nhất quán không?
7. Có kiểm tra quyền **theo action và resource** trước khi instantiate hoặc execute không?
8. Class đã được duyệt có đúng interface/type và constructor hợp đồng không?
9. Static initializer, constructor, bean factory hoặc module import có tác dụng phụ gì?
10. Classloader, module path, artifact và dependencies có đến từ nguồn đáng tin không?
11. Plugin được isolate và chạy với quyền tối thiểu khi mức tin cậy thấp không?
12. Deserializer có thể lấy FQCN/type metadata từ JSON/YAML/XML không? Type discriminator có exact allowlist không?
13. Có expression evaluator hoặc source-code execution ở tầng khác không?
14. Có lỗ hổng second-order khi job dùng class name/plugin ID đã lưu không?
15. Quyền bị thu hồi có được kiểm tra lại tại thời điểm chạy job không?
16. Thêm class/bean/plugin mới có vô tình tự expose qua reflection scanning không?
17. Logs/errors có lộ classpath, nội bộ package, stack trace hoặc secret không?
18. Unit/integration tests có chứng minh **không nạp/khởi tạo class trái quyền** và không chỉ dựa vào HTTP status không?

## 27. Bài tập tình huống: hệ thống xuất chứng từ nhiều tenant

Một nền tảng quản lý đặt chỗ có dịch vụ xuất chứng từ. API nhận:

~~~json
{
  "documentId": "doc-2048",
  "format": "pdf",
  "mode": "full"
}
~~~

Ứng dụng có các implementation:

~~~text
PdfDocumentRenderer
CsvDocumentRenderer
PreviewDocumentRenderer
InternalAuditRenderer
LegacyAdminExporter
~~~

`InternalAuditRenderer` và `LegacyAdminExporter` có thể sử dụng chung interface `DocumentRenderer` với những implementation công khai, nhưng chúng **không dành cho người dùng cuối**.

### Yêu cầu thiết kế

1. Tạo schema chỉ nhận `documentId`, `format`, `mode`; từ chối `className`, `module`, `extraArgs`, unknown fields và các kiểu không phải scalar.
2. Quy định `format` thuộc `pdf` hoặc `csv`; `mode` thuộc `preview` hoặc `full`. Không cho phép mọi tổ hợp nếu nghiệp vụ không hỗ trợ.
3. Xây exact registry với ba renderer công khai đã được duyệt; không cho `InternalAuditRenderer` hoặc `LegacyAdminExporter` xuất hiện qua prefix hay auto-scanning.
4. Kiểm tra quyền: người gọi có quyền `document:read` để preview, quyền `document:export` để export full; xác minh `documentId` thuộc tenant được phép.
5. Nếu dùng Spring, thiết kế map alias tới bean **được inject cố định**, không gọi `getBean(req.body.className)`.
6. Nếu cần plugin, mô tả nguồn artifact, classloader, version, integrity, enablement và cách thu hồi plugin ID.
7. Thực hiện unit tests với `"pdf"`, `"com.example.InternalAuditRenderer"`, `null`, object, uppercase, constructor side effects và người dùng thiếu quyền.
8. Tạo integration test cho background job khi quyền export bị thu hồi sau lúc đặt lịch.
9. Chọn các field dữ liệu được renderer phép đọc; không trao nguyên document có secret/PII cho tất cả implementation.
10. Thiết kế error messages/observability và giới hạn CPU/RAM/output của quá trình xuất.

### Câu hỏi mở rộng

Một cấu hình cũ lưu `rendererClass = "com.example.reports.PdfDocumentRenderer"`. Khi chuyển sang hệ thống mới sử dụng `format="pdf"`, có nên tiếp tục dùng `Class.forName(rendererClass)` cho backward compatibility?

Hướng giải phù hợp là **migration dữ liệu cũ sang alias đã được duyệt**, kiểm tra nguồn của cấu hình, không biến mọi FQCN cũ thành class selector. Với bản ghi không mapping được hoặc thiếu quyền, job cần fail closed và thông báo lỗi nghiệp vụ, không tự động đoán class gần giống.

## 28. Câu hỏi tự kiểm tra

1. Vì sao một class name không chỉ là string data khi đi vào reflection/class loader?
2. Khác biệt giữa validation FQCN bằng regex và class name allowlist chính xác là gì?
3. Vì sao `startsWith("com.example.reports.")` không đủ bảo đảm class được cấp quyền?
4. Tại sao `Class.forName(String)` có thể có side effects trước khi cast interface?
5. Overload `Class.forName(name, false, loader)` giúp gì và **không bảo đảm** điều gì?
6. `asSubclass(ReportRenderer.class)` chứng minh điều gì và không chứng minh điều gì?
7. Vì sao mapping `"pdf" → PdfReportRenderer::new` thường tốt hơn nhận raw FQCN?
8. Spring `getBean(requestName)` có thể mở ra vấn đề gì dù bean đã được container tạo?
9. Trong JSON polymorphism, vì sao logical type name và explicit subtype allowlist phù hợp hơn class-name metadata tùy ý?
10. Python `importlib.import_module` có thể thực thi code vào thời điểm nào?
11. Vì sao một implementation hợp lệ của interface có thể vẫn trái quyền của user?
12. Class được allowlist nhưng JAR/package bị thay đổi có còn đáng tin không?
13. Một classloader tùy ý hoặc plugin directory do client lựa chọn có làm allowlist mất ý nghĩa không?
14. FQCN lưu trong database từ lâu có thể đưa thẳng vào reflection ở job mới không?
15. Nếu plugin đã bị disable, request/job sau đó cần xử lý thế nào?
16. Unit test nào chứng minh alias ngoài danh sách **không khởi tạo** bất kỳ class nào?
17. Một response `400` có đủ chứng minh không có side effects trước validation không?
18. Nếu handler hợp lệ gọi shell hoặc SQL không an toàn bên trong, class-name allowlist đã phòng được injection đó chưa?

## Kết luận

**Class name allowlist** giữ quyền quyết định **implementation được nạp và khởi tạo** ở phía ứng dụng, thay vì trao cho dữ liệu không tin cậy khả năng lựa chọn lớp mã. Mô hình nên ưu tiên **alias nghiệp vụ → registry/factory có kiểu rõ ràng**, không đưa tên class/module từ client qua reflection, dynamic import hoặc polymorphic deserialization. Khi class loading động là bắt buộc, exact allowlist vẫn phải kết hợp kiểm tra type, quyền theo action/resource, classloader và artifact đáng tin, side effects trong constructor, least privilege và kiểm thử thực tế. Một class hợp lệ vẫn có thể xử lý input sai hoặc truy cập dữ liệu ngoài quyền; do đó protection phải bao phủ cả **nguồn mã, thời điểm thực thi và mọi bộ diễn giải tiếp theo**. Mục tiêu cuối là giữ dữ liệu ở vai trò dữ liệu, còn **quyền chọn mã và quyền thực hiện hành động** luôn thuộc về backend đã được kiểm soát.
