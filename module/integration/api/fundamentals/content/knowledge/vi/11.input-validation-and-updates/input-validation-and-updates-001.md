# Phân bổ dữ liệu vào path, query, header và body

Trong học phần **INTEGRATION_API_FUNDAMENTALS**, API được xem là một **hợp đồng giao tiếp giữa các hệ thống**: bên gọi phải biết gửi dữ liệu gì, ở đâu, theo định dạng nào; bên nhận phải biết cách diễn giải, kiểm tra và phản hồi. Bài này thuộc chương **Tiếp nhận đầu vào, kiểm tra hợp lệ và cập nhật**, tập trung vào quyết định thiết kế rất cơ bản nhưng ảnh hưởng trực tiếp đến tính rõ ràng, khả năng tương thích, bảo mật, hiệu năng và độ tin cậy: **đặt từng loại dữ liệu vào path, query, header hay body của HTTP request**.

Sau bài học, bạn có thể:

- Phân biệt vai trò của path, query, header và body, kể cả trong các yêu cầu tạo hoặc cập nhật tài nguyên.
- Chọn vị trí tham số theo ý nghĩa của nó trong hợp đồng API, thay vì theo sự tiện lợi của framework.
- Đặc tả và kiểm tra đầu vào theo từng vị trí; xử lý dữ liệu không hợp lệ một cách nhất quán.
- Thiết kế request hỗ trợ xác thực, phân trang, cập nhật có điều kiện và tương thích khi API phát triển.

## 1. Nhìn một HTTP request như một hợp đồng

Ví dụ, ứng dụng cần đọc một đơn hàng, kèm các dòng sản phẩm và yêu cầu phản hồi ở định dạng JSON:

```http
GET /v1/orders/ord_842?include=items HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
Accept: application/json
Accept-Language: vi
```

Một request có các phần với mục đích khác nhau:

| Thành phần | Ví dụ | Câu hỏi nó trả lời |
| --- | --- | --- |
| **HTTP method** | `GET` | Bên gọi muốn thực hiện thao tác có ngữ nghĩa HTTP nào? |
| **Path** | `/v1/orders/ord_842` | Tài nguyên hoặc tập tài nguyên đích là gì? |
| **Query** | `include=items` | Cần lọc, tìm kiếm hoặc điều chỉnh cách đọc/biểu diễn tài nguyên ra sao? |
| **Header** | `Authorization`, `Accept` | Request được xử lý theo điều kiện giao thức và ngữ cảnh nào? |
| **Body** | Không có trong ví dụ `GET` này | Dữ liệu biểu diễn hoặc nội dung lệnh mà máy chủ cần tiếp nhận là gì? |

Path và query cùng nằm trong **request target** (phần địa chỉ URI), nhưng có vai trò khác nhau. Header nằm ngoài địa chỉ và mang metadata của request. Body, nếu có, chứa nội dung truyền đi. Method không phải một trong bốn nơi chứa dữ liệu, song phải được xét cùng chúng vì `GET`, `POST`, `PUT` và `PATCH` có ngữ nghĩa khác nhau.

**Nguyên tắc lựa chọn:** hãy xác định *ý nghĩa của thông tin* trước, rồi mới chọn *nơi truyền*. Cùng một chuỗi như `status=paid` có thể là bộ lọc khi đọc danh sách (query) hoặc giá trị cần ghi khi cập nhật (body). Không nên chỉ dựa vào tên trường để quyết định.

## 2. Path: định danh tài nguyên đích

Path biểu diễn tài nguyên hoặc tập tài nguyên mà request hướng tới. Những định danh cần thiết để chỉ rõ tài nguyên thường là **path parameter**.

```http
GET /v1/products/p_42 HTTP/1.1
Host: api.example.com
Accept: application/json
```

Ở đây, `/v1/products` chỉ tập sản phẩm và `p_42` chỉ sản phẩm cụ thể. Một cấu trúc lồng nhau có thể thể hiện quan hệ sở hữu:

```text
GET /v1/customers/c_100/orders
GET /v1/customers/c_100/orders/o_900
```

Chỉ dùng path lồng nhau khi quan hệ đó thực sự có ý nghĩa trong mô hình API. Nếu `order` có định danh duy nhất và được truy cập độc lập, `/v1/orders/o_900` cũng có thể là hợp đồng hợp lý.

