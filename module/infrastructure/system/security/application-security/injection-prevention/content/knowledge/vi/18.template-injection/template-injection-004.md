# Không nối template string: tách dữ liệu khỏi cú pháp template để ngăn injection

## 1. Vì sao không nên nối template string?

Nhiều ứng dụng dùng **template engine** để tạo trang HTML, email, thông báo, báo cáo hoặc văn bản. Template thường có một phần **cú pháp được thực thi bởi engine** (biến, biểu thức, điều kiện, vòng lặp, helper, include) và một phần **dữ liệu** được chèn vào kết quả.

Rủi ro xuất hiện khi lập trình viên **ghép dữ liệu từ nguồn không tin cậy trực tiếp vào template source**, rồi yêu cầu engine parse/render source vừa tạo. Dữ liệu vốn chỉ là tên khách hàng, tiêu đề hay nội dung ghi chú có thể bị diễn giải như **biểu thức template**. Đây là một dạng **Server-Side Template Injection (SSTI)** nếu quá trình diễn ra trên máy chủ.

Ví dụ với cú pháp Jinja2, đoạn văn bản `{{ display_name }}` là lệnh nội suy một biến, còn chuỗi `"{{ display_name }}"` nằm trong dữ liệu người dùng phải được coi là **giá trị văn bản**, không phải một lời gọi render mới.

Chủ đề **“Không nối template string”** thuộc chương **Template injection** của mô-đun **Injection Prevention**. Nó minh họa cùng nguyên tắc bảo mật áp dụng với SQL, NoSQL, OS command, LDAP, XPath, XSS và prompt injection: **không để dữ liệu không tin cậy đi qua ranh giới và trở thành cú pháp/chỉ dẫn được hệ thống đích thực thi**. Tuy nhiên, mỗi sink có ngôn ngữ riêng; SQL parameterization, HTML output encoding và template data binding **không thay thế lẫn nhau**.

### Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Phân biệt *template source* với *render context/data values*.
2. Nhận diện đường SSTI khi nối raw input với template rồi gọi `renderString`, `render_template_string` hoặc API tương đương.
3. Giữ template cố định và truyền dữ liệu qua context có schema, quyền và phạm vi rõ ràng.
4. Hiểu vì sao autoescaping giúp chống một số dạng **XSS**, nhưng **không tự ngăn SSTI** nếu source đã bị người dùng điều khiển.
5. Kiểm soát lựa chọn template, include, helpers/filters, context objects và template loader.
6. Thiết kế kiểm thử chứng minh text giống template expression không được engine đánh giá lần thứ hai.

## 2. Hai ranh giới: template source và dữ liệu

Giả sử ứng dụng gửi email chào mừng. Nó có một template do đội phát triển phát hành:

```jinja2
<h1>Xin chào {{ display_name }}</h1>
<p>Chào mừng bạn đến với dịch vụ của chúng tôi.</p>
```

Ứng dụng đưa vào context:

```json
{
  "display_name": "Nguyễn An"
}
```

**Nguồn template** do server kiểm soát. **Giá trị `display_name`** đến từ nghiệp vụ, được validate và cung cấp cho engine như data. Khi render, engine chỉ đánh giá biểu thức `{{ display_name }}` mà nhà phát triển đặt trong template; nó **không cần parse lại nội dung của `display_name` như một template mới**.

Sơ đồ ranh giới:

```mermaid
flowchart LR
    A["Template file được phát hành bởi server"] --> C["Template engine: parse/compile"]
    B["Request / DB / API: dữ liệu không tin cậy"] --> D["Schema + authorization"]
    D --> E["Context tối thiểu, đúng kiểu"]
    C --> F["Render với context"]
    E --> F
    F --> G["Output encoding theo định dạng đích"]
    G --> H["HTML / email / thông báo"]
    B -.->|"Không nối dữ liệu vào template source"| C
```

Một thiết kế không an toàn đảo ngược ranh giới này: lấy input của client, **chèn thẳng vào template text**, rồi mới parse/compile. Khi đó engine không biết phần nào là dữ liệu và phần nào là cú pháp có chủ đích.

