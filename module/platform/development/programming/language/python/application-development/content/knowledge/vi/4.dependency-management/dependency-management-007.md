# Tổ chức nhóm phụ thuộc và quy trình làm việc với Poetry, uv hoặc pip-tools

> **Trọng tâm bài học:** Tổ chức runtime, extras và nhóm công việc để mỗi môi trường chỉ cài tập phụ thuộc phục vụ đúng nhiệm vụ. **Nguyên tắc cốt lõi:** Chọn một công cụ quản lý, giữ khai báo nhất quán với kết quả khóa và kiểm chứng đúng hồ sơ đã đồng bộ trước khi phát hành.

## Mục tiêu học tập

- Phân loại phụ thuộc runtime, extra, nhóm công việc và yêu cầu xây dựng từ cách ứng dụng sử dụng từng gói.
- Thiết kế nhóm `test`, `lint`, `docs` cùng hợp đồng cài đặt cho phát triển, CI và triển khai.
- Viết khai báo và lệnh đồng bộ bằng một trong ba công cụ Poetry, uv hoặc pip-tools.
- Chẩn đoán lỗi chọn nhóm mặc định, nhầm constraints với requirements và lệch khai báo so với khóa.
- Kiểm chứng ứng dụng trong môi trường runtime đích và xem xét thay đổi khóa trước khi đưa vào Git.

Một ứng dụng Python thường cần nhiều hơn những thư viện được nhập trong mã nguồn. Dịch vụ web cần máy chủ ASGI hoặc WSGI; bộ kiểm thử cần trình chạy kiểm thử và thư viện giả lập HTTP; nhóm phát triển cần trình kiểm tra mã; quy trình phát hành có thể cần công cụ xây dựng tài liệu và gói phân phối. Nếu đưa tất cả vào một danh sách, môi trường triển khai sẽ khó kiểm soát. Nếu tách tùy tiện, môi trường kiểm thử lại có thể không đại diện cho ứng dụng thực tế.

Bài học này trình bày cách phân loại phụ thuộc, khai báo nhóm và duy trì quy trình cài đặt, cập nhật, kiểm thử, triển khai bằng **một trong ba lựa chọn**: Poetry, uv hoặc pip-tools. Ba công cụ có mô hình tương đương về mục tiêu nhưng khác nhau về tệp cấu hình, phạm vi khóa phiên bản và cách đồng bộ môi trường. Không nên chạy cả ba để cùng quản lý một môi trường ảo.

## 1. Phân biệt phụ thuộc chạy ứng dụng, nhóm công cụ và tính năng tùy chọn

### 1.1. Phụ thuộc chạy ứng dụng

Phụ thuộc chạy ứng dụng, hay runtime dependencies, là những gói cần có để thực hiện chức năng mà bản triển khai cam kết cung cấp. Chúng bao gồm cả thành phần không được nhập trực tiếp trong mã:

- Ứng dụng web dùng FastAPI cần `fastapi`; lệnh khởi động bằng Uvicorn cần `uvicorn`.
- Ứng dụng truy cập dữ liệu bằng SQLAlchemy cần `sqlalchemy` và trình điều khiển phù hợp với cơ sở dữ liệu được chọn.
- Tiến trình xử lý tác vụ nền cần thư viện hàng đợi nếu đó là thành phần của bản triển khai.
- Công cụ dòng lệnh cần thư viện xử lý tham số nếu mã của nó dựa vào thư viện ấy.

Không phân loại một gói là “chỉ dành cho phát triển” chỉ vì nó xuất hiện trong lệnh vận hành thay vì trong câu lệnh `import`. Ví dụ, loại Uvicorn khỏi môi trường production sẽ làm lệnh khởi động thất bại dù mô-đun ứng dụng vẫn nhập được.

### 1.2. Nhóm phụ thuộc phục vụ công việc

Nhóm phụ thuộc trả lời câu hỏi: **ai cần cài những công cụ nào để làm một công việc cụ thể?** Một cách phân chia thường hữu ích là:

| Nhóm | Mục đích | Ví dụ | Môi trường thường sử dụng |
|---|---|---|---|
| Runtime | Chạy chức năng ứng dụng | FastAPI, Uvicorn, SQLAlchemy | Phát triển, kiểm thử, triển khai |
| `test` | Thực thi kiểm thử | pytest, HTTPX dùng cho test client | Máy phát triển, CI kiểm thử |
| `lint` | Kiểm tra quy tắc và định dạng mã | Ruff | Máy phát triển, CI kiểm tra mã |
| `type` | Kiểm tra kiểu tĩnh nếu dự án có áp dụng | mypy, gói thông tin kiểu | Máy phát triển, CI kiểm tra kiểu |
| `docs` | Xây dựng tài liệu | MkDocs và plugin liên quan | Người viết tài liệu, CI tài liệu |
| `dev` | Tập hợp tiện dụng cho công việc hằng ngày | `test` và `lint` | Máy phát triển |

Tên nhóm không có ý nghĩa đặc biệt nếu công cụ chưa quy định điều đó. Đặt tên `production` không tự làm môi trường an toàn hơn; đặt tên `dev` cũng không bảo đảm nhóm ấy sẽ bị loại khỏi lệnh cài đặt mặc định. Phải kiểm tra lựa chọn mặc định và lệnh đồng bộ của công cụ đang dùng.

Một thư viện được phân loại theo **cách ứng dụng sử dụng nó**, không phải theo danh tiếng của thư viện. HTTPX chỉ thuộc nhóm `test` nếu ứng dụng không dùng nó khi chạy. Khi ứng dụng bắt đầu gọi API bên ngoài bằng HTTPX, HTTPX phải trở thành phụ thuộc runtime trực tiếp.

### 1.3. Extras không phải nhóm phát triển

Extras là các tính năng cài đặt tùy chọn của một gói Python, được công bố trong metadata của gói. Ví dụ:

```toml
[project.optional-dependencies]
postgres = ["psycopg[binary]>=3.2,<4"]
```

Người cài gói có thể yêu cầu tính năng `postgres` bằng cú pháp như `catalog-api[postgres]`. Phần `[binary]` trong `psycopg[binary]` lại là extra do chính gói Psycopg cung cấp, không phải nhóm `binary` của dự án hiện tại.

Ngược lại, nhóm `test`, `lint`, `docs` phục vụ quy trình làm việc của kho mã. Những nhóm này không mặc nhiên trở thành tính năng mà người dùng có thể yêu cầu khi cài wheel của ứng dụng.

Quy tắc chọn:

- Nếu một gói luôn cần để chạy bản ứng dụng tiêu chuẩn, đưa vào runtime.
- Nếu một gói cần cho tính năng tùy chọn được phân phối cùng ứng dụng, cân nhắc extra.
- Nếu một gói chỉ cần để kiểm thử, kiểm tra mã hoặc soạn tài liệu của kho mã, đưa vào nhóm công việc.
- Nếu mọi bản production đều dùng PostgreSQL, trình điều khiển PostgreSQL có thể thuộc runtime thông thường. Chỉ dùng extra khi thực sự có nhiều cấu hình cài đặt được hỗ trợ.

### 1.4. Phụ thuộc xây dựng là một lớp khác

Trình xây dựng wheel được khai báo trong `[build-system].requires`, không phải nhóm `test` hay `docs`. Khi dựng gói với cơ chế build isolation, frontend có thể tạo môi trường riêng để cài các yêu cầu xây dựng đó.

Không nên trông chờ một công cụ build tình cờ có trong môi trường phát triển. Đồng thời, khóa phụ thuộc runtime chưa đủ để tuyên bố mọi đầu vào của quá trình build đã được cố định. Phiên bản backend, Python, thư viện hệ thống và cách tải nguồn cũng ảnh hưởng đến khả năng tái lập artifact.

## 2. Mô hình ba lớp: khai báo, kết quả giải phụ thuộc và môi trường

Có thể nhìn quy trình dưới dạng:

```mermaid
flowchart TD
    A["Xác định runtime, extras và nhóm công việc"] --> B["Khai báo trong pyproject.toml hoặc tệp .in"]
    B --> C["Giải phiên bản và lưu kết quả khóa"]
    C --> D["Chọn Python, nền tảng, nhóm và extras"]
    D --> E["Đồng bộ môi trường sạch theo hồ sơ"]
    E --> F["Chạy test và smoke test runtime"]
    F --> G{"Kiểm chứng đạt?"}
    G -->|Có| H["Duyệt diff và phát hành đúng hồ sơ"]
    G -->|Không| B
```

Ba lớp này có trách nhiệm khác nhau:

1. **Khai báo nhu cầu**: dự án trực tiếp cần những gói nào, với giới hạn phiên bản nào.
2. **Kết quả giải phụ thuộc**: lựa chọn phiên bản cụ thể cho cả phụ thuộc trực tiếp lẫn gián tiếp, cùng thông tin mà định dạng khóa hỗ trợ.
3. **Môi trường**: những gói thực sự đang được cài trên một trình thông dịch và nền tảng cụ thể.

