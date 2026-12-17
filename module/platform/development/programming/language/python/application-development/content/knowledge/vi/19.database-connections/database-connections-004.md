# Tích hợp PostgreSQL hoặc hệ quản trị quan hệ khác qua driver

> **Trọng tâm bài học:** Tách lớp truy cập dữ liệu, cách cấp kết nối và ranh giới giao dịch khi tích hợp PostgreSQL qua Psycopg 3. **Nguyên tắc cốt lõi:** Truyền giá trị riêng khỏi SQL, gom các thay đổi liên quan trong cùng giao dịch và chỉ báo thành công sau khi commit hoàn tất.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt trách nhiệm của driver, kết nối, cursor và giao dịch.
- Thiết kế điểm cấp kết nối mà không đưa bí mật vào mã nguồn.
- Viết truy vấn tham số hóa, xử lý dữ liệu trả về và giải phóng tài nguyên.
- Đặt ranh giới giao dịch đúng cho một thao tác nghiệp vụ gồm nhiều câu SQL.
- Tích hợp lớp truy cập dữ liệu vào CLI, dịch vụ web hoặc tác vụ nền.
- Chỉ ra những phần cần thay đổi khi chuyển sang một driver quan hệ khác.

Ứng dụng Python thường cần lưu dữ liệu lâu hơn vòng đời của một tiến trình: công cụ dòng lệnh ghi kết quả xử lý, dịch vụ web quản lý công việc, tác vụ nền cập nhật trạng thái. Driver cơ sở dữ liệu là lớp giúp Python mở kết nối, gửi câu lệnh SQL, truyền tham số và nhận kết quả từ hệ quản trị quan hệ.

Bài học xây dựng một lớp truy cập dữ liệu nhỏ cho ứng dụng quản lý công việc, dùng hợp đồng của PostgreSQL và Psycopg 3. Sản phẩm mẫu và bài thực hành dùng fixture giả lập trơ, không mở kết nối mạng. Các đoạn SQL trình bày thiết kế; bài không cung cấp máy chủ, thông tin xác thực hay dữ liệu của hệ thống thật.

Kiến thức chuẩn bị: hàm và ngoại lệ Python, context manager `with`, môi trường ảo, SQL cơ bản gồm `CREATE TABLE`, `SELECT`, `INSERT`, `UPDATE` và khóa ngoại.

## 1. Driver nằm ở đâu trong ứng dụng?

Luồng đơn giản của một yêu cầu:

```mermaid
flowchart TD
    A["CLI, HTTP hoặc tác vụ nền"] --> B["Xác thực dữ liệu đầu vào"]
    B --> C["Cấp kết nối và bắt đầu đơn vị công việc"]
    C --> D["Hàm dữ liệu truyền SQL và tham số riêng"]
    D --> E["Driver trao đổi với PostgreSQL"]
    E --> F["Ràng buộc và kết quả truy vấn"]
    F --> G{"Thao tác thành công?"}
    G -->|Có| H["Commit rồi trả kết quả"]
    G -->|Không| I["Rollback rồi báo lỗi phù hợp"]
    H --> J["Đóng hoặc trả kết nối"]
    I --> J
```

Driver không thay thế cơ sở dữ liệu. Nó chuyển yêu cầu của chương trình sang giao thức mà máy chủ hiểu, đồng thời chuyển đổi giá trị giữa Python và SQL. Driver cũng không tự thiết kế giao dịch, phân quyền hay xử lý lỗi nghiệp vụ thay ứng dụng.

Một ORM có thể nằm phía trên driver để ánh xạ bảng thành đối tượng. Khi dùng trực tiếp driver, người lập trình viết SQL và kiểm soát ranh giới giao dịch rõ ràng hơn, nhưng phải tự quản lý câu truy vấn và dữ liệu trả về.

Các khái niệm cần tách biệt:

| Thành phần | Vai trò | Điều không nên suy ra |
| --- | --- | --- |
| Kết nối, `connection` | Phiên giao tiếp với máy chủ; chứa trạng thái giao dịch | Một kết nối có thể phục vụ đồng thời mọi yêu cầu một cách độc lập |
| Cursor | Thực thi câu lệnh và đọc tập kết quả trên một kết nối | Đóng cursor đồng nghĩa với commit hoặc đóng kết nối |
| Giao dịch, `transaction` | Nhóm thay đổi cùng thành công hoặc cùng bị hủy | Mỗi câu `execute()` luôn tự commit |
| Pool kết nối | Quản lý một tập kết nối để tái sử dụng | Pool làm cơ sở dữ liệu có tài nguyên vô hạn |
| Ràng buộc dữ liệu | Bảo vệ tính hợp lệ ở mức cơ sở dữ liệu | Kiểm tra ở Python đã thay thế được khóa và ràng buộc |

Nhiều driver Python có giao diện theo DB-API 2.0, nhưng placeholder, kiểu kết quả, khả năng bất đồng bộ và hành vi context manager vẫn phải đọc theo từng driver.

## 2. Chuẩn bị môi trường và tách cấu hình

### Cài thư viện trong môi trường riêng

Trong môi trường ảo của dự án, ví dụ cài Psycopg 3 với gói nhị phân:

```bash
python -m pip install "psycopg[binary]"
```

Tên gói và tên import trong bài là `psycopg`, không phải `psycopg2`. Không trộn hướng dẫn của hai thế hệ trong cùng ví dụ. Khi đưa vào dự án, ghi phụ thuộc vào cấu hình đóng gói và khóa phiên bản bằng quy trình của dự án. Cách cài nhị phân hay liên kết với thư viện hệ thống cần phù hợp với môi trường triển khai và chính sách cập nhật của nhóm.

Phần lý thuyết mô tả driver thật; sản phẩm mẫu ở dưới chỉ cần thư viện chuẩn Python và không cần cài Psycopg. Một kiểm thử tích hợp riêng sau này cần cơ sở dữ liệu thử được cấp phép và biệt lập. Bài không yêu cầu sửa chính sách xác thực hoặc dùng vai trò quản trị cho ứng dụng.

### Tách cấu hình khỏi mã nghiệp vụ

Cấu hình kết nối thuộc lớp khởi tạo ứng dụng, không thuộc hàm nghiệp vụ. Adapter triển khai nhận cấu hình được cấp riêng; nếu truy cập trực tiếp một khóa bắt buộc của `os.environ`, biến bị thiếu sẽ được phát hiện ngay thay vì âm thầm chọn một cơ sở dữ liệu mặc định. Bài không điền các giá trị cấu hình đó.

Psycopg sử dụng cơ chế tham số kết nối của libpq. Thông tin xác thực phải được cấp bên ngoài mã nguồn theo cơ chế an toàn của môi trường. Không in biến môi trường, chuỗi kết nối đầy đủ hoặc nội dung tệp bí mật để chẩn đoán. Không commit tệp chứa mật khẩu vào kho mã. Khi triển khai, bảo vệ đường truyền và xác minh máy chủ theo chính sách hệ thống; không tắt xác minh để làm cho một kết nối hoạt động.

