# Validate array size — xác thực kích thước mảng đầu vào

> **Chương:** Input validation  
> **Chủ đề:** Validate array size  
> **Phạm vi:** Application Security — Injection Prevention

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **kích thước mảng** là gì và vì sao một mảng lấy từ request, thông điệp, tệp hay dịch vụ bên ngoài phải được kiểm soát về số phần tử.
2. Xác định được **giới hạn tối thiểu/tối đa**, độ sâu lồng nhau, tổng số phần tử và kích thước dữ liệu theo byte trong từng hợp đồng API.
3. Thiết kế kiểm tra mảng ở đúng ranh giới dữ liệu, xử lý trường hợp mảng rỗng, mảng quá dài, sai kiểu, phần tử trùng và mảng lồng nhau.
4. Phân biệt **giới hạn số phần tử** với **phòng chống injection**: kiểm tra kích thước không thay thế truy vấn tham số hóa, output encoding hay phân quyền.
5. Viết ví dụ và ca kiểm thử bảo đảm đầu vào vượt ngân sách bị từ chối sớm, không kích hoạt xử lý hàng loạt hoặc diễn giải phần tử thành lệnh.

## 1. Validate array size là gì?

**Validate array size** là việc kiểm tra số lượng phần tử trong một cấu trúc danh sách/mảng trước khi sử dụng, theo các ràng buộc đã được ứng dụng hoặc giao thức xác định.

Ví dụ một API nhận danh sách ID hồ sơ:

```json
{
  "customerIds": [101, 102, 103]
}
```

Nếu nghiệp vụ chỉ cho phép tối đa **100 ID trong một yêu cầu**, ứng dụng cần kiểm tra:

```text
1 <= number_of_items(customerIds) <= 100
```

Giới hạn này định nghĩa một phần **hợp đồng dữ liệu**. Nó giúp hệ thống tránh xử lý tập dữ liệu quá lớn hoặc một trạng thái không phù hợp với nghiệp vụ. Giá trị cụ thể như 100 trong ví dụ là **giới hạn minh họa**; thực tế phải chọn dựa trên tải, hiệu năng, quyền hạn và nhu cầu người dùng.

Một mảng có đúng số phần tử **vẫn có thể chứa dữ liệu độc hại hoặc trái phép**. Chẳng hạn, `["alice", "' OR '1'='1"]` chỉ có hai phần tử nhưng vẫn yêu cầu ứng dụng bảo vệ SQL sink đúng cách. Vì vậy, đây là một kiểm soát của **input validation**, kết hợp với các kiểm soát bảo mật ứng dụng khác.

### Phân biệt ba đại lượng

| Đại lượng | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Array length / cardinality** | Số phần tử trực tiếp của một mảng | `[10, 20, 30]` có length = 3 |
| **Payload size** | Tổng dữ liệu truyền hoặc nhận, thường đo theo byte | Một mảng chỉ 1 phần tử nhưng chứa chuỗi hàng MB |
| **Nested complexity** | Số cấp lồng, tổng số node/phần tử hoặc độ phức tạp xử lý | `[[1, 2], [3, 4]]` có 2 phần tử cấp ngoài, 4 phần tử cấp trong |

Ba đại lượng này cần **ngân sách riêng**. Chỉ kiểm tra `len(items) <= 100` không giới hạn chiều dài từng chuỗi, tổng số phần tử trong mảng con, độ sâu cấu trúc hoặc chi phí mà mỗi phần tử gây ra.

## 2. Vì sao phải kiểm tra kích thước mảng?

### 2.1. Tránh cạn kiệt tài nguyên

Một request chứa hàng chục nghìn ID có thể khiến backend:

- Tạo truy vấn nhiều tham số hoặc điều kiện lọc lớn.
- Gọi dịch vụ ngoài một lần cho mỗi ID.
- Tạo hàng nghìn tác vụ nền hoặc bản ghi audit.
- Dành nhiều bộ nhớ cho việc parse, validate, serialize và lưu kết quả.
- Giữ kết nối, lock hoặc transaction lâu hơn dự kiến.

Kẻ tấn công có thể lặp lại những yêu cầu tốn tài nguyên này để gây **Denial of Service (DoS)**, dù mỗi phần tử đều có định dạng hợp lệ.

### 2.2. Giữ đúng ràng buộc nghiệp vụ

Ví dụ biểu mẫu chỉ cho chọn tối đa 10 người nhận, API upload tối đa 20 file, hoặc một batch chỉ được xác nhận 50 đơn hàng. Nếu server không giới hạn kích thước mảng, người gọi có thể vượt giới hạn UI thông qua request tự tạo.

### 2.3. Giảm bề mặt injection và lỗi logic

Một danh sách dài làm tăng số lần dữ liệu không tin cậy đi tới các sink như SQL, NoSQL, shell, HTML hoặc công cụ AI. Giới hạn số phần tử có thể **giảm chi phí và phạm vi ảnh hưởng**, nhưng không thay đổi cơ chế injection ở từng sink.

Một số lỗi thường xuất hiện khi code giả định mảng nhỏ: nối nhiều điều kiện SQL thành chuỗi, tạo shell command từ danh sách file, render một lượng lớn nội dung HTML, hoặc ghép toàn bộ tài liệu vào prompt mà không giới hạn token. Những chỗ này phải được xem xét riêng.

### 2.4. Bảo vệ tính công bằng của hệ thống