| Thành phần | Được phép do ai quyết định? | Cách xử lý đúng |
| --- | --- | --- |
| Cấu trúc `if`/`for`/biểu thức | Code, template đã duyệt | Giữ cố định hoặc chọn template trusted |
| Biến hiển thị như `display_name` | Tên biến do server định nghĩa | Bind giá trị qua render context |
| Văn bản do người dùng nhập | Client/DB/API ngoài | Validate, xem như data, encode lúc xuất |
| Tên file template | Server/registry | Chọn từ allowlist; không lấy path raw |
| Helper/filter/function | Server và cấu hình engine đáng tin cậy | Chỉ đăng ký API cần thiết |
| Thông tin người dùng/tenant | Nguồn đã xác thực | Kiểm tra quyền, truyền DTO tối thiểu |
| Output HTML/URL/JS | Sink cuối cùng | Escape/validate theo đúng ngữ cảnh |

**Quy tắc ngắn:** biến trong template là **chỗ chứa dữ liệu**. Đừng “đổ” dữ liệu trực tiếp vào **mã template** trước khi đưa mã đó cho engine.

## 3. Anti-pattern: nối input vào source rồi render

### 3.1. Ví dụ Flask/Jinja2 không an toàn

Giả sử API nhận một tên hiển thị và dùng nó để tạo trang HTML. Mẫu sau **không an toàn**:

```python
# KHÔNG AN TOÀN: chỉ dùng để nhận diện lỗi thiết kế.
from flask import request, render_template_string

@app.get("/hello")
def unsafe_hello():
    raw_name = request.args.get("name", "")
    template_source = "<h1>Xin chào " + raw_name + "</h1>"
    return render_template_string(template_source)
```

Dữ liệu `raw_name` từ HTTP query được nối vào `template_source` **trước khi Jinja2 phân tích template**. Nếu một giá trị chứa cú pháp template, engine có thể diễn giải nó như biểu thức, thay vì in như chữ thường.

Ví dụ thử nghiệm **không gây tác động phụ**:

```text
Input name:     {{ 7 * 7 }}
Source mới:     <h1>Xin chào {{ 7 * 7 }}</h1>
Output dự kiến: <h1>Xin chào 49</h1>
```

Việc biểu thức số học được tính toán cho thấy **dữ liệu đã được parse như template source**. Trong hệ thống thực, mức độ nguy hiểm còn phụ thuộc engine, helper, object được cung cấp trong context và quyền của process render. Không cần dùng payload truy cập file hoặc thực thi lệnh để chứng minh sai lệch ranh giới.

**Lưu ý quan trọng:** API `render_template_string` **không tự nó là lỗ hổng**. Render **một source hằng số, đáng tin** với dữ liệu được truyền riêng qua context có thể an toàn về mặt SSTI. Lỗ hổng ở ví dụ trên là **ghép input không tin cậy vào source**.

### 3.2. Ví dụ Node.js/Nunjucks không an toàn

```js
// KHÔNG AN TOÀN: rawMessage đi vào template source.
const source = "<p>Thông báo: " + rawMessage + "</p>";
const html = env.renderString(source, {});
```

`env.renderString` parse/render toàn bộ `source`. Nếu source có biểu thức theo cú pháp Nunjucks do user đưa vào, engine có thể đánh giá nó.

Đừng nghĩ rằng thay phép nối bằng JavaScript template literal sẽ tự an toàn:

```js
// VẪN KHÔNG AN TOÀN nếu output được đưa sang template parser:
const source = `<p>Thông báo: ${rawMessage}</p>`;
const html = env.renderString(source, {});
```

JavaScript template literal thực hiện nội suy `${rawMessage}` **trước**, sau đó Nunjucks tiếp tục parse chuỗi thu được **như template source**. Vấn đề là **render lần hai bằng ngôn ngữ template**, không phải chỉ là dấu `+` hay dấu backtick.

### 3.3. Dữ liệu được lưu rồi mới gây injection

Một nội dung tùy chỉnh có thể được nhập và lưu trong database ở bước A, sau đó một job nền đọc lại và ghép nó vào template source ở bước B:

```text
HTTP/CSV/DB ghi: "message" (dữ liệu không tin cậy)
                   |
                   v
             Bảng notifications
                   |
                   v
     Job tạo template source = prefix + message + suffix
                   |
                   v
           Engine parse và render source
                   |
                   v
        Dữ liệu được diễn giải như template code
```

Đây là **second-order template injection**: không thấy payload có hiệu lực ngay khi nhập liệu, nhưng việc lấy dữ liệu ra sử dụng ở một sink về sau tạo lỗi. Việc text đã được lưu trong DB, thông qua queue hoặc API nội bộ **không khiến nó trở thành template source đáng tin**.

## 4. Giải pháp Flask/Jinja2: template cố định, context riêng

