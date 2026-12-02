# Giới hạn kích thước trang, trang cuối và danh sách không có kết quả

## 1. Bài toán: một danh sách không thể trả vô hạn

Hệ thống A đồng bộ đơn hàng từ hệ thống B. Ban đầu A gọi:

~~~http
GET /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
~~~

Nếu B có một triệu đơn, trả toàn bộ trong một response sẽ làm tăng bộ nhớ, thời gian chờ, băng thông và nguy cơ timeout. B chuyển sang API phân trang:

~~~http
GET /v1/orders?limit=10&offset=20 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
~~~

Giả sử bộ lọc hiện tại chỉ có 23 đơn hợp lệ. Request trên sẽ nhận **3 đơn cuối**. Nếu A yêu cầu `offset=30`, nó không nên gặp “lỗi hệ thống” chỉ vì không còn đơn nào: đây có thể là **danh sách rỗng hợp lệ**.

Tuy nhiên, còn nhiều câu hỏi có thể gây lỗi tích hợp:

- Nếu client yêu cầu `limit=10000` nhưng server chỉ cho tối đa 100, API trả lỗi hay tự giảm kích thước?
- Một trang có đúng 10 phần tử có chắc còn trang kế tiếp không?
- “Không có kết quả” khác “đã đến trang cuối” và “URI không tồn tại” thế nào?
- Với phân trang cursor, server cho biết **không còn trang tiếp theo** bằng gì?
- Nếu dữ liệu thay đổi trong lúc tải trang, `totalCount`, `hasNext` và nội dung có còn nhất quán không?
- Khi GET collection rỗng, nên trả **200**, **204**, **404** hay **206**?
- Khi API thay đổi giới hạn kích thước trang, client cũ có thể tiếp tục hoạt động không?

Đây là nội dung cốt lõi của chương **“Thiết kế truy vấn, tập hợp và phân trang”** trong **INTEGRATION_API_FUNDAMENTALS**. API là **hợp đồng giao tiếp giữa các hệ thống**: method, URI, cấu trúc dữ liệu, metadata, mã HTTP và chính sách lỗi phải giúp client đi từ trang đầu đến trang cuối **một cách có thể dự đoán, hiệu quả và an toàn**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Thiết kế `defaultLimit`, `maxLimit` và cách xử lý tham số kích thước trang không hợp lệ.
2. Nhận diện **trang cuối**, kể cả khi trang cuối có **đúng bằng** kích thước trang.
3. Phân biệt **collection rỗng**, **trang vượt cuối**, **tài nguyên cha không tồn tại** và **cursor sai/hết hạn**.
4. Áp dụng metadata `hasNext`, `nextCursor`, `totalCount` hoặc liên kết `next` theo hợp đồng.
5. Xem xét thứ tự ổn định, dữ liệu thay đổi giữa các request, kiểm soát quyền, hiệu năng và khả năng tương thích.
6. Xây ví dụ OpenAPI, mã client, ma trận kiểm thử và checklist cho một endpoint collection.

## 2. Ngôn ngữ chung: collection, page, page size và kết quả

**Collection** là tài nguyên đại diện một tập hợp thực thể, chẳng hạn `/v1/orders` hoặc `/v1/customers/{id}/orders`.

**Page** là một tập con được trả trong một lần gọi API, theo thứ tự và quy tắc phân trang đã thống nhất.

**Page size** thường là số phần tử tối đa client yêu cầu hoặc server áp dụng cho một response. Nó **không phải** số phần tử bắt buộc phải có trong trang.

**Last page** là trang mà tại thời điểm xử lý, API xác định không còn trang kế tiếp phù hợp với truy vấn và cơ chế nhất quán đã cam kết.

**Empty result** nghĩa là tập phần tử trả về có độ dài bằng 0. Điều đó có thể xảy ra ở ngay trang đầu, ở một trang vượt cuối, hoặc trong tình huống dữ liệu đang thay đổi.

Ví dụ một response collection có cấu trúc rõ:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    { "id": "ord-021", "status": "CONFIRMED" },
    { "id": "ord-022", "status": "CONFIRMED" },
    { "id": "ord-023", "status": "CONFIRMED" }
  ],
  "page": {
    "offset": 20,
    "limit": 10,
    "returnedCount": 3,
    "hasNext": false
  }
}
~~~

Ở ví dụ:

- Client yêu cầu tối đa **10** phần tử.
- Server trả **3** phần tử do tập kết quả đã gần hết.
- `offset=20` chỉ vị trí bắt đầu theo quy ước **đếm từ 0**.
- `hasNext=false` nói rằng không có trang kế tiếp theo trạng thái truy vấn được server đánh giá.
- `returnedCount` là số phần tử của **response hiện tại**, không phải tổng số đơn trong cơ sở dữ liệu.

Các tên `items`, `page`, `returnedCount`, `hasNext` là **lựa chọn của API minh họa**. HTTP không bắt buộc mọi API trả đúng JSON schema này. Hợp đồng phải định nghĩa chúng trước khi client phụ thuộc vào chúng.

## 3. Giới hạn kích thước trang: default, maximum và effective limit

Đối với mỗi collection, cần xác định ít nhất ba giá trị:

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Default limit** | 20 | Kích thước trang được dùng khi client không cung cấp `limit` |
| **Maximum limit** | 100 | Số phần tử tối đa API cho phép trong một request |
| **Effective limit** | 50 | Giới hạn thực tế server đã áp dụng cho request cụ thể |

Ví dụ:

~~~text
GET /v1/orders             -> defaultLimit = 20
GET /v1/orders?limit=10    -> effectiveLimit = 10
GET /v1/orders?limit=50    -> effectiveLimit = 50
GET /v1/orders?limit=100   -> effectiveLimit = 100
GET /v1/orders?limit=500   -> xử lý theo chính sách vượt max
~~~

**Không có con số tối đa chung do HTTP quy định.** Kích thước 20/100 chỉ để minh họa. API thực tế phải chọn dựa trên khối lượng mỗi item, backend, latency, quota và mục tiêu sử dụng.

### 3.1. Tại sao cần giới hạn?

Một item có thể chứa vài trường ngắn hoặc hàng chục kilobyte JSON. Nếu không giới hạn, client có thể yêu cầu `limit=1000000`, dẫn đến:

- Truy vấn, serialization và xử lý nhiều bản ghi cùng lúc.
- Body lớn, tăng độ trễ và rủi ro hết bộ nhớ ở cả client/server.
- Timeout hoặc connection reset giữa chừng.
- Lưu lượng tăng vọt và gây áp lực lên các dịch vụ phụ thuộc.
- Truy vấn không có index phù hợp phải quét/sắp xếp một lượng dữ liệu lớn.
- Bên gọi thiếu kiểm soát có thể khai thác endpoint để gây quá tải.

Giới hạn trang là **hợp đồng về hiệu năng và độ tin cậy**, không chỉ là một chi tiết giao diện.

### 3.2. Vượt max: từ chối hay tự giảm?

Hai chính sách đều có thể hợp lệ, nhưng **không nên trộn lẫn**:

**Phương án A — từ chối:**

~~~http
GET /v1/orders?limit=500 HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-page-size",
  "title": "Kích thước trang không hợp lệ",
  "status": 422,
  "code": "PAGE_SIZE_EXCEEDS_MAXIMUM",
  "detail": "limit phải nằm trong khoảng từ 1 đến 100.",
  "maxLimit": 100
}
~~~

Ưu điểm: client nhận ra mình đang vi phạm hợp đồng và sửa request rõ ràng. Nhược điểm: cần xử lý lỗi khi client muốn dữ liệu nhiều hơn.

**Phương án B — clamp về max:**

~~~text
GET /v1/orders?limit=500
  -> server áp dụng limit = 100
  -> trả 200, metadata nêu effectiveLimit = 100
~~~

Ưu điểm: có thể giảm lỗi trong một số bối cảnh tương tác. Nhược điểm: client có thể **hiểu nhầm server thực sự trả đủ 500 phần tử** hoặc dùng `offset += 500` và bỏ qua dữ liệu.

Nếu chọn clamp, **bắt buộc tài liệu hóa hành vi và trả effective limit rõ ràng**. Không âm thầm cắt bớt mà để client tưởng `limit` yêu cầu luôn được tôn trọng.

### 3.3. Giá trị biên của limit

