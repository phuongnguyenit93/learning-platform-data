# Quản lý phiên bản API và thay đổi hợp đồng tương thích

> **Trọng tâm bài học:** Đánh giá thay đổi hợp đồng theo cả yêu cầu, phản hồi và ý nghĩa nghiệp vụ, thay vì chỉ nhìn mã HTTP hoặc số phiên bản. **Nguyên tắc cốt lõi:** Giữ hành vi đã cam kết cho khách hàng cũ; khi không thể giữ, cung cấp hợp đồng mới cùng kế hoạch kiểm thử, chuyển dữ liệu và ngừng hỗ trợ có kiểm soát.

## Mục tiêu học tập

- Phân loại thay đổi kiểu dữ liệu, trường bắt buộc, mặc định và enum theo hướng yêu cầu hoặc phản hồi.
- Chọn cơ chế định danh phiên bản và xác định cách xử lý phiên bản mặc định, không hỗ trợ và khóa cache.
- Xây dựng hai bộ chuyển đổi Python phục vụ v1 và v2 từ cùng một mô hình miền mà không làm sai đơn vị tiền.
- Thiết kế kiểm thử bảo vệ hợp đồng cũ, bao gồm dữ liệu thiếu, `null`, lỗi và thay đổi hành vi.
- Lập kế hoạch mở rộng, di chuyển, thu hẹp dữ liệu và xác định điều kiện ngừng một phiên bản API.

Một API có thể tiếp tục trả HTTP `200` nhưng vẫn làm ứng dụng khách ngừng hoạt động: trường giá chuyển từ số nguyên sang chuỗi, danh sách đổi cách sắp xếp, hoặc một thao tác trước đây hoàn tất ngay nay chỉ mới được đưa vào hàng đợi. Vì vậy, quản lý phiên bản không chỉ là thêm `/v2` vào đường dẫn. Mục tiêu là cho phép dịch vụ phát triển mà các bên sử dụng có thời gian và thông tin để chuyển đổi an toàn.

Trong ứng dụng Python, vấn đề này xuất hiện ở dịch vụ web WSGI hoặc ASGI, API cho ứng dụng di động, công cụ CLI gọi máy chủ và các tích hợp giữa dịch vụ. Bài học tập trung vào hợp đồng HTTP/JSON, nhưng cách suy nghĩ cũng hữu ích khi thay đổi thông điệp tác vụ nền hoặc webhook.

## 1. Hợp đồng API gồm những gì?

Hợp đồng là những điều bên cung cấp cam kết và bên sử dụng có thể dựa vào. Tệp mô tả OpenAPI là một phần của hợp đồng, không phải toàn bộ hợp đồng.

| Thành phần | Ví dụ điều khách hàng đang dựa vào |
|---|---|
| Địa chỉ và phương thức | `GET /v1/orders/{order_id}` chỉ đọc, không tạo đơn |
| Yêu cầu đầu vào | `quantity` là số nguyên dương, `sku` bắt buộc |
| Biểu diễn dữ liệu | `total_vnd` là số nguyên, đơn vị đồng Việt Nam |
| Sự hiện diện của trường | `delivery_note` bị thiếu khác với có giá trị `null` |
| Phản hồi và lỗi | Tạo thành công trả `201`; mã lỗi ứng dụng có ý nghĩa ổn định |
| Header và thương lượng | Kiểu nội dung, cache, lựa chọn phiên bản |
| Xác thực, phân quyền | Token cần phạm vi nào để đọc đơn |
| Hành vi | Gọi lại cùng khóa idempotency có tạo đơn thứ hai không? |
| Danh sách | Cấu trúc trang, thứ tự mặc định, ý nghĩa cursor |
| Quy tắc nghiệp vụ | Giá đã bao gồm thuế chưa; thời điểm đơn được coi là thanh toán |
| Giới hạn công bố | Kích thước trang tối đa, quota và quy tắc thử lại |

Một cải tiến hiệu năng nội bộ không nhất thiết thay đổi hợp đồng. Ngược lại, thay đổi timeout, giới hạn tải hoặc độ trễ hoàn tất đã cam kết có thể ảnh hưởng trực tiếp đến khách hàng. Cần xác định điều nào được bảo đảm và điều nào chỉ là hành vi tình cờ của bản triển khai hiện tại.

### Hợp đồng không đồng nhất với mô hình cơ sở dữ liệu

Tên cột trong bảng, lớp ORM và đối tượng miền không nên tự động trở thành định dạng phản hồi. Nếu trả trực tiếp toàn bộ đối tượng ORM, một lần thêm cột hoặc đổi quan hệ có thể vô tình đổi API, lộ dữ liệu hoặc làm số lượng truy vấn tăng mạnh.

Tách ba lớp giúp kiểm soát thay đổi:

```mermaid
flowchart TD
    A["Yêu cầu HTTP ghim phiên bản"] --> B["Định tuyến và xác thực"]
    B --> C["Kiểm tra quyền và chuyển đầu vào"]
    C --> D["Dịch vụ miền và dữ liệu chung"]
    D --> E["Kết quả miền"]
    E --> F{"Phiên bản đã chọn?"}
    F -->|v1| G["Bộ chuyển đổi v1"]
    F -->|v2| H["Bộ chuyển đổi v2"]
    G --> I["Phản hồi đúng hợp đồng đã chọn"]
    H --> I
```

Phiên bản công khai bảo vệ người sử dụng; nó không bắt buộc phải tạo một bộ bảng hoặc một ứng dụng Python riêng cho từng phiên bản.

## 2. Tương thích phải xét theo hướng trao đổi

**Tương thích ngược** trong bài học này có nghĩa: một khách hàng đang dùng hợp đồng cũ vẫn hoạt động đúng khi phía máy chủ được nâng cấp trong phạm vi cam kết hỗ trợ. “Không văng lỗi khi phân tích JSON” chưa đủ; giá trị và tác dụng của thao tác cũng phải giữ đúng ý nghĩa.

Có hai hướng khác nhau:

- **Yêu cầu:** khách hàng tạo dữ liệu, máy chủ nhận dữ liệu. Nới một ràng buộc đầu vào thường giữ được yêu cầu cũ; siết ràng buộc có thể loại bỏ yêu cầu từng hợp lệ.
- **Phản hồi:** máy chủ tạo dữ liệu, khách hàng nhận dữ liệu. Máy chủ phải tiếp tục trả những dữ liệu mà khách hàng cũ hiểu được. Thêm giá trị hoặc thay dạng dữ liệu không tự động an toàn.

Một phép kiểm tra khái niệm cho đầu vào là: tập yêu cầu cũ được cam kết chấp nhận phải nằm trong tập yêu cầu mà triển khai mới chấp nhận. Với đầu ra, mọi phản hồi mới có thể đến tay khách hàng cũ phải nằm trong khả năng xử lý đã thỏa thuận của khách hàng đó. Hai kiểm tra này vẫn chưa chứng minh được tương thích về ngữ nghĩa hoặc tác dụng phụ.

### Ví dụ về sự bất đối xứng

Máy chủ đang nhận:

```json
{"sku": "BOOK-01", "quantity": 2}
```

Thêm đầu vào tùy chọn `delivery_note` có thể tương thích nếu khi thiếu trường, máy chủ giữ nguyên hành vi trước đây. Bắt buộc gửi `delivery_note` sẽ phá vỡ khách hàng chưa biết trường này.

Với phản hồi, thêm `tracking_url` có thể an toàn cho khách hàng bỏ qua trường không biết. Nhưng một khách hàng dùng bộ giải mã nghiêm ngặt và từ chối mọi trường lạ sẽ bị lỗi. Chính sách “bỏ qua trường phản hồi chưa biết” phải được công bố và kiểm thử từ đầu, không nên giả định khi đã có nhiều bên tích hợp.

Cũng không nên áp dụng máy móc chính sách bỏ qua trường cho yêu cầu. Nếu khách hàng gửi nhầm `quantitiy` và máy chủ lặng lẽ bỏ qua rồi dùng mặc định, kết quả nghiệp vụ có thể sai. API có thể từ chối trường đầu vào lạ bằng lỗi rõ ràng, miễn là đó là chính sách nhất quán và đã công bố.

## 3. Phân loại thay đổi trước khi triển khai

Bảng dưới đây đưa ra đánh giá mặc định. Khi hợp đồng công bố hoặc khách hàng thực tế có ràng buộc khác, cần đánh giá lại.

