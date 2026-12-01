# Render context tối thiểu — giảm quyền và dữ liệu phơi bày cho template engine

> **Chương:** Template injection  
> **Bài học:** Render context tối thiểu  
> **Phạm vi:** Application Security — Injection Prevention

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **render context** là gì và vì sao context chứa quá nhiều object, method, helper hoặc secret có thể làm tăng hậu quả của **server-side template injection (SSTI)**.
2. Phân biệt **template source** với **giá trị đưa vào template**, đồng thời phân biệt **giới hạn context** với **output encoding**, sandbox, validation và authorization.
3. Áp dụng nguyên tắc **least privilege / least data**: tạo view model/DTO gồm đúng các trường nguyên thủy được template sử dụng, tránh chuyển nguyên request, session, ORM entity, service, database connection hay cấu hình ứng dụng.
4. Thiết kế **trusted template + data-only context**, map template name từ allowlist, giới hạn helper/filter/global và phân quyền dữ liệu **trước khi render**.
5. Xây dựng ví dụ phòng vệ với Jinja2, Django templates, Handlebars và các hệ Java có expression language; biết giới hạn bảo mật của từng engine.
6. Kiểm thử context shape, trường nhạy cảm, nested data, SSTI probe vô hại, XSS encoding, đa tenant, template globals, caching, background jobs và log.
7. Nhận diện trường hợp **template do người dùng viết** cần thiết kế tính năng riêng; tối thiểu hóa context **không biến một template engine đầy quyền thành sandbox an toàn**.

## 1. Render context là gì?

Một **template engine** kết hợp *template source* (mẫu nội dung có biến và đôi khi có biểu thức) với **render context** (tập dữ liệu mà template có thể truy cập) để tạo HTML, email, PDF, tài liệu hoặc thông báo.

Ví dụ một template đơn giản:

```html
<h1>Xin chào {{ customer.display_name }}</h1>
<p>Trạng thái: {{ customer.status }}</p>
```

Dữ liệu đưa vào khi render có thể là:

```json
{
  "customer": {
    "display_name": "Lan Nguyễn",
    "status": "active"
  }
}
```

Trong thiết kế này, template chỉ cần **hai giá trị**. Nếu server lại đưa toàn bộ ứng dụng, user session, object database và hàng chục thuộc tính khác vào context, nó tạo ra một **bề mặt dữ liệu/quyền lớn hơn yêu cầu hiển thị**.

Ví dụ context quá rộng ở mức ý tưởng:

```python
context = {
    "customer": full_orm_customer,
    "request": request,
    "session": session,
    "settings": app_config,
    "db": database_session,
    "service": privileged_service,
}
```

Ngay cả khi template hiện tại chỉ sử dụng `customer.display_name`, những phần tử khác có thể trở nên truy cập được từ biểu thức template tùy engine/cấu hình, hoặc làm lộ thông tin khi có lỗi SSTI, debug template, log hay một template không được review.

**Render context tối thiểu** nghĩa là: *Chỉ đưa vào bộ render những dữ liệu và khả năng thực thi mà một template đã được duyệt thực sự cần — không nhiều hơn.*

## 2. Vì sao context có thể trở thành ranh giới bảo mật?

Template engine thường cung cấp biến, thuộc tính, truy cập phần tử, toán tử, vòng lặp, bộ lọc (filters), hàm trợ giúp (helpers) hoặc cú pháp biểu thức. Mức quyền của engine khác nhau theo sản phẩm, phiên bản và cấu hình.

Nếu **template source** có thể bị người không tin cậy điều khiển, phần biểu thức có thể truy cập thứ nằm trong render context, và đôi khi có thể truy cập khả năng khác do engine/environment cung cấp. Tác động có thể gồm:

- Đọc trường nhạy cảm của object đưa vào.
- Truy cập thông tin user/session hoặc cấu hình.
- Gọi method trên object có side effect, nếu engine cho phép.
- Dùng helper đọc tài nguyên, gọi dịch vụ hoặc thực thi tính năng ngoài mục đích.
- Render dữ liệu của tenant khác vì service không kiểm tra quyền trước đó.
- Gây tiêu thụ CPU/bộ nhớ qua vòng lặp, nesting hoặc helper tốn chi phí.
- Phát sinh output nguy hiểm khi autoescaping bị tắt hoặc bypass.

**Không phải mọi template engine cho phép tất cả hành vi này.** Có engine giới hạn biểu thức, có engine gần với ngôn ngữ lập trình, có engine tự động escape HTML. Vì vậy cần đánh giá **engine cụ thể, nguồn template, các object được expose và policy thực tế**.

### Hai chiều của sự tin cậy

| Thành phần | Nguồn điển hình | Rủi ro | Hướng kiểm soát |
| --- | --- | --- | --- |
| Template source | File trong deployment | Có thể chứa biểu thức có quyền | Review code, quản lý template loader |
| Template source | Người dùng, email, CMS, DB | Có thể chứa cú pháp do attacker chọn | Không biên dịch như template toàn quyền; dùng DSL hạn chế/cô lập |
| Context value | DTO đã được kiểm tra | Chủ yếu là dữ liệu | Giới hạn field, type, encoding theo output |
| Context object | ORM model, request, service | Mang nhiều field/method/capability | Chuyển thành view model tối thiểu |
| Template globals | Engine configuration | Có thể chứa function/helper quyền rộng | Audit và loại bỏ khả năng không cần |
| Filters/helpers | Plugin, developer-defined code | Có thể đọc file, network, database | Allowlist, pure helpers, policy |
| Loader/include | Template name, partial path | Có thể mở template ngoài ý định | Trusted loader, allowlist tên template |

**Một context nhỏ không tự động làm template source không tin cậy trở nên an toàn.** Engine có thể có built-in globals, đường include/import hoặc khả năng truy cập bên ngoài context.

## 3. Data injection, template injection và XSS khác nhau

Xét một giá trị người dùng:

```text
{{ 7 * 7 }}
```

Khi nó là **giá trị dữ liệu** trong một template đáng tin:

```python
template = env.get_template("customer_detail.html")
html = template.render({"customer_note": "{{ 7 * 7 }}"})
```

và trong template chỉ có:

```html
<p>{{ customer_note }}</p>
```

thì nội dung ghi chú **không được diễn giải lần thứ hai thành biểu thức**. Nó được đưa ra như dữ liệu và có thể được HTML-escape theo cấu hình. Dấu ngoặc nhọn không tự biến thành mã chỉ vì chúng xuất hiện trong giá trị.

Ngược lại, nếu ứng dụng lấy **nội dung do client gửi làm template source**:

```python
# KHÔNG AN TOÀN nếu người gọi không có quyền biên soạn template.
source = request_json["template"]
html = env.from_string(source).render(context)
```

thì `{{ 7 * 7 }}` nằm trong **ngữ pháp template** và có thể được engine đánh giá. Đây là ranh giới quan trọng của **SSTI**.

**XSS** là vấn đề riêng ở **trình duyệt**: output HTML chứa dữ liệu không tin cậy không được encode theo vị trí. Kể cả template source hoàn toàn đáng tin và context rất nhỏ, việc tắt autoescape hoặc chèn trực tiếp HTML không được làm sạch vẫn có thể tạo XSS.

### Bảng phân biệt

| Vấn đề | Interpreter/điểm lỗi | Biện pháp chính |
| --- | --- | --- |
| SSTI | Server template engine diễn giải template source không tin cậy | Chỉ dùng trusted template; không recompile dữ liệu |
| Overprivileged context | Template thấy nhiều dữ liệu/method hơn cần thiết | DTO allowlist, không truyền object đặc quyền |
| XSS | Browser diễn giải HTML/JS/CSS/URL không an toàn | Output encoding theo ngữ cảnh, sanitization khi cần |
| Authorization | Trả dữ liệu ngoài quyền hoặc gọi side effect | Kiểm tra principal, object/tenant, field trước render |
| Resource exhaustion | Vòng lặp/biểu thức/helper quá đắt | Quota, timeout, giới hạn dữ liệu và template |

