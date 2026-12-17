# Đọc OpenAPI của dịch vụ Spring, tạo hoặc viết HTTP client Python và đối chiếu request, response cùng mã lỗi

> **Trọng tâm bài học:** Chuyển OpenAPI của dịch vụ Spring thành HTTP client Python và kiểm chứng chính xác request, response cùng mã lỗi bằng fixture ngoại tuyến. **Nguyên tắc cốt lõi:** Hợp đồng được khóa phiên bản mới là căn cứ đối chiếu; một response thành công hoặc mã client được sinh tự động chưa chứng minh tích hợp đúng.

## Mục tiêu học tập

- Phân tích operation, tham số, cơ chế xác thực và schema từ một bản OpenAPI 3.0.3 cụ thể.
- Ánh xạ tên trường, UUID, thời gian có múi giờ và ba trạng thái bỏ trường, `null`, chuỗi rỗng giữa JSON với Python.
- Viết client nhỏ hoặc thiết kế adapter cho client sinh, giữ ranh giới với mã nghiệp vụ của ứng dụng.
- Phân loại lỗi vận chuyển, lỗi HTTP và lỗi hợp đồng mà không tự retry thao tác ghi chưa rõ kết quả.
- Kiểm chứng đường dẫn, header, payload, status và dữ liệu phản hồi bằng `httpx.MockTransport` trước khi phát hành.

Một ứng dụng Python gọi dịch vụ Spring không cần biết cách Spring khởi tạo bean hay truy cập cơ sở dữ liệu. Hai phía cần thống nhất **hợp đồng HTTP**: gửi gì, gửi ở đâu, nhận gì và hiểu thất bại như thế nào. OpenAPI mô tả hợp đồng đó; HTTP client chuyển hợp đồng thành lời gọi mà phần còn lại của ứng dụng Python có thể sử dụng.

Bài này dùng một dịch vụ đơn hàng giả lập. Không cần chạy Java, Spring hay gọi dịch vụ thật. Các ví dụ dành cho Python 3.11 trở lên, dùng HTTPX và kiểm thử hoàn toàn bằng `MockTransport`. Mục tiêu là đọc được đặc tả, chọn cách tạo client phù hợp, và phát hiện sai khác giữa tài liệu với dữ liệu thực tế trước khi đóng gói hoặc phát hành ứng dụng.

## 1. Bắt đầu từ hợp đồng, không bắt đầu từ một lệnh gọi thành công

Một request trả về `200` chưa chứng minh tích hợp đúng. Ví dụ, client có thể đọc nhầm `customerId` thành `customer_id`, bỏ mất múi giờ hoặc coi một lỗi nghiệp vụ `409` là lỗi mạng để gửi lại liên tục.

Khi nhận OpenAPI của một dịch vụ Spring, hãy xác định:

1. **Nguồn và phiên bản:** đây là bản tài liệu của đúng môi trường, đúng phiên bản ứng dụng hay bản xuất từ một lần build cũ?
2. **Địa chỉ gốc:** giao thức, hostname và tiền tố đường dẫn. `/orders` trong tài liệu có thể được công bố ra ngoài dưới `/api/orders` qua gateway.
3. **Operation:** phương thức HTTP, đường dẫn, `operationId`, tham số và nội dung request.
4. **Kết quả:** từng mã HTTP, kiểu nội dung, schema và header của response.
5. **Xác thực và lỗi:** cơ chế bảo mật áp dụng cho từng operation, cấu trúc lỗi và ý nghĩa mã lỗi nghiệp vụ.

Một số ứng dụng dùng springdoc công bố JSON tại `/v3/api-docs` và giao diện Swagger UI. Đây là cách cấu hình thường gặp, không phải endpoint bắt buộc của mọi ứng dụng Spring. Đường dẫn, quyền truy cập và việc có công bố tài liệu hay không phụ thuộc ứng dụng. Với dự án thật, nhận bản xuất đã được nhóm dịch vụ xác nhận thay vì dò tìm endpoint.

Nên giữ một bản OpenAPI theo phiên bản trong dự án tích hợp. Tạo client trực tiếp từ tài liệu đang thay đổi trên một môi trường triển khai sẽ khiến hai lần build có thể tạo ra hai client khác nhau.

```mermaid
flowchart TD
    A["Bản OpenAPI đã khóa phiên bản"] --> B["Đọc operation, schema và lỗi"]
    B --> C["Viết client hoặc sinh mã rồi bọc adapter"]
    C --> D["Dựng method, URL, header và JSON"]
    D --> E["Gửi qua MockTransport ngoại tuyến"]
    E --> F{"Có response HTTP?"}
    F -->|Không| G["TransportFailure: chưa biết kết quả thao tác ghi"]
    F -->|Có| H{"HTTP 4xx hoặc 5xx?"}
    H -->|Có| I["ApiFailure: giữ status, kiểm tra Problem"]
    H -->|Không| J{"Đúng status, media type và schema?"}
    J -->|Không| K["ContractFailure: báo sai khác hợp đồng"]
    J -->|Có| L["Trả model Order cho ứng dụng"]
```

Sơ đồ thể hiện ranh giới phân loại của client mẫu. Nhánh HTTP lỗi không bỏ mất status chỉ vì body không phải JSON; nhánh thành công vẫn cần đối chiếu hợp đồng trước khi trả model.

### Các phần cần đọc

| Thành phần OpenAPI | Câu hỏi cần trả lời |
|---|---|
| `openapi` | Đang dùng phiên bản ngôn ngữ đặc tả nào? Đây không phải phiên bản dịch vụ. |
| `info.version` | Tài liệu đang gắn với phiên bản API nào? Quy ước phát hành cụ thể vẫn do dự án quyết định. |
| `servers` | Địa chỉ gốc và tiền tố đường dẫn là gì? Có cần thay theo môi trường không? |
| `paths` | Operation dùng `GET`, `POST` hay phương thức khác? |
| `parameters` | Giá trị nằm ở `path`, `query`, `header` hay `cookie`? Có bắt buộc không? |
| `requestBody` | Có bắt buộc gửi body không? Media type và schema nào được chấp nhận? |
| `responses` | Operation thực sự hứa trả về mã HTTP nào? Body có tồn tại với mã đó không? |
| `components.schemas` | Các kiểu dùng lại, danh sách trường bắt buộc và các giới hạn là gì? |
| `security` | Operation kế thừa yêu cầu xác thực toàn cục hay ghi đè riêng? |

`$ref: '#/components/schemas/Order'` là tham chiếu nội bộ. Phải đọc schema được trỏ tới, không suy luận kiểu dữ liệu chỉ từ tên `Order`.

## 2. Đặc tả mẫu: hai operation của dịch vụ đơn hàng

Đây là fixture học tập tự chứa, không đại diện cho một dịch vụ đang hoạt động. Người học có thể lưu nội dung thành `openapi.yaml` trong dự án thử nghiệm của mình. Đặc tả dùng OpenAPI 3.0.3; riêng cú pháp cho phép `null` ở đây là `nullable: true`. Không mang nguyên cú pháp đó sang tài liệu 3.1 mà không kiểm tra cách biểu diễn kiểu của phiên bản mới.

