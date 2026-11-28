# Hợp đồng khi thao tác lặp lại trên tài nguyên đã tồn tại hoặc đã bị xóa

## 1. Vì sao thao tác lặp lại là một tình huống bắt buộc phải thiết kế?

Một ứng dụng đặt hàng gửi lệnh xóa giỏ hàng, nhưng kết nối mạng bị ngắt trước khi nhận được phản hồi. Người dùng nhấn lại nút xóa. Trong lúc đó, một dịch vụ khác cũng có thể đang sửa giỏ hàng. Vậy lần gọi thứ hai nên trả `204 No Content`, `404 Not Found`, `409 Conflict` hay một kết quả khác?

Không thể trả lời đúng chỉ bằng câu “đây là API REST” hoặc “`DELETE` là idempotent”. Phải biết **phương thức HTTP, trạng thái tài nguyên, điều kiện tiên quyết, quyền truy cập và cam kết cụ thể của API**.

Trong tích hợp hệ thống, request có thể lặp vì nhiều lý do:

- **Thử lại kỹ thuật:** client, gateway hoặc thư viện HTTP gửi lại sau timeout, mất kết nối hay lỗi tạm thời.
- **Người dùng thao tác lặp:** người dùng nhấn nút hai lần hoặc hai thiết bị cùng thực hiện thao tác.
- **Lệnh nghiệp vụ trùng:** một sự kiện được giao lại, job được chạy lại hoặc hai hệ thống cùng phát cùng ý định.
- **Đồng thời:** hai client đọc cùng một phiên bản rồi cùng cập nhật hoặc xóa.
- **Trễ thời gian:** client giữ ID hoặc URL cũ sau khi tài nguyên đã bị xóa, di chuyển hoặc thay thế.

Một hợp đồng API phải giúp bên gọi biết **gửi lại có an toàn không, kết quả trả về có ý nghĩa gì, tác dụng phụ nào được hoặc không được phép xảy ra và phải làm gì khi kết quả trước đó không xác định**.

> **Ý chính:** *Idempotent* nói về **hiệu ứng dự kiến khi lặp một yêu cầu giống nhau**, không phải lời hứa “mọi lần đều trả cùng mã HTTP, cùng body” và càng không phải bằng chứng request đầu tiên chưa chạy khi client gặp timeout.

## 2. Định nghĩa rõ trạng thái tài nguyên trước khi bàn về mã lỗi

Xét một API quản lý danh sách địa chỉ giao hàng của tài khoản, với tài nguyên `/v1/addresses/ADDR-17`. Từ góc nhìn của API, có thể phân biệt:

| Trạng thái cần xem xét | Ý nghĩa | Điều client không nên tự suy ra |
| --- | --- | --- |
| **Chưa từng tồn tại** | Chưa có tài nguyên với định danh đó trong không gian định danh được phép xét | `404` không nhất thiết phân biệt được với tài nguyên bị che quyền |
| **Đang tồn tại** | Tài nguyên có biểu diễn hiện hành và được phép thao tác theo hợp đồng | Không có nghĩa mọi client được đọc hoặc sửa |
| **Đã bị xóa** | Tài nguyên không còn được cung cấp qua URI theo ngữ nghĩa xóa của API | Không nhất thiết mọi byte dữ liệu đã bị xóa khỏi backup hoặc log |
| **Có tombstone / dấu vết xóa** | Server giữ dấu vết để biết URI từng tồn tại, ngăn tái sử dụng ID hoặc đồng bộ | Không có nghĩa API phải công khai tombstone cho mọi consumer |
| **Đã được thay thế hoặc chuyển URI** | Nội dung có URI chính thức mới hoặc một tài nguyên thay thế | Không mặc định redirect là phù hợp cho mọi thao tác ghi |
| **Không truy cập được với caller hiện tại** | Tài nguyên có thể tồn tại nhưng quyền đọc/ghi bị từ chối | Không nên coi mọi `404` là bằng chứng tài nguyên chưa từng tồn tại |

Với một tài nguyên có thể xóa mềm (*soft delete*), trạng thái nghiệp vụ có thể là `DELETED` trong cơ sở dữ liệu, nhưng **biểu diễn công khai** của nó có thể không còn truy xuất được. Ngược lại, một API lưu tài nguyên lưu trữ có thể vẫn cho đọc bản ghi đã lưu qua endpoint chuyên biệt. Hợp đồng phải phân biệt hai mô hình này.

### 2.1. Vòng đời minh họa

```mermaid
stateDiagram-v2
    [*] --> ABSENT: Chưa tạo
    ABSENT --> ACTIVE: Tạo thành công
    ACTIVE --> ACTIVE: Đọc hoặc cập nhật hợp lệ
    ACTIVE --> REMOVED: Xóa thành công
    REMOVED --> [*]: Không còn biểu diễn công khai
    REMOVED --> ACTIVE: Khôi phục nếu hợp đồng cho phép
```

Sơ đồ **không nói mọi API phải cho phép khôi phục**. Nếu có khôi phục, cần quy định đó là tiếp tục cùng tài nguyên hay tạo tài nguyên mới với định danh mới; việc tái dùng ID sau khi xóa có thể khiến cache và các link cũ trỏ nhầm sang đối tượng khác.

## 3. Nền tảng HTTP: safe và idempotent không phải một

**Safe method** là phương thức được định nghĩa với ngữ nghĩa đọc/không yêu cầu thay đổi trạng thái như mục đích do client mong muốn. **Idempotent method** là phương thức mà việc lặp các request giống nhau có **hiệu ứng dự kiến** tương đương thực hiện một lần.

