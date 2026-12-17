# Idempotency và xử lý yêu cầu được gửi lại

> **Trọng tâm bài học:** Thiết kế API nhận lại cùng một ý định mà không lặp thay đổi nghiệp vụ, kể cả khi response bị mất sau commit. **Nguyên tắc cốt lõi:** Giữ ổn định khóa và dữ liệu ở client, đồng thời lưu thay đổi nghiệp vụ cùng kết quả lũy đẳng trong một ranh giới nguyên tử; hiệu ứng ngoài ranh giới đó cần cơ chế chống lặp riêng.

## Mục tiêu học tập

- Phân biệt tính lũy đẳng của phương thức HTTP, phát lại response và chống lặp hiệu ứng phụ.
- Thiết kế phạm vi khóa, dữ liệu chuẩn hóa và dấu vân tay để phát hiện dùng lại khóa sai ý định.
- Phân tích các điểm lỗi trước/sau commit và áp dụng giao dịch SQLite để không tạo đơn nháp trùng.
- Xây dựng chính sách retry có deadline, backoff, jitter và cách xử lý kết quả chưa rõ.
- Kiểm chứng hành vi gửi lại, xung đột dữ liệu, cách ly tenant và ranh giới outbox/consumer bằng các tiêu chí nghiệm thu cụ thể.

Một client gửi `POST /orders`, máy chủ ghi đơn hàng thành công nhưng kết nối bị ngắt trước khi client nhận được phản hồi. Người dùng bấm lại nút “Tạo đơn”. Nếu máy chủ xem đây là một thao tác mới, hệ thống có thể tạo hai đơn hàng dù người dùng chỉ muốn một.

Đây không phải trường hợp hiếm chỉ xuất hiện khi mạng hỏng. Timeout tại reverse proxy, ứng dụng di động chuyển mạng, worker chạy lại sau khi khởi động, hàng đợi giao lại thông điệp và người dùng nhấp đúp đều có thể làm cùng một ý định đến máy chủ nhiều lần.

Bài học này trình bày cách thiết kế API Python để nhận biết yêu cầu gửi lại, bảo vệ thay đổi dữ liệu và cho client biết nên tiếp tục thế nào. Trọng tâm là ranh giới giao dịch, tính đồng thời và trạng thái chưa rõ kết quả, không chỉ là thêm một header vào endpoint.

## 1. Tính lũy đẳng bảo vệ điều gì?

Một thao tác có tính lũy đẳng, hay *idempotent*, khi thực hiện cùng thao tác nhiều lần có cùng tác động dự kiến lên trạng thái tài nguyên như thực hiện một lần.

Với thao tác gán trạng thái:

```text
đặt trạng thái đơn hàng = "cancelled"
```

Gửi lại thao tác không nhất thiết tạo thêm thay đổi nghiệp vụ. Ngược lại:

```text
tăng số lượng sản phẩm thêm 1
```

Mỗi lần thực hiện có thể tạo một thay đổi mới. Đây không phải thao tác lũy đẳng nếu không có thêm cơ chế nhận diện thao tác.

Có ba điều cần phân biệt:

- **Trạng thái nghiệp vụ:** Có phát sinh thêm đơn hàng, khoản thu, lượt trừ tồn kho hay email không?
- **Phản hồi HTTP:** Mã trạng thái, body và header có được phát lại giống kết quả ban đầu không?
- **Hiệu ứng phụ:** Ghi audit, gửi webhook hoặc đẩy tác vụ có bị lặp không?

Tính lũy đẳng của phương thức HTTP không đòi hỏi mọi lần gọi đều trả về body giống nhau. Ví dụ, xóa một tài nguyên lần đầu có thể trả `204`, lần sau trả `404`; tài nguyên vẫn ở trạng thái đã bị xóa. Ngược lại, một API có hợp đồng khóa lũy đẳng có thể chủ động lưu và phát lại cùng kết quả để client đối chiếu dễ hơn.

Log truy cập vẫn có thể ghi mỗi lần nhận yêu cầu. Nhưng nếu “log” đó thực chất là một sự kiện kích hoạt thanh toán hay gửi hàng thì nó là hiệu ứng nghiệp vụ và cũng cần được chống lặp.

### Ngữ nghĩa phương thức không thay thế thiết kế nghiệp vụ

| Phương thức | Ngữ nghĩa thông thường | Điều cần chú ý |
|---|---|---|
| `GET`, `HEAD` | An toàn và lũy đẳng | Không dùng đường đọc để thực hiện thao tác như thu tiền hoặc xác nhận đơn. |
| `PUT` | Lũy đẳng | Mô hình thay thế trạng thái mong muốn; vẫn phải kiểm soát các hiệu ứng phụ do triển khai tạo ra. |
| `DELETE` | Lũy đẳng | Kết quả phản hồi có thể đổi khi tài nguyên đã không còn. |
| `POST` | Không được mặc định là lũy đẳng | Thường cần khóa lũy đẳng hoặc một định danh nghiệp vụ duy nhất cho thao tác tạo mới. |
| `PATCH` | Không mặc định lũy đẳng | “Đặt số lượng bằng 5” khác “cộng thêm 5”. Phải đọc hợp đồng cụ thể. |

Thiết kế đúng là mô tả rõ điều client được phép gửi lại và hiệu ứng nào được bảo vệ. Chỉ đổi `POST` thành `PUT` mà không thay đổi mô hình tài nguyên không tự giải quyết được vấn đề.

## 2. Khóa lũy đẳng đại diện cho một ý định

Với một thao tác tạo mới, client có thể gửi một khóa do chính nó sinh ra:

```http
POST /orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: 22a4d8db-b12c-42c4-8317-7f18670e5605
Authorization: Bearer <access-token>

{"sku":"BOOK-PY-01","quantity":2}
```

Trong hợp đồng minh họa của bài học:

1. Khóa mới và dữ liệu hợp lệ: máy chủ thực hiện thao tác, lưu kết quả.
2. Cùng khóa, cùng phạm vi, cùng dữ liệu đã chuẩn hóa: máy chủ trả lại kết quả đã lưu, không tạo thêm đơn.
3. Cùng khóa, cùng phạm vi nhưng dữ liệu khác: máy chủ từ chối vì client đang dùng lại khóa cho một ý định khác.
4. Cùng dữ liệu nhưng khóa khác: đây là thao tác mới, trừ khi quy tắc nghiệp vụ có một ràng buộc chống trùng riêng.

Luồng dưới đây áp dụng cho nhánh đồng bộ, dùng giao dịch ngắn của ví dụ SQLite. Nhánh ghi mới và nhánh đọc kết quả đều nằm sau khi đã lấy quyền ghi; nếu không lấy được trong thời gian chờ thì không thực thi nghiệp vụ.

```mermaid
flowchart TD
    A["Nhận khóa và body"] --> B["Xác thực, phân quyền, kiểm tra đầu vào"]
    B --> C["Chuẩn hóa và tính dấu vân tay"]
    C --> D{"Lấy được giao dịch ghi?"}
    D -->|Không| E["Báo bận, thử lại cùng khóa"]
    D -->|Có| F{"Đã có khóa trong phạm vi?"}
    F -->|Chưa| G["Tạo đơn và lưu kết quả trong cùng giao dịch"]
    G --> H["Commit rồi trả kết quả mới"]
    F -->|Có| I{"Dấu vân tay có trùng?"}
    I -->|Không| J["Rollback và báo xung đột"]
    I -->|Có| K["Kết thúc giao dịch rồi phát lại kết quả đã lưu"]
```

