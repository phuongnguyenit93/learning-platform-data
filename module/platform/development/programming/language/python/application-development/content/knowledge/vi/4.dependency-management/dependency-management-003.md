# Cài đặt package với pip, extras và chế độ editable

> **Trọng tâm bài học:** chọn đúng trình thông dịch khi cài bằng `pip`, tách phụ thuộc nền khỏi extras và dùng editable đúng mục đích phát triển. **Nguyên tắc cốt lõi:** cài đặt thành công không chứng minh ứng dụng đã đầy đủ; phải kiểm chứng metadata, hành vi chạy và bản cài sạch không phụ thuộc checkout.

## Mục tiêu học tập

- Phân biệt tên distribution, tên import và tên console script để chẩn đoán đúng lỗi cài đặt.
- Viết lệnh cài thường, cài editable và chọn extras bằng `python -m pip` trong đúng môi trường.
- Thiết kế `pyproject.toml` tách phụ thuộc CLI bắt buộc, API tùy chọn và công cụ kiểm thử.
- Kiểm chứng tác động của sửa mã nguồn, sửa metadata và thay đổi ràng buộc phiên bản.
- Phát hiện phụ thuộc bị che bằng kiểm thử trên môi trường sạch và bản wheel không editable.

Trong một ứng dụng Python, “cài được thư viện” mới là bước đầu. Công cụ dòng lệnh phải dùng đúng môi trường; dịch vụ web phải có đủ máy chủ và trình điều khiển cơ sở dữ liệu; bộ kiểm thử không nên vô tình trở thành phụ thuộc bắt buộc của bản phát hành. `pip`, extras và chế độ editable giải quyết những phần khác nhau của bài toán đó.

Bài học này hướng dẫn cách cài đặt package có chủ đích, tổ chức các khả năng tùy chọn của một ứng dụng, và phát triển mã nguồn mà không phải cài lại sau mỗi lần sửa. Các ví dụ chạy trong một shell kiểu POSIX, ở thư mục gốc dự án. Dự án minh họa chọn Python 3.11 trở lên; các khoảng phiên bản trong ví dụ là yêu cầu minh họa, không phải tuyên bố về phiên bản mới nhất.

## 1. Mô hình cần hiểu trước khi gõ lệnh

### `pip` cài distribution, Python import module

Một **distribution package** là đơn vị được phát hành và cài đặt, có tên, phiên bản, metadata và danh sách phụ thuộc. Một **import package/module** là tên mã Python sử dụng trong câu lệnh `import`. Hai tên này không bắt buộc giống nhau.

Ví dụ, ứng dụng có thể được phát hành dưới tên `mini-notes`, nhưng mã được import là `mini_notes`:

```bash
python -m pip install mini-notes
```

```python
import mini_notes
```

Trong bài học, `mini-notes` là dự án do người học tự tạo, **không phải yêu cầu tải một package cùng tên trên kho công cộng**. Ta sẽ cài nó từ thư mục hiện tại bằng `.`.

### `pip` thuộc về một trình thông dịch cụ thể

Lệnh `pip` trên `PATH` có thể không thuộc về lệnh `python` mà ứng dụng đang chạy. Cách gọi ưu tiên là:

```bash
python -m pip --version
```

Nghĩa của câu lệnh là “dùng module `pip` của chính trình thông dịch `python` này”. Khi IDE, máy chủ web hoặc tác vụ nền chạy bằng một Python khác, package vừa cài có thể không được nhìn thấy.

### Phụ thuộc trực tiếp và phụ thuộc bắc cầu

- **Phụ thuộc trực tiếp**: ứng dụng chủ động yêu cầu, chẳng hạn `click` để xây dựng CLI.
- **Phụ thuộc bắc cầu**: package được một phụ thuộc khác yêu cầu. Chẳng hạn framework web có thể cần thêm các thư viện phục vụ xác thực dữ liệu hoặc giao thức máy chủ.

`pip` đọc metadata và tìm một tập phiên bản thỏa mãn các yêu cầu liên quan trong thao tác cài đặt. Nó không chỉ tải đúng những tên người dùng gõ. Vì thế, một lệnh cài một package có thể thêm nhiều distribution vào môi trường.

### Wheel và mã nguồn

| Nguồn cài | Điều thường xảy ra |
|---|---|
| Wheel, tệp `.whl` | Cài bản phân phối đã được dựng theo định dạng wheel; phần mở rộng native, nếu có, phải tương thích môi trường |
| Source distribution, thường là `.tar.gz` | Chuẩn bị môi trường dựng và dựng wheel trước khi cài; có thể cần compiler, thư viện hệ thống hoặc công cụ bên ngoài Python |
| Thư mục dự án chứa `pyproject.toml` | Dùng build backend của dự án để chuẩn bị metadata và tạo bản cài đặt |
| Thư mục dự án với `-e` | Nhờ build backend tạo bản cài editable để mã Python có thể được lấy từ cây nguồn đang phát triển |

Môi trường dựng tạm do `pip` tạo không thay thế môi trường ảo dùng chạy ứng dụng. Phụ thuộc dựng như `setuptools` và phụ thuộc lúc chạy như `click` có hai vai trò khác nhau.

### Luồng chọn và kiểm chứng bản cài

```mermaid
flowchart TD
    A["Chọn Python trong môi trường ảo"] --> B["Đọc metadata và chọn extras cần dùng"]
    B --> C["Giải phụ thuộc cùng ràng buộc phiên bản"]
    C --> D{"Các yêu cầu có tương thích?"}
    D -->|Không| E["Đọc nguyên nhân và sửa yêu cầu hoặc nguồn"]
    E --> C
    D -->|Có| F{"Mục đích của bản cài?"}
    F -->|Phát triển| G["Cài editable từ cây nguồn"]
    F -->|Phát hành| H["Cài wheel trong môi trường sạch"]
    G --> I["Kiểm tra metadata và chạy kiểm thử chức năng"]
    H --> I
    I --> J["Xác minh CLI và đường đi API đã chọn"]
```

Hai nhánh cùng cần kiểm thử nhưng chứng minh hai điều khác nhau: editable hỗ trợ vòng lặp sửa mã, còn cài wheel kiểm tra artifact thực sự được giao. Extras được chọn trước khi giải phụ thuộc, không phải thao tác tự bật máy chủ sau khi cài.

## 2. Bắt đầu bằng đúng môi trường

Tạo môi trường riêng cho ứng dụng:

```bash
python3 -m venv .venv
source .venv/bin/activate
python --version
python -m pip --version
```

Kiểm tra đường dẫn trình thông dịch nếu có nhiều bản Python:

```bash
python -c "import sys; print(sys.executable)"
```

Kết quả phải trỏ vào môi trường dự định sử dụng. Đường dẫn hiển thị bởi `python -m pip --version` cũng phải phù hợp với môi trường đó. Kích hoạt môi trường chỉ thay đổi cách shell tìm lệnh; nó không tự cấu hình trình thông dịch của IDE, tác vụ định kỳ hay dịch vụ nền.

Có thể bỏ bước kích hoạt và gọi trực tiếp:

```bash
.venv/bin/python -m pip --version
```

Đây là cách hữu ích trong script triển khai: chọn trình thông dịch rõ ràng thay vì phụ thuộc trạng thái shell.

