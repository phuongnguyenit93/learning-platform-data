# Thiết kế tài nguyên, URL và thao tác theo ngữ nghĩa REST

> **Trọng tâm bài học:** Thiết kế tài nguyên có danh tính ổn định, chọn URL và phương thức HTTP theo vòng đời nghiệp vụ thay vì theo tên hàm Python. **Nguyên tắc cốt lõi:** Hợp đồng phải nói rõ tác động, mã phản hồi, quyền truy cập và cách xử lý gửi lại hoặc cập nhật đồng thời; URL đẹp không thay thế được những bảo đảm đó.

## Mục tiêu học tập

- Phân biệt tài nguyên API, biểu diễn công khai và bản ghi lưu trữ qua ví dụ đơn hàng.
- Thiết kế URL cho collection, item, tài nguyên con và công việc nền mà không lồng quan hệ quá sâu.
- Chọn GET, POST, PUT, PATCH hoặc DELETE cùng mã trạng thái phù hợp cho từng thao tác.
- Áp dụng quy tắc Merge Patch, khóa chống trùng và ETag/If-Match đúng với từng loại rủi ro.
- Kiểm chứng hợp đồng bằng luồng tạo–đọc và các ca lỗi đầu vào, phân quyền, xung đột phiên bản.

Một API HTTP dễ dùng không chỉ có URL đẹp. Người gọi cần dự đoán được tài nguyên nào đang được truy cập, thao tác có làm thay đổi dữ liệu không, có thể gửi lại yêu cầu khi mất kết nối không và phản hồi nào cho biết điều gì đã xảy ra. Những quyết định này là hợp đồng của ứng dụng, không phải chi tiết riêng của Flask, Django hay FastAPI.

Bài học này sử dụng một dịch vụ quản lý đơn hàng viết bằng Python để đi từ mô hình nghiệp vụ đến hợp đồng HTTP. Mục tiêu là thiết kế tài nguyên và URL nhất quán, chọn đúng phương thức, xử lý cập nhật đồng thời và phân biệt lỗi mà không biến mỗi hàm Python thành một endpoint.

## 1. Bắt đầu từ tài nguyên và vòng đời, không bắt đầu từ route

### Tài nguyên không đồng nghĩa với bảng cơ sở dữ liệu

Tài nguyên là một khái niệm mà API cho phép định danh và tương tác. Ví dụ:

- Đơn hàng: `/v1/orders/ord_101`.
- Tập đơn hàng: `/v1/orders`.
- Các dòng hàng của một đơn: `/v1/orders/ord_101/items`.
- Địa chỉ giao hàng của một đơn: `/v1/orders/ord_101/shipping-address`.
- Một yêu cầu xuất báo cáo đang chạy: `/v1/exports/exp_301`.

Một tài nguyên đơn hàng có thể được tổng hợp từ nhiều bảng. Ngược lại, không phải bảng nào cũng cần xuất hiện trên API: bảng khóa, bảng nhật ký nội bộ hay bảng trung gian triển khai thường không phải tài nguyên công khai.

Cần phân biệt:

| Khái niệm | Ví dụ | Ý nghĩa thiết kế |
| --- | --- | --- |
| Thực thể nghiệp vụ | Đơn hàng có trạng thái và các quy tắc xác nhận | Xác định điều gì được phép thay đổi |
| Tài nguyên API | `/v1/orders/ord_101` | Danh tính mà khách hàng API sử dụng |
| Biểu diễn | Tài liệu JSON trả về khi đọc đơn | Dữ liệu được công bố tại một thời điểm |
| Bản ghi lưu trữ | Dòng trong bảng `orders` và các bảng liên quan | Cách ứng dụng lưu dữ liệu, không phải hợp đồng API |

Không trả thẳng `model.__dict__` hoặc tự động công khai toàn bộ trường ORM. Việc thêm một cột nội bộ không nên vô tình làm thay đổi API hay lộ thông tin.

### Phác thảo vòng đời trước khi chọn phương thức

Trong ví dụ này, đơn hàng có ba trạng thái:

```mermaid
flowchart LR
    Create["POST /v1/orders"] --> Draft["draft"]
    Draft --> Edit["Sửa ghi chú, địa chỉ hoặc dòng hàng"]
    Edit -->|Hợp lệ| Draft
    Draft --> Confirm["Tạo xác nhận và kiểm tra nghiệp vụ"]
    Confirm -->|Đạt| Confirmed["confirmed"]
    Confirm -->|Không đạt, giữ nguyên| Draft
    Draft --> Cancel["Ghi nhận yêu cầu hủy"]
    Cancel --> Cancelled["cancelled"]
```

Các quy tắc được chọn cho bài học:

1. Tạo đơn mới luôn bắt đầu ở `draft`.
2. Chỉ đơn `draft` mới được sửa ghi chú, địa chỉ và dòng hàng.
3. Xác nhận đơn kiểm tra lại điều kiện nghiệp vụ và chuyển sang `confirmed`.
4. Hủy đơn nháp giữ lại lịch sử, không xóa tài nguyên đơn hàng.
5. Danh tính người sở hữu được lấy từ ngữ cảnh xác thực, không tin vào `customer_id` tùy ý trong body.

Đây là hợp đồng của ví dụ, không phải quy tắc chung cho mọi hệ thống bán hàng. Khi xây ứng dụng thật, cần làm rõ nghiệp vụ trước khi thiết kế route. Nếu đổi trạng thái kéo theo giữ hàng, xuất hóa đơn hoặc gọi hệ thống khác, một phép gán `status` đơn giản có thể che giấu cả một quy trình.

### REST không chỉ là danh từ trong URL

Các thiết kế trong bài áp dụng ngữ nghĩa HTTP và cách mô hình hóa tài nguyên thường dùng cho API REST. Một kiến trúc REST đầy đủ còn bao gồm các ràng buộc như giao tiếp không giữ ngữ cảnh phiên ứng dụng bắt buộc giữa các yêu cầu, giao diện thống nhất và khả năng điều hướng qua liên kết trong biểu diễn.

“Không trạng thái” không có nghĩa là máy chủ không được lưu đơn hàng, phiên đăng nhập hay dữ liệu công việc. Ý quan trọng ở đây là từng yêu cầu mang đủ thông tin cần thiết để được hiểu và xử lý, thay vì phụ thuộc vào một chuỗi lệnh ngầm mà máy chủ nhớ riêng cho người gọi.

Không cần tuyên bố một API là REST tuyệt đối chỉ vì đã đổi `/getOrder` thành `/orders/123`. Hãy ưu tiên hợp đồng rõ ràng và dùng đúng HTTP trước.

## 2. Đặt URL theo danh tính và quan hệ

### Một quy ước đơn giản, dùng nhất quán

Ví dụ chọn các quy ước sau:

- Tên tập tài nguyên dùng danh từ số nhiều: `orders`, `products`, `exports`.
- Dùng chữ thường và dấu gạch nối cho tên nhiều từ: `shipping-address`.
- Không đưa động từ CRUD vào đường dẫn: dùng `GET /orders`, không dùng `/getOrders`.
- Dùng path để xác định tài nguyên hoặc phạm vi quan hệ; dùng query để chọn cách lấy tập kết quả.
- Có tiền tố `/v1` cho phiên bản lớn của hợp đồng. Đây là lựa chọn của dịch vụ, không phải điều kiện bắt buộc của REST.

| Ý định | URL nên dùng | Cách nên tránh |
| --- | --- | --- |
| Đọc một đơn | `/v1/orders/ord_101` | `/v1/getOrder?id=ord_101` |
| Tạo đơn | `/v1/orders` | `/v1/create-order` |
| Đọc đơn nháp | `/v1/orders?status=draft` | `/v1/draft-orders-only` |
| Đọc dòng hàng | `/v1/orders/ord_101/items` | `/v1/orderItemsForOrder/ord_101` |
| Đọc địa chỉ giao hàng | `/v1/orders/ord_101/shipping-address` | `/v1/orders/ord_101/getAddress` |

Các quy ước số nhiều hay dấu gạch nối giúp người dùng dự đoán, nhưng bản thân chúng không quyết định tính đúng đắn của giao thức. Điều quan trọng hơn là một kiểu tài nguyên không có nhiều tên cạnh tranh và việc thay đổi URL không diễn ra tùy hứng.

### ID công khai phải ổn định

ID là danh tính, không phải vị trí trong mảng hay tên hiển thị. Đổi tên khách hàng không nên làm đổi ID của họ. Tránh đưa email, số điện thoại, token truy cập hoặc thông tin nhạy cảm vào URL vì URL có thể xuất hiện trong lịch sử, log và hệ thống giám sát.