`Idempotency-Key` ở đây là tên header mà API lựa chọn và công bố. Không nên giả định mọi dịch vụ đều có cùng định dạng khóa, mã lỗi, thời hạn lưu hay chính sách phát lại lỗi chỉ vì dùng chung tên header.

### Sinh khóa khi bắt đầu thao tác, không phải khi gửi từng HTTP request

Client nên tạo một khóa đủ khó trùng, chẳng hạn UUID ngẫu nhiên, rồi giữ nguyên khóa đó cho tất cả lần thử của **cùng một ý định**. Nếu ứng dụng cần sống sót qua việc đóng màn hình hoặc khởi động lại, cặp khóa và dữ liệu thao tác phải được lưu bền vững tại client.

```text
Người dùng bắt đầu tạo đơn A
  → tạo key-A và chụp dữ liệu A
  → gửi A với key-A
  → timeout
  → gửi lại đúng A với key-A

Người dùng chủ động tạo đơn B
  → tạo key-B, dù B có thể có cùng sản phẩm và số lượng với A
```

Sinh khóa mới sau mỗi timeout làm mất tác dụng chống lặp. Ngược lại, dùng mã người dùng làm khóa cho mọi lần đặt hàng sẽ khiến các đơn hợp lệ về sau bị nhầm thành bản gửi lại.

Khóa không phải mật khẩu và không thay thế xác thực. Tuy vậy, không đưa email, token truy cập hay dữ liệu cá nhân vào khóa; tránh ghi toàn bộ khóa vào log nếu không cần thiết.

### Phạm vi khóa phải rõ ràng

Một khóa thường chỉ có ý nghĩa trong một phạm vi như:

```text
(tenant_id, operation, idempotency_key)
```

Trong đó:

- `tenant_id` lấy từ danh tính đã xác thực, không tin trực tiếp giá trị do client tự khai.
- `operation` phân biệt endpoint và phiên bản ngữ nghĩa thao tác.
- Nếu thao tác nhắm một tài nguyên cụ thể, định danh tài nguyên phải thuộc phạm vi hoặc dấu vân tay yêu cầu.

Hai tenant có thể tình cờ dùng cùng chuỗi khóa mà không được nhìn thấy kết quả của nhau. Tùy hệ thống, phạm vi có thể cần thêm người dùng hoặc chủ thể ủy quyền. Điều quan trọng là nó phải khớp với ranh giới bảo mật và được áp dụng nhất quán ở cả lúc ghi lẫn lúc đọc.

Mỗi lần gửi lại vẫn phải qua xác thực và kiểm tra quyền hiện tại trước khi trả kết quả. Một bản ghi lũy đẳng không phải quyền truy cập vĩnh viễn vào dữ liệu cũ.

## 3. So sánh ý nghĩa yêu cầu, không chỉ chuỗi JSON

Nếu cùng khóa được gửi với `quantity=2` rồi `quantity=20`, trả kết quả của lần đầu mà không báo lỗi có thể che giấu lỗi nghiêm trọng ở client. Máy chủ cần lưu một *request fingerprint*, tức dấu vân tay của dữ liệu có ý nghĩa đối với thao tác.

Một cách tiếp cận:

```text
parse và kiểm tra schema
  → chuẩn hóa theo quy tắc nghiệp vụ
  → biểu diễn xác định
  → băm
```

Ví dụ, hai JSON dưới đây có thứ tự thuộc tính khác nhau nhưng cùng nội dung:

```json
{"sku":"BOOK-PY-01","quantity":2}
```

```json
{"quantity":2,"sku":"BOOK-PY-01"}
```

Băm trực tiếp byte của HTTP body sẽ coi chúng khác nhau. Với schema đơn giản, có thể băm JSON đã được kiểm tra kiểu, sắp xếp khóa và loại bỏ khoảng trắng không cần thiết.

Tuy nhiên, “sắp xếp khóa JSON” không phải lời giải tổng quát cho mọi kiểu dữ liệu:

- Quyết định rõ trường thiếu có tương đương trường có giá trị mặc định hay không.
- Không tự sắp xếp mảng nếu thứ tự phần tử có ý nghĩa.
- Không tự viết hoa, cắt khoảng trắng hoặc làm tròn số nếu nghiệp vụ chưa cho phép.
- Với tiền, dùng biểu diễn đã quy định như số nguyên theo đơn vị nhỏ nhất hoặc chuỗi thập phân hợp lệ; tránh tạo dấu vân tay từ số thực có ý nghĩa mơ hồ.
- Đưa path parameter, query parameter và header có ảnh hưởng đến kết quả vào phạm vi hoặc dữ liệu băm.
- Không đưa request ID, trace ID, thời điểm gửi lại hay `User-Agent` vào nếu chúng chỉ phục vụ quan sát hệ thống.

Dấu vân tay giúp phát hiện sử dụng sai khóa, không phải để suy ra ý định từ mọi yêu cầu có body giống nhau. Hai lần mua cùng một sản phẩm vẫn có thể là hai ý định hợp lệ.

## 4. Ranh giới giao dịch quyết định tính đúng đắn

Mẫu xử lý dễ sai nhất là:

```text
nếu key chưa có:
    tạo đơn hàng
    ghi key vào cache
```

Nó có hai lỗ hổng:

1. Hai worker cùng kiểm tra trước khi worker nào kịp ghi khóa, rồi cả hai cùng tạo đơn.
2. Worker tạo đơn thành công nhưng chết trước khi ghi khóa. Yêu cầu gửi lại lại tạo đơn mới.

Khóa trong một dictionary Python hay `threading.Lock` không giải quyết được nhiều process WSGI, nhiều worker ASGI, nhiều container hoặc khởi động lại ứng dụng. Cơ chế bảo vệ phải nằm tại nơi tất cả worker cùng nhìn thấy và đủ bền cho cửa sổ gửi lại đã cam kết.

### Khi toàn bộ thay đổi nằm trong một cơ sở dữ liệu

Có thể đặt thay đổi nghiệp vụ và bản ghi kết quả lũy đẳng trong **cùng một giao dịch**:

```text
BEGIN
  giành quyền xử lý khóa trong phạm vi đã định
  kiểm tra dấu vân tay nếu khóa đã tồn tại
  tạo hoặc cập nhật dữ liệu nghiệp vụ
  lưu mã phản hồi, body và header được phép phát lại
COMMIT
trả HTTP response
```

Khi đó:

| Điểm xảy ra lỗi | Trạng thái bền vững | Lần gửi lại nên làm gì? |
|---|---|---|
| Trước khi giao dịch bắt đầu | Chưa có thay đổi | Có thể thực hiện thao tác. |
| Sau khi sửa dữ liệu nhưng trước commit, giao dịch bị rollback | Không có thay đổi đã commit | Có thể thực hiện lại. |
| Commit thành công nhưng response bị mất | Dữ liệu và kết quả lũy đẳng đều đã tồn tại | Phát lại kết quả đã lưu. |
| Không biết commit đã thành công hay chưa | Chưa rõ đối với client | Thử lại với cùng khóa hoặc tra cứu, không tự tạo ý định mới. |

Ứng dụng phải dựa vào giao dịch, khóa hoặc ràng buộc duy nhất của cơ sở dữ liệu. Một câu `SELECT` rồi một câu `INSERT` không tự trở nên an toàn chỉ vì cả hai xuất hiện trong cùng một hàm Python.

### Xử lý bản đang chạy

Có hai mô hình thường gặp:

- **Giao dịch ngắn, đồng bộ:** yêu cầu cạnh tranh chờ giao dịch trước hoàn tất, sau đó đọc kết quả. Nếu không thể chờ trong giới hạn cho phép, trả lỗi tạm thời để client gửi lại cùng khóa.
- **Tác vụ dài, bất đồng bộ:** lưu một bản ghi thao tác có trạng thái và trả `202 Accepted` cùng đường dẫn tra cứu. Gửi lại cùng khóa phải trỏ về cùng thao tác, không tạo một job mới.

Với mô hình thứ hai, có thể dùng các trạng thái như `PROCESSING`, `SUCCEEDED`, `FAILED_FINAL`. Đây là trạng thái nội bộ, không phải bộ tên bắt buộc cho mọi API. Cần có chủ sở hữu công việc, thời hạn thuê xử lý, quy trình phục hồi và cách ngăn worker cũ tiếp tục ghi sau khi đã mất quyền xử lý. Hết thời gian chờ không chứng minh hiệu ứng chưa xảy ra, nên không được đơn giản xóa bản ghi `PROCESSING` rồi chạy lại mọi thứ.

## 5. Sản phẩm mẫu: tạo đơn nháp trong cùng giao dịch SQLite

**Kịch bản đầu-cuối:** `tenant-a` tạo đơn nháp cho `BOOK-PY-01`, số lượng `2`, khóa `example-key-1`. Lần gọi đầu đã commit nhưng client không nhận được response; lần gửi lại phải lấy đúng kết quả đã lưu. Nếu lần tiếp theo dùng cùng khóa nhưng đổi số lượng thành `3`, hệ thống phải báo xung đột và vẫn chỉ có một đơn.

Ví dụ sau dùng thư viện chuẩn Python **3.11 trở lên** và một cơ sở dữ liệu SQLite trên đĩa. Sản phẩm đầu ra là phần lõi xử lý có thể chạy độc lập cùng đoạn kiểm chứng ở cuối mục này. Nó minh họa phần xử lý nghiệp vụ phía sau API, không phải một ứng dụng thương mại hoàn chỉnh. Đơn hàng chỉ là bản ghi nháp; ví dụ **không** thu tiền, trừ kho hay gửi email.

Các lựa chọn cố ý giữ đơn giản:

- Một kết nối mới cho mỗi lần gọi để vòng đời giao dịch không lẫn giữa các request.
- `BEGIN IMMEDIATE` tuần tự hóa các giao dịch ghi, thay vì cho hai worker cùng vượt qua bước kiểm tra rồi cùng tạo đơn.
- Dữ liệu đơn và kết quả lũy đẳng commit cùng nhau để không có cửa sổ đơn đã tồn tại nhưng kết quả chống lặp chưa được lưu.
- Không lưu trạng thái đang xử lý ở ngoài giao dịch.
- Chỉ lưu kết quả thành công; lỗi kiểm tra đầu vào xảy ra trước giao dịch.
- Chưa có cơ chế hết hạn bản ghi.

SQLite phù hợp để quan sát cơ chế với tải nhỏ. Khóa ghi ở đây có phạm vi rộng, không chỉ riêng một khóa lũy đẳng. Với hệ thống nhiều máy chủ hoặc tải ghi lớn, cần thiết kế tương đương trên cơ sở dữ liệu phù hợp; không chỉ sao chép nguyên câu lệnh khóa.

### Schema và kiểu kết quả

```python
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import re
import sqlite3
from uuid import uuid4


OPERATION = "POST /orders:v1"
KEY_PATTERN = re.compile(r"[A-Za-z0-9._:-]{1,128}")

SCHEMA = """
CREATE TABLE IF NOT EXISTS orders (
    order_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    sku TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    state TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS idempotency_results (
    tenant_id TEXT NOT NULL,
    operation TEXT NOT NULL,
    idem_key TEXT NOT NULL,
    request_hash TEXT NOT NULL,
    status_code INTEGER NOT NULL,
    response_json TEXT NOT NULL,
    location TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (tenant_id, operation, idem_key)
);
"""


@dataclass(frozen=True)
class SavedResponse:
    status_code: int
    body_json: str
    location: str
    replayed: bool


class KeyConflict(Exception):
    pass


class RetryableBusy(Exception):
    pass


def init_db(db_path: str) -> None:
    # Chạy khi chuẩn bị CSDL cho ví dụ, không chạy ở từng request.
    with closing(sqlite3.connect(db_path)) as conn:
        conn.executescript(SCHEMA)
        conn.commit()
```

Trong ứng dụng thật, dùng migration để quản lý schema. Đặt kích thước tối đa của HTTP body, thời gian chờ và giới hạn tốc độ trước khi dữ liệu đến tầng xử lý này.

### Kiểm tra và tạo dấu vân tay

```python
def normalize_payload(payload: dict) -> dict:
    if not isinstance(payload, dict):
        raise ValueError("Body phải là một JSON object")
    if set(payload) != {"sku", "quantity"}:
        raise ValueError("Body chỉ gồm sku và quantity")

    sku = payload["sku"]
    quantity = payload["quantity"]

    if not isinstance(sku, str):
        raise ValueError("sku phải là chuỗi")
    sku = sku.strip()  # Hợp đồng ví dụ cho phép bỏ khoảng trắng hai đầu.
    if not 1 <= len(sku) <= 64:
        raise ValueError("sku phải dài từ 1 đến 64 ký tự")

    # bool là lớp con của int trong Python, nên kiểm tra kiểu chính xác.
    if type(quantity) is not int or not 1 <= quantity <= 1000:
        raise ValueError("quantity phải là số nguyên từ 1 đến 1000")

    return {"sku": sku, "quantity": quantity}


def fingerprint(payload: dict) -> str:
    canonical = json.dumps(
        {"operation": OPERATION, "payload": payload},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
```

Hợp đồng này quy định rõ việc bỏ khoảng trắng ở `sku`; nó không tự viết hoa mã sản phẩm. `tenant_id` không cần nằm lại trong dữ liệu băm vì đã thuộc khóa chính khi tra cứu. Nếu sau này thêm một tùy chọn có ảnh hưởng đến đơn hàng, phải đưa nó vào dữ liệu đã kiểm tra và dấu vân tay.

### Thực thi và phát lại kết quả

```python
def create_order(
    db_path: str,
    tenant_id: str,
    payload: dict,
    idem_key: str,
) -> SavedResponse:
    # tenant_id phải do tầng xác thực/ủy quyền cung cấp.
    if not tenant_id:
        raise ValueError("Thiếu tenant đã xác thực")
    if not isinstance(idem_key, str) or not KEY_PATTERN.fullmatch(idem_key):
        raise ValueError("Idempotency-Key không hợp lệ")

    data = normalize_payload(payload)
    request_hash = fingerprint(data)
    conn = sqlite3.connect(db_path, timeout=2.0, isolation_level=None)
    conn.row_factory = sqlite3.Row

    try:
        conn.execute("BEGIN IMMEDIATE")
        saved = conn.execute(
            """
            SELECT request_hash, status_code, response_json, location
            FROM idempotency_results
            WHERE tenant_id = ? AND operation = ? AND idem_key = ?
            """,
            (tenant_id, OPERATION, idem_key),
        ).fetchone()

        if saved is not None:
            if saved["request_hash"] != request_hash:
                raise KeyConflict("Khóa đã dùng với dữ liệu khác")
            result = SavedResponse(
                status_code=saved["status_code"],
                body_json=saved["response_json"],
                location=saved["location"],
                replayed=True,
            )
        else:
            order_id = str(uuid4())
            created_at = datetime.now(timezone.utc).isoformat()
            location = f"/orders/{order_id}"
            body_json = json.dumps(
                {
                    "id": order_id,
                    "sku": data["sku"],
                    "quantity": data["quantity"],
                    "state": "draft",
                    "created_at": created_at,
                },
                separators=(",", ":"),
                ensure_ascii=False,
            )
            conn.execute(
                """
                INSERT INTO orders
                    (order_id, tenant_id, sku, quantity, state, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    order_id, tenant_id, data["sku"],
                    data["quantity"], "draft", created_at,
                ),
            )
            conn.execute(
                """
                INSERT INTO idempotency_results
                    (tenant_id, operation, idem_key, request_hash,
                     status_code, response_json, location, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    tenant_id, OPERATION, idem_key, request_hash,
                    201, body_json, location, created_at,
                ),
            )
            result = SavedResponse(201, body_json, location, False)

        conn.commit()
        return result

    except sqlite3.OperationalError as exc:
        conn.rollback()
        # sqlite_errorcode có trên lỗi SQLite của Python 3.11+.
        code = getattr(exc, "sqlite_errorcode", 0)
        primary_code = code & 0xFF
        if primary_code in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
            raise RetryableBusy("CSDL đang bận, thử lại cùng khóa") from exc
        raise
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
```

