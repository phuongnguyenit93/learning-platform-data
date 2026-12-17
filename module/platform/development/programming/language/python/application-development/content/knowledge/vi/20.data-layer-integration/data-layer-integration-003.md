# Gắn connection, Session hoặc AsyncSession với đơn vị công việc và vòng đời request, CLI hoặc worker

> **Trọng tâm bài học:** Gắn connection, Session hoặc AsyncSession với một đơn vị công việc cụ thể và chỉ công bố thành công khi transaction đã commit. **Nguyên tắc cốt lõi:** Dùng chung Engine và nhà máy ở vòng đời ứng dụng, nhưng giao trạng thái transaction cho một chủ sở hữu trong từng lần xử lý để luôn rollback và thu hồi tài nguyên đúng ranh giới.

## Mục tiêu học tập

- Phân biệt vòng đời của Engine, nhà máy Session, connection và trạng thái ORM trong một lần xử lý.
- Thiết kế một chủ sở hữu transaction cho request, lệnh CLI và message worker mà không để repository tự commit.
- Áp dụng `begin()`, `flush()`, `rollback()` và context manager để giữ các thay đổi liên quan cùng thành công hoặc cùng thất bại.
- Chuyển kết quả ORM thành DTO trước khi đóng Session và cấp AsyncSession riêng cho các task độc lập.
- Kiểm chứng đường thành công, lỗi sau flush và giao lại message bằng fixture cục bộ tách biệt.

Một chức năng “tạo công việc” có thể phải ghi hai bản ghi: công việc mới và nhật ký tạo công việc. Nếu mỗi hàm tự mở connection rồi tự commit, ứng dụng có thể lưu công việc nhưng thiếu nhật ký khi bước thứ hai thất bại. Ngược lại, giữ một Session toàn cục để dùng cho mọi request sẽ làm trạng thái của nhiều người dùng lẫn vào nhau và khiến transaction tồn tại quá lâu.

Trong ứng dụng Python, cần xác định hai điều riêng biệt: **các thao tác nào phải thành công hoặc thất bại cùng nhau**, và **thành phần nào chịu trách nhiệm thu hồi tài nguyên cơ sở dữ liệu**. Bài này dùng SQLAlchemy theo kiểu API 2.x để thiết kế hai ranh giới đó cho dịch vụ web, chương trình dòng lệnh và worker xử lý tác vụ nền. Các ví dụ chỉ dùng dữ liệu giả trên SQLite cục bộ; không cần thông tin đăng nhập hay cơ sở dữ liệu đang phục vụ người dùng.

## 1. Phân biệt tài nguyên dùng chung và trạng thái của một lần xử lý

| Thành phần | Vai trò | Phạm vi thường dùng |
| --- | --- | --- |
| `Engine` | Cấu hình truy cập cơ sở dữ liệu, dialect và quản lý pool connection | Một cấu hình dùng chung trong mỗi tiến trình ứng dụng |
| `Connection` | Đối tượng làm việc với một connection DBAPI được lấy ra sử dụng | Một đoạn xử lý dữ liệu có giới hạn |
| `Session` | Quản lý đối tượng ORM, identity map và transaction đồng bộ | Một đơn vị công việc, do một luồng xử lý sở hữu tại một thời điểm |
| `AsyncEngine` | Đầu mối truy cập cơ sở dữ liệu qua driver bất đồng bộ | Vòng đời ứng dụng bất đồng bộ; lưu ý cả event loop |
| `AsyncSession` | Giao diện ORM bất đồng bộ với trạng thái transaction riêng | Một đơn vị công việc trong một coroutine/task sở hữu nó |
| `sessionmaker` hoặc `async_sessionmaker` | Nhà máy tạo Session với cấu hình nhất quán | Dùng chung cùng ứng dụng; tạo instance mới cho từng lần xử lý |

`Engine` không phải một connection duy nhất luôn mở. Pool có thể giữ các connection vật lý để tái sử dụng, tùy cấu hình và dialect. `Connection.close()` thường trả connection về pool, không nhất thiết đóng ngay kết nối vật lý với máy chủ cơ sở dữ liệu.

`Session` cũng không đồng nghĩa với connection. Session thường chỉ lấy connection khi bắt đầu cần truy cập cơ sở dữ liệu, chẳng hạn thực thi câu lệnh hoặc flush. Session có thể tồn tại trước lúc đó. Sau khi commit, một Session còn mở có thể bắt đầu transaction khác khi tiếp tục được sử dụng. Vì vậy, “một Session trong một request” chưa đảm bảo “một transaction trong một request”.

Không chia sẻ cùng một `Session` cho các thread xử lý đồng thời. Không truyền cùng một `AsyncSession` vào nhiều coroutine chạy song song bằng `asyncio.gather()`. Đây là các đối tượng có trạng thái thay đổi, không phải client HTTP bất biến. Có thể dùng chung nhà máy để mỗi thread hoặc task tạo Session của chính nó.

## 2. Chọn đơn vị công việc trước khi chọn vị trí mở Session

**Đơn vị công việc** là tập hợp thao tác có chung một kết quả nghiệp vụ. Transaction cơ sở dữ liệu là cơ chế để áp dụng tính nguyên tử cho phần dữ liệu nằm trong cùng transaction đó.

Ví dụ với chức năng tạo công việc:

1. Kiểm tra đầu vào không rỗng.
2. Thêm bản ghi công việc.
3. Thêm bản ghi nhật ký gắn với công việc.
4. Commit cả hai, hoặc rollback cả hai nếu có lỗi.

Ranh giới hợp lý bao quanh bước 2 và 3. Không cần giữ transaction trong lúc chờ người dùng nhập tiêu đề hoặc trong lúc gọi một API ngoài kéo dài vài giây.

| Điểm vào | Ranh giới thường hợp lý | Khi cần chia nhỏ |
| --- | --- | --- |
| Request ghi dữ liệu | Một thao tác nghiệp vụ trong request | Request streaming, tổng hợp nhiều nguồn hoặc quy trình kéo dài |
| Lệnh CLI | Một lần thay đổi cấu hình hoặc một lô nhập dữ liệu có giới hạn | Tệp lớn, lệnh có nhiều giai đoạn hoặc cần tiếp tục sau lỗi |
| Worker | Một message, một job nhỏ hoặc một phần việc có checkpoint | Message chứa hàng triệu dòng hay công việc kéo dài |
| Request chỉ đọc | Một phạm vi đọc ngắn, kết thúc trước khi trả kết quả | Streaming dữ liệu lớn cần chiến lược phân trang riêng |