```yaml
openapi: 3.0.3
info:
  title: Spring Orders Demo
  version: 1.0.0
servers:
  - url: http://127.0.0.1:8080/api
security:
  - bearerAuth: []
paths:
  /orders/{orderId}:
    get:
      operationId: getOrder
      tags: [Orders]
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
            format: uuid
      responses:
        '200':
          description: Đơn hàng được tìm thấy
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '400':
          $ref: '#/components/responses/ProblemResponse'
        '401':
          $ref: '#/components/responses/ProblemResponse'
        '403':
          $ref: '#/components/responses/ProblemResponse'
        '404':
          $ref: '#/components/responses/ProblemResponse'
        '500':
          $ref: '#/components/responses/ProblemResponse'
  /orders:
    post:
      operationId: createOrder
      tags: [Orders]
      description: >-
        Tạo đơn hàng. Trong phạm vi cùng chủ thể gọi đã xác thực, cùng
        Idempotency-Key và cùng dữ liệu nghiệp vụ trả lại kết quả tạo ban đầu
        với mã 201; cùng khóa nhưng dữ liệu khác trả 409. Fixture không tự
        quy định thời gian lưu khóa, nên client không được suy ra thời hạn retry.
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            format: uuid
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrderRequest'
      responses:
        '201':
          description: Đơn hàng đã được tạo hoặc kết quả tạo được trả lại
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '400':
          $ref: '#/components/responses/ProblemResponse'
        '401':
          $ref: '#/components/responses/ProblemResponse'
        '403':
          $ref: '#/components/responses/ProblemResponse'
        '409':
          $ref: '#/components/responses/ProblemResponse'
        '500':
          $ref: '#/components/responses/ProblemResponse'
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  responses:
    ProblemResponse:
      description: Lỗi HTTP; xem status và code trong hợp đồng lỗi
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
  schemas:
    OrderItemInput:
      type: object
      additionalProperties: false
      required: [sku, quantity]
      properties:
        sku:
          type: string
          minLength: 1
          maxLength: 40
        quantity:
          type: integer
          format: int32
          minimum: 1
          maximum: 1000
    CreateOrderRequest:
      type: object
      additionalProperties: false
      required: [customerId, items]
      properties:
        customerId:
          type: string
          format: uuid
        items:
          type: array
          minItems: 1
          maxItems: 100
          items:
            $ref: '#/components/schemas/OrderItemInput'
        note:
          type: string
          nullable: true
          maxLength: 200
    Order:
      type: object
      required: [orderId, customerId, status, createdAt]
      properties:
        orderId:
          type: string
          format: uuid
        customerId:
          type: string
          format: uuid
        status:
          type: string
          enum: [CREATED, CANCELLED]
        createdAt:
          type: string
          format: date-time
        note:
          type: string
          nullable: true
          maxLength: 200
    Problem:
      type: object
      required: [type, title, status, code]
      properties:
        type:
          type: string
          format: uri
        title:
          type: string
        status:
          type: integer
          minimum: 400
          maximum: 599
        detail:
          type: string
        code:
          type: string
        traceId:
          type: string
```

Trong fixture này, `Order` là bản tóm tắt kết quả, không phải bản sao request. Không có quy tắc nào nói response bắt buộc phải chứa `items` chỉ vì request có trường đó.

`security: [{bearerAuth: []}]` yêu cầu Bearer token ở cả hai operation. Danh sách rỗng bên trong scheme HTTP Bearer không có nghĩa là được gọi ẩn danh. Cũng không được suy ra issuer, audience, luồng lấy token hay thời hạn token chỉ từ `scheme: bearer`.

### Required và nullable là hai trục độc lập

| Khai báo của một thuộc tính | Có được bỏ trường? | Có được gửi `null`? |
|---|---:|---:|
| Nằm trong `required`, không nullable | Không | Không |
| Nằm trong `required`, nullable | Không | Có |
| Không nằm trong `required`, không nullable | Có | Không |
| Không nằm trong `required`, nullable | Có | Có |

Trong fixture, `customerId` bắt buộc và không được `null`. `note` được bỏ, được `null`, hoặc là chuỗi tối đa 200 ký tự. Ba payload sau khác nhau ở mức biểu diễn:

```json
{"customerId": "22222222-2222-4222-8222-222222222222", "items": [{"sku": "BOOK-01", "quantity": 2}]}
```

```json
{"customerId": "22222222-2222-4222-8222-222222222222", "items": [{"sku": "BOOK-01", "quantity": 2}], "note": null}
```

```json
{"customerId": "22222222-2222-4222-8222-222222222222", "items": [{"sku": "BOOK-01", "quantity": 2}], "note": ""}
```

OpenAPI cho biết cả ba đều hợp lệ, nhưng chưa nói chúng có tác dụng nghiệp vụ khác nhau hay không. Không tự đồng nhất chúng khi nhóm dịch vụ chưa xác nhận. Tương tự, `default` trong schema không tự chứng minh máy chủ sẽ điền giá trị đó trong mọi tình huống.

## 3. Lập bảng đối chiếu trước khi viết client

Với `createOrder`, hợp đồng được chuyển thành các quyết định cụ thể như sau:

| Điểm đối chiếu | Request hoặc response hợp lệ | Sai lệch cần phát hiện |
|---|---|---|
| URL | `POST /api/orders` khi ghép với server mẫu | Mất `/api`, hoặc ghép thành `/api/api/orders` |
| Xác thực | `Authorization: Bearer <token>` | Đặt token trong query string hoặc ghi vào log |
| Khóa chống tạo lặp | Header `Idempotency-Key` dạng UUID | Tạo khóa mới cho mỗi lần gửi lại cùng thao tác |
| Nội dung request | JSON, `Content-Type: application/json` | Dùng `data=` để vô tình gửi form |
| Tên thuộc tính | `customerId`, `items`, `quantity` | Gửi tên Python `customer_id` lên mạng |
| Kiểu và giới hạn | `quantity` là số nguyên từ 1 đến 1000 | Gửi `"2"`, `true`, `0` hoặc `2.5` |
| Kết quả thành công | HTTP `201`, JSON theo `Order` | Chỉ kiểm tra có thuộc nhóm 2xx |
| Kết quả thất bại | HTTP lỗi và `application/problem+json` | Mặc định mọi body đều giải mã được thành JSON |

JSON không có UUID hay datetime riêng. UUID được truyền dưới dạng chuỗi; thời gian được truyền dưới dạng chuỗi có định dạng đã thỏa thuận. Khi đọc `createdAt`, giữ thông tin múi giờ thay vì biến thành thời gian không xác định múi giờ.

Đối với API khác có query parameter, đọc thêm `style` và `explode`. Một danh sách có thể được truyền bằng các khóa lặp lại hoặc một chuỗi phân cách; không tự chọn cách mã hóa theo thói quen. Truyền query qua `params=` của thư viện thay vì nối chuỗi URL bằng tay. Tương tự, `integer/int64` cần được giữ là số nguyên trong Python; kiểu tiền `number` hay `string` phải theo đúng hợp đồng, không tự chuyển mọi giá trị sang `float`.

## 4. Viết một lớp HTTP client nhỏ và có ranh giới rõ ràng

Cách viết tay phù hợp khi số operation cần dùng ít hoặc ứng dụng muốn một giao diện nghiệp vụ đơn giản. Phần CLI, dịch vụ web hay tác vụ nền của Python chỉ nên gọi `get_order()` và `create_order()`, không rải cách ghép URL và đọc lỗi ra khắp ứng dụng.

Client dưới đây có ba loại thất bại khác nhau:

- `TransportFailure`: không có response HTTP sử dụng được, chẳng hạn timeout hoặc lỗi kết nối.
- `ApiFailure`: đã nhận HTTP 4xx/5xx. Giữ nguyên mã HTTP kể cả khi body lỗi hỏng hoặc do gateway trả về HTML.
- `ContractFailure`: response thành công nhưng sai mã được hứa hẹn, sai media type, thiếu trường hoặc sai dữ liệu thiết yếu.