Một tệp khai báo đúng không chứng minh môi trường đang đúng. Một lockfile tồn tại cũng không chứng minh ứng dụng đã được kiểm thử với tập phiên bản trong đó. Vì vậy cần cả bước đồng bộ lẫn bước kiểm chứng.

| Công cụ | Khai báo chính | Kết quả cần lưu trong Git | Cách đưa môi trường về tập mong muốn |
|---|---|---|---|
| Poetry | `pyproject.toml` | `pyproject.toml`, `poetry.lock` | `poetry sync` với lựa chọn nhóm phù hợp |
| uv | `pyproject.toml` | `pyproject.toml`, `uv.lock` | `uv sync` với lựa chọn nhóm phù hợp |
| pip-tools | `pyproject.toml` và/hoặc `*.in` | Nguồn khai báo và các `*.txt` do `pip-compile` tạo | `pip-sync` với đầy đủ tệp của hồ sơ cài đặt |

`poetry.lock` và `uv.lock` không thể thay thế cho nhau. Tệp requirements được biên dịch bằng pip-tools cũng không phải một bản sao tương đương về cấu trúc của hai loại lockfile đó.

Trong dự án ứng dụng, thông thường nên lưu kết quả khóa phiên bản vào Git để các lần kiểm thử và phát hành có một đầu vào có thể xem xét. Không lưu `.venv`, cache tải gói hoặc thông tin xác thực kho gói vào Git.

## 3. Sản phẩm mẫu: catalog-api từ khai báo đến hồ sơ triển khai

Giả sử nhóm phát triển một API danh mục sản phẩm tên `catalog-api`, hỗ trợ Python từ 3.11 đến trước 3.14 và chọn Python 3.12 cho môi trường minh họa. Đây là phạm vi hỗ trợ do dự án ví dụ đặt ra, không phải khuyến nghị rằng mọi ứng dụng đều nên dùng đúng phạm vi ấy.

Đầu vào là một kho mã mới, Python 3.12 và một phiên bản uv đã được nhóm chấp nhận, hỗ trợ dependency groups. Chọn uv cho sản phẩm mẫu này; các mục Poetry và pip-tools phía sau là phương án thay thế. Đầu ra cần có là gói ứng dụng chứa endpoint `/health`, một kiểm thử, khóa `uv.lock`, wheel và hồ sơ runtime bật extra `postgres` nhưng không cài công cụ phát triển.

Cấu trúc mã tối thiểu:

```text
catalog-api/
├── pyproject.toml
├── src/
│   └── catalog_api/
│       ├── __init__.py
│       └── main.py
└── tests/
    └── test_health.py
```

`src/catalog_api/main.py`:

```python
from fastapi import FastAPI

app = FastAPI()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
```

`tests/test_health.py`:

```python
from fastapi.testclient import TestClient

from catalog_api.main import app


def test_health() -> None:
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
```

Test client cần HTTPX, nhưng endpoint trên không sử dụng HTTPX khi phục vụ yêu cầu. Do đó ví dụ xếp HTTPX vào `test`. SQLAlchemy thể hiện phần truy cập dữ liệu của ứng dụng đang phát triển; endpoint kiểm tra sức khỏe không phải phép kiểm thử tích hợp cơ sở dữ liệu.

Tạo `src/catalog_api/__init__.py` rỗng. Nội dung đầy đủ của `pyproject.toml` cho phương án uv gồm metadata, phụ thuộc công bố, nhóm công việc và cấu hình đóng gói:

```toml
[project]
name = "catalog-api"
version = "0.1.0"
description = "API danh mục sản phẩm"
requires-python = ">=3.11,<3.14"
dependencies = [
    "fastapi>=0.115,<1",
    "uvicorn>=0.30,<1",
    "sqlalchemy>=2,<3",
]

[project.optional-dependencies]
postgres = ["psycopg[binary]>=3.2,<4"]

[build-system]
requires = ["hatchling>=1.26,<2"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/catalog_api"]

[dependency-groups]
test = ["pytest>=8,<9", "httpx>=0.27,<1"]
lint = ["ruff>=0.11,<1"]
docs = ["mkdocs>=1.6,<2"]
dev = [{ include-group = "test" }, { include-group = "lint" }]

[tool.uv]
default-groups = ["dev"]
```

Các khoảng phiên bản trong bài là dữ liệu minh họa cho cách khai báo, không khẳng định đó là các bản mới nhất hoặc là chính sách tương thích phù hợp với mọi dự án. Trong thực tế, giới hạn phải dựa trên phiên bản đã đánh giá và kiểm thử. Tránh tự động thêm giới hạn trên quá chặt chỉ vì muốn trông “an toàn”, cũng tránh mở rộng khoảng phiên bản mà chưa xác minh.

Chính sách nhóm của ví dụ:

- Runtime: FastAPI, Uvicorn, SQLAlchemy.
- Tính năng tùy chọn: `postgres`.
- `test`: pytest và HTTPX.
- `lint`: Ruff.
- `docs`: MkDocs.
- Môi trường hằng ngày: runtime cùng `test` và `lint`.
- CI kiểm thử: runtime cùng `test`; bật `postgres` nếu chạy kiểm thử tích hợp PostgreSQL.
- Triển khai PostgreSQL: runtime cùng extra `postgres`, không cài các nhóm kiểm thử và tài liệu.

**Đường đi đầu-cuối.** Tại thư mục `catalog-api`, dùng shell có cú pháp POSIX. Những lệnh này là quy trình mẫu để người học thực hiện, không phải kết quả đã chạy sẵn:

```bash
# Người phát triển khởi tạo và duyệt khóa lần đầu
uv python pin 3.12
uv lock
uv sync --locked
uv run --locked pytest tests
uv run --locked ruff check .

# CI test từ cùng khai báo và khóa, không cài nhóm mặc định
uv sync --locked --no-default-groups --group test
uv run --locked --no-default-groups --group test pytest tests

# Tạo wheel, sau đó kiểm tra hồ sơ runtime không editable
uv build --wheel
uv sync --locked --no-default-groups --extra postgres --no-editable
.venv/bin/python -c "from catalog_api.main import health; import psycopg; assert health() == {'status': 'ok'}; print('runtime-ok')"
.venv/bin/python -c "from importlib.util import find_spec; assert all(find_spec(name) is None for name in ('pytest', 'ruff', 'mkdocs')); print('no-dev-tools')"
```

Điều kiện đạt: pytest thu thập và chạy thành công một test; Ruff không báo vi phạm; `dist/` có wheel `catalog_api-0.1.0-py3-none-any.whl`; hai phép kiểm tra cuối in lần lượt `runtime-ok` và `no-dev-tools`. Lưu `pyproject.toml`, `uv.lock`, `.python-version` cùng mã nguồn vào Git; không lưu `.venv`. Không chép thủ công một `uv.lock` minh họa vì kết quả phải do resolver tạo trên khai báo đã được kiểm chứng.

Để kiểm tra HTTP trong hồ sơ runtime hiện tại, chạy `.venv/bin/uvicorn catalog_api.main:app --host 127.0.0.1 --port 8000` và gọi `curl --fail http://127.0.0.1:8000/health` ở terminal khác. Kết quả mong đợi là `{"status":"ok"}`. Lệnh này chỉ phục vụ smoke test cục bộ, chưa phải cấu hình máy chủ production. Việc `import psycopg` thành công cũng chưa kiểm tra kết nối PostgreSQL; khi có chức năng dữ liệu, phải bổ sung kiểm thử tích hợp với dịch vụ DB và bí mật được cấp riêng.

**Phân tích thiết kế:**

1. Uvicorn nằm trong runtime vì bản triển khai cần executable khởi động, dù mã endpoint không nhập nó.
2. HTTPX nằm trong `test` vì chỉ test client sử dụng; extra `postgres` mô tả một cấu hình ứng dụng tùy chọn, không phải một nhóm công việc.
3. `dev` bao gồm `test` và `lint` bằng `include-group`, tránh duy trì danh sách trùng lặp; CI chủ động bỏ nhóm mặc định để kiểm tra hợp đồng tối thiểu.
4. Cấu hình wheel chỉ rõ package trong `src/`; kiểm tra không editable giảm nguy cơ môi trường phát triển che lỗi đóng gói. Wheel được tạo riêng vẫn cần được kiểm thử như lưu ý ở mục 8, không suy ra wheel ấy đã được cài chỉ từ lệnh `uv sync`.

**Nhánh ngoại lệ:** Nếu khai báo thay đổi nhưng khóa chưa cập nhật, `uv sync --locked` phải thất bại. Không chuyển CI sang `--frozen` để đi tiếp; người sửa khai báo chạy `uv lock`, duyệt diff rồi thực hiện lại test. Nếu sau này endpoint dùng HTTPX để gọi API bên ngoài, chuyển HTTPX thành phụ thuộc runtime trực tiếp, tạo lại khóa và kiểm tra lại hồ sơ không có nhóm `test`; nếu không, môi trường dev sẽ che lỗi thiếu gói khi triển khai.

Các phần tiếp theo là **ba phương án thay thế**. Chọn một phương án cho kho mã. Ví dụ Poetry sử dụng cơ chế nhóm của Poetry; ví dụ uv sử dụng `[dependency-groups]`; ví dụ pip-tools sử dụng các đầu vào requirements. Không ghép cả ba phần khai báo nhóm vào một tệp rồi mong các công cụ tự đồng bộ ý nghĩa.

