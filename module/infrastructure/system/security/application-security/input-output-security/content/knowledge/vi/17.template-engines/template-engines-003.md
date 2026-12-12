# Không đưa input vào template source

## Mục tiêu và phạm vi

Template engine biến một mẫu giao diện thành nội dung bằng cách kết hợp template source với dữ liệu. Template source có thể chứa cú pháp điều khiển như biến, điều kiện, vòng lặp, include hoặc biểu thức. Dữ liệu đầu vào của người dùng chỉ nên được truyền vào các biến mà template đã khai báo. Nếu ghép input vào source rồi biên dịch hoặc render như template, engine có thể hiểu dữ liệu là cú pháp và thực thi biểu thức ngoài ý muốn.

Ở phía server, lỗi này thường được gọi là Server-Side Template Injection (SSTI). Tùy engine và cấu hình, hậu quả có thể từ thay đổi nội dung, đọc dữ liệu trong context render, truy cập object nội bộ cho tới thực thi thao tác với quyền của tiến trình ứng dụng. Ở phía trình duyệt, việc đưa dữ liệu vào template source động hoặc API diễn giải HTML cũng có thể tạo XSS.

Bài học thuộc chương **Template engine** của miền **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**. Miền này tập trung thiết kế kiểm soát dữ liệu không tin cậy khi vào và ra khỏi ứng dụng; phân biệt input validation, canonicalization, sanitization và output encoding theo từng ngữ cảnh HTML, JavaScript, URL hoặc JSON. Trọng tâm là giữ ranh giới giữa mã template cố định và dữ liệu không tin cậy, đồng thời chọn output encoding và API render phù hợp với sink.

Nguyên tắc cốt lõi:

- Template source phải đến từ code hoặc kho template đã được quản lý và review.
- Input từ client được truyền dưới dạng biến dữ liệu cho template đã chọn; không nối input vào source, tên template, biểu thức, include path hoặc lệnh compile.
- Auto-escaping giúp mã hóa dữ liệu khi render ở một số context; nó không bảo vệ việc input bị diễn giải như template source.
- Nếu sản phẩm cho phép người dùng tự tạo template, phải coi đó là một ngôn ngữ thực thi không tin cậy và thiết kế sandbox, quyền hạn cùng giới hạn tài nguyên riêng.

## 1. Template source khác dữ liệu đầu vào

Một template thường có hai phần:

- **Source**: cấu trúc và chỉ thị do ứng dụng quản lý, ví dụ `<p>{{ displayName }}</p>`.
- **Data/context**: object chứa giá trị để thay vào các vị trí đã định nghĩa, ví dụ `{ displayName: userInput }`.

Ví dụ an toàn về mặt ranh giới source/data:

```ts
const template = templateEngine.getTemplate("profile.html");
const html = template.render({
  displayName: request.body.displayName
});
```

Template `profile.html` là tài nguyên tĩnh đã được quản lý. `displayName` là dữ liệu. Engine chỉ thay biến theo cú pháp đã có trong source; input không được parse lại thành template.

Ngược lại, cách ghép input vào source rồi compile là nguy hiểm:

```ts
// Không làm: input trở thành một phần của template source.
const source = `<p>${request.body.displayName}</p>`;
const template = templateEngine.compile(source);
const html = template.render({});
```

Nếu input chứa dấu phân cách hoặc biểu thức mà template engine nhận diện, engine có thể xử lý nó như cú pháp. Auto-escaping trong quá trình render không thể đảo ngược việc dữ liệu đã được đưa vào giai đoạn compile.

### 1.1. Phân biệt các giai đoạn

| Giai đoạn | Hoạt động | Ranh giới cần giữ |
| --- | --- | --- |
| Chọn template | Ứng dụng quyết định trang/mẫu cần dùng | Tên template được server ánh xạ từ route hoặc enum allowlist. |
| Load source | Đọc file/template đã quản lý | Không lấy đường dẫn file trực tiếp từ input client. |
| Compile | Phân tích source thành cấu trúc thực thi của engine | Chỉ compile source tin cậy hoặc ngôn ngữ template đã sandbox. |
| Render | Kết hợp template đã compile với context data | Dữ liệu client chỉ đi vào biến được phép, không được parse lại thành source. |
| Output | Tạo HTML, email, text hoặc định dạng khác | Encode theo đúng context và media type đích. |

