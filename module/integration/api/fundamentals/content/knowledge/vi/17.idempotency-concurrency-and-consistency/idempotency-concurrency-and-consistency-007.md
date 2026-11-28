# Nhận diện lost update khi nhiều client cùng sửa một tài nguyên

## 1. Một lần cập nhật thành công có thể âm thầm xóa thay đổi của người khác

Hai nhân viên cùng mở trang chỉnh sửa kiện giao hàng `SHP-9027`. Nhân viên A sửa địa chỉ nhận, còn nhân viên B sửa số điện thoại. Cả hai đều nhận thông báo “Lưu thành công”. Nhưng khi tải lại, số điện thoại do B nhập đã trở về giá trị cũ. Không có lỗi mạng, không có request nào sai JSON và cũng không có một lệnh DELETE nào.

Đó là một biểu hiện của **lost update** (*mất cập nhật*): hai hoặc nhiều tác nhân dựa vào trạng thái cũ rồi ghi đè khiến **một thay đổi đã được chấp nhận biến mất**. Tình huống có thể xảy ra với ứng dụng web, mobile, worker đồng bộ, hệ thống B2B hoặc hai instance backend cập nhật cùng tài nguyên.

Trong chương **Tính lũy đẳng, đồng thời và tính nhất quán**, bài học tập trung vào việc **nhận diện dấu hiệu lost update**, hiểu nguyên nhân và xác định cách API phải bảo vệ tài nguyên trong những lần ghi đồng thời. Mục tiêu của mô-đun `INTEGRATION_API_FUNDAMENTALS` là thiết kế API như một **hợp đồng giao tiếp giữa các hệ thống**; vì thế client cần biết lúc nào được ghi, lúc nào phải đọc lại và server sẽ từ chối một thay đổi dựa trên phiên bản cũ như thế nào.

> **Nguyên tắc:** “Hai request đều trả 2xx” không chứng minh rằng cả hai ý định sửa đổi đều đã được giữ lại. Muốn ngăn lost update, cần **kiểm tra phiên bản hoặc điều kiện tại thời điểm ghi**, chứ không chỉ đọc trạng thái trước khi cập nhật.

### 1.1. Phân biệt các khái niệm ngay từ đầu

| Khái niệm | Diễn giải | Ví dụ |
| --- | --- | --- |
| **Concurrent update** | Nhiều yêu cầu sửa cùng tài nguyên trong khoảng thời gian chồng lấn | A và B cùng mở một shipment |
| **Stale read** | Client có một biểu diễn đã cũ | B đã lưu nhưng A vẫn giữ bản đọc trước đó |
| **Lost update** | Một thay đổi đã ghi bị lần ghi khác vô tình ghi đè | A lưu lại số điện thoại cũ, xóa sửa đổi của B |
| **Write conflict** | Hai thao tác ghi có yêu cầu không tương thích | Cùng sửa trạng thái sang hai giá trị khác nhau |
| **Optimistic concurrency control** | Cho phép đọc/sửa tự do, so phiên bản khi ghi | `If-Match` với strong `ETag` |
| **Pessimistic locking** | Giữ khóa để hạn chế sửa đồng thời trong một phạm vi | Lock hàng DB trong transaction ngắn |
| **Idempotency** | Gửi lại **cùng ý định** không tạo hiệu ứng nghiệp vụ lặp ngoài cam kết | Retry POST với cùng idempotency key |

**Lost update khác với xử lý trùng:** một hệ thống có thể chống tạo hai shipment khi retry nhưng vẫn làm mất thay đổi khi hai người cùng `PUT` vào một shipment. Và ngược lại, API có thể chống lost update bằng `If-Match` nhưng vẫn tạo trùng `POST` nếu không có cơ chế cho thao tác tạo.

## 2. Kịch bản xuyên suốt: hai client cùng chỉnh sửa một shipment

### 2.1. Trạng thái ban đầu

Giả sử API `GET /v1/shipments/SHP-9027` trả biểu diễn có thể sửa:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "shipment-9027-v7"
Cache-Control: private

{
  "id": "SHP-9027",
  "recipient": {
    "name": "Nguyễn An",
    "phone": "+84901111111"
  },
  "deliveryAddress": {
    "line1": "12 Nguyễn Trãi",
    "city": "Hồ Chí Minh"
  },
  "deliveryNote": "Gọi trước khi giao"
}
```

`ETag` ở ví dụ là mã phiên bản opaque của **biểu diễn** tài nguyên. Các chuỗi, ID và endpoint trong bài chỉ dùng minh họa; không phải API vận chuyển thật.

Hai client đều đọc biểu diễn trên ở phiên bản `v7`:

- **Client A:** sửa `deliveryAddress.line1` thành “18 Nguyễn Trãi”; giữ nguyên số điện thoại vì A không hề chỉnh nó.
- **Client B:** sửa `recipient.phone` thành `+84902222222`; giữ nguyên địa chỉ vì B không hề chỉnh nó.

Nếu cả hai gửi **toàn bộ biểu diễn** qua `PUT` mà không có điều kiện phiên bản, server sẽ chỉ biết nội dung yêu cầu mới nhất chứ không biết client nào đang dùng bản đã cũ.

### 2.2. Dòng thời gian lost update

```mermaid
sequenceDiagram
    autonumber
    participant A as Client A
    participant S as Shipment API
    participant D as Database
    participant B as Client B
    A->>S: GET /shipments/SHP-9027
    S-->>A: v7, phone=111111, address=12
    B->>S: GET /shipments/SHP-9027
    S-->>B: v7, phone=111111, address=12
    B->>S: PUT toàn bộ: phone=222222, address=12
    S->>D: Ghi trạng thái từ B, không xét v7
    D-->>S: Thành công, v8
    S-->>B: 200 OK
    A->>S: PUT toàn bộ: phone=111111, address=18
    S->>D: Ghi trạng thái từ A, không xét v7
    D-->>S: Thành công, v9
    S-->>A: 200 OK
    Note over A,B: A vô tình ghi đè phone mới của B
