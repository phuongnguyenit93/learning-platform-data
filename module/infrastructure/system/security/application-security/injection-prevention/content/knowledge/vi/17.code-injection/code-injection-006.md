# Reflection từ user input: khi dữ liệu được dùng để chọn và gọi mã thực thi

## 1. Reflection là gì và vì sao liên quan code injection?

**Reflection** là khả năng chương trình **khám phá và thao tác metadata của kiểu dữ liệu, class, method, field hoặc object khi đang chạy**. Tùy ngôn ngữ và runtime, ứng dụng có thể tìm một class theo tên, khởi tạo object, tìm method và gọi method mà không viết lời gọi trực tiếp trong source code. Reflection có những ứng dụng hợp lệ: framework dependency injection, serialization, ORM mapping, test runner, plugin registry và định tuyến các handler đã được tin cậy.

Vấn đề bảo mật xuất hiện khi một ứng dụng đưa **tên class, method, assembly, module, property hoặc argument do người dùng kiểm soát** vào API reflection mà không xác định rõ tập thao tác được phép. Người dùng vốn chỉ được yêu cầu một tính năng nghiệp vụ lại có khả năng **chọn mã nào được thực thi** trong tiến trình của server.

Ví dụ, API xuất báo cáo chỉ hỗ trợ hai thao tác `preview` và `export`. Nếu backend nhận raw `className` và `methodName` từ HTTP rồi gọi reflection tương ứng, caller có thể thử chọn những method không nằm trong contract, như phương thức xóa cache, ghi file, sửa trạng thái hoặc một thành phần quản trị có sẵn trong ứng dụng. Nếu runtime còn tải class/assembly/module từ một nguồn không tin cậy, việc **nạp mã** có thể tự tạo side effect.

**Điểm cần phân biệt:** Reflection không phải lỗ hổng tự thân; gọi một method đã tồn tại thông qua reflection cũng **không tự động là arbitrary code execution**. Rủi ro là **user-controlled dispatch**, *exposed capability*, khả năng nạp code không đáng tin và sự thiếu kiểm tra quyền. Tác động thực tế phụ thuộc vào những class/method có thể được chọn, tham số, quyền của process và cấu hình runtime.

### Mục tiêu học tập

Sau bài này, bạn sẽ có thể:

1. Nhận diện nơi user input chi phối `Class.forName`, `Method.invoke`, `Type.GetType`, `MethodInfo.Invoke`, `getattr` hoặc cơ chế tương đương.
2. Phân biệt **gọi một hành động có sẵn trái quyền** với **nạp/chạy mã tùy ý**, cũng như với shell command injection và unsafe deserialization.
3. Thiết kế **business-action allowlist** và typed dispatch thay vì nhận tên class/method trực tiếp.
4. Giới hạn reflection cần thiết bằng registry đáng tin, kiểu/interface, chữ ký method và quyền thao tác cụ thể.
5. Phân tích side effect lúc khởi tạo module/class, quyền kế thừa, quyền reflection vào thành phần không công khai và tài nguyên có đặc quyền.
6. Xây dựng negative tests, monitoring và defense in depth theo đúng trust boundary.

## 2. Trust boundary: từ chuỗi input đến quyền gọi method

Một giá trị như `"preview"` chỉ là **dữ liệu** khi đến từ request. Nó trở thành một lựa chọn thực thi khi ứng dụng dùng giá trị ấy để tìm một method hoặc class. Cần có một ranh giới kiểm soát giữa **ý định nghiệp vụ** và **năng lực kỹ thuật của runtime**.

```mermaid
flowchart TD
    U["HTTP, queue, database, file hoặc AI output"] --> P["Parse + validate kiểu và kích thước"]
    P --> A{"Có ánh xạ business action?"}
    A -->|"Không: class/method raw"| R["Reflection theo tên không tin cậy"]
    R --> X["Có thể gọi chức năng ngoài contract"]
    A -->|"Có: enum + registry cố định"| C["Kiểm tra principal, tài nguyên và action"]
    C -->|"Từ chối"| D["Không tạo side effect"]
    C -->|"Cho phép"| H["Typed handler / type đã được duyệt"]
    H --> L["Quyền tối thiểu + quota + audit"]
```

Nhiều nguồn dữ liệu có thể đi vào ranh giới này:

- HTTP body `methodName`, query `class` hoặc header `handler`.
- Event từ message queue ghi `action`, `processor` hoặc `pluginName`.
- Tên class được lưu trước đó trong database, sau này batch job đọc lại và thực thi.
- JSON deserialization có trường xác định subtype hoặc thông tin kiểu dữ liệu.
- Tên module do file cấu hình, extension hoặc manifest của bên thứ ba cung cấp.
- Đề xuất của LLM như `{"tool":"..." }` được backend tự động chuyển thành lời gọi reflection.

Ngay cả input **đã được lưu an toàn qua prepared SQL** cũng có thể trở thành nguy hiểm tại bước sử dụng về sau. Đây là một dạng *second-order injection* hoặc *second-order capability misuse*: nguồn ban đầu không tin cậy được dùng để quyết định hành vi trong một ngữ cảnh khác.

## 3. Phân loại cơ chế và hậu quả

| Cơ chế | Dữ liệu có thể điều khiển | Rủi ro cần đánh giá |
| --- | --- | --- |
| Dynamic method dispatch | Tên method trên một object đã có | Gọi method không thuộc API nghiệp vụ, bỏ qua kiểm tra quyền |
| Dynamic class construction | Tên class và constructor arguments | Tạo object có side effect hoặc khả năng đặc biệt |
| Dynamic type/module loading | Classpath, module, assembly hoặc plugin | Nạp mã không đáng tin; mã khởi tạo có thể chạy |
| Reflective field/property access | Tên field, getter, setter, property | Đọc bí mật, thay đổi thuộc tính nhạy cảm hoặc kích hoạt getter/setter |
| Reflective private access | Quyền bypass visibility được cấp bởi runtime | Phá ranh giới API nội bộ và tăng phạm vi thao tác |
| Expression/eval nối tiếp | Method được chọn gọi `eval`, shell hoặc template engine | Ranh giới injection thứ hai, có thể nghiêm trọng hơn |
| Unsafe polymorphic deserialization | Type discriminator từ input và object construction | Khởi tạo subtype không dự kiến; tùy thư viện có thể có gadget side effects |

Không nên gộp tất cả thành một nhãn “remote code execution” mà không chứng minh cơ chế. Một API gọi nhầm method xóa bản nháp là **lỗi phân quyền/hành động**; nếu caller chỉ định được class tùy ý từ một plugin không tin cậy, rủi ro có thể tăng thành **thực thi code của bên thứ ba**. Cả hai đều cần phòng vệ, nhưng cách sửa và mức độ ưu tiên có thể khác.

### Reflection không phải eval

