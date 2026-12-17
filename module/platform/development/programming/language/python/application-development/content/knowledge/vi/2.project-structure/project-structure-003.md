# Vai trò của pyproject.toml và các tệp cấu hình dự án

> **Trọng tâm bài học:** Phân biệt metadata đóng gói, cấu hình công cụ, dữ liệu khóa phụ thuộc và cấu hình lúc chạy để biết ai đọc từng tệp. **Nguyên tắc cốt lõi:** Mỗi quyết định cần một nguồn chính thức, và phải kiểm chứng bằng môi trường sạch cùng artifact thực tế thay vì chỉ dựa vào việc mã chạy trên máy cá nhân.

## Mục tiêu học tập

- Phân loại một giá trị cấu hình vào metadata dự án, quy tắc phát triển, dữ liệu khóa hoặc cấu hình runtime.
- Viết `pyproject.toml` có backend dựng gói, metadata, extras và điểm vào CLI nhất quán với cấu trúc `src/`.
- Phân biệt phụ thuộc dựng, phụ thuộc chạy và phụ thuộc phát triển để khai báo đúng nơi.
- Chẩn đoán lỗi cú pháp TOML, lỗi cấu hình công cụ và lỗi artifact bằng dấu hiệu kiểm chứng cụ thể.
- Thiết kế quy trình cài đặt, kiểm thử và kiểm tra wheel không làm lộ bí mật runtime.

Một dự án Python có thể chạy tốt trên máy người viết nhưng thất bại khi cài vào môi trường sạch, chạy kiểm thử trong CI hoặc triển khai thành dịch vụ web. Nguyên nhân thường không nằm trong thuật toán: phiên bản Python chưa được khai báo, một thư viện chỉ được cài thủ công, công cụ kiểm tra mã dùng quy tắc khác nhau, hoặc cấu hình kết nối cơ sở dữ liệu bị trộn vào cấu hình đóng gói.

`pyproject.toml` giúp mô tả dự án và tổ chức cấu hình của nhiều công cụ quanh một điểm vào có quy ước. Tuy vậy, nó không thay thế tất cả các tệp khác và cũng không tự quản lý toàn bộ vòng đời ứng dụng. Hiểu rõ ai đọc tệp nào là nền tảng để tổ chức dự án CLI, dịch vụ API và ứng dụng có cơ sở dữ liệu hoặc tác vụ nền một cách nhất quán.

## 1. Bốn loại cấu hình cần tách biệt

Trước khi chọn tên tệp, hãy phân loại điều cần cấu hình.

| Loại | Câu hỏi được trả lời | Ví dụ nơi lưu |
| --- | --- | --- |
| Mô tả và đóng gói dự án | Gói tên gì, cần Python nào, cài những phụ thuộc nào, tạo lệnh gì? | `[project]`, `[build-system]` trong `pyproject.toml` |
| Quy tắc phát triển | Kiểm thử ở đâu, kiểm tra mã theo quy tắc nào? | `[tool.*]`, hoặc tệp riêng của công cụ |
| Môi trường có thể tái tạo | Chính xác những phiên bản phụ thuộc nào được sử dụng? | Lockfile hoặc tệp phụ thuộc đã khóa theo quy trình của dự án |
| Cấu hình lúc chạy | Kết nối cơ sở dữ liệu nào, cổng nào, khóa truy cập nào? | Biến môi trường, dịch vụ quản lý bí mật, cấu hình triển khai |

Các loại này có liên hệ nhưng không đồng nghĩa. Ví dụ:

- `requires-python = ">=3.11"` mô tả yêu cầu của gói, không cài Python 3.11 cho máy.
- Một nhóm phụ thuộc kiểm thử mô tả những gì cần cài, không tự chạy kiểm thử.
- Khai báo phụ thuộc trình điều khiển cơ sở dữ liệu không cung cấp địa chỉ hoặc mật khẩu cơ sở dữ liệu.
- Có lockfile không có nghĩa CI đang sử dụng nó. Lệnh cài đặt trong CI phải thực sự thực thi quy trình dùng lockfile đó.

Nguyên tắc quan trọng: **mỗi quyết định nên có một nguồn chính thức và một công cụ chịu trách nhiệm đọc nguồn đó**.

## 2. pyproject.toml nằm ở đâu và ai đọc nó?

Tệp thường nằm tại thư mục gốc của dự án phân phối Python, cùng cấp với `src/`, `tests/` và `README.md`:

```text
so-viec/
├── pyproject.toml
├── README.md
├── .gitignore
├── .env.example
├── src/
│   └── so_viec/
│       ├── __init__.py
│       └── cli.py
└── tests/
    └── test_cli.py
```

Đây là thư mục gốc của **một dự án**, không nhất thiết là thư mục gốc của toàn bộ kho mã. Một monorepo có thể chứa nhiều dự án con, mỗi dự án có `pyproject.toml` riêng. Không mặc định rằng mọi công cụ đều kế thừa và gộp cấu hình từ tất cả các thư mục cha; cơ chế tìm tệp và quy tắc ưu tiên phụ thuộc từng công cụ.

Ba vùng chính có vai trò khác nhau:

```toml
[build-system]
# Cách dựng bản phân phối của dự án.

[project]
# Metadata chuẩn của dự án phân phối.

[tool.ten_cong_cu]
# Cấu hình riêng do công cụ tương ứng định nghĩa.
```

Không có một chương trình duy nhất đọc và thực thi tất cả các vùng này. Các thành phần tham gia gồm:

| Thành phần | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| Build frontend | Điều phối quá trình dựng gói và gọi backend | `python -m build`, phần dựng gói của pip |
| Build backend | Tạo metadata, wheel và source distribution theo giao diện dựng gói | Setuptools, Hatchling, Flit |
| Trình cài đặt hoặc quản lý môi trường | Cài gói và giải quyết phụ thuộc theo khả năng của công cụ | pip và các trình quản lý môi trường khác |
| Công cụ phát triển | Đọc phần cấu hình thuộc công cụ đó | pytest, Ruff, mypy |
| Chính ứng dụng | Đọc cấu hình nghiệp vụ mà mã ứng dụng hỗ trợ | Đọc `DATABASE_URL` từ môi trường |

Vì vậy, thêm `[tool.ruff]` không làm pip chạy Ruff. Tương tự, thêm một bảng tùy ý vào TOML không khiến ứng dụng tự đọc bảng đó.

## 3. Đọc và viết TOML đúng mức cần thiết

TOML là định dạng dữ liệu cấu hình, không phải mã Python. Bảng được đặt trong dấu ngoặc vuông, mỗi thuộc tính có dạng `khóa = giá_trị`.

```toml
[project]
name = "so-viec"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
    # Danh sách các chuỗi khai báo phụ thuộc.
]

[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "-ra"
```

Một số điểm cần nhớ:

- Chuỗi thông thường cần dấu nháy; `true` và `false` là giá trị boolean, không phải `True` và `False` của Python.
- Mảng dùng dấu ngoặc vuông, ví dụ `["một", "hai"]`; có thể xuống dòng và để dấu phẩy sau phần tử cuối.
- Dấu `#` mở đầu chú thích ngoài chuỗi.
- Không dùng dấu phẩy để ngăn cách các dòng thuộc tính như trong JSON.
- Không khai báo cùng một khóa hai lần trong cùng bảng và không lặp lại định nghĩa cùng một bảng thông thường.
- Tên như `[tool.pytest.ini_options]` là cấu trúc bảng lồng nhau theo TOML; nó không phải đường dẫn thư mục.
- Tệp hợp lệ về cú pháp TOML vẫn có thể sai với công cụ. Chẳng hạn `testpath` viết thiếu chữ `s` không trở thành tùy chọn `testpaths` chỉ vì TOML đọc được nó.

Không đặt biểu thức Python vào giá trị TOML để mong được thực thi. Việc thay thế `${DATABASE_URL}` cũng không tự xảy ra chỉ vì chuỗi có cú pháp giống biến môi trường. Công cụ hoặc mã đọc cấu hình phải hỗ trợ và thực hiện phép thay thế ấy.

## 4. [build-system]: chọn cách dựng gói

Ví dụ dùng Setuptools:

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"
```

Hai khóa này trả lời hai câu hỏi:

- `requires`: cần những phụ thuộc ban đầu nào để chạy backend dựng gói?
- `build-backend`: frontend phải gọi backend nào?

Trong quy trình dựng cô lập thông thường, frontend chuẩn bị môi trường dựng riêng và cài các yêu cầu dựng cần thiết. Môi trường này khác với môi trường chạy ứng dụng. Các chi tiết triển khai còn phụ thuộc frontend và các tùy chọn đang dùng.

### Không trộn phụ thuộc dựng và phụ thuộc chạy

Nếu ứng dụng gửi HTTP hoặc truy cập cơ sở dữ liệu lúc chạy, thư viện thực hiện việc đó thường thuộc `project.dependencies`, không phải `build-system.requires`.

Ngược lại, một plugin cần để tạo phiên bản từ thông tin quản lý mã nguồn hoặc để biên dịch phần mở rộng có thể là phụ thuộc dựng. Cần khai báo ở đúng nơi theo yêu cầu của backend hoặc plugin.

```text
Phụ thuộc dựng → giúp tạo gói cài đặt
Phụ thuộc chạy → giúp gói đã cài thực hiện chức năng
Phụ thuộc phát triển → giúp người phát triển kiểm thử, kiểm tra và bảo trì
```

Một lỗi hay gặp là quá trình dựng chỉ thành công trên máy cá nhân vì plugin đã được cài thủ công. Khi frontend dựng trong môi trường sạch, plugin không còn tồn tại. Cách sửa là khai báo đúng phụ thuộc dựng, không phải tắt cô lập để che lỗi.

`setuptools>=68` trong bài là một ràng buộc minh họa cho backend đang chọn, không phải tuyên bố đây là phiên bản mới nhất hoặc phù hợp với mọi dự án. Khi chọn backend khác, phải thay cả yêu cầu dựng lẫn tên backend theo giao diện của backend đó. Không ghép `requires` của một backend với `build-backend` của backend khác.

## 5. [project]: hợp đồng mô tả gói phân phối

Phần `[project]` chứa metadata chuẩn hóa của dự án. Với dự án mẫu:

```toml
[project]
name = "so-viec"
version = "0.1.0"
description = "Công cụ dòng lệnh quản lý danh sách việc mẫu"
readme = "README.md"
requires-python = ">=3.11"
dependencies = []
```

### Tên phân phối, tên import và tên lệnh là ba khái niệm

Trong cùng một dự án có thể có:

| Tên | Ví dụ | Dùng ở đâu? |
| --- | --- | --- |
| Tên phân phối | `so-viec` | Metadata gói, lệnh cài đặt |
| Tên package import | `so_viec` | `import so_viec` |
| Tên lệnh CLI | `so-viec` | Gõ trong terminal sau khi cài |

Tên phân phối có dấu gạch nối không có nghĩa tên import cũng được dùng dấu gạch nối. Quy tắc chuẩn hóa tên phân phối của hệ sinh thái đóng gói cũng không tự đổi cấu trúc package trên đĩa.

Không coi việc chọn được một tên trong tệp cấu hình là đã được quyền phát hành tên đó trên kho gói công cộng. Quyền sở hữu tên và quy trình phát hành là vấn đề riêng.

### Phiên bản Python tối thiểu phải phản ánh mã thật

`requires-python = ">=3.11"` thông báo rằng các phiên bản thấp hơn không được hỗ trợ. Nó không kiểm tra mã có tương thích với mọi phiên bản cao hơn hay không. Dự án vẫn cần quyết định phạm vi hỗ trợ và kiểm thử trên các phiên bản đã cam kết.

Các cấu hình khác phải phù hợp với quyết định này. Ví dụ, công cụ kiểm tra mã nên phân tích theo mức ngôn ngữ Python 3.11 nếu đó là mức tối thiểu. Không nên để bộ định dạng hoặc người phát triển vô tình đưa cú pháp chỉ có ở bản Python cao hơn vào mã đang tuyên bố hỗ trợ Python 3.11.

### README và phiên bản cần một nguồn chính

`readme = "README.md"` tham chiếu tới tệp dùng làm mô tả dài của dự án phân phối. Phải có đúng tệp, đúng tên và đúng chữ hoa/thường. Lỗi có thể chỉ xuất hiện khi dựng gói trên hệ thống phân biệt hoa/thường.

Với dự án nhỏ, phiên bản tĩnh trong `[project]` dễ theo dõi. Khi cần phiên bản động, dùng cơ chế `dynamic` và cấu hình do backend hỗ trợ. Chẳng hạn:

```toml
[project]
name = "so-viec"
dynamic = ["version"]
```

Đoạn này **chỉ minh họa việc khai báo một trường động, chưa phải cấu hình dựng hoàn chỉnh**. Backend còn phải biết lấy phiên bản từ đâu. Không vừa đặt `version = "0.1.0"` vừa liệt kê `version` trong `dynamic`. Cũng không duy trì hai bản số phiên bản bằng tay nếu không có lý do và cơ chế kiểm tra đồng bộ.

## 6. Phụ thuộc: khai báo khả năng khác với khóa môi trường

### Phụ thuộc chạy bắt buộc

Một mục trong `dependencies` là chuỗi theo cú pháp khai báo yêu cầu của hệ sinh thái Python. Khi cài dự án, trình cài đặt dùng metadata này để giải quyết phụ thuộc chạy.

```toml
[project]
# Các trường metadata khác được lược bỏ trong ví dụ này.
dependencies = [
    "httpx>=0.27,<1",
]
```

Đây là ví dụ cách viết một khoảng phiên bản, không phải danh sách phiên bản đã được kiểm thử hoặc khuyến nghị an toàn cho một ứng dụng cụ thể. Giới hạn thực tế phải dựa vào API ứng dụng dùng, kết quả kiểm thử và chính sách cập nhật của dự án.

Không cần liệt kê trực tiếp mọi phụ thuộc bắc cầu mà thư viện kéo theo. Tuy nhiên, nếu mã ứng dụng trực tiếp import và dựa vào một thư viện thì nên khai báo thư viện đó là phụ thuộc trực tiếp, thay vì trông chờ nó tình cờ xuất hiện qua thư viện khác.

### Phụ thuộc tùy chọn và extras

Các tính năng không bắt buộc có thể được mô tả bằng extras:

```toml
[project.optional-dependencies]
web = ["fastapi", "uvicorn"]
test = ["pytest"]
lint = ["ruff"]
```

Cài một hoặc nhiều extra:

```bash
python -m pip install ".[web]"
python -m pip install -e ".[test,lint]"
```

Ở đây:

- `web` biểu thị tính năng web tùy chọn của gói.
- `test` và `lint` là lựa chọn đơn giản cho dự án học tập để cài công cụ phát triển.
- Các tên extra là do dự án chọn; không có phép màu gắn với tên `test` hoặc `lint`.
- Extras được đưa vào metadata phân phối. Nếu muốn giữ nhóm phát triển nội bộ tách khỏi metadata này, có thể dùng cơ chế nhóm phụ thuộc mà trình quản lý dự án hỗ trợ.

Không giả định pip hoặc một công cụ bất kỳ sẽ tự cài mọi nhóm phụ thuộc chỉ vì nhóm đó được khai báo. Cú pháp và lệnh chọn nhóm phải khớp với công cụ thực tế. Trong các ví dụ có thể chạy của bài này, chỉ dùng extras để giữ một quy trình nhất quán.

### Vì sao vẫn cần lockfile hoặc quy trình khóa phụ thuộc?

Một khoảng như `httpx>=0.27,<1` cho phép nhiều phiên bản. Lần giải quyết phụ thuộc vào các ngày khác nhau có thể tạo ra hai môi trường khác nhau mà đều đáp ứng khai báo.

Có thể hình dung:

```text
Khai báo dự án + Python/hệ điều hành mục tiêu
                    ↓ giải quyết phụ thuộc
        Tập phiên bản đã chọn cho môi trường
                    ↓ ghi theo công cụ/quy trình
               Dữ liệu khóa phụ thuộc
