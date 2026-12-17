# Lựa chọn kiến trúc vừa đủ và kiểm soát độ phức tạp khi dự án mở rộng

> **Trọng tâm bài học:** Chọn cách tổ chức nhỏ nhất vẫn giữ được quy tắc nghiệp vụ, ranh giới phụ thuộc và khả năng phát hành an toàn khi ứng dụng Python mở rộng. **Nguyên tắc cốt lõi:** Chỉ thêm tầng, worker hoặc dịch vụ khi có trách nhiệm hay áp lực đã được xác định; dùng kiểm thử và số liệu để kiểm chứng quyết định thay vì chạy theo tên mẫu kiến trúc.

## Mục tiêu học tập

- Chọn giữa script, gói Python, ứng dụng nguyên khối có mô-đun và dịch vụ tách riêng dựa trên các ràng buộc đầu vào đã ghi nhận.
- Thiết kế ranh giới giữa nghiệp vụ, đầu vào, lưu trữ và hạ tầng, đồng thời chỉ rõ chiều phụ thuộc của từng mô-đun.
- Kiểm chứng quy tắc báo cáo dùng chung bằng kiểm thử khoảng ngày và dữ liệu sát biên, không cần khởi động máy chủ web.
- Đề xuất lộ trình thay đổi từng bước và điều kiện đo được để xem lại quyết định tách thành phần hoặc dịch vụ.

## Bối cảnh bài học

Một ứng dụng Python có thể bắt đầu bằng một lệnh đọc cơ sở dữ liệu và xuất CSV. Sau đó xuất hiện API, đăng nhập, lịch chạy nền, nhiều nguồn dữ liệu và yêu cầu vận hành liên tục. Điều cần giữ không phải là số file ban đầu, mà là khả năng hiểu, thay đổi, kiểm thử và phát hành ứng dụng mà không làm hỏng phần khác.

**Kiến trúc vừa đủ** là cách tổ chức đáp ứng những ràng buộc đã biết, làm rõ các quyết định khó thay đổi và để ngỏ những lựa chọn chưa cần chốt. Nó không đồng nghĩa với ít dòng mã nhất, cũng không đồng nghĩa với triển khai sẵn mọi mẫu thiết kế để “sau này dễ mở rộng”.

## 1. Kiến trúc giải quyết vấn đề gì?

Kiến trúc quyết định thành phần nào chịu trách nhiệm cho việc gì, thành phần nào được phụ thuộc vào nhau, dữ liệu thuộc về đâu và ứng dụng được chạy, triển khai ra sao. Cấu trúc thư mục chỉ là một biểu hiện của những quyết định đó.

Ví dụ, đổi tên `helpers.py` thành `domain.py` không làm mã tự có ranh giới nghiệp vụ. Nếu file ấy vẫn đọc biến môi trường, gọi HTTP, truy vấn SQL và định dạng phản hồi web trong cùng một hàm, trách nhiệm vẫn đang trộn lẫn.

Có hai nhóm độ phức tạp cần phân biệt:

| Nhóm | Ví dụ trong ứng dụng Python | Cách xử lý |
|---|---|---|
| Độ phức tạp vốn có của bài toán | Quy tắc tính doanh thu, phân quyền, đồng bộ với đối tác, yêu cầu nhất quán dữ liệu | Mô hình hóa rõ, chia trách nhiệm, kiểm thử các bất biến |
| Độ phức tạp do cách triển khai tạo ra | Năm lớp chỉ chuyển tiếp tham số, cấu hình rải rác, phụ thuộc vòng, nhiều dịch vụ cho một quy trình nhỏ | Đơn giản hóa, gộp phần không có trách nhiệm riêng, giảm trạng thái và điểm kết nối |

Không thể loại bỏ quy tắc nghiệp vụ bằng việc chọn một framework. Ngược lại, có thể làm một bài toán đơn giản khó hơn nhiều bằng cơ chế plugin, sự kiện và phân tán không cần thiết.

### Chi phí không chỉ nằm ở số dòng mã

Khi đánh giá một phương án, hãy tính cả:

- Chi phí đọc và sửa mã: cần mở bao nhiêu nơi để hiểu một luồng?
- Chi phí kiểm chứng: có thể kiểm thử quy tắc mà không chạy toàn bộ hệ thống không?
- Chi phí vận hành: cần bao nhiêu tiến trình, kho dữ liệu, hàng đợi, cảnh báo và quy trình khôi phục?
- Chi phí phối hợp: thay đổi có buộc nhiều người hoặc nhiều dịch vụ phát hành cùng lúc không?
- Chi phí chuyển đổi: nếu giả định hiện tại sai, phần nào phải viết lại?

Một phương án có ít mã hơn nhưng yêu cầu vận hành ba dịch vụ mới chưa chắc đơn giản hơn.

## 2. Chọn kiến trúc từ ràng buộc, không từ tên mẫu thiết kế

Trước khi thêm tầng hoặc tách dịch vụ, viết ra các dữ kiện đang có. Với dự án nhỏ, một đoạn ghi chú ngắn trong tài liệu dự án thường đã đủ.

### 2.1. Các câu hỏi cần trả lời

**Ứng dụng làm gì và ai dùng?** Một công cụ chạy theo yêu cầu của một người khác với API phục vụ nhiều khách hàng. Xác định luồng quan trọng nhất, quyền truy cập và tác động khi kết quả sai.

**Nó phải đạt chất lượng nào?** Chuyển “phải nhanh” thành điều có thể đo. Chẳng hạn: thời gian phản hồi phân vị 95 dưới hai giây với một bộ dữ liệu và mức tải xác định. Đây là mục tiêu minh họa, không phải ngưỡng chung cho mọi ứng dụng.

**Dữ liệu cần nhất quán đến mức nào?** Việc ghi đơn và ghi chi tiết có phải cùng thành công không? Có thể chấp nhận báo cáo chậm vài phút không? Dữ liệu cá nhân được phép xuất đi đâu?

**Phần nào thay đổi nhiều?** Quy tắc nghiệp vụ thường đổi khác với giao thức kết nối đối tác. Ranh giới tốt giúp một loại thay đổi không lan sang phần còn lại.

**Ai phát triển và vận hành?** Một nhóm nhỏ chưa có giám sát, triển khai tự động và trực vận hành sẽ chịu chi phí lớn khi chuyển sang nhiều dịch vụ.

**Điều gì đã được chứng minh, điều gì mới là dự đoán?** “Truy vấn báo cáo hiện mất 40 giây” là tín hiệu khác với “một ngày nào đó có thể có hàng triệu người dùng”.

### 2.2. Ưu tiên quyết định khó đảo ngược

Việc chọn tên một hàm thường dễ sửa hơn việc để nhiều mô-đun cùng ghi vào một bảng mà không có chủ sở hữu. Những quyết định nên được cân nhắc sớm gồm:

- Quyền sở hữu dữ liệu và các bất biến phải giữ.
- Giao diện công khai mà khách hàng hoặc đối tác sẽ dùng.
- Ranh giới tin cậy, quyền truy cập và cách bảo vệ bí mật.
- Cách dữ liệu được di chuyển khi thay đổi lược đồ.
- Ranh giới giao dịch và mức độ phụ thuộc giữa các thành phần.

Không cần chốt sớm mọi công nghệ. Cần biết quyết định nào có thể trì hoãn an toàn và quyết định nào sẽ tạo cam kết dài hạn.

## 3. Các mức tổ chức thường gặp

Không có một nấc thang bắt buộc mà mọi dự án đều phải leo hết.

| Phương án | Hợp khi | Chi phí hoặc giới hạn cần chú ý |
|---|---|---|
| Một script có hàm rõ ràng | Tác vụ hẹp, ít quy tắc, một cách chạy, vòng đời ngắn | Dễ trộn nhập liệu, nghiệp vụ và tác dụng phụ nếu không giữ kỷ luật |
| Một gói Python chia mô-đun | Công cụ được dùng lại, nhiều lệnh, cần kiểm thử và phát hành ổn định | Cần giao diện nội bộ, quản lý phụ thuộc và cấu hình nhất quán |
| Ứng dụng nguyên khối có mô-đun | Có nhiều nhóm chức năng nhưng vẫn có thể phát hành cùng nhau | Phải thực thi ranh giới; không để mọi mô-đun truy cập tùy ý dữ liệu của nhau |
| Tách cổng và bộ chuyển đổi ở các biên cần thiết | Cần cùng nghiệp vụ cho CLI, HTTP hoặc cần thay thế hạ tầng để kiểm thử | Có thể sinh nhiều giao diện rỗng nếu áp dụng cho mọi lớp |
| Dịch vụ triển khai độc lập | Có nhu cầu cô lập lỗi, mở rộng, sở hữu hoặc phát hành độc lập đã được chứng minh | Tăng chi phí mạng, bảo mật, quan sát, nhất quán dữ liệu và vận hành |

