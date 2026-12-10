# Thiết kế test theo endpoint, operation và quy tắc nghiệp vụ

API là ranh giới mà qua đó các thành phần hoặc hệ thống trao đổi dữ liệu và yêu cầu xử lý. Một API thường có nhiều endpoint; mỗi endpoint có thể cung cấp một hoặc nhiều operation; mỗi operation lại thực thi các quy tắc nghiệp vụ và có thể làm thay đổi trạng thái của hệ thống. Vì vậy, thiết kế test API không chỉ là gửi request rồi kiểm tra HTTP status. Cần xác định chính xác hành vi được cam kết ở từng operation, dữ liệu đầu vào, phản hồi, quyền truy cập, tác động phụ và quan hệ giữa các bước nghiệp vụ.

Một bộ test tốt bắt đầu từ hợp đồng API và yêu cầu nghiệp vụ, sau đó lập ma trận endpoint/operation, xác định các lớp dữ liệu và điều kiện, thiết kế trường hợp thành công lẫn từ chối, rồi kiểm tra kết quả ở cả giao thức và nghiệp vụ. Cách tiếp cận này giúp phát hiện lỗi như endpoint nhận sai tham số, trả schema không tương thích, bỏ qua quyền sở hữu, cập nhật sai trạng thái hoặc tạo giao dịch trùng khi retry.

Sau bài học, người học có thể:

- Phân biệt API, endpoint, operation và quy tắc nghiệp vụ.
- Lập danh mục endpoint/operation và xác định phạm vi test cho từng operation.
- Chuyển hợp đồng API và yêu cầu nghiệp vụ thành test case có đầu vào, expected result và bằng chứng.
- Thiết kế test cho path parameter, query parameter, header, body và response.
- Kiểm tra status code, schema, header, dữ liệu trả về và tác động phụ.
- Áp dụng phân lớp tương đương, giá trị biên, bảng quyết định và chuyển trạng thái cho API.
- Kiểm tra xác thực, phân quyền, lỗi, retry, idempotency, phân trang và đồng thời.
- Truy vết test tới requirement, endpoint, operation và phiên bản hợp đồng.

## 1. Phân biệt API, endpoint, operation và quy tắc nghiệp vụ

Các khái niệm này liên quan nhưng không đồng nghĩa.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| API | Giao diện/hợp đồng để một hệ thống sử dụng chức năng hoặc dữ liệu của hệ thống khác | Order API |
| Endpoint | Địa chỉ tài nguyên hoặc điểm truy cập trong API | `/orders/{orderId}` |
| HTTP method | Phương thức giao thức biểu thị kiểu thao tác | `GET`, `POST`, `PATCH`, `DELETE` |
| Operation | Hành vi cụ thể được cung cấp tại endpoint với method và ngữ nghĩa tương ứng | `GET /orders/{orderId}` để lấy chi tiết đơn hàng |
| Business rule | Quy tắc nghiệp vụ chi phối hành vi hoặc kết quả | Chỉ chủ đơn hoặc Admin được xem đơn |
| Contract | Cam kết về request, response, lỗi, xác thực và hành vi có thể quan sát | Body, status, schema, header, semantics |

Ví dụ cùng endpoint `/orders/{orderId}` có thể có các operation khác nhau:

- `GET /orders/{orderId}`: đọc đơn hàng.
- `PATCH /orders/{orderId}`: cập nhật các trường được phép.
- `DELETE /orders/{orderId}`: hủy hoặc xóa theo semantics được công bố.

Mỗi operation có đầu vào, quyền, kết quả và tác động riêng. Không nên dùng một test chung cho cả endpoint chỉ vì chúng cùng URL.

### 1.1. Endpoint không chỉ là URL

Khi ghi nhận endpoint, cần xem xét:

- HTTP method.
- Path và path parameter.
- Query parameter.
- Header bắt buộc hoặc tùy chọn.
- Request body và content type.
- Cơ chế xác thực và quyền.
- Response status, header và body.
- Quy tắc nghiệp vụ và tác động trạng thái.
- Version API, giới hạn và chính sách tương thích.

Ví dụ `POST /orders` có thể nhận body hợp lệ nhưng vẫn phải từ chối nếu sản phẩm không đủ tồn kho hoặc người gọi không có quyền đặt hàng cho tổ chức đó.

### 1.2. Một operation có thể thực thi nhiều quy tắc

Operation `POST /orders` có thể bao gồm:

1. Xác thực danh tính người gọi.
2. Kiểm tra quyền đặt hàng.
3. Xác thực schema và miền dữ liệu.
4. Kiểm tra sản phẩm, giá và tồn kho.
5. Áp dụng khuyến mại và thuế.
6. Tính tổng tiền.
7. Tạo đơn ở trạng thái ban đầu.
8. Phát sự kiện hoặc gọi dịch vụ phụ thuộc.

Test chỉ xác minh HTTP 201 có thể bỏ sót lỗi tính tiền, sai trạng thái hoặc tạo dữ liệu không đúng. Cần chia test theo từng quy tắc và xác định assertion tương ứng.

## 2. Xác định nguồn yêu cầu và hợp đồng API

Thiết kế test cần dựa trên nguồn có thẩm quyền, không tự suy đoán semantics từ tên endpoint.

Các nguồn thường dùng:

- Đặc tả API như OpenAPI hoặc tài liệu endpoint.
- Schema request/response và enum.
- Tiêu chí chấp nhận và quy tắc nghiệp vụ.
- Quy định về xác thực, phân quyền và tenant.
- Quy tắc trạng thái và chuyển tiếp.
- Chính sách lỗi, retry, timeout và idempotency.
- Yêu cầu tương thích phiên bản và consumer contract.
- Lịch sử incident, defect và các thay đổi gần đây.

### 2.1. Những nội dung cần xác nhận trước khi viết test

