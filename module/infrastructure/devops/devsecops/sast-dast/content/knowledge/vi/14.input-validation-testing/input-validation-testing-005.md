# Template injection phía máy chủ

Một ứng dụng có thể dùng template để dựng trang HTML, email, tài liệu PDF hoặc thông báo cá nhân hóa. Bình thường, **template là cấu trúc do ứng dụng kiểm soát**, còn tên người dùng, tiêu đề đơn hàng và nội dung nhận từ API chỉ là **dữ liệu**. Rủi ro xuất hiện khi lập trình viên ghép dữ liệu không tin cậy vào **nội dung template trước khi biên dịch hoặc đánh giá**. Khi đó, những ký hiệu vốn phải hiển thị như văn bản có thể bị template engine diễn giải thành biểu thức.

Đó là **Server-Side Template Injection (SSTI)** — một lớp lỗi thuộc chủ đề **Kiểm thử đầu vào** trong module **DEVSECOPS_SAST_DAST**. Bài học hướng dẫn tìm, xác minh và khắc phục SSTI bằng cách kết hợp **phân tích mã tĩnh SAST (Semgrep, CodeQL)** với **kiểm thử động DAST (OWASP ZAP)** trong môi trường được phép. Trọng tâm là hiểu **ranh giới tin cậy** và **bằng chứng kỹ thuật**, không phải thử khai thác hệ thống ngoài phạm vi.

> **Nguyên tắc cốt lõi:** Dữ liệu của người dùng **không được trở thành mã nguồn template mà server biên dịch**. Các hàm escape HTML hay biện pháp lọc chuỗi không thay thế được thiết kế tách template tin cậy khỏi dữ liệu không tin cậy.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả SSTI, những điều kiện cần để xuất hiện và sự khác biệt với XSS, template syntax lỗi và injection vào ngôn ngữ khác.
2. Xác định **source**, **đường truyền dữ liệu**, **template compilation/evaluation sink** và **trust boundary** trong mã.
3. Nhận biết các kiểu tích hợp template thường gặp trong Python/Jinja2/Flask, Java/Spring/Thymeleaf/FreeMarker, PHP/Twig và JavaScript/Nunjucks mà không suy đoán chúng giống nhau.
4. Xây lab SSTI vô hại, tạo đối chứng “mã có lỗi” và “bản sửa”, rồi diễn giải chính xác kết quả.
5. Dùng DAST để kiểm tra **biểu thức an toàn**, phân biệt sự đánh giá ở server với phản xạ văn bản hoặc biểu thức chạy ở client.
6. Viết rule Semgrep mang tính gợi ý và sử dụng CodeQL/kiểm tra code flow để tìm đường từ input không tin cậy tới điểm biên dịch template.
7. Đề xuất cách sửa có độ tin cậy cao, thêm regression tests và đưa bước kiểm tra vào CI/CD.
8. Đánh giá rủi ro, ghi nhận false positive/inconclusive và bảo vệ dữ liệu, phiên đăng nhập trong quá trình kiểm thử.

## 1. SSTI là gì và tại sao liên quan đến đầu vào?

**SSTI** xảy ra khi dữ liệu do một tác nhân có mức tin cậy thấp hơn kiểm soát được ứng dụng **đưa vào phần cú pháp/mã của template phía server**, khiến template engine phân tích hoặc thực thi biểu thức ngoài ý định của ứng dụng.

Ví dụ cấu trúc rất đơn giản:

```text
Mục tiêu ban đầu:
  Template tin cậy: "Xin chào {{ name }}"
  Data không tin cậy: name = "Alice"
  Kết quả: "Xin chào Alice"

Thiết kế có rủi ro:
  Ghép dữ liệu vào nội dung template trước khi biên dịch
  → engine thấy chuỗi của người dùng như một phần template source
  → dấu {{ ... }} trong input có thể được đánh giá
```

Những đầu vào có thể liên quan:
- Query parameter, form field, JSON body hoặc HTTP header.
- Tên hiển thị, địa chỉ, tên tổ chức, tên sản phẩm, nội dung báo cáo.
- Mẫu email/thông báo do người dùng hoặc tenant admin lưu trong database.
- Nội dung CMS, template được đồng bộ từ kho bên ngoài, file upload.
- Dữ liệu đi qua queue/worker rồi mới được đưa vào email hoặc PDF renderer.

**Không phải cứ dữ liệu chứa dấu ngoặc nhọn là SSTI.** Cần có đường dữ liệu tới nơi **template engine thật sự phân tích nó như cú pháp**.

### 1.1. Vì sao ảnh hưởng có thể vượt quá trang HTML?

Template engine phía server có thể được cấp **context** gồm các biến, helper, đối tượng hoặc API phục vụ dựng nội dung. Tùy engine, cấu hình và quyền tiến trình, việc đánh giá biểu thức không tin cậy có thể gây:
- Kết quả hiển thị sai, làm thay đổi nội dung báo cáo/email.
- Tiết lộ biến/đối tượng được cấp vào template context.
- Truy cập trái phép dữ liệu mà tiến trình render đọc được.
- Tác dụng phụ ở mức ứng dụng hoặc sâu hơn **nếu** ngôn ngữ biểu thức và môi trường cho phép.
- Gián đoạn dịch vụ khi biểu thức hoặc render tiêu tốn tài nguyên.

**Không kết luận mọi SSTI đều dẫn tới thực thi mã hệ điều hành.** Tác động phụ thuộc khả năng của engine, các biến/hàm được cung cấp, sandbox, quyền hệ điều hành, network và kiến trúc triển khai.

### 1.2. Nhãn phân loại

SSTI thường được gắn **CWE-1336 — Improper Neutralization of Special Elements Used in a Template Engine**. Khi có thêm bằng chứng về cơ chế cụ thể, có thể cần xem các mã CWE liên quan đến code injection hoặc lộ dữ liệu. **CWE là loại điểm yếu**, không tự là CVE, điểm CVSS hoặc bằng chứng mức nghiêm trọng.

## 2. Ranh giới giữa template source và dữ liệu

Xét hai hướng tạo cùng một lời chào.

```mermaid
flowchart LR
    U["Giá trị từ HTTP request"] --> A["Ứng dụng"]
    A --> B{"Giá trị được dùng ở đâu?"}
    B -- "Biến data" --> C["Template cố định do server kiểm soát"]
    C --> D["Render giá trị như dữ liệu"]
    B -- "Ghép thành template source" --> E["Biên dịch template chứa input"]
    E --> F["Engine có thể diễn giải cú pháp do user gửi"]
    F --> G["SSTI nếu vượt ranh giới tin cậy"]
```

| Thiết kế | Ai kiểm soát template source? | Input người dùng được dùng làm gì? | Nhận xét |
| --- | --- | --- | --- |
| Template file cố định + data model | Ứng dụng/developer | Một giá trị trong context | Mẫu thiết kế nên ưu tiên |
| Chuỗi template cố định + biến truyền vào `render` | Ứng dụng | Giá trị biến | Có thể an toàn khỏi SSTI nếu không tái biên dịch data |
| Chuỗi template được nối từ input rồi biên dịch | Người dùng có ảnh hưởng cấu trúc template | Một phần source | Dấu hiệu SSTI quan trọng |
| Nội dung template lưu DB, tenant admin được sửa | Tác nhân có quyền sửa template | Toàn bộ/một phần template | Cần đánh giá trust boundary của quyền “sửa template” |
| Chọn template bằng ID từ allowlist | Ứng dụng chọn từ danh sách cố định | ID lựa chọn | Thường an toàn hơn nhận template text tùy ý |
| User chọn đường dẫn file template bất kỳ | Người dùng kiểm soát tên/đường dẫn | Tên file hoặc vị trí template | Có thể là **template path/file inclusion**; phân tích riêng |

**Câu hỏi khi review:** “Đầu vào có được dùng làm *giá trị của biến* hay thành *nguồn mà template engine phân tích*?” Đây là câu hỏi quan trọng hơn việc chỉ nhìn tên hàm `render`.

## 3. Phân biệt SSTI với XSS và những lỗi gần giống