### Hàm mở kết nối

```python
import psycopg
from psycopg.rows import dict_row


def make_connection_factory(connect, connection_settings: dict):
    # Các tùy chọn chính sách ở đây do adapter quản lý, không nhận từ giao diện.
    options = dict(connection_settings)
    options.update(
        connect_timeout=5,
        application_name="python-app-demo",
        row_factory=dict_row,
    )

    def open_connection():
        return connect(**options)

    return open_connection
```

Đây là điểm tiêm phụ thuộc: `connect` có thể là connector giả lập trong kiểm thử hoặc hàm kết nối của driver trong adapter được cấu hình riêng. Tạo factory chỉ dựng hàm; khi gọi hàm được trả về thì connector mới được gọi. Trong các đoạn minh họa tiếp theo, `open_connection` biểu thị factory được lớp khởi tạo cấp, không phải một kết nối có sẵn của bài.

`connect_timeout` giới hạn thời gian thiết lập kết nối, không giới hạn tổng thời gian thực thi mọi truy vấn. `row_factory=dict_row` khiến các hàng kết quả được truy cập theo tên cột, chẳng hạn `row["id"]`.

Vai trò chạy ứng dụng chỉ nên có quyền cần thiết trên dữ liệu mà nó sử dụng. Quyền thay đổi cấu trúc thường thuộc quy trình migration riêng, không cần cấp cho mọi tiến trình web.

## 3. Thiết kế dữ liệu tối thiểu cho ví dụ

SQL sau là cấu trúc minh họa cho một cơ sở dữ liệu thử biệt lập; không thực thi trong sản phẩm mock của bài. Đây không phải lệnh chạy mỗi lần có yêu cầu HTTP.

```sql
CREATE TABLE app_tasks (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    title TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT app_tasks_title_length
        CHECK (char_length(title) BETWEEN 1 AND 200),
    CONSTRAINT app_tasks_status
        CHECK (status IN ('pending', 'done'))
);

CREATE TABLE app_task_events (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    task_id BIGINT NOT NULL REFERENCES app_tasks(id),
    event_type TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT app_task_events_type
        CHECK (event_type IN ('completed'))
);
```

Hai bảng cho phép minh họa một thao tác gồm hai thay đổi liên quan: chuyển công việc sang `done` và ghi nhận sự kiện hoàn thành. Nếu một thay đổi thất bại, thay đổi còn lại không được lưu riêng lẻ.

Một số quyết định ở đây có ý nghĩa trực tiếp với mã Python:

- Khóa chính do PostgreSQL sinh; ứng dụng lấy lại bằng `RETURNING id`, không tự tính bằng số hàng hoặc giá trị lớn nhất.
- `NOT NULL` và `CHECK` tiếp tục bảo vệ dữ liệu khi một công cụ khác ngoài ứng dụng ghi vào bảng.
- Khóa ngoại không cho sự kiện tham chiếu tới công việc không tồn tại.
- `TIMESTAMPTZ` biểu diễn thời điểm; cách hiển thị chịu ảnh hưởng múi giờ của phiên. Kiểu này không lưu nguyên tên múi giờ mà người nhập đã dùng.
- `CURRENT_TIMESTAMP` trong PostgreSQL gắn với thời điểm bắt đầu giao dịch. Không dùng nó để suy ra chính xác thứ tự từng câu lệnh trong cùng giao dịch.

Trong ứng dụng được phát hành, thay đổi cấu trúc phải đi qua migration có kiểm soát, tách khỏi các hàm truy vấn hàng ngày.

## 4. Thực thi truy vấn bằng tham số

Với Psycopg, truyền SQL và dữ liệu thành hai đối số riêng:

```python
with open_connection() as conn:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, title, status FROM app_tasks WHERE status = %s",
            ("pending",),
        )
        rows = cur.fetchall()

for row in rows:
    print(row["id"], row["title"], row["status"])
```

Dấu `%s` là placeholder của driver. Nó không phải vị trí để Python nội suy chuỗi trước khi gửi SQL.

Quy tắc quan trọng:

1. Không dùng f-string, phép nối chuỗi hoặc toán tử định dạng chuỗi để chèn giá trị vào SQL.
2. Không đặt dấu nháy SQL quanh `%s`; driver chịu trách nhiệm chuyển đổi và truyền giá trị.
3. Tham số vị trí được truyền trong một dãy. Một tham số dùng tuple một phần tử như `("pending",)`, có dấu phẩy cuối.
4. Dùng `%s` cho giá trị dù kiểu Python là chuỗi, số hay thời gian; không đổi thành `%d` cho số nguyên.
5. Placeholder dành cho giá trị, không dành cho tên bảng, tên cột hay từ khóa SQL.

Các ví dụ chỉ dùng dữ liệu bình thường của bài học. Mục tiêu là hình thành thói quen truy vấn tham số hóa cho mọi đường đi dữ liệu, kể cả dữ liệu nội bộ hoặc dữ liệu từ tác vụ nền.

### Để driver chuyển đổi kiểu

Truyền giá trị Python đúng kiểu thay vì tự biến tất cả thành chuỗi:

| Giá trị Python | Cách dùng thông thường |
| --- | --- |
| `int`, `bool` | Truyền trực tiếp cho cột tương ứng |
| `str` | Truyền làm giá trị văn bản, không tự thêm dấu nháy |
| `None` | Được thích nghi thành SQL `NULL` |
| `decimal.Decimal` | Phù hợp với các giá trị cần độ chính xác thập phân |
| `datetime` có múi giờ | Phù hợp khi ghi một thời điểm vào `TIMESTAMPTZ` |

SQL dùng `IS NULL` để kiểm tra giá trị rỗng; so sánh bằng `= NULL` không có ý nghĩa như phép so sánh `None` trong Python. Các kiểu đặc thù như JSON, mảng hoặc enum có quy tắc thích nghi riêng, không nên suy từ ví dụ chuỗi đơn giản.

## 5. Tách hàm truy cập dữ liệu khỏi nơi điều khiển giao dịch

Các hàm sau dùng chung `conn` do lớp gọi truyền vào. Chúng không tự `commit()` hay `close()` kết nối. Nhờ đó, một thao tác nghiệp vụ có thể kết hợp nhiều hàm trong cùng giao dịch.

Đặt các hàm này cùng phần import ở trên trong lớp dữ liệu. Lớp khởi tạo cấp `open_connection` cho nơi gọi; từng hàm dữ liệu chỉ nhận `conn`.

### Tạo công việc và lấy khóa vừa sinh

```python
def create_task(conn: psycopg.Connection, title: str) -> int:
    if not isinstance(title, str):
        raise ValueError("title phải là chuỗi")

    normalized_title = title.strip()
    if not 1 <= len(normalized_title) <= 200:
        raise ValueError("title phải có từ 1 đến 200 ký tự")

    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO app_tasks (title) VALUES (%s) RETURNING id",
            (normalized_title,),
        )
        row = cur.fetchone()

    if row is None:
        raise RuntimeError("Không nhận được id của công việc mới")
    return row["id"]
```