Ràng buộc khóa chính đảm bảo không thể lưu hai kết quả cho cùng phạm vi. Trong ví dụ này, `BEGIN IMMEDIATE` còn ngăn hai giao dịch ghi đồng thời cùng đi vào nhánh tạo mới. Kết nối chỉ trả kết quả sau commit, và luôn được đóng, kể cả khi gặp xung đột dữ liệu.

Không trả `201` trước khi commit. Cũng không bắt mọi lỗi cơ sở dữ liệu rồi đổi thành “đã xử lý thành công”. Lỗi đĩa, schema hoặc lập trình phải được ghi nhận như lỗi thực sự, không giả dạng một lần phát lại.

### Chạy đầu-cuối và kiểm tra đầu ra

Ghép ba khối Python của các tiểu mục **Schema và kiểu kết quả**, **Kiểm tra và tạo dấu vân tay**, **Thực thi và phát lại kết quả** vào một file `idempotent_orders.py` theo thứ tự, rồi nối khối dưới đây. Chạy `python idempotent_orders.py`; không chép khối adapter HTTP vào chương trình độc lập này.

```python
if __name__ == "__main__":
    from pathlib import Path
    from tempfile import TemporaryDirectory

    with TemporaryDirectory() as directory:
        path = str(Path(directory) / "orders.sqlite3")
        init_db(path)
        payload = {"sku": "BOOK-PY-01", "quantity": 2}
        first = create_order(path, "tenant-a", payload, "example-key-1")

        # Mô phỏng response đầu bị mất: client không dùng nó, chỉ gửi lại.
        replay = create_order(path, "tenant-a", payload, "example-key-1")
        assert first.status_code == replay.status_code == 201
        assert not first.replayed and replay.replayed
        assert first.body_json == replay.body_json
        assert first.location == replay.location
        print("Cùng kết quả và Location: OK")

        try:
            create_order(
                path, "tenant-a",
                {"sku": "BOOK-PY-01", "quantity": 3}, "example-key-1",
            )
        except KeyConflict:
            print("Đổi dữ liệu dưới cùng khóa: bị từ chối")
        else:
            raise AssertionError("Thiếu kiểm tra xung đột khóa")

        with closing(sqlite3.connect(path)) as conn:
            orders = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
            results = conn.execute(
                "SELECT COUNT(*) FROM idempotency_results"
            ).fetchone()[0]
        assert orders == results == 1
        print(f"Số đơn: {orders}; số kết quả: {results}")
```

Đầu ra mong đợi, không phụ thuộc UUID hoặc thời điểm tạo:

```text
Cùng kết quả và Location: OK
Đổi dữ liệu dưới cùng khóa: bị từ chối
Số đơn: 1; số kết quả: 1
```

Ba điểm thiết kế cần đối chiếu khi đọc kết quả: **(1)** phạm vi `(tenant_id, operation, idem_key)` không gộp nhầm các tenant hoặc thao tác; **(2)** chuẩn hóa trước khi băm cho phép body đổi thứ tự thuộc tính nhưng vẫn phát hiện thay đổi số lượng; **(3)** lưu response cùng đơn trong giao dịch giúp phục hồi kết quả sau mất response mà không gọi lại nhánh tạo đơn. Nhánh `KeyConflict` là ngoại lệ có chủ đích: rollback không được xóa đơn đã commit trước đó và không được tạo thêm đơn.

### Nối với tầng HTTP

Một adapter Flask, Django hoặc FastAPI cần thực hiện theo thứ tự:

1. Xác thực, xác định tenant và kiểm tra quyền.
2. Parse JSON theo schema, lấy `Idempotency-Key`, áp dụng giới hạn đầu vào.
3. Gọi `create_order` với tenant đã xác thực.
4. Trả `body_json` nguyên dạng JSON, không bọc thêm một lần mã hóa JSON nữa.
5. Giữ `status_code` và `Location` đã lưu; đặt `Content-Type: application/json`.
6. Gắn thông tin quan sát như cờ phát lại nếu hợp đồng API có quy định.

Ví dụ, với adapter có API kiểu `Response`, ý tưởng trả kết quả là:

```python
# Mã minh họa adapter, không phải toàn bộ endpoint.
return Response(
    content=result.body_json,
    status_code=result.status_code,
    media_type="application/json",
    headers={"Location": result.location},
)
```

Không dùng cách trả một chuỗi JSON như dữ liệu để framework lại mã hóa thành chuỗi JSON có dấu ngoặc kép bao ngoài.

Với endpoint ASGI khai báo `async def`, các thao tác SQLite đồng bộ trong ví dụ có thể chặn event loop. Đặt phần đồng bộ trong cơ chế worker thread phù hợp của framework hoặc dùng lớp truy cập dữ liệu bất đồng bộ. Việc chọn đồng bộ hay bất đồng bộ không thay đổi yêu cầu về giao dịch và tính duy nhất.

Ánh xạ lỗi trong hợp đồng ví dụ:

| Tình huống | Phản hồi gợi ý |
|---|---|
| Thiếu hoặc sai định dạng khóa | `400 Bad Request` với mã lỗi ổn định. |
| Dữ liệu body không hợp lệ | `422 Unprocessable Content`, không tạo đơn. |
| `KeyConflict` | `409 Conflict`, mã `idempotency_key_reused`. |
| `RetryableBusy` | `503 Service Unavailable`, có thể kèm `Retry-After: 1`. |
| Lỗi nội bộ khác | Phản hồi lỗi theo chính sách chung; không lộ SQL hoặc stack trace. |

Các mã trên là lựa chọn của hợp đồng này, không phải khẳng định mọi API phải dùng như vậy. Phân biệt lỗi thiếu khóa và lỗi body ở tầng HTTP trước khi gọi hàm, hoặc dùng các lớp lỗi kiểm tra đầu vào riêng khi hoàn thiện ứng dụng.

## 6. Lưu kết quả nào và lưu trong bao lâu?

Chỉ lưu một cờ `processed=true` thường chưa đủ. Khi response ban đầu bị mất, client cần biết tài nguyên nào đã được tạo và kết quả của thao tác là gì.

Một bản ghi có thể chứa:

- Phạm vi và khóa lũy đẳng.
- Dấu vân tay yêu cầu, phiên bản quy tắc chuẩn hóa nếu cần.
- Trạng thái xử lý và định danh thao tác hoặc tài nguyên.
- Mã HTTP, body, các header an toàn cần phát lại như `Location`.
- Thời điểm tạo, hoàn tất và hết hạn theo chính sách.