Không phải mọi engine đều có API compile và render tách biệt, nhưng trách nhiệm bảo mật vẫn giống nhau. Một hàm tên `render()` có thể vừa nhận source vừa nhận data; hãy đọc hợp đồng thư viện để xác định tham số nào là source và tham số nào là giá trị.

## 2. Template injection và SSTI

Template injection xảy ra khi dữ liệu không tin cậy được engine diễn giải như một phần của ngôn ngữ template. Ví dụ, một chuỗi hiển thị bình thường có thể chứa cú pháp của engine như `{{ ... }}`, `${ ... }`, `<% ... %>` hoặc cú pháp tương tự. Nếu chuỗi đó được đưa vào source, engine có thể đánh giá nó.

Minh họa bằng một biểu thức vô hại:

```text
Người dùng nhập: Xin chào {{ 7 * 7 }}
```

Nếu chuỗi trên chỉ được truyền như biến dữ liệu và auto-escape/render text đúng cách, người xem sẽ thấy nguyên văn `{{ 7 * 7 }}`. Nếu ứng dụng ghép chuỗi đó vào source rồi compile, một số engine có thể đánh giá biểu thức và hiển thị kết quả `49`. Sự khác nhau nằm ở việc chuỗi được coi là data hay source.

### 2.1. Hậu quả phụ thuộc vào engine và context

Tùy engine, quyền của object được đưa vào context và cấu hình sandbox, SSTI có thể dẫn tới:

- Thay đổi nội dung render hoặc làm lộ giá trị biến ngoài dự kiến.
- Truy cập thuộc tính/phương thức của object được expose cho template.
- Đọc dữ liệu cấu hình, thông tin người dùng hoặc secret nếu chúng nằm trong context hay có thể truy cập từ runtime.
- Gọi helper hoặc chức năng nội bộ vượt quá mục đích trình bày.
- Thực hiện thao tác với quyền của tiến trình ứng dụng nếu engine cho phép truy cập chức năng nguy hiểm.
- Tốn CPU/bộ nhớ do biểu thức hoặc vòng lặp phức tạp.

Không nên đánh giá mức độ rủi ro chỉ bằng việc một template engine có sandbox hay không. Context object rộng, helper đặc quyền, loader file, extension và quyền hệ điều hành đều ảnh hưởng đến khả năng khai thác.

### 2.2. SSTI khác XSS

| Vấn đề | Nơi diễn giải input | Hậu quả điển hình |
| --- | --- | --- |
| SSTI | Template engine phía server | Hành động trong context render/server, rò rỉ dữ liệu hoặc thao tác với quyền tiến trình. |
| XSS | Trình duyệt diễn giải output thành HTML/JavaScript | Script hoặc markup không mong muốn chạy trong origin của ứng dụng. |
| Client-side template injection | Template engine phía trình duyệt diễn giải dữ liệu thành template | Biểu thức client được đánh giá, có thể dẫn tới truy cập dữ liệu hoặc XSS tùy framework. |

Ba loại có thể liên quan nhưng không đồng nhất. Auto-escaping HTML giúp giảm XSS ở vị trí được hỗ trợ; nó không ngăn SSTI nếu input đã trở thành template source. Ngược lại, dùng source template tĩnh không tự bảo vệ nếu output sau đó được đưa vào `innerHTML` hoặc một JavaScript sink nguy hiểm.

## 3. Truyền input dưới dạng biến dữ liệu

### 3.1. Dùng template tĩnh và context allowlist

Chọn template từ một danh sách cố định ở server. Chỉ đưa các trường cần thiết vào context:

```ts
const pageTemplates = {
  profile: "profile.html",
  receipt: "receipt.html"
} as const;

function renderPage(kind: keyof typeof pageTemplates, model: PageModel) {
  const templateName = pageTemplates[kind];
  const template = templateEngine.getTemplate(templateName);

  return template.render({
    displayName: model.displayName,
    orderNumber: model.orderNumber
  });
}
```

Trong ví dụ, `kind` phải được xác định từ route hoặc một enum đã validate. Nếu client gửi tên view, ánh xạ nó qua allowlist; không nối nó vào path hoặc truyền trực tiếp cho template loader. Context cũng chỉ chứa trường template cần dùng, tránh expose toàn bộ request, session, database connection, filesystem object hoặc service có quyền cao.

