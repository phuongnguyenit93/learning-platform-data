# Xác định ranh giới giữa ứng dụng Python và dịch vụ Java hoặc Spring, lựa chọn HTTP JSON hay gRPC theo hợp đồng sẵn có

> **Trọng tâm bài học:** Xác định rõ dữ liệu và quyết định nghiệp vụ thuộc ứng dụng Python hay dịch vụ Java/Spring trước khi chọn giao thức tích hợp. **Nguyên tắc cốt lõi:** Dùng hợp đồng được chủ dịch vụ công bố, giữ việc chuyển đổi dữ liệu và lỗi tại adapter, không để lựa chọn HTTP JSON hay gRPC làm thay đổi quyền sở hữu nghiệp vụ.

## Mục tiêu học tập

- Phân định trách nhiệm kiểm tra đầu vào, quyết định nghiệp vụ, quyền ghi dữ liệu và ranh giới giao dịch giữa hai ứng dụng.
- Đối chiếu hợp đồng đang có để chọn HTTP JSON hoặc gRPC và ghi lại lý do kiểm chứng được.
- Thiết kế `OrderGateway` chuyển đổi response bên ngoài thành kiểu dữ liệu Python và phân biệt các nhóm lỗi.
- Kiểm chứng adapter bằng fixture/mock cho phản hồi thành công, không tìm thấy và dữ liệu vi phạm hợp đồng.
- Xử lý timeout của thao tác ghi và đánh giá thay đổi hợp đồng mà không giả định retry hay tương thích luôn an toàn.

Trong một hệ thống có nhiều ngôn ngữ, tích hợp tốt bắt đầu từ câu hỏi “bên nào chịu trách nhiệm cho quyết định này?”, rồi mới đến câu hỏi “gọi bằng thư viện nào?”. Một ứng dụng Python có thể cung cấp API, chạy tác vụ nền hoặc phục vụ công cụ dòng lệnh, trong khi dịch vụ Java dùng Spring đang sở hữu đơn hàng, giao dịch và quy tắc nghiệp vụ. Python không cần sao chép toàn bộ mô hình Java để sử dụng được chức năng đó.

Bài này tập trung vào ranh giới giữa hai ứng dụng chạy ở hai tiến trình khác nhau và giao tiếp qua mạng. Tình huống minh họa dùng dữ liệu giả, không cần kết nối dịch vụ thật. Sau bài học, bạn có thể xác định chủ sở hữu nghiệp vụ và dữ liệu, đọc một hợp đồng tích hợp, chọn HTTP JSON hoặc gRPC dựa trên khả năng thực tế của hai phía, và đặt lớp chuyển đổi trong ứng dụng Python.

## 1. Bắt đầu bằng trách nhiệm, không bắt đầu bằng giao thức

Giả sử có hai thành phần:

- **Order Service**, viết bằng Java và Spring, sở hữu đơn hàng. Dịch vụ này quyết định đơn hàng có được hủy không và thực hiện thay đổi trạng thái.
- **Support App**, viết bằng Python, cung cấp màn hình hỗ trợ khách hàng. Ứng dụng lấy thông tin đơn hàng, bổ sung ghi chú hỗ trợ và gửi yêu cầu hủy khi nhân viên thao tác.

Python có thể dùng Django, Flask, FastAPI hoặc một tác vụ nền. Lựa chọn framework không thay đổi trách nhiệm của Order Service.

```mermaid
flowchart TD
    U["Người dùng / CLI / tác vụ nền"] --> P["Python xử lý luồng hỗ trợ và kiểm tra đầu vào"]
    P --> N["Kho ghi chú do Python sở hữu"]
    P --> G["OrderGateway chuyển đổi hợp đồng"]
    G --> C["HTTP JSON hoặc gRPC được công bố"]
    C --> J["Java / Spring quyết định nghiệp vụ đơn hàng"]
    J --> D["Cơ sở dữ liệu đơn hàng và giao dịch nội bộ"]
    J --> R["Kết quả hoặc lỗi theo hợp đồng"]
    R --> G
```

### 1.1. Ranh giới nghiệp vụ

Tách rõ ba câu hỏi:

| Câu hỏi | Chủ thể chịu trách nhiệm trong ví dụ |
|---|---|
| Nhân viên đã nhập lý do hủy hợp lệ về hình thức chưa? | Python có thể kiểm tra để phản hồi sớm |
| Đơn hàng hiện còn được phép hủy không? | Order Service quyết định từ trạng thái hiện tại |
| Ghi chú hỗ trợ có được lưu chưa? | Python, nếu ghi chú thuộc dữ liệu của Support App |

Python có thể hiển thị nút hủy dựa trên dữ liệu đã đọc, nhưng không được xem đó là bằng chứng chắc chắn cho lần ghi sau. Giữa lần đọc và lần hủy, đơn hàng có thể đã chuyển trạng thái. Dịch vụ sở hữu nghiệp vụ phải kiểm tra lại khi nhận yêu cầu thay đổi.

Đừng sao chép quy tắc hủy đơn sang Python chỉ để tránh một lời gọi mạng. Hai bản triển khai có thể thay đổi lệch nhau. Nếu cần hiển thị khả năng thao tác, hợp đồng có thể cung cấp trường như `cancellable`; đó vẫn là thông tin tại thời điểm đọc, không thay thế kiểm tra khi ghi.

### 1.2. Ranh giới dữ liệu

Mỗi dữ liệu cần có một nơi có quyền ghi chính thức:

- Order Service quản lý bảng đơn hàng và các bất biến của đơn hàng.
- Python lưu ghi chú, tiến độ xử lý hỗ trợ hoặc dữ liệu khác thuộc trách nhiệm của mình.
- Python có thể giữ `order_id` để tham chiếu, nhưng không tự cập nhật bảng của Order Service.
- Bản sao phục vụ báo cáo hoặc bộ nhớ đệm cần ghi rõ độ trễ, thời hạn và nguồn dữ liệu chính thức.

Đọc thẳng cơ sở dữ liệu của Spring tạo phụ thuộc vào schema nội bộ, quyền truy cập và chu kỳ migration. Nó cũng dễ bỏ qua quy tắc mà API đang thực hiện. Một kho dữ liệu báo cáo được công bố với hợp đồng riêng là trường hợp khác; không nên đánh đồng với việc truy cập tùy ý cơ sở dữ liệu vận hành.

### 1.3. Ranh giới giao dịch

Một transaction của ORM Python không tự bao trùm transaction trong Spring. Nếu Python lưu ghi chú thành công nhưng lời gọi hủy đơn bị ngắt, hai thao tác có thể có kết quả khác nhau.

