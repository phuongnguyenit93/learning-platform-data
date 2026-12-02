# Hệ thống tệp, thư mục làm việc và cách tổ chức dự án

## 1. Vì sao lập trình viên cần hiểu hệ thống tệp?

Một chương trình không chỉ tồn tại dưới dạng các lệnh trong bộ nhớ. Khi phát triển phần mềm, chúng ta phải lưu **mã nguồn**, **dữ liệu**, **cấu hình**, **tài liệu**, **bài kiểm thử** và những kết quả mà công cụ tạo ra. Các tài nguyên này thường nằm trên hệ thống tệp của máy tính hoặc trong môi trường chạy như máy chủ, container và máy ảo.

Một lỗi rất quen thuộc với người mới học là: “Chương trình chạy trong trình soạn thảo nhưng không tìm thấy tệp khi chạy bằng terminal.” Nguyên nhân thường không nằm ở thuật toán đọc tệp mà ở cách chương trình xác định **đường dẫn** và **thư mục làm việc hiện tại**.

Ví dụ, cùng một dòng:

```python
with open("data/students.csv", encoding="utf-8") as file:
    content = file.read()
```

có thể chạy thành công khi tiến trình được khởi động ở thư mục gốc dự án và thất bại với `FileNotFoundError` khi tiến trình được khởi động ở một thư mục khác. Chuỗi `data/students.csv` là **đường dẫn tương đối**: ý nghĩa của nó phụ thuộc vào nơi tiến trình đang đứng.

Trong nền tảng khoa học máy tính, nội dung này kết nối nhiều kiến thức: **cây** là cấu trúc dữ liệu mô hình hóa thư mục; **hệ điều hành** cung cấp thao tác đọc/ghi và bảo vệ tệp; **cơ sở dữ liệu** có thể dựa vào tệp trên đĩa; **thuật toán** duyệt cây và tìm kiếm tệp; còn **công cụ phát triển** cần quy ước tổ chức dự án nhất quán.

Sau bài học, bạn cần có khả năng:

1. Giải thích tệp, thư mục, đường dẫn và cấu trúc cây thư mục.
2. Phân biệt đường dẫn tuyệt đối, tương đối và các thành phần `.`, `..`.
3. Xác định thư mục làm việc của terminal và của một tiến trình.
4. Tổ chức dự án để mã nguồn, dữ liệu, cấu hình, kiểm thử và kết quả sinh ra dễ quản lý.
5. Chọn cách xử lý đường dẫn phù hợp giữa máy phát triển, môi trường kiểm thử và môi trường triển khai.

## 2. Hệ thống tệp lưu trữ và tổ chức những gì?

**Hệ thống tệp** (*file system*) là cơ chế hệ điều hành dùng để tổ chức, đặt tên, lưu trữ, truy xuất và quản lý tài nguyên dưới dạng tệp cùng các thư mục chứa chúng. Thuật ngữ này có thể chỉ cấu trúc logic mà người dùng nhìn thấy, hoặc chỉ một kiểu triển khai cụ thể như NTFS, ext4, APFS. Không phải mọi hệ thống tệp đều có tính năng hoặc quy tắc giống nhau.

### 2.1. Tệp, thư mục và mục nhập thư mục

- **Tệp** (*file*): đối tượng được truy cập theo tên và thường chứa chuỗi byte, ví dụ `main.py`, `notes.md`, `image.png` hoặc `report.csv`.
- **Thư mục** (*directory/folder*): đối tượng giữ các mục nhập ánh xạ tên với các đối tượng trong hệ thống tệp; nhờ đó người dùng có thể phân nhóm, đặt tên và đi qua cấu trúc thư mục.
- **Đường dẫn** (*path*): chuỗi mô tả cách tìm một đối tượng bằng các thành phần tên thư mục và tên tệp.
- **Metadata**: thông tin như kích thước, thời điểm chỉnh sửa, quyền truy cập, loại đối tượng; hệ điều hành và hệ thống tệp có thể hỗ trợ các thuộc tính khác nhau.

Tên `example.txt` là tên trong một thư mục. Đuôi `.txt` chỉ là quy ước nhận biết kiểu nội dung; nó **không tự chứng minh** các byte trong tệp thật sự là văn bản. Đối với dữ liệu nhị phân hoặc định dạng không tin cậy, chương trình phải kiểm tra nội dung và áp dụng quy tắc xử lý phù hợp.

Một thư mục có thể chứa thư mục con, tạo thành cấu trúc phân cấp. Một cây thư mục minh họa:

```text
project/
├── README.md
├── pyproject.toml
├── src/
│   └── gradebook/
│       ├── __init__.py
│       └── scores.py
├── tests/
│   └── test_scores.py
└── data/
    └── students.csv
```

Trong ví dụ này, `project` là thư mục cha, `src` và `tests` là thư mục con, còn `scores.py` là tệp nằm sâu trong cây. Ký hiệu `/` biểu thị ranh giới giữa các thành phần của một đường dẫn theo cách viết Unix trong sơ đồ; khi làm việc trên Windows, phần mềm và API có các quy tắc dấu phân cách riêng.

### 2.2. Cây là mô hình hữu ích, nhưng hệ thống tệp thực tế phức tạp hơn

Đối với việc đi qua thư mục thông thường, ta có thể xem mỗi thư mục là một nút và mỗi mục nhập con là một cạnh. Duyệt theo chiều sâu (*DFS*) hoặc chiều rộng (*BFS*) là kỹ thuật quen thuộc để tìm tệp trong nhiều thư mục.

Tuy nhiên, hệ thống tệp thực tế có thể có **liên kết** (*link*) và **điểm gắn kết** (*mount point*). Một symbolic link có thể trỏ tới đường dẫn ở nơi khác, có thể dẫn đến chu trình khi chương trình duyệt thư mục. Vì thế, mã duyệt tệp không nên mặc định rằng mọi đường dẫn tạo thành một cây hữu hạn không có cạnh quay lại; nếu tự động đi theo symlink, cần chú ý vòng lặp, quyền và ranh giới truy cập.

### 2.3. Thông tin trên đĩa khác với dữ liệu đang ở RAM

Khi ứng dụng đọc tệp, hệ điều hành có thể đưa dữ liệu vào bộ đệm trang (*page cache*), nên các lần đọc tiếp theo có thể nhanh hơn. Khi ghi tệp, dữ liệu có thể được đệm trước khi thực sự được lưu bền vững trên thiết bị. Việc gọi `write()` thành công không luôn đồng nghĩa dữ liệu đã chống chịu được mọi sự cố mất điện; yêu cầu về độ bền còn phụ thuộc flush/sync, giao thức và đặc tính hệ thống tệp.