- **Reflection:** tra cứu metadata và gọi những class/method mà runtime có thể truy cập; không mặc nhiên biên dịch một chuỗi thành source code mới.
- **`eval`/dynamic code execution:** diễn giải chuỗi dữ liệu như chương trình hoặc biểu thức trong ngôn ngữ.
- **Shell command injection:** shell parse một chuỗi lệnh hệ điều hành.
- **Template injection:** template engine parse cú pháp biểu thức trong template source.

Mặc dù khác parser, chúng chia sẻ quy tắc: **không chuyển quyền xác định cấu trúc hoặc hành động cho input chưa tin cậy**. Một hệ thống có thể mắc nhiều lỗi đồng thời nếu method được gọi qua reflection lại ghép input vào shell, HQL hoặc template.

## 4. Ví dụ Java không an toàn: Class.forName và Method.invoke

Giả sử backend nhận payload như sau:

```json
{
  "className": "com.example.reports.PreviewService",
  "methodName": "run",
  "documentId": "doc-123"
}
```

Một handler có thiết kế không an toàn:

```java
// MINH HỌA ANTI-PATTERN: không dùng cho endpoint thật.
public Object dispatchUnsafe(
    String untrustedClassName,
    String untrustedMethodName,
    String untrustedDocumentId
) throws ReflectiveOperationException {
    Class<?> type = Class.forName(untrustedClassName);
    Object target = type.getDeclaredConstructor().newInstance();
    var method = type.getMethod(untrustedMethodName, String.class);
    return method.invoke(target, untrustedDocumentId);
}
```

Lỗi chính không nằm ở dấu ngoặc hay cách reflection hoạt động, mà ở chỗ **hai chuỗi điều khiển cấu trúc thực thi** lấy trực tiếp từ request. Input có thể chọn bất kỳ class/method nào thỏa điều kiện runtime và chữ ký được yêu cầu; nếu một thành phần có sẵn trong classpath có method mang tác dụng nhạy cảm, caller có thể thử tiếp cận nó.

Những giới hạn thực tế của ví dụ:

- Method phải được tìm thấy theo điều kiện của `getMethod` (thông thường là method `public`, có chữ ký tương ứng), và constructor phải có thể được gọi. Không phải tên class/method tùy ý đều chạy được.
- `Class.forName(String)` trong Java thường **khởi tạo class**, có thể kích hoạt static initializer trước cả lời gọi `method.invoke`. Việc tải một class không tương đương với “chưa thực thi gì”.
- Constructor có thể tạo side effect hoặc nhận dependency; không nên cho user chọn type có constructor thực thi tác vụ.
- `InvocationTargetException`, lỗi access hoặc runtime error khác cần được xử lý, nhưng **bắt exception không sửa lỗi chọn capability không đúng**.
- Không thể tuyên bố một payload cụ thể sẽ dẫn tới RCE mà không phân tích classpath, quyền runtime, cơ chế class loading và những phương thức thực sự hiện diện.

**Không sửa bằng cách chỉ kiểm tra một vài tên class/method nguy hiểm.** Blacklist `delete`, `execute` hay `Runtime` có thể bỏ sót alias, lớp khác và nhiều đường thực thi hợp lệ nhưng có tác dụng mạnh. Cần thiết kế một **allowlist từ nhu cầu nghiệp vụ**.

## 5. Phương án ưu tiên: business-action enum và typed dispatch

Một API xuất báo cáo thường chỉ cần client chọn **loại thao tác hợp lệ**, chứ không cần biết class hoặc method cụ thể. Hãy xây một kiểu dữ liệu nghiệp vụ và ánh xạ tới handler do code sở hữu.

```java
enum ReportAction { PREVIEW, EXPORT }

record ReportRequest(ReportAction action, String documentId) {}

record Principal(String tenantId, boolean mayExport) {}

interface ReportService {
    String preview(String tenantId, String documentId);
    String export(String tenantId, String documentId);
}

final class ReportController {
    private final ReportService reports;

    ReportController(ReportService reports) {
        this.reports = reports;
    }

    String handle(ReportRequest request, Principal principal) {
        // Giả định DTO đã được parse/validate, principal đã xác thực.
        if (request.action() == null ||
            request.documentId() == null ||
            request.documentId().isBlank()) {
            throw new IllegalArgumentException("INVALID_INPUT");
        }

        // Service phải kiểm tra documentId thuộc tenant, action được phép,
        // trạng thái tài nguyên và các điều kiện nghiệp vụ liên quan.
        return switch (request.action()) {
            case PREVIEW -> reports.preview(
                principal.tenantId(), request.documentId()
            );
            case EXPORT -> {
                if (!principal.mayExport()) {
                    throw new SecurityException("FORBIDDEN");
                }
                yield reports.export(
                    principal.tenantId(), request.documentId()
                );
            }
        };
    }
}
```

Ở đây `ReportAction` chỉ có `PREVIEW` và `EXPORT`. Một chuỗi request như `"executeAdminTask"` **không thể tự trở thành method name**: tầng deserialization/validation phải từ chối giá trị enum không hợp lệ trước khi gọi `handle`. Service tiếp tục kiểm tra quyền **trên chính tài liệu**, không chỉ xét `mayExport`; quyền trên tenant và tài nguyên cần lấy từ ngữ cảnh xác thực và nguồn dữ liệu có thẩm quyền.

Lợi ích:

1. API công khai mô tả **ý định nghiệp vụ** chứ không expose API reflection của runtime.
2. Class/method được chọn qua source code có thể review, không phải tên do request đưa vào.
3. Quyền được kiểm tra riêng theo action, document/tenant và trạng thái.
4. Audit có thể ghi `ReportAction.EXPORT` thay vì raw class/method input.
5. Nếu cần đổi implementation hoặc dependency injection, không phải thay contract của client.

Một HTTP endpoint nên từ chối field không thuộc schema như `className`, `methodName`, `assemblyPath` hay `constructorArgs`. Tuy nhiên việc từ chối field lạ là **biện pháp giới hạn contract**, không thay thế việc chặn các API reflection khác đang nhận raw input ở tầng sâu.

## 6. Khi reflection là yêu cầu kiến trúc: registry đáng tin trước khi nạp kiểu

Một hệ thống có nhiều formatter hoặc driver nội bộ đôi khi cần khởi tạo một class qua reflection vì interface/plugin framework đã được thiết kế như vậy. Điểm khác biệt an toàn nằm ở chỗ **class được chọn từ registry có thẩm quyền**, không được tải trực tiếp theo tên do request chỉ định.

```java
import java.lang.reflect.InvocationTargetException;
import java.util.Map;

interface Formatter {
    byte[] format(String content);
}

final class CsvFormatter implements Formatter {
    public byte[] format(String content) {
        return content.getBytes(java.nio.charset.StandardCharsets.UTF_8);
    }
}

final class PlainTextFormatter implements Formatter {
    public byte[] format(String content) {
        return content.getBytes(java.nio.charset.StandardCharsets.UTF_8);
    }
}

final class FormatterRegistry {
    // Chỉ các class được build, review và cho phép trong ứng dụng.
    private static final Map<String, Class<? extends Formatter>> APPROVED =
        Map.of(
            "csv", CsvFormatter.class,
            "text", PlainTextFormatter.class
        );

    static Formatter create(String untrustedFormat)
        throws ReflectiveOperationException {
        Class<? extends Formatter> type = APPROVED.get(untrustedFormat);
        if (type == null) {
            throw new IllegalArgumentException("UNSUPPORTED_FORMAT");
        }
        return type.getDeclaredConstructor().newInstance();
    }
}
```