Các phương án có thể kết hợp. Một ứng dụng nguyên khối có thể dùng cổng cho thanh toán nhưng truy vấn SQL trực tiếp trong một mô-đun báo cáo. Một dịch vụ nhỏ cũng có thể chỉ cần vài file thay vì một hệ phân cấp lớp lớn.

### 3.1. Script không nhất thiết là mã tạm bợ

Một script vẫn có thể có:

- Hàm nhận tham số rõ ràng thay vì đọc trạng thái toàn cục.
- Kiểm tra đầu vào và mã thoát phù hợp.
- Một hàm `main()` làm điểm bắt đầu.
- Tác vụ I/O được gọi chủ động, không thực hiện ngay khi import.
- Kiểm thử cho phép tính hoặc quy tắc quan trọng.

Khi script bắt đầu có nhiều cách gọi hoặc cần phân phối cho người khác, chuyển thành gói Python thường là bước hợp lý trước khi nghĩ tới một kiến trúc phức tạp hơn.

### 3.2. Nguyên khối có mô-đun không phải “một file khổng lồ”

Nguyên khối mô tả ranh giới phát hành, không bắt buộc mọi chức năng dính chặt nhau. Các mô-đun như `accounts`, `orders`, `reporting` có thể có giao diện rõ, kiểm thử riêng và quy tắc truy cập dữ liệu riêng dù cùng nằm trong một ứng dụng.

Lợi thế là có thể giữ giao dịch trong cùng cơ sở dữ liệu, kiểm thử luồng tích hợp dễ hơn và triển khai ít đơn vị hơn. Khi một mô-đun cần tách sau này, ranh giới đã rõ sẽ hữu ích hơn nhiều so với chỉ chuyển các file đang phụ thuộc chéo sang một kho mã mới.

## 4. Ví dụ hoàn chỉnh: từ lệnh xuất báo cáo đến ứng dụng nhiều đầu vào

Giả sử ứng dụng nội bộ ban đầu chỉ có một lệnh xuất tổng doanh thu từ cơ sở dữ liệu. Sau đó người dùng muốn xem cùng kết quả qua API. Cuối cùng có loại báo cáo chi tiết chạy lâu cần xử lý nền.

Để tập trung vào kiến trúc, ví dụ sử dụng các giả định học tập sau:

- Báo cáo tóm tắt chỉ tính các đơn có trạng thái `paid`.
- Tiền lưu bằng số nguyên VND, không có phần thập phân và không trộn nhiều loại tiền.
- `paid_on` là ngày nghiệp vụ đã xác định, lưu theo dạng ISO `YYYY-MM-DD`; ví dụ không tự chuyển timestamp sang ngày.
- Khoảng báo cáo là **từ ngày bắt đầu, không gồm ngày kết thúc**, ký hiệu `[start, end)`.
- Mỗi lần yêu cầu báo cáo tóm tắt được phép bao phủ tối đa 31 ngày.

Các quy tắc này phải được thay bằng quy tắc thực tế khi áp dụng vào dự án. Đặc biệt, ứng dụng có timestamp cần xác định múi giờ nghiệp vụ trước khi tính khoảng ngày.

### 4.1. Giai đoạn đầu: giữ luồng đơn giản

Nếu chỉ có CLI, một file chứa các hàm `parse_args`, `read_totals`, `build_report`, `write_csv` có thể đủ. Tách hàm giúp kiểm thử và đọc mã mà chưa cần tách nhiều package.

Dấu hiệu cần thay đổi xuất hiện khi endpoint HTTP mới bắt đầu sao chép cả kiểm tra khoảng ngày và truy vấn từ CLI. Nếu tiếp tục sao chép, hai đầu vào có thể cho hai kết quả khác nhau sau một lần sửa quy tắc.

Lúc này, mục tiêu không phải “thêm nhiều tầng”, mà là **có một nơi sở hữu ca sử dụng dựng báo cáo**.

### 4.2. Giai đoạn nhiều đầu vào: tách theo trách nhiệm thật

Một cấu trúc có thể dùng ở giai đoạn này:

```text
project/
├── pyproject.toml
├── src/
│   └── sales_reports/
│       ├── __init__.py
│       ├── application.py
│       ├── sqlite_reader.py
│       ├── cli.py
│       ├── web.py
│       └── bootstrap.py
└── tests/
    ├── test_application.py
    └── test_sqlite_reader.py
```

Đây là một phương án minh họa, không phải cấu trúc bắt buộc. Ở ứng dụng nhỏ hơn, mã ghép phụ thuộc có thể nằm ngay tại điểm khởi động CLI hoặc web; chưa cần `bootstrap.py` riêng.

Trách nhiệm của từng phần:

- `application.py`: kiểu kết quả, quy tắc khoảng ngày và ca sử dụng dựng báo cáo.
- `sqlite_reader.py`: SQL và cách lấy dữ liệu từ SQLite.
- `cli.py`: tham số dòng lệnh, định dạng CSV, thông báo lỗi và mã thoát.
- `web.py`: đọc yêu cầu HTTP, kiểm tra quyền ở biên thích hợp, chuyển lỗi và kết quả sang hợp đồng API.
- `bootstrap.py`: đọc cấu hình, tạo kết nối hoặc tài nguyên cần thiết và ghép các thành phần.

Không tạo sẵn `BaseRepository`, `BaseService`, `Manager` hay `domain/` chỉ để đủ tên. Khi chưa có mô hình nghiệp vụ phức tạp, vài kiểu dữ liệu và một hàm ca sử dụng có thể diễn đạt tốt hơn nhiều lớp.

### 4.3. Ca sử dụng không biết nó được gọi từ CLI hay HTTP

Nội dung minh họa của `application.py`:

```python
from dataclasses import dataclass
from datetime import date
from typing import Protocol


class InvalidPeriod(ValueError):
    pass


@dataclass(frozen=True)
class SalesSummary:
    order_count: int
    revenue_vnd: int


class SalesReader(Protocol):
    def read_totals(self, start: date, end: date) -> SalesSummary:
        raise NotImplementedError


def build_summary(
    start: date,
    end: date,
    reader: SalesReader,
) -> SalesSummary:
    days = (end - start).days
    if not 1 <= days <= 31:
        raise InvalidPeriod("Khoảng báo cáo phải từ 1 đến 31 ngày")
    return reader.read_totals(start, end)
```

Hàm này không nhập framework web, không đọc biến môi trường và không mở kết nối. Nó nhận ngày đã được phân tích cú pháp, thực thi quy tắc chung rồi gọi khả năng đọc dữ liệu mà nó cần.

`Protocol` diễn tả một hợp đồng nhỏ: đối tượng truyền vào cần có phương thức phù hợp. Bộ đọc thực tế không bắt buộc kế thừa `SalesReader`. Type hint hỗ trợ công cụ kiểm tra kiểu và người đọc, không tự xác thực mọi dữ liệu lúc chạy.

Ở đây, hợp đồng có lý do cụ thể: ca sử dụng đã có hai đầu vào và cần kiểm thử mà không phụ thuộc cơ sở dữ liệu. Nếu chỉ có một hàm ngắn gắn chặt với một truy vấn, có thể truyền một hàm đọc dữ liệu thay cho đối tượng. Không nên tạo giao diện cho từng lớp chỉ vì mẫu kiến trúc yêu cầu.

### 4.4. Hạ tầng thực hiện hợp đồng, không quyết định quy tắc đầu vào

Một bộ đọc SQLite tối giản:

```python
import sqlite3
from datetime import date

from .application import SalesSummary


class SqliteSalesReader:
    def __init__(self, connection: sqlite3.Connection):
        self._connection = connection

    def read_totals(self, start: date, end: date) -> SalesSummary:
        row = self._connection.execute(
            """
            SELECT COUNT(*), COALESCE(SUM(amount_vnd), 0)
            FROM orders
            WHERE status = ?
              AND paid_on >= ?
              AND paid_on < ?
            """,
            ("paid", start.isoformat(), end.isoformat()),
        ).fetchone()
        return SalesSummary(order_count=row[0], revenue_vnd=row[1])
```

Đoạn mã giả định bảng `orders` có các cột `status`, `paid_on`, `amount_vnd` và dữ liệu đáp ứng các quy ước đã nêu. Nó minh họa ranh giới truy vấn, không phải toàn bộ ứng dụng sẵn triển khai.

