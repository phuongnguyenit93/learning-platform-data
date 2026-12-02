# Quy ước đặt tên trường và giữ nhất quán trong toàn bộ API

## 1. Tên trường là một phần của hợp đồng, không chỉ là sở thích viết code

Hai hệ thống có thể hiểu cùng một ý nghĩa nghiệp vụ nhưng vẫn tích hợp lỗi chỉ vì dùng những tên trường khác nhau. Ví dụ, hệ thống A gửi:

~~~json
{
  "orderId": "ord_42",
  "customerId": "cus_8",
  "createdAt": "2026-11-27T09:00:00Z"
}
~~~

Trong khi hệ thống B chờ:

~~~json
{
  "order_id": "ord_42",
  "customer_id": "cus_8",
  "created_at": "2026-11-27T09:00:00Z"
}
~~~

Với con người, hai object này khá dễ đối chiếu. Nhưng với JSON và nhiều thư viện deserialize, **orderId** và **order_id** là **hai tên thuộc tính khác nhau**. Nếu phía B chỉ chờ **order_id** thì giá trị **orderId** từ A không tự được gán vào trường đó.

Rủi ro còn lớn hơn khi một API dùng nhiều kiểu đặt tên trong cùng hợp đồng:

~~~json
{
  "OrderID": "ord_42",
  "customer_id": "cus_8",
  "createdAt": "2026-11-27T09:00:00Z",
  "TotalAmount": 125000,
  "currency_code": "VND"
}
~~~

Client phải ghi nhớ ngoại lệ cho từng trường. SDK có thể sinh ra các tên property khác nhau; người bảo trì dễ phát sinh bug khi thêm endpoint; đối tác có thể gửi sai key mà không nhận ra. Tệ hơn, **TotalAmount** chưa nói đó là tiền gì, đơn vị đồng hay xu, số nguyên hay số thập phân.

Trong chương **Biểu diễn dữ liệu và hợp đồng schema** thuộc **INTEGRATION_API_FUNDAMENTALS**, đặt tên trường cần được xem là một quyết định **thiết kế hợp đồng giao tiếp giữa các hệ thống**. Quyết định này liên quan trực tiếp tới mô hình request-response, HTTP, dữ liệu trao đổi, lỗi, phiên bản, khả năng tương thích, bảo mật và hiệu năng vận hành.

**Sau bài học, người học cần có khả năng:**

1. Lựa chọn quy ước đặt tên cho JSON, URI, query parameter và HTTP header mà không trộn lẫn quy tắc của từng lớp.
2. Định nghĩa tên dựa vào **ngữ nghĩa nghiệp vụ**, kiểu dữ liệu, đơn vị, mối quan hệ và phạm vi định danh.
3. Giữ nhất quán cùng một khái niệm qua request, response, danh sách, bộ lọc, sự kiện và tài liệu schema.
4. Dùng OpenAPI/JSON Schema, công cụ serialize và contract test để phát hiện tên trường sai.
5. Đánh giá một việc đổi tên là thay đổi tương thích hay **breaking change** và lập kế hoạch chuyển đổi có kiểm soát.

> **Nguyên tắc trung tâm:** Một tên trường tốt phải **ổn định, nhất quán, có thể hiểu đúng và phản ánh chính xác ý nghĩa dữ liệu**. Chọn camelCase hay snake_case là cần thiết, nhưng chỉ giải quyết một phần nhỏ của bài toán.

## 2. Những điều JSON bảo đảm và những điều JSON không quyết định

### 2.1. Tên thuộc tính JSON là chuỗi và có phân biệt ký tự

Trong JSON object, tên member là các chuỗi. Những key sau **không phải một key chung**:

~~~json
{
  "orderId": "A",
  "OrderId": "B",
  "order_id": "C",
  "orderID": "D"
}
~~~

Dù giá trị ở ví dụ khác nhau chỉ để minh họa, các tên này độc lập về mặt cú pháp JSON. JSON không tự có quy tắc chuẩn hóa tên từ **OrderId** sang **orderId**. Những thư viện có chế độ map tên không phân biệt hoa/thường hay tự chuyển snake_case là **tính năng của thư viện/cấu hình**, không phải ngữ nghĩa mặc định của JSON.

**JSON không bắt buộc camelCase, snake_case hay PascalCase.** Do đó, nhóm API phải tự công bố quy ước và tuân theo nó.

### 2.2. Tránh các member name trùng hệt nhau

Một payload như sau không nên được coi là hợp đồng hợp lệ:

~~~text
{
  "orderId": "ord_42",
  "orderId": "ord_43"
}
~~~

Trong chuẩn JSON, tên member của object **SHOULD** là duy nhất; khi trùng nhau, các implementation có thể xử lý khác nhau: chỉ lấy giá trị cuối, giá trị đầu, báo lỗi hoặc giữ nhiều cặp. Kết quả tích hợp vì thế không đáng tin.

**Chính sách khuyến nghị:** Không tạo JSON có key trùng; nếu parser hỗ trợ phát hiện trùng key, cân nhắc từ chối request mơ hồ trước khi xử lý nghiệp vụ. Điều này đặc biệt quan trọng với các trường như **amount**, **role**, **isAdmin**, **tenantId** hoặc **id** vì các lớp gateway và backend có thể đọc ra giá trị khác nhau.

### 2.3. Thứ tự field không định nghĩa ý nghĩa nghiệp vụ

Hai object sau có cùng cặp tên–giá trị về mặt dữ liệu:

~~~json
{"id":"ord_42","status":"PAID"}
~~~

~~~json
{"status":"PAID","id":"ord_42"}
~~~

Không thiết kế client dựa vào việc **id luôn xuất hiện trước status**. Theo mô hình JSON, object là tập các cặp tên–giá trị không có thứ tự ngữ nghĩa bắt buộc; thư viện serialize có thể thay đổi thứ tự xuất hiện.

Nếu thông điệp cần thứ tự, dùng **array** hoặc một cấu trúc có ràng buộc thứ tự rõ ràng. Không sử dụng thứ tự property làm cách xác định schema hoặc version.

## 3. Chọn một quy ước theo từng bề mặt hợp đồng

Một hệ thống có thể dùng quy ước khác nhau **giữa các lớp** mà vẫn nhất quán. Điều cần tránh là trộn nhiều quy ước vô tình trong **cùng một lớp**.

Bảng sau là **một bộ quy ước thiết kế ví dụ**, không phải quy định bắt buộc của HTTP/JSON:

| Bề mặt | Quy ước ví dụ | Mẫu nên dùng | Điều cần lưu ý |
| --- | --- | --- | --- |
| **JSON property** | lowerCamelCase | **orderId**, **createdAt**, **totalMinorUnits** | Dùng một quy tắc xuyên mọi object JSON |
| **Query parameter** | lowerCamelCase | **pageSize**, **createdFrom**, **sortBy** | Phân biệt tên query với path; công bố cách parse |
| **Path resource** | Danh từ, thường dùng số nhiều; kebab-case khi nhiều từ | **/order-items**, **/payment-methods** | URI không phải JSON property; cố định cấu trúc và ký tự |
| **Path parameter** trong OpenAPI | lowerCamelCase | **{orderId}**, **{customerId}** | Tên placeholder là một phần tài liệu/công cụ; vị trí URI mới quyết định đường dẫn |
| **HTTP header** | Tên trường chuẩn hoặc tên được công bố | **Content-Type**, **Idempotency-Key**, **traceparent** | Tên HTTP header **không phân biệt hoa/thường**; không áp quy tắc JSON vào tên chuẩn |
| **Enum value** dạng string | Một kiểu duy nhất theo domain | **PENDING**, **PAID**, **CANCELLED** | Giá trị enum trên wire có phân biệt hoa/thường và ảnh hưởng tương thích |
| **Problem Details extension** | lowerCamelCase | **requestId**, **errors**, **fieldPath** | Thành phần chuẩn vẫn giữ tên chuẩn như **type**, **title** |
| **Database column** | Có thể snake_case nội bộ | **created_at**, **order_id** | Không cần bắt DB dùng trùng tên JSON; phải có mapping rõ |

Nếu tổ chức đã dùng **snake_case nhất quán trên wire**, không cần đổi sang camelCase chỉ vì ví dụ trong bài dùng camelCase. Hãy chọn quy ước phù hợp hệ sinh thái hiện tại, tài liệu hóa và duy trì.

### 3.1. Không đổi tên chỉ để giống ngôn ngữ lập trình

Một Java service có property **externalOrderId** và một Python worker có biến **external_order_id**. Hai biến có thể cùng biểu diễn field JSON **externalOrderId** trên wire nếu serializer được cấu hình rõ ràng.

Không để naming policy mặc định của từng thư viện quyết định public contract. **Wire name** là hợp đồng công khai; **code property** và **DB column** là chi tiết triển khai có thể khác.

### 3.2. Acronym phải có quy tắc cụ thể

Các tên dễ không nhất quán:

~~~text
userID       vs userId
HTTPStatus   vs httpStatus
APIKey       vs apiKey
URL          vs url
SKU          vs sku
~~~

Nếu chọn lowerCamelCase, một chính sách có thể là:

- **userId**, **orderId**, **externalOrderId**.
- **httpStatus**, **apiKey**, **callbackUrl**.
- **sku**, **skuId** nếu đó thực sự là một định danh khác với mã SKU.

