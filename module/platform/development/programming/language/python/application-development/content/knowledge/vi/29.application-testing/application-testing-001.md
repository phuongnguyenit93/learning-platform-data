# Lập bản đồ tiêu chí nghiệm thu sang kiểm thử lõi nghiệp vụ, adapter, hợp đồng và luồng xuyên thành phần

> **Trọng tâm bài học:** Biến mỗi tiêu chí nghiệm thu thành bằng chứng quan sát được ở lõi nghiệp vụ, adapter, hợp đồng và luồng xuyên thành phần. **Nguyên tắc cốt lõi:** Đặt test ở ranh giới thật sự cần chứng minh, dùng oracle độc lập và không tuyên bố đã kiểm những thành phần bị thay thế hoặc nằm ngoài phạm vi.

## Mục tiêu học tập

- Viết lại một yêu cầu mơ hồ thành các tiêu chí có điều kiện đầu vào, hành động, kết quả và tác dụng phụ quan sát được.
- Chọn nơi kiểm thử chính cho mỗi quy tắc, thay vì lặp mọi tổ hợp qua API.
- Phân biệt lỗi quy tắc nghiệp vụ, lỗi chuyển đổi dữ liệu ở adapter, lỗi tương thích hợp đồng và lỗi nối các thành phần.
- Thiết kế dữ liệu biên, kiểm tra trạng thái không đổi khi bị từ chối và kiểm tra rollback khi lưu thất bại.
- Nêu chính xác điều một test đã chứng minh và điều vẫn nằm ngoài phạm vi.

Một chức năng Python có thể tính đúng trong một hàm nhưng vẫn trả sai mã HTTP, quên commit dữ liệu hoặc ghép nhầm repository khi khởi tạo ứng dụng. Vì vậy, câu hỏi đầu tiên khi thiết kế kiểm thử không phải là “dùng mock nào?”, mà là “cam kết nào của chức năng cần được chứng minh, bằng quan sát nào, ở ranh giới nào?”.

Bài học này xây dựng một bản đồ từ tiêu chí nghiệm thu đến các kiểm thử có trách nhiệm rõ ràng. Ví dụ xuyên suốt là chức năng đặt chỗ trong một ứng dụng Python của chính nhóm phát triển. Tất cả dữ liệu là giả lập; các ví dụ chỉ dùng bộ nhớ, cơ sở dữ liệu tạm và HTTP test client trong cùng tiến trình, không gọi hệ thống đang phục vụ người dùng.

## 1. Từ yêu cầu sản phẩm đến bằng chứng kiểm thử

**Tiêu chí nghiệm thu** là điều kiện để các bên chấp nhận chức năng. **Test case** là một cách thu thập bằng chứng cho một phần của tiêu chí đó. Một tiêu chí thường cần nhiều test, còn một test xuyên thành phần có thể cung cấp bằng chứng hỗ trợ cho nhiều tiêu chí.

Ví dụ, yêu cầu “đặt chỗ thành công thì lưu lại” còn thiếu:

1. Bao nhiêu chỗ được phép đặt trong một lần?
2. Đặt khi còn đúng bằng số chỗ yêu cầu có được không?
3. Khi từ chối, số chỗ còn lại có được thay đổi không?
4. “Lưu lại” nghĩa là thấy trong đối tượng Python, trong transaction hiện tại hay từ một kết nối cơ sở dữ liệu mới?
5. API biểu diễn thành công và thất bại như thế nào?

Những điểm chưa rõ phải được giải quyết trong đặc tả, không nên để người viết test tự quyết rồi biến quyết định đó thành yêu cầu ngầm.

## 2. Bốn góc nhìn kiểm thử và ranh giới bằng chứng

| Góc nhìn | Câu hỏi chính | Thành phần thường dùng thật | Thành phần có thể thay thế | Không tự chứng minh được |
| --- | --- | --- | --- | --- |
| Lõi nghiệp vụ | Quy tắc có đúng với mọi lớp dữ liệu quan trọng không? | Hàm miền, đối tượng miền, application service | Đồng hồ, bộ sinh ID, cổng lưu trữ | SQL, định dạng HTTP, cấu hình triển khai |
| Adapter | Việc chuyển đổi và giao tiếp với công nghệ cụ thể có đúng không? | Repository SQL với DB thử nghiệm; HTTP adapter với framework thật | Các cổng nằm ngoài ranh giới đang xét | Toàn bộ quy tắc và toàn bộ đường đi sử dụng |
| Hợp đồng | Hai phía có thống nhất cấu trúc và ý nghĩa thông điệp không? | Bộ tạo request, bộ đọc response hoặc adapter của provider | Phía còn lại được mô phỏng theo hợp đồng | Provider thật tương thích nếu chưa xác minh provider; độ bền dữ liệu |
| Luồng xuyên thành phần | Các thành phần thật trong phạm vi đã chọn có được nối đúng không? | Đầu vào, service, repository, DB thử nghiệm | Các hệ thống bên ngoài phạm vi | Máy chủ, mạng, tiến trình worker hoặc dịch vụ đã bị thay thế |

Đây là các góc nhìn có thể giao nhau, không phải bốn hộp loại trừ nhau. Một test dùng Flask thật và service giả vừa kiểm tra HTTP adapter, vừa có thể kiểm tra phần provider của hợp đồng. Một test dùng API, service và SQLite thật là kiểm thử tích hợp xuyên thành phần, dù không mở cổng mạng.

Cần mô tả phạm vi cụ thể thay vì chỉ gắn nhãn “unit” hay “end-to-end”. Test client trong tiến trình không đi qua reverse proxy, TLS, máy chủ WSGI/ASGI hay tiến trình hệ điều hành độc lập. Nó không phải bằng chứng cho những ranh giới đó.

Sơ đồ chức năng mẫu:

```mermaid
flowchart LR
    H["HTTP JSON qua test client"] --> A["HTTP adapter"]
    A --> S["BookingService"]
    S --> D["Quy tắc miền: kiểu và giới hạn"]
    S --> U["Unit of Work: commit hoặc rollback"]
    U --> R["SQLite repository"]
    R --> B["DB tạm riêng từng test"]
    B --> O["Snapshot bằng kết nối mới"]
```

**Port** là giao diện mà ứng dụng cần, chẳng hạn đọc số chỗ còn lại. **Adapter** là mã cụ thể thực hiện hoặc cung cấp giao diện đó, chẳng hạn repository dùng SQLite hoặc route HTTP nhận JSON. Lõi không cần biết HTTP status hay cú pháp SQL.

## 3. Chốt một tình huống nghiệm thu đủ cụ thể

### 3.1. Dữ kiện và phạm vi

Ứng dụng nhận đặt chỗ cho một buổi học:

- Buổi `S-01` ban đầu còn 5 chỗ.
- Mỗi lần đặt từ 1 đến 4 chỗ, bao gồm hai đầu mút.
- Số chỗ phải là số nguyên Python thực sự; không nhận `bool`, số thực hay chuỗi thay cho số nguyên. Với JSON, `true` không được hiểu là 1 chỗ.
- Được phép đặt hết số chỗ còn lại, nhưng không được đặt vượt.
- Một lượt đặt thành công tạo một bản ghi gồm `booking_id`, `session_id`, `seats` và giảm số chỗ trong cùng transaction.
- `booking_id` do ứng dụng sinh ra. Trong test có thể tiêm bộ sinh trả về một giá trị cố định.
- Có API tạo lượt đặt và đọc lượt đặt theo ID.

Đây là mô hình học tập nhỏ, chưa đặc tả hủy chỗ, thanh toán, tài khoản, đặt trùng theo người dùng, idempotency hay tranh chấp giữa các yêu cầu đồng thời. Không được suy từ các test tuần tự bên dưới rằng các yêu cầu mở rộng này đã được đáp ứng.

### 3.2. Danh sách tiêu chí

| ID | Điều kiện và hành động | Kết quả cần quan sát |
| --- | --- | --- |
| AC-01 | Buổi tồn tại, yêu cầu hợp lệ và đủ chỗ | Tạo đúng một lượt đặt; số chỗ còn lại giảm đúng lượng yêu cầu |
| AC-02 | Số chỗ không phải số nguyên hợp lệ trong đoạn 1–4 | Từ chối với lỗi `invalid_seats`; không tạo lượt đặt và không đổi số chỗ |
| AC-03 | Số chỗ hợp lệ nhưng lớn hơn số còn lại | Từ chối với lỗi `not_enough_seats`; không thay đổi dữ liệu |
| AC-04 | Mã buổi không tồn tại | Từ chối với lỗi `session_not_found`; không tạo dữ liệu mới |
| AC-05 | Lỗi lưu xảy ra sau khi đã cập nhật số chỗ nhưng trước commit | Không giữ lại cập nhật dở dang; sau khi mở kết nối mới, trạng thái bằng trước thao tác |
| AC-06 | Gọi giao diện HTTP | Đúng request/response, kiểu trường và ánh xạ lỗi theo hợp đồng bên dưới |
| AC-07 | Tạo qua API rồi đọc theo ID bằng một instance ứng dụng mới dùng cùng DB | Đọc đúng lượt đặt đã commit; dữ liệu không chỉ tồn tại trong bộ nhớ của request đầu |