Với quy trình cần nhiều bước, phải xác định trạng thái trung gian, cách kiểm tra kết quả và cơ chế thực hiện lại hoặc bù trừ ở cấp nghiệp vụ. Không gọi rollback ở Python rồi giả định đơn hàng bên Java cũng đã quay về trạng thái cũ. Nếu yêu cầu cần tính nguyên tử rất chặt giữa các bản ghi, hãy xem lại việc phân chia trách nhiệm trước khi thêm nhiều lời gọi mạng.

## 2. Khảo sát hợp đồng đang có trước khi chọn HTTP JSON hay gRPC

Một hợp đồng tích hợp mô tả không chỉ tên trường mà còn cả ý nghĩa và hành vi:

1. **Khả năng được công bố:** HTTP endpoint, gRPC service/method hay cả hai.
2. **Đầu vào và đầu ra:** kiểu, trường bắt buộc, phạm vi giá trị, đơn vị, quy tắc thiếu trường.
3. **Hành vi nghiệp vụ:** thao tác chỉ đọc hay thay đổi trạng thái, điều kiện chấp nhận hoặc từ chối.
4. **Lỗi:** mã lỗi, thông tin có thể cho người dùng thấy và lỗi nào có thể thử lại.
5. **Vận hành:** xác thực, phân quyền, timeout/deadline, giới hạn kích thước, giới hạn lưu lượng.
6. **Tương thích:** phiên bản nào đang được hỗ trợ và quy tắc triển khai thay đổi.

Với HTTP, đầu vào thường là tài liệu API hoặc OpenAPI kèm ví dụ phản hồi. OpenAPI không tự bảo đảm server và tài liệu luôn đồng bộ; cần kiểm thử hợp đồng. Với gRPC, file `.proto` xác định message và RPC, còn các quy tắc như điều kiện hủy đơn, idempotency hay giới hạn lưu lượng vẫn cần được mô tả.

Việc dùng Spring không có nghĩa dịch vụ đương nhiên hỗ trợ cả hai giao thức. Một Spring controller trả JSON không thể nhận trực tiếp lời gọi của gRPC stub chỉ vì hạ tầng có hỗ trợ HTTP/2.

### 2.1. Ví dụ hợp đồng HTTP JSON đã được công bố

Giả sử Order Service cung cấp thao tác chỉ đọc:

```http
GET /api/v1/orders/ord-demo-001
Accept: application/json
```

Phản hồi mẫu của bài học:

```json
{
  "order_id": "ord-demo-001",
  "status": "CONFIRMED",
  "total_amount": "125000",
  "currency": "VND"
}
```

Quy ước đi kèm:

- `order_id` là chuỗi định danh, không được đổi sang số.
- `total_amount` là chuỗi số thập phân biểu diễn số tiền theo đơn vị tiền tệ trong `currency`. Đây không phải số tiền tính theo đơn vị nhỏ nhất.
- `status` trong hợp đồng minh họa chỉ có `CONFIRMED` và `CANCELLED`.
- HTTP `404` nghĩa là không tìm thấy đơn theo định danh trong phạm vi truy cập đã được cho phép.
- Các lỗi khác không được tự biến thành “không có đơn”.
- Client được bỏ qua trường bổ sung chưa sử dụng, nhưng phải phát hiện trường bắt buộc bị thiếu hoặc sai kiểu.

Nếu tài liệu thật quy định tiền bằng số nguyên theo đơn vị nhỏ nhất, Python phải tuân theo quy định đó. Không áp dụng quy ước minh họa cho mọi API Java.

### 2.2. Những dữ liệu dễ mất nghĩa khi đi qua ranh giới

| Dữ liệu | Điều cần thống nhất |
|---|---|
| Số nguyên lớn, định danh | Có đi qua JavaScript hoặc hệ thống giới hạn độ chính xác không? ID nên là kiểu nào theo hợp đồng? |
| Số tiền Java `BigDecimal` | Chuỗi thập phân hay số nguyên đơn vị nhỏ nhất? Dùng `Decimal` trong Python khi cần tính thập phân chính xác |
| Thời gian | Có múi giờ hoặc offset không? Là thời điểm hay ngày nghiệp vụ? Độ chính xác nào được giữ lại? |
| Giá trị thiếu | Không có trường khác gì với `null`, chuỗi rỗng, số 0 hay danh sách rỗng? |
| Enum | Giá trị mới được xử lý ra sao? Bỏ qua, hiển thị chưa biết hay từ chối theo hợp đồng? |
| Danh sách lớn | Có phân trang không? Có giới hạn kích thước và thứ tự ổn định không? |

Ví dụ, Java có thể biểu diễn cả ngày không kèm múi giờ và thời điểm tuyệt đối bằng các kiểu khác nhau. Đừng tự gắn UTC cho một ngày giờ không có offset nếu hợp đồng chưa cho phép. Tương tự, không dùng phép kiểm tra `if not value` để gộp trường thiếu với số 0 nếu hai trường hợp có ý nghĩa khác nhau.

## 3. Cách lựa chọn giao thức theo bằng chứng

### 3.1. Ma trận quyết định

| Điều kiện thực tế | Hướng lựa chọn phù hợp |
|---|---|
| Đã có HTTP JSON ổn định, đủ chức năng, có tài liệu và hỗ trợ chính thức | Dùng HTTP JSON trước |
| Đã có gRPC với `.proto` được quản lý, stub có thể sinh cho Python và hạ tầng đã hỗ trợ | Dùng gRPC theo hợp đồng đó |
| Chỉ một trong hai giao thức được cung cấp | Tích hợp giao thức được cung cấp; đừng tự giả định giao thức còn lại tồn tại |
| Cả hai đều sẵn có, nhu cầu là API unary đơn giản, đội vận hành quen HTTP | HTTP JSON thường giảm chi phí đưa vào vận hành |
| Cả hai đều sẵn có, cần streaming và hạ tầng hỗ trợ đúng kiểu streaming yêu cầu | Cân nhắc gRPC với hợp đồng streaming tương ứng |
| Băn khoăn về hiệu năng | Đo trên payload, tần suất, độ trễ và môi trường mục tiêu trước khi kết luận |

HTTP JSON thuận tiện khi cần quan sát nội dung, thử bằng các công cụ HTTP phổ biến và phục vụ nhiều loại client. Client thường không phải sinh mã, dù vẫn có thể dùng client được sinh từ OpenAPI.

gRPC thường dùng Protocol Buffers với stub được sinh mã, có kiểu message rõ ràng và hỗ trợ các hình thức streaming. Đổi lại, đội ngũ cần quản lý phiên bản hợp đồng, bước sinh mã và hạ tầng proxy/load balancer phù hợp.