### Quy tắc thiết kế path

- **Dùng danh từ chỉ tài nguyên**, để method biểu thị thao tác: `GET /v1/orders/o_900`, `DELETE /v1/orders/o_900`. Tránh thiết kế nhất quán dựa vào các động từ như `/getOrder` hay `/deleteOrder`.
- **Dùng định danh ổn định**: mã tài nguyên phù hợp hơn một thuộc tính có thể đổi như tên hiển thị hoặc email. Định danh xuất hiện ở path phải được kiểm tra cú pháp và quyền truy cập.
- **Giữ cấu trúc dễ dự đoán**: `/v1/orders/{orderId}/items/{itemId}` chỉ thích hợp nếu item được định danh trong phạm vi đơn hàng; không lồng quá sâu chỉ để phản ánh mọi quan hệ dữ liệu nội bộ.
- **Không đặt bí mật trong path**: URI có thể xuất hiện trong log, lịch sử, hệ thống giám sát và các thành phần trung gian.
- **Quy định cách mã hóa ký tự**: khoảng trắng, dấu `/` hoặc ký tự dành riêng cần xử lý theo quy tắc URI. Với ID, nên dùng bộ ký tự an toàn, tránh phụ thuộc vào cách proxy/router xử lý dấu `/` đã mã hóa.

Một path parameter thường là **bắt buộc để khớp một route cụ thể**, nhưng việc ID có đúng định dạng hay tài nguyên có tồn tại vẫn là hai bước kiểm tra riêng. Ví dụ, `/v1/products/not-an-id` có thể vi phạm định dạng ID; `/v1/products/p_999` có thể đúng định dạng nhưng không tìm thấy bản ghi.

Không đưa tham số chỉ nhằm lựa chọn cách xem danh sách vào path khi nó không định danh tài nguyên. Thí dụ, `/v1/orders?status=paid` thường dễ mở rộng bộ lọc hơn `/v1/orders/paid`, vì `paid` là trạng thái của các bản ghi, không phải mã đơn hàng.

## 3. Query: lựa chọn, tìm kiếm và điều chỉnh kết quả

Query thường dùng cho những tùy chọn của **thao tác đọc**: lọc, tìm kiếm, sắp xếp, phân trang hoặc chọn trường cần trả về.

```http
GET /v1/orders?status=paid&sort=-createdAt&limit=20&cursor=eyJpZCI6... HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
Accept: application/json
```

Trong ví dụ:

| Query parameter | Ý nghĩa | Điều cần quy định trong hợp đồng |
| --- | --- | --- |
| `status=paid` | Chỉ lấy đơn hàng có trạng thái `paid` | Các giá trị trạng thái được hỗ trợ |
| `sort=-createdAt` | Sắp xếp giảm dần theo thời điểm tạo | Cú pháp dấu `-` và danh sách trường được phép sắp xếp |
| `limit=20` | Giới hạn số bản ghi trả về | Kiểu số nguyên, giá trị mặc định và giới hạn tối đa |
| `cursor=...` | Tiếp tục từ trang trước | Cursor do server cấp, tính hợp lệ và thời hạn nếu có |

Query **thường không bắt buộc**, nhưng API vẫn có thể yêu cầu query parameter cho một thao tác cụ thể, chẳng hạn `GET /v1/search?q=api`. Tính bắt buộc cần ghi trong đặc tả; không được suy ra từ vị trí đặt tham số.

Các quyết định cần làm rõ:

1. **Kiểu và giới hạn:** `limit` là số nguyên dương, không chấp nhận `limit=abc`, `limit=-1` hoặc giá trị vượt ngưỡng server hỗ trợ.
2. **Giá trị mặc định:** khi thiếu `limit`, server trả bao nhiêu bản ghi? Giá trị mặc định phải ổn định và được công bố.
3. **Tham số trùng lặp:** `?status=paid&status=pending` là một tập nhiều giá trị hay yêu cầu sai? Framework có thể diễn giải khác nhau; API cần chọn một quy tắc nhất quán.
4. **Tham số không nhận biết:** `?srot=createdAt` có bị từ chối hay bỏ qua? Bỏ qua im lặng dễ che khuất lỗi gõ nhầm; cần công bố chính sách.
5. **Mã hóa:** ký tự đặc biệt trong giá trị tìm kiếm phải được URL-encode, ví dụ khoảng trắng có thể viết `q=may%20lanh`; server cần giải mã an toàn trước khi kiểm tra.