Đây là lớp kiểm tra thiết yếu ở ranh giới tích hợp, **không phải bộ thực thi đầy đủ mọi luật JSON Schema và mọi biến thể định dạng**. Chẳng hạn, phần đọc thời gian dùng trình phân tích ISO của Python và yêu cầu có múi giờ; nếu dự án cần kiểm định chặt toàn bộ định dạng `date-time` hoặc URI, bổ sung bộ kiểm định schema/format phù hợp trong kiểm thử hợp đồng. Không coi việc giải mã JSON thành công là đã kiểm định schema.

Người học có thể lưu đoạn sau thành `orders_client.py`:

```python
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

import httpx


class TransportFailure(Exception):
    """kind là timeout hoặc network; không tự retry ở lớp này."""

    def __init__(self, kind: str):
        super().__init__(f"Orders transport failure: {kind}")
        self.kind = kind


class ContractFailure(Exception):
    pass


class ApiFailure(Exception):
    def __init__(self, status: int, problem: dict | None):
        # Không đưa token, request body hoặc detail của máy chủ vào thông báo.
        super().__init__(f"Orders API returned HTTP {status}")
        self.status = status
        self.problem = problem
        self.code = problem["code"] if problem is not None else None
        self.trace_id = problem.get("traceId") if problem is not None else None
        self.problem_valid = problem is not None


def media_type(response: httpx.Response) -> str:
    return response.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()


def read_problem(response: httpx.Response) -> dict | None:
    if media_type(response) != "application/problem+json":
        return None
    try:
        data = response.json()
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    if any(not isinstance(data.get(k), str) for k in ("type", "title", "code")):
        return None
    # bool là một lớp con của int trong Python, nên kiểm tra kiểu chính xác.
    if type(data.get("status")) is not int:
        return None
    if data["status"] != response.status_code:
        return None
    if any(k in data and not isinstance(data[k], str) for k in ("detail", "traceId")):
        return None
    return data


@dataclass(frozen=True)
class Order:
    order_id: UUID
    customer_id: UUID
    status: str
    created_at: datetime
    note: str | None
    note_present: bool


def read_order(response: httpx.Response) -> Order:
    if media_type(response) != "application/json":
        raise ContractFailure("Expected application/json")
    try:
        data = response.json()
        if not isinstance(data, dict):
            raise ValueError("Expected a JSON object")
        for name in ("orderId", "customerId", "status", "createdAt"):
            if not isinstance(data.get(name), str):
                raise ValueError(f"Missing or invalid {name}")
        if data["status"] not in {"CREATED", "CANCELLED"}:
            raise ValueError("Unknown order status")
        created_at = datetime.fromisoformat(data["createdAt"].replace("Z", "+00:00"))
        if created_at.utcoffset() is None:
            raise ValueError("createdAt needs a timezone")
        note = data.get("note")
        if note is not None and (not isinstance(note, str) or len(note) > 200):
            raise ValueError("Invalid note")
        return Order(
            order_id=UUID(data["orderId"]),
            customer_id=UUID(data["customerId"]),
            status=data["status"],
            created_at=created_at,
            note=note,
            note_present="note" in data,
        )
    except (ValueError, TypeError) as exc:
        raise ContractFailure("Invalid Order response") from exc


@dataclass(frozen=True)
class LineItem:
    sku: str
    quantity: int

    def __post_init__(self):
        if not isinstance(self.sku, str) or not 1 <= len(self.sku) <= 40:
            raise ValueError("sku must contain 1..40 characters")
        if type(self.quantity) is not int or not 1 <= self.quantity <= 1000:
            raise ValueError("quantity must be an integer in 1..1000")


class _Unset:
    pass


UNSET = _Unset()


def uuid_text(value: UUID) -> str:
    if not isinstance(value, UUID):
        raise ValueError("Expected a UUID instance")
    return str(value)


class OrdersClient:
    def __init__(self, http: httpx.Client):
        self._http = http

    def _call(self, method: str, path: str, expected: int, **kwargs) -> Order:
        try:
            response = self._http.request(method, path, **kwargs)
        except httpx.TimeoutException as exc:
            raise TransportFailure("timeout") from exc
        except httpx.RequestError as exc:
            raise TransportFailure("network") from exc
        if 400 <= response.status_code <= 599:
            raise ApiFailure(response.status_code, read_problem(response))
        if response.status_code != expected:
            raise ContractFailure(f"Unexpected HTTP status: {response.status_code}")
        return read_order(response)

    def get_order(self, order_id: UUID) -> Order:
        return self._call("GET", f"orders/{uuid_text(order_id)}", expected=200)

    def create_order(
        self,
        customer_id: UUID,
        items: tuple[LineItem, ...],
        *,
        idempotency_key: UUID,
        note: str | None | _Unset = UNSET,
    ) -> Order:
        if not 1 <= len(items) <= 100:
            raise ValueError("items must contain 1..100 entries")
        if not all(isinstance(item, LineItem) for item in items):
            raise ValueError("Each item must be a LineItem")
        body = {
            "customerId": uuid_text(customer_id),
            "items": [{"sku": item.sku, "quantity": item.quantity} for item in items],
        }
        if note is not UNSET:
            if note is not None and (not isinstance(note, str) or len(note) > 200):
                raise ValueError("note must be null or a string of at most 200 characters")
            body["note"] = note
        return self._call(
            "POST",
            "orders",
            expected=201,
            headers={"Idempotency-Key": uuid_text(idempotency_key)},
            json=body,
        )
```

Các quyết định đáng chú ý:

- Tên Python là `customer_id`, nhưng JSON vẫn là `customerId`. Việc đổi tên phải có chủ ý ở ranh giới này.
- `UNSET` giữ được khác biệt giữa không truyền `note` và truyền `note=None`. `note_present` giữ khác biệt tương tự khi đọc response.
- Dùng `json=body` để thư viện mã hóa JSON và đặt kiểu nội dung. `Accept` được cấu hình ở client bên ngoài.
- Không tự loại bỏ trường lạ khỏi request tùy ý; request được xây từ các trường đã biết. Response mẫu cho phép trường bổ sung, nên lớp đọc chỉ lấy trường mình dùng. Tuy nhiên, trường bắt buộc bị thiếu và enum không biết vẫn là lỗi hợp đồng.
- Không gọi `.json()` vô điều kiện với mọi mã HTTP. Nếu operation trả `204` theo một hợp đồng khác, client của operation đó phải xử lý trường hợp không có body, không tái sử dụng nguyên cách đọc `Order`.
- `OrdersClient` không sở hữu vòng đời `httpx.Client`. Nơi tạo đối tượng HTTP chịu trách nhiệm đóng nó, đồng thời quyết định base URL, timeout, token và transport.

Trong một ứng dụng thực, cấu hình một client dùng lại thay vì tạo kết nối mới cho từng request:

```python
import os

import httpx

from orders_client import OrdersClient

with httpx.Client(
    base_url="http://127.0.0.1:8080/api/",  # Chỉ dành cho dịch vụ local.
    headers={
        "Authorization": f"Bearer {os.environ['SPRING_API_TOKEN']}",
        "Accept": "application/json, application/problem+json",
    },
    timeout=httpx.Timeout(connect=2.0, read=5.0, write=5.0, pool=2.0),
    follow_redirects=False,
) as http:
    orders = OrdersClient(http)
    # Gọi các phương thức orders tại đây khi có dịch vụ local được phép dùng.
```