| Khái niệm | Engine hoặc thành phần xử lý | Ranh giới bị vượt | Ví dụ hiện tượng |
| --- | --- | --- | --- |
| **SSTI** | Template engine **phía server** | Dữ liệu không tin cậy thành cú pháp template | Biểu thức trong input được server đánh giá trước khi trả response |
| **XSS** | Trình duyệt/DOM **phía client** | Dữ liệu không tin cậy thành HTML/JavaScript hoạt động | Nội dung render dưới dạng script/HTML không an toàn |
| **Client-side template injection** | Template engine chạy trên browser | Dữ liệu thành cú pháp template client | Biểu thức có thể được browser framework đánh giá |
| **SQL injection** | Database SQL parser | Dữ liệu thành cú pháp SQL | Điều kiện truy vấn thay đổi |
| **OS command injection** | Shell/command interpreter | Dữ liệu thành cú pháp lệnh | Thao tác hệ điều hành bị ảnh hưởng |
| **Template path injection** | Template loader/file resolver | Input ảnh hưởng file/template được chọn | Ứng dụng tải template ngoài allowlist |
| **Plain reflection** | HTTP response | Không nhất thiết vượt ranh giới diễn giải | Response trả nguyên văn ký hiệu `{{ ... }}` |

Một ứng dụng có thể có **SSTI và XSS trên cùng luồng**, nhưng cách sửa không giống nhau. Dùng output escaping đúng ngữ cảnh có thể giúp chống XSS; **nó không đảm bảo template source không bị biên dịch với biểu thức do người dùng đưa vào**.

### 3.1. Không nhầm đánh giá ở browser với server

Nếu request trả nguyên văn `{{ 7 * 7 }}` rồi một framework JavaScript ở client biến nó thành số, đó **chưa phải bằng chứng SSTI**. Cần kiểm:
- Response **thô** do server trả về gì?
- Biểu thức có được đánh giá trước khi browser chạy JavaScript không?
- Dữ liệu đi qua template engine server hay DOM client?
- Có lớp proxy/cache/renderer trung gian nào biến đổi response không?

DAST hoặc browser test có thể quan sát nhiều lớp; khi báo cáo phải chỉ rõ lớp nào tạo ra kết quả.

## 4. Các template engine và dấu hiệu cú pháp

Không thể dùng một biểu thức kiểm thử cho mọi hệ sinh thái.

| Công nghệ | Engine/kiểu render phổ biến | Ví dụ ký hiệu | Điều cần xác minh |
| --- | --- | --- | --- |
| **Python** | Jinja2 (Flask hoặc app dùng trực tiếp) | `{{ variable }}`, `{% ... %}` | Có gọi `from_string`/`render_template_string` với template text không tin cậy không? |
| **Python** | Django Templates | `{{ variable }}`, template tags | Ngôn ngữ biểu thức hạn chế khác Jinja2; không tự áp probe số học của Jinja |
| **PHP** | Twig | `{{ expression }}` | Context, sandbox và chỗ template được tạo từ đâu |
| **Java/Kotlin** | FreeMarker | `${variable}`, directives | Nguồn `Template`/`StringReader`, object wrapper, cấu hình và context |
| **Java/Spring** | Thymeleaf | `th:text="${name}"` trong markup server | Template file/resolver, biểu thức được ứng dụng dựng hoặc đánh giá động |
| **Java** | Velocity | Thường dùng tham chiếu dạng `$name` và directives | Template content từ nguồn nào và khả năng introspection được cấp |
| **JavaScript/Node** | Nunjucks | `{{ expression }}` | Có dùng `renderString` trên input không tin cậy không? |
| **JavaScript/Node** | EJS/Handlebars và các hệ khác | Cú pháp theo engine | Không giả định mọi engine hỗ trợ biểu thức và API giống nhau |

Một số template engine cố ý giới hạn cú pháp, có sandbox hoặc ngôn ngữ biểu thức khác. **Không suy kết quả “không trả số 49” là an toàn** nếu engine không hiểu phép nhân theo cùng cú pháp. Ngược lại, một template hợp lệ chứa `{{...}}` không chứng minh có lỗi; đó có thể là cấu trúc do developer chủ động định nghĩa.

### 4.1. Tên công nghệ không tự tạo vulnerability

Ví dụ một template Thymeleaf tĩnh chứa `th:text="${displayName}"`, controller truyền `displayName` từ request vào model. Điều đó **không tự là SSTI**: nội dung nhận từ request chỉ là giá trị của biến, chưa trở thành chuỗi biểu thức mà engine biên dịch. Cần kiểm những đường **ghép, tiền xử lý hoặc đánh giá động** mới có lý do nghi ngờ.

## 5. Lab Python/Jinja2: ví dụ nhỏ có đối chứng

Ta sẽ dùng **Python 3 + Jinja2** để thấy ranh giới template source–data. Mã chỉ hoạt động tại local, không dùng mạng, cơ sở dữ liệu hay credential. Biểu thức mẫu dùng phép tính số học vô hại, **không thử đọc file, biến môi trường hoặc thực thi lệnh**.

Giả định đã có Jinja2 trong môi trường lab riêng; nếu chưa có, cài theo cách quản lý dependency của dự án thử nghiệm. **Bài viết cung cấp mã minh họa, không tự thực thi code.**

### 5.1. Hàm sai: biên dịch chuỗi có nội dung người dùng

```python
# lab_ssti.py -- minh họa trong môi trường học tập cô lập
from jinja2 import Environment, select_autoescape

env = Environment(
    autoescape=select_autoescape(default_for_string=True)
)

def greet_unsafe(display_name: str) -> str:
    # LỖI: display_name đi vào template SOURCE trước khi compile.
    template_source = "Xin chào " + display_name
    return env.from_string(template_source).render()
```

Ở đây, `env.from_string(template_source)` là **sink biên dịch template**. Dữ liệu đến từ `display_name` có ảnh hưởng trực tiếp đến cấu trúc template.

Ví dụ input:
- Giá trị bình thường: `Alice`.
- Giá trị kiểm thử vô hại: `{{ 7 * 7 }}`.

Trong lab với Jinja2, chuỗi thứ hai có thể được engine đánh giá thành `49` khi input được biên dịch như template. **Không cần và không được suy từ hiện tượng này rằng mọi trường hợp đều có khả năng chạy mã tùy ý**.

### 5.2. Hàm đúng: template cố định, input đi qua data context

```python
def greet_safe(display_name: str) -> str:
    # Template SOURCE cố định do developer kiểm soát.
    trusted_template = env.from_string("Xin chào {{ display_name }}")

    # display_name là GIÁ TRỊ, không phải source mới được biên dịch.
    return trusted_template.render(display_name=display_name)
```

Khi `display_name = "{{ 7 * 7 }}"`, hàm an toàn **hiển thị nguyên giá trị** (theo những phép escape ngữ cảnh đầu ra phù hợp), thay vì đánh giá phép nhân. Đây là cơ chế sửa quan trọng.

### 5.3. Toàn bộ bài test đối chứng

Có thể đặt cùng hai hàm trên và bộ test sau vào file `lab_ssti.py`:

```python
import unittest

class SSTIIsolationTests(unittest.TestCase):
    def test_normal_input_still_works(self):
        self.assertEqual(greet_safe("Alice"), "Xin chào Alice")

    def test_unsafe_variant_interprets_template_expression(self):
        # Demo CHỨNG MINH hành vi lỗi của phiên bản không an toàn.
        probe = "{{ 7 * 7 }}"
        self.assertEqual(greet_unsafe(probe), "Xin chào 49")

    def test_safe_variant_keeps_expression_as_data(self):
        # Regression: nội dung user không được trở thành cú pháp template.
        probe = "{{ 7 * 7 }}"
        self.assertEqual(greet_safe(probe), "Xin chào {{ 7 * 7 }}")

    def test_safe_variant_escapes_html_for_html_context(self):
        # Autoescape là lớp bảo vệ XSS theo ngữ cảnh, KHÁC SSTI.
        value = "<em>Alice</em>"
        actual = greet_safe(value)
        self.assertIn("&lt;em&gt;Alice&lt;/em&gt;", actual)

    def test_safe_variant_accepts_literal_braces(self):
        text = "Tên hiển thị: {{ không phải cú pháp }}"
        self.assertEqual(greet_safe(text), "Xin chào " + text)


if __name__ == "__main__":
    unittest.main()
```

Khi thực hành tại lab sau khi đã ghép file đầy đủ:

```bash
python -m unittest -v lab_ssti
```

**Kỳ vọng theo mô hình minh họa:** các test pass nếu phiên bản Jinja2 và cách tạo environment tương thích. Không coi đó là lời xác nhận đã kiểm qua mọi version/template engine.

### 5.4. Diễn giải PASS của hai loại test

