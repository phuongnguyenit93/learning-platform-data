# User-created template policy: Thiết kế quyền và giới hạn an toàn cho template do người dùng tạo

## 1. Vấn đề: cho phép tùy biến không đồng nghĩa cho phép chạy mã

**User-created template policy** là bộ quy tắc kỹ thuật và quản trị quy định **người dùng được tạo, sửa, xem trước, xuất bản và sử dụng template ở mức nào**, đồng thời giới hạn **cú pháp, dữ liệu, hàm, tài nguyên và hành động** mà một template có thể tác động tới. Chính sách này đặc biệt quan trọng khi sản phẩm cung cấp mẫu email, thông báo, hóa đơn, báo cáo, trang hiển thị hoặc tài liệu mà khách hàng có thể tùy biến.

Một template có vẻ chỉ là văn bản với placeholder, nhưng template engine có thể hỗ trợ **biểu thức, vòng lặp, helper, include, macro hoặc truy cập thuộc tính của object**. Nếu ứng dụng biên dịch và render **template source do người dùng kiểm soát** bằng một engine có khả năng thực thi ngoài mục đích, có thể xảy ra **server-side template injection (SSTI)**, lộ dữ liệu, truy cập tài nguyên hoặc thao tác trái quyền tùy engine và context. Nếu template hoặc dữ liệu được chèn thành HTML/JavaScript không an toàn ở trình duyệt, còn có nguy cơ **cross-site scripting (XSS)**.

Bài thuộc chương **Template injection** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module nghiên cứu injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi, bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; nhấn mạnh tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Trong bài này, nguyên tắc ấy được áp dụng để xây dựng **chính sách có thể triển khai và kiểm chứng** cho template do người dùng soạn.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **template source**, **template variables**, **template engine**, **output context** và **actor** có quyền quản lý template.
2. Thiết kế mức độ tùy biến từ **plain text placeholders** đến **structured layout DSL**, tránh cấp quyền thực thi mã tùy ý.
3. Định nghĩa allowlist **trường dữ liệu, helper, partial, component** và quyền theo tenant/role/use case.
4. Thiết kế quy trình **draft → validate → preview → approve → publish → render → rollback** với version bất biến.
5. Kết hợp chống **SSTI**, **XSS**, **SSRF**, lộ PII/secrets và cạn kiệt tài nguyên.
6. Hiểu vì sao **autoescape**, sandbox template engine, CSP hoặc WAF **không phải** biện pháp thay thế chính sách quyền.
7. Xây kiểm thử và audit chứng minh template chỉ có thể làm những việc hợp đồng cho phép.

## 2. Mô hình đe dọa: hai nguồn chưa tin cậy và hai interpreter

Hãy hình dung nền tảng cho phép khách hàng tự viết mẫu email xác nhận đặt chỗ. Họ thay tiêu đề, câu chữ, bố cục và chèn các trường như tên người nhận hoặc mã đặt chỗ.

Có **hai đầu vào** cần phân biệt:

- **Template source:** cấu trúc mẫu do một người dùng có quyền soạn, hoặc do nhà cung cấp dịch vụ tạo.
- **Template data:** giá trị cụ thể được chèn khi render, ví dụ tên người nhận, nội dung ghi chú hoặc mã đặt chỗ.

Có thể có ít nhất **hai interpreter**:

- **Template engine phía server:** xử lý placeholder, điều kiện, vòng lặp hoặc cú pháp template.
- **Renderer phía client:** trình duyệt/email client xử lý HTML/CSS/URL và có thể cả các nội dung active.

~~~mermaid
flowchart TD
    A["User/editor gửi template source"] --> B["Policy: quyền, schema, syntax, capability"]
    B --> C["Version được duyệt và đóng băng"]
    D["Order/customer data"] --> E["Data contract: field allowlist, type, tenant"]
    C --> F["Renderer giới hạn"]
    E --> F
    F --> G["Output HTML / text / email"]
    G --> H["Output encoding / sanitizer theo ngữ cảnh"]
    H --> I["Recipient và client renderer"]
    A -. "Nếu đưa raw source vào engine mạnh" .-> X["SSTI / sai quyền"]
    D -. "Nếu nội suy vào HTML/JS sai" .-> Y["XSS / content injection"]
~~~

**Một template do người dùng viết không mặc nhiên đáng tin** chỉ vì người đó đã đăng nhập hoặc là admin của một tenant. Admin tenant A không được quyền xem dữ liệu tenant B, không được đọc secret của service và không được yêu cầu backend gọi URL nội bộ.

### 2.1. Các câu hỏi threat modeling bắt buộc

| Câu hỏi | Ví dụ tình huống | Ranh giới phải kiểm soát |
| --- | --- | --- |
| Ai là tác giả? | Editor tenant A hoặc nhân viên vận hành | Quyền tạo/sửa template theo role. |
| Ai duyệt? | Owner tenant hoặc người quản trị nội dung | Tách quyền soạn và quyền xuất bản nếu rủi ro cao. |
| Template chạy ở đâu? | Backend render email, worker nền | Quyền filesystem/network/secrets của runtime. |
| Engine hỗ trợ gì? | Placeholder, filter, include, expression | Grammar/capabilities được phép. |
| Context chứa gì? | Customer name, address, account object | Data minimization, field-level access. |
| Output đi đâu? | Email, trang web, PDF, SMS | Encoding và chính sách từng sink. |
| Ai là người nhận? | Chủ tài khoản, khách hàng, nhóm nội bộ | Authorization cho dữ liệu và kênh gửi. |
| Có thể gọi tài nguyên ngoài? | URL ảnh, partial, remote include | SSRF, tracking, data exfiltration. |
| Tác vụ tiêu tốn bao nhiêu? | Render hàng loạt 1 triệu email | CPU, RAM, output, vòng lặp, thời gian. |

## 3. Chính sách nên bắt đầu từ việc phân cấp khả năng

Không nên chỉ có một lựa chọn “cho phép template tùy ý” hoặc “cấm template”. Tùy nhu cầu, sản phẩm có thể cung cấp bốn mức năng lực.

| Mức | Khả năng | Mục đích phù hợp | Rủi ro và chính sách |
| --- | --- | --- | --- |
| **L0 — Văn bản thuần** | User nhập text, không có expression | SMS, ghi chú, email đơn giản | Escape/encode ở sink; kiểm soát dữ liệu nhạy cảm. |
| **L1 — Placeholder allowlist** | Chèn những field được công bố như tên, mã đơn | Email thông báo, phiếu xác nhận | Kiểm tra placeholder, không expression/call/include. |
| **L2 — Structured layout DSL** | Component/đoạn văn/bảng/điều kiện hữu hạn | Email và báo cáo có bố cục | Schema, field allowlist, điều kiện/độ sâu/quota. |
| **L3 — Expression/template engine giới hạn** | Một tập filter/loop/helper được kiểm soát | Sản phẩm cần biểu thức phức tạp | Sandbox/hardening, runtime quotas, review engine, quyền phê duyệt. |
| **L4 — Thực thi code tùy ý** | Script/template có quyền chạy logic tùy biến | Nền tảng phát triển/plugin chuyên dụng | **Không xem như template thông thường**; cần kiến trúc cách ly code execution riêng. |

**Mặc định nên chọn mức thấp nhất đáp ứng yêu cầu.** Nếu chỉ cần `Xin chào, <tên>` thì không nên mở trình biên dịch Python/Jinja2 có khả năng biểu thức mạnh hoặc truy cập object graph.

### 3.1. Ví dụ hợp đồng tính năng đơn giản

Một sản phẩm có thể tuyên bố:

> Người dùng được sửa nội dung chữ và vị trí các trường `customerName`, `bookingCode`, `startDate`. Không được gọi hàm, truy cập object bất kỳ, thêm URL từ nguồn tùy ý hoặc viết biểu thức thực thi.

Khi đó cách hiện thực thích hợp là **mẫu văn bản với placeholder** hoặc **JSON layout schema**, không phải một general-purpose template engine với quyền ngầm của server.

### 3.2. Tại sao quyền soạn template không phải quyền thực thi mã?

Quyền viết nội dung có thể được cấp cho nhân viên chăm sóc khách hàng hoặc người quản lý cửa hàng. **Quyền chạy mã** dưới tài khoản hệ thống có thể mở file, truy vấn database hoặc gọi mạng nếu engine cho phép. Hai quyền này có **mức tin cậy khác nhau rất lớn**.

Một admin tenant vẫn có thể bị chiếm tài khoản, có thể gửi nội dung lỗi hoặc vô tình bật một tính năng không mong muốn. Thiết kế an toàn phải **giới hạn tác động bằng khả năng engine và dữ liệu được cấp**, không chỉ dựa vào vai trò người soạn.

## 4. SSTI, XSS và injection qua nội dung: phân biệt rõ

### 4.1. Server-side template injection (SSTI)

