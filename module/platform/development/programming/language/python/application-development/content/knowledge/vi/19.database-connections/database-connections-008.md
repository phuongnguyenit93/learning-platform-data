# Thiết kế khóa, quan hệ, ràng buộc và chỉ mục cho truy vấn

> **Trọng tâm bài học:** Thiết kế khóa, quan hệ và ràng buộc để mọi đường ghi của ứng dụng Python đều giữ đúng quy tắc dữ liệu. **Nguyên tắc cốt lõi:** Tách tính toàn vẹn khỏi tối ưu truy vấn; chọn chỉ mục theo điều kiện lọc, phép nối và thứ tự thực tế, rồi kiểm chứng bằng kế hoạch truy vấn thay vì suy đoán.

## Mục tiêu học tập

- Phân biệt khóa chính kỹ thuật với khóa duy nhất nghiệp vụ và chọn khóa ghép cho bảng liên kết.
- Thiết kế khóa ngoại ghép để người nhận việc phải thuộc đúng dự án, kể cả trường hợp việc chưa giao.
- Kết hợp `NOT NULL`, `UNIQUE`, `CHECK` và khóa ngoại để bảo vệ từng bất biến dữ liệu.
- Đề xuất thứ tự cột chỉ mục từ `WHERE`, `JOIN`, `ORDER BY` và kiểm tra bằng `EXPLAIN QUERY PLAN`.
- Xây dựng ca thử hợp lệ, ca bị từ chối và checklist thay đổi lược đồ an toàn trên fixture riêng.

## 1. Bắt đầu từ quy tắc nghiệp vụ và hình dạng truy vấn

Một ứng dụng Python có thể mở kết nối và thực hiện câu SQL chính xác nhưng vẫn lưu dữ liệu sai: hai công việc trùng số trong cùng dự án, người không thuộc dự án được giao việc, hoặc công việc đã hoàn thành nhưng không có thời điểm kết thúc. Ngược lại, một lược đồ đúng về dữ liệu vẫn có thể chậm nếu truy vấn thường xuyên phải đọc toàn bộ bảng rồi sắp xếp.

Thiết kế cơ sở dữ liệu vì vậy phải trả lời đồng thời hai câu hỏi:

- **Điều gì luôn phải đúng sau mỗi giao dịch?** Khóa và ràng buộc bảo vệ các điều kiện đó.
- **Ứng dụng thường tìm dữ liệu theo cách nào?** Quan hệ và chỉ mục hỗ trợ các đường truy cập đó.

Bài này dùng một ứng dụng quản lý công việc theo dự án để nối hai câu hỏi trên. Ví dụ sử dụng thư viện chuẩn `sqlite3` và cơ sở dữ liệu SQLite trong bộ nhớ, không cần máy chủ, tài khoản hay dữ liệu thật. Các nguyên tắc được liên hệ với ứng dụng dòng lệnh, API và tác vụ nền Python; cú pháp hoặc hành vi riêng của hệ quản trị khác cần được đối chiếu trước khi áp dụng.

Giả sử ứng dụng có các yêu cầu sau:

1. Mỗi dự án và mỗi người dùng có một định danh ổn định.
2. Một người có thể tham gia nhiều dự án; một dự án có nhiều người tham gia.
3. Công việc thuộc đúng một dự án, có số thứ tự riêng trong dự án đó. Hai dự án khác nhau được phép cùng có công việc số `1`.
4. Công việc có thể chưa được giao. Nếu đã giao thì người nhận phải là thành viên của chính dự án đó.
5. Trạng thái là `todo`, `doing` hoặc `done`; độ ưu tiên là số nguyên từ `0` đến `3` ở phía ứng dụng.
6. Công việc `done` phải có thời điểm kết thúc; hai trạng thái còn lại không có thời điểm kết thúc.
7. Không tự động xóa dự án, người dùng hay tư cách thành viên nếu vẫn còn dữ liệu phụ thuộc cần giữ lại.

Các truy vấn quan trọng cũng phải được ghi ra trước khi chọn chỉ mục:

| Nhu cầu | Điều kiện lọc hoặc nối | Thứ tự, giới hạn | Hệ quả thiết kế |
| --- | --- | --- | --- |
| Mở công việc qua số trong dự án | `project_id`, `task_no` | Tối đa một dòng | Cần khóa duy nhất trên cặp này |
| Liệt kê việc theo trạng thái | `project_id`, `status` | `created_at DESC, id DESC`, lấy một trang | Cân nhắc chỉ mục ghép khớp cả lọc lẫn thứ tự |
| Xem các dự án một người tham gia | `project_member.user_id` | Nối sang `project` | Cần đường truy cập bắt đầu bằng `user_id` |
| Tìm việc của một thành viên trong dự án | `project_id`, `assignee_id` | Tùy màn hình | Cân nhắc chỉ mục ghép riêng |
| Hiển thị người nhận việc, kể cả việc chưa giao | `task.assignee_id = app_user.id` | Không được làm mất việc chưa giao | Dùng `LEFT JOIN` đúng mục đích |

Không cần tạo chỉ mục cho mọi tổ hợp có thể tưởng tượng. Trước hết chọn các truy vấn có tần suất cao, độ trễ quan trọng hoặc khối lượng dữ liệu lớn. Sau đó đo trên dữ liệu đại diện.

```mermaid
flowchart TD
    A["CLI, API hoặc worker nhận dữ liệu"] --> B["Xác minh kiểu đầu vào và quyền"]
    B --> C["Giao dịch ghi dùng tham số SQL"]
    C --> D{"Khóa và ràng buộc hợp lệ?"}
    D -->|Không| E["Rollback rồi báo lỗi nghiệp vụ"]
    D -->|Có| F["Commit dữ liệu hợp lệ"]
    F --> G["Đọc bằng bộ lọc và thứ tự đã xác định"]
    G --> H["Đối chiếu kế hoạch truy vấn với chỉ mục"]
```

Ràng buộc là hàng rào chung tại bước ghi; kế hoạch truy vấn là bằng chứng cho đường đọc. Nhánh lỗi không được tiếp tục như thể giao dịch đã thành công.

## 2. Chọn khóa: định danh kỹ thuật khác với tính duy nhất nghiệp vụ

### 2.1. Khóa chính và khóa ứng viên

**Khóa ứng viên** là một cột hoặc tập cột đủ để nhận diện duy nhất một dòng và không chứa cột thừa cho việc nhận diện đó. Chọn một khóa ứng viên làm **khóa chính**; các quy tắc duy nhất còn lại được thể hiện bằng ràng buộc `UNIQUE` kết hợp với `NOT NULL` khi giá trị bắt buộc phải có.

Trong ví dụ:

- `project.id`, `app_user.id`, `task.id` là khóa chính kỹ thuật.
- `project.code` là mã dự án duy nhất mà nghiệp vụ sử dụng.
- `(task.project_id, task.task_no)` là khóa duy nhất nghiệp vụ của công việc.
- `(project_member.project_id, project_member.user_id)` là khóa chính ghép của tư cách thành viên.

Dùng `task.id` không thay thế được `UNIQUE(project_id, task_no)`. Hai dòng có `id` khác nhau vẫn có thể mang cùng số công việc trong một dự án nếu thiếu ràng buộc thứ hai.

### 2.2. Khóa tự nhiên hay khóa thay thế?

Mã dự án, email hoặc số giấy tờ có vẻ thuận tiện để làm khóa chính nhưng có thể đổi theo nghiệp vụ. Khi các bảng con tham chiếu đến chúng, việc đổi giá trị sẽ lan sang nhiều nơi. Một khóa kỹ thuật ổn định giúp tách định danh khỏi thuộc tính có thể chỉnh sửa.