Một chính sách chặt chẽ có thể là **số nguyên thập phân dương từ 1 đến 100**, không chấp nhận lặp parameter:

| Query | Xử lý minh họa |
| --- | --- |
| Không có `limit` | Dùng mặc định 20 |
| `limit=1` | Hợp lệ |
| `limit=100` | Hợp lệ |
| `limit=0` | Lỗi; không dùng 0 để ngầm yêu cầu count-only |
| `limit=-1` | Lỗi; không có trang kích thước âm |
| `limit=1.5` | Lỗi; phải là integer |
| `limit=abc` | Lỗi parse |
| `limit=` | Lỗi giá trị trống |
| `limit=20&limit=30` | Lỗi scalar trùng tên |
| `limit=101` | Lỗi hoặc clamp theo một chính sách đã công bố |

Một API muốn hỗ trợ **truy vấn chỉ lấy số lượng** nên thiết kế riêng và mô tả rõ, thay vì để `limit=0` mang ý nghĩa ngầm gây khó hiểu giữa các SDK.

### 3.4. Đừng nhầm limit với số lượng phần tử thực trả

Nếu client yêu cầu `limit=100` và response chỉ có **7 item**, metadata `limit=100` vẫn có thể hoàn toàn đúng: đó là **kích thước trang được áp dụng**, không phải **số phần tử thực nhận**.

API có thể công bố hai field:

~~~json
{
  "page": {
    "limit": 100,
    "returnedCount": 7
  }
}
~~~

Client nên dùng `items.length` hoặc `returnedCount` cho số phần tử hiện tại, và dùng `limit` theo quy tắc đã công bố khi tính bước tiếp theo. Với cursor, tốt hơn là **theo `nextCursor`**, không tự cộng offset.

## 4. Offset pagination: minh họa trang đầu, giữa, cuối và vượt cuối

Với offset pagination, client thường truyền:

~~~text
GET /v1/orders?limit=10&offset=0
GET /v1/orders?limit=10&offset=10
GET /v1/orders?limit=10&offset=20
~~~

Ở đây `offset` là số phần tử bị bỏ qua trước vị trí bắt đầu theo thứ tự kết quả. Hợp đồng phải nêu `offset` đếm từ **0**, chấp nhận số nguyên không âm và được dùng cùng một bộ lọc/sắp xếp.

Giả sử có **23 đơn** được sắp xếp ổn định:

| Request | Vị trí logic | Số phần tử | Trang cuối? |
| --- | --- | --- | --- |
| `limit=10&offset=0` | 0–9 | 10 | Chưa |
| `limit=10&offset=10` | 10–19 | 10 | Chưa |
| `limit=10&offset=20` | 20–22 | 3 | Có |
| `limit=10&offset=30` | Vượt quá tập 23 | 0 | Không còn gì để đọc |

Nếu dùng chỉ số `page` đếm từ **1** thay vì offset:

~~~text
GET /v1/orders?page=1&pageSize=10  -> item 1–10
GET /v1/orders?page=2&pageSize=10  -> item 11–20
GET /v1/orders?page=3&pageSize=10  -> item 21–23
GET /v1/orders?page=4&pageSize=10  -> danh sách rỗng
~~~

Với dữ liệu ổn định và `page >= 1`, công thức tương ứng là:

~~~text
offset = (page - 1) * pageSize
~~~

**Không được tự trộn** `page` bắt đầu từ 0 với `page` bắt đầu từ 1. Một lỗi lệch đơn vị hoặc chỉ số có thể khiến client bỏ sót nguyên một trang.

### 4.1. Offset vượt cuối không mặc nhiên là 404

Một request `GET /v1/orders?offset=30&limit=10` đến **collection tồn tại** vẫn là request GET hợp lệ nếu `offset=30` nằm trong miền giá trị được phép. Nếu không còn item, một hợp đồng phổ biến trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [],
  "page": {
    "offset": 30,
    "limit": 10,
    "returnedCount": 0,
    "hasNext": false
  }
}
~~~

Điều này khác hẳn `GET /v1/orders/unknown-id` trả 404 do **tài nguyên chi tiết** không tồn tại. Trạng thái hợp lệ của một collection có thể là **không chứa phần tử nào**.

### 4.2. Không nên tự động chuyển yêu cầu vượt cuối về trang cuối

Nếu client hỏi `page=9` nhưng hiện chỉ có 3 trang, tự động trả nội dung trang 3 mà không thông báo sẽ làm sai kết quả và gây khó debug. Nên công bố rõ:

- Trả **200 với `items: []`**, giữ `page=9` trong metadata; hoặc
- Có một chính sách lỗi khác, nếu thật sự có lý do nghiệp vụ và được tài liệu hóa.

Với list API thông dụng, **200 + mảng rỗng** dễ xử lý nhất, đặc biệt cho truy vấn lọc có số lượng kết quả biến động. Không cần invent lỗi “page not found” chỉ vì danh sách hết dữ liệu.

## 5. Trang cuối không đồng nghĩa một trang có ít item hơn limit

Một quy tắc sơ sài thường gặp là:

~~~text
if items.length < limit:
    stop
else:
    requestNextPage()
~~~

Quy tắc này có thể dùng để **phát hiện chắc chắn trang cuối khi ít hơn limit** trong một snapshot ổn định, nhưng **không đủ để xác định trang cuối chính xác khi items.length == limit**.

Ví dụ có **20 đơn**, `limit=10`:

| Trang | Số item | Còn trang tiếp theo? |
| --- | --- | --- |
| 1 | 10 | Có |
| 2 | 10 | **Không** |

Nếu client chỉ dựa vào `items.length == 10`, nó sẽ gọi trang 3 và nhận `[]` mới dừng. Đây không nhất thiết là lỗi nghiêm trọng, nhưng phát sinh request không cần thiết và làm client khó phân biệt trạng thái cuối khi các tác vụ cần đối soát.

### 5.1. Cách xác định hasNext bằng limit + 1

Một server không muốn đếm tổng toàn bộ có thể đọc **tối đa `limit + 1` kết quả phù hợp**:

~~~text
effectiveLimit = 10
fetchCount = effectiveLimit + 1  # 11 bản ghi

Nếu query đọc được 11:
    items trả về = 10
    hasNext = true
Nếu query đọc được <= 10:
    items trả về = tất cả bản ghi đã đọc
    hasNext = false
~~~

Ví dụ 20 đơn:

- Trang 1 tại offset 0 đọc được 11 → trả 10, `hasNext=true`.
- Trang 2 tại offset 10 đọc được đúng 10 → trả 10, `hasNext=false`.

**Đây là cách kiểm tra có phần tử tiếp theo**, không phải một phép tính tổng `totalCount`. Phải áp dụng **filter và kiểm soát quyền** trước khi xác định `limit+1`; nếu lọc phần tử trái phép sau khi lấy dữ liệu, `hasNext` có thể sai hoặc rò rỉ sự tồn tại của bản ghi không được phép.

### 5.2. hasNext là một cam kết có phạm vi thời gian

Khi tập dữ liệu thay đổi ngay sau request, `hasNext=true` ở response trước không đảm bảo request tiếp theo chắc chắn có item; chúng có thể đã bị xóa hoặc thay trạng thái. Cũng có thể `hasNext=false` nhưng sau đó một đơn mới được tạo.

Vì vậy, cần hiểu `hasNext` theo **trạng thái mà server đã quan sát khi tính trang**, trừ khi API cung cấp cơ chế **snapshot** với cam kết ổn định qua nhiều trang.

### 5.3. Không đặt cờ cuối trang một cách mâu thuẫn

Một response không nên trả:

~~~json
{
  "items": [],
  "page": {
    "hasNext": true,
    "nextOffset": null
  }
}
~~~

trừ khi API có ngữ nghĩa đặc biệt được giải thích, vì client khó quyết định có nên đi tiếp. Thông thường, nếu `hasNext=false` thì **không cung cấp next link** hoặc đặt `nextCursor=null`; nếu `hasNext=true` thì cần cách xác định trang tiếp theo.

## 6. Cursor pagination: trang cuối được báo qua nextCursor/next link

Trong cursor pagination, client thường không tự cộng offset. Nó bắt đầu bằng:

~~~http
GET /v1/orders?limit=3&sort=createdAt_desc HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

