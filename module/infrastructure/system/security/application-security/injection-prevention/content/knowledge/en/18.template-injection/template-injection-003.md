# Named variable binding: truyền dữ liệu vào template mà không biến dữ liệu thành mã mẫu

> **Chương:** Template injection  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Chủ đề:** Named variable binding – tách nguồn template được ứng dụng tin cậy khỏi các giá trị đầu vào không tin cậy; bảo vệ trước server-side template injection (SSTI) và kiểm soát output encoding theo ngữ cảnh.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **named variable binding** trong template engine, phân biệt tên biến cố định ở template với giá trị được truyền qua render context.
2. Nhận diện nguy cơ **template injection** khi dữ liệu từ request, database hoặc dịch vụ khác bị đưa vào *template source* thay vì *template data*.
3. Viết template do developer kiểm soát, truyền dữ liệu theo tên với Python **Jinja2** và JavaScript **Nunjucks/Handlebars**.
4. Phân biệt việc ngăn **SSTI** với việc ngăn **XSS**: binding không tự thay output encoding đúng ngữ cảnh.
5. Tránh các lỗi như biên dịch template từ input, render hai lần, cho phép chọn tên template tùy ý, đánh dấu dữ liệu là safe/raw hoặc truyền nguyên object có capability.
6. Xây schema validation, allowlist template, kiểm soát quyền theo tenant và kiểm thử hành vi khi dữ liệu chứa dấu phân cách của template.
7. Biết khi nào cần sandbox/giới hạn tài nguyên riêng nếu sản phẩm thực sự cho người dùng tự viết template.

## 1. Named variable binding là gì?

Một template engine tạo tài liệu đầu ra bằng cách kết hợp **template** và **context data**. Template chứa cấu trúc được định nghĩa trước như markup, điều kiện và vị trí hiển thị; context chứa dữ liệu được điền vào những vị trí đó.

Ví dụ template HTML do ứng dụng viết:

```html
<h1>Xin chào {{ customer_name }}</h1>
<p>Mã đơn: {{ order_code }}</p>
```

Phía server truyền **các giá trị dưới những tên đã biết**:

```python
html = template.render(
    customer_name=validated_name,
    order_code=verified_order_code,
)
```

`customer_name` và `order_code` là tên biến được template sử dụng; `validated_name` và `verified_order_code` là các **giá trị dữ liệu**. Cách này gọi là *named variable binding*, mặc dù cú pháp chính xác và phạm vi bảo đảm khác nhau giữa các engine.

Những dấu phân cách `{{ ... }}` thuộc **template source do người viết ứng dụng sở hữu**. Một giá trị đầu vào như `"{{ 7 * 7 }}"` khi được truyền **như chuỗi vào biến**, theo mô hình render thông thường, được xuất ra như *nội dung*, không tự được engine parse lần thứ hai để tính toán.

**Bất biến cần đạt:** thay đổi `customer_name` không được thay đổi template source, các câu lệnh/biểu thức template được phép thực thi hoặc template file được chọn.

### Chỉ “có một biến” chưa đủ

Có sự khác biệt cơ bản:

```python
# ĐÚNG HƯỚNG: template tin cậy, giá trị nằm trong context.
template = env.get_template("welcome.html")
html = template.render(customer_name=user_name)

# KHÔNG AN TOÀN: raw input trở thành source của template.
template = env.from_string(
    "<h1>Xin chào " + user_name + "</h1>"
)
html = template.render()
```

Trong cách thứ hai, engine **biên dịch hoặc parse một chuỗi chứa input**. Nếu chuỗi có cú pháp biểu thức/template directive, engine có thể hiểu nó là một phần ngôn ngữ template. Đây là điểm phát sinh **server-side template injection (SSTI)**.

`env.from_string` không tự nguy hiểm khi truyền một **chuỗi template cố định do developer viết**; rủi ro nằm ở việc để dữ liệu bên ngoài tham gia xây *nguồn* được parse. Tuy nhiên khi ứng dụng có file template đáng tin, `get_template` thường giúp phân biệt cấu trúc và dữ liệu rõ ràng hơn.

## 2. Vì sao template injection là một loại injection?

Template engine có ngôn ngữ riêng. Ngoài placeholder, tùy engine và cấu hình, nó có thể hỗ trợ:

- Điều kiện, vòng lặp, filter và phép tính.
- Truy cập thuộc tính/khóa của object trong context.
- Gọi helper hoặc function.
- Include, import hoặc mở rộng template.
- Tương tác extension, file hoặc các API mà ứng dụng cung cấp.

Khi dữ liệu không tin cậy bị đưa vào **template source**, nó có cơ hội được diễn giải như **biểu thức/chỉ thị**, không chỉ là văn bản.

### Luồng dữ liệu gây lỗi

```mermaid
flowchart TD
    A["Request / webhook / file / saved content"] --> B["Dữ liệu chưa tin cậy"]
    B --> C{"Sử dụng trong template"}
    C -->|Ghép vào template source| D["Compile / parse template mới"]
    D --> E["Biểu thức hoặc directive có thể được chạy"]
    E --> F["Lộ dữ liệu / hành động ngoài chính sách"]
    C -->|Bind vào named context| G["Template được server kiểm soát"]
    G --> H["Render với output escaping theo context"]
    H --> I["Kết quả giới hạn quyền và dữ liệu"]
```

Không phải mọi template engine đều có cùng khả năng thực thi. Hậu quả từ lỗi hiển thị hoặc thay đổi nội dung đến đọc dữ liệu, truy cập đối tượng nội bộ và có thể thực thi mã, tùy ngôn ngữ template, helper/extension và capability mà ứng dụng cung cấp.

