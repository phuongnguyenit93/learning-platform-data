# Ghép Django ORM, Form, ModelForm và admin với người dùng, session cùng quyền sở hữu tài nguyên

> **Trọng tâm bài học:** Ghép ORM, biểu mẫu, phiên đăng nhập và admin thành một luồng quản lý dữ liệu có phạm vi sở hữu nhất quán. **Nguyên tắc cốt lõi:** Server phải xác định cả người thực hiện, tập đối tượng được phép truy cập và các trường được phép ghi; đăng nhập, dữ liệu hợp lệ hay nút bị ẩn đều không thay thế ba quyết định này.

## Mục tiêu học tập

- Phân biệt trách nhiệm của authentication, session, ORM, Form, ModelForm, CSRF và admin trong một yêu cầu ghi dữ liệu.
- Thiết kế quan hệ `Project`–`Task` với một nguồn sự thật về chủ sở hữu và chính sách xóa rõ ràng.
- Xây dựng selector và ModelForm giới hạn đồng thời đối tượng đích lẫn quan hệ được chọn theo người dùng.
- Kết nối các luồng tạo, đọc, sửa, xóa với đăng nhập, CSRF và chính sách admin riêng.
- Kiểm chứng luồng hợp lệ và các trường hợp biên bằng fixture giả, không dùng dữ liệu thật hay hệ thống bên ngoài.

Django phù hợp với nhiều ứng dụng Python có dữ liệu quan hệ, biểu mẫu nhập liệu, tài khoản và giao diện quản trị nội bộ. Giá trị của framework nằm ở cách các thành phần này phối hợp: ORM mô tả và truy vấn dữ liệu, Form kiểm tra đầu vào, ModelForm nối biểu mẫu với model, session duy trì phiên đăng nhập, còn admin cung cấp một giao diện vận hành trên các model đã đăng ký.

Tuy nhiên, một người đã đăng nhập không đương nhiên được thao tác với mọi bản ghi. Django có thể biết người gửi yêu cầu là ai và dữ liệu có đúng định dạng hay không, nhưng ứng dụng vẫn phải quyết định người đó được đọc, tạo, sửa hoặc xóa tài nguyên nào.

Bài học xây dựng một ứng dụng quản lý công việc nhỏ để làm rõ ranh giới ấy. Các ví dụ chỉ dùng dữ liệu giả trong cơ sở dữ liệu kiểm thử, tập trung vào thiết kế phòng vệ và kiểm tra chính sách sở hữu. Không cần dữ liệu thật hay thao tác trên hệ thống bên ngoài.

## 1. Một luồng xử lý, nhiều trách nhiệm khác nhau

Giả sử một yêu cầu từ trình duyệt muốn cập nhật công việc:

```mermaid
flowchart TD
    C["Cookie phiên"] --> S["SessionMiddleware tải trạng thái phiên"]
    S --> A["AuthenticationMiddleware gắn request.user"]
    A --> L{"Đã đăng nhập?"}
    L -->|Không| LOGIN["Chuyển tới trang đăng nhập"]
    L -->|Có| Q["Lấy đối tượng trong QuerySet cá nhân"]
    Q -->|Không tìm thấy| NOTFOUND["Trả trang không tìm thấy"]
    Q -->|Tìm thấy| F["ModelForm kiểm tra trường và quan hệ được chọn"]
    F --> V{"Biểu mẫu hợp lệ?"}
    V -->|Không| E["Render lại form đã bind cùng lỗi"]
    V -->|Có| W["ORM ghi thay đổi"]
    W --> R["Chuyển hướng tới danh sách cá nhân"]
```

Sơ đồ mô tả nhánh cập nhật khi middleware và cơ chế CSRF được cấu hình đúng. Kiểm tra phương thức HTTP và CSRF vẫn là điều kiện của yêu cầu ghi, không bị thay thế bởi bước xác thực form.

Các lớp không thay thế cho nhau:

| Thành phần | Trách nhiệm chính | Không tự bảo đảm |
|---|---|---|
| Authentication | Xác định danh tính người dùng | Quyền trên từng bản ghi |
| Session | Duy trì trạng thái giữa các yêu cầu | Một mã tài nguyên lưu trong session còn hợp lệ về quyền |
| Form | Chuẩn hóa, kiểm tra đầu vào | Người dùng có quyền cập nhật đối tượng đích |
| ModelForm | Ánh xạ các trường được phép sang model | Tự chọn đúng chủ sở hữu hoặc tự lọc mọi quan hệ |
| ORM | Đọc, ghi dữ liệu theo truy vấn | Tự thêm điều kiện sở hữu vào truy vấn |
| Admin | Giao diện quản trị và tích hợp quyền model | Tự cô lập dữ liệu theo người sở hữu |
| CSRF protection | Bảo vệ yêu cầu thay đổi trạng thái dựa trên cookie trước giả mạo liên trang | Kiểm tra quyền sở hữu tài nguyên |

Phải kiểm tra cả danh tính, quyền theo thao tác và phạm vi đối tượng. Một biểu mẫu hợp lệ về dữ liệu vẫn có thể nằm ngoài phạm vi nghiệp vụ cho phép.

## 2. Chốt chính sách sở hữu trước khi thiết kế biểu mẫu

Ví dụ dùng app tên `work`, với hai loại dữ liệu:

- `Project`: dự án có một chủ sở hữu là tài khoản người dùng.
- `Task`: công việc thuộc một dự án; quyền sở hữu được suy ra từ chủ của dự án.

Chính sách cho giao diện người dùng:

1. Người chưa đăng nhập phải đăng nhập trước khi dùng các trang quản lý công việc.
2. Người dùng chỉ thấy dự án của mình và công việc trong các dự án ấy.
3. Khi tạo dự án, server gán chủ sở hữu từ `request.user`.
4. Khi tạo hoặc sửa công việc, chỉ được chọn dự án do chính người dùng sở hữu.
5. Không có chức năng chuyển chủ dự án trong bài học này.
6. Tài khoản có `is_superuser=True` vẫn tuân theo phạm vi cá nhân khi dùng giao diện người dùng. Quyền vận hành rộng hơn, nếu có, nằm trong admin và được nêu riêng.

Lựa chọn thứ sáu là chính sách của ứng dụng minh họa, không phải mặc định bắt buộc của Django. Việc tách giao diện cá nhân khỏi giao diện vận hành giúp tránh một điều kiện bỏ qua quyền âm thầm xuất hiện ở khắp nơi.

Quyền sở hữu của `Task` chỉ có một nguồn sự thật là `task.project.owner`. Không thêm `Task.owner` nếu chưa có nhu cầu độc lập: hai trường chủ sở hữu có thể lệch nhau và làm truy vấn phân quyền khó hiểu. Đổi lại, mọi chính sách chuyển chủ `Project` trong tương lai sẽ ảnh hưởng đến tất cả công việc bên trong.

### Model và tính toàn vẹn quan hệ

```python
# work/models.py
from django.conf import settings
from django.db import models


class Project(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="work_projects",
    )
    name = models.CharField(max_length=120)

    def __str__(self):
        return self.name


class Task(models.Model):
    project = models.ForeignKey(
        Project,
        on_delete=models.PROTECT,
        related_name="tasks",
    )
    title = models.CharField(max_length=200)
    done = models.BooleanField(default=False)

    def __str__(self):
        return self.title
```

