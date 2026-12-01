# Validate trước business logic: kiểm tra input tại ranh giới tin cậy trước khi thực thi nghiệp vụ

## 1. Vì sao phải validate trước business logic?

**Validate trước business logic** nghĩa là dữ liệu từ request, queue, webhook, file hoặc nguồn bên ngoài phải được kiểm tra **kiểu, cấu trúc, giá trị, kích thước, quan hệ giữa các trường và hợp đồng nghiệp vụ** trước khi nó trở thành đầu vào của thao tác có quyền như ghi database, gửi email, chạy command, đọc tài liệu, xuất báo cáo hoặc gọi dịch vụ khác.

Giả sử API tạo job xuất báo cáo nhận:

~~~json
{
  "report_id": "rpt_123",
  "format": "pdf",
  "include_archived": false
}
~~~

Input không hợp lệ có thể thay `format` bằng giá trị không được hỗ trợ, `include_archived` bằng string `"false"`, hoặc `report_id` bằng object có cú pháp của một NoSQL operator. Nếu code nghiệp vụ nhận những giá trị đó ngay lập tức, hậu quả có thể là query sai, xuất nhầm dữ liệu hoặc sự cố phân quyền.

Một pipeline an toàn là:

~~~text
Nhận bytes
  -> giới hạn dung lượng và parser
  -> parse thành cấu trúc dữ liệu
  -> validate schema/type/range/enum/cross-field
  -> xác thực actor và kiểm authorization/resource scope
  -> kiểm trạng thái và quy tắc nghiệp vụ
  -> thực thi thao tác qua API an toàn tại sink
  -> tạo response theo output contract
  -> output encode/serialize đúng context
~~~

**Không nhầm validation với authorization hoặc chống injection ở sink.** Một chuỗi ID hợp lệ vẫn có thể chỉ tới báo cáo tenant khác; một trường `title` hợp lệ vẫn phải được bind vào SQL thay vì nối thành SQL source.

Bài này thuộc chương **“Input và output relationship”** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`, chuyên tìm hiểu injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hay cú pháp thực thi; bao quát SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng parameterization, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Bài tập trung vào **thứ tự các ranh giới input → nghiệp vụ → output**, không coi validation là một bộ lọc thay thế mọi cơ chế bảo vệ khác.

### Mục tiêu học tập

1. Phân biệt parse, input validation, canonicalization, semantic validation, authorization và output encoding.
2. Xác định điểm dữ liệu không đáng tin đi vào business logic và các side effects.
3. Dùng typed schema, allowlist fields, enum, numeric range, resource limits và nested constraints.
4. Xử lý duplicate keys, type confusion, normalization và sai khác giữa các parser.
5. Dùng DTO đã validate thay vì raw request; không fallback sang thao tác quyền rộng.
6. Thiết kế workflow có preconditions và transaction/guarded writes phù hợp với concurrency.
7. Hiểu vì sao SQL parameterization, shell argv, output encoding và prompt/tool guards vẫn bắt buộc.
8. Viết unit/integration tests chứng minh input invalid **không tạo side effects**.

## 2. Kiến trúc: input boundary, business boundary, output boundary

~~~mermaid
flowchart TD
    A["HTTP / Queue / File / Webhook / LLM"] --> B["Untrusted bytes / values"]
    B --> C["Body size, encoding, parser limits"]
    C --> D["Parse và validate schema"]
    D --> E{"Hợp đồng hợp lệ?"}
    E -->|Không| X["Reject có kiểm soát; không side effects"]
    E -->|Có| F["Canonicalize theo field contract"]
    F --> G["Validate domain constraints"]
    G --> H["Trusted actor / authorization"]
    H --> I{"Được quyền?"}
    I -->|Không| X
    I -->|Có| J["Business rules / transaction"]
    J --> K["DB, command, network, file"]
    K --> L["Response DTO / allowed fields"]
    L --> M["Encode / serialize theo sink"]
    M --> N["Client / downstream"]
~~~

Luồng trên mô tả **phụ thuộc logic**, không bắt buộc authentication phải chạy sau body parse. Thực tế, middleware có thể xác thực actor trước khi đọc toàn bộ request để tiết kiệm tài nguyên. Điều bất biến là: **không thực hiện hành động nghiệp vụ có quyền trước khi các kiểm tra cần thiết hoàn thành**.

### 2.1. Hai lớp tin cậy không thể gộp

**Input boundary** xác định ý nghĩa và tính hợp lệ của data. **Output/sink boundary** xác định data đó được đưa vào **ngôn ngữ/cú pháp nào**: SQL, URL, HTML, CSS, shell, XPath, template, CSV hoặc prompt.

Một tiêu đề `O'Brien` là dữ liệu nghiệp vụ hợp lệ; không cần xóa dấu nháy tại input. Nhưng khi lưu, dùng parameterized SQL; khi render, HTML escape theo context; khi export CSV, xét công thức spreadsheet injection theo contract.

### 2.2. Input từng được validate vẫn có thể cần kiểm lại

Một message lưu trong queue có thể do producer cũ gửi. Một comment lấy từ database vẫn là **stored user input** khi đưa ra HTML. Một resource đã được quyền lúc tạo job có thể đổi tenant/state trước khi job chạy. Mỗi consumer cần kiểm các preconditions mà nó phụ thuộc tại **thời điểm sử dụng**.

## 3. Nguồn dữ liệu chưa tin cậy

| Nguồn | Ví dụ | Rủi ro |
| --- | --- | --- |
| HTTP path/query | `?limit=50000`, `/reports/:id` | Type/range, enumeration |
| JSON/form body | Nested object, unknown fields | Mass assignment, operator injection |
| Cookie/header | Locale, correlation ID | Spoofing, log/CRLF injection |
| Database | Nội dung user từng lưu | Second-order injection |
| Webhook | Payment status, resource ID | Signature/replay/schema và object scope |
| Message queue | Job type/version/arguments | Producer drift, poison event |
| File upload | Filename/MIME/content | Parse bombs, traversal, malicious formats |
| External API | URL, price, error body | Contract drift, untrusted text |
| Cache/search index | Serialized state | Stale/corrupted data |
| Plugin config | Handler type/URL | Bypass allowlist |
| AI model output | Proposed tool and arguments | Prompt injection, fabricated authorization |
| CLI/process args | Filename, flags | Option/command injection |

**“Nội bộ” không đồng nghĩa “trusted”**. Nguồn gốc của dữ liệu phải được chứng thực theo protocol; nhưng ngay cả message có chữ ký từ provider cũng cần kiểm schema và liên hệ resource với dữ liệu nội bộ.

## 4. Năm mức kiểm tra: từ bytes đến domain decision

### 4.1. Kích thước và parser budget

Đặt giới hạn trước khi đọc body vào bộ nhớ, giới hạn nested depth, số array elements, độ dài strings, thời gian parse và số fields. Một JSON hợp cú pháp với hàng triệu elements vẫn có thể gây DoS. Không cần dùng một ngưỡng chung cho mọi endpoint: **ngân sách tùy hợp đồng nghiệp vụ**.

### 4.2. Cú pháp

JSON/XML/YAML/Protobuf phải được parse theo định dạng được chấp nhận. Parser lỗi thì **reject**, không thử đoán sang một định dạng khác với quyền rộng hơn.

### 4.3. Schema

Fields có đúng kiểu và required/optional semantics? Unknown fields có bị reject? Nested objects có schema riêng? Operation discriminator có thuộc enum được đăng ký?

### 4.4. Miền giá trị và tương quan fields

`format∈{"pdf","csv"}`, `1≤limit≤100`, `start_at<end_at`, danh sách ID không vượt quota, currency đúng enum, trạng thái hợp workflow.

### 4.5. Authorization và domain invariants

Actor được dùng operation không? Resource có thuộc tenant không? Trạng thái hiện tại còn cho phép cập nhật không? Số dư/inventory có còn đủ ở **thời điểm commit** không? Các checks này có thể nằm trong domain service hoặc DB transaction và thường cần dữ liệu từ database.

**Business validation và business logic không phải hai khối tách biệt tuyệt đối.** Những tiền điều kiện phụ thuộc trạng thái phải được kiểm trong chính luồng nghiệp vụ; mục tiêu “trước” ở đây là **trước side effects trái phép**, không phải “mọi rule phải kiểm được offline trước khi gọi service”.

## 5. Strict schema: allowlist field thay denylist

Một command API chỉ cần:

~~~json
{
  "report_id": "rpt_123",
  "format": "pdf",
  "include_archived": false
}
~~~

Contract:

~~~text
report_id: string, 1..64 characters, exact ID grammar
format: exact enum "pdf" | "csv"
include_archived: optional Boolean, mặc định false
unknown top-level keys: reject
nested arbitrary objects: không hỗ trợ
~~~

Anti-pattern:

~~~javascript
// ANTI-PATTERN: chỉ chặn vài tên nguy hiểm.
delete body.is_admin;
delete body.tenant_id;
await db.exportJob.create({ data: body });
~~~

