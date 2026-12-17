# Thiết kế lớp dịch vụ và trường hợp sử dụng độc lập với framework

> **Trọng tâm bài học:** Thiết kế use case nhận dữ liệu thuần, điều phối nghiệp vụ và sở hữu ranh giới giao dịch để HTTP, CLI và worker dùng chung một hành động. **Nguyên tắc cốt lõi:** Phần lõi chỉ phụ thuộc vào hợp đồng do nó cần; framework và cơ sở dữ liệu được nối vào ở biên, còn các bảo đảm về khóa và rollback phải được kiểm chứng trên adapter thật.

## Mục tiêu học tập

- Phân biệt trách nhiệm của bộ tiếp nhận, dịch vụ ứng dụng, mô hình miền và adapter hạ tầng.
- Thiết kế command, result và cổng repository không làm rò rỉ kiểu HTTP hoặc ORM vào use case.
- Xác định ranh giới UoW, nhánh commit và cách xử lý yêu cầu lặp hoặc lỗi nghiệp vụ.
- Ghép cùng một use case với nhiều bộ tiếp nhận qua các phụ thuộc được truyền từ điểm khởi tạo.
- Lựa chọn unit test và kiểm thử tích hợp để kiểm chứng đúng loại bảo đảm, đặc biệt rollback và cạnh tranh.

Một ứng dụng Python có thể bắt đầu từ lệnh CLI, sau đó thêm API, tác vụ nền và giao diện quản trị. Nếu quy tắc nghiệp vụ được viết trực tiếp trong hàm xử lý HTTP, mỗi giao diện mới dễ phải chép lại quy tắc đó. Ngược lại, nếu mọi thao tác được dồn vào một lớp `Service` khổng lồ, mã chỉ đổi chỗ chứ chưa có ranh giới kiến trúc tốt hơn.

Bài học này trình bày cách đặt **trường hợp sử dụng** ở trung tâm ứng dụng: nhận đầu vào rõ ràng, điều phối nghiệp vụ, xác định ranh giới giao dịch và trả kết quả không phụ thuộc HTTP, CLI, ORM hay hệ thống hàng đợi. Đây là nền tảng để xây dựng, kiểm thử, đóng gói và phát hành ứng dụng Python mà không buộc phần lõi phải chạy bên trong một framework cụ thể.

## 1. Phân biệt các loại trách nhiệm

### 1.1. Trường hợp sử dụng là một hành động của người dùng hoặc hệ thống

Trường hợp sử dụng, hay use case, mô tả một mục tiêu có ý nghĩa như:

- Đăng ký người học vào một lớp còn chỗ.
- Xác nhận một đơn hàng đang ở trạng thái nháp.
- Yêu cầu xuất báo cáo và nhận mã công việc.

Nó không chỉ là một phép CRUD. “Ghi một hàng vào bảng đăng ký” là thao tác lưu trữ; “đăng ký vào lớp” còn bao gồm kiểm tra lớp tồn tại, xử lý đăng ký trùng, bảo vệ số chỗ và quyết định khi nào thay đổi có hiệu lực.

Một use case thường có:

1. Đầu vào và chủ thể thực hiện đã được xác định.
2. Các điều kiện để được thực hiện.
3. Các bước điều phối đối tượng nghiệp vụ và cổng phụ thuộc.
4. Một ranh giới thành công hoặc thất bại rõ ràng.
5. Kết quả và lỗi mà bên gọi có thể xử lý.

### 1.2. Lớp dịch vụ ứng dụng khác lớp dịch vụ miền

| Thành phần | Trách nhiệm | Không nên chứa |
|---|---|---|
| Bộ tiếp nhận, như route HTTP hoặc lệnh CLI | Đọc dữ liệu giao tiếp, xác thực danh tính, chuyển đổi đầu vào, ánh xạ đầu ra | Quy tắc nghiệp vụ hoặc chuỗi cập nhật cơ sở dữ liệu |
| Dịch vụ ứng dụng / use case | Điều phối một mục tiêu, kiểm tra quyền theo ngữ cảnh, mở và kết thúc giao dịch | Mã trạng thái HTTP, đối tượng request, câu truy vấn ORM |
| Thực thể và dịch vụ miền | Giữ quy tắc nghiệp vụ, tính toán và bảo vệ bất biến | Session cơ sở dữ liệu, truy cập mạng, framework web |
| Bộ chuyển tiếp hạ tầng | Cài đặt lưu trữ, giao dịch, thư điện tử, hàng đợi, đồng hồ ngoài hệ thống nếu cần | Quyết định nghiệp vụ thuộc use case hoặc miền |

**Bất biến** là điều luôn phải đúng sau một thao tác hợp lệ, chẳng hạn số chỗ còn lại không âm. Thực thể miền nên tự bảo vệ bất biến của mình, thay vì yêu cầu mọi route nhớ kiểm tra trước khi sửa thuộc tính.

Dịch vụ miền chỉ cần khi có quy tắc nghiệp vụ không phù hợp để đặt vào một thực thể riêng, ví dụ tính chi phí từ nhiều chính sách. Nó không phải tên gọi khác của lớp bọc ORM. Một bài toán đơn giản có thể không cần dịch vụ miền nào.

Dịch vụ ứng dụng có thể được viết thành một hàm hoặc một lớp có phương thức `execute()`. Chọn lớp khi cần nhóm các phụ thuộc được tiêm vào. Không cần một lớp cơ sở `BaseService` chỉ để tất cả use case có cùng tên phương thức.

## 2. Hướng phụ thuộc và cấu trúc gói

Có hai hướng cần phân biệt:

- **Luồng chạy:** HTTP gọi use case; use case gọi repository; repository làm việc với cơ sở dữ liệu.
- **Hướng phụ thuộc trong mã nguồn:** use case chỉ biết hợp đồng repository, còn bộ chuyển tiếp cơ sở dữ liệu phụ thuộc vào hợp đồng đó để cài đặt.

```mermaid
flowchart LR
    H["HTTP"] --> U["Use case"]
    C["CLI"] --> U
    W["Worker"] --> U
    U --> D["Mô hình miền"]
    U --> P["Hợp đồng repository và UoW"]
    A["Adapter cơ sở dữ liệu"] -. "cài đặt" .-> P
    A --> DB["Cơ sở dữ liệu"]
    B["Bootstrap"] -. "truyền phụ thuộc" .-> U
    B -. "khởi tạo" .-> A
```

Mũi tên liền biểu diễn luồng gọi; mũi tên nét đứt biểu diễn cài đặt hoặc ghép nối. Bootstrap tạo các đối tượng cụ thể và nối chúng với nhau, không trở thành nơi chứa quy tắc đăng ký.

Một cách tổ chức gọn cho dự án ví dụ:

```text
src/learning/
    __init__.py
    domain.py
    application/
        __init__.py
        ports.py
        use_cases.py
    adapters/
        __init__.py
        database.py
        http.py
        cli.py
        tasks.py
    bootstrap.py
tests/
    unit/
    integration/
```

Các tệp trong `domain.py` và `application/` không nhập framework web, ORM hay SDK hàng đợi. `bootstrap.py` là nơi biết các lớp cụ thể. Với dự án nhỏ, chưa cần chia thêm hàng chục thư mục; điều quan trọng là ranh giới phụ thuộc, không phải số lượng tầng.

**Độc lập với framework không có nghĩa là tự viết lại mọi thư viện.** Phần lõi vẫn dùng thư viện chuẩn Python và có thể dùng thư viện thuần tính toán phù hợp. Mục tiêu là không mang vòng đời request, phiên giao dịch ORM hoặc kiểu phản hồi của framework vào hợp đồng nghiệp vụ.

## 3. Ví dụ xuyên suốt: đăng ký vào lớp có số chỗ giới hạn