Một chức năng có thể mắc **nhiều loại lỗi cùng lúc**, nên không coi một cơ chế đơn lẻ như autoescape là phương án bảo vệ toàn bộ.

## 4. Mô hình luồng dữ liệu an toàn

```mermaid
flowchart TD
    A[HTTP / queue / DB / CMS] --> B[Schema validation]
    B --> C[AuthN + AuthZ tenant, object, field]
    C --> D[Service trả dữ liệu được phép]
    D --> E[View model: field allowlist và kiểu dữ liệu hẹp]
    E --> F[Trusted template được chọn bằng allowlist]
    F --> G[Render với globals / helpers đã được review]
    G --> H[Encoding theo HTML / email / JSON / PDF]
    H --> I[Response và audit an toàn]
    J[Raw template / expression do client gửi] --> K[Không biên dịch ở engine toàn quyền]
```

Mô hình đề xuất đặt **authorization trước projection và render**. Không nên truyền toàn bộ entity rồi hy vọng template tự ẩn trường mà caller không được xem.

Bốn ranh giới cần giữ:

1. **Template source** do developer/deployment đã được review quản lý.
2. **Render context** là một projection data-only chỉ chứa các field phục vụ hiển thị.
3. **Execution capability** qua globals/helpers/filters được kiểm soát riêng, không tự động lấy từ service container.
4. **Đầu ra** được encode đúng vị trí và chỉ chứa thông tin được phép.

Nếu hệ thống cho phép một người sửa template, phải phân loại họ như **người có quyền tạo logic render**, không đơn giản như người chỉnh văn bản thuần.

## 5. Context tối thiểu là tối thiểu cả dữ liệu lẫn capability

Một context có thể nhỏ về số trường nhưng vẫn rất mạnh:

```python
# Chỉ một key nhưng chứa một service có quyền đọc toàn database.
context = {"service": admin_service}
```

Ngược lại, context gồm ba bảng dữ liệu nhỏ, chỉ có string/number/boolean, có thể là ít quyền hơn:

```python
context = {
    "customer": {
        "display_name": "Lan Nguyễn",
        "status_label": "Đang hoạt động",
    },
    "can_download_invoice": False,
}
```

Do đó không đo độ an toàn bằng số lượng key đơn thuần. Cần đánh giá hai chiều:

- **Dữ liệu:** Key này có mang token, private attribute, dữ liệu nhiều tenant, PII hoặc trường không được phép tiết lộ không?
- **Capability:** Value có phải function, object có method, database handle, request, HTTP client, filesystem, module hoặc callable helper không?

### Bốn mức cấp context

| Mức | Ví dụ | Khuyến nghị |
| --- | --- | --- |
| Primitive | String, bool, integer có giới hạn | Ưu tiên |
| DTO/collection hẹp | Dict/list của primitive và DTO đã duyệt | Ưu tiên khi cần |
| Domain object/ORM model | Entity có lazy-load và field nhạy cảm | Tránh đưa trực tiếp |
| Infrastructure object | Request, app config, DB session, service, module, logger, command runner | Không đưa vào context của template người dùng |

**DTO không phải bùa hộ mệnh.** Nếu DTO tự có method truy cập network, chứa secret trong field ẩn, hoặc getter tự gọi database, nó chưa thực sự là data-only. Projection nên được dựng **tường minh** thành các giá trị đơn giản.

## 6. Anti-pattern: truyền nguyên model, request và service

Ví dụ web framework thường gặp:

```python
# KHÔNG NÊN khi render context cần ít thông tin.
return render_template(
    "customer_detail.html",
    customer=customer_orm_entity,
    request=request,
    app_config=current_app.config,
    db=db_session,
    billing_service=billing_service,
)
```

Rủi ro:

- ORM entity có thể chứa `password_hash`, `internal_notes`, `payment_token` hoặc relationship không định dùng.
- Template có thể đọc attribute ngoài dự kiến hoặc gây **lazy loading**, tạo truy vấn database không kiểm soát.
- Request/session có thể mang cookie, header, authorization context hoặc dữ liệu riêng.
- Cấu hình ứng dụng có thể chứa key, endpoint nội bộ và secret.
- Service/DB handle mang khả năng đọc/ghi, không chỉ dữ liệu.
- Việc logging/debug context có thể làm lộ toàn bộ cấu trúc object.

**Không kết luận mỗi framework đều expose object giống nhau.** Khả năng truy cập attribute/method phụ thuộc engine, wrapper, sandbox, framework và phiên bản. Nhưng **không cần đưa các object ấy vào context** nếu template chỉ hiển thị tên và trạng thái.

### Điều không nên làm

```python
# Không tạo projection bằng cách sao chép mọi thuộc tính model.
context = {"customer": customer.__dict__}

# Không tự động serialize mọi field theo ORM.
context = {"customer": serialize_all_fields(customer)}

# Không mở rộng toàn bộ request/context vào template.
context = {**request_data, **internal_objects}
```

Những cách trên làm context thay đổi ngầm khi model hoặc request schema được thêm field. Một field nhạy cảm mới có thể tự lọt vào template mà không có review.

## 7. Thiết kế view model/DTO theo allowlist

**View model** là cấu trúc dữ liệu chỉ dành cho một màn hình hoặc loại báo cáo. Mỗi màn hình chọn đúng field cần hiển thị.

Ví dụ màn hình chi tiết khách hàng chỉ cần:

```json
{
  "customer": {
    "display_name": "Lan Nguyễn",
    "status_label": "Đang hoạt động"
  },
  "note": "Khách hàng ưu tiên liên lạc qua email"
}
```

Trong khi domain model có thể chứa:

```text
Customer
  id
  tenant_id
  email
  display_name
  status
  password_hash
  internal_risk_score
  payment_token
  private_notes
  billing_relationship
  audit_history
```

Màn hình không cần tất cả những trường này. View model nên được **xây explicit**, không tự động copy object.

### Các nguyên tắc khi projection

1. Dùng **allowlist field** theo chính template và vai trò người xem.
2. Đưa **kết quả đã phân quyền** vào projection; không chỉ ẩn field ở template.
3. Dùng **primitive hoặc mapping/list data-only**; tránh method, descriptor và lazy loader.
4. Chọn **label hiển thị đã phê duyệt** thay vì đưa business policy/service vào context để template quyết định.
5. Giới hạn độ sâu, số phần tử, kích thước string và số dòng.
6. Hạn chế **identifier nội bộ** nếu template không cần.
7. Không truyền secret rồi hy vọng người viết template "không dùng đến".
8. Viết test khẳng định **field mới ở ORM model không tự xuất hiện trong context**.

Trong các hệ thống chịu ràng buộc quyền chặt, việc query trực tiếp các cột cần thiết từ repository có thể tốt hơn load full entity rồi project sau đó. Tuy nhiên, phải tiếp tục kiểm tra owner/tenant và tránh side channel.

## 8. Python/Jinja2: template cố định, context dữ liệu hẹp

Ví dụ dùng Jinja2 minh họa cách tách **mã template** khỏi **dữ liệu khách hàng**. Mẫu được triển khai cùng ứng dụng, không lấy từ request.

### 8.1. Cấu hình template engine

```python
from jinja2 import DictLoader, Environment, StrictUndefined, select_autoescape

TRUSTED_TEMPLATES = {
    "customer_detail.html": """
        <h1>{{ customer.display_name }}</h1>
        <p>Trạng thái: {{ customer.status_label }}</p>
        <p>Ghi chú: {{ note }}</p>
    """,
    "invoice_summary.html": """
        <h1>Tóm tắt hóa đơn</h1>
        <p>{{ invoice.total_label }}</p>
    """,
}

TEMPLATE_BY_PAGE = {
    "customer-detail": "customer_detail.html",
    "invoice-summary": "invoice_summary.html",
}

env = Environment(
    loader=DictLoader(TRUSTED_TEMPLATES),
    autoescape=select_autoescape(
        enabled_extensions=("html", "xml"),
        default_for_string=True,
    ),
    undefined=StrictUndefined,
)
```