```

Trạng thái cuối là:

```json
{
  "recipient": {"phone": "+84901111111"},
  "deliveryAddress": {"line1": "18 Nguyễn Trãi"}
}
```

Địa chỉ của A đã được giữ, nhưng số điện thoại B vừa sửa **biến mất**. Server có thể trả thành công cho cả hai vì mỗi lệnh `PUT` đều hợp lệ về cú pháp và đã ghi vào DB. **Không có cơ chế phát hiện rằng request A được xây từ `v7` sau khi trạng thái đã chuyển thành `v8`.**

### 2.3. Nếu A ghi trước B thì sao?

Khi thứ tự đảo lại, B có thể vô tình đưa **địa chỉ cũ** trở lại. Lost update không phụ thuộc người nào “đúng”; nó xuất hiện khi bản ghi dựa trên **snapshot lỗi thời** được chấp nhận như nguồn trạng thái mới mà không kiểm tra xung đột.

Một hệ thống chỉ thử nghiệm tuần tự A xong rồi B đọc lại có thể **không tái hiện được lỗi**. Cần kiểm thử trường hợp **cả hai đọc cùng phiên bản trước khi một trong hai ghi**.

## 3. Nhận diện lost update qua dấu hiệu và nguyên nhân

### 3.1. Những dấu hiệu thực tế

- Người dùng thấy “Lưu thành công” nhưng thay đổi biến mất sau khi tải lại.
- Hai request ghi trong log cùng bắt đầu từ một phiên bản nhưng đều được chấp nhận.
- Trường không được chỉnh ở client A vẫn bị thay về giá trị cũ do request gửi toàn bộ object.
- Một worker đồng bộ trạng thái cũ lên server sau khi người dùng đã chỉnh dữ liệu mới.
- Đếm số lượng `200`/`204` cập nhật cao, nhưng audit/history cho thấy giá trị có lúc “quay ngược”.
- Tài nguyên thường bị sửa qua nhiều kênh: admin UI, mobile offline, batch import, webhook và API đối tác.

**Lưu ý:** giá trị bị thay đổi trở lại không tự chứng minh lost update; có thể do nghiệp vụ cố ý rollback hoặc một lệnh sửa hợp lệ khác. Để kết luận, cần đối chiếu **nguồn thay đổi, phiên bản đã đọc, điều kiện ghi và thời điểm commit**.

### 3.2. Vì sao validation và authentication không ngăn được?

Client A có thể:

- Dùng token hợp lệ, có quyền `shipments:update`.
- Gửi JSON đúng schema, giá trị điện thoại và địa chỉ hợp lệ.
- Gọi đúng `PUT /v1/shipments/SHP-9027` qua HTTPS.
- Nhưng vẫn **gửi số điện thoại cũ** do form giữ một bản biểu diễn từ trước.

Validation trả lời “dữ liệu có hợp lệ không?”, authorization trả lời “A có được phép sửa đối tượng không?”, còn **concurrency control** trả lời “A đang sửa từ trạng thái nào và có còn hợp lệ để ghi hay không?”. Ba câu hỏi độc lập và đều cần thiết.

### 3.3. Lost update không đòi hỏi hai câu lệnh SQL chạy đúng cùng microsecond

Ví dụ:

```text
10:00:00 - A GET bản v7
10:00:05 - B GET bản v7
10:01:00 - B PUT, DB thành v8
10:04:00 - A PUT body cũ, DB thành v9
```

Các câu lệnh ghi cách nhau ba phút, nhưng về **mặt nghiệp vụ** chúng vẫn là cạnh tranh trên cùng một phiên bản gốc. Vì thế, xử lý “mỗi transaction ngắn và riêng” ở DB không tự loại bỏ lỗi này.

## 4. PUT, PATCH và thao tác đọc–sửa–ghi có nguy cơ khác nhau

### 4.1. PUT thay thế biểu diễn: đặc biệt dễ ghi đè trường không chủ ý

Với `PUT` thay thế biểu diễn theo hợp đồng, client thường gửi **trạng thái đích**. Nếu client gửi lại toàn bộ object dựa trên lần đọc cũ, những trường không được chỉnh vẫn có thể đè lên dữ liệu mới. API phải định nghĩa rõ trường nào có thể thay thế, trường nào chỉ đọc và việc thiếu trường có nghĩa gì.

Một body chứa cả `recipient` và `deliveryAddress` không tự nói server biết A chỉ sửa địa chỉ. **Ý định của người dùng và toàn bộ payload gửi đi có thể khác nhau.**

### 4.2. PATCH có thể giảm phạm vi ghi đè nhưng không phải thuốc chữa mọi trường hợp

Nếu API chấp nhận **JSON Merge Patch** và A chỉ gửi:

```http
PATCH /v1/shipments/SHP-9027 HTTP/1.1
Host: logistics.example.test
Content-Type: application/merge-patch+json
Authorization: Bearer <access-token>

{
  "deliveryAddress": {
    "line1": "18 Nguyễn Trãi"
  }
}
```

thì theo semantics của JSON Merge Patch, các thuộc tính không có trong patch thường **giữ nguyên** trên target. B gửi patch chỉ cập nhật `recipient.phone` có thể không làm mất thay đổi của A, **nếu server áp dụng từng patch trên trạng thái mới nhất theo cách nguyên tử và các trường thực sự độc lập**.

Tuy nhiên:

- Hai PATCH cùng sửa `recipient.phone` vẫn có thể tạo **last-write-wins** và làm mất một thay đổi.
- Một JSON Patch với `replace` cho cùng path cũng có thể ghi đè nhau nếu không có điều kiện.
- Patch gửi lệnh `increment`/thao tác nghiệp vụ đặc biệt có semantics riêng; không tự coi là lũy đẳng.
- Hai trường tưởng độc lập có thể có bất biến liên quan, ví dụ `deliveryMethod` và `pickupPointId` phải khớp nhau.
- Nếu backend đọc bản cũ, áp dụng patch trong bộ nhớ rồi ghi **toàn bộ bản ghi không điều kiện**, lost update vẫn có thể xảy ra dù body patch chỉ có một field.

**Kết luận:** thao tác patch hẹp giúp giảm nguy cơ đè trường không liên quan, nhưng **không thay thế kiểm soát phiên bản khi hợp đồng yêu cầu phát hiện chỉnh sửa dựa trên trạng thái cũ**.

### 4.3. Thao tác cộng/trừ số lượng: hai kiểu rủi ro khác nhau

Giả sử `availableUnits = 10`. Hai worker cùng đọc 10, mỗi worker tính 10 - 1 = 9 rồi ghi 9. Kết quả là 9 thay vì 8: **lost update trong chu trình read–modify–write**.

Mã giả dễ bị lỗi:

```text
current = database.readAvailableUnits(productId) // 10
database.writeAvailableUnits(productId, current - 1) // cả A và B đều ghi 9
```

Một phép UPDATE nguyên tử:

```sql
UPDATE inventory
SET available_units = available_units - 1
WHERE product_id = :product_id
  AND available_units >= 1;
```

có thể bảo vệ việc trừ một đơn vị theo các giả định transaction/DB thích hợp, bằng cách thực hiện điều kiện và phép trừ trong **một thao tác ghi**. Server phải kiểm tra số hàng cập nhật để biết có đủ tồn hay không. Nhưng nếu client **retry lệnh trừ sau timeout**, một lần retry có thể tiếp tục trừ thêm đơn vị: **atomic update khác với idempotency**.

## 5. Cơ chế phát hiện chỉnh sửa cũ qua HTTP: ETag và If-Match

Một thiết kế phổ biến là **optimistic concurrency control** qua **strong ETag** và header `If-Match`.

### 5.1. Bước 1: server trả biểu diễn kèm version validator

```http
GET /v1/shipments/SHP-9027 HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "shipment-9027-v7"

{
  "id": "SHP-9027",
  "recipient": {"name": "Nguyễn An", "phone": "+84901111111"},
  "deliveryAddress": {"line1": "12 Nguyễn Trãi", "city": "Hồ Chí Minh"}
}
```

Client lưu **cả biểu diễn đã đọc và ETag**. ETag là một **opaque validator** do server cấp cho biểu diễn được chọn; client không nên tách chuỗi `v7` để tự tăng hoặc suy ra cấu trúc database.

### 5.2. Bước 2: gửi thay đổi có điều kiện

```http
PUT /v1/shipments/SHP-9027 HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
If-Match: "shipment-9027-v7"