AC-01 có nhiều lớp bằng chứng: phép trừ được kiểm ở lõi, sự bền vững được kiểm ở adapter và việc route thật nối đúng service thật được kiểm ở luồng xuyên thành phần. Không một assertion đơn lẻ nào thay thế cả ba.

### 3.3. Ví dụ Given–When–Then

```gherkin
Given buổi S-01 tồn tại và còn 5 chỗ
When đặt 3 chỗ
Then nhận một lượt đặt cho S-01 với seats bằng 3
And số chỗ còn lại là 2
And lượt đặt có thể được đọc từ một kết nối lưu trữ mới
```

```gherkin
Given buổi S-01 còn 2 chỗ
When đặt 3 chỗ
Then nhận lỗi not_enough_seats
And số chỗ còn lại vẫn là 2
And không có lượt đặt mới
```

Không dùng “hệ thống hoạt động chính xác” làm kết quả mong đợi. Mỗi `Then` phải dẫn đến một quan sát cụ thể, như giá trị trả về, mã lỗi hoặc trạng thái được lưu.

## 4. Lập ma trận truy vết trước khi viết test

Một ma trận hữu ích cần có tiêu chí, lớp dữ liệu, nơi kiểm chính và oracle. **Oracle** là căn cứ để kết luận kết quả đúng hay sai. Trong ví dụ này, oracle đến từ các tiêu chí và số học đơn giản, không phải từ việc gọi lại chính hàm cần kiểm tra.

| Tiêu chí | Lớp dữ liệu/kịch bản | Test chính dự kiến | Oracle | Bằng chứng hỗ trợ |
| --- | --- | --- | --- | --- |
| AC-01 | Hợp lệ: 1 chỗ, 4 chỗ, đặt hết | `test_ac01_remaining_after` | Số còn lại cụ thể | Test commit và tạo qua HTTP |
| AC-02 | 0, 5, âm, `True`, `1.0`, `"1"`, `None` | `test_ac02_invalid_seats` | Đúng loại lỗi miền | Service không mở UoW; HTTP trả 422 |
| AC-03 | Còn 2, yêu cầu 3; còn 0, yêu cầu 1 | `test_ac03_insufficient_seats` | Lỗi miền và trạng thái không đổi | HTTP ánh xạ thành 409 |
| AC-04 | Mã buổi không có trong DB | `test_ac04_unknown_session_keeps_state` | Lỗi và DB không đổi | HTTP ánh xạ thành 404 |
| AC-05 | Insert bản ghi gặp lỗi sau update | `test_ac05_insert_failure_rolls_back` | Snapshot trước/sau bằng nhau từ kết nối mới | Không lấy mock commit làm bằng chứng chính |
| AC-06 | Thành công, lỗi nghiệp vụ, sai đầu vào | Nhóm `test_ac06_*` | Status, JSON, kiểu trường, request truyền vào service | Kiểm tra phía consumer nếu có client riêng |
| AC-07 | POST rồi GET từ app mới | `test_ac07_create_then_read_from_new_app` | ID và nội dung lưu trữ nhất quán | Đường từ HTTP đến DB được ghép thật |

Khi triển khai, thêm node ID hoặc đường dẫn test cụ thể, người chịu trách nhiệm và kết quả của lần chạy tương ứng với revision. Ô “có test” không có nghĩa là test đã chạy, đã pass hoặc đủ sức phát hiện lỗi liên quan.

Đặt một test làm bằng chứng **chính** giúp tránh sao chép mọi tổ hợp qua tất cả các tầng. Ví dụ, toàn bộ biên số học nằm ở lõi; ở HTTP chỉ cần các đại diện chứng minh chuyển đổi đúng, cộng các đầu vào riêng của giao thức.

## 5. Chọn dữ liệu và quan sát có khả năng bắt lỗi

### 5.1. Phân vùng tương đương và giá trị biên

Với số lượng cho phép từ 1 đến 4:

- Ngay dưới cận: 0.
- Tại cận dưới: 1.
- Giá trị giữa: 2 hoặc 3.
- Tại cận trên: 4.
- Ngay trên cận: 5.
- Sai kiểu: `True`, `1.0`, `"1"`, `None`.

Với số chỗ còn lại `r`, kiểm tra cả yêu cầu bằng `r` và lớn hơn `r`. Hai ranh giới độc lập phải được kiểm tra riêng: `seats=5` sai giới hạn một lượt dù DB còn 10; `seats=3` nằm trong giới hạn nhưng không đủ nếu DB chỉ còn 2.

Nếu cả số lượng và mã buổi đều sai, cần quy định thứ tự ưu tiên lỗi khi điều đó là một phần hợp đồng. Ví dụ của bài kiểm tra số lượng trước khi truy cập kho lưu trữ. Không vô tình biến thứ tự nội bộ thành cam kết nếu sản phẩm không cần.

### 5.2. Kiểm tra cả điều xảy ra lẫn điều không được xảy ra

Khi thành công, chỉ `assert result is not None` là quá yếu. Cần kiểm ID, buổi, số chỗ và trạng thái lưu sau commit.

Khi thất bại, chỉ `pytest.raises(...)` cũng chưa đủ nếu tiêu chí yêu cầu không thay đổi dữ liệu. Hãy chụp trạng thái trước và sau bằng một kết nối khác. Một ngoại lệ đúng vẫn có thể đi kèm dữ liệu đã ghi dở.

Không tính kỳ vọng bằng `remaining_after(5, 3)` rồi so với kết quả từ hệ thống đang dùng chính hàm đó. Kỳ vọng phải là `2`, được suy trực tiếp từ tiêu chí.

## 6. Kiểm thử lõi nghiệp vụ và điều phối ca sử dụng

Các đoạn mã sau tạo một ví dụ tham chiếu tối giản. Tên file trong code block là cách tổ chức gợi ý cho một dự án `booking_demo`, không phải yêu cầu thao tác lên một hệ thống thật. Mã dùng Python 3.12 trở lên; bộ kiểm thử dùng pytest và HTTP adapter dùng Flask. Dự án thực tế cần khóa phiên bản thư viện trong môi trường của mình.

### 6.1. Hàm miền không phụ thuộc framework

```python
# booking_demo/core.py
from dataclasses import dataclass


class InvalidSeats(ValueError):
    pass


class NotEnoughSeats(ValueError):
    pass


class SessionNotFound(LookupError):
    pass


class BookingNotFound(LookupError):
    pass


@dataclass(frozen=True)
class Booking:
    booking_id: str
    session_id: str
    seats: int


def validate_seats(seats: int) -> None:
    # bool là lớp con của int, nên isinstance(True, int) không đủ.
    if type(seats) is not int or not 1 <= seats <= 4:
        raise InvalidSeats("seats must be an integer from 1 to 4")


def remaining_after(remaining: int, seats: int) -> int:
    validate_seats(seats)
    if seats > remaining:
        raise NotEnoughSeats("not enough seats")
    return remaining - seats
```

`remaining` được xem là trạng thái nội bộ hợp lệ, không âm. Ràng buộc kho lưu trữ bên dưới bảo vệ bất biến đó. Nếu ứng dụng còn nhận trạng thái tồn từ nguồn ngoài, cần thêm tiêu chí xác thực riêng cho nguồn ấy.

```python
# tests/core/test_rules.py
import pytest

from booking_demo.core import (
    InvalidSeats,
    NotEnoughSeats,
    remaining_after,
)


@pytest.mark.parametrize(
    "remaining,seats,expected",
    [(5, 1, 4), (5, 4, 1), (3, 3, 0), (1, 1, 0)],
    ids=["minimum", "maximum", "take-all", "last-seat"],
)
def test_ac01_remaining_after(remaining, seats, expected):
    assert remaining_after(remaining, seats) == expected


@pytest.mark.parametrize("seats", [0, 5, -1, True, 1.0, "1", None])
def test_ac02_invalid_seats(seats):
    with pytest.raises(InvalidSeats):
        remaining_after(10, seats)


@pytest.mark.parametrize("remaining,seats", [(2, 3), (0, 1)])
def test_ac03_insufficient_seats(remaining, seats):
    with pytest.raises(NotEnoughSeats):
        remaining_after(remaining, seats)
```

