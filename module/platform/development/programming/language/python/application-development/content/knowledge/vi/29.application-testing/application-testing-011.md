# Kiểm thử luồng nghiệp vụ xuyên CLI hoặc API, cơ sở dữ liệu và worker với dữ liệu, thời gian cùng trạng thái được kiểm soát

> **Trọng tâm bài học:** Kiểm thử một luồng nghiệp vụ qua adapter CLI hoặc API do ứng dụng sở hữu, dữ liệu đã commit và worker hữu hạn bằng các bằng chứng quan sát ở từng chặng. **Nguyên tắc cốt lõi:** Giữ thật đường đi qua các thành phần cần phối hợp, đồng thời điều khiển đầu vào, đồng hồ và lỗi để kiểm chứng cả điều phải xảy ra lẫn điều không được thay đổi.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Chọn một hành trình nghiệp vụ có ý nghĩa thay vì ghép nhiều kiểm thử đơn vị bằng mock.
- Dùng cơ sở dữ liệu thật trong vùng tạm, có kết nối mới để kiểm tra dữ liệu đã commit.
- Điều khiển đồng hồ, dữ liệu, thứ tự xử lý và lỗi tạm thời mà không dùng `sleep`.
- Phân biệt yêu cầu đã được nhận với công việc đã hoàn tất; kiểm tra cả trạng thái trung gian và trạng thái kết thúc.
- Chứng minh giới hạn xử lý, thử lại, chống tạo trùng và rollback trong phạm vi mô hình đã chọn.

Ví dụ là tài liệu để đọc và xây dựng bộ kiểm thử offline. Các đoạn mã dưới đây không phải báo cáo một lần thực thi thành công.

### Bối cảnh và phạm vi

Một hàm tính toán đúng chưa bảo đảm người dùng có thể hoàn thành công việc. CLI có thể đọc sai tham số; dữ liệu đã lưu nhưng công việc nền chưa được ghi; worker đọc được công việc nhưng kết quả không được commit. Kiểm thử luồng nghiệp vụ nối các phần này lại bằng một kịch bản có đầu vào và kết quả quan sát được.

Trong phạm vi xây dựng ứng dụng Python, bài này chọn một luồng nhỏ nhưng đi qua đủ ba ranh giới: **CLI trong cùng tiến trình → SQLite tạm → worker hữu hạn**. Bài cũng chỉ ra cách thay đầu vào bằng API trong tiến trình. Không mở máy chủ WSGI/ASGI, không kết nối broker, không gửi thư, không gọi mạng và không tạo tác vụ nền sống lâu.

## 1. Chốt hợp đồng nghiệp vụ trước khi viết kiểm thử

### Tình huống: lập bản tổng hợp chi phí nội bộ

Người dùng gửi mã báo cáo và tổng chi phí bằng đồng Việt Nam. Ứng dụng nhận yêu cầu, lưu báo cáo, đồng thời tạo một công việc. Worker dựng chuỗi tổng hợp và lưu vào chính cơ sở dữ liệu. Không có thanh toán, chứng từ pháp lý hay người nhận bên ngoài.

Dữ kiện giả lập:

| Thành phần | Quy ước của bài |
|---|---|
| Mã báo cáo | `R-001` đến `R-999`, theo mẫu `R-` và đúng ba chữ số; `R-000` cũng hợp lệ về cú pháp trong mã minh họa |
| Số tiền | Số nguyên từ 1 đến 1.000.000 VND; không dùng `float` |
| Đồng hồ | Ban đầu bằng 1.000 giây kể từ mốc mô phỏng, không phải thời gian hiện tại |
| Hàng đợi | Bảng `jobs` trong cùng cơ sở dữ liệu với báo cáo |
| Thử lại | Tối đa hai lần xử lý; lỗi tạm thời lần đầu thì đợi thêm 10 giây mô phỏng |
| Thứ tự | `due_at` tăng dần, sau đó `report_id` tăng dần để phá hòa |
| Mỗi lượt worker | Tối đa `limit` lần lấy và xử lý công việc, không tự tăng thời gian |

Mã báo cáo do bài kiểm thử cung cấp, đồng thời là khóa chống tạo trùng. Cùng mã, cùng số tiền thì trả về báo cáo hiện có. Cùng mã nhưng số tiền khác thì từ chối. Không sinh UUID ngẫu nhiên rồi đoán kết quả.

Hợp đồng trạng thái:

```text
Nhận hợp lệ: báo cáo QUEUED + công việc PENDING, attempts=0

PENDING, đến hạn -- xử lý thành công --> DONE + báo cáo READY + một kết quả
PENDING, đến hạn -- lỗi tạm lần 1 --> PENDING, attempts=1, due_at=now+10
PENDING, đến hạn -- lỗi tạm lần 2 --> DEAD + báo cáo FAILED
PENDING, chưa đến hạn --> không thay đổi gì
DONE hoặc DEAD --> không được worker này lấy lại
```

`attempts` đếm những lần xử lý đã được ghi nhận thành công vào cơ sở dữ liệu, không đếm số lần quét hàng đợi. Một ngoại lệ ngoài dự kiến làm rollback thì không tăng bộ đếm. Đây là lựa chọn rõ ràng của ví dụ, không phải quy tắc chung cho mọi hệ thống worker.

Các bất biến cần quan sát:

1. Một báo cáo được nhận phải có đúng một công việc tương ứng.
2. `READY` phải đi kèm đúng một kết quả, số tiền không bị đổi và `completed_at` được ghi.
3. `QUEUED` hoặc `FAILED` không có kết quả; `completed_at` vẫn rỗng trong mô hình này.
4. Gửi lại cùng dữ liệu không tăng số bản ghi, không đặt lại `attempts`, không xếp lịch lại.
5. Lỗi khi ghi công việc phải rollback cả báo cáo mới.
6. Lỗi khi hoàn tất phải rollback cả kết quả lẫn thay đổi trạng thái.

Đây là các điều kiện nghiệp vụ. Số lần gọi một phương thức repository không thay thế được các điều kiện này.

### Sơ đồ luồng và các điểm quan sát

```mermaid
flowchart TD
    A["CLI nhận danh sách đối số"] --> B["argparse và submit kiểm tra đầu vào"]
    B --> C["Commit báo cáo QUEUED và công việc PENDING"]
    C --> D["Snapshot bằng kết nối mới"]
    D --> E["Gọi worker với limit hữu hạn"]
    E --> F{"Có công việc PENDING đến hạn?"}
    F -->|Không| K["Dừng quét và không đổi thêm dữ liệu"]
    F -->|Có| G["Dựng nội dung bằng dữ liệu và thời gian giả lập"]
    G -->|Thành công| H["Commit kết quả, DONE và READY"]
    G -->|Lỗi tạm thời| I["Commit lần thử và lịch mới hoặc DEAD cùng FAILED"]
    G -->|Lỗi ngoài dự kiến| J["Rollback giao dịch và ném lại lỗi"]
    H --> L["Snapshot mới đối chiếu trạng thái và nội dung"]
    I --> L
    J --> L
    K --> L
```

