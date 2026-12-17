# Kiểm soát đồng thời cập nhật và tránh ghi đè dữ liệu ngoài ý muốn

> **Trọng tâm bài học:** thiết kế cập nhật có điều kiện để phát hiện bản sửa cũ, thay vì để yêu cầu đến sau âm thầm ghi đè yêu cầu trước. **Nguyên tắc cốt lõi:** kiểm tra điều kiện phiên bản và ghi dữ liệu phải diễn ra nguyên tử tại cơ sở dữ liệu; token HTTP, giao diện và mọi bên ghi phải cùng tuân thủ hợp đồng này.

## Mục tiêu học tập

- Phân biệt mất cập nhật, xung đột nghiệp vụ và gửi lại cùng một yêu cầu.
- Thiết kế hợp đồng `ETag`/`If-Match`, phân biệt phản hồi `428`, `412` và `409`.
- Viết câu cập nhật có điều kiện theo ID, quyền truy cập và phiên bản trong cùng giao dịch.
- Lựa chọn cập nhật tương đối, khóa lạc quan hoặc khóa bi quan theo bất biến cần bảo vệ.
- Kiểm chứng lịch hai bên cùng sửa và thiết kế cách đối chiếu mà không mất bản nháp.

Một API có thể kiểm tra dữ liệu đầu vào đúng, xác thực người dùng đúng và vẫn làm mất thay đổi vừa được lưu. Nguyên nhân thường không nằm ở một câu lệnh sai, mà ở việc hai yêu cầu cùng hành động trên một phiên bản cũ của dữ liệu.

Trong ứng dụng Python, tình huống này xuất hiện ở màn hình quản trị, dịch vụ web chạy nhiều worker WSGI hoặc ASGI, tác vụ nền và cả công cụ dòng lệnh dùng chung cơ sở dữ liệu. Bài học này tập trung vào cách thiết kế hợp đồng cập nhật, thực hiện kiểm tra phiên bản nguyên tử tại cơ sở dữ liệu và giúp phía gọi xử lý xung đột mà không tự động ghi đè công sức của người khác.

## Khi hai yêu cầu đều thành công nhưng một thay đổi biến mất

Giả sử một công việc có trạng thái ban đầu:

```json
{"id": 42, "title": "Soạn tài liệu", "assignee": "An", "version": 7}
```

Hai người mở cùng một màn hình:

| Bước | Người A | Người B | Dữ liệu đã lưu |
|---|---|---|---|
| 1 | Đọc phiên bản 7 | Đọc phiên bản 7 | Tiêu đề cũ, người phụ trách An |
| 2 | Đổi tiêu đề thành “Soạn tài liệu API” | Đổi người phụ trách thành Bình | Chưa đổi |
| 3 | Gửi toàn bộ biểu mẫu | | Tiêu đề mới, người phụ trách An |
| 4 | | Gửi toàn bộ biểu mẫu cũ có người phụ trách Bình | Tiêu đề cũ, người phụ trách Bình |

Thay đổi tiêu đề của A bị mất. Đây là **lost update**, tức mất cập nhật do một lần ghi sau dựa trên dữ liệu cũ ghi đè một lần ghi trước.

Có hai biến thể cần phân biệt:

- **Đọc rồi tính rồi ghi trong máy chủ:** hai yêu cầu cùng đọc số lượt là 10, cùng tính thành 11 và cùng ghi 11. Đáng lẽ kết quả phải là 12.
- **Sửa bản chụp cũ ở phía người dùng:** một người giữ biểu mẫu trong mười phút rồi lưu sau khi người khác đã sửa. Thời gian giữa đọc và ghi nằm ngoài một giao dịch cơ sở dữ liệu ngắn.

Một giao dịch bảo đảm nhóm thao tác cùng commit hoặc cùng rollback không tự động giải quyết cả hai biến thể. Đặc biệt, không thể giữ giao dịch mở trong suốt thời gian người dùng đọc và chỉnh sửa biểu mẫu.

## Chọn cơ chế theo ý nghĩa của thao tác

Trước khi chọn khóa, hãy xác định yêu cầu muốn **thay thế trạng thái**, **áp dụng một phép biến đổi**, hay **thi hành một lệnh nghiệp vụ**.

| Tình huống | Cơ chế thường phù hợp | Điều cơ chế đó bảo vệ |
|---|---|---|
| Tăng bộ đếm thêm một | Phép cập nhật tương đối trong một câu SQL | Không bỏ sót phép tăng do đọc–sửa–ghi |
| Lưu biểu mẫu đã đọc trước đó | Cập nhật có điều kiện theo phiên bản | Không chấp nhận âm thầm một bản sửa cũ |
| Đọc nhiều dữ kiện rồi phân bổ tài nguyên | Giao dịch ngắn và khóa hoặc mức cô lập thích hợp | Bất biến cần kiểm tra trên dữ liệu dùng chung |
| Gửi lại yêu cầu do mất kết nối | Khóa chống lặp, nếu thao tác cần | Không thực hiện lại cùng một ý định nhiều lần |
| Ngăn số lượng âm hoặc mã bị trùng | Điều kiện ghi và ràng buộc cơ sở dữ liệu | Trạng thái không hợp lệ, kể cả khi nhiều đường ghi chạy cùng lúc |

Các cơ chế có thể kết hợp. Khóa chống lặp không thay thế kiểm soát phiên bản; khóa hàng không thay thế ràng buộc dữ liệu; và kiểm soát phiên bản một hàng không tự bảo vệ mọi quy tắc liên quan đến nhiều hàng.

### Ưu tiên phép cập nhật nguyên tử khi đúng với nghiệp vụ

Không nên thực hiện tăng bộ đếm bằng cách đọc giá trị vào Python, cộng rồi ghi lại:

```python
# Không an toàn nếu hai yêu cầu cùng thực hiện trên cùng một giá trị cũ.
current = load_counter(counter_id)
save_counter(counter_id, current + 1)
```

Hãy để cơ sở dữ liệu thực hiện phép biến đổi:

```sql
UPDATE counters
SET value = value + 1
WHERE id = :counter_id;
```

Một ví dụ nghiệp vụ chặt hơn là trừ tồn kho:

```sql
UPDATE inventory
SET available = available - :quantity,
    version = version + 1
WHERE product_id = :product_id
  AND available >= :quantity;
```

Ứng dụng phải kiểm tra `quantity` là số nguyên dương và kiểm tra số hàng bị ảnh hưởng. Không hàng nào được cập nhật có thể là sản phẩm không tồn tại hoặc không còn đủ số lượng; cách phân loại lỗi phải phù hợp với quyền truy cập và hợp đồng API. Có thể bổ sung `CHECK (available >= 0)` làm lớp bảo vệ cuối cùng.

Nếu nghiệp vụ là “mua thêm hai sản phẩm”, phép trừ tương đối có thể đúng hơn việc đòi khách hàng gửi lại toàn bộ bản ghi tồn kho đã đọc. Ngược lại, nếu nghiệp vụ là “đặt giá chính xác thành giá tôi vừa duyệt trên biểu mẫu”, kiểm tra phiên bản thường cần thiết.

## Khóa lạc quan bằng phiên bản

**Kiểm soát đồng thời lạc quan** giả định xung đột không phải trường hợp phổ biến. Nó không giữ khóa trong thời gian người dùng chỉnh sửa, mà kiểm tra lại điều kiện ngay tại thời điểm ghi.

Mỗi bản ghi có một số phiên bản:

```sql
CREATE TABLE tasks (
    id INTEGER PRIMARY KEY,
    owner_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version >= 1)
);
```