Không dùng `sudo pip install` để xử lý lỗi thiếu quyền trong dự án. Cài package vào Python do hệ điều hành quản lý có thể làm hỏng các chương trình hệ thống hoặc bị chặn bởi cơ chế môi trường được quản lý bên ngoài. Hãy dùng môi trường ảo hoặc cách cài đặt được nền tảng triển khai quy định.

## 3. Cài đặt cơ bản và chọn phiên bản

### Từ kho package được cấu hình

```bash
python -m pip install requests
```

Nếu môi trường chưa có bản phù hợp, `pip` tìm ứng viên tương thích theo cấu hình kho và metadata của package. Nếu bản đang cài đã đáp ứng yêu cầu, một lệnh `install` thông thường có thể giữ nguyên nó. Đừng dùng lệnh không ràng buộc phiên bản để kết luận rằng đã cập nhật lên bản mới nhất.

Các dạng yêu cầu thường dùng:

```bash
# Một phiên bản cụ thể
python -m pip install "requests==2.32.3"

# Một khoảng chấp nhận được
python -m pip install "requests>=2.31,<3"

# Nhánh tương thích theo quy tắc compatible release
python -m pip install "requests~=2.32.0"
```

`~=2.32.0` tương đương với `>=2.32.0,==2.32.*`: cho phép các bản vá trong nhánh 2.32 nhưng không sang 2.33. Cần phân biệt với `~=2.32`, có phạm vi rộng hơn: `>=2.32,==2.*`.

Dấu ngoặc kép trong lệnh shell bảo vệ các ký tự như `<`, `>` và `[]` khỏi cách diễn giải của shell. Chúng không phải một phần của tên package.

Chọn phiên bản còn phụ thuộc vào:

- Phiên bản Python mà package hỗ trợ.
- Hệ điều hành, kiến trúc CPU và khả năng tương thích của wheel.
- Yêu cầu của các package khác.
- Kho package, bản bị thu hồi hoặc các điều kiện phân phối.

Một phiên bản tồn tại trên kho không đồng nghĩa với việc mọi môi trường đều cài được nó.

### Nâng cấp có chủ đích

```bash
python -m pip install --upgrade "requests>=2.31,<3"
```

Lệnh này cho phép nâng `requests` trong phạm vi đã nêu. Với chiến lược nâng cấp mặc định `only-if-needed`, các phụ thuộc của nó chỉ được nâng khi cần để đáp ứng yêu cầu. Nâng package cấp trên không có nghĩa mọi package bắc cầu đều được nâng lên phiên bản mới nhất.

Việc dùng `--upgrade-strategy eager` thay đổi phạm vi nâng cấp phụ thuộc, nên không thêm tùy tiện vào quy trình chỉ vì muốn “làm mới môi trường”. Sau thay đổi, cần chạy kiểm thử ứng dụng và rà soát tập phiên bản đã cài.

### Cài nhiều yêu cầu trong cùng thao tác

```bash
python -m pip install "requests>=2.31,<3" "click>=8.1,<9"
```

Khai báo cùng nhau giúp bộ giải phụ thuộc nhìn thấy các yêu cầu liên quan trong một lần. Khi dự án lớn hơn, hãy đặt yêu cầu trực tiếp vào metadata dự án thay vì tích lũy các lệnh cài thủ công không được ghi nhận.

### Từ thư mục hoặc wheel

```bash
# Đứng tại gốc dự án chứa pyproject.toml
python -m pip install .

# Cài một wheel đã được nhóm dựng và cung cấp
python -m pip install ./dist/mini_notes-0.1.0-py3-none-any.whl
```

Cài từ thư mục theo cách thông thường thường tạo và cài một wheel. Mã cài đặt được tách khỏi cây nguồn; thay đổi tệp `.py` ở thư mục dự án không tự cập nhật bản đã cài. Đây là khác biệt chính so với editable.

## 4. Extras: chọn thêm khả năng, không thay package nền

Extra là một tên nhóm **phụ thuộc tùy chọn được tác giả package khai báo**. Cú pháp yêu cầu:

```text
Tên-distribution[tên-extra]
```

Ví dụ tổng quát:

```bash
python -m pip install "some-application[api]"
python -m pip install "some-application[api,postgres]"
```

Hai dòng trên là mẫu cú pháp, không phải package của bài thực hành. Chỉ chọn tên extra có trong metadata hoặc tài liệu của distribution đó.

Có ba điểm dễ hiểu sai:

1. **Extra luôn bổ sung vào package nền.** `app[api]` nghĩa là cài `app`, phụ thuộc bắt buộc của `app`, và phụ thuộc thêm cho `api`.
2. **Nhiều extra được hợp lại.** `app[api,test]` không phải chọn một trong hai. Mọi ràng buộc phiên bản trong tập hợp vẫn phải tương thích với nhau.
3. **Extra không phải cờ bật tính năng lúc chạy.** `pip` không tự sửa cấu hình ứng dụng hoặc tạo một biến `API_ENABLED`. Mã ứng dụng vẫn phải cung cấp và gọi đúng tính năng.

Extra cũng không phải bản sao riêng của package và không tạo môi trường riêng. Một môi trường thường chỉ có một phiên bản được cài cho mỗi distribution; hai extra yêu cầu hai phiên bản không tương thích của cùng distribution sẽ tạo xung đột.

### Extra không tự loại bỏ các gói đã cài

Nếu đã cài `app[api]`, rồi chạy:

```bash
python -m pip install app
```

các thư viện phục vụ API đã có thường vẫn còn trong môi trường. Cài package nền không phải thao tác “tắt extra”. Tương tự, gỡ `app` bằng `pip uninstall` không tự dọn toàn bộ phụ thuộc bắc cầu từng được cài cùng nó.

Khi cần chứng minh một tập phụ thuộc tối thiểu hoặc chuẩn bị bản triển khai sạch, cách rõ ràng nhất là tạo môi trường mới và chỉ cài các yêu cầu cần thiết.

## 5. Sản phẩm mẫu: `mini-notes` từ mã nguồn đến CLI và API

**Kịch bản:** nhóm cần một bản mẫu `mini-notes` phiên bản `0.1.0`, dùng Python 3.11 trở lên. Người dùng CLI nhận lời chào theo `--name`; người dùng API nhận JSON từ `/health`; người phát triển có thêm kiểm thử. Đây là lát cắt kiểm chứng cài đặt của ứng dụng ghi chú, chưa triển khai lưu ghi chú hay cơ sở dữ liệu. Đầu ra nghiệm thu là CLI in `Xin chào, Mai!`, một kiểm thử CLI đạt và API trả `{"status":"ok"}` khi chọn extra `api`.

Tạo đủ năm tệp dưới đây, trong đó `__init__.py` rỗng và tệp kiểm thử được trình bày ở cuối mục. Không cần phát hành lên kho công cộng. Cấu trúc:

```text
mini-notes/
├── pyproject.toml
├── src/
│   └── mini_notes/
│       ├── __init__.py
│       ├── cli.py
│       └── api.py
└── tests/
    └── test_cli.py
```

Nội dung `pyproject.toml`:

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "mini-notes"
version = "0.1.0"
description = "CLI ghi chú nhỏ, có API tùy chọn"
requires-python = ">=3.11"
dependencies = [
    "click>=8.1,<9",
]

[project.optional-dependencies]
api = [
    "fastapi>=0.110,<1",
    "uvicorn>=0.29,<1",
]
test = [
    "pytest>=8,<9",
]

[project.scripts]
mini-notes = "mini_notes.cli:main"