| HTTP method | Safe theo ngữ nghĩa HTTP? | Idempotent theo ngữ nghĩa HTTP? | Khi gọi lặp cần lưu ý |
| --- | --- | --- | --- |
| `GET` | Có | Có | Biểu diễn có thể thay đổi giữa các lần đọc; `404` có thể xuất hiện sau khi tài nguyên bị xóa |
| `HEAD` | Có | Có | Chỉ trả metadata/header, không có nội dung body; thường dùng thăm dò trạng thái |
| `OPTIONS` | Có | Có | Cho biết tùy chọn giao tiếp theo server, không phải bảo đảm quyền nghiệp vụ |
| `POST` | Không mặc nhiên | Không mặc nhiên | Có thể tạo tài nguyên hoặc kích hoạt hành động nhiều lần nếu không có chống trùng |
| `PUT` | Không | Có | Ý định thay thế/tạo trạng thái tài nguyên đích; các phản hồi lặp có thể khác nhau |
| `PATCH` | Không | Không mặc nhiên | Tính idempotent phụ thuộc phép thay đổi và hợp đồng |
| `DELETE` | Không | Có | Lặp xóa không được tạo thêm hiệu ứng xóa khác đối với tài nguyên; `204`, `404` hoặc `410` đều có thể được thiết kế phù hợp |

`TRACE` cũng được HTTP định nghĩa là safe và idempotent, nhưng thường bị vô hiệu hóa theo chính sách bảo mật và ít liên quan tới API nghiệp vụ.

Điểm rất quan trọng: **phương thức HTTP có ngữ nghĩa chuẩn, nhưng một server triển khai sai vẫn có thể tạo tác dụng phụ không phù hợp**. Một endpoint `GET /orders/{id}/charge` thực sự trừ tiền là thiết kế vi phạm kỳ vọng safe của `GET`; không nên dựa vào tên phương thức để bỏ kiểm thử hành vi.

### 3.1. Idempotency không bảo đảm phản hồi giống hệt

Ví dụ xóa một tài nguyên đang tồn tại:

```text
Lần 1: DELETE /v1/addresses/ADDR-17  → 204 No Content
Lần 2: DELETE /v1/addresses/ADDR-17  → 404 Not Found
Lần 3: DELETE /v1/addresses/ADDR-17  → 404 Not Found
```

Sau cả một lần xóa lẫn ba lần xóa, trạng thái mong muốn đều là **địa chỉ không còn được cung cấp như tài nguyên đang hoạt động**. Vì thế, việc lần sau trả `404` **không làm mất tính idempotent** của `DELETE`. Mã HTTP khác nhau cho biết tình trạng quan sát ở thời điểm xử lý từng request.

Server cũng có thể ghi log, tăng bộ đếm request hoặc audit mỗi lần gọi; các **tác dụng phụ phụ trợ** đó không tự động phá vỡ định nghĩa idempotent của hiệu ứng mà client yêu cầu.

## 4. Lặp GET và HEAD: đọc tài nguyên đã đổi hoặc đã bị xóa

Trong thiết kế đọc tài nguyên, client nên chuẩn bị cho các trạng thái thay đổi theo thời gian:

```http
GET /v1/addresses/ADDR-17 HTTP/1.1
Host: profile.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Khi địa chỉ tồn tại và caller có quyền:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "addr-17-rev-3"

{
  "id": "ADDR-17",
  "city": "Ho Chi Minh City",
  "country": "VN",
  "revision": 3
}
```

Sau khi bị xóa, `GET` có thể trả:

```http
HTTP/1.1 404 Not Found
Content-Type: application/json

{
  "error": {
    "code": "ADDRESS_NOT_FOUND",
    "message": "Không tìm thấy địa chỉ được yêu cầu"
  }
}
```

Điểm cần ghi trong hợp đồng: client **không được suy luận `404` đồng nghĩa chưa từng tồn tại**, bởi tài nguyên có thể đã bị xóa hoặc bị che vì không đủ quyền. Khi server **biết** tài nguyên trước đây có nhưng nay cố ý không còn cung cấp, và tình trạng này có khả năng là lâu dài, `410 Gone` là một lựa chọn phù hợp; nó không bắt buộc phải dùng cho mọi API có soft delete.

### 4.1. GET/HEAD có điều kiện: `If-None-Match`

Khi client đã lưu biểu diễn với ETag `"addr-17-rev-3"`, có thể gửi:

```http
GET /v1/addresses/ADDR-17 HTTP/1.1
Host: profile.example.test
Authorization: Bearer <access-token>
If-None-Match: "addr-17-rev-3"
```