{
  "id": "SHP-9027",
  "recipient": {"name": "Nguyễn An", "phone": "+84902222222"},
  "deliveryAddress": {"line1": "12 Nguyễn Trãi", "city": "Hồ Chí Minh"}
}
```

`If-Match` yêu cầu server chỉ thực hiện request nếu **entity-tag được cung cấp khớp mạnh** với validator của **biểu diễn hiện tại** của tài nguyên đích, theo ngữ nghĩa điều kiện HTTP. Nếu `v7` vẫn là phiên bản hiện hành và mọi điều kiện nghiệp vụ khác đều được đáp ứng, server có thể ghi và trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "shipment-9027-v8"

{
  "id": "SHP-9027",
  "recipient": {"name": "Nguyễn An", "phone": "+84902222222"},
  "deliveryAddress": {"line1": "12 Nguyễn Trãi", "city": "Hồ Chí Minh"}
}
```

ETag mới là validator của biểu diễn mới. **Nếu update đã tạo ra một biểu diễn mới theo hợp đồng, phải tính/trả ETag đúng với representation và quy tắc giao thức**, không tự gắn phiên bản cũ vào body đã thay đổi.

### 5.3. Bước 3: từ chối ghi từ phiên bản cũ

Client A cũng có `v7` nhưng gửi sau khi B đã cập nhật thành `v8`:

```http
PUT /v1/shipments/SHP-9027 HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
If-Match: "shipment-9027-v7"

{
  "id": "SHP-9027",
  "recipient": {"name": "Nguyễn An", "phone": "+84901111111"},
  "deliveryAddress": {"line1": "18 Nguyễn Trãi", "city": "Hồ Chí Minh"}
}
```

Theo chính sách của API ví dụ, server trả:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/stale-resource-version",
  "title": "Resource version has changed",
  "status": 412,
  "code": "STALE_RESOURCE_VERSION",
  "detail": "Tài nguyên đã thay đổi kể từ khi bạn đọc.",
  "resource": "/v1/shipments/SHP-9027"
}
```

**Không áp dụng body cũ**, không âm thầm ghi đè số điện thoại mới. Client phải đọc lại và giúp người dùng quyết định cách xử lý xung đột. RFC HTTP có những trường hợp đặc biệt server có thể trả kết quả thành công khi xác định request đã được áp dụng; **ví dụ này chọn hành vi 412 cho lần sửa cũ chưa thực hiện**, với mục tiêu phát hiện xung đột rõ ràng.

### 5.4. Dòng thời gian khi có kiểm soát điều kiện

```mermaid
sequenceDiagram
    autonumber
    participant A as Client A
    participant S as Shipment API
    participant D as Database
    participant B as Client B
    A->>S: GET shipment
    S-->>A: 200 + ETag v7
    B->>S: GET shipment
    S-->>B: 200 + ETag v7
    B->>S: PUT + If-Match v7
    S->>D: UPDATE nếu version vẫn là v7
    D-->>S: 1 hàng cập nhật, thành v8
    S-->>B: 200 + ETag v8
    A->>S: PUT + If-Match v7
    S->>D: Kiểm tra điều kiện version tại điểm ghi
    D-->>S: Không khớp, không ghi
    S-->>A: 412 Precondition Failed
    A->>S: GET phiên bản mới
    S-->>A: 200 + ETag v8
    Note over A,B: A thấy xung đột và quyết định cách xử lý
```

Giờ cả hai request **không còn giả vờ đều thành công**. B được ghi trước; A có cơ hội xem thay đổi của B và tiếp tục an toàn.

## 6. Những chi tiết dễ nhầm của ETag và conditional request

### 6.1. `If-Match` dùng so sánh **strong**, không dùng weak ETag

Ví dụ:

```http
ETag: "shipment-9027-v7"
```

là cú pháp **strong entity-tag**, còn:

```http
ETag: W/"shipment-9027-v7"
```

biểu thị một **weak entity-tag**. `If-Match` dùng strong comparison; weak ETag **không khớp mạnh** ngay cả khi phần opaque trông giống nhau. Nếu muốn dùng `If-Match` để tránh lost update, API cần cung cấp validator mạnh phù hợp với biểu diễn dùng cho sửa đổi.

Một số giao thức cache thường sử dụng `If-None-Match` với weak comparison cho truy vấn đọc; **không suy ra `If-None-Match` và `If-Match` thay thế được nhau**.

### 6.2. `If-Match: *` không ngăn lost update theo phiên bản

`If-Match: *` có nghĩa điều kiện về **sự tồn tại của một biểu diễn hiện tại** của tài nguyên đích, không phải “phải là bản v7 tôi đã đọc”. Nó có thể phù hợp với trường hợp cần bảo đảm tài nguyên tồn tại, nhưng **không bảo vệ phiên bản cụ thể**. Muốn tránh ghi đè phiên bản cũ, dùng entity-tag phù hợp đã đọc.

Tương tự, `If-None-Match: *` có thể dùng với một số request để yêu cầu **chỉ thực hiện khi tài nguyên chưa có biểu diễn hiện tại**, hữu ích cho chính sách create-if-absent. Nó xử lý **xung đột tạo mới**, không trực tiếp giải quyết hai client cùng sửa bản ghi đã có.

### 6.3. `If-None-Match`/`304` là chuyện cache, không phải phản hồi ghi xung đột

Đọc có điều kiện:

```http
GET /v1/shipments/SHP-9027 HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <access-token>
If-None-Match: "shipment-9027-v8"
```

Nếu biểu diễn chưa thay đổi và các điều kiện khác cho phép, server có thể trả `304 Not Modified` cho GET/HEAD theo ngữ nghĩa HTTP, để client dùng bản đã cache đúng phạm vi quyền. Nhưng **`304` không phải mã báo lost update khi PUT/PATCH**; trường hợp `If-Match` không thỏa thường dùng `412`.

**Phân quyền vẫn được kiểm tra trên request đọc có điều kiện.** Một ETag hoặc bản cache từ lúc còn quyền không được xem như bằng chứng quyền đã tồn tại mãi mãi.

### 6.4. ETag thuộc về **biểu diễn được chọn**, không phải mọi trạng thái nội bộ

Server có thể trả các representation khác nhau theo `Accept`, vai trò hoặc tập trường được phép đọc. Một validator phải được thiết kế phù hợp với **selected representation** và những thay đổi cần phát hiện; không đơn giản lấy timestamp thô rồi giả định luôn bảo vệ đủ mọi trường.

Nếu API cho phép client sửa thông qua một representation không chứa một số trường nhạy cảm, phải quy định server cập nhật thế nào để không vô tình ghi đè trường bị ẩn. `PUT`, projection theo quyền và ETag cần được thiết kế nhất quán; một ETag không thay thế field-level authorization.

### 6.5. Không để client tự tính version từ thời điểm máy họ

Các cách làm dễ lỗi:

- `If-Match` tự tạo từ timestamp client.
- Lấy `updatedAt` làm version nhưng độ phân giải quá thô, hai ghi có thể cùng timestamp.
- Dùng hash của một vài field trong khi thao tác còn ảnh hưởng field khác.
- So phiên bản ở service rồi **ghi không điều kiện** sau đó.

Có thể dùng số phiên bản DB tăng đơn điệu, strong ETag dựa vào biểu diễn hoặc cơ chế validator khác đủ mạnh. Quy tắc phải đảm bảo **mọi thay đổi liên quan đều làm validator khác đi**, và việc kiểm tra/ghi được bảo vệ khỏi race.

## 7. Yêu cầu client gửi điều kiện: 428 Precondition Required

Nếu tài nguyên dễ bị chỉnh đồng thời, API có thể **yêu cầu mọi `PUT`/`PATCH`/`DELETE` nhất định phải có `If-Match`**. Khi thiếu header, thay vì âm thầm chấp nhận ghi mù, server có thể trả `428 Precondition Required`.

```http
PATCH /v1/shipments/SHP-9027 HTTP/1.1
Host: logistics.example.test
Content-Type: application/merge-patch+json