Thay vì ghép `raw_name` vào source, ứng dụng dùng một **template file đáng tin cậy** và chuyển input vào biến render.

Ví dụ backend Flask:

```python
from flask import Flask, abort, render_template, request

app = Flask(__name__)

def validate_display_name(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("Name must be a string")
    value = value.strip()
    if not (1 <= len(value) <= 80):
        raise ValueError("Invalid name length")
    if any(ord(ch) < 32 for ch in value):
        raise ValueError("Control characters are not allowed")
    return value

@app.get("/hello")
def safe_hello():
    try:
        display_name = validate_display_name(
            request.args.get("name", "")
        )
    except ValueError:
        abort(400)
    return render_template("hello.html", display_name=display_name)
```

File template `templates/hello.html` do đội phát triển quản lý có nội dung:

```jinja2
<!doctype html>
<html lang="vi">
  <head><meta charset="utf-8"><title>Lời chào</title></head>
  <body>
    <h1>Xin chào {{ display_name }}</h1>
  </body>
</html>
```

Ở đây:

1. Tên file template là hằng số `"hello.html"`, không đến từ client.
2. `display_name` được kiểm tra kiểu và độ dài, nhưng **bảo vệ cốt lõi chống SSTI là không nối nó vào source**.
3. Biểu thức `{{ display_name }}` thuộc template trusted; giá trị được bind qua keyword argument.
4. Trong cấu hình Flask thông thường, autoescape được bật cho template `.html`. Những dấu có ý nghĩa HTML trong giá trị được escape khi dùng biểu thức xuất thông thường, góp phần giảm XSS trong HTML text.
5. Nếu người dùng nhập `{{ 7 * 7 }}`, chuỗi đó là **giá trị được hiển thị**, không phải một vòng template compilation thứ hai. Kết quả không trở thành `49` do phép tính Jinja2.
6. Template vẫn phải qua review: nếu chính template có biểu thức gọi đối tượng nguy hiểm hoặc dùng filter không an toàn, context binding không sửa được logic template đó.

### Nếu bắt buộc dùng `render_template_string`

Một template **hằng số** vẫn có thể được render với context riêng:

```python
from flask import render_template_string

TRUSTED_SOURCE = "<p>Xin chào {{ display_name }}</p>"

def safe_render_string(display_name: str) -> str:
    return render_template_string(
        TRUSTED_SOURCE,
        display_name=display_name,
    )
```

Điểm quyết định không phải tên hàm, mà là **`TRUSTED_SOURCE` không bị sửa theo raw input**. Nếu có thể dùng template file, ưu tiên file đã được quản lý và kiểm thử; nó giúp tách rõ source khỏi dữ liệu và tránh việc vô tình mở đường ghép chuỗi sau này.

## 5. Giải pháp Node.js/Nunjucks: render template trusted

Một ví dụ tương đương trong Node.js với Nunjucks:

```ts
import nunjucks from "nunjucks";
import { z } from "zod";

// Thư mục template do ứng dụng quản lý, không phải upload directory.
const env = new nunjucks.Environment(
  new nunjucks.FileSystemLoader("/srv/app/views"),
  {
    autoescape: true,
    throwOnUndefined: true,
  },
);

const nameSchema = z.string().trim().min(1).max(80);

export function renderHello(rawName: unknown): string {
  const displayName = nameSchema.parse(rawName);

  return env.render("hello.njk", {
    displayName,
  });
}
```

Nội dung `views/hello.njk` do server phát hành:

```nunjucks
<!doctype html>
<html lang="vi">
  <head><meta charset="utf-8"><title>Lời chào</title></head>
  <body>
    <h1>Xin chào {{ displayName }}</h1>
  </body>
</html>
```

Các điểm quan trọng:

- `env.render("hello.njk", context)` đọc source template **theo tên cố định**, còn context chứa dữ liệu.
- `nameSchema.parse(rawName)` từ chối object/array khi chỉ chấp nhận chuỗi; frontend type hoặc HTML form không thay thế runtime validation.
- `autoescape: true` hỗ trợ output escaping cho các giá trị chèn vào HTML text, nhưng **không cấp quyền biên dịch template source không tin cậy**.
- `throwOnUndefined` giúp phát hiện sai tên biến thay vì âm thầm hiển thị rỗng. Nó không phải biện pháp chính chống SSTI.
- Thư mục template phải nằm ngoài vùng user có quyền upload/chỉnh sửa. Nếu user có thể thay source file, đây lại là đường kiểm soát template code.
- Render context chỉ nên chứa các field cần thiết, không truyền toàn bộ `request`, session, process, database client hay service objects vào engine.