ID khó đoán không thay thế phân quyền. Khi đọc `/orders/ord_101`, máy chủ vẫn phải kiểm tra người gọi có quyền xem đơn đó. Trong ứng dụng nhiều khách thuê, mọi truy vấn dữ liệu phải được giới hạn theo khách thuê hoặc phạm vi quyền tương ứng.

### Lồng tài nguyên khi quan hệ thực sự quan trọng

`/orders/ord_101/items/itm_7` diễn đạt rằng `itm_7` là một dòng của `ord_101`. Máy chủ phải kiểm tra quan hệ này. Không được chỉ tra `itm_7` rồi bỏ qua `ord_101`, vì như vậy URL nói một điều nhưng truy vấn thực hiện điều khác.

Tránh chuỗi quá sâu như:

```text
/organizations/org_1/customers/cus_2/orders/ord_101/items/itm_7/adjustments/adj_9
```

Nếu một tài nguyên có danh tính độc lập và cần được truy cập trực tiếp, có thể cấp URL ngắn hơn, chẳng hạn `/v1/adjustments/adj_9`. Chọn một URL chính thức cho tài nguyên và công bố nó trong các liên kết. Không thêm mọi quan hệ vào path chỉ vì cơ sở dữ liệu có khóa ngoại.

Có thể coi địa chỉ giao hàng là tài nguyên đơn nhất dưới đơn hàng vì mỗi đơn trong ví dụ chỉ có một địa chỉ hiện hành. Không cần tạo một ID nhân tạo chỉ để URL luôn có dạng tập hợp.

## 3. Chọn phương thức theo ngữ nghĩa HTTP

### An toàn và lũy đẳng là hai thuộc tính khác nhau

**An toàn** nghĩa là người gọi không yêu cầu thay đổi trạng thái nghiệp vụ. `GET` có thể tạo log vận hành, nhưng không được dùng để xác nhận đơn, trừ tiền hay đánh dấu một công việc đã hoàn tất.

**Lũy đẳng** nghĩa là gửi nhiều yêu cầu giống nhau có cùng tác động được chủ định lên máy chủ như gửi một lần. Nó không có nghĩa là từng phản hồi phải giống từng byte hoặc có cùng mã trạng thái.

| Phương thức | Ý nghĩa thông thường | An toàn | Lũy đẳng theo ngữ nghĩa |
| --- | --- | --- | --- |
| `GET` | Lấy biểu diễn tài nguyên | Có | Có |
| `HEAD` | Lấy metadata như GET nhưng không có response body | Có | Có |
| `OPTIONS` | Hỏi các lựa chọn giao tiếp của tài nguyên | Có | Có |
| `POST` | Yêu cầu tài nguyên đích xử lý nội dung gửi lên; thường dùng tạo tài nguyên con | Không | Không được đảm bảo |
| `PUT` | Tạo hoặc thay thế trạng thái tài nguyên tại URL đã biết | Không | Có |
| `PATCH` | Áp dụng một tài liệu thay đổi một phần | Không | Không được đảm bảo |
| `DELETE` | Loại bỏ liên kết của tài nguyên với chức năng hiện tại | Không | Có |

Một số hệ thống chỉ triển khai một phần các phương thức này. Việc có route không đồng nghĩa người gọi nào cũng có quyền sử dụng nó.

### POST: máy chủ xử lý yêu cầu tại tài nguyên đích

Tạo đơn bằng:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{
  "items": [
    {"product_id": "prd_8", "quantity": 2}
  ],
  "note": "Giao trong giờ hành chính"
}
```

Máy chủ kiểm tra sản phẩm, tính tổng theo giá hợp lệ và cấp ID. Không cho người gọi tự gán `total_amount_minor`, `status`, `owner_id` hoặc trường quản trị chỉ vì chúng xuất hiện trong model lưu trữ.

Khi tài nguyên được tạo đồng bộ:

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_101
Content-Type: application/json
ETag: "ord_101-v1"
Cache-Control: private, no-store

{
  "id": "ord_101",
  "status": "draft",
  "currency": "VND",
  "total_amount_minor": 240000,
  "note": "Giao trong giờ hành chính",
  "links": {
    "self": "/v1/orders/ord_101",
    "items": "/v1/orders/ord_101/items"
  }
}
```

`Location` chỉ đến tài nguyên vừa tạo. Ví dụ dùng chính sách không lưu cache vì đơn hàng chứa dữ liệu riêng tư; không sao chép chính sách này cho mọi API mà không xem lại nhu cầu.

Trường tiền dùng số nguyên theo đơn vị nhỏ nhất đã thống nhất với mã tiền tệ. Không giả định mọi đồng tiền đều có hai chữ số thập phân, và không dùng số thực nhị phân cho phép tính tiền chính xác.

### PUT: thay thế tại một địa chỉ đã biết

Giả sử biểu diễn ghi của địa chỉ gồm đúng `recipient`, `line1`, `city`, `country_code` và trường tùy chọn `line2`:

```http
PUT /v1/orders/ord_101/shipping-address HTTP/1.1
Content-Type: application/json

{
  "recipient": "Nguyễn An",
  "line1": "12 Đường Mẫu",
  "city": "Hà Nội",
  "country_code": "VN"
}
```

Đây là yêu cầu thay toàn bộ trạng thái có thể ghi của địa chỉ, không phải “chỉ sửa những trường được gửi”. Nếu địa chỉ cũ có `line2`, việc bỏ `line2` trong PUT có nghĩa là địa chỉ mới không còn giá trị đó theo hợp đồng đã định. Thiếu trường bắt buộc phải bị từ chối.

Nếu endpoint cho phép tạo địa chỉ tại URL này khi chưa tồn tại, lần tạo trả `201`. Khi thay thế tài nguyên đã có, thường trả `200` kèm biểu diễn hoặc `204` không body. Endpoint cũng có thể chỉ cho cập nhật và trả `404` nếu tài nguyên chưa tồn tại, miễn hợp đồng được công bố rõ.

Phạm vi “toàn bộ” là trạng thái mà người gọi được phép ghi, không bao gồm các trường chỉ đọc như thời điểm tạo hoặc ID do máy chủ quản lý. Không dùng PUT như một PATCH trá hình vì điều đó làm hành vi của trường bị bỏ sót trở nên khó đoán.

### PATCH: công bố định dạng thay đổi

PATCH không tự định nghĩa body có nghĩa gì. Dịch vụ phải công bố định dạng được hỗ trợ. Ví dụ chọn JSON Merge Patch cho việc sửa ghi chú:

```http
PATCH /v1/orders/ord_101 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "ord_101-v1"

{"note": "Gọi trước khi giao"}
```

Với JSON Merge Patch:

- Trường không xuất hiện được giữ nguyên.
- `null` yêu cầu loại bỏ trường khỏi tài liệu đích, không mặc nhiên có nghĩa “lưu giá trị JSON null”.
- Một mảng được thay bằng mảng mới, không tự ghép từng phần tử theo ID.

Trong hợp đồng này, ghi chú là trường tùy chọn. `{"note": null}` xóa ghi chú và biểu diễn trả về sẽ bỏ trường `note`. Máy chủ vẫn phải từ chối việc xóa trường bắt buộc hay sửa trường chỉ đọc. Nếu nghiệp vụ cần phân biệt rõ “trường không tồn tại” với “trường tồn tại có giá trị null”, cần chọn mô hình hoặc định dạng patch phù hợp hơn.

Phép gán `note` về một giá trị cố định có thể được thiết kế lũy đẳng. Một thay đổi kiểu “tăng số lượng thêm 1” thì không. Vì thế không thể kết luận mọi PATCH đều gửi lại an toàn. Ngay cả khi tác động nghiệp vụ là lũy đẳng, yêu cầu gửi lại với `If-Match` cũ có thể nhận `412` sau lần cập nhật đầu tiên; cần phân biệt trạng thái cuối với mã phản hồi.

Không dùng một phần tử trong mảng làm tài nguyên theo chỉ số như `/items/0` nếu thứ tự có thể đổi. Dùng ID dòng hàng ổn định hoặc một tài nguyên con riêng.

### DELETE: phân biệt xóa với chuyển trạng thái

Xóa dòng hàng khỏi đơn nháp có thể dùng:

```http
DELETE /v1/orders/ord_101/items/itm_7 HTTP/1.1
```