Luồng xử lý:

1. Phía gọi đọc dữ liệu và lưu phiên bản đi kèm.
2. Phía gọi gửi thay đổi cùng điều kiện “chỉ ghi nếu phiên bản vẫn bằng bản tôi đã đọc”.
3. Cơ sở dữ liệu kiểm tra phiên bản và thay đổi dữ liệu trong **cùng một câu lệnh**.
4. Nếu thành công, cơ sở dữ liệu tăng phiên bản và máy chủ trả trạng thái mới.
5. Nếu điều kiện không còn đúng, máy chủ báo xung đột thay vì ghi đè.

```sql
UPDATE tasks
SET title = :new_title,
    version = version + 1
WHERE id = :task_id
  AND owner_id = :authenticated_owner_id
  AND version = :expected_version;
```

Đây là dạng **compare-and-swap**: chỉ đổi giá trị khi điều kiện so sánh vẫn đúng. Với khóa chính xác định một hàng, kết quả mong đợi là đúng một hàng được cập nhật. Không hàng nào được cập nhật nghĩa là không có bản ghi thỏa đồng thời mọi điều kiện.

### Vì sao kiểm tra trong Python rồi mới ghi vẫn sai?

Đoạn giả mã sau vẫn có khe hở:

```python
record = repository.get(task_id)
if record.version != expected_version:
    raise VersionConflict()

# Một yêu cầu khác có thể ghi vào đây.
repository.update(task_id, title=new_title)
```

Đưa hai dòng này vào một giao dịch chưa đủ để kết luận an toàn ở mọi mức cô lập. Điều kiện phiên bản phải nằm trong câu `UPDATE`, hoặc việc đọc phải được bảo vệ bởi một cơ chế khóa/cô lập thực sự ngăn được thay đổi cạnh tranh.

### Quy tắc của trường phiên bản

- Máy chủ quản lý phiên bản. Không dùng phiên bản do khách hàng gửi để gán trực tiếp vào cột `version`.
- Mọi đường ghi làm thay đổi tài nguyên đều phải tuân thủ quy tắc tăng phiên bản: API, tác vụ nền, lệnh quản trị, nhập dữ liệu và thao tác qua ORM.
- Tăng phiên bản trong cùng giao dịch với thay đổi dữ liệu. Không cập nhật nội dung trước rồi tăng phiên bản bằng một giao dịch khác.
- Chọn rõ chính sách cho yêu cầu không làm thay đổi nội dung. Trong ví dụ của bài, mọi lần cập nhật được chấp nhận đều tăng phiên bản, kể cả khi tiêu đề mới giống tiêu đề cũ.
- Không đặt lại phiên bản khi sửa dữ liệu thủ công. Nếu có thể xóa rồi tạo lại cùng ID, token phải phân biệt được hai vòng đời, chẳng hạn thêm định danh thế hệ không tái sử dụng.
- Không dùng thời gian từ đồng hồ phía khách hàng làm thứ tự cập nhật. Một cột `updated_at` có độ phân giải thấp hoặc bị làm tròn cũng không phải token phiên bản đáng tin cậy.

Một phiên bản cho toàn bản ghi là lựa chọn bảo thủ: A đổi tiêu đề và B đổi người phụ trách vẫn có thể xung đột dù sửa hai trường khác nhau. Đổi lại, quy tắc dễ hiểu và bảo vệ được các quan hệ giữa các trường. Chỉ tách phiên bản theo nhóm trường khi hiểu rõ các bất biến cần giữ.

## Biểu diễn điều kiện cập nhật qua HTTP

Một API có thể nhận `expected_version` trong dữ liệu yêu cầu và trả `409 Conflict` khi phiên bản cũ. Một lựa chọn chuẩn HTTP cho tài nguyên có biểu diễn là dùng **`ETag` và `If-Match`**. Cần chọn hợp đồng rõ ràng, không yêu cầu hai token độc lập rồi để chúng mâu thuẫn nhau.

### Đọc dữ liệu và nhận ETag

Ví dụ tài nguyên tối giản trong phần triển khai bên dưới chỉ trả `id`, `title` và `version`:

```http
GET /v1/tasks/42 HTTP/1.1
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "task-42-json-r1-v7"

{"id":42,"title":"Soạn tài liệu","version":7}
```

Đối với khách hàng, ETag là một chuỗi mờ: lưu và gửi lại nguyên văn, kể cả dấu ngoặc kép. Không yêu cầu trình duyệt tự tách `v7` rồi cộng thành `v8`.

Tên thẻ trong ví dụ chứa ID tài nguyên, phiên bản định dạng JSON `r1` và phiên bản dữ liệu. Đây chỉ là một cách sinh thẻ. Nó chỉ đủ mạnh khi máy chủ bảo đảm mọi thay đổi ảnh hưởng đến biểu diễn này đều làm token thay đổi, và cùng token không được dùng cho các byte biểu diễn khác nhau.

Trong triển khai thực tế cần xem xét cả trường tính toán, dữ liệu liên quan, ngôn ngữ, loại nội dung và biến thể mã hóa. Có thể cần phiên bản cho biến thể hoặc băm chính các byte biểu diễn. Một bộ đếm của hàng cơ sở dữ liệu không tự động là ETag hợp lệ cho mọi tài nguyên tổng hợp hay danh sách.

### Chỉ ghi khi bản đã đọc vẫn hiện hành

```http
PATCH /v1/tasks/42 HTTP/1.1
Content-Type: application/json
If-Match: "task-42-json-r1-v7"

{"title":"Soạn tài liệu API"}
```

Nếu dữ liệu vẫn ở phiên bản 7:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "task-42-json-r1-v8"

{"id":42,"title":"Soạn tài liệu API","version":8}
```

Nếu một yêu cầu khác đã tạo phiên bản 8, yêu cầu còn giữ thẻ phiên bản 7 phải bị từ chối, không được tự động chuyển sang ghi phiên bản 8.

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/stale-task",
  "title": "Dữ liệu đã thay đổi",
  "status": 412,
  "detail": "Hãy tải bản hiện tại và đối chiếu trước khi gửi lại thay đổi."
}
```

Địa chỉ `api.example.com` trong ví dụ là địa chỉ minh họa cho loại lỗi, không phải dịch vụ cần gọi.

### Chọn mã trạng thái theo nguyên nhân

| Trường hợp | Phản hồi phù hợp |
|---|---|
| Endpoint bắt buộc điều kiện cập nhật nhưng yêu cầu không có điều kiện | `428 Precondition Required` |
| Điều kiện `If-Match` hợp lệ nhưng không khớp biểu diễn hiện tại | `412 Precondition Failed` |
| Xung đột nghiệp vụ, chẳng hạn không được sửa công việc đã đóng | `409 Conflict` |
| Hợp đồng dùng `expected_version` trong JSON và giá trị đã cũ | Có thể quy ước `409 Conflict`, kèm mã lỗi riêng |
| Không có tài nguyên trong phạm vi người dùng được phép thấy | Thường `404 Not Found`, theo chính sách che giấu sự tồn tại |
| JSON, kiểu dữ liệu hoặc cú pháp header không hợp lệ | Lỗi đầu vào theo hợp đồng, thường `400` hoặc `422` |

Không dùng `500` cho xung đột phiên bản bình thường, và không trả `200` với thông báo “không lưu được” trong body. Phía gọi cần phân biệt lỗi có thể đối chiếu dữ liệu với lỗi máy chủ hay lỗi kiểm tra đầu vào.

