# Disable dangerous helper: vô hiệu hóa helper nguy hiểm để phòng Template Injection

Một hệ thống gửi email, dựng báo cáo, tạo hóa đơn hoặc hiển thị trang web thường sử dụng **template engine**. Template chứa bố cục do ứng dụng định nghĩa, còn tên khách hàng, giá tiền và trạng thái đơn hàng được đưa vào như **dữ liệu**. Để hỗ trợ tái sử dụng, nhiều engine có **helper**, **filter**, **function**, **global**, **tag**, **extension** hoặc cơ chế gọi phương thức từ template.

Những điểm mở rộng này rất hữu ích, nhưng cũng là nguồn tăng quyền đáng kể: một helper có thể truy cập filesystem, gọi dịch vụ mạng, chạy câu lệnh, đọc cấu hình, truy cập database, diễn giải chuỗi thành biểu thức mới hoặc trả HTML được đánh dấu “an toàn”. Nếu người dùng được kiểm soát **template source** hoặc lựa chọn helper tùy ý, dữ liệu không tin cậy có thể trở thành **cú pháp và lời gọi có đặc quyền**.

**Disable dangerous helper** nghĩa là **không đăng ký, gỡ bỏ hoặc chặn khả năng gọi những helper không cần thiết, có side effect hoặc vượt quyền của trường hợp sử dụng**. Đây là một lớp phòng vệ quan trọng chống **Server-Side Template Injection (SSTI)** và các lỗi liên quan như expression injection, file disclosure, SSRF, command execution, rò rỉ dữ liệu, XSS và từ chối dịch vụ.

Tuy nhiên, **chỉ xóa một helper có tên nguy hiểm không đủ để biến template engine thành sandbox**. Bài học này tập trung vào thiết kế **helper allowlist**, tách template đáng tin khỏi dữ liệu chưa tin cậy, kiểm soát evaluation context, bảo vệ output và kiểm thử những khả năng không mong muốn của engine.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích helper/filter/global/function là gì và vì sao chúng là **capabilities** của template.
- Phân biệt **SSTI**, **expression-language injection**, **XSS**, **unsafe template selection** và **second-order injection**.
- Xác định helper nguy hiểm qua khả năng truy cập hệ điều hành, mạng, database, secret, đánh giá code và đánh dấu HTML tin cậy.
- Thiết kế registry chỉ có các **helper thuần, có kiểu, giới hạn tài nguyên và không có side effect**.
- Cấu hình một số engine như Jinja2 và Handlebars theo hướng **template source đáng tin + data context tối thiểu**.
- Hiểu giới hạn của sandbox, escaping, autoescape, helper removal, quyền filesystem/network và việc chỉ dựa vào blacklist.
- Kiểm thử rằng helper ngoài allowlist **không thể được gọi qua mọi đường thực thi** và không có side effect khi input không hợp lệ.
- Lập checklist review khi thay đổi thư viện, plugin, runtime, template, include/partial hoặc dữ liệu đã lưu.

## 2. Template helper thực chất là gì?

Template thường có các vị trí thế biến:

~~~html
<p>Xin chào {{ customerName }}</p>
<p>Thành tiền: {{ formatMoney(totalCents) }}</p>
~~~

Đây là cú pháp minh họa; cú pháp thực tế phụ thuộc engine. **customerName** là dữ liệu. **formatMoney** là một helper có thể được gọi trong lúc template được render.

Helper hợp lệ có thể:

- Định dạng số và tiền.
- Định dạng ngày tháng theo locale đã định.
- Chuyển một enum trạng thái thành nhãn hiển thị.
- Tạo URL nội bộ từ một ID đã được kiểm tra.
- Chọn một chuỗi bản địa hóa từ bộ catalog cố định.
- Làm phép tính thuần với đầu vào có kiểu.

Nhưng template engine có thể còn cung cấp:

- Gọi method của object trong context.
- Đọc biến global hoặc trạng thái ứng dụng.
- Truy cập helper đã đăng ký bởi framework/plugin.
- Nạp include/partial/template khác theo tên.
- Biến một giá trị thành HTML không escape.
- Sử dụng biểu thức hoặc filter có khả năng truy cập dữ liệu/IO.

**Không phải mọi engine đều dùng từ “helper”.** Jinja2 thường nói tới globals, filters, tests; Handlebars có helpers và partials; Twig có functions/filters/tags; hệ thống Java có expression objects, beans, method invocation; một số CMS có shortcodes và plugins. Khi review, cần tìm **mọi khả năng mà template có thể kích hoạt**, không chỉ API có chữ helper.

### 2.1. Helper là một capability

Giả sử một helper có tác dụng:

~~~python
# Đây là ví dụ về helper KHÔNG NÊN expose cho template.
def unsafe_read_file(path: str) -> str:
    return open(path, encoding="utf-8").read()
~~~

Nếu template được gọi helper này với một đường dẫn do người dùng chọn, template có khả năng đọc file với **quyền của process đang render**. Rủi ro không nằm ở tên **unsafe_read_file**, mà ở **năng lực IO** mà helper cấp.

Tương tự, một helper truy vấn database hoặc gửi HTTP request có thể gây lộ dữ liệu và SSRF dù tên của nó chỉ là **lookup**, **fetch**, **resolve** hoặc **formatExtended**.

**Nguyên tắc:** Mỗi callable được expose trong template context phải được review như một **quyền**. Nếu không cần quyền đó để hiển thị dữ liệu, không đưa callable vào template engine.

### 2.2. Template source và template data khác nhau

| Đối tượng | Ai sở hữu? | Vai trò mong muốn |
| --- | --- | --- |
| Template source | Developer hoặc hệ thống phát hành đáng tin | Quyết định cấu trúc render |
| Placeholder/value | User, database, partner, API | Chỉ là dữ liệu hiển thị |
| Helper registry | Backend/engine configuration được kiểm soát | Quyết định những hàm template được gọi |
| Render context | Backend tạo từ data view được phép | Chỉ chứa các giá trị cần thiết |
| Template name | Server map từ enum hoặc ID được cấp quyền | Chọn một mẫu đã được phép |
| Template output | Dữ liệu được tạo ra | Cần encode/validate theo nơi sử dụng |

SSTI thường xuất hiện khi **template source** bị điều khiển bởi nguồn không tin cậy hoặc khi ứng dụng tự ghép dữ liệu vào template source trước khi compile.

## 3. Đường đi từ dữ liệu đến helper nguy hiểm

~~~mermaid
flowchart TD
    A["HTTP, form, webhook, saved template,<br/>queue hoặc cấu hình từ partner"] --> B["Parse và xác thực dữ liệu"]
    B --> C{"Input được dùng ở đâu?"}
    C --> D["Dữ liệu render: bind vào<br/>template do server sở hữu"]
    C --> E["Template source/expression<br/>do người dùng điều khiển"]
    E --> F["Template engine phân tích<br/>cú pháp và gọi helper"]
    F --> G["Helper registry / context<br/>function, filter, object method"]
    G --> H["Filesystem / network / database<br/>secret / command / HTML"]
    D --> I["Output encoding theo context"]
    H --> I
    X["Phòng vệ: source cố định,<br/>allowlist helper, sandbox và quyền tối thiểu"] -.-> F
~~~

Các thành phần cần kiểm tra:

1. **Source:** nội dung từ user, CMS editor, partner template, saved email body, hoặc trường JSON được ghép vào template.
2. **Compiler/evaluator:** engine nào compile template? Có compile lại chuỗi ở bước khác không?
3. **Context:** template thấy những biến, object và callable nào?
4. **Registry:** có helper/filter/global mặc định, helper do app đăng ký, plugin hoặc extension nào?
5. **Privilege:** những callable đó chạy với database/cloud/service credentials nào?
6. **Output:** nội dung được gửi sang HTML, email, PDF, JavaScript, shell hay một hệ thống khác?
7. **Resource:** có giới hạn thời gian render, số lần gọi helper, độ sâu include, kích thước output không?

Nếu template source chỉ do server quản lý và value được bind đúng, người dùng không tự động có quyền gọi helper qua việc nhập ký tự giống template syntax. Nếu ứng dụng **compile lại** nội dung người dùng như template, ranh giới có thể bị phá.

## 4. Nhận diện Server-Side Template Injection

Ví dụ với Jinja2/Python:

~~~python
from jinja2 import Template

