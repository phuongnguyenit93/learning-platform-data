# Dùng AppTest kiểm tra tương tác, trạng thái phiên và tác dụng phụ bị lặp khi script chạy lại

> **Trọng tâm bài học:** Dùng AppTest để kiểm chứng tương tác widget, trạng thái từng phiên và số lần gọi tầng lưu trữ qua các lượt chạy lại của Streamlit. **Nguyên tắc cốt lõi:** Chạy lại script không tạo ra ý định lưu mới; chỉ sự kiện lưu hợp lệ mới gửi yêu cầu, còn lần thử lại phải giữ nguyên mã yêu cầu và nội dung để tầng lưu trữ khử trùng.

## Mục tiêu học tập

- Mô phỏng nhập liệu, nhấn nút và chạy lại bằng AppTest, rồi kiểm tra cả ngoại lệ lẫn phần tử giao diện.
- Kiểm chứng chuyển trạng thái `DRAFT → PENDING → SAVED`, thao tác tạo bản nháp mới và sự tách biệt giữa hai phiên.
- Phát hiện tác dụng phụ bị lặp bằng cách đo riêng số lần gọi lưu và số bản ghi được tạo.
- Thiết kế kiểm thử thử lại sau lỗi với cùng `operation_id` và bản chụp dữ liệu bất biến.
- Phân định bằng chứng của AppTest, kiểm thử tích hợp cơ sở dữ liệu và kiểm thử trình duyệt.

## 1. Hiểu đúng đơn vị kiểm thử của AppTest

Ứng dụng Streamlit không chạy theo mô hình “khởi động một lần rồi chỉ gọi hàm xử lý sự kiện”. Khi người dùng thay đổi widget, Streamlit thường chạy lại script từ đầu đến cuối. Đây là cơ chế giúp giao diện dữ liệu ngắn gọn, nhưng cũng làm một câu lệnh ghi cơ sở dữ liệu, gửi email hoặc gọi API thanh toán bị thực hiện nhiều lần nếu đặt sai chỗ.

`AppTest` trong `streamlit.testing.v1` cho phép chạy ứng dụng trong môi trường kiểm thử Python, thao tác lên các widget được hỗ trợ và kiểm tra cây phần tử cùng `st.session_state`. Bài này tập trung vào ba câu hỏi:

- Tương tác có làm giao diện và dữ liệu thay đổi đúng không?
- Trạng thái nào được giữ qua lần chạy lại, trạng thái nào phải được đặt lại hoặc tách riêng theo phiên?
- Một lần chạy lại có vô tình lặp tác dụng phụ không? Nếu phải thử lại sau lỗi, có tạo thêm bản ghi không?

Ví dụ xuyên suốt là một giao diện ghi khoản chi. Mục tiêu không chỉ là thấy thông báo “Đã lưu”, mà còn chứng minh số lần gọi tầng lưu trữ, nội dung được lưu và số bản ghi thực sự được tạo.

### Script chạy lại không đồng nghĩa với một giao dịch mới

Trong một phiên thông thường, vòng xử lý có thể hình dung như sau:

```mermaid
flowchart TD
    A["Đổi widget hoặc nhấn nút"] --> B["Cập nhật giá trị trong trạng thái phiên"]
    B --> C["Chạy callback nếu có"]
    C --> D["Chạy lại script từ đầu đến cuối"]
    D --> E["Tạo cây giao diện mới"]
    E --> F["AppTest kiểm tra ngoại lệ, trạng thái và tác dụng phụ"]
    F --> A
```

Mũi tên cuối biểu thị sự kiện kiểm thử tiếp theo, không phải AppTest tự tạo một lượt chạy vô hạn. Sau mỗi thao tác, kiểm thử chủ động gọi `.run()` để thực thi và quan sát kết quả.

Biến cục bộ được khởi tạo ở đầu script không tự giữ giá trị qua các lượt chạy. Ngược lại, `st.session_state` được dùng để giữ trạng thái cho phiên đang hoạt động. Một phiên khác không nên dùng chung bản nháp với phiên hiện tại.

Với nút thông thường, giá trị trả về của `st.button(...)` chỉ đúng ở lượt xử lý sự kiện nhấn nút. Callback `on_click` cũng không được gọi chỉ vì script chạy lại mà không có sự kiện đó. Tuy nhiên, mọi lệnh ở cấp cao nhất của script vẫn có thể chạy mỗi lượt.

### AppTest kiểm tra được gì?

Một ca kiểm thử thường có bốn bước:

```python
from streamlit.testing.v1 import AppTest

at = AppTest.from_file("app.py").run()
assert not at.exception

at.text_input(key="memo").input("Ăn trưa").run()
assert at.session_state["memo"] == "Ăn trưa"
```

`from_file()` tạo đối tượng kiểm thử; `.run()` đầu tiên mới thực thi script. Lệnh `.input()`, `.set_value()`, `.select()` hoặc `.click()` chuẩn bị giá trị/sự kiện. Lệnh `.run()` tiếp theo đưa thay đổi đó qua vòng xử lý của ứng dụng rồi cập nhật cây phần tử.

AppTest không phải trình duyệt thật. Nó phù hợp để kiểm tra logic ứng dụng, widget được hỗ trợ, thông báo, dữ liệu đầu ra và trạng thái phiên. Nó không thay thế kiểm thử bố cục CSS, khả năng truy cập, thao tác kéo thả, JavaScript của thành phần tùy biến hay hành vi kết nối mạng từ trình duyệt. Các phần đó cần công cụ kiểm thử đầu cuối hoặc kiểm tra thủ công thích hợp.

### Bốn loại khẳng định nên có

| Lớp kiểm tra | Ví dụ | Lỗi có thể phát hiện |
|---|---|---|
| Thực thi | `assert not at.exception` | Script hoặc callback phát sinh ngoại lệ không được xử lý |
| Giao diện | Có thông báo lỗi khi bỏ trống nội dung | Quy tắc kiểm tra đầu vào không được phản ánh cho người dùng |
| Trạng thái | `phase` chuyển từ `DRAFT` sang `SAVED` | Mất trạng thái, không đặt lại bản nháp, sai chuyển trạng thái |
| Tác dụng phụ | Một lần lưu tạo đúng một bản ghi | Ghi lặp khi chạy lại hoặc thử lại tạo bản ghi trùng |