Không phát lại mù quáng tất cả header. Cookie, thông tin xác thực, trace ID và những header gắn với một kết nối hoặc một lần gửi có thể không phù hợp để lưu cùng kết quả. Hạn chế dữ liệu nhạy cảm trong body đã lưu, bảo vệ bản ghi như dữ liệu nghiệp vụ và kiểm soát quyền đọc.

Kết quả đã lưu là ảnh chụp của **thao tác ban đầu**, không nhất thiết là trạng thái hiện tại của tài nguyên. Đơn hàng có thể đã chuyển từ `draft` sang `confirmed` sau đó; phát lại kết quả tạo đơn vẫn có thể trả ảnh chụp `draft` theo hợp đồng. Client dùng `GET /orders/{id}` để đọc trạng thái hiện tại. Không tái thực thi nghiệp vụ chỉ để tái tạo một phản hồi trông mới hơn.

### Chính sách với lỗi

Phải phân biệt lỗi xảy ra trước khi thực thi và kết quả đã được quyết định:

- Lỗi xác thực, quyền truy cập hoặc schema thường không cần trở thành kết quả lũy đẳng đã chốt.
- Một từ chối nghiệp vụ cuối cùng có thể được lưu nếu hợp đồng muốn các lần gửi lại nhận cùng quyết định.
- Lỗi tạm thời trước khi commit thường cho phép thử lại cùng khóa.
- Nếu nghiệp vụ đã commit và phản hồi bị mất hoặc adapter gặp lỗi, bản ghi đã lưu phải giúp lần gửi lại tìm lại kết quả thành công.
- Với hiệu ứng ngoài cơ sở dữ liệu chưa rõ kết quả, không coi mọi `500` là bằng chứng có thể thực thi lại an toàn.

Ví dụ Python chỉ lưu nhánh thành công. Việc body không hợp lệ bị từ chối trước khi tra khóa là hành vi có chủ đích của ví dụ; hợp đồng cần nêu rõ thứ tự kiểm tra. Nếu muốn lưu các kết quả lỗi cuối cùng, phải thiết kế thêm trạng thái và giao dịch tương ứng, không chỉ thêm một `except` ghi cache mọi lỗi.

### Hết hạn là ranh giới bảo đảm

Thời hạn lưu phải bao phủ khoảng mà client, proxy, hàng đợi hoặc quy trình phục hồi có thể gửi lại. Chọn thời hạn dựa trên hành vi thực tế và yêu cầu nghiệp vụ, không chỉ để giảm kích thước bảng.

Sau khi bản ghi bị xóa, cùng khóa có thể trông như một thao tác mới. Vì vậy:

- Công bố thời hạn bảo vệ và hướng xử lý khi client mất kết quả quá lâu.
- Không xóa bản đang xử lý chỉ vì vượt một TTL đơn giản.
- Với nghiệp vụ cần chống trùng dài hạn, dùng thêm định danh nghiệp vụ có ràng buộc duy nhất.
- Khi không còn biết kết quả và cửa sổ bảo vệ đã hết, ưu tiên đối soát hoặc tra cứu theo định danh nghiệp vụ trước khi tạo yêu cầu mới.

TTL của khóa Redis và giao dịch SQL là hai ranh giới khác nhau. Việc khóa Redis hết hạn trong khi worker vẫn đang làm có thể cho worker khác vào. Một distributed lock riêng lẻ không tự làm cho ghi dữ liệu và lưu kết quả trở thành nguyên tử.

## 7. Retry ở client: cùng khóa, có giới hạn, có khoảng nghỉ

Idempotency giúp việc thử lại an toàn hơn nhưng không có nghĩa client nên thử liên tục.

Một chính sách retry cần trả lời:

1. Thao tác này có được gửi lại không?
2. Lỗi cụ thể nào cho phép thử lại?
3. Tổng ngân sách thời gian và số lần thử là bao nhiêu?
4. Có cần giữ nguyên khóa, body và các tham số ngữ nghĩa không?
5. Khi hết ngân sách, làm sao tra cứu hoặc hòa giải kết quả chưa rõ?

Các trường hợp như timeout, ngắt kết nối, `429` hoặc một số `5xx` có thể phù hợp để thử lại, nhưng phải theo hợp đồng endpoint. Timeout chỉ nói rằng client chưa nhận kết quả trong thời gian chờ; nó không chứng minh máy chủ chưa ghi dữ liệu.

Không retry mù quáng lỗi schema hay lỗi dùng lại khóa với body khác. Với `409`, đọc mã lỗi cụ thể: `idempotency_key_reused` không giống “một thao tác cùng khóa đang chạy”. Một phản hồi `202` cũng không phải lệnh tạo thêm thao tác; thường cần thăm dò tài nguyên trạng thái được chỉ định.

### Exponential backoff và jitter

Có thể tăng khoảng chờ theo số lần thử thất bại và thêm ngẫu nhiên để nhiều client không đồng loạt quay lại:

```text
attempt là số lần thất bại, bắt đầu từ 0 và tăng 1 sau mỗi lần
max_delay = min(cap, base × 2^attempt)
delay = random_uniform(0, max_delay)
```

Ví dụ `base=0,5 giây`, `cap=8 giây`; đây chỉ là tham số minh họa, không phải cấu hình mặc định phù hợp mọi hệ thống. Tính cả thời gian gửi request, chờ kết nối và chờ retry vào deadline tổng.

Nếu server trả `Retry-After`, tôn trọng chỉ dẫn theo hợp đồng; không gửi sớm hơn thời điểm được yêu cầu. Nếu thời gian chờ vượt ngân sách còn lại, dừng vòng thử và chuyển sang trạng thái cần kiểm tra kết quả. Có thể kết hợp khoảng chờ do server yêu cầu với backoff bằng cách chọn khoảng chờ không ngắn hơn cả hai.

Tránh retry ở quá nhiều tầng. Nếu ứng dụng thử ba lần, SDK thử ba lần cho mỗi lần đó và gateway cũng thử ba lần, một ý định có thể sinh ra rất nhiều request. Chỉ định tầng chịu trách nhiệm chính, truyền deadline và theo dõi số lần thử.

Client nên hiển thị “đang xác nhận kết quả” khi kết quả còn chưa rõ, thay vì báo chắc chắn thất bại rồi mời người dùng bấm tạo một thao tác mới. Vô hiệu hóa nút sau khi bấm giúp trải nghiệm tốt hơn nhưng không thay thế cơ chế phía máy chủ.

## 8. Khi có hàng đợi hoặc dịch vụ bên ngoài

Giao dịch SQL chỉ bảo vệ dữ liệu cùng tham gia giao dịch đó. Không thể suy rộng bảo đảm của ví dụ thành “email, thanh toán và webhook đều chỉ xảy ra một lần”.

### Gửi tác vụ sau commit

Mẫu dưới đây có khoảng trống lỗi:

```text
commit đơn hàng
process chết
chưa kịp đưa sự kiện vào hàng đợi
```

Đưa sự kiện vào hàng đợi trước commit lại có nguy cơ consumer nhận sự kiện cho một đơn hàng cuối cùng bị rollback.

Một hướng giải quyết là **transactional outbox**:

1. Trong cùng giao dịch, ghi đơn hàng, kết quả lũy đẳng và bản ghi outbox.
2. Worker đọc outbox và xuất bản sự kiện.
3. Worker đánh dấu đã xuất bản sau khi có xác nhận phù hợp.
4. Consumer xử lý sự kiện có khả năng bị giao lại.

Outbox khép khoảng trống giữa ghi nghiệp vụ và tạo ý định gửi sự kiện. Nó không tự bảo đảm sự kiện chỉ được xuất bản một lần: worker có thể gửi thành công rồi chết trước khi ghi trạng thái đã gửi.