Đây chỉ là **quy tắc của dự án**, không phải chuẩn JSON. Quan trọng là các tên được ghi trong từ điển dữ liệu, code generator và linter đều thống nhất. Đừng tạo cả **userID** và **userId** trong cùng API để diễn đạt cùng một khái niệm.

## 4. Bắt đầu bằng từ điển nghiệp vụ, không bắt đầu bằng chữ hoa/chữ thường

Casing không sửa được những tên **mơ hồ về nghĩa**.

Ví dụ một hệ thống đơn hàng sử dụng ba tên sau:

~~~text
total
amount
price
~~~

Nếu không giải thích, client không biết **total** có bao gồm thuế/giảm giá hay không, **amount** tính bằng đơn vị gì, **price** là đơn giá hay tổng giá.

Trước khi khóa schema, nên lập một **từ điển dữ liệu dùng chung**:

| Khái niệm | Tên trên wire | Kiểu/định dạng | Ý nghĩa và phạm vi |
| --- | --- | --- | --- |
| Định danh đơn nội bộ dịch vụ | **id** trong object Order | string | Định danh opaque do Order API cấp |
| Mã đơn của đối tác | **externalOrderId** | string | Được đối tác cấp; duy nhất trong phạm vi tenant theo hợp đồng |
| Định danh khách hàng | **customerId** | string | Tham chiếu đến customer thuộc phạm vi được phép |
| Trạng thái đơn | **status** | enum string | Tập trạng thái đã công bố |
| Tổng tiền theo đơn vị nhỏ nhất | **totalMinorUnits** | decimal-integer string | Số đơn vị tiền nhỏ nhất theo currency, không phải số thực |
| Đơn vị tiền | **currency** | string | Mã tiền theo quy tắc công bố, ví dụ **VND** |
| Thời điểm tạo | **createdAt** | RFC 3339 date-time string | Thời điểm hệ thống tạo bản ghi |
| Thời điểm cập nhật | **updatedAt** | RFC 3339 date-time string | Thời điểm bản ghi được cập nhật theo chính sách |
| Số dòng hàng | **itemCount** | nonnegative integer | Số phần tử/dòng nghiệp vụ được định nghĩa, không mặc định luôn bằng độ dài mảng trả về nếu có phân trang |
| Danh sách dòng hàng | **items** | array | Các dòng hàng nằm trong biểu diễn đơn |

Từ điển không chỉ ghi tên và kiểu. Nó còn phải nói **nguồn sự thật**, **tính bắt buộc**, **null/missing**, **đơn vị**, **khả năng ghi/sửa**, **bảo mật**, **giới hạn** và **vòng đời phiên bản** khi cần.

### 4.1. Tránh đồng âm khác nghĩa giữa các dịch vụ

Trong Order API, **status** có thể là **PAID**. Trong Export Job API, **status** hoặc **state** có thể là **RUNNING**. Việc hai object khác domain có cùng tên **status** không tự gây sai; điều nguy hiểm là hai nơi cùng nói về *trạng thái đơn* nhưng một nơi dùng **orderState**, nơi khác dùng **status** với tập giá trị hoặc ý nghĩa không khớp.

Một quy tắc hữu ích:

> **Cùng domain + cùng khái niệm + cùng biểu diễn → cùng tên.** Khác domain hoặc khác ngữ nghĩa → đặt tên đủ rõ để tránh giả định sai.

## 5. Tên định danh: id, orderId, externalOrderId và tham chiếu

### 5.1. Khi nào dùng id, khi nào dùng tên có ngữ cảnh?

Ở **bên trong object Order**, field **id** thường đã có đủ ngữ cảnh:

~~~json
{
  "id": "ord_42",
  "customerId": "cus_8",
  "externalOrderId": "partner-a-2026-001"
}
~~~

Trong một event hoặc object chứa nhiều loại ID, dùng tên có ngữ cảnh rõ:

~~~json
{
  "eventId": "evt_900",
  "orderId": "ord_42",
  "customerId": "cus_8"
}
~~~

Nếu event dùng ba field **id**, **id2**, **reference**, bên nhận sẽ khó biết mối quan hệ giữa các thực thể.

**Không bắt buộc mọi object root phải dùng field id**. Một hệ thống có thể quy định field **orderId** ngay trong Order. Điều quan trọng là chọn **một quy tắc cho cùng loại tài nguyên**, áp dụng nhất quán qua GET, POST response, event và docs.

### 5.2. ID là opaque string nếu hợp đồng xác định vậy

Một ID như:

~~~json
{
  "orderId": "00000012345678901234"
}
~~~

không nên bị tự ép thành số. Việc ép số có thể bỏ mất số 0 đầu hoặc gây mất chính xác trên JavaScript Number nếu giá trị rất lớn.

Nếu hợp đồng công bố **string**, client phải bảo toàn chính xác chuỗi, kể cả chữ hoa/thường, dấu gạch hoặc số 0 đầu nếu hợp lệ. Không suy luận rằng hai ID có cùng phần số sẽ trỏ tới cùng tài nguyên.

### 5.3. Phạm vi duy nhất phải được ghi rõ

Các trường sau có thể hoàn toàn hợp lệ khi có các phạm vi khác nhau:

- **id** là duy nhất trong hệ thống Order API.
- **externalOrderId** chỉ duy nhất theo **tenantId + partnerId**.
- **sku** là mã hàng trong một catalog/tenant.
- **operationId** nhận diện một ý định xử lý, không nhất thiết bằng ID tài nguyên được tạo.

Tên trường không tự bảo đảm duy nhất. Hợp đồng phải ghi phạm vi uniqueness và xử lý xung đột **409 Conflict** hoặc kết quả idempotent khi phát lại cùng ý định.

### 5.4. Tránh tên có ý nghĩa không thống nhất

~~~text
customer         <-- Object hay ID?
customerKey      <-- Khóa nào? Có phải khóa bảo mật?
customerCode     <-- Mã nghiệp vụ hay định danh kỹ thuật?
customerUuid     <-- Bắt buộc UUID hay chỉ là tên cũ?
customerId       <-- Tham chiếu định danh khách hàng (rõ hơn trong nhiều trường hợp)
~~~

Nếu **customer** chứa object lồng nhau, tên **customer** có thể phù hợp. Nếu chứa string ID, dùng **customerId** giúp schema dễ hiểu. Đừng gắn hậu tố kỹ thuật **Uuid** nếu contract không muốn ràng buộc định dạng UUID trong tương lai.

## 6. Tên boolean: mô tả điều kiện đúng/sai một cách kiểm thử được

Một cờ boolean nên trả lời một câu hỏi xác định.

| Tên thiếu rõ ràng | Tên rõ hơn theo ngữ nghĩa | Câu hỏi |
| --- | --- | --- |
| **active** | **isActive** hoặc **active** theo một quy ước duy nhất | Tài nguyên đang hoạt động? |
| **deleted** | **isDeleted** | Đã bị đánh dấu xóa? |
| **permission** | **canCancel** hoặc một mô hình quyền rõ ràng | Người gọi hiện có quyền hủy? |
| **items** khi chỉ chứa boolean | **hasItems** | Có dòng hàng nào không? |
| **default** | **isDefault** | Đây là phương thức mặc định? |

Có hai phong cách hợp lý: **isActive** hoặc **active**. Không nhất thiết phải thêm **is** cho mọi boolean. Nhưng nếu dự án đã chọn **isX/hasX/canX** để thể hiện mệnh đề boolean, cần dùng thống nhất.

### 6.1. Tránh phủ định kép

Các tên như **isNotDisabled**, **noAccess**, **disableAutoCancel** dễ làm client hiểu sai giá trị **false**.

Ví dụ:

~~~json
{
  "isNotDisabled": false
}
~~~

Giá trị này đòi hỏi suy luận “không phải không bị vô hiệu hóa”. Nên cân nhắc **isEnabled** hoặc **isDisabled** với ý nghĩa thật rõ. Nếu hai trạng thái không phải phủ định nhau hoàn toàn (ví dụ **PENDING**, **SUSPENDED**, **DELETED**), có thể dùng enum **status** thay vì nhiều cờ mâu thuẫn.

### 6.2. Boolean không thay thế mô hình trạng thái phức tạp

~~~json
{
  "isPaid": true,
  "isCancelled": true,
  "isRefunded": false
}
~~~

Các cờ không nhất thiết sai, nhưng câu hỏi “đơn đang ở trạng thái nào?” sẽ khó trả lời nếu chúng không có bất biến nghiệp vụ. Một enum **status** cùng các sự kiện/thuộc tính bổ sung có thể rõ hơn. Không tự gộp các trạng thái độc lập thành một enum duy nhất nếu nghiệp vụ cho phép nhiều trạng thái song song.

## 7. Tên thời gian: phân biệt thời điểm, ngày, khoảng thời gian và thời lượng

Các tên **date**, **time**, **timestamp**, **created**, **duration** chưa đủ nếu không xác định kiểu giá trị.

| Ý nghĩa | Tên đề xuất theo quy ước ví dụ | Biểu diễn |
| --- | --- | --- |
| Thời điểm tạo | **createdAt** | RFC 3339 date-time, có offset hoặc UTC |
| Thời điểm cập nhật | **updatedAt** | RFC 3339 date-time |
| Thời điểm thanh toán | **paidAt** | RFC 3339 date-time hoặc null/omitted theo contract |
| Ngày giao theo lịch | **deliveryDate** | Ngày địa phương **YYYY-MM-DD** |
| Thời điểm bắt đầu khoảng lọc | **createdFrom** | RFC 3339 date-time |
| Thời điểm kết thúc khoảng lọc | **createdTo** | RFC 3339 date-time |
| Thời lượng chờ tính bằng mili-giây | **timeoutMs** | Số nguyên không âm |
| Thời lượng job chạy | **durationMs** | Số nguyên không âm |
| Múi giờ vận hành | **timeZone** | Quy ước nhận diện múi giờ, ví dụ **Asia/Ho_Chi_Minh** |

