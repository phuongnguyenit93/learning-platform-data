# Tổ chức import, tránh phụ thuộc vòng và tác dụng phụ khi import

> **Trọng tâm bài học:** Tổ chức đồ thị import để mã nghiệp vụ được nạp độc lập, không kéo theo web server, cơ sở dữ liệu hoặc tác vụ nền. **Nguyên tắc cốt lõi:** Tách khai báo khỏi hành động, truyền phụ thuộc vào ca sử dụng và giao việc tạo, đóng tài nguyên cho entry point hoặc lifecycle tường minh.

## Mục tiêu học tập

- Phân tích được thời điểm thực thi thân mô-đun, biểu thức mặc định, decorator và thân lớp khi import.
- Vẽ đồ thị phụ thuộc và xác định cạnh tạo vòng từ traceback hoặc quan hệ giữa các mô-đun.
- Thiết kế lại service, repository và bootstrap bằng contract cùng truyền phụ thuộc, không import ngược ứng dụng toàn cục.
- Phân biệt import phục vụ type hint với import bắt buộc ở runtime và xử lý đúng phụ thuộc tùy chọn.
- Kiểm chứng import trong tiến trình mới, đồng thời tách cấu hình và tài nguyên khỏi tác dụng phụ lúc nạp mã.

Một ứng dụng Python không chỉ cần các thư mục có tên hợp lý. Nó còn cần một hướng phụ thuộc rõ ràng: mô-đun nào được phép biết mô-đun nào, khi nào đối tượng được tạo và lúc nào chương trình bắt đầu làm việc với thế giới bên ngoài.

Nếu các quyết định này bị trộn lẫn, một câu lệnh tưởng như đơn giản như `import order_app` có thể kết nối cơ sở dữ liệu, đọc bí mật, tạo luồng nền hoặc làm ứng dụng lỗi trước khi máy chủ kịp khởi động. Một thay đổi nhỏ trong câu lệnh import cũng có thể làm lộ phụ thuộc vòng vốn đã tồn tại từ trước.

Bài học này hướng đến việc tổ chức import cho ứng dụng dòng lệnh, dịch vụ web WSGI/ASGI và ứng dụng có cơ sở dữ liệu hoặc tác vụ nền. Mục tiêu là làm cho mã nguồn dễ chạy, dễ kiểm thử, dễ đóng gói và có quá trình khởi động có thể dự đoán được.

## 1. Hiểu đúng điều xảy ra khi import

### Import là một bước thực thi mã

Khi lần đầu nạp một mô-đun Python thông thường trong một trình thông dịch, Python tạo đối tượng mô-đun, đăng ký nó trong `sys.modules` rồi thực thi phần thân mô-đun để thiết lập các tên bên trong. Việc đăng ký trước khi thực thi xong giúp cơ chế import nhận diện mô-đun đang được khởi tạo, nhưng cũng là nguồn gốc của nhiều lỗi phụ thuộc vòng.

```python
# report.py
print("Đang nạp report")

DEFAULT_FORMAT = "csv"


def generate_report():
    print("Đang tạo báo cáo")
```

Trong một tiến trình mới:

```python
import report   # In: Đang nạp report
import report   # Thông thường không thực thi lại thân report

report.generate_report()  # In: Đang tạo báo cáo
```

Phần thân hàm `generate_report` chưa chạy khi import. Tuy nhiên, không phải mọi biểu thức liên quan đến định nghĩa hàm đều được trì hoãn. Biểu thức giá trị mặc định và decorator được đánh giá khi câu lệnh định nghĩa hàm được thực thi.

```python
# Không an toàn nếu open_connection() mở kết nối thật.

def fetch_orders(connection=open_connection()):
    return connection.fetch_orders()
```

Tương tự, thân lớp được thực thi khi Python tạo lớp. Một lời gọi ở mức lớp vẫn xảy ra trong quá trình import:

```python
class Exporter:
    connection = open_connection()  # Chạy khi định nghĩa lớp, không đợi tạo instance.
```

Việc đọc package cũng có thể thực thi `__init__.py`. Với một package thông thường có `__init__.py`, `import order_app.application.place_order` phải nạp các package cha cần thiết trước khi nạp mô-đun con. Vì vậy, mã đặt trong `order_app/__init__.py` có thể ảnh hưởng đến mọi người sử dụng package.

### Cache import không phải cam kết “chỉ chạy một lần trên cả hệ thống”

`sys.modules` là cache theo tên mô-đun trong từng trình thông dịch. Nó không phải khóa phân tán, bộ điều phối khởi động hay cơ chế bảo đảm một công việc chỉ chạy một lần.

Các tình huống cần phân biệt:

- Nhiều worker web là nhiều tiến trình; mỗi tiến trình có thể nạp mô-đun riêng.
- Tiến trình kiểm thử con, lệnh CLI và worker hàng đợi không dùng chung cache import.
- Công cụ reload trong môi trường phát triển có thể khởi động lại tiến trình hoặc nạp lại mã.
- `importlib.reload()` thực thi lại mã của mô-đun với những đặc điểm riêng của thao tác reload; đây không phải cách khởi tạo lại ứng dụng sạch sẽ.
- Chạy một file như `__main__` rồi import cùng mã dưới tên package có thể tạo ra hai danh tính mô-đun khác nhau.

Do đó, không đặt việc gửi thư, chạy migration hay khởi động một lịch định kỳ ở mức mô-đun với lý do “import chỉ chạy một lần”.

## 2. Tổ chức import để người đọc nhìn ra hướng phụ thuộc

### Dùng đường dẫn package ổn định

Ví dụ cấu trúc dự án theo `src` layout:

```text
order-demo/
├── pyproject.toml
├── src/
│   └── order_app/
│       ├── __init__.py
│       ├── __main__.py
│       ├── cli.py
│       ├── bootstrap.py
│       ├── domain/
│       │   ├── __init__.py
│       │   └── order.py
│       ├── application/
│       │   ├── __init__.py
│       │   ├── ports.py
│       │   └── place_order.py
│       └── infrastructure/
│           ├── __init__.py
│           └── memory_orders.py
└── tests/
```

`src` là thư mục chứa mã, không phải phần bắt buộc của tên import. Trong ví dụ này, package cần import là `order_app`, không phải `src.order_app`.

```python
from order_app.domain.order import Order
from order_app.application.place_order import PlaceOrder
```

Cài dự án vào đúng môi trường trước khi chạy:

```bash
python -m pip install -e .
python -m order_app --order-id O-001 --total 125000
```

Lệnh cài đặt giả định dự án đã có cấu hình đóng gói hợp lệ trong `pyproject.toml`. Cài editable giúp môi trường nhận diện package trong lúc phát triển; khi phát hành, kiểm thử thêm với gói được xây dựng và cài đặt thực sự.

Không chữa lỗi tìm package bằng cách rải các lệnh như sau vào mã ứng dụng:

```python
# Tránh dùng làm giải pháp cấu trúc dự án.
import sys
sys.path.insert(0, "../../")
```

Cách này phụ thuộc vị trí chạy lệnh, thay đổi thứ tự tìm mô-đun và có thể khiến ứng dụng import nhầm một bản mã khác. Hãy sửa cấu hình đóng gói, môi trường hoặc cách chạy thay vì làm biến dạng đường dẫn tìm kiếm lúc chạy.

### Import tuyệt đối và import tương đối

Import tuyệt đối giúp thấy rõ ranh giới package:

```python
from order_app.domain.order import Order
```

Import tương đối phù hợp với một số liên kết nội bộ gần nhau:

```python
# Bên trong order_app/application/place_order.py
from .ports import OrderRepository
from ..domain.order import Order
```