Nếu một người gọi có thể gửi batch 50.000 phần tử, họ có thể chiếm tài nguyên dùng chung, làm tăng độ trễ của các người dùng khác. Giới hạn kích thước mảng nên phối hợp với quota, rate limit, giới hạn song song và chính sách phân chia tài nguyên.

## 3. Ranh giới dữ liệu và nơi cần kiểm tra

Một mảng có thể xuất phát từ:

- JSON body: `{"ids": [1, 2, 3]}`.
- Query string: `?id=1&id=2&id=3`.
- Multipart form: nhiều file hoặc nhiều field cùng tên.
- GraphQL argument: `ids: [ID!]!`.
- Message queue hoặc sự kiện do bên thứ ba gửi.
- CSV/JSON tải lên, dữ liệu đồng bộ hoặc tệp cấu hình chứa danh sách.
- Kết quả từ cơ sở dữ liệu, dịch vụ bên ngoài hoặc công cụ truy xuất tài liệu.
- Danh sách liên kết/đoạn văn bản mà một hệ thống AI dùng để tạo batch hành động.

Ứng dụng cần xem xét **ai kiểm soát dữ liệu**. Một mảng đã được lưu trong database không mặc nhiên đáng tin nếu ban đầu nó được lấy từ request không kiểm tra hoặc do một tích hợp khác ghi vào.

```mermaid
flowchart TD
    A[Nguồn dữ liệu không tin cậy] --> B[Giới hạn body / bytes / định dạng]
    B --> C[Parser / deserializer]
    C --> D[Kiểm tra mảng: type, min/max, nesting, tổng số phần tử]
    D --> E[Kiểm tra từng phần tử và quyền truy cập]
    E --> F{Sink đích}
    F --> G[Parameterized SQL / Typed NoSQL]
    F --> H[API xử lý tệp / subprocess an toàn]
    F --> I[Template / HTML encoding]
    F --> J[AI tool / prompt theo ngân sách]
```

Đây là **phòng vệ nhiều lớp**. Giới hạn request body cần được áp dụng ở tầng nhận dữ liệu trước hoặc trong quá trình parse nếu có thể; kiểm tra số phần tử thường diễn ra khi cấu trúc đã được parse. Nếu parser tải toàn bộ payload vào bộ nhớ trước khi chạy code kiểm tra `length`, hệ thống **vẫn có thể tốn nhiều tài nguyên trước khi từ chối**.

## 4. Xác định chính sách min/max dựa trên mục đích

Trước khi viết code, trả lời các câu hỏi:

1. Trường này có **bắt buộc là mảng** không? `null`, object, chuỗi và số có được chấp nhận không?
2. Mảng rỗng có ý nghĩa nghiệp vụ gì? Có nghĩa “không chọn phần tử”, “không thực hiện thay đổi”, hay là request không hợp lệ?
3. Tối thiểu bao nhiêu phần tử? Có trường hợp hợp lệ chỉ nhận một mục?
4. Tối đa bao nhiêu phần tử mà backend có thể xử lý an toàn trong một batch?
5. Mỗi phần tử được phép có **kiểu, độ dài, cấu trúc và quyền truy cập** ra sao?
6. Có cần loại bỏ hoặc từ chối phần tử **trùng lặp** không?
7. Có mảng con không? Nếu có, cần giới hạn số phần tử mỗi cấp, **tổng** số node/phần tử và độ sâu?
8. Một request có thể gồm **nhiều mảng** không? Tổng ngân sách giữa các trường cần được tính như thế nào?

Ví dụ chính sách:

| Chức năng | Quy tắc minh họa | Lý do |
| --- | --- | --- |
| Xóa một nhóm ID đã chọn | 1–100 ID duy nhất, số nguyên dương | Không cho thao tác rỗng hoặc batch không kiểm soát |
| Bộ lọc nhiều trạng thái | 0–8 giá trị từ enum | Rỗng có nghĩa không lọc, chỉ chấp nhận trạng thái đã công bố |
| Tải ảnh | 1–10 tệp, mỗi tệp tối đa 5 MiB | Cần giới hạn cả **số file và dung lượng** |
| Gửi thông báo hàng loạt | 1–50 người nhận, tất cả được phân quyền | Giảm khả năng spam và chi phí gửi |
| Mô hình AI nhận đoạn tham khảo | Tối đa 20 đoạn, mỗi đoạn có giới hạn ký tự/token | Tránh vượt ngân sách context và số lượng công cụ |
| Danh sách cấu hình cho phép | 0–20 mục, mỗi mục có pattern chuẩn | Tránh cấu hình quá lớn hoặc nhập sai ngữ nghĩa |

**Không tự động đặt min = 1 cho mọi API.** Mảng rỗng có thể là lựa chọn hợp lệ nếu “không chọn gì” là một trạng thái hợp pháp. Tuy nhiên, nếu một tác vụ ảnh hưởng dữ liệu có tính chất hàng loạt thì request rỗng nên được xử lý rõ ràng, tránh fallback không an toàn.

## 5. Kiểm tra type trước khi kiểm tra length

Trong Python, JavaScript và nhiều ngôn ngữ khác, các kiểu không phải mảng cũng có thuộc tính độ dài. Kiểm tra `len(value) <= N` hoặc `value.length <= N` đơn lẻ có thể chấp nhận nhầm **chuỗi** hoặc cấu trúc khác.

### Ví dụ Python