### 3.2. Dữ liệu không trở thành source ở lần render thứ hai

Một lỗi tinh vi là render một template an toàn trước, sau đó lại đưa output hoặc một field trong output vào engine như source của template khác. Ví dụ, ứng dụng tạo email body từ nội dung người dùng rồi compile email body lần nữa để thay placeholder.

Không thực hiện second-pass rendering trên nội dung không tin cậy. Nếu cần nhiều vùng template, dùng một template tĩnh có các biến riêng hoặc một pipeline rõ ràng trong đó chỉ source do ứng dụng quản lý được compile. Không dùng output của lần render trước làm source cho lần render sau.

### 3.3. Không dùng input làm tên template hoặc đường dẫn

Tránh các mẫu:

```ts
// Không làm: client điều khiển tên/path template.
const template = templateEngine.getTemplate(request.query.view);

// Không làm: client điều khiển đường dẫn include.
const source = `{% include '${request.body.partial}' %}`;
```

Nếu cần chọn giao diện hoặc email variant, dùng mã lựa chọn hữu hạn:

```ts
const templateByKind = new Map([
  ["welcome", "emails/welcome.html"],
  ["receipt", "emails/receipt.html"]
]);

const templateName = templateByKind.get(request.body.kind);
if (!templateName) throw validationError("unsupported_template_kind");

const html = templateEngine.getTemplate(templateName).render(viewModel);
```

Allowlist ngăn client chọn file tùy ý, nhưng file template vẫn phải được quản lý và review. Không cho phép `../`, absolute path, URL hoặc scheme tùy ý đi vào loader.

## 4. Auto-escaping: cần thiết nhưng không giải quyết source injection

Auto-escaping tự động mã hóa một số giá trị khi template đưa chúng vào output. Với HTML template, engine thường escape các ký tự như `<`, `>`, `&`, dấu nháy tùy vị trí để dữ liệu được hiểu là text hoặc attribute value.

Ví dụ template tĩnh:

```html
<p>Xin chào {{ displayName }}</p>
```

Nếu engine bật auto-escaping cho HTML, giá trị `displayName` được encode khi render. Người dùng có thể nhập dấu ngoặc hoặc chuỗi giống thẻ HTML mà không tạo element mới.

Tuy nhiên auto-escaping có giới hạn:

- Nó chạy ở giai đoạn output, sau khi source đã được parse/compile.
- Nó thường được thiết kế cho HTML context; không mặc nhiên bảo vệ JavaScript, CSS, URL, SQL, shell hoặc log.
- Một số cú pháp như raw block, triple braces, `safe`, `raw` hoặc `SafeString` có thể bỏ qua escaping.
- Nếu dữ liệu được đánh dấu safe mà chưa qua sanitizer phù hợp, XSS vẫn có thể xảy ra.
- Template có thể đưa giá trị vào attribute, script hoặc URL context không an toàn dù HTML text auto-escape đang bật.

Vì vậy phải giữ source tĩnh trước, sau đó mới dùng auto-escaping như một lớp output protection.

### 4.1. Bật auto-escaping theo loại template

Với engine hỗ trợ cấu hình auto-escape, bật mặc định cho HTML template và kiểm tra cách thư viện nhận diện phần mở rộng/loader. Ví dụ Jinja:

```python
from jinja2 import Environment, FileSystemLoader, select_autoescape

env = Environment(
    loader=FileSystemLoader("templates"),
    autoescape=select_autoescape(["html", "htm", "xml"]),
)

template = env.get_template("profile.html")
html = template.render(display_name=user_input)
```

Ví dụ giả định template file là tài nguyên ứng dụng đã quản lý. Không dùng `Environment.from_string(user_input)` hoặc nối input vào template source. Cấu hình auto-escape cần phù hợp với loại output; email text, XML và HTML có thể có chính sách khác nhau.

### 4.2. Tránh đánh dấu dữ liệu không tin cậy là safe

Không dùng các API như `Markup(...)`, `SafeString`, `|safe`, triple braces hoặc `dangerouslySetInnerHTML` để ép dữ liệu không tin cậy đi qua như HTML an toàn.