`settings.AUTH_USER_MODEL` giữ quan hệ tương thích với user model mà dự án đã chọn. Mã cần lấy lớp user khi chạy, chẳng hạn mã kiểm thử, dùng `get_user_model()` thay vì nhập trực tiếp lớp `User` mặc định.

`PROTECT` ở đây thể hiện quyết định nghiệp vụ: không xóa tài khoản còn sở hữu dự án, và không xóa dự án còn có công việc. Nếu sản phẩm cần xóa dây chuyền hoặc lưu trữ mềm, phải thiết kế riêng vòng đời và khả năng khôi phục. Không chọn `CASCADE` chỉ để một nút xóa chạy thuận tiện hơn.

Khóa ngoại bảo đảm công việc trỏ tới một dự án tồn tại. Nó không bảo đảm người đang gửi yêu cầu là chủ dự án. Migration tạo cấu trúc cơ sở dữ liệu; chính sách truy cập vẫn thuộc mã ứng dụng.

## 3. Đưa phạm vi đọc thành một điểm dùng chung

Một hàm truy vấn nhỏ giúp tránh việc mỗi view tự viết một điều kiện khác nhau:

```python
# work/selectors.py
from .models import Project, Task


def projects_for(user):
    if not user.is_authenticated:
        return Project.objects.none()
    return Project.objects.filter(owner=user)


def tasks_for(user):
    if not user.is_authenticated:
        return Task.objects.none()
    return Task.objects.filter(project__owner=user)
```

Đây là các hàm xây dựng `QuerySet`, chưa nhất thiết truy vấn cơ sở dữ liệu ngay tại thời điểm gọi. View có thể tiếp tục lọc, sắp xếp hoặc phân trang trên tập đã giới hạn.

Ví dụ, khi trang danh sách cần tên dự án:

```python
tasks = (
    tasks_for(request.user)
    .select_related("project")
    .order_by("pk")
)
```

`select_related()` tránh truy vấn thêm cho từng dòng khi đọc `task.project.name`. Nó là tối ưu truy cập dữ liệu, không thay cho điều kiện `project__owner`.

Khi cần một đối tượng cụ thể, tìm đối tượng bên trong tập được phép:

```python
task = get_object_or_404(tasks_for(request.user), pk=task_id)
```

Với chính sách này, cả trường hợp không tồn tại lẫn không thuộc phạm vi người dùng đều dẫn tới trang không tìm thấy. Có ứng dụng cần phản hồi từ chối quyền riêng để hỗ trợ nghiệp vụ, nhưng phải chọn nhất quán và cân nhắc thông tin nào được tiết lộ. Dù phản hồi nào, điều kiện truy vấn và kiểm tra quyền vẫn phải thực thi trên server.

Không coi việc ẩn nút sửa, dùng một mã định danh khó đoán hay giới hạn đường dẫn điều hướng là một lớp phân quyền. Chúng không làm thay đổi tập dữ liệu mà server cho phép truy cập.

## 4. Form và ModelForm giải quyết hai loại đầu vào

### Form cho đầu vào không ghi thẳng thành một model

Bộ lọc trạng thái là ví dụ phù hợp cho `forms.Form`:

```python
# work/forms.py
from django import forms

from .models import Project, Task
from .selectors import projects_for


class TaskFilterForm(forms.Form):
    state = forms.ChoiceField(
        required=False,
        choices=(
            ("", "Tất cả"),
            ("open", "Chưa hoàn thành"),
            ("done", "Đã hoàn thành"),
        ),
    )
```

Dùng `cleaned_data` sau khi `is_valid()` thành công. Đừng biến một chuỗi do trình duyệt gửi lên thành điều kiện ORM tùy ý. Một bộ lọc chỉ nên điều khiển các nhánh đã được ứng dụng định nghĩa, và phải được áp dụng sau phạm vi sở hữu.

### ModelForm với danh sách trường được phép ghi

Cùng tệp `work/forms.py`, thêm:

```python
class ProjectForm(forms.ModelForm):
    class Meta:
        model = Project
        fields = ("name",)


class TaskForm(forms.ModelForm):
    class Meta:
        model = Task
        fields = ("project", "title", "done")

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["project"].queryset = (
            projects_for(user).order_by("name", "pk")
        )
```

Có ba điểm quan trọng:

- `ProjectForm` không chứa `owner`. Chủ sở hữu là dữ kiện tin cậy từ ngữ cảnh đăng nhập, không phải lựa chọn do trình duyệt quyết định.
- `TaskForm` bắt buộc nhận `user`. Nếu quên truyền, lỗi xuất hiện sớm thay vì biểu mẫu vô tình dùng một danh sách dự án rộng hơn dự định.
- `project` là `ModelChoiceField` được ModelForm tạo từ khóa ngoại. QuerySet đã thu hẹp không chỉ quyết định các lựa chọn hiển thị; nó còn là tập đối tượng được chấp nhận khi trường được xác thực.

Khai báo `fields` rõ ràng giúp một trường model mới trong tương lai không tự trở thành trường có thể chỉnh sửa từ giao diện này. Widget ẩn hoặc thuộc tính chỉ đọc ở HTML không thay cho danh sách trường và quy tắc gán trên server.

Không dùng `request` làm biến toàn cục của module để lấy người dùng cho form. Request thuộc từng lần xử lý; trộn nó vào trạng thái chung có thể khiến dữ liệu của các phiên lẫn nhau. Truyền ngữ cảnh cần thiết qua tham số như trên sẽ rõ ràng hơn.

### Phân biệt các nơi kiểm tra dữ liệu

- Kiểm tra độ dài, lựa chọn và chuyển đổi kiểu thường nằm ở field của form.
- Quy tắc phối hợp nhiều trường đầu vào có thể nằm trong `Form.clean()`.
- Quy tắc thuộc bản chất model có thể nằm trong `Model.clean()` hoặc constraint phù hợp của cơ sở dữ liệu.
- Quyền đọc hoặc thay đổi đối tượng theo người thực hiện nằm ở luồng nghiệp vụ có thông tin người dùng.

`Model.save()` không tự gọi toàn bộ `full_clean()`. Vì vậy, quy tắc chỉ đặt trong form không tự áp dụng cho script nhập dữ liệu, tác vụ nền hoặc mã ORM ghi trực tiếp. Nếu quy tắc cần đúng ở mọi đường ghi, phải tổ chức lớp nghiệp vụ và ràng buộc dữ liệu phù hợp; không chỉ dựa vào một màn hình nhập liệu.

## 5. Nối form với view mà không làm mất phạm vi sở hữu

Các đoạn mã sau giả định dự án đã cấu hình app `work`, cơ sở dữ liệu và các ứng dụng authentication, session, CSRF thông thường của Django. Template được lưu dưới namespace `work/` để tránh trùng tên với app khác.

### Danh sách và bộ lọc