Khi triển khai thật, lấy base URL từ cấu hình môi trường đã được kiểm soát và dùng HTTPS. Không tắt kiểm tra chứng chỉ để chữa lỗi kết nối. Không nhúng token vào mã nguồn, URL, bộ kiểm thử hoặc gói phát hành. Với ứng dụng web bất đồng bộ, dùng `AsyncClient` và các phương thức `async`; không gọi client đồng bộ này trực tiếp trong event loop. Lớp đồng bộ vẫn phù hợp cho CLI hoặc worker đồng bộ.

## 5. Hoặc sinh client từ OpenAPI

Sinh client hữu ích khi API có nhiều operation và schema, hoặc nhiều nhóm cần dùng một giao diện thống nhất. Tuy vậy, mã sinh không tự chứng minh dịch vụ đang triển khai tuân thủ tài liệu.

Một luồng làm việc với OpenAPI Generator CLI đã được cài đặt là:

```bash
openapi-generator-cli version
openapi-generator-cli validate -i openapi.yaml
openapi-generator-cli generate \
  -i openapi.yaml \
  -g python \
  -o generated/orders-client \
  --additional-properties=packageName=spring_orders_client
python -m pip install -e generated/orders-client
```

Đây là lệnh cho người học thực hiện trong dự án thử nghiệm, không yêu cầu chạy với dịch vụ bên ngoài. Trước khi đưa vào build lặp lại, khóa phiên bản generator, cấu hình generator và bản OpenAPI. Tùy cách cài CLI, môi trường có thể còn cần runtime Java phù hợp. Kiểm tra yêu cầu của đúng bản công cụ đang dùng.

Không đoán câu lệnh import hoặc chữ ký hàm từ `operationId`. Tên lớp API, cách chuyển camelCase thành snake_case, cách đặt base URL, cơ chế xác thực và kiểu exception phụ thuộc generator cùng tùy chọn. Sau khi sinh:

1. Đọc hướng dẫn và ví dụ trong đầu ra, xác định lớp cho tag `Orders` và operation `getOrder`, `createOrder`.
2. Kiểm tra cách truyền `Idempotency-Key`, token Bearer và timeout.
3. Kiểm tra mô hình có phân biệt trường bị bỏ với `None` hay không.
4. Kiểm tra hàm trả model trực tiếp hay một đối tượng bao cả status/header; xác định cách lấy mã HTTP khi lỗi.
5. Kiểm tra các kiểu UUID, thời gian, enum và response `application/problem+json` thực sự được xử lý thế nào.
6. Viết một lớp adapter mỏng để ứng dụng chỉ biết `get_order()` và `create_order()`, không phụ thuộc exception riêng của generator ở mọi nơi.

Không sửa thủ công mã bên trong thư mục sinh rồi kỳ vọng lần sinh tiếp theo giữ lại thay đổi. Đưa cấu hình vào quy trình sinh, hoặc đặt chuyển đổi nghiệp vụ trong adapter riêng. Nếu generator không hỗ trợ tốt một cấu trúc đang dùng, chứng minh bằng fixture nhỏ trước khi quyết định viết tay operation đó.

| Tiêu chí | Viết tay | Sinh từ OpenAPI |
|---|---|---|
| Chỉ cần vài endpoint | Ít mã phụ, dễ đọc | Có thể tạo nhiều mã hơn nhu cầu |
| API lớn, thay đổi thường xuyên | Tốn công cập nhật và rà soát | Thuận lợi khi quy trình sinh có thể lặp lại |
| Kiểm soát lỗi và retry theo nghiệp vụ | Dễ thiết kế giao diện riêng | Thường vẫn cần adapter |
| Niềm tin vào hợp đồng | Phải kiểm thử | Vẫn phải kiểm thử |

Không nhất thiết phải chọn duy nhất một phía cho toàn bộ dự án. Điều quan trọng là ứng dụng có một ranh giới tích hợp ổn định và có kiểm chứng.

## 6. Hiểu đồng thời mã HTTP và mã lỗi nghiệp vụ

Hợp đồng lỗi bổ sung của fixture là:

| HTTP | `code` mẫu | Ý nghĩa và phản ứng thích hợp |
|---|---|---|
| `400` | `INVALID_REQUEST` hoặc `INVALID_ORDER_ID` | Sửa dữ liệu hoặc cách tuần tự hóa; gửi lại nguyên request không giúp ích. |
| `401` | `UNAUTHENTICATED` | Kiểm tra token; chỉ làm mới theo cơ chế được dịch vụ hỗ trợ, không lặp vô hạn. |
| `403` | `FORBIDDEN` | Có thể đã xác thực nhưng không được phép thực hiện thao tác; không coi đổi token bất kỳ là cách sửa. |
| `404` | `ORDER_NOT_FOUND` | Không có tài nguyên nhìn thấy được theo quyền hiện tại; xử lý ở tầng nghiệp vụ. |
| `409` | `IDEMPOTENCY_CONFLICT` | Cùng khóa đã được dùng với dữ liệu khác; không sinh khóa mới để che lỗi một cách tự động. |
| `500` | `INTERNAL_ERROR` | Máy chủ thất bại; giữ dấu vết và đánh giá khả năng gửi lại theo loại thao tác. |

Ví dụ response lỗi:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "urn:demo:problem:idempotency-conflict",
  "title": "Idempotency key conflict",
  "status": 409,
  "detail": "The key was already used with different order data.",
  "code": "IDEMPOTENCY_CONFLICT",
  "traceId": "demo-trace-017"
}
```

**HTTP status là mã của response trên đường truyền.** Trường JSON `status` phải khớp với nó. Nếu HTTP là `409` nhưng body ghi `200`, đừng coi thao tác thành công. Client mẫu giữ `409`, đồng thời đánh dấu `problem_valid=False` để không tin envelope sai hợp đồng.

Spring có thể dùng `ProblemDetail`, một DTO lỗi riêng hoặc cấu hình xử lý exception khác. Không được giả định mọi ứng dụng Spring đều trả cùng cấu trúc hoặc luôn dùng `400` thay vì `422`. `@Valid`, kiểu exception và handler tùy chỉnh có thể ảnh hưởng kết quả; hợp đồng phải ghi rõ quyết định của dịch vụ. Trong fixture này, lỗi kiểm tra đầu vào được quy định là `400`; không tự đổi sang `422` vì sở thích ở phía Python.

Một gateway cũng có thể trả `502`, `503`, `429` hoặc HTML mà không đi qua handler lỗi của Spring. Khi đó cần giữ status, phân biệt body không hợp lệ, và dùng thông tin chẩn đoán an toàn. Không hiển thị nguyên stack trace, HTML hay `detail` chưa được kiểm soát cho người dùng cuối.

### Timeout không cho biết thao tác ghi có thất bại hay không

Client có thể timeout sau khi Spring đã tạo đơn hàng nhưng trước khi response đến nơi. Vì vậy:

- Có thể cân nhắc retry có giới hạn cho thao tác đọc, với thời gian chờ tăng dần và tổng ngân sách thời gian rõ ràng.
- Không retry `POST` chỉ vì bắt được một exception mạng. Cần cơ chế chống tạo lặp được máy chủ cam kết.
- Trong fixture, cùng thao tác phải giữ cùng khóa và cùng dữ liệu. Việc giữ khóa bền vững qua lần chạy lại thuộc tầng nghiệp vụ, không giao cho mỗi lần gọi HTTP tự phát sinh khóa.
- Chưa có quy định thời gian lưu khóa thì không suy ra có thể retry sau bất kỳ khoảng thời gian nào. Các trường hợp chưa rõ kết quả cần quy trình đối soát.
- Nếu triển khai retry với `Retry-After`, chỉ áp dụng khi mã lỗi và hợp đồng cho phép; vẫn phải giới hạn số lần cùng tổng thời gian. Client trong bài cố ý không tự retry.

## 7. Sản phẩm mẫu: đối chiếu request, response và mã lỗi bằng mock

**Kịch bản đầu-cuối:** Một CLI Python tạo đơn cho khách `22222222-2222-4222-8222-222222222222`, gồm `BOOK-01` số lượng `2`, với khóa `33333333-3333-4333-8333-333333333333`. Dịch vụ giả lập trả đơn `11111111-1111-4111-8111-111111111111` ở trạng thái `CREATED`, thời điểm `2025-01-15T09:30:00Z`; CLI dùng ID đó để đọc lại đơn. Nhánh ngoại lệ là gửi lại cùng khóa nhưng đổi số lượng thành `3`: mock phải trả `409/IDEMPOTENCY_CONFLICT`, không phải tạo một đơn mới.

**Sản phẩm đầu ra:** `orders_client.py` ở mục 4 và toàn bộ `test_orders_client.py` dưới đây tạo thành bộ client cùng kiểm thử tự chứa. Kiểm thử `test_create_then_get_and_conflict` đi qua chuỗi tạo → đọc lại → xung đột; các kiểm thử còn lại cô lập từng điểm của hợp đồng. Tiêu chí đạt là đơn đọc lại có cùng ID, request đúng `/api/orders`, và nhánh xung đột giữ được cả HTTP `409` lẫn mã nghiệp vụ mà không retry.

Mock chỉ trả về JSON thành công là chưa đủ. Cần kiểm tra request do client thực sự dựng: phương thức, đường dẫn sau khi ghép base URL, header và body. Sau đó trả nhiều loại response để kiểm tra phân nhánh.

Trong dự án thử nghiệm, cài HTTPX và lưu đoạn sau thành `test_orders_client.py`. Bộ kiểm thử dùng `unittest` của thư viện chuẩn; không cần một máy chủ HTTP hay tiến trình Spring.

```bash
python -m pip install httpx
python -m unittest -v test_orders_client.py
```

```python
import json
import unittest
from uuid import UUID