SSTI xảy ra khi text/biểu thức do nguồn chưa tin cậy kiểm soát được **engine template phía server diễn giải như cú pháp có khả năng vượt hợp đồng**.

Ví dụ thiết kế cần tránh với Jinja2:

~~~python
# KHÔNG AN TOÀN nếu template_source do client tùy ý gửi.
from jinja2 import Template

def render_unsafe(template_source, context):
    template = Template(template_source)
    return template.render(context)
~~~

`Template` trong ví dụ xử lý template source, không phải text thuần. Nếu engine và context có những khả năng ngoài yêu cầu, người soạn có thể ảnh hưởng tới kết quả hoặc tài nguyên mà service không định cho phép.

**Không khẳng định mọi source template luôn dẫn đến thực thi lệnh hệ điều hành.** Tác động phụ thuộc engine/version, helper, object đưa vào context, cấu hình sandbox và quyền runtime.

### 4.2. XSS ở output

Một template có thể không có khả năng thực thi mã server, nhưng lại tạo HTML nguy hiểm nếu:

- User được nhập **raw HTML** rồi output được render trong browser/email client.
- Placeholder nhận string chứa markup và engine **không escape đúng ngữ cảnh**.
- Template cho phép chèn dữ liệu vào URL, CSS, JavaScript, HTML attribute mà không ràng buộc vị trí.

Ví dụ anti-pattern:

~~~javascript
// KHÔNG AN TOÀN nếu htmlOutput chứa dữ liệu không tin cậy.
document.getElementById("preview").innerHTML = htmlOutput;
~~~

Nếu preview chỉ cần text, dùng `textContent`. Nếu preview cần cấu trúc HTML giới hạn, renderer phải chỉ tạo **những thẻ/attribute đã được cho phép**, encode text và kiểm tra URL. Preview phải có chính sách bảo mật tương tự khi publish, không trở thành đường thực thi riêng.

### 4.3. Một template có thể gây lộ dữ liệu mà không có injection

Giả sử engine chỉ hỗ trợ placeholder an toàn, nhưng context chứa `customerEmail`, `paymentToken` và `internalNote`. Nếu người soạn template có thể chọn bất kỳ field nào, họ vẫn có thể làm lộ dữ liệu không thuộc quyền, dù **không có parser escape**.

Vì vậy, policy phải giới hạn **trường có thể dùng và người nhận output**, không chỉ chặn cú pháp nguy hiểm.

| Vấn đề | Root cause | Phòng vệ |
| --- | --- | --- |
| SSTI | Template source được diễn giải vượt khả năng nghiệp vụ | DSL hẹp/engine giới hạn, capability policy, không truyền object nhạy cảm. |
| XSS | HTML/JS/URL output từ dữ liệu không tin cậy | Encoding/sanitization theo ngữ cảnh, safe renderer, CSP bổ sung. |
| Data leakage | Context có field hoặc record ngoài quyền | Field allowlist, data minimization, actor/tenant scoping. |
| SSRF | Template/helper có thể yêu cầu server gọi URL tùy ý | Không cấp network helper, kiểm soát URL/resource resolver. |
| Resource exhaustion | Loop/recursion/include/output không bị giới hạn | Quota và timeout, giới hạn size/depth/node. |
| Unauthorized publish | Template được kích hoạt bởi actor sai role | RBAC/ABAC, approval, version locking và audit. |

## 5. Chính sách mẫu: tách cấu trúc, dữ liệu và renderer

Một policy triển khai tốt cần tối thiểu ba hợp đồng:

1. **Authoring contract:** tác giả được viết cấu trúc gì, field nào, component nào?
2. **Render data contract:** renderer được cấp chính xác những giá trị nào, kiểu/độ dài và từ tenant nào?
3. **Execution contract:** engine được làm gì với cấu trúc và dữ liệu, trong bao lâu, tài nguyên và quyền nào?

~~~text
User-created template
  ├── Template ID / tenant ID / use case / version
  ├── Layout hoặc placeholder schema
  ├── Danh sách field cần dùng (đã allowlist)
  ├── Policy/capability version
  ├── Trạng thái draft/approved/published
  └── Checksum và audit metadata

Render request
  ├── Actor và tenant đã xác thực
  ├── Resource ID thuộc quyền
  ├── Template version đã publish
  └── Data DTO đã rút gọn

Renderer
  ├── Không eval source code
  ├── Không đọc globals/secrets/filesystem
  ├── Chỉ field/component/URL đã cấp
  ├── Encode theo output context
  └── Giới hạn thời gian, kích thước và số lần render
~~~

**Không trộn:** quyền tạo một template thuộc tenant A **không** cho phép dùng nó để render dữ liệu tenant B. Mỗi lần render phải lấy đúng tenant và resource từ ngữ cảnh xác thực hoặc tác vụ được cấp quyền.

## 6. Thiết kế DSL dạng JSON thay vì nhận raw template source

Một cách ưu tiên cho sản phẩm cần bố cục giới hạn là cho user gửi **các component có cấu trúc**, không phải source code template engine.

Ví dụ tài liệu giả định:

~~~json
{
  "schemaVersion": 1,
  "purpose": "booking_confirmation",
  "blocks": [
    {
      "type": "paragraph",
      "parts": [
        {"kind": "text", "value": "Xin chào "},
        {"kind": "field", "name": "customerName"},
        {"kind": "text", "value": ", mã đặt chỗ của bạn là "},
        {"kind": "field", "name": "bookingCode"}
      ]
    },
    {
      "type": "paragraph",
      "parts": [
        {"kind": "text", "value": "Ngày bắt đầu: "},
        {"kind": "field", "name": "startDate"}
      ]
    }
  ]
}
~~~

Đây là **dữ liệu JSON** có schema. User không viết `for`, `if`, expression Python/JavaScript hay tên function bất kỳ.

### 6.1. Định nghĩa những gì được phép

| Vị trí | Hợp đồng hợp lệ | Cần từ chối |
| --- | --- | --- |
| `schemaVersion` | Version được ứng dụng hỗ trợ | Số/version lạ hoặc tự động fallback sang engine khác. |
| `purpose` | Use case thuộc quyền actor | Purpose dùng gửi dữ liệu sang kênh khác. |
| `blocks` | Array giới hạn số phần tử/độ sâu | Nested objects không giới hạn, raw HTML/script. |
| `type` | Enum `paragraph`, `heading` hoặc `table` theo sản phẩm | Tên component động chưa review. |
| `parts.kind` | Enum `text` / `field` | Các loại `expression`, `script` do client tự thêm. |
| `parts.value` | String có giới hạn | Object hoặc array ở vị trí text. |
| `parts.name` | Tên field trong allowlist của purpose | Raw object path như `account.secrets...`. |
| Field output | Text được encode ở renderer | Nối trực tiếp chuỗi thành HTML syntax. |

### 6.2. Không biến DSL thành Turing-complete language theo thời gian

Một DSL bắt đầu chỉ với `text` và `field` có thể dần được bổ sung `repeat`, `if`, `include`, `helper`, `eval`. Mỗi khả năng tăng **bề mặt tấn công và chi phí kiểm thử**. Chính sách nên yêu cầu review bảo mật trước khi thêm:

- Biểu thức hoặc function call;
- Loop không có giới hạn rõ;
- Truy cập thuộc tính lồng nhau tùy ý;
- Include từ URL/file/tenant khác;
- Raw HTML/CSS/JavaScript;
- Network/file/database/helper có side effect;
- Cú pháp cho phép user tự định nghĩa hàm hoặc nạp module.

Tính linh hoạt là mục tiêu sản phẩm, nhưng phải cấp **capability có kiểm soát**, không coi mọi yêu cầu tùy biến là quyền thực thi mã.

## 7. Ví dụ Python: render text và HTML bằng cấu trúc do server định nghĩa

Ví dụ sau chủ động **không sử dụng template engine có khả năng đánh giá expression**. Ứng dụng nhận danh sách `parts` theo schema giới hạn rồi xử lý từng phần.

~~~python
from html import escape

FIELD_NAMES = frozenset({
    "customerName",
    "bookingCode",
    "startDate",
})
MAX_PARTS = 32
MAX_TEXT_LEN = 500
MAX_FIELD_LEN = 300

def validate_parts(parts):
    if type(parts) is not list or not (1 <= len(parts) <= MAX_PARTS):
        raise ValueError("Invalid parts")

    clean = []
    for part in parts:
        if type(part) is not dict:
            raise ValueError("Invalid part")

        # Chỉ cho đúng shape; không bỏ qua field lạ.
        if part.get("kind") == "text" and set(part) == {"kind", "value"}:
            text = part["value"]
            if type(text) is not str or len(text) > MAX_TEXT_LEN:
                raise ValueError("Invalid text part")
            clean.append({"kind": "text", "value": text})
        elif part.get("kind") == "field" and set(part) == {"kind", "name"}:
            field_name = part["name"]
            if type(field_name) is not str or field_name not in FIELD_NAMES:
                raise ValueError("Unsupported field")
            clean.append({"kind": "field", "name": field_name})
        else:
            raise ValueError("Unsupported template construct")

    return clean