Đây là một ví dụ **reflection có giới hạn**: input `"csv"` hoặc `"text"` chỉ chọn **một trong hai `Class` literal** do code khai báo. Không có `Class.forName(untrustedFormat)`, không nhận raw `methodName` và không chèn class vào classpath theo yêu cầu của user. Các class formatter vẫn cần được tin cậy và review, vì constructor/static initialization có thể có side effect.

Khai báo `Formatter` là interface giúp giới hạn **ý định sử dụng của component**, nhưng **type check một mình không phải sandbox**. Một class implement `Formatter` vẫn có thể thực thi code bất kỳ trong constructor hoặc `format` trong phạm vi process. Nếu class đến từ nguồn bên ngoài chưa tin cậy, cần xác minh nguồn, chữ ký/version nếu phù hợp, quy trình phê duyệt và tách môi trường thực thi khi cần.

Trong đa số trường hợp đơn giản, registry dạng `Map<String, Supplier<Formatter>>` hoặc dependency injection với handler được đăng ký sẵn thậm chí **không cần reflection** và thường dễ kiểm thử hơn. Chỉ giữ reflection khi nó giải quyết một nhu cầu kỹ thuật rõ ràng.

## 7. Python: getattr, setattr và importlib cũng tạo ranh giới thực thi

Python hỗ trợ lựa chọn thuộc tính qua tên chuỗi bằng `getattr`, thay đổi thuộc tính bằng `setattr` và nạp module bằng `importlib`. Đây là khả năng hữu ích trong framework và plugin systems, nhưng dễ biến HTTP action thành **quyền truy cập method của một object**.

### Ví dụ không an toàn: user chọn method qua getattr

```python
class DraftService:
    def preview(self, draft_id: str) -> str:
        return "PREVIEW"

    def delete(self, draft_id: str) -> str:
        # Trong chương trình thật, phương thức này có side effect.
        return "DELETED"

def dispatch_unsafe(service: DraftService, body: dict) -> str:
    # Không được dùng raw name để quyết định method được phép gọi.
    method = getattr(service, body["action"])
    return method(body["draftId"])
```

Nếu API chỉ được phép xem trước bản nháp, nhưng input `action` là `delete`, lời gọi có thể chạy method xóa dữ liệu. Điều này là **user-controlled method dispatch** và thường là lỗi **authorization/capability exposure**; không cần tạo source code Python mới. Cũng không phải mọi tên attribute đều gọi được: `getattr` có thể trả một giá trị không callable hoặc ném `AttributeError`; sự thiếu ổn định đó không phải cơ chế phòng vệ.

Hơn nữa, lookup attribute có thể kích hoạt `property`, descriptor hoặc `__getattr__`/`__getattribute__` tùy class, nghĩa là **ngay cả bước tra cứu** cũng có thể có side effect. Không nên đưa một tên attribute chưa tin cậy vào object chứa nhiều quyền nhạy cảm rồi chỉ kiểm tra kết quả sau đó.

### Thay bằng mapping hành động rõ ràng

```python
from collections.abc import Callable

class DraftService:
    def preview(self, draft_id: str) -> str:
        return "PREVIEW"

    def delete(self, draft_id: str) -> str:
        return "DELETED"

def dispatch(
    service: DraftService,
    action: object,
    draft_id: object,
    may_delete: bool,
) -> str:
    if not isinstance(action, str) or not isinstance(draft_id, str):
        raise ValueError("INVALID_INPUT")
    if len(draft_id) == 0 or len(draft_id) > 100:
        raise ValueError("INVALID_DRAFT_ID")

    # Các callable do developer chọn; không getattr bằng action từ client.
    handlers: dict[str, Callable[[str], str]] = {
        "preview": service.preview,
        "delete": service.delete,
    }
    selected = handlers.get(action)
    if selected is None:
        raise ValueError("UNSUPPORTED_ACTION")
    if action == "delete" and not may_delete:
        raise PermissionError("FORBIDDEN")

    # Một service thật còn phải xác minh draft_id thuộc principal/tenant.
    return selected(draft_id)
```

Map trên chỉ cho hai action, và kiểm tra `may_delete` trước khi gọi; **quyền trên đúng draft** vẫn phải được kiểm tra ở service/backend đáng tin. Nếu nghiệp vụ công khai chỉ cho `preview`, đừng đăng ký `delete` ở handler map của endpoint đó. Tập action càng hẹp thì càng dễ chứng minh không có đường gọi trái mục đích.

### importlib: nạp module không chỉ là tìm metadata

```python
import importlib

def load_plugin_unsafe(name_from_request: str):
    return importlib.import_module(name_from_request)
```

`import_module` không mặc nhiên cho phép chạy **mã tùy ý do user gửi**: module phải được tìm thấy theo import configuration, hoặc ứng dụng đã cho phép đưa mã không tin cậy vào đường dẫn tìm kiếm. Tuy nhiên, Python thực thi **module top-level code** khi import lần đầu, vì vậy dùng tên module từ input để chọn import là ranh giới nguy hiểm; càng nguy hiểm nếu client kiểm soát plugin location, `sys.path` hoặc thư mục mà process dùng để import.

Tốt hơn, khởi tạo các plugin được phê duyệt từ lúc cấu hình/deploy và chỉ cho client chọn **business key** đã được map sẵn. Nếu sản phẩm cần chạy plugin của bên thứ ba, việc xác minh nguồn, isolation, giới hạn credential và sandbox phải được thiết kế riêng.

## 8. .NET/C#: Type.GetType, Activator và MethodInfo.Invoke

Trong .NET, reflection có thể dùng `Type.GetType` để tìm type, `Activator.CreateInstance` để tạo object và `MethodInfo.Invoke` để gọi method. Đây là cơ chế runtime hợp lệ, nhưng nguy hiểm khi type/method name đến từ request.

```csharp
// MINH HỌA KHÔNG AN TOÀN: không dùng raw names từ HTTP.
object? DispatchUnsafe(
    string untrustedTypeName,
    string untrustedMethodName,
    string untrustedDocumentId
) {
    Type type = Type.GetType(untrustedTypeName, throwOnError: true)!;
    object target = Activator.CreateInstance(type)!;
    var method = type.GetMethod(untrustedMethodName,
                                new[] { typeof(string) });
    if (method is null)
        throw new InvalidOperationException("METHOD_NOT_FOUND");

    return method.Invoke(target, new object?[] { untrustedDocumentId });
}
```

