# Không truyền secret vào context: Giới hạn dữ liệu và quyền của template engine

## 1. Vì sao template context có thể trở thành nơi làm lộ secret?

**Template engine** kết hợp một **template** (khuôn mẫu có cú pháp như biến, vòng lặp hoặc điều kiện) với một **render context** (tập dữ liệu và đối tượng được cung cấp cho quá trình render) để tạo HTML, email, tài liệu hoặc văn bản khác.

Ví dụ template email:

```jinja2
<p>Xin chào {{ customer_name }}!</p>
<p>Đơn hàng {{ order_number }} đã được xác nhận.</p>
```

Khi server cung cấp `customer_name="Lan"` và `order_number="D-1042"`, template dùng các giá trị ấy để tạo nội dung. Nhưng nếu server vô tình đưa thêm `database_password`, `api_key`, `session_secret` hoặc cả đối tượng cấu hình ứng dụng vào context, template có thể có **đường truy cập tới bí mật** không cần thiết cho việc hiển thị.

Một ví dụ thiết kế rủi ro:

```python
# KHÔNG AN TOÀN nếu source template có thể do người ngoài sửa.
template_source = user_supplied_template

html = env.from_string(template_source).render(
    customer_name=customer.name,
    order_number=order.number,
    api_key=service_api_key,
    app_config=application_config,
)
```

Trong một engine hỗ trợ tra cứu biến bằng cú pháp `{{ ... }}`, template do người dùng kiểm soát có thể chỉ cần tham chiếu **tên biến đã được truyền** để đưa một giá trị vào kết quả render. Không cần có khả năng vượt sandbox hoặc thực thi lệnh hệ điều hành mới gây rò rỉ.

**Nguyên tắc trung tâm: không đưa secret vào template context nếu chức năng render không cần và không được phép xuất secret đó.** Thực hiện **data minimization trước khi render**, thay vì phụ thuộc vào việc che chuỗi sau render hoặc tin rằng template chắc chắn không nhắc đến biến bí mật.

Bài thuộc chương **Template injection** trong module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module nghiên cứu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi ở SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng các phương pháp tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Bài này tập trung vào **bí mật và quyền được cung cấp qua render context**, một lớp giảm tác động quan trọng nhưng **không thay thế việc ngăn template injection ngay từ nguồn**.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **template source**, **render context**, **global variables**, **helpers/filters** và **kết quả render**.
2. Giải thích vì sao một template không đáng tin cậy có thể làm lộ secret mà không cần sandbox escape.
3. Phân loại dữ liệu nào **được phép hiển thị** và dữ liệu/đối tượng nào **không bao giờ nên vào context**.
4. Tạo **DTO/view model allowlist** chỉ có field cần thiết thay vì truyền toàn bộ domain object, request hoặc config.
5. Xử lý secret ở **tầng service đáng tin cậy bên ngoài template**, kiểm soát capability của helper và runtime.
6. Kiểm thử rò rỉ qua output, errors, logs, cache, email, client hydration, include/partial và template globals.
7. Phân biệt giải pháp bảo vệ secret với chống SSTI, authorization, HTML escaping, sandboxing và quản trị tài nguyên.

## 2. Render context là một phần của ranh giới tin cậy

Một template engine có thể nhận nhiều loại đầu vào:

- **Template source:** tệp HTML/email do developer viết, tệp CMS, template do khách hàng tùy chỉnh hoặc đoạn được tạo động.
- **Variables trong context:** `name`, `order`, `invoice`, `recipient`, `settings`.
- **Globals:** đối tượng/biến tự có trong môi trường render mà không cần truyền từng lần.
- **Filters/helpers/functions:** những hàm chuyển định dạng, lookup tài nguyên, truy vấn DB hoặc thực hiện hành động.
- **Loader/includes:** khả năng nạp template khác, đôi khi theo đường dẫn hoặc tên được tính động.
- **Runtime:** quyền của tiến trình, file, environment, network, secret manager và những dịch vụ mà engine có thể tiếp cận.
- **Output sink:** HTML, email, PDF, log, JSON, HTML attribute, JavaScript hoặc một template khác.

Khi dùng template do người ngoài kiểm soát, cần trả lời: **template được quyền nhìn thấy những giá trị nào và có thể gọi những thao tác nào?**

```mermaid
flowchart TD
    A["Người dùng / đối tác / nội dung CMS"] --> B["Template hoặc dữ liệu chưa tin cậy"]
    C["Application service"] --> D["Domain object, request, config, secret"]
    D --> E{"Chọn dữ liệu cho view"}
    E -->|"Truyền nguyên object/config"| F["Render context quá rộng"]
    E -->|"Allowlist trường công khai"| G["View DTO tối thiểu"]
    B --> H["Template engine"]
    F --> H
    G --> H
    I["Globals, helpers, loader, runtime"] --> H
    H --> J["HTML / email / artifact / log"]
    J --> K{"Ai đọc được kết quả?"}
    K --> L["Người nhận, hệ thống ngoài, cache, client"]
```

**Không nên coi context là “biến cục bộ vô hại”.** Trong nhiều engine, template có thể truy cập thuộc tính object, một số method, helper hoặc cấu trúc lồng nhau. Nếu context chứa một đối tượng quá giàu quyền, diện tích dữ liệu mà template có thể quan sát hoặc tác động có thể lớn hơn nhiều so với các biến hiện lên trong template hiện tại.

## 3. Có hai tình huống đe dọa khác nhau

### 3.1. Template source đáng tin, dữ liệu chưa tin cậy

Ví dụ developer kiểm soát tệp `receipt.html`, còn khách hàng chỉ nhập `displayName`. Thiết kế thông thường là:

```python
template = env.get_template("receipt.html")  # tên tệp cố định
html = template.render(display_name=customer_input)
```

Nếu `display_name` là dữ liệu đơn thuần và engine render **như giá trị**, chuỗi chứa cú pháp như `{{ something }}` không mặc nhiên trở thành template source mới. Tuy nhiên đầu ra vẫn cần **escaping theo ngữ cảnh** để tránh XSS nếu là HTML.

Mấu chốt: **không biên dịch dữ liệu thành template lần thứ hai**. Nếu sau render có bước `from_string` hoặc tương đương trên nội dung người dùng, ranh giới thay đổi.

### 3.2. Template source bị người ngoài kiểm soát

Ví dụ một hệ thống cho khách hàng tự tạo email template, hoặc CMS lưu một phần template mà người dùng có quyền sửa. Khi đó các biến trong context trở thành **những dữ liệu mà tác giả template có thể tìm cách sử dụng** theo tính năng engine.

```python
# Nguy hiểm: template_source là nguồn do đối tác có thể sửa.
html = env.from_string(template_source).render(
    public_name=customer.public_name,
    internal_account=customer,
    mail_api_key=mail_api_key,
)
```

Nếu engine cho template truy cập `mail_api_key`, một template không đáng tin không cần “khai thác RCE” để khiến bí mật xuất hiện trong nội dung email. Nếu template có thể truy cập thêm method/helper hoặc đối tượng ứng dụng, mức ảnh hưởng còn có thể lớn hơn.

| Tình huống | Rủi ro chính | Biện pháp then chốt |
| --- | --- | --- |
| Template do developer kiểm soát, data từ user | XSS/output injection nếu escaping sai | Template cố định, variable binding, output encoding đúng context |
| Template source do user/đối tác sửa | SSTI hoặc đọc context ngoài ý định | Không biên dịch template tự do nếu có thể; schema hẹp, context tối thiểu |
| Template được nạp từ database | Second-order template injection | Xem quyền sửa template và nguồn lưu trữ; không coi bản ghi DB là trusted code |
| Template có globals/helper giàu quyền | Lộ dữ liệu hoặc thao tác vượt quyền | Giới hạn/kiểm tra helper và globals |
| Môi trường render chứa secret | SSTI có thể lan sang runtime | Isolate renderer, loại secret và quyền không cần |
| Kết quả render đưa cho browser/email | Rò rỉ trực tiếp hoặc XSS | Phân quyền người nhận, output safety và cache scope |