Tuy nhiên, khóa thay thế cũng có chi phí: cần thêm cột, vẫn phải tạo khóa duy nhất nghiệp vụ, và không tự ngăn trùng dữ liệu. Không nên thêm `id` chỉ theo thói quen vào bảng liên kết chỉ có một dòng cho mỗi cặp dự án–người dùng. Khóa ghép đã diễn đạt đúng danh tính của dòng đó.

Trong SQLite, khai báo chính xác `INTEGER PRIMARY KEY` có hành vi đặc biệt gắn với `rowid` của bảng thông thường. Không cần thêm `AUTOINCREMENT` chỉ để nhận số định danh khi chèn. Không coi các số này là dãy liên tục, số thứ tự hiển thị cho khách hàng, hoặc bằng chứng rằng không có dòng nào bị xóa. Nếu dùng UUID hay kiểu số khác ở một hệ quản trị khác, hãy cân nhắc cách sinh khóa, kích thước chỉ mục và tính ổn định của định danh.

### 2.3. Tính duy nhất phụ thuộc vào cách so sánh

`UNIQUE` áp dụng theo quy tắc so sánh của cột và hệ quản trị, không theo suy nghĩ của người dùng. Cần quyết định rõ:

- Mã `CORE` và `core` có phải cùng một dự án không?
- Khoảng trắng ở đầu hoặc cuối có được phép không?
- Email dùng để đăng nhập được chuẩn hóa theo hợp đồng nào?
- Giá trị thiếu được biểu diễn bằng `NULL` hay chuỗi rỗng?

Ví dụ dùng `email_key` để nhấn mạnh đây là khóa email đã được ứng dụng xử lý theo quy tắc định trước, không phải lời khuyên tự động viết thường mọi phần của mọi địa chỉ email. Không trông chờ `UNIQUE` trên chuỗi thô sẽ tự xử lý các biến thể Unicode hoặc khoảng trắng.

## 3. Biểu diễn quan hệ và quyết định vòng đời dữ liệu

Quan hệ của ví dụ có thể đọc như sau:

```text
project 1 ─── N project_member N ─── 1 app_user
   │                   │
   │                   └── một thành viên có thể được giao nhiều việc
   │
   └──── 1 ─── N task
                  │
                  └── assignee_id có thể NULL
```

### Quan hệ một–nhiều

`task.project_id` nằm ở phía nhiều. `NOT NULL` buộc mỗi công việc phải có dự án; khóa ngoại buộc dự án đó tồn tại. Chỉ đặt tên cột là `project_id` chưa tạo ra quan hệ được cơ sở dữ liệu kiểm tra.

### Quan hệ nhiều–nhiều

Không lưu danh sách người tham gia dưới dạng chuỗi `"101,102"` hoặc một danh sách JSON nếu cần bảo vệ từng thành viên bằng khóa ngoại và truy vấn quan hệ thường xuyên. Bảng `project_member` có một dòng cho mỗi cặp. Thuộc tính của quan hệ, chẳng hạn vai trò `member` hoặc `maintainer`, cũng nằm ở bảng này.

### Quan hệ tùy chọn nhưng có điều kiện

Một khóa ngoại đơn từ `task.assignee_id` tới `app_user.id` chỉ chứng minh người dùng tồn tại. Nó không chứng minh người dùng thuộc dự án của công việc.

Để bảo vệ quy tắc đó, dùng khóa ngoại ghép:

```sql
FOREIGN KEY (project_id, assignee_id)
    REFERENCES project_member(project_id, user_id)
```

Cặp cột được tham chiếu phải là khóa chính hoặc một khóa duy nhất phù hợp ở bảng cha. Thứ tự và ý nghĩa các cột phải khớp nhau.

Khi `assignee_id` là `NULL`, khóa ngoại ghép trong ví dụ SQLite không yêu cầu tìm dòng thành viên tương ứng. Đây là hành vi cần thiết để biểu diễn việc chưa giao. Vì vậy `task.project_id` vẫn cần khóa ngoại riêng tới `project.id`: không được trông chờ khóa ngoại ghép sẽ xác minh dự án khi một thành phần của nó là `NULL`.

### Chọn hành vi khi xóa theo nghiệp vụ

| Hành vi | Ý nghĩa | Khi cần thận trọng |
| --- | --- | --- |
| `RESTRICT` | Từ chối xóa dòng cha khi còn tham chiếu | Ứng dụng phải giải quyết phụ thuộc trước |
| `CASCADE` | Xóa dữ liệu con theo cha | Có thể xóa cả một cây dữ liệu ngoài dự kiến |
| `SET NULL` | Giữ dòng con nhưng bỏ liên kết | Cột phải cho phép `NULL`; dữ liệu có thể mất ngữ cảnh |

Ví dụ chọn `RESTRICT` để không ngầm xóa công việc khi một người rời dự án. Muốn bỏ tư cách thành viên thì trước hết phải có một quyết định rõ ràng về các công việc đang giao.

Đặc biệt, không gắn `ON DELETE SET NULL` một cách máy móc cho khóa ngoại ghép `(project_id, assignee_id)`: thao tác đó có thể tác động cả cột `project_id`, trong khi công việc vẫn bắt buộc phải thuộc một dự án. Cần thiết kế thao tác bỏ giao việc rõ ràng hoặc chọn mô hình khác, thay vì hy vọng hệ quản trị chỉ đặt riêng `assignee_id` thành `NULL`.

## 4. Sản phẩm mẫu: lược đồ và chương trình kiểm chứng đầu-cuối

**Bối cảnh và đầu vào:** CLI quản lý hai dự án `CORE` và `TOOLS`, hai người dùng giả `101`, `102`, ba tư cách thành viên và ba công việc ban đầu. Người `101` không thuộc `TOOLS`; đây là ca biên để phân biệt “người dùng tồn tại” với “người dùng được giao việc trong dự án”. Toàn bộ dữ kiện được khai báo tường minh trong fixture bên dưới.

**Sản phẩm đầu ra:** Một chương trình `schema_demo.py` hoàn chỉnh được trình bày thành các khối Python có giải thích. Ghép lần lượt các khối **Python** ở mục 4, 6, 8, 9 và khối đóng kết nối ở mục 10 vào cùng file, giữ nguyên thứ tự; không ghép các khối SQL minh họa riêng. Chương trình tự tạo cơ sở dữ liệu trong bộ nhớ, nạp fixture, tra cứu, lấy trang công việc, in kế hoạch truy vấn, kiểm tra bảy thao tác sai, ghi một công việc hợp lệ rồi đóng kết nối. Không cần file dữ liệu hoặc thư viện ngoài `sqlite3`.

Chương trình kiểm chứng các điều kiện nghiệm thu: tra cứu `(project_id=1, task_no=1)` trả dòng `1001`; trang `todo` của dự án `1` trước khi thêm việc trả danh sách ID `[1001]`; cả bảy ca sai đều in `Đã chặn:`; sau ca hợp lệ `1003`, bảng có bốn công việc, độ ưu tiên của `1001` vẫn là `0` và `foreign_key_check` không trả dòng nào. Chuỗi mô tả kế hoạch không có kết quả cố định để so sánh nguyên văn.

Ba quyết định thiết kế cần đối chiếu với mã:

1. Giữ `task.id` ổn định nhưng thêm `UNIQUE(project_id, task_no)` để số hiển thị chỉ duy nhất trong phạm vi dự án, không trên toàn ứng dụng.
2. Dùng cả khóa ngoại dự án riêng lẫn khóa ngoại thành viên ghép: việc chưa giao vẫn phải thuộc dự án tồn tại, còn việc đã giao phải khớp đúng tư cách thành viên.
3. Tách chỉ mục cho danh sách theo trạng thái và chỉ mục cho quan hệ người nhận; mỗi chỉ mục có một đường truy cập cụ thể, không coi khóa ngoại là cam kết tối ưu truy vấn.

