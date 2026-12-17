# Sử dụng SQLite cho ứng dụng phù hợp và nhận diện giới hạn vận hành

> **Trọng tâm bài học:** Chọn SQLite theo mô hình triển khai, tần suất ghi và yêu cầu phục hồi, không chỉ theo số người dùng hay kích thước tệp. **Nguyên tắc cốt lõi:** Mỗi cơ sở dữ liệu chỉ có một writer tại một thời điểm; hãy dùng giao dịch ngắn, kết nối có vòng đời rõ ràng và bản sao lưu đã thử phục hồi.

## Mục tiêu học tập

- Phân biệt trường hợp SQLite phù hợp với trường hợp nên dùng cơ sở dữ liệu máy chủ dựa trên vị trí các tiến trình và nhu cầu ghi.
- Thiết kế kết nối có đường dẫn xác định, cấu hình ràng buộc và cơ chế đóng kết nối khi có lỗi.
- Áp dụng SQL tham số hóa, giao dịch tường minh và ràng buộc dữ liệu vào kho tác vụ cục bộ.
- Kiểm chứng rollback, tranh chấp giữa hai writer và giới hạn của WAL bằng dữ liệu giả trên máy cục bộ.
- Xây dựng quy trình sao lưu, kiểm tra phục hồi và tiêu chí đánh giá lại kiến trúc khi tải hoặc cách triển khai thay đổi.

SQLite là lựa chọn thực dụng cho nhiều ứng dụng Python: công cụ dòng lệnh, ứng dụng máy tính cá nhân, bộ thu thập dữ liệu chạy trên một máy và một số dịch vụ web có mức ghi vừa phải. Không phải cài một máy chủ cơ sở dữ liệu riêng giúp việc phát triển và phát hành đơn giản hơn. Đổi lại, ứng dụng phải tự tổ chức đường dẫn lưu trữ, vòng đời kết nối, giao dịch, sao lưu và cách xử lý tranh chấp ghi.

Bài học này thuộc chủ đề **Kết nối cơ sở dữ liệu** trong phát triển ứng dụng Python. Mục tiêu là dùng thư viện chuẩn `sqlite3` để xây dựng một lớp lưu trữ nhỏ, đồng thời biết khi nào mô hình đó không còn phù hợp với cách triển khai ứng dụng.

## 1. Hiểu đúng mô hình SQLite trước khi chọn

SQLite là bộ máy cơ sở dữ liệu chạy ngay trong tiến trình ứng dụng. Python gọi thư viện SQLite để đọc và ghi tệp, thay vì gửi truy vấn qua mạng tới một dịch vụ như PostgreSQL.

```mermaid
flowchart TD
    A["CLI, web worker hoặc tác vụ nền"] --> B["Mở kết nối riêng tới đường dẫn cục bộ"]
    B --> C["Bật ràng buộc và kiểm tra đầu vào"]
    C --> D{"Đọc hay ghi?"}
    D -->|Đọc| E["Truy vấn ảnh chụp nhất quán"]
    D -->|Ghi| F["BEGIN IMMEDIATE và chờ quyền ghi hữu hạn"]
    F --> G{"Lấy được quyền ghi?"}
    G -->|Có| H["Ghi ngắn rồi COMMIT hoặc ROLLBACK"]
    G -->|Không| I["Báo lỗi bận và quyết định thử lại có giới hạn"]
    E --> J["Đóng kết nối"]
    H --> J
    I --> J
```

Các kết nối khác nhau trên cùng máy có thể mở cùng cơ sở dữ liệu. Khóa tệp và cơ chế giao dịch giúp điều phối truy cập. Tuy nhiên, việc mở thêm nhiều kết nối không tạo ra nhiều luồng ghi đồng thời vào cùng một cơ sở dữ liệu.

Ba đặc điểm cần nhớ:

1. **Không có máy chủ cơ sở dữ liệu riêng**, nhưng vẫn có trách nhiệm vận hành. Ứng dụng phải có quyền ghi đúng thư mục, đủ dung lượng đĩa và cơ chế sao lưu.
2. **Có giao dịch và ràng buộc dữ liệu**, không phải một tệp văn bản ghi nối tiếp. Nhiều câu lệnh có thể cùng thành công hoặc cùng được hoàn tác.
3. **Mỗi cơ sở dữ liệu chỉ có một writer tại một thời điểm.** Nhiều tiến trình có thể lần lượt ghi; chúng không thể đồng thời giữ quyền ghi như thể mỗi tiến trình có một máy chủ riêng.

Ở chế độ nhật ký WAL, SQLite còn có thể tạo các tệp bên cạnh tệp chính, thường mang đuôi `-wal` và `-shm`. Vì vậy, “SQLite lưu trong một tệp” không có nghĩa là lúc ứng dụng đang chạy chỉ cần quan tâm đúng một tệp đó.

### Khi nào phù hợp?

| Nhu cầu | Đánh giá | Điều phải kiểm soát |
|---|---|---|
| CLI lưu lịch sử chạy, danh sách tác vụ hoặc dữ liệu người dùng trên một máy | Thường phù hợp | Đường dẫn bền vững, quyền truy cập, sao lưu |
| Ứng dụng desktop, mỗi người có dữ liệu riêng | Thường phù hợp | Nâng cấp lược đồ, vị trí tệp, phục hồi dữ liệu |
| Dịch vụ web chạy một máy, đọc nhiều, ghi ngắn và không quá dồn dập | Có thể phù hợp | Đo độ trễ, tranh chấp ghi và thời gian giao dịch thực tế |
| Tác vụ nền nhập dữ liệu theo lô trên cùng máy | Có thể phù hợp | Chia lô, tránh giữ khóa quá lâu làm chậm yêu cầu web |
| Nhiều bản sao ứng dụng trên nhiều máy cùng sửa một tập dữ liệu | Thường nên chọn cơ sở dữ liệu máy chủ | Kết nối qua mạng, phối hợp ghi và tính sẵn sàng |
| Yêu cầu ghi đồng thời cao, phân quyền người dùng DB chi tiết hoặc failover tự động | Không phải thế mạnh của SQLite thông thường | Kiến trúc cơ sở dữ liệu và công cụ vận hành tương ứng |