### 3.1. Quy tắc và giả định

Ứng dụng có lớp học và các bản đăng ký. Use case cần tuân theo các quy tắc sau:

- Chỉ đăng ký vào lớp tồn tại, đang mở và còn chỗ.
- Một người chỉ có một đăng ký cho một lớp.
- Gửi lại yêu cầu cho cùng cặp người học và lớp trả về đăng ký đã có, không chiếm thêm chỗ.
- Nếu đã có đăng ký, việc đọc lại kết quả đó không phải một đăng ký mới, kể cả khi lớp hiện đã đóng hoặc hết chỗ.
- Lưu bản đăng ký và giảm số chỗ phải thành công cùng nhau hoặc không có thay đổi nào được lưu.
- Hai yêu cầu đồng thời không được bán cùng một chỗ.

Ví dụ chưa có hủy đăng ký, thanh toán hay giới hạn đăng ký nhiều lớp. Nếu bổ sung các nghiệp vụ đó, cần xác định lại bất biến và phạm vi khóa, không chỉ thêm các lệnh cập nhật rời rạc.

Danh tính người học được lấy từ ngữ cảnh đã xác thực ở bộ tiếp nhận. Không coi một trường `learner_id` do người gọi tự điền là bằng chứng về danh tính. Việc đăng ký thay người khác, phân quyền quản trị và cách ly tổ chức cần chính sách riêng nếu ứng dụng hỗ trợ.

### 3.2. Mô hình miền: giữ bất biến ở gần dữ liệu

Các đoạn mã cốt lõi dưới đây dùng Python 3.11 trở lên và thư viện chuẩn. Tên tệp là cấu trúc dự án minh họa.

```python
# learning/domain.py
from dataclasses import dataclass
from datetime import datetime


class CourseClosed(Exception):
    pass


class CourseFull(Exception):
    pass


@dataclass
class Course:
    id: str
    seats_left: int
    registration_open: bool = True

    def __post_init__(self) -> None:
        if self.seats_left < 0:
            raise ValueError("seats_left cannot be negative")

    def reserve_seat(self) -> None:
        if not self.registration_open:
            raise CourseClosed(self.id)
        if self.seats_left == 0:
            raise CourseFull(self.id)
        self.seats_left -= 1


@dataclass(frozen=True)
class Enrollment:
    id: str
    course_id: str
    learner_id: str
    registered_at: datetime
```

`Course.reserve_seat()` không biết ai đã gửi HTTP request hoặc dữ liệu được lưu bằng cách nào. Nó bảo vệ quy tắc “chỉ giữ chỗ khi lớp đang mở và còn chỗ”.

`Course` ở đây là dataclass có thể thay đổi để ví dụ ngắn và dễ đọc. Trong dự án lớn hơn, có thể đóng gói trạng thái chặt hơn để tránh mã khác gán trực tiếp vào `seats_left`. Ràng buộc không âm trong cơ sở dữ liệu vẫn cần thiết để bảo vệ dữ liệu trước các đường ghi ngoài ứng dụng.

Tính duy nhất của đăng ký liên quan đến nhiều bản ghi nên cần use case phối hợp với repository và ràng buộc duy nhất trong cơ sở dữ liệu. Một phương thức trên `Course` không tự giải quyết được cạnh tranh giữa nhiều tiến trình.

### 3.3. Cổng lưu trữ và Unit of Work

**Cổng** là hợp đồng do phía sử dụng định nghĩa. **Bộ chuyển tiếp** là một cài đặt cụ thể của hợp đồng đó. Dùng `Protocol` giúp mô tả hợp đồng mà không buộc lớp cài đặt kế thừa một lớp cơ sở.

```python
# learning/application/ports.py
from types import TracebackType
from typing import Protocol, Self

from learning.domain import Course, Enrollment


class CourseRepository(Protocol):
    def get_for_update(self, course_id: str) -> Course | None:
        """Đọc lớp và bảo vệ cập nhật đến khi giao dịch kết thúc."""
        ...

    def save(self, course: Course) -> None:
        ...


class EnrollmentRepository(Protocol):
    def find(self, course_id: str, learner_id: str) -> Enrollment | None:
        ...

    def add(self, enrollment: Enrollment) -> None:
        ...


class UnitOfWork(Protocol):
    courses: CourseRepository
    enrollments: EnrollmentRepository

    def __enter__(self) -> Self:
        ...

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        ...

    def commit(self) -> None:
        ...
```

**Unit of Work (UoW)** biểu diễn một đơn vị giao dịch. Hai repository trong cùng UoW phải dùng chung giao dịch. Hợp đồng của ví dụ này là:

1. Vào khối `with` sẽ khởi tạo tài nguyên cho một lần thực thi.
2. Chỉ `commit()` mới xác nhận lưu thay đổi; không tự commit khi thoát khối.
3. Nếu chưa commit thành công, thoát khối phải hủy các thay đổi đang chờ.
4. Thoát khối luôn giải phóng tài nguyên và khóa, kể cả khi có ngoại lệ; không nuốt ngoại lệ.
5. `get_for_update()` phải bảo vệ cập nhật cùng lớp đến khi giao dịch kết thúc.

Tên `get_for_update()` biểu lộ chủ ý kiểm soát cạnh tranh, nhưng không đưa kiểu của ORM vào lõi. Một bộ chuyển tiếp cơ sở dữ liệu có thể dùng khóa hàng để đáp ứng hợp đồng này. Bộ chuyển tiếp dùng cách khác phải cung cấp bảo đảm tương đương, không chỉ trả về một đối tượng từ từ điển rồi coi như đã an toàn.

Đây là một lựa chọn cụ thể, không phải cách duy nhất. Với khóa lạc quan dựa trên phiên bản, hợp đồng và chính sách xử lý xung đột cần được thiết kế tương ứng. Không thay âm thầm cách khóa trong adapter nếu điều đó làm thay đổi điều mà use case đang dựa vào.

`save()` chỉ chuẩn bị ghi trong giao dịch hiện tại. Nếu từng repository tự gọi `commit()`, việc giảm số chỗ và tạo đăng ký có thể bị tách thành hai lần lưu độc lập, làm mất bảo đảm toàn vẹn của use case.

### 3.4. Đầu vào, đầu ra và dịch vụ ứng dụng

Use case nhận và trả các đối tượng dữ liệu thuần, thường gọi là DTO. Không truyền `Request`, `Response`, ORM model hoặc truy vấn chưa thực thi qua ranh giới này.

```python
# learning/application/use_cases.py
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from learning.application.ports import UnitOfWork
from learning.domain import Enrollment


class InvalidRegistration(Exception):
    pass


class CourseNotFound(Exception):
    pass


@dataclass(frozen=True)
class RegisterCommand:
    course_id: str
    learner_id: str


@dataclass(frozen=True)
class RegistrationResult:
    enrollment_id: str
    course_id: str
    learner_id: str
    registered_at: datetime
    created: bool


def to_result(
    enrollment: Enrollment, *, created: bool
) -> RegistrationResult:
    return RegistrationResult(
        enrollment_id=enrollment.id,
        course_id=enrollment.course_id,
        learner_id=enrollment.learner_id,
        registered_at=enrollment.registered_at,
        created=created,
    )


class RegisterLearner:
    def __init__(
        self,
        make_uow: Callable[[], UnitOfWork],
        clock: Callable[[], datetime],
        new_id: Callable[[], str],
    ) -> None:
        self._make_uow = make_uow
        self._clock = clock
        self._new_id = new_id

    def execute(self, command: RegisterCommand) -> RegistrationResult:
        if not command.course_id.strip() or not command.learner_id.strip():
            raise InvalidRegistration("course_id and learner_id are required")

        with self._make_uow() as uow:
            course = uow.courses.get_for_update(command.course_id)
            if course is None:
                raise CourseNotFound(command.course_id)

            existing = uow.enrollments.find(
                course_id=command.course_id,
                learner_id=command.learner_id,
            )
            if existing is not None:
                return to_result(existing, created=False)

            course.reserve_seat()
            enrollment = Enrollment(
                id=self._new_id(),
                course_id=course.id,
                learner_id=command.learner_id,
                registered_at=self._clock(),
            )
            uow.enrollments.add(enrollment)
            uow.courses.save(course)
            uow.commit()
            return to_result(enrollment, created=True)
```

