# So sánh các nhánh trên cùng tính năng quản lý công việc có xác thực, quyền sở hữu, lưu dữ liệu và API

> **Trọng tâm bài học:** So sánh Django + DRF, Flask và FastAPI trên cùng hợp đồng quản lý công việc, từ danh tính đã xác thực đến quyền sở hữu, giao dịch và response. **Nguyên tắc cốt lõi:** Chỉ đánh giá chi phí phát triển hoặc vận hành sau khi các nhánh đáp ứng cùng yêu cầu; không coi mã ngắn hơn nhờ bỏ kiểm tra quyền hay bỏ commit là một lợi thế.

## Mục tiêu học tập

- Phân biệt trách nhiệm xác thực, giới hạn dữ liệu theo owner, validation và commit trong cả ba nhánh.
- Đối chiếu serializer/queryset, decorator/repository và schema/dependency trên cùng một lần tạo hoặc PATCH công việc.
- Thiết kế ca kiểm thử dùng tài khoản giả để kiểm chứng quyền sở hữu, trường bị bỏ qua và độ bền dữ liệu.
- Chỉ ra khác biệt giữa hành vi runtime, schema API và các mặc định ép kiểu hoặc mã lỗi của framework.
- Lập quyết định chọn nhánh có căn cứ vào nhu cầu quản trị, hợp đồng API, năng lực nhóm và chi phí phát hành.

So sánh framework bằng một route trả về `Hello` thường dẫn đến kết luận sai: nhánh nào viết ít dòng hơn thì có vẻ tốt hơn. Một ứng dụng thật còn phải biết người dùng là ai, giới hạn dữ liệu theo chủ sở hữu, lưu thay đổi bền vững và trả lỗi nhất quán. Chỉ khi giữ nguyên những yêu cầu đó, việc so sánh mới phản ánh phần việc framework làm hộ và phần việc nhóm phải tự duy trì.

Trong phạm vi xây dựng và phát hành ứng dụng Python, bài này chọn ba nhánh đại diện để triển khai cùng một lát cắt nghiệp vụ:

- **Django + Django REST framework (DRF):** khai thác bộ công cụ tích hợp và các quy ước cho ứng dụng nhiều dữ liệu.
- **Flask + SQLAlchemy:** lắp ghép những thành phần cần thiết quanh một lớp HTTP nhỏ.
- **FastAPI + Pydantic + SQLAlchemy:** mô tả giao diện API bằng kiểu dữ liệu và dependency.

Đây không phải bảng xếp hạng mọi framework Python. Mục tiêu là thấy rõ chi phí tích hợp, ranh giới bảo mật, kiểm thử và vận hành trên **cùng một tính năng**. Ví dụ dùng cú pháp SQLAlchemy 2.x và Pydantic 2.x; khi tạo dự án, cần khóa các phiên bản tương thích trong môi trường riêng và kiểm tra bằng bộ kiểm thử của dự án, không ghép tùy ý ví dụ thuộc nhiều thế hệ thư viện.

## 1. Chốt bài toán trước khi chọn framework

Ứng dụng cho phép mỗi người dùng quản lý danh sách công việc cá nhân. Một công việc có tiêu đề và trạng thái hoàn tất; chưa có chia sẻ nhóm, nhãn, tệp đính kèm hay phân quyền quản trị qua API này.

### Hợp đồng dữ liệu

| Trường | Ý nghĩa | Ai quyết định? |
|---|---|---|
| `id` | Định danh số nguyên của công việc | Cơ sở dữ liệu |
| `owner_id` | Tài khoản sở hữu công việc, bắt buộc tồn tại | Máy chủ, từ danh tính đã xác thực |
| `title` | Chuỗi đã bỏ khoảng trắng hai đầu, dài từ 1 đến 200 ký tự | Người dùng gửi, máy chủ kiểm tra |
| `completed` | Giá trị boolean, mặc định `false` khi tạo | Người dùng được phép thay đổi |

API chỉ công khai `id`, `title`, `completed`. Người dùng không cần gửi hoặc nhận `owner_id` để thao tác công việc của chính mình. Việc không xuất trường này không thay thế kiểm tra quyền ở máy chủ.

### Hợp đồng HTTP

| Thao tác | Endpoint | Thành công | Điều kiện chính |
|---|---|---|---|
| Liệt kê | `GET /api/tasks/` | `200`, mảng công việc theo `id` tăng dần | Chỉ dữ liệu của người đang đăng nhập |
| Tạo | `POST /api/tasks/` | `201`, một công việc | Có `title`; bỏ `completed` thì nhận `false` |
| Xem | `GET /api/tasks/{id}/` | `200`, một công việc | Bản ghi thuộc người đang đăng nhập |
| Sửa một phần | `PATCH /api/tasks/{id}/` | `200`, một công việc | Chỉ đổi trường được gửi |
| Xóa | `DELETE /api/tasks/{id}/` | `204`, không có body | Bản ghi thuộc người đang đăng nhập |

Ví dụ dữ liệu tạo và kết quả, không phải thông tin tài khoản thật:

```json
{"title": "Chuẩn bị bản phát hành", "completed": false}
```

```json
{"id": 12, "title": "Chuẩn bị bản phát hành", "completed": false}
```

Các nhánh cùng tuân thủ những quy tắc sau:

1. Mọi endpoint nghiệp vụ đều yêu cầu danh tính hợp lệ.
2. Không có danh tính hợp lệ thì trả `401`; không coi một header chứa ID tài khoản là bằng chứng đăng nhập.
3. Với endpoint chi tiết, bản ghi không tồn tại và bản ghi không thuộc người dùng đều trả `404`. Chính sách này tránh xác nhận sự tồn tại của dữ liệu riêng qua API.
4. Body phải là JSON object. Chỉ cho phép `title`, `completed`; không chấp nhận trường lạ. `null` không phải giá trị hợp lệ cho hai trường này.
5. `PATCH` phải có ít nhất một trường và không dùng giá trị mặc định để ghi đè trường bị bỏ qua.
6. Chỉ trả thành công sau khi thao tác ghi đã được commit. Lưu trong biến toàn cục hoặc dictionary không được tính là lưu dữ liệu bền vững.

Để làm rõ phần cốt lõi, mã minh họa liệt kê toàn bộ công việc trong bộ dữ liệu học tập nhỏ. Đây **không phải** thiết kế danh sách không giới hạn cho production. Trước khi mở cho dữ liệu thật, cả ba nhánh phải bổ sung cùng chính sách phân trang, giới hạn kích thước request và giới hạn tài nguyên. Không bật phân trang cho riêng một nhánh rồi đem kết quả ra so sánh trực tiếp.

### Điều gì phải giống, điều gì có thể khác?

Hợp đồng nghiệp vụ phải giống nhau, nhưng mặc định thư viện có thể khác. Ví dụ dưới đây giữ lỗi body hợp lệ về cú pháp nhưng sai quy tắc ở `400` cho DRF/Flask và `422` cho FastAPI. Đây là khác biệt được ghi nhận, không phải một nhánh bỏ kiểm tra. Nếu thay thế backend mà client yêu cầu HTTP giống tuyệt đối, phải thêm lớp chuyển đổi lỗi và kiểm thử schema lỗi; không chỉ đổi số status.

JSON sai cú pháp, media type không hỗ trợ và ID không chuyển được thành số còn có thể đi qua các bộ xử lý lỗi riêng của framework. Cần quyết định chính sách chung trước khi công bố API ổn định.

## 2. Tách xác thực khỏi quyền sở hữu

**Xác thực** trả lời “request này đại diện cho tài khoản nào?”. **Phân quyền** trả lời “tài khoản đó có được thao tác bản ghi này không?”. Người đã đăng nhập không mặc nhiên được đọc mọi công việc.

```mermaid
flowchart TD
    A["Request"] --> B{"Danh tính đã được kiểm chứng?"}
    B -->|Không| C["401 và không đọc hoặc ghi dữ liệu nghiệp vụ"]
    B -->|Có| D{"Body hợp lệ nếu thao tác cần body?"}
    D -->|Không| E["400 hoặc 422 theo hợp đồng đã ghi nhận"]
    D -->|Có| F["Mở đơn vị công việc và giới hạn theo owner"]
    F --> G{"Bản ghi chi tiết thuộc owner?"}
    G -->|Không| H["404 và không thay đổi dữ liệu"]
    G -->|Có hoặc tạo mới| I["Đọc hoặc áp dụng thay đổi được cho phép"]
    I --> J["Hoàn tất giao dịch trước response"]
    J --> K["DTO công khai chỉ gồm id, title, completed"]
    K --> L["Response thành công"]
```