def render_paragraph_html(parts, data):
    # data phải là DTO đã được xác minh tenant và chỉ chứa field cho phép.
    validated = validate_parts(parts)

    pieces = []
    for part in validated:
        if part["kind"] == "text":
            value = part["value"]
        else:
            value = data[part["name"]]
            if type(value) is not str or len(value) > MAX_FIELD_LEN:
                raise ValueError("Invalid render field")

        # Mọi giá trị được đặt ở HTML TEXT context, không ở URL/JS/CSS.
        pieces.append(escape(value, quote=True))

    return "<p>" + "".join(pieces) + "</p>"
~~~

**Ý nghĩa an toàn:**

1. User chỉ chọn `kind=text` hoặc `kind=field`; không thể gửi expression hay template source để compiler chạy.
2. Tên field được kiểm tra bằng allowlist server-side.
3. `data` là một DTO **đã được cấp quyền và rút gọn**, không phải ORM model/session/request object nguyên vẹn.
4. Cả nội dung text user viết và giá trị field đều được encode **đúng HTML text context** bằng `html.escape`.
5. HTML structure `<p>...</p>` là **hằng do server tạo**.
6. Không có `eval`, dynamic import, network helper hoặc file include.

Đây là ví dụ **một paragraph**, chưa phải hệ thống render hoàn chỉnh: production cần schema validation cho toàn bộ document, giới hạn tổng output, chính sách dữ liệu theo purpose/tenant, audit và escaping cho những context khác nếu thêm component.

### 7.1. Vì sao không render raw HTML user gửi?

Giả sử một editor gửi:

~~~json
{"kind":"text","value":"<strong>Khuyến mãi</strong>"}
~~~

Với renderer trên, dấu `<` và `>` được encode; người nhận nhìn thấy **chuỗi literal** thay vì một thẻ HTML do client tự dựng. Nếu sản phẩm cần chữ đậm thật, nên thêm component **`bold`** vào schema và để renderer tạo thẻ `<strong>` đã định nghĩa, thay vì bật raw HTML cho toàn bộ editor.

### 7.2. Đừng sanitize HTML bằng regex tự chế

Nếu quyết định hỗ trợ rich HTML, hãy dùng **sanitizer HTML đã được kiểm chứng**, allowlist các thẻ/attribute/scheme và áp dụng trong đúng quy trình render. Regex tìm/xóa một vài thẻ không thể xử lý đầy đủ HTML parsing, URL schemes, CSS hay các dạng encoding khác. Tốt hơn vẫn là **structured editor → structured data → safe renderer**.

## 8. Một phương án khác: placeholder trong văn bản thuần

Nếu chức năng chỉ cần thay vài tên trường trong **plain text**, có thể dùng parser placeholder tối thiểu, không cần một general-purpose template language.

Ví dụ contract:

~~~text
Xin chào {{customerName}},
Mã đặt chỗ của bạn: {{bookingCode}}
~~~

Các chuỗi `{{customerName}}` và `{{bookingCode}}` được xem là **placeholder token**, không được xử lý bằng Jinja2/Twig hoặc JavaScript evaluator. Parser cần nhận đúng grammar, xác minh **toàn bộ** placeholder có tên trong allowlist rồi thay bằng giá trị.

### 8.1. Ví dụ Python: substitution một lượt

~~~python
import re

TOKEN_RE = re.compile(r"\{\{([A-Za-z][A-Za-z0-9_]*)\}\}")
ALLOWED = {"customerName", "bookingCode", "startDate"}

def render_plain_text(source, values):
    if type(source) is not str or len(source) > 4096:
        raise ValueError("Invalid template text")
    if type(values) is not dict:
        raise ValueError("Invalid values")

    found = TOKEN_RE.findall(source)
    if any(name not in ALLOWED for name in found):
        raise ValueError("Unsupported placeholder")

    # Nếu cú pháp {{...}} xuất hiện mà không thuộc grammar, từ chối.
    without_valid_tokens = TOKEN_RE.sub("", source)
    if "{{" in without_valid_tokens or "}}" in without_valid_tokens:
        raise ValueError("Invalid placeholder syntax")

    def replace(match):
        name = match.group(1)
        value = values[name]
        if type(value) is not str or len(value) > 300:
            raise ValueError("Invalid data value")
        return value

    result = TOKEN_RE.sub(replace, source)
    if len(result) > 12000:
        raise ValueError("Output exceeds policy")
    return result
~~~

**Quan trọng:** kết quả ở đây là **plain text**, không phải HTML. Nếu dùng nó trong HTML body, vẫn cần **encode toàn bộ text theo HTML context** hoặc dùng renderer cấu trúc phù hợp. Với email subject, cần tuân thủ API email và kiểm soát CR/LF/header injection riêng; không tự nối một raw chuỗi thành header giao thức.

### 8.2. Không render đệ quy giá trị đã thay thế

Nếu `customerName` tình cờ chứa chuỗi `{{bookingCode}}`, nó phải được coi là **nội dung tên**, không được chạy một vòng substitution thứ hai. Một lượt `TOKEN_RE.sub` trên template source ban đầu giúp giảm nguy cơ **second-order template interpretation**. Không đưa output trở lại engine như một template mới.

### 8.3. Những giới hạn của grammar đơn giản

Ví dụ `TOKEN_RE` chỉ minh họa một DSL placeholder đơn giản, không phải parser hoàn chỉnh cho mọi quy ước. Hệ thống cần quy định thêm cách hiển thị dấu ngoặc literal, escape token khi user muốn viết nguyên văn `{{...}}`, Unicode và policy khi field thiếu. Không thêm “fallback sang Jinja2” nếu parser đơn giản không hiểu một template: fallback như vậy phá vỡ toàn bộ mô hình tin cậy.

## 9. Vai trò của template engine khi sản phẩm thật sự cần expression

Có trường hợp sản phẩm cần vòng lặp, điều kiện hoặc format phức tạp mà JSON DSL đơn giản không đủ. Khi dùng template engine, hãy xem engine là **một interpreter có capability**, chứ không phải hàm nối chuỗi vô hại.

### 9.1. Các bề mặt cần rà soát

| Khả năng engine | Tác động nếu người soạn tự điều khiển | Chính sách cần xác định |
| --- | --- | --- |
| Variable/property access | Đọc field ngoài allowlist, truy cập object graph | DTO phẳng và allowlist field. |
| Function/filter/helper | Có thể thực hiện tính toán hoặc side effects | Helper catalog tối thiểu; chỉ hàm thuần khi phù hợp. |
| Include/extends/partial | Nạp template khác, có thể vượt tenant | Include chỉ từ catalog đã phê duyệt và cùng tenant/purpose. |
| Loop/recursion | CPU/RAM/output quá lớn | Giới hạn số phần tử/độ sâu/thời gian/output. |
| Dynamic lookup | Đọc property theo tên từ template | Cấm hoặc giới hạn key/field theo schema. |
| Raw/unescaped output | Dễ dẫn đến XSS | Chỉ cho output context được encode/sanitize đúng. |
| File/network access | SSRF, đọc file hoặc gửi dữ liệu ra ngoài | Không cấp khả năng trừ khi là tính năng riêng có policy. |
| Extension/global objects | Có thể mở quyền backend ngoài dự kiến | Không expose request, session, config, ORM, filesystem. |

### 9.2. Template không cần quyền hệ thống để hiển thị tên khách hàng

Đừng đưa vào context một object lớn:

~~~python
# KHÔNG NÊN: exposes nhiều object/capability hơn renderer cần.
context = {
    "request": request,
    "config": app_config,
    "db": database_session,
    "user": full_user_model,
    "customer": full_customer_model,
}
~~~

Thay bằng DTO có kiểu và field hẹp:

~~~python
context = {
    "customerName": authorized_customer.display_name,
    "bookingCode": authorized_booking.public_code,
    "startDate": formatted_start_date,
}
~~~

Từng field phải được chọn theo **purpose, tenant, người nhận và quyền xem**, không chỉ theo “có sẵn trong database”. Một helper có khả năng truy vấn lại database theo ID từ template sẽ làm **rò rỉ capability** ngay cả khi context ban đầu ít trường.

## 10. Jinja2 SandboxedEnvironment: lớp phụ, không phải quyền chạy template tùy ý

Jinja2 có `SandboxedEnvironment` dành cho ngữ cảnh cần giới hạn một số khả năng truy cập attribute, gọi đối tượng và thao tác được engine hỗ trợ. Tuy nhiên, **sandbox vẫn cần cấu hình và kiểm thử riêng**, đặc biệt khi template source do người không tin cậy kiểm soát.