Cả hai đều hợp lệ khi mô-đun có ngữ cảnh package đúng. Nhóm nên chọn quy ước nhất quán. Không dùng chuỗi nhiều dấu chấm như một cách che việc đi xuyên qua quá nhiều tầng kiến trúc.

Đừng chạy trực tiếp một mô-đun nằm sâu trong package nếu nó được thiết kế để import theo package:

```bash
# Dễ mất ngữ cảnh package và làm import tương đối thất bại.
python src/order_app/application/place_order.py
```

Hãy chạy entry point của ứng dụng hoặc `python -m ten_package.ten_module` nếu mô-đun đó thực sự có giao diện thực thi. Không cần biến mọi file nghiệp vụ thành chương trình độc lập.

### Nhóm import theo nguồn

Một quy ước dễ đọc là chia ba nhóm, ngăn bởi dòng trống:

```python
from decimal import Decimal
from pathlib import Path

import httpx

from order_app.application.place_order import PlaceOrder
from order_app.domain.order import Order
```

Ở đây `httpx` chỉ minh họa một thư viện bên ngoài; không phải phụ thuộc bắt buộc của ví dụ ứng dụng trong bài. Có thể dùng công cụ sắp xếp import để giữ nhất quán, nhưng việc sắp xếp chữ cái không phát hiện hoặc sửa được hướng phụ thuộc sai.

Một số nguyên tắc thực dụng:

- Tránh `from module import *`: khó biết tên đến từ đâu và dễ ghi đè tên khác.
- Dùng alias khi cần phân biệt rõ nguồn hoặc theo quy ước quen thuộc, không dùng alias để che một thiết kế khó hiểu.
- Tránh tên file ở cấp tìm kiếm import trùng thư viện chuẩn hoặc thư viện đang dùng, chẳng hạn `logging.py`, `json.py`, `typing.py` hoặc `requests.py`.
- Import trực tiếp mô-đun sở hữu đối tượng trong mã nội bộ thay vì đi vòng qua một package tổng hợp quá nhiều tên.
- Không đặt import ở cuối file chỉ để “hết báo lỗi” nếu chưa hiểu vì sao nó hết lỗi.

## 3. Nhìn phụ thuộc như một đồ thị có hướng

Mỗi mô-đun là một nút. Nếu `a.py` import `b.py`, vẽ cạnh `a → b`. Đồ thị này mô tả phụ thuộc mã nguồn, không phải thứ tự gọi hàm trong lúc ứng dụng xử lý yêu cầu.

Với ứng dụng ví dụ, hướng mong muốn là:

```mermaid
flowchart LR
    CLI["cli"] --> BOOT["bootstrap"]
    BOOT --> USE["application.place_order"]
    BOOT --> ADAPTER["infrastructure.memory_orders"]
    USE --> PORT["application.ports"]
    USE --> DOMAIN["domain.order"]
    PORT --> DOMAIN
    ADAPTER --> DOMAIN
```

Sơ đồ có sáu mô-đun và các cạnh import thực tế của sản phẩm mẫu. Cạnh `bootstrap → infrastructure` dùng để chọn triển khai; không cần cạnh ngược `application → infrastructure` dù lúc chạy ca sử dụng vẫn gọi adapter.

Ý nghĩa từng khu vực:

| Khu vực | Chứa gì | Không nên biết gì |
|---|---|---|
| `domain` | Dữ liệu và quy tắc nghiệp vụ cốt lõi | Web framework, CLI, kết nối cơ sở dữ liệu, bootstrap |
| `application` | Điều phối ca sử dụng và giao diện phụ thuộc cần thiết | Cách tạo kết nối thật, entry point, triển khai lưu trữ cụ thể |
| `infrastructure` | Adapter cơ sở dữ liệu, HTTP, hàng đợi, hệ thống tệp | Cách CLI hoặc web server khởi động toàn bộ ứng dụng |
| `bootstrap` | Ghép triển khai cụ thể với ca sử dụng | Không để các tầng phía dưới import ngược nó |
| `cli`, `web`, worker entry point | Nhận đầu vào, gọi ca sử dụng, quản lý vòng đời | Không để domain phải import ngược các giao diện này |

Đây là một quy ước thiết kế, không phải quy tắc mà Python tự áp đặt. Với công cụ nhỏ, có thể chỉ cần vài mô-đun. Không cần tạo nhiều tầng rỗng; điều quan trọng là tránh để phần nghiệp vụ ổn định phụ thuộc vào phần khởi động và tích hợp dễ thay đổi.

Một nguyên tắc hữu ích: mô-đun cấp thấp không tìm kiếm đối tượng toàn cục ở mô-đun cấp cao. Nếu nghiệp vụ cần một khả năng như lưu đơn hàng, hãy truyền khả năng đó vào thay vì để nó import ứng dụng đang chạy.

## 4. Phụ thuộc vòng xuất hiện như thế nào?

### Ví dụ gây lỗi “partially initialized module”

```python
# bad_app/service.py
from bad_app.repository import save_order


class OrderService:
    def place(self, order):
        save_order(order)
```

```python
# bad_app/repository.py
from bad_app.service import OrderService


def save_order(order):
    return None  # Ví dụ chỉ xét chu trình import, chưa triển khai lưu trữ.
```

Giả sử bắt đầu bằng `import bad_app.service`:

1. Python tạo mô-đun `bad_app.service` và bắt đầu thực thi nó.
2. Câu lệnh import đầu tiên yêu cầu nạp `bad_app.repository`.
3. `repository` yêu cầu tên `OrderService` từ `service`.
4. `service` đã có trong `sys.modules`, nhưng Python chưa chạy đến định nghĩa `OrderService`.
5. Việc lấy tên thất bại, thường kèm thông báo về mô-đun mới được khởi tạo một phần.

Chu trình có thể dài hơn hai mô-đun:

```text
models → services → repositories → models
```

Hoặc bị che qua package:

```text
application/__init__.py → place_order → infrastructure → application/__init__.py
```

Hãy đọc chuỗi import trong traceback, không chỉ dòng cuối. Dòng cuối thường là nơi tên chưa tồn tại bị truy cập; nguồn gốc thiết kế có thể nằm ở cạnh import khác trong chu trình.

### Vì sao đổi `from module import Name` thành `import module` đôi khi hết lỗi?

```python
# Không lấy ngay tên OrderService trong lúc import.
import bad_app.service


def inspect_service(service):
    return isinstance(service, bad_app.service.OrderService)
```

Mô-đun có thể được nạp thành công nếu việc đọc `OrderService` chỉ xảy ra sau khi cả hai mô-đun hoàn tất khởi tạo. Nhưng chu trình vẫn còn. Nếu chuyển việc đọc tên vào decorator, biểu thức mặc định, thân lớp hoặc một lời gọi lúc import, lỗi có thể quay lại.

Đổi cú pháp import có thể trì hoãn tra cứu tên; nó không tự sửa hướng phụ thuộc. Đặc biệt, kế thừa một lớp phải lấy được lớp cha ngay tại thời điểm định nghĩa lớp, nên cách trì hoãn này không áp dụng máy móc.

## 5. Gỡ vòng bằng cách thay đổi trách nhiệm

Không bắt đầu bằng việc thử đảo thứ tự import nhiều lần. Trước hết hãy hỏi: vì sao hai phần này cần biết nhau?

### Cách 1: Chuyển dữ liệu và quy tắc chung xuống nơi độc lập

Nếu `service` và `repository` đều cần lớp `Order`, lớp đó có thể thuộc `domain.order`, không thuộc riêng `service`.

```text
Trước:
service ⇄ repository

Sau:
service → domain.order ← repository
```