| Thay đổi | Đánh giá và điều kiện cần xem xét |
|---|---|
| Thêm endpoint mới | Thường tương thích nếu không tranh chấp đường dẫn hoặc làm đổi định tuyến hiện có |
| Thêm tham số đầu vào tùy chọn | Thường tương thích nếu bỏ qua tham số cho hành vi cũ |
| Thêm trường đầu vào bắt buộc | Phá vỡ yêu cầu cũ |
| Đổi tên hoặc xóa tham số đầu vào | Phá vỡ khách hàng còn gửi tên cũ |
| Siết độ dài tối đa hoặc tập ký tự đầu vào | Phá vỡ các yêu cầu cũ nay bị từ chối |
| Nới một giới hạn đầu vào | Thường tương thích với khách hàng cũ, nhưng cần kiểm tra tác dụng đối với hệ thống nhận dữ liệu tiếp theo |
| Thêm trường phản hồi | Chỉ tương thích khi người nhận chấp nhận trường chưa biết và không có thay đổi ngữ nghĩa liên quan |
| Xóa hoặc đổi tên trường phản hồi | Phá vỡ khách hàng đọc trường cũ |
| Đổi số nguyên thành chuỗi hoặc số thực | Phá vỡ kiểu dữ liệu và có thể cả cách tính toán |
| Cho phép `null` ở phản hồi vốn luôn có giá trị | Có thể làm hỏng mã chưa xử lý `null` |
| Ngừng chấp nhận `null` ở đầu vào | Phá vỡ yêu cầu cũ từng hợp lệ |
| Thêm giá trị enum trong phản hồi | Có thể phá vỡ nhánh xử lý liệt kê đầy đủ hoặc SDK sinh từ schema |
| Thêm giá trị enum được phép ở đầu vào | Thường giữ được yêu cầu cũ, nhưng không được làm đổi nghĩa giá trị cũ |
| Thay đổi mặc định khi thiếu tham số | Có thể phá vỡ hành vi dù schema không đổi |
| Đổi `200` thành `202` để chạy tác vụ nền | Thay đổi điều kiện hoàn tất, thường là thay đổi phá vỡ |
| Đổi cấu trúc lỗi hoặc mã lỗi ứng dụng | Phá vỡ logic xử lý lỗi dựa trên mã và trường cũ |
| Đổi thứ tự danh sách hoặc cách phân trang | Có thể gây bỏ sót, trùng dữ liệu và làm cursor cũ mất hiệu lực |
| Yêu cầu thêm quyền truy cập | Phá vỡ các token đang được chấp nhận |
| Đổi đơn vị tiền, múi giờ hoặc ý nghĩa thời điểm | Phá vỡ ngữ nghĩa dù vẫn là cùng kiểu JSON |
| Giảm quota hoặc kích thước trang tối đa | Có thể phá vỡ luồng sử dụng đã được cam kết |

### Ba trường hợp thường bị đánh giá sai

**Thiếu trường và `null` không giống nhau.** Với cập nhật một phần, thiếu `display_name` có thể nghĩa là giữ nguyên, còn `"display_name": null` nghĩa là xóa. Một lớp chuyển đổi tự điền mọi trường thiếu thành `None` có thể xóa dữ liệu ngoài ý muốn. Schema phải mô tả cả việc trường có bắt buộc xuất hiện hay không và có nhận giá trị `null` hay không.

**Enum mới là dữ liệu mới, không chỉ là mô tả mới.** Khách hàng có thể xử lý hai trạng thái `pending`, `paid` bằng nhánh đầy đủ. Nếu máy chủ thêm `refunded`, khách hàng phải biết hiển thị, hạch toán và quyết định tiếp theo ra sao. Thiết kế hỗ trợ giá trị chưa biết có thể giảm lỗi giải mã, nhưng không tự giải quyết ý nghĩa nghiệp vụ. Không ép `refunded` thành `paid` chỉ để tránh đổi phiên bản nếu điều đó làm khách hàng hiểu sai.

**Sửa lỗi cũng có thể phá vỡ khách hàng.** Một phép làm tròn sai đã tồn tại lâu vẫn có thể được khách hàng đưa vào đối soát. Cần sửa lỗi, nhưng phải phân tích ảnh hưởng, thông báo, kiểm thử và có kế hoạch chuyển đổi phù hợp. Không giữ lỗ hổng bảo mật chỉ vì có khách hàng phụ thuộc vào nó; khi buộc phải thay đổi khẩn cấp, ghi rõ ngoại lệ, giảm thiểu tác động và hỗ trợ khách hàng cập nhật.

## 4. Chọn chiến lược định danh phiên bản

Không có một cơ chế duy nhất phù hợp cho mọi API. Chọn một cơ chế chính, ghi rõ hành vi khi không có hoặc không nhận diện được phiên bản và dùng nhất quán.

| Cơ chế | Ví dụ | Điểm mạnh | Chi phí hoặc rủi ro |
|---|---|---|---|
| Đường dẫn | `/v1/orders/42` | Dễ nhìn, định tuyến, ghi log và thử bằng công cụ đơn giản | Đường dẫn tài nguyên đổi giữa các phiên bản; cần duy trì route song song |
| Header riêng | `API-Version: 2` | Giữ đường dẫn tài nguyên ổn định | Dễ bị bỏ sót trong kiểm thử, gateway, log hoặc cấu hình cache |
| Kiểu nội dung được thương lượng | `Accept: application/vnd.shop.v2+json` | Gắn phiên bản với biểu diễn dữ liệu | Tăng độ phức tạp của thương lượng, tài liệu và công cụ |
| Tham số truy vấn | `/orders/42?api_version=2` | Dễ tạo liên kết và thử thủ công | Dễ bị xử lý không đồng nhất trong SDK, cache hoặc các đường dẫn liên kết |
| Phiên bản theo ngày cố định | `API-Version: 2025-01-15` | Có thể ghim hành vi theo một mốc phát hành | Cần quản lý nhiều tập hành vi nếu cho phép quá nhiều mốc |

Các chuỗi header, media type và ngày trong bảng là ví dụ thiết kế, không phải quy tắc bắt buộc cho mọi dịch vụ.

Với một API HTTP công khai quy mô vừa, dùng `/v1`, `/v2` thường là điểm khởi đầu dễ vận hành. Đây là lựa chọn thực dụng cho ví dụ trong bài, không phải điều kiện để một API được coi là REST.

### Quy tắc cần chốt cùng cơ chế phiên bản

1. **Phạm vi phiên bản:** toàn API, một nhóm tài nguyên hay từng biểu diễn? Phiên bản toàn API dễ hiểu hơn; phiên bản quá nhỏ có thể tạo nhiều tổ hợp khó kiểm thử.
2. **Phiên bản mặc định:** với route có phiên bản, có thể yêu cầu khách hàng chỉ rõ phiên bản. Nếu cần mặc định cho API cũ, ghim mặc định đó thay vì tự trỏ sang bản mới nhất.
3. **Phiên bản không hỗ trợ:** trả lỗi rõ ràng theo chính sách đã công bố. Không âm thầm chuyển yêu cầu ghi sang một phiên bản khác. Ví dụ dịch vụ có thể dùng `404` cho route không tồn tại; cơ chế header cần quy định cách phân biệt phiên bản không hợp lệ với phiên bản không hỗ trợ.
4. **Tính nhất quán của liên kết:** URL trang tiếp, liên kết tải tệp và tài nguyên theo dõi tác vụ phải giữ đúng phiên bản hoặc có hợp đồng độc lập được mô tả rõ.
5. **Khóa cache:** nếu phản hồi thay đổi theo header, lớp cache phải phân biệt giá trị header đó. Với cache HTTP, cấu hình `Vary` phù hợp và kiểm tra cả CDN/gateway; không chỉ sửa mã Python. Dữ liệu riêng tư còn cần chính sách cache và phân quyền riêng.

### Tách phiên bản API khỏi phiên bản phát hành

Gói Python của máy chủ có thể phát hành `3.8.2` nhưng vẫn cung cấp `/v1` và `/v2`. Phiên bản gói mô tả vòng đời triển khai; phiên bản API mô tả cam kết với khách hàng. Phiên bản OpenAPI dùng để viết đặc tả cũng không phải phiên bản nghiệp vụ của API.

Nếu tổ chức dùng Semantic Versioning cho hợp đồng, cần định nghĩa thế nào là thay đổi tương thích và phá vỡ. Nhãn “minor” không thể khiến một thay đổi thực tế phá vỡ trở nên an toàn. Không cần mở `/v1.1`, `/v1.2` cho mọi lần thêm endpoint nếu các lần bổ sung vẫn giữ hợp đồng `/v1`.

## 5. Sản phẩm mẫu: thay biểu diễn tổng tiền của đơn hàng

Giả sử API cũ cung cấp:

```http
GET /v1/orders/ord_42
Accept: application/json
```

