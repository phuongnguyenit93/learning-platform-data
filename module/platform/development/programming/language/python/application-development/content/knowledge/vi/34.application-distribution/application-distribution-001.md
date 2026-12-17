# Phân phối CLI qua package và môi trường cài đặt công cụ biệt lập

> **Trọng tâm bài học:** đối chiếu mã CLI, metadata và hồ sơ bàn giao để xác định đúng artifact, Python, môi trường công cụ và điểm gọi lệnh. **Nguyên tắc cốt lõi:** chỉ kết luận theo bằng chứng đã có; môi trường biệt lập không thay thế nguồn gốc tin cậy hay chứng minh rằng shell đang gọi đúng phiên bản.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Nối tên distribution, import package và lệnh CLI với nhau.
- Đọc hợp đồng entry point và điều kiện tương thích trong hồ sơ wheel.
- Chọn môi trường riêng cho công cụ thay vì cài vào Python dùng chung.
- Phát hiện một kế hoạch chưa đủ điều kiện ngoại tuyến hoặc chưa thực sự chuyển sang phiên bản mới.

Một CLI dùng tốt trong thư mục mã nguồn chưa chắc đã dùng được trên máy đồng nghiệp. Bản bàn giao cần xác định được **gói nào, phiên bản nào, Python nào và lệnh nào** sẽ được gọi. Môi trường công cụ biệt lập giúp tách vòng đời CLI khỏi môi trường phát triển, thư viện của ứng dụng web và Python do hệ điều hành quản lý.

Bài này thuộc phạm vi xây dựng và phát hành ứng dụng Python, tập trung vào một CLI chỉ in lời chào. Không triển khai máy chủ WSGI/ASGI, không tích hợp cơ sở dữ liệu và không biến bài phân phối thành bài vận hành dịch vụ.

> **Ranh giới thực hành:** đây là bài đọc mã, đọc metadata và đối chiếu hồ sơ ngoại tuyến. Toàn bộ ví dụ `chao-noi-bo` do bài tự dựng; tên này không phải chỉ dẫn tìm một dự án trên registry. Không có wheel thật hay kết quả chạy thật đi kèm. Không thực hiện cài đặt, build, chạy ứng dụng, tải dependency hoặc publish trong bài. Các khối lệnh bên dưới là văn bản để thẩm định kế hoạch, không phải yêu cầu thực thi.

## 1. Ba tên khác nhau trong cùng một công cụ

Tình huống: một nhóm sở hữu toàn bộ mã nguồn CLI in lời chào. Nhóm muốn bàn giao phiên bản `1.2.0` cho đồng nghiệp đã có Python phù hợp. CLI không đọc tệp dữ liệu người dùng, không gọi mạng, không dùng khóa bí mật và không có dependency runtime ngoài thư viện chuẩn.

| Thành phần | Giá trị trong ví dụ | Câu hỏi nó trả lời |
|---|---|---|
| Distribution package | `chao-noi-bo` | Đơn vị phần mềm được cài và quản lý phiên bản là gì? |
| Import package | `chao_noi_bo` | Mã Python nằm trong namespace nào? |
| Lệnh console | `chao-nhom` | Người dùng gõ tên gì để gọi công cụ? |
| Hàm khởi động | `chao_noi_bo.cli:main` | Installer cần nối lệnh với callable nào? |