Cách này có thể bỏ sót fields quyền cao mới xuất hiện. Hướng đúng: **chỉ copy những fields đã định nghĩa** sau validation; `tenant_id` và `actor_id` do trusted backend tạo từ authentication context.

### 5.1. Unknown field khác unknown operation

Một event schema có versioning rõ có thể bỏ qua một số fields mới. Nhưng **unknown action/command type** không được tự biến thành generic handler hoặc default privileged operation.

### 5.2. Không nên silently fix input sai

`format="PDF"`, `format="pdf "` hoặc `format="pfd"` chỉ được normalize/alias nếu contract ghi rõ. Tự trim, lower-case hoặc fuzzy match khắp nơi có thể khiến gateway và backend hiểu khác nhau.

### 5.3. Giới hạn số lượng và độ phức tạp

Các UUID trong một mảng đều có format hợp lệ không có nghĩa một request được phép sửa 100.000 đối tượng. Validate số items, kích thước payload, operation count, uniqueness nếu cần và query cost.

## 6. Canonicalization: xử lý đúng thứ tự

Các giá trị có nhiều biểu diễn:

~~~text
"Admin" vs "admin"
"abc " vs "abc"
URL percent-encoded vs decoded path
Unicode composed vs decomposed text
JSON escaped code point vs original character
~~~

Một field `title` có thể được phép giữ whitespace; một opaque `resource_id` nên so sánh exact; một email/URL có thể cần canonicalization theo hợp đồng riêng. Không “decode/lowercase/trim mọi thứ” như một bước mặc định.

### 6.1. Quy tắc thực hiện

1. Xác định encoding/transport và parser chính.
2. Parse và từ chối cấu trúc mơ hồ theo contract.
3. Canonicalize **chỉ** những fields cần identity normalization.
4. Validate canonical values và giữ đúng instance đã kiểm.
5. Authorization/lookup thực hiện trên cùng canonical representation.
6. Không double-decode dữ liệu sau validation trước khi dùng tại sink.

### 6.2. Double decoding và parser disagreement

Nếu gateway kiểm path trước URL decoding còn backend decode lần nữa, dữ liệu có thể đổi nghĩa sau bước check. Tương tự, duplicate JSON keys có thể khiến một parser giữ first value còn parser khác lấy last value.

~~~json
{
  "format": "pdf",
  "format": "csv"
}
~~~

Đối với command nhạy cảm, nên **reject duplicate keys** hoặc thiết kế parser/canonical representation nhất quán giữa các tầng. Không dùng regex để kiểm raw JSON vì escapes, nested objects và chuỗi literals sẽ gây false results.

### 6.3. Tránh TOCTOU giữa validate và use

Đừng validate một bản data rồi dùng raw input khác, hoặc để mutable object bị sửa sau validate. Với database state, hãy giữ preconditions trong `UPDATE WHERE` hoặc transaction/locking khi cần.

## 7. Type confusion: đúng text chưa chắc đúng type

| Wire value | Kiểu/ý nghĩa | Lỗi thường gặp |
| --- | --- | --- |
| `"false"` | String | `Boolean("false")` thành true |
| `0` | Number | `if (!value)` coi như thiếu |
| `"001"` | String ID | Parse integer mất số 0 đầu |
| `null` | JSON null | Khác field missing |
| `[]` | Array | Bị dùng như object/selector |
| `{}` | Object | Có thể trở thành NoSQL operators |
| `"1e309"` | String | Convert number có thể thành Infinity |
| `true` | Boolean | Python `bool` là subclass của `int` |

**Không dùng coercion tùy tiện khi contract đã quy định kiểu.** Trong JavaScript, `Boolean("false")===true`; trong Python, `isinstance(True, int)` là true. Nếu field phải là số nguyên JSON, dùng exact type/strict validators và range checks phù hợp.

### 7.1. Missing, null và empty không giống nhau

Với PATCH, field vắng mặt có thể nghĩa là **không thay**, `null` nghĩa là **xóa** nếu cho phép, còn `""` là empty string cần policy. Không viết `value || default` khi `0` hay `false` là giá trị hợp lệ.

## 8. Validate xong phải dùng **kết quả đã validate**

Anti-pattern TypeScript:

~~~typescript
const parsed = RequestSchema.safeParse(req.body);
if (!parsed.success) {
  return res.status(422).json({ error: "INVALID_INPUT" });
}

// Sai: service vẫn nhận object raw.
await service.execute(req.body);
~~~

Đúng:

~~~typescript
const parsed = RequestSchema.safeParse(req.body);
if (!parsed.success) {
  return res.status(422).json({ error: "INVALID_INPUT" });
}

await service.execute(parsed.data);
~~~

`parsed.data` được tạo theo schema, trong khi raw body có thể còn unknown fields. Nếu cần tenant/actor, truyền trusted context **riêng**, không merge lại `req.body` sau khi validate.

### 8.1. DTO đã kiểm không được trở thành mutable shared state

Nên chuyển các primitive vào DTO hoặc value object có ownership rõ. Nếu một middleware có thể sửa payload giữa check và use, validation không còn bảo vệ dữ liệu thực sự được đưa tới sink.

### 8.2. Validated DTO không tự thay DB transaction

Domain preconditions dựa trên inventory, balance, ACL hoặc current status vẫn cần kiểm đúng thời điểm ghi, không chỉ lúc parse body.

## 9. Python / Pydantic v2: từ raw JSON đến typed DTO

Ví dụ dùng **Pydantic v2**:

~~~python
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, ValidationError

class ExportRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
    )

    report_id: str = Field(
        min_length=1,
        max_length=64,
        pattern=r"^rpt_[A-Za-z0-9_-]+$",
    )
    format: Literal["pdf", "csv"]
    include_archived: bool = False

def parse_export_request(raw_json: bytes) -> ExportRequest:
    if type(raw_json) is not bytes or not (
        1 <= len(raw_json) <= 4096
    ):
        raise ValueError("INVALID_REQUEST_SIZE")

    try:
        return ExportRequest.model_validate_json(raw_json)
    except ValidationError as exc:
        raise ValueError("INVALID_REQUEST") from exc
~~~

Điểm được kiểm:

- `extra="forbid"` không cho unknown fields.
- `format` là exact enum.
- `include_archived` dùng Boolean theo strict policy.
- `report_id` có format và length.
- Raw bytes có size limit ở ví dụ (production còn cần giới hạn **trước khi đọc stream**).

Pydantic không tự bảo vệ parser resource exhaustion, duplicate-key semantics, authorization hay SQL/HTML sinks. Nếu API cần semantics đối với `null`/missing hoặc schema versions khác, phải định nghĩa/test thêm.

### 9.1. Business service dùng trusted actor

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class Actor:
    user_id: str
    tenant_id: str
    can_export_archived: bool

class Forbidden(Exception):
    pass

def start_export(request: ExportRequest, actor: Actor, repository):
    # Không lấy actor từ request body.
    if request.include_archived and not actor.can_export_archived:
        raise Forbidden()

    report = repository.find_report_for_tenant(
        actor.tenant_id, request.report_id
    )
    if report is None:
        # Không tiết lộ resource thuộc tenant khác hay không.
        raise Forbidden()

    if report.is_archived and not actor.can_export_archived:
        raise Forbidden()

    return repository.create_export_job(
        actor=actor,
        report=report,
        output_format=request.format,
    )
~~~

`repository.*` là interfaces nghiệp vụ giả định; chúng không phải Pydantic API. Trước khi `create_export_job` thực hiện side effect, đã kiểm actor, tenant, trạng thái và quyền.

### 9.2. Fail closed, không fallback sang thao tác rộng

~~~python
# ANTI-PATTERN: validation fail -> tự cấp operation rộng hơn.
try:
    request = parse_export_request(raw)
except ValueError:
    request = ExportRequest(
        report_id="rpt_all",
        format="csv",
        include_archived=True,
    )
~~~

Defaults chỉ được áp khi field **thiếu và contract cho phép**, không phải khi một giá trị sai được cố “sửa” bằng operation quyền cao.

## 10. TypeScript / Zod: runtime schema cho HTTP

TypeScript `as SomeRequest` không validate JSON ở runtime. Ví dụ Zod:

~~~typescript
import { z } from "zod";

const ExportRequestSchema = z.object({
  report_id: z.string().regex(/^rpt_[A-Za-z0-9_-]{1,60}$/),
  format: z.enum(["pdf", "csv"]),
  include_archived: z.boolean().default(false),
}).strict();

type ExportRequest = z.infer<typeof ExportRequestSchema>;

async function handleExport(body: unknown, actor: TrustedActor) {
  const parsed = ExportRequestSchema.safeParse(body);

  if (!parsed.success) {
    return { status: 422, body: { error: "INVALID_REQUEST" } };
  }

  const input: ExportRequest = parsed.data;

  if (input.include_archived && !actor.canExportArchived) {
    return { status: 403, body: { error: "FORBIDDEN" } };
  }

  const job = await startExportService(input, actor);
  return {
    status: 202,
    body: { id: job.id, status: "accepted" },
  };
}
~~~

