# Che giấu dữ liệu, rút gọn thông tin và hạn chế khả năng suy đoán

## 1. Không trả dữ liệu nhạy cảm chưa đủ để bảo vệ quyền riêng tư

Một API quản lý khách hàng có endpoint:

```http
GET /v1/customers/CUS-1042 HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Accept: application/json
```

Một thiết kế sơ sài có thể trả toàn bộ object từ database, trong đó có địa chỉ, số điện thoại, ghi chú nội bộ, trạng thái xác minh và thông tin thanh toán. Đội phát triển sửa lại bằng cách che một phần số điện thoại:

```json
{
  "id": "CUS-1042",
  "name": "Nguyễn An",
  "phone": "***-***-4321",
  "email": "an@example.org",
  "internalRiskScore": 87,
  "isHighValueCustomer": true,
  "verified": true
}
```

Response không lộ toàn bộ số điện thoại, nhưng vẫn có thể lộ **email, điểm rủi ro nội bộ và những thuộc tính cho phép suy đoán thông tin nhạy cảm**. Ngay cả khi bỏ các field đó, endpoint tìm kiếm hoặc thông báo lỗi có thể tiết lộ một khách hàng có tài khoản hay không. Một shared cache cấu hình sai có thể còn trả nhầm representation của khách A cho khách B.

Vì vậy, bảo vệ dữ liệu qua API cần kết hợp **ba hướng**:

1. **Che giấu dữ liệu (*masking/redaction*)** khi người gọi chỉ cần nhìn một phần, hoặc không được xem giá trị.
2. **Rút gọn/tối thiểu hóa (*data minimization*)**: thu thập, xử lý, trả và lưu đúng lượng thông tin cần cho mục đích đã công bố.
3. **Hạn chế khả năng suy đoán (*inference/enumeration resistance*)**: kiểm soát dữ liệu có thể bị suy ra từ status code, số lượng kết quả, bộ lọc, độ dài response, timing, cache và những đường truy cập gián tiếp.

Trong chương **Phân quyền, cô lập dữ liệu và quyền riêng tư** của module `INTEGRATION_API_FUNDAMENTALS`, bài học xem ba hướng trên như một phần của **hợp đồng giao tiếp giữa các hệ thống**. Mục tiêu không chỉ là trả JSON “đúng schema”, mà còn đảm bảo người gọi chỉ nhận dữ liệu phù hợp quyền, đúng mục đích và không thể dễ dàng suy ra dữ liệu bị cấm từ các tín hiệu phụ.

## 2. Mô hình đe dọa: ai muốn biết điều gì từ API?

Để thiết kế biện pháp phù hợp, cần phân biệt chủ thể và khả năng truy cập. “Người dùng đã đăng nhập” **không đồng nghĩa** “được xem tất cả tài nguyên”.

| Chủ thể | Có thể làm gì? | Thông tin không được lộ |
| --- | --- | --- |
| Người chưa xác thực | Gửi request đến các endpoint công khai, quan sát lỗi và thời gian phản hồi. | Sự tồn tại tài khoản riêng tư, mã xác minh, dữ liệu nội bộ. |
| Người dùng A hợp lệ | Đọc tài nguyên mình được cấp quyền và gửi bộ lọc/ID do mình chọn. | Đơn hàng, email, địa chỉ hoặc tình trạng tài khoản của người B. |
| Nhân viên hỗ trợ | Truy cập thông tin hạn chế phục vụ hỗ trợ khách. | Mật khẩu, token, thông tin tài chính không phục vụ nhiệm vụ. |
| Đối tác tích hợp | Gọi API theo phạm vi tenant/partner được ủy quyền. | Dữ liệu của đối tác khác và thuộc tính ngoài mục đích tích hợp. |
| Hệ thống trung gian | Chuyển, cache hoặc log request/response. | Dữ liệu nhạy cảm nếu không được phép lưu/đọc. |
| Người có quyền xem log/metrics | Phân tích vận hành với mức quyền riêng. | Payload, credential hoặc định danh cá nhân không cần cho vận hành. |

Một threat model hữu ích trả lời:

- **Đối tượng** nào cần bảo vệ: customer, order, payment method, shipment, employee hay tài khoản?
- **Thuộc tính** nào nhạy cảm: email, số điện thoại, địa chỉ, ngày sinh, mức chi tiêu, lịch sử truy cập?
- **Quan hệ** nào nhạy cảm: hai người có chung địa chỉ, một người là khách hàng của tổ chức nào, một đơn thuộc tenant nào?
- **Tín hiệu** nào có thể quan sát: JSON body, HTTP status, headers, pagination links, counts, filter results, response size, latency?
- **Mục đích hợp lệ** nào cần giữ: hỗ trợ, hiển thị thông tin của chính mình, thanh toán, đối soát, báo cáo?

**Phạm vi dữ liệu được phép tiết lộ** phải do chính sách sản phẩm và phân quyền xác định; một hàm masking không thể tự quyết định điều đó.

## 3. Phân biệt masking, redaction, minimization, pseudonymization và encryption

Các thuật ngữ dễ bị dùng thay thế, nhưng tác động bảo mật khác nhau.

| Kỹ thuật | Mô tả | Ví dụ | Giới hạn quan trọng |
| --- | --- | --- | --- |
| **Data minimization** | Chỉ thu thập/trả thông tin cần thiết cho mục đích xác định. | Trang danh sách chỉ có `id`, `status`, `totalMinor`. | Không tự ngăn lộ nếu endpoint khác vẫn trả dữ liệu thừa. |
| **Masking** | Hiển thị một phần giá trị hoặc dạng đã che. | `"***-***-4321"`. | Phần còn lại vẫn có thể nhạy cảm, nhất là khi kết hợp dữ liệu khác. |
| **Redaction** | Loại bỏ toàn bộ giá trị hoặc đoạn dữ liệu nhạy cảm khỏi output. | Bỏ `secretToken` khỏi JSON/log. | Metadata hay sự tồn tại của field cũng có thể tiết lộ thông tin. |
| **Pseudonymization** | Thay định danh bằng mã giả, còn khả năng liên kết khi có thông tin bổ sung. | `CUS-1042` → `PSE-8f2a` trong báo cáo. | **Không đồng nghĩa dữ liệu vô danh**, nhất là nếu có khóa ánh xạ. |
| **Anonymization** | Xử lý để không còn nhận diện cá nhân trong bối cảnh và khả năng tái nhận diện liên quan. | Báo cáo tổng hợp đã được đánh giá rủi ro nhận diện. | Khó bảo đảm; không thể chỉ đổi tên rồi tuyên bố vô danh. |
| **Encryption** | Bảo vệ tính bí mật của dữ liệu với khóa và thuật toán. | Mã hóa dữ liệu lưu trữ hoặc trên đường truyền. | Bên đã giải mã vẫn có thể trả quá nhiều dữ liệu. |
| **Hashing** | Tạo giá trị tóm lược một chiều theo thuật toán. | Fingerprint để đối chiếu trong giới hạn phù hợp. | Hash của giá trị miền nhỏ dễ bị dò; hash thường không phải anonymization. |
| **Tokenization** | Thay dữ liệu bằng token đại diện và giữ ánh xạ trong hệ thống được bảo vệ. | Mã tham chiếu phương thức thanh toán. | Token có thể vẫn cho phép suy/tra dữ liệu; cần phân quyền vault và vòng đời. |

### 3.1. Che một phần không đồng nghĩa đã phân quyền

Một user không có quyền xem tài khoản thanh toán của người khác **không được phép** nhận:

```json
{
  "paymentMethod": "**** 4321"
}
```

chỉ vì số thẻ đã được che. Bốn chữ số cuối, tên ngân hàng, hạn thẻ, loại thẻ hay sự tồn tại của phương thức thanh toán vẫn có thể là thông tin không được phép tiết lộ. **Authorization quyết định có được trả representation hay không; masking chỉ là lựa chọn representation sau khi đã được cấp quyền phù hợp.**

### 3.2. Đổi tên field không phải redaction

Đổi `internalRiskScore` thành `score` hoặc `customerSegment` không làm giá trị bớt nhạy cảm. Cũng không nên giả định JSON không có field bí mật thì API đã an toàn nếu cùng dữ liệu xuất hiện trong `Location`, `X-Debug`, log, file export, email thông báo hoặc kết quả truy vấn tổng hợp.

## 4. Nguyên tắc nền: phân quyền trước, rút gọn và serialize sau

Một quy trình xử lý response khái niệm:

```mermaid
flowchart TD
    A["Request + identity đã xác thực"] --> B["Xác định tenant và mục đích truy cập"]
    B --> C["Phân quyền operation và resource"]
    C -->|Không cho phép| X["Lỗi an toàn theo policy"]
    C -->|Cho phép| D["Lấy dữ liệu trong phạm vi được phép"]
    D --> E["Phân quyền từng field/relationship"]
    E --> F["Chọn representation tối thiểu cho use case"]
    F --> G["Mask/redact có chủ đích"]
    G --> H["Serialize response qua allowlist"]
    H --> I["Áp chính sách cache/log phù hợp"]
    I --> J["HTTP response"]
```