Một request có thể chỉ đọc và không cần commit thay đổi, nhưng câu `SELECT` vẫn có thể mở transaction, giữ snapshot hoặc giữ connection tùy cơ sở dữ liệu và cấu hình. Do đó, nhánh chỉ đọc cũng cần kết thúc phạm vi sử dụng tài nguyên.

### Một chủ sở hữu cho quyết định commit

Một cách tổ chức dễ kiểm soát là:

- Điểm vào như route, hàm thực thi lệnh hoặc hàm xử lý message xác định ranh giới đơn vị công việc.
- Hàm nghiệp vụ và repository nhận Session qua tham số.
- Repository có thể `add()`, truy vấn và `flush()` khi cần, nhưng không tự `commit()` hay `close()` Session do bên gọi cấp.
- Chủ sở hữu bên ngoài commit hoặc rollback, rồi đóng Session.

Nếu repository A commit trước khi gọi repository B, lỗi ở B không thể rollback dữ liệu A đã commit. Cả hai repository cùng nhận một Session sẽ tham gia cùng transaction đang được chủ sở hữu điều khiển, miễn là không bên nào tự kết thúc nó.

Quy tắc này không cấm một hàm chuyên biệt tự sở hữu transaction. Hàm đó phải được đặt tên và thiết kế như một điểm vào hoàn chỉnh, không được âm thầm commit khi được dùng như một bước bên trong nghiệp vụ lớn hơn.

## 3. Hiểu rõ begin, flush, commit, rollback và close

| Thao tác | Điều nó thực hiện | Điều nó không đảm bảo |
| --- | --- | --- |
| `begin()` | Tạo phạm vi transaction tường minh | Không tự xác định ranh giới nghiệp vụ thay người thiết kế |
| `flush()` | Đẩy thay đổi đang chờ xuống cơ sở dữ liệu trong transaction hiện tại | Không làm dữ liệu bền vững như một commit thành công |
| `commit()` | Flush nếu cần rồi commit transaction | Không đồng thời commit việc gửi email hoặc xác nhận message ở broker |
| `rollback()` | Hủy phần thay đổi chưa commit của transaction | Không hoàn tác một transaction đã commit trước đó |
| `close()` | Kết thúc việc dùng Session, giải phóng các tài nguyên nó đang giữ | Không phải thao tác commit |

Với SQLAlchemy, cách gọn để sở hữu đủ cả Session và transaction là:

```python
with SessionFactory.begin() as session:
    result = perform_business_operation(session)
# Thoát bình thường: commit thành công rồi đóng Session.
# Ngoại lệ thoát khỏi khối: rollback rồi đóng Session.
```

Nếu cần tách hai vòng đời, hãy thể hiện chúng thành hai lớp:

```python
with SessionFactory() as session:
    with session.begin():
        result = perform_business_operation(session)
    # Transaction đã kết thúc; Session chỉ đóng ở cuối khối ngoài.
```

Hai dạng này đều dựa vào context manager để xử lý đường thành công và đường lỗi. Chỉ `with SessionFactory() as session:` thì chưa có chính sách commit tự động. Nếu bỏ quên commit, thay đổi chưa commit sẽ không được lưu chỉ vì Session được đóng.

### Cẩn thận với transaction tự bắt đầu

Theo cơ chế `autobegin` thông thường, truy vấn bằng Session có thể làm Session bắt đầu transaction. Đoạn sau dễ phát sinh lỗi vì `begin()` được gọi sau khi transaction đã tồn tại:

```python
with SessionFactory() as session:
    existing = session.get(Task, task_id)  # Có thể đã bắt đầu transaction.
    with session.begin():                # Không phải cách “bọc lại” an toàn.
        existing.title = "Đã sửa"
```

Thay vào đó, mở phạm vi `begin()` trước cả thao tác đọc thuộc nghiệp vụ:

```python
with SessionFactory.begin() as session:
    existing = session.get(Task, task_id)
    if existing is None:
        raise LookupError("Không tìm thấy công việc")
    existing.title = "Đã sửa"
```

`begin_nested()` tạo savepoint khi được hỗ trợ; nó không phải cách chữa mặc định cho việc không biết ai đang sở hữu transaction. Savepoint cũng không biến commit ở repository thành thiết kế an toàn.

## 4. Sản phẩm mẫu: cùng transaction cho dữ liệu và nhật ký

Ví dụ đầy đủ dưới đây cần thư viện SQLAlchemy trong môi trường Python của người học. Có thể lưu nội dung mã thành `uow_sync.py` khi tự thực hành. SQLite `:memory:` tạo dữ liệu tạm trong bộ nhớ; dữ liệu mất khi chương trình kết thúc. `create_all()` chỉ dùng để dựng fixture của bài, không thay thế migration trong ứng dụng triển khai thực tế.

**Kịch bản đầu-cuối:** Một lệnh CLI nhận tiêu đề `Thử vòng đời dữ liệu`, dựng cơ sở dữ liệu rỗng trong bộ nhớ, tạo công việc và nhật ký `created`, commit rồi in DTO. Đầu ra mong đợi là `TaskResult(id=1, title='Thử vòng đời dữ liệu')`; trong fixture mới này, trước khi dispose có đúng một dòng `task` và một dòng `audit_log` liên kết với nhau. Không có dịch vụ ngoài hoặc dữ liệu thật tham gia.

```python
from dataclasses import dataclass

from sqlalchemy import ForeignKey, String, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session
from sqlalchemy.orm import mapped_column, sessionmaker


class Base(DeclarativeBase):
    pass


class Task(Base):
    __tablename__ = "task"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200), unique=True)


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("task.id"))
    action: Mapped[str] = mapped_column(String(40))


@dataclass(frozen=True)
class TaskResult:
    id: int
    title: str


def create_task(session: Session, title: str) -> TaskResult:
    normalized = title.strip()
    if not normalized:
        raise ValueError("Tiêu đề không được để trống")

    task = Task(title=normalized)
    session.add(task)
    session.flush()  # Có id để tạo nhật ký; chưa commit.

    session.add(AuditLog(task_id=task.id, action="created"))
    return TaskResult(id=task.id, title=task.title)


def main() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    factory = sessionmaker(bind=engine)
    try:
        Base.metadata.create_all(engine)
        with factory.begin() as session:
            result = create_task(session, "Thử vòng đời dữ liệu")
        print(result)  # Chỉ công bố thành công sau khi commit đã hoàn tất.
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
```

