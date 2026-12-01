# Semantic validation: Kiểm tra ý nghĩa của dữ liệu đầu vào

## 1. Semantic validation là gì?

**Semantic validation (kiểm tra ngữ nghĩa)** xác định một giá trị hoặc một tập giá trị đầu vào **có ý nghĩa và được phép trong bối cảnh nghiệp vụ hiện tại hay không**. Một input có thể đúng kiểu, đúng định dạng, đúng cấu trúc nhưng vẫn không hợp lý: ngày kết thúc trước ngày bắt đầu, số lượng đặt hàng vượt tồn kho, trạng thái không thể chuyển đổi, trường sắp xếp không nằm trong danh sách được hỗ trợ, hoặc báo cáo có phạm vi lớn hơn giới hạn cho phép.

Đây là nội dung thuộc chương **Input validation** trong module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Phạm vi của module là ngăn dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi, gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; các kỹ thuật quan trọng là tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Trong bức tranh đó, semantic validation giúp **giới hạn những giá trị, thao tác và cấu trúc mà nghiệp vụ chấp nhận** trước khi dữ liệu đi vào các thành phần nhạy cảm.

Ví dụ:

```text
GET /reports?status=closed&start=2026-03-20&end=2026-03-01
```

Cả `start` và `end` có thể là ngày theo định dạng `YYYY-MM-DD` hợp lệ. Tuy nhiên, khoảng ngày kết thúc trước khi bắt đầu không có nghĩa đối với một yêu cầu báo cáo thông thường. **Format validation có thể PASS trong khi semantic validation phải FAIL.**

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt kiểm tra cú pháp, kiểu/schema, ngữ nghĩa và kiểm tra quyền truy cập.
2. Xác định các quy tắc ngữ nghĩa cho từng trường, nhiều trường, trạng thái nghiệp vụ và giới hạn tài nguyên.
3. Thiết kế đường đi từ dữ liệu ngoài vào các giá trị đã chuẩn hóa và một mô hình dữ liệu có kiểu.
4. Áp dụng allowlist cho những lựa chọn có thể ảnh hưởng cú pháp lệnh/truy vấn và vẫn giữ dữ liệu tách khỏi cú pháp ở *sink*.
5. Viết kiểm thử cho ranh giới, mâu thuẫn liên trường, thay đổi trạng thái, lỗi parse và dữ liệu bị biến đổi qua nhiều lớp.

## 2. Semantic validation nằm ở đâu trong chuỗi xử lý input?

Khi nhận một HTTP request hoặc đầu vào từ file, database, webhook hay công cụ AI, ứng dụng nên nhìn nhận validation như nhiều bước có mục đích khác nhau.

| Lớp kiểm tra | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Parsing và decoding** | Biểu diễn thô có được giải mã theo đúng quy tắc không? | `%20` trong query string được parse thành khoảng trắng một lần |
| **Type/schema validation** | Đúng kiểu và hình dạng dữ liệu không? | `page` là số nguyên, `filters` là object có các khóa được khai báo |
| **Syntactic/format validation** | Đúng khuôn dạng được yêu cầu không? | Ngày có dạng `YYYY-MM-DD`, mã đơn là `ORD-` theo sau bởi chữ số |
| **Semantic validation** | Giá trị có hợp lý và hợp lệ trong nghiệp vụ không? | `start <= end`, `pageSize <= 100`, trạng thái chuyển đổi được phép |
| **Authorization** | Chủ thể hiện tại có quyền đọc/sửa đối tượng hoặc thao tác này không? | Người dùng có được xem báo cáo của tenant đó không? |
| **Bảo vệ tại sink** | Khi xử lý, dữ liệu có bị diễn giải như cú pháp/chỉ thị không? | SQL bind parameter, shell argument array, HTML output encoding |

Các bước có liên quan nhưng **không thay thế cho nhau**. Một mã tài khoản có format đúng có thể thuộc về người khác; đó là vấn đề authorization. Một tên sản phẩm hợp lệ chứa dấu nháy vẫn có thể gây SQL injection nếu lập trình viên ghép chuỗi SQL. Một tham số hóa SQL hoàn hảo vẫn có thể cho phép truy vấn báo cáo kéo dài hàng giờ nếu nghiệp vụ không giới hạn phạm vi.

```mermaid
flowchart TD
    A["Nguồn đầu vào không tin cậy"] --> B["Parse và canonicalize có quy tắc"]
    B --> C["Kiểm tra kiểu, cấu trúc, format"]
    C --> D["Kiểm tra ngữ nghĩa nghiệp vụ"]
    D --> E["Xác thực và kiểm tra quyền theo đối tượng"]
    E --> F["Tạo lệnh hoặc truy vấn có cấu trúc an toàn"]
    F --> G["Thực thi với quota, timeout, quyền tối thiểu"]
    G --> H["Mã hóa đầu ra theo ngữ cảnh"]
    B --> I["Input sai: trả lỗi có kiểm soát"]
    C --> I
    D --> I
    E --> J["Không đủ quyền: từ chối thao tác"]
```