`TrustedActor` và `startExportService` là types/functions do ứng dụng định nghĩa. Chúng không có sẵn trong Zod. Production service vẫn phải check ownership và resource state trước khi ghi dữ liệu.

### 10.1. Đừng dùng type assertion

~~~typescript
// ANTI-PATTERN: không hề kiểm ở runtime.
const input = req.body as ExportRequest;
await startExportService(input, actor);
~~~

### 10.2. Discriminated union cho nhiều operation

~~~typescript
const JobSchema = z.discriminatedUnion("kind", [
  z.object({
    kind: z.literal("export_report"),
    report_id: z.string().min(1).max(64),
  }).strict(),
  z.object({
    kind: z.literal("resize_image"),
    asset_id: z.string().min(1).max(64),
    width: z.number().int().min(1).max(4096),
  }).strict(),
]);
~~~

Unknown `kind` phải bị reject, không dùng `kind` từ client để dynamic import class/handler chưa đăng ký.

### 10.3. Đừng truyền raw object vào ORM

~~~typescript
// ANTI-PATTERN: người dùng chọn fields được ghi.
await db.exportJobs.create({ data: { ...req.body } });
~~~

Chỉ map những fields được phép từ `parsed.data`; actor/tenant/status server-managed.

## 11. Go: strict JSON decoding trước handler

~~~go
package api

import (
    "bytes"
    "encoding/json"
    "errors"
    "io"
)

type ExportInput struct {
    ReportID        string `json:"report_id"`
    Format          string `json:"format"`
    IncludeArchived bool   `json:"include_archived"`
}

func ParseExport(raw []byte) (ExportInput, error) {
    var input ExportInput

    if len(raw) == 0 || len(raw) > 4096 {
        return input, errors.New("invalid request length")
    }

    dec := json.NewDecoder(bytes.NewReader(raw))
    dec.DisallowUnknownFields()

    if err := dec.Decode(&input); err != nil {
        return input, errors.New("invalid request")
    }

    var trailing any
    if err := dec.Decode(&trailing); err != io.EOF {
        return input, errors.New("trailing JSON data")
    }

    if len(input.ReportID) < 5 || len(input.ReportID) > 64 {
        return input, errors.New("invalid report ID")
    }

    if input.Format != "pdf" && input.Format != "csv" {
        return input, errors.New("unsupported export format")
    }
    return input, nil
}
~~~

**Giới hạn cần hiểu:**

- `DisallowUnknownFields` không phát hiện duplicate JSON keys.
- `encoding/json` có thể match struct fields case-insensitively; exact key spelling cần kiểm thêm nếu contract yêu cầu.
- `bool` field missing có default `false`; để bắt buộc phải có field, dùng pointer/presence check khác.
- `ReportID` mới check length, chưa áp regex đầy đủ.
- Input nên được đọc từ **bounded stream** trước khi tạo `[]byte`.
- Parser không kiểm tenant/owner hoặc authorization.

## 12. Java: Bean Validation cần được kích hoạt thực sự

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record ExportInput(
    @NotBlank
    @Size(max = 64)
    @Pattern(regexp = "^rpt_[A-Za-z0-9_-]+$")
    String reportId,

    @NotNull
    @Pattern(regexp = "^(pdf|csv)$")
    String format,

    @NotNull
    Boolean includeArchived
) {}
~~~

- ObjectMapper/Jackson thực hiện parsing/deserialization; behavior unknown fields/polymorphism cần cấu hình.
- Jakarta Validation kiểm constraints khi **`Validator.validate` hoặc framework integration** chạy.
- Domain service kiểm actor, tenant, current status và quotas.
- DB/sink dùng parameters, constraints và quyền tối thiểu.

Annotations không tự hoạt động với mọi constructor/serializer path. Nested DTO phải dùng cascade validation thích hợp (ví dụ `@Valid`) và schema cho nested fields thay vì `Map<String,Object>` trống policy.

## 13. Quan hệ giữa các trường là một phần validation

~~~json
{
  "start_at": "2026-12-01T00:00:00Z",
  "end_at": "2026-12-15T00:00:00Z",
  "discount_percent": 15
}
~~~

Ngay cả khi `start_at` và `end_at` đều là date hợp lệ, phải check **start trước end**. Hoặc với một export, `include_archived=true` chỉ cho phép nếu role và workflow phù hợp.

### 13.1. Field validation khác domain validation

- Field validator: type, range, enum, length, syntax.
- Cross-field validator: required-if, mutually exclusive, start/end relationship.
- Domain invariant: report thuộc tenant, file đã scan, số dư không âm, transition hợp lệ.

**Một số domain checks là chính business logic.** Không cố ép chúng hoàn tất trước khi truy cập database; thay vào đó, phải kiểm đủ trong transaction/guarded operation để ngăn side effects trái phép.

### 13.2. Ghi đồng thời làm thay đổi kết quả validation

Hai requests cùng thấy tồn kho là 1 rồi cùng đặt mua có thể làm tồn âm nếu check rời rạc. Dùng atomic decrement có condition, row locks/transactions hoặc constraints phù hợp. “Đã validate trước handler” không bảo vệ một invariant bị race.

## 14. SQL: input hợp lệ vẫn phải dùng parameterized query

~~~python
# ANTI-PATTERN: ID có regex nhưng SQL vẫn được xây bằng nối string.
sql = "SELECT * FROM reports WHERE id = '" + report_id + "'"
cursor.execute(sql)
~~~

Nên:

~~~python
cursor.execute(
    """
    SELECT id, tenant_id, title
    FROM reports
    WHERE id = %s
      AND tenant_id = %s
    """,
    (validated.report_id, actor.tenant_id),
)
~~~

Parameter binding giữ **data values** tách khỏi SQL syntax. Nó không thay row/column authorization. Những cấu trúc không bind được như table/column/direction phải dùng mapping từ enum → trusted SQL fragments.

### 14.1. Không biến validated input thành raw SQL identifier

Một trường `sort_field="created_at"` có thể hợp lệ nhưng không được trực tiếp concatenate nếu business chỉ cho một số tên cột. Dùng allowlist field mapping và query builder/identifier quoting theo driver.

### 14.2. Database constraints vẫn cần

Unique, foreign key, check constraints, transaction và version guards bảo vệ domain invariants khi nhiều writers cùng thao tác.

## 15. NoSQL: tránh đưa object input thành query operator

Anti-pattern:

~~~javascript
const user = await db.collection("users").findOne({
  username: req.body.username,
});
~~~

Nếu `username` là object mang keys có ý nghĩa là operator theo database/driver, query semantics có thể bị thay đổi.

Hướng đúng:

~~~javascript
function parseUsername(raw) {
  if (typeof raw !== "string" ||
      !/^[A-Za-z0-9_]{3,32}$/.test(raw)) {
    throw new Error("INVALID_USERNAME");
  }
  return raw;
}

const username = parseUsername(req.body?.username);
const user = await db.collection("users").findOne({
  username: { $eq: username },
});
~~~

`$eq` là operator literal do code chọn. Dữ liệu chỉ là scalar đã validate. Driver/schema/database vẫn cần được cấu hình đúng và filter phải được scope theo quyền/tenant.

Nếu sản phẩm cho phép dynamic filters, phải xây **typed filter DSL** với field/operator allowlist, depth/cost bounds, không nhận arbitrary query object.

## 16. OS command: validation không thay argv và OS permissions

~~~python
# ANTI-PATTERN: format/path đi vào shell source.
os.system("archive-tool " + archive_format + " " + file_path)
~~~

Tốt hơn, nhận enum operation và gọi trực tiếp bằng argv:

~~~python
import subprocess

ALLOWED_FORMATS = {
    "zip": ["--format=zip"],
    "tar": ["--format=tar"],
}

def archive_file(fmt: str, trusted_path: str):
    if type(fmt) is not str or fmt not in ALLOWED_FORMATS:
        raise ValueError("INVALID_FORMAT")

    # Đây chỉ là command interface giả định.
    subprocess.run(
        [
            "/usr/local/bin/archive-tool",
            *ALLOWED_FORMATS[fmt],
            "--",
            trusted_path,
        ],
        shell=False,
        check=True,
        timeout=30,
    )
~~~

Công cụ `archive-tool` và flags trong ví dụ là **giả định**; production cần xác minh binary hỗ trợ `--`, flag syntax, option injection rules, resource/time limits và OS identity ít quyền.

### 16.1. File path cũng cần validate và resolve đúng

Đừng cho arbitrary absolute path khi client chỉ cần asset ID. Backend resolve asset ID thành server-managed file qua authorized directory, xử lý traversal/symlink/TOCTOU bằng APIs phù hợp và không tin rằng `normalize(path)` tự bảo đảm authorization.