```

Lockfile thường ghi các phiên bản cụ thể và có thể chứa thông tin bổ sung như hash, nguồn gói, điều kiện nền tảng. Phạm vi thể hiện phụ thuộc vào định dạng và công cụ. Chẳng hạn một dự án dùng công cụ tương ứng có thể có `uv.lock` hoặc `poetry.lock`; không nên tạo nhiều lockfile từ nhiều trình quản lý mà không xác định cái nào có hiệu lực.

Với ứng dụng được triển khai, thường nên quản lý dữ liệu khóa phụ thuộc trong kho mã và dùng nó ở CI/triển khai. Khi sửa khai báo phụ thuộc, cập nhật dữ liệu khóa bằng công cụ tương ứng, xem xét thay đổi rồi kiểm thử. Không sửa số phiên bản bằng tay trong lockfile để làm cho diff trông nhỏ hơn.

`requirements.txt` cũng không mặc nhiên là lockfile. Nó có thể chỉ chứa các khoảng phiên bản, hoặc là kết quả xuất đã khóa từ một quy trình khác. `pip freeze` phản ánh các gói trong môi trường đang xét; nếu môi trường bị trộn nhiều công việc, kết quả có thể chứa thư viện không thuộc dự án. Tệp khóa môi trường của ứng dụng cũng không nên biến thành yêu cầu cứng với mọi người dùng của một thư viện công cộng.

## 7. Điểm vào CLI và cấu trúc src

Khai báo một lệnh cài đặt được:

```toml
[project.scripts]
so-viec = "so_viec.cli:main"
```

Vế phải có dạng `module:callable`. Trình cài đặt tạo lệnh `so-viec` để gọi hàm `main` trong module `so_viec.cli`. Không viết dấu ngoặc gọi hàm như `main()` trong chuỗi này.

Đây không phải cấu hình máy chủ WSGI hoặc ASGI. Một dịch vụ web thường có đối tượng ứng dụng và lệnh máy chủ riêng, được đưa vào cấu hình triển khai. Khai báo extra `web` không làm dịch vụ tự khởi động.

Với Setuptools và bố cục `src/`, có thể khai báo vị trí tìm package rõ ràng:

```toml
[tool.setuptools.packages.find]
where = ["src"]
```

Điều này thuộc cấu hình riêng của backend, không phải metadata chuẩn của `[project]`. Backend khác có thể dùng cách khác để xác định package được đưa vào bản phân phối.

Bố cục `src/` giúp giảm khả năng kiểm thử vô tình import mã từ thư mục làm việc thay vì gói đã cài. Nó không thay thế việc kiểm tra artifact đóng gói. Dự án vẫn cần cài package vào môi trường kiểm thử và kiểm tra nội dung wheel.

Lệnh cài editable thường dùng khi phát triển:

```bash
python -m pip install -e ".[test,lint]"
```

Sau đó, nhiều thay đổi mã nguồn Python có hiệu lực mà không cần cài lại. Nhưng khi thay đổi metadata, phụ thuộc, điểm vào CLI hoặc cơ chế dựng, có thể cần cài lại để cập nhật phần đã được sinh trong môi trường. Editable install không phải bằng chứng rằng wheel phát hành chứa đủ tệp.

## 8. Sản phẩm mẫu: gói CLI Sổ Việc đầu-cuối

Ví dụ sau là một gói CLI dùng thư viện chuẩn. Nó không cần cơ sở dữ liệu hoặc máy chủ web để chứng minh quy trình cấu hình. Nhờ vậy, người học có thể phân biệt vấn đề cấu trúc dự án với vấn đề hạ tầng.

**Kịch bản và đầu vào:** Nhóm cần phát hành khung CLI Sổ Việc phiên bản `0.1.0`, hỗ trợ Python từ 3.11, nhận tên qua `--name` và có lệnh sau khi cài đặt. Đầu vào kiểm chứng là `so-viec --name An`; đầu ra phải là `Xin chào, An!` kèm mã thoát `0`. Sản phẩm bàn giao gồm các tệp dưới đây, wheel và source distribution; chưa bao gồm nghiệp vụ lưu danh sách việc.

### pyproject.toml hoàn chỉnh

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "so-viec"
version = "0.1.0"
description = "Công cụ dòng lệnh quản lý danh sách việc mẫu"
readme = "README.md"
requires-python = ">=3.11"
dependencies = []

[project.optional-dependencies]
test = ["pytest"]
lint = ["ruff"]

[project.scripts]
so-viec = "so_viec.cli:main"

[tool.setuptools.packages.find]
where = ["src"]

[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "-ra"

[tool.ruff]
line-length = 88
target-version = "py311"

[tool.ruff.lint]
select = ["E4", "E7", "E9", "F", "I"]
```

Các phụ thuộc công cụ ở đây chưa khóa phiên bản để tập trung minh họa vai trò của từng vùng cấu hình. Đây không phải một môi trường triển khai có thể tái tạo nguyên trạng. Dự án thực tế cần chọn và quản lý phiên bản công cụ bằng quy trình nhất quán.

### Mã nguồn

Tạo `src/so_viec/__init__.py` như một tệp rỗng để khai báo package thông thường. Nội dung `src/so_viec/cli.py`:

```python
import argparse


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Chào từ công cụ Sổ Việc")
    parser.add_argument("--name", default="bạn")
    args = parser.parse_args(argv)
    print(f"Xin chào, {args.name}!")
    return 0
```

Nội dung `tests/test_cli.py`:

```python
import pytest

from so_viec.cli import main


def test_main_greets_user(capsys):
    exit_code = main(["--name", "An"])

    assert exit_code == 0
    assert capsys.readouterr().out == "Xin chào, An!\n"


def test_main_rejects_missing_name_value(capsys):
    with pytest.raises(SystemExit) as exc_info:
        main(["--name"])

    assert exc_info.value.code == 2
    assert "error:" in capsys.readouterr().err
```

Nội dung tối thiểu của `README.md`:

```markdown
# Sổ Việc

Gói CLI mẫu minh họa cấu trúc dự án Python.

Sau khi cài gói, chạy `so-viec --name An`.
```

### Chuỗi thao tác kiểm chứng

Các lệnh dưới đây chạy từ thư mục chứa `pyproject.toml`. Chọn trình thông dịch Python đáp ứng `requires-python` và thực hiện trong môi trường ảo dành riêng cho dự án.

```bash
python -m venv .venv
```

Kích hoạt môi trường theo shell đang dùng:

```bash
# Shell POSIX, chẳng hạn bash:
source .venv/bin/activate
```

```powershell
# PowerShell trên Windows:
.\.venv\Scripts\Activate.ps1
```

Sau khi kích hoạt:

```bash
python -m pip install -e ".[test,lint]"
python -m pytest
python -m ruff check .
python -m ruff format --check .
so-viec --name An
```

Kết quả chức năng mong đợi là kiểm thử thành công và lệnh CLI in `Xin chào, An!`. Các lệnh kiểm tra mã có thể chỉ ra thay đổi định dạng hoặc lỗi mã nếu người học đã chỉnh ví dụ; cần xử lý chúng trước khi coi quy trình đã đạt.

Tạo artifact phân phối bằng frontend dựng gói:

```bash
python -m pip install build
python -m build
```

Thông thường quy trình này tạo source distribution và wheel trong `dist/`. Với tên và phiên bản của ví dụ, có thể kiểm tra danh sách tệp wheel bằng:

```bash
python -m zipfile -l dist/so_viec-0.1.0-py3-none-any.whl
```

Tên wheel thực tế phải được lấy từ artifact vừa tạo nếu dự án hoặc backend sinh tên khác. Kiểm tra rằng nó chứa package `so_viec` và metadata, không chứa `.env`, dữ liệu khách hàng hoặc tệp bí mật.

Cuối cùng, cài wheel đó vào **một môi trường ảo sạch khác** rồi chạy lệnh CLI từ bên ngoài thư mục kho mã. Bước này phát hiện lỗi mà editable install có thể che đi, ví dụ package hoặc tài nguyên cần thiết không được đưa vào wheel.

### Phân tích thiết kế và nhánh ngoại lệ

1. **Dùng `src/` cùng cấu hình tìm package rõ ràng:** kiểm thử phải làm việc với dự án đã cài, giảm phụ thuộc vô tình vào thư mục hiện hành. Kiểm tra wheel vẫn là bước riêng vì editable install không chứng minh nội dung artifact.
2. **Giữ `dependencies = []`:** chức năng chào chỉ dùng `argparse` của thư viện chuẩn. `pytest` và Ruff thuộc extras phát triển, nên người chỉ sử dụng CLI không cần cài chúng.
3. **Tách tên lệnh khỏi module:** `so-viec` là giao diện người dùng, còn `so_viec.cli:main` là callable trong package. Hàm nhận `argv` tùy chọn để kiểm thử đối số trực tiếp mà không sửa `sys.argv` toàn cục.
4. **Một nguồn quy tắc cho mỗi công cụ:** pytest đọc bảng của pytest, Ruff đọc bảng của Ruff; cùng nằm trong một tệp không có nghĩa công cụ này chạy thay công cụ kia. CI phải gọi từng lệnh kiểm tra đã quy định.

**Nhánh biên:** Không truyền `--name` thì dùng tên mặc định `bạn`; truyền `--name` nhưng thiếu giá trị thì `argparse` báo lỗi trên stderr và kết thúc với mã `2`, không in lời chào thành công. Kiểm thử thứ hai xác nhận nhánh thiếu giá trị. Nếu sửa chuỗi `project.scripts`, phải cài lại dự án trước khi kiểm tra lệnh vì wrapper cũ có thể vẫn còn trong môi trường.

## 9. [tool.*]: gom cấu hình, không gom trách nhiệm

Dự án có thể dùng chung `pyproject.toml` cho nhiều công cụ:

```toml
[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "-ra"

[tool.ruff]
line-length = 88
target-version = "py311"
```

Lợi ích là người mới mở dự án thấy ngay các quy tắc phát triển. Nhưng mỗi bảng vẫn do công cụ tương ứng định nghĩa và đọc.

Các tình huống cần phân biệt:

1. **Cú pháp đúng, tên bảng sai:** công cụ có thể không đọc cấu hình như mong muốn.
2. **Cấu hình đúng, phiên bản công cụ không hỗ trợ tùy chọn:** cần điều chỉnh phiên bản hoặc cấu hình, không coi tệp TOML là lỗi duy nhất.
3. **Cấu hình đúng, chạy từ thư mục khác:** công cụ có thể tìm ra một tệp khác hoặc không tìm thấy tệp dự định.
4. **Tồn tại nhiều nguồn cấu hình:** một tệp riêng hoặc tham số dòng lệnh có thể có độ ưu tiên khác với giá trị trong `pyproject.toml`.

Không nên chép một tùy chọn sang cả `pytest.ini` và `pyproject.toml` rồi trông chờ hai nơi được đồng bộ tự động. Chọn một nguồn chính cho mỗi bộ quy tắc. Khi chuyển đổi định dạng, kiểm tra khả năng hỗ trợ của phiên bản công cụ, chuyển cấu hình có chủ đích và loại bỏ phần trùng sau khi xác minh.

## 10. Vai trò của các tệp cấu hình và tài liệu khác

`pyproject.toml` là điểm tập trung quan trọng, nhưng một kho mã lành mạnh không chỉ có một tệp.

| Tệp hoặc nhóm tệp | Nên chứa gì? | Không nên dùng để làm gì? |
| --- | --- | --- |
| `README.md` | Mục đích, yêu cầu, cách cài, cách chạy và kiểm thử | Thay thế khai báo phụ thuộc máy đọc được |
| `LICENSE` hoặc tệp giấy phép phù hợp | Điều khoản quyền sử dụng và phân phối | Suy ra giấy phép chỉ từ mô tả marketing |
| `.gitignore` | Những tệp sinh ra hoặc cục bộ không nên đưa vào Git | Xóa bí mật đã commit, hoặc kiểm soát hoàn toàn nội dung gói phát hành |
| `.env.example` | Tên biến môi trường, giá trị mẫu không nhạy cảm | Lưu khóa thật, mật khẩu thật |
| `.env` | Giá trị cục bộ nếu ứng dụng/công cụ có cơ chế nạp | Trở thành dữ liệu chung được commit hoặc đưa vào image |
| Lockfile | Kết quả khóa phụ thuộc theo công cụ đã chọn | Thay thế mục đích và phạm vi phụ thuộc trong metadata |
| `requirements*.txt` | Đầu vào cài đặt, ràng buộc hoặc bản xuất theo quy ước rõ ràng | Tự động trở thành metadata chuẩn của dự án |
| `setup.cfg`, `setup.py` | Cấu hình hoặc logic tương thích với dự án/quy trình cần chúng | Là phần bắt buộc phải thêm cho mọi dự án có `pyproject.toml` |
| `.editorconfig` | Quy ước cơ bản của trình soạn thảo, như xuống dòng và thụt lề | Thay thế toàn bộ formatter hoặc linter |
| `tox.ini`, `noxfile.py` | Điều phối nhiều môi trường hoặc phiên kiểm tra khi dự án cần | Tự quyết định metadata gói mà không có khai báo phù hợp |
| `.pre-commit-config.yaml` | Hook kiểm tra trước commit theo công cụ đang dùng | Thay thế kiểm tra bắt buộc trên CI |
| Tệp CI | Các lệnh kiểm tra, dựng, phát hành trên hệ thống CI | Trở thành nơi duy nhất ghi lại phụ thuộc cần cho phát triển |
| `Dockerfile`, tệp triển khai máy chủ | Môi trường hệ thống, lệnh khởi động, cấu hình triển khai | Chứa bí mật trong lớp image hoặc thay thế metadata gói |