Điểm cần phân biệt:

- `DictLoader` chỉ là **ví dụ loader chứa template đáng tin**. Ứng dụng thực có thể dùng template file trong deployment, với quyền ghi và đường include/import được quản lý.
- `select_autoescape` giúp HTML-escape dữ liệu ở những template/extension được cấu hình, **không phải một SSTI sandbox**.
- `StrictUndefined` giúp phát hiện biến thiếu do lỗi tích hợp thay vì im lặng bỏ trống; **không phải cơ chế phân quyền**.
- `env` có các global/filter/test tích hợp mặc định và có thể có extension; context nhỏ **không xóa những khả năng này**. Phải audit environment và các plugin thực tế.

### 8.2. Tạo context có kiểu và phạm vi

```python
ALLOWED_STATUS_LABELS = {
    "active": "Đang hoạt động",
    "disabled": "Tạm ngừng",
}

def build_customer_context(record, note: object) -> dict:
    # record lấy từ repository đã kiểm tra tenant và quyền đọc.
    name = record.display_name
    status = record.status

    if not isinstance(name, str) or not 1 <= len(name) <= 120:
        raise ValueError("Tên khách hàng không hợp lệ")
    if not isinstance(status, str) or status not in ALLOWED_STATUS_LABELS:
        raise ValueError("Trạng thái không hợp lệ")
    if not isinstance(note, str) or len(note) > 500:
        raise ValueError("Ghi chú không hợp lệ")

    return {
        "customer": {
            "display_name": name,
            "status_label": ALLOWED_STATUS_LABELS[status],
        },
        "note": note,
    }
```

Không có `record.__dict__`, ORM session, request, service, secret hoặc config trong context. Nếu tương lai thêm `payment_token` vào model, nó **không tự xuất hiện** trong projection.

### 8.3. Render sau khi kiểm tra quyền

```python
def render_customer_page(customer_id: str, principal, repository, note: str):
    if not isinstance(customer_id, str) or not 1 <= len(customer_id) <= 64:
        raise ValueError("customerId không hợp lệ")

    # Repository phải ràng buộc tenant/owner từ principal đáng tin.
    record = repository.get_customer_for_viewer(customer_id, principal)
    if record is None:
        raise LookupError("Không tìm thấy tài nguyên được phép xem")

    context = build_customer_context(record, note)
    # Template name là hằng số phía server.
    template = env.get_template(TEMPLATE_BY_PAGE["customer-detail"])
    return template.render(context)
```

**Đây là ví dụ phòng vệ ở tầng rendering, không phải một web app hoàn chỉnh.** Repository phải kiểm tra quyền đối tượng và chỉ trả dữ liệu cho principal; HTTP handler còn cần error boundary, authentication, giới hạn request, caching hợp lệ và response headers phù hợp.

Đặc biệt: nếu ứng dụng có **template globals, context processors hoặc extension** tự tiêm thêm object, việc chỉ kiểm tra dict `context` ở hàm này **chưa xác nhận toàn bộ môi trường render là tối thiểu**.

## 9. Cách không an toàn: biến dữ liệu thành template source lần thứ hai

Một ứng dụng đôi khi cho người dùng tùy chỉnh ghi chú:

```python
note = "{{ 7 * 7 }}"
context = {"note": note}

# Đúng: note chỉ là dữ liệu trong template do server quản lý.
html = env.get_template("customer_detail.html").render(context)
```

Không nên cố "render lại" nội dung người dùng:

```python
# KHÔNG AN TOÀN khi note được kiểm soát bởi người dùng.
html = env.from_string(note).render(context)
```

Tương tự, không tạo một template source bằng phép ghép chuỗi:

```python
# KHÔNG AN TOÀN: user_note có thể trở thành cú pháp template.
source = "<p>" + user_note + "</p>"
html = env.from_string(source).render(context)
```

Vấn đề gốc không phải context có bao nhiêu field, mà là **người dùng được quyết định cú pháp chương trình template**. Context nhỏ có thể giảm một số hậu quả nhưng **không chứng minh engine không còn cách nào khác để truy cập khả năng nhạy cảm**.

### Bất biến dữ liệu

Với một ghi chú chứa `{{ 7 * 7 }}`, sau khi render qua template cố định, nó phải được hiển thị như **văn bản**, không trở thành kết quả phép tính `49`. Đây là một kiểm thử **phân biệt dữ liệu và template source**, không phải phương pháp kiểm thử khai thác phá hoại.

## 10. Jinja2: globals, filters, tests và extension nằm ngoài context dict

Một ứng dụng có thể truyền một context nhỏ nhưng environment vẫn cung cấp nhiều khả năng:

- **Globals:** giá trị và callable có thể được template tham chiếu.
- **Filters:** biến đổi dữ liệu, có thể do ứng dụng cài thêm.
- **Tests:** kiểm tra điều kiện, có thể gọi logic phức tạp.
- **Extensions:** thêm cú pháp hoặc hành vi.
- **Loader:** chọn file/template, hỗ trợ include và inheritance.
- **Object attribute access:** cơ chế engine để lấy thuộc tính trên giá trị được expose.

Ví dụ một helper được thêm vào environment:

```python
# KHÔNG NÊN đưa một helper quyền rộng vào templates thông thường.
env.globals["admin_service"] = privileged_admin_service
```

Kể cả context của mỗi lần render chỉ có `{"name": "Lan"}`, global ấy vẫn có thể hiện diện trong engine. Vì vậy **audit context phải bao gồm environment configuration**, không chỉ đối số `render(context)`.

### Nguyên tắc cấu hình

1. Không đăng ký database session, command runner, request object hoặc service đặc quyền làm global chung.
2. Chỉ đăng ký helper có **mục đích rõ, dữ liệu đầu vào hẹp, không side effect** khi thật sự cần.
3. Không tự mở một helper `getattr(object, name)`, `call(method, args)` hoặc `eval(expression)` cho template.
4. Tách engine dùng cho template thông thường khỏi engine đặc biệt có quyền cao, nếu tồn tại.
5. Quản lý template source, loader search path, quyền filesystem và file include.
6. Kiểm thử danh sách helper/global được ứng dụng cài thêm và thay đổi sau mỗi lần upgrade.

**Không nên nghĩ xóa toàn bộ globals là một chiến lược đủ bảo mật**: một template engine có thể có ngôn ngữ biểu thức, built-ins và object model riêng. Khi template source không đáng tin, lựa chọn ưu tiên là **không dùng một engine toàn năng để biên dịch** nó.

## 11. Helpers và filters: cho phép biến đổi dữ liệu, không cấp quyền mới

Một helper hợp lý có thể chỉ định dạng tiền:

```python
from decimal import Decimal

def format_amount(amount: Decimal) -> str:
    if not isinstance(amount, Decimal):
        raise ValueError("Số tiền sai kiểu")
    return f"{amount:,.2f}"
```

Nhưng nếu helper có chức năng đọc bất kỳ file, gọi URL, truy vấn database hoặc thực thi lệnh, template có thêm một **capability** ngoài dữ liệu đã được truyền.

| Helper | Tính chất | Hướng khuyến nghị |
| --- | --- | --- |
| Format số/ngày từ giá trị đã kiểm tra | Biến đổi nội dung | Cho phép khi cần; kiểm soát locale |
| Chuyển enum sang nhãn | Logic đóng, ít dữ liệu | Có thể tính ở service trước render |
| Render một partial được duyệt | Phụ thuộc template loader | Allowlist partial, audit include |
| Tự truy vấn database | I/O, quyền dữ liệu | Tránh trong template; fetch ở service |
| HTTP fetch tới URL tùy ý | Network/SSRF | Không expose dưới dạng helper tùy ý |
| Đọc file hệ thống | Filesystem | Không expose cho template user |
| Gọi shell/script | Execution capability | Không expose |
| Gọi method bất kỳ bằng tên | Dynamic dispatch | Không expose; registry operation riêng |