Không có một số lượng người dùng hay một mức dung lượng duy nhất quyết định SQLite có phù hợp hay không. Một ứng dụng nhiều người đọc có thể dễ phục vụ hơn ứng dụng ít người nhưng mỗi lần nhập dữ liệu lại giữ giao dịch ghi rất lâu. Hãy xét **tần suất ghi, độ dài giao dịch, cách triển khai và yêu cầu phục hồi**, không chỉ kích thước tệp.

## 2. Thiết lập kết nối có chủ đích

### Đường dẫn là một phần cấu hình phát hành

Lệnh dưới đây thuận tiện khi thử nghiệm nhưng dễ tạo lỗi vận hành:

```python
sqlite3.connect("app.db")
```

Đây là đường dẫn tương đối theo thư mục làm việc hiện tại. Chạy CLI từ thư mục khác, đổi lệnh khởi động hoặc thay cấu hình container có thể khiến ứng dụng mở một cơ sở dữ liệu khác. Nếu tệp không tồn tại, kết nối thông thường có thể tạo tệp mới, khiến lỗi cấu hình biểu hiện thành “không có bảng” hoặc “mất dữ liệu”.

Trong ứng dụng phát hành:

- Lấy đường dẫn từ cấu hình và chuẩn hóa thành đường dẫn tuyệt đối.
- Đặt dữ liệu ngoài thư mục mã nguồn và ngoài lớp tệp tạm thời của container.
- Dùng nơi lưu trữ bền vững khi chạy container; kiểm tra dữ liệu còn nguyên sau khi khởi động lại.
- Tách thao tác **khởi tạo cơ sở dữ liệu** khỏi thao tác **mở cơ sở dữ liệu đã có**.
- Khi tệp bắt buộc phải tồn tại, có thể mở bằng SQLite URI với `mode=rw` để lỗi xuất hiện ngay thay vì tạo nhầm cơ sở dữ liệu rỗng.

Tài khoản chạy ứng dụng không chỉ cần quyền ghi tệp `.db`; SQLite có thể cần tạo tệp nhật ký trong thư mục chứa nó. Không khắc phục lỗi quyền bằng cách mở quyền ghi cho mọi người. Chọn thư mục riêng, cấp quyền tối thiểu cho tài khoản dịch vụ và bảo vệ cả bản sao lưu.

### Cấu hình nào áp dụng ở đâu?

| Thiết lập | Phạm vi và ý nghĩa |
|---|---|
| `timeout` khi `connect()` | Thời gian chờ khóa của kết nối trước khi báo lỗi; không làm mất giới hạn một writer |
| `PRAGMA foreign_keys = ON` | Bật thực thi khóa ngoại cho kết nối; phải cấu hình từng kết nối, trước giao dịch |
| `row_factory = sqlite3.Row` | Cho phép lấy cột bằng tên thay vì chỉ bằng chỉ số |
| `PRAGMA journal_mode = WAL` | Chuyển cơ sở dữ liệu sang chế độ WAL; nên thực hiện khi khởi tạo hoặc bảo trì có kiểm soát và kiểm tra giá trị trả về |

Đừng đổi chế độ nhật ký trong mỗi request. Cũng đừng mặc định mọi kết nối do framework, script migration hay tác vụ nền tạo ra đều đã bật khóa ngoại chỉ vì một kết nối trước đó đã bật.

## 3. Ví dụ hoàn chỉnh: kho tác vụ cục bộ cho một CLI

Ví dụ dùng dữ liệu giả trong thư mục tạm. Khi chương trình kết thúc, thư mục và cơ sở dữ liệu thử nghiệm được dọn đi. Trong ứng dụng thật, thay đường dẫn này bằng vị trí lưu trữ bền vững đã cấu hình.

Mẫu dùng cách quản lý giao dịch tường minh: `isolation_level=None` tắt việc tự mở giao dịch của cơ chế điều khiển giao dịch kiểu cũ trong `sqlite3`; mã tự gửi `BEGIN`, `COMMIT` và `ROLLBACK`. Với Python có tham số `autocommit`, không trộn mẫu này với một cấu hình `autocommit=False` ở nơi khác. Cần thống nhất một cách quản lý giao dịch cho lớp truy cập dữ liệu.

```python
from contextlib import closing, contextmanager
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory


SCHEMA = (
    """
    CREATE TABLE tasks (
        id INTEGER PRIMARY KEY,
        title TEXT NOT NULL
            CHECK (length(trim(title)) BETWEEN 1 AND 200),
        done INTEGER NOT NULL DEFAULT 0 CHECK (done IN (0, 1)),
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    "CREATE INDEX idx_tasks_done_id ON tasks(done, id)",
)


def configure(db):
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    if db.execute("PRAGMA foreign_keys").fetchone()[0] != 1:
        raise RuntimeError("Kết nối chưa bật kiểm tra khóa ngoại")


@contextmanager
def write_transaction(db):
    # Giành quyền ghi từ đầu, thay vì đọc rồi mới nâng lên giao dịch ghi.
    db.execute("BEGIN IMMEDIATE")
    try:
        yield db
        db.execute("COMMIT")
    except BaseException:
        if db.in_transaction:
            db.execute("ROLLBACK")
        raise


def init_db(path):
    # Chỉ gọi cho một đường dẫn mới, trong bước khởi tạo có kiểm soát.
    with closing(sqlite3.connect(path, isolation_level=None)) as db:
        configure(db)
        mode = db.execute("PRAGMA journal_mode = WAL").fetchone()[0]
        if mode.lower() != "wal":
            raise RuntimeError("Không thiết lập được chế độ WAL")
        with write_transaction(db):
            for statement in SCHEMA:
                db.execute(statement)


def open_db(path):
    # mode=rw: yêu cầu tệp đã tồn tại, không âm thầm tạo DB rỗng.
    uri = Path(path).resolve().as_uri() + "?mode=rw"
    db = sqlite3.connect(uri, uri=True, timeout=2.0, isolation_level=None)
    try:
        configure(db)
        return db
    except BaseException:
        db.close()
        raise


def add_task(path, title):
    title = title.strip()
    if not 1 <= len(title) <= 200:
        raise ValueError("Tiêu đề phải có từ 1 đến 200 ký tự")
    with closing(open_db(path)) as db:
        with write_transaction(db):
            cursor = db.execute(
                "INSERT INTO tasks(title) VALUES (?)", (title,)
            )
            task_id = cursor.lastrowid
    return task_id


def complete_task(path, task_id):
    with closing(open_db(path)) as db:
        with write_transaction(db):
            cursor = db.execute(
                "UPDATE tasks SET done = 1 WHERE id = ? AND done = 0",
                (task_id,),
            )
            changed = cursor.rowcount == 1
    return changed


def list_pending(path, limit=20):
    if not 1 <= limit <= 100:
        raise ValueError("Giới hạn phải nằm trong khoảng 1 đến 100")
    with closing(open_db(path)) as db:
        rows = db.execute(
            """
            SELECT id, title, created_at
            FROM tasks
            WHERE done = 0
            ORDER BY id
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        path = Path(directory) / "tasks.db"
        init_db(path)
        task_id = add_task(path, "Kiểm tra bản đóng gói")
        add_task(path, "Đọc hướng dẫn phát hành")
        print([item["title"] for item in list_pending(path)])
        print(complete_task(path, task_id))
        print(complete_task(path, task_id))
        print([item["title"] for item in list_pending(path)])
```