```json
{
  "order_id": "ord_42",
  "total_vnd": 125000
}
```

Hợp đồng quy định `total_vnd` là số nguyên đồng Việt Nam, không phải chuỗi định dạng hiển thị. Nhóm muốn bản mới biểu diễn tiền bằng đối tượng có đơn vị rõ ràng:

```http
GET /v2/orders/ord_42
Accept: application/json
```

```json
{
  "id": "ord_42",
  "total": {
    "amount_minor": 125000,
    "currency": "VND"
  }
}
```

Ở đây cả tên định danh và cấu trúc tổng tiền đều đổi. Nếu thay trực tiếp phản hồi `/v1`, khách hàng đọc `order_id` hoặc cộng `total_vnd` sẽ hỏng. Cách triển khai là giữ biểu diễn cũ tại `/v1`, bổ sung biểu diễn mới tại `/v2` và chuyển cả hai về cùng mô hình miền.

Trong tình huống này, ứng dụng **vẫn chỉ tạo đơn bằng VND** trong giai đoạn hỗ trợ song song. `amount_minor` có nghĩa là số đơn vị tiền nhỏ nhất mà hợp đồng quy định; với VND trong ví dụ là một đồng. Không dùng số chữ số thập phân của VND cho mọi loại tiền. Nếu sau này cho tạo đơn ngoại tệ, phải thiết kế riêng cách các đơn đó xuất hiện trong API cũ. Không được bỏ mã tiền, giả làm VND, làm tròn hoặc tự quy đổi theo tỷ giá không được thỏa thuận.

### Bộ chuyển đổi thuần Python

Lưu khối Python dưới đây vào `contract_demo.py`, rồi nối tiếp khối `CreateOrder` và khối WSGI ở cuối mục này theo đúng thứ tự. Ba khối tạo thành một chương trình chạy được bằng thư viện chuẩn Python 3.9 trở lên. Phần bộ chuyển đổi không phụ thuộc framework; lớp HTTP minh họa sau đó chỉ phục vụ dữ liệu giả trên máy cá nhân, chưa có cơ sở dữ liệu, xác thực hoặc phân quyền.

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Order:
    order_id: str
    total_minor: int
    currency: str


def order_to_v1(order: Order) -> dict:
    # Bất biến của ví dụ khi v1 còn được hỗ trợ.
    if order.currency != "VND":
        raise ValueError("v1 requires an order denominated in VND")

    return {
        "order_id": order.order_id,
        "total_vnd": order.total_minor,
    }


def order_to_v2(order: Order) -> dict:
    return {
        "id": order.order_id,
        "total": {
            "amount_minor": order.total_minor,
            "currency": order.currency,
        },
    }
```

Các route Python gọi cùng dịch vụ miền, nhưng chọn bộ chuyển đổi khác nhau:

```text
GET /v1/orders/{id} → kiểm tra quyền → lấy đơn → order_to_v1
GET /v2/orders/{id} → kiểm tra quyền → lấy đơn → order_to_v2
```

Không nhân bản toàn bộ logic tính tiền, phân quyền và truy vấn chỉ để đổi vài trường JSON. Đặt lớp chuyển đổi ở biên ứng dụng giúp sửa nghiệp vụ một lần mà vẫn kiểm soát các hợp đồng công khai khác nhau.

Bất biến VND phải được bảo vệ ở luồng tạo dữ liệu, migration và dữ liệu nhập từ hệ thống khác, không chỉ ở hàm serialize. Nếu gặp đơn không thể biểu diễn trong v1, đó là lỗi thiết kế hoặc dữ liệu cần xử lý và cảnh báo vận hành. Không che lỗi bằng cách âm thầm bỏ đơn khỏi danh sách hoặc trả `404` nếu khách hàng thực sự có quyền đọc nó.

### Thêm đầu vào tùy chọn mà vẫn giữ hành vi cũ

Giả sử yêu cầu tạo đơn v1 cho phép thêm `delivery_note`. Giá trị thiếu được hiểu là ghi chú rỗng, đúng với hành vi cũ; `null` không được chấp nhận. Bộ chuyển đổi dưới đây thể hiện rõ chính sách đó:

```python
@dataclass(frozen=True)
class CreateOrder:
    sku: str
    quantity: int
    delivery_note: str


def parse_create_v1(payload: object) -> CreateOrder:
    if not isinstance(payload, dict):
        raise ValueError("request body must be an object")

    allowed = {"sku", "quantity", "delivery_note"}
    if set(payload) - allowed:
        raise ValueError("unknown request field")

    sku = payload.get("sku")
    quantity = payload.get("quantity")
    note = payload.get("delivery_note", "")

    if not isinstance(sku, str) or not sku.strip():
        raise ValueError("sku must be a non-empty string")
    # bool là lớp con của int trong Python, nhưng không phải số lượng hợp lệ.
    if type(quantity) is not int or quantity < 1:
        raise ValueError("quantity must be a positive integer")
    if not isinstance(note, str):
        raise ValueError("delivery_note must be a string")

    return CreateOrder(sku=sku, quantity=quantity, delivery_note=note)
```

Hàm nhận dữ liệu đã được giải mã từ JSON. Lớp HTTP vẫn phải kiểm tra kiểu nội dung, giới hạn kích thước yêu cầu và chuyển lỗi kiểm tra dữ liệu thành cấu trúc lỗi đã công bố. Không trả nguyên stack trace hoặc dựa vào thông điệp của `ValueError` làm mã lỗi ổn định.

Quan trọng hơn, chính sách từ chối trường lạ và các kiểm tra `sku`, `quantity` được giả định là đã có từ trước; thay đổi của lần phát hành này chỉ là chấp nhận thêm `delivery_note`. Nếu trước đây máy chủ chấp nhận số lượng dạng chuỗi hoặc trường lạ, đưa các kiểm tra mới vào cùng lần phát hành sẽ cần một đánh giá tương thích riêng.

### Hoàn tất luồng HTTP đầu-cuối

Dữ liệu đầu vào cố định là đơn `ord_42`, tổng `125000` đồng, mã tiền `VND`. Hai khách hàng gọi hai URL khác nhau nhưng phải đọc cùng một đơn, không tạo hai bản sao dữ liệu. Nối khối sau vào `contract_demo.py`:

```python
import json
from wsgiref.simple_server import make_server


ORDERS = {"ord_42": Order("ord_42", 125000, "VND")}
ADAPTERS = {"v1": order_to_v1, "v2": order_to_v2}


def application(environ, start_response):
    parts = environ.get("PATH_INFO", "").split("/")
    method = environ.get("REQUEST_METHOD", "GET")
    status = "404 Not Found"
    payload = {"code": "route_not_found", "message": "Route not found"}
    extra_headers = []

    if (
        len(parts) == 4
        and parts[0] == ""
        and parts[1] in ADAPTERS
        and parts[2] == "orders"
        and parts[3]
    ):
        if method not in {"GET", "HEAD"}:
            status = "405 Method Not Allowed"
            payload = {"code": "method_not_allowed", "message": "Use GET or HEAD"}
            extra_headers = [("Allow", "GET, HEAD")]
        else:
            order = ORDERS.get(parts[3])
            if order is None:
                payload = {"code": "order_not_found", "message": "Order not found"}
            else:
                try:
                    payload = ADAPTERS[parts[1]](order)
                    status = "200 OK"
                except ValueError:
                    # Bất biến dữ liệu bị vi phạm, không giả làm đơn không tồn tại.
                    status = "500 Internal Server Error"
                    payload = {
                        "code": "representation_unavailable",
                        "message": "Order cannot be represented in this API version",
                    }

    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = [
        ("Content-Type", "application/json; charset=utf-8"),
        ("Content-Length", str(len(body))),
        ("Cache-Control", "no-store"),
    ] + extra_headers
    start_response(status, headers)
    return [] if method == "HEAD" else [body]


if __name__ == "__main__":
    with make_server("127.0.0.1", 8000, application) as server:
        print("Demo listening on port 8000; press Ctrl+C to stop")
        server.serve_forever()
