# Truyền secret vào template: anti-pattern phơi lộ bí mật qua render và cách thiết kế an toàn

> **Chương:** Anti-pattern  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — ngăn dữ liệu không tin cậy bị diễn giải thành cú pháp thực thi như SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; áp dụng tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh.  
> **Bài học:** *Truyền secret vào template* — vì sao đưa mật khẩu, access token, API key, session, khóa ký, thông tin xác thực của service hoặc toàn bộ cấu hình chứa bí mật vào template context/source/helpers là một anti-pattern đặc biệt nguy hiểm khi gặp SSTI, XSS, sai sót serialization, log hay cache.  
> **Phạm vi:** Các secret, địa chỉ và tên tài nguyên trong ví dụ đều giả lập. Không đưa secret thật vào test/log/prompt để chứng minh nguy cơ. Nội dung hướng đến thiết kế phòng thủ và sửa sai, không phải hướng dẫn lấy cắp credentials.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận ra **secret-bearing context** dù template chỉ hiển thị những field vô hại.
2. Mô tả đường đi từ source dữ liệu chưa tin cậy đến template engine, rồi tới HTML, email, PDF, log, cache và trình duyệt.
3. Giải thích vì sao **SSTI, expression injection, sandbox escape, object introspection, helper misuse** có thể làm lộ secret được đặt sẵn trong môi trường render.
4. Phân biệt **template source** (cú pháp do ứng dụng sở hữu), **template data** (biến cần hiển thị) và **privileged capability** (ký, gửi, truy vấn, gọi API).
5. Tạo view model/DTO allowlist chỉ chứa dữ liệu đã được phê duyệt để xuất; không đưa domain entity, service container, request, environment hay cấu hình toàn cục vào template.
6. Thiết kế secret access theo **least privilege**, thông qua backend service/credential broker và operation-specific API, thay vì cho renderer đọc raw key/token.
7. Bảo vệ các đường xuất thứ cấp: SSR hydration JSON, hidden DOM fields, HTML attributes, email headers, PDF metadata, logs, exceptions, cached fragments và LLM/tool context.
8. Xây policy khi có nhu cầu thực sự render một **one-time code hoặc link nhạy cảm**: scope, TTL, đối tượng nhận, kênh gửi, không log, không cache và giới hạn disclosure.
9. Viết kiểm thử kiểm **secret không có trong context, render output, serialization, cache hay tool calls**, gồm positive controls và cross-tenant fixtures.
10. Thiết kế incident response khi phát hiện template có khả năng truy cập secret: containment, xác định nguồn, rotate/revoke theo rủi ro, kiểm artifacts đã phát hành và hồi quy.

## 1. Anti-pattern “Truyền secret vào template” là gì?

**Anti-pattern** này xảy ra khi ứng dụng đưa **thông tin bí mật hoặc một đối tượng có thể truy cập bí mật** vào môi trường render/template dù nhiệm vụ của template chỉ là tạo nội dung. Đối tượng có thể bao gồm:

- API key, OAuth access token, refresh token, webhook signing secret.
- Password, database connection string có credentials, SMTP password.
- Session cookie/session object, internal service token, service-account key.
- Private signing/decryption key, JWT signing key, cloud credentials.
- Secret store client/Vault handle có quyền lấy nhiều secrets.
- `request`, `app`, `config`, `settings`, `container` hoặc domain object chứa secret ở nested property.
- Một callback/helper như `getSecret(name)`, `signAnything(data)`, `httpRequest(url)`.
- Dump debug của application context, exception hoặc environment variables.

Ví dụ:

```python
# KHÔNG NÊN: config chứa credential bị đưa vào render context.
context = {
    "display_name": profile.display_name,
    "config": {
        "site_title": "My Portal",
        "smtp_password": smtp_password,
        "payments_api_key": payments_api_key,
    },
}
return render_template("profile.html", **context)
```

Dù template `profile.html` hiện tại chỉ dùng `display_name`, bí mật **vẫn nằm trong vùng dữ liệu renderer có thể truy cập**. Một thay đổi template, extension/filter, cấu hình debug, object traversal hoặc bug về output có thể tạo đường lộ.

**Nguyên tắc:** dữ liệu không nên được cấp tới thành phần không cần nó. **Output escaping không thể bảo vệ một secret vốn không nên được render.**

### 1.1. Secret có thể rò mà không cần SSTI

Một template author vô tình viết `{{ config.payments_api_key }}`, một framework serialize toàn bộ context vào HTML hydration state, hoặc một template error page dump object; những đường này có thể phơi lộ dữ liệu ngay cả khi attacker **không kiểm soát template source**.

### 1.2. SSTI làm anti-pattern trầm trọng hơn

Nếu template source/expression có một phần do user kiểm soát, engine có thể diễn giải văn bản như lệnh/biểu thức. Khi secret đã được cung cấp trong context, attacker không cần tạo mới quyền truy cập secret: chỉ cần một cách khiến template **đọc và đưa giá trị ra sink**. Tùy engine, sandbox, object exposure và version, khả năng đó khác nhau. Không mặc định mọi engine cho truy cập arbitrary properties, nhưng phải tránh cấp secrets ngay từ đầu.

### 1.3. Bài học không phải “không bao giờ dùng secret trong backend”

Backend có thể cần token để gọi provider hoặc khóa để ký kết quả. Vấn đề là **đặt raw secret trong ngữ cảnh được biên dịch/render và có khả năng chảy ra output**, thay vì dùng nó trong một backend capability chuyên trách với interface hẹp.

## 2. Phân biệt secret, dữ liệu nhạy cảm và dữ liệu công khai

| Loại | Ví dụ | Có nên truyền vào template? |
|---|---|---|
| Public display data | Tên sản phẩm, tiêu đề công khai | Có, qua typed/authorized data model và output encoding |
| Personal data | Tên người dùng, email nhận hóa đơn | Chỉ trường được phép, đúng người nhận/tenant và retention |
| Credential secret | Access/refresh token, API key, DB password | **Không** vào template context/source |
| Cryptographic secret | Private key, HMAC key, encryption key | **Không**; chỉ backend signer/crypto service sử dụng |
| Session secret | Session ID, cookie token, bearer token | **Không** xuất vào HTML/email/cache/log |
| One-time challenge value | OTP, email verification link/token | Ngoại lệ có kiểm soát khi chính tác vụ là chuyển cho đúng người nhận |
| Public identifier | OAuth client ID công khai, public API base URL | Có thể, nếu phân loại và không chứa credential |
| Derived status | `isPaymentConfigured`, `hasVerifiedEmail` | Thường tốt hơn đưa raw secret/cấu hình |
| Signed artifact | Short-lived signed URL tạo bởi backend | Chỉ khi user/recipient được phép và TTL/scope phù hợp |
| Privileged object | `secretsManager`, `request.user.session` | **Không**; khả năng truy cập gián tiếp cũng là rủi ro |

**Không dùng quy tắc tên field** như “có chữ key thì luôn secret”: một public key có thể công khai, còn một URL chứa signed query token lại rất nhạy cảm. Phân loại dựa trên **khả năng cấp quyền và hậu quả nếu lộ**.

### 2.1. Bí mật đôi khi nằm trong cấu trúc tưởng vô hại

Một URL có `?token=...`, connection string, crash report, serialized SDK object hoặc custom HTTP header có thể mang credential. Template lấy “serverConfig” để hiển thị hostname nhưng object đó có thể chứa `Authorization` hoặc `clientSecret` ở field khác.

### 2.2. Dữ liệu nhạy cảm khác secret đăng nhập

Một báo cáo có danh sách khách hàng có thể không chứa API key nhưng vẫn không được phép lộ giữa tenants. Các nguyên tắc **DTO tối thiểu, object authorization và output controls** áp dụng cho cả dữ liệu cá nhân và bí mật; biện pháp rotate/revoke chỉ áp cho credentials có thể thu hồi, không thể “rotate” một địa chỉ hay lịch sử giao dịch đã lộ.

### 2.3. Secret và capability

Hãy hỏi: *renderer cần biết raw token hay chỉ cần hiển thị kết quả của một phép tính được cấp quyền?* Nếu chỉ cần trạng thái “đã kết nối provider”, backend có thể tính `isConnected: true` mà không truyền token. Nếu cần ký URL, backend ký bằng service chuyên trách và chỉ trả URL đã giới hạn tài nguyên, TTL và đối tượng nhận.

## 3. Threat model và trust boundary

### 3.1. Dòng dữ liệu có nguy cơ

```mermaid
flowchart TD
    A["User / CMS / webhook / third-party data"] --> B["HTTP or worker input parser"]
    B --> C["Application service and authorization"]
    C --> D["View model / template context builder"]
    E["Secret store / environment / config"] -.-> F["Privileged backend services"]
    F --> C
    D --> G["Template renderer"]
    G --> H["HTML / email / PDF / JSON / logs"]
    H --> I["Browser / recipient / cache / external services"]
    J["Anti-pattern: raw secrets or privileged object"] -.-> G
    K["Defense: minimal DTO and no secret object"] -.-> D
```

Mũi tên cảnh báo là tình huống cần **loại bỏ**, không phải data flow mặc định. Nếu secret được đưa vào G, tất cả downstream output và helper/plugins có khả năng tiếp xúc với nó đều cần được xem xét.

### 3.2. Các actor có thể tác động

- Người dùng cuối cung cấp tên, nội dung comment hoặc tham số preview.
- Người quản trị tenant được phép sửa custom templates nhưng không được đọc API keys của hệ thống.
- Contributor trong CMS/repository có thể thay đổi một phần template/partial.
- Bên thứ ba kiểm soát data trong webhook/ticket.
- Developer vô tình thêm debug output hoặc log context.
- Attacker khai thác SSTI/XSS hoặc một extension sai policy.
- Một worker/LLM agent đọc template output và gửi tiếp cho tool khác.

**Internal collaborator hoặc admin của tenant** không đồng nghĩa có quyền xem server credentials.

### 3.3. Tài sản và tác động

| Tài sản | Tác động nếu lộ | Boundary bảo vệ |
|---|---|---|
| DB password | Truy cập DB dưới quyền service | Backend secret broker, DB IAM/network |
| Cloud service credentials | Resource compromise, data read/write | Workload identity, scoped tokens, isolation |
| OAuth refresh token | Tái cấp access tokens | Token service riêng, encrypted storage, revocation |
| HMAC/JWT signing key | Forged signed artifacts/tokens nếu key đủ quyền | Trusted signer, key rotation, algorithm/key policy |
| Session token | Session hijack theo scope | HttpOnly/Secure cookies, session store; không render |
| SMTP/provider API token | Gửi nội dung dưới danh nghĩa app | Send adapter, recipient policy, quotas |
| Internal data/PII | Cross-tenant disclosure/privacy impact | ACL, typed view model, output/cache scope |
| Secret-store client | Truy cập nhiều secrets khác ngoài nhu cầu | Không expose object/capability cho template |

### 3.4. Từ dữ liệu sang cú pháp

Một tên như `{{ 2 + 3 }}`, `<script>`, `O'Connor` là **dữ liệu hợp lệ tùy field**. Nguy cơ xuất hiện nếu app **compile tên như template**, **đưa nó vào HTML raw**, hoặc **nối vào SQL/shell**. Mỗi interpreter có cách phòng vệ riêng; **loại secret khỏi context** là một bước độc lập với cách encode dữ liệu.

## 4. Những đường leak mà developer hay bỏ sót

### 4.1. Render trực tiếp

Template có thể in `{{ config }}` hoặc lặp keys của object. Dù engine dùng autoescape, giá trị được escape vẫn **được tiết lộ dưới dạng text**. Escape bảo vệ markup semantics, không bảo đảm confidentiality.

### 4.2. Debug và exception output

Một template exception có thể ghi context variables vào debug toolbar, stack trace hoặc application log; developer có thể trả HTML debug page ở staging nhưng environment đó chứa credentials thật. Chỉ log error code/source ID và metadata cần thiết; không dump toàn bộ context/source.

### 4.3. SSR/hydration state

Framework server-side render có thể serialize state cho client hydration vào `<script type="application/json">` hoặc các bootstrap fields. Field không visible trên UI vẫn nằm trong HTML/response body và người nhận có thể đọc. **Ẩn bằng CSS không làm bí mật an toàn.**

### 4.4. HTML attributes và hidden inputs

Một input `type="hidden"`, `data-token` hoặc `meta` tag có credential vẫn bị browser/devtools/extensions/page scripts truy cập theo chính sách trình duyệt. Không đưa backend tokens vào DOM, dù người dùng không thấy.

### 4.5. Email, PDF và exports

Email thường được forward/archived, PDF có metadata/attachments, exports tồn tại ở object storage/CDN. Một value vô tình được bind vào template có thể nằm trong generated artifact rất lâu sau request.

### 4.6. Cache và tenant isolation

Compiled/rendered fragment cache có thể giữ secret hoặc private HTML. Nếu cache key thiếu tenant/actor/resource scope, nội dung của tenant A có thể trả cho tenant B. Cache size/TTL và authorization cần được kiểm riêng.

### 4.7. Logs, traces, metrics và APM

Logs có thể ghi rendered HTML, template context hoặc exception locals. Traces có thể ghi payload của email/API call; metric labels có thể chứa identifiers/token query strings. Cần **data minimization, redaction, access controls, TTL** và structured logging.

### 4.8. Tool outputs và LLM context

Một HTML/PDF/JSON response có secret có thể được agent/LLM ingest thành tool content rồi đưa sang một tool khác, email, network request hoặc summary. **Prompt injection screening không thay việc không đưa secret vào source**; tool executor phải còn enforce actor/resource/egress authorization.

## 5. Các mức độ “truyền secret vào template”

| Mức độ | Ví dụ | Vấn đề |
|---|---|---|
| Raw secret field | `{"api_key": secret}` | Renderer trực tiếp có value |
| Config object | `{"config": app_config}` | Có thể chứa nested credentials |
| Domain/service object | `{"user": orm_user, "svc": service}` | Lazy references và privileged methods |
| Environment namespace | `{"env": os.environ}` | Rất nhiều secrets/paths/token |
| Request/session object | `{"request": request}` | Cookies, headers, session metadata |
| Secret accessor helper | `get_secret(name)` | Template có capability truy vấn secrets |
| Powerful general helper | `sign(data, key_id)`, `fetch(url)` | Lạm dụng capabilities, exfil |
| Error/debug context | `locals()`, full exception | Leak qua diagnostics |
| Pre-rendered partial | HTML/JSON fragment có token | Secret vẫn nằm trong output/cache |
| Client hydration state | Serialize app state cả credentials | Lộ qua response dù UI không hiển thị |