Kết quả mong đợi:

```text
['Kiểm tra bản đóng gói', 'Đọc hướng dẫn phát hành']
True
False
['Đọc hướng dẫn phát hành']
```

### Vì sao tổ chức như vậy?

- **Ràng buộc trong cơ sở dữ liệu là tuyến bảo vệ chung.** Kiểm tra ở Python giúp đưa ra thông báo dễ hiểu; `NOT NULL` và `CHECK` vẫn bảo vệ dữ liệu khi một script khác ghi trực tiếp.
- **Tham số dữ liệu dùng dấu `?`.** Tiêu đề chứa dấu nháy vẫn được coi là dữ liệu. Không nội suy chuỗi, nối chuỗi hay dùng f-string để tạo giá trị SQL.
- **Cập nhật có điều kiện nằm trong một câu SQL.** Không cần đọc `done`, quyết định ở Python rồi mới ghi lại. `rowcount` cho biết có hàng thực sự được chuyển từ chưa xong sang đã xong hay không. `False` ở đây có thể là không có mã đó hoặc tác vụ đã hoàn tất, tùy hợp đồng API cần phân biệt tiếp.
- **Chỉ trả kết quả thành công sau `COMMIT`.** Nếu commit lỗi, hàm ném ngoại lệ thay vì báo đã lưu.
- **Kết nối luôn được đóng.** `contextlib.closing()` phục vụ việc đóng kết nối; khối `write_transaction()` phục vụ commit hoặc rollback. Hai trách nhiệm này không thay thế nhau.
- **`BEGIN IMMEDIATE` phù hợp với thao tác chắc chắn sẽ ghi.** Nó có thể phải chờ writer khác ngay từ đầu. Đừng áp dụng máy móc cho mọi truy vấn đọc vì sẽ chiếm quyền ghi không cần thiết.

Lưu ý rằng `with sqlite3.connect(...) as db:` tự nó không có nghĩa là kết nối được đóng khi rời khối `with`. Cũng không nên suy luận rằng vào khối đó là SQLite đã bắt đầu giao dịch. Hành vi giao dịch phụ thuộc cấu hình kết nối và câu lệnh được thực thi.

### Kiểu dữ liệu cần thỏa thuận rõ

SQLite có hệ thống kiểu linh hoạt; tên kiểu cột không luôn áp đặt cùng quy tắc như ở cơ sở dữ liệu máy chủ khác. Chẳng hạn, khai báo `VARCHAR(200)` không tự tạo giới hạn 200 ký tự. Ví dụ dùng `CHECK` để thể hiện giới hạn đó.

- Trạng thái đúng/sai có thể lưu bằng số nguyên `0`/`1`, kèm `CHECK`.
- Với số tiền cần tính chính xác, có thể lưu số nguyên theo đơn vị nhỏ nhất và ghi rõ đơn vị; không mặc định dùng số thực nhị phân.
- Thống nhất cách lưu thời gian và múi giờ. `CURRENT_TIMESTAMP` trong ví dụ là giá trị văn bản theo UTC, không phải một đối tượng `datetime` có múi giờ của Python.
- Nếu dùng tính năng phụ thuộc phiên bản SQLite, kiểm tra `sqlite3.sqlite_version` của môi trường chạy thực tế. Phiên bản Python và phiên bản thư viện SQLite đi kèm là hai thông tin khác nhau.

## 4. Giao dịch, WAL và giới hạn ghi đồng thời

### Giữ giao dịch ngắn, không giữ khóa qua việc chậm

Một giao dịch nên chứa những thay đổi phải cùng thành công. Ví dụ, tạo đơn hàng và trừ tồn kho có thể cần chung một giao dịch. Gọi API bên ngoài, gửi email, chờ người dùng xác nhận hoặc xử lý tệp lớn không nên nằm trong thời gian giữ khóa ghi.

```text
Nên:       kiểm tra đầu vào → chuẩn bị dữ liệu → BEGIN → ghi → COMMIT
Tránh:     BEGIN → gọi mạng → xử lý tệp dài → ghi → COMMIT
```

Nếu cần báo cho dịch vụ bên ngoài sau khi lưu, thiết kế cơ chế giao việc riêng, có thể kèm bản ghi công việc chờ xử lý trong cùng giao dịch. SQLite không biến việc commit dữ liệu và gửi email thành một thao tác nguyên tử. Một tác vụ nền cũng phải tránh giữ giao dịch trong suốt thời gian thực hiện công việc dài.

### WAL giải quyết điều gì và không giải quyết điều gì?

Trong chế độ WAL, thay đổi được ghi vào nhật ký trước khi được checkpoint về tệp cơ sở dữ liệu chính. Nhìn chung, reader và writer có thể hoạt động song song tốt hơn chế độ nhật ký rollback: reader đọc một ảnh chụp nhất quán trong khi writer ghi thay đổi mới.

Nhưng:

- Vẫn chỉ có một writer tại một thời điểm.
- WAL không đảm bảo sẽ không bao giờ gặp lỗi bận hoặc khóa.
- Reader giữ giao dịch lâu có thể cản trở việc hoàn tất checkpoint, khiến WAL tiếp tục lớn lên.
- WAL không phải một cơ chế sao lưu, sao chép đa máy hay tự động chuyển đổi dự phòng.
- Việc thay đổi cấu hình đồng bộ ghi xuống đĩa có thể thay đổi đánh đổi giữa hiệu năng và độ bền khi gặp sự cố. Không tắt các bảo đảm đó chỉ để làm bài đo tốc độ đẹp hơn.

