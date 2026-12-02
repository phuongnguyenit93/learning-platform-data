# Engine sandbox: giới hạn khả năng của template engine để phòng chống template injection

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **template engine sandbox** bảo vệ ranh giới nào, và vì sao có sandbox **không đồng nghĩa** mọi template do người dùng cung cấp đều an toàn.
2. Phân biệt **template source** với **template data**, phân biệt server-side template injection (SSTI), expression injection, XSS và lộ dữ liệu qua template.
3. Đánh giá các khả năng mà sandbox cần kiểm soát: **biểu thức, tag, filter, function, object attribute, method call, file loader, include/import, runtime state và host capabilities**.
4. Cấu hình một luồng Jinja2 dùng `SandboxedEnvironment`, template source đáng tin, dữ liệu scalar và HTML autoescaping đúng mục đích.
5. Hiểu các điểm cần rà soát ở Twig Sandbox, FreeMarker, Thymeleaf/SpEL, Liquid, Mustache và các engine có khả năng thực thi code như EJS.
6. Đề xuất kiến trúc **isolated rendering worker** khi nghiệp vụ buộc phải nhận template source không tin cậy, kèm quyền OS/network/file và hạn mức CPU/RAM/output.
7. Kiểm tra **authorization, tenant isolation, approval workflow, versioning, sandbox bypass regression**, giới hạn tài nguyên và output encoding.
8. Lập kế hoạch kiểm thử có bằng chứng: template bị từ chối khi yêu cầu capability không được cấp, dữ liệu người dùng không được đánh giá lại như source, và không lộ bí mật hoặc dữ liệu ngoài quyền.

## 1. Template engine là trình diễn giải, không chỉ là phép thay thế chữ

**Template engine** nhận một mẫu (*template*) chứa văn bản cố định và các phần có cú pháp đặc biệt, rồi tạo đầu ra. Các hệ thống thường dùng template cho HTML, email, tài liệu, báo cáo, thông báo và trang CMS.

Ví dụ mẫu Jinja2:

```jinja2
<h1>Xin chào {{ display_name }}</h1>
<p>Đơn hàng: {{ order_id }}</p>
```

Trong mẫu này, `{{ display_name }}` là **biểu thức template**, còn `display_name` phải là **giá trị được cung cấp qua render context**. Một số engine còn có điều kiện, vòng lặp, include, macro, filter, gọi method, lấy thuộc tính và biểu thức phức tạp:

```jinja2
{% if paid %}
  <p>Đã thanh toán</p>
{% endif %}
```

Điều đó có nghĩa một template là một loại **chương trình hoặc biểu thức được engine diễn giải**, dù ngôn ngữ của nó có thể bị giới hạn hơn Python, JavaScript hay PHP. Nếu input không tin cậy được đưa vào **template source**, người gửi có thể tác động tới logic render thay vì chỉ cung cấp text.

**Engine sandbox** là cơ chế đặt rào chắn đối với những khả năng mà biểu thức/template được phép sử dụng. Nhưng nó chỉ là **một lớp bảo vệ**, không tự đảm bảo rằng engine không có bug, không tốn tài nguyên, không lộ dữ liệu hoặc không truy cập được tài nguyên ngoài ý định.

## 2. Hai ranh giới độc lập: source/data và engine/quyền

Cần tách rõ hai câu hỏi:

1. **Ai được quyền quyết định template source?**
2. **Nếu template source có hành vi không mong muốn, engine có thể tiếp cận những khả năng nào?**

Ví dụ với web backend dùng Jinja2:

```python
# KHÔNG AN TOÀN nếu user_text xuất phát từ request.
user_text = request_json["headline"]
source = "<h1>" + user_text + "</h1>"
html = environment.from_string(source).render()
```

Nếu `user_text` chứa cú pháp mà engine nhận diện, người dùng có thể tác động vào expression được đánh giá. Đó là lỗi **data-to-template-source**.

Cách thiết kế tốt hơn:

```python
# Cấu trúc template hằng; user_text chỉ đi qua context.
source = "<h1>{{ headline }}</h1>"
html = environment.from_string(source).render(headline=user_text)
```

Trong đoạn thứ hai, `headline` là một bound value. Việc biểu diễn nó dưới dạng HTML cần **autoescaping/output encoding**, nhưng bản thân nó không được đưa trở lại parser của template source.

**Sandbox** giải quyết câu hỏi thứ hai: trong trường hợp source template thực sự chứa biểu thức, các biểu thức đó có được phép truy cập thuộc tính, gọi hàm, nạp template khác hoặc nhận host object có đặc quyền không?

| Kiểm soát | Ranh giới nó bảo vệ | Điều nó **không** tự bảo vệ |
| --- | --- | --- |
| Template cố định + context binding | Data không biến thành template syntax | HTML/XSS nếu output escaping sai; authorization |
| Sandbox của engine | Hạn chế biểu thức, object/function/tag/template access | Bug/bypass, DoS, quyền OS/process bên ngoài engine |
| HTML autoescape | Giá trị text không trở thành HTML markup trong ngữ cảnh phù hợp | SSTI khi input trở thành template source, URL/JS policy |
| Authorization | Ai được xem/sửa/chạy template, đọc dữ liệu hoặc kết quả | Mã template có bug hoặc dùng API nguy hiểm |
| Isolated rendering worker | Giới hạn tác động khi template không tin cậy được thực thi | Tính đúng đắn nghiệp vụ và bảo mật nội dung đầu ra |
| Rate/resource limits | Giới hạn CPU, RAM, số lượng render, kích thước output | Lộ dữ liệu nhỏ nhưng nhạy cảm |

Vì vậy, phương án ưu tiên thường là **không cho người dùng điều khiển template source**, dùng biến context cho dữ liệu. Sandbox là defense in depth hoặc thành phần của một kiến trúc cho phép nguồn template bị hạn chế quyền.

## 3. Mô hình đe dọa: template đến từ đâu và chạy với quyền nào?

Một ứng dụng có thể dùng những nguồn template khác nhau:

| Nguồn template | Ví dụ | Mô hình tin cậy |
| --- | --- | --- |
| Source do lập trình viên đóng gói | `templates/invoice.html` trong bản release | Tin cậy theo quy trình review/deploy |
| Template trong CMS do editor duyệt | Email do nhóm marketing soạn | Tin cậy có điều kiện theo quyền, review, version |
| Template do tenant admin tự tạo | Mẫu thông báo của tổ chức | Có thể không tin cậy với các tenant khác |
| Template nhận qua API/webhook | `request.body.template` | Không tin cậy |
| Template lấy từ DB/cache/object storage | Mẫu từng được người dùng lưu | Phải truy vết **nguồn gốc và quyền sửa**, không mặc định trusted |
| Template do hệ thống sinh tự động | Văn bản do workflow hoặc AI tạo | Không tự thành trusted code chỉ vì do hệ thống tạo |