```

Khởi động bằng `python contract_demo.py`; ở terminal khác gửi các yêu cầu sau. Đây là lệnh cho người học chạy trong môi trường cục bộ, không phải kết quả đã đo trên một dịch vụ thật:

```bash
curl -i http://127.0.0.1:8000/v1/orders/ord_42
curl -i http://127.0.0.1:8000/v2/orders/ord_42
curl -i http://127.0.0.1:8000/v1/orders/missing
curl -i http://127.0.0.1:8000/v3/orders/ord_42
```

| Yêu cầu | Status kỳ vọng | JSON kỳ vọng |
|---|---|---|
| Đọc `ord_42` bằng v1 | `200` | `{"order_id":"ord_42","total_vnd":125000}` |
| Đọc `ord_42` bằng v2 | `200` | `{"id":"ord_42","total":{"amount_minor":125000,"currency":"VND"}}` |
| Đọc `missing` bằng v1 | `404` | `{"code":"order_not_found","message":"Order not found"}` |
| Yêu cầu v3 chưa hỗ trợ | `404` | `{"code":"route_not_found","message":"Route not found"}` |

**Phân tích thiết kế:**

1. **Một mô hình, hai biểu diễn:** `ORDERS` là nguồn dữ liệu chung; việc đổi tên trường và thêm cấu trúc tiền chỉ nằm ở adapter. Sửa phép tính nghiệp vụ không phải sửa hai hệ thống độc lập.
2. **Ghim phiên bản bằng route:** bảng `ADAPTERS` chỉ nhận v1 và v2. Yêu cầu v3 không rơi về v2, nhờ đó lỗi cấu hình không bị che bởi một phản hồi sai hợp đồng.
3. **Giữ kiểu và đơn vị:** cả hai phản hồi dùng số nguyên; v1 chỉ biểu diễn được VND. Kiểm tra trong adapter là hàng rào cuối, không thay cho bất biến ở luồng ghi và migration.
4. **Giới hạn môi trường rõ ràng:** `no-store` loại cache khỏi demo để tập trung vào hợp đồng. Máy chủ tham chiếu `wsgiref` không dành cho sản xuất; demo không triển khai endpoint tạo đơn, dù có hàm parser để kiểm thử riêng. Khi đưa vào dịch vụ thật phải bổ sung xác thực, phân quyền, log an toàn và máy chủ phù hợp. Xem [tài liệu chính thức về wsgiref](https://docs.python.org/3/library/wsgiref.html).

**Nhánh biên:** Đơn không tồn tại trả mã lỗi ổn định `order_not_found`; phiên bản không hỗ trợ trả lỗi route, không tự chọn lại phiên bản. Nếu dữ liệu nhập sai chứa ngoại tệ rồi đi qua v1, adapter từ chối và HTTP trả `500` có kiểm soát, không lộ stack trace, không báo giả `404`; vận hành cần ghi nhận và cảnh báo lỗi bất biến bằng cơ chế riêng. Trong giai đoạn v1 còn hỗ trợ, cách xử lý đúng là chặn dữ liệu không tương thích từ nguồn hoặc thống nhất hợp đồng mới, không coi `500` là giải pháp chuyển đổi lâu dài.

## 6. Quản lý thay đổi cơ sở dữ liệu theo cách mở rộng rồi thu hẹp

Hai phiên bản API cùng tồn tại vẫn có thể bị phá vỡ bởi một migration cơ sở dữ liệu. Trong triển khai nhiều tiến trình hoặc nhiều máy, bản cũ và bản mới thường cùng chạy trong một khoảng thời gian. Tiến trình tác vụ nền cũng có thể chưa được nâng cấp cùng lúc với web server.

Với ví dụ tổng tiền, có thể dùng quy trình **expand–migrate–contract**:

1. **Mở rộng:** bổ sung cột mới theo cách bản đang chạy vẫn hoạt động. Chưa xóa `total_vnd`, chưa đổi kiểu cột đang được mã cũ sử dụng. Quyết định cách điền giá trị cho mọi luồng ghi đang tồn tại.
2. **Triển khai mã cầu nối:** đọc và ghi theo chiến lược đã chọn. Nếu phải ghi đồng thời hai biểu diễn, giữ chúng nhất quán trong giao dịch phù hợp và xác định rõ biểu diễn nào là nguồn chuẩn. Tránh hai luồng độc lập tự ghi đè nhau.
3. **Di chuyển dữ liệu:** điền dữ liệu cũ theo lô, có thể chạy lại an toàn, theo dõi tiến độ và kiểm tra giá trị. Với ví dụ chỉ có VND, `total_minor = total_vnd` và `currency = 'VND'` là ánh xạ không mất thông tin.
4. **Chuyển luồng đọc:** sau khi dữ liệu và mọi luồng ghi đã sẵn sàng, cho mã mới đọc biểu diễn chuẩn. Cả v1 và v2 lấy dữ liệu qua cùng mô hình miền.
5. **Thu hẹp:** chỉ bỏ cột cũ sau khi không còn tiến trình, tác vụ hoặc bản triển khai dự phòng cần nó. Giữ khả năng tạo phản hồi v1 bằng bộ chuyển đổi nếu v1 vẫn trong thời gian hỗ trợ.

Không có quy tắc bắt buộc “hai phiên bản API phải dùng hai cột tiền”. Khi mô hình dữ liệu chung đã ổn định, một biểu diễn nội bộ có thể phục vụ cả hai. Các bước cầu nối chỉ cần thiết khi chuyển đổi lưu trữ thực sự đòi hỏi.

### Hai vòng đời phải phối hợp nhưng không đồng nhất

- **Vòng đời hợp đồng:** v1 và v2 cùng được khách hàng sử dụng trong nhiều tháng.
- **Vòng đời triển khai:** hai bản mã Python cùng chạy trong vài phút hoặc vài giờ.

Rollback ứng dụng chỉ khả thi nếu schema và dữ liệu hiện tại vẫn phù hợp với bản mã quay lui. Rollback một container không tự khôi phục dữ liệu đã biến đổi. Kế hoạch phát hành phải nói rõ khả năng quay lui của mã, migration và dữ liệu, thay vì chỉ liệt kê lệnh triển khai.

## 7. Bảo vệ hợp đồng bằng kiểm thử

Kiểm thử đơn vị nghiệp vụ cần thiết nhưng không đủ. Một phép tính đúng vẫn có thể được serialize bằng tên trường sai. Nên đặt kiểm tra ở nhiều lớp.

### 7.1. Kiểm thử bộ chuyển đổi

Nối các kiểm tra dưới đây vào cùng mô-đun `contract_demo.py` để minh họa bằng thư viện chuẩn `unittest`. Dùng `python -m unittest -v contract_demo` để nạp mô-đun và chạy sáu kiểm thử mà không khởi động server, vì nhánh `__main__` không chạy khi import:

```python
import unittest


class ContractAdapterTests(unittest.TestCase):
    def test_v1_preserves_existing_representation(self):
        order = Order("ord_42", 125000, "VND")
        self.assertEqual(
            order_to_v1(order),
            {"order_id": "ord_42", "total_vnd": 125000},
        )

    def test_v2_uses_explicit_money_object(self):
        order = Order("ord_42", 125000, "VND")
        self.assertEqual(
            order_to_v2(order),
            {
                "id": "ord_42",
                "total": {"amount_minor": 125000, "currency": "VND"},
            },
        )

    def test_old_request_keeps_old_default(self):
        command = parse_create_v1({"sku": "BOOK-01", "quantity": 2})
        self.assertEqual(command.delivery_note, "")

    def test_optional_note_can_be_supplied(self):
        command = parse_create_v1(
            {"sku": "BOOK-01", "quantity": 2, "delivery_note": "Gọi trước"}
        )
        self.assertEqual(command.delivery_note, "Gọi trước")

    def test_null_note_is_not_the_same_as_missing_note(self):
        with self.assertRaises(ValueError):
            parse_create_v1(
                {"sku": "BOOK-01", "quantity": 2, "delivery_note": None}
            )

    def test_boolean_is_not_a_quantity(self):
        with self.assertRaises(ValueError):
            parse_create_v1({"sku": "BOOK-01", "quantity": True})