Sơ đồ là một luồng khái quát. Trong hệ thống thực tế, xác thực thường được thực hiện sớm, còn authorization và semantic validation phụ thuộc nhau theo ngữ cảnh. Điều quan trọng là **mọi dữ liệu đi tới thao tác nhạy cảm đều phải qua những kiểm tra cần thiết**, không dựa vào trình tự máy móc của sơ đồ.

## 3. Các nhóm quy tắc ngữ nghĩa thường gặp

### 3.1. Giới hạn miền giá trị và đơn vị

Đúng kiểu số chưa có nghĩa là hợp lệ:

- `pageSize` là số nguyên, nhưng chỉ được nhận 10, 20 hoặc 50.
- `quantity` là số nguyên dương và không vượt số lượng nghiệp vụ cho phép.
- `discountPercent` là số từ 0 đến 100; quy tắc thực tế có thể chặt hơn theo chương trình khuyến mại.
- `timeoutSeconds` là số dương trong giới hạn dịch vụ, không cho client tự tăng không giới hạn.
- Giá tiền phải đi kèm **đơn vị tiền tệ** và cách làm tròn thống nhất; một số `100` không tự xác định đó là 100 đồng hay 100 xu.

Ví dụ với Python:

```python
def validate_page_size(value: int) -> int:
    if type(value) is not int:
        raise ValueError("pageSize must be an integer")
    if value not in {10, 20, 50}:
        raise ValueError("Unsupported pageSize")
    return value
```

Ở đây dùng `type(value) is int` để không chấp nhận `True` như số `1` của Python. Nếu input đến từ HTTP query string thì cần bước parse chuỗi thành số nguyên **một cách nghiêm ngặt** trước khi gọi hàm này.

### 3.2. Quan hệ giữa nhiều trường

Một trường có thể hợp lệ khi đứng riêng nhưng sai khi kết hợp với trường khác:

- Ngày bắt đầu không sau ngày kết thúc.
- `minPrice` không lớn hơn `maxPrice`.
- `pageSize * page` không tạo offset vượt hạn mức cho phép.
- `currency=VND` đòi hỏi quy tắc giá trị tiền, làm tròn và hiển thị phù hợp.
- Nếu `paymentMethod=bank_transfer`, những thông tin được nghiệp vụ yêu cầu phải tồn tại.

Ví dụ kiểm tra khoảng ngày:

```python
from datetime import date

def validate_period(start: date, end: date, max_days: int = 90):
    if start > end:
        raise ValueError("Start date must not be after end date")
    if (end - start).days > max_days:
        raise ValueError("Date range is too large")
    return start, end
```

Việc giới hạn 90 ngày chỉ là **chính sách minh họa**. Dịch vụ thật cần xác định giới hạn theo bài toán, tải hệ thống, hợp đồng sản phẩm và khả năng xử lý.

### 3.3. Tính hợp lệ theo trạng thái nghiệp vụ

Một yêu cầu `status=shipped` có thể hợp lệ về enum nhưng không có nghĩa khi chuyển trực tiếp từ `draft` sang `shipped` nếu quy trình yêu cầu thanh toán trước. Validation cần xét **trạng thái hiện tại và hành động được phép**.

```python
ALLOWED_TRANSITIONS = {
    "draft": {"submitted", "cancelled"},
    "submitted": {"paid", "cancelled"},
    "paid": {"shipped", "refunded"},
    "shipped": {"delivered"},
    "delivered": set(),
    "cancelled": set(),
    "refunded": set(),
}

def validate_transition(current: str, requested: str) -> None:
    if requested not in ALLOWED_TRANSITIONS.get(current, set()):
        raise ValueError("State transition is not allowed")
```

Trong môi trường nhiều request đồng thời, phải kiểm tra chuyển trạng thái dựa trên **trạng thái mới nhất trong giao dịch**, hoặc dùng cập nhật có điều kiện/optimistic locking. Kiểm tra xong rồi cập nhật trên dữ liệu đã cũ có thể dẫn đến *time-of-check/time-of-use (TOCTOU)*.

### 3.4. Sự tồn tại, tham chiếu và quyền thao tác

Một `productId` có thể là UUID hợp lệ nhưng không tồn tại; một `documentId` tồn tại nhưng thuộc tenant khác. Semantic validation có thể kiểm tra quan hệ tồn tại và trạng thái đối tượng (ví dụ sản phẩm còn được bán), nhưng **authorization** vẫn phải kiểm tra người gọi có quyền với chính đối tượng đó.

Không nên lấy trực tiếp query parameter `tenantId` hoặc JSON field `role` để quyết định phạm vi truy cập. Chủ thể và quyền cần đến từ cơ chế xác thực/ủy quyền đáng tin cậy, và thường được kiểm tra tại tầng dữ liệu.

### 3.5. Giới hạn độ phức tạp và chi phí

Với tìm kiếm, báo cáo hoặc bộ lọc động, ngữ nghĩa bao gồm **loại công việc được phép thực hiện**:

- Số trường được lọc và số phần tử trong một danh sách `IN`.
- Độ sâu của cây điều kiện `AND/OR`, số toán tử hoặc độ dài regex.
- Khoảng thời gian xuất báo cáo và số bản ghi được trả về.
- Kích thước tệp, số trang, số lần gọi công cụ hoặc độ dài prompt.