```python
# work/views.py
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from .forms import ProjectForm, TaskFilterForm, TaskForm
from .selectors import tasks_for


@login_required
@require_http_methods(["GET"])
def task_list(request):
    filter_form = TaskFilterForm(request.GET)
    tasks = tasks_for(request.user).select_related("project")

    if filter_form.is_valid():
        state = filter_form.cleaned_data["state"]
        if state == "open":
            tasks = tasks.filter(done=False)
        elif state == "done":
            tasks = tasks.filter(done=True)

    return render(
        request,
        "work/task_list.html",
        {
            "tasks": tasks.order_by("pk"),
            "filter_form": filter_form,
        },
    )
```

Nếu bộ lọc không hợp lệ, view này hiển thị lỗi và tập công việc cá nhân chưa lọc trạng thái. Nó không bao giờ quay về truy vấn toàn bộ công việc. Có thể chọn phản hồi khác, nhưng phạm vi sở hữu phải được giữ nguyên trong mọi nhánh xử lý.

Ví dụ danh sách nhỏ chưa phân trang. Khi số lượng công việc tăng, phân trang `QuerySet` đã giới hạn và dùng thứ tự ổn định; không tải toàn bộ dữ liệu rồi mới lọc trong Python.

### Tạo dự án: owner đến từ server

```python
@login_required
@require_http_methods(["GET", "POST"])
def project_create(request):
    data = request.POST if request.method == "POST" else None
    form = ProjectForm(data=data)

    if request.method == "POST" and form.is_valid():
        project = form.save(commit=False)
        project.owner = request.user
        project.save()
        return redirect("work:task-list")

    return render(request, "work/edit.html", {"form": form})
```

`commit=False` trả về instance đã nhận các trường hợp lệ nhưng chưa ghi vào cơ sở dữ liệu. View bổ sung trường không cho người dùng nhập rồi mới lưu. Nếu ModelForm có quan hệ nhiều-nhiều và dùng cách này, cần gọi `form.save_m2m()` sau khi instance được lưu. Ví dụ hiện tại không có quan hệ ấy.

Biểu thức `request.POST if request.method == "POST" else None` cũng phân biệt đúng một POST có dữ liệu rỗng với một biểu mẫu chưa gửi. Dùng `request.POST or None` có thể biến POST rỗng thành form chưa được bind, làm mất thông báo lỗi bắt buộc.

### Tạo và cập nhật công việc

```python
@login_required
@require_http_methods(["GET", "POST"])
def task_create(request):
    data = request.POST if request.method == "POST" else None
    form = TaskForm(data=data, user=request.user)

    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("work:task-list")

    return render(request, "work/edit.html", {"form": form})


@login_required
@require_http_methods(["GET", "POST"])
def task_update(request, task_id):
    task = get_object_or_404(tasks_for(request.user), pk=task_id)
    data = request.POST if request.method == "POST" else None
    form = TaskForm(data=data, instance=task, user=request.user)

    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("work:task-list")

    return render(request, "work/edit.html", {"form": form})
```

Ở cập nhật có hai hàng rào khác nhau:

1. Đối tượng đang chỉnh sửa được lấy trong `tasks_for(request.user)`.
2. Dự án đích có thể chọn cũng được giới hạn bằng `projects_for(user)` trong form.

Thiếu hàng rào thứ hai, quy tắc gán quan hệ có thể không khớp quy tắc đọc đối tượng. Chỉ thu hẹp danh sách trên màn hình tạo cũng chưa đủ; màn hình sửa phải dùng cùng chính sách.

Không bắt mọi exception rồi chuyển hướng như thể đã lưu thành công. Khi dữ liệu không hợp lệ, render lại chính form đã bind để giữ giá trị người dùng nhập và các lỗi kiểm tra. Sau một lần ghi thành công, chuyển hướng theo mẫu Post/Redirect/Get để tải lại trang không lặp lại thao tác ghi.

### Xóa cần một yêu cầu thay đổi trạng thái

```python
@login_required
@require_POST
def task_delete(request, task_id):
    task = get_object_or_404(tasks_for(request.user), pk=task_id)
    task.delete()
    return redirect("work:task-list")
```

GET chỉ dùng đọc hoặc hiển thị xác nhận, không thực hiện xóa. Nút xóa có thể nằm trong trang xác nhận riêng nếu sản phẩm cần giảm nhầm lẫn. Dù giao diện thế nào, thao tác cuối vẫn cần xác thực, phạm vi sở hữu, phương thức phù hợp và kiểm tra CSRF.

### URL và template tối thiểu

```python
# work/urls.py
from django.urls import path
from . import views

app_name = "work"

urlpatterns = [
    path("", views.task_list, name="task-list"),
    path("projects/new/", views.project_create, name="project-create"),
    path("tasks/new/", views.task_create, name="task-create"),
    path("tasks/<int:task_id>/edit/", views.task_update, name="task-update"),
    path("tasks/<int:task_id>/delete/", views.task_delete, name="task-delete"),
]
```

```html
<!-- templates/work/edit.html -->
<h1>Thông tin công việc hoặc dự án</h1>
<form method="post">
  {% csrf_token %}
  {{ form.as_p }}
  <button type="submit">Lưu</button>
</form>
<a href="{% url 'work:task-list' %}">Về danh sách</a>
```

```html
<!-- templates/work/task_list.html -->
<h1>Công việc của tôi</h1>
<form method="get">
  {{ filter_form.as_p }}
  <button type="submit">Lọc</button>
</form>
<p>
  <a href="{% url 'work:project-create' %}">Thêm dự án</a>
  <a href="{% url 'work:task-create' %}">Thêm công việc</a>
</p>
<ul>
  {% for task in tasks %}
    <li>
      {{ task.project.name }}: {{ task.title }}
      {% if task.done %}(đã hoàn thành){% endif %}
      <a href="{% url 'work:task-update' task.pk %}">Sửa</a>
      <form method="post" action="{% url 'work:task-delete' task.pk %}">
        {% csrf_token %}
        <button type="submit">Xóa</button>
      </form>
    </li>
  {% empty %}
    <li>Chưa có công việc phù hợp.</li>
  {% endfor %}
</ul>
```

Giữ cơ chế escape của template khi hiển thị tên do người dùng nhập. Không cần đánh dấu nội dung ấy là HTML an toàn. Điều này tách biệt với quyền sở hữu: một trang chỉ chứa dữ liệu cá nhân vẫn phải hiển thị dữ liệu đầu vào đúng cách.

## 6. Người dùng và session: danh tính không phải quyền tài nguyên

Trong cấu hình dùng session, cookie giúp trình duyệt liên hệ với trạng thái phiên. Django có nhiều session backend; không nên thiết kế nghiệp vụ dựa vào giả định mọi backend đều lưu toàn bộ dữ liệu phiên ở cùng một nơi. Đường tích hợp thông thường là `request.session` và `request.user`, không phải tự giải mã cookie hay tự giữ một trường user ID do form gửi.

`SessionMiddleware` cần đứng trước `AuthenticationMiddleware` trong `MIDDLEWARE`. Dự án cũng cần giữ cơ chế bảo vệ CSRF cho các form thay đổi trạng thái. Khi dùng cấu hình tạo sẵn của Django, nên giữ các thành phần bảo vệ mặc định rồi điều chỉnh có chủ đích thay vì rút gọn chỉ để một ví dụ chạy được.

