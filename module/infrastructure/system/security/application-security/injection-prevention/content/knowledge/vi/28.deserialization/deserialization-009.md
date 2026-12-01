# Reject unknown type: từ chối kiểu dữ liệu không được định nghĩa khi deserialization

## 1. Vì sao phải từ chối kiểu không xác định?

Khi một hệ thống nhận JSON, YAML, XML, message queue event hoặc object đã được serialize, bước **deserialization** chuyển dữ liệu bên ngoài thành những giá trị mà ứng dụng xử lý. Vấn đề không chỉ là “các bytes có parse được hay không” mà còn là **ứng dụng được phép tạo và thực thi logic cho những kiểu dữ liệu nào**.

Một API có thể nhận các công việc với trường phân loại:

~~~json
{
  "kind": "resize_image",
  "payload": {
    "asset_id": "asset_123",
    "width": 640
  }
}
~~~

`kind` thường được gọi là **type discriminator**, **type tag**, **variant tag** hoặc **message type**. Nó cho biết payload phải tuân theo schema nào và đôi khi tác vụ nào sẽ được chạy.

**Reject unknown type** nghĩa là khi discriminator **không thuộc tập kiểu đã được ứng dụng cho phép**, hệ thống **từ chối thông điệp và không cố tạo một kiểu đối tượng thay thế**. Đây là nguyên tắc *fail closed*.

Giả sử ứng dụng chỉ hỗ trợ:

~~~text
resize_image
render_report
~~~

Nếu một message khai báo:

~~~json
{
  "kind": "execute_arbitrary_action",
  "payload": {}
}
~~~

thì hành vi đúng là **báo kiểu không được hỗ trợ**, không tìm một class cùng tên, không tự tải plugin, không chạy một handler mặc định có quyền rộng và không tiếp tục bằng cách đoán “ý định tương tự”.

Đặc biệt nguy hiểm là thiết kế cho phép dữ liệu lựa chọn **tên class, module, phương thức hoặc constructor** để khởi tạo. Đó là điểm giao giữa **injection** và **unsafe deserialization**: dữ liệu không đáng tin bị nâng lên thành quyết định **chương trình nào được tạo/chạy**.

Bài **“Reject unknown type”** thuộc chương **“Deserialization”**, module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module nghiên cứu injection khi dữ liệu bên ngoài được diễn giải thành lệnh, truy vấn hay cú pháp điều khiển, bao quát SQL/NoSQL, OS command, LDAP, XPath, template, XSS, prompt injection và biện pháp tách dữ liệu khỏi syntax. Trong deserialization, nguyên tắc trọng tâm là: **dữ liệu có thể chọn trong những kiểu/biến thể được công bố, nhưng không được tự định nghĩa thêm kiểu thực thi**.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **unknown type**, **unknown field**, **invalid value** và **unsupported schema version**.
2. Giải thích vì sao type discriminator từ request hoặc queue là dữ liệu không tin cậy.
3. Thiết kế **allowlist kiểu tĩnh** cùng schema cụ thể cho từng biến thể.
4. Tránh generic object deserialization, dynamic class loading, catch-all object fallback và unsafe polymorphic configurations.
5. Biết cách kiểm tra discriminated unions trong Python, TypeScript/Node.js, Go, Java/Jackson, Kotlin và Rust.
6. Hiểu vai trò của duplicate fields, normalization, nested objects, event versioning và tương thích ngược.
7. Thiết kế xử lý lỗi, DLQ, audit và authorization khi type không được hỗ trợ.
8. Viết regression tests cho hành vi từ chối kiểu không xác định và bảo đảm không có side effects.

## 2. Type discriminator là gì?

Một hệ thống có nhiều dạng object thường cần một chỉ dấu để chọn schema:

~~~json
{
  "kind": "render_report",
  "payload": {
    "report_id": "rpt_456",
    "format": "pdf"
  }
}
~~~

Ứng dụng có thể dùng discriminator để chọn một trong hai biến thể:

~~~text
Job
├── ResizeImage { asset_id, width }
└── RenderReport { report_id, format }
~~~

`Job` là một **sum type / tagged union**: thông điệp phải thuộc đúng một biến thể trong tập đã biết. Trường `kind` chỉ có ý nghĩa trong hợp đồng API cụ thể, không phải một class name toàn cục.

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Envelope** | Đối tượng bao bọc metadata như `kind`, `version`, `payload` |
| **Discriminator** | Field phân loại biến thể, ví dụ `kind` |
| **Known type** | Biến thể có schema và handler đã được ứng dụng chấp thuận |
| **Unknown type** | Discriminator không có trong tập cho phép |
| **Unknown field** | Một property không thuộc schema của **biến thể đã biết** |
| **Invalid value** | Field có mặt nhưng sai kiểu/range/format |
| **Unknown version** | Phiên bản schema hoặc event không được consumer hỗ trợ |
| **Opaque data** | Bytes/text được giữ như dữ liệu, không tự decode thành object thực thi |

### 2.1. Vì sao từ “type” dễ gây hiểu nhầm?

`type` có thể nghĩa là:

- **Wire-level variant:** `"resize_image"`.
- **Ngôn ngữ lập trình:** `ResizeImageJob` class/struct.
- **Resource type:** `"image/png"`.
- **Business operation:** `"approve_refund"`.
- **Content encoding:** `"application/json"`.

Không được mặc định cho các khái niệm này tương đương. Một wire tag có thể map đến một DTO hoặc handler nội bộ, nhưng **client không nên biết hoặc quyết định tên class thực**.

### 2.2. Unknown type khác unknown field

Thông điệp:

~~~json
{
  "kind": "resize_image",
  "payload": {
    "asset_id": "asset_123",
    "width": 640,
    "surprise": true
  }
}
~~~

có **known type** nhưng **unknown field** `surprise`. Một hệ thống nghiêm ngặt có thể từ chối cả unknown fields; hệ thống versioning khác có thể cho phép bỏ qua vài trường mới. Đây là **quyết định riêng**.

Ngược lại, `kind="unknown_operation"` là **unknown type**. Không nên dùng chính sách “ignore unknown fields” để biện minh việc bỏ qua/đoán một kiểu hoàn toàn không tồn tại.

## 3. Cơ chế nguy hiểm: dữ liệu chọn kiểu thực thi

Một thiết kế không an toàn có thể trông như:

~~~python
# ANTI-PATTERN minh họa, không dùng trong ứng dụng thật.
import importlib

def load_job_unsafe(message: dict):
    module_name = message["module"]  # do client chọn
    class_name = message["class"]     # do client chọn
    module = importlib.import_module(module_name)
    klass = getattr(module, class_name)
    return klass(**message.get("payload", {}))
~~~

Tại đây, thay vì chọn một trong những **DTO được biết trước**, client có thể điều khiển việc **import module** và chọn **class/constructor** được gọi. Đây là một bề mặt rất khác việc cho chọn `resize_image` hay `render_report`.

Các dấu hiệu tương tự trong nhiều hệ sinh thái:

- Java: dữ liệu quyết định `Class.forName(...)` hoặc cơ chế polymorphic type id rộng.
- .NET: dữ liệu chọn assembly-qualified type name trong serializer không an toàn.
- Python: `eval`, `globals()[name]`, `getattr` hoặc pickle object constructors trên dữ liệu ngoài.
- JavaScript: `globalThis[type]`, dynamic import path hoặc map handler không kiểm soát.
- YAML: object tags có thể yêu cầu tạo kiểu hoặc gọi constructor tùy loader.
- XML hoặc nhị phân: serializer tự động phục dựng đồ thị object với các types không được hạn chế.

**Cấm unknown type là một ranh giới quan trọng**, nhưng nó không tự sửa mọi lỗ hổng nếu **một known type vẫn có constructor nguy hiểm**, hoặc định dạng serialize cho phép code/object graph được thực thi **trước khi kiểm tra discriminator**.

## 4. Mô hình trust boundary đúng

~~~mermaid
flowchart TD
    A["HTTP / Queue / DB / Webhook / AI output"] --> B["Bytes chưa tin cậy"]
    B --> C["Kích thước + encoding + parser an toàn"]
    C --> D["Validate envelope schema"]
    D --> E{"kind và version<br/>có trong allowlist?"}
    E -->|Không| F["Reject / DLQ / error code"]
    E -->|Có| G["Parse payload theo đúng schema biến thể"]
    G --> H{"Fields, values<br/>và constraints hợp lệ?"}
    H -->|Không| F
    H -->|Có| I["Authenticate + authorize actor, scope"]
    I --> J["Chọn handler code-defined"]
    J --> K["Thực thi với resource/time limits"]
    K --> L["Output encoding + audit"]
    M["Dynamic class loading / generic fallback"] -. "Không dùng" .-> J
~~~

Một số bước authorization có thể cần diễn ra **trước khi parse payload chi tiết**, tùy ứng dụng. Điều bất biến là: **không thực hiện side effects từ input chưa qua type/schema/authorization checks**.

### 4.1. “Parse thành JSON” chưa phải “đã validate”

`JSON.parse(...)` trong JavaScript hay `json.loads(...)` trong Python chỉ xác nhận một số điều kiện cú pháp của JSON và tạo object/array/primitive. Chúng không biết `kind` nào được phép, `width` là số hợp lệ hay `asset_id` thuộc tenant nào.

Ba lớp cần tách:

1. **Syntax parsing:** bytes/text → cấu trúc JSON.
2. **Schema/variant validation:** cấu trúc → **một DTO cụ thể**.
3. **Business authorization/execution:** DTO đã validate → thao tác được phép.

### 4.2. Chặn sớm trước side effects

Nếu message có `kind` không hỗ trợ, không nên:

- Tạo file, directory hoặc network request.
- Ghi database mutation.
- Chạy subprocess.
- Khởi động plugin/dynamic import.
- Đưa message vào handler mặc định có quyền rộng.
- Tiếp tục retry vô hạn với cùng dữ liệu.