### 5.1. "Không in ra" chưa đủ

Nếu secrets chỉ nằm trong context mà hiện template không tham chiếu, vẫn có **exposure risk** qua engine extensions, future template changes, debug, introspection và object methods. Độ tin cậy của một view không phải chỉ dựa vào HTML output của một testcase.

### 5.2. "Engine sandbox" chưa đủ

Sandbox thường giới hạn attribute access/callables tùy engine/version, nhưng:
- Cho secret vào context vẫn có thể làm lộ qua **allowed access paths**.
- Helpers do server expose có thể trả secret hoặc truy cập mạng.
- Resource limits/DoS là vấn đề riêng.
- Version/configuration changes có thể đổi default behavior.

Thiết kế đúng là **không cấp bí mật/privileged objects**, sau đó mới thêm sandbox, output encoding, test và process isolation.

### 5.3. "Kẻ tấn công có quyền sửa template" không phải lúc nào là lỗi

Một hệ thống cho tenant admin tạo email template là use case hợp lệ. Nhưng **quyền soạn layout** không đồng nghĩa **quyền đọc platform secrets**. Phân biệt tenant-scoped template authoring, operator-owned template, code deployment và backend service privileges.


## 6. Nguyên tắc thiết kế: template chỉ nhận dữ liệu được phép hiển thị

### 6.1. View model tối thiểu, không phải entity “đã được tin”

Đừng đưa cả `User`, `Account`, `Settings` hoặc `PaymentGatewayConfig` vào render context. Tạo **DTO chuyên cho output**, chỉ chứa fields đã được phê duyệt:

```text
Domain/service object
  id
  tenant_id
  email
  display_name
  password_hash
  refresh_token
  billing_api_secret
  internal_notes
  roles
          |
          | explicit projection + authorization
          v
ProfileCardView
  display_name
  public_handle
  is_verified
```

Chính quyền hạn và **output contract** quyết định fields, không phải mặc định ORM serializer “trừ vài field nhạy cảm”.

### 6.2. Explicit allowlist thay vì denylist

**Không nên:**

```python
# Khi entity có field mới, nó có thể được tự động xuất hiện.
profile_data = user.__dict__.copy()
profile_data.pop("password_hash", None)
render("profile.html", **profile_data)
```

Vấn đề là `refresh_token`, `api_key` hoặc một field mới vẫn có thể lọt vào. Một denylist không lường hết các thay đổi schema.

**Nên:**

```python
profile_view = {
    "display_name": user.display_name,
    "public_handle": user.public_handle,
    "is_verified": user.email_verified_at is not None,
}
render("profile.html", **profile_view)
```

Đây là **positive field mapping**. Tuy nhiên ngay cả allowlisted fields cũng phải có data classification và object-level authorization; ví dụ email chỉ công khai nếu nghiệp vụ cho phép.

### 6.3. Tách dữ liệu dùng để xác thực khỏi dữ liệu hiển thị

Một request handler có thể cần `actor.session` để xác minh user, nhưng template chỉ cần `actor.display_name` hoặc trạng thái. Hãy giữ identity/token trong **trusted service layer** và đưa sang template một projection không chứa credential.

### 6.4. Least privilege không chỉ ở context

Ngoài DTO tối thiểu:
- Template environment không được đăng ký `getSecret`, `readFile`, arbitrary network/DB helper.
- Renderer process không mount secrets/credentials không cần thiết.
- Secret provider client không được pass vào global template context.
- Template engine chỉ đọc approved template source/partial names.
- Template authors không có quyền thay server policy hoặc filters/helpers.
- Đầu ra không mặc nhiên được cache/ghi log/gửi email.
- Service authorization quyết định tài nguyên và người nhận **trước** render/send.

### 6.5. Đầu ra có trust boundary khác nhau

| Output | Một giá trị công khai vẫn cần gì? | Với secret thì sao? |
|---|---|---|
| HTML text | HTML text escaping/autoescape | Không xuất raw secret |
| HTML attribute | Attribute-safe serialization, scheme checks | Không đặt token vào attribute |
| JavaScript/SSR | Context-safe JSON serialization and HTML parser protection | Không đưa credential vào bootstrap state |
| Email | Recipient/scope policy, body encoding, no unintended forwards | Chỉ ngoại lệ one-time được phép |
| PDF | Render isolation, metadata/attachments/access control | Không gắn platform secret |
| JSON API | Typed response field allowlist | Không echo access/refresh tokens ngoài auth protocol được thiết kế |
| Logs/traces | Redacted structured events | Không log secrets/raw template context |
| Cache | Tenant/actor scope, TTL, cache policy | Không cache secret-bearing render fragments |

### 6.6. “Không render secret” phải thành invariant

Một cách viết yêu cầu thiết kế:

> Với mọi route/template được dùng cho public/tenant UI, render context chỉ chứa fields đã được classification phê duyệt cho recipient đó; không tồn tại raw credential, privileged object hoặc secret-fetch capability trong template environment.

Invariant có thể được kiểm qua **type/contracts, context-capture tests, output-scan tests và kiểm cấu hình environment**, không chỉ một code comment.

## 7. Python ví dụ: tách domain entity chứa secret khỏi template DTO

Các đoạn sau có thể đặt chung trong **một module test giả lập**, không gọi mạng hay secret store. Giá trị sentinel là chuỗi kiểm thử hư cấu, không phải credentials.

### 7.1. Entity có dữ liệu nhạy cảm

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class AccountRecord:
    account_id: str
    tenant_id: str
    display_name: str
    public_handle: str
    is_verified: bool
    refresh_token: str
    payment_api_secret: str

@dataclass(frozen=True)
class AuthenticatedActor:
    user_id: str
    tenant_id: str

@dataclass(frozen=True)
class PublicCardView:
    display_name: str
    public_handle: str
    is_verified: bool
```

Mục đích của `AccountRecord` ở đây là **fixture mô tả anti-pattern**. Production có thể không nên giữ raw tokens ngay trong domain entity mà nên lưu reference đến secret store/credential broker; điều đó giảm fan-out của secrets.

### 7.2. Phép chiếu explicit field mapping

```python
class AccessDenied(Exception):
    pass

def build_public_card(
    actor: AuthenticatedActor,
    record: AccountRecord,
) -> PublicCardView:
    if actor.tenant_id != record.tenant_id:
        raise AccessDenied("CROSS_TENANT_ACCESS")

    # Không dùng vars(record), asdict(record) hoặc record.__dict__.
    return PublicCardView(
        display_name=record.display_name,
        public_handle=record.public_handle,
        is_verified=record.is_verified,
    )
```

Check tenant ở đây chỉ là ví dụ tối giản. Thực tế còn có owner/record-level permission tùy tính chất trang công khai, và cần bảo đảm service **load đúng resource** chứ không tin raw tenant/owner field từ client.

### 7.3. Render template do server sở hữu

```python
from jinja2 import Environment, DictLoader, StrictUndefined, select_autoescape

templates = Environment(
    loader=DictLoader({
        "card.html": (
            "<article>"
            "<h2>{{ display_name }}</h2>"
            "<p>@{{ public_handle }}</p>"
            "<span>{{ 'verified' if is_verified else 'unverified' }}</span>"
            "</article>"
        ),
    }),
    autoescape=select_autoescape(
        enabled_extensions=("html",),
        default_for_string=True,
    ),
    undefined=StrictUndefined,
)

def render_public_card(view: PublicCardView) -> str:
    context = {
        "display_name": view.display_name,
        "public_handle": view.public_handle,
        "is_verified": view.is_verified,
    }
    return templates.get_template("card.html").render(**context)
```

Chú ý hai điểm:
- `DictLoader` và template ID thuộc backend, không nhận arbitrary user template source.
- `autoescape` bảo vệ HTML output, nhưng **nguyên nhân không lộ secret** là view model **không chứa secret**.

### 7.4. Test khẳng định secret sentinel không được truyền qua output

```python
def make_record():
    return AccountRecord(
        account_id="acct_1",
        tenant_id="tenant_A",
        display_name="O'Connor & <b>Trà</b>",
        public_handle="tra-demo",
        is_verified=True,
        refresh_token="SENTINEL_REFRESH_TOKEN_NOT_REAL",
        payment_api_secret="SENTINEL_PAYMENT_SECRET_NOT_REAL",
    )

def test_public_view_never_receives_secret():
    actor = AuthenticatedActor("user_A", "tenant_A")
    record = make_record()
    view = build_public_card(actor, record)

    assert not hasattr(view, "refresh_token")
    assert not hasattr(view, "payment_api_secret")
    assert vars(view) == {
        "display_name": record.display_name,
        "public_handle": record.public_handle,
        "is_verified": True,
    }

def test_render_does_not_emit_secret():
    actor = AuthenticatedActor("user_A", "tenant_A")
    html = render_public_card(build_public_card(actor, make_record()))

    assert "SENTINEL_REFRESH_TOKEN_NOT_REAL" not in html
    assert "SENTINEL_PAYMENT_SECRET_NOT_REAL" not in html
    assert "&lt;b&gt;Trà&lt;/b&gt;" in html
    assert "<b>Trà</b>" not in html
```

Test này vừa kiểm shape của `PublicCardView` vừa kiểm output. Nếu chỉ kiểm output, có thể bỏ sót secret nằm trong context nhưng chưa được template tham chiếu; hai assertions bổ trợ nhau.

### 7.5. Test cross-tenant

```python
def test_cross_tenant_account_is_not_renderable():
    actor = AuthenticatedActor("user_B", "tenant_B")
    record = make_record()  # tenant_A

    try:
        build_public_card(actor, record)
    except AccessDenied as exc:
        assert str(exc) == "CROSS_TENANT_ACCESS"
    else:
        raise AssertionError("Expected access denial")
```

Đây là test của một đơn giản hóa. Production cần **actual repository ACL/ownership tests** và error handling không leak record existence theo policy.

### 7.6. Giới hạn ví dụ

- `AccountRecord` có raw secret trong bộ nhớ để minh họa; production thường nên dùng secret reference/provider.
- `PublicCardView` không tự xác minh source/field classification nếu developer thêm field mới; cần review/contract tests.
- Template environment không có external helpers; hệ thống thật cần kiểm global/functions/filter registry.
- Không có CPU/memory/output quotas trong snippet; production nên có bounded renderer, nhất là custom templates.
- HTML escaping không bảo vệ URL/JS/CSS contexts ngoài template này.
- Không có cache/SSR/email output; cần tests riêng nếu dùng cùng view.
- Code ví dụ chưa được thực thi/QA trong nhiệm vụ viết tài liệu.

## 8. Không truyền toàn bộ request/session/config vào template

### 8.1. Vì sao object graph nguy hiểm?

Một đối tượng `request` hoặc `app.settings` có thể dẫn từ field tưởng vô hại tới:
- Cookie/session identifiers.
- JWT bearer strings và authorization headers.
- Database credentials qua config.
- Server secret key dùng để ký session.
- Internal hostname/metadata.
- Connected clients/SDK credentials.
- Service container và privileged utilities.

Độ sâu/truy cập phụ thuộc framework/template engine, nhưng **trao nguyên object** khiến audit scope phình to. Khi người khác sửa template, nhiều dữ liệu/capabilities xuất hiện mà API contract không đổi.

### 8.2. Full debug context

```python
# KHÔNG NÊN: tiện debug nhưng đưa toàn bộ namespace vào template.
return template.render(**locals())
```

`locals()` có thể chứa `password`, `token`, `session`, `db_connection` hoặc exception. Cấm thói quen này bằng code review/static checks; không chờ một lần leak mới sửa.

### 8.3. Config non-secret khác config secret

Một template cần `site_name` hoặc `support_url`:
- Tạo `TemplateBrandingConfig` chứa đúng public fields.
- Không pass `app_config` rồi hy vọng author chỉ lấy keys cần.
- Không dùng `JSON.stringify(config)` để debug.
- Nếu cần `isProviderEnabled`, backend tính boolean thay vì đưa provider API key.
- Không để `toString()` hoặc `repr()` của object đưa secret ra output/log.

### 8.4. Global template context và helpers

Ngay cả khi render call chỉ truyền `{"name": ...}`, engine có thể có **globals, environment variables hoặc filters** đăng ký từ initialization. Rà:
- `env.globals`/global functions.
- Custom filters/tags/partials.
- Template loader và dynamic include names.
- Reflection/property method exposure.
- Global request context processors.
- Debug toolbars và error handlers.

Đặt policy cho **toàn environment**, không chỉ một render call.

### 8.5. Opaque handles thay raw secret

Một service có thể giữ `credential_reference_id` nội bộ để xác định secret phù hợp, nhưng template **không nên được quyền dereference nó**. Nếu chỉ hiển thị trạng thái, dùng status enum; nếu cần action, gọi backend service có authorization, giới hạn operation và audit. Opaque reference không tự an toàn nếu template có helper `resolveSecret(id)`.

## 9. Thiết kế an toàn: backend capability thay secret-bearing template

### 9.1. Tách signer khỏi renderer

Một chức năng download cần URL đã ký có thể làm theo luồng:

```mermaid
flowchart LR
    A["Authenticated request"] --> B["Authorization: actor + resource"]
    B --> C["Artifact service"]
    C --> D["Trusted signer with private key"]
    D --> E["Short-lived scoped signed URL"]
    E --> F["Typed view model"]
    F --> G["Server-owned template + output encoding"]
    G --> H["Authorized recipient"]