### SSTI khác XSS

| Khía cạnh | SSTI / template injection | XSS |
|---|---|---|
| Nơi dữ liệu bị diễn giải sai | **Template parser/evaluator**, thường ở server | **HTML/DOM/JavaScript** trong trình duyệt |
| Điều khiển bị lạm dụng | Biểu thức, directive, helper hoặc template source | Cấu trúc HTML, script, event handler hoặc URL nguy hiểm |
| Bảo vệ trọng tâm | Template source đáng tin, named variable binding, allowlist và giới hạn capability | Output encoding đúng HTML/attribute/JS/URL context, DOM API an toàn |
| Một rủi ro còn tồn tại sau binding? | Binding giảm rủi ro data trở thành source | Có: output có thể vẫn gây XSS nếu chèn vào context sai |

Một chuỗi có cú pháp template, ví dụ `{{ 7 * 7 }}`, được binding như text trong một template đáng tin không tự kích hoạt SSTI. Nhưng một chuỗi chứa markup nguy hiểm **vẫn có thể gây XSS** nếu bị đưa thẳng vào HTML không escape. Đây là hai điểm kiểm soát khác nhau.

## 3. Trước khi bind, phân chia cái gì thuộc “cấu trúc” và cái gì thuộc “giá trị”

| Thành phần | Ai kiểm soát? | Cách xử lý |
|---|---|---|
| Tên template/file được render | Server, hoặc enum đã được allowlist | Chọn template được phát hành, không dùng raw path từ request |
| Nội dung template source | Developer hoặc quy trình phát hành đáng tin | Không nối input thành source; không compile từ body |
| Tên biến trong template | Developer | Trường context định nghĩa trước, tránh tên tùy ý |
| Giá trị chuỗi/số/ngày tháng | Có thể từ client | Runtime schema validation, phân quyền, binding theo tên |
| Helper/function/filter trong context | Server, được review | Không để client chọn đối tượng/hàm có quyền ngoài policy |
| Include/import/partial | Server theo template registry | Không dùng đường dẫn hoặc tên partial do client tự chọn |
| HTML escaping mode | Cấu hình engine và output context | Bật autoescape phù hợp, không đánh dấu raw tùy tiện |
| Quyền đọc dữ liệu | Authentication/authorization | Chỉ fetch và bind field được phép xem |
| Quyền ghi/gửi email/file | Service/business policy | Binding không tự ngăn các side effect ngoài phạm vi |

Đối với một API hóa đơn, client có thể chỉ được gửi `invoiceId`, còn backend tự chọn `invoice.html`, xác minh tenant/quyền và dựng view model gồm đúng những trường có thể hiển thị. Người gọi **không được gửi nguyên `templateSource` hoặc danh sách biến “có gì truyền nấy”**.

## 4. Jinja2: bind biến theo tên vào template do server quản lý

### 4.1. Template được phát hành cùng ứng dụng

Giả sử `templates/invoice_summary.html` là file template do đội phát triển kiểm soát:

```html
<h1>Hóa đơn {{ invoice_code }}</h1>
<p>Khách hàng: {{ customer_name }}</p>
<p>Tổng tiền: {{ total_text }}</p>
```

Phía Python:

```python
from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

env = Environment(
    loader=FileSystemLoader("/srv/app/templates"),
    autoescape=select_autoescape(
        enabled_extensions=("html", "xml"),
        default_for_string=True,
    ),
    undefined=StrictUndefined,
)

def render_invoice(
    invoice_code: str,
    customer_name: str,
    total_text: str,
) -> str:
    template = env.get_template("invoice_summary.html")

    return template.render(
        invoice_code=invoice_code,
        customer_name=customer_name,
        total_text=total_text,
    )
```

**Ý nghĩa bảo mật:**

1. `FileSystemLoader` chỉ ra vị trí chứa template đã được phát hành. Quyền ghi thư mục template phải nằm trong quy trình triển khai đáng tin.
2. `get_template("invoice_summary.html")` chọn **tên cố định**; không lấy raw path từ request.
3. `template.render(...)` bind dữ liệu theo các tên biến có trong template.
4. `autoescape` được thiết lập cho template HTML/XML. **Jinja2 không mặc định autoescape cho mọi cách khởi tạo Environment**; phải kiểm tra cấu hình cụ thể.
5. `StrictUndefined` giúp phát hiện biến bị thiếu/nhầm tên; nó **không phải sandbox** và không thay escaping hay phân quyền.
6. Những giá trị đầu vào vẫn cần validation và được lấy từ nguồn đã kiểm tra quyền trước khi render.

### 4.2. Dữ liệu có cú pháp Jinja2 vẫn là dữ liệu

```python
name = "{{ 7 * 7 }}"
html = render_invoice(
    invoice_code="INV-100",
    customer_name=name,
    total_text="100.000 đ",
)

# Giá trị customer_name là text.
# Engine không tự biên dịch lại nó thành template source.
```

Với HTML autoescape, những ký tự đặc biệt theo HTML context được escape khi cần. Việc một chuỗi chứa dấu phân cách `{{ ... }}` không làm engine tự đánh giá lại, **miễn là ứng dụng không render/recompile đầu ra hoặc dữ liệu lần thứ hai**.

### 4.3. Ví dụ không nên làm: raw template từ request

```python
# KHÔNG AN TOÀN: template source do bên ngoài kiểm soát.
source = request.json["template"]
rendered = env.from_string(source).render(user=current_user)
```

