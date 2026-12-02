# SQL error không lộ schema

> **Chương:** SQL injection  
> **Bài học:** SQL error không lộ schema  
> **Phạm vi:** Application Security — Injection Prevention

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao lỗi SQL có thể tiết lộ tên bảng, cột, constraint, câu truy vấn và thông tin cấu hình database.
2. Phân biệt **lỗ hổng SQL injection** với **rò rỉ thông tin qua thông báo lỗi**: che lỗi giúp giảm tiết lộ nhưng không sửa lỗi ghép truy vấn.
3. Nhận diện các kênh rò rỉ qua HTTP, GraphQL, HTML, log, APM, job background và các hệ thống trả kết quả trung gian.
4. Thiết kế **error boundary** giữ thông báo cho người dùng ngắn gọn, ổn định, trong khi vẫn cung cấp mã tương quan cho vận hành.
5. Dùng parameterized query, kiểm soát quyền database, xử lý lỗi theo loại và quan sát hệ thống an toàn.
6. Viết kiểm thử xác nhận đầu vào lỗi không làm lộ schema, stack trace, SQL raw, tham số nhạy cảm hoặc dữ liệu của tenant khác.

## 1. Ý nghĩa của "SQL error không lộ schema"

**Schema** là mô hình cấu trúc của cơ sở dữ liệu: bảng, cột, kiểu dữ liệu, ràng buộc, chỉ mục, khóa và quan hệ giữa các đối tượng. Trong thực tế, một thông báo lỗi SQL còn có thể làm lộ những thông tin nằm ngoài schema, chẳng hạn:

- Câu SQL đầy đủ, tên database, tên schema hoặc alias.
- Giá trị tham số người dùng, token hoặc bí mật vô tình được ghi kèm truy vấn.
- Đường dẫn mã nguồn, stack trace, tên framework/driver và phiên bản hệ quản trị.
- Chi tiết constraint, khóa duy nhất, bảng hoặc cột mà người dùng không được biết.
- Dấu hiệu tồn tại của tài khoản, bản ghi hay tài nguyên nhạy cảm qua mã lỗi và thời gian trả lời.

Nguyên tắc **"SQL error không lộ schema"** yêu cầu ứng dụng không trả những chi tiết nội bộ này cho đối tượng không có quyền, kể cả khi câu truy vấn bị lỗi.

Ví dụ hai kiểu phản hồi cho cùng một lỗi nội bộ:

```text
KHÔNG AN TOÀN — response gửi tới client:
HTTP/1.1 500 Internal Server Error
{
  "error": "SQLITE_ERROR: no such column: users.internal_notes",
  "query": "SELECT id, internal_notes FROM users WHERE ..."
}

AN TOÀN HƠN — response gửi tới client:
HTTP/1.1 500 Internal Server Error
{
  "error": {
    "code": "INTERNAL_ERROR",
    "message": "Không thể xử lý yêu cầu.",
    "requestId": "e8d64f1bb1f24f4fa3a8d56db73c29da"
  }
}
```

Phản hồi thứ hai giúp người dùng biết yêu cầu thất bại và có **request ID** để bộ phận vận hành tra cứu, nhưng không cung cấp cấu trúc bảng/cột hoặc câu SQL. Thông báo ở ví dụ này chỉ là hình thức minh họa, không phải chuẩn bắt buộc cho mọi API.

**Quan trọng:** Che thông tin lỗi là **giảm khả năng tiết lộ thông tin**, không bảo đảm ứng dụng không có SQL injection. Nếu dữ liệu vẫn bị nối thành câu SQL, lỗi SQLi có thể tồn tại dù response chỉ trả "Internal error".

## 2. Vì sao thông báo lỗi có thể giúp khai thác SQL injection?

Trong SQL injection, dữ liệu không tin cậy bị bộ phân tích SQL hiểu thành một phần của cú pháp thay vì chỉ là giá trị.

```python
# Không an toàn: ví dụ để nhận diện anti-pattern.
email = request.args.get("email", "")
query = "SELECT id, email FROM users WHERE email = '" + email + "'"
rows = connection.execute(query).fetchall()
```

Nếu đầu vào làm chuỗi SQL sai cú pháp, database có thể sinh thông báo chẩn đoán. Tùy hệ quản trị, driver và cấu hình, lỗi có thể nhắc đến tên bảng, cột, đoạn SQL hoặc vị trí parser thất bại. Nếu ứng dụng đưa nguyên `str(error)` hay stack trace ra client, những thông tin này vượt khỏi ranh giới giữa server và người dùng.

```mermaid
flowchart TD
    A[Input không tin cậy] --> B[Ghép vào chuỗi SQL]
    B --> C[Database parser / executor]
    C --> D{Kết quả thực thi}
    D -->|Thành công| E[Dữ liệu và kết quả truy vấn]
    D -->|Lỗi| F[Exception / SQL diagnostics]
    F --> G{Error boundary ứng dụng}
    G -->|Trả nguyên chi tiết| H[Rò schema / query / nội bộ]
    G -->|Ánh xạ lỗi công khai| I[Thông báo an toàn + request ID]
    I --> J[Nhật ký vận hành được bảo vệ]
```

Các thông tin lộ ra có thể hỗ trợ người tấn công:

1. **Nhận diện công nghệ:** dấu hiệu lỗi khác nhau giữa các hệ database hoặc thư viện.
2. **Suy đoán cấu trúc:** tên bảng/cột/constraint có thể gợi ý đối tượng để truy vấn tiếp.
3. **Hiểu giới hạn parser:** lỗi vị trí cú pháp cho biết chuỗi đầu vào đã được gắn ở đâu.
4. **Phân biệt trạng thái nghiệp vụ:** một kiểu lỗi chỉ xảy ra khi bản ghi hoặc ràng buộc tồn tại.
5. **Xác định đường đi dữ liệu:** stack trace và đường dẫn tệp cho biết API nào xây truy vấn.

Không phải lỗi nào cũng làm lộ schema, và không phải tên bảng xuất hiện trong lỗi đồng nghĩa có thể đọc được toàn bộ database. Mức độ tác động phải dựa trên **nội dung thực sự bị lộ, quyền truy cập và khả năng khai thác được chứng minh**.

## 3. Những loại thông tin dễ vô tình bị lộ

| Loại chẩn đoán | Ví dụ dạng thông tin có thể xuất hiện | Rủi ro |
| --- | --- | --- |
| Lỗi cú pháp | Vị trí parser báo lỗi, đoạn truy vấn gần vị trí đó | Gợi ý cách ứng dụng nối input vào câu SQL |
| Không có bảng hoặc cột | `no such table: account_secrets` | Lộ tên đối tượng hoặc mô hình dữ liệu |
| Vi phạm ràng buộc | `UNIQUE constraint failed: users.email` | Lộ tên bảng/cột, có thể gợi ý dữ liệu trùng |
| Lỗi kiểu/cast | `invalid input syntax for type integer` | Lộ kiểu dữ liệu hoặc đường chuyển đổi |
| Vi phạm khóa ngoại | Tên quan hệ, bảng hoặc constraint | Gợi ý liên kết giữa các thực thể |
| Quyền truy cập | `permission denied for relation ...` | Lộ tên bảng và phạm vi quyền database |
| Connection/driver | Tên driver, DB host, cổng hoặc thông tin TLS | Hỗ trợ lập bản đồ hạ tầng |
| ORM framework | Raw SQL, danh sách bind parameter, tên model | Tiết lộ cách dựng truy vấn và đôi khi cả giá trị nhạy cảm |
| Stack trace | Module, thư mục source, hàm và dòng mã | Lộ chi tiết triển khai |
| Log/tracing | Thuộc tính `db.statement`, bind values hoặc request body | Mở rộng phạm vi người có thể tiếp cận thông tin |

Thông điệp lỗi thực tế phụ thuộc engine/driver. Bảng này mô tả **nhóm thông tin** để người học nhận diện, không khẳng định mọi database đều trả đúng chuỗi minh họa.

## 4. Hai ranh giới khác nhau: SQL parser và error boundary

Có hai lớp cần bảo vệ độc lập:

### Ranh giới A — Dữ liệu không được trở thành SQL syntax

Sử dụng **parameterized query**:

```python
email = request.args.get("email", "")

rows = connection.execute(
    "SELECT id, email FROM users WHERE email = ?",
    (email,),
).fetchall()
```

Ví dụ dùng placeholder `?` tương ứng SQLite. Cú pháp placeholder khác nhau giữa các driver. Input có dấu nháy hoặc từ khóa SQL được truyền thành **giá trị**, không thay đổi cấu trúc `WHERE`.

### Ranh giới B — Lỗi nội bộ không được trở thành dữ liệu công khai

Trong trường hợp database gặp lỗi thật do cấu hình, schema migration, kết nối hoặc truy vấn hợp lệ, ứng dụng cần **chuyển exception nội bộ thành mã lỗi công khai ổn định**:

```text
Database exception (có thể chứa thông tin riêng)
    ↓
Error classifier / safe error handler
    ↓
Public API: code + thông báo chung + requestId
    ↓
Observability nội bộ: mã sự kiện, thời gian, endpoint, requestId
```

Khi có sự cố, chỉ nên sử dụng chi tiết truy vấn, tham số và stack trace trong **kênh chẩn đoán nội bộ đã kiểm soát**, sau khi đánh giá khả năng chứa bí mật. Không được giả định "log nội bộ" luôn an toàn: log có thể được sao chép vào dashboard, webhook, ticket hoặc kênh hỗ trợ rộng quyền.

**Nguyên tắc nền tảng:** Parameterization làm giảm khả năng injection; safe error handling giảm tiết lộ khi có lỗi. Cần **cả hai**.

## 5. Chống rò rỉ tại HTTP response

### 5.1. Anti-pattern: trả nguyên exception

```python
# Flask/Python — ví dụ không an toàn, chỉ dùng để nhận diện.
@app.get("/users-unsafe")
def users_unsafe():
    try:
        rows = connection.execute("SELECT id FROM users").fetchall()
        return {"items": rows}
    except Exception as exc:
        return {
            "error": str(exc),
            "debug": repr(exc),
        }, 500
```

Ngay cả khi lỗi phát sinh từ code phía server, response chứa `str(exc)` và `repr(exc)` có thể nêu tên bảng/cột và các thông tin triển khai. Một số framework còn có chế độ development/debug tự sinh trang lỗi với traceback và thông tin khác.

### 5.2. Ví dụ Flask + SQLite: xử lý lỗi an toàn