[tool.setuptools.packages.find]
where = ["src"]
```

Ý nghĩa các phần:

| Phần | Vai trò |
|---|---|
| `[build-system]` | Chỉ định backend và công cụ cần để dựng distribution |
| `[project].dependencies` | Phụ thuộc lúc chạy luôn đi kèm distribution |
| `[project.optional-dependencies].api` | Các phụ thuộc thêm khi người dùng chọn `[api]` |
| `[project.optional-dependencies].test` | Các phụ thuộc thêm khi chọn `[test]` |
| `[project.scripts]` | Khai báo lệnh CLI được trình cài đặt tạo trong môi trường |
| `[tool.setuptools.packages.find]` | Chỉ cho backend biết mã package nằm dưới `src` |

Không đưa `pytest` vào phụ thuộc bắt buộc chỉ vì nhóm phát triển thường xuyên chạy kiểm thử. Ngược lại, thư viện được CLI luôn import, như `click`, không được giấu trong extra `test` hoặc `api`.

Ở đây nhóm `test` được công bố dưới dạng extra nên nó trở thành một phần metadata của distribution. Không phải mọi nhóm phụ thuộc phát triển của mọi công cụ đều là extra; cú pháp `.[test]` chỉ có ý nghĩa vì dự án thực sự khai báo nó trong `[project.optional-dependencies]`.

### Mã CLI tối thiểu

Tệp `src/mini_notes/__init__.py` có thể để rỗng. Nội dung `src/mini_notes/cli.py`:

```python
import click


@click.command()
@click.option("--name", default="bạn", show_default=True)
def main(name: str) -> None:
    """Chạy lời chào để kiểm tra bản cài đặt CLI."""
    click.echo(f"Xin chào, {name}!")


if __name__ == "__main__":
    main()
```

Distribution tên `mini-notes`, import package tên `mini_notes`, còn lệnh console tên `mini-notes`. Lệnh console không xuất hiện chỉ vì có tệp `cli.py`; nó được tạo từ khai báo `[project.scripts]` trong quá trình cài.

### Giữ API thật sự tùy chọn

Nội dung `src/mini_notes/api.py`:

```python
try:
    from fastapi import FastAPI
except ModuleNotFoundError as exc:
    if exc.name != "fastapi":
        raise
    raise RuntimeError(
        "Chưa có phụ thuộc API. "
        "Trong môi trường phát triển, chạy: "
        "python -m pip install -e '.[api]'"
    ) from exc


app = FastAPI()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
```

CLI không import `api` nên vẫn dùng được khi chỉ cài package nền. Chỉ khi gọi chức năng API mới cần FastAPI. Kiểm tra `exc.name` tránh biến một lỗi thiếu phụ thuộc khác bên trong FastAPI thành thông báo sai rằng chỉ cần cài extra.

Thông báo trên hướng tới người phát triển đang đứng ở gốc dự án. Với ứng dụng đã phát hành, hướng dẫn cho người dùng phải là tên distribution hoặc wheel tương ứng, không phải `.` trên một thư mục bất kỳ.

`uvicorn` được khai báo vì cần máy chủ ASGI để chạy API. Cài framework web không tự tạo tiến trình phục vụ HTTP, và editable không thay cho cấu hình máy chủ. Tương tự, một ứng dụng có cơ sở dữ liệu hoặc tác vụ nền phải khai báo driver và thư viện hàng đợi ở nhóm phù hợp; cài package không tự tạo database, broker hay cấu hình kết nối.

### Kiểm thử và chạy kịch bản đầu-cuối

Nội dung `tests/test_cli.py`:

```python
from click.testing import CliRunner

from mini_notes.cli import main


def test_cli_greets_name() -> None:
    result = CliRunner().invoke(main, ["--name", "Mai"])

    assert result.exit_code == 0
    assert result.output == "Xin chào, Mai!\n"
```

Đứng ở gốc `mini-notes`, dùng một môi trường mới để không mượn thư viện từ tác vụ cũ:

```bash
python3 -m venv .venv-case
.venv-case/bin/python -m pip install -e ".[api,test]"
.venv-case/bin/python -m pip check
.venv-case/bin/python -m pytest
.venv-case/bin/mini-notes --name Mai
.venv-case/bin/python -m uvicorn mini_notes.api:app --host 127.0.0.1 --port 8000
```

Kỳ vọng: `pip check` không báo yêu cầu hỏng, kiểm thử duy nhất đạt, CLI in lời chào như dữ kiện. Khi máy chủ đã chạy, mở `http://127.0.0.1:8000/health` bằng trình duyệt và kiểm tra JSON `{"status":"ok"}`; dừng máy chủ bằng `Ctrl+C`. Nếu cổng 8000 đang dùng, chọn `--port 8001` và truy cập đúng cổng mới, không dừng tiến trình khác tùy tiện. Mục 9 tiếp tục kiểm chứng cùng sản phẩm dưới dạng wheel không editable trước khi phát hành.

**Phân tích thiết kế:**

1. `click` nằm trong phụ thuộc nền vì mọi lần chạy CLI đều import nó; FastAPI và Uvicorn nằm trong extra `api` để bản CLI không kéo theo toàn bộ dịch vụ web.
2. Bố cục `src` cùng khai báo tìm package giúp phân biệt checkout với mã đã cài. Nhờ đó kiểm tra wheel ít dễ vượt qua nhờ import nhầm từ gốc dự án.
3. Console script trỏ đến `main` tạo giao diện khởi động rõ ràng; sửa entry point là sửa metadata nên phải cài lại, khác với sửa thân hàm trong editable.
4. Chỉ bắt lỗi thiếu đúng module `fastapi` để hướng dẫn cài extra. Các lỗi phụ thuộc lồng bên trong vẫn được phát ra đúng nguyên nhân, không bị che bằng một thông báo chung.

**Nhánh ngoại lệ bắt buộc:** trong một môi trường mới khác chỉ cài `python -m pip install .`, CLI phải chạy được nhưng `python -c "from mini_notes.api import app"` phải báo thông điệp thiếu phụ thuộc API. Cài `python -m pip install ".[api]"` ở gốc dự án rồi thử lại: import thành công và có thể chạy Uvicorn. Nếu CLI cũng lỗi khi không chọn extra thì đường import nền đang phụ thuộc nhầm vào API; sửa đường import thay vì bắt mọi người cài extra. Trường hợp này chỉ có ý nghĩa trong môi trường sạch, vì package API còn sót lại có thể che lỗi.

## 6. Cài thường và cài editable

### Cài thường: gần với cách sử dụng bản phát hành

Ở gốc dự án:

```bash
python -m pip install .
mini-notes --name Phuong
```

Kết quả mong đợi của CLI:

```text
Xin chào, Phuong!
```

Cách cài này phù hợp để thử xem một bản được đóng gói có chạy được hay không. Sau khi sửa `src/mini_notes/cli.py`, hãy cài lại để cập nhật bản cài thường. Không trông chờ mọi thay đổi ở thư mục nguồn tự xuất hiện trong `site-packages`.

### Editable: để phát triển mã nguồn

Trong môi trường phát triển, dùng:

```bash
python -m pip install -e .
```

`-e` là dạng ngắn của `--editable`. Với dự án hiện đại có build backend hỗ trợ cơ chế editable theo PEP 660, `pip` phối hợp với backend để tạo một bản cài tham chiếu đến mã nguồn dự án. Backend có thể dùng tệp đường dẫn, import hook hoặc cơ chế khác; không nên mặc định rằng editable luôn là một symlink hay luôn không tạo wheel.