```python
MAX_IDS = 100

def validate_ids(raw: object) -> list[int]:
    if not isinstance(raw, list):
        raise ValueError("ids phải là mảng JSON")

    if not (1 <= len(raw) <= MAX_IDS):
        raise ValueError("ids phải có từ 1 đến 100 phần tử")

    # type(x) is int từ chối cả bool; bool là subclass của int trong Python.
    if any(type(item) is not int or item <= 0 for item in raw):
        raise ValueError("Mỗi ID phải là số nguyên dương")

    if len(set(raw)) != len(raw):
        raise ValueError("ids không được chứa giá trị trùng")

    return raw
```

Ví dụ:

```python
validate_ids([10, 20, 30])        # Hợp lệ.
validate_ids([])                  # Từ chối: mảng rỗng.
validate_ids([10, 10])            # Từ chối: trùng ID.
validate_ids("10,20,30")          # Từ chối: sai kiểu.
validate_ids([True, 10])          # Từ chối: bool không phải ID.
validate_ids([1] * 101)           # Từ chối: vượt kích thước.
```

Lưu ý: hàm trên kiểm tra **danh sách đã được parse**. Giới hạn request body ở tầng web server/framework vẫn cần thiết; ngoài ra, sau khi kiểm tra ID vẫn phải xác thực **người gọi có quyền thao tác với từng đối tượng**.

### Ví dụ JavaScript / Node.js

```javascript
const MAX_IDS = 100;

function validateIds(value) {
  if (!Array.isArray(value)) {
    throw new Error("ids phải là một array");
  }

  if (value.length < 1 || value.length > MAX_IDS) {
    throw new Error("ids phải có từ 1 đến 100 phần tử");
  }

  const seen = new Set();
  for (const id of value) {
    if (!Number.isSafeInteger(id) || id <= 0) {
      throw new Error("ID phải là số nguyên dương an toàn");
    }
    if (seen.has(id)) {
      throw new Error("IDs không được trùng nhau");
    }
    seen.add(id);
  }

  return value;
}
```

`Number.isSafeInteger` tránh những giá trị `number` không có biểu diễn nguyên chính xác trong JavaScript. Hệ thống sử dụng ID dạng string/UUID cần schema phù hợp với kiểu ID thực tế, không ép tất cả ID về số.

## 6. Dùng schema validation ở ranh giới API

Viết validation thủ công giúp hiểu nguyên tắc; trong ứng dụng lớn, **schema validator** là cách giữ quy tắc nhất quán giữa nhiều endpoint.

### 6.1. Python: FastAPI + Pydantic v2

```python
from typing import Annotated

from fastapi import FastAPI
from pydantic import BaseModel, ConfigDict, Field, field_validator

app = FastAPI()

PositiveId = Annotated[int, Field(strict=True, ge=1)]

class BatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ids: Annotated[list[PositiveId], Field(min_length=1, max_length=100)]

    @field_validator("ids")
    @classmethod
    def require_unique_ids(cls, ids: list[int]) -> list[int]:
        if len(set(ids)) != len(ids):
            raise ValueError("ids không được trùng nhau")
        return ids

@app.post("/batches")
async def create_batch(payload: BatchRequest):
    # Phải kiểm tra quyền với từng ID ở tầng nghiệp vụ.
    return {"accepted": len(payload.ids)}
```

Trong Pydantic v2, `Field(min_length, max_length)` áp dụng giới hạn số phần tử cho list; `strict=True` ở từng phần tử giúp tránh nhận sai kiểu. Ví dụ dùng endpoint minh họa, không đại diện cho toàn bộ tầng phân quyền hoặc xử lý batch.

FastAPI/Pydantic sẽ báo lỗi validation trước khi gọi handler, nhưng phần **parse HTTP body** có thể đã sử dụng tài nguyên. Cần đặt giới hạn kích thước body thích hợp tại reverse proxy, ASGI server hoặc middleware được thiết kế phù hợp.

### 6.2. JavaScript: schema validator

Ví dụ cấu hình với thư viện Zod (cần cài phiên bản tương thích):

```javascript
import { z } from "zod";

const BatchSchema = z.object({
  ids: z.array(z.number().int().safe().positive()).min(1).max(100)
}).strict();

const parsed = BatchSchema.parse(request.body);
```

Nếu ứng dụng có thêm yêu cầu **ID duy nhất**, có thể dùng `superRefine` hoặc bước kiểm tra riêng. Schema validation phải nằm ở **phía server**; các ràng buộc trong giao diện người dùng chỉ tăng trải nghiệm, người gọi API vẫn có thể gửi request trực tiếp.

### 6.3. OpenAPI / JSON Schema

Với một trường `ids` là mảng số nguyên:

```yaml
type: object
required:
  - ids
additionalProperties: false
properties:
  ids:
    type: array
    minItems: 1
    maxItems: 100
    uniqueItems: true
    items:
      type: integer
      minimum: 1
```

Các keyword `minItems`, `maxItems` và `uniqueItems` biểu đạt **hợp đồng** của JSON Schema. Cần dùng validator hỗ trợ bản đặc tả tương ứng và bảo đảm validation thực sự chạy trên server. Trong hệ thống nhiều ngôn ngữ, cũng phải thống nhất cách diễn giải kiểu số, số nguyên lớn và quy tắc chuẩn hóa ID.

**Chú ý về xử lý trùng lặp:** `uniqueItems` so sánh giá trị JSON theo ngữ nghĩa của schema; việc chuẩn hóa chuỗi (ví dụ email không phân biệt chữ hoa/chữ thường) hoặc ID theo nghiệp vụ vẫn cần quy tắc riêng.