**Nhánh ngoại lệ:** Giao việc thuộc dự án `2` cho người `101` phải gây `sqlite3.IntegrityError`; phép thử ở mục 9 bắt lỗi sau khi giao dịch tự hoàn tác. Ngược lại, việc `done` chưa giao cho ai vẫn hợp lệ nếu có thời điểm kết thúc đúng; ca `1003` chứng minh không siết quan hệ tùy chọn quá mức.

Các khối Python trong bài dùng chung biến `conn` và được chạy lần lượt trong cùng một tiến trình. Cơ sở dữ liệu `:memory:` chỉ tồn tại trong kết nối này; mở kết nối khác không có nghĩa là mở lại cùng bộ dữ liệu.

Khối đầu tiên là phần khởi tạo đầy đủ. Chỉ dùng bộ dữ liệu giả bên dưới, không thay bằng đường dẫn tới cơ sở dữ liệu đang phục vụ ứng dụng.

```python
import sqlite3

conn = sqlite3.connect(":memory:")
conn.execute("PRAGMA foreign_keys = ON")
assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1

# Khởi tạo lược đồ trên kết nối mới, trước các giao dịch dữ liệu.
conn.executescript("""
CREATE TABLE project (
    id INTEGER PRIMARY KEY,
    code TEXT NOT NULL UNIQUE CHECK (length(trim(code)) > 0),
    name TEXT NOT NULL CHECK (length(trim(name)) > 0)
);

CREATE TABLE app_user (
    id INTEGER PRIMARY KEY,
    email_key TEXT NOT NULL UNIQUE
        CHECK (length(trim(email_key)) > 0),
    display_name TEXT NOT NULL
        CHECK (length(trim(display_name)) > 0)
);

CREATE TABLE project_member (
    project_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('member', 'maintainer')),
    PRIMARY KEY (project_id, user_id),
    FOREIGN KEY (project_id) REFERENCES project(id)
        ON DELETE RESTRICT,
    FOREIGN KEY (user_id) REFERENCES app_user(id)
        ON DELETE RESTRICT
);

CREATE TABLE task (
    id INTEGER PRIMARY KEY,
    project_id INTEGER NOT NULL,
    task_no INTEGER NOT NULL CHECK (task_no > 0),
    title TEXT NOT NULL CHECK (length(trim(title)) > 0),
    status TEXT NOT NULL DEFAULT 'todo'
        CHECK (status IN ('todo', 'doing', 'done')),
    assignee_id INTEGER,
    priority INTEGER NOT NULL DEFAULT 0
        CHECK (priority BETWEEN 0 AND 3),
    created_at TEXT NOT NULL,
    closed_at TEXT,
    CONSTRAINT uq_task_project_number UNIQUE (project_id, task_no),
    FOREIGN KEY (project_id) REFERENCES project(id)
        ON DELETE RESTRICT,
    FOREIGN KEY (project_id, assignee_id)
        REFERENCES project_member(project_id, user_id)
        ON DELETE RESTRICT,
    CHECK (
        (status = 'done' AND closed_at IS NOT NULL)
        OR
        (status IN ('todo', 'doing') AND closed_at IS NULL)
    ),
    CHECK (closed_at IS NULL OR closed_at >= created_at)
);

CREATE INDEX idx_member_user_project
    ON project_member(user_id, project_id);

CREATE INDEX idx_task_project_status_created_id
    ON task(project_id, status, created_at DESC, id DESC);

CREATE INDEX idx_task_project_assignee
    ON task(project_id, assignee_id);
""")
```

Một số chi tiết quan trọng:

- Bật khóa ngoại cho từng kết nối SQLite cần thực thi ràng buộc, trước khi bắt đầu giao dịch. Không giả định một lần bật ở công cụ quản trị sẽ áp dụng cho mọi kết nối của API hoặc worker nền.
- `NOT NULL`, `UNIQUE`, `CHECK` và khóa ngoại giải quyết các vấn đề khác nhau. Chúng bổ sung cho nhau, không thay thế nhau.
- Các cột của khóa chính ghép được khai báo `NOT NULL` tường minh. Không dựa vào suy luận rằng mọi cách khai báo khóa chính trên mọi hệ quản trị đều có cùng hành vi với `NULL`.
- Đây là bảng SQLite thông thường, không phải minh họa cho việc ép kiểu nghiêm ngặt. Khai báo `INTEGER` và kiểm tra khoảng không thay thế toàn bộ việc xác minh kiểu đầu vào; ứng dụng vẫn phải yêu cầu số nguyên thật, hoặc dùng cơ chế kiểu nghiêm ngặt phù hợp của hệ quản trị được chọn.
- Thời gian được lưu thành chuỗi UTC có định dạng cố định `YYYY-MM-DDTHH:MM:SS.ffffffZ`. So sánh chuỗi ở đây chỉ tương ứng với thời gian khi mọi dòng tuân thủ đúng cùng định dạng và múi giờ. DDL chưa tự kiểm tra đầy đủ định dạng đó. Ứng dụng phải tạo và xác minh giá trị; với PostgreSQL có thể dùng kiểu thời gian có múi giờ phù hợp thay vì sao chép nguyên cách lưu chuỗi này.
- `executescript()` phù hợp cho khởi tạo fixture mới này. Không suy ra rằng nó là công cụ bao giao dịch cho một chuỗi migration đang chạy; hành vi giao dịch của nó phải được xem xét riêng khi thiết kế migration.

Nạp dữ liệu nhỏ, có định danh cố định để dễ đối chiếu:

```python
with conn:
    conn.executemany(
        "INSERT INTO project (id, code, name) VALUES (?, ?, ?)",
        [(1, "CORE", "Ứng dụng lõi"), (2, "TOOLS", "Công cụ nội bộ")],
    )
    conn.executemany(
        """INSERT INTO app_user (id, email_key, display_name)
           VALUES (?, ?, ?)""",
        [
            (101, "an@example.test", "An"),
            (102, "binh@example.test", "Bình"),
        ],
    )
    conn.executemany(
        """INSERT INTO project_member (project_id, user_id, role)
           VALUES (?, ?, ?)""",
        [(1, 101, "maintainer"), (1, 102, "member"), (2, 102, "maintainer")],
    )
    conn.executemany(
        """INSERT INTO task (
               id, project_id, task_no, title, status,
               assignee_id, created_at, closed_at
           ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        [
            (1001, 1, 1, "Tạo lệnh khởi động", "todo", 101,
             "2025-01-01T08:00:00.000000Z", None),
            (1002, 1, 2, "Viết kiểm thử API", "doing", 102,
             "2025-01-01T09:00:00.000000Z", None),
            (2001, 2, 1, "Bổ sung trợ giúp CLI", "todo", 102,
             "2025-01-01T10:00:00.000000Z", None),
        ],
    )
```

Hai công việc số `1` cùng tồn tại vì chúng thuộc hai dự án khác nhau. Người `101` chỉ tham gia dự án `1`, còn người `102` tham gia cả hai. Đây là dữ kiện để kiểm tra khóa duy nhất và khóa ngoại ghép, không phải dữ liệu người dùng thật.

## 5. Đặt ràng buộc ở đâu và ràng buộc bảo vệ được điều gì?

### 5.1. Kiểm tra ở ứng dụng để báo lỗi, ở cơ sở dữ liệu để bảo vệ

API nên xác minh đầu vào để trả thông báo dễ hiểu. CLI cũng nên giải thích vì sao không thể tạo công việc. Tuy nhiên, còn có tác vụ nền, script nhập liệu, nhiều bản sao dịch vụ và các yêu cầu đến đồng thời. Chỉ kiểm tra trong một hàm Python không tạo được bất biến chung cho tất cả đường ghi.