Sau khi cài editable, sửa phần lời chào trong `cli.py` rồi chạy lại `mini-notes`. Mã Python mới thường được dùng ngay mà không cài lại package.

“Ngay” ở đây là khi tiến trình import lại mã. Một tiến trình web đã chạy, notebook đã import module hoặc worker nền sống lâu có thể vẫn giữ module và trạng thái cũ trong bộ nhớ. Hãy khởi động lại tiến trình hoặc dùng cơ chế reload dành cho phát triển. Editable không phải hệ thống tự reload.

### Editable cùng extras

```bash
python -m pip install -e ".[api,test]"
```

Phân tách cú pháp:

- `-e`: cài dự án mục tiêu ở chế độ editable.
- `.`: dự án tại thư mục hiện tại.
- `[api,test]`: thêm phụ thuộc của hai extra.
- Dấu ngoặc kép: bảo vệ chuỗi yêu cầu khỏi shell.

Các thư viện như `click`, `fastapi`, `uvicorn` và `pytest` vẫn được cài theo cách thông thường. `-e` không tự làm cho mọi phụ thuộc trở thành editable.

Muốn phát triển thêm một thư viện nội bộ, phải trỏ rõ đến cây nguồn của thư viện đó trong môi trường phù hợp. Không sửa trực tiếp mã trong `site-packages` rồi coi đó là thay đổi đã được quản lý trong dự án.

### Khi nào phải cài lại?

| Thay đổi | Hành động phù hợp |
|---|---|
| Sửa thân hàm Python trong package đang editable | Thường không phải cài lại; chạy tiến trình mới hoặc reload khi phù hợp |
| Thêm/sửa phụ thuộc trong `pyproject.toml` | Chạy lại lệnh cài với đúng extras cần dùng |
| Đổi version, tên dự án hoặc metadata | Cài lại để metadata của môi trường được cập nhật |
| Thêm, đổi tên hoặc đổi đích console script | Cài lại để tạo lại entry point |
| Thêm package, thay bố cục `src` hoặc quy tắc tìm package | Có thể cần cài lại; hành vi phụ thuộc backend, cần xác minh bản cài |
| Sửa extension C/C++ hoặc mã cần bước sinh/build | Thực hiện lại bước build cần thiết; editable không tự biên dịch mọi thứ |
| Thay package data, template hoặc tài nguyên cần đóng gói | Kiểm tra backend và dựng lại bản phân phối để xác minh tài nguyên thật sự được đưa vào |
| Di chuyển hoặc xóa thư mục nguồn | Bản editable có thể hỏng; cài lại từ đường dẫn hợp lệ |

Không dùng editable để che một lỗi đóng gói. Một tệp có thể đọc được trong checkout nhưng không có trong wheel phát hành.

## 7. Quy trình phát triển có kiểm chứng

Với dự án minh họa đã tạo đủ tệp, trong môi trường phát triển chạy:

```bash
python -m pip install -e ".[api,test]"
python -m pip check
python -m pip show mini-notes
```

`pip check` kiểm tra các yêu cầu phụ thuộc được khai báo trong metadata của những distribution đã cài. Kết quả tốt thường là:

```text
No broken requirements found.
```

Điều này không chứng minh mã ứng dụng đúng, mọi API đều tương thích hoặc mọi extra mong muốn đã được chọn. Nó là một bước kiểm tra metadata, không thay thế kiểm thử.

### Xác minh import đang đến từ đâu

```bash
python -c "import mini_notes; print(mini_notes.__file__)"
python -c "from importlib.metadata import version; print(version('mini-notes'))"
```

Với backend và cấu hình của ví dụ, đường dẫn import dự kiến nằm dưới `src/mini_notes` của checkout. `version()` đọc phiên bản distribution từ metadata cài đặt, không suy ra phiên bản từ nội dung tệp Python. Vì thế sửa `version` trong `pyproject.toml` mà chưa cài lại có thể chưa đổi kết quả lệnh thứ hai.

Đường dẫn từ `__file__` là công cụ chẩn đoán cho package cụ thể này, không phải giả định đúng cho mọi kiểu package trong Python, chẳng hạn namespace package.

### Kiểm thử CLI

Tệp `tests/test_cli.py` ở mục Sản phẩm mẫu kiểm tra cả mã thoát và đúng nội dung lời chào bằng `CliRunner`, không cần mở một shell con. Bộ kiểm thử này chạy trên bản cài của môi trường hiện tại.

Chạy:

```bash
python -m pytest
mini-notes --name Mai
```

Nếu đã sửa câu chào để thử editable, hãy đưa mã về phiên bản tương ứng hoặc sửa kỳ vọng của kiểm thử có chủ đích. Không coi một kiểm thử thất bại vì kỳ vọng cũ là bằng chứng rằng editable không hoạt động.

### Chạy API ở môi trường phát triển

```bash
python -m uvicorn mini_notes.api:app --reload
```

Đây là máy chủ ASGI dùng cho phát triển. `--reload` theo dõi thay đổi theo cấu hình của Uvicorn và khởi động lại tiến trình ứng dụng khi cần; đó là chức năng khác với editable. Với bố cục hoặc thư mục làm việc khác, cần kiểm tra thư mục nào thực sự được theo dõi.

Endpoint `/health` ở cổng mặc định của máy chủ trả về dữ liệu:

```json
{"status":"ok"}
```

Dừng bằng `Ctrl+C`. Không mang nguyên cấu hình `--reload` này sang triển khai thật. Việc chọn số worker, giám sát tiến trình, cấu hình mạng và bí mật kết nối là công việc triển khai riêng.

## 8. Tệp requirements, constraints và trạng thái môi trường

### Requirements: yêu cầu cần cài

Tệp requirements là đầu vào cho `pip`, dùng khi muốn lưu các yêu cầu hoặc tùy chọn cài đặt trong một tệp. Ví dụ `requirements-dev.txt` ở gốc dự án:

```text
-e .[api,test]
```

Chạy từ gốc dự án:

```bash
python -m pip install -r requirements-dev.txt
```

Trong tệp này không đặt dấu ngoặc kép quanh toàn bộ dòng như trong shell. Shell không phân tích nội dung từng dòng của requirements. Đường dẫn `.` trong dòng editable phải được sử dụng với thư mục làm việc phù hợp; đừng giả định rằng mọi đường dẫn tương đối tự chuyển sang vị trí của tệp requirements.

Trong dự án đã khai báo phụ thuộc trực tiếp ở `pyproject.toml`, requirements phát triển có thể chỉ làm nhiệm vụ chọn chính dự án cùng các extras. Tránh chép lại một danh sách phụ thuộc trực tiếp ở nhiều nơi rồi để chúng lệch nhau.

### Constraints: giới hạn ứng viên, không yêu cầu cài thêm

Giả sử nhóm chưa xác minh CLI với Click 8.3 trở lên. Tệp `constraints.txt` có thể chứa một giới hạn tạm thời:

```text
click<8.3
```

Áp dụng:

```bash
python -m pip install -e ".[api,test]" -c constraints.txt
```

Lúc này `click` phải thỏa mãn cả `>=8.1,<9` trong dự án và `<8.3` trong constraints. Constraints không ghi đè yêu cầu thành một phiên bản bất chấp xung đột. Nếu không có giao giữa các ràng buộc, thao tác giải phụ thuộc thất bại.