Mô-đun mới phải thực sự có trách nhiệm riêng. Không biến `common.py` hoặc `utils.py` thành nơi gom mọi thứ. Nếu `common.py` lại import `service`, chu trình chỉ đổi tên chứ chưa biến mất.

### Cách 2: Truyền phụ thuộc vào thay vì import instance toàn cục

Mẫu dễ gây vòng:

```python
# application/place_order.py
from order_app.web import app


def place_order(order):
    app.state.repository.save(order)
```

Trong khi đó, `web.py` lại phải import `place_order` để tạo route. Nghiệp vụ đã phụ thuộc vào đối tượng web mà chính nó phục vụ.

Thay vì vậy, ca sử dụng nhận repository qua hàm tạo hoặc tham số. Nơi khởi động ứng dụng chịu trách nhiệm tạo repository rồi truyền vào. Với quy mô nhỏ, truyền một callable hoặc một đối tượng đơn giản đã đủ; không bắt buộc dùng một thư viện dependency injection.

### Cách 3: Đưa hợp đồng về phía phần sử dụng nó

Một `Protocol` mô tả khả năng mà ca sử dụng cần. Adapter cụ thể cung cấp khả năng đó mà không buộc ca sử dụng import adapter.

```text
application.place_order → application.ports → domain.order
infrastructure.memory_orders ──────────────→ domain.order
bootstrap → application.place_order + infrastructure.memory_orders
```

Hướng gọi lúc chạy vẫn là ca sử dụng gọi repository. Nhưng hướng import không cần là ca sử dụng import lớp repository cụ thể. Đây là sự khác nhau giữa luồng điều khiển và phụ thuộc mã nguồn.

### Cách 4: Tách khởi tạo khỏi khai báo

Nếu chu trình chỉ tồn tại vì hai mô-đun cùng xây dựng các instance toàn cục, chuyển việc ghép chúng sang một hàm bootstrap. Mô-đun nghiệp vụ giữ định nghĩa lớp và hàm; bootstrap mới quyết định tạo chúng với cấu hình nào.

### Khi nào chấp nhận import cục bộ?

Import trong hàm có thể hợp lý khi:

- Một tính năng ít dùng cần thư viện nặng hoặc phụ thuộc tùy chọn.
- Một plugin chỉ được chọn sau khi đọc cấu hình lúc chạy.
- Cần trì hoãn một tích hợp ở rìa hệ thống, với lý do và ranh giới rõ ràng.

```python
def export_excel(rows):
    try:
        import openpyxl
    except ModuleNotFoundError as exc:
        if exc.name != "openpyxl":
            raise
        raise RuntimeError(
            "Tính năng Excel cần cài phụ thuộc tùy chọn openpyxl."
        ) from exc

    workbook = openpyxl.Workbook()
    sheet = workbook.active
    for row in rows:
        sheet.append(row)
    return workbook
```

Kiểm tra `exc.name` giúp không diễn giải nhầm mọi lỗi thiếu mô-đun phát sinh bên trong thư viện thành “chưa cài openpyxl”. Ví dụ này chỉ minh họa import tùy chọn, không bổ sung Excel vào ứng dụng đơn hàng.

Import cục bộ vẫn có thể gây lỗi vòng nếu hàm bị gọi trong lúc các mô-đun còn đang khởi tạo. Nó cũng có thể khiến lỗi phụ thuộc chỉ xuất hiện khi một nhánh hiếm được chạy. Vì vậy, đây là lựa chọn có chủ ý, không phải thuốc chữa chung cho mọi phụ thuộc vòng.

## 6. Ví dụ hoàn chỉnh: ghép ứng dụng mà không ghép vòng import

Các đoạn sau tạo thành một ví dụ CLI tối thiểu theo cây thư mục ở trên. Ví dụ dùng thư viện chuẩn, lưu đơn trong bộ nhớ và không kết nối dịch vụ bên ngoài. Các file `__init__.py` để trống hoặc chỉ chứa docstring.

**Kịch bản đầu-cuối:** Với Python từ 3.10, người vận hành nhập mã đơn `O-001` và tổng tiền `125000` qua CLI. Ứng dụng phải kiểm tra dữ liệu, lưu một `Order` vào repository của lần chạy đó, in xác nhận và trả mã thoát 0. Chỉ import `order_app.cli` phải không tạo đơn và không đọc biến môi trường cơ sở dữ liệu.

### Bước 1: Domain không biết nơi lưu trữ

```python
# src/order_app/domain/order.py
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class Order:
    order_id: str
    total: Decimal

    def __post_init__(self) -> None:
        if not self.order_id.strip():
            raise ValueError("Mã đơn hàng không được rỗng.")
        if not self.total.is_finite() or self.total <= 0:
            raise ValueError("Tổng tiền phải là số hữu hạn lớn hơn 0.")
```

`Decimal` tránh dùng số thực nhị phân để biểu diễn số tiền trong ví dụ. Quy tắc tiền tệ thực tế còn có đơn vị, số chữ số thập phân và chính sách làm tròn; chúng không thuộc trách nhiệm của import.

### Bước 2: Khai báo khả năng lưu trữ mà ca sử dụng cần

```python
# src/order_app/application/ports.py
from typing import Protocol

from order_app.domain.order import Order


class OrderRepository(Protocol):
    def save(self, order: Order) -> None:
        """Lưu đơn hàng hoặc phát sinh ngoại lệ nếu không thể lưu."""
```

`Protocol` hỗ trợ kiểm tra kiểu theo cấu trúc: đối tượng có phương thức phù hợp có thể đáp ứng hợp đồng mà không cần kế thừa trực tiếp. Nó không tự kiểm tra dữ liệu hoặc cưỡng chế hợp đồng lúc chạy.

### Bước 3: Ca sử dụng nhận repository từ bên ngoài

```python
# src/order_app/application/place_order.py
from decimal import Decimal

from order_app.application.ports import OrderRepository
from order_app.domain.order import Order


class PlaceOrder:
    def __init__(self, repository: OrderRepository) -> None:
        self._repository = repository

    def execute(self, order_id: str, total: Decimal) -> Order:
        order = Order(order_id=order_id, total=total)
        self._repository.save(order)
        return order
```

Không có import từ `infrastructure`, `cli`, `web` hoặc `bootstrap`. Một kiểm thử có thể truyền repository giả trực tiếp vào `PlaceOrder`.

### Bước 4: Adapter thực hiện hợp đồng

```python
# src/order_app/infrastructure/memory_orders.py
from order_app.domain.order import Order


class InMemoryOrderRepository:
    def __init__(self) -> None:
        self._orders: dict[str, Order] = {}

    def save(self, order: Order) -> None:
        if order.order_id in self._orders:
            raise ValueError("Mã đơn hàng đã tồn tại.")
        self._orders[order.order_id] = order
```

Adapter này không cần import `PlaceOrder`. Khi thay bằng adapter SQL, ca sử dụng vẫn chỉ yêu cầu phương thức `save`. Chính sách transaction, lỗi trùng mã và tính đồng thời sẽ cần được thiết kế thêm cho hệ thống thật.

### Bước 5: Bootstrap là nơi ghép đối tượng

```python
# src/order_app/bootstrap.py
from order_app.application.place_order import PlaceOrder
from order_app.infrastructure.memory_orders import InMemoryOrderRepository


def build_place_order() -> PlaceOrder:
    repository = InMemoryOrderRepository()
    return PlaceOrder(repository)
```

Khi import `bootstrap`, Python nạp định nghĩa lớp và hàm. Nó chưa tạo repository vì lời gọi nằm trong thân `build_place_order`.

### Bước 6: CLI kích hoạt công việc một cách tường minh