Ngay cả khi `current_user` được đặt như một named variable, raw `source` vẫn là template do người gửi quyết định. Nếu engine cho phép biểu thức phức tạp hoặc truy cập thuộc tính/helper, giá trị bind **không thể bù cho sự mất kiểm soát template source**.

**Không nhầm:** “dùng `render(user=...)`” chưa đủ nếu template được lấy từ request, file upload hoặc bản ghi chưa được duyệt.

## 5. Node.js: Nunjucks với context cố định

Nunjucks có cú pháp template tương tự Jinja, và cho phép render một template theo tên với context object.

File `templates/welcome.html` đáng tin:

```html
<main>
  <h1>Chào {{ customer_name }}</h1>
  <p>Mã khách hàng: {{ customer_code }}</p>
</main>
```

Ví dụ phía server:

```js
import nunjucks from "nunjucks";

const env = new nunjucks.Environment(
  new nunjucks.FileSystemLoader("/srv/app/templates"),
  { autoescape: true, throwOnUndefined: true }
);

function renderWelcome(customerName, customerCode) {
  return env.render("welcome.html", {
    customer_name: customerName,
    customer_code: customerCode,
  });
}
```

Trong ví dụ này, `customerName` được truyền như **value** vào `customer_name`. Nó không được dùng để dựng template string. `autoescape: true` hỗ trợ escaping HTML mặc định cho các interpolation thông thường, nhưng **không chứng minh mọi context HTML/JS/URL đều an toàn**.

Nên tránh:

```js
// KHÔNG AN TOÀN: input được ghép vào template source.
const templateSource =
  "<h1>Chào " + req.body.customerName + "</h1>";

const html = nunjucks.renderString(templateSource, {
  currentUser: req.user,
});
```

`renderString` không tự xấu khi input là một template literal cố định của developer; nó trở thành rủi ro khi argument **chứa raw dữ liệu không tin cậy như source**.

## 6. Handlebars: placeholder và dữ liệu trong view model

Một template Handlebars do server sở hữu:

```html
<h1>Chào {{displayName}}</h1>
<p>Đơn hàng {{orderCode}}</p>
```

Ví dụ Node.js:

```js
import Handlebars from "handlebars";
import { readFileSync } from "node:fs";

const source = readFileSync(
  "/srv/app/templates/receipt.hbs",
  "utf8"
);
const renderReceipt = Handlebars.compile(source);

function receiptHtml(displayName, orderCode) {
  return renderReceipt({
    displayName,
    orderCode,
  });
}
```

Ở cách sử dụng thông thường, Handlebars escape HTML cho biểu thức `{{value}}`. Nhưng cú pháp `{{{value}}}` hoặc một số helper mang nghĩa “safe/raw” có thể **bỏ escaping**. Vì vậy:

- Không dùng `{{{displayName}}}` cho dữ liệu không tin cậy.
- Không chấp nhận template source do client gửi rồi gọi `Handlebars.compile`.
- Chỉ cung cấp view model gồm những trường cần hiển thị; tránh đưa nguyên request hoặc object có function/capability.
- Chỉ đăng ký helper/partial do server kiểm soát và được review.
- Không cho dữ liệu từ API chọn partial/template path tùy ý.

Named binding **giữ giá trị tách khỏi mã mẫu**, nhưng nếu helper do developer viết lại đưa một chuỗi vào `eval` hoặc tự render nó như source, vẫn có injection ở tầng sau.

## 7. Output encoding theo ngữ cảnh: một bước bảo vệ độc lập

Một phản hồi HTML có nhiều ngữ cảnh: **text node, thuộc tính HTML, URL, JavaScript, CSS, JSON**. Template engine có thể autoescape HTML thông thường, nhưng không nên kỳ vọng một bộ encoder duy nhất sẽ phù hợp mọi ngữ cảnh.

### 7.1. HTML text node

```html
<p>{{ customer_name }}</p>
```

Với autoescape HTML bật đúng, dữ liệu như dấu `<`, `>`, `&` được biểu diễn như text, không tạo thêm HTML element ngoài ý muốn. Đây là cách sử dụng phù hợp cho tên hiển thị hoặc chú thích không cho phép markup.

### 7.2. Thuộc tính HTML phải được quote

```html
<input value="{{ customer_name }}">
```

Quy tắc: đặt giá trị trong dấu quote và sử dụng cơ chế escape attribute phù hợp của engine. Không viết:

```html
<!-- KHÔNG NÊN: bỏ dấu quote quanh attribute value -->
<input value={{ customer_name }}>
```

Với một số ngữ cảnh như attribute tên động, event handler hoặc style, escaping thông thường không đủ. Tên attribute và cấu trúc markup phải thuộc code ứng dụng.

### 7.3. URL cần cả encoding và policy

```html
<a href="{{ profile_url }}">Xem hồ sơ</a>
```

Chỉ HTML-escape URL **không quyết định** URL scheme có được phép không. Nếu client có thể chọn `profile_url`, backend phải giới hạn scheme (thường `https` khi phù hợp), host/route được phép, và không chấp nhận những URL gây hành động/truy cập trái policy.

Trong ứng dụng nội bộ, thường nên tạo route từ **ID đã validate** thay vì bind một URL bất kỳ. Từng thành phần URL path/query phải được encode theo đúng vị trí; HTML escaping là lớp khác áp dụng khi đưa toàn URL vào HTML attribute.

### 7.4. JavaScript trong inline script