Thành công có thể trả `204 No Content`. Gửi lại sau đó có thể trả `404` hoặc tiếp tục trả `204` theo chính sách công bố. Tác động mong muốn vẫn là dòng hàng không còn tồn tại trong tập này, nên tính lũy đẳng không bị phá vỡ chỉ vì mã phản hồi khác nhau.

`204` không kèm body JSON, kể cả `{}`. DELETE không mặc nhiên yêu cầu xóa vật lý mọi dữ liệu liên quan; chính sách lưu trữ và nghĩa nghiệp vụ cần được quy định riêng.

Trong ví dụ, hủy đơn không phải xóa đơn. Dùng DELETE cho thao tác hủy sẽ khiến người gọi khó phân biệt giữa “đã hủy nhưng vẫn có lịch sử” và “không còn tài nguyên”.

## 4. Biểu diễn nghiệp vụ mà không biến API thành danh sách động từ

Không phải nghiệp vụ nào cũng là sửa một trường đơn giản. Có hai hướng hợp lý để biểu diễn việc xác nhận đơn:

1. Cho cập nhật `status` nếu đây thực sự là thay đổi thuộc tính đơn giản, với các chuyển trạng thái được kiểm soát.
2. Mô hình hóa một lần xác nhận thành tài nguyên con khi nó có dữ liệu riêng như người thực hiện, thời điểm, kết quả hoặc lịch sử.

Bài này chọn hướng thứ hai:

```http
POST /v1/orders/ord_101/confirmations HTTP/1.1
Content-Type: application/json

{}
```

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_101/confirmations/cfm_5
Content-Type: application/json

{
  "id": "cfm_5",
  "order_id": "ord_101",
  "resulting_order_status": "confirmed",
  "links": {
    "self": "/v1/orders/ord_101/confirmations/cfm_5",
    "order": "/v1/orders/ord_101"
  }
}
```

Tạo xác nhận và chuyển trạng thái đơn phải nằm trong ranh giới nhất quán phù hợp. Với cùng một cơ sở dữ liệu, thường cần một giao dịch. Chỉ đổi tên `/confirmOrder` thành `/confirmations` mà vẫn có thể tạo hai lần xác nhận mâu thuẫn thì chưa giải quyết bài toán thiết kế.

Tương tự, một yêu cầu hủy có lý do và lịch sử có thể là `POST /orders/{id}/cancellations`. Không cần cung cấp đồng thời nhiều cách khác nhau để cùng chuyển trạng thái nếu không có lý do rõ ràng.

Danh từ không phải mục tiêu tự thân. Với một lệnh thực sự không có mô hình tài nguyên hữu ích, một endpoint thao tác được đặt tên và mô tả rõ vẫn có thể thực dụng. Đừng tạo tài nguyên giả với vòng đời khó hiểu chỉ để tránh động từ. Tuy nhiên, trước khi chọn kiểu lệnh, hãy hỏi liệu yêu cầu đó có danh tính, trạng thái hoặc kết quả đáng theo dõi hay không.

### Công việc nền là tài nguyên có vòng đời

Với xuất báo cáo dài, không giữ kết nối HTTP chờ toàn bộ tác vụ:

```http
POST /v1/exports HTTP/1.1
Content-Type: application/json

{"kind": "orders", "status": "confirmed"}
```

```http
HTTP/1.1 202 Accepted
Location: /v1/exports/exp_301
Content-Type: application/json

{
  "id": "exp_301",
  "status": "queued",
  "links": {"self": "/v1/exports/exp_301"}
}
```

`202` nói rằng yêu cầu đã được tiếp nhận để xử lý, không bảo đảm tác vụ sẽ thành công. Người gọi đọc tài nguyên tiến trình để thấy `queued`, `running`, `succeeded` hoặc `failed`. Khi hoàn tất, tài nguyên có thể cung cấp liên kết tải kết quả theo quyền của người gọi.

Việc ghi nhận công việc và đưa công việc sang hệ thống nền cần chịu được sự cố. Nếu đã trả `202` nhưng công việc chưa được lưu bền vững và bị mất khi tiến trình Python dừng, lời hứa của API không đáng tin. Có thể dùng hàng đợi bền vững hoặc mẫu outbox tùy kiến trúc. Không trả `202` chỉ vì hàm xử lý được khai báo `async`; bất đồng bộ trong mã không tự biến một request thành quy trình nền.

## 5. Thiết kế truy vấn tập hợp và biểu diễn trả về

### Tách danh tính khỏi cách chọn dữ liệu

```http
GET /v1/orders?status=draft&limit=20&cursor=opaque-token HTTP/1.1
Accept: application/json
```

URL `/orders` xác định tập tài nguyên. Các tham số query lọc và phân trang tập đó. Hợp đồng cần nêu rõ:

- Những bộ lọc nào được hỗ trợ và cách kết hợp chúng.
- Tên sắp xếp, chiều sắp xếp và trường hợp bằng nhau.
- Giá trị mặc định và giới hạn trên của `limit`.
- Cách xử lý bộ lọc không biết, sai kiểu hoặc giá trị không hợp lệ.
- Phạm vi dữ liệu phụ thuộc quyền truy cập, không chỉ phụ thuộc query.

Không nhận trực tiếp tên cột hay đoạn SQL từ query để nối vào câu lệnh. Dùng danh sách trường sắp xếp được phép và tham số hóa các giá trị truy vấn.

### Phân trang phải có thứ tự xác định

Ví dụ sắp theo `created_at` giảm dần, rồi `id` giảm dần để phá hòa. Cursor chỉ đến vị trí tiếp theo trong thứ tự đó. Nếu chỉ sắp theo một timestamp có thể trùng nhau, người gọi dễ nhận thiếu hoặc lặp phần tử.

```json
{
  "items": [
    {
      "id": "ord_101",
      "status": "draft",
      "currency": "VND",
      "total_amount_minor": 240000
    }
  ],
  "next_cursor": "next-opaque-token",
  "links": {
    "next": "/v1/orders?status=draft&limit=20&cursor=next-opaque-token"
  }
}
```

Cursor phải gắn với cách sắp xếp và bộ lọc thích hợp; không được trở thành cách vượt phạm vi phân quyền. Mã hóa base64 không phải mã hóa bảo mật. Nếu cursor mang dữ liệu cần chống sửa, cần có biện pháp xác thực tính toàn vẹn hoặc lưu trạng thái phía máy chủ.

Phân trang cursor không tự tạo ảnh chụp bất biến của dữ liệu. Nếu các bản ghi thay đổi trong lúc duyệt, cần công bố mức nhất quán. Với xuất dữ liệu phải đầy đủ, có thể cần snapshot hoặc một công việc xuất riêng thay vì dựa vào nhiều trang của dữ liệu đang thay đổi.

Offset vẫn phù hợp với dữ liệu nhỏ hoặc nhu cầu nhảy đến trang bất kỳ, nhưng offset lớn có thể tốn chi phí và các thay đổi xen giữa dễ làm dịch chuyển trang. Chọn theo nhu cầu, không theo khẩu hiệu.

### Tập rỗng không phải tài nguyên bị mất

- `GET /orders?status=draft` không có kết quả: `200` với `items: []`.
- `GET /orders/ord_missing` không có tài nguyên truy cập được: `404` theo chính sách của API.

Không trả `404` chỉ vì một bộ lọc hợp lệ không khớp phần tử nào. Không dùng `204` cho một collection rỗng nếu hợp đồng đã hứa trả cấu trúc chứa `items`, cursor và liên kết.

Không bắt buộc mọi trang phải có `total_count` chính xác. Đếm tổng có thể đắt hoặc nhanh lỗi thời. Nếu có tổng ước lượng, đặt tên và mô tả đúng bản chất thay vì trình bày như số chính xác.

### Giữ biểu diễn ổn định và vừa đủ

Biểu diễn danh sách có thể ngắn hơn biểu diễn chi tiết, nhưng phải được mô tả riêng. Tránh trả hàng nghìn dòng hàng khi người gọi chỉ cần danh sách đơn. Ngược lại, đừng buộc client gọi thêm một request cho từng trường nhỏ nếu một biểu diễn tổng hợp giải quyết tốt nhu cầu phổ biến.

Các liên kết giúp người gọi tìm tài nguyên liên quan mà không phải tự ghép mọi URL. Ví dụ dùng đối tượng `links` là quy ước của API trong bài, không phải khẳng định mọi API phải dùng đúng cấu trúc này.

## 6. Dùng mã trạng thái và lỗi như một phần hợp đồng

Một API trả `200` cho mọi trường hợp rồi nhét `success: false` vào body làm mất ý nghĩa của HTTP đối với client, proxy và công cụ giám sát.

| Tình huống | Mã thường dùng | Lưu ý |
| --- | --- | --- |
| Đọc hoặc cập nhật thành công có biểu diễn | `200 OK` | Body đúng schema đã công bố |
| Tạo tài nguyên thành công | `201 Created` | Cung cấp địa chỉ tài nguyên mới khi phù hợp |
| Tiếp nhận xử lý nền | `202 Accepted` | Có cách theo dõi kết quả |
| Thành công không có body | `204 No Content` | Không gửi JSON kèm theo |
| Biểu diễn chưa đổi theo điều kiện cache | `304 Not Modified` | Dành cho GET/HEAD có điều kiện; không có body biểu diễn |
| Cú pháp request không đọc được | `400 Bad Request` | Ví dụ JSON hỏng |
| Chưa có thông tin xác thực hợp lệ | `401 Unauthorized` | Có challenge `WWW-Authenticate` phù hợp |
| Có xác thực nhưng bị từ chối quyền | `403 Forbidden` | Có thể dùng chính sách che sự tồn tại bằng `404` |
| Không tìm thấy tài nguyên | `404 Not Found` | Không mặc nhiên tiết lộ tài nguyên của người khác |
| Phương thức không được hỗ trợ tại tài nguyên | `405 Method Not Allowed` | Có header `Allow` nêu phương thức hỗ trợ |
| Xung đột với trạng thái hiện tại | `409 Conflict` | Ví dụ sửa đơn đã xác nhận |
| Điều kiện `If-Match` không còn đúng | `412 Precondition Failed` | Không đồng nhất với mọi lỗi nghiệp vụ |
| Định dạng nội dung request không hỗ trợ | `415 Unsupported Media Type` | Ví dụ sai loại tài liệu PATCH |
| Nội dung đọc được nhưng không hợp lệ theo quy tắc đầu vào | `422 Unprocessable Content` | Đây là quy ước kiểm tra dữ liệu được chọn trong bài |
| Thiếu điều kiện cập nhật bắt buộc | `428 Precondition Required` | Chẳng hạn thiếu `If-Match` ở endpoint yêu cầu nó |
| Vượt giới hạn yêu cầu | `429 Too Many Requests` | Có thể thêm `Retry-After` nếu xác định được thời gian chờ |
| Lỗi không dự kiến ở máy chủ | `500 Internal Server Error` | Không lộ traceback, bí mật hay SQL |

Một dịch vụ có thể chọn `400` cho một số lỗi kiểm tra dữ liệu thay vì `422`. Cần chọn chính sách rõ, nhất quán và đồng bộ với tài liệu, schema, kiểm thử. Không dựa hoàn toàn vào mặc định framework rồi coi đó là quyết định nghiệp vụ đã được cân nhắc.

### Định dạng lỗi có thể xử lý bằng máy

Có thể dùng Problem Details với `Content-Type: application/problem+json`:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/order-state-conflict",
  "title": "Không thể thay đổi đơn hàng ở trạng thái hiện tại",
  "status": 409,
  "detail": "Chỉ đơn nháp mới được sửa ghi chú.",
  "instance": "/v1/orders/ord_101",
  "code": "ORDER_NOT_EDITABLE",
  "request_id": "req_7f2"
}
```