Kiểm tra ở Python giúp báo lỗi gần với người dùng. Ràng buộc trong bảng là lớp bảo vệ cuối cùng. Giá trị `id` được lấy từ đúng câu `INSERT`, tránh phụ thuộc vào các lần ghi đồng thời của phiên khác.

### Đọc dữ liệu có giới hạn

```python
def list_tasks(
    conn: psycopg.Connection,
    status: str = "pending",
    limit: int = 20,
) -> list[dict]:
    if status not in {"pending", "done"}:
        raise ValueError("status không được hỗ trợ")
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("limit phải là số nguyên từ 1 đến 100")

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, title, status, created_at
            FROM app_tasks
            WHERE status = %s
            ORDER BY id DESC
            LIMIT %s
            """,
            (status, limit),
        )
        return cur.fetchall()
```

`fetchall()` phù hợp ở đây vì truy vấn bị giới hạn tối đa 100 hàng. Không bỏ giới hạn rồi dùng cùng cách đọc cho một bảng lớn. Khi cần xuất dữ liệu lớn, chọn phân trang hoặc cursor phía máy chủ theo đặc tính driver và thời gian giữ giao dịch.

`ORDER BY` xác định thứ tự rõ ràng. Không dựa vào thứ tự tự nhiên của bảng. Khi thêm phân trang, chọn quy tắc ổn định; với dữ liệu nhiều, có thể dùng khóa cuối trang thay vì tăng `OFFSET` rất lớn.

### Hoàn thành công việc và ghi sự kiện

```python
def complete_task(conn: psycopg.Connection, task_id: int) -> bool:
    if type(task_id) is not int or task_id <= 0:
        raise ValueError("task_id phải là số nguyên dương")

    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE app_tasks
            SET status = %s
            WHERE id = %s AND status = %s
            RETURNING id
            """,
            ("done", task_id, "pending"),
        )
        row = cur.fetchone()
        if row is None:
            return False

        cur.execute(
            """
            INSERT INTO app_task_events (task_id, event_type)
            VALUES (%s, %s)
            """,
            (row["id"], "completed"),
        )

    return True
```

Hàm trả `False` khi công việc không tồn tại hoặc không còn ở trạng thái `pending`. Nếu nghiệp vụ cần phân biệt hai tình huống, thiết kế kết quả hoặc truy vấn bổ sung rõ ràng, không biến mọi tình huống thành lỗi kết nối.

Điều kiện trạng thái nằm ngay trong `UPDATE`. Trong mô hình hai trạng thái của bài, gọi lại hàm sau khi công việc đã hoàn thành không ghi thêm sự kiện. Đây không phải cơ chế chống lặp tổng quát cho mọi tác vụ; nếu ứng dụng có thêm luồng mở lại công việc hoặc gọi dịch vụ ngoài, phải thiết kế quy tắc và khóa định danh thao tác riêng.

## 6. Commit, rollback và vòng đời tài nguyên

### Context manager của Psycopg 3

```python
with open_connection() as conn:
    task_id = create_task(conn, "Viết kiểm thử lớp dữ liệu")
    changed = complete_task(conn, task_id)

print("Mã công việc:", task_id)
print("Đã hoàn thành:", changed)
```

Với Psycopg 3, khi thoát `with` của kết nối:

- Khối hoàn tất bình thường: giao dịch còn hoạt động được commit.
- Có ngoại lệ thoát khỏi khối: giao dịch được rollback.
- Kết nối được đóng sau đó.

Trong ví dụ, cả tạo công việc, đổi trạng thái và ghi sự kiện thuộc một giao dịch. Chỉ thông báo thành công ra ngoài sau khi đã thoát khối `with`, vì lỗi còn có thể phát sinh khi commit.

Context manager của cursor chỉ đóng cursor, không commit và không đóng kết nối. Khi dùng pool, context manager mượn kết nối thường trả nó về pool thay vì đóng kết nối vật lý; phải dùng đúng cơ chế của pool, không suy từ ví dụ kết nối trực tiếp.

### Không nuốt lỗi trong giao dịch đang hỏng

Nếu một câu SQL thất bại, giao dịch PostgreSQL thường ở trạng thái cần rollback trước khi dùng tiếp. Không chỉ bắt lỗi rồi tiếp tục gửi câu lệnh trên cùng giao dịch như chưa có gì xảy ra.

Với mô hình ở trên, để ngoại lệ thoát khỏi khối kết nối giúp context manager rollback. Nếu nghiệp vụ thực sự cần thử một phần công việc rồi tiếp tục phần khác, thiết kế savepoint hoặc giao dịch con theo API của driver. Không tự thêm `commit()` rải rác chỉ để xóa trạng thái lỗi, vì điều đó có thể lưu dở dang nghiệp vụ.

### Giữ giao dịch ngắn

Một truy vấn `SELECT` trên kết nối mặc định của Psycopg cũng có thể bắt đầu giao dịch. Kết nối đang chờ người dùng nhập liệu hoặc chờ một HTTP API khác vẫn có thể giữ trạng thái giao dịch và tài nguyên ở máy chủ.

Nên hoàn thành việc đọc hoặc ghi cần thiết rồi thoát phạm vi giao dịch. Không giữ giao dịch mở trong lúc người dùng điền biểu mẫu, chờ hàng đợi hoặc xử lý tệp dài. Nếu bật `autocommit`, hiểu rõ rằng các câu lệnh không còn tự thuộc cùng một giao dịch nhiều bước; dùng một khối giao dịch tường minh khi cần tính nguyên tử.

### Giới hạn thời gian cho câu lệnh

Trong một giao dịch có thể đặt giới hạn thời gian thực thi bằng câu lệnh cố định:

```python
with open_connection() as conn:
    with conn.cursor() as cur:
        cur.execute("SET LOCAL statement_timeout = '2s'")
    tasks = list_tasks(conn, limit=10)
```

`SET LOCAL` chỉ có hiệu lực trong giao dịch hiện tại. Khi hết giới hạn và câu lệnh bị hủy, vẫn cần kết thúc hoặc rollback giao dịch theo luồng xử lý lỗi. Giới hạn này khác với thời gian mở kết nối, thời gian chờ mượn pool và hạn chót của toàn bộ yêu cầu web.

## 7. Truy vấn động có kiểm soát và khác biệt giữa driver

### Giá trị và định danh SQL là hai loại đầu vào khác nhau

Ví dụ giao diện cho phép chọn sắp xếp theo mã hoặc tiêu đề. Chỉ nhận khóa lựa chọn thuộc danh sách cho phép, rồi tạo định danh bằng công cụ của driver:

```python
from psycopg import sql


def list_tasks_sorted(
    conn: psycopg.Connection,
    sort_key: str,
) -> list[dict]:
    allowed_columns = {"id": "id", "title": "title"}
    if sort_key not in allowed_columns:
        raise ValueError("Cách sắp xếp không được hỗ trợ")

    statement = sql.SQL(
        "SELECT id, title, status FROM app_tasks "
        "ORDER BY {}, id LIMIT %s"
    ).format(sql.Identifier(allowed_columns[sort_key]))

    with conn.cursor() as cur:
        cur.execute(statement, (20,))
        return cur.fetchall()
```

Ở đây, `sql.SQL` nhận mẫu SQL do lập trình viên viết cố định; `sql.Identifier` xử lý tên cột từ bảng ánh xạ cho phép. Tham số `20` vẫn được truyền riêng. Khi sắp xếp theo tiêu đề, `id` làm khóa phụ để các hàng cùng tiêu đề có thứ tự xác định.

Không đưa một đoạn SQL tự do từ giao diện vào mẫu SQL. Nếu cần chọn chiều sắp xếp, ánh xạ lựa chọn hữu hạn sang các mảnh SQL cố định; không coi chiều sắp xếp là giá trị có thể thay bằng `%s`.

### Nếu dùng hệ quản trị quan hệ khác

Không cần viết lại toàn bộ lớp nghiệp vụ nếu ranh giới dữ liệu được tách tốt, nhưng không thể chỉ thay câu import:

| Lựa chọn | Ví dụ placeholder | Điểm cần kiểm tra lại |
| --- | --- | --- |
| PostgreSQL với Psycopg 3 | `%s` và dãy tham số | `RETURNING`, `TIMESTAMPTZ`, điều khiển giao dịch, API pool |
| SQLite với `sqlite3` trong thư viện chuẩn | `?` và dãy tham số | Khóa ghi, kiểu lưu trữ, thực thi khóa ngoại, vòng đời kết nối |
| Driver MySQL theo DB-API, tùy thư viện | Có thể là `%s` | Cú pháp lấy khóa sinh tự động, autocommit, mã lỗi, cách chọn database |

Ví dụ SQLite hoàn toàn trong bộ nhớ để nhìn thấy sự khác nhau về giao diện:

```python
import sqlite3

connection = sqlite3.connect(":memory:")
try:
    with connection:
        connection.execute(
            "CREATE TABLE demo_tasks (id INTEGER PRIMARY KEY, title TEXT NOT NULL)"
        )
        connection.execute(
            "INSERT INTO demo_tasks (title) VALUES (?)",
            ("Đọc tài liệu driver",),
        )
        row = connection.execute(
            "SELECT title FROM demo_tasks WHERE id = ?",
            (1,),
        ).fetchone()
        assert row == ("Đọc tài liệu driver",)
finally:
    connection.close()
```

Với `sqlite3`, `with connection:` quản lý giao dịch theo cấu hình của kết nối nhưng không tự đóng kết nối. Ví dụ vẫn có `close()` ở `finally`. Cơ sở dữ liệu `:memory:` của kết nối này biến mất khi đóng kết nối.

Bài học từ DB-API là mô hình kết nối, thực thi và đọc kết quả có nét chung. Tính di động của ứng dụng vẫn phụ thuộc cú pháp SQL, kiểu dữ liệu, khóa, ràng buộc, mức cô lập và hành vi cụ thể của driver.

## 8. Đưa lớp dữ liệu vào CLI, web và tác vụ nền

### Công cụ dòng lệnh

Một lệnh ngắn có thể mở kết nối một lần cho đơn vị công việc của nó rồi đóng lại. Mã lệnh nhận đối số, xác thực dữ liệu, gọi hàm nghiệp vụ và quyết định thông báo hoặc mã thoát. Hàm truy cập dữ liệu không nên tự in thông báo ra terminal.

Ví dụ điểm gọi tối thiểu:

```python
def main() -> None:
    with open_connection() as conn:
        task_id = create_task(conn, "Chuẩn bị gói phát hành thử")
    print(f"Đã lưu công việc {task_id}")


if __name__ == "__main__":
    main()
```

Một dòng lệnh chạy vòng lặp hàng nghìn bản ghi cần chọn kích thước lô và ranh giới giao dịch. Giao dịch cho từng hàng có thể tốn chi phí; một giao dịch rất lớn lại giữ tài nguyên lâu và khiến rollback nặng. Chọn lô dựa trên tính nguyên tử mà nghiệp vụ thực sự cần.

### Dịch vụ web đồng bộ và bất đồng bộ

Trong WSGI hoặc bộ xử lý đồng bộ, có thể dùng driver đồng bộ. Khi số yêu cầu tăng, pool giúp tránh mở kết nối mới cho mỗi truy vấn.

Trong ASGI, không gọi trực tiếp mã truy vấn đồng bộ từ một coroutine chạy trên event loop nếu thao tác đó có thể chặn vòng lặp. Chọn một trong hai hướng có chủ đích:

- Dùng API bất đồng bộ và pool bất đồng bộ của driver, rồi `await` các thao tác.
- Chạy lớp dữ liệu đồng bộ qua cơ chế thực thi công việc chặn mà framework hỗ trợ, với giới hạn đồng thời phù hợp.

Chỉ thêm `async def` vào hàm có `conn.cursor().execute()` đồng bộ không làm thao tác cơ sở dữ liệu thành bất đồng bộ.

Mỗi yêu cầu cần phạm vi mượn kết nối và giao dịch riêng. Không tạo một biến kết nối toàn cục rồi chia sẻ nó như các phiên độc lập giữa nhiều yêu cầu. Mở pool trong vòng đời tiến trình phục vụ, không mang kết nối đã mở từ trước qua bước fork worker. Đóng pool khi tiến trình dừng.

Nếu có 2 bản sao dịch vụ, mỗi bản sao có 3 worker và mỗi worker có pool tối đa 4 kết nối, riêng dịch vụ web có thể chiếm đến `2 × 3 × 4 = 24` kết nối. Còn phải dành chỗ cho worker nền, migration và vận hành. Tăng số worker mà không xét tổng pool có thể làm cạn giới hạn kết nối của máy chủ.

### Tác vụ nền và hành động bên ngoài

Worker nền quản lý kết nối trong vòng đời tiến trình của chính nó, không tái sử dụng một đối tượng kết nối được chuyển từ tiến trình web. Khi nhận lại cùng một công việc sau sự cố, cần quy tắc chống thực hiện trùng phù hợp với nghiệp vụ.

Không giữ giao dịch cơ sở dữ liệu mở trong lúc gửi email hoặc gọi HTTP rồi cho rằng hai hệ thống sẽ cùng commit. Nếu cần phối hợp chắc chắn việc lưu dữ liệu và phát tác vụ, thiết kế cơ chế như outbox và consumer có tính chống lặp. Giao dịch PostgreSQL riêng lẻ không bao trùm một dịch vụ ngoài.

## 9. Lỗi, quan sát và kiểm thử

### Phân loại lỗi thay vì bắt mọi thứ như nhau