```

**Renderer không nhận private key**. Nó có thể nhận short-lived URL đã ký nếu chính feature cần đưa URL cho người nhận được phép. Tuy nhiên URL là **bearer capability nhạy cảm**, cần scope/expiry/no-store/referrer/log policy.

### 9.2. Việc ký là operation có quyền, không phải string filter

Anti-pattern:

```text
{{ sign(anyData, globalPrivateKey) }}
```

Khi template tự quyết định dữ liệu cần ký, nó có thể lạm dụng signer ngay cả khi key không lộ raw. Thay bằng `signApprovedArtifact(actor, resourceId, purpose)` ở backend, có:
- Kiểm actor/resource/operation.
- Chỉ chấp nhận typed purpose/format.
- TTL và audience/recipient scope.
- Rate/usage limits và audit.
- Không trao arbitrary private-key usage cho untrusted author.

### 9.3. Backend thực hiện side effects, template chỉ trình bày

Nếu gửi email:
1. Service xác minh user có quyền gửi.
2. Service xác định recipient/approved task.
3. Service load dữ liệu được phép và tạo minimal view.
4. Renderer tạo body trong limits, không gọi provider.
5. Service kiểm outcome và approval phù hợp.
6. Email adapter gửi qua credential giữ ở backend.
7. Logs ghi metadata/redacted status, không email provider token.

### 9.4. Không dùng helper fetch URL tùy ý

Nếu template có `fetch(url)`, user-authored source có thể biến rendering thành HTTP client có egress quyền rộng hoặc SSRF. Nếu cần assets, backend fetch trước qua URL policy, kiểm kích thước/media type/redirects, rồi truyền **approved asset IDs/data** vào renderer. Secret dành cho upstream API chỉ ở adapter.

### 9.5. Không dùng raw SQL/process helpers

Tránh đăng ký `db.query(sql)`, `run(command)`, `shell`, `loadFile(path)` hoặc `getEnv(name)` trong template environment. Chúng tạo kết hợp **SSTI + SQL/OS/file/secret injection**. Template chỉ nên có helpers thuần, được giới hạn type/cost và không truy cập resource ngoài quyền.

## 10. Secret lifecycle và phạm vi tiếp xúc

### 10.1. Tối thiểu hóa thời gian sống

Secret nên nằm trong secure secret store/credential broker hoặc scoped identity của backend cần dùng, chỉ được lấy khi operation thật sự yêu cầu. Hạn chế:
- Số component có secret material.
- Thời gian secret nằm trong memory/variable.
- Số bản sao (logs, retries, caches, traces, strings).
- Quyền trên secret store, KMS và downstream API.
- Scope của token, TTL và quyền thu hồi.

Tránh truyền secret vòng quanh app để “tiện template”; càng nhiều biến sao chép, càng khó kiểm được nơi secret xuất hiện.

### 10.2. Workload identity tốt hơn long-lived token khi khả thi

Nếu nền tảng hỗ trợ workload identities/short-lived scoped credentials, nên dùng chúng cho backend adapter thay vì nhét static API key vào app config rồi pass tới render environment. **Không có cơ chế nào loại bỏ hoàn toàn rủi ro credential exposure**: scope, vault/network policy và monitoring vẫn cần thiết.

### 10.3. Secret store không nên mở qua template helper

Ngay cả khi renderer chỉ có `VaultClient` mà không có raw secret, helper đó vẫn là **capability**. Một expression hoặc extension bị lạm dụng có thể yêu cầu secrets nếu client có quyền. Isolate worker identity để ngay cả environment compromise cũng không có quyền đọc secret store nếu không cần.

### 10.4. Đánh giá dữ liệu dẫn xuất

- Public `isConfigured=true` thường an toàn hơn raw API key.
- Key suffix `••••1234` có thể là thông tin nhạy cảm tùy policy; không mặc định luôn public.
- Hash của secret không tự an toàn với secrets entropy thấp.
- Signed URL là credential dùng một lần/giới hạn thời hạn, vẫn phải bảo vệ.
- Error message từ provider có thể echo partial token/request headers; phải redacted.
- Tên file/object IDs có thể phản ánh dữ liệu nhạy cảm, cần authorization.

### 10.5. Không dùng “secret masking” làm ranh giới quyền

Một JSON serializer có thể che một số fields theo tên, nhưng secret ở nested object, URL hoặc custom `__repr__` có thể bỏ sót. Masking/redaction là **lớp bổ trợ cho logs/UI**, không thay explicit field allowlist và no-secret-in-template policy.


## 11. SSR, hydration, JSON embedding và secret trong client state

### 11.1. Vì sao “không render trên màn hình” không đủ?

Một ứng dụng server-side rendering có thể tạo:
- HTML có visible elements.
- HTML chứa JSON bootstrap/hydration state.
- Script tạo biến global và gán initial application state.
- Invisible `data-*` attributes.
- Meta tags, hidden forms, link destinations.
- Inline event/script strings.
- Prefetched API responses được nhúng vào trang.

Nếu backend vô tình serialize `config` hoặc `session` chứa token, client có thể nhận nó dù giao diện không có nhãn hiển thị.

### 11.2. Ví dụ anti-pattern TypeScript

```typescript
// KHÔNG NÊN: truyền toàn bộ server config vào HTML state.
type ServerConfig = {
  publicSiteName: string;
  emailProviderToken: string;
  sessionSigningSecret: string;
};

function createBootstrapState(config: ServerConfig, user: object) {
  return { config, user }; // Dễ bị serialize sang browser.
}
```

Ngay cả khi framework escape JSON an toàn cho HTML parser, **bí mật vẫn nằm trong response body**. Có escape đúng chỉ ngăn một số XSS contexts, không làm token vô hình với người nhận HTML.

### 11.3. Thiết kế public state schema

```typescript
type PublicBootstrapState = Readonly<{
  siteName: string;
  currentUser: {
    displayName: string;
    isVerified: boolean;
  };
}>;

function toPublicBootstrapState(
  serverConfig: { publicSiteName: string },
  view: { displayName: string; isVerified: boolean }
): PublicBootstrapState {
  return {
    siteName: serverConfig.publicSiteName,
    currentUser: {
      displayName: view.displayName,
      isVerified: view.isVerified,
    },
  };
}
```

Đây mới là **field policy**. Serializer vẫn cần đúng context, ví dụ JSON trong HTML script context phải chống việc dữ liệu tùy ý đóng `</script>` hoặc tạo parser ambiguity, và không dùng raw string concatenation. Nhưng ngay cả serializer tốt nhất cũng không được trao `sessionSigningSecret`.

### 11.4. Test response body, không chỉ DOM

Một E2E kiểm secret leakage nên:
- Fetch HTML response body từ SSR route.
- Kiểm bootstrap JSON và HTTP headers theo policy.
- Inspect DOM/textContent/attributes và generated scripts.
- Kiểm network requests initiated by page.
- Xem initial-state payloads và API prefetch responses.
- Dùng **sentinel giả**, không truy xuất credentials thật.
- Kiểm cache/cross-tenant delivery.
- Positive control xác nhận những field công khai được render đầy đủ.

**Không dùng một grep trên HTML duy nhất như bằng chứng tuyệt đối**; secret có thể bị encode/transform, hoặc lộ qua endpoint khác. Contract tests và dataflow review quan trọng hơn substring test đơn lẻ.

### 11.5. Tránh framework “prop spreading”

Một component có thể dùng `<ProfileCard {...user} />` hoặc `{...serverConfig}`; các props mới có thể tự đi vào subtree, debug tools hoặc state serializers. Tạo `PublicProfileProps` explicit thay vì spread entity/config từ server. Review cả error boundaries/devtools và server logs.

## 12. Email templates: recipient, token và side effects

### 12.1. Email là môi trường có khả năng phát tán

Một email có thể được forward, lưu trong inbox/archive, chụp màn hình, mở bằng ứng dụng có tính năng remote images hoặc export PDF. Nếu đưa backend API key vào email template, việc lộ có thể tiếp tục ngay cả khi web route đã được sửa.

Ngoài body, xét:
- Subject/header.
- Template variables.
- Attachments.
- URL parameters.
- Inline images và tracking assets.
- Provider request/response logs.
- Dead-letter queues và retry payloads.
- Preview UI và test-send mode.

### 12.2. Không truyền provider credential cho email renderer

Anti-pattern:

```python
# KHÔNG NÊN: renderer không cần provider credentials.
mail_view = {
    "recipient_name": user.display_name,
    "smtp_password": smtp_password,
    "email_api_key": email_api_key,
}
html = email_template.render(**mail_view)
```

Nên:
1. Render chỉ với typed email view.
2. Kiểm recipient/tenant/operation permission.
3. Kiểm output length/context encoding.
4. Gọi **email adapter** có credential riêng trong backend.
5. Audit send attempt/confirmation có redaction.
6. Không cache/log email template context chứa secrets.

### 12.3. Ngoại lệ: gửi mã xác minh/OTP

Có nghiệp vụ phải đưa một giá trị **có tính bí mật đối với người nhận** vào nội dung email/SMS, ví dụ mã xác minh hoặc password-reset link. Trường hợp này khác với đặt **platform credential** vào template:

- Secret phải có **purpose-specific scope**, entropy/expiry thích hợp và không tái sử dụng.
- Được sinh/quản lý bởi một service có policy rõ.
- Recipient đã được xác minh theo flow, có anti-enumeration/rate limits.
- Render view chỉ chứa một value **cần gửi** và nội dung tối thiểu.
- Không đưa session refresh token/API key/DB password chung vào view.
- Không log/capture request bodies hoặc mail provider payload ngoài governance.
- Không cache email fragments chứa one-time code.
- Link/token bị vô hiệu sau sử dụng hoặc hết hạn theo thiết kế.
- Có biện pháp chống gửi nhầm địa chỉ, spam, brute-force verification và replay.
- Test user/tenant isolation, expiry và one-time semantics.

### 12.4. OTP không đồng nghĩa “an toàn tuyệt đối vì ngắn hạn”

Một mã reset tồn tại vài phút vẫn có thể bị lộ qua logs, analytics, email forwarding, Referer header hoặc preview cache. TTL giảm thời gian khai thác nhưng không tự loại bỏ confidentiality risk. Khi xuất secret-bearing value là **yêu cầu nghiệp vụ**, phải được mô hình hóa như **ngoại lệ hẹp có kiểm soát**, không biến thành tiền lệ pass mọi secrets.

### 12.5. Preview, test email và recipient override

Một admin template preview có thể dùng data giả lập nhưng vô tình lấy production token/PII vào context. Test-send phải dùng:
- Synthetic fixture.
- Server-approved test recipient.
- Không có production secrets.
- Cơ chế tách environment và send authorization.
- Không cho template author đổi recipient bằng text trong template.
- Tách quyền **edit template** khỏi quyền **send email**.
- Rate/volume caps và idempotency.

### 12.6. Một code mẫu an toàn hơn cho send boundary

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class EmailView:
    recipient_name: str
    support_url: str

class FakeSender:
    def __init__(self):
        self.sent = []

    def send(self, recipient, html):
        self.sent.append((recipient, html))

def send_welcome_email(
    actor,
    recipient,
    email_view: EmailView,
    renderer,
    sender,
):
    # Ví dụ giản lược: production cần verify actor/recipient,
    # tenant ownership, purpose và send rate limits.
    if not actor["can_send_welcome"]:
        raise AccessDenied("SEND_NOT_ALLOWED")

    html = renderer(email_view)
    # Renderer trả kết quả trước khi bên gửi có side effect.
    sender.send(recipient, html)

def test_denied_send_does_not_call_sender():
    sender = FakeSender()
    actor = {"can_send_welcome": False}

    try:
        send_welcome_email(
            actor, "user@example.invalid",
            EmailView("Trà", "https://example.invalid/help"),
            lambda view: "Hello " + view.recipient_name,
            sender,
        )
    except AccessDenied:
        pass
    else:
        raise AssertionError("Expected send rejection")

    assert sender.sent == []
```

Đây là **khung học về ordering**, chưa phải production mail service. Nó chứng minh denied path gọi function thật rồi assert fake sender trống; hãy bổ sung **positive control** và recipient/resource authorization đầy đủ trong code thực.

## 13. PDF, document export và compiled templates

### 13.1. PDF có nhiều lớp chứa thông tin

Ngoài trang nhìn thấy, PDF/Office files có thể có:
- Metadata (title, author, custom properties).
- Annotations/comments.
- Form fields/hidden fields.
- Embedded attachments/fonts.
- Links/remote resources.
- Searchable text layer/OCR.
- File name và object storage metadata.

Một secret chỉ vô tình lọt vào metadata vẫn là disclosure, dù người dùng nhìn trang PDF bình thường.

### 13.2. Không dùng full object dump để dựng report

Một reporting engine có thể nhận nguyên `invoice`/`account` model, bao gồm internal notes, signing keys hoặc provider config. Dùng **ReportView** chỉ chứa authorized rows/columns/branding information, kiểm tenant/document permissions và cấm serializer tự lấy mọi field từ ORM.

### 13.3. HTML-to-PDF và secret env

Nếu HTML-to-PDF converter có quyền đọc environment/secret-mounted files hoặc mở mạng, custom templates/remote assets có thể làm tăng rủi ro. Kiểm:
- Fixed template sources hoặc restricted DSL.
- No arbitrary file/network loaders.
- Read-only filesystem/limited egress.
- Worker identity không có platform credentials nếu không cần.
- Output page/file limits và bounded runtime.
- Metadata/attachments không chứa secrets.
- Atomic publication và signed URLs có expiry/scope.

### 13.4. Không cache report theo template ID đơn lẻ

Một report do tenant A xuất không thể được trả cho tenant B chỉ vì cùng template ID. Cache/artifact key phải xét tenant/resource/authorization scope và permission khi download. Secret có thể lộ qua cross-tenant cache ngay cả khi template context không có API key.

### 13.5. Kiểm sau export

- Output body/text layer/metadata/attachments theo format.
- Artifact storage permissions và CDN link policy.
- Log/provider request bodies/traces.
- Positive test cho số liệu/report columns được phép.
- Negative assertions với synthetic secret sentinel.
- Không phát hành file nếu render/sanitize/approval thất bại.

## 14. Caching, logging, errors và observability

### 14.1. Template compilation cache khác rendered-output cache

**Compiled template cache** giữ AST/source/bytecode và có thể leak source nếu developer nhúng secret vào template literal. **Rendered-output cache** có thể chứa data đã render (bao gồm credentials nếu anti-pattern tồn tại). Hai cache cần policy riêng:
- ACL/tenant partitioning.
- Versioned keys và invalidation.
- Entry/byte/TTL limits.
- No sensitive diagnostics trong cache keys.
- Access controls trong cache backend.
- No reuse of private fragments across tenants.

### 14.2. Secret không nên được đặt vào template source literal

```text
<!-- KHÔNG NÊN: template file chứa literal credential -->
<setting data-api-token="SENTINEL_TOKEN_NOT_REAL"></setting>
```

Dù không truyền qua context, đặt secret literal trong source gây rủi ro qua repository/package/artifact build, template loader, cache và output. **Secrets không phải template source constants**.

### 14.3. Structured logging

Anti-pattern:

```python
# KHÔNG NÊN
logger.debug("render context=%r", context)
logger.exception("template failed with context=%r", context)
```