Ví dụ, hai yêu cầu đều có thể chạy `SELECT` và cùng thấy số công việc chưa tồn tại, rồi cùng chèn. `UNIQUE(project_id, task_no)` là nơi quyết định cuối cùng yêu cầu nào được chấp nhận. Không dùng cách “kiểm tra trước rồi chèn” thay cho ràng buộc.

Nếu phải cấp số công việc riêng cho từng dự án, `MAX(task_no) + 1` không tự an toàn trước truy cập đồng thời. Cần một chiến lược cấp số có giao dịch/khóa thích hợp cho hệ quản trị, hoặc thử lại có giới hạn khi gặp xung đột duy nhất. Không dùng `task.id` như một cam kết rằng số hiển thị trong mỗi dự án sẽ liên tục.

### 5.2. `CHECK` không phải `NOT NULL`

Với SQL, một biểu thức có thể cho kết quả chưa xác định do `NULL`, không chỉ đúng hoặc sai. Trong SQLite, `CHECK` không từ chối một biểu thức có kết quả `NULL`. Vì vậy:

```sql
priority INTEGER CHECK (priority BETWEEN 0 AND 3)
```

không diễn đạt đầy đủ yêu cầu “bắt buộc có độ ưu tiên hợp lệ”. Cần `NOT NULL` nếu giá trị không được phép thiếu. Tương tự, trong SQLite, `UNIQUE` trên một cột cho phép `NULL` không có nghĩa là chỉ được có một dòng thiếu giá trị. Khi chuyển hệ quản trị, cần kiểm tra riêng quy tắc so sánh và tính duy nhất với `NULL`.

`DEFAULT` cũng không phải ràng buộc giá trị hợp lệ: nó cung cấp giá trị khi cột bị bỏ qua trong câu chèn, không biến mọi giá trị gửi vào thành hợp lệ.

### 5.3. Kiểm tra cùng dòng khác với quy tắc nhiều dòng

Trong `task`, quy tắc trạng thái–thời điểm kết thúc dùng các cột của cùng một dòng nên phù hợp với `CHECK`. Quy tắc “người nhận thuộc dự án” phù hợp với khóa ngoại ghép.

Ngược lại, “một dự án không được có quá 100 công việc chưa hoàn thành” phụ thuộc nhiều dòng. Không thể biến nó thành một `CHECK` đơn giản kiểm tra riêng cột trạng thái. Muốn bảo vệ trước đồng thời phải thiết kế giao dịch và cơ chế phối hợp phù hợp; chỉ đếm bằng `SELECT` trong ứng dụng rồi chèn vẫn có thể bị đua tranh.

Không lưu thêm `project.open_task_count` chỉ để truy vấn nhanh nếu chưa có phương án duy trì nhất quán. Dữ liệu tính lại được có thể tạo thêm một bất biến khó bảo vệ hơn bản thân phép đếm.

### 5.4. Tính toàn vẹn không đồng nghĩa với phân quyền

Khóa ngoại xác minh rằng dự án, thành viên và công việc liên quan hợp lệ. Nó không tự xác minh người đang gọi HTTP API được quyền xem hoặc sửa dự án đó.

Ứng dụng vẫn phải lấy danh tính từ nguồn xác thực đáng tin cậy, kiểm tra quyền và giới hạn truy vấn theo dự án đã được phép truy cập. Đừng coi một `project_id` do phía khách gửi lên là bằng chứng về quyền. Chỉ mục và khóa ngoại cũng không phải cơ chế che giấu dữ liệu giữa các khách hàng.

## 6. Viết truy vấn khớp với mô hình

### 6.1. Tra cứu bằng khóa nghiệp vụ

```python
row = conn.execute(
    """SELECT id, title, status
       FROM task
       WHERE project_id = ? AND task_no = ?""",
    (1, 1),
).fetchone()
assert row == (1001, "Tạo lệnh khởi động", "todo")
```

Truy vấn phải có cả hai thành phần. `WHERE task_no = ?` không còn là tra cứu duy nhất và có thể trả công việc của dự án khác.

Các giá trị được truyền qua tham số `?`, không ghép bằng f-string. Tham số hóa xử lý giá trị, không thay thế tên bảng, tên cột hoặc chiều sắp xếp. Nếu API cho chọn cách sắp xếp, ánh xạ một tập tùy chọn hữu hạn sang các câu SQL cố định.

### 6.2. Giữ lại công việc chưa giao

```sql
SELECT t.id, t.title, u.display_name
FROM task AS t
LEFT JOIN app_user AS u ON u.id = t.assignee_id
WHERE t.project_id = ?
ORDER BY t.id;
```

Dùng `INNER JOIN` ở đây sẽ bỏ công việc chưa giao. Nếu sau `LEFT JOIN` lại thêm `WHERE u.id IS NOT NULL`, kết quả cũng không còn chứa các công việc đó. Hãy phân biệt yêu cầu “hiển thị người nhận nếu có” với “chỉ lấy việc đã có người nhận”.

Không nối `task` với mọi thành viên chỉ qua `project_id` để tìm người được giao: mỗi công việc sẽ nhân lên theo số thành viên. Điều kiện nối phải thể hiện đúng quan hệ cần dùng. Thêm `DISTINCT` để che các dòng nhân lên thường chỉ giấu lỗi mô hình truy vấn.

### 6.3. Một trang công việc có thứ tự ổn định

```python
list_sql = """
SELECT id, task_no, title, assignee_id, created_at
FROM task
WHERE project_id = ? AND status = ?
ORDER BY created_at DESC, id DESC
LIMIT ?
"""
rows = conn.execute(list_sql, (1, "todo", 20)).fetchall()
assert [row[0] for row in rows] == [1001]
```

Cột `id` phá hòa khi nhiều công việc có cùng `created_at`. Chỉ sắp theo thời gian không đủ để định nghĩa thứ tự toàn phần.

Với phân trang theo con trỏ, trang sau có thể dùng cặp thời gian–định danh của dòng cuối trang trước:

```sql
SELECT id, task_no, title, assignee_id, created_at
FROM task
WHERE project_id = ?
  AND status = ?
  AND (
      created_at < ?
      OR (created_at = ? AND id < ?)
  )
ORDER BY created_at DESC, id DESC
LIMIT ?;
```

Tham số lần lượt là dự án, trạng thái, thời gian con trỏ, lặp lại thời gian đó, định danh con trỏ và kích thước trang. Giữ nguyên bộ lọc và chiều sắp xếp giữa các trang. Giới hạn kích thước trang ở ứng dụng, không cho phép người gọi yêu cầu số dòng tùy ý.

Phân trang theo con trỏ tránh phải bỏ qua một lượng dòng lớn như `OFFSET` sâu, nhưng không tạo ra ảnh chụp dữ liệu bất biến. Nếu trạng thái hoặc trường sắp xếp thay đổi giữa các lần gọi, tập kết quả vẫn thay đổi; yêu cầu xuất báo cáo nhất quán cần cách quản lý giao dịch hoặc ảnh chụp phù hợp.

## 7. Thiết kế chỉ mục từ truy vấn, không từ danh sách cột

Chỉ mục là cấu trúc truy cập bổ sung. Nó tiêu tốn dung lượng, bộ nhớ đệm và công cập nhật khi chèn, sửa, xóa. Chỉ mục thường dùng cấu trúc B-tree có thể hỗ trợ lọc bằng nhau, khoảng và thứ tự, nhưng không có một chỉ mục tối ưu cho mọi truy vấn.

### 7.1. Vì sao thứ tự cột quan trọng?

Chỉ mục chính phục vụ trang công việc là:

```sql
CREATE INDEX idx_task_project_status_created_id
ON task(project_id, status, created_at DESC, id DESC);
```

Cách đọc:

1. Thu hẹp vào một `project_id`.
2. Thu hẹp tiếp vào một `status`.
3. Trong nhóm đó, dữ liệu chỉ mục được tổ chức theo cặp `created_at`, `id` tương ứng với thứ tự yêu cầu.