Response minh họa:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    { "id": "ord-105", "createdAt": "2026-11-27T09:05:00Z" },
    { "id": "ord-104", "createdAt": "2026-11-27T09:04:00Z" },
    { "id": "ord-103", "createdAt": "2026-11-27T09:03:00Z" }
  ],
  "page": {
    "limit": 3,
    "returnedCount": 3,
    "hasNext": true,
    "nextCursor": "cursor-example-1"
  }
}
~~~

Đối tác dùng cursor **đúng như server phát hành**:

~~~http
GET /v1/orders?limit=3&sort=createdAt_desc&cursor=cursor-example-1 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

Một trang cuối có thể trả **đúng 3 item** nhưng vẫn không còn trang sau:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    { "id": "ord-102", "createdAt": "2026-11-27T09:02:00Z" },
    { "id": "ord-101", "createdAt": "2026-11-27T09:01:00Z" },
    { "id": "ord-100", "createdAt": "2026-11-27T09:00:00Z" }
  ],
  "page": {
    "limit": 3,
    "returnedCount": 3,
    "hasNext": false,
    "nextCursor": null
  }
}
~~~

**`nextCursor=null` (hoặc thiếu next link theo hợp đồng) là tín hiệu kết thúc.** Client không nên tự đoán “trang nào có đúng 3 item thì phải còn trang sau”. Cũng không nên tự tính nội dung cursor từ ID cuối nếu API không cho phép.

### 6.1. Cursor thường là opaque

Một cursor có thể chứa hoặc tham chiếu đến:

- Giá trị khóa sắp xếp cuối cùng đã trả.
- ID dùng phá hòa khi timestamp bằng nhau.
- Bộ lọc, sort và/hoặc mã băm của chúng.
- Tenant và phạm vi quyền theo chính sách.
- Phiên bản schema cursor, thời hạn hết hiệu lực hoặc snapshot ID.

Nhưng những chi tiết đó là **nội bộ của server**. Client nên giữ cursor như **chuỗi opaque**: không decode, sửa, ghép, dự đoán hay tự phát hành.

### 6.2. Cursor có thể hết hạn hoặc trở nên không phù hợp

Khi client dùng một cursor cũ, sai định dạng, thuộc bộ lọc khác hoặc tenant khác, server nên phản hồi có thể lập trình được. Ví dụ:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-cursor",
  "title": "Cursor không hợp lệ",
  "status": 400,
  "code": "INVALID_CURSOR",
  "detail": "Cursor không hợp lệ cho truy vấn hiện tại."
}
~~~

Với cursor thực sự **hết hạn** theo vòng đời server, API cũng có thể chọn mã khác như 410 theo hợp đồng nếu biểu diễn đó có ý nghĩa phù hợp. Không có một mã HTTP bắt buộc chung cho mọi cursor hết hạn; quan trọng là **không trả danh sách rỗng như thể đã đọc đến trang cuối** khi thực tế request không thể tiếp tục.

### 6.3. Kích thước trang giữa các lần gọi

Nếu cursor đã gắn với `limit=3`, client đổi request tiếp thành `limit=100` có được không? **Phải do hợp đồng quyết định**. Có API cho đổi page size trong giới hạn mà vẫn giữ vị trí cursor; có API ràng buộc cursor với tất cả tham số phân trang để giữ tính nhất quán. Hãy mô tả rõ các trường được phép đổi trong lúc duyệt.

## 7. Ba trạng thái dễ nhầm: collection rỗng, trang cuối và tài nguyên cha không tồn tại

### 7.1. Collection hợp lệ nhưng không có kết quả

Client lọc các đơn đã hủy trong một ngày và không tìm thấy bản ghi:

~~~http
GET /v1/orders?status=CANCELLED&createdDate=2026-11-27&limit=20 HTTP/1.1
Accept: application/json
Authorization: Bearer <access-token>
~~~

Response được khuyến nghị cho hợp đồng list thông thường:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [],
  "page": {
    "limit": 20,
    "returnedCount": 0,
    "hasNext": false,
    "nextCursor": null
  }
}
~~~

`items: []` là một **mảng rỗng**, không phải `null`, không phải thiếu field và không phải body rỗng. Điều này giúp client dùng một schema nhất quán cho cả trang có phần tử và trang không có phần tử.

### 7.2. Trang cuối có phần tử

Ví dụ tổng cộng 23 bản ghi và `limit=10`, trang thứ ba có 3 item:

~~~json
{
  "items": [
    { "id": "ord-021" },
    { "id": "ord-022" },
    { "id": "ord-023" }
  ],
  "page": {
    "offset": 20,
    "limit": 10,
    "returnedCount": 3,
    "hasNext": false
  }
}
~~~

Đây là **trang cuối không rỗng**.

### 7.3. Trang vượt cuối có mảng rỗng

Ví dụ `offset=30` trong tập ổn định chỉ có 23 bản ghi:

~~~json
{
  "items": [],
  "page": {
    "offset": 30,
    "limit": 10,
    "returnedCount": 0,
    "hasNext": false
  }
}
~~~

Đây là **trang vượt cuối**, không phải collection toàn bộ rỗng. Để phân biệt từ response, client có thể dùng `offset`, `page` hoặc `totalCount` nếu API cung cấp; không chỉ nhìn `items.length`.

### 7.4. Cha không tồn tại

Request:

~~~http
GET /v1/customers/cus-unknown/orders HTTP/1.1
Authorization: Bearer <access-token>
~~~

Nếu `cus-unknown` không tồn tại hoặc không được phép tiết lộ, API có thể trả **404 Not Found** cho **tài nguyên cha**. Điều này khác trường hợp khách hàng có tồn tại, được phép truy cập nhưng chưa có đơn: khi đó **200 với `items: []`** thường phù hợp hơn.

**Phân quyền vẫn quan trọng:** một số API chọn 404 để không tiết lộ tài nguyên thuộc tenant khác; không suy ra “404 nghĩa là không có dữ liệu của mọi tenant”.

## 8. Vì sao 200 + items: [] thường phù hợp hơn 204 hoặc 404?

Khi client gọi một collection hợp lệ mà không có item, thông thường nên dùng:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{ "items": [], "page": { "limit": 20, "hasNext": false } }
~~~

**Lợi ích của 200:**

- Client có thể parse cùng một response schema với các trang có item.
- Có thể trả metadata như `limit`, `hasNext`, `totalCount`, `nextCursor`.
- Có thể phân biệt truy vấn rỗng với lỗi truy vấn theo status.
- Tránh việc client phải phát triển nhánh đặc biệt cho một loại trang bình thường.
- Dễ mô tả response shape và kiểm thử hợp đồng.

**204 No Content** là status HTTP hợp lệ trong bối cảnh thích hợp, nhưng **không có body**. Nếu API list đang cam kết JSON metadata, dùng 204 cho trang rỗng làm mất metadata và buộc client xử lý khác.

**404 Not Found** nói về việc không tìm thấy tài nguyên đích (hoặc server không muốn tiết lộ), không mặc nhiên là “query trả 0 phần tử”. Dùng 404 cho list không có kết quả dễ khiến client coi một trạng thái dữ liệu bình thường như lỗi.

**206 Partial Content** là mã phản hồi cho HTTP range requests khi trả một phần representation. **Không mặc định dùng 206 chỉ vì API phân trang JSON**: pagination theo `limit`/`offset` hoặc cursor là lựa chọn ở tầng ứng dụng, thường trả 200. Chỉ khi API có hợp đồng HTTP range thật sự phù hợp mới xem xét 206 theo ngữ nghĩa riêng.

Tương tự, **416 Range Not Satisfiable** thuộc cơ chế HTTP Range khi phạm vi byte/range không thể được đáp ứng theo quy tắc giao thức; **không mặc định dùng 416 cho `page=9` hoặc `offset=30` vượt cuối collection**. Đó là tình huống phân trang ứng dụng cần được xử lý theo hợp đồng riêng, trong bài này là 200 với `items: []`.

## 9. Đếm tổng: totalCount và totalPages có thật sự cần không?

Một số giao diện cần hiển thị “23 kết quả, 3 trang”. API có thể thêm:

~~~json
{
  "items": [
    { "id": "ord-021" },
    { "id": "ord-022" },
    { "id": "ord-023" }
  ],
  "page": {
    "pageNumber": 3,
    "pageSize": 10,
    "returnedCount": 3,
    "totalCount": 23,
    "totalPages": 3,
    "hasNext": false
  }
}
~~~