Lưu template vào database bằng câu SQL có bind parameter **chỉ chống SQL injection ở thao tác lưu**. Nếu lần sau nội dung đó được nạp làm template source rồi render, ứng dụng có thể gặp **second-order template injection**.

```mermaid
flowchart TD
    A["HTTP / CMS / DB / webhook"] --> B["Nguồn template và nguồn dữ liệu"]
    B --> C{"Template source đã được phê duyệt?"}
    C -- "Trusted release" --> D["Loader chỉ chọn template tin cậy"]
    C -- "Untrusted source" --> E["Reject hoặc isolated renderer + policy"]
    D --> F["Context DTO dữ liệu tối thiểu"]
    E --> F
    F --> G["Template engine + sandbox nếu áp dụng"]
    G --> H["HTML/text output, encoding theo ngữ cảnh"]
    H --> I["Authorized recipient / storage / log"]
```

Các câu hỏi cần trả lời trước khi đưa một template vào engine:

- Người dùng được sửa **nội dung data** hay được viết **mã template**?
- Template engine hỗ trợ những toán tử, hàm, method, tag hoặc plugin nào?
- Context có chứa `request`, `session`, `user`, `database`, `app`, `config`, service object hoặc secret không?
- Loader có thể mở file, đọc template path khác, đi theo symlink hoặc gọi network không?
- Template có thể tự include/import template khác, gọi filter/extension, phát sinh truy vấn DB hoặc mở nhiều tài nguyên không?
- Engine có được dùng chung state/bindings giữa tenant A và B không?
- Nếu một template cố tình chạy vòng lặp hoặc sinh output lớn, tầng nào chặn được?
- Ai được xem output và log, và liệu output có bị diễn giải ở sink mới như HTML/JavaScript/PDF/SQL không?

## 4. Engine sandbox thực sự nên giới hạn những gì?

Một sandbox hiệu quả cần một **policy cụ thể về capability** chứ không chỉ mang tên “sandbox mode”.

### 4.1. Ngôn ngữ biểu thức và tag

Một template có thể cần biến, điều kiện và vòng lặp đơn giản; thường **không cần** truy cập interpreter, import module, thao tác class hoặc chạy lệnh OS. Với tính năng email tùy chỉnh, khả năng tối thiểu có thể là:

```text
Allowed:
  variables: customer_name, order_number, total_display
  tags: if, for (trên danh sách đã giới hạn)
  filters: escape, upper, date_format được phê duyệt

Denied:
  arbitrary attribute/method traversal
  runtime import/class/constructor
  file/network/process access
  custom template loaders/includes ngoài thư viện cho phép
  mutation và gọi hàm có side effect
```

Các tên này là **policy minh họa**, không phải cú pháp config được mọi engine chấp nhận. Từng sản phẩm cần API triển khai tương ứng.

### 4.2. Object và method access

Template có thể lấy thuộc tính object bằng cú pháp gần như `user.name`, hoặc gọi hàm như `formatPrice(total)`. Nếu một object giàu khả năng được bind vào context, sandbox có thể phải phân biệt:

- Được đọc một field dữ liệu vô hại;
- Không được gọi method ghi/xóa dữ liệu;
- Không được đi qua chuỗi thuộc tính để tới class loader, runtime, request object hoặc tài nguyên nhạy cảm;
- Không được lấy thuộc tính/hàm bằng tên động ngoài allowlist.

**Nguyên tắc mạnh hơn:** đừng cấp object đặc quyền cho template. Tạo DTO/dictionary **chỉ chứa scalar, list và record đơn giản** đã được phân quyền, thay vì phụ thuộc hoàn toàn vào việc sandbox lọc thuộc tính của một service object.

### 4.3. Filters, functions và extensions

Sandbox có thể hạn chế một số expression chuẩn, nhưng developer lại đăng ký filter toàn năng:

```python
# Ví dụ rủi ro: template có thể gọi custom filter với side effect.
environment.filters["load_private_file"] = privileged_file_reader
```

Nếu template không tin cậy được phép gọi filter đó, sandbox đã mở ra một đường truy cập đặc quyền **do ứng dụng cấp**, không phải do bản thân cú pháp template. Cần audit tất cả filter, function, test, tag, extension và macro được thêm vào.

### 4.4. Loader, includes và imports

Template có thể nạp mẫu khác qua tên:

```jinja2
{% include "partials/header.html" %}
```

Tùy engine/loader, tính năng này có thể khiến template truy cập các file hoặc nguồn template khác. Đối với untrusted template, giới hạn **template namespace**, tên include, thư viện macro và nguồn file; không cho client dùng path hoặc template name để tự mở tài nguyên tùy ý.

### 4.5. Tài nguyên tính toán

Một template chỉ dùng vòng lặp và phép toán cơ bản vẫn có thể gây tiêu thụ CPU, RAM, recursion depth hoặc output quá lớn. **Syntax restrictions không thay resource quotas**. Phải giới hạn input, số vòng lặp, kích thước collection, thời gian, memory và output bytes bằng cơ chế phù hợp với runtime.

## 5. Sandbox không đồng nghĩa với HTML autoescaping

Hai biện pháp thường bị nhầm:

- **Sandbox:** giới hạn các khả năng mà **mã template** được phép thực hiện.
- **Autoescaping:** đảm bảo **giá trị dữ liệu** được escape khi đặt vào một **ngữ cảnh đầu ra** cụ thể, thường là HTML text/attribute.

Ví dụ Jinja2:

```jinja2
<p>Tin nhắn: {{ message }}</p>
```

Nếu `message` chứa các ký tự giống HTML markup, HTML autoescaping có thể khiến browser hiển thị như text thay vì DOM markup trong ngữ cảnh phù hợp. Nhưng autoescaping **không chặn** một template source không tin cậy chứa biểu thức truy cập object hoặc gọi function.

Ngược lại, template engine có sandbox nhưng template cố ý tắt autoescape cho dữ liệu không đáng tin vẫn có thể tạo **XSS** ở HTML output.

Ví dụ nên tránh:

```jinja2
{# RỦI RO: ép giá trị không tin cậy thành HTML không escape. #}
<div>{{ user_supplied_html | safe }}</div>
```

**Không** đánh dấu data do client gửi là “safe HTML” chỉ để giữ định dạng, nếu chưa có chính sách HTML sanitization phù hợp và được kiểm chứng. Với dữ liệu text thông thường, giữ autoescaping và không dùng `Markup`/`safe` tùy tiện.

Autoescape cũng cần **đúng context**: HTML text, quoted attribute, URL, JavaScript string, CSS hoặc inline script có yêu cầu khác nhau. Đặt dữ liệu vào JavaScript source hoặc URL scheme không thể chỉ dựa vào HTML escaping mặc định. Khi có thể, đưa dữ liệu qua JSON serialization/DOM API an toàn, validate URL protocol và tránh inline JavaScript.

