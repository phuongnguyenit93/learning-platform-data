# Quản lý đường dẫn đa nền tảng bằng `pathlib`

> **Trọng tâm bài học:** Dùng `Path` để biểu diễn và thao tác đường dẫn nhất quán trong CLI, dịch vụ web và tác vụ nền mà không ghép chuỗi theo hệ điều hành. **Nguyên tắc cốt lõi:** Xác định gốc đường dẫn và chính sách truy cập trước khi đọc/ghi; một đối tượng đường dẫn hợp lệ không chứng minh tệp tồn tại, có quyền truy cập hay nằm trong phạm vi an toàn.

## Mục tiêu học tập

- Phân biệt `Path`, `PurePosixPath` và `PureWindowsPath` để chọn đúng lớp cho thao tác cục bộ hoặc phân tích metadata.
- Xây dựng, tách và biến đổi tên đường dẫn bằng `/`, `parent`, `suffix`, `with_name()` mà không nhầm với thay đổi trên đĩa.
- Thiết kế chính sách thư mục gốc rõ ràng cho CLI, dịch vụ WSGI/ASGI và worker, không phụ thuộc ngầm vào thư mục làm việc.
- Áp dụng `resolve()`, kiểm tra quan hệ cha con và xử lý ngoại lệ để kiểm soát phạm vi đọc tệp.
- Tạo báo cáo UTF-8 có thứ tự ổn định, không ghi đè ngoài ý muốn và kiểm chứng hành vi bằng thư mục tạm.

Một ứng dụng Python thường phải tìm tệp cấu hình, đọc dữ liệu đầu vào, tạo thư mục kết quả và chuyển đường dẫn cho thư viện khác. Đoạn mã chạy được trên máy cá nhân có thể hỏng khi chuyển sang Windows, chạy từ một thư mục khác hoặc triển khai thành dịch vụ web trong container. Nguyên nhân thường nằm ở cách ứng dụng xác định vị trí tệp, không nằm ở thao tác đọc hay ghi.

`pathlib` thuộc thư viện chuẩn, cung cấp đối tượng đường dẫn thay cho việc tự nối và cắt chuỗi. Bài học tập trung vào việc dùng công cụ này trong ứng dụng dòng lệnh, dịch vụ WSGI/ASGI và tác vụ nền: chọn thư mục gốc rõ ràng, thao tác với tệp có kiểm soát và tránh phụ thuộc ngầm vào môi trường chạy.

Các ví dụ sử dụng Python 3.10 trở lên. Đường dẫn minh họa không mặc định phải tồn tại, trừ những ví dụ có thao tác tạo tệp hoặc thư mục.

## 1. Đường dẫn là một đối tượng có cấu trúc

### 1.1. Vì sao không nên tự ghép chuỗi?

Cách làm sau trộn lẫn dữ liệu với quy tắc phân cách thư mục:

```python
folder = "data"
filename = "orders.csv"
path = folder + "/" + filename
```

Dấu `/` có thể được nhiều API Windows chấp nhận, nhưng ứng dụng vẫn dễ mắc lỗi khi tự xử lý ổ đĩa, thư mục cha, tên tệp hoặc dấu phân cách ở đầu và cuối chuỗi. Nối thêm một dấu `\\` cũng không giải quyết được mô hình đường dẫn của mọi hệ điều hành.

Với `pathlib`, hãy diễn đạt từng thành phần:

```python
from pathlib import Path

folder = Path("data")
source = folder / "incoming" / "orders.csv"
report = Path("reports", "daily", "summary.csv")

print(source)
print(report)
```

Toán tử `/` ở đây ghép các thành phần đường dẫn. `Path` dùng kiểu đường dẫn của hệ điều hành đang chạy: thường là `PosixPath` trên Linux/macOS và `WindowsPath` trên Windows. Chuỗi hiển thị vì thế có thể khác dấu phân cách giữa hai máy, trong khi mã nguồn vẫn giữ nguyên.

Tạo đối tượng `Path` **chưa tạo tệp, chưa tạo thư mục và chưa kiểm tra sự tồn tại**. Đây chỉ là cách biểu diễn vị trí. Chỉ những lời gọi như `mkdir()`, `read_text()` hay `stat()` mới thực hiện thao tác tương ứng với hệ thống tệp.

### 1.2. Đối tượng mới không đồng nghĩa với thao tác đổi tên

```python
from pathlib import Path

source = Path("data") / "orders.csv"
preview = source.with_name("orders-preview.csv")

print(source.name)   # orders.csv
print(preview.name)  # orders-preview.csv
```

`with_name()` trả về đường dẫn mới; nó không sửa `source` và không đổi tên tệp trên đĩa. Tương tự, ghép bằng `/` hay gọi `with_suffix()` chỉ tạo biểu diễn mới. Muốn đổi tên trên đĩa phải gọi thao tác riêng như `rename()`.

Sự phân biệt này giúp tránh nhầm lẫn giữa hai nhóm công việc:

| Công việc | Ví dụ | Cần truy cập hệ thống tệp? |
|---|---|---|
| Ghép, tách thành phần | `path.name`, `path.parent`, `path / "child"` | Không |
| Biến đổi biểu diễn | `path.with_name("new.csv")` | Không |
| Kiểm tra thông tin thực tế | `path.stat()`, `path.is_file()` | Có |
| Thay đổi dữ liệu trên đĩa | `path.mkdir()`, `path.write_text("ok", encoding="utf-8")` | Có |
| Phân giải đường dẫn thực | `path.resolve()` | Có thể phải truy cập hệ thống tệp để xử lý liên kết |

## 2. Chọn `Path` hay `PurePath`

`Path` phù hợp khi ứng dụng thao tác với hệ thống tệp của máy đang chạy. Các lớp đường dẫn thuần túy phù hợp khi chỉ cần phân tích cú pháp của một hệ điều hành, không truy cập tệp.

```python
from pathlib import Path, PurePosixPath, PureWindowsPath

local_file = Path("data") / "orders.csv"
linux_example = PurePosixPath("/srv/app/data/orders.csv")
windows_example = PureWindowsPath(r"C:\app\data\orders.csv")

assert linux_example.name == "orders.csv"
assert windows_example.name == "orders.csv"
assert windows_example.drive == "C:"
```

Có thể dùng `PureWindowsPath` trên Linux để phân tích một đường dẫn Windows xuất hiện trong tệp nhập liệu. Điều đó không giúp Linux đọc ổ `C:`. Các lớp đường dẫn thuần túy không có những thao tác như `read_text()` hay `mkdir()`.

Điểm cần nhớ khi nhận dữ liệu từ bên ngoài:

- `Path(r"C:\data\orders.csv")` trên Linux không tự nhận đây là đường dẫn tuyệt đối kiểu Windows. Dấu `\\` có thể trở thành ký tự bình thường trong tên.
- Một đường dẫn trong metadata của máy khác cần được phân tích theo định dạng đã thỏa thuận. Không đoán định dạng chỉ từ môi trường hiện tại.
- Đường dẫn tuyệt đối của máy nguồn thường không có ý nghĩa trên máy đích. Khi trao đổi dữ liệu giữa các hệ thống, ưu tiên mã định danh hoặc đường dẫn tương đối theo quy ước chung.
- Đường dẫn hệ thống tệp không phải URL. Không dùng `Path("https://example.com/data")` để ghép địa chỉ HTTP.

## 3. Ghép đường dẫn và đọc các thành phần

### 3.1. Ghép theo từng tầng

```python
from pathlib import Path

root = Path("workspace")
input_dir = root / "input"
output_dir = root / "output"
source = input_dir / "orders.csv"

same_source = root.joinpath("input", "orders.csv")
assert same_source == source
```