Không dùng query để gửi mật khẩu, access token hoặc dữ liệu nhạy cảm. Query thường được ghi nhận cùng URL tại nhiều lớp hạ tầng. Đối với bộ lọc rất lớn hoặc phức tạp, API có thể thiết kế endpoint tìm kiếm dùng `POST` và body, ví dụ `POST /v1/orders/search`; khi đó cần mô tả rõ hệ quả với cache, tính idempotent và khả năng tạo liên kết đến kết quả tìm kiếm.

**Phân biệt mục đích:** `GET /v1/orders?status=paid` có nghĩa là *đọc các đơn hàng đã thanh toán*. Nếu muốn *đổi trạng thái một đơn hàng*, phải thiết kế một thao tác cập nhật có method và body phù hợp, với kiểm tra quyền và chuyển trạng thái hợp lệ.

## 4. Header: metadata, bảo mật và điều kiện giao thức

Header mô tả điều kiện xử lý request hoặc biểu diễn nội dung, thay vì là các thuộc tính nghiệp vụ của tài nguyên.

| Header | Vai trò thông dụng | Lưu ý thiết kế |
| --- | --- | --- |
| `Authorization: Bearer ...` | Mang thông tin xác thực | Kiểm tra token, scope/quyền; không ghi giá trị token vào log |
| `Accept: application/json` | Khai báo kiểu phản hồi bên gọi có thể nhận | Khác với `Content-Type`; server có thể trả `406` nếu không hỗ trợ |
| `Content-Type: application/json` | Khai báo media type của **request body** | Phải phù hợp định dạng body thực tế; có thể trả `415` nếu không hỗ trợ |
| `Accept-Language: vi` | Ngôn ngữ phản hồi mong muốn | Nếu nội dung được cache khác nhau theo header, cân nhắc `Vary` |
| `If-Match: "v8"` | Chỉ cập nhật khi phiên bản tài nguyên khớp ETag | Hỗ trợ chống ghi đè cập nhật đồng thời; sai điều kiện thường là `412` |
| `Idempotency-Key: ...` | Nhận diện lần thử lại của một thao tác được API hỗ trợ | Hợp đồng phải quy định thời hạn lưu khóa, phạm vi và cách xử lý cùng khóa khác nội dung |
| `traceparent: ...` | Chuyển ngữ cảnh truy vết phân tán | Dùng theo quy ước tracing đã thống nhất, không coi là bằng chứng định danh người dùng |

Phân biệt hai header dễ nhầm:

- **`Content-Type` nói “tôi gửi nội dung gì”**: quan trọng khi request có body, như `POST` hoặc `PATCH`.
- **`Accept` nói “tôi muốn nhận nội dung gì”**: có thể xuất hiện cả ở `GET` không có body.

Tên header HTTP **không phân biệt chữ hoa/chữ thường**; giá trị của header phải được diễn giải theo quy tắc riêng của loại header đó. Dù đến từ header, dữ liệu vẫn là **đầu vào không đáng tin cậy**: kiểm tra cấu trúc, độ dài, giá trị, xác thực và quyền tương ứng. Không tin một `X-User-Id` tự do do client gửi để quyết định danh tính; danh tính phải được suy ra từ cơ chế xác thực tin cậy.

Ưu tiên header tiêu chuẩn nếu đã có semantics phù hợp. Header riêng chỉ nên xuất hiện khi có lý do rõ ràng và được mô tả trong hợp đồng; tránh biến header thành nơi giấu các thuộc tính nghiệp vụ cần lưu lâu dài như giá, địa chỉ giao hàng hay số lượng sản phẩm.

## 5. Body: biểu diễn dữ liệu cần tạo hoặc cập nhật

Body chứa nội dung mà thao tác cần xử lý, thường là dữ liệu nghiệp vụ có cấu trúc. Ví dụ tạo đơn hàng:

```http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
Accept: application/json
Content-Type: application/json
Idempotency-Key: 7d9c2d24-5df0-46a6-92bc-dfe1a80d9c73

{
  "customerId": "c_100",
  "items": [
    { "productId": "p_42", "quantity": 2 },
    { "productId": "p_77", "quantity": 1 }
  ],
  "shippingAddress": {
    "recipient": "Lan",
    "city": "Da Nang"
  }
}
```

Trong hợp đồng này:

- `/v1/orders` là **tập tài nguyên đích**.
- Header xác định **quyền**, định dạng request/response và khóa thử lại nếu tính năng idempotency được cung cấp.
- Body chứa **khách hàng, danh sách dòng hàng và địa chỉ giao** cần tạo.
- `orderId`, `createdAt` và tổng tiền do server tính có thể là trường **chỉ đọc**, không được tự ý ghi từ client.

Body không tự động “đáng tin” hơn query hay path. Server cần kiểm tra JSON có parse được không, media type có đúng không, cấu trúc và kiểu dữ liệu có đúng không, field nào được phép ghi, giá trị có nằm trong giới hạn, tài nguyên tham chiếu có tồn tại và người gọi có quyền thực hiện hay không.

### Cập nhật bằng PUT và PATCH

Hai phương thức thường có cách sử dụng body khác nhau:

| Phương thức | Ý nghĩa điển hình | Hệ quả thiết kế body |
| --- | --- | --- |
| `PUT /v1/products/p_42` | Tạo hoặc thay thế trạng thái tài nguyên đích theo hợp đồng | Client gửi **biểu diễn đầy đủ** của trạng thái được thay thế; cần mô tả rõ trường nào được quản lý bởi server |
| `PATCH /v1/products/p_42` | Áp dụng một tập thay đổi lên tài nguyên hiện có | Client chỉ gửi **các thay đổi**; ngữ nghĩa phụ thuộc media type và schema đã công bố |

Đặc biệt, `PATCH` **không đồng nghĩa với “JSON tùy ý, thiếu trường nào thì giữ nguyên trường ấy”**. Phải định nghĩa loại patch:

**JSON Merge Patch** (`application/merge-patch+json`) dùng cấu trúc gần giống tài nguyên và phù hợp nhiều thao tác cập nhật đơn giản:

```http
PATCH /v1/products/p_42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
Accept: application/json
Content-Type: application/merge-patch+json
If-Match: "v8"

{
  "price": 149000,
  "name": "Binh giu nhiet"
}
```

Theo JSON Merge Patch, trường không xuất hiện thường giữ nguyên; **`null` mang nghĩa xóa trường** theo quy tắc của định dạng, nên cần thận trọng nếu nghiệp vụ muốn phân biệt “gán `null`” và “xóa”. Ngoài ra, mảng thường được thay thế như một giá trị toàn bộ.

**JSON Patch** (`application/json-patch+json`) biểu diễn các thao tác riêng biệt:

```http
PATCH /v1/products/p_42 HTTP/1.1
Content-Type: application/json-patch+json
If-Match: "v8"

[
  { "op": "replace", "path": "/price", "value": 149000 }
]
```

Cả hai định dạng cần được server hỗ trợ rõ ràng. Không được suy rằng mọi endpoint `PATCH` đều hỗ trợ một trong hai. Khi cập nhật có khả năng bị tranh chấp, `If-Match` với **ETag nhận được từ lần đọc trước** giúp server kiểm tra phiên bản trước khi ghi; mismatch thường trả `412 Precondition Failed`. Nếu API bắt buộc điều kiện mà client không gửi, có thể trả `428 Precondition Required`.

Body của `GET` không có ngữ nghĩa chung được xác định cho hầu hết API HTTP; nhiều client/proxy không hỗ trợ nhất quán. Do đó, nên dùng query cho tùy chọn đọc thông thường. Ngược lại, `POST` không bắt buộc lúc nào cũng có body: điều đó phụ thuộc hợp đồng của thao tác.

## 6. Chọn vị trí dữ liệu trong các tình huống thực tế

Giả sử xây API đơn hàng. Bảng sau cho thấy cùng một dữ liệu có thể được phân bổ khác nhau tùy mục đích.

