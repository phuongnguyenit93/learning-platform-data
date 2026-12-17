# XSS, CSRF và cấu hình cookie cho ứng dụng web

> **Trọng tâm bài học:** Bảo vệ giao diện Django bằng template tin cậy có autoescape, middleware CSRF tiêu chuẩn và chính sách cookie theo vai trò. **Nguyên tắc cốt lõi:** Giữ dữ liệu ở dạng văn bản, bảo vệ luồng thay đổi trạng thái và kiểm chứng cấu hình thực sự được nạp; không dùng một lớp bảo vệ để thay thế các lớp còn lại.

## Mục tiêu học tập

- Phân biệt validation, escaping, xác thực, phân quyền và bảo vệ CSRF trong một luồng form.
- Áp dụng template tin cậy, autoescape và Django Form để hiển thị văn bản có dấu câu đúng ngữ cảnh.
- Cấu hình middleware CSRF cùng cookie Secure, HttpOnly, SameSite cho form cùng origin qua HTTPS.
- Kiểm chứng luồng GET–POST–GET hợp lệ và các thuộc tính cookie bằng test client cục bộ.
- Chẩn đoán lỗi hiển thị, session và cấu hình triển khai mà không hạ các cơ chế bảo vệ.

## 1. Đặt đúng ranh giới tin cậy

Trong một ứng dụng Python có giao diện web, bảo mật không kết thúc ở việc kiểm tra dữ liệu đầu vào. Dữ liệu hợp lệ vẫn cần được hiển thị đúng ngữ cảnh; một phiên đăng nhập hợp lệ vẫn cần được bảo vệ khi gửi biểu mẫu; cookie vẫn cần chính sách truyền và truy cập phù hợp.

Bài này thuộc chương **Bảo mật ứng dụng** của module `PYTHON_APPLICATION_DEVELOPMENT`. Trọng tâm là xây dựng và phát hành phần web của ứng dụng Python: giữ các cơ chế có sẵn của framework, viết kiểm thử hồi quy và kiểm tra cấu hình khi đóng gói, triển khai qua máy chủ WSGI hoặc ASGI. Ví dụ dùng **Django 5.2**, Django Template Language và middleware tiêu chuẩn, không tự xây dựng thuật toán chống CSRF.

Sau bài học, bạn cần phân biệt được ba trách nhiệm:

- **Phòng ngừa XSS:** giữ dữ liệu hiển thị ở vai trò dữ liệu, không trở thành mã của trang.
- **Phòng ngừa CSRF:** kiểm tra tính hợp lệ của luồng gửi yêu cầu có sử dụng thông tin xác thực tự động của trình duyệt.
- **Bảo vệ cookie:** giới hạn kênh truyền, khả năng truy cập và phạm vi gửi của từng cookie.

Người học nên biết request/response HTTP, biểu mẫu GET/POST, view, template, session và cách chạy bộ kiểm thử Django. Các ví dụ chỉ dùng một dự án thử nghiệm cục bộ, văn bản thông thường và tùy chọn giao diện không nhạy cảm.

### 1.1. Hai chiều dữ liệu khác nhau

```mermaid
flowchart TD
    A["Dữ liệu từ form, cơ sở dữ liệu hoặc API"] --> B["View tạo context văn bản"]
    B --> C["Template tin cậy có autoescape"]
    C --> D["HTML chứa văn bản và form nội bộ có token"]
    D --> E["Người dùng gửi POST hợp lệ cùng origin"]
    E --> F["Middleware kiểm tra CSRF"]
    F --> G["View kiểm tra dữ liệu và quyền khi cần"]
    G --> H["Lưu trạng thái rồi chuyển hướng"]
    H --> I["GET trang kết quả"]
    I --> B
```