### Chống lặp ở consumer

Consumer có thể dùng một bảng inbox hoặc bảng sự kiện đã xử lý với ràng buộc duy nhất:

```text
(consumer_name, event_id)
```

Trong cùng giao dịch phía consumer, ghi dấu đã xử lý và cập nhật dữ liệu của consumer. Nếu chỉ ghi `event_id` trước rồi thay đổi nghiệp vụ ngoài giao dịch, một lần crash có thể khiến công việc bị bỏ qua vĩnh viễn. Nếu ghi dấu sau nhưng không nguyên tử, công việc có thể lặp.

`event_id` phải đại diện cho sự kiện nghiệp vụ ổn định. ID của mỗi lần giao thông điệp có thể đổi khi gửi lại và không thích hợp nếu mục tiêu là nhận ra cùng sự kiện.

### Gọi dịch vụ thanh toán hoặc API bên ngoài

Không giữ một giao dịch cơ sở dữ liệu dài chỉ để chờ một cuộc gọi mạng rồi kỳ vọng mọi thứ sẽ nguyên tử. Máy chủ bên ngoài không tự rollback khi giao dịch nội bộ rollback.

Nếu bên ngoài hỗ trợ khóa lũy đẳng, lưu bền vững khóa downstream cho thao tác và dùng lại đúng khóa khi retry. Phạm vi, thời hạn lưu và cách phát lại kết quả của nhà cung cấp vẫn cần được hiểu riêng. Nếu cuộc gọi timeout, cần tra cứu hoặc đối soát kết quả trước khi quyết định tạo một thao tác mới.

Nếu dịch vụ ngoài không hỗ trợ chống lặp hay tra cứu theo định danh ổn định, không thể hứa cùng mức bảo đảm chỉ bằng một khóa phía ứng dụng. Cần quy trình hòa giải, khả năng bù trừ nếu nghiệp vụ cho phép, và trạng thái thể hiện sự chưa chắc chắn.

Vì vậy, câu “exactly once” phải luôn gắn với phạm vi cụ thể. Có thể bảo đảm một lần thay đổi dữ liệu trong một giao dịch cho một khóa, trong khi vẫn nhận request hoặc sự kiện nhiều lần ở lớp truyền tải.

## 9. Khóa lũy đẳng không thay thế mọi kiểm soát đồng thời

Giả sử hai thiết bị cùng đọc đơn ở phiên bản 7:

- Thiết bị A đổi địa chỉ giao hàng.
- Thiết bị B đổi địa chỉ khác, với một khóa lũy đẳng khác.

Cả hai ý định đều hợp lệ và khác nhau. Idempotency không quyết định bản cập nhật nào được phép ghi đè bản nào. Có thể cần optimistic concurrency với số phiên bản hoặc điều kiện `If-Match`/ETag để phát hiện cập nhật trên trạng thái cũ.

Tương tự, cần ràng buộc nghiệp vụ riêng cho các quy tắc như “mỗi mã giao dịch đối tác chỉ có một bản ghi” hoặc “mỗi tài khoản chỉ có một đăng ký đang hoạt động”. Người dùng có thể gửi cùng ý định với hai khóa khác nhau, và cơ chế lũy đẳng theo khóa không nhận ra điều đó.

Có thể xem các lớp bảo vệ như sau:

| Lớp | Câu hỏi nó trả lời |
|---|---|
| Xác thực và phân quyền | Ai được làm việc này trên tài nguyên nào? |
| Kiểm tra schema/nghiệp vụ | Dữ liệu và thao tác có hợp lệ không? |
| Idempotency | Đây có phải lần gửi lại của cùng một ý định đã nhận không? |
| Ràng buộc duy nhất nghiệp vụ | Hai ý định khác nhau có vi phạm quy tắc chống trùng không? |
| Kiểm soát phiên bản | Yêu cầu có đang cập nhật trên một trạng thái đã cũ không? |
| Giao dịch | Những thay đổi cần đi cùng nhau có cùng commit hoặc rollback không? |

Các lớp này bổ sung cho nhau, không phải lựa chọn loại trừ nhau.

## 10. Kiểm thử theo các điểm lỗi, không chỉ gọi hai lần liên tiếp

Một bài kiểm thử gọi endpoint hai lần tuần tự là cần thiết nhưng chưa đủ. Nên kiểm thử ít nhất các nhóm sau trên cơ sở dữ liệu thật được dùng trong môi trường kiểm thử:

| Ca kiểm thử | Kỳ vọng |
|---|---|
| Cùng tenant, cùng khóa, cùng body | Một đơn, cùng ID, cùng kết quả đã lưu. |
| Cùng khóa, body JSON đổi thứ tự thuộc tính | Phát lại nếu dữ liệu sau chuẩn hóa giống nhau. |
| Cùng khóa, quantity thay đổi | Xung đột, không có đơn thứ hai. |
| Khác khóa, cùng body | Hai đơn, trừ khi có quy tắc nghiệp vụ riêng. |
| Cùng khóa nhưng khác tenant | Hai phạm vi độc lập, không lộ dữ liệu chéo. |
| Hai request đồng thời cùng khóa | Một thay đổi đã commit; request còn lại phát lại hoặc nhận lỗi tạm thời theo hợp đồng. |
| Mất response sau commit | Gửi lại cùng khóa tìm thấy kết quả cũ. |
| Lỗi trước commit | Không có đơn hoặc kết quả nửa chừng. |
| Hết hạn bản ghi | Hành vi khớp chính sách đã công bố, không hứa chống lặp vô thời hạn. |
| Thu hồi quyền trước lần gửi lại | Không phát lại dữ liệu cho chủ thể không còn quyền. |
| Khởi động lại process | Kết quả vẫn được nhận diện nếu còn trong thời hạn bảo vệ. |

Ví dụ sử dụng phần lõi đã viết ở trên trong một cơ sở dữ liệu tạm:

```python
from pathlib import Path
from tempfile import TemporaryDirectory


with TemporaryDirectory() as directory:
    db_path = str(Path(directory) / "example.sqlite3")
    init_db(db_path)
    body = {"sku": "BOOK-PY-01", "quantity": 2}

    first = create_order(db_path, "tenant-a", body, "example-key-1")
    again = create_order(db_path, "tenant-a", body, "example-key-1")

    assert first.status_code == 201
    assert first.replayed is False
    assert again.replayed is True
    assert first.body_json == again.body_json
    assert first.location == again.location

    try:
        create_order(
            db_path,
            "tenant-a",
            {"sku": "BOOK-PY-01", "quantity": 3},
            "example-key-1",
        )
    except KeyConflict:
        pass
    else:
        raise AssertionError("Phải từ chối khóa dùng với dữ liệu khác")

    with closing(sqlite3.connect(db_path)) as conn:
        count = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    assert count == 1
```

Đây là kiểm thử tuần tự tối thiểu. Với kiểm thử đồng thời, dùng các kết nối độc lập cùng trỏ đến một file cơ sở dữ liệu và điều phối để các lời gọi cạnh tranh thật sự. Đừng dùng nhiều kết nối `:memory:` độc lập rồi kết luận rằng đã kiểm tra tính đồng thời trên cùng dữ liệu. Nếu một lời gọi nhận `RetryableBusy`, kiểm tra cả việc gửi lại cùng khóa sau đó trả về đúng đơn đã tạo.

