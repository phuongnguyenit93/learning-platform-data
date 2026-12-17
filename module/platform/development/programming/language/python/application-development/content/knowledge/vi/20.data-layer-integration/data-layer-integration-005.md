# Kiểm chứng truy vấn của luồng ứng dụng bằng số lần truy vấn, phân trang, tải quan hệ và phát hiện N+1

> **Trọng tâm bài học:** Kiểm chứng một luồng đọc từ truy vấn trang đến DTO bằng cả nội dung trả về, đơn vị phân trang và số lần thực thi SQL. **Nguyên tắc cốt lõi:** Đo trong Session mới, bao trùm bước sử dụng quan hệ và so sánh nhiều kích thước trang; ít truy vấn chỉ có ý nghĩa khi dữ liệu vẫn đúng và lượng dữ liệu tải có giới hạn.

## Mục tiêu học tập

- Phân biệt số lần thực thi SQL, số dòng được tải và độ trễ để chọn đúng assertion.
- Thiết kế fixture và ranh giới đo làm lộ N+1 khi tạo DTO, không bị Session đã làm nóng che khuất.
- Kiểm chứng phân trang trên tập đơn hàng, thứ tự ổn định, đơn rỗng và trang vượt cuối.
- Áp dụng tải quan hệ theo nhóm, `raiseload` và ngân sách có điều kiện cho trang thường hoặc trang có tổng.
- Phân tích một test thất bại để phân biệt lazy loading, autoflush, lỗi join và chi phí ngoài service.

Một màn hình danh sách đơn hàng có thể trả đúng JSON nhưng gửi hàng chục câu SQL cho năm phần tử. Ngược lại, một câu SQL duy nhất có thể lấy quá nhiều dòng, làm sai phân trang hoặc tiêu tốn nhiều bộ nhớ. Vì vậy, kiểm thử lớp dữ liệu cần kiểm tra đồng thời **kết quả nghiệp vụ**, **phạm vi dữ liệu được lấy** và **cách chi phí tăng theo kích thước đầu vào**.

Trong phát triển ứng dụng Python, luồng cần đo thường đi từ lệnh CLI, HTTP handler hoặc tác vụ nền qua service, repository, ORM rồi đến cơ sở dữ liệu. Bài này đặt phép đo quanh service và bước tạo dữ liệu trả về. Cách đặt ranh giới đó dùng được trước khi gắn service vào máy chủ WSGI hoặc ASGI, và vẫn cần được kiểm chứng lại ở luồng HTTP hay tác vụ thực tế sau khi tích hợp.

Ví dụ dùng Python 3.11+, SQLAlchemy dòng 2.0 và pytest, với cơ sở dữ liệu SQLite trong bộ nhớ của từng bài kiểm thử. Các con số bên dưới là **kỳ vọng của mô hình và fixture được nêu**, không phải kết quả benchmark đã chạy hay định mức chung cho mọi ứng dụng. Không cần dữ liệu khách hàng thật, dịch vụ bên ngoài hoặc quyền trên cơ sở dữ liệu sản xuất.

## Đặt hợp đồng trước khi đếm SQL

Giả sử ứng dụng cần liệt kê đơn hàng theo mã giảm dần. Mỗi phần tử trả về gồm:

- Mã đơn hàng và tên khách hàng.
- Số dòng hàng và tổng tiền theo đơn vị nhỏ nhất của tiền tệ, lưu bằng số nguyên.
- Thông tin trang; tổng số đơn chỉ được tính khi người gọi yêu cầu.

Hợp đồng của luồng trong bài là:

| Khía cạnh | Điều cần kiểm chứng |
| --- | --- |
| Dữ liệu | Tên khách, số dòng và tổng tiền đúng; đơn không có dòng vẫn xuất hiện |
| Thứ tự | `Order.id DESC`, là một thứ tự toàn phần vì `id` duy nhất |
| Phân trang | Giới hạn áp dụng trên đơn hàng, không áp dụng trên các dòng sau phép nối |
| Tải quan hệ | Chỉ tải các khách và dòng hàng cần cho trang đang trả về |
| Chi phí | Với trang không rỗng, tối đa 20 đơn trong fixture này: 3 lần thực thi SQL; nếu tính tổng thì 4 |
| Ranh giới | Tạo toàn bộ DTO trong thời gian đo; không phát sinh tải quan hệ khi trả dữ liệu cho adapter |

DTO ở đây là cấu trúc dữ liệu trả về chứa `dict`, `list`, chuỗi và số, không chứa đối tượng ORM còn có thể truy vấn ngầm. Trong ứng dụng nhiều người dùng, hợp đồng còn phải có điều kiện quyền truy cập hoặc tenant. Cùng một điều kiện đó phải áp dụng cho cả truy vấn trang lẫn truy vấn tổng.

Cần phân biệt các đại lượng:

- **Lần thực thi SQL**: số lần mã gửi câu lệnh qua tầng cursor trong ranh giới đo.
- **Dòng và cột được tải**: lượng dữ liệu vận chuyển và dựng thành đối tượng.
- **Thời gian**: bao gồm chờ kết nối, thực thi, truyền dữ liệu, đọc kết quả và xử lý Python, tùy vị trí đo.
- **Số phần tử trả về**: kích thước kết quả nghiệp vụ, không nhất thiết bằng số dòng SQL.

Bài kiểm thử số SQL là hàng rào hồi quy ổn định hơn việc yêu cầu “phải nhanh hơn 10 ms” trên mọi máy CI. Nó không thay thế đo độ trễ, kế hoạch thực thi và dung lượng dữ liệu.

Sơ đồ dưới đây đặt cả truy vấn lẫn tạo DTO trong ranh giới đo; việc kiểm tra đầu vào diễn ra trước mọi SQL nghiệp vụ:

```mermaid
flowchart TD
    A["Nhận page, page_size và with_total"] --> B{"Tham số hợp lệ?"}
    B -->|Không| C["ValueError, không thực thi SQL"]
    B -->|Có| D{"Cần tổng số đơn?"}
    D -->|Có| E["COUNT trên cùng tập đơn được phép đọc"]
    D -->|Không| F["SELECT trang cha theo id giảm dần"]
    E --> F
    F --> G{"Trang có đơn?"}
    G -->|Không| H["Tạo DTO có items rỗng"]
    G -->|Có| I["Tải nhóm khách và dòng hàng của trang"]
    I --> J["Tạo DTO thuần trong vùng đo"]
    H --> K["Đóng Session rồi serialize DTO"]
    J --> K
    K --> L["Đối chiếu nội dung, định danh và ngân sách SQL"]
```

## N+1 xuất hiện sau câu truy vấn danh sách như thế nào?

Xét đoạn mã đọc danh sách rồi truy cập quan hệ trong vòng lặp:

```python
orders = session.scalars(
    select(Order).order_by(Order.id.desc()).limit(page_size)
).all()

items = [order_to_dict(order) for order in orders]
```

Nếu `order_to_dict()` cần `order.customer.name` và duyệt `order.lines`, việc tạo `items` có thể kích hoạt truy vấn mặc dù không có lệnh `select()` nào trong chính hàm chuyển đổi.

Với `n` đơn hàng, mỗi đơn có một khách riêng và các quan hệ đều chưa được nạp:

```text
1 câu lấy trang đơn hàng
+ n câu lấy khách hàng
+ n câu lấy dòng hàng
= 1 + 2n lần thực thi SQL
```

Đây là hai nhánh N+1 trong cùng một luồng. Nếu nhiều đơn cùng khách, identity map của Session có thể làm số câu tải khách ít hơn `n`. Nếu quan hệ đã được đọc từ trước, hiện tượng còn dễ bị che khuất hơn. Vì thế, một kết quả “chỉ có 3 query” trong Session đã được làm nóng chưa chứng minh luồng không có N+1.

Dấu hiệu quan trọng là **cùng một dạng SQL lặp lại với mã khác nhau**, và số lần thực thi tăng gần tuyến tính theo số phần tử được trả về. Không cần mọi trường hợp đều tuân theo đúng công thức `n + 1` mới được xem là vấn đề N+1.

## Sản phẩm mẫu: service trang đơn hàng và bộ kiểm thử đầu-cuối

Các khối mã trong phần này và phần fixture tạo thành ví dụ tối thiểu. Khi thực hành trong dự án thử nghiệm riêng, đặt service sau vào `data_flow.py`. Chưa cần framework web; endpoint, lệnh CLI hoặc worker có thể gọi cùng service này.

**Kịch bản và đầu vào:** một màn hình quản trị cần đọc 12 đơn thử nghiệm, mỗi đơn thuộc một khách riêng; đơn 1 không có dòng, các đơn còn lại có hai dòng tổng tiền 6000. Với `page=2`, `page_size=5`, `with_total=True`, đầu ra phải có các mã `[7, 6, 5, 4, 3]`, tên khách tương ứng, mỗi đơn hai dòng, tổng 6000 và `total=12`. Ngân sách là 4 lần thực thi SQL. Phần fixture và các test bên dưới hoàn thiện hai file của sản phẩm mẫu, không cần kết nối hệ thống bên ngoài.

**Các quyết định thiết kế:**

1. Giới hạn tập đơn trước, rồi tải hai quan hệ theo nhóm. Cách này giữ đúng năm đơn trên trang, thay vì giới hạn năm dòng join và vô tình mất đơn.
2. Tạo DTO trong service, có `raiseload("*")` chặn quan hệ ngoài kế hoạch. Nhờ đó adapter không giữ ORM entity có thể truy vấn ngầm sau vùng đo.
3. Dùng Engine riêng cho từng test, Session mới cho mỗi lần đọc và tháo listener trong `finally`. Nhờ vậy seed, identity map và truy vấn của test khác không làm sai ngân sách.
4. Kiểm tra tham số trước cả truy vấn tổng. Đầu vào không hợp lệ không được tiêu tốn SQL chỉ vì `with_total=True`.

**Nhánh biên:** trang 4 với kích thước 5 phải rỗng, không tải quan hệ; nếu vẫn yêu cầu tổng thì trả `total=12` và dùng 2 lần thực thi. Đơn 1 phải có `line_count=0`, `amount_cents=0`; đầu vào `page=0` phải báo `ValueError` trước khi chạm cơ sở dữ liệu.

```python
# data_flow.py
from __future__ import annotations

from sqlalchemy import ForeignKey, String, func, select
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    Session,
    mapped_column,
    raiseload,
    relationship,
    selectinload,
)


class Base(DeclarativeBase):
    pass


class Customer(Base):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"))

    customer: Mapped[Customer] = relationship()
    lines: Mapped[list[OrderLine]] = relationship()


class OrderLine(Base):
    __tablename__ = "order_lines"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"))
    quantity: Mapped[int]
    unit_price_cents: Mapped[int]


def order_to_dict(order: Order) -> dict:
    return {
        "id": order.id,
        "customer": order.customer.name,
        "line_count": len(order.lines),
        "amount_cents": sum(
            line.quantity * line.unit_price_cents
            for line in order.lines
        ),
    }


def validate_page(page: int, page_size: int) -> None:
    if page < 1:
        raise ValueError("page phải từ 1 trở lên")
    if not 1 <= page_size <= 20:
        raise ValueError("page_size phải trong khoảng 1..20")


def list_order_page(
    session: Session,
    *,
    page: int = 1,
    page_size: int = 5,
    with_total: bool = False,
) -> dict:
    validate_page(page, page_size)

    total = None
    if with_total:
        total = session.scalar(select(func.count()).select_from(Order))

    statement = (
        select(Order)
        .options(
            selectinload(Order.customer),
            selectinload(Order.lines),
            raiseload("*"),
        )
        .order_by(Order.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    orders = session.scalars(statement).all()
    return {
        "items": [order_to_dict(order) for order in orders],
        "page": page,
        "page_size": page_size,
        "total": total,
    }
```

`Mapped[list[OrderLine]]` dùng tham chiếu kiểu trì hoãn nhờ `from __future__ import annotations`. Các quan hệ một chiều đủ cho luồng đọc này. Ví dụ không triển khai nghiệp vụ tạo đơn, giảm tồn kho hay kiểm tra thanh toán.

Hai lựa chọn tải có vai trò riêng:

- `selectinload()` gom việc tải quan hệ cho nhóm đối tượng cha thay vì tải từng đối tượng trong vòng lặp. Đây là cơ chế eager loading theo nhóm được SQLAlchemy cung cấp. [Tài liệu về làm việc với các đối tượng liên quan](https://docs.sqlalchemy.org/en/20/tutorial/orm_related_objects.html) mô tả cách nó giải quyết nhánh N+1 thường gặp ở collection.
- `raiseload("*")` làm truy cập vào quan hệ chưa khai báo tải phát sinh lỗi thay vì âm thầm chạy lazy load. Nó bảo vệ đường đọc, không ngăn mọi loại SQL, không áp dụng cho các cột bị trì hoãn theo cùng cách và không phải hàng rào cho truy vấn nội bộ cần thiết lúc flush. Xem [quy tắc raise loading](https://docs.sqlalchemy.org/en/20/orm/queryguide/relationships.html#preventing-unwanted-lazy-loads-using-raiseload).

Với một trang có dữ liệu trong fixture nhỏ, kế hoạch mong đợi là:

```text
SELECT trang từ orders, ORDER BY id DESC, LIMIT và OFFSET
SELECT các customers có id thuộc tập customer_id của trang
SELECT các order_lines có order_id thuộc tập id của trang
```

Thứ tự giữa hai câu tải quan hệ không phải hợp đồng của bài kiểm thử. Tổng cộng là 3 lần thực thi SQL, không phụ thuộc trang có 1, 5 hay 10 đơn trong fixture. Nếu trang không có đơn, không cần hai câu tải quan hệ. Nếu yêu cầu `total`, câu `COUNT(*)` cộng thêm 1 lần thực thi.

Đây không phải cam kết `selectinload()` luôn dùng đúng một câu cho mọi kích thước. Khi tập khóa lớn, ORM có thể chia tải thành nhiều nhóm. Ngân sách 3 câu ở đây gắn với giới hạn trang nhỏ, hai quan hệ trực tiếp và mô hình khóa đơn. Khi đổi cấu trúc hoặc phiên bản phụ thuộc, cần đọc SQL và điều chỉnh hợp đồng có chủ đích.

## Đặt bộ đếm đúng ranh giới

Một mock cho `repository.list()` chỉ chứng minh phương thức đó được gọi một lần. Nó không nhìn thấy câu SQL do serializer hay ORM phát sinh sau đó. Bộ đếm nên bám vào tầng thực thi SQL và bao trùm cả bước tạo DTO.

Hook `before_cursor_execute` nhận câu SQL sắp được đưa xuống cursor; SQLAlchemy hỗ trợ gắn hook trên Engine hoặc Connection. Ví dụ này gắn trên Engine riêng của mỗi test và tháo listener trong `finally`. Cách dùng sự kiện được mô tả tại [Core Events](https://docs.sqlalchemy.org/en/20/core/events.html#sqlalchemy.events.ConnectionEvents.before_cursor_execute).

Đặt các đoạn sau vào cùng file `test_data_flow.py`:

```python
# test_data_flow.py
from contextlib import contextmanager
import json

import pytest
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session

from data_flow import (
    Base,
    Customer,
    Order,
    OrderLine,
    list_order_page,
    order_to_dict,
)

```

Khai báo tiếp bộ đếm trong cùng file:

```python
@contextmanager
def capture_sql(engine):
    statements = []

    def before_cursor_execute(
        conn, cursor, statement, parameters, context, executemany
    ):
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", before_cursor_execute)
    try:
        yield statements
    finally:
        event.remove(engine, "before_cursor_execute", before_cursor_execute)
```

Bộ đếm không phân loại câu lệnh bằng `statement.startswith("SELECT")`. Cách lọc như vậy dễ bỏ qua câu có comment hoặc bắt đầu bằng `WITH`. Thay vào đó, hợp đồng luồng này là chỉ đọc và phép đo đếm mọi lần cursor thực thi trong vùng được chọn. Nếu thấy `INSERT` hay `UPDATE`, cần tìm hiểu chứ không bỏ qua để test xanh.

Bộ đếm có các giới hạn cần hiểu:

- Nó đếm lần thực thi qua hook này, không đếm chính xác mọi gói tin mạng, lượt fetch hay công việc bên trong trigger.
- Một lần `executemany` không có nghĩa chỉ một dòng dữ liệu. Ví dụ không dùng `executemany` trong luồng đọc được đo.
- `BEGIN`, `COMMIT`, `ROLLBACK` có thể được driver thực hiện theo cơ chế khác; bài này không đặt ngân sách cho vòng đời transaction.
- Listener gắn trên Engine nhìn thấy cả truy vấn khác dùng Engine đó. Vì vậy không dùng Engine dùng chung với tác vụ nền hoặc test chạy đồng thời rồi quy mọi SQL về một request.
- Không lưu `parameters`. Fixture là dữ liệu giả; trên hệ thống thật, SQL nguyên văn vẫn có thể chứa dữ liệu nhạy cảm nếu mã nhúng literal. Chỉ bật log có kiểm soát và che dữ liệu khi cần.

Để tránh bỏ sót hook ở Connection đã được tạo trước khi gắn listener, các test bên dưới gắn listener **trước khi Session dùng kết nối**. Mỗi lần đo dùng một Session mới, không tái sử dụng Session vừa seed dữ liệu.

## Fixture nhỏ nhưng có khả năng vạch ra lỗi

Fixture có 12 đơn, mã từ 1 đến 12, mỗi đơn thuộc một khách riêng. Đơn 1 không có dòng hàng; mỗi đơn còn lại có hai dòng, tổng cộng `1 × 1000 + 2 × 2500 = 6000` đơn vị tiền nhỏ nhất. Chủ ý dùng khách riêng là làm lộ cả hai nhánh tải ngầm, thay vì để identity map che bớt chúng.

```python
@pytest.fixture
def engine():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        for order_id in range(1, 13):
            customer = Customer(
                id=order_id,
                name=f"Khách {order_id:02d}",
            )
            lines = []
            if order_id != 1:
                lines = [
                    OrderLine(quantity=1, unit_price_cents=1000),
                    OrderLine(quantity=2, unit_price_cents=2500),
                ]
            session.add(
                Order(id=order_id, customer=customer, lines=lines)
            )
        session.commit()

    try:
        yield engine
    finally:
        engine.dispose()
```

Tạo bảng, seed và commit đều nằm **ngoài vùng đếm**. Nếu đếm cả chuẩn bị fixture, thay đổi cách insert có thể làm test ngân sách đọc thất bại dù luồng đọc không đổi. Ngược lại, nếu request thật có xác thực bằng SQL, test toàn request cần tính cả phần đó hoặc tách riêng các ngân sách có tên rõ ràng.

SQLite trong bộ nhớ phù hợp cho ví dụ đồng bộ này. Nó không chứng minh hành vi phân quyền, transaction, kiểu dữ liệu hay kế hoạch thực thi của PostgreSQL hoặc MySQL giống hệt. Các test tích hợp quan trọng cần có một lớp chạy trên đúng hệ quản trị mục tiêu với dữ liệu thử nghiệm riêng.

## Chứng minh N+1 trước, khóa ngân sách sau

Định nghĩa bản chậm ngay trong file test để quan sát lỗi. Không dùng bản này trong luồng ứng dụng:

```python
def naive_page(session: Session, page_size: int) -> list[dict]:
    orders = session.scalars(
        select(Order)
        .order_by(Order.id.desc())
        .limit(page_size)
    ).all()
    return [order_to_dict(order) for order in orders]


@pytest.mark.parametrize("size", [1, 5, 10])
def test_fixture_exposes_n_plus_one(engine, size):
    with capture_sql(engine) as sql:
        with Session(engine) as session:
            items = naive_page(session, size)

    assert len(items) == size
    assert len(sql) == 1 + 2 * size, "\n\n".join(sql)
```

Test trên là phép chứng minh fixture làm lộ lỗi, không phải chấp nhận ngân sách `1 + 2n` cho hệ thống thật. Khi phát triển tính năng, regression test phải nhắm tới service đã sửa:

```python
@pytest.mark.parametrize("size", [1, 5, 10])
def test_page_has_bounded_query_count(engine, size):
    with capture_sql(engine) as sql:
        with Session(engine) as session:
            payload = list_order_page(session, page_size=size)

    assert len(payload["items"]) == size
    assert payload["items"][0] == {
        "id": 12,
        "customer": "Khách 12",
        "line_count": 2,
        "amount_cents": 6000,
    }
    assert payload["total"] is None
    assert len(sql) == 3, "\n\n".join(sql)
```

Kỳ vọng của hai cách đọc:

| Số đơn trong trang | Bản lazy của fixture | Service tải theo nhóm |
| ---: | ---: | ---: |
| 1 | 3 | 3 |
| 5 | 11 | 3 |
| 10 | 21 | 3 |

Chỉ thử một đơn sẽ không phân biệt được hai chiến lược. Thử nhiều kích thước đầu vào giúp kiểm chứng hình dạng tăng trưởng, không chỉ một con số tại một điểm.

Ngân sách bằng tuyệt đối phù hợp cho fixture nhỏ và một chiến lược truy vấn đã định. Ở test toàn request có nhiều nhánh hợp lệ, có thể dùng cận trên kèm mô tả các khoản chi. Tránh tăng cận trên chỉ để xóa lỗi đỏ; trước hết xác định câu SQL mới có cần thiết không.

## Phân trang phải đúng dữ liệu trước khi đúng số query

Hai yêu cầu thường bị bỏ sót là thứ tự ổn định và đơn vị phân trang. Với ví dụ này, `id DESC` duy nhất nên đủ làm thứ tự. Nếu sắp xếp bằng `created_at DESC`, cần thêm khóa phân định như `id DESC` để các đơn cùng thời điểm có thứ tự xác định.

Test sau kiểm tra cả ba trang trên tập dữ liệu không thay đổi:

```python
def test_pages_preserve_order_and_every_order(engine):
    pages = []
    for page_number in (1, 2, 3):
        with Session(engine) as session:
            pages.append(
                list_order_page(
                    session,
                    page=page_number,
                    page_size=5,
                )
            )

    ids_by_page = [
        [item["id"] for item in page["items"]]
        for page in pages
    ]
    assert ids_by_page == [
        [12, 11, 10, 9, 8],
        [7, 6, 5, 4, 3],
        [2, 1],
    ]
    flattened = [order_id for ids in ids_by_page for order_id in ids]
    assert len(flattened) == len(set(flattened)) == 12
    assert pages[-1]["items"][-1] == {
        "id": 1,
        "customer": "Khách 01",
        "line_count": 0,
        "amount_cents": 0,
    }


def test_optional_total_is_a_separate_cost(engine):
    with capture_sql(engine) as sql:
        with Session(engine) as session:
            payload = list_order_page(
                session,
                page=2,
                page_size=5,
                with_total=True,
            )
    assert payload["total"] == 12
    assert [item["id"] for item in payload["items"]] == [7, 6, 5, 4, 3]
    assert len(sql) == 4, "\n\n".join(sql)


def test_empty_page_does_not_load_relationships(engine):
    with capture_sql(engine) as sql:
        with Session(engine) as session:
            payload = list_order_page(session, page=4, page_size=5)
    assert payload["items"] == []
    assert len(sql) == 1, "\n\n".join(sql)


@pytest.mark.parametrize("page,size", [(0, 5), (1, 0), (1, 21)])
def test_invalid_page_does_not_touch_database(engine, page, size):
    with capture_sql(engine) as sql:
        with Session(engine) as session:
            with pytest.raises(ValueError):
                list_order_page(session, page=page, page_size=size)
    assert sql == []
```

Các hàm ở trên nhận `int` đã được adapter kiểm tra kiểu. Với HTTP, cần thêm test cho chuỗi sai định dạng, số quá lớn, số âm và cách ánh xạ `ValueError` thành lỗi đầu vào. Không nên để đầu vào `page_size` không giới hạn làm vô hiệu ngân sách của service.

### Bẫy giới hạn sau phép nối một-nhiều

Đoạn sau giới hạn **dòng kết quả sau join**, không đảm bảo có năm đơn khác nhau:

```python
statement = (
    select(Order)
    .join(Order.lines)
    .order_by(Order.id.desc())
    .limit(5)
)
orders = session.scalars(statement).unique().all()
```

Trong fixture, mỗi đơn mới nhất có hai dòng. Năm dòng join đầu tiên thuộc các đơn 12, 11 và 10, nên sau `unique()` chỉ còn ba đơn. Phép inner join còn loại đơn 1 vốn không có dòng hàng. Khử trùng đối tượng sau khi lấy dữ liệu không khôi phục được các đơn đã bị giới hạn mất.

Nếu join dùng để lọc “đơn có một dòng thỏa điều kiện”, có thể dùng biểu thức `EXISTS`, chẳng hạn `Order.lines.any(OrderLine.quantity >= 2)`, rồi phân trang trên `Order`. Nếu cần join hoặc aggregate phức tạp, trước hết chọn tập khóa đơn đúng thứ tự và giới hạn, sau đó tải chi tiết cho tập khóa đó; nhớ khôi phục thứ tự vì điều kiện `IN` không tự bảo đảm thứ tự trả về.

Không đánh đồng join thủ công này với `joinedload()` của ORM. Loader có quy tắc riêng để bảo toàn tập đối tượng cha khi kết hợp với giới hạn. Cần kiểm tra SQL sinh ra thay vì suy luận chỉ từ việc thấy từ khóa `JOIN`.

### Khi nào cân nhắc cursor thay cho offset?

Offset có giao diện đơn giản, phù hợp khi cần nhảy đến trang cụ thể. Nhưng một câu SQL với offset sâu vẫn có thể phải xử lý nhiều dữ liệu. Số query không đổi không đồng nghĩa chi phí không đổi.

Với thứ tự `id DESC`, cursor có thể dùng điều kiện `id < after_id`. Thêm hàm sau vào ví dụ `data_flow.py` nếu muốn thực hành cách này:

```python
def list_order_cursor(
    session: Session,
    *,
    after_id: int | None = None,
    page_size: int = 5,
) -> dict:
    validate_page(1, page_size)
    if after_id is not None and after_id < 1:
        raise ValueError("after_id phải là mã dương")

    statement = select(Order).options(
        selectinload(Order.customer),
        selectinload(Order.lines),
        raiseload("*"),
    )
    if after_id is not None:
        statement = statement.where(Order.id < after_id)

    orders = session.scalars(
        statement.order_by(Order.id.desc()).limit(page_size + 1)
    ).all()
    has_more = len(orders) > page_size
    visible = orders[:page_size]
    return {
        "items": [order_to_dict(order) for order in visible],
        "has_more": has_more,
        "next_cursor": visible[-1].id if has_more else None,
    }
```

Hàm lấy dư một đơn để xác định còn trang sau, không chạy `COUNT(*)`. Nó cũng tải quan hệ cho đơn dư đó, một khoản tải có giới hạn cần ghi rõ, thay vì tuyên bố chỉ lấy đúng chi tiết của các đơn được hiển thị.

Một bài test cursor nên lặp đến khi `next_cursor` là `None`, xác nhận dãy mã đúng `list(range(12, 0, -1))`, không trùng, và trang cuối có `has_more=False`. Mỗi trang cần được gọi bằng Session mới. Với thứ tự nhiều cột như `(created_at, id)`, cursor phải mang đủ cả hai giá trị và điều kiện so sánh phải khớp chiều sắp xếp; chỉ mang `id` sẽ không còn đúng.

Trên dữ liệu đang thay đổi, offset có thể lặp hoặc bỏ qua phần tử: sau khi đọc `[12, 11, 10, 9, 8]`, chèn đơn 13 ở đầu rồi đọc trang 2 bằng offset có thể gặp lại đơn 8. Cursor theo khóa bất biến giúp tránh kiểu xê dịch này, nhưng không tự tạo ảnh chụp nhất quán qua nhiều request. Quy tắc hiển thị thay đổi đồng thời và mức cô lập transaction phải được xác định theo nghiệp vụ. Tương tự, `COUNT(*)` và truy vấn trang không mặc nhiên cùng nhìn một snapshot chỉ vì nằm trong một hàm.

## Chọn cách tải quan hệ theo dữ liệu cần trả

Không có chiến lược duy nhất phù hợp mọi endpoint:

| Nhu cầu | Lựa chọn đáng thử | Điều phải kiểm tra thêm |
| --- | --- | --- |
| Danh sách có collection vừa phải | Tải theo nhóm cho collection | Số nhóm SQL, số dòng con thực tế |
| Mỗi đơn cần một khách | `joinedload(Order.customer)` hoặc tải theo nhóm | Cột khách có rộng không, quan hệ có được phép thiếu không |
| Chỉ cần số dòng và tổng tiền | Truy vấn aggregate hoặc projection | Đơn rỗng, giá trị `NULL`, số học và bộ lọc |
| Trang chi tiết một đơn | Tải rõ những quan hệ màn hình cần | Quan hệ lồng nhau có kích hoạt truy vấn khác không |
| Xuất dữ liệu lớn trong tác vụ nền | Đọc và xử lý theo lô có giới hạn | Bộ nhớ, số lô, tải quan hệ trong từng lô, khả năng chạy lại |

Ví dụ có thể thay riêng `selectinload(Order.customer)` bằng `joinedload(Order.customer)` và giữ tải theo nhóm cho `Order.lines`. Nếu không có thay đổi nào khác, fixture không rỗng sẽ cần 2 lần thực thi SQL thay vì 3. Phải thêm import tương ứng và sửa test có giải thích, không đổi ngân sách cho tất cả luồng một cách máy móc.

Nếu dùng `joinedload()` cho collection, SQLAlchemy 2.0 yêu cầu gọi `unique()` khi đọc kết quả ORM để khử lặp đối tượng cha. Đây là yêu cầu của loader, không phải cách sửa phân trang sai ở join thủ công. Xem [joined eager loading](https://docs.sqlalchemy.org/en/20/orm/queryguide/relationships.html#joined-eager-loading).

Giảm số query cũng có thể làm tăng dữ liệu: một đơn có rất nhiều dòng, hoặc hai collection cùng được join, có thể làm tập dòng phình lớn. Nếu DTO chỉ cần tổng, việc nạp toàn bộ `OrderLine` như ví dụ giảng dạy chưa chắc là lựa chọn tốt khi triển khai. Khi đổi sang aggregate, cần giữ test nghiệp vụ cho đơn rỗng và test phân trang; không chỉ giữ một assertion số query.

## Khóa cả bước chuyển đổi và ranh giới request

Một lỗi phổ biến là dừng đo ngay sau `session.scalars()`, trước `.all()` hoặc trước khi duyệt quan hệ. Một lỗi khác là repository trả ORM entity cho template, rồi template mới truy cập thuộc tính. Bộ đếm phải bao phủ phần thực sự sử dụng dữ liệu.

Với service trả DTO, có thể xác nhận dữ liệu vẫn dùng được sau khi Session đã đóng:

```python
def test_response_is_plain_data_after_session_close(engine):
    with capture_sql(engine) as sql:
        with Session(engine) as session:
            payload = list_order_page(session, page_size=5)
        encoded = json.dumps(payload, ensure_ascii=False)

    assert '"id": 12' in encoded
    assert len(sql) == 3, "\n\n".join(sql)
```

Test không cố tạo SQL khi Session đã đóng. Nó kiểm tra service đã tạo dữ liệu thuần và serialization không phụ thuộc ORM. Nếu bỏ eager load trong service hiện tại nhưng vẫn giữ `raiseload("*")`, hàm chuyển đổi sẽ lỗi ngay ở chỗ truy cập quan hệ, giúp nhận ra hợp đồng tải đã bị phá.

Ở tầng tích hợp:

- Với HTTP đồng bộ, đặt phép đo quanh cả request và bước tạo nội dung response. Xác định middleware nào cũng truy vấn để không lẫn chi phí xác thực với chi phí danh sách.
- Với response streaming hoặc CLI trả iterator, cần tiêu thụ iterator trong vùng đo; gọi hàm tạo iterator chưa chắc đã đọc dữ liệu.
- Với ASGI dùng `AsyncSession`, không sao chép nguyên test đồng bộ này. Cần fixture async, driver phù hợp và phạm vi đo theo request; với SQLAlchemy async, hệ thống event có thể được gắn qua đối tượng sync tương ứng. Việc chuyển mô hình thực thi không loại bỏ nhu cầu kiểm tra truy vấn do truy cập dữ liệu ngầm. [Tài liệu event với asyncio](https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html#using-events-with-the-asyncio-extension) giải thích vị trí gắn listener.
- Với tác vụ nền chạy theo lô, ngân sách thường có dạng `chi phí mở đầu + số lô × chi phí mỗi lô`, không nhất thiết là hằng số cho toàn bộ công việc. Tránh diễn giải số query tăng do thêm lô hợp lệ thành N+1 theo từng bản ghi.

### Hoàn tất sản phẩm mẫu

Ghép các khối khai báo, bộ đếm, fixture và test vào `test_data_flow.py` đúng thứ tự đã trình bày; phần service và hàm cursor nằm trong `data_flow.py`. Bổ sung test sau để kiểm chứng một đầu ra hoàn chỉnh có cả đơn không có dòng hàng và truy vấn tổng:

```python
def test_complete_payload_on_last_page(engine):
    with capture_sql(engine) as sql:
        with Session(engine) as session:
            payload = list_order_page(
                session, page=3, page_size=5, with_total=True
            )
        encoded = json.dumps(payload, ensure_ascii=False)

    assert payload == {
        "items": [
            {"id": 2, "customer": "Khách 02", "line_count": 2,
             "amount_cents": 6000},
            {"id": 1, "customer": "Khách 01", "line_count": 0,
             "amount_cents": 0},
        ],
        "page": 3,
        "page_size": 5,
        "total": 12,
    }
    assert json.loads(encoded) == payload
    assert len(sql) == 4, "\n\n".join(sql)
```

Trong môi trường ảo của dự án thử nghiệm có SQLAlchemy 2.0 và pytest, chạy từ thư mục chứa hai file:

```bash
python -m pytest -q test_data_flow.py
```

Điều kiện nghiệm thu là tất cả test qua, bao gồm test chủ động chứng minh bản `naive_page()` có N+1, test service giữ ngân sách và test phân trang không mất đơn. Đây là lệnh để người học kiểm chứng, không phải báo cáo một lần chạy đã thực hiện. Khi đổi sang driver hay hệ quản trị mục tiêu, cần chạy lại và đánh giá cả SQL lẫn các giả định của fixture.

## Lỗi thường gặp và cách sửa

Khi số câu tăng từ 3 lên 13, giữ nguyên assertion và xem các câu đã thu được. Phân nhóm theo cấu trúc câu lệnh, không in tham số thật ra log công khai.

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Một dạng truy vấn quan hệ lặp theo từng mã khi tạo DTO | Lazy load trong vòng lặp hoặc serializer làm số lần thực thi tăng theo số đơn | Khai báo `selectinload(Order.lines)` và loader cho khách trước vòng lặp; giữ `raiseload("*")`, hoặc chuyển sang projection / aggregate khi DTO chỉ cần tổng |
| Query tăng ngay cả trước khi đọc danh sách | Session có thay đổi đang chờ nên autoflush ghi dữ liệu trước truy vấn; ngân sách đọc bị lẫn chi phí ghi | Dùng Session mới sau seed cho test đọc; với luồng ghi thật, tính đúng flush cần thiết thay vì che bằng `no_autoflush` |
| Service đúng 3 câu nhưng endpoint nhiều hơn | Middleware, validation, template hoặc serializer tiếp tục truy vấn ngoài phạm vi đo cũ | Đo toàn request đến khi tạo xong response; tiêu thụ iterator nếu có và tách chi phí xác thực khỏi ngân sách danh sách bằng tên rõ ràng |
| Chỉ test đầu thất bại, test sau xanh | Dùng chung Session hoặc cache làm quan hệ đã được nạp, che nhánh N+1 ở các lượt sau | Tạo Session mới mỗi lần đo, tách fixture và reset cache có kiểm soát; so sánh cả trang 1, 5 và 10 đơn |
| Số query nhỏ nhưng trang ít phần tử hoặc thiếu đơn rỗng | `LIMIT` trên dòng join làm mất cha, còn inner join loại cha không có con; `unique()` không khôi phục được chúng | Phân trang trực tiếp trên `Order`, dùng `EXISTS` khi lọc theo con; assert dãy mã và đơn 1 có tổng 0 thay vì chỉ đếm SQL |
| Đúng dữ liệu, đúng số query nhưng vẫn chậm | Dòng tải quá lớn, thiếu index, offset sâu, chờ khóa hoặc kết nối không làm số câu tăng nhưng vẫn tăng chi phí | Đo số dòng, độ trễ và kế hoạch trên hệ quản trị mục tiêu; cân nhắc aggregate, index hoặc cursor sau khi xác định nguyên nhân |

Không dùng `no_autoflush` để che thao tác ghi thực sự thuộc luồng, và không bật eager loading cho mọi quan hệ toàn ứng dụng chỉ để một test đạt ngân sách. Kế hoạch tải nên phản ánh dữ liệu của từng trường hợp sử dụng.

Sau khi xác định và sửa nguyên nhân, đọc lại chênh lệch SQL, chạy cả test nội dung lẫn test ngân sách, rồi ghi lý do nếu ngân sách phải thay đổi. Với truy vấn chậm, kiểm tra kế hoạch trên dữ liệu thử nghiệm có phân bố gần thực tế; thêm index không nhất thiết làm thay đổi số query nên bộ đếm không xác nhận được tác dụng của index.

## Bài thực hành

Các bài độc lập dưới đây dùng fixture cục bộ 12 đơn đã mô tả, trừ thay đổi được nêu rõ ở bài 3. Thực hiện trong bản thử nghiệm riêng, không đưa hook thử nghiệm vào hệ thống sản xuất.

1. **Trang rỗng có tổng:** giữ nguyên service; gọi `page=4`, `page_size=5`, `with_total=True`. Viết một test assert toàn bộ payload và số SQL. Giải thích vì sao ngân sách khác trang không rỗng.
2. **Phát hiện quan hệ bị bỏ quên:** trong bản sao riêng của service, chỉ bỏ `selectinload(Order.lines)`, giữ loader khách và `raiseload("*")`. Gọi trang đầu kích thước 5 trong Session mới. Viết test xác định loại lỗi và quan hệ bị chặn, rồi nêu assertion nghiệp vụ cần giữ sau khi khôi phục loader. Không đổi ngân sách để làm test xanh.
3. **Identity map và khách dùng chung:** tạo fixture riêng vẫn có các đơn 1–12 và các dòng như cũ nhưng chỉ có một `Customer(id=1, name="Khách chung")`; mọi đơn tham chiếu khách này. Với mỗi kích thước `1, 5, 10`, dùng Session mới để so sánh `naive_page()` và `list_order_page()`. Đầu ra cần bảng dự đoán số SQL, test xác nhận và tên khách trả về đúng. Không thay fixture gốc vì các test gốc vẫn cần tên khách riêng.
4. **Cursor và đầu vào lỗi:** dùng `list_order_cursor()` trên fixture gốc, kích thước 5, bắt đầu không có cursor. Viết test duyệt toàn bộ, kiểm tra dãy mã, không trùng, các `next_cursor`, `has_more` và ngân sách mỗi trang. Viết thêm test cho `after_id=0`, `page_size=0`, `page_size=21`, xác nhận lỗi xảy ra trước SQL.
5. **DTO chỉ lấy dữ liệu cần thiết:** viết `list_order_page_aggregate()` nhận cùng tham số và trả cùng cấu trúc với `list_order_page()`, nhưng tính số dòng và tổng tiền bằng aggregate, không dựng collection `Order.lines`. Kiểm tra trang 3 và trang 4 với `page_size=5`, `with_total=True`; đầu ra phải giữ đơn 1 tổng 0, `total=12`, trang 4 rỗng. Nêu ngân sách mới và lý do không bị nhân số đơn bởi join.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.** Trang rỗng không có khóa cha để tải khách và dòng hàng, nên chỉ có một câu tổng và một câu trang:

```python
def test_empty_page_with_total(engine):
    with capture_sql(engine) as sql:
        with Session(engine) as session:
            payload = list_order_page(
                session, page=4, page_size=5, with_total=True
            )
    assert payload == {
        "items": [], "page": 4, "page_size": 5, "total": 12
    }
    assert len(sql) == 2, "\n\n".join(sql)
```

**Bài 2.** `order_to_dict()` truy cập `len(order.lines)` nên phát sinh `sqlalchemy.exc.InvalidRequestError` do `raiseload` khi thiếu loader của `Order.lines`. Trong bản service đã sửa như đề, có thể kiểm tra như sau:

```python
from sqlalchemy.exc import InvalidRequestError


def test_missing_lines_loader_is_rejected(engine):
    with capture_sql(engine):
        with Session(engine) as session:
            with pytest.raises(InvalidRequestError, match=r"Order\.lines"):
                list_order_page(session, page_size=5)
```

Không diễn giải việc chưa vượt số câu là thành công: hàm không tạo xong DTO. Khôi phục loader rồi chạy lại test ngân sách 3 câu cùng các assertion `line_count=2`, `amount_cents=6000` cho đơn 12 và `line_count=0`, `amount_cents=0` cho đơn 1. Test cố tình bỏ loader phải được tách khỏi bộ test service bình thường.

**Bài 3.** Bản lazy có `1 + 1 + n` câu: một câu trang, một câu khách dùng chung và `n` câu collection. Identity map chỉ giảm nhánh khách vì danh sách các đơn vẫn giữ tham chiếu đến cùng khách; nó không gộp các collection khác nhau.

| Kích thước | Lazy với khách chung | Tải theo nhóm |
| ---: | ---: | ---: |
| 1 | 3 | 3 |
| 5 | 7 | 3 |
| 10 | 12 | 3 |

Trong fixture riêng tên `shared_customer_engine`, tạo khách một lần trước vòng lặp seed, rồi gán `customer=customer` cho từng đơn. Hai luồng phải được đo riêng với Session mới:

```python
@pytest.mark.parametrize("size", [1, 5, 10])
def test_shared_customer_counts(shared_customer_engine, size):
    with capture_sql(shared_customer_engine) as lazy_sql:
        with Session(shared_customer_engine) as session:
            lazy_items = naive_page(session, size)
    with capture_sql(shared_customer_engine) as eager_sql:
        with Session(shared_customer_engine) as session:
            eager_items = list_order_page(session, page_size=size)["items"]

    assert len(lazy_items) == len(eager_items) == size
    assert lazy_items == eager_items
    assert all(item["customer"] == "Khách chung" for item in eager_items)
    assert len(lazy_sql) == size + 2
    assert len(eager_sql) == 3
```

**Bài 4.** Thêm `list_order_cursor` vào import từ `data_flow`. Ba trang lần lượt có mã `[12, 11, 10, 9, 8]`, `[7, 6, 5, 4, 3]`, `[2, 1]`; cursor là 8, 3, `None`. Hai trang đầu nạp cả quan hệ cho đơn dư để xác định `has_more`; mỗi trang vẫn 3 câu trong fixture này. Test giới hạn số vòng cũng tránh một lỗi cursor gây lặp vô hạn:

```python
def test_cursor_visits_all_orders(engine):
    pages, cursors, flags = [], [], []
    after_id = None
    for _ in range(4):
        with capture_sql(engine) as sql:
            with Session(engine) as session:
                payload = list_order_cursor(
                    session, after_id=after_id, page_size=5
                )
        pages.append([item["id"] for item in payload["items"]])
        cursors.append(payload["next_cursor"])
        flags.append(payload["has_more"])
        assert len(sql) == 3, "\n\n".join(sql)
        after_id = payload["next_cursor"]
        if after_id is None:
            break

    flattened = [order_id for page_ids in pages for order_id in page_ids]
    assert pages == [[12, 11, 10, 9, 8], [7, 6, 5, 4, 3], [2, 1]]
    assert flattened == list(range(12, 0, -1))
    assert len(flattened) == len(set(flattened)) == 12
    assert cursors == [8, 3, None]
    assert flags == [True, True, False]


@pytest.mark.parametrize("kwargs", [
    {"after_id": 0}, {"page_size": 0}, {"page_size": 21}
])
def test_invalid_cursor_input_has_no_sql(engine, kwargs):
    with capture_sql(engine) as sql:
        with Session(engine) as session:
            with pytest.raises(ValueError):
                list_order_cursor(session, **kwargs)
    assert sql == []
```

**Bài 5.** Gom các dòng thành một hàng tổng hợp cho mỗi `order_id`, rồi outer join với `Order` để không loại đơn rỗng. `coalesce` biến giá trị thiếu thành 0; truy vấn tổng chỉ đếm bảng cha. Hàm sau đặt cùng file `data_flow.py` và dùng các import sẵn có:

```python
def list_order_page_aggregate(
    session: Session,
    *,
    page: int = 1,
    page_size: int = 5,
    with_total: bool = False,
) -> dict:
    validate_page(page, page_size)
    line_totals = (
        select(
            OrderLine.order_id,
            func.count(OrderLine.id).label("line_count"),
            func.sum(
                OrderLine.quantity * OrderLine.unit_price_cents
            ).label("amount_cents"),
        )
        .group_by(OrderLine.order_id)
        .subquery()
    )
    total = (
        session.scalar(select(func.count()).select_from(Order))
        if with_total else None
    )
    statement = (
        select(
            Order.id.label("id"),
            Customer.name.label("customer"),
            func.coalesce(line_totals.c.line_count, 0).label("line_count"),
            func.coalesce(line_totals.c.amount_cents, 0).label("amount_cents"),
        )
        .select_from(Order)
        .join(Order.customer)
        .outerjoin(line_totals, line_totals.c.order_id == Order.id)
        .order_by(Order.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return {
        "items": [dict(row) for row in session.execute(statement).mappings()],
        "page": page,
        "page_size": page_size,
        "total": total,
    }
```

Với `with_total=True`, cả trang 3 và trang 4 đều dùng 2 câu: tổng và projection; không có ORM entity nên không có lazy load. Trang 3 phải khớp toàn bộ payload của `test_complete_payload_on_last_page`; trang 4 phải khớp payload bài 1. Thêm import hàm mới rồi thay lời gọi service trong bản sao của hai test đó, đổi ngân sách từ 4 thành 2 ở trang 3 và giữ 2 ở trang 4. Vì mỗi nhóm dòng chỉ còn một hàng trên mỗi đơn và khách là quan hệ nhiều-một, join không nhân số đơn.

Đây chỉ là một thiết kế đúng dữ liệu cho fixture nhỏ: subquery có thể phải aggregate nhiều dòng ngoài trang. Khi triển khai, đo kế hoạch thực thi và cân nhắc giới hạn tập khóa cha trước rồi aggregate cho tập khóa đó; ngân sách 2 câu không tự chứng minh lượng công việc nhỏ hơn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mock xác nhận `repository.list()` được gọi một lần không chứng minh chỉ có một lần thực thi SQL?
2. Vì sao một đơn duy nhất không đủ phân biệt bản lazy và bản tải theo nhóm trong fixture gốc?
3. `unique()` sau `join(Order.lines).limit(5)` khác gì `unique()` được yêu cầu khi dùng `joinedload()` cho collection?
4. `raiseload("*")` có ngăn mọi SQL của Session, kể cả flush và cột bị trì hoãn, không? Vì sao vẫn cần bộ đếm?
5. Nếu số SQL không đổi nhưng độ trễ tăng khi offset sâu hoặc đơn có rất nhiều dòng, cần xem thêm những đại lượng nào?
6. Cursor theo `id` bất biến giúp tránh lỗi gì khi chèn đơn mới giữa hai trang? Nó có bảo đảm các request cùng nhìn một snapshot không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Một lời gọi repository có thể thực thi nhiều SQL; sau khi repository trả về, serializer còn có thể lazy load. Cần đo ở hook thực thi và bao trùm cả tạo dữ liệu trả về.
2. Với một đơn và hai quan hệ, cả hai cách đều dùng 3 câu. Tăng lên 5 hoặc 10 đơn làm nhánh lazy tăng theo số đơn trong khi tải theo nhóm vẫn 3 câu ở quy mô fixture.
3. Với join thủ công, `LIMIT` đã cắt dòng trước khi khử trùng nên không thể lấy lại cha bị mất. Với `joinedload` collection, `unique()` khử lặp đối tượng cha do chiến lược loader; loader có cơ chế bảo toàn tập cha riêng.
4. Không. Tùy chọn này chặn lazy load quan hệ ngoài kế hoạch trong đường đọc, không phải hàng rào cho mọi SQL hay cột trì hoãn, và flush có thể cần truy vấn nội bộ. Bộ đếm kiểm chứng số lần thực thi thực tế trong ranh giới đã chọn.
5. Xem số dòng, số cột và dung lượng tải, thời gian truyền / dựng đối tượng, kế hoạch dùng index, chờ khóa hoặc kết nối. Một câu có offset sâu hay collection rất lớn vẫn có thể tốn kém dù ngân sách số câu đạt.
6. Điều kiện `id < after_id` tránh xê dịch vị trí do đơn mới được chèn ở đầu, như offset có thể lặp đơn 8 trong ví dụ. Nó không tạo snapshot xuyên request; thay đổi dữ liệu, bộ lọc và mức cô lập vẫn cần hợp đồng nghiệp vụ riêng.

</details>

## Checklist trước khi xuất bản

- [ ] Chạy fixture bằng dữ liệu giả và Engine riêng; không kết nối cơ sở dữ liệu sản xuất.
- [ ] Đặt tạo bảng, seed và commit ngoài vùng đo; dùng Session mới cho mỗi lần đọc.
- [ ] Gắn listener trước khi Session lấy kết nối và tháo listener kể cả khi test phát sinh lỗi.
- [ ] Bao trùm truy vấn, tiêu thụ kết quả và tạo DTO trong vùng đếm; nếu có iterator thì tiêu thụ nó.
- [ ] Assert tên khách, số dòng và tổng tiền, bao gồm đơn 1 không có dòng với tổng 0.
- [ ] Assert đúng dãy mã qua các trang, không trùng và không mất đơn do giới hạn sau join.
- [ ] So sánh trang 1, 5, 10 đơn bằng Session mới để phát hiện dạng tăng trưởng N+1.
- [ ] Kiểm chứng ngân sách riêng cho trang có dữ liệu, trang rỗng và nhánh có `total`.
- [ ] Kiểm chứng đầu vào không hợp lệ báo lỗi trước SQL và `page_size` không vượt 20.
- [ ] Serialize được DTO sau khi đóng Session; quan hệ ngoài kế hoạch bị `raiseload` phát hiện.
- [ ] Không lưu tham số nhạy cảm vào log; không dùng Engine chung với tác vụ đồng thời để đo một request.
- [ ] Trước khi phát hành trên hệ quản trị mục tiêu, kiểm chứng lại kế hoạch, độ trễ, lượng dữ liệu và quy tắc đồng thời; không chỉ dựa vào số query của SQLite.

## Tổng kết

Một luồng dữ liệu đáng tin cậy cần trả đúng kết quả, phân trang đúng đơn vị nghiệp vụ, tải rõ các quan hệ cần thiết và có chi phí tăng trưởng giải thích được. Hãy giữ những điều đó trong cùng bộ test: số query giúp phát hiện hồi quy, còn các assertion về nội dung và ranh giới giúp ngăn một cách “tối ưu” làm sai ứng dụng.

## Tài liệu tham khảo

- [SQLAlchemy 2.0 Tutorial — Working with Related Objects](https://docs.sqlalchemy.org/en/20/tutorial/orm_related_objects.html): tra cứu identity map, lazy loading và tải quan hệ theo nhóm khi xử lý đối tượng liên quan.
- [SQLAlchemy 2.0 — Relationship Loading Techniques](https://docs.sqlalchemy.org/en/20/orm/queryguide/relationships.html#preventing-unwanted-lazy-loads-using-raiseload): tra cứu `raiseload`, `selectinload`, `joinedload` và yêu cầu khử lặp khi tải collection.
- [SQLAlchemy 2.0 — Core Events, before_cursor_execute](https://docs.sqlalchemy.org/en/20/core/events.html#sqlalchemy.events.ConnectionEvents.before_cursor_execute): tra cứu chữ ký event và vị trí bắt câu SQL thực thi trên Engine / Connection.
- [SQLAlchemy 2.0 — Using events with the asyncio extension](https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html#using-events-with-the-asyncio-extension): tra cứu cách gắn event qua đối tượng sync khi mở rộng phép đo sang `AsyncSession` và `AsyncEngine`.