```python
# src/order_app/cli.py
from __future__ import annotations

import argparse
from decimal import Decimal, InvalidOperation

from order_app.bootstrap import build_place_order


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Tạo đơn hàng minh họa")
    parser.add_argument("--order-id", required=True)
    parser.add_argument("--total", required=True)
    args = parser.parse_args(argv)

    try:
        total = Decimal(args.total)
        place_order = build_place_order()
        order = place_order.execute(args.order_id, total)
    except (InvalidOperation, ValueError) as exc:
        parser.error(f"Dữ liệu đơn hàng không hợp lệ: {exc}")

    print(f"Đã tạo {order.order_id}, tổng tiền {order.total}")
    return 0
```

```python
# src/order_app/__main__.py
from order_app.cli import main


if __name__ == "__main__":
    raise SystemExit(main())
```

Cấu hình đóng gói tối thiểu cho ví dụ:

```toml
# pyproject.toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "order-demo"
version = "0.1.0"
requires-python = ">=3.10"

[project.scripts]
order-demo = "order_app.cli:main"

[tool.setuptools.packages.find]
where = ["src"]
```

Sau khi cài vào môi trường, có thể dùng một trong hai entry point:

```bash
python -m order_app --order-id O-001 --total 125000
order-demo --order-id O-001 --total 125000
```

Kết quả mong đợi:

```text
Đã tạo O-001, tổng tiền 125000
```

Tên bản phân phối `order-demo` khác tên package `order_app`, và cũng là tên lệnh được khai báo trong ví dụ. Không suy ra tên import chỉ từ tên gói cài đặt.

Repository trong bộ nhớ chỉ sống trong một lần chạy. Hai lần chạy CLI tạo hai repository khác nhau; ví dụ không phải hệ thống lưu trữ bền vững. Điểm cần học là việc tạo đối tượng và thực hiện ca sử dụng xảy ra sau khi entry point được gọi, không xảy ra chỉ vì một kiểm thử import mô-đun.

### Phân tích thiết kế và nhánh ngoại lệ

1. **Domain sở hữu tính hợp lệ của `Order`:** Kiểm tra mã rỗng và tổng tiền hữu hạn, dương đặt ở `__post_init__`, nên CLI và kiểm thử trực tiếp đều chịu cùng một quy tắc. Không chỉ kiểm tra `total <= 0`, vì các giá trị đặc biệt của `Decimal` cần được loại bỏ trước.
2. **Application chỉ cần contract:** `PlaceOrder` import `OrderRepository` thay vì adapter cụ thể, nhờ đó có thể đổi lưu bộ nhớ thành SQL mà không tạo cạnh import sang driver. Contract không tự xử lý transaction; adapter thật vẫn cần chính sách riêng.
3. **Bootstrap sở hữu việc ghép đối tượng:** Hàm `build_place_order` tạo repository khi được gọi. Import bootstrap chỉ nạp các định nghĩa, không tự tạo dữ liệu dùng chung hoặc kết nối ở cấp mô-đun.
4. **CLI sở hữu việc chuyển đầu vào và thông báo lỗi:** `Decimal` được tạo từ chuỗi, lỗi được chuyển thành thông báo `argparse` và mã thoát 2; domain không cần biết parser hay stdout. `__main__.py` chỉ gọi `main` dưới khối bảo vệ.

**Nhánh dữ liệu biên:** Chạy `python -m order_app --order-id O-001 --total NaN` hoặc dùng tổng tiền `0` phải bị từ chối với thông báo tổng tiền không hợp lệ, không in dòng “Đã tạo” và thoát với mã 2. Chuỗi `abc` thất bại ngay ở bước tạo `Decimal`; mã đơn chỉ gồm khoảng trắng thất bại ở domain. Đây là các kỳ vọng để người học kiểm chứng, không phải nhật ký một lần chạy trong bài.

**Nhánh trùng mã trong cùng repository:** Không thể kiểm tra bằng hai lần chạy CLI riêng vì dữ liệu không bền vững. Dùng cùng một service như sau:

```python
from decimal import Decimal

from order_app.bootstrap import build_place_order

service = build_place_order()
service.execute("O-001", Decimal("125000"))
try:
    service.execute("O-001", Decimal("50000"))
except ValueError as exc:
    assert str(exc) == "Mã đơn hàng đã tồn tại."
else:
    raise AssertionError("Repository phải từ chối mã trùng.")
```

Kết quả mong đợi là lần lưu thứ hai phát sinh `ValueError`, không ghi đè đơn cũ. Nhánh này minh họa ranh giới trách nhiệm: domain kiểm tra giá trị của một đơn, còn repository kiểm tra mã đã lưu trong phạm vi của nó.

## 7. Import vì type hint mà không tạo phụ thuộc runtime thừa

Đôi khi hai lớp chỉ cần nhắc tên nhau để chú thích kiểu. Khi đó, một số import chỉ cần cho công cụ kiểm tra kiểu, không cần khi chương trình chạy.

```python
# Minh họa riêng: accounts/customer.py
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from accounts.order import Order


class Customer:
    def __init__(self) -> None:
        self.orders: list[Order] = []
```

```python
# Minh họa riêng: accounts/order.py
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from accounts.customer import Customer


class Order:
    def __init__(self, customer: Customer) -> None:
        self.customer = customer
```

Các file này minh họa quan hệ kiểu, không phải phần bổ sung bắt buộc cho ứng dụng `order_app`.

`TYPE_CHECKING` có giá trị `False` khi chạy bình thường. Công cụ phân tích kiểu hiểu nhánh này để đọc các tên cần thiết. `from __future__ import annotations` giúp các chú thích không đòi hỏi tên lớp phải sẵn có ngay tại lúc định nghĩa theo cơ chế của future import này. Đặt future import ở đầu mô-đun, sau docstring nếu có.

Giới hạn quan trọng:

- Nếu thân hàm cần gọi `Order(customer)`, import chỉ trong `TYPE_CHECKING` là không đủ.
- Nếu lớp cần kế thừa một lớp khác, lớp cha phải tồn tại lúc định nghĩa lớp.
- Không dùng tên chỉ tồn tại trong nhánh `TYPE_CHECKING` cho `isinstance`, decorator hoặc giá trị mặc định lúc chạy.
- Công cụ dùng `typing.get_type_hints()` hoặc framework phân tích annotation lúc chạy có thể cần phân giải các tên này. Nếu tên không nằm trong namespace được cung cấp, việc phân giải có thể thất bại.
- Việc hoãn annotation không loại bỏ một chu trình import do xử lý nghiệp vụ thật sự cần nhau.

Chỉ dùng kỹ thuật này cho phụ thuộc thực sự là phụ thuộc kiểu. Nếu framework cần kiểu lúc chạy, cung cấp namespace thích hợp, đưa kiểu dùng chung vào mô-đun độc lập hoặc dùng cơ chế tham chiếu tiến của framework một cách có kiểm thử.

## 8. Tác dụng phụ khi import: nhận diện và di chuyển đúng chỗ

### Không phải mọi mã ở mức mô-đun đều xấu

Import đương nhiên tạo lớp, hàm và các tên trong bộ nhớ. Mục tiêu không phải làm mô-đun “không thực thi gì”, mà là hạn chế các hành động bất ngờ, tốn kém hoặc phụ thuộc môi trường.