Ba quyết định thiết kế cần đối chiếu khi áp dụng:

1. **Một nhà máy, một phạm vi nghiệp vụ:** `main()` sở hữu Engine và `factory.begin()`, còn `create_task()` chỉ nhận Session. Nhờ vậy hai bảng cùng nằm trong một transaction mà hàm nghiệp vụ không bị gắn chặt vào CLI.
2. **Flush để có khóa, không commit sớm:** `session.flush()` lấy `task.id` cho nhật ký nhưng vẫn cho phép rollback công việc nếu bước tiếp theo thất bại. Commit giữa hai lần ghi sẽ phá vỡ tính nguyên tử này.
3. **Kết quả độc lập với tài nguyên:** DTO bất biến được tạo từ dữ liệu đã có, nhưng chỉ in sau khi thoát transaction bình thường; `finally` thu hồi Engine kể cả khi có lỗi. Không cần giữ Session để đọc kết quả.

**Nhánh ngoại lệ:** Trong một fixture rỗng khác, thay tiêu đề bằng chuỗi chỉ chứa khoảng trắng thì `ValueError` thoát khỏi transaction, không in thông báo thành công và không có dòng nào trong hai bảng. Nếu giả lập lỗi ngay sau `flush()` đã lấy id, transaction vẫn rollback cả lần tạo; mục kiểm chứng bên dưới minh họa cách quan sát bằng Session mới. Nếu nhập trùng tiêu đề trong cùng cơ sở dữ liệu còn sống, unique constraint có thể gây `IntegrityError` ở flush; lần ghi lỗi không tạo thêm công việc hay nhật ký.

`create_task()` không biết mình được gọi từ HTTP, CLI hay worker. Nó dùng đúng Session bên gọi cung cấp và không tự kết thúc transaction. Nếu việc ghi nhật ký thất bại trong lúc flush khi commit, transaction cũng rollback bản ghi công việc đã được flush trước đó.

Kết quả trả ra là `TaskResult`, chỉ chứa số nguyên và chuỗi. Bên gọi không cần giữ Session để đọc kết quả này. Đây là cách tránh phụ thuộc ngầm vào lazy loading sau khi transaction hoặc Session đã kết thúc.

Mặc định, commit có thể làm các thuộc tính ORM bị hết hạn và lần đọc sau phải nạp lại từ cơ sở dữ liệu. Một đối tượng ORM đã bị tách khỏi Session không thể tự thực hiện truy vấn đó. Vì vậy, đừng coi việc trả thẳng `Task` ra khỏi phạm vi Session là hợp đồng dữ liệu ổn định. Với ví dụ này, id đã có sau `flush()` và tiêu đề là giá trị đã chuẩn hóa nên có thể tạo DTO trước commit; nếu commit thất bại thì DTO cũng không được trả ra khỏi hàm thực thi. Với cột do máy chủ sinh hoặc trigger cập nhật, hãy chủ động nạp giá trị cần dùng trước khi tách khỏi Session.

### Khi chỉ cần SQL Core

Không cần tạo Session nếu một đoạn mã chỉ dùng SQL Core. Chủ sở hữu transaction có thể là `engine.begin()`:

```python
# engine và các bảng đã được tạo như ví dụ trước.
with engine.begin() as connection:
    inserted = connection.execute(
        Task.__table__.insert().values(title="Ghi bằng Core")
    )
    task_id = inserted.inserted_primary_key[0]
    connection.execute(
        AuditLog.__table__.insert().values(
            task_id=task_id,
            action="created",
        )
    )
# Cả hai INSERT được commit, hoặc cùng rollback khi có ngoại lệ.
```

Đây là đoạn thay thế cách thực hiện nghiệp vụ trong cùng phạm vi đang sở hữu `engine`, không đặt sau `main()` khi engine đã được thu hồi. Dùng `engine.connect()` thì mới chỉ mở phạm vi connection; muốn tự động commit/rollback một nhóm lệnh, hãy thêm transaction tường minh hoặc dùng `engine.begin()` như trên. Không thực hiện hai câu lệnh thuộc cùng nghiệp vụ trên hai connection riêng rồi kỳ vọng chúng tự trở thành một transaction.

## 5. Gắn Session với request web

Một ứng dụng web thường tạo Engine và nhà máy Session khi tiến trình ứng dụng khởi động. Mỗi request cần dữ liệu sẽ tạo Session riêng. Khi request kết thúc, Session phải được đóng kể cả khi route ném lỗi. Không tạo và hủy Engine cho từng request vì làm mất lợi ích tái sử dụng pool.

Sơ đồ cho request ghi dữ liệu ngắn:

```mermaid
flowchart TD
    A["Nhận request và kiểm tra đầu vào"] --> B["Tạo Session riêng"]
    B --> C["Begin trước thao tác đọc và ghi"]
    C --> D["Đọc dữ liệu, ghi công việc và nhật ký"]
    D --> E["Tạo DTO từ giá trị đã nạp"]
    E --> F["Commit transaction"]
    D -->|"Lỗi truy vấn hoặc flush"| R["Rollback transaction"]
    F -->|"Thành công"| G["Chuẩn bị phản hồi thành công"]
    F -->|"Lỗi commit"| R
    R --> H["Phân loại lỗi; không báo thành công"]
    G --> I["Đóng Session và trả tài nguyên"]
    H --> I
```

Trong thực tế, thứ tự đóng Session và hoàn tất phản hồi còn phụ thuộc framework. Điều quan trọng là không gửi phản hồi thành công trước khi thao tác commit cần thiết đã thành công, và không trông cậy vào cleanup muộn để phát hiện lỗi ghi dữ liệu.

Nhánh lỗi commit trong sơ đồ mô tả việc thoát context và cố gắng thu hồi tài nguyên, không khẳng định máy chủ chắc chắn đã rollback khi kết nối mất giữa commit. Trường hợp kết quả commit chưa rõ cần tra cứu lại bằng khóa nghiệp vụ như mục xử lý lỗi.

### Dependency thu hồi tài nguyên, route sở hữu transaction

Ví dụ FastAPI đồng bộ sau minh họa sự phân chia trách nhiệm. Phần này dùng `Base`, `TaskResult` và `create_task()` của ví dụ trước. Đây là một điểm vào web riêng, không chạy cùng `main()` của CLI. Tệp SQLite dùng tên cục bộ `request_demo.db` để tránh phụ thuộc connection bộ nhớ giữa các thread.