Không có quy tắc “Python sang Java thì bắt buộc gRPC” hoặc “gRPC luôn nhanh hơn đủ để đáng chuyển đổi”. Độ trễ truy vấn dữ liệu phía server có thể lớn hơn nhiều so với chênh lệch mã hóa. Cũng không cần xây thêm một cổng chuyển đổi chỉ để dùng giao thức ưa thích khi hợp đồng hiện tại đã đáp ứng yêu cầu.

### 3.2. Một trình tự quyết định ngắn

```mermaid
flowchart TD
    A["Xác định thao tác cần gọi"] --> B{"Hợp đồng đã công bố?"}
    B -->|Chỉ HTTP JSON| H["Dùng hợp đồng HTTP hiện có"]
    B -->|Chỉ gRPC| G["Dùng proto và gRPC hiện có"]
    B -->|Cả hai| C["Đối chiếu chức năng, vận hành và tương thích"]
    B -->|Chưa có| N["Thống nhất năng lực với chủ dịch vụ"]
    C --> D["Đo trên payload và hạ tầng mục tiêu khi cần"]
    D --> E["Ghi quyết định theo use case"]
    H --> E
    G --> E
    N --> A
```

Kết quả lựa chọn nên được ghi bằng lý do kiểm chứng được, ví dụ:

> Support App dùng HTTP JSON vì Order Service đã công bố thao tác đọc đơn qua hợp đồng v1, nhu cầu chỉ là request/response và hệ thống triển khai hiện hỗ trợ đường HTTP này. Chưa có nhu cầu streaming hay số đo cho thấy phải thêm gRPC.

Đây là quyết định phù hợp với hiện trạng, không phải cam kết HTTP luôn tốt hơn trong mọi trường hợp.

## 4. Đặt lớp chuyển đổi giữa mô hình Python và hợp đồng Java

Nên để mã xử lý nghiệp vụ Python phụ thuộc vào một giao diện như `OrderGateway`, thay vì để HTTP response hoặc protobuf message xuất hiện khắp ứng dụng.

```text
View / API handler / CLI / background job
                  |
             Use case Python
                  |
             OrderGateway
               /      \
      HttpOrderGateway  GrpcOrderGateway
               \      /
          Dịch vụ sở hữu đơn hàng
```

Lớp chuyển đổi có nhiệm vụ:

- Tạo request theo đúng hợp đồng.
- Chuyển kiểu dữ liệu ngoài biên thành kiểu Python của ứng dụng.
- Phân loại lỗi kết nối, lỗi hợp đồng và kết quả nghiệp vụ.
- Gắn timeout, định danh theo dõi và thông tin xác thực theo cấu hình.
- Không tự thực hiện thay quyết định nghiệp vụ thuộc Order Service.

Nếu sau này đổi giao thức, phần thay đổi chủ yếu nằm ở lớp chuyển đổi. Điều đó không bảo đảm hai giao thức có cùng ngữ nghĩa; vẫn phải xác nhận chúng cung cấp cùng chức năng, lỗi và độ nhất quán mà use case cần.

## 5. Sản phẩm mẫu: đọc đơn qua HTTP JSON bằng fixture trong bộ nhớ

Ví dụ dưới đây dùng thư viện `httpx` và `MockTransport`. Transport giả chặn lời gọi ngay trong tiến trình Python, không gửi request ra mạng. Các đoạn Python trong mục này ghép theo thứ tự thành một ví dụ; cần có `httpx` trong môi trường dự án để người học tự chạy.

Ví dụ chỉ triển khai thao tác đọc đơn. Để tập trung vào ranh giới, nó chưa bao gồm cơ chế xác thực hay cấu hình triển khai thật.

**Kịch bản đầu-cuối:** Nhân viên hỗ trợ tra `ord-demo-001`; Order Service giả trả trạng thái `CONFIRMED`, số tiền chuỗi `125000` và tiền tệ `VND`. Python phải nhận được `OrderSummary` với số tiền kiểu `Decimal`, không sửa dữ liệu đơn hàng. Khi tra `ord-missing`, adapter phải phát sinh `OrderNotFound` và nhánh gọi xử lý riêng, không tạo một đơn giả có số tiền bằng 0.

### 5.1. Kiểu dữ liệu nội bộ và bộ kiểm tra hợp đồng

```python
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from urllib.parse import quote

import httpx


class OrderNotFound(Exception):
    pass


class OrderUnavailable(Exception):
    pass


class OrderContractError(Exception):
    pass


@dataclass(frozen=True)
class OrderSummary:
    order_id: str
    status: str
    total_amount: Decimal
    currency: str


def decode_order(payload: object, expected_id: str) -> OrderSummary:
    if not isinstance(payload, dict):
        raise OrderContractError("Expected a JSON object")

    order_id = payload.get("order_id")
    if not isinstance(order_id, str) or order_id != expected_id:
        raise OrderContractError("Unexpected order_id")

    status = payload.get("status")
    if not isinstance(status, str):
        raise OrderContractError("Invalid status type")
    if status not in {"CONFIRMED", "CANCELLED"}:
        raise OrderContractError("Unsupported order status")

    raw_amount = payload.get("total_amount")
    if not isinstance(raw_amount, str):
        raise OrderContractError("Expected decimal string")
    try:
        amount = Decimal(raw_amount)
    except InvalidOperation as exc:
        raise OrderContractError("Invalid amount") from exc
    if not amount.is_finite() or amount < 0:
        raise OrderContractError("Amount must be finite and non-negative")

    currency = payload.get("currency")
    if currency != "VND":
        raise OrderContractError("Unsupported currency in this example")

    return OrderSummary(order_id, status, amount, currency)
```

Bộ kiểm tra này áp dụng hợp đồng minh họa có phạm vi hẹp: chỉ VND và hai trạng thái đã nêu. Với hợp đồng mở cho nhiều loại tiền hoặc enum có thể mở rộng, cần thay chính sách xử lý tương ứng, không chép nguyên các giới hạn này.

Các trường dư không bị từ chối vì ví dụ cho phép mở rộng response bằng trường mới. Ngược lại, trường quan trọng bị thiếu hoặc kiểu không đúng được coi là lỗi hợp đồng. Không thay bằng một giá trị mặc định có thể khiến nhân viên hiểu nhầm trạng thái hay số tiền.

### 5.2. Adapter HTTP và giới hạn lỗi

