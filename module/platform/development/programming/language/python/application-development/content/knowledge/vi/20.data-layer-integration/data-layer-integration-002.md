# Kết nối adapter Django ORM hoặc SQLAlchemy với mô hình, quan hệ và truy vấn của ứng dụng

> **Trọng tâm bài học:** Kết nối cùng một hợp đồng ứng dụng với mô hình, quan hệ và truy vấn của Django ORM hoặc SQLAlchemy, rồi trả dữ liệu đã tải thay vì để ORM lan ra các điểm vào. **Nguyên tắc cốt lõi:** Adapter chịu trách nhiệm ánh xạ và truy vấn, còn hàm điều phối sở hữu giao dịch của toàn ca sử dụng; khóa ngoại, chiến lược tải và kiểm thử tích hợp phải cùng bảo vệ hợp đồng đó.

## Mục tiêu học tập

- Thiết kế hợp đồng repository và DTO để cùng một dịch vụ chạy được với hai adapter thay thế nhau.
- Ánh xạ quan hệ một-nhiều, khóa ngoại, ràng buộc duy nhất và quy tắc xóa đúng vòng đời dữ liệu.
- Chọn eager loading, phép đếm và phân trang theo con trỏ phù hợp với kết quả cần trả.
- Đặt ranh giới giao dịch, phân biệt `flush()` với commit và xử lý lỗi sau rollback.
- Viết kiểm thử tích hợp cho cách ly dự án, dữ liệu đã vật chất hóa và tính nguyên tử của ca sử dụng.

Một ứng dụng Python có thể nhận lệnh từ CLI, xử lý yêu cầu web hoặc chạy tác vụ nền nhưng vẫn thực hiện cùng một nghiệp vụ trên dữ liệu. Nếu nghiệp vụ trực tiếp sử dụng `QuerySet`, `Session` và các quan hệ tải ngầm, việc đổi điểm vào ứng dụng, kiểm thử và xác định ranh giới giao dịch đều trở nên khó khăn.

Adapter dữ liệu là thành phần chuyển một nhu cầu của ứng dụng thành thao tác ORM cụ thể. Bài này xây dựng hai cách triển khai thay thế nhau: một cách dùng Django ORM và một cách dùng SQLAlchemy. Hai cách cùng biểu diễn dự án và công việc, cùng trả về dữ liệu đã được vật chất hóa, nhưng giữ nguyên cơ chế quản lý kết nối, mô hình và giao dịch của từng ORM.

Các ví dụ dùng Python 3.11 trở lên, Django với ORM đồng bộ và SQLAlchemy theo API 2.x (`select()`, `Mapped`, `Session`). Chúng dùng dữ liệu mẫu cục bộ. Hai nhánh không cùng quản lý một cơ sở dữ liệu; hãy chọn nhánh phù hợp với ứng dụng đang xây dựng.

## 1. Xác định ranh giới trước khi ánh xạ bảng

Luồng phụ thuộc mong muốn:

```mermaid
flowchart TD
    E["CLI, HTTP handler hoặc tác vụ nền"] --> U["Điều phối ca sử dụng và giao dịch"]
    U --> C["Dịch vụ ứng dụng và hợp đồng repository"]
    C --> D["Adapter Django ORM"]
    C --> S["Adapter SQLAlchemy"]
    D --> DM["Mô hình Django và quan hệ"]
    S --> SM["Mô hình SQLAlchemy và quan hệ"]
    DM --> DB1["Cơ sở dữ liệu của nhánh Django"]
    SM --> DB2["Cơ sở dữ liệu của nhánh SQLAlchemy"]
    D --> V["DTO đã vật chất hóa"]
    S --> V
    V --> O["Đầu ra sau khi giao dịch thành công"]
```

Hai nhánh trên là hai lựa chọn triển khai, không phải hai tầng ORM cùng ghi một bộ bảng. Mũi tên xuống mô hình và cơ sở dữ liệu thể hiện phụ thuộc truy cập; DTO đi ra không mang theo kết nối.

Trong luồng này:

- **Mô hình ORM** mô tả bảng, cột, khóa và quan hệ để ORM lưu và tải dữ liệu.
- **Hợp đồng repository** mô tả thao tác mà một ca sử dụng cần, không mô phỏng toàn bộ API của ORM.
- **Dữ liệu đầu ra** chỉ chứa giá trị Python đã tải, không chứa truy vấn trì hoãn hoặc đối tượng cần một phiên làm việc còn mở.
- **Ranh giới giao dịch** đặt ở nơi điều phối ca sử dụng, không nằm rải rác trong từng phương thức repository.

Không phải ứng dụng Django nào cũng cần một tầng repository riêng. Một ứng dụng nhỏ có thể tổ chức truy vấn trong các hàm selector và lệnh ghi trong các hàm service. Adapter hữu ích khi cần giữ nghiệp vụ độc lập với ORM, dùng lại ca sử dụng từ nhiều điểm vào hoặc áp dụng cùng một hợp đồng cho nhiều triển khai.

Không cố làm hai ORM giống nhau ở mọi chi tiết. Chẳng hạn, một `QuerySet` Django không phải là một SQLAlchemy `Session`, và `Session.add()` không tương đương với việc ghi đã được commit.

## 2. Hợp đồng dùng chung cho hai adapter

Tình huống học tập gồm:

- Một `Project` có nhiều `Task`.
- Mỗi công việc thuộc đúng một dự án.
- `slug` của dự án là duy nhất.
- Tiêu đề công việc dài từ 1 đến 200 ký tự sau khi bỏ khoảng trắng hai đầu.
- Khi lấy chi tiết dự án, công việc được sắp theo ID tăng dần.
- Khi lấy công việc chưa hoàn thành, dùng con trỏ `after_id`, không dùng số trang.

Đặt hợp đồng và dịch vụ ứng dụng trong mô-đun minh họa `application/contracts.py`:

```python
from dataclasses import dataclass
from typing import Protocol


class ProjectNotFound(Exception):
    pass


@dataclass(frozen=True)
class TaskView:
    id: int
    project_id: int
    title: str
    done: bool


@dataclass(frozen=True)
class ProjectDetail:
    id: int
    slug: str
    name: str
    tasks: tuple[TaskView, ...]


class ProjectRepository(Protocol):
    def get_detail(self, project_id: int) -> ProjectDetail | None:
        """Trả chi tiết đã tải hoặc None khi không có dự án."""

    def list_open_tasks(
        self,
        project_id: int,
        *,
        after_id: int = 0,
        limit: int = 50,
    ) -> list[TaskView]:
        """Trả một trang công việc mở theo ID tăng dần."""

    def add_task(self, project_id: int, title: str) -> TaskView:
        """Thêm công việc trong giao dịch do bên gọi sở hữu."""


def validate_page(after_id: int, limit: int) -> None:
    if after_id < 0:
        raise ValueError("after_id phải không âm")
    if not 1 <= limit <= 100:
        raise ValueError("limit phải nằm trong khoảng 1..100")


def create_task(
    repo: ProjectRepository,
    project_id: int,
    title: str,
) -> TaskView:
    if project_id <= 0:
        raise ValueError("project_id phải dương")
    normalized = title.strip()
    if not 1 <= len(normalized) <= 200:
        raise ValueError("Tiêu đề phải dài từ 1 đến 200 ký tự")
    return repo.add_task(project_id, normalized)
```

Hợp đồng cần được hiểu thống nhất:

| Thao tác | Kết quả và trách nhiệm |
|---|---|
| `get_detail(id)` | Trả `None` nếu dự án không tồn tại; ngược lại trả toàn bộ dữ liệu chi tiết đã tải |
| `list_open_tasks(...)` | Trả danh sách tối đa `limit` phần tử, có `done=False`, `id > after_id`, sắp tăng dần; dự án không tồn tại cũng cho danh sách rỗng |
| `add_task(id, title)` | Tạo công việc với tiêu đề đã được dịch vụ kiểm tra; báo `ProjectNotFound` nếu kiểm tra thấy dự án không tồn tại; không gọi commit tường minh, bên gọi phải mở giao dịch khi cần tính nguyên tử nhiều bước |
| `create_task(...)` | Thực thi quy tắc đầu vào; không biết Django, SQLAlchemy hay HTTP |