Nếu `totalCount` chính xác là 23, `pageSize=10` và API đánh số trang từ 1:

~~~text
totalPages = ceil(totalCount / pageSize)
           = ceil(23 / 10)
           = 3
~~~

### 9.1. Với collection hoàn toàn rỗng

Nếu `totalCount=0`, một quy ước thường gặp là `totalPages=0`:

~~~json
{
  "items": [],
  "page": {
    "pageNumber": 1,
    "pageSize": 10,
    "returnedCount": 0,
    "totalCount": 0,
    "totalPages": 0,
    "hasNext": false
  }
}
~~~

Một số giao diện chọn hiển thị “trang 1/1” dù không có item; đó là **quy ước UI**, không bắt buộc API phải trả `totalPages=1`. Nếu API chọn quy tắc khác, cần ghi rõ để tránh lỗi chia trang, nút Next/Previous và việc hiển thị “0/0”.

### 9.2. Tổng số phần tử có thể rất đắt

Để trả `totalCount` chính xác, server có thể cần thêm một truy vấn `COUNT(*)` trên tập dữ liệu có filter, tenant, quyền và điều kiện truy cập phức tạp. Với collection lớn, phép đếm có thể tốn thời gian hoặc không cùng snapshot với truy vấn item.

**Không bắt buộc mỗi list endpoint phải trả totalCount.** Nhiều API cursor chỉ cung cấp `hasNext` và `nextCursor` để giảm chi phí. Client muốn “Load more” thường không cần biết tổng số trang.

### 9.3. Exact count, estimated count và unknown count

Nếu vẫn công bố số lượng, phải nói rõ:

| Loại | Ý nghĩa | Khuyến nghị |
| --- | --- | --- |
| **Exact count** | Tổng số phần tử khớp filter/authorization ở một thời điểm/snapshot | Công bố phạm vi và tính nhất quán |
| **Estimated count** | Số ước lượng | Đánh dấu rõ `isEstimated` hoặc tên field; không giả chính xác |
| **Unknown/omitted** | Không tính hoặc không thể công bố | Bỏ field hoặc dùng quy ước null riêng đã khai báo |

Không nên trả `totalCount=0` khi server **không đếm**, vì client sẽ hiểu là không có dữ liệu. Trường không được tính cần phân biệt rõ với **giá trị 0 thực**.

### 9.4. Count có thể không đồng bộ với item

Nếu một request đếm tổng trước rồi đọc dữ liệu sau, giữa hai bước có thể xuất hiện/xóa bản ghi. Khi API đòi hỏi total chính xác nhất quán với page, cần cơ chế transaction/snapshot hoặc chiến lược phù hợp. Nếu chỉ có nhất quán tại thời điểm riêng, phải mô tả độ lệch có thể xảy ra.

## 10. Sắp xếp ổn định là điều kiện quan trọng của phân trang

Khi API trả nhiều trang, cần một thứ tự xác định để client không thấy item lặp hoặc bỏ sót chỉ vì thứ tự không ổn định.

Ví dụ:

~~~text
GET /v1/orders?limit=10&sort=createdAt_desc
~~~

Nếu nhiều đơn có cùng `createdAt`, chỉ `ORDER BY created_at DESC` có thể không xác định thứ tự giữa chúng. Nên có **tie-breaker** ổn định như ID:

~~~sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :tenantId
ORDER BY created_at DESC, id DESC
LIMIT :limit
OFFSET :offset;
~~~

Ở đây `id` giúp phá hòa khi timestamp bằng nhau. Đây là ví dụ SQL minh họa; cách binding, index và quy tắc tenant phải phù hợp DBMS được dùng.

### 10.1. Sắp xếp phải thống nhất giữa các trang

Nếu page 1 dùng `sort=createdAt_desc` nhưng page 2 chuyển thành `sort=id_asc`, client không còn đang duyệt **cùng một collection theo cùng thứ tự**.

Với offset, phải giữ cố định **filter, sort, page size policy** và phạm vi quyền. Với cursor, server nên buộc cursor vào filter/sort hoặc từ chối cursor không còn phù hợp.

### 10.2. Thêm bản ghi có thể làm lệch offset

Giả sử trang 1 hiển thị các đơn mới nhất. Trong lúc client chuẩn bị lấy trang 2, có một đơn mới được tạo ở đầu danh sách. Offset của các item cũ dịch sang phải. Nếu client vẫn lấy `offset=10`, nó có thể nhìn lại một đơn đã có ở trang 1; nếu có bản ghi bị xóa, nó có thể bỏ sót một đơn.

Đây là **nhược điểm của offset pagination trên tập dữ liệu biến động**, không phải lỗi lập trình chỉ cần tăng offset khác đi là xong. Cursor dựa trên khóa ổn định thường phù hợp hơn khi cần duyệt liên tục các bản ghi đang thay đổi, nhưng cũng phải thiết kế quy tắc nhất quán và snapshot nếu cần cam kết mạnh.

## 11. Cursor/keyset và tính nhất quán khi dữ liệu thay đổi

Một chiến lược cursor thường dựa trên **khóa sắp xếp cuối cùng** trả cho client, thay vì vị trí số `offset`.

Với sort `created_at DESC, id DESC`, truy vấn minh họa để lấy trang tiếp sau `lastCreatedAt, lastId`:

~~~sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :tenantId
  AND status = :requestedStatus
  AND (
    created_at < :lastCreatedAt
    OR (
      created_at = :lastCreatedAt
      AND id < :lastId
    )
  )
ORDER BY created_at DESC, id DESC
LIMIT :effectiveLimitPlusOne;
~~~

Server lấy tối đa `limit+1`, trả tối đa `limit`, và quyết định có `nextCursor`. Trong thực tế:

- `lastCreatedAt` và `lastId` nằm trong hoặc được tham chiếu bởi cursor opaque.
- Phải áp dụng **filter, tenant, quyền** nhất quán với request đầu.
- Cần index thích hợp để truy vấn keyset hiệu quả.
- Nếu `created_at` hoặc sort key của một item thay đổi, có thể vẫn phát sinh item bị lặp/bỏ sót nếu không có snapshot hoặc quy tắc bất biến.

**Cursor không tự bảo đảm snapshot consistency.** Nó chỉ cung cấp một cách tiếp tục duyệt thường ổn định hơn offset với một số kiểu thay đổi. Nếu nghiệp vụ cần danh sách **đúng như tại một thời điểm**, API phải mô tả rõ snapshot token, watermark, transaction isolation hoặc cách duyệt export có tính nhất quán mạnh.

### 11.1. Snapshot và hành vi khi trang cuối thay đổi

Một API có thể chụp trạng thái tập kết quả ở đầu phiên duyệt và phát hành cursor tham chiếu snapshot. Khi đó `hasNext` và “trang cuối” có thể gắn với **snapshot này**, không phụ thuộc các bản ghi mới đến sau.

Nhưng snapshot có chi phí lưu trữ/transaction và thời hạn sống. Nếu cursor hết hạn, server phải báo lỗi rõ thay vì âm thầm bắt đầu từ trang đầu hoặc trả danh sách rỗng.

### 11.2. Không dùng hasNext như cam kết lịch sử không đổi

Khi một hệ thống A đồng bộ dữ liệu định kỳ, phân trang chỉ là **cơ chế truy cập collection**. Để bảo đảm không bỏ lỡ thay đổi giữa các lần đồng bộ, A có thể cần:

- Truy vấn theo `updatedSince` với watermark và tie-breaker.
- Change feed hoặc webhook có xử lý trùng và thứ tự.
- Export có snapshot nhất quán.
- Đối soát định kỳ theo business ID.

Không nên xem “đã đọc hết các trang ở thời điểm này” là chứng minh rằng **mọi thay đổi tương lai đã được nhận**.

## 12. Metadata trang cuối: chọn một tín hiệu có thể lập trình được

Một API có thể chọn một hoặc vài tín hiệu:

| Tín hiệu | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `hasNext` | `false` | Server đã xác định không có trang tiếp theo |
| `nextCursor` | `null` | Không có cursor cho trang tiếp theo |
| `next` link | Không có | Không còn liên kết điều hướng tiếp |
| `nextOffset` | `null` | Không có offset tiếp được phát hành |
| `isLastPage` | `true` | Trang này là trang cuối |
| `totalPages` + `pageNumber` | `3` và `3` | Trang hiện tại đạt tổng số trang chính xác |