Sơ đồ mô tả các ranh giới trách nhiệm, không cam kết thứ tự nội bộ mọi hook của framework. Với danh sách, điều kiện owner được áp dụng ngay trong truy vấn; với tạo mới, máy chủ gắn owner từ danh tính thay vì tìm một bản ghi chi tiết có sẵn.

Để không biến bài so sánh thành ba hệ thống đăng nhập khác nhau, giả định dự án đã có bộ xác thực Bearer token được kiểm chứng. Nó kiểm tra token, thời hạn và các điều kiện áp dụng của cơ chế đã chọn, ánh xạ về tài khoản nội bộ đang hoạt động, rồi cung cấp ID ổn định. Nếu dùng token tự chứa, việc đọc payload đơn thuần không phải kiểm chứng token; nếu dùng token opaque, phải kiểm tra trạng thái trong nơi lưu tin cậy.

Các tên sau là **điểm tích hợp của dự án**, không phải API có sẵn của framework:

| Nhánh | Điểm tích hợp | Cam kết bắt buộc |
|---|---|---|
| DRF | `ProjectBearerAuthentication` | Trả `(user, auth)` với tài khoản hợp lệ hoặc từ chối; khai báo challenge Bearer |
| Flask | `require_identity` | Decorator từ chối request chưa xác thực, chỉ đặt `g.identity` sau khi kiểm chứng |
| FastAPI | `require_identity` | Dependency trả `Principal` đã kiểm chứng hoặc phát sinh lỗi `401` |