```python
from collections.abc import Iterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from uow_sync import Base, create_task


engine = create_engine("sqlite+pysqlite:///request_demo.db")
SessionFactory = sessionmaker(bind=engine)


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)  # Chỉ dựng bảng cho demo cục bộ.
    try:
        yield
    finally:
        engine.dispose()


app = FastAPI(lifespan=lifespan)


class TaskInput(BaseModel):
    title: str


def get_session() -> Iterator[Session]:
    with SessionFactory() as session:
        yield session  # Chỉ đảm bảo đóng; không commit ở teardown.


@app.post("/tasks", status_code=201)
def post_task(
    payload: TaskInput,
    session: Session = Depends(get_session),
):
    try:
        with session.begin():
            result = create_task(session, payload.title)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except IntegrityError as exc:
        # Với schema demo này, xung đột dự kiến là tiêu đề trùng.
        raise HTTPException(status_code=409, detail="Tiêu đề bị trùng") from exc

    return {"id": result.id, "title": result.title}
```

Phạm vi `try` bao gồm cả lúc thoát `session.begin()`, vì commit ở cuối khối cũng có thể thất bại. Khi nhánh `except` chạy, context manager đã rollback transaction. Dependency sau đó đóng Session dù route trả về hay ném ngoại lệ.

Trong ứng dụng thực tế có nhiều constraint, không được gán mọi `IntegrityError` thành “tiêu đề bị trùng”. Cần phân loại lỗi dự kiến bằng thông tin constraint/dialect phù hợp; lỗi ngoài dự kiến phải theo luồng báo lỗi máy chủ và được ghi nhận nội bộ. Không đưa nguyên văn lỗi SQL, tham số nhạy cảm hoặc chuỗi kết nối vào phản hồi.

Các dependency khác dùng cùng Session không nên truy vấn trước khi route gọi `begin()` nếu hợp đồng của route giả định chưa có transaction. Nếu cần đọc quyền truy cập và dữ liệu nghiệp vụ trong cùng transaction, hãy chuyển chúng vào bên trong ranh giới đó. Nếu xác thực thuộc phạm vi dữ liệu độc lập, cấp cho nó một phạm vi riêng có chủ sở hữu rõ ràng thay vì âm thầm dùng lại Session đang chuẩn bị cho route.

### Không kéo Session sang công việc ngoài request

- Tác vụ nền nhận id hoặc payload đơn giản rồi tự mở Session mới, không giữ Session do dependency của request cấp.
- Không trả generator đang lazy-load ORM sau khi Session đã đóng. Với streaming lớn, thiết kế cơ chế đọc theo trang hoặc phạm vi connection chuyên biệt và xử lý cả trường hợp client ngắt kết nối.
- Không giữ transaction chờ gọi dịch vụ ngoài nếu có thể tách việc chờ ra. Nếu cần ghi dữ liệu và phát sự kiện tin cậy, có thể ghi bản ghi outbox cùng transaction rồi để worker gửi sau.
- Với máy chủ nhiều process, tạo hoặc khởi tạo lại tài nguyên pool đúng vòng đời mỗi process. Không để các process con đồng thời sử dụng connection đang được process cha giữ qua thao tác fork.

## 6. AsyncSession: cùng nguyên tắc, khác cách thực hiện I/O

`AsyncSession` không làm đơn vị công việc tự động an toàn khi chạy song song. Nó vẫn giữ trạng thái transaction và đối tượng ORM; mỗi task sở hữu một instance riêng. Dùng async chỉ khi chuỗi thư viện và driver hỗ trợ async, không đưa các truy vấn đồng bộ chặn lâu vào event loop rồi kỳ vọng `async def` tự giải quyết.

Đoạn sau là chương trình bất đồng bộ riêng, dùng driver `aiosqlite` và các model/DTO từ `uow_sync.py`:

```python
import asyncio

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from uow_sync import AuditLog, Base, Task, TaskResult


def normalize_title(title: str) -> str:
    normalized = title.strip()
    if not normalized:
        raise ValueError("Tiêu đề không được để trống")
    return normalized


async def create_task_async(
    session: AsyncSession,
    title: str,
) -> TaskResult:
    task = Task(title=normalize_title(title))
    session.add(task)  # Thay đổi trạng thái cục bộ, không có await.
    await session.flush()  # Có I/O để nhận id và kiểm tra constraint.
    session.add(AuditLog(task_id=task.id, action="created"))
    return TaskResult(id=task.id, title=task.title)


async def main() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

        async with factory.begin() as session:
            result = await create_task_async(session, "Công việc async")
        print(result)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
```

`async with factory.begin()` tạo Session, quản lý transaction và đóng Session khi thoát khối. `session.add()` không cần `await`, còn `flush()`, các lệnh thực thi SQL, commit/rollback/close ở giao diện async có thể cần I/O. Context manager đã quản lý các thao tác kết thúc trong ví dụ.

`expire_on_commit=False` thường được chọn cho async để các giá trị đã nạp không tự hết hạn sau commit. Nó không tự nạp relationship chưa được tải, không tránh mọi dạng I/O ngầm và không bảo đảm dữ liệu luôn mới so với transaction khác. Hãy chủ động chọn cột, dùng eager loading thích hợp hoặc `refresh()` có `await` cho dữ liệu cần trả về. Trả DTO vẫn giúp ranh giới dữ liệu rõ ràng hơn.

Trong ứng dụng ASGI, tạo AsyncEngine và nhà máy trong vòng đời ứng dụng, thu hồi chúng khi shutdown. Không lấy một AsyncEngine đang có pool connection từ một lần `asyncio.run()` để dùng tùy tiện trong event loop khác. Không gọi `asyncio.run()` cho từng request trên một server đã có event loop; route async chỉ `await` các hàm nghiệp vụ.

### Cạnh tranh và hủy tác vụ

Đoạn này không hợp lệ về quyền sở hữu Session:

```python
async with factory() as session:
    await asyncio.gather(
        create_task_async(session, "Một"),
        create_task_async(session, "Hai"),
    )
```

Nếu hai thay đổi phải nguyên tử, chạy tuần tự trong **một** transaction:

```python
async with factory.begin() as session:
    first = await create_task_async(session, "Một")
    second = await create_task_async(session, "Hai")
```

Nếu chúng độc lập và thực sự cần chạy song song, mỗi coroutine tự tạo Session và transaction riêng. Khi đó, một coroutine thành công không được tự động rollback chỉ vì coroutine còn lại thất bại. Cần chấp nhận hoặc thiết kế xử lý kết quả từng phần, đồng thời giới hạn mức song song để không vượt khả năng pool và cơ sở dữ liệu.