Các field này có thể cùng tồn tại nhưng phải **nhất quán**. Đừng trả `hasNext=false` đồng thời `nextCursor` khác null theo một cách khiến client không biết tín hiệu nào có ưu tiên.

### 12.1. Link header là một lựa chọn

Ngoài JSON, một API có thể dùng HTTP `Link` theo quy ước Web Linking:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Link: </v1/orders?limit=10&offset=10>; rel="next"

{
  "items": [
    { "id": "ord-001" }
  ],
  "page": { "hasNext": true }
}
~~~

Ví dụ body chỉ rút gọn, không nhất thiết chứa đủ `limit` item. `Link` giúp client có đường truy cập tiếp thay vì tự ghép URI; tuy nhiên server phải sinh link theo **filter/sort/tenant** và chính sách bảo mật, không chèn token bí mật vào query.

Nếu API đã công bố `nextCursor`, việc cung cấp thêm `Link` có thể hữu ích nhưng không bắt buộc. Client nên ưu tiên một quy tắc duyệt được công bố, không trộn offset và cursor tùy tiện.

### 12.2. Đừng suy ra “còn trang sau” chỉ từ totalCount cũ

Một UI đã tải `totalCount=100` nhưng dữ liệu có thể bị xóa sau đó. Để lấy trang kế, nên dùng **next token/link** server đã cấp, hoặc metadata trang hiện tại theo contract, thay vì luôn tính `page+1` từ tổng số đã cache trước đó.

## 13. HTTP semantics: status nào cho trang cuối và danh sách rỗng?

| Tình huống | Status nên cân nhắc | Ghi chú |
| --- | --- | --- |
| Trang có item | **200 OK** | Trả JSON collection và metadata |
| Trang cuối có ít item | **200 OK** | `hasNext=false`, không phải lỗi |
| Trang cuối có đúng limit item | **200 OK** | Vẫn có thể `hasNext=false` |
| Trang đầu không có item | **200 OK** | `items: []`, metadata nhất quán |
| Offset/page hợp lệ nhưng vượt cuối | **200 OK** theo hợp đồng mẫu | `items: []`; không tự báo 404 |
| Tài nguyên cha không tồn tại | **404 Not Found** khi phù hợp | Khác với collection có 0 phần tử |
| Tham số `limit` sai kiểu hoặc âm | **400 Bad Request** hoặc 422 | Sửa query |
| `limit` vượt max | **400/422** nếu chọn reject | Hoặc clamp có giải thích |
| Cursor sai hoặc không phù hợp | **400/422** theo contract | Không coi như trang cuối |
| Cursor đã hết hạn | **400/410** theo contract cụ thể | Cần bắt đầu phiên duyệt mới |
| Không có credential | **401 Unauthorized** | Xử lý xác thực |
| Không đủ quyền | **403 Forbidden**, đôi khi 404 để che giấu | Không rò rỉ bản ghi/count |
| Quá hạn mức | **429 Too Many Requests** | Chờ theo policy/`Retry-After` |
| Dịch vụ không sẵn sàng | **503 Service Unavailable** | Retry có giới hạn khi an toàn |

Một vài điểm cần nhớ:

- **204 No Content** không có body; dùng cho list rỗng là lựa chọn có thể hợp lệ nhưng bất tiện nếu API cần JSON metadata.
- **206 Partial Content** là status dành cho HTTP Range khi trả một phần representation, **không mặc định** là “trang 2 của JSON list”.
- **304 Not Modified** có thể xuất hiện khi GET collection được cache và client xác thực bằng `If-None-Match`; 304 **không có body** và client phải dùng biểu diễn đã lưu. Đây là cache validation, **không phải dấu hiệu trang cuối**.
- Một trang rỗng không nên được mô tả như lỗi server 500. Tập kết quả 0 item là một trạng thái nghiệp vụ hợp lệ nếu query được xử lý thành công.

## 14. Validation và error contract cho tham số phân trang

Một query như:

~~~text
GET /v1/orders?limit=-5&offset=abc
~~~

có **hai lỗi đầu vào**: page size âm và offset không phải số nguyên. Server nên trả lỗi có thể lập trình được, ví dụ theo RFC 9457:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-pagination",
  "title": "Tham số phân trang không hợp lệ",
  "status": 400,
  "code": "INVALID_PAGINATION",
  "invalidParams": [
    { "name": "limit", "reason": "Phải là số nguyên trong khoảng 1..100." },
    { "name": "offset", "reason": "Phải là số nguyên không âm." }
  ]
}
~~~

Các field `code` và `invalidParams` là **phần mở rộng do API minh họa định nghĩa**, không phải member bắt buộc của mọi Problem Details.

### 14.1. Kiểm tra đầu vào trước khi query database

Server nên:

1. Parse query đúng quy ước, không lấy first/last khi scalar bị lặp mơ hồ.
2. Kiểm tra `limit`/`offset`/`page` là số nguyên hợp lệ trong khoảng chấp nhận.
3. Kiểm tra overflow khi tính `(page-1)*pageSize`.
4. Chỉ cho một chiến lược phân trang trong một request nếu hợp đồng không hỗ trợ trộn.
5. Xác minh cursor thuộc đúng bộ lọc/sort/tenant và còn hiệu lực.
6. Kiểm tra quyền, giới hạn filter và giới hạn tải.
7. Sau đó mới thực hiện truy vấn và dựng metadata.

### 14.2. Không biến input sai thành empty result

Ví dụ `limit=abc` hoặc cursor bị tamper **không phải “không có kết quả”**. Nếu server trả 200 `items: []`, client có thể hiểu sai rằng đồng bộ đã hoàn tất và bỏ qua lỗi. Cần trả status/error code để client biết phải sửa request hoặc khởi động lại pagination session.

### 14.3. Hành vi thay đổi limit là một phần của hợp đồng

Nếu trước đây `maxLimit=500` nhưng sau đó giảm thành 100, những client gửi 500 có thể bắt đầu nhận 422 (chính sách reject) hoặc chỉ nhận 100 item (chính sách clamp). Đây là **thay đổi có thể phá vỡ client**, đặc biệt nếu client tăng offset theo giá trị đã yêu cầu. Cần thử nghiệm client cũ, thông báo chính sách và có giai đoạn chuyển tiếp phù hợp.

## 15. OpenAPI 3.1: hợp đồng mẫu cho trang có và không có kết quả

Ví dụ rút gọn cho endpoint dùng **offset pagination**:

~~~yaml
openapi: 3.1.0
info:
  title: Order Collection API
  version: 1.0.0
paths:
  /v1/orders:
    get:
      summary: Liệt kê đơn theo offset
      description: >
        limit mặc định 20, tối đa 100; nếu limit vượt 100 trả lỗi.
        Offset bắt đầu từ 0. Tập hợp rỗng và trang vượt cuối trả
        200 với items: []. hasNext chỉ phản ánh trạng thái truy vấn
        tại thời điểm được xử lý, không bảo đảm snapshot.
      parameters:
        - name: limit
          in: query
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
        - name: offset
          in: query
          required: false
          schema:
            type: integer
            minimum: 0
            default: 0
        - name: status
          in: query
          required: false
          schema:
            type: string
            enum: [CONFIRMED, CANCELLED, SHIPPED]
      responses:
        "200":
          description: Trang dữ liệu, có thể không có item
          content:
            application/json:
              schema:
                type: object
                required: [items, page]
                properties:
                  items:
                    type: array
                    items:
                      type: object
                      required: [id, status]
                      properties:
                        id:
                          type: string
                        status:
                          type: string
                  page:
                    type: object
                    required: [offset, limit, returnedCount, hasNext]
                    properties:
                      offset:
                        type: integer
                        minimum: 0
                      limit:
                        type: integer
                        minimum: 1
                      returnedCount:
                        type: integer
                        minimum: 0
                      hasNext:
                        type: boolean
        "400":
          description: Tham số không hợp lệ
        "422":
          description: Giá trị vượt ràng buộc của API
        "429":
          description: Vượt hạn mức
~~~

Đây là **ví dụ OpenAPI chưa hoàn chỉnh**: cần bổ sung security scheme, response lỗi Problem Details, mã nghiệp vụ, pagination filters và ví dụ endpoint thực tế. OpenAPI nêu kiểu/giới hạn, nhưng **server phải thực thi validation**; không thể chỉ viết `maximum: 100` rồi mặc định framework chặn.