Đây là một ví dụ cho sự khác nhau giữa **giao diện logic** đọc/ghi tệp và **cơ chế vật lý** xử lý I/O của hệ điều hành.

## 3. Đường dẫn tuyệt đối và đường dẫn tương đối

### 3.1. Đường dẫn tuyệt đối

Một **đường dẫn tuyệt đối** xác định vị trí dựa trên một gốc trong hệ thống tên đường dẫn của môi trường đang chạy, thay vì dựa vào thư mục làm việc hiện tại.

Ví dụ ở hệ Unix:

```text
/home/linh/projects/gradebook/data/students.csv
```

Ví dụ ở Windows:

```text
C:\Users\Linh\projects\gradebook\data\students.csv
```

Hai đường dẫn chỉ nhằm minh họa; vị trí thực trên từng máy có thể khác. Trên Windows còn có đường dẫn mạng UNC như `\\server\share\folder\file.txt`. Khái niệm “gốc” trên Unix và Windows không hoàn toàn giống nhau: Unix có cây tên đường dẫn bắt đầu từ `/`, trong khi Windows còn có ổ đĩa, share và nhiều dạng đường dẫn khác.

Đường dẫn tuyệt đối giúp tránh phụ thuộc vào thư mục làm việc nhưng **không mặc nhiên di động**: đường dẫn trên máy của người viết rất có thể không tồn tại trên máy người khác hoặc trong container.

### 3.2. Đường dẫn tương đối

**Đường dẫn tương đối** được diễn giải từ một thư mục cơ sở. Trong lệnh terminal thông thường và các API mở tệp phổ biến, cơ sở mặc định chính là **thư mục làm việc hiện tại** (*current working directory*, CWD).

Giả sử CWD là `/home/linh/projects/gradebook`:

| Đường dẫn tương đối | Vị trí được trỏ tới |
| --- | --- |
| `README.md` | `/home/linh/projects/gradebook/README.md` |
| `data/students.csv` | `/home/linh/projects/gradebook/data/students.csv` |
| `./src/gradebook/scores.py` | `/home/linh/projects/gradebook/src/gradebook/scores.py` |
| `../other-project` | `/home/linh/projects/other-project` |

Hai ký hiệu đặc biệt:

- `.`: thư mục hiện tại trong một đường dẫn.
- `..`: thư mục cha trong quá trình giải đường dẫn (với những quy tắc cụ thể khi có symlink và xử lý chuẩn hóa).

Ví dụ: `./data/students.csv` và `data/students.csv` thường trỏ đến cùng vị trí khi dùng cùng một CWD. Nhưng `../data/students.csv` lại bắt đầu từ **thư mục cha** của CWD.

### 3.3. Tên tệp giống nhau không có nghĩa là một tệp

Hai đường dẫn:

```text
project/config/settings.json
project/tests/fixtures/settings.json
```

chứa cùng tên `settings.json` nhưng mô tả hai vị trí khác nhau. Khi làm việc trong dự án lớn, việc chỉ nói “mở file settings.json” là không đủ rõ: nên nêu đường dẫn tính từ gốc dự án.

### 3.4. Đường dẫn và dấu phân cách trên các hệ điều hành

Trên Unix, dấu `/` phân cách thành phần. Trên Windows, dấu `\` thường xuất hiện trong đường dẫn và dấu `/` cũng được một số API hỗ trợ. Không nên ghép đường dẫn bằng phép cộng chuỗi với một dấu cố định khi viết phần mềm chạy đa nền tảng; nên dùng API đường dẫn như `pathlib` (Python), `java.nio.file.Path` (Java) hoặc API tương ứng.

Trong một chuỗi Python, dấu gạch chéo ngược có thể mở đầu **escape sequence**. Ví dụ `"\n"` biểu thị xuống dòng, nên đường dẫn Windows cần được viết cẩn thận:

```python
from pathlib import Path

path_a = Path(r"C:\Users\Linh\data\input.txt")   # Raw string
path_b = Path("C:/Users/Linh/data/input.txt")     # Dùng slash được hỗ trợ
```

Các ví dụ chỉ có ý nghĩa đường dẫn Windows thực tế khi chạy trên Windows. `Path` dùng cú pháp của hệ điều hành hiện tại; nếu chỉ cần **phân tích** một đường dẫn Windows từ máy Unix, có thể dùng `PureWindowsPath` mà không thao tác hệ thống tệp.

## 4. Thư mục làm việc (CWD) thuộc về tiến trình

**Current working directory** là trạng thái của tiến trình được hệ điều hành dùng để giải các đường dẫn tương đối theo mặc định. Đây là khái niệm gắn với **tiến trình chạy**, không phải thuộc tính cố định của tệp mã nguồn.

Một chương trình Python lưu tại `/home/linh/projects/gradebook/src/main.py` vẫn có thể có CWD là `/tmp` nếu người dùng đứng ở `/tmp` khi khởi chạy nó bằng đường dẫn đầy đủ.

### 4.1. Xem và thay đổi CWD trong terminal

Trong Bash, Zsh hoặc shell tương thích trên Unix:

```bash
pwd                              # Xem thư mục hiện tại
cd /home/linh/projects/gradebook # Đổi thư mục
pwd
ls                               # Liệt kê mục trong thư mục hiện tại
ls data                          # Liệt kê thư mục data tương đối với CWD
```

Trong PowerShell trên Windows:

```powershell
Get-Location                        # Xem vị trí hiện tại
Set-Location C:\Users\Linh\projects\gradebook
Get-Location
Get-ChildItem                       # Liệt kê mục
Get-ChildItem .\data                # Liệt kê thư mục data
```

PowerShell còn có alias như `pwd`, `cd`, `ls` trong nhiều môi trường, nhưng viết đầy đủ tên cmdlet giúp rõ cách hoạt động và tránh nhầm khi chuyển shell.

Một số lệnh thao tác đường dẫn thường gặp:

| Mục đích | Bash/Unix | PowerShell |
| --- | --- | --- |
| Xem thư mục hiện tại | `pwd` | `Get-Location` |
| Chuyển vào thư mục con | `cd src` | `Set-Location .\src` |
| Lên thư mục cha | `cd ..` | `Set-Location ..` |
| Liệt kê mục hiện tại | `ls` hoặc `ls -la` | `Get-ChildItem` |
| Tạo thư mục | `mkdir -p docs` | `New-Item -ItemType Directory -Path docs` |
| Xem tệp văn bản | `cat README.md` | `Get-Content README.md` |

Lệnh trong bảng là ví dụ tương đương về mục đích, không phải lúc nào cũng giống nhau về cú pháp, đầu ra, xử lý lỗi hoặc cách diễn giải wildcard.

### 4.2. CWD được kế thừa và có thể bị thay đổi

Khi một shell tạo tiến trình con, tiến trình con thường **kế thừa CWD** ban đầu từ shell, trừ khi chương trình khởi chạy đặt riêng thư mục. Trình biên tập mã, bộ chạy kiểm thử, trình quản lý tác vụ và container có thể chủ động đặt CWD cho chương trình.

Trong Python:

```python
from pathlib import Path
import os