| Mã ở mức mô-đun | Đánh giá thường gặp | Nơi phù hợp hơn nếu cần di chuyển |
|---|---|---|
| Hằng số bất biến, định nghĩa hàm, lớp | Thường phù hợp | Giữ ở mô-đun sở hữu |
| `logging.getLogger(__name__)` | Thường phù hợp | Giữ trong mô-đun |
| Tạo cấu hình parser rồi gọi `parse_args()` ngay | Có thể đọc tham số của chương trình import nó và gây thoát | Hàm `main()` |
| Đọc biến môi trường và đóng băng thành cấu hình toàn cục | Dễ phụ thuộc thứ tự import và thời điểm kiểm thử | Hàm nạp cấu hình lúc khởi động |
| Đọc tệp cấu hình, gọi mạng, truy vấn DB | Dễ lỗi hoặc chậm khi import | Bootstrap hoặc vòng đời tài nguyên |
| Ghi tệp, gửi thư, chạy migration | Thay đổi hệ thống ngoài ý muốn | Lệnh hoặc tác vụ được gọi tường minh |
| Tạo thread, process, scheduler, event loop | Dễ bị lặp hoặc sai vòng đời | Entry point hoặc cơ chế lifecycle |
| Tính toán thuần rất nặng | Không thay đổi bên ngoài nhưng vẫn làm import chậm | Khởi tạo có chủ ý hoặc tính khi cần |

### Cấu hình: đọc khi cần một ảnh chụp có chủ ý

Ví dụ dễ làm kiểm thử khó kiểm soát:

```python
# config.py: đọc ngay tại lúc import.
import os

DATABASE_URL = os.environ["DATABASE_URL"]
```

Chỉ muốn kiểm tra một hàm thuần trong package cũng có thể thất bại vì môi trường chưa khai báo URL cơ sở dữ liệu. Nếu kiểm thử thay đổi biến môi trường sau lần import đầu tiên, hằng số cũng không tự cập nhật.

Tách việc đọc cấu hình:

```python
# config.py
import os
from dataclasses import dataclass
from typing import Mapping


@dataclass(frozen=True)
class Settings:
    database_url: str


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    source = os.environ if env is None else env
    database_url = source.get("DATABASE_URL", "").strip()
    if not database_url:
        raise ValueError("Thiếu DATABASE_URL.")
    return Settings(database_url=database_url)
```

Giờ entry point quyết định lúc nào gọi `load_settings()`. Kiểm thử có thể truyền một mapping riêng mà không sửa trạng thái môi trường toàn cục:

```python
settings = load_settings({"DATABASE_URL": "sqlite:///test.db"})
```

Ứng dụng thật vẫn nên thất bại sớm khi cấu hình bắt buộc không hợp lệ. “Không làm việc đó khi import” không có nghĩa là “che lỗi rồi đợi yêu cầu đầu tiên mới phát hiện”. Hãy xác thực cấu hình ở bước khởi động tường minh, trước khi công bố sẵn sàng phục vụ.

### Logging: khai báo logger khác với cấu hình toàn hệ thống

Trong mô-đun thư viện hoặc mô-đun nghiệp vụ:

```python
import logging

logger = logging.getLogger(__name__)
```

Trong entry point:

```python
import logging


def configure_logging() -> None:
    logging.basicConfig(level=logging.INFO)
```

Không để mỗi mô-đun tự gọi `basicConfig()` hoặc tự gắn handler khi import. Điều đó khiến ứng dụng chủ mất quyền kiểm soát định dạng, đích ghi và có thể gây log lặp nếu handler bị gắn nhiều lần.

### `__init__.py` là một phần của bề mặt import

Mẫu package facade có thể tiện cho người dùng:

```python
# order_app/__init__.py
from order_app.application.place_order import PlaceOrder

__all__ = ["PlaceOrder"]
```

Nhưng từ lúc đó `import order_app` cũng kéo theo các phụ thuộc của `PlaceOrder`. Khi cây phụ thuộc lớn lên, một facade rộng có thể kéo theo web framework, driver DB hoặc import vòng mà người gọi không hề yêu cầu.

`__all__` chỉ liên quan đến các tên được xuất khi dùng star import và việc công bố API theo quy ước. Nó không ngăn mã bên trên thực thi, không trì hoãn import và không tạo cơ chế đóng gói riêng tư.

Với ứng dụng nội bộ, `__init__.py` nhẹ thường là lựa chọn tốt. Với thư viện công khai, chỉ tái xuất một API nhỏ, ổn định, đã cân nhắc chi phí và hướng phụ thuộc.

## 9. Entry point, máy chủ web và tác vụ nền

### `if __name__ == "__main__"` giải quyết điều gì?

Khối bảo vệ giúp phân biệt “đang chạy mô-đun như chương trình chính” với “đang import nó”:

```python
def main() -> int:
    print("Bắt đầu xử lý")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Nó chỉ bảo vệ mã nằm trong khối. Nếu một kết nối đã được mở phía trên, khối này không hoàn tác tác dụng phụ đó.

```python
connection = open_connection()  # Vẫn chạy khi import.

if __name__ == "__main__":
    run(connection)
```

Đưa cả việc xây dựng và đóng tài nguyên vào đường chạy tường minh. Tài nguyên đồng bộ có thể được quản lý bằng context manager; tài nguyên bất đồng bộ cần lifecycle bất đồng bộ tương ứng. Không dựa vào việc tiến trình kết thúc để thay cho một chính sách đóng tài nguyên rõ ràng.

### Web: application factory không phải nơi chạy mọi tác vụ vận hành

WSGI/ASGI server thường được cấu hình bằng đường dẫn import. Vì vậy, mô-đun web phải có thể được nạp mà không lập tức chạy một vòng server khác hoặc một công việc nền vô hạn.

Một cách phân chia trách nhiệm:

```text
Nạp mô-đun web
    → có sẵn create_app và định nghĩa route
Gọi factory
    → đọc/xác thực cấu hình, ghép các thành phần cần thiết
Lifecycle khởi động của ứng dụng
    → mở tài nguyên gắn với worker/event loop đang chạy
Xử lý yêu cầu
    → dùng tài nguyên đã sẵn sàng
Lifecycle tắt
    → đóng tài nguyên
```

Ví dụ dạng khung dữ liệu, không phụ thuộc framework cụ thể; dict trả về chỉ biểu diễn thành phần cần ghép, không phải ứng dụng WSGI/ASGI chạy được:

```python
def create_app(settings):
    # Tạo cấu trúc ứng dụng và đăng ký các lifecycle hook.
    # Không start server, không chạy migration, không tạo scheduler ở đây.
    return {
        "settings": settings,
        "routes": (),
        "startup_hooks": (),
        "shutdown_hooks": (),
    }
```

Factory vẫn là một hàm có thể có tác dụng phụ nếu người viết đặt chúng vào đó. Nó giúp làm rõ thời điểm ghép ứng dụng, chứ không tự bảo đảm an toàn. Nếu mô-đun chứa `app = create_app(settings)`, factory vẫn được gọi ngay khi import mô-đun đó.

Một số máy chủ có chế độ nạp ứng dụng trước khi tạo worker. Không chia sẻ bừa kết nối, socket hoặc client gắn với event loop từ giai đoạn nạp trước sang các worker. Việc tạo và hủy tài nguyên phải theo cơ chế lifecycle được framework và máy chủ hỗ trợ.

Đặc biệt, không chạy migration cơ sở dữ liệu trong import hoặc giả định mỗi factory chỉ chạy một lần cho cả lần triển khai. Đưa migration thành bước triển khai riêng, với chính sách đồng thời và thất bại rõ ràng.

### Tác vụ nền: đăng ký khác với bắt đầu chạy

Trong một số framework, decorator hoặc lời gọi đăng ký task được đặt ở mức mô-đun. Đây có thể là yêu cầu hợp lệ của cơ chế discovery. Tuy nhiên, cần giữ thao tác đăng ký nhẹ và có thể dự đoán được.

Phân biệt ba việc:

1. Khai báo hàm task.
2. Đăng ký metadata để worker tìm thấy task.
3. Thực sự nhận job, tạo scheduler, gửi job hoặc chạy vòng lặp.

Việc thứ ba không nên xảy ra chỉ vì một kiểm thử import hàm task. Tránh để mô-đun task import một ứng dụng toàn cục rồi ứng dụng đó lại import tất cả task mà không có quy ước khởi tạo rõ ràng.

Với chương trình dùng multiprocessing, import có thể xảy ra lại trong tiến trình con tùy cơ chế khởi động. Việc tạo process phải được đặt trong entry point phù hợp, có khối bảo vệ cần thiết, không ở mức mô-đun dùng chung.

## 10. Kiểm thử ranh giới import

### Kiểm thử import trong tiến trình mới

Một kiểm thử import ở cuối bộ test có thể bỏ sót lỗi: mô-đun đã nằm trong cache từ trước. Dùng tiến trình mới để quan sát lần nạp đầu tiên.

Ví dụ sau dùng `unittest` và giả định dự án đã được cài vào môi trường đang chạy kiểm thử:

```python
# tests/test_import_safety.py
import subprocess
import sys
import unittest


