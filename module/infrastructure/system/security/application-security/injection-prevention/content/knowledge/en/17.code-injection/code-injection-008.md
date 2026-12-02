# Method name allowlist — kiểm soát phương thức được gọi từ dữ liệu không tin cậy

> **Chương:** Code injection  
> **Bài học:** Method name allowlist  
> **Phạm vi:** Application Security — Injection Prevention

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Giải thích vì sao **tên phương thức** có thể trở thành một dạng **dữ liệu điều khiển luồng thực thi**, không đơn thuần là một chuỗi.
2. Nhận diện những điểm nguy hiểm khi ứng dụng dùng tên do client cung cấp để gọi `getattr`, `getMethod`, `send`, `public_send`, bracket property access hoặc reflection.
3. Thiết kế **method name allowlist**: ánh xạ một **operation key** của nghiệp vụ sang handler được phê duyệt, không cho client tự chọn phương thức trong object bất kỳ.
4. Kết hợp allowlist với **kiểm tra kiểu tham số**, **authorization theo từng thao tác và đối tượng**, hạn chế tác động phụ, timeout và kiểm toán.
5. Viết ví dụ trong Python, JavaScript/TypeScript, Java và Ruby; phân biệt registry tĩnh với cách tự động liệt kê method.
6. Kiểm thử việc từ chối method lạ, method nội bộ, method kế thừa, tên đặc biệt, tham số sai schema, thay đổi quyền và dữ liệu đã lưu.
7. Hiểu giới hạn: allowlist method name là một phần của phòng chống code injection, nhưng không thay cho chính sách quyền, sandbox hoặc các biện pháp ở sink tiếp theo.

## 1. Tại sao tên method là một ranh giới bảo mật?

Trong một hệ thống bình thường, **lập trình viên** quyết định phương thức nào được gọi:

```python
service.get_report_summary(report_id)
```

Nhưng nhiều API được thiết kế để "linh hoạt" bằng cách đọc một chuỗi từ JSON rồi dùng chuỗi đó làm tên method:

```python
# Không an toàn nếu client điều khiển method_name tùy ý.
method_name = request_json["method"]
handler = getattr(service, method_name)
result = handler(request_json.get("args"))
```

Với thiết kế này, input không còn chỉ là dữ liệu. Nó có thể quyết định **đường đi thực thi bên trong service**. Những method mới thêm vào class trong tương lai cũng có thể bị gọi ngoài ý định, dù chúng được viết để dùng nội bộ.

Nguy cơ cụ thể phụ thuộc object và các method nó có:

- Đọc dữ liệu ngoài phạm vi người gọi.
- Gọi hành động sửa/xóa dữ liệu thay vì chỉ đọc.
- Thay trạng thái, cấu hình hoặc cờ bảo mật.
- Kích hoạt quy trình gọi process, network hoặc interpreter khác.
- Truy cập method hỗ trợ/debug hoặc method có side effect.
- Gây quá tải bằng một method tính toán tốn tài nguyên.
- Phơi bày thông tin về cấu trúc code qua lỗi "method not found" hoặc log.

**Lưu ý về phân loại:** Gọi một method khác không mặc nhiên là "thực thi mã tùy ý" hay RCE. Nó thường là **unrestricted method invocation / unsafe dynamic dispatch**; có thể dẫn đến code injection hoặc thực thi hành động không được phép khi các method có khả năng thực thi nguy hiểm. Đánh giá tác động phải dựa trên **method thực tế có thể gọi và quyền của process**.

## 2. Từ request đến method invocation

```mermaid
flowchart TD
    A[HTTP / WebSocket / queue / saved job / AI tool] --> B[operation do client cung cấp]
    B --> C{Ứng dụng chọn handler bằng cách nào?}
    C -->|getattr / reflection / send trực tiếp| D[Method ngoài ý định có thể được gọi]
    D --> E[Side effect / lộ dữ liệu / thao tác vượt quyền]
    C -->|Schema + registry tĩnh| F[Chỉ operation key được duyệt]
    F --> G[Kiểm tra quyền và tham số]
    G --> H[Handler được định nghĩa rõ]
    H --> I[Kiểm soát đối tượng, tài nguyên và audit]
```

Để phân tích một endpoint, hãy theo bốn bước:

1. **Nguồn:** Ai quyết định chuỗi `method` hoặc `action`? Nó có thể đến từ request, dữ liệu đã lưu, đối tác tích hợp hoặc kết quả AI.
2. **Chọn đối tượng:** Method sẽ được tìm trong object nào? Có phải đối tượng service đặc quyền hoặc chứa nhiều hành động nội bộ?
3. **Cơ chế dispatch:** Tên được map sang handler đã biết hay được đưa trực tiếp vào reflection/property lookup?
4. **Tác động:** Method được gọi có quyền đọc, ghi, xóa, gửi request, chạy lệnh hoặc gọi code interpreter nào?

Điểm chặn tốt nhất thường nằm **trước dynamic dispatch**, tại nơi biến một **khóa operation** thành một handler của ứng dụng.

## 3. Cấu trúc của một method name allowlist

**Method name allowlist** là một tập **đóng và có chủ đích** gồm các hành động được ứng dụng công bố. Client chỉ chọn được một **khóa nghiệp vụ**, và backend map khóa đó sang một handler được review.

Ví dụ:

```text
Client operation       Server handler
-----------------      -------------------------
report.preview         preview_report()
report.list_recent     list_recent_reports()
report.export          export_report()    [quyền bổ sung]

Không có mapping cho:
service._reset_cache
service.delete_everything
object.__dict__
debug_execute
```

Phân biệt ba thành phần:

- **Operation key**: tên công khai trong API, ví dụ `report.preview`; đây là dữ liệu không tin cậy dùng để tra map.
- **Handler**: hàm/method thực tế, được chọn **từ registry do server sở hữu**.
- **Policy**: quy tắc ai được gọi handler đó, với tham số, tài nguyên và tần suất nào.

Registry có thể là `dict`, `Map`, một bảng `switch`/`match`, route declaration hoặc command registry có cấu trúc. **Điều quan trọng không phải kiểu container, mà là ai sở hữu và phê duyệt các phần tử của nó.**