| Nhu cầu | Method và path | Query | Header liên quan | Body |
| --- | --- | --- | --- | --- |
| Đọc một đơn hàng | `GET /v1/orders/o_900` | `include=items` nếu cần mở rộng biểu diễn | `Authorization`, `Accept` | Không |
| Liệt kê đơn đã thanh toán | `GET /v1/orders` | `status=paid&limit=20` | `Authorization`, `Accept` | Không |
| Tạo đơn hàng | `POST /v1/orders` | Thường không cần | `Authorization`, `Content-Type`, có thể `Idempotency-Key` | Các dòng hàng, địa chỉ giao |
| Thay thông tin liên hệ của khách | `PATCH /v1/customers/c_100` | Thường không cần | `Authorization`, `Content-Type`, có thể `If-Match` | Các field liên hệ được phép thay đổi |
| Xóa một tài nguyên | `DELETE /v1/cart-items/ci_55` | Thường không cần | `Authorization`, có thể `If-Match` | Thường không cần |
| Tải tệp lên | `POST /v1/documents` | Có thể có tùy chọn được công bố | `Authorization`, `Content-Type: multipart/form-data` | Nội dung tệp và metadata theo schema |

Từ đó có thể dùng bốn câu hỏi khi thiết kế endpoint:

1. **Thông tin này chỉ rõ tài nguyên nào?** Đặt ở **path**.
2. **Thông tin này chọn, lọc hay điều chỉnh kết quả đọc?** Thường đặt ở **query**.
3. **Thông tin này là metadata của giao tiếp, xác thực, định dạng hoặc điều kiện xử lý?** Đặt ở **header**, ưu tiên quy ước chuẩn.
4. **Thông tin này là nội dung cần tạo, thay thế hoặc thay đổi?** Thường đặt ở **body**, kèm schema và media type.

Đây là quy tắc định hướng, không thay thế việc xem xét semantics của từng API. Ví dụ, một endpoint xuất báo cáo có thể dùng body để gửi bộ tiêu chí phức tạp qua `POST`; lúc đó phải ghi rõ hành vi của method và quy tắc xử lý thử lại.

## 7. Kiểm tra hợp lệ theo đúng vị trí nhận dữ liệu

Phân bổ dữ liệu rõ ràng giúp server biết **cần kiểm tra gì, ở lớp nào và báo lỗi ở đâu**.

| Nơi nhận | Kiểm tra tiêu biểu | Ví dụ không hợp lệ |
| --- | --- | --- |
| **Path** | Route, định dạng ID, giới hạn độ dài, tài nguyên tồn tại, quyền truy cập tài nguyên | `/v1/products/../../admin` hoặc ID không đúng quy tắc |
| **Query** | Tên tham số, kiểu, tập giá trị, khoảng giá trị, số lần lặp, giới hạn phân trang | `?limit=-10`, `?sort=internalSecret` |
| **Header** | Cú pháp credential, media type, ETag, kích thước, điều kiện giao thức | `Content-Type: text/plain` nhưng endpoint chỉ hỗ trợ JSON |
| **Body** | Parse nội dung, schema, field bắt buộc/chỉ đọc, độ dài, kiểu, quan hệ chéo và quy tắc nghiệp vụ | `{"quantity": -2}` hoặc ghi field `createdAt` chỉ đọc |

Một luồng xử lý thường là:

```mermaid
flowchart TD
    A["Nhận request"] --> B["Nhận diện method và route; giải mã an toàn"]
    B --> C["Kiểm tra metadata, xác thực và quyền"]
    C --> D["Parse và chuẩn hóa path, query, header, body"]
    D --> E["Kiểm tra schema và giá trị đầu vào"]
    E --> F["Kiểm tra quy tắc nghiệp vụ và điều kiện cập nhật"]
    F --> G["Thực hiện đọc hoặc ghi"]
    G --> H["Trả mã trạng thái, header và nội dung phản hồi"]
    C --> I["Trả lỗi phù hợp"]
    D --> I
    E --> I
    F --> I
```