Nguyên tắc mạnh nhất là **template nên mô tả cách hiển thị**, không tự đi lấy dữ liệu, tự kiểm tra quyền hoặc tự kích hoạt side effect.

## 12. Django templates: dữ liệu explicit và context processors

Với Django, có thể tạo một view model hẹp:

```python
# Ví dụ service helper, không bao gồm URL routing.
def make_customer_view_model(customer, principal):
    if not principal.can_read_customer(customer.id):
        raise PermissionError("Không có quyền")

    return {
        "display_name": customer.display_name,
        "status_label": (
            "Đang hoạt động"
            if customer.status == "active"
            else "Tạm ngừng"
        ),
    }
```

Khi render:

```python
from django.shortcuts import render

def customer_detail(request, customer_id):
    customer = get_customer_for_viewer(customer_id, request.user)

    view_model = make_customer_view_model(customer, request.user)
    return render(
        request,
        "customers/detail.html",
        {"customer": view_model},
    )
```

Điểm quan trọng: với `render(request, ...)`, **context processors** được cấu hình trong template backend có thể cung cấp thêm dữ liệu ngoài dict truyền tường minh. Một dự án có thể bật processor cho `request`, authentication, messages hoặc dữ liệu chung.

Vì thế khi áp dụng “render context tối thiểu”:

- Kiểm tra danh sách **context processors** đang bật.
- Tránh processor tự đưa cả service, settings, session hoặc model quyền rộng vào mọi template.
- Giữ templates và inclusion tags có quyền truy cập dữ liệu ở mức cần thiết.
- Không tưởng rằng dict ở lời gọi `render` là **toàn bộ** context cuối cùng.
- Không bỏ các cơ chế bảo vệ khác của framework một cách thiếu cân nhắc, ví dụ CSRF cho form, chỉ để giảm một biến context.

**Django template engine và Jinja2 có ngữ pháp/cơ chế truy cập khác nhau.** Không dùng kết luận bảo mật của một engine để suy rộng cho engine còn lại; xác nhận cấu hình backend, custom tags/filters và context processors của dự án.

## 13. JavaScript/Handlebars: dữ liệu plain object và helpers giới hạn

Handlebars thường được dùng để render template với cú pháp `{{variable}}`. Với các template đã được phát triển và review, cung cấp một **plain data object** nhỏ:

```javascript
import Handlebars from "handlebars";

const TRUSTED_TEMPLATE = [
  "<h1>{{customer.displayName}}</h1>",
  "<p>{{customer.statusLabel}}</p>",
  "<p>{{note}}</p>"
].join("");

const compiled = Handlebars.compile(TRUSTED_TEMPLATE);

function renderCustomer(customer, note, principal) {
  if (!principal.canReadCustomer(customer.id)) {
    throw new Error("Không có quyền");
  }
  if (
    typeof customer.displayName !== "string" ||
    typeof note !== "string" ||
    note.length > 500
  ) {
    throw new Error("Dữ liệu không hợp lệ");
  }

  const context = {
    customer: {
      displayName: customer.displayName,
      statusLabel:
        customer.status === "active" ? "Đang hoạt động" : "Tạm ngừng"
    },
    note
  };

  return compiled(context);
}
```

Ở đây:

- `TRUSTED_TEMPLATE` là source cố định, không biên dịch dữ liệu người dùng.
- Context chỉ chứa plain object, string, không có DB handle hay service.
- Cú pháp `{{...}}` thông thường của Handlebars **HTML-escape** đầu ra theo mặc định trong ngữ cảnh hỗ trợ.
- Không dùng `{{{...}}}` (triple braces) hoặc helper trả về `SafeString` với dữ liệu không tin cậy nếu chưa có chính sách sanitization nghiêm ngặt.

### Điều cần review riêng

- **Custom helpers** có thể làm nhiều hơn việc định dạng.
- **Partials** và tên template được chọn động phải có allowlist.
- Cơ chế truy cập prototype hoặc runtime options có thay đổi theo phiên bản; không dựa vào cờ runtime để bù lại context chứa object quyền rộng.
- Dùng object literal/projection chứ không đưa nguyên request/service class instance.
- Nếu cho client gửi template source rồi `Handlebars.compile`, phải coi đó là tính năng có ranh giới tin cậy **khác**; không tự nhận là an toàn chỉ vì Handlebars bị giới hạn hơn một số engine khác.

**Context minimization vẫn có giá trị** ngay cả với template engine ít biểu thức, vì nó giảm thông tin bị phơi bày khi template bị chỉnh sửa, helper bị lạm dụng hoặc log/debug lộ context.

## 14. EJS, Pug và template engine có khả năng thực thi mạnh

Một số engine phía server cho phép template chứa cú pháp gần hoặc tương đương mã chương trình. Với những engine này, **template source** cần được coi là **code của ứng dụng**.

Ví dụ ở EJS:

```ejs
<h1><%= customer.displayName %></h1>
```

`<%= ... %>` thường xuất dữ liệu đã HTML-escape, trong khi `<%- ... %>` xuất nội dung không escape. Đây là một khác biệt liên quan XSS. Tuy nhiên, **không có kiểu output escaping nào biến template source do người dùng chỉnh sửa thành code an toàn để thực thi**.

Các nguyên tắc:

1. Chỉ biên dịch file template do developer/deployment phê duyệt.
2. Không truyền nguyên `req`, `res`, session, database handle hay Node modules làm locals.
3. Không dùng `include` hoặc path resolution dựa trên raw user input.
4. Với các template cho phép code execution, **template source không tin cậy** phải được xử lý như một tính năng chạy mã, cần isolation phù hợp hoặc thay bằng DSL giới hạn.
5. Khi ứng dụng muốn email "tùy biến", thường nên cung cấp editor gồm **placeholder dữ liệu được duyệt**, không cho nhập template code tùy ý.

**Giới hạn context không phải sandbox**: khi template engine tự cung cấp khả năng thực thi code mạnh, việc chỉ ẩn bớt locals không phải một security boundary đủ để chạy template do attacker kiểm soát.

## 15. Java/Thymeleaf và expression language: tránh expose domain services

Trong Java, một số template engine có expression language và có thể tương tác với object qua getters/methods, tùy cấu hình và engine.

Một mô hình đơn giản:

```java
import java.util.Map;
import org.thymeleaf.context.Context;

public Context makeCustomerContext(
        CustomerRecord customer, Principal principal) {

    if (!principal.canReadCustomer(customer.id())) {
        throw new SecurityException("Không có quyền");
    }

    Map<String, Object> customerView = Map.of(
        "displayName", customer.displayName(),
        "statusLabel", customer.status().equals("active")
            ? "Đang hoạt động" : "Tạm ngừng"
    );

    Context ctx = new Context();
    ctx.setVariable("customer", customerView);
    return ctx;
}
```

Đây là ví dụ tạo **context**, không phải một chương trình Thymeleaf hoàn chỉnh; template resolver, dialect và engine cần được cấu hình riêng.

Ưu tiên **Map/DTO với field có kiểu rõ** thay cho cung cấp `ApplicationContext`, Spring bean có quyền rộng, `DataSource`, `EntityManager` hoặc đối tượng config chứa secret.

**Đặc biệt với Spring integration**, các expression/dialect có thể có cơ chế truy cập bean và khả năng khác **ngoài những biến trong `Context`**. Việc giảm biến context chưa đủ để sandbox một template do người dùng viết. Hãy kiểm soát **template source, resolver, expression evaluator, bean access và những extension thực sự bật**.

Tương tự ở FreeMarker, Velocity hoặc các Java template engines khác, cần review **object wrapper, exposure level và method calls**. Đừng suy từ tên engine rằng mọi getter đều bị chặn hoặc mọi method đều có thể gọi: behavior phụ thuộc phiên bản và cấu hình.