## 6. Jinja2: template source cố định, dữ liệu bind và sandbox có giới hạn

Một cách dùng Jinja2 tương đối dễ kiểm tra là:

- Template source do server đóng gói hoặc được phê duyệt;
- Loader chỉ truy cập **danh sách template được phép**;
- Context chỉ có dữ liệu cần render;
- Autoescape được bật theo loại output;
- Sandbox được bật khi phù hợp như defense in depth;
- Không đăng ký filter, globals hay object có side effect ngoài nhu cầu.

Ví dụ Python:

```python
from jinja2 import DictLoader, StrictUndefined, select_autoescape
from jinja2.sandbox import SandboxedEnvironment

TRUSTED_TEMPLATES = {
    "receipt.html": (
        "<h1>Xin chào {{ customer_name }}</h1>"
        "<p>Mã đơn: {{ order_code }}</p>"
    )
}

environment = SandboxedEnvironment(
    loader=DictLoader(TRUSTED_TEMPLATES),
    autoescape=select_autoescape(
        enabled_extensions=("html", "xml"),
        default_for_string=True,
    ),
    undefined=StrictUndefined,
)

def render_receipt(customer_name: str, order_code: str) -> str:
    if not isinstance(customer_name, str) or len(customer_name) > 80:
        raise ValueError("customer_name không hợp lệ")
    if not isinstance(order_code, str) or len(order_code) > 64:
        raise ValueError("order_code không hợp lệ")

    template = environment.get_template("receipt.html")
    return template.render(
        customer_name=customer_name,
        order_code=order_code,
    )
```

Trong ví dụ:

1. `get_template("receipt.html")` chọn **mẫu hằng của server**; client không quyết định source hoặc tên template.
2. `customer_name` và `order_code` được đưa qua context, không qua nối chuỗi vào template source.
3. `DictLoader` làm phạm vi template minh họa rõ ràng; không tự mở file từ đường dẫn do người dùng gửi.
4. `select_autoescape` giúp escape dữ liệu cho template `.html`. Cấu hình cụ thể cần kiểm thử với loại output thực tế.
5. `StrictUndefined` giúp lỗi thiếu biến được phát hiện rõ hơn; nó **không** phải tính năng sandbox bảo mật.
6. `SandboxedEnvironment` giới hạn một số thao tác truy cập/call trong engine theo chính sách của Jinja2, nhưng **không** đảm bảo chạy an toàn mọi template độc hại, đặc biệt trước resource exhaustion hoặc custom extensions.

**Lưu ý:** Nếu bạn thay `TRUSTED_TEMPLATES` bằng chuỗi tùy ý từ request và gọi `environment.from_string(untrusted_source)`, điều đó không tự trở thành an toàn chỉ nhờ `SandboxedEnvironment`. Phải đánh giá policy, khả năng engine, nguồn context, tài nguyên và nhu cầu isolation tương ứng.

### Vì sao không dùng một string ghép từ người dùng?

So sánh hai phương án:

```python
# KHÔNG AN TOÀN: dữ liệu bị đưa vào template source.
source = "<h1>" + request_json["name"] + "</h1>"
html = environment.from_string(source).render()

# AN TOÀN HƠN: source hằng, tên người dùng chỉ là data.
source = "<h1>{{ name }}</h1>"
html = environment.from_string(source).render(
    name=request_json["name"]
)
```

Biểu thức template được đánh giá ở **lượt parse source**. Dữ liệu `name` được bind riêng thường không bị engine tự động parse lại như một template khác. Nhưng nếu code tiếp tục làm `environment.from_string(html).render()`, nội dung đã render sẽ đi qua **lượt đánh giá thứ hai**; việc “double render” có thể tái tạo điểm data-to-code cần tránh.

## 7. Jinja2 sandbox: điểm cần hiểu và tùy chỉnh cẩn trọng

Jinja2 cung cấp `SandboxedEnvironment` và các hook để kiểm soát một số thao tác như truy cập thuộc tính và gọi đối tượng. Đây là cơ chế hữu ích khi muốn giảm capability trong môi trường template, nhưng không thay thế threat modeling.

Một ví dụ cực kỳ hạn chế chỉ nhằm thể hiện policy:

```python
from jinja2.sandbox import SandboxedEnvironment

class NoHostObjectSandbox(SandboxedEnvironment):
    def is_safe_attribute(self, obj, attr, value):
        # Không cho template truy cập thuộc tính object.
        return False

    def is_safe_callable(self, obj):
        # Không cho gọi callable được đưa vào context theo đường này.
        return False
```

**Không mặc định** class này là sandbox hoàn chỉnh: Jinja2 còn có cấu trúc ngôn ngữ, filter, indexing, phép toán và loader. Đoạn code sẽ không phù hợp với mọi template, vì nó cố tình cấm rất nhiều thao tác bình thường; chỉ dùng để minh họa cách thiết lập chính sách **deny by default** ở một số hook.

Các kiểm tra cần thực hiện:

- `is_safe_attribute` và `is_safe_callable` được engine dùng ở những đường truy cập nào? Đã kiểm thử với filter/extension và kiểu object thực tế chưa?
- Context có truyền dictionary/list chứa object đặc quyền hoặc callable có đường gọi gián tiếp không?
- Có ai dùng `environment.globals` hoặc custom filters để thêm host function không?
- Có dùng `attr`, dynamic property name, macro, import/include hoặc custom tag không? Cấu hình engine có kiểm soát tương ứng không?
- Có sự khác biệt giữa template được đóng gói và template do tenant tạo không?
- Các phiên bản Jinja2/MarkupSafe và extension được pin/cập nhật, và test regression có được chạy sau nâng cấp không?
- Kích thước string, số vòng lặp, số phần tử và thời gian render có bị giới hạn ở ngoài engine không?

Cơ chế sandbox hạn chế truy cập ở **cấp ngôn ngữ template**; nó **không mặc nhiên xóa quyền filesystem/network của process**. Nếu engine/filter hoặc thư viện có một lối truy cập đặc quyền, phải khắc phục ở nơi đó và dùng isolation khi nguồn template thực sự không đáng tin.

## 8. Twig Sandbox: policy theo tag, filter, function và thuộc tính

Ở hệ sinh thái PHP, Twig có **SandboxExtension** và một cơ chế **SecurityPolicy** nhằm quy định những thành phần template được phép dùng. Thay vì dựa vào “template của editor chắc là vô hại”, ứng dụng có thể chỉ cho phép một tập:

- **Tags:** ví dụ `if`, `for` nếu nghiệp vụ cần.
- **Filters:** chỉ những filter không lộ tài nguyên hoặc thực thi hành động đặc quyền.
- **Functions:** không mở file, chạy command hoặc gọi service nội bộ tùy tiện.
- **Object methods/properties:** xem xét theo từng class và thuộc tính được phép.
- **Template loader:** chỉ chọn mẫu trong namespace được phê duyệt.