print("CWD =", Path.cwd())
print("CWD từ os =", os.getcwd())
```

Có thể đổi CWD bằng `os.chdir(...)`, nhưng thao tác này ảnh hưởng đến các phép mở đường dẫn tương đối trong cả tiến trình. Trong chương trình có nhiều luồng hoặc thư viện cùng sử dụng đường dẫn tương đối, việc thay đổi CWD giữa chừng dễ gây lỗi khó tái hiện. Thường nên truyền đường dẫn rõ ràng vào hàm thay vì đổi CWD để “chữa” lỗi mở tệp.

### 4.3. CWD khác gì với thư mục chứa script?

Ba khái niệm cần tách:

1. **CWD:** nơi tiến trình đang đứng.
2. **Thư mục chứa tệp mã nguồn:** vị trí tệp script hoặc mô-đun được lưu.
3. **Gốc dự án:** thư mục được quy ước làm điểm bắt đầu cho mã nguồn, tài liệu, cấu hình và các công cụ.

Chúng **có thể trùng**, nhưng không bắt buộc. Ví dụ:

```text
/home/linh/projects/gradebook/        <-- gốc dự án
├── data/
│   └── students.csv
└── scripts/
    └── report.py                    <-- thư mục chứa script: scripts/
```

Khi chạy từ gốc dự án:

```bash
cd /home/linh/projects/gradebook
python scripts/report.py
```

CWD là `gradebook/`, còn thư mục chứa script là `gradebook/scripts/`. Khi chạy:

```bash
cd /tmp
python /home/linh/projects/gradebook/scripts/report.py
```

CWD là `/tmp`, dù tệp thực thi không di chuyển. Nếu script sử dụng `open("data/students.csv")`, hành vi sẽ khác. Điều này giải thích vì sao chương trình có thể chạy đúng trong IDE mà lỗi khi đưa vào cron, CI hoặc Docker.

## 5. Xác định đường dẫn trong chương trình một cách bền vững

### 5.1. Dùng `pathlib` và một điểm mốc có ý nghĩa

Nếu một script cần đọc tài nguyên **được đóng gói cùng dự án** với vị trí tương đối đã biết, có thể lấy thư mục chứa script làm mốc:

```text
gradebook/
├── data/
│   └── students.csv
└── scripts/
    └── report.py
```

Trong `scripts/report.py`:

```python
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
DATA_FILE = PROJECT_ROOT / "data" / "students.csv"

with DATA_FILE.open(encoding="utf-8") as stream:
    first_line = stream.readline()

print(first_line)
```

`Path(__file__).resolve().parent` lấy thư mục chứa đường dẫn script đã được giải tuyệt đối và đi qua symlink theo quy tắc của hệ điều hành. `SCRIPT_DIR.parent` đúng là gốc dự án **vì cấu trúc minh họa đặt `report.py` ngay trong `scripts/`**, không phải quy tắc áp dụng cho mọi dự án.

Hãy tránh hard-code đường dẫn máy của một người như `C:\Users\Linh\...` trong mã dùng chung. Đường dẫn được tính từ cấu trúc dự án hoặc cấu hình chạy sẽ dễ di chuyển hơn.

### 5.2. Khi tài nguyên được cấu hình từ bên ngoài

Không phải dữ liệu nào cũng nằm trong repository. Tệp người dùng tải lên, thư mục backup, thư mục xuất báo cáo và các vùng ghi của ứng dụng nên được chọn qua **tham số**, **biến môi trường** hoặc cấu hình rõ ràng, thay vì suy từ `__file__`.

Ví dụ một chương trình nhận đường dẫn đầu vào:

```python
from pathlib import Path
import argparse

parser = argparse.ArgumentParser()
parser.add_argument("--input", type=Path, required=True)
args = parser.parse_args()

with args.input.open(encoding="utf-8") as stream:
    print(stream.readline().rstrip("\n"))
```

Chạy từ thư mục nào cũng được, miễn là `--input` được cung cấp phù hợp. Nếu đối số là đường dẫn tương đối, nó vẫn được giải từ **CWD của tiến trình**; nếu là đường dẫn tuyệt đối, nó không phụ thuộc CWD theo cách đó.

### 5.3. Khi dùng package đã được cài đặt

Một thư viện được cài vào môi trường Python có thể nằm trong `site-packages`, trong zip hoặc trong các bố cục triển khai khác. Nếu thư viện cần đọc một tệp dữ liệu **đóng gói bên trong package**, nên cân nhắc API `importlib.resources` thay vì mặc định đường dẫn vật lý cạnh `__file__` luôn tồn tại theo một kiểu cố định.

```python
from importlib.resources import files