### Một .gitignore tối thiểu

```gitignore
.venv/
__pycache__/
*.py[cod]
.pytest_cache/
.ruff_cache/
.mypy_cache/
.coverage
htmlcov/
build/
dist/
*.egg-info/
.env
.env.*
!.env.example
```

Đây là điểm khởi đầu, cần điều chỉnh theo dự án. Không thêm mọi lockfile vào danh sách bỏ qua một cách máy móc, đặc biệt với ứng dụng cần triển khai nhất quán.

`.gitignore` chỉ ảnh hưởng việc theo dõi tệp chưa được quản lý theo quy tắc của Git. Nó không thu hồi dữ liệu đã có trong lịch sử và không bảo đảm các công cụ đóng gói hoặc tạo image sẽ loại bỏ tệp đó. Với container, phạm vi ngữ cảnh dựng và `.dockerignore` cũng cần được xem xét riêng.

Nếu một khóa thật đã bị commit, xóa dòng hoặc thêm `.gitignore` là chưa đủ. Cần thu hồi hoặc xoay vòng khóa và xử lý lịch sử theo quy trình của tổ chức.

### Giấy phép và tài nguyên đóng gói

Có tệp `LICENSE` không tự bảo đảm mọi artifact đều chứa đúng thông tin giấy phép hoặc mọi dữ liệu runtime được đóng gói đầy đủ. Cần dùng các trường metadata, cấu hình tệp giấy phép và quy tắc tài nguyên mà backend hỗ trợ, rồi kiểm tra kết quả dựng.

Đặc biệt, template HTML, tệp SQL, dữ liệu mẫu hoặc tệp cấu hình mặc định có thể cần cấu hình package data. Không dựa vào việc mã nguồn nhìn thấy tệp trong repository để kết luận bản cài đặt cũng sẽ nhìn thấy chúng.

## 11. Cấu hình lúc chạy: không đưa bí mật vào metadata

Ứng dụng web hoặc worker nền thường có các giá trị thay đổi theo môi trường:

```text
DATABASE_URL
LOG_LEVEL
APP_ENV
```

Một `.env.example` có thể ghi:

```dotenv
APP_ENV=development
LOG_LEVEL=INFO
# Thay giá trị theo cơ sở dữ liệu của môi trường cục bộ.
DATABASE_URL=sqlite:///./local.db
```

Các dòng này là dữ liệu mẫu, không tạo cơ sở dữ liệu, không cài trình điều khiển và không làm Python tự nạp `.env`. Dự án phải chỉ rõ cơ chế đọc cấu hình: biến môi trường do shell hoặc hệ thống triển khai cung cấp, hay thư viện nạp tệp môi trường được gọi có chủ đích.

Có thể đọc biến môi trường bằng thư viện chuẩn:

```python
import os


def database_url() -> str:
    value = os.environ.get("DATABASE_URL")
    if not value:
        raise RuntimeError("Thiếu DATABASE_URL trong cấu hình môi trường")
    return value
```

Việc kiểm tra biến bắt buộc sớm giúp phát hiện lỗi triển khai rõ ràng hơn. Không đưa giá trị bí mật vào thông báo lỗi hoặc log. Một dự án lớn có thể cần lớp cấu hình kiểm tra kiểu dữ liệu và ràng buộc, nhưng nguyên tắc tách dữ liệu runtime khỏi metadata không thay đổi.

Đối với dịch vụ API và tác vụ nền:

- Khai báo thư viện ASGI/WSGI, hàng đợi hoặc trình điều khiển cơ sở dữ liệu ở nhóm phụ thuộc phù hợp.
- Đặt lệnh khởi động và số tiến trình trong cấu hình vận hành tương ứng.
- Cung cấp chuỗi kết nối và thông tin xác thực qua cơ chế cấu hình runtime.
- Giữ cấu hình máy chủ web và worker nhất quán về mã ứng dụng, nhưng không ép chúng dùng cùng mọi giá trị vận hành.

Một bảng tự đặt như `[tool.so_viec]` có thể hợp lệ về TOML, nhưng ứng dụng chỉ hiểu nó nếu có mã đọc được thiết kế rõ ràng. Không nên đặt bí mật ở đó: `pyproject.toml` thường được chia sẻ, lưu trong Git và có thể xuất hiện trong source distribution.

## 12. Đưa cấu hình vào quy trình làm việc

Một thay đổi cấu hình nên đi qua chu trình giống thay đổi mã:

```mermaid
flowchart TD
    A["Xác định loại cấu hình"] --> B["Sửa nguồn chính thức"]
    B --> C{"Có thay đổi yêu cầu phụ thuộc?"}
    C -->|Có| D["Cập nhật dữ liệu khóa nếu dự án sử dụng"]
    C -->|Không| E["Cài lại hoặc đồng bộ nếu thay đổi yêu cầu"]
    D --> E
    E --> F["Chạy kiểm thử và kiểm tra mã"]
    F --> G["Dựng wheel và source distribution"]
    G --> H["Kiểm tra artifact và thử cài sạch"]
    H --> I["Xem diff trước khi phát hành"]
```

Sơ đồ thể hiện nhánh cập nhật dữ liệu khóa, không bắt buộc mọi thay đổi cấu hình phải tạo lockfile mới. Bước cài lại đặc biệt quan trọng khi sửa metadata hoặc điểm vào; kết quả kiểm tra artifact mới là căn cứ nghiệm thu bản phân phối.

Ví dụ khi thêm tính năng gọi API:

1. Xác định thư viện nào là phụ thuộc trực tiếp lúc chạy.
2. Khai báo trong `project.dependencies`, hoặc trong extra nếu tính năng thực sự tùy chọn.
3. Cập nhật dữ liệu khóa phụ thuộc nếu dự án sử dụng.
4. Cài hoặc đồng bộ môi trường bằng quy trình của dự án.
5. Chạy kiểm thử, bao gồm hành vi khi tính năng tùy chọn chưa được cài nếu có.
6. Dựng và thử cài artifact trong môi trường sạch.

Ví dụ khi đổi độ dài dòng:

1. Sửa cấu hình formatter hoặc linter tại nguồn chính thức.
2. Chạy công cụ để xác định phần mã cần thay đổi.
3. Kiểm tra CI gọi cùng công cụ và đọc cùng bộ cấu hình.
4. Không thay phụ thuộc runtime hoặc lockfile nếu thay đổi không yêu cầu điều đó.

Không mặc định mọi lần sửa `pyproject.toml` đều phải cập nhật lockfile. Sửa mô tả dự án hoặc quy tắc độ dài dòng có tác động khác với sửa yêu cầu phụ thuộc. Đồng thời, không bỏ qua việc cài lại khi thay đổi điểm vào CLI chỉ vì các tệp `.py` vẫn chạy được trong editable mode.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| TOML không đọc được | Lặp khóa, sai dấu nháy, nhầm cú pháp JSON/Python làm dừng bước đọc tệp | Đổi boolean `True` → `true`, đặt chuỗi trong nháy, bỏ khóa trùng theo vị trí parser báo; sau đó mới kiểm tra ý nghĩa |
| Công cụ dường như bỏ qua cấu hình | Sai tên bảng, sai tệp được tìm thấy hoặc tham số ghi đè làm dùng bộ quy tắc khác | Với pytest, dùng đúng `[tool.pytest.ini_options]` và `testpaths`; xác nhận tệp có hiệu lực từ đầu ra pytest, thư mục chạy và tham số gọi |
| Cài được trên máy cá nhân nhưng dựng cô lập thất bại | Phụ thuộc dựng chỉ được cài thủ công nên không có trong môi trường dựng riêng | Thêm plugin thực sự cần cho backend vào `build-system.requires`, cấu hình theo backend rồi dựng lại cô lập; không tắt cô lập để che lỗi |
| `ModuleNotFoundError` khi chạy kiểm thử | Chưa cài dự án, cấu hình tìm package sai hoặc dùng nhầm Python khiến package không được tìm thấy | Trong đúng môi trường ảo, cài `python -m pip install -e ".[test]"`; kiểm tra `where = ["src"]` và package, rồi gọi `python -m pytest` bằng cùng Python |
| Có thể import nhưng không có lệnh CLI | Điểm vào chưa khai báo, môi trường chưa cập nhật hoặc PATH trỏ nơi khác | Khai báo `so-viec = "so_viec.cli:main"` trong `project.scripts`, cài lại dự án và kích hoạt đúng môi trường trước khi chạy lệnh |
| Cài trên Python cũ bị từ chối | Trình thông dịch không thỏa `requires-python`, nên trình cài đặt chặn bản không được hỗ trợ | Tạo môi trường với Python từ 3.11 cho ví dụ; chỉ hạ khai báo sau khi mã và kiểm thử thật sự chứng minh tương thích |
| Wheel cài được nhưng thiếu template hoặc tệp dữ liệu | Tài nguyên chỉ có trong kho mã, chưa được backend đưa vào artifact | Khai báo package data theo backend, dựng lại, liệt kê nội dung wheel bằng `python -m zipfile -l` với đường dẫn wheel rồi thử từ bản cài sạch |
| CI dùng phiên bản phụ thuộc khác máy cá nhân | Hai bên dùng quy trình khóa/cài khác nhau hoặc môi trường cũ chứa gói thừa, gây kết quả không nhất quán | Cài trong môi trường sạch bằng cùng lệnh đồng bộ và nguồn khóa đã thống nhất; xem diff dữ liệu khóa khi đổi yêu cầu phụ thuộc |
| Ứng dụng không nhận giá trị trong `.env` | Không có cơ chế nạp tệp hoặc nạp sai đường dẫn, nên môi trường tiến trình vẫn thiếu biến | Cấp `DATABASE_URL` cho tiến trình qua shell/nền tảng triển khai, hoặc nạp `.env` có chủ đích; kiểm tra thiếu biến sớm mà không log giá trị |
| Có cả `setup.cfg` và `pyproject.toml` với giá trị khác nhau | Chuyển đổi chưa hoàn tất hoặc nhiều nguồn khai báo làm khó xác định quy tắc có hiệu lực | Chọn một nơi cho từng bộ quy tắc, chuyển giá trị sang nguồn được công cụ hỗ trợ, kiểm chứng rồi xóa khai báo trùng; không duy trì hai bản thủ công |

Đi theo thứ tự giúp tiết kiệm thời gian: kiểm tra tệp được đọc, cú pháp, khả năng hỗ trợ của công cụ, rồi mới kiểm tra ảnh hưởng đến ứng dụng. Không vội thêm cùng một cấu hình vào nhiều tệp để thử vận may.

## Bài thực hành

### Bài 1. Xác định nguồn cấu hình

Dự án `bao-cao` dùng Setuptools, pytest, Ruff và một công cụ quản lý lockfile đã được nhóm thống nhất. Cần cấu hình sáu dữ kiện: Python tối thiểu 3.11; backend `setuptools.build_meta`; độ dài dòng 88; cài pytest cho người phát triển; các phiên bản đã giải quyết để triển khai; chuỗi kết nối cơ sở dữ liệu có mật khẩu thật.

**Đầu ra:** Bảng sáu dòng, mỗi dòng nêu loại cấu hình, tệp/bảng phù hợp và thành phần đọc nó. Không chép mật khẩu vào bảng; với lockfile chỉ cần ghi vai trò vì đề không quy định tên công cụ.

### Bài 2. Sửa cấu hình đúng cú pháp nhưng sai ý nghĩa

Kho mã có `README.md`, package `src/bao_cao/`, hàm `bao_cao.cli.main` và thư mục `tests/`. Mã chỉ dùng cú pháp tương thích Python 3.11. Đầu vào sau đọc được như TOML nhưng không đạt hợp đồng dự án:

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "bao-cao"
version = "0.1.0"
dynamic = ["version"]
readme = "readme.md"
requires-python = ">=3.11"

[project.scripts]
bao-cao = "bao_cao.cli:main()"

[tool.setuptools.packages.find]
where = ["src"]

[tool.pytest.ini_options]
testpath = ["tests"]

[tool.ruff]
target-version = "py312"
```

**Đầu ra:** Nêu năm điểm cần sửa cùng hệ quả, viết giá trị thay thế và chỉ ra thay đổi nào cần cài lại dự án. Chọn phiên bản tĩnh `0.1.0`; không đổi mức hỗ trợ Python hoặc đổi tên tệp để né lỗi.

### Bài 3. Kiểm chứng cấu hình runtime bị thiếu

Ứng dụng có hợp đồng `database_url()`: đọc `DATABASE_URL` từ biến môi trường, trả về chuỗi không rỗng, còn thiếu hoặc rỗng thì ném `RuntimeError` với thông báo không chứa bí mật. Không có thư viện hoặc mã nạp `.env`. Máy phát triển chỉ có tệp `.env` chứa giá trị, còn tiến trình không có biến này.

**Đầu ra:** Dự đoán kết quả hiện tại; lập bảng kiểm thử ba ca độc lập gồm thiếu biến, chuỗi rỗng và `sqlite:///./test.db`; nêu cách cấp cấu hình để ca hợp lệ chạy được. Đề xuất nội dung `.env.example` an toàn và cách xử lý nếu một mật khẩu thật từng bị commit. Không cần kết nối cơ sở dữ liệu trong bài này.

### Bài 4. Rà soát quy trình CLI và API