Ví dụ **minh họa cách giảm khả năng engine**, không phải chứng nhận an toàn tuyệt đối:

~~~python
from jinja2.sandbox import SandboxedEnvironment
from jinja2 import StrictUndefined, select_autoescape

env = SandboxedEnvironment(
    autoescape=select_autoescape(
        enabled_extensions=("html", "xml"),
        default_for_string=True,
        default=True,
    ),
    undefined=StrictUndefined,
)

# Không thêm helper có file/network/db side effects.
# Trước khi đưa template source vào engine, vẫn phải
# kiểm tra policy cấp quyền, loại cú pháp và quota.
~~~

Các điều cần nhớ:

1. **Autoescape** giúp encode output HTML ở những ngữ cảnh template engine hỗ trợ; nó **không** ngăn template source truy cập một capability phía server nếu sandbox/context cho phép.
2. **Sandbox** không có nghĩa mọi object đưa vào context đều an toàn. Object có method/attribute nhạy cảm là một điểm rủi ro.
3. Không bật `safe`/`Markup` tùy ý cho dữ liệu chưa tin cậy rồi nghĩ autoescape vẫn bảo vệ toàn bộ.
4. Sandbox không bảo đảm tài nguyên CPU/RAM/loop/output đều bị hạn chế; cần quota và giới hạn runtime độc lập.
5. Phải theo dõi phiên bản engine, cấu hình extension và các thay đổi bảo mật. **Không mặc định sandbox bất kỳ engine nào an toàn cho mọi nội dung đối kháng**.

Nếu nghiệp vụ chỉ cần một vài placeholder, **mô hình structured DSL hoặc text substitution ở các phần trước vẫn là lựa chọn dễ kiểm soát hơn**.

### 10.1. Template sandbox và HTML autoescape giải quyết hai mục tiêu khác nhau

- **Sandbox/capability policy:** ai và cái gì được phép thực thi hoặc truy cập bên trong template engine?
- **Output encoding:** string được render ra HTML/attribute/URL/JS ở vị trí nào và có được encode đúng không?

Một hệ thống có sandbox nhưng cho output raw HTML có thể gặp XSS. Một hệ thống autoescape đúng HTML text nhưng expose helper gọi network có thể gặp SSRF hoặc lộ dữ liệu server-side.

## 11. HTML text, attribute, URL, CSS và JavaScript là những context khác nhau

Template engine thường cung cấp autoescaping cho HTML, nhưng không thể dựa vào một hàm escape duy nhất để giữ an toàn mọi ngữ cảnh. Ví dụ:

~~~html
<p>Hello, {{customerName}}</p>
<a href="{{profileUrl}}">View profile</a>
<script>
  const customerName = "{{customerName}}";
</script>
<style>
  .banner { background: {{styleValue}}; }
</style>
~~~

Đây là ví dụ **các vị trí có yêu cầu bảo vệ khác nhau**, không phải một template được khuyến nghị để user tự viết. Một giá trị có thể được HTML-escape đúng khi chèn vào `<p>` nhưng chưa đủ để bảo vệ URL scheme trong `href` hoặc JavaScript string trong `<script>`.

### 11.1. Chính sách cho URL

Nếu editor được chèn liên kết, cần định nghĩa URL contract:

- Chỉ cho `https:` hoặc các scheme khác được phê duyệt; từ chối `javascript:` và scheme ngoài hợp đồng.
- Chọn origin/domain từ allowlist nếu sản phẩm không chủ đích hỗ trợ external link.
- Resolve/normalize URL bằng parser đáng tin theo chính sách, tránh kiểm tra bằng chuỗi prefix đơn giản.
- Với tài nguyên được **server tải**, cần thêm SSRF protection: IP, DNS, redirect, network ACL và resolver behavior.
- Với link ra bên ngoài có thể chứa token/PII, xem xét chính sách chống tracking/phát tán dữ liệu.

### 11.2. Chính sách cho HTML và CSS

Nếu cho phép rich text, ưu tiên component như `paragraph`, `bold`, `link`, `list` thay vì CSS tùy ý. Renderer tạo thẻ/attribute đã được duyệt, text được encode, URL được kiểm tra.

CSS tùy ý có thể ảnh hưởng bố cục, tracking hoặc tải tài nguyên ngoài tùy client. Nếu nhu cầu chỉ là màu/kiểu chữ, hãy cho chọn **theme token** như `primary`/`secondary` được ánh xạ sang giá trị cố định, không nhận raw CSS source.

### 11.3. Không chèn template variables vào raw JavaScript

Nếu cần chuyển dữ liệu sang frontend script, dùng **data serialization theo đúng context** và API DOM an toàn; tốt hơn, giữ template data trong JSON endpoint hoặc một thành phần dữ liệu đã encode mà JS đọc theo giao thức rõ. Không xem HTML escaping đơn thuần là JavaScript string escaping. Với user-created templates, chính sách mặc định nên **cấm script/style và event handler attributes** thay vì cố xử lý mọi sink nguy hiểm.

## 12. Resource inclusion: partial, image, attachment và remote content

Một chức năng hữu ích là tái sử dụng header/footer từ template khác hoặc thêm ảnh. Nhưng đây là nơi user có thể cố vượt ranh giới tài nguyên.

### 12.1. Partial/include theo catalog

~~~json
{
  "type": "include",
  "partialId": "tenantA-approved-footer-v2"
}
~~~

Nếu cho phép include, renderer cần kiểm tra:

- Partial tồn tại và **thuộc cùng tenant/purpose** hoặc là shared artifact có quyền rõ.
- Partial ở trạng thái **approved/published** và version được ghim.
- Không có include cycle hoặc độ sâu vượt quota.
- Partial không có capabilities rộng hơn parent template.
- Khi version partial thay đổi, đánh giá lại ảnh hưởng tới approval của template cha.

Không lấy raw file path hoặc template name từ người soạn để gọi file loader trong filesystem/engine. Một tên file được sanitize không tự có nghĩa người dùng có quyền đọc file đó.

### 12.2. Hình ảnh và attachment

Cho ảnh trong template có thể là hình tải lên đã scan/validate hoặc một asset từ media catalog. Không mặc định cho server fetch **mọi URL do template ghi**, đặc biệt khi worker có network access nội bộ.

Nếu cần upload:

- Kiểm tra file type theo nội dung, giới hạn kích thước/dimensions, xử lý metadata và chống zip bomb nếu có.
- Lưu trong object storage có ACL theo tenant và lifecycle rõ.
- Không để filename được dùng trực tiếp thành filesystem path.
- Chỉ xuất link/attachment có quyền phù hợp với người nhận.

Nếu cần ảnh qua URL, áp URL policy và kiểm soát fetch/redirect theo SSRF defense; không xem regex kiểm tra hostname là đủ.

### 12.3. External resource loading trong HTML-to-PDF

Một hệ thống tạo PDF từ HTML có thể khiến browser/PDF renderer tải ảnh, font, stylesheet hoặc URL trong HTML. Khi template do người dùng soạn, đây là một **resource-loading sink** riêng, có thể đọc/tải tài nguyên ngoài nếu không khóa network/file access.

Hãy dùng renderer có sandbox, asset catalog và network/file policy; **không đồng nhất việc HTML được sanitize với việc PDF renderer không thể truy cập tài nguyên bên ngoài**.

## 13. Chính sách theo role, tenant, purpose và capability

Câu hỏi “ai được tạo template?” chỉ là điểm khởi đầu. Chính sách còn phải trả lời **người đó được tạo template cho chức năng nào, dùng trường nào, gửi cho ai và kích hoạt theo điều kiện gì**.

Ví dụ các role:

| Role | Tạo/sửa draft | Preview với dữ liệu giả | Duyệt/xuất bản | Gửi/render dữ liệu thật | Quản trị capability |
| --- | --- | --- | --- | --- | --- |
| **Viewer** | Không | Chỉ xem preview đã duyệt nếu được cấp quyền | Không | Không | Không |
| **Template editor** | Có, trong tenant/purpose được cấp | Có | Không hoặc tùy rủi ro use case | Không trực tiếp | Không |
| **Template publisher** | Có thể có | Có | Có theo policy phê duyệt | Chỉ kích hoạt qua workflow được cấp | Không |
| **Tenant admin** | Theo chính sách tenant | Có | Có trong scope tenant | Theo quyền gửi và dữ liệu được phép | Chỉ các lựa chọn tenant-level |
| **Platform operator** | Theo nhiệm vụ | Theo chính sách vận hành | Theo quy trình đặc quyền | Không mặc định xem PII của mọi tenant | Quản trị engine/policy qua change control |

Đây là **ma trận minh họa**, không phải đề xuất rằng mọi tenant admin luôn phải được publish. Ở môi trường nhạy cảm, người soạn và người duyệt nên là **hai chủ thể khác nhau**.

### 13.1. Một quyết định quyền phải bao gồm đủ ngữ cảnh