`type` định danh loại vấn đề; `code` và `request_id` ở đây là các trường mở rộng do ứng dụng quy định. Client nên dựa vào loại lỗi hoặc mã ổn định, không so sánh nguyên văn `detail` tiếng Việt. `status` trong body phải khớp mã HTTP thực tế.

Với lỗi theo trường, có thể công bố thêm danh sách `errors` chứa đường dẫn trường và mã lỗi ổn định. Tránh đưa dữ liệu nhạy cảm từ request vào thông báo lỗi hoặc log không được kiểm soát. Thông báo cụ thể giúp sửa lỗi, nhưng không nên tiết lộ tài nguyên mà người gọi không có quyền biết.

## 7. Xử lý gửi lại và cập nhật đồng thời

Hai vấn đề này thường bị nhầm lẫn:

- **Gửi lại:** một người gọi không biết yêu cầu trước đã thành công chưa.
- **Cập nhật đồng thời:** nhiều người gọi cùng sửa một phiên bản dữ liệu.

Khóa chống trùng giúp vấn đề thứ nhất. Điều kiện phiên bản và giao dịch giúp vấn đề thứ hai. Không có một header duy nhất tự giải quyết cả hai.

### POST và khóa chống trùng

Giả sử máy chủ đã tạo đơn nhưng phản hồi bị mất. Client gửi lại POST có thể tạo đơn thứ hai. API có thể hỗ trợ một hợp đồng khóa chống trùng, ví dụ header `Idempotency-Key`:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: 2d19f56a-70ea-4e79-b685-15fd2f333001

{"items": [{"product_id": "prd_8", "quantity": 2}]}
```

Để cơ chế có ý nghĩa, phải định nghĩa:

1. Khóa được giới hạn theo người gọi hoặc khách thuê và theo thao tác, không dùng chung tùy tiện giữa các khách hàng.
2. Cùng khóa và cùng nội dung yêu cầu trả lại kết quả của cùng một thao tác trong khoảng thời gian bảo đảm.
3. Cùng khóa nhưng khác nội dung bị từ chối với lỗi được công bố, chẳng hạn `409`.
4. Hai request cùng khóa đến đồng thời được phối hợp bằng lưu trữ và ràng buộc nguyên tử, không chỉ bằng một dictionary trong tiến trình Python.
5. Có thời hạn lưu khóa và chính sách rõ cho trường hợp đang xử lý, thất bại hoặc hết hạn.
6. Việc lưu kết quả chống trùng và tác động nghiệp vụ được phối hợp để không có khoảng trống tạo trùng khi tiến trình chết.

Chính sách chi tiết của khóa chống trùng là một phần hợp đồng dịch vụ; không giả định mọi máy chủ hỗ trợ header này hay có cùng hành vi. Nếu tác động đi qua hệ thống ngoài, cần cả chiến lược chống trùng ở ranh giới tương ứng. Một khóa lưu cục bộ không bảo đảm “đúng một lần” cho mọi tác động trong hệ phân tán.

Không tạo khóa mới khi chỉ đang thử gửi lại cùng thao tác sau lỗi mạng, vì khóa mới sẽ đại diện cho yêu cầu mới. Cũng không dùng lại một khóa cho một đơn mới mà người dùng thực sự muốn tạo.

### ETag và If-Match để tránh ghi đè mất dữ liệu

Hai người cùng đọc đơn phiên bản 7. Người A sửa ghi chú, sau đó người B gửi thay đổi dựa trên bản cũ. Nếu máy chủ chỉ ghi giá trị mới nhất mà không kiểm tra, thay đổi của A có thể bị mất.

Một luồng có điều kiện:

```http
GET /v1/orders/ord_101 HTTP/1.1
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "ord_101-v7"

{"id": "ord_101", "status": "draft", "note": "Ghi chú cũ"}
```

```http
PATCH /v1/orders/ord_101 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "ord_101-v7"

{"note": "Ghi chú mới"}
```

Nếu phiên bản vẫn khớp, cập nhật thành công, trả `200` với biểu diễn mới và ETag mới. Nếu tài nguyên đã đổi, trả `412` và không áp dụng thay đổi. Client đọc lại và quyết định hợp nhất, hiển thị xung đột hoặc yêu cầu người dùng xác nhận; không tự động ghi đè bằng bản cũ.

ETag là giá trị opaque đối với client. Ví dụ dùng nhãn phiên bản cho dễ đọc, nhưng client phải gửi lại đúng giá trị, gồm dấu ngoặc kép, thay vì tự tính phiên bản tiếp theo. `If-Match` dùng so sánh mạnh; không dùng một weak ETag dạng `W/"ord_101-v7"` làm cơ sở cho cơ chế cập nhật này.

ETag dùng làm validator phải thay đổi khi nội dung biểu diễn mà nó xác thực thay đổi. Nếu biểu diễn đơn nhúng cả dòng hàng, sửa dòng hàng cũng phải làm validator của biểu diễn đơn mất hiệu lực. Không chỉ tăng phiên bản khi một bảng duy nhất thay đổi rồi giả định toàn bộ JSON luôn được bảo vệ.

Ở tầng cơ sở dữ liệu, kiểm tra phiên bản và cập nhật phải nguyên tử. Mẫu dưới đây chỉ minh họa điều kiện ghi, không phải một endpoint hoàn chỉnh:

```sql
UPDATE orders
SET note = :note,
    version = version + 1