Đây là **chuỗi quyết định logic**, không phải một thứ tự code duy nhất. Chẳng hạn cơ sở dữ liệu nên áp ràng buộc tenant **ngay trong truy vấn**, thay vì lấy toàn bộ rồi lọc sau. Field-level policy có thể được đẩy xuống query, serializer hoặc cả hai, nhưng phải đảm bảo không có đường xử lý phụ bỏ qua policy.

### 4.1. Những lớp phân quyền không thể thay thế nhau

| Lớp | Câu hỏi |
| --- | --- |
| Authentication | Caller là ai, credential có hợp lệ không? |
| Operation authorization | Caller có được gọi `GET /customers` hoặc `POST /refunds` không? |
| Object-level authorization | Caller có được xem **CUS-1042** hay đơn **ORD-1042** không? |
| Property/field-level authorization | Caller có được xem `email`, `phone`, `riskScore` không? |
| Relationship authorization | Caller có được xem khách hàng/địa chỉ/phương thức thanh toán liên quan không? |
| Purpose-based restriction | Dữ liệu được dùng cho mục đích hỗ trợ, vận chuyển, phân tích hay xuất báo cáo? |
| Output minimization | Trong số field đã được phép, use case thực sự cần **field nào**? |

Một access token có `scope=customers:read` chưa tự bảo đảm mọi customer ID và field đều được phép xem. Resource server phải áp policy đối với tài nguyên thực tế và ngữ cảnh đáng tin cậy.

## 5. Rút gọn dữ liệu ngay từ hợp đồng response

Một API thường có nhiều consumer: trang danh sách, trang chi tiết, app vận chuyển, hệ thống đối soát. Mỗi consumer nên có **mục đích đọc dữ liệu rõ ràng**.

| Consumer / use case | Dữ liệu cần | Thường không cần |
| --- | --- | --- |
| Danh sách đơn của người mua | ID đơn, trạng thái, tổng tiền, thời điểm tạo. | Ghi chú nội bộ, token, điểm rủi ro. |
| Nhân viên giao hàng | Địa chỉ giao, hướng dẫn giao, kênh liên hệ được phép. | Email marketing, lịch sử mua hàng đầy đủ. |
| Nhân viên hỗ trợ | Thông tin nhận diện giới hạn, trạng thái khiếu nại, mã liên hệ có che. | Thông tin xác thực, toàn bộ dữ liệu thanh toán. |
| Dịch vụ phân tích | Thống kê đã giảm định danh theo mục tiêu báo cáo. | Danh sách email/số điện thoại từng người nếu không cần. |
| Đối tác đối soát | Mã giao dịch, trạng thái, số tiền, currency, reference. | Địa chỉ giao hàng hoặc hồ sơ cá nhân của khách. |

Một request trả quá nhiều dữ liệu tạo thêm rủi ro trong **quá trình truyền, cache, log, backup, test fixture và hệ thống đối tác**. Tối thiểu hóa ở boundary giúp giảm cả payload và số nơi dữ liệu nhạy cảm tồn tại.

### 5.1. Default projection phải an toàn

`GET /v1/customers/CUS-1042` không nên mặc định trả mọi cột chỉ vì ORM entity có sẵn. Một cách thiết kế là định nghĩa DTO công khai và DTO riêng theo mục đích:

```json
{
  "id": "CUS-1042",
  "displayName": "Nguyễn An",
  "accountStatus": "active"
}
```

Nếu hệ thống hỗ trợ `fields=id,displayName,phone`, query parameter chỉ là **yêu cầu lựa chọn trường trong allowlist có phân quyền**. Thêm `fields=internalRiskScore` không thể tự làm caller có quyền.

### 5.2. Data minimization khác xóa tất cả thông tin có ích

Rút gọn quá mức có thể làm consumer phải gọi thêm API để đoán hoặc thu thập dữ liệu khác, dẫn đến **under-fetching** hay thiết kế workaround nguy hiểm. Hãy cân bằng mức tối thiểu với **mục đích hợp lệ**, và công bố rõ field nào được trả, trong ngữ cảnh nào.

## 6. Chính sách che giấu theo field và mục đích

Giả sử support agent có quyền đối chiếu khách hàng qua một phần số điện thoại, nhưng không có quyền lấy số đầy đủ.

```http
GET /v1/support/customers/CUS-1042/summary HTTP/1.1
Host: api.shop.example
Authorization: Bearer <support-access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "customerId": "CUS-1042",
  "displayName": "Nguyễn An",
  "phoneHint": "••••4321",
  "verification": "not-disclosed"
}
```

Trong ví dụ, `phoneHint` là **dữ liệu hiển thị đã được giảm chi tiết**, không phải số điện thoại đầy đủ; `verification: "not-disclosed"` là **quy ước ứng dụng**, không phải trạng thái xác minh thực tế của khách. Không đưa thêm giá trị này nếu sự tồn tại/tình trạng xác minh cũng nằm ngoài quyền của support agent.

### 6.1. Một bảng policy rõ ràng

| Field | Người sở hữu | Support | Nhân viên giao hàng | Đối tác khác |
| --- | --- | --- | --- | --- |
| `displayName` | Đầy đủ khi hợp lệ | Theo nhu cầu hỗ trợ | Tên người nhận nếu cần giao hàng | Không công bố mặc định |
| `phone` | Đầy đủ sau xác thực và theo chính sách | Chỉ `phoneHint` | Có thể dùng kênh liên hệ trung gian | Không công bố |
| `email` | Đầy đủ theo mục đích tài khoản | Có thể che hoặc không trả | Không công bố | Không công bố |
| `deliveryAddress` | Theo quyền trên đơn | Chỉ khi nhiệm vụ cần | Theo chuyến giao được phân công | Không công bố |
| `internalRiskScore` | Không công bố qua customer API | Không công bố | Không công bố | Không công bố |
| `authSecret` | **Không bao giờ trả qua API nghiệp vụ** | Không | Không | Không |

Đây là **bảng chính sách minh họa**, không phải quy định chung cho ngành. Hệ thống thực phải xét từng field, mục đích, tenant, loại credential, sự đồng ý/căn cứ xử lý dữ liệu phù hợp và kiểm soát truy cập hiện hành.

### 6.2. Vì sao chỉ giữ bốn số cuối vẫn có rủi ro?

Một đoạn che như `••••4321` có thể đủ để nhân viên xác nhận “đúng thẻ đang nói đến”, nhưng không đủ để coi dữ liệu đã vô danh. Khi kết hợp với tên, email hoặc thời điểm giao dịch, phần đuôi vẫn có thể giúp **liên kết danh tính**. Không phát số đuôi, số ký tự còn lại hoặc dấu hiệu có phương thức thanh toán nếu use case không cần.

### 6.3. Không dùng một hàm `mask()` cho mọi loại thông tin

- Số điện thoại: quy tắc hiển thị theo quốc gia/định dạng được hỗ trợ; đừng cắt bốn ký tự cuối một cách mù quáng nếu có extension, khoảng trắng hoặc ký tự đặc biệt.
- Email: che một phần có thể vẫn lộ tổ chức, họ tên hoặc domain nhạy cảm; đôi khi **không trả email** an toàn hơn.
- Tài khoản/thẻ: chính sách hiển thị phụ thuộc chuẩn và mục đích; không giữ thêm số chỉ để “dễ đối soát”.
- Ngày sinh: năm/tháng/ngày có mức nhận diện khác nhau; rút gọn thành nhóm tuổi chỉ khi đó là dữ liệu thực sự cần.
- Địa chỉ: city/region có thể đủ cho báo cáo; số nhà và tọa độ chính xác có thể quá nhạy cảm.
- Token, password, recovery code, private key: **không có trường hợp “mask một phần rồi trả lại” mặc định trong API nghiệp vụ**; nhiều loại bí mật không bao giờ được phép trả.

## 7. Khác nhau giữa vắng mặt, null và đã che

Ba representation:

```json
{}
```

```json
{"phone":null}
```

```json
{"phone":"••••4321"}
```

có thể truyền ba ý nghĩa khác nhau:

| Biểu diễn | Có thể được hiểu là | Rủi ro |
| --- | --- | --- |
| Không có `phone` | Field không thuộc projection, không được cấp quyền hoặc không được công bố. | Client không thể tự phân biệt các nguyên nhân trừ khi contract quy định. |
| `phone: null` | Giá trị trống hoặc không xác định theo schema. | Có thể vô tình tiết lộ rằng trường tồn tại nhưng không có giá trị. |
| `phone: "••••4321"` | Có một giá trị đã che và một phần thông tin được trả. | Xác nhận sự tồn tại và lộ suffix. |