Nếu biểu diễn hiện tại vẫn phù hợp điều kiện không thay đổi, server có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "addr-17-rev-3"
```

`304 Not Modified` không mang response body. Đây là cơ chế **kiểm tra điều kiện của nội dung cache**, không phải bằng chứng người gọi có thể bỏ qua phân quyền. Sau khi địa chỉ bị xóa, điều kiện đó không còn làm cho client được phép sử dụng một bản cache cũ như thể địa chỉ vẫn tồn tại.

`HEAD` có thể được dùng để lấy metadata tương ứng với `GET` mà không cần body, theo hợp đồng server. Tuy nhiên, một số API chỉ mô tả `GET`; không nên tự giả định mọi endpoint hỗ trợ `HEAD` hoặc cung cấp đầy đủ ETag nếu điều đó chưa được kiểm chứng.

### 4.2. Cache không được biến xóa thành hiện hữu

Giả sử consumer lưu response `200` của địa chỉ trong 10 phút. Sau phút thứ hai, tài nguyên bị xóa. Nếu phía gọi vẫn lấy dữ liệu cũ mà không kiểm tra quy tắc độ tươi, người dùng có thể nhìn thấy địa chỉ không còn hợp lệ.

Hợp đồng cần cân nhắc `Cache-Control`, ETag, TTL, khả năng tái xác minh và dữ liệu nào không được cache chung vì nhạy cảm. Không nên xem `GET` idempotent đồng nghĩa dữ liệu **bất biến** hoặc cache luôn được phép dùng lâu.

## 5. Lặp PUT: đã tồn tại, chưa tồn tại hoặc bị xóa

`PUT` yêu cầu tài nguyên đích được tạo hoặc có trạng thái phù hợp với biểu diễn gửi lên, theo ngữ nghĩa được server định nghĩa và cho phép. Điểm mạnh là **URI đích đã biết** và **hiệu ứng dự kiến có thể được lặp lại**.

Giả sử bên gọi được phép tạo hoặc thay thế một cấu hình webhook có ID do client chọn:

```http
PUT /v1/webhook-configurations/HOOK-19 HTTP/1.1
Host: integrations.example.test
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "targetUrl": "https://partner.example.test/hooks/orders",
  "enabled": true
}
```

Một hợp đồng cho phép `PUT` tạo mới có thể trả:

| Trạng thái trước | Kết quả mong muốn | HTTP response thường gặp |
| --- | --- | --- |
| Chưa tồn tại và được phép tạo | Tạo tài nguyên mới tại URI đích | `201 Created` |
| Đang tồn tại và cho phép thay thế | Thay thế trạng thái theo hợp đồng | `200 OK` hoặc `204 No Content` |
| Đang tồn tại, gửi lại cùng nội dung | Không tạo tài nguyên trùng | `200` hoặc `204`; không nhất thiết giống lần đầu |
| Đã xóa nhưng API cho phép tái tạo cùng URI | Tạo lại theo điều kiện và quyền đã công bố | Có thể `201`, nhưng cần xem chính sách ID |
| Không được phép tạo/tái tạo cùng URI | Từ chối theo hợp đồng | Có thể `404`, `409`, `403` hoặc mã phù hợp khác |

**`PUT` không bắt buộc mọi server phải cho phép tạo ở URI chưa tồn tại.** Khả năng tạo, quyền sở hữu URI, các trường được phép ghi và việc tái tạo tài nguyên sau xóa phải được công bố.

### 5.1. Lặp PUT trên tài nguyên đã tồn tại

Đối với một tài nguyên mà server cho phép thay thế toàn bộ biểu diễn có thể ghi, cùng một `PUT` lặp lại có hiệu ứng mong muốn như lần đầu. Nhưng nếu resource có field chỉ đọc như `createdAt`, `id`, bộ đếm hoặc giá trị do server quản lý, hợp đồng phải nói rõ trường nào được gửi, server bảo toàn trường nào và field nào bị từ chối.

**Không được coi `PUT` là merge patch mặc định.** Khác với một số dạng `PATCH`, `PUT` thường được dùng để tạo hoặc thay thế trạng thái của tài nguyên đích theo biểu diễn được gửi. Nếu API thiết kế partial update bằng `PUT`, cần ghi rõ và cân nhắc tác động tới kỳ vọng của client.

### 5.2. Tránh “hồi sinh” tài nguyên đã bị xóa ngoài ý muốn

Giả sử A đọc `HOOK-19`. Sau đó B xóa nó. A gửi lại `PUT /webhook-configurations/HOOK-19` theo dữ liệu cũ. Nếu endpoint cho phép upsert vô điều kiện, A có thể **tạo lại cấu hình đã chủ ý bị xóa**.

Đây có thể là hành vi hợp lệ về HTTP nhưng sai nghiệp vụ. Các biện pháp thiết kế gồm:

- Cấm tái tạo một ID đã bị xóa theo chính sách; giữ tombstone hoặc cơ chế nhận diện ID đã sử dụng.
- Dùng điều kiện HTTP như `If-Match` để chỉ cập nhật khi tài nguyên vẫn có phiên bản mà caller đã đọc.
- Tách thao tác tạo mới khỏi cập nhật và yêu cầu định danh khác khi khôi phục.
- Nếu API có hỗ trợ khôi phục, tạo một thao tác hoặc vòng đời rõ ràng với phân quyền riêng.

**Idempotent không có nghĩa “không thể khôi phục dữ liệu đã xóa”.** Trạng thái trước, quyền và điều kiện cập nhật vẫn quyết định kết quả.

## 6. Lặp PATCH: phụ thuộc phép cập nhật và tiền điều kiện

`PATCH` áp dụng một tài liệu thay đổi lên tài nguyên đích. Không giống `PUT`, **HTTP không định nghĩa `PATCH` là idempotent mặc nhiên**: có phép patch lặp an toàn, có phép patch lặp làm thay đổi dữ liệu thêm lần nữa.

### 6.1. Hai phép sửa có kết quả rất khác

**Thay giá trị xác định** bằng JSON Merge Patch:

```http
PATCH /v1/orders/ORD-5831 HTTP/1.1
Host: orders.example.test
Content-Type: application/merge-patch+json

{"shippingNote": "Gọi trước khi giao"}
```

Khi server cho phép và không có thay đổi cạnh tranh, áp dụng cùng nội dung nhiều lần thường giữ `shippingNote` ở cùng giá trị. Với JSON Merge Patch, trường **không có mặt trong patch được giữ nguyên**; field có giá trị `null` biểu thị yêu cầu loại bỏ field theo ngữ nghĩa định dạng này.

**Thêm phần tử vào cuối mảng** bằng JSON Patch:

```http
PATCH /v1/orders/ORD-5831 HTTP/1.1
Host: orders.example.test
Content-Type: application/json-patch+json

[
  {"op": "add", "path": "/tags/-", "value": "urgent"}
]
```

Nếu server chấp nhận mảng có giá trị trùng, gọi lại request này có thể thêm `"urgent"` nhiều lần. **Định dạng patch và ý nghĩa nghiệp vụ quyết định idempotency**, không phải tên path hoặc chỉ riêng mã `PATCH`.

### 6.2. PATCH trên tài nguyên đã bị xóa

Nếu đơn đã không còn ở URI công khai, `PATCH /orders/ORD-5831` không nên tự tạo đơn mới **trừ khi hợp đồng quy định rất rõ** khả năng tạo qua PATCH và các điều kiện áp dụng. Các kết quả thường gặp gồm `404 Not Found`, `410 Gone` khi biết đã bị loại bỏ lâu dài, hoặc từ chối do trạng thái/quyền tùy mô hình.

Một client đang retry sau mất response phải xét việc `PATCH` đã chạy lần đầu chưa. Không gửi lại vô điều kiện một phép tăng số lượng hoặc thêm phần tử vì có thể tạo hiệu ứng lặp.

## 7. Lặp POST: tạo tài nguyên và lệnh nghiệp vụ phải chống trùng khi cần

`POST` được dùng để yêu cầu tài nguyên đích xử lý biểu diễn gửi lên theo ngữ nghĩa cụ thể của endpoint. Ví dụ:

```http
POST /v1/orders HTTP/1.1
Host: orders.example.test
Idempotency-Key: create-SHOP-5831
Content-Type: application/json
Authorization: Bearer <access-token>