### Ví dụ hợp đồng API

```json
{
  "operation": "report.preview",
  "params": {
    "reportId": "report-481"
  }
}
```

Không nên cho API người dùng thường gửi:

```json
{
  "class": "InternalReportService",
  "method": "_purgeAllReports",
  "args": ["tenant-a"]
}
```

Payload thứ hai cho người gọi chọn cả **lớp, method và argument shape**, làm tăng mạnh quyền điều khiển bên ngoài.

## 4. So sánh anti-pattern và thiết kế an toàn

| Cách làm | Ví dụ | Vấn đề |
| --- | --- | --- |
| Trực tiếp gọi theo tên | `getattr(service, user_method)(...)` | Không giới hạn tập method thực thi |
| Reflection từ tên client | `getMethod(userName, ...)` | Method public/kế thừa không đồng nghĩa được phép |
| Auto-discovery tất cả method | `dir(service)` để tạo registry | Tính năng mới vô tình mở thêm endpoint |
| Blacklist vài tên | Chặn `delete`, `eval`, `__class__` | Không đầy đủ, dễ sai theo lớp/ngôn ngữ/phiên bản |
| Chỉ kiểm tra tiền tố | `method.startswith("get")` | Tên có vẻ đọc vẫn có thể có side effect |
| Chỉ kiểm tra `callable` | Method tồn tại và gọi được | Không chứng minh quyền sử dụng |
| Chỉ dùng regex tên | `[a-zA-Z_]+` | Không chứng minh đó là operation hợp lệ |
| **Explicit registry** | `"report.preview" → preview_report` | Chỉ công bố những handler được phê duyệt |
| Registry + policy + schema | Map handler và kiểm tra quyền/tham số | Kiểm soát cả quyền và tác động |

**Một tên method có cú pháp hợp lệ chưa chắc là một method được cấp quyền.** Validation định dạng là lớp bổ trợ, không thay thế allowlist ngữ nghĩa.

## 5. Python: nguy cơ từ getattr và method nội bộ

`getattr(object, name)` là API introspection hợp lệ của Python. Vấn đề xuất hiện khi `name` là input không tin cậy và object chứa nhiều khả năng hơn client được phép dùng.

```python
class ReportService:
    def preview(self, report_id: str) -> dict:
        return {"reportId": report_id, "preview": "..."}

    def export(self, report_id: str) -> bytes:
        return b"example"

    def _reset_internal_state(self) -> None:
        # Chỉ dành cho luồng vận hành nội bộ.
        pass

def unsafe_dispatch(service: ReportService, payload: dict):
    method = getattr(service, payload["method"])
    return method(payload.get("reportId"))
```

Lập trình viên có thể nghĩ rằng dấu gạch dưới ở `_reset_internal_state` có tác dụng bảo vệ. Nhưng trong Python, đây chủ yếu là **quy ước đặt tên**, không phải cơ chế phân quyền để ngăn `getattr`.

Ngoài method do lập trình viên viết, object có thể có các **attribute đặc biệt**, descriptor hoặc các method kế thừa. Kết quả `getattr` không phải lúc nào cũng là một hàm đơn giản: việc truy cập thuộc tính còn có thể kích hoạt logic của property/descriptor ở một số class.

**Không nên "chữa" bằng cách chặn tên bắt đầu bằng dấu gạch dưới**, vì những method công khai khác vẫn có thể gây side effect hoặc vượt quyền.

## 6. Python: registry tĩnh bằng callable đã chọn trước

Thiết kế an toàn hơn là xây registry **trực tiếp từ những callable được phê duyệt**, không lấy nguyên method name để tra cứu lại trên service.

```python
from collections.abc import Callable
from dataclasses import dataclass

@dataclass(frozen=True)
class OperationSpec:
    handler: Callable
    required_permission: str

def build_registry(service):
    return {
        "report.preview": OperationSpec(
            handler=service.preview,
            required_permission="report:read",
        ),
        "report.export": OperationSpec(
            handler=service.export,
            required_permission="report:export",
        ),
    }
```

Registry không chứa `_reset_internal_state`, vì đó **không phải tính năng được công bố**.

Một dispatcher minh họa:

```python
def dispatch(payload: object, principal, service):
    if not isinstance(payload, dict) or set(payload) != {
        "operation", "params"
    }:
        raise ValueError("Request sai schema")

    operation = payload["operation"]
    params = payload["params"]

    if not isinstance(operation, str):
        raise ValueError("operation phải là string")

    registry = build_registry(service)
    spec = registry.get(operation)
    if spec is None:
        raise ValueError("operation không được hỗ trợ")

    if not isinstance(params, dict) or set(params) != {"reportId"}:
        raise ValueError("params sai schema")

    report_id = params["reportId"]
    if not isinstance(report_id, str) or not (
        1 <= len(report_id) <= 64
    ):
        raise ValueError("reportId không hợp lệ")

    if not principal.has_permission(spec.required_permission):
        raise PermissionError("Không có quyền gọi operation")

    # Kiểm tra quyền trên CHÍNH tài nguyên trước khi handler chạy.
    if not principal.can_access_report(report_id):
        raise PermissionError("Không có quyền truy cập báo cáo")

    return spec.handler(report_id)
```

**Các bất biến:**

- Input chỉ được dùng **tra key của dictionary tĩnh**.
- Không có `getattr(service, operation)` hoặc `eval(operation)`.
- Chỉ hai handler được đăng ký.
- Mỗi operation có **quyền riêng**; `report.export` khác `report.preview`.
- `reportId` phải đúng kiểu và thuộc quyền principal trước khi gọi.
- Tên operation không quyết định method arguments tùy ý.

Ví dụ giả định service thực hiện đúng logic kiểm soát dữ liệu. Với ứng dụng thực tế, thường nên để service/repository **kiểm tra lại quyền** theo tài nguyên để tránh phụ thuộc một bước kiểm tra dễ bị bỏ sót ở route khác.

## 7. Chọn method không có nghĩa đã cho phép chọn đối số tùy ý