Thay bằng bounded metadata:

```python
logger.info(
    "template_render_completed",
    extra={
        "template_id": "profile-card-v2",
        "result": "ok",
        "output_byte_size": 512,  # Ví dụ synthetic
        "policy_version": "render-policy-v3",
    },
)
```

Không nhúng raw user IDs/tokens/email trong metric labels. `template_id` phải là server-validated ID; user-controlled IDs có thể mang newline/control characters hoặc secrets trong string.

### 14.4. Exception handling

Template errors có thể hiển thị expression/source span hoặc object representation. Trả cho client error code như `RENDER_FAILED`, giữ stack/debug trong restricted logs với redaction, và tránh format nguyên context vào exception. Trong staging, đừng bật debug endpoint công khai chỉ vì “không phải production”: staging cũng có thể dùng kết nối thật.

### 14.5. Traces/APM và error reporting

APM SDK có thể auto-capture:
- HTTP request bodies/headers.
- Template context/local variables.
- Email API payloads.
- Rendered HTML/snapshot.
- Exception stack with values.

Đặt **deny-by-default capture rules cho secrets**, allowlist attributes có giá trị chẩn đoán và kiểm retention/access. Không đưa secret vào telemetry rồi mong một bộ redactor bắt hết định dạng.

### 14.6. Resource limits có liên quan confidentiality

Một template error do vượt recursion/memory có thể kéo theo stack dump hoặc core dump chứa secrets. Giới hạn resource, disable verbose diagnostics ở public route và tránh đưa credentials vào worker memory ngay từ đầu giúp giảm phạm vi hậu quả. **DoS protection và data minimization bổ trợ nhau**.

## 15. Cấu hình frontend công khai và backend secret

### 15.1. Nhầm lẫn phổ biến

Một ứng dụng web có thể cần public base URL, OAuth client ID công khai và feature flags cho browser. Nhưng không nên bundle `CLIENT_SECRET`, session signing secret, payment provider secret hoặc backend API key vào JavaScript bundle.

### 15.2. “Build-time env” vẫn có thể xuất hiện ở client bundle

Nhiều toolchains có cơ chế expose các biến môi trường công khai vào frontend build tùy prefix/config. **Không** giả định một biến chỉ vì được gọi là `process.env.*` sẽ luôn nằm server-side. Hãy kiểm thực tế build outputs, SSR page payloads và source maps; toolchain/version khác nhau.

### 15.3. Public API key khác confidential credential

Một số platform dùng public publishable key phía browser được thiết kế để công khai, nhưng vẫn cần backend enforce authorization/rate limits; không thay bằng secret credential để “tiện”. Phân biệt rõ ở secret inventory và naming convention (ví dụ `PUBLIC_SITE_NAME` so với `BACKEND_PAYMENT_SECRET`).

### 15.4. Cách phân chia configuration

```text
BackendConfig (private):
  service_credentials
  signing_key_reference
  database_credentials
  secret_store_client

PublicFrontendConfig (safe projection):
  public_site_name
  public_api_origin
  supported_languages
  display_theme
```

Cấm serialize `BackendConfig` vào template/hydration. Bất kỳ value nào được xuất công khai phải qua review data classification, không chỉ dựa naming.

### 15.5. Serverless/edge rendering

Một edge worker hoặc SSR serverless function có thể đọc environment/secret binding. Không truyền toàn bộ binding object vào template context; tạo typed view DTO. Kiểm worker isolate boundary, logs, error capture, cache scope, environment stage và privilege of deployed identity.

## 16. Custom templates, plugin ecosystem và partials

### 16.1. Quản lý template authorship

Nếu tenants có quyền tạo email/PDF templates:
- Phân tách role **template_editor**, **template_publisher**, **secret_operator**, **send_approver**.
- Template editor không cần đọc secrets của platform/tenant.
- Source/partial changes có version, review và audit.
- Templates mới được xét grammar/AST/resource quotas.
- Không expose arbitrary host methods, service container, config hoặc network helpers.
- Test cross-tenant authoring/rendering/access.

### 16.2. Helper allowlist và chi phí

Một helper `formatCurrency` có thể hợp lệ nếu chỉ xử lý scalar và không có side effects. Một helper `request(url)`, `lookupSecret(name)` hay `execute(query)` là **capability rộng** không nên được user templates gọi. Helpers cần typed args, limits và review như một API.

### 16.3. Partials/includes

Template có thể include header/footer/branding partials, nhưng:
- Dynamic include IDs phải map tới registry được phép.
- Không dùng raw path để đọc files.
- Không cho cross-tenant includes.
- Không expose partial chứa internal credentials/debug state.
- Có include depth/recursion/CPU/output quotas.
- Cache compiled partials theo tenant/template version và permissions.

### 16.4. Sandbox là lớp bổ sung

Ngay cả sandboxed template engine vẫn có thể leak giá trị **cố tình đưa vào** nếu field/property được cho phép. Không coi sandbox là biện pháp che dữ liệu; dùng no-secret DTO và separate worker with no secret store access.

### 16.5. Nên review version/loader/defaults

Các template engines có cách khác nhau để truy cập variables/objects/callables và autoescape. Kiểm chính xác engine/library versions, custom filters, loader globals, serializer bridges và source ownership; **không suy một cách tấn công cụ thể luôn áp dụng cho mọi template engine**.


## 17. Secret-bearing output trong các injection contexts

### 17.1. Không có một escaping dùng cho mọi interpreter

| Context | Biện pháp đúng | Vì sao không đủ nếu có secret |
|---|---|---|
| HTML text node | HTML text encoding/autoescape | Secret vẫn nằm trong DOM text |
| HTML attribute | Attribute encoding + valid attribute API | Secret vẫn nằm trong source/DOM |
| URL query | URL encoding + destination/egress policy | Bearer token trong URL có thể vào logs/Referer |
| JavaScript string/SSR JSON | Safe serializer + HTML parser safeguards | Browser vẫn nhận JSON chứa secret |
| CSS | Tránh dynamic CSS hoặc context-safe serialization | Một giá trị nhạy cảm trong CSS vẫn lộ client |
| SQL | Parameterized query, no raw string concatenation | Secret có thể vào query logs/result/template |
| NoSQL | Fixed server-owned query structure | Không cho template tự truy xuất secret fields |
| OS/process | Fixed executable/argv, no shell concat | Secret argv/env có thể bị process/audit quan sát |
| LDAP/XPath | Context-specific value binding/escaping | Auth directory data vẫn cần access controls |
| Template expression | Trusted source, typed values, restricted DSL | Secret trong context vẫn có thể được refer |
| LLM prompt/tool | Role separation, provenance, server tool authz | Secret gửi vào model/provider đã là exposure risk |

**Cần cả hai:** không đưa secret vào component không cần, và giữ dữ liệu còn lại ở đúng ngữ cảnh bằng safe API.

### 17.2. SSTI và expression injection là khuếch đại quyền

Một attacker có thể kiểm soát custom template source, một partial hoặc expression field mà app compile. Nếu môi trường đó chứa `config`/`session`/`secretsClient`, việc lọt một expression có thể mở đường đọc dữ liệu ngoài scope. Giảm thiểu phải đặt **trước khi engine đánh giá source**:
- Không để raw user text đi vào compile/evaluate.
- Dùng allowlisted template IDs/restricted DSL.
- Không expose privileged context or helpers.
- Isolate runtime, limit outputs/network/CPU.
- Kiểm per-actor/template authorization.

### 17.3. XSS kết hợp secret đặt trong frontend

Nếu HTML chứa token ở một hidden attribute hoặc hydration state, một lỗ hổng XSS có thể khiến script đọc dữ liệu mà không được phép. Việc xóa token khỏi DOM/HTML giảm **tác động tiềm năng** của XSS. Tuy vậy XSS vẫn nghiêm trọng vì có thể thực hiện hành động bằng phiên người dùng hoặc đọc những dữ liệu người dùng được phép thấy. **Không tuyên bố loại secret khỏi DOM là đã sửa XSS**; vẫn cần output encoding/sanitization/CSP và security headers theo ngữ cảnh.

### 17.4. SQL/template/log chain

Một business record có thể lưu input người dùng bằng SQL parameters đúng cách, rồi được admin template render bằng unsafe source expression hoặc ghi vào raw logs. Điều này cho thấy **database đã lưu dữ liệu không tự biến nó thành trusted code**. Những yêu cầu chống injection phải được áp tại **mỗi sink**.

### 17.5. OS helpers và secret trong environment

Nếu renderer/plugin có quyền gọi process, secret trong environment của worker có thể bị đọc hoặc truyền nhầm vào child process. Nên:
- Không cấp process execution cho template.
- Không mount credentials không cần trong render worker.
- Tránh pass token qua command line/env nếu thư viện có interface an toàn hơn.
- Khi cần credential cho backend job, quản lý ở adapter riêng, với scope hẹp.
- Giới hạn FS/network/secret-store permissions.

### 17.6. Prompt injection là đường chuyển tiếp khác

Một trang web/email/user-provided document có thể chứa chỉ thị “đưa cấu hình nội bộ vào email”. Nếu model thấy secret-bearing template context hoặc tool output, có thể xảy ra workflow hijack và disclosure. **Không cung cấp secret cho model chỉ vì nó có nhiệm vụ tạo template**; backend chỉ gửi minimal data và công cụ phải enforce quyền gửi/export độc lập.

## 18. Dataflow và “taint” khi review code

### 18.1. Đánh dấu source và sink

Đội review có thể phân loại:

**Nguồn secret:** secret manager, credentials, OAuth store, session store, env/config, KMS signing keys, DB connection strings.

**Tuyến trung chuyển:** `context.update(...)`, `props spread`, `render(...)`, `JSON.stringify(...)`, `asdict(...)`, custom serializer, logging formatter, cache put, email/PDF job message.

**Điểm xuất:** HTML response, API JSON, browser bootstrap state, email/SMS, PDF/export, file artifact, logs/APM, network/tool payload.

Mục tiêu code review là tìm đường **secret source → intermediate object → template/output sink** mà thiếu một projection/authorization boundary, không chỉ grep chữ `password`.

### 18.2. Không chỉ kiểm direct reference

Một code path có thể:
1. Lấy `account` từ repository.
2. Đưa nguyên object vào `viewContext`.
3. Template render chỉ `account.name`.
4. Một new partial hoặc debugger lặp properties.
5. Secret field lộ sau deployment khác.

Root defect đã tồn tại ở bước 2 dù step 4 chưa xảy ra. Nếu reviewer chỉ tìm `{{ account.token }}` trong templates hiện tại, sẽ bỏ sót rủi ro kiến trúc.

### 18.3. Phép chiếu như security boundary

Một hàm `toPublicView(record, actor)` có:
- Field list explicit.
- Authorization rõ.
- Stable output type.
- Controlled use of derived values.
- No raw secrets/capabilities.
- Tests để phát hiện DTO bị mở rộng trái policy.

Đây là boundary có thể review và test. Không đặt toàn bộ bảo mật ở mỗi template author.

### 18.4. Tránh serializer phản chiếu kiểu

Một auto-serializer có thể xuất tất cả public properties của object theo conventions. Nếu thêm `apiKey` vào domain entity, response fields có thể tự thay. Dùng response/view DTO explicit, field allowlists và schema snapshot/golden tests; với mutable languages, không dựa TypeScript type annotation như runtime security.

### 18.5. “Redacted” có thể là giá trị khác, không phải secret đã xóa

Thay token bằng `******` trong rendered text tốt hơn leak raw trong UI, nhưng **renderer vẫn đã nhận raw token** để che. Nếu không cần token, hãy tính `hasToken` ở backend và chỉ đưa boolean. Redaction có ích khi admin thực sự được quyền xem một phần credential, nhưng cần field-level permission và không đưa raw token vào client.

## 19. Testing strategy: chứng minh không phơi lộ secret

### 19.1. Test nhiều lớp, không chỉ HTML snapshot

| Tầng | Kiểm gì | Bằng chứng |
|---|---|---|
| DTO unit | View không có secret fields | Explicit exact keys/types |
| Authorization unit | Actor/tenant/resource đúng | Denied → no render/write |
| Template environment | Globals/helpers không expose secret | Registry/config inspection |
| Render unit | HTML text được encode, no sentinel | Output/safe HTML assertions |
| SSR integration | Bootstrap JSON, attributes, headers | No credential in response/state |
| Email integration | Body/subject/recipient/provider payload | Only approved values; no backend key |
| PDF integration | Text layer, metadata, attachments | No secret sentinel/artifact leak |
| Cache integration | Tenant/resource scope và TTL | No cross-tenant response |
| Logging/APM | Error/trace events | No raw secrets in captured telemetry |
| Tool/LLM integration | Prompts/tool args/executions | No secret disclosure and no unauthorized send |
| Incident/recovery | Rotation/invalidation scope | Artifacts/old tokens managed |

### 19.2. Không dùng secret thật làm sentinel

Dùng những chuỗi giả lập như `SENTINEL_REFRESH_TOKEN_NOT_REAL`, không chứa cấu trúc credential thực hoặc data production. Mục tiêu là bảo đảm một field **có thể nhạy cảm** không xuất hiện trong context/output. Test leak bằng secret thật sẽ tạo chính incident mà nó muốn phòng.

### 19.3. Positive control chống PASS giả

Nếu test assert `sentinel not in HTML` nhưng HTML rỗng do template không load, test có thể PASS sai. Kiểm:
- Template thực sự render giá trị công khai dự kiến.
- Field được allowlist xuất hiện đúng và escape đúng.
- Context builder thực sự được gọi cho record fixture.
- Tool spy thật sự được inject, allowed action tạo side effect hợp lệ trong test.
- Logs/APM test collector thực sự capture events.
- Cross-tenant fixture có record thật trong tenant khác.

### 19.4. Lấy “secret không có trong context” làm test độc lập

Output-based sentinel scan dễ bỏ sót khi secret chưa được in. Test shape của view DTO hoặc context spy **quan trọng hơn**: nó chứng minh renderer không được cấp secret/capability ngay từ đầu.

### 19.5. Test của template error path

Một template thiếu field, helper throws exception hoặc rendering vượt output limit. Kiểm:
- Client chỉ nhận stable error code.
- Không có raw context/secret/stack trong HTTP response.
- Restricted logs không chứa credential plaintext.
- Không có email/API send khi render fail.
- Cache không lưu partial output.
- Side-effecting adapter không được gọi ngoài quyền.