class ImportSafetyTests(unittest.TestCase):
    def test_public_modules_import_without_output(self) -> None:
        code = "\n".join([
            "import order_app",
            "import order_app.domain.order",
            "import order_app.application.place_order",
            "import order_app.bootstrap",
            "import order_app.cli",
        ])
        result = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, "")
```

Chạy từ gốc dự án:

```bash
python -m unittest discover -s tests
```

Đây là hợp đồng phù hợp với ví dụ nhỏ: import thành công và không in gì. Với ứng dụng khác, hãy xác định cụ thể những gì được phép xảy ra khi import.

Kiểm thử này không chứng minh “không có mọi tác dụng phụ”. Một mô-đun vẫn có thể âm thầm ghi tệp hoặc kết nối mạng. Với dự án có rủi ro đó, thêm các kiểm thử chặn đúng điểm tạo kết nối, theo dõi thao tác tệp và chạy trong môi trường không có quyền truy cập dịch vụ thật. Không thử nghiệm bằng tài khoản hoặc cơ sở dữ liệu sản xuất.

### Kiểm thử cả các thứ tự import quan trọng

Một chu trình có thể chỉ bộc lộ khi bắt đầu từ một mô-đun nhất định. Thử các đường vào riêng biệt, mỗi đường trong một tiến trình mới:

```bash
python -c "import order_app.application.place_order"
python -c "import order_app.infrastructure.memory_orders"
python -c "import order_app.cli"
```

Nếu mọi thử nghiệm đều chạy trong cùng một interpreter đã nạp đủ các tên, kết quả có thể tạo cảm giác an toàn giả. Khi cần kiểm tra hai thứ tự A rồi B và B rồi A, cũng dùng hai tiến trình khác nhau.

### Kiểm thử nghiệp vụ mà không kéo tích hợp thật vào

```python
from decimal import Decimal

from order_app.application.place_order import PlaceOrder
from order_app.infrastructure.memory_orders import InMemoryOrderRepository


def test_place_order_without_external_services():
    repository = InMemoryOrderRepository()
    service = PlaceOrder(repository)

    order = service.execute("O-002", Decimal("50000"))

    assert order.order_id == "O-002"
    assert order.total == Decimal("50000")
```

Hàm trên minh họa phong cách kiểm thử dạng hàm, có thể dùng với công cụ như pytest khi dự án đã cài nó. Ví dụ `unittest` trước đó vẫn chạy độc lập với pytest. Điều đáng chú ý là để kiểm tra `PlaceOrder`, không cần khởi động web server hoặc khai báo `DATABASE_URL`.

Ở dự án lớn hơn, có thể đặt quy tắc kiến trúc để phát hiện import từ domain sang web, hoặc từ application sang infrastructure. Công cụ tự động hữu ích khi quy tắc đã rõ; nó không thay thế việc quyết định ranh giới đúng.

## 11. Quy trình chẩn đoán khi import hỏng

### Bước 1: Xác nhận mô-đun được nạp đúng bản

```bash
python -c "import sys; print(sys.executable)"
python -c "import order_app; print(order_app.__file__)"
```

Lệnh thứ hai thực sự import package; chỉ dùng với mã tin cậy và môi trường phù hợp. Với một package thông thường như ví dụ, đường dẫn in ra giúp phân biệt bản trong môi trường đang dùng với một bản cài cũ hoặc file trùng tên. Namespace package có cách biểu diễn khác nên không phải package nào cũng có đường dẫn `__file__` hữu ích.

Nếu `ModuleNotFoundError` báo thiếu package, kiểm tra môi trường và cách cài trước. Nếu traceback cho thấy package đã được tìm thấy nhưng thiếu tên từ mô-đun “partially initialized”, hãy điều tra chu trình. Không đồng nhất mọi lỗi import thành lỗi đường dẫn.

### Bước 2: Vẽ chuỗi phụ thuộc ngắn nhất liên quan

Ghi lại các cạnh thực tế từ traceback và mã nguồn:

```text
web → service → repository → web
```

Đánh dấu cạnh nào chỉ phục vụ type hint, cạnh nào lấy một kiểu dữ liệu chung, cạnh nào lấy một instance toàn cục. Những cạnh này thường gợi ý hướng xử lý khác nhau.

### Bước 3: Kiểm tra mã chạy ngay lúc nạp

Không chỉ tìm câu lệnh `import`. Kiểm tra thêm:

- Các lời gọi ở mức mô-đun hoặc mức lớp.
- Đối tượng toàn cục được tạo bằng constructor có I/O.
- Decorator và biểu thức mặc định của hàm.
- `__init__.py` và các chuỗi tái xuất tên.
- Lời gọi hàm khởi động đặt ngoài khối bảo vệ.
- Mã đăng ký plugin hoặc task có kéo ngược entry point vào hay không.

### Bước 4: Chọn sửa cấu trúc trước sửa thứ tự

Ưu tiên tách kiểu dùng chung, tách contract, truyền phụ thuộc và đưa việc ghép đối tượng về bootstrap. Chỉ dùng import cục bộ hoặc trì hoãn tra cứu tên khi đúng bản chất của phụ thuộc.

Không bắt rộng `ImportError` rồi bỏ qua để ứng dụng “chạy tiếp”. Một `ImportError` có thể đến từ lỗi sâu trong mô-đun được import, không chỉ từ việc thiếu một tính năng tùy chọn. Nuốt lỗi có thể biến một lỗi khởi động rõ ràng thành lỗi khó hiểu ở yêu cầu đầu tiên.

### Bước 5: Kiểm tra lại trong tiến trình sạch và môi trường cài đặt

Thử từng entry point, từng thứ tự import có liên quan và bộ kiểm thử. Khi chuẩn bị phát hành, xác nhận package hoạt động sau khi được cài vào môi trường sạch, không chỉ khi thư mục mã nguồn vô tình nằm trên đường tìm kiếm.

Nếu import chậm, có thể quan sát cây thời gian bằng:

```bash
python -X importtime -c "import order_app.cli"
```

Thông tin được ghi ra stderr. Thời gian tích lũy gồm cả các import con, không nên cộng cơ học mọi dòng để suy ra tổng thời gian. Đo trong bối cảnh tương đương và tìm nhánh import nặng trước khi quyết định trì hoãn nó.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ chạy được từ một thư mục; phải thêm `sys.path.insert(0, "../../")`. | Package chưa được cài đúng hoặc đang chạy file sâu trực tiếp; đường dẫn tương đối có thể trỏ sang bản mã khác. | Bỏ sửa `sys.path`, cài bằng `python -m pip install -e .` trong đúng môi trường rồi chạy `python -m order_app`; đối chiếu `sys.executable` và `order_app.__file__`. |
| Gặp lỗi “partially initialized module” sau khi repository import `app` từ web. | Web đã import service rồi repository; cạnh quay về web truy cập tên chưa được tạo. | Xóa phụ thuộc vào `app` toàn cục, truyền repository cho service và truyền cấu hình/kết nối cho adapter từ bootstrap hoặc lifecycle. |
| `import cli` bất ngờ in trợ giúp hoặc kết thúc tiến trình kiểm thử. | `parse_args()` chạy ở cấp mô-đun, đọc argv của chương trình nhập nó. | Đưa tạo parser và `parse_args(argv)` vào `main(argv)`; entry point gọi `main`, còn import chỉ định nghĩa hàm. |
| Import nghiệp vụ phát sinh `KeyError: DATABASE_URL`, hoặc test đổi môi trường nhưng vẫn dùng cấu hình cũ. | Cấu hình đã được đọc và đóng băng lúc nạp mô-đun. | Định nghĩa `Settings` và `load_settings(env)` thuần về thời điểm gọi; bootstrap xác thực cấu hình trước khi báo ứng dụng sẵn sàng. |
| Có type hint hợp lệ nhưng lời gọi `Order(customer)` báo `NameError`. | Tên chỉ được import trong `if TYPE_CHECKING`, nên không tồn tại lúc chạy. | Dùng import runtime từ mô-đun domain độc lập nếu cần tạo instance; chỉ giữ ở `TYPE_CHECKING` các tên thực sự chỉ phục vụ annotation. |
| Import package gốc kéo theo driver DB hoặc web framework ngoài dự kiến. | `__init__.py` tái xuất quá rộng; `__all__` không ngăn các import đó thực thi. | Giữ facade nhỏ hoặc để `__init__.py` nhẹ; mã nội bộ import trực tiếp mô-đun sở hữu đối tượng và kiểm tra package gốc trong tiến trình mới. |
| Ứng dụng khởi động được nhưng tính năng tùy chọn hỏng khó hiểu về sau. | Bắt mọi `ImportError` rồi bỏ qua đã che lỗi dependency bên trong hoặc lỗi tên. | Với package tùy chọn, bắt `ModuleNotFoundError`, kiểm tra `exc.name` đúng tên package ngoài cùng; còn lỗi khác thì `raise` để giữ traceback gốc. |

## Bài thực hành

### Bài 1 — Dự đoán hành vi import

Đầu vào là file `trace_mod.py` sau, chưa được nạp vào tiến trình:

```python
print("nạp")