## 16. Không cho client tự chọn tên template hoặc partial

Một endpoint có thể dùng một template engine an toàn nhưng nhận **tên template từ request**:

```python
# KHÔNG NÊN: caller tự chọn template bất kỳ trong loader.
template = env.get_template(request_json["templateName"])
return template.render(context)
```

Trong những môi trường có loader trỏ tới nhiều thư mục hoặc templates nội bộ, việc này có thể cho caller chọn mẫu không được công bố. Một số engine hỗ trợ include/inheritance làm tăng bề mặt truy cập template khác.

Tốt hơn:

```python
PAGES = {
    "customer-detail": "customer_detail.html",
    "invoice-summary": "invoice_summary.html",
}

page_key = request_json.get("page")
if not isinstance(page_key, str) or page_key not in PAGES:
    raise ValueError("Page không hỗ trợ")

template = env.get_template(PAGES[page_key])
```

**Một loader có cơ chế chống path traversal** không đồng nghĩa client được phép render mọi template mà loader nhìn thấy. Chọn đúng **tập page/partial công bố** là chính sách nghiệp vụ riêng.

Khi có tính năng template inheritance/partials, review **toàn bộ đồ thị include/import** của template được phép. Một partial có thể yêu cầu global hoặc context rộng hơn, hoặc được sửa bởi người có quyền khác với source chính.

## 17. Template do người dùng chỉnh sửa: cần một thiết kế riêng

Nhiều sản phẩm thật sự cần cho người dùng tùy chỉnh email, hóa đơn hoặc báo cáo. Có thể có hai yêu cầu rất khác nhau:

1. **Tùy chỉnh nội dung**: người dùng sửa tiêu đề, đoạn văn, màu sắc và chọn placeholder.
2. **Tùy chỉnh chương trình template**: người dùng viết biểu thức, vòng lặp, include, gọi helper hoặc truy cập field tùy ý.

Nếu chỉ cần tùy chỉnh nội dung, **không dùng engine template toàn quyền** để thực thi source người dùng. Thiết kế có thể dùng:

- Editor giàu nội dung với tập thẻ/thuộc tính được cho phép.
- Placeholder enum như `customer_name`, `invoice_total`.
- Các block cố định kiểu text/image/table, được validate bằng schema.
- DSL có AST, node types, depth và operations giới hạn.
- Bộ dựng tài liệu theo component, không cho gọi function tùy ý.

### Ví dụ một hợp đồng placeholder

```json
{
  "title": "Hóa đơn của {{customer_name}}",
  "body": "Tổng tiền: {{invoice_total}}",
  "placeholders": ["customer_name", "invoice_total"]
}
```

Đây chỉ là **dữ liệu mô tả mẫu**. Backend có thể thay placeholder đã xác nhận bằng giá trị đã phân quyền theo một trình thay thế chuyên dụng, **không chuyển nguyên văn bản này vào một template engine có quyền thực thi expression**.

Nếu business thực sự cần người dùng viết template code, phải áp dụng mô hình tin cậy/cô lập như với việc chạy mã:

- Phân quyền tác giả/chủ sở hữu template.
- Engine/DSL phù hợp có hạn chế khả năng, không dùng engine toàn quyền của service chính.
- Data-only context và không cấp secrets/helpers đặc quyền.
- Giới hạn CPU, RAM, số vòng lặp, độ sâu, thời gian và output.
- Isolation ở mức process/container/security domain khi phù hợp.
- Không có file/network/DB access trừ khả năng được thiết kế rõ.
- Kiểm thử bypass và xem xét cập nhật thư viện.
- Không tuyên bố "sandbox an toàn tuyệt đối" chỉ vì đã bật một tùy chọn sandbox.

## 18. Jinja2 SandboxedEnvironment: hữu ích nhưng không thay thiết kế

Jinja2 có `SandboxedEnvironment` để hạn chế một số dạng truy cập thuộc tính và lời gọi trong template. Đây có thể là một phần của defense-in-depth khi có nhu cầu kiểm soát template nâng cao.

Nhưng cần tránh ba ngộ nhận:

- **Sandbox không thay authorization**: Nếu context chứa dữ liệu tenant B, bản thân template không nên quyết định có trả dữ liệu đó hay không.
- **Sandbox không thay tối thiểu hóa context**: Đừng đưa DB session, admin service, request hoặc secrets vào rồi trông cậy hoàn toàn vào danh sách thuộc tính bị chặn.
- **Sandbox không biến mã tùy ý thành an toàn tuyệt đối**: Vẫn cần cập nhật engine, kiểm thử, giới hạn tài nguyên và ranh giới thực thi phù hợp với threat model.

Nên ưu tiên theo thứ tự: **không nhận template source không tin cậy → dùng engine/template ít quyền hơn → chỉ expose DTO → kiểm soát globals/filters → sandbox/isolation khi phải hỗ trợ template do người dùng viết**.

## 19. Dữ liệu đa tenant: phân quyền trước render, không ẩn bằng template

Giả sử service tải một ORM entity của khách hàng thuộc tenant B nhưng principal thuộc tenant A. Nếu template chỉ hiển thị `customer.display_name`, vẫn là **rò dữ liệu** nếu quyền đọc chưa được kiểm tra.

Sai lầm:

```python
# Không đủ: hiển thị ít field nhưng truy xuất đối tượng không theo quyền.
customer = repository.get_by_id(customer_id_from_request)
context = {"customer": {"display_name": customer.display_name}}
```

Cách đúng về nguyên tắc:

```python
customer = repository.get_by_id_for_tenant(
    customer_id,
    principal.tenant_id,
)
if customer is None:
    raise LookupError("Không có tài nguyên được phép xem")

context = {
    "customer": {
        "display_name": customer.display_name,
    }
}
```

**Vì sao không kiểm tra quyền trong template?** Template có thể được reuse ở email job, export PDF, API khác hoặc một renderer thứ hai. Ẩn/hiện thông tin trong template chỉ là quyết định presentation, không phải ranh giới quyền đáng tin.

### Phân quyền theo field

Có thể người dùng được thấy tên khách hàng nhưng không được xem `internal_risk_score` hoặc `private_notes`. Context phải được project theo **quyền field**, không chỉ theo quyền xem entity.

Việc template không có câu lệnh hiển thị `private_notes` hôm nay không phải lý do để đưa trường đó vào context. Một template/partial mới ngày mai có thể vô tình dùng nó.

## 20. Nested object, list và lazy loading là các bẫy của context rộng

Một context có thể trông nhỏ vì chỉ chứa một key:

```python
context = {"order": order_orm_entity}
```

Nhưng `order` có thể liên kết tới `customer`, `payments`, `owner`, `audit_events` và nhiều collections lazy-load khác. Template có vòng lặp qua relationship có thể:

- Gây N+1 queries hoặc truy vấn dài.
- Đọc dữ liệu không thuộc quyền.
- Vô tình mở field nhạy cảm trên entity liên quan.
- Tạo output quá lớn hoặc vượt quota.
- Thực hiện code từ property/getter có side effect.

### Đúng hơn: projection giới hạn độ sâu và số lượng

```python
MAX_LINES = 20

def build_invoice_context(invoice, lines):
    if not isinstance(lines, list) or len(lines) > MAX_LINES:
        raise ValueError("Số dòng hóa đơn không hợp lệ")

    line_views = []
    for line in lines:
        if not isinstance(line.description, str):
            raise ValueError("Mô tả sai kiểu")
        if len(line.description) > 200:
            raise ValueError("Mô tả quá dài")

        line_views.append({
            "description": line.description,
            "quantity": int(line.quantity),
            "amount_label": format_amount(line.amount),
        })

    return {
        "invoice": {
            "number": invoice.public_number,
            "total_label": format_amount(invoice.total),
        },
        "lines": line_views,
    }
```

`format_amount` trong ví dụ là hàm định dạng đã kiểm tra đầu vào ở service layer, không nhất thiết là helper có quyền bên trong engine.