# Ví dụ: package gradebook có đóng gói templates/default.txt
template = files("gradebook").joinpath("templates", "default.txt")
text = template.read_text(encoding="utf-8")
```

Ví dụ giả định file có trong package và được cấu hình đóng gói đúng. Điều này nhấn mạnh ba nhóm đường dẫn khác nhau: **mã nguồn trong repository**, **tài nguyên cài cùng package**, **dữ liệu/cấu hình khi chạy**.

### 5.4. Chuẩn hóa đường dẫn không phải lúc nào cũng vô hại

Các thao tác như `resolve()` có thể biến đường dẫn tương đối thành tuyệt đối, giải `..` và đi qua symlink (tùy hệ điều hành và API). Chúng hữu ích để so sánh hoặc xác định đích, nhưng:

- Tệp hoặc thư mục có thể chưa tồn tại.
- Symlink có thể trỏ ra ngoài khu vực dự kiến.
- Đường dẫn có thể thay đổi giữa lúc kiểm tra và lúc mở tệp.
- Quy tắc phân biệt hoa/thường và quyền truy cập khác nhau giữa môi trường.

Với chương trình xử lý đường dẫn do người dùng không tin cậy nhập, cần thiết kế thêm kiểm soát quyền truy cập và chống **path traversal**; chỉ nối chuỗi, loại dấu `../` bằng cách thay chữ hoặc kiểm tra tiền tố chuỗi là không đủ.

## 6. Quyền truy cập, liên kết và vòng đời của tệp

### 6.1. Quyền và danh tính truy cập

Hệ điều hành kiểm tra quyền khi tiến trình tạo, đọc, ghi, xóa hoặc đi qua thư mục. Trên Unix thường gặp quyền **read/write/execute** cho owner/group/others; quyền `x` trên thư mục liên quan đến khả năng đi qua thư mục. Trên Windows, cơ chế ACL có thể biểu diễn quyền chi tiết hơn.

Một chương trình có thể biết chính xác đường dẫn nhưng vẫn gặp lỗi **Permission denied** vì thiếu quyền ở tệp hoặc một thư mục cha. Không nên tự động mở rộng quyền truy cập quá mức để làm chương trình chạy. Hãy xác định danh tính tiến trình và cấp quyền tối thiểu cần thiết.

### 6.2. Các loại liên kết

- **Symbolic link (symlink):** mục nhập tham chiếu đến đường dẫn khác. Đích có thể không tồn tại; khi di chuyển thư mục, liên kết có thể bị hỏng. Tùy loại liên kết, hệ điều hành và thao tác, chương trình có thể đi theo hoặc thao tác trực tiếp trên liên kết.
- **Hard link:** hai mục nhập thư mục có thể tham chiếu đến cùng đối tượng tệp; chỉnh sửa nội dung qua một tên sẽ ảnh hưởng nội dung quan sát qua tên còn lại. Việc tạo hard link có các giới hạn về hệ thống tệp và loại đối tượng.
- **Mount point:** vị trí trong cây tên đường dẫn nơi một hệ thống tệp hoặc nguồn lưu trữ được gắn vào.

Trong đa số dự án nhỏ, không cần thao tác liên kết thủ công. Tuy vậy, hiểu chúng giúp tránh các giả định “mỗi đường dẫn luôn tương ứng một bản sao dữ liệu độc lập” hoặc “đệ quy thư mục không bao giờ đi vòng”.

### 6.3. Phân biệt thao tác an toàn và thao tác phá hủy

Đọc và liệt kê thường ít gây thay đổi; còn ghi đè, di chuyển, đổi tên và xóa có thể mất dữ liệu. Các lệnh như `rm -r`, `Remove-Item -Recurse` hoặc thao tác xóa bằng API cần kiểm tra kỹ **đường dẫn đích**, đặc biệt khi đường dẫn được tạo từ biến.

Một quy trình bảo thủ trước khi xóa hàng loạt:

1. In ra hoặc liệt kê chính xác các mục đích.
2. Xác nhận thư mục gốc mà chương trình sẽ thao tác.
3. Loại các đường dẫn không thuộc phạm vi cho phép.
4. Có cơ chế sao lưu/khôi phục đối với dữ liệu quan trọng.
5. Chỉ thực hiện thao tác ghi/xóa sau khi phạm vi đúng.

Với dữ liệu cần giữ bền, cân nhắc ghi vào tệp tạm ở cùng hệ thống tệp rồi đổi tên theo cơ chế hỗ trợ của hệ điều hành, cộng với đồng bộ dữ liệu/thư mục nếu hợp đồng độ bền yêu cầu. **Đổi tên không phải lời bảo đảm chung rằng mọi loại mất điện đều giữ được dữ liệu**, và không phải mọi hệ thống tệp đều cung cấp cùng tính nguyên tử.

## 7. Cách tổ chức một dự án phần mềm

Tổ chức dự án nhằm giúp người tham gia trả lời nhanh: mã chạy ở đâu, kiểm thử ở đâu, cấu hình ở đâu, đầu vào lấy từ đâu và kết quả tạo ra được lưu thế nào. Không có một cây thư mục duy nhất đúng cho tất cả công nghệ; nên theo quy ước hệ sinh thái, quy mô nhóm và mục đích triển khai.

Một ví dụ dự án Python minh họa:

```text
gradebook/
├── README.md
├── pyproject.toml
├── .gitignore
├── .env.example
├── src/
│   └── gradebook/
│       ├── __init__.py
│       ├── core/
│       │   └── grading.py
│       ├── io/
│       │   └── csv_reader.py
│       └── cli.py
├── tests/
│   ├── test_grading.py
│   └── fixtures/
│       └── sample_students.csv
├── docs/
│   └── design.md
├── scripts/
│   └── generate_report.py
├── config/
│   └── default.toml
├── data/
│   └── sample/
│       └── students.csv
└── .github/
    └── workflows/
        └── test.yml