`/` ngắn gọn khi cấu trúc cố định; `joinpath()` tiện khi các thành phần đã có trong danh sách:

```python
segments = ["reports", "2025", "quarter-1"]
report_dir = Path("workspace").joinpath(*segments)
```

Nếu một thành phần phía sau là **đường dẫn tuyệt đối đầy đủ**, nó có thể thay thế phần gốc đã ghép trước đó. Không coi phép ghép là biện pháp giới hạn vị trí truy cập:

```python
from pathlib import PurePosixPath

base = PurePosixPath("/srv/app/data")
assert base / "/tmp/result.csv" == PurePosixPath("/tmp/result.csv")
```

Trên Windows còn có đường dẫn theo ổ đĩa và đường dẫn bắt đầu từ gốc của ổ hiện tại. Cần xác nhận quy ước đầu vào, không chỉ tìm chuỗi `..` hoặc bỏ một dấu `/` ở đầu.

### 3.2. Tách tên và phần mở rộng

```python
from pathlib import Path

archive = Path("exports") / "orders.backup.tar.gz"

assert archive.name == "orders.backup.tar.gz"
assert archive.parent == Path("exports")
assert archive.suffix == ".gz"
assert archive.stem == "orders.backup.tar"
assert archive.suffixes == [".backup", ".tar", ".gz"]

text_version = archive.with_suffix(".txt")
assert text_version.name == "orders.backup.tar.txt"
```

`with_suffix()` chỉ thay phần mở rộng cuối, không thay toàn bộ chuỗi phần mở rộng. Nếu nghiệp vụ cần biến `orders.backup.tar.gz` thành `orders.zip`, ứng dụng phải xác định rõ quy tắc đặt tên rồi dùng `with_name()`.

Các thuộc tính hữu ích khác:

- `parts`: tuple chứa các thành phần đường dẫn theo quy tắc của lớp đang dùng.
- `parents`: các đường dẫn cha, đi từ gần đến xa.
- `anchor`: phần neo, có thể chứa gốc hoặc ổ đĩa tùy hệ điều hành.
- `is_absolute()`: kiểm tra đường dẫn đã có đủ phần gốc theo quy tắc hệ điều hành hay chưa.

Không dùng việc có phần mở rộng làm bằng chứng rằng một đường dẫn là tệp. Thư mục có thể chứa dấu chấm trong tên; tệp cũng có thể không có phần mở rộng. Muốn biết đối tượng thực tế là tệp hay thư mục, dùng `is_file()` hoặc `is_dir()` và vẫn xử lý lỗi khi thực hiện thao tác tiếp theo.

## 4. Đường dẫn tương đối phải có điểm xuất phát rõ ràng

### 4.1. Thư mục làm việc không phải thư mục chứa mã nguồn

```python
from pathlib import Path

print(Path.cwd())
source = Path("data") / "orders.csv"
```

`source` được hiểu tương đối với **thư mục làm việc hiện tại của tiến trình**. Nó không tự động tính từ tệp `.py` chứa đoạn mã này. IDE, terminal, trình chạy kiểm thử, dịch vụ hệ thống và máy chủ web có thể khởi động chương trình từ các thư mục khác nhau.

Một lỗi triển khai điển hình:

1. Lập trình viên chạy ứng dụng từ thư mục dự án nên `data/settings.json` được tìm thấy.
2. Dịch vụ được khởi động từ một thư mục khác.
3. Cùng đường dẫn đó trỏ đến vị trí mới và gây `FileNotFoundError`.

Thay vì rải các đường dẫn tương đối trong nhiều hàm, hãy chọn gốc một lần ở biên ứng dụng rồi truyền đường dẫn vào phần xử lý.

Luồng quyết định sau áp dụng cho thao tác đọc dữ liệu đã có; nhánh ghi đầu ra mới cần dùng chính sách tạo mới ở mục 6 thay vì yêu cầu chính tệp đích tồn tại:

```mermaid
flowchart TD
    A["Nhận cấu hình hoặc tham số CLI"] --> B["Chọn gốc và quy ước đường dẫn"]
    B --> C["Tạo Path và ghép thành phần"]
    C --> D["Phân giải nguồn bằng resolve với strict=True"]
    D --> E{"Nguồn đúng loại và đúng phạm vi?"}
    E -->|Có| F["Mở và đọc với encoding đã chọn"]
    E -->|Không| G["Báo lỗi phù hợp, không xử lý dữ liệu"]
    D -->|Lỗi hệ thống tệp| G
    F --> H["Trả kết quả và đóng tài nguyên"]
    F -->|Lỗi đọc hoặc giải mã| G
```

Kiểm tra phạm vi và loại nguồn là một lớp bảo vệ, không thay thế việc bắt lỗi khi mở tệp. Giữa hai bước, dữ liệu trên đĩa vẫn có thể thay đổi; dịch vụ phải giới hạn quyền sửa cây thư mục từ bên không tin cậy.

### 4.2. Ba chính sách chọn gốc thường dùng

| Chính sách | Phù hợp với | Lưu ý |
|---|---|---|
| Theo thư mục làm việc | Công cụ dòng lệnh thao tác trên thư mục người dùng chọn | Cần ghi rõ trong hướng dẫn CLI |
| Theo cấu hình hoặc biến môi trường | Dữ liệu vận hành của web service, worker, container | Nên yêu cầu đường dẫn tuyệt đối hoặc công bố rõ gốc cho giá trị tương đối |
| Theo vị trí tệp mã nguồn | Một script và dữ liệu đi kèm trong cây thư mục đã kiểm soát | Không mặc định thư mục mã nguồn có quyền ghi hoặc tồn tại như thư mục thường sau đóng gói |

Ví dụ dùng thư mục chứa script, khi tệp được bố trí cạnh mã nguồn một cách có chủ đích:

```python
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
TEMPLATE_FILE = SCRIPT_DIR / "templates" / "report.txt"
```

`__file__` không có sẵn trong mọi môi trường tương tác, ví dụ một số phiên notebook hoặc REPL. Khi phân phối tài nguyên bên trong package, nên dùng `importlib.resources` thay vì giả định luôn có một tệp vật lý cạnh `__file__`. Dữ liệu do người dùng tạo ra cần thư mục ghi riêng, không đặt mặc định vào nơi cài package.

Ví dụ một dịch vụ yêu cầu biến môi trường chứa đường dẫn tuyệt đối:

```python
import os
from pathlib import Path


def configured_data_dir() -> Path:
    raw = os.environ.get("APP_DATA_DIR")
    if not raw or not raw.strip():
        raise ValueError("Phải cấu hình APP_DATA_DIR")

    root = Path(raw).expanduser()
    if not root.is_absolute():
        raise ValueError("APP_DATA_DIR phải là đường dẫn tuyệt đối")

    return root.resolve()
```

Thư mục này có được tự tạo hay phải được cấp sẵn là quyết định triển khai. Không tự tạo thư mục khi một lỗi cấu hình lẽ ra phải làm ứng dụng dừng ngay.

Với máy chủ WSGI/ASGI và tác vụ nền, không dùng `os.chdir()` trong lúc xử lý yêu cầu để “sửa” đường dẫn. Thư mục làm việc là trạng thái dùng chung của tiến trình; thay đổi nó có thể làm những yêu cầu hoặc tác vụ khác đọc nhầm vị trí.

## 5. Mở rộng và phân giải đường dẫn đúng mục đích

### 5.1. `expanduser()` không mở rộng biến môi trường

```python
from pathlib import Path

home_file = Path("~/app-data/settings.json").expanduser()
literal_file = Path("$APP_DATA_DIR/settings.json")
```