Với WAL thông thường, các tiến trình truy cập cùng cơ sở dữ liệu cần ở cùng máy. Không đặt tệp lên thư mục mạng rồi cho nhiều máy mở như thể đó là cơ sở dữ liệu máy chủ. Khả năng khóa và đồng bộ của hệ thống tệp là điều kiện quan trọng; một đường dẫn chia sẻ truy cập được không chứng minh cấu hình đó an toàn.

### Xử lý `database is locked` đúng hướng

`timeout=2.0` trong ví dụ cho phép chờ khóa trong một khoảng hữu hạn. Nó không phải thời hạn tối đa cho mọi truy vấn, và không phải cam kết mỗi yêu cầu sẽ xong trong hai giây. Hết thời gian chờ khóa, ứng dụng có thể nhận `sqlite3.OperationalError`.

Khi gặp lỗi khóa, kiểm tra theo thứ tự:

1. Có giao dịch ghi nào đang giữ khóa qua một bước chậm không?
2. Có kết nối hoặc reader nào chưa kết thúc giao dịch không?
3. Có nhiều web worker, lịch chạy hoặc tác vụ nền đồng thời ghi không?
4. Tệp có đang đặt trên nơi lưu trữ không phù hợp, hoặc bị một công cụ bảo trì mở giữ không?
5. Với giao dịch đã rút ngắn, thời gian chờ và mức ghi thực tế có còn đáp ứng yêu cầu không?

Chỉ tăng timeout thường biến lỗi nhanh thành hàng đợi dài hơn. Chỉ thử lại khi đã nhận diện đúng nhóm lỗi bận/khóa và thao tác được thiết kế an toàn để thử lại. Đặt số lần thử và thời gian chờ có giới hạn; nếu cần, hoàn tác rồi thực hiện lại **toàn bộ giao dịch nghiệp vụ**, không chỉ câu lệnh cuối. Đừng tự động thử lại mọi `OperationalError`: mất quyền ghi, đầy đĩa hay sai câu SQL không được chữa bằng cách lặp lại.

Một giao dịch thất bại vì chờ khóa không đồng nghĩa dữ liệu đã bị hỏng. Cũng không được suy luận một yêu cầu nghiệp vụ có thể lặp tùy ý: nếu yêu cầu còn gửi thông báo hoặc gọi dịch vụ khác, cần thiết kế tính lặp an toàn cho toàn bộ luồng.

## 5. Đưa vào CLI, dịch vụ web và tác vụ nền

### CLI và tiến trình đơn

Với CLI ngắn, mở kết nối khi bắt đầu thao tác và đóng sau khi xong thường đủ đơn giản. Nếu lệnh nhập dữ liệu lớn, cân nhắc chia lô để không giữ quyền ghi quá lâu và không cần giữ toàn bộ dữ liệu trong bộ nhớ. Kích thước lô nên đo theo thời gian giao dịch, mức bộ nhớ và mức chấp nhận chờ của các tác vụ khác.

Nếu yêu cầu “hoặc nhập toàn bộ, hoặc không nhập gì”, việc chia thành nhiều lần commit sẽ thay đổi tính nguyên tử. Có thể cần một quy trình nhập riêng, bảng trung gian hoặc cửa sổ bảo trì thay vì tùy tiện chia nhỏ.

### Web worker WSGI hoặc ASGI

- Tạo kết nối ở vòng đời request hoặc một đơn vị công việc có chủ đích, đóng trong khâu dọn dẹp kể cả khi xảy ra lỗi.
- Không tạo một kết nối toàn cục rồi dùng chung tùy ý giữa các thread. Mặc định, `sqlite3` có kiểm tra việc dùng kết nối từ thread khác với thread đã tạo nó.
- `check_same_thread=False` chỉ bỏ lớp kiểm tra đó; không tự biến thao tác dùng chung một kết nối và một giao dịch thành an toàn. Nếu thật sự chia sẻ, ứng dụng phải có cơ chế điều phối và hiểu rõ phạm vi giao dịch.
- Không mang kết nối đã mở ở tiến trình cha sang các worker tạo bằng cơ chế fork. Mỗi tiến trình nên tạo kết nối của chính mình sau khi khởi tạo worker.
- Với ASGI, thao tác `sqlite3` là đồng bộ. Không để truy vấn chặn vòng lặp sự kiện; đưa cả đơn vị công việc đồng bộ sang cơ chế thread phù hợp, tạo và dùng kết nối trong cùng thread đó, hoặc dùng lớp tích hợp bất đồng bộ thích hợp.
- Thư viện bất đồng bộ, ORM hoặc connection pool không xóa giới hạn một writer. Mở quá nhiều kết nối còn có thể làm tăng tranh chấp.

SQLite có thể phục vụ web, nhưng việc tăng số worker không luôn tăng năng lực ghi. Hãy đo với cấu hình triển khai thực tế, gồm cả worker nền, thay vì chỉ thử một request trên máy phát triển.

### Migration và phát hành

`CREATE TABLE` trong ví dụ chỉ phục vụ khởi tạo dữ liệu mới. `CREATE TABLE IF NOT EXISTS` cũng không phải công cụ tự nâng cấp lược đồ: nó không thêm cột hoặc sửa ràng buộc của một bảng đã tồn tại.

Đối với phiên bản ứng dụng mới:

1. Ghi nhận phiên bản lược đồ và có migration được đánh số hoặc một công cụ migration phù hợp.
2. Tạo bản sao lưu nhất quán trước thay đổi quan trọng.
3. Chạy migration qua một đầu mối được kiểm soát, không để mọi web worker cùng tranh chạy lúc khởi động.
4. Dự kiến thời gian khóa, dung lượng bổ sung và khả năng tương thích giữa mã cũ với lược đồ mới.
5. Thử migration và phục hồi trên bản sao dữ liệu trước khi áp dụng thật.

Không đóng gói tệp dữ liệu đang thay đổi như một phần bất biến của gói mã. Mã có thể được thay thế khi phát hành; dữ liệu người dùng phải có vòng đời riêng.

## 6. Sao lưu, phục hồi và quan sát vận hành

### Sao lưu nhất quán khi ứng dụng đang chạy

Không sao chép riêng `app.db` bằng lệnh sao chép tệp thông thường trong lúc ứng dụng vẫn ghi, đặc biệt khi dùng WAL. Những giao dịch đã commit có thể còn nằm trong WAL chứ chưa nằm hết trong tệp chính. Cũng không tự xóa `-wal` hoặc `-shm` để “dọn lỗi khóa”.