```

Đây là sơ đồ **minh họa vị trí và vai trò**, không phải nội dung một project có thể chạy ngay; muốn chạy thực tế cần viết các mô-đun và khai báo thông tin build/packaging thích hợp.

| Vị trí | Vai trò | Quy tắc gợi ý |
| --- | --- | --- |
| `README.md` | Giới thiệu, cài đặt, chạy, kiểm thử | Viết rõ điểm bắt đầu cho người mới |
| `pyproject.toml` | Khai báo cấu hình build/package/tool Python | Dùng đúng công cụ dự án đã chọn |
| `src/gradebook/` | Mã nguồn ứng dụng/thư viện | Tách logic chính khỏi I/O khi phù hợp |
| `tests/` | Bài kiểm thử tự động | Kiểm thử bằng hành vi dự kiến, fixture nhỏ |
| `docs/` | Kiến trúc, quyết định thiết kế, hướng dẫn | Đặt tài liệu dài ở nơi dễ tìm |
| `scripts/` | Tiện ích chạy thủ công hoặc tự động hóa | Ghi rõ tham số và nơi thực thi |
| `config/` | Giá trị mặc định không nhạy cảm | Không đưa secret thật vào Git |
| `data/sample/` | Dữ liệu mẫu nhỏ có thể chia sẻ | Tránh chứa dữ liệu cá nhân thực |
| `.github/workflows/` | Cấu hình CI theo nền tảng ví dụ | Chỉ sử dụng nếu dự án dùng dịch vụ tương ứng |
| `.gitignore` | Mẫu đường dẫn Git nên bỏ qua | Không thay thế việc rà soát tệp trước commit |

### 7.1. Gốc repository, gốc dự án và thư mục chạy

Trong dự án đơn, chúng thường trùng nhau, nhưng ở **monorepo**, một repository có thể chứa nhiều dự án:

```text
company-repo/           <-- gốc repository
├── apps/
│   ├── web/             <-- gốc dự án web
│   └── api/             <-- gốc dự án API
├── packages/
│   └── shared/
└── tooling/
```

Nếu một build script trong `apps/api/` nghĩ rằng đường dẫn tương đối của nó bắt đầu tại `company-repo/`, công cụ sẽ tìm sai tệp khi chạy ở `apps/api/`. Quy ước rõ **gốc repository**, **gốc package** và **CWD được yêu cầu** giúp tránh nhầm lẫn.

### 7.2. Bố cục thay đổi theo hệ sinh thái

- Java/Gradle hoặc Maven thường có quy ước `src/main/java`, `src/test/java` cùng tệp cấu hình build.
- JavaScript/TypeScript có thể đặt mã tại `src/`, tài nguyên công khai tại `public/`, file manifest `package.json`, thư mục phụ thuộc `node_modules/`.
- Go thường dùng `go.mod` làm điểm xác định module, với các package được tổ chức theo thư mục; không bắt buộc bố cục `src/` giống Python.
- Dự án web có thể có thêm thư mục asset, migration, static content và file cấu hình triển khai.

Điều quan trọng là **tính nhất quán và khả năng tìm thấy**, không phải bắt chước một cây thư mục bất kể ngôn ngữ.

### 7.3. Chia theo tầng hay theo tính năng?

Có hai cách phổ biến:

**Theo tầng kỹ thuật:**

```text
src/
├── controllers/
├── services/
├── repositories/
└── models/
```

**Theo tính năng/ngữ cảnh:**

```text
src/
├── users/
│   ├── api.py
│   ├── service.py
│   └── repository.py
└── orders/
    ├── api.py
    ├── service.py
    └── repository.py
```

Cách thứ nhất tập trung các thành phần có vai trò kỹ thuật giống nhau; cách thứ hai gom các phần của một tính năng. Cả hai đều có ưu và nhược điểm về tính đóng gói, phụ thuộc và khả năng mở rộng. Với dự án nhỏ, cấu trúc đơn giản thường đủ; khi tính năng và đội nhóm lớn lên, cần điều chỉnh dựa trên ranh giới trách nhiệm thực tế.

## 8. Tách mã nguồn, dữ liệu, cấu hình và kết quả sinh ra

### 8.1. Mã nguồn và dữ liệu đầu vào

Không nên trộn mã nguồn với những tệp dữ liệu tạm có thể bị thay thế ngoài ý muốn. Ví dụ:

```text
project/
├── src/                  # Mã
├── tests/                # Kiểm thử
├── data/
│   └── sample/           # Dữ liệu mẫu được duyệt
└── output/               # Báo cáo sinh ra khi chạy (thường không commit)
```

Tách nơi sinh `output/` khỏi nơi chứa đầu vào giúp tránh chạy lần sau đọc nhầm kết quả cũ làm dữ liệu mới. Nếu pipeline có nhiều bước, đặt tên và định dạng dữ liệu trung gian rõ ràng, hoặc dùng hệ thống quản lý artefact phù hợp.

### 8.2. Cấu hình và bí mật

Cấu hình bao gồm cổng dịch vụ, URL của phụ thuộc, thời gian chờ, giới hạn tài nguyên, bật/tắt tính năng và đường dẫn đến tệp dữ liệu. Cần phân biệt:

- **Giá trị mặc định công khai:** có thể đặt trong file cấu hình của repository.
- **Giá trị phụ thuộc môi trường:** khác nhau giữa local, test, staging, production; nên được cấp qua cơ chế cấu hình của môi trường.
- **Bí mật:** mật khẩu, token, private key, thông tin xác thực; sử dụng kho secret hoặc cơ chế quản lý bí mật phù hợp, không commit vào mã nguồn.

Một tệp `.env.example` có thể mô tả tên biến mà không chứa bí mật thật:

```dotenv
APP_PORT=8080
DATABASE_URL=postgresql://localhost:5432/gradebook
LOG_LEVEL=INFO
```

Tệp ví dụ chỉ là mô tả; định dạng `.env` không phải tiêu chuẩn mà mọi ứng dụng tự đọc. Cần có công cụ hoặc mã chủ động nạp biến, đồng thời phải quyết định rõ giá trị ưu tiên nếu cấu hình được đặt từ nhiều nguồn.

### 8.3. Phụ thuộc và môi trường phát triển

Không nên đặt thư viện tải về, môi trường ảo hoặc output biên dịch lẫn vào phần mã do nhóm tự viết:

```text
project/
├── src/                  # Do nhóm viết
├── tests/                # Do nhóm viết
├── .venv/                # Môi trường ảo Python, thường không commit
├── build/                # Kết quả build, thường không commit
└── dist/                 # Gói phân phối, thường không commit
```

Thực tế, mỗi hệ sinh thái có tệp manifest và lockfile tương ứng để mô tả phiên bản phụ thuộc. Lockfile thích hợp giúp tái lập môi trường, nhưng không thay thế việc kiểm tra môi trường hệ điều hành, phiên bản runtime và phụ thuộc bên ngoài.

### 8.4. Git theo dõi những gì?

Git chủ yếu theo dõi nội dung và tên tệp đã được đưa vào lịch sử; **thư mục rỗng thường không được theo dõi trực tiếp**. Tệp `.gitignore` chứa mẫu loại trừ các tệp **chưa được theo dõi** khỏi thao tác thêm thông thường, ví dụ:

```gitignore
.venv/
__pycache__/
*.pyc
build/
dist/
output/
.env
```

Nếu một bí mật đã được commit, thêm nó vào `.gitignore` **không làm bí mật biến mất khỏi lịch sử Git**. Cần xử lý theo quy trình xoay vòng/thu hồi thông tin xác thực và quản lý lịch sử thích hợp.

Tương tự, không phải mọi tệp kết quả đều phải bị bỏ qua: một số dự án chủ động version các file sinh ra vì lý do đóng gói hoặc kiểm thử. Quyết định phải được ghi rõ và nhất quán.

## 9. Quy tắc đặt tên và thiết kế đường dẫn

Tên dễ hiểu giúp giảm công sức tìm kiếm và giảm nhầm lẫn trong tự động hóa:

- Dùng tên phản ánh trách nhiệm: `user_repository.py`, `test_grading.py`, `migration_2026_11.sql`.
- Thống nhất quy tắc chữ hoa/thường, dấu phân cách trong tên và cách đặt số thứ tự.
- Tránh trùng tên với mô-đun chuẩn/thư viện quan trọng, ví dụ đặt file Python là `json.py` hay `typing.py` có thể gây lỗi import khó hiểu.
- Tránh đặt tên tệp phụ thuộc ngày tháng nếu logic chỉ cần “báo cáo mới nhất”; khi cần lưu phiên bản theo thời gian, định nghĩa định dạng và múi giờ rõ ràng.
- Cân nhắc độ dài đường dẫn, ký tự đặc biệt, dấu cách, Unicode và quy tắc dành riêng của nền tảng.

**Phân biệt hoa/thường:** trên nhiều hệ thống Linux, `Report.csv` và `report.csv` là hai tên khác nhau; trên cấu hình Windows/macOS thông dụng, chúng có thể tham chiếu cùng mục nhập. Không được dựa vào một giả định tuyệt đối vì hành vi có thể phụ thuộc hệ thống tệp và cấu hình.

**Dấu cách trong đường dẫn:** câu lệnh shell cần trích dẫn thích hợp để một đường dẫn có dấu cách không bị tách thành nhiều đối số. Ví dụ trong Bash:

```bash
cd "/home/linh/My Projects/gradebook"
cat "data/semester 1.csv"
```

Trong PowerShell:

```powershell
Set-Location "C:\Users\Linh\My Projects\gradebook"
Get-Content "data\semester 1.csv"
```

Đừng tự xử lý tên tệp bằng cách tách chuỗi tại khoảng trắng. Khi chạy chương trình từ mã, nên dùng API truyền mảng đối số; tránh xây dựng một chuỗi lệnh shell từ đầu vào không tin cậy.

## 10. Những lỗi hay gặp và cách tìm nguyên nhân

### 10.1. `FileNotFoundError` khi tệp rõ ràng có trên máy

Kiểm tra theo thứ tự:

1. In **CWD hiện tại** và chính xác đường dẫn mà chương trình cố mở.
2. Xác định đường dẫn đó đang được giải từ CWD, từ gốc dự án hay từ thư mục script.
3. Kiểm tra tên tệp, phần mở rộng, dấu gạch, chữ hoa/thường.
4. Kiểm tra tệp có thật trong môi trường đang chạy (máy local, container, CI) hay không.
5. Kiểm tra quyền truy cập; không nhầm lỗi không tồn tại với lỗi thiếu quyền.

Trong Python:

```python
from pathlib import Path