Đặc biệt trong queue consumers, **unknown type không phải một lỗi tạm thời do mạng**. Cần phân biệt lỗi hợp đồng với lỗi transient để xử lý DLQ/alert đúng.

## 5. Chính sách fail closed: tập kiểu do code quản lý

Một policy tối thiểu:

~~~text
Allowed kinds:
  resize_image
  render_report

All other kinds:
  reject
~~~

Không triển khai bằng denylist:

~~~javascript
// ANTI-PATTERN: chỉ cấm vài tên được cho là nguy hiểm.
if (job.kind !== "delete_all" && job.kind !== "run_shell") {
  processByType(job.kind, job.payload);
}
~~~

Một operation mới, sai chính tả hoặc một alias không được kiểm soát vẫn có thể đi qua.

Hướng đúng:

~~~javascript
const SUPPORTED_KINDS = new Set([
  "resize_image",
  "render_report",
]);

if (!SUPPORTED_KINDS.has(job.kind)) {
  throw new Error("UNSUPPORTED_JOB_TYPE");
}
~~~

**Type được biết trước không tự đồng nghĩa actor được phép sử dụng type ấy**. Có thể mọi actor được gửi `resize_image` nhưng chỉ một role được gửi `render_report`. Allowlist xác định **những gì hệ thống hiểu**; authorization xác định **ai được làm gì với đối tượng nào**.

## 6. Exact match: không đoán type, không tự normalize tùy tiện

Hãy định nghĩa discriminator là một enum **chuỗi ASCII chính xác**, ví dụ:

~~~text
resize_image
render_report
~~~

Các chuỗi sau không tự được xem là tương đương:

~~~text
Resize_Image
resize-image
resize_image<SPACE>
 resize_image
resize_image.v2
renderreport
~~~

Trong ví dụ, `<SPACE>` ký hiệu một dấu cách **ở cuối giá trị**; không phải chuỗi ký tự `<` và `>` thực sự được gửi trong discriminator.

### 6.1. Vì sao không dùng fuzzy matching?

Nếu server tự lower-case, trim, bỏ dấu, thay dấu gạch nối hoặc loại ký tự lạ ở nhiều bước, một input có thể được hiểu theo nhiều cách giữa gateway và backend. Khi type tag liên quan đến **hành động có quyền**, việc đoán type không rõ ràng là rủi ro.

Chính sách đơn giản:

- Type phải là `string` đúng kiểu.
- Có giới hạn độ dài.
- Chỉ thuộc enum được định nghĩa.
- Không có leading/trailing whitespace.
- Không nhận alias ngoài hợp đồng.
- Không tự thêm tên type từ request hoặc database runtime.

Nếu cần alias để hỗ trợ phiên bản cũ, đăng ký **alias explicit**, có ngày hết hạn và test riêng, không normalize tùy ý.

### 6.2. Unicode confusables và case

Các chuỗi có chữ trông giống Latin nhưng khác Unicode code point không tự đồng nhất với wire tag ASCII. Không dùng so sánh “nhìn giống” cho type. Nếu business thật sự cần Unicode tags, hãy công bố quy tắc normalization cụ thể và áp nhất quán ở **tất cả** producers/consumers.

## 7. Thiết kế envelope typed rõ ràng

Một message có thể có ba thành phần:

~~~json
{
  "schema_version": 1,
  "kind": "resize_image",
  "payload": {
    "asset_id": "asset_123",
    "width": 640
  }
}
~~~

Một hợp đồng có thể yêu cầu:

| Field | Yêu cầu |
| --- | --- |
| `schema_version` | Integer cụ thể, ví dụ chỉ `1` |
| `kind` | Exact enum literal |
| `payload` | Object theo schema của kind tương ứng |
| Extra envelope properties | Từ chối theo policy nghiêm ngặt |
| Duplicate JSON keys | Từ chối nếu cần bảo đảm một cách hiểu duy nhất |
| Total bytes | Có hard limit trước parse |
| Nesting depth / element count | Giới hạn theo parser/runtime và contract |
| Operation authorization | Kiểm tra actor/tenant/role trước thực thi |

Có thể triển khai bằng **discriminated union** hoặc hai bước **envelope parse → switch kind → specific DTO validation**. Không cần dùng reflection để tìm class theo string.

### 7.1. Tại sao tách payload?

Envelope giữ các field định tuyến ổn định, còn payload có schema riêng cho từng loại. Type discriminator không nằm lẫn trong arbitrary user object và không bị một `payload.kind` khác **ghi đè** trong quá trình merge.

### 7.2. Discriminator không phải quyền

Một message do user gửi `kind="render_report"` chỉ nói rằng caller **muốn** thực hiện công việc. Nó không chứng minh caller có quyền xem `report_id` hoặc quyền sử dụng tài nguyên của tenant khác.

## 8. Python: registry tĩnh thay importlib/globals

Một ví dụ đơn giản dùng chuẩn JSON và functions được định nghĩa trong source code:

~~~python
import json
from types import MappingProxyType

ALLOWED_FORMATS = frozenset({"pdf", "csv"})

def validate_resize(payload: object) -> dict:
    if type(payload) is not dict:
        raise ValueError("Invalid resize payload")
    if set(payload) != {"asset_id", "width"}:
        raise ValueError("Invalid resize fields")

    asset_id = payload["asset_id"]
    width = payload["width"]

    if type(asset_id) is not str or not (
        1 <= len(asset_id) <= 64
    ):
        raise ValueError("Invalid asset ID")
    if type(width) is not int or not 1 <= width <= 4096:
        raise ValueError("Invalid width")

    return {"asset_id": asset_id, "width": width}

def validate_report(payload: object) -> dict:
    if type(payload) is not dict:
        raise ValueError("Invalid report payload")
    if set(payload) != {"report_id", "format"}:
        raise ValueError("Invalid report fields")

    report_id = payload["report_id"]
    fmt = payload["format"]

    if type(report_id) is not str or not (
        1 <= len(report_id) <= 64
    ):
        raise ValueError("Invalid report ID")
    if type(fmt) is not str or fmt not in ALLOWED_FORMATS:
        raise ValueError("Invalid report format")

    return {"report_id": report_id, "format": fmt}

VALIDATORS = MappingProxyType({
    "resize_image": validate_resize,
    "render_report": validate_report,
})

def parse_known_job(raw_json: str) -> tuple[str, dict]:
    if type(raw_json) is not str or len(raw_json) > 4096:
        raise ValueError("Invalid message size")

    message = json.loads(raw_json)
    if type(message) is not dict or set(message) != {
        "schema_version", "kind", "payload"
    }:
        raise ValueError("Invalid message envelope")

    if type(message["schema_version"]) is not int or (
        message["schema_version"] != 1
    ):
        raise ValueError("Unsupported schema version")

    kind = message["kind"]
    if type(kind) is not str or kind not in VALIDATORS:
        raise ValueError("Unsupported job type")

    payload = VALIDATORS[kind](message["payload"])
    return kind, payload
~~~

**Những điểm được bảo vệ:**

- `VALIDATORS` là registry **cố định**, không trỏ đến class theo tên client.
- Unknown `kind` bị reject trước khi tạo domain object hoặc gọi handler.
- Mỗi payload có **exact field set** và ràng buộc kiểu.
- `type(width) is int` không nhận Boolean như số nguyên (vì `bool` là subclass của `int` trong Python).
- `schema_version` cũng dùng exact integer check.
- Hàm chỉ **parse/validate**, chưa thực hiện file/network/database side effects.

**Giới hạn:** đây là validator minh họa cho message nhỏ; việc giới hạn `len(raw_json)` theo số ký tự không thay **byte limit ở HTTP/queue boundary**. Nó chưa chống mọi parser resource exhaustion, chưa phát hiện duplicate JSON keys và chưa xác minh quyền đối với asset/report. Những lớp này cần bổ sung ở pipeline thực.

### 8.1. Handler registry nên tách khỏi validator registry

~~~python
def handle_resize(actor, payload, repository):
    # Kiểm tra quyền actor trước khi thao tác ảnh.
    asset = repository.require_asset_access(
        actor, payload["asset_id"]
    )
    return {"status": "accepted", "asset_id": asset.id}

def handle_report(actor, payload, repository):
    report = repository.require_report_access(
        actor, payload["report_id"]
    )
    return {"status": "accepted", "report_id": report.id}

HANDLERS = MappingProxyType({
    "resize_image": handle_resize,
    "render_report": handle_report,
})
~~~

Sau khi `parse_known_job` trả known `kind`, hệ thống mới xác thực actor và dispatch qua `HANDLERS[kind]`. Registry phải nằm trong code/deployment tin cậy. Các hàm `repository.require_*` là **interface nghiệp vụ giả định**, không phải API chuẩn của Python.

Không chấp nhận:

~~~python
# ANTI-PATTERN: kiểu hoặc class name do client chọn.
klass = globals()[message["kind"]]
object_instance = klass(**message["payload"])
~~~

## 9. Python: Pydantic v2 discriminated union

Với ứng dụng dùng Pydantic v2, có thể mô tả **hai biến thể cụ thể** bằng `Literal` và `Field(discriminator=...)`.

~~~python
from typing import Annotated, Literal, Union

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    TypeAdapter,
    ValidationError,
)

class ResizeImage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["resize_image"]
    asset_id: str = Field(
        min_length=1,
        max_length=64,
        pattern=r"^[A-Za-z0-9_-]+$",
    )
    width: int = Field(ge=1, le=4096, strict=True)

class RenderReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["render_report"]
    report_id: str = Field(
        min_length=1,
        max_length=64,
        pattern=r"^[A-Za-z0-9_-]+$",
    )
    format: Literal["pdf", "csv"]

Job = Annotated[
    Union[ResizeImage, RenderReport],
    Field(discriminator="kind"),
]

job_adapter = TypeAdapter(Job)

