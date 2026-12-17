# Cố định phiên bản công cụ và đồng bộ cấu hình pyproject.toml giữa máy phát triển, pre-commit và CI

> **Trọng tâm bài học:** Thiết kế một bộ kiểm tra chất lượng Python dùng chung phiên bản, cấu hình và cách gọi giữa máy phát triển, pre-commit và CI. **Nguyên tắc cốt lõi:** Khi kết quả khác nhau, đối chiếu công cụ thực chạy, cấu hình thực nạp và tập tệp thực kiểm tra trước khi thay đổi quy tắc; ghim vài công cụ trực tiếp chưa phải khóa toàn bộ môi trường.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt phiên bản Python, phiên bản công cụ, quy tắc cấu hình và phạm vi tệp được kiểm tra.
- Đặt cấu hình Ruff và pytest vào đúng bảng trong `pyproject.toml`.
- Cố định phiên bản công cụ trực tiếp, tránh cài một phiên bản khác ở CI hoặc trong hook.
- Dùng pre-commit làm lớp phản hồi sớm và CI làm cổng kiểm tra độc lập.
- Đánh giá giới hạn của việc chỉ ghim phụ thuộc trực tiếp, rồi lựa chọn mức khóa môi trường phù hợp.
- Chẩn đoán một kết quả khác nhau bằng bằng chứng thay vì sửa quy tắc cho đến khi CI xanh.

### Mô hình tư duy

Một thay đổi của ứng dụng Python có thể vượt qua kiểm tra trên máy người viết nhưng thất bại khi tạo pull request, dù mã nguồn không đổi. Ví dụ, máy cá nhân dùng Ruff phiên bản mới hơn hook; trình soạn thảo định dạng dòng dài 88 ký tự trong khi CI dùng 100; hoặc hook chỉ kiểm tra tệp được commit còn CI quét cả kho mã.

Bài này thuộc chương **Chất lượng mã** của module **PYTHON_APPLICATION_DEVELOPMENT**. Trọng tâm là tạo một quy ước kiểm tra có thể giải thích và lặp lại khi xây dựng, kiểm thử, đóng gói và phát hành ứng dụng Python, từ công cụ dòng lệnh đến dịch vụ web. Cùng nguyên tắc áp dụng cho mã API, lớp truy cập cơ sở dữ liệu, tác vụ nền và điểm khởi động WSGI/ASGI. Tuy nhiên, ví dụ chỉ dùng một gói Python nhỏ do nhóm sở hữu, không kết nối dịch vụ, cơ sở dữ liệu hay máy chủ thật.

Có thể xem kết quả kiểm tra là hàm của nhiều đầu vào:

```text
kết quả = f(
    mã nguồn,
    phiên bản công cụ,
    cấu hình thực sự được nạp,
    tập tệp đầu vào,
    Python / hệ điều hành / phụ thuộc / biến môi trường
)
```

Đồng bộ không có nghĩa ba nơi phải chứa ba bản sao cấu hình giống nhau. Mục tiêu là ba nơi cùng đọc quy ước đã được quản lý phiên bản, dùng đúng công cụ và khác nhau về phạm vi chỉ khi có chủ đích.

## 1. Cần cố định những gì?

### Các lớp thường bị nhầm lẫn

| Lớp | Ví dụ trong bài | Vai trò |
| --- | --- | --- |
| Python chạy bộ công cụ | CPython 3.11.11 | Chạy pip, pytest và pre-commit |
| Python mà mã ứng dụng hướng tới | `>=3.11,<3.12`; Ruff `py311` | Khai báo phạm vi hỗ trợ và giới hạn cú pháp cần xét |
| Công cụ trực tiếp | Ruff 0.11.13, pytest 8.3.5 | Quyết định hành vi kiểm tra |
| Trình điều phối hook | pre-commit 4.2.0 | Chọn và gọi hook, không thay thế Ruff |
| Công cụ cài đặt / xây gói | pip 25.1.1; setuptools 80.9.0 | Cài môi trường và xây metadata của gói mẫu |
| Cấu hình | `line-length = 100` | Quy tắc nhóm đã chọn |
| Cách gọi | kiểm tra, không tự sửa | Quyết định liệu công cụ có viết lại mã |
| Phạm vi | `src/`, `tests/` | Xác định những tệp phải tuân thủ |