**Không tự chuyển “không được phép đọc” thành `null`**, vì điều đó có thể làm caller suy ra trạng thái khác với “không có số điện thoại”. Một hợp đồng có thể chọn **bỏ field** khi không được cấp quyền, hoặc trả lỗi cho thao tác yêu cầu field bị cấm; quyết định cần nhất quán và đủ an toàn.

### 7.1. Không để giá trị đã che được dùng như dữ liệu nguồn

`phoneHint` chỉ là dữ liệu hiển thị; không phải số điện thoại để gửi SMS, so sánh uniqueness hay thay thế `phone` trong PATCH/PUT. Đừng dùng cùng tên `phone` cho cả giá trị đầy đủ và chuỗi đã che nếu điều đó khiến SDK/client gửi lại dữ liệu sai.

Ví dụ nên tách:

```json
{
  "contact": {
    "phoneHint": "••••4321",
    "contactable": true
  }
}
```

Ngay cả `contactable: true` cũng là một tín hiệu về trạng thái cá nhân, chỉ nên trả khi chức năng thực sự cần.

## 8. Phân quyền theo object và tenant: che field không chữa được BOLA

Một request hợp lệ về authentication:

```http
GET /v1/orders/ORD-9000 HTTP/1.1
Host: api.shop.example
Authorization: Bearer <user-a-token>
```

Nếu `ORD-9000` thuộc tenant B, Orders API **không được** chỉ đọc order rồi che tên khách để trả tổng tiền và trạng thái cho user A. Trước tiên phải kiểm tra **quyền với chính object**.

### 8.1. Anti-pattern: lọc theo ID rồi mask sau

```typescript
// SAI: id đến từ URL, không ràng buộc tenant hoặc ownership.
const order = await db.orders.findById(request.params.id);
return maskCustomerFields(order);
```

Ngay cả khi `maskCustomerFields()` loại email/phone, trạng thái, tổng tiền và việc order tồn tại có thể là dữ liệu tenant khác.

### 8.2. Truy vấn và phân quyền theo phạm vi có thẩm quyền

```typescript
// Minh họa: tenantId phải lấy từ ngữ cảnh xác thực tin cậy.
const order = await db.orders.findOne({
  id: request.params.id,
  tenantId: auth.tenantId
});
if (!order) {
  throw notFound();
}
authorizeReadOrder(auth, order);
return projectOrderSummary(order, auth);
```

Trong triển khai thật, còn phải kiểm tra policy trên **owner**, thao tác, thuộc tính, trạng thái và các quan hệ được nhúng. Không nhận `tenantId` từ query/body rồi coi nó là căn cứ cấp quyền. Truy vấn có tenant predicate giảm nguy cơ kéo dữ liệu ngoài phạm vi vào bộ nhớ/log; có thể kết hợp row-level security nếu database và threat model phù hợp.

### 8.3. Quan hệ liên tenant cũng phải bảo vệ

Nếu cho phép `expand=customer,addresses,paymentMethods`, mỗi quan hệ phải có policy riêng. Batch-loader và DataLoader cache không được chia sẻ dữ liệu giữa callers/tenants bằng cache key chỉ chứa `customerId` khi IDs không mang tính toàn cục hoặc quyền phụ thuộc user.

Một resource cha hợp lệ **không tự cho phép** xem mọi resource con. Ngược lại, một order có thể lưu **địa chỉ giao hàng đã chốt** khác với địa chỉ hiện tại của customer: chọn dữ liệu sai còn gây lỗi nghiệp vụ ngoài rủi ro riêng tư.

## 9. Che giấu sự tồn tại tài nguyên: 403 và 404

Khi caller không có quyền xem resource, hai phản hồi có thể được cân nhắc:

- `403 Forbidden`: server hiểu request nhưng từ chối thực hiện.
- `404 Not Found`: server không tìm thấy representation hiện tại **hoặc không muốn tiết lộ sự tồn tại** của target resource.

RFC 9110 cho phép server dùng `404` khi muốn che giấu sự tồn tại của tài nguyên bị cấm, nhưng **không bắt buộc mọi API phải trả 404 thay 403**.

### 9.1. Thiết kế nhất quán cho resource riêng tư

```http
GET /v1/customers/CUS-PRIVATE HTTP/1.1
Authorization: Bearer <other-user-token>
```

Một response an toàn theo chính sách che giấu:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: private, no-store

{
  "type": "https://api.example.org/problems/resource-unavailable",
  "title": "Không tìm thấy tài nguyên",
  "status": 404,
  "code": "RESOURCE_NOT_AVAILABLE"
}
```

Body không nói `"existsButOwnedByAnotherUser"` hay trả ID tenant khác. Với ID thật sự không tồn tại, API có thể dùng **cùng loại lỗi công khai** nếu muốn tránh phân biệt.

### 9.2. 404 không làm API tự động chống dò tài nguyên

Một attacker vẫn có thể:

- So sánh **độ dài** hoặc metadata của response.
- Đo **latency** sau nhiều lần thử.
- Dùng endpoint tìm kiếm, danh sách, aggregate hay `expand` để kiểm tra một ID.
- Quan sát cache hit/miss hoặc cách rate limiter phản hồi.
- So sánh behavior giữa GET, HEAD, PATCH, DELETE cho cùng resource.

Vì vậy, cần **chính sách xuyên endpoint**, kiểm soát error body, response metadata, query privileges, rate limits và theo dõi hành vi dò. Không hứa rằng cùng status `404` sẽ loại bỏ mọi side channel.

## 10. Enumeration: xác nhận một tài khoản có tồn tại cũng là rò rỉ

API đăng ký, đăng nhập, khôi phục mật khẩu hoặc mời người dùng thường nhận email/phone. Nếu trả:

```json
{"error":"EMAIL_NOT_FOUND"}
```

cho tài khoản chưa tồn tại, nhưng:

```json
{"message":"Đã gửi email khôi phục"}
```

cho tài khoản có thật, một người không được phép có thể thử danh sách email để **xác định ai dùng dịch vụ**.

### 10.1. Phản hồi tổng quát theo chính sách

Ví dụ endpoint yêu cầu khôi phục:

```http
POST /v1/account-recovery/requests HTTP/1.1
Host: identity.example.org
Content-Type: application/json

{"email":"person@example.org"}
```

Response giống nhau về thông điệp công khai cho các trường hợp không được phép phân biệt:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store

{
  "message": "Nếu thông tin phù hợp với tài khoản, hướng dẫn sẽ được gửi qua kênh đã đăng ký."
}
```

`202` ở đây là **lựa chọn hợp đồng minh họa** cho việc tiếp nhận yêu cầu xử lý, không phải quy tắc bắt buộc của mọi endpoint khôi phục. Request không có tài khoản khớp có thể **không gửi email nào**; hệ thống vẫn có thể xác nhận đã tiếp nhận yêu cầu để xem xét mà không công bố existence.

### 10.2. Cẩn thận với các tín hiệu khác

Ngay cả khi message giống nhau, khả năng suy đoán vẫn còn nếu:

- Trường hợp có tài khoản chậm hơn rõ rệt do gửi email đồng bộ.
- Một nhánh trả `200`, nhánh kia trả `202` hoặc header khác.
- Lỗi captcha/rate limit áp dụng khác nhau một cách quan sát được.
- Response chứa `userId`, `maskedEmail`, `deliveryChannel` hoặc giá trị `retryAfter` phụ thuộc existence.
- API khác như `/users/check-email` tiết lộ trực tiếp kết quả.

Hãy thiết kế luồng bất đồng bộ và phản hồi thống nhất **nếu threat model yêu cầu**, nhưng không khẳng định có thể thực hiện thời gian phản hồi hằng số hoàn hảo trên hệ thống mạng/phân tán.

### 10.3. Cân bằng bảo mật và khả năng sử dụng

Trong trải nghiệm người dùng đã xác thực và có quyền, thông điệp lỗi cụ thể có thể hợp lệ. Không phải mọi lỗi “email đã được dùng” trong mọi màn hình đều phải bị che giống nhau. **Câu hỏi là người nhận thông điệp có quyền biết sự kiện đó không**, và kẻ tấn công có thể lặp lại truy vấn ở quy mô nào.

## 11. Suy đoán qua lọc, sắp xếp, số lượng và phân trang

Một API có thể không trả field nhạy cảm, nhưng vẫn cho phép suy ra nó qua truy vấn:

```text
GET /v1/customers?riskScoreMin=80
GET /v1/customers?hasOverduePayments=true
GET /v1/customers?sort=-annualSpend
```

Nếu trả danh sách ID, `totalCount` hoặc thứ tự, caller có thể biết khách nào có điểm rủi ro cao hoặc nợ quá hạn, dù body **không có** `riskScore` hay `hasOverduePayments`.