Nếu một package chỉ xuất hiện trong constraints mà không được yêu cầu trực tiếp hoặc bắc cầu, `pip` không cài package đó chỉ vì dòng constraint tồn tại. Đây là khác biệt cốt lõi giữa `-r` và `-c`.

Giới hạn ví dụ trên cần có lý do và thời điểm rà soát trong quy trình thật. Không sao chép các mức chặn phiên bản tùy ý vào dự án chỉ vì thấy chúng trong tài liệu.

### `pip freeze` không phải toàn bộ câu chuyện khóa phụ thuộc

Để xem trạng thái môi trường:

```bash
python -m pip list
python -m pip freeze
```

`pip list` thuận tiện cho việc xem package và phiên bản. `pip freeze` xuất nhiều distribution đã cài theo định dạng yêu cầu và có thể biểu diễn package editable bằng tham chiếu đến nguồn cài. Nó không tự phân loại đầy đủ phụ thuộc trực tiếp/bắc cầu hay giải thích lý do lựa chọn phiên bản.

Đừng mặc định đầu ra `pip freeze` là một lockfile độc lập nền tảng, có hash và có thể dùng nguyên xi ở mọi máy. Các hạn chế có thể gồm:

- Đường dẫn editable chỉ tồn tại trên máy phát triển.
- Package phụ thuộc vào hệ điều hành hoặc phiên bản Python.
- Một số thành phần công cụ có thể bị loại khỏi đầu ra mặc định.
- Không tự bảo đảm hash của mọi artifact.
- Không ghi thay cho metadata mục đích của từng extra.

Phân biệt ba thứ: **ý định của dự án** trong metadata, **tập phiên bản được chọn cho một mục tiêu triển khai**, và **những gì tình cờ đang có trong môi trường hiện tại**. Khi dự án có quy trình khóa phụ thuộc, cần dùng đúng công cụ và định dạng nhóm đã chọn, đồng thời kiểm tra cài lại trên môi trường sạch.

## 9. Từ editable tới bản cài dùng để phát hành

Một ứng dụng chạy được trong editable chưa chứng minh wheel phát hành đầy đủ. Trước phát hành, nên có ít nhất một kiểm tra với bản cài không editable trong môi trường sạch.

### Dựng wheel

Ở môi trường phát triển, cài công cụ dựng và tạo wheel:

```bash
python -m pip install build
python -m build --wheel
```

Với cấu hình ví dụ, wheel dự kiến có dạng:

```text
dist/mini_notes-0.1.0-py3-none-any.whl
```

Tên wheel dùng dấu gạch dưới cho tên distribution đã chuẩn hóa. Các tag `py3-none-any` phù hợp với ví dụ Python thuần này; không suy ra rằng package có extension native cũng luôn tạo wheel độc lập nền tảng như vậy.

Công cụ `build` phục vụ quá trình dựng, không vì thế trở thành phụ thuộc lúc chạy của ứng dụng. Môi trường dựng cũng có phụ thuộc riêng cần quản lý nếu yêu cầu tái lập bản dựng nghiêm ngặt.

### Cài wheel vào môi trường sạch

Tạo môi trường kiểm tra phát hành riêng, vẫn đứng tại gốc dự án:

```bash
python3 -m venv .venv-release
.venv-release/bin/python -m pip install \
  "./dist/mini_notes-0.1.0-py3-none-any.whl[api]"
.venv-release/bin/python -m pip check
.venv-release/bin/mini-notes --name Mai
```

Phần `[api]` chọn các phụ thuộc tùy chọn từ metadata trong wheel. Nếu không cần dịch vụ web, cài wheel không có phần đó. Khi triển khai từ kho nội bộ, nguyên tắc tương tự là chọn đúng phiên bản distribution và đúng extras của vai trò chạy: CLI, web, worker nền hoặc vai trò khác.

Trong kiểm tra phát hành cần xác minh:

- Lệnh console được tạo và chạy đúng bằng môi trường mới.
- Import đến từ bản cài trong môi trường phát hành, không phải cây nguồn được thêm qua `PYTHONPATH` hoặc cấu hình IDE.
- Tài nguyên mà ứng dụng cần có trong artifact.
- Đường đi sử dụng API hoạt động khi đã chọn extra `api`.
- CLI nền hoạt động trong một môi trường khác chỉ cài wheel nền, không vô tình mượn thư viện từ extra.

Bố cục `src` giúp giảm khả năng import tình cờ trực tiếp từ gốc checkout, nhưng vẫn phải kiểm soát cách chạy test và biến môi trường. Với dự án thật, hãy thử artifact ở thư mục hoặc môi trường không thể dựa vào checkout phát triển.

Không dùng thư mục nguồn trên laptop làm phụ thuộc bắt buộc của dịch vụ triển khai. Bản triển khai nên dùng artifact hoặc nguồn được xác định rõ, có thể tái tạo và đã được kiểm thử. Editable chủ yếu phục vụ vòng lặp phát triển.

## Lỗi thường gặp và cách sửa

### Package báo cài thành công nhưng import thất bại

Kiểm tra theo thứ tự:

```bash
python -c "import sys; print(sys.executable)"
python -m pip --version
python -m pip show mini-notes
python -c "import mini_notes; print(mini_notes.__file__)"
```

Các nguyên nhân thường gặp là sai trình thông dịch, nhầm tên distribution với tên import, metadata không tìm thấy package do cấu hình `src`, hoặc IDE dùng môi trường khác. Không xử lý bằng cách liên tục cài cùng package vào Python hệ thống và nhiều môi trường khác nhau.

**Sửa cụ thể:** chọn Python của `.venv` cho cả IDE và lệnh chạy; cài bằng `.venv/bin/python -m pip install .` rồi import `mini_notes`, không phải `mini-notes`. Nếu đường dẫn vẫn sai, sửa cấu hình tìm package trước khi cài lại.

### Không nhận ra console script

Nếu `mini-notes` báo không tìm thấy:

Nguyên nhân thường là thư mục lệnh không nằm trên `PATH` hoặc console script mới chưa được cài vào môi trường; hậu quả là package có thể import được nhưng người dùng không khởi động được CLI. Cách sửa theo thứ tự:

1. Xác minh môi trường hiện tại có cài distribution.
2. Kiểm tra shell đang dùng đúng môi trường và thư mục lệnh của môi trường có trên `PATH`.
3. Nếu vừa thêm `[project.scripts]`, cài lại dự án.
4. Thử `.venv/bin/mini-notes` trong môi trường ví dụ để phân biệt lỗi `PATH` với lỗi cài đặt.

Việc chạy được `python -m mini_notes.cli` không chứng minh console script đã được tạo đúng; hai cách gọi có đường đi khởi động khác nhau.

### Không tìm thấy phiên bản phù hợp

Thông báo dạng `No matching distribution found` có thể do sai tên, sai kho, khoảng phiên bản rỗng, yêu cầu Python không tương thích hoặc không có bản phân phối phù hợp với môi trường. Đọc những dòng báo phiên bản bị bỏ qua và lý do, thay vì chỉ nhìn dòng lỗi cuối.

**Sửa cụ thể:** đối chiếu `python --version` với `requires-python`, kiểm tra đúng tên distribution và kho được cấu hình, rồi chọn phiên bản package có artifact tương thích từ nguồn đã xác minh. Nếu dự án thực sự yêu cầu Python mới hơn, tạo môi trường bằng Python đáp ứng yêu cầu thay vì gỡ giới hạn trong metadata để ép cài; nếu tên hoặc nguồn sai, sửa chính đầu vào đó rồi cài lại.

