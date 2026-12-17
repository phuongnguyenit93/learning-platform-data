# Nghiệm thu nhánh đã chọn bằng kiểm thử HTTP, quyền truy cập, dữ liệu và lệnh chạy WSGI hoặc ASGI

> **Trọng tâm bài học:** Nối hợp đồng HTTP, quyền của từng danh tính, dữ liệu đã lưu và câu lệnh WSGI/ASGI thành bằng chứng nghiệm thu cho nhánh framework đã chọn. **Nguyên tắc cốt lõi:** Chỉ kết luận trong phạm vi đã kiểm chứng; một phản hồi thành công hay bộ kiểm thử trong tiến trình không thay thế việc xác nhận dữ liệu bền vững và điểm vào máy chủ thực.

## Mục tiêu học tập

- Lập ma trận chấp nhận có mã HTTP, nội dung phản hồi và bằng chứng dữ liệu tương ứng.
- Viết kiểm thử tách biệt xác thực, quyền thao tác và quyền đọc tài nguyên bằng danh tính giả định trước.
- Kiểm chứng giao dịch đã lưu bằng cách đóng ứng dụng rồi mở lại cùng kho dữ liệu thử.
- Chọn và giải thích câu lệnh máy chủ phù hợp với điểm vào WSGI hoặc ASGI của nhánh đang dùng.
- Tổng hợp bằng chứng chạy thực tế và chỉ rõ các hạng mục chưa đủ cơ sở nghiệm thu.

Chọn được framework mới chỉ trả lời câu hỏi “xây bằng gì”. Nghiệm thu nhánh đã chọn phải trả lời được “ứng dụng có làm đúng việc, với đúng người, đúng dữ liệu và đúng cách khởi chạy hay không”. Một màn hình mở được hoặc một phản hồi `200 OK` chưa đủ để trả lời bốn câu hỏi đó.

Trong phạm vi xây dựng và phát hành ứng dụng Python, nhánh web còn phải kết nối được với môi trường phụ thuộc, kho dữ liệu và máy chủ chạy ứng dụng. Bài này dùng một ứng dụng ghi chú nhỏ để tạo bằng chứng nghiệm thu có thể lặp lại. Ví dụ triển khai đầy đủ chọn **FastAPI + ASGI + Uvicorn + SQLite**. Nếu nhánh của dự án là Flask hoặc Django, giữ nguyên cách đặt tiêu chí và thay bộ gá kiểm thử, cấu hình dữ liệu, điểm vào máy chủ cho đúng nhánh; không phải đổi framework chỉ để làm bài.

Bài thực hành đi từ hợp đồng nghiệp vụ đến kiểm thử trong tiến trình, kiểm tra dữ liệu sau khi mở lại ứng dụng và cuối cùng là yêu cầu HTTP qua một máy chủ thực. Những kiểm tra quyền truy cập chỉ xác nhận ranh giới đã thiết kế trên bản triển khai đúng, bằng tài khoản và dữ liệu giả của chính bài học.

## 1. Chốt hợp đồng nghiệm thu trước khi viết phép kiểm tra

### Phạm vi của ứng dụng mẫu

Ứng dụng cho phép một người tạo và đọc lại ghi chú của mình:

- Alice có danh tính được phép tạo và đọc ghi chú của Alice.
- Bob có danh tính được phép tạo và đọc ghi chú của Bob.
- Một danh tính chỉ đọc của Alice được xem ghi chú của Alice nhưng không được tạo mới.
- Nội dung ghi chú có trường `title`, sau khi bỏ khoảng trắng hai đầu phải còn từ 1 đến 120 ký tự. Giới hạn 120 được kiểm tra cả trên giá trị đầu vào trước khi chuẩn hóa.
- Máy chủ tự gán chủ sở hữu từ danh tính đã xác thực. Dữ liệu gửi lên không có trường chọn chủ sở hữu.
- Ghi chú thuộc người khác được biểu diễn như tài nguyên không tìm thấy. Đây là chính sách của ví dụ, không phải quy tắc bắt buộc cho mọi API.
- Điểm kiểm tra `/health/live` chỉ cho biết tiến trình có phục vụ HTTP. Nó không cam kết cơ sở dữ liệu hay các dịch vụ phụ thuộc đều sẵn sàng.

Có ba token giả, mỗi token ánh xạ đến một danh tính và tập quyền. Cách này giúp kiểm tra độc lập xác thực, phân quyền và lọc dữ liệu mà không cần dựng một dịch vụ đăng nhập. **Đây không phải thiết kế quản lý danh tính để phát hành cho người dùng thật.** Dự án thật cần quy trình cấp, thu hồi, luân chuyển thông tin xác thực và bảo vệ đường truyền phù hợp.

### Ma trận chấp nhận

| Mã | Điều kiện và thao tác | Kết quả HTTP | Bằng chứng dữ liệu hoặc vận hành |
|---|---|---|---|
| H1 | Gọi `/health/live` | `200`, JSON `{"status":"ok"}` | Không dùng làm bằng chứng sẵn sàng của cơ sở dữ liệu |
| H2 | Alice tạo ghi chú hợp lệ | `201`, JSON đúng hợp đồng, có `Location` | Một bản ghi thuộc Alice được lưu |
| H3 | Alice đọc đường dẫn trả về | `200`, cùng ID và tiêu đề | Không dựa vào ID được viết cứng |
| A1 | Đọc ghi chú mà không có danh tính | `401`, có thử thách Bearer | Không trả nội dung ghi chú |
| A2 | Danh tính chỉ đọc tạo ghi chú hợp lệ | `403` | Số bản ghi không tăng |
| A3 | Bob đọc ID ghi chú của Alice trong bộ dữ liệu thử | `404` theo hợp đồng | Không trả nội dung hoặc chủ sở hữu của Alice |
| D1 | Alice gửi tiêu đề chỉ có khoảng trắng | `422` | Số bản ghi không tăng |
| D2 | Mở lại ứng dụng với cùng tệp SQLite | Đọc lại được ghi chú qua HTTP | Dữ liệu không chỉ nằm trong bộ nhớ của đối tượng ứng dụng |
| R1 | Chạy đúng điểm vào ASGI rồi gửi yêu cầu qua TCP | Tạo và đọc được ghi chú | Ghi lại câu lệnh, môi trường, địa chỉ và kết quả |

Mã trạng thái là một phần của hợp đồng. Chẳng hạn, `401` thể hiện yêu cầu chưa có danh tính hợp lệ; `403` thể hiện danh tính hợp lệ nhưng thiếu quyền cho thao tác. Không thay thế tất cả bằng `200` kèm chuỗi “error”, cũng không cho phép bất kỳ mã `4xx` nào đều tính là đạt.

### Luồng thu thập bằng chứng