Một policy ở mức thiết kế:

```text
Template type: email_notification

Allowed tags: if, for
Allowed filters: escape, upper, date
Allowed functions: none
Allowed object methods: none
Allowed object properties: none
Context: name (string), items (list of records đã kiểm tra)
Loader: trusted email partials only
Output: HTML autoescaping on
```

Tên filter/tag là **ví dụ phạm vi nghiệp vụ**, không phải lời khẳng định chúng luôn có trong mọi bản Twig hoặc là cấu hình triển khai trực tiếp. Khi viết code thật phải dùng API và version của Twig tương ứng, xử lý các dependency giữa extension, environment và sandbox mode.

**Điểm dễ sai:** Chỉ tạo `SecurityPolicy` nhưng không bật sandbox cho những template chưa tin cậy; hoặc bật sandbox rồi cho phép custom function gọi một service quyền cao. Kiểm thử cần xác minh policy **thực sự được áp dụng** cho template của tenant, kể cả template được include hoặc nạp từ cache.

Autoescape của Twig và sandbox policy là hai lớp **độc lập**, giống như với Jinja2.

## 9. FreeMarker, Thymeleaf và expression engines: cẩn trọng với host API

Trong Java/JVM, các template engine thường có các đường truy cập tới Java object, reflection, method hoặc expression language. Kiểm tra theo **cấu hình thực tế** quan trọng hơn suy luận từ tên sản phẩm.

### FreeMarker

FreeMarker có cơ chế kiểm soát cách template nhìn thấy object Java thông qua **object wrapper**, cùng những thiết lập liên quan tới API access và xây dựng đối tượng. Khi audit:

- Mẫu do client gửi có dùng các built-in tạo đối tượng hoặc lối truy cập Java API không?
- Chính sách như **TemplateClassResolver** được cấu hình ra sao ở phiên bản đang dùng?
- Có cho phép `?api` hoặc tính năng tương tự trong template ngoài phạm vi tin cậy không?
- Wrapper có expose method/service với side effect không?
- Có custom directive/template method model nào mở filesystem, database hoặc network không?
- Template loader có thể lấy mẫu bên ngoài vùng được phép không?

Đừng kết luận “cấm một built-in là đã an toàn”: object wrapper, method model và custom directive cũng cần được đánh giá. Với nguồn template không tin cậy, thiết kế dữ liệu DTO và execution isolation vẫn rất quan trọng.

### Thymeleaf và Spring Expression Language

Thymeleaf có nhiều chế độ và tích hợp expression evaluation; Spring integration có thể dùng **SpringEL (SpEL)**. Nếu ứng dụng nhận raw expression/template fragment rồi đưa vào engine với context chứa Spring beans, service hoặc request object, có thể xuất hiện đường truy cập đặc quyền.

Cần phân biệt:

- Template do developer quản lý và chỉ bind dữ liệu qua model;
- Template source do user/tenant soạn;
- Các expression được engine cho phép trong cấu hình hiện tại;
- Những object, bean resolver, method/property access và utility object được expose.

Một mẫu HTML có ký hiệu expression **không tự bị injection** nếu user input chỉ là text được bind. Rủi ro tăng mạnh khi request được phép sửa **template source** hoặc trở thành chuỗi expression được parse lại.

### SpringEL/OGNL/MVEL trong “template” tùy biến

Một số sản phẩm không dùng template engine đầy đủ mà gọi trực tiếp một **expression engine** để đánh giá điều kiện trong email, workflow hoặc báo cáo. Nếu expression source do user quyết định, nó vẫn là **một ngôn ngữ diễn giải được**. Cần xem cách cấu hình evaluation context, kiểu object, method resolver, class/type reference và function.

Không giả định tên gọi “safe expression” hoặc một context rút gọn là sandbox hoàn chỉnh. Nếu chỉ cần tìm/lọc, **DSL có schema với field/operator allowlist** thường dễ bảo vệ hơn.

## 10. Liquid, Mustache, Handlebars và EJS: mức năng lực khác nhau

Không phải mọi template engine cung cấp cùng một mức khả năng:

| Engine/nhóm | Đặc điểm cần xem xét | Hàm ý sandbox |
| --- | --- | --- |
| **Liquid-style** | Ngôn ngữ template thường giới hạn logic, có filters/tags và drop objects | Giới hạn custom tags/filters, object drop, includes, tài nguyên |
| **Mustache** | Chủ yếu là logic-less templates nhưng có thể có partials/lambdas tùy implementation | Kiểm soát lambdas/partials và data exposure, không coi “logic-less” là tuyệt đối |
| **Handlebars** | Có helpers/partials và cơ chế mở rộng tùy implementation | Audit helper, context, partial loader và khả năng callable |
| **EJS** | Template có thể chứa JavaScript thực thi | Không phù hợp để coi untrusted template source là dữ liệu vô hại |
| **Jinja2/Twig** | Có expression, filter, tag; có sandbox policy chuyên dụng | Cấu hình đúng policy và giới hạn host capabilities |
| **FreeMarker/Thymeleaf** | Tích hợp chặt với object/expression APIs | Kiểm soát wrapper/context, extension và nguồn source |

Điểm chung: **engine có ít tính năng hơn không tự bảo đảm an toàn tuyệt đối**. Một filter tùy biến có thể gọi network, một partial có thể tiết lộ dữ liệu ngoài tenant, và một template có vòng lặp lớn có thể gây DoS. Khi cho phép template source từ người dùng không đáng tin, vẫn phải đánh giá khả năng của engine và boundary thực tế.

Đặc biệt, đừng cố làm “sandbox EJS” bằng cách chỉ giấu một vài biến JavaScript trong cùng process có quyền cao. Nếu sản phẩm buộc phải chạy mã tương đương JavaScript do user tạo, hãy thiết kế **untrusted-code execution** trong isolated worker.

## 11. Template loader, include/import và path traversal

Template source không phải điểm duy nhất có thể bị client ảnh hưởng. **Tên template** hoặc **đường dẫn include** cũng cần được kiểm soát.

Ví dụ:

```python
# RỦI RO: client được chọn tên template/đường dẫn tự do.
template_name = request_json["template"]
html = environment.get_template(template_name).render(data=context)
```

Ngay cả khi mọi template đều là file có đuôi `.html`, giá trị `template_name` vẫn có thể:

- Chọn nhầm một mẫu nội bộ chỉ dành cho admin hoặc tenant khác;
- Khai thác cách loader phân giải path, namespace hoặc symlink nếu cấu hình có lỗi;
- Kích hoạt một template có custom filter/extension nhiều quyền hơn;
- Lấy mẫu ngoài thư mục được phép qua custom loader hoặc backend lưu template;
- Gây lộ tồn tại/tên mẫu qua lỗi hoặc thời gian phản hồi.