```python
import sqlite3
import uuid
from contextlib import closing

from flask import Flask, g, jsonify, request

app = Flask(__name__)

@app.before_request
def assign_request_id():
    # ID do server tạo; không dùng nguyên ID do client gửi để ghi log.
    g.request_id = uuid.uuid4().hex

@app.get("/users/search")
def search_user():
    # Ví dụ giả định middleware xác thực đã gán g.principal,
    # và tài khoản được quyền tra cứu trong tenant của chính mình.
    principal = g.principal

    email = request.args.get("email", "")
    if not isinstance(email, str) or not (1 <= len(email) <= 254):
        return jsonify({
            "error": {
                "code": "INVALID_INPUT",
                "message": "Tham số tìm kiếm không hợp lệ.",
                "requestId": g.request_id,
            }
        }), 400

    try:
        with closing(sqlite3.connect("app.db")) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                """
                SELECT id, display_name
                FROM users
                WHERE tenant_id = ? AND email = ?
                """,
                (principal.tenant_id, email),
            ).fetchone()
    except sqlite3.Error:
        # Chỉ log metadata an toàn, KHÔNG log raw SQL,
        # exception string hoặc dữ liệu người dùng.
        app.logger.error(
            "event=db_query_failed action=search_user request_id=%s",
            g.request_id,
        )
        return jsonify({
            "error": {
                "code": "INTERNAL_ERROR",
                "message": "Không thể xử lý yêu cầu.",
                "requestId": g.request_id,
            }
        }), 500

    if row is None:
        return jsonify({"error": {"code": "NOT_FOUND"}}), 404

    return jsonify({
        "id": row["id"],
        "displayName": row["display_name"],
    })
```

**Giới hạn của ví dụ:** `g.principal` phải được middleware xác thực thiết lập trong ứng dụng thật; quyền tìm kiếm và sự tồn tại của người dùng phải được kiểm soát theo hợp đồng. Kết nối `app.db` chỉ để minh họa SQLite và không đại diện cấu hình database production. Trong một số sản phẩm, response khác nhau giữa "không tồn tại" và "không có quyền" có thể gây **enumeration**; chính sách 404/403 và nội dung trả về cần được xác định theo nghiệp vụ.

Điểm an toàn của ví dụ:

- **Không ghép** `email` hoặc `tenant_id` vào cú pháp SQL.
- Không trả `str(exc)`, raw SQL, tên bảng hoặc stack trace cho client khi database lỗi.
- Có **request ID** do server tạo để hỗ trợ đối chiếu lỗi.
- Ghi log **mã sự kiện + hành động + request ID**, không mặc định ghi giá trị nhạy cảm.
- Tách lỗi validation của input (**400**) khỏi sự cố database bất ngờ (**500**).

Trong hệ thống thật, nên dùng error handler hoặc lớp service chung để tránh mỗi route tự định dạng lỗi khác nhau. Đừng hiển thị debugger/interactive console ra môi trường công khai.

## 6. Thiết kế mã lỗi công khai và phân loại exception

Một API nên cung cấp **hợp đồng lỗi ổn định** không phụ thuộc cấu trúc database.

| Loại vấn đề | Phản hồi công khai thường phù hợp | Cần tránh |
| --- | --- | --- |
| Thiếu trường hoặc sai kiểu input | 400 hoặc 422, chỉ nêu trường/nguyên tắc hợp lệ | Trả SQL parser error thay cho validation |
| Không tìm thấy đối tượng được phép xem | 404 theo chính sách | Lộ ID/tên bảng hoặc xác nhận sự tồn tại của dữ liệu ngoài quyền |
| Không có quyền thao tác | 403 hoặc 404 theo chính sách chống enumeration | Lộ owner/tenant hoặc lý do nội bộ |
| Xung đột nghiệp vụ hợp lệ | 409 với thông báo chung, khi thích hợp | In nguyên lỗi unique constraint và các giá trị trùng |
| Quá quota/rate limit | 429 khi phù hợp | Gộp mọi vấn đề vào một lỗi SQL chung |
| Lỗi database không dự kiến | 500 với thông báo ngắn và mã tương quan | SQL text, bind parameters, stack trace, tên bảng/cột |
| Phụ thuộc tạm thời không hoạt động | 503 khi chính sách xác định đây là lỗi sẵn sàng | Nêu host/cổng database, credential hay cấu hình failover |

Không nên ép mọi database exception thành 400, vì như vậy vừa gây hiểu nhầm cho client, vừa che sự cố thực sự trong hệ thống vận hành. Đừng dùng từ ngữ trong exception để quyết định mã HTTP một cách tùy tiện; dùng **loại lỗi và hợp đồng nghiệp vụ rõ ràng**.

### Đặc biệt: lỗi UNIQUE và khả năng liệt kê tài khoản

Trong chức năng đăng ký, nếu database trả một lỗi constraint có tên `users.email`, ứng dụng không được đưa nguyên lỗi ra. Nhưng **ngay cả câu "Email này đã được đăng ký"** đôi khi vẫn tiết lộ thông tin cần bảo vệ.

Chính sách có thể khác nhau:

- Trong thao tác quản lý nội bộ đã xác thực, 409 kèm thông điệp xung đột chung có thể phù hợp.
- Trong đăng ký, quên mật khẩu hoặc khôi phục tài khoản công khai, thông điệp thống nhất và cơ chế rate limit có thể cần thiết để giảm nguy cơ enumeration.
- Nếu nghiệp vụ yêu cầu xác nhận trùng lặp, cần đánh giá rõ dữ liệu nào được phép tiết lộ.