```python
class HttpOrderGateway:
    def __init__(self, client: httpx.Client):
        self.client = client

    def get_order(self, order_id: str) -> OrderSummary:
        if not order_id:
            raise ValueError("order_id is required")

        path_id = quote(order_id, safe="")
        try:
            response = self.client.get(
                f"/api/v1/orders/{path_id}",
                headers={"Accept": "application/json"},
            )
        except httpx.TransportError as exc:
            raise OrderUnavailable("Order service transport failure") from exc

        if response.status_code == 404:
            raise OrderNotFound(order_id)
        if response.status_code == 429 or response.status_code >= 500:
            raise OrderUnavailable("Order service could not serve the request")
        if response.status_code != 200:
            raise OrderContractError(
                f"Unexpected HTTP status: {response.status_code}"
            )

        media_type = response.headers.get(
            "content-type", ""
        ).split(";", 1)[0].strip().lower()
        if media_type != "application/json":
            raise OrderContractError("Expected application/json")

        try:
            payload = response.json()
        except ValueError as exc:
            raise OrderContractError("Invalid JSON response") from exc

        return decode_order(payload, expected_id=order_id)
```

Ở đây:

- Lỗi transport và dịch vụ tạm không phục vụ được không bị biến thành `OrderNotFound`.
- Những mã ngoài hợp đồng, bao gồm lỗi xác thực nếu bất ngờ xuất hiện, được đưa ra ngoài dưới dạng lỗi tích hợp. Hệ thống thật nên phân loại riêng lỗi xác thực/phân quyền để vận hành xử lý đúng, nhưng không được thử lại chúng như lỗi mạng.
- `429` được phân loại là chưa phục vụ được, không có nghĩa client sẽ tự động thử lại. Chính sách thử lại cần xét chỉ dẫn như `Retry-After` và ngân sách thời gian còn lại.
- Thông báo nội bộ không được tự động trả nguyên trạng cho người dùng cuối. API Python cần ánh xạ lỗi sang phản hồi theo hợp đồng riêng của nó.

Ví dụ giả định API thật dùng đúng `application/json`. Nếu hợp đồng dùng một media type khác, adapter phải kiểm tra loại đã công bố.

### 5.3. Fixture thành công và kiểm tra không tìm thấy

```python
def fixture_handler(request: httpx.Request) -> httpx.Response:
    assert request.method == "GET"
    assert request.headers["accept"] == "application/json"

    if request.url.path == "/api/v1/orders/ord-demo-001":
        return httpx.Response(
            200,
            json={
                "order_id": "ord-demo-001",
                "status": "CONFIRMED",
                "total_amount": "125000",
                "currency": "VND",
                "future_field": "ignored by this client",
            },
        )

    return httpx.Response(404, json={"code": "ORDER_NOT_FOUND"})


with httpx.Client(
    base_url="https://orders.mock",
    transport=httpx.MockTransport(fixture_handler),
    timeout=httpx.Timeout(2.0, connect=0.3),
    follow_redirects=False,
) as client:
    gateway = HttpOrderGateway(client)

    order = gateway.get_order("ord-demo-001")
    assert order.total_amount == Decimal("125000")
    assert order.status == "CONFIRMED"
    print(f"{order.order_id}: {order.status}, {order.total_amount} {order.currency}")

    try:
        gateway.get_order("ord-missing")
    except OrderNotFound:
        print("Missing order handled separately")
    else:
        raise AssertionError("Expected OrderNotFound")
```

Để tự chạy sản phẩm mẫu, lưu nối tiếp ba khối Python ở mục 5.1–5.3 thành `boundary_demo.py` trong môi trường học tập đã cài `httpx`, rồi chạy `python boundary_demo.py`. Kết quả mong đợi là hai dòng sau; các `assert` phải đi qua mà không phát sinh lỗi:

```text
ord-demo-001: CONFIRMED, 125000 VND
Missing order handled separately
```

**Phân tích thiết kế:**

1. `OrderSummary` dùng kiểu nội bộ và `Decimal` để luồng hỗ trợ không phụ thuộc đối tượng HTTP hay phép tính tiền bằng `float`.
2. `decode_order` từ chối trường bắt buộc sai nhưng bỏ qua `future_field`, vì hợp đồng minh họa cho phép thêm trường mà không phá client cũ.
3. `HttpOrderGateway` tách không tìm thấy, tạm không phục vụ được và lỗi hợp đồng, nhờ đó phía gọi không báo sai “đơn không tồn tại” khi dịch vụ lỗi.
4. Tiêm `httpx.Client` từ ngoài vào cho phép thay transport bằng fixture mà vẫn đi qua đường dựng request và giải mã thật của adapter. Nhánh `ord-missing` kiểm chứng cách xử lý ngoại lệ ngay trong cùng luồng gọi.

Tên miền trong ví dụ chỉ là nhãn cho transport giả; nó không cần tồn tại. Không bỏ `MockTransport` rồi trỏ mã học tập vào một dịch vụ thật.

Cấu hình timeout của HTTPX áp dụng cho các giai đoạn như connect và read, không phải một deadline tổng thể duy nhất bao trùm toàn bộ use case. Ứng dụng có nhiều lời gọi nối tiếp cần quản lý thêm ngân sách thời gian chung. Ví dụ đồng bộ phù hợp cho CLI, worker đồng bộ hoặc ngữ cảnh xử lý đồng bộ; trong luồng ASGI bất đồng bộ, dùng client bất đồng bộ phù hợp, tránh chặn event loop bằng lời gọi đồng bộ này.

Trong ứng dụng thật, quản lý vòng đời client theo tiến trình hoặc worker để tận dụng connection pool, rồi đóng khi shutdown. Không chia sẻ tùy tiện client đã khởi tạo trước khi fork sang các tiến trình con.

## 6. Nếu hợp đồng sẵn có là gRPC

Giả sử dịch vụ chỉ công bố hợp đồng dạng sau. Đây là ví dụ thay thế cho HTTP, không phải hướng dẫn tự thêm một API thứ hai vào dịch vụ đang có.

```proto
syntax = "proto3";

package demo.orders.v1;

service OrderQuery {
  rpc GetOrder(GetOrderRequest) returns (GetOrderReply);
}

message GetOrderRequest {
  string order_id = 1;
}

message GetOrderReply {
  string order_id = 1;
  string status = 2;
  string total_amount = 3;
  string currency = 4;
}
```

Client Python được sinh từ đúng `.proto` được phê duyệt. Tên file Python sinh ra phụ thuộc vào đường dẫn và tên file hợp đồng, không chỉ phụ thuộc vào `package` trong proto. Đội dự án cần quản lý phiên bản của bộ sinh mã và runtime tương thích, rồi đóng gói các module sinh mã cùng ứng dụng hoặc thành gói hợp đồng nội bộ.

Các chuỗi trong message vẫn cần ngữ nghĩa nghiệp vụ. Chỉ vì `total_amount` là `string` trong proto không có nghĩa nó chắc chắn là số hợp lệ. Có thể dùng lại quy tắc chuyển đổi sang `OrderSummary`, nhưng không được giả định mọi hợp đồng gRPC ngoài thực tế có cùng kiểu trường như ví dụ.

### 6.1. Adapter nhận stub và factory từ bên ngoài