### Xung đột phụ thuộc

Giả sử ứng dụng yêu cầu:

```text
client-lib>=2,<3
```

nhưng một plugin bắt buộc yêu cầu:

```text
client-lib<2
```

Không có phiên bản nào thỏa cả hai. Thêm một constraint hoặc ép cài một phiên bản không thể tạo ra giao của hai khoảng rỗng. Cần chọn phiên bản plugin khác, thay đổi thiết kế tích hợp hoặc kiểm chứng và cập nhật yêu cầu của chính phần mềm do nhóm sở hữu.

Không dùng `--no-deps` như mẹo sửa xung đột. Cờ đó bỏ qua cài phụ thuộc, không làm các API không tương thích trở nên tương thích. Sau khi thay đổi yêu cầu, giải lại trong môi trường sạch rồi chạy `pip check` và bộ kiểm thử.

### Cài extra nhưng chức năng vẫn thiếu

Ví dụ sai: gõ `python -m pip install ".[appi]"` thay vì extra `api` đã khai báo. Tên nhóm sai có thể chỉ tạo cảnh báo, để lại bản nền không có máy chủ/API; sửa thành `python -m pip install ".[api]"`, đọc lại log và thử khởi động API trong cùng môi trường. Khi tên đã đúng, kiểm tra thêm các nguyên nhân sau:

- Xác minh tên extra có thực sự được khai báo. Một tên extra không tồn tại có thể chỉ dẫn đến cảnh báo trong quá trình cài, nên không chỉ dựa vào mã thoát để kết luận tính năng đã sẵn sàng.
- Phân biệt thư viện Python với hạ tầng bên ngoài: driver cơ sở dữ liệu không tạo máy chủ database.
- Kiểm tra tiến trình ứng dụng đã được khởi động lại với đúng môi trường chưa.
- Kiểm tra mã có vô tình import phụ thuộc tùy chọn ngay ở đường đi nền hay không.

### Lỗi khi dựng wheel hoặc editable

Nếu log báo thiếu compiler, header hoặc thư viện hệ thống, có thể package đang phải dựng từ source vì không có wheel phù hợp. Đọc tên package đang thất bại: nó có thể là phụ thuộc bắc cầu chứ không phải ứng dụng chính.

**Sửa cụ thể:** chọn wheel tương thích từ nguồn đã xác minh nếu có; nếu cần dựng từ source, cung cấp compiler và thư viện phát triển theo tài liệu của đúng package trên nền tảng đang dùng, rồi cài lại. Không đổi đuôi hoặc ép dùng một wheel sai nền tảng.

Nếu backend không hỗ trợ editable, cần xem cấu hình `[build-system]`, khả năng backend và các phiên bản công cụ phù hợp. Đừng thêm thủ công đường dẫn vào `sys.path` rồi coi là đã hoàn thành cài đặt. Cũng không tắt build isolation ngay chỉ để bỏ qua lỗi; thao tác đó chuyển trách nhiệm cung cấp đầy đủ phụ thuộc dựng sang môi trường hiện tại và có thể che một khai báo thiếu.

## 10. An toàn và vệ sinh môi trường

### Cài package là một ranh giới tin cậy

Cài từ source có thể chạy mã của build backend hoặc bước dựng; mã ứng dụng và phụ thuộc cũng chạy khi được import hoặc khởi động. Môi trường ảo tách tập package, **không phải sandbox bảo mật** cho mã không đáng tin. Vì vậy:

- Kiểm tra đúng tên package, tác giả/nguồn phát hành và nguồn artifact.
- Không cài một tên gần giống chỉ vì lỗi import gợi ra tên đó.
- Không lấy lệnh cài từ một thông báo không đáng tin rồi chạy nguyên xi.
- Không bỏ kiểm tra TLS để vượt lỗi chứng chỉ; sửa cấu hình chứng chỉ hoặc kho package theo hướng dẫn tin cậy của tổ chức.
- Không đưa token truy cập kho riêng vào `pyproject.toml`, requirements, lịch sử shell hay log chia sẻ.

Khi dùng cả kho công cộng và kho riêng, không mặc định `--extra-index-url` tạo một thứ tự ưu tiên an toàn cho tên package nội bộ. Việc có nhiều nguồn có thể dẫn đến chọn package trùng tên không như dự định. Hãy dùng cấu hình kho và quy tắc nguồn do tổ chức kiểm soát, với tên package và artifact được xác minh.

### Giữ môi trường phát triển và triển khai có mục đích rõ ràng

Môi trường dùng thử nhiều package lâu ngày dễ có thư viện thừa. Ứng dụng có thể chạy chỉ vì một thư viện chưa khai báo đã được cài từ tác vụ cũ. Một kiểm tra trong môi trường mới sẽ phát hiện lớp lỗi này tốt hơn việc nhìn danh sách package rồi đoán.

Khi cần gỡ package:

```bash
python -m pip uninstall mini-notes
```

Chỉ xác nhận sau khi đã xem đúng môi trường và tên package. Lệnh này không xóa mã nguồn dự án editable và không tự dọn tất cả các package từng là phụ thuộc của nó. Môi trường ảo dành riêng, có thể tái tạo, thường dễ quản lý hơn một môi trường chung phải dọn thủ công liên tục.

## 11. Những lệnh cần nhớ và cách chọn

| Mục đích | Lệnh mẫu |
|---|---|
| Chọn `pip` của đúng Python | `python -m pip --version` |
| Cài một yêu cầu có giới hạn | `python -m pip install "requests>=2.31,<3"` |
| Nâng package trong khoảng cho phép | `python -m pip install --upgrade "requests>=2.31,<3"` |
| Cài dự án hiện tại theo cách thường | `python -m pip install .` |
| Cài dự án editable để sửa mã | `python -m pip install -e .` |
| Editable kèm nhóm API và test | `python -m pip install -e ".[api,test]"` |
| Cài từ danh sách yêu cầu | `python -m pip install -r requirements-dev.txt` |
| Thêm giới hạn phiên bản | `python -m pip install -e ".[api,test]" -c constraints.txt` |
| Xem metadata distribution | `python -m pip show mini-notes` |
| Kiểm tra yêu cầu đã khai báo | `python -m pip check` |
| Xem trạng thái môi trường | `python -m pip list` hoặc `python -m pip freeze` |

Quy tắc chọn ngắn gọn: **cài thường để sử dụng hoặc xác minh artifact; editable để phát triển cây nguồn; extras để bổ sung các tập phụ thuộc đã được công bố**. Luôn gắn các lựa chọn này với đúng trình thông dịch, kiểm thử trong môi trường sạch, và đừng nhầm “cài thành công” với “ứng dụng đã đủ điều kiện phát hành”.

## Bài thực hành

Sáu bài dưới đây độc lập và tăng dần từ cài nền đến kiểm chứng bản phát hành. Mỗi bài bắt đầu bằng một bản sao nguyên trạng của năm tệp `mini-notes` ở mục Sản phẩm mẫu, Python 3.11 trở lên và môi trường ảo riêng chưa cài package ứng dụng. Không dùng kết quả chỉnh sửa của bài trước làm đầu vào bài sau; không cần tài khoản kho package, database hay triển khai công khai. Các lệnh được chạy ở gốc bản sao dự án, trừ khi đề yêu cầu đổi thư mục.