```

So sánh chính xác đối tượng trong kiểm thử v1 ở đây là một chủ đích: lớp chuyển đổi phải giữ nguyên biểu diễn nhỏ đang được cam kết. Với các phản hồi lớn có nhiều trường bổ sung được phép, kiểm thử nên phân biệt phần hợp đồng bắt buộc với phần có thể mở rộng, tránh khóa cứng dữ liệu ngẫu nhiên như ID hoặc thời điểm hiện tại.

### 7.2. Kiểm thử HTTP qua ứng dụng thật

Dùng test client phù hợp với framework WSGI hoặc ASGI để kiểm tra cả chuỗi xử lý:

- Route v1 và v2 cùng đọc đúng đơn, không đi nhầm handler.
- Status, header, kiểu nội dung, tên trường và kiểu JSON đúng với từng hợp đồng.
- Lỗi xác thực, thiếu quyền, không tìm thấy và lỗi kiểm tra dữ liệu có cấu trúc ổn định.
- Middleware, gateway hoặc bộ lọc phản hồi không vô tình đổi hợp đồng v1.
- Token có quyền ở v1 không vì chuyển route mà được đọc thêm tài nguyên ở v2.
- Khi triển khai cuốn chiếu, khách hàng gọi nhiều lần qua bộ cân bằng tải vẫn nhận đúng hợp đồng đã chọn.

Kiểm thử quyền truy cập phải áp dụng độc lập ở cả hai phiên bản. Giữ v1 để tương thích không có nghĩa là bỏ qua bản vá bảo mật cho v1.

### 7.3. So sánh đặc tả và kiểm thử phía khách hàng

Lưu đặc tả hợp đồng đã phát hành thành một mốc tham chiếu. Trong CI, so sánh đặc tả mới với mốc này để phát hiện xóa trường, thêm đầu vào bắt buộc, đổi kiểu và các thay đổi có nguy cơ khác. Công cụ diff chỉ có thể hỗ trợ các quy tắc nó hiểu; nó không biết “tổng tiền đã bao gồm thuế” bị đổi thành “chưa gồm thuế” nếu nhóm không mô tả và kiểm thử điều đó.

Với các bên tích hợp quan trọng, duy trì kiểm thử từ góc nhìn người dùng API: phiên bản CLI còn được hỗ trợ, phiên bản ứng dụng di động đang hoạt động hoặc một tập ví dụ hợp đồng do khách hàng cung cấp. Khi dùng consumer-driven contract, tránh chỉ kiểm tra những ví dụ thuận lợi rồi suy ra mọi khách hàng đều an toàn.

Một ma trận kiểm thử thực dụng:

| Người gọi | Máy chủ ứng viên phát hành | Kỳ vọng |
|---|---|---|
| Khách hàng v1 còn hỗ trợ | Cung cấp v1 và v2 | Luồng v1 vẫn đúng |
| Khách hàng v2 | Cung cấp v1 và v2 | Luồng v2 đúng |
| Khách hàng yêu cầu bản không hỗ trợ | Bất kỳ nút phục vụ nào | Lỗi nhất quán, không tự hạ phiên bản |
| Khách hàng dùng cursor cũ còn hạn | Máy chủ mới | Tiếp tục được hoặc nhận lỗi phục hồi đúng hợp đồng |
| Web worker và background worker khác bản mã | Giai đoạn triển khai cuốn chiếu | Cùng đọc được thông điệp và dữ liệu đang lưu |

Không phát lại yêu cầu tạo đơn hoặc thanh toán lên môi trường thật chỉ để thử tương thích. Dùng môi trường cách ly, dữ liệu giả và cơ chế ngăn tác dụng phụ. Ngay cả khóa idempotency cũng không phải lý do để tùy tiện sao chép lưu lượng ghi.

## 8. Những hợp đồng dễ bị bỏ sót

### Phân trang và cursor

Đổi `items` thành `data`, chuyển offset sang cursor hoặc đổi thứ tự mặc định đều có thể làm khách hàng lỗi. Nếu thứ tự được cam kết, cần giữ cả khóa phân xử khi hai bản ghi bằng nhau, chẳng hạn sắp theo thời điểm tạo rồi theo ID. Không chỉ kiểm tra trang đầu.

Cursor thường nên được xem là giá trị mờ đối với khách hàng. Máy chủ cần quy định thời hạn, lỗi khi cursor hết hạn và khả năng đọc cursor qua các đợt triển khai. Nếu thay cấu trúc nội bộ cursor, có thể phải duy trì bộ giải mã cũ trong thời gian chuyển tiếp. Không yêu cầu khách hàng giải mã hoặc tự sửa cursor.

### Lỗi và tác vụ bất đồng bộ

Nếu v1 trả lỗi có `code` và `message`, không thay bằng một chuỗi tùy ý chỉ vì framework mới có kiểu lỗi mặc định khác. Mã lỗi máy đọc cần ổn định; thông điệp cho người đọc không nên là khóa rẽ nhánh nghiệp vụ.

Chuyển từ “đã tạo xong tài nguyên” sang “đã nhận yêu cầu xử lý” cần mô tả rõ:

- Tài nguyên đã tồn tại hay chưa khi nhận phản hồi.
- Cách theo dõi kết quả, thời hạn lưu trạng thái và cách phân biệt thất bại với đang chờ.
- Điều gì xảy ra khi khách hàng thử lại.
- Hợp đồng phiên bản của kết quả cuối cùng và thông điệp trong hàng đợi.

Không giữ `200` để tạo cảm giác tương thích nếu ý nghĩa thành công đã thay đổi.

### Webhook, SDK và CLI

Phiên bản REST không tự ghim phiên bản webhook. Bên nhận webhook có thể cần chọn phiên bản riêng tại cấu hình đăng ký; các lần gửi lại của cùng sự kiện phải tuân thủ chính sách biểu diễn đã định. Cần xem cả payload cũ trong hàng đợi khi thay bộ đọc hoặc bộ gửi.

SDK và CLI cũng là người tiêu dùng hợp đồng. Một SDK mới phát hành không chứng minh SDK cũ còn hoạt động. Với CLI, cần xác định đầu ra nào là giao diện cho máy, chẳng hạn `--output json`, và tránh bắt script phân tích bảng hiển thị dành cho con người. Nếu cần thay đầu ra có cấu trúc, quản lý nó bằng chính sách hợp đồng phù hợp thay vì chỉ tăng số phiên bản gói.

## 9. Quy trình phát hành và ngừng hỗ trợ một phiên bản

Một chu kỳ chuyển đổi có thể đi qua các trạng thái:

```mermaid
flowchart LR
    A["Thiết kế hợp đồng"] --> B["Thử nghiệm giới hạn"]
    B --> C["Hỗ trợ chính thức"]
    C --> D["Thông báo deprecated và hướng chuyển đổi"]
    D --> E{"Đủ điều kiện ngừng?"}
    E -->|Chưa| F["Hỗ trợ bên còn phụ thuộc và kiểm tra lại"]
    F --> E
    E -->|Có| G["Kết thúc hỗ trợ và gỡ bỏ có kiểm soát"]