Những điểm cần đọc kỹ:

- `make_uow` là **hàm tạo**, không phải một phiên giao dịch dùng chung cho cả ứng dụng.
- Truy vấn đăng ký trùng nằm sau bước lấy lớp để cập nhật. Với hợp đồng khóa đã nêu, các lần đăng ký vào cùng lớp được tuần tự hóa trước khi quyết định có cần giữ chỗ hay không.
- Nhánh trả đăng ký cũ không cần commit vì không có thay đổi. Khối `with` vẫn kết thúc và adapter phải giải phóng khóa.
- Giảm chỗ là quyết định của miền; thứ tự đọc, tạo đăng ký và commit là điều phối của dịch vụ ứng dụng.
- Chỉ trả thành công sau khi `commit()` hoàn tất. Không bắt mọi lỗi rồi vẫn trả kết quả “thành công”.
- `clock` và `new_id` được tiêm vào để kiểm thử quyết định về thời gian và mã định danh. Chúng không cần là một hệ thống plugin phức tạp.
- `registered_at` được quy ước là thời gian có múi giờ, ở UTC; cấu hình thật phải cấp một đồng hồ đáp ứng quy ước đó.

`Protocol` và type hint hỗ trợ công cụ kiểm tra kiểu, nhưng không tự xác thực dữ liệu JSON lúc chạy. Bộ tiếp nhận phải kiểm tra hình dạng và kiểu đầu vào. Use case vẫn kiểm tra điều kiện tối thiểu cho các đường gọi ngoài HTTP; thực thể miền tiếp tục bảo vệ bất biến nghiệp vụ. Đó là các lớp kiểm tra khác nhau, không phải cùng một bước bị lặp vô ích.

## 4. Giao dịch, cạnh tranh và tác dụng phụ

### 4.1. Giao dịch thuộc về một lần thực thi use case

Mỗi lần chạy có một UoW riêng. Có thể giữ đối tượng `RegisterLearner` lâu dài nếu các phụ thuộc được tiêm vào không chứa trạng thái thay đổi riêng của request. Không giữ session cơ sở dữ liệu trên một dịch vụ singleton và dùng nó cho nhiều request hoặc nhiều tác vụ nền.

Trong adapter cơ sở dữ liệu, cần bảo đảm tối thiểu:

- Bảng lớp có ràng buộc `seats_left >= 0`.
- Bảng đăng ký có khóa duy nhất trên `(course_id, learner_id)` và khóa ngoại phù hợp.
- Các repository của UoW sử dụng cùng kết nối hoặc session giao dịch.
- Khóa được giữ đến commit hoặc rollback, không hết hiệu lực ngay sau khi đọc.
- Mọi đường thay đổi số chỗ tuân thủ cùng một chiến lược cạnh tranh.

Ở mô hình khóa của ví dụ, yêu cầu B đăng ký cùng lớp phải chờ A kết thúc. Sau đó B đọc trạng thái còn lại và đăng ký đã có theo bảo đảm của adapter và mức cô lập đã chọn. Không mặc định mọi cơ sở dữ liệu hoặc cấu hình cô lập đều có hành vi giống nhau; cần kiểm thử trên hệ quản trị thực tế.

Ràng buộc duy nhất là hàng rào bảo vệ dữ liệu, không thay thế toàn bộ quy tắc nghiệp vụ. Khi gặp lỗi ràng buộc hoặc xung đột, adapter cần rollback đúng cách. Không truy vấn tiếp trên một giao dịch đã thất bại. Nếu muốn đọc lại kết quả sau xung đột, phải thực hiện trong giao dịch hợp lệ mới và với chính sách rõ ràng.

Nếu `commit()` bị mất kết nối vào lúc kết quả xác nhận chưa về tới ứng dụng, trạng thái lưu có thể chưa rõ ràng. Use case không được tự tuyên bố thất bại chắc chắn rồi thực hiện bù tùy tiện. Cơ chế gửi lại an toàn và đối chiếu theo khóa nghiệp vụ giúp giải quyết tình huống này.

### 4.2. Đăng ký trùng không đồng nghĩa mọi yêu cầu đều có tính lặp an toàn

Ví dụ có tính lặp an toàn theo **cặp `(course_id, learner_id)`** trong phạm vi chưa có hủy đăng ký. Gửi cùng yêu cầu nhiều lần không tiếp tục giảm số chỗ. Đây không phải cam kết “chỉ chạy đúng một lần” của mạng hay hàng đợi.

Nếu sau này một yêu cầu có nhiều thuộc tính quan trọng, như loại vé hoặc gói học, việc dùng lại cùng khóa với dữ liệu khác phải có quy tắc: trả xung đột, cập nhật theo một use case khác, hoặc dùng một khóa chống lặp riêng gắn với nội dung yêu cầu. Không im lặng coi hai ý định khác nhau là một.

### 4.3. Không gửi thư hoặc đẩy tác vụ từ bên trong giao dịch một cách tùy tiện

Giả sử sau đăng ký cần gửi thư xác nhận:

- Gửi thư trước commit: thư có thể đã đi nhưng giao dịch sau đó thất bại.
- Gửi thư sau commit trong cùng tiến trình: đăng ký có thể đã lưu nhưng tiến trình chết trước khi gửi thư.

Nếu việc gửi sau cùng là bắt buộc và cần độ tin cậy, có thể dùng **transactional outbox**:

```text
Use case
  └─ một giao dịch cơ sở dữ liệu
       ├─ lưu đăng ký
       ├─ cập nhật số chỗ
       └─ lưu sự kiện EnrollmentCreated vào outbox

Tiến trình phát sự kiện
  └─ đọc outbox đã commit → gửi tới hàng đợi → ghi nhận kết quả

Consumer
  └─ xử lý lặp an toàn theo event_id → gửi thông báo
```

Khi mở rộng ví dụ theo cách này, cổng ghi outbox phải thuộc cùng UoW. Không dùng một cơ sở dữ liệu hoặc kết nối độc lập rồi gọi đó là cùng giao dịch.

Outbox thường dẫn đến khả năng phát lại sự kiện, nên consumer vẫn cần khử trùng hoặc xử lý lặp an toàn. Với nhà cung cấp thư không hỗ trợ khóa chống lặp, cửa sổ lỗi vẫn có thể gây thư trùng; không hứa “gửi đúng một lần” nếu hệ thống chưa bảo đảm được điều đó.

Một cập nhật từ xa không thể tự nhiên rollback cùng giao dịch SQL cục bộ. Những quy trình nhiều hệ thống cần chính sách thử lại, đối chiếu hoặc bù riêng, thay vì kéo dài khóa cơ sở dữ liệu trong lúc chờ API bên ngoài.

## 5. Một use case, nhiều bộ tiếp nhận

### 5.1. Bộ tiếp nhận HTTP chỉ chuyển đổi ngữ nghĩa giao tiếp

Đoạn khung Flask sau minh họa việc ánh xạ, không phải một ứng dụng đã có đầy đủ xác thực hoặc adapter cơ sở dữ liệu. Giả định bắt buộc: lớp bảo vệ route đã xác thực người gọi và đặt `g.user.id`; nếu chưa xác thực thì phải chặn trước khi gọi hàm này.