| Tín hiệu | Cách suy đoán | Biện pháp |
| --- | --- | --- |
| Filter predicate | Một ID xuất hiện trong kết quả hay không. | Chỉ cho filter trên thuộc tính caller được phép dùng; áp row authorization trước khi đếm. |
| Sort order | So sánh tương đối giá trị của field nhạy cảm. | Hạn chế sort fields, không chỉ ẩn chúng khỏi body. |
| `totalCount` | Suy ra có bao nhiêu bản ghi thỏa điều kiện. | Xác định quyền xem aggregate; có thể bỏ/giảm độ chính xác theo mục đích. |
| Pagination cursor | Có trang tiếp, vị trí trong tập kết quả, thay đổi theo truy vấn. | Ràng buộc cursor với scope/query, không nhúng dữ liệu nhạy cảm dễ đọc. |
| Facets/grouped counts | Kết hợp nhóm nhỏ để nhận diện người. | Giới hạn nhóm quá nhỏ, mục đích thống kê và truy vấn lặp. |
| Search suggestions | Gợi ý tên/email tồn tại. | Kiểm soát truy vấn, prefix length, quyền và rate limits. |
| Export count | Số dòng được xuất dù file bị rút gọn. | Chỉ xuất và đếm trong phạm vi được ủy quyền. |

**Không phải mọi aggregate đều nhạy cảm.** Thống kê tổng doanh số công khai khác với số người có tình trạng sức khỏe hiếm trong một nhóm nhỏ. Mức bảo vệ cần dựa trên độ nhạy, quy mô tập dữ liệu, khả năng liên kết và đối tượng truy cập.

### 11.1. Nguy cơ suy luận bằng hiệu hai truy vấn

Giả sử endpoint cho phép lọc `city` và `ageRange` và trả `totalCount`. Attacker có thể thực hiện:

```text
Q1: count(city=Hanoi)                    => 101
Q2: count(city=Hanoi, excludes=personA)  => 100
```

Đây là ví dụ **khái niệm về differencing**, không phải cú pháp API bắt buộc. Nếu có thể tạo hai tập chỉ khác một người và đồng thời hỏi một thuộc tính nhạy cảm, các số đếm có thể làm lộ dữ liệu cá nhân. Không nhất thiết phải trả record của người đó để gây rò rỉ.

### 11.2. Giảm độ chính xác không tự bảo vệ mọi truy vấn

Các biện pháp có thể phù hợp tùy nhu cầu:

- Không cung cấp count/facet cho consumer không cần chúng.
- Chỉ tính trên tập dữ liệu caller được phép nhìn thấy.
- Làm tròn hoặc nhóm thống kê; **đánh giá** xem có suy ra được qua các phép trừ hay không.
- Ngưỡng số phần tử tối thiểu trước khi công bố kết quả nhóm, nếu phù hợp.
- Giới hạn số lượng/tần suất truy vấn tương quan và kiểm soát query patterns.
- Cân nhắc cơ chế riêng tư thống kê như **differential privacy** nếu thật sự có yêu cầu công bố aggregate với bảo đảm định lượng; cần thiết kế ngân sách riêng tư và chuyên môn, không chỉ “thêm noise tùy ý”.

Ngưỡng 5 hay 10 bản ghi đôi khi được dùng trong một số hệ thống báo cáo, nhưng **không phải con số chuẩn bảo đảm không tái nhận diện**. Attackers có thể kết hợp nguồn ngoài hoặc truy vấn chồng lấn; phải đánh giá ở mức toàn bộ hệ thống.

## 12. Suy đoán qua độ dài response, timing và lỗi

Ngay cả với cùng status/body public, các tín hiệu phụ vẫn có thể khác nhau.

### 12.1. Response timing

Ví dụ request tìm tài khoản:

```text
Không có tài khoản:  12 ms
Có tài khoản:       180 ms vì hệ thống gọi dịch vụ kiểm tra bổ sung
```

Một quan sát đơn lẻ không đáng tin vì latency mạng có nhiễu, nhưng **hàng nghìn mẫu** có thể giúp attacker phân biệt hai nhóm. Cần rà soát các nhánh khác biệt mạnh, cân nhắc xử lý bất đồng bộ, caching policy và giới hạn truy vấn.

Không nên đơn giản chèn `sleep(200ms)` rồi khẳng định đã có “constant-time API”. Trên hệ phân tán, hàng đợi, cache, mạng và tải thay đổi; việc thêm độ trễ cố định có thể làm giảm SLO mà vẫn không che được sự khác biệt.

**Đối với so sánh secret/MAC có rủi ro timing**, dùng hàm so sánh theo thời gian không phụ thuộc nội dung của thư viện mật mã phù hợp, thay vì tự viết vòng lặp so byte rồi dừng ở ký tự đầu khác nhau. Đây là một phạm vi khác với cố ép toàn bộ HTTP endpoint chạy cùng số mili-giây.

### 12.2. Response length và compression

Nếu resource tồn tại trả body 1 KB còn resource bị ẩn trả 200 B, attacker có thể quan sát kích thước hoặc hành vi nén. Cơ chế bảo mật nên **không phát nội dung trái quyền từ đầu**; việc padding mọi response có thể được cân nhắc cho threat model đặc thù nhưng không phải giải pháp thay authorization.

Khi dữ liệu bí mật và dữ liệu do attacker kiểm soát nằm trong một ngữ cảnh nén có thể quan sát kích thước, cần xem xét nguy cơ side channel qua compression. Với ứng dụng thông thường, biện pháp cơ bản vẫn là **không phản chiếu secrets, tách dữ liệu, bảo vệ TLS và giới hạn truy cập**.

### 12.3. Header cũng là kênh thông tin

Các header/metadata có thể làm lộ:

- `Location`: URI của tài nguyên mà caller chưa được phép biết.
- `ETag`/`Last-Modified`: thông tin thay đổi/trạng thái/version của representation.
- `Link` và pagination `next`: có thêm tài nguyên hay không.
- `X-Debug-*` hoặc trace headers: hạ tầng, shard, user ID hoặc chi tiết nội bộ.
- `Content-Length`/`Content-Disposition`: kích thước, tên file hoặc nhận diện tài nguyên.
- `Retry-After`: có thể giúp suy hoạt động hoặc rate-limit state nếu scope không đúng.

Một response “đã che JSON” vẫn có thể làm lộ dữ liệu qua các kênh này. Cần review **toàn bộ HTTP response**, không chỉ body.

## 13. Bảo mật query linh hoạt: fields, expand, GraphQL và tìm kiếm

API cho client chọn field có thể giúp tối thiểu hóa:

```text
GET /v1/orders?fields=id,status,totalMinor
```

Nhưng nếu server cho phép:

```text
GET /v1/orders?fields=id,internalMargin,customer.ssn
```

thì đây là **lỗ hổng phân quyền thuộc tính**, không phải tính năng tối ưu dữ liệu.

### 13.1. Allowlist theo consumer và ngữ cảnh

1. Xác định danh mục field công khai/được cấp quyền.
2. Validate từng field được yêu cầu, kể cả nested field.
3. Kiểm tra quyền trên resource trước khi trả field.
4. Nếu không cho phép field, **từ chối hoặc lược bỏ theo chính sách đã công bố**, không âm thầm gửi dữ liệu nhạy cảm.
5. Nếu field bị lược bỏ, đừng để metadata cho biết giá trị thật hoặc quá trình mask.

### 13.2. Quan hệ mở rộng có thể rò thông tin gián tiếp

`expand=customer`, `expand=address`, `expand=paymentMethods` cần authorization riêng. Một link đến related resource hoặc một mảng rỗng cũng có thể xác nhận **sự tồn tại hoặc vắng mặt của quan hệ**.

Không cho phép traversal vòng hoặc vô hạn vì còn nguy cơ **lộ dữ liệu và từ chối dịch vụ**. Giới hạn độ sâu, số quan hệ, cost budget, số trang và kiểm tra quyền trong từng resolver/batch loader.

### 13.3. GraphQL không tự giải quyết thuộc tính nhạy cảm

GraphQL cho phép client yêu cầu các trường đã định nghĩa trong schema, nhưng resolver vẫn phải kiểm tra **object-level và field-level permissions**. Schema introspection, filter arguments, error paths, nested relationships và aggregate resolvers cũng có thể tạo kênh suy đoán. Cần query cost/depth limits, role-based schema visibility khi phù hợp và kiểm thử quyền từng field.

## 14. Cache và CDN: rò dữ liệu giữa người dùng dù code backend đúng