Có thể dùng các auth view có sẵn thay vì tự viết xử lý mật khẩu và quản lý phiên:

```python
# urls.py của dự án
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("accounts/", include("django.contrib.auth.urls")),
    path("admin/", admin.site.urls),
    path("work/", include("work.urls")),
]
```

```python
# settings.py: các thiết lập liên quan đến điều hướng
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "work:task-list"
LOGOUT_REDIRECT_URL = "login"
```

Cần cung cấp template đăng nhập. Nếu dự án dùng thư mục `templates/` ở cấp dự án, khai báo thư mục đó trong cấu hình template tương ứng.

```html
<!-- templates/registration/login.html -->
<h1>Đăng nhập</h1>
<form method="post">
  {% csrf_token %}
  {{ form.as_p }}
  {% if next %}
    <input type="hidden" name="next" value="{{ next }}">
  {% endif %}
  <button type="submit">Đăng nhập</button>
</form>
```

Đăng xuất từ giao diện dùng một form POST tới URL `logout` cùng token CSRF, thay vì gắn thao tác thay đổi phiên vào liên kết GET. Các auth view không tự cung cấp toàn bộ template cho mọi luồng; chỉ bật và hoàn thiện các luồng mà sản phẩm thực sự sử dụng.

Session phù hợp để lưu sở thích giao diện nhỏ, chẳng hạn bộ lọc vừa chọn. Nó không phù hợp làm nguồn sự thật cho quyền sở hữu. Nếu lưu `active_project_id` để nhớ dự án đang mở, mỗi lần sử dụng vẫn phải tìm dự án đó trong `projects_for(request.user)`. Quyền có thể thay đổi, bản ghi có thể bị xóa, và phiên có thể sống lâu hơn một trạng thái nghiệp vụ.

Khi triển khai thực tế, cấu hình HTTPS, cookie phiên và CSRF, thời hạn phiên, secret và quy trình đăng xuất theo môi trường. Đừng tắt CSRF để xử lý một lỗi form chưa cấu hình đúng. Authentication, session, CSRF và quyền trên bản ghi là các lớp bảo vệ bổ sung cho nhau.

## 7. Admin cần một chính sách riêng, không chỉ đăng ký model

Django admin thích hợp cho người vận hành đáng tin cậy, không phải giao diện mặc định cho tất cả khách hàng. Với cơ chế admin thông thường, `is_staff` là một điều kiện để truy cập khu vực admin; các quyền model quyết định khả năng xem, thêm, sửa hoặc xóa model. Chúng không tự biểu diễn quan hệ `owner` của từng dòng dữ liệu.

Chính sách admin của ví dụ:

- Staff thông thường cần quyền model tương ứng và chỉ vận hành tài nguyên của mình.
- Superuser được vận hành mọi tài nguyên qua admin.
- Chủ sở hữu dự án là trường chỉ đọc trên admin; dự án mới luôn thuộc người tạo.
- Không đăng ký inline, autocomplete hay action tùy biến trong ví dụ. Các đường bổ sung đó phải được đánh giá quyền riêng khi thêm vào.

Có thể dùng một mixin nhỏ để áp dụng thống nhất phạm vi queryset và kiểm tra đối tượng:

```python
# work/admin.py
from django.contrib import admin

from .models import Project, Task


class OwnedAdminMixin:
    owner_lookup = None

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        return qs.filter(**{self.owner_lookup: request.user})

    def _object_allowed(self, request, obj):
        if obj is None or request.user.is_superuser:
            return True
        return self.get_queryset(request).filter(pk=obj.pk).exists()

    def has_view_permission(self, request, obj=None):
        return (
            super().has_view_permission(request, obj)
            and self._object_allowed(request, obj)
        )

    def has_change_permission(self, request, obj=None):
        return (
            super().has_change_permission(request, obj)
            and self._object_allowed(request, obj)
        )

    def has_delete_permission(self, request, obj=None):
        return (
            super().has_delete_permission(request, obj)
            and self._object_allowed(request, obj)
        )


@admin.register(Project)
class ProjectAdmin(OwnedAdminMixin, admin.ModelAdmin):
    owner_lookup = "owner"
    list_display = ("name", "owner")
    fields = ("name", "owner")
    readonly_fields = ("owner",)

    def save_model(self, request, obj, form, change):
        if not change:
            obj.owner = request.user
        super().save_model(request, obj, form, change)


@admin.register(Task)
class TaskAdmin(OwnedAdminMixin, admin.ModelAdmin):
    owner_lookup = "project__owner"
    list_display = ("title", "project", "done")
    fields = ("project", "title", "done")
    list_select_related = ("project",)

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "project":
            qs = Project.objects.all()
            if not request.user.is_superuser:
                qs = qs.filter(owner=request.user)
            kwargs["queryset"] = qs.order_by("name", "pk")
        return super().formfield_for_foreignkey(db_field, request, **kwargs)
```

`super().has_*_permission()` được giữ lại để phạm vi sở hữu không vô tình thay thế quyền model. Kết quả phải thỏa cả hai. Khi `obj=None`, admin đang hỏi khả năng ở mức model hoặc khu vực giao diện; chưa có đối tượng để đối chiếu chủ sở hữu.

`get_queryset()` giới hạn dữ liệu admin truy xuất. Các hook quyền đối tượng diễn đạt thêm quy tắc khi admin kiểm tra một instance. `formfield_for_foreignkey()` giới hạn dự án mà staff có thể chọn, tương tự ModelChoiceField trong giao diện người dùng. Ở đây admin dùng form do chính ModelAdmin tạo, không dùng trực tiếp `TaskForm` cần tham số `user`.

Mixin trên ưu tiên sự rõ ràng: mỗi lần kiểm tra đối tượng có thể phát sinh một truy vấn tồn tại. Khi mở rộng, có thể tối ưu bằng cách đọc quan hệ đã tải và kiểm thử tương đương chính sách. Không đổi sang một đường kiểm tra nhanh hơn nhưng có phạm vi khác.

`save_model()` gán chủ khi thêm dự án, không phải nơi duy nhất hoặc một hook chung cho mọi thao tác ghi. Action cập nhật hàng loạt, `QuerySet.update()`, import dữ liệu và tác vụ nền không tự đi qua hook này. Nếu bổ sung các đường ấy, phải bảo đảm chúng sử dụng phạm vi phù hợp và không làm thay đổi chủ sở hữu ngoài chính sách.

Admin không bảo vệ các view riêng chỉ vì cùng một model đã được đăng ký ở đó. Ngược lại, bộ lọc trong view không tự áp dụng cho admin. Việc dùng hai giao diện là chấp nhận được khi chính sách của từng giao diện đã rõ và được kiểm chứng.

## 8. Kiểm chứng bằng fixture giả và các bất biến

Dùng hai tài khoản giả và hai nhóm dữ liệu độc lập để kiểm tra chính sách. Không dùng dữ liệu người thật. Bộ kiểm thử dưới đây kiểm tra trực tiếp tập dữ liệu được phép và tập lựa chọn của form, không cần mô phỏng hành vi khai thác.