**Không tự render lần hai.** Nếu chuỗi `displayName` chứa `{{ ... }}`, đừng lấy output đầu tiên rồi gọi `env.renderString(output, ...)` để “xử lý template lồng nhau”. Cách này có thể biến dữ liệu vốn an toàn ở lần render đầu thành template source ở lần sau.

## 6. Chọn template động bằng allowlist, không bằng đường dẫn raw

Đôi khi sản phẩm phải chọn một trong vài mẫu email hoặc giao diện. “Không nối template string” **không có nghĩa chỉ được có một template duy nhất**; điều cần giữ là **caller không được tự chọn nội dung source hoặc path tùy ý**.

Mẫu rủi ro:

```ts
// KHÔNG AN TOÀN về quyền chọn template/path.
const html = env.render(rawTemplateNameFromRequest, context);
```

Ngay cả khi `rawTemplateNameFromRequest` không phải biểu thức SSTI, nó có thể tác động tới template loader: đọc template nội bộ, chọn mẫu không được cấp quyền, dùng include ngoài phạm vi hoặc gây lỗi path traversal tùy engine và cấu hình loader.

Một thiết kế tốt dùng enum nghiệp vụ và registry phía server:

```ts
const mailKindSchema = z.enum(["welcome", "reminder"]);

const TEMPLATE_BY_KIND = {
  welcome: "mail/welcome.njk",
  reminder: "mail/reminder.njk",
} as const;

type MailContext = {
  recipientName: string;
  actionUrl: string;
};

export function renderMail(
  rawKind: unknown,
  context: MailContext,
): string {
  const kind = mailKindSchema.parse(rawKind);
  const templateName = TEMPLATE_BY_KIND[kind];
  return env.render(templateName, context);
}
```

Đoạn code chỉ minh họa cách **chọn template**. Trong triển khai thật, `recipientName`, `actionUrl` phải được validate theo contract; `actionUrl` cần được tạo từ route/host tin cậy hoặc kiểm tra scheme/host trước khi đặt vào link. Quyền gửi từng loại email cũng phải được xác minh — một enum hợp lệ không tự cấp quyền sử dụng template đó.

Với `include`, `extends`, partials hoặc macro, chỉ cho phép các nguồn đã duyệt; không đưa raw template path, module name hay expression vào cú pháp include. Template loader, đường dẫn tìm kiếm, file permissions và các helper được đăng ký đều là một phần của ranh giới tin cậy.

## 7. Template string JavaScript khác template source của template engine

Tên gọi dễ gây nhầm:

- **JavaScript template literal**: biểu thức JavaScript dùng cặp dấu backtick, với phép nội suy như `${name}` ở bên trong chuỗi.
- **Template source**: chuỗi/file chứa cú pháp riêng của Jinja2, Nunjucks, Twig, FreeMarker, Thymeleaf, EJS hoặc engine khác.
- **Rendered output**: HTML, text, email, XML hay JSON sau khi engine render.

Một JavaScript template literal không mặc nhiên là SSTI:

```js
// Đây là JavaScript string interpolation thông thường.
const message = `Xin chào ${name}`;
```

Nếu `name` là chuỗi chứa `{{ 7 * 7 }}`, JavaScript chỉ đặt những ký tự đó vào `message`; không tự đánh giá Jinja2/Nunjucks. Nhưng nếu `message` lại được đưa vào `renderString(message)`, thì **template engine ở bước sau** có thể diễn giải cú pháp embedded ấy.

Ngược lại, một message được chèn trực tiếp vào HTML bằng `innerHTML` có thể gây **DOM XSS** nếu chứa HTML không tin cậy, dù không hề có template engine:

```js
// KHÔNG AN TOÀN với dữ liệu hiển thị không tin cậy.
container.innerHTML = message;

// An toàn hơn khi mục tiêu là hiển thị text.
container.textContent = message;
```

Vì thế cần xem **toàn bộ đường đi dữ liệu**: source của engine, giá trị context, đầu ra HTML và DOM sink. Không phải mọi phép nối chuỗi đều gây SSTI; nguy hiểm khi **chuỗi có input không tin cậy được parse như template code hoặc markup tại sink tiếp theo**.

## 8. Autoescape giúp chống XSS, không thay thế phòng chống SSTI

**SSTI** và **XSS** là hai lỗi khác nhau, có thể tồn tại trong cùng đường render.