Adapter DRF cần triển khai `authenticate_header()` trả về `Bearer` để đáp ứng chính sách `401` của bài. Nếu dùng cơ chế xác thực khác, DRF có thể trả `403` cho một số trường hợp chưa xác thực. Không suy ra mã lỗi chỉ từ `IsAuthenticated`. Xem quy tắc trong [tài liệu xác thực DRF](https://www.django-rest-framework.org/api-guide/authentication/).

Bài không cung cấp endpoint đăng nhập, cấp token hay mã lưu mật khẩu. Không có adapter hoàn chỉnh thì các đoạn mã dưới đây **chưa phải ứng dụng có thể triển khai**. Không thay phần còn thiếu bằng “luôn trả người dùng số 1”. Dùng thư viện xác thực được duy trì, cấu hình HTTPS, không ghi token vào log và kiểm thử đường từ chối truy cập. Nếu đổi sang cookie session, phải thiết kế lại các yêu cầu CSRF và thuộc tính cookie; CORS không thay thế xác thực hoặc CSRF.

### Một hàm kiểm tra nghiệp vụ dùng chung

Hàm thuần dưới đây giúp ba nhánh có cùng quy tắc đầu vào, thay vì vô tình so sánh ba chế độ ép kiểu khác nhau. `id` và `owner_id` không nằm trong danh sách cho phép, kể cả khi người dùng gửi đúng ID của mình.

```python
# common_contract.py — mã minh họa dùng cho cả ba nhánh

def clean_task_input(raw, *, partial=False):
    if not isinstance(raw, dict):
        raise ValueError("Body phải là JSON object")

    allowed = {"title", "completed"}
    if set(raw) - allowed:
        raise ValueError("Body có trường không được phép")
    if partial and not raw:
        raise ValueError("PATCH cần ít nhất một trường")
    if not partial and "title" not in raw:
        raise ValueError("Thiếu title")

    result = {}
    if "title" in raw:
        title = raw["title"]
        if not isinstance(title, str):
            raise ValueError("title phải là chuỗi")
        title = title.strip()
        if not 1 <= len(title) <= 200:
            raise ValueError("title phải dài từ 1 đến 200 ký tự")
        result["title"] = title

    if "completed" in raw:
        if type(raw["completed"]) is not bool:
            raise ValueError("completed phải là boolean")
        result["completed"] = raw["completed"]

    return result
```

Hàm không tự thêm `completed=False`: giá trị mặc định chỉ áp dụng khi tạo, còn PATCH phải giữ nguyên trường không gửi. `false`, `null` và trường bị bỏ qua là ba tình huống khác nhau. Quy tắc độ dài ở đây đếm ký tự theo `len()` của Python, không cam kết đếm cụm ký tự hiển thị trên màn hình.

## 3. Nhánh Django + DRF: tận dụng một trục tích hợp có sẵn

Nhánh này dùng Django ORM, migration và hệ thống người dùng của Django; DRF cung cấp serializer, viewset và router cho API. Điểm cần đánh giá không chỉ là số dòng view mà là liệu dự án có hưởng lợi từ một hệ thống dữ liệu, quản trị và tài khoản thống nhất hay không. [Tài liệu Django](https://docs.djangoproject.com/en/5.2/) mô tả các thành phần ORM, migration, auth, admin và kiểm thử trong cùng hệ sinh thái.

### Model và serializer

```python
# tasks/models.py
from django.conf import settings
from django.db import models


class Task(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="tasks",
    )
    title = models.CharField(max_length=200)
    completed = models.BooleanField(default=False)

    class Meta:
        indexes = [models.Index(fields=["owner", "id"])]
```

Khóa ngoại không cho phép công việc mồ côi. Chính sách `CASCADE` ở nhánh này nghĩa là xóa tài khoản cũng xóa các công việc qua cơ chế xóa của Django. Đây là quyết định nghiệp vụ cần ghi rõ; hệ thống cần lưu lịch sử hoặc khôi phục tài khoản có thể phải chọn cách khác. Trong bài, vòng đời xóa tài khoản không được công khai qua API công việc.

```python
# tasks/serializers.py
from rest_framework import serializers
from common_contract import clean_task_input
from .models import Task


class TaskSerializer(serializers.ModelSerializer):
    class Meta:
        model = Task
        fields = ["id", "title", "completed"]
        read_only_fields = ["id"]

    def to_internal_value(self, data):
        try:
            cleaned = clean_task_input(data, partial=self.partial)
        except ValueError as exc:
            raise serializers.ValidationError(
                {"detail": str(exc)}
            ) from exc
        return super().to_internal_value(cleaned)
```

Serializer khai báo rõ các trường đầu ra và chỉ nhận những trường được cho phép. Hàm kiểm tra chung chạy trước bước chuyển đổi mặc định để không chấp nhận chuỗi thay cho boolean hoặc số thay cho tiêu đề. Mã giả định API JSON, không mở thêm parser biểu mẫu trong cấu hình bên dưới.

### Viewset: thu hẹp dữ liệu ngay tại queryset

```python
# tasks/views.py
from rest_framework import mixins, viewsets
from rest_framework.parsers import JSONParser
from rest_framework.permissions import IsAuthenticated
from project.auth import ProjectBearerAuthentication  # adapter bắt buộc
from .models import Task
from .serializers import TaskSerializer


class TaskViewSet(
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    authentication_classes = [ProjectBearerAuthentication]
    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser]
    serializer_class = TaskSerializer
    pagination_class = None  # chỉ cho bộ dữ liệu học tập nhỏ
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        return Task.objects.filter(owner=self.request.user).order_by("id")

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)
```

```python
# project/urls.py — phần route liên quan
from django.urls import include, path
from rest_framework.routers import SimpleRouter
from tasks.views import TaskViewSet

router = SimpleRouter()
router.register("tasks", TaskViewSet, basename="task")
urlpatterns = [path("api/", include(router.urls))]
```

`get_queryset()` không chỉ phục vụ danh sách. Các thao tác lấy chi tiết, PATCH và DELETE mặc định của generic view cũng tìm đối tượng trong queryset đã thu hẹp. Vì vậy người dùng chỉ có thể thao tác công việc nằm trong tập của mình. DRF mô tả mẫu lọc theo người dùng hiện tại trong [hướng dẫn filtering](https://www.django-rest-framework.org/api-guide/filtering/).

Hai điểm cần đọc kỹ:

- `IsAuthenticated` bảo vệ cửa vào nhưng **không tự tạo quy tắc owner**. Việc đó nằm ở `get_queryset()` và `perform_create()`.
- Chỉ thêm object permission chưa đủ cho danh sách: không được giả định framework sẽ gọi kiểm tra quyền từng đối tượng trong mọi response list. Với thao tác tạo, cần gắn owner từ request ở phía máy chủ. Xem các giới hạn này trong [tài liệu permissions](https://www.django-rest-framework.org/api-guide/permissions/).

Nhánh này cố ý không hỗ trợ PUT để giữ đúng hợp đồng sửa một phần. Việc khai báo mixin update mà không hạn chế method sẽ mở rộng API so với yêu cầu ban đầu.

### Phần việc còn phải tích hợp

Cần khai báo app và DRF trong settings, cấu hình cơ sở dữ liệu, áp dụng migration, tích hợp xác thực, rồi chạy test. Model không tự xuất hiện trong cơ sở dữ liệu chỉ vì lớp Python đã được viết. Khi phát sinh thao tác ghi nhiều bảng, ví dụ thêm nhật ký thay đổi, phải đặt chúng trong cùng `transaction.atomic()` nếu yêu cầu cùng thành công hoặc cùng thất bại.

**Đổi lại:** nhiều hành vi được thực hiện theo quy ước của DRF, nên ít mã route hơn. Người bảo trì phải hiểu vòng đời serializer, queryset và hook; một custom action tự truy vấn lại `Task.objects` mà bỏ bộ lọc owner sẽ không được bảo vệ chỉ nhờ viewset có `get_queryset()`.

## 4. Lớp lưu trữ SQLAlchemy dùng cho Flask và FastAPI

Để tách ảnh hưởng của framework HTTP khỏi ORM, hai nhánh sau dùng cùng mô hình và repository đồng bộ. Django dùng ORM riêng; không cố làm cho ba dự án chia sẻ trực tiếp lớp model.

```python
# storage.py — SQLAlchemy 2.x
from sqlalchemy import Boolean, ForeignKey, Index, String, select
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Account(Base):
    __tablename__ = "app_user"
    id: Mapped[int] = mapped_column(primary_key=True)


class Task(Base):
    __tablename__ = "task"
    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("app_user.id"))
    title: Mapped[str] = mapped_column(String(200))
    completed: Mapped[bool] = mapped_column(Boolean, default=False)
    __table_args__ = (Index("ix_task_owner_id_id", "owner_id", "id"),)


def task_data(task):
    return {
        "id": task.id,
        "title": task.title,
        "completed": task.completed,
    }


class TaskNotFound(LookupError):
    pass


class TaskStore:
    def __init__(self, session):
        self.session = session

    def list_owned(self, owner_id):
        stmt = select(Task).where(Task.owner_id == owner_id).order_by(Task.id)
        return [task_data(task) for task in self.session.scalars(stmt)]

    def require_owned(self, owner_id, task_id):
        stmt = select(Task).where(
            Task.id == task_id,
            Task.owner_id == owner_id,
        )
        task = self.session.scalar(stmt)
        if task is None:
            raise TaskNotFound()
        return task

    def create(self, owner_id, data):
        task = Task(
            owner_id=owner_id,
            title=data["title"],
            completed=data.get("completed", False),
        )
        self.session.add(task)
        self.session.flush()
        return task_data(task)

    def patch(self, owner_id, task_id, data):
        task = self.require_owned(owner_id, task_id)
        for field in ("title", "completed"):
            if field in data:
                setattr(task, field, data[field])
        self.session.flush()
        return task_data(task)

    def delete(self, owner_id, task_id):
        task = self.require_owned(owner_id, task_id)
        self.session.delete(task)
        self.session.flush()
```

`Mapped[int]` không có `Optional` thể hiện cột `owner_id` bắt buộc trong mô hình này. `Account` chỉ minh họa bảng tài khoản nội bộ phục vụ khóa ngoại, không phải hệ thống tài khoản hoàn chỉnh. Adapter xác thực phải ánh xạ danh tính bên ngoài sang bản ghi nội bộ có thật; không lấy tùy tiện claim dạng chuỗi để gán vào khóa ngoại số nguyên.

SQLAlchemy không tự chọn công cụ migration cho dự án. Cần quản lý schema bằng migration được rà soát, chẳng hạn Alembic. `String(200)` cũng không bảo đảm mọi hệ quản trị đều thực thi giới hạn độ dài giống nhau; kiểm tra ở biên ứng dụng vẫn bắt buộc. Nếu có đường ghi ngoài API, phải áp dụng quy tắc nghiệp vụ hoặc constraint phù hợp cho đường đó.

### Ranh giới giao dịch

```python
# database.py — dùng chung cho hai nhánh SQLAlchemy
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

engine = create_engine(os.environ["DATABASE_URL"])
SessionLocal = sessionmaker(bind=engine)
```

`DATABASE_URL` được cung cấp qua cấu hình triển khai, không chép thông tin đăng nhập cơ sở dữ liệu vào repository. Schema phải được tạo bằng migration trước khi nhận request. Dùng cùng hệ quản trị, schema và bộ dữ liệu khi đo hai nhánh; nếu dùng SQLite cho học tập, cần bảo đảm khóa ngoại thực sự được bật và dữ liệu được lưu trên tệp/volume bền vững. Không dùng database trong bộ nhớ để kết luận khả năng lưu sau khởi động lại.

Repository gọi `flush()` để gửi thay đổi và lấy ID, nhưng **flush chưa phải commit**. Route sở hữu giao dịch bằng `with SessionLocal.begin() as session:` hoặc `with session.begin():`. Khi ra khỏi block thành công, giao dịch mới commit; nếu lỗi thì rollback. Chỉ trả response thành công sau khi block đã kết thúc. Đây là cách phân chia trách nhiệm dựa trên [hướng dẫn giao dịch SQLAlchemy](https://docs.sqlalchemy.org/en/20/orm/session_transaction.html).

Repository trả dictionary trong lúc session còn mở, thay vì đưa ORM object ra ngoài rồi mới truy cập thuộc tính đã hết hạn hoặc lazy-load. Không dùng chung một `Session` toàn cục cho nhiều request; vòng đời session phải gắn với một đơn vị công việc, như [Session Basics](https://docs.sqlalchemy.org/en/20/orm/session_basics.html) giải thích.

## 5. Nhánh Flask: nhìn rõ những phần phải lắp ghép

Ví dụ dưới đây giả định `project.auth.require_identity` đã hoàn chỉnh. Sau xác thực, `g.identity.id` là ID tài khoản nội bộ. Lỗi JSON sai cú pháp hoặc sai content type vẫn do lớp xử lý request đảm nhiệm; lỗi quy tắc nghiệp vụ được chuyển thành JSON `400`.

```python
# flask_app.py
from flask import Flask, g, jsonify, request
from common_contract import clean_task_input
from database import SessionLocal
from project.auth import require_identity  # adapter bắt buộc
from storage import TaskNotFound, TaskStore, task_data


class InvalidTaskInput(Exception):
    pass


def read_input(*, partial=False):
    raw = request.get_json()
    try:
        return clean_task_input(raw, partial=partial)
    except ValueError as exc:
        raise InvalidTaskInput(str(exc)) from exc


def create_app():
    app = Flask(__name__)

    @app.errorhandler(InvalidTaskInput)
    def invalid_input(exc):
        return jsonify({"detail": str(exc)}), 400

    @app.errorhandler(TaskNotFound)
    def task_not_found(exc):
        return jsonify({"detail": "Không tìm thấy công việc"}), 404

    @app.route("/api/tasks/", methods=["GET", "POST"])
    @require_identity
    def task_collection():
        owner_id = g.identity.id
        if request.method == "POST":
            payload = read_input()
            with SessionLocal.begin() as session:
                result = TaskStore(session).create(owner_id, payload)
            return jsonify(result), 201

        with SessionLocal.begin() as session:
            result = TaskStore(session).list_owned(owner_id)
        return jsonify(result)

    @app.route("/api/tasks/<int:task_id>/", methods=["GET", "PATCH", "DELETE"])
    @require_identity
    def task_detail(task_id):
        owner_id = g.identity.id
        payload = read_input(partial=True) if request.method == "PATCH" else None

        with SessionLocal.begin() as session:
            store = TaskStore(session)
            if request.method in ("GET", "HEAD"):
                result = task_data(store.require_owned(owner_id, task_id))
            elif request.method == "PATCH":
                result = store.patch(owner_id, task_id, payload)
            else:
                store.delete(owner_id, task_id)
                result = None

        if request.method == "DELETE":
            return "", 204
        return jsonify(result)

    return app
```

Ở nhánh này, route cho thấy trực tiếp: đọc request, kiểm tra dữ liệu, lấy danh tính, mở giao dịch, gọi nghiệp vụ và tạo response. Repository giữ quy tắc owner cho cả xem, sửa và xóa nên các route không phải tự viết lại điều kiện SQL.

Application factory cho phép tạo app với cấu hình khác nhau khi test và triển khai. Nếu dùng extension như Flask-SQLAlchemy thay cho `SessionLocal` ở đây, cần tuân theo vòng đời extension, không dùng lẫn hai mô hình quản lý session mà không có chủ đích. Mẫu factory và cách khởi tạo extension được mô tả trong [tài liệu Flask](https://flask.palletsprojects.com/en/stable/patterns/appfactories/).

**Chi phí lắp ghép thực tế:** lựa chọn và tích hợp xác thực, validation, migration, schema API, error handler, logging và cấu hình. Flask không làm mất nhu cầu những thành phần này. Việc chúng không nằm trong phần lõi cho phép nhóm chọn ít hơn, nhưng cũng khiến nhóm sở hữu nhiều quyết định hơn.

Ví dụ chỉ chuyển hai lỗi nghiệp vụ đã biết. Khi hoàn thiện API, cần thống nhất JSON cho lỗi HTTP khác, giới hạn request và lỗi ngoài dự kiến; không trả stack trace hoặc chi tiết kết nối cơ sở dữ liệu cho client. Không bắt mọi exception rồi chuyển thành `200` hay `400`: lỗi hạ tầng không phải lỗi người dùng nhập liệu.

## 6. Nhánh FastAPI: đưa hợp đồng API vào kiểu dữ liệu và dependency

Nhánh này vẫn dùng `TaskStore` và cơ sở dữ liệu đồng bộ ở trên. Sự khác nhau chủ yếu nằm ở khai báo request/response và cách truyền danh tính, session vào endpoint.

### Schema đầu vào và đầu ra

```python
# schemas.py — Pydantic 2.x
from typing import ClassVar
from pydantic import BaseModel, ConfigDict, model_validator
from common_contract import clean_task_input


class TaskInputBase(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    partial: ClassVar[bool] = False

    @model_validator(mode="before")
    @classmethod
    def check_business_input(cls, value):
        return clean_task_input(value, partial=cls.partial)


class TaskCreate(TaskInputBase):
    title: str
    completed: bool = False


class TaskPatch(TaskInputBase):
    partial: ClassVar[bool] = True
    title: str | None = None
    completed: bool | None = None


class TaskOut(BaseModel):
    id: int
    title: str
    completed: bool
```

`TaskPatch` dùng mặc định `None` để biểu diễn trường không bắt buộc ở lớp Python, nhưng validator chạy trước vẫn từ chối **giá trị `null` được gửi rõ ràng** theo hợp đồng chung. Đây là lý do không được nhìn mỗi chú thích `str | None` rồi kết luận API cho phép xóa tiêu đề bằng null. Trong một API công bố cho client khác, cần bổ sung mô tả/schema tùy chỉnh hoặc thiết kế kiểu PATCH thích hợp để OpenAPI phản ánh chính xác giới hạn này.

`extra="forbid"` và strict mode là lựa chọn chủ động; không nên giả định mọi cấu hình Pydantic mặc định đều từ chối trường lạ hoặc ép kiểu theo cùng một cách. Tham khảo [mô hình dữ liệu Pydantic](https://pydantic.dev/docs/validation/latest/concepts/models/).

### Dependency và route

```python
# fastapi_app.py
from dataclasses import dataclass
from typing import Annotated
from fastapi import Depends, FastAPI, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from database import SessionLocal
from project.auth import require_identity  # adapter bắt buộc
from schemas import TaskCreate, TaskOut, TaskPatch
from storage import TaskNotFound, TaskStore, task_data


@dataclass(frozen=True)
class Principal:
    id: int


# require_identity phải trả Principal tương ứng.
# Trong dự án thật, đặt kiểu Principal ở module dùng chung với adapter auth.
def get_db():
    with SessionLocal() as session:
        yield session


DB = Annotated[Session, Depends(get_db)]
Identity = Annotated[Principal, Depends(require_identity)]
app = FastAPI()


@app.exception_handler(TaskNotFound)
async def task_not_found(request: Request, exc: TaskNotFound):
    return JSONResponse(
        status_code=404,
        content={"detail": "Không tìm thấy công việc"},
    )


@app.get("/api/tasks/", response_model=list[TaskOut])
def list_tasks(db: DB, identity: Identity):
    with db.begin():
        result = TaskStore(db).list_owned(identity.id)
    return result


@app.post("/api/tasks/", response_model=TaskOut, status_code=201)
def create_task(payload: TaskCreate, db: DB, identity: Identity):
    with db.begin():
        result = TaskStore(db).create(identity.id, payload.model_dump())
    return result


@app.get("/api/tasks/{task_id}/", response_model=TaskOut)
def get_task(task_id: int, db: DB, identity: Identity):
    with db.begin():
        result = task_data(TaskStore(db).require_owned(identity.id, task_id))
    return result


@app.patch("/api/tasks/{task_id}/", response_model=TaskOut)
def patch_task(task_id: int, payload: TaskPatch, db: DB, identity: Identity):
    changes = payload.model_dump(exclude_unset=True)
    with db.begin():
        result = TaskStore(db).patch(identity.id, task_id, changes)
    return result


@app.delete("/api/tasks/{task_id}/", status_code=204)
def delete_task(task_id: int, db: DB, identity: Identity):
    with db.begin():
        TaskStore(db).delete(identity.id, task_id)
    return Response(status_code=204)
```

Dependency `get_db()` ở đây chỉ tạo và đóng session; route commit giao dịch bằng block `begin()` trước khi trả về. Không đẩy commit xuống phần sau `yield` rồi cho rằng đã có thể báo thành công từ trước. Adapter xác thực trong ví dụ không được dùng chính session này để mở một giao dịch khác trước block `begin()`; nếu muốn chia sẻ session cho auth và nghiệp vụ, phải thiết kế lại một ranh giới giao dịch bao trùm, tránh lồng `begin()` ngoài ý muốn.

FastAPI cho phép tái sử dụng việc lấy người dùng hiện tại qua dependency thay vì tự đọc token ở từng endpoint, như [hướng dẫn current user](https://fastapi.tiangolo.com/tutorial/security/get-current-user/) trình bày. Dependency injection giúp đặt điểm tích hợp nhưng không tự biết quy tắc owner của ứng dụng; điều kiện đó vẫn nằm trong repository.

`model_dump(exclude_unset=True)` bảo toàn ngữ nghĩa PATCH: chỉ có trường được gửi mới đi xuống repository. Không dùng `model_dump()` thông thường cho PATCH rồi vô tình ghi các giá trị mặc định. Xem [hướng dẫn cập nhật một phần](https://fastapi.tiangolo.com/tutorial/body-updates/).

### Vì sao endpoint dùng `def` chứ không phải `async def`?

Lớp truy cập cơ sở dữ liệu trong ví dụ là đồng bộ. Không chỉ đổi từ khóa thành `async def` trong khi vẫn gọi I/O đồng bộ trực tiếp trên event loop. Nếu cần mô hình bất đồng bộ, phải xem lại driver, `AsyncSession`, cách quản lý giao dịch và dependency tương ứng. Không chia sẻ một session cho nhiều tác vụ chạy đồng thời.

Lợi thế cần kiểm chứng ở nhánh này là hợp đồng API có kiểu, tài liệu schema và việc lắp dependency rõ ràng. Không có cơ sở kết luận ứng dụng CRUD sẽ nhanh hơn chỉ vì framework hỗ trợ ASGI; truy vấn, pool kết nối, cách xác thực và thời gian chờ cơ sở dữ liệu vẫn có thể là nút thắt.

## 7. Đặt ba nhánh cạnh nhau theo trách nhiệm

| Trách nhiệm | Django + DRF | Flask + SQLAlchemy | FastAPI + SQLAlchemy |
|---|---|---|---|
| Đăng ký endpoint | Router và viewset | Decorator route | Decorator và tham số có kiểu |
| Dữ liệu request | Serializer, thêm quy tắc chung | Đọc JSON, gọi validator rõ ràng | Pydantic model, thêm validator |
| Xác thực | Authentication class và permission | Decorator/middleware đã tích hợp | Dependency đã tích hợp |
| Quyền sở hữu | Queryset theo user, owner khi tạo | Repository nhận owner từ identity | Cùng repository nhận owner từ dependency |
| Lưu trữ | Django ORM | SQLAlchemy | SQLAlchemy |
| Quản lý schema | Migration của Django | Cần tích hợp công cụ migration | Cần tích hợp công cụ migration |
| Response | Serializer | Dictionary và `jsonify` | Response model |
| Giao dịch mẫu | ORM cho CRUD đơn giản; atomic khi ghép nhiều ghi | Block session do route sở hữu | Block session do route sở hữu |
| Quản trị dữ liệu nội bộ | Có thể tận dụng Django admin, phải cấu hình quyền riêng | Cần chọn hoặc xây thêm | Cần chọn hoặc xây thêm |
| Hợp đồng API có thể đọc bằng máy | Cấu hình/tích hợp schema phù hợp | Cần chọn cơ chế schema | Sinh schema từ khai báo kiểu, vẫn phải kiểm tra độ chính xác |

Không nên lấy route ngắn của DRF so với toàn bộ repository của Flask rồi kết luận DRF không có logic lưu trữ. Logic đó được đóng gói trong ORM, serializer và mixin. Ngược lại, số dòng tường minh của Flask không tự chứng minh ứng dụng dễ bảo trì hơn; nhóm vẫn phải giữ đúng chính sách qua các route mới.

Cũng không nên gộp “Django” và “DRF” thành cùng một gói. Trong phép so sánh này DRF là thành phần bổ sung để làm API. Tương tự, SQLAlchemy, bộ migration và bộ xác thực là những phần phải được khai báo trong dependency của hai nhánh còn lại.

### Theo dấu một lần PATCH

Giả sử tài khoản hiện tại sửa `completed` của công việc do chính mình sở hữu:

| Bước | Django + DRF | Flask | FastAPI |
|---|---|---|---|
| Danh tính | Authentication class đặt `request.user` | Decorator đặt `g.identity` | Dependency trả `identity` |
| Kiểm tra body | Serializer ở chế độ partial | `read_input(partial=True)` | `TaskPatch` và validator |
| Tìm bản ghi | `get_queryset()` đã lọc owner | `require_owned()` trong store | Cùng `require_owned()` trong store |
| Áp dụng thay đổi | Serializer update | Store chỉ gán trường được gửi | `exclude_unset` rồi store |
| Lưu | ORM ghi dữ liệu | Flush rồi commit khi hết block | Flush rồi commit khi hết block |
| Đầu ra | Serializer | Dictionary sang JSON | Kiểm tra/giới hạn bởi `TaskOut` |

Đây là đường đi phải xem khi review, không chỉ chữ ký endpoint.

## 8. Một bộ tiêu chí kiểm thử cho cả ba nhánh

Bộ test chung phải mô tả hành vi công khai, không phụ thuộc viewset, decorator hay dependency. Có thể viết adapter mỏng cho test client của từng framework để cùng một tập kịch bản chạy trên cả ba. Dùng tài khoản giả và database test độc lập; không dùng token hoặc dữ liệu người dùng thật.

### Ma trận chấp nhận

| Nhóm | Thiết lập/thao tác | Kết quả cần xác minh |
|---|---|---|
| Xác thực | Không có danh tính hợp lệ, gọi mỗi endpoint | Không đọc hoặc ghi dữ liệu; status theo hợp đồng xác thực |
| Tạo | Tài khoản A tạo chỉ với tiêu đề hợp lệ | `201`, owner trong DB là A, completed mặc định false |
| Chuẩn hóa | Tạo với khoảng trắng hai đầu tiêu đề | Response và DB cùng lưu tiêu đề đã chuẩn hóa |
| Validation | Tiêu đề rỗng, quá dài, null; completed sai kiểu | Bị từ chối, số bản ghi không tăng |
| Whitelist | Body chứa trường ngoài hợp đồng | Bị từ chối, không gán trường ngoài danh sách |
| Danh sách | A và B có công việc riêng | Danh sách A chỉ có dữ liệu A, đúng thứ tự |
| Chi tiết | A hỏi bản ghi B trong fixture kiểm thử | `404`, không có nội dung riêng của B |
| Sửa/xóa | A thao tác bản ghi B trong fixture kiểm thử | `404`, bản ghi B không đổi và không mất |
| PATCH | Chỉ gửi completed cho một bản ghi của A | Tiêu đề giữ nguyên; giá trị mới tồn tại trong DB |
| PATCH rỗng | Gửi object rỗng | Bị từ chối, không có thay đổi ngầm |
| Xóa | A xóa bản ghi của A | `204`, body rỗng, lần đọc sau là `404` |
| Bền vững | Tạo, đóng session, đọc bằng session mới | Dữ liệu vẫn còn, không lệ thuộc cache hoặc identity map |
| Rollback | Tạo lỗi ghi có kiểm soát trong DB test | Không báo thành công, không lưu nửa giao dịch |
| Hợp đồng response | Đọc và tạo thành công | Chỉ có các trường công khai, không có bí mật hoặc ORM metadata |

Không được chỉ kiểm tra status code. Test từ chối cập nhật phải kiểm tra thêm trạng thái cơ sở dữ liệu; test danh sách phải kiểm tra các ID hoặc nội dung trả về. Chỉ thấy `200` không chứng minh đã lọc owner.

Ví dụ sau là **mã giả kiểm thử hợp đồng**, không phải fixture có sẵn của ba framework:

```python
# client_for(account) trả adapter test client cùng giao diện get/post/patch/delete.
# Adapter chỉ dùng cơ chế giả lập danh tính trong môi trường test cô lập.

def test_task_lifecycle(client_for, account_a):
    client = client_for(account_a)
    created = client.post("/api/tasks/", json={"title": "Kiểm tra bản phát hành"})
    assert created.status_code == 201
    item = created.json()
    assert item["completed"] is False

    url = f"/api/tasks/{item['id']}/"
    changed = client.patch(url, json={"completed": True})
    assert changed.status_code == 200
    assert changed.json()["title"] == item["title"]
    assert changed.json()["completed"] is True

    removed = client.delete(url)
    assert removed.status_code == 204
    assert removed.content == b""
    assert client.get(url).status_code == 404
```

Giả lập danh tính giúp kiểm thử nghiệp vụ, nhưng không chứng minh bộ xác thực thật hoạt động. Cần thêm một lớp test tích hợp riêng cho adapter xác thực: danh tính hợp lệ, hết hạn, tài khoản không còn hoạt động và request không có thông tin đăng nhập. Không để chế độ giả lập test được bật bởi một header ở môi trường thật.

Kiểm tra độ bền có hai mức: đọc qua session khác chứng minh đã commit; dừng rồi khởi động lại tiến trình với cùng database/volume chứng minh không dùng nhầm nơi lưu tạm. Chạy riêng kiểm thử migration trên database trống và đường nâng cấp schema được hỗ trợ trước khi phát hành.

## 9. So sánh chi phí phát hành, không chỉ chi phí viết route

Một ứng dụng quản lý công việc thường cần cả lệnh quản trị: áp dụng migration, tạo dữ liệu thử, kiểm tra cấu hình hoặc nhập dữ liệu. Có thể đặt các lệnh này quanh cùng lớp nghiệp vụ/repository thay vì tự viết lại quy tắc owner và validation cho CLI. Với lệnh chạy không có request, phải cung cấp danh tính và phạm vi thao tác một cách tường minh; không mặc định có quyền quản trị chỉ vì nó là CLI.

Các điểm cần giữ ngang nhau khi đưa ba nhánh lên môi trường thử nghiệm:

- **Môi trường và phụ thuộc:** môi trường ảo riêng, dependency và phiên bản được khóa, cấu hình ngoài mã nguồn, không kèm secret trong image hay gói phân phối.
- **Schema:** migration được chạy như một bước phát hành có kiểm soát, không để mọi web worker cùng sửa schema lúc khởi động.
- **Máy chủ:** dùng máy chủ production phù hợp. Flask là framework WSGI theo [tài liệu chính thức](https://flask.palletsprojects.com/en/stable/); Django hỗ trợ cả WSGI và ASGI theo [hướng dẫn triển khai](https://docs.djangoproject.com/en/5.2/howto/deployment/). FastAPI được phục vụ qua máy chủ ASGI. Không dùng development server, debug hoặc autoreload cho lưu lượng thật.
- **Pool và số worker:** tổng kết nối tăng theo số tiến trình và cấu hình pool. Tăng worker không giới hạn có thể làm cạn kết nối DB thay vì tăng thông lượng.
- **Quan sát:** có request ID, thời gian xử lý, tỷ lệ lỗi và log đủ để điều tra; không log token, mật khẩu hay body nhạy cảm. Health check không thay thế kiểm thử quyền dữ liệu.
- **Tài nguyên:** timeout, giới hạn body, phân trang và chính sách cache phải tương đương. Response riêng tư không được vô tình đưa vào cache dùng chung giữa các tài khoản.

Nếu thêm gửi thông báo sau khi tạo công việc, không dùng `async def` như lời hứa tác vụ nền chắc chắn hoàn tất. Khi có yêu cầu không mất thông báo, cần cơ chế hàng đợi và giao nhận bền vững, cân nhắc outbox khi đồng bộ thay đổi DB với thông điệp. Không giữ một session của request để dùng lại trong worker nền; worker cần đơn vị công việc và giao dịch riêng.

### Nếu muốn đo hiệu năng

Đầu tiên xác nhận ba nhánh đều vượt qua cùng test nghiệp vụ. Sau đó giữ cố định hệ quản trị, dữ liệu, index, phần cứng, cấu hình worker, pool, logging và cách xác thực. Đo các thao tác đọc/ghi giống nhau với tỷ lệ giống nhau; ghi nhận latency theo phân vị, thông lượng, tỷ lệ lỗi, CPU, bộ nhớ và lượng kết nối DB.

Không so sánh một nhánh bỏ xác thực với nhánh kiểm chứng token thật. Không so sánh một nhánh chỉ flush với nhánh đã commit. Cũng không gọi “nhanh hơn” nếu response đã đổi schema, bỏ quyền sở hữu hoặc chỉ đọc cache trong khi nhánh khác đọc cơ sở dữ liệu. Bài này không đưa số benchmark giả định.

## 10. Rút quyết định từ yêu cầu của nhóm

Với đúng tính năng CRUD cá nhân ở trên, cả ba nhánh đều có thể đáp ứng. Quyết định hợp lý phụ thuộc phần tiếp theo của sản phẩm và năng lực vận hành, không phải tên framework.

| Bối cảnh dự án | Nhánh nên thử trước | Cần xác minh trước khi chốt |
|---|---|---|
| Ứng dụng nghiệp vụ sẽ có nhiều bảng, quản trị nội bộ và tài khoản thống nhất | Django + DRF | Quy tắc dữ liệu có hợp ORM/quy ước không; quyền admin tách khỏi API ra sao |
| Dịch vụ nhỏ cần gắn vào code Python hiện có, nhóm đã có thư viện auth và chuẩn vận hành | Flask | Ai sở hữu tích hợp validation, migration, tài liệu API và nâng cấp extension |
| API phục vụ nhiều client, coi hợp đồng kiểu dữ liệu và schema là sản phẩm quan trọng | FastAPI | Schema có phản ánh đúng runtime không; tổ chức dependency và DB sync/async ra sao |

Đây là gợi ý lựa chọn cho các giả định đã nêu, không phải kết luận framework nào chỉ làm được một loại sản phẩm. Không nên đổi framework đang vận hành tốt chỉ để rút ngắn vài route; chi phí migration, kiểm thử hồi quy và đào tạo cũng là chi phí sản phẩm.

Một cách đánh giá thực dụng là giao cùng lát cắt này cho các nhánh rồi ghi lại:

1. Những thành phần nào dùng khả năng sẵn có, những thành phần nào tự tích hợp?
2. Người mới có thể chỉ ra chính xác nơi xác thực, nơi lọc owner và nơi commit không?
3. Thêm một trường bắt buộc và một migration có cần sửa bao nhiêu lớp, test nào phát hiện chỗ thiếu?
4. Tạo một endpoint mới có dễ vô tình bỏ chính sách owner không?
5. Nhóm có thể nâng cấp dependency, phát hành và xử lý sự cố bằng quy trình sẵn có không?

Ví dụ, với một công cụ quản lý nội bộ sắp cần trang quản trị và nhiều quan hệ dữ liệu, có lý do chọn thử Django + DRF trước. Với API độc lập có nhiều client đã dùng schema để sinh SDK, FastAPI đáng thử trước. Nếu nhóm đã có một nền tảng Flask chuẩn hóa mọi phần lắp ghép, dùng lại nền tảng ấy có thể ít rủi ro hơn đưa thêm framework mới chỉ cho CRUD.

Điểm cốt lõi của phép so sánh là: **giữ nguyên xác thực, quyền sở hữu, độ bền dữ liệu và hợp đồng API; sau đó mới đánh giá trải nghiệm phát triển và vận hành**. Một nhánh ngắn hơn vì bỏ một trong những trách nhiệm đó chưa hoàn thành cùng bài toán.

## Sản phẩm mẫu: kiểm chứng cục bộ và hồ sơ chọn nhánh

### Kịch bản và sản phẩm bàn giao

Một nhóm đang thử lát cắt công việc trước khi chọn framework. Nhóm cần giao diện quản trị nội bộ và nhiều quan hệ dữ liệu, đã có kinh nghiệm Django, chưa có nền tảng Flask chuẩn hóa. Quyết định sơ bộ là **thử Django + DRF trước**, nhưng không loại hai nhánh còn lại chỉ vì tên framework. Hồ sơ so sánh phải chỉ ra cùng những điều kiện chấp nhận ở mục 8, nơi thực hiện mỗi trách nhiệm ở mục 7 và những tích hợp còn thiếu.

Để có một phép kiểm chứng chạy được mà không dựng bộ xác thực giả cho web, sản phẩm dưới đây kiểm tra trọn vòng đời **tại lớp hợp đồng và lưu trữ dùng chung cho Flask/FastAPI**: tạo → đọc từ session mới → sửa một phần → từ chối thao tác ngoài owner → rollback → xóa. Đầu vào là hai tài khoản fixture `101`, `202`, một công việc cho mỗi tài khoản và SQLite trên tệp tạm riêng. Các ID là dữ kiện test tin cậy, không đến từ header hay body của request.

Đặt nguyên vẹn hai khối mã `common_contract.py` và `storage.py` ở trên cùng thư mục với tệp `contract_demo.py` sau. Không cần `database.py`, biến `DATABASE_URL`, server web hoặc token thật. Mã dùng Python 3.10+ và SQLAlchemy 2.0; đây là cấu hình mẫu tách biệt, không thay lockfile của dự án.

```python
# contract_demo.py
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from common_contract import clean_task_input
from storage import Account, Base, TaskNotFound, TaskStore, task_data


def run_demo():
    with TemporaryDirectory(prefix="task-contract-") as folder:
        db_path = Path(folder) / "tasks.sqlite3"
        engine = create_engine("sqlite:///" + db_path.as_posix())

        @event.listens_for(engine, "connect")
        def enable_foreign_keys(connection, record):
            connection.execute("PRAGMA foreign_keys=ON")

        sessions = sessionmaker(bind=engine)
        try:
            # Chỉ tạo schema trực tiếp trong fixture cô lập này.
            Base.metadata.create_all(engine)
            with sessions.begin() as session:
                session.add_all([Account(id=101), Account(id=202)])

            with sessions.begin() as session:
                store = TaskStore(session)
                first = store.create(101, clean_task_input({"title": "  Soát bản phát hành  "}))
                second = store.create(202, clean_task_input({"title": "Việc của fixture B"}))

            with sessions.begin() as session:
                store = TaskStore(session)
                assert store.list_owned(101) == [first]
                assert store.list_owned(202) == [second]
                changes = clean_task_input({"completed": True}, partial=True)
                updated = store.patch(101, first["id"], changes)
                assert updated["title"] == "Soát bản phát hành"
                assert updated["completed"] is True

            # Chỉ kiểm thử bản ghi do chính fixture này tạo, không có dịch vụ ngoài.
            for action in ("require_owned", "patch", "delete"):
                try:
                    with sessions.begin() as session:
                        method = getattr(TaskStore(session), action)
                        args = (202, first["id"])
                        if action == "patch":
                            args += ({"completed": False},)
                        method(*args)
                except TaskNotFound:
                    pass
                else:
                    raise AssertionError(f"Thiếu giới hạn owner ở {action}")

            try:
                with sessions.begin() as session:
                    TaskStore(session).create(101, {"title": "Không được lưu"})
                    raise RuntimeError("Lỗi fixture trước commit")
            except RuntimeError as exc:
                assert str(exc) == "Lỗi fixture trước commit"

            with sessions.begin() as session:
                store = TaskStore(session)
                assert task_data(store.require_owned(101, first["id"])) == updated
                assert store.list_owned(101) == [updated]  # Không còn ghi thử bị rollback.
                assert store.list_owned(202) == [second]
                store.delete(101, first["id"])

            with sessions.begin() as session:
                store = TaskStore(session)
                assert store.list_owned(101) == []
                assert store.list_owned(202) == [second]

            return {"lifecycle": "PASS", "owner_boundary": "PASS", "rollback": "PASS"}
        finally:
            engine.dispose()


if __name__ == "__main__":
    print(json.dumps(run_demo(), ensure_ascii=False, sort_keys=True))
```

Trong một môi trường ảo riêng, có thể cài dependency mẫu rồi chạy chương trình như sau. Khi đưa vào dự án, giải quyết và khóa phiên bản cụ thể theo quy trình dependency của nhóm; không dùng khoảng phiên bản này thay lockfile.

```bash
python -m pip install "SQLAlchemy>=2.0,<2.1"
python contract_demo.py
```

Đầu ra **kỳ vọng** khi các assertion đều đạt:

```json
{"lifecycle": "PASS", "owner_boundary": "PASS", "rollback": "PASS"}
```

Đây là kiểm chứng lớp thấp, **không phải bằng chứng ba ứng dụng HTTP đã hoàn chỉnh hoặc adapter Bearer đã an toàn**. Đối với từng nhánh, chỉ đánh dấu hoàn thành sau khi chạy thêm ma trận HTTP mục 8 với test client tương ứng và test tích hợp bộ xác thực thật. Hồ sơ bàn giao mẫu tách rõ phạm vi như sau, không gán kết quả đo chưa có:

| Hạng mục | Bằng chứng phải thu | Trạng thái trong sản phẩm mẫu |
|---|---|---|
| Hợp đồng + repository SQLAlchemy | Đầu ra chương trình và assertion trên DB fixture | Có mã kiểm chứng; người học cần chạy trong môi trường riêng |
| HTTP Django + DRF | Serializer, queryset, route và ma trận test client | Có mã tích hợp; còn settings, migration và adapter xác thực |
| HTTP Flask/FastAPI | Route, error handler, schema và ma trận test client | Có mã tích hợp; còn môi trường DB, migration và adapter xác thực |
| Quyết định chọn nhánh | Nhu cầu admin, dữ liệu, kỹ năng và phần phải tự tích hợp | Thử Django + DRF trước theo giả định của kịch bản |

### Phân tích thiết kế và nhánh ngoại lệ

1. **Giữ lớp nghiệp vụ ổn định:** hai nhánh SQLAlchemy dùng cùng `TaskStore`, nên khác biệt HTTP không bị trộn với hai cách lọc owner hay commit khác nhau. Django dùng ORM riêng nhưng phải đạt cùng hành vi công khai, không sao chép model giữa các ORM.
2. **Đo sau ranh giới commit:** mỗi block kết thúc trước khi mở session đọc mới. Nhờ đó một giá trị chỉ còn trong identity map không thể làm phép kiểm chứng độ bền đạt giả.
3. **Cô lập danh tính test:** hai bản ghi `Account` chỉ là fixture cho khóa ngoại và kiểm thử phân quyền; chương trình không mở endpoint, không cấp token và không bổ sung cửa vào bỏ qua xác thực cho ứng dụng thật.
4. **Tách schema fixture khỏi migration triển khai:** `create_all()` chỉ khởi tạo DB tạm trống để ví dụ chạy được. Nó không kiểm chứng đường nâng cấp schema và không thay migration trong phát hành.

Nhánh ngoại lệ được thực hiện ngay trong chương trình: truy cập khác owner phải phát sinh `TaskNotFound`, còn lỗi có kiểm soát sau `flush()` phải khiến block rollback. Phiên đọc tiếp theo xác nhận dữ liệu của cả hai fixture không bị thay đổi ngoài yêu cầu. Nếu một assertion thất bại, dừng đánh giá hiệu năng và sửa hợp đồng hoặc ranh giới giao dịch trước; không bỏ assertion để tạo kết quả PASS.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chỉ có `IsAuthenticated` hoặc dependency đăng nhập rồi truy vấn mọi task | Danh tính hợp lệ chưa chứng minh quyền trên bản ghi; danh sách cũng có thể chứa dữ liệu ngoài owner | DRF lọc `get_queryset()` theo user và gắn owner trong `perform_create()`; SQLAlchemy truy vấn đồng thời `Task.id` và `Task.owner_id`. Kiểm chứng bằng hai tài khoản fixture |
| PATCH chỉ gửi `completed` nhưng tiêu đề bị thành `None` | Dump cả giá trị mặc định biến “không gửi” thành “ghi đè” | FastAPI dùng `model_dump(exclude_unset=True)`; DRF giữ chế độ partial; repository chỉ gán field xuất hiện trong dữ liệu đã kiểm tra |
| Trả `201` sau `flush()` rồi mới trông chờ một lớp khác commit | `flush()` chưa hoàn tất giao dịch, nên response có thể báo thành công cho thay đổi bị rollback | Route kết thúc `with SessionLocal.begin()` hoặc `with session.begin()` trước khi tạo response; đọc lại bằng session mới trong test |
| Một nhánh nhận `"false"` như boolean còn nhánh kia từ chối | Ép kiểu mặc định khác nhau làm các nhánh không còn cùng hợp đồng | Gọi `clean_task_input()` trước chuyển đổi; từ chối trường lạ và `null`; kiểm thử cùng bảng payload ở cả ba nhánh |
| Giữ một `Session` toàn cục cho mọi request | Trạng thái và giao dịch bị dùng chéo; session không phải đối tượng dùng chung an toàn cho các công việc đồng thời | Giữ engine/session factory dùng chung, tạo session riêng cho từng đơn vị công việc và đóng bằng context manager |
| Đổi route thành `async def` nhưng vẫn gọi DB đồng bộ trực tiếp | I/O chặn event loop; hỗ trợ ASGI không tự biến driver hoặc session thành bất đồng bộ | Giữ `def` như ví dụ khi dùng DB đồng bộ; chỉ chuyển khi đã thiết kế driver, `AsyncSession`, giao dịch và test đồng thời tương ứng |
| Công bố nhánh nhanh hơn khi nó bỏ auth, commit hoặc phân trang | Phép đo đã giảm yêu cầu hoặc đổi tải, nên kết luận không dùng được để chọn framework | Chạy cùng ma trận chấp nhận trước, sau đó cố định DB, dữ liệu, index, worker, pool và cơ chế auth; ghi rõ mọi khác biệt `400`/`422` thay vì che đi |

## Bài thực hành

1. **Chuẩn hóa hợp đồng tạo mới.** Xét độc lập năm body: `{"title":"  Việc A  "}`, `{"title":" "}`, `{"title":"Việc A","completed":"false"}`, `{"title":"Việc A","completed":false}` và `{"title":"Việc A","owner_id":101}`. Lập bảng gồm: chấp nhận/từ chối, dữ liệu sạch từ `clean_task_input()` nếu có, `completed` được lưu khi tạo thành công và status validation tương ứng ở DRF/Flask/FastAPI. Không gửi đến dịch vụ thật.
2. **Phân biệt bỏ qua, false và null.** Một task fixture của tài khoản `101` đang có `title="Giữ tiêu đề"`, `completed=true`. Mỗi lần đều khôi phục trạng thái ban đầu, xét ba PATCH: `{"completed":false}`, `{"title":null}` và `{}`. Viết kết quả HTTP theo từng nhánh, trạng thái DB sau thao tác và assertion cần có để phát hiện việc vô tình ghi đè tiêu đề.
3. **Thiết kế giao dịch hai lần ghi.** Trong DB test, yêu cầu mới là tạo task và một dòng audit cho task phải cùng thành công hoặc cùng thất bại. Audit chỉ lưu ID task, ID tài khoản và loại thao tác, không có token hay body. Viết mã giả SQLAlchemy cho ranh giới giao dịch, chỉ ra nơi `flush()` và nơi commit; mô tả cách chủ động ném một exception fixture sau ghi task để kiểm chứng rollback bằng session mới. Đầu ra gồm luồng thành công và luồng lỗi, không tạo migration ngoài phạm vi bài.
4. **Chốt nhánh bằng bằng chứng.** Nhóm có hai lập trình viên đã dùng Django, cần CRUD có owner, trang quản trị nội bộ, nhiều quan hệ dữ liệu và API cho một ứng dụng di động; đã vận hành PostgreSQL đồng bộ, chưa có nền tảng Flask hoặc FastAPI chung. Viết bản quyết định ngắn chọn nhánh thử đầu tiên, ba lý do, ba rủi ro/tích hợp cần xác minh và ma trận ít nhất sáu ca nghiệm thu chung. Nêu một thay đổi giả định khiến lựa chọn khác đáng thử và cách ghi nhận khác biệt validation `400`/`422` mà không làm yếu hợp đồng.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Body thứ nhất hợp lệ, dữ liệu sạch là `{"title":"Việc A"}`, khi lưu có `completed=false`. Body thứ tư hợp lệ với cả hai trường và cũng lưu `completed=false`; tạo thành công là `201` ở cả ba nhánh. Body thứ hai bị từ chối vì tiêu đề sau `strip()` rỗng; body thứ ba sai kiểu boolean; body thứ năm chứa trường ngoài whitelist dù ID đó trùng tài khoản test. Ba ca sai nghiệp vụ nhận `400` ở DRF/Flask và `422` ở FastAPI theo hợp đồng bài, không có dữ liệu được lưu. Hàm kiểm tra không tự thêm mặc định, vì mặc định khi tạo thuộc model/schema hoặc store, không thuộc PATCH.
2. PATCH thứ nhất thành công `200` ở mọi nhánh, DB có `title="Giữ tiêu đề"`, `completed=false`. Hai PATCH còn lại nhận `400` ở DRF/Flask hoặc `422` ở FastAPI, DB giữ nguyên `completed=true` và tiêu đề. Cần assert cả JSON thành công lẫn bản ghi đọc bằng session mới; với ca lỗi, assert trạng thái trước/sau bằng nhau. `assert saved.title == "Giữ tiêu đề"` phát hiện việc dump mặc định làm mất trường bị bỏ qua; kiểm tra status đơn lẻ không phát hiện được lỗi này.
3. Ranh giới gợi ý dưới đây coi `Audit` là model của yêu cầu mới, chưa phải lớp có sẵn trong mã bài. Tạo audit trong cùng transaction để không tồn tại task không có audit khi yêu cầu là nguyên tử:

   ```text
   payload = kiểm tra body hợp lệ
   with sessions.begin() as session:
       task = tạo Task với owner từ danh tính đã kiểm chứng
       session.add(task)
       session.flush()  # lấy task.id, vẫn chưa commit
       nếu bật lỗi fixture cục bộ: raise lỗi kiểm thử
       session.add(Audit(task_id=task.id, actor_id=owner, action="created"))
   # Chỉ đến đây khi commit đã thành công.
   trả response 201 với DTO công khai
   ```

   Luồng thành công: session mới thấy đúng một task và một audit liên kết. Luồng lỗi: exception thoát khỏi block, không trả `201`; session mới thấy số task và audit đều bằng trước thử nghiệm. Không bắt rồi nuốt lỗi ngay trong block để block hiểu nhầm là thành công; lỗi hạ tầng được ánh xạ thành lỗi máy chủ phù hợp, không thành lỗi nhập liệu `400`.
4. Chọn thử Django + DRF trước: nhóm đã có kỹ năng tương ứng, có nhu cầu admin và mô hình quan hệ phù hợp ORM. Ba điểm phải xác minh là adapter Bearer và chính sách `401`, quyền admin tách khỏi owner của API, và migration/cấu hình máy chủ production. Ma trận sáu ca tối thiểu: chưa đăng nhập bị từ chối; tạo có owner do máy chủ gắn; danh sách chỉ có task của fixture hiện tại; truy cập khác owner nhận `404` và DB không đổi; PATCH không đổi trường bị bỏ qua; lỗi sau ghi trước commit không lưu nửa giao dịch. Nên bổ sung đọc lại bằng session mới và schema response. Nếu bỏ nhu cầu admin, tăng số client cần schema để sinh SDK và có sẵn nền tảng FastAPI chuẩn hóa, FastAPI đáng thử hơn. Ghi rõ `400`/`422` là khác biệt được chấp nhận, cùng yêu cầu từ chối dữ liệu và DB không đổi; nếu cần thay thế backend trong suốt thì thêm lớp chuẩn hóa cả status lẫn body lỗi và test tương ứng. Đây là lựa chọn theo dữ kiện, không phải khẳng định chỉ Django làm được nghiệp vụ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đọc được payload của một Bearer token chưa đủ để coi request là đã xác thực?
2. Tại sao chỉ khai báo object permission chưa đủ bảo vệ cả endpoint danh sách và thao tác tạo trong DRF?
3. Không xuất `owner_id` trong response có thay thế bộ lọc owner trong truy vấn được không? Vì sao?
4. `flush()` khác commit ở đâu, và phép đọc qua session mới chưa chứng minh được khía cạnh bền vững nào?
5. Vì sao `TaskPatch.title: str | None = None` trong ví dụ không có nghĩa client được gửi `null`, và cần kiểm tra gì trong OpenAPI?
6. Vì sao hỗ trợ ASGI hoặc tăng số worker chưa đủ để kết luận một nhánh CRUD nhanh hơn?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Payload có thể đọc được mà chưa có bằng chứng token hợp lệ. Adapter phải kiểm chứng theo cơ chế đã chọn, xét thời hạn/điều kiện áp dụng và ánh xạ về tài khoản nội bộ đang hoạt động; với token opaque cần tra trạng thái ở nguồn tin cậy. Không dùng claim chưa kiểm chứng làm owner.
2. List không tự chạy mọi object permission trên từng phần tử, còn khi tạo chưa có đối tượng để kiểm tra theo cách đó. Cần giới hạn queryset theo người dùng và gắn owner ở phía máy chủ khi lưu; object permission chỉ là một lớp trong chính sách tổng thể.
3. Không. Ẩn trường chỉ kiểm soát dữ liệu xuất ra, không ngăn truy vấn lấy nhầm task của tài khoản khác. Truy vấn chi tiết phải ràng buộc cả ID task và owner; danh sách cũng phải lọc owner trước khi tuần tự hóa.
4. `flush()` gửi thay đổi vào transaction hiện tại và có thể lấy ID; transaction vẫn có thể rollback. Commit hoàn tất giao dịch trước khi báo thành công. Đọc qua session mới kiểm chứng thay đổi đã commit, nhưng chưa chứng minh app khởi động lại vẫn dùng đúng DB/volume bền vững; cần kiểm thử khởi động lại riêng.
5. Mặc định `None` phục vụ trường không bắt buộc trong model, còn validator trước đã từ chối `null` được gửi rõ ràng. Phải so schema mà client nhìn thấy với hành vi runtime về null, trường tùy chọn và giá trị rỗng; tài liệu sinh tự động không bảo đảm phản ánh mọi quy tắc tùy biến.
6. ASGI không loại chi phí DB hoặc làm driver đồng bộ tự bất đồng bộ. Nhiều worker còn có thể làm tăng tổng kết nối đến mức cạn pool/DB. Chỉ kết luận sau cùng test nghiệp vụ và cùng cấu hình tải, rồi quan sát latency, thông lượng, tỷ lệ lỗi và tài nguyên.

</details>

## Checklist trước khi xuất bản

- [ ] Cả ba nhánh cùng endpoint, trường công khai, quy tắc tiêu đề và boolean; mọi khác biệt `400`/`422` hoặc lỗi parser đã được ghi nhận.
- [ ] Mỗi endpoint nghiệp vụ từ chối danh tính không hợp lệ; adapter thực có test riêng và không dựa vào header ID chưa kiểm chứng.
- [ ] Danh sách chỉ trả dữ liệu đúng owner; kiểm chứng bằng ít nhất hai tài khoản fixture tách biệt.
- [ ] Xem, PATCH và DELETE khác owner đều nhận `404`; kiểm tra DB của fixture kia không bị đổi hoặc xóa.
- [ ] Tạo gắn owner từ danh tính máy chủ; body chứa `owner_id`, `id` hoặc trường lạ bị từ chối.
- [ ] PATCH rỗng và `null` bị từ chối; PATCH chỉ gửi `completed=false` giữ nguyên tiêu đề và thật sự lưu false.
- [ ] Response ghi chỉ được gửi sau commit; test lỗi giữa giao dịch không để lại thay đổi dở dang, kiểm tra bằng session mới.
- [ ] Schema API khớp hành vi runtime về trường được bỏ qua, `null`, boolean và schema lỗi, không chỉ khớp tên trường.
- [ ] Migration, dependency đã khóa, máy chủ WSGI/ASGI, volume, phân trang và pool được kiểm tra tương đương trước khi đo hiệu năng hoặc phát hành.
- [ ] Fixture không chứa dữ liệu/token thật; chế độ giả lập danh tính không thể bật trong ứng dụng production, log không chứa bí mật.

## Tài liệu tham khảo

- [Django REST framework — Permissions](https://www.django-rest-framework.org/api-guide/permissions/): tra ranh giới authentication/permission, giới hạn object permission với danh sách và thao tác tạo.
- [Flask — Application Factories](https://flask.palletsprojects.com/en/stable/patterns/appfactories/): tra cách tạo nhiều app với cấu hình khác nhau và tổ chức vòng đời extension khi test hoặc triển khai.
- [FastAPI — Body Updates](https://fastapi.tiangolo.com/tutorial/body-updates/): tra cập nhật một phần và việc loại trường không được gửi bằng `exclude_unset`.
- [SQLAlchemy 2.0 — Transactions and Connection Management](https://docs.sqlalchemy.org/en/20/orm/session_transaction.html): tra cách bao đơn vị công việc trong transaction, commit khi thành công và rollback khi có exception.
- [Pydantic — Models](https://pydantic.dev/docs/validation/latest/concepts/models/): tra khai báo model, dữ liệu ngoài schema, chuyển đổi dữ liệu và những điểm cần đối chiếu với hợp đồng API thực tế.
