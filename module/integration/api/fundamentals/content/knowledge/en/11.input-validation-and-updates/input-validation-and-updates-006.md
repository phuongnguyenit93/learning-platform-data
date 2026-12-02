# Giá trị mặc định và tác động khi phía gọi bỏ qua tham số

> **Chương:** Tiếp nhận đầu vào, kiểm tra hợp lệ và cập nhật  
> **Học phần:** `INTEGRATION_API_FUNDAMENTALS`

## Mục tiêu học tập

Một client gửi yêu cầu tạo đơn giao hàng nhưng **không truyền** `serviceLevel`. Dịch vụ có thể tự chọn gói `STANDARD`, áp dụng gói theo hợp đồng của đối tác, hoặc từ chối vì khách hàng phải chọn rõ. Một client khác gửi `"serviceLevel": null`; liệu điều đó có nghĩa “không có dịch vụ”, “dùng mặc định” hay “xóa lựa chọn hiện tại”? Nếu API không quy định, những hệ thống tích hợp sẽ hiểu khác nhau dù JSON hoàn toàn hợp lệ.

Tương tự, một yêu cầu cập nhật chỉ chứa `"deliveryNote": "Giao tại quầy"` có thể mang nghĩa **chỉ sửa ghi chú** nếu dùng `PATCH`, nhưng với `PUT` lại có thể là một representation không đủ để thay thế tài nguyên. Sự thiếu vắng một trường không phải lúc nào cũng là lỗi: đôi khi nó là một **chỉ dẫn nghiệp vụ quan trọng**.

Trong học phần `INTEGRATION_API_FUNDAMENTALS`, API là **hợp đồng giao tiếp giữa các hệ thống**, từ request–response, HTTP, dữ liệu và metadata đến lỗi, phiên bản và khả năng tương thích. Quy tắc giá trị mặc định phải được coi là một phần của hợp đồng: **trường nào có thể bỏ qua, bên nào quyết định giá trị thay thế, khi nào giá trị đó được chốt, response thể hiện ra sao, và thay đổi mặc định ảnh hưởng thế nào đến consumer cũ**.

Sau bài này, bạn có thể:

1. Phân biệt **không có trường** (*absent/omitted*) với `null`, chuỗi rỗng, số `0`, Boolean `false`, mảng rỗng và đối tượng rỗng.
2. Xác định ý nghĩa của giá trị mặc định cho **query parameter, header và JSON body**, không nhầm với việc client không truyền một giá trị.
3. So sánh quy tắc bỏ qua trường khi **tạo tài nguyên**, **thay thế bằng PUT**, **cập nhật bằng PATCH** và **truy vấn bằng GET**.
4. Thiết kế default có nguồn, phạm vi, thời điểm áp dụng, khả năng quan sát và khả năng truy vết rõ ràng.
5. Phòng tránh lỗi bảo mật, mất dữ liệu, không nhất quán, retry tạo kết quả khác và thay đổi hợp đồng không tương thích.
6. Viết schema, request/response, lỗi validation và tiêu chí Given–When–Then cho các trường hợp biên.

## 1. “Không gửi” cũng mang thông tin

Xét endpoint minh họa:

```http
POST /v1/shipment-requests HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "orderId": "ord_8245",
  "packageWeightGrams": 850
}
```

Provider hỗ trợ ba cấp dịch vụ: `STANDARD`, `EXPRESS`, `SAME_DAY`. Request **không chứa** `serviceLevel`. Có ít nhất ba chính sách khả thi:

| Chính sách | Khi `serviceLevel` vắng mặt | Đánh đổi |
| --- | --- | --- |
| **Từ chối vì bắt buộc** | Trả lỗi validation: client phải cung cấp cấp dịch vụ. | Tường minh, nhưng client phải biết và chọn. |
| **Dùng hằng số mặc định** | Chọn `STANDARD` theo phiên bản hợp đồng. | Dễ tích hợp, nhưng cần quản trị khi business muốn đổi mặc định. |
| **Dùng giá trị từ ngữ cảnh** | Chọn theo hợp đồng đối tác hoặc cấu hình tenant đã xác thực. | Phù hợp chính sách từng khách hàng, nhưng cần lưu lại giá trị hiệu lực để đối soát. |

Cả ba có thể đúng tùy nghiệp vụ. **Không có một quy tắc HTTP hoặc JSON mặc định** tự quyết định hộ ứng dụng phải chọn chính sách nào.

### 1.1. Quy tắc mặc định là một quyết định có chủ sở hữu

Đối với mỗi trường có thể bỏ qua, API nên nêu:

1. Ai được quyền quyết định default: provider, tenant admin, người dùng hay giá trị ghi trong hợp đồng?
2. Default là **hằng số**, **phụ thuộc ngữ cảnh**, **phụ thuộc thời gian** hay **được tính từ các trường khác**?
3. Áp dụng khi **trường vắng mặt**, khi `null`, khi chuỗi rỗng, hay nhiều trường hợp?
4. Giá trị được **chốt lúc nhận request**, lúc bắt đầu xử lý, lúc phát hành báo giá hay lúc hoàn tất nghiệp vụ?
5. Client có nhận được **giá trị đã áp dụng** và lý do/chính sách áp dụng hay không?
6. Thay đổi default có cần version, thông báo hoặc thời gian chuyển tiếp không?

Việc ghi chỉ “optional: true” chưa trả lời các câu hỏi đó.

## 2. Bảy trạng thái đầu vào rất dễ bị đánh đồng

Trong JSON, trường có thể **không hiện diện** hoặc hiện diện với những giá trị có kiểu khác nhau:

```json
{}
```

```json
{ "deliveryNote": null }
```

```json
{ "deliveryNote": "" }
```

```json
{ "quantity": 0 }
```

```json
{ "notifyRecipient": false }
```

```json
{ "tags": [] }
```

```json
{ "address": {} }
```

| Trạng thái | Có khóa trong JSON? | Ý nghĩa có thể được quy định | Điều tuyệt đối không nên mặc định suy ra |
| --- | --- | --- | --- |
| **Vắng mặt** | Không | Không cung cấp giá trị; dùng default khi tạo hoặc không sửa khi PATCH, tùy hợp đồng. | Tự đồng nhất với `null` hoặc `false`. |
| **`null`** | Có | “Không có giá trị”, “xóa” trong JSON Merge Patch, hoặc không hợp lệ. | Luôn dùng default. |
| **Chuỗi rỗng `""`** | Có | Cố ý xóa nội dung văn bản, hoặc lỗi vì bắt buộc phải có nội dung. | Luôn tương đương không gửi. |
| **Số `0`** | Có | Giá trị bằng không có ý nghĩa, chẳng hạn số lượng bằng 0 hoặc phí 0. | Luôn mang nghĩa “chưa khai báo”. |
| **Boolean `false`** | Có | Người gọi chủ động không bật tùy chọn. | “Không có giá trị nên dùng true mặc định”. |
| **Mảng rỗng `[]`** | Có | Danh sách được cung cấp nhưng không có phần tử; đôi khi có nghĩa xóa hết. | Tương đương bỏ qua trường. |
| **Đối tượng rỗng `{}`** | Có | Có đối tượng nhưng không chứa thuộc tính; hợp lệ hay không tùy schema. | Tự tạo đầy đủ các trường con theo một default không được công bố. |

**Kết luận quan trọng:** “Không gửi” được xác định bằng **sự hiện diện của trường**, không phải bằng kiểm tra giá trị có truthy/falsy hay không.

### 2.1. Lỗi thường gặp khi dùng toán tử fallback

Ví dụ JavaScript:

```js
const request = { notifyRecipient: false, maxResults: 0, note: "" };

// Sai nếu false, 0 và "" là các giá trị hợp lệ:
const notifyA = request.notifyRecipient || true; // true
const limitA = request.maxResults || 20;          // 20
const noteA = request.note || "Ghi chú mặc định";

// Nullish coalescing giữ false, 0, "":
const notifyB = request.notifyRecipient ?? true; // false
const limitB = request.maxResults ?? 20;         // 0
const noteB = request.note ?? "Ghi chú mặc định"; // ""

// Nếu chỉ được dùng default lúc khóa thực sự vắng mặt:
const notifyC = Object.hasOwn(request, "notifyRecipient")
  ? request.notifyRecipient
  : true;
```