Vì hai cột đầu được so sánh bằng, phần còn lại có thể hữu ích cho việc đọc theo thứ tự và dừng khi đủ `LIMIT`. Việc bộ tối ưu có thực sự chọn cách đó phải được kiểm tra bằng kế hoạch truy vấn.

Nếu bỏ điều kiện `status` nhưng vẫn muốn thứ tự thời gian chung cho cả dự án, chỉ mục này không mặc nhiên cho ra thứ tự đó: các trạng thái nằm ở các nhóm khác nhau trước thời gian. Chỉ khi nhu cầu này quan trọng mới cân nhắc chỉ mục khác, chẳng hạn `(project_id, created_at DESC, id DESC)`, rồi đo chi phí thêm vào.

Đặt điều kiện khoảng trước các cột khác cũng có thể hạn chế cách tận dụng các cột phía sau để thu hẹp phạm vi tìm kiếm. Quy tắc “cột chọn lọc nhất luôn đứng đầu” là quá đơn giản: phải xét điều kiện bằng, điều kiện khoảng, thứ tự và những truy vấn chia sẻ cùng tiền tố chỉ mục.

### 7.2. Tiền tố trái và chiều quan hệ

Khóa chính `(project_id, user_id)` của `project_member` hỗ trợ tốt việc tra thành viên trong một dự án. Nó không tương đương với chỉ mục `(user_id, project_id)` phục vụ việc tìm mọi dự án của một người. Vì vậy ví dụ có `idx_member_user_project` theo chiều ngược lại.

Tương tự, khóa duy nhất `(project_id, task_no)` không thay thế chỉ mục `(project_id, status, created_at, id)`. Chúng bảo vệ hoặc phục vụ hai nhu cầu khác nhau.

Các hệ quản trị có thể có tối ưu đặc biệt ngoài trường hợp tiền tố thông thường. Không dùng khả năng đó làm lời hứa hiệu năng nếu chưa quan sát kế hoạch thực tế của hệ đang triển khai.

### 7.3. Khóa ngoại không mặc nhiên tạo đủ chỉ mục phía con

Trong SQLite, không nên giả định khai báo khóa ngoại sẽ tự tạo chỉ mục trên các cột tham chiếu ở bảng con. Khi kiểm tra việc xóa hoặc sửa dòng cha, hệ quản trị cần tìm các dòng con đang tham chiếu. Nếu không có đường truy cập phù hợp, chi phí có thể tăng cùng kích thước bảng con.

`idx_task_project_assignee(project_id, assignee_id)` vừa hữu ích khi tìm việc được giao trong một dự án, vừa hỗ trợ tìm công việc tham chiếu một cặp thành viên. Chỉ mục này không mặc nhiên tối ưu luôn việc sắp xếp các công việc đó theo thời gian; có thể vẫn cần sắp xếp sau khi lọc.

Ở bảng `project_member`, chỉ mục ngược chiều bắt đầu bằng `user_id` cũng hữu ích cho việc tìm tham chiếu từ người dùng. Trước khi tạo chỉ mục mới, kiểm tra xem khóa chính, khóa duy nhất hoặc chỉ mục hiện có đã có tiền tố thích hợp chưa.

### 7.4. Tránh chỉ mục thừa hoặc quá rộng

- Không tạo lại một chỉ mục trùng với cấu trúc đã phục vụ khóa duy nhất, trừ khi có khác biệt có chủ đích và đã đo.
- Một cột trạng thái có ít giá trị không tự động đáng có chỉ mục riêng. Mức phân bố dữ liệu và bộ lọc đi kèm mới quyết định lợi ích.
- `SELECT *` có thể đọc nhiều dữ liệu không cần thiết. Chỉ chọn cột dùng tới trước khi cân nhắc mở rộng chỉ mục để bao phủ truy vấn.
- Chỉ mục bao phủ có thể giảm việc đọc bảng, nhưng thêm mọi cột văn bản lớn vào chỉ mục sẽ tăng chi phí ghi và dung lượng. Cơ chế cột bổ sung của từng hệ quản trị không hoàn toàn giống nhau.
- Việc bọc cột bằng một hàm trong `WHERE`, hoặc tìm chuỗi con kiểu `LIKE '%từ%'`, không mặc nhiên tận dụng được chỉ mục B-tree thông thường. Có thể cần biểu thức được lập chỉ mục hoặc cơ chế tìm kiếm văn bản phù hợp với chính hệ quản trị.

Với bảng nhiều lần ghi hơn đọc, thêm một chỉ mục phục vụ màn hình hiếm dùng có thể làm tổng thể tệ đi. Cần một lý do truy vấn cụ thể cho mỗi chỉ mục.

## 8. Đọc kế hoạch truy vấn thay vì đoán

Dùng ngay câu truy vấn và tham số của ứng dụng:

```python
plan = conn.execute(
    "EXPLAIN QUERY PLAN " + list_sql,
    (1, "todo", 20),
).fetchall()
for entry in plan:
    print(entry)
```

Chuỗi được nối ở đây là hai đoạn SQL cố định do lập trình viên kiểm soát; giá trị lọc vẫn đi qua tham số.

Trong SQLite, phần mô tả kế hoạch có thể cho biết đang tìm bằng chỉ mục (có các từ khóa `SEARCH` và `USING INDEX`), quét (`SCAN`) hoặc cần cấu trúc tạm cho `ORDER BY`. Không nên viết kiểm thử dựa vào toàn bộ chuỗi mô tả vì định dạng có thể thay đổi.

Khi đọc kế hoạch, hỏi theo thứ tự:

1. Bảng lớn đang được lọc bằng cột nào? Có điều kiện nào chỉ được kiểm tra sau khi đã đọc nhiều dòng không?
2. Chỉ mục được dùng có khớp tiền tố cần thiết không?
3. Có bước sắp xếp bổ sung không? Nếu có, lượng dữ liệu sau lọc là bao nhiêu?
4. Có phép nối làm nhân số dòng ngoài dự kiến không?
5. Số dòng trả về nhỏ nhưng số dòng phải xử lý có lớn không?

Ba dòng fixture chỉ chứng minh ví dụ chạy được và giúp hiểu lược đồ. Chúng không đủ để kết luận hiệu năng. Bộ tối ưu có thể chọn quét bảng nhỏ một cách hợp lý dù đã có chỉ mục. Với dữ liệu đại diện, hãy xét cả phân bố lệch: một dự án có rất nhiều việc, phần lớn việc cùng một trạng thái, hoặc một người nhận phần lớn công việc.

Đo cả thời gian đọc, chi phí ghi, kích thước dữ liệu và độ trễ khi có nhiều giao dịch. Khi so sánh trước–sau, giữ truy vấn và dữ liệu đầu vào nhất quán, đồng thời phân biệt tác động của bộ nhớ đệm. Nếu dùng hệ quản trị khác, học công cụ kế hoạch tương ứng; một số dạng phân tích kế hoạch thực sự thực thi câu lệnh, nên không tùy tiện áp dụng cho câu ghi trên dữ liệu thật.

## 9. Kiểm thử rằng dữ liệu sai bị từ chối

Kiểm thử không chỉ xác nhận chèn đúng thành công. Nó phải chứng minh từng bất biến quan trọng bị vi phạm sẽ thất bại, kể cả khi bỏ qua lớp kiểm tra ở API.

Tiếp tục trên kết nối fixture ở trên:

```python
def expect_rejected(sql, params, label):
    try:
        with conn:
            conn.execute(sql, params)
    except sqlite3.IntegrityError:
        print("Đã chặn:", label)
    else:
        raise AssertionError("Ràng buộc chưa chặn: " + label)


insert_task_sql = """
INSERT INTO task (
    id, project_id, task_no, title, status,
    assignee_id, created_at, closed_at
) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
"""

stamp = "2025-01-01T11:00:00.000000Z"

expect_rejected(
    insert_task_sql,
    (9001, 1, 1, "Trùng số", "todo", 101, stamp, None),
    "trùng số công việc trong cùng dự án",
)
expect_rejected(
    insert_task_sql,
    (9002, 999, 1, "Dự án không tồn tại", "todo", None, stamp, None),
    "dự án không tồn tại dù người nhận là NULL",
)
expect_rejected(
    insert_task_sql,
    (9003, 2, 2, "Sai thành viên", "todo", 101, stamp, None),
    "người nhận tồn tại nhưng không thuộc dự án",
)
expect_rejected(
    insert_task_sql,
    (9004, 1, 3, "   ", "todo", None, stamp, None),
    "tiêu đề rỗng sau khi bỏ khoảng trắng",
)
expect_rejected(
    insert_task_sql,
    (9005, 1, 3, "Thiếu thời điểm đóng", "done", None, stamp, None),
    "done nhưng không có closed_at",
)
expect_rejected(
    "UPDATE task SET priority = ? WHERE project_id = ? AND id = ?",
    (9, 1, 1001),
    "độ ưu tiên ngoài khoảng",
)
expect_rejected(
    "DELETE FROM project_member WHERE project_id = ? AND user_id = ?",
    (1, 101),
    "xóa thành viên vẫn đang nhận công việc",
)

# Một công việc hợp lệ: chưa giao cho ai, đã hoàn thành và có thời điểm đóng.
with conn:
    conn.execute(
        insert_task_sql,
        (1003, 1, 3, "Rà soát hướng dẫn", "done", None,
         stamp, "2025-01-01T12:00:00.000000Z"),
    )

assert conn.execute("SELECT COUNT(*) FROM task").fetchone()[0] == 4
assert conn.execute(
    "SELECT priority FROM task WHERE project_id = ? AND id = ?",
    (1, 1001),
).fetchone()[0] == 0
assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
```

Mỗi lần thử sai ở đây nằm trong một giao dịch riêng trên dữ liệu giả. Khi lỗi thoát khỏi khối `with conn`, giao dịch được hoàn tác. Không đặt cả chuỗi phép thử sai vào một giao dịch lớn rồi vô tình hoàn tác luôn các fixture cần dùng cho phép thử sau.

Các ca âm được chọn để chủ yếu cô lập một quy tắc mỗi lần. Chỉ bắt được một `IntegrityError` bất kỳ chưa đủ nếu dòng thử đồng thời vi phạm nhiều quy tắc: khi đó có thể hiểu sai ràng buộc nào đang thực sự bảo vệ dữ liệu. Bộ kiểm thử lớn hơn nên kiểm tra thêm giá trị `NULL`, trạng thái lạ, thời điểm kết thúc trước thời điểm tạo, cập nhật sang người không phải thành viên và các ca hợp lệ sát biên.

`PRAGMA foreign_key_check` chỉ kiểm tra vấn đề khóa ngoại, không phải chứng nhận mọi yêu cầu nghiệp vụ đều đúng. Nó không thay thế kiểm thử `CHECK`, tính duy nhất, phân quyền hoặc đồng thời.

Trong ứng dụng thật, bắt `IntegrityError` bên ngoài phạm vi giao dịch để việc hoàn tác diễn ra trước khi chuyển thành thông báo nghiệp vụ. Không đưa nguyên SQL hoặc thông tin nội bộ của cơ sở dữ liệu cho người gọi. Cũng không biến mọi lỗi thành “trùng dữ liệu”: cần phân biệt lỗi đầu vào, lỗi khóa ngoại, lỗi duy nhất và lỗi vận hành theo khả năng của driver/hệ quản trị.

## 10. Đưa thiết kế vào ứng dụng đang có dữ liệu

Tạo bảng mới trong bộ nhớ khác với thay đổi bảng đang phục vụ API hoặc tác vụ nền. Một quy trình migration cần xét đồng thời dữ liệu cũ, phiên bản ứng dụng cũ–mới và thời gian khóa.

### 10.1. Kiểm tra dữ liệu trước khi siết ràng buộc

Ví dụ truy vấn chỉ đọc tìm số công việc trùng:

```sql
SELECT project_id, task_no, COUNT(*) AS duplicate_count
FROM task
GROUP BY project_id, task_no
HAVING COUNT(*) > 1;
```

Tìm các công việc đã giao nhưng không tìm được thành viên tương ứng:

```sql
SELECT t.id, t.project_id, t.assignee_id
FROM task AS t
WHERE t.assignee_id IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM project_member AS pm
      WHERE pm.project_id = t.project_id
        AND pm.user_id = t.assignee_id
  );
```

Không tự xóa các dòng được phát hiện để “làm cho migration chạy”. Cần quyết định nghiệp vụ: gộp bản ghi, sửa liên kết, cấp lại số hoặc giữ lịch sử. Chạy kiểm tra trên bản thử nghiệm thích hợp, xem xét chi phí truy vấn trên bảng lớn và có phương án phục hồi trước khi thay đổi dữ liệu thật.

### 10.2. Thay đổi theo giai đoạn

Một kế hoạch điển hình:

1. Ghi rõ bất biến mới và truy vấn cần cải thiện.
2. Kiểm tra dữ liệu cũ, thống nhất cách xử lý ngoại lệ.
3. Triển khai đường ghi tương thích, để dữ liệu mới không tiếp tục vi phạm.
4. Bổ sung hoặc chuyển đổi dữ liệu theo lô có thể theo dõi nếu cần.
5. Tạo ràng buộc và chỉ mục bằng công cụ migration phù hợp.
6. Xác minh dữ liệu, kế hoạch truy vấn, độ trễ và hành vi lỗi.
7. Chỉ bỏ cấu trúc cũ khi mọi tiến trình sử dụng nó đã được xử lý.

Chi tiết thứ tự phụ thuộc loại thay đổi và khả năng của hệ quản trị. Đừng sao chép tùy chọn tạo chỉ mục trực tuyến hoặc thay đổi bảng từ hệ khác sang SQLite. Một số thay đổi SQLite cần quy trình dựng lại bảng có kiểm soát; đó phải là migration đã được kiểm thử, không phải thao tác thủ công ứng biến trên cơ sở dữ liệu thật.

### 10.3. Kiểm tra tất cả đường kết nối

Ứng dụng Python có thể có tiến trình web WSGI/ASGI, CLI quản trị, worker tác vụ nền và bộ kiểm thử. Cùng một lược đồ không đảm bảo mọi đường kết nối có cùng cấu hình.

Với SQLite, đưa việc bật và xác nhận khóa ngoại vào nơi tạo kết nối hoặc cơ chế khởi tạo kết nối của thư viện đang dùng. Với connection pool, phải áp dụng đúng ở thời điểm một kết nối thực được tạo hoặc được chuẩn bị theo hợp đồng của pool, không chỉ khi khởi động một đối tượng ứng dụng.

ORM có thể giúp khai báo quan hệ, nhưng thuộc tính quan hệ trong Python không nhất thiết tương đương một ràng buộc thật đã được migration tạo trong cơ sở dữ liệu. Cần kiểm tra lược đồ thực tế và hành vi khi chèn trực tiếp, không chỉ kiểm tra quan hệ giữa các đối tượng trong bộ nhớ.

Kết thúc thử nghiệm khi không còn cần dữ liệu:

```python
conn.close()
```