{
  "clientOrderId": "SHOP-5831",
  "items": [
    {"sku": "SKU-1024", "quantity": 2}
  ]
}
```

Nếu client mất response sau khi đơn `ORD-5831` đã được tạo, gửi lại một `POST` mới **có thể tạo thêm đơn** nếu server không có cơ chế chống trùng. Để hỗ trợ retry an toàn, API có thể công bố idempotency key:

1. Client tạo một khóa riêng cho **một ý định tạo đơn**; khi retry cùng ý định thì giữ nguyên khóa và payload.
2. Máy chủ nhận diện khóa trong phạm vi đã công bố, chẳng hạn danh tính consumer và thao tác tạo đơn.
3. Trong thời gian lưu khóa, yêu cầu trùng được liên kết với **kết quả xử lý đầu tiên**, không tạo thêm đơn.
4. Dùng cùng khóa nhưng payload khác bị từ chối bằng lỗi có cấu trúc như `409 IDEMPOTENCY_KEY_CONFLICT`, nếu đó là quy ước đã công bố.
5. Khi khóa hết hạn, client cần đối chiếu bằng `clientOrderId` hoặc endpoint tra cứu được hỗ trợ trước khi tạo lại.

Ví dụ một hợp đồng **minh họa** giữ khóa 24 giờ. Số giờ và cách trả lại status/body không được HTTP tự quy định; provider cần công bố rõ. Phát lại có thể nhận nguyên kết quả `201` ban đầu hoặc một response tương đương theo hợp đồng, chứ không nên để consumer tự đoán.

### 7.1. Thao tác trên tài nguyên đã tồn tại

Đôi khi `POST` không tạo tài nguyên mới mà biểu thị **lệnh nghiệp vụ**:

```http
POST /v1/orders/ORD-5831:cancel HTTP/1.1
Host: orders.example.test
Authorization: Bearer <access-token>
Idempotency-Key: cancel-ORD-5831-once
Content-Type: application/json

{"reason": "CUSTOMER_REQUEST"}
```

Hợp đồng cần trả lời:

- Nếu đơn đang `CONFIRMED` và được phép hủy, server đổi sang `CANCELLED` và trả kết quả nào?
- Nếu đơn **đã `CANCELLED`** trước đó, gọi lại có được coi là thành công không, hay trả `409 ORDER_ALREADY_CANCELLED`?
- Nếu đơn bị xóa/ẩn khỏi API, gọi hủy có trả `404`/`410` hoặc lỗi nghiệp vụ chuyên biệt không?
- Nếu cùng yêu cầu được gửi hai lần, có phát hai sự kiện hoàn tiền, hai lần hoàn tồn hoặc hai email hay không?
- Nếu khách hàng cố tình tạo **một yêu cầu hủy mới**, việc đó khác retry cùng ý định ra sao?

Một hành động có thể được thiết kế **idempotent ở mức nghiệp vụ** dù dùng `POST`; cần cam kết rõ mọi tác dụng phụ quan trọng, không chỉ trường `status` cuối cùng. Ví dụ không hoàn tiền hai lần vì cùng một ý định hủy.

### 7.2. Tài nguyên đã bị xóa nhưng job vẫn còn đang chạy

Một lệnh bất đồng bộ có thể trả `202 Accepted` và ID của công việc, chẳng hạn `/v1/operations/OP-77`. Tài nguyên đích có thể bị xóa khi job vẫn đang xử lý, hoặc chính job được yêu cầu xóa tài nguyên. Phải nói rõ cách kiểm tra tiến độ, trạng thái cuối, trường hợp xung đột, hủy job và thời gian lưu kết quả.

**`202` không đồng nghĩa tác dụng nghiệp vụ đã hoàn tất.** Client không nên lập tức gọi lại `POST` như một ý định mới chỉ vì response cho biết đang chờ xử lý.

## 8. Lặp DELETE: tài nguyên đã bị xóa thì trả gì?

Theo ngữ nghĩa HTTP, `DELETE` yêu cầu origin server loại bỏ liên kết giữa URI đích và chức năng hiện hành của tài nguyên tương ứng. Nó **không bắt buộc xóa vật lý mọi dữ liệu liên quan ngay lập tức**; cơ chế soft delete, lưu trữ lịch sử, backup và retention phụ thuộc hợp đồng và nghĩa vụ dữ liệu.

Ví dụ:

```http
DELETE /v1/addresses/ADDR-17 HTTP/1.1
Host: profile.example.test
Authorization: Bearer <access-token>
```

Các cách thiết kế phổ biến:

| Lần gọi | Phương án A: “kết quả mong muốn đã đạt” | Phương án B: “phân biệt tồn tại” | Phương án C: có tombstone công khai |
| --- | --- | --- | --- |
| Xóa khi đang tồn tại | `204 No Content` | `204 No Content` | `204 No Content` |
| Xóa lại cùng URI khi không còn tài nguyên | `204 No Content` | `404 Not Found` | `410 Gone` nếu điều kiện `410` được thỏa |
| Xóa ID chưa từng tồn tại | Có thể `204` nếu API cố ý không phân biệt | `404 Not Found` | Thường `404` |

**Cả phương án A và B đều có thể giữ tính idempotent của `DELETE`.** Phương án C có thể hữu ích nếu server cố ý duy trì thông tin tài nguyên từng tồn tại và tin rằng tình trạng không còn khả dụng là lâu dài. `410` không phải mã bắt buộc cho soft delete và không phải cam kết vĩnh viễn trong mọi hoàn cảnh.

API còn có thể trả `200 OK` với biểu diễn trạng thái xóa khi cần thông báo kết quả, hoặc `202 Accepted` khi công việc xóa được tiếp nhận nhưng chưa hoàn tất. Hợp đồng phải phân biệt **đã xóa hoàn tất** với **đã nhận yêu cầu xóa**.

### 8.1. Xóa lặp không nên nhân bản hiệu ứng nghiệp vụ

Nếu xóa tài khoản làm phát sinh email thông báo, thu hồi quyền, ghi audit hoặc gửi sự kiện cho hệ thống khác, bên cung cấp nên làm rõ **hiệu ứng nào chỉ diễn ra một lần và hiệu ứng nào có thể ghi nhận theo từng request**.

Ví dụ cùng một yêu cầu xóa đơn không nên tạo hai giao dịch hoàn tiền chỉ vì có hai lần `DELETE`. Tính idempotent của phương thức đề cập tới hiệu ứng dự kiến, nhưng các quy trình phân tán bên dưới vẫn cần chống trùng sự kiện, outbox/inbox hoặc cơ chế tương ứng.

### 8.2. Bảo vệ việc xóa trước thay đổi đồng thời

Giả sử:

1. Client A đọc địa chỉ revision 3.
2. Client B cập nhật địa chỉ thành revision 4.
3. Client A gửi `DELETE` vì tưởng vẫn đang xóa revision 3.

Nếu xóa vô điều kiện, dữ liệu vừa sửa của B có thể mất. Hợp đồng có thể yêu cầu `If-Match` chứa ETag của tài nguyên mà A đã thấy, để server chỉ xóa nếu phiên bản còn khớp. Đây là vấn đề **kiểm soát đồng thời**, không phải idempotency của method.

### 8.3. Khi nào URI đã xóa có thể được dùng lại?

Việc tái sử dụng URI/ID cho một đối tượng khác có thể làm các link cũ, cache, log và tích hợp bên thứ ba vô tình trỏ vào đối tượng mới. Vì vậy, cần quy định rõ **ID có được tái sử dụng hay không**, điều kiện khôi phục và thời hạn giữ tombstone.

Nếu URI từng đại diện cho đơn của người dùng A, không nên để nó âm thầm đại diện cho đơn của người dùng B sau khi xóa. Chỉ báo `404` hoặc `410` cũng không đủ để bảo đảm chống tái sử dụng ID: đây là quy tắc riêng về danh tính và vòng đời tài nguyên.

## 9. Conditional requests: tránh ghi đè hoặc xóa dựa trên dữ liệu cũ

Một resource có thể tồn tại khi client đọc nhưng biến mất hoặc đổi phiên bản trước khi client ghi. HTTP cung cấp các điều kiện hữu ích để ràng buộc thao tác vào **trạng thái mà client đã biết**.

### 9.1. `ETag` và `If-Match`

Client đọc:

```http
GET /v1/addresses/ADDR-17 HTTP/1.1
Host: profile.example.test
Authorization: Bearer <access-token>
```

Nhận:

```http
HTTP/1.1 200 OK
ETag: "addr-17-rev-3"
Content-Type: application/json