Đoạn minh họa sau dùng `grpcio`, `unittest.mock` và các định nghĩa Python ở mục 5.1. Stub được thay bằng mock; không mở channel và không gọi server.

```python
from types import SimpleNamespace
from unittest.mock import Mock

import grpc


class GrpcOrderGateway:
    def __init__(self, stub, request_factory):
        self.stub = stub
        self.request_factory = request_factory

    def get_order(self, order_id: str) -> OrderSummary:
        if not order_id:
            raise ValueError("order_id is required")

        request = self.request_factory(order_id=order_id)
        try:
            reply = self.stub.GetOrder(request, timeout=1.0)
        except grpc.RpcError as exc:
            code = exc.code()
            if code == grpc.StatusCode.NOT_FOUND:
                raise OrderNotFound(order_id) from exc
            if code in {
                grpc.StatusCode.UNAVAILABLE,
                grpc.StatusCode.DEADLINE_EXCEEDED,
            }:
                raise OrderUnavailable("Order RPC unavailable") from exc
            raise OrderContractError(
                f"Unexpected RPC status: {code}"
            ) from exc

        payload = {
            "order_id": reply.order_id,
            "status": reply.status,
            "total_amount": reply.total_amount,
            "currency": reply.currency,
        }
        return decode_order(payload, expected_id=order_id)


fake_stub = Mock()
fake_stub.GetOrder.return_value = SimpleNamespace(
    order_id="ord-demo-001",
    status="CONFIRMED",
    total_amount="125000",
    currency="VND",
)

gateway = GrpcOrderGateway(
    stub=fake_stub,
    request_factory=SimpleNamespace,
)
order = gateway.get_order("ord-demo-001")

assert order.total_amount == Decimal("125000")
sent_request = fake_stub.GetOrder.call_args.args[0]
assert sent_request.order_id == "ord-demo-001"
assert fake_stub.GetOrder.call_args.kwargs["timeout"] == 1.0
```

Ở composition root của ứng dụng thật, thay `SimpleNamespace` bằng lớp `GetOrderRequest` sinh từ hợp đồng và thay mock bằng generated stub được tạo trên channel đã cấu hình. Channel, TLS, credentials và địa chỉ dịch vụ thuộc cấu hình triển khai, không thuộc use case xử lý hỗ trợ.

Mock trên giúp kiểm tra lớp chuyển đổi và deadline được truyền vào, nhưng không chứng minh:

- Mã sinh của client tương thích với server.
- Proxy, TLS, cơ chế xác thực và routing đang hoạt động.
- Server thực hiện đúng ý nghĩa nghiệp vụ.
- Các lỗi được trả đúng như hợp đồng.

Những điểm đó cần kiểm thử hợp đồng và kiểm thử tích hợp với server giả phù hợp hoặc môi trường thử nghiệm đã được cho phép.

### 6.2. Lỗi và sự hiện diện của trường không giống JSON

gRPC có hệ thống status riêng. Đừng ánh xạ mã HTTP bằng cách so số với gRPC status. Một HTTP response thành công ở lớp truyền tải không đủ để kết luận RPC thành công; phải để thư viện gRPC giải thích kết quả RPC.

Với proto3, scalar không khai báo cơ chế theo dõi presence có thể nhận giá trị mặc định, chẳng hạn chuỗi rỗng. “Không được gửi” và “gửi chuỗi rỗng” không phải lúc nào cũng phân biệt được trên kiểu trường đó. Nếu nghiệp vụ cần phân biệt, hợp đồng phải dùng cơ chế thích hợp như trường `optional`, `oneof` hoặc kiểu message phù hợp. Không áp đặt quy tắc `null` của JSON lên protobuf.

## 7. Những quy tắc vận hành phải giữ nguyên dù chọn giao thức nào

### 7.1. Timeout, deadline và kết quả chưa biết

Mọi lời gọi ra ngoài cần có giới hạn chờ phù hợp với toàn bộ yêu cầu của người dùng. Ví dụ nếu một use case chỉ được chờ một khoảng ngắn, không đặt mỗi lời gọi con một timeout dài rồi ghép nhiều lời gọi nối tiếp.

Với thao tác ghi, timeout chỉ cho biết client chưa nhận được kết quả đúng hạn. Server có thể đã hoàn thành thay đổi. Hủy lời gọi hoặc quá deadline cũng không tự hoàn tác transaction nghiệp vụ đã commit.

Nếu yêu cầu hủy đơn bị timeout:

1. Không báo chắc chắn “hủy thất bại”.
2. Kiểm tra lại kết quả qua định danh thao tác hoặc trạng thái đơn theo cơ chế hợp đồng hỗ trợ.
3. Chỉ gửi lại khi hiểu rõ tính idempotent của thao tác và chính sách trùng lặp.

Không tự thêm một header `Idempotency-Key` rồi coi như đã an toàn. Server phải hỗ trợ và công bố ngữ nghĩa của khóa, phạm vi áp dụng, thời hạn lưu và hành vi khi cùng khóa nhưng khác payload.

### 7.2. Retry phải có điều kiện

Chỉ retry các lỗi tạm thời được cho phép, với số lần hữu hạn, backoff và giới hạn tổng thời gian. Thao tác đọc thường dễ thử lại hơn thao tác tạo hoặc thay đổi tài nguyên, nhưng vẫn phải xét giới hạn lưu lượng và chi phí phía server.

Không retry hàng loạt lỗi xác thực, lỗi dữ liệu hoặc từ chối nghiệp vụ. Tránh nhiều tầng cùng tự retry: thư viện, adapter, API gateway và job runner có thể nhân số lần gọi lên ngoài dự kiến. Khi dịch vụ chậm kéo dài, cần giới hạn số lời gọi đồng thời và có cách giảm tải, không chỉ kéo dài timeout.

### 7.3. Theo dõi và bảo vệ dữ liệu

Ghi nhận tên thao tác, thời lượng, kết quả, số lần thử và định danh theo dõi theo chuẩn hệ thống. Không dùng `order_id` làm nhãn metric có số lượng giá trị không giới hạn; định danh chi tiết phù hợp hơn với log có kiểm soát truy cập.

Ở môi trường triển khai thật:

- Dùng kênh truyền được bảo vệ và cơ chế danh tính được hai phía thống nhất.
- Dịch vụ sở hữu dữ liệu vẫn phải phân quyền cho thao tác.
- Không ghi token, cookie hoặc toàn bộ nội dung chứa dữ liệu cá nhân vào log.
- Không tin một header danh tính tùy ý do client cuối gửi lên.
- Không đưa thông tin xác thực thật vào fixture, mã nguồn hoặc gói ứng dụng.