## 17. Validation không thay contextual output encoding

Sau khi business logic lưu một title có dấu nháy hoặc ký tự HTML, nơi hiển thị quyết định cách output:

| Sink | Cách dùng an toàn |
| --- | --- |
| SQL | Prepared/parameterized query |
| NoSQL | Typed query structure, operators fixed |
| OS process | Direct API/argv, no shell |
| HTML text | Template autoescape đúng HTML text hoặc DOM `textContent` |
| HTML attribute | Attribute contextual encoding và quoted attributes |
| JavaScript string/source | Tránh dynamic source, dùng JSON/data bindings |
| CSS | Property/identifier/string context-specific encoders; value allowlist |
| URL | Scheme/origin/route policy, URL component encoding |
| Log | Structured logging + encoding/length bounds |
| CSV/spreadsheet | Cell serialization + formula injection policy |
| Templates | Trusted template source, untrusted data chỉ làm variables |
| Prompt/LLM tool | Untrusted text không thành instruction; typed tool schema + auth |

Ví dụ DOM:

~~~javascript
// ANTI-PATTERN: input trong HTML source.
node.innerHTML = validatedTitle;

// An toàn hơn khi chỉ hiển thị text.
node.textContent = validatedTitle;
~~~

`validatedTitle` có thể chứa `<` hoặc `"` hợp lệ; điều này không biến nó thành HTML markup nếu dùng `textContent`. Khi nội dung thật sự là rich HTML, cần HTML sanitizer policy phù hợp, không chỉ string encoding.


### 17.1. Không lưu “HTML-escaped” làm business identity

Nếu lưu `&lt;` thay cho ký tự `<` như dữ liệu gốc, khi xuất JSON, email hoặc search có thể bị double encoding/sai semantics. Giữ business value, encode **tại sink** theo context.

### 17.2. Input và output có thể có contract khác nhau

Input `price` có thể được parse thành decimal/integer minor units; output JSON không cần được escape HTML, nhưng khi đặt cùng giá vào HTML attribute hoặc CSV cell cần cơ chế riêng. Không có khái niệm “safe string” phổ quát.

## 18. LDAP, XPath và template: input valid không được trở thành truy vấn tự do

Một số ứng dụng không dùng SQL nhưng vẫn tạo expressions hoặc queries từ dữ liệu user. Kiểm schema sớm giúp giảm những kiểu input sai, nhưng **việc tách dữ liệu khỏi cú pháp ở sink** vẫn là bắt buộc.

### 18.1. LDAP filter

Anti-pattern:

~~~text
filter = "(uid=" + username + ")"
~~~

Nếu `username` được ghép trực tiếp, các ký tự như `*`, `(`, `)` và backslash có ý nghĩa trong LDAP filter syntax. Nếu nghiệp vụ chấp nhận username chỉ gồm chữ/số và underscore, có thể validate exact grammar; nhưng khi cần giữ giá trị chứa ký tự LDAP đặc biệt thì phải **escape theo LDAP filter value rules** tương ứng. Distinguished Name context có escaping **khác** filter context.

Không dùng HTML escaping để phòng LDAP injection.

### 18.2. XPath expression

Anti-pattern:

~~~text
xpath = "//user[name='" + username + "']"
~~~

Dấu nháy trong username có thể làm thay đổi XPath expression. Ưu tiên **variable binding** của XPath engine nếu API hỗ trợ; nếu không có, dùng một function serialize XPath literal đúng grammar và tuyệt đối không cho user chọn nguyên XPath expression. XPath literal escaping **không giống SQL parameterization hay HTML escaping**.

### 18.3. Template source

Một template engine nhận:

~~~text
"Xin chào, " + userName
~~~

như data string có thể an toàn nếu userName chỉ được truyền làm **variable** và output được autoescape theo sink. Nhưng nếu `userName` được đặt vào **template source** và template được compile/render với quyền ứng dụng, nó có thể dẫn đến template injection. Input validation cho `userName` chưa tự làm một **untrusted template source** an toàn.

Hướng đúng: template source từ code/trusted deployment, dữ liệu ngoài chỉ đi vào variable bindings và encode theo context của HTML/URL/CSS/text output.

## 19. GraphQL: schema là lớp đầu, resolver vẫn phải kiểm quyền

GraphQL engine có type system và validation cho document/variables, nhưng một mutation hợp lệ về schema vẫn có thể nhắm tới resource sai tenant.

~~~graphql
mutation ExportReport($input: ExportInput!) {
  exportReport(input: $input) {
    jobId
    status
  }
}
~~~

Khi resolver nhận `input`:

1. GraphQL parser kiểm document syntax.
2. Schema validator kiểm field, arguments và GraphQL input types.
3. Resolver/domain layer kiểm **field-level business constraints**, operation role và tenant ownership.
4. Queue/DB writes qua typed APIs với query scope và transaction.
5. GraphQL error/result được mask/serialize theo client policy.

### 19.1. GraphQL schema không chặn mọi NoSQL/SQL injection

Một argument `filter: JSON` hoặc arbitrary scalar có thể nhận nested object tuỳ ý. Nếu resolver chuyển raw filter sang Mongo/SQL builder thì GraphQL type system ở lớp ngoài không bảo vệ operator grammar. Dùng typed input objects, field/operator allowlists và sink APIs.

### 19.2. Query complexity phải kiểm trước execution

Ngay cả query hợp schema vẫn có thể chứa nhiều aliases/nested fields gây tài nguyên lớn. Áp query depth/complexity budget, input collection limits, pagination max, rate limits và resolver timeouts trước khi tạo side effects hoặc truy cập dữ liệu tốn kém.

### 19.3. Error masking khác validation

Validation error không nên lộ stack, DB query, private schema metadata hoặc resource existence ngoài policy. Nhưng **mask errors không sửa được business logic** nếu resolver đã trả dữ liệu trái quyền hoặc dùng unsafe query.

## 20. Webhook: chữ ký đúng chưa đủ cho dữ liệu đúng nghiệp vụ

Một payment provider gửi:

~~~json
{
  "event_id": "evt_123",
  "kind": "payment_succeeded",
  "external_payment_id": "pay_456",
  "amount_minor": 19900,
  "currency": "VND",
  "tenant_id": "tenant_claimed"
}
~~~

Luồng xử lý:

1. Giới hạn raw payload bytes, Content-Type và timeout.
2. Xác minh signature **trên đúng raw bytes theo provider contract**, trước khi bất kỳ canonicalization nào làm thay đổi bytes được ký.
3. Kiểm timestamp/replay window và deduplicate provider event ID theo hợp đồng.
4. Parse payload bằng safe parser/schema đúng phiên bản.
5. Reject unknown event type, sai currency/amount type và missing fields.
6. Resolve `external_payment_id` qua **mapping nội bộ** đến order và tenant.
7. Đối chiếu amount/currency/state với order, không lấy tenant claim raw làm authority.
8. Dùng transaction + guarded update để chuyển trạng thái.
9. Ack/retry/DLQ theo provider contract, audit kết quả.

### 20.1. Vì sao không tin `tenant_id` trong body?

Signature hợp lệ có thể chứng minh payload từ provider, nhưng không nhất thiết chứng minh provider được quyền chọn mọi tenant/resource mà application sở hữu. Tenant cần được xác định từ **internal payment/order mapping** và scope của integration.

### 20.2. Signature verification và JSON validation có thứ tự riêng

Một số webhook protocols yêu cầu HMAC trên raw exact bytes. Nếu parse/serialize JSON trước khi verify, chữ ký có thể sai hoặc bị ảnh hưởng canonicalization. Điều đó không mâu thuẫn nguyên tắc “validate trước business logic”: **signature verification là một precondition riêng trước domain processing**, sau đó mới parse/validate business DTO.

### 20.3. Duplicates không được tạo double side effects

Một event cùng ID có thể được deliver nhiều lần hợp lệ. Dùng idempotency key/unique constraint, state guard hoặc transactional processing; một `kind` hợp lệ không thay khả năng chống replay.

## 21. Queue consumer: validate lại ở nơi thực thi

Hệ thống có HTTP API phát event và worker queue xử lý sau:

~~~json
{
  "schema_version": 1,
  "kind": "export_report",
  "payload": {
    "report_id": "rpt_123",
    "format": "pdf"
  }
}
~~~

Không nên giả định producer đã validate, rồi worker unmarshal vào generic type hoặc dynamic-load handler theo `kind`.

### 21.1. Consumer pipeline an toàn

~~~mermaid
flowchart TD
    A["Queue message"] --> B["Bounded bytes / schema version"]
    B --> C["Decode envelope"]
    C --> D{"Known kind?"}
    D -->|Không| X["Quarantine / DLQ"]
    D -->|Có| E["Validate specific payload"]
    E --> F{"Hợp lệ?"}
    F -->|Không| X
    F -->|Có| G["Verify actor/tenant/resource policy"]
    G --> H["Static handler registry"]
    H --> I["Guarded DB/file/network effects"]
    I --> J["Ack / record completion"]