Các giá trị truy vấn được truyền bằng tham số, không ghép trực tiếp từ đầu vào người dùng. Dữ liệu trả về là kiểu kết quả của ứng dụng, không phải cursor hoặc đối tượng ORM buộc mọi nơi phải biết cách xử lý.

Bộ đọc không đóng kết nối vì nó không tạo và không sở hữu kết nối đó. Điểm khởi động phải cấp và giải phóng tài nguyên theo vòng đời thích hợp. Không dùng một kết nối SQLite toàn cục rồi chia sẻ tùy ý giữa các request hoặc luồng thực thi; khi triển khai thật phải chọn cách quản lý kết nối phù hợp với máy chủ và driver.

### 4.5. Ghép phụ thuộc một cách tường minh

Một đoạn gọi từ CLI có thể có dạng:

```python
import sqlite3
from datetime import date

from .application import build_summary
from .sqlite_reader import SqliteSalesReader


def run_report(database_path: str, start_text: str, end_text: str):
    start = date.fromisoformat(start_text)
    end = date.fromisoformat(end_text)
    connection = sqlite3.connect(database_path)
    try:
        reader = SqliteSalesReader(connection)
        return build_summary(start, end, reader)
    finally:
        connection.close()
```

Đây là phần ghép thành phần, chưa gồm parser dòng lệnh, ghi CSV và xử lý lỗi ở điểm vào. Không cần một thư viện dependency injection để thực hiện thao tác này. **Tiêm phụ thuộc** ở đây đơn giản là truyền rõ thứ mà hàm cần thay vì để nó tự tìm trong trạng thái toàn cục.

Endpoint web cũng gọi `build_summary`, nhưng việc tạo tài nguyên phải theo vòng đời web thích hợp. Không gọi nguyên hàm CLI rồi bắt chuỗi đã in ra màn hình để biến thành JSON.

Luồng gọi và chiều phụ thuộc cần được phân biệt:

```mermaid
flowchart LR
    CLI["CLI: phân tích ngày và xuất CSV"] --> USE["build_summary: kiểm tra khoảng ngày"]
    HTTP["HTTP: xác thực và chuyển JSON"] --> USE
    USE -->|"gọi hợp đồng đọc lúc chạy"| READER["SqliteSalesReader"]
    READER -->|"truy vấn có tham số"| DB["SQLite: dữ liệu đơn hàng"]
    BOOT["Điểm khởi động: cấu hình và vòng đời"] --> CLI
    BOOT --> HTTP
    BOOT --> READER
```

Sơ đồ mô tả **luồng gọi và việc ghép thành phần**, không phải mọi mũi tên đều là import. Trong mã nguồn, CLI/HTTP phụ thuộc vào `application`; `sqlite_reader` phụ thuộc vào kiểu kết quả trong `application`; điểm khởi động phụ thuộc vào `application`, `sqlite_reader` và đầu vào cần chạy. Ứng dụng gọi bộ đọc cụ thể lúc chạy, nhưng mã ca sử dụng không phải import bộ đọc ấy. Đây là một ranh giới nhỏ, đủ phục vụ nhu cầu hiện tại mà không tạo một hệ thống plugin.

### 4.6. Sản phẩm đầu-cuối: CLI đọc SQLite và xuất CSV

Hoàn thiện nhánh CLI trước khi bổ sung HTTP hoặc worker. Đầu vào cụ thể là bốn đơn trong bảng dưới và yêu cầu `[2025-01-01, 2025-02-01)`. Người chạy có quyền đọc tệp cơ sở dữ liệu nội bộ; ví dụ không cung cấp API công khai và không thay thế cơ chế phân quyền của ứng dụng web.

| id | status | paid_on | amount_vnd |
|---|---|---|---:|
| 1 | paid | 2025-01-01 | 100000 |
| 2 | paid | 2025-01-31 | 50000 |
| 3 | paid | 2025-02-01 | 70000 |
| 4 | pending | NULL | 90000 |

Trong một thư mục thực hành mới, tạo `src/sales_reports/__init__.py` rỗng và chép nguyên hai mô-đun `application.py`, `sqlite_reader.py` ở mục 4.3–4.4 vào đó. Hai mô-đun này cùng với `cli.py` bên dưới tạo thành sản phẩm chạy được, không cần framework hoặc thư viện ngoài chuẩn. Đoạn `run_report` ở mục 4.5 chỉ là minh họa ghép phụ thuộc; không cần chép nó vào CLI hoàn chỉnh.

Nội dung đầy đủ của `src/sales_reports/cli.py`:

```python
import argparse
from contextlib import closing
import csv
from datetime import date
from pathlib import Path
import sqlite3
import sys

from .application import build_summary
from .sqlite_reader import SqliteSalesReader


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Xuất doanh thu đơn đã thanh toán")
    parser.add_argument("--database", required=True)
    parser.add_argument("--start", required=True, help="Ngày ISO, bao gồm")
    parser.add_argument("--end", required=True, help="Ngày ISO, không bao gồm")
    args = parser.parse_args(argv)

    try:
        start = date.fromisoformat(args.start)
        end = date.fromisoformat(args.end)
    except ValueError:
        print("Ngày không hợp lệ; dùng YYYY-MM-DD", file=sys.stderr)
        return 2

    try:
        # Chỉ mở cơ sở dữ liệu đã có; không tạo nhầm tệp rỗng khi sai đường dẫn.
        uri = Path(args.database).resolve().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as connection:
            result = build_summary(start, end, SqliteSalesReader(connection))
    except ValueError as exc:
        # InvalidPeriod kế thừa ValueError; thông báo này không chứa SQL/bí mật.
        print(str(exc), file=sys.stderr)
        return 2
    except (sqlite3.Error, OSError):
        print("Không đọc được dữ liệu báo cáo", file=sys.stderr)
        return 3

    try:
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow(["order_count", "revenue_vnd"])
        writer.writerow([result.order_count, result.revenue_vnd])
        sys.stdout.flush()
    except OSError:
        print("Không ghi được CSV", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Để tạo dữ liệu đầu vào, lưu đoạn sau thành `prepare_demo.py` ở gốc thư mục thực hành. Đoạn này dành cho tệp mới `demo-sales.sqlite3`: nếu bảng đã tồn tại thì dừng thay vì xóa dữ liệu cũ.

```python
from contextlib import closing
import sqlite3


with closing(sqlite3.connect("demo-sales.sqlite3")) as connection:
    with connection:
        connection.execute(
            """
            CREATE TABLE orders (
                id INTEGER PRIMARY KEY,
                status TEXT NOT NULL CHECK (status IN ('paid', 'pending')),
                paid_on TEXT,
                amount_vnd INTEGER NOT NULL CHECK (amount_vnd >= 0)
            )
            """
        )
        connection.executemany(
            "INSERT INTO orders VALUES (?, ?, ?, ?)",
            [
                (1, "paid", "2025-01-01", 100_000),
                (2, "paid", "2025-01-31", 50_000),
                (3, "paid", "2025-02-01", 70_000),
                (4, "pending", None, 90_000),
            ],
        )