**Che schema** và **chống suy luận tồn tại tài khoản** là hai mục tiêu liên quan nhưng không đồng nhất.

## 7. Mức thông tin phù hợp ở từng kênh

| Kênh | Nội dung nên đưa vào | Nội dung cần hạn chế |
| --- | --- | --- |
| Response cho người dùng | Mã lỗi ổn định, thông báo chung, request ID | Raw SQL, params, exception text, stack trace, DB version |
| Log ứng dụng thông thường | Mã sự kiện, operation, request ID, thời gian, trạng thái | Secret, request body đầy đủ, SQL có bind value, thông tin định danh không cần thiết |
| Trace/APM | Span name an toàn, mã lỗi đã phân loại, thời lượng và metadata được phê duyệt | Raw statement hoặc giá trị nhạy cảm trong `db.statement` và attributes |
| Dashboard vận hành | Tỷ lệ lỗi, số lần lỗi, request ID, service/endpoint | Chi tiết vượt quyền người xem dashboard |
| Kênh chẩn đoán hạn chế | Chi tiết vừa đủ điều tra dưới quyền đặc biệt, sau scrub/redaction | Chia sẻ công khai nguyên dump hoặc sao chép secret |
| Ticket/support | Request ID, mô tả tác động, mã lỗi và thời điểm | Dump SQL/traceback chưa được rà soát |

Một logger có thể được cấu hình để tự thêm traceback, exception chain hoặc các thuộc tính request. Vì thế **không thể chỉ nhìn một câu lệnh log để kết luận an toàn**. Cần kiểm tra formatter, middleware logging, ORM logging, APM instrumentation và chính sách chuyển log ra hệ thống khác.

## 8. Log hữu ích mà không ghi raw schema hay secret

Che lỗi khỏi client không có nghĩa tắt mọi khả năng quan sát. Một service cần phát hiện lỗi tăng đột biến, khoanh vùng endpoint và đối chiếu request.

### 8.1. Mã sự kiện ổn định

Thay vì ghi nguyên exception:

```python
# Rủi ro: exception text có thể chứa tên bảng/SQL/bind value.
logger.error("Database failed: %s", exc)
```

Có thể ghi một sự kiện có cấu trúc hạn chế:

```python
logger.error(
    "event=db_operation_failed operation=save_invoice request_id=%s",
    request_id,
)
```

Request ID nên được sinh bằng cơ chế đủ khó đoán khi được dùng làm mã tra cứu, và không chứa dữ liệu cá nhân. Nếu cho phép client gửi correlation ID, phải validate về kiểu/độ dài/ký tự, không dùng nguyên giá trị không tin cậy trong các hệ thống nhạy cảm; trong ví dụ chính, server chủ động sinh ID riêng.

### 8.2. Khi vận hành cần thêm nguyên nhân

Có thể ghi **mã lỗi đã phân loại**, một tập SQLSTATE được phê duyệt hoặc loại exception đã rà soát, nhưng không tự động trả chúng cho client. SQLSTATE/driver error code có thể hỗ trợ quan sát, song một số mã phản ánh loại ràng buộc hoặc hoạt động nội bộ; chính sách logging phải xác định phạm vi được phép.

Nếu cần traceback chi tiết:

- Chỉ bật ở **kênh hạn chế quyền** cho trường hợp được phê duyệt.
- Thực hiện lọc nhạy cảm trước khi xuất và kiểm tra cách driver/ORM format exception.
- Áp dụng retention, quyền truy cập, mã hóa và kiểm toán truy cập phù hợp.
- Tránh đưa toàn bộ SQL bind values, token, mật khẩu, dữ liệu y tế/tài chính hay payload người dùng vào hệ quan sát mặc định.

**Lưu ý quan trọng:** `logger.exception(...)` thông thường bổ sung traceback. Trong một số stack, thông báo exception hoặc traceback có thể chứa dữ liệu nhạy cảm. Không mặc nhiên coi `logger.exception` là an toàn chỉ vì log không hiển thị ở HTTP.

### 8.3. Kiểm tra cấu hình SQL logging

Một số ORM và framework có chế độ ghi SQL statement và parameters để debug. Ví dụ các cấu hình tương đương `echo=True` hoặc "log bind parameters" (tên tùy thư viện) cần được rà soát trước khi dùng ở môi trường production.

Thực hành nên có:

- Debug logging **tắt theo mặc định ở môi trường công khai**.
- Không ghi raw SQL chứa dữ liệu người dùng hoặc bind parameter nhạy cảm.
- Có cơ chế redaction đã kiểm chứng, tránh phụ thuộc duy nhất vào blacklist từ khóa.
- Không tự động gửi bản ghi nhạy cảm tới bên thứ ba nếu chính sách dữ liệu không cho phép.

## 9. Các kênh SQL error dễ bị bỏ quên

### 9.1. GraphQL

GraphQL có thể trả lỗi trong trường `errors` ngay cả khi HTTP status là 200. Nếu resolver để exception database tràn ra framework và framework cấu hình lộ chi tiết, schema SQL hoặc stack trace có thể xuất hiện trong `message`, `extensions` hoặc metadata phát triển.