{"deliveryNote": "Giao tại lễ tân"}
```

```http
HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/precondition-required",
  "title": "Precondition required",
  "status": 428,
  "code": "IF_MATCH_REQUIRED",
  "detail": "Hãy GET tài nguyên để lấy ETag rồi gửi If-Match khi cập nhật."
}
```

| Tình huống | HTTP status trong hợp đồng ví dụ | Ý nghĩa |
| --- | --- | --- |
| Không gửi `If-Match` cho update bắt buộc có điều kiện | `428 Precondition Required` | Client chưa cung cấp điều kiện |
| Có `If-Match` nhưng validator đã cũ | `412 Precondition Failed` | Điều kiện không thỏa với tài nguyên hiện tại |
| `If-Match` còn khớp nhưng chuyển trạng thái bị cấm | `409 Conflict` hoặc lỗi nghiệp vụ phù hợp | Không phải lỗi phiên bản |
| Không có quyền sửa tài nguyên | `403` hoặc `404` theo chính sách | Không được tiết lộ trạng thái không có quyền |
| Không gửi credential hợp lệ | `401` với challenge thích hợp | Lỗi xác thực, không phải lost update |
| Body cập nhật không thỏa schema | `400`/`422` theo chính sách | Lỗi input; không tự suy là đã có concurrency conflict |

Một số API hỗ trợ version field ở body thay vì ETag; đây cũng có thể là mô hình optimistic concurrency phù hợp. Điều quan trọng là **định nghĩa và thực thi điều kiện phiên bản**, không phải bắt buộc mọi hệ thống đều phải dùng header `If-Match`.

## 8. Server phải kiểm tra điều kiện và ghi một cách nguyên tử

### 8.1. Anti-pattern: kiểm tra version rồi ghi ở hai bước độc lập

Giả sử code:

```text
version = database.readVersion(shipmentId)
if version == request.ifMatchVersion:
    database.saveAllFields(shipmentId, request.body)
```

Hai request cùng `v7` có thể:

```text
A kiểm tra v7: đúng
B kiểm tra v7: đúng
B ghi trạng thái mới, thành v8
A ghi trạng thái cũ, thành v9
```

Mặc dù code **có kiểm tra version**, vẫn xảy ra lost update vì **điều kiện và ghi không được thực hiện nguyên tử**.

### 8.2. Compare-and-swap bằng câu lệnh UPDATE có điều kiện

Một cách triển khai minh họa dùng cột `version`:

```sql
UPDATE shipments
SET recipient_phone = :new_phone,
    delivery_line1 = :new_line1,
    version = version + 1
WHERE id = :shipment_id
  AND tenant_id = :authorized_tenant_id
  AND version = :expected_version;
```

Trong phạm vi DB/transaction đáp ứng yêu cầu cập nhật nguyên tử trên hàng, việc **kiểm tra version và sửa dữ liệu** xảy ra trong cùng một thao tác. Server kiểm tra số hàng bị ảnh hưởng:

- **1 hàng:** điều kiện phù hợp, ghi thành công, có thể đọc lại biểu diễn/validator mới và trả response.
- **0 hàng:** không ghi. Có thể do phiên bản khác, tài nguyên không tồn tại hoặc ngoài phạm vi được phép; server cần phân loại phản hồi **không làm lộ thông tin trái quyền**.

Ví dụ này cố ý bao gồm `tenant_id`. `authorized_tenant_id` phải do identity/policy đã xác minh cung cấp, **không lấy trực tiếp từ body hoặc query client rồi coi là quyền**.

Khi cập nhật còn phụ thuộc assignment, trạng thái hoặc các bảng khác, cần bảo vệ **toàn bộ điều kiện cần thiết tại ranh giới ghi**, không chỉ version và tenant. Tùy DB, có thể dùng transaction/locking hoặc policy/constraints phù hợp.

### 8.3. Pseudocode xử lý HTTP có điều kiện

```text
function updateShipment(request, principal):
    authenticate(principal)
    authorizeAction(principal, "shipment:update")
    validatePayload(request)

    if If-Match missing:
        return 428 IF_MATCH_REQUIRED

    expectedValidator = parseStrongEntityTag(request.IfMatch)

    begin transaction
        target = findShipmentInAuthorizedScope(principal, request.shipmentId)
        if target not accessible:
            return authorizedNotFoundOrForbidden()

        if not strongMatch(expectedValidator, target.currentValidator):
            return 412 STALE_RESOURCE_VERSION

        validateAllowedFieldsAndStateTransition(principal, target, request)
        newState = applyUpdateToCurrentState(target, request)
        atomicallyWriteIfUnchanged(target.version, newState)
    commit transaction

    return 200 with updated representation and new strong ETag
```

Đây là **mã giả**, không phải code chạy được. Điều kiện `strongMatch` và `atomicallyWriteIfUnchanged` phải được nối với một cơ chế đảm bảo **không có khoảng hở race giữa hai bước**. Không được kiểm tra trong transaction nhưng ghi lại sau khi đã nhả khóa nếu như vậy cho phép request khác chen vào.

### 8.4. Những lựa chọn thực thi không dùng ETag

Một API có thể dùng:

```json
{
  "shipmentId": "SHP-9027",
  "expectedVersion": 7,
  "deliveryNote": "Giao tại lễ tân"
}
```

và kiểm tra `expectedVersion` với cột `version` theo kiểu compare-and-swap. Cách này có thể dễ dùng cho command API hoặc event stream, nhưng phải định nghĩa **version thuộc tài nguyên nào, khi nào tăng, lỗi khi không khớp và cách client lấy version**.

Nếu đã có ETag trong hợp đồng HTTP, nên tận dụng conditional requests đúng semantics thay vì tạo nhiều quy tắc cạnh tranh mà không cần thiết.

## 9. Khóa bi quan (pessimistic locking) có giải quyết lost update không?

### 9.1. Khóa hàng trong transaction ngắn

Một cách triển khai dùng row lock:

```sql
BEGIN;
SELECT id, status, version
FROM shipments
WHERE id = :shipment_id
FOR UPDATE;