```

**Deprecated** nghĩa là không khuyến nghị tích hợp mới và đã có hướng chuyển đổi. Nó không đồng nghĩa với endpoint lập tức ngừng hoạt động. **Sunset** là mốc dự kiến phiên bản ngừng được phục vụ. Hai khái niệm cần được phân biệt trong tài liệu và thông báo.

### Một kế hoạch chuyển v1 sang v2

1. **Kiểm kê người dùng v1.** Xác định tích hợp nội bộ, đối tác, SDK, CLI và ứng dụng di động. Dùng định danh khách hàng hợp lệ, không suy đoán chỉ từ một địa chỉ IP.
2. **Phát hành v2 song song.** Cung cấp đặc tả, ví dụ và môi trường thử nghiệm trước khi yêu cầu mọi bên chuyển đổi. Cả hai phiên bản phải nhận bản vá bảo mật và sửa lỗi trong phạm vi hỗ trợ đã cam kết.
3. **Công bố khác biệt cụ thể.** Nêu các endpoint bị ảnh hưởng, ánh xạ trường, thay đổi ngữ nghĩa, mặc định, mã lỗi và hướng chuyển đổi. “Đã có v2, vui lòng nâng cấp” chưa đủ để người dùng đánh giá công việc.
4. **Chốt thời hạn thực tế.** Thời gian hỗ trợ cần phù hợp với hợp đồng và chu kỳ phát hành của khách hàng. Ứng dụng di động hoặc thiết bị ít kết nối thường không thể cập nhật đồng loạt ngay sau một lần gửi thông báo.
5. **Theo dõi mức sử dụng.** Phân biệt lưu lượng sản xuất với kiểm tra sức khỏe, thử nghiệm và retry. Duy trì danh sách bên còn phụ thuộc và người chịu trách nhiệm hỗ trợ chuyển đổi.
6. **Kiểm tra điều kiện ngừng.** Mức lưu lượng thấp không đủ nếu đó là một tác vụ đối soát quan trọng chạy theo tháng. Cần kiểm tra cả chu kỳ nghiệp vụ và cam kết hỗ trợ.
7. **Gỡ bỏ có kiểm soát.** Chỉ ngừng v1 theo chính sách đã công bố và quyết định phê duyệt của nhóm chịu trách nhiệm. Xác định phản hồi sau khi gỡ, thời gian giữ thông tin hướng dẫn và cơ chế xử lý sự cố chuyển đổi.

Có thể dùng các cơ chế header thông báo deprecation hoặc sunset nếu phù hợp với tiêu chuẩn và hạ tầng đang áp dụng, nhưng chúng không thay thế tài liệu, bảng điều khiển dành cho tích hợp và thông báo trực tiếp. Không đặt lịch gỡ endpoint chỉ dựa vào việc đã thêm một header mà chưa biết khách hàng có nhìn thấy hay không.

### Ví dụ nội dung hướng dẫn chuyển đổi

| Nội dung | v1 | v2 | Việc khách hàng cần làm |
|---|---|---|---|
| Đường dẫn đọc đơn | `/v1/orders/{id}` | `/v2/orders/{id}` | Đổi URL được cấu hình, không thay ID đơn |
| Mã đơn trong JSON | `order_id` | `id` | Cập nhật ánh xạ phản hồi |
| Tổng tiền | `total_vnd` | `total.amount_minor` và `total.currency` | Đọc cả giá trị và mã tiền; giữ xử lý số nguyên |
| Đơn vị tiền hiện hỗ trợ | VND | VND trong giai đoạn này | Không suy ra đã hỗ trợ mọi ngoại tệ |
| Quyền truy cập | Chính sách hiện tại | Giữ cùng chính sách cho ví dụ | Kiểm tra lại luồng token và lỗi quyền |

Thời hạn trong một tài liệu chuyển đổi thực tế phải là thời hạn được nhóm có trách nhiệm xác nhận. Không tự đưa một ngày mẫu vào cấu hình sản xuất hoặc coi ví dụ trong bài học là lịch cam kết.

## 10. Quan sát vận hành và phương án quay lui

Log và số liệu cần giúp trả lời “ai còn dùng hợp đồng nào” mà không thu thập dữ liệu thừa.

Các chiều theo dõi hữu ích gồm:

- Phiên bản API được chọn, route mẫu và phương thức HTTP.
- Nhóm khách hàng hoặc định danh tích hợp đã được phép sử dụng cho vận hành.
- Tỷ lệ thành công, mã lỗi, độ trễ và lỗi chuyển đổi biểu diễn theo phiên bản.
- Lưu lượng của phiên bản bị deprecated theo chu kỳ nghiệp vụ.
- Phiên bản SDK/CLI nếu có cơ chế khai báo đáng tin cậy.

Dùng route mẫu `/v1/orders/{id}` thay vì đưa mọi ID đơn vào nhãn metric. Không đưa token, body chứa dữ liệu cá nhân hoặc toàn bộ khóa idempotency vào log chỉ để tìm phiên bản. Định danh từng khách hàng có thể phù hợp với kho log được kiểm soát, nhưng thường không nên biến thành nhãn metric không giới hạn số giá trị.

Khi phát hành, có thể bật v2 cho một nhóm thử nghiệm trước, trong khi mọi yêu cầu v1 vẫn nhận đúng v1. Cờ tính năng không được làm hợp đồng cùng một phiên bản thay đổi ngẫu nhiên giữa hai máy chủ.

Phương án quay lui cần trả lời:

1. Có thể ngừng nhận tích hợp v2 mới mà không ảnh hưởng v1 không?
2. Nếu v2 đã có người dùng, bản quay lui có còn phục vụ v2 hoặc có đường khôi phục tương ứng không?
3. Dữ liệu đã ghi qua v2 có đọc được bằng mã cũ không?
4. Các tác vụ đã đưa vào hàng đợi được xử lý theo hợp đồng nào?
5. Khi phải giảm dịch vụ, khách hàng nhận lỗi gì và biết khôi phục bằng cách nào?

Không âm thầm chuyển v2 về v1 khi rollback. Đổi biểu diễn hoặc ngữ nghĩa của yêu cầu đã ghim phiên bản có thể gây lỗi khó phát hiện hơn một phản hồi lỗi rõ ràng.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Đổi `total_vnd: 125000` thành `total_vnd: "125.000 ₫"` ngay ở v1 | Coi cùng tên trường là cùng hợp đồng; phép cộng và bộ giải mã số nguyên của khách hàng hỏng | Giữ số nguyên và đơn vị VND tại v1; cung cấp đối tượng tiền tại v2, chuỗi hiển thị là dữ liệu phụ có quy tắc riêng |
| Tự điền `None` cho mọi trường đầu vào bị thiếu | Trộn lẫn thiếu và `null`; một cập nhật giữ nguyên có thể biến thành xóa dữ liệu, hoặc parser từ chối yêu cầu cũ | Kiểm tra sự hiện diện bằng `"field" in payload` khi ngữ nghĩa cần phân biệt; với `delivery_note`, dùng mặc định `""` cho thiếu và từ chối `null` theo hợp đồng |
| Kết luận “thêm trường hoặc enum luôn tương thích” | Bỏ qua decoder nghiêm ngặt và nhánh enum đầy đủ; SDK cũ có thể từ chối dữ liệu hoặc xử lý sai nghiệp vụ | Xác nhận chính sách trường lạ, kiểm thử SDK còn hỗ trợ; chỉ phát hành enum mới trong hợp đồng cũ nếu có cách xử lý đã thỏa thuận và đúng ngữ nghĩa |
| Header chọn v2 nhưng cache chỉ khóa theo URL | Máy chủ chọn đúng adapter nhưng cache dùng chung phản hồi giữa các phiên bản | Nếu dùng `API-Version`, đưa nó vào `Vary` và cấu hình khóa cache ở gateway/CDN; thử lần lượt hai phiên bản trên cùng URL. Dữ liệu riêng tư cần chính sách cache riêng |
| Xóa cột tiền cũ ngay khi v2 được triển khai | Nhầm vòng đời API với vòng đời mã và dữ liệu; worker cũ hoặc bản rollback vẫn đọc cột đã mất | Mở rộng trước, dùng mã cầu nối giữ nhất quán, backfill và kiểm tra, sau đó mới thu hẹp khi không còn luồng đọc/ghi cũ |
| Gỡ v1 vì không thấy request trong vài giờ | Chỉ quan sát khoảng ngắn; bỏ sót tác vụ cuối tháng hoặc thiết bị ít kết nối | Kiểm kê bên dùng, đo đủ chu kỳ nghiệp vụ, xác nhận cam kết hỗ trợ và hướng chuyển đổi trước khi phê duyệt gỡ |

## Bài thực hành

Bốn bài sau độc lập về dữ kiện và tăng dần từ chuyển đổi biểu diễn đến kế hoạch phát hành. Không chạy migration hoặc phát lại lưu lượng ghi trên môi trường sản xuất để làm bài.

### Bài 1. Giữ biểu diễn giá cho khách hàng cũ

Một API chỉ đọc có `GET /v1/products/p1`, trả `{"product_id":"p1","unit_price_vnd":12000}`. Dữ liệu miền là `product_id="p1"`, `price_minor=12000`, `currency="VND"`. Phiên bản v2 cần trả `id` và `price` gồm `amount_minor`, `currency`; không có yêu cầu định dạng hiển thị hay ngoại tệ trong bài này.

**Đầu ra:** Viết hai hàm chuyển đổi nhận cùng một `dict` miền và hai `assert` kiểm tra chính xác phản hồi. Nêu vì sao không đổi trực tiếp giá của v1 thành chuỗi tiền đã định dạng.

### Bài 2. Kiểm tra biên của đầu vào tùy chọn

Hợp đồng tạo đơn nhận `sku` chuỗi không rỗng, `quantity` là số nguyên dương và từ chối trường lạ; hành vi này đã có từ trước. Lần phát hành mới chỉ thêm `delivery_note` là chuỗi tùy chọn: thiếu thành `""`, `null` bị từ chối. Xét năm payload độc lập:

```json
[
  {"sku":"BOOK-01","quantity":2},
  {"sku":"BOOK-01","quantity":2,"delivery_note":"Gọi trước"},
  {"sku":"BOOK-01","quantity":2,"delivery_note":null},
  {"sku":"BOOK-01","quantity":true},
  {"sku":"BOOK-01","quantity":2,"quantitiy":9}
]
```

**Đầu ra:** Lập bảng chấp nhận hoặc từ chối cho cả năm payload, ghi giá trị `delivery_note` nếu hợp lệ và lý do nếu không. Viết hai đoạn kiểm tra Python, một cho giá trị thiếu và một cho `quantity=true`, để chống hồi quy parser.

### Bài 3. Chuyển dữ liệu khi worker cũ vẫn đang ghi

Hệ thống chỉ có VND, hai bản ghi ban đầu là `ord_A` có `total_vnd=125000` và `ord_B` có `total_vnd=0`; số tiền không âm. Mục tiêu lưu trữ mới là `total_minor` và `currency`, ban đầu đều chưa có giá trị. Web server mới muốn đọc cấu trúc mới nhưng một worker cũ vẫn chỉ cập nhật `total_vnd`. v1 và v2 đều phải tiếp tục đọc được đơn. Nhóm muốn có khả năng quay lui mã ứng dụng trước bước thu hẹp dữ liệu.

**Đầu ra:** Viết kế hoạch ít nhất năm bước, bảng dữ liệu sau backfill cho hai đơn, cách xử lý ghi đồng thời và ba điều kiện kiểm chứng trước khi xóa cột cũ. Nêu rõ thời điểm có thể bật luồng đọc mới, không chỉ liệt kê tên “expand–migrate–contract”.

### Bài 4. Đánh giá và phát hành một đề xuất thay đổi tổng hợp

Một dịch vụ Python đang có `/v1/orders` với các cam kết sau:

- Tạo đơn nhận `sku` dạng chuỗi và `quantity` là số nguyên dương; trường đầu vào lạ bị từ chối.
- Đọc đơn trả `order_id`, `total_vnd` dạng số nguyên; hiện chỉ hỗ trợ VND.
- Danh sách được sắp theo thời điểm tạo giảm dần, rồi ID giảm dần; `limit` mặc định là 20.
- Tạo đơn thành công trả `201` khi tài nguyên đã được tạo.
- Khách hàng được yêu cầu bỏ qua trường phản hồi không biết, nhưng không được giả định hiểu giá trị enum mới.

Nhóm đề xuất năm thay đổi độc lập:

A. Cho phép gửi `delivery_note` tùy chọn; bỏ qua trường vẫn cho ghi chú rỗng như trước.

B. Đổi `total_vnd` thành `"125.000 ₫"` để giao diện hiển thị ngay.

C. Thêm trường phản hồi `tracking_url` tùy chọn, không đổi các trường cũ và không gửi `null` cho trường cũ.

D. Đổi `limit` mặc định thành 100 nhưng vẫn để kiểu tham số là số nguyên.

E. Đưa tạo đơn vào hàng đợi và trả thành công ngay trước khi biết đơn đã được tạo.

**Đầu ra cần nộp:**

1. Phân loại từng thay đổi là tương thích theo dữ kiện đã cho hay cần kế hoạch thay đổi hợp đồng.
2. Với B, thiết kế phản hồi v2 và cách giữ v1; tránh dùng chuỗi đã định dạng làm giá trị chuẩn để tính toán.
3. Viết ít nhất ba trường hợp kiểm thử bảo vệ khách hàng v1.
4. Nêu điều kiện dữ liệu và điều kiện khách hàng cần đạt trước khi gỡ v1.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

### Đáp án Bài 1

```python
def product_to_v1(product: dict) -> dict:
    if product["currency"] != "VND":
        raise ValueError("v1 requires VND")
    return {
        "product_id": product["product_id"],
        "unit_price_vnd": product["price_minor"],
    }