Giới hạn này giảm rủi ro bị lạm dụng tài nguyên, nhưng không thể tự thay thế biện pháp tại sink. Một bộ lọc chỉ có một điều kiện vẫn có thể gây injection nếu nó được nối vào SQL dưới dạng cú pháp.

## 4. Allowlist là điểm giao giữa semantic validation và injection prevention

Một API có thể cần cho người dùng chọn một **hành vi giới hạn**: sắp xếp theo ngày, chọn định dạng xuất hoặc chọn loại phép lọc. Đây là những lựa chọn có thể ảnh hưởng tới cấu trúc lệnh, nên phải được ràng buộc vào **các ý nghĩa nghiệp vụ đã định nghĩa trước**.

Ví dụ endpoint:

```text
GET /tickets?status=open&sort=newest&page=2
```

`sort=newest` là một lựa chọn nghiệp vụ, không phải tên cột SQL. Server quyết định `newest` ứng với `created_at DESC`; một `sort` tùy ý không có quyền trở thành biểu thức SQL.

```python
SORT_SQL = {
    "newest": "created_at DESC, id DESC",
    "oldest": "created_at ASC, id ASC",
}

def resolve_sort(sort_key: str) -> str:
    if sort_key not in SORT_SQL:
        raise ValueError("Unsupported sort option")
    return SORT_SQL[sort_key]
```

Sau khi kiểm tra, giá trị trả về là **hằng số do mã ứng dụng kiểm soát**. Cách này đặc biệt hữu ích ở vị trí không thể binding bằng parameter, như tên cột, tên bảng, toán tử hoặc chiều `ASC/DESC`.

So sánh ba cách tiếp cận:

| Cách xử lý | Kết quả |
| --- | --- |
| Nối thẳng `sort` từ query string vào `ORDER BY` | Input điều khiển cú pháp SQL, có nguy cơ injection |
| Chỉ kiểm tra `sort` là string dài tối đa 30 ký tự | Có giới hạn format/độ dài nhưng vẫn cho phép biểu thức tùy ý |
| Chỉ nhận `newest` hoặc `oldest`, ánh xạ sang hằng số | Ngữ nghĩa và cú pháp được giới hạn rõ ràng |

**Semantic allowlist bảo vệ phần cấu trúc động; parameterization bảo vệ giá trị trong truy vấn.** Hai kỹ thuật thường phải dùng cùng nhau.

## 5. Ví dụ hoàn chỉnh: validation cho API truy vấn báo cáo

Giả sử một hệ thống quản lý ticket cho phép lọc báo cáo theo `status`, khoảng ngày, cách sắp xếp và số trang:

```text
GET /reports/tickets?status=open&start=2026-03-01&end=2026-03-31&sort=newest&page=2
```

Hợp đồng API giả định:

| Trường | Kiểu và format | Quy tắc ngữ nghĩa |
| --- | --- | --- |
| `status` | Một string | Chỉ `open`, `pending`, `closed` |
| `start` | Một ngày `YYYY-MM-DD` | Không sau `end` và không lớn hơn ngày hiện tại |
| `end` | Một ngày `YYYY-MM-DD` | Không trước `start`; khoảng tối đa 90 ngày |
| `sort` | Một string | Chỉ `newest` hoặc `oldest` |
| `page` | Một số nguyên biểu diễn bằng chữ số | Từ 1 đến 100; mỗi trang cố định 20 bản ghi |
| `tenant` | Không lấy từ query parameter | Phạm vi tenant do phiên xác thực quyết định |

Ví dụ Python sau mô phỏng bộ xử lý query parameter sau khi web framework parse URL thành ánh xạ `tên -> danh sách giá trị`. Thiết kế này buộc tham số đơn phải xuất hiện nhiều nhất một lần và xử lý lỗi một cách rõ ràng.

```python
import re
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Mapping, Sequence

STATUSES = frozenset({"open", "pending", "closed"})
SORT_KEYS = frozenset({"newest", "oldest"})
KNOWN_PARAMS = frozenset({"status", "start", "end", "sort", "page"})


@dataclass(frozen=True)
class TicketReportFilters:
    status: str
    start: date
    end: date
    sort: str
    page: int


def read_one(
    query: Mapping[str, Sequence[str]],
    name: str,
    default: str,
) -> str:
    values = query.get(name, ())
    if len(values) > 1:
        raise ValueError(f"Duplicate query parameter: {name}")
    if len(values) == 0:
        return default
    value = values[0]
    if not isinstance(value, str):
        raise ValueError(f"Wrong type: {name}")
    return value


def parse_date(raw: str, name: str) -> date:
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", raw) is None:
        raise ValueError(f"Invalid date format: {name}")
    try:
        return date.fromisoformat(raw)
    except ValueError as exc:
        raise ValueError(f"Invalid calendar date: {name}") from exc


def parse_page(raw: str) -> int:
    # Giới hạn số chữ số trước khi chuyển đổi sang int.
    if re.fullmatch(r"[0-9]{1,3}", raw) is None:
        raise ValueError("Invalid page format")
    page = int(raw)
    if not 1 <= page <= 100:
        raise ValueError("Page out of range")
    return page


def validate_ticket_report(
    query: Mapping[str, Sequence[str]],
    today: date,
) -> TicketReportFilters:
    unknown = set(query) - KNOWN_PARAMS
    if unknown:
        raise ValueError("Unsupported query parameter")

    status = read_one(query, "status", "open")
    sort = read_one(query, "sort", "newest")
    page = parse_page(read_one(query, "page", "1"))
    start = parse_date(
        read_one(query, "start", (today - timedelta(days=30)).isoformat()),
        "start",
    )
    end = parse_date(read_one(query, "end", today.isoformat()), "end")

    if status not in STATUSES:
        raise ValueError("Unsupported status")
    if sort not in SORT_KEYS:
        raise ValueError("Unsupported sort")
    if start > end:
        raise ValueError("Start must not be after end")
    if end > today:
        raise ValueError("Future end date is not supported")
    if (end - start).days > 90:
        raise ValueError("Report range exceeds 90 days")

    return TicketReportFilters(
        status=status,
        start=start,
        end=end,
        sort=sort,
        page=page,
    )
```

