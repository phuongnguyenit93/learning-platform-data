# Đặt giao dịch cho thao tác nhiều thay đổi và chứng minh rollback khi một bước thất bại

> **Trọng tâm bài học:** Một lần hoàn tất công việc phải đổi trạng thái và ghi sự kiện như một đơn vị nguyên khối, không để lại nửa kết quả khi một bước thất bại.
> **Nguyên tắc cốt lõi:** Để ngoại lệ thoát khỏi ranh giới giao dịch, rồi đối chiếu đầy đủ hai bảng qua kết nối mới sau khi hàm kết thúc; chỉ nhìn thấy lỗi chưa đủ chứng minh rollback.

## Mục tiêu học tập

- Xác định đơn vị nghiệp vụ gồm `UPDATE`, kiểm tra số dòng và `INSERT` cần chung một giao dịch.
- Phân biệt việc hủy câu lệnh do ràng buộc `UNIQUE` với rollback toàn bộ lần thực hiện.
- Thiết kế vòng đời kết nối riêng và vị trí bắt ngoại lệ bên ngoài `with con:`.
- Đối chiếu dữ liệu trước, trạng thái trung gian và dữ liệu sau để chứng minh ca thành công lẫn ca rollback.
- Giải thích kết quả dự kiến khi công việc không tồn tại, đã hoàn tất hoặc được thử lại sau lỗi.

Một lệnh CLI có thể chỉ mất một dòng để gọi nhưng phải sửa nhiều bảng. Chẳng hạn, lệnh hoàn tất công việc vừa chuyển trạng thái công việc, vừa thêm sự kiện vào sổ theo dõi. Nếu thao tác đầu được lưu còn thao tác sau thất bại, người dùng nhận một kết quả nửa vời: danh sách nói rằng đã xong, lịch sử lại không ghi nhận việc đó.

Trong dự án CLI SQLite thuộc học phần phát triển ứng dụng Python, ta cần thiết kế **một lần thực hiện nghiệp vụ thành một đơn vị lưu trữ**. Bài này xây dựng đơn vị ấy và một phép kiểm chứng có dữ liệu trước, dữ liệu trung gian, lỗi dự kiến và dữ liệu sau lỗi. Cách tách trách nhiệm này cũng hữu ích khi nghiệp vụ được gọi từ API hoặc tác vụ nền, nhưng ví dụ dưới đây chỉ là CLI học tập chạy cục bộ.

## 1. Hợp đồng của lệnh và dữ liệu cần giữ nhất quán

### Nghiệp vụ mẫu

Ta tự tạo một bộ dữ liệu giả, không dùng dữ liệu cá nhân hoặc cơ sở dữ liệu đang vận hành:

- Bảng `task` giữ mã, tiêu đề và trạng thái công việc.
- Bảng `task_event` giữ mã sự kiện duy nhất, công việc liên quan và loại sự kiện.
- Lệnh hoàn tất chỉ chấp nhận công việc đang ở trạng thái `todo`.
- Một lần hoàn tất hợp lệ phải đổi `todo` thành `done` **và** thêm đúng một sự kiện `completed`.
- Nếu không thực hiện được một trong hai việc, toàn bộ lần thực hiện không được để lại thay đổi trong hai bảng.

Đây là hợp đồng của lệnh trong ví dụ, không phải khẳng định rằng chỉ khai báo khóa ngoại là cơ sở dữ liệu tự hiểu mọi quy tắc nghiệp vụ. Mọi luồng ghi của ứng dụng phải cùng tôn trọng hợp đồng.

### Điểm xuất phát của mỗi ca

| Bảng | Dữ liệu ban đầu |
|---|---|
| `task` | `(1, 'Viết CLI', 'todo')` |
| `task` | `(2, 'Chuẩn bị mẫu', 'done')` |
| `task_event` | `('seed-event', 2, 'completed')` |

Sự kiện `seed-event` là dữ liệu nền hợp lệ của công việc 2. Ca thành công dùng mã mới `finish-1` cho công việc 1. Ca thất bại cố ý dùng lại `seed-event`, một giá trị bình thường bị trùng ràng buộc duy nhất. Không cần lỗi cú pháp SQL, không cần thay đổi quyền, không cần kết nối đến hệ thống bên ngoài.

### Hai kết quả duy nhất được chấp nhận

| Ca | Công việc 1 sau lệnh | Sự kiện sau lệnh | Kết luận |
|---|---|---|---|
| Thành công | `done` | Có thêm `finish-1` cho công việc 1; giữ nguyên `seed-event` | Cả hai thay đổi đã commit |
| Trùng mã sự kiện | Vẫn `todo` | Chỉ còn sự kiện nền `seed-event` | Lần thực hiện đã rollback |

Trạng thái `done` của công việc 1 nhưng không có sự kiện tương ứng là kết quả sai. Việc chương trình in chữ “lỗi” không làm kết quả sai ấy trở nên chấp nhận được.

## 2. Đặt ranh giới giao dịch ở đâu?

Giao dịch phải bao trùm cả `UPDATE`, kiểm tra kết quả cập nhật và `INSERT`. Không đặt một lần commit ngay sau `UPDATE` rồi hy vọng có thể rollback nó khi `INSERT` lỗi.

```text
Một lần hoàn tất công việc
    ├─ UPDATE task SET status = ? WHERE id = ? AND status = ?
    ├─ kiểm tra đúng một dòng được đổi
    ├─ INSERT INTO task_event(event_key, task_id, kind) VALUES (?, ?, ?)
    └─ kết thúc giao dịch
         ├─ không lỗi: commit cả hai thay đổi
         └─ có lỗi: rollback lần thực hiện
```