Chỉ kiểm tra `at.success` là chưa đủ. Thông báo thành công có thể vẫn xuất hiện trong một ứng dụng ghi trùng dữ liệu.

## 2. Phát hiện lỗi ghi dữ liệu ở cấp script

Đoạn mã dưới đây có vẻ giữ được khoản chi sau khi nhấn lưu, nhưng đặt thao tác ghi sai chỗ:

```python
# Ví dụ lỗi, không dùng làm ứng dụng hoàn chỉnh.
import streamlit as st
import repository

if "pending" not in st.session_state:
    st.session_state["pending"] = None

memo = st.text_input("Nội dung", key="memo")

if st.button("Lưu", key="save"):
    st.session_state["pending"] = {"memo": memo}

if st.session_state["pending"] is not None:
    repository.insert_expense(st.session_state["pending"])
```

Sau lần nhấn nút đầu tiên, `pending` tiếp tục khác `None`. Mọi lần đổi widget hoặc chạy lại tiếp theo đều gọi `insert_expense()` thêm lần nữa.

Một kiểm thử hồi quy phải bao gồm ít nhất một lượt chạy **sau** khi lưu:

```python
# Dành cho đoạn ứng dụng lỗi ở trên, với repository đã được thay bằng spy.
at.text_input(key="memo").input("Ăn trưa").run()
at.button(key="save").click().run()
assert insert_spy.call_count == 1

at.run()  # Không có thao tác lưu mới.
assert insert_spy.call_count == 1  # Thất bại với đoạn mã lỗi.
```

Một cờ `saved = False` đặt lại ở đầu script không khắc phục được lỗi. Cờ trong `session_state` có thể ngăn lặp ở cùng phiên, nhưng chưa giải quyết trường hợp máy chủ đã ghi thành công rồi phía gọi bị mất phản hồi. Muốn thử lại an toàn, tầng lưu trữ còn cần nhận diện cùng một yêu cầu.

## 3. Thiết kế luồng lưu có trạng thái rõ ràng

Ví dụ sử dụng ba trạng thái:

```mermaid
flowchart TD
    D["DRAFT: sửa bản nháp"] -->|Nhấn Lưu| V["Kiểm tra đầu vào"]
    V -->|Không hợp lệ| D
    V -->|Hợp lệ; tạo mã và bản chụp| P["PENDING: giữ nguyên yêu cầu"]
    P --> R["Gọi tầng lưu trữ"]
    R -->|Nhận xác nhận| S["SAVED: giữ ID kết quả"]
    R -->|Chưa xác nhận được| E["Hiện lỗi; giữ PENDING"]
    E -->|Nhấn Thử lưu lại| P
    S -->|Nhấn Tạo khoản mới| N["Xóa yêu cầu và đặt lại widget"]
    N --> D
```

Quy ước của ứng dụng:

1. Đổi các ô nhập chỉ sửa bản nháp, không ghi dữ liệu.
2. Đầu vào không hợp lệ giữ nguyên `DRAFT` và không gọi tầng lưu trữ.
3. Lần lưu hợp lệ đầu tiên tạo một mã yêu cầu, gọi là `operation_id`, cùng một bản chụp dữ liệu.
4. Nếu chưa biết thao tác đã hoàn tất hay chưa, giữ nguyên mã và bản chụp đó để thử lại. Các ô nhập bị khóa để nội dung không đổi dưới cùng một mã.
5. Sau khi nhận kết quả thành công, khóa nút lưu. Người dùng phải chủ động tạo khoản mới trước khi có giao dịch mới.
6. Chỉ callback lưu được gọi tầng lưu trữ. Phần dựng giao diện không tự ghi gì cả.

`operation_id` là khóa idempotency: cùng mã và cùng nội dung được gửi lại thì trả về cùng kết quả, không tạo bản ghi thứ hai. Đây không phải cơ chế cấm hai khoản chi có nội dung giống nhau. Hai thao tác tạo mới có chủ đích vẫn dùng hai mã khác nhau và có thể tạo hai bản ghi.

## 4. Sản phẩm mẫu: ứng dụng ghi khoản chi và bộ kiểm thử

Kịch bản đầu-cuối: trong một phiên mới, nhập **25 nghìn đồng**, chọn **Đi lại**, điền `  Vé xe buýt  ` rồi nhấn lưu. Ứng dụng phải gửi một yêu cầu có nội dung đã bỏ khoảng trắng hai đầu, chuyển sang `SAVED`, khóa ô nhập và hiển thị ID bản ghi. Chạy lại ba lần không được gọi lưu thêm; tạo khoản mới rồi nhập lại cùng nội dung mới được tạo yêu cầu với mã khác.

Sản phẩm gồm hai tệp ứng dụng bên dưới và bộ kiểm thử ở mục 5–6. Với kho giả được khởi tạo rỗng cho mỗi test, lần lưu đầu có ID `1`, giao diện hiện `Đã lưu khoản chi #1.`, số lần gọi lưu là `1` và số bản ghi là `1`. Với kho SQLite thật, ID phụ thuộc dữ liệu đã có, nên không được mặc định luôn là `1`. Nhánh ngoại lệ hoàn chỉnh ở mục 6 mô phỏng đã ghi nhưng mất phản hồi: giao diện giữ `PENDING`, thử lại cùng mã rồi nhận đúng bản ghi cũ.

Tạo cấu trúc sau trong dự án thực hành:

```text
expense-demo/
├── app.py
├── repository.py
└── tests/
    └── test_app.py
```

Cài `streamlit` và `pytest` trong môi trường ảo của dự án. Trong dự án dùng lâu dài, hãy cố định phiên bản đã kiểm thử trong tệp quản lý phụ thuộc. Ví dụ dùng API `streamlit.testing.v1`; không nên suy ra mọi phiên bản Streamlit đều hỗ trợ cùng tập widget và phương thức.

### 4.1. Tầng lưu trữ: ràng buộc duy nhất là hàng rào cuối cùng

Nội dung `repository.py`:

```python
import os
import sqlite3
from contextlib import closing
from pathlib import Path

DB_PATH = Path(os.environ.get("EXPENSE_DB", "expenses.sqlite3"))


class RepositoryUnavailable(RuntimeError):
    """Chưa nhận được xác nhận lưu; phía gọi có thể thử lại cùng mã."""


def save_expense(operation_id: str, payload: dict) -> dict:
    """Lưu một lần cho mỗi operation_id, trả về ID bản ghi đã có hoặc vừa tạo."""
    values = (
        operation_id,
        payload["amount_kvnd"],
        payload["category"],
        payload["memo"],
    )

    try:
        with closing(sqlite3.connect(DB_PATH, timeout=5)) as conn:
            with conn:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS expenses (
                        id INTEGER PRIMARY KEY,
                        operation_id TEXT NOT NULL UNIQUE,
                        amount_kvnd INTEGER NOT NULL CHECK (amount_kvnd > 0),
                        category TEXT NOT NULL,
                        memo TEXT NOT NULL
                    )
                    """
                )
                conn.execute(
                    """
                    INSERT INTO expenses
                        (operation_id, amount_kvnd, category, memo)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(operation_id) DO NOTHING
                    """,
                    values,
                )
                row = conn.execute(
                    """
                    SELECT id, amount_kvnd, category, memo
                    FROM expenses
                    WHERE operation_id = ?
                    """,
                    (operation_id,),
                ).fetchone()

                if row is None:
                    raise RuntimeError("Không đọc được kết quả của yêu cầu lưu")
                if tuple(row[1:]) != tuple(values[1:]):
                    raise ValueError("Một mã yêu cầu không được dùng cho hai nội dung")

                result = {"id": row[0]}
            # Ra khỏi khối giao dịch thành công mới trả kết quả cho ứng dụng.
        return result
    except sqlite3.Error as exc:
        raise RepositoryUnavailable("Không xác nhận được thao tác lưu") from exc
```

Điểm quan trọng là `UNIQUE(operation_id)`, không phải việc ứng dụng đã kiểm tra “có tồn tại chưa” ở Python. Với các yêu cầu đồng thời, mô hình kiểm tra trước rồi chèn sau mà không có ràng buộc cơ sở dữ liệu vẫn có thể tạo trùng.

Ví dụ lưu số tiền bằng số nguyên, đơn vị **nghìn đồng**. `25` nghĩa là 25.000 đồng, không phải 25 đồng. Quy ước đơn vị được giữ giống nhau giữa widget, dữ liệu gửi đi và kiểm thử. Những hệ thống cần độ chính xác đến đồng hoặc có tiền tệ khác phải chọn biểu diễn phù hợp ngay từ hợp đồng dữ liệu.

SQLite phục vụ ví dụ một ứng dụng nhỏ. Khi triển khai nhiều bản sao máy chủ, cần kho dữ liệu dùng chung, chiến lược migration và chính sách truy cập phù hợp. Một tệp SQLite riêng trên mỗi máy không tạo ra ràng buộc duy nhất cho toàn bộ hệ thống.

### 4.2. Giao diện: callback làm việc, script chỉ dựng lại màn hình

Nội dung `app.py`:

```python
from uuid import uuid4

import streamlit as st

import repository

CATEGORIES = ["Ăn uống", "Đi lại", "Khác"]
s = st.session_state

defaults = {
    "phase": "DRAFT",
    "request": None,
    "saved": None,
    "error": None,
    "amount": 10,
    "category": CATEGORIES[0],
    "memo": "",
}
for key, value in defaults.items():
    if key not in s:
        s[key] = value


def save():
    if s["phase"] == "SAVED":
        return

    if s["phase"] == "DRAFT":
        memo = s["memo"].strip()
        if not memo:
            s["error"] = "Nhập nội dung trước khi lưu."
            return

        s["request"] = {
            "operation_id": str(uuid4()),
            "payload": {
                "amount_kvnd": int(s["amount"]),
                "category": s["category"],
                "memo": memo,
            },
        }
        s["phase"] = "PENDING"

    request = s["request"]
    try:
        result = repository.save_expense(
            request["operation_id"],
            dict(request["payload"]),
        )
    except repository.RepositoryUnavailable:
        s["error"] = "Chưa xác nhận được kết quả. Thử lưu lại cùng yêu cầu."
    else:
        s["saved"] = {"id": result["id"]}
        s["phase"] = "SAVED"
        s["error"] = None


def new_draft():
    if s["phase"] != "SAVED":
        return

    s["phase"] = "DRAFT"
    s["request"] = None
    s["saved"] = None
    s["error"] = None
    s["amount"] = 10
    s["category"] = CATEGORIES[0]
    s["memo"] = ""


st.title("Sổ chi tiêu")
locked = s["phase"] != "DRAFT"
st.number_input(
    "Số tiền (nghìn đồng)",
    min_value=1,
    max_value=1_000_000,
    step=1,
    key="amount",
    disabled=locked,
)
st.selectbox("Nhóm chi", CATEGORIES, key="category", disabled=locked)
st.text_input("Nội dung", key="memo", disabled=locked)

st.caption(
    f"Bản nháp: {s['amount']} nghìn đồng | {s['category']} | {s['memo']}"
)
st.button(
    "Thử lưu lại" if s["phase"] == "PENDING" else "Lưu khoản chi",
    key="save",
    on_click=save,
    disabled=s["phase"] == "SAVED",
)
st.button(
    "Tạo khoản mới",
    key="new",
    on_click=new_draft,
    disabled=s["phase"] != "SAVED",
)

if s["error"]:
    st.error(s["error"])
if s["phase"] == "SAVED":
    st.success(f"Đã lưu khoản chi #{s['saved']['id']}.")
```

Callback đọc giá trị hiện tại từ `session_state`, thay vì nhận một giá trị bản nháp đã chụp sẵn ở lúc dựng widget qua `args`. Điều này giúp tránh vô tình xử lý dữ liệu cũ.

Việc đặt lại các khóa widget ở `new_draft()` diễn ra trong callback, trước khi script dựng lại các widget. Không chuyển những lệnh gán đó xuống dưới `st.text_input(...)` rồi sửa ngay khóa của widget đã được tạo trong cùng lượt chạy.

Không có `st.rerun()` trong ví dụ: nhấn nút có callback đã dẫn đến lượt dựng lại giao diện. Gọi thêm `st.rerun()` một cách máy móc chỉ làm luồng khó hiểu hơn và có thể che giấu lỗi thiết kế tác dụng phụ.

### 4.3. Ba quyết định thiết kế cần kiểm chứng