Khi request bị hủy hoặc worker dừng, phải để việc thoát context thực hiện cleanup. Không nuốt lỗi hủy tác vụ rồi tiếp tục báo thành công; `except Exception` cũng không nên được dùng như giả định rằng nó bắt được mọi hình thức hủy trong async. Với shutdown có thời hạn, cần dành thời gian cho task đang xử lý kết thúc hoặc rollback, rồi mới dispose engine. Việc commit bị gián đoạn do mất kết nối có thể để lại kết quả chưa xác định đối với client; không suy ra chắc chắn rằng cơ sở dữ liệu đã rollback chỉ vì bên gọi nhận ngoại lệ.

## 7. CLI và worker: Session theo lần xử lý, không theo thời gian sống của tiến trình

### Lệnh CLI ngắn

Với một lệnh ngắn, `main()` có thể sở hữu Engine và `factory.begin()` như ví dụ đồng bộ. Đọc tham số, đọc tệp và kiểm tra định dạng trước khi mở transaction nếu các bước đó chưa cần dữ liệu từ cơ sở dữ liệu. Chỉ in thông báo thành công hoặc trả mã thoát thành công sau khi thoát khối transaction bình thường.

Với nhập dữ liệu lớn, có hai lựa chọn cần tuyên bố rõ:

- **Một transaction cho toàn bộ tệp:** không có kết quả dở dang nếu rollback, nhưng có thể giữ lock, connection và nhiều trạng thái ORM lâu.
- **Một transaction cho từng lô:** tài nguyên được giải phóng sớm hơn, có thể tiếp tục từ checkpoint; những lô đã commit không bị rollback khi lô sau lỗi.

Không đổi từ cách thứ nhất sang cách thứ hai chỉ để tăng tốc mà vẫn tuyên bố lệnh “thành công hoặc thất bại toàn bộ”. Checkpoint phải phản ánh phần đã commit. Nếu checkpoint được lưu trong cùng cơ sở dữ liệu, có thể ghi nó cùng transaction với lô tương ứng. Không cập nhật checkpoint bên ngoài trước khi commit lô.

### Worker tồn tại lâu

Worker có thể giữ Engine và nhà máy suốt vòng đời process, nhưng mỗi message nên dùng Session mới. Không tạo Session trước vòng lặp rồi tái sử dụng vô hạn: một lỗi flush có thể làm Session cần rollback, identity map có thể giữ trạng thái cũ và transaction dễ kéo dài xuyên qua nhiều message.

Mẫu tối giản sau nhận nhà máy Session từ worker và nhận hàm xác nhận message qua tham số:

```python
def handle_message(message, factory, acknowledge):
    with factory.begin() as session:
        result = create_task(session, message["title"])

    # Chỉ tới đây khi dữ liệu đã commit thành công.
    acknowledge(message["id"])
    return result
```

Nếu nghiệp vụ hoặc commit thất bại, hàm không gọi xác nhận. Cách retry, đưa vào hàng đợi lỗi hoặc từ chối message thuộc chính sách của consumer và broker, không được ngầm đồng nhất với thao tác rollback.

Mẫu trên **chưa đủ để chống xử lý lặp**. Worker có thể commit thành công rồi dừng trước khi xác nhận; broker sẽ giao lại message. Muốn xử lý giao lại an toàn, có thể dùng khóa nghiệp vụ duy nhất hoặc bảng inbox có khóa duy nhất là id message. Việc ghi dấu đã xử lý và thay đổi nghiệp vụ phải nằm trong cùng transaction, và xử lý được trường hợp hai worker nhận cùng id. Chỉ `SELECT` xem id đã tồn tại rồi mới làm không đủ chống cuộc đua; cần constraint hoặc cơ chế đồng bộ của cơ sở dữ liệu.

Đặc biệt, không coi lỗi tiêu đề trùng trong schema demo là bằng chứng message đã được xử lý: hai message khác id vẫn có thể dùng cùng một tiêu đề. Cần khóa idempotency thể hiện đúng danh tính thao tác.

Nếu job có nhiều lần gọi API ngoài hoặc thời gian tính toán dài, lấy dữ liệu đầu vào trong một transaction ngắn, đóng nó, thực hiện phần việc dài, rồi mở transaction mới để ghi kết quả. Khi ghi, kiểm tra lại phiên bản hoặc điều kiện nghiệp vụ vì dữ liệu có thể đã thay đổi trong khoảng giữa. Cách chia này đổi tính nguyên tử của cả quy trình, nên cần trạng thái job và quy tắc phục hồi rõ ràng.

## 8. Xử lý lỗi đúng ranh giới

Lỗi cơ sở dữ liệu có thể xuất hiện ở truy vấn, `flush()` hoặc chính `commit()`. Vì vậy, cần bảo vệ toàn bộ phạm vi transaction chứ không chỉ dòng `session.add()`.

Các nguyên tắc thực hành:

1. **Để lỗi thoát khỏi khối transaction trước khi chuyển thành kết quả lỗi.** Nếu bắt lỗi rồi trả về ngay bên trong `with session.begin()`, context manager có thể thấy đường thoát bình thường. Sau lỗi flush, Session cũng cần rollback trước khi được dùng tiếp. Cách dễ hiểu nhất là bắt lỗi ở ngoài khối và đóng Session khi hết đơn vị công việc.
2. **Retry cả đơn vị công việc khi có căn cứ.** Deadlock hoặc xung đột serialization có thể cho phép retry theo chính sách của hệ cơ sở dữ liệu. Mỗi lần thử cần transaction mới, thường với Session mới, số lần giới hạn và thời gian chờ phù hợp. Không retry vô hạn một lỗi validation, constraint nghiệp vụ hay câu SQL sai.
3. **Đánh giá tác dụng phụ trước khi retry.** Nếu lần thử trước đã gửi email hoặc thu tiền, chạy lại toàn bộ có thể tạo tác dụng phụ lặp. Transaction SQL không bao trùm các hệ thống đó. Dùng outbox, idempotency hoặc một quy trình phối hợp thích hợp.
4. **Phân biệt rollback xác nhận được và kết quả commit chưa rõ.** Khi mất kết nối lúc commit, cần tra cứu trạng thái qua khóa nghiệp vụ trước khi quyết định thử lại thao tác có thể bị lặp.
5. **Đóng phạm vi của mình, không đóng phạm vi của bên gọi.** Repository không gọi `engine.dispose()` hay đóng Session được inject. Ứng dụng dừng nhận việc mới, chờ các đơn vị công việc đang chạy kết thúc, rồi mới dispose engine của nó.