~~~

### 21.2. Unknown type khác transient error

Một `kind` không được hỗ trợ là lỗi hợp đồng/version, thường không biến mất chỉ bằng retry ngay lập tức. Một DB timeout có thể là lỗi transient. Cần phân loại để tránh **poison message loop**.

### 21.3. Không khôi phục arbitrary runtime objects

Không deserialize pickle, Java native object graphs, unsafe YAML tags hoặc class names từ queue chưa tin cậy rồi kiểm kiểu sau khi object đã dựng. Với unsafe object serialization, side effects có thể xuất hiện **ngay trong deserialization**. Ưu tiên data formats và exact DTO unions.

### 21.4. Worker còn phải kiểm trạng thái tại thời điểm chạy

Một export job có thể được duyệt lúc tạo nhưng resource đổi quyền hoặc bị xóa trước khi worker chạy. Tùy policy, worker phải revalidate tenant, object existence, permission, retention hoặc snapshot authorization, không chỉ tin claims được serialize.

## 22. File upload: metadata không thay kiểm bytes thật

Một upload có thể gửi:

~~~text
filename = "report.pdf"
Content-Type = application/pdf
bytes = ...
~~~

Cả filename và Content-Type thường đều có thể do client điều khiển. Không dùng chỉ extension hoặc MIME claim để quyết định nội dung file an toàn.

### 22.1. Upload pipeline

1. Đặt max bytes/streaming limit và quota theo actor.
2. Authenticate upload permission và xác định tenant.
3. Nhận file vào temporary/private storage bằng atomic/exclusive APIs.
4. Kiểm format qua parser/signature phù hợp, không chỉ đuôi tên file.
5. Giới hạn archive expansion, nested depth và parser CPU/memory.
6. Chạy scanner/validation phù hợp threat model.
7. Tạo server-managed asset ID, không dùng client filename làm storage path.
8. Chỉ publish/move sau khi đạt checks cần thiết.
9. Dọn dẹp temp storage và audit reject/success.
10. Khi download/render, kiểm quyền và output Content-Type/headers.

### 22.2. Parser nặng phải chạy trước hay sau business logic?

Một số file cần được lưu tạm và scan, đó là **side effect kỹ thuật có kiểm soát** để hoàn thành validation, không phải business operation cuối. Ranh giới cần thiết kế là: **không publish, import record, chạy macro hoặc cấp quyền tải file trước khi validation/scan đạt**. Dùng quarantine storage và cleanup thay vì giả định “không được tạo bất kỳ file tạm nào”.

### 22.3. Không để archive entries tự chọn path

ZIP/tar có entry names có thể chứa traversal hoặc absolute paths. Extraction cần root scope/handle-based controls, giới hạn tổng dung lượng và chống symlink/hardlink khi cần. Kiểm một tên file ngoài rồi tin mọi entry bên trong là không đủ.

## 23. Prompt injection: đầu ra mô hình phải được validate như input ngoài

Một hệ thống hỏi mô hình AI đề xuất hành động:

~~~json
{
  "kind": "export_report",
  "arguments": {
    "report_id": "rpt_123",
    "format": "pdf"
  }
}
~~~

Một đoạn tài liệu bên ngoài có thể cố đánh lừa mô hình để trả `kind="delete_all"` hoặc tham số tenant khác. **LLM output không phải authorization token** và không trở thành trusted command chỉ vì JSON parse hợp lệ.

### 23.1. Tách instruction trust và data trust

- System/developer tools policy do ứng dụng kiểm soát.
- Tài liệu, email, web pages, search snippets, model-generated text là **untrusted content**.
- Tool command phải được chọn trong **server-owned allowlist**.
- Arguments phải qua typed validation và actor/tenant authorization.
- Với hành động nhạy cảm, có thể yêu cầu human approval trước side effects.
- Rate/quantity/time bounds và audit riêng cho tool calls.

### 23.2. Schema validation không chứng minh ý định đúng

Một `report_id` đúng pattern nhưng thuộc tenant khác vẫn không được xuất. Một `kind="delete_record"` có trong allowlist chưa đủ: user hiện tại có quyền delete record ấy không, có cần xác nhận hành động không?

### 23.3. Không cho model tự định nghĩa tool schema

Nếu application nhận một JSON object từ mô hình rồi dynamic import module/class theo `kind`, typed tool boundary bị phá. Registry/handler definitions phải từ **trusted code/deployment**, không từ prompt hay retrieved documents.

## 24. Đặt validation đúng chỗ trong codebase

Có thể phân chia trách nhiệm:

| Layer | Trách nhiệm |
| --- | --- |
| Transport/gateway | Body limits, Content-Type, protocol/authentication gates |
| Parser/DTO | Types, required fields, unknown fields, enum, syntax |
| Domain service | Cross-field/domain invariants, workflow, authorization |
| Repository/DB | Scoped queries, parameter binding, constraints, transactions |
| External adapters | URL/argv/path/templating safety, timeouts, network policy |
| Output layer | Response DTO/field allowlist, contextual encoding, error masking |

### 24.1. Vì sao không chỉ validate ở frontend?

Client-side validation rất hữu ích cho UX, nhưng attacker có thể gửi HTTP trực tiếp, sửa browser state hoặc gọi API từ script khác. **Backend phải tự enforce** input contract và quyền.

### 24.2. Vì sao không copy/paste validation ở mọi handler?

Một schema/DTO được tái sử dụng giúp tránh lệch rules, nhưng không nên biến thành một “siêu validator” quá rộng cho mọi operation. Ví dụ update title, approve và delete có **allowed fields/permissions khác nhau**; dùng schema riêng hoặc composition rõ.

### 24.3. “Internal service” cũng cần invariants

Một domain function được gọi từ HTTP, CLI, queue hoặc job scheduler phải có contract rõ. Có thể truyền một typed value object do adapter dựng, nhưng những invariants về quyền/state và side effects vẫn cần bảo vệ ở service hoặc DB, không chỉ ở HTTP middleware.

## 25. Error handling: invalid input phải thất bại có kiểm soát

Một phản hồi HTTP ví dụ:

~~~json
{
  "error": "INVALID_REQUEST",
  "request_id": "req_123"
}
~~~

Mã `400` hoặc `422` tùy API contract; không có một mapping bắt buộc duy nhất cho mọi hệ thống. Quan trọng là:

- Không tạo job/ghi DB/gửi email trước khi trả invalid input.
- Không trả raw stack trace, SQL text, file path, parser internals hoặc secrets.
- Không đưa entire invalid payload vào log/metric label.
- Không coi schema fail như transient error cần retry vô hạn.
- Có correlation ID giúp tra cứu log đã redacted.
- Nếu resource không thuộc tenant, tránh message tiết lộ existence trái policy.

### 25.1. Lỗi parsing khác lỗi business

| Lỗi | Public classification ví dụ | Tác dụng phụ |
| --- | --- | --- |
| JSON sai cú pháp | `INVALID_JSON` | Không business write |
| Sai schema/enum | `INVALID_REQUEST` | Không business write |
| Không có phiên | `UNAUTHENTICATED` | Không privileged write |
| Không có quyền | `FORBIDDEN` hoặc `NOT_FOUND` theo privacy policy | Không privileged write |
| Stale version | `CONFLICT` | Không overwrite |
| DB timeout sau commit | `UNKNOWN_OUTCOME` hoặc generic theo contract | Cần idempotency/reconciliation |
| Parser quá tải | `REQUEST_TOO_LARGE` hoặc resource limit | Không publish, bounded cleanup |

### 25.2. Log invalid data như dữ liệu

Untrusted values có thể chứa CR/LF, control characters và Unicode lạ. Dùng structured logging, giới hạn chiều dài, redact PII/secrets; không nối `error.message` hoặc raw body vào plaintext log.

### 25.3. HTTP error không tự chứng minh không có side effects

Một handler có thể tạo job rồi fail khi build response. Unit/integration tests phải kiểm **state/side effects**, không chỉ status code. Với distributed operations, dùng idempotency/outbox để tránh duplicate khi client retry.

## 26. Transactions và time-of-check/time-of-use

Một luồng sai:

~~~text
SELECT available_stock FROM inventory WHERE sku = ?
  -> thấy còn 1
validate quantity=1
INSERT order
UPDATE inventory SET available_stock = available_stock - 1
~~~

Hai requests có thể cùng thấy còn 1, rồi cả hai đều trừ. Kiểm tra trước handler đúng nhưng **không đủ bảo vệ invariant dưới concurrency**.

### 26.1. Guarded write

Ví dụ PostgreSQL:

~~~sql
UPDATE inventory
SET available_stock = available_stock - $1
WHERE sku = $2
  AND tenant_id = $3
  AND available_stock >= $1
RETURNING available_stock;
~~~