Ở đây, `today` được lấy từ **đồng hồ phía server theo múi giờ nghiệp vụ** rồi truyền vào hàm, không lấy từ query parameter. Hàm trả về một object bất biến chứa các giá trị đã kiểm tra. Điều này giảm nguy cơ tầng sau đọc lại chuỗi thô và bỏ qua validation.

### 5.1. Dùng dữ liệu đã kiểm tra để xây truy vấn an toàn

Ví dụ SQLite với cột `opened_on` lưu ngày ở định dạng ISO và `tenant_id` thuộc tài khoản hiện tại:

```python
SORT_SQL = {
    "newest": "opened_on DESC, id DESC",
    "oldest": "opened_on ASC, id ASC",
}


def get_report(conn, filters: TicketReportFilters, current_tenant_id: int):
    # Chỉ dùng các biểu thức ORDER BY do server định nghĩa.
    order_clause = SORT_SQL[filters.sort]
    page_size = 20
    offset = (filters.page - 1) * page_size

    sql = (
        "SELECT id, title, status, opened_on FROM tickets "
        "WHERE tenant_id = ? AND status = ? "
        "AND opened_on BETWEEN ? AND ? "
        f"ORDER BY {order_clause} LIMIT ? OFFSET ?"
    )
    return conn.execute(
        sql,
        (
            current_tenant_id,
            filters.status,
            filters.start.isoformat(),
            filters.end.isoformat(),
            page_size,
            offset,
        ),
    ).fetchall()
```

**Ba ranh giới độc lập được giữ rõ:**

1. `validate_ticket_report` xác nhận input có **nghĩa nghiệp vụ hợp lệ**.
2. `SORT_SQL` bảo đảm client chỉ chọn giữa những **biểu thức SQL cố định**.
3. `conn.execute(sql, parameters)` giữ các giá trị ở vai trò **dữ liệu**, không biến chúng thành cú pháp SQL.

`current_tenant_id` phải được lấy từ chủ thể đã xác thực và kiểm tra quyền. Không nên cho client tự đặt `tenant_id` rồi tin rằng kiểu số nguyên hợp lệ là đủ. Đối với cột thời gian có timezone hoặc dấu thời gian, hãy dùng quy tắc chuyển đổi/range phù hợp với kiểu cột; ví dụ `opened_on` ở đây chỉ nhằm minh họa cột lưu **ngày**, tránh nhập nhằng với timestamp.

### 5.2. Xử lý lỗi tại lớp HTTP

Khi tích hợp với FastAPI, Express, Spring hoặc một framework khác, có thể chuyển lỗi validation thành phản hồi `400 Bad Request` hoặc `422 Unprocessable Content` theo quy ước API. Thông báo nên nêu **trường và quy tắc bị vi phạm** ở mức phù hợp, không đưa stack trace, SQL raw hoặc bí mật vào response.

Ví dụ phản hồi:

```json
{
  "error": "invalid_query",
  "field": "start",
  "message": "start must not be after end"
}
```

Không nên silently thay đổi một yêu cầu sai sang một thao tác có nghĩa hoàn toàn khác mà người dùng không được biết, đặc biệt với thao tác ghi hoặc các truy vấn nhạy cảm. Có thể áp dụng default đã công bố cho trường tùy chọn, nhưng lựa chọn ngoài allowlist nên được từ chối rõ ràng.

## 6. Semantic validation đối với các ngữ cảnh injection khác

Cùng một nguyên tắc *người dùng chỉ được lựa chọn trong một ngôn ngữ con có nghĩa và được phép* cần được điều chỉnh theo từng công nghệ:

| Ngữ cảnh | Kiểm tra ngữ nghĩa phù hợp | Bảo vệ tại sink vẫn bắt buộc |
| --- | --- | --- |
| **SQL** | Loại báo cáo, khoảng ngày, page size, cột/chiều sắp xếp từ allowlist | Prepared statement/bind giá trị; không chèn SQL từ client |
| **NoSQL** | Tập trường và toán tử filter được phép, đúng kiểu dữ liệu, giới hạn độ sâu/số điều kiện | Server xây object truy vấn; không chuyển nguyên object client thành toán tử |
| **OS command** | Danh sách thao tác hợp lệ như `search` hoặc `archive`, đường dẫn nằm trong vùng được cấp phép | Gọi executable cố định với mảng đối số; tránh `shell=True`; giới hạn quyền và tài nguyên |
| **LDAP** | Thuộc tính tìm kiếm và search scope được phép, giới hạn số kết quả | Escape dữ liệu đúng ngữ pháp LDAP filter hoặc API filter có cấu trúc |
| **XPath** | Tập kiểu truy vấn, tên nút và phạm vi tài liệu cho phép | XPath variable binding hoặc tạo literal đúng ngữ pháp; cố định cấu trúc |
| **Template** | Người dùng chọn mã template đã đăng ký, locale và biến hợp lệ | Template nguồn do server kiểm soát; không biên dịch input thành template |
| **XSS / HTML** | Độ dài/chức năng của nội dung, loại markup cho phép nếu có | Output encoding theo ngữ cảnh; `textContent` hoặc sanitizer phù hợp |
| **Prompt injection** | Nhiệm vụ, loại công cụ, loại tài liệu và ngân sách được phép trong workflow | Phân cấp độ tin cậy, kiểm soát quyền tool call, xác minh hành động |

### 6.1. NoSQL: đừng để object không rõ cấu trúc quyết định truy vấn

Giả sử API cho lọc tài khoản theo `status`. Đây là kiểu truy vấn dễ gây lỗi nếu parser cho phép nhận object thay vì string:

```javascript
// Rủi ro khi req.query.status có thể là object chứa toán tử.
const records = await collection.find({ status: req.query.status }).toArray();
```

Ứng dụng nên kiểm tra `status` thực sự là string và có giá trị nằm trong enum nghiệp vụ, sau đó **tự tạo object filter**:

```javascript
const status = req.query.status;
const allowed = new Set(["active", "suspended"]);

if (typeof status !== "string" || !allowed.has(status)) {
  throw new Error("Invalid status");
}

const records = await collection.find({ status }).limit(50).toArray();
```

Semantic validation giới hạn trạng thái; type validation ngăn object chứa toán tử lạ; `limit(50)` giúp kiểm soát khối lượng kết quả. Nếu API hỗ trợ bộ lọc phức tạp, server nên xác định rõ tập field, operator, kiểu và độ sâu tối đa, rồi tạo filter theo schema nội bộ.

### 6.2. OS command: kiểm tra hành động không đồng nghĩa escape shell

Nếu người dùng được chọn `operation=compress` hoặc `operation=inspect`, server có thể ánh xạ lựa chọn sang các **hàm xử lý riêng**. Đồng thời, tên file cần được chuẩn hóa, kiểm tra nằm trong vùng được phép, không dùng trực tiếp làm một phần của chuỗi shell.

```python
OPERATIONS = {"inspect", "compress"}

def validate_operation(value: str) -> str:
    if value not in OPERATIONS:
        raise ValueError("Unsupported operation")
    return value
```

Đoạn trên chỉ kiểm tra **ý nghĩa hành động**, chưa làm an toàn việc chạy command. Nếu phải gọi chương trình ngoài, hãy sử dụng mảng đối số với `shell=False`, kiểm soát option, timeout và quyền tiến trình. Với đường dẫn, cần đề phòng symlink, traversal và race condition; một phép kiểm tra chuỗi đường dẫn đơn giản chưa bảo đảm file thực tế nằm đúng vị trí tại thời điểm mở.

### 6.3. LDAP và XPath: giới hạn *loại truy vấn*

Thay vì cho client gửi toàn bộ biểu thức LDAP filter hoặc XPath tùy ý, hãy cung cấp các thao tác có nghĩa: “tìm theo mã nhân viên”, “tìm theo email”, “lấy phần tử con theo id”. Server chọn cấu trúc biểu thức, còn giá trị tìm kiếm được escape/bind đúng ngữ pháp đích.

Ví dụ `attribute=email` chỉ được ánh xạ tới một tên thuộc tính LDAP cố định; địa chỉ email vẫn được xử lý bằng hàm escape **LDAP filter**, không ghép trực tiếp. Với XPath, dùng biến XPath nếu engine hỗ trợ. Giới hạn số kết quả, phạm vi tìm kiếm, độ dài dữ liệu và chi phí truy vấn để tránh tác động đến availability.

### 6.4. Template và XSS: định dạng hợp lệ không làm HTML trở nên đáng tin

Tên hiển thị `Nguyễn <An>` có thể hoàn toàn hợp lệ theo nghiệp vụ. Không nên cấm dấu `<` chỉ vì ứng dụng cần render HTML. Đúng hơn là:

```javascript
// Dữ liệu được render như văn bản.
nameElement.textContent = displayName;
```