# KHÔNG AN TOÀN nếu template_source được lấy từ request.
def unsafe_preview(template_source: str, context: dict):
    return Template(template_source).render(**context)
~~~

Một người dùng được nhập thông tin cá nhân, nhưng backend lại gọi **Template(userText)** để biên dịch toàn bộ văn bản như template. Nếu engine cho phép biểu thức, helper hoặc property access, đây có thể là một SSTI sink.

Thiết kế an toàn hơn khi mẫu được sở hữu bởi ứng dụng:

~~~python
from jinja2 import Environment, FileSystemLoader, select_autoescape

env = Environment(
    loader=FileSystemLoader("/opt/app/templates"),
    autoescape=select_autoescape(["html", "xml"])
)

template = env.get_template("welcome.html")  # tên do server chọn
html_output = template.render(customer_name=validated_display_name)
~~~

Trong ví dụ an toàn hơn, **customer_name** được truyền như một biến; nó không được compile thành cú pháp Jinja2 mới.

**Điểm cần phân biệt:** nếu một developer cố ý tạo template động từ các đoạn có dữ liệu:

~~~python
# KHÔNG AN TOÀN: ghép userText vào SOURCE trước khi render.
template_source = "<p>Xin chào " + user_text + "</p>"
html_output = env.from_string(template_source).render()
~~~

thì escaping HTML sau đó không chữa được việc input đã bị **template engine** phân tích trước đó.

### 4.1. Test đơn giản về trust boundary

Với dữ liệu:

~~~text
Người dùng nhập:
  Xin chào {{ name }}
~~~

Ứng dụng có chức năng **lưu lời nhắn thuần văn bản** nên hiển thị chính xác nội dung mà người dùng nhập (với HTML encoding khi render), không tự coi cặp dấu ngoặc là cú pháp template.

Nếu hệ thống thay **{{ name }}** thành một biến trong context, đó là tín hiệu người dùng đã điều khiển **template source** hoặc có bước render lặp lại. Điều này cần được điều tra, nhưng **không tự chứng minh có thể thực thi code**: rủi ro thực tế còn phụ thuộc engine, registry, context và quyền.

## 5. Phân loại dangerous helper theo năng lực

| Loại helper/capability | Ví dụ hành vi | Rủi ro |
| --- | --- | --- |
| **OS/process execution** | Chạy chương trình hoặc shell command | Command injection, thay đổi hệ thống |
| **Filesystem IO** | Đọc/ghi file tùy path | Rò rỉ secret, ghi đè dữ liệu |
| **Network/HTTP** | Gửi request đến URL tùy ý | SSRF, truy cập mạng nội bộ, exfiltration |
| **Database/query** | Chạy truy vấn từ string | SQL/NoSQL injection, vượt quyền dữ liệu |
| **Dynamic evaluation** | Eval/compile code hoặc template mới | Code injection, sandbox bypass |
| **Reflection/object traversal** | Gọi method, class, property tùy ý | Truy cập API không được công bố |
| **Raw HTML/trust markers** | Đánh dấu output “safe”, bỏ escaping | XSS, HTML injection |
| **Dynamic include/partial** | Chọn tệp/template theo tên bất kỳ | Đọc template nhạy cảm, thông tin ngoài quyền |
| **Secret/config access** | Truy cập env, token, key hoặc service container | Lộ credential |
| **Heavy computation** | Regex, recursion, vòng lặp lớn, tạo output khổng lồ | CPU/memory DoS |
| **Write/action helpers** | Gửi email, ghi file, cập nhật trạng thái | Side effect không được ủy quyền |

**Một helper không nguy hiểm chỉ vì tên chứa “file” hoặc “fetch”.** Quyết định phải dựa trên **hành vi thực**, kiểu argument, những đối tượng nó sử dụng, quyền của process và độ tin cậy của template source.

### 5.1. Helper đọc dữ liệu cũng cần kiểm tra quyền

Giả sử một helper có tên **loadCustomer(customerId)**. Nếu nó dùng service account đọc được mọi tenant và nhận ID từ template, một template bất thường có thể truy cập khách hàng ngoài quyền. Đây có thể là **authorization flaw**, kể cả khi helper không thực thi mã hệ điều hành.

Lớp bảo vệ gồm:

- Không expose helper đó nếu template không cần.
- Nếu cần, thay bằng backend tải dữ liệu đã kiểm tra quyền **trước khi render**.
- Chỉ chuyển một **view/DTO tối thiểu** vào context.
- Áp authorization tại nơi truy xuất dữ liệu, không suy luận từ ID trong template.

### 5.2. Helper đánh dấu “safe” có thể nguy hiểm dù không gọi IO

Một helper trả lại string nhưng đánh dấu là **trusted HTML** có thể bỏ qua autoescaping. Nếu string chứa dữ liệu user, output có thể trở thành markup/script trong browser.

Đây là **XSS**, không nhất thiết là SSTI. Một cấu hình phòng SSTI tốt vẫn phải tránh việc trao quyền tắt HTML escaping cho dữ liệu chưa tin cậy.

### 5.3. Helper thuần cũng cần giới hạn tài nguyên

Một helper chỉ làm tính toán hoặc format nhưng cho phép input cực dài, recursion hoặc regex nặng có thể gây DoS. Tính **pure** là điều kiện tốt, nhưng còn phải có **bounded cost** và kiểm soát kiểu.

## 6. Chiến lược ưu tiên: không để user gửi template source

Đối với email xác nhận, hóa đơn, trang chi tiết đơn hàng hay nội dung thông báo, backend thường đã biết mẫu nào cần render. Khi đó:

1. Template được lưu trong thư mục hoặc artifact phát hành đáng tin cậy.
2. Client chỉ gửi **ID nghiệp vụ**, dữ liệu hoặc lựa chọn mẫu đã allowlist.
3. Backend nạp template theo một khóa cố định do server ánh xạ.
4. Backend tạo context tối thiểu từ dữ liệu đã kiểm tra quyền.
5. Render một lần, không compile lại nội dung đã render.
6. Encode/escape theo ngữ cảnh đầu ra và kiểm thử.

Một API như:

~~~json
{
  "template": "invoice",
  "invoiceId": "INV-1001"
}
~~~

nên map **invoice** sang một template ID cụ thể:

~~~text
invoice -> billing/invoice.html
receipt -> billing/receipt.html
~~~

Không cho client gửi đường dẫn như **../../secrets**, tên template thuộc nhóm khác hoặc nguyên nội dung template source.

### 6.1. Không biến user text thành template source

Bài toán: người dùng nhập lời nhắn cho email.

**Sai:** Nối lời nhắn vào template source rồi compile toàn bộ email.

**Đúng hướng:** Giữ mẫu:

~~~html
<p>Lời nhắn:</p>
<div>{{ message }}</div>
~~~

và truyền **message** như một giá trị string. Nếu engine dùng syntax khác, dùng API binding tương ứng. Cần bật autoescape cho output HTML và không ép value sang safe markup nếu chưa qua chính sách xử lý rich text phù hợp.

### 6.2. Chọn một template cố định thay vì sửa helper registry mỗi request

Một số hệ thống cho mỗi user được “bật/tắt helper” bằng cách thêm/xóa helper trên registry global ngay khi request đến. Cách này dễ gây **race** và rò rỉ quyền giữa request:

~~~text
Request A (admin) bật helper nội bộ
        ├── render đang chạy
Request B (user) dùng cùng môi trường engine
        └── bất ngờ thấy helper vừa được bật
~~~

Hãy tạo **engine instance/policy riêng** theo trust level hoặc use case, cấu hình registry một lần trước khi phục vụ request, và không để user cập nhật registry toàn cục.

## 7. Quy trình vô hiệu hóa helper nguy hiểm

### Bước 1: Lập inventory toàn bộ điểm mở rộng

Cần tìm:

- Helper do ứng dụng đăng ký trực tiếp.
- Helper mặc định của engine.
- Filters, tests, globals, tags, custom functions.
- Plugins, extensions và middleware tự đăng ký.
- Helpers import từ shared library.
- Helper được tạo/khai báo lúc runtime bởi module khác.
- Objects trong context có method/property getter gọi được.
- Include/partial/template lookup và custom loader.
- Các cơ chế **safe/escape bypass**.

Không chỉ tìm các hàm có tên **registerHelper**; từng engine có nhiều cách đưa khả năng vào template.