def decode_job(raw_json: bytes):
    if type(raw_json) is not bytes or len(raw_json) > 4096:
        raise ValueError("Invalid input length")

    try:
        return job_adapter.validate_json(raw_json)
    except ValidationError as exc:
        raise ValueError("Invalid or unsupported job") from exc
~~~

Ví dụ này dùng **định dạng phẳng**: `kind` nằm cùng các fields của payload. Khi API dùng envelope `{"kind": "...", "payload": {...}}`, cần khai báo schema envelope tương ứng, không copy class trên rồi giả định cấu trúc giống nhau.

### 9.1. Unknown type bị reject ở đâu?

Một `kind` khác `"resize_image"` hoặc `"render_report"` không thuộc union variant đã đăng ký; Pydantic trả lỗi validation thay vì tìm một class khác ngoài danh sách.

`extra="forbid"` là biện pháp riêng để **từ chối unknown fields** trong biến thể đã biết. Nó không thay discriminator allowlist. Nếu một variant có nested objects, hãy định nghĩa strict schema **cho từng nested object** thay vì cho arbitrary dict ở mọi nơi.

### 9.2. Validation không thay authorization

Một `ResizeImage` hợp lệ với `asset_id="asset_123"` vẫn có thể nhắm đến asset của tenant khác. Sau khi parse, vẫn phải kiểm tra actor và asset ownership tại service/storage layer.

### 9.3. Phiên bản thư viện là một phần contract

Đoạn code sử dụng **Pydantic v2**, không mặc định áp dụng cho v1. Khi nâng thư viện, cần regression tests cho union discriminator, strict integer, extra fields, alias và JSON parse semantics.

## 10. JavaScript/TypeScript: Zod discriminatedUnion

Trong Node.js có thể dùng schema library như Zod để kiểm tra runtime. TypeScript types **chỉ kiểm tra tĩnh lúc build**, không tự validate JSON từ HTTP.

Ví dụ Zod với hai biến thể:

~~~typescript
import { z } from "zod";

const ResizeImage = z.object({
  kind: z.literal("resize_image"),
  asset_id: z.string().regex(/^[A-Za-z0-9_-]{1,64}$/),
  width: z.number().int().min(1).max(4096),
}).strict();

const RenderReport = z.object({
  kind: z.literal("render_report"),
  report_id: z.string().regex(/^[A-Za-z0-9_-]{1,64}$/),
  format: z.enum(["pdf", "csv"]),
}).strict();

const JobSchema = z.discriminatedUnion("kind", [
  ResizeImage,
  RenderReport,
]);

type Job = z.infer<typeof JobSchema>;

function parseJob(body: unknown): Job {
  const result = JobSchema.safeParse(body);
  if (!result.success) {
    throw new Error("INVALID_OR_UNSUPPORTED_JOB");
  }
  return result.data;
}
~~~

**Phạm vi:** mẫu này giả định payload đã được JSON parser tạo thành một object và là **format phẳng**, không phải envelope với `payload` riêng. Unknown `kind` bị reject; unknown fields trong mỗi object bị reject bởi `strict()`.

### 10.1. Không dùng TypeScript cast làm validation

~~~typescript
// ANTI-PATTERN: cast không kiểm dữ liệu runtime.
const job = request.body as Job;
~~~

`as Job` không thực hiện kiểm tra và không từ chối unknown type khi runtime chạy JavaScript. Phải dùng runtime schema, manual checks hoặc typed parser thực sự.

### 10.2. Không dùng object constructor do client chọn

~~~javascript
// ANTI-PATTERN: client chọn một thuộc tính object/function.
const handler = globalThis[body.kind];
handler(body.payload);
~~~

Ngay cả một generic map động lấy từ module namespace hoặc object prototype có thể có behavior không dự kiến nếu `kind` không được allowlist. Dùng registry được tạo từ **functions cụ thể do code định nghĩa**, kiểm tra exact key và không nhận keys như `__proto__` hay `constructor` ngoài tập.

~~~javascript
const handlers = Object.freeze({
  resize_image: handleResizeImage,
  render_report: handleRenderReport,
});

function dispatchJob(validatedJob, actor) {
  // validatedJob đã qua JobSchema.
  if (!Object.hasOwn(handlers, validatedJob.kind)) {
    throw new Error("UNSUPPORTED_JOB_TYPE");
  }
  return handlers[validatedJob.kind](validatedJob, actor);
}
~~~

`handleResizeImage` và `handleRenderReport` là hàm ứng dụng cần định nghĩa; mỗi hàm vẫn phải kiểm tra quyền actor đối với resource trong payload.

## 11. Prototype pollution và object merging

Một số code gộp JSON object vào cấu hình hoặc prototype-bearing object trước khi validate:

~~~javascript
// ANTI-PATTERN: merge raw client object vào config.
Object.assign(runtimeConfig, req.body);
~~~

Nếu dữ liệu ngoài có những property names đặc biệt, việc copy/merge với cấu trúc object nhất định có thể gây các lỗi prototype/property semantics, đặc biệt khi dùng thư viện deep merge không an toàn.

Với tagged union:

- Parse một **schema cụ thể**, không merge raw object vào config.
- Không dùng `__proto__`, `prototype`, `constructor` như type alias hoặc keys của handler registry.
- Dùng `Object.hasOwn` và mapping literal khi dispatch.
- Hạn chế nested arbitrary dictionaries; validate keys khi thực sự cần dynamic map.
- Cập nhật thư viện JSON/schema/merge và test những keys đặc biệt.

**Reject unknown type không tự bảo vệ mọi key trong nested objects**. Cần bảo vệ cả đường xử lý field names theo ngôn ngữ và thư viện đang dùng.

## 12. Go: json.RawMessage và switch loại rõ ràng

Go `encoding/json` có thể parse envelope trước rồi unmarshal `payload` sang struct cụ thể theo `kind`.

~~~go
package jobs

import (
    "bytes"
    "encoding/json"
    "errors"
    "fmt"
    "io"
)

type Envelope struct {
    SchemaVersion int             `json:"schema_version"`
    Kind          string          `json:"kind"`
    Payload       json.RawMessage `json:"payload"`
}

type ResizeImage struct {
    AssetID string `json:"asset_id"`
    Width   int    `json:"width"`
}

type RenderReport struct {
    ReportID string `json:"report_id"`
    Format   string `json:"format"`
}

func decodeStrict(data []byte, dest any) error {
    dec := json.NewDecoder(bytes.NewReader(data))
    dec.DisallowUnknownFields()

    if err := dec.Decode(dest); err != nil {
        return err
    }

    // Không chấp nhận trailing JSON value.
    var trailing any
    if err := dec.Decode(&trailing); err != io.EOF {
        return errors.New("trailing JSON data")
    }
    return nil
}

func DecodeJob(raw []byte) (any, error) {
    if len(raw) == 0 || len(raw) > 4096 {
        return nil, errors.New("invalid message length")
    }

    var env Envelope
    if err := decodeStrict(raw, &env); err != nil {
        return nil, errors.New("invalid envelope")
    }
    if env.SchemaVersion != 1 {
        return nil, errors.New("unsupported schema version")
    }

    switch env.Kind {
    case "resize_image":
        var job ResizeImage
        if err := decodeStrict(env.Payload, &job); err != nil {
            return nil, errors.New("invalid resize payload")
        }
        if job.AssetID == "" || job.Width < 1 || job.Width > 4096 {
            return nil, errors.New("invalid resize fields")
        }
        return job, nil

    case "render_report":
        var job RenderReport
        if err := decodeStrict(env.Payload, &job); err != nil {
            return nil, errors.New("invalid report payload")
        }
        if job.ReportID == "" ||
            (job.Format != "pdf" && job.Format != "csv") {
            return nil, errors.New("invalid report fields")
        }
        return job, nil

    default:
        return nil, fmt.Errorf("unsupported job type")
    }
}
~~~

Điểm chính:

- `switch env.Kind` chứa **exact known variants**.
- Không dùng reflection để tạo một Go type từ raw `kind`.
- `json.RawMessage` **hoãn parse payload**, không tự biến bytes thành code hoặc arbitrary object.
- `DisallowUnknownFields()` kiểm **unknown fields** với struct destination, nhưng **không tự từ chối unknown variants**; điều đó do `switch` làm.
- Ví dụ xử lý lỗi trước khi gọi handler/side effects.

### 12.1. Giới hạn quan trọng của encoding/json

- `encoding/json` mặc định có thể chấp nhận **duplicate object keys** theo semantics của thư viện, thường dùng giá trị sau cùng hoặc merge tùy destination.
- Khi unmarshal vào Go struct, field-name matching có thể có xử lý **không phân biệt hoa/thường** cho một số trường hợp. Nếu wire contract yêu cầu exact key spelling, cần bước kiểm tra bổ sung bằng parser phù hợp.
- `int` mặc định thành zero khi field không tồn tại; ví dụ có kiểm domain, nhưng một số fields vẫn cần **xác nhận có mặt** bằng pointer hoặc validation riêng.
- Không xem `DisallowUnknownFields` là bộ chống mọi parser differential/JSON ambiguity.
- `RawMessage` không tự ràng buộc nested depth; cần request byte limits và runtime/parser constraints.
- Các lỗi trả về được cố ý làm ngắn để không làm lộ raw payload.

### 12.2. JSON schema evolution ở Go

Nếu thêm một known variant mới, phải sửa `switch` và tests. Không dùng nhánh `default` để tự unmarshal vào arbitrary interface rồi gọi method theo type name. Một unknown variant phải được reject hoặc đưa vào kênh **unsupported event** rõ ràng mà không thực thi nghiệp vụ.

## 13. Java/Jackson: chỉ dùng logical type names được đăng ký

Jackson hỗ trợ polymorphic deserialization. Một mô hình có thể sử dụng **logical type identifiers** thay vì tên class.