**Hai lớp bảo vệ bổ sung:** không đưa secret vào context giúp giảm mức lộ nếu template bị kiểm soát; **không cho dữ liệu không tin cậy trở thành template source** mới là phòng vệ cốt lõi chống SSTI ở chỗ tạo template.

## 4. Những loại secret và dữ liệu nhạy cảm không nên truyền vào template

### 4.1. Secret hạ tầng và tài khoản máy

Những ví dụ rõ ràng:

- Database password và connection string có chứa mật khẩu.
- API key, bearer token, OAuth refresh token, private key và signing key.
- SMTP password, cloud access key, service-account credential.
- Session signing/encryption secret, JWT signing key, webhook secret.
- Secret manager client có quyền đọc nhiều bí mật.
- Runtime environment chứa credential và thông tin cấu hình đặc quyền.
- Service-to-service token cấp quyền gọi API nội bộ.
- Tài khoản quản trị hoặc khóa dùng để xuất bản, xóa hay thanh toán.

**Một template hiển thị hóa đơn thường không cần biết bí mật nào trong danh sách trên.** Nếu một chức năng cần gửi email, phần gọi mail service dùng credential ở **service layer**, không nên chuyển SMTP/API key vào template.

### 4.2. Dữ liệu nhạy cảm của người dùng

Không chỉ “secret” dạng password mới cần bảo vệ. Context còn có thể chứa:

- Thông tin định danh hoặc tài chính ngoài phạm vi người nhận.
- Số điện thoại, địa chỉ, hồ sơ nội bộ, ghi chú riêng.
- Thông tin tenant hoặc khách hàng khác.
- Kết quả kiểm tra rủi ro/điểm tín dụng, trạng thái kiểm duyệt.
- Session state, token CSRF, audit metadata, policy nội bộ.

Một giá trị có thể **không phải secret hạ tầng** nhưng vẫn **không được phép công khai cho người nhận hiện tại**. Vì vậy phải có cả **data minimization** lẫn **authorization theo người xem và trường dữ liệu**.

### 4.3. Đối tượng có quyền cao nguy hiểm hơn một string

Ngay cả khi không trực tiếp chứa mật khẩu, những đối tượng sau có thể tạo đường truy cập tới dữ liệu hoặc quyền:

```text
request / session / application / app_config
database_session / repository / orm_entity
secret_manager / http_client / cloud_sdk
service_container / dependency_injector
file_storage / admin_client / logger
```

Tùy engine, object có thể bộc lộ các thuộc tính, quan hệ lồng nhau hoặc method. **Tránh chuyển nguyên đối tượng** khi template chỉ cần 2–3 trường hiển thị.

Ví dụ không phù hợp:

```python
html = env.get_template("profile.html").render(
    user=full_user_record,       # có thể gồm trường nội bộ
    request=request,             # có thể chứa header/cookie
    app=application,             # có thể truy cập config/services
    config=application_config,   # có thể gồm secret
)
```

Một lựa chọn an toàn hơn là chuyển **view model thuần dữ liệu**, ví dụ `display_name` và `public_bio` đã được kiểm tra quyền.

## 5. Quy tắc vàng: allowlist field, không blacklist tên secret

Một mẫu sai:

```python
# Không nên lấy toàn bộ record rồi chỉ xóa vài key.
context = dict(user_record)
context.pop("password", None)
context.pop("api_key", None)
html = template.render(context)
```

Vì sao chưa đủ?

1. Bản ghi có thể có `password_hash`, `refresh_token`, `secret_note` hoặc một field mới chưa được biết.
2. Một thuộc tính lồng nhau có thể chứa bí mật mà bộ lọc phẳng bỏ qua.
3. Field được thêm trong tương lai có thể tự được truyền vào template mà không có review bảo mật.
4. Người dùng có thể không có quyền xem **một trường không phải secret hệ thống**.
5. Object reference hoặc helper trong context có thể giúp truy cập dữ liệu từ nơi khác.

**Allowlist** hoạt động ngược lại: chỉ đưa vào đúng các giá trị được định nghĩa từ trước cho nghiệp vụ và người nhận.

```python
view = {
    "display_name": user.public_display_name,
    "public_bio": user.public_bio,
}
html = template.render(view=view)
```

Hai field có thể dễ kiểm tra khi review, và việc thêm field nhạy cảm vào database **không tự mở rộng context**.

### “Dùng DTO” chưa đủ nếu DTO chứa object sống

Một DTO có kiểu không nên giữ tham chiếu tới entity/database session hoặc một object tùy ý với property/method động. Với template không đáng tin, ưu tiên cấu trúc dữ liệu **thuần và tối thiểu**: string, number, boolean, danh sách và mapping giới hạn trường. Tránh callable, service object, ORM relationship có lazy load, request/session và object có side effect khi đọc thuộc tính.

Nếu DTO lồng nhau, áp dụng allowlist **từng cấp**; không đơn giản làm `dict(entity.__dict__)` hoặc `vars(entity)` rồi đưa vào render.

## 6. Ví dụ Python/Jinja2: context trước và sau khi sửa

### 6.1. Thiết kế dễ rò rỉ

```python
import os
from jinja2 import Environment

env = Environment()

def render_custom_receipt(untrusted_template: str, user, order) -> str:
    return env.from_string(untrusted_template).render(
        user=user,
        order=order,
        db_url=os.environ.get("DATABASE_URL"),
        mail_key=os.environ.get("MAIL_API_KEY"),
    )
```

Ở thiết kế này:

- `untrusted_template` trở thành **template source**.
- `db_url` và `mail_key` là **bí mật không có lý do nghiệp vụ để xuất hiện trong hóa đơn**.
- Hai object `user` và `order` có thể chứa field riêng hoặc quan hệ dữ liệu mà template không nên đọc.
- `Environment()` không tự tạo ranh giới bảo mật giữa tác giả template và các biến đã truyền.
- Nếu template được gửi cho người nhận hoặc lưu cache/log, bí mật có thể ra khỏi hệ thống.

Đừng sửa lỗi bằng cách bật HTML autoescaping rồi giữ nguyên context. **Escaping bảo vệ cú pháp HTML**; nó không làm giá trị secret bị che hoặc cấm template tham chiếu secret.

### 6.2. Thiết kế dùng template cố định và view DTO

Giả sử một ứng dụng quản lý hóa đơn dùng template do developer kiểm soát. Ví dụ sau sử dụng Jinja2 standalone và trường hiển thị do server chọn.

```python
from dataclasses import dataclass
from decimal import Decimal
from jinja2 import (
    Environment,
    FileSystemLoader,
    StrictUndefined,
    select_autoescape,
)

@dataclass(frozen=True)
class Invoice:
    id: str
    tenant_id: str
    owner_id: str
    customer_display_name: str
    total_amount: Decimal
    currency: str
    internal_note: str

@dataclass(frozen=True)
class Actor:
    user_id: str
    tenant_id: str

def build_public_invoice_view(invoice: Invoice, actor: Actor) -> dict:
    # Policy minh họa: chỉ chủ sở hữu trong cùng tenant được xem.
    if (
        invoice.tenant_id != actor.tenant_id
        or invoice.owner_id != actor.user_id
    ):
        raise PermissionError("Invoice not accessible")

    # Các trường được đưa ra đều có mục đích hiển thị.
    return {
        "invoice_id": invoice.id,
        "customer_name": invoice.customer_display_name,
        "amount": format(invoice.total_amount, "f"),
        "currency": invoice.currency,
    }

env = Environment(
    loader=FileSystemLoader(
        "/srv/app/trusted-templates",
        followlinks=False,
    ),
    autoescape=select_autoescape(["html", "xml"]),
    undefined=StrictUndefined,
)

def render_invoice(invoice: Invoice, actor: Actor) -> str:
    view = build_public_invoice_view(invoice, actor)
    template = env.get_template("invoice.html")
    return template.render(invoice=view)
```