```html
<!-- TRÁNH: đưa raw string trực tiếp vào nguồn JavaScript -->
<script>
  const customer = "{{ customer_name }}";
</script>
```

HTML autoescaping không phải cách serialize/escape JavaScript string một cách tổng quát. Cần cơ chế JSON serialization được framework/template engine khuyến nghị cho **ngữ cảnh script**, kèm kiểm soát khả năng đóng script element và CSP khi thích hợp.

Ví dụ Jinja2 thường cung cấp filter `tojson` cho serialization vào HTML/script context theo hợp đồng engine:

```html
<script>
  const initialState = {{ initial_state | tojson }};
</script>
```

Dữ liệu `initial_state` phải là plain data đã validate; không dùng `tojson` thay quyền truy cập. Cần chú ý khác biệt giữa chèn dữ liệu vào script body và một **attribute HTML**, trong đó quy tắc quote và escape có thể khác.

Nếu kiến trúc cho phép, ưu tiên **không dùng inline script cho dữ liệu không tin cậy**, mà trả JSON từ API và lấy dữ liệu qua code JavaScript cố định.

### 7.5. Không tùy tiện tắt autoescape

Jinja2 có filter `safe`, Nunjucks có cơ chế tương tự và Handlebars có triple braces hoặc `SafeString`. Những tính năng này dùng khi **ứng dụng cố ý xuất HTML đã được kiểm soát/sanitize**, không phải để tránh lỗi hiển thị khi đầu vào chứa dấu ngoặc.

Nếu một sản phẩm thật sự cho phép rich text HTML từ user, dùng HTML sanitizer phù hợp với threat model, trong đúng context, cùng allowlist tag/attribute/URL policy. **Không đánh dấu mọi string từ database là safe vì nó đã được lưu trước đó.**


## 8. Validation và view model trước khi bind

Named variable binding **không tự kiểm tra kiểu dữ liệu, quyền hay tính hợp lệ của object**. Giá trị được truyền có thể là string, number, array hoặc object có thuộc tính nhạy cảm. Ứng dụng cần dựng một **view model** từ dữ liệu đã validate và được phép xem.

### 8.1. TypeScript với schema và DTO cố định

Giả sử một API xem trước biên nhận chỉ nhận `invoiceId` và `locale`. Backend lấy hóa đơn, kiểm tra quyền rồi dựng những biến cho template.

```ts
import { z } from "zod";

const PreviewRequest = z.object({
  invoiceId: z.string().uuid(),
  locale: z.enum(["vi", "en"]).default("vi"),
}).strict();

type AuthContext = {
  tenantId: string;
  userId: string;
};

type Invoice = {
  id: string;
  tenantId: string;
  customerName: string;
  code: string;
  totalCents: number;
};

// Service phải xác minh object-level authorization.
declare function getAuthorizedInvoice(
  invoiceId: string,
  auth: AuthContext
): Promise<Invoice>;

async function prepareReceipt(rawBody: unknown, auth: AuthContext) {
  const request = PreviewRequest.parse(rawBody);
  const invoice = await getAuthorizedInvoice(request.invoiceId, auth);

  if (invoice.tenantId !== auth.tenantId) {
    throw new Error("Invoice is not accessible");
  }

  const totalText = new Intl.NumberFormat(request.locale).format(
    invoice.totalCents
  );

  // Chỉ truyền các trường được phép hiển thị.
  return {
    invoice_code: invoice.code,
    customer_name: invoice.customerName,
    total_text: totalText,
  };
}
```

Sau đó:

```js
const viewModel = await prepareReceipt(req.body, auth);
const html = env.render("receipt.html", viewModel);
```

`getAuthorizedInvoice` phải thật sự kiểm tra quyền truy cập invoice, không chỉ tải theo ID. `Intl.NumberFormat` ở đây minh họa formatting; hệ thống tài chính phải định nghĩa đơn vị tiền và xử lý số chính xác theo nghiệp vụ.

**Tính chất an toàn:** client không được chọn template, tên biến hay nguyên object context; `customer_name` là string data được render/escape theo ngữ cảnh HTML của file template.

### 8.2. Không truyền nguyên input

```js
// KHÔNG NÊN: biến trong context do client tạo tùy ý.
env.render("receipt.html", {
  ...req.body,
  currentUser: req.user,
  database,
});
```

Mẫu này làm tăng rủi ro:

- Field ngoài hợp đồng có thể va chạm với tên biến đặc biệt mà template/helper sử dụng.
- Context có thể lộ credential, token hoặc thuộc tính nhạy cảm của `req.user`.
- `database` và các service object mang theo **capability** không nên đưa vào view layer.
- Merge object lồng nhau từ input có thể có vấn đề prototype pollution hoặc getter/side effect, tùy cách xử lý và thư viện.

Nên tạo **plain DTO** với key cố định sau validation và authorization. Không cần đưa cả repository/service vào template để template tự truy vấn dữ liệu.

## 9. Template context là dữ liệu, không phải kho API có quyền

Không phải mọi engine đều giới hạn việc template truy cập scalar string. Một số cho phép truy cập property, gọi helper, filter hoặc extension. Nếu đưa **object có quyền rộng** vào context, một thay đổi template hoặc template nguồn không đáng tin có thể truy cập những capability không cần thiết.