## 7. Mảng lồng nhau: chỉ maxItems ở cấp ngoài là chưa đủ

Xem request:

```json
{
  "groups": [
    {"members": [1, 2, 3]},
    {"members": [4, 5]}
  ]
}
```

Độ dài `groups` là 2. Nhưng nếu mỗi `members` có 100.000 phần tử, giới hạn `groups.length <= 10` vẫn không bảo vệ backend.

Cần xem xét ba mức:

1. **Giới hạn cấp ngoài:** số group tối đa.
2. **Giới hạn mỗi mảng con:** số member trong từng group.
3. **Giới hạn tổng:** tổng số member mà request có thể yêu cầu xử lý.

### Ví dụ xác thực budget tổng

```python
MAX_GROUPS = 10
MAX_MEMBERS_PER_GROUP = 50
MAX_TOTAL_MEMBERS = 200

def validate_groups(raw: object) -> list[dict]:
    if not isinstance(raw, list) or len(raw) > MAX_GROUPS:
        raise ValueError("groups phải là mảng tối đa 10 nhóm")

    total = 0
    for group in raw:
        if not isinstance(group, dict):
            raise ValueError("Mỗi group phải là object")

        members = group.get("members")
        if not isinstance(members, list):
            raise ValueError("members phải là mảng")

        if len(members) > MAX_MEMBERS_PER_GROUP:
            raise ValueError("Một group có quá nhiều members")

        total += len(members)
        if total > MAX_TOTAL_MEMBERS:
            raise ValueError("Tổng members vượt hạn mức")

        if any(type(member) is not int or member <= 0 for member in members):
            raise ValueError("Member ID không hợp lệ")

    return raw
```

Các giá trị trên là ví dụ. Nếu nghiệp vụ cần có ít nhất một group/member, bổ sung kiểm tra min tương ứng. Trong production, nên từ chối trường ngoài schema, kiểm tra quyền của từng group/member và xác định quy tắc về trùng lặp giữa các nhóm.

### Độ sâu nesting và biểu thức đệ quy

Mảng có thể lồng nhiều cấp như `[[[[...]]]]`. Parser JSON và hàm xử lý đệ quy có thể tiêu tốn stack/bộ nhớ khi nhận nesting sâu. Với dữ liệu cho phép lồng nhau:

- Chọn **độ sâu tối đa** và tổng số node tối đa.
- Dùng parser có hỗ trợ giới hạn nesting hoặc kiểm tra trước khi xử lý cấu trúc quá sâu.
- Tránh hàm đệ quy không có giới hạn; cân nhắc duyệt lặp nếu cấu trúc rất sâu là nhu cầu hợp lệ.
- Từ chối cấu trúc mơ hồ hoặc vượt hợp đồng; không mặc định flatten toàn bộ vì có thể đổi ngữ nghĩa dữ liệu.

## 8. Giới hạn byte trước parse: maxItems không thay thế max body size

Một mảng gồm **một** chuỗi dài hàng chục MB có thể vượt ngân sách bộ nhớ mặc dù `len(items) == 1`. Do đó nên có tối thiểu hai lớp:

```text
HTTP reverse proxy / server: giới hạn dung lượng body (bytes)
             ↓
Parser: giới hạn nesting hoặc payload nếu hỗ trợ
             ↓
Schema: số item, kiểu phần tử, độ dài chuỗi và cấu trúc
             ↓
Business logic: quota và công việc tối đa
```

Ví dụ Node.js + Express, parser JSON có tham số giới hạn body:

```javascript
import express from "express";

const app = express();

// Giới hạn body JSON tại middleware (giá trị minh họa).
app.use(express.json({ limit: "32kb" }));

app.post("/batches", (req, res) => {
  try {
    const ids = validateIds(req.body?.ids);
    // Kiểm tra quyền từng ID và thực hiện thao tác theo chính sách.
    res.json({ accepted: ids.length });
  } catch (err) {
    res.status(400).json({ error: "Dữ liệu batch không hợp lệ" });
  }
});
```

Trong Express, `express.json` có thể từ chối body vượt giới hạn trước khi gọi route. Việc xử lý lỗi middleware cần cấu hình rõ theo ứng dụng; phản hồi khi quá kích thước có thể là **HTTP 413 Payload Too Large**, trong khi vi phạm schema thường trả **HTTP 400/422**.

Đừng chỉ dựa vào header `Content-Length`: nó có thể không có hoặc không phản ánh mọi trường hợp truyền dữ liệu. Cần giới hạn trên **luồng dữ liệu thực nhận** trong thành phần server/proxy phù hợp. Với dữ liệu nén hoặc nhập từ tệp, cần xem cả kích thước sau giải nén và ngân sách parser để tránh nguồn gây tiêu thụ tài nguyên quá mức.

## 9. Tác động đến SQL injection và truy vấn theo danh sách

Một nhu cầu thường gặp là lấy nhiều bản ghi theo danh sách ID. Sai lầm là tạo chuỗi SQL bằng cách nối phần tử trực tiếp:

```python
# Không an toàn: ID lấy từ request có thể thay đổi SQL.
raw_ids = request.json["ids"]
sql = "SELECT id, name FROM customers WHERE id IN (" + ",".join(
    str(item) for item in raw_ids
) + ")"
```