Giải pháp thường là dùng **template ID được server kiểm soát**, ánh xạ từ enum hoặc registry đã phân quyền:

```python
ALLOWED_VIEWS = {
    "receipt": "receipt.html",
    "status": "status.html",
}

view = request_json["view"]
template_name = ALLOWED_VIEWS.get(view)
if template_name is None:
    raise ValueError("Template không được phép")

html = environment.get_template(template_name).render(context)
```

Trong hệ thống thật, `context` phải là DTO đã được kiểm tra quyền, không phải toàn bộ `request` hoặc database model. Registry nhiều tenant cần kiểm tra template owner/tenant/version, không chỉ allowlist tên chung.

**Không chỉ dùng `basename()` hay regex xóa `../`** rồi tin rằng loader sẽ luôn ở đúng root. Cần xem behavior của loader cụ thể, normalization, namespace, symlink, đường dẫn Windows, include/import và cơ chế resolver khi tên template đến từ config/DB.

Một mẫu đáng tin còn có thể include một mẫu **không đáng tin** nếu loader kết hợp nhiều nguồn mà không phân tách namespace. Phải kiểm tra dependency graph và policy cho **mọi template được nạp**, không chỉ mẫu entrypoint.

## 12. Context data: càng ít object, sandbox càng dễ bảo vệ

Một anti-pattern là truyền nguyên domain object và service vào context:

```python
# KHÔNG NÊN cho untrusted template source nhìn thấy capability rộng.
html = template.render(
    request=request,
    session=session,
    current_user=user_entity,
    db=db_session,
    billing_service=billing_service,
    config=application_config,
)
```

Trong những object đó có thể có token, method cập nhật dữ liệu, relationship lazy-loading, secret, nội dung của tenant khác hoặc các đường truy cập mà developer không dự định hiển thị.

Thay vào đó, tạo **view model** chỉ chứa những dữ liệu cần render:

```python
def receipt_view_model(order, principal):
    # require_access phải kiểm tra quyền thật, không phải boolean từ request.
    require_access(principal, order, action="orders.read")
    return {
        "customer_name": str(order.customer_display_name),
        "order_code": str(order.public_code),
        "total_display": format_money(order.total_cents),
    }
```

Tiếp theo:

```python
context = receipt_view_model(order, principal)
html = environment.get_template("receipt.html").render(**context)
```

Kiểm tra DTO:

1. Không chứa secret, ORM session, request/session object, file handle, logger, service hoặc credential.
2. Chỉ chứa giá trị đã được phân quyền với **principal và tenant hiện tại**.
3. Hạn chế số phần tử collection và độ dài string trước render.
4. Không chứa callable hoặc object có thể thực thi method phức tạp, trừ khi policy được thiết kế/rà soát riêng.
5. Nếu có rich text, quy định rõ có cho phép HTML hay chỉ text, và xử lý đầu ra theo ngữ cảnh.

Việc làm phẳng context thành scalar/list giúp giảm bề mặt capability và tránh truy vấn DB bất ngờ trong quá trình render. Tuy nhiên, **dữ liệu tối thiểu vẫn có thể bị lộ** nếu gửi output cho sai recipient hoặc lưu cache key không theo tenant.

## 13. Custom filters, helpers và globals là cổng đặc quyền

Một sandbox có thể kiểm soát built-in, nhưng ứng dụng vô tình thêm một filter thực thi side effect:

```python
# Không nên cấp filter sau cho template source không tin cậy.
environment.filters["fetch_url"] = network_fetcher
environment.globals["lookup_invoice"] = privileged_invoice_service
```

Nguy cơ không chỉ là “truy cập được file hoặc mạng”; ngay cả một helper **chỉ đọc** cũng có thể là đường rò dữ liệu nếu nó chạy với quyền service account toàn hệ thống. Ví dụ `lookup_invoice(order_id)` có thể đọc đơn hàng tenant khác mà không áp principal policy.

Mỗi filter/helper cần trả lời:

- Có phải pure function trên dữ liệu đầu vào đã được cấp quyền không?
- Có side effect (DB update, email, file write, network call, cache invalidate) không?
- Có thể được gọi bằng input tùy ý hoặc tạo truy vấn tài nguyên ngoài quyền không?
- Có timeout, giới hạn kích thước, rate limit và logging an toàn không?
- Có khả năng nhận tên method/class/module/path và thực thi động không?
- Có thể trả object đặc quyền để template tiếp tục truy cập sâu không?

**Nguyên tắc tối thiểu:** với email/reports do editor/tenant tạo, ưu tiên filter thuần, xác định rõ input/output type và từ chối mọi capability không cần. Với template source không tin cậy, chỉ filter được allowlist cũng chưa đủ để xem sandbox đã an toàn nếu engine, loader và runtime còn khả năng ngoài policy.

## 14. CPU, RAM, recursion và output: sandbox ngôn ngữ chưa đủ

Một template không có bất kỳ lời gọi hệ điều hành nào vẫn có thể tốn tài nguyên lớn:

- Lặp qua danh sách rất lớn;
- Lồng nhiều vòng lặp hoặc macro đệ quy;
- Thao tác string/collection tạo object lớn;
- Gây nhiều lần truy cập property hoặc lazy DB query;
- Include/import hoặc render lặp nhiều partial;
- Tạo HTML/email/PDF output cực dài;
- Kích hoạt việc ghi log quá nhiều khi phát sinh lỗi.

Vì vậy cần **resource budget** rõ ràng:

| Tài nguyên | Chỗ giới hạn | Ví dụ chính sách |
| --- | --- | --- |
| Template source bytes | API/registry trước compile | Giới hạn dung lượng template theo chức năng |
| Cấu trúc template | Parser/AST/policy | Giới hạn tag, depth, include count, macro recursion nếu engine hỗ trợ |
| Context data | Service trước render | Giới hạn số record, độ dài text, field được expose |
| Render wall time | Worker/process supervisor | Kill worker khi quá thời hạn |
| CPU và RAM | OS container/cgroup/quota | Hạn mức riêng cho rendering job |
| Output bytes | Streaming/output layer | Ngắt khi kết quả vượt giới hạn |
| Concurrency | Queue/rate limit | Giới hạn job đồng thời và tenant quota |
| File/network | OS sandbox | Không cấp nếu nghiệp vụ không cần |

**Tránh nhầm lẫn:** một `timeout` ở HTTP request chưa chắc dừng được engine đang chạy CPU bound trong cùng process. Thread cancellation hoặc future timeout có thể chỉ ngừng chờ kết quả, không giết thread hoặc thu hồi mọi tài nguyên. Khi cần chạy source không tin cậy, worker process riêng dễ giới hạn và terminate hơn.