```python
# work/tests.py
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.test import TestCase

from .forms import ProjectForm, TaskForm
from .models import Project, Task
from .selectors import projects_for, tasks_for


class OwnershipPolicyTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.user_a = User.objects.create_user(username="fixture_a")
        cls.user_b = User.objects.create_user(username="fixture_b")
        cls.project_a = Project.objects.create(
            owner=cls.user_a, name="Dự án giả A"
        )
        cls.project_b = Project.objects.create(
            owner=cls.user_b, name="Dự án giả B"
        )
        cls.task_a = Task.objects.create(
            project=cls.project_a, title="Công việc giả A"
        )
        cls.task_b = Task.objects.create(
            project=cls.project_b, title="Công việc giả B"
        )

    def test_personal_querysets_match_the_policy(self):
        self.assertQuerySetEqual(
            projects_for(self.user_a).order_by("pk"),
            [self.project_a],
        )
        self.assertQuerySetEqual(
            tasks_for(self.user_a).order_by("pk"),
            [self.task_a],
        )
        self.assertFalse(projects_for(AnonymousUser()).exists())
        self.assertFalse(tasks_for(AnonymousUser()).exists())

    def test_project_form_exposes_only_editable_input(self):
        self.assertEqual(set(ProjectForm().fields), {"name"})

    def test_task_form_choices_are_personal(self):
        form = TaskForm(user=self.user_a, instance=self.task_a)
        self.assertEqual(
            list(form.fields["project"].queryset),
            [self.project_a],
        )

    def test_valid_personal_task_can_be_created(self):
        form = TaskForm(
            user=self.user_a,
            data={
                "project": self.project_a.pk,
                "title": "Công việc mới trong fixture",
                "done": False,
            },
        )
        self.assertTrue(form.is_valid(), form.errors)
        task = form.save()
        self.assertEqual(task.project.owner_id, self.user_a.pk)
```

Fixture trên giả định user model dùng trường `username` như user model mặc định. Nếu dự án đã chọn custom user model với định danh khác, điều chỉnh factory tạo user theo model đó; không thay thiết kế quan hệ sang một user model cố định chỉ để giữ nguyên fixture.

Các kiểm thử nhỏ này chưa chứng minh toàn bộ ứng dụng đã đúng. Cần bổ sung kiểm thử tích hợp cho luồng tạo, sửa, xóa hợp lệ; biểu mẫu không hợp lệ; điều hướng đăng nhập; CSRF; và phân tách quyền admin theo ma trận đã định nghĩa. Nếu dùng Django test client, lưu ý việc xác thực CSRF trong kiểm thử cần được bật có chủ đích khi kiểm tra lớp bảo vệ này.

Ma trận kiểm tra có thể bắt đầu như sau:

| Ngữ cảnh | Tập dữ liệu hoặc hành vi kỳ vọng |
|---|---|
| Chưa đăng nhập | Trang quản lý yêu cầu đăng nhập; selector trả tập rỗng |
| Người dùng A ở giao diện cá nhân | Chỉ thấy dự án A và công việc thuộc dự án A |
| Form tạo dự án | Chỉ nhập tên; owner được gán từ người thực hiện |
| Form tạo hoặc sửa công việc của A | Lựa chọn dự án chỉ gồm các dự án của A |
| GET trên thao tác xóa | Không thay đổi dữ liệu |
| Staff có quyền model tương ứng | Admin giới hạn theo chủ sở hữu |
| Staff thiếu quyền model | Không được cấp quyền thao tác chỉ nhờ sở hữu |
| Superuser ở admin | Có phạm vi vận hành toàn bộ theo chính sách đã nêu |
| Superuser ở giao diện cá nhân | Vẫn có phạm vi cá nhân như người dùng khác |

Thay vì chỉ kiểm tra giao diện có nút hay không, hãy đối chiếu dữ liệu trước và sau, tập lựa chọn hợp lệ và các quyết định quyền. Khi có thêm một đường ghi mới, thêm kiểm thử cho chính đường ghi ấy.

## 9. Sản phẩm mẫu: vòng đời một công việc cá nhân

### Đầu vào, cấu hình và đầu ra

Kịch bản dùng một dự án Django với cấu hình khởi tạo thông thường và user model mặc định. Hai tài khoản giả `workflow_a`, `workflow_b` có dữ liệu độc lập: B đã có một dự án và một công việc; A ban đầu chưa có dự án. A đăng nhập, tạo dự án “Kế hoạch giả A”, thêm việc “Soạn bản nháp”, đánh dấu hoàn thành, lọc danh sách rồi xóa chính công việc đó. Dữ liệu của B phải giữ nguyên trong toàn bộ vòng đời.

Sản phẩm đầu ra là ứng dụng HTML tối thiểu gồm model, selector, form, view, URL, template và admin ở mục 2–7, cùng bộ kiểm thử tích hợp dưới đây. Các đoạn `work/forms.py` và `work/views.py` phải được ghép vào đúng một tệp tương ứng, không ghi đè đoạn trước bằng đoạn sau. Đặt ba template đã cho vào thư mục `templates/` ở cấp dự án, nối URL cấp dự án như mục 6 và bổ sung vào `settings.py` tạo sẵn:

```python
# Giữ các app và middleware mặc định; chỉ thêm cấu hình của ví dụ.
INSTALLED_APPS += ["work"]
TEMPLATES[0]["DIRS"] = [BASE_DIR / "templates"]
```

Giữ các thiết lập `LOGIN_URL`, `LOGIN_REDIRECT_URL`, `LOGOUT_REDIRECT_URL` ở mục 6. Trong môi trường phát triển đã cài phiên bản Django mà dự án lựa chọn, tạo migration và cơ sở dữ liệu bằng các lệnh sau; kiểm thử tự dùng cơ sở dữ liệu kiểm thử riêng:

```bash
python manage.py makemigrations work
python manage.py migrate
python manage.py test work
```

Không chạy các lệnh này trên cơ sở dữ liệu sản xuất để thử bài. Khi tự dựng dự án mới, khởi tạo app `work` trước khi điền các tệp, dùng môi trường ảo và ghi nhận phiên bản phụ thuộc của dự án. Bộ kiểm thử dùng `force_login()` để tập trung vào luồng nghiệp vụ; nó không kiểm tra mật khẩu hay thay thế kiểm thử đăng nhập và CSRF riêng.

### Kiểm thử đầu-cuối trên fixture an toàn

Thêm đoạn sau vào cuối `work/tests.py` ở mục 8. Đoạn mã dùng lại các import `TestCase`, `get_user_model`, `ProjectForm`, `TaskForm`, `Project`, `Task` đã có; chỉ thêm import `reverse`. Mọi yêu cầu ghi đều là thao tác hợp lệ của A trên tài nguyên A vừa tạo.