`expanduser()` mở rộng ký hiệu thư mục nhà như `~` theo môi trường người chạy. `Path` không tự thay `$APP_DATA_DIR` hay `%APP_DATA_DIR%` bằng giá trị biến môi trường. Ví dụ ở trên, `literal_file` vẫn chứa tên thành phần theo chuỗi được cung cấp.

Nếu cấu hình lấy từ biến môi trường, đọc biến đó một cách tường minh rồi tạo `Path`, như ví dụ ở phần trước. Cũng không mặc định thư mục nhà của tài khoản chạy dịch vụ giống thư mục nhà của lập trình viên.

### 5.2. `resolve()` và tính tồn tại

```python
from pathlib import Path

root = Path("workspace").resolve()
future_report = (root / "reports" / "summary.csv").resolve()
```

`resolve()` tạo đường dẫn tuyệt đối, xử lý `..` và phân giải liên kết tượng trưng khi có thể. Mặc định `strict=False`, nên phần cuối chưa tồn tại vẫn có thể được giữ lại trong kết quả. Vì vậy, có được một đường dẫn sau `resolve()` **không chứng minh tệp tồn tại** hoặc có thể đọc được.

Khi một đầu vào bắt buộc phải tồn tại:

```python
source = Path("input.csv").resolve(strict=True)
```

Nếu đường dẫn không tồn tại, lời gọi này phát sinh `FileNotFoundError`. Các lỗi hệ thống tệp khác vẫn cần được xử lý theo ngữ cảnh. Với đường dẫn đầu ra chưa tạo, thường không dùng `strict=True` cho chính tệp đầu ra.

Phân giải không đồng nghĩa với “cắt bỏ `..` bằng chuỗi”. Liên kết tượng trưng có thể thay đổi vị trí thực tế mà một đường dẫn trỏ tới. Đây là lý do các kiểm tra về phạm vi truy cập phải xét đến ngữ nghĩa hệ thống tệp, không chỉ hình thức chuỗi.

### 5.3. `relative_to()` dùng để biểu diễn quan hệ cha con

```python
from pathlib import Path

root = Path("reports")
report = root / "daily" / "summary.csv"

relative = report.relative_to(root)
assert relative == Path("daily") / "summary.csv"
assert report.is_relative_to(root)
```

`relative_to()` trả về phần đường dẫn nằm dưới gốc cho trước. Nếu không có quan hệ đó theo biểu diễn đường dẫn, phương thức phát sinh `ValueError`. Nó không phải hàm tính mọi đường đi từ vị trí này sang vị trí khác bằng cách tự thêm `..`.

`relative_to()` và `is_relative_to()` không tự truy cập hệ thống tệp để phát hiện liên kết tượng trưng. Khi cần xét vị trí thực, phân giải gốc và đích trước rồi mới so sánh. Đồng thời bảo đảm hai bên cùng là đường dẫn tuyệt đối hoặc cùng được xây dựng theo một gốc nhất quán.

## 6. Tạo thư mục, đọc và ghi tệp

### 6.1. Tạo đúng thư mục cha

```python
from pathlib import Path

report = Path("workspace") / "reports" / "summary.txt"
report.parent.mkdir(parents=True, exist_ok=True)
report.write_text("Tổng số đơn: 12\n", encoding="utf-8")
```

- `parents=True`: tạo cả những thư mục cha còn thiếu.
- `exist_ok=True`: chấp nhận trường hợp thư mục đích đã tồn tại.
- Nếu vị trí đó là một tệp thay vì thư mục, thao tác vẫn lỗi.
- Hai tùy chọn này không cấp thêm quyền truy cập và không vượt qua hệ thống tệp chỉ đọc.

Nên tạo thư mục dữ liệu ở bước khởi động hoặc trong một thao tác nghiệp vụ rõ ràng. Tránh tạo thư mục chỉ do import một module, vì import có thể xảy ra trong kiểm thử, công cụ quản trị hay tiến trình worker.

### 6.2. Khai báo encoding và giới hạn lượng dữ liệu đọc

```python
text = report.read_text(encoding="utf-8")
payload = Path("logo.bin").read_bytes()
```

Khai báo `encoding="utf-8"` giúp tránh phụ thuộc vào encoding mặc định của máy. Với dữ liệu nhị phân, dùng `read_bytes()` và `write_bytes()`; không giải mã tùy tiện thành văn bản.

`read_text()` và `read_bytes()` nạp toàn bộ nội dung vào bộ nhớ. Với tệp lớn, dùng `open()` và xử lý từng phần:

```python
from pathlib import Path

source = Path("input") / "events.log"

with source.open("r", encoding="utf-8") as stream:
    for line in stream:
        if "ERROR" in line:
            print(line.rstrip("\n"))
```

Các phương thức đọc/ghi ngắn gọn tự đóng tệp sau thao tác; khi dùng `open()`, khối `with` bảo đảm đóng tài nguyên kể cả khi có ngoại lệ.

### 6.3. Chọn chế độ ghi theo yêu cầu

`write_text()` và `write_bytes()` ghi đè nội dung tệp đã tồn tại. Không dùng chúng khi yêu cầu là “chỉ tạo mới, không được ghi đè”.

```python
from pathlib import Path

receipt = Path("output") / "receipt.txt"
receipt.parent.mkdir(parents=True, exist_ok=True)

with receipt.open("x", encoding="utf-8", newline="\n") as stream:
    stream.write("Đã tiếp nhận yêu cầu\n")
```

Chế độ `x` tạo mới và phát sinh `FileExistsError` nếu đích đã tồn tại. Cách này tốt hơn việc `exists()` rồi mới mở chế độ `w`, vì tệp có thể xuất hiện trong khoảng giữa hai thao tác.

`newline="\n"` giữ quy ước xuống dòng LF khi ghi văn bản trong ví dụ. Nếu định dạng hoặc thư viện có quy tắc riêng, tuân theo quy tắc đó. Chẳng hạn, mô-đun `csv` thường được dùng với tệp mở bằng `newline=""` để chính mô-đun xử lý xuống dòng.

## 7. Duyệt thư mục và tìm tệp

### 7.1. Duyệt trực tiếp và tìm theo mẫu

```python
from pathlib import Path

input_dir = Path("workspace") / "input"

for entry in input_dir.iterdir():
    print(entry.name, "file" if entry.is_file() else "other")

for source in sorted(input_dir.glob("*.csv")):
    if source.is_file():
        print("CSV ở cấp hiện tại:", source.name)

for source in sorted(input_dir.rglob("*.csv")):
    if source.is_file():
        print("CSV trong cây thư mục:", source.relative_to(input_dir))
```

- `iterdir()` duyệt các mục con trực tiếp.
- `glob("*.csv")` tìm theo mẫu trong phạm vi được mô tả bởi mẫu.
- `rglob("*.csv")` tìm đệ quy trong cây thư mục.
- Không dựa vào thứ tự tự nhiên của kết quả để quyết định thứ tự xử lý.

`glob()` có thể khớp cả thư mục mang tên kết thúc bằng `.csv`; `is_file()` làm rõ yêu cầu nghiệp vụ. Mức độ phân biệt hoa thường của mẫu còn phụ thuộc nền tảng và hệ thống tệp. Không giả định `*.csv` luôn tìm thấy cả `ORDERS.CSV` trên mọi máy.

Nếu cần quy tắc phần mở rộng không phân biệt hoa thường cho một thư mục:

```python
csv_files = sorted(
    (
        entry
        for entry in input_dir.iterdir()
        if entry.is_file() and entry.suffix.casefold() == ".csv"
    ),
    key=lambda entry: entry.name,
)
```

Với cây thư mục rất lớn, cân nhắc chi phí quét và bộ nhớ. Việc đưa kết quả duyệt vào `sorted()` thu thập toàn bộ kết quả trước khi xử lý. Không quét đệ quy thư mục gốc của container hoặc thư mục người dùng chỉ để tìm một tệp đã có đường dẫn cấu hình.