~~~java
import com.fasterxml.jackson.annotation.JsonSubTypes;
import com.fasterxml.jackson.annotation.JsonTypeInfo;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "kind"
)
@JsonSubTypes({
    @JsonSubTypes.Type(
        value = ResizeImageJob.class,
        name = "resize_image"
    ),
    @JsonSubTypes.Type(
        value = RenderReportJob.class,
        name = "render_report"
    )
})
interface Job {}

record ResizeImageJob(
    String assetId,
    int width
) implements Job {}

record RenderReportJob(
    String reportId,
    String format
) implements Job {}

class JobDecoder {
    private static final ObjectMapper MAPPER =
        new ObjectMapper()
            .enable(DeserializationFeature.FAIL_ON_INVALID_SUBTYPE)
            .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

    static Job parse(String raw) throws Exception {
        return MAPPER.readValue(raw, Job.class);
    }
}
~~~

**Đây là ví dụ khái niệm** cho Jackson/Java phiên bản có hỗ trợ records. Trong dự án thật, cần cấu hình naming/constructor handling phù hợp và **validation field values**, ví dụ `width` trong khoảng cho phép, `assetId` không rỗng và quyền với asset. `FAIL_ON_INVALID_SUBTYPE` giúp yêu cầu fail khi subtype id không hợp lệ trong cấu hình này; nếu code thêm `defaultImpl` hoặc fallback rộng, cần review lại.

### 13.1. Đừng dùng class name trong dữ liệu không tin cậy

Cấu hình kiểu:

~~~java
// ANTI-PATTERN cho untrusted payload nếu cho phép tên class tự do.
// @JsonTypeInfo(use = JsonTypeInfo.Id.CLASS)
~~~

có thể khiến payload liên hệ trực tiếp với classpath/runtime types. Điều này khác với `Id.NAME` dùng logical type names trong một danh sách cụ thể.

Cần thận trọng với:

- Jackson default typing được bật quá rộng.
- `Id.CLASS` / `Id.MINIMAL_CLASS` với dữ liệu ngoài.
- Polymorphic base types quá tổng quát như `Object`.
- Subtype validators quá rộng hoặc default implementations tùy tiện.
- Thư viện/plugin đăng ký subtypes ngoài review.
- Known subclasses có lifecycle hooks hoặc setters với side effects.

**Không khẳng định mọi trường hợp polymorphic Jackson đều có RCE**. Rủi ro phụ thuộc version, config, gadget classes và dữ liệu; mục tiêu là **không để input quyết định tên kiểu runtime tùy ý**.

### 13.2. PolymorphicTypeValidator và allowlist

Khi ứng dụng có lý do chính đáng để dùng Jackson polymorphic typing, cần một **PolymorphicTypeValidator** giới hạn rõ subtype được phép và các ràng buộc khác. Nhưng một package-prefix broad allowlist có thể không tương đương đăng ký exact classes; hãy ưu tiên kiểu logical/name và subtypes cụ thể nếu hợp đồng cho phép.

### 13.3. Jackson không thay Bean Validation

ObjectMapper có thể tạo một known DTO với `width=-1` hoặc `reportId=""` nếu model không có checks thích hợp. Bean Validation (hoặc logic domain) cần chạy **trước khi thực thi handler**. Type allowlist chỉ là bước đầu.

## 14. Kotlinx Serialization: sealed polymorphism

Trong Kotlin, một sealed hierarchy cùng logical serial names có thể mô tả tập biến thể giới hạn.

~~~kotlin
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

@Serializable
sealed interface Job

@Serializable
@SerialName("resize_image")
data class ResizeImage(
    val asset_id: String,
    val width: Int
) : Job

@Serializable
@SerialName("render_report")
data class RenderReport(
    val report_id: String,
    val format: String
) : Job

val jobJson = Json {
    classDiscriminator = "kind"
    ignoreUnknownKeys = false
}

fun decodeKnownJob(raw: String): Job =
    jobJson.decodeFromString<Job>(raw)
~~~

Unknown discriminator không thuộc các sealed subtypes được đăng ký sẽ gây lỗi deserialization, thay vì âm thầm chọn arbitrary class. Tuy nhiên, **kiểm tra giá trị fields vẫn cần thêm**: `width` chỉ là `Int`, chưa có min/max; `format` là `String`, chưa giới hạn enum.

### 14.1. Đừng giải quyết unknown type bằng default object quá rộng

Nếu ứng dụng thêm một subtype `UnknownJob` để nhận mọi tag rồi chuyển tiếp vào một handler chung có quyền thực thi, nó có thể làm mất fail-closed property. Một placeholder dành cho **lưu trữ/quan sát không có side effects** chỉ hợp lý khi contract định nghĩa rõ và không bao giờ dispatch như known job.

### 14.2. Sealed không phải authorization

Compiler biết tập subclass không có nghĩa user có quyền thực thi mọi subclass. Phân quyền phải ở service/use-case layer, theo actor, tenant và resource.

## 15. Rust Serde: tagged enum từ chối variant lạ

Rust Serde hỗ trợ internally tagged enums:

~~~rust
use serde::Deserialize;

#[derive(Debug, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case")]
enum Job {
    ResizeImage {
        asset_id: String,
        width: u32,
    },
    RenderReport {
        report_id: String,
        format: String,
    },
}
~~~

Một JSON object với `kind="resize_image"` được decode thành variant `ResizeImage`; `kind` không nằm trong tập enum variants sẽ bị lỗi. Đây là **mẫu reject unknown type** ở mức type system + serializer.

### 15.1. Unknown fields và variants khác nhau

Serde có các thuộc tính như `deny_unknown_fields` cho những contexts phù hợp; chúng xử lý **unknown fields**, không phải một thiết lập để cho mọi unknown variant thành hợp lệ. Hành vi field rejection trên nested variants/structs cần được kiểm thử đúng schema.

Nếu thêm catch-all như `#[serde(other)]` ở kiểu enum hỗ trợ nó, cần xem đây là quyết định compatibility, **không được tự dispatch unknown variant thành hành động có quyền**.

### 15.2. Values vẫn cần domain checks

`width: u32` chặn số âm ở bước parse, nhưng vẫn cho phép width bằng 0 hoặc quá lớn; cần validation domain như `1..=4096` và authorization trên `asset_id`.

## 16. Unknown fields, unknown enum values, unknown types: quyết định riêng

Một response validator nghiêm ngặt có thể từ chối:

~~~json
{
  "kind": "resize_image",
  "asset_id": "asset_123",
  "width": 640,
  "extra": "unexpected"
}
~~~

vì `extra` là unknown field. Nhưng một consumer event có yêu cầu forward compatibility có thể bỏ qua field mới. Không cần buộc mọi API có một policy giống nhau.

| Trường hợp | Fail-closed mặc định cho operation có side effects? | Ghi chú |
| --- | --- | --- |
| Unknown `kind` | **Có, reject** | Không biết schema/handler được phép |
| Known `kind`, unknown field | Thường reject nếu contract strict | Có thể ignore trong event schema có versioning rõ |
| Known `kind`, invalid enum | Reject | Không “đoán” hành động gần giống |
| Missing discriminator | Reject | Không tự chọn một handler quyền cao |
| Null/array/object thay string type | Reject | Kiểm kiểu trước so sánh |
| Unsupported version | Reject hoặc gửi DLQ | Không lặng lẽ parse bằng schema khác |
| Extra nested arbitrary object | Validate theo schema riêng | Không đưa tiếp vào config/class loader |
| Deprecated alias | Chỉ cho nếu alias được đăng ký explicit | Có migration và sunset policy |

### 16.1. “Ignore unknown properties” không nên trở thành “ignore unknown type”

Một serializer có thể có tùy chọn bỏ qua fields không biết. Khi cùng lúc hỗ trợ polymorphism, code phải vẫn **phân biệt discriminator không hợp lệ** và tránh tạo default object với những giá trị thiếu.

### 16.2. Fail safe khi dữ liệu được dùng để bảo mật

Nếu một policy object, auth role, payment operation hoặc job type bị lỗi schema, lựa chọn an toàn thường là **không thực thi**. Một “best effort” fallback có thể nguy hiểm vì nó biến dữ liệu mơ hồ thành quyết định có side effects.

## 17. Duplicate discriminator và parser disagreement

Một JSON object có thể xuất hiện **hai keys cùng tên**:

~~~json
{
  "kind": "resize_image",
  "kind": "render_report",
  "payload": {}
}
~~~

JSON syntax cho phép object members xuất hiện, nhưng **duplicate member names tạo tính mơ hồ ở các consumer**; nhiều JSON parsers nhận giá trị cuối, một số pipeline có thể chọn giá trị đầu, gộp hoặc từ chối.

Nếu gateway và backend hiểu duplicate keys khác nhau, bước validate có thể phê duyệt `resize_image`, trong khi handler phía sau lại dispatch `render_report`. Đây là một **parser differential**.

### 17.1. Cách xử lý

- Nếu protocol yêu cầu một cách hiểu duy nhất, **từ chối duplicate JSON object keys** khi parse.
- Sử dụng cùng parser/model hoặc bảo đảm canonical representation giữa các tầng.
- Validate trên **cùng object được dùng để dispatch**, không validate một bản raw rồi decode lại theo cách khác.
- Không sửa bằng regex tìm chuỗi `"kind"` trong raw JSON: escapes, whitespace, nested objects và string values làm cách này không đúng.

### 17.2. Python: minh họa reject duplicate keys khi parse

~~~python
import json

def reject_duplicate_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON property")
        result[key] = value
    return result

def parse_no_duplicate_keys(raw: str):
    return json.loads(
        raw,
        object_pairs_hook=reject_duplicate_pairs,
    )
~~~

