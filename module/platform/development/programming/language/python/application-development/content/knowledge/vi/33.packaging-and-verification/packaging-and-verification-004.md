# Kiểm chứng truy cập package data bằng `importlib.resources` khi ứng dụng được cài từ artifact

> **Trọng tâm bài học:** kiểm chứng dữ liệu đi cùng bản ứng dụng được cài từ artifact bằng cùng API tài nguyên mà ứng dụng sử dụng, không lấy khả năng đọc source làm bằng chứng. **Nguyên tắc cốt lõi:** chỉ kết luận trong phạm vi hợp đồng fixture khi có đủ bằng chứng về artifact, môi trường import và nội dung tài nguyên; thiếu tiền điều kiện phải báo chưa đủ điều kiện thay vì coi là đạt.

## Mục tiêu học tập

- Phân biệt bằng chứng về danh mục wheel, nguồn import và giá trị tài nguyên sau khi đọc.
- Viết biểu thức truy cập text, bytes và JSON theo package bằng `importlib.resources`, không phụ thuộc thư mục làm việc.
- Đối chiếu hợp đồng byte của banner với hợp đồng giá trị của JSON và xác định ca nào phát hiện sai lệch.
- Phân loại lỗi chuẩn bị môi trường, lỗi dữ liệu bắt buộc và kết quả đúng của ca thiếu tệp thông thường.
- Thiết kế tiêu chí nghiệm thu cùng vòng đời `as_file` mà không cài, chạy hay sửa môi trường fixture trong bài.

Một công cụ dòng lệnh có thể cần thông báo mặc định; một dịch vụ web có thể cần mẫu văn bản hoặc cấu hình nền. Nếu các tệp này nằm trong mã nguồn nhưng không đi theo bản đóng gói, ứng dụng vẫn có thể vượt qua kiểm thử tại máy phát triển rồi lỗi ở môi trường triển khai.

Bài này thuộc phần **Đóng gói và kiểm chứng** của mô-đun **PYTHON_APPLICATION_DEVELOPMENT**. Phạm vi là kiểm tra dữ liệu tĩnh đi cùng một bản phân phối ứng dụng Python, không phải kiểm thử API, cơ sở dữ liệu, tác vụ nền hay máy chủ WSGI/ASGI. Ví dụ dùng Python **3.12**, thư viện chuẩn và fixture lành tính do nhóm học tự sở hữu.

**Giới hạn của ví dụ:** đây là thiết kế kiểm chứng và phân tích kết quả kỳ vọng. Không có tuyên bố rằng wheel đã được tạo, cài hoặc kiểm thử trong bài. Không cần mạng, tải gói, cài thêm phụ thuộc, gọi dịch vụ hay sửa môi trường thật. Bài bắt đầu với giả định một môi trường kiểm chứng cục bộ đã được quy trình tin cậy chuẩn bị sẵn từ artifact của fixture. Nếu chưa có môi trường ấy, trạng thái là **chưa đủ điều kiện kiểm chứng**, không phải PASS.

## 1. Mệnh đề cần chứng minh

Câu hỏi không chỉ là “có đọc được một tệp JSON không?”, mà là:

> Bản ứng dụng được cài từ artifact đã chọn có cung cấp đúng những tài nguyên mà ứng dụng cần, qua cùng cơ chế truy cập dùng khi vận hành không?

Chia câu hỏi thành ba lớp bằng chứng:

| Lớp | Điều phải đối chiếu | Điều chưa thể kết luận chỉ từ lớp đó |
| --- | --- | --- |
| Artifact | Danh mục của wheel có các mục dữ liệu bắt buộc | Python sẽ import đúng bản đã cài |
| Môi trường | Interpreter, phiên bản phân phối và nguồn import thuộc fixture đã chuẩn bị | Nội dung dữ liệu đúng hợp đồng |
| Truy cập và nội dung | Đọc qua `importlib.resources`, đối chiếu giá trị cố định; ca thiếu tệp có kết quả đúng | Toàn bộ ứng dụng CLI hoặc web đã hoạt động đúng |

Luồng quyết định dưới đây mô tả việc đối chiếu bằng chứng đã được bàn giao, không phải yêu cầu tạo, cài hay chạy artifact:

```mermaid
flowchart TD
    A["Hợp đồng fixture và thông tin artifact"] --> B{"Môi trường đã đủ điều kiện?"}
    B -- "Không" --> C["Chưa đủ điều kiện kiểm chứng"]
    B -- "Có" --> D["Đối chiếu danh mục tài nguyên trong wheel"]
    D --> E["Truy cập tài nguyên theo package"]
    E --> F["Đối chiếu byte banner và giá trị JSON"]
    F --> G["Đối chiếu ca thiếu tệp thông thường"]
    G --> H{"Đủ bằng chứng và đúng hợp đồng?"}
    H -- "Có" --> I["Đạt trong phạm vi fixture"]
    H -- "Không" --> J["Ghi rõ phần thiếu hoặc sai hợp đồng"]
```