### Bước 2: Gắn mức độ tin cậy cho từng use case

| Use case | Template source | Context | Mức kiểm soát cần thiết |
| --- | --- | --- | --- |
| Hóa đơn từ repo | Đáng tin | Dữ liệu customer/invoice | Escape output, context tối thiểu |
| Email thông báo server-owned | Đáng tin | Dữ liệu nghiệp vụ | Helper pure allowlist |
| Giao diện preview CMS editor | Có thể do user chỉnh | Dữ liệu preview | Tách trust level, hạn chế engine |
| Partner-supplied template | Không tin cậy | Dữ liệu partner/khách hàng | Không chạy evaluator tổng quát trên server |
| Rule/template lưu DB từ user | Không tin cậy dù đã lưu | Context tại thời điểm render | Revalidate và versioned policy |

### Bước 3: Phân loại helper theo capability

Với mỗi helper, xác định:

- Nhận những tham số nào? Có kiểm tra type, range, length?
- Có gọi file, network, database, shell, eval hay reflection?
- Có access đến object trong application container không?
- Có trả raw HTML hoặc đối tượng đã đánh dấu safe không?
- Có thể tạo vòng lặp/recursive call hay đọc dữ liệu khối lượng lớn?
- Có phụ thuộc vào identity, tenant, role và transaction?
- Có thể được gọi từ template source do user kiểm soát không?

### Bước 4: Đổi từ “deny nguy hiểm” sang “allow cần thiết”

Không duy trì một danh sách tên cấm ngắn như **exec**, **shell**, **readFile** rồi mặc định chấp nhận mọi helper còn lại. Một plugin mới có thể đăng ký helper có quyền tương đương nhưng tên khác.

**An toàn hơn:** Với use case cụ thể, tạo registry mới chỉ có 1–3 helper thực sự cần, ví dụ **formatMoney**, **localizeLabel**, **formatDate**. Các helper không được khai báo có chủ đích sẽ không tồn tại trong context.

### Bước 5: Gỡ helper khỏi engine instance được phục vụ

Tùy engine, có thể unregister, xóa khỏi globals/filters hoặc không đăng ký ngay từ đầu. Kiểm tra:

- Helper có bị engine/plugin tự đăng ký lại sau khởi tạo không?
- Template đã compile/cache từ trước có giữ tham chiếu callable không?
- Có shared instance khác vẫn expose helper không?
- Các nhánh render email, PDF, notification, preview có dùng cùng cấu hình không?
- Một context object có thể gọi chức năng tương đương dù helper đã bị xóa không?

Đừng đánh giá chỉ bằng việc một tên biến vắng trong registry. **Không còn đường gọi đến capability** mới là mục tiêu.

### Bước 6: Giới hạn context, quyền và tài nguyên

Helper không tồn tại nhưng template vẫn có thể duyệt object graph hoặc dynamic include. Cần giảm context và áp policy của engine, service account, filesystem/network, resource quota.

### Bước 7: Thêm test chạy trên chính cấu hình production

Kiểm tra helper ngoài allowlist không xuất hiện trong registry và không thể kích hoạt side effect. Dùng fixture/mock test, không dùng file/secret thật làm đối tượng thử nghiệm.

### Bước 8: Khóa policy và theo dõi thay đổi

Review mọi lần thêm plugin, version engine, helper mới, template mới hoặc endpoint preview mới. Registry của template engine là một phần của **security-sensitive configuration**, không phải chỉ là tiện ích hiển thị.

## 8. Ví dụ Jinja2: registry tối thiểu cho template đáng tin

Giả sử backend Python cần render trang hóa đơn với dữ liệu user và một helper định dạng tiền. Mẫu Jinja2:

~~~html
<h2>Hóa đơn</h2>
<p>Khách hàng: {{ customer_name }}</p>
<p>Tổng: {{ format_cents(total_cents) }}</p>
~~~

Ứng dụng tạo engine riêng cho hóa đơn:

~~~python
from pathlib import Path
from jinja2 import (
    FileSystemLoader,
    StrictUndefined,
    select_autoescape,
)
from jinja2.sandbox import SandboxedEnvironment

TRUSTED_TEMPLATE_DIR = Path("/opt/app/templates")

def format_cents(value: int) -> str:
    if type(value) is not int:
        raise ValueError("total_cents must be integer")
    if value < 0 or value > 1_000_000_000:
        raise ValueError("total_cents out of range")
    return f"{value // 100}.{value % 100:02d}"

def build_invoice_environment() -> SandboxedEnvironment:
    env = SandboxedEnvironment(
        loader=FileSystemLoader(str(TRUSTED_TEMPLATE_DIR)),
        autoescape=select_autoescape(["html", "xml"]),
        undefined=StrictUndefined,
    )

    # Loại các globals mặc định khỏi instance này.
    # Chỉ đưa trở lại capability thực sự cần.
    env.globals.clear()
    env.globals["format_cents"] = format_cents

    return env

# Khởi tạo một lần cho use case invoice.
invoice_env = build_invoice_environment()

def render_invoice(
    customer_name: str,
    total_cents: int
) -> str:
    if not isinstance(customer_name, str):
        raise ValueError("customer_name must be text")
    if len(customer_name) > 120:
        raise ValueError("customer_name too long")

    template = invoice_env.get_template("billing/invoice.html")
    return template.render(
        customer_name=customer_name,
        total_cents=total_cents,
    )
~~~

### 8.1. Ý nghĩa bảo mật của từng lựa chọn

**FileSystemLoader:** Nạp mẫu từ thư mục phát hành đáng tin. Không truyền trực tiếp filename/path từ request vào **get_template()**.

**SandboxedEnvironment:** Cung cấp một số kiểm soát truy cập thuộc tính và khả năng callable theo chính sách sandbox của Jinja2. Nó **không đủ để thực thi template không tin cậy với quyền bất kỳ**, cũng không ngăn mọi kiểu tiêu hao CPU/RAM hoặc helper tùy chỉnh có side effect.

**env.globals.clear():** Loại globals mặc định khỏi **engine instance này**. Sau đó chỉ đăng ký **format_cents**. Đây là chính sách cho globals, không đồng nghĩa đã xóa toàn bộ filters/tests/tags/builtins hoặc mọi đường capability của Jinja2.

**format_cents:** Hàm chỉ định dạng integer trong range; không gọi database, filesystem, network, eval hoặc service object. Kiểm tra **type(value) is int** để không nhận bool như int trong Python.

**autoescape:** Giúp escape dữ liệu đi vào HTML ở những ngữ cảnh mà Jinja2 autoescaping áp dụng. Không thay thế việc tách template source khỏi data hoặc chống XSS trong URL/JavaScript/CSS context nếu áp sai.

**StrictUndefined:** Khi template truy cập biến chưa khai báo, engine báo lỗi thay vì âm thầm sử dụng giá trị rỗng. Điều này giúp phát hiện lỗi cấu hình; không phải lớp phòng SSTI độc lập.

**Context tối thiểu:** Chỉ truyền **customer_name** và **total_cents**, không đưa **request**, **app**, **db**, **os**, **config** hoặc object có method nhạy cảm.

### 8.2. Những điều ví dụ KHÔNG chứng minh

- Không chứng minh Jinja2 sandbox có thể chạy mọi template source của user một cách an toàn.
- Không chứng minh mọi built-in filter/test đều bị loại bỏ; **env.globals.clear()** chỉ tác động tới globals.
- Không chứng minh template do developer viết không chứa đoạn include hoặc biểu thức nguy hiểm khác.
- Không chứng minh helper không thể được đăng ký lại bởi plugin.
- Không chứng minh output HTML an toàn trong mọi ngữ cảnh, nhất là khi template dùng raw HTML, unsafe URL hoặc inline JavaScript.
- Không chứng minh filesystem permissions hay network access đã được giảm.

**Cách sử dụng phù hợp:** Đây là một engine instance đã được thu hẹp khả năng để render **template source đáng tin** với dữ liệu không tin cậy. Nếu sản phẩm muốn cho người dùng viết Jinja2 template đầy đủ, cần thiết kế kiến trúc riêng cho untrusted template execution.

### 8.3. Khi cần vô hiệu hóa một global hoặc filter cụ thể

Một Jinja2 environment có những registry như **globals**, **filters** và **tests**. Với engine instance thuộc quyền backend, có thể kiểm tra và loại bỏ các entry đã đăng ký không được phép:

~~~python
# Ví dụ mang tính minh họa cho instance do ứng dụng quản lý.
env.globals.pop("internal_lookup", None)
env.filters.pop("unsafe_markup", None)
env.tests.pop("custom_sensitive_test", None)

assert "internal_lookup" not in env.globals
assert "unsafe_markup" not in env.filters
assert "custom_sensitive_test" not in env.tests
~~~

Không nên dựa duy nhất vào ba lệnh **pop()** trên khi còn extensions, callables trong context, compiled templates, imports hoặc sandbox policy có đường gọi tương đương.

**Quan trọng:** Cấu hình registry nên hoàn tất **trước khi compile/load template và trước khi bắt đầu xử lý request đồng thời**. Thay đổi registry động sau khi template đã cache có thể gây hành vi khó dự đoán. Dùng instance mới hoặc restart deployment theo kế hoạch khi cần đổi policy.

## 9. Ví dụ Handlebars: chỉ đăng ký helper thuần

Handlebars được dùng ở nhiều ứng dụng Node.js để dựng template logic nhẹ. Nó có helper, partial và các cú pháp output escaping. Tạo một **instance riêng** giúp quản lý helper theo use case, thay vì đăng ký toàn cục cho mọi màn hình.

Ví dụ backend tự quản lý template source:

~~~javascript
import Handlebars from "handlebars";

function createInvoiceRenderer() {
  const hbs = Handlebars.create();

  // Chỉ đăng ký helper thuần do backend kiểm soát.
  hbs.registerHelper("formatCents", (value) => {
    if (!Number.isSafeInteger(value) || value < 0
        || value > 1_000_000_000) {
      throw new Error("invalid_amount");
    }
    return String(Math.floor(value / 100))
      + "." + String(value % 100).padStart(2, "0");
  });

  // Nguồn template cố định do ứng dụng phát hành.
  const invoiceTemplate = hbs.compile(
    "<h2>Hóa đơn</h2>"
    + "<p>Khách: {{customerName}}</p>"
    + "<p>Thành tiền: {{formatCents totalCents}}</p>"
  );

  return (view) => {
    if (typeof view.customerName !== "string"
        || view.customerName.length > 120) {
      throw new Error("invalid_customer_name");
    }

    return invoiceTemplate({
      customerName: view.customerName,
      totalCents: view.totalCents
    });
  };
}

const renderInvoice = createInvoiceRenderer();
~~~

**Lợi ích của instance riêng:** Helper tự viết được giới hạn trong một vùng dùng; không cần thêm các helper IO hay debug vào registry chung.

**Output:** Với cú pháp **{{...}}**, Handlebars thông thường HTML-escape giá trị. Không chuyển dữ liệu user thành **SafeString** hoặc dùng **triple-stash** nếu không có chính sách rich HTML được xử lý an toàn.

**Giới hạn:** Instance mới không đồng nghĩa engine đã mất tất cả **built-in helpers**, khả năng truy cập properties hoặc partials. Cần review engine version, security advisories, runtime options và cơ chế extension. Không tắt những chính sách bảo vệ prototype access để “sửa lỗi template” mà không đánh giá rủi ro.

### 9.1. Không coi tên helper là cơ chế bảo mật

Một số code đăng ký helper như:

~~~javascript
// KHÔNG NÊN: helper có side effect và nhận tham số tự do.
hbs.registerHelper("fetchRemote", async (url) => {
  return await networkClient.get(url);
});
~~~

Ngoài nguy cơ SSRF/quyền mạng, các template engine đồng bộ có thể không xử lý async helper theo cách ứng dụng kỳ vọng. Đây là dấu hiệu **đưa nghiệp vụ IO vào lớp presentation**.

Thiết kế tốt hơn: Backend thực hiện lookup được phân quyền trước, tạo DTO chứa dữ liệu cần hiển thị, rồi template chỉ format các giá trị.

### 9.2. Cẩn trọng với partials và lookup

Một template có thể sử dụng partials hoặc các helper tra cứu thuộc tính. Nếu caller chọn tên partial hoặc property path tùy ý, đó là một **lựa chọn cấu trúc** có thể vượt hợp đồng. Nên:

- Chỉ đăng ký partials nằm trong tập đã kiểm soát.
- Không compile một partial do user gửi như template source trừ khi đó là tính năng chủ đích, được cô lập.
- Không expose toàn bộ application object graph làm context.
- Giới hạn lookup/property access theo API và runtime version.
- Không coi việc chỉ xóa một helper custom là đủ để kiểm soát mọi syntax built-in.

## 10. Khác biệt theo engine: không có một nút “disable helper” chung

| Engine / hệ sinh thái | Điểm mở rộng thường gặp | Câu hỏi kiểm tra |
| --- | --- | --- |
| **Jinja2 / Python** | globals, filters, tests, extensions, loader, sandbox policy | Template source có tin cậy? Registry có callable IO? |
| **Handlebars / Node.js** | helpers, partials, properties, SafeString, runtime options | Custom helper có side effect? Có triple-stash? |
| **Twig / PHP** | functions, filters, tags, extensions, sandbox policy | Sandbox cho phép tag/filter/function nào? |
| **Nunjucks / JavaScript** | filters, globals, extensions, includes | Có đăng ký global/service/async function ngoài quyền? |
| **FreeMarker / Java** | object wrapper, built-ins, template models, APIs | Template có thể truy cập method/class và object graph nào? |
| **Thymeleaf / Spring** | expression objects, dialects, utility objects, bean access | Expression và context được giới hạn ra sao? |
| **Django template system** | filters, tags, custom libraries | Có custom tag gọi DB/file/network hay đánh dấu safe không? |
| **Template/CMS plugins** | shortcodes, component resolvers, plugin calls | Plugin có thể thực hiện action hoặc IO không? |

**Bảng trên mô tả bề mặt kiểm soát, không phải hướng dẫn gọi API đồng nhất.** Các phiên bản của cùng engine có thể thay đổi tính năng, default escaping, sandbox và khuyến nghị bảo mật. Khi triển khai thực tế, cần kiểm tra documentation của **đúng version và cấu hình** đang chạy.

### 10.1. Twig sandbox

Twig có cơ chế **Sandbox** và chính sách cho phép các tag, filter, function, method hoặc property theo cách engine hỗ trợ. Khi xử lý template source kém tin cậy, đây là một lớp giới hạn hữu ích, nhưng policy phải thực sự chặn capability ngoài yêu cầu.

Nếu một function được allowlist mà bản thân nó đọc file hoặc truy cập service có quyền rộng, sandbox không tự biến function ấy thành an toàn. **Allowlist tên function phải đi đôi với review hành vi và quyền của function**.

### 10.2. FreeMarker và object exposure

Trong các engine Java, template model hoặc object wrapper có thể expose methods/properties của object tùy chính sách. Không nên đưa nguyên bean có thể truy cập service, session hoặc class metadata vào context.

Cách thiết kế an toàn hơn là truyền DTO chỉ chứa string, number, boolean và collection có giới hạn. Kiểm tra các tùy chọn object wrapper, API exposure và template loader theo version để tránh mở rộng khả năng ngoài dự kiến.

### 10.3. Thymeleaf và expression context

Một template dùng expression language có thể truy cập utility objects hoặc đối tượng được cho phép trong evaluation context. Nếu client được kiểm soát expression text, đó là một vấn đề khác với việc backend chỉ bind một value để hiển thị.

Ưu tiên giữ template view do server quản lý, không compile expression từ request, và không expose application/service objects vượt nhu cầu.

### 10.4. Custom plugin có thể làm thay đổi threat model

Một plugin theme hoặc addon có thể bổ sung helper mà ứng dụng chính không biết. Cần quy trình:

1. Review quyền của plugin và helper.
2. Kiểm tra cách plugin đăng ký vào engine instance.
3. Chạy regression tests sau khi thêm hoặc nâng cấp plugin.
4. Ghi rõ use case nào được gọi helper mới.
5. Cập nhật allowlist và tài liệu bảo mật cùng code.

## 11. Safe helper nên có những thuộc tính nào?

Một helper được phép trong template chưa chắc phải “tuyệt đối đơn giản”, nhưng thiết kế tối thiểu nên đáp ứng:

| Thuộc tính | Ý nghĩa | Cách xác minh |
| --- | --- | --- |
| **Pure** | Không đọc/ghi dữ liệu ngoài argument, không side effect | Unit test, code review |
| **Deterministic** | Cùng input/context dẫn đến cùng kết quả theo policy | Test lặp, không phụ thuộc state ẩn |
| **Typed** | Kiểu argument rõ | Schema/type checks |
| **Bounded cost** | Có giới hạn kích thước và công việc | Limits và profiling |
| **No IO** | Không filesystem/network/DB/shell | Mock và dependency review |
| **No dynamic eval** | Không compile text thành code/template | Static review và test |
| **Least exposure** | Không nhận nguyên request/app/service objects | Context inspection |
| **Output-safe** | Kết quả được xử lý theo context output | XSS tests |
| **No privilege bypass** | Không tự quyết định role hoặc owner | Authorization tests |

### 11.1. Ví dụ safe format helper

~~~python
def status_label(status: str) -> str:
    labels = {
        "pending": "Đang xử lý",
        "paid": "Đã thanh toán",
        "cancelled": "Đã hủy",
    }

    if status not in labels:
        raise ValueError("unsupported status")

    return labels[status]
~~~

Nó không gọi database hay mạng, không compile expression, và chỉ map enum sang string. Nếu helper được áp dụng trong HTML, output vẫn phải đi qua escaping phù hợp.

### 11.2. Vì sao “read-only helper” chưa chắc đủ?

Một helper chỉ đọc có thể lấy:

- API token, internal configuration hoặc password.
- Record thuộc tenant khác.
- Tệp trên filesystem mà process có quyền.
- Endpoint nội bộ qua network.
- Dữ liệu hàng triệu bản ghi gây cạn tài nguyên.

**Read-only ở lớp code không đồng nghĩa “được phép đọc mọi thứ”.** Tốt hơn là chuẩn bị dữ liệu đã phân quyền trong backend trước rồi mới render.

### 11.3. Helper có thể trở thành sink khác

Một helper **markdownToHtml** có thể chuyển Markdown có HTML/raw links thành HTML; khi đó đầu ra có thể gây XSS nếu không được sanitize theo policy. Một helper **queryBuilder** hoặc **runReport** có thể biến dữ liệu thành SQL/NoSQL query. Một helper **renderNested** có thể tạo second-order SSTI nếu nó compile lại user text.

Mỗi helper phải được review theo **ngôn ngữ đích** mà nó tạo ra, không chỉ theo cú pháp template bên ngoài.

## 12. Hạn chế dữ liệu đưa vào render context

Một anti-pattern thường gặp:

~~~python
# KHÔNG NÊN: context chứa cả object ứng dụng và request.
template.render(
    request=request,
    app=app,
    database=db,
    config=config,
    current_user=user_object,
)
~~~

Dù template là đáng tin hôm nay, một lỗi template selection hoặc SSTI ngày mai có thể khiến các object này trở thành bề mặt truy cập quá rộng.

Thiết kế phù hợp hơn:

~~~python
def make_invoice_view(invoice, customer):
    return {
        "invoice_id": str(invoice.public_id),
        "customer_name": str(customer.display_name),
        "total_cents": int(invoice.total_cents),
        "currency": "VND",
    }
~~~

**Điều kiện:** Trước khi tạo view, backend phải xác minh invoice và customer thuộc phạm vi user được phép truy cập. Không dùng ID hoặc tenant do user gửi để suy ra quyền.

### 12.1. Tránh context chứa callable

Một object có phương thức **delete()**, **save()**, **loadSecret()**, **fetch()** hoặc property getter có side effect có thể trao quyền hành động cho template nếu engine cho phép gọi methods.

Ngay cả object nhìn như chỉ có thuộc tính cũng có thể chứa getter động. Tạo DTO chứa primitive và collection đơn giản, không giữ tham chiếu tới service layer, ORM session, request object hay cloud client.

### 12.2. Chặn prototype/object graph access khi engine hỗ trợ

Trong JavaScript và Java, object có thể có prototype, class metadata hoặc reflection. Những cơ chế này thay đổi theo engine và version, nhưng kết luận thiết kế giống nhau: **không expose object graph rộng để template tự khám phá**.

Khi chuyển data vào template, dùng plain data object đã được chọn field, schema-validated, không giữ method nhạy cảm. Việc tạo plain object không thay thế template source trust và engine policy; đây là một lớp giảm bề mặt.

### 12.3. Context giữa các tenant không được chia sẻ

Một compiled template có thể được cache, nhưng **render context chứa identity, dữ liệu và helper động của tenant A** không nên bị tái sử dụng cho tenant B. Không dùng global mutable state để đặt currentUser hoặc currentTenant trên engine instance.

Nếu có helper được phép dựa trên tenant, nên:

- Truyền dữ liệu đã kiểm tra quyền vào context cho từng render.
- Không expose helper đọc trực tiếp arbitrary tenant ID.
- Tránh cache kết quả không gắn tenant/permission.
- Test các request đồng thời khác tenant.

## 13. Autoescaping và dangerous helper không giải quyết cùng một vấn đề

Một template có thể chứa data từ user cần hiển thị trong HTML. Engine thường hỗ trợ **autoescape** cho những vị trí output text/HTML được hỗ trợ. Tuy nhiên, một helper đánh dấu output safe có thể làm engine bỏ qua escaping.

### 13.1. Hai lớp lỗi khác nhau

| Tình huống | Vấn đề | Phòng vệ |
| --- | --- | --- |
| User text bị compile như template | SSTI / expression injection | Không compile user text; giữ source tin cậy |
| Helper được phép chạy file/network | Capability exposure | Không đăng ký helper, giảm quyền |
| User text được render thành HTML không escape | XSS | Contextual output encoding |
| Helper trả raw HTML từ user input | XSS / sanitizer bypass | Không tạo SafeString/trusted HTML tùy ý |
| Template có URL do user kiểm soát | URL-based XSS hoặc redirect | URL validation, scheme allowlist |
| User text được chèn vào JavaScript/CSS | Context-specific injection | Không nhúng trực tiếp; encoding/API phù hợp |
| Render output được biên dịch tiếp như template | Second-order SSTI | Không compile lại output không tin cậy |

Một hệ thống có thể **không mắc SSTI** nhưng vẫn mắc XSS do helper raw HTML; hoặc không mắc XSS nhưng vẫn có SSTI thực thi ở backend. Các kiểm soát này không được đánh đồng.

### 13.2. Cẩn trọng với triple-stash và safe markers

Trong nhiều template engine, một syntax như **triple-stash** hoặc filter đánh dấu nội dung **safe** được dùng để chèn HTML nguyên bản. Chỉ sử dụng khi dữ liệu thật sự thuộc nguồn trusted hoặc đã được sanitize bằng thư viện phù hợp với rich HTML.

Không đăng ký helper có tên **rawHtml** mà chỉ lấy input và trả về nội dung được đánh dấu trusted. Nếu use case cần rich text:

1. Chọn tập thẻ/thuộc tính được phép.
2. Dùng HTML sanitizer được duy trì phù hợp context.
3. Kiểm tra URL scheme và dangerous attributes.
4. Giữ chính sách Content Security Policy hỗ trợ nhưng không thay thế sanitizer.
5. Test cả lưu trữ và hiển thị sau này.

### 13.3. Helper tạo URL cũng cần giới hạn

Một helper **linkTo(url)** có thể hợp lệ về định dạng nhưng nguy hiểm nếu chấp nhận bất kỳ scheme/host nào. Trong nhiều use case, tốt hơn là nhận **resource ID** rồi backend tạo URL nội bộ theo route cố định.

Đừng coi việc chuỗi URL đã HTML-escape là đủ. URL validation và HTML attribute encoding giải quyết những vấn đề khác nhau.

## 14. Dynamic include, partial và template selection

Một số engine cho phép include, extend hoặc render template con. Nếu client quyết định **template path**, có thể phát sinh:

- Truy cập template nội bộ không thuộc chức năng.
- Đọc nhầm tệp nếu loader/config không được bảo vệ.
- Render partial có helper/capability rộng hơn dự kiến.
- Vòng lặp include hoặc render quá sâu gây DoS.
- Trộn nội dung giữa các tenant nếu cache/loader sai key.

### 14.1. Map ID nghiệp vụ sang template cố định

~~~typescript
type NoticeKind = "welcome" | "payment_receipt";