```python
from django.urls import reverse


class PersonalWorkflowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.user_a = User.objects.create_user(username="workflow_a")
        cls.user_b = User.objects.create_user(username="workflow_b")
        cls.project_b = Project.objects.create(
            owner=cls.user_b, name="Kế hoạch giả B"
        )
        cls.task_b = Task.objects.create(
            project=cls.project_b, title="Việc riêng của fixture B"
        )

    def test_create_complete_filter_and_delete_own_task(self):
        self.client.force_login(self.user_a)
        list_url = reverse("work:task-list")

        response = self.client.post(
            reverse("work:project-create"),
            {"name": "Kế hoạch giả A"},
        )
        self.assertRedirects(response, list_url)
        project = Project.objects.get(
            owner=self.user_a, name="Kế hoạch giả A"
        )

        response = self.client.post(
            reverse("work:task-create"),
            {"project": project.pk, "title": "Soạn bản nháp"},
        )
        self.assertRedirects(response, list_url)
        task = Task.objects.get(project=project, title="Soạn bản nháp")
        self.assertFalse(task.done)

        response = self.client.post(
            reverse("work:task-update", args=[task.pk]),
            {
                "project": project.pk,
                "title": "Đã rà soát bản nháp",
                "done": "on",
            },
        )
        self.assertRedirects(response, list_url)
        task.refresh_from_db()
        self.assertTrue(task.done)
        self.assertEqual(task.title, "Đã rà soát bản nháp")

        response = self.client.get(list_url, {"state": "done"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context["tasks"]), [task])
        self.assertContains(response, "Đã rà soát bản nháp")

        response = self.client.post(
            reverse("work:task-delete", args=[task.pk])
        )
        self.assertRedirects(response, list_url)
        self.assertFalse(Task.objects.filter(pk=task.pk).exists())
        self.project_b.refresh_from_db()
        self.assertEqual(self.project_b.owner_id, self.user_b.pk)
        self.assertEqual(self.project_b.name, "Kế hoạch giả B")
        self.task_b.refresh_from_db()
        self.assertEqual(self.task_b.project_id, self.project_b.pk)
        self.assertEqual(self.task_b.title, "Việc riêng của fixture B")
        self.assertFalse(self.task_b.done)

    def test_empty_input_and_no_personal_project(self):
        project_form = ProjectForm(data={})
        self.assertTrue(project_form.is_bound)
        self.assertFalse(project_form.is_valid())
        self.assertIn("name", project_form.errors)

        task_form = TaskForm(user=self.user_a, data={})
        self.assertEqual(list(task_form.fields["project"].queryset), [])
        self.assertFalse(task_form.is_valid())
        self.assertIn("project", task_form.errors)
        self.assertIn("title", task_form.errors)
        self.assertEqual(Project.objects.count(), 1)
        self.assertEqual(Task.objects.count(), 1)
```

Kết quả cần đạt là hai kiểm thử mới thành công cùng các kiểm thử mục 8. Sau luồng hợp lệ, dự án của A còn tồn tại nhưng công việc của A đã bị xóa; dự án và công việc của B không đổi. Sau kiểm thử dữ liệu rỗng, chỉ còn đúng hai bản ghi fixture ban đầu, không phát sinh dự án hoặc công việc chưa hợp lệ. Đây là tiêu chí để người học tự chạy xác nhận, không phải khẳng định rằng đoạn mã đã được chạy trong mọi cấu hình Django.

### Phân tích thiết kế và nhánh biên

1. **Một nguồn sự thật:** `Task` đi qua `Project.owner`; kiểm tra dự án của công việc là đủ để xác định chủ, không phải đồng bộ thêm một trường owner thứ hai.
2. **Hai phạm vi độc lập:** selector giới hạn công việc hiện có, còn queryset của `ModelChoiceField` giới hạn dự án đích. Cả hai đều cần dù kiểm thử luồng hợp lệ chỉ dùng dữ liệu cá nhân.
3. **Gán trên server và chuyển hướng sau ghi:** A chỉ nhập tên dự án; view gán owner từ phiên đăng nhập. Kiểm tra chuyển hướng sau mỗi POST xác nhận ứng dụng dùng Post/Redirect/Get thay vì trả một màn hình trông như đã lưu khi form còn lỗi.
4. **Tách bằng chứng kiểm thử:** test client theo dõi luồng HTML; test form kiểm tra lỗi đầu vào và lựa chọn; ma trận mục 8 bao phủ thêm admin và CSRF. Một lớp kiểm thử không được coi là chứng minh cho lớp khác.

Nhánh biên chính là A chưa có dự án hoặc gửi biểu mẫu rỗng. `TaskForm` phải có danh sách dự án rỗng, báo lỗi ở trường bắt buộc và không ghi dữ liệu; giao diện có thể hướng A sang “Thêm dự án”. Không chọn tự động dự án của người khác để làm cho biểu mẫu có lựa chọn. Với bộ lọc trạng thái không hợp lệ, giữ nhánh đã định ở mục 5: hiển thị lỗi và danh sách cá nhân chưa lọc, tuyệt đối không mở rộng phạm vi.

## 10. Khi ứng dụng vượt khỏi CRUD một người sở hữu

Mô hình trên cố ý nhỏ. Nó phù hợp với dữ liệu cá nhân và quy trình tương đối đơn giản. Cần thiết kế thêm khi có các yêu cầu sau:

- **Chia sẻ theo nhóm:** thay quan hệ sở hữu đơn giản bằng thành viên, vai trò và quyền trên dự án. Một người thuộc tổ chức chưa chắc được xem mọi dự án của tổ chức đó.
- **Nhiều bước ghi liên quan:** dùng ranh giới nghiệp vụ và transaction để tránh trạng thái chỉ lưu được một phần. Nếu quyền hoặc hạn mức có thể thay đổi đồng thời, cần xét cả khóa và thời điểm kiểm tra, không chỉ thêm `atomic()` rồi coi là đủ.
- **API song song với HTML:** serializer hoặc schema không thay cho phạm vi queryset và quyền đối tượng. Đường API phải dùng lại chính sách tương đương với đường form.
- **Tác vụ nền hoặc CLI:** không có `request.user` tự nhiên như view. Phải truyền danh tính hoặc phạm vi đã xác định, kiểm tra lại theo nghiệp vụ và không coi một object ID trong hàng đợi là quyền truy cập vĩnh viễn.
- **Truy vết vận hành:** ghi nhận người thực hiện và thay đổi quan trọng theo nhu cầu kiểm toán, nhưng không ghi cookie phiên, mật khẩu hay toàn bộ biểu mẫu nhạy cảm vào log.
- **Chuyển chủ hoặc xóa tài khoản:** thiết kế thành một quy trình riêng, xét ảnh hưởng lên dữ liệu con, quyền đang chia sẻ và các công việc nền còn chờ.

Trong chương lựa chọn framework web, ví dụ này cho thấy lợi thế cụ thể của Django: ứng dụng có nhiều màn hình dữ liệu quan hệ, đăng nhập và vận hành nội bộ có thể dùng một hệ sinh thái tích hợp thay vì tự nối từng thư viện. Đổi lại, người phát triển vẫn phải làm chủ mô hình dữ liệu và chính sách truy cập. Django cung cấp các điểm tích hợp, không suy ra quy tắc sở hữu thay cho sản phẩm.