```

Chạy từ thư mục gốc trên shell POSIX có Python 3.10 trở lên; nếu hệ thống dùng tên `python3` thì thay tên lệnh tương ứng:

```bash
python prepare_demo.py
PYTHONPATH=src python -m sales_reports.cli --database demo-sales.sqlite3 --start 2025-01-01 --end 2025-02-01
```

Kết quả chuẩn trên stdout, mã thoát `0`:

```csv
order_count,revenue_vnd
2,150000
```

Đơn số 1 nằm đúng biên đầu nên được tính, đơn số 3 nằm đúng biên cuối nên bị loại, đơn số 4 chưa thanh toán nên không được tính. `PYTHONPATH=src` chỉ giúp chạy bộ mẫu chưa cài đặt; khi phát hành phải khai báo gói, phụ thuộc và điểm vào trong `pyproject.toml`, rồi kiểm tra cài đặt ở môi trường sạch như mục 9.

### 4.7. Phân tích thiết kế và nhánh ngoại lệ

1. **Một nơi sở hữu quy tắc:** `build_summary` kiểm tra giới hạn 1–31 ngày cho mọi đầu vào. CLI chỉ phân tích chuỗi và định dạng CSV; khi thêm API không cần sao chép quy tắc này.
2. **Hợp đồng nhỏ tại đúng biên:** `SalesReader` cho phép dùng fake trong kiểm thử và thay adapter mà không kéo SQLite vào ca sử dụng. Không cần thêm một hệ phân cấp repository cho truy vấn đọc duy nhất.
3. **Vòng đời tài nguyên tường minh:** CLI tạo kết nối chỉ đọc rồi đóng bằng `closing`, kể cả khi có lỗi. Adapter chỉ mượn kết nối, không được đóng tài nguyên do bên ngoài sở hữu; HTTP phải cấp kết nối theo vòng đời request phù hợp.
4. **Phân biệt kết quả rỗng và thất bại:** SQL dùng `COALESCE` nên khoảng hợp lệ không có đơn trả về `0,0` với mã thoát `0`. Lỗi cơ sở dữ liệu là thất bại mã `3`, không được thay bằng báo cáo doanh thu bằng không.

| Trường hợp kiểm chứng độc lập | Kết quả mong đợi | Lý do |
|---|---|---|
| Đổi `--end` thành `2025-02-02` với cơ sở dữ liệu mẫu hợp lệ | Không xuất CSV; stderr báo khoảng từ 1 đến 31 ngày; mã `2` | Khoảng 32 ngày bị từ chối trước khi adapter đọc dữ liệu |
| Đổi cả hai ngày thành `2025-01-10` | Không xuất CSV; mã `2` | Khoảng rỗng không phải báo cáo một ngày |
| Dùng `[2025-03-01, 2025-03-02)` | CSV có dòng `0,0`; mã `0` | Khoảng hợp lệ nhưng không có đơn khác với lỗi truy vấn |
| Dùng tệp không tồn tại | stderr báo không đọc được dữ liệu; mã `3` | Mở chỉ đọc ngăn tạo cơ sở dữ liệu rỗng ngoài ý muốn |

Ví dụ chưa phải ứng dụng sản xuất: ràng buộc ngày ISO, tính nhất quán giữa trạng thái `paid` và `paid_on`, quyền đọc dữ liệu và nhật ký chẩn đoán cần được kiểm soát trong hệ thống thật. Không mở rộng trực tiếp CLI này thành endpoint công khai trước khi bổ sung xác thực, phân quyền và quản lý tài nguyên của máy chủ.

## 5. Giữ đúng chỗ cho quy tắc, giao dịch và lỗi

### 5.1. Quy tắc dùng chung không nằm rải ở từng đầu vào

CLI chịu trách nhiệm báo lỗi khi chuỗi ngày không phân tích được. HTTP chịu trách nhiệm giải thích trường nào trong yêu cầu không hợp lệ. Nhưng giới hạn báo cáo 31 ngày là quy tắc ca sử dụng, phải được thực thi ở nơi mọi đầu vào cùng đi qua.

Tương tự, một thao tác nhạy cảm không nên chỉ được bảo vệ bằng việc ẩn nút trên giao diện. Cần kiểm tra quyền ở phía máy chủ, tại ranh giới có đủ thông tin người gọi. Khi một ca sử dụng được nhiều đầu vào gọi, thiết kế phải bảo đảm không đầu vào nào bỏ qua quyền bắt buộc.

### 5.2. Truy vấn đọc và thao tác ghi có nhu cầu khác nhau

Ví dụ báo cáo chỉ đọc dữ liệu nên không cần lớp quản lý giao dịch riêng. Không nên sao chép nguyên cấu trúc này cho mọi nghiệp vụ ghi mà quên tính nguyên tử.

Giả sử có ca sử dụng ghi đơn hàng và các dòng chi tiết. Cần xác định:

1. Những thay đổi nào phải cùng thành công hoặc cùng thất bại?
2. Thành phần nào bắt đầu, commit và rollback giao dịch?
3. Điều gì xảy ra nếu hai yêu cầu sửa cùng một bản ghi?
4. Có tác dụng phụ bên ngoài nào không thể rollback cùng cơ sở dữ liệu?

Một ranh giới giao dịch thường đi theo ca sử dụng. Các hàm lưu từng bảng không nên tự commit độc lập nếu ca sử dụng cần chúng nằm trong cùng giao dịch. Chỉ thêm đối tượng quản lý giao dịch hoặc Unit of Work khi nó làm rõ trách nhiệm đang có, không phải để hoàn thiện sơ đồ lớp.

Kiểm tra “chưa tồn tại” trong Python rồi mới insert không bảo đảm duy nhất dưới tải đồng thời. Những bất biến như mã duy nhất hoặc quan hệ tham chiếu cần được hỗ trợ bằng ràng buộc cơ sở dữ liệu phù hợp. Quy tắc cập nhật đồng thời có thể cần khóa hoặc kiểm tra phiên bản; lựa chọn phụ thuộc bài toán và cơ sở dữ liệu.

### 5.3. Lỗi có hợp đồng, không chỉ có thông báo

Nên phân biệt ít nhất:

- Lỗi đầu vào hoặc quy tắc dự kiến, như `InvalidPeriod`.
- Lỗi không tìm thấy hoặc không có quyền, nếu ca sử dụng có các trường hợp đó.
- Lỗi hạ tầng, như kết nối cơ sở dữ liệu thất bại.
- Lỗi lập trình không dự kiến.

Đầu vào chuyển các nhóm lỗi sang phản hồi phù hợp: CLI có thông báo và mã thoát; HTTP có mã trạng thái và cấu trúc lỗi đã công bố. Không đưa traceback, chuỗi kết nối hoặc câu SQL nhạy cảm ra phản hồi người dùng.

Tránh `except Exception: return []`. Nó biến lỗi truy vấn thành “không có doanh thu”, tạo kết quả có vẻ hợp lệ nhưng sai. Nếu thêm thông tin ngữ cảnh khi phát sinh lại lỗi, cần giữ nguyên nguyên nhân để chẩn đoán.

## 6. Khi nào tách thêm mô-đun, khi nào tách dịch vụ?

### 6.1. Tách vì một nhóm trách nhiệm đã hình thành

Dấu hiệu có cơ sở để tách mô-đun:

- Một nhóm quy tắc được sửa và kiểm thử cùng nhau nhiều lần.
- Hai đầu vào bắt đầu sao chép cùng nghiệp vụ.
- Muốn kiểm thử một phép tính nhưng phải khởi động web server và cơ sở dữ liệu.
- Import một mô-đun làm kết nối mạng hoặc chạy tác vụ nặng ngoài ý muốn.
- Các lỗi cấu hình và quyền truy cập rải khắp mã khiến không xác định được nơi sở hữu.
- Phụ thuộc vòng xuất hiện vì các mô-đun truy cập vào chi tiết nội bộ của nhau.

Phụ thuộc vòng không chỉ là một lỗi import để chữa bằng cách đưa import vào trong hàm. Cách đó đôi khi cần vì lý do kỹ thuật, nhưng cần kiểm tra xem trách nhiệm có bị chia sai không. Có thể gộp hai phần vốn là một trách nhiệm, hoặc đưa một hợp đồng nhỏ về đúng nơi sở hữu thay vì thêm lớp trung gian tùy tiện.

### 6.2. Tách thành dịch vụ cần bằng chứng mạnh hơn

Tách dịch vụ có thể hợp lý khi:

- Một năng lực cần mở rộng tài nguyên riêng và tối ưu trong cùng tiến trình không còn đáp ứng.
- Cần cô lập lỗi hoặc quyền truy cập vì ràng buộc vận hành hay bảo mật cụ thể.
- Nhóm sở hữu cần phát hành độc lập và có khả năng vận hành đơn vị đó.
- Hợp đồng giữa hai phần đã đủ rõ, ít phụ thuộc vào dữ liệu nội bộ của nhau.

Trước khi tách, phải trả lời thêm: ai sở hữu dữ liệu, giao tiếp đồng bộ hay bất đồng bộ, timeout thế nào, có thể gọi lại an toàn không, quan sát luồng liên dịch vụ ra sao và ai xử lý sự cố?

Nếu hai “dịch vụ” phải phát hành cùng lúc, cùng ghi tùy ý vào các bảng và gọi nhau nhiều lần cho một yêu cầu, chi phí phân tán đã có nhưng tính độc lập chưa có. Nên sửa ranh giới trước thay vì chỉ thêm API giữa hai phần đang dính chặt.

### 6.3. Chạy nền không đồng nghĩa với microservice

Với báo cáo chi tiết chạy vài phút, có thể thêm worker dùng cùng package, cùng phiên bản nghiệp vụ và cùng quy trình phát hành. Web tiếp nhận yêu cầu, worker xử lý, người dùng xem trạng thái hoặc tải kết quả sau.

Thiết kế lúc này cần nói rõ:

- Mã yêu cầu nào cho phép theo dõi công việc?
- Các trạng thái hợp lệ là gì, chẳng hạn `queued`, `running`, `succeeded`, `failed`?
- Nếu worker chết giữa chừng, công việc được phục hồi thế nào?
- Nếu tác vụ được giao lại, nó có tạo kết quả trùng hoặc ghi dữ liệu hai lần không?
- File kết quả ở đâu, hết hạn lúc nào và ai được tải?
- Payload tác vụ cũ có còn được worker phiên bản mới hiểu không?

Đừng giả định hàng đợi chỉ giao mỗi tác vụ đúng một lần. Cần thiết kế việc xử lý lại an toàn theo tác dụng phụ thực tế, chẳng hạn dùng mã công việc ổn định và ghi nhận kết quả đã hoàn thành.

Nếu vừa ghi bản ghi công việc vào cơ sở dữ liệu vừa gửi sang broker, hai hành động đó không tự nhiên thuộc một giao dịch. Có thể xảy ra ghi thành công nhưng gửi thất bại hoặc ngược lại. Một lựa chọn đơn giản là worker nhận công việc từ bảng trong cùng cơ sở dữ liệu, với cơ chế nhận việc và phục hồi được thiết kế rõ. Khi phải dùng broker và yêu cầu giao việc đáng tin cậy, có thể cần cơ chế outbox: ghi việc cần phát cùng giao dịch dữ liệu rồi có tiến trình chuyển tiếp. Đây là giải pháp cho một vấn đề nhất quán cụ thể, không phải thành phần mặc định của mọi ứng dụng.

### 6.4. Mở rộng hiệu năng không chỉ là đổi kiến trúc

Trước khi phân tán, đo xem thời gian nằm ở đâu:

- Truy vấn quét quá nhiều dữ liệu hay thiếu chỉ mục?
- Có đọc từng bản ghi rồi truy vấn thêm lặp lại không?
- Có giữ toàn bộ file lớn trong bộ nhớ không?
- Có gọi dịch vụ ngoài không timeout không?
- Nút thắt là CPU, I/O, khóa dữ liệu hay giới hạn kết nối?

Thêm chỉ mục đúng, phân trang, truyền dữ liệu theo dòng hoặc xử lý nền có thể giải quyết bài toán với ít thay đổi hơn việc tách dịch vụ.

Việc dùng máy chủ WSGI hay ASGI là một quyết định về mô hình phục vụ và thư viện tương thích, không tự tạo ranh giới nghiệp vụ. Hàm `async` cũng không biến truy vấn đồng bộ thành không chặn. Trong ứng dụng ASGI, cần tránh chạy I/O chặn trực tiếp trên event loop; chọn thư viện bất đồng bộ hoặc cơ chế chạy phần đồng bộ phù hợp. Tác vụ CPU nặng thường cần chiến lược tiến trình hoặc worker thích hợp, không chỉ thêm `await`.

## 7. Kiểm thử để bảo vệ ranh giới thay vì bảo vệ cách cài đặt

Với ca sử dụng ở trên, có thể kiểm thử quy tắc mà không khởi động SQLite:

```python
from datetime import date