Chỉ dùng raw/safe output cho nội dung có hợp đồng riêng, chẳng hạn rich text đã qua HTML sanitizer allowlist được duy trì. Cần bảo đảm không có bước nối thêm input chưa sanitize sau khi tạo safe value. Nếu chỉ muốn hiển thị văn bản, giữ giá trị là string thường và để template auto-escape.

## 5. Output encoding vẫn phải đúng context

Template source tĩnh không đồng nghĩa mọi output tự an toàn. Một giá trị được render vào HTML text, attribute, URL, JavaScript hoặc CSS có quy tắc riêng.

| Vị trí trong template | Cách làm phù hợp | Điều cần tránh |
| --- | --- | --- |
| HTML text | Auto-escaping hoặc DOM `textContent` | Raw HTML với input thông thường. |
| HTML attribute | Attribute được quote, tên attribute cố định, auto-escaping | Input trong `onclick`, `onerror` hoặc tên attribute động. |
| URL trong `href`/`src` | Parse URL, allowlist scheme/host khi cần, encode component; sau đó HTML attribute encoding | Cho phép scheme tùy ý hoặc chỉ HTML-escape một URL chưa kiểm tra. |
| JavaScript | Không nhúng input vào source; truyền qua JSON/API hoặc serializer an toàn cho script context | Nối input vào string literal, inline handler hoặc script source. |
| CSS | Dùng class/giá trị enum cố định; tránh input tạo CSS source | Nối input vào selector, property hoặc style string. |
| JSON | JSON serializer và media type chính xác | Ghép JSON bằng chuỗi hoặc HTML-escape toàn bộ JSON. |

Ví dụ, một giá trị URL cần kiểm tra scheme và host theo chính sách trước khi đưa vào `href`. HTML auto-escaping chỉ bảo vệ cú pháp attribute; nó không ngăn `javascript:` nếu ứng dụng cho phép URL đó. Tương tự, một giá trị đã HTML-escape không tự an toàn nếu được đưa vào JavaScript string.

## 6. Client-side template và DOM

Ở trình duyệt, framework thường cung cấp cách bind dữ liệu vào template tĩnh. Hãy dùng interpolation/text binding mặc định đã escape và tránh API diễn giải chuỗi thành markup hoặc code.

Ví dụ an toàn với DOM API:

```js
const greeting = document.createElement("p");
greeting.textContent = userSuppliedName;
container.append(greeting);
```

Ví dụ nguy hiểm:

```js
// Không làm: dữ liệu được parse thành HTML.
container.innerHTML = userSuppliedName;

// Không làm: dữ liệu được diễn giải như JavaScript source.
const run = new Function(userSuppliedExpression);
```

Trong framework, tránh các escape hatch như `v-html`, `dangerouslySetInnerHTML`, raw HTML binding hoặc compile template từ chuỗi runtime nếu dữ liệu có thể chịu ảnh hưởng của client. Những API này có thể có mục đích hợp lệ cho nội dung đã sanitize hoặc ứng dụng authoring riêng, nhưng cần ranh giới tin cậy và review rõ ràng.

Không dùng dữ liệu client để tạo template string rồi mount/compile lại. Nếu tính năng cần preview, hãy render nội dung như text hoặc dùng một renderer có grammar hạn chế và không có quyền thực thi tùy ý.

## 7. Nếu sản phẩm cho phép người dùng viết template

Một số sản phẩm cần cho khách hàng tạo email template, hóa đơn, báo cáo hoặc trang tùy biến. Trong trường hợp này, template source do người dùng tạo là một tính năng sản phẩm có chủ đích; cần coi nó như chương trình không tin cậy.

### 7.1. Thu hẹp ngôn ngữ template

Ưu tiên một ngôn ngữ biểu thức hạn chế chỉ cho phép biến và thao tác trình bày cần thiết, ví dụ:

- Đọc các field trong một DTO đã allowlist.
- Điều kiện đơn giản trên giá trị đã kiểm tra.
- Vòng lặp có giới hạn trên danh sách dữ liệu đã cấp.
- Bộ lọc định dạng thuần như ngày, số hoặc escape text.

Không expose object runtime tổng quát, reflection, file API, process API, network client, database connection hoặc service có quyền. Không cho template gọi phương thức tùy ý trên object.