Một nhóm xây dựng ứng dụng Python có CLI và dự kiến bổ sung API. Dự án hiện có các vấn đề sau:

1. `pytest` đang được khai báo trong `build-system.requires` dù backend không cần nó để dựng gói.
2. Mã trong `src/so_viec/cli.py` có hàm `main`, nhưng `project.scripts` trỏ tới `so_viec.cli:run`.
3. `pyproject.toml` ghi hỗ trợ Python từ 3.11, còn quy tắc kiểm tra mã nhắm tới một phiên bản ngôn ngữ cao hơn.
4. CI cài từ một tệp phụ thuộc khác với nguồn được hướng dẫn trong README, không có quy trình cập nhật giữa hai nơi.
5. Nhóm muốn đặt mật khẩu cơ sở dữ liệu thật vào `[tool.so_viec]` để mọi người dễ chạy.
6. Một nhà phát triển chạy thành công bằng editable install và đề nghị bỏ qua kiểm tra wheel.

**Đầu ra cần bàn giao:**

- Với mỗi vấn đề, chỉ ra loại cấu hình bị đặt sai hoặc thiếu liên kết.
- Nêu tệp hoặc trường nên sửa, không bổ sung tệp chỉ để che triệu chứng.
- Viết lại điểm vào CLI cho đúng.
- Đề xuất một quy trình cài đặt/kiểm tra duy nhất cho người phát triển và CI.
- Giải thích việc cần làm trước khi triển khai API có cơ sở dữ liệu.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

### Bài 1

| Dữ kiện | Loại và nơi lưu | Thành phần đọc / lý do |
| --- | --- | --- |
| Python tối thiểu 3.11 | Metadata: `project.requires-python = ">=3.11"` | Trình cài đặt dùng metadata để kiểm tra khả năng cài; không tự cài Python |
| Backend dựng gói | Dựng gói: `build-system.build-backend`, kèm yêu cầu Setuptools trong `build-system.requires` | Frontend dùng chúng để chuẩn bị và gọi backend đúng |
| Độ dài dòng 88 | Quy tắc phát triển: `tool.ruff.line-length = 88` | Ruff đọc quy tắc này, không phải ứng dụng |
| pytest cho phát triển | Extra `project.optional-dependencies.test = ["pytest"]` trong cách tổ chức của bài | Trình cài đặt cài khi được chọn `.[test]`; không tự chạy kiểm thử |
| Phiên bản để triển khai | Dữ liệu khóa trong lockfile của công cụ đã chọn | Quy trình đồng bộ/cài đặt phải thực sự dùng tệp này mới có tác dụng |
| Chuỗi kết nối bí mật | Cấu hình runtime qua biến môi trường/dịch vụ bí mật | Mã ứng dụng đọc lúc chạy; không đưa bí mật vào metadata chia sẻ |

Các vị trí khác nhau là có chủ đích: mỗi loại phục vụ một giai đoạn và có người đọc khác nhau.

### Bài 2

1. Xóa dòng `dynamic = ["version"]`, giữ `version = "0.1.0"`: một trường không được vừa tĩnh vừa động, nếu không backend sẽ từ chối metadata.
2. Sửa thành `readme = "README.md"`: khớp đúng tệp đã cho, tránh dựng gói thất bại trên hệ thống phân biệt chữ hoa/thường.
3. Sửa thành `bao-cao = "bao_cao.cli:main"`: điểm vào chỉ tham chiếu callable, không chứa lời gọi `()`.
4. Sửa `testpath` thành `testpaths = ["tests"]`: khóa viết sai không tạo được quy tắc tìm bài kiểm thử như dự định, dù TOML hợp lệ.
5. Sửa thành `target-version = "py311"`: công cụ phải nhắm tới mức ngôn ngữ tối thiểu đã cam kết, không mặc nhiên dùng quy tắc cho Python 3.12.

Giữ các bảng còn lại như đầu vào. Cài lại dự án sau khi sửa metadata và `project.scripts` để wrapper/metadata trong môi trường được cập nhật; đổi cấu hình pytest hoặc Ruff chỉ cần chạy lại công cụ tương ứng. Sau đó kiểm thử trên Python được hỗ trợ, dựng artifact và thử lệnh từ bản cài sạch, vì sửa tệp không tự chứng minh đầu ra đã đúng.

### Bài 3

Hiện tại hàm ném `RuntimeError`: một tệp `.env` tồn tại không làm biến xuất hiện trong môi trường tiến trình.

| Ca độc lập | Chuẩn bị môi trường | Kết quả mong đợi và lý do |
| --- | --- | --- |
| Thiếu biến | Xóa `DATABASE_URL` khỏi môi trường của ca kiểm thử | Ném `RuntimeError` vì thiếu cấu hình bắt buộc |
| Chuỗi rỗng | Đặt `DATABASE_URL` thành `""` | Ném `RuntimeError` vì chuỗi rỗng không phải cấu hình hợp lệ |
| Giá trị hợp lệ theo hợp đồng | Đặt `DATABASE_URL` thành `sqlite:///./test.db` | Trả nguyên chuỗi; hàm chỉ kiểm tra hiện diện, chưa chứng minh kết nối được cơ sở dữ liệu |

Có thể dùng fixture `monkeypatch` của pytest để đặt/xóa biến riêng cho từng ca, tránh môi trường máy chạy làm sai kết quả. Shell hoặc nền tảng triển khai phải cấp biến cho tiến trình; nếu chọn nạp `.env`, cần thêm cơ chế nạp có chủ đích và quy định thứ tự ưu tiên. `.env.example` có thể chỉ chứa `DATABASE_URL=sqlite:///./local.db` cùng chú thích không dùng thông tin thật. Với mật khẩu đã commit, phải thu hồi/xoay vòng và xử lý lịch sử theo quy trình tổ chức; thêm `.gitignore` không vô hiệu hóa mật khẩu cũ.

### Bài 4

1. `pytest` thuộc nhóm phát triển/kiểm thử trong tình huống này. Chuyển sang extra hoặc nhóm được công cụ quản lý hỗ trợ, rồi cài nhóm đó trong CI; không cần đưa nó vào phụ thuộc runtime.
2. Điểm vào đúng là `so-viec = "so_viec.cli:main"`. Cần cài lại để cập nhật lệnh được sinh.
3. Căn chỉnh mức ngôn ngữ của công cụ với Python tối thiểu; kiểm thử các phiên bản mà dự án cam kết hỗ trợ.
4. Chọn nguồn chính và quy tắc tạo tệp xuất nếu còn cần tệp thứ hai. CI phải sử dụng đúng quy trình đó, không duy trì hai danh sách thủ công độc lập.
5. Cấp mật khẩu qua cơ chế bí mật runtime; `.env.example` chỉ ghi tên biến và giá trị mẫu không nhạy cảm. Nếu mật khẩu đã bị chia sẻ hoặc commit, phải xử lý thu hồi/xoay vòng phù hợp.
6. Editable install phục vụ phát triển. Vẫn cần dựng wheel, kiểm tra nội dung và thử chạy từ bản cài sạch.

Trước khi triển khai API, nhóm còn phải xác định phụ thuộc web và cơ sở dữ liệu, cách cung cấp biến môi trường, lệnh khởi động máy chủ, cơ chế áp dụng thay đổi cơ sở dữ liệu nếu có, cùng các kiểm thử cần thiết. Những quyết định đó không tự xuất hiện khi thêm một extra có tên `web`.