`??` vẫn coi **`null` và `undefined`** như trường hợp cần fallback. Vì vậy, nếu hợp đồng quy định **`null` phải bị từ chối** hoặc mang ý nghĩa riêng, `??` một mình vẫn chưa chính xác. Khi đó cần **kiểm tra presence trước, rồi kiểm tra kiểu và giá trị**. Trong JSON chuẩn không có literal `undefined`; một số object JavaScript có thuộc tính `undefined` có thể bị lược bỏ khi serialize, làm xuất hiện một request khác với object trong bộ nhớ.

### 2.2. Nhận diện giá trị hiệu lực theo từng trường

Với default `notifyRecipient = false`:

| Input | Giá trị hiệu lực nếu hợp đồng quy định “default chỉ khi vắng mặt” |
| --- | --- |
| Không gửi `notifyRecipient` | `false`. |
| `"notifyRecipient": true` | `true`. |
| `"notifyRecipient": false` | `false`, giá trị được cung cấp có chủ đích. |
| `"notifyRecipient": null` | **Lỗi validation**, nếu trường không cho phép null. |
| `"notifyRecipient": ""` | **Lỗi kiểu dữ liệu**. |
| `"notifyRecipient": 0` | **Lỗi kiểu dữ liệu**, trừ khi API công bố quy tắc chuyển kiểu riêng. |

Một API có thể hỗ trợ quy tắc khác, nhưng phải **tài liệu hóa và kiểm thử**; tránh tự chuyển `"false"` thành Boolean hoặc `""` thành `false` dựa vào hành vi ngầm của framework.

## 3. Required, optional, nullable và default không phải một

Bốn thuộc tính thường bị trộn:

- **Required:** phía gọi có phải cung cấp khóa đó trong representation không?
- **Optional:** khóa có thể vắng mặt mà request vẫn hợp lệ theo ngữ cảnh đó.
- **Nullable:** giá trị `null` có được phép khi khóa hiện diện không?
- **Default:** hệ thống dùng giá trị nào **trong điều kiện cụ thể đã định nghĩa**?

Các thuộc tính này **không thay thế nhau**.

| Trường | Có thể bỏ qua? | Có thể gửi null? | Quy tắc ví dụ |
| --- | --- | --- | --- |
| `orderId` | Không | Không | Bắt buộc định danh đơn hàng. |
| `serviceLevel` | Có | Không | Vắng mặt → `STANDARD`. |
| `notifyRecipient` | Có | Không | Vắng mặt → `false`. |
| `deliveryNote` khi tạo | Có | Có | Vắng mặt → không có ghi chú; `null` → không có ghi chú theo hợp đồng này. |
| `deliveryNote` khi Merge Patch | Có | Có theo cú pháp, nhưng **null mang nghĩa xóa thành viên** | Vắng mặt → giữ nguyên; `null` → xóa trường. |
| `pageSize` khi liệt kê | Có | Không áp dụng như JSON null thông thường trong query string | Vắng mặt → 20; có giá trị → kiểm tra 1–100. |

**Cùng tên trường có thể mang ngữ nghĩa khác ở thao tác tạo và thao tác cập nhật**, nhưng càng khác nhiều, client càng dễ nhầm. Nếu có thể, hãy thiết kế quy tắc nhất quán hoặc phân biệt rõ các request schema.

### 3.1. Default không có nghĩa giá trị được gửi từ client

Nếu client bỏ qua `serviceLevel` và server tự chọn `STANDARD`, cần phân biệt:

- **Requested value:** client không truyền giá trị.
- **Effective value:** server đã chốt `STANDARD`.
- **Source:** chính sách default của phiên bản API hoặc tenant.
- **Time:** default được áp dụng lúc nào.

Đối soát và khiếu nại thường quan tâm **effective value** hơn là việc client đã gửi trường gì.

## 4. Giá trị mặc định trong query parameter

Query parameter thường có default cho **phân trang, sắp xếp, lọc hoặc tùy chọn biểu diễn**.

Ví dụ:

```http
GET /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Hợp đồng minh họa:

- `pageSize`: nếu **vắng mặt**, mặc định `20`.
- `sort`: nếu **vắng mặt**, mặc định `createdAt:desc`, kèm quy tắc xử lý khi các bản ghi cùng thời điểm.
- `status`: nếu **vắng mặt**, chỉ trả những trạng thái mà người gọi có quyền xem; có thể là **tất cả trạng thái trong phạm vi quyền**, nếu hợp đồng quy định.
- `cursor`: nếu **vắng mặt**, truy vấn trang đầu tiên theo quy ước phân trang đã công bố.

Response minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    { "orderId": "ord_8245", "status": "PACKED" }
  ],
  "pageInfo": {
    "pageSize": 20,
    "sort": "createdAt:desc",
    "nextCursor": null
  }
}
```

### 4.1. Query param vắng mặt khác query param có chuỗi rỗng

Xét:

```text
GET /v1/orders
GET /v1/orders?pageSize=
GET /v1/orders?pageSize=0
GET /v1/orders?pageSize=20
GET /v1/orders?status=
GET /v1/orders?status
```

HTTP không tự quyết định những chuỗi truy vấn này phải cùng nghĩa. Server và framework có thể parse `?status` và `?status=` giống nhau; hợp đồng API cần định nghĩa **hành vi quan sát được**. Một lựa chọn rõ:

| Input | Quy tắc ví dụ |
| --- | --- |
| Không có `pageSize` | Dùng `20`. |
| `pageSize=20` | Dùng giá trị 20. |
| `pageSize=0` | Trả lỗi vì ngoài khoảng 1–100; **không** âm thầm dùng default. |
| `pageSize=` | Trả lỗi vì không phải số nguyên hợp lệ. |
| Không có `status` | Không áp bộ lọc trạng thái ngoài giới hạn quyền. |
| `status=` | Trả lỗi enum rỗng; không mặc nhiên bỏ qua bộ lọc. |

Nếu `sort` dùng ngày tạo mới nhất, vẫn cần xử lý **sắp xếp xác định** khi nhiều đơn có cùng `createdAt`, chẳng hạn thêm khóa ổn định. Default sắp xếp thay đổi có thể làm phân trang không ổn định và ảnh hưởng consumer, ngay cả khi schema response giữ nguyên.

### 4.2. Tham số lặp lại

```text
GET /v1/orders?pageSize=20&pageSize=100
```

Một số framework chọn giá trị đầu, chọn giá trị cuối hoặc trả danh sách. API nên **từ chối dạng lặp không hợp lệ** hoặc công bố rõ đây là tham số nhiều giá trị. Đừng để kẻ gọi lợi dụng chênh lệch cách parse giữa gateway và service để vượt giới hạn hay cache policy.

### 4.3. Không coi bỏ qua bộ lọc là bỏ qua phân quyền

Nếu người dùng không gửi `tenantId`, server không được tự hiểu “mọi tenant”. Một thiết kế an toàn có thể xác định tenant từ token/đối tượng đã xác thực, rồi áp bộ lọc dữ liệu bên trong. Nếu API hỗ trợ admin xem nhiều tenant, đó phải là **quyền riêng được kiểm tra**, không phải hậu quả của query param vắng mặt.

## 5. Giá trị mặc định trong header và content negotiation

Không chỉ body/query, **header không có mặt** cũng có ngữ nghĩa riêng. Ví dụ:

- Nếu request **không gửi `Accept`**, theo ngữ nghĩa HTTP, client chấp nhận các media type; server chọn representation theo khả năng và hợp đồng, không có nghĩa bắt buộc JSON chỉ vì API hiện thường trả JSON.
- Nếu request có body nhưng **không gửi `Content-Type`**, server cần quyết định có chấp nhận loại dữ liệu không xác định hay trả lỗi; không mặc nhiên parse JSON khi hợp đồng yêu cầu `application/json`.
- Nếu API tự đặt `X-Client-Locale` hoặc header tùy chọn khác, phải mô tả chuỗi nào là hợp lệ, default nào được áp dụng nếu không gửi và trường hợp header có giá trị rỗng.
- Nếu API hỗ trợ `If-Match` để cập nhật có điều kiện, **không gửi `If-Match`** không đồng nghĩa gửi một phiên bản mặc định. Nếu provider yêu cầu điều kiện cập nhật, có thể trả `428 Precondition Required` khi thiếu precondition theo chính sách.

### 5.1. Ví dụ locale có fallback theo thứ tự rõ

Giả sử API cần tạo thông báo:

1. Nếu request gửi locale hợp lệ và được phép dùng, ưu tiên giá trị đó.
2. Nếu không gửi, dùng locale đã lưu của người dùng trong phạm vi tài khoản xác thực.
3. Nếu người dùng chưa có cấu hình, dùng locale mặc định được hợp đồng công bố, ví dụ `vi-VN`.
4. Trả `effectiveLocale` trong kết quả hoặc metadata phù hợp.

Không nên coi header rỗng `X-Client-Locale:` tương đương không gửi nếu hợp đồng không nêu; và **không được dựa vào locale để mặc định đơn vị tiền, múi giờ hoặc thuế** nếu nghiệp vụ cần các giá trị đó độc lập.

## 6. Default trong POST tạo tài nguyên

Với `POST` tạo tài nguyên, việc bỏ qua một trường thường có thể dẫn tới **giá trị khởi tạo** do provider quyết định.

Ví dụ:

```http
POST /v1/shipment-requests HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: shipment-ord_8245-attempt-1

{
  "shipmentRequestId": "srq_8245_1",
  "orderId": "ord_8245",
  "packageWeightGrams": 850
}
```

Hợp đồng giả định:
- `serviceLevel` thiếu → `STANDARD`, vì API v1 chủ động định nghĩa vậy.
- `notifyRecipient` thiếu → `false`, tránh tự gửi thông báo.
- `pickupInstruction` thiếu → không có ghi chú nhận hàng.
- `destinationAddress` là trường bắt buộc trong phiên bản thực tế; ví dụ rút gọn giả định địa chỉ đã được lấy từ đơn hàng và **hệ thống có quyền lấy**, không được tự lấy địa chỉ ngẫu nhiên.
- `shipmentRequestId` là ID ý định do client cung cấp; có cơ chế idempotency theo hợp đồng.
- `tenantId` không lấy từ default “public”, mà từ ngữ cảnh xác thực đáng tin cậy.

Response:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/shipment-requests/srq_8245_1

{
  "shipmentRequestId": "srq_8245_1",
  "processingStatus": "PENDING",
  "effectiveRequest": {
    "serviceLevel": "STANDARD",
    "notifyRecipient": false,
    "packageWeightGrams": 850
  },
  "appliedDefaults": {
    "serviceLevel": "api-v1-default",
    "notifyRecipient": "api-v1-default"
  },
  "policyVersion": "shipment-defaults-v1"
}
```

`appliedDefaults` và `policyVersion` là trường **ứng dụng minh họa**, không phải trường HTTP chuẩn. Chúng hữu ích khi cần giải thích vì sao yêu cầu không gửi `serviceLevel` nhưng vận đơn cuối cùng vẫn dùng `STANDARD`.

**`202 Accepted` chỉ có nghĩa yêu cầu đã được chấp nhận xử lý theo hợp đồng; không có nghĩa vận đơn đã được tạo.** Khi xử lý bất đồng bộ, default nên được chốt/ghi nhận tại mốc được công bố để việc xử lý sau đó không bất ngờ đổi dịch vụ vì cấu hình vừa thay.

### 6.1. Giá trị khởi tạo khác giá trị của các lần cập nhật

Khi tạo tài nguyên, “không gửi” có thể nghĩa **provider chọn giá trị khởi tạo**. Khi sửa một tài nguyên đang có, “không gửi” thường có mục đích **không động đến trường đó**, nhất là với PATCH. Áp dụng default của POST vào PATCH có thể vô tình xóa cấu hình của người dùng.

## 7. PUT: thay thế representation không giống PATCH

`PUT` có ngữ nghĩa yêu cầu **tạo hoặc thay thế trạng thái tài nguyên đích bằng representation được gửi**, theo hợp đồng của resource. Vì vậy, nếu client dùng PUT mà bỏ qua một trường đang tồn tại, phải hiểu rõ **quy tắc thay thế và representation đầy đủ**.

Giả sử tài nguyên hiện tại:

```json
{
  "shipmentId": "shp_501",
  "serviceLevel": "EXPRESS",
  "notifyRecipient": true,
  "deliveryNote": "Gọi trước khi giao"
}
```

Client gửi:

```http
PUT /v1/shipments/shp_501/preferences HTTP/1.1
Content-Type: application/json
If-Match: "prefs-v7"

{
  "notifyRecipient": false
}
```

Có nhiều cách server có thể được thiết kế, nhưng **chỉ một cách được phép là hợp đồng đang công bố**:

- Nếu PUT yêu cầu **representation đầy đủ**, request thiếu `serviceLevel` và `deliveryNote` phải bị **từ chối**.
- Nếu representation cho phép bỏ qua trường tùy chọn khi **thay thế**, server phải định nghĩa trường cũ sẽ bị loại bỏ, về giá trị mặc định khởi tạo hay theo một trạng thái có chủ đích khác.
- Nếu server âm thầm **giữ nguyên mọi trường bị bỏ qua**, API đang có hành vi tương tự cập nhật từng phần, cần thiết kế lại để tránh gây hiểu nhầm về PUT.

**Không có quy tắc chung “PUT thiếu trường nào thì tự gán null”** áp dụng cho mọi API. Nhưng giả định “bỏ qua nghĩa giữ nguyên” khi dùng PUT rất nguy hiểm đối với consumer kỳ vọng thay thế toàn bộ.

### 7.1. Vì sao PUT có thể làm mất dữ liệu?

Client cũ chỉ biết các trường `serviceLevel` và `notifyRecipient`. Sau này provider thêm `deliveryNote`, một client mới đặt ghi chú rồi client cũ gửi PUT với representation không có `deliveryNote`. Nếu PUT thay thế toàn bộ, ghi chú có thể biến mất hoặc trở về default. Đây là một dạng **lost update do client cũ không hiểu trường mới**.

Các biện pháp:

- Dùng `PATCH` cho cập nhật từng phần khi phù hợp.
- Yêu cầu `PUT` đầy đủ, trả lỗi khi thiếu trường cần thiết.
- Dùng `ETag`/`If-Match` để tránh ghi đè bản mới không chủ ý.
- Version hóa schema và xây chiến lược chuyển đổi cho consumer cũ.
- Với tài nguyên có trường server-managed, tách rõ trường nào client được thay thế và trường nào do server quản lý.

## 8. PATCH: bỏ qua trường thường có nghĩa không thay đổi

`PATCH` diễn đạt **một tập thay đổi**, khác với thay thế representation toàn bộ. Nhưng ý nghĩa của `null` và giá trị rỗng phụ thuộc **định dạng tài liệu PATCH**.

Hai định dạng phổ biến cần phân biệt:

1. `application/merge-patch+json` — JSON Merge Patch, theo RFC 7396.
2. `application/json-patch+json` — JSON Patch, theo RFC 6902.

Chúng không thể được xem là một chỉ vì đều dùng method PATCH.

### 8.1. JSON Merge Patch: vắng mặt giữ nguyên, null loại bỏ thành viên

Trạng thái hiện tại:

```json
{
  "serviceLevel": "EXPRESS",
  "notifyRecipient": true,
  "deliveryNote": "Gọi trước khi giao"
}
```

Request Merge Patch:

```http
PATCH /v1/shipments/shp_501/preferences HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "prefs-v7"

{
  "notifyRecipient": false
}
```

Kết quả mong muốn của tài liệu patch theo ví dụ:

```json
{
  "serviceLevel": "EXPRESS",
  "notifyRecipient": false,
  "deliveryNote": "Gọi trước khi giao"
}
```

`serviceLevel` và `deliveryNote` **không xuất hiện trong patch**, nên không bị sửa. `false` **là giá trị được chủ động yêu cầu**, không được chuyển thành default `true`.

Nếu gửi:

```json
{ "deliveryNote": null }
```

theo ngữ nghĩa JSON Merge Patch, `null` dùng để **loại bỏ thành viên `deliveryNote`** khỏi đối tượng đích (trong trường hợp điển hình). Điều này **khác** việc đặt một thuộc tính thành giá trị JSON null nếu API cần giữ null như dữ liệu. Nếu muốn mô tả “đặt null thật” cho một trường hoặc có cấu trúc phức tạp, cần cân nhắc `JSON Patch` hay cơ chế khác được công bố.

### 8.2. JSON Patch: thao tác được liệt kê tường minh

Với `application/json-patch+json`, client cung cấp các thao tác như `add`, `replace`, `remove`, `test` trên đường dẫn JSON Pointer.

Ví dụ đặt Boolean về false và xóa ghi chú:

```http
PATCH /v1/shipments/shp_501/preferences HTTP/1.1
Content-Type: application/json-patch+json
If-Match: "prefs-v7"