| Phép thử | Kết quả khi pass | Ý nghĩa |
| --- | --- | --- |
| `unsafe_variant_interprets_template_expression` | Engine đánh giá được probe vô hại | **Demo có lỗi**: điều kiện tái hiện tồn tại |
| `safe_variant_keeps_expression_as_data` | Probe vẫn là chuỗi dữ liệu | **Regression có lợi** cho thiết kế cố định template |
| `normal_input_still_works` | Tên thường hiển thị đúng | Bản sửa không phá chức năng hợp lệ |
| `escapes_html_for_html_context` | HTML đặc biệt được escape | Kiểm một yêu cầu về **XSS**, không tự chứng minh mọi ngữ cảnh an toàn |
| `accepts_literal_braces` | Dấu ngoặc nhọn hiển thị nguyên văn | Giảm nguy cơ tái diễn lỗi biên dịch input |

**Lưu ý cực kỳ quan trọng:** Test demo có thể **pass khi mã dễ bị tấn công**. Bước CI dùng để bảo vệ mã sản phẩm phải dựa trên **security invariant của bản sửa**, không biến demo “đã tạo ra lỗi” thành điều kiện phát hành.

## 6. Flask: phân biệt hai cách dùng render

Flask có hàm `render_template_string` để render từ chuỗi template. Hàm này **không tự sai** nếu template source tin cậy, nhưng đáng nghi khi source đến từ input không tin cậy.

### 6.1. Cách dùng có rủi ro

```python
# Pseudocode Flask, cố ý minh họa đường nguy hiểm.
from flask import request, render_template_string

@app.get("/greeting")
def greeting_bad():
    name = request.args.get("name", "")
    template_source = "Xin chào " + name
    return render_template_string(template_source)
```

Đường source → sink:
- **Source:** `request.args.get("name")`.
- **Propagation:** nối vào `template_source`.
- **Sink:** `render_template_string(template_source)`.
- **Điều kiện:** input thực sự đến route và engine biên dịch chuỗi đã ghép.

### 6.2. Cách dùng an toàn hơn

```python
@app.get("/greeting")
def greeting_good():
    name = request.args.get("name", "")
    return render_template_string(
        "Xin chào {{ name }}",
        name=name,
    )
```

Ở đây phần source của template do developer kiểm soát; `name` là giá trị context.

Tốt hơn trong dự án lớn là quản lý **template file có nguồn tin cậy**:

```python
from flask import render_template

@app.get("/profile")
def profile():
    name = request.args.get("name", "")
    return render_template("profile.html", display_name=name)
```

Và template `profile.html` do ứng dụng cung cấp chứa:

```html
<p>Xin chào {{ display_name }}</p>
```

Việc template file cố định giúp review và quản lý phiên bản dễ hơn. **Đừng tự động thêm `|safe` hoặc tắt autoescape** chỉ vì muốn giữ HTML trong nội dung nhập từ user; đó là một vấn đề khác liên quan output encoding/XSS.

## 7. Java/Spring: Thymeleaf và FreeMarker

### 7.1. Thymeleaf: biến model không đồng nghĩa template expression injection

Ví dụ một controller Spring MVC:

```java
@Controller
class ProfileController {

    @GetMapping("/profile")
    String profile(@RequestParam String displayName, Model model) {
        model.addAttribute("displayName", displayName);
        return "profile"; // Tên template cố định của ứng dụng.
    }
}
```

Nội dung template tin cậy:

```html
<!DOCTYPE html>
<html xmlns:th="http://www.thymeleaf.org">
<body>
  <p th:text="${displayName}">Default</p>
</body>
</html>
```

`th:text` sử dụng giá trị model và render theo semantics của Thymeleaf; không có bằng chứng input được **phân tích lại như biểu thức template**. Cần tiếp tục đánh giá **XSS/output encoding**, nhưng không gắn SSTI chỉ vì nhìn thấy `${displayName}`.

Các đường **cần kiểm tra kỹ** có thể bao gồm:
- Ứng dụng dựng một chuỗi expression/fragment từ input rồi yêu cầu engine parse.
- Template source được tải từ database hoặc nguồn mà người dùng mức quyền thấp có thể sửa.
- Code dùng biểu thức động/preprocessing mà input ảnh hưởng đến **cú pháp được engine đánh giá**.
- Template resolver cho phép chọn file/đường dẫn ngoài danh sách tin cậy.

**Không giả định** một biểu thức `${...}` trong Java string sẽ được Thymeleaf thực thi. Phải xác định API evaluator, template resolver và cách biểu thức được gọi trong phiên bản ứng dụng.

### 7.2. FreeMarker: sự khác nhau giữa template tin cậy và source từ user

Một thiết kế sử dụng file template cố định có thể gọi `Configuration.getTemplate("receipt.ftl")` rồi truyền model vào `process`. Tên template phải xuất phát từ **allowlist hoặc logic ứng dụng tin cậy**.

Đường nguy hiểm cần review, mô tả ở mức cấu trúc:

```java
// Minh họa riêng trong code review; không phải ví dụ chạy đầy đủ.
String suppliedTemplateText = requestBody.getTemplateText();

// Không nên biên dịch nội dung template do user mức quyền thấp kiểm soát.
Template template = new Template(
    "runtime-template",
    new StringReader(suppliedTemplateText),
    freemarkerConfig
);
template.process(dataModel, writer);
```

Điều quan trọng là nguồn `suppliedTemplateText` và quyền mà template được cấp khi `process`. Nếu sản phẩm cố ý cho tenant tạo template động, cần thiết kế **language subset, sandbox/capability restrictions, dữ liệu context tối thiểu và cô lập mạnh**; không giải quyết bằng cách đơn thuần chặn vài ký tự đặc biệt.

### 7.3. Vì sao không thể suy ra payload giữa các engine?

Jinja2, Thymeleaf, FreeMarker và Twig có **ngôn ngữ biểu thức, kiểu dữ liệu, object access và giới hạn khác nhau**. Cú pháp cho một engine có thể chỉ là văn bản trong engine khác. Một bài test SSTI phải:
1. Xác nhận engine dùng thật và nơi template được biên dịch.
2. Sử dụng **probe vô hại** được engine đó hỗ trợ trong **lab của dự án**.
3. So sánh response thô và đối chứng.
4. Không thử các biểu thức truy cập hệ thống, secret hoặc thực thi lệnh.

## 8. Nơi SSTI ẩn trong luồng nhiều bước

Không phải lỗi nào cũng xuất hiện ngay trong request/response.

### 8.1. Stored SSTI

```mermaid
sequenceDiagram
    autonumber
    actor U as User hoặc tenant editor
    participant A as API
    participant DB as Database
    participant W as Email/PDF worker
    U->>A: Lưu nội dung thông báo có ký hiệu template
    A->>DB: Ghi dữ liệu
    Note over DB,W: Một thời điểm khác
    W->>DB: Đọc nội dung
    DB-->>W: Chuỗi do user kiểm soát
    W->>W: Biên dịch chuỗi như template source
    W-->>A: Kết quả render / artifact
```

Nếu lỗi nằm ở worker render email/PDF, DAST chỉ gọi API lưu nội dung **có thể chưa quan sát được gì**. Cần kịch bản kiểm soát cả bước kích hoạt worker và đầu ra an toàn (email sandbox, PDF test), rồi dọn dữ liệu.

### 8.2. Môi trường thường cần kiểm

| Vị trí | Source tiềm năng | Sink cần tra cứu | Điều kiện quan trọng |
| --- | --- | --- | --- |
| Trang chào cá nhân hóa | Query/name | `from_string` hoặc tương đương | Dữ liệu có được biên dịch như source không? |
| Email giao dịch | Trường profile, nội dung thông báo | Email template renderer | Email giả, mailbox sandbox, worker queue |
| PDF hóa đơn | Tên khách, mô tả hàng | HTML/template trước PDF renderer | Output được dựng ở đâu, quyền file/worker |
| CMS/trang tùy biến | HTML block, theme, tenant config | Template loader/compiler | Ai được sửa source, isolation giữa tenant |
| Thông báo theo sự kiện | Webhook payload, event metadata | Notification template | Delay/asynchronous, retry và error handling |
| Trang lỗi tùy biến | Header/path/query | Error template builder | Đường lỗi khác với trang bình thường |
| Xuất báo cáo | Title/filter từ request | Template PDF/CSV/HTML | Format đặc thù và trust boundary |
| Localization/i18n | Chuỗi dịch từ nguồn ngoài | Message formatting/templating | Có biên dịch biểu thức hay chỉ thay placeholder? |