**Không sử dụng `int(...)` như validation chung** nếu input chưa được xác thực; ở đây giả định quantity đã có kiểu số nguyên từ model đáng tin và phải được kiểm tra range trước đó. Trong hệ thống thực, hãy kiểm tra cả min/max và quy tắc làm tròn của giá trị tiền.

## 21. Autoescaping: cần thiết cho HTML nhưng không phải SSTI defense

Các template HTML nên tự động escape dữ liệu theo mặc định. Ví dụ:

```html
<p>{{ customer.display_name }}</p>
```

Với text do người dùng nhập `<script>alert(1)</script>`, trình render có HTML autoescape sẽ xuất ký tự đặc biệt như dữ liệu:

```html
<p>&lt;script&gt;alert(1)&lt;/script&gt;</p>
```

Nhưng không nên hiểu rằng **HTML autoescape là biện pháp ngăn template injection**. Nếu input đã trở thành template source, engine có thể đánh giá biểu thức **trước khi** xuất HTML được escape.

### Những ngữ cảnh cần kiểm tra riêng

| Vị trí output | Vì sao cần bảo vệ riêng? |
| --- | --- |
| HTML text node | Encode `<`, `>`, `&` theo HTML text |
| HTML attribute | Quote và encode đúng thuộc tính; không nội suy raw attribute name |
| URL attribute | Kiểm tra scheme/host/đích; HTML escaping không chặn `javascript:` |
| JavaScript inline | Không đưa text trực tiếp vào source JS; dùng JSON serialization đúng cách |
| CSS/style | Tránh nội suy raw CSS expression; chọn style từ allowlist |
| Raw HTML/Markdown | Sanitization nếu cho phép markup, theo policy rõ ràng |
| Plain-text email | Không cần HTML escaping nhưng vẫn giữ template source tin cậy |
| PDF/CSV/XML | Serializer/escaping đúng định dạng; CSV formula injection có thể là rủi ro riêng |

Không dùng `|safe`, `Markup`, Handlebars triple braces, EJS unescaped output hoặc cơ chế tương đương với dữ liệu không tin cậy chỉ để "giữ định dạng". Nếu cần rich text, sanitize theo **ngữ cảnh HTML được phép** rồi quản lý vòng đời/sources của kết quả.

## 22. URL, file path và tên tài nguyên trong context

Một context nhỏ vẫn có thể chứa một **URL nguy hiểm**, nếu không kiểm tra ngữ nghĩa:

```python
context = {
    "link_label": "Xem hóa đơn",
    "link_url": user_supplied_url,
}
```

Kể cả template có escape HTML attribute đúng, URL có thể chỉ tới endpoint giả mạo, host ngoài quyền hoặc scheme không được phép.

Ưu tiên:

- Tạo URL qua **route/reverse URL builder** của ứng dụng.
- Cho người dùng chọn **resource ID** thay vì URL tùy ý.
- Với URL bên ngoài được phép, parse và áp dụng policy scheme/host/redirect/phân quyền.
- Không biến context thành một khả năng file/network bằng cách truyền object loader, filesystem path root hoặc HTTP client.
- Khi template có ảnh/asset, chỉ cho dùng asset key được duyệt hoặc URL đã kiểm tra.

Tương tự, một chuỗi file path do user nhập có thể thành vấn đề nếu được helper dùng để mở file, dù chuỗi đó được HTML-escaped khi hiển thị.

## 23. Template caching và rò dữ liệu giữa tenant

Template engine có thể cache **compiled template**, ứng dụng có thể cache **rendered HTML**. Đây là hai loại cache khác nhau:

1. **Compiled template cache:** thường chỉ giữ mã/template đã compile; cần quản lý nguồn template, version và loader.
2. **Rendered-output cache:** giữ nội dung đã điền dữ liệu, có thể chứa thông tin khách hàng/tenant.

Nếu cache HTML theo mỗi `template_name` mà không phân biệt principal, tenant hoặc resource, user A có thể nhận trang đã render cho user B.

Ví dụ anti-pattern:

```python
# KHÔNG AN TOÀN nếu HTML thay đổi theo customer/tenant.
cached_html = cache.get("customer_detail.html")
if cached_html is not None:
    return cached_html
```

Cần thiết kế khóa cache, policy `Cache-Control`, thời gian lưu và cơ chế invalidation phù hợp **quyền truy cập**. Với dữ liệu riêng hoặc quyền thay đổi nhanh, thường nên tránh cache shared rendered HTML hoặc bảo đảm cache scope chính xác và kiểm tra quyền trên mỗi request.

Context tối thiểu giảm dữ liệu bị lộ khi cache sai, nhưng **không sửa bug cross-tenant cache**. Tương tự, không để context object hoặc mutable global chia sẻ giữa request gây trộn dữ liệu khi render đồng thời.

## 24. Logging, exception và debug context có thể làm lộ secrets

Khi template render thất bại, lỗi có thể chứa tên biến, expression, đường dẫn template, một phần input hoặc stack trace. Nếu debug view/log ghi nguyên context, bí mật sẽ xuất hiện dù template không dùng đến.

Các kênh cần kiểm tra:

- HTTP response lỗi và trang debug.
- Log ứng dụng hoặc exception tracker.
- Trace/APM attributes.
- Email preview/test gửi tới địa chỉ quản trị.
- Job status khi render PDF/email bất đồng bộ.
- File xuất tạm, snapshot và thông báo hỗ trợ.
- Screenshot của công cụ QA nếu dữ liệu thật được đưa vào preview.

### Policy log tối thiểu

Nên ghi **template key đã phê duyệt**, request/job ID, mã lỗi, khoảng thời gian và loại output; tránh log cả context hoặc secret. Nếu cần chẩn đoán, sử dụng dữ liệu giả, redaction, quyền truy cập có kiểm soát và retention rõ.

Ví dụ response công khai:

```json
{
  "error": {
    "code": "RENDER_FAILED",
    "message": "Không thể tạo nội dung hiển thị.",
    "requestId": "req-6d27"
  }
}
```

Không trả nguyên expression hoặc trace từ template engine ra client. Việc che lỗi là một lớp riêng; **một template injection có thể vẫn xảy ra mà không hiện stack trace**.

## 25. Kiểm thử render context tối thiểu theo lớp

### 25.1. Unit test cho projection

Xác minh:

- Context chỉ chứa những **key đã được duyệt**.
- Nested object chỉ chứa field được phép.
- Không có ORM instance, request, session, DB handle, service, callable hoặc secret.
- Khi domain model thêm field nhạy cảm, context **không đổi shape**.
- Chuỗi, số, boolean, list đúng kiểu/range; không dùng `**record.__dict__`.
- List có giới hạn số phần tử, độ sâu và chiều dài string.
- Permission được kiểm tra **trước khi truy cập dữ liệu nhạy cảm và trước render**.

### 25.2. Unit test cho template source/data separation

Xác minh:

- Input chứa `{{ 7 * 7 }}` xuất hiện như **văn bản**, không được diễn giải lại.
- Dữ liệu HTML như `<script>` được encode tại vị trí text node.
- Người dùng không chọn raw template source hoặc template path.
- Template key ngoài allowlist bị từ chối.
- Undefined variable làm test fail rõ ràng thay vì âm thầm sinh output thiếu.
- Engine globals/helpers được audit theo chính sách.

### 25.3. Integration test

Chạy với cấu hình engine/framework thực tế để kiểm tra:

- Context processors, globals, filters, partials, layout, includes và các extension.
- Truy vấn/side effects ẩn qua getter, property hoặc ORM lazy-loading.
- Cross-tenant data và field authorization.
- Lỗi render, log, APM và debug pages không lộ context/secret.
- Output encoding theo HTML attribute, URL, JS và email/PDF nếu có.
- Cache compiled-template và rendered-output không trộn quyền/dữ liệu.
- Timeout, độ lớn output, vòng lặp và số phần tử của danh sách.