```json
{
  "data": null,
  "errors": [
    {
      "message": "Không thể xử lý thao tác.",
      "extensions": {"code": "INTERNAL_ERROR", "requestId": "req-42"}
    }
  ]
}
```

Ví dụ `req-42` chỉ để minh họa. Cần kiểm tra formatter/error masking của framework GraphQL đang dùng và tránh đặt raw exception vào `extensions.originalError` hay các trường debug có thể trả ra ngoài.

### 9.2. HTML trang lỗi và template

Trang error handler có thể nhúng `error.message` vào HTML. Không chỉ cần loại bỏ thông tin schema mà còn phải dùng output encoding phù hợp để tránh biến chi tiết không tin cậy thành markup/XSS. Tắt interactive debugger ở production.

### 9.3. REST và endpoint xuất tệp

Lỗi có thể xuất hiện trong JSON, XML, CSV, PDF xuất báo cáo hoặc file tải về được sinh từng phần. Trong streaming response, exception xảy ra sau khi đã gửi header: ứng dụng cần xác định hành vi thất bại, không "chữa" bằng cách nối stack trace vào dòng cuối của tệp.

### 9.4. Tác vụ nền và message queue

Một worker chạy truy vấn có thể lưu `str(exception)` vào bảng trạng thái công việc, gửi vào dead-letter queue hoặc đưa lên UI theo dõi job. Nếu người dùng xem được trạng thái, đây là **đường lộ dữ liệu độc lập với HTTP error ban đầu**.

### 9.5. Reverse proxy và error middleware

Lỗi có thể bị framework chuyển thành HTML mặc định hoặc reverse proxy cấu hình trang debug. Cần xem cả **đường đi lỗi chưa được bắt**, không chỉ logic handler chính.

### 9.6. Telemetry và hệ thống hỗ trợ

Sentry/APM/tracing có thể tự thu thập stack trace, database statement, user context và headers. Dữ liệu nhạy cảm không trở nên công khai chỉ vì ở hệ quan sát, nhưng quyền xem có thể rộng hơn nhóm vận hành database. Cần quy định phạm vi thu thập, lọc trước truyền và kiểm soát truy cập.

## 10. SQL error không lộ schema không có nghĩa giấu mọi lỗi

Một API hữu ích vẫn cần thông báo những lỗi **người dùng có thể sửa**, ví dụ:

- Trường `email` sai kiểu hoặc quá dài.
- Danh sách ID vượt giới hạn cho phép.
- Tham số `sort` không thuộc danh sách lựa chọn.
- Một hành động không được phép theo chính sách nghiệp vụ.
- Một xung đột nghiệp vụ được phép công bố.

Những lỗi này nên được **phát hiện ở tầng input validation / business logic**, không dựa vào việc database trả lỗi để suy ra hợp đồng API. Thông báo công khai không cần nêu tên cột SQL, tên constraint, bảng hay query đã thất bại.

```python
SORT_KEYS = {"name", "created"}

sort_key = request.args.get("sort", "created")
if sort_key not in SORT_KEYS:
    return {
        "error": {
            "code": "INVALID_SORT",
            "message": "Giá trị sort không hợp lệ.",
        }
    }, 400
```

Nếu để database nhận một tên cột chưa kiểm soát rồi trả lỗi “unknown column”, ứng dụng vừa có nguy cơ injection vừa lộ thông tin. Tốt hơn là ánh xạ khóa lựa chọn sang hằng số do server kiểm soát trước khi dựng truy vấn.

## 11. Ngăn injection tại nguồn: không dựa vào error masking

### 11.1. Truy vấn tham số hóa

```python
account_id = request.args.get("id", "")
if not account_id.isdecimal():
    raise ValueError("id không hợp lệ")

rows = connection.execute(
    "SELECT id, name FROM accounts WHERE id = ? AND tenant_id = ?",
    (int(account_id), principal.tenant_id),
).fetchall()
```

Dữ liệu phải là giá trị được bind, còn phạm vi tenant lấy từ ngữ cảnh đã xác thực. Kiểm tra đầu vào và parameter binding là các kiểm soát **bổ sung**, không thay thế nhau.

### 11.2. Định danh SQL động: dùng allowlist

Tên cột, bảng hoặc hướng sắp xếp không thể được coi như giá trị placeholder trong nhiều driver. Ánh xạ lựa chọn từ request:

```python
SORT_COLUMNS = {
    "name": "display_name",
    "created": "created_at",
}
column = SORT_COLUMNS.get(request.args.get("sort", "created"))
if column is None:
    raise ValueError("sort không hợp lệ")

# Chỉ hằng số phía server được đưa vào cú pháp SQL.
query = f"SELECT id, display_name FROM users ORDER BY {column}"
```

### 11.3. Least privilege và giới hạn dữ liệu

Dùng tài khoản database có quyền tối thiểu. Tài khoản phục vụ truy vấn đọc thông thường không nên có quyền quản trị, truy cập tùy ý bảng secrets hoặc thực thi các tác vụ database ngoài yêu cầu. Truy vấn chỉ nên chọn những cột và bản ghi cần thiết; kết quả cần phân quyền theo tenant/người dùng.

**Quyền chỉ đọc không loại bỏ nguy cơ rò rỉ:** nếu có quyền đọc bảng chứa thông tin nhạy cảm, một lỗ hổng logic hoặc injection vẫn có thể làm lộ dữ liệu. Hãy giới hạn quyền dựa trên nhu cầu thực.