| Chủ đề | Câu hỏi cần trả lời |
|---|---|
| Method semantics | Operation đọc, tạo, thay thế, cập nhật một phần hay xóa? |
| Input | Trường nào bắt buộc, tùy chọn, nullable hoặc có giá trị mặc định? |
| Data domain | Kiểu, định dạng, miền hợp lệ và giới hạn là gì? |
| Authorization | Ai được gọi operation trên loại tài nguyên nào? |
| State | Trạng thái nào cho phép hoặc cấm operation? |
| Response | Status, schema, header và dữ liệu trả về là gì? |
| Error | Lỗi nào có thể xảy ra và được biểu diễn ra sao? |
| Side effects | Có ghi DB, trừ tiền, gửi event hoặc gọi hệ thống ngoài không? |
| Retry | Request có an toàn khi gửi lại không? Có idempotency key không? |
| Consistency | Khi nào dữ liệu mới có thể được đọc lại? |

Nếu tài liệu không nêu rõ hành vi quan trọng, ghi câu hỏi cần xác nhận với chủ sở hữu API. Không biến giả định của người kiểm thử thành expected result.

## 3. Lập danh mục endpoint và operation

Trước khi viết test case, hãy lập inventory để biết API có những điểm truy cập và hành vi nào.

### 3.1. Mẫu inventory

| API group | Endpoint | Method | Operation ID | Mục đích | Auth/Role | Tác động chính |
|---|---|---|---|---|---|---|
| Orders | `/orders` | `POST` | `createOrder` | Tạo đơn | Customer | Tạo đơn và giữ/trừ tồn theo quy tắc |
| Orders | `/orders/{id}` | `GET` | `getOrder` | Đọc đơn | Owner/Admin | Không thay đổi dữ liệu |
| Orders | `/orders/{id}` | `PATCH` | `updateOrder` | Cập nhật đơn | Owner/Operator theo trạng thái | Thay đổi trường được phép |
| Orders | `/orders/{id}/cancel` | `POST` | `cancelOrder` | Hủy đơn | Owner/Operator theo chính sách | Chuyển trạng thái và hoàn/nhả tài nguyên |
| Orders | `/orders` | `GET` | `listOrders` | Liệt kê đơn | User đã xác thực | Trả danh sách theo quyền và filter |

Các tên operation trong bảng chỉ là ví dụ. Dùng operation ID thực tế nếu hợp đồng có khai báo.

### 3.2. Phân loại operation theo mục tiêu

- **Read operations:** đọc một tài nguyên hoặc danh sách.
- **Create operations:** tạo tài nguyên hoặc khởi tạo quy trình.
- **Update operations:** thay thế hoặc cập nhật một phần dữ liệu.
- **Delete/cancel operations:** xóa, hủy hoặc kết thúc tài nguyên theo semantics.
- **Action operations:** thực hiện nghiệp vụ như approve, publish, retry hoặc submit.
- **Batch operations:** xử lý nhiều tài nguyên trong một request.

Không chỉ dựa vào method để suy ra toàn bộ semantics. Một endpoint `POST /orders/{id}/cancel` là hành động hủy nghiệp vụ; nó có thể khác `DELETE /orders/{id}` về khả năng truy vấn lịch sử, hoàn tiền và trạng thái.

### 3.3. Chọn phạm vi ưu tiên

Ưu tiên operation có:

- Tác động đến tiền, quyền, dữ liệu quan trọng hoặc trạng thái không thể đảo ngược.
- Nhiều quy tắc nghiệp vụ hoặc nhiều nhánh.
- Nhiều consumer hoặc phụ thuộc bên ngoài.
- Lịch sử lỗi hoặc thay đổi thường xuyên.
- Yêu cầu tương thích ngược.

Với operation ít rủi ro, có thể dùng tập test cơ bản cho schema, thành công, lỗi chính và quyền. Với operation rủi ro cao, cần thêm biên, tổ hợp, trạng thái, tác động phụ, retry và concurrency.

## 4. Phân tích request theo từng thành phần

Một request có thể mang dữ liệu qua path, query, header và body. Mỗi vị trí có quy tắc và lỗi riêng.

### 4.1. Path parameter

Ví dụ:

```text
GET /orders/{orderId}
```

Test nên bao gồm:

- ID hợp lệ và tồn tại.
- ID hợp lệ về định dạng nhưng không tồn tại.
- ID sai định dạng.
- ID rỗng hoặc thiếu segment nếu router cho phép request đó tới API.
- ID thuộc người dùng/tenant khác.
- ID của tài nguyên đã bị xóa hoặc ở trạng thái đặc biệt.

Phân biệt lỗi định dạng, không tìm thấy và không có quyền theo hợp đồng. Không giả định mọi hệ thống phải trả cùng một status cho các trường hợp này.

### 4.2. Query parameter

Ví dụ:

```text
GET /orders?status=PAID&page=1&pageSize=20&sort=createdAt,desc
```

Kiểm tra:

- Giá trị hợp lệ và giá trị mặc định.
- Tham số thiếu, rỗng, lặp lại hoặc sai kiểu.
- Giá trị biên như `page=0`, `pageSize=1`, `pageSize` tại giới hạn và vượt giới hạn.
- Filter không khớp bản ghi nào.
- Kết hợp nhiều filter.
- Sort theo trường được hỗ trợ và trường không được hỗ trợ.
- Tham số không nhận diện được: bỏ qua hay từ chối theo hợp đồng.

Nếu API chấp nhận tham số lặp như `status=PAID&status=PENDING`, cần xác định semantics là OR, AND, lấy giá trị đầu/cuối hay không hợp lệ.

### 4.3. Header

Header có thể ảnh hưởng xác thực, định dạng, cache, tương thích và truy vết:

- `Authorization` hoặc cơ chế xác thực tương đương.
- `Content-Type` và `Accept`.
- `Idempotency-Key`.
- `If-Match` hoặc version/ETag khi có optimistic concurrency.
- Correlation/request ID.
- Header version hoặc tenant context nếu hợp đồng sử dụng.

Kiểm tra header thiếu, sai định dạng, hết hạn hoặc mâu thuẫn. Không ghi token hoặc bí mật thật vào test report.

### 4.4. Request body

Với JSON body, kiểm tra:

- Body hợp lệ và đúng schema.
- Trường bắt buộc bị thiếu.
- Trường tùy chọn bị thiếu.
- `null`, chuỗi rỗng, khoảng trắng, `0`, `false` và mảng rỗng khi có ý nghĩa khác nhau.
- Kiểu dữ liệu sai.
- Giá trị ngoài enum hoặc miền cho phép.
- Trường không được hỗ trợ hoặc trường dư.
- Trường lồng nhau thiếu hoặc sai kiểu.
- Mâu thuẫn giữa nhiều trường.
- Giá trị biên và payload lớn theo giới hạn.