Đây là **bộ phiên bản cố định cho ví dụ**, không phải khẳng định chúng là mới nhất hay là bộ phiên bản đã được thẩm định bảo mật để triển khai hiện tại. Khi áp dụng vào dự án thật, chọn một bộ còn phù hợp với chính sách hỗ trợ và bảo mật, xác minh rồi nâng cấp đồng bộ. Có thể đối chiếu sự tồn tại của các bản phát hành tại [Python 3.11.11](https://www.python.org/downloads/release/python-31111/), [Ruff 0.11.13](https://pypi.org/project/ruff/0.11.13/), [pytest 8.3.5](https://pypi.org/project/pytest/8.3.5/), [pre-commit 4.2.0](https://pypi.org/project/pre-commit/4.2.0/), [pip 25.1.1](https://pypi.org/project/pip/25.1.1/) và [setuptools 80.9.0](https://pypi.org/project/setuptools/80.9.0/).

Cần phân biệt:

- `ruff==0.11.13` chọn đúng một phiên bản gói.
- `ruff>=0.11.13` cho phép các phiên bản mới hơn, không cố định kết quả.
- `required-version = "==0.11.13"` là hàng rào khi chạy Ruff; nó không cài Ruff.
- `minimum_pre_commit_version: "4.2.0"` chỉ đặt mức tối thiểu; nó không đảm bảo runner đúng 4.2.0.
- `requires-python` không tự tải hay chuyển Python; còn `target-version` của Ruff cũng không đổi interpreter đang chạy.

Trong bài, giới hạn ứng dụng ở nhánh 3.11 chỉ để thu hẹp biến số của fixture. Một thư viện hỗ trợ nhiều phiên bản cần khai báo đúng phạm vi thực tế và có ma trận kiểm thử; không được suy ra hỗ trợ nhiều Python chỉ từ việc lint thành công.

### Tái lập có nhiều mức

| Mức | Đã kiểm soát | Chưa đảm bảo |
| --- | --- | --- |
| Cùng cấu hình | Cùng quy tắc và kiểu định dạng | Công cụ mới có thể đổi hành vi |
| Ghim công cụ trực tiếp | Cùng phiên bản Ruff, pytest, pre-commit | Phụ thuộc bắc cầu vẫn có thể thay đổi |
| Khóa toàn bộ đồ thị phụ thuộc | Cả phụ thuộc trực tiếp và gián tiếp đã phân giải | Hệ điều hành, kiến trúc và nguồn artifact |
| Kiểm soát môi trường và artifact | Thêm interpreter, runner/image, hash, nguồn gói | Không tự chứng minh mã đúng nghiệp vụ hoặc an toàn |

Ví dụ bên dưới đạt mức ghim công cụ trực tiếp và cấu hình thống nhất. Nó **không được gọi là môi trường khóa hoàn toàn**. pip cũng phân biệt việc ghim một gói với việc ghim toàn bộ phụ thuộc trong hướng dẫn [Repeatable Installs tại tag 25.1.1](https://github.com/pypa/pip/blob/25.1.1/docs/html/topics/repeatable-installs.md).

## 2. Một nguồn quy tắc, các lớp gọi mỏng

Chọn cách tổ chức sau:

```mermaid
flowchart TD
    P["pyproject.toml trong kho mã"] --> V["Extra quality: phiên bản công cụ"]
    P --> R["Quy tắc Ruff và cấu hình pytest"]
    P --> B["Metadata và backend xây gói"]
    V --> D["Máy phát triển cài extra vào venv"]
    V --> C["CI tạo venv sạch và cài cùng extra"]
    D --> H["pre-commit gọi Ruff từ môi trường dự án"]
    C --> H
    R --> H
    R --> T["pytest đọc pyproject.toml"]
    D --> T
    C --> T
    H --> G["Cổng chất lượng: lint, format và test"]
    T --> G
```

Không đưa mọi cấu hình vào `pyproject.toml` bằng mọi giá:

- `[build-system]` dành cho hệ thống xây gói.
- `[project]` và `[project.optional-dependencies]` chứa metadata và phụ thuộc.
- `[tool.ruff]`, `[tool.pytest.ini_options]` là cấu hình riêng mà từng công cụ hiểu.
- pre-commit vẫn đọc `.pre-commit-config.yaml`.
- GitHub Actions vẫn đọc workflow trong `.github/workflows/`.

Cấu trúc bảng của `pyproject.toml` được mô tả trong [đặc tả PyPA](https://packaging.python.org/en/latest/specifications/pyproject-toml/). Riêng pytest 8.3.5 dùng bảng `[tool.pytest.ini_options]`, không phải bảng tự đặt `[tool.pytest]`; xem [tài liệu tại tag 8.3.5](https://github.com/pytest-dev/pytest/blob/8.3.5/doc/en/reference/customize.rst).

### Fixture học tập

Giả sử nhóm đã có kho Git riêng, chỉ chứa dữ liệu mẫu và các tệp sau:

```text
quality-demo/
├── pyproject.toml
├── .pre-commit-config.yaml
├── .github/
│   └── workflows/
│       └── quality.yml
├── src/
│   └── quality_demo/
│       ├── __init__.py
│       └── labels.py
└── tests/
    └── test_labels.py
```

`src/quality_demo/__init__.py` là tệp rỗng. Hai tệp Python hoàn chỉnh và ba ca dữ liệu được trình bày ở mục **9. Sản phẩm mẫu**; các mục 3–6 cung cấp toàn bộ cấu hình và cách gọi tương ứng. Hàm chỉ chuẩn hóa khoảng trắng và chữ hoa/thường, không cam kết tạo URL slug đầy đủ cho mọi ngôn ngữ; không cần dữ liệu khách hàng, tài khoản, mạng hay máy chủ để kiểm tra.

Các lệnh trong bài là hướng dẫn cho người học trên fixture của mình, **không phải nhật ký đã thực thi**. Bước cài gói cần tải mã từ nguồn gói; cài hook sẽ thay đổi cấu hình Git cục bộ của fixture. Không thực hiện các bước này trên kho lạ hoặc môi trường sản xuất.

## 3. Viết pyproject.toml đủ rõ để không dựa vào mặc định

Nội dung đầy đủ cho fixture:

```toml
[build-system]
requires = ["setuptools==80.9.0"]
build-backend = "setuptools.build_meta"

[project]
name = "quality-demo"
version = "0.1.0"
description = "Owned fixture for a Python quality toolchain"
requires-python = ">=3.11,<3.12"
dependencies = []

[project.optional-dependencies]
quality = [
    "pre-commit==4.2.0",
    "pytest==8.3.5",
    "ruff==0.11.13",
]

[tool.setuptools.packages.find]
where = ["src"]

[tool.ruff]
required-version = "==0.11.13"
target-version = "py311"
line-length = 100
src = ["src"]
force-exclude = true
extend-exclude = ["generated"]
preview = false

[tool.ruff.lint]
select = ["E4", "E7", "E9", "F", "I", "UP"]

[tool.ruff.format]
quote-style = "double"
indent-style = "space"
line-ending = "lf"

[tool.pytest.ini_options]
minversion = "8.3.5"
testpaths = ["tests"]
addopts = "-q --strict-config --strict-markers"
```

`quality` là tên extra của fixture, được cài bằng `".[quality]"`. Nó không phải tên đặc biệt mà pip tự biết. Nhờ tách extra, công cụ chất lượng không nằm trong `dependencies` chạy ứng dụng.

Các quyết định đáng chú ý:

1. **Ghim hai điểm có mục đích.** Pin trong extra chọn gói khi cài. `required-version` phát hiện nếu người dùng vô tình gọi Ruff khác phiên bản. Khi nâng cấp Ruff phải cập nhật cả hai. Khả năng này có trong [khai báo cấu hình Ruff 0.11.13](https://github.com/astral-sh/ruff/blob/0.11.13/crates/ruff_workspace/src/options.rs).
2. **Đặt rõ mục tiêu Python.** Công cụ không nên tự chọn mục tiêu theo interpreter tình cờ có trong máy.
3. **Chọn tập luật tường minh.** `F` liên quan Pyflakes, `I` liên quan sắp xếp import, `UP` liên quan hiện đại hóa mã. Không dùng `ALL` để tránh vô tình nhận thêm luật khi nâng cấp. Ý nghĩa và cơ chế chọn luật được trình bày trong [Ruff linter 0.11.13](https://github.com/astral-sh/ruff/blob/0.11.13/docs/linter.md).
4. **Một formatter chính.** Ruff định dạng mã; không đồng thời bật Black với thiết lập khác cho cùng tệp.
5. **Không đánh đồng định dạng với độ đúng.** Formatter không thay thế lint, lint không thay thế test. Một hàm trả kết quả sai vẫn có thể được định dạng đẹp.
6. **Không quét mã sinh tự động ngoài chủ đích.** `generated` là ví dụ chính sách loại trừ, không phải nơi để chuyển mã lỗi vào né kiểm tra.

`line-length = 100` là mục tiêu định dạng, không phải lời hứa mọi dòng dài tối đa 100 ký tự. Formatter chỉ cố gắng ngắt dòng khi phù hợp; tập luật trên cũng chưa chọn `E501` để kiểm tra dòng dài. Nếu dự án cần luật đó, phải quyết định riêng cách xử lý các dòng formatter không thể ngắt, theo [giới hạn của formatter Ruff 0.11.13](https://github.com/astral-sh/ruff/blob/0.11.13/docs/formatter.md).

Ở Ruff, việc truyền tên tệp trực tiếp có thể làm khác cách áp dụng loại trừ so với quét thư mục. `force-exclude = true` giữ loại trừ có hiệu lực cả trong trường hợp đó. `src` phục vụ nhận diện nguồn mã/import; nó **không** giới hạn danh sách tệp chỉ còn thư mục `src/`. Hai hành vi này cần được hiểu trước khi gắn Ruff vào hook. Xem [cấu hình Ruff theo phiên bản 0.11.13](https://github.com/astral-sh/ruff/blob/0.11.13/docs/configuration.md) và [các tùy chọn tương ứng](https://github.com/astral-sh/ruff/blob/0.11.13/crates/ruff_workspace/src/options.rs).

`minversion` của pytest cũng chỉ là ngưỡng tối thiểu. Pin `pytest==8.3.5` trong extra mới quyết định gói được cài. Ngoài ra, pin setuptools trong `build-system.requires` không đồng nghĩa mọi phụ thuộc build đã có lockfile.

## 4. Máy phát triển: chọn đúng interpreter trước khi kiểm tra

Trước hết phải có CPython **3.11.11** trong môi trường học tập. Lệnh `python3.11` chỉ biểu thị nhánh phiên bản, vì vậy phải đọc kết quả `--version`; không suy ra bản vá từ tên lệnh.

Theo [trang phát hành Python 3.11.11](https://www.python.org/downloads/release/python-31111/), bản này chỉ có mã nguồn phát hành chính thức, không có bộ cài nhị phân chính thức mới. Bài giả định interpreter đã được chuẩn bị bằng quy trình tin cậy của môi trường học tập; lệnh Launcher trên Windows bên dưới không tự cung cấp bản vá còn thiếu.

Ví dụ trên POSIX, tại thư mục gốc fixture:

```sh
python3.11 --version
python3.11 -m venv .venv
. .venv/bin/activate

python --version
python -m pip install "pip==25.1.1"
python -m pip install -e ".[quality]"
python -m pip check
```

Nếu kết quả đầu tiên không phải 3.11.11 thì chọn lại interpreter đã chuẩn bị, thay vì tiếp tục rồi so sánh kết quả của hai môi trường khác nhau.

Trên Windows PowerShell, khi Python Launcher đã có đúng Python được chọn:

```powershell
py -3.11 --version
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python --version
python -m pip install "pip==25.1.1"
python -m pip install -e ".[quality]"
python -m pip check
```

Không cần nới chính sách bảo mật toàn máy chỉ để chạy ví dụ. Nếu môi trường không cho phép kích hoạt bằng script, có thể gọi interpreter trong `.venv` trực tiếp để kiểm tra; riêng các hook `language: system` ở phần sau vẫn yêu cầu `python` trên PATH trỏ đúng môi trường. Khi chưa bảo đảm được điều đó, chưa coi kết quả hook là tương đương.

Thu thập bằng chứng phiên bản:

```sh
python --version
python -m pip --version
python -m ruff --version
python -m pre_commit --version
python -m pytest --version
```

Các giá trị cần đối chiếu là Python 3.11.11, pip 25.1.1, Ruff 0.11.13, pre-commit 4.2.0 và pytest 8.3.5. Đường dẫn và bố cục dòng hiển thị có thể khác theo hệ điều hành.

Gọi module qua `python -m` giúp gắn pip/công cụ với interpreter đang chọn, thay vì tình cờ gọi một executable toàn cục cùng tên. Tuy nhiên, nó không tự chọn đúng interpreter nếu chính `python` đang sai.

Các lệnh kiểm tra trực tiếp, đều chạy từ thư mục gốc:

```sh
python -m ruff check --config pyproject.toml --no-fix src tests
python -m ruff format --config pyproject.toml --check src tests
python -m pytest -c pyproject.toml
```

`--config pyproject.toml` và `-c pyproject.toml` nêu rõ tệp cấu hình. Không bổ sung `--line-length`, `--select` hoặc `--ignore` riêng ở máy cá nhân. Các cờ CLI có thể ghi đè quy tắc trong tệp, khiến cùng đọc một tệp nhưng vẫn cho kết quả khác.

## 5. pre-commit: dùng cùng công cụ, hiểu rõ môi trường hook

### Phương án chính: hook cục bộ dùng môi trường của dự án

Nội dung `.pre-commit-config.yaml`:

```yaml
minimum_pre_commit_version: "4.2.0"

repos:
  - repo: local
    hooks:
      - id: quality-ruff-check
        name: Ruff lint from project environment
        language: system
        entry: python -m ruff check --config pyproject.toml --no-fix
        files: ^(src|tests)/.*\.pyi?$

      - id: quality-ruff-format
        name: Ruff format check from project environment
        language: system
        entry: python -m ruff format --config pyproject.toml --check
        files: ^(src|tests)/.*\.pyi?$
```

Với pre-commit **4.2.0**, `language: system` không tạo virtualenv cho hook; do đó phải chuẩn bị môi trường dự án trước. Đây là cách cố ý giữ phiên bản Ruff ở extra `quality`, thay vì cài thêm Ruff bên trong môi trường hook. Có thể kiểm tra hành vi theo [mã nguồn system tại tag v4.2.0](https://github.com/pre-commit/pre-commit/blob/v4.2.0/pre_commit/languages/system.py).

Không gắn `language_version` hay `additional_dependencies` vào hai hook này để mong pre-commit cài Python/Ruff hộ: loại hook không quản lý môi trường không hỗ trợ cách đó. Tham khảo [logic kiểm tra môi trường của pre-commit v4.2.0](https://github.com/pre-commit/pre-commit/blob/v4.2.0/pre_commit/repository.py).

Lợi ích là giảm một nơi lặp pin. Đổi lại, terminal và Git client cần có PATH đúng. GUI Git chạy ngoài môi trường đã kích hoạt có thể không tìm được Ruff, hoặc gọi Python khác; đó là giới hạn thiết kế của phương án này, không phải lý do để bỏ kiểm tra.

Với kho Git mẫu đã được chuẩn bị, đọc cấu hình trước rồi mới cài hook:

```sh
python -m pre_commit validate-config
python -m pre_commit install
python -m pre_commit run --all-files --show-diff-on-failure
```

`install` cài hook Git cục bộ. `run --all-files` chạy trên các tệp được Git theo dõi phù hợp bộ lọc; nó không tự thêm tệp chưa được theo dõi vào Git. Khi commit bình thường, phạm vi là tệp được đưa vào commit. Cách gọi và các bộ lọc được mô tả ở [tài liệu pre-commit](https://pre-commit.com/).

Hook nhận tên tệp nên không thêm `src tests` vào `entry`: nếu làm vậy, mọi commit có thể vô tình quét cả hai thư mục ngoài danh sách được truyền. Regex ở đây chủ đích chỉ nhận `.py` và `.pyi` bên dưới `src/` hoặc `tests/`.

Khi chỉ sửa `pyproject.toml`, hai hook có thể được bỏ qua vì không có tệp Python phù hợp trong commit. Vì thế, sau thay đổi cấu hình phải chủ động chạy `--all-files`. CI cũng chạy chế độ này, không chỉ kiểm tra các tệp thay đổi.

### Phương án thay thế: hook Python có môi trường riêng

Nếu nhóm cần hook tự cài Ruff và không phụ thuộc môi trường ứng dụng, có thể **thay** khối `repos` ở trên bằng:

```yaml
minimum_pre_commit_version: "4.2.0"

repos:
  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.11.13
    hooks:
      - id: ruff-check
        language_version: python3.11
        files: ^(src|tests)/.*\.pyi?$
        args: [--config, pyproject.toml, --no-fix]

      - id: ruff-format
        language_version: python3.11
        files: ^(src|tests)/.*\.pyi?$
        args: [--config, pyproject.toml, --check]
```

Đây là lựa chọn thay thế, không phải cài đồng thời hai bộ hook. Các ID `ruff-check`, `ruff-format` và ngôn ngữ hook được đối chiếu với [manifest ruff-pre-commit v0.11.13](https://github.com/astral-sh/ruff-pre-commit/blob/v0.11.13/.pre-commit-hooks.yaml).

Trong lựa chọn này, `rev` xác định bản hook, độc lập với pre-commit runner và Ruff trong extra. Cần giữ `rev` cùng phiên bản Ruff của dự án. `language_version: python3.11` không cố định bản vá Python. Muốn tái lập interpreter chặt hơn phải cung cấp đúng interpreter ở từng môi trường.

Tag giúp đọc phiên bản nhưng không mạnh bằng tham chiếu commit bất biến. Với yêu cầu chuỗi cung ứng chặt, xác minh commit của repo chính thức rồi ghim SHA; vẫn ghi chú phiên bản tương ứng để người nâng cấp đối chiếu. Không sử dụng nhánh `main`, `HEAD` hoặc tự chạy cập nhật hook ở mỗi lượt CI.

Phần CI tiếp theo dùng **phương án chính**, tức hook cục bộ dùng môi trường dự án.

## 6. CI: cài từ cùng khai báo, chỉ kiểm tra và trả kết quả

Ví dụ GitHub Actions trong `.github/workflows/quality.yml` của fixture:

```yaml
name: quality

on:
  push:
  pull_request:

permissions:
  contents: read

jobs:
  quality:
    runs-on: ubuntu-24.04
    timeout-minutes: 10
    steps:
      - name: Check out fixture
        uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683 # v4.2.2
        with:
          persist-credentials: false

      - name: Select Python
        uses: actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065 # v5.6.0
        with:
          python-version: "3.11.11"

      - name: Install and check
        shell: bash
        run: |
          python -m venv .venv
          . .venv/bin/activate

          python -m pip install "pip==25.1.1"
          python -m pip install -e ".[quality]"
          python -m pip check

          python --version
          python -m pip --version
          python -m ruff --version
          python -m pre_commit --version
          python -m pytest --version

          python -m pre_commit validate-config
          python -m pre_commit run --all-files --show-diff-on-failure
          python -m pytest -c pyproject.toml
```

Các SHA được đối chiếu với bản phát hành chính thức [checkout v4.2.2](https://github.com/actions/checkout/releases/tag/v4.2.2) và [setup-python v5.6.0](https://github.com/actions/setup-python/releases/tag/v5.6.0). Chúng là mốc của ví dụ, không phải chỉ dẫn giữ phiên bản cũ mãi. GitHub mô tả rủi ro tag có thể bị di chuyển và cách dùng SHA đầy đủ trong [hướng dẫn bảo vệ workflow](https://docs.github.com/en/actions/reference/security/secure-use).

Các điểm nối với máy phát triển:

- Cùng cài `".[quality]"`, không có lệnh `pip install ruff` riêng lấy phiên bản tùy thời điểm.
- Cùng kích hoạt `.venv`; hai hook `language: system` tìm `python` trong môi trường này.
- Cùng dùng pre-commit để gọi lint và formatter với cờ kiểm tra, không tự sửa.
- Cùng chạy pytest với `-c pyproject.toml`.
- Ghi phiên bản trước khi kiểm tra, giúp chẩn đoán một lần chạy thất bại.
- Không cần `pre_commit install` trong CI vì workflow chủ động gọi `run`.

Tạo và kích hoạt virtualenv nằm trong **cùng bước shell** với các lệnh sau nó. Nếu tách thành nhiều bước, việc kích hoạt ở bước trước không tự duy trì cho bước sau; cần cấu hình lại PATH hoặc gọi interpreter đúng ở mỗi bước.

`setup-python` nên được cung cấp phiên bản rõ ràng thay vì dựa vào Python có sẵn trên runner; xem [README v5.6.0](https://github.com/actions/setup-python/blob/v5.6.0/README.md). Tên `ubuntu-24.04` chọn dòng runner, không khóa toàn bộ image ở một bản dựng bất biến. Bài không tuyên bố môi trường hệ điều hành hoàn toàn tái lập.

Workflow chỉ kiểm tra fixture, không phát hành gói, triển khai dịch vụ, gọi API thật hay kết nối cơ sở dữ liệu. Các cổng kiểm tra trước phát hành có thể mở rộng về sau, nhưng cần môi trường kiểm thử và quyền phù hợp riêng.

### Vì sao không tự sửa trong CI?

`ruff format --check` không viết lại mã và báo thất bại khi có tệp cần định dạng, theo [tài liệu formatter 0.11.13](https://github.com/astral-sh/ruff/blob/0.11.13/docs/formatter.md). Nếu CI tự sửa rồi vẫn báo xanh, người xem không còn biết bản commit đã nộp hay bản đã bị sửa mới là đầu vào đạt kiểm tra.

Người phát triển có thể chủ động sửa trên nhánh riêng:

```sh
python -m ruff check --config pyproject.toml --fix src tests
python -m ruff format --config pyproject.toml src tests
```

Sau đó xem diff, rà soát ý nghĩa thay đổi rồi chạy lại các lệnh kiểm tra. Không bật `--unsafe-fixes` đại trà. Việc lint có cơ chế sửa không loại bỏ trách nhiệm đọc thay đổi và chạy test.

Không dùng `--exit-zero`, `|| true` hay `continue-on-error` để biến lỗi chất lượng thành thành công. Hook ở máy cá nhân cũng có thể bị bỏ qua; vì thế trạng thái CI cần được đưa vào điều kiện hợp nhất theo chính sách kho mã, không coi việc cài hook là đủ.

## 7. Từ ghim trực tiếp đến khóa môi trường thật

Pin ba công cụ trong extra chưa cố định các gói mà pre-commit hoặc pytest phụ thuộc vào. Cài lại vào ngày khác có thể phân giải các bản phụ thuộc gián tiếp khác dù ba pin chính không đổi.

Khi cần mức tái lập cao hơn, nhóm cần một quy trình khóa riêng:

1. Chốt các môi trường cần hỗ trợ, chẳng hạn Python 3.11 trên Linux và Windows, thay vì coi một kết quả phân giải đúng cho mọi nền tảng.
2. Phân giải trên môi trường sạch bằng công cụ đã chọn và cố định phiên bản của chính công cụ tạo lock.
3. Ghi lại phụ thuộc bắc cầu, điều kiện nền tảng và nguồn artifact cần thiết.
4. Commit lock hoặc tập requirements đã kiểm duyệt cùng thay đổi `pyproject.toml`.
5. Cho local và CI cài từ cùng đầu vào khóa; không tái phân giải tùy ý mỗi lần chạy.
6. Kiểm tra độ đồng bộ giữa khai báo ý định trong `pyproject.toml` và kết quả khóa khi sửa phụ thuộc.
7. Nếu dùng hash, xác minh đủ artifact và phụ thuộc, không thêm hash giả cho đủ định dạng.

Ví dụ, nếu chọn requirements cố định đầy đủ thì cần phân biệt:

- **requirements đầu vào:** mô tả các phụ thuộc nhóm muốn dùng.
- **requirements đã phân giải:** ghi phiên bản cụ thể cho cả đồ thị theo phạm vi môi trường.
- **constraints:** ràng buộc phiên bản khi phân giải, không tự cài mọi gói được liệt kê.

Không gọi một tệp chỉ có `ruff==0.11.13` là lock đầy đủ. `pip freeze` có thể giúp ghi lại môi trường đã cài nhưng cần kiểm duyệt nguồn môi trường, mục editable và phạm vi nền tảng; ảnh chụp một môi trường bẩn không phải đầu vào chuẩn chỉ vì mọi dòng đều có phiên bản.

pip trình bày việc ghim toàn bộ phụ thuộc trong [Repeatable Installs 25.1.1](https://github.com/pypa/pip/blob/25.1.1/docs/html/topics/repeatable-installs.md) và yêu cầu đầy đủ khi dùng hash trong [Secure Installs 25.1.1](https://github.com/pypa/pip/blob/25.1.1/docs/html/topics/secure-installs.md). Hash giúp xác định artifact được chấp nhận, không chứng minh tác giả hay nội dung gói đáng tin.

Không trộn ví dụ cơ bản này với một file lock chưa tồn tại bằng cách thêm ngay `--no-deps`: khi chưa cài đủ phụ thuộc gián tiếp, công cụ có thể không chạy được. Khóa môi trường và kiểm tra bảo mật bổ sung cho ghim phiên bản, không phải tên gọi khác của nhau.

### Cache không phải nguồn sự thật

Có thể thêm cache để giảm thời gian tải, nhưng trước hết phải có lần chạy sạch đúng. Khi thêm cache, khóa cache cần phản ánh hệ điều hành, Python và tệp quyết định phụ thuộc; cache của hook từ xa còn liên quan cấu hình hook.

Không lấy cache cũ làm bằng chứng phiên bản đã đúng và không bỏ bước cài đặt chỉ vì cache hit. CI của fixture cố ý chưa bật cache để làm rõ luồng dữ liệu. Cache có thể xóa và tạo lại; khai báo trong kho mã mới là điều cần duy trì.

## Lỗi thường gặp và cách sửa

Điều tra theo thứ tự từ môi trường đến cấu hình rồi phạm vi. Bảng sau tách biểu hiện, nguyên nhân/hệ quả và hành động sửa để tránh chữa bằng cách tắt cổng kiểm tra.

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cần kiểm tra trước | Cách sửa cụ thể |
| --- | --- | --- | --- |
| Lint thủ công qua, hook lỗi | Hook system gọi Python từ PATH khác hoặc hook isolated cài Ruff khác, nên kết quả không còn cùng đầu vào | `python`, Ruff thực tế trong hook; local hay isolated hook | Kích hoạt đúng `.venv` trước khi gọi hook system; nếu dùng isolated hook thì đồng bộ `rev`, không tắt luật |
| Hook qua, CI lỗi ở tệp khác | Commit chỉ xét tệp staged, CI xét toàn bộ tệp tracked nên gặp lỗi cũ chưa sửa | Tệp staged so với toàn bộ tệp tracked | Chạy `python -m pre_commit run --all-files`; sửa lỗi tồn tại trước khi nghiệm thu |
| Chạy trực tiếp thấy lỗi ở tệp mới, hook không thấy | Tệp chưa tracked hoặc không khớp regex bị bỏ khỏi phạm vi hook, tạo cảm giác xanh giả | Tệp chưa được Git theo dõi hoặc không khớp regex | Kiểm tra danh sách tệp; đưa tệp fixture cần kiểm tra vào Git theo quy trình của nhóm và sửa bộ lọc nếu phạm vi đã đổi |
| Chỉ CI định dạng khác | Editor hoặc CLI dùng quy tắc khác nên đọc cùng tệp cấu hình vẫn chưa đủ | Phiên bản Ruff, CLI override, xuống dòng, config editor | Giữ một formatter, bỏ override như `--line-length 88` trái với giá trị 100 và đọc cùng cấu hình |
| Ruff từ chối phiên bản | Pin cài đặt khác `required-version`; hàng rào đang phát hiện môi trường lệch chứ không phải lỗi cú pháp mã | Pin cài đặt khác `required-version` | Sửa cặp pin cùng lúc, cài lại môi trường phù hợp; không xóa `required-version` để né lỗi |
| Đổi cấu hình nhưng hook bị skip | Commit chỉ có TOML không khớp bộ lọc Python nên chưa đánh giá ảnh hưởng lên mã | Commit không có tệp Python phù hợp | Chạy chế độ toàn bộ tệp sau thay đổi cấu hình; CI giữ `--all-files` |
| pytest thu thập khác | Chọn config, plugin hoặc thư mục khác có thể làm số test thay đổi mà mã chưa đổi | Config được chọn, thư mục làm việc, plugin và biến môi trường | Gọi `python -m pytest -c pyproject.toml` tại gốc fixture, đối chiếu phiên bản/phụ thuộc và các biến liên quan |
| `ModuleNotFoundError: quality_demo` | Bố cục `src` chưa được cài vào interpreter chạy test; đổi `rootdir` không tự cài gói | Đã cài editable trong đúng `.venv` chưa | Cài `python -m pip install -e ".[quality]"` vào interpreter đang dùng, không vá test bằng đường dẫn tuyệt đối của máy cá nhân |
| Mã nằm trong `generated` không được kiểm tra | `extend-exclude` kết hợp `force-exclude` loại cả tên tệp truyền trực tiếp; chuyển mã viết tay vào đó sẽ né kiểm tra | Chính sách loại trừ và `force-exclude` | Phân biệt mã sinh thật với mã phải kiểm soát; chuyển mã viết tay về phạm vi được kiểm tra hoặc sửa chính sách loại trừ có review |

Với trình soạn thảo, chọn đúng interpreter của dự án, đúng Ruff executable và tắt các cờ/thiết lập định dạng riêng trái với kho mã. Cấu hình editor không nên trở thành nguồn quy tắc bí mật. Nếu chỉ editor khác còn CLI, hook và CI giống nhau, hãy điều tra editor trước.

Để xác định cấu hình/tệp của Ruff trên fixture, có thể tham khảo các lệnh chẩn đoán của đúng phiên bản:

```sh
python -m ruff check --config pyproject.toml --show-settings src/quality_demo/labels.py
python -m ruff check --config pyproject.toml --show-files src tests
```

Không đăng công khai toàn bộ biến môi trường để chẩn đoán. Chỉ thu thập biến có liên quan đến công cụ, loại bỏ bí mật. Đối với ứng dụng web hoặc worker thật, test không được tự rơi về URL cơ sở dữ liệu sản xuất chỉ vì máy CI thiếu cấu hình.

## 8. Quy trình nâng cấp có kiểm soát

Một pull request nâng Ruff nên gồm các phần tách bạch:

1. Chọn phiên bản đích từ nguồn chính thức và đọc thay đổi liên quan.
2. Sửa pin Ruff trong extra và `required-version` cùng lúc; nếu dùng hook từ xa thì sửa cả `rev`.
3. Cập nhật lock bằng cùng quy trình nhóm đã duyệt, nếu dự án có lock.
4. Tạo lại hoặc cập nhật môi trường kiểm tra từ đầu vào mới.
5. Chạy trên toàn bộ fixture; xem riêng thay đổi cấu hình, định dạng và nghiệp vụ.
6. Chỉ chấp nhận khi test và cổng CI đều đạt; giữ khả năng quay lại bộ khai báo trước.

Nâng pre-commit runner không tự nâng Ruff trong hook từ xa. Ngược lại, đổi `rev` của hook không tự nâng runner. Với cấu hình hook cục bộ trong bài, `pre-commit autoupdate` không thay pin Ruff trong extra; muốn nâng Ruff phải sửa nơi khai báo gói.

Không cập nhật công cụ ngầm trong mỗi lần CI chạy. Nếu quy tắc mới gây hàng trăm thay đổi định dạng, có thể tách phần thay đổi cơ học khỏi sửa chức năng để người review nhìn rõ tác động.

## 9. Sản phẩm mẫu: bàn giao fixture quality-demo đầu-cuối

### Bối cảnh, đầu vào và sản phẩm hoàn chỉnh

Một nhóm có hai người cùng sửa gói `quality-demo`: người thứ nhất dùng terminal, người thứ hai dùng Git client; pull request được kiểm tra trên GitHub Actions. Nhóm chỉ muốn chuẩn hóa nhãn nội bộ như `"CLI Python"` thành `"cli-python"`, đồng thời tránh tình trạng formatter của một máy khác CI. Đây là tình huống học tập giả định, không phải số liệu hoặc kết quả triển khai thực tế.

Đầu vào là kho Git thuộc quyền quản lý của nhóm, CPython 3.11.11 đã được chuẩn bị và ba cặp dữ liệu dưới đây. Sản phẩm bàn giao gồm **đủ sáu tệp** theo cây thư mục ở mục 2:

| Tệp | Nội dung hoàn chỉnh / vai trò |
| --- | --- |
| `pyproject.toml` | Toàn bộ khối TOML ở mục 3: extra ghim công cụ, quy tắc Ruff, cấu hình pytest, metadata và backend |
| `.pre-commit-config.yaml` | Toàn bộ cấu hình **phương án chính** ở mục 5, không trộn với phương án hook từ xa |
| `.github/workflows/quality.yml` | Toàn bộ workflow ở mục 6: môi trường sạch, cùng extra, hook và pytest |
| `src/quality_demo/__init__.py` | Tệp rỗng để xác định gói Python |
| `src/quality_demo/labels.py` | Hàm thuần hoàn chỉnh ở khối mã dưới |
| `tests/test_labels.py` | Bộ kiểm thử đầy đủ ba đầu vào, gồm trường hợp biên chuỗi rỗng |

Nội dung `src/quality_demo/labels.py`:

```python
def make_slug(text: str) -> str:
    return "-".join(text.casefold().split())
```

Nội dung `tests/test_labels.py`:

```python
import pytest

from quality_demo.labels import make_slug


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("CLI Python", "cli-python"),
        ("  ASGI   API  ", "asgi-api"),
        ("", ""),
    ],
)
def test_make_slug(text: str, expected: str) -> None:
    assert make_slug(text) == expected
```

Không có phần mã bị lược bỏ trong sáu tệp này. Các bước chuẩn bị môi trường ở mục 4 và cách gọi kiểm tra ở mục 5–6 là giao diện vận hành của sản phẩm, không cần thêm script điều phối hay dịch vụ ngoài. Trước khi dùng `--all-files`, cần xác nhận những tệp nguồn và test của fixture đã được Git theo dõi; một tệp mới chưa tracked không được hook tự thu nhận.

### Luồng nghiệm thu và nhánh ngoại lệ

1. **Chuẩn bị:** đối chiếu interpreter và các pin đã nêu; tạo môi trường của fixture theo mục 4. Nếu thiếu đúng interpreter hoặc cài gói thất bại thì dừng tại đó, chưa kết luận lint/test đạt.
2. **Đối chiếu tại máy:** kiểm tra cấu hình hook, gọi lint, format ở chế độ kiểm tra và pytest bằng các lệnh đã nêu. Khi điều kiện môi trường và phạm vi được đáp ứng, dữ liệu gốc có ba kết quả mong đợi đúng với ba test.
3. **Đối chiếu toàn kho:** lượt `pre_commit run --all-files` dùng cùng Ruff và cùng quy tắc; CI lặp lại bước cài và kiểm tra trên bản commit của fixture. Không cần cài Git hook trong CI, không có bước phát hành hoặc triển khai.

Các kết quả dưới đây là **dự đoán từ mã và cấu hình để nghiệm thu**, không phải log đã chạy:

| Đầu vào / biến thể độc lập | Đầu ra hoặc điểm dừng mong đợi | Bằng chứng cần đối chiếu |
| --- | --- | --- |
| Sáu tệp gốc, môi trường đúng pin, tệp đã tracked | Lint và format-check đạt; pytest có 3 ca đạt | Phiên bản thực tế, phạm vi tệp và mã thoát từng lệnh khi người học tự kiểm tra |
| `"  ASGI   API  "` | `"asgi-api"`, không giữ khoảng trắng đầu/cuối hoặc khoảng trắng lặp | Phần tử thứ hai của dữ liệu parametrized |
| Chuỗi rỗng `""` | `""`, không phát sinh dấu gạch nối | Phần tử thứ ba xác nhận hợp đồng biên |
| Chỉ thêm import `os` không dùng vào `labels.py` | Lint báo `F401`; formatter không thay thế cổng lint | Hook lint hoặc lint trực tiếp trên đúng tệp |
| Chỉ đổi thân hàm thành `return text.casefold()` | Hai ca đầu sai, ca rỗng vẫn đúng; lint/format có thể vẫn đạt | So sánh giá trị thực với ba giá trị mong đợi, không sửa test để hợp thức hóa lỗi |
| Vô tình gọi Ruff khác 0.11.13 | `required-version` từ chối chạy với cấu hình này | Đọc phiên bản thực, sửa môi trường rồi kiểm tra lại thay vì xóa hàng rào |

Nếu đầu vào thực tế có dấu câu, Unicode cần chuyển tự, hoặc giá trị không phải `str`, hợp đồng hiện tại chưa cam kết xử lý chúng thành URL slug. Nhóm cần thống nhất yêu cầu và thêm test trước khi mở rộng hàm; không suy rộng từ ba test sang mọi chuỗi đầu vào.

### Phân tích thiết kế

- **Tách quy tắc khỏi lớp gọi:** cấu hình đầy đủ ở `pyproject.toml`, hook và workflow chỉ điều phối; nhờ đó không duy trì ba bản `line-length` độc lập.
- **Chọn hook system có đánh đổi rõ:** Ruff được pin một nơi trong extra, nhưng Git client phải có PATH đúng. Nếu điều kiện này không đảm bảo, nhóm chọn hẳn phương án hook isolated và duy trì pin tương ứng, không ghép hai mô hình.
- **Tách ba loại cổng:** lint bắt import thừa, formatter bắt cách trình bày, pytest bắt sai lệch chuyển nhãn. Nhánh sai thân hàm cho thấy ba cổng không thể thay nhau.
- **Giữ kiểm tra không ghi lại mã:** người review biết chính bản commit nào được nghiệm thu; mọi sửa tự động có chủ đích diễn ra ở nhánh của người phát triển và được đọc diff.
- **Công bố giới hạn tái lập:** sáu tệp này ghim công cụ trực tiếp, chưa kèm lock của phụ thuộc bắc cầu hay image runner bất biến; đó là phạm vi bàn giao, không phải lỗi được che giấu bằng cache.

## Bài thực hành

Chỉ dùng fixture thuộc quyền quản lý của người học, không thêm triển khai hay kết nối ngoài. Có thể làm hoàn toàn bằng đọc cấu hình; các thao tác chạy kiểm tra chỉ thực hiện khi môi trường học tập đã được chuẩn bị. **Mỗi bài độc lập**, bắt đầu từ sáu tệp gốc, không cộng dồn thay đổi từ bài trước.

1. **Cơ bản, nhận diện pin:** người A cài `ruff>=0.11.13`, người B dùng extra cố định như bài; các giá trị khác giữ nguyên. Nộp bảng hai dòng mô tả tập phiên bản được phép và chỉ ra hàng rào của fixture có thể phát hiện chênh lệch. Giải thích vì sao người A không có cùng cam kết về phiên bản.
2. **Phân biệt các cổng:** chỉ thêm một `import os` không được dùng vào đầu `labels.py`, giữ cú pháp và định dạng hợp lệ. Nộp dự đoán cổng phát hiện, mã luật tương ứng, lý do formatter không đủ thay lint và một cách sửa không tắt luật.
3. **Biên của kiểm tra tĩnh:** chỉ đổi thân hàm thành `return text.casefold()`. Không chạy mã; nộp bảng ba dòng gồm đầu vào, giá trị trả về và đạt/sai so với test gốc. Kết luận lint và format có buộc phát hiện lỗi này không.
4. **Phạm vi khi đổi chính sách:** commit chỉ thay `line-length` từ 100 thành 90 trong `pyproject.toml`, tất cả tệp Python gốc đã tracked. Nộp giải thích vì sao hook có thể skip, lệnh cần gọi tại máy để xét lại mọi tệp và cách CI hiện tại bảo đảm xét cấu hình mới. Không mặc định đổi độ dài là chắc chắn có lỗi định dạng.
5. **Thiết kế nâng cấp đồng bộ:** nhóm chuyển sang hook từ xa, giữ `rev: v0.11.13` nhưng đã chọn một phiên bản Ruff đích khác sau review và cập nhật extra lẫn `required-version` theo bản đích đó. Không cần đoán số phiên bản mới; nộp danh sách vị trí lệch, các điểm phải cập nhật và thứ tự kiểm chứng trước khi chấp nhận pull request.
6. **Tổng hợp mức tái lập:** mọi công cụ trực tiếp được pin nhưng lần cài mới phân giải ra một phụ thuộc của pytest khác trước; nhóm cần hỗ trợ Linux và Windows. Nộp kết luận có mâu thuẫn với ví dụ không, kế hoạch bổ sung tầng khóa phụ thuộc theo nền tảng và mô tả điều gì vẫn chưa được khóa sau bước đó.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. Dòng A: `>=0.11.13` cho phép bản 0.11.13 và các phiên bản cao hơn thỏa điều kiện; dòng B: `==0.11.13` chỉ chọn bản đó. `required-version = "==0.11.13"` có thể làm Ruff dừng khi phiên bản không khớp; nó không tự cài lại gói. Sửa nguồn cài đặt thay vì xóa hàng rào, vì vấn đề nằm ở phiên bản thực chạy.
2. Luật `F401` thuộc nhóm `F` kiểm tra import không dùng. Hook lint và lượt lint trong CI dự kiến thất bại trên tệp được chọn; bỏ import thừa là cách sửa phù hợp nếu mã không cần nó. Định dạng mã không tự chứng minh import là cần thiết, nên không được bỏ bước lint.
3. Ca `"CLI Python"` trả `"cli python"`, sai với `"cli-python"`; ca `"  ASGI   API  "` trả `"  asgi   api  "`, sai với `"asgi-api"`; ca `""` trả `""`, đúng. Không có lý do để mặc định lint/formatter phải phát hiện sai lệch yêu cầu này: cú pháp và kiểu trình bày vẫn có thể hợp lệ. Cần khôi phục việc tách khoảng trắng và nối bằng dấu gạch nối, không đổi giá trị mong đợi của test.
4. Bộ lọc hook chỉ nhận tệp Python trong hai thư mục nên commit TOML có thể không kích hoạt hai hook. Tại gốc fixture, gọi `python -m pre_commit run --all-files --show-diff-on-failure`; `--all-files` ở CI cũng lấy toàn bộ tệp tracked phù hợp, dùng cấu hình mới. Với mã gốc ngắn, kiểm tra vẫn có thể đạt; mục đích là xét lại phạm vi đầy đủ, không phải tạo lỗi cho bằng được.
5. Môi trường riêng của hook vẫn cài Ruff theo bản hook cũ; khi đọc `required-version` mới, nó có thể từ chối chạy. Đồng bộ pin extra, `required-version` và `rev` của repo hook chính thức; cập nhật lock nếu có, chuẩn bị lại các môi trường rồi kiểm tra phiên bản, lint/format toàn fixture và test. Không nâng runner để mong tự sửa lỗi này, vì runner và phiên bản Ruff của hook là hai đầu vào độc lập.
6. Không mâu thuẫn: ví dụ chỉ ghim công cụ trực tiếp. Chọn và pin công cụ tạo lock, phân giải/kiểm duyệt cả đồ thị phụ thuộc với điều kiện Linux/Windows, lưu kết quả khóa và cho local/CI cài từ cùng đầu vào đó; bổ sung hash artifact nếu quy trình yêu cầu. Sau đó vẫn phải xét interpreter, kiến trúc, runner/image và nguồn artifact: khóa phụ thuộc không tự khóa toàn bộ hệ điều hành hoặc chứng minh an toàn.

</details>

## Câu hỏi tự kiểm tra

1. `requires-python`, Ruff `target-version` và kết quả `python --version` mô tả ba điều khác nhau như thế nào?
2. Vì sao cấu hình `src = ["src"]` của Ruff không đủ để kết luận chỉ có `src/` được lint?
3. Có thể chỉ khai báo `minimum_pre_commit_version: "4.2.0"` rồi bỏ pin runner trong extra mà vẫn cam kết runner đúng 4.2.0 không? Vì sao?
4. Khác biệt giữa `pre_commit install` và `pre_commit run --all-files` là gì, và vì sao CI chỉ cần lệnh thứ hai?
5. Điều gì xảy ra với kết luận tái lập nếu một nhóm coi cache hit là bằng chứng môi trường đã đúng rồi bỏ bước cài theo khai báo?
6. Hai người cùng đọc `pyproject.toml`, nhưng một người thêm `--line-length 88` vào lệnh Ruff. Họ còn chắc chắn dùng cùng quy tắc không, và cần kiểm tra bằng chứng nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `requires-python` khai báo phạm vi Python mà gói chấp nhận; `target-version` đặt mục tiêu phân tích/cú pháp cho Ruff; `python --version` cho biết interpreter thực đang chạy. Hai cấu hình đầu không tự cài hay chuyển interpreter, nên phải đối chiếu cả ba.
2. `src` giúp Ruff nhận diện mã nguồn/import, không phải bộ lọc đầu vào. Lệnh gọi, cơ chế tìm tệp, bộ lọc hook và chính sách exclude mới quyết định tập tệp; trong fixture, lệnh trực tiếp nêu `src tests` và hook có regex riêng.
3. Không. Giá trị tối thiểu cho phép runner mới hơn; pin `pre-commit==4.2.0` mới chọn phiên bản khi cài. Vẫn cần xem runner thực chạy thuộc interpreter nào, vì khai báo không tự thay môi trường cũ.
4. `install` đặt Git hook cục bộ để Git gọi về sau; `run --all-files` chủ động thực hiện kiểm tra trên các tệp tracked khớp bộ lọc. CI đã gọi kiểm tra trực tiếp nên không cần cài hook để chờ một commit khác.
5. Cache có thể cũ hoặc không khớp đầu vào nên không chứng minh pin và phụ thuộc đúng. Vẫn cài/đối chiếu theo nguồn khai báo, dùng khóa cache phản ánh môi trường và kiểm chứng được một lần chạy sạch; cache chỉ là tối ưu tải lại.
6. Không. Cờ CLI có thể ghi đè giá trị 100 trong tệp nên cùng đường dẫn cấu hình chưa đảm bảo cùng cấu hình hiệu lực. So sánh lệnh thực, phiên bản và đầu ra `--show-settings` trên cùng tệp; bỏ override ngoài quy ước thay vì thay TOML cho hợp một máy.

</details>

## Checklist trước khi xuất bản

- [ ] Có một `pyproject.toml` mô tả phiên bản công cụ và quy tắc đang dùng, dùng đúng các bảng mà phiên bản công cụ hỗ trợ.
- [ ] Đối chiếu các phiên bản thực tế với bộ pin, không chỉ nhìn tên tệp cấu hình hoặc ngưỡng tối thiểu.
- [ ] Xác nhận local, hook và CI gọi cùng bộ kiểm tra; mọi khác biệt phạm vi được ghi rõ.
- [ ] Chọn cấu hình hook đúng mô hình môi trường; không trộn hai phương án và đã kiểm tra PATH nếu dùng system hook.
- [ ] Xác nhận CI chỉ kiểm tra, không tự sửa rồi bỏ qua lỗi; không cấp quyền triển khai hay bí mật cho fixture.
- [ ] Có test cho hành vi đầu ra và biên chuỗi rỗng; không dùng lint/format thay cho test.
- [ ] Khi chưa có lock, mô tả đúng giới hạn ghim trực tiếp, không tuyên bố tái lập toàn bộ môi trường.
- [ ] Khi nâng cấp, cập nhật các điểm pin liên quan trong cùng quy trình có review và đối chiếu changelog chính thức.
- [ ] Kiểm tra tệp nguồn/test cần nghiệm thu đã tracked và khớp bộ lọc; sau sửa cấu hình đã có lượt kiểm tra toàn bộ.
- [ ] Rà soát workflow dùng tham chiếu Action đã xác minh, quyền tối thiểu và không có cờ che lỗi như `--exit-zero`.

## Ghi nhớ

Điểm cốt lõi không phải ghim càng nhiều con số càng tốt. Một bộ công cụ đáng tin phải trả lời được bốn câu: **đang chạy phiên bản nào, đọc quy tắc ở đâu, kiểm tra những tệp nào, và ai có quyền quyết định thay đổi bộ quy ước đó**.

## Tài liệu tham khảo

1. [PyPA — Đặc tả pyproject.toml](https://packaging.python.org/en/latest/specifications/pyproject-toml/).
   Tra cứu ranh giới giữa metadata dự án, build backend, phụ thuộc tùy chọn và cấu hình riêng dưới bảng `tool`.
2. [Ruff 0.11.13 — Configuration](https://github.com/astral-sh/ruff/blob/0.11.13/docs/configuration.md).
   Đối chiếu cách tìm cấu hình, chọn tệp, ưu tiên tham số CLI và các lệnh chẩn đoán của đúng phiên bản trong fixture.
3. [Ruff 0.11.13 — Options](https://github.com/astral-sh/ruff/blob/0.11.13/crates/ruff_workspace/src/options.rs).
   Tra cứu định nghĩa `required-version`, `force-exclude`, `src` và các tùy chọn liên quan khi cần xác minh hành vi theo tag.
4. [pre-commit — Tài liệu chính thức](https://pre-commit.com/).
   Tra cứu cấu trúc hook, bộ lọc tệp, ngưỡng phiên bản và sự khác nhau giữa `install`, `run`, `--all-files`; mã nguồn theo tag v4.2.0 được dẫn tại mục 5 để kiểm tra hành vi system hook.
5. [pytest 8.3.5 — Configuration](https://github.com/pytest-dev/pytest/blob/8.3.5/doc/en/reference/customize.rst).
   Tra cứu bảng `[tool.pytest.ini_options]`, lựa chọn config bằng `-c` và giới hạn của `rootdir` đối với import.
6. [pip 25.1.1 — Repeatable Installs](https://github.com/pypa/pip/blob/25.1.1/docs/html/topics/repeatable-installs.md).
   Phân biệt pin trực tiếp, pin phụ thuộc bắc cầu và kiểm tra artifact bằng hash; không nhầm cache với đầu vào khóa.
7. [GitHub Actions — Secure use reference](https://docs.github.com/en/actions/reference/security/secure-use).
   Tra cứu quyền tối thiểu và cách ghim Action bằng SHA đầy đủ; các SHA cụ thể của fixture được dẫn tới release chính thức ở mục 6.

