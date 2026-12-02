# Template từ filename: kiểm soát template selection, path traversal và template injection

> **Chương:** File và path  
> **Bài học:** Template từ filename  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — tìm hiểu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi. Nội dung liên quan SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **filename**, **đường dẫn trên đĩa**, **template identifier**, **template source** và **data truyền vào template**.
2. Giải thích hai kiểu lỗi dễ xuất hiện khi một filename tham gia templating: **chọn nhầm template/file** do traversal hoặc cấu hình loader, và **server-side template injection (SSTI)** khi filename bị diễn giải như cú pháp template.
3. Nhận biết các nguồn filename ít tin cậy: upload `originalname`, multipart headers, URL/path/query, bản ghi DB, import manifest, webhook, queue và công cụ AI.
4. Thiết kế **server-owned template registry**, dùng enum/template ID, cố định loader roots và giới hạn biến thể như locale/theme.
5. Kiểm tra các vấn đề filename quan trọng: `../`, `..\`, absolute path, alternate separator, URL decoding, Unicode, symlink, TOCTOU, case sensitivity và path normalization.
6. Áp dụng ví dụ Python/Jinja2/Flask, Django, Node.js/Nunjucks/EJS và Java/Spring/Thymeleaf với thiết kế an toàn.
7. Đảm bảo **context-aware output encoding** khi hiển thị filename trong HTML/email mà không bao giờ compile text đó thành template source.
8. Viết unit, integration, property-based và boundary tests có môi trường giả/cô lập; đo **template thực được chọn** thay vì chỉ HTTP status.
9. Đặt file permissions, template caches, isolation và quy trình review để giảm tác động khi một lớp phòng vệ thất bại.

## 1. “Template từ filename” nghĩa là gì?

Trong ứng dụng, một tài liệu/ảnh/file thường có tên do người dùng hoặc hệ thống bên ngoài cung cấp. Tên đó có thể ảnh hưởng đến một template theo hai con đường rất khác nhau.

**Trường hợp A — filename chọn template:**

```text
HTTP upload: originalFilename = "invoice.pdf"
                  |
                  v
          chọn template tương ứng
                  |
                  v
       templates/invoice.html
                  |
                  v
             Render HTML
```

**Trường hợp B — filename là dữ liệu trong template:**

```text
HTTP upload: originalFilename = "invoice.pdf"
                  |
                  v
        render template cố định:
          "Đã nhận file: {{ filename }}"
                  |
                  v
         HTML hiển thị tên file
```

Trường hợp A là **template selection**. Trường hợp B là **data binding**; đây thường là thiết kế đúng khi chức năng chỉ cần **hiển thị tên file**.

Rủi ro đặc biệt xuất hiện nếu chương trình coi filename **vừa là đường dẫn chỉ template, vừa là template source hoặc cú pháp do template engine thực thi**. Cách phòng vệ phụ thuộc đúng ranh giới.

**Thông điệp chính:** filename từ ngoài phải là **dữ liệu**, trừ khi ứng dụng cố ý cho phép nó chọn một **ID nằm trong tập template do server sở hữu**.

## 2. Các đối tượng cần đặt tên rõ

| Khái niệm | Ví dụ | Mức tin cậy/kỹ thuật kiểm soát |
|---|---|---|
| Tên file gốc | `Báo cáo cuối năm.pdf` | User metadata; giới hạn, không tin làm path |
| Tên file lưu trữ | `7f9d...-doc.bin` | Server-generated ID/path |
| Relative path | `reports/summary.html` | Cú pháp path; không nhận raw nếu không cần |
| Template ID | `invoice_summary` | Enum/registry, server quyết định mapping |
| Template file | `templates/invoice_summary.html` | Nội dung code/template được review |
| Template source | `<h1>{{ title }}</h1>` | Cú pháp interpreter; phải từ nguồn đáng tin |
| Context value | `filename: "Báo cáo.pdf"` | Dữ liệu; encode theo output context |
| Rendered output | HTML, email, PDF/text | Cần kiểm tra XSS, content type, quyền |

Tên file không chỉ là một chuỗi ngẫu nhiên: khi đặt vào path join, template name, extension selector hoặc template compiler, nó có thể trở thành **thành phần điều khiển**.

Ngược lại, template source là một chương trình nhỏ theo ngôn ngữ của engine: nó có thể chứa expressions, includes, filters, macros và đôi khi truy cập đối tượng/tài nguyên. Không được biến một tên file từ người dùng thành template source chỉ vì tên đó “trông như text”.

## 3. Threat model: source → resolver → engine

```text
Untrusted filename / template candidate
  HTTP form, upload, JSON, DB, queue, webhook
                       |
                       v
             Application selection logic
                  /           \
                 /             \
                v               v
        ID/registry lookup   Raw path/string join
                |               |
                v               v
          Fixed template      File system / loader
                |               |
                |          Path traversal,
                |          wrong template,
                |          unexpected include
                |               |
                +-------+-------+
                        |
                        v
                  Template engine
                        |
            +-----------+-----------+
            |                       |
            v                       v
      Trusted template        Untrusted content
      + context data          compiled as template
            |                       |
            v                       v
      Expected render         SSTI / side effects
            |
            v
      Response / email / export
```

Có ít nhất ba **ranh giới tin cậy**:

1. **Đặt tên tài nguyên:** input nào được quyền quyết định template/đường dẫn?
2. **Diễn giải cú pháp:** ai được quyền định nghĩa expressions/includes trong template source?
3. **Xuất kết quả:** filename trong HTML/JS/CSS/URL/email phải được mã hóa theo context nào?

Một kiểm tra chống traversal không tự chữa SSTI, và HTML escaping không tự ngăn file path bị chọn ngoài thư mục. Cần phòng vệ ở **mọi sink**.

## 4. Nguồn filename nào là chưa đáng tin?

Các trường tên file có thể đến từ:

- `Content-Disposition` của multipart file upload, chẳng hạn `filename`.
- `req.file.originalname` hoặc các API tương đương.
- API JSON có `filename`, `name`, `template`, `documentType`.
- Query như `?file=...` hoặc URL path segment.
- CSV/XML manifest import từ đối tác.
- Database đã lưu metadata do người dùng nhập.
- Queue/job payload từ một workflow cũ.
- File watcher, object storage keys hoặc webhook events.
- Ảnh/tài liệu do công cụ AI/LLM trả về, kèm tên gợi ý.
- Tên file trong ZIP/TAR archive entries.

**Không suy rằng filename đến từ DB hoặc object storage là trusted.** Việc lưu metadata bằng prepared statement chỉ bảo vệ SQL sink; giá trị đó vẫn có thể ảnh hưởng loader hoặc template compiler trong bước sau.

Một user có thể cung cấp tên file hôm nay nhưng chỉ sau nhiều ngày, một scheduled report/email job mới sử dụng nó để chọn template. Đây là **second-order template/path injection**.

## 5. Template selection không đồng nghĩa SSTI

**Template selection injection/path traversal** xảy ra khi input ảnh hưởng **template nào được nạp**. Ví dụ ứng dụng chỉ nên dùng `invoice.html` nhưng nhận raw `templateName` từ request.

**SSTI** xảy ra khi dữ liệu ngoài bị đưa vào **template source** rồi được engine diễn giải thành expressions/logic, thay vì đi vào context variables.

| Hành vi | Lỗi có thể có | Nguyên nhân |
|---|---|---|
| `render_template(userName)` | Template selection / file probing | Caller chọn template name |
| `render_template_string(userText)` | SSTI nếu userText điều khiển source | Data thành template grammar |
| `render_template("fixed.html", filename=userName)` | Thường đúng boundary | Filename là context value |
| `loader.get_template(userPath)` | Template lookup/path policy risk | Caller chọn path/resolver target |
| `Template(f"<p>{userName}</p>")` | SSTI nếu value đi vào source | String interpolation trước compile |
| `render("fixed", {filename: input})` | Data binding; vẫn cần output encoding | Server chọn template source |

**Không phải mọi template engine cho phép thực thi lệnh hay đọc file.** Impact phụ thuộc engine, object/context được expose, sandbox, filesystem permissions và cấu hình. Nhưng bất kể engine, **untrusted source** có thể thay đổi nội dung/cấu trúc output ngoài ý định.

## 6. Anti-pattern 1: chọn template bằng raw filename

Ví dụ Python/Flask cần review:

```python
from flask import request, render_template

@app.get("/preview")
def preview():
    filename = request.args["filename"]
    return render_template(filename)
```

Vấn đề:

- User được chọn **template identifier** trực tiếp.
- Template loader có thể chấp nhận các đường dẫn/namespace nằm trong search path; cần xem resolver thật.
- Caller có thể chọn một template hợp lệ nhưng **không được phép** (ví dụ trang admin/export) dù traversal bị chặn.
- Tên file có thể được chuẩn hóa khác giữa web request, framework, loader và OS.
- Một số loader chặn `..` hoặc absolute path; điều đó giảm bề mặt **nhưng không biến raw templateName thành authorized**.

Không kết luận tự động rằng tất cả giá trị `../...` đều thoát được khỏi Jinja2 `FileSystemLoader`. Các loader có cơ chế hạn chế riêng. **Lỗi thiết kế** vẫn là caller được quyết định template mà ứng dụng không hề có chính sách.

## 7. Anti-pattern 2: filename được compile thành template source

Ví dụ không an toàn về **source/data boundary**:

```python
from jinja2 import Template

def build_notice_unsafe(original_filename):
    template_source = (
        "<p>Đã nhận: " + original_filename + "</p>"
    )
    return Template(template_source).render()
```

Ở đây `original_filename` bị ghép vào **source** trước khi gọi template compiler. Nếu filename có text trùng với cú pháp template engine, engine có thể **diễn giải nó như biểu thức**, không coi nó là text hiển thị.

Mẫu đúng:

```python
from jinja2 import Environment, select_autoescape

env = Environment(autoescape=select_autoescape(["html", "xml"]))
notice = env.from_string("<p>Đã nhận: {{ filename }}</p>")

def build_notice_safe(original_filename):
    return notice.render(filename=original_filename)