| Giá trị truyền vào context | Rủi ro | Cách phù hợp |
|---|---|---|
| Toàn bộ `req` / session | Header, token và dữ liệu request bị lộ | Chỉ truyền các field được phép hiển thị |
| Database connection/repository | Template/helper có thể truy vấn hoặc sửa dữ liệu | Truy vấn trước ở service và tạo DTO |
| Function có side effect | Template có thể gọi hành động ngoài policy | Helper tĩnh đã review, quyền chặt |
| Object có getter phức tạp | Truy cập thuộc tính có thể gây side effect | Materialize scalar DTO trước render |
| `process.env`, secrets | Lộ khóa, token hoặc cấu hình nội bộ | Không đưa vào context |
| Entity có nhiều field | Template tương lai có thể hiển thị field ngoài quyền | Projection/DTO tối thiểu |

Nếu một template cần hiện thông báo “được phép tải PDF”, backend nên tính toán boolean `can_download` trước sau khi kiểm tra quyền. **Không truyền nguyên một service có thể thực hiện tải dữ liệu** để template tự gọi.

## 10. Tên template động cũng là một lựa chọn cấu trúc

API có thể cho phép client chọn loại biên nhận `invoice`, `receipt` hoặc `summary`. Tuy nhiên, tên file template là **cấu trúc render** do hệ thống kiểm soát, không phải data scalar.

```python
# KHÔNG NÊN: tên template raw từ request.
template = env.get_template(request.args["template"])
html = template.render(customer_name=name)
```

Hành vi thực tế phụ thuộc loader/cấu hình; vấn đề là client được quyền chọn template ngoài nhu cầu sản phẩm, thậm chí có thể chọn file mẫu nội bộ không được phép.

Ánh xạ từ enum sang tên file cố định:

```python
TEMPLATES = {
    "invoice": "invoice.html",
    "receipt": "receipt.html",
    "summary": "summary.html",
}

def render_document(kind: str, context: dict) -> str:
    if kind not in TEMPLATES:
        raise ValueError("Unsupported template type")

    return env.get_template(TEMPLATES[kind]).render(**context)
```

`kind` phải được validate và kiểm tra quyền tương ứng. Áp dụng allowlist tương tự cho **layout, include, import, partial, macro hoặc email template ID** khi có lựa chọn từ client. Không nên tạo raw template path bằng cách nối `kind` vào đường dẫn.

**Tên biến động** cũng cần hợp đồng. Nếu API cho phép caller truyền một object chứa key bất kỳ làm context, các key đó có thể ghi đè những biến mà template hoặc helper đang trông đợi. Chỉ hỗ trợ field registry đã định nghĩa và kiểu dữ liệu rõ ràng.

## 11. Double render: dữ liệu an toàn ở lần đầu thành source ở lần sau

Một bẫy thường gặp là render template đáng tin rồi **render lại kết quả** như một template source mới.

```python
first = env.get_template("message.html").render(
    message=user_message
)

# KHÔNG AN TOÀN: kết quả có chứa text của user bị parse như source.
second = env.from_string(first).render(
    current_user=current_user,
    internal_config=internal_config,
)
```

Ở lần đầu, `user_message` được bind như data. Ở lần thứ hai, toàn bộ `first` được đưa vào template parser. Nếu dữ liệu có cú pháp biểu thức/template directive, nó có thể bị diễn giải trở lại như **mã mẫu**, tạo **second-stage SSTI**.

Hướng xử lý:

- Chỉ render **một lần** với template source đáng tin.
- Dùng layout/include/macro mà **developer định nghĩa**, không tự biên dịch HTML sau render.
- Nếu cần nối nhiều phần, giữ các thành phần như **dữ liệu** và dùng API render/composition đúng, không biến text do user nhập thành template source.
- Không cho một bước post-processing gọi `renderString` hoặc `from_string` trên output chứa dữ liệu không tin cậy.

**Lưu ý:** output encoding HTML ở lần đầu không phải biện pháp ngăn template parser ở lần hai. HTML và template expression là **hai ngôn ngữ khác nhau**.

## 12. Saved templates và second-order template injection

Một người dùng có thể lưu văn bản, “saved search”, email body hoặc nội dung CMS trong database. Nếu một worker đọc lại rồi biên dịch thành template, injection có thể xuất hiện **sau thời điểm nhập dữ liệu**.

```python
# KHÔNG AN TOÀN nếu record.template_text do user/đối tác viết
# nhưng được thực thi với quyền và context nhạy cảm của backend.
record = saved_templates.get(template_id)
template = env.from_string(record.template_text)

html = template.render(
    internal_user=current_user,
    report=report,
)
```

Dữ liệu đã được lưu vẫn có **nguồn gốc không tin cậy** khi được đưa vào một sink mới. Đây là **second-order template injection**.

### Hai mô hình chức năng cần phân biệt

**A. Người dùng chỉ cấu hình nội dung:** cho phép chọn bố cục, câu chào và trường hiển thị; template source do ứng dụng phát hành. Dữ liệu như:

```json
{
  "layout": "compact",
  "title": "Hóa đơn tháng 11",
  "greeting": "Chào {{ customer_name }}"
}
```

Nếu `greeting` là string literal, engine phải hiển thị nó như text, **không diễn giải lại cú pháp**. Nếu thật sự hỗ trợ placeholder trong text do user viết, nên dùng parser/grammar **rất hẹp** với danh sách placeholder được phép và thay giá trị như text, không biên dịch toàn bộ chuỗi thành template ngôn ngữ mạnh.

**B. Người dùng thực sự viết template source:** đây là một tính năng lập trình/dynamic execution. Cần chính sách quyền, giới hạn capability, giới hạn tài nguyên và cách ly riêng. Không chạy template người dùng trong process nắm DB credentials/secret hoặc context giàu object có quyền.