Sơ đồ mô tả đường nhận hợp lệ và một lần chọn công việc; `run_worker` lặp bước chọn tối đa `limit` lần, rồi trả tổng số lần xử lý đã ghi nhận. Các lỗi parser và nghiệp vụ được kiểm tra riêng trong bộ mã phía dưới. Một lượt worker có thể trả số xử lý lớn hơn 0 dù chưa tạo báo cáo `READY`, vì lần lỗi tạm thời đã ghi nhận cũng được tính.

## 2. Chọn phần thật và phần được điều khiển

| Giữ thật | Điều khiển hoặc thay bằng bản giả |
|---|---|
| `argparse` và ánh xạ lỗi của CLI | Danh sách đối số truyền trực tiếp, không đọc `sys.argv` của pytest |
| Hàm nhận báo cáo, SQL, khóa chính, giao dịch | Mã báo cáo, số tiền và thời điểm |
| Tệp SQLite riêng cho từng ca | Đồng hồ có thể tiến thêm đúng số giây yêu cầu |
| Mã chọn công việc, cập nhật thử lại, hoàn tất | Bộ dựng nội dung có kịch bản lỗi tạm thời |
| Chuỗi tổng hợp thuần túy trong nhánh thành công | Số lượt worker do ca kiểm thử gọi rõ ràng |

Không mock `sqlite3.connect`, không thay `INSERT` bằng một lời gọi giả, không mock toàn bộ worker. Nếu làm vậy, ca kiểm thử không còn phát hiện được lỗi giao dịch hoặc dữ liệu không đi qua các lớp.