Một cách thực dụng trong Python là dùng API sao lưu của SQLite. Đoạn dưới giả sử các hàm của ví dụ trước đã có sẵn; `destination` phải là đường dẫn sao lưu mới trong thư mục được quản lý:

```python
def backup_db(source, destination):
    destination = Path(destination)
    if destination.exists():
        raise FileExistsError("Hãy chọn tên bản sao lưu mới")
    with closing(open_db(source)) as src:
        with closing(sqlite3.connect(destination)) as dst:
            src.backup(dst)
```

API này tạo bản sao nhất quán của cơ sở dữ liệu mà không yêu cầu ứng dụng tự ghép các tệp nhật ký. Việc sao lưu vẫn sử dụng I/O, có thể phải chờ và cần được theo dõi lỗi. Nếu thao tác thất bại, không coi tệp đích đã xuất hiện là bằng chứng sao lưu thành công. Mã ví dụ giả định thư mục sao lưu không có tiến trình khác tranh tạo cùng tên.

Một phương án khác là dừng có kiểm soát mọi truy cập, đóng hết kết nối rồi sao lưu ngoại tuyến theo quy trình đã kiểm chứng. Không coi việc dừng một web worker là đã dừng cả ứng dụng nếu còn worker nền hoặc một CLI khác đang mở cùng tệp.

### Phục hồi phải được thử, không chỉ được mô tả

Bản sao lưu chỉ hữu ích nếu ứng dụng có thể khởi động và đọc dữ liệu từ nó. Trong buổi diễn tập phục hồi:

- Khôi phục vào đường dẫn riêng, không ghi đè dữ liệu đang phục vụ.
- Kiểm tra lược đồ và chạy một số truy vấn nghiệp vụ đã biết kết quả.
- Dùng `PRAGMA integrity_check` để kiểm tra tính toàn vẹn cấu trúc; kết quả bình thường là một hàng `ok`.
- Dùng thêm `PRAGMA foreign_key_check` để tìm vi phạm khóa ngoại; không có hàng vi phạm là kết quả mong đợi. `integrity_check` không thay thế kiểm tra khóa ngoại hay kiểm tra nghiệp vụ.
- Ghi nhận thời gian phục hồi và lượng dữ liệu có thể mất giữa hai lần sao lưu. Đối chiếu với yêu cầu phục hồi của ứng dụng.

Không mặc định chạy kiểm tra nặng trên mọi request. Lập lịch bảo trì phù hợp và đánh giá ảnh hưởng I/O. Nếu phải thay cơ sở dữ liệu đang dùng bằng bản khôi phục, dừng và đóng mọi kết nối liên quan trước, đồng thời giữ bản dữ liệu cũ để điều tra hoặc quay lại theo quy trình.

### Những tín hiệu nên quan sát

| Tín hiệu | Có thể cho biết | Hành động xem xét |
|---|---|---|
| Tỷ lệ lỗi bận/khóa tăng | Tranh chấp ghi hoặc giao dịch kéo dài | Tìm nguồn giữ khóa, đo thời gian giao dịch |
| Độ trễ ghi tăng khi tăng worker | Nhiều tác vụ đang xếp hàng chờ cùng một writer | Giới hạn mức song song, rút ngắn giao dịch, đánh giá lại kiến trúc |
| WAL tăng kéo dài | Reader lâu hoặc checkpoint chưa theo kịp | Kiểm tra giao dịch đọc, tải ghi và hoạt động checkpoint |
| Dung lượng trống xuống thấp | Nguy cơ ghi, migration hoặc sao lưu thất bại | Cảnh báo sớm, chừa dung lượng cho tệp phụ và bản sao |
| Sao lưu có tệp nhưng phục hồi thất bại | Quy trình sao lưu chưa tạo kết quả dùng được | Xác minh API, quyền, lỗi ghi và diễn tập phục hồi |

Kích thước tệp `.db` không nhất thiết giảm ngay sau khi xóa nhiều hàng. Không chạy `VACUUM` tùy tiện trong request để ép giảm kích thước; thao tác này có chi phí I/O, dung lượng tạm và yêu cầu phối hợp truy cập. Đưa nó vào kế hoạch bảo trì khi thực sự cần.

Log nên ghi loại lỗi, thao tác, thời lượng và số lần thử; tránh ghi toàn bộ tham số chứa dữ liệu nhạy cảm. SQLite thông thường không cung cấp cơ chế tài khoản và phân quyền theo người dùng bên trong cơ sở dữ liệu như một máy chủ DB. Quyền ứng dụng và quyền hệ điều hành phải bảo vệ tệp. Không mặc định tệp SQLite đã được mã hóa chỉ vì ứng dụng có màn hình đăng nhập.

## 7. Khi nào nên chuyển sang cơ sở dữ liệu máy chủ?

Trước khi chuyển, hãy sửa những vấn đề có thể sửa ngay: truy vấn thiếu chỉ mục, giao dịch chứa lời gọi mạng, kết nối không được đóng, nhập dữ liệu theo lô quá lớn. Đổi công nghệ không tự chữa các lỗi thiết kế này.

Sau đó cân nhắc chuyển nếu một hoặc nhiều điều kiện cốt lõi vẫn còn:

- Các writer thường xuyên phải chờ đến mức vi phạm độ trễ mục tiêu, dù giao dịch đã được rút ngắn và truy vấn đã hợp lý.
- Ứng dụng cần chạy nhiều máy và cùng cập nhật một nguồn dữ liệu trung tâm.
- Yêu cầu tính sẵn sàng, sao chép, phục hồi hoặc phân quyền vượt khả năng của cách triển khai SQLite đang có.
- Hoạt động nhập, báo cáo và xử lý nền cạnh tranh tài nguyên với luồng phục vụ chính tới mức không còn dễ vận hành.

Giữ SQL tham số hóa, ràng buộc dữ liệu, ranh giới giao dịch và các phép kiểm thử nghiệp vụ rõ ràng từ đầu sẽ giúp việc chuyển đổi dễ hơn. Tuy vậy, không coi SQLite là bản thay thế hoàn toàn tương đương cho mọi cơ sở dữ liệu đích trong kiểm thử: kiểu dữ liệu, khóa, cách xử lý đồng thời và SQL có thể khác. Nếu bản phát hành chạy một hệ quản trị khác, cần có kiểm thử tích hợp trên chính hệ đó.