### Các chi tiết HTTP dễ bỏ sót

- `If-Match` dùng so sánh mạnh. Một thẻ yếu như `W/"task-42-json-r1-v7"` không thỏa điều kiện so sánh mạnh với thẻ trên.
- `If-None-Match` thường dùng để kiểm tra bộ nhớ đệm; với giá trị `*` nó còn có thể phục vụ tạo mới có điều kiện. Nó không thay cho `If-Match` khi muốn sửa một phiên bản cụ thể đã đọc.
- `If-Match: *` kiểm tra sự tồn tại của biểu diễn hiện tại, không xác nhận đúng phiên bản mà khách hàng đã đọc. Không coi nó là bảo vệ chống sửa từ bản cũ.
- Header có thể chứa một danh sách entity-tag, không chỉ một chuỗi. Dấu phẩy có thể nằm trong phần mờ của entity-tag. Adapter HTTP cần dùng bộ phân tích đúng cú pháp, không chỉ `split(',')` rồi bỏ dấu ngoặc kép.
- Xác thực, phân quyền và các kiểm tra thông thường vẫn áp dụng. ETag không phải thông tin đăng nhập và không được giúp người không có quyền dò dữ liệu hiện tại.
- Nếu ứng dụng web chạy khác origin, cấu hình CORS để phía gọi được gửi `If-Match` và đọc header `ETag`; đồng thời chỉ cho phép các origin theo chính sách của ứng dụng.

Một máy chủ có thể thiết kế chính sách không cho ghi mù và yêu cầu token phiên bản cụ thể. Chính sách này cần được mô tả rõ, bao gồm cách xử lý `If-Match: *`; không âm thầm coi dấu `*` như một số phiên bản.

## Sản phẩm mẫu: lõi cập nhật có điều kiện bằng Python và SQLite

Ví dụ dưới đây dùng thư viện chuẩn để làm rõ phần quyết định tính đúng đắn. Nó là lớp truy cập dữ liệu, **không phải một HTTP server hoàn chỉnh**. Router, xác thực, phân tích `If-Match`, ánh xạ lỗi và giao dịch nghiệp vụ lớn hơn nằm ở lớp ứng dụng.

Kịch bản đầu-cuối: tạo tệp SQLite tạm với công việc `42`, chủ sở hữu `9`, tiêu đề “Soạn tài liệu”, phiên bản `7`. Hai khách hàng giữ cùng phiên bản; A đổi tiêu đề thành “Soạn tài liệu API”, B muốn đổi thành “Soạn hướng dẫn triển khai”. Chương trình phải lưu A, từ chối B, giữ bản nháp B và đọc lại để chứng minh dữ liệu A không bị mất. Lưu toàn bộ khối Python dưới đây thành `optimistic_task_demo.py`, chạy bằng `python optimistic_task_demo.py`; không cần gói ngoài thư viện chuẩn. Bài học không yêu cầu giữ tệp cơ sở dữ liệu sau khi chạy.

Trong hợp đồng HTTP vừa nêu, adapter xác nhận ETag thuộc đúng tài nguyên và đúng định dạng biểu diễn, rồi chuyển điều kiện đó thành phiên bản mà lớp dữ liệu có thể kiểm tra. Nếu dùng hợp đồng JSON với `expected_version` thì cũng có thể gọi cùng hàm này, nhưng phải giữ quy ước lỗi riêng đã công bố.

```python
from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory


class TaskNotFound(Exception):
    pass


class VersionConflict(Exception):
    pass


def rename_task(
    database_path: str,
    *,
    owner_id: int,
    task_id: int,
    expected_version: int,
    title: str,
) -> dict:
    # owner_id phải đến từ danh tính đã xác thực, không tin giá trị tự khai
    # trong JSON. Chỉ title là trường được phép sửa trong ví dụ này.
    if type(expected_version) is not int or expected_version < 1:
        raise ValueError("expected_version must be a positive integer")
    if not isinstance(title, str) or not title.strip():
        raise ValueError("title must not be blank")
    if len(title) > 200:
        raise ValueError("title is too long")

    with closing(sqlite3.connect(database_path, timeout=3.0)) as connection:
        connection.row_factory = sqlite3.Row

        # Với chế độ giao dịch mặc định của sqlite3 trong ví dụ,
        # UPDATE mở giao dịch ghi. Context này commit nếu không có lỗi,
        # rollback nếu một ngoại lệ thoát khỏi khối.
        with connection:
            cursor = connection.execute(
                """
                UPDATE tasks
                SET title = ?, version = version + 1
                WHERE id = ? AND owner_id = ? AND version = ?
                """,
                (title, task_id, owner_id, expected_version),
            )

            if cursor.rowcount == 0:
                visible = connection.execute(
                    "SELECT 1 FROM tasks WHERE id = ? AND owner_id = ?",
                    (task_id, owner_id),
                ).fetchone()
                if visible is None:
                    raise TaskNotFound()
                raise VersionConflict()

            if cursor.rowcount != 1:
                raise RuntimeError("Unexpected affected-row count")

            row = connection.execute(
                """
                SELECT id, title, version
                FROM tasks
                WHERE id = ? AND owner_id = ?
                """,
                (task_id, owner_id),
            ).fetchone()
            result = dict(row)

        # Chỉ ra khỏi khối giao dịch thành công mới được trả kết quả.
        return result


def task_etag(task: dict) -> str:
    # Chỉ dùng khi toàn bộ hợp đồng biểu diễn r1 tuân thủ quy tắc phiên bản.
    return f'"task-{task["id"]}-json-r1-v{task["version"]}"'


def demo() -> None:
    with TemporaryDirectory() as directory:
        database_path = str(Path(directory) / "tasks.sqlite3")
        with closing(sqlite3.connect(database_path)) as connection:
            with connection:
                connection.execute(
                    """
                    CREATE TABLE tasks (
                        id INTEGER PRIMARY KEY,
                        owner_id INTEGER NOT NULL,
                        title TEXT NOT NULL,
                        version INTEGER NOT NULL CHECK (version >= 1)
                    )
                    """
                )
                connection.execute(
                    "INSERT INTO tasks VALUES (?, ?, ?, ?)",
                    (42, 9, "Soạn tài liệu", 7),
                )

        # Hai bản đọc đã hoàn tất trước lần ghi đầu tiên.
        a_version = b_version = 7
        b_draft = "Soạn hướng dẫn triển khai"
        saved = rename_task(
            database_path, owner_id=9, task_id=42,
            expected_version=a_version, title="Soạn tài liệu API",
        )
        assert saved == {"id": 42, "title": "Soạn tài liệu API", "version": 8}
        print("A:", saved, task_etag(saved))

        try:
            rename_task(
                database_path, owner_id=9, task_id=42,
                expected_version=b_version, title=b_draft,
            )
        except VersionConflict:
            print("B: VersionConflict; giữ bản nháp:", b_draft)
        else:
            raise AssertionError("B phải bị từ chối vì dùng phiên bản cũ")

        with closing(sqlite3.connect(database_path)) as connection:
            current = connection.execute(
                "SELECT title, version FROM tasks WHERE id = ? AND owner_id = ?",
                (42, 9),
            ).fetchone()
        assert current == ("Soạn tài liệu API", 8)
        print("Đã lưu:", current)
        # Dừng tại xung đột: không tự lấy phiên bản 8 rồi ghi đè bằng b_draft.


if __name__ == "__main__":
    demo()
```

Đầu ra mong đợi:

```text
A: {'id': 42, 'title': 'Soạn tài liệu API', 'version': 8} "task-42-json-r1-v8"
B: VersionConflict; giữ bản nháp: Soạn hướng dẫn triển khai
Đã lưu: ('Soạn tài liệu API', 8)
```

Nhánh ngoại lệ có thể lặp lại được bằng hai lời gọi tuần tự cùng token; nó chứng minh hợp đồng từ chối bản cũ, chưa chứng minh lịch thực thi song song. Các phép kiểm thử song song được trình bày riêng bên dưới. Khi chủ sở hữu sai hoặc công việc đã bị xóa, hàm ném `TaskNotFound` thay vì tiết lộ trạng thái cho người không được phép thấy.

Các điểm quan trọng của ví dụ:

1. **SQL có tham số.** Giá trị tiêu đề, ID và phiên bản không được nội suy vào SQL.
2. **Điều kiện phân quyền có mặt trong lệnh ghi.** Một ETag đúng không cho phép cập nhật công việc của người khác.
3. **Không đọc phiên bản rồi ghi vô điều kiện.** Chính câu `UPDATE` xác định yêu cầu nào thắng.
4. **Đọc kết quả trong cùng giao dịch.** Trả đúng trạng thái mà yêu cầu này vừa tạo, thay vì commit rồi `GET` lại và có thể lấy nhầm lần sửa tiếp theo.
5. **Đóng kết nối rõ ràng.** Context manager của kết nối xử lý commit/rollback nhưng không tự đóng kết nối; `closing` đảm nhiệm phần đó trong ví dụ.
6. **Lỗi commit không bị báo thành thành công.** Hàm chỉ trả sau khi khối giao dịch thoát thành công. Không tạo phản hồi `200` trước bước này.

`timeout=3.0` là thời gian chờ khóa của ví dụ, không phải hạn xử lý tổng thể của HTTP và không bảo đảm hết mọi lỗi tranh chấp. SQLite chỉ có một bên ghi tại một thời điểm; lỗi bận hoặc khóa cơ sở dữ liệu cần chính sách vận hành riêng, không được ánh xạ tất cả thành `VersionConflict`. Khi cấu hình giao dịch khác với mặc định, phải xác nhận lại các ranh giới begin/commit/rollback tương ứng.

Với PostgreSQL, MySQL hoặc ORM, giữ nguyên nguyên tắc so sánh-và-ghi nhưng dùng cú pháp, API giao dịch và cách đếm hàng của công cụ thực tế. Nếu `UPDATE` hỗ trợ mệnh đề `RETURNING`, có thể lấy dữ liệu mới ngay từ lệnh cập nhật. Nếu ORM hỗ trợ cột phiên bản, phải hiểu các đường cập nhật hàng loạt, SQL thô và tác vụ nền có đi qua cơ chế đó hay không.

### Adapter HTTP cần làm gì?

Ở mức luồng điều khiển, route cập nhật cần thực hiện:

```mermaid
flowchart TD
    A["Xác thực và xác định người dùng"] --> B["Kiểm tra tài nguyên và quyền"]
    B --> C["Kiểm tra dữ liệu và điều kiện HTTP"]
    C --> D["Chuyển ETag thành điều kiện phiên bản"]
    D --> E["UPDATE có điều kiện trong giao dịch"]
    E --> F{"Số hàng cập nhật?"}
    F -->|1| G["Đọc kết quả trong cùng giao dịch"]
    G --> H["Commit thành công"]
    H --> I["Trả biểu diễn và ETag mới"]
    F -->|0| J["Phân loại theo quyền rồi rollback"]
    J --> K["Trả 412 nếu bản hiện tại không khớp"]
    J --> L["Trả 404 nếu không thấy tài nguyên"]
    F -->|Khác| M["Rollback và báo lỗi nội bộ"]
```

Sơ đồ mô tả nhánh token hợp lệ đã đi qua kiểm tra đầu vào. Thiếu điều kiện dừng ở `428`; lỗi xác thực hoặc phân quyền dừng theo chính sách; lỗi khóa, lỗi commit hay số hàng bất thường đi qua xử lý lỗi cơ sở dữ liệu, không được báo `200` hoặc gộp thành `412`.

Những kiểm tra đọc ở đầu luồng không thay thế điều kiện trong `UPDATE`. Quyền hoặc trạng thái có thể thay đổi giữa các bước; điều kiện quan trọng cho phép ghi phải được thực thi lại tại ranh giới ghi hoặc được bảo vệ bằng giao dịch phù hợp.

Không ghép tùy tiện nhiều lần gọi `rename_task` để tạo một nghiệp vụ “tất cả cùng thành công”: mỗi lần gọi trong ví dụ có một kết nối và một giao dịch riêng. Với nghiệp vụ nhiều bước, truyền cùng một giao dịch qua lớp ứng dụng và chỉ commit khi toàn bộ nghiệp vụ hoàn tất.

## Khi cần khóa bi quan và giao dịch nhiều bản ghi

**Khóa bi quan** giữ khóa trong một giao dịch ngắn để những thao tác cạnh tranh phải chờ hoặc thất bại theo chính sách. Nó hữu ích khi cần đọc dữ liệu hiện tại, quyết định rồi ghi nhiều thay đổi liên quan.

Ví dụ minh họa trên PostgreSQL:

```sql
BEGIN;

SELECT id, available
FROM inventory
WHERE id = :inventory_id
FOR UPDATE;

-- Ứng dụng kiểm tra dữ liệu, rồi ghi thay đổi trong cùng giao dịch.
-- Nếu không đủ hàng, rollback thay vì tiếp tục.

UPDATE inventory
SET available = available - :quantity,
    version = version + 1
WHERE id = :inventory_id
  AND available >= :quantity;

COMMIT;
```

Đây là sơ đồ giao dịch, không phải một khối SQL tự kiểm tra mọi nhánh nghiệp vụ. Ứng dụng vẫn phải xác thực số lượng, xử lý hàng không tồn tại, kiểm tra số hàng cập nhật và rollback khi điều kiện không đạt. Cú pháp `SELECT` có mệnh đề `FOR UPDATE` không dùng được nguyên dạng với SQLite.

Các quy tắc thực hành:

- Giữ giao dịch ngắn. Không đợi người dùng nhập liệu, gọi API bên ngoài lâu hoặc gửi email trong lúc giữ khóa.
- Khóa nhiều hàng theo một thứ tự nhất quán, chẳng hạn tăng dần theo ID, để giảm nguy cơ deadlock.
- Đặt giới hạn chờ khóa và có cách phản hồi khi quá hạn. Đừng để worker bị treo không giới hạn.
- Khóa hàng đã tồn tại không tự khóa được “một hàng chưa tồn tại”. Bài toán tạo duy nhất hoặc giới hạn tổng có thể cần unique constraint, một hàng tổng hợp để khóa hoặc mức cô lập khác.
- Giữ khóa trong yêu cầu cập nhật hiện tại không bảo vệ một biểu mẫu đã đọc từ lâu. Nếu vẫn cần phát hiện bản biểu mẫu cũ, phải kiểm tra phiên bản bên cạnh việc khóa.

### Bất biến nhiều hàng không nằm trong một token

Giả sử một ca trực bắt buộc có ít nhất một người. Hai giao dịch cùng thấy hai người đang trực; mỗi giao dịch tắt cờ trực của một người khác nhau. Hai câu `UPDATE` đều có phiên bản đúng trên hàng riêng của mình nhưng cuối cùng không còn ai trực. Đây là kiểu bất thường thường được gọi là **write skew**.

Tùy cơ sở dữ liệu và mô hình, có thể giải quyết bằng:

- Khóa chung một hàng đại diện cho ca trực trước khi kiểm tra và sửa.
- Khóa đầy đủ các hàng có liên quan theo cùng thứ tự, nếu tập hàng cần bảo vệ được xác định và không bị thay đổi ngoài quy tắc.
- Thiết kế lại dữ liệu hoặc ràng buộc để cơ sở dữ liệu thực thi được bất biến.
- Dùng giao dịch `SERIALIZABLE` khi phù hợp và chuẩn bị thực hiện lại toàn bộ giao dịch bị hủy vì xung đột tuần tự hóa.

Không khẳng định `READ COMMITTED`, `REPEATABLE READ` hay một lời gọi `transaction()` tự động ngăn mọi loại mất cập nhật. Hiệu quả phụ thuộc vào cơ sở dữ liệu, mức cô lập và chính xác chuỗi lệnh được thực thi.

## Giải quyết xung đột ở phía gọi

Nhận `412` là hệ thống đã bảo vệ dữ liệu, nhưng sản phẩm vẫn cần giúp người dùng lưu được ý định của họ.

Phía gọi nên giữ ba bản:

- **Bản gốc:** dữ liệu và ETag lúc bắt đầu sửa.
- **Bản đang sửa:** thay đổi chưa lưu của người dùng.
- **Bản hiện tại:** dữ liệu tải mới sau khi phát hiện xung đột.

Ví dụ:

```text
Bản gốc:      title = "Soạn tài liệu",     assignee = "An"
Bản đang sửa: title = "Soạn tài liệu API", assignee = "An"
Bản hiện tại: title = "Soạn tài liệu",     assignee = "Bình"
```

Nếu hai trường độc lập theo nghiệp vụ, giao diện có thể đề nghị giữ tiêu đề mới và giữ người phụ trách Bình. Nếu cả hai cùng sửa tiêu đề, cần cho người dùng chọn hoặc chỉnh lại. Ngay cả với hai trường khác nhau, cũng không tự trộn khi chúng có ràng buộc liên quan.

Sau khi đối chiếu, gửi yêu cầu mới với ETag của bản hiện tại. Yêu cầu này vẫn có thể xung đột lần nữa; đây không phải lý do bỏ điều kiện kiểm tra.

Các hành vi cần tránh:

- Tự tải ETag mới rồi gửi lại nguyên biểu mẫu cũ mà không đối chiếu. Việc đó chỉ biến mất cập nhật thành một chuỗi hai yêu cầu.
- Xóa nội dung người dùng vừa nhập khi tải lại dữ liệu.
- Cho nút “Ghi đè” ngầm bỏ `If-Match`. Nếu nghiệp vụ cho phép ghi đè có chủ ý, cần hành vi rõ ràng, quyền phù hợp và vẫn tránh ghi đè một thay đổi mới hơn mà người dùng chưa được xem.
- Thông báo chung chung “Có lỗi xảy ra”. Nên nói dữ liệu đã thay đổi và chỉ rõ cách xem bản mới, so sánh hoặc lưu bản nháp.

Đối với ứng dụng Python dòng lệnh, nguyên tắc tương tự: xuất thông báo xung đột, giữ tệp chỉnh sửa tạm và cho phép người dùng đối chiếu; không tự cập nhật token rồi ghi lại im lặng.

## PATCH, retry và tác vụ nền không tự giải quyết đồng thời

### PATCH chỉ thu hẹp phạm vi, không làm xung đột biến mất

`PATCH` chỉ gửi trường thay đổi có thể tránh ghi đè các trường không liên quan. Nhưng hai yêu cầu cùng sửa `title` thành hai giá trị khác nhau vẫn có thể đè nhau. Một phép JSON Patch có thao tác `test` cũng chỉ an toàn khi điều kiện và phần sửa được thực hiện nguyên tử tại máy chủ, không phải kiểm tra rồi ghi rời rạc.

Các phép gán như “đặt `available` thành 8” khác với lệnh “giảm `available` đi 2”. Lệnh tương đối giảm nhu cầu gửi bản chụp cũ, nhưng phải có điều kiện nghiệp vụ và có thể cần chống thực thi lặp.

### Phân biệt xung đột dữ liệu với lỗi có thể thử lại

| Nguyên nhân | Cách xử lý |
|---|---|
| Token phiên bản cũ | Đối chiếu dữ liệu; không thử lại mù |
| Deadlock hoặc lỗi tuần tự hóa có thể thử lại | Rollback rồi thử lại toàn bộ giao dịch với số lần giới hạn |
| Hết thời gian chờ khóa | Áp dụng chính sách tải và giới hạn thử lại; theo dõi nguyên nhân |
| Mất kết nối sau khi đã gửi yêu cầu | Kết quả có thể chưa biết; xác minh hoặc dùng cơ chế chống lặp đã thiết kế |
| Vi phạm nghiệp vụ | Trả lỗi nghiệp vụ; không lặp lại với cùng dữ kiện |

Chỉ thử lại tự động khi thao tác thực sự an toàn để thực hiện lại. Dùng khoảng chờ tăng dần có nhiễu ngẫu nhiên, ngân sách thời gian và giới hạn số lần. Không bắt mọi ngoại lệ cơ sở dữ liệu rồi thử lại vô hạn.

### Idempotency key giải quyết câu hỏi khác

Khóa chống lặp trả lời: “Đây có phải cùng một yêu cầu đã xử lý chưa?”. Token phiên bản trả lời: “Dữ liệu mà yêu cầu dựa vào có còn hiện hành không?”. Một API tạo đơn hàng có thể cần cả hai.

Nếu cập nhật đã commit nhưng phản hồi bị mất, việc gửi lại với ETag cũ có thể nhận `412` dù lần đầu đã thành công. Máy chủ và khách hàng cần có cách xác minh kết quả, hoặc dùng hợp đồng chống lặp cho những lệnh đòi hỏi điều đó. Không suy luận từ `412` rằng lần thử trước chắc chắn chưa làm gì.

### Tác vụ nền cũng là một bên ghi

Một worker nền đọc công việc ở phiên bản 7 rồi xử lý chậm có thể trở lại sau khi API đã tạo phiên bản 8. Khi muốn ghi kết quả tính từ bản 7, worker phải kiểm tra phiên bản hoặc xác định lại dữ kiện đầu vào.

Nếu cập nhật dữ liệu và phát sự kiện phải đi cùng nhau, việc “commit rồi gửi sự kiện” có cửa sổ mất sự kiện, còn “gửi rồi commit” có thể phát sự kiện cho giao dịch đã rollback. Mẫu transactional outbox lưu sự kiện cùng giao dịch là một lựa chọn, kết hợp với cơ chế chống xử lý lặp ở bên nhận. Không gửi thông báo bên ngoài trước khi biết giao dịch dữ liệu đã thành công.

Khóa trong tiến trình như `threading.Lock` hoặc `asyncio.Lock` chỉ phối hợp được các bên thật sự dùng chung khóa đó. Nó không bảo vệ giữa nhiều worker, nhiều máy hay một tác vụ CLI riêng. Chạy một worker tạm thời cũng không phải giải pháp hợp đồng cho biểu mẫu đã cũ.

## Kiểm thử bằng lịch xen kẽ có chủ đích

Kiểm thử tuần tự một khách hàng không đủ chứng minh an toàn đồng thời. Cần kiểm tra cả hợp đồng HTTP lẫn điểm nguyên tử trong cơ sở dữ liệu.

### Ca cơ bản: chỉ một cập nhật từ cùng phiên bản được nhận