`$1` là số lượng dương đã validate; `$2` SKU; `$3` tenant trusted. Nếu 0 rows, không tạo đơn hàng đã hoàn tất. Bao bọc các bước cần atomicity trong transaction, có constraints và idempotency theo workflow.

### 26.2. Input validation và database constraint bổ sung cho nhau

Schema kiểm quantity là positive integer và dưới giới hạn mỗi order. Database guard kiểm tồn kho **tại thời điểm ghi**. Một lớp không thay lớp còn lại.

### 26.3. Version guard bảo vệ lost update

Với tài liệu:

~~~sql
UPDATE documents
SET title = $1,
    version = version + 1
WHERE id = $2
  AND tenant_id = $3
  AND version = $4
RETURNING id, version;
~~~

`version` từ client là concurrency token, không phải quyền. Vẫn cần tenant/owner/role policy. Không tự fallback sang update thiếu version khi 0 rows.

## 27. Business validation cho thao tác ghi khác thao tác đọc

### 27.1. Read scope

Một request tìm kiếm có valid `limit=20` nhưng filter vẫn cần scope tenant, quyền trên fields và query budget. Không phải mọi field được phép query đều được phép xem kết quả có nội dung bí mật.

### 27.2. Write scope

Một PATCH có valid `title` nhưng vẫn có thể sửa row của tenant khác hoặc đổi trạng thái không được phép. Cần field allowlist, row/owner predicate, state guard, transaction và affected-row check.

### 27.3. Side effects gián tiếp

Một update đúng một row có thể kích hoạt trigger/outbox gửi email hoặc webhook. Kiểm input và quyền phải tính đến **hậu quả nghiệp vụ**, không chỉ target table.

### 27.4. Không dùng validation để bỏ qua authorizer

Một `tenant_id` format đúng không phải trusted tenant context. Giá trị actor/tenant đến từ session/token được verify và membership checks; không tự lấy từ request body rồi thêm vào SQL `WHERE`.

## 28. Versioning và hợp đồng giữa producer/consumer

API/even schema phát triển theo thời gian:

~~~json
{
  "schema_version": 2,
  "kind": "export_report",
  "payload": {
    "report_id": "rpt_123",
    "format": "pdf",
    "compress": true
  }
}
~~~

Một consumer chỉ biết v1 không được tự giả định `compress` hoặc new `kind` có thể được xử lý giống v1. Cần quy tắc version compatibility:

- Tập `(schema_version, kind)` được hỗ trợ rõ.
- Unknown kind/version được reject hoặc chuyển DLQ/quarantine theo contract.
- Nếu forward compatibility cho unknown fields, chỉ áp với fields không thay đổi security semantics.
- Alias/deprecated fields được ánh xạ explicit, không fuzzy match.
- Contract tests producer v1/v2 ↔ consumer v1/v2.
- Migration và rollback không tạo fallback handler quyền cao.

### 28.1. Internal DB rows cũng có version

Schema migration có thể để lại dữ liệu cũ. Consumer cần đọc theo schema version/compatibility logic, không dùng raw object từ DB như fully trusted DTO cho mọi operation.

### 28.2. Validation không nên mất thông tin lỗi cần thiết

Nếu version không hỗ trợ, trả mã lỗi ổn định và correlation ID; tránh giả thành success hoặc tự bỏ message quan trọng. Với queue, có DLQ/reprocess strategy và retention/quyền phù hợp.

## 29. Canonical output và response data minimization

Một input hợp lệ có thể tạo một domain object nhiều fields:

~~~json
{
  "id": "job_123",
  "tenant_id": "tenant_abc",
  "requested_by": "user_456",
  "secret_storage_path": "/internal/private/job_123",
  "status": "accepted"
}
~~~

Không nên trả toàn bộ domain object chỉ vì input đã validate. **Output contract** phải chọn fields được phép:

~~~json
{
  "id": "job_123",
  "status": "accepted"
}
~~~

### 29.1. Validation trước business, output mapping sau business

- **Input DTO:** những fields user được phép yêu cầu.
- **Domain model:** state/relations/privileged metadata.
- **Response DTO:** những fields caller được phép nhìn.

Không spread ORM objects vào JSON response hoặc log. Một database row có thể chứa password hashes, tokens, private file paths hoặc tenant metadata.

### 29.2. Encode đúng sink phía client

Nếu client hiển thị `job.description` trong HTML, dùng text binding; nếu render trong URL component, dùng URL encoding; nếu export CSV, kiểm formula injection. JSON serialization không tự làm một value an toàn khi nó được chèn tiếp vào HTML/SQL/CSS ở client khác.

## 30. Resource controls trước và trong business execution

Ngay cả valid input cũng có thể gây quá tải:

| Giai đoạn | Giới hạn ví dụ |
| --- | --- |
| Request ingress | Max body bytes, timeout |
| Parser | Depth/keys/array length |
| Validation | String length, regex cost |
| Business | Max items/operations per request |
| DB | Query timeout, index, row count/batch size |
| File | Upload size, archive expansion |
| OS command | Timeout, process privileges |
| Network | Egress allowlist, connection timeout |
| Queue | Concurrency, retry budget, DLQ |
| Output | Response size, stream cancellation |

### 30.1. Regex validation có thể là nguồn ReDoS

Một input validator dùng regex backtracking phức tạp trên chuỗi dài có thể tiêu thụ CPU trước khi request được reject. Chọn regex đơn giản, đặt length bounds trước, cân nhắc parser/engine có thời gian dự đoán được.

### 30.2. Validation quá sâu không tự an toàn

Recursive schema trên deeply nested data vẫn có thể hết stack/CPU nếu parser không giới hạn. Quản lý tổng ngân sách tài nguyên, không chỉ từng field.

### 30.3. Valid request nhưng không được chạy vô hạn

Một export report hợp lệ có thể rất tốn tài nguyên. Cần quota, job priority, progress/timeouts và cancellation policy. Validity không đồng nghĩa cost-free.


## 31. Case study: nền tảng xuất báo cáo nhiều tenant

Một nền tảng SaaS cho người dùng của tenant A và B yêu cầu xuất báo cáo. Đường đi thực tế gồm **HTTP API → database → queue → worker → object storage → download endpoint**.

### 31.1. Thiết kế ban đầu có vấn đề

~~~javascript
// ANTI-PATTERN: không validate trước khi tạo job.
app.post("/export", async (req, res) => {
  const job = await db.exportJobs.create({
    data: { ...req.body },
  });

  await queue.publish({
    kind: req.body.kind,
    payload: req.body,
  });

  res.json(job);
});
~~~

Các lỗ hổng hoặc giả định thiếu an toàn:

1. Unknown properties từ body có thể trở thành các cột ORM cho phép ghi.
2. `kind` do client tự chọn, có thể bị worker dùng để dynamic dispatch.
3. `format` hoặc `include_archived` có thể sai type.
4. `tenant_id`/`requested_by` lấy từ body thay vì actor context.
5. Không có check báo cáo thuộc tenant hoặc quyền export archived.
6. Database job được tạo **trước mọi validation/authorization**.
7. Queue nhận raw body với nested fields không kiểm.
8. Một lỗi publish queue có thể để job tồn tại nhưng client thấy lỗi.
9. Response trả toàn bộ ORM object có thể lộ internal fields.
10. Worker có thể dùng raw file path/URL hoặc shell command.

### 31.2. API contract thiết kế lại

Client gửi đúng dữ liệu:

~~~json
{
  "report_id": "rpt_123",
  "format": "pdf",
  "include_archived": false
}
~~~

Backend xác thực actor, lấy `tenant_id` từ trusted session/token đã verify, rồi chuyển sang DTO đã validate. Schema từ chối unknown fields và chỉ cho enum `pdf`/`csv`.

### 31.3. Luồng an toàn

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["Auth actor + bounded JSON parse"]
    B --> C["Strict ExportRequest DTO"]
    C --> D["Permission + report tenant scope"]
    D --> E["Domain constraints + quota"]
    E --> F["Transaction: create job + outbox event"]
    F --> G["Queue transport"]
    G --> H["Worker: revalidate envelope/type"]
    H --> I["Recheck resource policy/state"]
    I --> J["Fixed export handler + resource limits"]
    J --> K["Server-managed artifact ID"]
    K --> L["Download endpoint rechecks authorization"]
    M["Raw tenant/path/handler supplied by client"] -. "Không sử dụng" .-> H
~~~

### 31.4. Chú ý transaction và outbox

Để tránh trạng thái “DB tạo job nhưng queue publish thất bại”, có thể ghi **job row + transactional outbox event** trong một DB transaction, rồi publisher riêng gửi event theo idempotency policy. Worker vẫn phải handle duplicate delivery và job retries.

### 31.5. Worker boundary

Queue message chỉ chứa những fields cần thiết, như:

~~~json
{
  "schema_version": 1,
  "kind": "export_report",
  "job_id": "job_123"
}
~~~

