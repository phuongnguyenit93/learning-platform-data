# Tổ chức pytest với fixture, tham số hóa, mock và event loop phù hợp cho các adapter của ứng dụng

> **Trọng tâm bài học:** Tổ chức bộ pytest để mỗi test có dữ liệu riêng, thay đúng port và kiểm tra đúng hành vi đồng bộ hoặc bất đồng bộ. **Nguyên tắc cốt lõi:** Fixture sở hữu vòng đời tài nguyên; tài nguyên bị ràng buộc với event loop phải được tạo, dùng và đóng trên loop tương thích, còn mock không thay thế bằng chứng về adapter thật.

## Mục tiêu học tập

- Chia test theo hành vi nghiệp vụ và hợp đồng của adapter thay vì gom mọi thứ vào một test tích hợp lớn.
- Dùng fixture có dependency rõ ràng, scope phù hợp và teardown đáng tin cậy.
- Chạy cùng một hợp đồng trên nhiều adapter bằng fixture tham số hóa.
- Dùng `create_autospec`, `patch`, `monkeypatch` và phép kiểm tra await đúng mục đích.
- Phân biệt scope lưu đối tượng fixture với scope của event loop chạy fixture.
- Nhận diện test xanh giả do mock quá nhiều, dữ liệu dùng chung hoặc thiếu `await`.

## 1. Bối cảnh và ranh giới của bộ test

Một bộ kiểm thử ứng dụng Python không chỉ cần nhiều câu `assert`. Nó cần dựng đúng trạng thái ban đầu, thay đúng ranh giới bên ngoài, rồi thu hồi tài nguyên đúng lúc. Nếu một test chỉ chạy được sau một test khác, hoặc một client bất đồng bộ được tạo trên loop này nhưng đóng trên loop khác, kết quả không còn phản ánh riêng hành vi đang kiểm tra.

Bài này xây dựng một ví dụ ghi chú nhỏ để kết hợp bốn công cụ: fixture quản lý vòng đời, tham số hóa mở rộng ca kiểm thử, mock quan sát giao tiếp qua port, và cấu hình event loop cho adapter bất đồng bộ. Cách tổ chức này dùng được khi phát triển công cụ dòng lệnh, ứng dụng web và tác vụ nền, nhưng các ví dụ chỉ dùng bộ nhớ cùng tệp tạm cục bộ. Không có yêu cầu mạng, tài khoản, cơ sở dữ liệu thật, broker hay máy chủ WSGI/ASGI phải khởi động.

Cần biết hàm Python, ngoại lệ, `Protocol`, đường dẫn `pathlib`, cú pháp `async`/`await` và cách đọc kết quả pytest. Không cần biết một framework web cụ thể.

### Kiểm tra điều gì ở tầng nào?

| Đối tượng | Điều cần chứng minh | Phụ thuộc dùng trong test |
|---|---|---|
| Hàm chuẩn hóa tiêu đề | Đầu vào hợp lệ được chuẩn hóa; đầu vào sai bị từ chối | Không có |
| Use case tạo ghi chú | Chuẩn hóa trước khi lưu; không lưu dữ liệu sai | Mock của port lưu trữ |
| Adapter lưu trữ | Đọc, ghi, cập nhật đúng hợp đồng | RAM hoặc tệp trong `tmp_path` |
| Use case phát thông báo | Await đúng port với đúng payload | Async mock |
| Adapter hộp thư giả lập | Lưu thông báo trong RAM; tuân thủ vòng đời và loop | Fixture bất đồng bộ |

Một test dùng mock của port lưu trữ **không** chứng minh adapter đã ghi được JSON. Ngược lại, test ghi JSON không cần kiểm tra lại mọi nhánh chuẩn hóa tiêu đề. Đây là hai bằng chứng bổ sung cho nhau, không phải hai cách thay thế hoàn toàn cho nhau.

## 2. Bộ phiên bản và cấu trúc ví dụ