### 7.1. Hậu tố At chỉ nên dùng cho thời điểm

~~~json
{
  "createdAt": "2026-11-27T09:15:00Z",
  "deliveryDate": "2026-11-30",
  "timeoutMs": 5000
}
~~~

**createdAt** là một thời điểm xác định; **deliveryDate** là ngày theo lịch, chưa có giờ hay múi giờ; **timeoutMs** là độ dài khoảng thời gian, không phải thời điểm.

Không đặt **deliveryDateAt** hoặc **createdDuration** nếu không có ý nghĩa. Không dùng **createdAt** với giá trị số Unix epoch mà không công bố kiểu/đơn vị, vì client có thể hiểu giây thành mili-giây.

### 7.2. Tên không thay thế định dạng và timezone

~~~json
{
  "createdAt": "2026-11-27T09:15:00Z"
}
~~~

Tên **createdAt** không tự buộc mọi client hiểu timezone. Hợp đồng phải chỉ rõ:

- Chuỗi timestamp theo RFC 3339 hay một dạng cụ thể khác.
- Có bắt buộc offset/timezone hay thống nhất UTC không.
- Độ chính xác phần giây và cách làm tròn.
- Thứ tự và ranh giới khoảng lọc, ví dụ **createdAt >= from** và **createdAt < to**.

Ví dụ lưu sự kiện ở UTC nhưng hiển thị ngày giao theo múi giờ địa phương. Nếu API dùng cùng tên **date** cho cả hai, lỗi lệch ngày dễ xảy ra vào thời điểm gần nửa đêm hoặc khi đổi múi giờ.

### 7.3. Cặp từ from/to hay start/end?

Chọn một cặp có nghĩa rõ. Ví dụ API dùng **createdFrom** và **createdTo** với quy tắc:

~~~text
createdFrom <= createdAt < createdTo
~~~

Các tên **from** và **to** không tự chỉ rõ cận bao gồm hay loại trừ. Hợp đồng cần ghi ranh giới; nếu một API dùng **startAt/endAt** trong body nhưng **fromDate/toDate** trong query, phải giải thích quan hệ hoặc cân nhắc thống nhất.

## 8. Tên tiền và số lượng: làm rõ đơn vị, kiểu và độ chính xác

Đặt tên **amount** hoặc **price** thường là chưa đủ để tránh lỗi tài chính.

### 8.1. Một số tiền phải có đơn vị và semantics

Ví dụ:

~~~json
{
  "currency": "VND",
  "totalMinorUnits": "125000",
  "taxMinorUnits": "10000",
  "discountMinorUnits": "5000"
}
~~~

Các giá trị **totalMinorUnits**, **taxMinorUnits** và **discountMinorUnits** dùng **chuỗi số nguyên thập phân** trong hợp đồng ví dụ để bảo toàn độ chính xác khi một hệ thống sử dụng runtime có giới hạn số nguyên JSON. Cần công bố thêm cách xác định đơn vị nhỏ nhất theo **currency**, ý nghĩa từng tổng, dấu âm có hợp lệ không và trường nào đã tính thuế/giảm giá.

Không gắn hậu tố **MinorUnits** rồi cho rằng tất cả loại tiền có cùng số chữ số phần thập phân. Quy tắc đơn vị tùy loại tiền và hợp đồng; dữ liệu thực cần được kiểm chứng.

### 8.2. Nếu dùng số thập phân, tên và schema phải nêu rõ

Một hợp đồng khác có thể dùng:

~~~json
{
  "currency": "USD",
  "amountDecimal": "12.50"
}
~~~

**amountDecimal** ở ví dụ là chuỗi thập phân chính xác; không phải JSON number. Nếu hệ thống dùng JSON number, phải nêu rõ miền giá trị, precision/scale, làm tròn và đường truyền qua các runtime. Tên trường giúp gợi ý, **schema và mô tả mới là nguồn xác định kiểu**.

### 8.3. Quy ước hậu tố đơn vị

| Tên mơ hồ | Tên rõ hơn | Điều cần ghi trong schema |
| --- | --- | --- |
| **duration** | **durationMs** | Mili-giây, nguyên không âm |
| **size** | **sizeBytes** | Byte, giới hạn tối đa |
| **weight** | **weightGrams** | Gram, độ chính xác đo |
| **distance** | **distanceMeters** | Mét, số nguyên hay decimal |
| **discount** | **discountMinorUnits** hoặc **discountPercent** | Tiền cố định hay tỷ lệ |
| **quantity** | **quantity** cùng unit/sku rõ ràng | Số đơn vị sản phẩm; có cho phép phân số không |

Đừng tự thêm hậu tố đơn vị cho những biến mà ý nghĩa đã hoàn toàn cố định bởi domain và schema nếu khiến tên dài vô ích; nhưng với dữ liệu dễ nhầm **giây/mili-giây**, **byte/KiB**, **tiền chính/phụ**, hậu tố giúp giảm lỗi nghiêm trọng.

## 9. Tên enum, mã trạng thái và khả năng mở rộng

Một field có enum thường gồm **tên property** và **tập giá trị**:

~~~json
{
  "status": "PAID",
  "paymentMethod": "BANK_TRANSFER",
  "fulfillmentStatus": "PENDING"
}
~~~

Đây là chính sách enum ví dụ chọn **UPPER_SNAKE_CASE**. Một dự án dùng **paid** hay **bank_transfer** cũng có thể hợp lý; điều kiện là **đồng bộ toàn hệ thống**.

### 9.1. Không dùng một tên status cho nhiều nghĩa trong cùng object

~~~json
{
  "status": "PAID",
  "fulfillmentStatus": "PENDING"
}
~~~

**status** có thể được hợp đồng định nghĩa là trạng thái đơn tổng quát; **fulfillmentStatus** là trạng thái giao hàng. Nếu cả hai field có tập giá trị/nguồn sự thật khác nhau, cần nêu rõ sự khác biệt và quan hệ giữa chúng.

Một cấu trúc khác có thể rõ hơn:

~~~json
{
  "payment": {
    "status": "PAID"
  },
  "fulfillment": {
    "status": "PENDING"
  }
}
~~~

Trong các object con, **status** lại có đủ ngữ cảnh. Hai mẫu đều có ưu/nhược điểm; chọn theo nhu cầu client, độ sâu JSON và mô hình domain.

### 9.2. Giá trị enum là một phần của hợp đồng

Các giá trị sau khác nhau:

~~~text
PAID
Paid
paid
payment_completed
~~~

Không đổi **PAID** sang **paid** chỉ vì chỉnh format của property. Client có thể dùng switch/case so khớp chính xác.

Khi thêm một enum value mới, một số client cũ có thể:

- Từ chối deserialize vì enum không nhận giá trị mới.
- Rơi vào nhánh mặc định và hiển thị sai.
- Bỏ qua hoặc map thành unknown tùy SDK.

Vì vậy, **thêm enum value** cũng cần đánh giá tương thích; định nghĩa chiến lược **UNKNOWN**, **OTHER** hoặc xử lý giá trị chưa biết nếu thực sự phù hợp và được công bố ngay từ đầu. Không tự thêm sentinel mà không xác định tác động tới logic nghiệp vụ.

### 9.3. Mã nghiệp vụ khác thông báo hiển thị

~~~json
{
  "status": "PAYMENT_FAILED",
  "statusMessage": "Thanh toán không thành công."
}
~~~

Client nên xử lý bằng **status** ổn định, không dựa vào chuỗi tiếng Việt của **statusMessage**. Thông điệp hiển thị có thể được địa phương hóa, nhưng mã và ngữ nghĩa phải ổn định.

## 10. Tên object lồng nhau, danh sách và quan hệ

Một cấu trúc danh sách có thể là:

~~~json
{
  "id": "ord_42",
  "items": [
    {
      "sku": "SKU-42",
      "quantity": 2,
      "unitPriceMinorUnits": "65000"
    },
    {
      "sku": "SKU-43",
      "quantity": 1,
      "unitPriceMinorUnits": "45000"
    }
  ],
  "shippingAddress": {
    "recipientName": "Nguyen Van A",
    "countryCode": "VN"
  }
}
~~~

### 10.1. Danh sách thường dùng danh từ số nhiều

**items**, **addresses**, **attachments**, **events** thường rõ hơn **itemList**, **addressArray**, **eventRecords** nếu giá trị là array. Nhưng có những danh từ không đổi hình thức số nhiều hoặc một loại collection đặc thù; không áp dụng biến đổi tiếng Anh một cách máy móc.

Dữ liệu array cần schema:

- **minItems/maxItems** nếu có ràng buộc.
- Phần tử có phải object, string hay ID?
- Có cho phép phần tử trùng không?
- Thứ tự phần tử có quan trọng không?
- Danh sách vắng mặt khác gì danh sách rỗng?

### 10.2. Mối quan hệ: object hay ID?

Hai mô hình khác nhau:

~~~json
{
  "customerId": "cus_8"
}
~~~