`object_pairs_hook` chạy ở từng JSON object, không chỉ envelope. Bản thân hàm trên **chưa ràng buộc known types, depth, byte size, NaN/Infinity hoặc authorization**; đây chỉ là một lớp tránh ambiguity do duplicate names. Nếu cần strict JSON spec với non-finite numbers, cần policy parser tương ứng (Python `json.loads` mặc định có các extension cho giá trị như `NaN`).

## 18. Không parse message bằng hai con đường khác nhau

Anti-pattern:

~~~text
Gateway:
  parse JSON -> đọc kind -> kiểm allowlist

Backend:
  parse lại raw JSON bằng một parser khác
  -> tự dispatch theo kind mới
~~~

Ngay cả khi cả hai thành phần đều “validate”, **kết quả khác nhau do duplicates, Unicode, number parsing hoặc casing** có thể tạo sai khác.

Hướng tốt hơn:

1. Định nghĩa canonical wire contract.
2. Từ chối những biểu diễn mơ hồ theo mức rủi ro.
3. Validate discriminator **ở đúng nơi thực thi action**.
4. Nếu chuyển qua service, gửi một typed/canonical envelope hoặc validate lại bằng schema tương đương.
5. Không để source/queue message sau validate bị sửa giữa check và use.
6. Test với parser versions và formats production.

**Không phụ thuộc chỉ vào gateway validation** nếu backend có thể được gọi trực tiếp, nhận event từ queue hoặc có consumer khác.

## 19. Schema versioning: không biến unknown type thành known bằng phỏng đoán

Khi API phát triển, thêm kiểu mới là bình thường. Nhưng consumer cũ không thể tự hiểu đúng ý nghĩa của kiểu chưa được công bố.

Ví dụ v1:

~~~text
resize_image
render_report
~~~

v2 thêm:

~~~text
archive_records
~~~

Một consumer v1 nhận `archive_records` có thể:

- Trả một mã lỗi **unsupported type** rõ ràng.
- Trong queue, đưa event vào **DLQ** hoặc trạng thái unsupported theo chính sách.
- Cảnh báo producer/consumer version mismatch.
- Chờ deploy consumer có handler mới.

Không nên:

- Đổi `archive_records` thành `render_report` vì “trông giống”.
- Bỏ qua `kind` rồi chạy generic handler.
- Cast payload thành một DTO có fields giống nhau.
- Ghi nhận `success` dù không thực thi operation.

### 19.1. Version là một field khác với kind

~~~json
{
  "schema_version": 2,
  "kind": "resize_image",
  "payload": {
    "asset_id": "asset_123",
    "width": 640,
    "quality": "high"
  }
}
~~~

Có thể cùng một `kind` với schema khác theo version. **Bộ giải mã phải biết cặp (version, kind)** được hỗ trợ, hoặc có một chiến lược tương thích được công bố. Không chỉ thấy `kind` hợp lệ rồi dùng cấu trúc payload mới một cách mù quáng.

### 19.2. Alias được đăng ký, không phải guess

Một alias cũ như `resize_photo` chỉ nên được map sang `resize_image` khi có một migration cụ thể:

~~~python
LEGACY_KIND_ALIASES = {
    "resize_photo": "resize_image",
}
~~~

Alias policy nên kèm version và quan sát usage, tránh vô tình cho phép nhiều tên khác nhau cùng hoạt động lâu dài. **Alias không được mở rộng quyền** hoặc tránh validation theo type đích.

### 19.3. Backward vs forward compatibility

- **Backward compatibility:** consumer mới hiểu message hợp lệ do producer cũ gửi.
- **Forward compatibility:** consumer cũ xử lý/không xử lý message của producer mới một cách xác định.
- **Reject unknown type:** consumer cũ **không thực thi** unknown action, dù có thể lưu thông điệp như opaque data nếu được thiết kế an toàn.

“Không hiểu thì bỏ qua” có thể phù hợp với **telemetry không quan trọng**, nhưng không phù hợp với job command có tiền, quyền hoặc thay đổi trạng thái quan trọng nếu bỏ qua làm báo thành công sai.

## 20. Khi nào có thể lưu unknown type như opaque bytes?

Một số hệ thống là **message router, event archive hoặc observability pipeline**, không phải business executor. Chúng có thể cần lưu những events thuộc type chưa biết để chuyển tiếp cho consumer phù hợp.

Điều kiện:

1. Không deserialize unknown type thành arbitrary runtime object.
2. Không gọi handler/business action theo guessed type.
3. Ghi `unsupported_type`/`unrecognized_version` một cách rõ ràng.
4. Lưu data trong **opaque, bounded storage** có retention và quyền phù hợp.
5. Không coi một event chưa xử lý là `processed_successfully`.
6. Không tự retry vô hạn mà không có khả năng thay đổi phiên bản hoặc xử lý thủ công.
7. Nếu chuyển tiếp tới service khác, consumer đích **vẫn phải validate** type, schema và authorization.
8. Khi hiển thị/export, vẫn output encode theo HTML/CSV/log sink.

**Opaque archive không phải polymorphic fallback.** Tập known operations của executor vẫn phải đóng.

## 21. YAML, XML và native deserialization: type có thể nằm ngoài field kind

Không phải mọi format dùng explicit JSON field `kind`.

### 21.1. YAML tags

YAML cho phép **tags** trong representation. Tùy library/loader, một số tags có thể yêu cầu khởi tạo object theo kiểu runtime hoặc áp custom constructors. Nếu nguồn không tin cậy, ưu tiên **safe loader** và schema dạng dữ liệu đơn giản.

Python:

~~~python
import yaml

def read_untrusted_yaml(text: str):
    if type(text) is not str or len(text) > 4096:
        raise ValueError("Invalid YAML length")

    # SafeLoader không xây arbitrary Python objects từ tags tùy ý.
    value = yaml.safe_load(text)

    if type(value) is not dict:
        raise ValueError("Expected mapping")

    kind = value.get("kind")
    if kind not in ("resize_image", "render_report"):
        raise ValueError("Unsupported type")

    return value  # Cần validate fields theo kind ở bước tiếp.
~~~

`safe_load` giúp hạn chế các constructor nguy hiểm so với loaders cho phép Python-specific objects, nhưng không tự giải quyết **resource exhaustion, unknown fields, duplicate YAML mapping keys, alias bombs hoặc authorization**. Với untrusted YAML, cần kiểm tra loader/version, kích thước và complexity cũng như schema validation.

Không dùng loader cho phép arbitrary object construction chỉ để “hỗ trợ mọi type tag”.

### 21.2. XML namespaces và xsi:type

XML có cơ chế namespaces, schemas và một số hệ thống dùng `xsi:type` để chỉ định kiểu. Nếu ứng dụng dùng XML polymorphism:

- Xác minh QName/type theo **tập schema được phép**.
- Không resolve arbitrary class/assembly từ type name.
- Kiểm soát XML parser features như external entities/DTD theo threat model.
- Từ chối unknown type và type substitution ngoài contract.
- Không cho XML schema validation thay authorization trên object IDs.

### 21.3. XML unknown type khác XXE

**XXE** liên quan external entities/DTD và parser configuration, còn **unknown type** liên quan type dispatch/schema. Hai lớp có thể cùng tồn tại trong một XML endpoint nhưng yêu cầu phòng vệ khác nhau.

## 22. Pickle, Java native serialization và BinaryFormatter: denylist type chưa đủ

Một số định dạng native object serialization có khả năng phục dựng **object graph**, constructor hooks, callback methods hoặc những cơ chế runtime phức tạp.

### 22.1. Python pickle

Với nguồn không tin cậy, **không gọi `pickle.loads`**. Pickle không chỉ là “JSON có type”; cơ chế deserialization có thể gọi tới functions/classes theo pickle opcodes, và việc kiểm type **sau khi loads** có thể đã quá muộn.

~~~python
# ANTI-PATTERN với bytes từ user/queue không đáng tin:
# object_value = pickle.loads(raw_bytes)
~~~

Thay bằng JSON/CBOR/MessagePack ở chế độ dữ liệu, typed schema và explicit allowlist variants, tùy khả năng thư viện. Cần kiểm tra các extensions của từng format, không mặc định mọi decoder của MessagePack/CBOR đều không có object hooks.

### 22.2. Java native serialization

`ObjectInputStream` có thể đọc object graphs với behavior của các classes. Nếu buộc phải dùng legacy Java serialization, cần xem **JEP 290 ObjectInputFilter** và các giới hạn class/graph depth/references/bytes, nhưng ngay cả một filter cũng cần được review nghiêm túc; ưu tiên **định dạng dữ liệu + DTO schema** thay native serialized objects từ nguồn ngoài.

### 22.3. .NET BinaryFormatter

`BinaryFormatter` từ lâu bị coi là không phù hợp cho input không tin cậy và đã bị deprecate/loại hỗ trợ ở các .NET versions hiện đại. Không cố “vá” nó bằng một kiểm tra typename sau deserialization. Chọn serializer dữ liệu an toàn với **known DTO types** và schema constraints.

### 22.4. Known type có gadget nguy hiểm vẫn là vấn đề

Ngay cả khi tập allowed types hữu hạn, một class có side effects trong setter/constructor/deserialization callback có thể nguy hiểm. **Allowlist type làm giảm bề mặt**, nhưng không thay review lifecycle hooks, dependencies, privileges và việc dùng **DTO đơn giản không có side effects**.

## 23. Graph/object references, recursion và resource exhaustion

Một message có known `kind` có thể chứa nested data rất lớn hoặc sâu, ví dụ hàng nghìn levels của arrays/maps. Reject unknown type **không chặn**:

- Excessive nesting / parser stack overflow.
- Large strings, arrays hoặc maps.
- Too many fields / high cardinality.
- Object graphs nhiều references/cycles (với formats hỗ trợ).
- Exponential expansion từ anchors/aliases của một số formats.
- Expensive validation hoặc conversion.
- Repeated deserialization trong retry loop.
- Output size quá lớn hoặc unbounded recursion.

### 23.1. Các mức giới hạn