WHERE id = :order_id
  AND tenant_id = :tenant_id
  AND version = :expected_version
  AND status = 'draft';
```

Số dòng cập nhật phải được kiểm tra. Không có dòng bị sửa có thể do không tồn tại, không đúng phạm vi quyền, sai phiên bản hoặc sai trạng thái; tầng nghiệp vụ cần phân loại lỗi theo chính sách và ranh giới giao dịch phù hợp. Không được suy ra tất cả là `412` rồi bỏ qua phân quyền.

Cách “SELECT để kiểm tra, sau đó UPDATE không kèm điều kiện” tạo cửa sổ tranh chấp. Việc route được chạy bởi một worker Python, nhiều worker WSGI hay nhiều tiến trình ASGI không thay đổi yêu cầu phải giữ tính đúng đắn tại tầng lưu trữ.

### Đừng nhầm điều kiện cập nhật với điều kiện cache

- `If-Match` phục vụ tình huống chỉ thực hiện thao tác khi validator còn khớp.
- `If-None-Match` trên GET/HEAD cho phép trả `304` khi biểu diễn chưa thay đổi và client có thể dùng bản đã lưu.

Dữ liệu riêng tư cần chính sách cache phù hợp. Validator không tự cấp quyền truy cập và `304` không phải cách bỏ qua kiểm tra xác thực hay phân quyền.

## 8. Chuyển thiết kế thành hợp đồng cho ứng dụng Python

### Tách đầu vào, nghiệp vụ và biểu diễn

Một tổ chức mã hợp lý có ba trách nhiệm:

```text
HTTP adapter
  đọc path/query/header/body, xác thực định dạng, ánh xạ lỗi sang HTTP
       ↓
Application/domain service
  kiểm tra quyền và quy tắc nghiệp vụ, điều phối giao dịch và tác vụ
       ↓
Repository và dịch vụ ngoài
  truy vấn theo phạm vi quyền, cập nhật có điều kiện, lưu bền vững
```

Biên giới chính xác có thể khác nhau giữa các dự án, nhưng không nên để route chỉ gọi `setattr` cho mọi khóa trong JSON. Đó là cách dễ vô tình cho phép sửa chủ sở hữu, tổng tiền hoặc trạng thái quản trị.

Ví dụ Python dưới đây chỉ minh họa bộ chuyển đổi sang tài liệu công khai, không phải máy chủ HTTP hoàn chỉnh. Mã sử dụng cú pháp kiểu của Python 3.10 trở lên:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class OrderView:
    id: str
    status: str
    currency: str
    total_amount_minor: int
    note: str | None


def order_document(order: OrderView) -> dict[str, object]:
    path = f"/v1/orders/{order.id}"
    result: dict[str, object] = {
        "id": order.id,
        "status": order.status,
        "currency": order.currency,
        "total_amount_minor": order.total_amount_minor,
        "links": {
            "self": path,
            "items": f"{path}/items",
        },
    }
    if order.note is not None:
        result["note"] = order.note
    return result
```

Đoạn mã cố ý không công khai mọi thuộc tính lưu trữ. ID ở đây được máy chủ cấp theo một bảng ký tự an toàn cho path; nếu ID có thể chứa ký tự dành riêng của URL, cần mã hóa đúng thành một path segment thay vì ghép chuỗi thô.

`OrderView` không phải schema đầu vào để tạo hoặc sửa đơn. Schema ghi nên khai báo riêng các trường được phép, quy tắc độ dài, kiểu số lượng và cách xử lý trường lạ. Trong ví dụ, từ chối trường ghi không biết giúp phát hiện lỗi gõ và ngăn sửa nhầm thuộc tính không được phép.

### Bảng hợp đồng trước khi viết router

| Endpoint | Đầu vào chính | Thành công | Lỗi đáng kiểm thử |
| --- | --- | --- | --- |
| `POST /v1/orders` | Dòng hàng và ghi chú tùy chọn | `201`, Location, biểu diễn đơn | Dữ liệu sai, sản phẩm không hợp lệ, khóa chống trùng xung đột |
| `GET /v1/orders` | Bộ lọc, limit, cursor | `200`, tập kết quả và trang tiếp | Cursor sai, limit vượt hợp đồng, rò dữ liệu khác phạm vi |
| `GET /v1/orders/{id}` | ID và danh tính người gọi | `200`, ETag | Không tìm thấy hoặc không có quyền |
| `PATCH /v1/orders/{id}` | Merge Patch, If-Match bắt buộc | `200`, biểu diễn và ETag mới | `415`, `422`, `428`, `412`, `409` |
| `PUT /v1/orders/{id}/shipping-address` | Đầy đủ địa chỉ có thể ghi | `201`, `200` hoặc `204` theo trường hợp đã công bố | Thiếu trường, trạng thái đơn không cho sửa |
| `DELETE /v1/orders/{id}/items/{item_id}` | ID đơn và dòng hàng | `204` | Dòng không thuộc đơn, đơn không cho sửa |
| `POST /v1/orders/{id}/confirmations` | Yêu cầu xác nhận | `201`, Location | Đơn không còn ở trạng thái cho phép xác nhận |
| `POST /v1/exports` | Tiêu chí xuất dữ liệu | `202`, URL theo dõi | Bộ lọc không hợp lệ, không có quyền xuất |

Bảng này là điểm xuất phát để viết OpenAPI, schema xác thực và kiểm thử tích hợp. Khi tài liệu và mã khác nhau, cần sửa nguồn sai và thêm kiểm thử, không coi tài liệu chỉ là ví dụ tham khảo.

Nếu dùng framework tự sinh OpenAPI, vẫn phải kiểm tra response body, status code, header và media type thực tế. Một khai báo `response_model` không tự chứng minh rằng cập nhật có điều kiện, phân quyền và chống tạo trùng đã đúng.

### Các ca kiểm thử hợp đồng quan trọng

Không chỉ kiểm tra “gọi endpoint nhận 200”. Ít nhất cần bao phủ:

1. Tạo đơn trả `201`, `Location` trỏ đến đơn có thể đọc được bởi đúng người gọi; ID và trạng thái trong body nhất quán.
2. Gửi lại yêu cầu tạo với cùng khóa chống trùng không tạo đơn thứ hai trong phạm vi bảo đảm; cùng khóa với body khác bị từ chối.
3. GET không chuyển trạng thái đơn hay kích hoạt hành động nghiệp vụ.
4. Collection không có kết quả trả `200` và `items: []`; tài nguyên không tồn tại đi theo chính sách `404`.
5. PUT thiếu một trường địa chỉ bắt buộc bị từ chối; trường tùy chọn bị bỏ được xử lý đúng nghĩa thay thế.
6. PATCH không gửi `note` thì giữ nguyên; `note: null` xóa ghi chú; sửa `total_amount_minor` hoặc `owner_id` bị từ chối.
7. Hai cập nhật dùng cùng ETag không thể âm thầm ghi đè nhau; yêu cầu có điều kiện cũ bị từ chối.
8. DELETE thành công không có body; gửi lại không tái tạo dòng hàng hay gây tác động bổ sung ngoài ý muốn.
9. Dòng hàng thuộc đơn khác không thể bị sửa qua một URL có `order_id` giả.
10. Xác nhận đồng thời không tạo kết quả nghiệp vụ trùng; đơn đã xác nhận không còn sửa được như đơn nháp.
11. Phân trang có thứ tự xác định; cursor không cho phép vượt phạm vi khách thuê; trường hợp dữ liệu đổi giữa các trang có hành vi được công bố.
12. Tác vụ xuất thất bại vẫn có trạng thái theo dõi được, không biến mất sau khi đã được tiếp nhận.

Các kiểm thử liên quan giao dịch và đồng thời cần chạy với tầng lưu trữ đủ giống môi trường triển khai. Một mock luôn trả thành công không chứng minh được tính nguyên tử của cập nhật hoặc ràng buộc chống trùng.

## 9. Sản phẩm mẫu: tạo và đọc đơn qua một ứng dụng WSGI tối giản

**Bối cảnh và đầu vào:** Một công cụ nội bộ cần tạo đơn nháp gồm hai đơn vị sản phẩm `prd_8`, đơn giá `120000` VND. Lát cắt này triển khai đúng hai khả năng: POST vào collection và GET/HEAD một đơn theo URL do máy chủ cấp. Danh mục giá do máy chủ giữ; ghi chú tùy chọn dài tối đa 500 ký tự, mỗi đơn có 1–50 dòng, số lượng mỗi dòng là số nguyên 1–100.