Giả sử `invoice.html` nằm trong thư mục **chỉ developer/deploy pipeline đáng tin cậy có quyền sửa**:

```jinja2
<h1>Hóa đơn {{ invoice.invoice_id }}</h1>
<p>Khách hàng: {{ invoice.customer_name }}</p>
<p>Số tiền: {{ invoice.amount }} {{ invoice.currency }}</p>
```

Điểm đáng chú ý:

1. **Template source cố định:** client không quyết định một đoạn Jinja2 được biên dịch.
2. **Context tối thiểu:** chỉ một mapping `invoice` chứa bốn giá trị có mục đích hiển thị.
3. **Phân quyền trước render:** kiểm tra tenant và owner trước khi xây view. Đây là chính sách minh họa; một ứng dụng có chia sẻ hóa đơn hoặc role kế toán cần ACL thích hợp hơn.
4. **Không đưa secret vào context:** `internal_note` và các service credential không có trong mapping.
5. **HTML autoescape:** giảm rủi ro dữ liệu hiển thị bị hiểu như HTML ở những vị trí mà autoescaping hỗ trợ.
6. **StrictUndefined:** biến template không được cung cấp sẽ tạo lỗi, giúp phát hiện phụ thuộc ngầm trong template; **không phải cơ chế ngăn SSTI hoặc bảo vệ secret**.
7. **Không trao callable/service object:** template nhận giá trị hiển thị, không có quyền gọi repository hoặc secret manager qua biến đã truyền.

**Giới hạn của ví dụ:** đây là standalone Jinja2 `Environment`. Framework có thể **bổ sung global variables hoặc context processors** mặc định, nên không thể kết luận mọi ứng dụng dùng Jinja2 đều chỉ có các biến trong `render(...)`. Phải kiểm tra đầy đủ môi trường, global, extension, loader, filters và quyền process. Tên template cố định còn phải được bảo vệ khỏi bị người ngoài sửa trên filesystem.

### 6.3. Đừng tạo view bằng phép spread hoặc copy toàn bộ record

```python
# KHÔNG NÊN: việc thêm field mới có thể tự đưa nó vào template.
view = invoice.__dict__
html = template.render(invoice=view)

# NÊN: xác định chính xác danh sách field công khai.
view = {
    "invoice_id": invoice.id,
    "customer_name": invoice.customer_display_name,
}
html = template.render(invoice=view)
```

Ngay cả một domain entity đã được ORM kiểm tra kiểu và lưu an toàn vẫn có thể chứa field hoặc method không được phép xuất cho template. **Dữ liệu đã đi qua database không tự trở thành public.**

## 7. Secret không chỉ đến từ đối số `render(...)`

Một sai lầm tinh vi là rà soát duy nhất code:

```python
template.render(name=display_name)
```

rồi kết luận template chỉ thấy `name`. Trong nhiều hệ sinh thái, template có thể có **môi trường và biến ngầm**.

### 7.1. Globals và context processors

Một framework có thể tự cung cấp `request`, `session`, đối tượng `user`, `config`, localization helpers hoặc các giá trị qua context processor.

Ví dụ với Flask/Jinja2, tùy cách khởi tạo và phiên bản, những biến toàn cục như `config`, `request`, `session` hoặc `g` có thể nằm trong môi trường template. `config` có thể chứa khóa cấu hình nhạy cảm nếu tổ chức lưu secret trong đó. Vì thế, **chỉ việc không truyền `config` ở lệnh `render_template(...)` chưa đủ để bảo đảm template không thấy nó**.

Cần:

- Kiểm kê tất cả global variables/context processors/extension được đăng ký.
- Không đăng ký `secret_manager`, `app`, `db_session` hoặc cấu hình đặc quyền làm global cho template không đáng tin.
- Đánh giá những biến mặc định của framework theo phiên bản thực tế.
- Nếu muốn cho user tự soạn template, ưu tiên một **môi trường render tách biệt**, không kế thừa context toàn cục giàu quyền của web framework.
- Áp dụng tests thực tế dưới môi trường production-like, không chỉ unit test riêng một lệnh `render`.

### 7.2. Filters và helpers

Ví dụ một helper có khả năng đọc dữ liệu:

```python
# PSEUDOCODE CẦN TRÁNH nếu template do đối tác tự soạn.
env.globals["load_any_report"] = service.load_report
env.globals["get_setting"] = application_config.get
```

Các hàm có thể **không chứa trực tiếp mật khẩu** trong context, nhưng vẫn cấp **năng lực truy xuất dữ liệu hoặc secret** cho template. Ngay cả nếu user không thể truy cập secret qua biến `mail_key`, một helper `get_setting("MAIL_KEY")` có thể làm lộ cùng bí mật.

Thiết kế an toàn hơn:
- Chỉ cấp các helper **thuần định dạng** như định dạng số/ngày với dữ liệu đã được phép.
- Nếu helper cần đọc dữ liệu, kiểm tra **principal, action, resource và context** trên từng lần gọi.
- Không cung cấp API tổng quát `read_file(path)`, `query(sql)`, `fetch(url)`, `get_secret(name)` cho template do user kiểm soát.
- Giới hạn số lần gọi, độ trễ và lượng dữ liệu trả về; tránh DoS qua helper.
- Đối với báo cáo, cân nhắc **tiền xử lý dữ liệu ở service layer**, rồi render thuần túy thay vì cho template query trực tiếp.

### 7.3. Includes, layouts và partials

Một template đáng tin có thể include layout hoặc partial. Nhưng nếu tên file template hoặc nội dung partial do client lựa chọn mà không có allowlist, ranh giới tin cậy lại thay đổi.

```jinja2
{# Ví dụ nguồn template chỉ nên dùng tên cố định hoặc đã được allowlist. #}
{% include "partials/receipt-footer.html" %}
```

Nếu sản phẩm cho chọn giao diện, server có thể map mã `compact`/`detailed` sang **những template có sẵn**. Không cho raw path hoặc template code từ request đi vào loader. Kiểm tra cả khả năng template được nạp từ DB/CMS, cache hoặc phần mở rộng của engine.

## 8. Dùng secret bên ngoài template như thế nào?

**Không đưa secret vào render context** không có nghĩa ứng dụng không được sử dụng secret cho tác vụ chính đáng. Đúng là giữ secret ở **tầng dịch vụ đáng tin**, dùng cho thao tác có quyền, trong khi template chỉ nhận nội dung cần hiển thị.

### 8.1. Ví dụ gửi email xác nhận

Thiết kế không tốt:

```python
# Không nên để template có mail credential.
html = template.render(
    customer_name=customer.display_name,
    smtp_password=smtp_password,
    send_mail=mail_client.send,
)
```

Thiết kế phù hợp hơn:

```python
def send_order_confirmation(order, customer, mail_service, renderer):
    # Trước đó đã kiểm tra actor/action và tính hợp lệ của giao dịch.
    view = {
        "display_name": customer.public_display_name,
        "order_number": order.public_order_number,
        "total_text": order.formatted_total,
    }

    # Renderer chỉ nhận dữ liệu hiển thị.
    html = renderer.render_trusted(
        template_name="order-confirmation.html",
        context={"order": view},
    )

    # Credential được mail_service quản lý, không nằm trong context.
    mail_service.send_html(
        recipient=customer.verified_email,
        subject="Xác nhận đơn hàng",
        html=html,
    )
```

Trong ví dụ này, `renderer.render_trusted` và `mail_service.send_html` là giao diện minh họa của ứng dụng. Dữ liệu email người nhận, quyền gửi, tần suất và nội dung cần được xác minh ở service layer. **Không cấp cho template một helper `send_mail(...)` có quyền tùy ý gửi tới mọi địa chỉ**.

### 8.2. Ký dữ liệu và tạo URL có chữ ký

Nếu ứng dụng cần ký một giao dịch, **private key/HMAC signing key không đi vào template**. Tầng dịch vụ có quyền dùng khóa để tạo một kết quả phù hợp, ví dụ chữ ký hoặc URL theo chính sách, rồi quyết định có công bố kết quả đó cho người nhận hay không.