Một thiết kế nhất quán có thể được tóm tắt bằng ba câu hỏi trước mỗi thao tác: **Ai đang thực hiện? Họ được thao tác trên tập đối tượng nào? Những trường và quan hệ nào được phép thay đổi?** Khi câu trả lời xuất hiện rõ ở queryset, form, view và admin, ứng dụng dễ bảo trì, kiểm thử và mở rộng hơn.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Có `login_required` nhưng danh sách dùng `Task.objects.all()` | Danh tính đã được xác thực nhưng tập dữ liệu chưa giới hạn theo chủ sở hữu | Dùng `tasks_for(request.user)` trước mọi bộ lọc, sắp xếp và phân trang; lấy đối tượng đơn qua `get_object_or_404()` trên chính tập này |
| Chỉ lọc dự án trong HTML hoặc chỉ ở màn hình tạo | Lựa chọn giao diện không quyết định tập giá trị mà form phía server chấp nhận; tạo và sửa có thể lệch chính sách | Đặt queryset của trường `project` trong `TaskForm.__init__()` và truyền `user` ở cả GET, POST, tạo và sửa |
| Đưa `owner` vào ModelForm để người dùng tự chọn | Một trường thuộc chính sách server bị biến thành dữ liệu nhập thông thường | Khai báo `ProjectForm.Meta.fields = ("name",)`; dùng `commit=False`, gán `request.user` rồi lưu |
| Dùng mã dự án trong session mà không kiểm tra lại | Session có thể giữ trạng thái cũ khi dữ liệu hoặc quyền đã đổi | Tra lại mã trong `projects_for(request.user)` mỗi lần dùng; nếu không tìm thấy thì bỏ lựa chọn cũ và yêu cầu chọn lại |
| Dùng `request.POST or None` rồi không thấy lỗi trường bắt buộc khi POST rỗng | Một tập POST rỗng bị coi như chưa gửi; form không được bind | Dùng `request.POST if request.method == "POST" else None`; render lại form đã bind khi không hợp lệ |
| Chỉ đăng ký model trong admin hoặc bỏ `super().has_change_permission()` | Admin không tự lọc owner; thay quyền model bằng quyền sở hữu có thể cấp thao tác ngoài chính sách | Giữ điều kiện quyền model, thêm phạm vi `get_queryset()`, hook đối tượng và queryset khóa ngoại; kiểm tra staff và superuser riêng |
| Gắn xóa vào GET hoặc tắt CSRF khi form báo lỗi | Yêu cầu đọc làm thay đổi dữ liệu, hoặc mất lớp bảo vệ yêu cầu dựa trên cookie | Dùng `require_POST`, form có `{% csrf_token %}` và middleware CSRF; sửa cấu hình form thay vì tắt bảo vệ |

## Bài thực hành

Các bài độc lập; mỗi bài tự tạo fixture giả theo dữ kiện của mình trong cơ sở dữ liệu kiểm thử. Không cần gửi yêu cầu tới tài nguyên ngoài phạm vi hay dùng dữ liệu thật.

1. **Chọn trường nhập và loại form.** Màn hình tạo `Project` chỉ cho nhập tên dài tối đa 120 ký tự, còn chủ sở hữu lấy từ phiên đăng nhập. Một bộ lọc riêng nhận `state` là một trong ba giá trị `""`, `"open"`, `"done"`. Viết hai khai báo form phù hợp và đoạn lưu dự án sau khi form hợp lệ. Đầu ra phải chỉ rõ trường nào được nhập và nguồn gán owner.
2. **Thiết lập phạm vi cá nhân.** Fixture gồm A sở hữu P1, P2; B sở hữu P3. Mỗi dự án có một công việc T1, T2, T3 tương ứng. Viết hai selector và phần khởi tạo `TaskForm` cho A; nêu chính xác tập công việc và lựa chọn dự án kỳ vọng. Bổ sung một assertion cho người chưa đăng nhập, không gọi endpoint tài nguyên của B.
3. **Xử lý lựa chọn session đã cũ.** Session có thể không chứa `active_project_id`, hoặc chứa số nguyên 17 được lưu từ một lần chọn trước. Lần xử lý hiện tại, `projects_for(request.user)` không có dự án số 17. Viết helper lấy dự án đang chọn, trả `None` và bỏ khóa session khi lựa chọn không còn hợp lệ. Không ghi thay đổi vào `Project`; nêu cách giao diện tiếp tục hoạt động.
4. **Nghiệm thu admin và giao diện cá nhân.** Fixture mới gồm staff A có đủ quyền model của `Project` và `Task`, staff B không có quyền model nào, superuser S; mỗi người sở hữu một dự án PA, PB, PS và một công việc TA, TB, TS tương ứng. Chính sách giữ như mục 2 và 7. Lập bảng sáu kết quả: queryset Task admin của A; lựa chọn Project admin của A; quyền change của B trên TB; queryset Task admin của S; lựa chọn Project admin của S; queryset Task giao diện cá nhân của S. Đề xuất ba phép kiểm tra trực tiếp bằng fixture để nghiệm thu bảng, không mô phỏng yêu cầu khai thác.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Dùng ModelForm cho dự án vì dữ liệu ánh xạ sang model; dùng Form cho bộ lọc vì bộ lọc không tạo một bản ghi:

```python
class ProjectForm(forms.ModelForm):
    class Meta:
        model = Project
        fields = ("name",)


class TaskFilterForm(forms.Form):
    state = forms.ChoiceField(
        required=False,
        choices=(("", "Tất cả"), ("open", "Chưa xong"), ("done", "Đã xong")),
    )


# Trong nhánh POST hợp lệ của view đã yêu cầu đăng nhập:
project = form.save(commit=False)
project.owner = request.user
project.save()
```

`name` kế thừa giới hạn từ model. Không đưa owner vào form vì đây là quyết định của server, không phải dữ liệu người dùng được tự gán.

**Bài 2.** Hai selector chính là `projects_for(user)` lọc `owner=user` và `tasks_for(user)` lọc `project__owner=user`, với nhánh anonymous trả `.none()`. Trong `TaskForm.__init__()`, sau `super()`, gán `self.fields["project"].queryset = projects_for(user).order_by("name", "pk")`. Với A, tập dự án là `{P1, P2}`, tập công việc là `{T1, T2}`; không giả định thứ tự khi chưa sắp xếp. Có thể kiểm tra bằng `self.assertFalse(tasks_for(AnonymousUser()).exists())`. Phạm vi phải có ở cả selector lẫn form vì chúng kiểm soát đối tượng hiện tại và quan hệ được chọn khác nhau.

**Bài 3.** Với các đầu vào đã cho, helper có thể viết:

```python
def active_project_for(request):
    project_id = request.session.get("active_project_id")
    if project_id is None:
        return None
    project = projects_for(request.user).filter(pk=project_id).first()
    if project is None:
        request.session.pop("active_project_id", None)
    return project
```

Ở ca số 17, kết quả là `None`, khóa cũ được bỏ và dữ liệu model không đổi. Giao diện hiển thị màn hình chọn dự án cá nhân hoặc liên kết tạo dự án nếu tập lựa chọn rỗng. Mã chỉ xử lý kiểu đầu vào mà đề đã quy định; nếu ứng dụng còn lưu session từ nguồn khác, phải kiểm tra kiểu và miền giá trị trước khi truy vấn. Dù số 17 từng hợp lệ, session không làm nó trở thành quyền truy cập lâu dài.

**Bài 4.** Kết quả cần có:

| Điểm kiểm tra | Kỳ vọng | Lý do |
|---|---|---|
| Queryset Task admin của A | `{TA}` | Staff thường bị giới hạn theo `project__owner` |
| Lựa chọn Project admin của A | `{PA}` | Queryset của khóa ngoại theo chủ sở hữu |
| B có change permission trên TB | `False` | Sở hữu không bù được quyền model bị thiếu |
| Queryset Task admin của S | `{TA, TB, TS}` | Superuser có phạm vi vận hành rộng trong admin |
| Lựa chọn Project admin của S | `{PA, PB, PS}` | Nhánh superuser của khóa ngoại cho phép toàn bộ dự án |
| Queryset Task giao diện cá nhân của S | `{TS}` | Selector cá nhân không có nhánh bỏ qua cho superuser |

Ba phép kiểm tra: (1) với request giả mang A, đối chiếu đồng thời `TaskAdmin.get_queryset()` và queryset từ `formfield_for_foreignkey()` với `{TA}`, `{PA}`; (2) với request mang B, gọi `has_change_permission(request, TB)` và xác nhận `False`; (3) với request mang S, đối chiếu queryset admin, lựa chọn khóa ngoại và `tasks_for(S)` với ba tập đã nêu. Có thể tạo request bằng `RequestFactory` rồi gán `request.user`; không cần gửi yêu cầu ghi ngoài phạm vi để kiểm chứng các bất biến này.

</details>

## Câu hỏi tự kiểm tra

1. Đăng nhập thành công và kiểm tra CSRF thành công đã đủ chứng minh quyền sửa một công việc chưa? Vì sao?
2. `select_related("project")` và `filter(project__owner=user)` giải quyết hai vấn đề khác nhau như thế nào?
3. `TaskForm.is_valid()` thành công chứng minh điều gì về dự án được chọn, và chưa chứng minh điều gì về công việc đang sửa?
4. Khi nào dùng `save(commit=False)` và tại sao ModelForm có quan hệ nhiều-nhiều còn cần `save_m2m()`?
5. Khi admin gọi hook quyền với `obj=None`, có thể kết luận người dùng được sửa mọi bản ghi của model không?
6. Một script gọi `Model.save()` có tự nhận đầy đủ validation từ form và chính sách sở hữu của view không? Cần bố trí các quy tắc ấy ở đâu?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Chưa đủ.** Authentication xác định danh tính, CSRF bảo vệ một loại yêu cầu giả mạo dựa trên cookie; quyền đối với bản ghi vẫn phải kiểm tra bằng phạm vi truy vấn và chính sách thao tác.
2. **Tối ưu truy vấn khác phân quyền.** `select_related()` tải quan hệ khóa ngoại cùng truy vấn để giảm lượt đọc; `filter()` mới giới hạn công việc theo owner. Bỏ bộ lọc làm đổi phạm vi dữ liệu dù quan hệ vẫn tải hiệu quả.
3. **Dự án thuộc tập lựa chọn hợp lệ của form và các trường đã qua validation.** Điều đó không chứng minh instance công việc ban đầu thuộc người dùng; view phải lấy instance từ `tasks_for(request.user)` trước khi bind form.
4. **Dùng khi cần bổ sung dữ kiện server trước lần lưu đầu**, như owner của dự án. Quan hệ nhiều-nhiều cần instance đã có khóa chính để ghi bảng nối, nên gọi `save_m2m()` sau `instance.save()`; ví dụ hiện tại chỉ có khóa ngoại nên không cần lời gọi đó.
5. **Không.** `obj=None` là câu hỏi ở mức model hoặc giao diện, chưa có bản ghi để xét owner. Vẫn phải giữ quyền model, giới hạn queryset và kiểm tra đối tượng khi có instance.
6. **Không.** `save()` không tự gọi `full_clean()` và không mang theo ngữ cảnh view. Dùng lớp nghiệp vụ chung nhận danh tính/phạm vi cho quy tắc truy cập, tổ chức validation tường minh và constraint cơ sở dữ liệu cho bất biến phù hợp; script hoặc tác vụ nền phải đi qua đường xử lý đã thiết kế.

</details>

## Checklist trước khi xuất bản

- [ ] `Task` suy ra chủ từ `Project.owner`; không có trường chủ sở hữu trùng lặp chưa được thiết kế đồng bộ.
- [ ] Quyết định `PROTECT` được giữ và tác động xóa tài khoản/dự án đã được mô tả rõ, không đổi sang xóa dây chuyền chỉ để bỏ lỗi.
- [ ] Các view cá nhân yêu cầu đăng nhập, bắt đầu từ selector cá nhân và không mở rộng queryset khi bộ lọc không hợp lệ.
- [ ] `ProjectForm` chỉ cho sửa `name`; owner của dự án mới được gán trên server từ `request.user`.
- [ ] `TaskForm` nhận `user` ở mọi nhánh tạo/sửa, GET/POST và giới hạn queryset của `project` theo đúng người đó.
- [ ] Instance cập nhật hoặc xóa được lấy trong queryset đã giới hạn; thao tác ghi chỉ xảy ra sau validation cần thiết.
- [ ] Xóa dùng POST, các form ghi có token CSRF, middleware bảo vệ còn bật và lỗi form được render trên form đã bind.
- [ ] Mã dự án lưu trong session được kiểm tra lại mỗi lần sử dụng; lựa chọn cũ không hợp lệ được bỏ hoặc yêu cầu chọn lại.
- [ ] Admin giữ giao quyền model với quyền đối tượng, lọc cả queryset lẫn khóa ngoại; phạm vi superuser ở admin khác phạm vi cá nhân đã được kiểm tra.
- [ ] Bộ kiểm thử fixture bao phủ vòng đời hợp lệ, POST rỗng, tập lựa chọn cá nhân và các hàng trong ma trận quyền; CSRF có kiểm thử riêng bật xác thực CSRF.
- [ ] Template giữ escape mặc định; log không chứa cookie phiên, mật khẩu hay toàn bộ dữ liệu form nhạy cảm.

## Tài liệu tham khảo

- [Django: Making queries](https://docs.djangoproject.com/en/stable/topics/db/queries/) — Tra cách lọc qua quan hệ và kết hợp QuerySet để giới hạn tập đối tượng trước khi xử lý.
- [Django: Creating forms from models](https://docs.djangoproject.com/en/stable/topics/forms/modelforms/) — Tra khai báo trường tường minh, validation của ModelForm, `commit=False` và `save_m2m()`.
- [Django: Using the authentication system](https://docs.djangoproject.com/en/stable/topics/auth/default/) — Tra `request.user`, yêu cầu đăng nhập, auth view và quyền model; phân biệt chúng với chính sách sở hữu do ứng dụng định nghĩa.
- [Django: How to use sessions](https://docs.djangoproject.com/en/stable/topics/http/sessions/) — Tra middleware, session backend và API `request.session` khi giữ trạng thái giao diện.
- [Django: The Django admin site](https://docs.djangoproject.com/en/stable/ref/contrib/admin/) — Tra `get_queryset()`, các hook `has_*_permission()`, trường chỉ đọc và `formfield_for_foreignkey()`.
- [Django: Testing tools](https://docs.djangoproject.com/en/stable/topics/testing/tools/) — Tra `TestCase`, test client, `force_login()`, `RequestFactory` và cách bật kiểm tra CSRF trong kiểm thử.