import httpx

from orders_client import (
    ApiFailure, ContractFailure, LineItem, OrdersClient, TransportFailure,
)

ORDER_ID = UUID("11111111-1111-4111-8111-111111111111")
CUSTOMER_ID = UUID("22222222-2222-4222-8222-222222222222")
KEY = UUID("33333333-3333-4333-8333-333333333333")
ORDER = {
    "orderId": str(ORDER_ID),
    "customerId": str(CUSTOMER_ID),
    "status": "CREATED",
    "createdAt": "2025-01-15T09:30:00Z",
}


def problem(status, code):
    return {
        "type": "urn:demo:problem:test",
        "title": "Demo failure",
        "status": status,
        "code": code,
        "traceId": "fixture-trace",
    }


class OrdersClientTests(unittest.TestCase):
    def make_client(self, handler):
        http = httpx.Client(
            base_url="http://spring.local/api/",
            headers={
                "Authorization": "Bearer fixture-only-token",
                "Accept": "application/json, application/problem+json",
            },
            transport=httpx.MockTransport(handler),
            timeout=httpx.Timeout(5.0),
            follow_redirects=False,
        )
        self.addCleanup(http.close)
        return OrdersClient(http)

    def test_create_then_get_and_conflict(self):
        saved_body = None
        calls = []

        def handler(request):
            nonlocal saved_body
            calls.append((request.method, request.url.path))
            if request.method == "POST" and request.url.path == "/api/orders":
                self.assertEqual(request.headers["Idempotency-Key"], str(KEY))
                body = json.loads(request.content)
                self.assertEqual(body["customerId"], str(CUSTOMER_ID))
                if saved_body is not None and body != saved_body:
                    return httpx.Response(
                        409,
                        headers={"Content-Type": "application/problem+json"},
                        json=problem(409, "IDEMPOTENCY_CONFLICT"),
                    )
                saved_body = body
                return httpx.Response(201, json=ORDER)
            if request.method == "GET" and request.url.path == f"/api/orders/{ORDER_ID}":
                self.assertIsNotNone(saved_body)
                return httpx.Response(200, json=ORDER)
            raise AssertionError("Unexpected request in fixture")

        client = self.make_client(handler)
        created = client.create_order(
            CUSTOMER_ID, (LineItem("BOOK-01", 2),), idempotency_key=KEY,
        )
        fetched = client.get_order(created.order_id)
        self.assertEqual(fetched.order_id, created.order_id)
        self.assertEqual(fetched.status, "CREATED")
        with self.assertRaises(ApiFailure) as caught:
            client.create_order(
                CUSTOMER_ID, (LineItem("BOOK-01", 3),), idempotency_key=KEY,
            )
        self.assertEqual(caught.exception.status, 409)
        self.assertEqual(caught.exception.code, "IDEMPOTENCY_CONFLICT")
        self.assertEqual(calls, [
            ("POST", "/api/orders"),
            ("GET", f"/api/orders/{ORDER_ID}"),
            ("POST", "/api/orders"),
        ])

    def test_get_path_headers_and_response(self):
        def handler(request):
            self.assertEqual(request.method, "GET")
            self.assertEqual(request.url.path, f"/api/orders/{ORDER_ID}")
            self.assertEqual(request.headers["Authorization"], "Bearer fixture-only-token")
            self.assertIn("application/json", request.headers["Accept"])
            return httpx.Response(200, json=ORDER)

        order = self.make_client(handler).get_order(ORDER_ID)
        self.assertEqual(order.order_id, ORDER_ID)
        self.assertIsNotNone(order.created_at.utcoffset())
        self.assertFalse(order.note_present)

    def test_post_preserves_omitted_and_null(self):
        requests = []

        def handler(request):
            self.assertEqual(request.method, "POST")
            self.assertEqual(request.url.path, "/api/orders")
            self.assertEqual(request.headers["Idempotency-Key"], str(KEY))
            self.assertTrue(request.headers["Content-Type"].startswith("application/json"))
            requests.append(json.loads(request.content))
            return httpx.Response(201, json=ORDER)

        client = self.make_client(handler)
        items = (LineItem("BOOK-01", 2),)
        client.create_order(CUSTOMER_ID, items, idempotency_key=KEY)
        client.create_order(CUSTOMER_ID, items, idempotency_key=KEY, note=None)
        self.assertEqual(requests[0], {
            "customerId": str(CUSTOMER_ID),
            "items": [{"sku": "BOOK-01", "quantity": 2}],
        })
        self.assertIn("note", requests[1])
        self.assertIsNone(requests[1]["note"])

    def test_problem_codes_and_no_automatic_retry(self):
        cases = [
            (400, "INVALID_REQUEST"),
            (401, "UNAUTHENTICATED"),
            (403, "FORBIDDEN"),
            (409, "IDEMPOTENCY_CONFLICT"),
            (500, "INTERNAL_ERROR"),
        ]
        for status, code in cases:
            with self.subTest(status=status):
                calls = []

                def handler(request):
                    calls.append(request)
                    return httpx.Response(
                        status,
                        headers={"Content-Type": "application/problem+json"},
                        json=problem(status, code),
                    )

                client = self.make_client(handler)
                with self.assertRaises(ApiFailure) as caught:
                    client.create_order(
                        CUSTOMER_ID, (LineItem("BOOK-01", 2),), idempotency_key=KEY,
                    )
                self.assertEqual(caught.exception.status, status)
                self.assertEqual(caught.exception.code, code)
                self.assertTrue(caught.exception.problem_valid)
                self.assertEqual(len(calls), 1)

    def test_not_found_for_get(self):
        client = self.make_client(lambda request: httpx.Response(
            404,
            headers={"Content-Type": "application/problem+json"},
            json=problem(404, "ORDER_NOT_FOUND"),
        ))
        with self.assertRaises(ApiFailure) as caught:
            client.get_order(ORDER_ID)
        self.assertEqual(caught.exception.code, "ORDER_NOT_FOUND")

    def test_gateway_html_does_not_hide_http_status(self):
        client = self.make_client(lambda request: httpx.Response(
            502, headers={"Content-Type": "text/html"}, text="<h1>Gateway error</h1>",
        ))
        with self.assertRaises(ApiFailure) as caught:
            client.get_order(ORDER_ID)
        self.assertEqual(caught.exception.status, 502)
        self.assertFalse(caught.exception.problem_valid)

    def test_problem_status_must_match_http(self):
        client = self.make_client(lambda request: httpx.Response(
            409,
            headers={"Content-Type": "application/problem+json"},
            json=problem(200, "WRONG_STATUS"),
        ))
        with self.assertRaises(ApiFailure) as caught:
            client.create_order(
                CUSTOMER_ID, (LineItem("BOOK-01", 2),), idempotency_key=KEY,
            )
        self.assertEqual(caught.exception.status, 409)
        self.assertFalse(caught.exception.problem_valid)

    def test_unexpected_success_code_is_contract_failure(self):
        client = self.make_client(lambda request: httpx.Response(200, json=ORDER))
        with self.assertRaises(ContractFailure):
            client.create_order(
                CUSTOMER_ID, (LineItem("BOOK-01", 2),), idempotency_key=KEY,
            )

    def test_missing_required_response_field(self):
        incomplete = {k: v for k, v in ORDER.items() if k != "orderId"}
        client = self.make_client(lambda request: httpx.Response(200, json=incomplete))
        with self.assertRaises(ContractFailure):
            client.get_order(ORDER_ID)

    def test_timeout_is_not_an_http_error(self):
        def handler(request):
            raise httpx.ReadTimeout("Fixture timeout", request=request)

        with self.assertRaises(TransportFailure) as caught:
            self.make_client(handler).get_order(ORDER_ID)
        self.assertEqual(caught.exception.kind, "timeout")

    def test_bool_is_not_an_order_quantity(self):
        with self.assertRaises(ValueError):
            LineItem("BOOK-01", True)