## 12. Vì sao chỉ ẩn error-based SQL injection chưa đủ?

Một ứng dụng có thể không hiển thị bất kỳ lỗi SQL nào nhưng vẫn có lỗ hổng injection.

| Kiểu tác động | Có cần SQL error lộ ra? | Ý nghĩa |
| --- | --- | --- |
| Truy vấn trả quá nhiều hàng | Không nhất thiết | Điều kiện `WHERE` bị thay đổi, response vẫn thành công |
| Suy luận đúng/sai qua phản hồi | Không | Kết quả, status hoặc độ dài phản hồi có thể phụ thuộc dữ liệu bí mật |
| Suy luận thời gian | Không | Thời gian xử lý có thể khác nhau theo điều kiện |
| Kênh bên ngoài | Không | Một số hệ thống có chức năng mạng/tệp có thể bị lạm dụng theo quyền đã cấp |
| Lỗi hiển thị cấu trúc SQL | Có, trong trường hợp cụ thể | Thông tin chẩn đoán giúp định hướng tấn công hoặc làm lộ nội bộ |

Không nên coi việc trả cùng một thông điệp chung là chứng minh “không có SQLi”. Cần kiểm tra **thực tế cấu trúc query**, quyền truy cập, behavior của API và kiểm thử có phạm vi. Nếu kiểm thử chênh lệch thời gian, phải phân biệt với độ trễ mạng và tải ngẫu nhiên; chỉ thực hiện có kiểm soát trong môi trường được phép.

## 13. Xử lý ràng buộc database mà không lộ schema

Một số lỗi database có thể phản ánh điều kiện nghiệp vụ hợp lệ, ví dụ tạo bản ghi trùng khóa hoặc tham chiếu đến đối tượng không tồn tại.

**Không nên** lấy tên constraint để đưa nguyên văn vào phản hồi:

```text
UNIQUE constraint failed: customers.private_identity
FOREIGN KEY constraint failed: invoices.internal_owner
```

Thay vào đó, xác định **luồng nghiệp vụ hợp lệ** và ánh xạ lỗi dựa trên operation hoặc constraint đã biết **ở phía server**, không dựa vào việc gửi nguyên thông báo lỗi.

```python
# Mã giả minh họa hợp đồng lỗi nghiệp vụ.
try:
    repository.create_subscription(principal, input_data)
except KnownBusinessConflict:
    return {
        "error": {
            "code": "CONFLICT",
            "message": "Không thể thực hiện thao tác do xung đột dữ liệu."
        }
    }, 409
except DatabaseUnexpectedError:
    return {
        "error": {
            "code": "INTERNAL_ERROR",
            "message": "Không thể xử lý yêu cầu."
        }
    }, 500
```

Trong triển khai thật, adapter/repository phải chuyển exception cụ thể của driver thành **các loại lỗi ứng dụng được kiểm soát**. Không nên bắt mọi lỗi bất ngờ thành xung đột nghiệp vụ; khi đó hoạt động sai hoặc migration lỗi có thể bị che khuất.

Nếu cần dùng SQLSTATE/driver code để phân loại, kiểm tra tài liệu chính thức của hệ quản trị/driver và kiểm thử trên phiên bản đang sử dụng. Không dùng tên bảng hoặc constraint nhận từ exception làm nội dung công khai.

## 14. Thiết kế error boundary thống nhất

Ở một hệ thống nhiều tầng, lỗi có thể đi qua:

```text
HTTP / GraphQL / Job caller
          │
      Input schema
          │
   Business service
          │
Repository / ORM / SQL driver
          │
       Database
```

Error boundary nên thống nhất các quy tắc:

1. **Bắt và phân loại** exception nội bộ tại ranh giới thích hợp, không để raw exception đến client.
2. **Không đưa chi tiết debug** vào response ở production; hỗ trợ mã lỗi công khai và request ID.
3. **Phát sinh request ID trong hệ thống tin cậy**; không tin nguyên input từ client.
4. **Ghi nhận sự kiện vận hành an toàn**, tránh raw SQL, bind values và secret trong log mặc định.
5. **Định nghĩa phản hồi cho input lỗi, nghiệp vụ và database lỗi** riêng biệt.
6. **Bảo vệ exception chưa được bắt** bằng global handler và cấu hình framework an toàn.
7. **Giới hạn quyền truy cập log/traces**, thời gian lưu, phát tán tới bên thứ ba và dữ liệu cá nhân.
8. **Kiểm thử trên đường đi lỗi thực tế**, kể cả lỗi sau khi một phần kết quả được tạo.

```mermaid
flowchart LR
    A[Database error] --> B[Repository adapter]
    B --> C[Application error classifier]
    C --> D[Public response: stable code + request ID]
    C --> E[Private event: request ID + operation + safe category]
    E --> F[Restricted observability]
```

Đối với hệ thống nhiều dịch vụ, mỗi tầng trung gian không nên chỉ sao chép `message` của tầng dưới lên tầng trên. Cần có error contract giữa các service để không biến thông báo nội bộ thành thông báo công khai sau nhiều bước truyền.

## 15. Kiểm thử SQL error không lộ schema