~~~text
allow(actor, action, template, context) when:
  actor is authenticated
  and template.tenant_id == actor.active_tenant_id
  and actor.has_permission(action, template.purpose)
  and template.policy_version is supported
  and template.capabilities subset of allowed_capabilities
  and context.data_classification <= allowed_classification
~~~

Đây là **pseudocode chính sách**, không phải một ngôn ngữ policy được triển khai sẵn. Các điều kiện thực tế phải được xác minh trên server từ identity đáng tin; không nhận `isAdmin` hoặc `tenantId` tự khai trong request làm bằng chứng quyền.

### 13.2. Quyền khác nhau giữa các mục đích template

Một template gửi **xác nhận đặt chỗ** có thể cần `customerName`, `bookingCode`, `startDate`; template **báo cáo quản trị nội bộ** có thể cần trường khác. Không tạo một allowlist tổng hợp mọi field của hệ thống rồi dùng ở tất cả template.

~~~json
{
  "purpose": "booking_confirmation",
  "allowedFields": [
    "customerName",
    "bookingCode",
    "startDate"
  ],
  "allowedComponents": [
    "paragraph",
    "heading",
    "bold",
    "link"
  ],
  "allowCustomScript": false,
  "allowRawHtml": false,
  "allowNetworkHelpers": false
}
~~~

**Policy JSON ở trên là ví dụ khái niệm**; việc lưu và thực thi phải do hệ thống policy thực tế kiểm soát, không phải cho editor gửi một object `allowedFields` tự khai rồi server tin theo.

### 13.3. Ai là người nhận output?

Một template có thể truy cập `customerEmail` để **gửi email đến đúng khách hàng**, nhưng không vì vậy được phép chèn toàn bộ danh sách email khách hàng vào output hoặc gửi chúng tới một địa chỉ ngoài whitelist. Chính sách cần tách:

- **Quyền đọc dữ liệu** để render.
- **Quyền chọn người nhận** của thông báo.
- **Quyền chọn kênh** như email, SMS, PDF download, web notification.
- **Quyền chèn URL/attachment** vào nội dung.

SSTI được chặn vẫn có thể còn **data exfiltration qua template được cấp phép quá rộng**. Hạn chế nguồn dữ liệu và kênh đích là biện pháp cần thiết.

## 14. Phân loại dữ liệu render theo mức nhạy cảm

Không nên lấy `full_customer_object`, `auth_session`, `db_connection` hoặc `app_config` rồi đưa nguyên vào context. Hãy tạo DTO theo purpose.

| Phân loại | Ví dụ | Chính sách điển hình |
| --- | --- | --- |
| **Public** | Tên công ty công khai, mã sự kiện công khai | Có thể render vào mẫu chung khi đúng use case. |
| **Customer-specific** | Tên, thời gian đặt chỗ, mã giao dịch công khai cho khách | Chỉ render trong tenant/resource đúng và gửi đến người nhận được phép. |
| **Sensitive personal** | Địa chỉ, số giấy tờ, chi tiết thanh toán | Chỉ mở khi purpose bắt buộc, có kiểm soát quyền/chấp thuận và audit. |
| **Secrets** | Access token, session cookie, API key, password hash | **Không đưa vào template context**. |
| **Internal operational** | Debug trace, connection string, service configuration | Không lộ cho user-created templates; dùng kênh vận hành riêng nếu cần. |

Một field có tên `bookingCode` có thể vẫn nhạy cảm nếu nó đóng vai trò token xác thực hoặc truy cập. **Phân loại dựa trên cách sử dụng thực tế**, không chỉ dựa trên tên field.

### 14.1. Không cho template truy vấn dữ liệu tùy ý

Tránh một helper kiểu:

~~~text
lookupCustomer(anyId)
queryDatabase(anyQuery)
fetchUrl(anyUrl)
readFile(anyPath)
~~~

Nếu engine cho phép tác giả template gọi những helper này, một biến template đã trở thành **cơ chế truy cập tài nguyên có quyền server**. Hãy thực hiện query và authorization **trước khi render**, cấp DTO đã rút gọn. Nếu có helper động thật sự cần thiết, mỗi helper phải có **quyền rõ, tham số có kiểu, tenant scoping, timeout, quotas và kiểm thử side effect**.

### 14.2. Dữ liệu do người nhận nhập cũng chưa đáng tin

Ví dụ khách hàng tên `<b>Test</b>` hoặc ghi chú chứa dấu ngoặc giống template syntax. Những giá trị này phải được xem là **text data**, không được:

- render lại thành template source ở lượt hai;
- tin là HTML an toàn;
- biến thành tên field/helper;
- dùng như URL/file path không kiểm tra;
- thay đổi quyền truy cập tài nguyên.

**Không gọi render hai lần** trên kết quả render lần một chỉ để “thay hết placeholder”. Hành động đó có thể khiến dữ liệu người nhận trở thành template code trong bước sau.

## 15. Vòng đời template: draft, validate, preview, approve, publish, render

Một chính sách mạnh không chỉ kiểm soát **nội dung template**, mà còn cả **thời điểm template được phép tác động tới dữ liệu thật**.

~~~mermaid
flowchart TD
    D["Draft / edit"] --> V["Validate schema + policy + cost limits"]
    V -->|"Không đạt"| R["Reject + lỗi an toàn"]
    V -->|"Đạt"| P["Preview với dữ liệu giả / đã ẩn"]
    P --> A{"Approval theo risk tier"}
    A -->|"Không duyệt"| D
    A -->|"Duyệt"| L["Publish immutable version"]
    L --> J["Render job chọn version đã publish"]
    J --> C["Authz + DTO + tenant scoping"]
    C --> E["Isolated renderer + quotas"]
    E --> O["Encode / deliver / audit"]
    L --> B["Rollback tới version đã duyệt trước đó"]
~~~

### 15.1. Draft

- Tác giả được sửa nội dung trong **tenant/purpose** có quyền.
- Mỗi lần thay nội dung cần ghi audit ai sửa, thời điểm nào, thay đổi loại gì.
- Draft không được tự động trở thành template dùng cho gửi thật.
- Có thể lưu draft để chỉnh sửa, nhưng không render nó với production secrets hoặc dữ liệu khách hàng ngoài quyền.

### 15.2. Validate

Validation nên là **một thao tác có tính quyết định và kiểm chứng được**, gồm:

1. Parse schema version.
2. Kiểm tra field, component, helper, partial và URL thuộc allowlist.
3. Từ chối unknown keys, expression/script/raw HTML không được phép.
4. Kiểm tra kích thước, độ sâu, số block/placeholder, asset và độ phức tạp dự kiến.
5. Kiểm tra tenant/purpose/role.
6. Tính fingerprint của nội dung và policy cần phê duyệt.
7. Xác định lỗi có mã rõ, không lộ secrets hoặc nội dung nhạy cảm.

### 15.3. Preview

Preview dùng **dữ liệu giả lập** hoặc DTO được kiểm soát và có quyền. Nếu cần preview với dữ liệu thật, áp cùng authorization như render thực và che bớt dữ liệu nhạy cảm khi thích hợp.

Không tạo một **preview renderer ít bảo vệ hơn production**. Nhiều lỗ hổng bắt đầu từ endpoint `/preview` vì nó cho chạy bản draft chưa duyệt, không quota hoặc dùng context quá rộng.

### 15.4. Approve/publish

- Approval gắn với **checksum/version cụ thể**, không chỉ tên template.
- Mọi thay đổi nội dung hoặc partial/capability quan trọng làm approval cũ **không còn hiệu lực** cho version mới.
- Bản published **bất biến**; sửa đổi tạo version mới.
- Nếu use case nhạy cảm, yêu cầu reviewer khác author và quy trình hai bước.
- Ghi lại **policy version, renderer version và danh sách capability** đã được duyệt.

### 15.5. Render

Worker chỉ chọn **published version** phù hợp với event/purpose/tenant. Trước render, service phải:

1. Xác minh actor hoặc job identity được phép gửi/render.
2. Resolve đúng resource thuộc tenant.
3. Xây DTO tối thiểu từ dữ liệu có quyền.
4. Chọn policy/renderer version phù hợp.
5. Render với quota và không expose helper có side effect.
6. Encode output đúng context; ghi audit, xử lý lỗi và idempotency.

### 15.6. Rollback/revoke

Cần khả năng thu hồi template/version khi phát hiện vấn đề:

- Không xóa toàn bộ lịch sử audit.
- Cho quay về **version đã được duyệt trước đó**, không tự khôi phục một draft từng bị từ chối.
- Xác định cách xử lý render jobs đã xếp hàng: có tiếp tục dùng published version cũ hay buộc recheck trạng thái revoke.
- Nếu policy thay đổi vì một lỗi bảo mật nghiêm trọng, có thể phải chặn **cả những version từng được duyệt** cho đến khi được đánh giá lại.

## 16. Version locking và tránh TOCTOU