`ProjectDetail` và `TaskView` là DTO, tức đối tượng truyền dữ liệu. Đây chưa phải mô hình miền giàu hành vi. Với nghiệp vụ phức tạp hơn, adapter có thể chuyển giữa mô hình ORM và thực thể miền thay vì chỉ dựng DTO.

Phương thức `get_detail()` cố ý tải toàn bộ công việc để minh họa quan hệ. Với dự án có thể có hàng chục nghìn công việc, nên trả thông tin dự án riêng và phân trang danh sách công việc, không mặc định tải cả tập hợp.

## 3. Nhánh Django: ánh xạ mô hình và quan hệ

Giả sử dự án Django đã có ứng dụng `workitems` trong `INSTALLED_APPS` và cấu hình SQLite cục bộ trong `DATABASES`. Mã trong phần này nằm trong một dự án Django đã được khởi tạo; không chạy bằng cách import một tệp Python độc lập trước khi Django được thiết lập.

Khai báo `workitems/models.py`:

```python
from django.db import models


class Project(models.Model):
    id = models.BigAutoField(primary_key=True)
    slug = models.SlugField(max_length=80, unique=True)
    name = models.CharField(max_length=120)

    class Meta:
        db_table = "projects"


class Task(models.Model):
    id = models.BigAutoField(primary_key=True)
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="tasks",
    )
    title = models.CharField(max_length=200)
    done = models.BooleanField(default=False)

    class Meta:
        db_table = "tasks"
        indexes = [
            models.Index(
                fields=["project", "done", "id"],
                name="task_proj_done_id_idx",
            ),
        ]
```

`Task.project` là phía nhiều của quan hệ nhiều-một. Cột cơ sở dữ liệu tương ứng có tên mặc định là `project_id`. `Project.tasks` là bộ quản lý quan hệ ngược do `related_name` tạo ra, không phải cột chứa một danh sách trong bảng `projects`.

Các lựa chọn có ý nghĩa trực tiếp với ứng dụng:

- Không có `null=True` nên một công việc không được thiếu dự án.
- `unique=True` cho `slug` tạo ràng buộc duy nhất ở cơ sở dữ liệu sau khi áp dụng migration.
- `on_delete=models.CASCADE` quy định hành vi xóa qua cơ chế ORM của Django. Không suy ra rằng mọi câu SQL xóa trực tiếp đều có cùng hành vi `ON DELETE CASCADE` ở cơ sở dữ liệu.
- Chỉ mục ghép hỗ trợ mẫu lọc theo dự án, trạng thái và ID. Hiệu quả thực tế còn phụ thuộc dữ liệu và kế hoạch truy vấn.

Tạo và áp dụng migration trong môi trường phát triển của chính dự án:

```bash
python manage.py makemigrations workitems
python manage.py migrate
```

Sửa lớp model chưa tự sửa lược đồ đang được ứng dụng sử dụng. Migration là phần thay đổi lược đồ cần được lưu phiên bản, kiểm tra và triển khai cùng ứng dụng.

`CharField(max_length=200)` cũng không thay thế mọi kiểm tra nghiệp vụ. `save()` của Django không tự gọi `full_clean()`, và SQLite không thực thi giới hạn độ dài chuỗi theo cách mọi hệ quản trị khác đều làm. Vì vậy, dịch vụ vẫn kiểm tra tiêu đề trước khi ghi.

## 4. Nhánh Django: hiện thực adapter và điều khiển truy vấn

Đặt adapter minh họa tại `adapters/django_repo.py`:

```python
from django.db.models import Prefetch

from application.contracts import (
    ProjectDetail,
    ProjectNotFound,
    TaskView,
    validate_page,
)
from workitems.models import Project, Task


def to_task_view(task: Task) -> TaskView:
    return TaskView(
        id=task.pk,
        project_id=task.project_id,
        title=task.title,
        done=task.done,
    )


class DjangoProjectRepository:
    def get_detail(self, project_id: int) -> ProjectDetail | None:
        project = (
            Project.objects
            .prefetch_related(
                Prefetch(
                    "tasks",
                    queryset=Task.objects.order_by("id"),
                )
            )
            .filter(pk=project_id)
            .first()
        )
        if project is None:
            return None
        return ProjectDetail(
            id=project.pk,
            slug=project.slug,
            name=project.name,
            tasks=tuple(to_task_view(task) for task in project.tasks.all()),
        )

    def list_open_tasks(
        self,
        project_id: int,
        *,
        after_id: int = 0,
        limit: int = 50,
    ) -> list[TaskView]:
        validate_page(after_id, limit)
        tasks = (
            Task.objects
            .filter(project_id=project_id, done=False, id__gt=after_id)
            .order_by("id")[:limit]
        )
        return [to_task_view(task) for task in tasks]

    def add_task(self, project_id: int, title: str) -> TaskView:
        if not Project.objects.filter(pk=project_id).exists():
            raise ProjectNotFound(project_id)
        task = Task.objects.create(
            project_id=project_id,
            title=title,
            done=False,
        )
        return to_task_view(task)
```

### Vì sao vật chất hóa trong adapter?

`filter()` tạo một `QuerySet` nhưng thường chưa thực hiện truy vấn. Vòng lặp dựng `list` hoặc `tuple` ở đây mới buộc dữ liệu được đọc và chuyển thành DTO. Điểm vào ứng dụng không nhận một truy vấn còn chờ đánh giá.

Với dự án tồn tại, `get_detail()` sử dụng một truy vấn lấy dự án và một truy vấn lấy tập công việc. Dự án không tồn tại không cần truy vấn quan hệ. Khi chuyển thành DTO, truy cập các trường trong ví dụ không tạo truy vấn bổ sung.

Sau khi prefetch, nên dùng đúng tập quan hệ đã tải. Thay `project.tasks.all()` bằng `project.tasks.filter(done=False)` tạo một truy vấn mới, không có nghĩa là lọc thuần Python trên kết quả prefetch. Nếu chỉ cần công việc mở, đặt điều kiện trong `Prefetch` và cân nhắc `to_attr` để tên thuộc tính phản ánh tập con đã tải.

### Khi nào dùng `select_related()`?

Với danh sách công việc cần cả tên dự án, quan hệ từ công việc sang dự án có tối đa một hàng đích. Có thể tải bằng JOIN:

```python
rows = (
    Task.objects
    .filter(done=False)
    .select_related("project")
    .order_by("id")[:50]
)
items = [
    {"task_id": task.id, "project_slug": task.project.slug}
    for task in rows
]
```

`select_related()` phù hợp cho khóa ngoại và quan hệ một-một. `prefetch_related()` phù hợp cho tập hợp một-nhiều hoặc nhiều-nhiều và cũng có thể dùng cho khóa ngoại khi có lý do cụ thể. Không dùng `select_related("tasks")` từ `Project` vì đó là quan hệ ngược nhiều phần tử.

### Chỉ cần số lượng thì để cơ sở dữ liệu đếm

Không tải mọi công việc chỉ để gọi `len()`:

```python
from django.db.models import Count, Q

summaries = list(
    Project.objects
    .annotate(open_count=Count("tasks", filter=Q(tasks__done=False)))
    .order_by("id")
    .values("id", "slug", "open_count")
)
```

Truy vấn này giữ cả dự án không có công việc mở, với `open_count=0`. Khi bổ sung các phép JOIN hoặc bộ lọc khác, cần kiểm tra lại ý nghĩa phép đếm; nhiều quan hệ một-nhiều cùng JOIN có thể nhân số hàng trung gian.

## 5. Nhánh SQLAlchemy: mô hình khai báo và vòng đời Session

SQLAlchemy không yêu cầu chạy trong Django. Cài gói SQLAlchemy trong môi trường ảo của ứng dụng; SQLite được dùng làm cơ sở dữ liệu thực hành, không cần máy chủ riêng.

Khai báo `adapters/sqlalchemy_models.py`:

```python
from __future__ import annotations

from sqlalchemy import Boolean, ForeignKey, Index, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    tasks: Mapped[list[Task]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class Task(Base):
    __tablename__ = "tasks"
    __table_args__ = (
        Index("task_proj_done_id_idx", "project_id", "done", "id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
    )
    title: Mapped[str] = mapped_column(String(200))
    done: Mapped[bool] = mapped_column(Boolean, default=False)
    project: Mapped[Project] = relationship(back_populates="tasks")
```

`Mapped[...]` mô tả thuộc tính được ORM ánh xạ. Trong cách khai báo này, các thuộc tính không dùng `Optional` và không chỉ định cho phép null sẽ được suy luận là không nullable. `ForeignKey` khai báo khóa ngoại ở lược đồ; `relationship()` khai báo cách điều hướng đối tượng. Hai khai báo không thay thế nhau.

`back_populates` nối hai phía quan hệ. Có thể gán `Task(project=project, ...)` mà không tự chép ID; ORM sẽ xác định thứ tự ghi khi flush.

Ở ví dụ này, `delete-orphan` còn có nghĩa rằng bỏ một công việc khỏi tập `project.tasks` có thể khiến ORM xóa công việc đó khi flush. Chỉ dùng khi vòng đời con thực sự thuộc về cha. Không áp dụng cấu hình này máy móc cho những thực thể dùng chung giữa nhiều đối tượng.

Cấu hình kết nối trong `adapters/sqlalchemy_db.py`:

```python
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from adapters.sqlalchemy_models import Base


def enable_sqlite_foreign_keys(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


engine = create_engine("sqlite+pysqlite:///demo_sqlalchemy.sqlite3")
event.listen(engine, "connect", enable_sqlite_foreign_keys)
SessionFactory = sessionmaker(bind=engine)


def initialize_local_fixture() -> None:
    Base.metadata.create_all(engine)
```

Gọi `initialize_local_fixture()` một lần trong bước khởi tạo cơ sở dữ liệu mẫu, trước các ví dụ sử dụng nhánh SQLAlchemy. Không gọi ở mỗi request. `create_all()` tạo bảng còn thiếu, không phải công cụ nâng cấp lược đồ theo lịch sử thay đổi. Ứng dụng triển khai thật cần quy trình migration, chẳng hạn Alembic.

Bật khóa ngoại trên mỗi kết nối SQLite là điều kiện quan trọng để fixture phản ánh ràng buộc quan hệ. `ondelete="CASCADE"` mô tả hành vi xóa ở cơ sở dữ liệu; `passive_deletes=True` cho phép ORM dựa vào hành vi đó cho các phần tử chưa được tải. Không bỏ ràng buộc cơ sở dữ liệu rồi mong cấu hình quan hệ Python bảo đảm mọi đường ghi đều đúng.

Phân biệt ba đối tượng:

| Thành phần | Vai trò | Phạm vi điển hình |
|---|---|---|
| `Engine` | Cấu hình truy cập cơ sở dữ liệu và quản lý kết nối thông qua pool phù hợp | Dùng lại trong một tiến trình |
| `sessionmaker` | Nhà máy tạo Session có cùng cấu hình | Dùng lại trong một tiến trình |
| `Session` | Theo dõi đối tượng, identity map và giao dịch của một đơn vị công việc | Tạo và đóng theo ca sử dụng/request/job |

Không dùng một `Session` toàn cục cho nhiều request, luồng hoặc tác vụ đồng thời. Trong môi trường nhiều tiến trình, mỗi tiến trình cần vòng đời tài nguyên phù hợp; không giả định kết nối đang mở có thể dùng an toàn sau khi fork.

## 6. Nhánh SQLAlchemy: hiện thực adapter

Đặt adapter tại `adapters/sqlalchemy_repo.py`:

```python
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from application.contracts import (
    ProjectDetail,
    ProjectNotFound,
    TaskView,
    validate_page,
)
from adapters.sqlalchemy_models import Project, Task


def to_task_view(task: Task) -> TaskView:
    return TaskView(
        id=task.id,
        project_id=task.project_id,
        title=task.title,
        done=task.done,
    )


class SQLAlchemyProjectRepository:
    def __init__(self, session: Session):
        self.session = session

    def get_detail(self, project_id: int) -> ProjectDetail | None:
        statement = (
            select(Project)
            .where(Project.id == project_id)
            .options(selectinload(Project.tasks))
        )
        project = self.session.scalars(statement).one_or_none()
        if project is None:
            return None
        return ProjectDetail(
            id=project.id,
            slug=project.slug,
            name=project.name,
            tasks=tuple(
                to_task_view(task)
                for task in sorted(project.tasks, key=lambda task: task.id)
            ),
        )

    def list_open_tasks(
        self,
        project_id: int,
        *,
        after_id: int = 0,
        limit: int = 50,
    ) -> list[TaskView]:
        validate_page(after_id, limit)
        statement = (
            select(Task)
            .where(
                Task.project_id == project_id,
                Task.done.is_(False),
                Task.id > after_id,
            )
            .order_by(Task.id)
            .limit(limit)
        )
        return [
            to_task_view(task)
            for task in self.session.scalars(statement).all()
        ]

    def add_task(self, project_id: int, title: str) -> TaskView:
        if self.session.get(Project, project_id) is None:
            raise ProjectNotFound(project_id)
        task = Task(project_id=project_id, title=title, done=False)
        self.session.add(task)
        self.session.flush()
        return to_task_view(task)
```

`select()` xây dựng câu lệnh. `session.scalars()` thực thi và trả luồng các giá trị ORM được chọn, thay vì yêu cầu điểm gọi bóc các hàng kết quả. `one_or_none()` phù hợp vì điều kiện khóa chính có tối đa một dự án.

`selectinload(Project.tasks)` tải tập hợp liên quan bằng truy vấn bổ sung. Việc sắp xếp trong Python ở đây diễn ra trên tập đã tải để giữ hợp đồng đầu ra theo ID. Nếu quan hệ luôn cần thứ tự này, có thể khai báo `order_by` trên `relationship()` thay vì sắp tại adapter.

`Session.add()` đưa đối tượng vào đơn vị công việc. `flush()` gửi thay đổi đang chờ tới cơ sở dữ liệu trong giao dịch hiện tại, nhờ đó ID tự sinh đã sẵn sàng để dựng DTO. `flush()` không commit; giao dịch ngoài vẫn có thể rollback toàn bộ.

`Session` có thể tự flush trước một số truy vấn. Vì vậy, lỗi ràng buộc không nhất thiết chỉ xuất hiện ở dòng gọi `commit()`. Identity map giúp một Session quản lý cùng một hàng bằng cùng một đối tượng, nhưng không phải bộ nhớ đệm tự đồng bộ với mọi thay đổi từ tiến trình khác.

### Tải quan hệ bằng JOIN

Khi cần công việc và dự án tương ứng, có thể dùng `joinedload()` cho quan hệ nhiều-một:

```python
from sqlalchemy import select
from sqlalchemy.orm import joinedload

statement = (
    select(Task)
    .where(Task.done.is_(False))
    .options(joinedload(Task.project))
    .order_by(Task.id)
    .limit(50)
)
items = [
    {"task_id": task.id, "project_slug": task.project.slug}
    for task in session.scalars(statement).all()
]
```

`session` trong đoạn này là Session đang mở của ca sử dụng. Tải eager giải quyết việc truy cập dự án cho từng công việc, tránh một truy vấn bổ sung trên mỗi phần tử.

Nếu dùng `joinedload(Project.tasks)` cho một tập hợp một-nhiều, kết quả JOIN có thể lặp hàng dự án. Với kiểu tải này trong SQLAlchemy 2.x, cần gọi `unique()` trước khi lấy danh sách thực thể:

```python
statement = select(Project).options(joinedload(Project.tasks))
projects = session.scalars(statement).unique().all()
```

Điều đó không làm lượng dữ liệu truyền từ cơ sở dữ liệu nhỏ lại. Với tập hợp lớn, `selectinload()` thường dễ kiểm soát hơn; vẫn cần cân nhắc số lượng phần tử và phân trang.

