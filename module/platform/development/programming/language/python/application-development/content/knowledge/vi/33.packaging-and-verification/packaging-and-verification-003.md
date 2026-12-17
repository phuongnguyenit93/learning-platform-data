# Tạo artifact trong môi trường tách biệt bằng backend đã chọn và kiểm tra nội dung cùng dữ liệu tài nguyên đi kèm

> **Trọng tâm bài học:** lập hợp đồng cho sdist, wheel và tài nguyên đi kèm, rồi đối chiếu bằng chứng nội dung của đúng lượt đóng gói. **Nguyên tắc cốt lõi:** tách biệt phụ thuộc build không thay thế kiểm tra payload, và kết quả kiểm tra tĩnh không chứng minh ứng dụng đã được cài đặt hoặc chạy thành công.

## Mục tiêu học tập

- Phân biệt frontend, backend, phụ thuộc build và phụ thuộc runtime trong fixture.
- Vẽ lại luồng dự kiến từ snapshot sạch qua sdist tới wheel mà vẫn giữ isolation.
- Đối chiếu năm tệp payload, metadata và ánh xạ entry point với hợp đồng đã cho.
- Phát hiện tài nguyên thiếu, thừa hoặc lệch byte bằng cách đọc hồ sơ tĩnh trên giấy.
- Lập kết luận tách riêng phần đã có bằng chứng, phần chưa đánh giá và phần ngoài phạm vi.

Một ứng dụng Python có thể đọc được template khi chạy từ thư mục mã nguồn nhưng lại thiếu template trong bản đóng gói. Vì vậy, kết quả cần xem xét không chỉ là thông báo build thành công mà còn là **những byte thực sự có trong artifact**.

Bài này thuộc chương **Đóng gói và kiểm chứng** của học phần xây dựng ứng dụng Python. Ví dụ dùng một công cụ dòng lệnh nhỏ; cách lập hợp đồng tài nguyên cũng áp dụng cho template của dịch vụ web, SQL tĩnh hoặc lược đồ JSON của ứng dụng.

> **Phạm vi:** đây là tài liệu thiết kế và đọc kết quả tĩnh. Mọi cây thư mục, lệnh, mã kiểm tra và đầu ra dưới đây đều là minh họa, **chưa được thực thi**. Chỉ xét fixture lành tính do nhóm sở hữu, ngoại tuyến, với công cụ và phụ thuộc đã được phê duyệt, chuẩn bị sẵn. Không yêu cầu build, cài đặt, chạy ứng dụng, khai thác archive, truy cập hệ thống đang hoạt động hay công bố gói.

## 1. Bối cảnh và giả định

Sau khi đọc, người học cần giải thích được:

- Frontend gọi backend nào và backend được cung cấp phụ thuộc build bằng cách nào.
- Vì sao môi trường build tách biệt khác môi trường chạy ứng dụng.
- Sự khác nhau giữa sdist và wheel, đặc biệt vị trí của mã nguồn và tài nguyên.
- Cách đối chiếu danh sách thành viên, metadata, entry point và nội dung tài nguyên mà không import ứng dụng.
- Bằng chứng nào còn thiếu trước khi có thể kết luận bản đóng gói sử dụng được.

Fixture `artifact-demo` chỉ tạo lời chào từ một tệp văn bản và một tệp JSON. Không có mạng, cơ sở dữ liệu, tác vụ nền, extension biên dịch hay phụ thuộc runtime bên ngoài. Đây là một lát cắt đóng gói, không phải bản triển khai web hoàn chỉnh.