| Tình huống | Loại rủi ro | Phòng vệ chính |
| --- | --- | --- |
| Input được ghép vào template source trước khi compile | SSTI | Không nối input vào source; template trusted + context binding |
| Input là data context, output vào HTML text | XSS nếu output không encode | Autoescape theo HTML text hoặc encode phù hợp |
| Input ở HTML attribute | XSS/attribute injection | Quote thuộc tính, autoescape đúng context, kiểm tra URL nếu là link |
| Input trở thành JavaScript source | Code/JS injection | Không nội suy vào JS code; serialize JSON theo cơ chế an toàn |
| Input được gán vào `innerHTML` | DOM XSS | Dùng `textContent` hoặc sanitizer HTML chuyên dụng khi thật sự cho phép HTML |
| Tên template/path từ client | Unauthorized template selection/path abuse | Enum/registry và loader permissions |

### 8.1. Tại sao bật autoescape vẫn có thể bị SSTI?

Autoescaping thường bảo vệ **kết quả của các biến được chèn vào output HTML**. Nhưng nếu input đã đi vào **template source**, engine phải parse cú pháp trước khi biết chỗ nào là một biến cần escape. Ký tự `{{ ... }}` từ user có thể trở thành **biểu thức** chứ không được xem như data.

Do đó:

- `autoescape=true` **không phải một bộ lọc source injection**.
- `|safe`, `Markup`, `autoescape false` hoặc triple-stash ở một số engine có thể cho phép raw HTML và gây XSS nếu dữ liệu không đáng tin.
- Không cho người dùng tự lựa chọn filter/helper như `safe` để “chỉnh cách hiển thị”.
- Nội dung template có quyền gọi các hàm/đối tượng đặc biệt phải được kiểm tra riêng, kể cả khi dữ liệu đã bind đúng.

### 8.2. Ngữ cảnh output khác nhau

Ví dụ tên người dùng trong HTML text:

```jinja2
<p>{{ display_name }}</p>
```

Đây là ngữ cảnh HTML text, thường được hỗ trợ tốt bởi autoescape. Nhưng nếu đầu vào đi vào đường dẫn, URL hoặc JavaScript, cần kiểm soát thêm:

```jinja2
<!-- Link phải dùng URL hợp lệ/đáng tin, không chỉ HTML escape. -->
<a href="{{ action_url }}">Tiếp tục</a>
```

HTML escaping không tự cấm các URL scheme nguy hiểm. Với JavaScript trong HTML, không nên dựng mã JS bằng cách nối raw biến; ưu tiên tạo dữ liệu JSON an toàn và đọc từ DOM/data attribute theo quy tắc framework. Với CSS, shell, SQL, LDAP hoặc XPath downstream, phải áp dụng biện pháp của chính ngữ cảnh đó.

**Nguyên tắc:** input validation bảo vệ hợp đồng dữ liệu; template context binding bảo vệ ranh giới cú pháp template; output encoding/URL validation bảo vệ sink cuối. Ba lớp có vai trò khác nhau.

## 9. Bề mặt ít được chú ý: context objects, helpers, loader và dynamic include

### 9.1. Render context tối thiểu

Các engine có biểu thức đủ mạnh để truy cập thuộc tính, gọi phương thức hoặc dùng filters. Việc trao **object có nhiều quyền** vào context có thể mở đường khai thác nếu một template bị chiếm quyền điều khiển.

Đừng đưa toàn bộ những thứ sau vào context chỉ để hiển thị tên người dùng:

```text
request gốc, session nguyên bản, database client,
service container, filesystem APIs, env chứa secret,
đối tượng administrator, token hoặc config nội bộ
```

Thay vào đó, tạo một **DTO/presentation model** chỉ chứa field cần render:

```ts
const viewModel = {
  displayName: validatedDisplayName,
  isMember: verifiedUser.isMember === true,
};
const html = env.render("profile.njk", viewModel);
```

Nếu template bị thay đổi ngoài ý muốn, context tối thiểu có thể giảm phạm vi dữ liệu lộ ra, nhưng không thay thế việc kiểm soát nguồn template và quyền process.

### 9.2. Helpers/filters có thể tạo quyền mới

Một helper tưởng như tiện lợi — đọc file, gọi HTTP, chạy command, truy vấn database, load module — có thể biến template engine thành một môi trường lập trình có quyền. Chỉ đăng ký helpers đáng tin cậy, bảo đảm chúng nhận đối số có kiểu rõ ràng, kiểm tra quyền và không phơi bày API nhạy cảm nếu không cần.