Một API trả representation riêng:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"id":"CUS-1042","displayName":"Nguyễn An"}
```

Đây là chính sách **bảo thủ** nhằm giảm nguy cơ lưu thông tin riêng tư. `no-store` yêu cầu cache không lưu theo chỉ thị; `private` ngăn shared cache lưu response theo quy tắc. `no-cache` **khác** `no-store`: `no-cache` cho phép lưu trong những điều kiện nhất định nhưng yêu cầu revalidation trước khi tái sử dụng.

### 14.1. Chìa khóa cache phải phản ánh scope quyền

Nếu CDN cache `GET /v1/orders/ORD-1` theo URL nhưng **bỏ qua Authorization/caller context**, user B có thể nhận response của user A. Việc chỉ mask email trong body **không sửa** lỗi isolation.

Phòng tránh:

- Không đưa response cá nhân vào shared cache nếu chưa có thiết kế an toàn rõ ràng.
- Dùng `Cache-Control` phù hợp loại dữ liệu, và cấu hình CDN/gateway không “override” sai.
- Nếu có cache nội bộ cho dữ liệu theo quyền, key phải ràng buộc **tenant, identity/policy variant** khi cần; invalidation cũng phải đúng scope.
- Cẩn trọng với `Vary`: nó mô tả các **request header fields** ảnh hưởng representation, không thay thế authorization hay tenant isolation.
- Kiểm tra cache behavior sau logout, thay đổi quyền, projection `fields`/`expand` và đổi `ETag`.

### 14.2. ETag và 304 vẫn phải áp quyền

`ETag` là validator cho representation; `304 Not Modified` không chứa representation mới. Tuy nhiên, conditional GET **không được bỏ qua kiểm tra quyền** chỉ vì client gửi `If-None-Match` khớp. Một user không có quyền không thể nhận `304` như bằng chứng rằng resource của người khác có version đúng.

Nếu quyền đọc bị thu hồi, server phải xử lý request theo chính sách mới trước khi ra quyết định cache/revalidation. Validator theo representation và scope không được bị tái sử dụng giữa các user trái phép.

## 15. Logs, metrics, traces và thông báo lỗi cũng cần tối thiểu hóa

Một API có thể trả dữ liệu an toàn nhưng vẫn ghi:

```text
INFO request token=<raw-access-token> email=an@example.org
INFO response {"cardNumber":"...","passwordResetCode":"..."}
```

Nếu log được tập trung cho nhiều đội, dữ liệu nhạy cảm có thể lan tới hệ thống khác với thời hạn lưu dài hơn dữ liệu gốc.

### 15.1. Nguyên tắc logging

| Dữ liệu | Cách xử lý nên cân nhắc |
| --- | --- |
| `Authorization`, cookie phiên, refresh token, API key | **Không log raw credential**; redact ở gateway/APM và ứng dụng. |
| Password, OTP, recovery code, private key | Không ghi vào log hoặc trace. |
| Email/phone/địa chỉ | Chỉ ghi nếu có mục đích vận hành rõ, có kiểm soát quyền/retention; ưu tiên correlation ID. |
| Request body | Không mặc định log toàn bộ; giới hạn theo endpoint/field và tính nhạy cảm. |
| Problem Details `detail` | Không nhúng stack trace, SQL, secret hoặc dữ liệu tenant khác. |
| Metrics labels | Không dùng user ID/token/email dưới dạng label cardinality cao/không kiểm soát. |
| Correlation ID | Dùng mã opaque không mang PII; bảo vệ khả năng truy vấn ngược trong hệ log. |

Thay vì log thông tin đầy đủ:

```json
{
  "requestId": "req-a71b",
  "route": "GET /v1/customers/{id}",
  "responseStatus": 404,
  "durationMs": 23,
  "publicErrorCode": "RESOURCE_NOT_AVAILABLE"
}
```

Đây là ví dụ log đã giảm chi tiết. Trong một số nghiệp vụ, hệ thống audit riêng cần ghi actor, mục đích, tài nguyên và quyết định phân quyền ở mức đủ đối soát, với **quyền truy cập và retention nghiêm ngặt**. Không hiểu “không log PII” là “không cần audit” trong mọi hệ thống.

### 15.2. Lỗi 4xx/5xx không được làm lộ dữ liệu nội bộ

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.org/problems/access-denied",
  "title": "Không thể thực hiện thao tác",
  "status": 403,
  "code": "ACCESS_DENIED"
}
```

Problem Details theo RFC 9457 hỗ trợ một khuôn dạng lỗi chung; `code` là extension của API. Không phản chiếu `userEmail`, tenant ID nội bộ hay tên database trong `detail` để “giúp debug”. Log/tracing nội bộ có thể giữ nguyên nhân chi tiết nếu được bảo vệ và có chính sách rõ.

## 16. Thiết kế API mẫu: ba lớp representation của khách hàng

Giả sử Orders API có ba use cases khác nhau:

1. Customer tự xem thông tin tài khoản của mình.
2. Nhân viên hỗ trợ xem thông tin cần xác minh và xử lý yêu cầu.
3. Đối tác vận chuyển lấy thông tin cần thiết cho **một chuyến giao được phân công**.

**Không nên tạo một endpoint trả toàn bộ dữ liệu rồi hy vọng UI tự che theo vai trò.** Một cách thiết kế là các read models/representations riêng, với authorization tại server.

### 16.1. Người sở hữu: thông tin theo quyền của chính mình

```http
GET /v1/me/profile HTTP/1.1
Authorization: Bearer <customer-access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "CUS-1042",
  "displayName": "Nguyễn An",
  "email": "an@example.org",
  "preferredLocale": "vi-VN"
}
```

Ngay cả endpoint `/me` cũng phải xác minh token, quyền và trạng thái tài khoản; nó không được tiết lộ dữ liệu ngoài mục đích cho chủ thể chưa có quyền. Thông tin mật như password hash không nên xuất hiện.

### 16.2. Nhân viên hỗ trợ: chỉ thông tin đủ xác minh

```http
GET /v1/support/customers/CUS-1042/summary HTTP/1.1
Authorization: Bearer <support-access-token>
Accept: application/json
```

```json
{
  "customerId": "CUS-1042",
  "displayName": "Nguyễn An",
  "contactHint": "••••4321",
  "openCases": 1
}
```

`openCases` là ví dụ aggregate **chỉ hợp lệ nếu support agent được phép biết**. Một nhân viên hỗ trợ không có quyền đọc profile cụ thể vẫn phải bị từ chối dù có scope chung `support:read`.

### 16.3. Đối tác giao hàng: một read model gắn với chuyến giao

```http
GET /v1/deliveries/DEL-19/contact HTTP/1.1
Authorization: Bearer <delivery-partner-access-token>
```

```json
{
  "deliveryId": "DEL-19",
  "recipientDisplayName": "Nguyễn An",
  "deliveryAddress": {
    "city": "Hà Nội",
    "street": "Địa chỉ minh họa"
  },
  "contactChannel": "/v1/deliveries/DEL-19/call-recipient"
}
```

Ở đây, API có thể cung cấp **kênh liên hệ trung gian** thay vì số điện thoại đầy đủ, nếu chức năng và hệ thống hỗ trợ. Endpoint phải xác minh partner được phân công cho `DEL-19`, chỉ còn quyền trong thời hạn/tình trạng chuyến giao được phép và có quota phù hợp.

### 16.4. Đừng chỉ dùng tên endpoint để bảo đảm riêng tư

Tên `/summary` hoặc `/contact` không tự quyết định nội dung an toàn. Cần schema, test, server-side authorization, thời hạn truy cập, audit và kiểm soát side effects. Nếu đối tác không còn được phân công chuyến giao, **quyền truy cập phải thay đổi**, không phụ thuộc việc họ đã biết URI trước đó.

## 17. Pseudo-code: phân quyền và projection theo allowlist

Đoạn TypeScript dưới đây minh họa tư duy thiết kế, **không phải thư viện có thể chạy nguyên trạng**:

```typescript
type Actor = {
  userId: string;
  tenantId: string;
  scopes: Set<string>;
};

type CustomerRecord = {
  id: string;
  tenantId: string;
  ownerUserId: string;
  displayName: string;
  email: string | null;
  phone: string | null;
  internalRiskScore: number;
  passwordHash: string;
};

function projectOwnProfile(customer: CustomerRecord) {
  // Explicit allowlist: không dùng {...customer} rồi xóa vài field.
  return {
    id: customer.id,
    displayName: customer.displayName,
    email: customer.email
  };
}

function safePhoneHint(phone: string | null): string | null {
  if (phone === null) return null;
  // Demo: input được chuẩn hóa riêng theo contract trước bước này.
  const digits = phone.replace(/[^0-9]/g, "");
  if (digits.length < 4) return null;
  return "••••" + digits.slice(-4);
}

function projectSupportSummary(customer: CustomerRecord) {
  return {
    customerId: customer.id,
    displayName: customer.displayName,
    contactHint: safePhoneHint(customer.phone)
  };
}

async function readCustomer(
  customerId: string,
  actor: Actor,
  view: "own" | "support"
) {
  const customer = await repository.findByIdAndTenant(
    customerId,
    actor.tenantId
  );
  if (!customer) throw resourceNotAvailable();

  if (view === "own") {
    if (customer.ownerUserId !== actor.userId) {
      throw resourceNotAvailable();
    }
    return projectOwnProfile(customer);
  }

  // Quyền hỗ trợ chỉ là điều kiện đầu; phải kiểm tra case assignment
  // hoặc purpose-based policy trên customer cụ thể.
  if (!actor.scopes.has("support:read") ||
      !await hasActiveSupportAssignment(actor, customer)) {
    throw resourceNotAvailable();
  }
  return projectSupportSummary(customer);
}
```