```

Điểm cần phân biệt:

- `env.from_string` không tự nguy hiểm khi **chuỗi template source cố định** và do developer tạo.
- Đưa `original_filename` vào `render(filename=...)` giữ data/source separation.
- Cấu hình autoescape là lớp bảo vệ **HTML output context**; không có nghĩa filename đã hợp lệ làm path.
- Nếu kết quả không phải HTML, cần encoding đúng output format.
- Nếu muốn hiển thị filename, **không cần** và **không nên** biên dịch filename thành template.

## 8. Nguyên nhân gốc: “tên” bị nâng lên thành quyền

Trong một ứng dụng, giá trị `report.pdf` có thể vô hại khi hiển thị trong bảng. Nhưng khi sử dụng làm:

```text
templates/<filename>.html
```

nó không còn chỉ là nhãn nữa. Nó quyết định **tên tài nguyên được nạp**.

Tương tự, khi viết:

```text
templateSource = templatePrefix + filename + templateSuffix
```

filename đã trở thành một phần của **program source** mà template engine sẽ parse.

Hai trường hợp đều là lỗi **quyền điều khiển**:

- **File loader:** ai được chọn file?
- **Template engine:** ai được chọn syntax?

Input validation chỉ có tác dụng nếu đúng contract. Chẳng hạn **chặn slash** có thể giúp giới hạn filename, nhưng không kiểm soát việc một filename chứa template delimiters được compile thành source. Ngược lại, HTML escaping không thay xác minh template path.

## 9. Thiết kế mặc định: registry template do server sở hữu

Cách đơn giản và vững chắc nhất là **không nhận filename/path làm template name**.

Thay vào đó, client gửi **template ID**:

```json
{
  "format": "invoice_summary",
  "fileId": "doc_42"
}
```

Ứng dụng tự ánh xạ:

```text
invoice_summary  -> invoices/summary.html
receipt          -> invoices/receipt.html
preview          -> files/preview.html
```

Điểm bảo vệ:

1. `format` chỉ là một enum business.
2. Template path lấy từ **constant map được review**.
3. `fileId` được dùng tra metadata/tài nguyên sau **authorization**.
4. `original_filename` đi vào context như text, không tham gia chọn path.
5. Loader chỉ trỏ vào thư mục templates thuộc deployment và chỉ đọc.
6. Template include/extends cũng đến từ sources do developer kiểm soát.
7. Output dùng encoding theo HTML/email/PDF/text sink.

Registry là **policy**, không phải chỉ bảng đổi tên. Thêm một template mới cần code review và cập nhật test, thay vì mở rộng regex để chấp nhận mọi tên file.

## 10. Python: registry typed thay vì raw template name

Ví dụ:

```python
from enum import Enum
from flask import abort, render_template, request

class ViewType(str, Enum):
    INVOICE = "invoice"
    RECEIPT = "receipt"
    FILE_PREVIEW = "file_preview"

TEMPLATE_REGISTRY = {
    ViewType.INVOICE: "invoices/summary.html",
    ViewType.RECEIPT: "invoices/receipt.html",
    ViewType.FILE_PREVIEW: "files/preview.html",
}

@app.get("/files/<file_id>/preview")
def preview_file(file_id):
    # Mô phỏng: hàm này phải kiểm tra principal/tenant.
    document = load_authorized_document(file_id)

    raw_view = request.args.get("view", "file_preview")
    try:
        view = ViewType(raw_view)
    except ValueError:
        abort(400)

    template_name = TEMPLATE_REGISTRY[view]

    return render_template(
        template_name,
        filename=document.original_filename,
        size=document.size,
    )
```

Trong ví dụ:

- `load_authorized_document` là thành phần nghiệp vụ được giả định, **phải thực sự xác minh quyền**; snippet không đại diện chức năng truy cập file hoàn chỉnh.
- Template name là **hằng của server**, không do `filename` hoặc `file_id` tự sinh.
- `original_filename` chỉ là context value.
- Khi render HTML, cần cấu hình/kiểm tra autoescape của template engine.
- Nếu `view` không hợp lệ, endpoint reject; không tự tìm file theo raw string.
- Một template nằm trong registry vẫn cần **authorization** khi chứa dữ liệu có quyền cao.

Dùng enum làm cho code review dễ xác nhận “user được chọn **mục nào**” thay vì “user được cung cấp **đường dẫn nào**”.

## 11. Registry và authorization là hai lớp khác nhau

Giả sử registry có:

```text
invoice_preview -> files/preview.html
admin_export    -> admin/export.html
```

Nếu user thường được chọn `admin_export` qua một enum hợp lệ, hệ thống vẫn có thể **vi phạm quyền**, dù không có path traversal.

Do đó policy cần kiểm tra:

```text
User request (template ID)
            |
            v
Schema/enum validation
            |
            v
Action-level authorization
            |
            v
Resource-level authorization
            |
            v
Template registry lookup
            |
            v
Render trusted template with data
```

Tốt nhất chỉ expose các template IDs người dùng được phép chọn và kiểm tra quyền ở server mỗi request. **Tên template hợp lệ không phải một capability token** để truy cập dữ liệu.

Cũng cần đảm bảo view không tự đọc file hoặc gọi service bằng quyền của server chỉ vì được đưa vào context.

## 12. Khi template phụ thuộc loại file

Có use case hợp lệ: chọn template preview tùy loại file. Tuy nhiên không nên dùng raw extension làm path:

```text
original_filename = "invoice.pdf"
template = "previews/" + extension + ".html"
```

Vấn đề không chỉ là traversal:

- Extension có thể bị giả.
- Tên file có thể không có extension, nhiều dots hoặc Unicode gần giống.
- `.svg`/`.html` có risk khác khi hiển thị nội dung.
- Một loại file không có handler riêng vẫn có thể map sai template.
- File type thực tế có thể khác metadata do user cung cấp.
- Template được chọn có thể là trang ít quyền nhưng dữ liệu đưa vào lại nhạy cảm.

Thiết kế tốt:

1. Đọc/suy **kiểu tài nguyên** bằng server-controlled metadata và file inspection phù hợp.
2. Map về một **file category enum** như `IMAGE`, `PDF`, `TEXT`, `UNSUPPORTED`.
3. Map category sang template path constant.
4. Không cho extension tự quyết định quyền upload/render.
5. Render preview qua service xử lý file an toàn theo loại được hỗ trợ.
6. Giới hạn kích thước, sandbox parser và chống nội dung chủ động (HTML/SVG) riêng.

**Filename có thể là input bổ sung để phân loại, nhưng không nên là nguồn thẩm quyền duy nhất.**

## 13. Python: chọn template theo category, không theo filename

Một ví dụ ngắn:

```python
from enum import Enum

class FileCategory(str, Enum):
    IMAGE = "image"
    PDF = "pdf"
    TEXT = "text"
    OTHER = "other"

PREVIEW_TEMPLATES = {
    FileCategory.IMAGE: "preview/image.html",
    FileCategory.PDF: "preview/pdf.html",
    FileCategory.TEXT: "preview/text.html",
    FileCategory.OTHER: "preview/unsupported.html",
}

def choose_preview_template(category: FileCategory) -> str:
    if category not in PREVIEW_TEMPLATES:
        raise ValueError("Unsupported file category")
    return PREVIEW_TEMPLATES[category]
```

Điều quan trọng:

- `category` phải là kết quả **phân loại có kiểm soát** từ service, không nhận raw từ client làm authority.
- Không dựng `"preview/" + userExtension + ".html"`.
- Có một fallback constant cho các loại không hỗ trợ.
- Không cố đọc/parse file không được hỗ trợ chỉ vì template hiển thị được.
- Test đầy đủ mapping và permission.

Ví dụ này là phần **template selection**; việc kiểm tra file magic bytes, file parsing, malware scanning và quyền đọc phải được thiết kế riêng.

## 14. Path traversal: một ví dụ khác với SSTI

**Path traversal** là hiện tượng một path thành phần do người dùng kiểm soát khiến thao tác resolve đi ra ngoài thư mục dự định hoặc đến tài nguyên sai.

Ví dụ code đáng review:

```python
from pathlib import Path

TEMPLATES = Path("/srv/app/templates")

def locate_template_unsafe(user_filename: str) -> Path:
    return TEMPLATES / (user_filename + ".html")