~~~json
{
  "customer": {
    "id": "cus_8",
    "displayName": "Công ty A"
  }
}
~~~

Nếu trả object đầy đủ, tên **customer** có thể hợp lý; nếu chỉ trả ID, **customerId** rõ hơn. Không cùng một field **customer** khi thì string, khi thì object tùy endpoint mà không có mô tả phiên bản/schema tương ứng: client phải đoán kiểu và khó sinh SDK.

Nếu hỗ trợ **expand/include**, hợp đồng nên nêu rõ trường nào luôn có, trường nào được mở rộng và có dùng field khác (**customerDetails**) để tránh đổi kiểu giữa các request hay không.

### 10.3. Đừng trộn số đếm với phần tử trả về

~~~json
{
  "items": [
    {"id": "line_1"}
  ],
  "totalItemCount": 120,
  "pageItemCount": 1
}
~~~

**totalItemCount** có thể là tổng số phần tử khớp bộ lọc; **pageItemCount** là số được trả trên trang hiện tại. Nếu chỉ dùng **count**, client khó biết con số thuộc phạm vi nào.

Nếu total count là **ước lượng**, hãy nói rõ (ví dụ **estimatedTotalItemCount**) hoặc dùng metadata thể hiện phương pháp tính. Tên tốt giúp gợi ý nhưng không thay thế tài liệu về độ chính xác và hiệu năng truy vấn.

## 11. Nhất quán giữa request tạo, response đọc và thao tác cập nhật

Một API có thể có nhiều schema cho **tạo**, **đọc**, **cập nhật** một tài nguyên. Không cần ép tất cả schema giống hệt nhau, nhưng các field cùng nghĩa nên giữ cùng tên.

### 11.1. Ví dụ một ý định dữ liệu xuyên suốt

**POST tạo đơn:**

~~~json
{
  "externalOrderId": "partner-a-001",
  "customerId": "cus_8",
  "items": [
    {"sku": "SKU-42", "quantity": 2}
  ]
}
~~~

**GET đơn sau khi được tạo:**

~~~json
{
  "id": "ord_42",
  "externalOrderId": "partner-a-001",
  "customerId": "cus_8",
  "status": "CREATED",
  "items": [
    {"sku": "SKU-42", "quantity": 2}
  ],
  "currency": "VND",
  "totalMinorUnits": "130000",
  "createdAt": "2026-11-27T09:15:00Z",
  "updatedAt": "2026-11-27T09:15:00Z"
}
~~~

**PATCH ghi chú đơn:**

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-v2"

{"note":"Giao buổi sáng"}
~~~

Những field như **id**, **status**, **createdAt** có thể **chỉ đọc, do server quản lý**. Không yêu cầu client tự gửi chúng lúc tạo đơn chỉ để request/response có cùng danh sách field.

### 11.2. Tên giống nhau không bảo đảm cùng quyền ghi

Hợp đồng phải xác định trường nào:

- **required** trong request tạo.
- **optional** hoặc chỉ hiện diện trong response.
- **readOnly** do server tạo.
- **writeOnly** nếu dữ liệu nhạy cảm chỉ được nhận vào.
- Có thể cập nhật bằng PATCH/PUT, và được cập nhật ở trạng thái nào.

Ví dụ server nên quyết định **createdAt**; đừng cho phép client thay timestamp hệ thống chỉ vì field này tồn tại trong response.

### 11.3. PATCH và JSON Pointer phụ thuộc chính xác tên field

Với **JSON Patch**:

~~~json
[
  {
    "op": "replace",
    "path": "/shippingAddress/recipientName",
    "value": "Nguyen Van B"
  }
]
~~~

**path** là JSON Pointer và phải trỏ tới tên field thực trên wire. Đổi **shippingAddress** thành **shipping_address** làm path cũ không còn trỏ đúng chỗ. Với **JSON Merge Patch**, key trong patch cũng là tên member thực, nên đổi tên field có thể đổi cả ý nghĩa cập nhật.

Đặc biệt, hành vi của **trường thiếu**, **null** và **chuỗi rỗng** trong PATCH cần được mô tả theo media type; không thể dựa vào tên field để đoán. Trong JSON Merge Patch, **null** là chỉ thị xóa member theo quy tắc merge patch; API cần xem xét cách biểu diễn các giá trị null nghiệp vụ.

## 12. Tên trường trong query, filter, sorting và pagination

Một client có thể gọi:

~~~http
GET /v1/orders?customerId=cus_8&createdFrom=2026-11-01T00%3A00%3A00Z&pageSize=50&sort=createdAt:desc HTTP/1.1
Host: api.example.test
Accept: application/json

~~~

Một chính sách thống nhất có thể quy định:

| Vai trò | Tên | Ý nghĩa |
| --- | --- | --- |
| Lọc theo khách hàng | **customerId** | Cùng định danh customerId trong JSON |
| Lọc thời gian bắt đầu | **createdFrom** | Cận dưới thời điểm createdAt |
| Lọc thời gian kết thúc | **createdTo** | Cận trên thời điểm createdAt |
| Số kết quả mỗi trang | **pageSize** | Số phần tử yêu cầu, có giới hạn |
| Token trang kế tiếp | **pageToken** | Giá trị opaque do server tạo |
| Chọn thứ tự | **sort** | Theo cú pháp đã công bố, ví dụ createdAt:desc |
| Chọn field trong response | **fields** | Danh sách tên field chuẩn, nếu API hỗ trợ |

Tên query parameter **không tự được chuyển đổi theo quy tắc của JSON property**. Nếu client gửi **customer_id**, server không bắt buộc hiểu đó là **customerId**. Với query, việc so khớp tên tham số và ý nghĩa được quyết định bởi hợp đồng/API implementation; không dựa vào việc HTTP header field name không phân biệt hoa/thường.

### 12.1. Bộ lọc dùng tên miền dữ liệu

Nếu thuộc tính trong response là **createdAt** thì filter **createdFrom/createdTo** có thể dễ hiểu hơn **timeBegin/timeEnd** ở một endpoint và **dateMin/dateMax** ở endpoint khác. Nếu API chọn cú pháp lọc như:

~~~text
filter[createdAt][gte]=...
filter[createdAt][lt]=...
~~~

thì cần công bố cú pháp, percent encoding và quy tắc ranh giới. Không nên đồng thời hỗ trợ ba dạng khác nhau chỉ vì từng nhóm phát triển quen một dạng.

### 12.2. Tính phân biệt hoa/thường của đường dẫn và query

Trong URI, tên scheme và host có quy tắc không phân biệt hoa/thường, nhưng **path và query không nên bị client tùy tiện đổi chữ hoa/thường** vì cách diễn giải phụ thuộc endpoint/ứng dụng và chuẩn hóa URI liên quan.

Ví dụ:

~~~text
/v1/order-items?customerId=cus_8
/v1/Order-Items?CustomerID=cus_8
~~~

Không thể coi hai URL chắc chắn tương đương. Hãy copy đúng spelling trong hợp đồng OpenAPI và test. Với path parameter, giá trị ID cũng cần bảo toàn chính xác, không tự lowercase toàn bộ URI.

### 12.3. Cẩn thận với page token và field selection

Cursor/page token thường là chuỗi opaque. Không đặt tên **offset** nếu dữ liệu thực sự là cursor không thể diễn giải như một số dòng bỏ qua. Nếu dùng:

~~~json
{
  "items": [],
  "nextPageToken": "opaque-token",
  "hasMore": true
}
~~~

thì query nên dùng tên có quan hệ rõ ràng, chẳng hạn **pageToken**, và giải thích **nextPageToken** được đưa vào query như thế nào.

Nếu API hỗ trợ **fields=id,status**, các tên được chọn phải là **tên wire chính thức**; không cho phép tên cột DB hoặc bí danh code riêng của từng runtime nếu không có quy tắc ánh xạ.

## 13. Tên HTTP header khác tên JSON property

HTTP header fields là một không gian tên khác. Đừng đổi các tên chuẩn thành camelCase chỉ để giống JSON.

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Authorization: Bearer <token>
Idempotency-Key: partner-a-order-001
traceparent: 00-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa-bbbbbbbbbbbbbbbb-01

{"externalOrderId":"partner-a-order-001"}
~~~

### 13.1. Header name không phân biệt hoa/thường

~~~text
Content-Type
content-type
CONTENT-TYPE
~~~

Đây là cùng một **tên HTTP header field** theo semantics HTTP. Ngược lại, JSON property **createdAt** và **CreatedAt** không tự tương đương.

Tránh thiết kế code dựa trên chữ hoa/thường của header, hoặc cố giữ một kiểu viết header cụ thể qua HTTP/2 (nơi tên field được truyền bằng chữ thường trong header block).

### 13.2. Header chuẩn, header quy ước và property nghiệp vụ

| Trường | Vị trí | Ý nghĩa |
| --- | --- | --- |
| **Content-Type** | HTTP header | Media type của nội dung request/response |
| **Authorization** | HTTP header | Thông tin chứng thực |
| **If-Match** | HTTP header | Điều kiện cập nhật theo entity tag |
| **Idempotency-Key** | HTTP header theo hợp đồng | Nhận diện cùng một ý định xử lý khi dịch vụ hỗ trợ |
| **traceparent** | HTTP tracing header | Liên kết trace phân tán theo quy tắc tương ứng |
| **externalOrderId** | JSON body | Mã đơn do đối tác cung cấp |
| **id** | JSON resource | ID tài nguyên do API cấp |