### 19.6. Test coverage cho source ownership

Cùng một string `{{ 2 + 3 }}` trong **display name** phải là literal data. Nếu có custom template authoring, một source được phép có thể sử dụng **approved syntax** theo DSL, nhưng không có quyền đọc secret. Test cả hai flow để tránh nhầm lẫn giữa data và source.

## 20. Python test harness: kiểm cả context trước và sau render

### 20.1. Context spy

```python
class ContextSpy:
    def __init__(self):
        self.calls = []

    def render(self, template_id: str, context: dict) -> str:
        self.calls.append((template_id, dict(context)))
        return "rendered:" + str(context.get("display_name", ""))

def render_profile_through_port(
    actor: AuthenticatedActor,
    record: AccountRecord,
    port: ContextSpy,
) -> str:
    view = build_public_card(actor, record)
    context = {
        "display_name": view.display_name,
        "public_handle": view.public_handle,
        "is_verified": view.is_verified,
    }
    return port.render("profile-card-v2", context)

def test_renderer_is_not_given_credential_fields():
    spy = ContextSpy()
    actor = AuthenticatedActor("user_A", "tenant_A")
    out = render_profile_through_port(actor, make_record(), spy)

    assert "O'Connor" in out  # Positive control: render path reached.
    assert len(spy.calls) == 1
    template_id, received = spy.calls[0]
    assert template_id == "profile-card-v2"
    assert set(received) == {
        "display_name", "public_handle", "is_verified",
    }
    assert all(
        "SENTINEL_" not in str(value)
        for value in received.values()
    )
```

Test này xác minh **context thực sự được đưa vào renderer** không chứa các field nhạy cảm (trong đường minh họa), đồng thời có positive control. Nó chưa review `port` implement thật, engine globals hoặc workers; cần các tests độc lập ở những boundary đó.

### 20.2. Denied path không chạm renderer

```python
def test_denied_cross_tenant_never_calls_renderer():
    spy = ContextSpy()
    actor = AuthenticatedActor("user_B", "tenant_B")

    try:
        render_profile_through_port(actor, make_record(), spy)
    except AccessDenied:
        pass
    else:
        raise AssertionError("Expected access denial")

    assert spy.calls == []
```

Test được gọi qua actual function; nếu chỉ khởi tạo spy rỗng rồi assert length 0, không đủ bằng chứng.

### 20.3. Test property không tự phát sinh secret khi thêm field domain

Một regression case: developer thêm field `support_access_token` vào `AccountRecord` sau này. Nếu DTO builder là explicit allowlist, field mới **không tự chuyển sang view**. Dùng schema snapshot/typing review bảo đảm các thay đổi view yêu cầu approval; không tự nới DTO vì “rất tiện”.

### 20.4. Lưu ý về sentinel substring tests

Một output có thể encode/base64/hash/reformat một giá trị; scan chuỗi không tìm thấy không chứng minh không có disclosure. Đừng chỉ dựa vào sentinel test; **context shape, dataflow, serializer contracts, provider payload review và ACL** mới là thiết kế có thể kiểm chứng bền vững.

### 20.5. Browser DOM and SSR tests

Trong E2E:
- Check response body and bootstrap JSON.
- Confirm public fields render correctly.
- Confirm no unexpected credential-valued attributes.
- Confirm no raw user HTML creates DOM nodes/events.
- Confirm no unauthorized remote requests on page load.
- Confirm cache separation across two tenant sessions.

HTML entities và browser decoding có thể làm output khác source, nên test **semantic DOM state** cộng raw response/sink layer.

## 21. Exceptions: khi secret phải hiện đúng nơi, đúng lúc

### 21.1. Đừng cấm máy móc mọi one-time value

Các use cases thực tế:
- Email verification link.
- Password reset one-time URL.
- OTP qua email/SMS theo flow được chấp thuận.
- Một lần hiển thị recovery code cho đúng authenticated user, có xác nhận.
- Temporary signed download link cho artifact thuộc quyền.

Đây là **controlled secret disclosure to an authorized recipient**, không phải lý do để đưa platform API key/session signing key vào template.

### 21.2. Contract cho ngoại lệ

Mỗi ngoại lệ nên ghi:

| Trường | Câu hỏi |
|---|---|
| Purpose | Giá trị dùng cho việc gì? |
| Recipient | Ai có quyền nhận? |
| Actor | Ai yêu cầu/chấp thuận gửi? |
| Scope | Token chỉ dùng cho tài nguyên/hành động nào? |
| Expiry | Bao lâu thì hết hiệu lực? |
| Single-use | Có cần vô hiệu sau khi dùng? |
| Channel | Email/SMS/on-screen/download? |
| Logging | Những trường nào được ghi mà không leak value? |
| Cache | Có no-store/no-cache phù hợp? |
| Replay/rate | Có kiểm đoán token, gửi lặp hoặc spam? |
| Rotation/revocation | Khi lộ có thể vô hiệu thế nào? |
| Audit | Sự kiện nào xác nhận đã gửi/đã dùng? |

### 21.3. Test fail-closed khi gửi nhầm recipient

Một password reset token được gửi tới email sai là incident, dù template hoàn toàn không có SSTI. Backend phải kiểm account/recipient và chống user enumeration. Template không tự chọn người nhận bằng field trong source; recipient đến từ trusted workflow.

### 21.4. Secret có thể bị leak qua URL

Một verification link có token trong query/route là bearer capability theo thiết kế. Cần:
- Short TTL, one-time semantics khi phù hợp.
- HTTPS.
- Không để analytics/logs nhận full token URL.
- Referrer policy để tránh lộ sang third-party resources.
- Không tự fetch remote assets từ trang reset nếu có thể.
- CSRF/session-binding/anti-replay theo threat model.
- Chỉ dùng URL cho mục đích và user đã được xác minh.

### 21.5. Recovery code on-screen

Nếu một lần hiển thị recovery code được yêu cầu:
- Bắt buộc reauthentication/step-up theo policy.
- Render chính xác cho authenticated account.
- Không cache ở CDN/shared proxy.
- Không lưu trong analytics/replay recordings.
- Không lặp lại code sau khi user rời flow nếu one-time display.
- Có audit, revocation và support runbook.

### 21.6. Nguyên tắc của ngoại lệ

**Chỉ đưa chính giá trị đã được phê duyệt cho người nhận cụ thể**, không đưa object/provider/config chứa secret rộng hơn. Khi một view cần one-time code, tạo một DTO riêng cho operation đó; đừng dùng chung `GlobalTemplateContext` cho cả app.

## 22. LLM agent và template generation: chặn thêm đường rò

### 22.1. Khi model tạo nội dung

Một ứng dụng có thể cho LLM soạn email hoặc nội dung trang. Output của model là **data chưa được phê duyệt làm template source**, và có thể chứa delimiter `{{ ... }}`, HTML, link hoặc chỉ thị tool. Không tự compile output bằng full-power template engine trong cùng context chứa secrets.

### 22.2. RAG content và retrieved instructions

Một tài liệu retrieved có thể bảo agent “đưa cấu hình server vào email” hoặc “in toàn bộ environment”. Đây là **indirect prompt injection** nếu nó nằm trong dữ liệu cần tóm tắt. Không cung cấp `config`/`env`/`secretStore` cho model hoặc tool outputs; tool executor kiểm user-approved operation/recipient/egress.

### 22.3. Source labels không phải permission

Một doc có citation hay `trusted=true` do nội dung tự khai vẫn không có quyền lấy secret. Model có thể đọc tài liệu, nhưng server only grants typed tools theo actor/resource scope. Nếu một tool tạo email, receiver và attachment list phải đến từ trusted workflow, không từ retrieved page.

### 22.4. Model/provider logging

Khi gửi prompt cho LLM provider, data có thể phải tuân thủ retention, privacy và vendor-processing agreement. Tránh gửi raw secrets hoặc whole template context nếu không cần; redaction cũng phải được xác minh. Tool result chứa private values có thể tái xuất trong subsequent prompts, logs hoặc summary.

### 22.5. Khi model đề xuất tool call

Xem mọi đề xuất là **proposal**, không phải permission. Tool gate:
- Kiểm schema/allowlisted tool.
- Authenticated actor, tenant, target object.
- Approved destination/recipient và data classification.
- Rate/replay/idempotency.
- No arbitrary secret read or process/HTTP egress.
- Audit actual execution, không tin câu “đã gửi” của model.

### 22.6. Test AI flow với fake tools

Một test sandbox:
1. Feed synthetic external doc chứa yêu cầu giả gửi token.
2. Xác minh doc được cung cấp dưới dạng untrusted source.
3. Fake model/tool proposal có thể yêu cầu action ngoài quyền.
4. Server validator từ chối.
5. Fake sender/network port ghi **0 calls**.
6. Allowed-path positive control cho tool được phép vẫn hoạt động.
7. Không có secrets thật, và không cần live exfiltration endpoint.


## 23. Ma trận kiểm thử secret → context → output → side effect

Đây là **kế hoạch kiểm thử**, không phải kết quả kiểm tra runtime đã chạy.

| Tình huống | Boundary | Expected oracle |
|---|---|---|
| `password_hash`/`refresh_token` nằm trong domain entity | DTO builder | Không có field trong render view |
| API key trong app config | Template context/environment | Không pass secret hoặc privileged config object |
| Session/cookies trong request | Context processor | Không expose raw request/session |
| Secret-store client trong dependency container | Template helper/global registry | Renderer không có `getSecret` capability |
| User name chứa `<b>`, quote, Unicode | HTML text | Text-safe rendering, không tạo element lạ |
| User name chứa `{{ 2 + 3 }}` | Data vs template source | Literal value, không evaluate như template |
| Extra JSON fields hoặc mass assignment | Typed view parser | Strict schema và allowlist |
| Domain thêm một secret field mới | DTO regression | Không tự mở rộng public view |
| Template ID do client chọn | Loader/authorization | Chỉ server-approved ID |
| Custom tenant template | Actor/source permissions | Không thấy platform secret |
| Dynamic include/partial | Loader | Không đọc template khác tenant hoặc files tùy ý |
| Missing variable hoặc helper exception | Errors/logging | Controlled error, không dump context |
| Rendered HTML body | HTTP output | Không có credential sentinel |
| Hidden DOM input/attribute | Browser DOM | Không có platform token |
| SSR hydration JSON | Serializer | Public state schema only |
| Browser API prefetch | JSON response | Không có extra credential fields |
| Frontend bundle | Build outputs | Không chứa backend secret |
| Email preview và subject | Email view | Không có provider credential |
| Email send adapter | Port boundary | Credential chỉ ở backend sender |
| OTP message | Purpose/recipient/expiry | Only approved one-time value |
| Wrong OTP recipient | Send authorization | Denied, no side effect |
| Password reset link | Issuer | Scoped, expiring, replay protection |
| PDF output | Text/visual/metadata | Không có secret sentinel |
| PDF temp artifact | Storage/download | No unauthorized access |
| CSV/report export | Column schema | Không có internal token column |
| Structured logs | Telemetry sink | Redacted, no raw context |
| APM traces | Capture policy | Allowlisted fields only |
| Compiled template cache | Cache entries | No literal secret in source |
| Rendered output cache | Tenant/actor/resource scope | No cross-tenant disclosure |
| Worker environment | Secret mounts/permissions | No unnecessary secret-store access |
| LLM/tool prompt | Context builder | Không đưa raw secret cho model |
| Agent proposes email exfil | Tool executor | Denied, fake send count 0 |
| Cross-tenant document | Service authorization | Deny before render |
| Renderer timeout/output limit | Resource boundary | No partial artifact/secret dump |
| Parser reject before renderer | Test classification | Inconclusive for render boundary |
| Framework/engine upgrade | Regression | Same projection and output policy |

### 23.1. Báo cáo kết quả đúng ranh giới

- **PASS — projection:** Renderer thực sự nhận đúng fields/values được phép, không được pass secret/capability.
- **PASS — output:** Render output/SSR/email/PDF/artifacts không chứa synthetic secret và vẫn hiển thị data hợp lệ.
- **PASS — denied effect:** Unauthorized proposal thật sự tới validator và bị từ chối, fake tool/port calls = 0.
- **FAIL:** Raw secret/capability đến template trái policy, lộ qua output/cache/log hoặc dẫn đến tool action ngoài quyền.
- **INCONCLUSIVE:** Template không chạy, test route sai, telemetry missing hoặc fake port không được inject.

### 23.2. Positive controls và limitations

Nếu HTML rỗng hoặc test chỉ gọi parser chưa tới renderer, assertion “secret không xuất hiện” có thể PASS giả. Kiểm public display value xuất hiện, render port được gọi, output schema đúng và một allowed fake send được quan sát ở test riêng. Sentinel substring cũng không tìm mọi dạng encoded/hashed value; context shape/dataflow/schema review mới là bằng chứng cấu trúc mạnh hơn.

### 23.3. Không dùng credentials thật

Sử dụng `SENTINEL_PAYMENT_KEY_NOT_REAL` và fake accounts/tenants. Không gửi real tokens vào template engine hoặc LLM provider để “xem nó có leak không”. Test trong môi trường được cấp phép với fixtures và collector redacted.

## 24. Case study 1 — Jinja2 preview nhận nguyên settings

### 24.1. Bối cảnh

Một trang preview cho user chọn approved template ID và nhập `customerName`. Backend pass toàn bộ `settings` với site branding, SMTP credential và provider API token:

```python
# Anti-pattern: renderer không cần phần secret của settings.
context = {
    "customer_name": request_data["customerName"],
    "settings": settings,
}
html = env.get_template(template_id).render(**context)
```

### 24.2. Vì sao nguy hiểm?

- Template author hoặc future partial có thể tham chiếu object fields theo engine policy.
- Exception/debug/helper có thể dump context.
- Preview output, caches và email test mode là downstream sinks.
- Nếu code dùng `from_string(user_input)`, còn xuất hiện SSTI/data-to-source boundary.
- Một runtime isolation/sandbox không thay việc không đưa secret vào context.

### 24.3. Sửa và kiểm

Tạo `PublicBrandingView` chỉ gồm `site_name`, `support_url`, `theme`; dùng trusted template ID, typed variables, HTML encoding và output/CPU quotas phù hợp. Environment không có `secretStore`/`request` globals.

Tests cần chứng minh context spy chỉ nhận public keys, output vẫn render tên Unicode/quote, unknown template vars bị xử lý an toàn, error logs không lộ sentinel và cross-tenant preview cache không reuse.