## 4. Phương án Poetry: nhóm có lựa chọn cài đặt rõ ràng

### 4.1. Cấu hình nhóm

Phương án này dùng Poetry có hỗ trợ metadata `[project]` và lệnh `poetry sync`, chẳng hạn dòng Poetry 2.x. Với kho mã đang dùng phiên bản cũ, cần kiểm tra cú pháp tương ứng trước khi sao chép lệnh. Nhóm nên cố định phiên bản công cụ trong môi trường phát triển và CI thay vì để mỗi người dùng một phiên bản bất kỳ.

Khi chọn Poetry thay cho sản phẩm mẫu uv, chỉ giữ `[project]` và `[project.optional-dependencies]` ở trên. Thay các phần cấu hình uv/Hatchling bằng cấu hình dưới đây; không để hai bảng `[build-system]` trong cùng một tệp:

```toml
[build-system]
requires = ["poetry-core>=2,<3"]
build-backend = "poetry.core.masonry.api"

[tool.poetry]
packages = [{ include = "catalog_api", from = "src" }]

[tool.poetry.group.test]
optional = true

[tool.poetry.group.test.dependencies]
pytest = ">=8,<9"
httpx = ">=0.27,<1"

[tool.poetry.group.lint]
optional = true

[tool.poetry.group.lint.dependencies]
ruff = ">=0.11,<1"

[tool.poetry.group.docs]
optional = true

[tool.poetry.group.docs.dependencies]
mkdocs = ">=1.6,<2"
```

Ví dụ cố ý đặt cả ba nhóm công việc là `optional = true`. Vì vậy, cài đặt mặc định không kéo chúng vào; người chạy phải chọn nhóm cần dùng. Nếu bỏ thuộc tính này, nhóm không tùy chọn có thể được cài theo mặc định. Chữ “optional” ở đây mô tả **nhóm công việc của Poetry**, không biến nhóm thành một extra của gói.

### 4.2. Thiết lập và làm việc hằng ngày

Sau khi đã có Python 3.12 và Poetry theo cách cài đặt mà nhóm quy định:

```bash
poetry env use python3.12
poetry lock
poetry sync --with test,lint
poetry run pytest tests
poetry run ruff check .
poetry run uvicorn catalog_api.main:app --reload
```

Ý nghĩa:

- `poetry env use` chọn trình thông dịch cho môi trường của dự án.
- `poetry lock` tạo hoặc cập nhật kết quả giải phụ thuộc dựa trên khai báo.
- `poetry sync --with test,lint` chọn runtime cùng hai nhóm công việc và đưa môi trường về lựa chọn ấy.
- `poetry run` chạy lệnh trong môi trường của dự án. Nó không thay thế bước đồng bộ nhóm trước đó.
- `--reload` dành cho phát triển, không phải cấu hình vận hành production.

Khi vừa clone kho mã có `poetry.lock` đã được chấp nhận, không cần giải lại phụ thuộc một cách vô cớ. Đồng bộ từ kết quả đã lưu rồi chạy kiểm thử. Lệnh `poetry lock` thuộc quy trình thay đổi hoặc xác minh khai báo khóa, không phải lý do để cập nhật toàn bộ thư viện mỗi lần bắt đầu làm việc.

### 4.3. Chọn nhóm cho từng công việc

```bash
# Kiểm thử ứng dụng, không cần công cụ tài liệu hoặc lint
poetry sync --with test
poetry run pytest tests

# Xây dựng tài liệu trong môi trường dành cho tài liệu
poetry sync --with docs
poetry run mkdocs build --strict

# Chỉ runtime và tính năng PostgreSQL
poetry sync --only main --extras postgres
```

Ở cấu hình này, các nhóm `test`, `lint`, `docs` đều tùy chọn nên `--with test` không tự kéo thêm `lint`. Trong cấu hình khác có nhóm không tùy chọn, ý nghĩa của tập được cài có thể rộng hơn. `--only main` diễn đạt rõ rằng chỉ chọn nhóm phụ thuộc chính; extra được chọn bằng tùy chọn riêng.

Đồng bộ có thể gỡ gói không thuộc tập đang chọn. Nếu vừa chạy lệnh runtime-only, môi trường cũ không còn là môi trường đầy đủ để chạy test. Khi quay lại phát triển, chạy lại:

```bash
poetry sync --with test,lint
```

Không dùng thao tác chuyển đổi qua lại này trên một môi trường đang phục vụ production. Môi trường phát triển, CI và production nên tách biệt.

### 4.4. Thêm, bỏ và cập nhật có chủ đích

```bash
# Thêm hoặc điều chỉnh phụ thuộc trực tiếp trong nhóm kiểm thử
poetry add --group test "pytest>=8,<9" "httpx>=0.27,<1"

# Gỡ HTTPX nếu quy trình kiểm thử không còn cần trực tiếp nó
poetry remove --group test httpx

# Cập nhật một gói trong phạm vi ràng buộc hiện có
poetry update fastapi
```

Lệnh cuối có thể làm thay đổi cả các phụ thuộc gián tiếp liên quan. Đơn vị xem xét là phần thay đổi trong lockfile, không chỉ một dòng mang tên FastAPI. Nếu mục tiêu là nâng sang một khoảng phiên bản mới, cần thay đổi khai báo trước hoặc dùng lệnh thêm với ràng buộc mới rồi kiểm thử lại.

Không xóa `poetry.lock` để “sửa nhanh” mọi lỗi giải phụ thuộc. Việc đó có thể biến một thay đổi nhỏ thành cập nhật toàn bộ đồ thị, khó đánh giá và khó quay lui.

### 4.5. Một điểm dễ nhầm về giải phụ thuộc

Không cài nhóm `docs` không có nghĩa nhóm ấy biến mất khỏi quá trình giải phụ thuộc của dự án. Các nhóm của Poetry phải tương thích với nhau trong mô hình khóa mà dự án sử dụng. Nếu nhóm kiểm thử đòi một phiên bản thư viện trái với runtime, cần xử lý nguyên nhân chứ không chỉ thêm `--without` khi cài.

Đối với hai bộ công cụ thực sự không thể cùng giải trong một dự án, có thể cần tách thành dự án công cụ độc lập với môi trường và lockfile riêng. Đừng chia mọi nhóm thành nhiều dự án ngay từ đầu; chỉ làm khi có ranh giới kỹ thuật rõ ràng.

## 5. Phương án uv: dependency groups và tập mặc định

### 5.1. Cấu hình nhóm và bộ dựng gói

Giữ phần `[project]` và `[project.optional-dependencies]` của ví dụ. Cấu hình dưới đây giải thích các bảng uv đã dùng trong sản phẩm mẫu ở mục 3; nếu đã có tệp đầy đủ ấy thì không chép nối lần nữa. Khi chuyển từ Poetry, dùng các bảng này thay cho cấu hình Poetry và giữ cấu hình wheel trỏ đến `src/catalog_api`:

```toml
[build-system]
requires = ["hatchling>=1.26,<2"]
build-backend = "hatchling.build"

[dependency-groups]
test = [
    "pytest>=8,<9",
    "httpx>=0.27,<1",
]
lint = ["ruff>=0.11,<1"]
docs = ["mkdocs>=1.6,<2"]
dev = [
    { include-group = "test" },
    { include-group = "lint" },
]

[tool.uv]
default-groups = ["dev"]
```

`dev` là nhóm tổng hợp. Khai báo `include-group` dùng lại thành viên của `test` và `lint`, tránh chép hai danh sách rồi để chúng lệch nhau. Không tạo chu trình như `dev` bao gồm `test` trong khi `test` lại bao gồm `dev`.

Cấu hình `default-groups` thể hiện chủ đích: môi trường phát triển mặc định gồm runtime cùng `dev`. Nhóm `docs` chỉ được cài khi chọn thêm. Nhóm cần dùng một phiên bản uv hỗ trợ các tính năng này và lưu phiên bản công cụ trong quy trình của kho mã.

### 5.2. Khởi tạo kết quả khóa và chạy ứng dụng

```bash
uv python pin 3.12
uv lock
uv sync --locked
uv run --locked pytest tests
uv run --locked ruff check .
uv run --locked uvicorn catalog_api.main:app --reload
```

`uv python pin 3.12` ghi lựa chọn Python cho dự án vào `.python-version`; đây là chỉ dẫn chọn trình thông dịch, không phải tệp khóa toàn bộ môi trường. Nếu nhóm quyết định quản lý tệp này, cần đưa nó vào Git. `requires-python` vẫn là khai báo phạm vi Python mà dự án hỗ trợ.

`uv sync --locked` yêu cầu kết quả khóa đang phù hợp với khai báo, thay vì tự sửa lockfile để che đi sự lệch nhau. `uv run` trong chế độ dự án cũng có thể kiểm tra và đồng bộ môi trường trước khi thực thi. Vì vậy tùy chọn nhóm của lệnh chạy có ý nghĩa, không chỉ tùy chọn của lệnh đồng bộ trước đó.