from sales_reports.application import (
    InvalidPeriod,
    SalesSummary,
    build_summary,
)


class FakeReader:
    def __init__(self):
        self.calls = []

    def read_totals(self, start, end):
        self.calls.append((start, end))
        return SalesSummary(order_count=2, revenue_vnd=150_000)


def test_build_summary_uses_requested_period():
    reader = FakeReader()
    start = date(2025, 1, 1)
    end = date(2025, 2, 1)

    result = build_summary(start, end, reader)

    assert result == SalesSummary(2, 150_000)
    assert reader.calls == [(start, end)]


def test_invalid_period_does_not_read_database():
    reader = FakeReader()
    start = date(2025, 1, 1)
    end = date(2025, 2, 2)

    try:
        build_summary(start, end, reader)
    except InvalidPeriod:
        pass
    else:
        raise AssertionError("Phải từ chối khoảng vượt quá 31 ngày")

    assert reader.calls == []
```

Đây là ví dụ các hàm kiểm thử theo quy ước đặt tên thông dụng. Bộ kiểm thử đầy đủ còn cần trường hợp một ngày, cùng ngày, đảo ngược ngày, tháng nhuận và biên 31 ngày.

Fake giúp kiểm thử quy tắc nhưng không chứng minh SQL đúng. Cần kiểm thử tích hợp bộ đọc với cơ sở dữ liệu, dữ liệu sát biên `[start, end)`, đơn chưa thanh toán và trường hợp không có đơn. Nếu sản xuất dùng cơ sở dữ liệu khác SQLite, cần kiểm thử phần tương thích với hệ quản trị thực tế, không suy từ fake hoặc SQLite rằng mọi khác biệt đều đã được bao phủ.

Ở đầu vào, kiểm thử rằng:

- CLI và HTTP cùng dùng quy tắc khoảng ngày.
- Lỗi được chuyển đúng hợp đồng, không lộ chi tiết nhạy cảm.
- Quyền truy cập được thực thi.
- Cấu hình tài nguyên và kết nối được cấp, giải phóng đúng vòng đời.

Ưu tiên khẳng định hành vi và hợp đồng. Kiểm thử gắn với từng lời gọi nội bộ không quan trọng sẽ làm việc tái cấu trúc khó hơn, dù hành vi bên ngoài không đổi.

## 8. Kiểm soát độ phức tạp trong quá trình phát triển

### 8.1. Giữ ít quy tắc nhưng thực thi được

Ví dụ quy tắc cho ứng dụng báo cáo:

1. Mô-đun ca sử dụng không import framework web hoặc adapter SQL.
2. Không tạo kết nối hay gọi mạng lúc import package.
3. Đầu vào không sao chép quy tắc báo cáo.
4. Cấu hình được kiểm tra tại điểm khởi động; bí mật không nằm trong mã nguồn hoặc log.
5. Một thay đổi hợp đồng công khai phải có kiểm thử tương thích và kế hoạch chuyển đổi.

Có thể bắt đầu bằng rà soát mã. Khi dự án lớn hơn, bổ sung kiểm tra tĩnh hoặc kiểm thử phụ thuộc cho các ranh giới quan trọng. Không tạo một bộ máy kiểm tra kiến trúc phức tạp hơn chính ứng dụng chỉ để giữ vài quy tắc đơn giản.

### 8.2. Theo dõi dấu hiệu, không chỉ đếm file

Những dấu hiệu hữu ích gồm:

- Một thay đổi nghiệp vụ nhỏ lan sang nhiều mô-đun không liên quan.
- Nhiều lần sửa lỗi do cùng quy tắc có các bản sao khác nhau.
- Bộ kiểm thử chậm vì mọi kiểm thử đều dựng toàn bộ hạ tầng.
- Phát hành hay thất bại vì thiếu cấu hình hoặc lệch phiên bản lược đồ.
- Thành phần phải phát hành cùng nhau dù được gọi là độc lập.
- Người mới không xác định được nơi bắt đầu đọc một ca sử dụng.

Số lớp, số file hoặc phần trăm bao phủ kiểm thử không đủ để kết luận kiến trúc tốt. Chúng cần được đọc cùng hành vi thay đổi, lỗi và thời gian phản hồi của nhóm.

### 8.3. Ghi lại lý do của quyết định quan trọng

Một ghi chép quyết định kiến trúc ngắn có thể gồm:

```text
Bối cảnh:
CLI và API đang sao chép quy tắc khoảng ngày của báo cáo.

Quyết định:
Đưa ca sử dụng dùng chung vào application.py.
Giữ bộ đọc SQL cụ thể; chỉ có một hợp đồng đọc nhỏ cho ca sử dụng.

Chưa làm:
Không thêm domain layer, service riêng hoặc cơ chế plugin.

Đánh đổi:
Có thêm bước ghép phụ thuộc ở điểm khởi động.
Đổi lại, quy tắc được kiểm thử không cần cơ sở dữ liệu.