Không gộp “thiếu field” và `null` nếu hợp đồng phân biệt. Tương tự, không coi `0` hoặc `false` là giá trị vắng mặt nếu chúng hợp lệ.

## 5. Thiết kế assertion cho response

Response cần được kiểm tra ở nhiều lớp. HTTP status chỉ là một phần.

### 5.1. Các lớp assertion

1. **Protocol:** status code, content type, header và định dạng response.
2. **Schema:** trường bắt buộc, kiểu dữ liệu, enum, nullable và cấu trúc lồng nhau.
3. **Value:** giá trị cụ thể, miền dữ liệu, định dạng và quan hệ giữa trường.
4. **Business behavior:** trạng thái, phép tính, quyền và quy tắc nghiệp vụ.
5. **Side effects:** dữ liệu lưu, event, giao dịch hoặc lời gọi phụ thuộc.
6. **Security:** không lộ dữ liệu hoặc thực hiện hành động trái phép.

### 5.2. Ví dụ response tạo đơn

Request:

```http
POST /orders
Content-Type: application/json
Authorization: Bearer <test-token>
Idempotency-Key: test-order-001
```

```json
{
  "customerId": "C-100",
  "items": [
    { "productId": "SKU-01", "quantity": 2 }
  ],
  "currency": "VND"
}
```

Response minh họa:

```json
{
  "orderId": "ORD-9001",
  "status": "PENDING_PAYMENT",
  "currency": "VND",
  "totalAmount": 200000
}
```

Assertion có thể gồm:

- Status theo hợp đồng tạo tài nguyên.
- Response có `orderId`, `status`, `currency`, `totalAmount` với kiểu đúng.
- `status` bằng trạng thái ban đầu được quy định.
- Tổng tiền bằng phép tính độc lập từ fixture giá và số lượng.
- Đơn được lưu và liên kết đúng khách hàng.
- Tồn kho hoặc reservation thay đổi đúng theo quy tắc.
- Không tạo thêm đơn hoặc giao dịch không mong muốn.

Status thành công không chứng minh tất cả các điều trên đúng.

### 5.3. Assertion cho response lỗi

Khi request bị từ chối, kiểm tra:

- Status và error code theo hợp đồng.
- Cấu trúc lỗi nhất quán.
- Trường hoặc tham số gây lỗi được chỉ ra nếu hợp đồng yêu cầu.
- Thông điệp không tiết lộ stack trace, secret hoặc dữ liệu nội bộ.
- Không có thay đổi dữ liệu nghiệp vụ ngoài dự kiến.
- Không phát event thành công hoặc gọi downstream không cần thiết.

Ví dụ, nếu số lượng vượt tồn kho, không chỉ kiểm tra response là lỗi; hãy xác minh đơn hàng không được tạo và tồn kho không bị trừ.

## 6. Phân lớp tương đương và giá trị biên cho API

API thường có nhiều trường đầu vào và nhiều ràng buộc. Phân lớp tương đương giúp chọn đại diện; giá trị biên tập trung vào ranh giới nơi logic thường sai.

### 6.1. Ví dụ số lượng sản phẩm

Giả sử `quantity` phải là số nguyên từ 1 đến 10.

| Lớp | Giá trị đại diện | Expected result |
|---|---:|---|
| Hợp lệ dưới biên trên | 1 | Chấp nhận |
| Hợp lệ bên trong | 5 | Chấp nhận |
| Hợp lệ tại biên trên | 10 | Chấp nhận |
| Không hợp lệ dưới biên | 0 | Từ chối |
| Không hợp lệ âm | -1 | Từ chối |
| Không hợp lệ vượt biên | 11 | Từ chối |
| Sai kiểu | `"5"` nếu không cho ép kiểu | Từ chối |
| Không nguyên | 1.5 | Từ chối |
| Thiếu hoặc null | omitted / `null` | Theo hợp đồng bắt buộc/tùy chọn |

### 6.2. Kiểm tra biên của phân trang

Nếu `pageSize` từ 1 đến 100:

- 0: dưới miền.
- 1: biên dưới hợp lệ.
- 2: gần biên dưới.
- 99: gần biên trên.
- 100: biên trên hợp lệ.
- 101: vượt biên.
- Chuỗi, số âm, số thập phân và giá trị quá lớn: kiểm tra kiểu và giới hạn.

Nếu API tự chuẩn hóa giá trị vượt giới hạn về 100, expected result phải phản ánh đúng chính sách đó; không mặc định luôn từ chối.

### 6.3. Giá trị đặc biệt trong JSON

Các trường hợp sau có thể có nghĩa khác nhau:

| Dạng | Câu hỏi cần xác minh |
|---|---|
| Field bị thiếu | Giữ giá trị cũ, dùng default hay báo lỗi? |
| `null` | Xóa giá trị, không thay đổi hay không hợp lệ? |
| `""` | Chuỗi rỗng có hợp lệ không? |
| `"   "` | Có trim trước khi validate không? |
| `0` | Có phải giá trị số hợp lệ hay bị nhầm là thiếu? |
| `false` | Có được giữ như giá trị Boolean hợp lệ không? |
| `[]` | Danh sách rỗng có ý nghĩa xóa toàn bộ hay không làm gì? |

Với PATCH, sự khác nhau giữa thiếu trường, `null` và giá trị cụ thể thường đặc biệt quan trọng.

## 7. Thiết kế theo bảng quyết định và quy tắc nghiệp vụ

Một operation có thể nhận request hợp lệ về schema nhưng không hợp lệ về nghiệp vụ. Bảng quyết định giúp tổ chức các điều kiện ảnh hưởng kết quả.

### 7.1. Ví dụ tạo đơn hàng

Giả sử quy tắc:

- Khách hàng phải đang hoạt động.
- Sản phẩm phải được phép bán.
- Tồn kho phải đủ.
- Tổng đơn phải đạt mức tối thiểu nếu dùng phương thức giao hàng đặc biệt.