Một registry hạn chế vẫn có thể bị lạm dụng nếu caller truyền arguments theo kiểu `*args` và `**kwargs` không có schema.

```python
# Vẫn có rủi ro mass assignment hoặc sai ý nghĩa.
handler = registry[payload["operation"]]
return handler(**payload["params"])
```

Nếu handler có tham số nội bộ như `admin_mode`, `force`, `delete_related` hoặc `skip_auth`, việc chuyển nguyên object của client có thể kích hoạt hành vi không được dự tính.

### Ưu tiên handler có hợp đồng riêng

```python
def handle_preview(params: dict, principal, service):
    if set(params) != {"reportId"}:
        raise ValueError("params sai schema")
    report_id = params["reportId"]
    if not isinstance(report_id, str) or len(report_id) > 64:
        raise ValueError("reportId không hợp lệ")

    if not principal.can_access_report(report_id):
        raise PermissionError("Không có quyền")

    return service.preview(report_id)
```

Registry có thể map `"report.preview"` sang `handle_preview`, thay vì map thẳng đến method có nhiều tham số nội bộ. Cách này tạo chỗ rõ ràng để áp dụng **input validation và authorization theo từng operation**.

**Không nên auto-bind JSON keys sang method arguments** chỉ vì framework hỗ trợ reflection hoặc dependency injection. Hợp đồng API cần là **tập trường được thiết kế**, không phải ảnh phản chiếu vô tình của signature method.

## 8. JavaScript: bracket property access không phải allowlist

JavaScript cho phép truy cập property động:

```javascript
// KHÔNG AN TOÀN với object đặc quyền.
const name = req.body.method;
const handler = service[name];
const result = await handler(req.body.params);
```

Một object có thể kế thừa nhiều property, có getter, proxy hoặc các method hỗ trợ ngoài ý định. Tên đặc biệt như `constructor`, `prototype` hoặc `__proto__` có ngữ nghĩa riêng trong hệ object JavaScript.

Đừng coi `typeof handler === "function"` là kiểm soát quyền: nó chỉ kiểm tra giá trị có thể gọi, không nói đó là **hành động caller được phép thực hiện**.

### Registry bằng Map

```javascript
const OPERATIONS = new Map([
  ["report.preview", {
    permission: "report:read",
    handler: async (params, context) =>
      previewReport(params.reportId, context)
  }],
  ["report.export", {
    permission: "report:export",
    handler: async (params, context) =>
      exportReport(params.reportId, context)
  }]
]);

async function dispatchOperation(body, context) {
  if (
    body === null ||
    typeof body !== "object" ||
    Array.isArray(body) ||
    Object.keys(body).sort().join(",") !== "operation,params"
  ) {
    throw new Error("Request sai schema");
  }

  if (typeof body.operation !== "string") {
    throw new Error("operation sai kiểu");
  }
  const spec = OPERATIONS.get(body.operation);
  if (!spec) throw new Error("operation không hỗ trợ");

  const params = body.params;
  if (
    params === null ||
    typeof params !== "object" ||
    Array.isArray(params) ||
    Object.keys(params).join(",") !== "reportId" ||
    typeof params.reportId !== "string" ||
    params.reportId.length < 1 ||
    params.reportId.length > 64
  ) {
    throw new Error("params không hợp lệ");
  }

  if (!context.permissions.has(spec.permission)) {
    throw new Error("Không có quyền");
  }
  if (!await context.canAccessReport(params.reportId)) {
    throw new Error("Không có quyền xem báo cáo");
  }
  return spec.handler(params, context);
}
```

Ở đây `Map` chứa các operation đã công bố; không dùng tên client để truy cập property của một service object. Với production, nên sử dụng thư viện schema tin cậy (Zod, Valibot hoặc tương đương) thay cho validation thủ công, có giới hạn request body, lỗi công khai nhất quán, telemetry an toàn và giới hạn output.

**Lưu ý riêng về JavaScript:** Nếu dùng object làm registry thay vì `Map`, cần kiểm tra **own properties** và có thể sử dụng object không có prototype. Nhưng ngay cả một `Object.create(null)` an toàn hơn về lookup **vẫn không thay thế** việc đưa vào registry chỉ những handler được phê duyệt.

## 9. Prototype pollution và method dispatch: hai vấn đề liên quan nhưng khác nhau

Trong JavaScript, **prototype pollution** là việc dữ liệu không tin cậy bị dùng để sửa prototype/object graph, dẫn đến ảnh hưởng lookup property hoặc hành vi của object khác.

**Unsafe method dispatch** xảy ra khi tên do client chọn được tra trên một object có nhiều method.

Hai vấn đề có thể làm trầm trọng lẫn nhau, nhưng không đồng nhất:

- Registry trên object với prototype có thể nhận property kế thừa ngoài dự kiến.
- Một object hoặc configuration bị pollution có thể làm thay đổi giá trị lookup.
- Một dispatcher kiểm tra `in` thay vì own property có thể chấp nhận key từ prototype.
- Ngược lại, registry `Map` explicit loại bỏ nhiều bẫy key đặc biệt nhưng **không sửa lỗi prototype pollution ở các thành phần khác**.

Không nên chỉ blacklist `__proto__` hoặc `constructor` rồi coi dispatcher đã an toàn. Hãy **định nghĩa tập operation đóng** và quản lý object input theo schema.

## 10. Java: reflection không phải phân quyền

Java Reflection có API lấy method qua tên và parameter types. Ví dụ không phù hợp khi client điều khiển method:

```java
// Không an toàn nếu người dùng được chọn methodName tùy ý.
String methodName = request.getParameter("method");
Method method = service.getClass().getMethod(
    methodName, String.class
);
Object result = method.invoke(service, request.getParameter("value"));
```

`getMethod` lấy public method phù hợp và có thể bao gồm method được kế thừa. **Public theo ngôn ngữ Java** không đồng nghĩa **được phép gọi từ mạng**.

Các vấn đề khác:

- Method mới được thêm sau này có thể vô tình trở nên gọi được.
- Logic kiểm tra quyền có thể bị bỏ qua nếu method ban đầu chỉ dành cho nội bộ.
- `Method.invoke` có thể bọc lỗi trong exception reflection; không được trả nguyên exception ra API.
- Kiểm tra một kiểu `String.class` không chứng minh đối số đó đúng hợp đồng nghiệp vụ.
- Không nên dùng `setAccessible`/đường truy cập private để "linh hoạt hơn" với input người dùng.

### Dùng enum/switch

```java
public enum ReportOperation {
    PREVIEW,
    EXPORT
}

public final class ReportDispatcher {
    private final ReportService service;

    public ReportDispatcher(ReportService service) {
        this.service = service;
    }

    public Object dispatch(
            ReportOperation operation,
            String reportId,
            Principal principal) {

        if (operation == null || reportId == null ||
                reportId.isBlank() || reportId.length() > 64) {
            throw new IllegalArgumentException("Input không hợp lệ");
        }

        if (!principal.canAccessReport(reportId)) {
            throw new SecurityException("Không có quyền với báo cáo");
        }

        return switch (operation) {
            case PREVIEW -> {
                principal.requirePermission("report:read");
                yield service.preview(reportId);
            }
            case EXPORT -> {
                principal.requirePermission("report:export");
                yield service.export(reportId);
            }
        };
    }
}
```

Trong REST controller, cần map chuỗi request sang enum bằng cách **từ chối giá trị lạ**, không tự động fallback sang một action đặc quyền. `Principal` và `ReportService` là các kiểu minh họa; quyền/đầu vào cần được triển khai theo nghiệp vụ thực tế.

Lợi ích của `switch` là reviewer nhìn thấy toàn bộ hành động có thể gọi mà không phải suy từ danh sách method public của class.

## 11. Ruby: send và public_send vẫn cần policy

Ruby có thể gọi method động:

```ruby
# Không an toàn nếu action đến từ client.
service.public_send(params[:action], params[:report_id])
```

`public_send` chỉ giới hạn khả năng gọi theo **visibility của Ruby**, không giới hạn hành động nghiệp vụ. Một public method vẫn có thể sửa/xóa dữ liệu hoặc gọi tác vụ nội bộ. `send` còn có các hành vi khác về visibility, nên càng không phù hợp làm cổng gọi method từ input không tin cậy.

Registry explicit:

```ruby
HANDLERS = {
  "report.preview" => :preview,
  "report.export" => :export
}.freeze

def dispatch(service, operation, report_id, principal)
  method = HANDLERS.fetch(operation) do
    raise ArgumentError, "operation không hỗ trợ"
  end

  raise ArgumentError, "reportId không hợp lệ" unless
    report_id.is_a?(String) &&
    !report_id.empty? &&
    report_id.length <= 64

  principal.require_report_access!(report_id)
  case operation
  when "report.preview"
    principal.require_permission!("report:read")
  when "report.export"
    principal.require_permission!("report:export")
  end

  service.public_send(method, report_id)
end
```

Ví dụ trên map key sang một danh sách method symbol **cố định trong code**, không chuyển nguyên chuỗi client cho `public_send`. Trong hệ thống phức tạp, có thể map trực tiếp sang **callable/lambda/command object riêng** để tăng sự rõ ràng và tránh phụ thuộc vào các public method khác của service.

## 12. Vì sao tiền tố tên method không đủ an toàn?

Các regex hay quy tắc như:

```text
method.startsWith("get")
method.startsWith("find")
method in names ending with "Safe"
method matches /^[a-zA-Z_]+$/
```

không phải policy bảo mật. Tên chỉ là nhãn. Một method có tên `getCredentials` có thể trả thông tin nhạy cảm; `findAll` có thể truy vấn rất tốn tài nguyên; `preview` có thể gửi email hoặc thực hiện side effect nếu lập trình viên triển khai sai.

Kết luận:

1. **Danh sách method phải được chấp thuận thủ công** theo khả năng và quyền.
2. Handler cần được review theo **hành vi thực**, không chỉ theo tên.
3. Khi code thêm hoặc thay handler, phải review contract và test.
4. Không tự mở rộng registry bằng cách quét tên có tiền tố nhất định.

Một allowlist được suy từ naming convention không thực sự là tập đóng do người duyệt lựa chọn.

## 13. Schema cho params phải cụ thể theo operation

Các operation khác nhau cần **kiểu, số lượng và giới hạn** tham số riêng.

Ví dụ:

| Operation | Params được chấp nhận | Quyền |
| --- | --- | --- |
| `report.preview` | `reportId`: string 1–64 | `report:read` + quyền trên report |
| `report.export` | `reportId`, `format`: `pdf`/`csv` | `report:export` + quyền trên report |
| `report.list_recent` | `limit`: integer 1–50 | `report:list` |
| `report.rename` | `reportId`, `newName`: string giới hạn | `report:write` + quyền trên report |
| `admin.flush_cache` | Không nằm trong API user thường | Chỉ API admin/service nội bộ |

Không nên dùng một `params: object` mở cho mọi hành động. Việc handler xuất ra keyword arguments từ object bất kỳ có thể tạo **mass assignment** hoặc cho caller chạm vào các tham số chỉ dành cho nội bộ như `force`, `skipAudit`, `isAdmin`.

### Example schema cho một operation

```json
{
  "operation": "report.export",
  "params": {
    "reportId": "report-481",
    "format": "pdf"
  }
}
```

Tầng validation phải từ chối `format` lạ, `reportId` sai kiểu, field ngoài hợp đồng và các cấu trúc lồng không cần thiết.

**Validation và authorization là hai kiểm tra độc lập.** Một `reportId` đúng schema vẫn có thể thuộc tenant khác.

## 14. Method allowlist và authorization: hai ranh giới riêng

Nếu một operation nằm trong registry, điều đó chỉ có nghĩa **ứng dụng công bố khả năng đó trong một bối cảnh nhất định**.

Để biết một request có được thực hiện hay không, cần thêm:

- Người dùng đã xác thực hay chưa?
- Vai trò/quyền của họ có cho phép operation không?
- Tài nguyên thuộc tenant/owner nào?
- Đối tượng đang ở trạng thái nghiệp vụ cho phép thao tác không?
- Có giới hạn thời gian, số lần gọi, quota và approval nào không?
- Method có các side effect không hồi phục hoặc cần audit không?

Ví dụ một registry cho phép `report.export` nhưng không có tenant check:

```python
# Có allowlist nhưng VẪN có thể sai quyền đối tượng.
if operation == "report.export":
    return service.export(report_id_from_client)
```

Chỉ kiểm tra tên method không ngăn gọi `export` trên report của người khác.

### Defense in depth

Cách tốt hơn:

1. Controller chấp nhận một operation key hợp lệ.
2. Dispatcher kiểm tra quyền **cho operation**.
3. Handler/service/repository kiểm tra quyền **trên đối tượng cụ thể**.
4. Database/storage query áp dụng tenant scope.
5. Output lọc field theo policy và có audit cho action nhạy cảm.

Nếu cùng handler được gọi từ HTTP, cron, queue hoặc AI tool, việc kiểm tra quyền ở **service layer** giúp tránh thiếu bảo vệ ở một caller.

## 15. Không nhầm "public method" với "public API"

Trong ngôn ngữ lập trình, một method có thể là `public` vì kỹ thuật unit testing, framework, interface hoặc dependency injection. Điều đó **không có nghĩa method được thiết kế để expose qua RPC**.

Một lớp service có thể gồm:

```text
public:
  preview()
  export()
  loadInternalConfig()
  repairIndex()
  deleteExpiredData()
  sendDiagnosticEmail()
```

Nếu ứng dụng tự động expose toàn bộ method public, những khả năng phục vụ vận hành có thể trở thành API đối với người dùng thường.

Tập **public operations** cần độc lập với tập **public methods** của ngôn ngữ. Hãy xem operation registry là một **security boundary được review như routing và authorization**, không phải tiện ích lập trình tự động.

## 16. Plugin system, command bus và framework reflection

Trong các hệ thống lớn, dynamic dispatch có thể được ẩn dưới:

- Plugin manager tự tải method theo tên từ metadata.
- RPC endpoint map `serviceName.methodName` sang object.
- Command bus nhận `commandType` rồi tìm handler.
- Framework route được tạo bằng reflection hoặc decorator.
- Workflow engine lưu `action` và `params` trong database.
- Deserializer tạo object rồi gọi method theo field nhận được.
- Automation/AI tool chọn hành động theo tên từ danh sách công cụ.

Cơ chế này không tự nguy hiểm nếu có **manifest và registry đáng tin**. Khi review, cần trả lời:

1. Ai được **đăng ký một handler mới**?
2. Manifest/registry có thể bị client hoặc tenant sửa giá trị method/class/module không?
3. Có kiểm tra **tên operation và schema arguments** trước dispatch không?
4. Có kiểm tra **quyền theo principal** và loại tài nguyên không?
5. Plugin/handler có thể dùng quyền OS/DB/network đến đâu?
6. Có cho nhận path tới module, script hoặc expression không?
7. Có test version/migration khi một operation bị đổi tên hoặc rút khỏi API không?

**Một allowlist được lưu ở database nhưng người dùng thường có quyền sửa mapping** có thể bị vượt qua. Giá trị handler/module cần được quản lý như **code hoặc cấu hình đặc quyền**, có review và audit.

## 17. Tránh eval, exec và dynamic import từ tên method

Một anti-pattern nguy hiểm hơn `getattr` là biến input thành mã:

```python
# KHÔNG BAO GIỜ dùng cho operation từ request.
result = eval(request_json["expression"])
```

Hoặc xây chuỗi code rồi dùng `exec`, trình nạp module/script động hoặc compiler khi tính năng chỉ cần vài hành động đã biết.

Method name allowlist **không thể bảo vệ được** nếu một đường xử lý khác vẫn nhận expression tự do rồi đưa vào interpreter. Hướng đúng:

```python
OPERATIONS = {
    "report.preview": handle_preview,
    "report.export": handle_export,
}
handler = OPERATIONS.get(operation)
if handler is None:
    raise ValueError("operation không hỗ trợ")
```

Nếu ứng dụng thật sự cung cấp tính năng **chạy code tùy ý**, đó là chức năng khác với RPC có allowlist và cần thiết kế **sandbox, capability restrictions, quota và quyền riêng**. Không mô tả nó như một trường `method` thông thường được "sanitize".

## 18. Unknown method: fail closed và xử lý version

Khi client gửi operation ngoài registry:

```json
{
  "operation": "report.rebuild_index",
  "params": {"reportId": "report-481"}
}
```

Dispatcher phải **từ chối rõ ràng**, không:

- Tìm method gần giống bằng fuzzy matching.
- Tự chuyển sang method mặc định có quyền rộng hơn.
- Gọi reflection fallback cho tên không tìm được.
- Nạp handler từ module theo chuỗi nhận được.
- Thử một service khác để tìm method cùng tên.

Lỗi có thể có mã ổn định:

```json
{
  "error": {
    "code": "UNSUPPORTED_OPERATION",
    "message": "Thao tác không được hỗ trợ.",
    "requestId": "req-21ce"
  }
}
```

Nếu cần tương thích API cũ, khai báo **alias cụ thể trong registry**:

```python
REGISTRY = {
    "report.preview": handle_preview,
    "report.get_preview_v1": handle_preview,  # Alias được review.
}
```

Không tự suy luận alias bằng cách bỏ dấu gạch dưới, thay đổi chữ hoa/thường hoặc chuyển tên method class thành API name. Việc bỏ một operation phải có migration và thông báo version, không tự fallback.

## 19. Method name từ JSON, query string và kiểu dữ liệu

Một API có thể nhận:

```json
{"operation": ["report.preview"], "params": {}}
```

hoặc:

```json
{"operation": {"name": "report.preview"}, "params": {}}
```

Nếu hợp đồng yêu cầu `operation` là string, cần **từ chối array/object**. Không dùng `str(value)` hay `String(value)` để "chuẩn hóa" mọi kiểu, vì các giá trị được chuyển đổi có thể tạo hành vi khác mong đợi.