Những biện pháp này thuộc cả HTTP JSON lẫn gRPC, không phải lý do mặc định để chọn riêng một giao thức.

## 8. Giữ hợp đồng tương thích khi hai phía phát hành độc lập

Python và Java thường không triển khai đồng thời. Bản client cũ phải hoạt động với server mới trong khoảng thời gian chuyển tiếp đã thống nhất.

### Với HTTP JSON

- Bổ sung trường thường dễ tương thích nếu client cũ bỏ qua trường dư.
- Thay kiểu từ chuỗi tiền sang số, đổi đơn vị hoặc thay ý nghĩa trạng thái có thể phá client dù tên trường không đổi.
- Thêm trường request bắt buộc sẽ làm client cũ không gửi được dữ liệu hợp lệ.
- Nếu cần thay đổi phá vỡ tương thích, dùng chiến lược phiên bản và thời gian hỗ trợ chuyển tiếp rõ ràng.

### Với protobuf/gRPC

- Số hiệu field là một phần của hợp đồng wire; không đổi hoặc tái sử dụng tùy tiện.
- Khi xóa field, dự phòng bằng `reserved` cho số hiệu và tên để tránh dùng lại.
- Thêm field không đồng nghĩa mọi thay đổi nghiệp vụ đều tương thích; client cũ không biết cách sử dụng field mới.
- Thay tên service/method hoặc đường dẫn RPC có thể phá cách client gọi.
- Nếu dùng enum, quy định cách xử lý giá trị chưa biết. Đừng giả định client chỉ nhận các giá trị mà mã của nó đang đặt tên.

Một thay đổi có thể an toàn về giải mã nhưng sai về nghiệp vụ. Ví dụ server thêm trạng thái `SHIPPING` mà client cũ coi mọi trạng thái ngoài `CANCELLED` là được hủy sẽ gây hiểu nhầm. Kiểm thử hợp đồng cần bao gồm tình huống tương thích về ý nghĩa, không chỉ kiểm tra có đọc được message hay không.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Python đọc hoặc ghi thẳng bảng đơn hàng để né API | Phụ thuộc schema nội bộ; ghi trực tiếp có thể bỏ qua bất biến nghiệp vụ của Spring | Gọi hợp đồng do Order Service công bố; Python chỉ lưu dữ liệu hỗ trợ và `order_id` tham chiếu |
| Python cho phép hủy chỉ dựa vào trạng thái vừa đọc | Quy tắc bị sao chép và trạng thái có thể đã đổi trước lúc ghi | Chỉ dùng trạng thái để gợi ý giao diện; để Order Service kiểm tra lại điều kiện khi nhận yêu cầu hủy |
| Dùng gRPC stub gọi một Spring controller JSON vì cả hai chạy qua HTTP/2 | Nhầm giao thức truyền tải với hợp đồng RPC; không có service/method gRPC tương ứng | Xác nhận endpoint được công bố; dùng HTTP client cho hợp đồng HTTP hoặc generated stub cho đúng `.proto` |
| Chuyển `total_amount` sang `float` hoặc tự hiểu là đơn vị nhỏ nhất | Sai độ chính xác hoặc sai đơn vị khiến hiển thị/tính toán tiền sai | Với hợp đồng mẫu, dùng `Decimal` từ chuỗi, kiểm tra hữu hạn và không âm; giữ `currency` đi cùng số tiền |
| Bắt mọi exception rồi trả “không tìm thấy đơn” | Che lấp lỗi mạng, lỗi quyền truy cập và vi phạm hợp đồng thành kết quả nghiệp vụ giả | Chỉ ánh xạ `404`/`NOT_FOUND` theo hợp đồng thành `OrderNotFound`; tách lỗi tạm thời và lỗi tích hợp khác |
| Gửi lại thao tác hủy ngay khi timeout | Không biết lần đầu đã commit hay chưa; có thể tạo tác dụng phụ lặp | Giữ trạng thái kết quả chưa biết, tra cứu kết quả theo cơ chế được hỗ trợ; chỉ retry khi có ngữ nghĩa idempotency rõ ràng |
| Xóa field protobuf rồi dùng lại số hiệu cho dữ liệu mới | Client cũ có thể giải mã dữ liệu mới theo nghĩa cũ dù cùng kiểu wire | `reserved` số hiệu và tên đã xóa; dùng số mới, đồng thời lập kế hoạch chuyển tiếp cho client cũ |

## Bài thực hành

Mọi bài dùng dữ kiện giả và fixture/mock trong tiến trình; không cần truy cập dịch vụ hay cơ sở dữ liệu thật.

### Bài 1. Lập ma trận trách nhiệm

Support App Python sở hữu ghi chú hỗ trợ; Order Service Spring sở hữu đơn hàng. Có sáu việc: kiểm tra lý do hủy không rỗng ở giao diện, quyết định đơn đang giao có được hủy không, ghi trạng thái đơn, lưu ghi chú hỗ trợ, chuyển chuỗi tiền từ API thành `Decimal`, và xác nhận quyền truy cập đơn tại dịch vụ sở hữu dữ liệu.

**Đầu ra:** Bảng sáu dòng gồm việc, chủ thể thực hiện và lý do. Phân biệt kiểm tra sớm trong Python với quyết định có thẩm quyền tại Order Service.

### Bài 2. Xây ma trận fixture cho HTTP adapter

Một adapter đọc `ord-test` theo đúng hợp đồng ở mục 2.1. Payload hợp lệ là `{"order_id":"ord-test","status":"CONFIRMED","total_amount":"125000","currency":"VND"}`. Mỗi ca dưới đây là một lần gọi độc lập, dùng `MockTransport` và không retry:

1. `200 application/json`, payload hợp lệ thêm `channel: "support"`.
2. `404 application/json`, body `{"code":"ORDER_NOT_FOUND"}`.
3. `503 application/json`, body `{"code":"TEMPORARY"}`.
4. `200 application/json`, payload hợp lệ nhưng đổi `total_amount` thành chuỗi `"NaN"`.
5. `200 application/json`, payload hợp lệ nhưng đổi `total_amount` thành số JSON `125000`.
6. `200 application/json`, payload hợp lệ nhưng bỏ `currency`.
7. `200 text/html`, body `<p>Maintenance</p>`.

**Đầu ra:** Bảng bảy kết quả mong đợi với kiểu trả về/exception và lý do; viết ít nhất hai kiểm tra bằng fixture cho một ca thành công và một ca lỗi hợp đồng. Dùng adapter mục 5 nhưng cấp client giả riêng, không mở kết nối mạng.

### Bài 3. Rà soát thay đổi protobuf