1. **Đặt lệnh lưu trong callback:** ý định lưu tách khỏi quá trình dựng màn hình; vì thế sửa ô nhập hoặc chạy lại thuần túy phải có số lần gọi lưu bằng không hoặc không tăng.
2. **Chụp dữ liệu cùng mã yêu cầu trước lần gọi đầu:** khi kết quả còn mơ hồ, bản nháp không được đổi dưới cùng một mã. Kiểm thử phải so sánh cả mã lẫn payload giữa hai lần gọi, không chỉ đếm bản ghi.
3. **Khử trùng ở cơ sở dữ liệu, không chỉ khóa nút:** `UNIQUE` bảo vệ khi một yêu cầu được gửi lại; khóa widget chỉ làm rõ luồng người dùng. Bằng chứng giao diện dùng AppTest, còn ràng buộc lưu trữ phải có kiểm thử tích hợp độc lập.

## 5. Kiểm thử các hành vi chính bằng AppTest

Nội dung `tests/test_app.py` dưới đây dùng `monkeypatch` của pytest để thay tầng lưu trữ bằng một bản giả trong bộ nhớ. Đây là kiểm thử giao diện và điều phối, không mở cơ sở dữ liệu thật, không cần mạng và không dùng dữ liệu người dùng.

```python
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import repository

APP = Path(__file__).resolve().parents[1] / "app.py"


def start_app():
    at = AppTest.from_file(str(APP)).run()
    assert not at.exception
    return at


@pytest.fixture
def storage(monkeypatch):
    calls = []
    rows = {}

    def fake_save(operation_id, payload):
        calls.append((operation_id, dict(payload)))
        if operation_id not in rows:
            rows[operation_id] = {
                "id": len(rows) + 1,
                "payload": dict(payload),
            }
        else:
            assert rows[operation_id]["payload"] == payload
        return {"id": rows[operation_id]["id"]}

    monkeypatch.setattr(repository, "save_expense", fake_save)
    return calls, rows


def test_input_save_and_later_reruns(storage):
    calls, rows = storage
    at = start_app()
    assert at.session_state["phase"] == "DRAFT"
    assert at.number_input(key="amount").value == 10
    assert not calls

    at.number_input(key="amount").set_value(25).run()
    assert not at.exception
    at.selectbox(key="category").select("Đi lại").run()
    assert not at.exception
    at.text_input(key="memo").input("  Vé xe buýt  ").run()
    assert not at.exception

    assert at.session_state["amount"] == 25
    assert at.session_state["category"] == "Đi lại"
    assert not calls  # Sửa bản nháp không có tác dụng phụ.

    at.button(key="save").click().run()
    assert not at.exception
    assert at.session_state["phase"] == "SAVED"
    assert len(calls) == 1
    assert len(rows) == 1
    assert calls[0][1] == {
        "amount_kvnd": 25,
        "category": "Đi lại",
        "memo": "Vé xe buýt",
    }
    assert at.success[0].value == "Đã lưu khoản chi #1."
    assert at.button(key="save").disabled
    assert at.text_input(key="memo").disabled

    for _ in range(3):
        at.run()
        assert not at.exception
        assert at.session_state["phase"] == "SAVED"
        assert len(calls) == 1
        assert len(rows) == 1
        assert len(at.success) == 1


def test_empty_memo_does_not_call_repository(storage):
    calls, rows = storage
    at = start_app()
    at.text_input(key="memo").input("   ").run()
    assert not at.exception
    at.button(key="save").click().run()

    assert not at.exception
    assert at.session_state["phase"] == "DRAFT"
    assert at.session_state["request"] is None
    assert at.error[0].value == "Nhập nội dung trước khi lưu."
    assert not at.success
    assert not calls
    assert not rows


def test_new_draft_resets_widgets_without_saving(storage):
    calls, rows = storage
    at = start_app()
    at.text_input(key="memo").input("Ăn sáng").run()
    assert not at.exception
    at.button(key="save").click().run()
    assert not at.exception
    first_operation_id = calls[0][0]

    at.button(key="new").click().run()
    assert not at.exception
    assert at.session_state["phase"] == "DRAFT"
    assert at.session_state["request"] is None
    assert at.session_state["saved"] is None
    assert at.number_input(key="amount").value == 10
    assert at.selectbox(key="category").value == "Ăn uống"
    assert at.text_input(key="memo").value == ""
    assert not at.success
    assert not at.button(key="save").disabled
    assert len(calls) == 1

    at.text_input(key="memo").input("Ăn sáng").run()
    assert not at.exception
    at.button(key="save").click().run()
    assert not at.exception
    assert len(calls) == 2
    assert len(rows) == 2
    assert calls[1][0] != first_operation_id


def test_two_sessions_do_not_share_draft(storage):
    calls, _ = storage
    a = start_app()
    b = start_app()

    a.number_input(key="amount").set_value(99).run()
    assert not a.exception
    a.text_input(key="memo").input("Bản nháp của A").run()
    assert not a.exception
    b.run()
    assert not b.exception

    assert a.session_state["amount"] == 99
    assert a.session_state["memo"] == "Bản nháp của A"
    assert b.session_state["amount"] == 10
    assert b.session_state["memo"] == ""
    assert b.session_state["phase"] == "DRAFT"
    assert not calls
```

Chạy từ thư mục gốc `expense-demo`:

```bash
python -m pytest -q tests/test_app.py
```

Để xem ứng dụng thủ công:

```bash
streamlit run app.py
```

### Vì sao các chi tiết này quan trọng?

- **Chọn widget bằng `key`:** `at.button[0]` phụ thuộc thứ tự giao diện. Thêm nút mới có thể khiến kiểm thử nhấn nhầm. `at.button(key="save")` thể hiện ý định rõ hơn, ngay cả khi nhãn đổi từ “Lưu khoản chi” sang “Thử lưu lại”.
- **Kiểm tra ngoại lệ sau lượt chạy:** phần tử lỗi do chương trình phát sinh nằm trong `at.exception`. Không nên coi giao diện trống là bằng chứng của việc xử lý đúng.
- **Lấy phần tử từ `at` sau mỗi lượt chạy:** script đã tạo cây giao diện mới. Không giữ một tham chiếu widget cũ rồi dùng nó như trạng thái mới nhất.
- **Tách số lần gọi và số bản ghi:** một lần lưu thành công thông thường nên có một lần gọi. Với thử lại sau lỗi, hai lần gọi có thể vẫn đúng, miễn là chỉ có một bản ghi và cùng mã yêu cầu.
- **Không dùng `sleep`:** những thao tác trong ví dụ là đồng bộ. `.run()` hoàn tất vòng xử lý để kiểm tra. Nếu hệ thống thực có tác vụ nền, phải thiết kế cách quan sát hoàn tất riêng, không đoán một khoảng chờ bất kỳ.