Không gắn nhãn SSTI cho mọi cơ chế **string formatting**. `String.format`, Python f-string hay thay placeholder đơn giản không phải template engine biểu thức có khả năng như Jinja2 theo mặc định. Chỉ kết luận khi có **cơ chế diễn giải tương ứng**.

## 9. Threat model: ai có thể sửa template?

Một template được phép chỉnh bởi “admin” chưa tự là tin cậy tuyệt đối. Cần phân biệt:

- **Developer/operator:** có quyền thay code và template trong pipeline kiểm soát.
- **Administrator của tenant A:** có thể tạo email template của tenant mình nhưng không nên đọc secret hoặc dữ liệu tenant B.
- **Content editor:** chỉ có quyền chỉnh văn bản/formatting, không có quyền mã nguồn.
- **Buyer/public user:** nhập tên hoặc nội dung phản hồi, mức tin cậy thấp.
- **Third-party integration:** gửi dữ liệu vào event/webhook, không mặc nhiên tin cậy vì server-to-server.

### 9.1. Mô hình ranh giới

```text
Source tin cậy cao: template được review và deploy cùng mã ứng dụng
Source tin cậy hạn chế: template do tenant admin/content editor nhập
Source không tin cậy: query, form, JSON, webhook, file và dữ liệu user

Sink: TemplateEngine.compile / renderString / fromString / evaluateExpression

Rủi ro xuất hiện khi source mức thấp hơn
được engine diễn giải với quyền/context lớn hơn mức nguồn đó được phép.
```

SSTI có thể là **vấn đề vượt ranh giới quyền giữa các tenant**, ngay cả khi chỉ người dùng “đăng nhập” mới được chỉnh template. Để đánh giá tác động, phải hỏi quyền thực sự của người chỉnh và các object/helper template có thể truy cập.

## 10. Phương pháp DAST: xác minh bằng phép thử vô hại

DAST có thể giúp tạo bằng chứng rằng **server đánh giá template syntax được đưa qua input**, nhưng cần một quy trình hạn chế tác động.

### 10.1. Các bước chuẩn

1. **Xác nhận scope:** hostname local/staging, route, tài khoản và cửa sổ kiểm thử được phép.
2. **Xác nhận công nghệ:** tài liệu dự án/source cho biết engine nào đang render. Không đoán chỉ từ số dấu ngoặc nhọn.
3. **Chọn một input an toàn:** có đường tới render, không tạo thay đổi dữ liệu ngoài yêu cầu.
4. **Gửi giá trị đối chứng bình thường:** ví dụ `hello-abc` để xem response phản xạ thế nào.
5. **Gửi biểu thức số học vô hại phù hợp engine đã xác minh:** với **lab Jinja2**, `{{ 7 * 7 }}`.
6. **Đọc HTTP response thô:** tìm sự khác biệt giữa literal và kết quả đánh giá.
7. **Loại khả năng nhiễu:** cache, JavaScript phía client, server-side transformation không dùng template engine, escape, WAF, error rendering.
8. **Đối chiếu mã:** tìm source→template compilation sink và xác nhận điều kiện chạy.
9. **Ghi kết luận đúng phạm vi:** confirmed-in-lab, suspected, inconclusive hoặc false positive có căn cứ.
10. **Sửa, thêm regression tests và chạy lại**; xóa fixture/token test.

### 10.2. Vì sao cần đối chứng?

Giả sử response hiện `49`. Những khả năng cần phân biệt:
- Engine phía server thực sự đánh giá `{{ 7 * 7 }}`.
- Dữ liệu đã chứa sẵn `49` từ nguồn khác.
- JavaScript phía client chuyển đổi DOM sau khi tải.
- Ứng dụng có phép biến đổi chuỗi khác với template engine.
- Cache trả một response của request trước.
- Một lớp proxy hoặc service downstream render lại nội dung.

Chỉ xem ảnh giao diện cuối cùng **chưa đủ**. Cần so sánh **raw response**, request ID, trạng thái phiên và đường mã, với test đối chứng bình thường.

### 10.3. Ví dụ kịch bản an toàn cho lab Jinja2

```text
Target:        localhost hoặc staging được cho phép
Endpoint:      GET /greeting?name=...
Control:       name = "Alice"
Harmless test: name = "{{ 7 * 7 }}"
Expectation:
  Thiết kế an toàn: chuỗi có dấu ngoặc vẫn là data.
  Thiết kế có SSTI: engine đánh giá biểu thức số học trong server template.
Evidence:
  Request ID, status, response đã lọc, source path và commit.
Limitations:
  Kết quả chỉ áp dụng cho engine/đường xử lý đã thử.
```

Không dùng biểu thức đọc file, môi trường, object bí mật hoặc shell command để “nâng độ tin cậy” khi không có một chương trình kiểm thử chuyên biệt được cấp phép. **Probe số học đủ cho mục tiêu giáo dục về trust boundary**; mức ảnh hưởng cao hơn cần được đánh giá bằng source, config và các biện pháp bảo vệ đã biết.

## 11. ZAP: từ cảnh báo ban đầu tới phép kiểm có ngữ cảnh

**OWASP ZAP** có thể quan sát lưu lượng, hỗ trợ khám phá route/API và các cơ chế passive/active tùy phiên bản, rule và add-on. Nhưng **không nên mặc định** rằng mọi bản ZAP đều có sẵn hoặc bật một rule phát hiện SSTI cho mọi engine.

### 11.1. Passive không tự kiểm SSTI

Passive scanning phân tích request/response có sẵn; nếu traffic không chứa biểu thức ở input hoặc lỗi không xuất hiện trong phản hồi, nó có thể không cung cấp bằng chứng. Một báo cáo baseline không có cảnh báo SSTI **không phủ định** lỗi trong `render_template_string`.

### 11.2. Active checks cần xác minh rule và scope

Trước khi chạy bất kỳ kiểm tra chủ động nào:
- Kiểm **rule/add-on có thật** trong ZAP phiên bản đang dùng, không dựa vào tên nhóm chung chung.
- Xác nhận host/path/method và test data an toàn.
- Biết active rule có thể gửi input gì và có gây thay đổi trạng thái không.
- Chỉ bật những check được phép; không gửi request thử vào payment, email thật, file production hoặc đối tác bên ngoài.
- Hạn chế request rate, duration, parallelism và có stop condition.
- Nếu cần custom script, chỉ dùng probe vô hại và có review trước.

### 11.3. Ví dụ baseline giới hạn

```bash
# Chỉ minh họa, thay hostname bằng staging do bạn sở hữu/được phép.
zap-baseline.py -t https://staging.example.test -J zap-baseline.json
```

Lệnh baseline hướng tới kiểm tra thụ động trên traffic được thu thập. Nó **không phải phép kiểm đầy đủ SSTI**, không thay code review và không chứng minh đã đi đến email/PDF worker.

### 11.4. Khi cần workflow nhiều bước

Nếu source là tên tổ chức lưu trong profile và sink là email template chạy khi tạo đơn:
1. Dùng tài khoản test được cấp quyền sửa profile.
2. Gửi một **giá trị vô hại** tới profile trên staging.
3. Kích hoạt luồng email qua mail sandbox, không gửi ra địa chỉ thật.
4. Quan sát email render và log đã redaction.
5. Đối chiếu kết quả với worker/template source trong repo.
6. Dọn profile/test email sau khi hoàn tất.

Scanner có thể hỗ trợ gửi request, nhưng **oracle kết quả và luồng worker** thường cần scripted test hoặc review thủ công.

## 12. Vì sao “không thấy số 49” chưa chứng minh an toàn?

Một kết quả âm tính có nhiều nguyên nhân.

| Quan sát | Khả năng hợp lý | Kết luận được phép |
| --- | --- | --- |
| Server trả nguyên `{{ 7 * 7 }}` | Input chỉ là data; hoặc engine không nhận cú pháp; hoặc chưa vào sink | **Chưa kết luận** nếu chưa xem code/context |
| Response `403` | Authorization/CSRF/WAF chặn trước điểm render | **Chưa kiểm được sink** |
| Response `302` về login | Session scanner chưa hợp lệ | **Auth coverage gap** |
| Response `500` | Lỗi template, validation hoặc lỗi khác | Cần log/source đối chứng; **không tự xác nhận SSTI** |
| Response rỗng | Async job, redirect, kết quả bị lọc | Kiểm operation và output artifact |
| Browser thấy `49`, raw HTTP không thấy | Client-side evaluation có thể xảy ra | Không gọi là server-side nếu chưa chứng minh |
| Raw HTTP trả `49` | Có dấu hiệu engine hoặc biến đổi server | Đối chiếu code và các nguồn giá trị khác |
| Không có alert ZAP | Rule không bật, scope sai hoặc điều kiện không đủ | Không suy “đã an toàn” |
| Cùng request lúc đúng lúc sai | Cache, load balancer, state, retry, auth | Triage environment trước |