**Time-of-check/time-of-use (TOCTOU)** xuất hiện nếu hệ thống kiểm tra template A ở một thời điểm, nhưng khi worker render lại lấy **nội dung khác** qua cùng template ID.

Ví dụ anti-pattern:

~~~text
09:00 Validate templateId=42, content=version 7
09:01 Approve templateId=42
09:02 Editor sửa trực tiếp record templateId=42
09:03 Worker render templateId=42 bằng content đã thay đổi
~~~

Nếu published content mutable, approval không còn gắn với nội dung thực thi.

### 16.1. Đề xuất data model

~~~text
template:
  id
  tenant_id
  purpose
  draft_id
  active_published_version_id

template_version:
  id
  template_id
  immutable_content_blob
  schema_version
  policy_version
  renderer_version
  content_hash
  approved_by
  approved_at
  published_at
  status

render_job:
  id
  tenant_id
  resource_id
  template_version_id
  purpose
  idempotency_key
  requested_by
~~~

Đây là sơ đồ dữ liệu khái niệm, không phải schema SQL chính thức. Khi worker xử lý job, nó dùng **template_version_id** đã ghim, nhưng vẫn kiểm tra phiên bản đó chưa bị thu hồi và còn đáp ứng policy. Nếu template tham chiếu partial hoặc asset, cần khóa **phiên bản phụ thuộc** hoặc áp quy tắc xác minh phụ thuộc khi render.

### 16.2. Không cho client chọn version của tenant khác

Endpoint như `POST /render` nhận `templateVersionId` cần kiểm tra:

- Version thuộc template/tenant/purpose mà actor có quyền sử dụng.
- Version đã được publish/approved và chưa revoke.
- Render data thuộc resource/tenant đúng.
- Client không thể thay version ID để bỏ qua approval bằng cách chọn một draft hoặc bản thuộc tenant khác.

Đây là **broken access control** nếu thiếu kiểm tra, dù renderer hoàn toàn không có SSTI.

## 17. Mẫu thực thi policy ở service layer

Có thể chia triển khai thành ba lớp độc lập:

- **Template repository:** lưu version, chủ sở hữu, trạng thái và audit.
- **Policy validator:** kiểm tra schema/capability/purpose/role, không render.
- **Renderer:** chỉ nhận **approved AST/DSL + authorized DTO**, không nhận raw user template string từ controller.

Pseudo-flow:

~~~text
function publish(actor, templateId, draftVersion):
    assert authorizer.canPublish(actor, templateId)
    draft = repository.readDraft(templateId, draftVersion)
    assert draft.tenant == actor.activeTenant
    ast = policyValidator.parseAndValidate(draft.content, draft.purpose)
    assert policyValidator.dependenciesApproved(ast)
    fingerprint = hash(ast, policyVersion, dependencies)
    return repository.publishImmutableVersion(
        templateId, draftVersion, fingerprint, reviewer=actor
    )

function render(job):
    assert job.authorized
    version = repository.getPublishedVersion(job.templateVersionId)
    assert version.tenant == job.tenant
    assert not version.revoked
    assert version.purpose == job.purpose
    dto = dataProvider.getAuthorizedFields(job.resourceId, job.tenant, version)
    return renderer.render(version.ast, dto, limits=policyFor(version))
~~~

Đây là **pseudocode định hướng kiến trúc**. Trong triển khai thực, kiểm tra quyền/transaction/idempotency/error handling cần đặt ở đúng ranh giới. Đặc biệt, **job.authorized** không nên là boolean thô lấy từ queue do client có thể ghi; quyền của job phải được server xác lập/kiểm chứng.

### 17.1. Không cho phép option bảo mật là field do client tự khai

~~~json
{
  "template": "...",
  "sandbox": false,
  "allowRawHtml": true,
  "allowNetwork": true,
  "tenantId": "another-tenant"
}
~~~

Những field này không được dùng để điều khiển policy runtime. Quyết định về sandbox, allowed helpers, tenant và dữ liệu render thuộc **server-side policy**, không thuộc metadata mà editor tự gắn vào template.

## 18. Quota: từ kích thước template đến số lần render

Ngay cả template không có quyền code execution vẫn có thể gây vấn đề tài nguyên: số blocks/partials quá lớn, nhiều vòng lặp hợp lệ, output phình nở hoặc được render lặp lại hàng loạt.

| Nguồn chi phí | Rủi ro | Ví dụ kiểm soát |
| --- | --- | --- |
| Input template | Nội dung rất lớn | Giới hạn bytes và số block/placeholder. |
| AST/DSL | Độ sâu lớn, object lồng | Depth/node-count limit, fail closed. |
| Loop/list | Số item lớn | Giới hạn item theo field/purpose, pagination/capping. |
| Partial/include | Include chain sâu hoặc cycle | Depth limit, cycle detection, version pinning. |
| Output | HTML/email/PDF cực lớn | Output byte limit, streaming hoặc truncate theo policy. |
| Asset | Ảnh/file lớn, decompress bomb | Asset size/type/dimension quota. |
| Engine CPU | Filter hoặc biểu thức đắt đỏ | Operation count, timeout, CPU quota. |
| Worker memory | Tạo nhiều object/string | Memory/container limit. |
| Batch sends | Spam hoặc gửi quá nhiều | Rate limit, recipient quota, idempotency. |

**Không nên ấn định một số quota chung rồi áp cho mọi sản phẩm**; giới hạn thật cần dựa trên phân tích tải, loại output và SLA. Tuy nhiên, **phải có giới hạn hữu hạn**, đặc biệt với những cấu trúc user có thể lồng hoặc lặp.

### 18.1. Timeout không phải biện pháp duy nhất

Một function chạy đồng bộ trong cùng process có thể không đáp ứng hủy giữa chừng nếu chỉ đặt timer bên ngoài. Với template engine phức tạp, cần cân nhắc **worker riêng có thể kill**, quota ở mức tiến trình/container, giới hạn operation/AST và cách thu dọn tài nguyên khi lỗi.

### 18.2. Tránh cache không tách tenant/policy

Nếu cache kết quả biên dịch hoặc render, cache key cần xem xét:

- Tenant/purpose/template immutable version;
- Policy/renderer version và dependencies;
- Loại output (HTML/plain text) và locale;
- Dữ liệu cá nhân nếu cache cả output, cùng ACL/TTL phù hợp.

Không tái sử dụng output chứa PII của tenant A cho tenant B chỉ vì hai template có cùng tên hoặc cùng source text. Caching không được làm mất kiểm tra quyền.

## 19. Kiểm thử policy bằng ma trận capability

Một bài kiểm thử tốt không chỉ gửi vài chuỗi giống biểu thức và xem có lỗi hay không. Nó phải chứng minh **mọi khả năng ngoài hợp đồng bị từ chối** và tính năng được phép vẫn hoạt động.

| Ca thử | Input hoặc hành động | Bất biến cần xác minh |
| --- | --- | --- |
| Text hợp lệ | Chèn text có dấu nháy, dấu ngoặc, Unicode | Render như dữ liệu, không thực thi. |
| Placeholder hợp lệ | `customerName` | Lấy đúng field đã cấp, encode đúng context. |
| Placeholder lạ | `internalSecret` hoặc object path không được phép | Từ chối tại validation/publish, không expose context. |
| Template expression | Cú pháp gọi function/attribute traversal ngoài DSL | Không được đưa vào interpreter có khả năng mạnh. |
| Raw HTML | Thẻ, event attribute từ editor | Chuyển thành text hoặc từ chối theo policy, không thực thi JS. |
| URL không hợp lệ | Scheme/host ngoài allowlist | Từ chối, không tạo link hoặc fetch ngoài policy. |
| Partial cross-tenant | Parent A include partial B | Từ chối; không đọc dữ liệu/tài nguyên B. |
| Include cycle | A → B → A | Từ chối theo cycle/depth policy. |
| Loop lớn | Danh sách vượt quota | Dừng có kiểm soát; không cạn tài nguyên. |
| Preview draft | Editor chưa có quyền publish | Chỉ preview dữ liệu giả/có quyền, không gửi thật. |
| Approve rồi sửa | Draft thay đổi sau approval | Version mới chưa được duyệt; published version cũ bất biến. |
| Revoked version | Worker nhận job ghim version bị thu hồi | Áp policy revoke rõ, không âm thầm chạy version lỗi. |
| Template khác purpose | Dùng mẫu báo cáo nội bộ cho email công khai | Từ chối do purpose/capability mismatch. |
| Data chéo tenant | Template A render resource B | Từ chối dù placeholder đều hợp lệ. |
| Output chứa script-like text | Giá trị customerName có markup | Encode như text, không sinh active HTML. |
| Dữ liệu lồng token | Giá trị field chứa `{{anotherField}}` | Không render đệ quy dữ liệu thành source. |
| Stored template | Template từ DB/queue | Validate version/policy tại sink; không tin raw content. |
| Error handling | Template thiếu field hoặc parser lỗi | Không rò stack trace, secrets hoặc PII. |