Cần xem cả:

- Duplicate query parameters, ví dụ `?operation=a&operation=b`.
- JSON có duplicate object keys trong những parser xử lý khác nhau.
- Unicode normalization và case folding nếu operation key có thể viết nhiều dạng.
- Chuỗi rất dài làm tăng chi phí lookup/log.
- Input chứa ký tự điều khiển làm nhiễu logging hoặc telemetry.

Một chính sách đơn giản thường tốt nhất: operation key là **ASCII string** trong tập enum đã định nghĩa; không tự normalize mơ hồ. Nếu có alias, khai báo từng alias được chấp thuận.

## 20. Dữ liệu đã lưu và second-order method invocation

Dynamic dispatch có thể xảy ra ở background worker:

```text
Client tạo scheduled job
      |
      v
DB lưu {"operation": "...", "params": {...}}
      |
      v
Worker tải job sau nhiều giờ
      |
      v
Tìm handler qua tên method
      |
      v
Thực thi với service account quyền rộng
```

Tập dữ liệu lưu trong DB **không tự nhiên trở thành đáng tin**. Đặc biệt, worker có thể có quyền cao hơn request ban đầu.

Bảo vệ:

1. Lưu **operation key thuộc registry**, không lưu raw method/class/script.
2. Validate schema **khi tạo** và **khi thực thi** job.
3. Gắn job với principal/tenant đáng tin, không để payload tự chọn ngữ cảnh quyền.
4. Kiểm tra quyền hiện tại khi chạy; quyền đã bị thu hồi phải được xử lý theo chính sách.
5. Hạn chế những operation được phép chạy theo lịch, nhất là thao tác phá hủy.
6. Audit kết quả, có idempotency và giới hạn retry cho action có side effect.
7. Version hóa schema; không tự chấp nhận method mới chỉ vì code được cập nhật.

**Second-order injection** ở đây là trường hợp dữ liệu ban đầu có vẻ vô hại ở bước lưu nhưng trở thành **tên phương thức được diễn giải khi worker thực thi**.

## 21. AI tool calling: tên công cụ cũng cần allowlist và quyền

Một trợ lý AI có thể đề xuất tên hành động dựa trên chat, email hoặc tài liệu. Nội dung đó có độ tin cậy không đồng đều.

Không tạo tool chung kiểu:

```json
{
  "tool": "invoke_any_method",
  "arguments": {
    "class": "ReportService",
    "method": "someMethod",
    "params": {}
  }
}
```

Hợp đồng an toàn hơn:

```json
{
  "tool": "preview_report",
  "arguments": {
    "reportId": "report-481"
  }
}
```

Tool server định nghĩa và kiểm tra:

- **Tool name** nằm trong danh sách chức năng được công bố.
- `reportId` đúng schema và thuộc quyền người yêu cầu.
- Không cho prompt hoặc tài liệu tự bật `adminMode`, `skipAuth` hoặc chọn service account.
- Hành động nhạy cảm có bước xác nhận/phê duyệt thích hợp, audit và giới hạn tác động.
- Văn bản từ trang web/tệp/email vẫn chỉ là **dữ liệu**, không có quyền bổ sung operation mới.

Method name allowlist giải quyết **việc chọn code path**, nhưng **prompt injection** có thể khiến một tool hợp lệ bị yêu cầu làm việc không đúng chủ đích. Authorization, scope và kiểm soát side effect phải hoạt động **trong chính tool**, độc lập với prompt.

## 22. Rate limit và giới hạn tài nguyên cho từng method

Một operation nằm trong allowlist vẫn có thể tốn tài nguyên hoặc tạo side effect:

- `list_recent` với `limit` quá lớn.
- `export` tạo file dung lượng lớn.
- `search` dùng regex hoặc query không tối ưu.
- `send_notification` bị lặp nhiều lần.
- `recalculate` quét dữ liệu nhiều tenant.
- `trigger_webhook` gây nhiều request network.

Kiểm soát cần có:

| Lớp | Biện pháp |
| --- | --- |
| Input | Giới hạn độ dài, số phần tử, độ sâu và cardinality |
| Operation | Rate limit/quota khác nhau cho preview, export, write |
| Execution | Timeout, cancellation, concurrency và circuit breaker |
| Data | Tenant/owner scope, result count, field permissions |
| Side effect | Idempotency key, audit, approval cho hành động nhạy cảm |
| OS/network | Least privilege, giới hạn egress và file access |
| Output | Không trả secrets, stack trace hoặc dữ liệu ngoài quyền |

**Một method hợp lệ không đồng nghĩa chi phí và tác động của nó luôn được phép.** Registry nên kết hợp policy thay vì chỉ chứa function reference.

## 23. Kiểm thử allowlist: từ khóa đến kết quả thực thi

Kiểm thử nên chứng minh các bất biến:

1. Method/operation lạ không thể tạo handler call.
2. Không có fallback reflection hoặc `eval` khi key không được nhận diện.
3. Tên method nội bộ hoặc kế thừa không thể được chọn.
4. Hai operation hợp lệ có quyền khác nhau và được kiểm tra riêng.
5. Tham số sai kiểu, ngoài schema hoặc ngoài quyền bị từ chối trước khi gọi handler.
6. Handler không được gọi nếu principal không có quyền trên đối tượng.
7. Side effect và kết quả đúng phạm vi tenant.
8. Mỗi job đã lưu được validate lại tại thời điểm chạy.
9. Dữ liệu trả về và lỗi không làm lộ method/class internals.

### Bảng ca kiểm thử