Kiểm thử chỉ sử dụng môi trường được phép và dữ liệu mẫu. Tạo một schema mô phỏng với tên cột/constraint dễ nhận biết, ví dụ `customers.private_flag`, rồi cố tình tạo các lỗi **có kiểm soát** tại tầng test. Không dùng dữ liệu thực hoặc khai thác không được cấp quyền.

### Ma trận kiểm thử

| Tình huống | Cách tạo điều kiện thử | Kết quả mong đợi |
| --- | --- | --- |
| Sai kiểu tham số | Gửi input ngoài schema | 400/422 với thông báo validation công khai, không có SQL text |
| Sai truy vấn do bug nội bộ | Repository truy vấn cột không tồn tại trong fixture | Response chung, không nêu tên bảng/cột |
| Trùng khóa duy nhất | Tạo dữ liệu trùng trong môi trường test | Không trả tên constraint; áp dụng chính sách xung đột |
| Vi phạm khóa ngoại | Dữ liệu tham chiếu không hợp lệ | Không tiết lộ cấu trúc quan hệ hoặc ID ngoài quyền |
| Mất kết nối database | Giả lập dependency unavailable | Response an toàn; request ID; không lộ host/password |
| Giá trị chứa cú pháp SQL | Chuỗi `' OR '1'='1` trong field tìm kiếm | Vẫn là giá trị parameter; không đổi SQL |
| ORM exception | Driver nêu raw SQL hoặc bind value | Không xuất hiện trong HTTP body, GraphQL errors hoặc UI |
| Trang lỗi mặc định | Gây exception không bắt tại endpoint test | Không có interactive debugger/traceback trong production config |
| Job background thất bại | Worker lưu trạng thái lỗi | UI job không hiển thị SQL/stack trace/secret |
| Log/tracing | Sinh lỗi database và kiểm tra hệ quan sát | Event an toàn; không có bind params hoặc secret ngoài chính sách |
| Thử quyền tenant | Người A tìm ID của B | Không trả dữ liệu/chi tiết xác nhận ngoài quyền |
| Phản hồi khác biệt | So sánh tình huống lỗi và không tìm thấy | Không tạo kênh suy luận dữ liệu nhạy cảm trái chính sách |

### Kiểm thử API với Flask test client

Ví dụ dưới đây giả định ứng dụng thử nghiệm có route `/users/search` như phần trước và fixture có thể gây ra lỗi database:

```python
def test_database_error_does_not_leak_schema(client, force_db_failure):
    # Fixture force_db_failure thay adapter ở tầng test để sinh
    # một exception DB chứa tên cột giả định.
    force_db_failure("no such column: users.private_flag")

    response = client.get(
        "/users/search",
        query_string={"email": "alice@example.test"},
    )

    assert response.status_code == 500
    body = response.get_data(as_text=True).lower()
    assert "private_flag" not in body
    assert "select " not in body
    assert "traceback" not in body
    assert "sqlite" not in body
    assert response.json["error"]["code"] == "INTERNAL_ERROR"
    assert response.json["error"]["requestId"]

def test_sql_input_remains_data(client):
    response = client.get(
        "/users/search",
        query_string={"email": "' OR '1'='1"},
    )
    # Theo hợp đồng test, chuỗi không tìm thấy; không mở rộng kết quả.
    assert response.status_code == 404
```

Fixture `force_db_failure` và principal của người gọi là thành phần cần triển khai trong bộ test của dự án thật; đây là ví dụ kiểm thử **hành vi bảo mật**, không phải đoạn test tự chạy độc lập. Một số lỗi database tạo ra message theo framework khác nhau, vì vậy cần kiểm thử đúng driver/ORM đang dùng.

### Kiểm tra log và trace

Ngoài response, cần kiểm tra:

- Có bản ghi `request_id` hoặc mã sự kiện để đối chiếu không?
- Log có chứa token, mật khẩu, dữ liệu khách hàng hay tham số SQL không?
- ORM/driver có tự log câu SQL khi bật debug không?
- APM có ghi `db.statement` hoặc exception attributes nhạy cảm không?
- Dashboard và ticket có tự động sao chép error stack ra nơi rộng quyền không?
- Cơ chế redaction có hoạt động **trước khi gửi dữ liệu ra hệ observability** không?

**Không chỉ kiểm tra bằng phép tìm một từ khóa**. Các định dạng JSON escape, multiline log, stack trace rút gọn hoặc biến thể driver có thể làm rò dữ liệu theo hình thức khác. Nên dùng dữ liệu mẫu có marker để theo dõi toàn bộ đường đi.

## 16. Quy trình xử lý khi phát hiện lỗi SQL lộ thông tin

1. **Xác định kênh lộ**: HTTP, GraphQL, UI, log, job status, APM hay tệp xuất.
2. **Đánh giá dữ liệu thật đã lộ**: tên schema, query, bind parameters, thông tin nhạy cảm, giá trị bí mật hoặc chỉ metadata.
3. **Chặn kênh lộ cho người không có quyền** bằng error boundary và tắt debug công khai, không đơn thuần đổi CSS để ẩn thông báo.
4. **Tìm nguyên nhân sâu hơn**: có ghép input vào SQL không, có dùng raw query/ORM fragment, có thiếu authorization không?
5. **Sửa ở sink** bằng parameterized query/allowlist và bảo vệ quyền truy cập.
6. **Rà soát log và telemetry** để xác định dữ liệu có bị lưu hoặc chuyển đi đâu; áp dụng quy trình sự cố thích hợp nếu có bí mật bị lộ.
7. **Bổ sung regression tests** cho lỗi dự kiến, lỗi không dự kiến và các kênh observability.
8. **Đánh giá rủi ro còn lại** với lỗi suy luận hoặc logic data exposure, không kết luận hết SQLi chỉ từ việc lỗi không hiển thị.