1. **Kiểm tra cài nền.** Đầu vào: metadata có `click>=8.1,<9` trong `dependencies`, API chỉ có trong extra `api`. Tạo `.venv-b1`, cài `.` không extras và chạy CLI với `--name An`. Đầu ra: lưu lệnh cài, kết quả CLI, kết quả `pip check` và kết quả thử import `mini_notes.api`; giải thích vì sao CLI có thể chạy còn API thiếu phụ thuộc. Không cài FastAPI trước khi thử nhánh thiếu extra.
2. **Kiểm chứng editable.** Đầu vào: bản sao sạch và `.venv-b2`. Cài editable cùng `[api,test]`; đổi đúng chuỗi lời chào trong `cli.py` từ `Xin chào,` thành `Chào,`, không sửa metadata hoặc test. Đầu ra: CLI ở tiến trình mới in `Chào, Mai!` mà không cài lại; ghi nhận test cũ thất bại và lý do. Khôi phục chuỗi cũ, chạy lại test để chứng minh lỗi do kỳ vọng nội dung chứ không phải cơ chế import.
3. **Thay metadata.** Đầu vào: bản sao sạch đã cài editable vào `.venv-b3` nhưng chỉ có entry point `mini-notes`. Thêm `notes-hello = "mini_notes.cli:main"` trong `[project.scripts]`. Đầu ra: ghi nhận lệnh `.venv-b3/bin/notes-hello` chưa tồn tại trước khi cài lại và in `Xin chào, Mai!` sau khi cài lại; nêu khác biệt với sửa thân hàm Python. Dùng đường dẫn lệnh trực tiếp để không nhầm với một lệnh cùng tên trên `PATH`.
4. **So sánh yêu cầu và giới hạn.** Đầu vào: bản sao sạch yêu cầu `click>=8.1,<9`, `.venv-b4` và `constraints.txt` chỉ có `click<8.3`. Đầu ra: dự đoán rồi ghi nhận kết quả của `python -m pip install -c constraints.txt` khi không có yêu cầu cài đặt; tiếp đó cài dự án kèm constraint và xác minh Click thuộc khoảng `>=8.1,<8.3`. Đổi constraint thành `click<8.1`, dự đoán xung đột, thử giải lại và giải thích cách sửa mà không dùng `--no-deps`. Không giả định lần cài thất bại đã dọn môi trường về trạng thái trống.
5. **Tìm phụ thuộc bị che.** Đầu vào: một bản sao thử nghiệm bỏ `click` khỏi `dependencies` nhưng giữ `import click`; `.venv-b5-old` đã có Click và `.venv-b5-clean` chưa có. Cài cùng bản sao bằng cách thường vào cả hai môi trường, không extras. Đầu ra: bảng so sánh CLI và `pip check` ở hai nơi; chỉ ra vì sao một kết quả kiểm tra metadata tốt vẫn bỏ sót lỗi khai báo. Khôi phục `click>=8.1,<9`, cài lại vào môi trường sạch và xác minh CLI chạy được.
6. **Kiểm tra artifact.** Đầu vào: bản sao nguyên trạng phiên bản `0.1.0`, không tài nguyên bổ sung; môi trường dựng riêng cùng hai môi trường kiểm tra mới cho CLI nền và API. Dựng wheel, cài wheel nền vào môi trường thứ nhất và wheel kèm `[api]` vào môi trường thứ hai. Đầu ra: đường dẫn wheel, bảng ghi đường dẫn import, CLI, `pip check` và kết quả `/health`; ở môi trường nền xác minh CLI chạy nhưng import API báo thiếu phụ thuộc. Chạy kiểm tra từ thư mục nằm ngoài checkout, không dùng `PYTHONPATH` trỏ về nguồn. Nếu tự mở rộng ứng dụng bằng tài nguyên, phải bổ sung kiểm tra tài nguyên đó có trong wheel.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. **Bài 1:** tạo `.venv-b1` rồi dùng `.venv-b1/bin/python -m pip install .`, `.venv-b1/bin/mini-notes --name An` và `.venv-b1/bin/python -m pip check`. CLI phải in `Xin chào, An!`; kiểm tra metadata không báo yêu cầu hỏng. Lệnh `.venv-b1/bin/python -c "from mini_notes.api import app"` phải thất bại với thông điệp hướng dẫn cài extra, vì môi trường sạch không có FastAPI. `click` được kéo theo bởi phụ thuộc nền, còn FastAPI/Uvicorn chỉ được yêu cầu khi chọn `api`; không nên coi nhánh lỗi API có chủ đích là lỗi của CLI.
2. **Bài 2:** sau `.venv-b2/bin/python -m pip install -e ".[api,test]"`, sửa chuỗi trong tệp nguồn và chạy `.venv-b2/bin/mini-notes --name Mai`. Tiến trình mới dùng mã từ checkout nên in `Chào, Mai!` mà không cài lại. `.venv-b2/bin/python -m pytest` thất bại ở so sánh output vì test vẫn chờ `Xin chào, Mai!\n`. Khôi phục chuỗi `Xin chào,`, chạy lại test và kỳ vọng một test đạt. Editable không tự cập nhật kỳ vọng của test hay nạp lại module đã tồn tại trong một tiến trình sống lâu.
3. **Bài 3:** trước khi cài lại, đường dẫn `.venv-b3/bin/notes-hello` chưa có dù tệp TOML đã được sửa. Chạy `.venv-b3/bin/python -m pip install -e .`, sau đó `.venv-b3/bin/notes-hello --name Mai` phải in `Xin chào, Mai!`. Console script được tạo từ metadata lúc cài, không được tạo tự động khi sửa tệp cấu hình. Sửa thân hàm khác ở chỗ trình thông dịch mới có thể đọc mã nguồn editable trực tiếp, còn entry point mới cần bước cài lại.
4. **Bài 4:** gọi `install` chỉ với `-c constraints.txt` không tự yêu cầu cài Click và báo thiếu yêu cầu cài đặt. Khi chạy `.venv-b4/bin/python -m pip install . -c constraints.txt`, tập phiên bản hợp lệ là giao `>=8.1,<9` với `<8.3`, tức `>=8.1,<8.3`. Dùng `.venv-b4/bin/python -m pip show click` để đọc phiên bản thực tế, không suy đoán một phiên bản vá cố định. Đổi thành `<8.1` làm giao rỗng nên giải phụ thuộc thất bại dù môi trường có sẵn một Click cũ. Sửa constraint về `<8.3` nếu đó là giới hạn đã được nhóm kiểm chứng; constraints không thể ghi đè một yêu cầu mâu thuẫn và `--no-deps` chỉ né kiểm tra/cài phụ thuộc, không giải quyết tính tương thích.
5. **Bài 5:** ở môi trường cũ có Click, CLI có thể chạy nhờ package được cài từ trước; ở môi trường sạch, CLI lỗi `ModuleNotFoundError` cho `click`. `pip check` có thể đều không báo lỗi vì metadata sai không khai báo yêu cầu Click để nó kiểm tra. Bảng kết quả cần tách hai phép kiểm tra: metadata và hành vi chạy. Khôi phục `dependencies = ["click>=8.1,<9"]`, cài lại dự án vào `.venv-b5-clean` và chạy CLI. Lúc này Click được cài do yêu cầu đúng của dự án, không do tình cờ mượn từ tác vụ cũ.
6. **Bài 6:** dựng bằng `python -m build --wheel` trong môi trường có công cụ `build`; artifact dự kiến là `dist/mini_notes-0.1.0-py3-none-any.whl`. Dùng đường dẫn tuyệt đối tới wheel và tới Python/lệnh console của từng môi trường khi kiểm tra ngoài checkout. Môi trường thứ nhất cài wheel không extras: CLI chạy, import `mini_notes` trỏ tới bản cài trong môi trường, còn import API thất bại có thông điệp rõ ràng. Môi trường thứ hai cài `"/đường-dẫn-thực/mini_notes-0.1.0-py3-none-any.whl[api]"` với đường dẫn thực đã ghi lại: CLI chạy, `pip check` không báo yêu cầu hỏng, Uvicorn phục vụ `/health` với JSON `{"status":"ok"}`. Dừng máy chủ sau thử nghiệm. Wheel phải chứa mã và mọi tài nguyên cần phân phối; chạy được editable nhưng thiếu tệp khi cài wheel là lỗi đóng gói cần sửa, không phải lý do đổi triển khai sang editable.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tên distribution có dấu gạch nối không nhất thiết là tên dùng trong câu lệnh `import`? Console script thuộc loại tên nào trong ba loại tên của bài?
2. `python -m pip` giúp tránh nhầm lẫn gì? Nó có tự sửa trình thông dịch đã cấu hình trong IDE hay dịch vụ nền không?
3. Chọn `app[api,test]` có tạo hai bản cài `app` riêng không? Điều gì xảy ra nếu hai extra yêu cầu các khoảng phiên bản không giao nhau của cùng một phụ thuộc?
4. Vì sao một tiến trình web đang chạy có thể chưa thấy sửa đổi Python dù dự án được cài editable? Khi nào vẫn cần cài lại editable?
5. Hai yêu cầu `requests~=2.32.0` và `requests~=2.32` khác nhau về phạm vi phiên bản được chấp nhận như thế nào?
6. `pip check` thành công chứng minh điều gì và không chứng minh điều gì về chức năng API tùy chọn?
7. Vì sao cài lại package nền sau khi đã cài extra, hoặc gỡ package chính, không phải cách đáng tin để tạo môi trường triển khai tối thiểu?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. **Câu 1:** distribution là đơn vị phát hành có metadata, import package là tên trong mã Python; chúng do những quy tắc và cấu hình khác nhau quyết định. Trong ví dụ, `mini-notes` là tên distribution, `mini_notes` là import package. Lệnh `mini-notes` còn là tên console script do `[project.scripts]` khai báo, được tạo lúc cài; việc trùng tên distribution là lựa chọn của tác giả, không phải bảo đảm chung.
2. **Câu 2:** nó gắn `pip` với đúng lệnh `python` đang được gọi, tránh dùng một `pip` khác trên `PATH`. Nó không đổi cấu hình IDE hay dịch vụ; các tiến trình đó phải được cấu hình cùng Python của môi trường mong muốn. Vì vậy cần đối chiếu `sys.executable` với môi trường thực sự chạy ứng dụng.
3. **Câu 3:** không tạo hai bản cài riêng. Cả hai extra bổ sung yêu cầu vào cùng package nền trong một môi trường. Nếu chúng yêu cầu những khoảng không có phiên bản chung của cùng distribution, bộ giải phụ thuộc không có lời giải; phải chọn cấu hình/phiên bản tương thích hoặc tách các vai trò vào môi trường riêng khi thiết kế cho phép.
4. **Câu 4:** module có thể đã được import và giữ trong bộ nhớ của tiến trình cũ. Cần chạy tiến trình mới hoặc dùng reload phù hợp cho phát triển. Thêm phụ thuộc, sửa entry point hay metadata vẫn cần cài lại để cập nhật bản cài; sửa extension native còn cần bước build phù hợp với backend.
5. **Câu 5:** `~=2.32.0` tương đương `>=2.32.0,==2.32.*`, còn `~=2.32` tương đương `>=2.32,==2.*`. Do đó phiên bản ổn định `2.33.0` bị loại ở yêu cầu thứ nhất nhưng nằm trong phạm vi của yêu cầu thứ hai; đó chỉ là so sánh ràng buộc, không khẳng định rằng phiên bản ví dụ đã được phát hành hoặc tương thích với ứng dụng.
6. **Câu 6:** nó kiểm tra tính thỏa mãn của yêu cầu phụ thuộc đã khai báo trong metadata cài đặt. Nó không thử khởi động API, không kiểm thử tính tương thích hành vi và không bảo đảm extra mong muốn đã được chọn. Nếu thiếu một khai báo hoặc chưa chọn `api`, kết quả tốt vẫn có thể đi kèm lỗi chức năng; phải kiểm chứng đường chạy thực tế trong môi trường sạch.
7. **Câu 7:** cài package nền không yêu cầu gỡ các thư viện đã có, và gỡ package chính không tự dọn mọi phụ thuộc từng được cài cùng nó. Thư viện dư có thể che khai báo thiếu hoặc làm sai nhận định về kích thước tập phụ thuộc tối thiểu. Tạo môi trường mới chỉ cài đúng wheel/extras cần thiết cho vai trò triển khai là phép kiểm tra rõ ràng hơn.