Để kiểm tra mất response, có thể chủ động bỏ kết quả trả về sau khi hàm đã commit rồi gọi lại. Để kiểm tra rollback, tiêm lỗi tại ranh giới sau khi thêm đơn nhưng trước khi lưu kết quả và xác nhận cả hai bảng đều không còn thay đổi đã commit. Bài kiểm thử lỗi phải chứng minh trạng thái dữ liệu, không chỉ kiểm tra mã HTTP.

## 11. Quan sát và đưa vào vận hành

Nên có số đo phân biệt các kết quả:

- Yêu cầu với khóa mới.
- Yêu cầu được phát lại.
- Khóa dùng lại với dấu vân tay khác.
- Thời gian chờ khóa hoặc giao dịch, số lần nhận lỗi bận.
- Tác vụ ở trạng thái chưa rõ quá lâu.
- Dung lượng và độ trễ dọn bản ghi hết hạn.
- Lỗi gửi outbox và sự kiện bị consumer nhận lại.

Không dùng khóa lũy đẳng làm nhãn metric vì số lượng giá trị có thể rất lớn. Log có cấu trúc có thể ghi dấu nhận diện khóa được băm hoặc rút gọn, tenant theo chính sách dữ liệu, operation, trạng thái và độ trễ. Dùng request ID khác nhau để lần theo từng lần thử, đồng thời giữ một định danh thao tác ổn định để gom các lần thử của cùng ý định.

Khi phát hành phiên bản mới, giữ khả năng đọc các kết quả còn trong thời hạn bảo vệ. Đổi thuật toán chuẩn hóa hoặc cách xác định phạm vi khóa có thể khiến một lần gửi lại bị hiểu nhầm là dữ liệu khác hoặc thao tác mới. Cần phiên bản hóa quy tắc và kế hoạch chuyển tiếp, không xóa bảng lũy đẳng như một thao tác “dọn cache” thông thường.

Điểm cốt lõi là: **retry là một đặc tính bình thường của hệ thống phân tán; thực thi nghiệp vụ lặp lại ngoài ý muốn thì không nên là hệ quả mặc định của retry**. Một thiết kế vững cần khóa ổn định ở client, phạm vi và dấu vân tay rõ ràng ở API, ràng buộc/giao dịch ở cơ sở dữ liệu, cùng cơ chế chống lặp và đối soát tại mọi ranh giới hiệu ứng phụ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
|---|---|---|
| Sinh UUID mới sau mỗi timeout. | Client biến một lần thử lại thành ý định mới; đơn trước có thể đã commit nên phát sinh đơn thứ hai. | Lưu khóa cùng ảnh chụp payload khi bắt đầu thao tác, dùng lại cặp đó đến khi xác định được kết quả. |
| Băm nguyên byte body JSON. | Chỉ đổi khoảng trắng hoặc thứ tự thuộc tính cũng gây xung đột giả. | Kiểm tra schema, chuẩn hóa theo hợp đồng, rồi băm JSON có biểu diễn xác định; không tự đổi thứ tự mảng có ý nghĩa. |
| Dùng dictionary hoặc khóa thread để chặn trùng. | Mỗi process có bộ nhớ riêng, khởi động lại còn mất dấu; nhiều worker vẫn tạo trùng. | Dùng kho bền vững dùng chung, khóa/ràng buộc duy nhất theo phạm vi và kiểm thử bằng các kết nối độc lập. |
| Commit đơn rồi mới lưu `processed=true` vào cache. | Crash giữa hai lần ghi để lại đơn nhưng không còn dấu nhận diện, đồng thời không đủ dữ liệu phát lại response. | Ghi đơn và mã/body/Location của kết quả trong cùng giao dịch; chỉ trả thành công sau commit. |
| Tra khóa toàn cục hoặc phát lại trước khi kiểm tra quyền. | Có thể lộ kết quả tenant khác hoặc dữ liệu mà chủ thể đã bị thu hồi quyền. | Tra theo phạm vi lấy từ danh tính đã xác thực và kiểm tra quyền hiện tại ở mọi lần gửi lại. |
| Retry mọi `409`, hoặc xóa bản `PROCESSING` ngay khi hết TTL. | Xung đột payload không tự hết; hết TTL cũng không chứng minh worker cũ chưa gây hiệu ứng. | Tách mã lỗi tạm thời và lỗi dùng sai khóa; dùng lease, cơ chế chặn worker cũ và đối soát trạng thái trước phục hồi tác vụ dài. |
| Xem outbox là bảo đảm gửi email/thanh toán đúng một lần. | Relay có thể gửi thành công rồi chết trước khi đánh dấu; consumer nhận cùng sự kiện nhiều lần. | Giữ `event_id` ổn định, xử lý inbox và thay đổi consumer trong cùng giao dịch; với API ngoài dùng khóa downstream hoặc quy trình đối soát. |

## Bài thực hành

1. **Nhận diện bản gửi lại.** CSDL đã có kết quả cho `tenant-a`, thao tác `POST /orders:v1`, khóa `K1`, body `{"sku":"BOOK-PY-01","quantity":2}`. Xét bốn yêu cầu **độc lập** so với trạng thái đó: (a) cùng phạm vi/khóa, body `{"quantity":2,"sku":"BOOK-PY-01"}`; (b) cùng phạm vi/khóa, body `{"sku":" BOOK-PY-01 ","quantity":2}`; (c) cùng phạm vi/khóa nhưng `quantity=3`; (d) cùng tenant/thao tác/body gốc nhưng khóa `K2`. Lập bảng: phát lại/từ chối/tạo mới, mã HTTP theo hợp đồng và số đơn tăng thêm.
2. **Chặn đầu vào biên.** Với mỗi ca độc lập trên CSDL rỗng, gọi lõi bằng tenant và khóa hợp lệ. Năm body lần lượt có `sku="BOOK-PY-01"` và `quantity` bằng `true`, `"2"`, `1001`, `1`, hoặc thiếu hẳn trường `quantity` (dùng giá trị JSON trước khi parse). Lập bảng kết quả kiểm tra, số bản ghi ở hai bảng và mã HTTP mà adapter nên trả. Giải thích vì sao kiểm tra `isinstance(quantity, int)` là chưa đủ.
3. **Lập lịch retry trong ngân sách.** Hợp đồng cho retry lỗi `503`; tại thời điểm ra quyết định còn `4` giây đến deadline, `Retry-After` yêu cầu chờ `3` giây và backoff có jitter vừa tính ra `2` giây. Giả sử lần gọi tiếp theo hoàn tất trong tối đa `0,5` giây, các chi phí khác bằng `0`. Xác định khoảng chờ, có thử tiếp được không và phải giữ dữ liệu gì. Làm lại với ca độc lập chỉ còn `2` giây; nêu trạng thái client khi không thể thử tiếp.
4. **Thiết kế chống lặp qua hàng đợi.** Lệnh `cmd-071` của `tenant-a` tạo một đơn và sự kiện `evt-071`; consumer `inventory-projection` chỉ cập nhật số lượng trong CSDL riêng của nó, không gọi dịch vụ ngoài. Relay đã publish `evt-071` rồi chết trước khi đánh dấu outbox; lần chạy sau publish lại đúng ID đó. Consumer lần đầu đã cập nhật projection nhưng chết trước commit. Viết các nhóm ghi nguyên tử ở producer/consumer và ba tiêu chí nghiệm thu cho: rollback trước commit consumer, giao lại sau commit consumer và retry lệnh tạo đơn sau mất response. Không giả định broker chỉ giao một lần.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** (a) Phát lại `201`, tăng `0` đơn vì thứ tự khóa JSON không ảnh hưởng dấu vân tay đã chuẩn hóa. (b) Phát lại `201`, tăng `0` vì hợp đồng cho phép `strip()` ở `sku`. (c) Từ chối `409`, tăng `0` vì số lượng khác là ý nghĩa khác dưới cùng khóa. (d) Tạo mới `201`, tăng `1` vì `K2` là ý định khác và ví dụ chưa có ràng buộc nghiệp vụ chống trùng giữa các khóa.
2. **Bài 2:** `true`, `"2"`, `1001` và thiếu trường đều bị từ chối trước giao dịch: adapter trả `422`, hai bảng đều có `0` bản ghi. Chỉ số nguyên `1` hợp lệ, trả `201` và có `1` đơn cùng `1` kết quả. Sau khi parse JSON, `true` thành `True`, vốn là đối tượng của lớp con `int`; vì vậy cần `type(quantity) is int` cùng giới hạn giá trị, không tự ép chuỗi thành số khi hợp đồng không cho phép.
3. **Bài 3:** Chờ `max(3, 2) = 3` giây, không cộng thành `5` giây. Tổng thời gian dự kiến tối đa `3 + 0,5 = 3,5` giây nhỏ hơn ngân sách `4` giây nên có thể thử, vẫn giữ cùng khóa, payload gốc và deadline. Với ngân sách `2` giây, riêng `Retry-After` đã vượt giới hạn nên dừng retry; hiển thị đang cần xác nhận kết quả và cho tra cứu/đối soát, không báo chắc chắn chưa tạo đơn. Lập luận dựa trên giả định thời gian đề cho; khi vận hành phải chừa biên cho chi phí mạng và lập lịch.
4. **Bài 4:** Producer commit cùng lúc đơn, kết quả lũy đẳng của `cmd-071` và outbox `evt-071`. Consumer dùng khóa duy nhất `(inventory-projection, evt-071)` trong inbox; kiểm tra/ghi dấu nhận sự kiện và cập nhật projection phải trong cùng giao dịch. Nghiệm thu: (a) crash trước commit làm cả inbox lẫn projection rollback, lần giao lại thực hiện một cập nhật đã commit; (b) giao lại sau commit không đổi projection vì inbox đã tồn tại; (c) retry lệnh trả cùng đơn/kết quả và không thêm outbox thứ hai. Relay có thể publish hai lần, nhưng consumer chỉ có một thay đổi đã commit; đó là phạm vi bảo đảm, không phải bảo đảm truyền tải đúng một lần.