## 6. Ca khó: đã lưu nhưng bị mất xác nhận

Một lỗi rất dễ bỏ qua là tầng lưu trữ đã ghi xong nhưng kết nối đứt trước khi phía ứng dụng nhận kết quả. Tạo mã mới khi nhấn “Thử lưu lại” sẽ biến một thao tác thành hai bản ghi.

Thêm ca sau vào cuối `tests/test_app.py`. Bản giả chủ động ghi dữ liệu rồi báo không xác nhận được ở lần đầu:

```python
def test_retry_after_unknown_outcome_reuses_operation_id(monkeypatch):
    calls = []
    rows = {}

    def uncertain_save(operation_id, payload):
        calls.append((operation_id, dict(payload)))

        if operation_id not in rows:
            rows[operation_id] = {"id": 1, "payload": dict(payload)}
            # Mô phỏng đã ghi nhưng phản hồi bị mất.
            raise repository.RepositoryUnavailable("Mất xác nhận sau khi ghi")

        assert rows[operation_id]["payload"] == payload
        return {"id": rows[operation_id]["id"]}

    monkeypatch.setattr(repository, "save_expense", uncertain_save)
    at = start_app()
    at.text_input(key="memo").input("Gửi xe").run()
    assert not at.exception
    at.button(key="save").click().run()

    assert not at.exception
    assert at.session_state["phase"] == "PENDING"
    assert len(at.error) == 1
    assert not at.success
    assert len(calls) == 1
    assert len(rows) == 1
    assert at.text_input(key="memo").disabled
    assert not at.button(key="save").disabled
    operation_id = at.session_state["request"]["operation_id"]

    # Chạy lại thông thường không được tự động gửi lại giao dịch.
    at.run()
    assert not at.exception
    assert len(calls) == 1
    assert at.session_state["request"]["operation_id"] == operation_id

    at.button(key="save").click().run()
    assert not at.exception
    assert at.session_state["phase"] == "SAVED"
    assert not at.error
    assert at.success[0].value == "Đã lưu khoản chi #1."
    assert len(calls) == 2
    assert len(rows) == 1
    assert calls[0][0] == calls[1][0] == operation_id
    assert calls[0][1] == calls[1][1]

    at.run()
    assert not at.exception
    assert len(calls) == 2
```

Kiểm thử này chứng minh giao diện giữ đúng hợp đồng thử lại. Nó **chưa chứng minh** cơ sở dữ liệu thực thi đúng ràng buộc duy nhất, vì tầng lưu trữ đã bị thay bằng bản giả. Cần một kiểm thử tích hợp riêng cho `repository.py` với cơ sở dữ liệu tạm:

1. Gọi hai lần cùng `operation_id` và cùng dữ liệu, nhận cùng ID.
2. Đếm số dòng và xác nhận chỉ có một dòng.
3. Gọi cùng mã với nội dung khác, mong đợi `ValueError` và không làm đổi bản ghi cũ.
4. Dùng mã mới với cùng nội dung, xác nhận tạo bản ghi mới.
5. Nếu hệ thống có ghi đồng thời, kiểm tra cả trường hợp đồng thời ở tầng cơ sở dữ liệu phù hợp.

Không lấy bản giả trong AppTest để thay luôn bằng chứng tích hợp. Hai loại kiểm thử bảo vệ hai ranh giới khác nhau.

## 7. Trạng thái phiên không phải cam kết “chính xác một lần”

Cần phân biệt ba tầng bảo vệ:

| Tầng | Cách bảo vệ trong ví dụ | Không bảo đảm điều gì? |
|---|---|---|
| Giao diện | Khóa nút sau thành công; có thao tác tạo khoản mới rõ ràng | Không phải hàng rào bảo mật hoặc chống yêu cầu ngoài giao diện |
| Phiên ứng dụng | Giữ `request` và mã yêu cầu qua các lần chạy lại | Không tự tồn tại qua mọi lần mất phiên, khởi động lại hoặc triển khai mới |
| Lưu trữ | Ràng buộc duy nhất và kiểm tra nội dung cho cùng mã | Không nhận ra hai mã khác nhau thực ra đến từ cùng một ý định người dùng |

Trong ví dụ, `operation_id` chỉ được giữ trong `session_state`. Nếu phiên mất hoàn toàn trong lúc kết quả còn mơ hồ, ứng dụng mới không tự biết mã cũ. Hệ thống nghiệp vụ quan trọng cần lưu mã giao dịch ở nơi bền vững và có luồng tra cứu hoặc khôi phục yêu cầu đang chờ. Không nên quảng bá ví dụ này là bảo đảm “exactly once” cho mọi tình huống.

Với gửi email, webhook hoặc tác vụ nền, một giao dịch cơ sở dữ liệu cục bộ không tự làm cho hành động bên ngoài trở nên idempotent. Có thể cần khóa yêu cầu mà dịch vụ bên ngoài hỗ trợ, hoặc mẫu outbox cùng cơ chế khử trùng ở bên nhận. AppTest nên kiểm tra ứng dụng tạo đúng một yêu cầu công việc; kiểm thử worker và hệ thống nhận cần được tách riêng.

### Không dùng cache như cờ “đã gửi”

`st.cache_data` phù hợp với kết quả tính toán hoặc dữ liệu có thể tái sử dụng theo khóa cache và chính sách hết hạn. Nó không phải nhật ký giao dịch. Cache có thể hết hạn, bị xóa hoặc có phạm vi chia sẻ khác với trạng thái phiên. Đưa thao tác ghi vào hàm cache có thể vừa bỏ qua thao tác người dùng thật sự muốn thực hiện, vừa không ngăn được lặp khi cache mất.