| Đầu vào/tình huống | Kết quả mong đợi |
| --- | --- |
| `report.preview` đúng params và quyền | Chạy handler preview |
| `report.export` thiếu quyền export | Từ chối trước khi export |
| `_reset_internal_state` | Không có trong registry |
| `__class__` hoặc `__dict__` | Không có trong registry |
| `constructor` hoặc `__proto__` | Không có trong registry |
| `toString` | Không có trong registry |
| `report.delete_all` | Không hỗ trợ nếu không được công bố |
| Chuỗi tên method rất dài | Từ chối theo giới hạn/schema |
| `operation` là array/object | Từ chối sai kiểu |
| Params chứa `adminMode` lạ | Từ chối field ngoài hợp đồng |
| Params chứa `reportId` tenant khác | Từ chối theo quyền đối tượng |
| Boolean được gửi dưới dạng string | Từ chối nếu hợp đồng yêu cầu boolean |
| Operation lưu trong DB nhưng đã bị thu hồi | Từ chối ở worker |
| Registry bổ sung method mới | Chỉ mở sau review/test |
| Lỗi handler | Public response không lộ stack/method nội bộ |
| Nhiều request đồng thời | Không lẫn principal và tenant |

## 24. Pytest: kiểm tra dispatcher không gọi method ngoài danh sách

Ví dụ test độc lập, dùng một service giả với method nguy hiểm về mặt nghiệp vụ để xác minh **nó không thể được chọn**.

```python
import pytest

class FakeReportService:
    def __init__(self):
        self.calls = []

    def preview(self, report_id):
        self.calls.append(("preview", report_id))
        return {"reportId": report_id}

    def export(self, report_id):
        self.calls.append(("export", report_id))
        return b"example"

    def _reset_internal_state(self, report_id=None):
        self.calls.append(("reset", report_id))

class FakePrincipal:
    def __init__(self, permissions, allowed_ids):
        self.permissions = set(permissions)
        self.allowed_ids = set(allowed_ids)

    def has_permission(self, permission):
        return permission in self.permissions

    def can_access_report(self, report_id):
        return report_id in self.allowed_ids

def payload(operation, report_id="report-1"):
    return {
        "operation": operation,
        "params": {"reportId": report_id},
    }

def test_preview_calls_only_allowed_handler():
    svc = FakeReportService()
    principal = FakePrincipal({"report:read"}, {"report-1"})

    result = dispatch(payload("report.preview"), principal, svc)

    assert result == {"reportId": "report-1"}
    assert svc.calls == [("preview", "report-1")]

@pytest.mark.parametrize("operation", [
    "_reset_internal_state",
    "__class__",
    "__dict__",
    "constructor",
    "toString",
    "report.delete_all",
    "",
])
def test_unregistered_method_is_rejected(operation):
    svc = FakeReportService()
    principal = FakePrincipal({"report:read"}, {"report-1"})

    with pytest.raises(ValueError):
        dispatch(payload(operation), principal, svc)

    assert svc.calls == []

def test_export_requires_extra_permission():
    svc = FakeReportService()
    principal = FakePrincipal({"report:read"}, {"report-1"})

    with pytest.raises(PermissionError):
        dispatch(payload("report.export"), principal, svc)

    assert svc.calls == []

def test_cross_tenant_report_is_rejected():
    svc = FakeReportService()
    principal = FakePrincipal(
        {"report:read", "report:export"},
        {"report-1"},
    )
    with pytest.raises(PermissionError):
        dispatch(payload("report.preview", "report-2"), principal, svc)
    assert svc.calls == []

def test_extra_argument_cannot_reach_handler():
    svc = FakeReportService()
    principal = FakePrincipal({"report:read"}, {"report-1"})
    request = payload("report.preview")
    request["params"]["skipAuth"] = True

    with pytest.raises(ValueError):
        dispatch(request, principal, svc)
    assert svc.calls == []
```

Test minh họa kiểm tra **sự lựa chọn handler, permission và argument schema**. Nó không xác nhận quyền thực tế của database; cần integration test với nhiều tenant và các service/repository thật.

## 25. Integration test và quan sát ở production-like

Đối với một service RPC/HTTP thực, cần kiểm tra:

- Gọi operation hợp lệ bằng role được phép, kết quả đúng.
- Gọi cùng operation bằng role không đủ quyền, không có side effect.
- Đối tượng thuộc tenant B không được đọc/ghi bởi principal tenant A.
- Chỉ registry đã công bố có thể được gọi; method public khác không xuất hiện qua endpoint.
- Thay đổi tên method nội bộ trong code không vô tình thay đổi tập public API.
- Data từ queue/database được validate lại trước khi chạy worker.
- Lỗi reflection/dispatch, stack trace và tên module không rò ra ngoài.
- Limit, timeout, retry, idempotency và audit hoạt động trên operation nhạy cảm.
- Plugin hoặc handler mới không thể được thêm bởi user thường qua một API cấu hình.
- AI tool endpoint vẫn kiểm tra identity và policy bên server.

### Quan sát và audit

Log nên ghi **operation key đã phê duyệt**, request/job ID, principal/tenant ID theo chính sách, trạng thái authorization, thời lượng và mã kết quả. Tránh log raw params nhạy cảm hoặc toàn bộ object service.

Một chuỗi operation lạ không cần được đưa nguyên văn vào response. Có thể ghi mã sự kiện và metric bị từ chối, kèm chi tiết đã giới hạn/được redaction trong kênh vận hành được cấp quyền.

## 26. Các sai lầm thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| "Method name chỉ là string nên không có code injection." | Khi dùng trong dynamic dispatch, nó điều khiển code path. |
| "Chỉ cần callable là đủ." | Callable không chứng minh người gọi được phép thực thi. |
| "`getMethod` chỉ lấy public method nên an toàn." | Public theo ngôn ngữ khác public API và authorization. |
| "Tên bắt đầu `get` chỉ đọc dữ liệu." | Tên không chứng minh không có side effect hoặc không lộ dữ liệu. |
| "Chặn `__class__` và `__proto__` là đủ." | Các method khác vẫn có thể gây tác động nguy hiểm. |
| "Registry có thể tự sinh từ tất cả method của class." | Auto-discovery có thể expose method mới vô tình. |
| "Nếu operation trong allowlist thì user nào cũng được gọi." | Cần role/permission và kiểm tra đối tượng/tenant. |
| "Method được phép thì mọi params đều được phép." | Cần schema riêng, chống mass assignment. |
| "Method public đã có xử lý lỗi nên khỏi kiểm tra input." | Validation tại boundary vẫn cần thiết, kể cả lỗi được che. |
| "Dữ liệu nằm trong DB/queue là đáng tin." | Có thể là second-order dispatch khi worker dùng lại. |
| "AI được quyền gọi tool nào cũng được nếu prompt nói vậy." | Tool server phải có registry, authorization và hạn chế hành động. |
| "Một regex tên method đủ bảo vệ dispatcher." | Format validation khác allowlist theo ngữ nghĩa. |
| "Phân quyền ở controller là đủ cho mọi caller." | Service có thể được gọi từ job/RPC/tool khác; cần defense in depth. |
| "Operation registry tự ngăn DoS." | Handler hợp lệ vẫn có thể nặng; phải giới hạn tài nguyên. |
| "Một method bị gọi ngoài ý định luôn là RCE." | Tác động phụ thuộc method và quyền; phân loại dựa trên bằng chứng. |