Điều kiện xem lại:
Nguồn dữ liệu hoặc loại báo cáo mới làm hợp đồng hiện tại không còn phù hợp;
hoặc số liệu vận hành cho thấy cần cơ chế xử lý khác.
```

Ghi cả phương án chưa chọn và điều kiện xem lại giúp tránh việc người sau thêm lại một giải pháp đã được cân nhắc rồi loại bỏ.

### 8.4. Nợ kỹ thuật cần có tác động và tín hiệu xử lý

Một ghi chú như “sau này refactor” không hỗ trợ ưu tiên. Ghi cụ thể hơn: “hai đầu vào đang sao chép giới hạn ngày; thay đổi quy tắc tiếp theo phải hợp nhất trước để tránh lệch kết quả”.

Không phải mọi đoạn mã chưa đẹp đều cần sửa ngay. Ưu tiên nợ làm chậm thay đổi đang có, gây lỗi lặp lại, đe dọa bảo mật hoặc cản trở vận hành. Có thể chấp nhận một adapter cụ thể chưa trừu tượng hóa nếu nó ổn định và không làm phần khác khó kiểm thử.

## 9. Tái cấu trúc và phát hành theo bước nhỏ

Một lộ trình an toàn từ script sang ứng dụng nhiều đầu vào:

1. **Chụp hành vi hiện tại bằng kiểm thử.** Ghi rõ đầu vào, đầu ra, cách xử lý lỗi và các giới hạn thực sự đang được dùng.
2. **Tách phép tính và quy tắc khỏi I/O.** Chưa cần đổi framework, cơ sở dữ liệu và cấu trúc thư mục cùng lúc.
3. **Tạo ca sử dụng dùng chung.** Chuyển từng đầu vào sang gọi ca sử dụng, bỏ bản sao sau khi đối chiếu hành vi.
4. **Tập trung ghép cấu hình và tài nguyên.** Kiểm tra cấu hình lúc khởi động; giữ import không có tác dụng phụ bất ngờ.
5. **Đóng gói cách chạy.** Khai báo phụ thuộc và điểm vào trong cấu hình gói Python; kiểm tra từ môi trường sạch thay vì chỉ chạy được nhờ đường dẫn hiện tại trên máy phát triển.
6. **Đo rồi mới thêm thành phần.** Nếu cần worker, triển khai một luồng có quan sát và phục hồi trước khi chuyển mọi tác vụ.
7. **Phát hành từng bước có thể kiểm chứng.** Theo dõi lỗi, thời gian phản hồi, truy vấn và kết quả; có cách quay lại phiên bản phù hợp.

Khi thay đổi lược đồ hoặc hợp đồng tác vụ, rollback mã không nhất thiết rollback được dữ liệu. Có thể cần triển khai theo hướng tương thích: thêm cấu trúc mới, cho mã cũ và mới cùng hoạt động trong giai đoạn chuyển tiếp, di chuyển dữ liệu có kiểm soát, rồi mới bỏ cấu trúc cũ. Kế hoạch phát hành là một phần của kiến trúc, không phải công việc để cuối cùng mới nghĩ đến.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Mỗi danh từ đều có model, repository, service và manager | Áp mẫu đồng loạt làm luồng thực hiện bị kéo dài qua nhiều lớp chỉ chuyển tiếp | Với `ReportManager` chỉ gọi `ReportService`, gộp lớp chuyển tiếp và giữ một ca sử dụng có kiểm thử; chỉ giữ lớp có trách nhiệm hoặc chính sách riêng |
| Mọi thứ vào `utils.py` | Không xác định được nơi sở hữu và dễ tạo phụ thuộc chéo | Chuyển kiểm tra 31 ngày về `application.py`, chuyển ghi CSV về `cli.py`; chỉ chia sẻ hàm khi các nơi dùng cùng ý nghĩa nghiệp vụ |
| Dùng một biến toàn cục chứa mọi dịch vụ | Phụ thuộc bị ẩn, kiểm thử phụ thuộc thứ tự và trạng thái | Thay `services.reader` bên trong hàm bằng tham số `reader`; tạo và truyền nó tại điểm khởi động, dùng fake riêng cho từng kiểm thử |
| Lấy “có thể đổi cơ sở dữ liệu” làm lý do cho mọi trừu tượng | Tốn chi phí trước khi có nhu cầu; vẫn không che được mọi khác biệt | Thay bộ `BaseRepository` CRUD tổng quát bằng cổng nhỏ `read_totals(start, end)` khi cần kiểm thử độc lập; giữ SQL cụ thể trong adapter |
| Sao chép cùng quy tắc cho CLI, API và worker | Hành vi lệch nhau khi cập nhật một bản sao | Xóa kiểm tra giới hạn ngày bị sao chép sau khi các đầu vào cùng gọi `build_summary`; bổ sung kiểm thử 31 ngày được nhận và 32 ngày bị từ chối ở từng đầu vào |
| Đưa mọi công việc vào request | Người dùng phải đợi lâu, tài nguyên phục vụ bị chiếm | Đo thời gian báo cáo chi tiết; nếu vượt mục tiêu đã thống nhất, trả mã công việc và để worker xử lý với trạng thái bền vững, quyền tải file và xử lý lặp an toàn |
| Tách dịch vụ trước khi rõ ranh giới dữ liệu | Tạo giao dịch phân tán và phối hợp phát hành bắt buộc | Trước hết chỉ định mô-đun sở hữu `orders`, cấm mô-đun khác tự ghi bảng; chỉ tách triển khai khi có hợp đồng dữ liệu và nhu cầu độc lập được chứng minh |
| Dùng bất đồng bộ như thuốc chữa mọi vấn đề hiệu năng | I/O chặn hoặc CPU nặng vẫn có thể làm hệ thống chậm | Đo riêng truy vấn và CPU; không gọi driver đồng bộ trực tiếp trên event loop ASGI, chọn driver async hoặc cơ chế chạy đồng bộ phù hợp; tác vụ CPU nặng chuyển sang tiến trình/worker khi có căn cứ |
| Không có log hoặc chỉ số vì “ứng dụng còn nhỏ” | Không biết giả định kiến trúc còn đúng hay không | Ghi mã yêu cầu, thời lượng và loại lỗi của luồng báo cáo, không ghi bí mật; so sánh phân vị thời gian và lỗi với mục tiêu trước/sau mỗi thay đổi |

## Bài thực hành

Bốn bài độc lập được sắp từ kiểm chứng quy tắc đến quyết định kiến trúc. Không mặc định rằng bài sau đã bao gồm thay đổi của bài trước.

### Bài 1. Kiểm chứng khoảng ngày không cần SQLite

Đầu vào là ca sử dụng `build_summary`, một reader giả trả `SalesSummary(3, 240_000)` và ghi lại mọi lần gọi. Dùng năm khoảng độc lập: `[2024-02-28, 2024-02-29)`, `[2024-02-01, 2024-03-03)`, `[2024-02-01, 2024-03-04)`, `[2024-03-01, 2024-03-01)` và `[2024-03-02, 2024-03-01)`.

- Lập bảng đầu ra gồm số ngày, kết quả hoặc loại lỗi và số lần reader được gọi cho từng khoảng.
- Viết khẳng định kiểm thử cho cả năm khoảng, mỗi khoảng dùng reader mới; không mở kết nối và không sửa giới hạn ca sử dụng.
- Giải thích vì sao kiểm thử này không chứng minh điều kiện `paid_on < end` trong SQL là đúng.

### Bài 2. Thêm API

CLI đang chạy ổn định. Một giao diện nội bộ cần xem cùng báo cáo qua HTTP, với cùng giới hạn 31 ngày. API nhận `start`, `end` dạng ISO, trả JSON gồm `order_count`, `revenue_vnd`; người chưa đăng nhập không được đọc báo cáo. Hợp đồng dự kiến dùng mã `400` cho ngày/khoảng không hợp lệ, `401` cho chưa đăng nhập và `500` với thông báo chung cho lỗi cơ sở dữ liệu.

- Chọn phần nào dùng chung, phần nào thuộc từng đầu vào.
- Vẽ chiều phụ thuộc giữa các mô-đun.
- Nêu ba kiểm thử ngăn hai đầu vào cho kết quả khác nhau.
- Giải thích có cần một dịch vụ mới hay không.
- Đầu ra: một sơ đồ phụ thuộc, bảng ánh xạ kết quả/lỗi cho CLI và HTTP, cùng ba ca kiểm thử nêu rõ đầu vào và kết quả mong đợi.

### Bài 3. Báo cáo chạy lâu

Một loại báo cáo chi tiết mới chạy khoảng ba phút trên bộ dữ liệu thực hành. Người dùng không cần giữ kết nối HTTP mở trong lúc chờ, nhưng phải biết trạng thái và tải đúng file của mình. Dữ kiện độc lập: công việc `job-17` thuộc `user-8`; worker dừng sau khi ghi file nhưng trước khi đánh dấu hoàn tất, và hàng đợi giao lại cùng `job-17`.

- Đề xuất thay đổi nhỏ nhất đáp ứng nhu cầu.
- Xác định nơi lưu trạng thái và quyền truy cập kết quả.
- Mô tả cách xử lý worker chết và tác vụ được giao lại.
- Chỉ ra rủi ro nếu ghi công việc và gửi thông điệp là hai hành động tách biệt.
- Đầu ra: bảng trạng thái hợp lệ với điều kiện chuyển trạng thái, bản ghi công việc tối thiểu, và luồng phục hồi cụ thể cho `job-17` không tạo thêm một kết quả có thể quan sát được.

### Bài 4. Đánh giá đề xuất chuyển sang microservice

Ứng dụng được một nhóm bốn người duy trì, phát hành CLI, API và worker cùng phiên bản. Chưa có số liệu cho thấy cần mở rộng riêng một thành phần; đề xuất tách dịch vụ chỉ dựa trên kỳ vọng người dùng tăng trong tương lai. Chưa có người phụ trách trực vận hành cho một dịch vụ mới. Những con số này chỉ là dữ kiện của bài tập, không phải quy tắc quyết định chung.

- Liệt kê dữ liệu cần thu thập trước quyết định.
- Đề xuất ranh giới mô-đun có thể thiết lập ngay trong ứng dụng hiện tại.
- Nêu ít nhất một điều kiện cụ thể có thể khiến quyết định tách dịch vụ trở nên hợp lý.
- Ghi một quyết định ngắn gồm bối cảnh, lựa chọn, đánh đổi và điều kiện xem lại.
- Đầu ra: bảng ít nhất bốn phép đo cần thu thập, bản ghi quyết định kiến trúc và lộ trình ba bước có điều kiện nghiệm thu; không được viện dẫn dự báo tải như số liệu đã đo.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Năm khoảng có số ngày lần lượt `1`, `31`, `32`, `0`, `-1` vì năm 2024 có ngày 29/2. Hai khoảng đầu trả `SalesSummary(3, 240_000)` và gọi reader đúng một lần với nguyên cặp ngày; ba khoảng sau phát sinh `InvalidPeriod`, số lần đọc bằng không. Các khẳng định tương ứng phải so sánh cả kết quả/lỗi lẫn danh sách lời gọi; dùng reader mới tránh tích lũy trạng thái. Fake không thực thi SQL nên vẫn cần kiểm thử tích hợp cho đơn đúng ngày `end`.

Ví dụ khẳng định kiểm thử cho Bài 1, lưu trong bộ kiểm thử của package:

```python
from datetime import date
from sales_reports.application import InvalidPeriod, SalesSummary, build_summary