Không tự biến **Idempotency-Key** thành **idempotencyKey** trong JSON body rồi mặc định hai cách có nghĩa tương đương. Nếu API hỗ trợ cả hai, cần ghi rõ nguồn nào có ưu tiên, làm gì khi giá trị khác nhau và cách kiểm thử.

### 13.3. Không tạo header tùy ý khi đã có semantics chuẩn

Nếu HTTP đã có **If-Match** và **ETag** cho cập nhật có điều kiện, cân nhắc dùng cơ chế chuẩn thay vì phát minh **X-Expected-Version** mà không có lý do. Các header tùy biến vẫn có chỗ dùng, nhưng phải công bố tên, giá trị, giới hạn và yêu cầu bảo mật.

## 14. Tên lỗi, metadata và JSON Pointer phải thống nhất

Một API thường cần cấu trúc lỗi có thể dùng bằng máy, ví dụ theo **Problem Details**:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
X-Request-Id: req-42

{
  "type": "https://api.example.test/problems/validation",
  "title": "Dữ liệu không hợp lệ",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "requestId": "req-42",
  "errors": [
    {
      "path": "/items/0/quantity",
      "code": "MIN_VALUE",
      "message": "quantity phải lớn hơn hoặc bằng 1."
    }
  ]
}
~~~

**type**, **title** và **status** thuộc từ vựng chuẩn của Problem Details; **code**, **requestId**, **errors** là extension members theo hợp đồng ví dụ. Đừng đổi tên extension thành **error_code** ở endpoint này và **errorCode** ở endpoint khác nếu cùng một cấu trúc lỗi.

**errors[].path** phải dùng tên JSON thực trên wire, không dùng tên biến Java hoặc cột SQL. Nếu field request là **items**, lỗi phải chỉ **/items/0/quantity**, không phải **/order_lines/0/qty** chỉ vì DB có tên như vậy.

### 14.1. Thống nhất mã lỗi với tên trường

Ví dụ mã:

~~~text
MALFORMED_JSON
VALIDATION_FAILED
EXTERNAL_ORDER_ID_ALREADY_EXISTS
QUANTITY_OUT_OF_RANGE
~~~

Đây là một bộ mã minh họa. Mã lỗi cần **ổn định**, có nghĩa cụ thể và không phụ thuộc bản dịch thông điệp hiển thị. Tên field trong mã lỗi không bắt buộc theo camelCase, nhưng phải thống nhất quy ước enum/error code của API.

### 14.2. Không dùng label hiển thị làm key logic

~~~json
{
  "code": "QUANTITY_OUT_OF_RANGE",
  "message": "Số lượng vượt phạm vi cho phép."
}
~~~

Client xử lý **code**, không phân tích chữ “vượt phạm vi” trong **message**. Thông báo có thể được dịch mà không phải là một thay đổi breaking của mã lỗi.

## 15. Khai báo quy ước bằng OpenAPI 3.1 và JSON Schema

Một cách giảm sai lệch là định nghĩa các khái niệm dùng chung trong **components.schemas** và tham chiếu lại ở request/response thay vì tự nhập tên và kiểu ở nhiều chỗ.

Ví dụ **OpenAPI 3.1** rút gọn:

~~~yaml
openapi: 3.1.0
info:
  title: Orders Integration API
  version: 1.0.0
paths:
  /v1/orders:
    post:
      summary: Tạo một đơn hàng
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 1
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrderRequest'
      responses:
        '201':
          description: Đã tạo đơn hàng.
          headers:
            Location:
              description: URI của đơn hàng mới.
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '422':
          description: Dữ liệu đầu vào không hợp lệ.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
  /v1/orders/{orderId}:
    get:
      summary: Tra cứu đơn hàng
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Đơn hàng.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '404':
          description: Không tìm thấy đơn hàng.
components:
  schemas:
    OrderItem:
      type: object
      additionalProperties: false
      required: [sku, quantity]
      properties:
        sku:
          type: string
          minLength: 1
        quantity:
          type: integer
          minimum: 1
    CreateOrderRequest:
      type: object
      additionalProperties: false
      required: [externalOrderId, customerId, items]
      properties:
        externalOrderId:
          type: string
          minLength: 1
          description: Mã đơn của đối tác, duy nhất trong phạm vi tenant theo hợp đồng.
        customerId:
          type: string
          minLength: 1
        items:
          type: array
          minItems: 1
          items:
            $ref: '#/components/schemas/OrderItem'
        note:
          type: [string, 'null']
          description: >
            Có thể thiếu hoặc null; ngữ nghĩa null phải được nghiệp vụ công bố.
    Order:
      type: object
      required:
        - id
        - externalOrderId
        - customerId
        - items
        - status
        - currency
        - totalMinorUnits
        - createdAt
        - updatedAt
      properties:
        id:
          type: string
          readOnly: true
        externalOrderId:
          type: string
        customerId:
          type: string
        items:
          type: array
          items:
            $ref: '#/components/schemas/OrderItem'
        note:
          type: [string, 'null']
        status:
          type: string
          enum: [CREATED, PAID, CANCELLED]
          readOnly: true
        currency:
          type: string
          example: VND
        totalMinorUnits:
          type: string
          pattern: '^-?[0-9]+$'
          description: >
            Chuỗi số nguyên thập phân theo đơn vị tiền nhỏ nhất;
            quy tắc dấu và mức lớn được định nghĩa ở hợp đồng nghiệp vụ.
        createdAt:
          type: string
          format: date-time
          readOnly: true
        updatedAt:
          type: string
          format: date-time
          readOnly: true
    ApiProblem:
      type: object
      required: [type, title, status]
      properties:
        type:
          type: string
        title:
          type: string
        status:
          type: integer
        code:
          type: string
        requestId:
          type: string
        errors:
          type: array
          items:
            type: object
            properties:
              path:
                type: string
              code:
                type: string
              message:
                type: string
~~~

### 15.1. Những quyết định naming thể hiện rõ

- JSON dùng **lowerCamelCase**: **externalOrderId**, **customerId**, **totalMinorUnits**, **createdAt**.
- Path parameter có tên **orderId** trong URI template và khai báo parameter.
- Header dùng **Idempotency-Key**, không bị ép thành camelCase.
- Các kiểu dùng lại **OrderItem** tránh mỗi endpoint tự chọn **quantity/qty/count** khác nhau.
- **CreateOrderRequest** tách khỏi **Order**: không buộc client gửi **id/status/timestamp** do server quản lý.
- Enum **CREATED/PAID/CANCELLED** có tập giá trị được công bố.
- **note** minh họa optional và nillable trong JSON Schema của OpenAPI 3.1; ngữ nghĩa thiếu/null phải được tài liệu hóa.
- **totalMinorUnits** nói rõ tên, kiểu chuỗi, định dạng số và quy tắc đơn vị; không dựa vào tên một mình.

### 15.2. Những điều schema không tự giải quyết

OpenAPI/JSON Schema có thể mô tả tên, kiểu, required, giới hạn và một số quy tắc cấu trúc. Nhưng vẫn cần:

- Ai sở hữu **externalOrderId**, uniqueness theo tenant và cách xử lý trùng?
- **status** được thay đổi bởi thao tác nào, có chuyển trạng thái không hợp lệ không?
- **totalMinorUnits** đã bao gồm thuế, phí, giảm giá chưa?
- **createdAt** có chính sách precision/timezone cụ thể nào?
- Thiếu/null/note rỗng khi tạo và cập nhật khác nhau ra sao?
- API có thể thêm field hoặc enum value mới mà client cũ vẫn xử lý không?
- Các trường nhạy cảm, quyền theo tenant, quota và thông tin lỗi được xử lý thế nào?

Việc có schema hợp lệ không thay thế **hợp đồng nghiệp vụ và vận hành**.

### 15.3. Dùng type/format đúng thay vì dựa vào hậu tố tên

Một trường tên **createdAt** nhưng schema là **integer** sẽ khiến client phải đoán đơn vị Unix timestamp. Một trường tên **quantity** nhưng schema là string tự do sẽ thiếu kiểm soát miền số.

**Tên, schema, ví dụ và dữ liệu thật phải cùng một ý nghĩa.** Nếu chúng mâu thuẫn, các nhóm có thể chọn một nguồn khác nhau và tích hợp lỗi.

## 16. Mapping giữa ngôn ngữ lập trình và tên trên wire

Tính nhất quán trên wire không có nghĩa toàn bộ code nội bộ phải dùng cùng một kiểu chữ.

### 16.1. TypeScript

~~~typescript
interface OrderDto {
  id: string;
  externalOrderId: string;
  customerId: string;
  status: "CREATED" | "PAID" | "CANCELLED";
  currency: string;
  totalMinorUnits: string;
  createdAt: string;
  updatedAt: string;
}

const response = {
  id: "ord_42",
  externalOrderId: "partner-a-001",
  customerId: "cus_8",
  status: "CREATED",
  currency: "VND",
  totalMinorUnits: "130000",
  createdAt: "2026-11-27T09:15:00Z",
  updatedAt: "2026-11-27T09:15:00Z"
};
~~~

**TypeScript interface chỉ kiểm tra tại thời điểm biên dịch**, không tự validate JSON nhận qua mạng ở runtime. Client vẫn cần xử lý giá trị/field thiếu, sai kiểu và enum value chưa biết theo hợp đồng.

### 16.2. Go

Go thường dùng tên trường exported theo PascalCase nhưng có **JSON struct tag** để giữ wire name:

~~~go
type OrderDTO struct {
    ID              string `json:"id"`
    ExternalOrderID string `json:"externalOrderId"`
    CustomerID      string `json:"customerId"`
    Status          string `json:"status"`
    TotalMinorUnits string `json:"totalMinorUnits"`
    CreatedAt       string `json:"createdAt"`
}
~~~

Ở đây **ExternalOrderID** là tên trong code Go, còn tên JSON xuất ra là **externalOrderId**. Không đưa chính sách chữ hoa/chữ thường Go thành public wire contract chỉ vì không khai báo tag.

### 16.3. Java/Jackson

~~~java
public class OrderDto {
    @com.fasterxml.jackson.annotation.JsonProperty("externalOrderId")
    private String externalOrderId;

    @com.fasterxml.jackson.annotation.JsonProperty("totalMinorUnits")
    private String totalMinorUnits;

    // Getter/setter và các field khác theo triển khai.
}
~~~

**@JsonProperty** giúp biểu diễn tên JSON rõ ràng; nếu dùng naming strategy tự động (ví dụ snake_case), cần bảo đảm không bị đổi tên ngoài ý muốn. Các annotation và thư viện cụ thể phụ thuộc framework/phiên bản; đây chỉ là ví dụ mapping.

### 16.4. Python

Trong Python, property nội bộ có thể là **external_order_id**, nhưng khi encode/decode JSON công khai, phải giữ đúng **externalOrderId**:

~~~python
internal_order = {
    "external_order_id": "partner-a-001",
    "total_minor_units": "130000",
}

wire_order = {
    "externalOrderId": internal_order["external_order_id"],
    "totalMinorUnits": internal_order["total_minor_units"],
}
~~~

Đừng tự giả định serializer Python biết mapping này nếu chưa cấu hình alias hoặc transformation. Cần kiểm thử cả chiều đọc và chiều ghi.

### 16.5. Cẩn thận khi công cụ tự chuyển snake_case/camelCase

Một client có thể bật chế độ tự convert key:

~~~text
order_id  -> orderId
created_at -> createdAt
~~~

Nhưng một số tên không ánh xạ một-một:

~~~text
URLId   -> urlId? uRLId?
api_key -> apiKey
IPv6Address -> ipv6Address? iPv6Address?
~~~

Và còn các tên có **dấu gạch ngang, chữ số, Unicode, acronym**. Cách an toàn là để **OpenAPI/schema là nguồn hợp đồng**, dùng mapping explicit khi cần và kiểm thử JSON thực tế từ nhiều runtime.

## 17. Những ranh giới dễ làm mất tính nhất quán

### 17.1. REST JSON và event/queue message

Một API có thể trả:

~~~json
{
  "orderId": "ord_42",
  "status": "PAID"
}
~~~

Nhưng producer event lại gửi:

~~~json
{
  "order_id": "ord_42",
  "order_status": "PAID"
}
~~~

Nếu hai payload ở **hai hợp đồng riêng**, việc khác naming policy có thể được cho phép, nhưng adapter phải map chính xác và tránh mơ hồ. Nếu tổ chức muốn thống nhất xuyên HTTP và event, nên dùng cùng tên domain khi cùng nghĩa và chia sẻ schema/contract testing.

Sự kiện cần field riêng cho **eventId**, **occurredAt**, **eventType**, **resourceId** hoặc **orderId** theo semantics được công bố. Không dùng **createdAt** của Order để thay luôn **occurredAt** của event; hai thời điểm có thể khác nhau.

### 17.2. Database column không phải API field

~~~text
DB: order_id, created_at, total_minor_units
API: id, createdAt, totalMinorUnits
~~~

Mapping như trên có thể hợp lý nếu **id trong context Order** đã là ID của đơn và contract được giữ ổn định. Đừng serialize trực tiếp một ORM entity ra API nếu việc đổi tên cột DB vô tình đổi cả public response.

### 17.3. Webhook, CSV, XML và form

Một đối tác nhập từ CSV có thể dùng cột **Order ID**, XML dùng **OrderID**, trong khi JSON API dùng **orderId**. Các format có quy tắc tên khác nhau; cần có **tài liệu mapping** và thử round-trip để không mất dữ liệu. Không ép các format có ngôn ngữ/scheme khác nhau phải dùng cùng cú pháp nếu điều đó không phù hợp.

### 17.4. Client mobile và code generator

SDK sinh tự động có thể đổi property names thành tên hợp lệ trong ngôn ngữ đích, thêm escaping hoặc hậu tố khi gặp reserved keywords. Vì vậy:

- Dùng tên ổn định, dễ sinh code và tránh keyword khó dùng nếu có thể.
- Kiểm tra tên field **trên wire**, không chỉ xem property trong SDK.
- Khi đổi tên, cập nhật cả generated SDK, ví dụ và contract test.
- Không coi việc SDK biên dịch thành công là đủ; phải thực hiện serialize/deserialize với payload thật.

## 18. Tính bảo mật của tên trường và dữ liệu đi kèm

Tên field không phải một cơ chế phân quyền. Một API có tên rõ ràng vẫn có thể lộ hoặc cho ghi dữ liệu nhạy cảm nếu không kiểm soát.

### 18.1. Tránh expose field nội bộ qua tự động serialize

Ví dụ object nội bộ có:

~~~text
tenantId
isAdmin
internalRiskScore
passwordHash
paymentProviderSecret
~~~

Không nên trả toàn bộ chỉ vì ORM serializer tự xuất mọi property. Cần dùng DTO/schema công khai, danh sách field được phép xuất, kiểm tra quyền theo tenant/tài nguyên và quy tắc che dữ liệu.

Đặc biệt, nếu client gửi **isAdmin: true** hoặc **status: "PAID"**, server không nên tự gán vào entity chỉ vì tên và kiểu hợp lệ. Đó là rủi ro **mass assignment/over-posting**; cần tách input fields khỏi server-managed fields.

### 18.2. Dùng tên rõ để tránh nhầm ID thuộc tenant khác

Một hệ thống có thể có **userId**, **ownerId**, **createdByUserId**, **customerId**. Không dùng tên **id** ở mọi cấp rồi bỏ qua scope. Backend vẫn phải kiểm tra các tham chiếu thuộc quyền của người gọi, kể cả khi tên và kiểu đúng.

### 18.3. Không đưa tên trường nhạy cảm và giá trị vào log không kiểm soát

Lỗi validation có thể nhắc tới **/paymentCardNumber** hoặc **/accessToken**. Đường dẫn field trong error body đôi khi hữu ích, nhưng không nên echo **giá trị thật** hoặc full request body. Tên trường/metadata cho debug phải phù hợp chính sách bảo mật và mức nhạy cảm.

### 18.4. Unicode và tên dễ gây nhầm lẫn

JSON cho phép tên trường là chuỗi Unicode, nhưng với API công khai nên cân nhắc **tập ký tự cho tên field** đơn giản, dễ nhập và dễ phân biệt. Ký tự Unicode trông gần giống nhau (homoglyph), dạng chuẩn hóa khác nhau hoặc chữ có dấu trong key có thể làm việc debug khó khăn.

Điều này **không có nghĩa dữ liệu tiếng Việt không được dùng**: giá trị của **displayName**, **note**, **address** vẫn có thể chứa Unicode. Quy ước tên property và chính sách giá trị text là hai vấn đề khác nhau.

## 19. Đổi tên một field là thay đổi hợp đồng

Giả sử API v1 trả:

~~~json
{
  "customer_id": "cus_8"
}
~~~

Nhóm muốn chuyển sang camelCase:

~~~json
{
  "customerId": "cus_8"
}
~~~

Ở mức JSON, **customer_id** và **customerId** là hai key khác nhau. Với client cũ chờ **customer_id**, việc thay đột ngột có thể làm mất dữ liệu, lỗi deserialize hoặc đi vào nhánh mặc định.

**Đây thường là breaking change**, dù kiểu dữ liệu và giá trị giữ nguyên.

### 19.1. Những thay đổi có thể phá vỡ client

| Thay đổi | Rủi ro |
| --- | --- |
| **created_at** → **createdAt** | Client cũ không tìm thấy field |
| **userID** → **userId** | Case-sensitive JSON không ánh xạ |
| **amount** → **amountMinorUnits** | Vừa đổi tên vừa có thể đổi nghĩa/đơn vị |
| **id** → **orderId** | SDK/JSON Patch/field selector cũ hỏng |
| **status: "paid"** → **status: "PAID"** | Enum value đổi chính tả |
| **customerId: string** → **customerId: object** | Đổi kiểu, parser cũ sai |
| **createdAt: string** → **createdAt: integer** | Đổi định dạng thời gian |
| **note: null** → bỏ field | Client phụ thuộc sự hiện diện |
| **itemCount** đổi từ tổng kết quả sang số phần tử trang | Không đổi tên nhưng đã đổi **ngữ nghĩa**, cũng là breaking |
| Query **pageSize** → **limit** | Request client cũ không còn hiệu lực |
| Error field **errors[].path** → **fieldName** | Client hiển thị validation sai |

**Breaking change không nhất thiết là đổi kiểu.** Chỉ đổi ý nghĩa một field mà giữ nguyên tên có thể nguy hiểm hơn vì client vẫn deserialize thành công nhưng tính toán sai.

### 19.2. Mẫu chuyển đổi có kiểm soát

Một kế hoạch phổ biến:

1. **Chốt tên canonical mới** và lý do đổi.
2. **Kiểm kê clients** đang dùng tên cũ (SDK, batch job, webhook, ứng dụng mobile).
3. **Công bố giai đoạn tương thích** nếu có thể: server nhận tên cũ trong một khoảng hoặc cung cấp API version mới.
4. **Nếu tạm trả cả hai field**, định nghĩa chúng cùng giá trị, field nào là canonical và khi nào xóa field cũ.
5. **Nếu client gửi cả tên cũ và tên mới**, quy định từ chối khi giá trị mâu thuẫn hoặc một chính sách ưu tiên rõ ràng, không âm thầm chọn ngẫu nhiên.
6. **Cập nhật OpenAPI, docs, SDK và ví dụ**; đánh dấu deprecated với field cũ khi phù hợp.
7. **Đo traffic sử dụng field cũ** nếu việc đo được thực hiện an toàn và đúng quyền riêng tư.
8. **Thử contract trên client cũ/mới**, thông báo mốc ngừng hỗ trợ và chỉ sau đó loại bỏ field cũ.

Ví dụ response trong giai đoạn quá độ:

~~~json
{
  "customer_id": "cus_8",
  "customerId": "cus_8"
}
~~~

Đây chỉ là **kỹ thuật migration tạm thời**, không nên coi là thiết kế chuẩn dài hạn. Việc trả song song có thể gây ambiguity, tăng payload và gây khó khăn với những công cụ strict schema. Không bắt buộc dùng song song nếu lựa chọn API version mới an toàn hơn.

### 19.3. Request có hai tên khác nhau cần quy tắc xung đột

~~~json
{
  "customer_id": "cus_8",
  "customerId": "cus_9"
}
~~~

Nếu server chỉ lấy giá trị xuất hiện sau hoặc tùy thứ tự parser, nó có thể làm sai nghiệp vụ và bảo mật. Hợp đồng migration nên **từ chối request mâu thuẫn** với lỗi rõ ràng hoặc dùng một chính sách xác định có tài liệu, đồng thời kiểm tra quyền trên giá trị được chọn.

### 19.4. Đánh dấu deprecated không đủ nếu chưa có migration

OpenAPI có thể dùng **deprecated: true** cho property tương ứng để cảnh báo công cụ và người đọc. Nhưng flag này không tự thay đổi runtime, không tự cảnh báo mọi client và không bảo đảm có lộ trình nâng cấp. Cần tài liệu, truyền thông, kiểm thử và deadline cụ thể.

## 20. Quản trị naming convention ở quy mô nhiều nhóm API

Một quy ước chỉ tồn tại trong một trang Wiki sẽ dễ bị bỏ quên. Muốn giữ nhất quán lâu dài, nên đưa naming vào **quy trình thiết kế và kiểm tra hợp đồng**.

### 20.1. Một “nguồn sự thật” về tên

Có thể kết hợp:

- **Style guide API**: casing, acronym, ID/time/units, enum, URL/query/header, lỗi và versioning.
- **Domain glossary**: từ điển các khái niệm như customer, buyer, payer, owner, order, payment.
- **OpenAPI/JSON Schema**: tên field chính xác, required, type, format, constraints, ví dụ.
- **Contract tests**: xác nhận payload thực khớp tên/kiểu/semantics, không chỉ tên trong docs.
- **Governance/review**: ai chịu trách nhiệm duyệt khái niệm mới, thay đổi tên và deprecation.

Không nhất thiết phải có một “siêu schema” cho mọi domain. Dùng **shared components** khi chúng thực sự có cùng ý nghĩa và vòng đời; tránh tái sử dụng một kiểu **status** chung nếu mỗi domain có tập trạng thái khác nhau.

### 20.2. Kiểm tra tự động có thể phát hiện điều gì?

Một linter OpenAPI có thể được cấu hình để cảnh báo:

~~~text
- JSON property không theo camelCase.
- Property kết thúc bằng "ID" thay vì "Id" theo chính sách dự án.
- Các tên không khuyến nghị: data, info, value, flag, amount không có ngữ cảnh.
- Thiếu example/description cho trường tiền/thời gian/ID.
- Response dùng "created_at" trong khi cùng resource dùng "createdAt".
- Query parameter lẫn snake_case và camelCase trong cùng API.
- Enum value không theo style đã chọn.
- Property đổi tên hoặc bị xóa so với phiên bản hợp đồng trước.
~~~

**Đây là các loại rule gợi ý**, không phải mọi linter tự có sẵn các rule đó. Một số cần viết rule tùy biến hoặc kiểm tra diff schema.

Linter tìm được lỗi hình thức, nhưng khó quyết định liệu **totalAmount** đã bao gồm thuế hoặc **customerId** có đúng phạm vi tenant. Phần này cần **review nghiệp vụ**.

### 20.3. Quy trình review một field mới

Hãy hỏi:

1. Field đại diện khái niệm nào và vì sao chưa có trong glossary?
2. Có field tương đương ở endpoint/event khác không? Nếu có, nên tái dùng tên nào?
3. Tên có mô tả đủ **loại dữ liệu, đơn vị, domain và phạm vi ID** không?
4. Có dấu hiệu quá phụ thuộc vào tên cột DB hoặc tên class nội bộ không?
5. Schema/required/null/default và enum value đã rõ chưa?
6. Field là do client nhập hay server quản lý, có quyền nào kiểm soát?
7. Thêm/đổi field ảnh hưởng client cũ thế nào?
8. Có thể kiểm thử input, output, error path và query filter dùng cùng tên không?

## 21. Ma trận kiểm thử tên trường và khả năng tương thích

Giả sử contract chọn **camelCase** cho JSON và query, enum dùng **UPPER_SNAKE_CASE**, tên chuẩn là **externalOrderId**, **customerId**, **totalMinorUnits**, **createdAt**. Kiểm thử trên **dữ liệu wire thật**, không chỉ trên DTO nội bộ.

| # | Trường hợp | Kỳ vọng kiểm chứng |
| --- | --- | --- |
| 1 | POST với **externalOrderId** đúng tên | Được parse và validate theo schema |
| 2 | POST với **external_order_id** nhưng không có externalOrderId | Không âm thầm map nếu hợp đồng không cho alias |
| 3 | POST chứa cả externalOrderId và external_order_id | Chính sách unknown/alias rõ ràng; không tạo trùng |
| 4 | POST chứa cùng key JSON hai lần | Parser/server xử lý theo chính sách an toàn, tránh ambiguity |
| 5 | externalOrderId có số 0 đầu | Chuỗi được bảo toàn |
| 6 | externalOrderId là số thay vì string | Bị từ chối nếu schema yêu cầu string |
| 7 | GET Order response dùng **id** | Client đọc được ID và theo Location |
| 8 | Event chứa **orderId** | Tham chiếu đúng Order.id đã công bố |
| 9 | Field **status** nhận giá trị PAID | SDK nhận enum đúng spelling |
| 10 | Enum value mới chưa biết | Client có hành vi fallback/versioning phù hợp |
| 11 | Response createdAt có offset/timezone hợp lệ | Client parse thời điểm đúng |
| 12 | createdAt chứa giá trị không đúng format | Validation theo contract phát hiện lỗi |
| 13 | totalMinorUnits là chuỗi số nguyên lớn | Không mất chính xác khi qua JavaScript |
| 14 | totalMinorUnits có dấu/leading zeros ngoài policy | Được chấp nhận hoặc từ chối đúng quy tắc đã công bố |
| 15 | durationMs = 1000 | Client hiểu là 1000 mili-giây, không phải giây |
| 16 | **items: []** | Phân biệt danh sách rỗng và thiếu field theo schema |
| 17 | **note** thiếu, null, rỗng | Hành vi create/PATCH rõ, không tự gộp |
| 18 | PATCH JSON Pointer đến **/shippingAddress/recipientName** | Server dùng đúng tên/path trên wire |
| 19 | GET filter **customerId=...** | Query được hiểu đúng trong phạm vi tenant |
| 20 | GET filter **CustomerID=...** | Chính sách tên query được tuân thủ, không dựa vào tự đổi case |
| 21 | GET có **pageSize/pageToken** | Không nhầm cursor với offset |
| 22 | JSON property name Unicode/homoglyph | Validation chống key mơ hồ theo chính sách |
| 23 | HTTP header **content-type** viết chữ thường | Được hiểu như Content-Type theo HTTP |
| 24 | Error **errors[].path** | Trỏ đúng tên request JSON, không trỏ tên DB |
| 25 | DTO Java/Go/Python serialize Order | Tạo đúng wire keys đã công bố |
| 26 | Deserialize response với field mới tùy chọn | Client cũ theo chính sách có thể xử lý |
| 27 | Đổi **created_at** thành **createdAt** trên API version mới | Client cũ không bị đổi âm thầm |
| 28 | Giai đoạn chuyển tiếp gửi cả tên cũ/mới với giá trị khác nhau | Server áp dụng chính sách xung đột rõ, không tùy thứ tự parser |
| 29 | Client gửi trường **isAdmin** không được phép | Không bị gán vào entity; kiểm tra chống over-posting |
| 30 | API cho truy vấn operation/customerId của tenant khác | Quyền truy cập vẫn bị kiểm tra |
| 31 | Field selector dùng tên JSON chuẩn | Không vô tình chấp nhận tên cột DB hoặc field bí mật |
| 32 | Webhook/event map JSON qua adapter | round-trip ID/time/enum/money không đổi nghĩa |