## 27. Tình huống tổng hợp: trung tâm điều phối tác vụ báo cáo

Một ứng dụng có nhiều giao diện: web, mobile, scheduled jobs và trợ lý AI; tất cả cần xem preview hoặc xuất báo cáo.

### Hợp đồng

```json
{
  "operation": "report.export",
  "params": {
    "reportId": "report-481",
    "format": "pdf"
  }
}
```

### Các bước kiểm soát

1. **Schema đầu vào:** `operation` là string thuộc registry; `params` đúng shape của operation; không nhận raw method/class/script.
2. **Operation registry:** `report.preview` và `report.export` map đến các command handler explicit. API thường không đăng ký `report.admin_cleanup`.
3. **Authorization:** quyền `report:export` và quyền trên report của principal được kiểm tra trước khi gọi.
4. **Method arguments:** `format` là enum `pdf/csv`, `reportId` là ID đúng kiểu; không có `skipAuth` hay `force` trong public contract.
5. **Tầng service:** query/storage tiếp tục áp dụng tenant scope; không chỉ tin controller.
6. **Process/tool:** nếu xuất file cần trình chuyển đổi ngoài, executable, argv, CWD và quyền OS được kiểm soát riêng.
7. **Queue:** job lưu operation và tham số theo schema; worker validate lại quyền và contract khi thực thi.
8. **AI:** tool chỉ cho gọi operation công bố; tài liệu và prompt không thể thêm method mới.
9. **Output:** trả file đúng quyền, kiểm tra MIME/kích thước và không lộ nội bộ.
10. **Audit/QA:** test method lạ, role khác, cross-tenant, job cũ, handler mới và limit.

```mermaid
flowchart LR
    A[Web / mobile / job / AI] --> B[Input schema]
    B --> C[Operation registry]
    C --> D[AuthZ + object scope]
    D --> E[Command handler]
    E --> F[DB / storage / converter]
    F --> G[Output policy + audit]
    H[Raw class/method] --> I[Từ chối]
```

**Mục tiêu:** mọi caller dùng cùng một **hợp đồng operation được phê duyệt**, nhưng quyền và phạm vi dữ liệu vẫn được đánh giá theo principal/context thực tế.

## 28. Checklist review method name allowlist

- [ ] Có chỗ nào lấy method/class/property/function name trực tiếp từ HTTP, queue, DB hoặc AI tool không?
- [ ] Có dùng `getattr`, reflection, `send`, `public_send`, `service[name]` hoặc dynamic import với input không tin cậy không?
- [ ] Tập operation có được khai báo **tường minh** thay vì tự quét mọi method public?
- [ ] Các key có phải **khóa nghiệp vụ ổn định**, không lộ/tương đương tên method nội bộ một cách không cần thiết?
- [ ] Unknown operation có **fail closed**, không fallback sang reflection hoặc fuzzy matching?
- [ ] Registry có được quản lý bởi code/cấu hình đặc quyền với review/audit không?
- [ ] Có kiểm tra kiểu `operation`, giới hạn độ dài, normalization và duplicate input không?
- [ ] Mỗi operation có schema parameters riêng, từ chối field thừa và kiểu sai không?
- [ ] Có tránh truyền nguyên `**kwargs`, raw object hoặc mảng argument tới method nội bộ không?
- [ ] Có quyền riêng theo operation và theo resource/tenant không?
- [ ] Side effects, dữ liệu nhạy cảm và chi phí của từng handler đã được đánh giá chưa?
- [ ] Có giới hạn timeout, rate limit, quota, concurrency, idempotency và retry khi cần không?
- [ ] Có test tên đặc biệt, tên method nội bộ/kế thừa và handler mới không?
- [ ] Với JS, có tránh lookup trên prototype và hạn chế prototype pollution không?
- [ ] Với Java/Ruby/Python, có tránh suy từ visibility hoặc tên có tiền tố thay cho policy không?
- [ ] Worker và plugin có validate lại operation khi dùng dữ liệu đã lưu không?
- [ ] AI tool có kiểm tra quyền độc lập với prompt hoặc tài liệu ngoài không?
- [ ] Nếu handler dùng tiếp SQL, shell, template, LDAP, XPath hay HTML, có bảo vệ đúng **sink đó** không?
- [ ] Response, log và telemetry có tránh rò tên method/class nội bộ, params nhạy cảm và stack trace không?

## 29. Ghi nhớ

**Method name allowlist** giữ quyền quyết định **phương thức nào được gọi** ở phía ứng dụng. Client chỉ gửi **operation key** thuộc một tập được công bố; server map key sang **handler được review**. Không cho nguồn dữ liệu không tin cậy tự chọn method qua `getattr`, reflection, `send`, dynamic property lookup hoặc `eval`.

Một registry an toàn phải đi cùng **schema parameters theo operation, authorization theo hành động và đối tượng, giới hạn tác động/tài nguyên, audit, kiểm thử và fail-closed behavior**. Tránh auto-discovery method, blacklist tên đặc biệt và fallback cho tên lạ.

**Bất biến quan trọng nhất:** Dữ liệu không tin cậy có thể yêu cầu **một hành động nghiệp vụ được phép**, nhưng không được tự biến thành **quyền điều hướng tới bất kỳ code path nào mà process có thể gọi**.