Chú ý: **chữ ký, signed URL hoặc token ngắn hạn có thể chính là một bearer capability**. Chúng không được coi là “public” chỉ vì khác private key. Nếu buộc phải hiển thị:
- Giới hạn phạm vi tài nguyên và quyền.
- Đặt thời hạn ngắn hợp lý, chống replay khi nghiệp vụ cần.
- Kiểm soát đối tượng nhận, cách phân phối, cache và log.
- Không đưa token có quyền cao vào nội dung/URL mà bên thứ ba có thể thu thập.
- Không biến cơ chế ký thành helper tùy ý cho template do user kiểm soát.

**Giới hạn quyền theo tác vụ** quan trọng hơn việc đặt một token dưới tên biến có vẻ vô hại.

## 9. Phân biệt “secret không nên có trong context” với token được thiết kế để gửi cho browser

Không phải mọi giá trị trông giống token đều phải bị cấm xuất ra HTML trong mọi hoàn cảnh. Chẳng hạn **CSRF token** trong một số kiến trúc được thiết kế để đưa vào form của **chính phiên trình duyệt đó**. Nó vẫn là dữ liệu nhạy cảm theo ngữ cảnh, phải được phát hành đúng cách và không tiết lộ cho phiên/người dùng khác.

So sánh:

| Giá trị | Có thể xuất cho người nhận? | Điều kiện |
| --- | --- | --- |
| Database password | **Không** | Chỉ dùng nội bộ qua cơ chế quản lý secret |
| JWT/private signing key | **Không** | Chỉ dùng cho service ký/xác minh đáng tin |
| Cloud access key dài hạn | **Không** | Không đưa vào template/email/client |
| SMTP/API secret của mailer | **Không** | Gửi email tại service layer |
| Display name công khai | Có thể | Theo quyền và output encoding |
| Giá đơn hàng của người mua | Có thể có điều kiện | Đúng chủ thể, đơn hàng và field authorization |
| CSRF token dành cho form hiện tại | Có thể theo thiết kế | Gắn phiên và mục đích; không lộ sang origin/người khác |
| Signed download URL ngắn hạn | Có thể theo chính sách | Đúng phạm vi, thời hạn, người nhận và kênh truyền |
| Access token của hệ thống khác | Thường không | Nếu client buộc phải dùng, cần thiết kế scope/khả năng riêng và review |
| Session cookie/refresh token | Không đưa vào nội dung tùy ý | Kiểm soát cookie, session và cơ chế xác thực |

Bảng giúp tránh một kết luận quá đơn giản: **“không truyền secret” phải dựa trên mục đích, người nhận và quyền**, nhưng không vì tồn tại một token dành cho client mà được phép đưa **server master secret** vào context.

## 10. Template sandbox không làm secret trong context trở nên an toàn

Một số template engine có **sandbox mode** hạn chế cách template truy cập thuộc tính, gọi hàm hoặc sử dụng một số biểu thức. Đây là lớp bảo vệ hữu ích khi bắt buộc phải chạy template do nguồn ngoài soạn, nhưng không nên hiểu nó là **ranh giới tuyệt đối**.

Ngay cả khi sandbox hoạt động đúng phạm vi thiết kế, nếu ứng dụng đưa `api_key` trực tiếp thành biến được phép đọc thì template vẫn có thể hiển thị giá trị đó **mà không cần escape**.

```python
# Ví dụ để giải thích giới hạn, KHÔNG phải khuyến nghị
# cho phép chạy template tùy ý.
from jinja2.sandbox import SandboxedEnvironment

sandbox = SandboxedEnvironment(autoescape=True)
html = sandbox.from_string(untrusted_template).render(
    public_name="Lan",
    internal_secret=secret_value,
)
```

Ở ví dụ này, chính người phát triển đã trao biến `internal_secret` cho template. `autoescape=True` sẽ escape một số ký tự đặc biệt trong HTML, **không làm mất nội dung của giá trị secret**.

Các nguy cơ khác gồm:
- Rủi ro từ **phiên bản/cấu hình sandbox**, extension hoặc helper tùy biến.
- Đối tượng host có thuộc tính/method được cho phép nhưng quá nhiều quyền.
- Side effect hoặc truy cập dữ liệu qua callable được exposed.
- Tính toán quá lớn làm cạn CPU/RAM hoặc tạo output không giới hạn.
- Template dùng loader hoặc capability mà chính sách chưa giới hạn.
- Secret nằm trong process environment dù không trực tiếp ở context, nếu xảy ra SSTI tiến tới code execution.

**Đừng dùng “đã bật sandbox” làm lý do được đưa secret vào context.** Dữ liệu không được phép xem thì không xuất hiện trong phạm vi xử lý của mã/template chưa tin cậy.

## 11. Chống SSTI tại nguồn khác với giảm hậu quả rò rỉ

Có ba lớp phòng vệ cần phân biệt:

1. **Ngăn injection:** không biên dịch input chưa tin cậy thành template source; sử dụng template cố định và binding dữ liệu.
2. **Giảm phạm vi lộ dữ liệu:** chỉ cho context chứa field được phép; không chuyển secret, object/host API đặc quyền.
3. **Giảm phạm vi runtime:** renderer riêng với OS identity, filesystem, network, secret và tài nguyên được giới hạn.

Nếu chỉ thực hiện lớp 2, một lỗ hổng SSTI nghiêm trọng vẫn có thể truy cập **môi trường runtime** theo khả năng engine và host. Ví dụ tiến trình render có biến môi trường chứa credential; bỏ credential khỏi `render(...)` làm giảm rủi ro đọc trực tiếp qua context, nhưng **không chứng minh rằng mã thực thi được trong runtime không thể lấy credential bằng đường khác**.

Với những template không tin cậy thực sự phải được xử lý, cân nhắc kiến trúc:

```mermaid
flowchart LR
    A["API xác thực, kiểm tra quyền"] --> B["Dựng view DTO allowlist"]
    B --> C["Renderer không có secret"]
    D["Template đáng tin hoặc DSL hẹp"] --> C
    C --> E["HTML/email body có giới hạn"]
    E --> F["Output review / store có ACL"]
    F --> G["Mailer/trusted publisher"]
    H["Secret manager"] --> G
    I["Secret + DB privileged service"] --> A
```

Ở đây mailer có secret riêng và thực hiện hành động **sau render**, không trao credential hoặc khả năng gửi thư tùy ý cho renderer. Một kiến trúc thực tế cần làm rõ authentication giữa các service, quota và phân quyền kết quả; sơ đồ minh họa **tách trách nhiệm**, không phải bảo đảm tự động chống mọi lỗi.

## 12. Tách renderer thành môi trường ít quyền

Khi cần hỗ trợ template bên ngoài, **render process** không nên mặc định chạy cùng quyền với web backend chứa credential và toàn bộ domain data.

Một chính sách thực thi thích hợp có thể gồm:

- **Không truyền secret qua environment hoặc biến context** của renderer.
- Chỉ đưa **input view đã lọc** cho đúng tác vụ/người dùng.
- Tài khoản hệ điều hành ít quyền, không mount thư mục cấu hình hoặc private keys.
- Filesystem riêng/readonly theo mức cần; không cho đọc secret hoặc dữ liệu job khác.
- Network deny theo mặc định nếu renderer không cần egress.
- Không cấp trực tiếp database credential, secret manager client hoặc service token.
- Giới hạn CPU, RAM, số process, thời gian, output size và concurrency.
- Sandbox/VM/container/namespace thích hợp với threat model, kèm patch/quản lý runtime.
- Thư mục template, extension và helper chỉ được sửa qua quy trình triển khai tin cậy.
- Khi hoàn thành, xóa hoặc thu hồi workspace và capability đã cấp.

**Sandbox không tuyệt đối.** Container, VM, engine sandbox, AST restriction và network policy đều có thể bị cấu hình sai hoặc chứa lỗ hổng. Mục tiêu là giảm tác động của sự cố bằng **nhiều ranh giới độc lập**.