Tên distribution không bắt buộc trùng tên import package. Vì vậy, không suy ra tên gói cần cài chỉ từ một dòng `import`. Ba tên trong bảng là hợp đồng do nhóm chủ động chọn, không phải ba cách viết tự động thay thế cho nhau. [PyPA: distribution package và import package](https://packaging.python.org/en/latest/discussions/distribution-package-vs-import-package/).

Luồng phân phối cần hiểu là:

```text
Mã nguồn thuộc sở hữu nhóm + metadata
          │
          │ quy trình build được duyệt, ngoài bài thực hành này
          ▼
Wheel phiên bản cụ thể + hồ sơ bàn giao
          │
          │ installer trong môi trường công cụ riêng
          ▼
Import package + metadata đã cài + console wrapper
          │
          │ người dùng gọi đúng wrapper
          ▼
chao_noi_bo.cli.main()
```

Sơ đồ sau bổ sung các điểm dừng của luồng trên. Các bước tạo artifact, cài và nghiệm thu chỉ mô tả quy trình tương lai đã được duyệt, không phải thao tác trong bài đọc ngoại tuyến này.

```mermaid
flowchart TD
    A["Mã nguồn nhóm sở hữu và metadata"] --> B["Quy trình build được duyệt ngoài bài"]
    B --> C["Wheel và hồ sơ bàn giao phiên bản cụ thể"]
    C --> D{"Nguồn gốc, tương thích và bundle đủ bằng chứng?"}
    D -->|Chưa đủ| E["Dừng và ghi rõ dữ kiện còn thiếu"]
    D -->|Đủ| F["Môi trường công cụ riêng trên máy đích được phép"]
    F --> G["Đối chiếu wrapper mà shell chọn"]
    G --> H{"Đúng môi trường và có nghiệm thu thật?"}
    H -->|Chưa| E
    H -->|Có| I["Chấp thuận điểm gọi và lưu hồ sơ phục hồi"]
```

Không bàn giao nguyên thư mục `.venv` của lập trình viên. Môi trường ảo gắn với Python nền và đường dẫn của máy tạo nó, không phải đơn vị phân phối có thể tùy ý sao chép sang máy khác. Bàn giao artifact và dữ kiện để tái tạo môi trường ở đích. [Python 3.12: venv](https://docs.python.org/3.12/library/venv.html).

## 2. Hợp đồng package tối thiểu của CLI

### 2.1. Cây nguồn và metadata

Đây là nội dung nguồn minh họa để đọc, không yêu cầu tạo các tệp này:

```text
chao-noi-bo/
├── pyproject.toml
└── src/
    └── chao_noi_bo/
        ├── __init__.py       # rỗng
        ├── cli.py
        └── __main__.py
```

```toml
[build-system]
requires = ["setuptools"]
build-backend = "setuptools.build_meta"

[project]
name = "chao-noi-bo"
version = "1.2.0"
description = "CLI in loi chao noi bo"
requires-python = ">=3.12,<3.13"
dependencies = []

[project.scripts]
chao-nhom = "chao_noi_bo.cli:main"

[tool.setuptools]
package-dir = {"" = "src"}

[tool.setuptools.packages.find]
where = ["src"]
include = ["chao_noi_bo*"]
namespaces = false
```

`[build-system]` mô tả công cụ cần cho bước build; `dependencies` mô tả dependency runtime của ứng dụng. Danh sách runtime rỗng **không** có nghĩa bước build không cần công cụ. `requires-python` là điều kiện Python của package; giới hạn `3.12` ở đây là lựa chọn phạm vi hỗ trợ của ví dụ, không phải tuyên bố Python mới nhất. [Đặc tả pyproject.toml](https://packaging.python.org/en/latest/specifications/pyproject-toml/).

Cấu hình tìm package chỉ vào `src`; tệp kiểm thử hay công cụ quản trị ở ngoài đó không được coi là mã runtime của CLI. Các khóa `package-dir` và `packages.find` ở trên là cấu hình riêng của setuptools, không phải quy ước áp dụng cho mọi backend. [Setuptools: package discovery](https://setuptools.pypa.io/en/latest/userguide/package_discovery.html).

Đoạn `requires = ["setuptools"]` chỉ giữ ví dụ metadata gọn. Nó chưa phải bản kê build tái lập: hồ sơ phát hành thật còn phải ghi bản backend thực dùng, Python build, nguồn đầu vào và kết quả kiểm thử. Đừng gọi một bản build “tái lập được” chỉ vì đã ghi phiên bản ứng dụng.

### 2.2. Callable mà console wrapper sẽ gọi

Nội dung `src/chao_noi_bo/cli.py`:

```python
import argparse
from importlib.metadata import version


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="chao-nhom",
        description="In loi chao; khong doc du lieu nguoi dung hay goi mang.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version="%(prog)s " + version("chao-noi-bo"),
    )
    parser.add_argument("--ten", default="nhom", metavar="TEN")
    args = parser.parse_args()
    print(f"Xin chao, {args.ten}!")
    return 0
```

`argparse` lấy đối số dòng lệnh, sinh trợ giúp và báo lỗi đối số. Trong hợp đồng của ví dụ, lời chào đi ra stdout và đường đi thành công trả `0`; không thêm thao tác đọc dữ liệu thật để thử phân phối. [Python 3.12: argparse](https://docs.python.org/3.12/library/argparse.html).

`version("chao-noi-bo")` lấy phiên bản của distribution đã cài. Việc này có thể đọc metadata cục bộ; cam kết của CLI là không đọc dữ liệu người dùng, không phải không phát sinh mọi thao tác đọc tệp. Khi chưa có metadata đã cài, hàm có thể báo `PackageNotFoundError`. [Python 3.12: importlib.metadata](https://docs.python.org/3.12/library/importlib.metadata.html).

Nội dung `src/chao_noi_bo/__main__.py`:

```python
from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
```

`[project.scripts]` tạo metadata cho console entry point. Installer hiểu entry point sẽ tạo wrapper `chao-nhom`, import module rồi gọi `main()` không có đối số Python truyền trực tiếp; hàm tự đọc đối số CLI. `main` là tham chiếu callable, không viết thành `main()`. Giá trị trả về được dùng làm exit status. [Đặc tả entry points](https://packaging.python.org/en/latest/specifications/entry-points/).

`__main__.py` hỗ trợ đường gọi theo module sau khi package có trong môi trường. Nó không thay thế khai báo console script. Với ví dụ dùng `src` layout và đọc phiên bản từ metadata đã cài, không dùng việc mở `cli.py` trực tiếp trong cây nguồn làm bằng chứng package hoạt động sau phân phối. [PyPA: tạo và đóng gói công cụ dòng lệnh](https://packaging.python.org/en/latest/guides/creating-command-line-tools/).

## 3. Đọc artifact thay vì tin vào tên tệp

Nhóm bàn giao **bản trích văn bản giả lập** sau. Các khối này không phải một wheel đầy đủ và không thể dùng làm artifact cài đặt.

```text
Tên artifact dự kiến:
  chao_noi_bo-1.2.0-py3-none-any.whl

Thành phần cần hiện diện trong wheel:
  chao_noi_bo/__init__.py
  chao_noi_bo/cli.py
  chao_noi_bo/__main__.py
  chao_noi_bo-1.2.0.dist-info/METADATA
  chao_noi_bo-1.2.0.dist-info/WHEEL
  chao_noi_bo-1.2.0.dist-info/entry_points.txt
  chao_noi_bo-1.2.0.dist-info/RECORD
```

Wheel là archive ZIP theo định dạng cài đặt chuẩn; `.dist-info` chứa metadata. Trong hồ sơ thật, cần kiểm tra nội dung artifact được bàn giao, không chỉ metadata trong checkout. `RECORD` là bản kê thành phần của wheel, không tự chứng minh ai đã phát hành nó. [Đặc tả wheel](https://packaging.python.org/en/latest/specifications/binary-distribution-format/).

Bản trích `METADATA`:

```text
Metadata-Version: 2.3
Name: chao-noi-bo
Version: 1.2.0
Summary: CLI in loi chao noi bo
Requires-Python: >=3.12,<3.13
```

Trong **toàn bộ metadata giả lập của ca này**, không có trường `Requires-Dist`. Khi đọc hồ sơ thật, một đoạn trích thiếu trường dependency chưa đủ chứng minh toàn bộ artifact không có dependency; phải có bản kiểm kê đầy đủ. `Requires-Python` và `Requires-Dist` trả lời hai câu hỏi khác nhau: Python phù hợp hay không, và cần những distribution runtime nào. [Đặc tả core metadata](https://packaging.python.org/en/latest/specifications/core-metadata/).

Bản trích `entry_points.txt`:

```ini
[console_scripts]
chao-nhom = chao_noi_bo.cli:main
```

Ba mắt xích phải khớp: lệnh được công bố là `chao-nhom`, module `chao_noi_bo.cli` có trong artifact và module định nghĩa hàm `main`. Viết đúng metadata nhưng bỏ mất `cli.py` vẫn là bản bàn giao hỏng.

Phần đuôi `py3-none-any` mô tả tag Python, ABI và nền tảng của wheel; nó không đóng gói sẵn Python. Tag này cũng không xóa điều kiện `Requires-Python`. Trong ví dụ, máy Python `3.11` hoặc `3.13` đều ngoài phạm vi đã khai báo, dù tên wheel có `py3`. Nếu thêm extension native về sau, còn phải xét ABI, hệ điều hành và kiến trúc tương ứng. [Đặc tả compatibility tags](https://packaging.python.org/en/latest/specifications/platform-compatibility-tags/).

## 4. Chọn môi trường cài đặt theo mục đích sử dụng

| Cách tổ chức | Điểm cần cân nhắc | Quyết định cho ca này |
|---|---|---|
| pipx, một môi trường được quản lý cho CLI | Tách package công cụ; cung cấp đường gọi lệnh thuận tiện | Phương án chính để lập kế hoạch bàn giao |
| Một venv tự quản riêng cho CLI | Chủ động vị trí, interpreter và launcher; phải tự quản vòng đời | Phương án thay thế hợp lệ nếu nhóm đã có quy trình |
| Venv phát triển của dự án | Có dependency kiểm thử và thay đổi khi phát triển | Không dùng làm môi trường công cụ lâu dài |
| Vùng cài dùng chung ở cấp tài khoản | Nhiều công cụ cùng chia sẻ dependency | Không coi là biệt lập theo công cụ |
| Python mặc định do hệ điều hành quản lý | Có thể ảnh hưởng phần mềm khác | Không dùng làm đích phân phối CLI nội bộ |

pipx tạo môi trường riêng cho package ứng dụng rồi đưa lệnh của nó ra thư mục lệnh của người dùng. Các dependency **của cùng một ứng dụng** vẫn phải tương thích với nhau; tách môi trường không chữa được một tập dependency mâu thuẫn bên trong. Một package có thể cung cấp nhiều console script, không nhất thiết mỗi tên lệnh có một venv. [Pipx 1.7.1: cơ chế hoạt động](https://raw.githubusercontent.com/pypa/pipx/1.7.1/docs/how-pipx-works.md).

Với venv tự quản, có thể gọi interpreter hoặc script bằng đường dẫn đầy đủ mà không cần activate. Activate chủ yếu thay đổi cách shell tìm lệnh. Đây là cơ sở để tách “môi trường nào chứa công cụ” khỏi “shell đang tìm thấy wrapper nào”. [Python 3.12: cách venv hoạt động](https://docs.python.org/3.12/library/venv.html#how-venvs-work).

Nếu Python hệ thống được đánh dấu `EXTERNALLY-MANAGED`, đừng coi thông báo chặn cài đặt là lỗi cần vượt qua. Đó là ranh giới giữa trình quản lý của hệ điều hành và công cụ quản lý package Python. Trong ca này, chuyển sang môi trường riêng, không dùng quyền quản trị hoặc tùy chọn phá ranh giới làm cách sửa mặc định. [Đặc tả externally managed environments](https://packaging.python.org/en/latest/specifications/externally-managed-environments/).

**Biệt lập dependency không phải sandbox bảo mật.** Một CLI khi được chạy vẫn có quyền của tài khoản gọi nó. Vì vậy chỉ nhận mã và artifact có chủ sở hữu, nguồn gốc và phạm vi hành vi đã được duyệt. Không dùng pipx để biện minh cho việc chạy một gói lạ.

## 5. Hồ sơ bàn giao ngoại tuyến cần có gì?

Hãy coi artifact là một sản phẩm phát hành, không phải tệp đính kèm không có ngữ cảnh. Với CLI của bài, gói hồ sơ dự kiến gồm:

| Mục | Nội dung cần ghi nhận | Vì sao cần |
|---|---|---|
| Định danh | Distribution `chao-noi-bo`, bản `1.2.0`, console `chao-nhom` | Tránh nhầm tên gói và tên lệnh |
| Nguồn | Chủ sở hữu, revision được duyệt, người duyệt | Biết ai chịu trách nhiệm về mã |
| Artifact | Tên wheel, kích thước, SHA-256 thật, kênh bàn giao tin cậy | Nhận diện đúng byte đã bàn giao |
| Tương thích | Python `>=3.12,<3.13`, tag wheel, ma trận đích đã kiểm thử | Không suy từ máy phát triển sang mọi máy |
| Dependency | Danh sách runtime đầy đủ; ca này rỗng | Biết kho offline đã đủ hay chưa |
| Công cụ nền | Python, pipx và pip thực dùng; bootstrap đã sẵn sàng | Tránh bất ngờ tải công cụ khi cài |
| Bằng chứng | Kiểm thử artifact, điều kiện máy sạch, kết quả và người xác nhận | Phân biệt kế hoạch với nghiệm thu |
| Vòng đời | Cách chọn bản mới, giữ bản cũ, phục hồi và liên hệ hỗ trợ | Có đường lui khi phát hành lỗi |

Không đưa checksum giả vào runbook. Trong bài chưa có wheel thật nên giá trị hash phải là **chưa có**, không điền chuỗi hex có vẻ hợp lệ. Một hash khớp chỉ xác nhận nội dung khớp bản kê đang tin cậy; nếu cả artifact lẫn bản kê bị thay, việc tự so sánh hai thứ đó không xác thực được nhà phát hành.

Khi có dependency bên thứ ba, kho wheel ngoại tuyến phải đủ cả dependency bắc cầu cho từng đích. Chốt đúng phiên bản ứng dụng không tự chốt mọi phiên bản dependency. Nếu dùng hash-checking mode của pip trong một quy trình khác, mọi requirement và dependency liên quan cần được ghim và có hash; chỉ một hash cho gói gốc là chưa đủ. [Pip: secure installs](https://pip.pypa.io/en/stable/topics/secure-installs/).

Không chuyển sang sdist để “cài cho xong” khi thiếu wheel. Xử lý nguồn có thể cần gọi build backend và môi trường build. Đó là quy trình khác, không phải một cách đọc metadata vô hại. Thiếu artifact phù hợp là lý do dừng và trả hồ sơ cho người phát hành. [Pip: build system interface](https://pip.pypa.io/en/stable/reference/build-system/).

## 6. Thẩm định một kế hoạch pipx ngoại tuyến

### 6.1. Điều kiện trước kế hoạch

Ví dụ cú pháp này đối chiếu với **pipx 1.7.1**, dùng Python đích `3.12` đã được cung cấp sẵn. Đây không phải khuyến nghị dùng bản pipx mới nhất hay hạ cấp về bản này. Khi tổ chức dùng phiên bản khác, phải đối chiếu lại giao diện và cơ chế bootstrap tương ứng.

Giả sử người quản trị đã chuẩn bị một máy lab POSIX do nhóm kiểm soát:

- Interpreter tin cậy có sẵn tại đường dẫn được ghi trong hồ sơ; không tự tải Python.
- pipx, pip và phần bootstrap/shared libraries cần thiết đã được chuẩn bị bằng quy trình riêng được duyệt.
- Bundle ở thư mục chỉ đọc do nhóm sở hữu; hash đã được đối chiếu với bản kê tin cậy trong lần nghiệm thu thật.
- `PIPX_HOME` và thư mục lệnh riêng chưa chứa công cụ cần giữ. Không tái dùng vùng production.
- Cấu hình pip và biến môi trường đã được rà soát; không có URL nguồn trực tiếp trong metadata hay requirement.
- Mạng ra ngoài bị chặn ở cấp lab. Cờ của installer là lớp kiểm soát bổ sung, không thay thế ranh giới mạng.

**Trong ca học hiện tại, chưa có artifact và hash thật nên chưa thỏa các điều kiện này. Kết luận chỉ được là “kế hoạch để rà soát”, không phải “sẵn sàng cài”.**

### 6.2. Mẫu văn bản để phân tích, không chạy

Các đường dẫn dưới đây đều là đường dẫn giả định trên máy lab tương lai:

```text
Môi trường tiến trình dự kiến (POSIX):
  PIPX_HOME=/home/hocvien/lab/chao-tools/pipx
  PIPX_BIN_DIR=/home/hocvien/lab/chao-tools/bin
  PIP_CONFIG_FILE=/dev/null
  PIP_NO_INDEX=1
  PIP_FIND_LINKS=/home/hocvien/lab/bundle/wheels
  PIP_ONLY_BINARY=:all:
  PIP_DISABLE_PIP_VERSION_CHECK=1

Lệnh ứng viên, CHỈ ĐỌC:
  pipx install --python /home/hocvien/lab/python312/bin/python3.12 --pip-args="--no-index --find-links=/home/hocvien/lab/bundle/wheels --only-binary=:all:" /home/hocvien/lab/bundle/wheels/chao_noi_bo-1.2.0-py3-none-any.whl
```

Trong pipx 1.7.1, `--python` nhận đường dẫn interpreter và `--pip-args` chuyển đối số cho pip. `PIPX_HOME` và `PIPX_BIN_DIR` định vị vùng môi trường và vùng công bố lệnh. Kế hoạch không dùng `--force`, không bật lấy Python còn thiếu và không trộn system site-packages vào môi trường công cụ. [Mã giao diện pipx 1.7.1](https://raw.githubusercontent.com/pypa/pipx/1.7.1/src/pipx/main.py).

Với pip, `--no-index` bỏ qua package index; `--find-links` ở đây chỉ tới thư mục wheel cục bộ; `--only-binary=:all:` không cho chọn source distribution. Nếu thư mục thiếu wheel cần thiết, phải thất bại thay vì tìm một nguồn ngoài chưa được duyệt. `--no-index` **không** có nghĩa mọi URL trực tiếp hoặc mọi tiến trình con đều bị chặn mạng. [Pip: tùy chọn tìm và chọn package](https://pip.pypa.io/en/stable/cli/pip_install/).

`PIP_CONFIG_FILE=/dev/null` là cách bỏ qua các tệp cấu hình pip trên POSIX. Cấu hình còn chịu ảnh hưởng của biến môi trường và đối số; vì vậy phải rà soát toàn bộ môi trường tiến trình, không chỉ đọc một dòng lệnh. Đừng sao chép cú pháp POSIX này sang PowerShell rồi cho rằng đường dẫn và biến môi trường vẫn giữ nghĩa. [Pip: cấu hình](https://pip.pypa.io/en/stable/topics/configuration/).

Một điểm hay bị bỏ quên: pipx 1.7.1 có phần shared libraries phục vụ pip và cơ chế tạo/cập nhật riêng. Có wheel ứng dụng chưa chắc đã đủ cho lần dùng pipx đầu tiên. Đó là lý do điều kiện “bootstrap đã sẵn sàng” và chặn mạng phải có trước; đừng tuyên bố toàn bộ quy trình offline chỉ từ `--pip-args` của ứng dụng. [Mã shared libraries của pipx 1.7.1](https://raw.githubusercontent.com/pypa/pipx/1.7.1/src/pipx/shared_libs.py).

## 7. So sánh bằng chứng an toàn: đã cài khác với đang gọi đúng

Bảng sau là **dữ liệu giả lập do bài tạo**, không phải output từ lệnh vừa chạy. Nó mô tả hai hồ sơ ứng viên của cùng CLI, đủ để tập suy luận mà không cài hoặc chạy gì.

| Dữ kiện được cung cấp | Hồ sơ A | Hồ sơ B |
|---|---|---|
| Artifact trong bản kê | Wheel `1.2.0` | Wheel `1.2.0` |
| Metadata ứng dụng trong môi trường công cụ | `Version: 1.2.0` | `Version: 1.2.0` |
| Entry point trong artifact | `chao_noi_bo.cli:main` | `chao_noi_bo.cli:main` |
| Callable trong bản nguồn được duyệt | `main` | `main` |
| Python đích được ghi nhận | `3.12` | `3.12` |
| Đường lệnh mà hồ sơ shell đã phân giải | `/home/hocvien/lab/chao-tools/bin/chao-nhom` | `/usr/local/bin/chao-nhom` |
| Bản kiểm kê wrapper đã phân giải | Trỏ tới môi trường công cụ `1.2.0` | Trỏ tới môi trường cũ `1.1.0` |
| Kết quả smoke test thật | Chưa có | Chưa có |

**Nhận xét từ dữ kiện:** A nhất quán về định tuyến lệnh; B chưa chuyển người dùng sang công cụ mới. Không sửa bằng cách cài lại wheel nhiều lần hoặc ép ghi đè wrapper cũ. Trước hết phải xác định ai sở hữu wrapper cũ, quy tắc chọn lệnh và thay đổi nào được phép. Cả hai hồ sơ đều chưa đủ kết luận nghiệm thu vì chưa có smoke test thật.

Tách ba lớp bằng chứng khi một đợt cài đặt được phép diễn ra sau này:

1. **Artifact:** đúng byte, đúng metadata và đúng entry point đã duyệt.
2. **Môi trường:** đúng interpreter, đúng package/dependency trong vùng công cụ riêng.
3. **Điểm gọi:** đường dẫn lệnh thật sự được dùng dẫn đến môi trường đó, kể cả khi người dùng đứng ngoài checkout hoặc không activate venv phát triển.

Trong nghiệm thu tương lai, hợp đồng CLI cần được kiểm chứng bằng các ca vô hại: trợ giúp, phiên bản và lời chào với tên tổng hợp. Với mã ở mục 2, trường hợp `--ten Lan` có kỳ vọng stdout là `Xin chao, Lan!` và exit code `0`. Đây là kỳ vọng suy ra từ mã, **không phải kết quả đã quan sát**. Không dùng dữ liệu nhân viên thật, token hoặc thư mục cá nhân để thử đường cài đặt.

## 8. Nâng cấp và quay lui là thay đổi có kiểm soát

Phân phối không kết thúc ở bản cài đầu tiên. Giả sử nhóm chuẩn bị `1.2.1` trong tương lai:

- Giữ nguyên wheel và hồ sơ `1.2.0` đã được chấp thuận; không thay nội dung artifact cũ nhưng giữ nguyên phiên bản.
- Chuẩn bị hồ sơ ứng viên mới và môi trường ứng viên tách khỏi vùng đang dùng, với thư mục công bố lệnh riêng để không tranh tên.
- So sánh thay đổi giao diện, điều kiện Python, dependency, quyền truy cập và kết quả nghiệm thu.
- Chỉ chuyển điểm gọi sang ứng viên sau khi tiêu chí đạt và thay đổi được duyệt.
- Nếu thất bại, phục hồi điểm gọi tới bản cũ còn nguyên. Ghi lại phiên bản và đường dẫn sau phục hồi, không chỉ ghi “rollback thành công”.

Đây là thiết kế vòng đời của ví dụ, không phải cam kết pipx tự cung cấp giao dịch nâng cấp nguyên tử hoặc tự quay lui mọi thay đổi. Khôi phục môi trường package cũng không khôi phục được dữ liệu mà một ứng dụng đã sửa. CLI của bài cố ý không có tác dụng phụ để việc so sánh không đụng tới dữ liệu thật.

Đừng phát hành bằng editable install hoặc yêu cầu người dùng giữ checkout của lập trình viên. Mục tiêu là người nhận dùng một artifact phiên bản rõ ràng. Cũng không lấy việc chép venv làm đường lui; đường lui cần artifact cũ, interpreter phù hợp và hồ sơ tái tạo đã biết.

## Sản phẩm mẫu: hồ sơ thẩm định CLI đầu-cuối

**Đầu vào:** nhóm cung cấp cây nguồn hoàn chỉnh ở mục 2, gồm `pyproject.toml`, `__init__.py` rỗng, `cli.py` và `__main__.py`; bản trích metadata ở mục 3; kế hoạch POSIX mục 6; hai hồ sơ mô phỏng A/B ở mục 7. Distribution là `chao-noi-bo` bản `1.2.0`, lệnh là `chao-nhom`, Python yêu cầu `>=3.12,<3.13`, runtime dependency rỗng. Không có wheel/hash thật hoặc smoke test thật.

**Cách hoàn thiện sản phẩm:** nối khai báo `[project.scripts]` tới `chao_noi_bo.cli:main`, đối chiếu các tệp nguồn và metadata được liệt kê, xét Python đích, rồi tách kết luận về wrapper khỏi kết luận nghiệm thu. Mã CLI hoàn chỉnh được giữ ở mục 2 để đọc cùng phiếu dưới đây; không tạo thêm tệp hay chạy mã. Đầu ra của ca học là phiếu thẩm định đã điền đủ, không phải một artifact đã phát hành.

```text
PHIEU THAM DINH NGOAI TUYEN
Pham vi: doc ma va ho so gia lap; khong build/cai/chay/publish
Distribution: chao-noi-bo 1.2.0
Import package: chao_noi_bo
Console: chao-nhom -> chao_noi_bo.cli:main
Nguon: du 4 tep theo cay muc 2; callable main khop ban trich
Python dich: 3.12; phu hop Requires-Python >=3.12,<3.13
Runtime dependency: rong theo toan bo metadata gia lap duoc cung cap
Moi truong du kien: pipx rieng; khong dung venv phat trien/Python he thong
Artifact/hash that: chua co; chua du dieu kien cho phep cai
Wrapper A: duong dan rieng, kiem ke tro toi 1.2.0; nhat quan tinh
Wrapper B: /usr/local/bin/chao-nhom tro toi 1.1.0; chua chuyen dung ban
Hop dong ky vong: --ten Lan -> stdout Xin chao, Lan!; exit 0
Bang chung chay that: chua co; hop dong tren chi suy ra tu ma
Ket luan: chua nghiem thu ca A lan B; giu nguyen cac moi truong
Viec con thieu: artifact/nguon goc/hash tin cay, xac nhan bootstrap,
                dinh tuyen dung va nghiem thu trong dot rieng duoc duyet
```

**Ba quyết định thiết kế cần giải thích:**

1. Giữ ba tên distribution, import và console tách biệt trong phiếu để không nhầm đối tượng quản lý phiên bản với đường gọi mã; entry point làm cầu nối rõ ràng.
2. Chọn môi trường công cụ riêng thay vì venv phát triển để vòng đời dependency của CLI không phụ thuộc thay đổi kiểm thử hoặc ứng dụng web. Việc này không cấp thêm bảo đảm bảo mật cho mã chưa tin cậy.
3. Ghi riêng “kỳ vọng từ mã” và “bằng chứng thật” để không nâng một suy luận đúng thành xác nhận cài thành công. Wrapper và môi trường phải được đối chiếu độc lập với tên wheel.

**Nhánh ngoại lệ:** nếu nhận hồ sơ B, người thẩm định ghi lỗi định tuyến và giữ nguyên wrapper cũ, không ghi đè vì chưa biết chủ sở hữu. Nếu đích đổi thành Python `3.13`, dừng ngay ở kiểm tra tương thích dù wrapper đã đúng; cần một bản phát hành có phạm vi hỗ trợ được duyệt, không bỏ điều kiện `Requires-Python`. Hai nhánh đều kết thúc bằng yêu cầu bổ sung hồ sơ, không cài thử để đoán.

## Lỗi thường gặp và cách sửa

| Tín hiệu trong hồ sơ | Khả năng cần kiểm tra và hệ quả | Kết luận an toàn trong bài | Cách sửa cụ thể trong hồ sơ đề xuất |
|---|---|---|---|
| Có module nhưng không có console entry point | Thiếu khai báo lệnh hoặc sai artifact; installer không có hợp đồng để tạo lệnh | Chưa đủ hợp đồng CLI; trả hồ sơ cho người phát hành | Bổ sung `[project.scripts]` trong nguồn và yêu cầu bản trích `entry_points.txt` của artifact mới khớp, không sửa tay wheel đã phát hành |
| Entry point ghi `main_cli`, nguồn chỉ có `main` | Tham chiếu callable lệch nhau; wrapper sẽ không gọi được hàm đã nêu | Không đạt kiểm tra tĩnh, chưa cần chạy để biết có mâu thuẫn | Đề xuất sửa tham chiếu thành `chao_noi_bo.cli:main`, đối chiếu lại cả nguồn và metadata trước đợt phát hành được duyệt |
| Wheel có `py3`, đích là Python `3.11` | Bỏ sót `Requires-Python`; chọn interpreter không được hỗ trợ | Ngoài phạm vi của bản `1.2.0` | Chọn Python `3.12` tin cậy đã sẵn có hoặc yêu cầu bản khác có hỗ trợ được xác nhận; không nới metadata để lách điều kiện |
| Có wheel gốc, thiếu wheel của dependency | Bundle chưa đầy đủ; không thể đáp ứng hợp đồng runtime ngoại tuyến | Dừng, không mở registry làm nguồn dự phòng | Liệt kê dependency trực tiếp/bắc cầu còn thiếu cho đúng đích và trả yêu cầu chuẩn bị bundle đầy đủ qua quy trình riêng |
| Không có bằng chứng hash hay nguồn gốc | Artifact chưa được nhận diện tin cậy; có nguy cơ duyệt nhầm byte hoặc nhầm nhà phát hành | Chưa cho phép cài; không tự tạo hash thay bằng chứng nguồn gốc | Yêu cầu chủ sở hữu, revision và bản kê hash qua kênh tin cậy; ghi “chưa có” cho tới khi nhận được bằng chứng |
| Metadata mới nhưng wrapper phân giải về bản cũ | Điểm gọi chưa được chuyển hoặc trùng tên; người dùng vẫn gọi phiên bản cũ | Rà soát sở hữu và định tuyến, không ép ghi đè | Ghi rõ hai đường dẫn và phiên bản, xác định chủ sở hữu rồi đề xuất chuyển điểm gọi có duyệt và có đường lui |
| Chỉ thành công từ thư mục nguồn | Có thể đang dùng checkout thay vì package đã cài; phụ thuộc ngầm vào máy phát triển | Chưa chứng minh được khả năng phân phối | Đánh dấu thiếu bằng chứng ngoài checkout, đưa điều kiện kiểm chứng artifact trong môi trường sạch vào kế hoạch nghiệm thu riêng |
| Thông báo môi trường do hệ điều hành quản lý | Đang nhắm sai môi trường; cố vượt chặn có thể làm xung đột phần mềm hệ thống | Chọn môi trường riêng, không phá bảo vệ | Sửa đích trong kế hoạch sang pipx hoặc venv riêng với interpreter phù hợp, không thêm quyền quản trị hay cờ phá bảo vệ |
| Kế hoạch dùng nguồn hoặc URL chưa duyệt | Có thể phát sinh build hoặc truy cập ngoài; mất ranh giới kiểm soát | Ngoài ranh giới ngoại tuyến của bài | Loại nguồn ngoài khỏi kế hoạch, yêu cầu wheel cục bộ đã duyệt và xác nhận bootstrap; giữ chặn mạng ở cấp lab |

Không coi lệnh có tên “dry run” hoặc việc gọi `--help` của **mã chưa tin cậy** là phép xem tĩnh. Chỉ đọc các bản trích văn bản đã có trong bài. Đọc nguồn để tìm hành vi đáng ngờ cũng không đủ bảo đảm an toàn cho mọi dependency hay artifact không khớp nguồn.

## Bài thực hành

Bốn bài độc lập dưới đây chỉ tạo câu trả lời dạng văn bản. Không tạo môi trường, không sửa artifact, không gọi CLI, installer, build backend hay registry.

1. **Cơ bản: sửa hợp đồng entry point.** Nguồn được cung cấp có `chao_noi_bo/cli.py` định nghĩa `def main() -> int`, còn cấu hình nguồn ghi `[project.scripts]` với `chao-nhom = "chao_noi_bo.cli:main()"`. Đầu ra: viết lại hai dòng cấu hình đề xuất đúng và một câu giải thích vì sao giá trị không có dấu gọi hàm. Đây chỉ là đề xuất trên giấy, không chỉnh artifact.
2. **Biên tương thích.** Cùng wheel `chao_noi_bo-1.2.0-py3-none-any.whl` có `Requires-Python: >=3.12,<3.13`; ba hồ sơ máy đích độc lập lần lượt ghi Python `3.11`, `3.12`, `3.13`. Giả sử các tag còn lại phù hợp. Đầu ra: bảng ba hàng gồm đích, đạt/không đạt riêng điều kiện Python và lý do; thêm một câu nêu điều mà kết quả “đạt” chưa chứng minh.
3. **Thiếu điều kiện ngoại tuyến.** Một hồ sơ mô phỏng ghi runtime dependency `mau-noi-bo==2.0.0` nhưng bundle chỉ có wheel ứng dụng; pipx chưa được xác nhận bootstrap; kế hoạch còn cho phép `--find-links` trỏ tới một URL bên ngoài chưa duyệt. Đầu ra: đúng ba cặp “thiếu/sai → cách sửa hồ sơ”, kèm quyết định có được triển khai trong bài hay không. Không tìm dependency và không tự điền checksum.
4. **Tổng hợp phương án chuyển phiên bản.** Đây là ca giả định độc lập: bản `1.2.0` đã được chấp thuận và còn nguyên; ứng viên `1.2.1` có metadata và môi trường công cụ ghi đúng Python `3.12`, entry point khớp nguồn, nhưng chưa có hash tin cậy hoặc smoke test. Shell vẫn chọn wrapper của `1.2.0`. Đầu ra: phiếu bốn dòng về artifact, môi trường, điểm gọi, quyết định; thêm hai điều kiện cần để đề xuất chuyển và cách giữ đường lui. Không chuyển wrapper thật.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Cấu hình đề xuất:

   ```toml
   [project.scripts]
   chao-nhom = "chao_noi_bo.cli:main"
   ```

   Entry point lưu tham chiếu tới callable; wrapper sẽ gọi hàm. Gắn `()` vào tên tham chiếu không mô tả đúng hợp đồng này, dù hàm nguồn có tồn tại.

2. Bảng kết quả:

   | Python đích | Điều kiện Python | Lý do |
   |---|---|---|
   | `3.11` | Không đạt | Nhỏ hơn cận dưới `3.12` |
   | `3.12` | Đạt | Thuộc khoảng `>=3.12,<3.13` |
   | `3.13` | Không đạt | Bằng cận trên bị loại trừ |

   “Đạt” ở đây chỉ là kiểm tra điều kiện Python theo dữ kiện, chưa xác nhận nguồn gốc artifact, bundle đầy đủ, định tuyến wrapper hay nghiệm thu thật.

3. Ba cặp cần ghi: **thiếu wheel dependency → yêu cầu bundle đủ dependency trực tiếp và bắc cầu cho đích**; **bootstrap chưa xác nhận → yêu cầu hồ sơ công cụ nền đã chuẩn bị bằng quy trình riêng**; **nguồn URL ngoài chưa duyệt → loại khỏi kế hoạch ngoại tuyến và chỉ tham chiếu bundle cục bộ tin cậy**. Không triển khai trong bài vì cả đầu vào và ranh giới mạng đều chưa đáp ứng; cài thử sẽ không bổ sung được bằng chứng còn thiếu một cách hợp lệ.

4. Phiếu đề xuất: **artifact:** chưa đủ nhận diện tin cậy vì thiếu hash/bản kê tin cậy; **môi trường:** các dữ kiện Python và entry point đang nhất quán nhưng chưa phải bằng chứng chạy; **điểm gọi:** vẫn ở `1.2.0`, chưa chuyển ứng viên; **quyết định:** giữ `1.2.0`, chưa chấp thuận chuyển. Hai điều kiện: hoàn tất nhận diện artifact và nghiệm thu thật được duyệt; có phương án chuyển wrapper rõ chủ sở hữu và được duyệt. Giữ artifact/hồ sơ/môi trường cũ nguyên vẹn và ghi điểm gọi cần phục hồi, vì cài ứng viên không tự tạo đường lui nguyên tử.

</details>

## Câu hỏi tự kiểm tra

Chỉ dùng dữ kiện trong bài, không gọi terminal và không tìm tên package trên registry.

### Đề bài

1. Viết lại bộ ba tên distribution, import package và console command của bản `1.2.0`. Nếu muốn đổi duy nhất tên lệnh thành `chao-doi`, metadata nào cần đổi?
2. Một hồ sơ mới giữ nguyên wheel `py3-none-any` và `Requires-Python: >=3.12,<3.13`, nhưng máy đích ghi Python `3.13`. Có được chấp thuận vì đây vẫn là Python 3 không?
3. Dựa vào bảng A/B, hồ sơ nào đang trỏ tới bản cũ? Một dòng `Version: 1.2.0` trong môi trường mới còn thiếu bằng chứng gì?
4. Người bàn giao gửi thêm dependency runtime giả định `mau-noi-bo==2.0.0` nhưng bundle chỉ chứa wheel `chao-noi-bo`. Đề xuất mở registry để “bổ sung một gói nhỏ” có nằm trong phạm vi không?
5. Hồ sơ có wheel và một hash được gửi qua cùng kênh chưa xác thực; không biết chủ sở hữu artifact. Có thể dùng môi trường biệt lập để bỏ qua bước xác minh không?
6. Nêu hai dữ kiện còn thiếu khiến chính mẫu kế hoạch mục 6 chưa thể được gọi là nghiệm thu thành công.

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Lần lượt là `chao-noi-bo`, `chao_noi_bo`, `chao-nhom`. Đổi khóa ở `[project.scripts]` và hợp đồng tài liệu liên quan; callable có thể giữ nguyên. Phải tạo bản phát hành theo quy trình được duyệt, không sửa tay artifact đã phát hành.
2. Không. Điều kiện metadata loại `3.13`; tag chung không thay đổi phạm vi đó.
3. B. Cần bằng chứng điểm gọi dẫn tới wrapper của môi trường mới và bằng chứng nghiệm thu thật, không chỉ metadata tồn tại trong một môi trường nào đó.
4. Không. Bundle không đủ; dependency phải được chuẩn bị, nhận diện và duyệt theo quy trình riêng. Không bỏ ranh giới ngoại tuyến để giải quyết thiếu đầu vào.
5. Không. Tách dependency không xác thực tác giả và không giới hạn quyền của CLI khi chạy. Hash chỉ hữu ích khi gắn với bản kê đáng tin cậy.
6. Ví dụ: chưa có artifact/hash thật; chưa có kết quả smoke test thật. Ngoài ra còn phải xác minh môi trường/bootstrap và định tuyến lệnh trên máy đích được phép dùng.

</details>

## Checklist trước khi xuất bản

Checklist này dùng để rà soát **hồ sơ đề xuất phân phối**, không chứng nhận đã cài hay phát hành. Chỉ đánh dấu khi bằng chứng tương ứng đã có; ở ca học hiện tại, các mục artifact thật và nghiệm thu thật phải để trống.

- [ ] Distribution, import package, console command và phiên bản được ghi riêng, nhất quán giữa nguồn và hồ sơ.
- [ ] Entry point tham chiếu đúng module/callable có trong bản kiểm kê artifact, không có dấu `()` ở tên callable.
- [ ] `Requires-Python` và tag wheel đều được đối chiếu với từng máy đích, không suy hỗ trợ chỉ từ `py3`.
- [ ] Có chủ sở hữu/revision được duyệt và bằng chứng nhận diện artifact/hash qua kênh tin cậy, không có checksum bịa.
- [ ] Bundle đã được kiểm kê đủ runtime dependency trực tiếp/bắc cầu và wheel phù hợp cho đích, không dự phòng bằng sdist hoặc registry.
- [ ] Interpreter, pipx/pip và bootstrap đã được xác nhận sẵn sàng theo hồ sơ, không trông chờ tải ngầm.
- [ ] Môi trường công cụ và vùng công bố lệnh tách khỏi venv phát triển, Python hệ thống và công cụ cần giữ.
- [ ] Cấu hình, biến môi trường, URL trực tiếp và ranh giới chặn mạng đều được rà soát, không chỉ nhìn `--no-index`.
- [ ] Có bằng chứng wrapper shell chọn đúng môi trường/phiên bản, kể cả khi đứng ngoài checkout.
- [ ] Kỳ vọng trợ giúp/phiên bản/lời chào với dữ liệu tổng hợp được tách khỏi kết quả nghiệm thu thật có người xác nhận.
- [ ] Kế hoạch nâng cấp giữ nguyên artifact/hồ sơ cũ, nêu cách chuyển và phục hồi điểm gọi với quyền sở hữu rõ ràng.

## Kết luận

Phân phối CLI qua package là bàn giao một hợp đồng có thể kiểm tra: **artifact được nhận diện, metadata nhất quán, Python tương thích, môi trường công cụ riêng và điểm gọi đúng**. pipx giúp quản lý môi trường và công bố lệnh, nhưng không thay thế kiểm tra nguồn gốc, chuẩn bị dependency ngoại tuyến hay nghiệm thu phiên bản. Với bài này, kết quả cần đạt là một nhận xét có căn cứ từ hồ sơ, không phải một lần cài đặt hoặc publish thật.

## Tài liệu tham khảo

- [PyPA: Entry points specification](https://packaging.python.org/en/latest/specifications/entry-points/): tra cấu trúc entry point, `console_scripts` và cách wrapper gọi callable.
- [PyPA: Core metadata specifications](https://packaging.python.org/en/latest/specifications/core-metadata/): phân biệt `Requires-Python`, `Requires-Dist` và các trường định danh distribution.
- [PyPA: Binary distribution format](https://packaging.python.org/en/latest/specifications/binary-distribution-format/): tra cấu trúc wheel, thư mục `.dist-info` và vai trò của `RECORD`.
- [Python 3.12: venv](https://docs.python.org/3.12/library/venv.html): tra quan hệ giữa môi trường ảo và interpreter nền, đường gọi script và giới hạn di chuyển môi trường.
- [Pipx 1.7.1: How pipx works](https://raw.githubusercontent.com/pypa/pipx/1.7.1/docs/how-pipx-works.md): đối chiếu cơ chế môi trường ứng dụng và công bố lệnh đúng phiên bản dùng trong ví dụ.
- [Pip: pip install](https://pip.pypa.io/en/stable/cli/pip_install/): tra phạm vi của `--no-index`, `--find-links` và `--only-binary` khi thẩm định kế hoạch chỉ nhận wheel cục bộ.