### 7.2. Cô lập thực thi

Nếu engine có thể thực thi biểu thức hoặc extension, sandbox cần nhiều lớp:

- Chạy render trong process/container riêng với user hệ điều hành ít quyền.
- Không mount secret, credential, socket quản trị hoặc thư mục ứng dụng không cần thiết.
- Hạn chế hoặc chặn network egress; không cho template tự tải URL.
- Giới hạn CPU, memory, wall-clock time, số vòng lặp, độ sâu và kích thước output.
- Chỉ cung cấp helper được allowlist và có kiểm tra kiểu/giới hạn.
- Giới hạn concurrency và queue cho render job.
- Hủy công việc khi vượt deadline và xóa tài nguyên tạm.
- Theo dõi lỗi, thời gian và mức tài nguyên mà không ghi dữ liệu nhạy cảm vào log.

Sandbox của template engine không nên là ranh giới duy nhất. Kết hợp sandbox với cách ly ở cấp process/container và quyền hệ điều hành tối thiểu. Nếu một engine không có cơ chế cô lập đáng tin cậy, không dùng nó để thực thi source tùy ý của khách hàng.

### 7.3. Kiểm duyệt và quản lý template

Với template do người dùng tạo:

- Lưu source tách biệt với template hệ thống và gắn owner/tenant rõ ràng.
- Giới hạn độ dài source, số template, phiên bản và dung lượng lưu.
- Compile/validate trước khi publish; lỗi syntax không được trả stack trace hoặc đường dẫn nội bộ.
- Có trạng thái draft/published, review hoặc phê duyệt theo mức rủi ro.
- Cache compiled template theo tenant, template ID và version; tránh dùng chung cache key khiến một tenant nhận compiled source của tenant khác.
- Vô hiệu hóa cache khi template bị thu hồi hoặc policy thay đổi.
- Không cho template đọc template khác ngoài tập đã cấp quyền.

Template được lưu trong database hoặc được tạo bởi người dùng nội bộ vẫn là input không tin cậy nếu không có quy trình kiểm soát source và quyền.

## 8. Template loader, include và helper

Rủi ro không chỉ nằm ở nội dung template chính. Loader, include, import, layout, helper và filter cũng có thể mở rộng quyền của template.

### 8.1. Template loader

- Chỉ load từ thư mục hoặc registry template cố định do ứng dụng quản lý.
- Không cho client điều khiển absolute path, `../`, URI scheme hoặc tên file tùy ý.
- Không dùng URL do client cung cấp làm template source.
- Nếu có nhiều tenant/theme, ánh xạ mã theme qua registry allowlist; kiểm tra quyền sở hữu và giới hạn phạm vi template.
- Kiểm tra quyền file hệ điều hành để tiến trình ứng dụng không thể ghi đè template production bằng upload.

### 8.2. Include, import và layout

Include nên dùng đường dẫn cố định trong source đã review hoặc tên đã được ánh xạ từ allowlist. Tránh tạo chỉ thị include bằng cách nối input:

```text
Không an toàn: include("partials/" + clientValue + ".html")
An toàn hơn: map clientValue -> một tên partial cố định đã được duyệt
```

Không cho người dùng chọn template hệ thống chứa dữ liệu nội bộ hoặc helper đặc quyền. Kiểm tra quyền ở server trước khi load partial; không dựa vào việc tên file khó đoán.

### 8.3. Helper và filter

Helper được gọi từ template có thể mang quyền cao. Chỉ expose hàm thuần cần thiết cho định dạng. Tránh expose helper chạy shell, đọc file, gọi HTTP, truy vấn database tùy ý, lấy secret hoặc truy cập session đầy đủ.

Helper nên:

- Nhận kiểu dữ liệu rõ ràng và kiểm tra giới hạn.
- Không thực hiện side effect bất ngờ.
- Có timeout nếu thao tác có thể chờ hoặc tính toán lâu.
- Trả dữ liệu có kiểu rõ ràng; không đánh dấu kết quả là safe HTML trừ khi có sanitizer/hợp đồng chuyên biệt.
- Không tiết lộ stack trace, đường dẫn hoặc chi tiết nội bộ khi lỗi.

## 9. Cache, lỗi và vận hành

Template compile/cache ảnh hưởng cả an toàn lẫn tính nhất quán:

- Cache key phải bao gồm template ID, version và tenant/scope phù hợp.
- Không dùng input thô làm key có cardinality không giới hạn; áp dụng quota và giới hạn.
- Không tái sử dụng object context giữa request hoặc tenant.
- Khi template thay đổi, invalidation phải loại bỏ bản compile cũ theo đúng scope.
- Không cache output cá nhân hóa ở tầng dùng chung nếu thiếu cache partition và policy phù hợp.

Khi render lỗi, trả thông báo ổn định như `template_render_failed` hoặc mã lỗi nội bộ; không trả source, stack trace, tên file nội bộ hoặc context object. Log nên ghi template ID/version, request ID và loại lỗi, không ghi token, cookie, dữ liệu cá nhân hoặc toàn bộ context.

Template source nên được quản lý trong version control hoặc registry có audit. Giới hạn ai có thể chỉnh sửa template production; thay đổi template có thể thay đổi hành vi thực thi và output, vì vậy cần review như thay đổi code.

## 10. Ví dụ luồng xử lý an toàn

Giả sử người dùng gửi tên hiển thị và ứng dụng cần render trang hồ sơ:

```ts
async function profilePage(request, response) {
  const actor = await requireAuthenticatedPrincipal(request);
  const input = validateProfileQuery(request.query);
  const profile = await loadProfile(input.profileId);
  await authorize(actor, "profile:read", profile);

  // Chọn source cố định do ứng dụng quản lý.
  const template = templateEngine.getTemplate("profile.html");

  // Chỉ truyền DTO cần thiết; input vẫn là data.
  const html = template.render({
    displayName: profile.displayName,
    biography: profile.biography
  });

  response.type("html").send(html);
}
```

Template `profile.html` dùng interpolation có auto-escaping cho HTML text và attribute. Nếu biography cho phép rich text, phải dùng một pipeline sanitizer riêng và một slot có chủ đích; không đánh dấu mọi biography là safe.

Luồng này giữ source trong registry, xác thực actor, kiểm tra quyền trên profile và chỉ truyền các trường cần thiết. Khi một giá trị được đưa vào URL, JavaScript hoặc JSON bên trong template, cần API/encoder phù hợp với context đó.

## 11. Kiểm thử template injection và output

Kiểm thử phải chứng minh input được giữ như data và không bị compile/evaluate. Dùng chuỗi kiểm thử vô hại chứa delimiter của engine:

| Input | Kỳ vọng khi truyền qua biến dữ liệu |
| --- | --- |
| `{{ 7 * 7 }}` | Hiển thị nguyên văn hoặc được HTML-escape theo context; không thành `49`. |
| `${ 7 * 7 }` | Hiển thị như dữ liệu; không được JavaScript/template interpolation đánh giá. |
| `<% 7 * 7 %>` | Hiển thị như dữ liệu; không được compile thành directive. |
| `</script>` | Không kết thúc script element khi dữ liệu được nhúng qua cơ chế script-safe phù hợp. |
| `<b>hello</b>` | Hiển thị như text nếu field là plain text; không tạo element ngoài ý muốn. |

Các nhóm test cần có:

- Unit test xác nhận source template là tài nguyên cố định và input chỉ xuất hiện trong context data.
- Test đảm bảo không gọi compile/from-string/eval với giá trị do client kiểm soát.
- Test template name, include, import và theme chỉ nhận lựa chọn allowlist.
- Test auto-escaping ở HTML text/attribute và xác minh raw/safe API không được dùng với input thường.
- Test URL, JavaScript, CSS và JSON context bằng encoder/serializer tương ứng.
- Test template user-authored trong sandbox: CPU/memory/time/output limit, không truy cập file/network/secret.
- Test concurrency, queue limit và cancellation cho render job.
- Test lỗi syntax/runtime không trả source, stack trace hoặc context nhạy cảm.
- Test cache isolation giữa tenant, template ID và version.

Không cần dùng payload thực thi hệ điều hành hoặc truy cập dữ liệu thật để xác minh ranh giới source/data. Các biểu thức số học vô hại và canary giả lập là đủ để xác nhận engine có đang đánh giá input hay không.

## 12. Lỗi thiết kế thường gặp