Các bài thử cần **kiểm tra cả giá trị và kiểu**, không chỉ key có tồn tại. Đặc biệt, tên **amountDecimal** có thể đúng chính tả nhưng giá trị đã bị làm tròn ở một adapter; đây vẫn là lỗi hợp đồng.

### 21.1. Contract test từ OpenAPI

Một kiểm thử tự động có thể:

1. Đọc schema đã phát hành cho endpoint.
2. Gọi API thử nghiệm bằng các request hợp lệ.
3. Kiểm tra response JSON có đúng tên, kiểu, required field và enum.
4. Chạy negative tests với key sai case hoặc kiểu sai.
5. So sánh schema với bản phát hành trước để phát hiện đổi tên, xóa property, thay required/enum.
6. Thử trên client các runtime liên quan và xác minh serialization.

Không phải công cụ kiểm thử nào cũng tự kiểm tra ý nghĩa tiền, thời gian hoặc uniqueness theo tenant; cần bổ sung assertion nghiệp vụ và test đối soát.

## 22. Bài tập tình huống: đồng bộ đơn hàng giữa ba hệ thống

**Bối cảnh:** Nền tảng A cung cấp đơn hàng qua API JSON, hệ thống ERP B nhận dữ liệu và ứng dụng vận chuyển C cần thông tin giao hàng.

A trả:

~~~json
{
  "id": "ord_42",
  "externalOrderId": "POS-000042",
  "createdAt": "2026-11-27T09:00:00Z",
  "totalMinorUnits": "125000",
  "currency": "VND",
  "shippingAddress": {
    "recipientName": "Nguyen Van A",
    "countryCode": "VN"
  }
}
~~~

B lưu các field theo cột **order_id**, **created_at**, **total_minor_units**. C chờ **orderId**, **createdAt** và **recipientName** trong một webhook.

### 22.1. Những câu hỏi cần làm rõ

1. **id** của Order ở A có thể ánh xạ thành **orderId** ở event C không? Cần giữ quan hệ nào?
2. Nếu B dùng cột **created_at**, có cần đổi tên JSON public của A thành **created_at** không?
3. **externalOrderId = POS-000042** có thể ép thành số 42 để lưu không?
4. Trường **totalMinorUnits** có cần giữ kiểu chuỗi qua JavaScript/ERP không? Phải công bố điều gì về currency?
5. **recipientName** đang nằm trong **shippingAddress**. Event gửi sang C nên dùng cấu trúc lồng hay field phẳng? Cần xác nhận mapping nào?
6. Nếu A muốn đổi **shippingAddress** thành **deliveryAddress**, vì sao có thể làm hỏng JSON Patch, webhook hoặc SDK?
7. Nếu server nhận cả **recipient_name** và **recipientName**, cần xử lý khi hai giá trị không khớp ra sao?
8. Cần kiểm thử điều gì để bảo đảm adapter không làm lệch timestamp, tên field và kiểu?

### 22.2. Một mapping có kiểm soát

| Khái niệm | A — JSON Order | B — DB nội bộ | C — Webhook |
| --- | --- | --- | --- |
| ID đơn | **id** | **order_id** | **orderId** |
| Mã đơn nguồn | **externalOrderId** | **external_order_id** | Chỉ gửi nếu C cần và có quyền |
| Thời điểm tạo | **createdAt** | **created_at** | **createdAt** |
| Tổng tiền | **totalMinorUnits** | **total_minor_units** | Chỉ gửi nếu C cần và hiểu đơn vị |
| Người nhận | **shippingAddress.recipientName** | **recipient_name** | **recipientName** theo contract C |
| Mã quốc gia | **shippingAddress.countryCode** | **country_code** | **countryCode** |

Bảng này cho thấy **naming khác giữa các hệ thống không nhất thiết sai** khi có adapter và schema mapping rõ. Nhưng trong từng contract phải thống nhất **ngữ nghĩa, kiểu và phạm vi**. Không lấy tên DB nội bộ làm bằng chứng public JSON cũng phải dùng snake_case, và không đổi tên trong event nếu bên nhận chưa xác nhận.

### 22.3. Hướng giải quyết

- A giữ **Order.id** trên wire của A; adapter công bố mapping **Order.id → Event.orderId**.
- B lưu schema DB riêng nhưng không dùng tên cột để suy ra public JSON.
- ID luôn được bảo toàn dạng string, kể cả số 0 đầu.
- Timestamp được giữ dưới dạng mốc thời gian có timezone rõ, không chuyển sang ngày địa phương mà không được yêu cầu.
- Số tiền giữ đúng đơn vị và độ chính xác; nếu C không cần thì **không gửi thừa dữ liệu**.
- Với field lồng nhau, chọn mapping phẳng/lồng theo hợp đồng C, ghi rõ đường nguồn và kiểm thử.
- Với thay đổi tên field, chuẩn bị versioning/migration thay vì sửa âm thầm.

## 23. Checklist rà soát trước khi khóa schema API

Trước khi phát hành một schema, hãy xác nhận:

1. **Quy ước wire name:** JSON camelCase/snake_case, acronym, số và ký tự được phép đã thống nhất?
2. **Từ điển nghiệp vụ:** các khái niệm lặp lại giữa các endpoint có cùng nghĩa/tên?
3. **ID và phạm vi:** id, orderId, externalOrderId có định nghĩa rõ nguồn cấp, uniqueness và kiểu?
4. **Object và quan hệ:** field kết thúc Id thật sự là ID, field object có tên/kiểu nhất quán?
5. **Boolean:** tên phản ánh mệnh đề đúng/sai, tránh phủ định kép?
6. **Enum:** property name, value casing, trạng thái mới, mã lỗi và unknown value có quy ước?
7. **Time:** phân biệt date, datetime, duration, offset/timezone và precision?
8. **Đơn vị:** tiền, kích thước, thời lượng, khối lượng có tên và kiểu đủ rõ?
9. **Array/count:** số nhiều, min/max, thứ tự và tổng kết quả có nghĩa chính xác?
10. **Missing/null/empty:** hợp đồng phân biệt trạng thái của trường, nhất là PATCH?
11. **Request/response:** field cùng nghĩa giữ cùng tên, server-managed field không bị client over-post?
12. **Query/filter/sort:** tên query có quan hệ rõ với field JSON, dùng đúng percent encoding?
13. **HTTP header:** giữ semantics và quy tắc case-insensitive của header chuẩn, không nhầm với JSON?
14. **Error schema:** code, requestId, errors[].path có một cấu trúc chung và chỉ đúng tên wire?
15. **OpenAPI:** schema, ví dụ, required, format, enum và mô tả nghiệp vụ có nhất quán?
16. **Runtime mapping:** Java/Go/Python/TypeScript serialize/deserialize đúng tên, không dựa vào may mắn của auto naming?
17. **Bảo mật:** không expose field nội bộ, không tin tenantId/isAdmin do client gửi, không rò rỉ giá trị trong lỗi/log?
18. **Compatibility:** có kiểm tra field rename, casing, type, enum, alias và migration plan?
19. **Contract tests:** chạy positive/negative/round-trip và so sánh schema qua các phiên bản?
20. **Governance:** có chủ sở hữu từ điển dữ liệu và quy trình duyệt tên field mới?

## 24. Ghi nhớ

- **Tên trường JSON là một phần của hợp đồng public.** **orderId**, **order_id** và **OrderID** không tự tương đương; không để serializer tự đổi naming ngoài kiểm soát.
- **Chọn một quy ước ổn định theo bề mặt**: JSON, query, URI path, header và enum có thể có quy tắc riêng, nhưng không trộn vô tình trong cùng bề mặt.
- **Ngữ nghĩa quan trọng hơn casing**: ID, tiền, thời gian, boolean, trạng thái, danh sách và số đếm phải được đặt tên rõ phạm vi, đơn vị và ý nghĩa.
- **Cùng domain/cùng khái niệm nên có cùng tên xuyên request-response-event**, trừ khi hợp đồng bên ngoài cần mapping rõ ràng.
- **Tên, kiểu dữ liệu, schema, ví dụ và implementation phải khớp nhau**. Một property tên đẹp nhưng sai kiểu/đơn vị vẫn là lỗi hợp đồng.
- **Đổi tên hoặc đổi nghĩa field có thể là breaking change**, kể cả khi giá trị vẫn trông giống nhau. Phải đánh giá SDK, query, JSON Patch, webhook, enum và error path.
- **Dùng OpenAPI, từ điển dữ liệu, mapping explicit, lint và contract tests** để giữ nhất quán lâu dài.
- **Không quên bảo mật và độ tin cậy**: tên trường không thay phân quyền, validation, idempotency hay khả năng chống mất chính xác khi qua nhiều runtime.

**Tài liệu tham khảo:** [RFC 8259 — JSON](https://www.rfc-editor.org/rfc/rfc8259), [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0), [RFC 3339 — Date and Time on the Internet](https://www.rfc-editor.org/rfc/rfc3339), [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110), [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457), [RFC 6901 — JSON Pointer](https://www.rfc-editor.org/rfc/rfc6901), [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902) và [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396).

Đặt tên trường một cách nhất quán giúp **hợp đồng API trở nên có thể dự đoán, có thể kiểm thử và dễ phát triển**. Đây là một trong những khoản đầu tư nhỏ về thiết kế ban đầu nhưng giảm đáng kể chi phí tích hợp, xử lý lỗi và thay đổi phiên bản về lâu dài.