### 15.1. Một phiên bản khác dùng cursor

Nếu chọn cursor pagination, có thể mô tả request như:

~~~yaml
parameters:
  - name: limit
    in: query
    required: false
    schema:
      type: integer
      minimum: 1
      maximum: 100
      default: 20
  - name: cursor
    in: query
    required: false
    schema:
      type: string
    description: Opaque cursor do API phát hành; không tự giải mã.
~~~

Schema response có thể dùng:

~~~yaml
type: object
required: [items, page]
properties:
  items:
    type: array
    items:
      type: object
  page:
    type: object
    required: [limit, returnedCount, hasNext, nextCursor]
    properties:
      limit:
        type: integer
      returnedCount:
        type: integer
      hasNext:
        type: boolean
      nextCursor:
        type: [string, "null"]
~~~

Nếu công bố `hasNext=true` mà `nextCursor=null`, API cần giải thích vì sao và client xử lý thế nào. Còn theo hợp đồng minh họa ở bài này, hai trường **phải nhất quán**.

## 16. Thuật toán client duyệt hết các trang

Một client tải trang thường cần biết ba điều: **trang có data không**, **còn trang nữa không**, và **request có lỗi không**.

### 16.1. Với cursor: tin nextCursor hơn đoán từ số item

~~~text
cursor = NONE
seenIds = emptySet()
requestCount = 0

while true:
    response = GET /v1/orders?limit=50&cursor=<cursor-if-any>
    requestCount += 1

    if response is 401 or 403:
        stopAndHandleAuthenticationOrPermission()
    if response is 429 or 503:
        applyBoundedRetryPolicy()
    if response is other non-success:
        stopAndReportError()

    assert response has valid items array and page metadata
    for item in response.items:
        if item.id not in seenIds:
            processItem(item)
            seenIds.add(item.id)

    if response.page.hasNext == false:
        break

    if response.page.nextCursor is null or invalid:
        stopAndReportContractViolation()

    cursor = response.page.nextCursor
    if requestCount >= MAX_PAGES:
        stopAndInvestigateUnexpectedPaginationLoop()
~~~

Ví dụ là **pseudocode**; cú pháp `<cursor-if-any>` là ký hiệu chú thích, không phải URI thật. Trong code production, dùng URL builder để encode cursor, giới hạn deadline và có cơ chế xử lý checkpoint an toàn. Bộ `seenIds` chỉ là phương án minh họa chống xử lý trùng; trên tập rất lớn, có thể cần lưu trạng thái theo batch/DB hoặc xử lý idempotent thay vì giữ mọi ID trong RAM.

**Quan trọng:** nếu trang trả `items=[]` nhưng `hasNext=true` theo một hợp đồng đặc biệt, client cần xử lý theo quy tắc đó hoặc báo bất thường. Không tự vòng lặp vô hạn vì cursor không đổi.

### 16.2. Với offset: dùng effective limit và hasNext

~~~text
offset = 0
requestedLimit = 50

while true:
    page = GET /v1/orders?limit=requestedLimit&offset=offset

    if error(page):
        handleErrorAndStopOrRecover()

    process(page.items)

    if page.page.hasNext == false:
        break

    effectiveLimit = page.page.limit
    assert effectiveLimit >= 1

    offset = offset + effectiveLimit
~~~

Nếu API **clamp limit** mà client vẫn cộng `requestedLimit=500` trong khi server chỉ trả 100, client có thể bỏ qua 400 item ở giữa. Hãy dùng **effective limit** hoặc, tốt hơn, `nextOffset`/link do server cấp nếu hợp đồng hỗ trợ.

Offset tăng theo effective limit giả định server cung cấp các trang có chiều rộng logic bằng effective limit, **không phải** theo số item mà client tự lọc tại frontend. Nếu client nhận 100 item và chỉ hiển thị 20 do tự lọc, nó vẫn cần dịch offset theo trang server để không đọc trùng.

### 16.3. Không biến trang rỗng thành lỗi retry

Nếu GET trả **200 + `items=[]` + `hasNext=false`**, đây là hoàn thành bình thường, không phải lý do gọi lại liên tục.

Nếu GET trả **400/422** do cursor sai, client cần sửa hoặc khởi động phiên duyệt mới; không retry cùng cursor mãi.

Nếu GET trả **429**, giảm tốc và dùng `Retry-After` khi có; **503** có thể cần retry có giới hạn, phù hợp với chính sách API. Các lỗi không được âm thầm chuyển thành “hết trang”.

## 17. Hiệu năng của giới hạn trang và phép đếm

Một `limit` nhỏ thường giảm kích thước response nhưng tăng số request để đọc hết collection. Một `limit` quá lớn giảm số request nhưng có thể làm tăng độ trễ mỗi lần, bộ nhớ và nguy cơ timeout.

Cần cân bằng:

| Yếu tố | Limit quá nhỏ | Limit quá lớn |
| --- | --- | --- |
| Số request | Nhiều | Ít hơn |
| Kích thước mỗi body | Nhỏ | Lớn |
| Độ trễ trả trang đầu | Có thể thấp | Có thể cao |
| Rủi ro timeout/gián đoạn | Nhỏ cho mỗi trang | Lớn cho từng request |
| Bộ nhớ client/server | Thường thấp | Có thể cao |
| Chi phí kết nối và authentication | Tăng khi nhiều request | Giảm số request nhưng tăng lượng dữ liệu từng lần |
| Khả năng điều tiết lưu lượng | Dễ chia nhỏ | Có thể tạo đỉnh tải |

Không chọn `maxLimit` chỉ từ số item; item có thể có quan hệ nặng, chứa dữ liệu lồng và thay đổi kích thước theo filter. Có thể cần **projection/field selection**, batch export hoặc giới hạn đặc thù cho từng endpoint.

### 17.1. Offset lớn có thể tốn kém

Truy vấn `OFFSET 100000 LIMIT 20` có thể buộc database duyệt/bỏ qua nhiều hàng trước khi trả 20 hàng, tùy DBMS, index và query plan. Cursor/keyset thường hiệu quả hơn cho feed rất lớn khi điều kiện sắp xếp phù hợp.

Nhưng cursor không phải luôn tốt hơn: giao diện muốn nhảy tới trang số 83 và cần tổng số trang có thể thuận tiện với offset/page-number, nếu dữ liệu và tải cho phép.

### 17.2. Limit + 1 cũng phải có giới hạn

Nếu cần xác định `hasNext`, chỉ lấy thêm **một bản ghi** so với effective limit. Không nên lấy toàn bộ 1 triệu đơn vào memory rồi cắt thành 20 phần tử. Hãy đẩy việc lọc, sắp xếp, phân quyền và giới hạn vào tầng dữ liệu phù hợp.

### 17.3. Không tính totalCount bằng cách tải hết danh sách nếu không cần

Client chỉ cần nút “Xem thêm” thì có thể dùng `hasNext`/cursor. Việc tải toàn bộ trang để tự đếm ở frontend làm tốn băng thông và tăng rủi ro lỗi, đặc biệt với data thay đổi liên tục.

## 18. Bảo mật: kết quả rỗng và metadata cũng có thể rò rỉ thông tin

Một response không có item **vẫn có thể tiết lộ thông tin**:

- `totalCount` của bản ghi thuộc tenant khác.
- `hasNext` phản ánh sự tồn tại của bản ghi caller không có quyền.
- `nextCursor` chứa ID nội bộ, timestamp hoặc định danh tenant chưa được bảo vệ.
- Query phân trang trong URL chứa token hoặc thông tin cá nhân và bị ghi log.
- Cache dùng chung trả trang dữ liệu theo quyền của người dùng khác.

Các biện pháp:

1. **Phân quyền trước hoặc trong truy vấn dữ liệu**, không chỉ lọc item sau khi đếm.
2. `totalCount`, `hasNext` và `nextCursor` phải xét đúng **phạm vi quyền của caller**.
3. Cursor nên opaque, có kiểm tra tính toàn vẹn/chữ ký hoặc tham chiếu server-side được xác thực, kèm thời hạn và ràng buộc cần thiết.
4. Không coi cursor là credential; vẫn kiểm tra authentication/authorization với mỗi request.
5. Giới hạn `limit`, `offset`, số filter và độ dài URI để tránh lạm dụng tài nguyên.
6. Với dữ liệu cá nhân, dùng `Cache-Control: private`/`no-store` theo chính sách; không để shared cache dùng nhầm response giữa các danh tính.
7. Không tự trả metadata tổng toàn bộ dữ liệu mà người dùng không có quyền xem.
8. Dùng parameterized queries và schema validation để không biến sort/filter/offset thành nguy cơ injection.
9. Theo dõi các mẫu truy vấn tuần tự quá nhanh và áp dụng rate limit khi cần.