Nếu có chứng cứ token hoặc credential đã lộ, cần xử lý theo quy trình ứng phó sự cố và xoay vòng bí mật phù hợp. Không đưa nguyên bí mật vào báo cáo test hoặc ticket để "chứng minh" rò rỉ.

## 17. Những ngộ nhận cần tránh

| Ngộ nhận | Điều đúng hơn |
| --- | --- |
| "Chỉ cần tắt stack trace là hết SQL injection." | SQLi do dữ liệu thay đổi cú pháp SQL; error masking không sửa cấu trúc query. |
| "Không hiện tên bảng thì không có rò rỉ." | Query values, host, framework, constraint và sự khác biệt response cũng có thể tiết lộ thông tin. |
| "Tất cả database error đều phải trả 400." | Lỗi validation, nghiệp vụ và lỗi hệ thống cần được phân loại theo hợp đồng API. |
| "Cứ dùng `str(exc)` nhưng đổi tên trường từ `error` sang `message`." | Nội dung exception vẫn bị lộ bất kể tên trường. |
| "Log nội bộ luôn an toàn; có thể in tất cả tham số SQL." | Log có nhiều người đọc và có thể chuyển sang bên thứ ba; cần giới hạn, redaction và retention. |
| "`logger.exception` luôn an toàn vì chỉ ở server." | Traceback và exception text có thể chứa SQL, tham số và secret; cần kiểm soát chặt. |
| "Prepared statement loại bỏ mọi lỗi SQL." | Migration, kết nối, quyền, constraint và lỗi nghiệp vụ vẫn có thể xảy ra. |
| "Trang lỗi chung ngăn mọi side channel." | Kết quả, thời gian, mã trạng thái hoặc khác biệt nội dung vẫn có thể bộc lộ thông tin. |
| "Nếu chỉ có read-only SQL user thì không cần phân quyền." | Quyền đọc quá rộng vẫn có thể làm lộ dữ liệu. |
| "Chặn ký tự `'` là đủ ngăn SQL error." | SQL có nhiều ngữ cảnh; NoSQL và các injection khác có ngữ pháp riêng. |
| "Ẩn lỗi của GraphQL có nghĩa REST và worker cũng đã an toàn." | Mỗi kênh có error handler và đường xuất dữ liệu riêng. |

## 18. Tình huống tổng hợp: tìm hóa đơn trong ứng dụng nhiều tenant

Một dịch vụ tìm hóa đơn theo số tham chiếu:

1. **Đầu vào:** nhận `reference` từ request; API kiểm tra kiểu và độ dài.
2. **Truy vấn:** dùng prepared statement; `tenant_id` lấy từ principal đã xác thực, không lấy tùy ý từ query parameter.
3. **Phạm vi đọc:** database account có quyền tối thiểu; query chỉ chọn các trường cần trả ra.
4. **Lỗi người dùng:** tham số sai trả mã validation chung, không nêu column hoặc SQL type trong database.
5. **Lỗi database bất ngờ:** repository/classifier tạo `INTERNAL_ERROR` và một request ID; không gửi raw exception tới client.
6. **Observability:** chỉ gửi event code, operation, request ID và metric đã phê duyệt; traceback nâng cao chỉ ở kênh chẩn đoán hạn chế nếu được kiểm soát.
7. **Background task:** nếu việc xuất hóa đơn thất bại, màn hình trạng thái chỉ hiển thị mã lỗi công khai, không hiển thị stack trace của worker.
8. **Kiểm thử:** cố tình gây lỗi cột không tồn tại, lỗi constraint và dữ liệu tìm kiếm mang ký tự SQL để xác minh response không lộ schema, log không lộ secret và query không thay đổi phạm vi.

Ở đây **cùng một lỗi database** có thể chạm đến nhiều ranh giới: parser SQL, error handling, telemetry và UI. Đảm bảo an toàn không chỉ là che dòng thông báo trên một endpoint mà là giữ **tính bí mật của chẩn đoán nội bộ trên mọi kênh xuất**.

## 19. Ghi nhớ

**SQL error không lộ schema** là yêu cầu bảo vệ thông tin chẩn đoán của database khỏi người không có quyền. Không trả nguyên exception, stack trace, SQL statement, bind values, tên bảng/cột/constraint hoặc thông tin kết nối trong response công khai. Sử dụng **mã lỗi ổn định, thông báo phù hợp và request ID**, đồng thời bảo vệ log/APM và các đường lỗi trong GraphQL, worker, file xuất và middleware.

Tuy nhiên, **ẩn thông báo lỗi chỉ là một lớp bảo vệ**. Phòng chống SQL injection cần **truy vấn tham số hóa**, **allowlist cho phần cú pháp động**, **validation trước truy vấn**, **authorization ở server**, **quyền database tối thiểu** và **kiểm thử hành vi thực tế**. Mục tiêu cuối cùng là không để dữ liệu không tin cậy điều khiển câu SQL, đồng thời không để sự cố nội bộ vô tình tiết lộ cấu trúc và dữ liệu của hệ thống.