### 19.1. Unit test cho renderer cấu trúc

Dựa trên hàm `validate_parts` và `render_paragraph_html` ở phần 7:

~~~python
def test_structured_renderer():
    parts = [
        {"kind": "text", "value": "Chào "},
        {"kind": "field", "name": "customerName"},
    ]
    data = {"customerName": "<Admin>"}

    assert render_paragraph_html(parts, data) == (
        "<p>Chào &lt;Admin&gt;</p>"
    )

    for bad_parts in (
        [{"kind": "field", "name": "secretToken"}],
        [{"kind": "script", "source": "not allowed"}],
        [{"kind": "text", "value": "", "extra": 1}],
    ):
        try:
            render_paragraph_html(bad_parts, data)
            raise AssertionError("Unexpected template accepted")
        except ValueError:
            pass
~~~

Unit test kiểm tra việc **chặn cấu trúc ngoài schema** và encode HTML text. Integration test vẫn cần cho tenant auth, version publish, worker và browser/PDF renderer thực tế.

### 19.2. Unit test chống render đệ quy

~~~python
def test_plain_text_is_not_re_evaluated():
    source = "Khách: {{customerName}}"
    values = {
        "customerName": "{{bookingCode}}",
        "bookingCode": "B-001",
    }
    result = render_plain_text(source, values)
    assert result == "Khách: {{bookingCode}}"
~~~

Đây là bất biến quan trọng: **dữ liệu được chèn vào output không tự biến thành template source ở lần đánh giá thứ hai**.

### 19.3. Integration test cho approval và phiên bản

~~~text
Arrange:
  - Tenant A có template version 1 đã duyệt và đang publish.
  - Editor có quyền sửa nhưng không có quyền publish.
  - Tenant B có template và dữ liệu riêng.
Act:
  - Editor A tạo version 2.
  - Gọi preview version 2 với dữ liệu giả.
  - Editor thử render version 2 bằng dữ liệu khách hàng thật.
  - Worker nhận job cho version 1.
  - Caller A thử dùng template version thuộc tenant B.
Assert:
  - Version 2 không được gửi thật trước approval.
  - Version 1 tiếp tục có nội dung bất biến đã duyệt.
  - Cross-tenant usage bị từ chối.
  - Preview không làm lộ dữ liệu khách hàng ngoài quyền.
  - Audit ghi actor, version, decision và kết quả.
~~~

### 19.4. Kiểm thử với engine và client thực tế

Khi dùng một template engine hoặc HTML-to-PDF renderer bên thứ ba, cần integration test trên **đúng version** được triển khai:

- Parser/engine có nạp include từ filesystem/network không?
- Preview và production có dùng cùng sanitizer/escape policy không?
- Browser/email/PDF client có hiểu output khác nhau không?
- Sandbox có giới hạn attribute/helper như dự kiến không?
- Quota dừng được template với loop/output lớn không?
- Code có bypass validator qua một API render “nội bộ” hay không?

Không cần chứng minh an toàn bằng thực thi payload nguy hiểm trên production. Kiểm thử trong môi trường cô lập với dữ liệu giả và theo dõi **có đi tới capability bị cấm hay không**.

## 20. Code review: truy nguồn template source và dữ liệu

Một luồng review hữu ích:

~~~text
Sources:
  editor UI / API / import / database / queue
       |
       v
  schema + author permission
       |
       v
  template version store
       |
       v
  validator / compiler / policy
       |
       v
  published version + dependency lock
       |
       v
  worker render with authorized DTO
       |
       v
  output encoding / destination authorization
~~~

Các điểm phải tìm trong code:

1. Chỗ nào dùng `render_template_string`, `Template(source)`, `from_string` hoặc tương đương với **source từ client**?
2. Có đường nội bộ nào bỏ qua approval/sandbox khi gọi renderer trực tiếp?
3. Template context chứa `request`, `session`, `config`, `db`, ORM model hoặc helper có side effects không?
4. Có dùng `safe`/`Markup`, tắt autoescape hoặc raw HTML một cách rộng rãi?
5. Các URL asset/include có thể trỏ tới tài nguyên ngoài tenant hoặc network nội bộ không?
6. Phiên bản template/partial được dùng khi render có thật sự là **bản đã phê duyệt**?
7. Dữ liệu được chèn có bị gọi render lần hai không?
8. Có quota cho AST/depth/loop/output và worker có thể bị hủy không?
9. `preview`, `send-test`, `generate-pdf` có dùng chung policy như publish/render không?
10. Mọi quyền đều được xác thực phía server, hay tin metadata role/tenant do client gửi?
11. Output email có thể bị chèn header/recipient ngoài ý định không?
12. Có hiện tượng cache chéo tenant hoặc hiển thị log template source chứa dữ liệu nhạy cảm không?

**Không chỉ tìm literal tên một engine.** Một wrapper `renderRichEmail(...)` có thể bên trong biên dịch template source với quyền rộng; reviewer phải đi tới sink và kiểm tra **đường dữ liệu lẫn cấu hình engine thực tế**.

## 21. Giám sát, audit và xử lý sự cố

### 21.1. Những sự kiện nên ghi

- Tạo, sửa, xóa draft;
- Validation đạt/thất bại với mã chính sách;
- Preview được yêu cầu (không ghi nguyên PII);
- Approval/publish/revoke/rollback;
- Render job với tenant, purpose, template version, renderer/policy version;
- Kết quả gửi/nhận có mã lỗi và giới hạn;
- Quyết định từ chối helper, field, asset, URL hoặc quota;
- Tác vụ bất thường: gửi số lượng lớn, output lớn, nhiều lỗi parser liên tiếp.

Log cần theo nguyên tắc **ít dữ liệu cần thiết**: không ghi tokens/secrets, không lưu nguyên dữ liệu khách hàng nhạy cảm hoặc HTML render đầy đủ vào log thông thường. Khi xem log trong dashboard, vẫn phải encode đúng ngữ cảnh hiển thị.

### 21.2. Các tín hiệu cảnh báo

| Tín hiệu | Điều có thể cần điều tra |
| --- | --- |
| Tăng request preview bất thường | Thử khả năng engine/field hoặc tài nguyên. |
| Nhiều lỗi unknown field/helper | Tác giả đang vượt policy hoặc UI/config sai. |
| Include cross-tenant | Lỗi quyền hoặc ý định truy cập tài nguyên khác tenant. |
| Output spike | Template tạo nội dung vượt chi phí dự kiến. |
| Render với version không publish | Lỗ hổng quy trình hoặc race condition. |
| Network/file access từ renderer | Capability bị cấp sai hoặc sandbox chưa khóa. |
| Nhiều lần sửa sau approval | Quy trình version locking không đúng. |

Một lỗi validation không tự chứng minh có tấn công; cần đối chiếu actor, thay đổi gần đây và các sự kiện runtime. Nhưng **phát hiện** không thay việc ngăn nguy cơ tại renderer.

### 21.3. Khi phát hiện SSTI hoặc template policy bypass

1. Xác định template ID/version, tenant, actor, engine/runtime và policy liên quan.
2. Chặn tiếp tục dùng **version nguy hiểm** hoặc tạm ngừng capability bị lạm dụng.
3. Đánh giá liệu renderer có tiếp cận filesystem, network, secrets hoặc dữ liệu chéo tenant hay không.
4. Rà soát quyền được cấp cho template context/helper và các output/destination đã gửi.
5. Khắc phục root cause: thay raw template source bằng DSL giới hạn hoặc cô lập/thu hẹp engine.
6. Xem xét các bản published khác dùng cùng capability/partial lỗi.
7. Thêm regression tests cho bypass, version tampering, cross-tenant và side effects.
8. Khôi phục bằng version đã duyệt và policy được sửa; theo dõi sự kiện bất thường sau khắc phục.

Nếu có bằng chứng về truy cập secrets hoặc tài nguyên ngoài quyền, phối hợp với quy trình ứng cứu của tổ chức để đánh giá tác động và xử lý credential/data exposure. Không suy diễn phạm vi chỉ từ một chuỗi lỗi parser.

## 22. Những ngộ nhận thường gặp

**“Đây là template do khách hàng trả phí tạo nên có thể tin.”** Quyền thương mại hoặc trạng thái đăng nhập không đồng nghĩa quyền chạy code với backend privileges. Phải giới hạn capabilities và dữ liệu.

**“Chỉ cần autoescape là hết SSTI.”** Autoescape nhắm đến output HTML; nó không tự giới hạn function/helper/property access ở server.

**“Dùng Jinja2 sandbox là có thể chạy mọi template.”** Sandbox giảm một số khả năng nhưng còn phụ thuộc version/context, extensions, runtime quotas và cấu hình. Với placeholder đơn giản, DSL hẹp vẫn tốt hơn.