### 7.2. Thông tin tệp chỉ là ảnh chụp tại thời điểm kiểm tra

```python
size = source.stat().st_size
print("Kích thước:", size, "byte")
```

Giữa lúc liệt kê, kiểm tra và đọc, tiến trình khác có thể xóa, đổi tên hoặc thay nội dung tệp. `is_file()` trả về đúng ở một thời điểm không bảo đảm thao tác `open()` tiếp theo thành công. Cần xử lý lỗi ở chính thao tác sử dụng tệp, đặc biệt trong thư mục trao đổi giữa nhiều worker.

## 8. Đổi tên, di chuyển và xóa có chủ đích

```python
from pathlib import Path

source = Path("output") / "draft.txt"
target = source.with_name("final.txt")

# Chỉ gọi khi đã quyết định đổi tên tệp trên đĩa.
# moved = source.rename(target)
```

Trong ví dụ, dòng thực hiện thao tác được để chú thích để người học không vô tình đổi dữ liệu khi chỉ khảo sát đường dẫn.

Những khác biệt cần biết:

| Thao tác | Ý nghĩa và giới hạn |
|---|---|
| `with_name()` | Tạo đối tượng đường dẫn mới, không đổi tên trên đĩa |
| `rename()` | Đổi tên hoặc di chuyển trong giới hạn hệ thống tệp; hành vi khi đích tồn tại có thể khác giữa hệ điều hành |
| `replace()` | Thay thế đích hiện có khi hệ điều hành cho phép; vẫn có thể lỗi vì quyền, loại đối tượng hoặc khác hệ thống tệp |
| `unlink()` | Xóa tệp hoặc chính liên kết tượng trưng, không xóa thư mục như một cây |
| `rmdir()` | Xóa thư mục rỗng |

Không coi `rename()` là phép “tạo đích nếu chưa có” đa nền tảng. Nếu dữ liệu đích không được phép bị thay thế, cần một quy trình tạo độc quyền hoặc cơ chế điều phối phù hợp, không dựa vào việc thử trên một hệ điều hành.

`pathlib` không thay thế mọi công cụ quản lý tệp. Sao chép tệp thường dùng `shutil.copy2()`; di chuyển có thể qua nhiều hệ thống tệp thường dùng `shutil.move()`. Những hàm này nhận `Path`, không cần chuyển sang chuỗi trước. Xóa cây bằng `shutil.rmtree()` là thao tác phá hủy dữ liệu, chỉ thực hiện trên thư mục được kiểm soát và đã xác nhận đúng phạm vi.

Với tệp cấu hình hoặc báo cáo cần tránh để người đọc nhìn thấy trạng thái ghi dở, có thể ghi vào tệp tạm trong cùng thư mục rồi dùng `replace()` để công bố kết quả. Tuy nhiên:

- Phải quản lý việc dọn tệp tạm khi có lỗi.
- Thao tác thay tên không đồng nghĩa với khóa giữa nhiều tiến trình ghi.
- Không mặc định có thể thay thế qua hai hệ thống tệp khác nhau.
- Tính nguyên tử của thao tác công bố và độ bền dữ liệu khi mất điện là hai yêu cầu khác nhau.

Ứng dụng có nhiều web worker hoặc background worker cần chính sách đồng thời rõ ràng, chẳng hạn tên đầu ra duy nhất theo mã công việc hoặc một cơ chế khóa phù hợp. Dùng `Path` không tự giải quyết tranh chấp ghi.

## 9. Đường dẫn từ người dùng và giới hạn thư mục truy cập

Một endpoint tải xuống có thể nhận tên tệp từ URL, hoặc CLI có thể nhận một đường dẫn từ tham số. Phép ghép sau không tạo ra vùng an toàn:

```python
candidate = data_root / user_value
```

`user_value` có thể chứa `..`, là đường dẫn tuyệt đối hoặc đi qua liên kết tượng trưng dẫn ra ngoài `data_root`. Kiểm tra `str(candidate).startswith(str(data_root))` cũng sai: `/srv/data-old` có thể bắt đầu bằng chuỗi `/srv/data` nhưng không nằm trong thư mục đó.

### 9.1. Khi chỉ cần một tên tệp, giới hạn đầu vào ngay từ mô hình

Nếu nghiệp vụ chỉ cho chọn báo cáo, phương án dễ kiểm soát hơn là nhận mã báo cáo rồi ánh xạ sang một tên tệp do ứng dụng quản lý. Không cho người dùng gửi nguyên đường dẫn hệ thống tệp nếu không cần thiết.

Khi cho phép tên tệp do người dùng đặt, cần quy định riêng về dấu phân cách, ký tự điều khiển, độ dài, tên đặc biệt và va chạm sau chuẩn hóa. `Path.name` chỉ tách tên theo quy tắc của nền tảng hiện tại; nó không phải bộ kiểm tra tên tệp đa nền tảng và không thay thế chính sách đầu vào.

### 9.2. Ví dụ kiểm tra một đường dẫn tương đối dưới gốc tin cậy

Hàm sau minh họa kiểm tra vị trí đã phân giải, với đầu vào dùng cú pháp đường dẫn của hệ điều hành đang chạy:

```python
from pathlib import Path


def existing_file_under(root: Path, user_path: str) -> Path:
    if not user_path or not user_path.strip():
        raise ValueError("Đường dẫn không được rỗng")

    trusted_root = root.resolve(strict=True)
    if not trusted_root.is_dir():
        raise NotADirectoryError(trusted_root)

    requested = Path(user_path)
    # Trên Windows, drive/anchor còn loại các dạng như C:foo hoặc \foo.
    if requested.is_absolute() or requested.drive or requested.anchor:
        raise ValueError("Chỉ chấp nhận đường dẫn tương đối")

    candidate = (trusted_root / requested).resolve(strict=True)
    try:
        candidate.relative_to(trusted_root)
    except ValueError as exc:
        raise ValueError("Đường dẫn vượt ngoài thư mục cho phép") from exc

    if not candidate.is_file():
        raise ValueError("Đích không phải tệp thông thường")

    return candidate
```

Hàm loại đích nằm ngoài gốc sau khi xử lý `..` và liên kết tượng trưng. Nó có thể phát sinh lỗi như `FileNotFoundError` hoặc `PermissionError`; lớp gọi phải chuyển thành thông báo phù hợp thay vì trả toàn bộ đường dẫn nội bộ cho người dùng web.

**Giới hạn quan trọng:** kiểm tra xong rồi mở tệp là hai thời điểm khác nhau. Nếu bên không tin cậy có quyền thay đổi thư mục hoặc liên kết giữa hai thời điểm, vẫn có rủi ro thay đích. Hàm này không phải sandbox và không bảo đảm chống tranh chấp kiểu kiểm tra trước, sử dụng sau. Với môi trường đối kháng, cần thêm quyền hệ điều hành, cô lập thư mục và cách mở tệp an toàn phù hợp nền tảng. Giới hạn quyền ghi của bên ngoài là điều kiện quan trọng ngay cả khi kiểm tra đường dẫn đã đúng.

## 10. Ví dụ hoàn chỉnh: CLI tổng hợp tệp văn bản

Xét một công cụ nhận thư mục đầu vào từ người vận hành, đếm số dòng của các tệp `.txt` ở cấp trực tiếp rồi tạo báo cáo CSV. Quy ước của công cụ:

- Giá trị tương đối của tham số được tính từ thư mục làm việc lúc khởi động.
- Đầu vào phải là thư mục đã tồn tại.
- Chỉ xử lý tệp văn bản UTF-8 có phần mở rộng `.txt`, không quét đệ quy.
- Báo cáo phải là tệp mới. Nếu đích đã tồn tại, công cụ báo lỗi thay vì ghi đè.
- Ví dụ dành cho thư mục do người vận hành tin cậy quản lý, không thay thế cơ chế tiếp nhận tệp không tin cậy của dịch vụ web.

Cây dữ liệu minh họa:

```text
workspace/
    inbox/
        a.txt
        b.TXT
        notes.csv
    reports/
```

Nội dung đầu vào:

```text
# a.txt có hai dòng văn bản:
Xin chào
Python

# b.TXT có một dòng văn bản:
Pathlib
```

Các dòng bắt đầu bằng `#` ở trên chỉ giải thích ví dụ, không phải nội dung cần ghi vào hai tệp. Kết quả mong đợi là hai mục: `a.txt` có 2 dòng và `b.TXT` có 1 dòng; `notes.csv` bị bỏ qua.

Mã của công cụ:

```python
import argparse
import csv
from pathlib import Path


def list_text_files(input_dir: Path) -> list[Path]:
    return sorted(
        (
            entry
            for entry in input_dir.iterdir()
            if entry.is_file() and entry.suffix.casefold() == ".txt"
        ),
        key=lambda entry: entry.name,
    )


def count_lines(source: Path) -> int:
    with source.open("r", encoding="utf-8") as stream:
        return sum(1 for _ in stream)


def create_report(input_dir: Path, output: Path) -> int:
    input_dir = input_dir.expanduser().resolve(strict=True)
    if not input_dir.is_dir():
        raise NotADirectoryError(input_dir)

    # strict=False vì tệp đầu ra chưa tồn tại là trường hợp hợp lệ.
    output = output.expanduser().resolve()

    # Hoàn tất đọc đầu vào trước khi tạo báo cáo.
    rows = [
        (source.name, count_lines(source))
        for source in list_text_files(input_dir)
    ]

    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["filename", "line_count"])
        writer.writerows(rows)

    return len(rows)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Đếm số dòng các tệp TXT và tạo báo cáo CSV mới."
    )
    parser.add_argument("input_dir", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    try:
        processed = create_report(args.input_dir, args.output)
    except (OSError, UnicodeError, ValueError) as exc:
        parser.exit(1, f"Không tạo được báo cáo: {exc}\n")

    print(f"Đã ghi báo cáo cho {processed} tệp.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Giả sử mã được lưu thành `line_report.py`, chạy từ thư mục chứa `workspace`:

```text
python line_report.py workspace/inbox workspace/reports/line-counts.csv
```

Báo cáo có nội dung logic:

```csv
filename,line_count
a.txt,2
b.TXT,1
```

Các lựa chọn đáng chú ý:

1. `argparse` tạo `Path` ngay tại biên vào. Hàm nghiệp vụ nhận đối tượng đường dẫn, không tự ghép chuỗi.
2. `resolve()` làm rõ đường dẫn trước khi thao tác; không đổi thư mục làm việc toàn cục.
3. Danh sách nguồn được chọn và đọc trước khi tạo báo cáo, nên không vô tình đọc chính tệp đầu ra mới tạo.
4. `encoding="utf-8"` và tham số `newline` công bố quy ước văn bản.
5. Chế độ `x` bảo vệ báo cáo đã có. Chạy lại với cùng đích sẽ thất bại có chủ đích.
6. Ngoại lệ được trình bày phù hợp CLI. Trong web service, cần thông báo công khai ngắn gọn và log nội bộ có kiểm soát, không trả thẳng `str(exc)` cho khách hàng.

Ví dụ giữ toàn bộ các dòng báo cáo trong bộ nhớ để dễ đọc. Với số lượng tệp rất lớn, cần thiết kế ghi theo luồng và quy trình công bố đầu ra riêng. Nếu lỗi xảy ra sau khi đã mở tệp báo cáo, vẫn có thể để lại tệp chưa hoàn tất. Chế độ `x` chỉ ngăn ghi đè, không làm cả quy trình trở thành một giao dịch nguyên tử.

Các nhánh biên của sản phẩm mẫu:

| Đầu vào hoặc tình huống | Kết quả mong đợi và lý do |
|---|---|
| `inbox` rỗng | Tạo CSV chỉ có hàng `filename,line_count`, trả về `0`; không có tệp phù hợp là kết quả hợp lệ |
| `a.txt` rỗng | Ghi `a.txt,0`, vì bộ đếm đếm dòng thực đọc được, không suy từ tên hay kích thước |
| Một tệp `.txt` chứa byte không hợp lệ theo UTF-8 | Dừng với lỗi giải mã trước khi tạo báo cáo; không âm thầm bỏ hoặc thay ký tự làm sai dữ liệu |
| Báo cáo đã tồn tại | Dừng với `FileExistsError`, giữ nguyên nội dung cũ nhờ mở chế độ `x` |
| Đường dẫn đầu vào không tồn tại | Dừng khi `resolve(strict=True)`; không tạo cây thư mục đầu ra để che lỗi nhập liệu |

## 11. Kiểm thử mà không phụ thuộc máy của người viết

Kiểm thử đường dẫn cần kiểm tra hành vi, không khẳng định một chuỗi tuyệt đối cố định của máy cá nhân. `pytest` cung cấp `tmp_path`, một thư mục tạm riêng cho từng bài kiểm thử và đã là đối tượng `Path`.

Ví dụ dưới đây giả sử phần mã ở trên được đặt trong module `line_report`:

```python
import csv
from pathlib import Path

import pytest

from line_report import create_report


def test_create_report_with_spaces_and_unicode(tmp_path: Path) -> None:
    inbox = tmp_path / "dữ liệu đầu vào"
    inbox.mkdir()
    (inbox / "a.txt").write_text("Xin chào\nPython\n", encoding="utf-8")
    (inbox / "b.TXT").write_text("Pathlib\n", encoding="utf-8")
    (inbox / "notes.csv").write_text("id\n1\n", encoding="utf-8")

    output = tmp_path / "báo cáo" / "counts.csv"
    processed = create_report(inbox, output)

    assert processed == 2
    with output.open("r", encoding="utf-8", newline="") as stream:
        assert list(csv.reader(stream)) == [
            ["filename", "line_count"],
            ["a.txt", "2"],
            ["b.TXT", "1"],
        ]


def test_existing_report_is_not_overwritten(tmp_path: Path) -> None:
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    output = tmp_path / "counts.csv"
    output.write_text("Giữ nguyên\n", encoding="utf-8")

    with pytest.raises(FileExistsError):
        create_report(inbox, output)

    assert output.read_text(encoding="utf-8") == "Giữ nguyên\n"


def test_missing_input_does_not_create_output(tmp_path: Path) -> None:
    output = tmp_path / "reports" / "counts.csv"

    with pytest.raises(FileNotFoundError):
        create_report(tmp_path / "missing", output)

    assert not output.exists()