### 17.1. Tại sao không làm `JSON.stringify(ormEntity)`?

ORM entity có thể bổ sung `passwordHash`, `internalRiskScore` hoặc quan hệ mới trong tương lai. Nếu API serialize trực tiếp object hoặc dùng “spread rồi delete vài field”, mỗi thay đổi model nội bộ có nguy cơ trở thành lộ dữ liệu. **Explicit allowlist DTO/serializer** làm field mới mặc định không được trả cho đến khi có quyết định công khai phù hợp.

### 17.2. Giới hạn của ví dụ

Hàm `safePhoneHint` chỉ minh họa che phần cuối, **không phải thuật toán chuẩn cho số điện thoại quốc tế**. Cần định dạng, validation và chính sách vùng cụ thể; nếu caller không được biết có số điện thoại hay không, không được trả `null`/hint theo cách xác nhận existence. Đoạn code cũng chưa có request authentication middleware, chống rate limit, tracing, response cache hay session lifecycle.

Trong production, nên chỉ lấy những cột cần thiết khi có thể, tránh kéo `passwordHash` vào memory nếu endpoint không dùng. Nếu dùng caching nội bộ, cache key phải chứa tenant và ngữ cảnh quyền thích hợp. Quy tắc support assignment cần kiểm tra trên dữ liệu có thẩm quyền và đồng bộ với xử lý thu hồi quyền.

## 18. Contract và OpenAPI 3.1: mô tả những gì được phép thấy

Một đặc tả rút gọn có thể tách schema theo **representation purpose** thay vì một DTO chứa đủ mọi field rồi đánh dấu tùy chọn.

```yaml
openapi: 3.1.0
info:
  title: Customer Privacy API
  version: 1.0.0
servers:
  - url: https://api.shop.example/v1
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    OwnProfile:
      type: object
      additionalProperties: false
      required: [id, displayName]
      properties:
        id:
          type: string
        displayName:
          type: string
        email:
          type: [string, "null"]
          format: email
          description: >
            Chỉ dành cho owner và use case được cấp quyền.
    SupportCustomerSummary:
      type: object
      additionalProperties: false
      required: [customerId, displayName]
      properties:
        customerId:
          type: string
        displayName:
          type: string
        contactHint:
          type: [string, "null"]
          description: >
            Mã gợi ý liên hệ đã che; không được dùng như số điện thoại.
    Problem:
      type: object
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        code:
          type: string
paths:
  /me/profile:
    get:
      summary: Đọc profile của chính caller
      security:
        - bearerAuth: []
      responses:
        "200":
          description: Profile trong phạm vi quyền của caller
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/OwnProfile"
        "401":
          description: Không có credential hợp lệ
  /support/customers/{customerId}/summary:
    get:
      summary: Tóm tắt khách hàng theo phân công hỗ trợ
      security:
        - bearerAuth: []
      parameters:
        - name: customerId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Chỉ thông tin tối thiểu phục vụ hỗ trợ
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/SupportCustomerSummary"
        "404":
          description: Không có tài nguyên khả dụng trong phạm vi quyền
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
```

Đây là **OpenAPI minh họa**, không gồm toàn bộ authentication scheme, quyền mục đích, rate limits, retention và audit. Schema nói những field có thể xuất hiện; **không tự thực thi ownership/tenant authorization**. Các ràng buộc “chỉ owner đọc”, “support cần case assignment” và “không lộ email khi khác tenant” phải được triển khai và kiểm thử ở runtime.

### 18.1. Tách public schema và private schema

Một sai lầm dễ gặp là định nghĩa `Customer` gồm email, phone, address, riskScore rồi dùng cùng schema cho mọi endpoint, dựa vào các field optional. Điều đó làm consumer nhầm field được phép, mở rộng attack surface và khiến code generator tạo model không đúng mục đích. Khi những use case có quyền khác nhau rõ, **schema/operation riêng** thường dễ audit hơn.

### 18.2. Masked fields phải có tên và semantics riêng

Nếu API trả `phoneHint`, cần ghi:

- Nó là **chuỗi hiển thị**, không đủ để liên hệ hoặc so khớp danh tính.
- Dạng hiển thị có thể thay đổi theo locale/chính sách, không nên parse như số.
- Nó có được trả khi số điện thoại không tồn tại hoặc caller không có quyền hay không?
- Có được dùng để quyết định nghiệp vụ không? Thường **không**.

Đừng công bố `phone` là “format phone chuẩn” rồi gửi `••••4321`; đó là **hai loại dữ liệu khác nhau**.

## 19. Bảo vệ quyền riêng tư khi xuất dữ liệu và gửi webhook

Rò rỉ không chỉ xảy ra với GET. Export CSV, report PDF, webhook và event bus có thể đưa cùng dữ liệu sang hệ thống khác có **chính sách lưu trữ/đọc khác**.

### 19.1. Từ chối export toàn bộ nếu chỉ cần tổng hợp

Nếu đối tác yêu cầu tổng doanh số theo ngày, API không nên mặc định phát file chứa từng email, số điện thoại và địa chỉ giao. Một representation phù hợp hơn:

```json
{
  "day": "2026-11-27",
  "currency": "VND",
  "orderCount": 124,
  "totalMinor": 92800000
}
```

Tuy nhiên, aggregate ở nhóm nhỏ vẫn có thể rò thông tin; cần cân nhắc mục đích và tính dễ tái nhận diện.

### 19.2. Webhook chỉ mang dữ liệu sự kiện cần thiết

```json
{
  "eventId": "EV-91",
  "eventType": "order.paid",
  "resourceId": "ORD-1042",
  "occurredAt": "2026-11-27T08:20:00Z"
}
```

Đối tác có thể tra thêm thông tin bằng API đã phân quyền nếu thực sự cần. Không đưa toàn bộ customer profile vào mọi webhook chỉ để “tiết kiệm một request”, nhất là khi queue, dead-letter, retry logs hoặc hệ thống nhận webhook có retention dài.

### 19.3. Chữ ký không làm payload ít nhạy cảm hơn

Webhook có HMAC/chữ ký chỉ giúp receiver kiểm tra nguồn và toàn vẹn theo cơ chế phù hợp; nó **không mã hóa** payload. TLS bảo vệ khi truyền trên các đoạn đường được thiết lập đúng, còn payload vẫn có thể bị log hoặc lưu ở downstream. Cần giới hạn dữ liệu ngay từ khi tạo event.

## 20. Privacy by design xuyên vòng đời dữ liệu

Một bản ghi có thể xuất hiện ở nhiều giai đoạn:

```mermaid
flowchart LR
    I["Client gửi input"] --> P["API xử lý"]
    P --> D["Database"]
    P --> C["Cache"]
    P --> L["Logs/traces"]
    D --> E["Export/Analytics"]
    P --> W["Webhook/Event"]
    E --> R["Retention/Deletion"]
    L --> R
    W --> R
```

**Data minimization áp dụng ở mọi nhánh**, không chỉ tại HTTP response. Câu hỏi cho mỗi bản sao dữ liệu:

- Có mục đích đã xác định và quyền xử lý phù hợp không?
- Có cần toàn bộ field, hay chỉ identifier/aggregate?
- Ai có quyền đọc, trong bao lâu?
- Dữ liệu có được mã hóa, audit và xóa theo chính sách không?
- Có bên nhận thứ ba nào cần được kiểm tra scope và retention?
- Việc xóa/chỉnh sửa ở nguồn có được phản ánh trong cache, backup, export và event consumers theo khả năng/qui định không?

Không khẳng định một chính sách retention hoặc căn cứ pháp lý phổ quát chỉ từ thiết kế API: yêu cầu cụ thể phụ thuộc quốc gia, lĩnh vực, loại dữ liệu và tổ chức. Nhưng bất kể bối cảnh, **thu thập và nhân bản ít dữ liệu hơn** thường giúp giảm phạm vi phải bảo vệ.

### 20.1. Tách dữ liệu sản phẩm khỏi dữ liệu phục vụ debug

Đội vận hành có thể cần biết lỗi `PAYMENT_PROVIDER_TIMEOUT`, request ID và latency, nhưng không cần nội dung thẻ hoặc mã xác thực của người dùng. Xây cấu trúc logging có kiểm soát giúp giải quyết sự cố mà không phụ thuộc việc bật “log toàn bộ request”.

## 21. Khả năng tương thích khi thay chính sách hiển thị

Bảo vệ riêng tư có thể dẫn đến thay response; tuy nhiên **giảm dữ liệu cũng là thay đổi hợp đồng** mà consumer cần biết.