```mermaid
flowchart TD
    A["Chốt hợp đồng H1–R1"] --> B["Chuẩn bị môi trường và kho dữ liệu thử riêng"]
    B --> C["Kiểm thử HTTP, danh tính và quyền trong tiến trình"]
    C --> D["Đóng ứng dụng, mở lại cùng kho dữ liệu"]
    D --> E["Chạy điểm vào WSGI hoặc ASGI qua máy chủ thật"]
    E --> F["Gửi HTTP qua TCP và đọc lại sau khi thay tiến trình"]
    F --> G{"Mọi tiêu chí bắt buộc có bằng chứng đạt?"}
    G -->|Có| H["Chốt hồ sơ và liệt kê phần chưa nghiệm thu"]
    G -->|Không| I["Ghi lớp sai khác, sửa đúng phạm vi"]
    I --> B
```

Nhánh “Không” không cho phép hạ tiêu chí để hợp thức hóa kết quả. Sau khi sửa, chạy lại nhóm tiêu chí bị ảnh hưởng trong cùng một tập phiên bản phụ thuộc.

## 2. Sản phẩm mẫu: nghiệm thu ứng dụng ghi chú đầu-cuối

**Bối cảnh và đầu vào:** Nhóm cần quyết định giữ nhánh FastAPI cho ứng dụng ghi chú, dùng ba danh tính giả Alice, Bob và người chỉ đọc của Alice cùng một tệp SQLite riêng. Dữ liệu thành công là tiêu đề `"  Chuẩn bị bản phát hành  "`; các ca biên gồm tiêu đề trắng, dài 121 ký tự và yêu cầu tạo của danh tính chỉ đọc. Chỉ thao tác trên bản triển khai đúng bên dưới, không sửa ứng dụng thành bản có lỗi để tái hiện lỗ hổng.

**Sản phẩm đầu ra:** Bộ tệp ứng dụng và kiểm thử đầy đủ ở mục 2–3; lệnh chạy, phép kiểm tra qua TCP và kiểm tra sau khi thay tiến trình ở mục 5; hồ sơ kết luận ở mục 7. Luồng đạt phải tạo được ghi chú đã chuẩn hóa, đọc lại đúng người, từ chối các thao tác ngoài hợp đồng mà không ghi thêm dữ liệu và giữ được bản ghi khi mở lại cùng tệp. Các điểm phân tích thiết kế nằm ngay sau mã ứng dụng; nhánh ngoại lệ được thể hiện bằng các kiểm thử `401`, `403`, `404`, `422` với dữ liệu giả được dựng trước.

### Tệp và môi trường của ví dụ

Cấu trúc minh họa dưới đây là các tệp người học tạo trong dự án thực hành của mình:

```text
project/
├── webaccept/
│   ├── __init__.py
│   └── app.py
├── tests/
│   └── test_acceptance.py
└── var/                         # dữ liệu cục bộ, không đưa vào mã nguồn
```

Dùng Python 3.11 trở lên và một môi trường ảo riêng. Các ví dụ model sử dụng API Pydantic 2. Từ thư mục `project`, có thể chuẩn bị môi trường khám phá như sau trên shell POSIX:

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install fastapi 'pydantic>=2,<3' uvicorn httpx pytest
```

Đây là lệnh cài ban đầu, **chưa phải đặc tả phụ thuộc có thể tái tạo cho bản phát hành**. Sau khi tổ hợp phiên bản đã qua nghiệm thu, lưu phiên bản thực tế trong hồ sơ chạy; dự án có công cụ khóa phụ thuộc thì dùng đúng tệp khóa và quy trình cài đặt của dự án đó. Không nâng phụ thuộc giữa lúc chạy hai phần của cùng một đợt nghiệm thu.

```bash
python --version
python -m pip freeze
```

`fastapi` phục vụ lớp HTTP, `pydantic` mô tả và kiểm tra dữ liệu, `uvicorn` chạy ASGI, `httpx` được dùng bởi bộ gá HTTP của FastAPI, còn `pytest` điều phối kiểm thử. Ví dụ dùng `sqlite3` trong thư viện chuẩn thay vì thêm ORM để người học nhìn rõ thời điểm mở kết nối, ghi giao dịch và đọc dữ liệu.

### Bản triển khai đúng để nghiệm thu

Tệp `webaccept/__init__.py` có thể để trống. Nội dung `webaccept/app.py`:

```python
from collections.abc import Iterator, Mapping
from contextlib import asynccontextmanager, contextmanager
from dataclasses import dataclass
from pathlib import Path
import os
import secrets
import sqlite3

from fastapi import Depends, FastAPI, HTTPException, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field, field_validator


@dataclass(frozen=True)
class Principal:
    user_id: str
    can_write: bool


class NoteCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=120)

    @field_validator("title")
    @classmethod
    def normalize_title(cls, value: str) -> str:
        title = value.strip()
        if not title:
            raise ValueError("title must contain visible text")
        return title


class NoteView(BaseModel):
    id: int
    title: str


@contextmanager
def open_db(db_path: Path) -> Iterator[sqlite3.Connection]:
    connection = sqlite3.connect(db_path, timeout=5)
    connection.row_factory = sqlite3.Row
    try:
        yield connection
    finally:
        connection.close()