Chuẩn bị công việc 42 ở phiên bản 7:

1. A đọc công việc, giữ ETag phiên bản 7.
2. B đọc công việc, cũng giữ ETag phiên bản 7.
3. A gửi thay đổi với ETag đó và nhận `200`, phiên bản 8.
4. B gửi thay đổi khác với ETag cũ và nhận `412`.
5. Đọc lại: dữ liệu của A còn nguyên, phiên bản vẫn là 8.
6. B đối chiếu, gửi thay đổi đã quyết định với ETag phiên bản 8; nếu không có lần ghi khác, nhận phiên bản 9.

Một bài kiểm thử mức kho dữ liệu có thể gọi `rename_task` hai lần với cùng `expected_version=7`: lần đầu thành công, lần hai ném `VersionConflict`. Ca này kiểm tra logic token, nhưng chưa thay cho kiểm thử chạy song song thực sự.

### Ca song song thực sự

- Dùng hai kết nối cơ sở dữ liệu độc lập và hai luồng hoặc tiến trình thực hiện yêu cầu.
- Cho cả hai hoàn tất bước đọc trước khi mở cổng đồng bộ để bắt đầu cập nhật.
- Khẳng định có đúng một cập nhật thành công với cùng phiên bản dự kiến; bên còn lại báo xung đột sau khi các lỗi tranh chấp tạm thời đã được xử lý theo chính sách thử nghiệm.
- Khẳng định dữ liệu cuối khớp hoàn toàn với một yêu cầu thắng, không pha trộn ngoài quy tắc, và phiên bản chỉ tăng theo số cập nhật được chấp nhận.
- Với SQLite, dùng cùng một tệp cơ sở dữ liệu thử nghiệm. Hai kết nối `:memory:` thông thường tạo hai cơ sở dữ liệu khác nhau và không mô phỏng tranh chấp cần kiểm tra.

Không chỉ chèn `sleep` rồi hy vọng tạo được lịch chạy mong muốn. Dùng barrier hoặc sự kiện đồng bộ để kiểm soát thời điểm hai bên vượt qua bước đọc. Chạy thêm kiểm thử trên đúng hệ quản trị và mức cô lập dự kiến dùng khi triển khai.

### Các ca biên cần có

| Ca kiểm thử | Điều cần xác nhận |
|---|---|
| Thiếu điều kiện cập nhật | Bị từ chối theo hợp đồng, dữ liệu không đổi |
| ETag yếu, sai tài nguyên hoặc sai biến thể | Không được coi là khớp mạnh |
| Một trong nhiều entity-tag khớp | Được xử lý đúng ngữ nghĩa header nếu endpoint hỗ trợ hợp đồng đó |
| Tài nguyên bị xóa sau lần đọc | Không tái tạo ngầm hoặc sửa nhầm tài nguyên mới |
| Token đúng nhưng người dùng không có quyền | Không ghi và không làm lộ dữ liệu hiện tại |
| Giao dịch rollback hoặc commit lỗi | Không trả thành công, không tăng phiên bản đã lưu |
| Worker nền cập nhật trước yêu cầu web | Yêu cầu dựa trên bản cũ vẫn bị phát hiện |
| Gửi lại sau khi mất phản hồi | Không hiểu nhầm kết quả và không lặp tác dụng phụ ngoài hợp đồng |
| Cập nhật nhiều hàng, một bước thất bại | Toàn bộ nghiệp vụ rollback nếu hợp đồng yêu cầu nguyên tử |
| Tăng tồn kho rồi giảm cùng lúc | Bất biến số lượng được giữ, không chỉ phiên bản đơn lẻ |

## Đưa vào vận hành mà không tạo đường ghi ngoại lệ

Khi bổ sung cơ chế này cho ứng dụng đang chạy, khó nhất thường là các đường cập nhật không nằm trong route chính.

1. **Kiểm kê bên ghi:** API cũ, API mới, tác vụ nền, script nhập liệu, thao tác quản trị và ORM bulk update.
2. **Bổ sung phiên bản cho dữ liệu hiện có:** có giá trị khởi đầu hợp lệ và quy tắc không null; triển khai migration theo công cụ của dự án.
3. **Cho phép đọc token:** trả phiên bản hoặc ETag nhất quán với dữ liệu đã đọc.
4. **Cập nhật bên ghi:** mọi thay đổi thuộc phạm vi phiên bản phải tăng token; những bên dựa trên bản chụp cũ phải dùng điều kiện so sánh.
5. **Nâng cấp khách hàng:** giữ token, xử lý xung đột và bảo toàn bản đang sửa trước khi bắt buộc điều kiện ở API.
6. **Đóng đường ghi mù:** một client cũ tiếp tục ghi vô điều kiện vẫn có thể phá cơ chế mới. Nếu cần giai đoạn chuyển tiếp, phải ghi rõ giới hạn bảo vệ trong giai đoạn đó.

Theo dõi ít nhất tỷ lệ `412` hoặc lỗi phiên bản theo endpoint, thời gian chờ khóa, deadlock, lỗi tuần tự hóa và số lần retry. Tỷ lệ xung đột tăng có thể phản ánh bản ghi quá “nóng”, biểu mẫu giữ quá lâu hoặc token quá thô; không nhất thiết là lỗi cơ sở dữ liệu.

Log có thể ghi request ID, loại thao tác, ID tài nguyên trong phạm vi được phép và phiên bản dự kiến. Tránh ghi toàn bộ body, token xác thực hoặc dữ liệu nhạy cảm chỉ để điều tra một xung đột. Không tự động thử lại đến khi tỷ lệ lỗi đẹp hơn nhưng dữ liệu bị ghi đè.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Đọc phiên bản trong Python rồi `UPDATE` chỉ theo ID | Có khe hở giữa kiểm tra và ghi; cả A và B có thể cùng vượt kiểm tra | Đưa `version = :expected_version` vào `WHERE`, tăng phiên bản trong cùng câu lệnh và kiểm tra số hàng |
| Bọc route bằng `threading.Lock` rồi kết luận an toàn | Worker khác, CLI và máy khác không chia sẻ khóa; dữ liệu vẫn bị ghi đè | Đặt điều kiện tại cơ sở dữ liệu; dùng khóa trong tiến trình chỉ cho tài nguyên thật sự dùng chung trong tiến trình đó |
| Chỉ API tăng phiên bản, script nhập liệu ghi trực tiếp nội dung | Token cũ vẫn có vẻ hợp lệ sau khi script thay dữ liệu | Cho mọi đường ghi tăng phiên bản cùng giao dịch; thêm kiểm thử đường ghi nền và quản trị |
| Nhận `412`, tự `GET` token mới rồi gửi lại nguyên bản nháp | Mất ý nghĩa đối chiếu; thao tác tự động ghi đè dữ liệu người khác | Giữ bản gốc, bản nháp và bản mới; chỉ gửi yêu cầu mới sau khi người dùng hoặc quy tắc nghiệp vụ đã quyết định cách trộn |
| Coi `If-Match: *` là xác nhận phiên bản đã đọc | Dấu `*` chỉ kiểm tra tồn tại; bất kỳ bản hiện tại nào cũng có thể qua điều kiện | Với endpoint cấm ghi mù, công bố chính sách yêu cầu entity-tag cụ thể và từ chối wildcard theo hợp đồng |
| Dùng ETag đúng để bỏ qua kiểm tra chủ sở hữu | Token không phải quyền truy cập; có thể sửa tài nguyên ngoài phạm vi được phép | Lấy `owner_id` từ danh tính đã xác thực và đặt điều kiện quyền trong lệnh ghi; không thấy tài nguyên thì theo chính sách `404` |
| Bắt mọi `sqlite3.Error` rồi trả `412` | Lỗi khóa, lỗi hạ tầng và lỗi giao dịch bị che thành xung đột phiên bản; khách hàng xử lý sai | Chỉ ánh xạ `VersionConflict` sang `412`; rollback lỗi dữ liệu, phân loại lỗi vận hành riêng và chỉ báo thành công sau commit |