Không dùng regex blacklist vài tên như `__class__`, `constructor` hay `import` để tuyên bố template untrusted đã được sandbox. Bề mặt và cách truy cập phụ thuộc ngôn ngữ, phiên bản engine, extension, object graph và cấu hình.

### 9.3. Dynamic include và template name

Nếu engine hỗ trợ `include`, `extends`, partials hoặc custom loader, cần kiểm soát **cả tên template và nơi lấy source**. Một user chỉ được xem email thông thường không nhất thiết được phép chọn template nội bộ dành cho quản trị hoặc tài liệu có dữ liệu nhạy cảm.

Với nhiều tenant, tách template theo quyền và xác minh tenant/template ID ở phía server. Không suy luận quyền chỉ từ path giống `tenantA/foo.njk`. Đối với template do customer tự sửa, xem chúng là **source ít tin cậy** chứ không phải dữ liệu thuần.

## 10. Khi người dùng thật sự cần chỉnh sửa mẫu thông báo

Một số sản phẩm chủ động cho khách hàng tạo mẫu email/SMS hoặc văn bản quảng cáo. Lúc này yêu cầu “không nối template string” cần chuyển thành một **ngôn ngữ mẫu được kiểm soát**.

### 10.1. Ưu tiên placeholder data thay cho template engine đầy đủ

Nếu chức năng chỉ cho chèn `firstName` và `orderId`, không cần trao quyền dùng Jinja2/Nunjucks đầy đủ. Có thể định nghĩa cấu trúc dữ liệu:

```json
{
  "templateId": "order-update-v1",
  "parts": [
    { "type": "text", "value": "Đơn hàng " },
    { "type": "field", "name": "orderId" },
    { "type": "text", "value": " đang được xử lý." }
  ]
}
```

Server kiểm tra:

1. `type` chỉ là `text` hoặc `field`.
2. `name` chỉ thuộc allowlist như `orderId` hoặc `firstName`.
3. `value` của text có giới hạn độ dài, kích thước và được render như text.
4. Không cho node `RawTemplate`, `Eval`, `CallFunction` hay raw HTML/script nếu nghiệp vụ không cần.
5. Mỗi field được lấy từ dữ liệu đã phân quyền; caller không tự chỉ định database path hoặc object tùy ý.
6. Renderer tạo HTML/text bằng API an toàn và encode theo ngữ cảnh output, không tạo source string rồi đưa sang engine có khả năng thực thi.

### 10.2. Nếu dùng template engine với source do người dùng soạn

Nếu sản phẩm **thật sự** phải cho người dùng viết một phần template source, đó là một tính năng có rủi ro lớn hơn so với chỉ thay text. Cần đánh giá rõ:

- Ngôn ngữ template hỗ trợ gì: biểu thức, hàm, filters, vòng lặp, includes, macros, object access, custom extensions.
- Có thể giới hạn/parse grammar để chỉ cho phép placeholder, conditional đơn giản hoặc vòng lặp có quota không?
- Template được lưu và được xem xét bởi ai? Có phân quyền tạo, sửa, duyệt, publish và audit theo tenant không?
- Source được render dưới quyền nào, có quyền truy cập file, mạng, database, environment hay service objects không?
- Có thể chạy trong môi trường bị giới hạn file/network/process, tài nguyên CPU/RAM, độ sâu đệ quy và thời gian không?
- Cần hạn chế output size, tốc độ render, số template lồng nhau và khả năng gây vòng lặp/tốn tài nguyên như thế nào?
- Những template đã duyệt có bị thay thế bởi dữ liệu upload hoặc plugin ngoài luồng phát hành không?

Một **sandbox do template engine cung cấp** có thể giảm bề mặt nhất định nhưng **không phải ranh giới tuyệt đối** cho mọi đối tượng, extension hoặc lỗ hổng engine. Với untrusted template authors ở môi trường đa tenant, cân nhắc cô lập process/container/VM phù hợp, context tối thiểu, quyền thấp và kiểm thử theo threat model. Không giải quyết bài toán này bằng “escape vài ký tự” trong template source.

## 11. Kiểm thử “không nối template string”

Kiểm thử cần chứng minh hai đặc tính độc lập:

1. **Không SSTI:** input không được compiler/parser xem như template source.
2. **Không XSS:** sau khi render, output được encode/validate đúng theo vị trí hiển thị.

Một bài test trả HTTP 200 hoặc template không ném exception **không chứng minh** hai đặc tính đó.