Cả hai mô hình đều cần **validate lại dữ liệu lưu theo schema hiện tại** và kiểm tra quyền owner/tenant tại thời điểm chạy. Không giả định một quyền đã có khi lưu template vẫn còn hiệu lực khi worker render nó sau này.


## 13. Khi cần template do người dùng viết: sandbox có giới hạn

Có sản phẩm cho phép người dùng tự thiết kế email hoặc báo cáo với template language thực sự. Khi đó **không thể chỉ thay tên biến** rồi coi template source không đáng tin là an toàn. Chính template có thể chứa biểu thức, helper và chỉ thị thực thi.

### 13.1. Giới hạn template language

Với template user-authored, ưu tiên:

- Chỉ cho phép một **tập placeholder** đã định nghĩa, ví dụ `customer_name`, `invoice_code`, `total_text`.
- Nếu cần logic điều kiện, chỉ hỗ trợ một DSL nhỏ với điều kiện boolean đơn giản; không cần tùy ý gọi method, import module hoặc đọc file.
- Không cung cấp function có side effect, DB connection, HTTP client, session hoặc secret cho render context.
- Giới hạn độ dài source, số placeholder, độ sâu include/loop, thời gian và dung lượng đầu ra.
- Chỉ cho phép các partial/helper được duyệt, không cho chọn filesystem path hoặc URL tùy ý.
- Cố định dữ liệu và trường mà người tạo template được phép xem.

Nếu chọn dùng sandbox của engine (ví dụ các hạn chế truy cập attribute/method trong môi trường template), phải hiểu **chính xác phạm vi bảo vệ và phiên bản**. Một sandbox ở cấp template language có thể giúp hạn chế biểu thức nhưng **không thay một boundary hệ điều hành** nếu threat model là mã cố tình độc hại.

### 13.2. Không coi Jinja2 sandbox là lời giải toàn năng

Jinja2 có `SandboxedEnvironment` để kiểm soát một số thao tác và truy cập thuộc tính trong template. Đây là tính năng có ích cho một số trường hợp, nhưng không nên suy luận “bật sandbox là cho phép bất kỳ template từ internet chạy trong cùng process với secret”.

Cần đánh giá các giới hạn còn lại:

- Template quá phức tạp có thể tiêu tốn CPU/RAM hoặc sinh output khổng lồ.
- Extensions, filters, globals và object do ứng dụng cung cấp có thể làm lộ những capability ngoài ý định.
- Hành vi và các bản vá liên quan bảo mật phụ thuộc **phiên bản engine**.
- Template vẫn có thể thao tác trên dữ liệu vượt quyền nếu backend cấp view model quá rộng.
- Một tính năng include/import hoặc resolver mở tài nguyên ngoài có thể làm thay đổi bề mặt truy cập.

Nếu muốn cho người dùng **viết mã template tùy ý**, cân nhắc service/worker riêng với identity quyền tối thiểu, giới hạn filesystem/network, CPU/RAM/time, output quota và không chứa secret của backend.

### 13.3. Quản lý job và quyền

Ngay cả khi template source đã được phê duyệt, việc render có thể gửi email, tạo PDF hoặc phát hành báo cáo. Cần kiểm tra **quyền hành động** độc lập với template:

- Ai có thể tạo/chỉnh template?
- Ai có thể chạy template trên dữ liệu khách hàng?
- Template có được phép dùng dữ liệu của tenant khác không?
- Ai có thể xem output và gửi nó đến địa chỉ email nào?
- Khi quyền owner bị thu hồi, những scheduled job cũ có còn được phép chạy không?

Một template không có SSTI vẫn có thể gây **data exposure** nếu được cấp sai view model hoặc phân phối output sai đối tượng.

## 14. Thiết kế một luồng render an toàn từ đầu đến cuối

Giả sử dịch vụ `POST /api/receipts/preview` được dùng để tạo bản xem trước biên nhận.

### 14.1. Hợp đồng request

```json
{
  "invoiceId": "8f8a4fdc-12d9-46af-a8f7-08cb8dc43709",
  "templateKind": "compact",
  "locale": "vi"
}
```

Backend thiết kế:

1. **Authentication:** xác minh session/token và tenant đang hoạt động.
2. **Validation:** `invoiceId` là UUID, `templateKind` ∈ {`compact`, `detailed`}, `locale` ∈ {`vi`, `en`}; từ chối field ngoài schema.
3. **Object authorization:** tra invoice theo `id` và phạm vi/permission được xác minh.
4. **Projection:** chỉ lấy các field cần render, không lấy token, ghi chú nội bộ hoặc dữ liệu ngoài quyền.
5. **Template selection:** ánh xạ `templateKind` thành một filename đáng tin từ allowlist.
6. **Named binding:** tạo DTO với key cố định; truyền vào render context.
7. **Contextual escaping:** engine được cấu hình autoescape HTML; xử lý URL/JS context theo policy riêng, không dùng raw/safe tùy tiện.
8. **Output control:** giới hạn thời gian và kích thước HTML/PDF, ghi log tối thiểu, phân quyền lưu/xem bản preview.
9. **No double render:** không đưa output lại qua template parser hoặc command interpreter.

### 14.2. Sơ đồ kiến trúc

```mermaid
flowchart TD
    A["POST preview: invoiceId, templateKind"] --> B["Validate schema"]
    B --> C["Authn + invoice/tenant authorization"]
    C --> D["Lấy field tối thiểu và dựng DTO"]
    D --> E["Chọn template từ allowlist"]
    E --> F["Render một lần với named context"]
    F --> G["Escape theo HTML/URL/JS context"]
    G --> H["Kiểm tra output, quota và quyền trả kết quả"]
    X["Client-controlled template source"] -.-> Y["Không được đưa vào compile/render"]
```