relative = Path("data/students.csv")
print("CWD:", Path.cwd())
print("Đường dẫn được suy ra:", relative.resolve())
print("Có tồn tại?", relative.exists())
print("Là tệp?", relative.is_file())
```

`exists()` và `is_file()` chỉ cho biết quan sát tại thời điểm kiểm tra; đường dẫn có thể thay đổi trước khi mở và một số lỗi truy cập cần được xử lý khi thao tác thật. Cách điều tra này dùng cho dữ liệu thông thường; không nên dùng như một bảo đảm an toàn đối với đường dẫn do bên ngoài có ý đồ xấu kiểm soát.

### 10.2. Script chạy được ở terminal nhưng lỗi trong IDE hoặc CI

Các môi trường có thể thiết lập CWD khác nhau. Hãy so sánh CWD, biến môi trường, runtime, tham số lệnh và tệp có sẵn trong từng môi trường. Nếu script yêu cầu chạy từ gốc dự án, ghi rõ và cấu hình task runner đúng. Nếu muốn linh hoạt hơn, truyền đường dẫn bằng tham số hoặc tính mốc theo vị trí package/tệp script phù hợp.

### 10.3. Thư mục có tồn tại nhưng ứng dụng không ghi được

Đường dẫn đúng chưa đủ: tài khoản chạy có thể không có quyền ghi, thiết bị có thể hết dung lượng, thư mục được mount read-only, quota đã hết hoặc file bị khóa. Kiểm tra lỗi hệ điều hành trả về; đừng “chữa” bằng cách chạy toàn bộ ứng dụng với quyền quản trị cao hơn nếu chưa cần.

### 10.4. Tệp đọc được nhưng chữ tiếng Việt lỗi

Hệ thống tệp lưu byte; **encoding** quyết định cách biến byte thành ký tự. Khi làm việc với văn bản trong bài học, nên khai báo `encoding="utf-8"` và bảo đảm nguồn dữ liệu thật sự dùng UTF-8. Với tệp CSV, còn phải xác định dấu phân cách, quy tắc quote và newline. Đừng nhầm lỗi mã hóa với lỗi đường dẫn.

### 10.5. Đường dẫn trong container khác đường dẫn trên máy chủ

Ví dụ file trên máy host ở `/srv/data/orders.csv` có thể được mount vào container tại `/app/data/orders.csv`. Bên trong container, tiến trình nhìn thấy đường dẫn **theo namespace và mount** của container. Chỉ định đường dẫn host vào mã chạy trong container không tự làm nó truy cập được tệp.

Dockerfile có thể đặt `WORKDIR /app` để xác định CWD mặc định của lệnh chạy trong image; khi chạy container, cấu hình có thể được ghi đè. Vì thế, khi sửa lỗi đường dẫn trên môi trường triển khai, kiểm tra đồng thời **working directory, mount, quyền và vị trí file trong container**.

## 11. Ví dụ ứng dụng: đọc dữ liệu theo cấu trúc dự án

Giả sử xây một công cụ nhỏ phân tích điểm sinh viên:

```text
gradebook/
├── README.md
├── data/
│   └── students.csv
├── src/
│   └── gradebook/
│       ├── __init__.py
│       └── statistics.py
└── scripts/
    └── summarize.py
```

Tệp `data/students.csv` có nội dung:

```csv
name,score
An,8.0
Binh,7.5
Chi,9.0
```

Vì `scripts/summarize.py` nằm ngay dưới `scripts/`, có thể viết:

```python
# scripts/summarize.py
from pathlib import Path
import csv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_FILE = PROJECT_ROOT / "data" / "students.csv"