`scoped_session` có thể hỗ trợ tra cứu Session theo scope, nhưng không thay thế quyết định phạm vi. Nếu dùng nó, phải cấu hình khóa scope phù hợp và gọi `remove()` ở teardown. Scope theo thread không tự nhiên tương đương request trong môi trường async. Truyền Session tường minh qua dependency hoặc tham số thường dễ quan sát hơn trong mã mới.

## 9. Tự kiểm tra bằng fixture cục bộ

Có thể kiểm tra các đặc tính sau trên database thử nghiệm tách biệt. Không dùng database đang có dữ liệu thật. Nếu SQLite được dùng thay cho hệ quản trị triển khai thực tế, bài kiểm tra chỉ xác nhận được hành vi trong giới hạn SQLite, không chứng minh mức cô lập hoặc hành vi khóa giống máy chủ production.

| Tình huống | Kết quả cần quan sát |
| --- | --- |
| Tạo một công việc hợp lệ | Có đúng một công việc và một nhật ký sau commit |
| Ném lỗi sau `flush()` tạo Task nhưng trước khi thêm nhật ký | Cả công việc lẫn nhật ký của lần thử không được lưu |
| Lỗi tiêu đề trùng | Không ghi thêm dữ liệu; lần xử lý mới bằng Session mới vẫn hoạt động |
| Đọc DTO sau khi Session đóng | Đọc được id và title mà không truy vấn cơ sở dữ liệu |
| Hai lần xử lý liên tiếp trong một worker | Có hai Session riêng, không giữ transaction xuyên qua lúc chờ message |
| Hủy task async hoặc route ném lỗi | Phạm vi sử dụng kết thúc, không tiếp tục giữ connection của công việc đã bỏ |

Đoạn minh họa kiểm tra rollback dưới đây dùng các model và hàm đã định nghĩa. Đặt nó trong phạm vi thử nghiệm sở hữu engine riêng, không ghép vào server đang phục vụ request:

```python
from sqlalchemy import func, select


def verify_rollback(factory) -> None:
    try:
        with factory.begin() as session:
            create_task(session, "Phải rollback")
            raise RuntimeError("Lỗi giả lập trước commit")
    except RuntimeError:
        pass

    # Dùng Session mới để quan sát trạng thái đã được lưu.
    with factory() as session:
        task_count = session.scalar(
            select(func.count())
            .select_from(Task)
            .where(Task.title == "Phải rollback")
        )
        assert task_count == 0
```

Đây là kiểm tra đường rollback sau khi `Task` đã được flush, không chỉ sau `add()` trong bộ nhớ. Với fixture rỗng cũng nên kiểm tra số nhật ký bằng 0. Ngoài kiểm tra kết quả, khi triển khai có thể theo dõi thời gian transaction, thời gian chờ pool, số connection đang được mượn và số lần rollback. Các số liệu này giúp phân biệt “cơ sở dữ liệu chậm” với “ứng dụng quên trả connection”.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Tạo một Session toàn cục rồi truyền cho mọi request hoặc dùng chung AsyncSession trong `gather()` | Transaction và identity map là trạng thái có thể thay đổi; các lần xử lý đồng thời can thiệp nhau | Dùng chung nhà máy, tạo một Session cho mỗi scope; tác vụ async độc lập dùng Session riêng, nghiệp vụ nguyên tử thì thực hiện tuần tự trong một transaction |
| Repository ghi Task rồi tự `commit()` trước khi ghi AuditLog | Lỗi ở bước nhật ký không thể rollback phần Task đã commit | Truyền cùng Session vào hai thao tác; chỉ chủ sở hữu ngoài cùng dùng `factory.begin()` để commit một lần |
| Chỉ dùng `with factory()` rồi in “thành công” sau `add()` | Khối này đóng Session chứ không commit; thay đổi có thể bị hủy lúc đóng | Dùng `with factory.begin()` và chỉ in hoặc trả kết quả thành công sau khi khối đã thoát bình thường |
| Gọi `session.get()` rồi mới `session.begin()` trên cùng Session | Autobegin có thể đã tạo transaction, dẫn tới lỗi transaction đang tồn tại | Mở `begin()` trước cả truy vấn thuộc nghiệp vụ; không chữa bằng `begin_nested()` nếu không cần savepoint |
| Bắt `IntegrityError` trong khối transaction rồi tiếp tục truy vấn | Flush lỗi khiến transaction cần rollback; bắt lỗi bên trong cũng che đường thoát lỗi khỏi context | Đặt `try/except` ngoài khối `begin()`, để rollback hoàn tất; lần xử lý tiếp theo dùng Session mới |
| Truyền ORM Task hoặc Session của request vào background job | Request đóng tài nguyên trước khi job đọc thuộc tính; lazy loading hoặc transaction cũ không còn phù hợp | Truyền id/payload đơn giản, job mở Session mới; khi trả HTTP thì dùng DTO chứa các giá trị đã nạp |
| Worker acknowledge trước commit hoặc retry khi commit mất kết nối mà không đối chiếu | Message có thể mất dù dữ liệu chưa lưu, hoặc thay đổi bị lặp khi commit đã thành công | Chỉ acknowledge sau commit xác nhận được; dùng khóa idempotency/inbox và tra cứu kết quả chưa rõ trước khi retry |

## Bài thực hành

Các bài dùng fixture SQLite cục bộ tách biệt, ban đầu rỗng; không dùng chung dữ liệu giữa các bài. Với bài cần mã nguồn, sử dụng định nghĩa model và `create_task()` của sản phẩm mẫu, nhưng tự viết phạm vi sở hữu tài nguyên theo đề.

### Bài 1 — Dựng phạm vi connection cho hai lần ghi

Đầu vào: Engine SQLite trong bộ nhớ, hai bảng `Task` và `AuditLog` đã được tạo, chưa có dữ liệu; tiêu đề là `Core-01`, action là `created`. Chỉ dùng SQL Core, không dùng Session. Viết một phạm vi transaction thêm Task rồi thêm AuditLog theo id vừa sinh. Đầu ra: mã xử lý và truy vấn kiểm chứng bằng connection mới sau commit, quan sát đúng một Task và một AuditLog cùng `task_id`; giải thích vì sao `engine.connect()` đơn thuần chưa đủ.

### Bài 2 — Chứng minh rollback sau flush