Ví dụ chọn Python 3.12, `pytest==8.4.2` và `pytest-asyncio==1.2.0` làm mốc tham chiếu, không gọi đây là các phiên bản mới nhất. Hai bản phát hành có trên [PyPI của pytest](https://pypi.org/project/pytest/8.4.2/) và [PyPI của pytest-asyncio](https://pypi.org/project/pytest-asyncio/1.2.0/). Metadata tại [tag v1.2.0 của plugin](https://github.com/pytest-dev/pytest-asyncio/blob/v1.2.0/pyproject.toml) khai báo `pytest>=8.2,<9`, nên pytest 8.4.2 nằm trong khoảng phụ thuộc đó.

Phụ thuộc kiểm thử trực tiếp có thể được biểu diễn như sau:

```text
pytest==8.4.2
pytest-asyncio==1.2.0
```

Đây chưa phải lockfile đầy đủ cho các phụ thuộc bắc cầu. Một dự án phát hành cần lưu bộ phụ thuộc đã giải quyết theo công cụ quản lý môi trường của mình. Bài học giả định môi trường đã được chuẩn bị trước; thao tác chạy test không cần tải gói hay truy cập Internet. Không cần cài thêm `pytest-mock`, vì mock bên dưới thuộc thư viện chuẩn `unittest.mock`.

Cấu trúc thư mục của ví dụ:

```text
notebook-demo/
├── pyproject.toml
├── noteapp/
│   ├── __init__.py
│   ├── ports.py
│   ├── adapters.py
│   ├── config.py
│   └── services.py
└── tests/
    ├── conftest.py
    ├── unit/
    │   ├── test_services.py
    │   └── test_config.py
    └── adapters/
        ├── test_store_contract.py
        ├── test_async_mailbox.py
        └── test_note_workflow.py
```

`noteapp/__init__.py` để trống. Các đoạn mã ghi rõ đường dẫn bên dưới ghép thành ví dụ này. Không đặt thao tác kết nối hay chạy ứng dụng ở cấp module: pytest phải import module khi thu thập test.

Cấu hình `pyproject.toml`:

```toml
[tool.pytest.ini_options]
minversion = "8.4"
testpaths = ["tests"]
addopts = "-ra --strict-markers"
markers = [
    "adapter: kiểm tra hợp đồng adapter bằng tài nguyên cục bộ",
]
asyncio_mode = "strict"
asyncio_default_fixture_loop_scope = "function"
asyncio_default_test_loop_scope = "function"
```

Các khóa `asyncio_*` do plugin cung cấp, không phải pytest lõi. Hai khóa scope được ghi tường minh để tránh phụ thuộc vào mặc định của từng đời plugin; chúng có trong [tài liệu cấu hình pytest-asyncio v1.2.0](https://pytest-asyncio.readthedocs.io/en/v1.2.0/reference/configuration.html). Nếu đổi phiên bản plugin, cần đối chiếu lại cấu hình và hướng dẫn di chuyển tương ứng.

`strict` ở đây là chế độ nhận diện test của plugin asyncio; `--strict-markers` lại là kiểm tra tên marker của pytest. Chúng giải quyết hai việc khác nhau.

## 3. Đặt port nhỏ trước khi tạo test double

Port là giao diện mà use case cần, không phải bản sao đầy đủ của một SDK. Đặt trong `noteapp/ports.py`:

```python
from typing import Protocol


class TitleStore(Protocol):
    def save(self, note_id: str, title: str) -> None:
        """Lưu hoặc thay thế tiêu đề theo mã ghi chú."""

    def get(self, note_id: str) -> str | None:
        """Trả tiêu đề hoặc None nếu chưa có mã."""


class MessagePort(Protocol):
    async def publish(self, topic: str, payload: dict[str, str]) -> None:
        """Tiếp nhận một thông báo theo hợp đồng của port."""
```

Hợp đồng lưu trữ trong bài là:

1. Chưa có khóa thì `get` trả `None`.
2. `save` lưu đúng chuỗi đã nhận.
3. Lưu lại cùng khóa thay thế giá trị cũ.
4. Thay khóa này không làm mất giá trị của khóa khác.

Use case chịu trách nhiệm chuẩn hóa tiêu đề. Adapter không tự sửa dữ liệu một lần nữa. Hợp đồng này cố ý nhỏ; nó không hứa hẹn giao dịch, ghi đồng thời, kiểm soát truy cập hay độ bền khi tiến trình bị dừng đột ngột.

### Hai adapter đồng bộ cục bộ

Đặt trong `noteapp/adapters.py`:

```python
import asyncio
import json
from pathlib import Path


class InMemoryTitleStore:
    def __init__(self) -> None:
        self._titles: dict[str, str] = {}

    def save(self, note_id: str, title: str) -> None:
        self._titles[note_id] = title

    def get(self, note_id: str) -> str | None:
        return self._titles.get(note_id)


class JsonTitleStore:
    def __init__(self, path: Path) -> None:
        self._path = path

    def _load(self) -> dict[str, str]:
        if not self._path.exists():
            return {}
        return json.loads(self._path.read_text(encoding="utf-8"))

    def save(self, note_id: str, title: str) -> None:
        titles = self._load()
        titles[note_id] = title
        self._path.write_text(
            json.dumps(titles, ensure_ascii=False), encoding="utf-8"
        )

    def get(self, note_id: str) -> str | None:
        return self._load().get(note_id)


class InMemoryMailbox:
    """Hộp thư giả lập; không gửi thông báo ra ngoài tiến trình."""

    def __init__(self) -> None:
        self._loop = asyncio.get_running_loop()
        self.messages: list[tuple[str, dict[str, str]]] = []
        self.closed = False

    def _check_loop(self) -> None:
        if asyncio.get_running_loop() is not self._loop:
            raise RuntimeError("mailbox used from another event loop")

    async def publish(self, topic: str, payload: dict[str, str]) -> None:
        self._check_loop()
        if self.closed:
            raise RuntimeError("mailbox is closed")
        self.messages.append((topic, dict(payload)))

    async def aclose(self) -> None:
        self._check_loop()
        self.closed = True
```

`JsonTitleStore` chỉ là adapter giáo khoa cho dữ liệu JSON do chính test tạo ra. Nó không xử lý lược đồ sai, ghi nguyên tử hay nhiều tiến trình cùng sửa một tệp. Không dùng việc các test trong bài đạt làm chứng nhận rằng adapter này sẵn sàng cho dịch vụ nhiều worker.

`InMemoryMailbox` cố ý ghi nhớ loop lúc khởi tạo để biểu diễn một tài nguyên bị ràng buộc với loop. Đây là quy tắc của lớp ví dụ, không phải khẳng định mọi đối tượng có phương thức `async` đều bị ràng buộc như vậy. Nó không có socket, timer, luồng phụ hoặc task chạy nền.

### Cấu hình và use case

`noteapp/config.py` chỉ đọc một nhãn không nhạy cảm:

```python
import os


def load_label() -> str:
    return os.environ.get("NOTES_LABEL", "Ghi chú")
```

`noteapp/services.py`:

```python
from noteapp.config import load_label
from noteapp.ports import MessagePort, TitleStore


def normalize_title(raw_title: str) -> str:
    title = " ".join(raw_title.split())
    if not title:
        raise ValueError("title is empty")
    if len(title) > 80:
        raise ValueError("title is too long")
    return title


def create_note(store: TitleStore, note_id: str, raw_title: str) -> str:
    title = normalize_title(raw_title)
    store.save(note_id, title)
    return title


async def announce_title(
    messages: MessagePort, note_id: str, raw_title: str
) -> None:
    title = normalize_title(raw_title)
    await messages.publish("notes.created", {"id": note_id, "title": title})


def display_title(raw_title: str) -> str:
    return f"{load_label()}: {normalize_title(raw_title)}"
```

Giới hạn 80 ở đây tính theo `len` của chuỗi Python, không phải số byte UTF-8 hay số cụm ký tự mà người dùng nhìn thấy. Đề bài chỉ nhận chuỗi; việc chuyển kiểu dữ liệu từ HTTP hay tham số dòng lệnh thuộc adapter đầu vào khác.

## 4. Thiết kế fixture theo đồ thị phụ thuộc

Fixture là cách yêu cầu một điều kiện ban đầu bằng tên đối số. Đặt fixture dùng chung trong `tests/conftest.py`; test không cần import trực tiếp file này. pytest tìm fixture theo vị trí test, với khả năng định nghĩa gần hơn che định nghĩa ở cấp cha. Dependency giữa fixture phải được thể hiện bằng đối số, không dựa vào thứ tự khai báo hàm. Xem [tham chiếu về fixture và thứ tự khởi tạo](https://docs.pytest.org/en/8.4.x/reference/fixtures.html).

Nội dung `tests/conftest.py`:

```python
import pytest
import pytest_asyncio

from noteapp.adapters import (
    InMemoryMailbox,
    InMemoryTitleStore,
    JsonTitleStore,
)


@pytest.fixture(params=("memory", "json"), ids=("ram", "json-file"))
def store(request, tmp_path):
    if request.param == "memory":
        return InMemoryTitleStore()
    return JsonTitleStore(tmp_path / "notes.json")


@pytest_asyncio.fixture(scope="function", loop_scope="function")
async def mailbox():
    resource = InMemoryMailbox()
    try:
        yield resource
    finally:
        await resource.aclose()
```

Đồ thị cho test lưu trữ là `test → store → tmp_path`. Đồ thị cho test bất đồng bộ là `test → mailbox`, với loop do plugin quản lý. Không có một fixture `application` khổng lồ tự tạo mọi adapter, vì test lưu trữ không cần hộp thư và test hộp thư không cần tệp JSON.

```mermaid
flowchart TD
    T["Test yêu cầu tài nguyên qua đối số"] --> S["Fixture store: một đối tượng mỗi ca"]
    S --> R["Adapter RAM"]
    S --> J["Adapter JSON"]
    J --> P["tmp_path: thư mục riêng từng ca"]
    T --> M["Fixture mailbox: setup và teardown async"]
    M --> L["Loop function do plugin quản lý"]
    T --> L
    M --> C["Sau test: await aclose trong finally"]
    C --> L
```

Mũi tên biểu diễn yêu cầu phụ thuộc hoặc tài nguyên phục vụ bước đó, không phải thứ tự chạy giữa hai fixture độc lập. Chỉ nhánh JSON dùng đường dẫn tạm, nhưng fixture `store` vẫn yêu cầu `tmp_path` tường minh cho cả hai biến thể để giữ thiết kế đơn giản.

`tmp_path` cấp một `pathlib.Path` tới thư mục riêng cho mỗi test function. Nhờ vậy hai ca cùng ghi `notes.json` vẫn không ghi chung tệp. Không suy ra rằng các tệp chắc chắn biến mất ngay sau từng test; việc lưu giữ thư mục tạm giữa các lần chạy là một cơ chế riêng được mô tả trong [tài liệu `tmp_path`](https://docs.pytest.org/en/8.4.x/how-to/tmp_path.html). Chỉ dùng dữ liệu giả ngay cả trong thư mục tạm.

### Chọn scope để bảo vệ tính độc lập

| Scope | Vòng đời cache fixture | Cách dùng trong thiết kế bài này |
|---|---|---|
| `function` | Một lần sử dụng cho một ca test trong phạm vi tương ứng | Store có thể sửa, mock, hộp thư |
| `class` | Chia sẻ trong lớp test | Chỉ khi các test của lớp có lý do chia sẻ |
| `module` | Chia sẻ trong module test | Tài nguyên đắt, có cơ chế cô lập trạng thái |
| `package` | Chia sẻ trong package test tương ứng | Chỉ khi cấu trúc package và vòng đời được xác định rõ |
| `session` | Chia sẻ trong phiên chạy pytest | Dữ liệu tham chiếu bất biến hoặc tài nguyên được quản lý chặt |

Trong ví dụ, RAM và tệp nhỏ đủ rẻ để tạo mới từng ca. Tăng scope chỉ để giảm vài lần khởi tạo dictionary làm tăng rủi ro rò trạng thái mà không có lợi ích đáng kể.

Một fixture `session` không thể yêu cầu trực tiếp fixture `function` như `tmp_path`: đối tượng sống lâu hơn không thể phụ thuộc một đối tượng đã bị thu hồi sau từng test. Nếu thật sự cần thư mục cấp session, có fixture `tmp_path_factory`; không sửa scope của fixture dựng sẵn chỉ để né lỗi.

### `return`, `yield` và quyền sở hữu tài nguyên

`store` trả về đối tượng ngay vì không giữ file handle mở. `mailbox` dùng `yield` để có điểm thu hồi tài nguyên sau test. Phần teardown vẫn cần chạy khi assertion thất bại. Với nhiều fixture đã setup thành công, teardown diễn ra theo thứ tự ngược của setup. Nếu setup ném lỗi trước `yield`, không được trông chờ phần phía sau `yield` tự chạy. Đây là lý do nên ghép mỗi lần cấp phát với cleanup gần nó, thay vì cấp phát nhiều tài nguyên rồi mới có một `yield` ở cuối. Xem [hướng dẫn teardown fixture](https://docs.pytest.org/en/8.4.x/how-to/fixtures.html#teardown-cleanup-aka-fixture-finalization).

`try/finally` trong `mailbox` bao quanh khoảng thời gian tài nguyên được test sử dụng. Nếu quá trình tạo tài nguyên thực tế có nhiều bước và có thể lỗi giữa chừng, chính hàm tạo hoặc context manager của tài nguyên cũng phải xử lý cleanup phần đã cấp phát.

### Khi nào dùng fixture factory hoặc `autouse`?

Nếu một test cần hai store độc lập, fixture factory trả về hàm tạo sẽ rõ hơn việc gọi trực tiếp hàm fixture đã decorate. Ví dụ mở rộng có thể đặt trong một module test riêng:

```python
import pytest

from noteapp.adapters import InMemoryTitleStore


@pytest.fixture
def new_store():
    return InMemoryTitleStore


def test_two_stores_are_independent(new_store):
    first = new_store()
    second = new_store()
    first.save("n-1", "Bản nháp")
    assert second.get("n-1") is None
```

Chỉ dùng `autouse=True` cho một điều kiện thực sự áp dụng cho toàn phạm vi, chẳng hạn cố định một thiết lập thử nghiệm đã thống nhất. Không dùng autouse để âm thầm điền dữ liệu nghiệp vụ hoặc khởi tạo mọi adapter. Trong ví dụ chính không cần autouse: nhìn chữ ký test là biết tài nguyên nào được dùng.

## 5. Tham số hóa dữ liệu và tham số hóa adapter

Hai câu hỏi khác nhau dẫn tới hai cách tham số hóa:

- **Dữ liệu nào tạo cùng loại hành vi?** Dùng `@pytest.mark.parametrize` trên test.
- **Implementation nào phải tuân thủ cùng hợp đồng?** Dùng `params` trên fixture adapter.

Mỗi ca nên có ID giúp đọc báo cáo thất bại. pytest truyền giá trị tham số trực tiếp, không tự sao chép list hay dictionary. Vì vậy ví dụ dùng chuỗi bất biến; nếu cần dữ liệu có thể sửa thì tạo mới trong test hoặc factory. Xem [hướng dẫn tham số hóa](https://docs.pytest.org/en/8.4.x/how-to/parametrize.html).

Phần đầu `tests/unit/test_services.py`:

```python
from unittest.mock import create_autospec, patch

import pytest

from noteapp.ports import MessagePort, TitleStore
from noteapp.services import (
    announce_title,
    create_note,
    display_title,
    normalize_title,
)


@pytest.mark.parametrize(
    "raw_title, expected",
    [
        pytest.param("Ghi chú", "Ghi chú", id="unchanged"),
        pytest.param("  Ghi   chú  ", "Ghi chú", id="collapse-spaces"),
        pytest.param("Ghi\nchú\tngắn", "Ghi chú ngắn", id="mixed-whitespace"),
        pytest.param("x" * 80, "x" * 80, id="max-length"),
    ],
)
def test_normalize_title(raw_title, expected):
    assert normalize_title(raw_title) == expected


@pytest.mark.parametrize(
    "raw_title, error",
    [
        pytest.param("", "title is empty", id="empty"),
        pytest.param(" \n\t ", "title is empty", id="whitespace-only"),
        pytest.param("x" * 81, "title is too long", id="over-limit"),
    ],
)
def test_normalize_title_rejects_invalid_value(raw_title, error):
    with pytest.raises(ValueError, match=error):
        normalize_title(raw_title)
```

Các chuỗi `error` ở đây không có ký tự đặc biệt của biểu thức chính quy. Nếu thông báo mong đợi chứa ký tự như `(` hoặc `[`, cần nhớ `match` nhận biểu thức chính quy chứ không phải so sánh chuỗi nguyên văn.

Đặt cùng một hợp đồng adapter trong `tests/adapters/test_store_contract.py`:

```python
import pytest

from noteapp.adapters import JsonTitleStore

pytestmark = pytest.mark.adapter


def test_new_store_has_no_note(store):
    assert store.get("n-1") is None


def test_save_and_read_title(store):
    store.save("n-1", "Đọc tài liệu")
    assert store.get("n-1") == "Đọc tài liệu"


def test_overwrite_preserves_other_keys(store):
    store.save("n-1", "Bản đầu")
    store.save("n-2", "Giữ nguyên")

    store.save("n-1", "Bản sửa")

    assert store.get("n-1") == "Bản sửa"
    assert store.get("n-2") == "Giữ nguyên"


def test_json_can_be_reopened(tmp_path):
    path = tmp_path / "notes.json"
    JsonTitleStore(path).save("n-1", "Tiếng Việt")

    reopened = JsonTitleStore(path)

    assert reopened.get("n-1") == "Tiếng Việt"
```

Ba test đầu yêu cầu `store`, mỗi test được chạy cho `ram` và `json-file`. Test cuối kiểm tra đặc tính riêng của JSON nên nhận `tmp_path`, không yêu cầu fixture `store` để tránh lặp không cần thiết trên adapter RAM.

Không kết hợp mọi yếu tố thành một tích Descartes lớn. Chẳng hạn, chuẩn hóa bốn loại chuỗi không cần lặp trên hai adapter vì đó là trách nhiệm của `normalize_title`. Hợp đồng adapter chỉ cần dữ liệu đại diện đủ làm lộ lỗi đọc, ghi và ghi đè.

`indirect=True` hữu ích khi tham số phải đi qua bước dựng tài nguyên: test truyền tên cấu hình, fixture nhận qua `request.param` rồi tạo đối tượng. Ví dụ chính đã biểu diễn tập implementation ngay trên fixture nên không cần thêm một lớp indirect. Đừng thêm indirect chỉ vì thấy nó xuất hiện trong một mẫu cấu hình khác.

## 6. Mock giao tiếp ở port, không mock hành vi đang cần chứng minh

Phân biệt ba vai trò trong ví dụ:

| Loại thay thế | Ví dụ | Bằng chứng chính |
|---|---|---|
| Stub | `load_label` luôn trả `Offline` | Đầu ra xác định trước |
| Fake | `InMemoryTitleStore`, `InMemoryMailbox` | Implementation nhỏ có trạng thái |
| Mock | Đối tượng tạo bằng `create_autospec` | Lời gọi hoặc await đúng giao diện |

`create_autospec` giúp kiểm tra chữ ký; `spec_set=True` ngăn việc tùy ý thêm hoặc dùng thuộc tính ngoài spec. Điều này giảm lỗi gõ sai tên phương thức nhưng không chứng minh semantics của adapter thật. Hành vi mock và các phép kiểm tra lời gọi được mô tả trong [tài liệu `unittest.mock`](https://docs.python.org/3.12/library/unittest.mock.html).

Nối các test sau vào `tests/unit/test_services.py`:

```python
def test_create_note_saves_normalized_title():
    store = create_autospec(TitleStore, instance=True, spec_set=True)

    result = create_note(store, "n-1", "  Bản   nháp ")

    assert result == "Bản nháp"
    store.save.assert_called_once_with("n-1", "Bản nháp")


@pytest.mark.parametrize("raw_title", ["", " \t ", "x" * 81])
def test_create_note_does_not_save_invalid_title(raw_title):
    store = create_autospec(TitleStore, instance=True, spec_set=True)

    with pytest.raises(ValueError):
        create_note(store, "n-1", raw_title)

    store.save.assert_not_called()


def test_create_note_propagates_store_failure():
    store = create_autospec(TitleStore, instance=True, spec_set=True)
    store.save.side_effect = OSError("local store unavailable")

    with pytest.raises(OSError, match="local store unavailable"):
        create_note(store, "n-1", "Bản nháp")

    store.save.assert_called_once_with("n-1", "Bản nháp")
```

Test lỗi lưu trữ ghi rõ chính sách hiện tại: use case để ngoại lệ đi lên, không tự retry và không giả vờ thành công. Khi yêu cầu nghiệp vụ đổi sang trả một lỗi ứng dụng riêng, cần đổi cả use case lẫn kỳ vọng test có chủ đích.

Không mock `normalize_title` trong test đang cần chứng minh dữ liệu được chuẩn hóa trước khi lưu. Nếu thay luôn hàm đó bằng kết quả mong muốn, test chỉ xác nhận cấu hình mock của chính nó.

### Patch đúng nơi tên được tra cứu

`services.py` dùng `from noteapp.config import load_label`, do đó tên mà `display_title` đọc là `noteapp.services.load_label`:

```python
def test_display_title_uses_label_provider():
    with patch(
        "noteapp.services.load_label",
        autospec=True,
        return_value="Offline",
    ) as label_provider:
        result = display_title("  Bản   nháp ")

    assert result == "Offline: Bản nháp"
    label_provider.assert_called_once_with()
```

Patch `noteapp.config.load_label` sau khi `services` đã import không thay được tên mà `services` đang giữ. Đích patch phụ thuộc câu lệnh import thực tế. Nguyên tắc tra cứu tên và cách giới hạn patch bằng context manager được minh họa trong [ví dụ chính thức về mock](https://docs.python.org/3.12/library/unittest.mock-examples.html).

Ở test này stub nhãn là hợp lý: hành vi cần chứng minh nằm ở việc kết hợp nhãn với tiêu đề, không nằm ở hệ điều hành.

## 7. Dùng `monkeypatch` cho môi trường có thể khôi phục

`tests/unit/test_config.py` kiểm tra adapter cấu hình trực tiếp:

```python
from noteapp.config import load_label


def test_load_label_uses_environment(monkeypatch):
    monkeypatch.setenv("NOTES_LABEL", "Bản nháp")
    assert load_label() == "Bản nháp"


def test_load_label_has_default(monkeypatch):
    monkeypatch.delenv("NOTES_LABEL", raising=False)
    assert load_label() == "Ghi chú"
```

Cả hai test kiểm soát chính xác trạng thái biến mà chúng dùng, không trông chờ môi trường của máy chạy test. `monkeypatch` khôi phục thay đổi khi phạm vi yêu cầu kết thúc; nó cũng hỗ trợ thay thuộc tính và phần tử mapping. Xem [hướng dẫn monkeypatch của pytest](https://docs.pytest.org/en/8.4.x/how-to/monkeypatch.html).

Nên đọc cấu hình khi dựng đối tượng hoặc khi gọi hàm, thay vì đóng băng vào hằng số ngay lúc import nếu test cần thay cấu hình. Nếu mã đã có `LABEL = os.environ.get("NOTES_LABEL", "Ghi chú")` ở cấp module, `setenv` sau import không tự tính lại `LABEL`.

Không dùng biến môi trường chứa khóa thật trong fixture. Giá trị ví dụ chỉ là nhãn hiển thị. Không sửa trực tiếp `os.environ` rồi hy vọng test sau sửa lại giúp mình.

## 8. Test async: kiểm tra cả việc await lẫn kết quả

Trong chế độ `strict`, test coroutine phải mang marker `asyncio`, còn async fixture phải dùng `@pytest_asyncio.fixture`. Chế độ `auto` có thể tự nhận các thành phần này trong dự án chỉ dùng asyncio; bài chọn khai báo tường minh để người đọc nhìn thấy quyền quản lý loop. Không gắn đồng thời nhiều plugin async vào cùng một test nếu chưa xác định rõ plugin nào sở hữu nó. Xem [các chế độ của pytest-asyncio](https://pytest-asyncio.readthedocs.io/en/v1.2.0/concepts.html#test-discovery-modes).

Nối tiếp trong `tests/unit/test_services.py`:

```python
@pytest.mark.asyncio
async def test_announce_title_awaits_message_port():
    messages = create_autospec(MessagePort, instance=True, spec_set=True)
    messages.publish.return_value = None

    await announce_title(messages, "n-1", "  Đọc   sách ")

    messages.publish.assert_awaited_once_with(
        "notes.created", {"id": "n-1", "title": "Đọc sách"}
    )


@pytest.mark.asyncio
async def test_announce_title_rejects_before_publishing():
    messages = create_autospec(MessagePort, instance=True, spec_set=True)

    with pytest.raises(ValueError, match="title is empty"):
        await announce_title(messages, "n-1", " \n ")

    messages.publish.assert_not_called()
    messages.publish.assert_not_awaited()


@pytest.mark.asyncio
async def test_announce_title_propagates_publish_failure():
    messages = create_autospec(MessagePort, instance=True, spec_set=True)
    messages.publish.side_effect = RuntimeError("mailbox unavailable")

    with pytest.raises(RuntimeError, match="mailbox unavailable"):
        await announce_title(messages, "n-1", "Bản nháp")

    messages.publish.assert_awaited_once_with(
        "notes.created", {"id": "n-1", "title": "Bản nháp"}
    )
```

Phương thức `publish` khai báo bằng `async def`, nên autospec tạo thành phần mock bất đồng bộ tương ứng. Gọi một async mock và await nó là hai sự kiện phân biệt: chỉ kiểm tra `assert_called_once_with` chưa đủ để phát hiện use case quên `await`. Test lỗi đầu vào kiểm tra cả không gọi lẫn không await để không bỏ qua trường hợp tạo coroutine rồi bỏ rơi nó.

Không dùng `assert store.save.assert_called_once_with("n-1", "Bản nháp")`: phương thức kiểm tra đã tự raise khi sai và không trả một giá trị đúng/sai để bọc thêm `assert`.

### Chạy adapter hộp thư giả lập trên loop do fixture sở hữu

`tests/adapters/test_async_mailbox.py`:

```python
import asyncio

import pytest

pytestmark = [pytest.mark.adapter, pytest.mark.asyncio]


async def test_mailbox_records_message(mailbox):
    payload = {"id": "n-1", "title": "Bản nháp"}

    await mailbox.publish("notes.created", payload)
    payload["title"] = "Đã đổi bên ngoài"

    assert mailbox.messages == [
        ("notes.created", {"id": "n-1", "title": "Bản nháp"})
    ]


async def test_mailbox_starts_empty(mailbox):
    assert mailbox.messages == []


async def test_mailbox_cannot_publish_after_close(mailbox):
    await mailbox.aclose()

    with pytest.raises(RuntimeError, match="mailbox is closed"):
        await mailbox.publish("notes.created", {"id": "n-1"})


async def test_mailbox_is_created_inside_running_loop(mailbox):
    assert asyncio.get_running_loop() is not None
    await mailbox.publish("notes.created", {"id": "n-2"})
    assert len(mailbox.messages) == 1
```

Fixture tạo hộp thư trong coroutine setup, test sử dụng nó trong coroutine test, rồi fixture await `aclose` trong teardown. Cả ba pha dùng loop function tương ứng. `aclose` của lớp ví dụ có thể gọi lại trên cùng loop, nên test tự đóng không làm teardown thất bại.

Test sao chép payload xác nhận một chi tiết của fake: caller sửa dictionary đầu vào sau khi publish không thay đổi thông báo đã lưu. Nó không chứng minh một broker bên ngoài đã nhận thông báo.

## 9. Hai loại scope trong kiểm thử bất đồng bộ

Có hai câu hỏi phải trả lời riêng:

- `scope`: pytest giữ cùng một đối tượng fixture trong bao lâu?
- `loop_scope`: coroutine setup và teardown của fixture chạy trên loop cấp nào?

Theo [quy tắc decorator v1.2.0](https://pytest-asyncio.readthedocs.io/en/v1.2.0/reference/decorators/index.html), loop scope của async fixture phải bằng hoặc rộng hơn caching scope của nó. Chẳng hạn, `scope="module", loop_scope="function"` không hợp lệ. Ngoài quy tắc này, test sử dụng tài nguyên bị ràng buộc với loop cũng phải chạy trên đúng loop của tài nguyên.

| Fixture cache | Loop của fixture | Loop của test dùng hộp thư | Đánh giá |
|---|---|---|---|
| `function` | `function` | `function` | Lựa chọn mặc định của bài |
| `module` | `module` | `module` | Có thể dùng nếu cô lập được trạng thái |
| `function` | `module` | `module` | Đối tượng mới mỗi test, cùng loop module |
| `module` | `function` | Bất kỳ | Vòng đời fixture và loop không hợp lệ |
| `module` | `module` | `function` | Fixture hợp lệ nhưng hộp thư ví dụ bị dùng sai loop |

Không đổi mọi thứ thành `session` để chữa lỗi “different loop”. Trước hết tìm nơi tạo, dùng và đóng client. Một client được tạo ở cấp module lúc import hoặc qua `asyncio.run` riêng có thể giữ loop khác với test.

Bên trong test đã được đánh dấu asyncio, dùng `await`, không lồng lời gọi `asyncio.run`. Hàm `asyncio.run` quản lý và đóng loop riêng, đồng thời không được gọi khi cùng thread đã có loop đang chạy. Xem [tài liệu runner của Python 3.12](https://docs.python.org/3.12/library/asyncio-runner.html).

### Nếu thật sự cần loop module

Đoạn sau là **biến thể mở rộng**, không phải thay thế cần thiết cho fixture mặc định. Có thể đặt riêng trong `tests/adapters/test_shared_loop.py`. Nó giữ hộp thư cấp module nhưng xóa trạng thái trước và sau từng test dùng hộp thư đó:

```python
import pytest
import pytest_asyncio

from noteapp.adapters import InMemoryMailbox

pytestmark = [
    pytest.mark.adapter,
    pytest.mark.asyncio(loop_scope="module"),
]


@pytest_asyncio.fixture(scope="module", loop_scope="module")
async def shared_mailbox():
    resource = InMemoryMailbox()
    try:
        yield resource
    finally:
        await resource.aclose()


@pytest_asyncio.fixture(scope="function", loop_scope="module")
async def empty_mailbox(shared_mailbox):
    shared_mailbox.messages.clear()
    try:
        yield shared_mailbox
    finally:
        shared_mailbox.messages.clear()


async def test_shared_mailbox_records(empty_mailbox):
    await empty_mailbox.publish("notes.created", {"id": "n-1"})
    assert empty_mailbox.messages == [("notes.created", {"id": "n-1"})]


async def test_shared_mailbox_is_empty_for_each_test(empty_mailbox):
    assert empty_mailbox.messages == []
```

Đây là phép đánh đổi: ít lần tạo tài nguyên hơn nhưng phải duy trì lớp cô lập trạng thái. Không thêm test đóng `shared_mailbox` ở giữa module, vì thao tác đó phá tài nguyên của các test còn lại. Với hộp thư RAM rẻ như ví dụ này, fixture function vẫn đơn giản hơn.

### Không dùng thời gian ngủ làm điều kiện đồng bộ

Một tác vụ nền có thể tạo cảm giác cần `await asyncio.sleep(0.1)` rồi assert. Khoảng ngủ không chứng minh công việc đã hoàn tất. Nếu mã thực sự tạo task, test nên giữ tham chiếu và await task, hoặc chờ tín hiệu hoàn tất có giới hạn. Bên tạo task phải chịu trách nhiệm await hoặc hủy rồi await nó khi teardown; không để loop đóng thay cho quản lý vòng đời. Những nguyên tắc về task và hủy task nằm trong [tài liệu asyncio Tasks](https://docs.python.org/3.12/library/asyncio-task.html).

Ví dụ chính không cần task nền nào: `publish` chỉ sửa dữ liệu trong RAM. Không thêm task, timeout hoặc sleep nếu hợp đồng không yêu cầu chúng.

## 10. Áp dụng cùng tư duy cho các adapter của ứng dụng

Các test ở trên cố ý không phụ thuộc framework để giữ rõ ranh giới. Khi tích hợp vào ứng dụng lớn hơn, xác định chủ sở hữu tài nguyên trước khi chọn fixture:

| Adapter ở dự án thực | Cách chuyển tư duy từ bài học | Điều cần tránh |
|---|---|---|
| CLI | Gọi hàm xử lý với port giả; thu stdout bằng `capsys` khi cần | Gọi shell thật chỉ để kiểm tra một chuỗi hiển thị |
| Lưu trữ SQL | Tách hợp đồng repository khỏi chính sách giao dịch; quản lý vòng đời kết nối trong fixture tích hợp riêng | Kết luận fake dictionary chứng minh constraint hay transaction của DB |
| HTTP đồng bộ/WSGI | Chọn client test có API đồng bộ; thay dependency qua điểm dựng ứng dụng | Thêm async marker chỉ vì dự án có một vài hàm async |
| HTTP bất đồng bộ/ASGI | Giữ startup, client, request và shutdown trong vòng đời loop tương thích | Tạo async client toàn cục rồi chia cho test khác loop |
| Tác vụ nền | Gọi phần xử lý với thông điệp giả; tách kiểm thử broker khỏi nghiệp vụ | Đẩy thông điệp vào hàng đợi thật trong unit test |
| API bên ngoài | Kiểm tra ánh xạ request/response qua transport giả ở adapter | Mock luôn chính phương thức ánh xạ đang cần kiểm tra |

Đây là chỉ dẫn thiết kế, không phải một cấu hình client chung cho mọi framework. Test client đồng bộ có thể tự quản lý loop hoặc thread nội bộ. Khi dùng nó, không đưa trực tiếp tài nguyên async tạo ở loop của pytest sang client đó nếu thư viện không bảo đảm hỗ trợ. Kiểm thử in-process cũng chưa kiểm chứng cấu hình reverse proxy, TLS hay triển khai nhiều worker.

Trong bộ test offline, dependency của ứng dụng phải được truyền từ fixture hoặc application factory. Không có nhánh “nếu thiếu cấu hình test thì dùng URL mặc định của production”. Các dữ liệu `n-1`, tiêu đề và thông báo trong bài đều là dữ liệu giả.

## Ví dụ hoàn chỉnh

**Kịch bản:** Với mã `n-7` và tiêu đề đầu vào `"  Lên   kế hoạch  "`, bộ kiểm thử cần chứng minh use case trả về `"Lên kế hoạch"`, adapter lưu đúng tiêu đề và hộp thư RAM nhận đúng một thông báo. Cùng kịch bản được áp dụng cho RAM và JSON qua fixture `store`; nhánh ngoại lệ dùng tiêu đề chỉ chứa khoảng trắng và không được tạo dữ liệu hay thông báo mới.

Các file ứng dụng, cấu hình và fixture ở trên là phần nền của sản phẩm mẫu. Module `tests/adapters/test_note_workflow.py` dưới đây hoàn thiện luồng đầu-cuối cục bộ, không khởi động dịch vụ hay gửi thông báo ra ngoài:

```python
import pytest

from noteapp.services import announce_title, create_note

pytestmark = [pytest.mark.adapter, pytest.mark.asyncio]


async def test_create_and_announce_note(store, mailbox):
    note_id = "n-7"
    raw_title = "  Lên   kế hoạch  "

    title = create_note(store, note_id, raw_title)
    await announce_title(mailbox, note_id, raw_title)

    assert title == "Lên kế hoạch"
    assert store.get(note_id) == "Lên kế hoạch"
    assert mailbox.messages == [
        ("notes.created", {"id": "n-7", "title": "Lên kế hoạch"})
    ]


async def test_invalid_note_leaves_adapters_unchanged(store, mailbox):
    store.save("n-old", "Giữ lại")
    raw_title = " \n\t "

    with pytest.raises(ValueError, match="title is empty"):
        create_note(store, "n-7", raw_title)
    with pytest.raises(ValueError, match="title is empty"):
        await announce_title(mailbox, "n-7", raw_title)

    assert store.get("n-7") is None
    assert store.get("n-old") == "Giữ lại"
    assert mailbox.messages == []
```

**Đầu ra kỳ vọng:** Mỗi test có hai biến thể `ram` và `json-file`, nên riêng module này có bốn ca. Ca hợp lệ cho cặp dữ liệu lưu và thông báo khớp nhau; ca không hợp lệ giữ nguyên bản ghi cũ, không tạo `n-7` và để hộp thư rỗng. Đây là tiêu chí đọc đối chiếu, không phải kết quả thực thi đã đo.

**Phân tích thiết kế:**

1. Dùng adapter thật cục bộ thay vì mock trong luồng này để phát hiện lỗi nối use case với hợp đồng đọc/ghi và payload; unit test ở phần trước vẫn giữ trách nhiệm kiểm tra tương tác qua mock.
2. Tham số hóa tại fixture chỉ nhân kịch bản theo implementation cần so sánh. Không nhân mọi tổ hợp chuỗi chuẩn hóa lên mọi adapter, vì các biên chuỗi đã có unit test riêng.
3. `mailbox` function và loop function đi cùng nhau, còn store và đường dẫn tạm cũng được tạo mới cho từng ca. Vì vậy không cần reset lịch sử hoặc nhờ test trước dọn dữ liệu.
4. Nhánh lỗi kiểm tra cả dữ liệu không được tạo lẫn dữ liệu cũ không bị mất, thay vì chỉ bắt ngoại lệ. Hai use case đang được gọi tuần tự bởi test, chưa có một giao dịch chung: nếu lưu thành công nhưng phát thông báo lỗi, bài này không hứa rollback hay retry. Khi cần tính nguyên tử, phải thiết kế một hợp đồng khác và thêm test cho nó.

## 11. Quan sát bộ test mà không che mất lỗi

Với các file ví dụ đã chuẩn bị và môi trường đã có phụ thuộc, những lệnh sau minh họa cách chọn và chẩn đoán test từ thư mục `notebook-demo`:

```bash
python -m pytest tests/unit -q
python -m pytest tests/adapters -q
python -m pytest -m adapter -q
python -m pytest tests/adapters/test_store_contract.py --collect-only -q
python -m pytest tests/adapters/test_store_contract.py --fixtures-per-test
python -m pytest tests/adapters/test_async_mailbox.py --setup-show -q
```

Các lệnh này là hướng dẫn cho môi trường thực hành, không phải báo cáo rằng ví dụ đã được thực thi. Chạy từ thư mục gốc giúp Python tìm package `noteapp` trong bố cục minh họa; khi chuyển sang bố cục `src/`, cần cài package theo cấu hình dự án thay vì chép tùy tiện các đoạn sửa `sys.path` vào từng test.

`--collect-only` vẫn nạp cấu hình, plugin và import module, nên không phải sandbox cho mã có side effect. Đó là lý do mọi module của ví dụ chỉ chứa định nghĩa và không tự khởi động ứng dụng.

Khi đọc kết quả, phân biệt:

- **FAIL:** test chạy tới phép kiểm tra nhưng hành vi không đúng kỳ vọng.
- **ERROR ở setup:** fixture không dựng được điều kiện ban đầu; test có thể chưa chạy.
- **ERROR ở teardown:** kết quả thân test không thay thế được yêu cầu cleanup; cần sửa việc thu hồi tài nguyên.
- **Warning về coroutine chưa được await hoặc tài nguyên chưa đóng:** không bỏ qua chỉ vì assertion đã xanh.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| `fixture 'store' not found` | Sai tên hoặc đặt `conftest.py` ngoài phạm vi tìm kiếm; setup không dựng được store | Đặt fixture tại `tests/conftest.py`, dùng đối số `store` đúng tên; không import fixture bằng tay để che lỗi |
| `ScopeMismatch` | Fixture `session` yêu cầu `tmp_path` cấp function; tài nguyên phụ thuộc hết vòng đời quá sớm | Thu hẹp fixture về function; chỉ dùng `tmp_path_factory` khi thật sự cần thư mục session |
| Nhận async generator thay vì hộp thư | Dùng `@pytest.fixture` cho async fixture trong strict mode; plugin không tiếp quản setup/teardown | Đổi sang `@pytest_asyncio.fixture`, giữ marker asyncio trên test và cấu hình plugin phù hợp |
| `Event loop is closed` | Client bị giữ sau khi loop tạo nó đã đóng; cleanup hoặc lần dùng sau thất bại | Không giữ client async toàn cục; tạo trong async fixture và await đóng trước khi loop của fixture kết thúc |
| `attached to a different loop` hoặc lỗi guard của hộp thư | Fixture dùng loop module nhưng test dùng loop function; tài nguyên chạy sai loop dù chưa đóng | Trở về function cho cả hai, hoặc đặt `loop_scope="module"` cho cả fixture và marker của nhóm test liên quan |
| Mock báo đã gọi nhưng tác vụ không diễn ra | Thiếu `await` và chỉ dùng `assert_called_once_with`; test xanh giả | Await use case, dùng `assert_awaited_once_with` cho async port và kiểm tra trạng thái fake ở contract test |
| Chạy riêng thì đạt, chạy cả nhóm thì lỗi | Dữ liệu mutable, môi trường hoặc lịch sử mock được chia sẻ; test phụ thuộc thứ tự | Tạo store và mock theo function, dùng `monkeypatch.setenv`/`delenv`, bỏ phụ thuộc vào test khác để reset |
| Test nào cũng đạt dù adapter hỏng | Mock thay luôn `save`/`get` của adapter cần xác minh; không còn chạy phần mã có lỗi | Giữ `JsonTitleStore` thật trên `tmp_path` trong contract test; chỉ mock port ở unit test của use case |

Không chữa bằng cách thêm `sleep`, bỏ marker strict, vô hiệu hóa cảnh báo hàng loạt hoặc dựa vào thứ tự file. Trước tiên xác định test muốn chứng minh hành vi nào và tài nguyên thuộc về ai.

## Bài thực hành

Các bài tập sau chỉ dùng dữ liệu giả và adapter cục bộ trong bài. Không cần truy cập dịch vụ khác.

1. **Biên độ dài sau chuẩn hóa:** Bổ sung ca `"  " + "x" * 80 + "  "` cho `normalize_title`. Đầu ra cần có là một `pytest.param` có ID rõ ràng, giá trị kỳ vọng và giải thích vì sao chuỗi hợp lệ hoặc không hợp lệ theo thứ tự xử lý của hàm.
2. **Hợp đồng nhiều khóa:** Với fixture `store`, lưu hai khóa `n-1` và `n-2` cùng tiêu đề `"Cùng tiêu đề"`, rồi sửa riêng `n-1` thành `"Đã sửa"`. Viết một test đọc đối chiếu cả hai khóa trước và sau sửa; test phải chạy cho cả RAM và JSON.
3. **Ngoại lệ async:** Dùng mock có spec của `MessagePort`, cho `publish` ném `RuntimeError("offline failure")` khi await. Viết test gọi `announce_title` với `n-3`, `"  Bản   thử  "`; đầu ra là test xác nhận lỗi đi lên, port chỉ được await một lần với payload đã chuẩn hóa và không có retry ngầm.
4. **Thiết kế vòng đời:** Cho fixture `mailbox` có `scope="module", loop_scope="module"`, nhưng test vẫn dùng loop function. Nộp bảng tạo/dùng/đóng ghi loop ở mỗi bước, chỉ ra bước sai và viết hai cấu hình sửa hợp lệ; chọn cấu hình phù hợp hơn với hộp thư RAM rẻ.
5. **Cô lập test double:** Một mock `MessagePort` cấp module phục vụ ba test, mỗi test gọi `announce_title` một lần với ID lần lượt `n-1`, `n-2`, `n-3`, tiêu đề `"Nháp"`. Test thứ ba thấy `await_count == 3`. Viết fixture và một test được tham số hóa ba ID sao cho từng ca chỉ thấy một await, không dùng `reset_mock` từ test khác.
6. **Ranh giới bằng chứng:** Đánh giá nhận định: “Contract test trên `InMemoryTitleStore` đã đạt, nên adapter PostgreSQL mới cũng đúng.” Đầu ra là kế hoạch ba lớp kiểm thử nêu rõ phụ thuộc của từng lớp và ít nhất hai hành vi riêng của cơ sở dữ liệu cần xác minh. Chỉ lập kế hoạch, không kết nối cơ sở dữ liệu hay bổ sung tài khoản thật.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. Thêm `pytest.param("  " + "x" * 80 + "  ", "x" * 80, id="trim-before-length")` vào bảng ca hợp lệ. Hàm chuẩn hóa khoảng trắng trước rồi mới tính `len`, nên phần tiêu đề sau xử lý còn đúng 80 ký tự.
2. Có thể thêm test sau vào module hợp đồng đã có. Một test giữ trọn hành vi để không phụ thuộc thứ tự chạy; fixture tham số hóa tự áp dụng cho hai adapter.

   ```python
   def test_same_title_does_not_merge_keys(store):
       store.save("n-1", "Cùng tiêu đề")
       store.save("n-2", "Cùng tiêu đề")
       assert store.get("n-1") == "Cùng tiêu đề"
       assert store.get("n-2") == "Cùng tiêu đề"
       store.save("n-1", "Đã sửa")
       assert store.get("n-1") == "Đã sửa"
       assert store.get("n-2") == "Cùng tiêu đề"
   ```

3. Với các import ở `test_services.py`, test sau thể hiện chính sách truyền lỗi; phép kiểm tra “once” cũng phát hiện việc retry ngoài hợp đồng.

   ```python
   @pytest.mark.asyncio
   async def test_publish_error_is_not_retried():
       messages = create_autospec(MessagePort, instance=True, spec_set=True)
       messages.publish.side_effect = RuntimeError("offline failure")
       with pytest.raises(RuntimeError, match="offline failure"):
           await announce_title(messages, "n-3", "  Bản   thử  ")
       messages.publish.assert_awaited_once_with(
           "notes.created", {"id": "n-3", "title": "Bản thử"}
       )
   ```

4. Bảng hiện tại là tạo = module, dùng = function, đóng = module; bước dùng không cùng loop với hộp thư. Cách A: fixture `scope="function", loop_scope="function"` và `@pytest.mark.asyncio(loop_scope="function")`. Cách B: fixture `scope="module", loop_scope="module"` và `@pytest.mark.asyncio(loop_scope="module")`, kèm fixture dọn trạng thái từng ca như biến thể ở trên. Chọn A cho RAM vì tránh phải bảo vệ một đối tượng mutable dùng chung.
5. Fixture function tạo mock mới giải quyết nguyên nhân thay vì xóa lịch sử sau khi đã chia sẻ. Trong module test có các import tương ứng:

   ```python
   @pytest.fixture
   def message_port():
       return create_autospec(MessagePort, instance=True, spec_set=True)

   @pytest.mark.asyncio
   @pytest.mark.parametrize("note_id", ["n-1", "n-2", "n-3"])
   async def test_each_case_has_own_mock(message_port, note_id):
       await announce_title(message_port, note_id, "Nháp")
       message_port.publish.assert_awaited_once_with(
           "notes.created", {"id": note_id, "title": "Nháp"}
       )
   ```

6. Nhận định sai vì RAM không thực thi mã SQL. Lớp unit kiểm tra use case bằng mock port, lớp contract áp cùng hành vi đọc/ghi lên từng implementation, lớp tích hợp cơ sở dữ liệu kiểm tra adapter thật trong môi trường thử nghiệm cô lập được phê duyệt. Lớp cuối cần xác minh constraint và rollback giao dịch, có thể thêm ánh xạ kiểu dữ liệu. Việc có một nhóm tích hợp riêng không làm unit test phụ thuộc vào DB; bài này chỉ thiết kế nhóm đó, không thực thi.

</details>

## Câu hỏi tự kiểm tra

1. Nếu test khai báo đối số fixture theo thứ tự khác, pytest có bắt buộc setup chúng theo thứ tự đối số không? Nên mô tả thứ tự phụ thuộc bằng cách nào?
2. Vì sao fixture chỉ trả một dictionary thường không cần `yield`, còn tài nguyên giữ kết nối mở lại cần một cơ chế cleanup?
3. `@pytest.mark.parametrize` và `params` trên fixture khác nhau ở đối tượng biến thiên nào? Khi nào việc kết hợp cả hai gây lặp thừa?
4. `spec_set=True` có chứng minh adapter thật lưu dữ liệu bền vững không? Nó bảo vệ điều gì khác?
5. Vì sao patch `noteapp.config.load_label` có thể không thay nhãn do `display_title` sử dụng sau khi đã import `services`?
6. Nếu gọi `python -m pytest --collect-only`, mã ở cấp module có được bảo đảm không chạy không? Điều đó dẫn tới quy tắc tổ chức module nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không. Thứ tự phụ thuộc phải thể hiện bằng đối số của chính fixture, ví dụ fixture B nhận A khi cần A được dựng trước; vị trí tên trong chữ ký test không phải cơ chế phối hợp tài nguyên.
2. Dictionary không giữ tài nguyên cần đóng nên `return` có thể đủ. Kết nối cần được thu hồi kể cả khi assertion thất bại, vì vậy dùng yield fixture với `finally` hoặc context manager phù hợp; không suy ra mọi fixture đều phải có `yield`.
3. Decorator trên test biến thiên các dữ liệu/đầu vào của hành vi; fixture params biến thiên cách dựng tài nguyên hoặc implementation. Nếu chuẩn hóa chuỗi là nghiệp vụ độc lập với adapter, nhân mọi chuỗi với mọi adapter chỉ lặp cùng bằng chứng.
4. Không. Nó giới hạn thuộc tính theo spec, còn autospec kiểm soát chữ ký gọi; mock vẫn không thực thi lưu trữ thật. Độ bền cần test phù hợp với adapter và môi trường của nó.
5. `from noteapp.config import load_label` tạo liên kết tên trong namespace `services`. Hàm đang đọc liên kết đó, nên cần patch `noteapp.services.load_label`, không phải chỉ đổi thuộc tính nơi hàm được định nghĩa.
6. Không. Pytest vẫn import module khi thu thập, nên side effect cấp module vẫn có thể xảy ra. Giữ cấp module là định nghĩa và cấu hình tĩnh, đưa việc tạo/đóng tài nguyên vào fixture hay điểm dựng ứng dụng có chủ sở hữu rõ ràng.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi test nêu được hành vi hoặc hợp đồng nó kiểm chứng; unit test dùng mock không bị mô tả là đã kiểm chứng adapter thật.
- [ ] Fixture mutable dùng scope function hoặc có quy trình cô lập trạng thái riêng được chỉ ra rõ ràng.
- [ ] Fixture không yêu cầu dependency có scope hẹp hơn chính nó; đường dẫn JSON được cấp qua `tmp_path` thay vì đường dẫn cố định.
- [ ] Các ca tham số có kỳ vọng và ID phân biệt được; dữ liệu mutable không vô tình dùng chung giữa các ca.
- [ ] Mock có spec, patch đúng nơi tên được tra cứu và không thay luôn phần hành vi đang cần kiểm tra.
- [ ] Async test và async fixture được nhận diện đúng trong strict mode; không dùng `asyncio.run` bên trong coroutine test.
- [ ] Tài nguyên ràng buộc loop được tạo, dùng và đóng trên loop tương thích; loop scope không hẹp hơn cache scope.
- [ ] Test async kiểm tra await đúng payload; test đầu vào sai kiểm tra không tạo tác dụng phụ và test lỗi port ghi rõ chính sách truyền lỗi/retry.
- [ ] Cleanup nằm trong fixture hoặc context manager phù hợp, vẫn có đường chạy khi thân test thất bại; không dùng sleep để che lỗi đồng bộ.
- [ ] Mọi ví dụ chỉ dùng RAM, nhãn giả và tệp tạm; import/collection không tự khởi động dịch vụ hoặc kết nối production.
- [ ] Bản thảo phân biệt rõ kết quả kỳ vọng với kết quả đã chạy; hướng dẫn không bỏ qua warning về coroutine hay tài nguyên chưa đóng.

## 12. Những điều cần giữ khi đưa vào dự án

Một bộ kiểm thử đáng tin có thể giải thích ngắn gọn bốn điều: đang kiểm tra hợp đồng nào, trạng thái nào được tạo mới, ranh giới nào được thay thế, và ai thu hồi tài nguyên. Fixture giải quyết vòng đời; tham số hóa giải quyết biến thể; mock giải quyết quan sát tương tác; cấu hình loop giải quyết nơi coroutine và tài nguyên async cùng tồn tại.

Với ví dụ này, lựa chọn mặc định là **mỗi test một store, mỗi test một mock, mỗi test async một loop**. Chỉ chia sẻ tài nguyên khi có lợi ích đo được và có cách ngăn rò trạng thái rõ ràng. Một test đạt phải là bằng chứng cho hành vi của ứng dụng, không chỉ là bằng chứng rằng cấu hình mock khớp với chính test đó.

## Tài liệu tham khảo

- [pytest 8.4 — Fixtures](https://docs.pytest.org/en/8.4.x/how-to/fixtures.html): Tra cứu dependency, scope, yield fixture và quy tắc teardown khi setup hoặc test thất bại.
- [pytest 8.4 — Parametrizing tests](https://docs.pytest.org/en/8.4.x/how-to/parametrize.html): Đối chiếu tham số hóa test, fixture và cách pytest truyền giá trị tham số.
- [Python 3.12 — unittest.mock](https://docs.python.org/3.12/library/unittest.mock.html): Tra cứu autospec, spec_set, AsyncMock, side_effect và phép kiểm tra call/await.
- [pytest-asyncio 1.2.0 — Decorators](https://pytest-asyncio.readthedocs.io/en/v1.2.0/reference/decorators/index.html): Đối chiếu quan hệ giữa caching scope của async fixture và loop scope.
- [pytest-asyncio 1.2.0 — Configuration](https://pytest-asyncio.readthedocs.io/en/v1.2.0/reference/configuration.html): Tra cứu strict mode cùng cấu hình loop scope mặc định của fixture và test theo đúng mốc phiên bản bài dùng.
- [Python 3.12 — Coroutines and Tasks](https://docs.python.org/3.12/library/asyncio-task.html): Tra cứu quản lý task, await và hủy task khi thiết kế teardown cho biến thể có tác vụ nền.