| Điều kiện | R1 | R2 | R3 | R4 | R5 |
|---|---|---|---|---|---|
| Customer active | Có | Không | Có | Có | Có |
| Product sellable | Có | Có | Không | Có | Có |
| Stock sufficient | Có | Có | Có | Không | Có |
| Minimum met | Có | Có | Có | Có | Không |
| Kết quả | Chấp nhận | Từ chối | Từ chối | Từ chối | Từ chối phương thức đặc biệt hoặc chọn phương án khác theo quy tắc |

Mỗi cột có thể trở thành một nhóm test. Với nhiều điều kiện hơn, có thể dùng pairwise hoặc t-wise để chọn tổ hợp, sau đó bổ sung các trường hợp rủi ro cao và các quy tắc ưu tiên.

### 7.2. Test cả điều kiện ưu tiên

Nếu tài khoản bị khóa và sản phẩm hết hàng cùng lúc, API trả lỗi nào? Có thể hợp đồng quy định thứ tự validate hoặc chỉ yêu cầu một lỗi tổng quát. Cần xác nhận:

- Có trả tất cả lỗi cùng lúc không?
- Lỗi nào được ưu tiên?
- Có tiết lộ thông tin tồn kho cho người không có quyền không?
- Hệ thống có thực hiện bất kỳ tác động phụ nào trước khi từ chối không?

Không viết test phụ thuộc thứ tự lỗi nếu thứ tự chưa được cam kết.

## 8. Xác thực và phân quyền cho từng operation

Xác thực trả lời “ai đang gọi?”; phân quyền trả lời “người gọi được phép làm gì trên tài nguyên nào?”. Mỗi operation cần được kiểm tra theo cả hai chiều.

### 8.1. Các lớp xác thực

- Không có credential.
- Credential sai định dạng.
- Token không hợp lệ hoặc hết hạn.
- Token hợp lệ nhưng thiếu scope/claim.
- Tài khoản bị khóa hoặc vô hiệu hóa.
- Credential hợp lệ với nhiều cơ chế được hỗ trợ.

### 8.2. Phân quyền theo vai trò và tài nguyên

Ví dụ với `GET /orders/{id}`:

| Người gọi | Tài nguyên | Kết quả mong đợi |
|---|---|---|
| Owner | Đơn của mình | Cho phép đọc |
| Owner | Đơn người khác | Từ chối hoặc che giấu sự tồn tại theo chính sách |
| Admin | Đơn trong phạm vi quản trị | Cho phép theo scope |
| Viewer | Đơn được chia sẻ chỉ đọc | Cho phép đọc, không cho cập nhật |
| Anonymous | Bất kỳ đơn riêng tư | Từ chối theo hợp đồng |

Không chỉ kiểm tra nút trên UI. Gọi API trực tiếp với từng identity để xác minh enforcement ở phía máy chủ.

### 8.3. Object-level authorization

Một lỗi thường gặp là API kiểm tra người dùng có role hợp lệ nhưng không kiểm tra quyền trên object cụ thể. Test cần thay đổi `orderId` sang tài nguyên thuộc tenant hoặc owner khác trong khi giữ nguyên token để xác minh ranh giới dữ liệu.

### 8.4. Không rò rỉ dữ liệu khi từ chối

Với request không có quyền, kiểm tra body, error detail, metadata và log trả về không tiết lộ thông tin nhạy cảm. Xác minh dữ liệu không bị đọc, cập nhật hoặc xóa ngoài ý muốn.

## 9. Thiết kế test cho state transition qua API

Nhiều API thực hiện thay đổi trạng thái. Một operation có thể hợp lệ ở trạng thái này nhưng bị từ chối ở trạng thái khác.

Ví dụ vòng đời đơn hàng:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_PAYMENT: submit
    PENDING_PAYMENT --> PAID: payment approved
    PENDING_PAYMENT --> PAYMENT_FAILED: payment declined
    PAYMENT_FAILED --> PENDING_PAYMENT: retry allowed
    PAID --> CANCELLED: cancel if policy allows
    DRAFT --> CANCELLED: cancel