```

Các tình huống nên kiểm tra thêm tùy ứng dụng:

- Thư mục rỗng và tệp rỗng.
- Đầu vào là tệp nhưng chương trình yêu cầu thư mục.
- Thư mục cha của đầu ra chưa tồn tại, hoặc có một tệp chắn ở vị trí thư mục cha.
- Tên chứa khoảng trắng, ký tự Unicode và phần mở rộng viết hoa.
- Đầu vào không giải mã được bằng UTF-8.
- Khởi động từ thư mục làm việc khác theo đúng chính sách CLI.
- Thiếu quyền, liên kết tượng trưng và nhiều tiến trình cùng ghi khi môi trường kiểm thử hỗ trợ các trường hợp đó.

Không tạo kiểm thử thiếu quyền chỉ bằng cách đổi một bit quyền rồi mặc định kết quả giống nhau trên Windows, Linux và khi chạy bằng tài khoản đặc quyền. Tương tự, quyền tạo liên kết tượng trưng không giống nhau ở mọi máy. Những bài kiểm thử phụ thuộc nền tảng cần điều kiện chạy rõ ràng; phần hành vi chung vẫn nên chạy trên cả Windows và Linux trong CI khi sản phẩm hỗ trợ hai nền tảng này.

## 12. Những giới hạn đa nền tảng `pathlib` không tự giải quyết

### Tên hợp lệ và va chạm tên

Một tên hợp lệ trên Linux có thể không hợp lệ trên Windows. Để trao đổi tệp giữa hai môi trường, cần tránh các ký tự bị cấm trên Windows, các tên thiết bị đặc biệt như `CON` hoặc `NUL`, dấu cách/dấu chấm ở cuối tên và những tên chỉ khác nhau về hoa thường. Hai tên `Report.csv` và `report.csv` có thể cùng tồn tại trên một hệ thống tệp nhưng va chạm trên hệ thống khác.

`pathlib` giúp biểu diễn tên; nó không tự chuyển mọi tên thành dạng an toàn, không tự giải quyết va chạm và không áp đặt chuẩn hóa Unicode cho toàn ứng dụng. Quy tắc tên là một phần của hợp đồng dữ liệu, cần thiết kế và kiểm thử riêng.

### Quyền, giới hạn đường dẫn và điểm gắn kết

Một `Path` hợp lệ về hình thức vẫn có thể không dùng được do thiếu quyền, hệ thống tệp chỉ đọc, thư mục mạng không sẵn sàng hoặc giới hạn độ dài đường dẫn. Không hứa khả năng truy cập chỉ vì `is_absolute()` trả về `True`.

Trong container hoặc dịch vụ nhiều tiến trình, thư mục ghi phải được cấp và gắn đúng. Nếu đầu ra cần tồn tại sau khi container bị thay thế, vị trí lưu trữ cần có vòng đời phù hợp. Lựa chọn volume hay kho đối tượng là quyết định triển khai; đổi `str` thành `Path` không tự tạo tính bền vững cho dữ liệu.

### Ranh giới với API khác

Phần lớn API hệ thống tệp trong thư viện chuẩn nhận đối tượng tuân theo `os.PathLike`, bao gồm `Path`:

```python
import shutil
from pathlib import Path

source = Path("input") / "orders.csv"
backup = Path("backup") / "orders.csv"

# Ví dụ lời gọi khi nguồn tồn tại và thư mục backup đã được chuẩn bị:
# shutil.copy2(source, backup)
```

Chỉ chuyển thành `str(path)` khi API thực sự yêu cầu chuỗi. Khi cần một dạng biểu diễn dùng dấu `/` cho nhật ký hoặc định dạng dữ liệu đã thống nhất, `path.as_posix()` hữu ích. Nó chỉ đổi cách biểu diễn dấu phân cách, không biến đường dẫn thành URL, không xác thực đầu vào và không bảo đảm máy khác mở được vị trí đó.

Nếu gọi tiến trình ngoài, truyền các đối số riêng, ví dụ `subprocess.run(["tool", str(source)], check=True)`, thay vì ghép đường dẫn vào một lệnh shell. Chú ý rằng bản thân chương trình ngoài cũng có thể có quy tắc xử lý đối số riêng; `Path` không làm chuỗi trở thành an toàn với mọi công cụ.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân thường gặp | Cách sửa |
|---|---|---|
| Chạy trong IDE được, chạy như dịch vụ lại thiếu tệp | Gốc đường dẫn phụ thuộc thư mục làm việc | Quy định gốc, lấy từ cấu hình rồi truyền `Path` vào phần xử lý |
| Tạo `Path` nhưng không thấy thư mục xuất hiện | Nhầm biểu diễn với thao tác trên đĩa | Với thư mục đầu ra được phép tạo, gọi `folder.mkdir(parents=True, exist_ok=True)`; không tự tạo gốc đầu vào |
| Đường dẫn chứa ký tự `~` hoặc tên biến môi trường nguyên văn | Không có cơ chế mở rộng tự động | Dùng `expanduser()` cho `~`; đọc biến môi trường tường minh |
| Đường dẫn đầu vào bỏ qua thư mục gốc đã chọn | Thành phần ghép là tuyệt đối | Nếu chỉ nhận đường dẫn tương đối, loại đầu vào có `anchor`/`drive`, rồi dùng kiểm tra như `existing_file_under()` |
| Báo cáo cũ mất nội dung | Dùng `write_text()` hoặc mở `w` | Dùng `x` nếu chỉ tạo mới; có chính sách ghi đè nếu nghiệp vụ cho phép |
| Không tìm thấy tệp `.CSV` trên một máy | Dựa vào giả định hoa thường | Nếu hợp đồng không phân biệt hoa thường, lọc `entry.suffix.casefold() == ".csv"` sau khi kiểm tra tệp |
| Chạy lại báo cáo cho kết quả khác thứ tự | Dựa vào thứ tự liệt kê thư mục | Dùng `sorted(entries, key=lambda p: p.name)` hoặc sắp xếp theo chuỗi đường dẫn tương đối đã công bố |
| `with_suffix(".zip")` vẫn còn `.tar` | Chỉ thay hậu tố cuối | Xây dựng tên đích theo quy tắc nghiệp vụ rồi dùng `with_name()` |
| Kiểm tra `exists()` thành công nhưng mở vẫn lỗi | Hệ thống tệp đã thay đổi hoặc không đủ quyền | Bắt lỗi tại thao tác đọc/ghi; không coi kiểm tra trước là bảo đảm |
| Kiểm tra tiền tố chuỗi nhưng vẫn đọc ngoài gốc | Chuỗi tiền tố không thể hiện quan hệ thư mục | Dùng đường dẫn đã phân giải và quan hệ `relative_to()`, đồng thời kiểm soát quyền và tranh chấp |

## Bài thực hành

### Bài 1. Phân tích đường dẫn không chạm đĩa

Metadata từ máy Windows chứa chuỗi `C:\nhap lieu\orders.backup.tar.gz`; việc phân tích phải chạy được cả trên Linux. Dùng lớp đường dẫn thuần túy phù hợp để trả về ổ đĩa, tên tệp, hậu tố cuối, toàn bộ hậu tố và tên mới khi thay hậu tố cuối bằng `.zip`. Đồng thời xây dựng đường dẫn cục bộ `workspace/reports/orders.zip` bằng `Path`, không tự nối dấu phân cách. Đầu ra là các giá trị trên; không tạo tệp, không kiểm tra sự tồn tại và không khẳng định máy hiện tại đọc được ổ đĩa của metadata.

### Bài 2. Tạo biên nhận, bảo toàn dữ liệu cũ

Viết hàm `create_receipt(output: Path, message: str) -> None` tạo thư mục cha khi cần và ghi `message` cùng một dấu xuống dòng LF, dùng UTF-8. Trong thư mục tạm mới, gọi hàm với đích `kết quả/receipt.txt` và nội dung `Đã nhận đơn 17`. Gọi lần hai với cùng đích nhưng nội dung `Thay thế`. Yêu cầu đầu ra: lần đầu tạo đúng văn bản; lần hai phát sinh `FileExistsError` và byte của tệp lần đầu không thay đổi. Không dùng bước `exists()` rồi mở `w`.

### Bài 3. Thu thập đúng phạm vi và thứ tự

Một thư mục đầu vào tin cậy có các tệp trực tiếp `b.CSV`, `a.csv`, `notes.txt`, thư mục `archive.csv` và tệp lồng `sub/c.csv`. Viết hàm `direct_csv_names(root: Path) -> list[str]` chỉ trả tên tệp CSV ở cấp trực tiếp, không phân biệt hoa thường ở hậu tố, sắp xếp theo tên gốc bằng thứ tự chuỗi Python. Đầu ra chính xác là `["a.csv", "b.CSV"]`; thư mục có hậu tố `.csv` và tệp lồng phải bị bỏ qua. Gốc thiếu phải gây `FileNotFoundError`, gốc là tệp phải gây `NotADirectoryError`, không tự tạo gốc.

### Bài 4. Tổng hợp danh mục báo cáo đệ quy

Thiết kế hàm `collect_reports(root: Path, output: Path) -> int` với các quy tắc sau:

1. `root` phải là một thư mục đã tồn tại; không tự tạo khi nhập sai.
2. Duyệt đệ quy các tệp có phần mở rộng `.csv`, không phân biệt hoa thường theo quy tắc của ứng dụng.
3. Với mỗi tệp, ghi đường dẫn tương đối so với `root` và kích thước tính bằng byte.
4. Đường dẫn trong báo cáo dùng dấu `/` để định dạng dữ liệu nhất quán.
5. Sắp xếp theo đường dẫn tương đối đã biểu diễn, không phụ thuộc thứ tự duyệt.
6. `output` phải nằm ngoài cây `root` sau phân giải. Báo lỗi nếu không thỏa điều kiện này để tránh báo cáo tự thu thập chính nó trong lần chạy sau.
7. Chỉ tạo báo cáo mới, không ghi đè đích có sẵn. Hàm trả về số tệp được ghi nhận.
8. Dữ liệu thuộc thư mục thực hành tin cậy. Nếu bổ sung hỗ trợ liên kết tượng trưng, phải công bố chính sách rõ ràng thay vì mặc định chúng luôn ở trong gốc.

Tạo bộ dữ liệu nhỏ trong thư mục tạm của kiểm thử, gồm `a.csv`, một thư mục con chứa `b.CSV`, và một tệp `.txt` cần bị bỏ qua. Kích thước mong đợi nên lấy từ chính dữ liệu byte đã ghi để không phụ thuộc phép chuyển đổi xuống dòng của hệ điều hành.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

#### Bài 1

```python
from pathlib import Path, PureWindowsPath