Không phải tên type từ bên ngoài đều resolve được, và `Invoke` chịu các quy tắc access, chữ ký, target và exception của .NET. Nhưng nếu backend expose một tập type/method có side effect, user có thể chọn **capability không được thiết kế cho endpoint**. Nếu ứng dụng dùng thêm `Assembly.LoadFrom` hoặc cơ chế plugin loading dựa trên path do user cấp, rủi ro còn bao gồm nạp mã chưa được duyệt.

Phương án ưu tiên trong ứng dụng ASP.NET là **typed service/DI** với tập action do code định nghĩa:

```csharp
public enum ReportAction { Preview, Export }

public interface IReportService
{
    Task<string> PreviewAsync(string tenantId, string documentId);
    Task<string> ExportAsync(string tenantId, string documentId);
}

public static async Task<string> DispatchAsync(
    ReportAction action,
    string documentId,
    string trustedTenantId,
    bool mayExport,
    IReportService service)
{
    if (string.IsNullOrWhiteSpace(documentId))
        throw new ArgumentException("INVALID_DOCUMENT_ID");

    // Service kiểm tra thêm quyền trên documentId/tenant.
    return action switch
    {
        ReportAction.Preview =>
            await service.PreviewAsync(trustedTenantId, documentId),
        ReportAction.Export when mayExport =>
            await service.ExportAsync(trustedTenantId, documentId),
        _ => throw new UnauthorizedAccessException("ACTION_NOT_ALLOWED")
    };
}
```

Enum ngoài miền giá trị hợp lệ có thể tồn tại khi ép kiểu số trong một số đường parse. Controller vẫn phải validate **giá trị enum có được hỗ trợ và được phép** thay vì cho mọi giá trị số lọt vào method. Ví dụ đã có nhánh fallback từ chối; service cần phân quyền trên tài nguyên và tenant.

**Ghi nhớ:** Dependency injection của framework có thể dùng reflection bên trong, nhưng đó là reflection để tạo **type đã được đăng ký bởi ứng dụng**, khác với endpoint nhận raw `typeName` hay `methodName` từ caller.

## 9. JavaScript/TypeScript: truy cập property động cũng là lựa chọn capability

JavaScript không có cùng API reflection Java, nhưng `obj[userKey]`, `Reflect.get`, `Reflect.apply`, dynamic import và những object có getter cũng có thể tạo đường **user-controlled dispatch**.

```js
// KHÔNG AN TOÀN nếu object chứa cả method nghiệp vụ và nội bộ.
const service = {
  preview: async id => "PREVIEW",
  delete: async id => "DELETED"
};

async function dispatchUnsafe(action, id) {
  return service[action](id);
}
```

Nếu `action` là `delete`, endpoint gọi một method mà user không nên được phép gọi. Nếu dùng object thông thường, còn phải lưu ý property kế thừa qua prototype, accessor/getter và các key như `constructor`, `toString` hoặc `__proto__`. Đây không đồng nghĩa mọi truy cập property động đều thực thi code hoặc gây prototype pollution, nhưng làm cho registry **dựa trực tiếp vào object tùy ý** khó kiểm toán hơn.

Sử dụng `Map` hoặc một object registry không có prototype, chứa **chính xác các handler được cấp phép**, cùng schema và authorization:

```ts
type Action = "preview" | "export";
type Context = { tenantId: string; mayExport: boolean };
type Handler = (documentId: string, context: Context) => Promise<string>;

const allowedHandlers = new Map<Action, Handler>([
  ["preview", async (id, ctx) => previewDocument(ctx.tenantId, id)],
  ["export", async (id, ctx) => {
    if (!ctx.mayExport) throw new Error("FORBIDDEN");
    return exportDocument(ctx.tenantId, id);
  }]
]);

async function dispatch(
  untrustedAction: unknown,
  validatedDocumentId: string,
  trustedContext: Context
) {
  if (untrustedAction !== "preview" &&
      untrustedAction !== "export") {
    throw new Error("UNSUPPORTED_ACTION");
  }
  const handler = allowedHandlers.get(untrustedAction);
  if (!handler) throw new Error("UNSUPPORTED_ACTION");
  return handler(validatedDocumentId, trustedContext);
}
```

`previewDocument` và `exportDocument` đại diện cho các service nghiệp vụ do ứng dụng triển khai và kiểm tra quyền trên document. `trustedContext` phải được tạo từ authentication middleware, không lấy trực tiếp từ body. **TypeScript type annotations không tự validate runtime JSON**; vì vậy nhánh kiểm tra `untrustedAction` là thiết yếu. Với request thực, phải validate cả `documentId` về kiểu/format/độ dài và mọi thuộc tính khác.

Dynamic `import(untrustedPath)` hoặc việc tải script từ một đường dẫn do user kiểm soát là một **bề mặt code loading khác**. Không mở quyền chọn module/script tùy ý chỉ vì tên của nó trông giống một business action hợp lệ.

## 10. Những cái bẫy thường bị bỏ qua trong reflection

### 10.1. Class initialization và constructor có side effect

Trên Java, một-argument `Class.forName` có thể khởi tạo class; trên Python, import có thể thực thi code top-level; trên .NET, constructor và các cơ chế khởi tạo type có thể có tác dụng phụ. **Không chờ đến lúc `invoke` thành công mới kết luận có side effect hay chưa.**

Nếu một ứng dụng cho client chọn “class để tra metadata”, phải xác minh API load type có kích hoạt code, classpath/module path có bị user kiểm soát và có thể thực hiện thao tác nguy hiểm trước bước authorization hay không.

### 10.2. Public không đồng nghĩa được phép gọi

Method `public` chỉ là quyền truy cập theo ngôn ngữ/runtime. Nó không cho biết người dùng HTTP hiện tại có quyền gọi. Một method public `rebuildIndex`, `deleteInvoice` hoặc `rotateCredentials` có thể cần thiết cho nội bộ nhưng không nên trở thành action của một endpoint public.

**Business authorization phải kiểm tra user, action, tenant, tài nguyên và trạng thái** trước khi gọi method hoặc tạo object có side effect. Đừng dùng `Modifier.isPublic`, `MethodInfo.IsPublic` hoặc tên method bắt đầu bằng `get` làm bằng chứng an toàn.

### 10.3. Private access không phải sandbox

Những API như `getDeclaredMethod`, `setAccessible`, reflection binding flags của .NET hoặc cơ chế truy cập attribute trong ngôn ngữ động có thể truy cập thành phần nội bộ tùy quyền runtime và quy tắc module. **Không yêu cầu hoặc bật bypass visibility** chỉ để một endpoint có thể gọi method theo tên từ client.

Trên Java hiện đại, module boundaries và runtime checks có thể hạn chế một số truy cập reflective; nhưng những hạn chế ấy không thay thế allowlist và authorization, vì rất nhiều method public hợp lệ vẫn có thể nguy hiểm khi bị gọi sai quyền.

### 10.4. Method overloading, inherited methods và kiểu argument