### 5.3. Tách môi trường CI khỏi mặc định phát triển

```bash
# Runtime + test, bỏ toàn bộ nhóm mặc định
uv sync --locked --no-default-groups --group test
uv run --locked --no-default-groups --group test pytest tests

# Chỉ công cụ lint, không cài bản thân dự án và runtime của nó
uv sync --locked --only-group lint
uv run --locked --only-group lint ruff check .

# Runtime + docs, không tự kéo test và lint qua nhóm dev
uv sync --locked --no-default-groups --group docs
uv run --locked --no-default-groups --group docs mkdocs build --strict

# Runtime + tính năng PostgreSQL, không có nhóm công việc
uv sync --locked --no-default-groups --extra postgres --no-editable
```

Phân biệt các lựa chọn:

- `--group test`: chọn thêm nhóm `test`; riêng tùy chọn này không có nghĩa bỏ các nhóm mặc định.
- `--no-default-groups`: bỏ các nhóm cài mặc định được cấu hình cho dự án.
- `--only-group lint`: chọn môi trường của nhóm ấy, không cài dự án và runtime của dự án. Cách này phù hợp với Ruff nhưng không phù hợp với test cần nhập mã ứng dụng.
- `--extra postgres`: bật tính năng tùy chọn được công bố của gói, độc lập với việc chọn nhóm.
- `--no-editable`: không cài dự án theo kiểu editable; hữu ích khi chuẩn bị môi trường chạy từ nội dung đóng gói thay vì liên kết phát triển vào cây mã.

Trong ví dụ đã chủ động đặt mặc định là `dev`, `--no-dev` có thể được dùng để bỏ riêng nhóm `dev`. Tuy nhiên `--no-default-groups` diễn đạt đúng hơn ý định bỏ **mọi nhóm mặc định**, kể cả khi dự án thêm nhóm mặc định khác sau này.

Một lỗi thường gặp là:

```bash
uv sync --locked --no-default-groups --group test
uv run --locked pytest tests
```

Lệnh thứ hai không mang lựa chọn nhóm của lệnh thứ nhất và có thể đưa các nhóm mặc định trở lại. Hãy lặp lại lựa chọn trong `uv run`, hoặc dùng phương thức thực thi đã được nhóm chuẩn hóa để không thay đổi môi trường. Đừng dựa vào trí nhớ về lệnh vừa chạy trước đó.

### 5.4. Thay đổi phụ thuộc và cập nhật khóa

```bash
uv add --group test "pytest>=8,<9" "httpx>=0.27,<1"
uv add --group lint "ruff>=0.11,<1"
uv remove --group test httpx

# Chỉ định gói muốn nâng trong phạm vi khai báo
uv lock --upgrade-package fastapi
uv sync --locked
uv run --locked pytest tests
```

`uv add` và `uv remove` là thao tác quản lý dự án, không đơn thuần là gọi pip trong môi trường ảo. Chúng có thể cập nhật khai báo, kết quả khóa và môi trường. Khi đưa thay đổi vào Git, phải xem xét cả `pyproject.toml` lẫn `uv.lock`.

Không nhầm `--locked` với `--frozen`: chế độ frozen sử dụng kết quả khóa mà không kiểm tra đầy đủ việc nó có còn khớp khai báo hay không. Trong CI thông thường, mục tiêu là phát hiện khai báo thay đổi mà chưa cập nhật khóa, nên ví dụ chọn `--locked`.

### 5.5. Phạm vi của khóa uv

uv hướng đến kết quả giải phụ thuộc dùng được trên nhiều môi trường thông qua phiên bản, marker và metadata phù hợp. Điều đó không có nghĩa mọi hệ điều hành đều cài được mọi gói. Wheel có thể không tồn tại trên một nền tảng; xây từ source có thể cần compiler hoặc thư viện hệ thống.

Mặc định, các nhóm trong dự án được giải cùng một đồ thị tương thích. Chọn ít nhóm hơn khi cài không phải là cách sửa tùy tiện một xung đột khai báo. Nếu phải mô hình hóa các lựa chọn loại trừ lẫn nhau, cần cấu hình rõ theo khả năng của phiên bản công cụ và kiểm thử từng lựa chọn; không mặc nhiên giả định nhóm tách tên thì không còn xung đột.

## 6. Phương án pip-tools: tách nguồn khai báo và các hồ sơ requirements

pip-tools gồm hai trách nhiệm chính:

- `pip-compile` giải đầu vào thành danh sách phiên bản cụ thể.
- `pip-sync` đưa môi trường về tập gói được mô tả bởi một hoặc nhiều tệp đã biên dịch.

Công cụ không tự cung cấp toàn bộ cơ chế lựa chọn Python và quản lý dự án như hai phương án trên. Nhóm cần quy định rõ cách tạo môi trường ảo, cài pip-tools, biên dịch tệp nào và đồng bộ hồ sơ nào.

### 6.1. Chọn nguồn sự thật cho runtime

Với dự án có wheel, ưu tiên giữ runtime trong `[project.dependencies]` và extras trong `[project.optional-dependencies]`. pip-tools có thể dùng `pyproject.toml` làm đầu vào. Không chép FastAPI, Uvicorn, SQLAlchemy sang một `runtime.in` rồi tiếp tục duy trì độc lập cả hai danh sách.

Phương án này dùng `[project]`, `[project.optional-dependencies]` và bộ dựng Hatchling như ví dụ uv, giữ cấu hình wheel trỏ đến `src/catalog_api`. Bỏ `[dependency-groups]` và `[tool.uv]` khi chọn quy trình đầu vào requirements dưới đây; bảng build-system chỉ xuất hiện một lần:

```toml
[build-system]
requires = ["hatchling>=1.26,<2"]
build-backend = "hatchling.build"
```

Với ứng dụng nội bộ không được đóng gói thành gói phân phối, cũng có thể chọn một `runtime.in` làm nguồn khai báo chính. Đó là lựa chọn kiến trúc khác; cần ghi rõ để không ai tưởng metadata của wheel được tự sinh từ tệp ấy.

### 6.2. Tổ chức đầu vào theo công việc

Cấu trúc minh họa:

```text
requirements/
├── test.in
├── lint.in
├── dev.in
├── docs.in
├── runtime.txt       # sinh từ pyproject.toml
├── test.txt          # sinh từ test.in
├── dev.txt           # sinh từ dev.in
└── docs.txt          # sinh từ docs.in
```

`requirements/test.in`:

```text
-c runtime.txt
pytest>=8,<9
httpx>=0.27,<1
```

`requirements/lint.in`:

```text
ruff>=0.11,<1
```

`requirements/dev.in`:

```text
-r test.in
-r lint.in
```

`requirements/docs.in`:

```text
-c runtime.txt
mkdocs>=1.6,<2
```

Hai ký hiệu có vai trò khác nhau:

- `-r` đưa các yêu cầu từ tệp khác vào tập phải cài.
- `-c` chỉ áp dụng ràng buộc phiên bản; nó **không yêu cầu cài toàn bộ gói trong tệp constraints**.

Vì `dev.in` đưa `test.in` vào bằng `-r`, nó nhận cả ràng buộc theo runtime và các gói kiểm thử. Khi biên dịch `dev.in`, công cụ giải bộ kiểm thử và lint cùng nhau. Không cần sinh `lint.txt` riêng cho môi trường hằng ngày trong ví dụ này.

### 6.3. Tạo môi trường và biên dịch theo thứ tự

Các lệnh dưới đây minh họa shell trên hệ điều hành có Python truy cập được bằng `python3.12`:

```bash
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install pip-tools

pip-compile --output-file=requirements/runtime.txt pyproject.toml
pip-compile --output-file=requirements/test.txt requirements/test.in
pip-compile --output-file=requirements/dev.txt requirements/dev.in
pip-compile --output-file=requirements/docs.txt requirements/docs.in
```

Lệnh cài pip-tools không kèm phiên bản chỉ để minh họa bước bootstrap. Trong quy trình thật, cố định phiên bản pip-tools và các công cụ bootstrap đã được nhóm xác minh. Phiên bản pip, pip-tools và Python có thể làm thay đổi kết quả giải; chúng thuộc ngữ cảnh cần ghi lại khi duy trì tệp khóa.

Thứ tự quan trọng: phải có `runtime.txt` trước khi biên dịch các hồ sơ sử dụng nó làm constraints. Không chỉnh tay các dòng pin trong tệp `.txt` rồi để đầu vào `.in` hoặc `pyproject.toml` không thay đổi. Hãy sửa nguồn khai báo và biên dịch lại.

### 6.4. Đồng bộ đúng hồ sơ và cài bản thân ứng dụng

Môi trường phát triển:

```bash
pip-sync requirements/runtime.txt requirements/dev.txt
python -m pip install --no-deps -e .
python -m pip check
python -m pytest tests
ruff check .
```

Môi trường kiểm thử chỉ cần test:

```bash
pip-sync requirements/runtime.txt requirements/test.txt
python -m pip install --no-deps -e .
python -m pytest tests
```

Môi trường tài liệu:

```bash
pip-sync requirements/runtime.txt requirements/docs.txt
python -m pip install --no-deps -e .
mkdocs build --strict
```

Giải thích hai chi tiết quan trọng:

1. `test.txt` và `dev.txt` không được bảo đảm chứa toàn bộ runtime, vì `-c runtime.txt` chỉ giới hạn phiên bản. Phải truyền cả `runtime.txt` khi đồng bộ hồ sơ tương ứng.
2. Biên dịch từ metadata dự án không đồng nghĩa cài chính mã nguồn dự án. Sau khi đồng bộ phụ thuộc, lệnh `pip install --no-deps -e .` cài dự án ở chế độ editable mà không tự giải lại runtime. Chỉ dùng `--no-deps` khi đã bảo đảm runtime được cài đầy đủ theo hồ sơ khóa.

Đặt bước cài dự án **sau** `pip-sync`. Một lần đồng bộ tiếp theo có thể loại gói dự án nếu nó không thuộc tập requirements được truyền vào. `pip-sync` cũng có cơ chế bảo vệ một số công cụ bootstrap, vì vậy không nên hiểu nó là công cụ xóa tuyệt đối mọi thứ ngoài danh sách, kể cả chính pip-tools. Muốn một môi trường triển khai tối thiểu, hãy xây dựng từ môi trường sạch và quy trình artifact riêng.

`pip check` kiểm tra tính nhất quán metadata giữa các gói đã cài. Nó không chứng minh các truy vấn cơ sở dữ liệu, endpoint hoặc tác vụ nền đang hoạt động đúng.

### 6.5. Extras và các cấu hình triển khai

Để biên dịch một hồ sơ runtime có PostgreSQL:

```bash
pip-compile --extra=postgres \
  --output-file=requirements/runtime-postgres.txt \
  pyproject.toml
```

Đây là một hồ sơ runtime khác, không phải “phần bổ sung nhỏ” chắc chắn có thể ghép với mọi tệp đã biên dịch trước đó. Nếu muốn chạy bộ kiểm thử với PostgreSQL, cần biên dịch hồ sơ test tương ứng với constraints theo `runtime-postgres.txt`, rồi chạy kiểm thử tích hợp trên cấu hình ấy.

Không cài đồng thời `runtime.txt` và `runtime-postgres.txt` theo thói quen. Hai lần giải có thể chọn phiên bản khác nhau cho cùng một gói. Hãy chọn đúng một hồ sơ runtime cho một cấu hình triển khai và đặt tên rõ ràng cho các hồ sơ công việc đi cùng nó.

### 6.6. Cập nhật có giới hạn và tính phụ thuộc giữa các tệp

```bash
pip-compile --upgrade-package fastapi \
  --output-file=requirements/runtime.txt pyproject.toml

pip-compile --output-file=requirements/test.txt requirements/test.in
pip-compile --output-file=requirements/dev.txt requirements/dev.in
pip-compile --output-file=requirements/docs.txt requirements/docs.in

pip-sync requirements/runtime.txt requirements/dev.txt
python -m pip install --no-deps -e .
python -m pytest tests
```

Khi runtime thay đổi, các hồ sơ bị ràng buộc theo runtime cần được biên dịch lại, dù tên gói trực tiếp trong `test.in` chưa đổi. Nếu khóa runtime mới làm kiểm thử không thể giải, cần xem lại tính tương thích của công cụ test và ứng dụng.

Tương tự, hai tệp `test.txt` và `docs.txt` được giải riêng có thể chọn hai phiên bản khác nhau của một phụ thuộc chung không nằm trong runtime. Muốn môi trường chứa cả test lẫn docs, tạo đầu vào tổng hợp bao gồm các nhóm cần dùng và giải **một hồ sơ kết hợp**, thay vì mặc định lấy hợp của những tệp pin độc lập.

### 6.7. Nền tảng và Python là một phần của hồ sơ khóa

Kết quả của `pip-compile` gắn với môi trường giải, bao gồm Python, hệ điều hành và các điều kiện marker được đánh giá. Không nên coi một lần biên dịch trên máy phát triển là bằng chứng rằng cùng tệp đó phù hợp với mọi nền tảng được hỗ trợ.

Nếu ứng dụng hỗ trợ nhiều Python hoặc hệ điều hành có khác biệt phụ thuộc, hãy biên dịch và kiểm thử trong từng môi trường đích cần thiết. Có thể đặt tên như `runtime-py312-linux.txt`, nhưng tên tệp chỉ là quy ước; nó không tự kiểm tra môi trường đang chạy.

## 7. Chuẩn hóa hợp đồng giữa máy phát triển, CI và triển khai

Nhóm không chỉ cần một danh sách nhóm, mà còn cần **hợp đồng cài đặt**: mỗi công việc dùng Python nào, công cụ nào, lockfile nào và lựa chọn nhóm nào.

| Công việc | Tập phụ thuộc cần có | Điều cần tránh |
|---|---|---|
| Phát triển hằng ngày | Runtime + test + lint | Sửa môi trường bằng lệnh cài gói rời rồi quên khai báo |
| CI lint | Chỉ công cụ lint, hoặc runtime + lint nếu quy trình cần | Vô tình chạy test vì môi trường có sẵn mọi thứ |
| CI unit test | Runtime + test | Dựa vào thư viện chỉ nằm trong docs hoặc công cụ cá nhân |
| CI tích hợp PostgreSQL | Runtime + extra PostgreSQL + test | Chỉ kiểm thử cấu hình SQLite rồi phát hành cấu hình PostgreSQL |
| CI tài liệu | Docs và các gói cần để nhập tài liệu | Giả định docs không bao giờ cần runtime dù có tự sinh API reference |
| Triển khai | Runtime + tính năng đã chọn + artifact ứng dụng | Kéo toàn bộ công cụ phát triển vào môi trường chạy |

Không cần tách mọi bước CI thành một môi trường riêng nếu chi phí không đáng. Tuy nhiên, ít nhất phải có kiểm chứng rằng ứng dụng chạy được với **tập runtime được phát hành**, không chỉ với một môi trường phát triển rất rộng.

### 7.1. Ví dụ bước kiểm thử CI cho từng công cụ

Sau bước cài Python và công cụ ở phiên bản đã quy định, chọn đúng một nhánh sau.

Poetry:

```bash
poetry check --lock
poetry sync --with test
poetry run pytest tests
```

uv:

```bash
uv sync --locked --no-default-groups --group test
uv run --locked --no-default-groups --group test pytest tests
```

pip-tools:

```bash
pip-sync requirements/runtime.txt requirements/test.txt
python -m pip install --no-deps -e .
python -m pip check
python -m pytest tests
```

Ở nhánh pip-tools, `pip-sync` không kiểm tra rằng các tệp đầu ra đang khớp với mọi đầu vào. Có thể thêm một job kiểm tra bằng cách biên dịch lại trong môi trường chuẩn của dự án rồi kiểm tra phần thay đổi Git, hoặc chuẩn hóa một lệnh sinh lại để người duyệt có thể tái hiện. Đừng chạy việc biên dịch bằng phiên bản công cụ trôi nổi rồi coi mọi khác biệt đều là lỗi của người sửa mã.

### 7.2. Cache là tối ưu, không phải nguồn sự thật

Khóa cache nên phản ánh tối thiểu hệ điều hành, Python, phiên bản công cụ và nội dung khóa của hồ sơ. Khôi phục cache tải gói thường ít rủi ro hơn tái sử dụng nguyên một môi trường ảo giữa nhiều Python hoặc nhiều hồ sơ.

Dù có cache, vẫn chạy bước đồng bộ. Không xem việc thư mục `.venv` tồn tại là bằng chứng đã cài đúng tập phụ thuộc.

## 8. Đóng gói và triển khai không được làm mất kỷ luật khóa phiên bản

### 8.1. Wheel không mang theo toàn bộ kết quả khóa của kho mã

Wheel công bố metadata về các yêu cầu của gói. Nó không mặc nhiên nhúng `uv.lock`, `poetry.lock` hay toàn bộ tệp pin của pip-tools thành chính sách cài đặt bắt buộc cho người dùng.

Nếu chỉ chạy:

```bash
python -m pip install dist/catalog_api-0.1.0-py3-none-any.whl
```

thì pip có thể phải giải phụ thuộc từ các khoảng phiên bản trong metadata. Đó không nhất thiết là tập đã kiểm thử trong CI. Muốn tái lập tập triển khai, cần quy trình riêng đưa các phiên bản đã chấp nhận vào môi trường chạy.

Hai hướng phổ biến:

1. **Triển khai theo dự án và lockfile**: đưa đúng nguồn dự án, lockfile, công cụ và lựa chọn nhóm vào quy trình xây dựng môi trường, chẳng hạn đồng bộ runtime bằng uv.
2. **Triển khai artifact với bộ phụ thuộc đã khóa**: tạo wheel, chuẩn bị bộ requirements hoặc wheelhouse tương ứng với tập runtime đã chấp nhận, cài phụ thuộc theo bộ đó rồi cài wheel bằng `--no-deps`.