**Nguyên tắc chốt lại:** chọn SQLite khi mô hình nhúng, lưu trữ cục bộ và giới hạn ghi tuần tự phù hợp với ứng dụng. Dùng giao dịch ngắn, quản lý kết nối rõ ràng, sao lưu có thể phục hồi và đo tải thật. Chuyển kiến trúc khi yêu cầu thay đổi, thay vì cố xóa giới hạn một writer bằng cách tăng số kết nối.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chạy CLI từ thư mục khác rồi thấy `no such table` dù trước đó có dữ liệu | `connect("app.db")` mở theo thư mục làm việc, có thể tạo nhầm tệp rỗng | Chuẩn hóa đường dẫn từ cấu hình; chỉ bước khởi tạo được tạo mới, các thao tác thường mở bằng URI `mode=rw` |
| Dùng một kết nối toàn cục cho mọi thread; tắt `check_same_thread` để hết lỗi | Bỏ kiểm tra thread không điều phối các giao dịch đang dùng chung; một thao tác có thể can thiệp giao dịch của thao tác khác | Mở, dùng và đóng kết nối trong cùng đơn vị công việc và cùng thread; không truyền kết nối từ tiến trình cha sang worker sau fork |
| Bật khóa ngoại ở script khởi tạo rồi cho rằng mọi kết nối đều được bảo vệ | `foreign_keys` là thiết lập theo kết nối; dữ liệu mồ côi có thể lọt qua kết nối chưa bật | Chạy `PRAGMA foreign_keys = ON` trước giao dịch trên từng kết nối và kiểm tra giá trị trả về như `configure()` |
| Nối tiêu đề bằng f-string vào câu `INSERT` | Dấu nháy có thể làm hỏng cú pháp và đầu vào có thể thay đổi ý nghĩa SQL | Dùng `INSERT INTO tasks(title) VALUES (?)` cùng tuple `(title,)`; không tự thay dấu nháy hoặc ghép giá trị vào SQL |
| Giữ `BEGIN` trong lúc gọi API hoặc đọc tệp lớn, sau đó tăng timeout để chữa lỗi khóa | Writer khác phải xếp hàng lâu hơn; timeout lớn chỉ kéo dài thời gian chờ, không tăng số writer | Chuẩn bị dữ liệu trước giao dịch, chỉ giữ phần ghi cần nguyên tử bên trong; đo thời lượng và thử lại toàn giao dịch có giới hạn khi phù hợp |
| Chép riêng tệp `.db` khi đang chạy WAL, hoặc xóa `-wal` để giảm dung lượng | Dữ liệu đã commit có thể còn trong WAL; bản sao có thể thiếu dữ liệu và việc xóa tệp phụ có thể làm mất dữ liệu | Dùng `Connection.backup()` hoặc quy trình dừng toàn bộ truy cập đã kiểm chứng; xác nhận bằng mở bản sao và truy vấn, không chỉ nhìn tệp đích |
| Để mọi web worker chạy `CREATE TABLE IF NOT EXISTS` rồi coi như migration hoàn tất | Câu lệnh không nâng cấp cấu trúc bảng cũ; nhiều worker còn có thể tranh khóa lúc khởi động | Quản lý phiên bản lược đồ, chạy migration qua một đầu mối, sao lưu trước và thử nâng cấp lẫn phục hồi trên bản sao |

## Bài thực hành

Mỗi bài là một ca độc lập: dùng một `TemporaryDirectory()` mới, không dùng cơ sở dữ liệu thật hay ổ mạng. Có thể dùng các hàm trong ví dụ hoàn chỉnh; nếu cần dữ liệu ban đầu, phải tạo mới và nạp đúng dữ kiện của bài đó. Bài 6 dùng thêm hàm `backup_db()` ở mục sao lưu. Chỉ giữ các tệp và kết nối do chính bài tạo.

### Bài 1 — Xác nhận hợp đồng cập nhật có điều kiện

**Đầu vào:** Cơ sở dữ liệu mới có hai tác vụ theo thứ tự: `Kiểm tra bản đóng gói` và `Đọc hướng dẫn phát hành`, đều chưa hoàn tất. Gọi `complete_task()` hai lần liên tiếp với mã của tác vụ thứ nhất.

**Đầu ra:** Ghi lại danh sách tiêu đề chưa xong trước và sau hai lần gọi, cùng hai giá trị trả về. Đối chiếu xem lần thứ hai có được báo là một thay đổi mới hay không.

### Bài 2 — Phân biệt tham số hóa và kiểm tra dữ liệu

**Đầu vào:** Cơ sở dữ liệu mới, một tiêu đề `Đọc tài liệu 'sqlite3'` và một tiêu đề chỉ gồm ba dấu cách. Gọi `add_task()` cho từng tiêu đề, bắt lỗi của từng lần gọi riêng để tiếp tục chương trình.

**Đầu ra:** Nêu loại lỗi của đầu vào bị từ chối và truy vấn xác nhận chỉ còn đúng một hàng có nguyên văn dấu nháy. Giải thích vì sao không cần sửa nội dung tiêu đề để câu SQL chạy được.

### Bài 3 — Phát hiện sai đường dẫn trước khi tạo dữ liệu

**Đầu vào:** Trong thư mục tạm có `ready.db` được khởi tạo bằng `init_db()` và đường dẫn `missing.db` chưa tồn tại. Dùng `open_db()` để mở lần lượt cả hai, đóng ngay kết nối mở thành công.

**Đầu ra:** Ghi kết quả mở từng đường dẫn và kiểm tra `missing.db` vẫn không tồn tại sau lỗi. Phân biệt trách nhiệm của `open_db()` và `init_db()` thay vì gọi hàm khởi tạo để che lỗi cấu hình.

### Bài 4 — Quan sát giới hạn một writer

**Đầu vào:** Cơ sở dữ liệu mới dùng WAL, hai kết nối A và B từ `open_db()`. Cho A vào `write_transaction()` nhưng chưa thoát khối; trong lúc đó thử cho B mở giao dịch ghi và chèn tiêu đề `Tác vụ B`. Bắt ngoại lệ của B bên ngoài khối giao dịch của B, sau đó cho A kết thúc bình thường. Bắt đầu một giao dịch mới bằng B và chèn lại đúng tiêu đề trên.