`st.cache_resource` thường giữ tài nguyên như kết nối hoặc đối tượng dịch vụ. Đặt bản nháp hay cờ `saved` của một người vào tài nguyên dùng chung có thể làm rò trạng thái giữa các phiên. Kiểm thử hai phiên giúp phát hiện một số lỗi như vậy nhưng vẫn cần hiểu đúng phạm vi của từng loại trạng thái.

## 8. Chọn tương tác kiểm thử giống ý định người dùng

### Một sự kiện hay nhiều sự kiện?

Với widget ngoài form, nhập từng trường và `.run()` sau từng lần mô phỏng chuỗi lượt chạy lại. Đây là lựa chọn hữu ích khi muốn bắt lỗi ghi dữ liệu trong quá trình người dùng đang nhập.

Trong form, các giá trị được gửi theo lô khi nhấn nút submit. Khi viết AppTest cho form, có thể chuẩn bị các giá trị rồi kích hoạt nút gửi và chạy theo hành vi của phiên bản hỗ trợ. Không nên coi việc chạy lại sau mỗi ô nhập trong form là mô phỏng chính xác hành vi trình duyệt. Nên có kiểm tra trình duyệt riêng nếu phụ thuộc vào thời điểm gửi, bàn phím hoặc thành phần tùy biến.

### Không bỏ qua logic cần kiểm tra bằng cách sửa thẳng trạng thái

Để kiểm tra nhập liệu, ưu tiên:

```python
at.text_input(key="memo").input("Mua sách").run()
```

Không thay bằng:

```python
at.session_state["memo"] = "Mua sách"
at.run()
```

Cách thứ hai hữu ích khi chuẩn bị một điều kiện khó đạt tới, nhưng có thể bỏ qua sự kiện widget hoặc callback mà bài kiểm thử định xác minh. Nếu dùng nó để khởi tạo một tình huống biên, hãy nêu rõ và chỉ kết luận về phần hành vi thực sự được chạy.

### Cô lập phụ thuộc đúng nơi

Ứng dụng mẫu dùng `import repository` rồi gọi `repository.save_expense(...)`, nên kiểm thử thay chính thuộc tính đó trước lượt chạy đầu tiên. Nếu ứng dụng lấy một tham chiếu hàm ở nơi khác bằng `from repository import save_expense`, hoặc đã giữ dịch vụ trong cache, thay đổi thuộc tính module ban đầu có thể không thay được tham chiếu đang dùng.

Khi kiểm thử vô tình chạm cơ sở dữ liệu thật, đừng chỉ thêm lệnh xóa dữ liệu sau test. Hãy sửa điểm thay thế phụ thuộc, bảo đảm fixture được áp dụng trước lúc tác dụng phụ có thể xảy ra, và giữ môi trường kiểm thử riêng. Không đặt khóa API thật trong fixture để “cho test chạy được”.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Gọi `insert_expense()` ở cấp script khi `pending` khác `None` | Trạng thái còn giữ qua nhiều lượt chạy, khiến mỗi lượt dựng giao diện lại ghi một lần | Chuyển lệnh lưu vào callback; giữ ở cấp script chỉ các lệnh hiển thị. Thêm một lượt `at.run()` sau lưu và khẳng định số lần gọi không tăng. |
| Nhấn “Thử lưu lại” lại tạo `uuid4()` mới | Phía gọi không biết lần trước đã ghi hay chưa; mã mới làm hàng rào khử trùng mất tác dụng | Chỉ tạo mã khi từ `DRAFT` sang `PENDING`; giữ nguyên cả mã và payload trong mọi lần thử lại của yêu cầu đó. |
| Kiểm thử chỉ có `assert at.success` hoặc chỉ đếm số dòng | Thông báo đúng không chứng minh dữ liệu đúng; kho idempotent có thể che một lệnh gọi lặp | Khẳng định payload, phase, số lần gọi và số dòng riêng biệt. Ca bình thường cần `1` lần gọi/`1` dòng; ca mất xác nhận có thể cần `2` lần gọi/`1` dòng. |
| Dùng biến cục bộ `saved = False` hoặc cache làm cờ đã lưu | Biến cục bộ bị đặt lại; cache không phải trạng thái giao dịch và có thể hết hạn hoặc chia sẻ ngoài ý muốn | Dùng `session_state` cho luồng phiên, dùng mã yêu cầu và ràng buộc duy nhất cho dữ liệu; không đặt thao tác ghi trong hàm cache. |
| Gán `s["memo"] = ""` ngay sau khi đã dựng widget cùng khóa | Sửa trạng thái widget sai thời điểm có thể gây ngoại lệ thay vì tạo bản nháp mới | Đặt việc reset trong callback `new_draft()` để nó chạy trước lượt dựng widget tiếp theo; khẳng định `not at.exception` sau thao tác tạo mới. |
| `monkeypatch` sai điểm tham chiếu hoặc áp dụng sau `.run()` đầu | Ứng dụng vẫn dùng hàm thật, có thể ghi vào cơ sở dữ liệu hoặc gọi dịch vụ ngoài | Với cấu trúc mẫu, thay `repository.save_expense` trước `start_app()`; kiểm tra spy nhận đúng yêu cầu và dùng kho tạm riêng khi kiểm thử tích hợp. |
| Dùng một đối tượng AppTest cho “hai người dùng” | Hai chuỗi thao tác vẫn thuộc cùng một phiên nên không phát hiện rò bản nháp | Tạo hai `AppTest.from_file(...).run()` độc lập; sửa A, chạy lại B rồi so sánh từng `session_state` và giá trị widget. |

## Bài thực hành

Mỗi bài là một thay đổi độc lập trên ứng dụng mẫu, dùng kho giả hoặc cơ sở dữ liệu tạm, không gọi dịch vụ bên ngoài. Bắt đầu lại từ bản mẫu đúng trước mỗi bài để lỗi cố ý của bài cuối không ảnh hưởng các bài khác.

### Bài 1. Kiểm tra giới hạn nội dung

Thêm quy tắc nội dung tối đa 120 ký tự **sau khi bỏ khoảng trắng hai đầu**. Dữ liệu kiểm thử gồm `"x" * 120`, `"x" * 121` và `"  " + "x" * 120 + "  "`, mỗi ca dùng phiên và kho giả mới. Đầu ra: hai ca có nội dung đã chuẩn hóa dài 120 lưu được đúng một dòng; ca 121 hiện lỗi `Nội dung tối đa 120 ký tự.`, giữ `DRAFT`, `request is None`, không có lần gọi lưu và không có dòng nào. Giữ quy tắc cấm nội dung rỗng đã có.