| Nhóm vấn đề | Hướng xử lý |
| --- | --- |
| Thiếu biến cấu hình hoặc sai kiểu dữ liệu đầu vào | Báo lỗi cấu hình hay lỗi xác thực trước khi thao tác SQL |
| Không thiết lập được kết nối | Kiểm tra dịch vụ cục bộ, cổng, cơ sở dữ liệu, vai trò và cơ chế xác thực được cấp |
| Vi phạm ràng buộc dữ liệu | Rollback; ánh xạ lỗi phù hợp sang kết quả nghiệp vụ, không thử lại vô hạn |
| SQL hoặc tên cột không đúng | Sửa mã hoặc migration; retry không chữa được lỗi cấu trúc |
| Hết thời gian, deadlock hoặc lỗi tuần tự hóa | Rollback; chỉ retry toàn giao dịch khi đã xác định thao tác có thể thử lại an toàn |
| Mất kết nối lúc commit | Có thể chưa biết chắc giao dịch đã được lưu; cần đối chiếu bằng định danh thao tác trước khi thực hiện lại |

Một số lớp lỗi của Psycopg như `OperationalError`, `IntegrityError` và các lớp trong `psycopg.errors` giúp phân loại. Không giả định mọi `OperationalError` đều tạm thời. Có thể dùng `sqlstate` để nhận diện loại lỗi thay vì so khớp toàn bộ thông báo văn bản.

Ví dụ ghi log ở ngoài phạm vi giao dịch:

```python
import logging

logger = logging.getLogger(__name__)


def create_task_for_cli(title: str) -> int:
    try:
        with open_connection() as conn:
            task_id = create_task(conn, title)
        return task_id
    except psycopg.Error as exc:
        logger.warning(
            "database_operation_failed",
            extra={
                "operation": "create_task",
                "sqlstate": exc.sqlstate,
                "error_type": type(exc).__name__,
            },
        )
        raise
```

Khi mã vào nhánh `except`, context manager đã có cơ hội rollback và đóng kết nối. Ví dụ chỉ ghi tên thao tác, loại lỗi và mã trạng thái; không ghi tiêu đề công việc, tham số SQL, mật khẩu, DSN đầy đủ hay thông báo cơ sở dữ liệu chưa được lọc. Lớp giao diện quyết định thông báo an toàn cho người dùng và mã thoát hoặc trạng thái HTTP, không trả nguyên ngoại lệ cho phía gọi.

Các chỉ số hữu ích gồm thời gian truy vấn theo tên thao tác, thời gian chờ pool, số kết nối đang được mượn, số giao dịch lỗi và số lần hết thời gian. Không dùng nội dung dữ liệu làm nhãn chỉ số.

### Tách kiểm thử đơn vị và kiểm thử tích hợp

Kiểm thử đơn vị phù hợp với chuẩn hóa tiêu đề, kiểm tra giới hạn và cách lớp nghiệp vụ xử lý kết quả. Đối tượng giả lập không chứng minh SQL hợp lệ hoặc giao dịch hoạt động đúng trên PostgreSQL.

Kiểm thử tích hợp cần PostgreSQL thực hành riêng có schema tương ứng, không dùng cơ sở dữ liệu phục vụ người dùng. SQLite trong bộ nhớ hữu ích cho ví dụ cục bộ nhưng không thay thế kiểm thử các đặc tính riêng của PostgreSQL.

Ví dụ kiểm thử đơn vị sau dùng một cursor giả lập để kiểm tra hợp đồng gọi driver, không kết nối cơ sở dữ liệu. Nó gọi `complete_task` đã định nghĩa ở trên:

```python
from unittest.mock import MagicMock


def test_complete_task_driver_calls() -> None:
    conn = MagicMock()
    cur = conn.cursor.return_value.__enter__.return_value
    cur.fetchone.side_effect = [{"id": 51}, None]

    assert complete_task(conn, 51) is True
    assert complete_task(conn, 51) is False
    calls = cur.execute.call_args_list
    assert len(calls) == 3  # UPDATE, INSERT sự kiện, UPDATE.
    assert calls[0].args[1] == ("done", 51, "pending")
    assert calls[1].args[1] == (51, "completed")
    assert calls[2].args[1] == ("done", 51, "pending")
    conn.commit.assert_not_called()
    conn.close.assert_not_called()
```

Fixture tự cấp hai kết quả `fetchone`; nó không chứng minh trạng thái thật đã đổi hoặc thao tác lặp là an toàn trên máy chủ. Một kiểm thử tích hợp được cấp phép riêng phải kiểm tra trạng thái `done`, đúng một sự kiện cho công việc, và kết quả `True` rồi `False` khi gọi lại. Các hàm bên trong phải giữ hợp đồng không tự commit hoặc đóng kết nối; kiểm thử tự dọn dữ liệu và không commit bản ghi thử ngoài chủ đích.

Cần thêm ca kiểm thử lỗi để xác nhận cập nhật trạng thái và ghi sự kiện không bị lưu một nửa. Trong cơ sở dữ liệu thử cô lập, có thể cho lớp ghi sự kiện báo lỗi có kiểm soát; ngoại lệ phải thoát khỏi ranh giới giao dịch. Sau rollback, dùng một truy vấn kiểm tra mới để xác nhận trạng thái trước đó còn nguyên. Mock chỉ kiểm tra việc gọi rollback, không chứng minh tính nguyên tử của PostgreSQL.

Không kiểm tra khóa sinh tự động phải liên tiếp. Sequence của PostgreSQL có thể tăng dù giao dịch bị rollback. Rollback dữ liệu thử không đồng nghĩa khôi phục mọi bộ đếm hoặc mọi tác động ngoài cơ sở dữ liệu.

## Sản phẩm mẫu: luồng công việc với driver giả lập

**Bối cảnh và đầu vào:** Một CLI nhận tiêu đề `Viết kiểm thử lớp dữ liệu`. Fixture cấp khóa `41` cho lệnh tạo, trả lại khóa đó cho lần hoàn thành đầu và trả `None` cho lần gọi lặp. CLI chỉ công bố kết quả sau khi đơn vị công việc hoàn tất. Nhánh ngoại lệ dùng công việc giả lập `52`, với lỗi có kiểm soát ở bước ghi sự kiện.

Đoạn mã dưới đây là một chương trình độc lập, chỉ dùng thư viện chuẩn. Nó không import Psycopg, không tạo máy chủ hay mở kết nối. Các chuỗi SQL và dãy tham số được kiểm tra như hai đối số riêng; mock không thực thi hoặc phân tích SQL.