```

Sơ đồ chỉ minh họa. Trạng thái và chuyển tiếp thật phải lấy từ hợp đồng nghiệp vụ.

### 9.1. Ma trận operation và trạng thái

| Operation | DRAFT | PENDING_PAYMENT | PAID | CANCELLED |
|---|---|---|---|---|
| Submit | Cho phép | Từ chối | Từ chối | Từ chối |
| Retry payment | Từ chối | Theo chính sách | Từ chối | Từ chối |
| Cancel | Cho phép | Theo chính sách | Theo điều kiện hoàn tiền | Từ chối hoặc idempotent theo hợp đồng |
| Update items | Cho phép | Từ chối | Từ chối | Từ chối |

Mỗi ô trong ma trận là một test hoặc một nhóm test có expected result cụ thể. Không chỉ kiểm tra status; hãy xác minh trạng thái sau request và các tác động phụ.

### 9.2. Kiểm tra chuyển trạng thái hợp lệ và không hợp lệ

Với mỗi transition:

- Trạng thái ban đầu đúng.
- Request có dữ liệu hợp lệ.
- Operation được phép.
- Response phản ánh kết quả theo hợp đồng.
- Trạng thái mới đúng.
- Event hoặc tác động phụ xảy ra đúng một lần.

Với transition không hợp lệ:

- API từ chối theo hợp đồng.
- Trạng thái không thay đổi.
- Không tạo giao dịch hoặc event thành công.
- Không làm thay đổi dữ liệu liên quan ngoài quy tắc.

### 9.3. Chuỗi API nhiều bước

Một test flow có thể gồm:

1. `POST /orders` tạo đơn.
2. `GET /orders/{id}` đọc trạng thái ban đầu.
3. `POST /orders/{id}/submit` gửi đơn.
4. Mô phỏng thanh toán được duyệt.
5. `GET /orders/{id}` xác minh `PAID`.
6. `POST /orders/{id}/cancel` nếu chính sách cho phép.
7. Đọc lại đơn và xác minh trạng thái, hoàn tiền và tồn kho theo quy tắc.

Mỗi bước cần kiểm tra output và trạng thái trước khi dùng ID hoặc dữ liệu cho bước sau. Nếu bước tạo đơn thất bại, không tiếp tục dùng một ID giả định.

## 10. Kiểm thử idempotency, retry và lỗi mạng

Client có thể gửi lại request khi timeout hoặc mất response. Nếu operation tạo giao dịch hoặc tài nguyên, retry không được tạo tác động trùng nếu hợp đồng cam kết idempotency.

### 10.1. Idempotent và non-idempotent

Một operation idempotent khi thực hiện lặp lại cùng một yêu cầu theo định nghĩa hợp đồng không làm thay đổi kết quả cuối vượt quá tác động của lần đầu. HTTP method thường gợi ý semantics, nhưng API cần định nghĩa rõ hành vi thực tế.

Ví dụ:

- `GET` thường không làm thay đổi trạng thái nghiệp vụ.
- `PUT` thường biểu diễn thay thế trạng thái và có thể idempotent.
- `DELETE` thường idempotent về trạng thái tài nguyên dù response lần sau có thể khác.
- `POST` tạo đơn thường không idempotent nếu không có cơ chế idempotency.

Không suy ra semantics chỉ từ method; đọc hợp đồng operation.

### 10.2. Test idempotency key

Giả sử `POST /payments` hỗ trợ `Idempotency-Key`:

| Test | Request | Expected result |
|---|---|---|
| IDP-01 | Gửi lần đầu với key K | Tạo một payment |
| IDP-02 | Gửi lại cùng body và key K | Trả kết quả tương đương hoặc tham chiếu kết quả cũ; không tạo payment thứ hai |
| IDP-03 | Cùng key K nhưng body khác | Từ chối theo hợp đồng; không ghi đè payment cũ |
| IDP-04 | Key mới K2 với body hợp lệ | Xử lý như yêu cầu mới theo chính sách |
| IDP-05 | Retry sau timeout khi kết quả lần đầu chưa rõ | Tra cứu hoặc trả kết quả nhất quán; không tạo giao dịch trùng |

### 10.3. Test lỗi mạng và retry

Phân biệt các tình huống:

- Request chưa rời client.
- Request đã tới server nhưng server chưa xử lý.
- Server đã xử lý nhưng response bị mất.
- Server trả lỗi tạm thời.
- Server trả lỗi nghiệp vụ không nên retry.

Expected result khác nhau theo từng tình huống. Test cần kiểm tra số lần gọi downstream, transaction ID, trạng thái cuối và chính sách backoff nếu thuộc phạm vi.

## 11. Phân trang, lọc và sắp xếp

Operation liệt kê dữ liệu cần kiểm tra tính đầy đủ, ổn định và quyền truy cập.

### 11.1. Phân trang

- Trang đầu, trang giữa, trang cuối.
- Trang vượt phạm vi.
- Page size tại biên và vượt giới hạn.
- Dataset rỗng hoặc chỉ có một bản ghi.
- Không thiếu hoặc trùng ID giữa các trang trong cùng snapshot.
- Cursor/token sai, hết hạn hoặc bị sửa.

### 11.2. Lọc

- Từng filter riêng.
- Kết hợp filter.
- Giá trị không khớp bản ghi nào.
- Giá trị không hợp lệ hoặc không được hỗ trợ.
- Kiểm tra quan hệ tập con khi thêm điều kiện AND nếu semantics đảm bảo.

### 11.3. Sắp xếp

- Tăng dần và giảm dần.
- Trường sort được hỗ trợ và không được hỗ trợ.
- Giá trị null hoặc bằng nhau.
- Sort ổn định với khóa phụ nếu phân trang cần thứ tự xác định.
- Không cho phép sort tùy ý trên trường nhạy cảm nếu chính sách giới hạn.

### 11.4. Kiểm tra nhất quán

Với cùng snapshot, filter và quyền, thay đổi page size không được làm mất hoặc nhân đôi bản ghi. Nếu dữ liệu thay đổi trong khi truy vấn, cần kiểm tra semantics snapshot/cursor được công bố; không áp đặt quan hệ bất biến khi API không cam kết.

## 12. Kiểm thử cạnh tranh và tính nhất quán dữ liệu

API có thể nhận nhiều request cùng lúc. Các lỗi race condition thường không xuất hiện trong test tuần tự.

Ví dụ hai request cùng mua sản phẩm cuối cùng:

- Tồn kho ban đầu là 1.
- Request A và B cùng kiểm tra tồn kho.
- Cả hai có thể cùng thấy tồn kho là 1.
- Nếu cập nhật không nguyên tử, hai đơn có thể cùng được chấp nhận.

Test concurrency cần xác minh bất biến: không thể bán vượt tồn kho theo hợp đồng.

Các tình huống nên xem xét:

- Hai request cùng cập nhật một tài nguyên.
- Hai request cùng submit hoặc cancel một đơn.
- Retry đồng thời cùng idempotency key.
- Cập nhật với version cũ hoặc ETag cũ.
- Một thao tác thành công trong khi thao tác khác bị timeout.

Nếu API hỗ trợ optimistic locking, test gửi hai request cùng version; một request có thể thành công, request còn lại phải bị từ chối hoặc yêu cầu đọc lại theo hợp đồng.

## 13. Thiết kế test cho lỗi và response không thành công

Không nên chỉ kiểm tra “có lỗi”. Cần phân biệt lỗi protocol, lỗi xác thực, lỗi dữ liệu, lỗi nghiệp vụ và lỗi phụ thuộc.

| Nhóm lỗi | Ví dụ | Điều cần xác minh |
|---|---|---|
| Routing/method | Path không tồn tại hoặc method không hỗ trợ | Status và error format theo hợp đồng |
| Authentication | Thiếu token, token hết hạn | Từ chối; không trả dữ liệu riêng tư |
| Authorization | Không có quyền trên tài nguyên | Từ chối; không có side effect |
| Validation | Body sai schema, giá trị ngoài miền | Lỗi chỉ rõ trường/quy tắc theo hợp đồng |
| Business rule | Hủy đơn đã hoàn tất | Từ chối theo transition rule |
| Not found | ID không tồn tại | Response và không tạo dữ liệu |
| Conflict | Version cũ, trạng thái không phù hợp | Báo xung đột; trạng thái hiện tại giữ đúng |
| Dependency | Downstream timeout hoặc unavailable | Retry/fallback/error mapping theo chính sách |
| Rate limit | Gửi vượt giới hạn | Từ chối hoặc trì hoãn theo hợp đồng; header liên quan nếu có |

### 13.1. Không chỉ kiểm tra mã lỗi

Với mỗi trường hợp lỗi, xác minh:

- Status và error code.
- Response schema và thông điệp.
- Không lộ stack trace, secret hoặc thông tin người khác.
- Không ghi dữ liệu một phần nếu operation phải nguyên tử.
- Không gửi event thành công hoặc thực hiện giao dịch sai.
- Có thể retry hay không theo phân loại lỗi.

## 14. Thiết kế test theo operation cụ thể

### 14.1. Create operation

Ví dụ `POST /customers` hoặc `POST /orders`:

- Dữ liệu hợp lệ tối thiểu và đầy đủ.
- Thiếu trường bắt buộc, sai kiểu, enum không hợp lệ.
- Trùng định danh hoặc vi phạm uniqueness.
- Quyền tạo và phạm vi tenant.
- Giá trị biên và payload lớn.
- Response chứa ID và trạng thái đúng.
- Bản ghi được lưu đúng; không tạo trùng khi retry theo hợp đồng.

### 14.2. Read operation

Ví dụ `GET /orders/{id}`:

- ID tồn tại, không tồn tại, sai định dạng.
- Owner, Admin, Viewer và người không có quyền.
- Trạng thái tài nguyên và trường nhạy cảm.
- Filter, sort, pagination.
- Response không làm thay đổi dữ liệu.
- Cache/ETag hoặc consistency nếu có trong hợp đồng.

### 14.3. Update operation

Ví dụ `PATCH /orders/{id}`:

- Chỉ cập nhật trường được phép.
- Thiếu field khác với `null`.
- Không cho sửa trường bất biến như owner hoặc ID.
- Cập nhật một trường không làm mất trường khác.
- Version/ETag đúng và cũ.
- Cập nhật ở từng trạng thái.
- Tác động phụ và event đúng một lần.

### 14.4. Delete/cancel operation

- Tài nguyên tồn tại và được phép xóa/hủy.
- Không có quyền hoặc sai owner.
- Tài nguyên ở trạng thái không cho phép.
- Lặp lại request theo semantics idempotent.
- Dữ liệu liên quan được xử lý đúng: hoàn tiền, nhả tồn, giữ audit.
- Đọc lại sau thao tác phản ánh trạng thái đúng.

### 14.5. Batch operation

- Danh sách rỗng, một phần tử, nhiều phần tử và giới hạn tối đa.
- Một phần tử lỗi giữa các phần tử hợp lệ.
- Atomic hay partial success theo hợp đồng.
- Thứ tự kết quả và liên kết với input.
- Trùng ID và phần tử lặp.
- Retry toàn batch có tạo trùng tác động không.

## 15. Ma trận test theo endpoint/operation

Một ma trận tổng hợp giúp phát hiện khoảng trống giữa operation và loại test.

| Operation | Contract/schema | Positive | Negative/boundary | Auth/permission | Business/state | Side effect/retry |
|---|---|---|---|---|---|---|
| `POST /orders` | Có | Tạo đơn hợp lệ | Thiếu field, số lượng biên, tồn thiếu | Customer/tenant | Giá, thuế, trạng thái đầu | Lưu đơn, reservation, idempotency |
| `GET /orders/{id}` | Có | Đọc đơn hợp lệ | ID sai/không tồn tại | Owner/Admin/other tenant | Trường được phép xem | Không thay đổi dữ liệu |
| `PATCH /orders/{id}` | Có | Sửa trường cho phép | Null, sai kiểu, field cấm | Role và owner | Trạng thái cho phép sửa | Version, event, dữ liệu lưu |
| `POST /orders/{id}/cancel` | Có | Hủy hợp lệ | Hủy đơn đã đóng | Owner/operator | Transition và hoàn tiền | Không hoàn hai lần |
| `GET /orders` | Có | Danh sách hợp lệ | Filter/sort/page sai | Phạm vi dữ liệu | Kết quả phù hợp filter | Không thiếu/trùng giữa trang |

Ma trận là công cụ lập kế hoạch, không phải bằng chứng test đã chạy. Mỗi ô quan trọng cần liên kết tới test ID và trạng thái thực thi.

## 16. Ví dụ test case chi tiết cho API tạo đơn

Giả sử yêu cầu:

- Customer đang hoạt động có thể tạo đơn cho chính mình.
- Mỗi item phải có product ID hợp lệ và quantity từ 1 đến 10.
- Tồn kho phải đủ.
- Tổng tiền được tính từ giá server-side, không tin giá do client gửi.
- Đơn mới ở trạng thái `PENDING_PAYMENT`.
- Gửi lại cùng request và idempotency key không tạo đơn thứ hai.

### 16.1. Danh sách test

| ID | Điều kiện/đầu vào | Expected result |
|---|---|---|
| API-ORD-01 | Customer active; item hợp lệ; tồn đủ | Tạo đơn; status `PENDING_PAYMENT`; tổng tính từ giá server |
| API-ORD-02 | Thiếu `customerId` nếu field bắt buộc | Từ chối validation; không tạo đơn |
| API-ORD-03 | Quantity = 1 | Chấp nhận nếu tồn đủ |
| API-ORD-04 | Quantity = 10 | Chấp nhận nếu tồn đủ và giới hạn inclusive |
| API-ORD-05 | Quantity = 0 | Từ chối; không tạo đơn |
| API-ORD-06 | Quantity = 11 | Từ chối; không tạo đơn |
| API-ORD-07 | Product không tồn tại | Từ chối theo error contract |
| API-ORD-08 | Tồn kho nhỏ hơn quantity | Từ chối; không trừ tồn sai |
| API-ORD-09 | Client gửi giá thấp hơn giá server | Server dùng giá server hoặc từ chối field theo contract; không dùng giá client trái quy tắc |
| API-ORD-10 | Customer inactive | Từ chối; không tạo đơn |
| API-ORD-11 | Token hợp lệ nhưng customerId thuộc người khác | Từ chối; không tạo đơn cho người khác |
| API-ORD-12 | Gửi lại cùng body và idempotency key | Trả kết quả theo hợp đồng; chỉ một đơn được tạo |
| API-ORD-13 | Cùng idempotency key nhưng body khác | Từ chối xung đột; không ghi đè đơn ban đầu |
| API-ORD-14 | Hai request cạnh tranh mua item cuối | Không bán vượt tồn kho; trạng thái và kết quả nhất quán |

### 16.2. Assertion cần thiết cho test thành công

- Response status và schema đúng.
- `orderId` được tạo và có thể truy vấn.
- `customerId` liên kết đúng.
- Mỗi dòng hàng có product ID và quantity đúng.
- Unit price lấy từ nguồn giá được tin cậy.
- Tổng tiền đúng theo quy tắc tính độc lập.
- Trạng thái là `PENDING_PAYMENT`.
- Reservation hoặc tồn kho được cập nhật theo thiết kế.
- Chỉ một đơn được tạo cho idempotency key.

### 16.3. Assertion cho test bị từ chối

- Response có status và error code phù hợp.
- Không có đơn mới được lưu.
- Không có reservation hoặc trừ tồn sai.
- Không có payment request.
- Không phát event `OrderCreated` thành công nếu hợp đồng yêu cầu chỉ phát sau commit.
- Dữ liệu của khách hàng khác không bị lộ.

## 17. Thiết kế test theo phiên bản và tương thích hợp đồng

API thường được nhiều consumer sử dụng. Thay đổi schema hoặc semantics có thể phá vỡ client dù endpoint vẫn trả status thành công.

Kiểm tra:

- Trường response bắt buộc có bị xóa hoặc đổi kiểu không.
- Enum mới có làm client cũ không xử lý được không.
- Field mới có được thêm theo cách tương thích không.
- Default hoặc nullable có thay đổi không.
- Error code hoặc status có thay đổi semantics không.
- Operation cũ có còn được hỗ trợ trong thời gian cam kết không.
- Consumer có phụ thuộc vào thứ tự hoặc field không được bảo đảm không.

Contract test giữa provider và consumer có thể xác minh những tương tác được cam kết. Cần bổ sung integration test cho các phụ thuộc thật và end-to-end test cho luồng quan trọng.

### 17.1. Consumer-driven contract

Consumer có thể công bố kỳ vọng tối thiểu về request/response mà nó sử dụng. Provider chạy contract test để xác minh implementation đáp ứng kỳ vọng đó. Contract cần tập trung vào hành vi được sử dụng, tránh khóa vào các chi tiết không thuộc hợp đồng.

### 17.2. Kiểm tra backward compatibility

Với API version mới, chạy bộ contract của consumer hiện tại và test các trường hợp response cũ. Nếu thay đổi là breaking, cần versioning hoặc kế hoạch chuyển đổi được xác nhận.

## 18. Dữ liệu, môi trường và khả năng tái lập

Test API phụ thuộc dữ liệu và trạng thái phía server. Cần kiểm soát chúng để kết quả ổn định.

Ghi nhận:

- Base URL, môi trường và API version.
- Build/commit hoặc deployment ID.
- Identity, role, tenant và scope của tài khoản test.
- ID dữ liệu và trạng thái ban đầu.
- Giá, tồn kho, clock và cấu hình liên quan.
- Idempotency key, request ID và correlation ID.
- Response, dữ liệu sau xử lý và thời điểm kiểm tra.

### 18.1. Chuẩn bị và dọn dữ liệu

- Dùng fixture có định danh riêng cho test.
- Không dùng chung bản ghi có thể bị nhiều test sửa đồng thời.
- Thiết lập trạng thái ban đầu qua API/fixture có kiểm soát.
- Dọn dữ liệu sau test hoặc dùng namespace riêng.
- Lưu bằng chứng trước khi xóa fixture khi test thất bại.
- Không dùng dữ liệu cá nhân hoặc credential thật trong report.

### 18.2. Tránh test phụ thuộc thứ tự

Một test tạo đơn không nên yêu cầu test khác chạy trước để tạo khách hàng, trừ khi đó là test flow có chủ đích. Với test độc lập, tự thiết lập precondition và xác minh sau khi chạy.

## 19. Mẫu đặc tả test cho một operation

```markdown
## API Test: [Operation ID]