Nếu dùng một bước export cho Poetry hoặc uv, hãy quản lý cả phiên bản công cụ export và lựa chọn nhóm/extras. Export là một sản phẩm dẫn xuất cần kiểm chứng, không phải lý do để duy trì thêm một danh sách runtime thủ công.

### 8.2. Editable phục vụ phát triển, không đại diện cho artifact phát hành

Cài editable giúp thay đổi mã trong `src/` có hiệu lực ngay. Nó cũng có thể che một số lỗi đóng gói, chẳng hạn tệp cần thiết không được đưa vào wheel.

Trước khi phát hành, ngoài test trong môi trường phát triển, nên cài wheel thật vào một môi trường sạch với hồ sơ runtime đích và chạy smoke test. Không dùng cờ `--no-deps` để bỏ qua một lỗi thiếu thư viện chưa được hiểu rõ.

### 8.3. Runtime tối thiểu không có nghĩa chỉ cần thư viện Python

Psycopg có các cách phân phối khác nhau; thư viện ảnh, mã hóa hoặc kết nối cơ sở dữ liệu cũng có thể phụ thuộc thành phần hệ thống. Máy chủ web còn cần cấu hình worker, mạng, bí mật và dịch vụ dữ liệu bên ngoài.

Lockfile quản lý một phần của môi trường, không thay thế image nền, chứng chỉ, hệ điều hành hay migration cơ sở dữ liệu. Khi chọn extra hoặc cách đóng gói trình điều khiển, cần kiểm thử đúng lựa chọn đó trên nền tảng triển khai.

## 9. Quy trình thay đổi phụ thuộc theo một nhánh công việc

Một thay đổi phụ thuộc nên đi qua chu trình có thể lặp lại:

1. **Xác định vai trò**: gói mới thuộc runtime, tính năng tùy chọn hay nhóm công việc nào? Ai cần nó?
2. **Sửa khai báo trực tiếp**: dùng lệnh quản lý phù hợp hoặc sửa đầu vào có kiểm soát. Không sửa riêng môi trường.
3. **Giải và cập nhật khóa**: cập nhật phạm vi nhỏ nhất đáp ứng mục tiêu; nhận biết các gói gián tiếp đổi theo.
4. **Đồng bộ môi trường sạch**: chọn đúng nhóm, extra, Python và nền tảng của công việc.
5. **Kiểm chứng hành vi**: chạy lint, test liên quan và kiểm thử cấu hình triển khai. Với thay đổi cơ sở dữ liệu, kiểm thử tích hợp có giá trị hơn chỉ nhập mô-đun.
6. **Xem diff và đưa vào Git cùng nhau**: khai báo và kết quả khóa phải kể cùng một câu chuyện.
7. **Ghi ý nghĩa thay đổi**: nêu lý do thêm, bỏ hoặc nâng gói, đặc biệt khi xuất hiện phụ thuộc hệ thống hay thay đổi cấu hình vận hành.

Không nâng toàn bộ runtime trong cùng một thay đổi chỉ nhằm thêm công cụ tài liệu, trừ khi đó là chủ đích đã được đánh giá. Phạm vi nhỏ giúp hiểu lỗi và quay lui dễ hơn.

### 9.1. Xử lý xung đột Git trong lockfile

Khi hai nhánh cùng thêm phụ thuộc:

- Trước hết hợp nhất ý định trong `pyproject.toml` hoặc các tệp `.in`.
- Dùng đúng phiên bản công cụ của dự án để giải lại từ nguồn đã hợp nhất.
- Xem phần thay đổi khóa và chạy kiểm chứng.
- Không chấp nhận nguyên lockfile của một phía nếu việc đó làm rơi yêu cầu của phía còn lại.
- Không ghép các khối khóa bằng suy đoán chỉ để hết dấu conflict.

Với pip-tools, còn phải biên dịch lại các hồ sơ phụ thuộc theo đúng thứ tự. Với Poetry hoặc uv, tệp khóa có thể chứa thông tin ngoài danh sách `name==version`; chỉnh tay không đúng cấu trúc có thể tạo kết quả không phản ánh một lần giải hợp lệ.

### 9.2. Phụ thuộc trực tiếp phải được khai báo trực tiếp

Giả sử FastAPI hiện kéo một thư viện khác theo đường gián tiếp. Nếu mã ứng dụng nhập và sử dụng API của thư viện ấy như một phần thiết kế của mình, dự án nên khai báo nó trực tiếp.

Không dựa vào chuyện “cài FastAPI là có sẵn”. Một phiên bản FastAPI sau này có thể đổi phụ thuộc bên trong. Nguyên tắc này cũng áp dụng cho công cụ trong nhóm test: nếu lệnh CI gọi một executable, nhóm phải có khai báo rõ công cụ cung cấp executable ấy.

## Lỗi thường gặp và cách sửa

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra và sửa |
|---|---|---|
| Chạy được trên máy cá nhân, CI báo thiếu mô-đun | Môi trường cá nhân có gói cài rời hoặc CI chọn thiếu nhóm | Dựng môi trường sạch, kiểm tra runtime và hồ sơ CI; khai báo gói theo đúng vai trò |
| Ứng dụng production thiếu Uvicorn hoặc trình điều khiển DB | Phân loại thành công cụ phát triển dù là thành phần vận hành | Đưa vào runtime hoặc extra triển khai và tạo lại khóa |
| `pytest` biến mất sau đồng bộ | Vừa chọn runtime-only hoặc một nhóm khác nên executable test bị gỡ | Với cấu hình Poetry trong bài, chạy `poetry sync --with test`; không cài pytest rời để che lỗi |
| uv cài lại công cụ dev khi chạy lệnh | `uv run` dùng lại nhóm mặc định, làm hồ sơ CI rộng hơn dự định | Sai: sync test-only rồi `uv run pytest`; đúng: `uv run --locked --no-default-groups --group test pytest tests` |
| pip-sync xóa các gói runtime | Chỉ truyền `test.txt` có constraints theo runtime; constraints không yêu cầu cài runtime | Sai: `pip-sync requirements/test.txt`; đúng: `pip-sync requirements/runtime.txt requirements/test.txt` |
| Thêm nhóm docs làm quá trình khóa thất bại | Xung đột phụ thuộc giữa nhóm hoặc giới hạn Python | Đọc chuỗi xung đột, điều chỉnh phiên bản tương thích; không chỉ bỏ nhóm lúc cài |
| Lệnh cài thành công nhưng import dự án thất bại | Đã cài phụ thuộc nhưng chưa cài dự án hoặc cấu hình package sai | Kiểm tra cấu trúc `src/`; với pip-tools, cài `python -m pip install --no-deps -e .` sau `pip-sync` khi runtime đã đầy đủ |
| Thay đổi phiên bản quá nhiều sau một cập nhật nhỏ | Giải lại toàn bộ hoặc đổi môi trường/công cụ giải | Thu hẹp mục tiêu cập nhật, chuẩn hóa Python và phiên bản công cụ, xem diff khóa |
| Cài từ wheel khác hành vi so với editable | Artifact thiếu mã/tài nguyên hoặc runtime khác tập đã test | Cài wheel trong môi trường sạch với hồ sơ runtime đã chấp nhận |

Một lỗi import không mặc nhiên yêu cầu “cài thêm vào dev”. Hãy kiểm tra trình thông dịch đang dùng, thư mục dự án và tập nhóm trước. Cài đúng gói vào sai môi trường vẫn là lỗi môi trường.

Không xóa khóa hoặc mở rộng mọi ràng buộc thành không giới hạn chỉ để resolver chạy qua. Thông báo xung đột là dữ liệu về các yêu cầu không thể cùng đáp ứng trong phạm vi hiện tại.

## 10. An toàn và khả năng truy vết của bộ phụ thuộc

Nhóm phụ thuộc giúp giảm tập gói cài vào từng môi trường, nhưng không phải ranh giới bảo mật tuyệt đối. Công cụ build và test vẫn có thể thực thi mã trong CI. Không vì một gói chỉ nằm trong `docs` mà bỏ qua nguồn gốc hoặc quyền của job cài nó.

Các thực hành cần đi cùng:

- Giữ bí mật kho gói trong cơ chế secret của môi trường, không nhúng mật khẩu vào URL trong cấu hình hoặc khóa.
- Xem cả phụ thuộc gián tiếp khi cập nhật; lockfile dài không phải lý do bỏ qua phần thay đổi bất thường.
- Dùng nguồn phân phối và chính sách chỉ mục mà nhóm tin cậy, đặc biệt với gói nội bộ có tên giống gói công khai.
- Khi sử dụng hash trong requirements, sinh và áp dụng chúng nhất quán cho các tệp được cài. Với pip-tools, `--generate-hashes` hỗ trợ tạo hash, còn bước cài phải thực sự thực thi chính sách kiểm tra hash phù hợp.
- Hiểu rằng hash xác minh nội dung artifact khớp với nội dung đã chấp nhận, không chứng minh artifact không có mã độc hoặc lỗ hổng.
- Tách thông tin khóa thư viện Python khỏi thông tin image nền và công cụ build nếu cần truy vết một bản phát hành.