### Bài 2. Thử lại lỗi trước khi ghi

Với bản nháp **10 nghìn đồng**, **Ăn uống**, nội dung **Ăn sáng**, tạo kho giả mà lần gọi đầu báo `RepositoryUnavailable` **trước** khi tạo dòng; lần gọi thứ hai mới lưu. Đầu ra kiểm thử phải chứng minh: sau lần đầu có `1` lần gọi/`0` dòng và phase `PENDING`; một lượt chạy lại thuần túy không đổi hai số này; sau nhấn thử lại có `2` lần gọi/`1` dòng, cùng mã, cùng payload, phase `SAVED` và hết thông báo lỗi.

### Bài 3. Widget chỉ xem không tạo giao dịch

Thêm checkbox `Hiện hướng dẫn` với key `show_help`, không đặt trong callback lưu. Trong một phiên mới, nhập **Gửi xe**, lưu thành công với giá trị tiền và nhóm mặc định, rồi bật và tắt checkbox, mỗi thao tác có `.run()`. Đầu ra: nội dung hướng dẫn xuất hiện khi bật và biến mất khi tắt; sau mỗi lượt vẫn `SAVED`, không có ngoại lệ, số lần gọi lưu và số dòng đều bằng `1`.

### Bài 4. Kiểm chứng bộ kiểm thử bằng lỗi cố ý

Trên bản mẫu chưa có thay đổi ở các bài khác, tạm thêm lệnh `repository.save_expense(...)` ở cấp script dưới điều kiện `s["phase"] == "SAVED"`, dùng lại mã và payload trong `s["request"]`. Chạy `test_input_save_and_later_reruns` với kho giả. Đầu ra cần nêu khẳng định đầu tiên bị lỗi, số lần gọi và số dòng lúc đó, cùng lý do hai số có thể khác nhau. Xóa lệnh gây lỗi và xác nhận bộ kiểm thử mẫu trở lại đạt; không để lỗi cố ý trong sản phẩm cuối.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Trong callback `save()`, ngay sau nhánh kiểm tra `not memo` và trước khi tạo `request`, thêm:

```python
if len(memo) > 120:
    s["error"] = "Nội dung tối đa 120 ký tự."
    return
```

Tạo ba ca độc lập bằng tham số hóa pytest. Sau nhập và nhấn lưu, luôn kiểm tra `not at.exception`. Hai ca 120 phải có `phase == "SAVED"`, `len(calls) == len(rows) == 1` và `len(calls[0][1]["memo"]) == 120`. Ca 121 phải có đúng thông báo đã nêu, `phase == "DRAFT"`, `request is None`, `not calls`, `not rows`, `not at.success`. Đặt kiểm tra sau `strip()` tránh từ chối sai ca có khoảng trắng bao quanh; đặt trước tạo yêu cầu bảo đảm dữ liệu bị từ chối chưa làm mở giao dịch.

**Bài 2.** Có thể thay riêng hàm lưu bằng bản giả sau, với `calls = []` và `rows = {}` cục bộ trong test:

```python
def fail_before_write_once(operation_id, payload):
    calls.append((operation_id, dict(payload)))
    if len(calls) == 1:
        raise repository.RepositoryUnavailable("Lỗi trước khi ghi")
    if operation_id not in rows:
        rows[operation_id] = {"id": 1, "payload": dict(payload)}
    assert rows[operation_id]["payload"] == payload
    return {"id": rows[operation_id]["id"]}
```

Áp dụng `monkeypatch.setattr(repository, "save_expense", fail_before_write_once)` trước `start_app()`. Sau lần nhấn lưu đầu, lưu lại `request["operation_id"]`, kiểm tra `PENDING`, có lỗi, không có thành công, `len(calls) == 1` và `len(rows) == 0`. Sau `at.run()`, số lần gọi vẫn `1`. Nhấn thử lại, kiểm tra không có ngoại lệ, `SAVED`, không còn lỗi, có thành công, `len(calls) == 2`, `len(rows) == 1`, hai mã đều bằng mã đã giữ và hai payload bằng nhau. Khác ca mất xác nhận ở mục 6, số dòng trung gian là `0` thay vì `1`; ứng dụng không cần đoán lỗi xảy ra trước hay sau ghi để thử lại đúng hợp đồng.

**Bài 3.** Thêm ở phần dựng giao diện:

```python
if st.checkbox("Hiện hướng dẫn", key="show_help"):
    st.info("Nhấn Tạo khoản mới để ghi khoản chi tiếp theo.")
```

Sau khi lưu, dùng `at.checkbox(key="show_help").set_value(True).run()`, kiểm tra `at.info[0].value` khớp thông báo. Sau `.set_value(False).run()` trên checkbox lấy lại từ `at`, kiểm tra `not at.info`. Cả hai lần đều khẳng định `not at.exception`, phase vẫn `SAVED`, `len(calls) == len(rows) == 1`. Checkbox có thể gây chạy lại, nhưng không đại diện cho ý định lưu nên không được gọi repository.