| Mức | Ví dụ chính sách |
| --- | --- |
| Bytes trước parse | Max request/message size |
| JSON nesting | Depth limit theo parser/runtime |
| Array lengths | Max items per field |
| String length | Max bytes/code points |
| Number precision/range | Enum/range theo business |
| Variant count | Tập hữu hạn, code-defined |
| Validation CPU/time | Deadline, resource budget |
| Handler resources | Queue, DB, file, subprocess/network quotas |
| Object graph | Max depth/references nếu format có references |

**Giá trị ngưỡng phải dựa trên nghiệp vụ.** Không có số chung “4.096 bytes” phù hợp mọi API. Ví dụ code trong bài dùng giới hạn nhỏ để làm rõ contract.

### 23.2. Parse errors cần kiểm soát

Khi parser gặp unsupported type hoặc oversized message, không gửi nguyên raw payload vào logs/HTTP error. Phản hồi nên có **mã lỗi ổn định**, correlation ID và metadata không nhạy cảm.

## 24. Error handling: reject nhưng không để side effect hoặc thông tin nhạy cảm

Một API có thể trả:

~~~json
{
  "error": "UNSUPPORTED_JOB_TYPE",
  "request_id": "req_123"
}
~~~

Status HTTP cụ thể phụ thuộc contract: `400 Bad Request` hoặc `422 Unprocessable Content` có thể phù hợp tùy cách hệ thống phân loại schema error. Không phải mọi API phải dùng cùng một status.

Điều quan trọng hơn status code:

1. Không deserialize hoặc dispatch fallback.
2. Không chạy operation đã không hiểu.
3. Không thay dữ liệu persistent.
4. Không lộ stack trace, classpath, list classes hoặc secrets.
5. Ghi audit event ở mức vừa đủ, không log raw object nguy hiểm.
6. Đảm bảo client nhận lỗi **tường minh**, không nhận success giả.

### 24.1. Không trả toàn bộ registry trong lỗi public

Nếu error nói `Unknown class: package.private.AdminExecutor. Known classes: ...`, nó có thể tiết lộ cấu trúc nội bộ. Công bố API variant names trong tài liệu dành cho client là một việc khác; lỗi runtime nên chỉ nói operation/schema không được hỗ trợ.

### 24.2. Log kiểu không hợp lệ như dữ liệu

`kind` từ user có thể chứa CR/LF, dấu nháy hoặc Unicode control characters. Nếu cần log, dùng structured logging, max length và proper encoding. Không ghép raw `kind` vào một dòng audit log text.

## 25. Queue consumers: unknown event không phải lỗi mạng tạm thời

Một queue consumer thường có vòng:

~~~text
Receive
  -> Deserialize
  -> Validate
  -> Dispatch
  -> Ack/Nack/Retry/DLQ
~~~

Nếu `kind` không được hỗ trợ:

- **Không chạy handler mặc định**.
- Không ack dưới nghĩa “business operation completed” nếu chưa có hành động.
- Tách lỗi **permanent contract mismatch** khỏi lỗi **transient** (network timeout, database unavailable).
- Có thể đưa vào **dead-letter queue (DLQ)** hoặc trạng thái quarantine/unsupported.
- Áp retention và quyền cho raw message trong DLQ vì message có thể chứa dữ liệu nhạy cảm.
- Chặn infinite retries gây poison-message loop.
- Alert/metrics cho unknown types để phát hiện producer/consumer version drift.
- Có quy trình reprocess sau khi consumer đã hỗ trợ version/type, nếu nghiệp vụ cho phép.

### 25.1. Ack và DLQ tùy queue implementation

Không có một quy tắc ACK/NACK duy nhất cho mọi queue: một số hệ thống xử lý bằng transaction/offset, một số có dead-letter exchange, một số có retry topics. **Chính sách phải bảo đảm không mất message quan trọng và không gây vòng lặp vô hạn**.

### 25.2. Event khác command

Một **command** yêu cầu side effect cụ thể, nên unknown type gần như luôn là lỗi cần dừng thực thi. Một **telemetry event** không liên quan đến state có thể được một consumer không quan tâm bỏ qua một cách được thiết kế rõ; tuy nhiên consumer **không được giả định đã xử lý một tác vụ quan trọng**.

## 26. Plugin systems: registry mở rộng phải có quyền quản trị

Một platform hỗ trợ plugins có thể có thêm types khi plugin được cài đặt. Điều đó không có nghĩa client được tự thêm `kind` mới để nạp plugin bất kỳ.

Thiết kế đúng:

1. Plugin được cài/enable bởi **deployment/admin workflow có thẩm quyền**.
2. Mỗi plugin đăng ký một số **logical type names cụ thể**.
3. Registry được xây ở startup hoặc theo một lifecycle đồng bộ, có audit/version.
4. Type name conflict được phát hiện, không silently override.
5. Plugin handler chạy theo policy quyền và resource limits.
6. Client gửi type chỉ được chọn **trong registry đã được phê duyệt**.
7. Unknown type vẫn bị reject; không tự dynamic import plugin theo raw string.

### 26.1. Một plugin được đăng ký vẫn có thể không được phép cho tenant

Type registry trả lời “hệ thống có hiểu type không?”. Plugin licensing/tenant entitlement trả lời “tenant này có được dùng không?”. Hai check độc lập.

### 26.2. Dynamic discovery không phải free-form execution

Không gọi reflection, importlib, ServiceLoader hoặc dynamic loading trực tiếp từ request. Nếu runtime cần plugin discovery, nó phải dựa trên **trusted configuration**, không dựa vào class name hoặc path do client cung cấp.

## 27. Nested polymorphism: từ chối unknown type ở mọi tầng

Một message có known `kind="render_report"` nhưng payload có nested objects:

~~~json
{
  "kind": "render_report",
  "payload": {
    "report_id": "rpt_456",
    "output": {
      "kind": "email_delivery",
      "destination": "ops@example.org"
    }
  }
}
~~~

Nếu `output` cũng là một polymorphic union, ứng dụng phải validate **nested discriminator** riêng. Không chỉ kiểm top-level `kind` rồi cho nested object tự chọn arbitrary delivery handler.

Ví dụ contract:

~~~text
ReportOutput =
    DownloadLink
  | ApprovedObjectStorage

Không cho:
    EmailDelivery
    ArbitraryWebhook
    ExecuteScript
~~~

Một biến thể không có trong tập được phép phải bị reject hoặc xử lý như unsupported data theo policy rõ ràng. Cần phân biệt nested `kind` trong business payload với envelope `kind` ở top-level và tránh merge/override sai.

### 27.1. Arbitrary maps có thể che giấu unknown polymorphic data

Một field kiểu `dict[str, Any]` hoặc `Map<String, Object>` có thể khiến schema validator bỏ qua toàn bộ nested structure. Nếu payload sau đó được chuyển cho plugin hoặc serializer khác, kiểu không biết có thể được đánh giá **ở sink thứ hai**.

Hãy dùng typed nested schemas. Chỉ nhận arbitrary maps khi thực sự là business data, có giới hạn keys/values và không dispatch bất kỳ property nào như class/handler name.

## 28. Multi-tenant authorization và ownership

Giả sử API job có known type `render_report`:

~~~json
{
  "kind": "render_report",
  "payload": {
    "report_id": "tenant_b_report",
    "format": "pdf"
  }
}
~~~

Một strict schema có thể cho message này qua nếu `report_id` là chuỗi hợp lệ. Tuy nhiên, actor thuộc tenant A vẫn **không được phép** xem báo cáo của tenant B.

### 28.1. Các lớp kiểm tra

1. Authenticate actor bằng session/token đáng tin.
2. Validate wire type/version và payload schema.
3. Check **operation entitlement** của actor đối với `render_report`.
4. Resolve `report_id` theo **tenant/owner** từ database, không chỉ từ string.
5. Áp resource/time/size quotas.
6. Chạy handler được code đăng ký.
7. Lưu artifact theo object ID/server-managed path; không trao raw output path.
8. Khi download, kiểm tra quyền mỗi lần truy cập.

**Reject unknown type không thay authorization**. Một operation đã biết vẫn có thể bị lạm dụng để thao tác tài nguyên ngoài phạm vi.

### 28.2. Status nào nên dùng?

Có thể phân biệt:

- `UNSUPPORTED_TYPE`: kind ngoài contract.
- `UNSUPPORTED_VERSION`: version không được consumer hỗ trợ.
- `INVALID_PAYLOAD`: known kind nhưng field sai.
- `FORBIDDEN_OPERATION`: actor không được phép dùng known kind.
- `NOT_FOUND_OR_FORBIDDEN_RESOURCE`: không được truy xuất tài nguyên.

Không cần tiết lộ resource có tồn tại cho actor ngoài quyền; thiết kế error semantics theo threat model. Điều quan trọng là không gộp mọi lỗi thành một code rồi tự retry.

## 29. Case study: background report/image worker có type tag

Một nền tảng xử lý tài liệu cho nhiều tenant nhận jobs từ HTTP API và đưa vào queue.

### 29.1. Thiết kế lỗi

~~~python
# ANTI-PATTERN: client-controlled class và kwargs đi vào runtime.
job = request.get_json()

module = importlib.import_module(job["module"])
cls = getattr(module, job["class"])
instance = cls(**job["args"])

queue.publish(instance)
~~~

Consumer nhận một object graph có thể được deserialize hoặc thực thi theo class không được review. Vấn đề tồn tại ở cả producer lẫn consumer:

- Class/module names do user chọn.
- Không có known job type allowlist.
- Không validate payload schema.
- Không giới hạn resource IDs theo tenant.
- Queue có thể chứa object serialization nguy hiểm.
- Unknown type có thể chạy trong quyền của background worker.
- Một retry loop có thể tái thực hiện side effects.

### 29.2. Thiết kế tốt hơn

API nhận:

~~~json
{
  "schema_version": 1,
  "kind": "resize_image",
  "payload": {
    "asset_id": "asset_123",
    "width": 640
  }
}
~~~

Producer:

1. Authenticate actor.
2. Enforce request byte limit, parse JSON.
3. Reject unknown version/kind và malformed envelope.
4. Validate `ResizeImage` payload theo typed schema.
5. Check actor có quyền với `asset_id` và quota.
6. Publish **JSON data envelope**, không publish arbitrary serialized runtime objects.
7. Gắn metadata job ID/actor reference do server quản lý.

Consumer:

1. Xác minh nguồn message phù hợp với mô hình tin cậy.
2. Parse envelope bằng cùng contract và **validate lại known type**.
3. Resolve handler từ static registry, không dynamic import.
4. Recheck resource authorization/trust assumptions khi chạy lâu hoặc quyền có thể đổi.
5. Run trong worker ít quyền, resource/time quotas.
6. Write results dưới server-managed asset ID.
7. Ack thành công sau khi xử lý đúng, hoặc đưa unknown type vào DLQ/quarantine.

### 29.3. Tại sao consumer vẫn phải validate?

Queue có thể có message từ producer cũ, bug, operator tool, compromised service hoặc replay. “Producer đã validate” không phải bảo đảm bất biến cho mọi message tồn tại trong queue. **Mỗi executor phải enforce chính sách type/permission của mình**.

### 29.4. Tiêu chí chấp nhận

- Unknown `kind` không gọi bất kỳ handler nào.
- Wrong type/version gây lỗi có kiểm soát.
- Unknown fields không vượt qua strict schema của variants.
- Duplicate discriminator bị reject nếu contract yêu cầu.
- Known kind nhưng resource khác tenant bị từ chối.
- Queue unknown command không retry vô hạn và không ack như completed.
- No raw class/module names từ request được import/instantiate.
- Event logs không chứa secrets hoặc raw payload nguy hiểm.
- Có test cho schema migration và plugin registry.
- Side effects chỉ xảy ra **sau** validation và authorization.

## 30. Kiểm thử negative: không chỉ kiểm happy path

Một số test cases:

| Input | Kỳ vọng |
| --- | --- |
| `kind="resize_image"`, schema đúng | Parse ra đúng biến thể |
| `kind="render_report"`, schema đúng | Parse ra đúng biến thể |
| `kind="unknown"` | Reject unknown type |
| Missing `kind` | Reject |
| `kind=null` | Reject |
| `kind=[]` hoặc object | Reject |
| `kind="Resize_Image"` | Reject nếu exact contract |
| `kind="resize_image "` | Reject nếu không hỗ trợ alias/trim |
| `kind="__proto__"` | Reject, không map tới prototype |
| Class-qualified name | Reject, không dynamic class load |
| Unknown `schema_version` | Reject hoặc unsupported DLQ |
| Known type + unknown field | Theo strict field policy, thường reject |
| Known type + invalid value | Reject theo domain schema |
| Duplicate `kind` keys | Reject nếu cần canonical parsing |
| Different parser interpretations | Không dispatch từ cách hiểu khác validator |
| Nested unknown discriminator | Reject nested variant |
| Large/recursive payload | Reject trong resource bounds |
| Unauthorized actor + known type | Reject trước side effect |
| Cross-tenant resource ID | Reject |
| Unknown queue command | DLQ/quarantine, không execute |
| Plugin not installed/authorized | Reject |
| AI-generated unknown type | Reject như input ngoài |
| Error/log display | Không leak classes/secrets hoặc gây log injection |

### 30.1. Test biến thể lỗi có side effects bằng spy

Một test quan trọng là kiểm tra **không có handler nào được gọi** khi type không biết:

~~~python
import pytest

def dispatch_validated_job(kind, payload, handlers):
    if kind not in handlers:
        raise ValueError("Unsupported job type")
    return handlers[kind](payload)

def test_unknown_type_never_invokes_handler():
    calls = []

    def fake_handler(payload):
        calls.append(payload)

    handlers = {"resize_image": fake_handler}

    with pytest.raises(ValueError):
        dispatch_validated_job(
            "unrecognized",
            {"asset_id": "asset_123"},
            handlers,
        )

    assert calls == []
~~~

Đây là test **dispatch policy** đơn giản. Production phải parse/validate message trước khi dispatch; fake không thay business authorization hoặc những side effects xảy ra ở bước khác.

### 30.2. Test payload parser của Python mẫu

~~~python
import json
import pytest

def test_unknown_kind_is_rejected():
    raw = json.dumps({
        "schema_version": 1,
        "kind": "unknown",
        "payload": {},
    })
    with pytest.raises(ValueError):
        parse_known_job(raw)

def test_known_kind_with_unknown_payload_field_is_rejected():
    raw = json.dumps({
        "schema_version": 1,
        "kind": "resize_image",
        "payload": {
            "asset_id": "asset_123",
            "width": 640,
            "unexpected": True,
        },
    })
    with pytest.raises(ValueError):
        parse_known_job(raw)

def test_known_kind_is_decoded_without_side_effects():
    raw = json.dumps({
        "schema_version": 1,
        "kind": "resize_image",
        "payload": {"asset_id": "asset_123", "width": 640},
    })
    kind, data = parse_known_job(raw)
    assert kind == "resize_image"
    assert data == {"asset_id": "asset_123", "width": 640}

def test_bool_is_not_accepted_as_integer():
    raw = json.dumps({
        "schema_version": 1,
        "kind": "resize_image",
        "payload": {"asset_id": "asset_123", "width": True},
    })
    with pytest.raises(ValueError):
        parse_known_job(raw)
~~~

Các tests này giả định `parse_known_job` từ mục 8 đã được import. **Đây là đoạn mã minh họa chưa chạy trong nhiệm vụ soạn bài**.

## 31. Test hợp đồng giữa producer và consumer

Một producer và consumer có thể chạy các versions khác nhau. Cần kiểm thử:

1. Producer v1 → Consumer v1: known variants hoạt động.
2. Producer v1 → Consumer v2: backward compatibility.
3. Producer v2 có type mới → Consumer v1: **unknown type bị từ chối có kiểm soát**.
4. Producer v2 gửi thêm field → Consumer v1: đúng policy unknown fields.
5. Producer tạo invalid version → Consumer reject.
6. Consumer không chấp nhận arbitrary class name.
7. Queue không retry vô hạn khi type không được hỗ trợ.
8. Handler có authorization theo tenant/resource.
9. Registry plugin version drift gây warning/metrics, không dispatch không rõ.
10. Parser duplicates/case/aliases không tạo cách hiểu khác nhau.
11. Raw dữ liệu trong DLQ được giữ opaque và có quyền truy cập phù hợp.
12. Rollback deploy không biến unknown type thành một known action sai.

### 31.1. Consumer-driven contracts

Nếu hệ thống dùng schema registry (Avro/Protobuf/JSON Schema), quản lý schema IDs/versions giúp kiểm compatibility. Tuy nhiên, **schema registry không tự cấp quyền thực thi mọi type**: consumer vẫn phải có một tập message types và handlers được duyệt.

### 31.2. Unknown enum values trong Protobuf

Các hệ thống Protobuf có thể có semantics riêng cho **unknown enum numeric values** và **unknown fields**, tùy language/runtime/schema version. Không giả định parser tự reject. Nếu một enum xác định **operation có side effects**, application layer phải kiểm tra số enum/variant thuộc tập được hỗ trợ và **không xem giá trị không xác định là default action**.

## 32. JSON Schema oneOf và discriminator

Có thể mô tả các biến thể bằng JSON Schema `oneOf` với trường `kind` dùng `const`:

~~~json
{
  "oneOf": [
    {
      "type": "object",
      "required": ["kind", "asset_id", "width"],
      "properties": {
        "kind": { "const": "resize_image" },
        "asset_id": {
          "type": "string",
          "minLength": 1,
          "maxLength": 64
        },
        "width": {
          "type": "integer",
          "minimum": 1,
          "maximum": 4096
        }
      },
      "additionalProperties": false
    },
    {
      "type": "object",
      "required": ["kind", "report_id", "format"],
      "properties": {
        "kind": { "const": "render_report" },
        "report_id": {
          "type": "string",
          "minLength": 1,
          "maxLength": 64
        },
        "format": {
          "enum": ["pdf", "csv"]
        }
      },
      "additionalProperties": false
    }
  ]
}
~~~

Với `oneOf`, dữ liệu phải hợp lệ với **đúng một** schema nhánh. Vì mỗi nhánh có `kind.const` khác nhau, một unknown `kind` không khớp bất kỳ nhánh nào.

### 32.1. Vì sao vẫn phải kiểm code dispatch?

JSON Schema chỉ là một contract validation. Nếu ứng dụng parse/validate một object rồi về sau dùng raw `message["class"]` để nạp một runtime type khác, ranh giới vẫn bị phá. **Validation result phải là chính dữ liệu được dùng để dispatch**, không phải một bản sao bị thay đổi sau bước check.

### 32.2. OpenAPI discriminator

OpenAPI có khái niệm `discriminator` để hỗ trợ mô tả polymorphic schemas và code generation. Tuy nhiên, không mặc định trường `discriminator` trong tài liệu API **tự khiến mọi runtime JSON validator từ chối unknown kinds**; cần kiểm cách codegen/validation library triển khai `oneOf`/`const`/mapping, đặc biệt khi strict mode không được bật.

## 33. Những sai lầm thường gặp

**“Nếu JSON parse thành công nghĩa là type hợp lệ.”** Không. JSON parser không biết danh sách business variants được phép.

**“`type` là string nên không thể gây injection.”** Không. Nếu string được dùng để chọn constructor/module/handler tùy ý, nó trở thành quyết định cú pháp/thực thi.

**“Chỉ cần blacklist những class nguy hiểm.”** Không. Tập class/thư viện thay đổi, và unknown variants vẫn có thể tạo behavior mới. Allowlist exact logical types.