metadata = PureWindowsPath(r"C:\nhap lieu\orders.backup.tar.gz")
assert metadata.drive == "C:"
assert metadata.name == "orders.backup.tar.gz"
assert metadata.suffix == ".gz"
assert metadata.suffixes == [".backup", ".tar", ".gz"]
assert metadata.with_suffix(".zip").name == "orders.backup.tar.zip"
local_report = Path("workspace") / "reports" / "orders.zip"
```

`PureWindowsPath` giữ quy tắc Windows dù đang phân tích trên Linux. `with_suffix()` chỉ thay hậu tố cuối nên không được mong đợi tên `orders.zip`; đường dẫn cục bộ là một biểu diễn khác, chưa tạo gì trên đĩa.

#### Bài 2

```python
from pathlib import Path


def create_receipt(output: Path, message: str) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(message + "\n")
```

Với `output = tmp_path / "kết quả" / "receipt.txt"`, sau lần đầu, `output.read_bytes()` phải bằng `"Đã nhận đơn 17\n".encode("utf-8")`. Kiểm thử lưu byte này, gọi lần hai trong `pytest.raises(FileExistsError)`, rồi so sánh lại byte. Chế độ `x` buộc hệ điều hành thực hiện việc tạo mới độc quyền thay vì tin vào kết quả kiểm tra trước; hàm không bắt rồi nuốt ngoại lệ vì bên gọi cần biết lần tạo thứ hai thất bại.

#### Bài 3

```python
from pathlib import Path


def direct_csv_names(root: Path) -> list[str]:
    root = root.expanduser().resolve(strict=True)
    if not root.is_dir():
        raise NotADirectoryError(root)
    return sorted(
        entry.name
        for entry in root.iterdir()
        if entry.is_file() and entry.suffix.casefold() == ".csv"
    )
```

`iterdir()` giới hạn phạm vi ở cấp trực tiếp; `is_file()` loại `archive.csv`; `casefold()` công bố quy tắc hậu tố thay vì phụ thuộc hệ thống tệp. Bộ kiểm thử cần tạo riêng `sub/c.csv` và thư mục `archive.csv` để phát hiện lời giải dùng sai `rglob()` hoặc bỏ bước kiểm tra loại. Với dữ liệu tin cậy của bài này, `is_file()` đi theo liên kết đến tệp; nếu không cho phép liên kết, cần thêm kiểm tra `is_symlink()` như chính sách bài 4.

#### Bài 4

Lời giải sau chọn chính sách rõ ràng: từ chối liên kết tượng trưng gặp trong cây dữ liệu và không theo chúng. Gốc do người vận hành cung cấp được phân giải một lần; không có bên không tin cậy sửa cây trong khi chạy. Đây không phải cơ chế sandbox cho thư mục đối kháng.

```python
import csv
from pathlib import Path


def collect_reports(root: Path, output: Path) -> int:
    root = root.expanduser().resolve(strict=True)
    if not root.is_dir():
        raise NotADirectoryError(root)

    output = output.expanduser().resolve()
    if output.is_relative_to(root):
        raise ValueError("Đầu ra phải nằm ngoài cây đầu vào")

    rows: list[tuple[str, int]] = []

    def visit(folder: Path) -> None:
        for entry in folder.iterdir():
            if entry.is_symlink():
                raise ValueError("Không chấp nhận liên kết tượng trưng")
            if entry.is_dir():
                visit(entry)
            elif entry.is_file() and entry.suffix.casefold() == ".csv":
                rows.append((entry.relative_to(root).as_posix(), entry.stat().st_size))

    visit(root)
    rows.sort(key=lambda row: row[0])
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["relative_path", "size_bytes"])
        writer.writerows(rows)
    return len(rows)