**Không tái hiện được** khác với **false positive**. False positive cần bằng chứng rằng đường đi cảnh báo thực chất không đánh giá input như template source hoặc có kiểm soát phù hợp được thực thi.

## 13. Chuẩn bị lab và độ bao phủ kiểm thử

### 13.1. Ma trận cần giữ

| Kịch bản | Nguồn dữ liệu | Điểm render | Phiên/bối cảnh | Kỳ vọng |
| --- | --- | --- | --- | --- |
| Lời chào local | Hàm parameter | Jinja2 `from_string` cố ý sai | Local lab | Demo đánh giá biểu thức vô hại |
| Lời chào đã sửa | Hàm parameter | Jinja2 template cố định | Local lab | Input là data, không đánh giá |
| Profile web | `displayName` | Trang HTML | Buyer test | Không diễn giải expression từ user |
| Thông báo email | Nội dung profile lưu DB | Mail worker | Mail sandbox | Dữ liệu được render như text |
| PDF hóa đơn | Tên khách/tên hàng | PDF renderer | Test order/tenant | Không biên dịch lại dữ liệu |
| Template do tenant quản lý | Template text trong DB | Renderer nhiều tenant | Tenant editor test | Chỉ khả năng đã cấp, context tối thiểu |
| Trang lỗi | Path/query bất thường vô hại | Error template | Anonymous | Không dùng input như source |
| Admin export | Title/filter | Report generator | Admin test | Chỉ trong phạm vi được cấp phép |

Nếu scanner chỉ quét `/greeting`, không thể nói đã bao phủ mail worker, trang lỗi và PDF. Ghi **not tested** cho những nơi chưa có đủ đầu vào hoặc output.

### 13.2. Browser, cache và raw HTTP

Một phép kiểm SSTI nên lưu:
- Raw request (đã che credential).
- Raw response, HTTP status và request ID.
- Thời điểm, deploy revision, phiên bản template engine nếu biết.
- Nội dung nguồn/sink theo code review.
- Kết quả control/bản sửa.
- Lý do nếu phải dừng vì authorization hoặc side effect.

Tránh xuất toàn bộ proxy history nếu chứa session cookie, bearer token, thông tin cá nhân hay dữ liệu khách hàng.

## 14. SAST: tìm source tới template compiler

Một công cụ SAST có thể giúp phát hiện **đường truyền dữ liệu nguy hiểm**, kể cả khi DAST không đến được worker hoặc không kích hoạt nhánh code.

### 14.1. Các source cần xem xét

- `request.args`, `request.form`, `request.json`, header, URL path.
- Đối tượng DTO/model được bind từ request và truyền qua service.
- Cột DB do user/editor/tenant có thể cập nhật.
- Event payload, queue message hoặc webhook.
- File hoặc cấu hình người dùng có quyền chỉnh.
- Dữ liệu return từ hệ thống thứ ba không thuộc cùng trust boundary.

**Không gán tất cả nguồn là nguy hiểm như nhau**. Ví dụ template file commit cùng source và đã review khác với mẫu do tenant tự upload.

### 14.2. Các sink cần kiểm theo công nghệ

| Nền tảng | Điểm nghi vấn | Câu hỏi khi review |
| --- | --- | --- |
| Python/Jinja2 | `Environment.from_string`, `Template` constructor | Source template có chứa dữ liệu untrusted không? |
| Flask/Jinja2 | `render_template_string` | Đối số template là hằng/file tin cậy hay do request tạo? |
| Node/Nunjucks | `renderString` hoặc API tương đương | Template text từ đâu, context có gì? |
| Java/FreeMarker | Tạo `Template` từ `Reader/String` | Người dùng kiểm soát source hay chỉ model? |
| Java/Spring/Thymeleaf | Biểu thức động, preprocessing, custom template resolver | Input có được chuyển thành expression/template syntax không? |
| PHP/Twig | `createTemplate` hoặc API tạo từ string theo phiên bản | Có template text không tin cậy và quyền engine gì? |
| Email/PDF wrapper | Hàm `renderEmail`/`renderDocument` nội bộ | Wrapper có compile lại data hay chỉ truyền vào template cố định? |

Tên API chỉ là **dấu hiệu**. Ví dụ `from_string("Xin chào {{ name }}")` với source hằng có thể hoàn toàn hợp lệ. Cần **taint/dataflow** để kiểm xem template source có bị user tác động.

### 14.3. Sơ đồ source-to-sink

```mermaid
flowchart TD
    R["HTTP input / DB editable text / event"] --> S["Controller / service"]
    S --> W["Wrapper: buildMessage(), renderNotice()"]
    W --> Q{"Input được chuyển đi đâu?"}
    Q -- "Template model parameter" --> SAFE["Biến data trong template cố định"]
    Q -- "Concatenate into template source" --> BAD["Compiler: from_string / renderString / Template"]
    BAD --> ENGINE["Server template engine đánh giá"]
    ENGINE --> OUTPUT["HTML / email / PDF / response"]
```

Điểm cần sửa nằm ở cạnh **“input → template source”**, không chỉ ở controller. Nếu lỗi nằm sâu trong wrapper, chặn riêng một route có thể bỏ sót các entrypoint khác.

## 15. Semgrep: rule heuristic giúp tìm điểm cần review

Semgrep có thể tìm lời gọi API bằng pattern và, tùy chế độ/rule, phân tích dữ liệu không tin cậy. Ví dụ sau **chỉ tìm các lệnh gọi `render_template_string`**, chưa đủ để tự chứng minh SSTI.

```yaml
rules:
  - id: training.flask.review-render-template-string
    languages: [python]
    severity: WARNING
    message: >-
      Review template source tại render_template_string:
      xác minh dữ liệu người dùng có ảnh hưởng nội dung
      template được biên dịch hay chỉ được truyền vào context.
    metadata:
      category: security
      cwe:
        - "CWE-1336"
      confidence: LOW
    pattern: render_template_string($TEMPLATE, ...)
```

**Ghi chú kỹ thuật:** pattern minh họa dạng lời gọi với các đối số bổ sung tùy chọn; cần kiểm tra khả năng match của bản Semgrep đang dùng trên mẫu code của dự án. Quy tắc này nhằm **phát hiện vị trí cần xem**, không phân biệt nguồn tin cậy và không tin cậy; do vậy có thể cho false positive.

Ví dụ scanner có thể flag cả:

```python
render_template_string(
    "Chào {{ name }}",
    name=request.args.get("name", ""),
)
```

Tình huống này cần review, nhưng template source là hằng và input chỉ ở data context; **không được kết luận SSTI chỉ từ rule match**.

### 15.1. Cách chạy trong repository thử nghiệm

Giả sử đã lưu rule tại `security/ssti-review.yml`:

```bash
semgrep scan \
  --config security/ssti-review.yml \
  --json --output semgrep-ssti.json .
```

Sau scan, cần kiểm:
- Rule YAML có hợp lệ và thực sự được nạp không?
- Parser có xử lý hết tệp Python dự kiến không?
- Có tệp bị ignore hoặc source root sai không?
- Có lệnh gọi qua wrapper, alias import hoặc framework tự viết bị bỏ sót không?
- Rule có flag template source hằng không?
- Đường code flagged có thể reachable bởi user mức quyền thấp không?

Muốn xây security gate đáng tin hơn, cần **rule taint** có source/sink và test positive/negative theo engine/ứng dụng. Không xem rule cấu trúc rộng ở trên là bộ phát hiện SSTI hoàn chỉnh.

### 15.2. Bộ mẫu để kiểm chất lượng rule