</details>

## Checklist trước khi xuất bản

- [ ] Đối chiếu `sys.executable` và `python -m pip --version`; cả lệnh cài lẫn tiến trình chạy dùng đúng môi trường đã chọn.
- [ ] Xác minh tên distribution, import package và console script; CLI được tạo đúng từ `[project.scripts]` sau một lần cài sạch.
- [ ] Khai báo mọi thư viện luôn được import trên đường chạy nền trong `dependencies`, không giấu chúng trong extra kiểm thử/API.
- [ ] Kiểm tra CLI nền trong môi trường mới không extras; import API thiếu phụ thuộc phải thất bại với thông báo đúng, không làm hỏng đường chạy CLI.
- [ ] Cài đúng extra `api`, rà cảnh báo tên extra sai và kiểm tra `/health` trả JSON đã mô tả bằng cùng môi trường đó.
- [ ] Kiểm tra các khoảng yêu cầu và constraints có phần giao; giải lại sau khi sửa, không dùng `--no-deps` để che xung đột.
- [ ] Chạy `pip check` cùng kiểm thử chức năng; không lấy kết quả kiểm tra metadata làm bằng chứng thay cho test CLI/API.
- [ ] Cài lại editable sau khi sửa dependencies hoặc entry point; xác minh lệnh mới/metadata mới thực sự xuất hiện trong môi trường.
- [ ] Dựng và cài wheel không editable vào môi trường mới; chạy từ ngoài checkout, xác minh đường dẫn import và mọi tài nguyên cần phân phối.
- [ ] Kiểm tra nguồn artifact, tên package và cấu hình kho; không bỏ kiểm tra TLS, không ghi token vào metadata, requirements hay log chia sẻ.

## Tài liệu tham khảo

- [pip User Guide](https://pip.pypa.io/en/stable/user_guide/): tra cách gọi pip bằng trình thông dịch cụ thể, requirements, constraints và chiến lược nâng cấp.
- [pip: Local project installs](https://pip.pypa.io/en/stable/topics/local-project-installs/): đối chiếu cài thường với editable và các thay đổi cần bước cài lại.
- [Python Packaging User Guide: Writing your pyproject.toml](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/): tra khai báo phụ thuộc, optional dependencies, build backend và console scripts.
- [PEP 660: Editable installs for pyproject.toml based builds](https://peps.python.org/pep-0660/): tra cơ chế editable dựa trên wheel, giới hạn với metadata/entry point và vai trò của build backend.