```python
# Một phần của learning/adapters/http.py
from flask import Flask, g, jsonify

from learning.application.use_cases import (
    CourseNotFound,
    InvalidRegistration,
    RegisterCommand,
    RegisterLearner,
)
from learning.domain import CourseClosed, CourseFull


def create_app(service: RegisterLearner) -> Flask:
    app = Flask(__name__)

    # Dự án thật phải cài bảo vệ xác thực cho route này.
    @app.post("/courses/<course_id>/enrollments")
    def register(course_id: str):
        try:
            result = service.execute(
                RegisterCommand(
                    course_id=course_id,
                    learner_id=g.user.id,
                )
            )
        except InvalidRegistration:
            return jsonify(error="invalid_registration"), 400
        except CourseNotFound:
            return jsonify(error="course_not_found"), 404
        except (CourseClosed, CourseFull):
            return jsonify(error="registration_unavailable"), 409

        return jsonify(
            enrollment_id=result.enrollment_id,
            course_id=result.course_id,
            registered_at=result.registered_at.isoformat(),
        ), 201 if result.created else 200

    return app
```

Không bắt mọi `Exception` trong route rồi trả `400`. Lỗi kết nối cơ sở dữ liệu không phải lỗi dữ liệu người dùng. Một bộ xử lý lỗi cấp ứng dụng có thể ghi log và trả phản hồi lỗi hệ thống an toàn; không lộ SQL, chuỗi kết nối hoặc traceback cho người gọi.

Nếu chính sách không cho phép người gọi biết một tài nguyên có tồn tại, ánh xạ lỗi và thứ tự kiểm tra quyền cần được thiết kế cho yêu cầu đó. Không áp dụng bảng mã HTTP một cách máy móc rồi làm rò rỉ thông tin tài nguyên.

### 5.2. CLI và worker không nên gọi lại route HTTP trong cùng ứng dụng

CLI có thể khởi tạo cùng `RegisterCommand` và gọi trực tiếp dịch vụ. Nó chuyển kết quả thành văn bản hoặc JSON, và ánh xạ lỗi nghiệp vụ thành thông báo cùng mã thoát phù hợp. CLI đặc quyền vẫn cần xác định chủ thể và chính sách cho phép thực hiện, không dùng tham số dòng lệnh như một cách bỏ qua kiểm soát quyền.

Tác vụ nền cũng gọi cùng use case, nhưng phải chú ý:

- Payload chỉ mang dữ liệu có thể tuần tự hóa, không chứa session hoặc đối tượng request.
- Worker tự tạo UoW mới khi bắt đầu xử lý.
- Danh tính và quyền thực hiện được xác định theo mô hình tin cậy của hệ thống tác vụ.
- Chỉ thử lại lỗi tạm thời phù hợp; lớp đầy hoặc đã đóng không tự trở thành hợp lệ chỉ vì thử lại ngay.
- Chỉ xác nhận hoàn tất tác vụ theo cơ chế của hàng đợi sau khi công việc cần thiết đã được xác nhận; vẫn phải chịu được phát lại.

Không đưa logic thử lại của SDK hàng đợi vào `Course.reserve_seat()`. Đó là trách nhiệm của bộ tiếp nhận tác vụ và chính sách ứng dụng liên quan.

### 5.3. Chọn đồng bộ hoặc bất đồng bộ theo đường I/O thực tế

Dịch vụ ví dụ là đồng bộ. Nó phù hợp với CLI, worker đồng bộ và đường xử lý web có cơ chế thực thi mã đồng bộ thích hợp.

Với máy chủ ASGI, việc đặt một hàm đồng bộ bên trong `async def` không làm cho truy vấn cơ sở dữ liệu trở thành bất đồng bộ. Gọi I/O đồng bộ trực tiếp trên vòng lặp sự kiện có thể chặn các yêu cầu khác.

Hai lựa chọn rõ ràng là:

1. Giữ use case và adapter đồng bộ, chạy trong cơ chế xử lý đồng bộ hoặc thread pool phù hợp của framework. Tạo và dùng tài nguyên giao dịch trong phạm vi thực thi hợp lệ của chúng.
2. Thiết kế các cổng, context manager và adapter theo async thật sự, với `async with`, `await` và trình điều khiển tương thích.

Không đổi mọi phương thức thành async chỉ để “sẵn sàng cho tương lai”. Cũng không gọi `asyncio.run()` tùy tiện từ một đường xử lý đang có event loop. WSGI hoặc ASGI là lựa chọn vận hành ở biên; miền không cần nhập loại máy chủ nào.

## 6. Ghép các phụ thuộc ở điểm khởi tạo

Dependency injection trong trường hợp này chỉ là truyền đối tượng hoặc hàm vào constructor. Chưa cần một thư viện container.

Ví dụ cấu hình sau giả định dự án đã cài đặt `DatabaseUnitOfWork` đáp ứng hợp đồng nêu trên:

```python
# Một phần của learning/bootstrap.py
from datetime import datetime, timezone
from uuid import uuid4

from learning.adapters.database import DatabaseUnitOfWork
from learning.application.use_cases import RegisterLearner


def build_registration_service(session_factory) -> RegisterLearner:
    return RegisterLearner(
        make_uow=lambda: DatabaseUnitOfWork(session_factory),
        clock=lambda: datetime.now(timezone.utc),
        new_id=lambda: str(uuid4()),
    )
```

Đây là mã ghép nối minh họa, không phải cài đặt ORM hoàn chỉnh. `session_factory` có thể sống ở cấp tiến trình; từng UoW phải tạo và quản lý phiên giao dịch của riêng lần gọi. Cấu hình kết nối, bí mật truy cập và lựa chọn adapter được đọc ở điểm khởi tạo, không được đọc từ biến môi trường rải rác trong miền.

Đối với ứng dụng đóng gói, cần bảo đảm gói `learning` được cài đặt trong môi trường chạy, chẳng hạn thông qua cấu hình `pyproject.toml` và cơ chế cài đặt của dự án. Không sửa `sys.path` trong mỗi route hoặc test để che một cấu trúc gói sai.

Có thể giữ phụ thuộc cho các adapter web hoặc cơ sở dữ liệu ở nhóm cài đặt riêng nếu dự án thật sự cần triển khai CLI nhẹ hoặc tái sử dụng lõi độc lập. Không bắt buộc tách lõi thành một gói phát hành riêng ngay từ đầu.

## 7. Kiểm thử theo ranh giới

### 7.1. Unit test kiểm tra điều phối mà không khởi động framework

Các kiểm thử sau chạy với mã miền và ứng dụng ở trên. `MagicMock` đóng vai UoW và repository để quan sát lời gọi; đây **không phải mô phỏng giao dịch cơ sở dữ liệu**.