Nếu renderer chỉ phục vụ template do developer viết, tách service có thể không cần thiết cho mọi ứng dụng. Nhưng chính sách **không đưa secret vào view context** vẫn hữu ích vì hạn chế lỗi render, log, dump và thay đổi template trong tương lai.

## 13. Node.js: không truyền `process.env`, request hoặc service container vào locals

Với nhiều template engine trong Node.js, **locals/data object** là tập biến mà template có thể sử dụng. Một cách gọi rủi ro:

```javascript
// Không phù hợp với template source không tin cậy.
const data = {
  customer: customerRecord,
  request: req,
  config: appConfig,
  secrets: process.env,
  services: serviceContainer
};

const html = renderTemplate(templateSource, data);
```

Ngoài các secret trong `process.env`, `req` có thể chứa headers/cookies; `customerRecord` có field riêng; `services` có thể có các hàm gọi backend.

Ví dụ dùng Nunjucks với template cố định:

```javascript
import nunjucks from "nunjucks";

const env = new nunjucks.Environment(
  new nunjucks.FileSystemLoader("/srv/app/trusted-templates", {
    noCache: false
  }),
  {
    autoescape: true,
    throwOnUndefined: true
  }
);

function renderReceipt(record, actor) {
  if (
    record.tenantId !== actor.tenantId ||
    record.ownerId !== actor.userId
  ) {
    throw new Error("Not authorized");
  }

  const view = {
    receiptNumber: String(record.publicNumber),
    customerName: String(record.customerDisplayName),
    totalText: String(record.formattedTotal)
  };

  return env.render("receipt.njk", { receipt: view });
}
```

Ở đây giả định `record` và `actor` đã được server xác thực/tra cứu phù hợp; template `receipt.njk` chỉ do developer/deployment kiểm soát. **Cần audit `env.addGlobal`, custom filters, extensions, loaders và mọi locals khác** trong ứng dụng thật. `autoescape` là phòng vệ HTML, không phải quyền truy cập dữ liệu và không bảo đảm không có SSTI ở template source do người ngoài sửa.

Với Express hoặc các framework tương tự, xem xét `res.locals` và middleware có thêm những object mặc định. Không truyền nguyên `req`/`res`, `process.env` hoặc DI container tới template chỉ để “cho tiện”.

## 14. Java/Thymeleaf và các template engine khác: cùng một nguyên tắc

Dù dùng Java, Python, Node.js, Ruby, PHP hay một engine template riêng, câu hỏi bảo mật luôn tương tự: **những biến, object và method nào được phép xuất hiện trong phạm vi render?**

Ví dụ Java/Thymeleaf ở mức service:

```java
import java.util.Locale;
import org.thymeleaf.context.Context;

Context context = new Context(Locale.forLanguageTag("vi"));
context.setVariable("customerName", customerPublicName);
context.setVariable("orderNumber", publicOrderNumber);
context.setVariable("totalText", formattedTotal);

// templateEngine được cấu hình trước với template resolver đáng tin.
// Không truyền ApplicationContext, DataSource, request, secret hay entity thô.
String html = templateEngine.process("order-receipt", context);
```

Điểm cần kiểm tra ngoài đoạn code:

- **Template resolver** nạp source từ đâu, ai có quyền sửa?
- **Expression language** có thể truy cập method/type/object nào?
- Context còn biến nào được framework hoặc integration thêm vào?
- Có helper/bean nào làm thao tác đặc quyền hoặc đọc secret?
- Có autoescape/output encoding theo vị trí HTML/attribute/JS/URL không?
- Có giới hạn output, thời gian và loop/resource không?
- Có phân quyền người nhận và field trước khi render không?

Một engine “logic-less” hoặc “sandboxed” có thể có bề mặt nhỏ hơn ở một số trường hợp, nhưng không được giả định rằng **mọi feature/helper của nó không thể rò rỉ dữ liệu**. Nếu giá trị bí mật được cung cấp như biến hợp lệ và template có thể hiển thị biến, bí mật vẫn có thể xuất hiện.

## 15. Cho phép người dùng tùy chỉnh thông điệp: dùng placeholder DSL hẹp

Nhiều sản phẩm chỉ cần cho người dùng tùy chỉnh câu chữ email: chèn tên, mã đơn và thời gian. Nhu cầu đó **không đòi cho họ viết Jinja2/XQuery/JavaScript hoặc template code tổng quát**.

Một giải pháp đơn giản là **ngôn ngữ placeholder hữu hạn**, chẳng hạn Python `string.Template`, với mapping chỉ có field được phép:

```python
from string import Template

MAX_TEMPLATE_CHARS = 4096

def render_custom_message(
    raw_template: object,
    public_name: str,
    public_order_number: str,
) -> str:
    if type(raw_template) is not str:
        raise ValueError("Template must be text")
    if not (1 <= len(raw_template) <= MAX_TEMPLATE_CHARS):
        raise ValueError("Template length outside policy")

    # Context không chứa secret và không có object/service.
    values = {
        "customer_name": public_name,
        "order_number": public_order_number,
    }

    # string.Template hỗ trợ placeholder như $customer_name;
    # nó không đánh giá cú pháp Python hay Jinja2.
    try:
        return Template(raw_template).substitute(values)
    except (KeyError, ValueError) as exc:
        raise ValueError("Unsupported template placeholder") from exc
```

Ví dụ người dùng cung cấp:

```text
Xin chào $customer_name, đơn hàng $order_number đã được xác nhận.
```

Chương trình chỉ thay hai placeholder đã khai báo. Nếu template yêu cầu `$DATABASE_PASSWORD`, `substitute` không tìm thấy key và trả lỗi có kiểm soát.

**Giới hạn:** `string.Template` là bộ thay thế chuỗi, không phải cơ chế phân quyền và không tự escape HTML. Nếu kết quả được đưa vào HTML, vẫn cần output encoding theo vị trí đích; nếu email là HTML, không chèn văn bản thô vào một template HTML nguy hiểm. Cần giới hạn độ dài của **cả giá trị thay thế lẫn output**, xử lý Unicode, ký tự điều khiển và phân quyền để người dùng chỉ tạo thông điệp cho đối tượng được phép.

Điểm ưu việt của DSL hẹp: người dùng có thể tùy chỉnh nội dung, nhưng **không được lập trình vòng lặp, truy cập thuộc tính, gọi hàm, include file hoặc truy vấn dịch vụ**.

## 16. Ngay cả dữ liệu công khai cũng cần kiểm tra quyền tại thời điểm render

Giả sử một email template chỉ có biến `customer_name` và `order_total`. Hai giá trị ấy có thể không phải secret hệ thống, nhưng người gọi có được xem **đơn hàng này** không?

Một chính sách đúng cần xác định:

- **Subject:** ai tạo yêu cầu và ai là người nhận?
- **Action:** xem, gửi email, xuất PDF hay tải lại?
- **Resource:** đơn hàng/hóa đơn thuộc tenant và owner nào?
- **Context:** trạng thái giao dịch, chia sẻ dữ liệu, chính sách field?
- **Output channel:** gửi cho địa chỉ nào, lưu ở bucket nào, cache theo ai?

Ví dụ một API nhận `invoiceId` rồi render PDF. Dù template chỉ có view DTO public, nếu service cho user A nhập ID hóa đơn của user B và nhận PDF thì đây là **BOLA/IDOR**, không phải SSTI.

### 16.1. Đừng tin người nhận do client tự chọn

Nếu backend gửi email cho địa chỉ `recipientEmail` từ request mà không kiểm tra quan hệ quyền, người dùng có thể yêu cầu gửi thông tin tài chính của người khác tới một hộp thư họ kiểm soát. **Không đưa secret vào template context** giúp giảm rò credential, nhưng **không ngăn lộ dữ liệu nghiệp vụ cho sai người nhận**.

Chỉ gửi dữ liệu được phép, tới kênh/người nhận đã được xác minh. Với tác vụ queue chạy sau đó, cân nhắc kiểm tra lại trạng thái quyền và địa chỉ nhận ở thời điểm thực hiện.