if __name__ == "__main__":
    unittest.main()
```

`spring.local` trong bộ kiểm thử không được truy cập qua mạng vì mọi request đi vào `MockTransport`. Token và định danh đều là dữ liệu giả. Hai request trong bài kiểm tra `note` chỉ dùng để quan sát khả năng tuần tự hóa của client; mock không mô phỏng kho khóa chống tạo lặp, nên kết quả đó không chứng minh hai payload khác nhau sẽ được dịch vụ thật chấp nhận với cùng khóa.

Kết quả mong đợi là các kiểm tra đều qua. Đây là mã bài tập để người học chạy, không phải báo cáo rằng một dịch vụ Spring cụ thể đã được kiểm thử.

### Phân tích thiết kế sản phẩm mẫu

1. **Tách transport khỏi nghiệp vụ:** Inject `httpx.Client` giúp cùng `OrdersClient` dùng được với mock và cấu hình HTTP của ứng dụng; kiểm thử không phải dựng lại lớp tuần tự hóa riêng rồi tưởng rằng đã kiểm tra client thật.
2. **Đối chiếu cả hai chiều:** Handler kiểm tra method, path, header và JSON trước khi trả fixture; phía gọi kiểm tra model hoặc exception sau đó. Cách này phát hiện cả request sai lẫn parser response sai.
3. **Giữ ý nghĩa lỗi:** HTTP `409` và `IDEMPOTENCY_CONFLICT` được kiểm tra cùng nhau. Một JSON lỗi đọc được không đồng nghĩa với thao tác thành công, còn body hỏng cũng không được che mã HTTP.
4. **Giới hạn mô hình ngoại tuyến:** Handler đầu-cuối chỉ lưu một đơn cho một khóa cố định trong một lần kiểm thử, không mô phỏng xác thực, thời hạn lưu khóa hay cạnh tranh đồng thời. Kịch bản xung đột chứng minh cách client xử lý fixture, không chứng minh triển khai Spring thật thực thi chống tạo lặp đúng.

### Mock kiểm tra được gì, chưa kiểm tra được gì?

Mock chứng minh client dựng request và xử lý response fixture theo kỳ vọng. Nó không chứng minh controller đang triển khai, cấu hình Jackson, bộ lọc bảo mật hoặc gateway thực sự trả đúng như vậy.

Một quy trình tích hợp đầy đủ nên có ba lớp bằng chứng:

1. **Kiểm thử client ngoại tuyến:** dùng các fixture thành công, lỗi và dữ liệu hỏng như trên; chạy nhanh trong mỗi lần thay đổi mã.
2. **Kiểm thử phía cung cấp dịch vụ:** nhóm Spring kiểm tra status, header, body và schema của controller bằng công cụ phù hợp với dự án của họ. Chú ý cả các lỗi xảy ra trước khi vào controller, như lỗi xác thực.
3. **Kiểm thử tích hợp được cho phép:** với một Spring stub hoặc môi trường thử nghiệm có dữ liệu giả, gửi request và đối chiếu response thực tế với bản OpenAPI đã khóa. Không dùng endpoint tạo đơn hàng trên môi trường thật để thử cho tiện.

Nếu thêm công cụ kiểm định OpenAPI, xác nhận nó có kiểm tra `format` hay chỉ kiểm tra kiểu và cấu trúc. Nếu fixture hoặc mock được sinh từ cùng một tài liệu, vẫn cần bằng chứng phía dịch vụ; hai bản sao của cùng một giả định sai có thể cùng vượt qua kiểm thử.

## 8. Xử lý sai khác và duy trì client khi API thay đổi

Khi có sai khác, ghi nhận theo mẫu cụ thể thay vì kết luận chung rằng “Python không gọi được Spring”:

```text
Operation: createOrder
Hợp đồng: HTTP 201 + application/json + Order.orderId bắt buộc
Quan sát trong môi trường thử nghiệm: HTTP 200, thiếu orderId
Phân loại: sai khác hợp đồng response
Tác động: client không thể xác định đơn hàng đã tạo
Bằng chứng: bản OpenAPI, mã build dịch vụ, request/response đã che dữ liệu riêng
```

Không “sửa” bằng cách cho client chấp nhận mọi status và mọi trường thiếu. Trước hết xác định bản tài liệu hay bản triển khai sai. Sau khi hai bên thống nhất, cập nhật hợp đồng, fixture và client cùng nhau.

Các thay đổi cần xem xét kỹ:

- Thêm một trường **bắt buộc** vào request làm client cũ không còn gửi đủ dữ liệu.
- Bỏ hoặc đổi tên trường response mà Python đang dùng làm hỏng bộ đọc.
- Đổi `201` sang `200`, JSON sang kiểu nội dung khác hoặc đổi cấu trúc lỗi đều có thể phá hợp đồng dù đường dẫn không đổi.
- Thêm trường response thường dễ tương thích với client cho phép trường bổ sung, nhưng vẫn có thể làm hỏng một model quá chặt.
- Thêm giá trị enum mới có thể làm client cũ thất bại. Client mẫu chủ ý báo lỗi với trạng thái đơn hàng chưa biết để tránh xử lý sai nghiệp vụ; chính sách tương thích phải được quyết định rõ.
- Đổi quy tắc chống tạo lặp, thời gian lưu khóa hoặc quyền truy cập có thể ảnh hưởng hành vi dù schema JSON giữ nguyên.

Trong CI, có thể kiểm tra tính hợp lệ của đặc tả, phát hiện khác biệt API, tái sinh client trong môi trường đã khóa phiên bản và chạy kiểm thử client. Với cách viết tay, rà bảng ánh xạ operation và schema khi OpenAPI thay đổi. Đóng gói client hoặc adapter cùng phiên bản phụ thuộc đã được dự án kiểm soát.

Log phục vụ đối chiếu nên ghi operation, mã HTTP, thời lượng, loại thất bại và `traceId` đã được xử lý an toàn theo chính sách hệ thống. Không log toàn bộ header, Bearer token, nội dung đơn hàng hay thông tin khách hàng. Nếu retry được áp dụng ở tầng trên, ghi số lần thử để không nhầm một thao tác nghiệp vụ với nhiều request độc lập.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Request tới `/api/api/orders` hoặc mất tiền tố `/api` | Base URL và đường dẫn operation không được đối chiếu sau khi ghép; đúng host vẫn có thể nhận `404`. | Dùng `base_url="http://spring.local/api/"` với đường dẫn `"orders"` như mẫu; assert `request.url.path == "/api/orders"` trong mock. |
| Máy chủ nhận `customer_id` hoặc form thay cho JSON | Đưa nguyên tên thuộc tính Python lên mạng hoặc dùng `data=`; sai schema/media type dù dữ liệu nghiệp vụ đúng. | Ánh xạ rõ `customer_id` sang khóa `customerId` khi xây body và truyền `json=body`; kiểm tra cả tên khóa lẫn `Content-Type`. |
| `note` bị chuyển hết thành `null` | Dùng `dict.get()` mà không giữ dấu hiện diện; mất phân biệt bỏ trường với gửi `null`, có thể đổi ý nghĩa cập nhật. | Dùng sentinel `UNSET` ở request và `note_present` ở response; test riêng thiếu trường, `null` và `""`. |
| Chấp nhận `quantity=True` hoặc `"2"` | Ép kiểu sớm hoặc chỉ dùng `isinstance(value, int)`; payload không còn đúng số nguyên mà hợp đồng yêu cầu. | Kiểm tra `type(quantity) is int` cùng khoảng `1..1000` trước khi gửi; không âm thầm ép chuỗi thành số. |
| Báo thành công với POST nhận `200`, hoặc crash khi lỗi trả HTML | Chỉ kiểm tra nhóm 2xx và gọi `.json()` vô điều kiện; bỏ qua status cụ thể hoặc đánh mất bằng chứng HTTP. | POST phải chờ đúng `201`; phân loại 4xx/5xx trước, giữ status rồi mới kiểm tra body Problem. Thành công sai media type là `ContractFailure`. |
| Tạo thêm đơn sau timeout | Tự retry POST với khóa mới, trong khi máy chủ có thể đã ghi dữ liệu; phát sinh thao tác nghiệp vụ trùng. | Không tự retry trong client; đối soát kết quả và chỉ gửi lại theo cam kết máy chủ với cùng khóa, cùng payload, trong thời hạn đã được xác nhận. |
| Adapter hỏng sau lần sinh lại client | Sửa trực tiếp mã sinh hoặc đoán tên hàm từ `operationId`; tái sinh có thể ghi đè thay đổi, phá nơi gọi. | Khóa bản OpenAPI, phiên bản và cấu hình generator; đặt chuyển đổi trong adapter riêng và chạy lại bộ kiểm thử hợp đồng khi tái sinh. |

## Bài thực hành

Chỉ dùng fixture và mock trong bài. Không cần kết nối dịch vụ thật.

1. **Kiểm tra đầu vào cơ bản.** Với SKU `BOOK-01`, lần lượt tạo `LineItem` có `quantity` là `1`, `1000`, `0`, `1001`, `2.5`, `"2"` và `True`. Đầu ra cần nộp: bảng chấp nhận/từ chối cho bảy giá trị và kiểm thử xác nhận các giá trị không hợp lệ bị chặn trước khi có request HTTP; handler phải báo lỗi nếu bị gọi trong những ca đó.
2. **Giữ trạng thái của trường tùy chọn.** Lấy `ORDER` trong sản phẩm mẫu làm đầu vào cho ba response `200`: không có `note`, có `note: null`, có `note: ""`. Mỗi ca dùng một mock độc lập. Đầu ra cần nộp: ba kiểm thử `get_order()` và bảng đối chiếu cặp `note`, `note_present`; các trường bắt buộc khác giữ nguyên.
3. **Phát hiện response sai hợp đồng.** Tạo ba response cho `get_order()`: `200/text/html` với body `<h1>Error</h1>`; `200/application/json` với body chỉ có ký tự `{`; và `200/application/json` chứa `ORDER` nhưng `createdAt="2025-01-15T09:30:00"`. Đầu ra cần nộp: ba kiểm thử xác nhận loại exception, kèm một dòng giải thích lớp kiểm tra nào phát hiện mỗi sai lệch.
4. **Thiết kế thay đổi enum có kiểm soát.** Giả sử nhóm dịch vụ muốn thêm `FULFILLED` vào `Order.status`, còn ứng dụng Python hiện chỉ xử lý `CREATED/CANCELLED`. Đầu ra cần nộp: danh sách những nơi phải cập nhật nếu chấp nhận trạng thái mới, một quyết định xử lý nghiệp vụ rõ ràng và hai ca kiểm thử cho chính sách trước/sau thay đổi. Không chỉ sửa một chuỗi trong bộ kiểm thử; nếu chưa có quyết định nghiệp vụ, mô tả điều kiện chặn phát hành.
5. **Tổng hợp với client sinh.** Dùng nguyên OpenAPI ở mục 2 trong dự án thử nghiệm, chọn và ghi lại phiên bản generator cùng cấu hình sinh. Đầu ra cần nộp: cách thiết lập base URL/token tìm được từ mã sinh, adapter cung cấp `get_order()` và `create_order()`, và bảng ánh xạ ba nhóm thất bại tương đương client viết tay. Kiểm thử ngoại tuyến tối thiểu GET `200`, POST `201`, `409` Problem, `502` HTML và timeout; ghi rõ giới hạn schema/format mà generator chưa kiểm tra. Không cần truy cập dịch vụ bên ngoài.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Chỉ `1` và `1000` được chấp nhận; `0`, `1001`, `2.5`, `"2"`, `True` phải gây `ValueError`. `True` là lớp con của `int` nên phải kiểm tra kiểu chính xác. Với ca từ chối, đặt việc tạo `LineItem` bên trong `assertRaises(ValueError)` trước lời gọi client và dùng handler ném `AssertionError` nếu có request: lỗi đầu vào không được đẩy sang máy chủ.
2. Thiếu trường cho `note=None, note_present=False`; `null` cho `note=None, note_present=True`; chuỗi rỗng cho `note="", note_present=True`. Đây là ba cách biểu diễn hợp lệ nhưng không được tự gộp vì schema chưa xác định ý nghĩa nghiệp vụ của chúng. Handler chỉ trả ba fixture; kiểm tra cả hai thuộc tính trên model thay vì chỉ so sánh `note`.
3. Cả ba response đều gây `ContractFailure`, không phải thành công và không phải lỗi xác thực. Bộ kiểm tra media type phát hiện HTML; `.json()` phát hiện JSON sai cú pháp; `utcoffset() is None` phát hiện thời gian thiếu múi giờ. Mỗi test dùng cùng `ORDER_ID` hợp lệ để lỗi không xuất phát từ bước tạo request.
4. Cần cập nhật đặc tả được hai bên thống nhất, parser/model, quyết định xử lý nghiệp vụ, fixture, kiểm thử và mã sinh nếu có. Ví dụ, chỉ sau khi thống nhất `FULFILLED` là trạng thái hoàn tất để hiển thị, không được hủy, mới thêm nhánh xử lý tương ứng. Trước thay đổi, test phải chứng minh parser từ chối giá trị mới bằng `ContractFailure`; sau thay đổi, test phải chứng minh model đọc được nó và nhánh nghiệp vụ hoàn tất được chọn. Nếu chưa quyết định cách xử lý, giữ kiểm thử từ chối và chặn phát hành hỗ trợ trạng thái mới: đọc được chuỗi chưa phải hỗ trợ nghiệp vụ.
5. Không có một tên lớp hoặc cấu hình xác thực đúng cho mọi phiên bản generator. Bài đạt khi ghi được phiên bản/config thực dùng, tìm đúng API từ đầu ra, đối chiếu request lên đúng `/api/orders`, giữ tên JSON và khóa chống tạo lặp, ánh xạ timeout thành `TransportFailure`, HTTP 4xx/5xx thành `ApiFailure`, response thành công sai hợp đồng thành `ContractFailure`. Adapter cần kiểm định bổ sung nếu mã sinh không giữ status, không phân biệt thiếu trường với `None` hoặc chưa kiểm tra schema/format cần thiết. Các fixture GET/POST hợp lệ và ba ca lỗi nêu trong đề là bằng chứng, không chỉ việc sinh ra một thư mục mã.

</details>

## Câu hỏi tự kiểm tra

1. `openapi: 3.0.3` và `info.version: 1.0.0` có cùng ý nghĩa không?
2. Vì sao một thuộc tính không nằm trong `required` vẫn có thể không chấp nhận `null`?
3. Với HTTP `409` nhưng Problem ghi `status: 200`, client nên tin giá trị nào và đánh dấu body ra sao?
4. Vì sao timeout sau POST không chứng minh rằng Spring chưa tạo đơn hàng?
5. `MockTransport` kiểm thử client thành công có chứng minh controller Spring và gateway tuân thủ OpenAPI không?
6. Vì sao client đã được sinh từ OpenAPI vẫn cần adapter và kiểm thử hợp đồng?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không. `openapi` là phiên bản ngôn ngữ đặc tả dùng để đọc tài liệu; `info.version` là phiên bản API/tài liệu theo quy ước dự án. Nhầm hai trường có thể khiến chọn sai cú pháp schema hoặc bản hợp đồng.
2. `required` quyết định sự hiện diện, còn `nullable` trong OpenAPI 3.0 quyết định có nhận `null` hay không. Không bắt buộc chỉ cho phép bỏ trường, không tự cho phép gửi `null`.
3. Giữ HTTP `409` làm mã kết quả và coi Problem không hợp lệ, tức `problem_valid=False` trong client mẫu. Body mâu thuẫn không được biến lỗi HTTP thành thành công hay cung cấp mã nghiệp vụ đáng tin.
4. Máy chủ có thể đã ghi đơn trước khi response bị chậm hoặc mất. Gửi lại với khóa mới có thể tạo trùng; cần đối soát hoặc cơ chế chống tạo lặp có cam kết rõ, không suy luận từ exception mạng.
5. Không. Mock chỉ kiểm tra mã Python với dữ kiện do kiểm thử cung cấp; nó không chạy controller, Jackson hay gateway. Cần thêm bằng chứng phía cung cấp dịch vụ và kiểm thử tích hợp được phép để kiểm tra triển khai thật.
6. Generator phụ thuộc phiên bản, cấu hình và mức hỗ trợ schema; mã sinh chưa phản ánh đầy đủ chính sách lỗi hoặc retry của ứng dụng. Adapter giữ giao diện nghiệp vụ ổn định, còn kiểm thử chứng minh request/response thực sự đúng thay vì tin vào việc sinh mã thành công.

</details>

## Checklist trước khi xuất bản

- [ ] Gắn client với đúng bản OpenAPI, môi trường và phiên bản dịch vụ đã thống nhất, không sinh từ tài liệu thay đổi tùy thời điểm build.
- [ ] Kiểm thử method và URL sau khi ghép base URL, gồm tiền tố `/api` và UUID trong path.
- [ ] Kiểm thử `Authorization`, `Accept`, `Idempotency-Key` và `Content-Type` ở request, không chỉ kiểm tra giá trị trả về.
- [ ] Kiểm tra tên JSON camelCase, giới hạn số lượng, UUID và trường bắt buộc; từ chối `True` hoặc chuỗi ở `quantity`.
- [ ] Có fixture riêng cho `note` bị bỏ, `null` và chuỗi rỗng ở request lẫn response, bảo toàn dấu hiện diện.
- [ ] Đối chiếu đúng GET `200` và POST `201`, media type, enum, trường bắt buộc và thời gian có múi giờ của `Order`.
- [ ] Có kiểm thử HTTP lỗi với Problem hợp lệ, status trong body mâu thuẫn và body HTML; không đánh mất mã HTTP gốc.
- [ ] Tách timeout/lỗi kết nối khỏi lỗi HTTP; không có retry POST tự động với khóa mới hoặc thời hạn lưu khóa chưa biết.
- [ ] Dùng token giả trong mock, không log token hay dữ liệu đơn hàng; cấu hình thật dùng HTTPS và không tắt kiểm tra chứng chỉ.
- [ ] Đóng `httpx.Client` ở nơi sở hữu vòng đời; không dùng client đồng bộ trực tiếp trong event loop của ứng dụng bất đồng bộ.
- [ ] Nếu sinh client, khóa phiên bản/config generator và để adapter ngoài mã sinh; có bằng chứng kiểm thử lại sau khi tái sinh.
- [ ] Phân biệt kết quả mock với kiểm chứng dịch vụ triển khai; ghi sai khác bằng request/response đã che dữ liệu riêng và không thử tạo đơn trên môi trường thật.

## Tổng kết

Tóm lại, OpenAPI giúp hai hệ sinh thái nói cùng một ngôn ngữ HTTP. Một tích hợp Python–Spring đáng tin cậy giữ được ý nghĩa của dữ liệu, phân biệt lỗi mạng với lỗi HTTP và lỗi hợp đồng, đồng thời có bằng chứng đối chiếu ở cả request lẫn response. Dù viết tay hay sinh client, đây mới là phần cần được bảo vệ khi ứng dụng được kiểm thử, đóng gói và phát hành.

## Tài liệu tham khảo

- [OpenAPI Specification 3.0.3](https://spec.openapis.org/oas/v3.0.3): Tra cấu trúc operation, `$ref`, `required`, `nullable`, response và Security Requirement đúng phiên bản fixture.
- [HTTPX Documentation](https://www.python-httpx.org/): Tra `Client`, timeout, phân cấp exception và mục Transports về `MockTransport` để kiểm thử HTTP ngoại tuyến.
- [OpenAPI Generator](https://openapi-generator.tech/): Tra CLI, generator Python, tùy chọn cấu hình và yêu cầu của đúng phiên bản trước khi khóa quy trình sinh client.
- [springdoc-openapi](https://springdoc.org/): Tra cách công bố và cấu hình OpenAPI của ứng dụng Spring; đối chiếu đường dẫn tài liệu thay vì coi `/v3/api-docs` là mặc định bắt buộc.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): Tra `application/problem+json`, các trường chuẩn và trường mở rộng; `code`/`traceId` trong bài là phần mở rộng của fixture, không phải trường bắt buộc do RFC quy định.