def product_to_v2(product: dict) -> dict:
    return {
        "id": product["product_id"],
        "price": {
            "amount_minor": product["price_minor"],
            "currency": product["currency"],
        },
    }


product = {"product_id": "p1", "price_minor": 12000, "currency": "VND"}
assert product_to_v1(product) == {"product_id": "p1", "unit_price_vnd": 12000}
assert product_to_v2(product) == {
    "id": "p1", "price": {"amount_minor": 12000, "currency": "VND"}
}
```

Hai hàm giữ chung dữ liệu miền nhưng tách biểu diễn, nên việc thêm v2 không làm hỏng khách hàng đang đọc `unit_price_vnd`. Đổi giá v1 thành chuỗi làm mất kiểu số nguyên và ý nghĩa dùng để tính toán, dù giá hiển thị nhìn giống nhau.

### Đáp án Bài 2

| Payload theo thứ tự đề | Kết quả | Giải thích |
|---|---|---|
| 1 | Chấp nhận, `delivery_note=""` | Giữ mặc định cũ khi thiếu trường mới |
| 2 | Chấp nhận, `delivery_note="Gọi trước"` | Chuỗi được cho phép theo mở rộng đầu vào |
| 3 | Từ chối | Tùy chọn về sự hiện diện không có nghĩa là chấp nhận `null` |
| 4 | Từ chối | `true` là boolean, không phải số lượng dù Python cho `isinstance(True, int)` là đúng |
| 5 | Từ chối | `quantitiy` là trường lạ; bỏ qua có thể che lỗi gõ nhầm |

Với `parse_create_v1` có hợp đồng đúng như đề, hai kiểm tra tối thiểu là:

```python
assert parse_create_v1({"sku": "BOOK-01", "quantity": 2}).delivery_note == ""

try:
    parse_create_v1({"sku": "BOOK-01", "quantity": True})
except ValueError:
    pass
else:
    raise AssertionError("Boolean quantity must be rejected")