| Lỗi | Tác động | Cách khắc phục |
| --- | --- | --- |
| Nối input vào template source rồi compile | Input có thể trở thành biểu thức hoặc directive, dẫn tới SSTI. | Template source tĩnh; truyền input qua context variable. |
| Dùng auto-escape để bảo vệ compile | Auto-escape xảy ra sau khi source đã được parse. | Ngăn input vào source trước; sau đó auto-escape tại output. |
| Dùng client input làm template name/path | Có thể load template ngoài phạm vi hoặc file tùy ý. | Map mã lựa chọn qua allowlist server. |
| Render output lần hai như template source | Dữ liệu đã render có thể bị diễn giải lại. | Không second-pass render nội dung không tin cậy. |
| Expose toàn bộ request/session/service vào context | Template có thể đọc dữ liệu hoặc gọi chức năng vượt quyền. | Context DTO tối thiểu và helper allowlist. |
| Dùng `safe`, `raw`, `Markup` hoặc raw HTML cho input thường | Bỏ qua escaping, tạo XSS. | Chỉ dùng với rich text đã sanitize theo policy. |
| Cho include/import path động | Có thể đọc template ngoài phạm vi hoặc làm rò rỉ nội dung. | Include cố định hoặc registry allowlist. |
| Tin sandbox engine là đủ | Lỗi sandbox hoặc helper quá quyền vẫn có thể gây ảnh hưởng. | Cô lập process/container, quyền tối thiểu và resource limits. |
| Không giới hạn template user-authored | Có thể gây cạn CPU/RAM hoặc output khổng lồ. | Giới hạn source, thời gian, memory, output, queue và concurrency. |
| Dùng chung compiled cache giữa tenant | Có thể rò rỉ template hoặc context giữa khách hàng. | Cache key có tenant/template/version và test isolation. |

## 13. Checklist review

- [ ] Template source chỉ đến từ code/registry đã quản lý; không chứa input client được ghép vào.
- [ ] Dữ liệu client được truyền qua context variable sau parse và validation.
- [ ] Không compile/from-string/render source động từ input không tin cậy.
- [ ] Không dùng input làm template name, loader path, include/import hoặc helper name nếu chưa qua allowlist.
- [ ] Context chỉ expose DTO và helper tối thiểu; không đưa request/session/secret/service đặc quyền vào template.
- [ ] Auto-escaping được bật cho HTML template và đã xác minh theo engine/loader.
- [ ] Không dùng `safe`, `raw`, `Markup`, triple braces hoặc raw HTML với dữ liệu chưa sanitize.
- [ ] URL, JavaScript, CSS, JSON và log có kiểm soát riêng theo sink; HTML auto-escape không được xem là bảo vệ chung.
- [ ] Client-side UI dùng text binding/DOM API an toàn; không compile template runtime hoặc gán input thường vào `innerHTML`.
- [ ] Không render lại output chứa dữ liệu không tin cậy như source template.
- [ ] Template do người dùng tạo (nếu có) dùng DSL hạn chế, sandbox/cô lập và quyền hệ điều hành tối thiểu.
- [ ] Có CPU, memory, wall-clock, output, queue và concurrency limits cho render job.
- [ ] Template cache được phân vùng theo tenant/template/version; không tái sử dụng context giữa request.
- [ ] Lỗi render không lộ source, stack trace, đường dẫn hoặc dữ liệu nhạy cảm.
- [ ] Có test delimiter vô hại, output encoding, template path, include, sandbox, resource limits và cache isolation.

## Kết luận

Template engine phải nhận source do ứng dụng quản lý và dữ liệu người dùng qua các biến riêng. Ghép input vào source, tên template, include path hoặc compile string động có thể biến dữ liệu thành cú pháp và dẫn tới SSTI hoặc XSS. Auto-escaping chỉ bảo vệ một số output context sau khi template đã được parse; nó không ngăn source injection và không thay thế URL/JavaScript/CSS encoding. Nếu cho phép người dùng viết template, hãy coi source đó là chương trình không tin cậy, giới hạn ngôn ngữ, helper, quyền hệ điều hành và tài nguyên trong môi trường cô lập. Ranh giới source/data rõ ràng, DTO tối thiểu và kiểm thử delimiter giúp template chỉ trình bày dữ liệu theo đúng hợp đồng.