{"id": "ADDR-17", "city": "Ho Chi Minh City"}
```

Khi cập nhật hoặc xóa, client gửi:

```http
DELETE /v1/addresses/ADDR-17 HTTP/1.1
Host: profile.example.test
Authorization: Bearer <access-token>
If-Match: "addr-17-rev-3"
```

Server chỉ thực hiện hành động nếu điều kiện khớp với biểu diễn hiện tại theo quy tắc HTTP. Khi điều kiện không khớp, response thường là:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/json

{
  "error": {
    "code": "RESOURCE_VERSION_MISMATCH",
    "message": "Tài nguyên đã thay đổi kể từ khi được đọc"
  }
}
```

Với `If-Match`, HTTP dùng **so sánh ETag mạnh**; một weak ETag như `W/"rev-3"` không có ý nghĩa tương đương ETag mạnh cho việc bảo vệ cập nhật theo cách này. API muốn tránh lost update nên công bố ETag phù hợp và thực thi điều kiện **nguyên tử** cùng thao tác ghi.

### 9.2. `If-None-Match: *` khi chỉ muốn tạo mới

Khi client được phép tạo tại URI do mình chọn bằng `PUT` nhưng **không muốn ghi đè tài nguyên hiện có**:

```http
PUT /v1/webhook-configurations/HOOK-19 HTTP/1.1
Host: integrations.example.test
Authorization: Bearer <access-token>
If-None-Match: *
Content-Type: application/json

{
  "targetUrl": "https://partner.example.test/hooks/orders",
  "enabled": true
}
```

Nếu đã có biểu diễn hiện hành cho URI đó, điều kiện không thỏa và server thường trả `412 Precondition Failed`. Nếu chưa có và API cho phép tạo, request có thể tạo thành công và trả `201 Created`.

**Chú ý trạng thái sau xóa:** khi URI đã bị xóa nhưng hệ thống không cho tái sử dụng ID, API vẫn có thể từ chối tạo lại theo chính sách nghiệp vụ. `If-None-Match: *` chỉ kiểm tra điều kiện biểu diễn hiện hành theo ngữ nghĩa HTTP; nó **không tự quyết định** chính sách tombstone hay ID reuse.

### 9.3. Vì sao retry một request có điều kiện có thể nhận 412?

Giả sử client gửi `PUT` với `If-Match: "rev-3"`:

```mermaid
sequenceDiagram
    participant C as Client A
    participant S as API
    C->>S: GET resource
    S-->>C: 200 ETag "rev-3"
    C->>S: PUT update, If-Match "rev-3"
    S->>S: Cập nhật thành rev-4
    S--xC: Mất response thành công
    C->>S: Retry nguyên request, If-Match "rev-3"
    S-->>C: 412 vì hiện tại là rev-4
    Note over C,S: 412 lần retry không chứng minh lần đầu thất bại
```

Lần lặp thứ hai có thể trả `412` vì **lần đầu đã thành công**, hoặc vì một client khác sửa resource. Cần `GET` lại để đối chiếu trạng thái hiện hành và quyết định nghiệp vụ, thay vì coi `412` đồng nghĩa “không lần nào cập nhật”.