[
  { "op": "replace", "path": "/notifyRecipient", "value": false },
  { "op": "remove", "path": "/deliveryNote" }
]
```

Ở đây không có sự nhập nhằng “`null` có nghĩa xóa hay đặt null”: hành động được xác định bằng `op`. Nếu muốn đặt một giá trị null và hợp đồng cho phép, có thể dùng thao tác như `replace` với `"value": null`, sau khi validation phù hợp.

JSON Patch có điều kiện về sự tồn tại của path, thứ tự thao tác và xử lý lỗi; các bên cần tuân theo tiêu chuẩn và chính sách atomicity của API. Không tự suy rằng mọi path không tồn tại đều được tạo.

### 8.3. Bảng so sánh nhanh

| Đầu vào | POST tạo | PUT thay thế | JSON Merge Patch | JSON Patch |
| --- | --- | --- | --- | --- |
| Trường không gửi | Có thể dùng default khởi tạo hoặc lỗi nếu required. | Phụ thuộc quy tắc representation thay thế; có nguy cơ xóa/reset. | Thường **giữ nguyên trường** không nhắc tới. | Không có thao tác thì không sửa. |
| Gửi `null` | Null hợp lệ, lỗi hoặc cách hiểu riêng theo schema tạo. | Null là một phần representation được gửi nếu schema cho phép. | **Loại bỏ thành viên** theo ngữ nghĩa merge patch. | Chỉ đổi nếu có thao tác xác định; có thể đặt null thật bằng `replace`. |
| Gửi `false`, `0`, `""` | Giá trị cụ thể phải được kiểm tra. | Là giá trị thay thế cụ thể nếu hợp lệ. | Là giá trị cập nhật cụ thể; **không** đồng nghĩa vắng mặt. | Giá trị cụ thể trong thao tác. |
| Mục đích điển hình | Khởi tạo/thực hiện thao tác. | Thay thế tài nguyên. | Cập nhật phần thay đổi bằng object. | Cập nhật bằng danh sách thao tác rõ ràng. |

**Lưu ý:** bảng này là định hướng theo ngữ nghĩa. Với `PATCH`, server có thể từ chối một thao tác xóa trường bắt buộc; “định dạng hỗ trợ remove” không có nghĩa nghiệp vụ cho xóa mọi trường.

## 9. Default trong API cập nhật cần xét trạng thái hiện tại

Giả sử một địa chỉ giao hàng có trường `countryCode = "VN"`. Khi client gửi PATCH chỉ đổi số nhà, không được áp default `countryCode = "VN"` **lần nữa** nếu điều đó có thể ghi đè giá trị đã có khác. Một quy tắc đáng tin cậy:

1. **Tìm tài nguyên hiện tại** theo ID và quyền.
2. **Giải mã và validate tài liệu cập nhật** theo loại PATCH.
3. **Áp các thay đổi được yêu cầu**, giữ nguyên các trường không thay đổi theo hợp đồng.
4. **Kiểm tra trạng thái kết quả** với bất biến nghiệp vụ.
5. **Ghi có điều kiện** để tránh mất cập nhật do cạnh tranh.
6. **Trả representation mới hoặc metadata** cho client, kèm ETag/version khi hỗ trợ.

### 9.1. Không thể dùng một câu “field optional” cho mọi operation

Một trường có thể:
- Bắt buộc khi tạo.
- Không cho sửa sau khi tạo.
- Tự sinh khi lưu dữ liệu.
- Có thể cập nhật khi chưa chốt đơn.
- Bị xóa bằng một thao tác riêng.
- Trả về trong response nhưng không được client gửi lên.

Nên có **schema cho create/update/response** hoặc ràng buộc tương đương, thay vì một model duy nhất làm tất cả. Đừng giả định “vì field tồn tại trong GET nên POST/PATCH phải nhận nó”.

## 10. Default tĩnh, phụ thuộc ngữ cảnh và phụ thuộc thời gian

| Kiểu default | Ví dụ | Cần lưu ý |
| --- | --- | --- |
| **Tĩnh theo phiên bản** | `pageSize = 20` cho API v1. | Thay đổi thành 50 là thay đổi hành vi quan sát được. |
| **Theo người dùng** | Locale lấy từ hồ sơ tài khoản. | Cần biết user nào được dùng và giá trị tại mốc nào. |
| **Theo tenant/đối tác** | `serviceLevel` lấy từ hợp đồng doanh nghiệp. | Kiểm tra quyền và version chính sách, không tin tenantId do client tùy ý gửi. |
| **Theo môi trường** | Kích thước batch mặc định khác môi trường dev. | Nếu ảnh hưởng hợp đồng production, phải công bố rõ và kiểm thử nhất quán. |
| **Theo thời gian** | `requestedAt` không gửi → thời điểm provider nhận/ghi. | Đồng hồ và điểm ghi nhận; lưu kết quả đã chốt. |
| **Suy ra từ trường khác** | `countryCode` dựa trên địa chỉ đã được xác minh. | Chỉ suy ra khi đủ dữ liệu; nếu mơ hồ thì yêu cầu người gọi làm rõ. |
| **Theo chính sách nghiệp vụ** | `priority` theo SLA đã đăng ký. | Cần audit/version và khả năng giải thích. |

### 10.1. Default động không thể coi là hằng số bất biến

Nếu `pickupDate` được chốt là “ngày làm việc tiếp theo” khi request được **tiếp nhận**, retry vào ngày khác có thể chọn một ngày mới nếu hệ thống áp dụng lại default. Điều đó làm hai lần gửi **cùng ý định** có kết quả khác nhau.

Giải pháp thường là:
- Định nghĩa **điểm chốt default** rõ: khi nhận request hợp lệ hoặc khi nghiệp vụ được chấp nhận.
- **Lưu giá trị đã chốt cùng ý định** (effective request) trước khi xử lý bất đồng bộ.
- Khi retry cùng idempotency key trong thời hạn hỗ trợ, trả lại kết quả/tiến trình tương ứng, **không tính lại default thành một ý định khác**.
- Cho phép tra cứu theo ID để phục hồi nếu HTTP response bị mất.

Không phải mọi default đều phải được snapshot như nhau; mức độ chốt và khả năng thay đổi cần theo **tác động nghiệp vụ** của trường.

### 10.2. Múi giờ là ví dụ dễ gây lỗi

Giả sử người dùng yêu cầu “đặt lịch giao lúc 09:00 ngày mai” nhưng không gửi timezone. Nếu backend lấy múi giờ máy chủ làm default, người dùng ở vùng khác có thể nhận lịch sai. Với **thời gian tuyệt đối quan trọng**, cần gửi timestamp có offset/UTC hoặc timezone theo IANA cộng quy tắc quy đổi/ambiguity; không tùy tiện đoán từ locale.

Đối với thời điểm do server ghi như `createdAt`, có thể chọn UTC theo hợp đồng. Nhưng **mặc định UTC cho một chuỗi giờ địa phương không có múi giờ** là một quyết định khác, có thể sai về nghiệp vụ.

## 11. Mặc định không được mở rộng quyền hoặc làm rò dữ liệu

Default có thể biến một API tưởng vô hại thành lỗi bảo mật:

| Thiết kế thiếu an toàn | Rủi ro | Phương án phù hợp |
| --- | --- | --- |
| Không có `tenantId` → truy mọi tenant. | Rò dữ liệu đa tenant. | Tenant scope lấy từ danh tính được xác thực, kiểm tra ở tầng dữ liệu. |
| Không có `includeSensitive` → `true`. | Trả PII ngoài nhu cầu. | Mặc định tối thiểu, kiểm tra scope riêng khi yêu cầu dữ liệu nhạy cảm. |
| Không có `notifyRecipient` → `true`. | Gửi thông báo ngoài dự kiến, lộ thông tin người nhận. | Mặc định `false` hoặc áp policy rõ và quyền phù hợp. |
| Không có `visibility` → `public`. | Tài nguyên mới lộ ra ngoài. | Mặc định quyền riêng tư theo yêu cầu nghiệp vụ và nguyên tắc ít quyền. |
| Không có `role` → `admin`. | Leo thang đặc quyền. | Từ chối hoặc chọn role tối thiểu có chủ đích. |
| Không có `pageSize` → không giới hạn. | DoS, chi phí lớn, vô tình trả quá nhiều dữ liệu. | Default có giới hạn và hard maximum. |
| Không có `currency` → tiền tệ dựa theo IP. | Thu tiền sai hoặc phụ thuộc dữ liệu suy đoán không đáng tin. | Yêu cầu chỉ định hoặc dùng giá trị nguồn có thẩm quyền. |
| Không có `status` filter → trả toàn bộ bản ghi kể cả bị ẩn. | Vượt quyền dữ liệu. | Bộ lọc bảo mật độc lập với filter người dùng. |

Đặc biệt, **giá trị mặc định về quyền** phải được thiết kế để tránh vô tình tăng phạm vi truy cập. Không tin `Origin`, header tự khai, client-supplied tenant ID hoặc việc không gửi field làm căn cứ cấp quyền.

### 11.1. Default và nguyên tắc least privilege

Nếu người gọi không yêu cầu một khả năng nhạy cảm, hệ thống nên có **cơ chế chấp thuận/quyền riêng** thay vì tự bật khả năng đó. Mặc định “an toàn” phụ thuộc nghiệp vụ cụ thể, nhưng một nguyên tắc ổn định là **không suy ra quyền cao hơn khi thiếu dữ liệu xác thực hoặc ủy quyền**.

## 12. Validation phải diễn ra trước hoặc sau default đúng chỗ

Không có một thứ tự pipeline duy nhất cho mọi API, nhưng nên tách:
1. **Parse cú pháp:** JSON hợp lệ, kiểu cơ bản và định dạng request.
2. **Kiểm tra sự hiện diện:** field required có mặt? Nullable hay không?
3. **Kiểm tra giá trị đã gửi:** kiểu, enum, range, độ dài, định dạng, quyền sử dụng.
4. **Áp default cho trường vắng mặt được phép**, theo policy và ngữ cảnh tin cậy.
5. **Kiểm tra bất biến trên trạng thái hiệu lực**: ví dụ dịch vụ đã chọn có hỗ trợ địa chỉ/khối lượng không?
6. **Ghi nhận effective request và policy** nếu cần bền vững, idempotency và audit.

Một số default có thể cần kiểm tra quyền/ngữ cảnh từ đầu; không nên coi các bước này là thứ tự cứng bất biến. Điểm cốt lõi là **không “chữa” một giá trị không hợp lệ bằng default nếu hợp đồng chỉ cho default khi vắng mặt**.

### 12.1. Ví dụ lỗi cần phân biệt

| Request | Hành vi theo hợp đồng `pageSize` mặc định 20, khoảng 1–100 |
| --- | --- |
| Không gửi `pageSize` | Chấp nhận, `effectivePageSize = 20`. |
| `pageSize=50` | Chấp nhận, `effectivePageSize = 50`. |
| `pageSize=0` | Lỗi range, không dùng mặc định. |
| `pageSize=500` | Lỗi range hoặc cap nếu **hợp đồng minh thị** cap; không được tự cắt ngầm. |
| `pageSize=abc` | Lỗi kiểu/dạng số nguyên. |
| `pageSize=` | Lỗi giá trị rỗng. |
| `pageSize=20&pageSize=30` | Lỗi tham số lặp nếu API không cho phép nhiều giá trị. |

Một default “tiện” không nên biến dữ liệu hỏng thành yêu cầu có kết quả bất ngờ.

### 12.2. HTTP response khi validation thất bại

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/invalid-field",
  "title": "Invalid request field",
  "status": 422,
  "code": "INVALID_SERVICE_LEVEL",
  "errors": [
    {
      "field": "serviceLevel",
      "reason": "Expected STANDARD, EXPRESS or SAME_DAY; null is not accepted."
    }
  ]
}
```