```python
# tests/unit/test_register_learner.py
import unittest
from datetime import datetime, timezone
from unittest.mock import MagicMock

from learning.application.use_cases import RegisterCommand, RegisterLearner
from learning.domain import Course, CourseFull, Enrollment


class RegisterLearnerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.now = datetime(2025, 1, 1, tzinfo=timezone.utc)
        self.course = Course(id="py-01", seats_left=1)
        self.uow = MagicMock()
        self.uow.__enter__.return_value = self.uow
        self.uow.__exit__.return_value = None
        self.uow.courses.get_for_update.return_value = self.course
        self.uow.enrollments.find.return_value = None
        self.service = RegisterLearner(
            make_uow=lambda: self.uow,
            clock=lambda: self.now,
            new_id=lambda: "enr-001",
        )
        self.command = RegisterCommand("py-01", "learner-01")

    def test_registers_and_commits(self) -> None:
        result = self.service.execute(self.command)

        self.assertTrue(result.created)
        self.assertEqual(result.enrollment_id, "enr-001")
        self.assertEqual(self.course.seats_left, 0)
        self.uow.enrollments.add.assert_called_once_with(
            Enrollment("enr-001", "py-01", "learner-01", self.now)
        )
        self.uow.courses.save.assert_called_once_with(self.course)
        self.uow.commit.assert_called_once_with()

    def test_repeat_returns_existing_without_reserving_again(self) -> None:
        existing = Enrollment(
            "enr-old", "py-01", "learner-01", self.now
        )
        self.uow.enrollments.find.return_value = existing

        result = self.service.execute(self.command)

        self.assertFalse(result.created)
        self.assertEqual(result.enrollment_id, "enr-old")
        self.assertEqual(self.course.seats_left, 1)
        self.uow.enrollments.add.assert_not_called()
        self.uow.courses.save.assert_not_called()
        self.uow.commit.assert_not_called()

    def test_full_course_does_not_add_or_commit(self) -> None:
        self.course.seats_left = 0

        with self.assertRaises(CourseFull):
            self.service.execute(self.command)

        self.uow.enrollments.add.assert_not_called()
        self.uow.commit.assert_not_called()

    def test_commit_failure_does_not_return_success(self) -> None:
        self.uow.commit.side_effect = RuntimeError("storage unavailable")

        with self.assertRaisesRegex(RuntimeError, "storage unavailable"):
            self.service.execute(self.command)

        self.uow.__exit__.assert_called_once()


if __name__ == "__main__":
    unittest.main()
```

Bài kiểm thử cuối chỉ chứng minh ngoại lệ không bị đổi thành kết quả thành công và khối context được thoát. Nó không chứng minh rollback. Đối tượng `Course` mà mock trả về vẫn là đối tượng Python đã bị thay đổi; giao dịch của adapter thật mới quyết định trạng thái được lưu. Không tái sử dụng đối tượng miền đang theo dõi bởi một giao dịch thất bại làm nguồn dữ liệu cho lần thực thi sau.

Có thể thay mock bằng fake repository và fake UoW để có các kiểm thử sát hành vi hơn. Fake phải có hợp đồng rõ ràng: nếu không mô phỏng rollback hoặc cạnh tranh thì không dùng kết quả của nó làm bằng chứng cho những bảo đảm đó. Thêm kiểm tra kiểu tĩnh hoặc kiểm thử hợp đồng giúp phát hiện mock đã lệch khỏi cổng thực tế.

### 7.2. Kiểm thử tích hợp xác minh phần mock không thể bảo đảm

| Mức kiểm thử | Câu hỏi cần trả lời |
|---|---|
| Miền | Lớp đóng hoặc hết chỗ có bị từ chối? Số chỗ có bao giờ âm sau một thao tác hợp lệ? |
| Use case | Đăng ký cũ có được trả lại? Có commit một lần cho nhánh tạo mới? Lỗi có đi ra đúng ranh giới? |
| Repository và UoW thật | Giảm chỗ và thêm đăng ký có rollback cùng nhau? Kiểu dữ liệu thời gian có được chuyển đổi đúng? |
| Cạnh tranh trên cơ sở dữ liệu thật | Hai giao dịch với hai người học tranh một chỗ có chỉ một đăng ký thành công? Hai yêu cầu trùng có chỉ một bản ghi? |
| Bộ tiếp nhận | HTTP ánh xạ lỗi đúng? CLI có mã thoát đúng? Danh tính có được lấy từ ngữ cảnh đáng tin cậy? |
| Toàn tuyến | Cấu hình triển khai có nối đúng adapter và xác thực? |

Kiểm thử cạnh tranh cần hai giao dịch hoặc kết nối độc lập, sắp xếp để chúng thật sự chồng lấn, rồi kiểm tra dữ liệu cuối cùng. Chạy hai lần tuần tự hoặc chỉ dùng một fake từ điển không kiểm tra được khóa.

Không dùng một cơ sở dữ liệu thử nghiệm có cơ chế khóa khác rồi suy ra chắc chắn hành vi của hệ quản trị sản xuất. Unit test giữ vòng phản hồi nhanh; một tập kiểm thử tích hợp nhỏ và đúng mục tiêu bảo vệ hợp đồng hạ tầng.

## 8. Các quyết định thiết kế thường gặp

### 8.1. Có cần repository cho mọi bảng không?

Không. Cổng nên phản ánh nhu cầu của use case hoặc ranh giới mô hình, không nhất thiết là một lớp cho mỗi bảng. Các tên như `find(course_id, learner_id)` có ý nghĩa rõ hơn một API chung `find_all(filters)` mà mọi bên phải hiểu chi tiết lưu trữ.

Tránh trả một đối tượng truy vấn ORM chưa thực thi từ repository. Nó khiến use case phải biết cú pháp ORM, thời điểm truy vấn xảy ra và vòng đời session.

### 8.2. Mọi thứ có cần đi qua cùng mô hình miền không?

Không. Đường ghi thường cần bảo vệ bất biến và giao dịch chặt chẽ. Đường đọc như danh sách đăng ký có thể dùng cổng truy vấn trả DTO trực tiếp, miễn vẫn kiểm soát quyền và không rò rỉ đối tượng hạ tầng. Không bắt một báo cáo chỉ đọc phải dựng lại toàn bộ thực thể chỉ để tuân theo hình thức phân tầng.

### 8.3. Đặt kiểm tra quyền ở đâu?

Xác thực trả lời “người gọi là ai” và thường nằm ở biên. Phân quyền cho một hành động có thể cần dữ liệu nghiệp vụ và thuộc trách nhiệm điều phối của use case, thông qua chính sách hoặc cổng phù hợp.

Nếu chỉ kiểm tra quyền trong route nhưng CLI hoặc worker gọi thẳng dịch vụ, có thể vô tình tạo đường đi khác bỏ qua quy tắc. Khi nhiều bên gọi cùng use case, phải xác định phần nào là tiền điều kiện đáng tin cậy và phần nào luôn được kiểm tra trong lõi.

Với đa tổ chức, mã tài nguyên đơn thuần không đủ. Các cổng và truy vấn cần thực thi phạm vi tổ chức hoặc chính sách tương ứng để một người không thể truy cập tài nguyên của tổ chức khác bằng cách đổi mã.

### 8.4. Có nên bắt tất cả lỗi trong lớp dịch vụ?

Không. Hãy phân biệt:

- Lỗi đầu vào và lỗi nghiệp vụ có ý nghĩa với bên gọi.
- Lỗi hạ tầng tạm thời có thể cần thử lại có giới hạn.
- Lỗi lập trình hoặc vi phạm giả định cần được quan sát và sửa.

Chỉ chuyển đổi ngoại lệ khi thêm được ngữ nghĩa hữu ích. Không đổi mọi lỗi thành `False` hoặc `None`, vì bên gọi sẽ không phân biệt được “không còn chỗ” với “không kết nối được cơ sở dữ liệu”. Nếu adapter chuyển ngoại lệ nhà cung cấp thành ngoại lệ ứng dụng, nên giữ nguyên nguyên nhân bằng exception chaining để hỗ trợ chẩn đoán.

Log và chỉ số có thể được đặt ở bộ bọc quanh use case hoặc tại các biên. Ghi mã tương quan và loại kết quả thay vì đưa toàn bộ dữ liệu cá nhân, token hoặc thông tin kết nối vào log. Chỉ ghi nhận nghiệp vụ đã hoàn tất sau khi có xác nhận lưu tương ứng.

### 8.5. Dấu hiệu đang phân tầng quá mức

- Một use case chỉ chuyển tiếp qua năm lớp cùng một bộ tham số mà không thêm quyết định nào.
- Có interface cho mọi hàm thuần dù không có nhu cầu thay thế hoặc ranh giới hạ tầng.
- Một “generic service” chứa cấu hình động cho nhiều nghiệp vụ không liên quan.
- Tách thành dịch vụ mạng chỉ để đạt sơ đồ kiến trúc, dù chưa cần triển khai độc lập.