-- Kiểm tra policy, version và trạng thái trong transaction.
-- Sau đó cập nhật theo quy tắc nghiệp vụ, rồi COMMIT.
COMMIT;
```

Khả năng và cú pháp `SELECT ... FOR UPDATE` tùy cơ sở dữ liệu. Khóa có thể khiến request khác chờ, bị timeout hoặc deadlock; cần quy tắc xử lý thích hợp và tránh giữ transaction lâu.

**Khóa DB trong một request không giữ trạng thái từ lúc người dùng mở form đến lúc họ bấm lưu sau 10 phút**. Khóa khi submit giúp serialize các giao dịch ghi, nhưng **không biết client A đã đọc dữ liệu cũ** nếu không kiểm tra version gắn với snapshot A.

### 9.2. Không khóa tài nguyên suốt phiên chỉnh sửa một cách mặc định

Giữ khóa bi quan từ khi client GET tới lúc người dùng hoàn tất form có thể:

- Chặn các tác nhân hợp lệ khác trong thời gian dài.
- Bị bỏ dở khi người dùng đóng tab/mất mạng.
- Tăng deadlock, timeout và độ phức tạp recovery.

Với giao diện chỉnh sửa của con người, **optimistic concurrency** thường là lựa chọn dễ vận hành hơn: ai cũng có thể đọc, nhưng request ghi từ phiên bản cũ bị từ chối. Khóa bi quan có thể phù hợp cho một **critical section ngắn** ở phía server, không phải khóa xuyên thời gian chờ người dùng.

### 9.3. Transaction isolation không tự che mọi khoảng trống

| Cơ chế | Giúp gì? | Không nên mặc định suy ra |
| --- | --- | --- |
| `READ COMMITTED` | Tránh một số đọc chưa commit tùy DB | Tự phát hiện form cũ ghi đè sau nhiều phút |
| `REPEATABLE READ` / snapshot isolation | Có bảo đảm nhất quán snapshot và xử lý cạnh tranh tùy hệ DB | Cùng một hành vi lost-update prevention ở **mọi** database |
| `SERIALIZABLE` | Hướng tới kết quả tương đương thứ tự tuần tự của transaction trong phạm vi DB | Giải quyết “stale form qua nhiều request” nếu bản đọc trước đó nằm ngoài transaction ghi |
| Row lock / conditional write | Bảo vệ vùng ghi cụ thể | Tự mã hóa ý định của người dùng hoặc chống retry trùng |
| Optimistic version check | Phát hiện client ghi từ phiên bản cũ | Thay thế authorization, validation hoặc các bất biến đa tài nguyên |

Độ cô lập và cách DB phát hiện write conflict **khác nhau theo engine, loại transaction và câu lệnh**. Phải kiểm thử trên stack thực tế; không áp dụng một câu khẳng định chung cho mọi DBMS.

## 10. Client nên làm gì khi nhận 412?

### 10.1. Đừng chỉ thay ETag rồi gửi lại body cũ

Một cách sửa sai nguy hiểm:

```text
1. Nhận 412 vì bản v7 đã cũ.
2. GET tài nguyên hiện tại để lấy ETag v8.
3. Thay If-Match: v7 thành v8.
4. Gửi lại NGUYÊN body PUT cũ của v7.
```

Ở bước 4, client đã **vượt qua kiểm tra phiên bản** nhưng vẫn có thể ghi đè số điện thoại mới của B. Nó làm mất ý nghĩa của optimistic concurrency. **Phải đối chiếu nội dung**, không chỉ “làm mới header”.

### 10.2. Quy trình ba phiên bản: base, local và remote

Khi form được mở:

- **Base:** dữ liệu đã đọc từ server ở `v7`.
- **Local:** thay đổi người dùng A nhập trên nền `v7`.
- **Remote:** dữ liệu hiện tại `v8` sau khi B lưu.

Ví dụ:

| Trường | Base `v7` | Local của A | Remote `v8` |
| --- | --- | --- | --- |
| `recipient.phone` | `+84901111111` | `+84901111111` | `+84902222222` |
| `deliveryAddress.line1` | `12 Nguyễn Trãi` | `18 Nguyễn Trãi` | `12 Nguyễn Trãi` |

Trong trường hợp này:

- A **không đổi** `recipient.phone` so với base, còn remote đã đổi → giữ phone của remote.
- A đổi `deliveryAddress.line1`, remote chưa đổi → có thể áp dụng địa chỉ của A.
- Nếu **cả A và remote cùng đổi một trường theo hai hướng khác nhau**, đó là xung đột cần chính sách rõ hoặc quyết định của người dùng.

Kết quả gộp kỳ vọng:

```json
{
  "recipient": {"phone": "+84902222222"},
  "deliveryAddress": {"line1": "18 Nguyễn Trãi"}
}
```

Client tạo request **mới từ trạng thái remote đã kiểm tra**, dùng `If-Match: "shipment-9027-v8"`. Nếu có người sửa tiếp trước lúc gửi, request vẫn có thể nhận `412` và phải lặp quy trình theo giới hạn được công bố.

### 10.3. Không phải mọi trường đều có thể auto-merge

Ví dụ:

- A đổi `deliveryMethod` từ `HOME_DELIVERY` sang `PICKUP`.
- B đổi `deliveryAddress` vì vẫn tưởng phương thức là `HOME_DELIVERY`.

Gộp cơ học hai thay đổi có thể tạo trạng thái nghiệp vụ **mâu thuẫn**. Tương tự, hai thay đổi về số dư, tồn kho, quyền sở hữu hay điều kiện áp dụng giảm giá không nên auto-merge chỉ vì nằm ở hai field khác nhau.

**Auto-merge chỉ thích hợp nếu quan hệ giữa các thay đổi được hiểu và bất biến nghiệp vụ còn thỏa.** Nếu không, giao diện cần hiển thị xung đột và yêu cầu người dùng chọn hoặc thực hiện lại thao tác dựa trên dữ liệu mới.

### 10.4. Các lựa chọn xử lý 412 cho consumer

| Loại client | Cách xử lý phù hợp |
| --- | --- |
| Form quản trị | Thông báo “Dữ liệu đã được người khác cập nhật”, tải bản mới, hiển thị diff và hỗ trợ merge |
| Ứng dụng mobile có thể offline | Lưu base version và các thay đổi local, xử lý conflict khi đồng bộ |
| Worker B2B đồng bộ toàn bộ tài nguyên | Không ghi lại snapshot cũ mù; đối chiếu các field mà nguồn hệ thống có thẩm quyền |
| Command cập nhật một trường độc lập | Dùng PATCH và điều kiện version; có thể tính lại từ trạng thái hiện tại nếu policy cho phép |
| Giao dịch tài chính, tồn kho | Ưu tiên bất biến/transaction và lệnh nghiệp vụ có version; không auto-merge số lượng hoặc tiền một cách tùy tiện |

## 11. Concurrency control khác idempotency và retry

### 11.1. Hai người sửa từ cùng version

A và B **là hai ý định khác nhau**. Nếu cả hai gửi `If-Match: "v7"`, một lần ghi có thể thành công, lần khác bị `412`. Đây là điều hợp lý: server muốn bảo vệ thay đổi đã ghi khỏi một request tạo từ snapshot cũ.

### 11.2. Một người retry cùng request vì mất response

Giả sử A gửi `PATCH` có `If-Match: "v7"`, server commit và chuyển tài nguyên thành `v8` nhưng response bị mất. A retry **chính PATCH và ETag v7**:

```text
Lần 1: If-Match v7 -> ghi thành công, thành v8 -> response mất
Lần 2: If-Match v7 -> không khớp -> có thể trả 412
```

**`412` của lần retry không tự chứng minh lần đầu thất bại.** Nó chỉ cho biết điều kiện ở lần đánh giá này không thỏa; cũng có thể một tác nhân khác đã sửa.

Muốn phân biệt, client cần **đối chiếu tài nguyên hiện tại**, operation ID hoặc idempotency contract phù hợp. Nếu có tác dụng phụ không được phép lặp, có thể cần **cả If-Match và Idempotency-Key** tùy loại operation.

### 11.3. Ma trận hai vấn đề

| Rủi ro | Ví dụ | Cơ chế chính |
| --- | --- | --- |
| Lost update | A và B cùng sửa shipment từ `v7` | Version check/`If-Match`/atomic compare-and-swap |
| Retry tạo trùng | Client không nhận response `POST` rồi gửi lại | Idempotency key, business key, result reconciliation |
| Retry ghi lại không biết đã thành công | `PATCH If-Match v7` commit rồi response mất | Đối chiếu trạng thái/operation; idempotency nếu đã định nghĩa |
| Tranh chấp bất biến nghiệp vụ | Hai lệnh cùng giữ một chỗ cuối | Transaction/unique constraint/lock hoặc cơ chế bảo vệ nhất quán |
| Event tới sai thứ tự | Worker nhận bản update `v9` rồi `v8` | Version/sequence check và logic xử lý event |

**Đừng dùng Idempotency-Key thay điều kiện version.** Hai request **khác key** nhưng cùng dựa trên `v7` vẫn có thể ghi đè nhau nếu không có concurrency check.

## 12. Lost update trong nhiều service và pipeline bất đồng bộ

### 12.1. Không chỉ UI: webhook và job đồng bộ có thể ghi dữ liệu cũ

Ví dụ:

```text
10:00 - Shipments DB: status=PENDING, version=7
10:01 - Carrier webhook: status=IN_TRANSIT, version=8
10:02 - Batch sync đọc cache cũ và ghi status=PENDING, version=9
```

Nếu batch sync “ghi trạng thái nguồn” không xét version/thẩm quyền, nó có thể **đưa tài nguyên trở về trạng thái cũ**. Ở hệ tích hợp, cần quy định:

- Service nào là **nguồn dữ liệu có thẩm quyền** cho từng trường/trạng thái?
- Event có sequence/version và nguồn phát đáng tin không?
- Khi nhận event cũ sau event mới, có bỏ qua hay đối chiếu không?
- Có trường hợp chuyển trạng thái **hợp lệ ngược chiều** không, hay chỉ tiến theo state machine?

Một timestamp trong event không luôn đủ để xác định thứ tự thật vì clock skew giữa hệ thống. Sequence/version do nguồn có thẩm quyền quản lý thường là tín hiệu phù hợp hơn cho một luồng tài nguyên, nhưng phải xác định phạm vi đánh số.

### 12.2. Event theo version phải được kiểm tra tại điểm ghi

Giả sử downstream có `currentVersion = 9`, nhận event `version = 8`. Một chính sách minh họa:

```text
if event.version <= stored.version:
    ignoreAsStaleOrDuplicate(event)