Thứ tự chi tiết tùy kiến trúc, nhưng cần bảo đảm **không thực hiện cập nhật trước khi các kiểm tra cần thiết hoàn tất**. Giải mã URL phải được thực hiện nhất quán; tránh tình huống proxy, router và ứng dụng hiểu khác nhau về cùng một path. Không ghép trực tiếp path/query/body vào câu lệnh SQL hoặc đường dẫn tệp: luôn sử dụng API truy vấn có tham số và kiểm tra chặt các giá trị định tuyến.

Với một endpoint cập nhật, validation có ít nhất ba tầng:

- **Cú pháp:** nội dung JSON parse được không, tham số `limit` có là số nguyên không, `If-Match` có đúng định dạng không?
- **Hợp đồng:** có đủ field yêu cầu, chỉ gửi field được phép ghi, đúng enum và giới hạn độ dài, đúng media type không?
- **Nghiệp vụ và quyền:** sản phẩm có tồn tại, người gọi được sửa giá, giá không âm, điều kiện phiên bản còn đúng không?

Nên có chính sách rõ cho **field không nhận biết** và **tham số trùng**; trong API cập nhật, âm thầm nhận mọi field rất dễ dẫn đến lỗi *mass assignment* (client ghi được thuộc tính nội bộ hoặc trường không được cấp phép).

### Phản hồi lỗi cho client

HTTP status giúp client phân loại lỗi, còn body lỗi cần chỉ rõ trường và vị trí sai. Những mã thường gặp:

| Mã | Khi nào dùng |
| --- | --- |
| `400 Bad Request` | Request sai cú pháp hoặc tham số không thể phân tích theo hợp đồng |
| `401 Unauthorized` | Thiếu hoặc không hợp lệ thông tin xác thực |
| `403 Forbidden` | Đã nhận diện người gọi nhưng không được phép thao tác |
| `404 Not Found` | Không tìm thấy tài nguyên/route đích (hoặc không tiết lộ sự tồn tại theo chính sách bảo mật) |
| `406 Not Acceptable` | Không thể tạo biểu diễn đáp ứng `Accept` |
| `409 Conflict` | Xung đột với trạng thái hiện tại hoặc bất biến nghiệp vụ |
| `412 Precondition Failed` | Điều kiện như `If-Match` không thỏa |
| `415 Unsupported Media Type` | Không hỗ trợ `Content-Type` của body |
| `422 Unprocessable Content` | Cú pháp và media type hiểu được nhưng nội dung vi phạm ràng buộc ngữ nghĩa/schema |
| `428 Precondition Required` | Endpoint yêu cầu điều kiện cập nhật, chẳng hạn `If-Match`, nhưng client chưa gửi |

Ranh giới giữa `400` và `422` là một **lựa chọn trong hợp đồng** đối với nhiều lỗi validation; quan trọng là nhất quán và được mô tả. Nếu API dùng *Problem Details for HTTP APIs* (`application/problem+json`), có thể trả:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/validation",
  "title": "Du lieu khong hop le",
  "status": 422,
  "detail": "Gia san pham phai lon hon hoac bang 0.",
  "errors": [
    {
      "in": "body",
      "field": "price",
      "code": "min_value",
      "message": "Gia phai lon hon hoac bang 0."
    }
  ]
}
```

`type`, `title`, `status` và `detail` theo cấu trúc Problem Details; mảng `errors` là **phần mở rộng do API tự định nghĩa**, không phải field bắt buộc của chuẩn. Thuộc tính `in` có thể dùng một tập quy ước ổn định như `path`, `query`, `header`, `body` để client định vị lỗi. Không đưa bí mật hoặc dữ liệu nội bộ nhạy cảm vào thông báo lỗi.

## 8. Ví dụ đầy đủ: cập nhật giá sản phẩm có kiểm soát

Giả sử API cho phép vai trò quản lý cập nhật giá sản phẩm. Trước tiên, client đọc tài nguyên và nhận ETag:

```http
GET /v1/products/p_42 HTTP/1.1
Authorization: Bearer <access_token>
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "v8"

{
  "id": "p_42",
  "name": "Binh giu nhiet",
  "price": 139000,
  "currency": "VND"
}
```

Sau đó client gửi thay đổi:

```http
PATCH /v1/products/p_42 HTTP/1.1
Authorization: Bearer <access_token>
Accept: application/json
Content-Type: application/merge-patch+json
If-Match: "v8"