def prepare():
    print("chuẩn bị")
    return 1


def run(value=prepare()):
    print(value)
```

Trong một tiến trình mới, thực hiện lần lượt `import trace_mod`, `import trace_mod`, `trace_mod.run()`. Hãy ghi chính xác các dòng stdout theo thứ tự và giải thích vì sao dòng thứ hai không chờ đến lời gọi `run`. Không dùng reload trong bài này.

### Bài 2 — Tách kiểu dùng chung để gỡ vòng

Đầu vào: `service.py` import `save_order` từ `repository.py` rồi mới định nghĩa dataclass `Order(order_id: str)`. `repository.py` lại dùng `from service import Order` để chú thích tham số `save_order(order: Order)`. Bắt đầu từ `import service` gây lỗi tên chưa được khởi tạo.

Đầu ra cần nộp: một cấu trúc gồm ba mô-đun `domain.py`, `service.py`, `repository.py`; ghi tên do mỗi mô-đun sở hữu và vẽ tất cả cạnh import sau khi sửa. Không dùng import cục bộ hoặc đổi thứ tự dòng để che vòng. Giải thích tại sao bắt đầu import từ service hay repository đều không còn tạo chu trình.

### Bài 3 — Không che lỗi bên trong phụ thuộc tùy chọn

Đầu vào: hàm `require_excel()` cần nạp `openpyxl` chỉ khi xuất Excel. Có hai tình huống lỗi được mô phỏng độc lập: A có `ModuleNotFoundError.name == "openpyxl"`; B có `ModuleNotFoundError.name == "et_xmlfile"` do một phụ thuộc bên trong bị thiếu.

Đầu ra cần nộp: hàm hoàn chỉnh trả về mô-đun nếu nạp được, đổi riêng A thành `RuntimeError` với thông báo cần cài `openpyxl`, giữ nguyên ngoại lệ B và chuỗi traceback. Không yêu cầu cài thư viện hoặc gọi mạng để giải bài này. Nêu vì sao `except ImportError: return None` không đáp ứng yêu cầu.

### Bài 4 — Thiết kế lại ranh giới web và tài nguyên

Một ứng dụng có quan hệ sau:

```text
web.py
  import OrderService từ service.py
  tạo app toàn cục

service.py
  import save_order từ repository.py

repository.py
  import app từ web.py
  connection = connect(app.config["DATABASE_URL"])

package/__init__.py
  import app từ web.py
```

Hãy thiết kế lại với các yêu cầu:

1. Import lớp `OrderService` không đòi hỏi biến môi trường cơ sở dữ liệu.
2. Tạo ứng dụng web vẫn phát hiện cấu hình thiếu ở bước khởi động.
3. Việc mở và đóng kết nối có chủ sở hữu rõ ràng.
4. Kiểm thử nghiệp vụ dùng repository giả mà không khởi động web server.
5. Import package gốc không tự tạo ứng dụng web.

Trước khi đọc phần đối chiếu, hãy vẽ đồ thị import mới và liệt kê những câu lệnh phải rời khỏi mức mô-đun. Không cần tự chọn framework hoặc viết driver cơ sở dữ liệu để giải bài này.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Stdout lần lượt là:

```text
nạp
chuẩn bị
1
```

Lần import đầu thực thi thân mô-đun, trong đó biểu thức mặc định `prepare()` chạy khi định nghĩa `run`. Lần import thứ hai dùng mô-đun đã nạp trong `sys.modules`, không thực thi lại thân mô-đun. Lời gọi `run()` sử dụng giá trị mặc định 1 đã được tính, chỉ in dòng cuối.

**Bài 2.** `domain.py` sở hữu dataclass `Order` và không import hai mô-đun còn lại. `repository.py` import `Order` từ domain và sở hữu `save_order`. `service.py` import `Order` từ domain cùng `save_order` từ repository để điều phối nghiệp vụ. Đồ thị sau là đủ cho bài toán ba mô-đun này:

```text
service → repository → domain
service ─────────────→ domain
```

Repository không còn cần tên từ service nên không có cạnh quay về mô-đun đang khởi tạo. Cả hai đường vào đều kết thúc ở domain. Với yêu cầu thay nhiều adapter ở ứng dụng lớn hơn, có thể nâng cấp sang contract và bootstrap như sản phẩm mẫu; không bắt buộc thêm tầng chỉ để giải bài này.

**Bài 3.** Một hàm đáp ứng hai nhánh lỗi:

```python
def require_excel():
    try:
        import openpyxl
    except ModuleNotFoundError as exc:
        if exc.name != "openpyxl":
            raise
        raise RuntimeError(
            "Tính năng Excel cần cài phụ thuộc tùy chọn openpyxl."
        ) from exc
    return openpyxl