Một hàm thuần cộng một repository được tiêm vào có thể đã là thiết kế đúng cho nghiệp vụ nhỏ. Chỉ thêm UoW, chính sách và cổng khi có bảo đảm hoặc phụ thuộc cụ thể cần quản lý.

## Sản phẩm mẫu: chạy đăng ký từ đầu đến cuối không cần framework

Bối cảnh cụ thể: lớp `py-01` đang mở, còn đúng `1` chỗ, chưa có đăng ký nào. Người `learner-01` đăng ký hai lần, sau đó `learner-02` đăng ký. Đồng hồ cố định ở `2025-01-01T00:00:00+00:00` và mã đăng ký mới là `enr-001` để dễ đối chiếu kết quả.

Sản phẩm gồm các tệp `learning/domain.py`, `learning/application/ports.py` và `learning/application/use_cases.py` đã trình bày nguyên vẹn ở mục 3, cộng tệp `demo_registration.py` dưới đây. Đặt gói `learning` cạnh tệp demo, có các tệp `__init__.py` rỗng trong `learning/` và `learning/application/`. Chạy `python demo_registration.py` bằng Python 3.11 trở lên, không cần cài Flask hoặc ORM. Nếu dùng bố cục `src/` ở mục 2, cài gói theo cấu hình dự án trước khi chạy thay vì sửa `sys.path`.

```python
# demo_registration.py
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import datetime, timezone

from learning.application.use_cases import RegisterCommand, RegisterLearner
from learning.domain import Course, CourseFull, Enrollment


@dataclass
class MemoryStore:
    courses: dict[str, Course] = field(default_factory=dict)
    enrollments: dict[tuple[str, str], Enrollment] = field(default_factory=dict)


class MemoryCourses:
    def __init__(self, rows: dict[str, Course]) -> None:
        self.rows = rows

    def get_for_update(self, course_id: str) -> Course | None:
        return self.rows.get(course_id)

    def save(self, course: Course) -> None:
        self.rows[course.id] = course


class MemoryEnrollments:
    def __init__(self, rows: dict[tuple[str, str], Enrollment]) -> None:
        self.rows = rows

    def find(self, course_id: str, learner_id: str) -> Enrollment | None:
        return self.rows.get((course_id, learner_id))

    def add(self, enrollment: Enrollment) -> None:
        key = (enrollment.course_id, enrollment.learner_id)
        if key in self.rows:
            raise ValueError("duplicate enrollment")
        self.rows[key] = enrollment


class MemoryUnitOfWork:
    def __init__(self, store: MemoryStore) -> None:
        self.store = store

    def __enter__(self) -> "MemoryUnitOfWork":
        self.pending = deepcopy(self.store)
        self.courses = MemoryCourses(self.pending.courses)
        self.enrollments = MemoryEnrollments(self.pending.enrollments)
        return self

    def commit(self) -> None:
        self.store.courses = self.pending.courses
        self.store.enrollments = self.pending.enrollments

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        # Không commit thì bản sao bị bỏ; không nuốt ngoại lệ.
        # Không có tài nguyên ngoài tiến trình cần đóng trong fake này.
        return None


def main() -> None:
    store = MemoryStore(courses={"py-01": Course("py-01", 1)})
    service = RegisterLearner(
        make_uow=lambda: MemoryUnitOfWork(store),
        clock=lambda: datetime(2025, 1, 1, tzinfo=timezone.utc),
        new_id=lambda: "enr-001",
    )
    first = service.execute(RegisterCommand("py-01", "learner-01"))
    repeat = service.execute(RegisterCommand("py-01", "learner-01"))
    assert first.enrollment_id == repeat.enrollment_id == "enr-001"
    assert first.created and not repeat.created
    print(first.enrollment_id, first.created, repeat.created)
    try:
        service.execute(RegisterCommand("py-01", "learner-02"))
    except CourseFull:
        print("CourseFull: learner-02")
    else:
        raise AssertionError("The second learner must be rejected")
    assert store.courses["py-01"].seats_left == 0
    assert len(store.enrollments) == 1
    print("seats_left=0 enrollments=1")


if __name__ == "__main__":
    main()
```

Đầu ra để nghiệm thu:

```text
enr-001 True False
CourseFull: learner-02
seats_left=0 enrollments=1
```

Phân tích thiết kế:

1. **Dùng nguyên use case ở cả demo và adapter web:** bộ tiếp nhận chỉ tạo `RegisterCommand`. Không có phiên bản quy tắc giữ chỗ riêng cho CLI.
2. **Tách bản làm việc khỏi dữ liệu đã lưu:** fake sao chép trạng thái khi vào UoW; chỉ `commit()` mới thay dữ liệu trong store. Nhánh lỗi trước commit hoặc đọc đăng ký cũ không làm thay đổi store.
3. **Kiểm tra đăng ký cũ trước khi giữ chỗ:** lần gửi lại vẫn thành công dù số chỗ đã về `0`, vì nó đọc kết quả đã tồn tại chứ không tạo đăng ký mới.
4. **Giới hạn fake được công khai:** adapter này chỉ minh họa chạy tuần tự trong một tiến trình; nó không cung cấp khóa, độ bền dữ liệu hoặc tính nguyên tử khi có nhiều luồng. Không thay adapter sản xuất bằng fake này và không dùng demo làm bằng chứng chống bán quá chỗ. Mã định danh cố định cũng chỉ dành cho ca thử một đăng ký mới này.

Nhánh biên đã được thể hiện trong sản phẩm: `learner-02` bị từ chối vì hết chỗ, không có bản đăng ký thứ hai và số chỗ không âm. Để kiểm tra rollback thật khi lỗi xảy ra giữa hai lần ghi hoặc khi commit thất bại, cần adapter cơ sở dữ liệu và kiểm thử tích hợp ở mục 7, không suy ra từ ba dòng đầu ra trên.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| `execute(request)` rồi trả `jsonify(...)` ngay trong use case | Use case bị buộc vào vòng đời HTTP; CLI và worker phải giả lập request | Adapter đọc danh tính đáng tin cậy, tạo `RegisterCommand`, rồi đổi `RegistrationResult` sang phản hồi của chính nó. |
| Repository tự `commit()` sau mỗi `add()` hoặc `save()` | Hai thay đổi không còn cùng giao dịch; có thể giảm chỗ nhưng thiếu đăng ký | Dùng cùng UoW cho hai repository, chỉ gọi `uow.commit()` sau khi chuẩn bị đủ thay đổi. |
| Dùng chung một session trên đối tượng service singleton | Trạng thái giao dịch và tài nguyên của các request bị trộn, lỗi một lần gọi ảnh hưởng lần khác | Tiêm `make_uow` thay vì một UoW đang mở; tạo tài nguyên riêng cho từng khối `with`. |
| Giữ chỗ trước khi tìm đăng ký đã có | Yêu cầu lặp tiếp tục giảm chỗ hoặc bị báo hết chỗ dù người học đã đăng ký | Sau khi bảo vệ lớp để cập nhật, tìm theo cặp `(course_id, learner_id)`; trả kết quả cũ với `created=False` trước khi gọi `reserve_seat()`. |
| Dùng fake từ điển hoặc hai lần gọi tuần tự để tuyên bố an toàn cạnh tranh | Không có hai giao dịch chồng lấn nên không phát hiện mất cập nhật hoặc vượt số chỗ | Thêm khóa/ràng buộc ở adapter thật; kiểm thử hai kết nối độc lập tranh cùng chỗ, kiểm tra số bản ghi và số chỗ cuối cùng. |
| Bắt `Exception` và trả `False` hoặc HTTP `400` cho mọi lỗi | Lỗi lập trình, lỗi lưu trữ và lỗi nghiệp vụ bị nhập làm một; có thể báo sai kết quả hoặc thử lại sai | Dùng lỗi có ngữ nghĩa; adapter ánh xạ riêng lỗi nghiệp vụ, còn lỗi hệ thống đi tới bộ xử lý an toàn và log không lộ bí mật. |
| Gửi thư trước commit hoặc tin rằng gửi sau commit luôn đáng tin cậy | Thư có thể đi cho đăng ký không được lưu, hoặc đăng ký đã lưu nhưng chưa gửi được thư | Với yêu cầu giao tin cậy, ghi outbox cùng UoW và dùng consumer chịu được phát lại; không hứa gửi đúng một lần nếu nhà cung cấp không bảo đảm. |