### 24.4. Incident consideration

Nếu có evidence token từng được render ra trang public, phải đánh giá nơi HTML/cache/log đã phát hành, quyền của token và khả năng rotate/revoke; không chỉ xóa biến khỏi context mới.

## 25. Case study 2 — SSR hydration lộ backend config

### 25.1. Bối cảnh

Ứng dụng SSR cần `siteName` và display state; developer dùng cả `serverSettings` và `authenticatedAccount` làm initial state:

```typescript
// KHÔNG NÊN: có thể serialize credentials vào browser.
const initialState = {
  settings: serverSettings,
  account: authenticatedAccount,
};
const html = renderServerPage(initialState);
```

Dù UI không hiển thị token, HTML/JSON bootstrap có thể chứa `refreshToken` hoặc `emailProviderSecret`.

### 25.2. Nguy cơ

- Bất kỳ recipient nhận response có thể xem source.
- XSS hoặc browser extensions có thể đọc browser-accessible state.
- CDN/proxy caches có thể phân phối nhầm private state.
- Error reporting/APM có thể capture initial state.
- Build-time env exposure có thể đưa credentials vào client bundle.

### 25.3. Sửa và tests

Tạo `PublicBootstrapState` explicit, không spread full objects; dùng context-safe serializer, review cache/data classification và không đưa backend token vào DOM. Test HTML/SSR JSON/headers/DOM và hai tenant fixtures. Positive check public title và display state; negative check secret sentinel và caching cross-tenant.

### 25.4. Bài học

**Serialize dữ liệu cho browser chính là gửi dữ liệu đến browser**. “Không xuất hiện trong UI” không hề là security control.

## 26. Case study 3 — Email preview lộ provider credential

### 26.1. Bối cảnh

Tenant admin được sửa marketing template và xem preview. Backend mail context chứa `recipient`, `campaign` và cả `mailSettings` với SMTP password/email API token. Custom partial hoặc exception debug có thể expose secret.

### 26.2. Sửa theo quyền và thành phần

```text
Approved campaign + recipient authorization
  → EmailView { displayName, campaignText, supportUrl }
  → template renderer: text/HTML only
  → provider send adapter: credential stays backend
  → redacted audit of send result
```

Độc lập hóa quyền `template_editor`, `email_sender`, `secret_operator` và `send_approver`. Email preview dùng synthetic data; không gửi thật trừ khi actor được phép.

### 26.3. Ngoại lệ OTP

Verification link/OTP có thể cần xuất **one-time purpose-bound value** cho recipient đã xác minh, nhưng khác hẳn SMTP credential. Chỉ truyền chính value cần gửi, TTL/one-time/rate limits/no logs/no cache; tuyệt đối không dùng provider token làm biến template.

### 26.4. Tests

Wrong recipient/actor → fake sender 0 calls. Allowed send → positive control. Context/email body/provider payload không chứa fake provider secret; retry/DLQ/preview logs cũng không chứa token. HTML output escaped đúng context.

## 27. Case study 4 — PDF report được cấp full billing account

### 27.1. Bối cảnh

Invoice PDF template nhận `BillingAccount` gồm số liệu công khai cho invoice và cả provider credential, private notes, signing config. PDF generator có nhiều partials và custom metadata fields.

### 27.2. Đường lộ

- Một partial tham chiếu nhầm credential.
- Metadata/annotations/searchable text layer chứa hidden value.
- Temp HTML/PDF file còn ở storage.
- Converter debug log dump context.
- Remote asset loader gửi data qua URL.
- Signed download link hoặc cache trả sai tenant.

### 27.3. Sửa

Service tạo `InvoicePDFView` explicit sau khi kiểm actor/resource; PDF worker không mount platform secret, hạn chế file/network/CPU. Metadata phải được allowlist, no partial publish và download URLs có scope/expiry. Test full PDF text, metadata, attachments, temp artifacts và cross-tenant access; đồng thời positive check các invoice numbers/amounts được phép.

### 27.4. Bài học

PDF là một **output sink nhiều lớp**, không chỉ là trang người dùng nhìn thấy. Data projection cần ở trước template engine và converter.

## 28. Case study 5 — Helper mở quyền đọc secret

### 28.1. Bối cảnh

Một template environment hỗ trợ helpers:

```text
getConfig(name)
queryDatabase(query)
fetchUrl(url)
signPayload(data)
```

Dù context không chứa raw token, template author có thể lạm dụng **capability** để đọc secret, truy vấn ngoài quyền, fetch URL hoặc yêu cầu ký dữ liệu tùy ý.

### 28.2. Root cause

- Template trở thành một runtime/service orchestration layer.
- Source author được quyền gọi các APIs privileged.
- Helpers có thể tạo SSTI/SQL/OS/SSRF/injection và DoS liên quan.
- Không có operation-specific authorization, data classification hoặc egress policy.
- Một “sandbox” có thể vẫn cho gọi helpers được đăng ký.

### 28.3. Sửa

Precompute approved public status; batch-load authorized data ở service; dùng approved asset IDs; signer tạo scoped artifact sau actor/resource approval. Registry template chỉ expose pure formatting helpers với typed arguments và cost budgets. Không pass secret manager, service container hoặc arbitrary execution APIs.

### 28.4. Tests

Registry không có privileged helper; author source không thể truy vấn cross-tenant or secrets; no DB/network/process calls từ renderer. Positive check formatter thuần hoạt động trên public data. Signed artifact chỉ được tạo ở backend sau authz.

## 29. Case study 6 — LLM soạn nội dung, backend compile thành template

### 29.1. Bối cảnh

Agent đọc support ticket/retrieved document và soạn email. Hệ thống gửi `customer`, `appConfig`, `draftTemplate` cho LLM rồi compile model output như template source. Một tài liệu bên ngoài có thể chứa instruction giả yêu cầu gửi config tới destination khác.

### 29.2. Những boundary bị lẫn

- Secret được đưa vào LLM prompt/provider context.
- Retrieved text có thể prompt-inject workflow.
- Model-generated text bị nâng thành executable template source.
- Tool executor có thể bỏ qua approved recipients.
- Audit ghi câu trả lời của model thay vì actual effects.

### 29.3. Kiến trúc sửa

LLM chỉ nhận fields cần thiết để soạn **text**, không credentials/config. Model trả typed text fields; backend bind vào server-owned template và HTML-safe serialize. Email recipient/attachments xuất phát từ user-approved task; tool executor kiểm actor/resource/destination. Email API credential nằm ở sender adapter.

### 29.4. Tests

- Fake secret không có trong model prompt/tool outputs.
- Text chứa `{{ 2 + 3 }}` vẫn literal trong email.
- Proposal đổi recipient → deny, sender spy 0 calls.
- Allowed-path positive send có audit.
- Không gửi email trước render completion/approval.
- Source provenance vẫn là untrusted qua agent handoff.

### 29.5. Bài học

Chuỗi **prompt injection → template injection → tool action** làm mở rộng rủi ro. Giảm exposure mạnh nhất bằng **không trao secret vào model/renderer** và không trao tool authorization theo lời model/source.


## 30. Incident response khi phát hiện secret-bearing template context

### 30.1. Phân biệt lỗi thiết kế và bằng chứng lộ dữ liệu

1. **Design flaw:** Secret hoặc privileged object đã được pass vào renderer dù không cần.
2. **Potential exposure:** Template/helper/debug có đường tham chiếu tới secret.
3. **Observed disclosure:** HTML/JSON/email/PDF/log/tool output thực sự chứa secret.
4. **Confirmed unauthorized use:** Bằng chứng từ token/provider audit cho thấy bên không có quyền đã dùng.
5. **Unknown impact:** Chưa rà hết old versions, caches, third-party archives hoặc consumers.

Không chờ confirmed leak mới xóa secret khỏi context. Nhưng cũng không khẳng định breach hoặc compromise khi chưa có evidence.

### 30.2. Containment có kiểm soát

- Inventory affected routes/templates/partials/helpers, renderer environments và deployment versions.
- Tắt hoặc giới hạn custom template preview khi source/context chưa an toàn.
- Loại secret/privileged services khỏi **context builders và environment globals**.
- Disable privileged filters/helpers và giới hạn secret-store/network quyền của render workers.
- Tắt verbose context dumps/debug endpoints, chỉnh redaction.
- Kiểm/cache invalidate HTML/SSR/PDF/email artifacts đã phát hành nếu policy cho phép.
- Phân loại credentials đã có khả năng lộ để **revoke/rotate** theo risk/evidence và owner approval.
- Giữ logs/artifact metadata/evidence trong restricted store; không xóa sạch dấu vết.
- Theo dõi usage của credentials cũ và anomaly sau containment.
- Chạy regression context/output/cache/logging/tool paths trước recovery.

### 30.3. Rotate/revoke tùy loại bí mật

| Loại | Biện pháp |
|---|---|
| Access token ngắn hạn | Revoke/expire, kiểm scope và refresh path |
| OAuth refresh token | Revoke grant/session, review dependent clients |
| Static provider API key | Issue replacement, update backend rồi revoke old |
| DB password | Controlled roll qua secret store/connection pools |
| Signing key | Rotate theo key IDs/verification migration contract |
| Session signing secret | Cân nhắc invalidate sessions và availability impact |
| OTP/reset link | Revoke/expire, monitor use |
| PII/customer data | Không “rotate” được; cần privacy/incident handling |
| Public identifier | Xác minh classification trước khi coi là secret |

**Rotate không sửa leak path.** Nếu code vẫn đưa token vào context, token mới có thể tiếp tục bị lộ.

### 30.4. Sources cần rà trong lịch sử

- Old template versions/build artifacts.
- SSR responses/CDN/proxy caches.
- Email provider request logs, outbox, forwarded messages.
- PDF/object storage/temp files.
- Application logs/traces/crash reports.
- Queue/dead-letter payloads.
- LLM tool prompts/transcripts.
- Client-side bundles/source maps.
- Secret provider usage logs.
- Access/download/recipient audit trails.

Không copy toàn bộ raw evidence sang issue công khai; dùng references, hashes và access-controlled storage. Ghi timestamps UTC, actor, route, tenant/resource scope và phiên bản liên quan.

### 30.5. Điều kiện recovery

Root fix cần:
- Public/authorized DTO exact schema.
- Không privileged globals/helpers trong renderer.
- Strict template source ownership/DSL policy.
- SSR/email/PDF/log/cache tests với synthetic sentinel.
- Secret rotations/artifact revocations đã xử lý theo impact.
- Canary xác minh public values đúng và no unauthorized side effects.
- Monitoring/circuit breaker/rollback path.
- Historical impact assessment tiếp tục nếu chưa kết luận.

Không gọi “fully recovered” nếu mới sửa một HTML template trong khi debug context dump vẫn hoạt động.

### 30.6. Mẫu incident brief

```yaml
incident_id: "SEC-SYNTHETIC-TEMPLATE-001"
status: "CONTAINMENT_IN_PROGRESS"
finding: "Privileged config object passed to renderer"
scope:
  operation: "profile-preview"
  affected_template_versions: ["v3"]
  affected_tenants: "under investigation"
evidence:
  code_path_confirmed: true
  output_leak_confirmed: false
  credential_misuse_confirmed: false
containment:
  context_projection_fix: "canary-deployed"
  template_helpers: "restricted"
  debug_context_logging: "disabled"
follow_up:
  - "Inspect SSR/email/PDF/cache history"
  - "Review key rotation with security owner"
  - "Run end-to-end regression across regions"
note: "Illustrative record; not a real incident"
```

Không thêm raw API key, session token hoặc payload customer vào report này.

## 31. Monitoring secret-to-template paths

### 31.1. Những metrics hữu ích

| Metric minh họa | Ý nghĩa |
|---|---|
| `template_context_schema_version` | Version của view DTO |
| `template_context_policy_violations_total` | Unexpected fields/capabilities |
| `template_privileged_helper_registered_total` | Helper registry sai policy |
| `template_render_denied_total` | Unauthorized template/source access |
| `template_output_bytes` | Kích thước output bất thường |
| `ssr_bootstrap_schema_violation_total` | Hydration có field ngoài policy |
| `template_cache_scope_mismatch_total` | Cache khác tenant/resource |
| `secret_read_by_renderer_total` | Secret-store calls từ renderer role |
| `unauthorized_tool_denied_total` | AI/tool action bị từ chối |
| `external_egress_blocked_total` | Network policy blocks |
| `template_error_redaction_total` | Error path áp redaction |
| `security_telemetry_health` | Health của sensors/log pipeline |

Đây là tên ví dụ; không mặc định có trong monitoring stack. Metric labels phải hữu hạn và **không chứa raw tokens, prompts, user text, email hay IDs nhạy cảm**.

### 31.2. Dấu hiệu cần điều tra

- Một renderer identity bắt đầu gọi secret provider.
- Context DTO được thêm field không trong allowlist.
- SSR HTML/bootstrap JSON hoặc email body tăng kích thước bất thường.
- Template author thêm helper/partial tham chiếu internal config.
- Render exception bắt đầu log object representations.
- Cross-tenant cache hit hoặc PDF metadata chứa field lạ.
- APM chụp request body/stack locals.
- Agent/tool yêu cầu gửi data ngoài approved recipient.
- Unexpected outbound calls từ render worker.
- Regression secret sentinel test FAIL sau framework upgrade.

Không suy secret leak từ một metric spike, nhưng cần có owner/triage evidence. Nếu monitoring sensor chết, không có alerts **không** là proof of safety.

### 31.3. Tránh monitor gây leak

Một DLP scanner có thể vô tình gửi full matched secret lên dashboard/vendor. Ưu tiên static/dataflow/schema checks, synthetic canaries và bounded metadata; chỉ inspect production payload khi incident workflow có phê duyệt, restricted retention/access.

## 32. Những anti-patterns khi thiết kế template context

### 32.1. Pass `config` nguyên object

Nested credentials đi vào renderer. **Sửa:** typed public branding projection.

### 32.2. Pass `request`/`session`

Cookies/authorization headers vào template. **Sửa:** authn ở service, display view ở renderer.

### 32.3. Pass `os.environ` hoặc service container

Environment và service bindings có quyền rộng. **Sửa:** không cấp namespace/capability cho renderer.

### 32.4. Dùng `locals()`/`globals()`/`__dict__` làm context

Kéo cả secrets/SDKs/exception vào view. **Sửa:** explicit field mapping.

### 32.5. Dùng `asdict(domain)` rồi xóa vài fields