Đây là bản chạy thử **một người dùng trên loopback**, dùng bộ nhớ và máy chủ phát triển `wsgiref`, không cần cài thư viện ngoài. Nó không có xác thực, lưu bền vững, cập nhật hay chống trùng POST; không đưa lên Internet hoặc dùng dữ liệu thật. Các hợp đồng PATCH, xác nhận và xuất báo cáo ở các phần trên là bước mở rộng, không phải tính năng đã có trong sản phẩm nhỏ này.

### Mã ứng dụng hoàn chỉnh

Lưu thành `app.py`, dùng Python 3.10 trở lên:

```python
import json
from http import HTTPStatus
from uuid import uuid4
from wsgiref.simple_server import make_server


CATALOG = {"prd_8": 120000}
ORDERS: dict[str, dict[str, object]] = {}


def reply(start_response, method, status, document, extra=(), problem=False):
    payload = json.dumps(document, ensure_ascii=False).encode("utf-8")
    media = "application/problem+json" if problem else "application/json"
    headers = [
        ("Content-Type", media),
        ("Content-Length", str(len(payload))),
        ("Cache-Control", "private, no-store"),
        *extra,
    ]
    start_response(f"{status} {HTTPStatus(status).phrase}", headers)
    return [] if method == "HEAD" else [payload]


def app(environ, start_response):
    method = environ["REQUEST_METHOD"]
    path = environ.get("PATH_INFO", "")

    def fail(status, detail, extra=()):
        return reply(start_response, method, status, {
            "type": "about:blank",
            "title": HTTPStatus(status).phrase,
            "status": status,
            "detail": detail,
            "instance": path,
        }, extra, problem=True)

    if path == "/v1/orders":
        if method != "POST":
            return fail(405, "Collection này chỉ triển khai tạo đơn.",
                        (("Allow", "POST"),))
        media = environ.get("CONTENT_TYPE", "").split(";", 1)[0].strip().lower()
        if media != "application/json":
            return fail(415, "Cần Content-Type application/json.")
        try:
            size = int(environ.get("CONTENT_LENGTH") or "0")
        except ValueError:
            return fail(400, "Content-Length không hợp lệ.")
        if size <= 0:
            return fail(400, "Cần body JSON với Content-Length dương.")
        if size > 8192:
            return fail(413, "Body vượt giới hạn 8192 byte của bản thử.")
        try:
            data = json.loads(environ["wsgi.input"].read(size).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return fail(400, "Không đọc được JSON UTF-8.")
        if not isinstance(data, dict) or set(data) - {"items", "note"}:
            return fail(422, "Chỉ chấp nhận object với items và note tùy chọn.")
        items = data.get("items")
        if not isinstance(items, list) or not 1 <= len(items) <= 50:
            return fail(422, "items cần có từ 1 đến 50 dòng hàng.")
        if "note" in data and (
            not isinstance(data["note"], str) or len(data["note"]) > 500
        ):
            return fail(422, "note khi tạo phải là chuỗi tối đa 500 ký tự.")
        total = 0
        rows = []
        for item in items:
            if not isinstance(item, dict) or set(item) != {"product_id", "quantity"}:
                return fail(422, "Mỗi dòng cần đúng product_id và quantity.")
            product = item["product_id"]
            quantity = item["quantity"]
            if not isinstance(product, str) or product not in CATALOG:
                return fail(422, "Sản phẩm không thuộc danh mục được phép.")
            if type(quantity) is not int or not 1 <= quantity <= 100:
                return fail(422, "quantity phải là số nguyên từ 1 đến 100.")
            total += CATALOG[product] * quantity
            rows.append({"product_id": product, "quantity": quantity})
        order_id = f"ord_{uuid4().hex}"
        location = f"/v1/orders/{order_id}"
        order = {
            "id": order_id, "status": "draft", "currency": "VND",
            "total_amount_minor": total, "items": rows,
            "links": {"self": location},
        }
        if "note" in data:
            order["note"] = data["note"]
        ORDERS[order_id] = order
        return reply(start_response, method, 201, order, (("Location", location),))

    prefix = "/v1/orders/"
    if path.startswith(prefix):
        order_id = path[len(prefix):]
        order = ORDERS.get(order_id)
        if order is None:
            return fail(404, "Không tìm thấy đơn hàng.")
        if method not in {"GET", "HEAD"}:
            return fail(405, "Đơn này chỉ hỗ trợ đọc trong bản thử.",
                        (("Allow", "GET, HEAD"),))
        return reply(start_response, method, 200, order)
    return fail(404, "Không có tài nguyên tại đường dẫn này.")


if __name__ == "__main__":
    with make_server("127.0.0.1", 8000, app) as server:
        print("API thử nghiệm tại http://127.0.0.1:8000")
        server.serve_forever()
```

### Luồng đầu-cuối và kết quả đối chiếu

Chạy `python app.py` trong terminal thứ nhất. Lưu đoạn dưới thành `client.py` và chạy `python client.py` ở terminal thứ hai trong khi máy chủ còn hoạt động:

```python
import json
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def call(method, path, document=None):
    body = None if document is None else json.dumps(document).encode("utf-8")
    request = Request("http://127.0.0.1:8000" + path, data=body, method=method,
                      headers={"Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=3) as response:
            return response.status, response.headers, json.load(response)
    except HTTPError as error:
        with error:
            return error.code, error.headers, json.load(error)


status, headers, order = call("POST", "/v1/orders", {
    "items": [{"product_id": "prd_8", "quantity": 2}], "note": "Gọi trước",
})
location = headers["Location"]
print(status, location == order["links"]["self"],
      order["status"], order["total_amount_minor"])
status, _, stored = call("GET", location)
print(status, stored == order)
status, _, _ = call("POST", "/v1/orders", {
    "items": [{"product_id": "prd_8", "quantity": 0}],
})
print(status)
status, _, _ = call("GET", "/v1/orders/ord_missing")
print(status)
```

Đầu ra dự kiến, không phụ thuộc UUID được cấp:

```text
201 True draft 240000
200 True
422
404
```

Luồng này đi từ body tạo đơn đến `Location`, rồi đọc đúng tài nguyên đó; hai yêu cầu lỗi kiểm tra rằng thất bại không bị che bằng `200`. Đơn có số lượng 0 không được thêm vào `ORDERS`. Dừng và chạy lại máy chủ sẽ mất toàn bộ đơn, nên URL đã cấp trước đó không còn tra được trong bản thử.

### Phân tích các quyết định thiết kế

1. **Một collection, một danh tính chính thức:** POST cấp UUID và trả `201` với `Location`; client dùng liên kết trả về thay vì tự đoán ID. GET/HEAD không có nhánh sửa dữ liệu, còn phương thức chưa triển khai trả `405` kèm `Allow`.
2. **Giá và schema ghi do máy chủ kiểm soát:** Chỉ nhận `items`, `note`, tự tính `2 × 120000 = 240000`; gửi `status` hoặc `total_amount_minor` bị từ chối. Kiểm tra `type(quantity) is int` còn loại `true`, vì trong Python `bool` là lớp con của `int`.
3. **Biểu diễn và lỗi có hợp đồng:** Đơn trả tiền nguyên kèm `currency`; lỗi dùng media type Problem Details với mã HTTP khớp `status`. HEAD có `Content-Length` như GET nhưng không trả body.
4. **Giới hạn triển khai được nói rõ:** Bộ nhớ và một tiến trình đủ cho luồng học tập này, không bảo đảm chống trùng hoặc tồn tại sau khởi động lại. Trước khi triển khai nhiều người dùng phải bổ sung xác thực/phạm vi quyền, lưu trữ bền vững và cơ chế nguyên tử đã nêu ở mục 7; không coi dictionary là giải pháp phân tán.