Mốc công cụ được chọn cho ví dụ là **CPython 3.12**, frontend **build 1.6.1**, backend **setuptools 84.2.1**, installer **pip**. Hai bản build và setuptools nêu trên khai báo hỗ trợ Python từ 3.10, nên không xung đột với mốc 3.12. Đó là lựa chọn có chủ ý của fixture, không phải yêu cầu dùng bản mới nhất cho mọi dự án. [Metadata build 1.6.1](https://pypi.org/project/build/1.6.1/), [metadata setuptools 84.2.1](https://pypi.org/project/setuptools/84.2.1/).

## 2. Hiểu đúng các lớp tách biệt

### 2.1. Frontend và backend có trách nhiệm khác nhau

`python -m build` là lời gọi **frontend**. Giá trị `build-backend` trong `pyproject.toml` mới xác định bên tạo artifact. Với fixture này, backend là `setuptools.build_meta`. Frontend tổ chức môi trường và gọi các hook như `build_sdist`, `build_wheel`; backend quyết định cách biến cấu hình cùng mã nguồn thành sản phẩm. Các hook có thể báo thêm yêu cầu build, ngoài danh sách khởi đầu. [PEP 517: giao diện backend](https://peps.python.org/pep-0517/).

Có ba nhóm phụ thuộc cần phân biệt:

| Nhóm | Vai trò trong fixture | Không được suy diễn thành |
| --- | --- | --- |
| Công cụ điều phối | `build`, pip và phụ thuộc của chính chúng, đã có trong môi trường công cụ | Phụ thuộc runtime của ứng dụng |
| Phụ thuộc build | `setuptools==84.2.1`, khai báo ở `[build-system].requires` | Tất cả thư viện tình cờ có trong máy lập trình |
| Phụ thuộc runtime | Danh sách `[project].dependencies` rỗng | Môi trường build không cần backend |

`[build-system].requires` mô tả yêu cầu để khởi động hệ thống build; nó không phải danh sách thư viện mà người dùng ứng dụng cần khi chạy. [PEP 518: bảng build-system](https://peps.python.org/pep-0518/).

### 2.2. Isolation giải quyết điều gì?

Với hành vi mặc định, build tạo môi trường ảo tạm cho phụ thuộc build thay vì dựa vào toàn bộ môi trường phát triển. Việc máy lập trình đã có setuptools không thay thế yêu cầu cung cấp đúng backend cho môi trường tạm. [Cơ chế hoạt động của build](https://build.pypa.io/en/stable/explanation/how-it-works.html).

Nhưng cần tách ba ý:

- **Tách phụ thuộc:** hạn chế việc vô tình dùng thư viện đã cài sẵn.
- **Ngoại tuyến:** chính sách của môi trường và nguồn phụ thuộc trong ca này.
- **Tái lập byte-for-byte:** hai lần tạo ra artifact có cùng toàn bộ byte.

Ba ý không đồng nghĩa. Môi trường ảo không phải hộp cát bảo mật, không tự chặn mạng và không ngăn mã backend tiếp cận các quyền của tiến trình. Ghim một phiên bản backend cũng chưa chứng minh tái lập byte-for-byte. Với fixture này, nhóm chỉ chấp nhận mã thuộc quyền sở hữu, công cụ đã duyệt và môi trường ngoại tuyến được quản lý riêng.

## 3. Fixture và hợp đồng đóng gói

### 3.1. Cây nguồn giả định

Tất cả tệp văn bản trong fixture dùng UTF-8, kết thúc dòng LF. Cây dưới đây là toàn bộ đầu vào do nhóm chuẩn bị, không phải lệnh tạo thư mục:

```text
artifact-demo/
├── pyproject.toml
├── README.md
└── src/
    └── artifact_demo/
        ├── __init__.py
        ├── cli.py
        └── resources/
            ├── __init__.py
            ├── greeting.txt
            └── defaults.json
```

Hai tệp `__init__.py` để rỗng. Tài nguyên không đặt ở một thư mục `data/` ngoài package: chúng thuộc package `artifact_demo.resources`, đi cùng phiên bản của ứng dụng.

`README.md`:

```markdown
# Artifact demo

Fixture nội bộ minh họa đóng gói ứng dụng Python với tài nguyên tĩnh.
```

`src/artifact_demo/resources/greeting.txt` có một dòng, kể cả ký tự xuống dòng cuối:

```text
Xin chào, {name}!
```

`src/artifact_demo/resources/defaults.json` cũng có xuống dòng cuối:

```json
{"recipient": "Bạn", "schema_version": 1}
```

### 3.2. Khai báo backend và package

`pyproject.toml` của fixture:

```toml
[build-system]
requires = ["setuptools==84.2.1"]
build-backend = "setuptools.build_meta"

[project]
name = "artifact-demo"
version = "0.1.0"
description = "Fixture nội bộ kiểm tra tài nguyên đóng gói"
readme = "README.md"
requires-python = ">=3.12,<3.13"
dependencies = []

[project.scripts]
artifact-demo = "artifact_demo.cli:main"

[tool.setuptools]
package-dir = {"" = "src"}
include-package-data = false

[tool.setuptools.packages.find]
where = ["src"]
include = ["artifact_demo", "artifact_demo.*"]
namespaces = false

[tool.setuptools.package-data]
"artifact_demo.resources" = ["greeting.txt", "defaults.json"]
```

Đây là cấu hình setuptools qua `pyproject.toml`, với metadata dự án tĩnh và backend chỉ định rõ. Không cần một `setup.py` chỉ để gọi trực tiếp lệnh đóng gói cũ. [Cấu hình setuptools bằng pyproject.toml](https://setuptools.pypa.io/en/stable/userguide/pyproject_config.html).

`where` giới hạn vùng tìm package ở `src`; hai mẫu `include` bao phủ package gốc và các package con. Vì `namespaces = false`, fixture chủ động có `__init__.py` cho cả package tài nguyên. Mẫu tìm package dùng tên dạng dấu chấm, không phải đường dẫn `src/...`. [Package discovery của setuptools](https://setuptools.pypa.io/en/stable/userguide/package_discovery.html).

`package-data` liệt kê đích danh hai tệp cần mang theo. Với cơ chế này, chúng không cần thêm vào `MANIFEST.in` hay plugin quản lý phiên bản. `include-package-data = false` làm rõ rằng fixture không dựa vào cơ chế tự đưa thêm package data; **nó không vô hiệu hóa danh sách `package-data` tường minh**. Không đổi thành mẫu rộng như `"*"` chỉ để hết lỗi thiếu tệp. [Quy tắc package data](https://setuptools.pypa.io/en/stable/userguide/datafiles.html).

### 3.3. Mã tiêu thụ tài nguyên để đọc và phân tích

`src/artifact_demo/cli.py`:

```python
import json
from importlib.resources import files


def main() -> int:
    root = files("artifact_demo.resources")
    defaults = json.loads(
        root.joinpath("defaults.json").read_text(encoding="utf-8")
    )
    template = root.joinpath("greeting.txt").read_text(encoding="utf-8")
    print(template.format(name=defaults["recipient"]), end="")
    return 0
```

Theo phép thế trên giấy, lời chào sẽ là `Xin chào, Bạn!` kèm một xuống dòng. Đây **không phải kết quả chạy thử**.

`files()` trả về đối tượng truy cập tài nguyên, không hứa rằng tài nguyên luôn là một đường dẫn vật lý. Vì vậy mã không dựa vào thư mục làm việc hiện tại hoặc ghép `src/...`. Cách truyền anchor theo vị trí ở trên phù hợp với API Python 3.12; việc đổi tên tham số `package` thành `anchor` là thay đổi của 3.12. [importlib.resources của Python 3.12](https://docs.python.org/3.12/library/importlib.resources.html).

## 4. Thiết kế lượt build ngoại tuyến và tách biệt

### 4.1. Điều kiện đầu vào đã được chuẩn bị

Để hiểu khối lệnh minh họa, giả định người quản lý fixture đã cung cấp:

1. Một bản sao sạch đúng cây nguồn ở mục 3, có định danh snapshot.
2. Môi trường công cụ chứa đúng build 1.6.1, pip và toàn bộ phụ thuộc đã duyệt; phiên bản pip cụ thể được ghi trong hồ sơ môi trường.
3. Thư mục wheelhouse ngoại tuyến `/training/approved-wheels`, chứa đúng các wheel đã phê duyệt cho backend và mọi yêu cầu build liên quan. Hồ sơ duyệt ghi tên, phiên bản và hash thực của chúng.
4. Cấu hình môi trường đã được kiểm soát, không có đường dẫn phụ thuộc bổ sung ngoài wheelhouse này; không cho phép truy cập mạng.
5. Đường dẫn đầu ra `/training/artifacts/run-001` dành riêng cho lượt giả định, chưa chứa artifact cũ.

Không tự tải gói nếu wheelhouse thiếu. Nếu backend yêu cầu thêm một phụ thuộc chưa duyệt, đó là lý do dừng thiết kế lượt build để bổ sung phê duyệt, không phải lý do mở mạng hay bỏ isolation.

### 4.2. Lệnh tham chiếu, không thực thi

Giả định thư mục hiện tại là `/training/fixture/artifact-demo`. Cú pháp sau dành cho shell POSIX và chỉ mô tả lựa chọn cấu hình:

```sh
PIP_NO_INDEX=1 \
PIP_FIND_LINKS=/training/approved-wheels \
python -m build --installer pip --outdir /training/artifacts/run-001 .
```

`PIP_NO_INDEX` khiến pip bỏ qua package index; `PIP_FIND_LINKS` chỉ tới thư mục nguồn gói cục bộ. Chúng không tự tạo wheelhouse, không kiểm chứng phê duyệt của từng tệp và không phải tường lửa. [Tùy chọn tìm gói của pip](https://pip.pypa.io/en/stable/cli/pip_install/#install-no-index).

Các biến `PIP_*` trong thiết kế này áp dụng vì installer được chọn là pip. Không chuyển sang installer khác rồi mặc nhiên cho rằng nó dùng cùng các biến. [Biến môi trường của build](https://build.pypa.io/en/stable/reference/environment-variables.html).

Không có `--no-isolation`: bỏ isolation sẽ đổi điều kiện của bài, dùng môi trường hiện tại thay cho môi trường build tạm. Cũng không có thao tác cài wheel ứng dụng vào môi trường chạy. Build isolation có thể bao gồm việc frontend cung cấp phụ thuộc vào môi trường tạm, nhưng **bài này không thực hiện bất kỳ bước cài đặt nào**. [Tùy chọn dòng lệnh build](https://build.pypa.io/en/stable/reference/cli.html).

### 4.3. Vì sao không ghi đồng thời `--sdist --wheel`?

Với build 1.6.1, khi không chỉ định loại artifact, luồng mặc định là:

```text
Nguồn sạch
   │ backend tạo sdist
   ▼
sdist
   │ frontend dùng nội dung sdist làm đầu vào trung gian
   ▼
backend tạo wheel từ sdist
   ▼
sdist + wheel trong thư mục kết quả riêng
```

Sơ đồ dưới đây kết nối luồng tạo dự kiến với cổng kiểm tra nội dung. Các bước là thiết kế để đọc trên giấy, không phải tác vụ phải thực thi trong bài:

```mermaid
flowchart TD
    A["Snapshot nguồn sạch đã định danh"] --> B["Frontend và nguồn phụ thuộc ngoại tuyến đã duyệt"]
    B --> C["Backend trong môi trường build tách biệt"]
    C --> D["sdist dự kiến"]
    D --> E["Wheel dự kiến từ nội dung sdist"]
    E --> F["Đối chiếu payload, metadata và byte tài nguyên của cả hai"]
    F --> G{"Đủ bằng chứng và khớp hợp đồng tĩnh?"}
    G -->|Có| H["Kết luận giới hạn ở nội dung tĩnh"]
    G -->|Không| I["Ghi lỗi hoặc chưa đánh giá; sửa thiết kế đầu vào"]
```

Trong khi đó, `--sdist --wheel` tạo hai loại trực tiếp từ cây nguồn, không kiểm tra cùng quan hệ nguồn trung gian. Mặc định phù hợp hơn cho mục tiêu phát hiện sdist không đủ đầu vào. [Build: cách tạo hai loại distribution](https://build.pypa.io/en/stable/how-to/basic-usage.html).

Tuy nhiên, một tài nguyên không được dùng trong hook build có thể vắng mặt mà backend vẫn hoàn thành. Vì thế, ngay cả khi wheel được tạo từ sdist, vẫn cần hợp đồng nội dung dưới đây. Đó là suy luận từ thiết kế fixture: `greeting.txt` chỉ được đọc bởi `main()`, không bởi cấu hình metadata tĩnh.

## 5. Artifact dự kiến và hợp đồng nội dung

### 5.1. Hai tên tệp không nói lên cùng một việc

Tên dự kiến, **không phải tệp đã tạo**:

```text
artifact_demo-0.1.0.tar.gz
artifact_demo-0.1.0-py3-none-any.whl
```

sdist có một thư mục gốc `artifact_demo-0.1.0/`; `pyproject.toml` và `PKG-INFO` nằm dưới gốc đó. Tên distribution trong archive được chuẩn hóa nên dùng dấu gạch dưới dù metadata dự án đặt tên `artifact-demo`. [Định dạng sdist](https://packaging.python.org/en/latest/specifications/source-distribution-format/).

Wheel là archive ZIP. Trong ca thuần Python này, tag dự kiến `py3-none-any` biểu thị Python 3, không ràng ABI cụ thể và không ràng nền tảng cụ thể. Nó **không xóa** giới hạn `Requires-Python` mà dự án đã đặt. Wheel có vùng mã ứng dụng cùng thư mục `.dist-info`, không phải bản sao nguyên cây `src/`. [Định dạng wheel](https://packaging.python.org/en/latest/specifications/binary-distribution-format/).

### 5.2. Bảng đối chiếu bắt buộc

Trong bảng, cột sdist đã bỏ tiền tố `artifact_demo-0.1.0/` để dễ so sánh:

| Thành phần | Trong sdist | Trong wheel |
| --- | --- | --- |
| Package gốc | `src/artifact_demo/__init__.py` | `artifact_demo/__init__.py` |
| Mã CLI | `src/artifact_demo/cli.py` | `artifact_demo/cli.py` |
| Package tài nguyên | `src/artifact_demo/resources/__init__.py` | `artifact_demo/resources/__init__.py` |
| Template | `src/artifact_demo/resources/greeting.txt` | `artifact_demo/resources/greeting.txt` |
| Cấu hình mẫu | `src/artifact_demo/resources/defaults.json` | `artifact_demo/resources/defaults.json` |
| Cấu hình build | `pyproject.toml` | Không yêu cầu |
| Mô tả nguồn | `README.md` | Nội dung mô tả trong metadata, không yêu cầu tệp riêng |
| Metadata | `PKG-INFO` | `artifact_demo-0.1.0.dist-info/METADATA` |

Backend có thể bổ sung metadata như `.egg-info` trong sdist hoặc `top_level.txt` trong wheel. Không dùng số lượng toàn bộ thành viên như một hằng số chung cho mọi backend. Nhưng **payload ứng dụng** của fixture phải đúng năm tệp nêu trên, không thiếu và không thừa.

Danh sách cấm của hợp đồng này gồm `.env`, thư mục `.git`, môi trường ảo, cache bytecode, đầu ra cũ và bản sao dữ liệu vận hành. Không đưa bí mật thật vào fixture để thử cơ chế loại trừ. `.gitignore` cũng không được xem là hợp đồng nội dung artifact.

sdist và wheel có các quy tắc chọn tệp khác nhau; việc một tệp có trong sdist chưa chứng minh nó có trong wheel. Backend còn có thể sinh thêm tệp phục vụ phân phối. [Setuptools: kiểm soát tệp phân phối](https://setuptools.pypa.io/en/stable/userguide/miscellaneous.html).

## 6. Đọc kiểm tra tĩnh: từ danh sách tới nội dung

Trình tự kiểm tra hợp lý là:

1. Chọn chính xác hai artifact của cùng snapshot, cùng phiên bản và cùng lượt.
2. Đọc danh sách thành viên; đối chiếu payload bắt buộc và các tệp không được có.
3. Đọc metadata, entry point và tài nguyên nhỏ ngay trong archive.
4. So sánh byte tài nguyên giữa sdist, wheel và nội dung đã định nghĩa.
5. Ghi rõ kết luận nào đã có bằng chứng, kết luận nào mới là dự kiến.

Ví dụ dưới đây là **mã tham khảo chưa chạy**, chỉ dành cho hai archive nhỏ, lành tính, thuộc fixture này. Không phải bộ kiểm tra archive không tin cậy. Nó không giải nén ra đĩa, không import package ứng dụng và không chạy entry point. `ZipFile.read()` đọc thành viên vào bộ nhớ. Với TAR, `extractfile()` ở đây trả luồng đọc một tệp thường, không phải thao tác bung archive ra hệ thống tệp. [API zipfile](https://docs.python.org/3.12/library/zipfile.html), [API tarfile](https://docs.python.org/3.12/library/tarfile.html).

```python
import json
from configparser import ConfigParser
from email.parser import BytesParser
from pathlib import Path, PurePosixPath
from tarfile import open as open_tar
from zipfile import ZipFile


ARTIFACTS = Path("/training/artifacts/run-001")
DIST_INFO = "artifact_demo-0.1.0.dist-info"
ROOT = "artifact_demo-0.1.0/"
PAYLOAD = {
    "artifact_demo/__init__.py",
    "artifact_demo/cli.py",
    "artifact_demo/resources/__init__.py",
    "artifact_demo/resources/greeting.txt",
    "artifact_demo/resources/defaults.json",
}
EXPECTED_RESOURCES = {
    "artifact_demo/resources/greeting.txt":
        "Xin chào, {name}!\n".encode("utf-8"),
    "artifact_demo/resources/defaults.json":
        '{"recipient": "Bạn", "schema_version": 1}\n'.encode("utf-8"),
}


def require(condition: bool, label: str) -> None:
    if not condition:
        raise ValueError(label)


def blocked(name: str) -> bool:
    parts = PurePosixPath(name).parts
    forbidden = {".env", ".git", ".venv", "venv", "__pycache__", "dist", "build"}
    return bool(forbidden.intersection(parts)) or name.endswith(".pyc")


def check_metadata(raw: bytes) -> None:
    meta = BytesParser().parsebytes(raw)
    require(meta["Name"] == "artifact-demo", "Sai Name")
    require(meta["Version"] == "0.1.0", "Sai Version")
    python_range = (meta["Requires-Python"] or "").replace(" ", "")
    require(set(python_range.split(",")) == {">=3.12", "<3.13"},
            "Sai Requires-Python")
    require(not meta.get_all("Requires-Dist"), "Có phụ thuộc runtime ngoài hợp đồng")


with ZipFile(ARTIFACTS / "artifact_demo-0.1.0-py3-none-any.whl") as wheel:
    files = [i.filename for i in wheel.infolist() if not i.is_dir()]
    names = set(files)
    require(len(files) == len(names), "Trùng tên thành viên wheel")
    require(not any(blocked(n) for n in names), "Có tệp cấm trong wheel")
    require({n for n in names if n.startswith("artifact_demo/")} == PAYLOAD,
            "Payload wheel thiếu hoặc thừa")
    required_info = {f"{DIST_INFO}/{leaf}" for leaf in (
        "METADATA", "WHEEL", "entry_points.txt", "RECORD"
    )}
    require(required_info <= names, "Thiếu metadata wheel")
    require(all(n in PAYLOAD or n.startswith(DIST_INFO + "/") for n in names),
            "Có vùng dữ liệu ngoài hợp đồng")
    check_metadata(wheel.read(f"{DIST_INFO}/METADATA"))
    wheel_meta = BytesParser().parsebytes(wheel.read(f"{DIST_INFO}/WHEEL"))
    require(wheel_meta["Root-Is-Purelib"] == "true", "Không phải purelib dự kiến")
    require(wheel_meta.get_all("Tag") == ["py3-none-any"], "Sai tag")
    entry = ConfigParser(interpolation=None)
    entry.optionxform = str
    entry.read_string(wheel.read(f"{DIST_INFO}/entry_points.txt").decode("utf-8"))
    require(dict(entry["console_scripts"]) == {
        "artifact-demo": "artifact_demo.cli:main"
    }, "Sai ánh xạ CLI")
    for name, expected in EXPECTED_RESOURCES.items():
        require(wheel.read(name) == expected, f"Sai byte tài nguyên: {name}")
    data = json.loads(wheel.read("artifact_demo/resources/defaults.json"))
    require(data == {"recipient": "Bạn", "schema_version": 1}, "Sai JSON")

with open_tar(ARTIFACTS / "artifact_demo-0.1.0.tar.gz", "r:gz") as sdist:
    members = [m for m in sdist.getmembers() if m.isfile()]
    names = {m.name for m in members}
    require(len(members) == len(names), "Trùng tên tệp thường trong sdist")
    require(all(n.startswith(ROOT) for n in names), "Sai gốc sdist")
    require(not any(blocked(n) for n in names), "Có tệp cấm trong sdist")
    required_source = {ROOT + "src/" + name for name in PAYLOAD}
    required_source |= {ROOT + n for n in ("pyproject.toml", "README.md", "PKG-INFO")}
    require(required_source <= names, "Thiếu đầu vào sdist")

    def read_member(name: str) -> bytes:
        stream = sdist.extractfile(name)
        require(stream is not None, "Không đọc được tệp thường")
        with stream:
            return stream.read()

    check_metadata(read_member(ROOT + "PKG-INFO"))
    for name, expected in EXPECTED_RESOURCES.items():
        require(read_member(ROOT + "src/" + name) == expected,
                f"Tài nguyên sdist lệch hợp đồng: {name}")

print("STATIC_CONTENT_CHECK_PASS")
```

Ở đây `BytesParser` đọc các trường metadata theo cấu trúc header thay vì dò từng dòng bằng chuỗi con. `ConfigParser` đọc ánh xạ entry point; mã ví dụ giữ nguyên hoa/thường của tên lệnh và tắt nội suy. [email.parser](https://docs.python.org/3.12/library/email.parser.html), [configparser](https://docs.python.org/3.12/library/configparser.html).

Nếu hai artifact thỏa các điều kiện đã mô tả, dòng kết thúc **dự kiến** là:

```text
STATIC_CONTENT_CHECK_PASS
```

Không được chép dòng này vào báo cáo như kết quả thật. Trong bài hiện tại, trạng thái đúng là **chưa chạy kiểm tra**.

### Giới hạn có chủ ý của mã tham khảo

- Hàm `blocked()` chỉ mã hóa một số tên bị cấm của fixture; nó không phát hiện mọi dạng dữ liệu nhạy cảm.
- Mã yêu cầu `RECORD` tồn tại nhưng chưa xác minh từng hash và kích thước trong đó; không gọi đây là kiểm tra toàn vẹn đầy đủ.
- Kiểm tra metadata và danh sách không chứng minh `main` tồn tại hoặc chạy đúng. Việc đọc `cli.py` ở mục 3 mới cho thấy hàm đó được định nghĩa trong đầu vào dự kiến.
- Không kiểm tra tính đúng đắn nghiệp vụ, cài đặt, khả năng khởi động CLI, tương thích nhiều hệ điều hành hay tái lập byte-for-byte.

## 7. Đọc metadata và tài nguyên thành các kết luận riêng

### 7.1. Metadata không thay cho payload

Các trường cần đối chiếu ở fixture là:

| Trường | Giá trị hợp đồng | Câu hỏi được trả lời |
| --- | --- | --- |
| `Name` | `artifact-demo` | Có đúng distribution không? |
| `Version` | `0.1.0` | Có đúng phiên bản không? |
| `Requires-Python` | `>=3.12,<3.13`, không phụ thuộc thứ tự hai vế | Có đúng giới hạn interpreter đã chọn không? |
| `Requires-Dist` | Không có | Có vô tình công bố phụ thuộc runtime ngoài thiết kế không? |

Không yêu cầu tất cả dòng metadata có cùng thứ tự hoặc cùng cách xuống dòng giữa các backend. Đối chiếu ý nghĩa của trường cần thiết. [Đặc tả core metadata](https://packaging.python.org/en/latest/specifications/core-metadata/).

Ánh xạ CLI dự kiến trong `entry_points.txt` là:

```ini
[console_scripts]
artifact-demo = artifact_demo.cli:main
```

Entry point mô tả đối tượng đích. Việc installer tạo lệnh gọi tương ứng thuộc bước cài đặt, không xảy ra chỉ vì một tệp wheel đang tồn tại. Vì vậy, thiếu một tệp thực thi tên `artifact-demo` trong payload wheel không tự nó là lỗi. [Đặc tả entry points](https://packaging.python.org/en/latest/specifications/entry-points/).

### 7.2. Bốn lớp kiểm tra tài nguyên

Với mỗi tài nguyên, đặt bốn câu hỏi độc lập:

1. **Có đúng tên và vị trí không?** `greeting.txt` khác `Greeting.txt`; tên trong mã phải khớp tên trong artifact.
2. **Có đúng byte không?** Fixture quy định UTF-8 và LF, nên khác nội dung hoặc thiếu xuống dòng cũng là lệch hợp đồng.
3. **Có đúng cấu trúc không?** `defaults.json` phải giải mã được và chứa đúng `recipient`, `schema_version` như đề.
4. **Mã có tham chiếu đúng không?** `files("artifact_demo.resources")` phải tương ứng với package tài nguyên đã đưa vào.

Ở fixture, sdist và wheel đều phải khớp cùng hai giá trị `EXPECTED_RESOURCES`. Tính bắc cầu cho phép suy ra chúng khớp nhau, không cần import package để so sánh. Đây là kết luận về nội dung, chưa phải bằng chứng truy cập tài nguyên sau cài đặt.

Với ứng dụng web, có thể đặt câu hỏi tương tự cho template hoặc schema tĩnh. Không đưa tệp cấu hình vận hành, mật khẩu hay cơ sở dữ liệu người dùng vào package để thuận tiện đóng gói. Chúng có vòng đời và ranh giới truy cập khác tài nguyên bất biến của phiên bản ứng dụng.

## Sản phẩm mẫu: hồ sơ duyệt fixture từ nguồn tới kết luận

**Bối cảnh và đầu vào:** nhóm cần duyệt thiết kế đóng gói CLI `artifact-demo` phiên bản `0.1.0`, dùng CPython 3.12 và backend đã chọn ở mục 1. Toàn bộ nguồn là cây ở mục 3, với năm tệp payload và hai giá trị tài nguyên chính xác ở mục 5–6. Chưa có artifact thật, hash thật hoặc bản ghi thực thi; vì vậy sản phẩm của lượt đọc này là bộ thiết kế hoàn chỉnh kèm hồ sơ nêu rõ phần chưa có bằng chứng, không phải chứng nhận build thành công.

**Kịch bản đầu-cuối trên giấy:**

1. Chốt nguồn bằng toàn bộ `pyproject.toml`, `README.md`, hai tệp `__init__.py` rỗng, `cli.py`, `greeting.txt` và `defaults.json` đã ghi nguyên văn ở mục 3. Đây là một fixture hoàn chỉnh, không cần người học tự bổ sung mã còn khuyết.
2. Đối chiếu backend, nguồn wheelhouse và chuỗi sdist → wheel theo mục 4; ghi chúng là điều kiện dự kiến, không ghi thành sự kiện đã xảy ra.
3. Áp dụng bảng hợp đồng mục 5 và đọc mã kiểm tra đầy đủ mục 6 để xác định bằng chứng cần có cho từng điều kiện. Không chạy mã hoặc lệnh minh họa.
4. Xuất hồ sơ mẫu dưới đây. Vì đầu vào chỉ là thiết kế, trạng thái nghiệm thu nội dung là `NOT_ASSESSED`; phép thế lời chào ở mục 3 vẫn chỉ là suy luận trên giấy.

**Sản phẩm đầu ra hoàn chỉnh:** bộ nguồn và mã kiểm tra ở trên đi cùng bản ghi bàn giao sau. Các tên artifact là tên dự kiến của fixture, không phải xác nhận tệp tồn tại:

```yaml
fixture: artifact-demo
version: "0.1.0"
review_scope: static-offline-design
build_backend: setuptools.build_meta
planned_flow:
  - clean_source_to_sdist
  - sdist_to_wheel
expected_artifacts:
  sdist: artifact_demo-0.1.0.tar.gz
  wheel: artifact_demo-0.1.0-py3-none-any.whl
content_contract:
  application_payload_files: 5
  resource_encoding: UTF-8
  resource_line_endings: LF
  resources_must_match: source_and_both_artifacts
  entry_point: artifact_demo.cli:main
  runtime_dependencies: []
evidence:
  source: fixture_text_in_lesson
  observed_artifacts: []
  actual_hashes: null
  build_or_install_or_application_execution_performed: false
decisions:
  static_content: NOT_ASSESSED
  runtime_behavior: NOT_ASSESSED
  publication: NOT_PERFORMED
handoff:
  missing: artifact_identity_and_content_evidence
  permitted_here: paper_review_only
```

**Phân tích thiết kế:**

- Danh sách `package-data` tường minh và đúng năm tệp payload làm cho thiếu lẫn thừa đều có điều kiện bác bỏ; chỉ kiểm tra “có package” sẽ bỏ sót tài nguyên.
- Wheel dự kiến lấy đầu vào từ sdist giúp xem sdist như sản phẩm cần đủ nguồn, thay vì để một wheel tạo thẳng từ cây phát triển che lấp sdist thiếu tệp.
- Metadata, entry point và byte tài nguyên được đối chiếu riêng, vì đúng phiên bản không bảo đảm đúng template hoặc đúng đối tượng CLI.
- Tách `NOT_ASSESSED` khỏi `FAIL` giữ đúng ý nghĩa bằng chứng: chưa có artifact để đọc không đồng nghĩa đã quan sát artifact bị lỗi.

**Nhánh biên:** nếu một hồ sơ giả định được cung cấp thêm cho biết wheel thiếu `defaults.json`, điều kiện payload bị `FAIL`, dù metadata đúng. Bản ghi phải nêu đường dẫn thiếu và quy tắc vi phạm, đề nghị sửa chọn tài nguyên ở nguồn/cấu hình; không chèn tệp trực tiếp vào wheel, không tự build lại, không cài hoặc chạy CLI. Nếu chỉ không có danh sách thành viên để đối chiếu thì giữ `NOT_ASSESSED`, không tự suy ra thiếu tệp.

## Lỗi thường gặp và cách sửa


| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể ở bản thiết kế |
| --- | --- | --- |
| Không tìm được backend trong wheelhouse | Chưa đủ phụ thuộc build được duyệt; môi trường tạm không có đầu vào cần thiết | Dừng, kiểm tra phiên bản và hồ sơ nguồn; không mở index công cộng. Ghi rõ backend và yêu cầu còn thiếu để bên quản lý chuẩn bị lại nguồn đã duyệt |
| Wheel thiếu toàn bộ `artifact_demo/` | Có thể sai vùng tìm package hoặc quy tắc include; wheel không mang mã ứng dụng | Đọc lại `package-dir`, `where` và tên package đầy đủ; với fixture phải khớp `src`, `artifact_demo` và `artifact_demo.*` |
| Cả sdist và wheel thiếu `greeting.txt` | Tài nguyên chưa đi vào đường chọn tệp; mã tham chiếu một template không được phân phối | Đối chiếu khóa package-data và tên tệp trong snapshot; giữ khóa `artifact_demo.resources` và tên `greeting.txt` đúng hoa/thường |
| sdist có JSON, wheel không có | Hai lớp chọn nội dung không tương đương; sdist đạt không bảo đảm wheel đạt | Đọc quy tắc tạo wheel, không dùng danh sách sdist làm bằng chứng thay; đối chiếu riêng đường dẫn `artifact_demo/resources/defaults.json` trong hợp đồng wheel |
| Có tài nguyên đúng nhưng entry point trỏ sai module | Nội dung và ánh xạ CLI không thống nhất; installer sẽ nhận đích không đúng với thiết kế | Sửa thiết kế ánh xạ; không kết luận chỉ từ tên wheel. Đích trong fixture phải là `artifact_demo.cli:main`, khớp hàm đã định nghĩa |
| Trong đầu ra có nhiều bản cùng tên dự án | Không xác định được cặp của lượt đang xét; có thể ghép nhầm sdist và wheel | Dùng thư mục lượt riêng và hồ sơ nguồn rõ ràng; ghi định danh snapshot cùng định danh hai artifact trước khi đối chiếu |
| Package data đã đổi nhưng danh sách vẫn mang dữ liệu cũ | Có thể đang xem trạng thái sinh trung gian của lần trước; kết luận không phản ánh cấu hình mới | Quay về snapshot sạch cho một lượt mới, không vá trực tiếp artifact. Trên giấy, ghi cache `SOURCES.txt` là giả thuyết cần đối chiếu, không tự coi đó là nguyên nhân đã xác nhận |

Setuptools ghi nhận `SOURCES.txt` trong `.egg-info` có thể đóng vai trò cache danh sách tệp của sdist. Đây là lý do thiết kế đầu vào sạch quan trọng khi thay đổi package data. Không cần đưa lệnh xóa hàng loạt vào bài để xử lý giả thuyết này. [Lưu ý cache trong tài liệu package data](https://setuptools.pypa.io/en/stable/userguide/datafiles.html).

Nếu một sửa đổi là cần thiết, sửa cấu hình hoặc nguồn ở bản thiết kế, rồi dự kiến một lượt mới. Không thêm thủ công tài nguyên vào wheel sau khi build và tiếp tục coi nó là sản phẩm nguyên gốc của backend.

## Bài thực hành

Không thực hiện lệnh nào. Dùng hợp đồng ở mục 3 và 5 để kết luận cho từng hồ sơ độc lập:

### Bốn hồ sơ độc lập, tăng dần mức tổng hợp

**Bài 1 — Hồ sơ A:** Có hai tên artifact đúng. Log giả định cho thấy wheel đi từ sdist. Wheel có đủ năm đường dẫn payload nhưng `greeting.txt` chứa `Hello, {name}!` thay vì nội dung tiếng Việt đã định nghĩa.

**Bài 2 — Hồ sơ B:** Wheel có JSON đúng và metadata đúng. sdist không có `src/artifact_demo/resources/defaults.json`. Hồ sơ cho biết hai loại được tạo trực tiếp từ nguồn bằng `--sdist --wheel`.

**Bài 3 — Hồ sơ C:** Wheel và sdist khớp mọi yêu cầu kiểm tra tĩnh đã nêu. Không có bằng chứng cài đặt hay gọi CLI từ môi trường chạy tách biệt.

**Bài 4 — Hồ sơ D:** Một bộ bằng chứng giả định liệt kê wheel có đủ năm tệp payload bắt buộc và thêm `artifact_demo/resources/notes.txt`. `Name`, `Version`, `Requires-Python` và hai tài nguyên đúng hợp đồng, nhưng entry point là `artifact_demo.tool:main`. Không ghi định danh snapshot hay hash thực của hai artifact; nội dung sdist chưa được cung cấp. Không có bản ghi cài đặt hoặc chạy CLI.

Với mỗi hồ sơ, trả lời: đạt hợp đồng nội dung chưa, thiếu bằng chứng nào, và có được ghi “ứng dụng đã chạy thành công” không? Đầu ra bài 1–3 là ba ý kết luận riêng cho từng hồ sơ, mỗi câu gắn với dữ kiện của đề. Riêng bài 4 cần thêm bảng gồm quan sát, quy tắc, kết luận và hướng sửa thiết kế, rồi một đoạn bàn giao phân biệt lỗi đã biết với phần chưa đánh giá. Không thực hiện lệnh nào.


<details>
<summary>Đáp án gợi ý bài thực hành 1–4</summary>

### Tự đối chiếu

- **Bài 1 — A: chưa đạt.** Có tệp không đồng nghĩa đúng nội dung. Sai template là một lỗi nội dung cụ thể; log build không phủ định lỗi này. Không có bằng chứng ứng dụng đã chạy.
- **Bài 2 — B: chưa đạt.** Wheel riêng lẻ không bù cho sdist thiếu tài nguyên. Hai nhánh tạo trực tiếp từ nguồn có thể che sự thiếu hụt của sdist. Không được tự sửa kết luận thành đạt chỉ vì wheel chứa JSON. Cũng chưa có bằng chứng cài đặt hoặc chạy CLI, nên không được ghi ứng dụng đã chạy thành công.
- **Bài 3 — C: đạt phần hợp đồng tĩnh được mô tả, chưa chứng minh chạy được.** Kết luận nên giới hạn ở metadata, payload và tài nguyên. Kiểm tra cài đặt, truy cập tài nguyên lúc chạy và CLI là công việc khác, ngoài phạm vi bài này.

**Bài 4 — D:** không đạt phần nội dung wheel đã quan sát và chưa đủ cơ sở nghiệm thu cả cặp. Bảng gợi ý:

| Quan sát | Quy tắc đối chiếu | Kết luận | Hướng sửa thiết kế hoặc hồ sơ |
| --- | --- | --- | --- |
| Có thêm `notes.txt` trong package | Payload phải đúng năm tệp | `FAIL` vì thừa tệp, dù tệp lành tính | Thu hẹp quy tắc chọn tài nguyên ở nguồn; không vá wheel |
| Entry point trỏ `artifact_demo.tool:main` | Hợp đồng chỉ định `artifact_demo.cli:main` | `FAIL` ở ánh xạ CLI | Sửa khai báo `[project.scripts]` cho khớp mã fixture |
| Không có định danh snapshot và hash thực | Cần liên kết bằng chứng với đúng cặp sản phẩm và nguồn | Chưa xác lập đầy đủ định danh lượt | Yêu cầu bổ sung hồ sơ hiện có; không bịa giá trị |
| Chưa cung cấp nội dung sdist và bằng chứng runtime | Hai loại artifact được xét riêng; nội dung không thay thế runtime | sdist và runtime: `NOT_ASSESSED` | Ghi rõ phần còn thiếu, không suy diễn từ wheel |

Bàn giao mẫu: “Wheel giả định vi phạm hợp đồng ở tệp thừa và ánh xạ CLI. Chưa đánh giá sdist, chưa đủ liên kết nguồn–sản phẩm và chưa có bằng chứng ứng dụng chạy. Phạm vi hiện tại chỉ cho phép rà soát tĩnh trên giấy; đề nghị chỉnh thiết kế và bổ sung bằng chứng, không build, cài, chạy hay công bố.” Kết luận này giữ được hai lỗi cụ thể mà không biến phần chưa biết thành lỗi đã xác nhận.

</details>

## 8. Hồ sơ kết luận cần giữ lại


Một hồ sơ hữu ích gắn sản phẩm với nguồn và điều kiện của chính lượt đó:

| Mục | Nội dung cần ghi | Trạng thái trong bài này |
| --- | --- | --- |
| Đầu vào | Định danh snapshot sạch, cấu hình backend | Mô tả bằng fixture |
| Môi trường | Python, build, pip, backend và nguồn phụ thuộc đã duyệt | Mốc thiết kế, không phải kiểm kê máy thật |
| Luồng tạo | sdist trước, wheel từ sdist, isolation được giữ | Luồng dự kiến |
| Sản phẩm | Hai tên tệp, dung lượng và hash thực nếu có | Chỉ có tên dự kiến; chưa có dung lượng/hash thực |
| Nội dung | Danh sách thành viên, metadata, đối chiếu tài nguyên | Hợp đồng cùng mã đọc tham khảo |
| Kết quả | Điều kiện pass/fail và bằng chứng đi kèm | Chưa thực thi |
| Ngoài phạm vi | Cài đặt, chạy CLI, kiểm thử runtime, công bố | Không thực hiện |

Không bịa hash, thời gian chạy hay log thành công để lấp ô trống. Khi chưa có lượt thực tế được phép thực hiện, ghi “chưa có bằng chứng” chính xác hơn ghi “đạt”.

**Điểm cốt lõi:** backend được chọn rõ ràng và môi trường build tách biệt giúp kiểm soát đầu vào. Hợp đồng kiểm tra payload, metadata và byte tài nguyên giúp kiểm soát đầu ra. Hai lớp này bổ sung cho nhau; không lớp nào tự thay thế bằng chứng chạy ứng dụng.

## Câu hỏi tự kiểm tra

1. `[build-system].requires` khác `[project].dependencies` ở đối tượng sử dụng như thế nào?
2. Vì sao giữ build isolation chưa đủ để kết luận lượt build là ngoại tuyến hoặc tái lập byte-for-byte?
3. Vì sao `py3-none-any` vẫn có thể đi cùng giới hạn `Requires-Python: >=3.12,<3.13`?
4. `files("artifact_demo.resources")` giải quyết giả định sai nào so với ghép đường dẫn từ thư mục làm việc?
5. Nếu `RECORD` tồn tại thì đã có thể gọi mã ở mục 6 là kiểm tra toàn vẹn đầy đủ chưa? Vì sao?
6. Khác nhau thế nào giữa `FAIL` và `NOT_ASSESSED` khi chưa thấy nội dung một tài nguyên trong hồ sơ?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. `build-system.requires` cung cấp điểm khởi đầu cho hệ thống build; `project.dependencies` mô tả phụ thuộc runtime được công bố cho ứng dụng. Tách hai nhóm tránh vô tình dùng thư viện máy phát triển để bù cho khai báo còn thiếu.
2. Isolation tách môi trường phụ thuộc, không tự chặn mạng hoặc cố định mọi byte đầu ra. Ngoại tuyến cần chính sách nguồn gói và mạng riêng; tái lập byte-for-byte cần bằng chứng khác, không suy từ một backend đã ghim phiên bản.
3. Tag biểu thị dạng tương thích Python/ABI/nền tảng của wheel; `Requires-Python` là ràng buộc interpreter trong metadata. Hai lớp phải cùng được xét, nên tag không mở rộng phạm vi vượt metadata dự án.
4. API neo vào package tài nguyên thay vì thư mục hiện hành hoặc cây `src/`. Điều này tránh đồng nhất bố cục nguồn với bố cục phân phối, đồng thời không giả định tài nguyên luôn có đường dẫn vật lý độc lập.
5. Chưa. Mã chỉ yêu cầu có `RECORD`, không đối chiếu từng hash và kích thước đã khai báo trong đó, nên chưa đủ bằng chứng về toàn vẹn đầy đủ; nó cũng không chứng minh chức năng runtime.
6. `FAIL` cần quan sát cụ thể trái hợp đồng, chẳng hạn danh sách wheel đầy đủ xác nhận thiếu `greeting.txt`. Nếu hồ sơ chưa cung cấp danh sách hoặc byte cần đọc thì là `NOT_ASSESSED`: thiếu bằng chứng không tự chứng minh artifact sai.

</details>

## Checklist nghiệm thu

- [ ] Ghi đúng fixture, phiên bản và định danh snapshot; nếu chưa có định danh thật thì đánh dấu còn thiếu.
- [ ] Đối chiếu frontend, backend và nguồn phụ thuộc đã duyệt với điều kiện của lượt được mô tả.
- [ ] Phân biệt rõ luồng dự kiến sdist → wheel với luồng đã có bằng chứng, không dùng tên tệp thay log nguồn gốc.
- [ ] Đối chiếu đủ năm tệp payload ở từng artifact; ghi riêng mọi tệp thiếu hoặc thừa.
- [ ] Rà danh sách tệp cấm của fixture và không coi `.gitignore` là bảo đảm loại trừ.
- [ ] So sánh `Name`, `Version`, `Requires-Python`, `Requires-Dist` và entry point với từng giá trị hợp đồng.
- [ ] Đối chiếu tên, UTF-8, LF, byte và cấu trúc JSON của cả hai tài nguyên ở sdist lẫn wheel.
- [ ] Ghi giới hạn của kiểm tra `RECORD`, trạng thái runtime và phần chưa đánh giá, không kết luận rộng hơn bằng chứng.
- [ ] Giữ hồ sơ ở phạm vi tĩnh ngoại tuyến: không chạy mã/lệnh, không build, cài, khai thác archive hoặc công bố; không điền hash hay log giả thành kết quả thật.

## Tài liệu tham khảo

- [PEP 517 — A build-system independent format for source trees](https://peps.python.org/pep-0517/): tra cứu trách nhiệm frontend/backend và giao diện hook tạo distribution.
- [build — Basic usage](https://build.pypa.io/en/stable/how-to/basic-usage.html): đối chiếu luồng mặc định tạo wheel từ sdist và khác biệt khi chỉ định các loại distribution.
- [Setuptools — Data Files Support](https://setuptools.pypa.io/en/stable/userguide/datafiles.html): tra cứu `package-data`, `include-package-data` và lưu ý danh sách nguồn được cache.
- [PyPA — Source distribution format](https://packaging.python.org/en/latest/specifications/source-distribution-format/): đối chiếu cấu trúc sdist và metadata nguồn bắt buộc.
- [PyPA — Binary distribution format](https://packaging.python.org/en/latest/specifications/binary-distribution-format/): tra cứu cấu trúc wheel, tag, vùng `.dist-info` và `RECORD`.
- [Python 3.12 — importlib.resources](https://docs.python.org/3.12/library/importlib.resources.html): tra cứu cách truy cập tài nguyên theo package và đối tượng trả về bởi `files()`.