Khi một request chọn method bằng tên:

- Có thể tồn tại nhiều overload; chỉ so sánh tên không xác định đúng chữ ký.
- Method kế thừa từ superclass/interface có thể xuất hiện ngoài tập dự định.
- Getter/setter có thể tạo side effect hoặc lộ dữ liệu khi được invoke.
- Argument object hoặc subtype do caller kiểm soát có thể chứa dữ liệu hoặc cấu trúc ngoài contract.
- Reflection exceptions không được trả nguyên class name, method signature, stack trace hoặc path cho client.

Nếu reflection là bắt buộc, registry cần biết **chính xác handler/kiểu/chữ ký được phép**, tham số được parse theo schema, và quyền được đánh giá trên thao tác nghiệp vụ trước khi gọi. Chỉ lọc chuỗi method bằng prefix `get` hoặc blacklist `delete` không giải quyết các vấn đề trên.

### 10.5. Động không có nghĩa là “cứ thử rồi bắt lỗi”

Một anti-pattern khác là thử tìm method theo input; nếu method lỗi thì tự fallback sang class/handler khác hoặc cấp default permission để request “không bị hỏng”. Fallback có thể mở ra đường gọi handler khác mà user chưa được phép, nhất là khi backend có nhiều plugin hoặc các thao tác khác quyền.

Hãy chọn action dựa vào contract rõ ràng. **Không có handler được phép** phải dẫn tới từ chối có kiểm soát trước khi thực thi, thay vì tìm tiếp trong toàn bộ classpath, thử method tên gần giống hoặc nâng quyền để làm reflection hoạt động.

## 11. Plugin loading và deserialization: hai ranh giới cần đánh giá riêng

### Plugin loading: mã đến từ đâu?

Một ứng dụng có hệ thống plugin thường lưu tên plugin, assembly, module hoặc JAR trong cấu hình. Việc **đọc tên plugin từ database** không bảo đảm tên đó đáng tin cậy, vì một API hoặc người dùng khác có thể đã ghi dữ liệu từ trước. Cần xác định:

1. Ai có quyền **thêm, sửa hoặc phê duyệt** plugin?
2. Code plugin nằm trong image/classpath/package đã được kiểm soát hay được tải từ nơi bên ngoài?
3. Registry ánh xạ business key sang **version và artifact đã được duyệt** hay cho phép raw path/url?
4. Plugin chạy **cùng tiến trình và cùng credential** với backend hay trong một process/container cách ly?
5. Constructor, static initializer, import-time code, hooks và lifecycle callbacks có side effect gì?
6. Có cơ chế audit, rollback, thu hồi quyền, giới hạn CPU/memory/network và kiểm soát secret không?

Một **allowlist tên plugin** chỉ có ý nghĩa khi **mã thực tế được nạp cho tên đó** cũng nằm trong chuỗi cung ứng được kiểm soát. Nếu user có thể ghi đè file module của một tên đã allowlist, registry không ngăn được việc chạy code bị thay thế.

**Không coi Java classloader, .NET AssemblyLoadContext hoặc Python virtual environment tự nó là sandbox bảo mật.** Chúng giúp tổ chức việc nạp và cách ly dependency ở những mức nhất định, nhưng code chạy trong cùng process thường có thể sử dụng các quyền của process trừ khi được kiểm soát bằng một cơ chế cô lập thực sự. Khi phải chạy plugin chưa tin cậy, cân nhắc **process/VM/container có chính sách hệ điều hành và network phù hợp**, không dùng cùng credential quản trị hoặc secret của backend.

### Polymorphic deserialization: có thể liên quan nhưng không đồng nhất

Một số serializer hỗ trợ trường type discriminator để chọn subtype. Nếu request chứa `type` và serializer được cấu hình **khởi tạo class bất kỳ theo tên đó**, user input có thể điều khiển constructor hoặc gadget behavior. Tùy framework/phiên bản/cấu hình, hậu quả có thể từ lỗi type confusion đến side effect nguy hiểm.

Không phải tất cả các serializer hoặc mọi JSON có trường `type` đều tồn tại lỗi này. Thiết kế an toàn yêu cầu:

- Chỉ nhận **schema/DTO và subtype đã được xác định trước**.
- Không bật cơ chế default typing hoặc polymorphic construction từ raw class names cho dữ liệu không tin cậy khi không được kiểm soát đúng cách.
- Không cho user chọn arbitrary class loader, assembly path, module hoặc constructor arguments.
- Không dựa vào việc “object khởi tạo xong mới authorize”, vì constructor/deserialization callback có thể đã tạo side effect.
- Áp dụng version pinning, kiểm tra thư viện và kiểm thử các kiểu dữ liệu ngoài allowlist.

Với các serializer như Jackson, Newtonsoft.Json hoặc những framework khác, **hành vi an toàn phụ thuộc cấu hình và phiên bản**. Không đưa ra kết luận chung rằng mọi kiểu deserialization đều dẫn đến code execution, nhưng không bỏ qua việc type selection do input tác động.

## 12. Reflection từ AI/tool output và workflow nhiều bước

Một hệ thống AI agent có thể trả JSON đề xuất:

```json
{
  "action": "export",
  "documentId": "doc-123"
}
```

Nếu backend ánh xạ `action` vào business-action enum và kiểm tra quyền, payload chỉ là **một đề xuất dữ liệu**. Nhưng nếu agent trả:

```json
{
  "className": "com.example.internal.AdminJobs",
  "methodName": "runMaintenance",
  "args": ["doc-123"]
}
```

rồi backend gọi `Class.forName` và `Method.invoke` theo các trường đó, văn bản từ AI đã được nâng thành quyền chọn **method nội bộ**. Prompt injection trong email, web page hoặc tài liệu được agent đọc có thể thao túng đề xuất đó, ngay cả khi chính user không hề gửi tên method.

Một thiết kế phù hợp gồm:

- **Tool schema được định nghĩa bởi backend**, chỉ cung cấp thao tác nghiệp vụ hẹp như `preview_report`, `export_report`, không expose generic `invoke_method`, `run_code` hoặc `load_plugin`.
- **Validate tool call ở server**: kiểu, enum, format ID, tenant, quyền hành động, quota và trạng thái object.
- Không tin metadata, role hoặc tenant do model tự khai báo; lấy identity từ authentication context có thẩm quyền.
- Định nghĩa **phê duyệt riêng** cho hành động tác động mạnh khi nghiệp vụ yêu cầu. Một lời xác nhận do AI tự viết không tương đương với người có quyền đã duyệt.
- Ghi audit theo **business action và resource**, không cần công khai class/method thực thi ở tầng backend.

Hậu quả quan trọng: việc model chỉ được phép “đề xuất phương thức” **không an toàn** nếu backend không tự xác minh lời gọi trước khi thực thi. Phòng chống prompt injection và user-controlled reflection cùng gặp nhau tại ranh giới **dữ liệu/đề xuất → hành động có quyền**.