Không tự thêm phụ thuộc không cần thiết chỉ để thống nhất mọi môi trường thành một danh sách lớn. Mỗi gói bổ sung là một phần nữa của đồ thị tương thích, tải xuống và bảo trì.

## 11. Chọn công cụ theo cách nhóm muốn vận hành

| Tiêu chí | Poetry | uv | pip-tools |
|---|---|---|---|
| Quản lý dự án tập trung | Có quy trình metadata, nhóm, môi trường và build | Có quy trình dự án, Python, nhóm và môi trường | Tập trung vào biên dịch và đồng bộ requirements; ghép với công cụ khác |
| Khai báo nhóm trong ví dụ | `[tool.poetry.group.*]` | `[dependency-groups]` và nhóm tổng hợp | Các đầu vào `.in`, `-r`, `-c` |
| Lựa chọn cài đặt | `--with`, `--only`, extras | `--group`, `--only-group`, nhóm mặc định, extras | Chọn đúng tập tệp đầu ra khi đồng bộ |
| Kết quả khóa | `poetry.lock` | `uv.lock` | Các tệp requirements có pin |
| Điều cần quản lý kỹ | Nhóm tùy chọn và tương thích toàn đồ thị | Nhóm mặc định và hành vi đồng bộ của `uv run` | Quan hệ giữa các hồ sơ, môi trường biên dịch, bootstrap và cài dự án |

Nếu kho mã đã có một công cụ được duy trì tốt, lợi ích lớn thường đến từ việc chuẩn hóa nhóm và CI hơn là chuyển công cụ ngay. Nếu chọn mới, hãy thử toàn bộ đường đi từ clone sạch đến test và artifact triển khai, không chỉ đo thời gian cài gói một lần.

Không có công cụ nào bù được một chính sách phân loại mơ hồ. Một quy trình đơn giản nhưng thống nhất, được kiểm thử trên môi trường sạch, thường đáng tin cậy hơn nhiều lớp công cụ có những nguồn khai báo khác nhau.

## Bài thực hành

### Bài 1. Phân loại phụ thuộc cho CLI

**Đầu vào:** Ứng dụng `report-cli` luôn dùng Click để nhận tham số và HTTPX để gọi API. Chỉ chế độ xuất Excel tùy chọn mới dùng openpyxl. Kho mã dùng pytest để test, Ruff để lint và Hatchling để dựng wheel.

**Đầu ra:** Lập bảng sáu gói với vị trí khai báo tương ứng: runtime, extra `excel`, nhóm công việc hoặc build-system. Viết ba phần TOML công bố runtime, extra và build backend; giải thích riêng vì sao HTTPX không thuộc `test` trong tình huống này. Không cần khóa phiên bản số cụ thể vì đề chưa cung cấp tập đã được đánh giá.

### Bài 2. Sửa hợp đồng CI của uv

**Đầu vào:** Dự án uv có `dev` bao gồm `test` và `lint`, `default-groups = ["dev"]`, nhóm `docs` độc lập, extra `postgres`. Khóa ban đầu khớp khai báo. Job unit test đang chạy:

```bash
uv sync --locked --no-default-groups --group test
uv run --locked pytest tests
```

Sau đó một nhánh sửa `pyproject.toml` nhưng chưa cập nhật `uv.lock`, khiến bước sync báo lỗi khóa không còn phù hợp.

**Đầu ra:** Viết lại hai lệnh để cả sync và run chỉ chọn runtime + test. Viết thêm cặp lệnh cho kiểm thử PostgreSQL cần runtime + test + extra `postgres`. Nêu cách xử lý lệch khóa mà không âm thầm giải lại trong CI, cùng một điều kiện kiểm chứng hồ sơ không có lint/docs.

### Bài 3. Constraints và hai hồ sơ xung đột của pip-tools

**Đầu vào:** Trong thư mục `requirements/`, `runtime.txt` đã pin `sqlalchemy==2.0.40`. Đầu vào test gồm `-c runtime.txt` và `pytest>=8,<9`. Người vận hành chỉ chạy `pip-sync requirements/test.txt`, rồi ứng dụng không nhập được SQLAlchemy. Ngoài ra, hai tệp pin được sinh độc lập là `test.txt` và `docs.txt` lần lượt đòi `shared-helper==1.0` và `shared-helper==2.0`; giả định hai khoảng yêu cầu đầu vào có một phiên bản giao nhau. `shared-helper` ở đây là tên giả lập của đề, không phải gói cần tải về.

**Đầu ra:** Giải thích vì sao constraints không giữ runtime trong môi trường. Viết trình tự đồng bộ, cài dự án editable và kiểm tra metadata. Đề xuất nội dung một `test-docs.in` tổng hợp cùng lệnh biên dịch cho môi trường cần cả hai công việc, thay vì ghép thẳng hai tệp pin xung đột. Nếu giả định giao nhau không còn đúng, nêu quyết định cần thực hiện thay vì ép resolver bỏ qua xung đột.

### Bài 4. Thiết kế quy trình cho API có PostgreSQL tùy chọn

**Đầu vào:** Nhóm đang có các gói sau trong một danh sách chung:

```text
fastapi
uvicorn
sqlalchemy
psycopg[binary]
pytest
httpx
ruff
mkdocs
```

Ứng dụng chỉ dùng HTTPX trong test client. Bản triển khai chính dùng PostgreSQL, nhưng dự án cũng cung cấp một cấu hình không cần PostgreSQL để chạy thử. Lập trình viên thường sửa API và chạy lint; người viết tài liệu không cần công cụ kiểm thử trong mọi lần build docs. Dự án đóng gói từ `src/catalog_api`, chọn Python 3.12 và dùng các khoảng phiên bản minh họa đã nêu trong bài.

**Đầu ra:**

1. Phân loại các gói thành runtime, extra và nhóm công việc.
2. Chọn **một** công cụ trong bài, viết nguồn khai báo và lệnh cài cho phát triển, CI test, CI docs và triển khai PostgreSQL. Với CI docs, chỉ yêu cầu chuẩn bị đúng môi trường; việc build tài liệu cần thêm nội dung tài liệu và cấu hình MkDocs.
3. Giải thích vì sao chỉ khóa runtime mà không kiểm thử cấu hình PostgreSQL là chưa đủ.
4. Mô tả các tệp cần thay đổi khi nâng FastAPI mà vẫn giữ phạm vi nhóm hiện có.
5. Nêu cách phát hiện trường hợp môi trường cá nhân chạy được vì có một gói cài rời chưa được khai báo.

### Đáp án gợi ý cho bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự thực hiện</summary>

**Bài 1.** Runtime gồm Click và HTTPX; extra `excel` gồm openpyxl; nhóm `test` chứa pytest; nhóm `lint` chứa Ruff; `[build-system]` chứa Hatchling. HTTPX thuộc runtime vì người dùng CLI cần gọi API ngay cả khi không chạy test. Các phần TOML sau thể hiện vị trí, chưa thay thế chính sách phiên bản và lockfile của một dự án thật:

```toml
[project]
name = "report-cli"
version = "0.1.0"
dependencies = ["click", "httpx"]

[project.optional-dependencies]
excel = ["openpyxl"]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"
```

Nhóm test/lint được khai báo theo công cụ đã chọn, không đưa vào extra để người cài CLI yêu cầu nhầm chúng như một tính năng ứng dụng.

**Bài 2.** Lựa chọn nhóm phải được truyền cho cả sync và run vì `uv run` có thể đồng bộ lại theo mặc định:

```bash
# Unit test
uv sync --locked --no-default-groups --group test
uv run --locked --no-default-groups --group test pytest tests

# Kiểm thử tích hợp, giả định tests/integration đã có test DB
uv sync --locked --no-default-groups --group test --extra postgres
uv run --locked --no-default-groups --group test --extra postgres pytest tests/integration
```

Người sửa khai báo chạy `uv lock` trong nhánh phát triển, duyệt diff, chạy kiểm thử rồi commit cả hai tệp. CI vẫn dùng `--locked` để phát hiện sự lệch nhau. Với các nhóm đã mô tả và môi trường sạch, có thể kiểm tra `.venv/bin/python -c "from importlib.util import find_spec; assert find_spec('ruff') is None and find_spec('mkdocs') is None"`. Kiểm tra chỉ đúng khi không có runtime nào cần hai gói này; nó xác nhận hợp đồng cụ thể, không phải quy tắc cấm mọi phụ thuộc gián tiếp.

**Bài 3.** `-c` giới hạn phiên bản nếu một gói được yêu cầu, nhưng không tạo yêu cầu cài SQLAlchemy. Vì vậy cần truyền cả runtime và test, sau đó cài mã dự án:

```bash
pip-sync requirements/runtime.txt requirements/test.txt
python -m pip install --no-deps -e .
python -m pip check
python -m pytest tests
```

Tạo `requirements/test-docs.in` từ đầu vào chưa biên dịch:

```text
-r test.in
-r docs.in
```

Sau khi có runtime đúng môi trường đích, dùng:

```bash
pip-compile --output-file=requirements/test-docs.txt requirements/test-docs.in
pip-sync requirements/runtime.txt requirements/test-docs.txt
python -m pip install --no-deps -e .
```