```python
from contextlib import contextmanager
from unittest.mock import MagicMock, call


CREATE_SQL = "INSERT INTO app_tasks (title) VALUES (%s) RETURNING id"
COMPLETE_SQL = (
    "UPDATE app_tasks SET status = %s "
    "WHERE id = %s AND status = %s RETURNING id"
)
EVENT_SQL = (
    "INSERT INTO app_task_events (task_id, event_type) VALUES (%s, %s)"
)


def create_task(conn, title):
    if not isinstance(title, str) or not 1 <= len(title.strip()) <= 200:
        raise ValueError("title phải là chuỗi có từ 1 đến 200 ký tự")
    with conn.cursor() as cur:
        cur.execute(CREATE_SQL, (title.strip(),))
        row = cur.fetchone()
    if row is None:
        raise RuntimeError("Không nhận được id của công việc mới")
    return row["id"]


def complete_task(conn, task_id):
    if type(task_id) is not int or task_id <= 0:
        raise ValueError("task_id phải là số nguyên dương")
    with conn.cursor() as cur:
        cur.execute(COMPLETE_SQL, ("done", task_id, "pending"))
        row = cur.fetchone()
        if row is None:
            return False
        cur.execute(EVENT_SQL, (row["id"], "completed"))
    return True


@contextmanager
def unit_of_work(conn):
    # Hợp đồng: kết nối riêng, chưa đóng, không bật autocommit; không phải pool.
    try:
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


def main():
    conn = MagicMock()
    cur = conn.cursor.return_value.__enter__.return_value
    cur.fetchone.side_effect = [{"id": 41}, {"id": 41}, None]
    with unit_of_work(conn):
        task_id = create_task(conn, "Viết kiểm thử lớp dữ liệu")
        changed = complete_task(conn, task_id)
        repeated = complete_task(conn, task_id)

    assert (task_id, changed, repeated) == (41, True, False)
    assert cur.execute.call_args_list == [
        call(CREATE_SQL, ("Viết kiểm thử lớp dữ liệu",)),
        call(COMPLETE_SQL, ("done", 41, "pending")),
        call(EVENT_SQL, (41, "completed")),
        call(COMPLETE_SQL, ("done", 41, "pending")),
    ]
    conn.commit.assert_called_once_with()
    conn.rollback.assert_not_called()
    conn.close.assert_called_once_with()
    print("task=41; changed=True; repeated=False; outcome=commit")

    failed = MagicMock()
    failed_cur = failed.cursor.return_value.__enter__.return_value
    failed_cur.fetchone.return_value = {"id": 52}
    failed_cur.execute.side_effect = [None, RuntimeError("fixture: lỗi sự kiện")]
    try:
        with unit_of_work(failed):
            complete_task(failed, 52)
    except RuntimeError as exc:
        assert str(exc) == "fixture: lỗi sự kiện"
    else:
        raise AssertionError("Fixture phải báo lỗi ghi sự kiện")
    failed.commit.assert_not_called()
    failed.rollback.assert_called_once_with()
    failed.close.assert_called_once_with()
    print("task=52; outcome=rollback; closed=True")


if __name__ == "__main__":
    main()
```

**Đầu ra kỳ vọng** khi các kiểm tra hợp đồng đều đạt:

```text
task=41; changed=True; repeated=False; outcome=commit
task=52; outcome=rollback; closed=True
```

Các quyết định thiết kế:

1. **SQL cố định, dữ liệu truyền riêng:** So sánh toàn bộ `call_args_list` phát hiện sai thứ tự tham số hoặc truyền thiếu tuple. Đây là kiểm tra hợp đồng gọi, không phải kiểm tra cú pháp trên máy chủ.
2. **Lớp ngoài sở hữu giao dịch:** `create_task` và `complete_task` không tự commit, nên tạo công việc và ghi sự kiện có thể thuộc cùng đơn vị công việc. Ví dụ dùng context manager tường minh để nhìn rõ commit, rollback và close; với Psycopg 3 có thể dùng context manager kết nối như mục 6, không lồng thêm hai cơ chế quản lý trùng nhau.
3. **Kết quả biên là một phần hợp đồng:** `None` từ câu UPDATE có `RETURNING` trả `False` và bỏ qua bước ghi sự kiện. Fixture xác nhận đường đi này, còn tính đúng đắn khi nhiều phiên chạy đồng thời cần kiểm thử tích hợp riêng.
4. **Lỗi được chuyển ra ngoài:** Lỗi fixture ở bước ghi sự kiện khiến lớp ngoài gọi rollback và close, không báo hoàn thành. Nếu driver thật mất kết nối khi commit, kết quả có thể chưa xác định; gọi rollback không chứng minh lần commit trước chưa thành công, và không được tự động lặp lại thao tác.

Trong mẫu này, các phương thức dọn tài nguyên của mock luôn thành công. Adapter thực tế cần ghi nhận riêng lỗi rollback hoặc close mà không làm mất dấu lỗi ban đầu. Không suy ra độ bền dữ liệu, khóa ngoại, mức cô lập hay tính nguyên tử thật từ một mock đã được lập trình trước kết quả.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Dùng phép định dạng Python để điền giá trị vào SQL | Dữ liệu bị trộn với cấu trúc truy vấn, bỏ qua cơ chế chuyển kiểu và binding | Giữ SQL cố định và truyền tuple ở đối số thứ hai của `execute`; kiểm tra hai đối số bằng mock với dữ liệu bình thường |
| Tham số đơn là chuỗi, placeholder có dấu nháy hoặc dùng `%d` | Nhầm placeholder với định dạng chuỗi; driver nhận sai dạng tham số hoặc câu lệnh không hợp lệ | Dùng `%s` không có nháy và tuple một phần tử như `("pending",)`; để driver nhận giá trị đúng kiểu |
| Dùng placeholder cho tên cột sắp xếp | Giá trị và định danh có vai trò khác nhau; truy vấn không sắp xếp theo cột mong muốn | Ánh xạ khóa hữu hạn sang tên cột được phép rồi dùng `sql.Identifier`; tham số giá trị vẫn truyền riêng |
| Hàm dữ liệu commit ngay sau từng câu SQL | Phá ranh giới nghiệp vụ; trạng thái và sự kiện có thể được lưu tách rời | Truyền chung `conn`, bỏ commit trong hàm dữ liệu, đặt commit tại một đơn vị công việc bao trùm cả hai bước |
| Bắt lỗi SQL bên trong rồi tiếp tục cùng giao dịch | Giao dịch PostgreSQL đã lỗi nên các câu tiếp theo bị từ chối | Để ngoại lệ thoát ra cho lớp ngoài rollback; chỉ dùng savepoint nếu nghiệp vụ thực sự cần phục hồi một phần |
| Chia sẻ kết nối toàn cục hoặc quên trả kết nối | Các yêu cầu dùng chung trạng thái giao dịch, hoặc tài nguyên bị giữ lâu làm cạn pool | Cấp phạm vi kết nối riêng cho mỗi đơn vị công việc; luôn đóng hoặc trả pool bằng đúng context manager |
| Cho rằng mock đạt thì SQL và rollback thật cũng đạt | Fixture chỉ trả dữ liệu đã định trước, không có máy chủ hay ràng buộc thật | Tách bộ kiểm thử hợp đồng mock khỏi kiểm thử tích hợp có schema tương ứng; kiểm tra trạng thái sau rollback bằng giao dịch quan sát mới |