## 13. Authorization và least privilege: ngăn cả gọi trái quyền lẫn hậu quả

Khi đánh giá một nơi dùng reflection, nên trả lời bốn câu:

| Câu hỏi | Ví dụ | Lớp phòng vệ |
| --- | --- | --- |
| **Action** nào được phép? | User được `preview` nhưng không được `export` hoặc `delete` | Business action enum + policy |
| **Resource** nào được phép? | Document thuộc tenant khác | Object-level authorization với nguồn dữ liệu có thẩm quyền |
| **Implementation** nào được phép? | Handler hoặc plugin nào phục vụ action | Registry được review và cấu hình tin cậy |
| **Process** có quyền gì? | Handler chạy dưới service account có DB/cloud credentials | Least privilege, network/file isolation và quota |

Đây là các ranh giới **bổ sung**, không thay thế nhau. Một reflection registry chỉ gồm hai handler đã duyệt nhưng dùng principal từ request body vẫn có thể bị **broken object-level authorization**. Ngược lại, user có quyền xem tài liệu nhưng được tùy ý chọn method với tên `delete` vẫn có thể gọi sai chức năng.

### Quyền cần kiểm tra trước side effect

Một chuỗi kiểm tra an toàn cho tác vụ xuất tài liệu:

```text
Yêu cầu từ user
    ↓
Parse body bằng schema chặt; action thuộc enum
    ↓
Xác thực principal từ session/service identity
    ↓
Kiểm tra action + document owner/tenant + trạng thái
    ↓
Chọn handler đã được đăng ký trong registry
    ↓
Thực thi với quyền cần thiết và quota
    ↓
Kiểm soát output + audit kết quả
```

Nếu bước chọn handler có thể **tạo object/khởi tạo class chạy code**, hãy bảo đảm việc khởi tạo ấy không bị một request không được cấp quyền kích hoạt. Ví dụ có thể dùng các handler trusted đã được tạo lúc deploy hoặc chọn **metadata inert** trước khi authorize, rồi mới gọi handler sau. Trong hệ plugin, tránh tải plugin mới theo raw input khi chưa qua policy.

### Least privilege và cô lập runtime

Ngay cả handler được phép cũng không nên tự có mọi quyền trong hệ thống. Cân nhắc:

- Role database chỉ có quyền trên những bảng/cột cần thiết, cùng tenant isolation/RLS nếu phù hợp.
- Credential cloud/storage được cấp scope hẹp; không lộ token qua argument, environment hoặc log của plugin.
- Filesystem root/output riêng; không cho job báo cáo ghi vào cấu hình ứng dụng hoặc đọc secret không liên quan.
- Network egress và việc gọi service khác được giới hạn theo chức năng.
- CPU/memory/time/output quotas, giới hạn số request và concurrency cho handler tốn tài nguyên.
- Separation of duties: handler quản trị/deploy không được nằm trong cùng registry với endpoint công khai.

**Reflection không cần quyền root để nguy hiểm.** Nó chỉ cần có thể gọi một method có quyền trên dữ liệu quan trọng hoặc truy cập secret nằm trong phạm vi của process. Least privilege giảm *blast radius*, còn allowlist/authorization ngăn lời gọi trái mục tiêu tại ranh giới đầu vào.

### Kiểm soát tên và loại handler không đủ nếu có đường thực thi khác

Một phương thức được chọn từ allowlist có thể nhận tham số kiểu `script`, `sql` hoặc `command` rồi truyền tiếp cho shell, SQL, template hoặc expression interpreter. Khi ấy **reflection dispatch đã được kiểm soát** nhưng có thể còn **injection ở downstream**. Mỗi giá trị cần được xử lý đúng ngữ cảnh: SQL parameter binding, shell argv, output encoding, filter escaping và tool authorization.

## 14. Ma trận kiểm thử user-controlled reflection

Kiểm thử cần xác minh **lời gọi không được phép không xảy ra**, chứ không chỉ xác minh endpoint trả `400` hoặc `403`. Nếu constructor hoặc static initializer đã chạy trước khi response báo lỗi thì **side effect vẫn có thể đã xảy ra**.

| Input/tình huống | Rủi ro cần phát hiện | Kết quả kỳ vọng |
| --- | --- | --- |
| `action = "preview"` | Đường nghiệp vụ hợp lệ | Chỉ gọi preview đúng document được phép |
| `action = "export"`, user không có quyền | Bypass action policy | Reject **trước** khi export/khởi tạo handler có side effect |
| `action = "delete"` trên endpoint chỉ preview/export | Gọi method ngoài contract | Reject tại schema/registry, không gọi service.delete |
| `methodName = "toString"` | Truy cập inherited method | Không nhận raw methodName; không tìm method từ request |
| `methodName = "getClass"` | Truy cập metadata từ object | Không expose phương thức runtime ngoài business action |
| `className` là class nội bộ không nằm trong registry | Arbitrary class selection | Không thực hiện `Class.forName` từ raw input |
| `className` hợp lệ nhưng constructor có side effect | Thực thi trước authorization | Không khởi tạo nếu request chưa được cấp quyền |
| `typeName` là type khác interface mong đợi | Sai kiểu, gadget surface | Reject theo registry/type policy |
| `moduleName` trỏ module không được phê duyệt | Chạy import-time code | Không import/execute module từ client |
| Tên plugin hợp lệ nhưng artifact bị thay thế | Supply-chain boundary | Kiểm tra integrity/version và quyền ghi của nơi lưu plugin |
| `action` là số enum lạ | Bypass do parse enum | Reject giá trị enum không hỗ trợ |
| `action` là object/array/null thay string | Kiểu dữ liệu sai | Reject trước handler selection |
| Tên có Unicode, whitespace hoặc quá dài | Canonicalization/validation | Không bypass schema, không tự “sửa” sang method khác |
| `documentId` thuộc tenant khác | Broken object-level authorization | Không gọi handler và không trả dữ liệu |
| User có quyền preview nhưng không export | Quyền theo action | Không cho export kể cả gọi action hợp lệ |
| Action từ queue/database lưu từ trước | Second-order dispatch | Vẫn qua schema và policy tại thời điểm sử dụng |
| JSON do AI đề xuất chứa raw class/method | Prompt-injection-driven tool abuse | Backend chỉ cho tool/action trong allowlist |
| Reflection ném exception | Diagnostic leakage | Response không lộ classpath, method signature, stack trace |
| Handler mất nhiều CPU/ghi file/đọc mạng | Giới hạn quyền/tài nguyên | Timeout/quota/permissions hoạt động theo policy |

### Unit test: handler ngoài allowlist không được gọi

Một phép thử có thể dùng **spy handler** và một registry chỉ chứa action hợp lệ. Ví dụ TypeScript:

```ts
import assert from "node:assert/strict";

let previewCalls = 0;
let deleteCalls = 0;

const handlers = new Map<string, () => string>([
  ["preview", () => {
    previewCalls += 1;
    return "OK";
  }],
]);

function dispatch(action: unknown): string {
  if (typeof action !== "string") throw new Error("INVALID_INPUT");
  const handler = handlers.get(action);
  if (!handler) throw new Error("UNSUPPORTED_ACTION");
  return handler();
}

assert.equal(dispatch("preview"), "OK");
assert.throws(() => dispatch("delete"), /UNSUPPORTED_ACTION/);
assert.throws(() => dispatch("constructor"), /UNSUPPORTED_ACTION/);
assert.throws(() => dispatch({ method: "preview" }), /INVALID_INPUT/);
assert.equal(previewCalls, 1);
assert.equal(deleteCalls, 0);
```

`deleteCalls` minh họa việc không có handler xóa nào được thực thi; thực tế test nên spy/mocking các thành phần có side effect (database, filesystem, job queue, network), đồng thời kiểm tra rằng **không có class loading hoặc object initialization không được phép** đã xảy ra trước khi reject.

Unit test chứng minh cấu trúc dispatch nhưng không chứng minh toàn bộ runtime isolation hay effective permissions. Integration test cần dùng danh tính test có quyền tương đương production, một registry/plugin set thật đã được review, dữ liệu của nhiều tenant và các hệ thống phụ cần quan sát.

## 15. Quy trình code review từ input đến reflective sink

Thay vì chỉ tìm các từ khóa nguy hiểm, hãy thực hiện **data-flow review**: chuỗi nào được sinh ở đâu, đi qua các lớp nào, và đến thời điểm nào nó có thể chọn chương trình sẽ thực thi?

### Bước 1 — Xác định các nguồn không tin cậy

Tìm request fields như `action`, `handler`, `type`, `className`, `methodName`, `module`, `plugin`, `assembly`, `fieldName`; ngoài ra có message queue, webhook, file config có thể ghi từ API, database columns hoặc phản hồi từ mô hình AI. Dữ liệu đã được serialize/deserialize hoặc lưu trong bảng vẫn có thể có nguồn gốc không tin cậy.

### Bước 2 — Tìm các điểm nhận quyền điều khiển

| Ngôn ngữ | API/pattern cần review | Câu hỏi |
| --- | --- | --- |
| Java | `Class.forName`, `ClassLoader.loadClass`, `getMethod`, `getDeclaredMethod`, `Method.invoke`, `Constructor.newInstance` | Tên class/method và class loader có nguồn nào? |
| Java | `setAccessible`, `MethodHandles.Lookup` và các dynamic proxies | Có phá lớp đóng gói hoặc mở method ngoài policy không? |
| .NET | `Type.GetType`, `Assembly.Load`, `Assembly.LoadFrom`, `Activator.CreateInstance`, `MethodInfo.Invoke` | Có nhận type/assembly/method name từ request không? |
| Python | `getattr`, `setattr`, `importlib.import_module`, `__import__` | Lookup/module selection có do user chi phối không? |
| JavaScript | `object[userKey]`, `Reflect.get`, `Reflect.apply`, dynamic `import` | Đối tượng được truy cập có chứa function/getter ngoài contract không? |
| Serializer/framework | Runtime subtype resolution, reflection-based binding, plugin discovery | Type discriminator và plugin metadata có cho phép class chưa duyệt không? |

Không phải mỗi lần thấy một API trong bảng đều là bug. Ví dụ `getMethod("run", ...)` với tên **literal** và class đã chọn từ registry tin cậy có thể phù hợp; ngược lại, một helper gọi `Class.forName(config.get("handler"))` có thể nguy hiểm nếu `config` được user cập nhật qua API khác.

### Bước 3 — Kiểm tra chỗ nào đã chuyển chuỗi thành hành động

Đặt câu hỏi:

- User chỉ có quyền **chọn key nghiệp vụ** hay có thể chọn **tên kiểu/phương thức runtime**?
- Registry có đúng tập handler được duyệt không? Ai có thể sửa registry?
- Quyền được kiểm tra **trước** khi tạo instance, import module, truy cập getter và gọi method không?
- Đối số có được parse theo schema tương ứng với action, hay được truyền tùy ý vào constructor/method?
- Khi không tìm thấy method, có fallback tìm rộng trong classpath hoặc gọi default method khác không?
- Các handler có thể gọi shell/SQL/template/AI tool với input chưa kiểm soát không?

### Bước 4 — Xác minh hậu quả và phạm vi quyền

Một method có side effect gì, được thực thi dưới service account nào, có thể truy cập network/file/DB/cloud resources nào? Đánh giá **cả hành động trực tiếp lẫn hành động mà handler gọi tiếp**. Phân loại lỗi theo evidence: có thể là đọc dữ liệu trái quyền, thay đổi trạng thái, code loading hoặc thực thi code không tin cậy; tránh kết luận RCE chỉ từ sự hiện diện của reflection.

### Bước 5 — Test trên đúng đường thực thi

Kiểm thử với action được phép, action lạ, class/method nội bộ, dữ liệu cross-tenant và nguồn gián tiếp từ queue/DB. Theo dõi process, DB, job queue hoặc plugin loader để chứng minh các request thất bại **không tạo side effect**. Nếu một plugin/module có mã khởi tạo, kiểm tra rằng module **không bị nạp** khi caller không được phép kích hoạt.

## 16. Lỗi và log: reflection failure không phải lời mời tìm rộng hơn

Reflection phát sinh nhiều lỗi kỹ thuật:

| Tình huống | Phân loại nên cân nhắc | Cách xử lý |
| --- | --- | --- |
| Action không thuộc schema/allowlist | Invalid input | Reject trước reflection |
| Principal không có quyền action/resource | Authorization denied | Không gọi handler, không tạo side effect |
| Handler key hợp lệ nhưng class không tồn tại | Lỗi deployment/registry | Lỗi hệ thống, kiểm tra build/config |
| Method signature sai hoặc thiếu constructor | Lỗi integration/implementation | Không tìm class/method khác theo raw input |
| Constructor/static initializer throw | Lỗi nội bộ có thể đã tạo side effect | Không giả định transaction rollback đã xảy ra |
| Method được invoke ném exception | Lỗi nghiệp vụ hoặc hệ thống tùy nguyên nhân | Phân loại có kiểm soát; không trả stack trace |
| Module/plugin không được phép | Chính sách code loading | Không import/load, log event phù hợp |
| Handler timeout hoặc quá quota | Resource failure | Hủy/cách ly theo policy, không retry vô hạn |

**Không dùng catch-all rồi tự thử method khác hoặc nâng quyền.** Ví dụ “`ClassNotFoundException` thì tải JAR từ URL do request cung cấp” là một thiết kế mở rộng bề mặt nạp mã không tin cậy. Tương tự, lỗi `IllegalAccessException` không phải lý do tự gọi `setAccessible(true)` trên một target do user chọn.

### Thông báo public và thông tin nội bộ