**“Unknown type thì dùng DefaultJob cho tiện.”** Không nếu DefaultJob có side effects hoặc rộng quyền. Unknown command phải fail closed.

**“Ignore unknown fields thì ignore unknown type cũng ổn.”** Không. Unknown field và unknown discriminator có ý nghĩa khác nhau.

**“Type đã thuộc enum thì ai cũng được thực thi.”** Không. Role, tenant và resource authorization là bước độc lập.

**“Pydantic model hay TypeScript interface tự chặn dữ liệu JSON lạ.”** Chỉ Pydantic runtime validation đúng cấu hình mới kiểm được; TypeScript types bị xóa ở runtime.

**“JSON Schema cho biết mọi chuyện đã an toàn.”** Không. Schema không thay permissions, side effects và resource limits.

**“Có `ObjectMapper` là Jackson tự cấm mọi class type.”** Không. Polymorphic settings, default typing và registered subtypes quyết định behavior.

**“Dùng `Id.CLASS` để tiện mở rộng, rồi check sau.”** Rủi ro vì runtime type selection có thể xảy ra trong quá trình deserialization. Nên map logical tags sang DTO đã đăng ký.

**“`json.RawMessage` trong Go tự reject unknown type.”** Không. Phải có `switch`/registry và validate nested payload.

**“YAML safe_load tự xác minh application schema.”** Không. Safe loader hạn chế object construction nhưng không biết enum kinds hoặc quyền.

**“Lọc type sau pickle.loads là đủ.”** Không. Những behavior nguy hiểm có thể xảy ra ngay trong deserialization.

**“Duplicate JSON keys vô hại.”** Không chắc. Parser/gateway/backend có thể hiểu khác nhau.

**“Một kiểu từ producer nội bộ chắc chắn trusted.”** Không. Queue messages có thể đến từ producer cũ, bị lỗi, bị replay hoặc nguồn chưa được bảo vệ.

**“Version cũ gặp type mới thì đoán handler gần nhất.”** Không. Phải fail closed hoặc lưu opaque và xử lý version mismatch rõ ràng.

**“Unknown event có thể retry mãi.”** Không. Poison messages cần DLQ/quarantine và chính sách retry hữu hạn.

**“Có schema registry thì không cần handler allowlist.”** Không. Registry định nghĩa schema, không quyết định ai được thực thi các operations.

**“Plugin được cài nghĩa là mọi tenant được dùng.”** Không. Registry capability và tenant entitlement khác nhau.

**“Known type luôn an toàn về CPU/RAM.”** Không. Payload vẫn có thể quá lớn, nested sâu hoặc kích hoạt tác vụ nặng.

**“Unknown type phải trả toàn bộ payload để debug.”** Không. Error/log không nên lộ secrets hoặc tạo log injection.

## 34. Checklist code review — Reject unknown type

1. Nguồn input đến từ request, queue, DB, webhook, file, AI hay storage?
2. Định dạng là JSON/YAML/XML/Protobuf/Avro/native object serialization nào?
3. Type discriminator ở đâu? Có nested polymorphic fields không?
4. Tập known types có được **định nghĩa từ code/trusted deployment config**?
5. Unknown discriminator có bị **reject trước side effects**?
6. Missing/null/wrong-typed discriminator có bị reject?
7. Có case folding/trim/alias implicit làm đổi semantics không?
8. Có giới hạn length/charset của discriminator và version fields không?
9. Có dùng dynamic class loading, reflection, `eval` hoặc `globals()[type]` từ input không?
10. Jackson/.NET/YAML serializer có cấu hình phục dựng arbitrary runtime types không?
11. Có sử dụng pickle/native deserialization từ nguồn không tin cậy không?
12. Nếu polymorphism hợp lệ, có exact allowlist subtypes và default/fallback policy?
13. Known type có strict schema, domain validation và nested schema riêng không?
14. Unknown fields có policy rõ, không nhầm với unknown type?
15. Version/kind pair có được kiểm tra trước khi chọn handler?
16. Duplicate keys và parser differential giữa gateway/backend có được xử lý?
17. Validation dùng **cùng object/value** mà dispatcher thực thi không?
18. Handler registry có dùng literal functions/classes, không tự import theo user string?
19. Có tránh merge raw JSON vào config, prototype hoặc service object không?
20. Known type có kiểm tra **operation authorization** theo actor/role?
21. Resource IDs trong payload có kiểm tra ownership/tenant?
22. Có byte/depth/array/string/CPU/output limits?
23. Error paths có bảo đảm không có file/DB/network/subprocess side effects?
24. Unknown queue command có DLQ/quarantine, không poison retry loop?
25. Có audit/metrics cho unsupported kinds với log field encoding?
26. Plugin registry có trusted installation, version và no silent override?
27. Saved messages/events có revalidate khi consumer thay đổi version?
28. HTML/CSV/log/template sinks sau deserialization có encoding riêng?
29. Có negative tests unknown type/field/version, duplicates, aliases, nested variants?
30. Có tests chứng minh handler không gọi và không data cross-tenant?
31. Có contract tests producer/consumer trước rollout/rollback?
32. Có tài liệu migration và deprecation cho type aliases/versions?

## 35. Bài tập thực hành

### Bài 1 — Phân biệt ba lỗi

Cho ba message:

~~~json
{"kind":"unknown","asset_id":"a1","width":100}
~~~

~~~json
{"kind":"resize_image","asset_id":"a1","width":100,"extra":true}
~~~

~~~json
{"kind":"resize_image","asset_id":"a1","width":-1}
~~~

**Yêu cầu:** phân biệt **unknown type**, **unknown field**, **invalid value**. Đề xuất error code và thời điểm reject phù hợp.

### Bài 2 — Thay dynamic import bằng registry tĩnh

Code:

~~~python
module = importlib.import_module(request["module"])
klass = getattr(module, request["class"])
obj = klass(**request["payload"])
~~~

**Yêu cầu:** thiết kế known kinds `resize_image`/`render_report`, validate payload theo từng schema, check actor/tenant rồi mới dispatch. Không truyền raw class name tới runtime loader.

### Bài 3 — TypeScript type không phải runtime check

Một service gán:

~~~typescript
const job = req.body as Job;
~~~

**Yêu cầu:** giải thích vì sao một unknown `kind` vẫn có thể đi qua. Viết runtime discriminated union validator và negative test.

### Bài 4 — Jackson default typing

Một legacy service bật polymorphic typing rất rộng để nhận object graphs.

**Yêu cầu:** đề xuất DTOs, logical type names, exact subtype registration và domain checks. Phân biệt việc thay serializer configuration với việc chỉ check `instanceof` sau khi deserialize.

### Bài 5 — Duplicate kind

Một JSON message có hai thuộc tính `kind` với giá trị khác nhau.

**Yêu cầu:** giải thích parser differential, thiết kế parser hoặc canonicalization reject duplicate keys và đảm bảo dispatcher dùng đúng object đã validate.

### Bài 6 — Queue consumer cũ gặp event mới

Producer v2 gửi `archive_records`, consumer v1 chỉ biết `resize_image` và `render_report`.

**Yêu cầu:** thiết kế DLQ/quarantine, error classification, rollout compatibility tests và reprocess strategy; không dùng generic fallback.

### Bài 7 — Known type nhưng sai quyền

Tenant A gửi known kind `render_report` với `report_id` của tenant B.

**Yêu cầu:** bổ sung authenticate/authorization checks, giải thích vì sao type allowlist không ngăn IDOR/BOLA.

### Bài 8 — YAML tags và native objects

Một tool nhận YAML text rồi dùng loader có thể dựng Python-specific objects.

**Yêu cầu:** đề xuất safe loader + known schema và giới hạn tài nguyên. Nêu tại sao lọc type **sau khi đã gọi một native deserializer nguy hiểm** là quá muộn.

### Bài 9 — Plugin registry

Một plugin mới đăng ký `external_delivery` nhưng chỉ tenant trả phí được sử dụng.

**Yêu cầu:** mô tả hai cấp **known type** và **tenant entitlement**. Viết test rằng type có trong registry nhưng tenant không có quyền vẫn bị từ chối.

### Bài 10 — LLM sinh JSON actions

Một assistant trả JSON có `kind` đề nghị gọi một hành động backend.

**Yêu cầu:** giải thích tại sao output mô hình vẫn là input không tin cậy; thiết kế enum known types, schema checks, human approval nếu operation nhạy cảm và authorization trước khi thực thi.

## 36. Tổng kết

**Reject unknown type** là nguyên tắc quan trọng trong deserialization: dữ liệu có thể chọn **một biến thể đã được hệ thống công bố**, nhưng không được tùy ý chỉ định class, module, plugin hoặc hành động cần thực thi. Cần dùng **allowlist exact logical type names**, discriminated unions/tagged enums hoặc switch/registry tĩnh, và từ chối unknown kind/version **trước khi có side effects**.

Phân biệt rõ **unknown type** với **unknown field**: một số API có thể bỏ qua field mới theo hợp đồng tương thích, nhưng điều đó không cho phép một command chưa được biết trở thành generic handler. Đồng thời phải xử lý duplicate discriminators, parser mismatch, nested polymorphism, schema evolution và lỗi khi producer/consumer khác phiên bản.

Type allowlist không thay **safe parser, DTO đơn giản không có deserialization hooks nguy hiểm, domain validation, authorization theo actor/tenant, giới hạn tài nguyên hay output encoding ở những sink tiếp theo**. Với pickle/native object deserialization hoặc cấu hình polymorphism rộng, kiểm tra type sau khi dựng object có thể quá muộn. Nguyên tắc xuyên suốt module phòng chống injection vẫn là **giữ dữ liệu ngoài khỏi quyền quyết định cú pháp và hành vi của hệ thống; chỉ những operations được code và quyền cho phép mới được thực thi**.