### 11.1. Ma trận kiểm thử

| Ca kiểm thử | Input / tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| Tên thông thường | `"Nguyễn An"` | Được hiển thị đúng; template cố định. |
| Chuỗi giống biểu thức | `"{{ 7 * 7 }}"` | Hiển thị như văn bản literal; không biến thành `49`. |
| Cú pháp điều kiện | Chuỗi có marker giống `{% if ... %}` | Không thay đổi luồng điều kiện của template. |
| Dấu ngoặc/nháy | `{ }`, `'`, `"`, dấu `\` | Không làm vỡ parser hoặc thay đổi source. |
| HTML text | `"<b>demo</b>"` | Trong HTML text, output được escape; không trở thành thẻ mới. |
| Giá trị chứa cú pháp của engine khác | Text như `<%= ... %>` | Vẫn là text, không kích hoạt engine tiếp theo. |
| Tên template do client cung cấp | `template=internal/admin` | Schema/allowlist từ chối hoặc không ảnh hưởng lựa chọn template. |
| Đường dẫn lên thư mục cha | `../private/page.njk` | Không làm loader truy cập file ngoài registry. |
| Giá trị không phải string | Object/array thay display name | Bị runtime schema từ chối. |
| Chuỗi rất dài | Text vượt giới hạn | Bị từ chối hoặc giới hạn theo chính sách. |
| Context có nhiều quyền | Cố đưa request/session/service object vào template | Renderer chỉ nhận DTO tối thiểu, không chứa secret. |
| Template lưu trong DB | Nội dung từng do client sửa | Không được tự coi là trusted source; có policy duyệt/sandbox riêng. |
| Render lồng nhau | Output chứa `{{ ... }}` rồi qua vòng render thứ hai | Không có render lần hai trên dữ liệu; marker không được đánh giá. |
| Link URL | `actionUrl` không nằm trong host/scheme cho phép | Bị URL validation từ chối, dù HTML escaping được bật. |
| Field khác tenant | Tên/order của tenant khác | Authorization chặn trước khi tạo context. |
| Template helpers | Template chỉ sử dụng helper đã đăng ký | Không phơi bày I/O, DB, OS hoặc secret ngoài phạm vi. |
| Render quá nhiều | Nhiều request/template nặng | Deadline, output quota, concurrency và rate limit hoạt động. |

### 11.2. Unit test ví dụ với Nunjucks

```ts
import { expect, test } from "vitest";

test("template marker trong dữ liệu không bị đánh giá", () => {
  const input = "{{ 7 * 7 }}";
  const html = renderHello(input);

  expect(html).toContain("{{ 7 * 7 }}");
  expect(html).not.toContain("Xin chào 49");
});