Quy trình thống nhất có thể là: dùng Python được hỗ trợ trong môi trường sạch; cài theo cùng nguồn phụ thuộc và cùng cơ chế khóa nếu có; chọn extras phát triển bằng `python -m pip install -e ".[test,lint]"` trong quy trình học tập không có lockfile này; chạy pytest và Ruff; dựng gói; thử cài wheel trong môi trường sạch khác. Nếu dùng lockfile, người phát triển và CI đều dùng lệnh đồng bộ của công cụ tương ứng thay vì một bên cài tự do và bên kia cài khóa. Điểm quan trọng là nguồn có hiệu lực và cách cập nhật phải thống nhất, không phải buộc bước kiểm tra wheel dùng editable install.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `[build-system].requires` không phải nơi khai báo mọi thư viện mà ứng dụng import lúc chạy?
2. `requires-python = ">=3.11"` có cài Python hoặc chứng minh mã chạy đúng trên mọi phiên bản cao hơn không?
3. Một dự án khai báo extra `web` và bảng `[tool.ruff]`. Sau khi cài dự án mặc định, dịch vụ web và Ruff có tự chạy không? Vì sao?
4. `dependencies` dùng khoảng phiên bản và lockfile khác nhau ở điều gì? Điều gì xảy ra nếu CI bỏ qua lockfile?
5. Vì sao kiểm thử thành công bằng editable install chưa đủ để nghiệm thu wheel phát hành?
6. Thêm `.env` vào `.gitignore` có bảo đảm bí mật không còn trong Git, wheel hoặc image không?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. **Phụ thuộc dựng phục vụ backend tạo artifact**, còn thư viện mà ứng dụng cần lúc chạy thuộc `project.dependencies` hoặc extra phù hợp. Môi trường dựng cô lập khác môi trường runtime, nên khai báo sai có thể làm gói dựng được nhưng bản cài thiếu thư viện.
2. **Không với cả hai.** Trường này là điều kiện tương thích trong metadata để trình cài đặt xem xét; dự án vẫn phải cung cấp trình thông dịch phù hợp và kiểm thử các phiên bản đã cam kết hỗ trợ.
3. **Không.** Extra chỉ được cài khi được chọn và vẫn không tự khởi động máy chủ. Bảng Ruff chỉ chứa dữ liệu mà Ruff đọc khi được gọi; pip không tự thực thi các công cụ có bảng cấu hình.
4. **Khoảng phiên bản mô tả các phiên bản được phép; dữ liệu khóa ghi kết quả giải quyết cụ thể theo công cụ và môi trường mục tiêu.** Nếu CI không dùng nguồn khóa thì có thể chọn các phiên bản khác máy phát triển, dù tất cả vẫn thỏa khoảng khai báo.
5. **Editable install có thể truy cập mã nguồn hoặc tài nguyên chưa được đóng vào wheel.** Cần xem nội dung artifact và chạy từ bản cài sạch ngoài kho mã để phát hiện thiếu package, tài nguyên hoặc metadata.
6. **Không.** `.gitignore` không xóa tệp đã theo dõi/lịch sử, không kiểm soát đầy đủ quy tắc đóng gói hoặc ngữ cảnh dựng image. Cần kiểm tra từng artifact và thu hồi/xoay vòng khóa đã lộ, không chỉ xóa tệp hiện tại.

</details>

## Checklist trước khi xuất bản

- [ ] TOML không có khóa/bảng lặp và các trường cấu hình được công cụ đích chấp nhận.
- [ ] `build-system.requires` khớp backend và chứa đủ phụ thuộc cần cho dựng cô lập.
- [ ] Tên, phiên bản, đường dẫn README và cấu hình tìm package khớp tệp thực tế, kể cả chữ hoa/thường.
- [ ] `requires-python`, mức ngôn ngữ của công cụ và các phiên bản Python được kiểm thử nhất quán.
- [ ] Phụ thuộc trực tiếp được phân vào dựng/chạy/phát triển đúng vai trò; extras cần thiết được chọn trong lệnh cài.
- [ ] Mỗi công cụ có nguồn cấu hình có hiệu lực rõ ràng, không giữ các giá trị mâu thuẫn ở nhiều tệp.
- [ ] Người phát triển và CI dùng cùng quy trình phụ thuộc; dữ liệu khóa được cập nhật và sử dụng nếu dự án có khóa.
- [ ] Sau khi đổi `project.scripts`, dự án đã được cài lại và tên lệnh gọi đúng callable với mã thoát mong đợi.
- [ ] Nhánh thiếu giá trị CLI và nhánh thiếu/rỗng cấu hình runtime được kiểm tra, không ghi bí mật vào lỗi/log.
- [ ] Wheel/source distribution chứa đủ package, tài nguyên cần thiết và không chứa `.env` hoặc dữ liệu bí mật.
- [ ] Wheel đã được thử cài trong môi trường sạch khác và chạy CLI từ ngoài thư mục kho mã.
- [ ] README ghi các lệnh cài/chạy/kiểm thử thực tế; `.env.example` chỉ có dữ liệu mẫu không nhạy cảm.

## Kết luận

`pyproject.toml` kết nối mô tả dự án, cách dựng gói và cấu hình công cụ theo những vùng có trách nhiệm rõ ràng. Nó làm cấu trúc dự án dễ hiểu hơn khi được dùng đúng phạm vi, không phải khi mọi giá trị đều bị dồn vào một tệp.

Để dự án có thể phát triển và phát hành đáng tin cậy, hãy phân biệt phụ thuộc dựng, chạy và phát triển; chọn nguồn chính cho từng loại cấu hình; tách bí mật runtime khỏi metadata; và kiểm chứng bằng môi trường sạch cùng artifact thực sự sẽ được phân phối.

## Tài liệu tham khảo

- [Python Packaging User Guide: Writing your pyproject.toml](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/)
  Tra cứu cách khai báo backend, metadata, phụ thuộc, extras và điểm vào trong một dự án Python.
- [PyPA: pyproject.toml specification](https://packaging.python.org/en/latest/specifications/pyproject-toml/)
  Đối chiếu ý nghĩa chuẩn của `[build-system]`, `[project]`, `[tool]` và ràng buộc giữa trường tĩnh với `dynamic`.
- [Setuptools: Configuring setuptools using pyproject.toml](https://setuptools.pypa.io/en/latest/userguide/pyproject_config.html)
  Tra cứu cấu hình backend Setuptools, khám phá package và các tùy chọn đóng gói liên quan.
- [pytest: Configuration](https://docs.pytest.org/en/stable/reference/customize.html)
  Kiểm tra tên bảng cấu hình pytest, cách tìm tệp cấu hình và các quy tắc ưu tiên cần lưu ý.
- [Ruff: Configuring Ruff](https://docs.astral.sh/ruff/configuration/)
  Tra cứu các bảng Ruff, lựa chọn tệp cấu hình và các tùy chọn như mức ngôn ngữ mục tiêu, độ dài dòng.
- [TOML v1.0.0](https://toml.io/en/v1.0.0)
  Đối chiếu cú pháp chuỗi, mảng, bảng và quy tắc không được định nghĩa trùng khóa/bảng.