else if event.version == stored.version + 1:
    applyEventAtomically(event)
else:
    detectGapAndReconcile()
```

Mã giả này phù hợp **chỉ khi version là số thứ tự liên tục theo cùng một nguồn có thẩm quyền và event stream không cố ý bỏ version**. Với event chỉ mang snapshot mới nhất, update có thể cho phép bỏ qua các version trung gian; với nhiều producer độc lập, một số version duy nhất có thể không đại diện cho causal order. **Thiết kế theo bảo đảm thật của luồng**, không áp dụng công thức trên mọi message broker.

### 12.3. Version trên nhiều tài nguyên là vấn đề khó hơn

Nếu một thao tác chuyển kiện ảnh hưởng `shipment`, `order` và `carrierAssignment`, chỉ có version của shipment chưa bảo vệ mọi bất biến. Ví dụ kiểm tra quota carrier và ghi assignment có thể cần transaction, unique constraint hoặc giao thức điều phối trong phạm vi các service.

Một **saga/compensation** có thể giúp xử lý hiệu ứng phân tán khi không có transaction toàn cục, nhưng **không tự tạo tính cô lập tương đương transaction** và không chứng minh mất cập nhật đã được ngăn. Phải xác định rõ bất biến và failure handling.

### 12.4. Cache, replica và độ tươi ảnh hưởng việc lấy base version

Client đọc từ replica chậm có thể nhận `v7` dù primary đã là `v8`. Nếu server ghi có kiểm tra version đúng trên nguồn có thẩm quyền, client sẽ nhận `412` thay vì làm mất cập nhật. Tuy nhiên, nếu API dùng cache/replica để **kiểm tra điều kiện** mà không so lại với trạng thái authoritative lúc ghi, vẫn có race.

Điều này liên quan tới chính sách **read-after-write consistency**: sau khi client update thành công, lần GET kế tiếp ở endpoint đọc có bảo đảm nhìn thấy phiên bản vừa ghi hay không? Nếu không, client cần hiểu khả năng đọc dữ liệu cũ và xử lý UI/cursor tương ứng.

## 13. Phân quyền và bảo mật trong hợp đồng chống lost update

### 13.1. Biết ETag không phải có quyền sửa

Một người có thể biết `"shipment-9027-v8"` qua log, cache hoặc response trước đó. `If-Match` chỉ thể hiện **điều kiện về biểu diễn**, không phải credential xác thực. Server vẫn phải:

- Xác thực bearer token/API key hoặc workload identity phù hợp.
- Xác minh quyền **hành động update** trên **shipment cụ thể**.
- Kiểm tra field-level authorization; không cho gửi `tenantId`, `ownerId` hoặc trường nhạy cảm để đổi quyền.
- Đánh giá trạng thái nghiệp vụ; kiện đã giao có thể không cho sửa địa chỉ dù ETag còn mới.

### 13.2. Không làm lộ trạng thái tài nguyên qua lỗi conflict

Với client không có quyền trên shipment, server không nên trả `412` kèm `currentETag`, tên người vừa sửa, địa chỉ mới hay lịch sử version nếu như thế làm lộ dữ liệu. Theo chính sách, có thể dùng `403` hoặc `404` để che giấu sự tồn tại. **Lỗi concurrency không được biến thành một API tra cứu bí mật**.

Một API có thể cho client được phép đọc hiện trạng mới bằng cách GET lại; nhưng phải áp dụng quyền riêng cho GET và không mặc định một principal có quyền update là có quyền xem mọi trường.

### 13.3. Cache và conditional GET phải tôn trọng quyền hiện tại

Một ETag của representation có thể bị dùng ở nhiều request. Shared cache phải không trả dữ liệu tenant A cho tenant B; điều kiện `If-None-Match` cũng không được bypass authorization. Nếu biểu diễn khác nhau theo principal, server cần quản lý cache key, `Vary` và `Cache-Control` theo thiết kế, không đưa dữ liệu riêng vào shared cache ngoài kiểm soát.

## 14. Định nghĩa hợp đồng update rõ cho consumer

Một hợp đồng tránh lost update nên mô tả tối thiểu:

| Mục cần công bố | Câu hỏi phải trả lời | Lựa chọn của API minh họa |
| --- | --- | --- |
| Resource | URI nào là đối tượng bị cập nhật? | `/v1/shipments/{id}` |
| Phương thức | PUT thay thế hay PATCH cập nhật từng phần? | Cả hai, với schema/semantics riêng |
| Đọc version | Client lấy validator ở đâu? | Strong `ETag` trong response GET |
| Gửi điều kiện | Request nào bắt buộc gửi? | `If-Match` cho các thao tác ghi lên shipment |
| Thiếu điều kiện | Trả gì? | `428 IF_MATCH_REQUIRED` |
| Version cũ | Trả gì? | `412 STALE_RESOURCE_VERSION` và **không ghi** |
| Xung đột nghiệp vụ | Trả gì nếu version khớp nhưng trạng thái không cho phép? | `409 STATE_CONFLICT` |
| Xử lý retry | Nếu response update bị mất, kiểm chứng bằng gì? | GET/operation lookup; Idempotency-Key nếu operation hỗ trợ |
| Cập nhật field | Có những field nào được phép ghi? | Allowlist theo role/action và state machine |
| Cache/replica | GET có đọc được update vừa ghi ngay không? | Theo consistency contract được công bố |
| Thời hạn validator | ETag có thể dùng đến khi nào? | Tới lúc representation đổi; không đặt TTL tùy tiện thay version |
| Concurrency ở nhiều service | Điều kiện nào được bảo vệ trên mọi tài nguyên liên quan? | Quy tắc nghiệp vụ và điểm ghi có thẩm quyền |

**Đây là lựa chọn của API mẫu, không phải mọi API đều bắt buộc dùng cùng mã lỗi hoặc cùng chính sách.** Quan trọng là client có thể dự đoán và kiểm thử hành vi.

### 14.1. Mã lỗi machine-readable và response nhất quán

Ví dụ khi có xung đột:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
X-Request-Id: req-7731

{
  "type": "https://api.example.test/problems/stale-resource-version",
  "title": "Resource version has changed",
  "status": 412,
  "code": "STALE_RESOURCE_VERSION",
  "requestId": "req-7731",
  "detail": "Không thể áp dụng thay đổi từ phiên bản đã cũ."
}
```