**Đầu ra:** Ghi nhận lần thử đầu bị lỗi bận/khóa, lần sau commit thành công và cơ sở dữ liệu chỉ có một hàng `Tác vụ B`. Không dùng thread chia sẻ kết nối và không đặt yêu cầu phải đo đúng hai giây: timeout chờ khóa không phải đồng hồ đo toàn chương trình.

### Bài 5 — Kiểm chứng tính nguyên tử khi vi phạm ràng buộc

**Đầu vào:** Cơ sở dữ liệu mới. Trong cùng một `write_transaction()`, chèn tác vụ `Giữ hay hủy?` hợp lệ rồi chèn tác vụ `Sai trạng thái` với `done = 3`. Bắt `sqlite3.IntegrityError` bên ngoài khối giao dịch để lỗi đi qua helper rollback.

**Đầu ra:** Truy vấn số hàng sau khi bắt lỗi, nêu giá trị mong đợi và giải thích số phận của hàng hợp lệ đã chèn trước đó. Không bắt rồi bỏ qua lỗi ngay bên trong khối giao dịch.

### Bài 6 — Nghiệm thu bản sao bằng dữ liệu, không bằng tên tệp

**Đầu vào:** Cơ sở dữ liệu mới có hai tác vụ `Sao lưu thử` và `Đọc bản sao`; hoàn tất tác vụ thứ nhất. Dùng `backup_db()` tạo tệp sao lưu mới trong cùng thư mục tạm, không ghi đè tệp đã có.

**Đầu ra:** Mở bản sao bằng kết nối riêng, đối chiếu đủ hai tiêu đề và các trạng thái tương ứng `1`, `0` theo thứ tự mã. Chạy `PRAGMA integrity_check` và `PRAGMA foreign_key_check`, nêu điều kiện nghiệm thu. Các kết nối nguồn và đích đều phải đóng trước khi thư mục tạm được dọn.

### Bài 7 — Quyết định kiến trúc theo nơi triển khai

**Đầu vào:** Hai phương án độc lập cho cùng kho tác vụ: (A) CLI và một dịch vụ web trên cùng máy, đọc nhiều, ghi ngắn; (B) ba bản sao web trên ba máy cần đọc và sửa cùng một tập tác vụ, không chấp nhận ba tập dữ liệu lệch nhau. Chưa có số đo tải hay yêu cầu phục hồi chi tiết.

**Đầu ra:** Với mỗi phương án, viết quyết định sơ bộ, một ràng buộc triển khai và hai điều cần đo hoặc làm rõ trước khi phát hành. Với B, chỉ ra vì sao ba tệp riêng hay một tệp WAL trên ổ mạng không phải cách thay thế đơn giản cho cơ sở dữ liệu trung tâm.

<details>
<summary>Đáp án gợi ý cho 7 bài thực hành</summary>

1. **Bài 1:** Danh sách đầu là `['Kiểm tra bản đóng gói', 'Đọc hướng dẫn phát hành']`; hai lần hoàn tất trả `True`, rồi `False`; danh sách cuối là `['Đọc hướng dẫn phát hành']`. Điều kiện `done = 0` trong `UPDATE` khiến lần gọi thứ hai không sửa hàng nào và không báo một thay đổi giả.
2. **Bài 2:** Tiêu đề có dấu nháy được lưu nguyên văn; tiêu đề ba dấu cách bị `strip()` biến thành chuỗi rỗng rồi gây `ValueError`. Kết quả còn một hàng vì giá trị truyền qua tham số `?` được xử lý như dữ liệu, không bị diễn giải thành một phần cú pháp SQL. Nếu bỏ qua Python để chèn dữ liệu không hợp lệ trực tiếp, `CHECK` trong DB vẫn là lớp bảo vệ cần thiết.
3. **Bài 3:** Mở `ready.db` thành công; `missing.db` gây `sqlite3.OperationalError` và không được tạo mới vì URI có `mode=rw`. Tạo mới là thao tác khởi tạo có chủ đích, còn thao tác thường ngày phải làm lộ đường dẫn sai để tránh hiểu nhầm dữ liệu đã mất.
4. **Bài 4:** Khi A giữ `BEGIN IMMEDIATE`, B không giành được quyền ghi và có thể hết thời gian chờ rồi ném `sqlite3.OperationalError` về khóa. Lần thử đó chưa chèn hàng nào; sau khi A kết thúc, giao dịch mới của B có thể chèn thành công, cho tổng cộng một hàng. WAL cho phép đọc và ghi phối hợp tốt hơn nhưng không tạo thêm writer. Luôn đóng cả A và B bằng `closing()` hoặc `finally`.
5. **Bài 5:** Số hàng là `0`. `done = 3` vi phạm `CHECK`, lỗi thoát khỏi khối và helper rollback cả giao dịch, bao gồm hàng hợp lệ trước lỗi; không chỉ hủy câu lệnh cuối. Nếu nuốt lỗi ngay trong khối, helper có thể đi đến `COMMIT` và hợp đồng “cùng thành công hoặc cùng hủy” của bài không còn được kiểm chứng.
6. **Bài 6:** Bản sao có đủ hai hàng, `Sao lưu thử` có `done = 1`, `Đọc bản sao` có `done = 0`. `integrity_check` trả một hàng `ok`; `foreign_key_check` không trả hàng vi phạm. Việc mở bản sao và kiểm tra dữ liệu chứng minh thêm điều mà sự tồn tại hay kích thước tệp không chứng minh được. Lược đồ mẫu không có khóa ngoại, nên phép kiểm tra này không thay thế việc thử ràng buộc trên lược đồ có quan hệ hoặc kiểm tra nghiệp vụ.
7. **Bài 7:** A là ứng viên phù hợp nếu tệp nằm trên lưu trữ cục bộ bền vững và các tiến trình được quản lý trên cùng máy; cần đo độ trễ/giữ khóa khi web và CLI cùng chạy, đồng thời xác định thời gian phục hồi cùng mức mất dữ liệu chấp nhận được. Với B, nên đánh giá cơ sở dữ liệu máy chủ làm nguồn dữ liệu chung; cần đo tải ghi đồng thời và làm rõ yêu cầu tính sẵn sàng/phục hồi. Ba tệp riêng không tự đồng bộ; WAL thông thường dựa vào các tiến trình trên cùng máy nên không được biến thành mô hình đa máy bằng cách đặt tệp lên ổ mạng. Nếu chọn một đầu mối truy cập SQLite, đó là thiết kế dịch vụ riêng cần đánh giá giới hạn tải và điểm lỗi, không phải chia sẻ trực tiếp tệp.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `with sqlite3.connect(...) as db:` không thay thế hoàn toàn `contextlib.closing()` và một chính sách giao dịch rõ ràng?
2. Bật `PRAGMA foreign_keys = ON` ở một kết nối có bảo đảm các kết nối tạo sau đó đều kiểm tra khóa ngoại không? Nên thiết lập vào lúc nào?
3. Một reader giữ giao dịch rất lâu trong chế độ WAL có thể gây hậu quả gì dù nó không ghi dữ liệu?
4. `timeout=2.0` có nghĩa mọi truy vấn đều kết thúc trong hai giây không? Khi gặp `OperationalError`, vì sao không thử lại mọi lỗi?
5. Vì sao khai báo `VARCHAR(200)` chưa đủ để bảo đảm giới hạn 200 ký tự trong SQLite? Cách thể hiện ràng buộc trong mẫu là gì?
6. Vì sao chỉ nhìn số người dùng, kích thước `.db` hoặc tăng số web worker chưa đủ để quyết định khả năng chịu tải ghi?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Context manager của kết nối xử lý giao dịch theo cấu hình, không tự đóng kết nối khi rời khối và không luôn mở giao dịch ngay lúc vào khối. `closing()` bảo đảm đóng tài nguyên; lớp giao dịch quyết định khi nào bắt đầu, commit hoặc rollback. Tách hai trách nhiệm tránh giữ kết nối hay hiểu sai ranh giới nguyên tử.
2. Không. Thiết lập có phạm vi từng kết nối, nên phải bật và kiểm tra trước khi mở giao dịch trên mỗi kết nối. Đổi thiết lập khi đang có giao dịch không phải cách bảo đảm các câu lệnh trong giao dịch đó được kiểm tra.
3. Reader có thể giữ một ảnh chụp cũ, cản trở hoàn tất checkpoint và khiến WAL tiếp tục lớn. Cần kết thúc giao dịch đọc đúng lúc, quan sát checkpoint và tải thực tế; không xóa tệp WAL để chữa triệu chứng.
4. Không. Đây là thời gian chờ khóa, không phải deadline tổng quát cho truy vấn hoặc request. `OperationalError` còn có thể báo sai SQL, đầy đĩa hoặc thiếu quyền; thử lại các lỗi đó không giải quyết nguyên nhân và có thể che sự cố. Chỉ thử lại lỗi bận/khóa đã nhận diện, với giới hạn và ranh giới giao dịch an toàn.
5. SQLite không dùng độ dài trong tên `VARCHAR(200)` như một ràng buộc độ dài tự động. Mẫu kiểm tra ở Python và dùng `CHECK (length(trim(title)) BETWEEN 1 AND 200)` trong DB để quy tắc được bảo vệ cả khi ghi qua script khác.
6. Các con số đó không mô tả độ dài giao dịch, tần suất ghi, vị trí các tiến trình hoặc yêu cầu phục hồi. Một writer dài có thể gây nghẽn dù ít người dùng; thêm worker chỉ có thể làm hàng đợi ghi dài hơn. Cần đo tranh chấp và độ trễ trong cấu hình triển khai thực tế trước khi đánh giá hoặc đổi kiến trúc.