**`409 Conflict`** thường dùng cho xung đột với trạng thái/điều kiện nghiệp vụ (ví dụ đơn đã xác nhận không được sửa), trong khi **`412 Precondition Failed`** báo điều kiện HTTP như `If-Match` không thỏa. **`428 Precondition Required`** có thể dùng khi API yêu cầu request phải có điều kiện để tránh cập nhật mù. Chúng không thay thế nhau tùy tiện.

## 10. Ma trận quyết định phản hồi khi request được lặp

Bảng dưới đây là **phương án thiết kế minh họa**, không phải một mapping bắt buộc của HTTP cho mọi API.

| Phương thức và yêu cầu | Tài nguyên hiện có | Đã xóa / không tồn tại | Điều cần ghi vào hợp đồng |
| --- | --- | --- | --- |
| `GET /resources/{id}` | `200` và biểu diễn | `404`, hoặc `410` nếu phù hợp | Có che thông tin vì quyền không? Có cache/ETag không? |
| `HEAD /resources/{id}` | Status/header tương ứng với `GET`, không body | `404` hoặc `410` | Có hỗ trợ HEAD? Metadata nào được trả? |
| `PUT` cho URI được phép upsert | `200`/`204` khi thay thế | `201` nếu tạo được, nếu không thì lỗi phù hợp | Có cho tạo/tái tạo sau xóa? Thay thế những trường nào? |
| `PUT` với `If-Match` | Thành công nếu khớp ETag | Thường `412` khi điều kiện sai | ETag mạnh, kiểm tra nguyên tử, retry rồi đối chiếu |
| `PUT` với `If-None-Match: *` | Thường `412` | `201` nếu được phép tạo | Chính sách ID/tombstone còn được áp dụng |
| `PATCH` | Áp dụng patch hợp lệ hoặc từ chối | Thường `404`/`410` | Patch format, phép thay đổi có idempotent không? |
| `POST` tạo vào collection | Tạo một thành viên mới hoặc xử lý request | Không liên quan tới trạng thái một ID đích cụ thể nếu server cấp ID | Idempotency key, duplicate detection, cách tra cứu kết quả |
| `POST /resources/{id}:cancel` | Thành công hoặc lỗi nghiệp vụ tùy trạng thái | `404`/`410` hoặc lỗi được công bố | Khi đã hủy có trả thành công không? Có nhân đôi tác dụng phụ không? |
| `DELETE` | `200`/`202`/`204` tùy xử lý | `204`, `404` hoặc `410` tùy chính sách | Đã hoàn tất hay mới tiếp nhận? Có thể khôi phục không? |
| `DELETE` với `If-Match` | Chỉ xóa khi phiên bản còn khớp | `412` khi điều kiện sai, trừ ngoại lệ theo ngữ nghĩa HTTP | Có chấp nhận xóa vô điều kiện? Quản lý race thế nào? |

Trước khi chốt status, xem cả **nguồn trả response**: API gateway có thể trả `401`, `403`, `429`, `502`, `503` hoặc `504` mà request chưa đi đến dịch vụ nghiệp vụ. Lỗi `5xx` và timeout không bảo đảm thao tác ghi chưa xảy ra; client vẫn cần xác minh kết quả hoặc cơ chế retry an toàn.

## 11. Retry sau mất phản hồi: tách “đã gửi” khỏi “đã hoàn tất”

Hai trường hợp dễ nhầm:

**Trường hợp A — DELETE:** client gửi `DELETE /addresses/ADDR-17`, server xóa thành công nhưng response mất. Client gọi lại và nhận `404`. Nếu hợp đồng cho biết `404` có nghĩa tài nguyên không còn tồn tại ở URI, trạng thái mong muốn có thể đã đạt. Tuy nhiên, client chưa biết **ai** đã xóa và **có tác dụng phụ nào khác đã xảy ra**, nên các nghiệp vụ yêu cầu audit cần tra cứu thêm.

**Trường hợp B — POST thanh toán:** client gửi `POST /payments`, server xử lý thành công nhưng response mất. Client gọi lại với một khóa mới; hệ thống có thể tạo hai giao dịch. Vì `POST` không idempotent mặc nhiên, cần dùng lại **cùng khóa cho cùng ý định** hoặc tra cứu kết quả theo định danh giao dịch nghiệp vụ.

### 11.1. Quy trình retry an toàn

```mermaid
flowchart TD
    A["Không nhận response hoàn chỉnh"] --> B{"Phương thức và hiệu ứng có idempotent theo hợp đồng?"}
    B -->|Có| C["Thử lại có giới hạn, backoff và deadline"]
    B -->|Không / chưa rõ| D{"Có idempotency key hoặc cơ chế đối chiếu?"}
    D -->|Có| E["Giữ nguyên ý định, đối chiếu hoặc retry theo chính sách"]
    D -->|Không| F["Không retry mù: cần xác minh trạng thái hoặc xử lý thủ công"]
    C --> G["Đọc response; kiểm tra trạng thái hiện tại nếu cần"]
    E --> G
    G --> H{"Đã xác nhận kết quả mong muốn?"}
    H -->|Có| I["Kết thúc nghiệp vụ"]
    H -->|Chưa| J["Phân loại lỗi/điều kiện để quyết định tiếp"]
```

Sơ đồ không giả định mọi retry trên phương thức idempotent đều miễn phí. Dịch vụ có thể đang quá tải; cần giới hạn số lần, backoff có jitter, timeout và deadline tổng. Với `429` hoặc `503`, cân nhắc `Retry-After` khi có. Với lỗi schema, `401`, `403` hoặc xung đột nghiệp vụ không thể tự hết, việc gửi lại vô điều kiện thường không có ích.

### 11.2. “Exactly once” không tự có từ HTTP