Worker lấy job bằng server-managed ID, xác minh version/kind, tenant, trạng thái job và quyền tương ứng theo policy. Nó không nhận raw arbitrary module/class/file path do client chỉ định.

### 31.6. Download boundary

Download link hoặc artifact ID không phải quyền vĩnh viễn. Endpoint lấy artifact theo server-managed ID, kiểm actor/tenant và hạn sử dụng, tránh trả raw filesystem path. Nếu dùng signed URLs, cấu hình scope, TTL và content type an toàn theo threat model.

### 31.7. Tiêu chí chấp nhận

- Invalid JSON, unknown field/format hoặc sai type không tạo job/outbox.
- Tenant A không thể tạo export cho báo cáo tenant B.
- Actor thường không thể tự bật quyền export archived.
- Client không được chọn internal worker class, shell flags hoặc storage path.
- Queue consumer từ chối unknown type/version, không execute fallback.
- Retry tạo cùng job theo idempotency semantics, không duplicate side effects ngoài contract.
- Client chỉ nhận `id`/`status`, không nhận private storage metadata.
- Download có authorization độc lập với create.
- Log có request/job correlation, không chứa secrets hoặc raw payload nguy hiểm.
- Có giới hạn kích thước, số exports đồng thời, thời gian và output bytes.

## 32. Unit test: invalid input không gọi business service

Kiểm tra “đã reject” thôi chưa đủ. Phải chứng minh **không có side effect hoặc privileged method nào được gọi** khi schema không hợp lệ.

Một ví dụ Python với `pytest` và model ở mục 9:

~~~python
import json
import pytest

def test_valid_request_is_parsed():
    raw = json.dumps({
        "report_id": "rpt_123",
        "format": "pdf",
        "include_archived": False,
    }).encode("utf-8")

    request = parse_export_request(raw)

    assert request.report_id == "rpt_123"
    assert request.format == "pdf"
    assert request.include_archived is False

@pytest.mark.parametrize(
    "invalid",
    [
        {"report_id": "rpt_123", "format": "shell"},
        {"report_id": "rpt_123", "format": "pdf",
         "include_archived": "false"},
        {"report_id": {"$ne": None}, "format": "pdf"},
        {"report_id": "rpt_123", "format": "pdf",
         "tenant_id": "another-tenant"},
        {"report_id": "rpt_123", "format": "pdf",
         "unexpected": True},
    ],
)
def test_invalid_input_rejected(invalid):
    with pytest.raises(ValueError):
        parse_export_request(
            json.dumps(invalid).encode("utf-8")
        )

def test_validation_failure_does_not_call_service():
    calls = []

    def fake_service(dto):
        calls.append(dto)

    def boundary(raw, service):
        request = parse_export_request(raw)
        return service(request)

    invalid_raw = b'{"report_id":"rpt_123","format":"unknown"}'
    with pytest.raises(ValueError):
        boundary(invalid_raw, fake_service)

    assert calls == []
~~~

Các tests giả định đã import `parse_export_request` và model Pydantic ở mục 9; chúng minh họa code review, **không phải tests đã được chạy trong bước tạo tài liệu**.

### 32.1. Test semantic validation và authorization

Một input đúng schema nhưng actor không được quyền export archived cũng phải **không tạo job**:

~~~python
def test_no_export_when_actor_cannot_export_archived():
    class FakeRepo:
        def __init__(self):
            self.created = []

        def find_report_for_tenant(self, tenant_id, report_id):
            raise AssertionError("Should reject before lookup")

        def create_export_job(self, **kwargs):
            self.created.append(kwargs)

    repo = FakeRepo()
    request = ExportRequest(
        report_id="rpt_123",
        format="pdf",
        include_archived=True,
    )
    actor = Actor(
        user_id="user_a",
        tenant_id="tenant_a",
        can_export_archived=False,
    )

    with pytest.raises(Forbidden):
        start_export(request, actor, repo)

    assert repo.created == []
~~~

### 32.2. Test SQL metacharacters như dữ liệu

Khi field cho phép dấu nháy, hãy xác minh driver parameterization giữ nguyên giá trị literal và không tạo câu SQL khác. Dùng database test cô lập; **không biến regex denylist thành cơ chế chống SQL injection**.

### 32.3. Test invalid type bên trong nested object

Một field top-level hợp lệ nhưng nested `filters` chứa operator object không có schema phải bị reject. Nếu dùng Pydantic/Zod nested models, test cả unknown nested fields và wrong types.

## 33. Integration test: xác minh trạng thái và side effects

Với endpoint tạo export, test qua HTTP entrypoint thật, database test và queue/outbox adapter giả:

| Input / trạng thái | HTTP response theo contract | DB/outbox/job kỳ vọng |
| --- | --- | --- |
| JSON sai cú pháp | Invalid request | Không tạo |
| Body quá lớn | Limit error | Không tạo |
| Missing `report_id` | Invalid request | Không tạo |
| `format="exe"` | Invalid request | Không tạo |
| `include_archived="false"` | Invalid request | Không tạo |
| `report_id` là object `{$ne:...}` | Invalid request | Không tạo |
| Unknown `tenant_id` trong body | Invalid request | Không tạo |
| Duplicate JSON keys | Reject nếu strict canonical policy | Không tạo |
| Actor chưa đăng nhập | Authentication error | Không tạo |
| Actor tenant A, report tenant B | Not found/forbidden theo policy | Không tạo |
| Actor thiếu role export | Forbidden | Không tạo |
| Report archived, actor không có quyền | Forbidden | Không tạo |
| Valid input, report thuộc tenant | Accepted | Đúng một job/outbox |
| Hai requests cùng idempotency key | Contract-defined | Không tạo trùng ngoài policy |
| Queue consumer gặp unknown kind | Quarantine/DLQ | Không chạy handler |
| Worker resource đã bị xóa | Controlled failure | Không xuất file trái policy |
| Download ID thuộc tenant khác | Forbidden/not found | Không trả artifact |
| Runtime exception | Generic public error | Logs redacted, trạng thái theo transaction |
| Output title có `<script>` text | JSON hợp lệ | HTML consumer không execute markup |

### 33.1. Không chỉ assert status code

Một handler có thể trả `422` sau khi đã INSERT một job do validation chạy quá muộn. Integration test nên so sánh **DB state, audit/outbox rows, file artifacts và external requests** trước/sau.

### 33.2. Test quyền với nhiều actor

Ít nhất nên có actor A của tenant A, actor B của tenant B và một actor cùng tenant nhưng thiếu role. Test schema đúng + resource sai tenant, không chỉ unknown field cases.

### 33.3. Test retry và concurrency

Kiểm tra stale version, duplicate webhook, idempotent export, transaction rollback và cleanup sau timeout. Input validation tốt nhưng service có race vẫn có thể gây double write.

## 34. Những ngộ nhận thường gặp

**“Frontend đã validate rồi nên backend không cần.”** Sai. Client có thể bỏ qua frontend, sửa request hoặc gọi API trực tiếp.

**“JSON parse thành công nghĩa là data hợp lệ.”** Sai. Syntax parsing không biết business schema.

**“TypeScript interface bảo vệ runtime.”** Sai. Type annotations bị xóa khi chạy JavaScript.

**“Có Pydantic/Bean Validation nên không cần phân quyền.”** Sai. Schema không chứng minh actor sở hữu tài nguyên.

**“Input đã validate nên SQL không cần bind parameter.”** Sai. Sink cần phòng injection theo grammar của nó.

**“Chỉ cấm vài keyword nguy hiểm.”** Sai. Denylist không xác định tập giá trị nghiệp vụ được phép.

**“Cứ trim/lowercase mọi trường sẽ an toàn.”** Sai. Normalization phải tùy contract, tránh đổi opaque IDs hoặc mâu thuẫn giữa tầng.

**“Validate bản copy rồi dùng raw body cũng được.”** Sai. Business logic phải nhận giá trị đã validate.

**“Unknown fields không ảnh hưởng vì ORM tự bỏ qua.”** Không được mặc định; field mới hoặc nested write có thể mở bề mặt ghi.

**“`false` trong JSON và `"false"` là giống nhau.”** Sai. String coercion có thể thay đổi logic.

**“Một ID đúng regex chắc chắn thuộc tenant.”** Sai. Ownership là authorization, không phải format.

**“Có chữ ký webhook thì mọi tenant claim đáng tin.”** Sai. Cần mapping và kiểm state/amount với records nội bộ.

**“Message từ queue nội bộ không cần validate lại.”** Sai. Producer bugs, version drift, replay hoặc compromised services vẫn tồn tại.

**“Validator chạy một lần trước SELECT thì không có race.”** Sai. Database state có thể đổi trước UPDATE; cần transaction/guarded writes.

**“Lỗi validation trả 422 nên chắc chắn không có side effects.”** Không. Test phải kiểm DB/queue/file state.

**“Không cần kiểm giới hạn vì các fields đều đúng type.”** Sai. Input hợp kiểu nhưng quá lớn vẫn có thể gây DoS.