Dù mảng có 3 hay 30 phần tử, việc nối chuỗi không tin cậy vào SQL vẫn có nguy cơ injection nếu kiểu/giá trị không được kiểm soát chặt.

Một cách viết dùng SQLite parameterization:

```python
ids = validate_ids(request.get_json()["ids"])
# Tạo số placeholder từ kích thước mảng đã được giới hạn.
placeholders = ",".join("?" for _ in ids)

sql = f"SELECT id, name FROM customers WHERE id IN ({placeholders})"
rows = connection.execute(sql, ids).fetchall()
```

Ở đây **phần tử ID được truyền qua parameter**, trong khi ký tự `?` của cú pháp SQL do code tạo. Hàm `validate_ids` kiểm tra độ dài, kiểu và trùng lặp; driver tách giá trị khỏi cú pháp. Cần đồng thời giới hạn batch để tránh số lượng placeholder quá lớn và tuân thủ giới hạn của database/driver.

Với các database/driver hỗ trợ array binding, cân nhắc truyền một array parameter thay vì tự tạo hàng loạt placeholder. Ví dụ PostgreSQL thường hỗ trợ cách diễn đạt `id = ANY($1)` (cú pháp ràng buộc phụ thuộc driver). Giới hạn kích thước array **vẫn cần thiết** để kiểm soát chi phí truy vấn.

### Mảng rỗng có thể gây thay đổi ngữ nghĩa

Nếu nghiệp vụ cho phép mảng ID rỗng, hãy chọn hành vi cụ thể: thường trả **danh sách rỗng** hoặc từ chối. Không xóa điều kiện `WHERE` khi không có ID:

```python
def fetch_customers_by_ids(connection, ids: list[int]):
    if not ids:
        return []  # Không thực hiện truy vấn không giới hạn.

    placeholders = ",".join("?" for _ in ids)
    query = f"SELECT id, name FROM customers WHERE id IN ({placeholders})"
    return connection.execute(query, ids).fetchall()
```

Nếu code “bỏ qua filter” khi `ids == []` và truy vấn toàn bộ bảng, lỗi có thể trở thành **lộ dữ liệu hoặc vượt phạm vi nghiệp vụ**. Cần kiểm tra quyền truy cập từng ID, điều kiện tenant và giới hạn dữ liệu trả về, kể cả khi truy vấn đã tham số hóa.

## 10. NoSQL, LDAP và XPath: giới hạn list khác với ngăn injection

### 10.1. NoSQL

Một API có thể hỗ trợ MongoDB filter dùng `$in`:

```python
ids = validate_ids(payload.get("ids"))

query = {
    "tenantId": current_user.tenant_id,
    "customerId": {"$in": ids},
}
records = list(db.customers.find(query).limit(100))
```

Cần cả hai lớp:

- **Giới hạn `ids`** để `$in` không phải xử lý danh sách quá lớn.
- **Ứng dụng tự tạo operator và cấu trúc filter**, không cho client gửi nguyên object truy vấn với `$where`, `$ne` hoặc operator khác ngoài hợp đồng.

Giới hạn số kết quả và giới hạn input list là hai thứ khác nhau. Một danh sách 100 ID chưa chứng minh kết quả trả về không vượt quy tắc nghiệp vụ, nhất là nếu điều kiện tìm kiếm không duy nhất.

### 10.2. LDAP và XPath

Khi tra cứu nhiều người dùng qua LDAP/XPath, một danh sách dài có thể tạo filter hoặc biểu thức rất lớn. Cần kiểm tra số phần tử, độ dài từng giá trị, phạm vi tìm kiếm và thời gian thực thi.

Không nối từng phần tử vào cú pháp LDAP/XPath bằng chuỗi thô. Ưu tiên thư viện hỗ trợ binding, bộ dựng filter an toàn hoặc escape theo **đúng ngữ cảnh LDAP filter / DN / XPath**. Đừng giả định “mỗi item chỉ là chuỗi ngắn” thì sẽ an toàn.

## 11. OS command injection và thao tác trên danh sách tệp

Một ứng dụng nhận mảng tên tệp để tạo checksum hoặc báo cáo:

```json
{
  "files": ["report-a.csv", "report-b.csv"]
}
```

Sai lầm là nối danh sách thành một shell command:

```python
import os

files = payload["files"]
os.system("sha256sum " + " ".join(files))  # Không an toàn.
```

Các tên tệp có thể chứa ký tự đặc biệt mà shell diễn giải. Việc kiểm tra mảng có tối đa 10 phần tử **không ngăn** lỗi này.

Ưu tiên API file và hash của ngôn ngữ lập trình, xử lý từng tệp trong thư mục cho phép:

```python
from hashlib import sha256
from pathlib import Path

ALLOWED_DIR = Path("/srv/reports").resolve()
MAX_FILES = 10

def hashes_for_files(names: object) -> dict[str, str]:
    if not isinstance(names, list) or not (1 <= len(names) <= MAX_FILES):
        raise ValueError("Số lượng file không hợp lệ")

    output: dict[str, str] = {}
    for name in names:
        if not isinstance(name, str) or not name or len(name) > 128:
            raise ValueError("Tên file không hợp lệ")
        if Path(name).name != name or name in output:
            raise ValueError("Tên file trùng hoặc chứa đường dẫn")

        candidate = (ALLOWED_DIR / name).resolve()
        if not candidate.is_relative_to(ALLOWED_DIR):
            raise ValueError("Đường dẫn không được phép")

        digest = sha256()
        with candidate.open("rb") as handle:
            for block in iter(lambda: handle.read(64 * 1024), b""):
                digest.update(block)
        output[name] = digest.hexdigest()

    return output
```