```mermaid
flowchart TD
    A["Tạo và commit fixture riêng"] --> B["Chụp before từ kết nối đọc"]
    B --> C["Mở kết nối nghiệp vụ và UPDATE có điều kiện"]
    C --> D{"Đổi đúng một dòng?"}
    D -->|Không| E["Phát sinh TaskNotReady"]
    D -->|Có| I["Đọc done và lưu staged trong bộ nhớ"]
    I --> J["INSERT sự kiện với tham số liên kết"]
    J -->|Mã mới| K["Thoát bình thường và commit"]
    J -->|Trùng mã UNIQUE| F["Ngoại lệ thoát khỏi khối giao dịch"]
    E --> F
    F --> G["Rollback toàn bộ lần thực hiện"]
    G --> H["Đóng kết nối nghiệp vụ và chụp after qua kết nối mới"]
    K --> H
    H --> L["Đối chiếu đầy đủ hai bảng với kỳ vọng của ca"]
```

Sơ đồ phân biệt nhánh không có công việc hợp lệ với nhánh trùng mã sau khi đã đổi trạng thái tạm thời. Chỉ nhánh thứ hai cùng bằng chứng `staged` mới cho thấy đã có thay đổi trước khi cần hoàn tác.

Với cơ chế mặc định `ABORT`, lỗi ràng buộc của một câu lệnh không có nghĩa là các câu lệnh trước trong giao dịch cũng đã bị hủy. Vì vậy ta phải có ranh giới rollback cho **cả nghiệp vụ**, không chỉ trông vào việc câu `INSERT` bị từ chối. Xem [SQLite: cơ chế xử lý xung đột](https://www.sqlite.org/lang_conflict.html).

Các quyết định thiết kế của ví dụ:

1. Hàm hoàn tất sở hữu một kết nối riêng cho một lần thực hiện. Nó không nhận kết nối đang chứa công việc chưa commit của nơi khác.
2. Cả hai câu ghi dùng cùng kết nối và cùng một khối giao dịch.
3. Không có hàm con tự commit ở giữa.
4. Ngoại lệ đi ra khỏi khối giao dịch trước khi được lớp gọi diễn giải.
5. Thông báo thành công chỉ xuất hiện sau khi hàm hoàn tất trả về.
6. Kiểm chứng trạng thái bền vững bằng cách mở kết nối khác sau khi kết nối thực hiện đã đóng.

Đừng giữ giao dịch mở trong lúc chờ người dùng nhập câu trả lời, gọi mạng hay tạo tệp báo cáo dài. Chuẩn bị tham số trước, ghi những thay đổi cần gắn với nhau, rồi kết thúc sớm. SQLite chỉ cho phép một giao dịch ghi đồng thời; đó là lý do thực tế để giới hạn khoảng giữ giao dịch. Xem [SQLite: giao dịch đọc và ghi](https://www.sqlite.org/lang_transaction.html#read_transactions_versus_write_transactions).

## 3. Quy ước Python và phạm vi thực hành

Ví dụ yêu cầu **Python 3.12 trở lên**, có mô-đun `sqlite3`. Nó đặt `autocommit` rõ ràng, không phụ thuộc mặc định của phiên bản Python.

Với `autocommit=False`, `sqlite3` duy trì một giao dịch mở. `with con:` commit khi thoát bình thường, rollback khi ngoại lệ thoát ra; nó không đóng kết nối. Sau commit hoặc rollback, một giao dịch mới được mở. Vì thế không dùng riêng `in_transaction` làm bằng chứng rằng dữ liệu đã được hoàn tác. Tham số dữ liệu được truyền bằng dấu `?` và tuple. Các hành vi này được mô tả trong [tài liệu `sqlite3` của Python](https://docs.python.org/3.13/library/sqlite3.html#transaction-control-via-the-autocommit-attribute).

Hàm mở kết nối ban đầu dùng `autocommit=True` **chỉ để cấu hình**, bật và đọc lại `PRAGMA foreign_keys`, rồi chuyển sang `False` trước nghiệp vụ. SQLite yêu cầu bật khóa ngoại theo từng kết nối và không cho thay đổi cờ này giữa một giao dịch nhiều câu lệnh. Xem [SQLite: bật hỗ trợ khóa ngoại](https://www.sqlite.org/foreignkeys.html#fk_enable).

Phạm vi bài thực hành được cố định:

- Mỗi ca tự tạo một thư mục tạm và một tệp `fixture.sqlite3` mới bên trong.
- Không có tùy chọn nhận đường dẫn cơ sở dữ liệu từ bên ngoài.
- Chỉ có dữ liệu mẫu trong hai bảng do chương trình tạo.
- Thư mục tạm được dọn khi kết thúc ca; không cần giữ hoặc xóa thủ công tệp `.db` nào khác.
- Không dùng CLI này với cơ sở dữ liệu thật. Nếu muốn quan sát lâu hơn, đọc phần dữ liệu được in hoặc điều chỉnh bài tập trong một fixture riêng do mình tạo.

Khóa ngoại giúp không có sự kiện tham chiếu đến công việc không tồn tại. Ràng buộc duy nhất giúp mã sự kiện không bị lặp. Tuy nhiên, lỗi mà ca chính dùng là **trùng mã sự kiện**, không phải lỗi khóa ngoại.

## 4. Sản phẩm mẫu: chương trình minh họa tự chứa

Lưu khối sau thành `transaction_demo.py` trong thư mục học tập của bạn. Mã gồm phần tạo fixture, nghiệp vụ và bộ đối chiếu CLI. Đây là mã để người học thực hành; các kết quả ở phần sau là kết quả dự kiến, không phải nhật ký của một lần chạy đã được thực hiện thay người học.

```python
import argparse
import sqlite3
import sys
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory


class TaskNotReady(Exception):
    """Không có đúng một công việc todo để hoàn tất."""


@contextmanager
def owned_connection(path: Path):
    """Quản lý đóng kết nối; không tự commit ở lớp này."""
    con = sqlite3.connect(path, autocommit=True)
    try:
        con.execute("PRAGMA foreign_keys = ON")
        if con.execute("PRAGMA foreign_keys").fetchone() != (1,):
            raise RuntimeError("Không bật được kiểm tra khóa ngoại")
        con.autocommit = False
        yield con
    finally:
        con.close()


def create_fixture(path: Path) -> None:
    if path.exists():
        raise FileExistsError("Fixture phải là một tệp mới")

    with owned_connection(path) as con:
        with con:
            con.execute("""
                CREATE TABLE task (
                    id INTEGER PRIMARY KEY,
                    title TEXT NOT NULL,
                    status TEXT NOT NULL
                        CHECK (status IN ('todo', 'done'))
                )
            """)
            con.execute("""
                CREATE TABLE task_event (
                    event_key TEXT NOT NULL UNIQUE,
                    task_id INTEGER NOT NULL REFERENCES task(id),
                    kind TEXT NOT NULL CHECK (kind = 'completed')
                )
            """)
            con.executemany(
                "INSERT INTO task(id, title, status) VALUES (?, ?, ?)",
                [
                    (1, "Viết CLI", "todo"),
                    (2, "Chuẩn bị mẫu", "done"),
                ],
            )
            con.execute(
                "INSERT INTO task_event(event_key, task_id, kind) "
                "VALUES (?, ?, ?)",
                ("seed-event", 2, "completed"),
            )


def snapshot(path: Path):
    # Mỗi lần gọi mở kết nối mới, không đọc trên kết nối đang ghi.
    with owned_connection(path) as con:
        tasks = tuple(con.execute(
            "SELECT id, title, status FROM task ORDER BY id"
        ))
        events = tuple(con.execute(
            "SELECT event_key, task_id, kind "
            "FROM task_event ORDER BY event_key"
        ))
        return tasks, events


def finish_task(
    path: Path,
    task_id: int,
    event_key: str,
    *,
    staged_states: list[str] | None = None,
) -> None:
    with owned_connection(path) as con:
        with con:
            changed = con.execute(
                "UPDATE task SET status = ? "
                "WHERE id = ? AND status = ?",
                ("done", task_id, "todo"),
            ).rowcount
            if changed != 1:
                raise TaskNotReady("Công việc không tồn tại hoặc không còn todo")

            # Bằng chứng học tập: UPDATE đã có tác dụng trong giao dịch.
            row = con.execute(
                "SELECT status FROM task WHERE id = ?", (task_id,)
            ).fetchone()
            if row != ("done",):
                raise RuntimeError("Trạng thái trung gian không như dự kiến")
            if staged_states is not None:
                staged_states.append(row[0])

            # Mã bị trùng sẽ gây IntegrityError ngay tại bước thứ hai.
            con.execute(
                "INSERT INTO task_event(event_key, task_id, kind) "
                "VALUES (?, ?, ?)",
                (event_key, task_id, "completed"),
            )
        # Chỉ tới đây sau khi khối giao dịch kết thúc thành công.


def require(condition: bool, message: str) -> None:
    # Không phụ thuộc cơ chế tắt assert của python -O.
    if not condition:
        raise AssertionError(message)


def run_case(case: str) -> None:
    with TemporaryDirectory(prefix="sqlite-task-demo-") as folder:
        path = Path(folder) / "fixture.sqlite3"
        create_fixture(path)
        before = snapshot(path)
        expected_before = (
            ((1, "Viết CLI", "todo"), (2, "Chuẩn bị mẫu", "done")),
            (("seed-event", 2, "completed"),),
        )
        require(before == expected_before, "Fixture không đúng dữ liệu đề bài")
        staged = []

        if case == "success":
            finish_task(path, 1, "finish-1", staged_states=staged)
            after = snapshot(path)
            expected_after = (
                ((1, "Viết CLI", "done"), (2, "Chuẩn bị mẫu", "done")),
                (
                    ("finish-1", 1, "completed"),
                    ("seed-event", 2, "completed"),
                ),
            )
            require(staged == ["done"], "UPDATE chưa được chứng kiến")
            require(after == expected_after, "Hai thay đổi chưa cùng được lưu")
            print(f"success | staged={staged!r} | committed=True")
            return

        if case != "rollback":
            raise ValueError("Ca kiểm tra không được hỗ trợ")

        try:
            finish_task(path, 1, "seed-event", staged_states=staged)
        except sqlite3.IntegrityError as exc:
            error_name = exc.sqlite_errorname
            require(
                error_name == "SQLITE_CONSTRAINT_UNIQUE",
                f"Sai loại lỗi dự kiến: {error_name}",
            )
        else:
            raise AssertionError("Phải có lỗi trùng mã sự kiện ở bước INSERT")

        after = snapshot(path)
        require(staged == ["done"], "Lỗi xảy ra trước khi UPDATE thành công")
        require(after == before, "Rollback không khôi phục đầy đủ hai bảng")
        print(f"rollback | error={error_name} | staged={staged!r}")
        print(f"rollback | before={before!r}")
        print(f"rollback | after={after!r}")
        print("rollback | unchanged=True")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Đối chiếu giao dịch trên fixture SQLite tự tạo"
    )
    parser.add_argument(
        "--case", choices=("success", "rollback", "all"), default="all"
    )
    args = parser.parse_args()
    if sys.version_info < (3, 12):
        parser.error("Ví dụ yêu cầu Python 3.12 trở lên")

    cases = ("success", "rollback") if args.case == "all" else (args.case,)
    for case in cases:
        run_case(case)
    print(f"PASS: {len(cases)} case(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

### Đọc mã theo hai vòng đời khác nhau

`owned_connection()` chỉ chịu trách nhiệm thiết lập và giải phóng kết nối. Khối `with con:` bên trong `finish_task()` mới là ranh giới chấp nhận hoặc hủy toàn bộ nghiệp vụ. Sự tách biệt này làm rõ ai có quyền quyết định lưu kết quả.

Trong `create_fixture()`, khối giao dịch tạo bảng và thêm dữ liệu nền kết thúc trước khi bắt đầu đo `before`. Do đó, rollback ở ca thử không hủy chính dữ liệu nền dùng để kiểm chứng.

Trong `snapshot()`, hai truy vấn đọc dùng cùng một kết nối và một giao dịch đọc. Hàm không có câu ghi. Khi đóng kết nối, không có thay đổi nghiệp vụ nào cần được lưu. Thứ tự `ORDER BY` giúp so sánh các hàng theo một trình tự xác định, thay vì phụ thuộc thứ tự trả về tình cờ.

`staged_states` là dụng cụ quan sát nhỏ, không phải bảng nhật ký nghiệp vụ. Nó chỉ ghi vào một danh sách Python rằng kết nối thực hiện đã đọc thấy `done` sau `UPDATE`. Danh sách này cố ý còn tồn tại sau khi hàm ném lỗi. Điều đó cho phép phân biệt “chưa ghi được bước đầu” với “đã ghi tạm bước đầu rồi được hoàn tác”.

Mọi giá trị của nghiệp vụ, kể cả trạng thái và mã sự kiện, đi trong bộ tham số của `execute()`. Tên bảng, tên cột và cấu trúc câu SQL là phần cố định của chương trình; không ghép dữ liệu thành câu lệnh. Tuple một phần tử `(task_id,)` cần dấu phẩy để thực sự là tuple.

## 5. Thu thập bằng chứng rollback, không chỉ thu thập ngoại lệ

### Cách gọi trong môi trường học tập

Nếu lệnh `python` của bạn trỏ đến Python đáp ứng yêu cầu, dùng:

```bash
python transaction_demo.py --case success
python transaction_demo.py --case rollback
python transaction_demo.py --case all
```

Không cần chương trình dòng lệnh `sqlite3` riêng, máy chủ cơ sở dữ liệu hoặc gói cài từ mạng. Ca `all` chạy hai lần tạo fixture độc lập. Ca thành công không được chạy trước rồi để lại công việc 1 đã `done` cho ca rollback, vì như vậy ca rollback sẽ thất bại ngay tại bước kiểm tra trạng thái, không còn kiểm tra điều ta muốn.

### Dạng kết quả dự kiến

Với `--case all`, phần kết quả chính có dạng sau:

```text
success | staged=['done'] | committed=True
rollback | error=SQLITE_CONSTRAINT_UNIQUE | staged=['done']
rollback | before=(((1, 'Viết CLI', 'todo'), (2, 'Chuẩn bị mẫu', 'done')), (('seed-event', 2, 'completed'),))
rollback | after=(((1, 'Viết CLI', 'todo'), (2, 'Chuẩn bị mẫu', 'done')), (('seed-event', 2, 'completed'),))
rollback | unchanged=True
PASS: 2 case(s)
```

Ở đây `PASS` có nghĩa là chương trình đối chiếu đã thấy đúng kết quả mong đợi của từng ca. **Ca rollback có ngoại lệ dự kiến vẫn là ca kiểm chứng đạt.** Nếu không có ngoại lệ, sai loại ngoại lệ hoặc dữ liệu sau không bằng dữ liệu trước, chương trình phải dừng bằng lỗi thay vì in `PASS`.

### Chuỗi lập luận của ca thất bại

1. `expected_before` xác nhận công việc 1 thật sự bắt đầu ở `todo`, công việc 2 và sự kiện nền đều tồn tại.
2. Danh sách `staged=['done']` xác nhận bước cập nhật đã đi qua kiểm tra và đọc lại trạng thái trung gian thành công.
3. Lỗi đúng loại `SQLITE_CONSTRAINT_UNIQUE` xác nhận bước chèn gặp ràng buộc trùng mã đã bố trí. Không coi mọi `sqlite3.Error` là cùng một kết quả thử nghiệm.
4. Ngoại lệ thoát khỏi `with con:`. Lớp đối chiếu chỉ bắt nó sau khi hàm nghiệp vụ đã thoát và kết nối đã được đóng.
5. `snapshot()` mở kết nối mới để lấy trạng thái sau. Cả hai bảng được so sánh đầy đủ với `before`, gồm cả dữ liệu không phải mục tiêu của lệnh.
6. Kết quả cho thấy công việc 1 trở về `todo`, không có sự kiện mới và dữ liệu nền không bị mất.

Nếu chỉ kiểm tra `COUNT(*)` của `task_event`, ta có thể bỏ sót trường hợp sửa nhầm nội dung một hàng mà số lượng hàng vẫn bằng nhau. Nếu chỉ đọc `task`, ta có thể bỏ sót một sự kiện thừa. Nếu chỉ đọc trước khi rời khối giao dịch, ta mới biết trạng thái đang nhìn thấy trên kết nối đó, chưa đủ kết luận về kết quả sau cùng.

So sánh ở đây là **nội dung các cột nghiệp vụ đã chọn**, không phải yêu cầu tệp SQLite giữ nguyên từng byte, kích thước hay thời gian sửa tệp. Không lấy thông tin tệp làm tiêu chí thay thế truy vấn dữ liệu.

### Bằng chứng thành công cũng cần thiết

Một hàm không bao giờ commit có thể làm ca “sau lỗi không đổi” trông như đúng. Vì vậy ca thành công phải đi cùng: dùng mã mới, kiểm tra công việc 1 đã `done`, có đúng sự kiện mới và sự kiện nền vẫn giữ nguyên qua kết nối đọc mới.

Hai ca bổ sung cho nhau:

- Ca thành công chứng minh chương trình có thể lưu trọn vẹn một lần thực hiện hợp lệ.
- Ca lỗi chứng minh lần thực hiện có lỗi không để lại nửa kết quả.

Chúng không thay thế phép thử mất điện, hỏng ổ đĩa hoặc cạnh tranh của nhiều tiến trình. Bài này kiểm chứng lỗi ràng buộc có kiểm soát trên fixture tuần tự.

## 6. Đưa ranh giới này vào thiết kế CLI

Khi tách một CLI thành các lớp, nên để luồng gọi dễ nhìn như sau:

```text
Phân tích tham số
    → gọi nghiệp vụ một lần
        → thực hiện toàn bộ thay đổi trong giao dịch
    → nếu hàm trả về: xuất thông báo thành công
    → nếu hàm ném lỗi: diễn giải lỗi và trả mã thoát phù hợp
```

Trong bản minh họa, `run_case()` là người kiểm tra: nó biết trước ca nào phải thất bại và coi đúng lỗi dự kiến là một phép thử đạt. Trong CLI dành cho công việc hằng ngày, lỗi hoàn tất một công việc phải được báo là lệnh thất bại, không dùng cùng ý nghĩa mã thoát với bộ thử này.

Một quy ước của ứng dụng có thể là:

| Tình huống của lệnh nghiệp vụ | Hành vi CLI đề xuất |
|---|---|
| Toàn bộ giao dịch thành công | In kết quả sau khi hàm trả về, mã thoát `0` |
| Công việc không có hoặc không còn `todo` | Thông báo không thể hoàn tất, mã thoát khác `0` |
| Mã sự kiện trùng | Thông báo lệnh không được lưu, mã thoát khác `0` |
| Lỗi khác chưa dự kiến | Không in thành công; trả lỗi để chẩn đoán |

Các con số mã lỗi cụ thể là hợp đồng do ứng dụng chọn và tài liệu hóa. Không cần biến mọi lỗi thành một thông báo chung đến mức không thể phân biệt nhập sai, xung đột dữ liệu và lỗi lập trình.

### Kiểm tra số dòng là một phần của nghiệp vụ

Câu `UPDATE task SET status = ? WHERE id = ? AND status = ?` có thể thực hiện hợp lệ nhưng không khớp dòng nào. Trong lệnh này, điều đó có nghĩa là không có đúng công việc cần chuyển trạng thái. Vì vậy phải nâng thành lỗi nghiệp vụ trước khi thêm sự kiện.

Điều kiện trạng thái nằm ngay trong câu cập nhật, thay vì chỉ đọc `todo` từ trước ở lớp CLI rồi tin rằng dữ liệu vẫn như vậy. Cách viết này thể hiện điều kiện của chuyển trạng thái tại chỗ ghi. Nó không phải cam kết rằng mọi vấn đề chạy đồng thời của ứng dụng đã được giải quyết; cạnh tranh ghi và chính sách thử lại cần phép thử riêng.

### Đừng bắt lỗi quá sớm

Một cấu trúc dễ gây sai là bắt `IntegrityError` ngay bên trong `with con:`, chỉ in thông báo rồi để khối kết thúc bình thường. Khi ấy lớp giao dịch không nhận được tín hiệu thất bại từ ngoại lệ. Trong thiết kế của bài, hãy để lỗi đi ra rồi bắt ở bên ngoài.

Tương tự, không đặt `commit()` trong `finally`. `finally` là nơi dọn tài nguyên, không phải nơi khẳng định một nghiệp vụ thất bại là thành công. Không tự cập nhật ngược `done` về `todo` như một cách thay rollback: cách sửa tay ấy có thể bỏ sót thay đổi khác hoặc gây thêm lỗi.

### Phần nào không nằm trong rollback?

Danh sách `staged_states` còn giữ `done` sau lỗi là một ví dụ có chủ đích: rollback của cơ sở dữ liệu không hoàn tác trạng thái bộ nhớ Python, nội dung đã in, tệp đã ghi hoặc yêu cầu mạng đã gửi. Vì vậy ví dụ không làm các tác vụ đó ở giữa hai câu ghi nghiệp vụ, ngoài việc thu bằng chứng trong bộ nhớ.

Nếu ứng dụng sau này cần gửi thông báo sau khi hoàn tất, đừng suy luận rằng bọc lệnh gửi trong `with con:` sẽ làm hai hệ thống có chung một giao dịch. Thiết kế phối hợp tác dụng bên ngoài là bài toán riêng; điều ta xác lập ở đây chỉ là tính nguyên khối của thay đổi trong cùng cơ sở dữ liệu.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Commit ngay sau `UPDATE`, sau đó mới chèn sự kiện | Bước đầu đã được lưu riêng; lỗi `INSERT` không thể rollback phần đã commit | Đặt cả hai câu ghi và kiểm tra `rowcount` trong cùng một `with con:`; không commit giữa chừng |
| Bắt `IntegrityError` bên trong khối giao dịch rồi chỉ in lỗi | Ngoại lệ bị nuốt, khối có thể thoát bình thường và commit trạng thái `done` dù thiếu sự kiện | Để ngoại lệ đi ra khỏi `with con:`, bắt ở lớp gọi sau khi khối giao dịch đã xử lý thất bại |
| Coi `rowcount == 0` là hoàn tất thành công | `UPDATE` hợp lệ về SQL nhưng không có công việc `todo` phù hợp; ghi sự kiện tiếp sẽ vi phạm hợp đồng nghiệp vụ | Kiểm tra `changed != 1` và phát sinh `TaskNotReady` trước bước chèn |
| Dùng `with con:` rồi cho rằng kết nối đã đóng | Context manager của kết nối xử lý giao dịch, không quản lý đóng tài nguyên; nhiều lần gọi có thể giữ tài nguyên ngoài ý muốn | Giữ lớp `owned_connection()` với `close()` trong `finally`, tách biệt với khối giao dịch bên trong |
| Chỉ thấy `IntegrityError`, `COUNT(*)` không đổi hoặc `in_transaction` còn bật rồi kết luận rollback đúng/sai | Những tín hiệu đó không đối chiếu nội dung hai bảng; với `autocommit=False` có giao dịch mới sau rollback | Kiểm tra đúng `SQLITE_CONSTRAINT_UNIQUE`, bằng chứng cập nhật tạm và snapshot đầy đủ có `ORDER BY` từ kết nối mới |
| Dùng lại fixture sau ca thành công để thử trùng mã cho công việc 1 | Công việc đã `done`, nên lần sau dừng ở `TaskNotReady` trước `INSERT`; ca thử không còn đo lỗi cần kiểm chứng | Mỗi ca chuẩn dùng fixture mới; chỉ bài thử tiếp tục sau lỗi mới chủ đích dùng chung một fixture chưa có lần thành công |

## Bài thực hành

Chỉ phân tích mã và dữ liệu mẫu do bài cung cấp; các kết quả cần nộp là **dự đoán tĩnh**, không phải nhật ký đã thực thi. Không dùng cơ sở dữ liệu thật, không hướng chương trình sang tệp đang được ứng dụng khác sử dụng. Bốn bài độc lập; mỗi bài xuất phát từ fixture ban đầu ở mục 1, trừ chuỗi hai lần gọi được nêu rõ trong bài 4.

### Bài 1 (A): Viết lại ranh giới bằng lời

Cho công việc 1 đang `todo`, công việc 2 đang `done` và chỉ có `seed-event` của công việc 2. Xét lời gọi cho công việc 1 với mã mới `finish-1`, rồi xét riêng lời gọi với mã trùng `seed-event`. Không nhìn lại phần giải thích, mô tả câu nào làm thay đổi đầu tiên, câu nào có thể thất bại, nơi nào quyết định rollback, lớp nào bắt lỗi và vì sao phải đọc sau bằng kết nối mới.

**Đầu ra:** Hai dòng tổng hợp theo cột `mã sự kiện | trạng thái tạm | kết thúc giao dịch | trạng thái công việc 1 sau cùng | tập mã sự kiện sau cùng`, kèm một đoạn chỉ rõ đường đi của ngoại lệ.

### Bài 2 (B): Thêm ca công việc không tồn tại

Thiết kế một ca riêng gọi `finish_task()` với `task_id=99`, mã chưa dùng `finish-99` và một danh sách `staged_states` rỗng. Dự đoán:

- Loại ngoại lệ cần bắt: `TaskNotReady` hay `IntegrityError`.
- Nội dung `staged_states` sau lời gọi.
- Quan hệ giữa snapshot trước và sau ở cả hai bảng.
- Có được in thông báo nghiệp vụ thành công hay không.

**Đầu ra:** Bảng bốn kết luận trên, mỗi kết luận có lý do gắn với một bước trong hàm. Ca này cần thiết nhưng không thay thế ca trùng mã: hãy nêu vì sao nó chưa chứng minh khả năng hoàn tác thay đổi đã diễn ra.

### Bài 3 (C): Thêm ca công việc đã hoàn tất

Trong fixture riêng ban đầu, thử hoàn tất công việc 2 với mã mới `finish-2`. Không sửa điều kiện `status = 'todo'` chỉ để ép ca này thành công.

**Đầu ra:** Ghi số dòng cập nhật dự kiến, loại lỗi, việc có chạm tới `INSERT` hay không và snapshot sau cùng. Giải thích vì sao sự kiện cũ của công việc 2 không phải lý do lỗi ở ca này, dù công việc có tồn tại.

### Bài 4 (D): Chứng minh một lần thành công tiếp sau một lần thất bại

Trong **một fixture riêng cho bài 4**, trước tiên xét lời gọi cho công việc 1 với mã trùng `seed-event`, xác nhận rollback theo mã, sau đó xét lời gọi cho công việc 1 bằng mã mới `finish-after-rollback`. Mỗi lần gọi dùng một danh sách `staged_states` riêng, ban đầu rỗng.

**Đầu ra:** Bảng ba mốc `ban đầu`, `sau lần trùng mã`, `sau lần mã mới`, ghi trạng thái của cả hai công việc và toàn bộ sự kiện tại mỗi mốc; thêm kết quả dự kiến của từng danh sách `staged_states`. Yêu cầu lần sau lưu được hai thay đổi và sự kiện nền vẫn tồn tại. Nêu khác biệt giữa chuỗi này với hai ca độc lập của `--case all`.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

1. **Bài A:** Với `finish-1`: trạng thái tạm là `done`, khối thoát bình thường và commit, công việc 1 sau cùng là `done`, tập mã là `{finish-1, seed-event}`. Với `seed-event`: trạng thái tạm cũng là `done`, nhưng `INSERT` phát sinh `IntegrityError` do `UNIQUE`, khối rollback, công việc 1 trở về `todo`, tập mã vẫn là `{seed-event}`. Phạm vi nguyên khối là cập nhật trạng thái cộng thêm sự kiện; ngoại lệ phải đi ra khỏi khối giao dịch trong `finish_task()`, rồi lớp gọi mới bắt và đọc bằng kết nối mới sau khi kết nối nghiệp vụ đã đóng.
2. **Bài B:** Không có hàng `todo` mang mã 99 nên `changed` bằng `0`, nhánh `changed != 1` phát sinh `TaskNotReady` trước khi ghi vào danh sách hoặc chèn sự kiện. `staged_states == []`, snapshot sau bằng snapshot trước và không được báo nghiệp vụ thành công. Vì không có thay đổi đầu tiên thành công, ca này chỉ chứng minh từ chối đúng đầu vào, không chứng minh việc hoàn tác một thay đổi đã có.
3. **Bài C:** Công việc 2 có tồn tại nhưng đang `done`, không khớp điều kiện cập nhật nên `rowcount == 0`, phát sinh `TaskNotReady` và chưa tới `INSERT`. Snapshot vẫn gồm `(1, 'Viết CLI', 'todo')`, `(2, 'Chuẩn bị mẫu', 'done')` cùng `('seed-event', 2, 'completed')`. Mã mới `finish-2` không trùng mã nền; lỗi xuất phát từ điều kiện chuyển trạng thái chứ không từ sự kiện cũ.
4. **Bài D:** Dữ liệu dự kiến theo ba mốc ở bảng dưới. Lần đầu có `staged_states == ['done']` rồi lỗi `SQLITE_CONSTRAINT_UNIQUE`; rollback giữ công việc 1 ở `todo`, nên lần gọi sau với mã mới vẫn đáp ứng điều kiện. Lần sau có danh sách riêng `['done']` và commit thành công. `--case all` dựng lại fixture cho từng ca, còn bài này chứng minh về mặt luồng mã rằng có thể tiếp tục trên cùng fixture sau một lỗi đã rollback, với mỗi lần gọi vẫn sở hữu kết nối riêng.

| Mốc | Công việc 1 | Công việc 2 | Toàn bộ sự kiện |
|---|---|---|---|
| Ban đầu | `(1, 'Viết CLI', 'todo')` | `(2, 'Chuẩn bị mẫu', 'done')` | `('seed-event', 2, 'completed')` |
| Sau lần trùng mã | `(1, 'Viết CLI', 'todo')` | `(2, 'Chuẩn bị mẫu', 'done')` | `('seed-event', 2, 'completed')` |
| Sau lần mã mới | `(1, 'Viết CLI', 'done')` | `(2, 'Chuẩn bị mẫu', 'done')` | `('finish-after-rollback', 1, 'completed')` và `('seed-event', 2, 'completed')` |

</details>

## Câu hỏi tự kiểm tra

1. Với cơ chế mặc định `ABORT`, một lỗi `UNIQUE` ở `INSERT` có tự động hủy câu `UPDATE` trước đó trong cùng giao dịch không? Vì sao?
2. `with con:` và `owned_connection()` phân chia trách nhiệm gì? Chỉ dùng khối đầu có bảo đảm đóng kết nối không?
3. Khi đặt `autocommit=False`, vì sao `in_transaction` vẫn có thể đúng ngay sau rollback mà không chứng tỏ rollback thất bại?
4. Sau lỗi, `staged_states` vẫn chứa `done`. Điều đó có mâu thuẫn với snapshot cho thấy công việc là `todo` không?
5. Vì sao số hàng của bảng sự kiện không đổi chưa đủ để kết luận dữ liệu nghiệp vụ được giữ nguyên?
6. Trong `execute()` với một dấu `?`, vì sao truyền `(task_id,)` thay vì `(task_id)` và giữ dữ liệu tách khỏi chuỗi SQL cố định?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. **Không.** `ABORT` hủy câu lệnh lỗi nhưng giữ những thay đổi của các câu trước trong giao dịch còn mở. Trong ví dụ, ngoại lệ thoát khỏi `with con:` mới khiến context manager rollback cả nghiệp vụ, thay vì chỉ từ chối sự kiện trùng. Xem [SQLite: ABORT](https://www.sqlite.org/lang_conflict.html).
2. **Giao dịch và tài nguyên là hai trách nhiệm khác nhau.** `with con:` commit hoặc rollback; `owned_connection()` cấu hình rồi đóng kết nối trong `finally`. Chỉ khối đầu không bảo đảm đóng kết nối, như [tài liệu context manager của `sqlite3`](https://docs.python.org/3.13/library/sqlite3.html#how-to-use-the-connection-context-manager) lưu ý.
3. **Một giao dịch mới được mở sau rollback.** Với `autocommit=False`, cờ đó không mô tả nội dung của lần thực hiện vừa bị hủy; phải so sánh snapshot mới với kỳ vọng. Xem [Python: điều khiển qua `autocommit`](https://docs.python.org/3.13/library/sqlite3.html#transaction-control-via-the-autocommit-attribute).
4. **Không mâu thuẫn.** Danh sách là trạng thái bộ nhớ Python dùng làm bằng chứng đã đi qua bước cập nhật; rollback chỉ hoàn tác dữ liệu trong giao dịch cơ sở dữ liệu. Vì vậy cũng không được kỳ vọng rollback thu hồi nội dung đã in hoặc tác dụng ngoài cơ sở dữ liệu.
5. **Số lượng không phản ánh toàn bộ nội dung.** Một hàng bị thay giá trị vẫn có thể giữ nguyên tổng số hàng. So sánh tất cả cột nghiệp vụ đã chọn ở cả hai bảng, có thứ tự xác định, mới phù hợp hợp đồng của ca này.
6. **Dấu phẩy tạo tuple một phần tử.** `(task_id)` chỉ là biểu thức chứa giá trị, không phải tuple cung cấp tham số. Dùng placeholders và bộ tham số đúng số lượng giúp các giá trị như mã công việc được xử lý là dữ liệu, còn cấu trúc câu SQL được giữ cố định.

</details>

## Checklist nghiệm thu

- [ ] Mã nêu yêu cầu Python từ 3.12 và đặt `autocommit=False` trước phần nghiệp vụ thay vì dựa vào mặc định.
- [ ] Mỗi fixture chuẩn là tệp mới trong thư mục tạm tự tạo, không nhận đường dẫn cơ sở dữ liệu thật từ bên ngoài.
- [ ] Khóa ngoại được bật và đọc lại khi kết nối còn ở bước cấu hình, trước giao dịch nghiệp vụ.
- [ ] Dữ liệu nền đã commit trước snapshot `before`, và `before` khớp đủ ba hàng mẫu của hai bảng.
- [ ] Cùng một `with con:` bao phủ `UPDATE`, kiểm tra `rowcount == 1` và `INSERT`; không có commit chen giữa.
- [ ] Giá trị nghiệp vụ đều đi qua dấu `?` và tham số đúng số lượng, không ghép thành câu SQL.
- [ ] Ngoại lệ được bắt ngoài khối giao dịch; lớp sở hữu kết nối luôn gọi `close()` trong `finally`.
- [ ] Ca mã mới có kỳ vọng lưu cả trạng thái `done` lẫn sự kiện mới, giữ nguyên công việc 2 và sự kiện nền.
- [ ] Ca trùng mã có ba bằng chứng dự kiến: cập nhật tạm `done`, đúng lỗi `SQLITE_CONSTRAINT_UNIQUE`, và snapshot mới của cả hai bảng bằng `before`.
- [ ] Ca công việc không tồn tại/đã `done` dừng ở `TaskNotReady`; kết quả tĩnh không bị trình bày như nhật ký đã chạy hoặc như phép thử mất điện/chạy đồng thời.

Dấu hiệu đã nắm bài không phải là nhớ tên `commit()` và `rollback()`, mà là chỉ ra được **đơn vị nghiệp vụ**, **đường lan truyền lỗi** và **bằng chứng dữ liệu**. Một ngoại lệ chỉ cho biết đã xảy ra vấn đề; snapshot đúng thời điểm mới trả lời được điều gì thực sự được giữ lại.

## Tài liệu tham khảo

- [Python `sqlite3`: điều khiển giao dịch qua `autocommit`](https://docs.python.org/3.13/library/sqlite3.html#transaction-control-via-the-autocommit-attribute): Tra cứu chế độ giao dịch được chọn rõ ràng và việc mở giao dịch mới sau commit hoặc rollback.
- [Python `sqlite3`: context manager của kết nối](https://docs.python.org/3.13/library/sqlite3.html#how-to-use-the-connection-context-manager): Tra cứu điều kiện commit/rollback khi thoát `with con:` và trách nhiệm đóng kết nối riêng.
- [Python `sqlite3`: truyền giá trị qua placeholders](https://docs.python.org/3.13/library/sqlite3.html#how-to-use-placeholders-to-bind-values-in-sql-queries): Tra cứu cách liên kết giá trị qua dấu `?` và yêu cầu đối với bộ tham số.
- [SQLite: giao dịch](https://www.sqlite.org/lang_transaction.html): Tra cứu ranh giới giao dịch, giao dịch đọc/ghi và giới hạn một giao dịch ghi đồng thời.
- [SQLite: xử lý xung đột ràng buộc](https://www.sqlite.org/lang_conflict.html): Tra cứu vì sao `ABORT` ở câu lệnh lỗi không đồng nghĩa rollback các câu trước trong giao dịch.
- [SQLite: bật khóa ngoại trên kết nối](https://www.sqlite.org/foreignkeys.html#fk_enable): Tra cứu yêu cầu bật theo kết nối và giới hạn thay đổi cờ khi đang ở trong giao dịch.