**“Chỉ cần validate input là XSS sẽ biến mất.”** Sai. Output phải được encode/sanitize đúng HTML/JS/CSS/URL context.

**“HTML-escape ngay khi lưu sẽ an toàn mãi.”** Sai. Có thể sai semantics/double encoding ở JSON/CSV/URL sinks khác.

**“Prompt/tool arguments do mô hình đề xuất là trusted.”** Sai. LLM output cần schema/authorization và hạn chế hành động như input ngoài.

**“Mọi validation đều bắt buộc trước mọi DB read.”** Không. Những domain/authorization checks cần DB; quan trọng là **trước privileged side effects** và đúng transaction semantics.

**“Chỉ cần rollback là chữa hết.”** Không. Email/webhook đã gửi ra ngoài không tự rollback; cần outbox/idempotency.

**“Error detail giúp debug thì cứ trả hết.”** Không. Raw DB/errors có thể lộ paths/tokens; dùng error codes và private observability.

**“Validated input không thể bị thay đổi.”** Sai nếu đang dùng mutable shared object hoặc data bị re-decoded sau validation.

**“Database là nguồn đáng tin tuyệt đối.”** Không đối với user-supplied content khi chuyển sang output sink khác.

**“Dữ liệu có dạng số thì không thể injection.”** Sai nếu nó bị đổi thành string/raw syntax ở một sink khác; vẫn phải dùng typed APIs.

## 35. Checklist code review — Validate trước business logic

1. Entry point nào nhận input: HTTP, GraphQL, queue, webhook, file, AI hay CLI?
2. Có giới hạn body/file bytes, parser depth, collection size và timeout trước parse?
3. Có enforce đúng Content-Type và một parser/encoding contract?
4. Có nguy cơ duplicate JSON keys hoặc parser disagreements giữa gateway/backend?
5. Schema có required/optional/null semantics rõ?
6. Có kiểm **exact types** không, tránh Boolean/string coercion không dự kiến?
7. Enum, length, numeric range, string grammar có allowlist?
8. Nested objects có schema riêng, không arbitrary map nếu dùng làm query/command?
9. Unknown fields có policy cụ thể; command API có strict schema?
10. Operation discriminator/type có known allowlist, không dynamic class loading?
11. Có canonicalization/normalization theo field contract trước lookup/authorization?
12. Có double-decode/unescape sau validation không?
13. Business logic có dùng **validated DTO**, không dùng raw body?
14. Có nguy cơ mutable DTO bị sửa giữa check và use?
15. Actor/tenant đến từ verified authentication context thay vì body?
16. Operation permission được kiểm trước side effects?
17. Resource owner/tenant được kiểm ngay tại query/transaction?
18. Cross-field và domain invariants có được thực thi?
19. Workflow state transitions có precondition trong guarded writes?
20. Query SQL values có parameter binding; identifiers/operators có allowlist?
21. NoSQL queries có typed scalar values, không raw operator objects?
22. OS commands dùng fixed executable/argv; filesystem paths do server quản lý?
23. LDAP/XPath expressions có value escaping/binding đúng ngữ cảnh?
24. Template source có trusted; untrusted data chỉ là variables?
25. HTML/CSS/JS/URL/CSV outputs có encoding/sanitization riêng ở sink?
26. Webhook có signature raw-body verification, replay/idempotency và internal resource mapping?
27. Queue consumer có revalidate type/version/payload trước handler?
28. File uploads có quarantine/parser limits, no unsafe extraction và cleanup?
29. LLM/tool outputs có schema, operation allowlist, actor authorization và approval khi cần?
30. Có DB constraints, transaction/locks/version guards bảo vệ concurrency?
31. Side effects qua outbox/triggers/external services có được tính trong authorization?
32. Validation errors có fail closed, không fallback quyền rộng?
33. Error response có mã ổn định, không leak stack/query/secrets/resource existence?
34. Logs có structured encoding/redaction/retention, không raw user payload tùy ý?
35. Response DTO có field allowlist, không spread nguyên ORM/domain object?
36. Có unit tests for invalid/unknown/missing/null/wrong type và size?
37. Tests có assert **không gọi service/không đổi DB** khi invalid input?
38. Tests có cross-tenant/role cases với **input đúng schema**?
39. Có integration tests queue/outbox/retry, race conditions và stale states?
40. Version/schema migrations có regression tests producer/consumer?

## 36. Bài tập thực hành

### Bài 1 — Sắp xếp thứ tự xử lý

Một HTTP handler đang: tạo job → đọc token → parse JSON → validate format → kiểm tenant.

**Yêu cầu:** thiết kế lại pipeline để không có privileged side effect trước các checks cần thiết. Giải thích phần authentication có thể được đặt ở đâu.

### Bài 2 — Type confusion

Request có `include_archived="false"`. Code JavaScript dùng `Boolean(value)`.

**Yêu cầu:** giải thích kết quả, thêm strict Boolean schema và test rằng string bị reject.

### Bài 3 — Schema vs authorization

Actor tenant A gửi `report_id` hợp lệ nhưng thuộc tenant B.

**Yêu cầu:** phân biệt lỗi schema và lỗi quyền; viết tenant-scoped query và kiểm response không lộ existence ngoài policy.

### Bài 4 — Validated copy nhưng raw body vẫn được dùng

Một controller dùng `safeParse(req.body)`, rồi pass `req.body` vào service.

**Yêu cầu:** sửa sử dụng `parsed.data`, bỏ unknown fields và truyền actor riêng.

### Bài 5 — NoSQL operator

Endpoint tìm user chỉ cho username scalar nhưng client gửi object chứa operator.

**Yêu cầu:** thêm exact string validation, query với literal operator do code chọn, kiểm root/nested schemas và negative test.

### Bài 6 — SQL sau validation

Một field `search_term` cho phép dấu nháy nhưng team định xóa ký tự đặc biệt để chống SQL injection.

**Yêu cầu:** giữ business semantics, bind SQL parameters và HTML-encode khi render kết quả.

### Bài 7 — Concurrency

Hai requests đều validate inventory còn 1 và cùng mua quantity 1.

**Yêu cầu:** dùng transaction hoặc guarded update, DB constraint và test chỉ một request được commit theo policy.

### Bài 8 — Webhook

Provider gửi signed payment event có amount/currency và tenant claim.

**Yêu cầu:** xác minh raw-body signature, validate event schema, resolve internal order/tenant, đối chiếu amount và idempotent update.

### Bài 9 — Upload

Client upload file `report.pdf` với MIME hợp lệ nhưng bytes không đúng format và archive chứa path traversal.

**Yêu cầu:** đề xuất staging/quarantine, content parser, extraction policy, quotas và publish boundary.

### Bài 10 — Prompt injection

LLM đề xuất JSON action `export_report` với report ID ngoài quyền.

**Yêu cầu:** thiết kế known tool schema, actor authorization, resource scope, human approval cho hành động nhạy cảm và audit.

### Bài 11 — Output contract

Database row chứa `storage_path` và `access_token`; API định trả nguyên row sau khi input hợp lệ.

**Yêu cầu:** xây response DTO allowlist và giải thích nơi nào cần output encoding riêng.

### Bài 12 — Full integration test

Viết ma trận cases invalid enum, unknown field, wrong type, cross-tenant ID, stale version, duplicate webhook và valid export.

**Yêu cầu:** với mỗi case, kiểm **trạng thái database/outbox/file** sau xử lý, không chỉ mã HTTP.

## 37. Tổng kết

**Validate trước business logic** là nguyên tắc đặt **kiểm tra hợp đồng và các tiền điều kiện cần thiết trước khi dữ liệu bên ngoài kích hoạt hành động có quyền**. Nó bắt đầu từ giới hạn input/parser, tiếp theo là typed schema, allowlist và canonicalization có chủ đích; rồi đến semantic checks, trusted identity, tenant/role authorization và các domain invariants được kiểm đúng thời điểm.

Điều quan trọng không phải tạo ra một chuỗi “safe string” phổ quát mà là **giữ dữ liệu đã validate trong một DTO rõ nghĩa, sử dụng chính DTO đó**, và tiếp tục áp bảo vệ theo sink: SQL binding, typed NoSQL filters, command argv, trusted templates, HTML/CSS/URL contextual encoding, file/queue/network boundaries. Những quy tắc phụ thuộc database state cần transaction, guarded writes hoặc versioning để chống TOCTOU và lỗi đồng thời.

Một thiết kế hoàn chỉnh phải **fail closed** khi input sai, không tự mở rộng operation hoặc quyền, kiểm thử **không có side effects** trên đường bị từ chối, và chỉ công bố response fields phù hợp. Đây là cầu nối giữa input và output trong module phòng chống injection: **dữ liệu chưa tin cậy phải được kiểm chứng trước nghiệp vụ, nhưng không bao giờ được quyền tự biến thành cú pháp hay hành động ngoài hợp đồng tại các sink về sau**.