**Không nên coi một test dùng engine khác làm bằng chứng đủ**: Jinja2, DjangoTemplates, Handlebars, EJS, Thymeleaf và các phiên bản khác nhau có quyền/semantics khác nhau.

## 26. Pytest: chứng minh projection không chứa object đặc quyền

Ví dụ sau có thể đặt trong test của component Jinja2 ở mục 8.

```python
from dataclasses import dataclass

@dataclass
class FakeCustomer:
    id: str
    display_name: str
    status: str
    password_hash: str
    payment_token: str
    internal_notes: str

def test_context_contains_only_approved_fields():
    record = FakeCustomer(
        id="customer-1",
        display_name="Lan",
        status="active",
        password_hash="hash-secret",
        payment_token="payment-secret",
        internal_notes="chỉ dành cho nội bộ",
    )

    ctx = build_customer_context(record, "Xin chào")

    assert set(ctx) == {"customer", "note"}
    assert set(ctx["customer"]) == {"display_name", "status_label"}
    assert ctx["customer"]["display_name"] == "Lan"

    serialized = repr(ctx)
    assert "hash-secret" not in serialized
    assert "payment-secret" not in serialized
    assert "chỉ dành cho nội bộ" not in serialized
```

Test này cố tình thêm field nhạy cảm vào domain object để kiểm tra **không tự copy** chúng vào projection. Nó không chứng minh database và API đã kiểm tra quyền người xem; cần test tích hợp.

### Kiểm thử dữ liệu giống biểu thức template không được đánh giá

```python
def test_user_text_remains_literal_not_template_source():
    record = FakeCustomer(
        id="customer-1",
        display_name="Lan",
        status="active",
        password_hash="secret",
        payment_token="secret",
        internal_notes="secret",
    )

    html = env.get_template("customer_detail.html").render(
        build_customer_context(record, "{{ 7 * 7 }}")
    )

    assert "{{ 7 * 7 }}" in html
    # Không có bước compile/render lại nội dung ghi chú.
```

### Kiểm thử HTML encoding cho dữ liệu

```python
def test_html_text_is_escaped():
    record = FakeCustomer(
        id="customer-1",
        display_name="<script>alert(1)</script>",
        status="active",
        password_hash="secret",
        payment_token="secret",
        internal_notes="secret",
    )

    html = env.get_template("customer_detail.html").render(
        build_customer_context(record, "Ghi chú bình thường")
    )

    assert "&lt;script&gt;" in html
    assert "<script>alert(1)</script>" not in html
```

Các test trên dùng **dữ liệu kiểm thử vô hại**. Không cần payload thực thi lệnh hoặc đọc file để xác minh nguyên tắc "data không trở thành template source".

## 27. Test ma trận rủi ro

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Template key hợp lệ | Chọn đúng trusted template |
| Template key ngoài allowlist | Từ chối trước loader |
| Raw template text từ client | Không compile trong engine đặc quyền |
| Context chỉ cần display name | Không chứa entity, request, DB, config |
| Entity có thêm `payment_token` | Projection không tự lộ field |
| Template tham chiếu biến không khai báo | Lỗi được xử lý an toàn |
| Input chứa `{{ 7 * 7 }}` | Xuất như dữ liệu, không đánh giá thành biểu thức |
| Text chứa HTML markup | Encode theo vị trí output |
| URL có scheme ngoài policy | Không trở thành đường link được chấp thuận |
| Raw HTML qua `safe` hoặc triple braces | Bị loại bỏ hoặc sanitize theo chính sách |
| Helper đòi quyền file/HTTP | Không đăng ký trong environment thông thường |
| Framework tự thêm `request` | Được audit và hạn chế theo yêu cầu |
| Partial/include từ tên người dùng | Chỉ chọn từ tập template đã duyệt |
| Context chứa ORM lazy relationship | Không expose; dữ liệu được fetch trước với quyền |
| Tenant A yêu cầu entity tenant B | Không fetch/render dữ liệu B |
| Role chỉ xem public field | Context không chứa private field |
| Invoice có 100.000 dòng | Từ chối/giới hạn và phân trang |
| Rendered HTML cache dùng chung tenant | Không để cross-tenant cache hit |
| Template error trong job email | Không log raw context và secret |
| Stored template hoặc saved notification | Validate nguồn và quyền tại lúc render |
| Template engine nâng phiên bản | Chạy regression cho globals, helpers và output |
| AI tool yêu cầu render template tùy ý | Chỉ nhận template key và data schema được duyệt |

Ma trận kiểm thử cần gắn với **engine, cấu hình và template thực tế**; một kết quả chỉ nói lên bề mặt đã được kiểm tra, không chứng minh mọi hệ template đều an toàn.

## 28. Saved templates và second-order template injection

Một hệ thống có thể lưu nội dung do người dùng nhập rồi nhiều giờ sau đưa vào bộ render:

```text
Người dùng chỉnh email thông báo
    ↓
Database lưu văn bản
    ↓
Worker tải mẫu đã lưu
    ↓
Template engine biên dịch văn bản như template source
    ↓
Biểu thức do người dùng chọn được diễn giải
```

Đây là một dạng **second-order template injection**: điểm nguy hiểm nằm ở **lần sử dụng sau**, không nhất thiết lúc dữ liệu được ghi vào database.

Cách phòng vệ:

1. Xác định nội dung được lưu là **text data**, **rich text đã sanitize**, hay **template source có quyền**.
2. Với người dùng thường, ưu tiên chỉ cho placeholder/blocks thuộc **DSL đóng**, không cho template engine toàn quyền biên dịch tùy ý.
3. Nếu business cho phép template nâng cao, phân quyền tác giả, kiểm soát nguồn, sử dụng isolated rendering và data-only context.
4. Worker phải validate **schema, quyền, template version, giới hạn tài nguyên và tenant** khi chạy.
5. Không cho saved context tự chứa object quyền rộng hoặc đường dẫn template/plugin do client chỉ định.
6. Audit và regression test toàn bộ luồng tạo → lưu → render → xuất/gửi → cleanup.

Tương tự với template lấy từ CMS, webhook, tệp tải lên, bài viết, kết quả OCR hoặc nội dung do AI tạo. **Lưu trữ không tự làm cú pháp template trở nên đáng tin**.

## 29. AI tool và prompt injection ở ranh giới render

Một AI assistant có thể soạn nội dung email hoặc đề xuất bản xem trước. Nếu tool cho phép:

```json
{
  "templateSource": "arbitrary template source",
  "context": "full application objects"
}
```

thì mô hình hoặc tài liệu ít tin cậy có khả năng gián tiếp quyết định nội dung mà template engine diễn giải, đồng thời truy cập context rộng.

Hợp đồng tốt hơn:

```json
{
  "templateKey": "invoice-summary",
  "invoiceId": "invoice-481",
  "language": "vi"
}
```

Server có trách nhiệm:

- Map `templateKey` sang template đã được phê duyệt.
- Kiểm tra quyền xem `invoiceId` theo principal và tenant.
- Chỉ tạo DTO cần hiển thị.
- Không cho AI tự chọn helpers, engine globals, template expression hoặc template path.
- Với email gửi ra ngoài, xác nhận hành động/đích gửi theo policy riêng, không dựa vào prompt.
- Đặt giới hạn kích thước và nội dung output, log/audit phù hợp.

**SSTI và prompt injection là hai ranh giới khác nhau.** Cấu hình render an toàn không thay thế authorization của AI tool, và tool schema an toàn không cho phép tự tin biên dịch source template do người dùng không được cấp quyền cung cấp.