class RecordingReader:
    def __init__(self):
        self.calls = []

    def read_totals(self, start, end):
        self.calls.append((start, end))
        return SalesSummary(3, 240_000)


def test_period_boundaries():
    cases = [
        ("2024-02-28", "2024-02-29", True),
        ("2024-02-01", "2024-03-03", True),
        ("2024-02-01", "2024-03-04", False),
        ("2024-03-01", "2024-03-01", False),
        ("2024-03-02", "2024-03-01", False),
    ]
    for start_text, end_text, valid in cases:
        reader = RecordingReader()
        start = date.fromisoformat(start_text)
        end = date.fromisoformat(end_text)
        if valid:
            assert build_summary(start, end, reader) == SalesSummary(3, 240_000)
            assert reader.calls == [(start, end)]
        else:
            try:
                build_summary(start, end, reader)
            except InvalidPeriod:
                pass
            else:
                raise AssertionError("Khoảng không hợp lệ phải bị từ chối")
            assert reader.calls == []
```

**Bài 2.** Chia sẻ ca sử dụng và quy tắc, không chia sẻ bằng cách chạy CLI từ HTTP. Bộ đọc dữ liệu có thể dùng lại nhưng tài nguyên phải được quản lý theo vòng đời từng đầu vào. Chiều import là `cli → application`, `web → application`, `sqlite_reader → application`; điểm khởi động ghép cả hai. Chưa có nhu cầu triển khai độc lập nên một ứng dụng có mô-đun là lựa chọn hợp lý.

| Tình huống | CLI | HTTP |
|---|---|---|
| Hợp lệ, có đơn | CSV, mã `0` | JSON cùng số liệu, `200` |
| Ngày sai hoặc khoảng ngoài 1–31 ngày | stderr, mã `2` | Lỗi đầu vào, `400` |
| Chưa đăng nhập web | Không áp dụng đăng nhập web; CLI dựa trên quyền môi trường chạy | `401`, không gọi ca sử dụng |
| Cơ sở dữ liệu lỗi | Thông báo chung, mã `3` | Thông báo chung, `500` |

Ba ca kiểm thử có thể là: (1) người đã đăng nhập, khoảng `[2025-01-01, 2025-02-01)` với fixture ở mục 4, CLI và HTTP cùng trả `2` đơn và `150000` VND; (2) người đã đăng nhập, khoảng `[2025-01-01, 2025-02-02)` bị CLI trả mã `2`, HTTP trả `400`, adapter không đọc; (3) thay adapter bằng đối tượng phát sinh `sqlite3.OperationalError`, hai đầu vào trả lỗi chung tương ứng, không lộ SQL. Bổ sung kiểm thử `401` không gọi reader để bảo vệ quyền truy cập. Các kiểm thử bao phủ giới hạn ngày, biên thời gian và chuyển lỗi, thay vì chỉ kiểm tra cùng tên hàm.

**Bài 3.** Có thể thêm worker cùng package thay vì tách ngay một dịch vụ sở hữu độc lập. Cần trạng thái bền vững, cơ chế nhận lại việc và xử lý lặp an toàn. Bản ghi tối thiểu có `job_id`, `owner_id`, tham số báo cáo, `status`, thời điểm hết hạn quyền nhận việc, số lần thử và khóa kết quả; không đặt bí mật trong payload. Đường dẫn file không được thay thế kiểm tra quyền: chỉ `user-8` hoặc chủ thể có quyền rõ ràng được tải kết quả của `job-17`.

| Chuyển trạng thái | Điều kiện |
|---|---|
| `queued → running` | Worker nhận việc nguyên tử và có quyền nhận việc còn hiệu lực |
| `running → succeeded` | Kết quả hoàn chỉnh đã công bố và bản ghi được cập nhật bởi worker còn quyền sở hữu |
| `running → queued` | Quyền nhận việc hết hạn, còn số lần thử; thu hồi quyền worker cũ trước khi giao lại |
| `running → failed` | Lỗi không thể thử lại hoặc vượt giới hạn thử đã quy định |
| `succeeded → succeeded` | Nhận thông điệp trùng chỉ xác nhận kết quả đã có, không chạy lại |

Với `job-17`, worker mới chỉ nhận sau khi quyền nhận việc cũ hết hạn. Dùng khóa kết quả ổn định theo `job_id`, ghi tệp tạm rồi công bố tệp hoàn chỉnh bằng thao tác nguyên tử **chỉ tạo nếu chưa có, không ghi đè** trên kho lưu trữ hỗ trợ điều kiện đó. Nếu tệp hoàn chỉnh đã tồn tại thì kiểm chứng và hoàn tất trạng thái thay vì tạo kết quả thứ hai; nếu chỉ có tệp tạm thì dọn/ghi lại. Cập nhật trạng thái cần kiểm tra quyền sở hữu hoặc phiên nhận việc để worker cũ không ghi đè trạng thái của worker mới; chỉ kiểm tra phiên trong Python rồi ghi vô điều kiện là chưa đủ. Kết quả được tạo từ cùng tham số và cùng mốc dữ liệu đầu vào đã cố định cho công việc; nếu dữ liệu có thể đổi giữa các lần thử thì cần ghi thêm mốc snapshot/phiên bản dữ liệu vào công việc. Cách này bảo vệ sản phẩm đầu ra, không ngầm bảo đảm mọi tác dụng phụ khác đều xử lý lặp an toàn.

Nếu dùng broker, phải xử lý khoảng hở giữa ghi dữ liệu và phát thông điệp; không coi hai lệnh liên tiếp là một giao dịch nguyên tử. Có thể ghi công việc trong cùng cơ sở dữ liệu để worker nhận trực tiếp; nếu bắt buộc broker thì dùng outbox và bộ chuyển tiếp có xử lý trùng. Chọn cách đơn giản nhất đáp ứng độ tin cậy cần có.

**Bài 4.** Cần số liệu tải, thời gian truy vấn, tài nguyên, lỗi và tần suất phải phát hành cùng nhau. Có thể thiết lập giao diện mô-đun và quyền sở hữu dữ liệu trước. Việc một thành phần có nhu cầu tài nguyên riêng đã được đo, ranh giới ổn định và có người vận hành là cơ sở tốt hơn một dự báo tăng trưởng chung chung.

| Phép đo cần thu thập | Dùng để quyết định |
|---|---|
| Phân vị thời gian của API và báo cáo theo bộ dữ liệu/tải xác định | Xác định luồng nào thật sự không đạt mục tiêu |
| Thời gian SQL, CPU, bộ nhớ và thời gian đợi khóa | Chọn tối ưu truy vấn, thực thi hay tài nguyên trước khi tách dịch vụ |
| Lỗi/timeout và thời gian phục hồi của từng thành phần | Đánh giá nhu cầu cô lập lỗi và chi phí vận hành |
| Những thay đổi buộc CLI, API, worker phát hành cùng nhau | Đánh giá hợp đồng đã đủ độc lập chưa |

Bản ghi quyết định mẫu: **Bối cảnh:** nhóm bốn người, chưa đo nút thắt và chưa có người trực cho dịch vụ mới. **Lựa chọn:** giữ nguyên khối có mô-đun, cùng phiên bản cho các đầu vào. **Đánh đổi:** chưa mở rộng từng năng lực bằng một vòng phát hành riêng, đổi lại ít điểm lỗi mạng và ít chi phí vận hành hơn. **Điều kiện xem lại:** số liệu cho thấy một năng lực vẫn không đạt mục tiêu sau tối ưu, có hợp đồng và chủ sở hữu dữ liệu rõ, đồng thời có người chịu trách nhiệm vận hành.

Lộ trình ba bước: (1) ghi chủ sở hữu mô-đun và cấm phụ thuộc ngược, nghiệm thu bằng rà soát import và kiểm thử không cần hạ tầng; (2) đo một luồng thực, tối ưu điểm nghẽn đã thấy, nghiệm thu bằng so sánh cùng tải/bộ dữ liệu; (3) chỉ làm thử việc tách một năng lực nếu điều kiện xem lại được đáp ứng, nghiệm thu bằng kiểm thử hợp đồng, kế hoạch quan sát, phục hồi và tương thích dữ liệu. Chưa đạt điều kiện thì giữ mô-đun hiện tại, không coi đó là thất bại.

</details>

## Câu hỏi tự kiểm tra

1. Độ phức tạp vốn có của bài toán khác gì độ phức tạp do triển khai? Cho một dấu hiệu để không chữa nhầm hai loại.
2. Vì sao `build_summary` gọi `SqliteSalesReader` lúc chạy nhưng không cần import lớp đó? `Protocol` có tự kiểm tra dữ liệu lúc chạy không?
3. Vì sao chuyển một tác vụ sang worker không đồng nghĩa với tách thành microservice?
4. Điều gì sai khi bắt mọi lỗi SQL rồi trả báo cáo có doanh thu bằng không?
5. Vì sao thêm `async` vào endpoint không đủ để giải quyết truy vấn đồng bộ chậm hoặc tác vụ CPU nặng?
6. Vì sao rollback mã sau khi đổi lược đồ dữ liệu chưa chắc phục hồi được ứng dụng về trạng thái cũ?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Quy tắc thực tế và lựa chọn cài đặt là hai nguồn khác nhau.** Yêu cầu tính đúng doanh thu hoặc phân quyền vẫn tồn tại dù đổi framework; một chuỗi lớp chỉ chuyển tiếp có thể được gộp mà không đổi quy tắc. Xác định điều gì còn cần nếu thay cách tổ chức mã giúp chọn mô hình hóa nghiệp vụ hay đơn giản hóa triển khai.
2. **Đối tượng được truyền vào tại điểm ghép phụ thuộc.** Ca sử dụng chỉ cần hợp đồng `read_totals` nên adapter có thể được thay bằng fake mà không import ngược vào ca sử dụng. `Protocol` hỗ trợ kiểm tra kiểu tĩnh, không tự xác thực mọi đầu vào/kết quả lúc chạy; vẫn cần kiểm tra hợp lệ và kiểm thử.
3. **Tiến trình thực thi khác ranh giới sở hữu và phát hành.** Worker có thể dùng cùng package, mô hình dữ liệu và phiên bản với web. Một dịch vụ độc lập cần hợp đồng, quyền sở hữu dữ liệu, triển khai và vận hành độc lập có lý do; thêm hàng đợi không tự tạo những thuộc tính ấy.
4. **Thất bại bị biến thành dữ liệu hợp lệ giả.** Không có đơn là kết quả nghiệp vụ `0,0`; lỗi SQL nghĩa là không tính được kết quả. Phải ánh xạ lỗi hạ tầng sang thông báo/mã thất bại thích hợp và lưu chẩn đoán an toàn, không trả một con số khiến người dùng ra quyết định sai.
5. **Mô hình thực thi phải phù hợp nút thắt.** Driver đồng bộ vẫn chặn event loop nếu gọi trực tiếp; CPU nặng không tự nhường tài nguyên chỉ vì hàm được khai báo `async`. Đo trước, dùng I/O async hoặc cơ chế chuyển phần đồng bộ phù hợp, và cân nhắc tiến trình/worker cho CPU khi cần.
6. **Mã cũ có thể không hiểu dữ liệu mới.** Việc bỏ cột hoặc chuyển dữ liệu không được đảo ngược tự động khi đổi phiên bản ứng dụng. Cần kế hoạch tương thích từng bước, kiểm chứng di chuyển và khôi phục dữ liệu; không hứa rollback chỉ dựa trên khả năng triển khai lại mã cũ.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ đầu vào, đầu ra, chủ sở hữu dữ liệu và mục tiêu chất lượng đo được của từng luồng quan trọng.
- [ ] Chọn cách tổ chức nhỏ nhất đáp ứng các ràng buộc đã biết; mỗi tầng/dịch vụ mới có lý do cụ thể được ghi lại.
- [ ] Ca sử dụng không import framework web hoặc adapter SQL; sơ đồ phụ thuộc khớp với import thực tế.
- [ ] CLI, API và worker dùng chung quy tắc khoảng ngày; kiểm thử xác nhận 1 và 31 ngày được nhận, 0, âm và 32 ngày bị từ chối.
- [ ] Kiểm thử tích hợp xác nhận biên `[start, end)`, đơn chưa thanh toán, dữ liệu tháng nhuận và tập kết quả rỗng.
- [ ] Kết nối/tài nguyên có một nơi sở hữu vòng đời; import package không tự mở mạng hoặc cơ sở dữ liệu.
- [ ] Lỗi đầu vào, lỗi hạ tầng và kết quả rỗng được phân biệt; phản hồi không lộ traceback, SQL nhạy cảm hoặc bí mật.
- [ ] Nếu có tác vụ nền, kiểm chứng giao lại cùng mã việc, worker chết giữa chừng, quyền tải file và phục hồi trạng thái bền vững.
- [ ] Bản đóng gói được kiểm tra từ môi trường sạch; mọi thay đổi hợp đồng/lược đồ có phương án tương thích và phục hồi được kiểm chứng.
- [ ] Thu thập thời lượng, loại lỗi và số liệu nút thắt trước/sau thay đổi; bản ghi quyết định có điều kiện xem lại và người chịu trách nhiệm vận hành.

## Kết luận

Kiến trúc tốt không được nhận diện bằng số tầng hoặc tên mẫu thiết kế. Nó giúp quy tắc có nơi sở hữu, phụ thuộc có thể nhìn thấy, lỗi có thể chẩn đoán và thay đổi có thể kiểm chứng.

Với ứng dụng Python, hãy bắt đầu từ cách tổ chức nhỏ nhất vẫn giữ được các trách nhiệm quan trọng. Tách khi xuất hiện một áp lực cụ thể; đo trước khi phân tán; bảo vệ ranh giới bằng kiểm thử và cách phát hành. Mục tiêu là khả năng tiến hóa của ứng dụng, không phải đạt đến một sơ đồ kiến trúc được xem là “cao cấp” hơn.

## Tài liệu tham khảo

- [Python Tutorial — Modules](https://docs.python.org/3/tutorial/modules.html): Tra cách tổ chức mô-đun/package, import và điểm chạy `__main__` khi chuyển từ script sang gói có ranh giới rõ.
- [Python typing — Protocol](https://docs.python.org/3/library/typing.html#typing.Protocol): Tra hợp đồng kiểu cấu trúc, giới hạn của type hint và cách mô tả cổng nhỏ giữa ca sử dụng với adapter.
- [Python sqlite3](https://docs.python.org/3/library/sqlite3.html): Tra tham số truy vấn, kết nối URI, giao dịch và vòng đời kết nối; lưu ý context manager giao dịch không tự đóng kết nối.
- [Python Packaging User Guide — Packaging Python Projects](https://packaging.python.org/en/latest/tutorials/packaging-projects/): Tra cấu trúc gói, `pyproject.toml` và quy trình đóng gói để kiểm chứng một quyết định kiến trúc có thể phát hành thực tế.