**“Chặn một số từ khóa như import, __class__ là đủ.”** Blacklist cú pháp của engine mạnh dễ bỏ sót; cần giới hạn grammar/capability ngay từ thiết kế.

**“Cấm script HTML thì template không thể lộ dữ liệu.”** Placeholder truy cập PII hoặc URL/recipient ngoài quyền vẫn có thể tạo data leakage.

**“Admin tenant được xem toàn bộ service config.”** Quyền admin tenant không tương đương quyền platform operator/backend; context cần data minimization.

**“Draft có thể preview bằng dữ liệu thật vì chưa publish.”** Preview là một execution path; phải có quyền và policy như render, ưu tiên dữ liệu giả.

**“Đã duyệt template ID thì mọi lần sửa template vẫn được coi đã duyệt.”** Approval phải gắn với immutable version/content hash và dependencies.

**“Chặn raw HTML sẽ luôn giải quyết mọi injection.”** Template engine server-side, URL resource loading, expression helpers, SQL/command downstream còn là các sink khác.

**“Một template có cú pháp hợp lệ là an toàn.”** Schema syntax đúng không chứng minh actor có quyền publish, dùng field, gửi đến người nhận hoặc render tài nguyên tenant khác.

**“Có CSP thì PDF/email renderer cũng được bảo vệ.”** CSP là chính sách trình duyệt trong những môi trường áp dụng; resource loading/HTML parsing của PDF/email khác nhau và cần policy riêng.

**“Giới hạn thời gian render là đủ chống tài nguyên.”** Cần thêm node count, loop depth, output bytes, memory, process limits và quota theo lô.

**“Dữ liệu đã lưu trong database là trusted.”** Draft/partial/source từ storage vẫn có thể bắt nguồn từ người dùng, phải kiểm tra version/policy tại điểm render.

**“Template engine logicless nghĩa là hoàn toàn không có khả năng rủi ro.”** Dù không eval code tùy ý, vẫn cần kiểm soát partial/helper, data fields, URL, HTML output, quyền và tài nguyên.

**“Có tên field trong allowlist thì người nhận nào cũng được xem.”** Field allowlist phải kết hợp actor, purpose, tenant, target và destination authorization.

## 23. Checklist chính sách trước khi merge

1. **Purpose:** Template phục vụ use case nào? Có cần HTML hay chỉ plain text?
2. **Capability tier:** Có chọn mức tùy biến thấp nhất đáp ứng sản phẩm?
3. **Authoring permission:** Người soạn thuộc tenant/role nào, có quyền với template ID đó?
4. **Schema:** Có version, field/component allowlists, chặn unknown nodes và raw code?
5. **Data contract:** Renderer chỉ nhận DTO tối thiểu, không expose ORM/request/config/secrets?
6. **Field-level policy:** Mỗi field có quyền theo purpose, tenant, người nhận và phân loại dữ liệu?
7. **Helper/filter:** Có cấm hoặc giới hạn những helper có file/network/DB side effects?
8. **Partial/include:** Có catalog, same-tenant check, version lock và cycle/depth limits?
9. **Assets/URL:** Có kiểm soát scheme/origin/SSRF/file loading cho renderer?
10. **HTML context:** Text, attribute, URL, CSS, JS có chính sách encoding/sanitization riêng?
11. **Preview:** Có dùng dữ liệu giả/masked và thực thi cùng policy/quota với production?
12. **Approval:** Có tách draft/approved/published, reviewer và audit theo risk tier?
13. **Version:** Approval gắn immutable content hash, policy và dependency versions?
14. **TOCTOU:** Worker render đúng version được publish và kiểm tra revoke?
15. **Quota:** Input bytes, AST/depth, loops/includes, output, time, CPU/RAM, batch sends?
16. **Tenant auth:** Không cho chọn template/version/resource/destination của tenant khác?
17. **Sandbox:** Nếu cần engine mạnh, có đánh giá sandbox/runtime/version và giới hạn quyền?
18. **No second pass:** Data sau substitution không bị interpret lại như template source?
19. **No fallback:** Parser DSL lỗi có từ chối thay vì tự chuyển sang engine mạnh hơn?
20. **Error handling:** Lỗi không tiết lộ stack trace, secrets hoặc raw context data?
21. **Audit:** Có log actor, version, decision và outcome với dữ liệu tối thiểu?
22. **Tests:** Có kiểm tra SSTI-like syntax, HTML/URL, cross-tenant, partial cycle, approval bypass và side effects?
23. **Revocation:** Có cách tắt capability/version lỗi và xử lý jobs trong queue?
24. **Dependencies:** Engine, sanitizer, PDF renderer và các extension được cập nhật/kiểm thử theo phiên bản?
25. **Other sinks:** Có kiểm tra template output trước khi đưa vào SQL, shell, email headers, AI tool hoặc HTML DOM?

## 24. Câu hỏi tự đánh giá

**Câu 1.** Một editor chỉ cần thay tên khách hàng trong email. Có nên dùng `Template(userSource).render(fullCustomerObject)` không?

**Trả lời:** Không nên. Đây là năng lực vượt yêu cầu: template source có thể dùng ngôn ngữ engine và context rộng chứa nhiều dữ liệu. Nên dùng placeholder hoặc DSL giới hạn, cấp DTO hẹp và encode output theo ngữ cảnh.

**Câu 2.** Autoescape trong Jinja2 có ngăn template gọi mọi helper hoặc truy cập object nhạy cảm không?

**Trả lời:** Không. Autoescape bảo vệ một số ngữ cảnh output HTML, không phải chính sách capability của engine. Cần sandbox/config, context tối thiểu, allowlist helper, quyền và quota; với use case đơn giản nên bỏ engine mạnh.

**Câu 3.** Vì sao version được duyệt phải bất biến?

**Trả lời:** Để tránh TOCTOU: nội dung được validate/approve phải chính là nội dung worker render. Mọi sửa đổi tạo version mới và cần đi lại quy trình duyệt phù hợp.

**Câu 4.** Template an toàn cú pháp nhưng chèn `customerEmail` vào một email gửi tới địa chỉ ngoài. Đây có phải SSTI không?

**Trả lời:** Không nhất thiết. Đó có thể là **data leakage hoặc lỗi authorization/destination policy**. Cần kiểm tra ai được xem dữ liệu, mục đích và người nhận, độc lập với syntax protection.

**Câu 5.** Vì sao không được để placeholder value được render một lần nữa như template source?

**Trả lời:** Vì giá trị như `{{anotherField}}` trong tên khách hàng phải giữ vai trò dữ liệu. Render lại có thể chuyển dữ liệu chưa tin cậy thành cú pháp template tại sink thứ hai.

**Câu 6.** Preview bằng bản draft chưa duyệt có thể chạy trên production user data không?

**Trả lời:** Mặc định nên dùng dữ liệu giả hoặc masked. Nếu cho phép xem dữ liệu thật, cần authorization và chính sách hạn chế tương đương render thực; preview không được bypass sandbox/quota.

**Câu 7.** Một template builder cho phép ảnh từ URL bất kỳ, server tải ảnh để tạo PDF. Cần biện pháp gì ngoài chống SSTI?

**Trả lời:** Cần SSRF defense, URL allowlist, kiểm soát DNS/redirect/network, quota tải, asset policy và sandbox renderer. HTML template đã encode vẫn có thể kích hoạt resource loading nếu PDF engine cho phép.

**Câu 8.** Khi nào template policy nên xem việc thực thi code là sản phẩm riêng?

**Trả lời:** Khi yêu cầu thực sự cho người dùng viết script/template có thể gọi hàm tùy ý hoặc chạy logic tổng quát. Khi đó phải có kiến trúc cô lập code execution với capability, quotas, permission, audit và quản lý bản phát hành — không trộn vào email template editor thông thường.

## 25. Ghi nhớ

**User-created template policy không chỉ là lọc ký tự nguy hiểm trong template text.** Đó là một **hợp đồng giới hạn khả năng và quyền**: ai được soạn, template phục vụ mục đích gì, cú pháp/component/helper nào được phép, dữ liệu nào có thể đọc, output gửi cho ai, version nào được duyệt và render với tài nguyên/quyền nào.

Ưu tiên **plain text placeholders hoặc structured DSL** thay cho biên dịch raw template source trong một engine mạnh. Nếu cần template engine, áp capability allowlist, sandbox/hardening có kiểm chứng, context DTO tối thiểu, autoescape/encoding theo ngữ cảnh, resource policy và quotas. Mọi template nên đi qua **draft → validate → preview → approve → immutable publish → authorized render → audit/revoke**, có test cross-tenant, second-order template interpretation và side effects. Nguyên tắc xuyên suốt module: **dữ liệu chưa tin cậy không được tự quyết định cú pháp thực thi, quyền truy cập hoặc tài nguyên mà interpreter được phép sử dụng**.