Đây là **schema lỗi minh họa**, sử dụng Problem Details và các trường mở rộng do API tự định nghĩa. Với JSON sai cú pháp, `400 Bad Request` thường phù hợp; với content type không được hỗ trợ, `415 Unsupported Media Type` có thể thích hợp. Không có ánh xạ duy nhất cho mọi lỗi validation; mã HTTP, mã lỗi ứng dụng và cách sửa phải được công bố nhất quán.

Không trả stack trace, chi tiết DB hoặc thông tin tenant khác trong body lỗi.

## 13. Ghi default vào schema OpenAPI/JSON Schema đúng ý nghĩa

Trong OpenAPI 3.1, có thể mô tả một request schema:

```yaml
openapi: 3.1.0
info:
  title: Shipment API
  version: 1.0.0
paths:
  /v1/shipment-requests:
    post:
      summary: Tiếp nhận yêu cầu tạo vận đơn
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required:
                - shipmentRequestId
                - orderId
                - packageWeightGrams
              properties:
                shipmentRequestId:
                  type: string
                orderId:
                  type: string
                packageWeightGrams:
                  type: integer
                  minimum: 1
                serviceLevel:
                  type: string
                  enum: [STANDARD, EXPRESS, SAME_DAY]
                  default: STANDARD
                  description: >-
                    Nếu trường vắng mặt khi tạo, áp STANDARD theo policy
                    của API v1. Giá trị null và chuỗi rỗng không hợp lệ.
                notifyRecipient:
                  type: boolean
                  default: false
                  description: >-
                    Nếu trường vắng mặt khi tạo, áp false.
              additionalProperties: false
      responses:
        "202":
          description: Yêu cầu đã được tiếp nhận để xử lý
        "422":
          description: Dữ liệu không hợp lệ theo hợp đồng
```

**Điểm quan trọng:** từ khóa `default` trong JSON Schema là **annotation** mô tả giá trị dự kiến; nó **không buộc validator tự thêm giá trị vào request**. Một số framework/generator có cơ chế áp default riêng, nhưng không được giả định mọi ngôn ngữ và thư viện đều hành xử giống nhau. Server vẫn phải **triển khai và kiểm thử** quy tắc default theo contract.

### 13.1. Schema required không tự liên quan đến null

`required` xác định **sự hiện diện** của khóa; `type` quyết định kiểu hợp lệ. Với ví dụ trên, `serviceLevel` không nằm trong `required` nên có thể vắng mặt; khi có mặt, giá trị phải là string thuộc enum, vì `null` không phải string trong schema. Nếu API muốn chấp nhận null, phải mô tả schema/logic rõ (ví dụ OpenAPI 3.1 dùng `type: [string, "null"]` khi phù hợp).

### 13.2. Không dùng một schema cho mọi ngữ cảnh cập nhật

Schema POST có `default: STANDARD` **không đồng nghĩa** schema Merge Patch cũng phải điền STANDARD khi trường vắng mặt. Nếu generator tự điền default vào object PATCH trước khi server xử lý, một patch chỉ sửa `deliveryNote` có thể vô tình chuyển một vận đơn EXPRESS thành STANDARD. Nên mô tả **request schema riêng cho POST, PUT và từng media type PATCH**, kèm chú thích về sự hiện diện và nullable.

### 13.3. Khi documentation ghi default nhưng implementation khác

Nếu OpenAPI ghi `pageSize default = 20` nhưng server thực tế dùng 100, consumer được codegen hoặc tài liệu hỗ trợ sẽ dựa vào thông tin sai. Contract test cần gửi request **không có tham số** và kiểm tra effective value. Chỉ xem schema không đủ để chứng minh hành vi đã triển khai.

## 14. Client-side default và server-side default khác trách nhiệm

Có hai nơi có thể gán giá trị:

- **Client-side default:** SDK hoặc giao diện tự thêm `serviceLevel: "STANDARD"` vào request trước khi gửi.
- **Server-side default:** client **không gửi**, server tự chọn giá trị theo hợp đồng.

Từ phía server, hai request không nhất thiết giống nhau khi chính sách tenant có thể khác:

```json
{ "orderId": "ord_8245" }
```

```json
{ "orderId": "ord_8245", "serviceLevel": "STANDARD" }
```

Nếu hợp đồng tenant hiện áp mặc định EXPRESS, request đầu có thể chọn EXPRESS; request thứ hai buộc STANDARD. Việc SDK tự điền STANDARD sẽ **ngăn server áp chính sách tenant**. Vì thế SDK chỉ nên tự thêm default khi **hợp đồng thực sự muốn client quyết định**, và consumer cần hiểu khác biệt giữa “để server chọn” với “chọn explicit”.

### 14.1. Cùng một request qua nhiều client phải có ngữ nghĩa ổn định

Một hệ thống Java gửi chuỗi rỗng khi người dùng bỏ trống; một ứng dụng web dùng `undefined` khiến JSON bỏ hẳn trường; một SDK khác gửi `null`. Nếu provider không chốt nghĩa, các client sẽ có kết quả khác nhau.