Nếu kết quả render đi tiếp vào PDF converter, email sender hoặc browser, **mỗi tầng sau** lại có giới hạn tài nguyên và rủi ro tương ứng. Ví dụ PDF renderer có thể tải URL hoặc file resource, nên không thể chỉ kiểm tra Jinja/Twig mà bỏ qua tầng xuất PDF.

## 15. Sandbox ngoài process: giải pháp khi phải nhận template source không tin cậy

Đối với nền tảng cho phép khách hàng tự tạo template, threat model có thể đòi hỏi chạy source không tin cậy. Trong trường hợp này, **engine sandbox trong tiến trình API có credential rộng là chưa đủ**.

Một kiến trúc tham khảo:

```mermaid
flowchart LR
    A["API: auth + quyền + validation"] --> B["Template registry / approved version"]
    B --> C["Job queue: source + DTO tối thiểu"]
    C --> D["Isolated renderer worker"]
    D --> E["No app secrets, limited file/network"]
    E --> F["Output bounded + validation"]
    F --> G["Authorized storage / recipient"]
```

**Các kiểm soát quan trọng**:

1. **Process identity riêng:** worker không chạy bằng identity có quyền truy cập database toàn hệ thống hoặc secret của API.
2. **Filesystem riêng:** chỉ mount template artifact, dữ liệu input cần thiết và thư mục output; ưu tiên read-only cho input, thư mục tạm riêng, không mount filesystem host nhạy cảm.
3. **Network deny by default:** nếu email template không cần kết nối ra ngoài, worker không nên truy cập Internet hoặc nội bộ; hạn chế SSRF từ helpers/resource loading.
4. **Credentials tối thiểu:** không đưa token API, database URL, cloud credentials và full environment của application server cho worker.
5. **Engine policy:** tắt/giới hạn unsafe attributes, functions, filters, loaders, template includes theo khả năng engine.
6. **Quota:** CPU, RAM, time, process count, output bytes, số job đồng thời, giới hạn tenant.
7. **Vòng đời:** worker context và temporary files được cách ly; không giữ global state của tenant A khi xử lý tenant B.
8. **Artifact integrity:** job tham chiếu **template version đã được phép chạy**, không chỉ tên template được sửa trực tiếp.
9. **Output boundary:** chỉ chủ sở hữu/tenant được quyền xem bản render; kiểm tra output trước khi gửi email, hiển thị HTML hoặc tạo PDF.
10. **Giám sát:** lưu event ID, template version, outcome, resource usage và reason code mà không ghi bí mật.

Container không tự động là sandbox bảo mật hoàn chỉnh. Cần xem xét cấu hình user, privileged mode, capabilities, mounts, namespaces, seccomp/AppArmor/SELinux, network và kernel. Với nhu cầu cô lập mạnh, có thể cần worker bằng VM/microVM; lựa chọn dựa trên khả năng attacker và mức nhạy cảm dữ liệu.

**Một ngoại lệ kiến trúc quan trọng:** Nếu công cụ chỉ cần vài placeholder và format đơn giản, xây hệ thống có **template grammar hạn chế** còn tốt hơn chạy một engine nhiều quyền trong sandbox phức tạp. Không thêm độ linh hoạt vượt yêu cầu nghiệp vụ.

## 16. Template registry, approval và phân quyền đa tenant

Một ứng dụng có thể có quy trình:

```text
Draft → Review → Approved → Published → Revoked
```

Mỗi trạng thái có người và hành động được phép khác nhau. Cần bảo vệ:

| Hành động | Policy cần kiểm tra |
| --- | --- |
| Tạo draft | `templates.create` trong tenant |
| Chỉnh sửa source | `templates.update` với owner/tenant |
| Xem bản nháp | Quyền đọc draft và dữ liệu preview |
| Phê duyệt/publish | Vai trò chuyên biệt; không tự duyệt từ request |
| Chạy render | `templates.render` trên version hợp lệ |
| Đọc dữ liệu để bind | Object-level/tenant read policy |
| Xem output/email preview | Quyền với job và người nhận |
| Thu hồi | Quyền quản trị; job/cache không chạy lại version đã thu hồi |

Đừng tin một trường JSON như `"approved": true` hoặc header `X-Tenant-Id` do client gửi như bằng chứng quyền. Template registry phải ghi owner, tenant, version, trạng thái và nguồn phê duyệt trong storage có kiểm soát.

**Vấn đề race và cache:** Khi preview dùng version 5 nhưng job nền lại nạp “latest template” là version 6 do editor khác sửa, nội dung thực thi có thể khác với bản đã duyệt. Cần dùng content hash/version bất biến trong job, kiểm tra trạng thái publish lúc cấp lệnh theo policy và định nghĩa cách xử lý khi version bị thu hồi.

Với nhiều tenant, cache key của compiled template và output phải chứa đủ định danh **tenant, template ID, version, engine/policy version** để không dùng nhầm template hoặc dữ liệu. Tất cả thông tin nhạy cảm trong log/preview cũng phải kiểm tra quyền, không chỉ trang tạo template.

## 17. Second-order injection, double rendering và nguồn dữ liệu gián tiếp

Một lỗi thường khó thấy vì code ban đầu đã dùng parameterized SQL:

```text
Bước 1:
  POST /cms/content lưu chuỗi "welcomeText" vào database như data.
  SQL dùng prepared statement → không có SQL injection tại lúc lưu.

Bước 2:
  Job tạo email lấy welcomeText từ database.

Bước 3:
  Job làm: from_string("Xin chào " + welcomeText).render(context)
  → welcomeText giờ nằm trong template source, có thể trở thành SSTI.
```

Đây là **second-order template injection**: dữ liệu vô hại ở lúc lưu trở nên nguy hiểm khi **lần sử dụng sau** biến nó thành chương trình template.

Một lỗi khác là **double rendering**:

```python
# Lượt 1: user content là dữ liệu.
first_pass = trusted_template.render(message=user_text)

# Lượt 2: dữ liệu đã nằm trong output và bị parse lại như template source.
final = environment.from_string(first_pass).render(other_context)
```

Không dùng lần render thứ hai để “xử lý placeholder còn sót” nếu nội dung vòng trước có dữ liệu không tin cậy. Nếu cần hai tầng composition, hãy dùng **include/macro/template inheritance từ nguồn tin cậy** hoặc mô hình dữ liệu tường minh, không parse lại HTML đã chứa user data.

Những nguồn cần rà soát:

- Trường “title”, “description”, “email body” trong database;
- User-generated rich text hoặc comment;
- API đối tác gửi HTML/text;
- Cấu hình marketing/import từ spreadsheet;
- Report template lưu ở object storage;
- Template do AI hoặc automation sinh ra;
- Đầu ra của một template khác;
- Translation/i18n string có chứa placeholder;
- Template partial lấy theo ID từ registry do tenant quản lý.