## Bài thực hành

### Bài 1. Đặt trách nhiệm vào đúng ranh giới

Đầu vào là thiết kế đang để một route thực hiện bốn việc: đọc danh tính từ phiên xác thực, kiểm tra lớp đang mở, gọi hai repository rồi commit, và trả HTTP `201`. Sản phẩm cần nộp là bảng bốn hàng, mỗi hàng ghi thành phần chịu trách nhiệm sau khi tách và một lý do. Bổ sung chữ ký đầu vào/đầu ra của use case để CLI có thể gọi mà không nhập Flask.

### Bài 2. Thiết kế bảng kiểm thử nhánh biên

Cho các ca độc lập: (a) `course_id=" "`; (b) mã lớp `missing` không có trong repository; (c) `learner-a` đăng ký lớp `py-full` còn `0` chỗ, đã có đăng ký `enr-old` của chính người này; (d) `learner-b` đăng ký lớp `py-closed` đã đóng, còn `2` chỗ và chưa có đăng ký của người này. Với từng ca, nộp lỗi hoặc kết quả dự kiến, số lần gọi `reserve_seat()` và `commit()`. Giả định command còn lại hợp lệ và các repository không phát sinh lỗi hạ tầng.

### Bài 3. Phân biệt bằng chứng unit test với rollback

Một test dùng `MagicMock` trả lớp còn `1` chỗ, chưa có đăng ký; `commit()` ném `RuntimeError("storage unavailable")`. Sau khi gọi use case, đối tượng Python do mock trả về còn `0` chỗ. Hãy viết ba assertion cho điều phối/lỗi, giải thích vì sao không được khẳng định dữ liệu đã lưu bị giảm chỗ, và mô tả một kiểm thử tích hợp cần bổ sung với trạng thái đầu/cuối cụ thể.

### Bài 4. Thiết kế use case hủy lặp an toàn

Dựa trên ví dụ đăng ký lớp, thiết kế use case `CancelEnrollment` với dữ kiện riêng sau:

- Có lớp `py-02`, ban đầu còn `0` chỗ và đang mở đăng ký.
- Người `learner-02` có một đăng ký đang hiệu lực cho lớp đó.
- Hủy lần đầu chuyển đăng ký sang trạng thái đã hủy và trả lại đúng một chỗ.
- Gửi lại cùng yêu cầu hủy trả kết quả đã hủy, không tăng số chỗ lần nữa.
- Chỉ người sở hữu được tự hủy; quản trị viên có thể hủy theo một chính sách riêng được truyền vào use case.
- Thay đổi trạng thái đăng ký và số chỗ phải thuộc cùng giao dịch.

Hãy xác định đầu vào, đầu ra, lỗi nghiệp vụ, cổng cần dùng và các kiểm thử cần có. Không chỉ viết một route xóa hàng khỏi bảng đăng ký. Chưa yêu cầu triển khai HTTP hoặc ORM.

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Bài 1

| Việc cần làm | Nơi chịu trách nhiệm | Vì sao |
|---|---|---|
| Đọc danh tính đã xác thực | Bộ tiếp nhận HTTP | Lõi không cần biết session hoặc cookie. |
| Kiểm tra lớp đang mở trước khi giữ chỗ | `Course.reserve_seat()` | Bất biến phải được áp dụng cho cả HTTP, CLI và worker. |
| Điều phối hai repository, commit | Use case qua UoW | Một hành động nghiệp vụ có một ranh giới lưu nhất quán. |
| Trả HTTP `201` | Bộ tiếp nhận HTTP | Mã trạng thái chỉ có nghĩa ở giao tiếp HTTP. |

Chữ ký phù hợp là `execute(command: RegisterCommand) -> RegistrationResult`; CLI chỉ đổi tham số dòng lệnh thành command và kết quả thành văn bản. Nếu quyền thực hiện phụ thuộc nghiệp vụ, use case phải kiểm tra qua chính sách, không chỉ tin mọi danh tính do adapter gửi.

### Bài 2

| Ca | Kết quả hoặc lỗi | `reserve_seat()` | `commit()` |
|---|---|---|---|
| a | `InvalidRegistration` | 0 | 0 |
| b | `CourseNotFound` | 0 | 0 |
| c | Kết quả `enr-old`, `created=False` | 0 | 0 |
| d | `CourseClosed` | 1, nhưng ném lỗi trước khi giảm chỗ | 0 |

Ca a bị chặn trước khi tạo UoW. Ca b không thể tiếp tục khi thiếu lớp. Ca c kiểm chứng ưu tiên đọc kết quả cũ; số chỗ `0` không ngăn việc trả đăng ký đã tồn tại. Ca d không có đăng ký cũ nên đi vào phương thức miền; phương thức này từ chối lớp đã đóng trước mọi thay đổi.

### Bài 3

Với fixture `self.service`, `self.command` và `self.uow` như mục 7, sau khi cấu hình lỗi commit, ba assertion phù hợp là:

```python
with self.assertRaisesRegex(RuntimeError, "storage unavailable"):
    self.service.execute(self.command)
self.uow.commit.assert_called_once_with()
self.uow.__exit__.assert_called_once()
```

Chúng chứng minh đã thử commit, thoát context và không trả thành công giả, nhưng mock không cài đặt rollback. `seats_left=0` chỉ là trạng thái của đối tượng Python đang nằm trong bộ nhớ.

Kiểm thử tích hợp riêng: tạo lớp còn `1` chỗ và chưa có đăng ký trong cơ sở dữ liệu thử nghiệm; gây lỗi có kiểm soát sau khi chuẩn bị ghi đăng ký và giảm chỗ nhưng trước commit. Kết thúc UoW lỗi, mở UoW mới rồi đọc lại: phải còn `1` chỗ và không có đăng ký mới. Phải đọc qua giao dịch mới để không nhầm đối tượng đã thay đổi trong session cũ với dữ liệu đã lưu. Lỗi mất kết nối khi commit có kết quả chưa rõ cần bài kiểm thử và chính sách đối chiếu riêng, không mặc định là rollback chắc chắn.

### Bài 4

Một thiết kế hợp lý cần làm rõ:

1. Đầu vào có chủ thể thực hiện, mã đăng ký và ngữ cảnh quyền cần thiết; quyền không lấy từ một cờ `is_admin` do người gọi tự khai.
2. Đọc tài nguyên và kiểm tra quyền theo chính sách không làm lộ thông tin ngoài phạm vi cho phép.
3. Việc hủy chỉ trả lại chỗ nếu chuyển trạng thái thực sự xảy ra lần đầu. Lần hủy đầu đưa số chỗ từ `0` lên `1`; lần gửi lại giữ nguyên `1`.
4. Mô hình miền có thao tác thể hiện chuyển trạng thái, thay vì cộng chỗ vô điều kiện trong adapter.
5. Khóa và thứ tự khóa phải tương thích với use case đăng ký. Nếu hai luồng khóa lớp và đăng ký theo thứ tự ngược nhau, cần xem xét nguy cơ deadlock.
6. Kiểm thử tích hợp gây lỗi ở giữa hai thay đổi để xác minh rollback. Kiểm thử cạnh tranh xác minh hai lần hủy đồng thời không trả lại hai chỗ.
7. Nếu gửi thông báo hủy là yêu cầu tin cậy, sự kiện outbox được ghi trong cùng giao dịch và consumer chịu được phát lại.