## Bài thực hành

Các bài độc lập, chỉ dùng dữ liệu thường và mock mới cho mỗi bài. Dùng các hàm đã trình bày; không cần thông tin kết nối. Bài 1–4 có thể dùng `unit_of_work` của sản phẩm mẫu. Các khẳng định về commit/rollback ở đây chỉ là số lần gọi phương thức trên fixture.

1. **Tạo và chuẩn hóa:** Đầu vào gồm hai tiêu đề ` Đọc tài liệu driver ` và `Viết kiểm thử lớp dữ liệu`; `fetchone.side_effect` là `[{"id": 41}, {"id": 42}]`. Tạo cả hai trong một đơn vị công việc. Đầu ra cần có hai khóa `41, 42`, hai lần `INSERT` nhận tiêu đề đã bỏ khoảng trắng ngoài, một commit, một close và không rollback.
2. **Đọc có giới hạn:** Dùng `list_tasks` ở mục 5 với mock mới. Fixture `fetchall` trả hai dictionary theo thứ tự khóa `42, 41`, tiêu đề tương ứng `Viết kiểm thử lớp dữ liệu`, `Đọc tài liệu driver`; đều có `status="pending"` và `created_at=datetime(2025, 1, 1, tzinfo=timezone.utc)` với hai tên được import từ `datetime`. Gọi với `limit=10`; đầu ra phải giữ nguyên hai hàng, SQL có `ORDER BY id DESC`, tham số là `("pending", 10)`. Thử độc lập `limit=0` và xác nhận báo `ValueError` trước khi tạo cursor.
3. **Nhánh không đổi trạng thái:** Công việc giả lập `51` có `fetchone.side_effect = [{"id": 51}, None]`. Hoàn thành hai lần trong cùng một đơn vị công việc. Đầu ra cần là `True, False`, ba lần execute theo thứ tự `UPDATE, INSERT sự kiện, UPDATE`, đúng một tuple `(51, "completed")` và chỉ một commit.
4. **Ngoại lệ nghiệp vụ:** Fixture tạo công việc `61` với tiêu đề `Kiểm tra rollback`. Sau `create_task`, chủ động báo `ValueError("fixture: hủy thao tác")` bên trong đơn vị công việc và bắt lỗi ở ngoài. Đầu ra cần có một rollback, một close, không commit, đồng thời ngoại lệ vẫn đến lớp gọi. Nêu thêm vì sao các kiểm tra này chưa chứng minh bản ghi không tồn tại trên PostgreSQL.
5. **Thiết kế chuyển driver:** Một CLI nhỏ chỉ dùng SQLite trong bộ nhớ, không có máy chủ, cần lưu công việc và sự kiện cùng giao dịch rồi đóng kết nối. Đầu vào là thiết kế hai bảng và ba hàm ở mục 3–5. Lập bảng ít nhất sáu điểm cần rà soát khi chuyển từ Psycopg: placeholder, khóa tự sinh, kiểu thời gian, khóa ngoại, đồng thời và vòng đời giao dịch/kết nối. Đề xuất một phép kiểm tra thất bại giữa hai bước để xác nhận không lưu dở dang; phân biệt thứ gì mock kiểm tra được và thứ gì cần driver thật trong bộ nhớ.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Thiết lập cursor mock rồi gọi hai lần `create_task` trong `with unit_of_work(conn)`. Hai đối số tham số cần lần lượt là `("Đọc tài liệu driver",)` và `("Viết kiểm thử lớp dữ liệu",)`; kết quả là `41, 42`. Dùng `assert_called_once_with` cho commit/close và `assert_not_called` cho rollback. Chỉ lớp ngoài kết thúc giao dịch nên không có hai commit cho hai lần tạo.
2. Đặt `cur.fetchall.return_value = fixture_rows`; `list_tasks(conn, limit=10)` phải trả chính nội dung đó và đối số thứ hai của `execute` bằng `("pending", 10)`. Có thể chuẩn hóa khoảng trắng của SQL bằng `" ".join(statement.split())` để kiểm tra mệnh đề sắp xếp mà không phụ thuộc xuống dòng. Với một mock mới cho `limit=0`, bắt `ValueError` và kiểm tra `conn.cursor.assert_not_called()`, vì xác thực giới hạn diễn ra trước I/O. Mock không tự sắp xếp dữ liệu hoặc áp dụng LIMIT như máy chủ.
3. Dãy kết quả `fetchone` cho hai `UPDATE` dẫn tới `True` rồi `False`. Kiểm tra ba lời gọi execute và tham số lần lượt `("done", 51, "pending")`, `(51, "completed")`, `("done", 51, "pending")`; nhánh `None` không có `INSERT`. Một commit nằm ngoài cả hai lần gọi. Trên cơ sở dữ liệu thật, còn phải kiểm tra chỉ một hàng sự kiện cho mô hình hai trạng thái, không suy điều đó từ dữ liệu trả về giả lập.
4. Để `ValueError` thoát khỏi `with unit_of_work(conn)` rồi mới bắt. Kiểm tra `rollback.assert_called_once_with()`, `close.assert_called_once_with()` và `commit.assert_not_called()`; hàm dữ liệu không được nuốt lỗi hay tự commit. Mock không lưu bảng nào, nên không thể chứng minh trạng thái sau rollback. Kiểm thử tích hợp riêng phải quan sát bằng giao dịch mới rằng lần tạo không được lưu; nhìn thấy dữ liệu trên chính kết nối đang ghi cũng không chứng minh đã commit.
5. Một bảng đối chiếu đạt yêu cầu:

   | Điểm rà soát | Quyết định cho SQLite trong bộ nhớ |
   | --- | --- |
   | Placeholder | Đổi `%s` thành `?`, giữ dãy tham số riêng |
   | Khóa tự sinh | Chọn `INTEGER PRIMARY KEY`; lấy khóa theo API đã chọn, ví dụ `cursor.lastrowid` sau INSERT đơn phù hợp |
   | Thời điểm | Quy ước biểu diễn rõ, ví dụ văn bản ISO 8601 UTC; không giả định có hành vi `TIMESTAMPTZ` giống PostgreSQL |
   | Khóa ngoại | Bật và kiểm chứng `PRAGMA foreign_keys = ON` trên từng kết nối, trước giao dịch |
   | Đồng thời | Xem lại giới hạn ghi và cách chia sẻ dữ liệu; không giả định các kết nối `:memory:` độc lập nhìn thấy cùng bảng |
   | Giao dịch và đóng | Chọn cấu hình giao dịch rõ ràng cho phiên bản Python dùng; `with connection` không đóng kết nối, cần `finally: connection.close()` |

   Với `sqlite3.connect(":memory:")` mặc định và hai bảng đã khởi tạo, có thể tạo công việc pending rồi commit dữ liệu nền. Trong khối giao dịch kế tiếp, đổi trạng thái và chủ động báo một ngoại lệ ứng dụng trước khi ghi sự kiện; bắt lỗi bên ngoài, truy vấn lại để xác nhận còn `pending` và không có sự kiện, sau đó đóng kết nối. Kiểm tra trên cùng kết nối sau khi đã kết thúc khối rollback, vì đóng kết nối này sẽ xóa database trong bộ nhớ. Mock kiểm tra được thứ tự gọi và việc truyền tham số; driver SQLite trong bộ nhớ mới kiểm tra được SQL, khóa ngoại và rollback của SQLite, không thay kiểm thử đặc tính riêng của PostgreSQL.