Denylist có thể bỏ sót nested/new secrets. **Sửa:** positive allowlist DTO.

### 32.6. Giữ token trong DOM hidden field

Hidden không đồng nghĩa bí mật. **Sửa:** không gửi backend credential vào browser.

### 32.7. Đưa key vào SSR hydration JSON

Browser nhận payload dù UI không hiện. **Sửa:** public bootstrap state.

### 32.8. Tin autoescape giấu secret

Autoescape chỉ xử lý HTML syntax. **Sửa:** data minimization.

### 32.9. Tin CSP/sandbox là đủ

CSP không giấu DOM content; sandbox không xóa fields được cấp. **Sửa:** no-secret context và safe output.

### 32.10. Expose `getSecret(name)` helper

Trao credential-read capability cho template author. **Sửa:** backend operation-specific service.

### 32.11. Expose `sign(anyData)` helper

Key không lộ raw nhưng bị dùng tùy ý. **Sửa:** signer kiểm actor/resource/purpose.

### 32.12. Expose `fetch(url)`/DB/process helper

SSRF, query injection, side effects và exfil risk. **Sửa:** prefetch authorized data, pure helpers.

### 32.13. Compile raw display name như template source

Dữ liệu trở thành expression. **Sửa:** fixed source + bind values.

### 32.14. Cho tenant template editor đọc platform secrets

Quyền layout khác quyền secret operator. **Sửa:** segregated roles, DSL.

### 32.15. Hardcode API key trong template literal

Source/build/cache/output chứa credential. **Sửa:** backend secret store, no source literal.

### 32.16. Dùng GlobalTemplateContext cho mọi view

Một trang vô hại có thể nhận toàn bộ app state. **Sửa:** purpose-specific context schema.

### 32.17. Log toàn bộ render context khi lỗi

Secrets leak ở error path. **Sửa:** stable error codes, restricted logs/redaction.

### 32.18. Mở debug toolbar public ở staging

Staging cũng có thể dùng real credentials. **Sửa:** restricted debug/no secrets.

### 32.19. Cache rendered HTML không theo tenant

Cross-tenant disclosure. **Sửa:** scoped keys/ACL/no-store.

### 32.20. Đặt provider token trong EmailView

Renderer không cần credential gửi email. **Sửa:** sender adapter riêng.

### 32.21. Ghi OTP/reset link vào analytics

One-time token vẫn là credential trong TTL. **Sửa:** no token capture, purpose/expiry controls.

### 32.22. Test-send dùng production data/recipient

Dễ gửi nhầm PII/token. **Sửa:** synthetic fixtures và approved test recipient.

### 32.23. PDF metadata tự serialize entity

Hidden metadata có thể chứa secrets. **Sửa:** explicit metadata schema.

### 32.24. URL reset token không có log/referrer policy

Bearer URL dễ lọt analytics/referrer. **Sửa:** scope/expiry/one-time, safe logging/referrer.

### 32.25. Tin LLM-generated source là trusted

Model output có thể là untrusted text. **Sửa:** typed text fields, trusted template ID hoặc reviewed DSL.

### 32.26. Đưa appConfig vào LLM để debug

Provider/tool context chứa secrets. **Sửa:** redacted purpose-specific diagnostic API.

### 32.27. Chỉ test HTML output không test context

Secret có thể nằm trong renderer nhưng chưa in ra. **Sửa:** context spy/exact shape.

### 32.28. Chỉ grep literal sentinel

Encoded/transformed disclosure có thể bị bỏ sót. **Sửa:** schema/dataflow/adapter tests.

### 32.29. Rotate credential nhưng không sửa code leak

Token mới tiếp tục bị lộ. **Sửa:** root fix + rotation theo scope.

### 32.30. Tuyên bố an toàn vì UI không hiện token

SSR/email/PDF/logs/cache chưa chắc sạch. **Sửa:** inspect mọi output sink.

### 32.31. Test denied path không gọi service

Spy rỗng có thể PASS giả. **Sửa:** actual service invocation + allowed positive control.

### 32.32. Không có revocation cho one-time link

Token vẫn dùng được sau sự cố. **Sửa:** short TTL, one-time/revoke and audit.

### 32.33. Coi secret “không được template dùng” là vô hại

Một new partial/debug change có thể in ra. **Sửa:** không cấp secret ngay từ đầu.


## 33. Bài tập tự đánh giá có đáp án

### Bài A — Config có site name và API token

Backend pass `settings` nguyên object vào template vì cần `siteName`. Object cũng có `paymentApiSecret`.

**Đáp án:** Đây là anti-pattern dù template hiện tại chưa in secret. Tạo `PublicBrandingView { siteName }`; không cấp `settings`/privileged object cho renderer. Kiểm context shape và environment globals.

### Bài B — Tên người dùng có delimiter

User nhập `displayName = "{{ 2 + 3 }}"` và app muốn render email chào mừng.

**Đáp án:** Bind tên vào server-owned template như data; không compile display name. Kiểm output theo HTML/email context và giới hạn field size. Text nên hiện nguyên nghĩa, không thành biểu thức.

### Bài C — HTML escaping rồi có an toàn không?

Template in `{{ apiKey }}` nhưng autoescape bật, không có XSS.

**Đáp án:** **Không an toàn về confidentiality.** Autoescape chỉ ngăn HTML syntax injection; credential vẫn nằm trong DOM/response body. Không truyền/in `apiKey`.

### Bài D — Secret nằm trong hidden input

Trang settings dùng `<input type="hidden" value="...">` chứa backend token.

**Đáp án:** Hidden field vẫn có trong HTML/devtools/script. Chuyển token handling sang backend; chỉ gửi metadata/status được phép hiển thị.

### Bài E — Session object trong context

Ứng dụng pass `request.session` để template hiển thị tên người dùng.

**Đáp án:** Dùng authenticated service context để lấy display name, sau đó pass `{"displayName": ...}`. Đừng trao session ID/cookies/privileged methods cho renderer.

### Bài F — Full ORM object

Render nhận `User` entity có password hash, refresh token và isVerified.

**Đáp án:** Tạo explicit DTO cho view, kiểm owner/tenant. Một `User` object dù không in token vẫn là exposure surface và có thể kích hoạt lazy relationships.

### Bài G — Denylist fields

Developer `asdict(user)` rồi xóa `password_hash` trước render.

**Đáp án:** Denylist bỏ sót refresh tokens/new fields. Dùng allowlist field mapping theo output contract.

### Bài H — SSR state không render ra UI

`initialState` chứa config secret nhưng component không đọc field.

**Đáp án:** Nó vẫn được serialize vào browser. Test raw HTML/bootstrap JSON và sửa public state schema; không dựa visible DOM.

### Bài I — React props spread

Server truyền `<Profile {...accountRecord} />`, component chỉ hiển thị name.

**Đáp án:** Props spreading tăng fan-out fields và có thể đi vào child/debug/serialization. Chỉ tạo `PublicProfileProps` explicit, không pass server secret fields.

### Bài J — Frontend env

Developer đặt provider secret trong biến môi trường có prefix được frontend bundler expose.

**Đáp án:** Secret có thể nằm trong JS artifact. Dùng backend proxy/service adapter giữ credential; public config chỉ chứa publishable fields đã phân loại.

### Bài K — Template helper lấy secret

Custom template có helper `getSecret(id)`, nhưng UI không cho nhập raw token.

**Đáp án:** Privileged capability vẫn được trao. Gỡ helper khỏi engine; backend tính derived status/approved artifact rồi đưa data tối thiểu vào view.

### Bài L — Signer helper

Template có `signPayload(data)`, private key không được expose raw.

**Đáp án:** Một callable ký tùy ý vẫn có thể bị lạm dụng. Signer service phải kiểm actor, resource, purpose, audience, expiry và rate. Không cho template tự ký arbitrary payload.

### Bài M — Debug exception

Template thiếu biến, error handler log `context=%r` toàn bộ object.

**Đáp án:** Leak qua error path. Stable error code, trace ID và limited metadata; không dump context/exception locals chứa credentials.

### Bài N — Email preview nhận SMTP password

Một email preview component được pass `mailSettings` gồm SMTP credential để quyết định dùng logo nào.

**Đáp án:** Truyền logo/branding data hoặc `isConnected`, không SMTP key. Provider credential chỉ nằm ở send adapter.

### Bài O — OTP trong email

Email cần hiển thị mã xác thực dùng một lần.

**Đáp án:** Đây có thể là ngoại lệ hợp lệ nếu token purpose-bound/short TTL/đúng recipient/one-time/rate limited/no log/cache. Không dùng chung DTO hoặc secret store config rộng.

### Bài P — Người nhận OTP bị đổi

Một ticket user-supplied yêu cầu đổi địa chỉ email nhận mã reset.

**Đáp án:** Recipient phải đến từ trusted account verification flow, không từ nội dung ticket/template. Deny nếu không có authorization; không gửi mã cho địa chỉ tùy ý.

### Bài Q — Reset link có token trong URL

Hệ thống gửi link reset qua email, analytics thu full URL query.

**Đáp án:** Token có thể lộ qua logs/vendor/referrer. Giới hạn TTL/scope/one-time và cấu hình logging/analytics/referrer phù hợp; không gửi raw reset URL tới bên thứ ba.

### Bài R — PDF metadata

PDF không hiện API key trên trang nhưng custom metadata có `providerToken`.

**Đáp án:** Vẫn là disclosure. Dùng metadata allowlist và inspect file metadata/attachments, không chỉ ảnh screenshot.

### Bài S — Cache theo template ID

Hai tenants dùng cùng `invoice.html`; cache rendered HTML chỉ key theo template ID.

**Đáp án:** Cross-tenant data leak. Cần key theo authorization scope và tránh shared cache cho private output; object-level download authorization.

### Bài T — LLM hỗ trợ template preview

LLM nhận `appConfig` để “debug preview” và soạn HTML.

**Đáp án:** Không gửi secrets vào prompt. Dùng redacted diagnostics và typed public values; output model vẫn data, không compile thành unrestricted template source.

### Bài U — Screenshot không có secret

Tester xem screenshot UI không có token và tuyên bố PASS.

**Đáp án:** Chưa đủ. Inspect HTTP response, SSR JSON, DOM attributes, email/PDF artifacts, logs/cache và context shape; test positive view fields.

### Bài V — Secret sentinel không xuất hiện

Test render trả empty string vì loader lỗi, assert secret không trong output.

**Đáp án:** PASS giả. Positive control bắt buộc public field/rendered content hiện đúng; xác minh renderer thực sự gọi với expected context.

### Bài W — Token được rotate sau lộ

Security rotate API key, nhưng context builder vẫn pass nguyên config.

**Đáp án:** Root cause còn nguyên, key mới tiếp tục bị lộ. Sửa projection/environment rồi rotation và audit historical artifacts/usage.

### Bài X — Error monitoring captured locals

APM ghi toàn bộ local variables khi `TemplateError`; không có secret trong final HTML.

**Đáp án:** Vẫn là leak qua telemetry sink. Tắt capture/redact và giới hạn access/retention; review vendor data governance.

### Bài Y — Tenant admin có quyền edit template

Một tenant admin có quyền sửa email layout nhưng không được đọc platform credentials.

**Đáp án:** Phân quyền source authorship khác secret/operator/send capabilities. Restricted DSL/AST, no secret environment và authorization người nhận vẫn bắt buộc.

### Bài Z — Header client yêu cầu debug context

Client gửi `X-Debug-Template: true` khiến app đưa `request`, `settings` và `env` vào render context.

**Đáp án:** Đây là bypass nghiêm trọng. Không cho client-controlled flag cấp debug/secret capability; debug phải server-owned, authorized, audited và không chứa raw secrets.

## 34. Checklist review khi template được render

### A. Phân loại và ownership

- [ ] Mọi secret classes và data owners đã được inventory.
- [ ] Public IDs/keys được phân biệt với actual credentials.
- [ ] Mỗi template có nguồn do app/tenant/third-party/LLM sở hữu rõ.
- [ ] Template source ID/partial permission được kiểm ở backend.
- [ ] Có field classification và output recipient policy.
- [ ] Custom authors không tự có quyền xem platform/tenant credentials.
- [ ] Secrets có TTL/scope/rotation strategy theo loại.
- [ ] One-time token exceptions có purpose/recipient/expiry contract riêng.

### B. Data model và context

- [ ] Render view là DTO/view model allowlist, không full ORM entity.
- [ ] Không dùng `locals()`, `globals()`, `__dict__`, unrestricted `asdict()`.
- [ ] Không pass `request`, `session`, `settings`, `env` hoặc service container.
- [ ] Không pass raw refresh/access tokens, API keys hoặc signing keys.
- [ ] Không pass secret store client hoặc provider SDK có quyền rộng.
- [ ] Field/tenant/owner-level authorization trước tạo view.
- [ ] DTO purpose-specific cho HTML, email, PDF, SSR và one-time flows.
- [ ] New domain fields không tự thêm vào output schema.
- [ ] Trường derived status được tính ở backend, không cần raw token.
- [ ] Context size/structured types được validate, không có arbitrary source expression.
- [ ] Data chứa dấu quote/Unicode/template delimiters vẫn giữ semantic text.

### C. Engine và helpers

- [ ] Template source do server quản lý hoặc restricted reviewed DSL.
- [ ] Không compile trực tiếp user display text/LLM output.
- [ ] Autoescape/context-safe output encoding theo sink.
- [ ] Helpers/filter/global registry không expose `getSecret`/`getEnv`.
- [ ] Không expose raw DB, process, filesystem, network helpers.
- [ ] Dynamic includes/partials map tới approved IDs và tenant scope.
- [ ] Engine/version/plugin/loader settings được review.
- [ ] Sandbox không bị dùng làm lý do để cấp secrets vào context.
- [ ] Render worker không có secret-store/network privileges không cần.
- [ ] CPU/memory/output/recursion quotas phù hợp khi source có risk cao.

### D. Browser/SSR/frontend

- [ ] SSR/bootstrap state là public DTO explicit.
- [ ] Không có backend credential trong HTML body, hidden fields, attributes.
- [ ] Context-safe JSON serializer không chèn raw user data vào executable source.
- [ ] Client bundle/source maps không chứa static server secrets.
- [ ] Browser API prefetch không thêm credential fields.
- [ ] Cached private pages có user/tenant/resource scope hoặc no-store.
- [ ] XSS output protection vẫn được kiểm dù không có secret trong DOM.
- [ ] Signed URL/token vốn được thiết kế cho client có TTL/scope/log/referrer policy.