Cần bộ ví dụ về **wire-level request** cho từng trường hợp và thử nghiệm xuyên SDK/ngôn ngữ. Không nên chỉ kiểm thử object trong bộ nhớ trước khi serialize.

## 15. Dynamic default, idempotency và retry khi response bị mất

Giả sử API tạo yêu cầu giao hàng cho phép bỏ qua `pickupWindow`. Provider chọn “khung lấy hàng sớm nhất còn trống” **tại thời điểm tiếp nhận**.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Shipping API
    participant D as Kho trạng thái yêu cầu
    C->>A: POST với Idempotency-Key K, không có pickupWindow
    A->>A: Xác thực, validate, chọn cửa sổ hiệu lực
    A->>D: Ghi intent K + effectivePickupWindow + policyVersion
    D-->>A: Commit thành công
    A--xC: Response bị mất do đứt mạng
    C->>A: POST retry cùng ý định và K
    A->>D: Tra yêu cầu K đã ghi
    D-->>A: Trả intent/effective values đã chốt
    A-->>C: Trạng thái yêu cầu với cùng pickupWindow
```

Nếu server tính lại default khi retry, `pickupWindow` có thể đổi chỉ vì thời gian đã trôi. Điều này phá kỳ vọng **cùng ý định** của idempotency.

Một hợp đồng phù hợp có thể cam kết:

1. Default động được chọn và ghi **một lần** khi ý định nghiệp vụ được chấp nhận.
2. Cùng idempotency key, cùng chủ thể/phạm vi và cùng payload theo cách so sánh đã công bố sẽ trả trạng thái/kết quả đã có.
3. Khi cùng khóa nhưng payload khác, trả lỗi xung đột phù hợp.
4. Khóa có thời hạn lưu rõ ràng; sau thời hạn không đảm bảo tự nhận diện ý định cũ.
5. Có endpoint tra cứu theo ID bền vững để đối soát khi kết quả chưa rõ.

**Không có HTTP status 500/502/504 nào chứng minh thao tác chưa xảy ra.** Vì vậy client không nên tạo khóa idempotency mới mỗi lần retry POST có tác dụng phụ.

### 15.1. Omitted và explicit default có được coi là cùng payload?

Hai request:

```json
{ "orderId": "ord_8245" }
```

```json
{ "orderId": "ord_8245", "serviceLevel": "STANDARD" }
```

có thể cho **cùng giá trị hiệu lực** dưới một chính sách tĩnh, nhưng chưa chắc giống nhau về ý định: request đầu nhường quyền chọn cho server, request thứ hai chọn explicit. Provider phải quy định idempotency so sánh **raw request**, **normalized request** hay **effective request**. Không tự coi chúng tương đương trong mọi phiên bản hoặc tenant.

## 16. Default làm thay đổi phiên bản và tính tương thích

Đây là một điểm dễ bị bỏ qua: **giữ nguyên schema nhưng đổi default vẫn có thể là breaking change về hành vi**.

Ví dụ API v1 có:
- `serviceLevel` vắng mặt → `STANDARD`.
- Trong v2, phía cung cấp đổi thành `EXPRESS` để tăng chất lượng dịch vụ.

Consumer cũ đang bỏ qua trường này và dự toán phí STANDARD có thể bất ngờ phải trả phí EXPRESS. JSON request vẫn giống nhau, nhưng **hợp đồng nghiệp vụ đã đổi**.

### 16.1. Bảng đánh giá thay đổi

| Thay đổi | Tác động có thể xảy ra | Định hướng |
| --- | --- | --- |
| `pageSize` mặc định từ 20 thành 100 | Consumer tải nhiều dữ liệu hơn, tăng latency/bandwidth. | Version hóa hoặc thông báo và đánh giá tải/compatibility. |
| Sort mặc định từ mới nhất sang cũ nhất | Cursor/pagination và báo cáo đổi thứ tự. | Chốt sort ổn định, đánh giá tác động đến client. |
| `notifyRecipient` mặc định từ false sang true | Có thể phát thông báo ngoài ý muốn. | Cần chính sách opt-in/consent, migration thận trọng. |
| `serviceLevel` mặc định từ STANDARD sang EXPRESS | Chi phí và SLA thay đổi. | Phát hành version/policy rõ, không đổi âm thầm. |
| Thêm trường mới có default an toàn | Client cũ có thể tiếp tục hoạt động, nhưng phải kiểm thử. | Bảo đảm default không phá bất biến hoặc bảo mật. |
| Chuyển từ lỗi thiếu trường sang tự điền default | Trước đây client bị buộc khai báo; nay có thể tạo giá trị ngoài dự kiến. | Đánh giá thay đổi nghiệp vụ và thông báo. |
| `null` trước đây bị từ chối, nay nghĩa là xóa | Client cũ gửi null do lỗi có thể vô tình xóa. | Thay đổi contract có kiểm soát; kiểm thử consumer. |
| Framework tự thêm default vào PATCH | Trường không liên quan bị ghi đè. | Tách schema và pipeline create/update. |

### 16.2. Cách quản trị thay đổi

- Công bố **default policy** theo version API hoặc mã chính sách khi có ý nghĩa đối soát.
- Kiểm kê consumer đang bỏ qua trường nào và phụ thuộc hành vi hiện tại ra sao.
- Cân nhắc giữ default cũ ở phiên bản cũ, cho consumer **opt-in** vào policy mới.
- Lưu effective values của giao dịch lịch sử, không tái tính theo chính sách mới khi điều tra.
- Cập nhật tài liệu OpenAPI, SDK, ví dụ request/response và test.
- Quan sát tỷ lệ client bỏ qua trường để ước lượng tác động.

**Không phải mọi thay đổi default đều cần tăng phiên bản URL**, nhưng cần quyết định theo mức độ tương thích và cam kết đã công bố, không chỉ dựa vào cấu trúc schema có đổi hay không.

## 17. Quan sát và audit: làm sao biết default nào đã được dùng?

Nếu API chỉ lưu body gốc, đến lúc điều tra có thể không biết một giá trị do client chọn, do user profile, do tenant policy hay được tính từ môi trường.

Một hồ sơ có thể chứa:

| Dữ liệu | Mục đích |
| --- | --- |
| `requestId` | Truy vết từng cuộc trao đổi HTTP. |
| `businessRequestId` hoặc `shipmentRequestId` | Ghép các lần retry của cùng ý định. |
| **Danh sách trường vắng mặt** | Biết client đã không cung cấp trường nào (chỉ khi cần audit). |
| **Effective values** | Biết hệ thống thực sự chốt và dùng giá trị gì. |
| `defaultSource` | Hằng theo API, tenant policy, user preference hay suy từ trạng thái khác. |
| `policyVersion` | Giải thích khác biệt giữa hai thời điểm triển khai. |
| `resolvedAt` | Thời điểm default được chọn, nhất là giá trị động. |
| **Validation errors** | Biết giá trị nào bị từ chối thay vì tự đổi. |

Không phải tất cả metadata phải công khai trong response. Có thể giữ chi tiết bảo mật trong log/audit có quyền, trả những effective values và policy ID **cần cho consumer**. Tránh ghi access token, địa chỉ riêng tư hoặc đầy đủ dữ liệu nhạy cảm chỉ vì muốn có lịch sử default.

### 17.1. Metric hữu ích

- Tỷ lệ request **bỏ qua** từng trường quan trọng theo API version.
- Tỷ lệ áp default theo nguồn/chính sách.
- Lỗi validation do `null`, enum rỗng, query param rỗng hoặc sai kiểu.
- Tỷ lệ sử dụng lựa chọn mặc định sau khi đổi policy.
- Tác động tới latency, chi phí, retry và kết quả nghiệp vụ khi default thay đổi.

Metrics nên được tổng hợp theo chiều không làm tăng cardinality vô hạn hoặc rò rỉ dữ liệu người dùng.

## 18. Tình huống tích hợp: đặt lịch lấy hàng

**Bối cảnh:** Một nền tảng thương mại gửi yêu cầu lấy hàng cho đơn `ord_8245`. API có các trường:

| Trường | Trường hợp không gửi | Khi client gửi giá trị cụ thể |
| --- | --- | --- |
| `orderId` | **Lỗi** vì bắt buộc. | Phải là đơn tồn tại và có quyền sử dụng. |
| `serviceLevel` | Chọn `STANDARD` theo chính sách v1. | Chỉ nhận `STANDARD`, `EXPRESS`, `SAME_DAY`. |
| `notifyRecipient` | `false`. | `true`/`false` đều là chỉ dẫn có ý nghĩa. |
| `pickupWindow` | Chọn khung sớm nhất theo khả năng vận hành và snapshot tại mốc chấp nhận. | Phải là một khung hợp lệ theo ngày, khu vực và quyền. |
| `customerNote` | Không có ghi chú. | `""` có thể nghĩa xóa/không có ghi chú; `null` xử lý theo schema đã công bố. |
| `tenantId` | Lấy từ danh tính được xác thực, **không** cho dùng để mở rộng quyền. | Nếu API hỗ trợ chọn tenant, phải kiểm tra quyền riêng. |

### 18.1. Hành trình thành công

```mermaid
flowchart TD
    A[Client gửi request] --> B[Parse JSON và xác thực]
    B --> C{Trường required đã có?}
    C -- Không --> E[Lỗi validation theo schema]
    C -- Có --> D[Kiểm tra kiểu, quyền và phạm vi]
    D --> F{Giá trị đã gửi hợp lệ?}
    F -- Không --> E
    F -- Có --> G[Áp default cho trường vắng mặt được phép]
    G --> H[Kiểm tra bất biến trên effective request]
    H --> I{Đủ điều kiện xử lý?}
    I -- Không --> E
    I -- Có --> J[Ghi intent + effective values + policy version]
    J --> K[Trả 202 + ID tra cứu]
    K --> L[Worker xử lý theo effective values đã chốt]