| Thay đổi | Nguy cơ |
| --- | --- |
| Bỏ field `email` khỏi summary | Client cũ có thể hiển thị lỗi hoặc gửi email sai luồng. |
| Đổi `phone` thành `phoneHint` | Kiểu/semantics khác; client không được gửi hint để liên hệ. |
| Trả `404` thay `403` để che tồn tại | Client và monitoring phải thay cách phân nhánh; cần đánh giá hậu quả. |
| Bỏ `totalCount` hoặc làm tròn count | UI phân trang/report có thể tính sai nếu không hiểu hợp đồng mới. |
| Thay default projection | Client không truyền `fields` có thể mất dữ liệu. |
| Thêm field nhạy cảm mới vào model | Serializer/auto schema có thể lộ nếu không dùng allowlist. |
| Bổ sung resource-level authorization | Những truy vấn trước đây lọt qua có thể bắt đầu nhận `403/404`; cần hỗ trợ migration hợp lệ, không bỏ bảo vệ. |
| Đổi cache policy | Tăng/giảm hiệu năng và khả năng offline; cần kiểm thử CDN/client caches. |

Không được duy trì lỗ hổng bảo mật chỉ vì “client cũ đang dùng”. Hãy thiết kế migration, thông báo, API version/deprecation và đường truy cập **được cấp quyền** khi có nhu cầu hợp lệ; không phát dữ liệu ngoài quyền để giữ backward compatibility.

### 21.1. Mức quyền cần được kiểm tra trên API thực

Ẩn field trên frontend hoặc thay UI **không phải** thay đổi policy server. Nếu response vẫn mang dữ liệu nhạy cảm, người dùng có thể xem qua Network tab hoặc gọi trực tiếp endpoint. Contract tests phải kiểm **JSON thật**, headers và side effects qua gateway.

## 22. Kiểm thử giảm rò rỉ và khả năng suy đoán

| Test | Thiết lập | Kỳ vọng |
| --- | --- | --- |
| Cross-tenant object | User A yêu cầu order tenant B | Không trả object; `403/404` theo policy, không rò existence. |
| Masking không thay authorization | User không có quyền request masked payment method | Không trả bốn số cuối hoặc metadata tài khoản. |
| Field-level access | Support yêu cầu `internalRiskScore` | Không nhận giá trị, kể cả qua `fields`/`expand`. |
| Server serialization | ORM model thêm `passwordHash` | Field không xuất hiện trong mọi public DTO. |
| Null/omission semantics | Caller không được đọc `phone` | Không lộ existence qua `null`/hint ngoài policy. |
| Generic account recovery | Email tồn tại/không tồn tại | Response công khai phù hợp cùng contract, không tạo enumeration rõ rệt. |
| Query inference | Caller lọc/sort theo field nhạy cảm | Bị cấm hoặc kết quả bảo đảm không làm lộ thuộc tính. |
| Count difference | Hai query aggregate chỉ khác một người | Không thể suy nhạy cảm ngoài chính sách công bố. |
| Related object expansion | Expand `customer.paymentMethods` | Không trả relation/IDs trái quyền. |
| Cursor isolation | Cursor của user A dùng bởi B | Từ chối hoặc không truy cập tập dữ liệu của A. |
| Shared cache | A gọi trước, B gọi cùng URI | B không nhận response của A; kiểm tra `Cache-Control`. |
| Conditional GET | B gửi ETag của tài nguyên A | Không được nhận `304` như tín hiệu tồn tại nếu không có quyền. |
| Logs/traces | Request có token, PII, reset code | Credentials/PII nhạy cảm không bị ghi ngoài policy. |
| Gateway error | Proxy trả HTML/5xx | Không chứa payload người dùng/stack trace/trust details. |
| Export | Đối tác xuất báo cáo tổng hợp | Không có email, phone, địa chỉ nếu mục đích không cần. |
| Webhook | Order.paid event được retry | Payload tối thiểu, không đưa dữ liệu nhạy cảm vào dead-letter/log. |
| Timing | Truy vấn ID tồn tại/không tồn tại nhiều lần | Rà soát chênh lệch có thể khai thác, có monitoring/rate limit; không hứa hoàn hảo. |
| Revocation | Support mất phân công xử lý case | Quyền đọc object/field chấm dứt theo SLA đã quy định. |

### 22.1. Kết hợp kiểm thử chức năng và kiểm thử an ninh

Một snapshot test JSON đơn lẻ không chứng minh tránh được enumeration. Cần thử nhiều **vai trò, tenant, trạng thái resource, phiên bản token, bộ lọc, trang và response từ gateway**. Đồng thời, test masking mà không kiểm quyền vẫn bỏ sót BOLA/BOPLA.

### 22.2. Theo dõi hành vi dò dữ liệu

Những dấu hiệu có thể đáng theo dõi:

- Số lượng lớn `404/403` trên nhiều resource IDs.
- Query với rất nhiều filter kết hợp hoặc liên tục thay một tham số.
- Các lời gọi recovery/register từ một nguồn với nhiều email.
- Truy vấn `fields`/`expand` lặp lại vào field không hỗ trợ.
- Truy cập cache/cursor bất thường qua tenant.
- Độ lệch latency và tỷ lệ response đặc biệt tăng sau release.

Không nên ghi nguyên email, ID khách hoặc query nhạy cảm vào metrics labels để đo những hành vi này. Dùng các khóa/tín hiệu tổng hợp, pseudonymous identifiers được quản trị và cơ chế điều tra có quyền phù hợp.

## 23. Case study: không lộ email nhưng vẫn lộ tình trạng khách hàng

### 23.1. Bối cảnh

Một API B2B trả danh sách khách hàng trong tenant, với `email` và `phone` đã bị loại khỏi response. Sau đó đội phát triển bổ sung:

```text
GET /v1/customers?hasOutstandingDebt=true&includeTotal=true
```

Hệ thống xác thực partner nhưng chỉ kiểm scope `customers:read`, không giới hạn dữ liệu theo tenant thực trong query và vẫn cho filter trên thuộc tính tài chính nhạy cảm.

### 23.2. Điều có thể bị suy ra

Partner A không thấy địa chỉ hay số điện thoại của tenant B, nhưng bằng cách thử các customer IDs/filter có thể biết:

- Một customer ID có tồn tại trong hệ thống hay không.
- Khách đó có khoản nợ chưa thanh toán hay không.
- Số khách thuộc một nhóm tài chính cụ thể.
- Khi nào dữ liệu thay đổi nếu lặp query theo thời gian.

Chỉ bỏ `email`/`phone` không giải quyết được vì **vấn đề nằm ở object-level authorization và query semantics**.

### 23.3. Thiết kế lại

1. Áp tenant predicate từ identity tin cậy **ngay trong truy vấn**, không nhận tenant tùy ý.
2. Chỉ cho phép filter/sort/aggregate theo field mà consumer được ủy quyền sử dụng.
3. Không trả `totalCount` có độ nhạy cao nếu use case không cần; đánh giá nhóm nhỏ/differencing nếu công bố aggregate.
4. Tách public/partner summary khỏi internal financial view theo schema/DTO riêng.
5. Với resource ID ngoài quyền, trả lỗi an toàn theo policy; kiểm tra cả status/body/headers/timing và endpoint liên quan.
6. Cấu hình cache theo scope và quyền, không dùng chung cached representation giữa tenants.
7. Giới hạn query rate/cost, phân tích dấu hiệu enumeration mà không log raw PII.
8. Thực hiện contract/security tests cho nhiều tenants, IDs, field projections, filters, export và webhook.

### 23.4. Kết quả mong muốn

Partner chỉ truy vấn được tập khách và thuộc tính đã được cho phép; các trang, tổng số, sort, links và lỗi **không trở thành kênh rò rỉ dữ liệu tenant khác**. Data minimization và phân quyền phải đi cùng nhau từ truy vấn đến HTTP response.

## 24. Bài tập vận dụng

**Bài 1 — Masking hay authorization?** User A không có quyền xem thẻ của user B. Server định trả `{"card":"****4321"}`. Vì sao việc che bốn chữ số đầu vẫn có thể sai?

**Bài 2 — Response tối thiểu.** Màn hình danh sách giao hàng cần mã vận đơn, trạng thái và tên người nhận. API trả thêm ngày sinh, email và ghi chú đánh giá rủi ro. Đề xuất một representation phù hợp hơn.

**Bài 3 — Null hoặc vắng mặt.** Với caller không được đọc số điện thoại, `{"phone":null}` có thể tiết lộ điều gì so với bỏ field? Tại sao cần contract rõ?

**Bài 4 — 403 và 404.** Người dùng gửi GET một order thuộc tenant khác. Khi nào có thể trả `404` thay `403`? Còn cần bảo vệ những kênh nào?

**Bài 5 — Account enumeration.** Endpoint recovery trả `404 EMAIL_NOT_FOUND` cho email không tồn tại và `200 EMAIL_SENT` cho email có thật. Rủi ro gì? Đề xuất một contract an toàn hơn.

**Bài 6 — Timing.** Dù recovery trả cùng body, nhánh tài khoản tồn tại cần 300 ms, nhánh không tồn tại chỉ 10 ms. Có thể bị suy đoán không? Vì sao thêm `sleep(290ms)` chưa phải giải pháp tuyệt đối?