## Bài thực hành

### Bài 1. Một câu lệnh so sánh-và-ghi

Đầu vào: bảng `tasks` như sản phẩm mẫu, hàng `(id=42, owner_id=9, title="Soạn tài liệu", version=7)`, người dùng đã xác thực là `9`. Yêu cầu muốn đặt tiêu đề “Soạn tài liệu API” với phiên bản dự kiến `7`. Viết câu SQL có tham số và nêu số hàng, tiêu đề, phiên bản sau lần ghi thứ nhất và sau khi gửi lại cùng token. Đầu ra phải chỉ rõ điều kiện chống ghi đè và vì sao lần gửi lại không được tăng phiên bản.

### Bài 2. Phân loại lỗi HTTP mà không ghi dữ liệu

Xét bốn yêu cầu độc lập, mỗi ca bắt đầu từ tài nguyên riêng ở phiên bản `8`. Endpoint yêu cầu ETag cụ thể; xác thực hợp lệ; quyền truy cập được kiểm tra trước điều kiện cập nhật. Đề xuất mã HTTP và xác nhận dữ liệu không đổi cho từng ca: (a) người có quyền không gửi `If-Match`; (b) người có quyền gửi ETag mạnh phiên bản `7`; (c) người có quyền gửi đúng ETag `8` nhưng công việc đã đóng và quy tắc nghiệp vụ cấm sửa; (d) người không có quyền gửi đúng ETag `8`, chính sách che giấu sự tồn tại. Phân biệt trường hợp nào đòi đối chiếu dữ liệu, trường hợp nào cần sửa yêu cầu hoặc quyền.

### Bài 3. Kiểm thử biên của lớp dữ liệu

Mỗi ca dùng cơ sở dữ liệu mới với hàng `42/9/"Soạn tài liệu"/7`. Thiết kế bảng kiểm thử cho `rename_task` với bốn đầu vào: (a) chủ sở hữu `10`, phiên bản `7`; (b) chủ sở hữu `9`, phiên bản `6`; (c) chủ sở hữu `9`, `expected_version=True`; (d) chủ sở hữu `9`, phiên bản `7`, tiêu đề chỉ có khoảng trắng. Các ca (a)–(c) dùng tiêu đề hợp lệ “Tên mới”. Đầu ra gồm ngoại lệ mong đợi, trạng thái hàng sau lời gọi và ít nhất một phép khẳng định cho mỗi ca. Giải thích tại sao kiểm tra số nguyên phải loại `bool`.

### Bài 4. Bảo vệ màn hình đổi tiêu đề

Thiết kế endpoint đổi tiêu đề công việc với các quy tắc:

- Dữ liệu ban đầu: công việc `id=42`, người sở hữu đã xác thực có `owner_id=9`, tiêu đề “Soạn tài liệu”, phiên bản 7.
- Chỉ được sửa `title`, không nhận `owner_id` hay `version` như trường được phép gán.
- `GET` trả biểu diễn tối giản và ETag mạnh tương ứng.
- `PATCH` yêu cầu điều kiện phiên bản; thiếu điều kiện bị từ chối.
- Hai người được phép thao tác trên cùng tài nguyên trong tình huống mô phỏng đều bắt đầu từ phiên bản 7. Người thứ nhất muốn lưu “Soạn tài liệu API”, người thứ hai muốn lưu “Soạn hướng dẫn triển khai”.

Hãy viết hợp đồng request/response, câu SQL cập nhật, ánh xạ lỗi và một kiểm thử xen kẽ. Sau đó mô tả cách giao diện giữ lại tiêu đề chưa lưu của người thứ hai.

## Câu hỏi tự kiểm tra

1. Vì sao đặt bước đọc và bước ghi vào một giao dịch chưa đủ để bảo vệ một biểu mẫu mở từ mười phút trước?
2. `If-Match` khác `If-None-Match` thế nào khi muốn sửa đúng bản đã đọc? Vì sao `If-Match: *` không đủ cho mục tiêu đó?
3. Khi nào nên dùng `SET value = value + 1` thay cho gửi lại giá trị tuyệt đối? Nó đã chống thực thi lặp do mất kết nối chưa?
4. Vì sao phiên bản từng hàng đúng vẫn có thể vi phạm quy tắc “ít nhất một người trực”?
5. Nhận `412` sau khi gửi lại có chứng minh lần gọi trước chưa commit không? Nên xác minh bằng cách nào?
6. Khi nào bộ đếm phiên bản một hàng chưa đủ để làm ETag mạnh cho một phản hồi JSON?

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

**Bài 1.** Dùng câu lệnh dưới đây với tham số tiêu đề mới, ID `42`, người dùng `9` và phiên bản `7`:

```sql
UPDATE tasks
SET title = :title, version = version + 1
WHERE id = :task_id
  AND owner_id = :authenticated_owner_id
  AND version = :expected_version;
```

Lần đầu cập nhật một hàng, tạo tiêu đề “Soạn tài liệu API”, phiên bản `8`. Lần thứ hai với token `7` cập nhật không hàng nào; dữ liệu vẫn ở phiên bản `8`. Điều kiện được cơ sở dữ liệu kiểm tra cùng lần ghi nên không có khoảng hở đọc–kiểm tra–ghi; không được lấy giá trị phiên bản từ khách hàng để gán ngược vào cột.

**Bài 2.** (a) `428`: thiếu điều kiện bắt buộc, khách hàng cần đọc và gửi token. (b) `412`: điều kiện hợp lệ đã cũ, cần tải bản mới và đối chiếu. (c) `409`: điều kiện phiên bản đúng nhưng vi phạm quy tắc trạng thái, cần giải quyết nghiệp vụ thay vì đổi token. (d) `404`: theo chính sách che giấu tài nguyên ngoài quyền, không trả dữ liệu hay ETag hiện tại. Cả bốn ca đều không đổi nội dung hoặc phiên bản; `412` không đồng nghĩa với lỗi máy chủ cần retry mù.

**Bài 3.** Mỗi hàng của bảng sau chạy trên trạng thái khởi tạo riêng; sau khi bắt đúng ngoại lệ, đọc lại qua kết nối kiểm thử có quyền và khẳng định `row == ("Soạn tài liệu", 7)`.

| Ca | Ngoại lệ cần khẳng định | Vì sao |
|---|---|---|
| a | `TaskNotFound` | Điều kiện chủ sở hữu trong cả `UPDATE` và truy vấn phân loại không khớp |
| b | `VersionConflict` | Hàng vẫn nhìn thấy trong phạm vi quyền nhưng phiên bản không khớp |
| c | `ValueError` | `type(True) is not int`; `isinstance(True, int)` lại là đúng vì `bool` là lớp con của `int` |
| d | `ValueError` | `title.strip()` rỗng; kiểm tra đầu vào dừng trước câu ghi |

Có thể dùng `with self.assertRaises(TaskNotFound):` và các ngoại lệ tương ứng trong `unittest.TestCase`, rồi `self.assertEqual(row, ("Soạn tài liệu", 7))`. Với ca c và d, không chỉ kiểm tra ngoại lệ: phép đọc lại chứng minh dữ liệu không bị đụng tới khi đầu vào bị từ chối.