`application/problem+json` và các trường `type`, `title`, `status`, `detail` đi theo kiểu Problem Details; `code`/`requestId` là **mở rộng của API ví dụ**. Client nên dựa vào **status và code**, không phân nhánh theo câu tiếng Việt trong `detail`.

### 14.2. Khi nào có thể cố ý dùng last-write-wins?

Không phải mọi tài nguyên đều cần cùng mức bảo vệ. Một hệ thống có thể **chủ ý chấp nhận last-write-wins**, ví dụ một cờ cấu hình ít quan trọng mà chủ sở hữu duy nhất liên tục đặt lại. Khi đó phải nói rõ đây là **quyết định hợp đồng**, không gọi đó là “ngăn lost update”.

Với đơn hàng, thanh toán, địa chỉ giao nhận, thay đổi quyền hay dữ liệu do nhiều đối tác đồng quản lý, cho phép ghi đè im lặng thường có hậu quả lớn. Nên đánh giá rủi ro và chọn cơ chế version/merge/command rõ ràng.

## 15. Ma trận kiểm thử: chứng minh cả phát hiện lẫn không mất dữ liệu

Test phải kiểm tra **giá trị cuối cùng và hậu điều kiện**, không chỉ HTTP status. Các trường hợp then chốt:

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| C01 | Một client GET v7 rồi PUT `If-Match v7` | Update thành công, phát hành ETag mới |
| C02 | A và B cùng GET v7; B lưu trước | B thành công; A gửi v7 bị `412`, không ghi đè B |
| C03 | A và B PUT đồng thời cùng `If-Match v7` | Chỉ một request ghi thành công theo điều kiện, request kia conflict |
| C04 | A gửi `PUT` không có `If-Match` | `428`, không có thay đổi |
| C05 | A gửi weak `If-Match: W/"..."` | Không thỏa strong comparison; không coi như phiên bản hợp lệ |
| C06 | `If-Match: *` trên tài nguyên đang tồn tại | Không chứng minh version cụ thể; hành vi theo chính sách API |
| C07 | GET với `If-None-Match` hiện hành | Có thể `304` sau kiểm tra quyền; không phải update conflict |
| C08 | A nhận `412`, GET v8 rồi merge đúng | Giữ thay đổi B, áp dụng thay đổi A có chủ ý |
| C09 | A chỉ đổi header sang v8 nhưng giữ PUT body v7 | Client sai; contract/client test ngăn ghi đè |
| C10 | Hai PATCH sửa **cùng field** từ v7 | Phát hiện conflict nếu hợp đồng yêu cầu version |
| C11 | Hai PATCH sửa field độc lập | Kết quả theo semantics được công bố, không làm sai bất biến |
| C12 | Hai worker đọc tồn kho 10, mỗi worker trừ 1 | Sau hai thao tác hợp lệ là 8, không bị lost update còn 9 |
| C13 | Trừ tồn kho bằng atomic UPDATE, client retry sau timeout | Chống thực hiện trùng theo nghiệp vụ; atomic alone không đủ |
| C14 | Token hợp lệ nhưng không có quyền với shipment | Không được ghi hoặc xem nội dung version nhạy cảm |
| C15 | Biết ETag của tenant khác rồi PUT | Bị từ chối bởi authorization, ETag không cấp quyền |
| C16 | Version khớp nhưng shipment đã DELIVERED | Từ chối theo chính sách chuyển trạng thái, không ghi |
| C17 | Bị sửa assignment giữa check và ghi | Điều kiện tại điểm ghi bảo vệ quyền hiện tại |
| C18 | Client đọc replica v7 khi primary v8 | Ghi có điều kiện v7 bị từ chối |
| C19 | A commit update nhưng response mất, retry If-Match cũ | Có thể `412`; client đối chiếu, không tự kết luận lần đầu thất bại |
| C20 | Hai event v8 và v9 đến đảo thứ tự | Không áp dụng v8 làm lùi trạng thái v9 ngoài chính sách |
| C21 | Khi update lỗi `412` | Không có event/notification nghiệp vụ “đã sửa” trái sự thật |
| C22 | Cùng status HTTP nhưng body `status` khác | Contract test phát hiện response sai |
| C23 | Hai request cùng cập nhật các trường có quan hệ | Validation của **trạng thái cuối** giữ bất biến |
| C24 | Nâng cấp thuật toán sinh ETag | Client vẫn dùng opaque validator, không tự giải mã/tăng |

### 15.1. Kịch bản Gherkin: hai client giữ chung phiên bản cũ

```gherkin
Feature: Bảo vệ shipment trước lost update

  Scenario: B sửa điện thoại trước khi A lưu địa chỉ
    Given shipment SHP-9027 có ETag "shipment-9027-v7"
    And client A và B đều GET phiên bản v7
    When B PUT số điện thoại mới với If-Match v7
    Then B nhận 200 và ETag v8
    When A PUT bản v7 với địa chỉ mới và If-Match v7
    Then A nhận 412 STALE_RESOURCE_VERSION
    And shipment vẫn giữ số điện thoại B vừa cập nhật
    And A chưa ghi đè phiên bản v8

  Scenario: Cập nhật không có điều kiện
    Given API yêu cầu If-Match cho PUT shipment
    When client gửi PUT không có If-Match
    Then API trả 428 IF_MATCH_REQUIRED
    And không có thay đổi shipment

  Scenario: Hai request cạnh tranh tại ranh giới ghi
    Given A và B có cùng ETag v7
    When A và B đồng thời PUT với If-Match v7
    Then tối đa một lần ghi dựa trên v7 thành công
    And bản ghi cuối cùng không kết hợp ngẫu nhiên hai body cũ
    And request còn lại nhận kết quả xung đột theo hợp đồng
```