HTTP chỉ chuyển thông điệp và quy định ngữ nghĩa phương thức. Nó không tự bảo đảm **một ý định nghiệp vụ được thực hiện chính xác một lần** xuyên qua nhiều service, hàng đợi và retry. Server có thể cần lưu trạng thái idempotency bền vững, ràng buộc duy nhất trong cơ sở dữ liệu, xử lý event trùng hoặc cơ chế đối chiếu.

Ví dụ xóa giỏ hàng có thể kích hoạt quy trình giải phóng giữ hàng. Phía cung cấp cần bảo đảm retry `DELETE` không làm **giải phóng hai lần** một lượng tồn đã cấp cho một lượt giữ, dù các event nội bộ bị giao lại. Đó là trách nhiệm triển khai cam kết hành vi.

## 12. Phân quyền, bảo mật và dữ liệu nhạy cảm khi tài nguyên biến mất

Việc tài nguyên không tồn tại đối với một caller không nhất thiết là thông tin được phép tiết lộ. Một endpoint có thể cố ý trả `404 Not Found` khi người gọi không có quyền biết đối tượng, thay vì `403 Forbidden`; chính sách phải nhất quán và không gây lộ dữ liệu qua body, thời gian phản hồi hay danh sách liên quan.

Các câu hỏi quan trọng:

- **Đọc một tài nguyên đã bị xóa:** caller có quyền biết ID đó từng tồn tại không? Có nên trả `410` hay chỉ `404`?
- **Khôi phục hoặc tái tạo:** đây có phải đặc quyền riêng, ví dụ chỉ quản trị viên được thực hiện?
- **Xóa tài nguyên có liên quan:** xóa đơn có làm xóa kiện, tài liệu, token hay chỉ thay đổi liên kết? Cần mô tả hậu điều kiện.
- **Dữ liệu đã lưu:** xóa công khai không tự xác định thời hạn xóa vật lý, backup, audit hoặc xử lý dữ liệu cá nhân theo nghĩa vụ phù hợp.
- **Link cũ:** client giữ `/resources/{id}` hoặc signed URL sau xóa có truy cập được không? Có cơ chế vô hiệu hóa khi cần không?
- **Thông tin trong log:** request lặp nên có request/correlation ID để đối chiếu, nhưng không ghi nguyên bearer token, dữ liệu nhạy cảm hoặc bí mật trong URL.

**Có quyền đọc tài nguyên không có nghĩa có quyền xóa, và có quyền xóa không có nghĩa có quyền khôi phục hoặc tái sử dụng ID.** Cần kiểm tra quyền theo đối tượng và hành động ở mỗi request, kể cả request retry.

## 13. Biến hợp đồng thành kiểm thử cụ thể

Một API không nên chỉ kiểm thử `DELETE` một lần thành công. Hãy kiểm thử các **chuỗi tương tác**:

| Kịch bản | Kỳ vọng |
| --- | --- |
| Đọc một địa chỉ hiện có hai lần liên tiếp | Cả hai request đúng hợp đồng; dữ liệu có thể khác nếu có cập nhật hợp lệ ở giữa |
| Đọc địa chỉ sau khi xóa thành công | `404` hoặc `410` theo chính sách; không trả lộ dữ liệu cũ |
| Xóa lần đầu rồi xóa lại | Kết quả theo hợp đồng; không thực hiện lại những tác dụng phụ nghiệp vụ không được phép nhân đôi |
| Xóa ID chưa từng tồn tại | `204`/`404` theo chính sách; không tiết lộ tài nguyên không có quyền |
| Gửi `PUT` giống nhau hai lần | Không tạo hai tài nguyên; trạng thái kết quả nhất quán với cùng biểu diễn |
| Gửi `PUT` sau khi tài nguyên đã xóa | Tái tạo hay từ chối đúng theo chính sách ID và quyền |
| `PUT` với `If-None-Match: *` khi URI đã tồn tại | `412` hoặc phản hồi điều kiện phù hợp; không ghi đè |
| Hai client đọc rev-3, một client cập nhật lên rev-4, client kia ghi với rev-3 | Client sau nhận `412`; không ghi đè rev-4 |
| Retry một `PATCH` thêm phần tử khi mất response | Không tự động gửi lại nếu phép patch không idempotent; dùng cơ chế bảo vệ thích hợp |
| `POST` tạo đơn với cùng idempotency key và payload | Trong thời hạn đã công bố chỉ tạo tối đa một đơn |
| Dùng lại idempotency key với payload khác | Bị từ chối theo hợp đồng; không lẫn hai ý định |
| `DELETE` với ETag lỗi thời | Không xóa nhầm phiên bản mới; phản hồi điều kiện đúng |
| Gọi lệnh hủy trên đơn đã hủy | Không nhân đôi hoàn tiền hay phát sinh tác dụng phụ sai; response theo quy tắc nghiệp vụ |
| Xóa rồi khôi phục tài nguyên (nếu hỗ trợ) | Danh tính, revision, cache và quyền truy cập được xử lý theo vòng đời công bố |

### 13.1. Ví dụ kiểm thử dạng kịch bản

```gherkin
Feature: Xóa địa chỉ giao hàng theo hợp đồng

  Scenario: Xóa địa chỉ hai lần
    Given địa chỉ ADDR-17 tồn tại và người gọi có quyền xóa
    When người gọi gửi DELETE /v1/addresses/ADDR-17
    Then server trả 204 và địa chỉ không còn được đọc qua URI đó
    When người gọi gửi DELETE /v1/addresses/ADDR-17 lần nữa
    Then server trả 404 theo chính sách của API này
    And không phát sinh thêm hiệu ứng xóa nghiệp vụ lần thứ hai

  Scenario: Từ chối xóa khi phiên bản đã thay đổi
    Given địa chỉ ADDR-17 có ETag "rev-4"
    When người gọi gửi DELETE với If-Match "rev-3"
    Then server trả 412
    And địa chỉ ADDR-17 vẫn tồn tại
```