- Requirement ID:
- API/Service:
- Endpoint:
- HTTP method:
- API version:
- Business purpose:
- Risk:

### Preconditions
- Identity/role/tenant:
- Resource state:
- Test data:
- Configuration/dependencies:

### Request
- Path parameters:
- Query parameters:
- Headers:
- Body:

### Expected response
- Status:
- Headers:
- Schema:
- Values:
- Error format if applicable:

### Business assertions
- State transition:
- Calculated values:
- Authorization:
- Side effects:
- No-side-effect assertions:

### Traceability and evidence
- Test ID:
- Requirement/Rule ID:
- Endpoint/Operation ID:
- Request/Correlation ID:
- Evidence:
- Execution status:
```

## 20. Truy vết requirement, endpoint và test

Truy vết giúp biết quy tắc nào được kiểm tra ở operation nào và khoảng trống nào còn tồn tại.

| Requirement/Rule | Endpoint/Operation | Test ID | Bằng chứng cần có |
|---|---|---|---|
| BR-ORD-01: Customer phải active | `POST /orders` / `createOrder` | API-ORD-10 | Request, response, xác minh không có đơn |
| BR-ORD-02: Quantity từ 1 đến 10 | `POST /orders` / `createOrder` | API-ORD-03..06 | Request body và validation response |
| BR-ORD-03: Không vượt tồn | `POST /orders` / `createOrder` | API-ORD-08, 14 | Trạng thái tồn và kết quả giao dịch |
| BR-ORD-04: Giá lấy từ server | `POST /orders` / `createOrder` | API-ORD-09 | Giá fixture, request, đơn lưu |
| BR-ORD-05: Không tạo trùng khi retry cùng key | `POST /orders` / `createOrder` | API-ORD-12, 13 | Idempotency key, order ID, số bản ghi |
| BR-ORD-06: Chỉ owner/Admin được đọc | `GET /orders/{id}` / `getOrder` | API-READ-01..05 | Identity, resource owner, response |

Mỗi test nên có ID ổn định. Nếu một test bao phủ nhiều quy tắc, liệt kê tất cả liên kết. Nếu một quy tắc được thực thi ở nhiều operation, cần test ở các ranh giới phù hợp, không giả định test một endpoint đã chứng minh toàn bộ luồng.

## 21. Những sai lầm thường gặp

**Chỉ kiểm tra status code.** Response có thể thành công nhưng dữ liệu hoặc trạng thái sai. Kiểm tra schema, giá trị, nghiệp vụ và tác động phụ.

**Coi endpoint và operation là một.** Cùng URL có thể có nhiều method và semantics khác nhau. Lập inventory theo method/operation.

**Chỉ test request hợp lệ.** Thiếu, null, sai kiểu, giá trị biên và tổ hợp điều kiện thường là nơi lỗi xuất hiện.

**Bỏ qua phân quyền theo object.** Role hợp lệ không có nghĩa được truy cập mọi ID. Kiểm tra owner, tenant và scope.

**Không kiểm tra side effect khi lỗi.** Request bị từ chối vẫn có thể ghi dữ liệu một phần hoặc gọi downstream. Xác minh trạng thái không đổi khi hợp đồng yêu cầu.

**Giả định retry luôn an toàn.** Request tạo giao dịch có thể bị nhân đôi. Kiểm tra idempotency và tình huống mất response.

**Không xác minh state transition.** API có thể trả thành công nhưng chuyển sang trạng thái sai hoặc cho phép transition không hợp lệ.

**Test phân trang trên dữ liệu đang thay đổi.** Khác biệt có thể đến từ snapshot không ổn định. Cố định dữ liệu hoặc kiểm tra đúng semantics nhất quán.

**Dùng dữ liệu chung giữa test.** Test chạy song song có thể làm thay đổi kết quả của nhau. Cô lập fixture và ID.

**Bỏ qua tương thích phiên bản.** Thay đổi field hoặc enum có thể phá consumer dù test provider pass. Chạy contract test của consumer.

## 22. Checklist review bộ test API

Trước khi hoàn tất test cho một operation, hãy kiểm tra:

- Endpoint, method và operation ID đã được xác định chưa?
- Mục đích và quy tắc nghiệp vụ có nguồn rõ ràng không?
- Path, query, header và body đã được phân tích chưa?
- Required, optional, nullable, default và enum có test tương ứng chưa?
- Có phân lớp tương đương và giá trị biên cho các trường quan trọng không?
- Có test positive, negative và tổ hợp điều kiện không?
- Status, header, schema và giá trị response có được xác minh không?
- Expected result có kiểm tra quy tắc nghiệp vụ và trạng thái không?
- Authentication, role, owner, tenant và object-level authorization đã được kiểm tra chưa?
- Lỗi có xác minh không phát sinh side effect ngoài ý muốn không?
- Retry, idempotency và timeout đã được xem xét chưa?
- Pagination, filter, sort và concurrency có thuộc phạm vi không?
- Có integration/contract test cho dependency quan trọng không?
- Dữ liệu và môi trường có thể tái lập không?
- Test ID truy vết được tới requirement và operation không?
- Các trường hợp chưa test hoặc giả định chưa xác nhận đã được ghi lại chưa?

## 23. Tự kiểm tra kiến thức

1. Endpoint khác operation ở điểm nào?
2. Vì sao test `POST /orders` chỉ kiểm tra HTTP 201 là chưa đủ?
3. Trong PATCH, vì sao cần phân biệt field bị thiếu, `null` và giá trị `0`?
4. Làm thế nào để kiểm tra object-level authorization?
5. Nếu request tạo payment timeout sau khi server đã xử lý, test cần xác minh điều gì khi client retry?
6. Vì sao test chuyển trạng thái cần kiểm tra cả trạng thái sau request và side effect?
7. Khi nào có thể so sánh tập ID giữa hai cách phân trang khác nhau?
8. Contract test và integration test bổ sung cho nhau như thế nào?

**Gợi ý trả lời:**

1. Endpoint là điểm truy cập tài nguyên; operation là hành vi cụ thể được thực hiện tại endpoint với method và semantics xác định.
2. Vì status không chứng minh schema, giá, tổng tiền, trạng thái, quyền, dữ liệu lưu hoặc side effect đúng.
3. Vì thiếu field có thể giữ giá trị cũ/default, `null` có thể xóa hoặc không hợp lệ, còn `0` có thể là giá trị hợp lệ.
4. Giữ nguyên token nhưng thay resource ID sang tài nguyên của owner/tenant khác; xác minh API từ chối và không lộ hoặc thay đổi dữ liệu.
5. Kiểm tra cùng idempotency key không tạo payment thứ hai; trạng thái và transaction ID nhất quán; nếu key/body mâu thuẫn thì xử lý theo hợp đồng.
6. Vì response thành công không đảm bảo state transition đúng, và lỗi giữa chừng có thể tạo tác động phụ một phần.
7. Khi cùng snapshot, filter, quyền và sort ổn định; nếu hợp đồng chỉ đảm bảo tập thì so sánh tập, nếu đảm bảo thứ tự thì so sánh chuỗi.
8. Contract test xác minh hành vi được công bố giữa consumer/provider; integration test xác minh các thành phần thật kết nối và phối hợp đúng trong môi trường kiểm thử.

## 24. Ghi nhớ khi thiết kế test API

- Thiết kế theo từng endpoint và operation, không chỉ theo URL.
- Dùng hợp đồng API cùng quy tắc nghiệp vụ làm nguồn expected result.
- Kiểm tra path, query, header, body, response và tác động phụ.
- Kết hợp phân lớp tương đương, giá trị biên, bảng quyết định và chuyển trạng thái.
- Kiểm tra cả authentication, authorization và quyền trên từng tài nguyên.
- Xác minh status/schema/values cùng trạng thái lưu và side effect.
- Kiểm tra retry, idempotency, phân trang và concurrency theo semantics được cam kết.
- Giữ dữ liệu và môi trường có thể tái lập; phân biệt lỗi API với lỗi phụ thuộc.
- Truy vết test ID tới requirement, endpoint, operation và bằng chứng.
- Báo rõ giả định và khoảng trống chưa xác nhận; không tự suy diễn expected behavior.