## 17. Output encoding không phải cơ chế giữ bí mật

Một đoạn template:

```jinja2
<p>{{ customer_name }}</p>
```

Nếu engine tự escape HTML, dữ liệu như dấu nhỏ hơn, dấu và hoặc dấu nháy có thể được biến đổi để không tạo markup nguy hiểm ở những vị trí phù hợp. Đó là **phòng ngừa XSS**, không phải quy tắc lựa chọn dữ liệu.

Nếu `customer_name` bị gán nhầm thành một API key, autoescape vẫn có thể xuất **nội dung key**. Dấu ký tự có thể được thay, nhưng người xem vẫn đọc được giá trị.

Các lưu ý khi dùng output:
- Không trộn secret vào HTML, HTML comments, hidden input, data attributes hay inline JavaScript.
- Không nhúng dữ liệu nội bộ vào client-side hydration JSON với suy nghĩ “CSS đã ẩn phần hiển thị”.
- Đối với HTML attribute, JavaScript string, URL và CSS, **escaping cần đúng context**, không coi một hàm HTML escape duy nhất bảo vệ mọi sink.
- Không dùng `|safe`, `Markup` hoặc disable autoescaping với input chưa tin cậy nếu không có lý do và quy trình kiểm soát phù hợp.
- Không double-render HTML/JS output như template source ở bước tiếp theo.

**Dữ liệu đáng lẽ không được phép xuất thì phải bị loại trước render**, không chỉ được escape hay ẩn trong giao diện.

## 18. Rò rỉ qua errors, logs, tracing và debug tools

Một template không cần cố tình hiển thị secret mới khiến secret lộ. Những đường phụ thường bị bỏ sót:

1. **Error page:** traceback/debug view hiển thị context variables hoặc object repr.
2. **Logging:** code ghi toàn bộ `context` hoặc `request` khi render lỗi.
3. **Tracing/APM:** instrumentation tự thu attributes/payload có secret.
4. **Cache:** HTML/PDF chứa dữ liệu riêng được cache dưới key không scope theo user.
5. **Email previews:** nội dung dùng dữ liệu production được hiển thị cho nhóm không có quyền.
6. **Snapshot tests:** test artifact vô tình lưu credential thật trong repository/CI logs.
7. **Crash dump:** process memory có secret, kể cả khi không render ra output.
8. **Client hydration:** JSON state, data attributes hoặc source map chứa thông tin nội bộ.

Mẫu cần tránh:

```python
try:
    html = template.render(**context)
except Exception:
    logger.exception("Render failed with context=%r", context)
    raise
```

Mẫu giảm lộ thông tin hơn:

```python
try:
    html = template.render(view=view)
except Exception:
    logger.exception(
        "Render failed: template=%s job_id=%s",
        "invoice.html",
        safe_job_id,
    )
    raise
```

`safe_job_id` phải là định danh không chứa token/bí mật; đừng log raw request hoặc raw template source nếu nó có thể chứa dữ liệu nhạy cảm. **Masking/redaction ở log là phòng vệ bổ sung**: tốt nhất là secret không vào render context và không vào bản ghi lỗi ngay từ đầu.

### Debug mode và template inspection

Các công cụ debug có thể có chức năng xem biến, biểu thức hoặc stack frame. Không bật giao diện debug có quyền truy cập context cho người ngoài hoặc trên hệ production không được bảo vệ. Nếu cần quan sát render, xuất metadata tối thiểu như template ID, thời gian, status và lượng output, không xuất toàn bộ giá trị context.

## 19. Cache, job queue và nhiều tenant: secret có thể lộ dù render đúng

### 19.1. Cache HTML theo người dùng

Giả sử một trang hóa đơn được render đúng cho user A nhưng cache key chỉ là `/invoice/42`, trong khi quyền truy cập thay đổi theo user/tenant. Nếu cache không kiểm tra quyền trước khi trả hoặc không scope đúng, user khác có thể nhận nội dung của A.

**Template context tối thiểu không sửa logic cache sai.** Cần bảo đảm kết quả riêng tư được cache theo principal/tenant/resource/permission phù hợp, hoặc không dùng shared cache với dữ liệu nhạy cảm.

### 19.2. Job render chạy bất đồng bộ

Một job queue có thể lưu view model để worker tạo PDF/email sau vài phút. Nếu queue lưu nguyên object `request` hoặc `userRecord` kèm token, bí mật có thể đi qua message broker, log, dead-letter queue hoặc hệ thống quan sát.

Nên:
- Đưa vào job **ID tài nguyên và thông tin nhiệm vụ tối thiểu**, không gửi secret/whole request.
- Worker tra dữ liệu và kiểm tra quyền/trạng thái ở thời điểm chạy khi cần.
- Chỉ dựng view DTO ngay trước render.
- Giới hạn thời hạn lưu job, retry và dữ liệu trong dead-letter queue.
- Không lưu kết quả riêng tư ở storage có ACL chung.
- Kiểm tra quyền khi gửi email hoặc tải artifact, không chỉ lúc tạo job.

### 19.3. Template và cache có thể đổi theo thời gian

Một template từng do developer kiểm soát có thể được chuyển sang CMS cho marketing quản lý. Khi **quyền sửa template thay đổi**, threat model cũng thay đổi. Hãy review lại toàn bộ context/globals/filters/loader trước khi cho phép một đối tượng ít tin cậy chỉnh template, thay vì mặc định cấu hình cũ vẫn an toàn.

## 20. Template source được lưu trong database vẫn có thể gây second-order injection

Một ví dụ thường gặp:

```text
Bước 1: Người dùng lưu mẫu email vào database.
Bước 2: Ứng dụng đọc mẫu ở một worker khác.
Bước 3: Worker biên dịch mẫu như template source.
Bước 4: Worker truyền context và render email.
```

Nếu mẫu có thể sửa bởi user/đối tác, bước 3 là **đưa nội dung chưa tin cậy vào template interpreter**. Việc mẫu đã được lưu thành công với prepared statement **không khiến nó trở thành trusted template**.

Biện pháp:
1. Chỉ cho phép mẫu được viết bằng **DSL placeholder giới hạn**, hoặc yêu cầu review trước khi xuất bản.
2. Version và ghi nhận quyền sửa template.
3. Không cung cấp secret/globals/privileged helper cho renderer.
4. Tách renderer và hạn chế runtime nếu mẫu có tính năng lập trình.
5. Giới hạn độ phức tạp, kích thước và thời gian render.
6. Kiểm tra output và quyền của người nhận.

**Stored template injection** có thể không bộc lộ khi template được lưu, mà chỉ gây hậu quả lúc một worker có quyền cao render lại sau đó. Đây là lý do kiểm soát **đường sử dụng** quan trọng như kiểm tra đầu vào.

## 21. Bản chất prompt injection cũng cảnh báo về việc cấp thừa context

Trong workflow sử dụng LLM, một “prompt template” có thể chứa dữ liệu trích từ file, web page, ticket, email hoặc output của tool. Những dữ liệu đó có thể mang chỉ thị không đáng tin. Tuy cơ chế khác với SSTI, nguyên tắc **giảm quyền của ngữ cảnh** vẫn rất quan trọng:

- Không chèn API key, mật khẩu hoặc service token vào prompt chỉ để model “biết cách gọi API”.
- Không coi một đoạn văn bản được gắn vào prompt là chỉ thị có thẩm quyền.
- Tool execution phải kiểm tra schema, principal, action, resource và quyền **bằng code**, không dựa trên lời hứa của model.
- Nếu model tạo email/HTML/template, coi output là dữ liệu chưa tin cậy và render/encode ở sink thích hợp.
- Nếu model tạo template source hoặc mã, phải áp dụng chính sách sandbox/DSL và không trao secret của backend cho môi trường thực thi.

Đây là một điểm liên hệ trong module injection prevention; nó **không đồng nhất** prompt injection với cú pháp Jinja2 hay các phương thức khai thác SSTI cụ thể.