Khi thêm khả năng hủy, quy tắc đăng ký lại cũng cần được quyết định: khôi phục đăng ký cũ, tạo lần đăng ký mới hay từ chối. Ràng buộc duy nhất và cơ chế chống lặp của ví dụ ban đầu phải được xem xét lại theo quyết định đó, không tái sử dụng nguyên xi chỉ vì tên use case gần giống nhau.

Một hợp đồng đầu ra gợi ý là `CancelResult(enrollment_id, cancelled, changed)`, với `changed=True` chỉ ở lần chuyển trạng thái đầu tiên. Các lỗi cần phân biệt gồm đầu vào không hợp lệ, không tìm thấy tài nguyên trong phạm vi được phép và không có quyền. Cổng cần có chính sách quyền đáng tin cậy, đọc lớp để khóa rồi đọc đăng ký để cập nhật, lưu cả hai trong một UoW. Nếu phải đọc trước để tìm mã lớp, cần đọc lại và xác minh trạng thái sau khi lấy khóa theo thứ tự thống nhất. Không xóa hàng đăng ký vì sẽ mất dấu vết để nhận ra yêu cầu hủy lặp.

</details>

## Câu hỏi tự kiểm tra

1. Luồng gọi từ use case đến repository có đồng nghĩa mã nguồn use case phải nhập adapter cơ sở dữ liệu không? Vì sao?
2. `Protocol` có tự kiểm tra hình dạng JSON khi nhận yêu cầu không? Bộ phận nào phải làm việc đó?
3. Tại sao nên tiêm `make_uow` thay vì giữ một session dùng chung trong service?
4. Khi `commit()` mất kết nối trước khi trả xác nhận, có thể chắc chắn kết luận đăng ký chưa được lưu không?
5. Vì sao outbox vẫn cần consumer chịu được phát lại, dù sự kiện được lưu cùng giao dịch với đăng ký?
6. Đưa lời gọi repository đồng bộ vào `async def` có tự tránh chặn event loop không? Nêu hai cách thiết kế hợp lệ.

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. **Không.** Use case gọi qua hợp đồng ở phía lõi; adapter nhập hợp đồng để cài đặt, còn bootstrap nối đối tượng cụ thể. Hướng gọi lúc chạy khác hướng phụ thuộc mã nguồn.
2. **Không.** `Protocol` chủ yếu mô tả kiểu cho công cụ kiểm tra tĩnh. Adapter phải xác thực dữ liệu giao tiếp lúc chạy; use case kiểm tra điều kiện đầu vào cốt lõi và miền bảo vệ bất biến nghiệp vụ.
3. **Để mỗi lần thực thi có tài nguyên và giao dịch riêng.** Hàm tạo cho phép dùng chung cấu hình hoặc service nhưng không trộn thay đổi, khóa và vòng đời session giữa các request.
4. **Không.** Máy chủ cơ sở dữ liệu có thể đã commit nhưng ứng dụng chưa nhận được xác nhận. Cần đối chiếu theo khóa nghiệp vụ hoặc gửi lại lặp an toàn, không tùy tiện tăng lại chỗ như thể thất bại đã được chứng minh.
5. **Vì phát sự kiện và xác nhận đã phát có thể tách rời bởi một lỗi.** Tiến trình phát có thể gửi lại cùng `event_id`; consumer cần khử trùng hoặc xử lý lặp an toàn để tránh nhân đôi tác dụng phụ.
6. **Không.** I/O đồng bộ vẫn có thể chặn event loop. Hoặc chạy toàn bộ đường đồng bộ trong cơ chế thread pool phù hợp và tạo tài nguyên trong đúng phạm vi, hoặc thiết kế cả cổng, UoW và driver theo async thật sự.

</details>

## Checklist trước khi xuất bản

- [ ] Kiểm tra miền và use case không nhập Flask, ORM model, SDK hàng đợi hay kiểu phản hồi HTTP.
- [ ] Command/result chỉ mang dữ liệu thuần; không mang request, session hoặc truy vấn chưa thực thi.
- [ ] Danh tính đến từ ngữ cảnh đáng tin cậy; mọi đường gọi tuân thủ cùng chính sách quyền và phạm vi tổ chức nếu có.
- [ ] Mỗi lần `execute()` có UoW riêng; các repository cùng dùng một giao dịch và không tự commit.
- [ ] Nhánh tạo mới chỉ trả thành công sau commit; nhánh trả đăng ký cũ không giảm chỗ hoặc commit thừa.
- [ ] Adapter thật giải phóng tài nguyên khi thành công, khi lỗi và khi trả sớm; lỗi không bị nuốt thành thành công.
- [ ] Có kiểm thử độc lập cho lớp thiếu, lớp đóng, hết chỗ, đầu vào trống và yêu cầu lặp.
- [ ] Kiểm thử rollback đọc lại bằng giao dịch mới; không dùng trạng thái của mock làm bằng chứng lưu trữ.
- [ ] Kiểm thử cạnh tranh dùng hai kết nối độc lập, kiểm tra số chỗ không âm và chỉ có số đăng ký hợp lệ.
- [ ] Ràng buộc duy nhất, khóa ngoại và ràng buộc số chỗ được cài trong cơ sở dữ liệu, không chỉ ở mã Python.
- [ ] Nếu cần giao thông báo tin cậy, outbox cùng giao dịch và chính sách phát lại/khử trùng đã được xác định.
- [ ] Adapter HTTP/CLI/worker ánh xạ lỗi đúng ngữ nghĩa, không lộ token, SQL hoặc dữ liệu cá nhân trong phản hồi và log.

## Kết luận

Lớp dịch vụ độc lập với framework không được nhận diện bằng hậu tố `Service`, mà bằng ranh giới của nó: đầu vào và kết quả thuần, nghiệp vụ nằm trong mô hình thích hợp, phụ thuộc hạ tầng đi qua cổng, và giao dịch có chủ sở hữu rõ ràng. HTTP, CLI và worker trở thành những cách gọi khác nhau của cùng một hành động, thay vì ba nơi cài đặt lại cùng một quy tắc.

Hãy bắt đầu từ một use case có mục tiêu cụ thể, giữ phần lõi chạy được mà không cần khởi động framework, rồi dùng kiểm thử tích hợp để xác minh những bảo đảm mà mô hình và mock không thể tự cung cấp.

## Tài liệu tham khảo

- [Python — `typing.Protocol`](https://docs.python.org/3/library/typing.html#typing.Protocol): Tra cứu hợp đồng cấu trúc để mô tả repository và UoW mà không ép adapter kế thừa lớp cơ sở.
- [Python — `unittest.mock`](https://docs.python.org/3/library/unittest.mock.html): Tra cứu `MagicMock`, context manager và assertion lời gọi để kiểm thử điều phối độc lập với framework.
- [SQLAlchemy — Session Basics](https://docs.sqlalchemy.org/en/20/orm/session_basics.html): Tra cứu vòng đời session, commit, rollback và giới hạn chia sẻ session khi cài adapter UoW thật.
- [Flask — Application Factories](https://flask.palletsprojects.com/en/stable/patterns/appfactories/): Tra cứu cách tạo ứng dụng tại điểm khởi tạo để truyền dịch vụ vào bộ tiếp nhận, thay vì dựng phụ thuộc trong từng request.