Trong chiều thứ nhất, cần kiểm soát **cách diễn giải dữ liệu**. Trong chiều thứ hai, cần kiểm soát **điều kiện chấp nhận thao tác**. Hai yêu cầu này không thay thế nhau. Django cung cấp các lớp bảo vệ XSS và CSRF riêng biệt; cần dùng đúng mỗi lớp. [Tổng quan bảo mật Django](https://docs.djangoproject.com/en/5.2/topics/security/).

### 1.2. Các khái niệm cần tách biệt

| Khái niệm | Câu hỏi mà cơ chế này trả lời |
|---|---|
| Validation | Giá trị có đúng kiểu, độ dài và quy tắc nghiệp vụ không? |
| Output encoding/escaping | Giá trị có được biểu diễn đúng cho nơi sắp hiển thị không? |
| Authentication | Yêu cầu này thuộc danh tính nào? |
| Authorization | Danh tính đó có được thực hiện thao tác trên đối tượng này không? |
| CSRF protection | Yêu cầu dùng cookie có đáp ứng hợp đồng bảo vệ CSRF của ứng dụng không? |
| Cookie attributes | Trình duyệt được lưu, gửi và cho phép truy cập cookie theo điều kiện nào? |

Chẳng hạn, nhãn `Lan & Minh, "bản nháp"` có thể hoàn toàn hợp lệ về nghiệp vụ. Khi nhãn xuất hiện trong HTML, dấu `&` và dấu nháy vẫn cần được biểu diễn phù hợp. Không nên cấm tên có dấu câu chỉ để tránh xử lý đầu ra.

Một CSRF token hợp lệ cũng không phải giấy phép sửa dữ liệu của người khác. View vẫn phải kiểm tra người dùng và quyền truy cập ở tầng nghiệp vụ.

## 2. Phòng ngừa XSS bằng template tin cậy và autoescape

### 2.1. Hiểu XSS từ góc nhìn phòng thủ

XSS là tình trạng nội dung không đáng tin bị trình duyệt diễn giải thành mã của trang. Khi rà soát ứng dụng, có thể phân loại theo nơi dữ liệu đi qua:

- **Reflected:** dữ liệu từ một yêu cầu được đưa vào phản hồi ngay sau đó.
- **Stored:** dữ liệu đã được lưu trước khi xuất hiện trên trang.
- **DOM-based:** mã phía trình duyệt quyết định cách đưa dữ liệu vào cây tài liệu.

Phân loại này giúp tìm đủ các điểm hiển thị cần bảo vệ, không phải ba bộ quy tắc độc lập. Dữ liệu đã nằm trong cơ sở dữ liệu hay do tác vụ nền nhập từ API vẫn cần được coi là dữ liệu khi đưa ra giao diện. [Bảo vệ XSS trong Django](https://docs.djangoproject.com/en/5.2/topics/security/#cross-site-scripting-xss-protection).

### 2.2. Dùng đúng khả năng mặc định của Django

Django Template Language bật HTML autoescape theo mặc định. Với biến văn bản thông thường, template chuyển các ký tự có ý nghĩa đặc biệt trong HTML sang dạng biểu diễn tương ứng. Ví dụ an toàn dưới đây chỉ hiển thị văn bản:

```html
<!-- Template cố định, được lưu trong mã nguồn ứng dụng. -->
<p>{{ label }}</p>
```

Với `label` là `Lan & Minh, "bản nháp"`, phần HTML chứa:

```html
<p>Lan &amp; Minh, &quot;bản nháp&quot;</p>
```

Người dùng vẫn nhìn thấy dấu câu bình thường trên trang. Khác biệt nằm ở biểu diễn HTML, không phải thay đổi ý nghĩa nhãn. Không escape dữ liệu trước khi lưu chỉ để phục vụ một màn hình: cùng một giá trị có thể còn được xuất sang JSON, email hoặc tệp báo cáo. Hãy xử lý theo ngữ cảnh tại nơi xuất. [Cơ chế automatic HTML escaping](https://docs.djangoproject.com/en/5.2/ref/templates/language/#automatic-html-escaping).

### 2.3. Template là mã nguồn, context là dữ liệu

Tên và nội dung template trong ví dụ phải do nhóm phát triển quản lý, được review như mã nguồn. Người dùng chỉ cung cấp giá trị cho `context`, không cung cấp mã template hay đường dẫn template tùy ý. Hệ thống template Django không phải môi trường cách ly an toàn cho tác giả template không đáng tin. [Mô hình template của Django](https://docs.djangoproject.com/en/5.2/topics/templates/).

Khi kiểm tra một thay đổi giao diện, cần nhìn cả template, custom filter và helper Python. Việc đánh dấu chuỗi là “an toàn”, hoặc tắt autoescape, làm thay đổi hợp đồng hiển thị. Không dùng những lựa chọn này như cách sửa lỗi dấu câu hay làm cho dữ liệu nhập “hiện đẹp hơn”. Bài này chỉ sử dụng biến văn bản và cơ chế escape chuẩn.

### 2.4. HTML escaping không bao phủ mọi ngữ cảnh

| Nơi muốn hiển thị dữ liệu | Lựa chọn thiết kế trong bài |
|---|---|
| Nội dung văn bản trong phần tử HTML | Dùng biến template có autoescape |
| Trường nhập văn bản | Dùng Django Form để render widget chuẩn |
| Đích đến của form hoặc liên kết nội bộ | Dùng URL cố định hoặc URL do framework đảo ngược từ tên route |
| JavaScript, CSS hoặc cấu trúc HTML động | Không chèn chuỗi người dùng trực tiếp; cần thiết kế riêng phù hợp với ngữ cảnh |
| Nội dung có định dạng phong phú | Không nằm trong ví dụ văn bản thuần này; cần chính sách xử lý HTML riêng |

Không suy từ “đã HTML escape” ra “an toàn ở mọi nơi”. OWASP phân biệt rõ các ngữ cảnh HTML, thuộc tính, JavaScript, CSS và URL; mỗi ngữ cảnh có yêu cầu khác nhau. [Nguyên tắc output encoding theo ngữ cảnh](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html#output-encoding).

## 3. Giữ nguyên cơ chế CSRF của framework

### 3.1. Cookie không biểu đạt ý định thao tác

Trình duyệt quản lý và gửi cookie theo quy tắc của nó. Việc máy chủ nhận được cookie phiên chỉ giúp tìm phiên tương ứng, không đủ để kết luận thao tác đã đi qua luồng biểu mẫu mà ứng dụng dự kiến.

Với ứng dụng dùng cookie, ưu tiên cơ chế CSRF có sẵn trong framework. SameSite là lớp hỗ trợ, không phải lý do loại bỏ kiểm tra token ở phía máy chủ. CORS cũng không thay thế cơ chế CSRF của biểu mẫu. [Hướng dẫn phòng ngừa CSRF của OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).

### 3.2. Hợp đồng của một form nội bộ Django

Luồng bình thường gồm:

1. View render một template tin cậy bằng `render(request, ...)`.
2. Form nội bộ dùng phương thức POST và chứa `{% csrf_token %}` bên trong phần tử form.
3. Trình duyệt gửi form cùng các cookie phù hợp.
4. `CsrfViewMiddleware` kiểm tra yêu cầu trước khi view thay đổi trạng thái.
5. View xử lý form hợp lệ, kiểm tra quyền khi cần, rồi chuyển hướng tới trang kết quả.

Middleware còn có kiểm tra Origin và, trong điều kiện HTTPS tương ứng, Referer theo quy tắc của Django. Không tự thay cơ chế này bằng việc so sánh chuỗi token theo cách riêng. Khi kiểm tra CSRF thất bại, phản hồi mặc định là 403 và view được bảo vệ không tiếp tục xử lý thao tác. [Đặc tả cơ chế CSRF của Django](https://docs.djangoproject.com/en/5.2/ref/csrf/#how-it-works).

### 3.3. Middleware, token và phương thức HTTP đều cần đúng

Giữ `django.middleware.csrf.CsrfViewMiddleware` trong `MIDDLEWARE`. Đặt token trong form gửi về URL nội bộ và dùng tiện ích render của Django để cung cấp context cần thiết. Token không được đưa vào URL, nội dung log hoặc form gửi sang dịch vụ khác. [Cách dùng CSRF protection](https://docs.djangoproject.com/en/5.2/howto/csrf/).

GET chỉ nên đọc trạng thái ứng dụng. Việc lưu tùy chọn, gửi đơn hoặc cập nhật thông tin cần luồng thay đổi trạng thái được bảo vệ. POST không tự trở nên đáng tin chỉ vì đã đổi tên phương thức; middleware và xử lý form vẫn cần hoạt động.

Không gỡ middleware hoặc miễn kiểm tra một view để làm biến mất lỗi 403. Trước hết kiểm tra cấu hình, template, nguồn token và luồng trình duyệt hợp lệ. Các token do framework tạo có thể có biểu diễn thay đổi; kiểm thử nên dựa vào hành vi, không khóa cứng một giá trị token mẫu.

### 3.4. Origin, site và API dùng cookie

Origin được xác định bởi scheme, host và port. Khái niệm site mà SameSite sử dụng không đồng nhất với origin; khác origin chưa chắc là khác site. Vì vậy không dùng một kết luận về SameSite để suy ra toàn bộ chính sách truy cập giữa các ứng dụng. [Định nghĩa origin](https://developer.mozilla.org/en-US/docs/Web/Security/Defenses/Same-origin_policy#definition_of_an_origin).

Nếu sau này bổ sung frontend JavaScript gọi API bằng cookie phiên, hợp đồng CSRF vẫn cần được thiết kế và kiểm thử với cơ chế framework. Trả JSON hoặc đưa backend lên ASGI không tự bỏ nhu cầu đó. Bài này giữ phạm vi form HTML cùng origin, tránh trộn thêm mô hình xác thực khác vào cùng ví dụ.

## 4. Cấu hình cookie theo vai trò

### 4.1. Cookie phiên và cookie CSRF không giống nhau

Trong ví dụ:

- **Cookie phiên:** liên kết trình duyệt với trạng thái session do Django quản lý.
- **Cookie CSRF:** phục vụ cơ chế kiểm tra CSRF của Django khi dùng cấu hình lưu CSRF secret trong cookie mặc định.

Không đưa thông tin nhạy cảm không cần thiết vào cookie. Không ghi giá trị cookie phiên hoặc CSRF token vào log để chẩn đoán. Việc một cookie được ký không có nghĩa là nội dung của nó được mã hóa. Khi dùng session mặc định lưu phía máy chủ, cookie thường chỉ chứa khóa phiên; thay session backend là một quyết định cần rà soát riêng. [Tài liệu session Django](https://docs.djangoproject.com/en/5.2/topics/http/sessions/).

### 4.2. Ba thuộc tính chính và giới hạn của chúng

| Thuộc tính | Ý nghĩa | Không đảm nhiệm việc gì |
|---|---|---|
| `Secure` | Giới hạn gửi cookie qua kết nối an toàn theo quy tắc trình duyệt | Không xác thực người dùng, không mã hóa dữ liệu lưu tại máy khách |
| `HttpOnly` | Không cho JavaScript truy cập cookie qua API đọc cookie thông thường | Không ngăn trình duyệt gửi cookie trong yêu cầu phù hợp |
| `SameSite` | Điều khiển việc gửi cookie theo ngữ cảnh cùng site hoặc khác site | Không kiểm tra quyền nghiệp vụ hoặc nội dung form |

`Secure` và `HttpOnly` độc lập: cookie có thể cần cả hai. HTTPS vẫn là yêu cầu của triển khai, không phải điều được thay thế bằng một cờ cookie. [Cơ chế cookie và các thuộc tính Secure, HttpOnly](https://datatracker.ietf.org/doc/html/rfc6265#section-4.1.2).

Với SameSite:

- `Strict` hạn chế hơn nhưng có thể ảnh hưởng hành trình mở liên kết từ bên ngoài.
- `Lax` thường phù hợp điểm khởi đầu cho giao diện web thông thường; vẫn có một số ngữ cảnh điều hướng được gửi cookie.
- `None` cho phép sử dụng khác site và yêu cầu `Secure` trên các trình duyệt hiện đại. Chỉ chọn khi có nhu cầu tích hợp rõ ràng.

Chính sách cookie bên thứ ba của trình duyệt còn có thể hạn chế việc sử dụng cookie. Không coi `SameSite=None` là bảo đảm mọi tích hợp đều hoạt động. [Tài liệu Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie#samesitesamesite-value).

### 4.3. Domain, Path và thời hạn

Không khai báo `Domain` khi không cần chia sẻ cookie cho nhiều host. `Path` giới hạn đường dẫn gửi nhưng không nên được coi là ranh giới phân quyền giữa các ứng dụng. Thời hạn cookie cũng không thay thế chính sách hết hạn, đăng xuất và thu hồi phiên ở máy chủ. [Phạm vi và vòng đời cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies).

Với ví dụ một ứng dụng trên một host, dùng cookie host-only và `Path=/`. Việc mở rộng sang nhiều subdomain phải là quyết định kiến trúc, không phải thay đổi tiện tay để xử lý một lỗi đăng nhập.

### 4.4. Cấu hình dành cho giao diện form phía máy chủ

Đoạn sau là **phần bổ sung vào settings triển khai HTTPS**, không phải toàn bộ cấu hình dự án:

```python
# settings triển khai HTTPS
SESSION_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_DOMAIN = None
SESSION_COOKIE_PATH = "/"

CSRF_COOKIE_SECURE = True
CSRF_COOKIE_HTTPONLY = True
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_DOMAIN = None
CSRF_COOKIE_PATH = "/"

# Form của ví dụ gửi về chính origin của ứng dụng.
CSRF_TRUSTED_ORIGINS = []
```

`CSRF_COOKIE_HTTPONLY=True` ở đây phù hợp vì form lấy token từ HTML do máy chủ render, không đọc cookie bằng JavaScript. Đây là lựa chọn theo kiến trúc, không phải khẳng định cấu hình mặc định `False` của Django luôn thiếu an toàn. Nếu thêm JavaScript, nguồn token phải phù hợp với lựa chọn này; không tắt bảo vệ CSRF. Django cũng hỗ trợ lưu CSRF secret trong session qua một cấu hình riêng, nhưng bài này không đổi mô hình mặc định. [Các settings CSRF và session cookie](https://docs.djangoproject.com/en/5.2/ref/settings/#csrf-cookie-httponly).

Không dùng cấu hình phát triển HTTP cục bộ làm cấu hình production. Nếu có reverse proxy kết thúc TLS, cần xác nhận ứng dụng nhận biết đúng kết nối an toàn theo tài liệu triển khai; không tin tùy ý mọi header chuyển tiếp. WSGI/ASGI server, proxy và Django phải nhất quán về host công khai và HTTPS.

## 5. Ví dụ hoàn chỉnh: lưu nhãn giao diện trong session

### 5.1. Bối cảnh và giới hạn

Ta tạo một màn hình nhỏ cho phép khách truy cập lưu nhãn giao diện của chính phiên đang dùng. Dữ liệu duy nhất là văn bản tối đa 80 ký tự. Không có tài khoản, thông tin cá nhân hay tích hợp dịch vụ ngoài. Đầu vào mẫu là `Lan & Minh, "bản nháp"`; đầu ra cần đạt là session giữ nguyên văn bản đó, POST trả chuyển hướng 302 và trang GET sau đó hiển thị nhãn cùng dấu câu bình thường.

Ví dụ giả định đã có dự án Django 5.2 tiêu chuẩn với:

- `django.contrib.sessions`, middleware session và các ứng dụng mặc định cần thiết.
- Django Template Language với `APP_DIRS=True`, không thay đổi autoescape mặc định.
- Cơ sở dữ liệu thử nghiệm riêng; session backend mặc định đã có bảng qua migration.
- App tên `demo_security` trong `INSTALLED_APPS`.
- Cấu hình cookie ở phần trước được nạp khi chạy bộ kiểm thử hợp đồng bảo mật.

Không thay toàn bộ `MIDDLEWARE` của dự án chỉ để thêm ví dụ. Với bộ middleware mặc định, giữ thứ tự sau; nếu dự án có middleware khác, cần giữ các ràng buộc thứ tự của chúng:

```python
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
```

Các middleware có thứ tự thực thi; session phải có trước middleware cần dùng session. Bộ kiểm thử bên dưới sẽ xác nhận sự hiện diện của middleware CSRF, không chỉ xác nhận trang có một input ẩn. [Tham chiếu middleware Django](https://docs.djangoproject.com/en/5.2/ref/middleware/).

### 5.2. Form và view

```python
# demo_security/forms.py
from django import forms


class LabelForm(forms.Form):
    label = forms.CharField(label="Nhãn giao diện", max_length=80)
```

```python
# demo_security/views.py
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from .forms import LabelForm


@require_http_methods(["GET", "POST"])
def preferences(request):
    current_label = request.session.get("display_label", "Chưa đặt nhãn")

    if request.method == "POST":
        form = LabelForm(request.POST)
        if form.is_valid():
            request.session["display_label"] = form.cleaned_data["label"]
            return redirect("demo_security:preferences")
    else:
        form = LabelForm(initial={"label": current_label})

    return render(
        request,
        "demo_security/preferences.html",
        {"form": form, "current_label": current_label},
    )
```

Form chịu trách nhiệm chuẩn hóa và kiểm tra trường dữ liệu. Chỉ dùng `cleaned_data` sau `is_valid()`. Khi lỗi nhập liệu, form bound được render lại để người dùng sửa; khi thành công, chuyển hướng giúp tránh gửi lại form do tải lại trang. [Xử lý biểu mẫu Django](https://docs.djangoproject.com/en/5.2/topics/forms/).

Lưu ý giới hạn nghiệp vụ: đây chỉ là tùy chọn của phiên hiện tại. Nếu chuyển thành cập nhật hồ sơ người dùng trong cơ sở dữ liệu, phải bổ sung xác thực và phân quyền đối với bản ghi; giữ nguyên CSRF không tự cung cấp hai lớp đó.

### 5.3. URL và template tin cậy

```python
# demo_security/urls.py
from django.urls import path

from . import views

app_name = "demo_security"
urlpatterns = [
    path("", views.preferences, name="preferences"),
]
```

Thêm một route vào `urlpatterns` hiện có của dự án:

```python
# Trong module urls.py của dự án
from django.urls import include, path

# Đặt sau khai báo urlpatterns hiện có để giữ các route khác.
urlpatterns += [
    path("preferences/", include("demo_security.urls")),
]
```

Đoạn ghép trên giả định `urlpatterns` của dự án đã được khai báo; chỉ thêm route một lần, không thay danh sách có sẵn. Kết quả phải có URL nội bộ `/preferences/` với tên `demo_security:preferences`.

```html
<!-- demo_security/templates/demo_security/preferences.html -->
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Tùy chọn giao diện</title>
</head>
<body>
  <h1>Tùy chọn giao diện</h1>
  <p>Nhãn hiện tại: {{ current_label }}</p>

  <form method="post" action="{% url 'demo_security:preferences' %}">
    {% csrf_token %}
    {{ form.as_p }}
    <button type="submit">Lưu nhãn</button>
  </form>
</body>
</html>
```

Các quyết định bảo mật ở đây có thể nhìn thấy trực tiếp:

- Tên template là hằng trong view; URL đích do Django tạo từ tên route, nên người nhập không quyết định mã template hoặc đích gửi form.
- `current_label` chỉ đi vào vị trí văn bản HTML có autoescape, giữ dấu câu có nghĩa với người dùng mà không đổi vai trò của dữ liệu.
- Widget form do Django render để tránh tự ghép thuộc tính từ chuỗi nhập và giữ lỗi validation gắn với đúng trường.
- Token nằm trong form POST nội bộ, nhờ đó luồng dùng đúng cơ chế CSRF của framework mà không cần thuật toán riêng.
- GET không cập nhật nhãn; POST hợp lệ mới ghi vào session rồi chuyển hướng, tránh ghi trạng thái khi chỉ đọc trang và tránh gửi lại form khi tải lại kết quả.

**Nhánh biên:** Khi người dùng nhập nhãn rỗng hoặc dài hơn 80 ký tự trong form hợp lệ, `is_valid()` không đạt. View trả trang 200 với lỗi của form, không chuyển hướng và không thay `display_label` đã lưu; đây là lỗi dữ liệu nghiệp vụ, không phải lỗi CSRF 403. Bộ kiểm thử ở phần tiếp theo cung cấp bằng chứng đầu-cuối cho nhánh thành công; bài thực hành bổ sung kiểm tra giới hạn nhập liệu.

## 6. Kiểm thử hợp đồng bằng dữ liệu vô hại

### 6.1. Kiểm tra điều gì?

Mục tiêu là giữ các bất biến bảo vệ khi ứng dụng được sửa đổi, không mô phỏng hoạt động tấn công. Dữ liệu thử chỉ gồm nhãn thông thường và dấu câu. Không cần trình duyệt thật, máy chủ đang chạy hay tài khoản thật cho bộ kiểm thử này.

| Hợp đồng | Bằng chứng mong đợi |
|---|---|
| Autoescape còn hoạt động | Văn bản có `&` và dấu nháy được biểu diễn đúng trong HTML |
| Middleware CSRF được cài đặt | Tên middleware có mặt trong settings đã nạp |
| Form cung cấp token | HTML từ GET có trường token không rỗng |
| Luồng hợp lệ được chấp nhận | GET form, POST cùng token, rồi GET kết quả thành công |
| Cookie được phát hành đúng | Cờ bảo vệ, SameSite, domain và path đúng chính sách |
| GET không ghi nhãn | Sau GET, session chưa có `display_label` |

Django test client mặc định nới lỏng việc kiểm tra CSRF. Vì thế, kiểm thử luồng này phải dùng `Client(enforce_csrf_checks=True)`. Test client gọi ứng dụng trong tiến trình kiểm thử, không truy cập một website bên ngoài. Nó cũng không thay thế kiểm thử hành vi cookie trong trình duyệt thật. [Django testing tools](https://docs.djangoproject.com/en/5.2/topics/testing/tools/#the-test-client).

### 6.2. Bộ kiểm thử mẫu

Tệp dưới đây giả định các settings cookie đã được nạp như phần 4. Không dùng `override_settings` để ép những cờ mà kiểm thử đang cần xác nhận; làm vậy sẽ che khuất thay đổi sai trong cấu hình thực tế.

```python
# demo_security/tests.py
from html.parser import HTMLParser

from django.conf import settings
from django.template import Context, Engine
from django.test import Client, TestCase
from django.urls import reverse


class CSRFInputParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.token = None

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "input" and attributes.get("name") == "csrfmiddlewaretoken":
            self.token = attributes.get("value")


class PreferencesSecurityTests(TestCase):
    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.url = reverse("demo_security:preferences")

    def open_form(self):
        response = self.client.get(self.url, secure=True)
        self.assertEqual(response.status_code, 200)
        parser = CSRFInputParser()
        parser.feed(response.content.decode(response.charset))
        self.assertTrue(parser.token)
        return response, parser.token

    def assert_cookie_policy(self, cookie):
        self.assertTrue(cookie["secure"])
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["samesite"], "Lax")
        self.assertEqual(cookie["domain"], "")
        self.assertEqual(cookie["path"], "/")

    def test_plain_text_has_expected_html_representation(self):
        # Nguồn template là hằng tin cậy, context chỉ có văn bản thông thường.
        template = Engine(autoescape=True).from_string("<p>{{ label }}</p>")
        rendered = template.render(Context({"label": 'Lan & Minh, "bản nháp"'}))
        self.assertEqual(
            rendered,
            "<p>Lan &amp; Minh, &quot;bản nháp&quot;</p>",
        )

    def test_csrf_middleware_is_configured(self):
        self.assertIn(
            "django.middleware.csrf.CsrfViewMiddleware",
            settings.MIDDLEWARE,
        )

    def test_get_only_reads_preferences(self):
        self.open_form()
        self.assertNotIn("display_label", self.client.session)

    def test_legitimate_form_flow_and_cookie_contract(self):
        page, token = self.open_form()
        self.assert_cookie_policy(page.cookies[settings.CSRF_COOKIE_NAME])

        result = self.client.post(
            self.url,
            {"label": 'Lan & Minh, "bản nháp"', "csrfmiddlewaretoken": token},
            secure=True,
            headers={"Origin": "https://testserver"},
        )
        self.assertRedirects(result, self.url, fetch_redirect_response=False)
        self.assert_cookie_policy(result.cookies[settings.SESSION_COOKIE_NAME])
        self.assertEqual(
            self.client.session["display_label"],
            'Lan & Minh, "bản nháp"',
        )

        final_page = self.client.get(self.url, secure=True)
        self.assertContains(
            final_page,
            "Nhãn hiện tại: Lan &amp; Minh, &quot;bản nháp&quot;",
        )
```

`testserver` là host của test client, không phải địa chỉ triển khai. Header Origin trong fixture chỉ mô tả lần gửi form HTTPS hợp lệ cùng origin đó. Không có yêu cầu khác site hoặc dịch vụ ngoài trong bộ kiểm thử.

Kiểm thử template riêng xác nhận cách escape văn bản ở mức nhỏ. Kiểm thử trang cuối đi qua template thật của app và xác nhận hợp đồng đó còn được giữ trong luồng tích hợp. Giá trị lưu trong session vẫn là văn bản gốc, không phải chuỗi HTML đã escape.

Các kiểm thử cookie đọc thuộc tính của cookie trên response. Chúng không chứng minh trình duyệt sẽ lưu và gửi cookie đúng trong mọi tổ hợp proxy, domain, HTTPS và chính sách trình duyệt. Cần kiểm tra luồng hợp lệ trên môi trường thử nghiệm HTTPS do nhóm quản lý trước khi phát hành.

## 7. Đưa các bảo vệ vào quy trình phát hành

### 7.1. Kiểm tra cấu hình đã thực sự được nạp

Bảo vệ trong mã nguồn có thể không có hiệu lực nếu tiến trình WSGI/ASGI nạp nhầm settings. Khi đóng gói và phát hành, kiểm tra module settings, danh sách middleware, backend template và chính sách cookie của chính artifact sẽ chạy.

Dùng kiểm tra triển khai tiêu chuẩn của Django với settings production, tách khỏi việc khởi động máy chủ phục vụ người dùng. Không bỏ qua hàng loạt cảnh báo chỉ để pipeline chuyển xanh. Đồng thời kiểm tra `DEBUG=False`, HTTPS, host được phép và quản lý secret theo môi trường; không đưa secret thật vào bài kiểm thử hoặc ảnh chụp chẩn đoán. [Deployment checklist của Django](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/).

Django có cảnh báo kiểm tra triển khai cho trường hợp thiếu CSRF middleware. Đó là tín hiệu về cấu hình, không phải bằng chứng rằng tất cả form và quyền nghiệp vụ đã được kiểm thử. [System check framework](https://docs.djangoproject.com/en/5.2/ref/checks/#security).

Khi cần log, chỉ ghi loại lỗi, mã trạng thái, route và mã tương quan không nhạy cảm. Không ghi nguyên request body, header Cookie hay token. Nếu thay đổi liên quan proxy hoặc domain, kiểm tra lại một vòng form bình thường và thuộc tính cookie, không hạ bảo vệ để giữ tương thích tạm thời.

### 7.2. Những bất biến cần giữ khi bảo trì

- Template do nhóm phát triển quản lý; nội dung nhập đi qua context dưới dạng văn bản.
- Autoescape còn bật ở các trang HTML; không coi validation là output encoding.
- Form nội bộ có token và được CSRF middleware bảo vệ.
- Thao tác thay đổi trạng thái không được chuyển sang GET.
- Cookie có chính sách rõ ràng theo vai trò; phiên sản xuất được phục vụ qua HTTPS.
- Kiểm thử luồng hợp lệ chạy cùng kiểm thử cấu hình, không thay thế lẫn nhau.

Kết luận thực hành là giữ đúng trách nhiệm của từng lớp: template xử lý biểu diễn HTML, middleware xử lý hợp đồng CSRF, thuộc tính cookie giới hạn hành vi cookie, còn view vẫn chịu trách nhiệm về dữ liệu và quyền nghiệp vụ. Sự nhất quán giữa các lớp này mới là điều cần duy trì khi ứng dụng Python được mở rộng và phát hành.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dấu câu hiển thị thành chuỗi entity | Escape trước khi lưu rồi render lại gây biểu diễn hai lần | Giữ văn bản gốc trong session; chỉ escape ở điểm xuất HTML và đối chiếu nhãn mẫu |
| Nhãn trên trang cuối không được escape | Helper hoặc custom filter thay đổi hợp đồng autoescape, khiến dữ liệu không còn được bảo vệ đúng ngữ cảnh | Khôi phục biến template chuẩn ở vị trí văn bản; kiểm tra cả template thật và helper liên quan |
| Form sử dụng bình thường nhận 403 | Thiếu token hoặc cookie, hay nhận biết HTTPS/origin công khai không nhất quán, làm middleware từ chối luồng hợp lệ | Kiểm tra token trong form, middleware và cấu hình HTTPS theo từng lớp; giữ nguyên bảo vệ CSRF |
| Session không được duy trì | Host, path, thời hạn, HTTPS hoặc backend session không khớp; nhãn cũ mất ở lần đọc sau | Đối chiếu thuộc tính cookie trên response với chính sách và xác nhận backend session hoạt động |
| Kiểm thử đạt nhưng trình duyệt không lưu cookie | Test client không thực thi đầy đủ chính sách cookie của trình duyệt, nên kết quả chưa bao phủ triển khai | Giữ kiểm thử response và kiểm tra thêm luồng form hợp lệ trên môi trường HTTPS do nhóm quản lý |

## Bài thực hành

Chỉ dùng dự án cục bộ, dữ liệu văn bản thông thường và luồng form hợp lệ cùng origin; không dùng tài khoản hay cookie thật. Mỗi bài có thể làm độc lập với trạng thái session mới.

1. **Biểu diễn văn bản:** Cho nhãn `Tổ 2 & Tổ 3, "ca sáng"` và template tin cậy `<p>{{ label }}</p>`. Viết giá trị cần lưu trong session, HTML dự kiến và một assertion so sánh HTML trong kiểm thử autoescape. Không escape trước khi lưu.
2. **Giới hạn dữ liệu:** Với trường `label` có `max_length=80` trong `LabelForm` như ví dụ, xét hai nhãn chỉ gồm ký tự `A`: nhãn thứ nhất có 80 ký tự, nhãn thứ hai có 81 ký tự. Session ban đầu có `display_label="Nhãn cũ"`. Lập bảng kết quả `is_valid()`, phản hồi và session cho từng lần gửi form có token hợp lệ cùng origin; giải thích vì sao nhánh lỗi không được ghi nhãn mới.
3. **Hợp đồng cấu hình:** Cho settings đã nạp ở phần 4 và danh sách middleware ở phần 5. Viết kiểm thử xác nhận sự hiện diện và thứ tự `SessionMiddleware` trước `CsrfViewMiddleware`, cùng hai nhóm cờ cookie Secure, HttpOnly, SameSite. Đầu ra là assertion đọc settings thực, không dùng `override_settings` để ép các giá trị cần kiểm tra.
4. **Nghiệm thu luồng hợp lệ:** Cho app `demo_security` và bộ kiểm thử phần 6, hoàn thiện route dự án rồi chạy test runner của Django với settings thử nghiệm riêng có chính sách cookie phần 4. Nộp biên bản ghi module settings, kết quả test, bằng chứng GET–POST–GET và điều còn cần kiểm tra trên HTTPS trước phát hành; không ghi giá trị token/cookie. Thêm giải thích ngắn vì sao cookie phiên HttpOnly không mâu thuẫn với token trong trường ẩn của form.

<details>
<summary>Đáp án gợi ý bài thực hành</summary>

1. Session giữ `Tổ 2 & Tổ 3, "ca sáng"`; HTML là `<p>Tổ 2 &amp; Tổ 3, &quot;ca sáng&quot;</p>`. Assertion có thể thay nhãn và chuỗi mong đợi trong kiểm thử template ở phần 6.2 bằng hai giá trị trên; so sánh chuỗi HTML đã render, không so với văn bản trong session. Chỉ điểm xuất HTML cần biểu diễn entity, nên dữ liệu gốc vẫn dùng lại được ở ngữ cảnh khác.
2. Mỗi ca bắt đầu từ `Nhãn cũ`: 80 ký tự cho `is_valid()=True`, POST trả 302 và session lưu 80 ký tự `A`; 81 ký tự cho `is_valid()=False`, trang trả 200 có lỗi trường và session vẫn là `Nhãn cũ`. View chỉ ghi sau validation, nên lỗi độ dài không làm mất trạng thái trước đó. Cả hai ca đều dùng form nội bộ hợp lệ, không phải kiểm tra cách từ chối CSRF.
3. Ví dụ phương thức kiểm thử bổ sung vào một lớp `TestCase` đã import `settings`:

```python
def test_loaded_settings_contract(self):
    session = "django.contrib.sessions.middleware.SessionMiddleware"
    csrf = "django.middleware.csrf.CsrfViewMiddleware"
    self.assertIn(session, settings.MIDDLEWARE)
    self.assertIn(csrf, settings.MIDDLEWARE)
    self.assertLess(
        settings.MIDDLEWARE.index(session),
        settings.MIDDLEWARE.index(csrf),
    )
    for prefix in ("SESSION", "CSRF"):
        self.assertIs(getattr(settings, f"{prefix}_COOKIE_SECURE"), True)
        self.assertIs(getattr(settings, f"{prefix}_COOKIE_HTTPONLY"), True)
        self.assertEqual(getattr(settings, f"{prefix}_COOKIE_SAMESITE"), "Lax")
```

   Kiểm tra sự hiện diện trước giúp lỗi thiếu middleware rõ ràng hơn lỗi lấy chỉ số. Đọc settings đã nạp giúp phát hiện cấu hình lệch, thay vì chỉ xác nhận giá trị bị ép trong fixture.
4. Route cần nối `/preferences/` với `demo_security.urls` như phần 5.3; test runner nhận nhãn app `demo_security` và module settings thử nghiệm đã chọn. Biên bản đạt phải có kết quả thực khi chạy, GET 200 có form/token, POST hợp lệ 302, GET kết quả 200 có nhãn đúng và cookie response đúng chính sách. Một mã 200 đơn lẻ không chứng minh toàn bộ hợp đồng. Chưa chạy thì ghi “chưa kiểm chứng”, không tự điền kết quả đạt; test client chưa xác nhận hành vi cookie của trình duyệt/proxy. HttpOnly giới hạn API đọc cookie, không che HTML; token trong form là thành phần hợp lệ của cơ chế CSRF và có vai trò khác cookie phiên.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao validation thành công không thay thế escaping tại điểm xuất HTML?
2. Dữ liệu đã lưu trong cơ sở dữ liệu có được xem là template tin cậy không? Vì sao?
3. Một yêu cầu có cookie phiên và CSRF token hợp lệ đã đủ quyền sửa hồ sơ bất kỳ chưa?
4. `SameSite=Lax` hoặc cấu hình CORS có thể thay middleware CSRF của form không? Vì sao?
5. Nếu đổi máy chủ ứng dụng từ WSGI sang ASGI nhưng giữ xác thực bằng cookie, trách nhiệm bảo vệ CSRF có thay đổi không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Validation kiểm tra kiểu và quy tắc nghiệp vụ; escaping kiểm soát biểu diễn ở ngữ cảnh đầu ra. Nhãn hợp lệ có dấu `&` vẫn cần biểu diễn đúng khi xuất HTML.
2. Không. Nơi lưu không quyết định vai trò tin cậy: giá trị từ cơ sở dữ liệu vẫn là context văn bản, còn template phải do nhóm phát triển quản lý như mã nguồn.
3. Chưa. Cookie xác định phiên và CSRF bảo vệ hợp đồng yêu cầu; view vẫn phải xác thực và kiểm tra quyền đối với đúng bản ghi theo nghiệp vụ.
4. Không. SameSite giới hạn một số trường hợp gửi cookie, còn CORS điều khiển truy cập giữa origin theo cơ chế riêng; cả hai không thực hiện hợp đồng token của form Django.
5. Không tự thay đổi. Giao thức máy chủ không làm cookie ngừng được trình duyệt tự động gửi; ứng dụng vẫn cần middleware, token và chính sách cookie nhất quán.

</details>

## Checklist trước khi xuất bản

- [ ] Xác nhận template được chọn từ mã nguồn tin cậy, không từ nội dung hoặc đường dẫn do người dùng quyết định.
- [ ] Đối chiếu nhãn có dấu `&` và dấu nháy: session giữ văn bản gốc, HTML có biểu diễn escape mong đợi.
- [ ] Xác nhận dữ liệu chỉ đi vào ngữ cảnh văn bản hoặc widget chuẩn trong ví dụ, không ghép vào mã phía trình duyệt.
- [ ] Kiểm tra settings thực có SessionMiddleware và CsrfViewMiddleware theo thứ tự dự kiến của dự án.
- [ ] Xác nhận form POST nội bộ có token do framework tạo và route đích do Django đảo ngược.
- [ ] Kiểm tra GET không ghi `display_label`, còn POST hợp lệ thực hiện chuyển hướng rồi hiển thị kết quả.
- [ ] Đối chiếu nhánh nhãn rỗng hoặc quá 80 ký tự: có lỗi form và session cũ không đổi.
- [ ] Kiểm tra cả hai cookie theo chính sách Secure, HttpOnly, SameSite, host-only và Path đã chọn.
- [ ] Chạy kiểm thử với CSRF checks bật và settings thực cần kiểm chứng; không ghi token/cookie vào log hoặc biên bản.
- [ ] Xác nhận artifact WSGI/ASGI nạp đúng settings; rà soát kiểm tra triển khai và luồng hợp lệ trên HTTPS do nhóm quản lý trước phát hành.

## Tài liệu tham khảo

- [Django 5.2: Automatic HTML escaping](https://docs.djangoproject.com/en/5.2/ref/templates/language/#automatic-html-escaping): Tra cách template biểu diễn ký tự HTML và giới hạn của autoescape.
- [Django 5.2: How to use CSRF protection](https://docs.djangoproject.com/en/5.2/howto/csrf/): Tra middleware, token trong form nội bộ và context khi render.
- [Django 5.2: Settings](https://docs.djangoproject.com/en/5.2/ref/settings/): Tra nhóm `SESSION_COOKIE_*`, `CSRF_COOKIE_*` và lựa chọn HttpOnly theo kiến trúc.
- [Django 5.2: The test client](https://docs.djangoproject.com/en/5.2/topics/testing/tools/#the-test-client): Tra `enforce_csrf_checks`, HTTPS trong test client và giới hạn so với trình duyệt thật.