```

Khi request bị timeout trước response, client cần dùng cùng ý định và khóa idempotency/đường tra cứu theo hợp đồng. Không làm lại default động cho cùng ý định chỉ vì client không nhận được 202.

### 18.2. Cập nhật sau khi tạo

Sau khi yêu cầu đã được ghi nhận, người dùng muốn đổi **chỉ** ghi chú và tắt thông báo. Nếu API hỗ trợ Merge Patch:

```http
PATCH /v1/shipment-requests/srq_8245_1 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "request-v3"

{
  "notifyRecipient": false,
  "customerNote": "Giao tại quầy lễ tân"
}
```

Theo ngữ nghĩa Merge Patch, `serviceLevel` và `pickupWindow` **không được tự áp default lại** vì chúng vắng mặt trong tài liệu cập nhật. Nếu việc sửa bị cấm sau khi vận đơn đã được xử lý, server phải trả lỗi trạng thái phù hợp; patch hợp lệ về JSON chưa bảo đảm hợp lệ nghiệp vụ.

## 19. Tiêu chí chấp nhận Given–When–Then

Những tiêu chí dưới đây diễn đạt **hành vi có thể quan sát** của API ví dụ, không áp đặt framework hay DB cụ thể.

### AC-01 — Trường vắng mặt dùng đúng default khi tạo

```gherkin
Given API v1 quy định serviceLevel mặc định STANDARD khi vắng mặt
And orderId và các trường bắt buộc được gửi hợp lệ
When client gửi POST tạo shipment request không có khóa serviceLevel
Then provider áp serviceLevel hiệu lực bằng STANDARD
And response hoặc API trạng thái cho phép consumer xác định giá trị đã chốt
And provider không hiểu việc vắng mặt là null hoặc lỗi bất ngờ
```

### AC-02 — Explicit false không bị đổi thành true

```gherkin
Given notifyRecipient mặc định false khi không gửi
When client gửi notifyRecipient bằng false
Then effective notifyRecipient vẫn là false
And hệ thống không dùng fallback truthy/falsy để thay false bằng một giá trị khác
```

### AC-03 — Explicit null bị từ chối nếu schema không cho phép

```gherkin
Given serviceLevel là string enum và không chấp nhận null
When client gửi serviceLevel bằng null
Then API trả lỗi validation theo contract
And không tự coi null là vắng mặt để áp STANDARD
And không ghi nhận ý định nghiệp vụ không hợp lệ
```

### AC-04 — Query param bằng zero không bị hiểu là vắng mặt

```gherkin
Given pageSize mặc định 20 nếu không gửi và hợp lệ trong khoảng 1 đến 100
When client gửi GET /v1/orders?pageSize=0
Then API trả lỗi range theo hợp đồng
And không tự thay bằng pageSize 20
```

### AC-05 — Merge Patch vắng mặt giữ nguyên trường khác

```gherkin
Given shipment preferences có serviceLevel EXPRESS và notifyRecipient true
When client gửi Merge Patch chỉ có notifyRecipient false
Then notifyRecipient trở thành false
And serviceLevel vẫn là EXPRESS
And provider không áp default STANDARD cho trường không có trong patch
```

### AC-06 — Merge Patch null loại bỏ thành viên theo định dạng

```gherkin
Given shipment preferences có deliveryNote là một chuỗi
And hợp đồng cho phép xóa deliveryNote
When client gửi JSON Merge Patch với deliveryNote bằng null
Then thành viên deliveryNote được loại bỏ theo ngữ nghĩa merge patch
And API không ngầm hiểu đây là chuỗi rỗng
```

### AC-07 — PUT không âm thầm giữ trường thiếu ngoài hợp đồng

```gherkin
Given PUT /v1/shipments/{id}/preferences yêu cầu representation đầy đủ
When client gửi PUT chỉ có notifyRecipient mà thiếu serviceLevel bắt buộc
Then API từ chối request không đủ representation
And không ghi đè hoặc reset những trường khác
```

### AC-08 — Default động ổn định qua retry cùng ý định

```gherkin
Given API đã tiếp nhận ý định K và chọn pickupWindow hiệu lực W1
And response HTTP đầu tiên bị mất trên mạng
When client gửi lại cùng payload và idempotency key K trong thời hạn hỗ trợ
Then hệ thống trả trạng thái của cùng ý định K
And pickupWindow vẫn là W1
And không chọn lại một cửa sổ W2 chỉ vì thời gian đã trôi
```

### AC-09 — Thiếu tenant không mở quyền truy cập

```gherkin
Given consumer được xác thực trong tenant A
When client gọi GET /v1/orders mà không có tenantId
Then API chỉ đọc tài nguyên trong phạm vi tenant A được cấp quyền
And không tự hiểu tenantId thiếu là tất cả tenant
```

### AC-10 — Đổi default được quản lý theo hợp đồng

```gherkin
Given consumer cũ sử dụng API v1 với default serviceLevel STANDARD
And provider phát hành một chính sách mới chọn EXPRESS cho consumer opt-in
When consumer cũ vẫn gửi request v1 không có serviceLevel
Then consumer cũ nhận hành vi STANDARD theo thời hạn tương thích đã cam kết
And consumer opt-in áp chính sách mới theo phiên bản đã công bố
```

### AC-11 — SDK không vô tình đổi ý định “để server chọn”

```gherkin
Given tenant có policy default serviceLevel EXPRESS
And consumer không chọn một serviceLevel tường minh
When SDK serialize yêu cầu tạo vận đơn
Then SDK giữ trường serviceLevel vắng mặt nếu hợp đồng giao quyền chọn cho server
And provider áp EXPRESS theo policy tenant
```

## 20. Bài thực hành: API hồ sơ học viên và cấp chứng chỉ

**Bối cảnh:** Một nền tảng học tập có `POST /v1/certificate-requests` để yêu cầu cấp chứng chỉ và `PATCH /v1/learners/{id}` để cập nhật hồ sơ. Dịch vụ cấp chứng chỉ xử lý bất đồng bộ. Một số trường có thể bỏ qua:

- `certificateLanguage`: nếu thiếu, dùng ngôn ngữ đã được học viên chọn và còn hợp lệ; nếu không có thì dùng `vi-VN`.
- `sendEmail`: nếu thiếu, mặc định `false` để tránh gửi email ngoài mong đợi.
- `completionAttemptId`: bắt buộc, định danh một lần hoàn thành hợp lệ.
- `displayName` trên hồ sơ: nếu PATCH không gửi, không đổi; nếu cần xóa phải theo media type và hợp đồng.
- `issuedAt`: do server ghi tại mốc cấp chứng chỉ thành công, không cho client tự ghi.
- `certificateTemplate`: nếu thiếu, chọn template theo khóa học/chính sách đã xác thực và ghi lại template version.

**Nhiệm vụ:**

1. Lập bảng presence matrix cho `certificateLanguage`, `sendEmail`, `completionAttemptId`, `displayName` khi vắng mặt, null, rỗng, `false` và giá trị hợp lệ.
2. Đề xuất JSON request và response có **effective language**, **effective template**, `policyVersion` và `issuanceRequestId`.
3. Viết sự khác nhau giữa POST tạo yêu cầu, PUT thay hồ sơ (nếu được hỗ trợ), JSON Merge Patch và JSON Patch.
4. Khi response `202` bị mất rồi client retry với cùng idempotency key, làm cách nào giữ được default language/template đã chốt?
5. Khi người dùng đổi ngôn ngữ hồ sơ sau lúc yêu cầu đã được tiếp nhận nhưng trước lúc sinh PDF, chứng chỉ lấy ngôn ngữ tại **thời điểm nào**? Đề xuất một quy tắc và lý do.
6. Khi client cũ không biết trường `sendEmail`, làm sao đảm bảo nâng phiên bản không vô tình bật gửi email?
7. Viết tiêu chí kiểm thử cho một case client gửi `sendEmail: false`, một case `certificateLanguage: null` và một case Merge Patch không chạm trường còn lại.
8. Chỉ rõ nguồn có thẩm quyền của tenant, ngôn ngữ hồ sơ, thời điểm phát hành và các quyền thao tác.

### 20.1. Gợi ý cách giải

Một request tối thiểu:

```http
POST /v1/certificate-requests HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: cert-completion-cmp_123