def build_app(
    db_path: Path,
    identities: Mapping[str, Principal],
) -> FastAPI:
    db_path = Path(db_path)
    token_table = dict(identities)
    if not token_table:
        raise ValueError("at least one identity is required")
    for token in token_table:
        if (
            not token
            or not token.isascii()
            or any(char.isspace() for char in token)
        ):
            raise ValueError("tokens must be non-empty ASCII without whitespace")
    db_path.parent.mkdir(parents=True, exist_ok=True)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        with open_db(db_path) as connection:
            with connection:
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS notes (
                        id INTEGER PRIMARY KEY,
                        owner_id TEXT NOT NULL,
                        title TEXT NOT NULL
                    )
                    """
                )
        yield

    app = FastAPI(lifespan=lifespan)
    bearer = HTTPBearer(auto_error=False)

    def current_principal(
        credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    ) -> Principal:
        if credentials is not None and credentials.credentials.isascii():
            for token, principal in token_table.items():
                if secrets.compare_digest(credentials.credentials, token):
                    return principal
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    def current_writer(
        principal: Principal = Depends(current_principal),
    ) -> Principal:
        if not principal.can_write:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Write permission required",
            )
        return principal

    @app.get("/health/live")
    def live() -> dict[str, str]:
        return {"status": "ok"}

    @app.post(
        "/notes",
        response_model=NoteView,
        status_code=status.HTTP_201_CREATED,
    )
    def create_note(
        payload: NoteCreate,
        response: Response,
        principal: Principal = Depends(current_writer),
    ) -> NoteView:
        with open_db(db_path) as connection:
            with connection:
                cursor = connection.execute(
                    "INSERT INTO notes (owner_id, title) VALUES (?, ?)",
                    (principal.user_id, payload.title),
                )
                note_id = cursor.lastrowid
        if note_id is None:
            raise RuntimeError("database did not return a note id")
        response.headers["Location"] = f"/notes/{note_id}"
        return NoteView(id=note_id, title=payload.title)

    @app.get("/notes/{note_id}", response_model=NoteView)
    def read_note(
        note_id: int,
        principal: Principal = Depends(current_principal),
    ) -> NoteView:
        with open_db(db_path) as connection:
            row = connection.execute(
                "SELECT id, title FROM notes WHERE id = ? AND owner_id = ?",
                (note_id, principal.user_id),
            ).fetchone()
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Note not found",
            )
        return NoteView(id=row["id"], title=row["title"])

    return app


def create_app() -> FastAPI:
    db_path = Path(os.environ["APP_DB_PATH"])
    if not db_path.is_absolute():
        raise ValueError("APP_DB_PATH must be an absolute file path")
    alice_token = os.environ["APP_ALICE_TOKEN"]
    bob_token = os.environ["APP_BOB_TOKEN"]
    viewer_token = os.environ["APP_VIEWER_TOKEN"]
    if len({alice_token, bob_token, viewer_token}) != 3:
        raise ValueError("each demonstration identity needs a distinct token")
    return build_app(
        db_path,
        {
            alice_token: Principal(user_id="alice", can_write=True),
            bob_token: Principal(user_id="bob", can_write=True),
            viewer_token: Principal(user_id="alice", can_write=False),
        },
    )
```

Một số quyết định trong mã ảnh hưởng trực tiếp đến khả năng nghiệm thu:

- `build_app` nhận tệp dữ liệu và danh tính rõ ràng. Mỗi kiểm thử tạo được ứng dụng riêng, không phụ thuộc biến toàn cục của một bài kiểm thử khác.
- `create_app` là điểm vào vận hành: đọc cấu hình từ môi trường và từ chối cấu hình thiếu hoặc không hợp lệ thay vì tự dùng một thông tin xác thực mặc định.
- Khởi tạo bảng nằm trong vòng đời ứng dụng. Kiểm thử phải đi qua khởi động để có cùng điều kiện với máy chủ. Dự án thật dùng migration có phiên bản thay cho việc coi `CREATE TABLE IF NOT EXISTS` là cơ chế nâng cấp lược đồ.
- Mỗi thao tác mở kết nối SQLite riêng và đóng khi xong. Các endpoint dùng `def` vì đang thực hiện I/O đồng bộ; không đổi thành `async def` rồi cho rằng thao tác SQLite tự trở thành bất đồng bộ.
- Khối `with connection` hoàn tất giao dịch ghi trước khi trả kết quả. Khối quản lý `open_db` đảm nhiệm đóng kết nối; hai việc này không phải một.
- Câu truy vấn đọc kết hợp ID và chủ sở hữu. Model trả về chỉ có `id`, `title`, không lộ trường chủ sở hữu hay thông tin xác thực.
- Không dùng `:memory:` cho ví dụ này: mỗi kết nối riêng có thể nhìn thấy một cơ sở dữ liệu trong bộ nhớ khác. Tệp thử riêng vừa tránh vấn đề đó vừa cho phép kiểm tra mở lại dữ liệu.

Việc so khớp token và các danh tính tĩnh ở đây chỉ là bộ gá học tập. Không ghi token vào log, báo cáo nghiệm thu hay kho mã; token công khai trong ví dụ dưới đây chỉ được dùng tại máy cục bộ với dữ liệu giả.

Điều kiện ASCII ở bước nhận danh tính giữ đầu vào trong phạm vi chuỗi mà bộ gá token này chấp nhận trước khi so khớp. Đầu vào ngoài phạm vi đó được xử lý theo cùng nhánh `401`, không chuyển thành dữ liệu để đưa vào phép so sánh.

## 3. Kiểm thử HTTP và quyền trên cùng hợp đồng

Tệp `tests/test_acceptance.py` dưới đây có thể chạy độc lập với các biến môi trường triển khai. `tmp_path` của pytest cấp thư mục riêng cho từng phép thử; không trỏ các phép thử ghi dữ liệu vào cơ sở dữ liệu phát triển chung hoặc cơ sở dữ liệu thật.

```python
from contextlib import closing
import sqlite3

import pytest
from fastapi.testclient import TestClient

from webaccept.app import Principal, build_app


ALICE = "test-alice-editor"
BOB = "test-bob-editor"
VIEWER = "test-alice-viewer"
IDENTITIES = {
    ALICE: Principal(user_id="alice", can_write=True),
    BOB: Principal(user_id="bob", can_write=True),
    VIEWER: Principal(user_id="alice", can_write=False),
}


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def row_count(db_path):
    with closing(sqlite3.connect(db_path)) as connection:
        return connection.execute("SELECT COUNT(*) FROM notes").fetchone()[0]


@pytest.fixture
def running_app(tmp_path):
    db_path = tmp_path / "notes.sqlite3"
    app = build_app(db_path, IDENTITIES)
    # Context manager runs application startup and shutdown.
    with TestClient(app) as client:
        yield client, db_path


def create_alice_note(client, title="Chuẩn bị bản phát hành"):
    response = client.post(
        "/notes", headers=auth(ALICE), json={"title": title}
    )
    assert response.status_code == 201, response.text
    return response


def test_liveness(running_app):
    client, _ = running_app
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_author_can_create_then_read(running_app):
    client, db_path = running_app
    response = create_alice_note(client, "  Chuẩn bị bản phát hành  ")
    body = response.json()
    assert set(body) == {"id", "title"}
    assert isinstance(body["id"], int) and body["id"] > 0
    assert body["title"] == "Chuẩn bị bản phát hành"
    assert response.headers["content-type"].split(";", 1)[0] == "application/json"
    assert response.headers["location"] == f"/notes/{body['id']}"

    read = client.get(response.headers["location"], headers=auth(ALICE))
    assert read.status_code == 200
    assert read.json() == body
    assert row_count(db_path) == 1


def test_read_only_identity_can_read_own_note(running_app):
    client, _ = running_app
    created = create_alice_note(client)
    response = client.get(created.headers["location"], headers=auth(VIEWER))
    assert response.status_code == 200
    assert response.json() == created.json()


def test_read_requires_identity(running_app):
    client, _ = running_app
    created = create_alice_note(client)
    response = client.get(created.headers["location"])
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    assert response.json() == {"detail": "Authentication required"}


def test_read_only_identity_does_not_create_data(running_app):
    client, db_path = running_app
    before = row_count(db_path)
    response = client.post(
        "/notes", headers=auth(VIEWER), json={"title": "Ghi chú mới"}
    )
    assert response.status_code == 403
    assert response.json() == {"detail": "Write permission required"}
    assert row_count(db_path) == before


def test_other_owner_receives_not_found(running_app):
    client, db_path = running_app
    created = create_alice_note(client)
    response = client.get(created.headers["location"], headers=auth(BOB))
    assert response.status_code == 404
    assert response.json() == {"detail": "Note not found"}
    assert row_count(db_path) == 1


@pytest.mark.parametrize("title", ["   ", "x" * 121])
def test_invalid_title_has_no_write(running_app, title):
    client, db_path = running_app
    before = row_count(db_path)
    response = client.post(
        "/notes", headers=auth(ALICE), json={"title": title}
    )
    assert response.status_code == 422
    assert any(
        error["loc"] == ["body", "title"]
        for error in response.json()["detail"]
    )
    assert row_count(db_path) == before


def test_data_survives_new_application_instance(tmp_path):
    db_path = tmp_path / "persistent-notes.sqlite3"
    with TestClient(build_app(db_path, IDENTITIES)) as first:
        created = create_alice_note(first, "Đối chiếu dữ liệu đã lưu")
        location = created.headers["location"]
        expected = created.json()

    # Read storage after the first application has shut down.
    with closing(sqlite3.connect(db_path)) as connection:
        stored = connection.execute(
            "SELECT owner_id, title FROM notes WHERE id = ?",
            (expected["id"],),
        ).fetchone()
    assert stored == ("alice", "Đối chiếu dữ liệu đã lưu")

    with TestClient(build_app(db_path, IDENTITIES)) as second:
        response = second.get(location, headers=auth(ALICE))
        assert response.status_code == 200
        assert response.json() == expected
```

Chạy từ thư mục chứa `webaccept`:

```bash
python -m pytest -q
```

Bộ kiểm thử trên thu thập chín trường hợp, vì kiểm tra tiêu đề được tham số hóa thành hai trường hợp. Chỉ ghi “đạt” sau khi thực sự quan sát kết quả chạy trong môi trường của mình. Bài viết cung cấp mã và kỳ vọng, không thay thế biên bản thực thi.

### Vì sao không chỉ kiểm tra mã trạng thái?

Một lỗi nghiệp vụ có thể trả `201` nhưng chưa lưu giao dịch, trả lại tiêu đề chưa chuẩn hóa hoặc gán sai người sở hữu. Vì vậy phép thử tạo và đọc lại kiểm tra đồng thời:

1. Hình dạng phản hồi chỉ có các trường đã công bố.
2. Tiêu đề đã chuẩn hóa và ID có kiểu đúng.
3. `Location` dẫn đến chính tài nguyên vừa tạo.
4. Đọc tài nguyên bằng danh tính phù hợp trả cùng nội dung.
5. Số bản ghi phù hợp với thao tác.

Tương tự, một phép thử quyền không chỉ chấp nhận `403`; nó còn kiểm tra rằng yêu cầu bị từ chối không sinh thêm bản ghi. Khi kiểm tra Bob không đọc được ghi chú của Alice, dữ liệu và hai danh tính đều được dựng chủ động trong phép thử. Không cần dò tài nguyên của hệ thống khác hoặc tạo đầu vào khai thác.

Kiểm tra cấu trúc lỗi xác thực hoặc quyền có thể dùng toàn bộ JSON vì đó là hợp đồng do ứng dụng định nghĩa. Với lỗi xác thực dữ liệu do thư viện tạo, ví dụ chỉ kiểm tra mã và vị trí trường lỗi, tránh đóng đinh toàn bộ câu chữ có thể thay đổi giữa các phiên bản thư viện.

## 4. Phân biệt dữ liệu đúng với dữ liệu chỉ có vẻ đúng

`test_data_survives_new_application_instance` thực hiện ba bước khác nhau: ghi qua HTTP, đóng ứng dụng rồi đọc trực tiếp tệp dữ liệu, sau đó tạo ứng dụng mới và đọc lại qua HTTP. Phép đọc SQL trực tiếp là bằng chứng bổ sung về lưu trữ, không thay thế phép đọc API và không nên xuất hiện trong mọi phép thử hợp đồng.

Cần hiểu giới hạn bằng chứng:

| Phép kiểm tra | Điều nó chứng minh | Điều nó chưa chứng minh |
|---|---|---|
| Đọc ngay sau ghi qua cùng ứng dụng | Luồng HTTP tạo và đọc hoạt động trong tình huống đã thử | Dữ liệu còn sau khi thay tiến trình |
| Mở lại ứng dụng với cùng tệp | Bản ghi không chỉ tồn tại trong đối tượng Python của ứng dụng đầu | Khả năng phục hồi sau mất điện hoặc sự cố hệ thống tệp |
| Đọc tệp SQLite sau khi ứng dụng đóng | Dữ liệu được ghi vào kho thử với chủ sở hữu và nội dung mong đợi | Tính tương thích của migration trên PostgreSQL hoặc hệ quản trị khác |
| Từ chối thao tác rồi đếm bản ghi | Các trường hợp bị từ chối đã thử không tạo dữ liệu | Mọi quy tắc giao dịch của nghiệp vụ phức tạp đều đúng |

Ở dự án dùng ORM, vẫn kiểm tra ở ranh giới commit thay vì chỉ thấy đối tượng đã được thêm vào session. Ở dự án dùng PostgreSQL khi phát hành, nên có đợt nghiệm thu trên PostgreSQL thử nghiệm cùng lược đồ và migration dự kiến; SQLite không mô phỏng đầy đủ kiểu dữ liệu, khóa hay hành vi giao dịch của hệ quản trị đó.

Nếu nhánh có gửi thư hoặc chạy tác vụ nền, hãy phân biệt “đã nhận yêu cầu”, “đã đưa công việc vào hàng đợi” và “công việc đã hoàn tất”. Kiểm thử HTTP tạo công việc không được tự nhận đã chứng minh kết quả của worker. Ví dụ ghi chú không có hàng đợi nên không thêm một tiêu chí hoàn thành tác vụ nền giả định.

## 5. Chạy đúng máy chủ và nghiệm thu qua mạng

### ASGI cho nhánh minh họa

`TestClient` đưa yêu cầu vào ứng dụng trong tiến trình kiểm thử. Nó không khởi động Uvicorn, không chứng minh cổng TCP đã mở và không kiểm tra được chuỗi nhập mô-đun của câu lệnh triển khai. Vì thế phải có bước chạy thật riêng.

Trong terminal thứ nhất, từ thư mục `project`, kích hoạt cùng môi trường ảo đã dùng để kiểm thử và đặt cấu hình **chỉ cho dữ liệu giả tại máy cục bộ**:

```bash
. .venv/bin/activate
export APP_DB_PATH="$PWD/var/manual-notes.sqlite3"
export APP_ALICE_TOKEN='demo-alice-local-only'
export APP_BOB_TOKEN='demo-bob-local-only'
export APP_VIEWER_TOKEN='demo-viewer-local-only'

python -m uvicorn webaccept.app:create_app \
  --factory --host 127.0.0.1 --port 8000 --workers 1
```

Trong câu lệnh này:

- `webaccept.app` là mô-đun có thể import được từ môi trường và thư mục hiện tại.
- `create_app` là hàm không nhận đối số, trả về ứng dụng ASGI; vì vậy có `--factory`.
- `APP_DB_PATH` là đường dẫn tuyệt đối, để đổi thư mục làm việc không âm thầm tạo một cơ sở dữ liệu khác.
- `127.0.0.1` giữ phạm vi chạy thử tại máy này. Không mở ứng dụng mẫu ra Internet với các token minh họa.
- Một worker là cấu hình của lần thử này, không phải kết luận về số worker tối ưu. Không dùng `--reload` để làm bằng chứng khởi chạy cho bản phát hành.

Trong terminal thứ hai, dùng cùng giá trị token giả cho yêu cầu kiểm tra:

```bash
export APP_ALICE_TOKEN='demo-alice-local-only'
export APP_VIEWER_TOKEN='demo-viewer-local-only'

curl --silent --show-error --fail-with-body -i \
  http://127.0.0.1:8000/health/live

curl --silent --show-error --fail-with-body -i \
  -X POST http://127.0.0.1:8000/notes \
  -H "Authorization: Bearer $APP_ALICE_TOKEN" \
  -H 'Content-Type: application/json' \
  --data '{"title":"Nghiệm thu qua máy chủ ASGI"}'
```

Yêu cầu đầu phải trả `200` và JSON trạng thái. Yêu cầu thứ hai phải trả `201`, JSON có ID và tiêu đề, cùng header `Location`. Đặt biến `NOTE_PATH` thành **đúng giá trị `Location` vừa nhận**, rồi đọc lại; không mặc định ID luôn bằng 1:

```bash
# Set NOTE_PATH to the actual Location value before this command.
curl --silent --show-error --fail-with-body -i \
  "http://127.0.0.1:8000${NOTE_PATH:?Set NOTE_PATH from Location}" \
  -H "Authorization: Bearer $APP_ALICE_TOKEN"
```

Tiếp theo xác nhận hai ranh giới quyền bằng dữ liệu giả của lần chạy này. Không dùng `--fail-with-body` ở các lệnh dưới vì `401` và `403` là kết quả được mong đợi, cần đọc và đối chiếu rõ ràng:

```bash
curl --silent --show-error -i \
  "http://127.0.0.1:8000${NOTE_PATH:?Set NOTE_PATH from Location}"

curl --silent --show-error -i \
  -X POST http://127.0.0.1:8000/notes \
  -H "Authorization: Bearer $APP_VIEWER_TOKEN" \
  -H 'Content-Type: application/json' \
  --data '{"title":"Ghi chú thử quyền"}'
```

Yêu cầu đọc không có danh tính phải trả `401` và `WWW-Authenticate: Bearer`; yêu cầu tạo của danh tính chỉ đọc phải trả `403`. Khác với `--fail-with-body`, `curl` ở đây có thể kết thúc thành công dù nhận `4xx`; mã thoát của lệnh không thay thế việc kiểm tra mã HTTP.

Dừng Uvicorn bằng `Ctrl+C`, chạy lại đúng lệnh ở terminal thứ nhất với cùng đường dẫn dữ liệu, rồi đọc lại `NOTE_PATH` bằng Alice. Đọc lại được sau khi thay tiến trình là bằng chứng vận hành bổ sung cho bài kiểm tra tạo ứng dụng mới. Giữ dữ liệu thử tách biệt; nếu lần sau dùng một tệp mới thì đương nhiên không thể dùng ID cũ để kiểm tra độ bền của lần trước.

### Khi nhánh đã chọn là WSGI hoặc một ứng dụng ASGI khác

WSGI và ASGI là giao diện giữa máy chủ và ứng dụng, không phải tên thay thế cho mọi framework. Ở dạng khái quát, WSGI gọi ứng dụng với `environ`, `start_response`; ASGI dùng `scope`, `receive`, `send`. Chọn máy chủ khớp giao diện mà điểm vào thực sự xuất ra.

| Nhánh | Bộ gá HTTP thường dùng | Điểm vào máy chủ cần xác nhận |
|---|---|---|
| Flask WSGI | `app.test_client()` với cấu hình thử riêng | Đối tượng Flask hoặc factory tạo Flask |
| Django WSGI | Django test client với cơ sở dữ liệu thử | `application` của mô-đun `wsgi` dự án |
| Django ASGI | Bộ gá phù hợp nhánh ASGI và kiểm tra qua máy chủ thực | `application` của mô-đun `asgi` dự án |
| FastAPI ASGI | `TestClient` có chạy lifespan như ví dụ | Đối tượng ASGI hoặc factory tạo đối tượng đó |

Các mẫu dưới chỉ dành cho dự án tương ứng đã có mã, cấu hình và máy chủ được cài trong phụ thuộc triển khai. `webapp` và `project` là tên minh họa, phải thay bằng mô-đun thật; **không chạy chúng cho mã FastAPI của bài này**:

```bash
# Flask: webapp.create_app() returns a WSGI application.
gunicorn 'webapp:create_app()' --bind 127.0.0.1:8000 --workers 1

# Django WSGI: project.wsgi exports application.
gunicorn project.wsgi:application --bind 127.0.0.1:8000 --workers 1

# Django ASGI: project.asgi exports application.
python -m uvicorn project.asgi:application --host 127.0.0.1 --port 8000
```

Gunicorn trong các lệnh WSGI trên cần môi trường hệ điều hành hỗ trợ, thường là môi trường Unix hoặc container triển khai phù hợp. Không lấy việc một lệnh không hỗ trợ máy phát triển hiện tại làm bằng chứng rằng framework sai; nghiệm thu trên môi trường phát hành dự kiến. Cũng không coi `flask run` hay `manage.py runserver` là câu lệnh máy chủ phát hành chỉ vì trình duyệt mở được.

Với nhánh khác, giữ tiêu chí HTTP và nghiệp vụ nhưng tôn trọng cơ chế của framework: dự án Django có đăng nhập session cần kiểm tra cookie và bảo vệ CSRF của luồng đó, không tắt cơ chế bảo vệ chỉ để làm bộ kiểm thử giống ví dụ Bearer. Một phép thử API không có cookie không đủ đại diện cho luồng đăng nhập bằng trình duyệt.

## 6. Đọc kết quả theo lớp, không đổi tiêu chí để lấy màu xanh

| Dấu hiệu quan sát | Lớp cần đối chiếu trước | Việc kiểm tra trong phạm vi nghiệm thu |
|---|---|---|
| Không thu thập được kiểm thử hoặc không import được ứng dụng | Môi trường, gói, thư mục làm việc | Đúng Python, cùng môi trường ảo, cấu trúc gói và lệnh chạy từ gốc dự án |
| Test client chạy nhưng thiếu bảng | Vòng đời và khởi tạo dữ liệu thử | Dùng context manager của `TestClient`, đúng tệp SQLite thử |
| API tạo trả `201`, mở lại không có bản ghi | Giao dịch và đường dẫn dữ liệu | Commit đã hoàn tất, hai lần khởi chạy trỏ cùng tệp, không dùng kho trong bộ nhớ |
| Phản hồi là trang HTML hoặc chuyển hướng ngoài dự kiến | Tuyến, xác thực, middleware | Đường dẫn, dấu `/` cuối, hợp đồng đăng nhập và kiểu phản hồi; không tự chấp nhận đích chuyển hướng |
| Kiểm thử quyền trả sai mã | Danh tính và chính sách thao tác | Đúng danh tính thử, đúng quyền; yêu cầu không bị chuyển đến luồng khác |
| Unit/in-process test đạt nhưng máy chủ không chạy | Điểm vào và cấu hình vận hành | Mô-đun, factory hay đối tượng, WSGI hay ASGI, biến môi trường, cổng lắng nghe |
| Liveness đạt nhưng chức năng ghi lỗi | Kho dữ liệu hoặc dịch vụ phụ thuộc | Quyền ghi của thư mục dữ liệu, cấu hình kết nối, migration; liveness không xác nhận các điều này |

Không đổi `403` thành “bất kỳ lỗi nào”, không bỏ phép kiểm tra dữ liệu và không chuyển sang cơ sở dữ liệu thật để né lỗi tệp thử. Khi phát hiện sai khác, ghi rõ lớp chưa đạt và điều kiện quan sát; sửa phần triển khai hoặc cấu hình phù hợp rồi chạy lại toàn bộ ma trận có liên quan.

Kiểm thử trong bài dùng dữ liệu bình thường và yêu cầu bị từ chối an toàn. Nó không thay thế đánh giá bảo mật đầy đủ, đo tải, thử phục hồi hay nghiệm thu hạ tầng triển khai. Không suy ra “an toàn trên Internet” hoặc “chịu được nhiều người dùng” từ chín trường hợp chức năng.

## 7. Chốt bằng chứng để quyết định giữ nhánh

Một nhánh đủ điều kiện chuyển sang bước phát hành khi các tiêu chí bắt buộc đã có bằng chứng, không còn chỉ là nhận xét “framework này nhẹ” hoặc “API này nhanh”. Hồ sơ nghiệm thu nên ghi ngắn gọn:

- Phiên bản mã nguồn, thời điểm chạy, Python, môi trường hệ điều hành và tập phiên bản phụ thuộc đã dùng.
- Nhánh được chọn, điểm vào, giao diện WSGI/ASGI, câu lệnh máy chủ và thư mục làm việc.
- Kho dữ liệu thử, trạng thái migration nếu có và cách bảo đảm không chạm dữ liệu thật. Không đưa bí mật kết nối vào hồ sơ.
- Kết quả từng tiêu chí H1–R1; với bộ thử tự động, lưu số trường hợp đạt, lỗi hoặc bị bỏ qua đúng như đầu ra thực tế.
- Kết quả tạo, đọc, từ chối quyền và đọc lại sau khi khởi động lại máy chủ. Chỉ lưu mẫu dữ liệu giả cần thiết, không lưu token trong ảnh chụp hay log chia sẻ.
- Phần chưa nghiệm thu, chẳng hạn reverse proxy, HTTPS, migration trên hệ quản trị phát hành, hàng đợi hay tải đồng thời.

Có thể dùng khung ghi nhận sau, điền từ kết quả thực thi chứ không chép một trạng thái “đạt” có sẵn:

```text
Nhánh / giao diện:
Phiên bản mã / Python / phụ thuộc:
Môi trường và dữ liệu thử:
Kiểm thử tự động: [số đạt] đạt, [số lỗi] lỗi, [số bỏ qua] bỏ qua
H1–H3:
A1–A3:
D1–D2:
R1 và đọc lại sau khi khởi động lại máy chủ:
Câu lệnh khởi chạy đã xác nhận:
Phần chưa kiểm tra:
Kết luận: đủ điều kiện chuyển bước / chưa đạt vì [lý do có bằng chứng]
```

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ khẳng định `status_code == 201` khi tạo ghi chú | Phản hồi có thể thiếu `Location`, sai tiêu đề hoặc chưa được lưu; mã HTTP không chứng minh đủ hợp đồng | Đối chiếu tập trường JSON, tiêu đề đã chuẩn hóa, `Location`, đọc lại bằng Alice và số bản ghi như H2–H3 |
| Chấp nhận mọi `4xx` cho kiểm thử quyền | Lỗi tuyến `404` có thể che việc chưa kiểm tra quyền ghi `403`; kết quả xanh mất ý nghĩa | Cố định danh tính và dữ liệu thử, yêu cầu đúng mã và JSON đã công bố; kiểm tra không tăng số bản ghi |
| Dùng `TestClient(app)` mà không đi qua vòng đời | Bảng tạo trong lifespan chưa được khởi tạo, nên phép thử gặp lỗi thiếu bảng | Dùng `with TestClient(app) as client:` trong fixture; tạo ứng dụng mới cho kho thử riêng |
| Đóng ứng dụng rồi mở lại bằng tệp khác hoặc dùng `:memory:` với nhiều kết nối | Không còn kiểm tra cùng kho dữ liệu; dễ kết luận nhầm về việc lưu giao dịch | Lưu một `db_path` duy nhất cho hai lần mở, xác nhận đường dẫn tuyệt đối khi chạy máy chủ và hoàn tất giao dịch trước phản hồi |
| Chạy máy chủ WSGI cho đối tượng ASGI, hoặc quên `--factory` khi điểm vào là factory Uvicorn | Giao diện gọi hoặc cách nạp đối tượng không khớp; kiểm thử trong tiến trình không bắt được cấu hình này | Xác định đối tượng xuất ra và dùng đúng lệnh ở mục 5; thử HTTP qua TCP với chính cấu hình dự kiến |
| Thấy `/health/live` trả `200` rồi kết luận chức năng ghi sẵn sàng | Liveness chỉ chứng minh tiến trình phục vụ HTTP; thư mục dữ liệu hoặc migration vẫn có thể chưa đáp ứng | Tách kết quả H1 khỏi H2, D2 và R1; chỉ chốt chức năng sau khi tạo, đọc và mở lại dữ liệu đạt |
| Ghi token hoặc dùng cơ sở dữ liệu thật để tiện kiểm tra | Hồ sơ có thể làm lộ thông tin xác thực; thao tác thử có thể làm thay đổi dữ liệu thật | Dùng danh tính giả và kho riêng; ghi tên vai trò, mã tiêu chí và kết quả, không ghi giá trị token vào báo cáo chia sẻ |

## Bài thực hành

Các bài dưới độc lập về dữ liệu và sản phẩm nộp. Nếu cần mã nền, dùng bản triển khai đúng của sản phẩm mẫu, không dùng hệ thống bên ngoài hay dữ liệu thật.

### Bài 1 — Hoàn thiện hợp đồng cho đường đi thành công

**Đầu vào:** Alice gửi tiêu đề `"  Chốt tài liệu  "`. Bản ghi nhận hiện có chỉ ghi `POST /notes → 201` và `GET /health/live → 200`; chưa ghi nội dung hay header. Cơ sở dữ liệu thử ban đầu rỗng.

**Yêu cầu đầu ra:** Viết bảng ba hàng H1, H2, H3, mỗi hàng có mã HTTP, nội dung/header phải đối chiếu và bằng chứng dữ liệu phù hợp. Phân biệt điều đang kỳ vọng với điều chưa quan sát được; không tự điền kết quả “đạt”.

### Bài 2 — Kiểm tra biên tiêu đề mà không làm lẫn dữ liệu

**Đầu vào:** Mỗi ca có fixture `running_app` mới, danh tính Alice và lần lượt sáu tiêu đề: `"A"`, `"x" * 120`, `"x" * 121`, `"   "`, `"  Lịch phát hành  "`, `" " + "x" * 119 + " "`. Dùng quy tắc kiểm tra độ dài đầu vào trước khi bỏ khoảng trắng của sản phẩm mẫu.

**Yêu cầu đầu ra:** Lập bảng kỳ vọng mã HTTP, tiêu đề trả về nếu thành công và mức tăng số bản ghi cho cả sáu ca. Viết một kiểm thử tham số hóa dùng `running_app`, `auth`, `ALICE`, `row_count`; các ca bị từ chối phải chứng minh dữ liệu không tăng.

### Bài 3 — Phân loại bằng chứng dữ liệu và quyền

**Đầu vào:** Một lần nghiệm thu có bốn quan sát riêng: (a) Alice tạo ghi chú rồi đọc ngay trong cùng ứng dụng; (b) người chỉ đọc của Alice tạo ghi chú nhận `403`, số bản ghi trước và sau bằng nhau; (c) đóng ứng dụng, mở ứng dụng mới dùng cùng tệp rồi Alice đọc lại đúng nội dung; (d) máy chủ trả `/health/live → 200`, chưa gửi yêu cầu nghiệp vụ qua TCP.

**Yêu cầu đầu ra:** Cho mỗi quan sát, ghi điều đã chứng minh và một giới hạn chưa chứng minh. Kết luận đã đủ D2 và R1 hay chưa, nêu bước bổ sung cụ thể; không yêu cầu thay đổi bản triển khai để tạo lỗi.

### Bài 4 — Chốt một đợt nghiệm thu có thể kiểm tra lại

**Đầu vào:** Máy cục bộ có nhánh FastAPI mẫu, môi trường ảo riêng và ba token giả riêng biệt. Từ gốc dự án, đặt `APP_DB_PATH="$PWD/var/release-check.sqlite3"` để dùng đường dẫn tuyệt đối tới một kho thử ban đầu chưa có bản ghi. Tiêu đề nghiệm thu là `"Kiểm tra bản ứng viên"`. Không có hàng đợi, reverse proxy hoặc HTTPS trong phạm vi này.

**Yêu cầu đầu ra:** Chạy bộ thử nền và máy chủ ASGI tại loopback; tạo một ghi chú bằng Alice, đọc bằng người chỉ đọc cùng chủ sở hữu, xác nhận hai yêu cầu bị từ chối không sinh dữ liệu, rồi đọc lại sau khi thay tiến trình máy chủ. Hai yêu cầu từ chối là đọc không có danh tính và tạo bằng danh tính chỉ đọc. Ghi bằng chứng số bản ghi bằng truy vấn chỉ đọc vào đúng kho thử trước/sau nhóm yêu cầu bị từ chối. Nộp hồ sơ theo mục 7 với kết quả quan sát thật, `Location` thực tế, lệnh khởi chạy không chứa token và phần chưa nghiệm thu. Nếu dùng nhánh đã chọn trong dự án thay cho mẫu, khai báo hợp đồng tương đương, cơ chế xác thực và lệnh WSGI/ASGI thật; không coi session/CSRF là Bearer và không tắt bảo vệ của framework để cho bài đạt.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1:** H1 kỳ vọng `200` và JSON `{"status":"ok"}`, không suy ra trạng thái kho dữ liệu. H2 kỳ vọng `201`, `Content-Type` là JSON, tập trường `id`, `title`, ID nguyên dương, tiêu đề `"Chốt tài liệu"`, `Location` khớp ID; kho thử có đúng một bản ghi của Alice. H3 dùng chính `Location` với Alice, kỳ vọng `200` và JSON bằng H2. Các thông tin ngoài hai mã đã ghi nhận đều là bằng chứng cần thu thập thêm, vì không thể suy ra chúng từ mã trạng thái.

**Bài 2:**

| Tiêu đề đầu vào | Mã kỳ vọng | Tiêu đề khi thành công | Số bản ghi tăng |
|---|---|---|---|
| `"A"` | `201` | `"A"` | 1 |
| `"x" * 120` | `201` | 120 ký tự `x` | 1 |
| `"x" * 121` | `422` | Không có tài nguyên mới | 0 |
| `"   "` | `422` | Không có tài nguyên mới | 0 |
| `"  Lịch phát hành  "` | `201` | `"Lịch phát hành"` | 1 |
| `" " + "x" * 119 + " "` | `422` | Không có tài nguyên mới | 0 |

Ca cuối dài 121 ký tự ở đầu vào nên bị từ chối trước bước chuẩn hóa, dù chuỗi sau khi bỏ khoảng trắng sẽ ngắn hơn. Một cách viết phép thử bổ sung trong cùng tệp kiểm thử:

```python
@pytest.mark.parametrize(
    ("title", "expected_status", "normalized"),
    [
        ("A", 201, "A"),
        ("x" * 120, 201, "x" * 120),
        ("x" * 121, 422, None),
        ("   ", 422, None),
        ("  Lịch phát hành  ", 201, "Lịch phát hành"),
        (" " + "x" * 119 + " ", 422, None),
    ],
)
def test_title_boundaries(running_app, title, expected_status, normalized):
    client, db_path = running_app
    before = row_count(db_path)
    response = client.post(
        "/notes", headers=auth(ALICE), json={"title": title}
    )
    assert response.status_code == expected_status
    if expected_status == 201:
        assert response.json()["title"] == normalized
        assert row_count(db_path) == before + 1
    else:
        assert any(
            error["loc"] == ["body", "title"]
            for error in response.json()["detail"]
        )
        assert row_count(db_path) == before
```

Mỗi tham số nhận fixture mới nên không dựa vào thứ tự thực thi; sáu ca bổ sung không làm thay đổi phát biểu “chín trường hợp” của riêng bộ thử nền ở mục 3.

**Bài 3:** (a) Chứng minh đường tạo–đọc trong cùng ứng dụng, chưa chứng minh dữ liệu sau khi mở lại. (b) Chứng minh yêu cầu ghi cụ thể bị từ chối đúng mã và không tăng số bản ghi, chưa chứng minh mọi thao tác khác hay toàn bộ chính sách bảo mật. (c) Đủ bằng chứng đọc lại qua ứng dụng mới cho D2, chưa mô phỏng sự cố mất điện. (d) Chứng minh liveness qua mạng, chưa đủ R1 vì chưa tạo và đọc nghiệp vụ qua điểm vào thật. Cần chạy lệnh máy chủ đã ghi nhận, gửi tạo–đọc, thay tiến trình với cùng kho rồi đọc lại để bổ sung bằng chứng vận hành.

**Bài 4:** Lệnh mẫu là `python -m uvicorn webaccept.app:create_app --factory --host 127.0.0.1 --port 8000 --workers 1`, sau khi thiết lập `APP_DB_PATH` tuyệt đối và danh tính giả trong môi trường. Kỳ vọng tạo `201`, đọc cùng chủ sở hữu `200`, đọc không danh tính `401` có thử thách Bearer, tạo bằng người chỉ đọc `403`; số bản ghi không tăng sau nhóm bị từ chối. Đóng tiến trình rồi chạy lại cùng lệnh và tệp, đọc `Location` cũ bằng Alice phải trả cùng dữ liệu. Hồ sơ phải điền số ca đạt/lỗi/bỏ qua thật, phân biệt bộ nền với sáu ca bổ sung nếu đã cài Bài 2, và không khẳng định đã kiểm tra HTTPS, reverse proxy, tải hay hàng đợi. Nếu kết quả khác kỳ vọng thì kết luận chưa đạt kèm bằng chứng, không chép sẵn một biên bản đạt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `401` và `403` không thể dùng thay nhau trong ma trận của bài?
2. `TestClient` đạt hết có chứng minh Uvicorn import được factory và cổng TCP đang lắng nghe không? Vì sao?
3. Đóng kết nối SQLite có đồng nghĩa với hoàn tất giao dịch ghi không? Hai khối quản lý trong `create_note` đảm nhiệm việc gì?
4. Vì sao Bob nhận `404` cho ghi chú của Alice vẫn có thể là đúng hợp đồng, và phép thử đó chưa chứng minh điều gì?
5. Điều gì còn thiếu khi liveness đạt nhưng chưa thử thao tác nghiệp vụ với kho dữ liệu của lần chạy đó?
6. Vì sao đổi endpoint SQLite từ `def` sang `async def` không tự tạo ra I/O bất đồng bộ? Điều này có làm WSGI và ASGI thành cùng một giao diện không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `401` là chưa có danh tính hợp lệ và ở ví dụ có `WWW-Authenticate: Bearer`; `403` là đã xác định được danh tính nhưng thiếu quyền ghi. Phân biệt chúng giúp biết lớp nào đã từ chối yêu cầu, thay vì chấp nhận mọi lỗi như nhau.
2. Không. Bộ gá gọi ứng dụng trong tiến trình kiểm thử; nó chưa sử dụng chuỗi import, tham số factory hoặc socket của lệnh vận hành. Cần phép thử HTTP qua máy chủ thực để kiểm chứng lớp đó.
3. Không. Trong mã này, `with connection` commit khi khối ghi kết thúc bình thường hoặc rollback khi có ngoại lệ; `open_db` đóng kết nối trong `finally`. Tách hai trách nhiệm tránh nhầm đóng tài nguyên với lưu giao dịch.
4. Vì chính sách đã chọn biểu diễn tài nguyên của chủ sở hữu khác như không tồn tại, và truy vấn ràng buộc cả ID lẫn chủ sở hữu. Phép thử chỉ xác nhận cặp danh tính và dữ liệu giả đã dựng, không chứng minh an toàn cho mọi tuyến hay thay thế đánh giá bảo mật.
5. Thiếu bằng chứng chức năng có thể ghi, đọc và lưu dữ liệu với cấu hình hiện tại. Liveness vẫn có thể đạt dù kho dữ liệu chưa sẵn sàng; cần kiểm tra nghiệp vụ và mở lại cùng dữ liệu, không sửa nghĩa của H1.
6. `sqlite3` trong mã vẫn là lời gọi đồng bộ; thêm `async def` không thay driver hoặc mô hình I/O. Endpoint đồng bộ có thể được framework phục vụ trong ứng dụng ASGI, nhưng giao diện máy chủ vẫn là ASGI với `scope`, `receive`, `send`, không trở thành WSGI với `environ`, `start_response`.

</details>

## Checklist nghiệm thu

- [ ] Ma trận H1–R1 có mã HTTP, nội dung và bằng chứng dữ liệu mong đợi; không dùng “bất kỳ `4xx`” làm điều kiện đạt.
- [ ] Phiên bản mã, Python, phụ thuộc và hệ điều hành được ghi đúng đợt chạy; không nâng phụ thuộc giữa chừng.
- [ ] Mỗi ca tự động có kho thử riêng và danh tính giả; không trỏ thao tác ghi vào dữ liệu thật.
- [ ] Fixture đi qua lifespan, đóng ứng dụng và kết nối sau khi dùng; không phụ thuộc thứ tự kiểm thử.
- [ ] Tạo–đọc kiểm tra JSON, tiêu đề chuẩn hóa, `Location` thực tế và số bản ghi, không viết cứng ID.
- [ ] Các ca chưa có danh tính, thiếu quyền và khác chủ sở hữu trả đúng chính sách, không đưa nội dung ngoài quyền vào phản hồi.
- [ ] Tiêu đề trắng và quá giới hạn bị từ chối, đồng thời số bản ghi không tăng.
- [ ] D2 mở lại ứng dụng với cùng tệp dữ liệu và đọc đúng bản ghi; không coi đây là phép thử phục hồi sau sự cố hệ thống.
- [ ] Lệnh máy chủ khớp WSGI/ASGI và factory/đối tượng thật, dùng đúng môi trường và không dùng máy chủ phát triển làm bằng chứng phát hành.
- [ ] R1 có yêu cầu nghiệp vụ qua TCP và đọc lại sau khi thay tiến trình với cùng đường dẫn dữ liệu tuyệt đối.
- [ ] Hồ sơ ghi kết quả quan sát thật, số ca bị bỏ qua và các phần chưa nghiệm thu; liveness không được dùng thay readiness.
- [ ] Báo cáo và log chia sẻ không chứa token, bí mật kết nối hoặc dữ liệu thật; token công khai của mẫu chỉ dùng tại loopback với dữ liệu giả.

## Tổng kết

Nghiệm thu tốt nối được bốn lớp: hợp đồng HTTP, danh tính và quyền, trạng thái dữ liệu, cùng điểm vào chạy thực. Khi bốn lớp này khớp nhau trong một môi trường có thể tái tạo, quyết định giữ framework mới có cơ sở kỹ thuật để đi tiếp.

## Tài liệu tham khảo

- [FastAPI — Testing](https://fastapi.tiangolo.com/tutorial/testing/): Tra cách dùng `TestClient`, tổ chức tệp kiểm thử và chạy pytest cho hợp đồng HTTP của nhánh FastAPI.
- [Python — sqlite3](https://docs.python.org/3/library/sqlite3.html): Tra quản lý giao dịch, context manager của kết nối, đóng tài nguyên và truy vấn có tham số; đối chiếu với phiên bản Python đã ghi trong hồ sơ.
- [Uvicorn — Settings](https://uvicorn.dev/settings/): Tra điểm vào `module:attribute`, `--factory`, host, port và workers khi nghiệm thu máy chủ ASGI.
- [Gunicorn — Running Gunicorn](https://gunicorn.org/run/): Tra cách nạp ứng dụng WSGI, factory và tham số bind cho nhánh Flask hoặc Django WSGI.
- [PEP 3333 — Python Web Server Gateway Interface](https://peps.python.org/pep-3333/): Tra hợp đồng phía ứng dụng và máy chủ WSGI, đặc biệt `environ` và `start_response`.
- [ASGI — Main Specification](https://asgi.readthedocs.io/en/latest/specs/main.html): Tra giao diện ứng dụng ASGI, connection scope và cặp hàm nhận/gửi sự kiện để phân biệt với WSGI.