Các kịch bản trên cố ý **chọn phương án 204 rồi 404** cho một API cụ thể; không có nghĩa mọi API phải trả giống vậy. Với endpoint hỗ trợ xóa bất đồng bộ, cần thêm kiểm thử `202` và tra cứu trạng thái job. Với endpoint chỉ được phép xóa mềm, cần kiểm chứng quyền đọc dữ liệu đã xóa và nghĩa vụ giữ/xóa dữ liệu.

## 14. Những nhầm lẫn dễ gây lỗi tích hợp

| Nhầm lẫn | Cách hiểu đúng hơn |
| --- | --- |
| “Idempotent nghĩa là response phải giống nhau.” | Idempotent nói về hiệu ứng dự kiến; status/body có thể khác giữa các lần gọi. |
| “`DELETE` lần hai trả `404` là vi phạm REST.” | `404` có thể phù hợp và `DELETE` vẫn idempotent về hiệu ứng mong muốn. |
| “`410` luôn tốt hơn `404` với tài nguyên đã xóa.” | `410` thích hợp khi biết tài nguyên không còn và tình trạng có khả năng lâu dài; không bắt buộc và có thể lộ thông tin quá khứ. |
| “`PUT` luôn tạo resource nếu nó chưa tồn tại.” | Server có thể giới hạn việc tạo theo quyền và hợp đồng; cần xem chính sách upsert. |
| “`PUT` idempotent nên không cần kiểm soát đồng thời.” | Lặp cùng request và ghi đè thay đổi của client khác là hai vấn đề khác nhau; cân nhắc ETag/`If-Match`. |
| “`PATCH` luôn là cập nhật một vài trường nên retry an toàn.” | Phép thêm, tăng, giảm hoặc thao tác trên mảng có thể không idempotent. |
| “`POST` có idempotency key là server tự hiểu.” | Cần triển khai server, quy tắc phạm vi khóa, thời hạn và chính sách khi payload khác. |
| “`412` sau retry có nghĩa request đầu chắc chắn thất bại.” | Request đầu có thể đã thành công rồi đổi ETag; cần đối chiếu trạng thái. |
| “`204` chứng minh dữ liệu đã biến mất khỏi mọi nơi.” | `DELETE` không tự bảo đảm xóa vật lý backup/log; nghĩa vụ dữ liệu cần hợp đồng riêng. |
| “`404` chắc chắn tài nguyên chưa từng tồn tại.” | Có thể đã xóa, chuyển, bị che quyền hoặc không có ở thời điểm hiện tại. |
| “Một URI cũ có thể tái sử dụng cho đối tượng mới mà không sao.” | Có thể làm client, link và cache cũ trỏ nhầm tài nguyên; cần chính sách danh tính. |

## 15. Bài tập tình huống: hợp đồng hủy đơn và xóa địa chỉ

Một ứng dụng thương mại điện tử có hai endpoint giả định:

```text
DELETE /v1/customers/CUS-91/addresses/ADDR-17
POST   /v1/orders/ORD-5831:cancel
```

Khách hàng nhấn “Xóa địa chỉ” hai lần. Cùng lúc, ứng dụng khác gửi yêu cầu hủy đơn hàng, nhưng nhận timeout. Hãy quyết định:

1. **Với xóa địa chỉ:** nếu lần đầu trả `204`, lần hai có nên trả `204` hay `404`? Chọn một chính sách, giải thích trạng thái tài nguyên sau cả hai lần, và nêu rõ `410` có phù hợp không.
2. **Với dữ liệu đồng thời:** nếu địa chỉ đã đổi từ revision 3 sang 4 trước khi xóa, có yêu cầu `If-Match` không? Nếu có, `412` giúp tránh điều gì?
3. **Với URI lồng:** khi xóa `ADDR-17`, server có kiểm tra địa chỉ thật sự thuộc `CUS-91` và caller có quyền xóa không? Biết ID có cấp quyền không?
4. **Với hủy đơn:** nếu lệnh đầu đã hủy thành công nhưng response mất, làm sao bảo đảm retry không tạo hai khoản hoàn tiền?
5. **Với trạng thái sau xóa:** nếu một địa chỉ đã xóa được khôi phục, URI và ETag cũ có được tái sử dụng không? Điều này ảnh hưởng cache và link cũ thế nào?
6. **Với phía tiêu thụ:** một response `404` sau retry có đủ để hiển thị “địa chỉ đã xóa thành công” hay cần tra cứu/audit thêm tùy nghiệp vụ?

Một phương án giải thích hợp lý: API địa chỉ có thể trả `204` cho lần xóa đầu, `404` cho các lần sau mà vẫn idempotent; từ chối xóa khi ETag không khớp để tránh xóa dữ liệu mới; API hủy đơn dùng **idempotency key của ý định hủy** và kiểm tra trạng thái hiện tại để không hoàn tiền hai lần. Cả hai phải kiểm tra quyền trên tài nguyên, xử lý trường hợp tài nguyên đã biến mất và ghi nhận hành vi lặp trong hợp đồng thay vì để client tự đoán.

## 16. Tổng kết

Thiết kế **hợp đồng khi thao tác lặp lại trên tài nguyên đã tồn tại hoặc đã bị xóa** cần bắt đầu từ ba câu hỏi: **phương thức HTTP hứa hẹn hiệu ứng gì, tài nguyên đang ở trạng thái nào, và bên gọi biết chắc điều gì về lần xử lý trước?** `GET`/`HEAD` là những thao tác đọc safe; `PUT`/`DELETE` idempotent về hiệu ứng dự kiến; `POST`/`PATCH` cần đánh giá hành vi cụ thể và cơ chế chống trùng khi cần.

Một API đáng tin cậy phải giải thích rõ **`204`, `404`, `410`, `409`, `412` và `428` được dùng khi nào**, có cho tạo lại sau xóa hay không, ID có được tái sử dụng không, và retry sau mất phản hồi có an toàn đến đâu. Cùng với phân quyền, ETag/conditional requests, kiểm soát đồng thời, timeout và kiểm thử chuỗi tương tác, các quy tắc này giúp phía tiêu thụ dự đoán đúng kết quả mà không phải phụ thuộc vào cách lưu trữ hay triển khai nội bộ.