| Case | Mô tả | Kỳ vọng khi xây rule có phân tích source→sink |
| --- | --- | --- |
| P1 | Query parameter nối vào template source, rồi compile | Báo |
| P2 | User DB field bị chèn vào email template source | Báo nếu dataflow liên service/DB được mô hình hóa |
| P3 | Controller truyền input tới helper rồi helper compile | Báo nếu engine theo được wrapper |
| N1 | `render_template_string` nhận template hằng và name ở context | Không báo SSTI |
| N2 | Template file tin cậy với model giá trị user | Không báo SSTI |
| N3 | Chuỗi `{{ ... }}` chỉ ở comment hoặc log | Không báo SSTI |
| N4 | Lựa chọn template ID từ allowlist cố định | Không báo SSTI nếu không có đường injection khác |
| R1 | Tenant editor kiểm soát template nhưng được sandbox và cách ly theo policy | Review thiết kế/giới hạn quyền; không tự gọi FP |

Từ P1/N1 có thể tạo một test suite nhỏ cho rule trước khi bật gate. Nếu rule bỏ sót P2/P3, phải công bố **giới hạn phân tích**.

## 16. CodeQL: phân tích dòng dữ liệu qua framework và wrapper

CodeQL có thể hỗ trợ truy vấn quan hệ giữa biến, lời gọi, kiểu và luồng dữ liệu trong database mã. Mức phát hiện SSTI phụ thuộc **ngôn ngữ, query pack, query cụ thể, thư viện và khả năng modeling**; không mặc định mọi bộ query bảo mật có sẵn một query SSTI bao phủ mọi engine.

Ví dụ CLI tham khảo cho dự án Python khi có CodeQL CLI và query pack tương ứng:

```bash
codeql database create ./codeql-db \
  --language=python \
  --source-root=.

codeql database analyze ./codeql-db codeql/python-queries \
  --format=sarif-latest \
  --output=codeql-ssti-review.sarif
```

Lệnh trên **tạo và phân tích database bằng query pack**, không bảo đảm có finding SSTI; phải kiểm query suite thực tế gồm những query gì và hỗ trợ sink nào.

### 16.1. Khi đọc finding

Cần có:
1. **Source:** user có thể thay trường nào? Query, form, DB profile hay message?
2. **Propagation:** đi qua helper/mapper/queue/database nào?
3. **Sink:** API nào biên dịch template text?
4. **Security barrier:** có template source cố định, allowlist hoặc mô hình giới hạn đáng tin không?
5. **Reachability:** user cần quyền nào và tính năng có thực sự bật ở phiên bản đang chạy không?
6. **Engine configuration:** context/hàm được cấp, sandbox/isolation và quyền tiến trình ra sao?
7. **Evidence:** test vô hại, log sạch, kết quả đối chứng và sửa mã.
8. **Limitations:** module chưa extract, framework chưa có model, route chưa được test.

Nếu scanner không có rule tương ứng, có thể dùng **custom query, code review hoặc test cụ thể**. Đừng kết luận không có SSTI chỉ vì SARIF không chứa mã CWE-1336.

## 17. Khắc phục SSTI theo thứ tự ưu tiên

### 17.1. Ưu tiên số 1: không biên dịch dữ liệu thành template source

**Cách tốt nhất:** template do code/application kiểm soát; mọi dữ liệu người dùng truyền vào **context**.

```python
# Không nên:
compiled = env.from_string("Báo cáo: " + user_supplied_text)
result = compiled.render()

# Nên:
compiled = env.from_string("Báo cáo: {{ report_title }}")
result = compiled.render(report_title=user_supplied_text)
```

Đây là thay đổi **cơ chế**, không phải thay một danh sách từ cấm.

### 17.2. Ưu tiên số 2: chọn template tin cậy qua allowlist

Nếu người dùng chọn kiểu email:

```python
# Template name luôn là tên hằng do ứng dụng quản lý.
ALLOWED_TEMPLATES = {
    "welcome": "mail/welcome.html",
    "receipt": "mail/receipt.html",
}

def select_template_name(user_choice):
    name = ALLOWED_TEMPLATES.get(user_choice)
    if name is None:
        raise ValueError("Unsupported template")
    return name
```

Sau đó render template file tin cậy với model đã kiểm quyền. **Đừng cho phép người dùng truyền một đường dẫn template tùy ý** rồi hy vọng engine loader tự cô lập được file.

### 17.3. Ưu tiên số 3: nếu sản phẩm bắt buộc có template tùy biến

Có những sản phẩm hợp lệ cho người dùng thiết kế email, hóa đơn hoặc theme. Trong trường hợp đó:
- Xác định chính xác **ai có quyền viết template** và mức quyền mà template được chạy.
- Ưu tiên một **ngôn ngữ placeholder hạn chế** thay vì engine có khả năng truy cập object/method tùy ý.
- Chỉ cấp **data model theo allowlist**: tên, mã đơn và vài trường cần thiết; không đưa toàn bộ request/session/DB connection vào context.
- Xem xét sandbox/capability restrictions do engine hỗ trợ, nhưng **không coi sandbox là bảo đảm tuyệt đối**, nhất là khi cấu hình hoặc phiên bản có hạn chế.
- Cô lập tiến trình/container render nếu nguồn thực sự không tin cậy; giới hạn file system, network, CPU, bộ nhớ và thời gian.
- Thực hiện quota, timeout, kích thước template, độ sâu lặp và output size.
- Kiểm soát truy cập giữa tenant, audit thay đổi, approval và version history cho template.
- Có test bảo mật và quy trình xử lý khi phát hiện template không hợp lệ.

### 17.4. Vì sao escape/blacklist dễ sai?

Một số hướng sửa không đáng tin:
- Chặn riêng ký hiệu `{{` nhưng vẫn cho những cú pháp khác của engine.
- Thay các ký tự đặc biệt bằng regex mà không hiểu giai đoạn parse/render.
- Bật `autoescape` rồi vẫn nối input vào template source.
- Dùng `escapeHtml(userInput)` trước khi đưa input vào expression evaluator.
- Tắt exception/log để không thấy lỗi trong DAST.
- Phụ thuộc WAF mà không sửa đường data→template compiler.

**HTML escaping xử lý lớp output**, trong khi SSTI xuất hiện ở **bước parsing/evaluation template phía server**. Hai lớp bảo vệ có thể cùng cần thiết, nhưng không hoán đổi được.

## 18. “Sandbox” có nghĩa gì trong ngữ cảnh template?

Một sandbox có thể hạn chế biểu thức, attribute access hoặc lời gọi hàm trong engine, tùy cấu hình. Chẳng hạn Jinja2 có `SandboxedEnvironment`, nhưng cần đánh giá:

- Những thuộc tính/hàm nào được cung cấp trong context?
- Template có thể gọi macro, filter, test hoặc custom extension nào?
- Có helper tự viết với side effect không?
- Có vòng lặp hoặc cấu trúc gây tiêu tốn tài nguyên không?
- Process có đọc được secret, file nhạy cảm hoặc network nội bộ không?
- Engine/version và plugin có được cập nhật, kiểm thử bảo mật không?
- Nếu tenant A chỉnh template, data model có vô tình chứa dữ liệu tenant B không?

**Sandbox không thay thế việc tách template và data**, đặc biệt trong use case hoàn toàn không cần người dùng lập trình template. Khi bắt buộc chạy template không tin cậy, cần **phòng vệ nhiều lớp**, không dựa duy nhất vào một cờ cấu hình.

### 18.1. Phân quyền editor không phải phân quyền renderer

Một content editor có thể chỉ được sửa câu chữ trong email, nhưng renderer có quyền đọc dữ liệu order/customer. Nếu editor tự tạo được expression mà renderer đánh giá với quyền rộng, có **sự nâng mức ảnh hưởng**. Cần đưa quyền của **người tạo template** vào mô hình đe dọa, không chỉ quyền của HTTP request kích hoạt render.

## 19. Regression tests để ngăn SSTI quay lại

Một bộ test tốt cần chứng minh **bất biến thiết kế**.

| Nhóm test | Input | Expected |
| --- | --- | --- |
| Giá trị thông thường | `Alice` | Hiển thị đúng nội dung |
| Dấu template Jinja2 | `{{ 7 * 7 }}` | Hiển thị literal, không đánh giá trong bản sửa |
| Văn bản có dấu ngoặc | `Tên: {{ bất kỳ }}` | Không bị compile như expression |
| HTML meta characters | `<b>Alice</b>` | Được escape theo ngữ cảnh HTML khi cần |
| Stored data | Chuỗi thử vô hại lưu trong DB test | Worker/email không tái biên dịch input |
| Template selection | ID không thuộc allowlist | Bị từ chối |
| Cross-tenant editor | Tenant A thay template của B | Bị chặn bởi authorization |
| Resource limits | Template tùy biến quá dài/phức tạp | Bị từ chối/giới hạn theo policy |
| Scanner rule tests | Mã vulnerable vs mã fixed | Rule phân biệt đúng trong phạm vi hỗ trợ |