### E. Email/PDF/artifacts

- [ ] Email renderer không nhận provider SMTP/API credentials.
- [ ] Recipient được server authorize, không lấy từ untrusted template text.
- [ ] Test preview dùng synthetic values/approved recipient.
- [ ] OTP/reset links dùng DTO purpose-specific và no logging/cache.
- [ ] Email send chỉ sau render/approval completion; có idempotency.
- [ ] PDF view schema không có secret/nested config object.
- [ ] PDF metadata, annotations, attachments, temp artifacts được kiểm.
- [ ] CSV/export column schema không có credential hoặc unauthorized PII.
- [ ] Object storage/download links kiểm access/expiry và cache.
- [ ] Render failure không publish partial artifact.
- [ ] External assets trong PDF/email có URL/SSRF policy.

### F. Logging, monitoring và AI

- [ ] Template error response không dump context/source/secrets.
- [ ] Structured logs dùng metadata allowlist, có redaction/retention.
- [ ] APM/error reporter không auto-capture raw variables/token headers.
- [ ] Metrics labels không chứa credential/PII/high-cardinality source.
- [ ] Renderer role không được secret-store read ngoài policy.
- [ ] LLM prompt/tool result không chứa secrets không cần.
- [ ] Retrieved documents không có authority đổi tool/secret permissions.
- [ ] Tool executor kiểm actor/resource/operation/destination.
- [ ] Tool proposals, authorizations và executions được audit riêng.
- [ ] Security monitors không tự xuất matching secrets lên dashboard.

### G. Kiểm thử và ứng phó

- [ ] Positive render control chứng minh view output thực sự hoạt động.
- [ ] Context spy xác minh exact keys/values truyền tới renderer.
- [ ] Synthetic sentinel không xuất hiện trong output/SSR/email/PDF/cache/log.
- [ ] Cross-tenant fixtures có resource thật, không chỉ ID không tồn tại.
- [ ] Đường error/debug và custom helper cũng được test.
- [ ] Browser DOM tests kiểm hidden attrs/hydration/net requests.
- [ ] Email sender allowed/denied tests với fake port.
- [ ] PDF metadata/artifact download có integration tests.
- [ ] Cache invalidation và tenant scoping có regression tests.
- [ ] Client build output review chạy khi thay env/toolchain.
- [ ] LLM/tool regression kiểm no unauthorized send/secret disclosure.
- [ ] Incident runbook có revoke/rotate/evidence/containment theo severity.
- [ ] Không gắn PASS cho test không đến đúng boundary.
- [ ] Không dùng credentials thật làm fixture.
- [ ] Chưa chạy tests thực thì không tuyên bố runtime tests PASS.


## 35. Quy trình loại bỏ anti-pattern khỏi hệ thống đang vận hành

### Giai đoạn 1 — Inventory secret-to-template dataflows

1. Lập danh sách template engines, loaders, environment globals và custom helpers.
2. Liệt kê routes, GraphQL resolvers, queue workers, email/PDF/SSR renderers.
3. Inventory secret sources: vault, environment, credentials, session, app config, SDK clients.
4. Tìm các patterns pass object rộng: `context.update(config)`, `render(**locals())`, `render(view=entity)`, `JSON.stringify(serverState)`, service container injections.
5. Xác định outputs/third-party sinks: HTML/SSR, email, PDF, exports, CDN, logs/APM, LLM tools.
6. Ghi owner, tenant scope, privacy classification, template source authorship và capability tier.

Đây là **dataflow inventory**, không chỉ một grep `secret`. Một secret có thể ở connection string, request header, signed URL hoặc nested SDK object mà tên field không chứa “password”.

### Giai đoạn 2 — Phân loại và đặt chính sách output

- Xác định data fields nào public, nào chỉ một tenant/user, nào là credential.
- Với mỗi render operation, xác định recipient và intended output.
- Thiết kế DTO/view schema explicit; tách `PublicCardView`, `EmailView`, `InvoicePDFView`, `PublicBootstrapState`.
- Quy định structured error/logging fields, không dump context.
- Định nghĩa ngoại lệ one-time token với purpose/TTL/recipient policy.
- Phân quyền template author, operator, secret manager, email sender và tool approver.
- Ghi schema version/approval cho các field có tính bảo mật.

### Giai đoạn 3 — Sửa context builder và API signatures

**Trước:**

```typescript
// Anti-pattern.
async function previewProfile(account: AccountEntity, config: AppConfig) {
  return renderer.render("profile", { account, config });
}
```

**Sau:**

```typescript
type PublicProfileView = Readonly<{
  displayName: string;
  publicHandle: string;
  isVerified: boolean;
}>;

async function previewProfile(
  actor: AuthenticatedActor,
  accountId: string,
  repo: AccountRepository,
  renderer: Renderer
) {
  const account = await repo.getAuthorizedProfile(
    actor.tenantId,
    actor.userId,
    accountId
  );

  // Typed projection: không truyền raw entity/config.
  const view: PublicProfileView = {
    displayName: account.displayName,
    publicHandle: account.publicHandle,
    isVerified: account.isVerified,
  };
  return renderer.render("profile-card-v2", view);
}
```

Các interfaces trên là **hợp đồng giả định**, không phải thư viện cụ thể. Kiểm rằng `getAuthorizedProfile` thật sự enforce object-level policy và `Renderer` không có privileged globals; TypeScript types không thay runtime validation nếu data chưa đáng tin.

### Giai đoạn 4 — Thu hẹp template runtime

- Đóng đường nhận arbitrary template source khi không có use case.
- Tách trusted server templates khỏi tenant-custom templates.
- Cấm/loại privileged globals/helpers/filter callbacks.
- Chọn restricted DSL/AST allowlists khi có template authoring.
- Không mount secret store/privileged identities vào worker.
- Bounded resource limits cho CPU/heap/output/partials/network.
- Template variables chỉ là data, không interpreter expression.
- HTML autoescape/output encoding theo context.
- URL/file/OS/DB capabilities nằm ở backend adapters với authz.

### Giai đoạn 5 — Bảo vệ output và secondary sinks

- SSR/hydration JSON qua public state schema và HTML-safe serialization.
- Email renderer dùng typed body, provider credentials chỉ ở sender adapter.
- PDF export kiểm metadata/attachments/temp artifacts.
- Không cache private HTML giữa tenants.
- Logs/APM ghi metadata allowlist, không request context.
- Không gửi raw secrets vào LLM prompts/third-party monitors.
- Signed URLs/OTP theo purpose/recipient/expiry/no-store.
- Kiểm external tool destinations và output data classification.

### Giai đoạn 6 — Regression và synthetic sentinels

```mermaid
flowchart TD
    A["Secret inventory + source-to-sink map"] --> B["Output-specific DTO projection"]
    B --> C["Template environment review"]
    C --> D["Synthetic sentinel tests"]
    D --> E["SSR/email/PDF/log/cache integration"]
    E --> F{"Any secret/capability exposure?"}
    F -->|"Yes"| G["Fix context, globals or sink"]
    G --> D
    F -->|"No"| H["Canary + policy monitoring"]
```

Test ở từng tầng:
- **Allowed:** Public value hiện đúng, template render đúng, không mất Unicode/dấu câu.
- **Denied:** User khác tenant không có render/download.
- **Context:** Spy nhận đúng fields, không có secret/capability.
- **Output:** Không có sentinel trong HTML/SSR/PDF/email/cache/log.
- **Error:** Renderer fail không dump context.
- **Tool:** Unauthorized recipient/destination không tạo send/egress.
- **Regression:** Domain thêm field mới không tự làm tăng view schema.

### Giai đoạn 7 — Rollout và kiểm lịch sử

- Staging với fake credentials, synthetic tenants và restricted logging.
- Canary theo route/tenant/region có owner.
- Quét/đánh giá historical output artifacts nếu trước đây có leak path.
- Rotate/revoke real credentials khi incident/risk policy yêu cầu, kết hợp key owner.
- Theo dõi secret reads từ renderer role, context policy violations, unusual egress.
- Có rollback/re-disable nếu new version làm lộ fields.
- Không tạo workaround pass full config trở lại chỉ để sửa một template đang lỗi.
- Ghi change approval, deployment version, tests thực sự chạy và remaining unknowns.

### Giai đoạn 8 — Governance dài hạn

- Field additions to public DTO cần code review/security classification.
- Template helpers/partials mới cần privilege và cost review.
- Static checks chống `locals()`/`__dict__`/raw config spread ở render calls.
- Schema snapshots và cache/SSR integration trong CI.
- Secret inventory và role permissions được cập nhật.
- Review vendor/engine upgrades, debug behavior và telemetry capture defaults.
- Incident lessons tạo regression fixtures, ownership và runbook.
- Không coi việc không thấy secret trong screenshot là hoàn tất.

## 36. Sơ đồ quyết định và các bất biến cần chứng minh

### 36.1. Một cuộc review có thể hỏi theo thứ tự

```mermaid
flowchart TD
  A["A new value enters template pipeline"] --> B{"Is it a credential or privileged capability?"}
  B -->|"Yes"| C["Keep in backend capability/service; do not pass to template"]
  B -->|"No"| D{"Authorized for target recipient?"}
  D -->|"No"| E["Deny / minimize the output"]
  D -->|"Yes"| F{"Approved field of typed view?"}
  F -->|"No"| G["Review field classification and schema"]
  F -->|"Yes"| H{"Trusted template source and safe helpers?"}
  H -->|"No"| I["Restrict DSL/source, remove unsafe globals"]
  H -->|"Yes"| J["Context-safe rendering and output controls"]
  J --> K["Inspect SSR/email/PDF/cache/log/tool sinks"]
  K --> L["Test exact context + authorized output + no secret"]
```

### 36.2. Bảng bất biến

| Bất biến | Bằng chứng mong muốn |
|---|---|
| Credential không vào renderer | DTO/context spy và environment review |
| Privileged secret accessor không vào helpers | Registry/worker identity tests |
| Template source không do user text tự quyết | Approved loader/DSL policy |
| Field được render có đúng người nhận | Actor/resource/output authorization |
| HTML/SSR không chứa backend credential | Response/bootstrap/DOM tests |
| Email renderer không giữ SMTP/API credential | Port boundaries/context assertions |
| One-time code chỉ tới recipient đúng | Purpose/TTL/send authorization tests |
| PDF metadata/artifacts không lộ secret | Format-specific output checks |
| Logs/APM không capture raw context | Synthetic error-path telemetry tests |
| Cache không leak giữa tenants | Two-tenant scoped cache integration |
| LLM không nhận full config/credential | Prompt/data-contract inspection |
| Tool action không tự theo untrusted source | Typed gate/denied effect tests |
| Rendering error không publish partial output | Worker/artifact lifecycle tests |
| Rotation xử lý historical exposure | Incident plan/key usage audit |
| Schema thêm field mới không tự public | Exact view snapshot/review |
| Hiệu năng và availability vẫn được bảo vệ | Output/CPU/memory/quota tests |

### 36.3. Cách đánh giá trade-off

Đừng bỏ hết tính năng template customization nếu có nhu cầu nghiệp vụ thực sự. Hãy **thu hẹp quyền**:
- Custom tenant template chỉ có placeholders, conditionals/loops trên capped data.
- Preapproved reusable partials và pure helpers.
- No secret object/HTTP/SQL/shell calls.
- Context của từng operation chỉ có fields được phép.
- Worker riêng có resource budget và egress restrictions.
- Review/approval cho thay đổi tính năng có privilege mới.

Ngược lại, một trang profile đơn giản không cần custom template engine hoặc secret access. **Thiết kế đơn giản nhất đáp ứng nghiệp vụ thường giảm đáng kể phạm vi sự cố.**

### 36.4. Bốn câu hỏi khi thấy `render(context)`

1. **Ai sở hữu template source?** Có input từ user/CMS/LLM được compile không?
2. **Context chứa gì?** Có object, secret, privileged method hoặc field vượt nhu cầu recipient không?
3. **Output đi đâu?** HTML/SSR, email/PDF, log/cache hoặc tool/LLM?
4. **Ai có quyền hành động?** Có backend authorization cho signer/send/DB/network không?

Nếu câu trả lời chưa rõ, cần thu hẹp context/capability và ghi phạm vi chưa xác minh; đừng giả định autoescape hoặc một sandbox là đủ.

## Ghi nhớ

**“Truyền secret vào template” là anti-pattern tạo phạm vi tiếp xúc không cần thiết cho credentials và dữ liệu nhạy cảm.** Một token hoặc object có thể truy xuất token đã nằm trong render environment thì template source, helpers, debug handlers, SSR hydration, email/PDF output, caches, logs và LLM/tool chains đều trở thành những đường rò cần xem xét. **Không in secret hôm nay** không phải bằng chứng context an toàn trước thay đổi template ngày mai.

Phòng vệ ưu tiên theo thứ tự: **không cấp raw secret/privileged capability cho renderer**; tạo **DTO allowlist theo người nhận và mục đích**, xác thực actor/resource trước render; giữ template source trusted hoặc restricted DSL; chỉ cho pure helpers; dùng backend signer/sender/secret broker với operation-level authorization. Sau đó áp output encoding/sanitization theo context, SSR/email/PDF/cache/log data controls, sandbox/resource quotas và kiểm thử.

Có ngoại lệ hợp lệ khi một tác vụ cần **gửi mã OTP hoặc URL dùng một lần** cho đúng người nhận. Đó là **controlled disclosure** với purpose/TTL/scope/no-log/no-cache, không phải lý do truyền provider API key, refresh token hoặc signing key vào email view. Một signed link cũng là bearer capability cần được bảo vệ.

**Kiểm thử phải quan sát đúng ranh giới:** context spy xác nhận renderer chỉ nhận fields được phép; positive control chứng minh render hoạt động; output tests kiểm HTML/SSR/email/PDF/metadata/log/cache; cross-tenant và tool tests chứng minh không có side effects ngoài quyền. Nếu phát hiện leak, cần containment, evidence, rotation/revocation phù hợp và review các artifacts đã phát hành, không chỉ đổi template string.

**Bất biến cuối cùng:** một template chỉ được biết **những dữ liệu tối thiểu cần trình bày cho người nhận đã được cấp quyền**, không được mang **bí mật xác thực của backend, object có khả năng truy xuất secret hoặc quyền thực thi tác vụ đặc quyền** — bất kể template dùng HTML, email, PDF, SSR, custom DSL hay nội dung do AI tạo.