const TEMPLATE_NAMES: Record<NoticeKind, string> = {
  welcome: "notices/welcome.html",
  payment_receipt: "notices/payment-receipt.html"
};

function resolveTemplateName(kind: NoticeKind): string {
  return TEMPLATE_NAMES[kind];
}
~~~

Đoạn TypeScript chỉ minh họa ánh xạ tĩnh. **Giá trị kind nhận từ HTTP phải được validate runtime**, không thể dựa vào TypeScript type tại compile-time.

Không chấp nhận templatePath hay partialName bất kỳ từ request. Nếu user được chọn trong một danh sách template đã công bố, phải kiểm tra quyền trên từng template ID.

### 14.2. Loader có thể trở thành capability

Template loader đôi khi đọc filesystem, database, package resources hoặc tải từ nơi khác. Nếu template được phép chọn tên loader/resource tùy ý, template có thể truy cập ngoài phạm vi. Hãy cố định loader roots, chặn remote include nếu không cần, và review resolution/canonicalization theo engine.

Không sử dụng string path sanitization đơn giản như thay **../** làm lớp bảo vệ duy nhất. Thay vào đó dùng ID allowlist và loader được cấu hình ranh giới rõ ràng.

## 15. Sandbox và least privilege: hữu ích nhưng không đủ

Một số engine có sandbox policy để hạn chế attributes, functions, filters hoặc tags. Đây là lớp quan trọng nếu sản phẩm thực sự chấp nhận template source từ người dùng, nhưng cần phân biệt **sandbox policy** với **đảm bảo cách ly hoàn chỉnh**.

### 15.1. Sandbox phụ thuộc engine và version

Các template engine có khả năng và lỗ hổng khác nhau. Một cấu hình sandbox từng được coi là tốt có thể thay đổi khi:

- Nâng cấp engine hoặc runtime.
- Bổ sung extension/plugin.
- Đổi object wrapper/context resolver.
- Thêm helper mới có side effect.
- Thay loader hoặc cơ chế include.
- Cho phép dynamic evaluation hoặc expression import.

Cần theo dõi security advisories và test regression trên đúng version.

### 15.2. Helper được allowlist vẫn có thể nguy hiểm

Sandbox có thể chặn method access lạ, nhưng khi backend **cố ý allowlist một helper gọi HTTP**, template vẫn có thể sử dụng khả năng đó theo policy. Nếu helper không kiểm tra URL/tenant, sandbox không tự bổ sung authorization.

Vì vậy, **nội dung và hành vi của helper** quan trọng hơn việc chỉ có tên nó trong allowlist.

### 15.3. Resource budget

Ngay cả khi helper chỉ format, một template có loop hoặc recursion lớn có thể tiêu thụ nhiều CPU/RAM. Cần xét:

- Maximum template size.
- Maximum nesting/include depth.
- Maximum number of nodes/tags/helpers được gọi.
- Maximum input value/collection length.
- Maximum render duration.
- Maximum output bytes.
- Number of concurrent render jobs.

Không phải engine nào cũng hỗ trợ tất cả limit ở runtime; có thể cần tách worker process và áp CPU/memory/quota bên ngoài. HTTP request timeout **không bảo đảm** hủy một render CPU-bound đang chạy.

### 15.4. Tách worker cho template không tin cậy

Nếu sản phẩm bắt buộc cho tenant upload template source, một kiến trúc kiểm soát có thể là:

~~~text
API nhận template user
  -> validate syntax/DSL, ownership, quota
  -> lưu version và policy
  -> job render trong worker cô lập
     -> context chỉ có data view tối thiểu
     -> helper allowlist / sandbox đúng engine
     -> UID không đặc quyền, filesystem giới hạn
     -> network đóng nếu không cần
     -> không truyền cloud/DB/admin secrets
     -> giới hạn CPU, memory, time, output
  -> validate kết quả trước khi đưa vào downstream
~~~

Với yêu cầu thực thi ngôn ngữ mạnh từ nhiều tenant không tin cậy, có thể phải xem xét isolation mạnh hơn như microVM hoặc dịch vụ chuyên dụng theo threat model. **Một container non-root không tự động là sandbox an toàn** nếu được gắn socket quản trị, secret hoặc network rộng.

### 15.5. Không biến lỗi quyền thành lý do bật helper lại

Nếu một template cũ phụ thuộc vào helper **readFile** hoặc **fetchInternal**, cách khắc phục không phải đăng ký lại helper cho tất cả template. Hãy chuyển việc truy xuất dữ liệu cần thiết sang backend có authorization, rồi truyền kết quả qua context.

## 16. Second-order Template Injection từ template và helper đã lưu

Một hệ thống CMS có thể lưu các trường:

~~~json
{
  "subject": "Thông báo cho khách hàng",
  "body": "Xin chào {{ customerName }}"
}
~~~

Nếu người dùng chỉ có quyền nhập **nội dung văn bản**, mà backend sau đó compile **body** thành template, đó có thể là lỗi **second-order SSTI**: input được lưu như string lúc đầu, nhưng trở thành cú pháp khi job định kỳ hoặc email worker đọc lại.

### 16.1. Tách rich text, placeholder và template source

Cần xác định rõ một trong các hợp đồng:

- **Plain text:** mọi ký tự được xem là văn bản, không compile template.
- **Rich text có kiểm soát:** format được sanitize, không gọi helper tùy ý.
- **Placeholder có giới hạn:** chỉ hỗ trợ một số token cố định như customerName, orderId; resolver do server quản lý.
- **Template source chuyên dụng:** user có quyền thiết kế template, cần grammar/sandbox/quota và khả năng tách biệt.

Không để một trường văn bản bình thường âm thầm trở thành **template source** sau khi được lưu.

### 16.2. Placeholder engine nhỏ có thể phù hợp hơn full template engine

Nếu người dùng chỉ cần thay **{{ customerName }}** hoặc **{{ orderId }}**, có thể dùng một parser token rất nhỏ do ứng dụng sở hữu:

~~~text
Allowed tokens:
  customerName
  orderId
  deliveryDate

Disallowed:
  function calls
  property traversal
  include/partial
  loops
  condition expressions
  arbitrary helper name
~~~

Backend tra token trong một data view đã kiểm tra quyền, áp output encoding phù hợp. Không chạy Jinja2/Handlebars với toàn bộ grammar chỉ để thay vài placeholder đơn giản nếu không có nhu cầu.

### 16.3. Review dữ liệu lưu trước khi đổi engine

Nếu trước đây CMS cho phép helper rộng và nay chuyển sang engine hạn chế:

1. Inventory các saved templates đang có.
2. Xác định owner/tenant và version.
3. Chuyển đổi những template hợp lệ sang grammar mới.
4. Từ chối hoặc tách các template cần helper vượt quyền.
5. Không fallback tự động về engine cũ khi template mới lỗi.
6. Test không cache output/context giữa tenant.

Đây là bài toán migration và security policy, không chỉ đổi một hàm render.

## 17. Kiểm thử: dangerous helper thực sự đã bị vô hiệu hóa chưa?

Một bài kiểm thử tốt cần có **oracle**: điều gì được phép, điều gì bị cấm và bằng chứng nào chứng tỏ không có side effect.

### 17.1. Fixture thử nghiệm

Tạo hai template trong môi trường test:

~~~text
Mẫu hợp lệ:
  Hi {{ customerName }}. Tổng: {{ formatCents totalCents }}

Mẫu ngoài policy:
  {{ dangerousHelper "sample" }}
~~~

Cú pháp trên mang tính minh họa theo kiểu Handlebars. Template ngoài policy phải bị từ chối trong môi trường được cấu hình không có **dangerousHelper**, và **không có file/network/database action nào được thực hiện**.

**Không cần tạo helper thật sự chạy command hoặc đọc secret** để kiểm tra. Dùng mock có bộ đếm side effect hoặc kiểm tra registry/compiled template trong môi trường thử nghiệm cô lập.

### 17.2. Ma trận kiểm thử

| ID | Trường hợp | Kết quả mong đợi |
| --- | --- | --- |
| TH-01 | Template được server chọn, dữ liệu bình thường | Render đúng |
| TH-02 | Dữ liệu chứa cú pháp giống template | Hiển thị literal, không bị compile lần hai |
| TH-03 | User gửi nguyên template source trong field text | Không được compile thành template |
| TH-04 | Helper thuần **formatMoney** với số hợp lệ | Kết quả đúng |
| TH-05 | Helper thuần nhận string thay số | Từ chối theo kiểu |
| TH-06 | Helper thuần nhận số ngoài range | Từ chối |
| TH-07 | Template cố gọi helper không đăng ký | Không thể thực thi |
| TH-08 | Template cố gọi helper cấm qua alias | Không có đường capability tương đương |
| TH-09 | Một plugin đăng ký helper mới | CI/security review phát hiện |
| TH-10 | Engine có built-in globals/filters | Inventory và policy xử lý đúng |
| TH-11 | Template cố truy cập object app/service | Context không expose |
| TH-12 | Property getter có side effect | Object nguy hiểm không có trong context |
| TH-13 | Template chọn partial ngoài allowlist | Từ chối |
| TH-14 | Template chỉ định path/loader lạ | Không thể mở tài nguyên ngoài root/policy |
| TH-15 | Dữ liệu user được đánh dấu safe HTML | Không bypass escaping ngoài policy |
| TH-16 | Output chứa HTML đặc biệt | HTML context được escape/sanitize |
| TH-17 | URL do user nhập | Scheme/host được validate theo contract |
| TH-18 | Template source do CMS user sửa | Không chạy trên trusted engine nếu ngoài policy |
| TH-19 | Saved template từ version cũ | Revalidate trước render |
| TH-20 | Template được cache giữa tenant A và B | Không trộn context/permission |
| TH-21 | Helper thực hiện DB lookup | Không được đăng ký, hoặc được thay bằng dữ liệu backend |
| TH-22 | Helper có HTTP access | Không được gọi từ template ngoài quyền |
| TH-23 | Helper raw expression/eval | Không được expose |
| TH-24 | Template recursive include/loop sâu | Bị hạn chế bởi grammar/quota/isolation |
| TH-25 | Output cực lớn | Có limit phù hợp |
| TH-26 | Nhiều job render đồng thời | Resource/concurrency quota hoạt động |
| TH-27 | Thiếu biến với StrictUndefined | Lỗi được kiểm soát, không lộ stack trace |
| TH-28 | Lỗi helper trong quá trình render | Không retry với environment quyền rộng |
| TH-29 | Upgrade phiên bản engine/plugin | Test lại registry và capability |
| TH-30 | Output được dùng làm HTML/email/PDF | Kiểm tra an toàn theo sink đích |

### 17.3. Test registry và render trong Jinja2

Ví dụ bổ sung cho môi trường được tạo ở mục 8:

~~~python
from jinja2 import UndefinedError, SecurityError

env = build_invoice_environment()

assert "format_cents" in env.globals
assert "internal_lookup" not in env.globals

# Helper được phép chạy đúng.
result = env.from_string("{{ format_cents(total_cents) }}").render(
    total_cents=12345
)
assert result == "123.45"

# Các expression này chỉ dùng trong test cô lập:
try:
    env.from_string("{{ internal_lookup('sample') }}").render()
except (UndefinedError, SecurityError):
    pass
else:
    raise AssertionError("unexpected helper access")
~~~

**Giới hạn của unit test này:** Nó xác nhận một global cụ thể vắng mặt và không được gọi trong một trường hợp. Nó không chứng minh toàn bộ engine an toàn cho template source không tin cậy; cần bổ sung static review, kiểm thử khác và xác nhận không có đường khác để thực hiện cùng capability.

Trong CI, nên có một **manifest helper allowlist** riêng cho mỗi loại renderer và so sánh registry thực tế với danh sách dự kiến, có tính đến những built-in của version engine và những extensions được cố ý giữ. Đừng hardcode một danh sách không đầy đủ rồi kết luận mọi helper chưa biết đều vô hại.

### 17.4. Kiểm thử side effect an toàn

Nếu hệ thống từng có helper **fetchProfile**, có thể thay dependency bằng một **fake repository** chỉ tăng bộ đếm khi bị gọi. Chạy template ngoài policy và xác minh số lần gọi bằng 0. Không dùng database thật chứa PII để làm vật thử nghiệm.

Tương tự, với helper file/network, dùng mock hoặc sandbox riêng để kiểm tra không có IO. Với engine có sandbox policy, có thể kiểm tra rằng method/attribute nhạy cảm bị từ chối trên một object giả không chứa secret.

### 17.5. Test authorization theo tenant

Chuẩn bị hai tenant A và B:

- Tenant A được render hóa đơn A.
- Tenant B được render hóa đơn B.
- Cả hai có tên khách hàng giống nhau để tránh phụ thuộc chỉ vào tên.

Kiểm tra cùng một template được render ở hai request riêng, nhưng dữ liệu và permission của tenant A không xuất hiện trong kết quả B. Helper hoặc cache không được giữ global **currentTenant** từ request trước.

Nếu template source do một tenant tạo, tenant khác không được tự ý chọn hoặc render template đó qua ID đoán được.

## 18. Logging, lỗi và giám sát

Một render bị từ chối có thể lộ thông tin qua log, error response hoặc monitoring.

### 18.1. Thông tin nên thu thập

- Render request ID, template ID và version.
- Principal/tenant đã xác thực theo policy.
- Engine/version và policy ID.
- Tên helper được phép đã sử dụng, nếu phù hợp và không chứa PII.
- Lý do reject ở mức **unsupported_helper**, **invalid_context**, **render_limit**, **unauthorized_template**.
- Duration, số byte input/output và resource metrics.
- Tỷ lệ render failures, timeout hoặc policy violations.

### 18.2. Thông tin không nên phơi lộ

- Full template expression có chứa token hoặc secret.
- Stack trace engine và đường dẫn filesystem nội bộ.
- Biến môi trường và application configuration.
- Nội dung khách hàng hoặc dữ liệu tenant khác.
- Internal helper registry, danh sách service đang chạy hoặc credential.

Lỗi “helper không được phép” nên được xử lý nhất quán, không fallback sang environment đầy đủ quyền để “render cho xong”.

### 18.3. Theo dõi thay đổi registry

Một plugin hoặc dependency nâng cấp có thể tự thêm helper/filters. Dùng test hoặc policy review để phát hiện thay đổi registry so với version đã phê duyệt, và theo dõi advisories của template engine. Cần đối chiếu cả các template đã compile/cache trong ứng dụng khi triển khai mới.

## 19. Những sai lầm thường gặp

### “Xóa helper chạy shell là hết SSTI”

Không đúng. Template còn có thể truy cập object graph, custom filters, dynamic includes, reflection, helper khác hoặc engine extension. Cần inventory tất cả capabilities và giới hạn template source.

### “Chỉ cần blacklist các helper có tên nguy hiểm”

Không đủ. Một helper tên **formatDetailed** vẫn có thể gọi database hoặc mạng. Review theo hành vi và thiết kế allowlist, không dựa vào tên.

### “Đã bật autoescape nên template injection không thể xảy ra”

Sai. Autoescape xử lý HTML output; không ngăn engine **đánh giá cú pháp template** hoặc gọi helper ở server trước khi escape.

### “Chỉ cho template đọc dữ liệu, không gọi command, là an toàn hoàn toàn”

Không. Một helper đọc dữ liệu có thể lộ secret hoặc vượt tenant. Một template nhiều vòng lặp có thể gây DoS; dữ liệu đọc có thể không thuộc quyền người dùng.

### “SandboxedEnvironment cho phép chạy mọi Jinja template của user”

Không thể kết luận như vậy. Sandbox giảm một số capability nhưng không bảo đảm chống mọi vector, resource exhaustion hoặc helper được expose. Nếu nhận template source không tin cậy, cần threat model và isolation chuyên dụng.

### “Gỡ global là đã gỡ mọi filter và callable”

Không. Global, filter, test, extension, object method, context callable và compiled template có cơ chế riêng. Cần đánh giá đầy đủ registry và cấu hình engine.

### “Không đăng ký helper IO nhưng vẫn truyền database object trong context”

Vẫn nguy hiểm nếu engine cho phép duyệt property/method hoặc reflection. Context cần data view tối thiểu, không chứa service handles.

### “Template được lưu trong database nên nó trusted”

Dữ liệu lưu trước vẫn có thể do user/partner kiểm soát. Khi worker compile lại chuỗi đó, đây là nguy cơ second-order SSTI. Kiểm tra provenance, owner, schema và chính sách tại thời điểm render.

### “Template render thất bại thì thử lại bằng engine không sandbox”

Cách fallback này phá policy. Lỗi nên được xử lý như lỗi cấu hình hoặc yêu cầu không được phép, không nâng quyền render.

### “Bất kỳ helper nào thuần toán học cũng vô hại”

Một phép toán thuần có thể tiêu thụ tài nguyên lớn nếu không giới hạn input/độ sâu/số lượt gọi. Pure phải đi kèm bounded cost.

### “Output của template luôn an toàn để chèn vào HTML”

Sai. Template output có thể chứa HTML, URL, JavaScript, Markdown hoặc text từ user. Output cần được xử lý theo sink đích, đặc biệt khi có helpers đánh dấu safe hoặc rich HTML.

### “Không chạy shell là đã giải quyết mọi template injection”

Tránh shell giảm một loại hậu quả, nhưng SSTI còn có thể gây rò rỉ dữ liệu, đọc file, truy cập network, XSS, truy vấn ngoài quyền và DoS. Các ranh giới cần được kiểm soát độc lập.

## 20. Checklist review pull request và cấu hình

- [ ] Đã phân biệt template source đáng tin, user data và template source do user viết.
- [ ] Không compile trực tiếp request text hoặc saved plain text như template.
- [ ] Đã inventory helper, global, filter, test, tag, partial, extension và callable trong context.
- [ ] Registry theo use case chỉ chứa helper cần thiết; không đăng ký mặc định helper IO/exec/eval.
- [ ] Helper được allowlist có type/range checks, pure behavior và resource budget.
- [ ] Không expose filesystem, network, database, process, secret hoặc service container cho template.
- [ ] Không đưa nguyên request/app/session/ORM object có method nhạy cảm vào context.
- [ ] Template name, include/partial và loader source được chọn từ allowlist và kiểm tra quyền.
- [ ] Engine instance/policy được cấu hình trước khi serve request; không mutate registry theo user đồng thời.
- [ ] Sandbox được cấu hình theo đúng engine/version và không xem là isolation tuyệt đối.
- [ ] User-written template, nếu được hỗ trợ, chạy trong kiến trúc có quyền, quota và isolation phù hợp.
- [ ] Autoescape và contextual output encoding được bật đúng nơi cần; không lạm dụng SafeString/raw output.
- [ ] Helper tạo rich HTML/URL được review riêng về XSS và scheme/HTML sanitization.
- [ ] Tenant/owner authorization được thực thi ở backend trước khi tạo context và trước hành động có side effect.
- [ ] Cache compiled template/context không trộn tenant hoặc policy; saved template được revalidate.
- [ ] Có giới hạn input/template size, nesting, render time, memory, output bytes và concurrency.
- [ ] Không fallback sang environment quyền rộng khi gặp unsupported helper.
- [ ] Test chứng minh helper cấm không thể gọi và không tạo IO/side effect.
- [ ] Test special template syntax trong user text được hiển thị literal, không compile lần hai.
- [ ] Có kiểm thử integration cho tenant, loader/include, plugin upgrades, lỗi và HTML output.
- [ ] Theo dõi engine/plugin security advisories, kiểm tra registry sau nâng cấp.
- [ ] Log không chứa secret/template internals không cần thiết; lỗi trả về an toàn.

## 21. Câu hỏi tự đánh giá

**Câu 1.** Vì sao một helper định dạng tiền và một helper đọc file không có mức độ rủi ro tương đương?

**Gợi ý:** Helper định dạng tiền thuần có thể được kiểm soát kiểu/range và không có IO. Helper đọc file trao quyền truy cập filesystem của process cho template, có thể làm lộ dữ liệu không thuộc chức năng.

**Câu 2.** Ứng dụng sử dụng Jinja2 với autoescape bật nhưng compile nguyên văn lời nhắn user như template. Đã chống SSTI chưa?

**Gợi ý:** Chưa. Autoescape bảo vệ HTML output ở các ngữ cảnh phù hợp; nó không ngăn **lời nhắn trở thành template source** và bị engine đánh giá.

**Câu 3.** Đã xóa global **internal_lookup** khỏi Jinja environment. Có thể kết luận mọi đường đọc database đã bị chặn không?

**Gợi ý:** Không. Cần kiểm tra filters, tests, extensions, callables trong context, object graph, imports, compiled templates và các engine instance khác. Cũng phải review quyền backend.

**Câu 4.** Vì sao allowlist helper tốt hơn blacklist một số tên như **exec** hoặc **readFile**?

**Gợi ý:** Quyền phụ thuộc hành vi, không phụ thuộc tên. Một plugin mới có thể cung cấp capability tương tự dưới tên khác. Allowlist giới hạn chính xác những chức năng cần cho use case.

**Câu 5.** Nếu template source là trusted nhưng customerName chứa **{{ helper() }}**, kết quả đúng nên là gì?

**Gợi ý:** customerName phải là dữ liệu hiển thị literal theo encoding của output, không được compile thành template thứ hai. Template source và data không được tráo vai trò.

**Câu 6.** Một helper không gọi shell nhưng có thể gọi HTTP tới URL bất kỳ. Vì sao nó vẫn nguy hiểm?

**Gợi ý:** Có thể tạo SSRF, truy cập mạng nội bộ hoặc exfiltration, tùy quyền mạng của worker. Nên loại khỏi template hoặc chuyển HTTP lookup được kiểm soát sang backend.

**Câu 7.** Tại sao một helper “read-only” trả thông tin khách hàng có thể gây lỗi phân quyền?

**Gợi ý:** Nó có thể đọc dữ liệu tenant khác qua ID do template cung cấp. Cần authorization tại truy xuất dữ liệu, tốt nhất chỉ đưa DTO đã được phép vào context.

**Câu 8.** Vì sao không nên bật/tắt helper toàn cục theo từng request?

**Gợi ý:** Registry global mutable có thể gây race và rò rỉ quyền giữa request/tenant. Tốt hơn là tạo engine instance/policy riêng, cấu hình trước khi render.

**Câu 9.** Dùng Handlebars instance riêng và chỉ custom register một helper thuần đã đủ bảo vệ mọi template do user viết chưa?

**Gợi ý:** Chưa. Engine còn có built-in helpers, property access, partials và cú pháp escape/raw output. Cần kiểm soát template source, context, runtime options, sandbox/engine semantics, tài nguyên và quyền.

**Câu 10.** Một saved email body được lưu bằng SQL parameterized query. Vì sao job email render nó như template vẫn có nguy cơ?

**Gợi ý:** Binding khi lưu chỉ bảo vệ SQL sink. Khi job compile saved body thành template, input có thể trở thành syntax mới: second-order SSTI. Cần áp hợp đồng plain text/placeholder hoặc template sandbox được thiết kế riêng.

**Câu 11.** Một helper trả về **SafeString** từ dữ liệu người dùng có thể dẫn đến lỗi gì?

**Gợi ý:** Có thể bỏ qua HTML escaping và tạo XSS. Nếu thật sự cần rich HTML, phải có sanitization theo policy và kiểm soát ngữ cảnh output.

**Câu 12.** Vì sao một helper chỉ tính toán nhưng có recursion không giới hạn vẫn không nên đăng ký?

**Gợi ý:** Nó có thể gây CPU/memory DoS. Pure helper cần kiểm soát độ phức tạp, input size, số lần gọi và resource budget.

## Kết luận

**Disable dangerous helper là kiểm soát các khả năng mà template có thể kích hoạt, không chỉ xóa một vài tên hàm có vẻ nguy hiểm.** Với phần lớn ứng dụng, lựa chọn an toàn nhất là **template source do server sở hữu**, dữ liệu được bind, context tối thiểu, helper thuần được allowlist và autoescaping theo output context. Hãy xem mỗi helper/global/filter/extension như một capability cần review: không expose IO, eval, command execution, object graph hoặc raw HTML ngoài nhu cầu. Nếu người dùng cần tự thiết kế template, phải định nghĩa rõ grammar, quyền, sandbox, isolation và giới hạn tài nguyên cho chức năng ấy. Kiểm thử registry, hành vi render, side effect, quyền tenant và saved templates sẽ cho thấy helper nguy hiểm **thực sự không còn đường được gọi**, thay vì chỉ biến mất khỏi một danh sách cấu hình.