scores: list[float] = []
with DATA_FILE.open(encoding="utf-8", newline="") as file:
    reader = csv.DictReader(file)
    for row in reader:
        scores.append(float(row["score"]))

if not scores:
    raise ValueError("Không có bản ghi điểm hợp lệ")

average = sum(scores) / len(scores)
print(f"Số sinh viên: {len(scores)}")
print(f"Điểm trung bình: {average:.2f}")
```

Chạy ví dụ với Python phù hợp:

```bash
cd /duong/dan/toi/gradebook
python scripts/summarize.py
```

Đầu ra dự kiến trên dữ liệu mẫu:

```text
Số sinh viên: 3
Điểm trung bình: 8.17
```

Lưu ý: ví dụ giả định dữ liệu hợp lệ và `scripts` nằm đúng một cấp dưới gốc dự án. Trong ứng dụng thực tế, cần xử lý lỗi định dạng CSV, dữ liệu thiếu, số không hợp lệ và đường dẫn do người dùng cung cấp. Khi nội dung được tách thành package dùng lại, logic tính điểm có thể chuyển vào `src/gradebook/statistics.py`, còn `summarize.py` chỉ làm nhiệm vụ giao tiếp đầu vào/đầu ra.

### 11.1. Vì sao không đặt mọi thứ trong một tệp?

Nếu cùng một hàm vừa tìm đường dẫn, đọc CSV, chuyển đổi kiểu dữ liệu, tính thống kê và in báo cáo, kiểm thử sẽ khó tách phần toán học khỏi I/O. Tách trách nhiệm giúp:

- Kiểm thử phép tính trên danh sách số **không cần tệp thật**.
- Kiểm thử đọc CSV bằng tệp mẫu nhỏ độc lập.
- Thay dữ liệu lấy từ CSV bằng cơ sở dữ liệu hay API mà ít thay đổi logic tính toán.
- Tránh việc phải thay CWD chỉ để gọi một hàm.

Ví dụ phần logic thuần:

```python
def mean(scores: list[float]) -> float:
    if not scores:
        raise ValueError("Danh sách điểm rỗng")
    return sum(scores) / len(scores)
```

Hàm này không cần biết tệp nằm ở đâu. Đây là sự kết nối giữa **thiết kế mô-đun**, **thuật toán** và **khả năng kiểm thử**.

## 12. Kiểm thử hành vi liên quan đến đường dẫn

Một nguyên tắc tốt là mã xử lý dữ liệu nên nhận **đường dẫn hoặc luồng dữ liệu** từ bên ngoài, thay vì tự động giả định một CWD cố định. Khi viết test, hãy sử dụng thư mục tạm để các ca kiểm thử không ghi đè tệp thật.

Ví dụ với `pytest`:

```python
from pathlib import Path

def count_nonempty_lines(path: Path) -> int:
    with path.open(encoding="utf-8") as file:
        return sum(bool(line.strip()) for line in file)

def test_count_nonempty_lines(tmp_path: Path):
    sample = tmp_path / "sample.txt"
    sample.write_text("dòng 1\n\n dòng 2 \n", encoding="utf-8")

    assert count_nonempty_lines(sample) == 2
```

`tmp_path` là fixture do pytest cung cấp, tạo một đường dẫn tạm dùng riêng cho ca kiểm thử. Test không cần giả định có một tệp `data/sample.txt` trong thư mục chạy, nên dễ lặp lại và ít gây tác động phụ.

Với chương trình có yêu cầu hoạt động từ nhiều CWD, cần kiểm thử **đúng hợp đồng**: nếu script quảng bá rằng có thể chạy từ bất kỳ đâu, thử chạy ở một thư mục khác; nếu công cụ yêu cầu chạy từ gốc dự án, bảo đảm tài liệu và task runner thực thi đúng quy ước.

## 13. Bảo mật: đường dẫn là một phần của bề mặt tấn công

Khi ứng dụng nhận tên tệp từ HTTP request hoặc người dùng khác, việc nối vào thư mục dữ liệu có thể dẫn đến **path traversal**:

```text
Thư mục được phép: /srv/app/uploads
Tên yêu cầu:      ../../etc/passwd
```

Nếu chương trình dùng `uploads / user_input` mà không bảo vệ, đường dẫn có thể thoát khỏi vùng được phép. Chỉ kiểm tra chuỗi có chứa `..` hay không **không phải biện pháp đủ tin cậy**: còn có đường dẫn tuyệt đối, symlink, cách mã hóa và các quy tắc nền tảng.

Một cách tốt hơn trong thiết kế ứng dụng là **không cho người dùng quyết định đường dẫn vật lý**: dùng một mã định danh ổn định, ánh xạ mã đó tới tệp do máy chủ quản lý, phân quyền và kiểm tra dữ liệu. Với những trường hợp buộc phải hỗ trợ đường dẫn con, cần giới hạn phạm vi, xử lý canonical path, symlink, quyền và khả năng thay đổi đồng thời của hệ thống tệp.

Ví dụ chỉ để giải thích việc kiểm tra ranh giới trong môi trường không có tác nhân có thể thay symlink đồng thời:

```python
from pathlib import Path

BASE = Path("/srv/app/uploads").resolve()
requested = (BASE / "reports" / "today.csv").resolve()

if not requested.is_relative_to(BASE):
    raise ValueError("Đường dẫn nằm ngoài thư mục cho phép")