**Bài 4.** Một hợp đồng hợp lệ là `GET /v1/tasks/42` trả `200`, body `{"id":42,"title":"Soạn tài liệu","version":7}` và `ETag: "task-42-json-r1-v7"`. Hai yêu cầu PATCH cùng gửi header này nhưng body lần lượt là `{"title":"Soạn tài liệu API"}` và `{"title":"Soạn hướng dẫn triển khai"}`. Dùng câu SQL của Bài 1; mỗi route chỉ nhận `title`, lấy chủ sở hữu từ xác thực, commit trước khi trả kết quả. Ánh xạ thiếu header → `428`, token cũ → `412`, ngoài quyền hoặc không tồn tại → `404`, dữ liệu sai → lỗi đầu vào đã công bố.

Kiểm thử xen kẽ theo thứ tự: A đọc → B đọc → A PATCH → B PATCH → đọc lại. Kỳ vọng:

- Request thành công đầu tiên tạo phiên bản 8, không phải 9.
- Request thứ hai dùng token cũ phải bị từ chối, và không làm dữ liệu hay phiên bản thay đổi.
- Câu SQL có cả ID, phạm vi quyền và phiên bản trong `WHERE`; tăng phiên bản ở cùng lệnh ghi.
- Token chỉ là điều kiện, không phải bằng chứng được cấp quyền.
- Người thứ hai phải xem và đối chiếu bản 8 trước khi quyết định gửi tiếp. Nếu gửi tiếp với điều kiện bản 8 và không có cập nhật khác, kết quả là phiên bản 9.
- Không dùng khóa trong một tiến trình Python làm bằng chứng rằng triển khai nhiều worker sẽ an toàn.

Giao diện giữ nguyên bản gốc và chuỗi “Soạn hướng dẫn triển khai” trong bản nháp, tải bản `8` sang vùng so sánh chứ không ghi đè ô đang sửa. Nếu hai bên sửa cùng tiêu đề, yêu cầu người dùng quyết định; chỉ sau quyết định mới dùng ETag `8` để gửi lại. Ngoài lịch xác định trên, thêm ca song song với hai kết nối, barrier sau khi cả hai đọc xong và kỳ vọng đúng một lần ghi thành công; xử lý lỗi khóa tạm thời theo chính sách thử nghiệm thay vì coi chúng mặc nhiên là `412`.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Giao dịch của yêu cầu lưu không bảo vệ khoảng thời gian người dùng đã giữ bản cũ ngoài cơ sở dữ liệu. Cần gửi lại token của bản đã đọc và kiểm tra ngay trong lệnh ghi; không giữ giao dịch mở chờ người dùng.
2. `If-Match` yêu cầu biểu diễn hiện tại khớp mạnh một thẻ đã gửi, còn `If-None-Match` kiểm tra điều ngược lại, thường cho cache hoặc tạo mới có điều kiện. Dấu `*` của `If-Match` chỉ yêu cầu tài nguyên tồn tại nên không phát hiện bản biểu mẫu cũ.
3. Dùng phép tăng tương đối khi ý định là tăng thêm một đơn vị, tránh hai bên cùng tính từ giá trị cũ. Nó không chống lặp: nếu cùng ý định được xử lý hai lần sẽ tăng hai lần; cần xác minh hoặc hợp đồng chống lặp riêng.
4. Mỗi token chỉ bảo vệ hàng của nó; hai giao dịch có thể sửa hai hàng khác nhau và cùng phá bất biến trên tập hàng. Cần điểm khóa chung, ràng buộc phù hợp hoặc mức cô lập đủ mạnh kèm retry toàn giao dịch.
5. Không. Lần đầu có thể đã commit nhưng phản hồi bị mất, khiến token cũ thất bại ở lần sau. Đọc lại để đối chiếu kết quả chỉ khi dữ liệu cho phép xác định đủ ý nghĩa; với lệnh có tác dụng phụ, dùng trạng thái thao tác hoặc idempotency key theo hợp đồng, không suy đoán từ một tiêu đề trùng nhau.
6. Khi biểu diễn còn phụ thuộc dữ liệu liên quan, trường tính toán, định dạng hoặc biến thể thay đổi mà token hàng không đổi. ETag mạnh phải đổi khi các byte biểu diễn thay đổi; có thể cần phiên bản biến thể hoặc băm chính biểu diễn.

</details>

## Checklist trước khi xuất bản

- [ ] Câu ghi có điều kiện phiên bản cùng ID và phạm vi quyền; không còn đường đọc–kiểm tra rồi ghi mù.
- [ ] Mọi đường ghi thuộc phạm vi tài nguyên, kể cả CLI và tác vụ nền, tăng phiên bản trong cùng giao dịch.
- [ ] Hợp đồng mô tả rõ token cụ thể, thiếu token, wildcard, thẻ yếu, danh sách thẻ và biến thể biểu diễn.
- [ ] ETag trả về tương ứng đúng body; dữ liệu liên quan hoặc đổi định dạng không giữ nhầm cùng thẻ mạnh.
- [ ] Kiểm thử chứng minh hai yêu cầu cùng token chỉ có một lần ghi được chấp nhận; yêu cầu thua không tăng phiên bản.
- [ ] Có ca không tồn tại, ngoài quyền, đầu vào sai và tài nguyên bị xóa; không lộ ETag qua lỗi phân quyền.
- [ ] Commit/rollback và lỗi khóa được kiểm tra; không trả thành công trước commit hoặc gộp lỗi vận hành vào `412`.
- [ ] Bất biến nhiều hàng được bảo vệ bằng cơ chế riêng và kiểm thử trên hệ quản trị, mức cô lập triển khai thực tế.
- [ ] Phía gọi giữ bản nháp, đối chiếu khi xung đột và không tự lấy token mới để ghi đè; retry có giới hạn đúng loại lỗi.
- [ ] Có số đo xung đột, chờ khóa và retry; log không ghi body nhạy cảm hay token xác thực.

## Ghi nhớ

Điểm cốt lõi là đặt quyết định “được phép ghi hay không” tại nơi dữ liệu thực sự thay đổi. Phía khách hàng giữ điều kiện đã đọc; API truyền đạt điều kiện và lỗi rõ ràng; cơ sở dữ liệu thực thi kiểm tra cùng lần ghi. Khi ba phần này thống nhất, xung đột được phát hiện và xử lý thay vì trở thành mất dữ liệu âm thầm.

## Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics, If-Match](https://www.rfc-editor.org/rfc/rfc9110.html#section-13.1.1): tra cứu so sánh mạnh, danh sách entity-tag, wildcard và cách đánh giá điều kiện HTTP.
- [RFC 6585 — 428 Precondition Required](https://www.rfc-editor.org/rfc/rfc6585.html#section-3): tra cứu yêu cầu cập nhật có điều kiện để tránh mất cập nhật và ý nghĩa mã `428`.
- [Python — sqlite3](https://docs.python.org/3/library/sqlite3.html): tra cứu `connect`, giao dịch, context manager, `rowcount` và việc đóng kết nối khi triển khai ví dụ.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): tra cứu khóa hàng, `FOR UPDATE` và deadlock khi bảo vệ nghiệp vụ nhiều bước.
- [SQLAlchemy — Configuring a Version Counter](https://docs.sqlalchemy.org/en/20/orm/versioning.html): tra cứu cột phiên bản của ORM và giới hạn với các thao tác cập nhật hoặc xóa hàng loạt.