### 14.3. Mẫu kết hợp Python Jinja2

```python
ALLOWED_TEMPLATES = {
    "compact": "receipt_compact.html",
    "detailed": "receipt_detailed.html",
}

def render_receipt(kind: str, verified_invoice: dict) -> str:
    if kind not in ALLOWED_TEMPLATES:
        raise ValueError("Unsupported template")

    # verified_invoice phải được service đọc và kiểm tra quyền.
    data = {
        "customer_name": verified_invoice["customer_name"],
        "invoice_code": verified_invoice["code"],
        "total_text": verified_invoice["total_text"],
    }

    template = env.get_template(ALLOWED_TEMPLATES[kind])
    return template.render(**data)
```

Mẫu trên chỉ minh họa tầng render, không bao gồm xác thực, quyền, giới hạn kích thước hay transport. **Điều quan trọng là mọi template filename và context key đều do server xác định.** Dữ liệu người dùng chỉ nằm trong các giá trị được bind.

## 15. Ma trận kiểm thử Named variable binding

Kiểm thử không chỉ nhìn HTML “trông đúng”, mà phải chứng minh **template source và capability không thay đổi** khi người gửi thay dữ liệu.

| Trường hợp | Input hoặc tình huống | Kỳ vọng |
|---|---|---|
| Giá trị bình thường | `customer_name = "Mai"` | Render đúng giá trị trong placeholder cố định. |
| Cú pháp giống template | `"{{ 7 * 7 }}"` | Xuất như text, không bị đánh giá thành kết quả phép tính. |
| Directive-like text | Chuỗi trông như block/if của engine | Được xử lý như dữ liệu, không thay cây template. |
| Dấu nháy/Unicode | `O'Neil`, `Đặng`, emoji | Hiển thị theo policy, không lỗi parser. |
| HTML markup | Chuỗi chứa tag HTML | Escape trong text node, không tạo element mới trái ý định. |
| HTML attribute | Dữ liệu chứa dấu quote | Escape đúng và giữ trong attribute đã được quote. |
| URL không được phép | URL scheme/host ngoài allowlist | Bị từ chối hoặc không dùng làm link hành động. |
| Inline JavaScript | String chứa ký tự JS/HTML đặc biệt | JSON serialization/JS-safe rendering, không ghép raw text. |
| Raw/safe flag | User content đi vào triple braces hoặc `safe` | Bị phát hiện và loại bỏ ở trường không được phép raw HTML. |
| Template từ request | Body có `templateSource` | Không được đưa vào `from_string`/`compile`. |
| Tên template lạ | `templateKind` ngoài enum | Bị từ chối; không load file template tùy ý. |
| Object context lạ | Extra fields/`database`/method object | Không có trong view model. |
| Thiếu biến | Template yêu cầu key không được cấp | Lỗi có kiểm soát, không lộ secret/stack trace cho client. |
| Double render | Output được đưa vào template parser lần hai | Luồng bị cấm; data không trở lại source. |
| Saved content | Bản ghi CMS có dấu phân cách engine | Bind như text, không tự thực thi sau khi đọc DB. |
| Partial/include | Client cố chọn partial tùy ý | Tên partial từ allowlist hoặc do template server sở hữu. |
| Chéo tenant | User A biết invoice B | Không fetch/render dữ liệu ngoài quyền. |
| Quyền đã thu hồi | Saved job chạy sau khi owner mất quyền | Worker kiểm tra lại quyền và từ chối nếu không còn hợp lệ. |
| Template vòng lặp nặng | Nguồn có nhiều vòng lặp/đệ quy | Giới hạn độ sâu, thời gian, RAM/output theo threat model. |
| Output quá lớn | String/array rất lớn | Input/output quota và rate limit hoạt động. |
| Downstream output | HTML đem đi PDF/email/AI | Chỉ qua sink an toàn, không recompile thành source khác. |

### 15.1. Unit test về bất biến binding

```python
from jinja2 import Environment, select_autoescape

env_test = Environment(
    autoescape=select_autoescape(default_for_string=True)
)

# Đây là template source tĩnh do người viết test kiểm soát.
template = env_test.from_string("<p>{{ name }}</p>")

assert template.render(name="Mai") == "<p>Mai</p>"
assert template.render(name="{{ 7 * 7 }}") == "<p>{{ 7 * 7 }}</p>"
assert template.render(name="<b>Mai</b>") == "<p>&lt;b&gt;Mai&lt;/b&gt;</p>"
```

Test này kiểm tra ba khía cạnh:

- Named value được đưa vào placeholder.
- Dấu phân cách trông như Jinja2 **không bị parse lại** từ giá trị string.
- HTML text được escape khi autoescape bật.

Nó **không chứng minh mọi context HTML/JS/URL an toàn**, cũng không kiểm tra quyền, file loader hay tình huống helper biên dịch lại text.

### 15.2. Integration test theo đường đi thật