```

Nhánh A cung cấp thông báo hữu ích và vẫn lưu nguyên nhân qua `from exc`. Nhánh B dùng bare `raise` để không biến một môi trường cài hỏng thành lời khuyên sai “chưa cài openpyxl”. Trả `None` cho mọi `ImportError` làm mất nguyên nhân và đẩy lỗi sang chỗ sử dụng mô-đun sau đó.

**Bài 4.** Một phương án đáp ứng yêu cầu:

- Chuyển kiểu dữ liệu nghiệp vụ sang mô-đun domain độc lập.
- Đặt hợp đồng repository ở application hoặc một mô-đun contract không import web và không tạo kết nối.
- Cho `OrderService` nhận repository qua hàm tạo.
- Cho adapter cơ sở dữ liệu nhận kết nối/session hoặc một cơ chế cấp session đã được thiết kế rõ ràng, thay vì đọc `app` toàn cục.
- Đặt việc đọc cấu hình và ghép service với adapter ở bootstrap/factory.
- Đặt việc mở và đóng tài nguyên thực tế vào lifecycle phù hợp với mô hình đồng bộ hoặc bất đồng bộ của ứng dụng.
- Để `__init__.py` nhẹ, không tái xuất app được tạo sẵn.
- Kiểm thử import trong tiến trình mới và kiểm thử nghiệp vụ với repository giả.

Đồ thị có thể là:

```text
web → bootstrap → service → ports → domain
                ↘ database_adapter → domain

bootstrap/lifecycle → settings + cơ chế quản lý tài nguyên
```

Không có cạnh nào từ `domain`, `ports` hoặc `database_adapter` quay về `web`. Lỗi cấu hình vẫn được phát hiện sớm lúc khởi động ứng dụng, nhưng không cản trở việc import các lớp nghiệp vụ độc lập.

</details>

## Câu hỏi tự kiểm tra

1. Hai worker web là hai tiến trình: một biến toàn cục trong mô-đun có bảo đảm scheduler chỉ được tạo một lần cho toàn hệ thống không? Vì sao?
2. Đổi `from a import Service` thành `import a` có tự xóa chu trình import không? Việc tra cứu tên khác nhau ở đâu?
3. Vì sao chú thích dùng `TYPE_CHECKING` có thể qua kiểm tra kiểu nhưng `typing.get_type_hints()` vẫn thất bại lúc chạy?
4. Khai báo `__all__ = ["PlaceOrder"]` trong package có ngăn các import khác trong `__init__.py` thực thi không?
5. Đặt lời gọi server trong `if __name__ == "__main__"` có bảo vệ một kết nối đã mở phía trên khối đó không?
6. Một smoke test import có stdout và stderr rỗng đã đủ chứng minh mô-đun không gây tác dụng phụ chưa? Cần kiểm tra thêm điều gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không.** Mỗi trình thông dịch có `sys.modules` riêng; nhiều worker có thể thực thi mã khởi tạo riêng. Một nhiệm vụ chỉ được chạy một lần toàn hệ thống cần cơ chế điều phối riêng, không dựa vào cache import.
2. **Không.** `from a import Service` lấy tên ngay khi câu lệnh chạy; `import a` có thể để việc lấy `a.Service` tới lúc hàm được gọi. Cạnh phụ thuộc vẫn tồn tại nên decorator, thân lớp hoặc một lời gọi sớm có thể làm lỗi tái xuất hiện.
3. **Vì tên không được nạp vào namespace runtime.** Công cụ kiểm tra kiểu đọc nhánh `TYPE_CHECKING`, nhưng khi chạy nhánh đó là false; thao tác phân giải annotation có thể cần tên thực hoặc namespace bổ sung. Cần kiểm thử cơ chế annotation mà framework sử dụng, không chỉ kiểm tra kiểu tĩnh.
4. **Không.** `__all__` chỉ chọn các tên cho star import theo quy ước API; phần thân `__init__.py` vẫn thực thi theo cơ chế import thông thường. Muốn package nhẹ thì phải thu hẹp chính các import và hành động trong file đó.
5. **Không.** Khối bảo vệ chỉ ngăn thực thi phần mã nằm bên trong khi import. Lời gọi mở kết nối ở phía trên vẫn chạy; cần di chuyển nó vào đường khởi động có vòng đời mở và đóng rõ ràng.
6. **Chưa.** Test đó chỉ chứng minh hợp đồng không in gì và import thành công cho đường vào đã kiểm tra. Cần kiểm soát đúng điểm tạo kết nối, thao tác ghi tệp và tác vụ nền trong môi trường thử cách ly; chạy các thứ tự import quan trọng trong các tiến trình mới riêng biệt.

</details>

## Checklist trước khi xuất bản

- [ ] Package được cài vào đúng interpreter; entry point chạy từ môi trường cài đặt mà không sửa `sys.path` trong mã.
- [ ] Đồ thị import không có cạnh từ domain về web, bootstrap hoặc đối tượng `app` toàn cục.
- [ ] Ca sử dụng nhận repository qua tham số hoặc hàm tạo; không tự tìm adapter trong ứng dụng đang chạy.
- [ ] Import package gốc không tạo app, mở kết nối, đọc bí mật hoặc tự khởi động worker.
- [ ] Biểu thức mặc định, decorator và thân lớp đã được rà soát, không ẩn I/O hay tác vụ nền ngoài dự kiến.
- [ ] Cấu hình thiếu bị phát hiện tại bước khởi động tường minh, không làm việc import mô-đun nghiệp vụ độc lập thất bại.
- [ ] Mỗi tài nguyên có bước mở và đóng tương ứng theo lifecycle của worker hoặc event loop sử dụng nó.
- [ ] Các tên chỉ import dưới `TYPE_CHECKING` không bị dùng như giá trị runtime; cơ chế phân giải annotation cần thiết đã có kiểm thử.
- [ ] Smoke test chạy trong tiến trình mới cho từng đường vào quan trọng và không chỉ dựa vào cache của bộ test.
- [ ] Đã kiểm tra dữ liệu tổng tiền không hữu hạn, mã rỗng và mã trùng trong cùng repository; lỗi không làm ghi đè dữ liệu.
- [ ] Phụ thuộc tùy chọn phân biệt thiếu package ngoài cùng với lỗi sâu bên trong, không nuốt rộng mọi `ImportError`.

## Kết luận

Import là một phần của kiến trúc ứng dụng, không chỉ là vài dòng đầu file. Một cấu trúc tốt có ba đặc điểm:

- **Hướng phụ thuộc rõ:** phần nghiệp vụ không import ngược entry point hoặc đối tượng ứng dụng toàn cục.
- **Khởi tạo tường minh:** cấu hình, kết nối, thread và tác vụ được tạo ở bước có chủ sở hữu và vòng đời phù hợp.
- **Import có thể kiểm chứng:** mô-đun được nạp độc lập trong môi trường sạch, không nhờ cache hoặc thứ tự tình cờ.

Khi gặp phụ thuộc vòng, hãy sửa quan hệ trách nhiệm trước khi sửa thứ tự câu lệnh. Khi gặp tác dụng phụ, hãy tách khai báo khỏi hành động. Hai thói quen này giúp cùng một lõi Python phục vụ CLI, web, worker nền và kiểm thử mà không kéo theo toàn bộ hệ thống mỗi lần import.

## Tài liệu tham khảo

- [Python Language Reference — The import system](https://docs.python.org/3/reference/import.html): Tra cơ chế tìm và nạp mô-đun, `sys.modules`, package, thực thi mô-đun và import tương đối.
- [Python Standard Library — `__main__`](https://docs.python.org/3/library/__main__.html): Tra ngữ cảnh chương trình chính, cách dùng khối bảo vệ và entry point `__main__.py` của package.
- [Python Standard Library — `typing`](https://docs.python.org/3/library/typing.html): Tra `Protocol`, `TYPE_CHECKING` và `get_type_hints` để phân biệt phụ thuộc kiểm tra kiểu với nhu cầu phân giải tên runtime.
- [PEP 8 — Style Guide for Python Code](https://peps.python.org/pep-0008/): Tra quy ước nhóm import, vị trí import và lý do tránh star import; quy ước trình bày không thay thế thiết kế hướng phụ thuộc.