**Nhánh biên:** `quantity: 0`, `quantity: true`, sản phẩm lạ hoặc trường ghi không biết trả `422`; JSON hỏng trả `400`, sai media type trả `415`, body quá lớn trả `413`. Giá trị `note: null` không hợp lệ khi **tạo** trong lát cắt này; quy tắc null để xóa của Merge Patch chỉ áp dụng cho endpoint PATCH khi triển khai nó. POST gửi lại vẫn có thể tạo hai đơn vì bản thử chưa công bố hỗ trợ khóa chống trùng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| `GET /orders/{id}/confirm` chuyển trạng thái | Coi route như tên hàm; trình tải trước hoặc lần đọc lại có thể thực hiện hành động nghiệp vụ | Dùng POST tạo tài nguyên xác nhận, kiểm tra chuyển trạng thái trong giao dịch; giữ GET chỉ đọc |
| PUT bỏ `line2` nhưng máy chủ vẫn giữ giá trị cũ | Triển khai thay thế như cập nhật một phần; client không biết dữ liệu nào còn tồn tại | Khai báo đầy đủ schema ghi của địa chỉ, xóa trường tùy chọn bị bỏ theo hợp đồng; dùng PATCH nếu chỉ định sửa phần gửi lên |
| `note: null` trong Merge Patch được lưu thành JSON null | Nhầm định dạng thay đổi với JSON thông thường; biểu diễn không còn đúng nghĩa xóa đã hứa | Loại bỏ trường `note`; trường không gửi thì giữ nguyên, không cho xóa trường bắt buộc |
| Lỗi luôn trả `200`, hoặc `204` vẫn có `{}` | Chỉ nhìn body mà bỏ qua ngữ nghĩa HTTP; client và công cụ giám sát phân loại sai | Ánh xạ lỗi sang mã phù hợp, đồng bộ `status` trong Problem Details; `204` phải không có body |
| Tra `item_id` mà không ràng buộc `order_id` và người sở hữu | Tin vào URL hoặc ID khó đoán thay vì kiểm tra quyền; có thể sửa dòng của đơn khác | Truy vấn theo cả quan hệ cha–con và phạm vi quyền, trả `403`/`404` theo chính sách nhưng không tiết lộ dữ liệu |
| Mỗi lần gửi lại POST lại sinh khóa chống trùng mới | Không giữ danh tính của thao tác; lỗi mạng có thể tạo nhiều đơn | Giữ cùng khóa cho cùng thao tác, ràng buộc khóa với người gọi và nội dung, lưu kết quả nguyên tử với tác động nghiệp vụ |
| SELECT kiểm tra ETag rồi UPDATE không có điều kiện phiên bản | Có khoảng trống tranh chấp giữa đọc và ghi; thay đổi của người khác bị ghi đè | UPDATE theo phạm vi quyền và phiên bản trong ranh giới nguyên tử, kiểm tra số dòng; ETag cũ trả `412`, không tự ghi đè |

## Bài thực hành

### Bài 1. Lập bảng hợp đồng cơ bản

Đầu vào: dịch vụ `/v1` quản lý đơn; cần tạo đơn với ID do máy chủ cấp, đọc đơn `ord_101`, đọc tập đơn nháp không có kết quả, thay đầy đủ địa chỉ đã tồn tại và xóa dòng `itm_7` thuộc đơn nháp `ord_101`. Địa chỉ khi thay trả lại biểu diễn; xóa dòng không trả body.

Đầu ra: bảng 5 hàng gồm URL, phương thức, mã thành công và body/header quan trọng. Không sử dụng động từ CRUD trong URL; phân biệt rõ tập rỗng với tài nguyên không tồn tại.

### Bài 2. Phân biệt bỏ trường, null và sai định dạng

Xét **bốn ca độc lập**, mỗi ca bắt đầu từ đơn nháp `ord_101` có `note: "Cũ"`, `total_amount_minor: 240000`, ETag `"ord_101-v7"`. Mọi request đều được xác thực, đúng phạm vi quyền và có `If-Match` khớp; chỉ `note` được sửa, trường ghi lạ bị từ chối với `422`.

| Ca | Content-Type | Body PATCH |
| --- | --- | --- |
| A | `application/merge-patch+json` | `{}` |
| B | `application/merge-patch+json` | `{"note": null}` |
| C | `application/merge-patch+json` | `{"total_amount_minor": 1}` |
| D | `application/json` | `{"note": "Mới"}` |

Đầu ra: mã phản hồi và trạng thái `note`/tổng tiền sau mỗi ca. Endpoint trả `200` kèm biểu diễn khi áp dụng hợp lệ, kể cả patch rỗng; không yêu cầu suy đoán ETag mới cho patch không đổi dữ liệu.

### Bài 3. Không ghi đè khi có tranh chấp

Đầu vào: A và B cùng đọc đơn nháp `ord_101` với ETag `"ord_101-v7"`. A PATCH ghi chú thành `"Giao sáng"` thành công, máy chủ trả ETag `"ord_101-v8"`. B sau đó PATCH thành `"Giao chiều"` với ETag cũ. Trong một ca khác, C gửi PATCH hợp lệ về định dạng nhưng không có `If-Match` tới đơn nháp còn sửa được; endpoint yêu cầu header này.

Đầu ra: bảng kết quả cho A, B, C và ghi chú cuối sau A/B; viết thêm một câu UPDATE có điều kiện gồm ID, người sở hữu, phiên bản, trạng thái. Nêu cách client B tiếp tục mà không tự ghi đè thay đổi của A. Không coi ba request này là một bài toán chống tạo đơn trùng.

### Bài 4. Thiết kế tổng hợp dịch vụ đơn hàng

Bạn mở rộng dịch vụ với yêu cầu sau:

- Người dùng chỉ xem và sửa đơn thuộc phạm vi của mình.
- Đơn nháp có thể sửa ghi chú và địa chỉ; đơn đã xác nhận không được sửa bằng các thao tác đó.
- Người dùng cần xuất danh sách đơn đã xác nhận. Việc xuất có thể mất lâu và đôi khi thất bại.
- Kết nối mạng không ổn định nên người gọi có thể gửi lại yêu cầu tạo đơn.
- Hai nhân viên có thể cùng mở và sửa một đơn nháp.

Để có thể tự nghiệm thu, dùng đơn `ord_101` thuộc người dùng A, dòng `itm_7` thuộc đơn đó và một người dùng B không có quyền xem đơn. Số lượng sản phẩm phải là số nguyên dương; thao tác PATCH ghi chú bắt buộc có `If-Match`. Đầu ra là một bản hợp đồng ngắn gồm sáu phần:

1. Danh sách tài nguyên cùng URL chính thức, có phân biệt collection, item và tài nguyên công việc nền.
2. Phương thức và mã phản hồi cho tạo, đọc, sửa ghi chú, thay địa chỉ và xuất báo cáo.
3. Quy tắc cho `note` bị bỏ khỏi PATCH và `note: null`.
4. Cơ chế chống tạo đơn trùng và cơ chế chống ghi đè thay đổi, giải thích vì sao cần cả hai.
5. Một lỗi kiểm tra dữ liệu, một lỗi xung đột trạng thái và một lỗi điều kiện phiên bản.
6. Một ca kiểm thử cho việc đoán ID tài nguyên của người khác.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Một bảng đáp ứng yêu cầu:

| Ý định | Phương thức và URL | Thành công | Body/header |
| --- | --- | --- | --- |
| Tạo đơn | `POST /v1/orders` | `201` | Biểu diễn đơn và `Location` của đơn mới |
| Đọc một đơn | `GET /v1/orders/ord_101` | `200` | Biểu diễn, ETag nếu hợp đồng hỗ trợ cập nhật có điều kiện |
| Đọc tập nháp rỗng | `GET /v1/orders?status=draft` | `200` | `items: []` trong cấu trúc collection |
| Thay địa chỉ có sẵn | `PUT /v1/orders/ord_101/shipping-address` | `200` | Biểu diễn địa chỉ sau thay thế |
| Xóa dòng | `DELETE /v1/orders/ord_101/items/itm_7` | `204` | Không body |

Collection vẫn tồn tại khi không có phần tử, nên không trả `404`. PUT ở đề bài là thay địa chỉ đã có và trả biểu diễn, vì vậy không chọn `201` hoặc `204` cho chính ca này.

**Bài 2.** A trả `200`, giữ `note: "Cũ"` và tổng tiền `240000`, vì không có trường nào được thay đổi. B trả `200`, bỏ trường `note`, tổng tiền không đổi, vì null mang nghĩa loại bỏ trường trong Merge Patch. C trả `422`, dữ liệu giữ nguyên vì tổng tiền chỉ đọc. D trả `415`, dữ liệu giữ nguyên vì định dạng JSON thông thường không phải media type PATCH mà endpoint công bố. Bốn ca độc lập, không lấy việc xóa note ở B làm đầu vào cho C hoặc D.

**Bài 3.** Kết quả theo điều kiện đầu vào:

| Request | Mã phản hồi | Kết quả |
| --- | --- | --- |
| A, phiên bản còn khớp | `200` | Ghi chú `"Giao sáng"`, ETag `"ord_101-v8"` |
| B, dùng phiên bản cũ sau A | `412` | Không sửa; ghi chú vẫn là `"Giao sáng"` |
| C, ca riêng thiếu If-Match | `428` | Không sửa vì thiếu điều kiện bắt buộc |

B phải đọc lại bản mới, hiển thị hoặc hợp nhất xung đột theo lựa chọn người dùng, rồi gửi điều kiện mới nếu còn muốn thay đổi. Không được chỉ thay header rồi tự động gửi lại nội dung cũ.

```sql
UPDATE orders
SET note = :note, version = version + 1
WHERE id = :order_id
  AND owner_id = :authenticated_owner_id
  AND version = :expected_version
  AND status = 'draft';
```

Điều kiện ghi phải nguyên tử và kiểm tra số dòng bị tác động; nếu không có dòng, cần phân loại nguyên nhân trong ranh giới giao dịch và chính sách quyền, không mặc định mọi thất bại đều là sai phiên bản. Khóa chống trùng không giải quyết tranh chấp này vì A/B là hai ý định sửa khác nhau.

**Bài 4.** Sáu phần của hợp đồng có thể đối chiếu như sau:

1. Collection `/v1/orders`, item `/v1/orders/{id}`, địa chỉ đơn nhất `/v1/orders/{id}/shipping-address`; việc xuất có collection `/v1/exports` và tiến trình `/v1/exports/{id}`. Tài nguyên công việc có danh tính riêng để theo dõi thất bại hoặc thành công.
2. Tạo đơn dùng POST với `201`; đọc dùng GET với `200`; sửa ghi chú dùng PATCH có định dạng công bố với `200`; thay địa chỉ dùng PUT, trả `200` khi thay địa chỉ đã có và trả biểu diễn. Yêu cầu xuất nền dùng POST với `202` và URL theo dõi; đọc trạng thái công việc dùng GET với `200`, kể cả khi trạng thái nghiệp vụ là `failed`.
3. Nếu dùng hợp đồng Merge Patch của bài, bỏ `note` nghĩa là không thay đổi, còn `note: null` nghĩa là loại bỏ ghi chú. Đây không phải quy tắc của mọi body JSON.
4. Khóa chống trùng nhận diện lần tạo được gửi lại; ETag và `If-Match` kiểm tra bản dữ liệu mà người sửa đã dựa vào. Hai cơ chế không thay thế nhau; mỗi cơ chế cần phối hợp với lưu trữ nguyên tử ở đúng ranh giới.
5. Có thể chọn `422` khi số lượng không hợp lệ, `409` khi sửa đơn đã xác nhận và `412` khi ETag không còn khớp trên đơn đang được phép sửa. Thiếu `If-Match` bắt buộc ở ca hợp lệ khác trả `428`; tài liệu phải phân biệt các lý do này.
6. Cho B gọi GET và PATCH tới `/v1/orders/ord_101`, cũng như DELETE dòng `itm_7`. Xác nhận nhận `403` hoặc `404` theo chính sách, không có biểu diễn riêng tư và dữ liệu A giữ nguyên. Kiểm tra cả collection không trả đơn của A, vì bảo vệ item nhưng để collection rò dữ liệu vẫn là lỗi quyền.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một tài nguyên đơn hàng có thể tổng hợp nhiều bảng mà không cần công khai từng bảng?
2. Một GET có ghi log vận hành có mất tính an toàn không? Nếu GET xác nhận đơn thì sao?
3. DELETE lần đầu trả `204`, lần hai trả `404`: điều này có tự chứng minh DELETE không lũy đẳng không?
4. Khi nào nên mô hình hóa xác nhận đơn thành tài nguyên con thay vì chỉ cho sửa `status`?
5. `202 Accepted` khác gì trạng thái `succeeded` của một tài nguyên công việc? Khai báo hàm `async` có đủ để trả `202` không?
6. Vì sao cursor có thứ tự ổn định vẫn chưa bảo đảm một bản xuất dữ liệu là snapshot nhất quán?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Tài nguyên là danh tính/hợp đồng công khai, còn bảng là cách lưu trữ. Việc tổng hợp cho phép đổi cấu trúc nội bộ mà vẫn giữ biểu diễn cần thiết; công khai mọi bảng sẽ buộc client vào chi tiết triển khai và dễ lộ trường nội bộ.
2. Không, log là tác dụng phụ vận hành, không phải thay đổi nghiệp vụ mà người gọi yêu cầu. GET xác nhận đơn thì sai vì nó yêu cầu thay đổi trạng thái nghiệp vụ và có thể bị kích hoạt khi tải trước hoặc đọc lại.
3. Không. Tính lũy đẳng nói về tác động chủ định, không yêu cầu phản hồi giống nhau; sau cả hai lần, dòng vẫn không còn trong tập. Tuy nhiên, gửi lại mà gây thêm tác động nghiệp vụ ngoài ý muốn thì phải xem lại thiết kế.
4. Khi lần xác nhận có dữ liệu, danh tính hoặc lịch sử riêng như người thực hiện, thời điểm và kết quả. Tài nguyên con làm rõ vòng đời đó nhưng không thay cho giao dịch bảo đảm trạng thái đơn và xác nhận nhất quán.
5. `202` chỉ xác nhận tiếp nhận để xử lý, còn `succeeded` là kết quả cuối đã đạt. Một hàm async chỉ nói về cách thực thi; muốn hứa xử lý nền cần ghi nhận công việc đáng tin cậy, cơ chế chạy và URL theo dõi cả khi thất bại.
6. Thứ tự ổn định giải quyết vị trí duyệt và phá hòa, không ngăn bản ghi thay đổi hoặc rời bộ lọc giữa các trang. Một bản xuất cần nhất quán có thể phải dùng snapshot hoặc công việc xuất riêng với mức nhất quán được công bố.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi tài nguyên có URL chính thức và ID ổn định, không đưa bí mật hay thông tin cá nhân vào path/query.
- [ ] GET/HEAD không thay đổi nghiệp vụ; phương thức không được hỗ trợ trả `405` với `Allow` phù hợp.
- [ ] Schema ghi tách biểu diễn đọc, từ chối trường chỉ đọc và không tin giá/tổng tiền do client gửi.
- [ ] PUT quy định rõ trường bị bỏ; PATCH công bố media type, nghĩa null, xử lý mảng và trường bắt buộc.
- [ ] Collection rỗng vẫn trả cấu trúc đã hứa; phân trang có thứ tự phá hòa và giới hạn đầu vào được kiểm thử.
- [ ] Mọi item, collection và URL lồng nhau đều kiểm tra phạm vi quyền lẫn quan hệ cha–con.
- [ ] POST có chính sách gửi lại rõ; nếu hứa chống trùng thì kiểm thử cùng khóa/cùng body, khác body và request đồng thời.
- [ ] Cập nhật có điều kiện kiểm tra phiên bản nguyên tử; kiểm thử ETag cũ, thiếu điều kiện và trạng thái không cho sửa.
- [ ] Mã HTTP, body lỗi và media type nhất quán; `204` không body, lỗi không lộ traceback hoặc dữ liệu riêng tư.
- [ ] Công việc trả `202` đã được ghi nhận tin cậy, có URL theo dõi cả nhánh thành công lẫn thất bại; giới hạn của mã minh họa không bị nhầm thành bảo đảm triển khai.

## Kết luận

Một thiết kế API tốt làm cho tài nguyên có danh tính ổn định, URL thể hiện quan hệ vừa đủ và phương thức giữ đúng ngữ nghĩa HTTP. PUT không phải PATCH, hủy không mặc nhiên là DELETE, `202` không phải lời xác nhận công việc đã xong và `200` không phải mã chung cho mọi kết quả.

Trước khi viết router Python, hãy chốt vòng đời nghiệp vụ, biểu diễn công khai, hợp đồng lỗi, quy tắc gửi lại và cập nhật đồng thời. Khi các quyết định đó rõ, framework chỉ còn là công cụ triển khai một hợp đồng có thể giải thích và kiểm thử được.

## Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): Tra cứu phương thức, tính an toàn/lũy đẳng, mã trạng thái và các điều kiện HTTP như If-Match.
- [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789): Tra cứu ý nghĩa PATCH, yêu cầu áp dụng thay đổi nguyên tử và công bố định dạng patch.
- [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396): Tra cứu thuật toán giữ trường vắng mặt, loại bỏ trường bằng null và thay toàn bộ mảng.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): Tra cứu cấu trúc lỗi, media type và quy tắc sử dụng các trường mở rộng cho lỗi API.