</details>

## Câu hỏi tự kiểm tra

1. Driver, cursor và giao dịch có thể thay thế vai trò cho nhau không? Vì sao đóng cursor chưa đủ để kết thúc đơn vị công việc?
2. Vì sao một giá trị số vẫn dùng `%s`, và tuple một phần tử phải có dấu phẩy khi dùng Psycopg?
3. Khi nào dùng tham số giá trị, khi nào cần `sql.Identifier` và danh sách cho phép?
4. Điều gì xảy ra nếu chỉ đọc bằng SELECT rồi chờ người dùng nhập liệu trên kết nối mặc định của Psycopg?
5. Có nên tự động gọi lại thao tác tạo công việc khi mất kết nối trong lúc commit không? Cần kiểm chứng điều gì trước?
6. Thêm `async def` quanh truy vấn đồng bộ có đủ cho ASGI không? Vì sao?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không. Driver trao đổi với hệ quản trị, cursor thực thi và đọc kết quả, giao dịch nhóm thay đổi; đóng cursor chỉ giải phóng cursor. Lớp sở hữu kết nối còn phải kết thúc giao dịch và đóng hoặc trả kết nối đúng cách.
2. `%s` là marker do driver hiểu, không phải định dạng số của Python; driver thích nghi kiểu từ giá trị thật. `("pending",)` là tuple một phần tử, còn chỉ đặt một chuỗi trong ngoặc không tạo tuple, nên có thể làm sai dạng đối số.
3. Tham số dùng cho dữ liệu như trạng thái hoặc giới hạn. Tên cột thuộc cấu trúc SQL, vì thế cần lựa chọn hữu hạn và `Identifier` để tạo định danh đúng; việc đặt tên cột vào tuple không biến nó thành tên cột của truy vấn.
4. SELECT cũng có thể mở giao dịch. Chờ nhập liệu trong phạm vi đó giữ giao dịch và tài nguyên lâu không cần thiết; hoàn tất phần đọc rồi kết thúc giao dịch trước khi chờ tương tác tiếp theo.
5. Không tự động lặp lại. Commit có thể đã thành công nhưng phản hồi bị mất; kiểm tra lại theo định danh thao tác hoặc kết quả nghiệp vụ trước, nếu không có thể tạo dữ liệu trùng. Rollback trên kết nối đã mất không giải quyết được sự không chắc chắn này.
6. Không. Lời gọi đồng bộ vẫn chặn event loop dù nằm trong hàm coroutine; dùng driver bất đồng bộ thật với `await`, hoặc cơ chế chạy công việc chặn có giới hạn do framework hỗ trợ.

</details>

## Checklist trước khi xuất bản

- [ ] Cấu hình và thông tin xác thực nằm ngoài mã nghiệp vụ; bản mẫu không chứa địa chỉ máy chủ hay bí mật.
- [ ] Mọi giá trị động được truyền riêng qua tham số của `execute`, đúng placeholder của driver.
- [ ] Tham số đơn dùng dãy hợp lệ; không có dấu nháy quanh placeholder và không đổi `%s` thành `%d` cho số.
- [ ] Tên bảng, cột hoặc chiều sắp xếp động chỉ nhận lựa chọn hữu hạn và dùng công cụ ghép SQL phù hợp.
- [ ] Tạo công việc, đổi trạng thái và ghi sự kiện tuân thủ ranh giới nguyên tử đã chọn; hàm dữ liệu không tự commit.
- [ ] Nhánh không tìm thấy hoặc đã hoàn thành trả kết quả quy định, không tự ghi thêm sự kiện.
- [ ] Nhánh ngoại lệ truyền lỗi ra ngoài; rollback và đóng hoặc trả kết nối được kiểm tra đúng hợp đồng.
- [ ] Danh sách có giới hạn 1–100 và thứ tự rõ ràng; dữ liệu không hợp lệ bị chặn trước khi tạo cursor.
- [ ] Log chỉ có thông tin vận hành cần thiết; không có tham số dữ liệu, mật khẩu hay chuỗi kết nối đầy đủ.
- [ ] Mock kiểm tra lời gọi không bị trình bày như bằng chứng SQL, ràng buộc hoặc giao dịch trên máy chủ đã đúng.
- [ ] Adapter web dùng cơ chế đồng bộ/bất đồng bộ phù hợp; tổng giới hạn pool tính cả worker và bản sao dịch vụ.
- [ ] Mất phản hồi khi commit được coi là kết quả chưa xác định, không retry mù thao tác ghi.

## Tổng kết

Tích hợp qua driver có ba ranh giới cần thiết kế rõ: dữ liệu được truyền riêng khỏi SQL, tài nguyên được mở và trả đúng vòng đời, các thay đổi liên quan nằm trong cùng giao dịch. Với Psycopg 3, cursor dùng để thực thi và đọc kết quả, kết nối quyết định trạng thái giao dịch, còn lớp gọi quyết định khi nào một thao tác nghiệp vụ hoàn tất.

Khi đưa ứng dụng Python từ CLI lên WSGI, ASGI hoặc worker nền, giữ nguyên các hàm dữ liệu nhỏ và hợp đồng giao dịch rõ ràng. Điều chỉnh cách cấp kết nối, giới hạn đồng thời, thời gian chờ, xử lý lỗi và kiểm thử theo môi trường, thay vì để mỗi câu truy vấn tự quản lý mọi thứ.

## Tài liệu tham khảo

- [Psycopg 3 — Passing parameters to SQL queries](https://www.psycopg.org/psycopg3/docs/basic/params.html): Tra cách truyền tham số riêng, tuple một phần tử và phân biệt giá trị với định danh SQL.
- [Psycopg 3 — Transactions management](https://www.psycopg.org/psycopg3/docs/basic/transactions.html): Tra hành vi giao dịch mặc định, context manager, autocommit và trạng thái cần rollback.
- [PEP 249 — Python Database API Specification v2.0](https://peps.python.org/pep-0249/): Tra hợp đồng connection/cursor, `paramstyle`, nhóm ngoại lệ và giới hạn tính di động giữa driver.
- [Python — sqlite3](https://docs.python.org/3/library/sqlite3.html): Tra placeholder, điều khiển giao dịch, cơ sở dữ liệu trong bộ nhớ và trách nhiệm đóng kết nối khi so sánh với Psycopg.