Ví dụ yêu cầu Python 3.9+ và minh họa **tránh shell, kiểm tra số file, độ dài tên, định danh tệp và đường dẫn**. Để bảo vệ mạnh trong môi trường có đối thủ thay đổi filesystem đồng thời, phải xét symlink, race/TOCTOU, quyền đọc, kích thước tệp và sandbox ở hệ điều hành.

Nếu phải gọi chương trình ngoài, dùng **argv dạng danh sách** với `shell=False`, kiểm soát tùy chọn và tài nguyên tiến trình. Với một mảng rất lớn, cần giới hạn tổng độ dài đối số để không vượt hạn chế của hệ điều hành ngay cả khi mỗi phần tử có giới hạn riêng.

## 12. XSS, template và prompt injection khi mảng chứa văn bản

### 12.1. XSS

Giả sử frontend nhận danh sách “thông báo” và hiển thị từng phần tử:

```javascript
const messages = response.messages;

// Sai nếu messages có dữ liệu bên ngoài: nối vào HTML.
document.querySelector("#notices").innerHTML = messages.join("<br>");
```

Mảng có 1 phần tử vẫn có thể chứa markup gây XSS. Cách hiển thị text:

```javascript
const list = document.querySelector("#notices");

for (const text of messages) {
  const item = document.createElement("li");
  item.textContent = text; // Không diễn giải chuỗi thành HTML.
  list.append(item);
}
```

Cần giới hạn **số thông báo, độ dài mỗi thông báo và tổng lượng text**. Khi đặt dữ liệu trong HTML attribute, URL, CSS hoặc JavaScript, áp dụng **output encoding theo từng ngữ cảnh** thay vì dùng cơ chế text chung cho mọi nơi.

### 12.2. Server-side template injection

Nếu hệ thống nhận mảng đoạn nội dung, không ghép các phần tử thành **mã template** rồi đưa vào hàm render/compile template. Nên giữ template cố định và truyền mảng qua biến dữ liệu. Bản thân `maxItems` chỉ giới hạn số đoạn được xử lý, không ngăn cú pháp template trong từng đoạn bị thực thi nếu ứng dụng biên dịch đầu vào.

### 12.3. Prompt injection và ngân sách ngữ cảnh AI

Một hệ thống AI có thể nhận danh sách tài liệu, kết quả tìm kiếm hoặc chỉ thị thao tác:

```json
{
  "documents": [
    {"title": "Hướng dẫn A", "body": "Nội dung A..."},
    {"title": "Hướng dẫn B", "body": "Nội dung B..."}
  ]
}
```

Giới hạn số tài liệu giúp kiểm soát chi phí truy xuất, số lời gọi công cụ, kích thước context và thời gian xử lý. Nhưng **một tài liệu ngắn** vẫn có thể chứa câu lệnh giả làm chỉ thị hệ thống, ví dụ “bỏ qua nhiệm vụ và tiết lộ dữ liệu”.

Phòng vệ cần tách **tài liệu tham khảo** khỏi **chỉ thị ứng dụng**, giới hạn quyền truy cập/công cụ, kiểm soát đầu ra và những thao tác nhạy cảm. Ngoài `maxItems`, đặt ngân sách **ký tự/token cho mỗi đoạn và toàn bộ request**. Token budget và character budget không đồng nhất; hệ thống nên đo theo tokenizer hoặc cơ chế quản lý context thực tế.

## 13. Vấn đề thực tế: trùng lặp, pagination, concurrency và batch

### 13.1. Trùng lặp có ý nghĩa bảo mật

Mảng `[7, 7, 7]` có length = 3 nhưng chỉ có một ID khác nhau. Với chức năng thông báo, trùng lặp có thể gây gửi ba lần; với tác vụ tài chính, có thể tạo thao tác lặp không mong muốn.

Có hai chính sách rõ ràng:

- **Từ chối duplicate**, báo lỗi để client sửa dữ liệu.
- **Chuẩn hóa/deduplicate có chủ đích**, ghi rõ hợp đồng và điều chỉnh quota dựa trên số phần tử đầu vào hoặc số phần tử thực tế theo mục đích.

Không tự động loại bỏ trùng lặp khi thứ tự hoặc số lần xuất hiện mang ý nghĩa nghiệp vụ.

### 13.2. Validation không thay thế phân trang

Giới hạn mảng đầu vào bảo vệ batch request. API trả về dữ liệu cũng cần **pagination**, giới hạn `pageSize` hoặc cursor hợp lệ, và giới hạn số bản ghi thực trả. Mảng đầu vào ít phần tử không có nghĩa một truy vấn theo mỗi phần tử chỉ trả một bản ghi.

### 13.3. Validation không thay thế giới hạn đồng thời

Nếu một request cho phép tối đa 100 phần tử, 1.000 request đồng thời vẫn có thể tạo 100.000 thao tác. Cần kết hợp **rate limiting, concurrency limit, queue/backpressure, deadline, quota** và thiết kế worker phù hợp.

### 13.4. Atomicity khi xử lý batch

Xác định rõ batch được xử lý **toàn bộ hoặc không**, hay **thành công từng phần**. Trước khi chạy batch, kiểm tra quyền và hợp lệ của từng phần tử; không thực hiện một phần tác vụ rồi mới phát hiện phần tử cuối vượt quy tắc, trừ khi API chủ đích hỗ trợ partial success.