```

Chọn fixture có `a.csv` chứa `b"id\n1\n"`, `sub/b.CSV` chứa `b"id\n22\n"` và `skip.txt` chứa dữ liệu tùy ý, tất cả ghi bằng `write_bytes()`. Kết quả phải trả `2`, có tiêu đề `relative_path,size_bytes`, hai hàng theo thứ tự `a.csv,5` và `sub/b.CSV,6`. `stat().st_size` lấy kích thước byte thực, còn `as_posix()` chỉ chuẩn hóa cách biểu diễn trong báo cáo.

Các điểm tự đối chiếu của bài 4:

- Phân giải và kiểm tra `root` trước, sau đó phân giải đường dẫn đầu ra.
- Kiểm tra đầu ra có nằm dưới gốc bằng quan hệ đường dẫn, không dùng tiền tố chuỗi.
- Có thể dùng `rglob("*")`, lọc tệp rồi so sánh `suffix.casefold()` để thể hiện chính sách hoa thường đã chọn, nhưng vẫn phải triển khai chính sách liên kết rõ ràng. Lời giải dùng `iterdir()` đệ quy để kiểm tra liên kết trước khi đi vào thư mục con.
- Với tên đưa vào báo cáo, dùng `relative_to(root).as_posix()` trên các đường dẫn cùng gốc.
- Dùng `stat().st_size` cho kích thước byte; không dùng độ dài chuỗi sau giải mã.
- Tạo thư mục cha của đầu ra sau khi xác thực; dùng chế độ `x` và định dạng CSV với encoding rõ ràng.
- Kiểm thử riêng trường hợp gốc không tồn tại, đầu ra ở trong gốc và đầu ra đã tồn tại. Xác nhận dữ liệu cũ không bị thay đổi khi có lỗi.

Gốc rỗng cho CSV chỉ có tiêu đề và giá trị trả về `0`. Đầu ra trong gốc bị từ chối trước khi tạo thư mục cha; đầu ra sẵn có được bảo toàn bởi `x`. Lỗi trong lúc ghi vẫn có thể để lại báo cáo dở như sản phẩm mẫu, nên nếu yêu cầu không lộ tệp chưa hoàn tất cần thiết kế thêm giai đoạn công bố, không tự thay `x` bằng `replace()` vì có thể vi phạm yêu cầu không ghi đè. Với cây rất sâu cần giới hạn độ sâu hoặc thay đệ quy bằng ngăn xếp; bài thực hành dùng cây nhỏ đã kiểm soát.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tạo `Path("data")` hoặc gọi `with_name()` không đủ để tạo hay đổi tên tệp trên đĩa?
2. `Path("config.json")` lấy thư mục nào làm gốc khi ứng dụng chạy dưới WSGI/ASGI? Vì sao không dùng `os.chdir()` trong từng request để sửa đường dẫn?
3. Khi ghép gốc với thành phần tuyệt đối, điều gì có thể xảy ra? Vì sao kiểm tra tiền tố chuỗi không chứng minh quan hệ cha con?
4. `resolve()` mặc định thành công có chứng minh tệp tồn tại không? Khi nào nên dùng `strict=True` và vì sao đầu ra mới cần cách xử lý khác?
5. Sau khi `resolve()` và `relative_to()` đã xác nhận đích trong gốc, rủi ro nào còn lại nếu người khác có quyền sửa cây thư mục?
6. Chế độ `x`, công bố bằng thay tên tệp tạm và độ bền khi mất điện giải quyết ba vấn đề khác nhau như thế nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Chúng chỉ tạo biểu diễn đường dẫn mới, không thay đổi hệ thống tệp. Cần `mkdir()` để tạo thư mục hoặc `rename()` để đổi tên thực; sự tách biệt cho phép tính toán đường dẫn mà không gây tác dụng phụ.
2. Gốc là thư mục làm việc của tiến trình do trình khởi chạy chọn, không mặc định là nơi chứa module Python. `os.chdir()` đổi trạng thái chung cho cả tiến trình nên request khác có thể đọc sai vị trí; dịch vụ nên dùng gốc cấu hình và truyền `Path` rõ ràng.
3. Thành phần tuyệt đối đầy đủ có thể thay phần gốc đã ghép trước. Tiền tố `/srv/data` còn khớp `/srv/data-old`, nên phải xét quan hệ đường dẫn sau phân giải, không chỉ ký tự đầu chuỗi.
4. Không, mặc định cho phép phần đích chưa tồn tại. `strict=True` phù hợp khi nguồn phải có sẵn và cần lỗi sớm; dùng nó trên chính tệp đầu ra mới sẽ từ chối tình huống hợp lệ vì tệp đó chưa được tạo.
5. Có rủi ro kiểm tra trước, sử dụng sau: bên kia thay tệp hoặc liên kết sau kiểm tra nhưng trước khi mở. Kiểm soát quyền và cô lập cây là điều kiện quan trọng; hàm kiểm tra đường dẫn đơn thuần không phải sandbox chống đối kháng.
6. `x` ngăn tạo đè tệp đã có, nhưng có thể để lộ tệp đang ghi dở. Ghi tạm rồi thay tên có thể công bố một phiên bản hoàn tất khi thao tác hệ thống tệp hỗ trợ, nhưng không tự bảo vệ khỏi ghi đè hoặc điều phối nhiều người ghi. Độ bền khi mất điện còn phụ thuộc việc đồng bộ dữ liệu và bảo đảm của hệ thống lưu trữ, không được suy ra chỉ từ thao tác thay tên.

</details>

## Checklist trước khi xuất bản

- [ ] Công bố rõ phiên bản Python tối thiểu và quy tắc đường dẫn tương đối của CLI hoặc cấu hình dịch vụ.
- [ ] Xây dựng đường dẫn bằng `Path`/`joinpath()`; metadata của hệ điều hành khác dùng lớp `PurePath` đúng định dạng.
- [ ] Không dùng `os.chdir()` trong request hoặc tác vụ đồng thời để đổi gốc đường dẫn.
- [ ] Kiểm tra nguồn bắt buộc tồn tại và đúng loại; không tự tạo gốc đầu vào do nhập sai.
- [ ] Khai báo UTF-8 cho văn bản và dùng `newline=""` khi mô-đun `csv` quản lý xuống dòng.
- [ ] Chọn rõ ghi đè hay chỉ tạo mới; kiểm thử đích có sẵn giữ nguyên byte khi dùng chính sách `x`.
- [ ] Kiểm thử thư mục rỗng, tệp rỗng, tên Unicode/khoảng trắng và phần mở rộng viết hoa.
- [ ] Kiểm tra kết quả được sắp xếp theo quy tắc công bố và phạm vi quét trực tiếp/đệ quy đúng yêu cầu.
- [ ] Với đầu vào bên ngoài, loại dạng đường dẫn không được phép, kiểm tra phạm vi sau phân giải và công bố chính sách liên kết.
- [ ] Bắt lỗi tại thời điểm đọc/ghi; dịch vụ web không trả đường dẫn nội bộ trong thông báo công khai.
- [ ] Kiểm thử không đọc nhầm tệp đầu ra như đầu vào; có chính sách xử lý tệp ghi dở nếu yêu cầu công bố hoàn chỉnh.
- [ ] Đặt dữ liệu vận hành ở nơi có quyền và vòng đời phù hợp; kiểm thử trên các hệ điều hành sản phẩm cam kết hỗ trợ.

## Kết luận

Dùng `pathlib` hiệu quả bắt đầu từ việc chọn đúng gốc đường dẫn, không phải chỉ thay phép nối chuỗi bằng toán tử `/`. Hãy giữ đường dẫn dưới dạng `Path` trong nội bộ ứng dụng, phân biệt biến đổi biểu diễn với thao tác trên đĩa, khai báo encoding và chế độ ghi, rồi xử lý lỗi tại thời điểm truy cập thực tế.

Khi đưa ứng dụng Python từ CLI lên web service hoặc tác vụ nền, cần giữ thêm ba cam kết: đường dẫn không phụ thuộc thư mục làm việc ngầm định, dữ liệu vận hành có vị trí lưu trữ và quyền rõ ràng, đầu vào bên ngoài không được tự do quyết định vị trí truy cập. `pathlib` cung cấp công cụ diễn đạt các quyết định đó một cách nhất quán; chính sách an toàn và triển khai vẫn thuộc trách nhiệm của ứng dụng.

## Tài liệu tham khảo

- [Python 3.10 — pathlib](https://docs.python.org/3.10/library/pathlib.html): Tra cứu lớp đường dẫn thuần túy/cụ thể, phép ghép, `resolve()`, `relative_to()` và các thao tác hệ thống tệp tương thích mốc tối thiểu của bài.
- [Python 3.10 — Hàm open](https://docs.python.org/3.10/library/functions.html#open): Tra cứu chế độ `x`, encoding, `newline` và quy tắc mở tệp mà `Path.open()` sử dụng.
- [Python 3.10 — csv](https://docs.python.org/3.10/library/csv.html): Tra cứu `csv.writer`, `csv.reader` và lý do mở tệp CSV với `newline=""`.
- [pytest — Temporary directories and files](https://docs.pytest.org/en/stable/how-to/tmp_path.html): Tra cứu fixture `tmp_path` và cách cô lập dữ liệu kiểm thử bằng đối tượng `Path`.
- [Python 3.10 — importlib.resources](https://docs.python.org/3.10/library/importlib.resources.html): Tra cứu việc truy cập tài nguyên đi kèm package mà không giả định chúng là tệp nằm cạnh `__file__`.