{
  "price": 149000
}
```

Máy chủ phải hiểu từng nơi nhận:

| Nguồn | Dữ liệu | Trách nhiệm xử lý |
| --- | --- | --- |
| Path | `p_42` | Xác định sản phẩm đích; kiểm tra tồn tại và quyền với sản phẩm này |
| Query | Không có | Không có tùy chọn đọc hoặc lọc |
| Header | Bearer token, `Accept`, `Content-Type`, `If-Match` | Xác thực, thương lượng định dạng, parse đúng Merge Patch, kiểm tra ETag |
| Body | `{"price": 149000}` | Kiểm tra giá là số hợp lệ, không âm và trường `price` được phép chỉnh sửa |

Nếu mọi điều kiện đúng, server cập nhật atomically theo phiên bản tài nguyên và có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "v9"

{
  "id": "p_42",
  "name": "Binh giu nhiet",
  "price": 149000,
  "currency": "VND"
}
```

Nếu ETag đã thay đổi do một request khác cập nhật trước, server trả `412` để client lấy lại dữ liệu và quyết định xử lý xung đột. Nếu body gửi `{"price": -20}`, server từ chối theo schema/quy tắc nghiệp vụ (chẳng hạn `422`). Nếu người gọi không có quyền đổi giá, trả lỗi quyền phù hợp. Mỗi loại dữ liệu được kiểm tra theo **ý nghĩa và vị trí** của nó.

## 9. Bảo mật, hiệu năng và khả năng tương thích

Quyết định đặt dữ liệu có tác động ngoài chuyện route đẹp hay xấu:

**Bảo mật và quyền riêng tư.** Path và query thường lọt vào access log, lịch sử và hệ thống quan sát. Header xác thực cũng có thể bị lộ nếu ghi log sai. Sử dụng HTTPS, che hoặc loại bỏ bí mật khỏi log, giới hạn kích thước request, kiểm tra quyền trên từng tài nguyên, và không tin dữ liệu client chỉ vì nó nằm ở một vị trí cụ thể. Đặt dữ liệu nhạy cảm trong body không loại bỏ nhu cầu mã hóa đường truyền và bảo vệ log.

**Cache và hiệu năng.** Với `GET`, path và query tạo nên URI được truy xuất, thường ảnh hưởng cache key. Nếu biểu diễn thay đổi theo `Accept-Language` hoặc `Accept`, cần cấu hình cache và `Vary` phù hợp. Đừng chuyển bộ lọc lớn vào body của `GET` rồi giả định mọi proxy và cache sẽ xử lý giống nhau. Giới hạn `limit` để bảo vệ hệ thống khỏi request quá tải.

**Độ tin cậy khi thử lại.** `GET` có semantics an toàn; `PUT` và `DELETE` có semantics idempotent ở mức HTTP. `POST` thường cần cơ chế riêng nếu client muốn thử lại mà không tạo trùng đối tượng, ví dụ `Idempotency-Key` được API thiết kế hỗ trợ. Khóa này cần quy tắc về cùng khóa/cùng payload, phạm vi và thời gian hiệu lực; chỉ thêm header không tự động tạo tính idempotent.

**Khả năng tương thích.** Vị trí tham số là một phần của hợp đồng. Chuyển `status` từ query sang body hoặc đổi tên path parameter có thể làm hỏng client hiện có dù giá trị không đổi. Khi mở rộng API, ưu tiên bổ sung tham số tùy chọn với giá trị mặc định được công bố, mô tả field chỉ đọc/cho phép ghi, và có kế hoạch versioning hoặc migration cho thay đổi phá vỡ tương thích.

## 10. Các lỗi thiết kế dễ gặp