Mỗi ca dùng một tệp cơ sở dữ liệu trong `tmp_path`. Fixture này cung cấp một đường dẫn tạm riêng cho từng hàm kiểm thử. Không giả định thư mục biến mất ngay khi ca kết thúc; pytest có cơ chế giữ lại một số thư mục của các lần chạy gần đây. Chỉ dùng dữ liệu bịa trong đó. [Tài liệu pytest về tmp_path](https://docs.pytest.org/en/stable/how-to/tmp_path.html).

Môi trường tham chiếu của mã là **Python 3.12 trở lên** với `sqlite3` và một bản pytest đã khóa trong môi trường kiểm thử. Tham số `autocommit` của `sqlite3.connect` có từ Python 3.12. Ví dụ chọn `autocommit=True` và dùng SQL `BEGIN`/`COMMIT`/`ROLLBACK` rõ ràng, không dựa vào mặc định giao dịch. Trong chế độ này không dùng `Connection.commit()` để thay câu SQL `COMMIT`. [Tài liệu Python 3.12 về điều khiển giao dịch](https://docs.python.org/3.12/library/sqlite3.html#transaction-control).

Không cần tải gói trong lúc kiểm thử. Với môi trường offline, chuẩn bị trước Python và các gói đã duyệt từ nguồn nội bộ; không thêm bước gọi dịch vụ thật vào fixture để “chuẩn bị dữ liệu”.

## 3. Sản phẩm mẫu: ứng dụng tổng hợp chi phí nội bộ

Sản phẩm đầu-cuối gồm `report_app.py` ở mục này và `test_report_flow.py` ở mục 4. Ca chính nhận đối số `["R-001", "--amount-vnd", "125000"]` lúc đồng hồ giả lập bằng `1000`, quan sát dữ liệu sau nhận, gọi worker với `limit=1`, rồi gửi lại cùng yêu cầu để chứng minh không tạo trùng. Toàn bộ dữ liệu nằm trong SQLite tạm của ca kiểm thử.

| Chặng | Đầu ra kỳ vọng của ca chính |
|---|---|
| Nhận qua CLI | Mã trả về `0`, stderr rỗng, stdout là JSON `{"report_id": "R-001", "state": "QUEUED"}` |
| Đọc sau nhận | Một báo cáo số tiền `125000`, `created_at=1000`, `completed_at=None`; một công việc `PENDING`, `attempts=0`, `due_at=1000`; chưa có kết quả |
| Worker hoàn tất | Trả `1`; báo cáo `READY`, `completed_at=1000`; công việc `DONE`, `attempts=1`; một kết quả `REPORT R-001; total_vnd=125000` |
| Gửi lại và quét lại | CLI trả trạng thái `READY`; worker trả `0`; snapshot ba bảng không đổi |

Nhánh ngoại lệ dùng cùng số tiền nhưng bộ dựng lỗi tạm thời một lần: tại `1000` công việc vẫn `PENDING`, `attempts=1`, hạn mới `1010`; tại `1009` không được xử lý; đúng `1010` mới chuyển thành `DONE` với `attempts=2`. Mục 4 cung cấp cả ca này lẫn ca hết lượt thử và rollback khi ghi trạng thái cuối thất bại. Đây là đầu ra kỳ vọng từ hợp đồng và mã, không phải nhật ký thực thi.

Đặt nội dung sau trong `report_app.py` của một dự án minh họa riêng. Tất cả kết nối được mở rồi đóng ngay trong thao tác tương ứng. `init_db` chỉ dùng với cơ sở dữ liệu mới; không thay thế hệ thống migration của ứng dụng thực tế.

```python
# report_app.py
import argparse
from contextlib import contextmanager
import json
import re
import sqlite3
import sys


class DomainError(ValueError):
    pass


class TemporaryRenderError(Exception):
    pass


@contextmanager
def database(path):
    con = sqlite3.connect(path, autocommit=True)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    try:
        yield con
    finally:
        con.close()


@contextmanager
def atomic(con):
    con.execute("BEGIN IMMEDIATE")
    try:
        yield
        con.execute("COMMIT")
    except BaseException:
        if con.in_transaction:
            con.execute("ROLLBACK")
        raise


def init_db(path):
    with database(path) as con:
        con.executescript("""
            CREATE TABLE reports (
                report_id TEXT PRIMARY KEY,
                amount_vnd INTEGER NOT NULL
                    CHECK(amount_vnd BETWEEN 1 AND 1000000),
                state TEXT NOT NULL
                    CHECK(state IN ('QUEUED', 'READY', 'FAILED')),
                created_at INTEGER NOT NULL,
                completed_at INTEGER
            );
            CREATE TABLE jobs (
                report_id TEXT PRIMARY KEY NOT NULL
                    REFERENCES reports(report_id),
                state TEXT NOT NULL
                    CHECK(state IN ('PENDING', 'DONE', 'DEAD')),
                attempts INTEGER NOT NULL CHECK(attempts >= 0),
                due_at INTEGER NOT NULL,
                last_error TEXT
            );
            CREATE TABLE results (
                report_id TEXT PRIMARY KEY NOT NULL
                    REFERENCES reports(report_id),
                body TEXT NOT NULL
            );
        """)


def submit(path, report_id, amount_vnd, clock):
    if not isinstance(report_id, str) or not re.fullmatch(
        r"R-[0-9]{3}", report_id
    ):
        raise DomainError("REPORT_ID_FORMAT")
    if type(amount_vnd) is not int or not 1 <= amount_vnd <= 1_000_000:
        raise DomainError("AMOUNT_RANGE")

    with database(path) as con, atomic(con):
        old = con.execute(
            "SELECT amount_vnd, state FROM reports WHERE report_id = ?",
            (report_id,),
        ).fetchone()
        if old is not None:
            if old["amount_vnd"] != amount_vnd:
                raise DomainError("ID_CONFLICT")
            return {"report_id": report_id, "state": old["state"]}

        tick = clock()
        con.execute(
            "INSERT INTO reports VALUES (?, ?, 'QUEUED', ?, NULL)",
            (report_id, amount_vnd, tick),
        )
        con.execute(
            "INSERT INTO jobs VALUES (?, 'PENDING', 0, ?, NULL)",
            (report_id, tick),
        )
        return {"report_id": report_id, "state": "QUEUED"}


def render_report(report_id, amount_vnd):
    # Hàm thuần túy, không mạng, không tệp đầu ra, không thanh toán.
    return f"REPORT {report_id}; total_vnd={amount_vnd}"


def _run_one(path, clock, render, max_attempts, retry_delay):
    tick = clock()
    with database(path) as con, atomic(con):
        row = con.execute(
            """SELECT j.report_id, j.attempts, r.amount_vnd
               FROM jobs AS j
               JOIN reports AS r ON r.report_id = j.report_id
               WHERE j.state = 'PENDING' AND j.due_at <= ?
               ORDER BY j.due_at, j.report_id
               LIMIT 1""",
            (tick,),
        ).fetchone()
        if row is None:
            return False

        report_id = row["report_id"]
        attempt = row["attempts"] + 1
        try:
            body = render(report_id, row["amount_vnd"])
        except TemporaryRenderError:
            terminal = attempt >= max_attempts
            con.execute(
                """UPDATE jobs
                   SET state = ?, attempts = ?, due_at = ?,
                       last_error = 'TEMPORARY'
                   WHERE report_id = ?""",
                (
                    "DEAD" if terminal else "PENDING",
                    attempt,
                    tick if terminal else tick + retry_delay,
                    report_id,
                ),
            )
            if terminal:
                con.execute(
                    "UPDATE reports SET state = 'FAILED' WHERE report_id = ?",
                    (report_id,),
                )
        else:
            con.execute(
                "INSERT INTO results VALUES (?, ?)", (report_id, body)
            )
            con.execute(
                """UPDATE jobs SET state = 'DONE', attempts = ?,
                       last_error = NULL WHERE report_id = ?""",
                (attempt, report_id),
            )
            con.execute(
                """UPDATE reports SET state = 'READY', completed_at = ?
                   WHERE report_id = ?""",
                (tick, report_id),
            )
    return True


def run_worker(
    path, clock, render=render_report, *,
    limit=1, max_attempts=2, retry_delay=10,
):
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("limit must be an integer in 1..100")
    if type(max_attempts) is not int or not 1 <= max_attempts <= 5:
        raise ValueError("max_attempts must be an integer in 1..5")
    if type(retry_delay) is not int or not 1 <= retry_delay <= 3600:
        raise ValueError("retry_delay must be an integer in 1..3600")
    processed = 0
    for _ in range(limit):
        if not _run_one(path, clock, render, max_attempts, retry_delay):
            break
        processed += 1
    return processed


def run_cli(argv, path, clock):
    parser = argparse.ArgumentParser(prog="report-demo", allow_abbrev=False)
    parser.add_argument("report_id")
    parser.add_argument("--amount-vnd", type=int, required=True)
    args = parser.parse_args(argv)
    try:
        payload = submit(path, args.report_id, args.amount_vnd, clock)
    except DomainError as exc:
        print(json.dumps({"error": str(exc)}, sort_keys=True), file=sys.stderr)
        return 3
    print(json.dumps(payload, sort_keys=True))
    return 0
```

### Những lựa chọn giúp kiểm thử có ý nghĩa

- `run_cli` là adapter CLI do ứng dụng sở hữu, nhận danh sách đối số thật cho `argparse`. Nó trả mã kết quả; lớp entry point đóng gói có thể chuyển mã đó thành `SystemExit`. Ví dụ không kiểm tra lớp khởi động tiến trình.
- `clock` là hàm không tham số, trả số giây nguyên trên cùng một thang thời gian. `submit` và worker dùng cùng điểm nối này. Không đọc thời gian hệ thống ở giữa luồng.
- Cơ sở dữ liệu nhận đường dẫn bắt buộc. Không có mặc định như `production.db`, không suy đường dẫn từ thư mục hiện hành, không đọc URL kết nối từ tài khoản thật.
- Báo cáo và công việc được chèn trong cùng một giao dịch. Kết quả và các trạng thái kết thúc cũng được ghi trong cùng một giao dịch.
- `return` bên trong khối `with` vẫn đi qua phần kết thúc của context manager. Kết quả chỉ đến bên gọi sau khi giao dịch thoát bình thường; nếu commit thất bại thì ngoại lệ truyền ra.
- Chỉ lỗi `TemporaryRenderError` được chuyển thành lịch thử lại. Lỗi lập trình hoặc lỗi SQL phải lộ ra và rollback, thay vì bị nuốt rồi báo thành công.

`BaseException` trong `atomic` chỉ dùng để dọn giao dịch rồi **ném lại nguyên lỗi**, không dùng để biến mọi lỗi thành kết quả nghiệp vụ. Kết nối được đóng bằng `finally`; không trông chờ bộ thu gom rác giải phóng khóa.

Worker không có vòng lặp vô hạn. `processed` là **số lần xử lý công việc đã được ghi nhận**, kể cả lần gặp lỗi tạm thời; không phải số báo cáo `READY`. Công việc chưa đến hạn không tiêu tốn một lần xử lý.

Bộ dựng nội dung chạy trong giao dịch chỉ vì ở đây nó là thao tác nội bộ ngắn, hữu hạn và không có tác dụng phụ ngoài SQLite. `limit` giới hạn số công việc, không tạo timeout cho một hàm bị treo. Không mang cấu trúc giữ giao dịch này sang một lời gọi HTTP hoặc công việc kéo dài.

## 4. Bộ kiểm thử điều khiển dữ liệu, thời gian và trạng thái

Tệp `test_report_flow.py` dưới đây dùng lại `report_app.py`. Không có kết nối dùng chung ở phạm vi module hoặc session. Mỗi lần gọi `snapshot` mở kết nối mới, nên các khẳng định đọc trạng thái đã commit, không chỉ thấy dữ liệu chưa commit trên kết nối vừa ghi.

`capsys.readouterr()` cho phép kiểm tra riêng stdout và stderr tại từng chặng; lần đọc tiếp theo lấy phần đầu ra mới. Không ghép tất cả thông báo vào một chuỗi rồi chỉ tìm chữ “OK”. [Tài liệu pytest về chụp stdout/stderr](https://docs.pytest.org/en/stable/how-to/capture-stdout-stderr.html#accessing-captured-output-from-a-test-function).

```python
# test_report_flow.py
from dataclasses import dataclass
import json
import sqlite3

import pytest

from report_app import (
    TemporaryRenderError,
    database,
    init_db,
    render_report,
    run_cli,
    run_worker,
    submit,
)


@dataclass
class FakeClock:
    tick: int = 1000

    def __call__(self):
        return self.tick

    def advance(self, seconds):
        if type(seconds) is not int or seconds < 0:
            raise ValueError("time can only advance by whole seconds")
        self.tick += seconds


class FlakyRenderer:
    def __init__(self, failures):
        self.remaining = failures
        self.calls = []

    def __call__(self, report_id, amount_vnd):
        self.calls.append((report_id, amount_vnd))
        if self.remaining > 0:
            self.remaining -= 1
            raise TemporaryRenderError("scripted local failure")
        return render_report(report_id, amount_vnd)


@pytest.fixture
def env(tmp_path):
    path = tmp_path / "reports.sqlite3"
    init_db(path)
    return path, FakeClock()


def snapshot(path):
    with database(path) as con:
        return {
            "reports": [dict(row) for row in con.execute(
                "SELECT * FROM reports ORDER BY report_id"
            )],
            "jobs": [dict(row) for row in con.execute(
                "SELECT * FROM jobs ORDER BY report_id"
            )],
            "results": [dict(row) for row in con.execute(
                "SELECT * FROM results ORDER BY report_id"
            )],
        }


def test_cli_to_database_to_worker(env, capsys):
    path, clock = env
    assert snapshot(path) == {"reports": [], "jobs": [], "results": []}
    assert run_cli(["R-001", "--amount-vnd", "125000"], path, clock) == 0
    output = capsys.readouterr()
    assert output.err == ""
    assert json.loads(output.out) == {"report_id": "R-001", "state": "QUEUED"}

    queued = snapshot(path)
    assert queued["reports"] == [{
        "report_id": "R-001", "amount_vnd": 125000, "state": "QUEUED",
        "created_at": 1000, "completed_at": None,
    }]
    assert queued["jobs"] == [{
        "report_id": "R-001", "state": "PENDING", "attempts": 0,
        "due_at": 1000, "last_error": None,
    }]
    assert queued["results"] == []

    assert run_worker(path, clock, limit=1) == 1
    done = snapshot(path)
    assert done["reports"][0]["state"] == "READY"
    assert done["reports"][0]["amount_vnd"] == 125000
    assert done["reports"][0]["completed_at"] == 1000
    assert done["jobs"][0]["state"] == "DONE"
    assert done["jobs"][0]["attempts"] == 1
    assert done["results"] == [{
        "report_id": "R-001", "body": "REPORT R-001; total_vnd=125000",
    }]

    # Gửi lại sau khi hoàn tất không tạo lại hoặc xếp lịch lại.
    assert run_cli(["R-001", "--amount-vnd", "125000"], path, clock) == 0
    repeated = capsys.readouterr()
    assert repeated.err == ""
    assert json.loads(repeated.out)["state"] == "READY"
    assert run_worker(path, clock, limit=1) == 0
    assert snapshot(path) == done


def test_same_id_different_amount_is_rejected_without_mutation(env, capsys):
    path, clock = env
    submit(path, "R-001", 125000, clock)
    before = snapshot(path)
    code = run_cli(["R-001", "--amount-vnd", "250000"], path, clock)
    assert code == 3
    output = capsys.readouterr()
    assert output.out == ""
    assert json.loads(output.err) == {"error": "ID_CONFLICT"}
    assert snapshot(path) == before


@pytest.mark.parametrize("amount", [0, -1, 1_000_001])
def test_invalid_business_amount_has_no_database_effect(env, capsys, amount):
    path, clock = env
    assert run_cli(["R-001", "--amount-vnd", str(amount)], path, clock) == 3
    output = capsys.readouterr()
    assert output.out == ""
    assert json.loads(output.err) == {"error": "AMOUNT_RANGE"}
    assert snapshot(path) == {"reports": [], "jobs": [], "results": []}


def test_parse_error_stops_before_business_logic(env, capsys):
    path, clock = env
    with pytest.raises(SystemExit) as caught:
        run_cli(["R-001", "--amount-vnd", "not-an-integer"], path, clock)
    assert caught.value.code == 2
    output = capsys.readouterr()
    assert output.out == ""
    assert "--amount-vnd" in output.err
    assert snapshot(path) == {"reports": [], "jobs": [], "results": []}


def test_retry_only_at_due_time_and_then_succeeds(env):
    path, clock = env
    submit(path, "R-001", 125000, clock)
    renderer = FlakyRenderer(failures=1)
    assert run_worker(path, clock, renderer, limit=1) == 1
    waiting = snapshot(path)
    assert waiting["jobs"] == [{
        "report_id": "R-001", "state": "PENDING", "attempts": 1,
        "due_at": 1010, "last_error": "TEMPORARY",
    }]
    assert waiting["reports"][0]["state"] == "QUEUED"
    assert waiting["reports"][0]["completed_at"] is None
    assert waiting["results"] == []

    clock.advance(9)
    assert run_worker(path, clock, renderer, limit=5) == 0
    assert snapshot(path) == waiting
    assert renderer.calls == [("R-001", 125000)]

    clock.advance(1)
    assert run_worker(path, clock, renderer, limit=1) == 1
    done = snapshot(path)
    assert done["jobs"][0]["state"] == "DONE"
    assert done["jobs"][0]["attempts"] == 2
    assert done["jobs"][0]["last_error"] is None
    assert done["reports"][0]["state"] == "READY"
    assert done["reports"][0]["completed_at"] == 1010
    assert done["results"] == [{
        "report_id": "R-001", "body": "REPORT R-001; total_vnd=125000",
    }]
    assert renderer.calls == [("R-001", 125000), ("R-001", 125000)]


def test_retry_exhaustion_is_terminal(env):
    path, clock = env
    submit(path, "R-001", 125000, clock)
    renderer = FlakyRenderer(failures=99)
    assert run_worker(path, clock, renderer, limit=1) == 1
    clock.advance(10)
    assert run_worker(path, clock, renderer, limit=1) == 1
    dead = snapshot(path)
    assert dead["jobs"][0]["state"] == "DEAD"
    assert dead["jobs"][0]["attempts"] == 2
    assert dead["reports"][0]["state"] == "FAILED"
    assert dead["reports"][0]["completed_at"] is None
    assert dead["results"] == []

    clock.advance(100)
    assert run_worker(path, clock, renderer, limit=5) == 0
    assert len(renderer.calls) == 2
    assert snapshot(path) == dead
    assert submit(path, "R-001", 125000, clock)["state"] == "FAILED"
    assert snapshot(path) == dead


def test_worker_limit_and_tie_break_order(env):
    path, clock = env
    submit(path, "R-002", 200000, clock)
    submit(path, "R-001", 125000, clock)
    assert run_worker(path, clock, limit=1) == 1
    halfway = snapshot(path)
    assert [(r["report_id"], r["state"]) for r in halfway["reports"]] == [
        ("R-001", "READY"), ("R-002", "QUEUED"),
    ]
    assert len(halfway["results"]) == 1
    assert run_worker(path, clock, limit=1) == 1
    assert run_worker(path, clock, limit=1) == 0
    assert len(snapshot(path)["results"]) == 2


def test_submit_rolls_back_if_job_insert_fails(env):
    path, clock = env
    with database(path) as con:
        con.executescript("""
            CREATE TRIGGER reject_job BEFORE INSERT ON jobs
            BEGIN
                SELECT RAISE(ABORT, 'queue write refused');
            END;
        """)
    before = snapshot(path)
    with pytest.raises(sqlite3.IntegrityError, match="queue write refused"):
        submit(path, "R-001", 125000, clock)
    assert snapshot(path) == before
    assert before == {"reports": [], "jobs": [], "results": []}


def test_completion_rolls_back_if_final_state_write_fails(env):
    path, clock = env
    submit(path, "R-001", 125000, clock)
    with database(path) as con:
        con.executescript("""
            CREATE TRIGGER reject_ready BEFORE UPDATE OF state ON reports
            WHEN NEW.state = 'READY'
            BEGIN
                SELECT RAISE(ABORT, 'final state refused');
            END;
        """)
    before = snapshot(path)
    with pytest.raises(sqlite3.IntegrityError, match="final state refused"):
        run_worker(path, clock, limit=1)
    assert snapshot(path) == before
    assert before["jobs"][0]["attempts"] == 0
    assert before["results"] == []

    # Chỉ bỏ chốt lỗi trong cơ sở dữ liệu tạm của chính ca này.
    with database(path) as con:
        con.execute("DROP TRIGGER reject_ready")
    assert run_worker(path, clock, limit=1) == 1
    assert len(snapshot(path)["results"]) == 1
```

Lỗi cú pháp tham số và lỗi nghiệp vụ là hai hợp đồng khác nhau. Với cấu hình mặc định dùng trong ví dụ, `argparse` ghi lỗi đối số ra stderr và kết thúc bằng mã 2; bài kiểm thử bắt `SystemExit`. Mã 3 và JSON `AMOUNT_RANGE` là quy ước riêng do `run_cli` định nghĩa, không phải mã mặc định của Python. Không so sánh nguyên thông báo usage vì cách xuống dòng có thể khác theo môi trường. [Tài liệu Python 3.12 về argparse](https://docs.python.org/3.12/library/argparse.html#exit-on-error).

Hai trigger chỉ tạo lỗi ghi có chủ đích bên trong cơ sở dữ liệu tạm mà ca kiểm thử sở hữu. `RAISE(ABORT, 'queue write refused')` của SQLite hủy câu lệnh hiện tại; phần `atomic` phải rollback toàn giao dịch để hoàn tác các câu lệnh trước đó. Nếu chỉ bỏ câu `INSERT jobs` thất bại mà vẫn giữ báo cáo, ca thứ nhất sẽ phát hiện báo cáo bị bỏ quên. [Tài liệu SQLite về RAISE trong trigger](https://www.sqlite.org/lang_createtrigger.html#the_raise_function).

Không dùng SQLite trigger này trên dữ liệu thật. Nó là một chốt lỗi cục bộ, không phải cơ chế thử độ bền bằng cách tắt máy hoặc làm hỏng tệp.

## 5. Đọc kết quả theo chặng thay vì chỉ nhìn mã thành công

### Dòng thời gian của ca thử lại

| Thời gian mô phỏng | Hành động | Giá trị trả về | Trạng thái mong đợi |
|---|---|---:|---|
| 1.000 | Nhận báo cáo | `QUEUED` | Một báo cáo, một công việc, chưa có kết quả |
| 1.000 | Worker xử lý, bộ dựng lỗi tạm | `1` | `PENDING`, `attempts=1`, `due_at=1010` |
| 1.009 | Worker được gọi lại | `0` | Toàn bộ hàng nghiệp vụ giữ nguyên; bộ dựng chưa được gọi thêm |
| 1.010 | Worker được gọi lại | `1` | `DONE`, `attempts=2`, báo cáo `READY`, một kết quả |

Không có bước “chờ khoảng 10 giây”. Chuyển đồng hồ đến 1.009 chứng minh công việc **chưa được** chạy; chuyển đến đúng 1.010 chứng minh điều kiện biên `due_at <= now`. Một ca chỉ gọi tại 1.011 không phát hiện được lỗi dùng `<` thay cho `<=`.

### Bằng chứng ở mỗi ranh giới

- **Đầu vào:** CLI thực sự giải mã chuỗi số và xác định lỗi parser khác lỗi nghiệp vụ.
- **Sau nhận:** stdout chỉ xác nhận `QUEUED`. Nó không tuyên bố báo cáo đã hoàn tất.
- **Sau commit:** kết nối mới đọc thấy báo cáo và công việc cùng tồn tại.
- **Sau worker:** kiểm tra nội dung kết quả, số lượng, thời gian hoàn tất và hai trạng thái tương ứng.
- **Sau gửi lại hoặc quét lại:** toàn bộ snapshot không đổi, tránh trường hợp trả lời đúng nhưng âm thầm tạo việc trùng.

Snapshot trong bài là ba tập hàng đã sắp thứ tự, không phải ảnh chụp toàn bộ tệp SQLite. So sánh chính xác hữu ích khi schema nhỏ. Trong ứng dụng lớn, chỉ chọn các trường thuộc hợp đồng để không buộc mọi thay đổi cột chẩn đoán phải sửa hàng loạt kiểm thử.

### Bảng bao phủ tối thiểu

| Rủi ro | Ca đã minh họa | Nếu kiểm thử bị rút gọn quá mức |
|---|---|---|
| Nhận yêu cầu nhưng chưa có công việc | Luồng thành công kiểm tra ngay sau CLI | Chỉ nhìn stdout sẽ không thấy lỗi |
| Bản ghi tồn tại dù công việc không ghi được | Lỗi `INSERT jobs`, snapshot trước/sau | Mock enqueue trả thành công che lỗi giao dịch |
| Thử lại sớm hoặc bỏ lỡ đúng hạn | Đồng hồ 1.009 và 1.010 | `sleep` dài làm ca chậm và bỏ qua điều kiện biên |
| Gửi trùng tạo thêm kết quả | Gửi lại sau `READY`, worker trả 0 | Chỉ kiểm tra `READY` chưa đủ |
| Cùng khóa bị thay nội dung | `ID_CONFLICT`, snapshot không đổi | Chỉ kiểm tra mã lỗi chưa chứng minh không ghi dữ liệu |
| Thử lại không bao giờ dừng | Hai lần lỗi rồi `DEAD`, gọi lại vẫn 0 | Chỉ kiểm tra lần lỗi đầu không thấy vòng thử lại vô hạn |
| Worker vượt giới hạn hoặc chọn tùy ý | Hai công việc cùng hạn, `limit=1` | Một công việc duy nhất không kiểm tra được giới hạn |
| Kết quả có nhưng trạng thái cuối chưa ghi | Chốt lỗi khi đổi sang `READY` | Chỉ kiểm tra không có exception không đủ |

Các khẳng định về số lần gọi bộ dựng chỉ là bằng chứng phụ cho thời điểm và số lần xử lý. Chúng không thay thế kiểm tra trạng thái bền vững.

## 6. Khi đầu vào là API trong tiến trình

Có thể giữ nguyên `submit`, schema, đồng hồ và worker, rồi thay adapter CLI bằng một adapter API do ứng dụng sở hữu. Khi đó ca xuyên luồng phải đi qua **adapter thật** để kiểm tra việc đọc payload, ánh xạ lỗi và phản hồi, không gọi thẳng `submit` rồi gọi đó là kiểm thử HTTP.

Hợp đồng API có thể được thiết kế như sau, nhưng chưa phải phần triển khai của mã mẫu:

| Yêu cầu | Phản hồi dự kiến của thiết kế | Quan sát tiếp theo |
|---|---|---|
| Gửi mã và số tiền hợp lệ | `202`, trạng thái `QUEUED` | Báo cáo và công việc đã commit |
| Gửi lại cùng khóa và dữ liệu | Trả trạng thái hiện có theo hợp đồng đã chọn | Không thêm công việc |
| Cùng khóa, số tiền khác | `409`, mã lỗi `ID_CONFLICT` | Snapshot không đổi |
| Dữ liệu sai kiểu hoặc ngoài miền | `400` hoặc `422` theo hợp đồng ứng dụng | Không tạo báo cáo hoặc công việc |
| Đọc báo cáo sau worker | Trả `READY` cùng kết quả | Đúng số tiền và thời gian giả lập |

Các mã này là lựa chọn thiết kế của ví dụ mở rộng, không phải quy định áp dụng cho mọi framework. Cần chốt một lựa chọn trước khi viết assertion.

Với ứng dụng WSGI/ASGI, dùng test client trong tiến trình do framework hỗ trợ cho phiên bản đã khóa; cấp cùng đường dẫn cơ sở dữ liệu tạm và cùng đồng hồ qua cơ chế tạo ứng dụng hoặc dependency injection. Tự quản lý startup/shutdown theo tài liệu framework. Không mở cổng mạng hay gọi URL triển khai thật để hoàn thành ca kiểm thử này.

Không bật chế độ “task chạy ngay” rồi bỏ qua bảng công việc. Đường ghi công việc, thời điểm đến hạn và trạng thái thử lại vẫn cần được quan sát. Sau phản hồi nhận yêu cầu, gọi worker hữu hạn bằng tay như ví dụ CLI.

## 7. Những điều bộ kiểm thử này chưa chứng minh

Đây là kiểm thử tích hợp xuyên nhiều thành phần trong một tiến trình, không phải kiểm thử toàn bộ hệ thống triển khai. Giữ ranh giới này rõ để tránh diễn giải quá mức kết quả.

- **Không kiểm tra shell hoặc gói cài đặt:** chưa kiểm tra console script, quoting của shell, môi trường tiến trình con hay quyền truy cập thư mục sau khi đóng gói. Những kiểm thử đó là lớp khác.
- **Không kiểm tra broker thật:** bảng `jobs` chung giao dịch với báo cáo. Nếu chuyển sang một broker riêng, hai nơi ghi không còn tự động nguyên tử. Cần thiết kế và kiểm thử đường giao nhận, chẳng hạn outbox, ở phạm vi riêng.
- **Không kiểm tra nhiều worker:** mã này minh họa thực thi tuần tự; không chứng minh cơ chế claim/lease, tranh chấp khóa, hết lease hay thu hồi việc của worker bị mất. Không suy ra bảo đảm xử lý đồng thời từ một lượt worker đơn lẻ.
- **Không chứng minh “exactly once” tổng quát:** khóa chính và giao dịch bảo đảm không có hai kết quả cùng mã trong mô hình SQLite này. Nếu thêm gửi thư hoặc ghi ra hệ thống khác, rollback SQLite không hoàn tác được tác dụng phụ đó.
- **Không thay thế cơ sở dữ liệu triển khai:** nếu ứng dụng dùng PostgreSQL hay một hệ khác, SQLite tạm không chứng minh đúng kiểu dữ liệu, migration, mức cô lập hoặc cú pháp riêng của hệ đích. Giữ luồng offline này nhỏ và thêm kiểm thử adapter cơ sở dữ liệu đúng công nghệ ở một tầng được cấp phép riêng.
- **Không mô phỏng mọi loại thời gian:** đồng hồ hiện tại chỉ là giây trên một trục mô phỏng. Múi giờ, ngày lễ, chuyển giờ mùa hè và đồng hồ hệ thống bị lùi cần những hợp đồng riêng nếu nghiệp vụ phụ thuộc chúng.

Một kiểm thử quyết định được kết quả cần kiểm soát tất cả nguồn bất định mà nó sử dụng, không nhất thiết phải giả lập mọi thứ trong ứng dụng. Nếu thêm sắp xếp ngẫu nhiên, định danh tự sinh, cache toàn cục hoặc biến môi trường, phải đưa chúng vào hợp đồng fixture và dọn trạng thái sau mỗi ca.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| CLI trả `0` nhưng không có công việc; chỉ assert stdout | Đường nhận chỉ ghi báo cáo hoặc kiểm thử đã mock enqueue; yêu cầu bị bỏ quên | Giữ SQL thật, đọc `reports` và `jobs` bằng kết nối mới ngay sau CLI; assert mỗi bảng đúng một hàng và `results` rỗng |
| Dữ liệu có trên kết nối ghi nhưng mất ở lần đọc sau | Thiếu commit hoặc lỗi bị che; dùng chung kết nối làm kiểm thử thấy dữ liệu chưa bền vững | Giữ `atomic` bao cả hai lệnh ghi, đọc bằng `snapshot` mở kết nối mới; không đổi fixture sang dùng kết nối ghi để làm ca “xanh” |
| Worker xử lý trước hạn hoặc bỏ qua đúng hạn | Dùng sai đồng hồ hay so sánh `<` thay vì `<=`; việc chạy sai thời điểm dù cuối cùng vẫn hoàn tất | Truyền cùng `FakeClock`, kiểm tra `due_at <= tick`; assert snapshot không đổi ở `1009` và có xử lý ở `1010`, không tăng thời gian chờ thật |
| Gửi lại tạo thêm việc hoặc đặt lại lịch thử | Thiếu khóa nghiệp vụ hay nhánh trả bản ghi cũ; việc đã hoàn tất có thể bị xử lý lại | Giữ khóa chính `report_id`, cùng mã/cùng tiền trả trạng thái cũ, khác tiền trả `ID_CONFLICT`; so sánh toàn bộ snapshot trước/sau, không chỉ đếm lời gọi fake |
| Đổi thứ tự chạy làm ca khác thất bại | DB hoặc `FlakyRenderer` dùng chung giữa các ca; công việc, thời gian và số lỗi còn lại bị rò rỉ | Tạo đường dẫn DB và `FakeClock` trong fixture cấp hàm, tạo renderer mới trong mỗi ca; mỗi ca tự cung cấp đủ đầu vào |
| Lỗi SQL bị ghi thành thử lại rồi không lộ lỗi gốc | `except Exception` bao quá rộng đã nuốt lỗi lập trình hoặc lỗi ghi; có thể tạo trạng thái nửa vời | Chỉ chuyển `TemporaryRenderError` thành lịch thử lại; để lỗi khác ném ra sau rollback, assert `IntegrityError` cùng snapshot trước/sau bằng nhau |
| Nội dung hoặc thứ tự xử lý đổi dù mã không đổi | Đồng hồ thật, định danh ngẫu nhiên hoặc SQL không có thứ tự làm assertion chập chờn | Cấp mã cố định và đồng hồ giả; dùng `ORDER BY due_at, report_id` khi lấy việc và `ORDER BY report_id` khi đọc snapshot |

Khi báo lỗi, giữ lại tên ca, đầu vào giả lập, thời gian, snapshot ba bảng trước/sau và traceback. Không đính kèm bí mật, biến môi trường toàn máy hay dữ liệu người dùng thật. Tệp tạm chỉ là công cụ quan sát, không phải nơi chứa bản sao cơ sở dữ liệu vận hành.

## Bài thực hành

Đây là các đề độc lập cho dự án minh họa offline; mỗi bài bắt đầu bằng fixture `env` mới với DB trống và `FakeClock(1000)`. Bài có nhiều tập dữ liệu dùng ca tham số hóa hoặc fixture mới cho mỗi tập, không kế thừa trạng thái bài trước. Chỉ viết và tự đối chiếu mã theo hợp đồng; không cần kết nối dịch vụ thật.

1. **Gửi lại khi còn chờ.** Nhận qua CLI mã `R-001`, số tiền `125000`; lưu snapshot, tiến đồng hồ thêm `5` rồi gửi lại đúng đối số. Chưa gọi worker. Viết ca kiểm tra hai lần CLI đều trả `0`, stderr rỗng, phản hồi vẫn `QUEUED`; đầu ra DB phải giữ nguyên toàn bộ snapshot, gồm `created_at`, `due_at`, `attempts` và không có kết quả.
2. **Biên đầu vào.** Viết các ca độc lập gọi trực tiếp `submit`: mã `REPORT-1` với tiền `125000`; mã `R-001` với tiền `1`, `1_000_000`, hoặc `True`. Xác định ca được nhận và ca ném `DomainError` cùng mã lỗi. Với ca lỗi, chứng minh ba bảng vẫn trống; với mỗi biên hợp lệ, chứng minh đúng một báo cáo và công việc được commit, số tiền được giữ nguyên, chưa có kết quả.
3. **Ngoại lệ không được thử lại.** Nhận `R-001`, tiền `125000` bằng CLI, rồi dùng bộ dựng do ca sở hữu chỉ ném `RuntimeError("render bug")`. Gọi worker với `limit=1`. Viết assertion bắt đúng ngoại lệ, snapshot sau bằng trước worker, `attempts=0`, báo cáo chưa thành `FAILED` và không có kết quả.
4. **Giới hạn thử lại bằng một.** Nhận `R-001`, tiền `125000` tại `1000`, tạo `FlakyRenderer(failures=99)` riêng. Gọi worker với `limit=1, max_attempts=1`, sau đó tiến đồng hồ `100` và gọi lại cùng cấu hình. Đầu ra phải cho thấy ngay lần đầu công việc đã `DEAD`, báo cáo `FAILED`, chỉ có một lần gọi bộ dựng và lần quét sau không thay đổi dữ liệu.
5. **Tổng hợp thứ tự và thử lại.** Nhận `R-002` với tiền `200000` trước, rồi `R-001` với tiền `125000`, cùng tại `1000`. Dùng một `FlakyRenderer(failures=1)` mới và gọi worker `limit=2` với cấu hình thử lại mặc định. Xác định số xử lý, thứ tự gọi renderer và trạng thái từng bảng; chứng minh việc dời đến `1010` không bị lấy lại tại `1000`. Sau đó tiến thêm `10`, gọi worker `limit=1` để hoàn tất việc còn lại và xác định nội dung hai kết quả.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Sau lần nhận đầu, `created_at=1000`, `due_at=1000`, `attempts=0`, `completed_at=None`, báo cáo `QUEUED`, công việc `PENDING`, `results=[]`. Lần hai diễn ra tại `1005` vẫn trả JSON có `state="QUEUED"`. Assert `snapshot(path) == before` sau khi đọc stdout/stderr lần hai. Đếm bản ghi đơn thuần chưa phát hiện việc vô tình đặt lại hạn; nhánh khóa trùng phải trả trước khi ghi hay lấy thời điểm tạo mới.
2. Import thêm `DomainError` vào tệp kiểm thử. `REPORT-1` bị từ chối với `REPORT_ID_FORMAT`; `True` bị từ chối với `AMOUNT_RANGE`, vì `bool` là lớp con của `int` nhưng `type(True) is int` sai. Dùng `pytest.raises(DomainError, match="REPORT_ID_FORMAT")` cho mã sai, `pytest.raises(DomainError, match="AMOUNT_RANGE")` cho Boolean và so sánh ba bảng trống ở từng ca lỗi. Tiền `1` và `1_000_000` đều được nhận vì hai đầu miền là bao gồm; kiểm tra hàng báo cáo giữ đúng tiền, `QUEUED`, thời gian `1000`, hàng việc `PENDING`, `attempts=0`, `due_at=1000`, chưa có kết quả. Mỗi tập dữ liệu dùng DB mới nên cùng mã `R-001` không gây `ID_CONFLICT` giữa các tập.
3. Lưu `before = snapshot(path)` sau CLI. Bộ dựng có chữ ký `(report_id, amount_vnd)` và chỉ `raise RuntimeError("render bug")`. Bọc lời gọi worker bằng `pytest.raises(RuntimeError, match="render bug")`, rồi assert snapshot bằng `before`, gồm `QUEUED`, `PENDING`, `attempts=0`, `completed_at=None` và không có kết quả. Ngoại lệ không thuộc loại lỗi tạm thời nên `atomic` rollback rồi ném lại; không viết assertion đợi nó tự thử lại hoặc tự chuyển `DEAD`.
4. Lần đầu worker trả `1`; công việc `DEAD`, `attempts=1`, `due_at=1000`, `last_error="TEMPORARY"`; báo cáo `FAILED`, `completed_at=None`, `results=[]`. Lưu snapshot đó. Tại `1100`, worker trả `0`, snapshot không đổi và `renderer.calls == [("R-001", 125000)]`. `max_attempts=1` làm lần lỗi đầu đạt ngưỡng; không tự đổi `DEAD` thành `PENDING` trong fixture để làm ca vượt qua.
5. Lượt đầu trả `2`, lời gọi là `[("R-001", 125000), ("R-002", 200000)]`: thứ tự lấy việc theo mã phá hòa, không theo thứ tự nhận. Tại `1000`, `R-001` vẫn `QUEUED`, `completed_at=None`, việc `PENDING`, `attempts=1`, `due_at=1010`, lỗi `TEMPORARY`; `R-002` là `READY`, `completed_at=1000`, việc `DONE`, `attempts=1`, `due_at=1000`, lỗi rỗng. Chỉ có kết quả `REPORT R-002; total_vnd=200000`. Quét thêm tại `1000` trả `0` và không gọi renderer thêm, chứng minh không chạy sớm. Tại `1010`, worker `limit=1` trả `1`; `R-001` thành `READY`, `completed_at=1010`, việc `DONE`, `attempts=2`, lỗi rỗng; thêm kết quả `REPORT R-001; total_vnd=125000`. Tổng cộng ba lời gọi renderer, lời cuối cho `R-001`; kết quả `R-002` không đổi. Số xử lý ở lượt đầu là hai dù chỉ có một báo cáo sẵn sàng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mock `sqlite3.connect` rồi kiểm tra “đã gọi enqueue” không đủ cho mục tiêu bài này?
2. `processed=1` và báo cáo `READY` có luôn tương đương không? Vì sao?
3. Kết nối mới trong `snapshot` chứng minh thêm điều gì so với đọc bằng kết nối vừa ghi?
4. Vì sao cần kiểm tra cả thời điểm `1009` và đúng `1010`, thay vì chỉ gọi worker tại `1011`?
5. Khi lỗi ghi trạng thái cuối xảy ra sau khi đã chèn kết quả, vì sao chỉ hủy câu lệnh bị lỗi chưa đủ?
6. Khóa chính và giao dịch trong ví dụ có chứng minh “exactly once” cho gửi thư ra ngoài hoặc xử lý nhiều worker không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Mock bỏ qua SQL, ràng buộc và commit nên không thấy trường hợp có báo cáo nhưng thiếu công việc. Cần đường ghi thật vào DB tạm và bằng chứng từ trạng thái đã commit; đếm lời gọi không thay thế bất biến nghiệp vụ.
2. Không. Một lần gặp `TemporaryRenderError` được ghi nhận cũng tăng `processed`, dù báo cáo còn `QUEUED` hoặc đã `FAILED` vì hết lượt. Phải đọc trạng thái báo cáo và kết quả để biết đã hoàn tất hay chưa.
3. Kết nối mới đọc được dữ liệu mà giao dịch trước đã công bố qua commit, không chỉ trạng thái đang thấy cục bộ trong giao dịch ghi. Điều đó không tự chứng minh độ bền qua mất điện hoặc ngữ nghĩa của một hệ DB khác.
4. `1009` kiểm tra không chạy sớm, còn `1010` kiểm tra dấu bằng trong `due_at <= now`. Chỉ gọi tại `1011` có thể vẫn qua khi mã dùng sai `<`, làm bỏ sót lỗi đúng ranh giới.
5. `RAISE(ABORT, 'final state refused')` hủy câu lệnh hiện tại chứ không tự hoàn tác mọi câu lệnh trước đó của giao dịch. `atomic` phải rollback toàn giao dịch để kết quả vừa chèn, số lần thử và trạng thái không bị lệch nhau.
6. Không. Khóa và giao dịch ở đây chỉ bảo vệ các hàng SQLite trong mô hình tuần tự đã nêu. Tác dụng phụ bên ngoài không được rollback cùng SQLite; cơ chế claim/lease và tranh chấp giữa nhiều worker chưa được kiểm thử.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ đây là luồng trong tiến trình, không tuyên bố đã kiểm thử shell, broker hay triển khai đầy đủ.
- [ ] Mỗi ca tạo DB dưới `tmp_path` riêng, không có URL hoặc đường dẫn mặc định trỏ dữ liệu vận hành.
- [ ] Mã báo cáo, số tiền, đồng hồ và bộ dựng lỗi đều được ca cung cấp; không dùng thời gian thật hoặc `sleep`.
- [ ] Ca qua CLI phân biệt mã parser `2` với lỗi nghiệp vụ `3`, kiểm tra riêng stdout và stderr.
- [ ] Snapshot bằng kết nối mới kiểm tra một báo cáo đi cùng một công việc sau commit, chưa có kết quả khi mới nhận.
- [ ] Ca hoàn tất kiểm tra nội dung, số lượng kết quả, số tiền và `completed_at`, không chỉ kiểm tra `READY`.
- [ ] Ca gửi lại cùng khóa/cùng tiền và cùng khóa/khác tiền đối chiếu snapshot không đổi theo đúng hợp đồng.
- [ ] Ca thử lại quan sát cả trước hạn và đúng hạn, hết lượt thì `DEAD`/`FAILED` và không bị lấy lại.
- [ ] Ca nhiều công việc kiểm tra `limit`, thứ tự phá hòa, và phân biệt số lần xử lý với số báo cáo hoàn tất.
- [ ] Ca lỗi ghi việc, lỗi ghi trạng thái cuối và lỗi ngoài dự kiến chứng minh rollback; chốt lỗi chỉ nằm trong DB tạm do ca sở hữu.
- [ ] Mã tham chiếu ghi rõ Python 3.12+ và pytest được chuẩn bị trước; không tải gói, mở cổng hoặc gọi dịch vụ trong fixture.
- [ ] Chẩn đoán chỉ giữ đầu vào bịa, snapshot và traceback cần thiết, không thu bí mật hay biến môi trường toàn máy.

## Tổng kết

Điểm cốt lõi là tạo một đường đi thật qua những thành phần cần phối hợp, rồi điều khiển môi trường quanh đường đi đó. Một ca tốt cho biết **yêu cầu nào được nhận, dữ liệu nào đã bền vững, công việc nào được phép chạy, và điều gì không được thay đổi**. Nhờ vậy, kết quả không phụ thuộc tốc độ máy, đồng hồ thực hoặc một dịch vụ bên ngoài.

## Tài liệu tham khảo

- [Python 3.12: sqlite3, điều khiển giao dịch](https://docs.python.org/3.12/library/sqlite3.html#transaction-control). Tra cách `autocommit` tương tác với giao dịch SQL tường minh và ranh giới commit/rollback của ví dụ.
- [pytest: fixture tmp_path](https://docs.pytest.org/en/stable/how-to/tmp_path.html). Tra cách cấp thư mục riêng cho từng ca và chính sách lưu lại thư mục tạm để chẩn đoán.
- [pytest: chụp stdout và stderr](https://docs.pytest.org/en/stable/how-to/capture-stdout-stderr.html#accessing-captured-output-from-a-test-function). Tra `capsys.readouterr()` để kiểm tra phản hồi CLI tại từng chặng.
- [Python 3.12: argparse, exit_on_error](https://docs.python.org/3.12/library/argparse.html#exit-on-error). Tra cách parser mặc định báo lỗi đối số và kết thúc, tách khỏi mã lỗi nghiệp vụ do ứng dụng định nghĩa.
- [SQLite: CREATE TRIGGER, hàm RAISE](https://www.sqlite.org/lang_createtrigger.html#the_raise_function). Tra ý nghĩa `ABORT` trong chốt lỗi ghi cục bộ và lý do vẫn cần rollback toàn giao dịch.