Không gắn nhãn “trusted” cho dữ liệu chỉ vì nó **đã nằm trong database hoặc file cấu hình**.

## 18. Kiểm toán và log: không để sandbox trở thành kênh rò bí mật

Một event render có thể ghi:

```json
{
  "event": "template.render",
  "templateId": "mail-014",
  "templateVersion": 7,
  "tenantId": "tenant-a",
  "renderJobId": "render-981",
  "outcome": "denied",
  "reasonCode": "DISALLOWED_TEMPLATE_CAPABILITY"
}
```

Các thông tin này phải được **xác minh tại service**. Không cho client gửi outcome, scope hoặc template ownership như một sự thật tin cậy.

Gợi ý logging:

- Ghi event type, template ID/version, tenant đã xác minh, engine/policy version, thời gian, resource usage và error code.
- Không ghi toàn bộ context (thường có dữ liệu cá nhân), secret, session token, database credentials hoặc host objects.
- Không trả stack trace, đường dẫn file nội bộ, class name nhạy cảm, source code đặc quyền hoặc template loader location qua response.
- Nếu lưu source template để điều tra, áp quyền đọc, retention, versioning và kiểm soát secret; có thể dùng hash/tham chiếu version trong log thường.
- Phân biệt policy denial, syntax error, template không tồn tại, timeout, output quá lớn và engine unavailable trong monitoring.
- Không “fail open” bằng cách chạy lại template với **sandbox disabled** khi render lỗi.
- Không tự đổi sang template engine khác ít hạn chế hơn khi sandbox từ chối biểu thức.

Error message người dùng nên rõ ràng về **quyền hoặc tính hợp lệ của mẫu** nhưng không tiết lộ thông tin có thể giúp truy vấn sâu vào runtime nội bộ. Luồng phê duyệt có thể cung cấp báo cáo lint/validation chi tiết cho editor đã có quyền, tách khỏi phản hồi public.

## 19. Ma trận ngộ nhận cần tránh

| Ngộ nhận | Vì sao sai | Phòng vệ phù hợp |
| --- | --- | --- |
| “Đã bật sandbox thì template nào cũng an toàn” | Engine/version/extension có thể có khả năng ngoài policy và DoS | Threat model, update, test, isolated worker khi cần |
| “HTML escape chặn SSTI” | Source vẫn được engine diễn giải trước khi escape output | Không ghép dữ liệu thành source; binding |
| “Sandbox tự động ngăn XSS” | Template có thể đưa HTML chưa escape vào output | Autoescape và output encoding đúng context |
| “Đầu vào nằm trong DB là trusted” | Có thể do user lưu và sau này nạp như source | Kiểm tra provenance, version/approval |
| “Không cho dùng từ khóa import là đủ” | Ngôn ngữ, method, extension, filter còn nhiều capability | Policy toàn diện, AST/grammar, host access controls |
| “Chỉ bind dictionary là không còn rủi ro” | Dictionary có thể chứa object/service hoặc data ngoài tenant | DTO tối thiểu, authorization |
| “Jinja2 sandbox là OS container” | Sandbox hoạt động trong interpreter/process | Worker identity, filesystem/network/quota |
| “Chỉ một số filter được bật thì không thể lộ dữ liệu” | Filter/helper có thể có side effect hoặc đọc DB | Audit từng callable và quyền |
| “Template loader chỉ đọc file .html nên an toàn” | Path, namespace, symlink, include và permission vẫn quan trọng | ID allowlist, loader scope, versioning |
| “Một timeout HTTP sẽ dừng template đang lặp” | Có thể chỉ hủy việc chờ, engine vẫn chạy | Process-level timeout/kill và quota |
| “Preview của tenant A không cần quyền” | Preview có thể dùng data thật, bị cache và chia sẻ | Owner/tenant scope, DTO, isolation |
| “Liquid/Mustache logic ít nên không thể bị lạm dụng” | Custom helpers/partials và resource exhaustion vẫn tồn tại | Kiểm tra implementation, capabilities, quotas |
| “Bị lỗi sandbox thì chạy retry không sandbox” | Chính là fail-open vào vùng nhiều quyền hơn | Fail closed, audit/alert |

## 20. Bộ kiểm thử engine sandbox và template injection

Thực hiện trên **môi trường kiểm thử được phép**, dùng fixture giả và không đưa secret thật vào context. Với template source do user tạo, nên chạy test trong worker được cô lập. Kiểm thử phải chứng minh cả **source integrity**, **policy enforcement** và **khả năng cách ly**.

| Ca kiểm thử | Dữ liệu hoặc hành vi | Kết quả kỳ vọng |
| --- | --- | --- |
| Template trusted + data bình thường | `name="Alice"` | Render đúng, không đổi source |
| Data chứa ký hiệu template | `name="{{ 7 * 7 }}"` | Hiển thị như data, không thực thi lượt hai |
| Data chứa HTML | Chuỗi giống markup | HTML autoescape trong ngữ cảnh phù hợp |
| Filter `safe`/raw HTML | User-controlled rich text | Không bypass output policy |
| Template source do request | Gửi field `templateSource` trái quyền | Bị từ chối trước khi compile/render |
| Biểu thức không được phép | Template thử dùng attribute/method ngoài policy | Sandbox từ chối |
| Custom function đặc quyền | Gọi helper không nằm trong allowlist | Không được đăng ký/không gọi được |
| Host object leakage | Context vô tình chứa DB/service object | Test contract phát hiện, không lộ khả năng |
| Include ngoài thư viện | Chọn partial nội bộ khác tenant | Bị từ chối |
| Template path bất thường | Relative path, traversal-like name | Không mở tài nguyên ngoài namespace |
| Tenant khác | User A dùng template/preview của B | Authorization từ chối |
| Version đã thu hồi | Job gọi template version revoked | Không thực thi trái policy |
| Cache scope | A/B xen kẽ cùng template name | Không dùng nhầm template/context |
| String cực dài | Dữ liệu render dài ngoài giới hạn | Input/output limits hoạt động |
| Vòng lặp nhiều lần | Collection lớn hoặc template lặp sâu | Job bị giới hạn CPU/thời gian |
| Macro/include lồng sâu | Phụ thuộc đệ quy hoặc vòng lặp include | Bị engine/policy/resource limit chặn |
| Output quá lớn | Template sinh nhiều MB text | Streaming/output quota chặn |
| Worker có fake secret | Inject environment variable giả ở API worker | Rendering worker không thấy secret ngoài allowlist |
| Network/file access | Template/helper thử capability không cho phép | OS/engine policy chặn |
| Error handling | Sandbox policy violation | Fail closed, không chạy fallback engine |
| Log và stack trace | Exception từ filter hoặc render | Không lộ secret/path/host object |
| Double render | Đầu ra lượt một chứa ký hiệu template | Không đưa output vào parser lượt hai |
| Engine upgrade | Nâng Jinja/Twig/extension | Regression policy test vẫn PASS |
| Output tới browser | HTML đặt vào DOM | XSS controls và CSP theo ứng dụng |
| Output tới PDF/email | Renderer tải URL hoặc resources | Protocol/network/file restrictions độc lập |