Đầu vào: fixture rỗng, nhà máy Session được bind với Engine của fixture và tiêu đề `Rollback-02`. Dùng `create_task()` để Task đã được flush, sau đó ném `RuntimeError` trước khi thoát transaction. Đầu ra: hàm kiểm chứng dùng Session mới, assert số Task và AuditLog đều bằng 0; sau đó tạo `Recovery-02` trong một đơn vị công việc mới và assert mỗi bảng có một dòng. Nêu nơi bắt lỗi để lần ghi sau không bị ảnh hưởng.

### Bài 3 — Chọn ranh giới async theo tính nguyên tử

Đầu vào: một AsyncEngine cục bộ với driver `aiosqlite`, model và hàm `create_task_async()` đã nêu; hai tiêu đề là `Async-03-A` và `Async-03-B`. Yêu cầu nghiệp vụ là tạo cả hai công việc cùng nhật ký, hoặc không giữ bất kỳ thay đổi nào. Một bản nháp đang truyền một AsyncSession cho hai lệnh trong `asyncio.gather()`. Đầu ra: sửa phần xử lý để đúng yêu cầu, chỉ rõ chủ sở hữu Session, và mô tả kết quả nếu ném lỗi sau khi tạo công việc đầu tiên. Giải thích vì sao tách thành hai Session để chạy song song lại thay đổi cam kết nguyên tử.

### Bài 4 — Thiết kế vòng đời worker và giao lại message

Một worker nhận hai message độc lập, id `demo-101` và `demo-102`. Mỗi message yêu cầu tạo một công việc và nhật ký. Message đầu có tiêu đề hợp lệ, message sau cố ý gây lỗi ngay sau `flush()` công việc.

Hãy xác định:

- Engine, nhà máy Session, Session và transaction nằm ở đâu trong vòng đời worker?
- Dữ liệu nào còn lại sau hai lần xử lý nếu mỗi message là một đơn vị công việc?
- Có được truyền Session của message đầu cho message thứ hai không?
- Worker cần thêm gì nếu `demo-101` được giao lại sau khi đã commit nhưng chưa được xác nhận?

Đầu ra: một bảng vòng đời cho bốn thành phần trên, số dòng còn lại trong mỗi bảng sau hai message, và quy tắc acknowledge khi commit thành công, rollback hoặc kết quả commit chưa rõ. Bổ sung điều kiện constraint cần có để hai worker đồng thời nhận cùng id không cùng tạo dữ liệu nghiệp vụ.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1.** Transaction bao quanh cả hai câu INSERT; việc kiểm tra đặt sau khi context đã commit. Ví dụ, với `engine`, `Task`, `AuditLog` đã được cung cấp:

```python
from sqlalchemy import func, select

with engine.begin() as connection:
    inserted = connection.execute(
        Task.__table__.insert().values(title="Core-01")
    )
    task_id = inserted.inserted_primary_key[0]
    connection.execute(
        AuditLog.__table__.insert().values(task_id=task_id, action="created")
    )

with engine.connect() as connection:
    assert connection.scalar(
        select(func.count()).select_from(Task.__table__)
    ) == 1
    assert connection.scalar(
        select(func.count()).select_from(AuditLog.__table__)
    ) == 1
    assert connection.scalar(
        select(AuditLog.__table__.c.task_id)
    ) == task_id
```

`engine.begin()` sở hữu cả transaction và connection. `engine.connect()` chỉ sở hữu phạm vi connection; nếu dùng nó để ghi thì phải bổ sung chính sách commit/rollback. Nhánh kiểm tra chỉ đọc ở đây không cần commit thay đổi và vẫn được đóng đúng phạm vi.

**Bài 2.** Bắt lỗi ở ngoài context để lỗi kích hoạt rollback, rồi dùng Session mới để quan sát và xử lý lần tiếp theo:

```python
from sqlalchemy import func, select


def verify_failure_and_recovery(factory):
    try:
        with factory.begin() as session:
            create_task(session, "Rollback-02")
            raise RuntimeError("Lỗi giả lập sau flush")
    except RuntimeError:
        pass

    with factory() as session:
        assert session.scalar(select(func.count()).select_from(Task)) == 0
        assert session.scalar(select(func.count()).select_from(AuditLog)) == 0

    with factory.begin() as session:
        create_task(session, "Recovery-02")

    with factory() as session:
        assert session.scalar(select(func.count()).select_from(Task)) == 1
        assert session.scalar(select(func.count()).select_from(AuditLog)) == 1
```

Task đã được flush không có nghĩa là đã commit; AuditLog đang chờ flush cũng thuộc lần xử lý bị hủy. Hai assert cuối chứng minh lỗi trước không làm hỏng đơn vị công việc mới. Chỉ nuốt `RuntimeError` giả lập trong fixture này, không áp dụng cách bỏ qua lỗi cho worker thật.

**Bài 3.** Dùng một AsyncSession thuộc phạm vi `factory.begin()` và thực hiện tuần tự:

```python
async def create_pair(factory):
    async with factory.begin() as session:
        first = await create_task_async(session, "Async-03-A")
        second = await create_task_async(session, "Async-03-B")
    return first, second
```

`factory` là `async_sessionmaker` của fixture; bên dựng fixture thu hồi AsyncEngine khi xong. Nếu ném lỗi ngay sau lời gọi đầu bên trong khối, cả công việc đầu lẫn nhật ký đều không được lưu, số dòng hai bảng vẫn là 0. Nếu dùng hai Session độc lập thì chúng thuộc hai transaction; transaction thứ nhất đã commit sẽ không tự rollback vì transaction thứ hai lỗi. Vì vậy tách Session giải quyết quyền sở hữu đồng thời nhưng không đáp ứng yêu cầu tất cả hoặc không có gì.

**Bài 4.** Engine và nhà máy thuộc vòng đời process; mỗi lần xử lý sở hữu Session và transaction riêng. Công việc cùng nhật ký của `demo-101` còn lại; cả hai thay đổi của `demo-102` rollback, nên trong fixture ban đầu rỗng mỗi bảng còn đúng một dòng. Không tái sử dụng Session của lần xử lý trước làm scope chung cho các message.

| Thành phần | Chủ sở hữu / thời điểm thu hồi |
| --- | --- |
| Engine | Worker process; dispose sau khi ngừng nhận việc và kết thúc các đơn vị công việc đang chạy |
| Nhà máy Session | Worker process; cấp instance mới cho từng lần xử lý |
| Session | Một lần xử lý message; đóng cả ở đường thành công và đường lỗi |
| Transaction | Thay đổi nghiệp vụ của message; commit hoặc rollback trước khi kết thúc lần xử lý |