```

`Path.is_relative_to` có từ Python 3.9. Kiểm tra trên **đường dẫn đã giải** sẽ hữu ích hơn kiểm tra tiền tố chuỗi, nhưng **chưa đủ chống tấn công race/symlink** khi kẻ tấn công có quyền thay đổi hệ thống tệp giữa lúc kiểm tra và mở tệp. Những hệ thống cần mức bảo đảm này nên dùng thiết kế lưu trữ theo ID hoặc các API mở tệp tương đối với directory handle và chính sách không theo symlink phù hợp nền tảng.

Tổ chức thư mục rõ ràng giúp kiểm soát bảo mật: tách tài nguyên công khai và riêng tư, tách dữ liệu do người dùng tải lên khỏi mã có thể thực thi, cấp quyền ghi tối thiểu và tránh để backup/secret trong thư mục phục vụ file tĩnh của web server.

## 14. Quy trình thực hành khi bắt đầu dự án mới

Một quy trình nhỏ giúp tránh phần lớn lỗi đường dẫn:

1. **Chọn thư mục gốc dự án:** đặt tên ngắn, có ý nghĩa và phù hợp với quy ước hệ sinh thái.
2. **Xác định điểm vào:** chương trình chạy bằng lệnh gì, từ CWD nào, bằng phiên bản runtime nào.
3. **Tạo các vùng trách nhiệm:** mã nguồn, bài kiểm thử, tài liệu, cấu hình, dữ liệu mẫu, kết quả sinh ra.
4. **Quyết định nguồn cấu hình đường dẫn:** tham số dòng lệnh, biến môi trường, cấu hình ứng dụng hay tài nguyên đóng gói cùng package.
5. **Tạo README và cấu hình phụ thuộc:** ghi rõ cách cài, chạy, test, build và nơi có thể tìm đầu ra.
6. **Thiết lập quản lý phiên bản:** đưa mã và cấu hình công khai cần thiết vào Git, bỏ qua file sinh ra và bí mật.
7. **Kiểm tra từ môi trường mới:** thử clone/cài lại, chạy test và chương trình theo tài liệu, xác nhận không phụ thuộc đường dẫn riêng trên máy tác giả.

Khi dự án lớn, có thể thêm quy ước cho migration, tài nguyên quốc tế hóa, bản dịch, container, hạ tầng triển khai và công cụ CI. Các thư mục đó nên xuất hiện vì **nhu cầu thật**, tránh tạo cấu trúc phức tạp quá sớm.

### 14.1. Mẫu checklist rà soát lỗi

| Câu hỏi | Nếu câu trả lời là “không” hoặc “chưa rõ” |
| --- | --- |
| Tôi có biết CWD khi tiến trình khởi động? | In `Path.cwd()` hoặc xem cấu hình launcher |
| Tôi biết đường dẫn đang tương đối với đâu? | Chọn mốc rõ ràng hoặc truyền đường dẫn tường minh |
| Tệp thật sự tồn tại trong môi trường chạy? | Kiểm tra mount, build package, CI artifact và input |
| Tiến trình có quyền cần thiết? | Kiểm tra account, ACL, permission, quota |
| Đường dẫn hoạt động trên hệ điều hành mục tiêu? | Dùng path API, rà soát chữ hoa/thường, ký tự đặc biệt |
| Secret và output có tách khỏi mã nguồn? | Cập nhật cấu hình, kho bí mật, ignore và nơi ghi |
| Người khác có thể chạy theo README? | Kiểm tra với môi trường sạch, test và lệnh chạy |

## 15. Tự kiểm tra kiến thức

**Câu 1.** CWD là `/home/lan/projects/app`. Đường dẫn `../data/input.csv` hướng đến đâu?

**Trả lời:** `/home/lan/projects/data/input.csv`, vì `..` đưa về thư mục cha `projects` rồi đi vào `data`.

**Câu 2.** Tệp Python ở `project/scripts/load.py` nhưng được khởi chạy từ `/tmp` bằng đường dẫn tuyệt đối. `open("data/file.csv")` tìm ở đâu?

**Trả lời:** Trong `/tmp/data/file.csv`, vì đường dẫn tương đối được giải từ CWD của tiến trình theo mặc định. Vị trí lưu script không tự làm CWD đổi.

**Câu 3.** Vì sao nên dùng `Path(root) / "data" / "file.csv"` thay vì nối thủ công `root + "/data/file.csv"`?

**Trả lời:** API đường dẫn hiểu cú pháp đường dẫn của môi trường, thể hiện ý định nối thành phần rõ ràng và giảm các lỗi do dấu phân cách hoặc xử lý chuỗi. Tuy nhiên, đối với dữ liệu từ người dùng, vẫn phải kiểm soát đích và quyền.

**Câu 4.** Vì sao thêm `.env` vào `.gitignore` chưa đủ nếu trước đây đã commit mật khẩu?

**Trả lời:** `.gitignore` không tự xóa tệp đã được theo dõi khỏi lịch sử. Phải xử lý thông tin xác thực đã lộ, thay đổi/thu hồi secret và xử lý lịch sử khi cần.

**Câu 5.** Khi ứng dụng chuyển sang container, lệnh đọc `/home/lan/data.csv` không tìm được tệp dù tệp có trên host. Cần kiểm tra những gì?

**Trả lời:** Container có nhìn thấy tệp qua mount không, đường dẫn trong container là gì, CWD, quyền đọc và cấu hình tại thời điểm chạy. Hệ thống tên đường dẫn của container không tự giống host.

**Câu 6.** Trong một script xử lý điểm, phần tính trung bình có cần phụ thuộc vào thư mục chứa `students.csv` không?

**Trả lời:** Không. Có thể truyền danh sách số cho hàm tính trung bình độc lập với I/O; việc đọc dữ liệu và tìm đường dẫn thuộc phần nhập dữ liệu. Thiết kế đó giúp test dễ hơn.

**Câu 7.** Kiểm tra `requested.resolve().is_relative_to(BASE.resolve())` có đảm bảo an toàn tuyệt đối với thư mục mà người dùng khác có thể sửa symlink không?

**Trả lời:** Không. Nó giúp phát hiện nhiều trường hợp thoát khỏi thư mục ở thời điểm kiểm tra, nhưng thay đổi đồng thời giữa kiểm tra và mở tệp vẫn có thể tạo lỗ hổng. Cần chính sách lưu trữ và API phù hợp với mô hình đe dọa.

## 16. Ghi nhớ

Hệ thống tệp cung cấp một cách đặt tên và tổ chức tài nguyên theo thư mục. **Đường dẫn tuyệt đối** được hiểu từ một gốc; **đường dẫn tương đối** cần có thư mục cơ sở, thường là **CWD của tiến trình**. CWD khác với vị trí mã nguồn và cũng không nhất thiết trùng gốc dự án.

Một dự án dễ phát triển và vận hành cần tách rõ **mã nguồn, kiểm thử, dữ liệu, cấu hình, tài liệu và kết quả sinh ra**, đồng thời xác định tệp nào thuộc repository và tệp nào thuộc môi trường chạy. Khi gặp lỗi tệp, hãy kiểm tra CWD, đường dẫn thực, sự tồn tại trong đúng môi trường, quyền truy cập và quy tắc nền tảng trước khi thay đổi thuật toán. Hiểu những điều này là nền tảng để sử dụng terminal, IDE, công cụ build, hệ điều hành, container và các quy trình phát triển phần mềm một cách tin cậy.