### Tổng hợp mà không tải tập công việc

```python
from sqlalchemy import and_, func, select

statement = (
    select(
        Project.id,
        Project.slug,
        func.count(Task.id).label("open_count"),
    )
    .outerjoin(
        Task,
        and_(Task.project_id == Project.id, Task.done.is_(False)),
    )
    .group_by(Project.id, Project.slug)
    .order_by(Project.id)
)
summaries = [dict(row) for row in session.execute(statement).mappings()]
```

Đặt điều kiện `done=False` trong điều kiện JOIN giữ được dự án có số công việc mở bằng không. Đưa điều kiện này xuống `WHERE` có thể loại mất các dự án cần giữ. Đếm `Task.id`, không dùng `count(*)`, để hàng cha không có con cho kết quả bằng không.

## 7. Gắn adapter vào ranh giới giao dịch

Hai adapter không gọi commit tường minh; bên gọi phải mở giao dịch để một ca sử dụng có thể gồm nhiều bước ghi. Riêng Django, nếu gọi adapter ngoài `atomic()` trong chế độ autocommit, lệnh `create()` vẫn được commit tự động. Ví dụ thêm công việc rồi ghi một bản ghi nghiệp vụ khác phải cùng thành công hoặc cùng thất bại.

### Django

```python
from django.db import transaction

from application.contracts import TaskView, create_task
from adapters.django_repo import DjangoProjectRepository


def create_task_with_django(project_id: int, title: str) -> TaskView:
    with transaction.atomic():
        repo = DjangoProjectRepository()
        result = create_task(repo, project_id, title)
        return result
```