### 15.2. Phải tạo được lịch thực thi cạnh tranh

Một bài test chạy B sau khi A đã hoàn tất, rồi để B GET lại v8, **không tái hiện cạnh tranh từ cùng base**. Test cần:

1. Tạo tài nguyên ở version v7.
2. Bắt cả hai client đọc/lưu **v7 trước**.
3. Cho hai request gửi gần đồng thời hoặc điều khiển barrier để kiểm tra race ở server.
4. Xác định chỉ một bản ghi thỏa điều kiện v7 được chấp nhận.
5. Kiểm tra DB, response, audit/event và version cuối.
6. Lặp test với thứ tự ghi đảo và với nhiều instance backend.

Với database/ORM thật, cần xác minh transaction isolation, unique/locking behavior và cách UPDATE trả số hàng thực sự tác động. Test đơn vị thuần logic không đủ để chứng minh **check-and-write nguyên tử**.

## 16. Bài tập tình huống: hai kênh sửa hạn mức của đối tác

Một API quản lý hạn mức nhận:

```http
GET /v1/partners/PARTNER-17/limits HTTP/1.1
Host: integration.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
ETag: "limits-17-v12"
Content-Type: application/json

{
  "partnerId": "PARTNER-17",
  "dailyRequestLimit": 10000,
  "burstLimit": 100,
  "enabled": true
}
```

Đội vận hành A muốn tăng `dailyRequestLimit` lên 12.000. Hệ thống giám sát B muốn giảm `burstLimit` xuống 80 vì quá tải. Hai bên đều đã đọc `v12` trước khi thao tác.

**Câu hỏi:**

1. Hãy vẽ dòng thời gian khi B gửi PUT toàn bộ biểu diễn trước, A gửi PUT toàn bộ sau mà không có điều kiện. Giá trị cuối có thể mất thay đổi nào?
2. Nếu A và B đều gửi `If-Match: "limits-17-v12"`, server phải bảo vệ điều kiện ở bước nào?
3. B lưu thành công và nhận ETag `v13`. A bị `412`. A có nên thay header thành v13 rồi gửi lại body cũ không? Vì sao?
4. Hãy lập bảng **base/local/remote** để gộp tăng hạn mức ngày của A với giảm burst của B mà không mất dữ liệu.
5. Nếu chính sách yêu cầu `burstLimit <= dailyRequestLimit`, phép merge còn cần kiểm tra gì?
6. Nếu A đã ghi thành công nhưng response bị mất, `412` của một lần retry có chứng minh A chưa thành công không?
7. Nếu một người dùng khác biết ETag `v13` nhưng không có quyền quản trị hạn mức, họ có được cập nhật không?
8. Nếu request cập nhật đi qua gateway và nhiều backend instance, cơ chế nào ngăn cả hai instance kiểm tra đúng v12 rồi cùng ghi?
9. Một event phiên bản v12 đến sau v13 ở worker đồng bộ: có nên áp dụng nó không? Khi nào câu trả lời có thể khác?
10. Với thao tác “tăng hạn mức thêm 500” thay vì “đặt hạn mức thành 12.000”, phải xét thêm rủi ro retry nào?

**Gợi ý:** PUT toàn bộ từ snapshot cũ có thể mất thay đổi của bên còn lại; `If-Match`/compare-and-swap giúp phát hiện stale version nếu thực thi nguyên tử; merge phải dựa trên base/local/remote và kiểm tra bất biến; ETag không phải credential; lệnh “tăng thêm 500” có thể thực hiện **hai lần** khi retry, nên còn cần idempotency.

## 17. Checklist bàn giao API có cập nhật đồng thời

1. **Liệt kê những bên có thể sửa:** form web, mobile, worker, batch, webhook, API đối tác, admin và các service nội bộ.
2. **Chọn semantics update:** PUT thay thế, PATCH từng phần hay command nghiệp vụ; nêu rõ việc bỏ field có nghĩa gì.
3. **Xác định xung đột cần ngăn:** cùng field, các field liên quan, read–modify–write, sự kiện cũ và thay đổi ownership.
4. **Cung cấp version:** strong ETag hoặc version field theo hợp đồng; nói rõ version thuộc tài nguyên nào.
5. **Yêu cầu precondition khi cần:** `If-Match` và `428` cho thiếu điều kiện; `412` cho validator cũ.
6. **Không dựa vào client tự tăng version:** server là nguồn có thẩm quyền cho validator và trạng thái.
7. **So phiên bản tại điểm ghi:** atomic UPDATE/transaction/lock phù hợp, không “đọc đúng rồi ghi tự do”.
8. **Bảo vệ quyền và field:** token hợp lệ, tenant, action, state transition và field-level authorization; ETag không thay thế.
9. **Thiết kế UX/API cho conflict:** GET lại, base/local/remote, merge có kiểm soát hoặc yêu cầu người dùng xử lý.
10. **Phân biệt retry:** một lần ghi response mất khác hai ý định cạnh tranh; dùng đối soát/idempotency khi cần.
11. **Bảo vệ hệ phân tán:** version/sequence event, khả năng replica trễ, trạng thái liên service và bất biến đa đối tượng.
12. **Giữ HTTP errors nhất quán:** 401/403/404, 409, 412, 428 và lỗi schema có mã máy đọc được.
13. **Kiểm thử race thật:** hai client GET cùng version, gửi song song, kiểm tra dữ liệu cuối và tác dụng phụ.
14. **Quan sát và audit:** ghi actor, resource, expectedVersion, actualVersion/decision ở mức an toàn, request ID; không log secret hoặc dữ liệu cá nhân không cần thiết.
15. **Quản lý tương thích:** bắt buộc `If-Match` với client cũ là thay đổi hợp đồng; cần kế hoạch nâng cấp SDK và truyền thông phù hợp.

## 18. Tổng kết

**Lost update** xảy ra khi một lần ghi dựa trên dữ liệu đã cũ **ghi đè mất thay đổi của tác nhân khác** mà không được phát hiện. Một luồng thường thấy là hai client cùng GET một tài nguyên, mỗi bên sửa một phần, rồi cả hai PUT toàn bộ biểu diễn; lần ghi sau vô tình mang trở lại trường cũ.

Muốn tránh vấn đề này, hãy cho client mang theo **phiên bản đã đọc**, kiểm tra **đúng tại điểm ghi** và từ chối cập nhật cũ bằng một phản hồi có hợp đồng, chẳng hạn `412 Precondition Failed` khi `If-Match` không khớp. Sau đó client phải **đọc lại, so sánh base/local/remote và xử lý xung đột đúng nghiệp vụ**, không chỉ thay ETag để gửi lại body cũ. Với các request lặp do timeout, còn cần **đối chiếu kết quả và cơ chế idempotency** riêng.

Khi API mô tả rõ **ngữ nghĩa PUT/PATCH, version, quyền, lỗi và mức nhất quán**, hai hệ thống có thể cập nhật cùng một tài nguyên mà không âm thầm xóa công việc của nhau. Đó là một phần quan trọng của hợp đồng tích hợp đáng tin cậy, bảo vệ tính toàn vẹn dữ liệu và khả năng phát triển API theo thời gian.