Resolver giải cả hai yêu cầu gốc trong một hồ sơ nên có thể chọn phiên bản giao nhau, thay vì buộc hai pin khác nhau cùng đúng. Nếu hai khoảng không giao nhau, phải điều chỉnh công cụ/phiên bản tương thích hoặc tách môi trường; không xóa pin hay bỏ qua phụ thuộc chỉ để lệnh cài thành công. `pip check` không thay cho kiểm thử hành vi ứng dụng.

**Bài 4.** Một cách phân loại hợp lý là runtime gồm FastAPI, Uvicorn, SQLAlchemy; extra `postgres` cung cấp Psycopg; `test` gồm pytest và HTTPX; `lint` gồm Ruff; `docs` gồm MkDocs. Nếu dự án quyết định bỏ hẳn cấu hình không PostgreSQL, có thể chuyển Psycopg sang runtime thay vì giữ một extra không còn ý nghĩa.

Một lời giải chọn uv dùng `pyproject.toml` đầy đủ ở mục 3: `[project.dependencies]` là nguồn runtime, `[project.optional-dependencies].postgres` công bố extra, `[dependency-groups]` tách ba công việc và tổng hợp `dev` bằng `include-group`. Giữ bộ dựng Hatchling, cấu hình package trong `src/` và `default-groups = ["dev"]`; không thêm cấu hình nhóm Poetry vào cùng lời giải. Ma trận lệnh đồng bộ sau là hợp đồng của lựa chọn này:

| Hồ sơ | Lệnh |
|---|---|
| Phát triển | `uv sync --locked` |
| CI unit test | `uv sync --locked --no-default-groups --group test` |
| CI docs | `uv sync --locked --no-default-groups --group docs` |
| Triển khai PostgreSQL | `uv sync --locked --no-default-groups --extra postgres --no-editable` |

Lệnh phát triển chọn runtime + test + lint. CI test cơ bản cần runtime + test; kiểm thử tích hợp PostgreSQL phải bật đúng extra hoặc dùng đúng hồ sơ runtime tương ứng. CI docs chọn nhóm docs và runtime nếu tài liệu cần nhập mã ứng dụng. Triển khai không cần pytest, Ruff hay MkDocs. Khi dùng `uv run`, lặp lại cùng lựa chọn nhóm/extras như lệnh sync của hồ sơ đó.

Chỉ có khóa runtime chưa đủ vì kết nối DB còn phụ thuộc trình điều khiển, cấu hình, dịch vụ PostgreSQL, schema và quyền. Cần chạy kiểm thử tích hợp với đúng extra và môi trường đích, không coi test `/health` là bằng chứng truy cập DB thành công.

Với Poetry hoặc uv, thay đổi cần giữ nhất quán giữa `pyproject.toml` và lockfile tương ứng. Nếu khoảng phiên bản không đổi, một cập nhật có chủ đích có thể chỉ làm lockfile thay đổi; nếu mở rộng khoảng thì phải cập nhật cả khai báo. Với pip-tools, còn cần sinh lại các hồ sơ bị ràng buộc theo runtime. Duyệt cả các gói gián tiếp đổi theo FastAPI. Dựng môi trường sạch từ nguồn khai báo và kết quả khóa là cách phát hiện phụ thuộc chỉ tình cờ tồn tại trên máy cá nhân; sau đó chạy test và smoke test runtime thay vì sao chép `pip freeze` từ môi trường rộng.

</details>

## Câu hỏi tự kiểm tra

1. Một gói chỉ cung cấp executable khởi động máy chủ, không được mã ứng dụng nhập trực tiếp, có thể là runtime không? Vì sao?
2. Nhóm `test` khác extra `postgres` ở điểm nào khi người dùng cài wheel?
3. Vì sao đặt nhóm Poetry là optional không bảo đảm nó không ảnh hưởng đến quá trình giải khóa?
4. Với uv, `--group test` khác `--only-group test` như thế nào đối với mã ứng dụng và nhóm mặc định?
5. `--locked` khác `--frozen` ở điểm nào, và vì sao CI nên phát hiện khóa không khớp khai báo?
6. Vì sao cài wheel bằng pip hoặc chạy `pip check` thành công vẫn chưa chứng minh đã triển khai đúng tập phụ thuộc được kiểm thử?

### Đáp án gợi ý cho câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6</summary>

1. Có. Vai trò được quyết định bởi chức năng bản triển khai cần cung cấp; thiếu executable Uvicorn sẽ làm bước khởi động thất bại dù import endpoint vẫn thành công.
2. Nhóm `test` phục vụ công việc trong kho mã và không mặc nhiên được công bố thành tính năng cài đặt của wheel. Extra `postgres` được khai báo trong metadata để người cài yêu cầu tính năng ấy, chẳng hạn `catalog-api[postgres]`.
3. Optional điều khiển việc chọn cài nhóm. Trong mô hình Poetry trình bày ở bài, các nhóm vẫn phải tương thích khi giải phụ thuộc; không cài docs không xóa yêu cầu xung đột của docs khỏi mô hình khóa.
4. `--group test` chọn thêm test và vẫn giữ các nhóm mặc định nếu không loại chúng rõ ràng; `--only-group test` chỉ chọn nhóm ấy, bỏ dự án và runtime của nó. Test cần nhập ứng dụng thường cần runtime + test, nên dùng `--no-default-groups --group test` chứ không dùng only-group như một lối tắt.
5. `--locked` kiểm tra khóa còn khớp khai báo và báo lỗi nếu cần thay đổi; `--frozen` dùng khóa mà không xác minh đầy đủ sự khớp ấy. CI cần phát hiện khai báo mới chưa được khóa/duyệt để không kiểm thử một tập khác với ý định của thay đổi.
6. Metadata wheel thường chứa khoảng phiên bản, không áp đặt nguyên lockfile của kho mã; pip có thể giải ra tập khác. `pip check` chỉ xác nhận metadata phụ thuộc nhất quán, không kiểm tra endpoint, DB hay tác vụ nền. Cần cài đúng hồ sơ đã khóa trong môi trường sạch và chạy kiểm thử phù hợp.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi phụ thuộc được phân loại theo chức năng thực tế; executable vận hành và gói được nhập trực tiếp đã được khai báo đúng vai trò.
- [ ] Extra công bố tính năng tùy chọn; nhóm test/lint/docs không bị biến thành extras chỉ để tiện cho CI.
- [ ] Kho mã chỉ dùng một công cụ làm chủ khai báo và kết quả khóa; không duy trì các danh sách runtime độc lập dễ lệch nhau.
- [ ] Phiên bản Python, nền tảng đích và phiên bản công cụ quản lý/biên dịch được xác định cho từng hồ sơ CI và phát hành.
- [ ] Khai báo và khóa nhất quán; CI phát hiện khóa cũ, và diff cập nhật có xem cả phụ thuộc gián tiếp.
- [ ] Tùy chọn nhóm/extras của lệnh thực thi khớp bước đồng bộ; không vô tình đưa nhóm mặc định uv trở lại.
- [ ] Với pip-tools, runtime được biên dịch trước các hồ sơ có constraints, truyền đủ tệp cho `pip-sync`, rồi mới cài dự án.
- [ ] Môi trường runtime sạch khởi động được ứng dụng mà không dựa vào pytest, Ruff, MkDocs hoặc gói cài rời của máy cá nhân.
- [ ] Cấu hình có PostgreSQL đã được kiểm thử tích hợp với đúng driver/extra; test sức khỏe đơn giản không thay cho test DB.
- [ ] Wheel thật được kiểm tra trong môi trường sạch với hồ sơ runtime đã chấp nhận; cấu trúc `src/` không che lỗi thiếu mã hoặc tài nguyên.
- [ ] Bí mật kho gói không xuất hiện trong Git/lockfile, nguồn gói được kiểm soát và cache không thay thế bước đồng bộ.

## Ghi nhớ

Kết quả tốt không phải là có thật nhiều nhóm, mà là mỗi công việc có một tập phụ thuộc rõ ràng, tái tạo được và đã được kiểm chứng. Nhóm phụ thuộc chỉ phát huy tác dụng khi lệnh của lập trình viên, CI và quy trình phát hành cùng thực hiện đúng hợp đồng ấy.

## Tài liệu tham khảo

- [Poetry Documentation](https://python-poetry.org/docs/): Tra mục quản lý phụ thuộc và CLI để đối chiếu nhóm optional, `--with`, `--only`, `sync` và quy trình khóa của phiên bản dự án chọn.
- [uv Documentation](https://docs.astral.sh/uv/): Tra dependency groups, nhóm mặc định, extras, locking và hành vi đồng bộ của `uv sync`/`uv run`.
- [pip-tools Documentation](https://pip-tools.readthedocs.io/en/stable/): Tra quy trình `pip-compile`/`pip-sync`, layered requirements, constraints và giới hạn phụ thuộc môi trường biên dịch.
- [Python Packaging User Guide](https://packaging.python.org/): Tra đặc tả dependency groups, metadata `pyproject.toml`, optional dependencies và build-system để phân biệt nhóm công việc với yêu cầu được công bố trong gói.