## 22. Kiểm thử: chứng minh secret không nằm trong context và đường rò khác

Kiểm thử nên có nhiều lớp, không chỉ một test “trang HTML không chứa chữ password”.

### 22.1. Ma trận kiểm thử

| Tình huống | Thuộc tính cần chứng minh | Kỳ vọng |
| --- | --- | --- |
| Render hóa đơn hợp lệ | View DTO tối thiểu | Chỉ có field được công bố |
| Domain entity có `internal_note` | Field allowlist | Không có trong context/output |
| Entity thêm field `refresh_token` | Chống lộ khi schema thay đổi | Không tự xuất hiện trong context |
| Template tham chiếu biến `mail_api_key` | Không cấp secret | Không có secret khả dụng trong context |
| App đăng ký secret qua template global | Global audit | Bị phát hiện và loại bỏ |
| Template có helper `get_secret` | Capability audit | Không được cấp cho template ngoài |
| Template từ CMS do user sửa | Template trust boundary | Chỉ DSL/nguồn được cho phép |
| Template yêu cầu placeholder ngoài danh sách | DSL allowlist | Từ chối |
| Client gửi chuỗi giống Jinja2 syntax làm tên | Value vs source | Không được đánh giá thành template source |
| User A yêu cầu hóa đơn user B | Authorization | Bị từ chối trước render |
| Người nhận email không được phép | Recipient authorization | Không gửi dữ liệu |
| Debug view có context variables | Error handling | Không lộ dữ liệu nhạy cảm |
| Log khi render lỗi | Logging hygiene | Không ghi secret/full context |
| Cache key thiếu tenant/role | Cache isolation | Không trả dữ liệu của người khác |
| Job bất đồng bộ mang credential | Data minimization | Job không chứa secret |
| Render HTML có user input `<` và `&` | XSS/output encoding | Không tạo markup/script ngoài ý định |
| Template gọi helper nhiều lần | Availability | Có giới hạn tài nguyên |
| Sandbox renderer có env secret | Runtime isolation | Không có secret trong môi trường renderer |
| Output được nạp lại làm template source | Double-render injection | Không biên dịch lại dữ liệu |
| Nâng cấp engine/framework | Regression | Context/globals/filters được review lại |

### 22.2. Unit test chính xác tập field

Với `build_public_invoice_view` ở mục 6:

```python
from decimal import Decimal
import pytest

def test_invoice_view_has_explicit_fields_only():
    invoice = Invoice(
        id="INV-42",
        tenant_id="tenant-a",
        owner_id="user-a",
        customer_display_name="Lan",
        total_amount=Decimal("123.45"),
        currency="VND",
        internal_note="PRIVATE_TEST_MARKER",
    )
    actor = Actor(user_id="user-a", tenant_id="tenant-a")

    view = build_public_invoice_view(invoice, actor)

    assert set(view) == {
        "invoice_id",
        "customer_name",
        "amount",
        "currency",
    }
    assert "PRIVATE_TEST_MARKER" not in str(view)


def test_other_tenant_cannot_build_view():
    invoice = Invoice(
        id="INV-42",
        tenant_id="tenant-b",
        owner_id="user-b",
        customer_display_name="Other",
        total_amount=Decimal("1.00"),
        currency="VND",
        internal_note="PRIVATE",
    )

    with pytest.raises(PermissionError):
        build_public_invoice_view(
            invoice,
            Actor(user_id="user-a", tenant_id="tenant-a"),
        )
```

**Điểm mạnh:** test assert chính xác tập field cho phép, không chỉ kiểm tra một tên secret. Khi thêm trường trong entity, view không tự thay đổi nếu hàm vẫn chọn field rõ ràng. Nhưng test này chưa kiểm tra **template globals**, helper, runtime environment hoặc output leakage; cần những bài test riêng.

### 22.3. Test render output bằng canary giả

Có thể dùng một **giá trị đánh dấu giả không phải credential thật** để phát hiện đường rò:

```python
def test_render_does_not_expose_internal_note():
    invoice = Invoice(
        id="INV-42",
        tenant_id="tenant-a",
        owner_id="user-a",
        customer_display_name="Lan",
        total_amount=Decimal("123.45"),
        currency="VND",
        internal_note="CANARY_SECRET_NOT_FOR_OUTPUT",
    )
    actor = Actor(user_id="user-a", tenant_id="tenant-a")
    html = render_invoice(invoice, actor)

    assert "CANARY_SECRET_NOT_FOR_OUTPUT" not in html
    assert "INV-42" in html
```

Test này chỉ chứng minh một đường render với một dữ liệu cụ thể. Không kết luận rằng mọi bí mật đã được bảo vệ chỉ vì marker không xuất hiện: **secret có thể đi qua globals, filter, logs, request state, cache hoặc đường render khác**. Dùng canary test kết hợp audit cấu trúc context và integration test trong môi trường tương đương production.

### 22.4. Test template do người dùng tạo

Nếu dùng `render_custom_message` từ mục 15:

```python
import pytest

def test_custom_message_allows_public_placeholders():
    text = render_custom_message(
        "Chào $customer_name, đơn $order_number",
        public_name="Lan",
        public_order_number="D-1042",
    )
    assert text == "Chào Lan, đơn D-1042"


def test_custom_message_rejects_unknown_secret_placeholder():
    with pytest.raises(ValueError):
        render_custom_message(
            "Khóa: $MAIL_API_KEY",
            public_name="Lan",
            public_order_number="D-1042",
        )


def test_custom_message_rejects_oversized_template():
    with pytest.raises(ValueError):
        render_custom_message(
            "x" * 4097,
            public_name="Lan",
            public_order_number="D-1042",
        )
```

Bài test này chứng minh ngôn ngữ placeholder hẹp không có biến bí mật trong mapping. Cần tiếp tục kiểm tra output encoding, độ dài giá trị và quyền người dùng được phép tạo/gửi thông điệp.

### 22.5. Integration test với context thật của framework

Kiểm tra trên một render stack đã cấu hình thực tế:

1. Liệt kê globals/context processors/filters/extensions và nguồn template.
2. Dùng một template test chỉ có thể truy cập những biến được phê duyệt; xác minh cấu hình không expose secret/config/service object.
3. Render với user/tenant khác nhau; kiểm tra output và cache không chéo quyền.
4. Buộc render lỗi trong môi trường test; kiểm tra response, logs, traces và dead-letter queue không chứa giá trị canary.
5. Với async worker, xác nhận payload job **không chứa raw request hoặc credential**.
6. Kiểm tra email preview/test rendering không gửi dữ liệu production cho người không có quyền.
7. Khi engine hỗ trợ sandbox, test giới hạn gọi helper, file/network, output size và timeout.
8. Kiểm tra raw user input giống template syntax **không được evaluate lần nữa** ở bất kỳ bước nào.
9. Nếu có signed URL/CSRF token được chủ đích gửi cho browser, xác minh scope và nơi lộ thông tin.
10. Sau nâng cấp framework/extension, chạy lại regression test vì tập global/helper có thể thay đổi.

Để test runtime, dùng credential **giả** hoặc môi trường cô lập; không đặt bí mật production vào bản ghi, snapshot hay bộ test chỉ để kiểm tra rằng chúng không bị lộ.

## 23. Bảo vệ trước tình huống log/debug lộ biến mới

Một vấn đề dài hạn: ban đầu template chỉ có `user.name` và `user.email`. Sau một lần thay đổi domain model, đối tượng `user` được thêm `mfa_backup_codes` hoặc `password_reset_token`. Nếu render truyền **nguyên user object**, template không đổi nhưng phạm vi dữ liệu nhìn thấy đã rộng hơn.

Một test mang tính bảo vệ tương lai nên:

- Assert **danh sách field cố định** mà builder cung cấp.
- Tránh truyền object domain rich vào renderer, kể cả với template trusted nếu không cần.
- Không cho global helper trả về full user/account/config.
- Đánh dấu field nhạy cảm trong model và xem xét đường đi đến logging/render/serialization.
- Kiểm tra thay đổi template source và quyền sửa nó khi tích hợp CMS.
- Review data-flow mỗi khi tính năng gửi email/PDF/báo cáo được mở rộng.

**Allowlist tạo ra cơ chế “mặc định không công khai” cho field mới**, trong khi blacklist liên tục phải chạy theo tất cả kiểu dữ liệu có thể xuất hiện.

## 24. Tình huống thực tế: cho cửa hàng tùy chỉnh email đơn hàng

Một nền tảng nhiều cửa hàng cho phép quản trị viên từng cửa hàng sửa nội dung email xác nhận mua hàng. Hệ thống có:
- Dữ liệu người mua, đơn hàng và giá.
- Secret kết nối mail provider và payment provider.
- Nhiều tenant, mỗi tenant có mẫu email riêng.
- Worker chạy nền để gửi email.

**Thiết kế dễ mắc lỗi:**

```python
template_source = db.load_store_template(store_id)

html = env.from_string(template_source).render(
    order=order_entity,
    customer=customer_entity,
    payment_client=payment_client,
    application_config=app.config,
    mail_api_key=mail_api_key,
)

mail_client.send(recipient_email, html)
```

Những ranh giới bị gộp:
- Template source đến từ database nhưng **người sửa là quản trị viên cửa hàng**, không phải developer của nền tảng.
- Context chứa entity giàu dữ liệu và những object/secret đặc quyền của dịch vụ.
- Quyền tenant của template và quyền người nhận có thể chưa được kiểm tra.
- Render chạy trong cùng tiến trình có credential gửi mail và thanh toán.

**Thiết kế tốt hơn:**

1. **Xác thực/ủy quyền:** người sửa template chỉ được sửa mẫu của cửa hàng họ quản lý; hành động xuất bản được audit.
2. **Ngôn ngữ hẹp:** cho phép placeholder `customer_name`, `order_number`, `total_text`; không cho viết Jinja2 source tùy ý nếu nghiệp vụ không cần.
3. **View DTO:** lấy đúng dữ liệu từ đơn hàng đã được kiểm tra tenant/owner, rồi chuyển thành string hiển thị.
4. **Context allowlist:** không có `payment_client`, `mail_api_key`, `app.config`, raw request, customer entity hoặc secret nào.
5. **Tách render và gửi:** renderer chỉ trả nội dung; mailer trusted cầm credential và có quyền gửi tới recipient đã kiểm tra.
6. **Giới hạn:** template size, placeholder count, output length, thời gian, số lần gửi và retry.
7. **Bảo vệ dữ liệu:** email chứa thông tin chỉ gửi tới đúng người nhận; preview không dùng dữ liệu thật ngoài quyền.
8. **Output safety:** nếu email HTML, escape nội dung động đúng vị trí; không coi marker `safe` là authorization.
9. **Chính sách cache/job:** key kết quả theo store/order/recipient, dữ liệu job tối thiểu, retry không làm lộ credential.
10. **Kiểm thử:** đối tác thử placeholder ngoài danh sách, canary secret, dữ liệu của cửa hàng khác, render lỗi và email preview.

### Câu hỏi vận dụng

- Một template chỉ chứa `{{ customer_name }}` nhưng context có `mail_api_key`: vì sao vẫn là thiết kế cần sửa?
- Bật `autoescape=True` có làm bí mật không đọc được khi template tham chiếu biến secret không?
- Vì sao bỏ `mail_api_key` khỏi `render(...)` vẫn chưa đủ nếu framework cung cấp `config` qua global?
- Tại sao DTO chỉ có string hiển thị an toàn hơn một ORM object nguyên vẹn?
- Nếu helper `getSetting(name)` có thể đọc secret, việc không truyền biến secret riêng có đủ không?
- Nếu email được render chính xác nhưng gửi sai địa chỉ, đó là loại lỗi gì?
- Vì sao một template được lưu trong database vẫn có thể là input không tin cậy?
- Khi renderer là container, điều gì xảy ra nếu vẫn mount secret và mở network tới backend?
- Nếu CSRF token cần xuất trong form của chính user, nguyên tắc nào giúp phân biệt nó với signing key của server?
- Khi khách hàng tự soạn thông điệp, vì sao một placeholder DSL thường phù hợp hơn `eval` hoặc một template language tổng quát?

## 25. Checklist code review

Trước khi triển khai một tính năng render template, hãy trả lời:

1. **Ai kiểm soát template source?** Developer, CMS editor, đối tác, end user hay AI-generated output?
2. **Có biên dịch dữ liệu không đáng tin thành source?** `from_string`, `compile`, expression evaluation, dynamic include?
3. **Tập field trong context có được allowlist không**, hay đang dùng `vars`, `__dict__`, spread nguyên object?
4. **Có secret hoặc credential nào trong context**: API key, DB URL, session secret, signing key, token đặc quyền?
5. **Có rich object nào có thể đọc thêm secret/dữ liệu**: request, app, config, ORM entity, repository, secret manager?
6. **Globals/context processors/filters/helpers** có expose dữ liệu hoặc function vượt quyền không?
7. **Template loader** có thể nạp file/tài liệu do người ngoài sửa hoặc chọn đường dẫn tự do không?
8. **Context có được tạo sau authorization** trên subject, action, resource và field không?
9. **Người nhận/output channel** có quyền xem dữ liệu render không?
10. **Renderer runtime có secret trong environment/mount** dù không truyền qua biến không?
11. **Nếu buộc chạy template ngoài**, có DSL/sandbox/isolation và quota phù hợp không?
12. **Output encoding** có đúng ngữ cảnh HTML, attribute, JS, URL, email/PDF không?
13. **Có double-render hoặc lưu template source trong DB** dẫn đến second-order injection không?
14. **Lỗi render, log, trace, dump, cache, preview, job payload** có thể lộ full context không?
15. **Token cố ý gửi cho browser** đã được review về scope, expiry, recipient và kênh truyền chưa?
16. **Khi domain object thêm field mới**, context có tự mở rộng không?
17. **Có test canary/negative tests** xác minh secret không xuất hiện ở output và globals không cấp quyền không?
18. **Quyền runtime và capability của renderer** có đủ tối thiểu để một lỗi SSTI không lan sang DB/OS/network?

Checklist này cần được áp dụng **khi chức năng thay đổi**, đặc biệt lúc chuyển một template từng trusted sang dạng cho người dùng hoặc đối tác tự chỉnh sửa.

## 26. Tổng kết

**Không truyền secret vào context** là nguyên tắc tối thiểu hóa dữ liệu và quyền của template engine: **template chỉ được thấy những giá trị mà người nhận và chức năng thực sự cần**. Một template do người ngoài kiểm soát không thể hiển thị trực tiếp một secret mà ứng dụng không cấp vào scope của nó; song phải kiểm tra thêm globals, helpers, loader và runtime vì đây cũng có thể là đường tới secret.

Thiết kế ưu tiên **template source cố định + data binding + DTO allowlist + authorization trước render**, thay vì truyền cả request/config/entity/secret cho tiện. Nếu cần cho người dùng tùy chỉnh, cân nhắc một **placeholder DSL giới hạn** trước khi cho chạy template language tổng quát. Nếu không thể tránh template ngoài, dùng **renderer ít quyền, không secret, hạn filesystem/network và tài nguyên**, kèm test phạm vi quyền và output.

Cuối cùng, việc **không đưa secret vào context không thay thế phòng chống SSTI, sandbox isolation, output encoding hoặc authorization**. Một giá trị dù được escape vẫn có thể là secret; một template dù được sandbox vẫn có thể dùng những quyền được host cấp; một bản HTML dù đúng nội dung vẫn có thể bị gửi sai người nhận.

Khi review, hãy hỏi: **“Template này thực sự cần nhìn thấy những giá trị nào, và có bất kỳ biến, global, helper hay quyền runtime nào cho phép nó đọc nhiều hơn mức đã được người nhận cho phép không?”**