</details>

## Checklist trước khi xuất bản

- [ ] Đường dẫn dữ liệu được chuẩn hóa từ cấu hình; mở đường dẫn sai bằng `mode=rw` không tạo tệp rỗng.
- [ ] Tài khoản dịch vụ có quyền tối thiểu trên thư mục dữ liệu và tệp phụ; dữ liệu nằm trên lưu trữ bền vững, không dùng chung WAL qua ổ mạng.
- [ ] Mỗi kết nối bật và kiểm tra khóa ngoại trước giao dịch; kết nối được đóng cả khi có ngoại lệ, không dùng chung tùy ý qua thread hoặc fork.
- [ ] Cấu hình điều khiển giao dịch thống nhất với phiên bản Python đang phát hành; phép thử lỗi giữa giao dịch xác nhận không còn hàng ghi dở.
- [ ] Mọi giá trị đầu vào đều đi qua tham số SQL; tiêu đề có dấu nháy lưu đúng, tiêu đề rỗng và trạng thái ngoài `0`/`1` bị từ chối.
- [ ] Giao dịch ghi không chứa gọi mạng hay xử lý dài; thử hai writer xác nhận lỗi bận được xử lý mà không báo lưu thành công giả.
- [ ] Thời gian chờ và chính sách thử lại hữu hạn được xác định cho lỗi bận/khóa; lỗi quyền, dung lượng hoặc SQL được báo đúng, không thử lại mù quáng.
- [ ] Migration có phiên bản và một đầu mối chạy; đã thử nâng cấp trên bản sao thay vì để từng web worker tự sửa lược đồ.
- [ ] Bản sao lưu nhất quán được mở phục hồi ở đường dẫn riêng, đối chiếu dữ liệu nghiệp vụ, `integrity_check` và `foreign_key_check` theo điều kiện mong đợi.
- [ ] Đã đo độ trễ ghi, thời lượng giao dịch, lỗi khóa, dung lượng/WAL và thời gian phục hồi trong cấu hình gồm cả tác vụ nền; có tiêu chí đánh giá lại SQLite khi các yêu cầu không đạt.

## Tài liệu tham khảo

- [Python — sqlite3, DB-API 2.0 interface for SQLite databases](https://docs.python.org/3/library/sqlite3.html): Tra cứu kết nối, điều khiển giao dịch theo phiên bản Python, context manager, SQL tham số hóa và `Connection.backup()`.
- [SQLite — Appropriate Uses For SQLite](https://sqlite.org/whentouse.html): Đối chiếu ứng dụng nhúng, lưu trữ cục bộ với các tình huống nên cân nhắc hệ quản trị cơ sở dữ liệu máy chủ.
- [SQLite — Write-Ahead Logging](https://sqlite.org/wal.html): Tra cứu WAL, checkpoint, giới hạn một writer và yêu cầu các tiến trình cùng máy.
- [SQLite — Online Backup API](https://sqlite.org/backup.html): Tra cứu cơ chế sao lưu cơ sở dữ liệu đang hoạt động và lý do cần tạo bản sao nhất quán thay vì chép tệp đang ghi.