Hợp đồng v1 có `string total_amount = 3;` và `string currency = 4;`; tiền là chuỗi thập phân theo đơn vị tiền tệ. Bản đề xuất v2 muốn xóa `total_amount`, dùng lại số 3 cho `string warehouse_code`, thêm `int64 total_minor = 5;` và bổ sung `string cancellation_reason = 6;`. Nghiệp vụ mới cần phân biệt “chưa gửi lý do” với “đã gửi lý do rỗng”; client v1 vẫn hoạt động trong giai đoạn chuyển tiếp.

**Đầu ra:** Ghi bốn nhận xét: rủi ro tái sử dụng số hiệu; cách di chuyển dữ liệu tiền mà không phá client v1; cách biểu diễn presence của lý do; và kiểm thử tương thích cần có. Không tự chọn hệ số chuyển tiền khi hợp đồng chưa nêu đơn vị nhỏ nhất của từng tiền tệ.

### Bài 4. Chốt phương án tích hợp và xử lý kết quả chưa biết

Một nhóm chuẩn bị phát hành Support App viết bằng Python. Order Service viết bằng Spring đang có:

- HTTP JSON v1 cho thao tác đọc đơn và yêu cầu hủy đơn.
- Hợp đồng số tiền là chuỗi thập phân kèm mã tiền tệ.
- Quy định chỉ Order Service quyết định đơn có được hủy không.
- Chưa công bố gRPC; chưa có số đo cho thấy HTTP là nút thắt.
- Cơ chế chống gửi trùng cho thao tác hủy chưa được mô tả.

Nhóm Python muốn đọc thẳng bảng đơn hàng cho nhanh, kiểm tra điều kiện hủy bằng mã Python, rồi tự động gửi lại yêu cầu hủy ba lần nếu timeout.

**Đầu ra:** Một bản quyết định gồm năm ý:

1. Phần nào của đề xuất đi qua ranh giới sở hữu?
2. Chọn giao thức nào cho lần tích hợp đầu và vì sao?
3. Khi timeout sau yêu cầu hủy, có thể khẳng định điều gì?
4. Cần làm rõ điều gì trước khi tự động thử lại?
5. Fixture nào giúp kiểm tra adapter trước khi kết nối môi trường thử nghiệm?

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Ma trận trách nhiệm:

| Việc | Chủ thể | Lý do |
|---|---|---|
| Kiểm tra lý do không rỗng ở giao diện | Python | Phản hồi sớm; không thay thế xác thực đầu vào tại server |
| Quyết định đơn đang giao có được hủy | Order Service | Dịch vụ này sở hữu quy tắc và trạng thái hiện thời |
| Ghi trạng thái đơn | Order Service | Phải giữ bất biến và transaction nội bộ của đơn hàng |
| Lưu ghi chú hỗ trợ | Python | Ghi chú thuộc miền hỗ trợ đã xác định |
| Chuyển chuỗi tiền thành `Decimal` | Adapter Python | Chuyển biểu diễn bên ngoài sang kiểu nội bộ, không đổi đơn vị tiền |
| Xác nhận quyền truy cập đơn | Order Service | Quyền truy cập phải được thực thi ở phía sở hữu dữ liệu, không chỉ dựa vào giao diện |

**Bài 2.** Kết quả mong đợi:

| Ca | Kết quả | Vì sao |
|---|---|---|
| 1 | `OrderSummary`, tiền `Decimal("125000")` | Trường dư được phép, các trường bắt buộc hợp lệ |
| 2 | `OrderNotFound` | `404` có nghĩa không tìm thấy trong hợp đồng mẫu |
| 3 | `OrderUnavailable` | `503` là nhóm tạm không phục vụ được, không phải đơn không tồn tại |
| 4 | `OrderContractError` | `NaN` không phải số tiền hữu hạn |
| 5 | `OrderContractError` | Số JSON không đúng kiểu chuỗi thập phân được công bố |
| 6 | `OrderContractError` | Thiếu mã tiền tệ bắt buộc, không được tự mặc định |
| 7 | `OrderContractError` | Media type không phải JSON, dù HTTP status là `200` |

Hai kiểm tra có thể đặt cuối file chứa các định nghĩa ở mục 5; chỉ cần `httpx`, không cần server hay framework kiểm thử:

```python
valid_payload = {
    "order_id": "ord-test",
    "status": "CONFIRMED",
    "total_amount": "125000",
    "currency": "VND",
}


def check_fixture(payload, expected_error=None):
    def handler(request):
        assert request.method == "GET"
        assert request.url.path == "/api/v1/orders/ord-test"
        return httpx.Response(200, json=payload)

    with httpx.Client(
        base_url="https://orders.mock",
        transport=httpx.MockTransport(handler),
        timeout=1.0,
    ) as client:
        gateway = HttpOrderGateway(client)
        if expected_error is None:
            result = gateway.get_order("ord-test")
            assert result.total_amount == Decimal("125000")
        else:
            try:
                gateway.get_order("ord-test")
            except expected_error:
                pass
            else:
                raise AssertionError("Expected contract rejection")


check_fixture({**valid_payload, "channel": "support"})
check_fixture({**valid_payload, "total_amount": "NaN"}, OrderContractError)
```

**Bài 3.** Bốn nhận xét:

1. Không gán `warehouse_code` vào số 3: cùng kiểu chuỗi khiến client v1 có thể đọc mã kho như số tiền. Dùng số hiệu mới chưa sử dụng cho mã kho; chỉ khi xóa field cũ khỏi schema mới thì `reserved 3;` và `reserved "total_amount";` để ngăn tái sử dụng.
2. Trong giai đoạn còn client v1, giữ field 3 và ý nghĩa cũ, có thể thêm field 5 nhưng phải định nghĩa đơn vị, phạm vi và quy tắc chuyển đổi trước. Gửi nhất quán cả hai biểu diễn theo hợp đồng chuyển tiếp; chỉ ngừng field cũ khi kết thúc hỗ trợ v1. Thêm field mới không tự làm client cũ biết cách đọc nó.
3. Dùng cơ chế presence như `optional string cancellation_reason = 6;` trong proto3 với toolchain hỗ trợ; adapter kiểm tra presence trước khi lấy giá trị. Như vậy không gửi và gửi chuỗi rỗng có thể được phân biệt.
4. Kiểm tra client v1 với server v2 vẫn nhận field 3 đúng nghĩa, client v2 xử lý server v1 chưa có field mới, hai biểu diễn tiền nhất quán, và lý do phân biệt được vắng mặt/rỗng/có nội dung. Fixture kiểm chứng chuyển đổi; kiểm thử hợp đồng với mã sinh còn kiểm chứng serialization.

**Bài 4.** Bản quyết định:

1. Đọc cơ sở dữ liệu vận hành để né hợp đồng và sao chép quyết định hủy sang Python đều làm mờ ranh giới. Python có thể kiểm tra đầu vào và hiển thị thông tin; quyết định thay đổi đơn vẫn thuộc Order Service.
2. Dùng HTTP JSON v1 đã được hỗ trợ. Chưa có cơ sở để thêm gRPC hoặc xây cổng chuyển đổi.
3. Chỉ biết client chưa có kết quả đúng hạn. Thay đổi phía server có thể đã xảy ra; cần cơ chế kiểm tra kết quả trước khi kết luận.
4. Làm rõ tính idempotent, khóa chống trùng nếu được hỗ trợ, cách tra cứu kết quả, các lỗi được retry và ngân sách thời gian. Không tự động gửi lại thao tác ghi chỉ vì bắt được exception timeout.
5. Tối thiểu có phản hồi thành công, không tìm thấy, lỗi tạm thời, JSON sai kiểu, thiếu trường bắt buộc, số tiền không hợp lệ và trường mới chưa biết. Tách kiểm tra adapter khỏi kiểm tra kết nối thật.

</details>

## Câu hỏi tự kiểm tra

1. Một dịch vụ dùng Spring và HTTP/2 có mặc nhiên nhận được lời gọi từ gRPC stub không? Vì sao?
2. Vì sao rollback transaction ORM Python không bảo đảm thao tác đã commit bên Spring cũng bị hoàn tác?
3. Với scalar chuỗi proto3 không theo dõi presence, có luôn phân biệt được trường không được gửi với chuỗi rỗng không?
4. Nếu tên và kiểu trường số tiền không đổi nhưng đơn vị đổi, hợp đồng có chắc tương thích không?
5. Một kiểm thử dùng mock gRPC thành công chứng minh được điều gì và chưa chứng minh điều gì?
6. Vì sao adapter có thể bỏ qua trường JSON mới nhưng vẫn từ chối một trạng thái đơn chưa biết trong ví dụ này?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không.** HTTP/2 chỉ là một phần nền truyền tải; cần có service/method và hợp đồng gRPC thực sự được công bố. Spring controller JSON không tự trở thành gRPC server.
2. Transaction đó chỉ quản lý tài nguyên trong phạm vi của nó. Hai tiến trình không tự có transaction chung; muốn phối hợp nhiều bước phải có quy trình kiểm tra kết quả hoặc bù trừ được thiết kế rõ.
3. **Không.** Scalar dùng implicit presence có thể trả giá trị mặc định rỗng cho cả hai trường hợp. Dùng `optional`, `oneof` hoặc message phù hợp khi nghiệp vụ cần phân biệt.
4. **Không.** Giải mã vẫn có thể thành công nhưng giá trị mang nghĩa khác; cần giữ ngữ nghĩa đơn vị hoặc có chuyển tiếp/phiên bản rõ ràng để tránh sai tiền.
5. Mock chứng minh cách adapter dựng request, truyền timeout và chuyển đổi reply giả theo các ca đã kiểm tra. Nó chưa chứng minh mã sinh tương thích, TLS/routing/xác thực hoạt động hay server tuân thủ nghiệp vụ thật.
6. Hợp đồng minh họa cho phép thêm trường dư, nhưng giới hạn `status` ở hai giá trị. Bỏ qua trường không dùng không làm mất nghĩa hiện có; đoán nghĩa trạng thái mới có thể dẫn tới quyết định sai, nên cần chính sách enum theo hợp đồng.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ chủ sở hữu quyết định hủy, quyền ghi đơn hàng và kho ghi chú; không có đường truy cập tắt vào cơ sở dữ liệu vận hành của dịch vụ khác.
- [ ] Đối chiếu thao tác cần gọi với endpoint HTTP hoặc service/method gRPC thực sự được công bố và ghi lý do chọn giao thức.
- [ ] Chốt kiểu, đơn vị tiền, múi giờ nếu có, trường bắt buộc, presence và chính sách với trường dư/enum mới.
- [ ] Gom chuyển đổi request/response và lỗi vào adapter; use case không phụ thuộc trực tiếp HTTP response hay protobuf message.
- [ ] Cấu hình timeout/deadline cho từng lời gọi và kiểm tra tổng ngân sách thời gian của use case; không coi timeout HTTPX là deadline tổng thể.
- [ ] Kiểm tra phân loại không tìm thấy, lỗi tạm thời, xác thực/phân quyền và lỗi hợp đồng; không retry lỗi quyền hay lỗi dữ liệu như lỗi mạng.
- [ ] Với thao tác ghi có timeout, có trạng thái kết quả chưa biết và cách tra cứu; chưa bật retry khi chưa rõ idempotency/chống trùng phía server.
- [ ] Fixture bao phủ thành công, không tìm thấy, dịch vụ lỗi, tiền sai, thiếu trường và trường dư; ghi rõ giới hạn của mock so với kiểm thử hợp đồng/tích hợp.
- [ ] Khi đổi hợp đồng, kiểm tra client cũ với server mới và chiều cần hỗ trợ ngược lại; không tái sử dụng số field protobuf đã xóa, quản lý bộ sinh mã/runtime tương thích.
- [ ] Client/channel có vòng đời và kiểu đồng bộ/bất đồng bộ phù hợp; cấu hình triển khai bảo vệ kênh truyền và danh tính, log không chứa credentials hay toàn bộ dữ liệu cá nhân.

## Tổng kết

Lựa chọn đúng giúp ứng dụng Python dùng được năng lực của Java hoặc Spring mà không sao chép quyền sở hữu dữ liệu và quy tắc. Hợp đồng sẵn có là điểm xuất phát; giao thức, lớp chuyển đổi và chính sách vận hành phải cùng bảo toàn ý nghĩa đó.

## Tài liệu tham khảo

- [Spring Framework Reference](https://docs.spring.io/spring-framework/reference/): Tra phần Web MVC và REST controller để xác định cách Spring công bố HTTP endpoint; việc dùng Spring không tự xác nhận hỗ trợ gRPC.
- [HTTPX Documentation](https://www.python-httpx.org/): Tra Clients, Timeouts và Transports để quản lý client, phân biệt giới hạn chờ theo giai đoạn và dùng `MockTransport` trong kiểm thử.
- [gRPC Documentation](https://grpc.io/docs/): Tra hướng dẫn Python, Deadlines và Status Codes để dùng generated stub và diễn giải lỗi RPC đúng ngữ nghĩa.
- [Protocol Buffers Documentation](https://protobuf.dev/): Tra hướng dẫn ngôn ngữ proto3, Field Presence và Updating a Message Type để quản lý presence, số hiệu field và tương thích hợp đồng.
- [OpenAPI Specification](https://spec.openapis.org/): Tra mô tả operations, parameters, request bodies, responses và schemas để đọc hợp đồng HTTP JSON đã được công bố.