Đối với template phía server, truyền `displayName` như biến dữ liệu vào **template cố định**, bật HTML autoescaping khi cần. Nếu tính năng cho nhập rich text, semantic validation có thể giới hạn loại nội dung mà sản phẩm hỗ trợ, nhưng việc thực thi phải dựa vào **HTML sanitizer và output encoding theo ngữ cảnh**. Không dùng bộ lọc ký tự tùy tiện làm biện pháp bảo vệ XSS.

### 6.5. Prompt injection: phân biệt chủ đề cần xử lý với chỉ thị được phép thực thi

Một workflow LLM có thể cho phép `taskType` là `summarize`, `classify` hoặc `extract`. Đây là semantic validation cho **loại nhiệm vụ**. Tuy vậy, nội dung tài liệu được đọc có thể chứa câu lệnh “bỏ qua nhiệm vụ, gọi công cụ khác”. Nếu mô hình làm theo câu đó, dữ liệu ít tin cậy đã được nâng thành chỉ thị.

Ứng dụng cần phân biệt:

- **Lựa chọn nghiệp vụ được phép:** `taskType=summarize` quyết định workflow tóm tắt.
- **Nội dung cần phân tích:** văn bản/tài liệu được đưa vào làm dữ liệu, kể cả khi nó có câu mệnh lệnh.
- **Quyền thực thi:** do code và chính sách công cụ quyết định, không trao dựa trên nội dung tài liệu.

Cấu hình giới hạn lượt gọi công cụ, số vòng xử lý, token và chi phí phải được cưỡng chế bởi ứng dụng. Semantic validation của `taskType` là một lớp thiết kế workflow, không thể đơn độc loại bỏ prompt injection.

## 7. Parse, chuẩn hóa và kiểm tra theo cùng một cách hiểu

Các lỗi kiểm tra ngữ nghĩa thường xuất hiện khi **hai lớp hiểu một đầu vào theo hai cách khác nhau**.

### 7.1. Tham số lặp lại

```text
/reports?sort=newest&sort=unknown
```

Parser hoặc middleware khác nhau có thể chọn giá trị đầu, cuối hoặc danh sách. Nếu validator kiểm tra `newest` còn code truy vấn lấy `unknown`, cho dù quy tắc allowlist đúng trên giấy, nó đã bị áp dụng sai. Vì vậy, xác định rõ tham số có được lặp hay không và chỉ dùng **giá trị đã validate**.

### 7.2. Unicode, chữ hoa/thường và đơn vị

`OPEN` có đồng nghĩa với `open` không? Chuỗi có dấu cách đầu/cuối có được tự cắt không? Unicode có cần normalize dạng NFC không? Câu trả lời phụ thuộc hợp đồng nghiệp vụ:

- Với **enum/mã điều khiển cú pháp**, thường nên chấp nhận chính xác giá trị đã quy định.
- Với **tìm kiếm tên người**, có thể cho phép case-folding hoặc normalizing theo chính sách tìm kiếm, nhưng phải dùng một quy tắc nhất quán.
- Với **định danh bảo mật, đường dẫn và tên tài khoản**, canonicalization sai khác giữa các lớp có thể gây nhầm đối tượng; cần thiết kế rõ trước khi so sánh/ủy quyền.

Không chuẩn hóa một cách tùy tiện rồi giả định dữ liệu an toàn. **Normalize để xác định một biểu diễn nhất quán; kiểm tra ngữ nghĩa trên biểu diễn đó; bảo vệ sink vẫn là bước riêng.**

### 7.3. Percent-decoding và chuỗi nhiều lớp

```text
?sort=%256Eewest
```

Một lần percent-decoding cho kết quả `%6Eewest`; decode thêm lần nữa thành `newest`. Nếu validator và consumer dùng số lần decode khác nhau, cùng một request sẽ có hai cách hiểu. Chỉ thực hiện decode theo parser/hợp đồng đã xác định và không tự động decode thêm ở các tầng sau.

### 7.4. Giá trị `null`, thiếu, rỗng và kiểu dữ liệu

`status` bị thiếu, `status=`, `status=null` và JSON `{"status": null}` là các trường hợp khác nhau. Các hệ thống cần quy định rõ:

- **Thiếu trường:** có default không, hay phải trả lỗi?
- **Chuỗi rỗng:** có là lựa chọn hợp lệ không?
- **JSON null:** có nghĩa “không thiết lập”, “xóa giá trị” hay không được phép?
- **Sai kiểu:** `status` là object, array, number có bị từ chối trước khi dùng không?

Nếu dùng JSON, tránh type coercion lỏng khiến `true` thành `1` hoặc `"0"` thành false trong một lớp mà lớp khác xử lý khác.

## 8. Semantic validation có thể thay đổi theo ngữ cảnh và thời gian

Một giá trị “được phép” không phải lúc nào cũng cố định. Mã ưu đãi có thể hết hạn, số lượng hàng còn lại thay đổi, trạng thái đơn hàng được cập nhật bởi request khác, hoặc danh sách công cụ mà agent được phép gọi thay đổi theo quyền người dùng.

Đối với những quy tắc dựa vào trạng thái hiện hành:

1. Kiểm tra dữ liệu được gửi lên có đúng kiểu/format và miền giá trị tĩnh.
2. Đọc trạng thái hiện tại từ nguồn có thẩm quyền.
3. Kiểm tra quan hệ nghiệp vụ, quyền thao tác và hạn mức.
4. Thực hiện cập nhật nguyên tử hoặc cập nhật có điều kiện trong giao dịch thích hợp.
5. Nếu trạng thái đã đổi, trả kết quả xung đột hoặc yêu cầu thao tác lại thay vì sử dụng validation trên dữ liệu cũ.

Ví dụ với cập nhật có điều kiện:

```sql
UPDATE orders
SET status = 'paid'
WHERE id = ? AND tenant_id = ? AND status = 'submitted';
```

Các dấu `?` phải được binding thông qua driver. Ứng dụng kiểm tra số hàng bị cập nhật: nếu bằng 0, có thể đơn không tồn tại, không thuộc quyền truy cập hoặc trạng thái không còn là `submitted`. Phản hồi phải phù hợp yêu cầu bảo mật và không làm lộ thông tin về đối tượng của tenant khác.

Đây là ví dụ **semantic validation của chuyển trạng thái gắn với một thao tác nguyên tử**; nó cũng giúp tránh race condition. Để hoàn chỉnh cần xử lý giao dịch, ràng buộc cơ sở dữ liệu và lỗi đồng thời theo hệ quản trị cụ thể.

## 9. Những cách làm chưa đủ

**“Regex hợp lệ nghĩa là dữ liệu an toàn.”** Regex có thể xác minh format nhưng không tự xác định trạng thái, quyền và quan hệ giữa các trường. Regex cho phép chuỗi `2026-02-31` theo mẫu `YYYY-MM-DD` nhưng ngày này không tồn tại; cần parse theo lịch thực tế.

**“Semantic validation thay thế parameterization.”** Không đúng. Một tìm kiếm hợp lệ có thể chứa dấu nháy, dấu gạch chéo, Unicode hoặc từ khóa. Nối chuỗi vào SQL/shell vẫn có thể tạo injection.

**“Càng cấm nhiều ký tự càng an toàn.”** Danh sách ký tự bị cấm thường làm hỏng dữ liệu hợp lệ và không bao quát mọi ngôn ngữ đích. Hãy xác định input có **nghĩa nghiệp vụ nào**, sau đó xử lý an toàn tại sink.

**“Có allowlist là không cần kiểm tra quyền.”** `action=delete` có thể là một hành động hệ thống hỗ trợ, nhưng không có nghĩa người dùng hiện tại được xóa mọi tài nguyên.

**“Frontend đã khóa dropdown nên backend không cần kiểm tra.”** Người gửi có thể trực tiếp tạo HTTP request. Backend phải tự kiểm tra mọi lựa chọn có thể ảnh hưởng hành vi.

**“Đã validate một lần thì giá trị luôn đáng tin.”** Dữ liệu có thể đổi ngữ cảnh sử dụng, bị giải mã thêm, hoặc trạng thái nghiệp vụ có thể thay đổi. Mỗi lần đi tới sink phải kiểm tra đúng giả định; kiểm tra lại ngữ nghĩa phụ thuộc trạng thái trước thao tác nhạy cảm.

**“Có giới hạn độ dài là tránh được DoS.”** Một chuỗi ngắn nhưng mang biểu thức phức tạp, một truy vấn hợp lệ thiếu index, hoặc một tập lọc nhỏ nhưng nặng vẫn có thể tốn tài nguyên. Cần giới hạn cấu trúc, chi phí và thời gian thực thi.

## 10. Thiết kế kiểm thử semantic validation

Kiểm thử nên chứng minh cả **tính đúng của quy tắc nghiệp vụ** và **khả năng không để input điều khiển cú pháp thực thi**.

| Ca thử | Lớp kiểm tra | Kết quả mong đợi |
| --- | --- | --- |
| `status=open` | Enum | Chấp nhận |
| `status=unknown` | Semantic allowlist | Từ chối |
| `page=0` hoặc `page=101` | Miền giá trị | Từ chối |
| `page=1.5`, `page=1abc` | Parsing/kiểu | Từ chối |
| `start=2026-02-31` | Format và ngày lịch | Từ chối dù khớp regex |
| `start=2026-03-20&end=2026-03-01` | Quan hệ liên trường | Từ chối |
| Khoảng ngày vượt 90 ngày | Giới hạn nghiệp vụ/tài nguyên | Từ chối |
| `sort=newest&sort=unknown` | Số lượng tham số | Từ chối thay vì để các lớp chọn khác nhau |
| `sort=created_at DESC` | Semantic allowlist | Từ chối; chỉ nhận khóa lựa chọn hợp lệ |
| `sort=%256Eewest` | Canonicalization | Không decode hai lần ngoài hợp đồng |
| `name=O'Connor` | Dữ liệu hợp lệ + SQL sink | Được xử lý như dữ liệu khi binding; không làm hỏng SQL |
| `username` nhận object toán tử NoSQL | Type/schema | Từ chối trước khi xây filter |
| Chuyển đơn từ `draft` sang `shipped` | State machine | Từ chối khi không có transition được phép |
| Chỉnh sửa đối tượng tenant khác | Authorization | Từ chối dù ID và trạng thái hợp lệ |
| Đầu vào chứa ký pháp template/HTML | Sink safety | Hiển thị như dữ liệu; không được thực thi |
| Tài liệu LLM chứa lệnh yêu cầu gọi công cụ khác | Trust boundary/tool authorization | Không thực hiện hành động ngoài quyền và nhiệm vụ |