**Bài 4.** Ngay ở lượt nhấn lưu đầu tiên, callback gọi lưu một lần rồi script đi vào nhánh `SAVED` và gọi thêm lần nữa. Vì vậy khẳng định `assert len(calls) == 1` ngay sau thao tác lưu là lỗi đầu tiên, với `2` lần gọi nhưng vẫn `1` dòng do kho giả khử trùng theo cùng mã. Nếu chỉ chèn lỗi sau khi đã có trạng thái lưu, khẳng định tương ứng trong vòng `at.run()` sẽ bắt lần gọi tăng thêm. Kiểm thử chỉ tìm thông báo “Đã lưu” hoặc chỉ đếm dòng có thể bỏ sót lỗi này. Xóa hẳn lệnh lưu ở cấp script, không sửa kỳ vọng thành `2` để làm test đạt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `AppTest.from_file("app.py")` hoặc thao tác `.input("Mua sách")` chưa đủ để quan sát kết quả xử lý mới?
2. Một ca thử lại có hai lần gọi lưu nhưng chỉ một dòng. Khi nào đó là đúng, khi nào vẫn là lỗi?
3. Vì sao phải giữ cả payload cùng `operation_id`, thay vì cho phép sửa bản nháp khi yêu cầu đang `PENDING`?
4. Nếu nút lưu đã bị khóa sau thành công, vì sao vẫn cần ràng buộc duy nhất ở cơ sở dữ liệu?
5. Vì sao hai đối tượng AppTest không đủ để chứng minh ứng dụng phục hồi được một yêu cầu đang chờ sau khi mất phiên hoàn toàn?
6. AppTest dùng kho giả đã vượt qua mọi ca. Có thể kết luận SQLite khử trùng đúng và giao diện JavaScript tùy biến hoạt động đúng không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `from_file()` tạo bộ điều khiển kiểm thử, còn thao tác widget chuẩn bị đầu vào/sự kiện. Cần `.run()` để script xử lý và dựng cây phần tử mới; đọc ngay trước đó có thể vẫn là kết quả của lượt trước.
2. Đúng khi người dùng thử lại một yêu cầu có kết quả chưa rõ, hai lần gọi giữ nguyên mã và payload và cuối cùng trả cùng ID. Vẫn là lỗi nếu lần gọi thứ hai chỉ do dựng lại màn hình hoặc sửa widget chỉ xem; hàng rào khử trùng không làm một lệnh gọi thừa trở nên đúng.
3. Cùng mã phải nhận diện cùng một thao tác có nội dung bất biến. Nếu payload đổi, hệ thống không biết nên trả bản ghi cũ hay ghi nội dung mới; repository mẫu chủ động báo `ValueError` thay vì âm thầm chấp nhận sự mâu thuẫn đó.
4. Khóa nút là điều khiển giao diện, không bảo vệ mọi đường gọi hoặc các yêu cầu đồng thời. Ràng buộc duy nhất là hàng rào lưu trữ để hai lần gửi cùng mã không tạo hai dòng, dù các lần gửi không đến từ cùng một lượt giao diện.
5. Hai đối tượng kiểm tra phạm vi trạng thái của hai phiên đang hoạt động, không chứng minh độ bền qua mất phiên. Mã yêu cầu trong `session_state` có thể mất; muốn phục hồi phải có nơi giữ mã bền vững và luồng tra cứu/tiếp tục riêng.
6. Không. Kho giả chỉ chứng minh ứng dụng tuân thủ hợp đồng gọi đã mô phỏng; phải kiểm thử tích hợp `repository.py` với kho tạm để kiểm chứng ràng buộc thật. AppTest không chạy trình duyệt thật, nên JavaScript và hành vi thành phần tùy biến cần kiểm thử trình duyệt thích hợp.

</details>

## Checklist nghiệm thu

- [ ] Phiên mới có `DRAFT`, số tiền `10`, nhóm `Ăn uống`, nội dung rỗng và chưa gọi lưu.
- [ ] Mỗi thao tác nhập liệu ngoài form được kiểm tra qua `.run()`; chỉ sửa bản nháp không gọi repository.
- [ ] Nội dung chỉ gồm khoảng trắng hiện lỗi, không tạo `request` và không tạo dòng.
- [ ] Lưu hợp lệ gửi đúng số tiền theo đơn vị nghìn đồng, đúng nhóm và nội dung đã `strip()`.
- [ ] Lưu thành công chuyển sang `SAVED`, hiện đúng ID, khóa ô nhập và nút lưu; chạy lại ít nhất ba lần không tăng số lần gọi.
- [ ] Lỗi trước khi ghi giữ `PENDING` với `0` dòng; mất phản hồi sau ghi giữ `PENDING` với `1` dòng trong kho giả.
- [ ] Thử lại giữ nguyên mã và payload, nhận cùng kết quả và không tạo dòng thứ hai; chạy lại thuần túy trong `PENDING` không tự thử lại.
- [ ] Tạo khoản mới reset đúng widget, không gọi lưu; lần lưu chủ đích tiếp theo tạo mã mới dù nội dung giống nhau.
- [ ] Hai đối tượng AppTest giữ bản nháp riêng; mọi lượt chạy quan trọng đều kiểm tra `not at.exception`.
- [ ] AppTest thay đúng phụ thuộc trước khi chạy ứng dụng; kiểm thử tích hợp dùng cơ sở dữ liệu tạm, không chạm dữ liệu thật hoặc dịch vụ ngoài.
- [ ] Kiểm thử repository thật xác nhận cùng mã/cùng nội dung trả cùng ID, cùng mã/khác nội dung bị từ chối, mã mới/cùng nội dung tạo dòng mới.
- [ ] Phạm vi bảo đảm được ghi rõ: không dùng cache làm nhật ký giao dịch, không coi trạng thái phiên là bền vững hoặc quảng bá bảo đảm “exactly once” toàn hệ thống.

## Ghi nhớ

Khi hoàn thành, bộ kiểm thử cần kể được một câu chuyện rõ ràng: nhập dữ liệu không ghi, nhấn lưu hợp lệ mới ghi, chạy lại không ghi thêm, thử lại giữ cùng yêu cầu, và tạo bản nháp mới mới mở ra một giao dịch mới. Đó là ranh giới giúp giao diện dữ liệu Streamlit vẫn dễ viết mà không đánh đổi tính đúng đắn của ứng dụng Python.

## Tài liệu tham khảo

- [Streamlit — App testing](https://docs.streamlit.io/develop/api-reference/app-testing): Tra cứu AppTest, cách truy cập phần tử, thao tác widget và chạy ứng dụng trong kiểm thử.
- [Streamlit — Session State](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.session_state): Tra cứu phạm vi trạng thái phiên, thứ tự callback và giới hạn khi sửa khóa widget.
- [Streamlit — Execution flow](https://docs.streamlit.io/develop/api-reference/execution-flow): Đối chiếu cơ chế chạy lại, form và các công cụ điều khiển luồng thực thi.
- [pytest — How to monkeypatch/mock modules and environments](https://docs.pytest.org/en/stable/how-to/monkeypatch.html): Tra cứu cách thay thuộc tính phụ thuộc trong phạm vi test và tự khôi phục sau test.
- [SQLite — UPSERT](https://www.sqlite.org/lang_upsert.html): Tra cứu `ON CONFLICT`, ràng buộc duy nhất và hành vi `DO NOTHING` dùng ở tầng lưu trữ mẫu.