{
  "completionAttemptId": "cmp_123"
}
```

Provider có thể chốt và trả:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/certificate-requests/cerq_123

{
  "issuanceRequestId": "cerq_123",
  "processingStatus": "PENDING",
  "effectiveRequest": {
    "certificateLanguage": "vi-VN",
    "sendEmail": false,
    "certificateTemplate": "tpl_course_v4"
  },
  "defaultPolicyVersion": "certificate-defaults-v1"
}
```

Nếu học viên đổi ngôn ngữ sau khi provider đã tiếp nhận, một chính sách hợp lý là **giữ ngôn ngữ đã chốt tại lúc tiếp nhận**, để retry và worker cho kết quả ổn định. Nhưng nếu nghiệp vụ muốn phản ánh thay đổi mới nhất **tại lúc phát hành**, điều đó cũng có thể là một policy khác; phải được chốt công khai, lưu dấu vết và kiểm thử.

Không dùng `clientRequestId`, `idempotencyKey` hay `traceId` thay thế ID chứng chỉ đã cấp. Mỗi loại định danh có trách nhiệm riêng.

## 21. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Coi mọi field optional đều có default. | Client không biết trường nào sẽ được tự điền. | Ghi cụ thể “vắng mặt → ...” hoặc “vắng mặt → không có giá trị”. |
| Coi `null` là “không gửi”. | Xóa/đặt null/từ chối bị hiểu sai. | Tách presence và giá trị, xét đúng media type. |
| Dùng `x || default` cho Boolean, số và chuỗi. | `false`, `0`, `""` bị ghi đè. | Kiểm tra presence và giá trị hợp lệ rõ ràng. |
| Dùng `??` dù null có ý nghĩa riêng. | Null bị đổi thành default không mong muốn. | Phân biệt null với omitted bằng kiểm tra khóa. |
| Dùng default POST cho PATCH. | Cập nhật một trường làm reset trường khác. | Tách schema/mapping create và partial update. |
| Hiểu PUT thiếu trường luôn giữ nguyên. | Ghi đè mất dữ liệu khi thay thế representation. | Chốt hợp đồng PUT đầy đủ và dùng PATCH cho thay đổi từng phần. |
| Hiểu JSON Merge Patch null là “đặt null” trong mọi trường hợp. | Vô tình xóa thành viên. | Theo RFC 7396; dùng JSON Patch nếu cần đặt null thật. |
| Query param `pageSize=0` được lặng lẽ đổi thành 20. | Client khó phát hiện lỗi input. | Chỉ dùng default khi thực sự thiếu; invalid → validation error. |
| Không gửi tenant ID → xem mọi tenant. | Rò dữ liệu đa tenant. | Tenant từ ngữ cảnh xác thực, kiểm soát quyền độc lập. |
| Locale dùng làm mặc định currency/timezone. | Sai lịch giao hoặc số tiền. | Mỗi đại lượng có nguồn dữ liệu và quy tắc riêng. |
| SDK tự điền default dù server chịu trách nhiệm. | Tenant policy bị bỏ qua, client mất khả năng “để server chọn”. | Tài liệu hóa bên quyết định default. |
| Đổi default mà không đổi schema rồi coi là tương thích. | Chi phí, kết quả, phân trang và UI thay đổi bất ngờ. | Đánh giá breaking behavior, version/policy phù hợp. |
| Tính lại default động ở mỗi lần retry. | Cùng ý định nhưng kết quả khác, khó đối soát. | Snapshot effective values khi tiếp nhận. |
| OpenAPI ghi `default` rồi cho rằng validator tự điền. | Tài liệu và hành vi runtime không khớp. | Triển khai default có chủ đích và test end-to-end. |
| Đã có ETag thì không cần quy tắc omitted. | Tránh được một số lost update nhưng vẫn có thể reset trường sai. | Dùng ETag kết hợp semantics của PUT/PATCH. |
| Không trả effective values khi default ảnh hưởng tiền/quyền/dịch vụ. | Consumer không biết thực tế hệ thống đã chọn gì. | Trả giá trị hiệu lực hoặc đường tra cứu/audit thích hợp. |

## 22. Checklist trước khi công bố default của API

- [ ] Mỗi trường có mô tả **bắt buộc hay tùy chọn theo từng operation**.
- [ ] Phân biệt absent, null, empty string, zero, false, empty array/object và giá trị hợp lệ.
- [ ] Có quy tắc default rõ **điều kiện kích hoạt**, không chỉ ghi một giá trị mẫu.
- [ ] Đã chỉ rõ bên áp default: server, SDK, tenant policy hay user preference.
- [ ] Biết default là tĩnh, động, theo ngữ cảnh hay suy ra từ dữ liệu khác.
- [ ] Default quan trọng có **mốc chốt** và được ghi cùng trạng thái nghiệp vụ.
- [ ] Với GET/query, xử lý query param rỗng, 0, sai kiểu, trùng lặp và phân trang có giới hạn.
- [ ] Với header, không nhầm thiếu `Accept`, `Content-Type` hoặc `If-Match` với một giá trị mặc định tùy tiện.
- [ ] Với POST, phân biệt trường được tự khởi tạo, trường bắt buộc và trường do server quản lý.
- [ ] Với PUT, xác định quy tắc representation đầy đủ/thay thế và rủi ro mất trường.
- [ ] Với PATCH, chốt đúng media type và ý nghĩa omitted/null; không áp default tạo mới vào patch.
- [ ] Default không nâng quyền, không mở dữ liệu nhạy cảm hoặc phạm vi tenant.
- [ ] Validation phân biệt missing với invalid; không âm thầm thay dữ liệu hỏng bằng default.
- [ ] OpenAPI/schema và runtime khớp; không giả định annotation `default` tự thực thi.
- [ ] SDK và backend thống nhất ý nghĩa **để server chọn** với **client chọn explicit**.
- [ ] Idempotency/retry không làm default động đổi khi cùng ý định đã được ghi nhận.
- [ ] Response hoặc API trạng thái cho biết effective values quan trọng và policy/version khi cần.
- [ ] Đã kiểm thử false/0/""/null/omitted, các giá trị biên và cập nhật cạnh tranh.
- [ ] Thay đổi default được đánh giá như **thay đổi hợp đồng**, kể cả khi JSON schema không đổi.
- [ ] Có metric/audit phù hợp để điều tra default sai mà không ghi lộ dữ liệu cá nhân.
- [ ] Có Given–When–Then cho tạo, truy vấn, PUT, PATCH, bảo mật, retry và tương thích consumer cũ.

**Ghi nhớ:** trong thiết kế API, **không gửi một tham số** không đồng nghĩa **gửi giá trị rỗng**, và cũng không đồng nghĩa “server luôn dùng một giá trị mặc định”. Ý nghĩa của sự vắng mặt phụ thuộc **loại thao tác, vị trí tham số, media type, trạng thái tài nguyên và hợp đồng nghiệp vụ**. Một API đáng tin cậy phải quy định **khi nào dùng default, ai quyết định, giá trị hiệu lực được chốt và kiểm chứng ra sao**; đồng thời tránh ghi đè ngoài ý muốn, mở rộng quyền, retry ra kết quả khác và thay đổi hành vi không tương thích giữa các hệ thống tích hợp.