1. Gửi request qua HTTP parser thực tế, test field sai kiểu, field thừa, body lớn và key lặp.
2. Instrument đường chọn template: tên file phải thuộc allowlist; user text không đi vào `from_string`, `renderString` hoặc `compile` như source.
3. Test toàn bộ HTML response với dấu nháy, tag, ký tự Unicode và giá trị giống syntax template.
4. Kiểm tra những vị trí attribute, URL, script/JSON, rich text và raw/safe filter trong template thật.
5. Test user có và không có quyền với invoice/tenant, cả khi biết ID tài nguyên khác.
6. Với CMS/job lưu trước đó, thay đổi quyền owner, cập nhật schema và xác minh worker **validate lại** ở thời điểm chạy.
7. Theo dõi output size, latency và các side effect như email gửi hoặc PDF được tạo; kiểm tra trạng thái khi lỗi giữa chừng.
8. Không ghi session token, secret, nội dung mẫu nhạy cảm hoặc toàn bộ context ra production log chỉ để debug.

**Không chỉ dựa vào status code.** Một service có thể trả lỗi nhưng đã gửi email, ghi file hoặc lộ thông tin qua log trước đó; kiểm tra side effects và dữ liệu thực.

## 16. Tình huống thực hành: email cá nhân hóa

Một hệ thống tạo email chào mừng có đoạn code:

```python
def send_welcome(request):
    name = request.json["name"]
    source = "<h1>Chào " + name + "</h1>"
    html = env.from_string(source).render(
        current_user=current_user,
        account_service=account_service,
    )
    send_email(html)
```

**Câu hỏi:**

1. Tại điểm nào `name` chuyển từ dữ liệu thành template source?
2. Tại sao truyền `current_user` và `account_service` vào context làm tăng khả năng rủi ro?
3. Việc bật autoescape có loại bỏ mọi nguy cơ SSTI không?
4. Hãy viết lại theo hướng template file cố định và named variable binding.
5. Nếu `name` chứa `{{ 7 * 7 }}` thì kết quả mong đợi là gì?
6. Nếu `name` chứa thẻ HTML, cơ chế nào bảo đảm nó được hiển thị như text?
7. Nếu marketing muốn thêm một email layout, client nên được chọn bằng cách nào?
8. Nếu người dùng được lưu “email body” trong DB rồi worker gửi sau, cần làm gì để tránh second-order SSTI?
9. Nếu output chứa link profile, chỉ HTML escaping có đủ bảo vệ URL không?

**Gợi ý lời giải:** backend parse/validate name là string và giới hạn độ dài, xác minh quyền người gửi; chọn `welcome.html` từ template registry; render `template.render(customer_name=name)` với autoescape HTML bật. Không đưa service object hoặc secret vào context. Dữ liệu `{{ 7 * 7 }}` phải được hiển thị như text, không đánh giá thành số. Link được tạo từ route server và kiểm soát URL scheme/host. Nếu nội dung được lưu, giữ nó là data và không gọi `from_string` trên text đó; kiểm tra lại quyền khi job thực thi.

## 17. Checklist code review

- [ ] Template source nằm trong file/bundle do developer hoặc quy trình phát hành đáng tin kiểm soát.
- [ ] Không nối input ngoài vào template source trước `compile`, `from_string`, `renderString` hoặc API tương đương.
- [ ] Dữ liệu được **bind theo tên** vào context của template cố định, không được render/recompile lần hai.
- [ ] Runtime validation kiểm tra kiểu, độ dài, enum và cấu trúc của input.
- [ ] View model là DTO gồm key/field tối thiểu, không spread nguyên request hoặc entity nhạy cảm.
- [ ] Không truyền DB connection, service, filesystem/network API, session hoặc secret vào template context.
- [ ] Template ID, layout, partial/include/macro được chọn từ allowlist kèm quyền cần thiết.
- [ ] Autoescape được bật/cấu hình cho HTML/XML; có test trên phiên bản engine thực tế.
- [ ] Các context HTML text, attribute, URL, JavaScript, CSS và rich text có encoding/policy riêng.
- [ ] Không dùng raw/safe/triple braces cho string không tin cậy; nếu có rich HTML phải sanitize.
- [ ] Named binding không được dùng làm lý do bỏ object/tenant authorization.
- [ ] Saved content/template được validate lại tại thời điểm chạy; không trở thành source đáng tin chỉ vì đã nằm trong DB.
- [ ] Nếu người dùng thật sự được viết template source, có policy capability, sandbox/isolation và quota phù hợp.
- [ ] Có giới hạn input/output, thời gian, memory, vòng lặp, tần suất gửi email/job khi cần.
- [ ] Đã test giá trị chứa cú pháp template, HTML/JS special chars, URL nguy hiểm, Unicode, field thừa và double render.
- [ ] Đã test chéo tenant, quyền đã thu hồi, output/error logs và side effects khi render thất bại.
- [ ] Khi kết quả template đi sang SQL/NoSQL, shell, LDAP, PDF, HTML hoặc AI tool, tiếp tục bảo vệ **theo ngữ cảnh đích**.

## Ghi nhớ

**Named variable binding giữ giá trị bên ngoài ở vai trò dữ liệu, trong khi template source được ứng dụng kiểm soát.** Hãy chọn template đã được phát hành, bind view model có key cố định và tránh compile/re-render text do người dùng cung cấp. Đây là lớp phòng vệ chính chống **server-side template injection** trong các tính năng render thông thường. Đồng thời, **SSTI và XSS là hai rủi ro độc lập**: cần autoescape/output encoding theo HTML, attribute, URL hoặc JavaScript context, cùng với validation, authorization và giới hạn tài nguyên. Nếu sản phẩm cho phép user-authored templates, phải áp dụng chính sách capability và isolation riêng, không xem việc bind biến hoặc bật sandbox trong cùng engine là đủ để cấp quyền thực thi tùy ý.