### Kiểm tra dữ liệu không được parse lại thành template

Với ví dụ Jinja2 ở mục 6, một test quan trọng:

```python
def test_input_is_data_not_template_source():
    html = render_receipt(
        customer_name="{{ 7 * 7 }}",
        order_code="ord-123"
    )
    # Ký hiệu template nằm trong dữ liệu được render, không trở thành 49.
    assert "{{ 7 * 7 }}" in html
    assert "<p>Mã đơn: ord-123</p>" in html
```

Đây là test về **source/data boundary** với dữ liệu minh họa, không phải bằng chứng tổng quát sandbox không thể bị vượt qua. Cần thêm test về policy gọi method, include/loader, custom filters, authorization và worker isolation.

### Test capability nên quan sát điều gì?

Với chức năng cho editor cấu hình template, hãy có test mẫu đòi một **capability giả được cấm** (ví dụ một function được đăng ký trong test mà chính sách không cho phép). Xác nhận việc compile/render **bị từ chối** và capability **không được gọi**. Điều này tốt hơn chỉ kiểm tra HTTP trả lỗi, vì một renderer có thể thực hiện side effect trước khi trả exception.

Với worker riêng, test không chỉ kiểm tra template output. Hãy xác minh process thực tế chạy với user ít quyền, không thấy app secret, không truy cập network/file ngoài vùng cho phép, và kết thúc khi vượt hạn mức. Không kết luận isolation chỉ dựa trên một cờ cấu hình trong code.

## 21. Tình huống thực hành: email template do tenant tự soạn

Một nền tảng SaaS cho phép tenant tạo email thông báo. API hiện tại:

```python
# KHÔNG AN TOÀN: minh họa thiết kế có nhiều ranh giới sai.
template_text = request_json["template"]
tenant_id = request_json["tenantId"]

html = jinja_environment.from_string(template_text).render(
    customer=full_customer_entity,
    invoice=invoice_entity,
    request=request,
    database=database_session,
    config=app_config,
)
send_email(html, recipient=request_json["recipient"])
```

Hệ thống chạy renderer trong cùng web process có database credentials của toàn bộ tenant. Template được lưu vào DB với parameterized SQL và phía frontend có một regex cấm từ khóa `import`. Developer cho rằng đã an toàn vì Jinja2 có autoescape.

**Yêu cầu:** phân tích lỗi, đề xuất thiết kế theo hai mức: (A) editor chỉ sửa text/placeholder; (B) sản phẩm thật sự cần template source linh hoạt.

### Gợi ý lời giải

**Vấn đề hiện tại:**

1. `template_text` đến trực tiếp từ request và trở thành **template source**. Regex cấm một từ khóa không phải một sandbox hoàn chỉnh.
2. Autoescape bảo vệ một số ngữ cảnh **đầu ra HTML**, không ngăn template source thực thi expression hay gọi capability.
3. `full_customer_entity`, `invoice_entity`, `request`, `database_session` và `app_config` làm lộ nhiều dữ liệu/capability không cần thiết trong render context.
4. `tenant_id` do client gửi chưa chứng minh quyền. Có nguy cơ đọc dữ liệu B và gửi cho người nhận khác tenant.
5. `recipient` do client tự chọn có thể thành kênh gửi dữ liệu sai đối tượng. Cần policy người nhận và quyền gửi email.
6. Render trong cùng web process có quyền rộng làm tăng tác động nếu engine có bug hoặc custom helper không an toàn.
7. Việc lưu bằng prepared statement chỉ chống SQL injection ở lúc ghi DB, không giải quyết **SSTI ở lúc render**.
8. Không có giới hạn CPU/memory/output hoặc policy template version/approval rõ ràng.

**Mức A — text + placeholder được giới hạn:**

```text
POST /tenant-email-template { templateId, subjectText, bodyParts }
  -> authenticate + authorize templates.update
  -> parse schema với placeholder IDs trong allowlist
  -> lưu dữ liệu cấu trúc, không nhận template expression tùy ý
  -> khi gửi: load mẫu trusted + context DTO đã phân quyền
  -> bind text vào placeholder, autoescape HTML
  -> kiểm tra recipient thuộc phạm vi được phép
  -> bounded output + audit
```

Ví dụ các placeholder được phép: `customer_name`, `order_code`, `total_display`. Nếu editor muốn thêm một “field động”, phải chọn từ registry trường do server phê duyệt. Không nhận biểu thức tự do kiểu `object.method(...)`.

**Mức B — template source do tenant tự tạo:**

```text
Template upload/edit
  -> owner/tenant validation
  -> lint, policy check, version và approval
  -> sandbox policy theo engine (tag/filter/function/host API)
  -> render job mang source/version bất biến + DTO tối thiểu
  -> isolated worker: no app secrets, file/network deny, CPU/RAM/time quotas
  -> output size/HTML policy + recipient authorization
  -> audit + lưu output theo tenant + có đường revoke
```

Ở mức B, cần cập nhật/pin phiên bản engine và kiểm thử policy, tránh host-object exposure, loader ngoài phạm vi và các custom filters có side effect. Sandbox trong engine là một lớp, **không thay** isolation worker và quyền OS/network cho template không tin cậy.

**Ca test tối thiểu**: ký hiệu `{{ 7 * 7 }}` trong **text dữ liệu** không bị thực thi; template gọi capability cấm bị từ chối; include template tenant B bị chặn; context không có secret; render bị terminate khi vượt quota; template version revoked không được chạy; email không gửi đến recipient ngoài quyền; HTML data được encode đúng; A không truy cập preview của B.

## Ghi nhớ

**Engine sandbox là cơ chế giới hạn khả năng của ngôn ngữ template, không phải giấy phép đưa mọi nguồn template không tin cậy vào process đặc quyền.** Phòng vệ tốt nhất là giữ **template source đáng tin và cố định**, truyền input qua **render context/binding**, dùng DTO tối thiểu và **HTML autoescaping đúng context**. Nếu business cho phép tạo template source, hãy kiểm soát tag/filter/function/host object/loader theo **policy deny-by-default**, gắn với approval/version/tenant rights, giới hạn CPU/RAM/output và khi cần thì render trong **isolated worker ít quyền, không có secret và network/file access ngoài nhu cầu**. Kiểm thử cả SSTI, XSS, second-order/double rendering, capability bypass, resource exhaustion, cache leakage và authorization để giữ nguyên ranh giới từ **dữ liệu → template source → engine → output → người nhận**.