**Bài 7 — Filter inference.** API không trả `riskScore` nhưng cho lọc `riskScoreMin=80` và trả IDs. Có còn rò thông tin không?

**Bài 8 — Đếm kết quả.** API trả tổng số khách trong nhóm nhỏ; caller có thể xây hai filter chỉ khác một khách. Rủi ro gì và một vài cách hạn chế?

**Bài 9 — Fields/expand.** Client thêm `fields=internalNotes` hoặc `expand=paymentMethods`. Vì sao tên field có thật trong database không đủ để cho phép trả?

**Bài 10 — Shared cache.** CDN cache GET profile theo URI, bỏ Authorization/caller context. Dù body đã che phone, điều gì có thể xảy ra?

**Bài 11 — Conditional GET.** User A có ETag của một resource. User B không có quyền nhưng gửi `If-None-Match` khớp ETag. Server có được trả `304` mà không kiểm quyền không?

**Bài 12 — Logs.** API trả response sạch nhưng log raw `Authorization` và request body chứa OTP. Các rủi ro và biện pháp khắc phục?

**Bài 13 — Pseudonymization.** Một báo cáo thay email bằng `PSE-123` nhưng còn bảng ánh xạ và ngày giao dịch chính xác. Có thể gọi là dữ liệu vô danh tuyệt đối không?

**Bài 14 — Webhook.** Event `order.paid` gửi đầy đủ tên, số điện thoại, địa chỉ, phương thức thanh toán cho đối tác chỉ cần order ID và trạng thái. Đề xuất payload an toàn hơn.

**Bài 15 — Bảo mật so với tương thích.** Client cũ đang đọc `email` từ summary endpoint; một lần audit phát hiện field trái mục đích. Bạn xử lý migration thế nào mà không tiếp tục lộ dữ liệu?

<details>
<summary>Gợi ý đáp án</summary>

1. Người không có quyền biết phương thức thanh toán vẫn không được nhận suffix; masking không thay object/field authorization và còn xác nhận sự tồn tại.
2. Chỉ trả `shipmentId`, `status` và `recipientDisplayName` theo quyền trên chuyến giao. Những dữ liệu không cần cho mục đích hiển thị phải loại khỏi DTO.
3. `null` có thể cho biết field được xem xét nhưng không có giá trị, trong khi bỏ field không cho phép suy ra trạng thái nếu contract định nghĩa đúng. Cần policy nhất quán cho thiếu dữ liệu và dữ liệu không được phép xem.
4. `404` có thể che existence theo chính sách và RFC 9110. Vẫn cần bảo vệ headers, body, response size, timing, query counts, cache và các endpoints khác.
5. Caller có thể dò danh sách email có tài khoản. Dùng response công khai chung, ví dụ `202` với thông điệp điều kiện; kiểm soát timing, quota và không phát metadata phân biệt.
6. Có thể, nhất là qua nhiều mẫu. Thêm sleep cố định không loại bỏ jitter, cache, queue và các tín hiệu khác; cần giảm chênh lệch nhánh, xử lý bất đồng bộ, rate limits và kiểm thử thực.
7. Có. Tập IDs trả về cho biết những khách đáp ứng điều kiện `riskScore ≥ 80`. Filter/sort cũng cần authorization, không chỉ response fields.
8. Differencing cho phép suy thuộc tính một người khi so hai tập gần giống. Giảm/bỏ count khi không cần, kiểm soát nhóm nhỏ và truy vấn chồng lấn; với dữ liệu thống kê đặc thù cân nhắc differential privacy được thiết kế đúng.
9. Quyền phải được áp trên object, field và relationship; database schema không quyết định API authorization. Nên dùng allowlist/projection và policy theo caller.
10. B có thể nhận tên, trạng thái hoặc dữ liệu riêng của A; suffix đã che không khắc phục cross-user leak. Cần cache policy và key đúng scope hoặc không dùng shared caching.
11. Không. Conditional GET vẫn phải kiểm tra quyền trước khi trả validator/`304`; response `304` có thể tiết lộ sự tồn tại/phiên bản.
12. Token/OTP có thể bị người xem log sử dụng hoặc bị lộ qua APM/backup. Redact secrets ở mọi tầng, hạn chế body logging, thiết kế audit tối thiểu và retention/permissions.
13. Không. Vẫn có khả năng liên kết/tái nhận diện qua bảng ánh xạ và các thuộc tính khác; dữ liệu cần bảo vệ theo rủi ro còn lại.
14. Gửi `eventId`, `eventType`, `orderId`, `occurredAt`; đối tác tra cứu chi tiết bằng API phân quyền nếu thật sự cần. Chữ ký webhook không thay minimization.
15. Đóng đường rò dữ liệu, thông báo thay đổi, cấp representation mới cho consumer được phép và kế hoạch migration/version nếu cần; không giữ field trái quyền chỉ để client cũ hoạt động.

</details>

## 25. Checklist khi phát hành API có dữ liệu riêng tư

1. **Purpose:** mỗi endpoint có mục đích truy cập rõ, consumer thực sự cần những field nào?
2. **Threat model:** dữ liệu, thuộc tính, quan hệ và kênh suy đoán nào cần bảo vệ?
3. **Authentication:** credential được xác minh, không tin danh tính hay tenant tự khai?
4. **Authorization:** operation, object, field, relationship và purpose được kiểm tra đồng bộ?
5. **Tenant isolation:** truy vấn, batch-loading, cursor, cache và export có ràng buộc scope từ nguồn tin cậy?
6. **Default deny:** field mới trong database không tự xuất hiện trong response?
7. **Masking:** có đúng mục đích, không lộ suffix/metadata khi caller chưa được quyền? Tên field thể hiện giá trị đã che?
8. **Omission/null:** biểu diễn không có dữ liệu khác với không được phép đọc theo policy nhất quán?
9. **Enumeration:** registration, recovery, login, object lookup, status/error body và timing có bị dùng để dò dữ liệu?
10. **Query inference:** filter, sort, counts, facets, pagination, cursor, search, GraphQL có lộ thuộc tính bị cấm không?
11. **HTTP metadata:** `Location`, `ETag`, `Last-Modified`, `Link`, response length và debug headers có tiết lộ gì không?
12. **Cache:** có dùng `Cache-Control`/`Vary` đúng, ngăn shared-cache cross-user, kiểm quyền trước `304`?
13. **Logs và traces:** không ghi raw token/secret, PII chỉ xuất hiện khi có căn cứ và quyền phù hợp?
14. **Exports/webhooks:** không phát toàn bộ object cho bên thứ ba chỉ vì dễ serialize, có retention và scope rõ?
15. **Reliability:** rate limits, cost budgets, alert enumeration không biến endpoint bảo mật thành điểm nghẽn hoặc false positives gây khóa người dùng hợp lệ?
16. **Tests:** có kiểm tra nhiều vai trò/tenant, fields, expands, counts, status, timing, gateway/cache và concurrency?
17. **Compatibility:** thay schema để bảo vệ riêng tư có kế hoạch chuyển đổi cho use case hợp lệ mà không duy trì lỗ hổng?
18. **Governance:** quyền đọc, audit, thời hạn lưu, xóa/thu hồi và kiểm soát hệ thống downstream được xác định?

## 26. Tài liệu tham khảo và kết luận

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): `403`, `404`, validators, conditional requests và metadata response.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): `Cache-Control`, `Vary` và điều kiện tái sử dụng response.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): cấu trúc lỗi công khai không làm lộ dữ liệu nội bộ.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): security schemes, response schemas và cách mô tả representation theo operation.
- [OWASP API Security Top 10 (2023) — API1 Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): bảo vệ từng resource/object khỏi truy cập trái phép.
- [OWASP API Security Top 10 (2023) — API3 Broken Object Property Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa3-broken-object-property-level-authorization/): hạn chế đọc/ghi thuộc tính không được cấp quyền.
- [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): xác thực, phân quyền, input, HTTP security và xử lý thông tin nhạy cảm.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): giảm lộ dữ liệu qua ứng dụng và audit logs.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): thực hành giảm khả năng liệt kê tài khoản qua authentication/recovery responses.
- [NIST SP 800-122 — Guide to Protecting the Confidentiality of Personally Identifiable Information](https://csrc.nist.gov/pubs/sp/800/122/final): nhận diện, đánh giá rủi ro và bảo vệ thông tin nhận diện cá nhân.

**Điểm ghi nhớ:** **Che giấu** giảm lượng thông tin nhìn thấy; **tối thiểu hóa** giảm lượng dữ liệu được thu thập, xử lý và phát ra; **hạn chế suy đoán** bảo vệ cả những sự thật có thể bị phát hiện qua filter, count, status, header, timing và cache. Không kỹ thuật nào thay thế **phân quyền object/field/relationship, cô lập tenant và thiết kế hợp đồng API đúng mục đích**. Một API đáng tin cậy chỉ cung cấp dữ liệu người gọi thực sự được phép và cần biết — kể cả qua các tín hiệu gián tiếp.