Khối `with conn` quản lý giao dịch trong các ví dụ trên, không tự đóng kết nối. Quản lý vòng đời kết nối vẫn là trách nhiệm riêng của ứng dụng.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Có `task.id` nên bỏ ràng buộc số việc trong dự án | Khóa kỹ thuật chỉ ngăn trùng ID; hai ID khác nhau vẫn nhận cùng số hiển thị | Giữ khóa chính và thêm `UNIQUE(project_id, task_no)`; thử cả trùng trong một dự án và trùng số ở hai dự án |
| Chỉ tham chiếu `assignee_id` tới người dùng | Chỉ chứng minh người dùng tồn tại, không chứng minh họ thuộc dự án | Tham chiếu cặp `(project_id, assignee_id)` tới khóa của `project_member`, đồng thời giữ khóa ngoại dự án riêng cho việc chưa giao |
| Fixture đúng ở một kết nối nhưng worker vẫn ghi liên kết mồ côi | Kết nối SQLite mới chưa bật thực thi khóa ngoại | Bật `PRAGMA foreign_keys = ON` trước giao dịch trên từng kết nối, đọc lại giá trị `1` và kiểm thử một liên kết sai |
| Dùng riêng `CHECK(priority BETWEEN 0 AND 3)` cho trường bắt buộc | Biểu thức nhận `NULL` không bị `CHECK` của SQLite từ chối | Thêm `NOT NULL`; kiểm tra kiểu số nguyên ở biên ứng dụng và thử riêng `NULL`, `-1`, `4` |
| Danh sách không lọc trạng thái vẫn chậm dù đã có chỉ mục thời gian | Trong chỉ mục hiện tại, `status` chia nhóm trước `created_at`, không tạo thứ tự thời gian chung cho dự án | Đối chiếu kế hoạch; chỉ cân nhắc `(project_id, created_at DESC, id DESC)` khi truy vấn mới và phép đo biện minh được chi phí ghi |
| Việc chưa giao biến mất hoặc một việc xuất hiện nhiều lần | `INNER JOIN` loại dòng có `NULL`; nối tới mọi thành viên bằng riêng `project_id` làm nhân dòng | Dùng `LEFT JOIN app_user ON app_user.id = task.assignee_id` để hiển thị người nhận nếu có; không dùng `DISTINCT` để che điều kiện nối sai |

## Bài thực hành

Mỗi bài độc lập, bắt đầu bằng **một kết nối `:memory:` mới** với lược đồ và fixture ba công việc ở mục 4, chưa chạy các phép thử ở mục 9. Không dùng cơ sở dữ liệu đang phục vụ ứng dụng. Các bản ghi và thay đổi trong bài chỉ là dữ liệu thử tại chỗ.

### Bài 1: Dự đoán kết quả ràng buộc

Thử từng dòng sau độc lập trên fixture ban đầu. Các dòng đều có `title="Thử ràng buộc"`, `assignee_id=NULL`, `priority=0`, `created_at="2025-01-01T11:00:00.000000Z"`; các cột còn lại nằm trong bảng:

| ID | Dự án | Số việc | Trạng thái | `closed_at` |
| --- | --- | --- | --- | --- |
| 1004 | 1 | 3 | `todo` | `NULL` |
| 1005 | 1 | 1 | `todo` | `NULL` |
| 1006 | 1 | 4 | `done` | `NULL` |

**Đầu ra:** Bảng chấp nhận/từ chối của ba dòng, tên quy tắc quyết định và số công việc sau mỗi lần thử. Nêu vì sao `assignee_id=NULL` không làm dòng hợp lệ bị chặn.

### Bài 2: Truy vấn mới không có trạng thái

Màn hình mới lấy 30 công việc gần nhất của dự án `1`, không lọc trạng thái, sắp theo `created_at DESC, id DESC`. **Đầu ra:** Câu `SELECT` có tham số, chỉ mục ứng viên, giải thích vì sao chỉ mục hiện có cho danh sách theo trạng thái có thể vẫn phải sắp xếp, và kế hoạch đo trước–sau trên dữ liệu giả đại diện. Không kết luận hiệu năng từ ba dòng fixture.

### Bài 3: Thành viên rời dự án

Người `101` muốn rời dự án `1` nhưng đang nhận việc `1001`. Chọn chính sách từ chối rời khi còn việc được giao, hoặc yêu cầu bỏ giao/chuyển giao trước khi rời. Một yêu cầu khác có thể đồng thời giao thêm việc cho người này trong cùng dự án.

**Đầu ra:** Chính sách đã chọn, các bước và ranh giới giao dịch, quyền cần kiểm tra, cùng kết quả mong đợi cho cả hai thứ tự “giao việc trước” và “rời dự án trước”. Chỉ mô tả hoặc thử trên fixture; không vô hiệu hóa khóa ngoại để cho thao tác qua.

### Bài 4: Nhãn công việc theo dự án

Mở rộng mô hình để một công việc có nhiều nhãn, một nhãn có thể gắn cho nhiều công việc. Nhãn thuộc dự án và không được gắn sang công việc của dự án khác. Dữ kiện thêm: nhãn `501` có mã `DOC` thuộc dự án `1`; nhãn `502` cũng có mã `DOC` nhưng thuộc dự án `2`.

**Đầu ra:** DDL của bảng nhãn và bảng liên kết; khóa duy nhất cần bổ sung cho bảng cha; chỉ mục cho cả chiều “nhãn của việc” và “việc mang nhãn”. Chỉ rõ kết quả ba ca: gắn `501` vào việc `1001`, gắn lại cùng cặp, gắn `502` vào việc `1001`. Không chỉ viết hai khóa ngoại đơn rồi dừng lại.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

**Bài 1.** Dòng `1004` được chấp nhận, số dòng thành `4`: dự án tồn tại, số `3` chưa dùng, `todo` đi cùng `closed_at=NULL` là đúng. Dòng `1005` bị từ chối bởi `UNIQUE(project_id, task_no)`, số dòng vẫn `3` sau hoàn tác. Dòng `1006` bị từ chối bởi `CHECK` trạng thái–thời điểm đóng, số dòng vẫn `3`. Mỗi kết quả dùng fixture riêng; không cộng dồn ba lần thử. Người nhận `NULL` biểu diễn việc chưa giao, nhưng khóa ngoại riêng vẫn kiểm tra dự án `1` tồn tại.

**Bài 2.** Truy vấn và chỉ mục ứng viên trên fixture:

```sql
SELECT id, task_no, title, created_at
FROM task
WHERE project_id = ?
ORDER BY created_at DESC, id DESC
LIMIT ?;

CREATE INDEX idx_task_project_created_id
ON task(project_id, created_at DESC, id DESC);
```

Truyền `(1, 30)` cho truy vấn. Chỉ mục cũ nhóm theo `status` trước thời gian nên không mặc nhiên hỗ trợ thứ tự thời gian chung. Ghi nhận kế hoạch và độ trễ đọc trước–sau trên cùng dữ liệu giả có nhiều trạng thái, dự án lớn nhỏ khác nhau; đo thêm độ trễ ghi và dung lượng. Chỉ giữ chỉ mục mới nếu lợi ích cho màn hình đủ bù chi phí đó. Không áp đặt tên chỉ mục phải xuất hiện trong kế hoạch của fixture nhỏ.

**Bài 3.** Một đáp án hợp lệ là **từ chối rời khi còn việc được giao**. Xác thực người gọi và quyền quản lý tư cách thành viên dự án `1` trước thao tác. Trong giao dịch, kiểm tra có việc tham chiếu `(1, 101)` để báo lỗi dễ hiểu; nếu không còn mới thử xóa đúng dòng thành viên. Khóa ngoại `RESTRICT` vẫn là hàng rào cuối cùng, không thay bằng kết quả `SELECT` trước đó. Với fixture hiện tại, từ chối vì việc `1001` còn tồn tại, cả thành viên lẫn công việc được giữ nguyên.