test("HTML trong dữ liệu được escape tại HTML text", () => {
  const html = renderHello("<b>demo</b>");

  expect(html).toContain("&lt;b&gt;demo&lt;/b&gt;");
  expect(html).not.toContain("<b>demo</b>");
});
```

Ví dụ test giả định `renderHello` sử dụng template cố định, autoescape bật và phần tên được hiển thị dưới dạng HTML text như ở mục 5. Trong thực tế cần import hàm từ module phù hợp. Với ký tự đặc biệt trong URL/attribute/script, cần test riêng theo sink, không suy diễn từ kết quả HTML text.

### 11.3. Kiểm thử thiết kế và review code

Ngoài test output, nên kiểm tra những điểm gọi engine:

- `render_template_string` có nhận **hằng số** hay chuỗi ghép từ request/DB?
- `renderString` có nguồn từ template trusted hay biến do client ảnh hưởng?
- Có nơi nào dùng `String.replace`/`format` để tạo template source trước khi render?
- Có vòng render thứ hai hoặc “evaluate nested placeholder” từ output/data không?
- Có truyền raw template name/path hoặc include path từ client không?
- Context có chứa object đầy quyền/secret ngoài nhu cầu?
- Có tắt autoescape, dùng filter `safe`, raw block hoặc string HTML không qua sanitizer đúng ngữ cảnh?
- Thư mục template có được bảo vệ chống upload, file replacement và dependency/plugin không tin cậy không?

Một static analyzer có thể tìm các lời gọi `render_template_string`, `renderString`, `Template(source)` và `compile(source)`, nhưng **không nên kết luận chỉ dựa vào tên API**. Cần truy vết nguồn `source` và điểm dữ liệu được truyền như context.

## 12. Những hiểu lầm thường gặp

- **“Template engine có autoescape nên không có SSTI.”** Autoescape phục vụ output escaping, không ngăn input bị parse như source.
- **“`render_template_string` luôn nguy hiểm.”** Source hằng số với context riêng có thể an toàn; raw source ghép input mới là điểm lỗi.
- **“Đã dùng `{{ user }}` thì chắc chắn an toàn.”** Cần bảo đảm `user` được đưa qua context, không bị ghép vào source rồi render lần hai.
- **“Cấm chuỗi `{{` là đủ.”** Mỗi engine có ngôn ngữ, delimiter, helper và extension riêng; blacklist ký tự không phải giải pháp đáng tin.
- **“JavaScript template literal đồng nghĩa SSTI.”** Nó là phép nội suy JS; nguy cơ SSTI chỉ phát sinh khi chuỗi kết quả lại đi vào template parser, và XSS có thể phát sinh ở HTML sink.
- **“Template đã lưu trong database nên đáng tin.”** Nếu người không được tin cậy có thể sửa nó, source vẫn ít tin cậy (*second-order injection*).
- **“Tên template chỉ là một string nên cho client chọn thoải mái.”** Tên/path có thể quyết định loader đọc file và chọn nguồn logic ngoài quyền.
- **“Context chỉ chứa dữ liệu nên có thể đưa cả request/service.”** Object có method, token và field nhạy cảm tạo bề mặt lớn khi template bị chiếm quyền.
- **“Bật sandbox template là đủ.”** Bảo mật còn phụ thuộc engine/extension, quyền, context, I/O và tài nguyên; một sandbox không được xem là bảo đảm tuyệt đối.
- **“HTML escaping bảo vệ URL scheme.”** Link cần URL validation và policy host/scheme riêng, ngoài HTML attribute encoding.
- **“Chỉ cần kiểm tra HTTP 200.”** Cần xác nhận text không bị đánh giá thành expression, output được encode và quyền dữ liệu đúng.
- **“Có thể render lần hai để hỗ trợ placeholder phức tạp.”** Double rendering có thể biến text không tin cậy thành template source; nên thay bằng grammar/AST có giới hạn.

## 13. Checklist triển khai và code review

1. Template source có được giữ cố định/do server phát hành hoặc chọn từ registry đã duyệt không?
2. Có chỗ nào dùng raw input từ HTTP, API, file, database, queue để nối vào template source không?
3. Mọi giá trị hiển thị có được truyền qua render context/DTO thay vì chèn trực tiếp vào biểu thức template không?
4. Có bất kỳ vòng render lần hai, compile source sau phép `replace` hoặc template lồng nhau nhận data chưa tin cậy không?
5. Runtime validation có kiểm tra kiểu, độ dài, cấu trúc và nguồn gốc của dữ liệu trước khi render không?
6. Template name, loader path, include/extends và các partials có được allowlist và bảo vệ quyền filesystem không?
7. Context có chỉ chứa field cần thiết, không có secret, request gốc, service object hoặc quyền I/O ngoài phạm vi không?
8. Helpers/filters/macros/extension có được kiểm soát; không cho user tự đăng ký hàm có quyền thực thi không?
9. Autoescape có được bật khi tạo HTML, có tránh `safe`/raw output trên dữ liệu không tin cậy và có URL validation khi dùng liên kết không?
10. Các sink tiếp theo (HTML attribute, DOM, JS, JSON, SQL, log, email) có biện pháp escaping/binding đúng theo ngữ cảnh không?
11. Nếu người dùng được phép soạn template, đã hạn chế grammar/AST hoặc dùng isolation, quyền thấp và quota phù hợp chưa?
12. Có kiểm tra RBAC/tenant cho dữ liệu và loại template, đồng thời giới hạn tốc độ render, độ lớn output và tài nguyên không?
13. Unit/integration test đã chứng minh marker như `{{ 7 * 7 }}` chỉ là data, không bị thực thi, kể cả sau khi lấy dữ liệu đã lưu ra không?
14. Error/logging có tránh lộ source, internal paths, context nhạy cảm và thông tin về engine không cần thiết không?

**Nguyên tắc cốt lõi:** **template source là code, còn nội dung người dùng là dữ liệu**. Không ghép raw input vào source rồi parse/render; hãy **giữ template trusted, truyền giá trị qua context có schema và quyền rõ ràng**, giới hạn lựa chọn template/helper và encode output theo đúng sink. Đây là cách xử lý bền vững đối với SSTI và các lỗi injection dây chuyền khi một ứng dụng phải tạo nội dung động.