```

Kiểm tra thứ nhất bảo vệ yêu cầu cũ chưa có trường mới; kiểm tra thứ hai bảo vệ ranh giới kiểu dữ liệu, không chỉ giá trị lớn hơn không.

### Đáp án Bài 3

1. Thêm cột mới ở trạng thái cho phép chuyển tiếp, chưa đổi/xóa `total_vnd`; bản đang chạy vẫn hoạt động.
2. Triển khai mã cầu nối cho **mọi** luồng ghi, kể cả worker, để ghi cả hai biểu diễn trong cùng giao dịch; coi `total_vnd` là nguồn chuẩn trong giai đoạn cầu nối. Chưa bật đọc mới khi worker cũ còn có thể chỉ ghi cột cũ.
3. Chờ worker cũ hoàn tất hoặc drain rồi thay bằng bản cầu nối. Sau đó backfill theo lô với khóa/giao dịch phù hợp, hoặc cập nhật có điều kiện và kiểm tra lại, để không ghi đè một giá trị mới bằng ảnh chụp cũ. Mỗi lần điền dùng giá trị chuẩn hiện tại; tác vụ phải chạy lại an toàn.
4. Đối chiếu số bản ghi thiếu, số âm, `currency='VND'` và đẳng thức `total_minor=total_vnd`. Khi không còn ghi đơn phía cột cũ và đối chiếu đạt mới bật luồng đọc mới; cả v1 lẫn v2 dùng adapter từ cùng dữ liệu chuẩn.
5. Giữ ghi tương thích cột cũ suốt cửa sổ rollback; thử bản quay lui với dữ liệu hiện tại trong môi trường cách ly. Chỉ dừng ghi đôi và xóa cột sau khi hết phụ thuộc cũ và kết thúc cửa sổ đó theo kế hoạch.

| Đơn | `total_vnd` còn giữ | `total_minor` | `currency` |
|---|---|---|---|
| `ord_A` | 125000 | 125000 | VND |
| `ord_B` | 0 | 0 | VND |

Ba điều kiện trước khi xóa: **(1)** không còn tiến trình/worker/báo cáo đọc hoặc ghi cột cũ; **(2)** dữ liệu đã đủ và bất biến được kiểm chứng cả sau ghi đồng thời; **(3)** bản rollback và quy trình phục hồi không còn cần cột đó hoặc đã thay bằng phương án phục hồi được kiểm thử. Đơn có tổng bằng 0 phải được giữ, không dùng phép kiểm tra truthy để coi nó là dữ liệu thiếu. Giữ API v1 không bắt buộc giữ cột v1 nếu adapter vẫn tạo đúng phản hồi từ dữ liệu mới.

### Đáp án Bài 4

**Yêu cầu 1 và 2: phân loại thay đổi và thiết kế phản hồi.**

- **A:** tương thích nếu hành vi khi thiếu trường thật sự giữ nguyên và các luồng nghiệp vụ không vô tình thay đổi. Bổ sung kiểm thử thiếu trường, có trường và `null` theo chính sách đã chọn.
- **B:** phá vỡ kiểu và ngữ nghĩa. Giữ `total_vnd` số nguyên ở v1; ở v2 dùng đối tượng tiền có giá trị số nguyên và mã tiền. Nếu cần chuỗi hiển thị, coi đó là trường bổ sung có quy tắc ngôn ngữ và định dạng riêng, không thay giá trị chuẩn.
- **C:** tương thích theo chính sách bỏ qua trường mới đã được nêu. Vẫn kiểm tra SDK và các bên tích hợp quan trọng thực sự làm theo chính sách. Tài liệu phải nói rõ khi nào trường mới vắng mặt.
- **D:** là thay đổi hành vi mặc định, cần đánh giá ảnh hưởng; kiểu tham số không đổi không đủ chứng minh an toàn. Khách hàng có thể dựa vào 20 bản ghi, thời gian phản hồi hoặc dung lượng mỗi trang. Có thể giữ mặc định v1 và cho khách hàng chọn `limit=100` nếu giới hạn hiện hành cho phép.
- **E:** thay đổi ý nghĩa thành công. Cần thiết kế hợp đồng tác vụ bất đồng bộ, thường có phản hồi chấp nhận xử lý, định danh tác vụ và cách theo dõi kết quả; không giả vờ đây vẫn là tạo đơn hoàn tất như v1.

Với B, phản hồi v2 cụ thể cho `ord_42` là `{"id":"ord_42","total":{"amount_minor":125000,"currency":"VND"}}`; v1 vẫn trả `{"order_id":"ord_42","total_vnd":125000}`. Hai bộ chuyển đổi đọc cùng dữ liệu chuẩn như sản phẩm mẫu, không thay giá trị số bằng chuỗi đã định dạng.

**Yêu cầu 3: kiểm thử.** Các kiểm thử bảo vệ v1 nên bao gồm yêu cầu tạo đơn không có trường mới, phản hồi đọc đơn giữ tên và kiểu tiền, danh sách không truyền `limit` vẫn dùng 20 và thứ tự cũ. Kiểm thử lỗi quyền cùng chính sách idempotency cũng cần duy trì nếu thuộc hợp đồng đã công bố. Các kiểm tra này bảo vệ cả schema lẫn hành vi, không chỉ việc phân tích JSON thành công.

**Yêu cầu 4: điều kiện gỡ.** Trước khi gỡ v1, phải biết bên nào còn dùng, kiểm tra chu kỳ nghiệp vụ hiếm gặp, đáp ứng thời hạn hỗ trợ đã thống nhất và có hướng xử lý khách hàng chưa chuyển. Về dữ liệu, phải bảo đảm không còn mã, tác vụ nền hoặc quy trình phục hồi cần cấu trúc lưu trữ sắp bị loại bỏ. Không có lưu lượng v1 trong vài giờ chưa chứng minh đủ các điều kiện này.

</details>

## Câu hỏi tự kiểm tra

1. Phiên bản gói máy chủ Python, phiên bản đặc tả OpenAPI và phiên bản API công khai khác nhau ở điểm nào?
2. Vì sao nới tập giá trị đầu vào có thể tương thích, còn thêm enum đầu ra lại có thể phá vỡ khách hàng?
3. Một trường không bắt buộc xuất hiện có đương nhiên được nhận `null` không? Vì sao?
4. Tại sao hai phản hồi cùng trả `200` và cùng schema vẫn có thể không tương thích?
5. Header `Deprecation` và `Sunset` cung cấp hai loại thông tin khác nhau như thế nào?
6. Điều gì xảy ra nếu rollback container thành công nhưng đã xóa cột mà mã cũ cần?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. **Gói máy chủ** theo dõi bản mã được triển khai; **phiên bản đặc tả OpenAPI** chọn ngôn ngữ mô tả hợp đồng; **phiên bản API** định danh cam kết với khách hàng. Một bản mã có thể phục vụ v1 và v2 bằng cùng một định dạng đặc tả, nên ba số phiên bản không cần trùng nhau.
2. Nới đầu vào vẫn có thể nhận toàn bộ yêu cầu hợp lệ cũ nếu ý nghĩa giữ nguyên. Enum đầu ra mới đi từ máy chủ đến khách hàng cũ; bộ giải mã hoặc nhánh xử lý liệt kê đầy đủ có thể không biết giá trị đó và đưa ra quyết định sai.
3. **Không.** Tùy chọn mô tả sự hiện diện, còn nullable mô tả miền giá trị. Ví dụ ghi chú thiếu có thể dùng `""`, trong khi `null` bị từ chối; với cập nhật một phần, hai trường hợp còn có thể mang tác dụng khác nhau.
4. Schema không thể hiện hết đơn vị, mặc định, thứ tự hay thời điểm hoàn tất. Chẳng hạn cùng số nguyên nhưng đổi tổng đã gồm thuế thành chưa gồm thuế sẽ làm đối soát sai mà vẫn phân tích JSON được.
5. `Deprecation` báo tài nguyên sẽ hoặc đã bị deprecated, tự nó không làm thay đổi hành vi; `Sunset` báo mốc tài nguyên có khả năng ngừng đáp ứng. Hai header không thay thông báo chuyển đổi hay tự chứng minh khách hàng đã sẵn sàng. Tra cứu [RFC 9745](https://www.rfc-editor.org/rfc/rfc9745.html) và [RFC 8594](https://www.rfc-editor.org/rfc/rfc8594.html).
6. Mã cũ có thể khởi động nhưng lỗi truy vấn hoặc ghi dữ liệu, nên rollback mã không khôi phục được dịch vụ. Phải giữ schema tương thích trong cửa sổ quay lui và kiểm thử phương án phục hồi dữ liệu riêng trước khi thu hẹp.

</details>

## Checklist trước khi xuất bản

- [ ] So sánh yêu cầu mới với hợp đồng đã phát hành; mọi yêu cầu cũ còn được chấp nhận trong phạm vi hỗ trợ.
- [ ] Kiểm thử tên trường, kiểu, đơn vị tiền, nullable và enum của phản hồi từng phiên bản bằng dữ liệu cụ thể.
- [ ] Xác nhận mặc định, thứ tự phân trang, cursor và thời điểm hoàn tất không đổi ngoài kế hoạch chuyển đổi.
- [ ] Kiểm tra phiên bản không hỗ trợ trả lỗi đã công bố, không tự rơi về phiên bản khác.
- [ ] Nếu định tuyến theo header, kiểm tra cả `Vary` và khóa cache ở gateway/CDN bằng hai yêu cầu cùng URL nhưng khác phiên bản.
- [ ] Chạy kiểm thử quyền và lỗi ở mọi phiên bản còn hỗ trợ; không bỏ bản vá bảo mật cho v1.
- [ ] Đối chiếu OpenAPI với mốc hợp đồng cũ và chạy kiểm thử từ SDK/CLI còn hỗ trợ, không chỉ kiểm thử mã miền.
- [ ] Kiểm tra backfill và mọi luồng ghi, kể cả worker, giữ bất biến dữ liệu trong lúc mã cũ và mới cùng tồn tại.
- [ ] Thử phương án rollback với schema và dữ liệu hiện tại trong môi trường cách ly, kể cả tác vụ đang chờ.
- [ ] Có hướng dẫn ánh xạ v1 sang v2, thời hạn được xác nhận và số liệu sử dụng bao phủ chu kỳ nghiệp vụ trước khi gỡ v1.

## 11. Nguyên tắc đưa vào công việc hằng ngày

Trước mỗi lần phát hành, đặt ba câu hỏi theo thứ tự:

1. **Khách hàng cũ còn gửi được những yêu cầu từng hợp lệ không?** Xem cả kiểu, mặc định, quyền, giới hạn và cách thử lại.
2. **Khách hàng cũ còn hiểu đúng phản hồi và tác dụng của yêu cầu không?** Xem cả đơn vị, trạng thái, lỗi, thứ tự và thời điểm hoàn tất.
3. **Nếu không, kế hoạch chuyển đổi có thể thực hiện được không?** Cần phiên bản song song, lớp chuyển đổi, kiểm thử, dữ liệu nhất quán, quan sát vận hành và thời hạn hỗ trợ rõ ràng.

Một chiến lược phiên bản tốt giữ được khả năng phát triển của dịch vụ mà không biến mọi lần triển khai thành một lần phối hợp nâng cấp tất cả khách hàng. Số phiên bản chỉ là dấu hiệu bên ngoài; sự tương thích được tạo ra bởi cách thiết kế hợp đồng, kiểm thử và vận hành phía sau nó.

## Tài liệu tham khảo

- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html): Tra cấu trúc mô tả request, response, schema, trường bắt buộc và đánh dấu thao tác deprecated; phân biệt phiên bản đặc tả với phiên bản API.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): Tra ý nghĩa phương thức, mã `200`, `201`, `202`, thương lượng biểu diễn và trường `Vary` khi đánh giá thay đổi hành vi HTTP.
- [RFC 9745 — The Deprecation HTTP Response Header Field](https://www.rfc-editor.org/rfc/rfc9745.html): Tra cách báo trạng thái deprecation và liên kết đến hướng dẫn thay thế mà không đổi hành vi tài nguyên chỉ vì thông báo.
- [RFC 8594 — The Sunset HTTP Header Field](https://www.rfc-editor.org/rfc/rfc8594.html): Tra thông tin mốc dự kiến URI ngừng đáp ứng và liên kết mô tả chính sách sunset, tách biệt với deprecation.
- [Python — wsgiref](https://docs.python.org/3/library/wsgiref.html): Tra giao diện WSGI, `make_server`, kiểu phản hồi và giới hạn của máy chủ tham chiếu dùng trong sản phẩm mẫu cục bộ.