Một kết quả “không xảy ra lỗi” ở test **chỉ có một giá trị đầu vào** chưa chứng minh mọi ngữ cảnh an toàn. Với ứng dụng có email/PDF/worker, cần ít nhất một integration test thực thi **đúng đường render**.

### 19.1. Viết test theo ranh giới thay vì một chuỗi cố định

Bên cạnh probe số học minh họa, test các nguyên tắc:
- Input không thể ảnh hưởng template AST/source ở thời điểm compile.
- API render chỉ nhận template ID tin cậy và model các trường cho phép.
- Renderer không nhận whole request/session/DB client vào template context.
- Dữ liệu được escape theo ngữ cảnh đầu ra (HTML text, attribute, URL…).
- Trường dữ liệu từ tenant A không biến thành template chạy với context tenant B.

Những test về **thiết kế** có độ bền cao hơn việc chỉ kiểm một payload cụ thể.

## 20. Triage finding SSTI: xác nhận, cảnh báo sai và chưa đủ bằng chứng

Một finding chất lượng cần ghi trạng thái rõ ràng.

### 20.1. Tình huống false positive

Ví dụ scanner flag `render_template_string` nhưng source thực là hằng:

```python
return render_template_string(
    "<h1>{{ title }}</h1>",
    title=request.args.get("title", ""),
)
```

Nếu không có chỗ tái biên dịch `title` và nó chỉ là data context, finding “dynamic template source” của rule cấu trúc rộng có thể **false positive cho SSTI**. Nhưng vẫn phải xem output context/XSS và các đường khác nếu cần.

### 20.2. Tình huống confirmed

Ví dụ một endpoint tạo `"Xin chào " + request.args["name"]` rồi gọi Jinja2 `from_string`; trong local lab probe vô hại được đánh giá, và code review xác nhận đường source→sink. Có thể kết luận **SSTI confirmed trong phạm vi lab/endpoint đã kiểm**. Mức tác động cần đánh giá độc lập từ cấu hình và quyền, không suy ngay thành quyền thực thi hệ điều hành.

### 20.3. Tình huống inconclusive

- Route yêu cầu auth nhưng scanner chỉ thấy 401.
- Công cụ không biết template engine, probe không tương thích.
- Render xảy ra bất đồng bộ, chưa quan sát output.
- App có WAF/validation chặn probe trước sink.
- Source ở module chưa được trích xuất bởi CodeQL.
- Template tự động escape hoặc normalize chuỗi trước khi ghép, cần review logic chi tiết.
- Hiện tượng chỉ thấy ở browser, raw response không có dấu hiệu.

Ở các trường hợp này, không nên đóng finding là false positive chỉ vì chưa tái hiện. Cần chỉ rõ **điều kiện còn thiếu**.

### 20.4. Mẫu hồ sơ finding

```yaml
# Dữ liệu triage minh họa, không phải schema bắt buộc của Semgrep/CodeQL/ZAP.
finding:
  id: SSTI-TRAINING-005
  category: server-side-template-injection
  cwe: CWE-1336
  rule_id: example.flask.dynamic-template-source
  source_revision: "record-actual-commit"
  source: "request query parameter: name"
  sink: "Jinja2 Environment.from_string"
  location: "src/greeting.py"
  scope:
    environment: "local-isolated-lab"
    principal: "test-user"
  test:
    input_type: "harmless arithmetic expression"
    control_case: "normal text"
    result: "evaluated in deliberately unsafe lab variant"
  status: "confirmed-in-lab"
  limitations:
    - "Không đánh giá ảnh hưởng production"
    - "Không kiểm mọi renderer/email/PDF"
  remediation:
    - "Compile trusted template source only"
    - "Pass untrusted text as render context value"
    - "Add security regression test"
  evidence: "sanitized test output and source reference"
```

Báo cáo thực tế không nên ghi “confirmed-in-lab” trừ khi đã chạy và có chứng cứ. Không đưa secret, cookie, bearer token, PII hoặc nội dung tài liệu nhạy cảm vào report.

## 21. Đánh giá mức độ và ưu tiên sửa

Một finding SSTI có thể nghiêm trọng, nhưng **mức độ phải dựa vào khả năng tiếp cận và ảnh hưởng thật**.

| Yếu tố | Câu hỏi |
| --- | --- |
| **Input control** | Ai có quyền sửa template/data? Public user, buyer hay tenant editor? |
| **Reachability** | Đường render có được gọi qua route/worker thật không? Có feature flag? |
| **Engine capabilities** | Expression language và context cho phép những gì? |
| **Isolation** | Template chạy cùng process với quyền gì? Có sandbox, filesystem/network restrictions? |
| **Sensitive data** | Context có secret, PII hoặc dữ liệu tenant khác không? |
| **Business impact** | Email/PDF giả, dữ liệu sai, lộ thông tin, gián đoạn workflow? |
| **Exposure** | Code đã được triển khai hoặc chỉ nằm trong thử nghiệm? |
| **Controls** | Có allowlist template, validation, policy hoặc quét riêng khác đã thực sự áp dụng? |
| **Remediation** | Có thể thay kiến trúc bằng template cố định và data context không? |

Không đánh giá severity chỉ bằng chuỗi `{{ 7 * 7 }}` có cho ra `49` hay không. Probe đó chứng minh một **bước diễn giải**, không định lượng tác động tối đa.

## 22. Tích hợp phát hiện và kiểm chứng SSTI vào CI/CD

Một pipeline hợp lý tách **SAST sớm**, **test bất biến**, **DAST staging có phạm vi** và **manual review** những flow phức tạp.

```mermaid
flowchart TD
    A["PR / commit"] --> B["Semgrep / CodeQL: source → template sink"]
    B --> C["Rule test + unit security regression"]
    C --> D["Build/deploy staging cô lập"]
    D --> E["DAST: baseline + input probe vô hại đúng scope"]
    E --> F["Integration test email/PDF/worker nếu liên quan"]
    F --> G{"Bằng chứng đã đủ?"}
    G -- "Có lỗi" --> H["Remediate + test lại"]
    G -- "Không/thiếu" --> I["FP có căn cứ hoặc inconclusive/coverage gap"]
    H --> J["Đối chiếu bản vá với artifact và report"]
    I --> J
```

### 22.1. Tách ba kiểu thất bại

| Loại | Ví dụ | Hành động |
| --- | --- | --- |
| **Scanner failure** | Rule Semgrep không nạp, CodeQL database thiếu module | Báo analysis incomplete; không ghi “0 vulnerabilities” |
| **Test failure** | Regression test cho thấy input vẫn được biên dịch | Sửa code, không waive vì pipeline có 0 alert |
| **Environment/fixture failure** | Session hết hạn, email sandbox chưa nhận event | Ghi inconclusive, sửa môi trường và kiểm lại |

### 22.2. Đề xuất policy CI dạng khái niệm

```yaml
# Pseudocode quy trình, KHÔNG phải cấu hình chạy được của ZAP/CI.
security_pipeline:
  pull_request:
    required:
      - sast_source_to_template_sink_checks
      - unit_regression_for_untrusted_template_data
      - approved_rule_positive_and_negative_tests
    report:
      - scanner_errors
      - rule_and_tool_versions
      - new_findings

  staging:
    require:
      - approved_host_and_operations
      - correct_deployment_revision
      - isolated_accounts_and_data
    dast:
      harmless_ssti_probe_only: true
      active_checks_require_approval: true
      no_sensitive_file_or_command_payloads: true
      authenticated_session_healthcheck: true
    worker_tests:
      mailbox_sandbox: true
      document_fixture: "fake-data-only"
    cleanup:
      - test_records
      - temporary_artifacts
      - credentials_and_sessions

  release:
    review:
      - confirmed_ssti_findings
      - unresolved_high_risk_paths
      - untested_renderers
      - evidence_matches_release_artifact
```

Đây là **chính sách mô tả ý định**, không phải tên option cụ thể của ZAP Automation Framework. Các giới hạn phải được thực thi bằng CI, test harness, network policy, context/scan policy và monitoring thật.

### 22.3. Không coi quét passive là test hoàn chỉnh SSTI