```

Nếu hệ thống cho input chứa các path segments như `..`, backslash ở môi trường phù hợp, absolute path hoặc các biến thể chuẩn hóa, kết quả có thể không còn thuộc template resource set dự định.

**Không suy từ ví dụ rằng mọi loader sẽ mở thành công một path ngoài root.** Các template engines, OS và loader implementations có hành vi khác nhau. Vấn đề bảo mật là ứng dụng **đưa raw input vào quyết định đường dẫn**.

Để loại bỏ lớp rủi ro này trong template selection, tốt nhất vẫn là **registry constant path**. Chỉ dựa vào `path.resolve()`/`realpath()` để “sửa mọi filename” có thể tạo sai khác với policy nếu caller vẫn được phép chọn bất kỳ template hợp lệ trong root.

## 15. File inclusion: nạp template nào cũng là quyết định về quyền

Tùy template loader, một template có thể:

- `include` một partial/template khác.
- `extends` một base template.
- Import macros/functions.
- Load assets/translations.
- Truy cập context objects hoặc helpers.
- Đọc cấu hình/đường dẫn thông qua custom filters/plugins.
- Tác động cache và render output.

Vì vậy **template file** nên được coi như **mã ứng dụng đã được review** hoặc ít nhất là thành phần có quyền hơn dữ liệu thông thường.

Một filename của người dùng được dùng trong `include` có thể nguy hiểm ngay cả khi trang chính có tên hằng.

Ví dụ Jinja2 cần review:

```jinja2
{# Không nên nhận includeName tùy ý từ request. #}
{% include includeName %}
```

Tốt hơn:

```jinja2
{% include "partials/file_meta.html" %}
```

Hoặc server chọn một **partial ID từ registry đã kiểm tra**, thay vì cho user chọn include path trực tiếp.

## 16. Lớp dữ liệu trong template: filename phải được hiển thị như text

Một template HTML cố định:

```jinja2
<h1>Chi tiết tệp</h1>
<p>Tên tệp: {{ filename }}</p>
```

Nếu engine bật autoescape phù hợp cho HTML, ký tự có ý nghĩa như `<` và `&` trong filename được xử lý ở **HTML text context**, không thành markup.

Nhưng nếu template dùng filename ở:

- HTML attribute (đặc biệt URL-bearing attributes).
- Inline JavaScript.
- CSS `url()`.
- HTTP `Content-Disposition`.
- Shell command.
- SQL query.
- Template include path.

thì **HTML text escaping không phải phòng vệ cho các sink đó**.

**Không dùng `|safe` hoặc các API đánh dấu MarkupSafe cho filename do user cung cấp** nếu không có sanitizer/kiểm soát rõ theo context, bởi chúng có thể làm bỏ qua HTML escaping.

## 17. Khác nhau giữa loader lookup và compile template string

Một API thường có hai dạng:

| Tác vụ | Ví dụ | Rủi ro nếu input từ user |
|---|---|---|
| Nạp template theo tên | `get_template(name)` | Untrusted template selection |
| Compile từ string | `from_string(source)` | SSTI nếu source bị user điều khiển |
| Render template cố định | `get_template("fixed.html").render(context)` | Boundary đúng nếu context an toàn |
| Chọn partial | `include dynamicName` | Include selection theo dữ liệu |
| Render filename string làm source | `Template(filename).render()` | Filename thành code template |
| Ghi file output | `open(outputFilename)` | File path/overwrite risks riêng |

Một bản vá cho `get_template(userName)` là registry template ID; một bản vá cho `from_string(userText)` là **không compile userText**, mà bind nó làm context value.

**Không đánh đồng “đã sanitize filename” với “được phép compile filename thành template source”.** Quyền định nghĩa source vẫn không nên được cấp cho người dùng khi tính năng chỉ là hiển thị.

## 18. Canonicalization: nhiều biểu diễn của cùng một path

Một path có thể thay đổi qua nhiều bước:

```text
HTTP encoded input
      |
      v
URL decode
      |
      v
Unicode normalization (nếu có)
      |
      v
Split path segments / join
      |
      v
Filesystem resolve
      |
      v
Symlink resolution / open
```

Các trường hợp phải xem xét theo platform/loader:

- `../` và `..\`.
- Dấu slash/backslash hỗn hợp.
- Absolute path, drive letter hoặc UNC path trên Windows.
- Dấu chấm/space cuối tên ở một số Windows APIs.
- Percent-encoded separators (nếu tầng HTTP/router decode).
- Unicode lookalike characters, normalization forms.
- Case-sensitive/case-insensitive filesystem.
- Symbolic links hoặc mount points.
- File system race giữa kiểm tra và mở.

**Không áp cùng một giả định cho mọi OS.** Backslash không phải path separator trên POSIX thông thường, nhưng có thể là separator trên Windows và có cách xử lý riêng ở một số loader/framework.

Đặc biệt, không validate **raw encoded string** rồi dùng **decoded string** khác để mở file; đó là kiểm tra một giá trị nhưng sử dụng giá trị khác.

## 19. Vì sao “chặn ../” không đủ?

Một số code cố “chặn traversal” bằng cách tìm substring:

```javascript
if (filename.includes("../")) {
  throw new Error("Not allowed");
}
```

Các vấn đề:

1. Không giải thích được Windows path semantics.
2. Không xét absolute path/drive/UNC.
3. Có thể bỏ qua chuỗi được decode sau.
4. Không xét symbolic links.
5. Có thể bị lỗi khi normalize/join nhiều lần.
6. Không phân biệt **filename metadata** và **template name**.
7. Không ngăn caller chọn một template khác **hợp lệ trong root** nhưng vượt quyền.
8. Không xử lý `Template(filename)`/SSTI nếu filename được compile.

**Registry ID** loại bỏ nhu cầu phân tích các biểu diễn traversal trong quyết định template path. Path validation vẫn cần cho chức năng quản lý file thật, nhưng không nên biến template name thành một arbitrary file path API.

## 20. Base directory containment: khi nào vẫn cần?

Trong một chức năng file access thật, ứng dụng đôi khi phải resolve **relative path** từ user vào root đã quy định. Khi đó có thể kiểm tra containment sau khi resolve:

```python
from pathlib import Path

ROOT = Path("/srv/app/allowed").resolve(strict=True)

def resolve_user_relative_path(relative: str) -> Path:
    if not isinstance(relative, str) or not relative:
        raise ValueError("Invalid path")

    candidate = Path(relative)
    if candidate.is_absolute():
        raise ValueError("Absolute path not allowed")

    resolved = (ROOT / candidate).resolve(strict=True)

    if not resolved.is_relative_to(ROOT):
        raise ValueError("Path outside allowed root")

    return resolved
```

**Giới hạn quan trọng:**

- `Path.is_relative_to` yêu cầu Python version phù hợp; đây là kiểm tra **path components**, không phải raw string prefix.
- `resolve(strict=True)` yêu cầu path tồn tại; với file chưa tồn tại cần một chiến lược khác.
- `Path.resolve` có thể theo symlinks ở thời điểm kiểm tra.
- **TOCTOU race:** giữa bước kiểm tra và mở, symlink/đường dẫn có thể bị đổi nếu attacker có quyền sửa filesystem.
- Một file **nằm trong ROOT** vẫn không nhất thiết được phép cho user đó.
- Nếu nhiệm vụ chỉ chọn template, **không cần cho user nhập relative path**; dùng template registry.

Do đó đây là minh họa containment cho file API, **không phải lý do tiếp tục dùng raw filename để chọn template**.

## 21. Symlink và TOCTOU: path hợp lệ tại thời điểm kiểm tra có thể đổi

Tình huống khái niệm:

```text
App kiểm tra:
 /srv/app/allowed/public/report.html
              |
              v
 Kết luận file nằm trong root
              |
              v
 Attacker có quyền sửa symlink/đường dẫn
              |
              v
 App mở path sau khi thư mục đã đổi
              |
              v
 File thực mở có thể khác target đã kiểm tra
```

**TOCTOU** (time-of-check to time-of-use) là lỗi khi **điều kiện đã kiểm tra không còn đúng lúc dùng tài nguyên**.

Phòng vệ tùy môi trường:

- Templates nên nằm trong **deployment read-only**, không ở cùng cây upload user-writable.
- App chỉ tải template từ **registry** và loader được cấu hình cố định.
- Không cho user sửa/symlink vào thư mục templates.
- Với file operations đối kháng cao, dùng **directory file descriptors/handle-relative open** và các API chống follow symlink hoặc resolve dưới root khi platform hỗ trợ.
- Kiểm tra quyền trên file đã mở, không chỉ path string trước khi mở.
- Nếu cần atomic publish, dùng temp file/rename và quyền thư mục hạn chế.
- Test race trong sandbox, nhưng không tuyên bố `resolve()` đơn lẻ đã chống được TOCTOU.

Một loader nằm trên filesystem chỉ đọc giúp giảm mạnh bề mặt **user-modified symlink**, nhưng vẫn cần authorization để không expose templates/partials nhạy cảm.

## 22. Windows, POSIX và path separators

Ví dụ filename từ người dùng:

```text
report.html
folder/report.html
folder\report.html
C:\folder\report.html
\\server\share\report.html
../report.html
```

Không phải mọi chuỗi có cùng ý nghĩa trên mọi OS:

- Trên POSIX, `/` là separator chính; backslash thường là ký tự trong filename.
- Trên Windows, `\` và `/` có thể được nhận làm separators ở nhiều API; drive-qualified và UNC paths có nghĩa riêng.
- Một số Windows filesystems/APIs xử lý trailing dots/spaces hoặc reserved device names khác với POSIX.
- Container Linux và host Windows có thể có bước chuyển đường dẫn ở framework/build tools.
- Template loader có thể cố tình dùng `/` như **template name separator độc lập với OS**, không giống trực tiếp `path.join`.

Vì vậy, nếu sản phẩm yêu cầu một **filename metadata đơn giản**, hợp đồng nên từ chối cả `/` lẫn `\`, control characters và các tên đặc biệt theo OS mục tiêu.

Nếu yêu cầu một template ID, còn đơn giản hơn: chỉ cho các giá trị enum như `invoice`, `preview`, `receipt` — không có separator nào được phép.

## 23. Unicode filename: có ích cho hiển thị, không dùng làm quyền

Tên file tiếng Việt có thể chứa:

```text
Báo cáo năm 2026.pdf
Hóa đơn số 001.pdf
Tài liệu hợp đồng.txt
```

Unicode là tính năng hợp lệ, nhưng xét security:

- Cùng một tên nhìn thấy có thể có nhiều dạng normalization.
- Một số ký tự gần giống dấu slash, dot hoặc chữ Latin.
- Case folding có thể phụ thuộc filesystem và ngôn ngữ.
- Một số ký tự điều khiển/định hướng text có thể gây nhầm lẫn UI hoặc logs.
- Độ dài theo **bytes/code points/grapheme clusters** khác nhau.
- Archive extraction hoặc export filenames có giới hạn OS riêng.

Cách tách trách nhiệm:

1. **Presentation filename:** lưu và hiển thị tên gốc sau validation, theo Unicode policy.
2. **Storage filename/key:** server tạo ID an toàn, độc lập tên gốc.
3. **Template selection:** server chọn từ registry, không suy bằng string manipulation trên Unicode filename.
4. **Download header:** dùng `Content-Disposition` serializer theo chuẩn cho tên Unicode.
5. **Logs:** escape controls và giới hạn độ dài.

Đừng cố biến một tên Unicode hiển thị thành template name bằng “bỏ dấu, đổi thành slug” rồi mặc định collision-free và authorized.

## 24. Uploaded filename không phải đường dẫn lưu trữ đáng tin

Ví dụ Node/Express với middleware upload:

```javascript
// req.file.originalname là metadata từ client.
const nameFromClient = req.file.originalname;
```

**Không nên**:

```javascript
const template = "templates/" + nameFromClient + ".ejs";
res.render(template, data);
```

hoặc:

```javascript
const output = path.join(uploadDir, nameFromClient);
fs.writeFileSync(output, fileBytes);
```

nếu không có chính sách path an toàn cho chức năng file write. Hai sink khác nhau:

- `res.render`: user có thể ảnh hưởng template selection.
- `fs.writeFileSync`: user có thể ảnh hưởng đường dẫn ghi file.

Thiết kế tốt:

- Tạo `storageId` bằng server.
- Lưu bytes dưới key/path do server chọn.
- Lưu tên gốc như metadata.
- Lưu `documentType`/`category` có schema riêng.
- Dùng category/template registry để render preview.
- Áp upload limits, quyền đọc/ghi, scan/parsing policy và authorization.

**Không dùng tên file gốc làm template identifier hoặc storage path chỉ vì upload middleware cung cấp nó.**

## 25. Node.js: template registry cho Express + EJS

Giả sử Express có EJS templates đã được cài đặt từ deployment:

```javascript
const TEMPLATE_VIEWS = new Map([
  ["preview", "files/preview"],
  ["receipt", "files/receipt"],
  ["summary", "files/summary"]
]);

app.get("/documents/:documentId/view", async (req, res) => {
  const document = await loadAuthorizedDocument(
    req.user,
    req.params.documentId
  );

  const viewId = req.query.view ?? "preview";

  if (typeof viewId !== "string") {
    return res.sendStatus(400);
  }

  const view = TEMPLATE_VIEWS.get(viewId);
  if (!view) {
    return res.sendStatus(400);
  }

  return res.render(view, {
    originalFilename: document.originalFilename,
    size: document.size
  });
});
```

Các thành phần cần có trong project thật:

- `loadAuthorizedDocument` trả dữ liệu sau kiểm tra **actor/tenant/resource permissions**.
- `req.user` từ authentication middleware; code không tự triển khai session.
- `res.render(view, locals)` nạp template tên **hằng** từ registry.
- `originalFilename` là data, không là `view`.
- EJS escaping dùng output tag tương ứng với **HTML context**; không dùng raw output tag cho tên file.
- Nếu locals đến từ object có key đặc biệt hoặc untrusted object, dựng **object literals có schema**, không spread toàn bộ request để vô tình ghi đè render options.

**Đừng dùng `res.render(req.query.view, req.query)`**: nó trao cả template selector và render locals/options cho dữ liệu ngoài.

## 26. EJS: data output khác template source

Với một template EJS **được developer duyệt**:

```ejs
<h1>Thông tin tệp</h1>
<p>Tên: <%= originalFilename %></p>
```

`<%= ... %>` áp cơ chế escaping của EJS cho output HTML cơ bản. Cần đặc biệt cẩn trọng với output unescaped tags như `<%- ... %>` nếu dữ liệu là filename từ user.

Một anti-pattern:

```javascript
const ejs = require("ejs");

function previewUnsafe(originalFilename) {
  const source = "<p>Tên: " + originalFilename + "</p>";
  return ejs.render(source, {});
}
```

Đây là lỗi **source/data separation**: filename thành một phần của template source. Dù có chặn `../` thì source vẫn có thể chứa template syntax.

Mẫu đúng: dùng file EJS tin cậy rồi truyền `originalFilename` như một local. Nếu cần render từ string, source phải là constant, còn filename nằm trong data object.

## 27. Node.js/Nunjucks: lựa chọn template theo key đã duyệt

Nunjucks cho phép load templates, render files và render strings. Hãy tách ba thao tác:

```javascript
const nunjucks = require("nunjucks");

const env = nunjucks.configure("/srv/app/templates", {
  autoescape: true,
  noCache: false
});

const VIEWS = Object.freeze({
  preview: "files/preview.njk",
  summary: "files/summary.njk"
});

function renderDocument(viewId, filename) {
  if (typeof viewId !== "string" ||
      !Object.prototype.hasOwnProperty.call(VIEWS, viewId)) {
    throw new Error("Invalid template ID");
  }

  return env.render(VIEWS[viewId], {
    filename
  });
}
```

Điểm bảo vệ:

- `VIEWS` là object server-owned; `hasOwnProperty` tránh lookup qua prototype.
- `env.render` chỉ nhận template name từ registry.
- `filename` là data, không phải template source.
- `autoescape: true` phù hợp khi output là HTML; không thay URI/CSS/JavaScript context policies.
- `nunjucks.configure`/loader roots phải được triển khai trên path **read-only** và phù hợp môi trường.

Tránh `env.render(req.query.template, req.query)` hoặc `env.renderString(req.query.filename, ...)` trừ khi sản phẩm thực sự là **template editor có sandbox và phân quyền riêng**.

## 28. File extension của template không phải detector bảo mật

Template files có thể có suffix:

```text
.html
.jinja2
.j2
.ejs
.njk
.mustache
.hbs
.thymeleaf
```

Không nên chỉ kiểm tra:

```javascript
if (userTemplateName.endsWith(".html")) {
  // Cho nạp.
}
```

Tại sao?

- Extension không xác định ownership/trust.
- Một path `secret.html` vẫn có thể nằm trong template search root nhưng không được phép render cho user.
- Symlink hoặc loader alias có thể trỏ tới template khác.
- Compile source của một `.html` vẫn có thể xử lý expressions tùy engine.
- Template engine mode và autoescape không nhất thiết chỉ dựa vào extension do user gửi.
- Nội dung template không trở thành an toàn nếu tên đuôi hợp lệ.

**Server registry + filesystem ownership + output context** quan trọng hơn việc chỉ kiểm tra đuôi file.

## 29. Jinja2 FileSystemLoader: cố định root và quản lý namespace

Jinja2 có thể nạp template từ `FileSystemLoader`. Ví dụ:

```python
from jinja2 import Environment, FileSystemLoader, select_autoescape

env = Environment(
    loader=FileSystemLoader("/srv/app/templates"),
    autoescape=select_autoescape(["html", "xml"]),
    enable_async=False
)

APP_TEMPLATES = {
    "preview": "files/preview.html",
    "summary": "files/summary.html",
}

def render_view(view_id, context):
    try:
        template_name = APP_TEMPLATES[view_id]
    except KeyError:
        raise ValueError("Unsupported view ID") from None

    return env.get_template(template_name).render(**context)
```

Jinja2 loaders có những kiểm tra riêng đối với path components; không nên mô tả chúng như `open(ROOT / rawName)` thuần túy.

Tuy nhiên, **đừng dựa vào loader để thực thi authorization**:

- Nó không biết user được xem loại tài liệu nào.
- Có thể có templates nội bộ trong cùng search root.
- Một custom loader có thể có semantics khác.
- Include/extends/import có thể truy cập template khác trong namespace được loader cho phép.
- Search roots có thể thay đổi qua deployment; cần review/kiểm thử.
- Nếu templates có user-writable sources, cần mô hình tin cậy và sandbox riêng.

Với chức năng thông thường, template source phải thuộc **ứng dụng và được kiểm soát phiên bản**, không phải metadata upload.

## 30. Python/Jinja2: đừng tin custom loader hoặc dynamic include

Một số hệ thống sử dụng nhiều loader:

- `FileSystemLoader` cho templates trên đĩa.
- `PackageLoader` cho templates đóng gói trong package.
- `ChoiceLoader`/`PrefixLoader` cho nhiều namespaces.
- Custom loader đọc từ database, object storage hoặc service ngoài.

Khi filename hoặc `templateName` do user điều khiển, loader có thể trở thành **capability boundary**:

```text
User-controlled templateName
              |
              v
        ChoiceLoader
        /          \
       v            v
   App files     DB/user templates
       |            |
       +------v-----+
              |
              v
         Jinja2 engine
```

Cách kiểm soát:

1. Registry xác định **template source nào** được dùng cho từng feature.
2. Custom loader không được tự fallback sang nơi user-writable nếu primary lookup thất bại.
3. Tách environment/loader của **trusted templates** khỏi hệ **user-authored templates**.
4. Dynamic `include`/`extends` phải đi qua template names đã duyệt.
5. Không cấp object/context có quyền cao cho user-authored templates.
6. Giới hạn render size/time/loops nếu cho phép template editing như một tính năng.
7. Test resolver behavior khi template ID không tồn tại, sai namespace hoặc trùng tên.

**Template loader là một subsystem có quyền**, không phải một hàm path join vô hại.

## 31. Django: template name phải được chọn từ policy

Django có API `render(request, template_name, context)`, nơi `template_name` xác định template sẽ dùng. Không nên đưa raw file metadata vào tham số này.

Ví dụ:

```python
from django.http import HttpResponseBadRequest
from django.shortcuts import render

VIEWS = {
    "preview": "files/preview.html",
    "summary": "files/summary.html",
}

def document_view(request, document_id):
    # Phải kiểm tra user/tenant/document permissions.
    document = get_authorized_document(
        request.user, document_id
    )

    view_id = request.GET.get("view", "preview")
    template_name = VIEWS.get(view_id)

    if template_name is None:
        return HttpResponseBadRequest("Invalid view")

    return render(request, template_name, {
        "filename": document.original_filename,
        "size": document.size,
    })
```

Lợi ích:

- `template_name` chỉ nằm trong registry phía server.
- `filename` là context data để hiển thị, không là template source.
- Django templates thông thường có autoescaping khi render HTML; không dùng filter đánh dấu safe cho filename tùy ý.
- `get_authorized_document` phải thực thi authorization, không chỉ kiểm tra tài liệu có tồn tại.
- Không dùng `request.GET.get("template")` rồi truyền nguyên vào `render`.
- Không cho người dùng chỉ định arbitrary template backend/loader bằng tên file.

Nếu ứng dụng có nhiều tenant hoặc site themes, mỗi tenant vẫn phải bị giới hạn trong **tập template đã phê duyệt theo entitlement**, không phải được cung cấp path string.

## 32. Django: dynamic include, filters và autoescape

Trong template Django, một biến có thể được dùng để chọn partial:

```django
{% include include_name %}
```

Cách viết đó đáng review nếu `include_name` đến từ request/file metadata. Một partial hợp lệ về path có thể hiển thị nội dung không đúng quyền hoặc sử dụng helpers ngoài mục đích.

Thiết kế thay thế:

```django
{% include "partials/document_metadata.html" %}
```

Nếu sản phẩm phải chọn partial theo loại tài liệu, controller tạo `include_name` từ registry constant đã qua kiểm tra, **không từ raw original filename**.

Về output:

```django
<p>Tên file: {{ filename }}</p>
```

Django autoescape ở ngữ cảnh HTML cơ bản giúp ngăn markup từ filename được hiểu như HTML. Tuy nhiên:

- Dùng `safe` không đúng lúc có thể bỏ qua escaping.
- Output trong `href` vẫn cần URL scheme/origin policy.
- JS/CSS inline có parser riêng; HTML escaping không bảo đảm đúng mọi context.
- Template user-editable phải có **mô hình tin cậy** riêng, không được tự động gọi “an toàn vì Django”.

## 33. Java/Spring MVC + Thymeleaf: view name là quyết định server

Trong Spring MVC, một controller có thể trả về **view name** để hệ thống resolve template, tùy cấu hình ViewResolver.

Ví dụ anti-pattern:

```java
@GetMapping("/document/preview")
public String preview(
        @RequestParam String filename,
        Model model) {

    model.addAttribute("filename", filename);

    // Không dùng filename từ request để chọn view.
    return "documents/" + filename;
}
```

Vấn đề:

- `filename` ảnh hưởng lựa chọn view/template.
- ViewResolver prefix/suffix có thể biến tên view thành path ngoài dự kiến hoặc mapping sai.
- Tùy engine/version, view names có cú pháp đặc biệt; nguy cơ khác với path traversal thuần.
- Một view hợp lệ nhưng nhạy cảm cũng không tự được phân quyền.

Cách tốt hơn là controller trả tên view cố định:

```java
@GetMapping("/documents/{id}/preview")
public String previewDocument(
        @PathVariable String id,
        Principal principal,
        Model model) {

    Document document = documents.loadAuthorized(
        principal, id
    );

    model.addAttribute(
        "filename", document.getOriginalFilename()
    );
    model.addAttribute("size", document.getSize());

    return "documents/preview";
}
```

Snippet giả định một `Document` và service `documents` đã được định nghĩa, cùng security middleware thực tế.

Trong template Thymeleaf:

```html
<p th:text="${filename}">Tên file</p>
```

`th:text` dùng cho text output có escaping theo engine; không chuyển raw filename thành template expression hoặc dynamic template name.

**Tránh nối input vào view/template expression**. Những cơ chế expression preprocessing, dynamic fragments và SpEL/OGNL có chính sách riêng theo engine/version; cần review kỹ khi user-controlled data có thể đi vào **expression source**.

## 34. Java/Thymeleaf: text data khác expression source

Một template đáng tin có thể dùng:

```html
<p th:text="${filename}">Tên</p>
```

Ở đây `filename` là **biến trong model**.

Một anti-pattern ở lớp ứng dụng là tự xây template markup:

```java
// Cần review: user input trở thành source markup/expression.
String templateSource =
    "<p th:text=\"...\">" + originalFilename + "</p>";
```

Nếu source động đó được nạp vào template engine và có cú pháp đặc biệt, data/source boundary có thể bị phá. Không nên khẳng định chỉ đoạn string concatenation là đã thực thi code; phải có **bước compile/render như template source**.

Phòng vệ:

- Chọn view do server định.
- Model attributes chứa dữ liệu.
- Không cho caller chọn raw template expressions, names hoặc includes.
- Tối thiểu hóa helpers/beans/capabilities exposed cho template engine.
- Dùng `th:text` cho text, tránh `th:utext` cho dữ liệu người dùng trừ khi đã có policy HTML sanitization rõ.
- Test cả path của controller và nội dung HTML output.

## 35. Handlebars/Mustache: template source phải là mã tin cậy

Các engine logic-light như Handlebars/Mustache vẫn có phân biệt:

- **Compile source:** parse syntax template.
- **Render context:** thay placeholders bằng dữ liệu.

Một ví dụ Handlebars:

```javascript
const Handlebars = require("handlebars");

const safeTemplate = Handlebars.compile(
  "<p>Tên file: {{filename}}</p>"
);

function renderFilename(name) {
  return safeTemplate({ filename: name });
}
```

Với cơ chế escaping thông thường của Handlebars, `{{filename}}` được render thành text escaped cho HTML.

Điểm tránh:

- Không compile `name` như template source.
- Không xây source bằng cách nối text chưa tin cậy.
- Cẩn trọng với output không escape như **triple braces**, `SafeString` hoặc helpers trả markup.
- Helpers/partials do developer tạo có thể truy cập tài nguyên hoặc làm side effects; giới hạn quyền tương ứng.
- Filename trong URL/JS/CSS cần context-specific policy, không chỉ HTML escaping mặc định.

Một template engine ít tính năng hơn có thể giảm blast radius, nhưng không thay security review ở **template lookup, output và business authorization**.

## 36. Locale và theme: chọn biến thể theo enum thay vì nối path tùy ý

Một ứng dụng có thể có hai chiều:

```text
locale: vi | en
theme: light | dark
```

Không nên xây:

```text
templates/<raw-locale>/<raw-theme>/<filename>.html
```

Thiết kế registry với tổ hợp được phép:

```python
VIEWS = {
    ("vi", "light"): "pages/vi_light.html",
    ("vi", "dark"):  "pages/vi_dark.html",
    ("en", "light"): "pages/en_light.html",
    ("en", "dark"):  "pages/en_dark.html",
}

def select_page(locale, theme):
    try:
        return VIEWS[(locale, theme)]
    except (KeyError, TypeError):
        raise ValueError("Unsupported page variant") from None
```

Nếu phải chọn theo **nhiều chiều** như tenant, documentType, channel, version:

1. Validate mỗi chiều theo schema.
2. Check permission/entitlement của tenant.
3. Resolve tuple thành một **cấu hình hằng có version**.
4. Không tự tìm template path khi tuple không tồn tại.
5. Fallback về template mặc định **được server quyết định**, không raw string.
6. Có test tất cả tổ hợp hợp lệ và bị cấm.

**Nhiều lựa chọn không buộc hệ thống phải nhận arbitrary file path.**

## 37. Template name không phải URL và cũng không phải storage object key

Các chuỗi sau trông giống nhau nhưng do các resolver khác nhau xử lý:

```text
Template name:  files/preview.html
URL path:       /files/42/preview
Storage key:    tenant_5/docs/42
Filesystem:     /srv/app/templates/files/preview.html
```

Không được dùng một validator "trông như path hợp lệ" làm chứng nhận đủ cho mọi sink.

- URL path cần routing, path segment encoding và authorization.
- Storage key cần object namespace và bucket authorization.
- Filesystem path cần confinement/symlink/TOCTOU policy.
- Template name cần **template registry, loader policy và quyền render**.
- Download filename cần MIME/HTTP `Content-Disposition` encoding, không phải template path.

Sử dụng **kiểu dữ liệu khác nhau** ở codebase (ví dụ `TemplateId`, `DocumentId`, `StorageKey`, `DisplayFilename`) làm giảm khả năng vô tình truyền một raw string sang sink sai.

## 38. Phân biệt output filename với input template selection

Một workflow xuất báo cáo có thể:

1. Chọn template `invoice.html`.
2. Render báo cáo thành PDF.
3. Đặt tên file tải về `Hoa_don_42.pdf`.

**Input template** và **output filename** là hai quyết định tách biệt.

Mẫu tốt:

```text
Authorized document type
        |
        v
Fixed template registry
        |
        v
PDF renderer
        |
        v
Server-assigned output filename
        |
        v
Content-Disposition filename*
```

Không nên để một tên output do user nhập khiến renderer **chọn template** hoặc **ghi file** theo arbitrary path.

Ngay cả khi user được đặt tên tệp sau khi export, server vẫn phải:

- Không ghi file đè lên path tùy ý.
- Có output filename policy.
- Dùng storage key do server quyết định.
- Dùng serializer cho HTTP download header.
- Kiểm tra quyền với nội dung export.
- Giới hạn PDF rendering resources.

## 39. Quản lý filename gốc khi tải xuống

Tên file từ upload có thể chứa Unicode và khoảng trắng. Khi gửi file xuống browser, không nên nối trực tiếp:

```text
Content-Disposition: attachment; filename="<raw filename>"
```

bằng HTTP header string thủ công.

Thay vào đó:

- Lấy tên hiển thị đã qua **metadata validation**.
- Nếu cần, server chọn extension dựa vào loại nội dung thực.
- Dùng header serializer/framework API chuyên dụng; với Unicode, cơ chế `filename*` có cú pháp riêng.
- Từ chối control characters/length bất thường và path separators khi dùng như filename đơn giản.
- Không dùng filename để chọn file cần tải; dùng **document ID đã xác thực quyền**.
- Không tự nhận HTTP header escaping là đủ cho HTML/template source context.

**Template từ filename** thường đi cùng tính năng download/preview. Phải bảo vệ **cả đường render và đường trả file**.

## 40. Filename trong HTML attribute hoặc URL

Một template HTML có thể đặt filename ở một thuộc tính:

```html
<a href="/downloads/42">Tải tài liệu</a>
```

Đây là mẫu tốt hơn việc tự nối filename thô vào URL:

```text
href = "/downloads/" + originalFilename
```

Khi một value phải đi vào URL:

1. Ưu tiên **resource ID** đã được server cấp.
2. Nếu bắt buộc dùng filename làm path segment, encode đúng **URL path component**; không cho nó quyết định route/host.
3. Kiểm tra permission ở endpoint tải xuống.
4. Với external URLs, kiểm tra scheme/origin/path/redirect policy.
5. Dùng HTML attribute escaping đúng context khi render.
6. Không tin extension làm MIME type/active content policy.

**HTML escaping không đủ để kiểm soát URL scheme**; tương tự URL encoding không ngăn template source injection nếu filename bị compile làm template code.

## 41. Filename trong JavaScript/CSS: nhiều parser nối tiếp nhau

Một filename có thể được render vào inline JavaScript:

```html
<script>
  // Sai hướng nếu nối raw filename trực tiếp vào JS source.
</script>
```

Hoặc đi vào CSS `url()`. Những sink này có parser khác với HTML text context.

Phòng vệ:

- Tránh tạo inline scripts từ filename; dùng JSON serialization vào thẻ chứa dữ liệu với bảo vệ embedding phù hợp, hoặc `data-*`/DOM APIs và đọc như text.
- Với JavaScript, dùng framework binding và DOM safe sinks như `textContent`.
- Với CSS, không nối filename thành raw CSS source; dùng asset ID/allowlist hoặc typed style property với resource URL policy.
- Với `<img src>`, URL cần nguồn được duyệt; file upload không tự được phép trở thành arbitrary resource URL.
- Nếu dữ liệu được đưa qua **nhiều parser** (template → HTML → JS), phải giữ đúng encoding/serialization ở **mỗi ranh giới**.

**Không dùng một hàm `escapeFilename` áp cho tất cả HTML, JavaScript, CSS, URL, SQL và shell.**

## 42. Template sandbox không thay việc giữ source tin cậy

Một số template engines có sandbox mode, restricted environment hoặc expression limits. Chúng có thể giảm khả năng truy cập object/method/tài nguyên.

Tuy nhiên:

- Template source do attacker kiểm soát vẫn có thể làm hỏng output, tốn CPU/memory hoặc đọc những data exposed trong context.
- Sandbox có scope và lịch sử thay đổi theo phiên bản/thư viện.
- Custom helpers/extensions có thể mở capability ngoài sandbox tưởng tượng.
- Một template được chọn sai vẫn có thể hiển thị data nhạy cảm dù không có code execution.
- Không có sandbox nào thay authorization đối với document/tenant.
- Một template engine có ít tính năng vẫn có thể có loops/partials gây tài nguyên không giới hạn.

Nếu sản phẩm thực sự là **template editor cho user**, phải thiết kế như **một tính năng chạy chương trình hạn chế**: permission model riêng, sandbox, worker isolation, quotas, template review/versioning và tests.

Nếu sản phẩm chỉ muốn **hiển thị filename**, **không compile user content thành template** là giải pháp đơn giản và đúng hơn nhiều.

## 43. Templates trong database hoặc object storage

Một số ứng dụng lưu template source trong database:

```text
tenant_template_id -> template source
```

Không nên đánh đồng việc lưu source trong DB với **trusted source**. Quyền sửa một record có thể tương đương quyền thay đổi logic render.

Cần phân biệt:

- **System templates:** được review, deploy từ repository/package.
- **Partner/tenant templates:** nội dung do tổ chức khác quản lý; quyền bị giới hạn.
- **User-authored templates:** cần sandbox và môi trường an toàn nếu được phép compile.
- **Uploaded filenames:** chỉ metadata, không có quyền định nghĩa template code.

Thiết kế:

1. Lưu template ID/version/source owner.
2. Kiểm tra quyền edit/publish/use riêng.
3. Ký hoặc kiểm tra integrity theo workflow nếu cần.
4. Không fallback từ system template sang user-writable template chỉ vì trùng tên.
5. Có limits, cache isolation và audit thay đổi.
6. Không cho template import/include arbitrary file/URL.
7. Chỉ expose dữ liệu/context cần thiết.

Một truy vấn SQL được parameterize để tải template **không chứng minh template source là đáng tin khi được engine compile**.

## 44. Template cache và multi-tenant isolation

Nhiều template engines cache compiled templates theo **template name** hoặc loader key.

Nếu ứng dụng cho user điều khiển raw name hoặc tạo template source từ filename, có thể gặp:

- Quá nhiều cache entries, tốn memory.
- Cache key collisions giữa tenants.
- Render nhầm source thuộc tenant khác nếu key không đủ scope.
- Thay template trên đĩa nhưng cache chưa invalidated theo quy định.
- User-writable template shadowing system template.
- Log/metrics nhiều keys không chuẩn.
- Khó audit template nào thực sự được chạy.

Phòng vệ:

- Registry template names cố định cho system templates.
- Với tenant templates, keys phải chứa **tenant identity + template version** theo kiến trúc.
- Không dùng raw original filename làm cache key toàn hệ thống.
- Đặt cache bounds/eviction theo workload.
- Không reuse context/compiled template sai quyền.
- Thử negative cases cho hai tenants cùng có tên hiển thị giống nhau.

**Cache đúng không thay renderer authorization.** Nó chỉ giúp giữ mapping giữa đúng template source, phiên bản và context.

## 45. Remote loaders và SSRF

Một custom template loader có thể nạp template từ URL hoặc object storage. Nếu caller ảnh hưởng URL/path, rủi ro không chỉ là traversal mà còn có thể gồm:

- Truy cập mạng ngoài chính sách.
- Tải nội dung template do bên ngoài kiểm soát.
- SSRF nếu server tự kết nối tới network addresses do user chọn.
- Redirect chains vượt allowlist first hop.
- Tải nội dung lớn hoặc chậm làm nghẽn renderer.
- Rò rỉ thông tin khi request tự kèm credentials/headers.

Một đường an toàn hơn:

```text
Template ID từ API
       |
       v
Server-owned registry
       |
       v
Trusted template package / pinned object version
       |
       v
No arbitrary URL resolution
       |
       v
Template engine
```

Nếu buộc có remote templates:

1. Resolve từ ID có authorization, không arbitrary URL.
2. Restrict scheme/origin/IP/redirect destinations theo SSRF policy.
3. Verify integrity/version và owner.
4. Limit bytes/time/retries.
5. Isolate sandbox/capabilities của source đó.
6. Không cấp credentials quá rộng cho loader.
7. Test network behavior trong harness cô lập.

**Không gọi một remote loader an toàn chỉ vì HTTPS**: HTTPS xác thực kết nối tới origin, không chứng minh template source thuộc policy.

## 46. Template rendering và tài nguyên không giới hạn

Ngay cả khi template path được chọn đúng, output pipeline có thể tiêu tốn tài nguyên:

- Template loops trên list quá dài.
- Nhiều nested includes/extends.
- PDF/HTML render với media/assets phức tạp.
- Cập nhật context từ một file không giới hạn size.
- Quá nhiều preview requests.
- Template logic gọi DB/service theo từng item.
- Regex/formatting trên filename hoặc metadata lớn.
- Image/XML/SVG parsers chạy trong preview.

Phòng vệ:

- Limits cho input filename/metadata và file bytes.
- Giới hạn số row/items trong context.
- Render timeout/worker quotas khi workload đối kháng cao.
- Tối thiểu hóa template helpers có I/O.
- Cache có bounds, request rate limits.
- Tách preview worker khỏi API chính nếu cần.
- Tắt external resource fetch trong PDF renderer khi không cần, hoặc allowlist chặt.
- Không cho user sửa system template/partials.

**Chọn đúng template là cần, nhưng chưa đủ để chứng minh toàn bộ render pipeline có chi phí và quyền nằm trong ngân sách.**

## 47. Error handling: đừng in raw path hoặc template source

Một loader có thể ném lỗi:

```text
TemplateNotFound: ...
Permission denied: ...
SyntaxError in template ...
```

Không nên trả public response bao gồm:

- Absolute server filesystem path.
- Toàn bộ template search roots.
- Template source chứa nội dung nhạy cảm.
- Object storage credentials/URLs có token.
- Raw filename chưa escape trong HTML error page.
- Stack trace và thông tin versions không cần thiết.

Mẫu response:

```json
{
  "error": {
    "code": "INVALID_TEMPLATE_SELECTION",
    "message": "Không thể hiển thị tài liệu theo lựa chọn này.",
    "requestId": "opaque-request-id"
  }
}
```

Log nội bộ có thể ghi **request ID, template registry ID, loader ID, resource ID, error class, elapsed time** và kích thước; không cần raw path hoặc file content.

**Error page cũng là template/render sink.** Không chữa traversal rồi lại tạo reflected XSS bằng cách nối filename vào HTML lỗi.

## 48. Logging, metrics và điều tra bảo mật

Một hệ thống review tốt nên quan sát:

- Số lần template ID bị reject.
- Template IDs/versions được sử dụng (không log nội dung/source).
- Số lần missing template theo deployment.
- Lỗi access denied/tenant mismatch.
- Render duration/timeout theo template category.
- Số lần path-like input bị chặn (dạng metric tổng hợp).
- Cache hits/misses và mức dùng bộ nhớ.
- Lỗi chuyển mã Unicode/filename serialization.
- Tỷ lệ preview/download lỗi sau deploy.

Tránh:

- Ghi tên file raw có control characters vào log line plain text.
- Ghi token hoặc signed URL nguyên vẹn.
- Đưa raw filename vào một hệ thống tìm kiếm mà không có query binding.
- Render log dashboard bằng raw HTML.
- Dùng raw tên file làm metric label có cardinality không giới hạn.

**Template selection errors có thể là dấu hiệu cấu hình hoặc dấu hiệu request đối kháng**; metrics nên hỗ trợ phân biệt mà không làm rò rỉ dữ liệu cá nhân.

## 49. Ma trận kiểm thử theo trust boundary

| Ca kiểm thử | Điểm kiểm soát | Kỳ vọng |
|---|---|---|
| `view=preview` | Template registry | Chỉ chọn template preview |
| `view=summary` | Template registry | Chỉ chọn summary được phép |
| `view=missing` | Registry | Reject/fallback constant theo contract |
| `view=../internal` | Registry | Reject; không gọi loader với raw string |
| `view=../../...` | Registry | Reject |
| `view=/absolute/path` | Registry | Reject |
| `view` chứa `\` | Registry | Reject |
| `view` là array/object | Schema | Reject |
| Filename `report.pdf` | Context data | Hiển thị đúng |
| Filename chứa `<tag>` | HTML output | Hiển thị như text, không thành element |
| Filename chứa `{{7*7}}` | Template source boundary | Hiển thị nguyên text, không thành kết quả expression |
| Filename chứa `../report.pdf` | File metadata | Không ảnh hưởng template selection |
| Filename Unicode | Output encoding | Hiển thị đúng hoặc reject theo policy |
| File ID của tenant khác | Authorization | Reject trước render dữ liệu |
| Upload name trùng template system | Loader isolation | Không shadow template |
| Symlink trong thư mục upload | Filesystem boundary | Không làm loader nạp file ngoài policy |
| Multiple loader roots | Loader config | Chỉ namespace dự kiến được chọn |
| Remote template URL trong input | SSRF/policy | Không fetch |
| Context có HTML markup | Autoescape | Text escaped đúng context |
| Export filename có CRLF | Header serializer | Reject/escape theo field-specific API |
| Render output quá lớn | Resource budget | Bị giới hạn có kiểm soát |
| Template missing | Error handling | Không lộ server path/source |

**Một HTTP 200 không đủ là oracle.** Cần xác nhận **template thực được dùng, tài nguyên thực đã đọc, context được bind và output an toàn**.

## 50. Python pytest: kiểm tra registry không đọc raw view name

Giả định hàm `choose_preview_template` và `PREVIEW_TEMPLATES` từ phần 13:

```python
import pytest

@pytest.mark.parametrize("category,expected", [
    (FileCategory.IMAGE, "preview/image.html"),
    (FileCategory.PDF, "preview/pdf.html"),
    (FileCategory.TEXT, "preview/text.html"),
    (FileCategory.OTHER, "preview/unsupported.html"),
])
def test_category_to_template(category, expected):
    assert choose_preview_template(category) == expected

@pytest.mark.parametrize("candidate", [
    "../admin",
    "../../private/secret",
    "/etc/passwd",
    r"..\admin",
    "arbitrary.html",
    "",
    None,
])
def test_raw_template_names_not_valid_categories(candidate):
    with pytest.raises(ValueError):
        choose_preview_template(candidate)
```

**Điểm cần chú ý:** `FileCategory` là subclass của `str`, nên việc lookup trong dictionary có keys enum có thể tương đương lookup theo string value. Với hàm hiện tại, một string trùng value enum có thể được chấp nhận! Vì vậy test trên nên xác nhận contract **chỉ nhận enum thực**, không tự suy từ annotation type.

Một phiên bản policy chặt hơn:

```python
def choose_preview_template(category: FileCategory) -> str:
    if not isinstance(category, FileCategory):
        raise ValueError("Expected FileCategory")

    return PREVIEW_TEMPLATES[category]
```

Đây là ví dụ quan trọng: **type hints không tự kiểm tra runtime types** trong Python, và `str, Enum` có semantics equality/hash phù hợp với string. Nếu nghiệp vụ cần chỉ enum trusted, phải kiểm tra/convert rõ tại boundary.

## 51. JavaScript unit tests: template ID không thể chọn path

Giả định ta xuất `VIEWS` và hàm `selectTemplate`:

```javascript
const VIEWS = Object.freeze({
  preview: "files/preview.njk",
  summary: "files/summary.njk"
});

function selectTemplate(candidate) {
  if (typeof candidate !== "string" ||
      !Object.prototype.hasOwnProperty.call(VIEWS, candidate)) {
    throw new Error("Invalid template ID");
  }
  return VIEWS[candidate];
}
```

Dùng Node test runner:

```javascript
const test = require("node:test");
const assert = require("node:assert/strict");

test("approved template IDs map to exact names", () => {
  assert.equal(selectTemplate("preview"), "files/preview.njk");
  assert.equal(selectTemplate("summary"), "files/summary.njk");
});

test("raw filenames/paths cannot become template names", () => {
  const bad = [
    "../admin", "../../secret", "/absolute",
    "\\\\server\\share", "C:\\private\\file",
    "preview.njk", "prototype", "constructor",
    "__proto__", "", null, [], {}
  ];

  for (const value of bad) {
    assert.throws(() => selectTemplate(value));
  }
});
```

Test này xác nhận source-to-registry boundary. Integration test vẫn cần chứng minh controller **thực sự gọi `selectTemplate`**, không có nhánh `res.render(req.query.template)` còn sót.

## 52. Kiểm thử source/data separation: filename không được compile

Một testcase minh họa Jinja2, chạy trong môi trường test offline:

```python
from jinja2 import Environment, select_autoescape

env = Environment(
    autoescape=select_autoescape(["html", "xml"])
)

template = env.from_string(
    "<p>Tên file: {{ filename }}</p>"
)

def test_filename_stays_data():
    unusual_filename = "{{7*7}}.txt"
    output = template.render(filename=unusual_filename)

    assert "{{7*7}}.txt" in output
    assert "49.txt" not in output

def test_html_metacharacters_are_escaped():
    output = template.render(
        filename="<b>report</b>.txt"
    )

    assert "&lt;b&gt;report&lt;/b&gt;.txt" in output
    assert "<b>report</b>.txt" not in output
```

Tại sao đây là test có giá trị?

- `{{7*7}}` là **chuỗi text minh họa**, không chứa truy cập file/command hoặc tài nguyên thật.
- Nếu template được chọn là source cố định, các dấu `{{...}}` bên trong **context value** không được parse thành biểu thức template lần thứ hai.
- HTML escaping giúp đảm bảo filename không biến thành element markup trong HTML text output.
- Hai assertion đại diện cho **hai ranh giới khác nhau**: template interpreter và HTML parser.

Không cần thử các biểu thức nguy hiểm hoặc truy cập hệ thống thật để chứng minh **data không được compile**.

## 53. Integration test: xác định loader đã chọn gì

Một integration test trên Flask/Django/Express có thể **instrument template lookup** hoặc dùng templates giả có ID marker riêng:

```text
Preview template output:  data-view-id="preview"
Summary template output:  data-view-id="summary"
```

Với request:

```text
GET /documents/doc_42/view?view=preview
```

Kiểm tra:

1. Middleware xác thực tài khoản test.
2. Resource ID `doc_42` thuộc đúng tenant.
3. Registry chọn `files/preview` constant.
4. Loader không nhận raw filename/`view` làm path.
5. Output có marker của **đúng template**.
6. Filename xuất hiện như text, có contextual encoding.
7. Không có filesystem access ngoài policy.
8. Không có second render/compile của filename string.
9. Lỗi missing/invalid view không lộ stack traces.
10. Người dùng khác không được xem cùng resource nếu không có quyền.

Trong test, có thể tạo fake loader/spy ghi lại **tên template được yêu cầu**. Điều này rõ hơn chỉ assert status 200 hoặc tìm một đoạn text có thể xuất hiện ở nhiều templates.

## 54. Property-based và fuzz tests có giới hạn

Input cases đáng đưa vào một bộ generator:

- Slash và backslash ở đầu/giữa/cuối.
- `.`, `..`, dot segments lặp.
- Absolute path, drive letter và UNC.
- Unicode NFC/NFD, combining marks.
- Case variants và trailing dots/spaces.
- Template delimiters như `{{...}}`, `{% ... %}` ở dạng text vô hại.
- HTML metacharacters `<`, `>`, `&`, quotes.
- Percent-encoded delimiters trước/sau URL decoding.
- Null bytes/CR/LF/control chars.
- Very long strings, empty values, number/object/array.
- Names trùng với internal partials hoặc template ID.

Properties:

```text
For every accepted request:
  actual template name belongs to server registry
  original filename never appears as template source
  document access is authorized
  output filename is data, correctly encoded
  no unexpected filesystem/network resource is loaded

For every rejected request:
  no renderer reaches a raw template path
  no partial output or file write occurs
  error response is safe
```

Fuzz **pure selection functions** trước; integration fuzz nên dùng local staging fixture với resource limits, không dùng production hoặc những file/URL thật.

## 55. Kiểm thử symlink/path boundary trong sandbox

Nếu một ứng dụng phải dùng filesystem path API, kiểm thử containment cần chú ý:

- Path bình thường nằm trong root.
- Path trỏ ra ngoài bằng dot segments.
- Path absolute.
- Symlink nằm trong root nhưng trỏ ra ngoài.
- Symlink chain hoặc path bị thay giữa check và open.
- Filename theo Windows khi triển khai Windows.
- Path encoding/Unicode/case behavior.
- Permission denied và file không tồn tại.

**Không thử bằng cách truy cập file nhạy cảm thật.** Tạo **temporary root** và **dummy file chứa marker vô hại** trong test sandbox; chỉ assert API không mở file dummy ngoài policy.

Điều kiện race/TOCTOU khó kiểm tra bằng một unit test. Ưu tiên thiết kế **không có user-writable symlinks trong template root**, dùng handle-relative open APIs khi cần chống race thật và test bằng harness được cấp phép.

**Template registry vẫn là hàng rào chính**; symlink tests là lớp bổ sung cho các file APIs thực sự.

## 56. Case study: preview file upload cho nhiều tenant

### Bối cảnh

Một hệ thống SaaS cho phép người dùng tải tài liệu lên và xem trước.

Luồng ban đầu:

```text
User upload "invoice.pdf"
         |
         v
App lưu original_filename
         |
         v
Preview API chọn:
  "templates/" + original_filename + ".html"
         |
         v
Template engine render
         |
         v
HTML preview
```

Ứng dụng đôi khi trả lỗi template missing, đôi khi chọn sai template khi filename giống tên internal view. Một background worker khác lại ghép filename vào source của email notification.

### Root causes

1. Dùng **metadata** làm template name.
2. Không có registry chức năng.
3. Preview selection lẫn với file extension/mime classification.
4. Loader root có nhiều partial/internal templates.
5. Filename từ DB được coi là trusted trong worker.
6. Email template source được xây từ chuỗi ghép.
7. Không có test phân biệt path selection với SSTI.
8. Authorization được thực hiện thiếu nhất quán giữa tenant và preview route.

### Thiết kế mới

```text
Upload
  |
  v
Generate storage ID, save file bytes
  |
  v
Store original filename as metadata
  |
  v
Validate file type/category under server policy
  |
  v
Preview request by document ID + view enum
  |
  v
Authenticate user & authorize document/tenant
  |
  v
Select server-owned template registry entry
  |
  v
Render trusted template with:
  filename = user metadata (DATA)
  file category and safe preview URL = server data
  |
  v
HTML output with context-aware encoding
```

Notification worker dùng template email **cố định**:

```text
"File {filename} đã được tải lên"
```

trong đó `{filename}` chỉ là placeholder data được framework render/escape đúng context; không compile raw filename thành template code.

### Test hồi quy

| Ca | Kết quả mong đợi |
|---|---|
| Upload `invoice.pdf` | Lưu dưới storage ID; hiển thị tên gốc |
| Upload `../internal.html` | Không thay được template name hoặc storage path |
| Upload tên trùng partial | Không shadow system template |
| Filename có `{{7*7}}` | Hiển thị nguyên text; không evaluate |
| Filename có `<b>` | Escaped trong HTML preview |
| View ID ngoài registry | Reject 400 hoặc policy fallback |
| File ID tenant khác | Reject 403/404 theo authorization |
| Extension/MIME giả | Phân loại và xử lý theo server policy |
| Filename Unicode | Display đúng, không trở thành path |
| Template file bị xóa ở staging | Lỗi có kiểm soát, không raw fallback |
| Preview/email worker | Cùng data/source separation |
| Symlink trong upload dir | Không được loader chọn làm template |
| File quá lớn | Quota/file parser policy hoạt động |
| Render dưới tải giới hạn | Không vượt resource budgets |

### Kết luận

**Không sửa lỗi bằng cách thêm nhiều regex cấm ký tự vào filename rồi tiếp tục dùng nó làm template path.** Hãy thay đổi kiến trúc: **filename chỉ là metadata**, tài liệu được chọn bằng **resource ID đã kiểm tra quyền**, và template được chọn bằng **registry ID phía server**.

## 57. Các hiểu nhầm phổ biến

### “Chỉ cần bỏ `../` là hết path traversal”

Không. Có platform separators khác, absolute paths, normalization, symlinks, loader behaviors và authorization. Quan trọng hơn, filename không nên làm arbitrary template path ngay từ đầu.

### “Template loader đã chặn traversal thì ai chọn template cũng được”

Không. User có thể chọn một template **hợp lệ trong root** nhưng không phù hợp chức năng/quyền.

### “Template có extension .html thì chắc chắn an toàn”

Không. `.html` không chứng minh source trusted hoặc quyền được phép render; engine có thể xử lý expressions bên trong.

### “HTML escaping sẽ ngăn SSTI”

Không. SSTI xảy ra khi dữ liệu được đưa vào **template source trước khi compile**. HTML escaping giải quyết browser output context, không thay source/data separation.

### “Chỉ cần dùng sandbox template engine”

Không. Sandbox có giới hạn và phụ thuộc helpers/permissions; nếu chỉ hiển thị filename thì không nên compile nó thành template.

### “Filename lưu trong database thì đã trusted”

Không. Dữ liệu từ DB/queue vẫn có thể là input của người dùng cũ, và bị sử dụng ở sink mới.

### “Dùng `path.join` là tự chặn traversal”

Không. Join xử lý cú pháp path, không phải bộ kiểm tra containment hoặc quyền. Cần namespace/authorization và giải quyết symlink/race; template selection nên dùng registry.

### “Filename ban đầu không chứa slash nên an toàn khi làm template name”

Không đủ. Dynamic template selection có thể cho người dùng chọn internal templates, và việc compile text thành template source là rủi ro khác.

### “Nếu template render được thì file upload cũng an toàn”

Không. File content có thể cần malware scanning, parser hardening, content type policy và sandbox riêng.

### “Tất cả framework template có cùng cơ chế escaping”

Không. Context, autoescape mode, raw output helpers và engine-specific syntax khác nhau. Cần test trên runtime thực.

### “Chỉ cần kiểm tra fileId tồn tại”

Không. Tồn tại không đồng nghĩa user có quyền xem hoặc export tài liệu đó.

### “Một benchmark nhanh chứng minh template source không gây resource abuse”

Không. Cache, includes, loops, PDF renderer và external resources có thể tạo đường tốn tài nguyên khác; cần budgets và tests.

## 58. Quy trình review codebase

Khi review tính năng file preview/report/email:

1. **Tìm sources:** `filename`, `originalname`, `name`, `fileId`, `templateName`, `view`, `layout`, `theme`, manifest keys, DB/queue.
2. **Tìm template sinks:** `render_template`, `render`, `get_template`, `from_string`, `Template(...)`, `renderString`, `compile`, dynamic `include`/`extends`.
3. **Tìm filesystem sinks:** `open`, `readFile`, `writeFile`, archive extraction, storage SDK và custom loaders.
4. **Xác định source/data boundary:** có raw filename được ghép vào template source trước compile không?
5. **Xác định selection authority:** template name có đến từ server registry hay raw request/metadata?
6. **Xác định namespace:** template roots có read-only, có user-uploaded files hoặc multiple loaders không?
7. **Kiểm tra path canonicalization:** separators, absolute, Unicode, symlink, TOCTOU và decode layers.
8. **Kiểm tra resource authorization:** actor, tenant, document ID, template entitlement.
9. **Kiểm tra content classification:** file category/MIME/extension do ai quyết định?
10. **Kiểm tra output sinks:** HTML, URL, JS, CSS, email, PDF, Content-Disposition, logs.
11. **Kiểm tra template helpers:** có I/O, network, DB, filesystem, subprocess hoặc privileged objects không?
12. **Kiểm tra includes/partials:** dynamic names có thể dẫn tới internal/system templates không?
13. **Kiểm tra template cache:** keys, scope, tenant isolation, invalidation và DoS.
14. **Kiểm tra background jobs:** DB/queue file metadata có được validate lại ở lúc render không?
15. **Thêm regression tests:** accepted IDs, reject paths, filename syntax-looking text, Unicode, tenant separation.
16. **Thêm observability:** template selection errors, performance, cache, quyền.
17. **Review thay đổi loader/version/deployment:** default escaping, search paths và symlink behavior có thể đổi.

**Đừng chỉ tìm regex cấm `../`**. Cần truy vết từ input đến **resolver, compiler, output formatter và authorization**.

## 59. Checklist triển khai Template từ filename

- [ ] Phân biệt **original filename** với template ID, storage ID và filesystem path.
- [ ] Không dùng raw original filename làm tên template hoặc nguồn template.
- [ ] Template IDs được giới hạn bằng enum/registry do server quản lý.
- [ ] Template path nằm trong code/config đáng tin và được review.
- [ ] Không cho user chọn các partial/admin/internal templates ngoài entitlement.
- [ ] Kiểm tra authentication và resource-level authorization trước render.
- [ ] Tên file chỉ được truyền như context variable.
- [ ] Không ghép filename vào `from_string`/`Template(...)`/`renderString` source.
- [ ] Template source deployment là read-only; upload dir tách khỏi template root.
- [ ] Custom/multiple loaders không fallback sang user-writable namespace ngoài policy.
- [ ] Dynamic include/extends/import được kiểm soát bằng registry.
- [ ] File category được xác định từ server-controlled classifier, không chỉ extension.
- [ ] Có input type/length/Unicode/control character validation cho display filename.
- [ ] Path separators, absolute path, Windows/UNC và encoded variants được xét theo platform.
- [ ] Không dùng string prefix/`path.join` đơn lẻ để kết luận containment.
- [ ] Nếu phải mở path, giải quyết symlink và TOCTOU bằng thiết kế filesystem phù hợp.
- [ ] Storage filename/key do server tạo, không lấy raw `originalname`.
- [ ] HTML filename output được escape đúng context; không dùng raw/unescaped tags.
- [ ] Filename trong URL/JS/CSS/email/header dùng policy riêng, không reuse HTML escaping.
- [ ] Download `Content-Disposition` có serializer chuyên dụng cho filename Unicode.
- [ ] User-authored templates có sandbox, capability limits, quotas và quyền riêng.
- [ ] System template source không bị user-editable template shadow.
- [ ] Template cache có giới hạn và tách tenant/version.
- [ ] Remote template loaders không fetch arbitrary user URL; áp SSRF controls nếu có.
- [ ] Render/file conversion có body/CPU/memory/time/concurrency limits.
- [ ] Template errors không lộ root paths, secrets, source và raw user metadata.
- [ ] Logs và metrics không nhận raw filename như field label có cardinality vô hạn.
- [ ] Unit tests kiểm tra exact registry mapping và rejected paths.
- [ ] Tests chứng minh filename chứa `{{7*7}}` vẫn chỉ là text.
- [ ] Tests chứng minh HTML markup trong filename được encode trong HTML text context.
- [ ] Integration tests xác minh template thực được loader yêu cầu và file thực được mở.
- [ ] Tenant khác không thể chọn template hoặc tài liệu ngoài quyền.
- [ ] Second-order import/queue/email workflows có cùng source/data separation.
- [ ] Regression tests chạy sau nâng Jinja2/Django/Nunjucks/EJS/Thymeleaf và thay cấu hình loader.

## 60. Liên hệ các dạng injection khác

**Template từ filename** giao thoa nhiều lớp interpreter, nên mỗi sink phải có phòng vệ riêng:

| Nhóm | Ranh giới dữ liệu | Phòng vệ chính |
|---|---|---|
| **Template selection/path traversal** | Filename → template loader/path | Server-owned ID/registry, loader root, authorization |
| **Server-side template injection (SSTI)** | Filename/text → template source | Không compile data, bind context, restrict helpers |
| **File inclusion/LFI** | Untrusted path → file/template lookup | Fixed namespace, file access policy, no arbitrary paths |
| **Path traversal/TOCTOU** | Path string → filesystem object | Confinement/handle APIs, symlink controls, permission |
| **XSS/HTML injection** | Filename → browser HTML | Context-aware output encoding, safe DOM APIs |
| **CSS/URL injection** | Filename → CSS `url()`/`href` | Asset/route IDs, URL policy, CSS grammar |
| **HTTP header/CRLF injection** | Filename → `Content-Disposition` | Field-specific serializer, control/length validation |
| **SQL/NoSQL injection** | Metadata → query | Parameterized SQL/schema/DSL allowlist |
| **OS command/argument injection** | Filename → shell/CLI | No raw shell; fixed executable/argv/operand policy |
| **XML/XXE** | Uploaded XML/SVG → XML parser | Disable DTD/external resolution, resource limits |
| **Regex/ReDoS** | Filename → regex matching | Simple patterns, length limits, bounded algorithms |
| **Prompt injection** | Filename/metadata → AI/tool prompt | Data/instruction separation, tool authorization |

Một filename có thể đi qua **upload parser → DB → template loader → HTML renderer → download header → log viewer**. An toàn ở bước trước không cấp quyền cho bước sau.

## 61. Tổng kết

**Template từ filename** là bài học về việc **không trao quyền điều khiển template loader hoặc template compiler cho metadata ít tin cậy**. Cần phân biệt rõ:

- **Filename** là dữ liệu của tài liệu, thường do người dùng hoặc đối tác cung cấp.
- **Template ID** là lựa chọn nghiệp vụ có kiểm soát, được map sang template path hằng.
- **Template source** là mã/logic của hệ thống, không phải chuỗi text để chèn filename trước khi compile.
- **Render context** là nơi filename được truyền vào để hiển thị như dữ liệu, với output encoding phù hợp.

Chiến lược ưu tiên: **document ID + authorization → server-side file category/enum → trusted template registry → render filename như context data → encode theo output sink**. Khi phải xử lý file paths thật, cần containment/symlink/TOCTOU policy riêng; khi cho user tự viết template, cần sandbox và permission model riêng, không dùng cùng pipeline với system templates.

Kiểm thử phải chứng minh **template thực được chọn đúng, file thật được truy cập trong quyền, dấu template syntax trong filename không được thực thi, HTML output an toàn và không có side effects ngoài contract**. Đây là cách phòng ngừa injection theo ngữ cảnh: **dữ liệu vẫn là dữ liệu, template source và đường dẫn có quyền vẫn thuộc quyền quyết định của ứng dụng**.