API có thể trả mã ổn định như `INVALID_ACTION`, `FORBIDDEN`, `HANDLER_UNAVAILABLE` hoặc `REQUEST_FAILED`, cùng correlation ID. Không trả toàn bộ:

- Tên class/method nội bộ và chữ ký đầy đủ.
- Classpath, assembly path, plugin file path, stack trace hoặc package/module inventory.
- Giá trị constructor arguments có chứa secret hoặc tài nguyên nội bộ.
- Nội dung exception của plugin không đáng tin nếu có thể chứa dữ liệu người dùng/credential.

Log nên ghi **business action đã chuẩn hóa**, resource ID đã được kiểm soát, loại lỗi, request correlation ID, thời gian thực thi và trạng thái authorization. Nếu cần lưu raw input phục vụ điều tra, phải hạn chế phạm vi truy cập, kích thước, thời gian giữ và xử lý newline/escape để tránh log forging. Không đưa mọi tên method do user thử vào metric labels vì có thể tạo cardinality không giới hạn.

### Monitor những tín hiệu đáng chú ý

- Tăng bất thường số request với action ngoài allowlist.
- Nhiều lỗi registry, missing handler, plugin resolution hoặc reflection access.
- Method/handler mới xuất hiện không theo quy trình release.
- Tỷ lệ `FORBIDDEN` tăng theo resource/action, hoặc các endpoint công khai gây side effect admin.
- Plugin runtime cố truy cập network/file/secret ngoài chính sách.
- Job từ nguồn AI/queue yêu cầu tool action không thuộc tập được phép.

Giám sát là lớp phát hiện và phản ứng; nó **không thay thế ngăn chặn tại điểm dispatch**.

## 17. Tình huống tự đánh giá

### Tình huống A — “Chỉ tìm public method thì an toàn?”

API nhận `methodName` và gọi `service.getClass().getMethod(methodName, String.class).invoke(...)`. Developer giải thích rằng `getMethod` chỉ lấy public method nên an toàn.

**Phân tích:** Public visibility không tương đương authorization. Một method công khai với side effect vẫn có thể nằm ngoài nghiệp vụ endpoint. Cần business-action allowlist, kiểm tra quyền trước khi gọi và không cho request chọn runtime method name trực tiếp.

### Tình huống B — “Enum action rồi nhưng vẫn nhận className”

Handler nhận `action = "preview"` hợp lệ, sau đó vẫn đọc `className` từ JSON body để chọn service implementation qua `Class.forName`.

**Phân tích:** Enum mới chỉ giới hạn `action`. `className` vẫn là một **input điều khiển code loading**. Backend phải tự quyết định implementation từ registry tin cậy và bỏ field raw className khỏi contract.

### Tình huống C — “Import module để xem metadata thôi”

Python API gọi `importlib.import_module(userModuleName)` để đọc danh sách function export, rồi mới kiểm tra module có hợp lệ không.

**Phân tích:** Import có thể thực thi module top-level code ngay lần đầu, nên kiểm tra **sau import** có thể quá muộn. Registry/module identity và đường dẫn code phải được xác minh trước; lý tưởng là chỉ import module đã được deploy/duyệt.

### Tình huống D — “Class implement interface thì không thể nguy hiểm”

Hệ thống chấp nhận plugin class implement `Formatter`, nhưng cho user tải plugin mới vào cùng process chứa cloud credentials.

**Phân tích:** Interface chỉ quy định phương thức, không giới hạn code trong constructor, initializer hoặc method. Phải kiểm soát nguồn plugin và cân nhắc isolation thực sự; không chạy code bên ngoài với credential của backend nhạy cảm.

### Tình huống E — “Đã dùng prepared statement để lưu handlerName”

`handlerName` từ webhook được lưu trong DB an toàn bằng SQL parameter. Worker về sau đọc `handlerName` và gọi reflection.

**Phân tích:** SQL parameterization ngăn injection ở bước **ghi database**, không bảo vệ bước reflection về sau. Worker phải lại xác minh action trong registry và quyền của message/resource trước khi chạy. Đây là rủi ro input vượt nhiều trust boundaries.

### Tình huống F — “LLM nói đã được cấp quyền”

AI agent trả `methodName = "deleteInvoice"` cùng một đoạn văn giải thích user đã cho phép. Backend có method tương ứng và muốn gọi reflection ngay.

**Phân tích:** Văn bản từ model không chứng minh authentication hay authorization. Backend chỉ nên expose các tool nghiệp vụ hẹp, dùng danh tính và policy có thẩm quyền, đồng thời yêu cầu phê duyệt xác thực nếu action nhạy cảm. Đừng dùng tên method do AI đề xuất để tìm code thực thi.

## 18. Checklist và kết luận

### Checklist bảo vệ reflection từ user input

1. Tất cả nguồn raw `className`, `methodName`, `module`, `assembly`, `plugin` và `action` đã được nhận diện chưa?
2. Có thể thay reflection do input điều khiển bằng **typed dispatch, DI hoặc Map/registry từ code** không?
3. Input chỉ chọn **business key thuộc enum/allowlist**, không được định nghĩa tên runtime type/method, constructor, path hoặc script chứ?
4. Registry và artifact plugin có được duyệt, versioned và ngăn ghi đè từ caller không?
5. Việc nạp class/module và khởi tạo object có được xem là hành động **có thể tạo side effect** trước `invoke` không?
6. Authorization có kiểm tra action, principal, tenant, từng resource và trạng thái **trước** khi gọi handler không?
7. Chữ ký, type, arguments, method visibility và inherited methods có được giới hạn nếu reflection là bắt buộc không?
8. Có tránh `setAccessible`, tự nâng quyền, dynamic import hoặc fallback load code từ một nơi không tin cậy không?
9. Có type discriminator trong deserializer dẫn tới class construction không? Subtype có được giới hạn theo schema không?
10. Có handler nào nhận raw SQL, shell command, template source hoặc DSL rồi chuyển dữ liệu sang interpreter khác không?
11. Tài khoản process, database, filesystem, network, cloud credentials và resource quota có theo least privilege không?
12. Input từ queue/DB/AI output có được kiểm tra lại ở điểm sử dụng thay vì được “tin vì đến từ nội bộ” không?
13. Negative tests có xác minh **không gọi method/constructor/import trái phép**, không chỉ kiểm HTTP response không?
14. Error response, log, metric và audit có tránh lộ classpath, method names, stack trace, secret hoặc raw input nhạy cảm không?

**Ghi nhớ:** Reflection là công cụ kỹ thuật để khám phá và gọi thành phần runtime; nó **không tự động là code injection**, nhưng trở thành bề mặt tấn công khi dữ liệu chưa tin cậy được nâng thành quyền chọn class, method, module hoặc plugin. Hãy thiết kế API theo **hành động nghiệp vụ được cấp phép**, ánh xạ tới implementation đáng tin, kiểm tra quyền trước mọi side effect và giới hạn năng lực process. Nếu có thêm interpreter ở downstream, áp dụng phòng vệ riêng theo đúng ngữ cảnh.