Để xét đồng thời, giả sử việc `1001` đã được xử lý theo chính sách trước khi thử rời: nếu giao việc mới commit trước, việc rời phải bị từ chối; nếu việc rời commit trước, yêu cầu giao việc phải bị khóa ngoại từ chối vì tư cách thành viên không còn. Nếu SQLite báo bận hoặc xung đột khóa, hoàn tác và áp dụng chiến lược thử lại toàn giao dịch có giới hạn, không báo thành công giả. Chính sách chuyển giao cũng hợp lệ nếu mọi cập nhật liên quan nằm trong giao dịch và người nhận thay thế là thành viên hợp lệ.

**Bài 4.** Một thiết kế khả thi trên fixture:

```sql
CREATE UNIQUE INDEX uq_task_project_id ON task(project_id, id);

CREATE TABLE label (
    id INTEGER PRIMARY KEY,
    project_id INTEGER NOT NULL,
    code TEXT NOT NULL CHECK (length(trim(code)) > 0),
    UNIQUE (project_id, code),
    UNIQUE (project_id, id),
    FOREIGN KEY (project_id) REFERENCES project(id) ON DELETE RESTRICT
);

CREATE TABLE task_label (
    project_id INTEGER NOT NULL,
    task_id INTEGER NOT NULL,
    label_id INTEGER NOT NULL,
    PRIMARY KEY (project_id, task_id, label_id),
    FOREIGN KEY (project_id, task_id)
        REFERENCES task(project_id, id) ON DELETE RESTRICT,
    FOREIGN KEY (project_id, label_id)
        REFERENCES label(project_id, id) ON DELETE RESTRICT
);

CREATE INDEX idx_task_label_project_label_task
ON task_label(project_id, label_id, task_id);
```

Khóa ghép trong hai bảng cha giúp khóa ngoại kiểm tra cả phạm vi dự án, dù `id` đã duy nhất toàn cục. Khóa chính bảng liên kết ngăn gắn trùng và phục vụ liệt kê nhãn của việc; chỉ mục đảo chiều phục vụ tìm việc mang nhãn trong dự án. Sau khi thêm hai nhãn giả đã cho, `(1, 1001, 501)` hợp lệ; gắn lại bộ đó vi phạm khóa chính; `(1, 1001, 502)` vi phạm khóa ngoại tới `label` vì nhãn `502` chỉ thuộc dự án `2`. Nếu đổi `project_id` thành `2` để khớp nhãn, khóa ngoại tới `task` lại chặn vì `1001` thuộc dự án `1`.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một khóa chính kỹ thuật không thay thế được quy tắc duy nhất nghiệp vụ?
2. Trong SQLite, `CHECK(priority BETWEEN 0 AND 3)` xử lý `NULL` thế nào, và cần bổ sung gì nếu trường bắt buộc?
3. Vì sao vẫn cần khóa ngoại riêng `task.project_id` khi đã có khóa ngoại ghép `(project_id, assignee_id)`?
4. `with conn` quản lý giao dịch có tự đóng kết nối không? Hệ quả với vòng đời kết nối của CLI là gì?
5. Khóa chính `(project_id, user_id)` có khiến chỉ mục `(user_id, project_id)` luôn thừa không? Tại sao?
6. `EXPLAIN QUERY PLAN` hiện `SCAN` trên fixture ba dòng có chứng minh thiết kế chỉ mục thất bại không?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. Khóa kỹ thuật chỉ phân biệt các dòng bằng ID; hai ID vẫn có thể cùng mã nghiệp vụ. Cần `UNIQUE` trên đúng cột hoặc tổ hợp nghiệp vụ, kèm `NOT NULL` khi bắt buộc có giá trị.
2. Biểu thức với `NULL` có thể cho kết quả `NULL`, không bị `CHECK` của SQLite từ chối. Thêm `NOT NULL` để loại giá trị thiếu; kiểm tra khoảng và kiểu đầu vào vẫn có nhiệm vụ riêng.
3. Khi `assignee_id=NULL`, khóa ngoại ghép không buộc tìm cặp thành viên. Khóa ngoại riêng tiếp tục ngăn việc chưa giao tham chiếu một dự án không tồn tại.
4. Không. Khối này commit hoặc rollback giao dịch theo điều kiện tương ứng, còn CLI phải đóng kết nối ở điểm kết thúc thích hợp; nếu có ngoại lệ ngoài dự kiến nên bảo đảm đóng trong `finally` hoặc cơ chế quản lý vòng đời tương đương.
5. Không. Thứ tự cột khác nhau phục vụ hai chiều tra cứu: tìm thành viên trong dự án và tìm dự án của một người. Có giữ chỉ mục đảo chiều hay không còn phụ thuộc truy vấn và kế hoạch thực tế.
6. Không. Đọc toàn bộ một bảng rất nhỏ có thể rẻ hơn dùng chỉ mục. Cần kiểm tra trên dữ liệu đại diện, xem cả lọc, sắp xếp và chi phí ghi; không khóa kiểm thử vào nguyên chuỗi kế hoạch có thể đổi giữa phiên bản.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi bảng có khóa nhận diện rõ ràng; số việc duy nhất theo đúng cặp `(project_id, task_no)`.
- [ ] Bảng liên kết thành viên ngăn trùng cặp và có khóa cha phù hợp cho mọi khóa ngoại ghép.
- [ ] Mọi kết nối SQLite dùng để ghi đã bật khóa ngoại trước giao dịch và đọc lại giá trị `1`.
- [ ] Ca việc chưa giao ở dự án hợp lệ được nhận; ca dự án không tồn tại dù người nhận `NULL` bị chặn.
- [ ] Người dùng tồn tại nhưng không thuộc dự án không thể nhận việc của dự án đó.
- [ ] Kiểm thử riêng `NULL`, giá trị ngoài khoảng, trùng khóa và trạng thái–thời điểm đóng mâu thuẫn.
- [ ] Chính sách xóa hoặc rời dự án được ghi rõ; lỗi làm hoàn tác giao dịch, không vô hiệu hóa khóa ngoại để né lỗi.
- [ ] Truy vấn dùng tham số cho giá trị, kiểm tra quyền theo dự án và không làm mất việc chưa giao hoặc nhân dòng khi nối.
- [ ] Mỗi chỉ mục có truy vấn biện minh; đã đối chiếu tiền tố cột, thứ tự phân trang và kế hoạch trên dữ liệu giả đại diện.
- [ ] Thay đổi lược đồ có kiểm tra dữ liệu cũ chỉ đọc, thử nghiệm migration và phương án phục hồi; kết nối thử nghiệm được đóng sau sử dụng.

## Kết luận

Khóa xác định danh tính; quan hệ xác định liên kết; ràng buộc bảo vệ dữ liệu; chỉ mục giúp những truy vấn cụ thể chạy hiệu quả. Thiết kế tốt không dừng ở sơ đồ bảng: nó phải được chứng minh bằng truy vấn đúng, ca kiểm thử vi phạm, kế hoạch thực thi và một quy trình thay đổi lược đồ an toàn cho mọi đường ghi của ứng dụng Python.

## Tài liệu tham khảo

- [SQLite: Foreign Key Support](https://www.sqlite.org/foreignkeys.html): Tra cách bật khóa ngoại, điều kiện khóa cha, khóa ngoại ghép, giá trị `NULL` và hành vi `ON DELETE`.
- [SQLite: Query Planning](https://www.sqlite.org/queryplanner.html): Tra chỉ mục nhiều cột, tiền tố cột, chỉ mục bao phủ và việc kết hợp tìm kiếm với sắp xếp.
- [SQLite: EXPLAIN QUERY PLAN](https://www.sqlite.org/eqp.html): Tra ý nghĩa quét, tìm bằng chỉ mục, sắp xếp tạm và giới hạn ổn định của định dạng đầu ra.
- [Python: sqlite3](https://docs.python.org/3/library/sqlite3.html): Tra tham số hóa truy vấn, `IntegrityError`, context manager, quản lý giao dịch và đóng kết nối.