**Empty list không đồng nghĩa tài nguyên không tồn tại và cũng không đồng nghĩa người gọi có quyền thấy toàn bộ collection.** Server cần tách quyền truy cập collection và tập item mà người gọi được phép nhận.

## 19. Tình huống tích hợp: đồng bộ đơn hàng từ hệ thống B

Giả sử A đồng bộ đơn hàng đã xác nhận từ B bằng cursor. B đặt giới hạn:

~~~text
defaultLimit = 20
maxLimit     = 100
requestedLimit = 10
~~~

Ở thời điểm bắt đầu duyệt, có **23 đơn** phù hợp bộ lọc và phạm vi quyền. Để dễ mô tả, giả sử dữ liệu **không thay đổi** trong suốt ba request.

### 19.1. Trang đầu

~~~http
GET /v1/orders?status=CONFIRMED&limit=10 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    { "id": "ord-001" },
    { "id": "ord-002" },
    { "id": "ord-003" },
    { "id": "ord-004" },
    { "id": "ord-005" },
    { "id": "ord-006" },
    { "id": "ord-007" },
    { "id": "ord-008" },
    { "id": "ord-009" },
    { "id": "ord-010" }
  ],
  "page": {
    "limit": 10,
    "returnedCount": 10,
    "hasNext": true,
    "nextCursor": "cursor-after-010"
  }
}
~~~

`cursor-after-010` là **chuỗi minh họa**, không phải cách xây cursor được khuyến nghị. Trong API thật, cursor phải được tạo và xác minh ở server, client chỉ chuyển lại nguyên giá trị.

### 19.2. Trang giữa

~~~http
GET /v1/orders?status=CONFIRMED&limit=10&cursor=cursor-after-010 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    { "id": "ord-011" },
    { "id": "ord-012" },
    { "id": "ord-013" },
    { "id": "ord-014" },
    { "id": "ord-015" },
    { "id": "ord-016" },
    { "id": "ord-017" },
    { "id": "ord-018" },
    { "id": "ord-019" },
    { "id": "ord-020" }
  ],
  "page": {
    "limit": 10,
    "returnedCount": 10,
    "hasNext": true,
    "nextCursor": "cursor-after-020"
  }
}
~~~

### 19.3. Trang cuối chỉ có 3 phần tử

~~~http
GET /v1/orders?status=CONFIRMED&limit=10&cursor=cursor-after-020 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    { "id": "ord-021" },
    { "id": "ord-022" },
    { "id": "ord-023" }
  ],
  "page": {
    "limit": 10,
    "returnedCount": 3,
    "hasNext": false,
    "nextCursor": null
  }
}
~~~

A dừng vì **server đã xác nhận không còn trang kế tiếp**, không phải vì gặp lỗi hoặc thiếu dữ liệu.

### 19.4. Nếu query không có kết quả

Nếu A chỉ yêu cầu các đơn có `status=CANCELLED` và không có đơn nào trong phạm vi:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [],
  "page": {
    "limit": 10,
    "returnedCount": 0,
    "hasNext": false,
    "nextCursor": null
  }
}
~~~

A hoàn tất bình thường, có thể ghi “0 đơn được đồng bộ” thay vì báo “API bị lỗi”.

### 19.5. Nếu dữ liệu thay đổi trong khi duyệt

Trường hợp có đơn mới hoặc đơn bị xóa/chuyển trạng thái giữa các trang, A cần tuân theo **cam kết consistency của B**. Nếu yêu cầu đồng bộ đầy đủ và chính xác, hai hệ thống phải chọn snapshot, watermark/change feed hoặc đối soát theo ID. `hasNext=false` chỉ nói không còn trang sau theo **trạng thái truy vấn đã đánh giá**, không thể thay thế cơ chế nhận mọi thay đổi trong tương lai.

## 20. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “limit là số item server bắt buộc phải trả.” | Limit là kích thước tối đa/mục tiêu theo hợp đồng; trang cuối có thể ít hơn |
| “Mỗi trang có đúng limit item thì chắc chắn còn trang sau.” | Trang cuối có thể đầy; cần `hasNext`/next link hoặc lookahead |
| “Danh sách rỗng là 404.” | Collection hợp lệ có thể có 0 item; thường trả 200 + `[]` |
| “Trang vượt cuối là lỗi server.” | Offset/page hợp lệ vượt cuối thường trả 200 + empty items |
| “204 tốt hơn 200 vì ít byte.” | 204 không có body, mất metadata và tạo nhánh xử lý riêng |
| “206 là status chuẩn cho mọi trang thứ hai.” | 206 gắn với HTTP Range, không mặc định cho JSON pagination |
| “totalCount bắt buộc luôn có.” | Có thể tốn kém hoặc không cần; cursor thường chỉ cần next token |
| “totalCount=0 nghĩa là chưa tính count.” | 0 là giá trị thực; unknown nên có biểu diễn riêng |
| “Không cần sort nếu database trả theo ID.” | Không ORDER BY thì thứ tự không được hợp đồng đảm bảo |
| “createdAt là đủ để sắp xếp duy nhất.” | Có thể trùng timestamp; cần tie-breaker ổn định |
| “Cursor tự giải quyết mọi dữ liệu thay đổi.” | Cần xem sort key, snapshot và consistency |
| “Cursor là một offset được mã hóa Base64.” | Có thể chứa nhiều trạng thái và ràng buộc; client phải coi opaque |
| “Đổi maxLimit không ảnh hưởng client.” | Có thể làm client lỗi hoặc bỏ sót item nếu offset cộng sai |
| “Nếu page size là 100, next offset luôn bằng returnedCount.” | Phải theo effective limit/next link và chính sách trả trang |
| “hasNext chỉ cần so items.length với limit.” | Trang đầy vẫn có thể là trang cuối; nên dùng lookahead hoặc cơ chế khác |
| “GET 200 không có item nghĩa là hệ thống không có đơn nào.” | Có thể do filter, quyền hoặc trang vượt cuối |
| “Mọi người dùng xem cùng một totalCount.” | Count cần theo phạm vi phân quyền và bộ lọc |
| “Vượt max thì server tự clamp là chuyện nội bộ.” | Là hành vi hợp đồng cần mô tả và phản ánh effective limit |
| “Cứ gặp empty page thì retry đến khi có item.” | Empty result bình thường không phải lỗi hạ tầng |

## 21. Ma trận kiểm thử chấp nhận

| Kiểm thử | Kết quả mong đợi của hợp đồng mẫu |
| --- | --- |
| Không có `limit` | Áp dụng mặc định 20 |
| `limit=1` | Hợp lệ, tối đa 1 item |
| `limit=100` | Hợp lệ, tối đa 100 item |
| `limit=101` | Trả lỗi theo chính sách reject, không clamp ngầm |
| `limit=0` / `limit=-1` | Trả lỗi validation |
| `limit=abc` / `limit=` | Trả lỗi parse/validation |
| `limit=10&limit=20` | Từ chối scalar lặp |
| `offset=-1` | Lỗi vì offset phải không âm |
| `offset=0, limit=10` với 23 item | Trả 10, `hasNext=true` |
| `offset=10, limit=10` với 23 item | Trả 10, `hasNext=true` |
| `offset=20, limit=10` với 23 item | Trả 3, `hasNext=false` |
| `offset=30, limit=10` với 23 item | Trả 200, `items=[]`, `hasNext=false` |
| Tổng 20 item, trang thứ hai 10 item | `hasNext=false` dù trang đầy |
| Tổng 0 item | 200, `items=[]`, `returnedCount=0` |
| Filter không khớp item nào | 200, `items=[]`, không phải 404 |
| Parent ID không tồn tại | 404 theo chính sách tài nguyên cha |
| Cursor sai chữ ký/khác bộ lọc | Lỗi riêng, không trả empty result |
| Cursor hết hạn | Lỗi có thể lập trình, yêu cầu khởi động lại phiên |
| Page size yêu cầu khác effective limit | Metadata phản ánh giới hạn thực áp dụng |
| 2 item trùng createdAt | Tie-breaker đảm bảo thứ tự xác định |
| Bản ghi được thêm giữa hai trang offset | Kiểm thử hành vi consistency, phát hiện khả năng lặp/bỏ sót |
| Count không được tính | Không trả `totalCount=0` giả |
| Người dùng thiếu quyền | Không lộ item, count hoặc cursor ngoài quyền |
| Request quá nhanh | 429 theo rate limit, client tuân thủ retry |
| Response lỗi 503 | Client xử lý lỗi có giới hạn, không coi là hết trang |