Một baseline DAST hợp lệ có thể kiểm phần traffic đã đi qua. Để nói SSTI đã được kiểm, cần:
- Biết template engine và điểm compilation/evaluation liên quan.
- Có đường input tới điểm đó.
- Có phép thử vô hại với response/output quan sát được.
- Có kịch bản cùng phiên và trạng thái nghiệp vụ nếu cần.
- Có source review và regression test để phân biệt từ khóa với lỗi thật.

## 23. Bài tập tình huống

### Tình huống A — Người dùng được nhập tên hiển thị

```python
def profile(request):
    display_name = request.args.get("name", "")
    return render_template_string(
        "<p>{{ display_name }}</p>",
        display_name=display_name,
    )
```

**Câu hỏi:** Có thể kết luận SSTI chỉ vì input chứa `{{ 7 * 7 }}` không?

**Gợi ý:** Không. Template source là chuỗi hằng; input được truyền trong data context. Cần xem các luồng tái biên dịch khác và kiểm XSS/output escaping theo HTML context.

### Tình huống B — Chuỗi do user ghép vào template

```python
def greeting(request):
    name = request.args.get("name", "")
    return render_template_string("<p>Chào " + name + "</p>")
```

**Gợi ý:** Có đường input → template source. Cần sửa thành template hằng và biến context; test lab vô hại trước/sau để xác minh.

### Tình huống C — CMS cho tenant sửa email

Tenant A tự viết email template; renderer nhận một data model chung có nhiều thông tin khách hàng.

**Gợi ý:** Cần đánh giá quyền editor, giới hạn capability của ngôn ngữ template và data model theo allowlist/tenant. Không mặc định tenant editor được tin cậy như developer. Cân nhắc DSL hạn chế và cô lập renderer.

### Tình huống D — Flask autoescape đã bật

Lập trình viên nói code không có SSTI vì `autoescape=True`.

**Gợi ý:** Autoescape xử lý một số ký tự trong output HTML; nếu dữ liệu user được đưa vào template source trước `from_string`, expression vẫn có thể được đánh giá. Fix đúng ranh giới compile/data.

### Tình huống E — Browser hiển thị số, raw HTTP không có

ZAP/browser thấy số trong DOM sau khi JavaScript chạy, nhưng response từ server chứa nguyên chuỗi template.

**Gợi ý:** Có thể là client-side template evaluation, không phải SSTI. Tìm nguồn render thực và phân loại đúng.

### Tình huống F — Phép thử số học không hoạt động với Django template

Ứng dụng dùng engine không có cùng semantics biểu thức như Jinja2, test `{{ 7 * 7 }}` không trả `49`.

**Gợi ý:** Không suy rằng an toàn. Tìm API compile, cú pháp, chính sách sandbox và dữ liệu được user kiểm soát trong engine thật; dùng test vô hại tương thích trong lab nếu cần.

### Tình huống G — Email worker không trả kết quả qua HTTP

API nhận yêu cầu gửi thông báo, trả `202 Accepted`; lỗi có thể xảy ra sau đó ở worker.

**Gợi ý:** DAST HTTP một bước có thể không nhìn thấy sink. Tạo mail sandbox và integration test, kiểm đường DB/queue/source→sink; không gửi email ra ngoài.

### Tình huống H — Rule Semgrep báo mọi `render_template_string`

Một file dùng template hằng với context, một file nối input thành template.

**Gợi ý:** Triage khác nhau: file đầu có thể false positive cho SSTI; file thứ hai có dấu hiệu lỗi. Cải thiện rule với taint/dataflow và test dương/âm.

### Tình huống I — Data được lấy từ database nên “đáng tin”

Tên tổ chức được người dùng nhập từ tháng trước, giờ worker đưa vào template source.

**Gợi ý:** Dữ liệu lưu ở DB vẫn có nguồn gốc từ user. Trust boundary không biến mất sau bước lưu trữ. Đây là dạng **stored/second-order SSTI**.

### Tình huống J — Scanner báo 0 alert, API luôn trả 401

DAST không đăng nhập được vào chức năng render báo cáo riêng tư.

**Gợi ý:** Scan incomplete. Cần tài khoản test và healthcheck phiên; không dùng “0 alerts” phủ định lỗi.

### Tình huống K — Đã blacklist dấu ngoặc nhọn

Ứng dụng chặn `{{` nhưng vẫn cho tùy ý dựng template theo một engine có cú pháp khác.

**Gợi ý:** Blacklist có thể không đầy đủ. Tách template source khỏi data hoặc thiết kế DSL giới hạn; không dựa vào vài từ cấm.

### Tình huống L — MRE có phép tính nhưng không biết ảnh hưởng

Test lab Jinja2 đánh giá `{{ 7 * 7 }}`, nhóm muốn ghi “critical RCE” ngay.

**Gợi ý:** Có thể xác nhận template expression được thực thi trong lab, chưa đủ để kết luận mức ảnh hưởng tối đa. Phải đánh giá engine capabilities, context, isolation, quyền và khả năng tiếp cận thực tế mà không cần thử khai thác nguy hiểm.

## 24. Checklist kiểm thử SSTI

### Khi nhận diện và lên kế hoạch

- [ ] Đã biết nơi server dùng template engine (HTML/email/PDF/worker/CMS).
- [ ] Đã xác định engine và version từ tài liệu/code đáng tin.
- [ ] Đã vẽ source → propagation → compile/evaluate sink.
- [ ] Đã phân biệt template source, model/data và template name/path.
- [ ] Đã xét stored input, tenant editors và các entrypoint không phải HTTP.
- [ ] Đã phân biệt SSTI với XSS/client-side templating/SQL injection.
- [ ] Có scope, principal và môi trường test được cho phép.
- [ ] Có output sandbox nếu liên quan email/PDF/worker.

### Khi kiểm chứng

- [ ] Chỉ dùng probe số học hoặc phép thử vô hại phù hợp engine, không dùng payload đọc secret/thực thi lệnh.
- [ ] Có đối chứng đầu vào bình thường và bản sửa.
- [ ] Đọc response thô, không chỉ giao diện sau JavaScript.
- [ ] Kiểm auth, CSRF, route, feature flag và trạng thái nghiệp vụ.
- [ ] Không nhầm `500`, `403` hoặc “không phản hồi” với bằng chứng SSTI.
- [ ] Ghi scanner rule, warnings, skipped files, scope và coverage.
- [ ] Không để cookie/token/PII trong proxy history hoặc report xuất ra.
- [ ] Dừng nếu phép thử ngoài phạm vi hoặc kích hoạt tác dụng phụ không mong muốn.

### Khi khắc phục và bàn giao

- [ ] Template source là nguồn tin cậy; dữ liệu user chỉ vào context.
- [ ] Template names/paths được chọn từ allowlist khi cần.
- [ ] Output escaping phù hợp XSS, không bị nhầm là fix SSTI.
- [ ] Nếu cho phép template tùy biến, có capability/data allowlist, quota và isolation.
- [ ] Có unit/integration regressions cho cả input trực tiếp và stored input.
- [ ] Quét lại SAST đúng revision và kiểm DAST ở bản deploy chứa fix khi cần.
- [ ] Ghi confirmed/false positive/inconclusive theo bằng chứng, không chỉ severity.
- [ ] Lưu giới hạn và những renderer chưa được kiểm.
- [ ] Dọn dữ liệu test, tệp email/PDF và thu hồi credential theo chính sách.

### Ghi nhớ

- **SSTI** là việc **dữ liệu không tin cậy bị diễn giải như cú pháp template ở server**, không phải mọi chỗ có `{{...}}`.
- **Điểm sửa ưu tiên** là **không ghép input vào template source**, mà dùng template cố định và truyền dữ liệu qua model/context.
- **Autoescape, blacklist, WAF và sandbox** không thay cho việc bảo vệ ranh giới dữ liệu–mã template.
- **Khả năng và tác động** phụ thuộc engine, context, quyền và môi trường; không suy mọi SSTI đều thành thực thi mã hệ điều hành.
- **Semgrep/CodeQL** hỗ trợ tìm source→sink và chỗ cần review; **ZAP/DAST** cung cấp bằng chứng runtime trong scope nhưng cần endpoint, session và phép thử phù hợp.
- **Bằng chứng tốt** có control, test vô hại, response thô, code revision, limitations và regression; “0 alerts” không có nghĩa không có lỗi.
- **Kiểm thử có kiểm soát** phải dùng tài khoản/dữ liệu giả, scope rõ, không truy cập file/secret nội bộ và có cleanup sau mỗi lượt.