Chỉ acknowledge sau commit xác nhận được; rollback thì không acknowledge theo nhánh thành công, chuyển lỗi cho chính sách consumer. Nếu kết quả commit chưa rõ, tra cứu lại theo khóa idempotency trước khi quyết định ghi lại hoặc xác nhận. Cần khóa idempotency hoặc inbox có unique constraint trên id message, ghi cùng transaction với thay đổi nghiệp vụ; khi hai worker tranh cùng id, constraint ngăn cả hai cùng hoàn tất. Chỉ kiểm tra `SELECT` trước khi ghi không loại được cuộc đua, và tiêu đề trùng không chứng minh message đã xử lý.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao có thể dùng chung `sessionmaker` nhưng không dùng chung một Session cho hai request đang chạy đồng thời?
2. Một lần `flush()` thành công khác gì với commit thành công khi xét dữ liệu cần giữ lại sau lỗi?
3. Vì sao chỉ đóng Session ở dependency teardown không đủ để cam kết HTTP 201 là dữ liệu đã được lưu?
4. Bật `expire_on_commit=False` có làm relationship chưa tải trở nên đọc được sau khi AsyncSession đóng không? Vì sao?
5. Vì sao transaction SQL không bảo đảm email và dữ liệu trong bảng cùng thành công hoặc cùng thất bại?
6. Khi commit bị gián đoạn do mất kết nối, có thể khẳng định lần ghi đã rollback và retry ngay không?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. Nhà máy chia sẻ cấu hình để tạo instance; Session giữ transaction và identity map có thể thay đổi. Cấp Session riêng cho mỗi request tránh trộn trạng thái và quyền sở hữu cleanup giữa hai luồng xử lý.
2. Flush gửi thay đổi trong transaction hiện tại, có thể lấy id và phát hiện constraint, nhưng vẫn bị rollback nếu bước sau thất bại. Commit kết thúc transaction thành công; rollback một transaction mới không hoàn tác được lần commit đó.
3. `close()` không phải commit, và teardown muộn có thể xảy ra sau khi đã chuẩn bị hoặc gửi phản hồi. Ranh giới ghi phải xác nhận commit trước khi route công bố thành công; dependency vẫn đảm nhiệm đóng tài nguyên.
4. Không. Tùy chọn đó chỉ tránh làm hết hạn dữ liệu đã nạp khi commit; nó không tự tải relationship. Cần eager loading, truy vấn/refresh có await trong phạm vi hợp lệ hoặc chuyển sang DTO đã có đủ giá trị.
5. Hệ thống gửi email không tham gia transaction của cơ sở dữ liệu này. Có thể ghi outbox cùng thay đổi dữ liệu rồi để worker gửi sau với chính sách chống lặp; không gọi email rồi coi SQL rollback sẽ thu hồi email đã gửi.
6. Không. Máy chủ có thể đã commit nhưng phản hồi không tới client, nên ngoại lệ phía client không chứng minh rollback. Tra cứu bằng khóa nghiệp vụ/idempotency và áp dụng chính sách retry có giới hạn để tránh tạo thay đổi lặp.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ đơn vị công việc của từng điểm vào và các thay đổi phải cùng commit hoặc cùng rollback.
- [ ] Engine và nhà máy được tạo ở vòng đời ứng dụng/process, không dựng và dispose cho từng request.
- [ ] Mỗi request, message hoặc task độc lập có Session/AsyncSession riêng, không chia sẻ trạng thái cho xử lý đồng thời.
- [ ] Một chủ sở hữu quyết định commit; repository không commit, close hoặc dispose tài nguyên được bên gọi cấp.
- [ ] `begin()` bao quanh cả thao tác đọc có thể autobegin và các lần ghi thuộc cùng nghiệp vụ.
- [ ] Lỗi query, flush và commit đều thoát qua đường rollback/cleanup; việc đổi thành lỗi HTTP nằm ngoài khối transaction.
- [ ] DTO có đủ dữ liệu cần dùng sau khi đóng Session; kiểm tra không phát sinh lazy loading ngoài phạm vi.
- [ ] Kiểm chứng bằng fixture mới rằng thành công lưu đủ hai bảng, còn lỗi sau flush không giữ lại bản ghi nào của lần thử.
- [ ] Worker acknowledge sau commit xác nhận được, có khóa idempotency/constraint cho giao lại và cách đối chiếu commit chưa rõ.
- [ ] Đường hủy task và shutdown có thời gian cleanup, sau đó mới dispose Engine; không ghi chuỗi kết nối hoặc tham số nhạy cảm ra phản hồi.
- [ ] Với async, mọi I/O dùng driver phù hợp, không chia sẻ AsyncSession qua `gather()` và không gọi `asyncio.run()` trong route đang có event loop.

## Kết luận

Đặt `Engine` và nhà máy ở vòng đời ứng dụng, nhưng đặt trạng thái `Connection`, `Session` hoặc `AsyncSession` vào một phạm vi sử dụng có chủ sở hữu rõ ràng. Chủ sở hữu xác định transaction, công bố thành công sau commit và luôn thu hồi tài nguyên. Các hàm nghiệp vụ dùng chung Session của cùng đơn vị công việc; các request, lệnh hoặc message độc lập không dùng chung trạng thái đó. Thiết kế này giữ cho lớp dữ liệu nhất quán khi ứng dụng Python chuyển từ một lệnh nhỏ sang dịch vụ web hoặc worker chạy lâu dài.

## Tài liệu tham khảo

- [SQLAlchemy 2.0 — Session Basics](https://docs.sqlalchemy.org/en/20/orm/session_basics.html): Tra cứu phạm vi Session, flush, commit, rollback và mô hình một Session cho mỗi thread, một AsyncSession cho mỗi task.
- [SQLAlchemy 2.0 — Transactions and Connection Management](https://docs.sqlalchemy.org/en/20/orm/session_transaction.html): Tra cứu `Session.begin()`, context manager transaction và savepoint khi cần thiết.
- [SQLAlchemy 2.0 — Asynchronous I/O](https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html): Tra cứu async sessionmaker, tránh I/O ngầm, giới hạn dùng chung AsyncSession và vòng đời AsyncEngine.
- [SQLAlchemy 2.0 — Working with Engines and Connections](https://docs.sqlalchemy.org/en/20/core/connections.html): Tra cứu khác biệt giữa phạm vi connection và transaction SQL Core, cùng cơ chế commit/rollback khi thoát context.