Ví dụ wheel là một kho ZIP có quy ước tên và bố cục riêng. Với fixture thuần Python này, tệp trong package sẽ hiện diện trong vùng cài package sau khi cài wheel theo quy trình chuẩn. Có tệp trong source tree không tự chứng minh có tệp trong wheel. Đây là hai đối tượng khác nhau cần kiểm chứng. [Đặc tả wheel của PyPA](https://packaging.python.org/en/latest/specifications/binary-distribution-format/)

Không coi các tình huống sau là bằng chứng thay thế:

- Đọc trực tiếp từ thư mục `src` rồi kết luận artifact đầy đủ.
- Kiểm thử trên bản cài editable, vốn có thể tiếp tục nhìn thấy dữ liệu nguồn.
- Chỉ thấy tên tài nguyên trong danh mục nhưng không kiểm tra nội dung qua API của ứng dụng.
- Thấy đúng chuỗi phiên bản rồi suy ra chắc chắn là đúng từng byte của wheel đã chọn.

## 2. Hợp đồng của fixture sở hữu nội bộ

### 2.1. Tên và dữ liệu cố định

Fixture mô phỏng một ứng dụng ghi chú đào tạo, không chứa dữ liệu cá nhân, thông tin xác thực hay địa chỉ dịch vụ.

| Thuộc tính | Giá trị của fixture |
| --- | --- |
| Tên distribution | `fixture-notes` |
| Phiên bản | `0.1.0` |
| Tên import package | `fixture_notes` |
| Artifact dự kiến | `fixture_notes-0.1.0-py3-none-any.whl` |
| Tài nguyên bắt buộc | `data/banner.txt`, `data/defaults.json` trong package |
| Tài nguyên cố ý không có | `data/not-shipped.txt` |

Tên distribution dùng với API metadata; tên import dùng với cơ chế import và tài nguyên. Hai tên này không cần giống nhau. `version("fixture-notes")` đọc phiên bản distribution đã được phát hiện trong môi trường; nó không đọc nội dung của `defaults.json`. [Metadata distribution trong Python 3.12](https://docs.python.org/3.12/library/importlib.metadata.html)

Bố cục nguồn dùng để mô tả fixture:

```text
fixture-project/
├── pyproject.toml
└── src/
    └── fixture_notes/
        ├── __init__.py
        └── data/
            ├── __init__.py
            ├── banner.txt
            └── defaults.json
```

Hai tệp `__init__.py` rỗng, không thực hiện thao tác lúc import. `data` là subpackage thông thường trong fixture này; bài không yêu cầu xử lý namespace package hoặc loader tùy biến.

Nội dung chính xác của `banner.txt` được đặc tả bằng byte literal để không mơ hồ về ký tự xuống dòng:

```python
b"DEMO DATA ONLY\n"
```

Tệp dùng UTF-8, không BOM, kết thúc bằng một byte LF. Nội dung `defaults.json` là JSON UTF-8 sau, có thể kết thúc bằng một LF:

```json
{"application": "demo-notes", "page_size": 20, "mode": "training"}
```

Hợp đồng kiểm tra JSON là **giá trị sau phân tích**, không phải khoảng trắng, thụt lề hay thứ tự các khóa. Ngược lại, hợp đồng banner kiểm tra cả byte, nên việc đổi LF thành CRLF sẽ làm ca kiểm tra byte thất bại.

### 2.2. Quan hệ với cấu hình đóng gói

Nếu fixture được quản lý bằng setuptools, phần cấu hình liên quan có thể biểu diễn như sau. Đây là **trích đoạn minh họa**, không phải toàn bộ `pyproject.toml` và không phải yêu cầu cài hoặc chạy backend:

```toml
[tool.setuptools.packages.find]
where = ["src"]
namespaces = false

[tool.setuptools.package-data]
"fixture_notes.data" = ["banner.txt", "defaults.json"]
```

Khóa `fixture_notes.data` là tên package, không phải đường dẫn thư mục nguồn. Hai tên tệp được chọn tương đối với package đó. Cần tránh quy tắc loại trừ mâu thuẫn. Setuptools có cơ chế `package-data` để chọn dữ liệu đi cùng package; ví dụ này đối chiếu tài liệu tại tag **v80.9.0**, không giả định backend nào đang cài trên máy người học. [Tài liệu setuptools v80.9.0 về dữ liệu package](https://github.com/pypa/setuptools/blob/v80.9.0/docs/userguide/datafiles.rst)

Danh mục liên quan **kỳ vọng** trong wheel, rút gọn phần metadata:

```text
fixture_notes/__init__.py
fixture_notes/data/__init__.py
fixture_notes/data/banner.txt
fixture_notes/data/defaults.json
fixture_notes-0.1.0.dist-info/METADATA
fixture_notes-0.1.0.dist-info/WHEEL
fixture_notes-0.1.0.dist-info/RECORD
```

Không có tiền tố `src/` trong các tên package của wheel này. `not-shipped.txt` không nằm trong hợp đồng artifact. Danh mục trên là đặc tả, không phải kết quả liệt kê một archive đã được kiểm tra.

## 3. Truy cập theo package thay vì thư mục làm việc

`resources.files("fixture_notes")` neo việc tìm tài nguyên vào package được import. Trên Python 3.12, đối số này có tên `anchor`; truyền vị trí như ví dụ giúp tránh dùng tên tham số cũ `package`. Tài nguyên không nhất thiết tồn tại như tệp thông thường trên hệ thống tệp. [API `importlib.resources` của Python 3.12](https://docs.python.org/3.12/library/importlib.resources.html)

```python
from importlib import resources
import json

root = resources.files("fixture_notes")
data = root.joinpath("data")

banner = data.joinpath("banner.txt").read_text(encoding="utf-8")
defaults = json.loads(
    data.joinpath("defaults.json").read_text(encoding="utf-8")
)
```

Với hợp đồng fixture ở trên, các giá trị kỳ vọng là:

```text
banner, biểu diễn bằng repr: 'DEMO DATA ONLY\n'
defaults, dạng dictionary: {'application': 'demo-notes', 'page_size': 20, 'mode': 'training'}
```

Đối tượng trả về từ `files` hỗ trợ giao thức `Traversable`. Các phép `joinpath`, `is_file`, `is_dir`, `read_text` và `read_bytes` cho phép làm việc với tài nguyên mà không phải biến nó thành `pathlib.Path`. Ghép từng thành phần bằng các lời gọi `joinpath` riêng cũng tương thích với những triển khai giao thức chưa hỗ trợ nhiều thành phần trong một lời gọi. [Giao thức tài nguyên trong Python 3.12](https://docs.python.org/3.12/library/importlib.resources.abc.html#module-importlib.resources.abc)

Trong toàn bộ ví dụ, các thành phần `data`, `banner.txt`, `defaults.json` và `not-shipped.txt` là hằng số do nhóm sở hữu fixture quy định. Không nhận tên tệp từ người dùng, không dò thư mục ngoài package và không thử biến thể đường dẫn.

### Cơ chế sai mục tiêu cần nhận ra

```python
# Không dùng làm phép kiểm chứng artifact:
from pathlib import Path

text = Path("src/fixture_notes/data/banner.txt").read_text(encoding="utf-8")
```

Đoạn trên kiểm tra sự hiện diện của một tệp nguồn tương đối với thư mục làm việc. Nó có thể thành công trong checkout dù wheel thiếu banner, hoặc thất bại khi đổi thư mục dù bản cài hoàn toàn đúng. Việc thêm một đường đọc dự phòng từ source để “chữa” kiểm thử sẽ che lỗi đóng gói thay vì chứng minh artifact tốt.

## 4. Ranh giới môi trường kiểm chứng artifact

Để kết quả có ý nghĩa, fixture giả định các điều kiện đã được quy trình chuẩn bị xác nhận:

1. Môi trường ảo chuẩn `venv` dùng CPython 3.12 và chỉ chứa bản fixture cần kiểm chứng.
2. Fixture được cài thông thường từ wheel cục bộ do nhóm sở hữu, không phải editable; không thực hiện bước cài trong bài này.
3. Thư mục kiểm chứng tách khỏi source tree. Không có `fixture_notes.py` hoặc thư mục `fixture_notes` cạnh bài kiểm thử gây che khuất bản đã cài.
4. Không bổ sung source tree vào đường tìm import qua `PYTHONPATH`, cấu hình IDE hoặc thủ thuật sửa `sys.path`.
5. Thông tin tiếp nhận artifact của quy trình chuẩn bị xác định wheel đã chọn. Nếu quy trình có mã băm, đó phải là giá trị thực từ quy trình, không tự điền một mã băm minh họa rồi coi như bằng chứng.

Bộ kiểm tra ở phần sau có thêm cổng kiểm tra phiên bản và nguồn import. Với **fixture wheel cài thông thường** này, tệp module phải nằm dưới vùng `purelib` hoặc `platlib` của interpreter. `sysconfig` cung cấp hai vùng cài đặt ấy; không cần viết cứng đường dẫn Linux hay Windows. [Các đường dẫn cài đặt trong Python 3.12](https://docs.python.org/3.12/library/sysconfig.html#installation-paths)

`Path.resolve()` và `Path.is_relative_to()` chỉ được dùng để đối chiếu nguồn module với vùng cài đặt đã biết. Chúng không dùng để tìm hoặc mở dữ liệu package. Cổng này được cố ý giới hạn cho fixture cài wheel thông thường, không phải phép thử phổ quát cho mọi loader. [Thao tác đường dẫn trong Python 3.12](https://docs.python.org/3.12/library/pathlib.html)

Ngay cả khi cổng này đạt, nó vẫn không chứng minh danh tính byte của wheel. Truy vết artifact và kiểm thử tài nguyên bổ trợ nhau, không thay thế nhau.

## 5. Sản phẩm mẫu: bộ kiểm tra tự chứa và kết quả tĩnh

**Kịch bản đầu-cuối:** nhóm đào tạo tiếp nhận wheel `fixture_notes-0.1.0-py3-none-any.whl` và môi trường fixture đã chuẩn bị theo mục 4. Đầu vào gồm hợp đồng banner, JSON, tên tệp cố ý vắng mặt và thông tin nhận diện bản phân phối ở mục 2. Sản phẩm đầu ra là mô-đun kiểm thử đầy đủ dưới đây cùng bảng kết quả kỳ vọng; chỉ khi có bằng chứng quan sát thật mới có thể lập kết luận kiểm chứng thực tế.

Mã sau là một mô-đun kiểm thử minh họa. Các hằng số kỳ vọng do hợp đồng fixture quy định, **không được đọc lại từ source tree làm đáp án**. Không có thao tác mạng, ghi dữ liệu package, cài đặt hay khởi động ứng dụng.

```python
from importlib import import_module, resources
from importlib.metadata import version
from pathlib import Path
import json
import sys
import sysconfig
import unittest


DISTRIBUTION = "fixture-notes"
PACKAGE = "fixture_notes"
EXPECTED_VERSION = "0.1.0"
EXPECTED_BANNER = b"DEMO DATA ONLY\n"
EXPECTED_DEFAULTS = {
    "application": "demo-notes",
    "page_size": 20,
    "mode": "training",
}


class InstalledPackageDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if sys.version_info[:2] != (3, 12):
            raise RuntimeError("Fixture yeu cau Python 3.12")
        if sys.prefix == sys.base_prefix:
            raise RuntimeError("Fixture yeu cau venv da chuan bi san")
        if version(DISTRIBUTION) != EXPECTED_VERSION:
            raise RuntimeError("Khong dung phien ban distribution cua fixture")

        package = import_module(PACKAGE)
        origin_text = getattr(package, "__file__", None)
        if origin_text is None:
            raise RuntimeError("Fixture yeu cau package cai thuong tu wheel")

        origin = Path(origin_text).resolve()
        install_roots = [
            Path(sysconfig.get_path(key)).resolve()
            for key in ("purelib", "platlib")
        ]
        if not any(origin.is_relative_to(root) for root in install_roots):
            raise RuntimeError("Nguon import khong thuoc vung cai cua fixture")

        cls.data = resources.files(package).joinpath("data")

    def test_required_resources_exist(self):
        self.assertTrue(self.data.is_dir())
        for name in ("banner.txt", "defaults.json"):
            with self.subTest(resource=name):
                self.assertTrue(self.data.joinpath(name).is_file())

    def test_banner_bytes_and_text(self):
        banner = self.data.joinpath("banner.txt")
        self.assertEqual(banner.read_bytes(), EXPECTED_BANNER)
        self.assertEqual(
            banner.read_text(encoding="utf-8"),
            EXPECTED_BANNER.decode("utf-8"),
        )

    def test_defaults_values(self):
        raw = self.data.joinpath("defaults.json").read_text(encoding="utf-8")
        self.assertEqual(json.loads(raw), EXPECTED_DEFAULTS)

    def test_ordinary_missing_resource(self):
        absent = self.data.joinpath("not-shipped.txt")
        self.assertFalse(absent.is_file())
        with self.assertRaises(FileNotFoundError):
            absent.read_text(encoding="utf-8")


if __name__ == "__main__":
    unittest.main(verbosity=2)
```

`unittest` cung cấp các phép đối chiếu và `assertRaises` để biến kỳ vọng thành kiểm tra có báo cáo. Ngoại lệ không mong đợi không bị bắt chung rồi chuyển thành thành công. [Các phép kiểm tra của `unittest` trong Python 3.12](https://docs.python.org/3.12/library/unittest.html#unittest.TestCase.assertRaises)

### Đối chiếu kỳ vọng, không phải nhật ký thực thi

Nếu tất cả tiền điều kiện và artifact đúng hợp đồng, kỳ vọng của mã trên là **4 ca đạt**, không lỗi chuẩn bị. Thời gian chạy, đường dẫn tuyệt đối và định dạng báo cáo chi tiết không phải giá trị cố định của bài.

| Ca kiểm tra | Kết quả kỳ vọng | Lỗi mà ca này làm lộ |
| --- | --- | --- |
| `test_required_resources_exist` | Có container `data` và hai tệp bắt buộc | Bỏ sót dữ liệu hoặc sai tên trong artifact |
| `test_banner_bytes_and_text` | Byte đúng `b"DEMO DATA ONLY\n"`; text tương ứng | Sai nội dung, BOM, đổi ký tự xuống dòng |
| `test_defaults_values` | Dictionary bằng `EXPECTED_DEFAULTS` | JSON không hợp lệ hoặc giá trị bị thay đổi |
| `test_ordinary_missing_resource` | `is_file()` là `False`; đọc tệp thiếu gây `FileNotFoundError` | Tệp không nên phát hành lại xuất hiện, hoặc hành vi đọc không đúng kỳ vọng fixture |

Ca thiếu tệp là tình huống âm thông thường trong cùng package. Nó không xóa hay đổi tên tài nguyên thật. Trong môi trường cài wheel thông thường của fixture, việc đọc tệp không tồn tại được kỳ vọng gây `FileNotFoundError`; bài không khẳng định mọi loader tùy biến đều phải có cùng chi tiết thông báo lỗi.

Không so khớp toàn bộ chuỗi thông báo hệ điều hành: đường dẫn và ngôn ngữ thông báo có thể khác. Đối chiếu lớp ngoại lệ là đủ cho hợp đồng này.

### Vì sao không chỉ kiểm tra tồn tại?

Giả sử wheel có `defaults.json` nhưng bên trong là `{}`. Ca tồn tại vẫn đạt, còn ca nội dung thất bại. Nếu banner chỉ khác một LF, ca kiểm tra byte vẫn phát hiện. Cả hai ví dụ đều cho thấy cần một đáp án độc lập, không chỉ một phép đọc “không bị lỗi”.

Ngược lại, metadata phiên bản đúng nhưng package đang import từ checkout thì không được tiếp tục kết luận artifact đạt. Lỗi ở `setUpClass` là dấu hiệu điều kiện kiểm chứng sai, không phải bằng chứng tệp dữ liệu bị thiếu trong wheel.

### Phân tích các quyết định thiết kế của sản phẩm mẫu

1. **Tách cổng môi trường khỏi ca dữ liệu:** `setUpClass` kiểm tra interpreter, venv, phiên bản và nguồn import trước. Nhờ vậy một bản import từ checkout không được hợp thức hóa bằng các ca đọc tài nguyên có vẻ thành công; lỗi chuẩn bị phải được báo riêng.
2. **Dùng đáp án độc lập và đúng mức so sánh:** banner so cả bytes lẫn text, còn JSON so dictionary. Cách này phát hiện BOM hoặc CRLF ở banner nhưng không báo lỗi chỉ vì JSON đổi thứ tự khóa; không lấy chính dữ liệu đang kiểm tra làm chuẩn.
3. **Truy cập bằng giao thức tài nguyên:** `files` và `joinpath` giữ mã ứng dụng độc lập với thư mục làm việc. Chỉ cổng xác nhận nguồn import dùng `Path`, không dùng đường dẫn source làm lối đọc dự phòng.
4. **Có nhánh ngoại lệ hữu hạn:** `not-shipped.txt` là tên hằng cố ý không hiện diện, nên `assertRaises(FileNotFoundError)` là hợp đồng của ca âm. Ngoại lệ ở tệp bắt buộc hoặc lỗi JSON vẫn phải lộ ra, không được bắt mọi lỗi rồi ghi nhận đạt.

## 6. Khi thư viện khác bắt buộc nhận đường dẫn tệp

Nếu bên nhận chỉ cần text hoặc bytes, giữ cách đọc trực tiếp như trên. Khi thực sự cần `Path`, có thể dùng `as_file` trong khối `with`. Context này có thể quản lý tài nguyên tạm; không dùng đường dẫn được cấp sau khi context kết thúc. [Vòng đời `as_file` trong Python 3.12](https://docs.python.org/3.12/library/importlib.resources.html#importlib.resources.as_file)

Ví dụ bộ chuyển tiếp chỉ đọc trong fixture:

```python
from importlib import resources
import json


def load_json_from_path(path):
    return json.loads(path.read_text(encoding="utf-8"))


resource = (
    resources.files("fixture_notes")
    .joinpath("data")
    .joinpath("defaults.json")
)
with resources.as_file(resource) as local_path:
    loaded = load_json_from_path(local_path)

# loaded la dictionary doc lap, khong phai duong dan tam.
```

Không trả về `local_path` cho tác vụ nền sẽ đọc sau đó. Nếu một thư viện thực hiện đọc trễ, thời gian sử dụng của nó phải nằm trọn trong context, hoặc thiết kế lại để nhận dữ liệu đã đọc. Ví dụ trên không sửa tệp trong package.

Điểm cần giữ riêng: wheel thường được cài ra hệ thống tệp; không nên nói ứng dụng cài từ wheel luôn đọc trực tiếp trong archive `.whl`. Khả năng trừu tượng hóa vị trí tài nguyên là lý do chọn API, không phải lời khẳng định về cách wheel đang được nạp trong fixture.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa trong quy trình đã được cho phép |
| --- | --- | --- |
| Không tìm được metadata `fixture-notes` | Interpreter hoặc môi trường chưa đúng | Đối chiếu môi trường fixture đã được bàn giao: interpreter, venv và tên distribution `fixture-notes`; thiếu xác nhận thì ghi chưa đủ điều kiện |
| Phiên bản khác `0.1.0` | Đang kiểm tra bản khác | Dừng kết luận về artifact đã chọn; đối chiếu metadata phiên bản với hồ sơ tiếp nhận `0.1.0`, chỉ tiếp tục khi đúng bản fixture |
| Nguồn import ngoài vùng cài | Có thể đang nhìn source hoặc bị che khuất | Làm rõ nguồn import; không sửa `sys.path` để ép ca đạt. Đối chiếu `__file__` đã resolve với `purelib`/`platlib` và điều kiện tách checkout ở mục 4 |
| Wheel thiếu mục bắt buộc | Lỗi lựa chọn dữ liệu khi đóng gói | Sửa khai báo ở nguồn, tạo artifact mới qua quy trình đóng gói được duyệt |
| Có tệp nhưng JSON khác đáp án | Nội dung không đúng hợp đồng | Đối chiếu fixture và phiên bản artifact, không đổi đáp án để hợp thức hóa; ghi rõ khóa/giá trị khác `EXPECTED_DEFAULTS`, chẳng hạn `page_size` bằng `25` thay vì `20` |
| Đọc tài nguyên bắt buộc gây lỗi | Artifact hoặc môi trường không đáp ứng hợp đồng | Giữ nguyên lỗi và bằng chứng; không đọc dự phòng từ checkout. Ghi tên tệp, lớp ngoại lệ và đối chiếu mục tương ứng trong danh mục wheel để tách thiếu tệp khỏi lỗi nội dung |
| `not-shipped.txt` đọc thành công | Ca âm không còn âm | Kiểm tra danh mục fixture, không tự xóa tệp trong môi trường cài; đánh dấu ca âm không đạt và chỉ rõ mục `fixture_notes/data/not-shipped.txt` ngoài hợp đồng nếu có |

Trong Python 3.12, truy vấn metadata của distribution không hiện diện có thể gây `PackageNotFoundError`. Phân biệt nó với `FileNotFoundError` khi đọc một tài nguyên thiếu: một lỗi thuộc lớp nhận diện bản phân phối, lỗi kia thuộc lớp truy cập dữ liệu. [Ngoại lệ metadata của Python 3.12](https://docs.python.org/3.12/library/importlib.metadata.html#importlib.metadata.PackageNotFoundError)

Tài nguyên đóng gói là đầu vào chỉ đọc của fixture. Nếu ứng dụng thật cần lưu tùy chọn người dùng hoặc dữ liệu phát sinh, đó là luồng lưu trữ riêng, không phải sửa `defaults.json` tại chỗ trong bản cài. [Khuyến nghị dữ liệu lúc chạy của setuptools v80.9.0](https://github.com/pypa/setuptools/blob/v80.9.0/docs/userguide/datafiles.rst#accessing-data-files-at-runtime)

## Bài thực hành

Các bài dưới đây chỉ yêu cầu phân tích tĩnh, viết biểu thức hoặc thiết kế bảng kết luận. Không tạo wheel, cài phụ thuộc, chạy mô-đun kiểm thử, gọi dịch vụ hay sửa tệp fixture; từng bài có đầu vào độc lập và không phải nhật ký thực thi.

1. **Cơ bản: chọn đúng điểm neo tài nguyên.** Cho distribution `fixture-notes`, import package `fixture_notes`, phiên bản `0.1.0`, hai tài nguyên `data/banner.txt` và `data/defaults.json`. Viết ba biểu thức Python: truy vấn phiên bản distribution, đọc bytes banner và đọc JSON thành dictionary. Đầu ra gồm ba biểu thức và một câu giải thích vì sao không dùng tên distribution làm điểm neo tài nguyên. Không dùng đường dẫn source hay phụ thuộc thư mục làm việc.
2. **Đối chiếu nội dung ở trường hợp biên.** Hợp đồng vẫn là banner `b"DEMO DATA ONLY\n"` và JSON có `page_size` bằng số `20`. Ba mẫu độc lập là A: banner `b"DEMO DATA ONLY\r\n"`; B: JSON `{"mode":"training","page_size":20,"application":"demo-notes"}`; C: JSON `{"application":"demo-notes","page_size":"20","mode":"training"}`. Với các phần còn lại đúng hợp đồng, lập bảng ba dòng nêu ca kiểm tra liên quan, kết quả kỳ vọng và lý do; chỉ rõ vì sao không so chuỗi JSON thô.
3. **Phân loại lỗi ở ba môi trường độc lập.** A không tìm thấy metadata `fixture-notes`. B vượt qua mọi cổng môi trường nhưng đọc `banner.txt` gây `FileNotFoundError`. C vượt qua mọi cổng, hai tệp bắt buộc đúng hợp đồng, còn `not-shipped.txt` có `is_file() == False` và đọc gây `FileNotFoundError`. Lập bảng ba dòng: lớp vấn đề, có được kết luận gì về dữ liệu artifact, bước đối chiếu tiếp theo; không yêu cầu thông báo lỗi hệ điều hành giống hệt nhau.
4. **Tổng hợp: thiết kế bảng nghiệm thu.** Cho bốn hồ sơ giả định độc lập: A có đủ thông tin tiếp nhận artifact, điều kiện mục 4 và bằng chứng đạt bốn ca ở mục 5; B giống A nhưng nguồn import chưa xác định; C giống A nhưng banner sai byte; D có nguồn import hợp lệ và hai tên tệp bắt buộc trong wheel, nhưng chưa đối chiếu nội dung và ca âm. Đầu ra gồm bảng phân loại từng hồ sơ thành `ĐẠT TRONG PHẠM VI FIXTURE`, `KHÔNG ĐẠT` hoặc `CHƯA ĐỦ ĐIỀU KIỆN/BẰNG CHỨNG`, cùng ba quy tắc nghiệm thu dạng Given–When–Then. Không tuyên bố bất kỳ hồ sơ nào là kết quả chạy thật của bài học.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Với các import `from importlib import resources`, `from importlib.metadata import version` và `import json`, ba biểu thức là:

```python
version("fixture-notes")
resources.files("fixture_notes").joinpath("data").joinpath("banner.txt").read_bytes()
json.loads(resources.files("fixture_notes").joinpath("data").joinpath("defaults.json").read_text(encoding="utf-8"))
```

Metadata tra theo tên distribution, còn `files` tra theo import package. Dùng `fixture-notes` làm anchor không thể hiện đúng package `fixture_notes` của fixture; đúng metadata không thay thế cho đúng nguồn import.

**Bài 2.** Bảng kỳ vọng:

| Mẫu | Ca liên quan | Kết quả kỳ vọng và lý do |
| --- | --- | --- |
| A | `test_banner_bytes_and_text` | Không đạt: bytes CRLF khác LF, dù một cách đọc text có thể chuẩn hóa xuống dòng |
| B | `test_defaults_values` | Đạt: dictionary sau phân tích có đúng khóa, kiểu và giá trị, bất kể thứ tự khóa |
| C | `test_defaults_values` | Không đạt: chuỗi `"20"` khác số nguyên `20` trong hợp đồng |

So chuỗi JSON sẽ làm khác biệt trình bày trở thành lỗi giả. So giá trị sau phân tích giữ đúng phạm vi yêu cầu, còn banner có hợp đồng byte nên cần `read_bytes`.

**Bài 3.** Ba trường hợp phải được tách riêng:

| Môi trường | Lớp vấn đề | Kết luận và đối chiếu tiếp theo |
| --- | --- | --- |
| A | Chuẩn bị/nhận diện distribution | Chưa đủ điều kiện; đối chiếu interpreter và môi trường được bàn giao, chưa kết luận tài nguyên trong wheel bị thiếu |
| B | Truy cập tài nguyên bắt buộc | Không đạt hợp đồng truy cập fixture; đối chiếu danh mục artifact và tên tài nguyên, không thay bằng đường đọc source |
| C | Nhánh thiếu tệp thông thường | Riêng ca âm đạt kỳ vọng; giữ bằng chứng `is_file` và lớp ngoại lệ, nhưng không suy ra danh tính byte của wheel từ ca âm |

`PackageNotFoundError` ở A thuộc metadata; `FileNotFoundError` chỉ là thành công khi đúng vị trí ca âm như C, không phải khi đọc banner ở B.

**Bài 4.** Bảng quyết định cho dữ kiện giả định:

| Hồ sơ | Nhãn thiết kế | Giải thích |
| --- | --- | --- |
| A | ĐẠT TRONG PHẠM VI FIXTURE | Đủ ba lớp bằng chứng và bốn ca đúng hợp đồng; không suy rộng sang CLI/web hay artifact khác |
| B | CHƯA ĐỦ ĐIỀU KIỆN/BẰNG CHỨNG | Chưa biết đang kiểm tra bản import nào nên kết quả đọc chưa chứng minh bản cài từ artifact |
| C | KHÔNG ĐẠT | Có sai lệch byte được đối chiếu với đáp án độc lập, không được đổi đáp án để hợp thức hóa |
| D | CHƯA ĐỦ ĐIỀU KIỆN/BẰNG CHỨNG | Tên tệp và nguồn import chưa chứng minh nội dung hoặc nhánh thiếu tệp đúng hợp đồng |

Ba quy tắc nghiệm thu có thể là:

- **Given** artifact và môi trường đã được nhận diện, **When** cả bốn ca đều đúng hợp đồng, **Then** chỉ ghi nhận đạt trong phạm vi fixture đã chọn, kèm bằng chứng quan sát.
- **Given** nguồn import chưa xác định, **When** ca đọc dữ liệu có vẻ đạt, **Then** vẫn ghi chưa đủ điều kiện và không kết luận artifact tốt hay hỏng.
- **Given** môi trường đã hợp lệ, **When** banner sai byte hoặc JSON sai giá trị, **Then** ghi không đạt hợp đồng tương ứng, giữ nguyên đáp án và không che lỗi bằng source.

Các nhãn trên chỉ là đáp án phân tích hồ sơ giả định, không phải biên bản kiểm chứng đã được thực hiện.

</details>

## Câu hỏi tự kiểm tra

Không cần cài hoặc thực thi ví dụ để trả lời các câu sau. Mỗi ca là một tình huống độc lập, giữ nguyên các dữ kiện khác của fixture.

1. Trong source có đủ hai tài nguyên, nhưng danh mục wheel thiếu `banner.txt`. Có thể kết luận đạt vì bài kiểm thử ở checkout vẫn đọc được banner không?
2. Wheel đúng hợp đồng, nhưng cổng môi trường cho biết module import từ source tree. Kết quả đó chứng minh wheel hỏng hay phép kiểm chứng chưa hợp lệ?
3. `defaults.json` trong wheel chứa `"page_size": 25`, còn hợp đồng là `20`. Ca nào phát hiện? Có nên lấy chính JSON trong wheel làm đáp án mới không?
4. `not-shipped.txt` không có và thao tác đọc gây `FileNotFoundError`. Đó là lỗi của cả bộ kiểm tra hay kết quả mong muốn của ca âm?
5. Một bộ chuyển tiếp trả `local_path` ra ngoài `with resources.as_file(resource)`, rồi tác vụ nền mới đọc nó. Hợp đồng vòng đời nào bị vi phạm?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Không. Bằng chứng từ source không thay thế được mục bị thiếu trong artifact; chưa đạt yêu cầu đóng gói.
2. Phép kiểm chứng chưa hợp lệ. Cần tách lỗi môi trường khỏi kết luận về nội dung wheel.
3. `test_defaults_values` phát hiện sự khác biệt. Không tự lấy đầu ra đang kiểm tra làm đáp án, vì như vậy kiểm tra trở thành tự xác nhận.
4. Là kết quả mong muốn trong `assertRaises(FileNotFoundError)`. Nếu một tệp bắt buộc gây cùng ngoại lệ ở ca đọc hợp lệ thì mới là lỗi ngoài kỳ vọng.
5. Đường dẫn do context cung cấp không có bảo đảm dùng được sau khi context kết thúc. Chỉ giữ dữ liệu đã đọc, hoặc bảo đảm việc đọc hoàn tất bên trong context.

</details>

## Checklist trước khi xuất bản

Checklist này dùng để rà soát thiết kế và hồ sơ bằng chứng; không đánh dấu hoàn tất các quan sát chưa thực hiện. Việc xuất bản artifact hoặc thực thi kiểm thử không thuộc hoạt động của bài.

- [ ] Ghi đúng distribution `fixture-notes`, import package `fixture_notes`, phiên bản `0.1.0` và artifact được bàn giao, không coi phiên bản là mã băm.
- [ ] Hồ sơ tiếp nhận chỉ rõ môi trường fixture cài thường từ wheel cục bộ, không phải editable; thiếu hồ sơ phải ghi chưa đủ điều kiện.
- [ ] Có bằng chứng cho Python 3.12, venv và nguồn import trong vùng `purelib` hoặc `platlib` của interpreter tương ứng.
- [ ] Thiết kế không thêm source vào `PYTHONPATH` hoặc `sys.path`, không dùng checkout làm đường đọc dự phòng.
- [ ] Danh mục artifact được đối chiếu với `data/banner.txt`, `data/defaults.json` và sự vắng mặt dự kiến của `data/not-shipped.txt` trong package fixture.
- [ ] Mọi phép đọc tài nguyên dùng `resources.files` và `joinpath` với tên hằng đã nêu, không phụ thuộc thư mục làm việc hay đầu vào bên ngoài.
- [ ] Hợp đồng banner kiểm tra đúng bytes UTF-8 không BOM, kết thúc LF; JSON kiểm tra dictionary sau phân tích thay vì chuỗi thô.
- [ ] Ca âm chỉ dùng tệp cố ý vắng mặt `not-shipped.txt`, đối chiếu `is_file()` và `FileNotFoundError`, không xóa hay đổi tên tệp thật.
- [ ] Lỗi chuẩn bị và lỗi đọc tài nguyên bắt buộc không bị bắt chung rồi đổi thành PASS; không so khớp nguyên chuỗi lỗi hệ điều hành.
- [ ] Nếu có `as_file`, bên nhận dùng xong đường dẫn trong context và chỉ giữ dữ liệu đã đọc sau đó; không chuyển đường dẫn tạm cho tác vụ đọc trễ.
- [ ] Kết luận chỉ rõ từng lớp bằng chứng và phân biệt kết quả kỳ vọng với kết quả quan sát; thiếu bằng chứng không được báo đã kiểm chứng thực tế.

## Ghi nhớ

Một kết luận kiểm chứng tốt phải nêu rõ **artifact nào, môi trường nào, hợp đồng dữ liệu nào và kết quả quan sát nào**. Trong bài này, các giá trị được cung cấp là đặc tả và kết quả tĩnh kỳ vọng; chưa có biên bản chạy thật để tuyên bố bản phát hành đã vượt qua kiểm chứng.

## Tài liệu tham khảo

- [Python 3.12: `importlib.resources`](https://docs.python.org/3.12/library/importlib.resources.html): tra `files`, cách đọc tài nguyên và vòng đời context `as_file` khi cần đường dẫn.
- [Python 3.12: `importlib.resources.abc`](https://docs.python.org/3.12/library/importlib.resources.abc.html#module-importlib.resources.abc): tra giao thức `Traversable` để không đồng nhất tài nguyên với tệp trên hệ thống tệp.
- [Python 3.12: `importlib.metadata`](https://docs.python.org/3.12/library/importlib.metadata.html): tra phiên bản distribution và phân biệt lỗi metadata với lỗi thiếu tài nguyên.
- [Python 3.12: `unittest.TestCase.assertRaises`](https://docs.python.org/3.12/library/unittest.html#unittest.TestCase.assertRaises): tra cách đối chiếu lớp ngoại lệ cho ca thiếu tệp thông thường.
- [PyPA: Binary distribution format](https://packaging.python.org/en/latest/specifications/binary-distribution-format/): tra bố cục wheel và phân biệt danh mục artifact với bằng chứng truy cập lúc vận hành.
- [Setuptools v80.9.0: Data Files Support](https://github.com/pypa/setuptools/blob/v80.9.0/docs/userguide/datafiles.rst): tra khai báo `package-data` và hướng dẫn truy cập dữ liệu package lúc chạy.