| Thiết kế có vấn đề | Tại sao dễ gây lỗi | Hướng xử lý |
| --- | --- | --- |
| `GET /v1/orders?token=secret` | Token xuất hiện trong URI và nhiều loại log | Dùng cơ chế xác thực qua header phù hợp |
| `GET /v1/orders` với body `{"status":"paid"}` | Không có semantics body GET dùng chung, dễ khác hành vi giữa thành phần HTTP | Dùng query cho bộ lọc đọc thông thường |
| `PATCH /v1/products/p_42?price=149000` | Giá cần ghi bị trộn với lựa chọn kết quả; khó biểu diễn schema cập nhật | Đưa thay đổi vào body PATCH |
| `POST /v1/orders` với `customerId` trong header riêng | Trường nghiệp vụ bị giấu trong metadata giao thức | Đưa `customerId` vào schema body |
| `PATCH` nhận toàn bộ field của đối tượng lưu trữ | Có nguy cơ sửa ID, quyền, giá trị hệ thống ngoài ý muốn | Chỉ chấp nhận allowlist field được phép cập nhật |
| `?limit=999999` không giới hạn | Nguy cơ truy vấn quá nặng, tiêu tốn bộ nhớ và băng thông | Đặt ngưỡng tối đa và trả lỗi rõ ràng |
| `If-Match` bị bỏ qua khi cập nhật | Hai người cùng sửa có thể ghi đè lẫn nhau | Áp dụng kiểm tra điều kiện một cách nguyên tử |

Không có quy tắc “mọi ID đều phải ở path” hay “mọi query đều tùy chọn” áp dụng cho mọi API. Điều quan trọng là **ngữ nghĩa nhất quán, có tài liệu, có validation và phù hợp hành vi HTTP**.

## 11. Bài tập vận dụng

**Tình huống A.** Xây endpoint cho nhân viên CSKH xem 20 đơn hàng mới nhất của khách hàng `c_100`, chỉ những đơn đã giao, hiển thị thông báo tiếng Việt. Hệ thống yêu cầu xác thực.

Một thiết kế có thể là:

```http
GET /v1/customers/c_100/orders?status=delivered&sort=-createdAt&limit=20 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
Accept: application/json
Accept-Language: vi
```

Hãy tự giải thích: `c_100` ở path vì nó xác định khách hàng/tập đơn hàng cần đọc; `status`, `sort`, `limit` ở query vì chúng chọn dữ liệu trả về; `Authorization` và `Accept-Language` là metadata; request đọc này không cần body. Server vẫn phải kiểm tra nhân viên CSKH có quyền xem đơn hàng của `c_100`.

**Tình huống B.** Khách hàng đổi số điện thoại liên hệ trên tài khoản. Chọn nơi đặt `customerId`, số điện thoại mới, access token và ETag hiện tại.

Đáp án tham khảo: `customerId` ở path như `PATCH /v1/customers/c_100`; số điện thoại mới ở body theo schema cập nhật; access token trong `Authorization`; ETag hiện tại trong `If-Match`. Số điện thoại phải được chuẩn hóa và kiểm tra hợp lệ; server phải xác minh người gọi được thay đổi dữ liệu của khách hàng này, đồng thời xử lý phiên bản không còn khớp.

**Tự kiểm tra hợp đồng:** trước khi công bố endpoint, hãy trả lời được ai gửi từng field, field nằm ở đâu, kiểu và giới hạn là gì, có bắt buộc không, default là gì, quyền nào cần có, và client sẽ nhận mã/status/body lỗi gì khi vi phạm.

## 12. Ghi nhớ

**Path xác định “đang nói đến tài nguyên nào”; query xác định “muốn lựa chọn hoặc đọc tài nguyên theo cách nào”; header mô tả “điều kiện giao tiếp và xử lý”; body chứa “nội dung cần tiếp nhận, tạo hoặc thay đổi”.** HTTP method quyết định hành vi của thao tác. Khi bốn nơi này được phân bổ nhất quán, API dễ hiểu hơn với bên tích hợp, kiểm tra đầu vào chính xác hơn và ít lỗi hơn khi mở rộng hoặc cập nhật.

### Chuẩn tham khảo

- RFC 9110 — *HTTP Semantics*: method, request, header, content negotiation, precondition và status code.
- RFC 3986 — *Uniform Resource Identifier (URI): Generic Syntax*: cấu trúc và mã hóa URI.
- RFC 5789 — *PATCH Method for HTTP*: ngữ nghĩa method `PATCH`.
- RFC 7396 — *JSON Merge Patch*: định dạng `application/merge-patch+json`.
- RFC 6902 — *JSON Patch*: định dạng `application/json-patch+json`.
- RFC 9457 — *Problem Details for HTTP APIs*: phản hồi lỗi có cấu trúc.