## 22. Câu hỏi tự kiểm tra

**Câu 1.** Collection có 23 item, `limit=10`, `offset=20`. Server trả bao nhiêu item và `hasNext` là gì?

**Trả lời:** Trả 3 item; `hasNext=false` nếu dữ liệu ổn định và không còn item phù hợp.

**Câu 2.** Collection có chính xác 20 item và `limit=10`. Trang thứ hai có đủ 10 item. Có chắc còn trang ba không?

**Trả lời:** Không. Đây có thể là trang cuối đầy. Server nên xác định bằng lookahead `limit+1`, count phù hợp hoặc cơ chế khác và trả `hasNext=false`.

**Câu 3.** Client yêu cầu `limit=500`, server chỉ hỗ trợ tối đa 100. Hai chính sách chính là gì?

**Trả lời:** Từ chối với lỗi validation rõ ràng hoặc clamp xuống 100 rồi công bố **effective limit**. Hợp đồng phải chọn một chính sách, không được thay đổi âm thầm.

**Câu 4.** `GET /orders?status=CANCELLED` không có item. Nên trả 404 hay 200?

**Trả lời:** Với collection hợp lệ, thường trả **200 OK** kèm `items: []` và metadata. 404 thường dành cho tài nguyên không tồn tại hoặc bị che giấu, không phải bộ lọc trả 0 kết quả.

**Câu 5.** Cursor response cuối có `items.length=10` và `nextCursor=null`. Client có nên gọi tiếp vì trang đầy không?

**Trả lời:** Không. Theo hợp đồng có `nextCursor=null`/ `hasNext=false`, đó là trang cuối, dù đủ 10 item.

**Câu 6.** Tại sao chỉ `ORDER BY created_at DESC` có thể chưa đủ cho phân trang ổn định?

**Trả lời:** Các item có thể trùng timestamp. Cần tie-breaker duy nhất như `id DESC`, và giữ cùng thứ tự trên tất cả trang.

**Câu 7.** Client nhận 200 `items: []` nhưng thực tế đang dùng cursor đã hết hạn. Server có nên xem đây là kết quả hợp lệ?

**Trả lời:** Không. Cursor không hợp lệ/hết hạn là **lỗi request hoặc trạng thái phiên duyệt**, cần mã lỗi rõ thay vì ngụy trang thành trang cuối.

**Câu 8.** API trả `totalCount=0` khi chưa thực hiện phép đếm. Vì sao nguy hiểm?

**Trả lời:** Client sẽ hiểu không có item nào, dừng duyệt hoặc báo cáo sai. Unknown phải được biểu diễn khác số 0 thực.

**Câu 9.** Tại sao offset pagination có thể thấy item lặp dù client cộng đúng `offset += limit`?

**Trả lời:** Dữ liệu có thể được thêm/xóa/sắp xếp lại giữa các request. Offset là vị trí trong một tập biến động; cần xét cursor/snapshot khi muốn giảm rủi ro.

**Câu 10.** Một response có 0 item nhưng `hasNext=true`. Client nên làm gì?

**Trả lời:** Kiểm tra hợp đồng. Với thiết kế minh họa ở bài này, đó là **bất thường** cần xử lý có giới hạn, không tiếp tục gọi vô hạn. Với hệ thống có ngữ nghĩa đặc biệt, phải tuân theo tài liệu cụ thể và phát hiện loop.

## 23. Checklist thiết kế collection, trang cuối và kết quả rỗng

- [ ] **Default limit, maximum limit và phạm vi giá trị** được công bố.
- [ ] Hợp đồng nêu rõ **reject** hay **clamp** khi client vượt max.
- [ ] Khi clamp, response thể hiện **effective limit** hoặc cung cấp next link do server tạo.
- [ ] `limit=0`, số âm, số thực, chuỗi rỗng, scalar lặp và overflow được xử lý nhất quán.
- [ ] Đã chọn **offset/page-number** hoặc **cursor**, không trộn mơ hồ.
- [ ] `page` bắt đầu từ 0 hay 1, `offset` bắt đầu từ 0, được mô tả rõ.
- [ ] Trang cuối có **ít hơn limit** và trang cuối **đúng bằng limit** đều có tín hiệu kết thúc đúng.
- [ ] `hasNext` được tính từ kết quả có filter và quyền đúng, không dựa vào item không được phép xem.
- [ ] Nếu có `nextCursor`, `nextOffset` hoặc Link, chúng **nhất quán** với `hasNext`.
- [ ] Collection rỗng và trang vượt cuối trả **200 + `items: []`** theo hợp đồng, không ngầm xem là lỗi.
- [ ] Parent không tồn tại được phân biệt với parent có collection rỗng.
- [ ] Cursor không hợp lệ/hết hạn có **mã lỗi riêng**, không bị biến thành empty result.
- [ ] `totalCount` là exact, estimated hay omitted được công bố rõ; giá trị 0 không bị dùng thay unknown.
- [ ] `totalPages` với `totalCount=0` có quy ước nhất quán.
- [ ] Sorting có **tie-breaker ổn định** và giữ nguyên filter/sort trong một phiên duyệt.
- [ ] Đã công bố mức **consistency** khi dữ liệu được thêm, xóa hoặc cập nhật giữa các trang.
- [ ] Nếu cần đồng bộ đủ lịch sử, có snapshot/watermark/change feed hoặc cơ chế đối soát.
- [ ] Page size, filter, tenant và quyền được ràng buộc phù hợp khi dùng cursor.
- [ ] Query và phép count có index/giới hạn tải phù hợp; không load toàn bộ rồi cắt bằng RAM.
- [ ] Cache, dữ liệu cá nhân và `totalCount` không rò rỉ dữ liệu ngoài quyền.
- [ ] OpenAPI, ví dụ response và kiểm thử hợp đồng mô tả đầy đủ **200 trang rỗng, 200 trang cuối, lỗi cursor và limit**.
- [ ] Client không suy đoán còn trang chỉ từ `items.length == limit`; không retry empty page như lỗi.
- [ ] Thay đổi default/max limit, cách đánh số trang hoặc metadata được đánh giá như **thay đổi tương thích API**.

## 24. Ghi nhớ

**Một trang là một phần của collection, không phải một lời hứa có đủ số phần tử theo `limit`.** API phải cho biết **giới hạn kích thước thực tế**, **cách nhận diện trang cuối** và **cách biểu diễn kết quả rỗng** để client không tự đoán.

Với endpoint collection thông thường, **200 OK + `items: []`** là cách rõ ràng để biểu diễn query thành công nhưng không có phần tử. **Trang cuối có thể đầy đúng page size**; do đó tín hiệu `hasNext=false`, `nextCursor=null` hoặc thiếu next link theo hợp đồng đáng tin hơn việc đếm item trên một trang. **404** là vấn đề nhận diện/quyền của tài nguyên, **204** không có body, và **206** không mặc định dùng cho JSON pagination.

Khi thiết kế API tích hợp, cần công bố và kiểm thử thêm **sorting, filter, count, consistency, phân quyền, hiệu năng, cache, retry và khả năng tương thích**. Có như vậy, hệ thống khác mới biết chính xác khi nào tiếp tục lấy dữ liệu, khi nào dừng bình thường và khi nào phải sửa request hay đối soát.

**Tài liệu tham khảo định hướng:** RFC 9110 (*HTTP Semantics*, GET và status codes); RFC 9111 (*HTTP Caching*); RFC 8288 (*Web Linking*, quan hệ `next`); RFC 9457 (*Problem Details for HTTP APIs*); OpenAPI Specification 3.1 (Parameters, schemas và responses). Các URI, giới hạn, ID và chính sách trong bài là ví dụ học tập; cần xác nhận với hợp đồng và dữ liệu thực tế trước khi triển khai.