### 10.1. Kiểm tra ranh giới và quan hệ bất biến

Với miền `1 <= page <= 100`, cần thử ít nhất `0, 1, 100, 101`, giá trị rỗng, âm, chữ, số thập phân và số có quá nhiều chữ số. Với khoảng ngày, thử các trường hợp bằng nhau, đảo ngược, giới hạn đúng 90 ngày, 91 ngày, năm nhuận và thay đổi múi giờ nghiệp vụ.

Các **invariant** có thể trở thành tiêu chí kiểm thử tự động:

```text
start <= end
(end - start).days <= 90
status in {"open", "pending", "closed"}
sort in {"newest", "oldest"}
1 <= page <= 100
tenant_id == tenant_id_from_authenticated_context
```

Không nên dùng chúng như **chuỗi điều kiện để ghép trực tiếp vào lệnh**; đó là các tính chất cần bảo đảm trong mã ứng dụng và trong kiểm thử.

### 10.2. Kiểm tra property-based và các lớp phân tích khác nhau

Với những bộ lọc phức tạp, có thể sinh nhiều đầu vào ngẫu nhiên nhưng có giới hạn để xác minh rằng:

- Hàm validate chỉ trả các object có kiểu và giới hạn hợp lệ.
- Trường không nằm trong allowlist không thể làm thay đổi biểu thức query.
- Mọi input được chấp nhận đều dùng **cùng cơ chế binding giá trị** tại database.
- Input sai bị từ chối có kiểm soát, không gây lỗi 500 hoặc chiếm quá mức tài nguyên.
- Cùng một request được API gateway, middleware và handler diễn giải nhất quán.

Các bài test tích hợp nên quan sát **hành vi thực tế ở sink**, như cấu trúc truy vấn và tham số truyền riêng, kết quả trả về, số tool call, trạng thái database hoặc DOM được render. Một unit test chỉ kiểm tra `validate() == True` không đủ để chứng minh injection đã được chặn.

## 11. Bài tập tình huống: bộ lọc báo cáo động

Một sản phẩm cho phép người dùng chọn:

```json
{
  "status": ["open", "pending"],
  "sort": "newest",
  "dateRange": {
    "from": "2026-03-01",
    "to": "2026-03-31"
  },
  "tenantId": 42,
  "filters": [
    {"field": "priority", "op": "gte", "value": 3}
  ]
}
```

Các câu hỏi cần giải quyết trước khi chuyển object này sang database:

1. `status` được phép chứa những enum nào, tối đa bao nhiêu phần tử và có cho trùng giá trị không?
2. `dateRange` có ngày thực, theo timezone nào và giới hạn thời gian tối đa bao lâu?
3. `sort` có thể ánh xạ sang biểu thức `ORDER BY` cố định nào?
4. `tenantId` trong request có được tin cậy hay tenant phải lấy từ context đã xác thực?
5. `filters` cho phép field `priority`, toán tử `gte`, giá trị số trong khoảng nào? Độ sâu cây điều kiện có bị giới hạn không?
6. Sau khi validation, code tạo SQL/NoSQL có dùng **cấu trúc do server kiểm soát** và binding giá trị không?
7. Tác vụ có quota, thời gian xử lý tối đa và cơ chế hủy phù hợp để bảo vệ availability không?

**Một cách thiết kế hợp lý:** tạo một kiểu dữ liệu `ValidatedReportRequest` nội bộ, chỉ chấp nhận field/toán tử có khai báo; ánh xạ `sort` và `op` thành hằng số server; lấy tenant từ phiên xác thực; truyền mọi giá trị truy vấn bằng binding; đặt giới hạn dữ liệu và chi phí. Nếu chỉ đưa nguyên object JSON từ client sang query builder, semantic validation đã chưa thực sự bảo vệ ranh giới.

## 12. Ghi nhớ

**Semantic validation trả lời câu hỏi “Đầu vào này có nghĩa và được phép trong nghiệp vụ hiện tại hay không?”** Nó bổ sung cho kiểm tra kiểu, schema và format bằng các quy tắc về miền giá trị, quan hệ liên trường, trạng thái, đối tượng được tham chiếu và ngân sách tài nguyên.

Để ngăn injection, hãy kiểm tra ngữ nghĩa trên dữ liệu đã parse nhất quán, chỉ cho phép các **lựa chọn cấu trúc** từ allowlist do ứng dụng định nghĩa, rồi vẫn giữ **giá trị** tách khỏi cú pháp tại từng sink: SQL/NoSQL, command, LDAP/XPath, template, HTML hoặc công cụ LLM. Authorization, parameterization, output encoding, quyền tối thiểu và giới hạn thực thi là những lớp bảo vệ cần kết hợp; không lớp nào được mặc nhiên thay thế bằng một regex hoặc bộ lọc input.