## 30. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| "Context chỉ có một key thì chắc chắn an toàn." | Một key có thể là admin service, request hoặc DB connection. |
| "Đã autoescape HTML thì không có SSTI." | Autoescape xử lý đầu ra; SSTI xảy ra ở lúc engine đánh giá source. |
| "Đã dùng `StrictUndefined` là sandbox." | Nó hỗ trợ phát hiện biến thiếu, không phải ranh giới quyền. |
| "Xóa vài field trong template là đã giấu secret." | Nếu secret vẫn nằm trong context, có thể bị truy cập bởi template khác hoặc lộ khi debug. |
| "DTO nào cũng data-only." | DTO có thể có method, getter lazy hoặc object lồng chứa capability. |
| "Jinja sandbox bảo đảm template bất kỳ an toàn." | Cần threat model, cập nhật, cô lập, quota và giới hạn context. |
| "Django render chỉ dùng dict truyền vào." | Context processors có thể bổ sung dữ liệu. |
| "Handlebars không thể tạo vấn đề khi helper tùy ý." | Helpers/partials và runtime options có khả năng riêng, phải audit. |
| "Template source và template value đều chỉ là string." | Vai trò tại interpreter quyết định có bị thực thi thành expression không. |
| "Không có template injection nếu chỉ nhận template name." | Tên template từ client vẫn có thể chọn nguồn/mẫu ngoài chính sách. |
| "Chỉ cần field-level hiding ở UI." | Phải phân quyền và projection tại service/backend. |
| "ORM model không bị render thì không thể lộ." | Getter/debug/cache/partial/template sửa sau có thể dùng nó. |
| "HTML-escaped URL chắc chắn an toàn." | Còn scheme, host và target policy. |
| "Compiled template cache và rendered HTML cache giống nhau." | Rendered HTML chứa dữ liệu người dùng và cần scope quyền riêng. |
| "Template từ database là đáng tin." | Nó có thể được người dùng lưu trước đó, tạo second-order injection. |
| "Mỗi template đều được phép dùng mọi helper." | Helper có thể mang capability file/network/DB ngoài nhu cầu. |
| "Hạn chế context đủ để chạy source template của attacker." | Engine còn built-ins/filters/loader; không coi context nhỏ là sandbox. |

## 31. Tình huống tổng hợp: render hóa đơn cho nhiều tenant

Một dịch vụ có khả năng tạo trang chi tiết hóa đơn, gửi email và xuất PDF.

### Thiết kế phòng vệ

1. **API:** Client gửi `invoiceId` và `templateKey` thuộc enum; không gửi raw template source.
2. **Authorization:** Service kiểm tra principal có quyền xem hóa đơn, trường dữ liệu và tenant.
3. **Data fetch:** Repository chỉ lấy dữ liệu cần thiết hoặc project entity trước render.
4. **View model:** Chỉ đưa `invoice_number`, `customer_display_name`, `total_label` và tối đa N dòng hàng đã được kiểm tra.
5. **Template source:** Backend chọn file template từ registry/loader tin cậy; không nhận path hoặc include source tùy ý.
6. **Execution capabilities:** Không cung cấp database, request, config, command runner hoặc HTTP client cho template; helpers chỉ định dạng dữ liệu.
7. **Output:** Autoescape phù hợp HTML/email; URL được dựng từ route được phép; không dùng raw HTML ngoài policy.
8. **Jobs:** Saved notification dùng template key và dữ liệu đã validate; worker kiểm tra quyền/tài nguyên khi chạy.
9. **Caching:** Compiled template cache được version, rendered output cache theo đúng tenant/resource hoặc không cache dữ liệu riêng.
10. **Observability:** Log mã sự kiện, request/job ID, duration; không log toàn context, secrets hay raw stack trace.
11. **Tests:** Data-only context, SSTI probe vô hại, XSS encoding, quyền field/tenant, giới hạn dòng hàng, lỗi và phiên bản engine.

```mermaid
flowchart LR
    A[API invoiceId + templateKey] --> B[Schema + AuthZ]
    B --> C[Repository đúng tenant]
    C --> D[DTO tối thiểu]
    D --> E[Trusted template + audited helpers]
    E --> F[Render / output encoding]
    F --> G[Email / HTML / PDF đúng quyền]
    H[Raw template source từ client] --> I[Từ chối]
```

Một người dùng được quyền xem **hóa đơn A** không tự có quyền xem **hóa đơn B** chỉ vì cả hai dùng cùng template. Cùng một template có thể được dùng cho nhiều tenant, nhưng **context phải được tạo mới đúng quyền cho từng lần render**.

### Chỉ số kiểm soát hữu ích

- Số field trong DTO khác với danh sách cho phép: phải bằng 0.
- Số helper quyền file/network/DB trong environment thông thường: hướng tới 0.
- Tỷ lệ render từ raw template source không được cấp quyền: phải bằng 0.
- Số sự kiện lộ secret trong response/log/output: phải bằng 0.
- Những phép render vượt page size/quota/time budget: phải bị chặn hoặc phân loại rõ.

Các con số này chỉ có ý nghĩa khi được đo trong đúng phạm vi hệ thống và quyền truy cập; không dùng chúng thay cho kiểm thử nội dung template và authorization.

## 32. Checklist review render context

- [ ] Template source có phải file/mã được review, không phải text lấy trực tiếp từ client?
- [ ] Tên template/partial/include có được chọn qua allowlist của server không?
- [ ] Context có phải projection DTO explicit, chỉ chứa field cần hiển thị?
- [ ] Có truyền raw ORM entity, request, session, application settings, DB/service/client HTTP hay module vào context không?
- [ ] Có object lồng, getter, method, lazy relationship hoặc callable có khả năng gây side effect không?
- [ ] Có kiểm tra quyền tenant, owner, role và field **trước khi lấy dữ liệu và render** không?
- [ ] View model có giới hạn kiểu, độ sâu, số phần tử và string length không?
- [ ] Có audit engine globals, filters, tests, extensions, context processors và loaders không?
- [ ] Có helper truy cập filesystem/network/database hoặc gọi method tùy ý không?
- [ ] Template source do người dùng lưu có bị biên dịch bởi engine toàn quyền không?
- [ ] Với template tùy chỉnh, có DSL hạn chế, isolation, quotas và permission review phù hợp không?
- [ ] Các giá trị giống `{{ 7 * 7 }}` có được giữ như dữ liệu thay vì recompile không?
- [ ] HTML text/attribute/URL/JS/CSS có encoding và validation đúng ngữ cảnh không?
- [ ] Có tránh `|safe`, triple braces, raw HTML output đối với dữ liệu ngoài không tin cậy không?
- [ ] Context trong background job hoặc cache có bị reuse giữa người dùng/tenant không?
- [ ] Rendered HTML cache có scope và invalidation theo quyền không?
- [ ] Lỗi template, debug, log, APM, email preview và file tạm có được che dữ liệu nhạy cảm không?
- [ ] Có unit test projection, test engine thực, kiểm thử tenant/role và regression sau khi thêm field/helper không?
- [ ] Nếu template gọi tiếp SQL/LDAP/shell/XPath hoặc AI tool, các sink đó có bảo vệ riêng không?

## 33. Ghi nhớ

**Render context tối thiểu** nghĩa là chỉ cung cấp những **dữ liệu và khả năng thực thi thực sự cần thiết** cho một template đã được phê duyệt. Đừng đưa nguyên ORM entity, request, session, settings, service hoặc database vào template chỉ vì chúng sẵn có. Hãy dựng **DTO/view model data-only** theo allowlist, sau khi kiểm tra quyền tenant/đối tượng/trường.

Bảo vệ quan trọng nhất của **server-side template injection** vẫn là **không để nội dung không tin cậy trở thành template source của một engine có khả năng thực thi**. Context nhỏ, globals/helpers được audit, sandbox và resource limits là các lớp hỗ trợ, **không phải lời bảo đảm** rằng một template do attacker kiểm soát có thể chạy an toàn trong process đặc quyền.

Sau cùng, **output encoding đúng ngữ cảnh, authorization, quản lý template loader, caching và kiểm thử nhiều lớp** phải đi cùng nhau. Bất biến cần giữ: **Người dùng cung cấp nội dung và lựa chọn nghiệp vụ được phép; ứng dụng kiểm soát cú pháp template, quyền truy cập và năng lực của hệ thống render**.