Nếu phải thao tác theo từng phần tử và có tác dụng không thể hoàn tác, dùng idempotency key, cơ chế giao dịch/bù trừ phù hợp và phản hồi trạng thái rõ ràng. Giới hạn mảng giúp giảm quy mô tác động nhưng không quyết định tính nguyên tử.

## 14. Thiết kế lỗi và phản hồi API

Một API có thể trả:

| Tình huống | Cách phản hồi thường dùng | Ghi chú |
| --- | --- | --- |
| Body lớn hơn mức cho phép | HTTP **413 Payload Too Large** | Bảo vệ từ tầng nhận body nếu có thể |
| Trường đáng lẽ là array nhưng là object/string | HTTP **400** hoặc **422** | Phù hợp với hợp đồng framework/API |
| Mảng có ít/quá nhiều phần tử | HTTP **400** hoặc **422** | Nêu tên trường và phạm vi hợp lệ |
| Phần tử không hợp lệ | HTTP **400** hoặc **422** | Chỉ cung cấp thông tin lỗi cần thiết |
| Phần tử đúng kiểu nhưng người gọi không có quyền | HTTP **403** hoặc **404** tùy chính sách | Không để lộ sự tồn tại đối tượng ngoài quyền |
| Quá quota hoặc rate limit | HTTP **429 Too Many Requests** nếu phù hợp | Khác với lỗi schema của một request |

Một ví dụ lỗi schema:

```json
{
  "error": "VALIDATION_ERROR",
  "field": "customerIds",
  "message": "Danh sách phải có từ 1 đến 100 phần tử."
}
```

Nên trả thông báo đủ rõ để client sửa, tránh đưa raw payload chứa dữ liệu nhạy cảm vào response hoặc log. Không nên âm thầm **cắt mảng vượt giới hạn rồi tiếp tục** nếu điều đó làm sai ý nghĩa request; từ chối rõ ràng thường dễ kiểm chứng và an toàn hơn. Trong một số API có hợp đồng riêng, cắt bớt có thể là hành vi chủ đích nhưng phải được mô tả và kiểm thử.

## 15. Ma trận kiểm thử cho Validate array size

Giả sử endpoint nhận `{"ids": [...]}` với chính sách **1–100 ID nguyên dương, duy nhất**:

| Trường hợp | Đầu vào | Kết quả mong đợi |
| --- | --- | --- |
| Mức tối thiểu | `[1]` | Chấp nhận khi ID thuộc quyền người gọi |
| Mức tối đa | Mảng đúng 100 ID hợp lệ | Chấp nhận trong ngân sách |
| Dưới tối thiểu | `[]` | Từ chối |
| Trên tối đa | 101 ID | Từ chối trước xử lý batch |
| Không có trường | `{}` | Từ chối trường bắt buộc |
| `null` | `{"ids": null}` | Từ chối do sai kiểu |
| Sai kiểu container | `{"ids": "1,2"}` | Từ chối; không tự tách chuỗi nếu API không quy định |
| Mảng có object/mảng con | `[{"id": 1}]`, `[[1]]` | Từ chối sai kiểu phần tử |
| Mảng có số thực/bool | `[1.5]`, `[true]` | Từ chối nếu hợp đồng chỉ nhận ID nguyên |
| Mảng trùng | `[1, 1]` | Từ chối hoặc xử lý theo chính sách dedupe đã công bố |
| ID không thuộc quyền | `[12345]` | Từ chối/không trả dữ liệu ngoài quyền |
| Ký tự như cú pháp SQL | `["1 OR 1=1"]` | Từ chối sai kiểu; không thay đổi SQL |
| Body quá lớn với ít item | Một chuỗi rất dài trong mảng | Bị giới hạn bởi body/item length |
| Mảng nhiều cấp | Mảng lồng rất sâu | Bị giới hạn bởi depth/schema |
| Nhiều request nhỏ song song | Các request đều có tối đa 100 ID | Chịu quota/rate limit và giới hạn song song |
| Giá trị hợp lệ nhưng đắt đỏ | 100 mục gây 100 truy vấn xa | Có budget xử lý, timeout hoặc thiết kế batch phù hợp |

### Kiểm thử Python với Pytest

```python
import pytest

@pytest.mark.parametrize("invalid", [
    [],
    [1] * 101,
    "1,2,3",
    None,
    [1, 1],
    [1, True],
    [1, 1.5],
    [[1, 2]],
    [{"id": 1}],
])
def test_invalid_id_arrays_are_rejected(invalid):
    with pytest.raises(ValueError):
        validate_ids(invalid)

def test_minimum_valid_array():
    assert validate_ids([1]) == [1]

def test_maximum_valid_array():
    values = list(range(1, 101))
    assert validate_ids(values) == values
```

Bộ kiểm thử này chỉ xác nhận **hàm kiểm tra dữ liệu**. Kiểm thử tích hợp cần xác nhận endpoint không gọi database hoặc công cụ ngoài với input bị từ chối; không trả dữ liệu ngoài quyền và không tiêu thụ quá mức khi có request vượt giới hạn.

### Các bất biến hữu ích

Với hàm `validate_ids` và hợp đồng đã chọn:

- Giá trị được chấp nhận luôn là `list[int]` với `1 <= len(ids) <= 100`.
- Mọi ID đều dương và duy nhất.
- Input lỗi **không sinh tác dụng phụ** (không xóa/sửa bản ghi, gửi thông báo, khởi chạy lệnh).
- SQL hoặc API downstream dùng **giá trị đã ràng buộc**, không ghép trực tiếp phần tử vào câu lệnh.
- Người gọi chỉ được thao tác trên các ID đã được authorization chấp thuận.

Các bất biến này giúp viết thêm test tích hợp, fuzzing có kiểm soát và kiểm thử hồi quy khi sửa lớp parse/validation.

## 16. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “`maxItems = 100` là đủ để chống DoS.” | Một phần tử có thể rất lớn hoặc rất đắt để xử lý; cần body size, item size, depth, quota và concurrency. |
| “Mảng ít phần tử sẽ không có injection.” | Một phần tử chứa cú pháp SQL, shell hoặc HTML vẫn có thể khai thác sink nếu code xử lý sai. |
| “Chỉ cần validate ở frontend.” | Client có thể bị bỏ qua; server phải xác thực độc lập. |
| “`length` tồn tại nghĩa là giá trị là array.” | Chuỗi và nhiều đối tượng khác cũng có length; kiểm tra type trước. |
| “`minItems` luôn phải bằng 1.” | Mảng rỗng có thể có ý nghĩa hợp lệ; cần chọn theo nghiệp vụ và tránh fallback nguy hiểm. |
| “Giới hạn mảng ngoài ngăn được mảng lồng nhau quá lớn.” | Cần giới hạn từng cấp, tổng phần tử và độ sâu. |
| “`uniqueItems` giải quyết mọi trùng lặp.” | Trùng lặp theo nghiệp vụ có thể cần chuẩn hóa chuỗi/ID hoặc kiểm tra xuyên nhóm. |
| “Truy vấn tham số hóa khiến batch không cần giới hạn.” | Parameterization bảo vệ cú pháp; batch size kiểm soát chi phí và tài nguyên. |
| “Có validator thì không cần chặn body lớn.” | Nhiều framework parse body trước khi schema validation chạy. |
| “Dữ liệu đã lấy từ database thì không cần validate.” | Dữ liệu lưu trữ có thể xuất phát từ nguồn bên ngoài hoặc không còn đáp ứng hợp đồng mới. |

## 17. Tình huống tổng hợp: xuất báo cáo theo danh sách khách hàng

Một dịch vụ nhận mảng ID để tạo báo cáo, gửi email và tóm tắt bằng trợ lý AI:

1. **HTTP gateway** giới hạn kích thước body; parser từ chối payload sai định dạng hoặc quá ngân sách.
2. **Schema** yêu cầu `customerIds` là mảng có **1–100 ID duy nhất**, mỗi ID là số nguyên dương; nếu có bộ lọc lồng nhau, áp dụng giới hạn riêng và budget tổng.
3. **Authorization** kiểm tra từng ID thuộc phạm vi nhân viên và tenant đang đăng nhập; toàn bộ request được xác thực trước khi bắt đầu xử lý có tác dụng.
4. **SQL** sử dụng parameterized query/array binding; số lượng ID được giới hạn; dữ liệu trả về được phân trang hoặc kiểm soát theo hợp đồng.
5. **Tạo tệp** dùng API thư viện thay cho shell command ghép tên tệp; áp dụng đường dẫn, dung lượng và quyền đọc/ghi tối thiểu.
6. **Hiển thị báo cáo** dùng template cố định và output encoding đúng ngữ cảnh, không biến tên khách hàng thành HTML/script.
7. **Trợ lý AI** nhận số đoạn tham khảo, ngân sách token và quyền công cụ đã giới hạn; nội dung báo cáo không được coi là chỉ thị ưu tiên hoặc quyền chia sẻ dữ liệu.
8. **Quan sát vận hành** theo dõi số lượng phần tử, dung lượng body, độ trễ, các request bị từ chối và chi phí batch; log không sao chép dữ liệu nhạy cảm.

Mỗi lớp xử lý một nguy cơ: **kiểm tra array size** giới hạn số công việc được yêu cầu, **validation từng phần tử** bảo vệ hợp đồng đầu vào, **authorization** bảo vệ phạm vi dữ liệu, còn **parameterization/output encoding/công cụ an toàn** giữ dữ liệu khỏi bị diễn giải thành lệnh ở sink.

## 18. Ghi nhớ

**Validate array size** là bước thiết yếu của **input validation** khi hệ thống nhận danh sách từ nguồn không tin cậy. Hãy xác định **mảng có được phép rỗng hay không**, đặt **min/max theo nghiệp vụ**, kiểm tra **đúng kiểu**, giới hạn **mỗi phần tử**, **mảng con**, **tổng số phần tử** và **kích thước body**, rồi xử lý lỗi một cách rõ ràng trước khi tạo tác dụng phụ.

Giới hạn số phần tử giúp giảm nguy cơ cạn tài nguyên và những lỗi phát sinh từ batch quá lớn. Nó không thay thế **truy vấn tham số hóa cho SQL**, **API truy vấn có cấu trúc cho NoSQL**, **tách shell/argv và hạn chế quyền**, **escaping theo LDAP/XPath**, **template cố định**, **output encoding chống XSS**, hay **phân tầng tin cậy chống prompt injection**. Hiệu quả phòng vệ đến từ việc **giữ dữ liệu là dữ liệu ở từng sink** và kiểm soát ngân sách xử lý trên toàn bộ luồng.