</details>

## Câu hỏi tự kiểm tra

1. Hai lần `DELETE` lần lượt trả `204` và `404` có nhất thiết vi phạm tính lũy đẳng không? Vì sao?
2. Tại sao vẫn cần phạm vi tenant và xác thực lại khi khóa là UUID khó đoán?
3. Vì sao transactional outbox không tự bảo đảm consumer chỉ nhận sự kiện một lần?

Với câu 4–6, xét chung tình huống: client tạo đơn với khóa K; máy chủ commit thành công, client timeout. Sau đó client đổi `quantity` trong bộ nhớ rồi tự động gửi lại với K.

4. Máy chủ nên tạo thêm đơn, trả đơn cũ hay báo xung đột theo hợp đồng của bài?
5. Client cần giữ dữ liệu gì từ lúc bắt đầu thao tác để không rơi vào tình huống đó?
6. Nếu K đã hết hạn trước lần thử tiếp theo, vì sao đổi sang khóa mới ngay có thể nguy hiểm?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Câu 1:** Không nhất thiết. Tính lũy đẳng xét tác động dự kiến lên trạng thái tài nguyên: tài nguyên vẫn bị xóa sau cả hai lần. Nó không buộc mọi response giống hệt nhau.
2. **Câu 2:** Khóa là định danh thao tác, không phải bằng chứng quyền truy cập. Phạm vi ngăn gộp dữ liệu của các tenant; xác thực và kiểm tra quyền hiện tại ngăn chủ thể đã mất quyền đọc lại kết quả cũ, kể cả khi biết khóa.
3. **Câu 3:** Relay có thể publish thành công nhưng chưa kịp ghi trạng thái đã gửi. Nó phải gửi lại để tránh mất sự kiện; consumer cần inbox/giao dịch chống lặp vì outbox chỉ gắn ý định xuất bản với giao dịch producer.
4. **Câu 4:** Báo xung đột `409` với mã `idempotency_key_reused` vì dấu vân tay khác. Trả đơn cũ sẽ che giấu lỗi client, còn tạo đơn mới sẽ phá hợp đồng một ý định dưới một khóa.
5. **Câu 5:** Giữ khóa cùng ảnh chụp payload và các tham số ngữ nghĩa gốc, lưu bền nếu cần vượt qua khởi động lại. Không lấy payload đã bị giao diện thay đổi để retry ý định cũ; thao tác sửa của người dùng phải có luồng xác nhận riêng.
6. **Câu 6:** Hết hạn bản ghi chỉ làm mất khả năng nhận diện, không làm đơn đầu biến mất. Khóa mới có thể tạo đơn thứ hai; cần kiểm tra kết quả theo tài nguyên hoặc định danh nghiệp vụ rồi mới quyết định ý định mới.

</details>

## Checklist trước khi xuất bản

- [ ] Công bố endpoint/phương thức, định dạng khóa, phạm vi và chính sách khi thiếu khóa hoặc dùng khóa với payload khác.
- [ ] Client giữ khóa cùng payload gốc qua timeout và khởi động lại nếu luồng thao tác yêu cầu.
- [ ] Tầng HTTP xác thực, kiểm tra quyền hiện tại và lấy tenant tin cậy trước khi tra/phát lại kết quả.
- [ ] Dấu vân tay bao phủ mọi tham số ảnh hưởng nghiệp vụ; test đổi thứ tự JSON, mặc định và dữ liệu biên theo đúng hợp đồng.
- [ ] Ràng buộc duy nhất và giao dịch bảo vệ cả dữ liệu nghiệp vụ lẫn kết quả; không còn bước ghi cache sau commit làm cửa sổ chống lặp.
- [ ] Test request đồng thời, crash trước commit và mất response sau commit đều kiểm tra số bản ghi, không chỉ mã HTTP.
- [ ] Adapter phát lại đúng mã/body/Location, không mã hóa JSON hai lần hoặc lưu/phát lại cookie, token, trace ID cũ.
- [ ] Chính sách retry phân loại mã lỗi, giới hạn deadline/số lần và không gửi sớm hơn `Retry-After`.
- [ ] Nêu rõ thời hạn bảo vệ nếu có dọn bản ghi, cách đối soát sau hết hạn và kế hoạch đọc kết quả cũ khi nâng phiên bản.
- [ ] Nếu có hiệu ứng ngoài giao dịch, đã kiểm thử outbox/inbox hoặc khóa downstream, nhánh giao lại và nhánh chưa rõ kết quả; không quảng bá bảo đảm vượt phạm vi đã kiểm chứng.

## Tài liệu tham khảo

- [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): Tra mục 9.2.2 về phương thức lũy đẳng, mục 9.3 về ngữ nghĩa phương thức và mục 10.2.3 về `Retry-After`.
- [Python: sqlite3](https://docs.python.org/3/library/sqlite3.html): Tra quản lý kết nối/giao dịch, `isolation_level`, ngoại lệ và mã lỗi SQLite khi hiện thực phần lõi Python.
- [SQLite: Transaction](https://www.sqlite.org/lang_transaction.html): Tra khác biệt `DEFERRED`/`IMMEDIATE`/`EXCLUSIVE`, giới hạn giao dịch ghi và hành vi `SQLITE_BUSY` để hiểu phạm vi đồng thời của ví dụ.