Tham số hóa giữ các trường hợp có cùng cấu trúc trong một test, nhưng vẫn cho từng bộ dữ liệu một kết quả riêng. pytest truyền trực tiếp giá trị tham số, không tự sao chép các đối tượng mutable; vì vậy tránh tái sử dụng cùng một dict bị sửa giữa các trường hợp. [Tài liệu pytest về tham số hóa](https://docs.pytest.org/en/stable/how-to/parametrize.html).

### 6.2. Khai báo các cổng ứng dụng cần

```python
# booking_demo/application.py
from typing import Callable, Protocol

from booking_demo.core import Booking, remaining_after, validate_seats


class Repository(Protocol):
    def remaining(self, session_id: str) -> int:
        """Đọc số chỗ hoặc báo buổi không tồn tại."""

    def set_remaining(self, session_id: str, value: int) -> None:
        """Cập nhật số chỗ trong transaction hiện tại."""

    def add(self, booking: Booking) -> None:
        """Thêm lượt đặt trong transaction hiện tại."""

    def get(self, booking_id: str) -> Booking:
        """Đọc lượt đặt hoặc báo ID không tồn tại."""


class UnitOfWork(Protocol):
    repo: Repository

    def __enter__(self) -> "UnitOfWork":
        """Mở transaction và cung cấp repository."""

    def __exit__(self, exc_type, exc, traceback) -> None:
        """Rollback phần chưa commit và đóng tài nguyên."""

    def commit(self) -> None:
        """Giữ lại toàn bộ thay đổi của transaction."""


class BookingService:
    def __init__(
        self,
        uow_factory: Callable[[], UnitOfWork],
        new_id: Callable[[], str],
    ):
        self.uow_factory = uow_factory
        self.new_id = new_id

    def create(self, session_id: str, seats: int) -> Booking:
        validate_seats(seats)
        with self.uow_factory() as uow:
            before = uow.repo.remaining(session_id)
            after = remaining_after(before, seats)
            booking = Booking(self.new_id(), session_id, seats)
            uow.repo.set_remaining(session_id, after)
            uow.repo.add(booking)
            uow.commit()
        return booking

    def get(self, booking_id: str) -> Booking:
        with self.uow_factory() as uow:
            return uow.repo.get(booking_id)
```

Unit of Work, viết tắt là UoW, gom các thay đổi thuộc cùng một transaction. Service quyết định khi nào được commit; adapter chịu trách nhiệm cơ chế transaction cụ thể và rollback nếu chưa commit.

Có thể kiểm chứng yêu cầu “đầu vào số lượng sai không chạm kho lưu trữ” mà không dựng DB:

```python
# tests/core/test_application.py
import pytest

from booking_demo.application import BookingService
from booking_demo.core import InvalidSeats


def test_ac02_invalid_input_does_not_open_storage():
    def forbidden_uow():
        raise AssertionError("storage must not be opened")

    service = BookingService(forbidden_uow, new_id=lambda: "B-01")

    with pytest.raises(InvalidSeats):
        service.create("S-01", 0)
```

Đây là kiểm tra ranh giới điều phối, không chứng minh transaction thật. Với luồng thành công, nhóm có thể bổ sung fake repository để kiểm nhanh nhiều tổ hợp. Fake chỉ nên lưu và đọc dữ liệu, không tự cài lại quy tắc giới hạn số chỗ; nếu cả production và fake cùng sao chép một quy tắc sai thì test dễ tạo niềm tin giả.

## 7. Kiểm thử adapter lưu trữ bằng công nghệ thật trong phạm vi tạm

### 7.1. Adapter tham chiếu

Đoạn sau chủ động dùng transaction SQL với `BEGIN`, còn `sqlite3` ở chế độ legacy và `isolation_level=None` để tránh mở transaction ngầm. Việc chỉ định `autocommit` làm rõ hành vi trên Python 3.12+. Context manager của connection không tự đóng connection, nên UoW vẫn đóng tài nguyên rõ ràng. [Tài liệu Python 3.12 về điều khiển transaction và connection](https://docs.python.org/3.12/library/sqlite3.html#transaction-control).

```python
# booking_demo/sqlite_adapter.py
import sqlite3
from contextlib import closing

from booking_demo.core import Booking, BookingNotFound, SessionNotFound


SCHEMA = """
CREATE TABLE sessions (
    session_id TEXT PRIMARY KEY,
    remaining INTEGER NOT NULL CHECK (remaining >= 0)
);
CREATE TABLE bookings (
    booking_id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES sessions(session_id),
    seats INTEGER NOT NULL CHECK (seats BETWEEN 1 AND 4)
);
"""


def open_connection(path):
    conn = sqlite3.connect(
        path,
        isolation_level=None,
        autocommit=sqlite3.LEGACY_TRANSACTION_CONTROL,
    )
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def create_schema(path):
    with closing(open_connection(path)) as conn:
        conn.executescript(SCHEMA)


class SqliteRepository:
    def __init__(self, conn):
        self.conn = conn

    def remaining(self, session_id):
        row = self.conn.execute(
            "SELECT remaining FROM sessions WHERE session_id = ?",
            (session_id,),
        ).fetchone()
        if row is None:
            raise SessionNotFound(session_id)
        return row[0]

    def set_remaining(self, session_id, value):
        self.conn.execute(
            "UPDATE sessions SET remaining = ? WHERE session_id = ?",
            (value, session_id),
        )

    def add(self, booking):
        self.conn.execute(
            "INSERT INTO bookings(booking_id, session_id, seats) "
            "VALUES (?, ?, ?)",
            (booking.booking_id, booking.session_id, booking.seats),
        )

    def get(self, booking_id):
        row = self.conn.execute(
            "SELECT booking_id, session_id, seats FROM bookings "
            "WHERE booking_id = ?",
            (booking_id,),
        ).fetchone()
        if row is None:
            raise BookingNotFound(booking_id)
        return Booking(*row)


class SqliteUow:
    def __init__(self, path):
        self.path = path

    def __enter__(self):
        self.conn = open_connection(self.path)
        try:
            self.conn.execute("BEGIN")
        except BaseException:
            self.conn.close()
            raise
        self.repo = SqliteRepository(self.conn)
        return self

    def commit(self):
        self.conn.commit()

    def __exit__(self, exc_type, exc, traceback):
        try:
            if self.conn.in_transaction:
                self.conn.rollback()
        finally:
            self.conn.close()
```

Các truy vấn dùng tham số thay cho nối chuỗi giá trị. Đây là adapter cho phạm vi tuần tự đã nêu, không phải thiết kế hoàn chỉnh cho đặt chỗ cạnh tranh. Nếu thêm tiêu chí đồng thời, cần thiết kế cập nhật có điều kiện hoặc cơ chế khóa phù hợp, rồi kiểm bằng nhiều transaction độc lập trên đúng loại DB triển khai. Không giả định SQLite thay thế được ngữ nghĩa khóa, kiểu dữ liệu hoặc isolation của PostgreSQL.

### 7.2. Fixture với dữ liệu độc lập cho từng test

Fixture tạo DB riêng dưới `tmp_path`, nạp duy nhất dữ liệu cần cho ca kiểm thử và cung cấp hàm đọc snapshot bằng kết nối mới. pytest hỗ trợ fixture theo tên và fixture có bước teardown; `tmp_path` cung cấp thư mục tạm riêng cho mỗi lần gọi test. [Hướng dẫn fixture của pytest](https://docs.pytest.org/en/stable/how-to/fixtures.html), [tham chiếu fixture dựng sẵn](https://docs.pytest.org/en/stable/reference/fixtures.html).

```python
# tests/conftest.py
from contextlib import closing

import pytest

from booking_demo.sqlite_adapter import create_schema, open_connection


@pytest.fixture
def db_path(tmp_path):
    path = tmp_path / "bookings.sqlite3"
    create_schema(path)
    with closing(open_connection(path)) as conn:
        conn.execute(
            "INSERT INTO sessions(session_id, remaining) VALUES (?, ?)",
            ("S-01", 5),
        )
    return path


@pytest.fixture
def snapshot(db_path):
    def read():
        with closing(open_connection(db_path)) as conn:
            sessions = conn.execute(
                "SELECT session_id, remaining FROM sessions "
                "ORDER BY session_id"
            ).fetchall()
            bookings = conn.execute(
                "SELECT booking_id, session_id, seats FROM bookings "
                "ORDER BY booking_id"
            ).fetchall()
        return {"sessions": sessions, "bookings": bookings}

    return read
```

Lệnh nạp dữ liệu ở đây là một statement độc lập ngoài transaction tường minh, nên được SQLite commit theo chế độ kết nối đã chọn. Trong mã có transaction tường minh thì vẫn cần commit hoặc rollback như UoW.

Không dùng một file DB chung cho toàn bộ test nếu các test sửa dữ liệu. Không phụ thuộc thứ tự như “test tạo chạy trước, test đọc chạy sau”. Khi chạy song song, thư mục và dữ liệu cũng phải tách biệt. Với DB server thử nghiệm, dùng database/schema riêng hoặc chiến lược cách ly tương đương; không trỏ biến môi trường test vào DB thật.

### 7.3. Quan sát commit, từ chối và rollback

```python
# tests/adapters/test_sqlite_uow.py
import sqlite3

import pytest

from booking_demo.application import BookingService
from booking_demo.core import NotEnoughSeats, SessionNotFound
from booking_demo.sqlite_adapter import SqliteUow


def make_service(db_path, booking_id):
    return BookingService(
        uow_factory=lambda: SqliteUow(db_path),
        new_id=lambda: booking_id,
    )


def test_ac01_commits_booking_and_remaining(db_path, snapshot):
    service = make_service(db_path, "B-01")

    result = service.create("S-01", 3)

    assert (result.booking_id, result.session_id, result.seats) == (
        "B-01", "S-01", 3,
    )
    assert snapshot() == {
        "sessions": [("S-01", 2)],
        "bookings": [("B-01", "S-01", 3)],
    }


def test_ac03_insufficient_seats_keeps_state(db_path, snapshot):
    make_service(db_path, "B-01").create("S-01", 3)
    before = snapshot()

    with pytest.raises(NotEnoughSeats):
        make_service(db_path, "B-02").create("S-01", 3)

    assert snapshot() == before


def test_ac04_unknown_session_keeps_state(db_path, snapshot):
    before = snapshot()

    with pytest.raises(SessionNotFound):
        make_service(db_path, "B-01").create("S-missing", 1)

    assert snapshot() == before


def test_ac05_insert_failure_rolls_back(db_path, snapshot):
    service = make_service(db_path, "B-fixed")
    service.create("S-01", 1)
    before = snapshot()

    # ID cố định làm INSERT thứ hai vi phạm khóa chính.
    # UPDATE số chỗ đã được thực hiện trước INSERT trong cùng UoW.
    with pytest.raises(sqlite3.IntegrityError):
        service.create("S-01", 2)

    assert snapshot() == before
```

Test AC-05 dùng lỗi dữ liệu tạm có kiểm soát để đưa đường chạy đến đoạn sau update và trước commit. Nó không mô phỏng mất điện hay đứt kết nối lúc commit. Nếu ứng dụng thêm kiểm tra ID trùng trước update, cần chọn một điểm gây lỗi khác để vẫn kiểm được rollback sau thay đổi đầu tiên.

Một test bổ sung hữu ích là rời UoW mà không gọi `commit()`, rồi kiểm dữ liệu chưa được giữ lại. Test này bắt trường hợp ai đó đổi `__exit__` sang tự commit mọi lần thoát bình thường, làm thay đổi hợp đồng UoW.

```python
def test_uow_without_commit_discards_changes(db_path, snapshot):
    before = snapshot()

    with SqliteUow(db_path) as uow:
        uow.repo.set_remaining("S-01", 0)

    assert snapshot() == before
```

DB trong bộ nhớ có thể nhanh, nhưng một DB `:memory:` thông thường thuộc về một connection. Dùng nhiều connection rồi mong chúng thấy cùng dữ liệu là một lỗi setup phổ biến. File tạm giúp ví dụ này kiểm tra rõ ranh giới mở lại connection. Nếu production có migration, bộ kiểm thử adapter của dự án nên dựng schema bằng migration thật; hàm `create_schema` ở đây chỉ dành cho ví dụ tự chứa.

## 8. Kiểm thử hợp đồng HTTP mà không trộn mọi quy tắc vào route

### 8.1. Công bố hợp đồng trước

Hợp đồng của ví dụ:

| Request/tình huống | Status | Nội dung JSON cần có |
| --- | --- | --- |
| `POST /bookings`, media type JSON, body có `session_id` là chuỗi không rỗng và `seats` là số nguyên hợp lệ; đủ chỗ | 201 | `booking_id: string`, `session_id: string`, `seats: integer` |
| Không gửi media type JSON | 415 | `{"error": "unsupported_media_type"}` |
| Body JSON không giải mã được hoặc không phải object | 400 | `{"error": "invalid_body"}` |
| `session_id` thiếu, sai kiểu hoặc chỉ có khoảng trắng | 422 | `{"error": "invalid_request"}` |
| `seats` thiếu, sai kiểu hoặc ngoài 1–4 | 422 | `{"error": "invalid_seats"}` |
| Không đủ chỗ | 409 | `{"error": "not_enough_seats"}` |
| Buổi không tồn tại | 404 | `{"error": "session_not_found"}` |
| `GET /bookings/{booking_id}` thành công | 200 | Cùng cấu trúc lượt đặt như khi tạo |
| ID lượt đặt không tồn tại | 404 | `{"error": "booking_not_found"}` |

Các response trên có media type `application/json`. Chuỗi thông báo nội bộ của exception không phải nội dung hợp đồng. Bộ đọc phía client không nên phụ thuộc vào câu tiếng Anh của exception hoặc thứ tự key trong JSON.

Chính sách trường dư cũng cần rõ: ví dụ này bỏ qua trường request không sử dụng; consumer chấp nhận response có thêm trường nhưng vẫn yêu cầu các trường đang dùng giữ đúng kiểu và ý nghĩa. Nếu sản phẩm chọn từ chối trường dư, cần ghi lại và thêm test tương ứng.

### 8.2. HTTP adapter tham chiếu

```python
# booking_demo/http_adapter.py
from dataclasses import asdict

from flask import Flask, jsonify, request

from booking_demo.core import (
    BookingNotFound,
    InvalidSeats,
    NotEnoughSeats,
    SessionNotFound,
)


def create_app(service):
    app = Flask(__name__)

    @app.post("/bookings")
    def create_booking():
        if not request.is_json:
            return jsonify(error="unsupported_media_type"), 415
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify(error="invalid_body"), 400
        session_id = body.get("session_id")
        if not isinstance(session_id, str) or not session_id.strip():
            return jsonify(error="invalid_request"), 422
        seats = body.get("seats")
        if type(seats) is not int:
            return jsonify(error="invalid_seats"), 422
        try:
            booking = service.create(session_id, seats)
        except InvalidSeats:
            return jsonify(error="invalid_seats"), 422
        except NotEnoughSeats:
            return jsonify(error="not_enough_seats"), 409
        except SessionNotFound:
            return jsonify(error="session_not_found"), 404
        return jsonify(asdict(booking)), 201

    @app.get("/bookings/<booking_id>")
    def get_booking(booking_id):
        try:
            booking = service.get(booking_id)
        except BookingNotFound:
            return jsonify(error="booking_not_found"), 404
        return jsonify(asdict(booking)), 200

    return app
```

Adapter không tự chuyển `"3"` thành `3`, không tự quyết định còn đủ chỗ và không bắt mọi exception rồi biến thành “không đủ chỗ”. Exception hạ tầng ngoài danh sách trên được coi là lỗi ngoài các kết quả nghiệp vụ đã công bố. Khi bổ sung hợp đồng lỗi hạ tầng 500/503, cần có error handler và test riêng; không được coi HTML lỗi mặc định của framework là hợp đồng JSON hoàn chỉnh.

### 8.3. Service giả phục vụ kiểm tra giao diện

Để biết một HTTP adapter có dịch đúng lời gọi và lỗi hay không, không cần dựng DB cho mọi test. Service giả dưới đây ghi nhận đầu vào và trả một kết quả định trước. Nó không tính số chỗ còn lại.

```python
# tests/contract/test_http_contract.py
import pytest

from booking_demo.core import (
    Booking,
    BookingNotFound,
    InvalidSeats,
    NotEnoughSeats,
    SessionNotFound,
)
from booking_demo.http_adapter import create_app


class StubService:
    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error
        self.calls = []

    def create(self, session_id, seats):
        self.calls.append(("create", session_id, seats))
        if self.error is not None:
            raise self.error
        return self.result

    def get(self, booking_id):
        self.calls.append(("get", booking_id))
        if self.error is not None:
            raise self.error
        return self.result


def client_for(service):
    app = create_app(service)
    app.config["TESTING"] = True
    return app.test_client()


def test_ac06_create_response_and_service_input():
    service = StubService(result=Booking("B-01", "S-01", 3))
    client = client_for(service)

    response = client.post(
        "/bookings", json={"session_id": "S-01", "seats": 3},
    )

    assert response.status_code == 201
    assert response.mimetype == "application/json"
    body = response.get_json()
    assert body["booking_id"] == "B-01"
    assert body["session_id"] == "S-01"
    assert type(body["seats"]) is int
    assert body["seats"] == 3
    assert service.calls == [("create", "S-01", 3)]


@pytest.mark.parametrize(
    "error,status,code",
    [
        (InvalidSeats(), 422, "invalid_seats"),
        (NotEnoughSeats(), 409, "not_enough_seats"),
        (SessionNotFound(), 404, "session_not_found"),
    ],
)
def test_ac06_domain_errors_map_to_http(error, status, code):
    service = StubService(error=error)
    response = client_for(service).post(
        "/bookings", json={"session_id": "S-01", "seats": 3},
    )

    assert response.status_code == status
    assert response.mimetype == "application/json"
    assert response.get_json() == {"error": code}


@pytest.mark.parametrize("seats", [True, "3", 3.0, None])
def test_ac06_wrong_seats_type_stops_at_adapter(seats):
    service = StubService()
    response = client_for(service).post(
        "/bookings", json={"session_id": "S-01", "seats": seats},
    )

    assert response.status_code == 422
    assert response.get_json() == {"error": "invalid_seats"}
    assert service.calls == []


@pytest.mark.parametrize("session_id", [None, 7, "", "   "])
def test_ac06_invalid_session_id_stops_at_adapter(session_id):
    service = StubService()
    response = client_for(service).post(
        "/bookings", json={"session_id": session_id, "seats": 1},
    )

    assert response.status_code == 422
    assert response.get_json() == {"error": "invalid_request"}
    assert service.calls == []


@pytest.mark.parametrize(
    "request_kwargs,status,code",
    [
        ({"data": "plain text", "content_type": "text/plain"},
         415, "unsupported_media_type"),
        ({"data": "{", "content_type": "application/json"},
         400, "invalid_body"),
        ({"json": []}, 400, "invalid_body"),
        ({"json": {"session_id": "S-01"}}, 422, "invalid_seats"),
        ({"json": {"seats": 1}}, 422, "invalid_request"),
    ],
)
def test_ac06_invalid_request_body(request_kwargs, status, code):
    service = StubService()
    response = client_for(service).post("/bookings", **request_kwargs)

    assert response.status_code == status
    assert response.get_json() == {"error": code}
    assert service.calls == []


def test_ac06_get_missing_booking():
    service = StubService(error=BookingNotFound())
    response = client_for(service).get("/bookings/B-missing")

    assert response.status_code == 404
    assert response.get_json() == {"error": "booking_not_found"}
    assert service.calls == [("get", "B-missing")]
```

Flask test client gọi ứng dụng mà không cần chạy máy chủ thật; tham số `json=` thiết lập dữ liệu JSON cho request. Vì thế đây vẫn là các ví dụ offline trong cùng tiến trình. [Tài liệu Flask về kiểm thử ứng dụng](https://flask.palletsprojects.com/en/stable/testing/).

Test lỗi `InvalidSeats` với service giả chỉ chứng minh **ánh xạ** lỗi 422. Nó không chứng minh service thật biết từ chối 5 chỗ. Quy tắc ấy thuộc test lõi, và một test xuyên thành phần sẽ kiểm tra dây nối giữa hai lớp.

### 8.4. Phân biệt kiểm tra schema, provider và hợp đồng hai phía

Kiểm tra response có trường `seats` kiểu integer mới chỉ kiểm một phần hình dạng. Nó không chứng minh giá trị có ý nghĩa đúng: `seats=1` vẫn hợp schema khi khách đã yêu cầu 3 chỗ.

Nếu có một ứng dụng Python khác gọi API này, cần thêm bằng chứng ở phía consumer:

1. Client thật tạo đúng method, path, header và JSON.
2. Client thật đọc được response hợp lệ và xử lý các lỗi mà nó thực sự sử dụng.
3. Provider thật được xác minh với những tương tác mà consumer phụ thuộc.
4. Kết quả xác minh gắn với phiên bản consumer/provider được xem xét phát hành.

Trong consumer-driven contract testing, test consumer thường làm việc với provider mô phỏng theo hợp đồng, rồi các tương tác đó được xác minh ở provider. Một stub tự viết trả đúng JSON kỳ vọng không hoàn tất vòng xác minh này. [Tài liệu Pact về cơ chế consumer và provider verification](https://docs.pact.io/getting_started/how_pact_works).

Mỗi tương tác hợp đồng cần trạng thái đầu vào độc lập, chẳng hạn “buổi S-01 còn 5 chỗ” hoặc “buổi không tồn tại”. Không buộc hợp đồng GET phụ thuộc việc test POST khác đã chạy trước. Với Pact, khái niệm này được hỗ trợ bằng provider state. [Tài liệu Pact về provider states](https://docs.pact.io/getting_started/provider_states).

Không cần đưa công cụ hợp đồng phân tán vào một ứng dụng một nhóm chỉ để có thêm nhãn test. Tuy nhiên, vẫn phải viết rõ giao diện công khai và kiểm tra tính tương thích khi API, CLI hoặc thông điệp được nhiều bên sử dụng.

## 9. Sản phẩm mẫu: kiểm thử hành trình tạo rồi đọc lượt đặt

Đây là kịch bản đầu-cuối trong **phạm vi ứng dụng trong tiến trình**, ghép các file `core.py`, `application.py`, `sqlite_adapter.py`, `http_adapter.py` và fixture đã trình bày ở mục 6–8. Đầu vào là DB tạm chứa duy nhất buổi `S-01` còn 5 chỗ, chưa có lượt đặt; người dùng gửi JSON `{"session_id": "S-01", "seats": 3}`. Đầu ra phải là HTTP 201 với `{"booking_id": "B-01", "session_id": "S-01", "seats": 3}`; app mới đọc lại nhận HTTP 200 cùng nội dung, còn snapshot từ kết nối mới thấy 2 chỗ và đúng một bản ghi. Các test dưới đây là sản phẩm kiểm chứng hoàn chỉnh cho hành trình và nhánh từ chối, không phải báo cáo kết quả chạy.

Nhóm test này không thay `BookingService`, quy tắc miền hoặc SQLite adapter. Nó dùng app factory thật và DB tạm đã chuẩn bị từ fixture. Chỉ bộ sinh ID được thay để kết quả xác định.

```python
# tests/flows/test_booking_flow.py
import pytest

from booking_demo.application import BookingService
from booking_demo.http_adapter import create_app
from booking_demo.sqlite_adapter import SqliteUow


def wired_app(db_path, booking_id):
    service = BookingService(
        uow_factory=lambda: SqliteUow(db_path),
        new_id=lambda: booking_id,
    )
    app = create_app(service)
    app.config["TESTING"] = True
    return app


def test_ac07_create_then_read_from_new_app(db_path, snapshot):
    first_app = wired_app(db_path, "B-01")
    created = first_app.test_client().post(
        "/bookings", json={"session_id": "S-01", "seats": 3},
    )
    assert created.status_code == 201
    assert created.get_json() == {
        "booking_id": "B-01", "session_id": "S-01", "seats": 3,
    }

    # Instance mới, cùng DB, không chia sẻ một dict trong service cũ.
    second_app = wired_app(db_path, "B-unused")
    loaded = second_app.test_client().get("/bookings/B-01")

    assert loaded.status_code == 200
    assert loaded.get_json() == created.get_json()
    assert snapshot() == {
        "sessions": [("S-01", 2)],
        "bookings": [("B-01", "S-01", 3)],
    }


@pytest.mark.parametrize("seats", [0, 5])
def test_ac02_numeric_bounds_rejected_through_api(db_path, snapshot, seats):
    before = snapshot()
    app = wired_app(db_path, "B-01")

    response = app.test_client().post(
        "/bookings", json={"session_id": "S-01", "seats": seats},
    )

    assert response.status_code == 422
    assert response.get_json() == {"error": "invalid_seats"}
    assert snapshot() == before


def test_ac03_rejection_through_real_components(db_path, snapshot):
    first_app = wired_app(db_path, "B-01")
    first = first_app.test_client().post(
        "/bookings", json={"session_id": "S-01", "seats": 3},
    )
    assert first.status_code == 201
    before = snapshot()

    second_app = wired_app(db_path, "B-02")
    second = second_app.test_client().post(
        "/bookings", json={"session_id": "S-01", "seats": 3},
    )

    assert second.status_code == 409
    assert second.get_json() == {"error": "not_enough_seats"}
    assert snapshot() == before
```

Hai request trong một test là hợp lý khi chính kịch bản cần quan sát chuyển trạng thái. Điều cần tránh là hai **test độc lập** dựa vào dữ liệu do nhau để lại.

**Phân tích thiết kế:**

1. **Lõi có một nguồn quy tắc:** `validate_seats` và `remaining_after` giữ quy tắc 1–4 và đủ chỗ; HTTP adapter chỉ bảo vệ hình dạng request và dịch lỗi. Test biên ở lõi vì thế không cần lặp toàn bộ qua HTTP.
2. **DB tạm dạng file và kết nối mới:** Hai instance ứng dụng không chia sẻ dict lưu trữ. GET và snapshot sau commit giúp phân biệt kết quả trả trong request với dữ liệu thực sự được giữ lại.
3. **Thay đúng thứ cần kiểm soát:** ID cố định làm oracle có thể dự đoán, nhưng service và repository vẫn thật. Nếu thay repository bằng stub trong test này, bằng chứng AC-07 sẽ mất.
4. **Quan sát cả đầu ra lẫn trạng thái:** HTTP 201 chưa đủ; JSON phải đúng dữ kiện và DB phải giảm đúng 3 chỗ. Nhánh đặt thêm 3 khi chỉ còn 2 phải trả 409 và snapshot không đổi; nhánh 0 hoặc 5 phải trả 422. Lỗi insert sau update được kiểm riêng ở AC-05 để không nhầm từ chối nghiệp vụ với rollback hạ tầng.

### Giới hạn của bằng chứng

Test AC-07 mở lại ứng dụng và kết nối DB trong cùng tiến trình. Nó bắt được lỗi quên commit, lưu vào dict thay vì DB hoặc nối nhầm repository trong phạm vi factory được dùng. Nó chưa kiểm việc đóng gói wheel, cấu hình entry point production, migration production, máy chủ WSGI, proxy hay một lần khởi động lại tiến trình thật.

Nếu ứng dụng có composition root riêng cho bản phát hành, nên có test đi qua composition root đó với cấu hình thử nghiệm. Nếu chỉ tự ghép lại bằng tay trong test, test có thể bỏ sót dây nối sai ở entry point thực tế.

Với ứng dụng ASGI, có thể dùng `httpx.ASGITransport` cùng `AsyncClient` để gọi app trong tiến trình. HTTPX không tự kích hoạt các sự kiện lifespan của ASGI app; test cần quản lý startup/shutdown nếu ứng dụng dùng chúng. Chỉ đổi client mà bỏ qua lifecycle có thể khiến test dùng tài nguyên chưa khởi tạo. [Tài liệu HTTPX về ASGI transport và startup/shutdown](https://www.python-httpx.org/advanced/transports/#asgi-startup-and-shutdown).

## 10. Mở rộng bản đồ cho CLI, API ngoài và tác vụ nền

Cùng một quy tắc miền có thể được gọi từ nhiều adapter. Không sao chép quy tắc “1–4 chỗ” vào CLI, route và worker rồi kiểm mỗi bản riêng.

### 10.1. CLI

Một CLI đặt chỗ cần hợp đồng về:

- Tên lệnh, tham số bắt buộc, cách nhận số lượng.
- Mã thoát thành công hoặc thất bại.
- Kênh `stdout` cho kết quả và `stderr` cho lỗi.
- Định dạng đầu ra mà người dùng hoặc script phụ thuộc.

Ở test adapter, dùng runner hoặc gọi hàm entry point với service giả để kiểm parse, ánh xạ lỗi và đầu ra. Ở một luồng xuyên thành phần đại diện, dùng service và DB thử nghiệm thật. Không lấy test trực tiếp `service.create()` làm bằng chứng rằng lệnh CLI đã được khai báo đúng trong gói cài đặt.

### 10.2. API được ứng dụng gọi ra

Ví dụ bổ sung xác nhận chỗ qua một dịch vụ khác:

- Lõi kiểm quyết định cần xác nhận và cách xử lý kết quả nghiệp vụ.
- Adapter HTTP kiểm method, path, payload, timeout được cấu hình và ánh xạ lỗi vào loại lỗi ứng dụng.
- Hợp đồng kiểm dữ liệu mà hai phía thực sự trao đổi.
- Luồng xuyên thành phần dùng endpoint giả lập cục bộ có kiểm soát hoặc transport giả để giữ bộ test offline.

Transport giả không chứng minh dịch vụ thật hiện đang tương thích, DNS đang hoạt động hoặc thông tin đăng nhập còn hiệu lực. Nếu chưa có provider verification hay bằng chứng tương đương, ghi rõ khoảng trống đó thay vì gọi tất cả là “đã tích hợp”.

### 10.3. Tác vụ nền

Nếu tiêu chí mới là “sau khi đặt thành công, có thông báo xác nhận”, cần tách ít nhất ba cam kết:

1. Transaction tạo lượt đặt cũng ghi ý định gửi thông báo một cách nhất quán, nếu thiết kế dùng outbox.
2. Publisher chuyển được dữ liệu sang định dạng message và hàng đợi thử nghiệm.
3. Worker xử lý message, ghi nhận kết quả và tuân thủ chính sách xử lý lại đã đặc tả.

Gọi thẳng hàm worker chỉ kiểm phần xử lý trong tiến trình, không kiểm broker, routing hay việc ack message. Chế độ chạy đồng bộ trong test cũng không chứng minh thứ tự và lỗi của hệ thống bất đồng bộ thật.

Với yêu cầu eventual consistency, tiêu chí phải nêu trạng thái cuối và giới hạn chờ có căn cứ. Bộ test không nên dùng `sleep(5)` một cách tùy ý. Có thể dùng fake clock để kiểm lịch retry ở lõi và cơ chế chờ có giới hạn ở kiểm thử tích hợp cục bộ. Các lần xử lý lại, thông điệp trùng và idempotency phải có tiêu chí riêng nếu chức năng cần chúng.

## 11. Dùng bản đồ để tổ chức bộ test và ra quyết định phát hành

### 11.1. Tổ chức theo ranh giới

Một cấu trúc có thể dùng:

```text
booking_demo/
    core.py
    application.py
    sqlite_adapter.py
    http_adapter.py
tests/
    conftest.py
    core/
        test_rules.py
        test_application.py
    adapters/
        test_sqlite_uow.py
    contract/
        test_http_contract.py
    flows/
        test_booking_flow.py
```

Các thư mục giải thích trách nhiệm, không áp đặt rằng test trong `contract` luôn nhanh hơn test trong `adapters`. Có thể thêm marker đã đăng ký trong cấu hình pytest khi bộ test lớn hơn. Dù chọn theo thư mục hay marker, cần bảo đảm không có nhóm nào bị bỏ quên khỏi quy trình kiểm chứng.

Một chính sách hợp lý là ưu tiên phản hồi nhanh từ lõi, sau đó kiểm adapter và hợp đồng liên quan, cuối cùng chạy những luồng xuyên thành phần có rủi ro cao. Đây là lựa chọn thiết kế của nhóm, không phải một tỷ lệ test cố định áp cho mọi dự án. Nếu chức năng chủ yếu là ánh xạ SQL phức tạp, phần adapter có thể cần nhiều bằng chứng hơn phần lõi.

### 11.2. Điều kiện để gọi một tiêu chí là đã có bằng chứng

Đối với từng AC, tự hỏi:

- Có test chứa assertion gắn trực tiếp với kết quả của AC không?
- Test có đi qua đúng ranh giới cần kiểm, hay thành phần cần chứng minh đã bị mock?
- Các lớp dữ liệu quan trọng, biên và trường hợp không được thay đổi trạng thái đã được xét chưa?
- Fixture có đưa hệ thống vào trạng thái đã ghi trong `Given` không?
- Có kết quả chạy trên revision và môi trường được xem xét không?
- Những phần chưa kiểm đã được ghi rõ để người quyết định phát hành biết chưa?

Tỷ lệ coverage dòng lệnh không trả lời đủ các câu hỏi trên. Chạy qua nhánh `if` mà không kiểm kết quả có thể tạo coverage cao nhưng không phát hiện việc trả sai lỗi hoặc ghi sai dữ liệu.

Có thể đánh giá sức mạnh của thiết kế test bằng câu hỏi phản thực tế: nếu bỏ `commit()`, nếu đổi `>` thành `>=`, nếu trả `seats` dưới dạng chuỗi, test nào phải thất bại? Trong ví dụ:

| Thay đổi sai giả định | Bằng chứng cần phát hiện |
| --- | --- |
| Đổi điều kiện đủ chỗ từ `seats > remaining` thành `seats >= remaining` | Ca đặt hết ở lõi |
| Bỏ commit | Snapshot từ kết nối mới và luồng AC-07 |
| Tự commit cả khi có exception | Test AC-05 rollback |
| Để JSON `true` qua như 1 | Test sai kiểu ở miền và HTTP adapter |
| Trả `seats` là chuỗi | Test kiểu trường hợp đồng |
| Ghép HTTP route với repository bộ nhớ ngoài ý muốn | Luồng app mới và kiểm DB, nếu đi qua đúng composition root |

Không cần sửa production trong môi trường thật để trả lời câu hỏi này. Đây là phương pháp xem test có oracle đúng chỗ hay chỉ xác nhận rằng mã đã chạy.

### 11.3. Đọc thất bại theo ranh giới

| Dấu hiệu | Nơi nên xem trước | Không nên kết luận vội |
| --- | --- | --- |
| Nhiều ca biên lõi cùng sai | Quy tắc và đặc tả giới hạn | Framework HTTP bị lỗi |
| Lõi đúng nhưng snapshot sau thành công rỗng | Commit, đường dẫn DB, vòng đời connection | Cần thêm mock cho test pass |
| Chỉ test hợp đồng sai khi đổi tên trường | Thỏa thuận công khai, serializer, consumer | Chỉ cập nhật snapshot là xong |
| Test adapter đúng nhưng flow sai | Factory, injection, cấu hình và chuyển đổi qua các lớp | Quy tắc số học chắc chắn sai |
| Test chỉ fail khi chạy cả bộ | Dữ liệu dùng chung, fixture scope, trạng thái toàn cục | Cứ chạy lại đến khi xanh |

Một test không ổn định cần được điều tra như vấn đề của bằng chứng: thời gian thật, random không kiểm soát, phụ thuộc thứ tự hoặc tài nguyên chia sẻ. Không che lỗi bằng retry vô hạn. Nếu tạm cách ly test, cần ghi rõ tiêu chí nào đang mất bằng chứng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Mọi ca 0, 1, 4, 5 đều chỉ đi qua HTTP với DB | Test quy tắc bị buộc vào nhiều thành phần; khó xác định lỗi thuộc miền hay cấu hình | Đặt toàn bộ phân vùng ở `test_rules.py`; giữ đại diện 0/5 qua flow để chứng minh dây nối và trạng thái không đổi |
| Service giả trả `InvalidSeats`, rồi kết luận miền đã chặn 5 chỗ | Stub đã áp đặt kết quả, không đi qua `validate_seats` thật | Giữ test này làm bằng chứng ánh xạ 422; bổ sung test lõi với 5 và flow đại diện dùng service thật |
| Chỉ kiểm `pytest.raises` khi insert lỗi | Không quan sát được update bị giữ lại ngoài ý muốn; lỗi đúng nhưng dữ liệu sai vẫn pass | Dùng snapshot trước/sau từ connection mới; bảo đảm dữ kiện đủ chỗ và ID trùng làm lỗi xảy ra sau update |
| Dùng `isinstance(seats, int)` hoặc ép `int(seats)` cho JSON đầu vào | `True` có thể lọt thành 1, chuỗi và số thực có thể bị chấp nhận trái hợp đồng | Giữ `type(seats) is int`; kiểm `True`, `"3"`, `3.0` và `None` ở đúng ranh giới, không gọi service khi sai kiểu |
| Test tạo dùng DB `:memory:`, test đọc mở connection khác | Hai connection thông thường có DB riêng; thất bại không phản ánh lỗi commit của ứng dụng | Dùng file riêng dưới `tmp_path` cho một kịch bản cần mở lại connection; mỗi test độc lập vẫn có DB mới |
| Gọi POST từ một test rồi dựa dữ liệu đó để GET ở test khác | Test phụ thuộc thứ tự hoặc rò dữ liệu giữa lần chạy; chạy lẻ/song song cho kết quả khác | Đặt POST và GET trong cùng test hành trình; với test GET độc lập, fixture dựng sẵn trạng thái của riêng nó |
| Schema response đúng nên ghi “hợp đồng hai phía đã pass” | Kiểu trường không bảo đảm giá trị đúng hoặc consumer/provider thực sự tương thích | Kiểm cả kiểu và giá trị từ yêu cầu; nếu có consumer riêng, xác minh tương tác ở cả consumer và provider theo phiên bản |
| Test client xanh nên ghi “đã kiểm triển khai production” | Test trong tiến trình bỏ qua entry point đóng gói, WSGI/ASGI server, proxy và mạng | Ghi rõ phạm vi; nếu có tiêu chí phát hành cho các ranh giới đó, lập test riêng trong môi trường thử nghiệm được kiểm soát, không dùng hệ thống thật |

## Bài thực hành

Bốn bài độc lập dưới đây dùng dữ kiện giả lập, giới hạn ở phân tích thiết kế test và fixture offline. Không cần kết nối dịch vụ ngoài hoặc chạy mã để hoàn thành; sản phẩm nộp là bảng, đặc tả test hoặc phần cập nhật mã được yêu cầu. Mỗi bài bắt đầu lại từ trạng thái riêng, không mang dữ liệu từ bài trước.

### Bài 1. Chọn bằng chứng chính cho các lớp dữ liệu

**Đầu vào:** Chính sách 1–4 chỗ giữ nguyên; buổi `S-11` ban đầu còn 3 chỗ, chưa có lượt đặt. Bốn ca độc lập lần lượt yêu cầu `1`, `3`, `4` và JSON `true`; ID cho mỗi ca thành công là `B-11` trong DB riêng.

**Yêu cầu đầu ra:** Lập bảng bốn dòng gồm AC liên quan, kết quả miền hoặc lỗi, snapshot mong đợi sau thao tác, nơi kiểm chính và một bằng chứng hỗ trợ nếu cần. Viết thêm một tiêu chí Given–When–Then cho ca đặt hết, không dùng chính hàm miền để tính oracle. Nêu chỗ nào cần test lõi và chỗ nào cần connection mới thay vì đưa mọi tổ hợp qua HTTP.

### Bài 2. Chứng minh rollback sau thay đổi đầu tiên

**Đầu vào:** DB tạm có duy nhất `S-02` còn 4 chỗ; service thật luôn sinh ID `B-02`. Lần đầu đặt 1 chỗ thành công; sau đó thử đặt 2 chỗ bằng cùng service. UoW và thứ tự `set_remaining`, `add`, `commit` giữ như ví dụ.

**Yêu cầu đầu ra:** Viết đặc tả test hoặc thân test mô tả setup, hành động và assertion. Ghi snapshot ngay trước lượt hai, vị trí dự kiến phát sinh `sqlite3.IntegrityError`, snapshot phải thấy từ connection mới sau lỗi và lý do không chọn đặt 4 chỗ cho lượt hai. Thêm một assertion hoặc bước quan sát để ca test không chỉ chứng minh “có exception”.

### Bài 3. Kiểm hợp đồng mà không dựng DB

**Đầu vào:** HTTP adapter thật dùng stub ghi nhận lời gọi, trả `Booking("B-08", "S-08", 2)` cho request hợp lệ. Xét năm request độc lập: (a) JSON hợp lệ cho `S-08`, 2 chỗ; (b) `text/plain` với body `hello`; (c) JSON lỗi cú pháp `{`; (d) JSON `[]`; (e) JSON cho `S-08` với `seats=true`.

**Yêu cầu đầu ra:** Lập bảng status, JSON kỳ vọng hoặc trường bắt buộc, kiểu `seats` nếu có và danh sách `service.calls` cho từng request. Đề xuất assertion chấp nhận thêm trường response nhưng vẫn phát hiện `seats="2"` hoặc `seats=1`. Ghi rõ test này chứng minh điều gì về provider và không chứng minh điều gì về lưu trữ hay consumer riêng.

### Bài 4. Thay đổi một tiêu chí và cập nhật đúng nơi

**Đầu vào:**

Nhóm thay đổi chính sách của chính ứng dụng mẫu:

- Giới hạn mỗi lượt từ 4 lên 6 chỗ.
- Buổi `S-01` trong fixture bài tập còn 7 chỗ.
- Các quy tắc còn lại và hợp đồng kiểu dữ liệu giữ nguyên.
- Không thêm thanh toán, người dùng hay môi trường ngoài.

**Yêu cầu đầu ra:** Thiết kế một bản cập nhật ma trận truy vết, danh sách ca biên lõi, điểm sửa ràng buộc DB/hợp đồng và kịch bản xuyên thành phần có oracle cụ thể. Trả lời đủ sáu ý trước khi đề xuất chỉnh mã:

1. Tiêu chí nào thay đổi, tiêu chí nào giữ nguyên?
2. Những ca biên nào cần thêm hoặc thay thế ở lõi?
3. Ràng buộc nào trong adapter có thể mâu thuẫn với chính sách mới?
4. Cần một luồng xuyên thành phần nào để phát hiện việc miền đã cho phép 6 nhưng DB vẫn chỉ cho phép 4?
5. Test hợp đồng nào phải đổi, và test nào không nên đổi chỉ vì giới hạn tăng?
6. Cần kiểm lại điều gì để bảo đảm AC-05 vẫn đi đến lỗi insert sau update?

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự thiết kế test</summary>

**Bài 1.** Bảng kỳ vọng cho từng DB độc lập:

| Yêu cầu | AC / kết quả | Snapshot sau thao tác | Bằng chứng chính và hỗ trợ |
| --- | --- | --- | --- |
| 1 | AC-01, thành công | Còn 2; một lượt `B-11`, `S-11`, 1 chỗ | Lõi kiểm phép trừ; adapter xác minh commit và một flow đại diện kiểm dây nối |
| 3 | AC-01, thành công, đặt hết | Còn 0; một lượt `B-11`, `S-11`, 3 chỗ | Lõi kiểm dấu so sánh; connection mới xác minh dữ liệu lưu |
| 4 | AC-03, `NotEnoughSeats` | Vẫn còn 3; không có lượt đặt | Lõi kiểm thiếu chỗ; adapter kiểm snapshot không đổi |
| `true` / `True` | AC-02 và AC-06, `InvalidSeats` ở lõi hoặc HTTP 422 `invalid_seats` ở adapter | Vẫn còn 3; không có lượt đặt | Lõi kiểm sai kiểu; HTTP adapter xác minh không gọi service khi nhận boolean |

Given `S-11` còn 3 và chưa có lượt đặt; When đặt 3; Then lượt đặt có seats bằng 3, còn 0 và một lượt được đọc từ connection mới. Oracle là các số 0 và 3 suy từ yêu cầu, không phải gọi lại `remaining_after`. Test hàm miền không có DB nên tự nó không chứng minh snapshot hoặc commit.

**Bài 2.** Sau lượt đầu, snapshot trước lượt hai là `{"sessions": [("S-02", 3)], "bookings": [("B-02", "S-02", 1)]}`. Lượt hai hợp lệ về số lượng và đủ chỗ; service cập nhật remaining tạm thành 1 rồi `INSERT` cùng khóa `B-02` phát sinh `sqlite3.IntegrityError`. Đặc tả test cần `before = snapshot()`, `pytest.raises(sqlite3.IntegrityError)` bao quanh `service.create("S-02", 2)`, rồi `assert snapshot() == before` bằng connection mới. Snapshot này phải vẫn còn 3 và một lượt 1 chỗ, vì transaction thứ hai chưa commit phải rollback toàn bộ. Nếu đặt 4, lỗi thiếu chỗ xảy ra trước update nên không còn kiểm đường rollback sau thay đổi đầu tiên. Nên kiểm snapshot sau lượt đầu bằng giá trị tường minh trên để xác nhận setup đã commit, không chỉ so sánh hai snapshot cùng sai.

**Bài 3.** Mỗi request dùng stub mới có `calls=[]`:

| Request | Status / JSON kỳ vọng | `service.calls` |
| --- | --- | --- |
| a | 201; `booking_id="B-08"`, `session_id="S-08"`, `seats=2` và kiểu chính xác là `int` | `[("create", "S-08", 2)]` |
| b | 415; `{"error": "unsupported_media_type"}` | `[]` |
| c | 400; `{"error": "invalid_body"}` | `[]` |
| d | 400; `{"error": "invalid_body"}` | `[]` |
| e | 422; `{"error": "invalid_seats"}` | `[]` |

Ở a, kiểm `response.mimetype == "application/json"`, từng key bắt buộc, `type(body["seats"]) is int` và `body["seats"] == 2`; không so sánh toàn bộ dict nếu muốn cho phép trường mở rộng. Kiểu và giá trị phải kiểm riêng: `"2"` sai kiểu, còn 1 đúng kiểu nhưng sai ý nghĩa. Bộ test này kiểm HTTP adapter/phần provider với service giả; không chứng minh commit, quy tắc đủ chỗ hoặc việc consumer thật tạo/đọc được tương tác đó.

**Bài 4.** Sáu điểm cần cập nhật:

- AC-01, AC-02 thay đổi tập dữ liệu hợp lệ/không hợp lệ; AC-03 vẫn là quy tắc so với số còn lại. Tài liệu hợp đồng 422 cần đổi phần phạm vi từ 1–4 sang 1–6.
- Ở lõi, dùng các ca 0, 1, 6, 7; thêm ca còn 6 đặt 6 để bảo vệ dấu so sánh. Các sai kiểu `True`, `1.0`, chuỗi và `None` vẫn bị từ chối.
- `CHECK (seats BETWEEN 1 AND 4)` trong bảng `bookings` cần được xem xét cùng migration của dự án. Chỉ đổi hàm miền là chưa đủ.
- Một flow đại diện: còn 7, POST đặt 6, nhận 201, GET thấy 6, kết nối mới thấy còn 1 và đúng một bản ghi. Nếu DB vẫn giữ CHECK cũ, flow phải thất bại thay vì bị sửa assertion để chấp nhận lỗi.
- Các test kiểu trường, media type, mã lỗi thiếu buổi và thiếu lượt đặt không đổi. Test giả ánh xạ `InvalidSeats` vẫn trả 422. Đừng thay tất cả test chỉ vì chúng cùng nhắc tới số chỗ.
- Test rollback phải vẫn có trạng thái ban đầu đủ chỗ cho lượt thứ hai và ID trùng để lỗi xảy ra tại insert. Không chọn số lượng bị từ chối ở miền trước khi DB được cập nhật.

</details>

## Câu hỏi tự kiểm tra

1. Bốn góc nhìn kiểm thử có loại trừ nhau không? Khi nào một test HTTP vừa kiểm adapter vừa hỗ trợ kiểm hợp đồng?
2. Vì sao đọc lại bằng chính connection đang giữ transaction chưa commit không đủ chứng minh dữ liệu đã được giữ lại?
3. Điều gì xảy ra nếu dùng `isinstance(True, int)` làm điều kiện chấp nhận số chỗ?
4. Vì sao stub tự trả JSON đúng mong đợi chưa phải bằng chứng hợp đồng consumer/provider hoàn chỉnh?
5. Nếu coverage đạt 100% dòng mã nhưng chỉ kiểm kết quả không rỗng, tiêu chí nghiệm thu đã được chứng minh chưa?
6. Một test client trong tiến trình pass cho phép kết luận gì về WSGI server, proxy hoặc ASGI lifespan?

<details>
<summary>Mở đáp án Câu hỏi 1–6</summary>

1. Không loại trừ nhau. Test HTTP với framework thật và service giả kiểm parse/serialize của adapter, đồng thời hỗ trợ kiểm phần provider theo đặc tả giao diện; nó không tự kiểm quy tắc của service thật.
2. Connection đó có thể thấy thay đổi riêng chưa commit. Connection mới quan sát trạng thái đã được giữ lại, nên phù hợp với yêu cầu đọc sau transaction; vẫn không thay thế bằng chứng cho các lỗi hạ tầng ngoài phạm vi đã chọn.
3. Kết quả là `True` vì `bool` là lớp con của `int`. Nếu chỉ dùng điều kiện ấy, JSON `true` có thể bị hiểu là 1; hợp đồng bài này đòi đúng kiểu `int` và miền giá trị 1–4.
4. Stub chỉ mô tả phía được thay thế theo kỳ vọng của người viết test. Còn cần kiểm consumer thật tạo/đọc tương tác và xác minh provider thật đáp ứng các tương tác đó với trạng thái độc lập, gắn với phiên bản liên quan.
5. Chưa. Coverage chỉ cho biết dòng đã đi qua; cần assertion gắn với từng AC, oracle độc lập và các quan sát như giá trị, lỗi, trạng thái không đổi hoặc commit. Kết quả không rỗng vẫn có thể chứa sai ID hay sai số chỗ.
6. Chỉ kết luận trong ranh giới app và thành phần thật đã tham gia test. Nó bỏ qua server/proxy/mạng; với ASGI transport không tự chạy lifespan, cần quản lý startup/shutdown trước khi suy luận về tài nguyên lifecycle.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi AC-01 đến AC-07 có test chính, oracle cụ thể và ghi rõ bằng chứng hỗ trợ hoặc khoảng trống.
- [ ] Các ca 0, 1, 4, 5, đặt hết và vượt số còn lại được phân biệt; không nhầm giới hạn một lượt với giới hạn tồn chỗ.
- [ ] Các đầu vào `True`, số thực, chuỗi, `None` có kết quả từ chối đúng kiểu; không bị ép kiểu ngầm ở adapter.
- [ ] Test lỗi nghiệp vụ kiểm cả lỗi và dữ liệu không đổi khi AC yêu cầu, thay vì chỉ kiểm exception hoặc status.
- [ ] Test commit và rollback đọc snapshot bằng connection mới; ca rollback thực sự gây lỗi sau update và trước commit.
- [ ] Fixture tạo DB tạm riêng cho từng test, dữ liệu có giới hạn; không dùng credentials, DB hay dịch vụ đang phục vụ người dùng.
- [ ] Hợp đồng HTTP kiểm method/path, media type, status, kiểu và ý nghĩa trường, kể cả lỗi body và chính sách trường dư.
- [ ] Test service giả được mô tả đúng phạm vi; không ghi là đã xác minh consumer/provider nếu chưa có bằng chứng hai phía.
- [ ] Luồng tạo rồi đọc dùng service/repository thật và app mới cùng DB; ghi rõ composition root nào đã đi qua.
- [ ] Ma trận ghi revision, môi trường và kết quả chạy thực tế khi có; không biến nội dung mã tham chiếu thành tuyên bố “đã pass”.
- [ ] Phần chưa kiểm như concurrency, migration, đóng gói, server/proxy hoặc lifecycle được ghi rõ theo phạm vi phát hành.

## 12. Kết luận

Một bản đồ kiểm thử tốt đi từ cam kết tới bằng chứng, không đi từ danh sách công cụ tới số lượng test. Đặt các tổ hợp quy tắc ở lõi; dùng adapter thật với tài nguyên thử nghiệm để kiểm chuyển đổi và transaction; công bố rồi xác minh hợp đồng; giữ một số luồng xuyên thành phần quan trọng với dây nối thật.

Với mỗi test, cần nói được: **nó bảo vệ tiêu chí nào, quan sát gì, thay thế thành phần nào và chưa chứng minh điều gì**. Khi bốn câu trả lời đó rõ ràng, bộ test vừa dễ bảo trì hơn, vừa hữu ích hơn khi ứng dụng Python được mở rộng, đóng gói và phát hành.

## Tài liệu tham khảo

- [pytest: How to use fixtures](https://docs.pytest.org/en/stable/how-to/fixtures.html) — Tra cứu việc khai báo fixture, phạm vi sử dụng, dữ liệu độc lập và dọn tài nguyên kiểm thử.
- [pytest: Parametrizing tests](https://docs.pytest.org/en/stable/how-to/parametrize.html) — Tra cứu tham số hóa ca biên, đặt ID ca kiểm thử và lưu ý đối tượng mutable.
- [Python 3.12: sqlite3 transaction control](https://docs.python.org/3.12/library/sqlite3.html#transaction-control) — Đối chiếu `autocommit`, chế độ legacy, `isolation_level` và transaction tường minh của ví dụ.
- [Flask: Testing Flask Applications](https://flask.palletsprojects.com/en/stable/testing/) — Tra cứu test client, app fixture và cách gửi JSON mà không khởi động máy chủ mạng.
- [Pact: How Pact works](https://docs.pact.io/getting_started/how_pact_works) — Phân biệt test consumer với provider mô phỏng và bước xác minh provider thật theo tương tác hợp đồng.
- [HTTPX: ASGI startup and shutdown](https://www.python-httpx.org/advanced/transports/#asgi-startup-and-shutdown) — Tra cứu giới hạn của ASGI transport và trách nhiệm quản lý lifespan trong test.