Django mặc định chạy ở [chế độ autocommit](https://docs.djangoproject.com/en/5.2/topics/db/transactions/). Nếu không có khối `atomic()`, nhiều lệnh ghi liên tiếp không tự tạo thành một giao dịch nghiệp vụ duy nhất. Khối trên thành công thì commit, có ngoại lệ thoát ra thì rollback theo quy tắc giao dịch của Django.

### SQLAlchemy

```python
from application.contracts import TaskView, create_task
from adapters.sqlalchemy_db import SessionFactory
from adapters.sqlalchemy_repo import SQLAlchemyProjectRepository


def create_task_with_sqlalchemy(project_id: int, title: str) -> TaskView:
    with SessionFactory.begin() as session:
        repo = SQLAlchemyProjectRepository(session)
        result = create_task(repo, project_id, title)
        return result
```

`SessionFactory.begin()` tạo Session, bắt đầu giao dịch, commit khi thoát bình thường và rollback nếu có ngoại lệ; Session cũng được đóng. Chỉ `with SessionFactory() as session:` thì chưa tự mang ý nghĩa commit khi thoát.

Giá trị trả về là DTO nên không phụ thuộc Session sau khi đóng. Nếu trả trực tiếp đối tượng ORM có thuộc tính đã hết hạn hoặc quan hệ chưa tải, việc đọc thuộc tính ở tầng HTTP hay CLI có thể cần truy vấn bổ sung và thất bại khi Session không còn gắn với đối tượng.

### Lỗi, tranh chấp và tính nhất quán

Kiểm tra dự án tồn tại rồi thêm công việc không khóa vĩnh viễn dự án đó. Một giao dịch khác có thể xóa dự án giữa hai bước. Khóa ngoại ở cơ sở dữ liệu vẫn là lớp bảo vệ cuối cùng. Adapter phát hiện trường hợp không tồn tại thông thường bằng `ProjectNotFound`; lỗi ràng buộc xuất hiện sau đó cần được xử lý riêng, không được bỏ qua.

Bắt lỗi cơ sở dữ liệu bên ngoài ranh giới giao dịch để rollback hoàn tất trước khi thực hiện thao tác tiếp theo. Ví dụ trong nhánh SQLAlchemy:

```python
from sqlalchemy.exc import IntegrityError


class StorageConflict(Exception):
    pass


def handle_create_task(project_id: int, title: str) -> TaskView:
    try:
        return create_task_with_sqlalchemy(project_id, title)
    except IntegrityError as exc:
        raise StorageConflict("Không thể hoàn tất thay đổi dữ liệu") from exc
```

Đây là cách chuyển lỗi kỹ thuật thành lỗi ứng dụng tổng quát, không phải cách xác định mọi lỗi `IntegrityError` là trùng tiêu đề hoặc thiếu dự án. Khi cần thông báo chính xác, phải phân loại đúng ràng buộc và mã lỗi của backend. Không gửi nguyên chuỗi lỗi SQL, tham số truy vấn hoặc thông tin kết nối cho người dùng cuối.

Với Django, nguyên tắc tương tự áp dụng cho `django.db.IntegrityError` và `transaction.atomic()`. Không bắt lỗi bên trong một khối giao dịch đã hỏng rồi tiếp tục chạy truy vấn như thể chưa có gì xảy ra.

Không giữ giao dịch mở trong lúc chờ người dùng hoặc gọi dịch vụ mạng chậm. Nếu cần phát sự kiện ra ngoài sau khi ghi thành công, xem xét cơ chế sau commit hoặc transactional outbox; một transaction cơ sở dữ liệu không tự bao trùm lời gọi HTTP hay hệ thống hàng đợi.

## 8. Thiết kế quan hệ theo nhu cầu truy vấn

### Một-nhiều

Mô hình dự án và công việc phù hợp với khóa ngoại ở bảng `tasks`. Khi hiển thị một trang công việc kèm dự án, nên bắt đầu từ công việc và eager-load dự án. Khi hiển thị một dự án cùng tập công việc nhỏ, bắt đầu từ dự án và tải tập con có kiểm soát.

Đừng chọn chiều truy vấn chỉ vì giao diện có tên “trang dự án”. Đơn vị cần phân trang mới quyết định tập kết quả chính.

### Nhiều-nhiều

Nếu bổ sung nhãn cho công việc, quan hệ nhiều-nhiều cần bảng nối. Khi bảng nối chỉ chứa hai khóa ngoại, có thể dùng `ManyToManyField` trong Django hoặc bảng `secondary` trong SQLAlchemy. Nếu bảng nối có dữ liệu riêng như người gắn nhãn, thời điểm hay thứ tự, nên mô hình hóa nó thành thực thể liên kết rõ ràng (`through` hoặc association object).

Đặt ràng buộc duy nhất cho cặp khóa khi nghiệp vụ không cho phép cùng một liên kết xuất hiện hai lần. Một danh sách Python không ngăn được hai giao dịch cùng tạo bản ghi liên kết trùng nhau.

### Null, mặc định và xóa

Phân biệt `None`, chuỗi rỗng và “không có hàng”. Chúng có ý nghĩa truy vấn khác nhau. Đối với quan hệ tùy chọn, cả kiểu dữ liệu, cột nullable và quy tắc xóa phải phù hợp với nhau. Ví dụ chọn đặt khóa ngoại về null khi cha bị xóa thì cột phải cho phép null.

Giá trị mặc định phía Python được áp dụng qua đường ghi của ORM; không tự trở thành mặc định ở cơ sở dữ liệu cho mọi đường ghi khác. Nếu cần mặc định dùng chung cho cả SQL trực tiếp và tiến trình khác, hãy khai báo mặc định/ràng buộc phía cơ sở dữ liệu trong migration phù hợp.

## 9. Giữ truy vấn có giới hạn và dự đoán được

Mẫu phân trang đang dùng tương đương:

```sql
SELECT id, project_id, title, done
FROM tasks
WHERE project_id = :project_id
  AND done = :done
  AND id > :after_id
ORDER BY id
LIMIT :limit;
```

Đây là mô tả logic, không phải chuỗi SQL phải tự ghép. ORM sẽ truyền tham số theo driver tương ứng. Không nội suy dữ liệu người dùng vào SQL bằng f-string.

Con trỏ là ID cuối cùng của trang đã trả về. Nếu trang có các ID `4, 9, 12`, lần kế tiếp dùng `after_id=12`, không dùng số phần tử đã đọc. ID có thể bị khuyết; không suy luận rằng các công việc có ID liên tiếp.

Sắp theo một trường không duy nhất, chẳng hạn thời điểm tạo, thì cần thêm khóa phá hòa và con trỏ tương ứng, thường là cặp `(created_at, id)`. Nếu không, các phần tử có cùng thời điểm dễ bị lặp hoặc bỏ sót giữa các trang.

Phân trang theo ID không tạo ảnh chụp bất biến của toàn bộ dữ liệu. Công việc có thể đổi trạng thái giữa hai lần gọi. Một báo cáo đòi hỏi ảnh chụp nhất quán cần yêu cầu riêng về giao dịch và mức cô lập, không chỉ thêm `ORDER BY`.

Các quy tắc nên giữ tại adapter:

- Giới hạn kích thước trang; không trả toàn bộ bảng từ một yêu cầu danh sách mặc định.
- Ánh xạ tên trường sắp xếp từ danh sách cho phép, thay vì nhận tên cột bất kỳ từ người dùng.
- Chỉ chọn trường cần dùng cho màn hình báo cáo; dùng `values()` hoặc phép chiếu cột nếu không cần hành vi của model.
- Đo số truy vấn và thời gian thực thi. Một truy vấn JOIN rất lớn không luôn tốt hơn hai truy vấn nhỏ.
- Khi thêm chỉ mục, đối chiếu điều kiện lọc và thứ tự thực tế, rồi xem kế hoạch thực thi bằng công cụ của backend trong môi trường phù hợp.

Hiện tượng N+1 xuất hiện khi tải N đối tượng rồi truy cập một quan hệ cần truy vấn riêng trên mỗi đối tượng. Dấu hiệu là số truy vấn tăng theo kích thước danh sách. Eager loading là một biện pháp, nhưng chọn đúng tập dữ liệu và dùng tổng hợp phía cơ sở dữ liệu thường quan trọng không kém.

## 10. Kiểm thử hợp đồng và hành vi ORM

Mock repository giúp kiểm thử quy tắc như chuẩn hóa tiêu đề, nhưng không xác nhận được khóa ngoại, JOIN, migration, rollback hay tải quan hệ. Cần kiểm thử tích hợp trên cơ sở dữ liệu thử nghiệm tách biệt.

Những trường hợp cả hai nhánh đều phải thỏa mãn:

1. Lấy dự án không tồn tại trả `None`.
2. Chi tiết dự án không có công việc trả tuple rỗng.
3. Danh sách công việc mở loại bỏ công việc đã hoàn thành và công việc thuộc dự án khác.
4. `after_id` loại bỏ đúng các ID nhỏ hơn hoặc bằng con trỏ; kết quả có thứ tự ổn định và không vượt `limit`.
5. Thêm công việc qua dịch vụ loại bỏ khoảng trắng hai đầu.
6. Lỗi xảy ra giữa ca sử dụng làm các thay đổi trong giao dịch bị rollback.
7. Đọc DTO sau khi rời adapter không phát sinh truy vấn và không cần Session còn mở.

### Ví dụ kiểm thử Django

Tệp minh họa `workitems/tests.py` chạy bằng test runner của Django, dùng cơ sở dữ liệu kiểm thử do Django quản lý:

```python
from django.test import TestCase

from adapters.django_repo import DjangoProjectRepository
from application.contracts import create_task
from workitems.models import Project, Task


class DjangoRepositoryTests(TestCase):
    def setUp(self):
        self.project = Project.objects.create(slug="demo", name="Dự án mẫu")
        Task.objects.create(project=self.project, title="Viết hướng dẫn")
        Task.objects.create(
            project=self.project,
            title="Chuẩn bị dữ liệu",
            done=True,
        )

    def test_detail_is_materialized(self):
        repo = DjangoProjectRepository()
        with self.assertNumQueries(2):
            detail = repo.get_detail(self.project.id)
        self.assertIsNotNone(detail)
        with self.assertNumQueries(0):
            self.assertEqual(len(detail.tasks), 2)
            self.assertEqual(detail.tasks[0].title, "Viết hướng dẫn")

    def test_open_tasks_and_validation(self):
        repo = DjangoProjectRepository()
        with self.assertNumQueries(1):
            tasks = repo.list_open_tasks(self.project.id, limit=1)
        self.assertEqual(len(tasks), 1)
        self.assertFalse(tasks[0].done)
        self.assertEqual(
            repo.list_open_tasks(self.project.id, after_id=tasks[0].id),
            [],
        )
        with self.assertRaises(ValueError):
            create_task(repo, self.project.id, "   ")
```

Hai truy vấn của bài kiểm thử chi tiết là kỳ vọng gắn với adapter cụ thể và dữ liệu mẫu có dự án tồn tại, không phải quy luật cho mọi phương thức của Django. Nếu thay chiến lược tải, hãy kiểm tra lại hợp đồng và cập nhật kỳ vọng có chủ đích.

`TestCase` bọc kiểm thử trong giao dịch để cô lập dữ liệu. Những kiểm thử cần quan sát commit thực, khóa hoặc hành vi giữa nhiều kết nối có thể cần `TransactionTestCase` và backend gần môi trường triển khai.

### Ví dụ kiểm thử SQLAlchemy với SQLite trong bộ nhớ

Ví dụ sau dùng `unittest` và không chạm vào tệp SQLite của ứng dụng:

```python
import unittest

from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import sessionmaker

from adapters.sqlalchemy_db import enable_sqlite_foreign_keys
from adapters.sqlalchemy_models import Base, Project, Task
from adapters.sqlalchemy_repo import SQLAlchemyProjectRepository
from application.contracts import create_task


class SQLAlchemyRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite+pysqlite:///:memory:")
        event.listen(self.engine, "connect", enable_sqlite_foreign_keys)
        Base.metadata.create_all(self.engine)
        self.factory = sessionmaker(bind=self.engine)
        with self.factory.begin() as session:
            project = Project(slug="demo", name="Dự án mẫu")
            session.add(project)
            session.flush()
            self.project_id = project.id
            session.add_all([
                Task(project_id=project.id, title="Viết hướng dẫn", done=False),
                Task(project_id=project.id, title="Chuẩn bị dữ liệu", done=True),
            ])

    def tearDown(self):
        self.engine.dispose()

    def test_dto_survives_session_close(self):
        with self.factory() as session:
            repo = SQLAlchemyProjectRepository(session)
            detail = repo.get_detail(self.project_id)
            tasks = repo.list_open_tasks(self.project_id, limit=1)
        self.assertIsNotNone(detail)
        self.assertEqual(len(detail.tasks), 2)
        self.assertEqual(len(tasks), 1)
        self.assertFalse(tasks[0].done)

    def test_rollback_covers_the_use_case(self):
        with self.assertRaises(RuntimeError):
            with self.factory.begin() as session:
                repo = SQLAlchemyProjectRepository(session)
                create_task(repo, self.project_id, "Việc sẽ bị hủy")
                raise RuntimeError("Dừng ca sử dụng mẫu")
        with self.factory() as session:
            count = session.scalar(select(func.count()).select_from(Task))
        self.assertEqual(count, 2)
```

SQLite trong bộ nhớ phù hợp cho kiểm thử đơn tiến trình, đơn luồng như trên. Không coi nó là bằng chứng đầy đủ cho hành vi khóa, kiểu dữ liệu, collation hoặc mức cô lập của PostgreSQL/MySQL. Với test nhiều kết nối, còn phải thiết kế rõ vòng đời cơ sở dữ liệu và cấu hình pool; không giả định mọi kết nối SQLite `:memory:` đều nhìn thấy cùng một dữ liệu.

Việc tạo bảng từ metadata trong test nhanh cũng không chứng minh chuỗi migration của bản phát hành hoạt động. Nên có kiểm thử riêng áp dụng migration trên cơ sở dữ liệu sạch theo quy trình triển khai.

## 11. Đưa vào CLI, web và tác vụ nền

Điểm vào chỉ nên nhận đầu vào, gọi dịch vụ, rồi chuyển kết quả hoặc lỗi sang định dạng của kênh đó:

- **CLI:** phân tích đối số, gọi hàm điều phối có giao dịch, in DTO sau khi giao dịch thành công; chuyển lỗi ứng dụng thành thông báo và mã thoát thích hợp.
- **Web:** xác thực và kiểm tra quyền truy cập trước hoặc trong dịch vụ phù hợp, mở phạm vi dữ liệu cho request, trả dữ liệu đã tải. Không để serializer vô tình tạo thêm hàng trăm truy vấn.
- **Tác vụ nền:** tạo Session/phạm vi giao dịch riêng cho mỗi đơn vị công việc; không truyền Session, QuerySet hay model còn gắn với request vào hàng đợi. Truyền ID hoặc dữ liệu nhỏ có thể tuần tự hóa.

`project_id` trong ví dụ chỉ là khóa tra cứu, chưa phải bằng chứng về quyền truy cập. Ứng dụng nhiều người dùng hoặc nhiều tenant cần đưa phạm vi được phép vào hợp đồng truy vấn, ví dụ thêm `tenant_id` và luôn lọc theo cả hai. Không tải bằng ID rồi mặc nhiên cho rằng người gọi được phép đọc hoặc thay đổi hàng đó.

Các adapter đang viết là đồng bộ. Trong Django đồng bộ hoặc worker đồng bộ, chúng phù hợp với luồng xử lý đó. Trong endpoint ASGI dùng `async def`, không trực tiếp chạy ORM đồng bộ theo cách chặn event loop. Chọn đường gọi đồng bộ được framework hỗ trợ hoặc thiết kế adapter bất đồng bộ riêng với API và vòng đời tương ứng. Đổi tên hàm thành `async def` không làm truy vấn đồng bộ trở thành bất đồng bộ; `AsyncSession` cũng không được chia sẻ cho các task chạy đồng thời.

Cấu hình URL kết nối, tài khoản và mật khẩu của cơ sở dữ liệu triển khai phải đến từ cấu hình môi trường hoặc hệ thống quản lý bí mật, không viết cứng trong adapter. SQLite trong bài chỉ là fixture cục bộ.

## Sản phẩm mẫu: tạo, đọc và rollback một công việc

**Đầu vào:** Trong cơ sở dữ liệu SQLite mới trong bộ nhớ, tạo dự án `demo` và một công việc đã hoàn thành tên `Chuẩn bị dữ liệu`. Người dùng nhập tiêu đề `  Viết hướng dẫn  `. Ứng dụng phải thêm tiêu đề đã chuẩn hóa, đọc chi tiết và trang công việc mở, rồi chứng minh rằng lỗi ở bước thứ hai hủy cả bước ghi trước đó.

**Ghép thành chương trình:** Dùng nguyên các tệp `application/contracts.py`, `adapters/sqlalchemy_models.py` và `adapters/sqlalchemy_repo.py` ở trên; đặt các gói `application`, `adapters` cạnh tệp `demo_adapter.py` dưới đây. Hai thư mục gói có tệp `__init__.py` rỗng. Trong môi trường ảo Python 3.11+ đã cài SQLAlchemy 2.0.x, chạy `python demo_adapter.py` từ thư mục chứa chúng. Chương trình không cần Django, không nhập `sqlalchemy_db.py`, không mở cơ sở dữ liệu triển khai và không tạo tệp SQLite.

```python
import json

from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import sessionmaker

from adapters.sqlalchemy_models import Base, Project, Task
from adapters.sqlalchemy_repo import SQLAlchemyProjectRepository
from application.contracts import create_task


def enable_foreign_keys(connection, connection_record):
    cursor = connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def main() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    event.listen(engine, "connect", enable_foreign_keys)
    factory = sessionmaker(bind=engine)
    try:
        Base.metadata.create_all(engine)
        with factory.begin() as session:
            project = Project(slug="demo", name="Dự án mẫu")
            session.add(project)
            session.flush()
            project_id = project.id
            session.add(Task(
                project_id=project_id,
                title="Chuẩn bị dữ liệu",
                done=True,
            ))

        with factory.begin() as session:
            repo = SQLAlchemyProjectRepository(session)
            created = create_task(repo, project_id, "  Viết hướng dẫn  ")

        with factory() as session:
            repo = SQLAlchemyProjectRepository(session)
            detail = repo.get_detail(project_id)
            page = repo.list_open_tasks(project_id, limit=1)
            missing = repo.get_detail(project_id + 1000)

        assert detail is not None
        assert [task.title for task in detail.tasks] == [
            "Chuẩn bị dữ liệu", "Viết hướng dẫn",
        ]
        assert page == [created]
        assert missing is None

        try:
            with factory.begin() as session:
                repo = SQLAlchemyProjectRepository(session)
                create_task(repo, project_id, "Việc phải rollback")
                create_task(repo, project_id, "   ")
        except ValueError:
            pass  # Lỗi mong đợi từ tiêu đề rỗng; giao dịch đã rollback.
        else:
            raise AssertionError("Đáng lẽ phải từ chối tiêu đề rỗng")

        with factory() as session:
            remaining = session.scalar(select(func.count()).select_from(Task))
        assert remaining == 2
        print(json.dumps({
            "project": detail.slug,
            "open_titles": [task.title for task in page],
            "task_count_after_rollback": remaining,
            "missing_project": missing,
        }, ensure_ascii=False))
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
```

**Đầu ra mong đợi** là một dòng JSON sau khi các kiểm chứng thành công:

```json
{"project": "demo", "open_titles": ["Viết hướng dẫn"], "task_count_after_rollback": 2, "missing_project": null}
```

Ba quyết định thiết kế cần giữ khi đưa cách ghép này vào ứng dụng:

1. **Tiêm Session từ ngoài adapter:** Sau bước khởi tạo fixture, ca thêm thành công và ca thử rollback có khối `factory.begin()` riêng. Trong ca thử rollback, `flush()` của lần thêm đầu tiên vẫn không vượt qua rollback khi lần thêm tiếp theo thất bại. Tra cứu cơ chế này tại [SQLAlchemy Session Basics](https://docs.sqlalchemy.org/en/20/orm/session_basics.html).
2. **Chuyển sang DTO khi tài nguyên còn mở:** `get_detail()` tải tập công việc bằng `selectinload()` rồi dựng tuple; đoạn dựng JSON đọc DTO sau khi Session đã đóng. Cách chọn tải quan hệ được mô tả tại [Relationship Loading Techniques](https://docs.sqlalchemy.org/en/20/orm/queryguide/relationships.html).
3. **Tách nhu cầu đọc chi tiết và đọc trang:** Chi tiết phục vụ tập con nhỏ của fixture; danh sách công việc mở dùng điều kiện, thứ tự và giới hạn riêng. Không thay mọi truy vấn bằng một JOIN lớn chỉ để giảm số câu SQL. Ở nhánh Django, đối chiếu lựa chọn `select_related()` và `prefetch_related()` trong [QuerySet API reference](https://docs.djangoproject.com/en/5.2/ref/models/querysets/).

**Nhánh biên và ngoại lệ:** Dự án không tồn tại cho `None`, không phải một DTO với trường rỗng. Tiêu đề toàn khoảng trắng gây `ValueError` và không để lại công việc `Việc phải rollback`. Đây là lỗi kiểm tra đầu vào, không phải mô phỏng lỗi khóa ngoại; lỗi ràng buộc thực cần một kiểm thử riêng trên backend đích. Bộ nhớ SQLite và `engine.dispose()` giới hạn toàn bộ dữ liệu vào lần chạy cục bộ, đơn luồng này.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Trả `QuerySet` hoặc model ORM trực tiếp cho CLI/serializer | Truy vấn bị trì hoãn hoặc quan hệ cần Session; việc trình bày có thể phát sinh SQL hay lỗi đối tượng đã tách Session | Dựng `list[TaskView]` hoặc `ProjectDetail` trong adapter. Kiểm thử đọc DTO bên ngoài phạm vi truy vấn với 0 truy vấn bổ sung |
| Lặp qua công việc rồi đọc `task.project.slug` mà không eager-load | Mỗi quan hệ chưa tải có thể thêm một truy vấn, làm chi phí tăng theo số phần tử | Django: `select_related("project")`; SQLAlchemy: `joinedload(Task.project)`. Đo số truy vấn với nhiều công việc thay vì chỉ một hàng |
| Gọi `project.tasks.filter(...)` sau khi prefetch và nghĩ đang lọc bộ nhớ | Django tạo truy vấn mới, bỏ lợi ích của cache quan hệ đã tải | Đặt bộ lọc vào `Prefetch(queryset=...)`, dùng `to_attr` có tên rõ nghĩa cho tập con; hoặc dùng đúng `.all()` khi cần toàn bộ tập đã prefetch |
| Cho rằng `flush()` đã lưu bền hoặc mỗi phương thức repository được quyền commit | Nhầm việc gửi SQL với kết thúc transaction; nhiều bước nghiệp vụ có thể chỉ được lưu một phần | SQLAlchemy dùng `SessionFactory.begin()` ở hàm điều phối; Django bọc mọi bước trong `atomic()`. Không thêm commit vào `add_task()` |
| Dùng chung một Session toàn cục, hoặc tiếp tục truy vấn sau lỗi giao dịch | Trạng thái đối tượng bị trộn giữa ca sử dụng; Session hoặc transaction lỗi chưa được phục hồi | Tạo Session cho từng đơn vị công việc, bắt lỗi bên ngoài context giao dịch để rollback và đóng tài nguyên hoàn tất, rồi mới bắt đầu đơn vị mới |
| Phân trang thiếu `project_id`, thiếu thứ tự, hoặc dùng số lượng hàng làm `after_id` | Dữ liệu dự án khác bị lọt; ID khuyết làm trang bị lặp hoặc bỏ sót | Luôn lọc dự án và `id > after_id`, `ORDER BY id`, giới hạn 1..100; con trỏ tiếp theo là ID cuối đã trả. Thêm kiểm thử với hai dự án và ID không liên tiếp |
| Chỉ khai báo `relationship()` hoặc chỉ kiểm tra cha tồn tại trong Python | Không có khóa ngoại thực, hoặc cha bị xóa sau kiểm tra; đường ghi khác vẫn tạo dữ liệu mồ côi | Khai báo FK và áp dụng migration, bật FK trên SQLite, thống nhất quy tắc xóa; xử lý lỗi ràng buộc bên ngoài transaction thay vì nuốt lỗi |

## Bài thực hành

Các bài độc lập, dùng cơ sở dữ liệu thử nghiệm mới cho mỗi bài; ID dưới đây là dữ kiện fixture được gán tường minh, không phải giả định về bộ sinh ID của môi trường triển khai.

1. **Đếm không tải danh sách:** Dự án ID 10 có ba công việc ID 1, 3, 7 với `done` lần lượt là `False`, `True`, `False`; dự án ID 20 có công việc ID 9 đang mở. Không có dự án ID 99. Thêm `count_open_tasks(project_id) -> int` vào hợp đồng và cả hai adapter. Đầu ra phải là `2` cho dự án 10 và `0` cho ID 99; nộp truy vấn của mỗi nhánh, không dùng `len(list(...))` để đếm.
2. **Cách ly và kiểm tra biên phân trang:** Dự án ID 10 có công việc mở ID 4, 9, 12 và công việc đã xong ID 6. Dự án ID 20 có công việc mở ID 8 và đã xong ID 11. Viết kiểm thử hợp đồng cho `project_id=10, after_id=4, limit=1`, rồi gọi trang kế tiếp bằng con trỏ trả về. Đầu ra phải chỉ chứa ID 9 rồi ID 12. Thêm các kiểm chứng `after_id=-1`, `limit=0`, `limit=101` bị từ chối trước truy vấn dữ liệu.
3. **Tách chi tiết và tập hợp lớn:** Dự án ID 42 có 20.000 công việc mở. Màn hình ban đầu chỉ cần `id`, `slug`, `name` của dự án và tối đa 25 công việc. Thay đầu ra chi tiết bằng thông tin không chứa công việc, cung cấp danh sách con qua API phân trang. Nộp chữ ký hợp đồng mới, cấu trúc phản hồi và quy tắc con trỏ khi trang rỗng; mô tả cách bảo đảm không tải cả 20.000 hàng ở lần mở màn hình.
4. **Thiết kế ca chuyển công việc:** Công việc ID 7 thuộc dự án 10, tiêu đề `Chuẩn bị`, `done=False`; dự án 20 tồn tại, dự án 30 không tồn tại. Thiết kế thao tác chuyển công việc sang dự án đích, chỉ rõ nơi kiểm tra đích và nơi mở giao dịch. Nộp trình tự điều phối và ba ca kiểm thử: chuyển sang 20 thành công trả DTO với `project_id=20`; chuyển sang 30 báo `ProjectNotFound` và giữ nguyên dữ liệu; phát sinh `RuntimeError` sau bước cập nhật phải rollback về dự án 10. Không commit riêng trong các bước đọc/ghi.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Đếm ở cơ sở dữ liệu:** Bổ sung chữ ký `count_open_tasks(self, project_id: int) -> int` vào Protocol. Phương thức Django có thể viết:

   ```python
   def count_open_tasks(self, project_id: int) -> int:
       return Task.objects.filter(project_id=project_id, done=False).count()
   ```

   Trong adapter SQLAlchemy, nhập thêm `func` từ `sqlalchemy` rồi viết:

   ```python
   def count_open_tasks(self, project_id: int) -> int:
       statement = (
           select(func.count())
           .select_from(Task)
           .where(Task.project_id == project_id, Task.done.is_(False))
       )
       return int(self.session.scalar(statement))
   ```

   ID 1 và 7 được đếm cho dự án 10; ID 3 bị loại bởi trạng thái, ID 9 bị loại bởi dự án. Phép đếm không nhóm trả một hàng có giá trị 0 khi không có dữ liệu, nên ID 99 trả 0. Không cần truy vấn dự án trước, vì hợp đồng đã chọn kết quả này cho dự án thiếu.

2. **Kiểm thử phải có dữ liệu có thể lọt:** Trang đầu mong đợi `[9]`, trang kế tiếp dùng `after_id=9` và mong đợi `[12]`. ID 8 của dự án 20 là bẫy để phát hiện thiếu bộ lọc dự án; ID 6 phát hiện thiếu bộ lọc trạng thái. Kiểm chứng danh sách ID bằng đúng mảng kỳ vọng, không chỉ kiểm chứng độ dài. Ba đầu vào biên đều gây `ValueError` do `validate_page()`. Với Django có thể bọc từng ca lỗi trong `assertNumQueries(0)`; với SQLAlchemy có thể đếm sự kiện thực thi SQL trên engine thử nghiệm và xác nhận không có câu lệnh nào trong phạm vi gọi. Chạy cùng bộ dữ kiện cho hai adapter để kiểm tra đúng hợp đồng, không chỉ đúng một triển khai.

3. **Hợp đồng mới:** Dùng `get_header(project_id) -> ProjectHeader | None`, trong đó `ProjectHeader` chỉ có `id`, `slug`, `name`; giữ `list_open_tasks(project_id, *, after_id=0, limit=25) -> list[TaskView]`. Tầng điều phối dựng phản hồi gồm `project`, `items`, `next_after_id`, không đặt `tasks` trong header. Đặt `next_after_id` bằng ID phần tử cuối nếu trang có dữ liệu; trang rỗng cho `null` và kết thúc. Quy tắc đơn giản này có thể cần một lần đọc trang rỗng cuối cùng, không khẳng định có trang kế chỉ vì đã trả đủ 25 phần tử. Truy vấn header không eager-load tập công việc, truy vấn danh sách có giới hạn 25. Nhờ đó giảm bộ nhớ và kích thước phản hồi; phía gọi chủ động lấy trang kế và không còn giả định một DTO là ảnh chụp toàn bộ quan hệ. ID thiếu giữa các trang không ảnh hưởng vì con trỏ là giá trị ID, không phải số hàng.

4. **Một đơn vị công việc:** Hàm điều phối mở `atomic()` hoặc `SessionFactory.begin()`, kiểm tra công việc nguồn tồn tại và dự án đích tồn tại trong phạm vi được phép, cập nhật `project_id`, dựng DTO rồi để context kết thúc giao dịch. Adapter cung cấp thao tác kiểm tra/cập nhật, không commit. Khi thiếu dự án đích, ném `ProjectNotFound(30)` trước ghi; khi thiếu công việc nguồn cần lỗi ứng dụng riêng theo hợp đồng được bổ sung. Mỗi ca kiểm thử khởi tạo lại công việc ở dự án 10 và dùng lần đọc mới sau giao dịch để kiểm chứng: thành công thấy 20; thiếu đích vẫn thấy 10; lỗi sau cập nhật vẫn thấy 10. Khóa ngoại vẫn bắt buộc vì kiểm tra tồn tại không loại bỏ tranh chấp xóa đích. Kiểm tra tồn tại phục vụ lỗi nghiệp vụ, FK bảo vệ tính toàn vẹn, transaction bảo đảm nhiều bước cùng thành công hoặc cùng thất bại; không cơ chế nào thay thế hai cơ chế còn lại.

</details>

## Câu hỏi tự kiểm tra

1. Mô hình ORM, hợp đồng repository và DTO khác nhau ở trách nhiệm nào?
2. Vì sao `relationship()` hoặc `related_name` không thể thay thế ràng buộc khóa ngoại?
3. Khi nào dùng Django `select_related()`, khi nào dùng `prefetch_related()`? Việc gọi thêm `.filter()` trên tập đã prefetch có ý nghĩa gì?
4. Điều gì khác nhau giữa `Session.add()`, `flush()` và commit? Chỉ đóng Session có bảo đảm commit không?
5. Vì sao JOIN đếm công việc mở nên đặt điều kiện trạng thái trong `ON` của outer join thay vì `WHERE`? Vì sao đếm `Task.id` thay cho `count(*)`?
6. Phân trang theo ID đã có thứ tự ổn định có bảo đảm ảnh chụp nhất quán giữa hai lần gọi không? Một ID hợp lệ đã đủ để cho phép người gọi đọc dữ liệu chưa?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Model ORM ánh xạ cách lưu dữ liệu; repository diễn tả các thao tác mà ca sử dụng cần; DTO chuyển các giá trị đã tải qua ranh giới tầng. Giữ ba vai trò riêng giúp dịch vụ không phụ thuộc truy vấn trì hoãn và vòng đời kết nối.
2. `relationship()` và `related_name` phục vụ điều hướng đối tượng/quan hệ ở tầng ORM. FK ở cơ sở dữ liệu bảo vệ cả các đường ghi khác và tình huống tranh chấp. Riêng `related_name` chỉ đặt tên phía ngược; khóa ngoại do `ForeignKey` khai báo và migration triển khai, không do tên quan hệ tạo ra.
3. `select_related()` dùng JOIN cho quan hệ một giá trị như khóa ngoại, một-một; `prefetch_related()` ghép kết quả các truy vấn riêng, phù hợp tập hợp nhiều giá trị. `.filter()` biểu diễn truy vấn mới, không phải lọc Python trên cache `.all()`; muốn tải một tập con, cấu hình `Prefetch` rõ ràng.
4. `add()` đưa đối tượng vào Session, `flush()` gửi thay đổi đang chờ trong transaction hiện tại, commit kết thúc giao dịch thành công và làm thay đổi bền vững theo bảo đảm của backend. `with SessionFactory()` chủ yếu quản lý vòng đời Session, không tự commit; dùng khối `begin()` hoặc commit tường minh đúng nơi điều phối.
5. Điều kiện trong `ON` chỉ chọn các hàng con phù hợp mà vẫn giữ hàng cha không có con mở; điều kiện ở `WHERE` có thể loại hàng cha đó. `Task.id` là null trên hàng outer join không khớp nên `count(Task.id)` bằng 0, còn `count(*)` vẫn đếm hàng cha được giữ lại.
6. Không. Một công việc có thể đổi trạng thái giữa hai lần đọc; thứ tự/con trỏ không quyết định mức cô lập. ID cũng chỉ định danh hàng, không xác nhận quyền. Cần phạm vi người dùng/tenant và kiểm tra quyền, còn báo cáo ảnh chụp nhất quán cần chính sách giao dịch riêng.

</details>

## Checklist nghiệm thu

- [ ] Hợp đồng ghi rõ kết quả khi dự án thiếu, thứ tự công việc và giới hạn trang; hai adapter cho cùng kết quả trên cùng fixture.
- [ ] Model và lược đồ thực tế đều có FK, nullability và ràng buộc duy nhất đúng; migration đã được kiểm tra trên cơ sở dữ liệu sạch.
- [ ] Quy tắc xóa cha/con nhất quán với nghiệp vụ; kiểm thử SQLite đã bật FK trên từng kết nối.
- [ ] Dịch vụ chuẩn hóa tiêu đề và từ chối tiêu đề rỗng hoặc dài hơn 200 ký tự trước khi ghi.
- [ ] Mọi truy vấn danh sách lọc đúng dự án/phạm vi được phép, có thứ tự và giới hạn; kiểm thử có ít nhất hai dự án.
- [ ] Con trỏ dùng ID cuối, không dùng số lượng phần tử; test bao phủ ID khuyết, trang rỗng và giới hạn ngoài 1..100.
- [ ] Chiến lược eager loading đã được kiểm tra bằng số truy vấn; DTO vẫn đọc được sau khi đóng Session mà không tải quan hệ thêm.
- [ ] Hàm điều phối sở hữu giao dịch; test gây lỗi sau một bước ghi chứng minh rollback toàn bộ ca sử dụng.
- [ ] Lỗi cơ sở dữ liệu được xử lý sau rollback, không tiếp tục dùng giao dịch hỏng và không lộ SQL/tham số/bí mật cho người dùng cuối.
- [ ] Mỗi request/job có phạm vi Session riêng; không đưa Session, QuerySet hoặc model gắn phiên vào hàng đợi.
- [ ] Fixture tách biệt dữ liệu thật; hành vi phụ thuộc khóa, commit và backend đích có kiểm thử bổ sung ngoài SQLite trong bộ nhớ.

## Tổng kết

Một adapter tốt làm rõ dữ liệu nào được tải, truy vấn nào được thực hiện và giao dịch nào sở hữu thay đổi. Khi các ranh giới đó rõ ràng, cùng một ca sử dụng có thể chạy từ CLI, dịch vụ web hay worker nền mà không phải kéo cơ chế ORM ra khắp ứng dụng.

## Tài liệu tham khảo

- [Django 5.2 — QuerySet API reference](https://docs.djangoproject.com/en/5.2/ref/models/querysets/): Tra thời điểm đánh giá QuerySet, `select_related()`, `prefetch_related()`, `count()` và giới hạn truy vấn.
- [Django 5.2 — Database transactions](https://docs.djangoproject.com/en/5.2/topics/db/transactions/): Tra autocommit, khối `atomic()`, rollback và vị trí bắt lỗi cơ sở dữ liệu.
- [SQLAlchemy 2.0 — Basic Relationship Patterns](https://docs.sqlalchemy.org/en/20/orm/basic_relationships.html): Tra ánh xạ `Mapped`, khóa ngoại, `back_populates`, quan hệ một-nhiều và association object.
- [SQLAlchemy 2.0 — Session Basics](https://docs.sqlalchemy.org/en/20/orm/session_basics.html): Tra vòng đời Session, `sessionmaker.begin()`, flush, commit, rollback và giới hạn chia sẻ Session đồng thời.
- [SQLAlchemy 2.0 — Relationship Loading Techniques](https://docs.sqlalchemy.org/en/20/orm/queryguide/relationships.html): Tra `selectinload()`, `joinedload()` và yêu cầu `unique()` khi joined eager-load một tập hợp.
