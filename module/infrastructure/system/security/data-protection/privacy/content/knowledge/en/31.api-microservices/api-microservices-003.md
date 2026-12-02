# Thiết kế response tối thiểu trong API và microservices

## 1. Vì sao API cần trả về ít dữ liệu nhất có thể?

Trong hệ thống có nhiều API và microservices, một dịch vụ có thể lưu thông tin phong phú về khách hàng để xử lý đơn hàng, hỗ trợ giao hàng, thanh toán hoặc chăm sóc khách hàng. Tuy nhiên, ứng dụng hiển thị danh sách đơn hàng chỉ cần mã đơn, trạng thái, thời điểm đặt và tổng tiền. Nếu API trả cả email, số điện thoại, địa chỉ, lịch sử xác thực hoặc mã định danh nội bộ, mỗi lần gọi API lại tạo thêm một bản sao dữ liệu nhạy cảm ở trình duyệt, ứng dụng di động, mạng truyền tải, hệ thống giám sát và các dịch vụ trung gian.

**Thiết kế response tối thiểu** là nguyên tắc chỉ đưa vào phản hồi API những trường **thực sự cần thiết cho tác vụ, người nhận và mục đích xử lý đã xác định**, với độ chi tiết, số lượng bản ghi và thời gian sử dụng phù hợp. Đây là biểu hiện của **data minimization** và **Privacy by Design** trong trao đổi dữ liệu giữa các thành phần.

Trong phạm vi module `SECURITY_DATA_PROTECTION_PRIVACY`, nguyên tắc này gắn với bảo vệ quyền riêng tư trên toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, hạn chế thu thập và chia sẻ, thông báo minh bạch, kiểm soát truy cập, lưu giữ, xóa dữ liệu, thực hiện quyền của chủ thể và đánh giá tác động quyền riêng tư.

Ví dụ, một màn hình danh sách đơn hàng có yêu cầu:

> “Cho khách hàng biết những đơn hàng đã đặt và trạng thái giao hàng.”

Với mục đích đó, một response gồm mã đơn, ngày đặt, tổng tiền và trạng thái là đủ. Không có nhu cầu nghiệp vụ để trả mật khẩu băm, token phiên, địa chỉ giao hàng đầy đủ hay lịch sử liên hệ.

**Response tối thiểu không có nghĩa response ngắn bằng mọi giá.** Nó phải đủ đúng và đủ ý nghĩa cho tác vụ hợp lệ, đồng thời tránh thông tin không cần thiết. Không được loại bỏ dữ liệu pháp luật hoặc quy trình hợp lệ yêu cầu cung cấp cho chủ thể khi họ thực hiện quyền truy cập dữ liệu, cũng không được làm sai kết quả nghiệp vụ.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định trường dữ liệu nào nên/không nên xuất hiện trong từng response theo người nhận và mục đích.
2. Phân biệt giảm dữ liệu trả về với ẩn giao diện, masking, phân quyền và giảm truy vấn dữ liệu ở backend.
3. Thiết kế DTO, schema, projection và các giới hạn response an toàn cho REST, GraphQL và giao tiếp giữa microservices.
4. Ngăn rò rỉ qua thông báo lỗi, header, cache, danh sách kết quả, logging và dữ liệu bên thứ ba.
5. Kiểm thử hợp đồng API, quyền truy cập theo bản ghi/trường, vòng đời dữ liệu và tác động quyền riêng tư khi thay đổi schema.

## 2. Phân biệt các lớp giảm thiểu dữ liệu

Một hệ thống có thể thực thi các kiểm soát tại nhiều điểm khác nhau:

| Lớp | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Thu thập | Có cần lấy và lưu trường này từ đầu không? | Không yêu cầu ngày sinh nếu chỉ cần kiểm tra người dùng đủ điều kiện về độ tuổi |
| Truy xuất dữ liệu | Backend có cần đọc toàn bộ bản ghi không? | Chỉ SELECT các cột phục vụ màn hình |
| Xử lý nội bộ | Dịch vụ có cần chuyển dữ liệu gốc qua nhiều bước không? | Truyền mã tham chiếu thay vì địa chỉ/email |
| **Response** | Người nhận có cần biết từng trường đang trả về không? | Trả `display_name` thay vì hồ sơ cá nhân đầy đủ |
| Hiển thị | UI có cần hiển thị giá trị nguyên bản không? | Chỉ hiển thị bốn số cuối của tài khoản khi phù hợp |
| Lưu giữ | Response đã được nhận sẽ tồn tại trong cache, log và thiết bị bao lâu? | `Cache-Control: no-store` cho dữ liệu nhạy cảm khi phù hợp |

Chỉ bỏ một thuộc tính khỏi giao diện không bảo vệ được nó nếu response JSON vẫn chứa giá trị. Cũng vậy, chỉ cắt trường ở frontend không giải quyết nguy cơ rò rỉ từ Network tab, mã ứng dụng bị phân tích, proxy, plugin hay thiết bị bị xâm nhập.

**Giảm response**, **ủy quyền truy cập**, **masking** và **mã hóa** hỗ trợ nhau nhưng không thay thế nhau:

- **Giảm response:** không gửi trường không cần thiết.
- **Authorization:** chỉ cho phép đúng chủ thể/ứng dụng nhận đúng dữ liệu mà họ có quyền.
- **Masking/redaction:** làm giảm độ chi tiết của giá trị thực sự cần trình bày.
- **Encryption in transit/at rest:** bảo vệ dữ liệu khi truyền và lưu trữ, nhưng bên nhận sau khi giải mã vẫn có thể nhìn thấy trường được trả về.
- **Pseudonymization/tokenization:** dùng mã tham chiếu thay giá trị gốc trong các trường hợp phù hợp, nhưng mã đó vẫn có thể liên kết đến một cá nhân.

Ưu tiên xác định mục đích và loại bỏ dữ liệu không cần thiết trước khi cân nhắc các biện pháp che giấu bổ sung.

## 3. Những kiểu rò rỉ thường gặp trong response

### 3.1. Trả nguyên object từ cơ sở dữ liệu

Một ORM có thể trả đối tượng `User` với nhiều thuộc tính, và controller xuất thẳng đối tượng này thành JSON. Một trường mới do nhóm khác thêm vào entity sẽ tự xuất hiện trong API mà không qua đánh giá quyền riêng tư.

Ví dụ phản hồi **không nên gửi** cho màn hình hồ sơ công khai:

```json
{
  "id": "usr_219",
  "display_name": "Nguyễn Lan",
  "email": "lan.nguyen@example.test",
  "phone": "+84 901 234 567",
  "date_of_birth": "1997-02-18",
  "password_hash": "<internal-hash>",
  "mfa_secret": "<internal-secret>",
  "internal_risk_score": 0.74,
  "last_login_ip": "203.0.113.24",
  "is_internal_staff": false
}
```

Các giá trị trên là dữ liệu minh họa. Việc trả `password_hash` hoặc `mfa_secret` đặc biệt nguy hiểm; chúng không thuộc phản hồi của hồ sơ người dùng. Các trường khác cũng chỉ được trả khi tác vụ hợp lệ thực sự cần.

Response phù hợp hơn cho **hồ sơ công khai**:

```json
{
  "id": "usr_public_8K2",
  "display_name": "Nguyễn Lan"
}
```

Cần phân biệt `usr_public_8K2` là mã tham chiếu hiển thị; nếu có thể dùng để liên kết hoạt động của một người thì vẫn có thể là dữ liệu cá nhân. Không nên tạo một mã định danh liên kết toàn hệ thống chỉ để tiện lập trình.

### 3.2. Trả toàn bộ đối tượng lồng nhau

Một đơn hàng có thể chứa `customer`, `payments`, `shipments` và `support_notes`. Nếu API trả toàn bộ quan hệ:

- Người nhận danh sách đơn hàng có thể nhận địa chỉ, ghi chú hỗ trợ hoặc chi tiết thanh toán không cần thiết.
- Microservice trung gian có thể vô tình ghi lại payload nhạy cảm vào trace và hàng đợi.
- Một lần bổ sung quan hệ trong ORM/serializer có thể mở rộng dữ liệu đã xuất mà không đổi đường dẫn API.

Không dùng cách `serialize(order)` với toàn bộ quan hệ làm hợp đồng trả về mặc định.

### 3.3. Rò rỉ qua metadata và thông báo lỗi

Trường nội dung chính có thể đã tối thiểu, nhưng phần khác của response vẫn tiết lộ dữ liệu:

- Header chứa mã định danh hoặc token không phù hợp.
- Thông báo lỗi nhắc nguyên văn email, số điện thoại, số thẻ, câu SQL, stack trace hoặc endpoint nội bộ.
- Trường `debug`, `raw_payload`, `internal_notes`, `audit_context`.
- Tổng số bản ghi, bộ lọc hoặc thông tin thứ tự giúp suy đoán người dùng khác.
- Link phân trang hoặc `Location` chứa dữ liệu cá nhân trong query string.

**Response** phải được hiểu là toàn bộ kết quả HTTP hoặc thông điệp RPC, gồm body, status, headers, metadata, link và phần lỗi.

## 4. Bắt đầu từ mục đích và người nhận

Trước khi chọn trường JSON, cần lập danh sách các **use case** và câu hỏi: ai sử dụng response, để làm gì, trong hoàn cảnh nào?

Ví dụ một dịch vụ khách hàng có các use case:

| Người nhận | Mục đích | Trường thường cần | Trường không cần trong tác vụ |
| --- | --- | --- | --- |
| Màn hình danh sách đơn của chính khách hàng | Xem đơn đã đặt | Mã đơn, thời gian, trạng thái, tổng tiền | Email, địa chỉ đầy đủ, điểm rủi ro |
| Màn hình theo dõi đơn được xác thực | Biết trạng thái vận chuyển | Mã đơn, trạng thái, mốc giao hàng dự kiến | Nội dung thẻ thanh toán, lịch sử xác thực |
| Nhân viên hỗ trợ xử lý ticket cụ thể | Tra cứu tiến trình đơn | Mã đơn, trạng thái, thông tin hỗ trợ tối thiểu | Toàn bộ lịch sử tài khoản và ghi chú nội bộ ngoài vụ việc |
| Dịch vụ giao hàng được ủy quyền | Thực hiện giao đúng đơn | Thông tin liên hệ/giao hàng cần thiết, mã vận đơn | Giá trị thanh toán không liên quan |
| Dịch vụ phân tích | Thống kê thời gian giao và tỷ lệ hủy | Dữ liệu sự kiện/tổng hợp, mã theo phạm vi nếu cần | Tên, điện thoại, địa chỉ cụ thể |
| API đối tác | Trả kết quả theo thỏa thuận | Tập trường đã duyệt trong hợp đồng | Trường không thuộc mục đích tích hợp |

Cùng một bản ghi có thể sinh ra **nhiều response khác nhau** theo nhiệm vụ. Không nên tạo một endpoint “siêu chi tiết” dùng chung cho mọi vai trò rồi trông chờ frontend tự bỏ trường.

### Ma trận quyết định trường dữ liệu

Khi xem một trường `field_x`, hãy trả lời tuần tự:

1. Nó có bắt buộc cho hành động hiện tại không, hay chỉ “có thể sau này sẽ cần”?
2. Người nhận đã được xác thực và có quyền với **bản ghi** này chưa?
3. Người nhận có quyền với **trường** này và đúng mục đích không?
4. Có thể thay trường bằng dạng ít chi tiết hơn: cờ đúng/sai, phạm vi, tổng hợp, bốn ký tự cuối hoặc mã tham chiếu không?
5. Trường có thuộc loại dữ liệu nhạy cảm hoặc có thể suy ra thông tin cá nhân khi kết hợp với trường khác không?
6. Phản hồi sẽ được lưu ở đâu: browser cache, ứng dụng di động, CDN, log, gateway, bên thứ ba?
7. Thời gian lưu, việc xóa và cách đáp ứng quyền của chủ thể dữ liệu được xử lý thế nào?

Tài liệu hợp đồng nên nêu rõ **mục đích và người nhận** của từng nhóm trường, thay vì chỉ liệt kê tên và kiểu dữ liệu.

## 5. Thiết kế hợp đồng REST theo từng use case

Giả sử backend có bảng `orders` với các trường: mã đơn, chủ sở hữu, trạng thái, tổng tiền, địa chỉ, thông tin liên hệ, ghi chú hỗ trợ, mã phương thức thanh toán và metadata chống gian lận.

### 5.1. Danh sách: trả một bản tóm tắt

Yêu cầu:

```http
GET /v1/me/orders?limit=20
Authorization: Bearer <access-token>
```

Phản hồi ví dụ:

```json
{
  "items": [
    {
      "id": "ord_207",
      "status": "in_transit",
      "placed_at": "2026-11-30T02:00:00Z",
      "total": {
        "amount_minor": 245000,
        "currency": "VND"
      }
    }
  ],
  "next_cursor": null
}
```

Danh sách không cần email, số điện thoại, ghi chú vận hành, địa chỉ đầy đủ hoặc mối quan hệ ORM. `total.amount_minor` là ví dụ dùng đơn vị nhỏ nhất của tiền tệ; cần xác định cách biểu diễn tiền theo hợp đồng để tránh lỗi làm tròn.

### 5.2. Chi tiết: chỉ thêm các trường phục vụ màn hình chi tiết

Yêu cầu:

```http
GET /v1/me/orders/ord_207
Authorization: Bearer <access-token>
```

Phản hồi ví dụ:

```json
{
  "id": "ord_207",
  "status": "in_transit",
  "placed_at": "2026-11-30T02:00:00Z",
  "total": {
    "amount_minor": 245000,
    "currency": "VND"
  },
  "shipment": {
    "carrier_label": "Đơn vị vận chuyển",
    "tracking_ref": "ship_52P",
    "estimated_delivery_date": "2026-12-03"
  }
}
```

Không mở rộng response chỉ vì người dùng có quyền xem đơn của mình. Nếu có chức năng xem/chỉnh địa chỉ giao hàng, có thể sử dụng **hợp đồng riêng có kiểm soát** cho tác vụ đó, với điều kiện xử lý đã xác định.

### 5.3. Endpoint theo tác vụ thay cho “trả tất cả”

Ví dụ thay vì trả ngày sinh đầy đủ khi chỉ cần biết người dùng có đủ điều kiện tuổi:

```json
{
  "eligible": true
}
```

Tuy nhiên, trạng thái `eligible` vẫn có thể tiết lộ một thuộc tính cá nhân nếu nó phản ánh điều kiện nhạy cảm. Cần giới hạn người nhận và tránh để endpoint này trở thành kênh dò thông tin. Bản thân trường Boolean không bảo đảm an toàn hay ẩn danh.

### 5.4. Tách public API và internal API

Không nên giả định “internal” đồng nghĩa không nhạy cảm. Các dịch vụ nội bộ có tài khoản kỹ thuật, hệ thống log và nhà vận hành riêng; dữ liệu được chia sẻ nội bộ vẫn thuộc mục đích và kiểm soát quyền riêng tư. Hãy tạo hợp đồng response giữa các microservices theo trường cần thiết của từng tác vụ thay vì dùng chung DTO chứa tất cả thuộc tính của entity.

## 6. DTO, projection và allowlist trường

### 6.1. Dùng DTO riêng cho response

**Data Transfer Object (DTO)** là kiểu dữ liệu xác định cấu trúc trả về cho một use case. Response nên được tạo bằng **allowlist**: chỉ sao chép các trường đã được duyệt, không tạo bằng phép “lấy tất cả rồi xóa vài trường”.

Ví dụ mã TypeScript giản lược:

```typescript
type OrderListItemDto = {
  id: string;
  status: "created" | "in_transit" | "delivered" | "cancelled";
  placed_at: string;
  total: {
    amount_minor: number;
    currency: string;
  };
};

function toOrderListItemDto(order: AuthorizedOrder): OrderListItemDto {
  return {
    id: order.publicId,
    status: order.status,
    placed_at: order.placedAt.toISOString(),
    total: {
      amount_minor: order.totalMinor,
      currency: order.currency
    }
  };
}
```

Hàm chỉ tạo trường được chọn. Việc thêm `phone`, `internalNotes` hoặc `fraudScore` vào entity nội bộ **không tự động mở rộng response**.

Trong thực tế nên kiểm tra ở cả schema response lúc chạy, đặc biệt nếu đối tượng được xử lý qua serializer động. Kiểu TypeScript chỉ kiểm tra khi biên dịch và không thay thế cơ chế xác thực/phân quyền tại runtime.

### 6.2. Chỉ đọc các cột cần từ database khi hợp lý

```sql
SELECT public_order_id, status, placed_at, total_minor, currency
FROM orders
WHERE tenant_id = :authorized_tenant_id
  AND owner_user_id = :authenticated_user_id
ORDER BY placed_at DESC, id DESC
LIMIT :server_enforced_limit;
```

Ở đây `authenticated_user_id` và `authorized_tenant_id` phải được suy ra từ danh tính đã xác thực và quyền thật sự, **không lấy trực tiếp từ query parameter do client cung cấp**. Truy vấn minh họa chưa mô tả đầy đủ cơ chế phân trang bằng cursor.

Projection tại database giúp giảm dữ liệu đi qua bộ nhớ của service, nhưng **không tự thay thế kiểm tra quyền hoặc hợp đồng response**. Một truy vấn ít cột vẫn có thể trả bản ghi của người khác nếu điều kiện truy cập sai.

### 6.3. Một endpoint có nhiều cấp dữ liệu

Nếu cần biến thể response, có thể thiết kế các endpoint hoặc dạng xem rõ ràng:

- `GET /v1/me/orders`: bản tóm tắt.
- `GET /v1/me/orders/{id}`: chi tiết hợp lệ của đơn.
- `GET /v1/me/orders/{id}/shipping-address`: chỉ dành cho tác vụ xem địa chỉ và có quyền phù hợp.

Đường dẫn là minh họa; tên cụ thể tùy hệ thống. Việc tách endpoint giúp nhìn rõ mục đích nhưng mỗi endpoint vẫn phải có phân quyền ở backend.

## 7. Phân quyền ở hai mức: đối tượng và trường

Giảm thiểu dữ liệu và bảo vệ truy cập phải được áp dụng đồng thời:

- **Object-level authorization:** người gọi có được đọc bản ghi này không?
- **Field-level authorization:** trong bản ghi được phép đọc, người gọi có được thấy trường cụ thể không?

Ví dụ nhân viên hỗ trợ có quyền xem trạng thái đơn trong một ticket được giao, nhưng không tự động được thấy địa chỉ hoặc số điện thoại. Cùng người đó cũng không được truy vấn đơn thuộc tenant khác.

### Luồng xử lý hợp lệ

```mermaid
flowchart TD
    A[Request đến API] --> B[Xác thực danh tính dịch vụ/người dùng]
    B --> C[Xác định mục đích và phạm vi từ nguồn tin cậy]
    C --> D{Có quyền với đối tượng?}
    D -->|Không| E[Từ chối với lỗi đã giảm thông tin]
    D -->|Có| F[Chọn dữ liệu cần thiết ở backend]
    F --> G{Trường nào được phép với tác vụ?}
    G --> H[Map sang response DTO allowlist]
    H --> I[Kiểm tra schema và giới hạn kích thước]
    I --> J[Áp dụng header/cache theo độ nhạy cảm]
    J --> K[Trả response]
```

Lưu ý: nhánh “Có” sau kiểm tra quyền đối tượng chưa hoàn tất phân quyền; backend phải lọc các trường theo quyền chi tiết.

### Mã giả của endpoint an toàn

```typescript
async function getMyOrderDetail(req: AuthenticatedRequest, res: Response) {
  const identity = req.authenticatedIdentity; // do middleware tin cậy cấp
  const orderId = validateOrderId(req.params.orderId);

  // Query đã ràng buộc quyền theo user và tenant.
  const order = await orderRepository.findOwnedOrder({
    publicOrderId: orderId,
    ownerUserId: identity.userId,
    tenantId: identity.tenantId
  });

  if (!order) {
    return res.status(404).json({ code: "NOT_FOUND" });
  }

  const dto = toOrderDetailDto(order); // allowlist theo hợp đồng
  const validated = orderDetailResponseSchema.parse(dto);

  res.setHeader("Cache-Control", "private, no-store");
  return res.status(200).json(validated);
}
```

Đây là mã minh họa, chưa phải triển khai đầy đủ. `AuthenticatedRequest`, `findOwnedOrder`, `toOrderDetailDto` và schema phải được xây dựng và kiểm thử thật; điều kiện owner/tenant cần được bảo đảm ở mọi đường đọc. Việc chọn `404` cho tài nguyên không truy cập được là một lựa chọn thiết kế để hạn chế tiết lộ sự tồn tại của đối tượng, cần áp dụng nhất quán với hợp đồng và chính sách API. Không dùng HTTP status để che lỗi phân quyền ở nơi khác.

### Bẫy thường gặp: truy cập theo mã người dùng tự khai

Ví dụ endpoint `GET /users/{userId}/orders` mà backend chỉ kiểm tra “đã đăng nhập” rồi dùng `userId` từ URL để đọc đơn có nguy cơ **Broken Object Level Authorization (BOLA/IDOR)**. Người dùng có thể đổi ID để xem dữ liệu người khác. Response có ít trường vẫn là rò rỉ khi bản ghi không thuộc quyền của người gọi.

Tương tự, việc trả số điện thoại đầy đủ cho một vai trò chỉ cần xem tình trạng giao hàng là lỗi **phân quyền ở cấp thuộc tính** dù đối tượng đã được phép đọc.

## 8. Cách xử lý trường tùy chọn, null và dữ liệu đã che

API cần định nghĩa rõ ngữ nghĩa khi một trường không xuất hiện:

| Cách thể hiện | Ý nghĩa có thể được quy định | Lưu ý |
| --- | --- | --- |
| Không có khóa trong JSON | Trường không thuộc projection hoặc không được cung cấp trong hợp đồng | Không cho client suy đoán tùy tiện “đã bị từ chối quyền” |
| `"field": null` | Chưa có giá trị hoặc không áp dụng, theo hợp đồng | Không dùng `null` vừa để chỉ “không có” vừa “không được xem” nếu tạo hiểu nhầm |
| Giá trị đã masking | Trường phục vụ hiển thị với phần thông tin được che | Giá trị đã che vẫn có thể liên kết/nhận diện trong một số ngữ cảnh |
| Trường Boolean hoặc trạng thái | Một kết luận nghiệp vụ thay cho dữ liệu đầu vào | Cần đánh giá nguy cơ suy đoán thuộc tính nhạy cảm |
| Trả lỗi có kiểm soát | Tác vụ hoặc quyền không cho phép truy cập | Không tiết lộ sự tồn tại của dữ liệu vượt nhu cầu |

Ví dụ, khi xác nhận số điện thoại đã đăng ký với người dùng:

```json
{
  "verification_channel": "sms",
  "destination_hint": "*** *** 4567"
}
```

Chỉ hiển thị phần đuôi khi thật sự giúp người dùng nhận biết kênh xác thực. Phần đuôi số điện thoại có thể vẫn nhạy cảm trong một số bối cảnh; không được dùng để hiển thị số của người khác. Đối với chức năng gửi OTP, không trả mã OTP hoặc thông tin bí mật trong response.

Quan trọng hơn, frontend không nên dựa vào trạng thái “không có trường” để xác định quyền. Quyền cần được giải quyết ở backend và giao diện có thể dùng một capability response riêng, được phân quyền và giảm thông tin, nếu cần.

## 9. Sparse fields, expand và GraphQL: linh hoạt nhưng dễ vượt phạm vi

### 9.1. Sparse fieldsets

Một số API cho client yêu cầu trường qua query:

```http
GET /v1/orders/ord_207?fields=id,status,total
```

Cách này có thể giảm băng thông, nhưng **client không có quyền quyết định trường nào được phép trả**. Phải tính giao của ba tập hợp:

> Trường thực sự trả = trường được hợp đồng cho phép ∩ trường người gọi có quyền ∩ trường phục vụ tác vụ (và được yêu cầu nếu API hỗ trợ chọn trường).

Cần giới hạn tên trường hợp lệ, các tổ hợp hợp lệ và định nghĩa chi phí truy vấn. Request như `fields=*,customer.password_hash` phải bị từ chối hoặc không cho phép, không được tự động trả dữ liệu nhạy cảm.

### 9.2. Expand/include quan hệ

Tùy chọn như `?include=customer,payment,shipments` có thể làm một endpoint vốn đơn giản trở thành bộ xuất dữ liệu hàng loạt. Nên chỉ cho phép danh sách quan hệ cụ thể, có phân quyền theo từng quan hệ, giới hạn độ sâu, số lượng và độ nhạy cảm.

Ví dụ, `include=shipment_summary` có thể hợp lý, còn `include=payment_internal_risk_profile` phải bị từ chối với đối tượng/role không đủ quyền.

### 9.3. GraphQL

GraphQL cho phép client chọn trường cần đọc, nhưng **việc client tự chọn trường không tự động thực thi data minimization**. Nếu schema vô tình công khai `User.email` hoặc `Order.internalNotes`, client có thể cố truy vấn các trường đó.

```graphql
query MyOrders {
  myOrders(first: 10) {
    edges {
      node {
        id
        status
        total {
          amountMinor
          currency
        }
      }
    }
  }
}
```

Backend vẫn phải:

- Chỉ công khai trường thuộc hợp đồng phù hợp với vai trò người gọi.
- Kiểm tra quyền ở từng resolver và đối tượng/quan hệ.
- Giới hạn độ sâu, độ phức tạp, lượng kết quả, alias và truy vấn lồng nhau.
- Không xuất mặc định toàn bộ entity qua resolver động.
- Giảm dữ liệu trong `errors`, `extensions` và tracing.
- Đánh giá các lựa chọn introspection, caching, persisted query theo bối cảnh.

**Một truy vấn GraphQL nhỏ không an toàn nếu các đối tượng trả về thuộc sai tenant**; một schema có ít trường cũng không thay thế kiểm tra quyền theo mục đích.

## 10. Response của microservices: đừng truyền dư dữ liệu theo chuỗi

Trong hệ thống phân tán, một response có thể đi qua nhiều dịch vụ:

```mermaid
sequenceDiagram
    participant UI as Ứng dụng khách
    participant BFF as API Gateway/BFF
    participant O as Order Service
    participant C as Customer Service
    participant S as Shipping Service

    UI->>BFF: GET /me/orders/ord_207
    BFF->>O: Đọc trạng thái đơn đã được xác thực/ủy quyền
    O-->>BFF: OrderSummaryDto
    BFF->>S: Tra cứu mốc giao hàng được phép
    S-->>BFF: ShipmentSummaryDto
    Note over BFF,C: Không gọi Customer Service nếu tác vụ không cần PII
    BFF-->>UI: OrderDetailDto tối thiểu
```

**BFF (Backend for Frontend)** hoặc API gateway có thể kết hợp dữ liệu, nhưng không nên nhận toàn bộ hồ sơ rồi bỏ trường ở bước cuối nếu không cần. Giảm dữ liệu ở điểm xuất phát để giảm nguy cơ ghi log, cache hoặc rò rỉ tại các hop trung gian.

### Hợp đồng theo mục đích giữa các dịch vụ

| Consumer | Producer | Tập dữ liệu nên trao đổi |
| --- | --- | --- |
| Trang đơn hàng | Order Service | Tóm tắt đơn và trạng thái |
| Giao vận | Shipping Service | Mã vận đơn, tình trạng, mốc giao dự kiến |
| Gửi thông báo | Contact Service | Thông tin liên hệ được phép cho lần gửi cụ thể |
| Báo cáo kinh doanh | Analytics Service | Thống kê/tổng hợp hoặc định danh theo phạm vi khi cần |
| Chống gian lận | Risk Service | Kết quả/risk decision cần thiết theo chính sách, không mặc định xuất toàn bộ tín hiệu thô |

Trong một số tích hợp, dịch vụ nhận thực sự cần dữ liệu cá nhân gốc, ví dụ đối tác vận chuyển cần tên, địa chỉ giao hàng. Khi đó nên trao đổi **đúng dữ liệu bắt buộc**, qua kênh bảo vệ, với quyền truy cập và mục đích rõ ràng; không ngụy tạo dữ liệu hoặc cắt bỏ trường khiến nhiệm vụ không thể thực hiện.

### Events, messages và gRPC

Nguyên tắc tương tự áp dụng cho event streaming, message queue và RPC:

- Event `OrderCreated` phát cho nhiều consumer không nên chứa toàn bộ profile khách hàng.
- Hạn chế đưa payload nhạy cảm vào message headers, dead-letter queue, retry log và tracing.
- Định nghĩa protobuf/message schema phục vụ đúng consumer; kiểm soát thay đổi schema và quyền subscribe.
- Token/mã tham chiếu vẫn có thể là dữ liệu cá nhân nếu liên kết được với người.
- Nếu payload cần dữ liệu nhạy cảm, dùng kênh/queue và chính sách riêng, đặt thời hạn lưu và hạn chế truy cập.

Một event được lưu nhiều tháng trong log sự kiện có vòng đời khác một response HTTP chỉ nằm trong bộ nhớ ngắn hạn; cả hai đều cần đánh giá nhưng kiểm soát lưu giữ không giống nhau.

## 11. Danh sách, tìm kiếm, lọc và phân trang

API danh sách là một nguồn rò rỉ lớn: trả ít trường nhưng **quá nhiều bản ghi** vẫn có thể cho phép liệt kê người dùng hoặc hồ sơ.

### 11.1. Giới hạn số lượng

Ví dụ:

```http
GET /v1/me/orders?limit=20&cursor=next_8K2
```

Chính sách server nên quy định giới hạn tối đa cho `limit`, giới hạn khoảng thời gian truy vấn nếu cần, quyền xem tập dữ liệu và cơ chế phân trang nhất quán. Không tin `limit=1000000` hay để tham số vắng mặt dẫn tới toàn bộ dữ liệu.

`next_cursor` nên là token phân trang không tiết lộ trực tiếp email, số thẻ, SQL offset hoặc dữ liệu nhạy cảm; cần bảo vệ tính toàn vẹn/ràng buộc ngữ cảnh khi áp dụng. Cursor không được trở thành bằng chứng quyền truy cập thay cho xác thực.

### 11.2. Tránh lộ dữ liệu qua khả năng tìm kiếm

Ví dụ một endpoint `GET /users?email=...` có thể cho phép dò xem email nào đã đăng ký dù response chỉ có `found: true`. Xem xét phân quyền chức năng tra cứu, rate limiting, làm đồng nhất thông báo hợp lý và kiểm soát chống liệt kê.

Trường lọc, sắp xếp và thống kê tổng số cũng có thể tiết lộ thuộc tính nhạy cảm. Một response `total_count=1` sau khi lọc theo trạng thái sức khỏe của nhóm nhỏ có thể giúp suy đoán danh tính. Khi báo cáo có nhóm nhỏ, cân nhắc ngưỡng hiển thị hoặc tổng hợp phù hợp với mục đích, cùng biện pháp chống suy luận theo truy vấn lặp lại.

### 11.3. Phân quyền theo tenant và hàng dữ liệu

Giới hạn trường không xử lý được lỗi đọc chéo tenant. Nếu hệ thống đa tenant, mọi truy vấn, join, cache key và response phải giữ ranh giới tenant. Không cho người gọi tự khai `tenant_id` để vượt ràng buộc; tenant hiệu lực đến từ danh tính và chính sách quyền đã được kiểm chứng.

## 12. Lỗi, metadata và header cũng phải tối thiểu

### 12.1. Lỗi có thể hiểu mà không lộ dữ liệu

Phản hồi lỗi không nên chứa stack trace, SQL query, thông tin cấu hình, thông tin bí mật, request body hoặc dữ liệu của người dùng khác.

Ví dụ response lỗi nghiệp vụ:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-request",
  "title": "Yêu cầu không hợp lệ",
  "status": 400,
  "code": "INVALID_INPUT",
  "request_id": "req_9FD8"
}
```

Cấu trúc trên minh họa cách biểu diễn lỗi; các trường và mã tùy hợp đồng. Có thể cung cấp thêm lỗi theo trường khi cần hỗ trợ sửa nhập liệu, nhưng **không echo nguyên giá trị nhạy cảm** và không đưa chi tiết nội bộ ra ngoài. Sử dụng `request_id` để đội vận hành đối chiếu log đã được phân quyền thay vì đính toàn bộ stack trace trong response.

### 12.2. Những trường hợp cần thống nhất thông báo

- Đăng nhập hoặc yêu cầu đặt lại mật khẩu: tránh phản hồi làm lộ tài khoản có tồn tại nếu chính sách yêu cầu chống dò tài khoản.
- Tìm bản ghi không thuộc quyền: trả lỗi được chuẩn hóa, tránh lộ thông tin của chủ thể khác.
- Xác minh OTP: không trả OTP, hash, secret hoặc giá trị có thể giúp đoán OTP.
- Thanh toán: không trả đầy đủ số thẻ, mã xác minh, payload xử lý thẻ hoặc thông tin nội bộ chống gian lận.

Việc lựa chọn HTTP status và thông báo phải cân bằng tính đúng đắn của giao thức, trải nghiệm và nguy cơ dò thông tin; không có một cách che dấu phù hợp cho mọi trường hợp.

### 12.3. Giảm thông tin ở headers và links

Rà soát:

- `Location` có chứa token, PII hoặc đường dẫn nội bộ không?
- `Set-Cookie` có thuộc tính bảo vệ phù hợp và có bị ghi vào log không?
- Có vô tình đưa thông tin cá nhân vào custom headers, trace baggage hoặc correlation ID không?
- Link phân trang có sao chép query string chứa email, số điện thoại hoặc token không?
- Header lỗi có tiết lộ thông tin triển khai không cần thiết không?

Không đặt API key, mã phiên hay dữ liệu nhạy cảm trong URL chỉ vì tiện sao chép. URL thường xuất hiện trong lịch sử, proxy, log và nguồn giới thiệu.

## 13. Cache và các bản sao phát sinh sau response

Response trả về tối thiểu vẫn có thể bị lưu tại nhiều lớp: CDN, proxy, browser cache, service worker, ứng dụng di động, SDK, APM, công cụ kiểm thử, file HAR hoặc log gateway.

### Những câu hỏi trước khi cho phép cache

1. Response có chứa dữ liệu cá nhân hoặc dữ liệu khác nhau theo người dùng/tenant không?
2. Có cache dùng chung giữa nhiều người gọi không?
3. Cache key có phân biệt đầy đủ danh tính/phạm vi hay không?
4. Khi chủ thể sửa hoặc xóa dữ liệu, có cơ chế vô hiệu hóa cache không?
5. Cache và snapshot lưu bao lâu, ai có quyền đọc?
6. Tính khả dụng/hiệu năng có đủ lý do để lưu loại dữ liệu này không?

Với response chứa dữ liệu cá nhân nhạy cảm, `Cache-Control: no-store` thường là lựa chọn phù hợp. Với dữ liệu riêng tư được phép cache trong một bối cảnh cụ thể, cần thiết kế `private`, TTL và cache key thích hợp; không dùng CDN shared cache theo mặc định cho response cá nhân hóa. Header cache phải được cấu hình, kiểm thử tại proxy/CDN và áp dụng nhất quán; một khai báo riêng lẻ chưa bảo đảm mọi bản sao bên ngoài đều biến mất.

**Không nhầm giảm kích thước payload với giảm lượng dữ liệu lưu trên thiết bị.** Một trường email được trả về cho người dùng hợp lệ vẫn có thể bị lưu dài hạn trong local database hoặc crash report nếu ứng dụng quản lý vòng đời kém.

## 14. Logging, tracing và observability của response

Tránh ghi toàn bộ response body vào log chỉ để debug, đặc biệt với endpoint hồ sơ, đơn hàng, xác thực hoặc thông tin nhạy cảm. Một response DTO đã được giảm trường có thể vẫn chứa dữ liệu cá nhân mà đội vận hành không cần đọc.

Thay vì:

```text
200 GET /v1/me/orders/ord_207 response_body=<complete JSON>
```

ưu tiên metadata kỹ thuật tối thiểu:

```json
{
  "timestamp": "2026-11-30T03:21:40Z",
  "service": "order-api",
  "route_pattern": "/v1/me/orders/{order_id}",
  "status_code": 200,
  "latency_ms": 61,
  "request_id": "req_9FD8",
  "response_schema": "OrderDetailDto/v1",
  "response_bytes": 482
}
```

Mã request/trace vẫn có thể liên kết đến dữ liệu cá nhân trong hệ thống khác và phải được bảo vệ bằng phân quyền, thời hạn lưu và mục đích phù hợp. Không ghi nguyên access token, giá trị cookie, số thẻ hoặc trường dữ liệu cá nhân vào span attributes. Khi cần debug một trường, dùng cơ chế quan sát có phạm vi, thời hạn, phê duyệt và kiểm toán thích hợp.

## 15. Trả thông tin cho đối tác và bên thứ ba

Các API đối tác cần hợp đồng tách biệt với API nội bộ. Khi cho đối tác logistics biết đơn cần giao, thông tin liên hệ và địa chỉ có thể thực sự cần; nhưng đối tác đó không có lý do mặc định để nhận lịch sử mua hàng, tình trạng tài khoản, ghi chú chăm sóc khách hàng hoặc định danh quảng cáo.

Mỗi hợp đồng cần mô tả:

- Mục đích và bên nhận được phê duyệt.
- Danh sách trường cụ thể, ngữ nghĩa, phạm vi bản ghi và trường nhạy cảm.
- Phân quyền client, tenant, mã đơn/đối tượng và loại tác vụ.
- Biện pháp bảo vệ truyền tải, rate limit, audit và ngăn xuất hàng loạt.
- Quy tắc lưu giữ, chuyển tiếp, xóa và xử lý yêu cầu của chủ thể dữ liệu.
- Cơ chế phê duyệt và kiểm thử khi thêm trường hoặc mở rộng đối tác.

Không cho phép đối tác truyền `include=all` hoặc dùng cùng credential với dịch vụ nội bộ có quyền rộng. Nếu cần payload khác, định nghĩa rõ response theo mục đích thay vì mở cờ “full details”.

**Server-to-server API cũng là điểm chia sẻ dữ liệu.** Dữ liệu không xuất hiện trong trình duyệt không có nghĩa không có nghĩa vụ minh bạch, quản lý đối tác hoặc đánh giá tác động quyền riêng tư.

## 16. Thiết kế thay đổi schema và tính tương thích

API thường phải phát triển. Một nguy cơ phổ biến là “thêm trường là backward compatible” nên không được xem xét kỹ. Với quyền riêng tư, **thêm trường vào response là mở rộng chia sẻ dữ liệu**, ngay cả khi client cũ không dùng trường mới.

Ví dụ PR đề nghị thêm `customer_email` vào `OrderListItemDto` để một màn hình tương lai dùng. Những việc cần làm trước:

1. Xác định use case hiện tại có thật sự cần email không.
2. Kiểm tra API này có consumer nào khác, gồm log, ứng dụng di động cũ, SDK và đối tác.
3. Xem email có thể được thay bằng mã tham chiếu hoặc một endpoint theo tác vụ không.
4. Kiểm tra authorization ở cấp trường và mục đích, thông báo quyền riêng tư, retention và đối tác.
5. Rà soát schema/contract tests và ảnh hưởng caching.
6. Chỉ phát hành sau khi hoàn tất đánh giá và kiểm soát phù hợp.

Đối với API cũ từng trả quá nhiều dữ liệu, giảm trường có thể làm hỏng consumer. Cần lập danh sách consumer, đo usage ở mức metadata an toàn, thống nhất kế hoạch migration, dùng phiên bản endpoint/schema hoặc thời gian chuyển tiếp khi cần. Không kéo dài mãi một response dư dữ liệu vì thiếu tài liệu phụ thuộc.

### Thiết kế schema “an toàn theo mặc định”

- Trường chỉ xuất hiện khi được khai báo trong DTO allowlist.
- Trường nhạy cảm không thể tự xuất qua serializer khi thêm vào entity.
- Giá trị trả về được kiểm tra theo schema của endpoint.
- Tên trường thể hiện ngữ nghĩa nghiệp vụ; trường `internal_*` không xuất ở API công khai.
- Các field tùy chọn có ngữ nghĩa rõ ràng.
- Hợp đồng API có chủ sở hữu, review thay đổi và kiểm tra định kỳ.

## 17. Kiểm thử response tối thiểu

Không nên chỉ kiểm tra rằng endpoint trả status `200` và có các trường mong muốn. Cần kiểm tra **không chứa các trường ngoài hợp đồng**, đồng thời bảo đảm quyền theo đối tượng và dữ liệu nhạy cảm không rò rỉ qua đường phụ.

### 17.1. Ma trận kiểm thử

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Trả danh sách đơn cho người dùng hợp lệ | Chỉ có tập trường tóm tắt được định nghĩa |
| Người dùng A truy vấn ID đơn của B | Từ chối/không trả dữ liệu B, kể cả khi ID đoán được |
| Client yêu cầu `fields=*` | Không được xuất trường nhạy cảm; request bị giới hạn hoặc từ chối |
| Client yêu cầu `include=customer,internalNotes` | Chỉ quan hệ/trường được cho phép có thể xuất |
| User thuộc tenant A thay tenant trong URL/query | Không đọc hoặc tiết lộ dữ liệu tenant B |
| Lập trình viên thêm trường nhạy cảm vào entity | Response DTO không tự có trường đó |
| Endpoint trả lỗi validation | Không echo giá trị nhạy cảm hoặc stack trace |
| Response cá nhân hóa đi qua CDN | Không bị lưu/chia sẻ cho tài khoản khác |
| API gửi dữ liệu cho đối tác | Chỉ trường theo hợp đồng và quyền được cấp |
| Truy vấn GraphQL nhiều lớp hoặc alias | Tôn trọng quyền ở resolver, giới hạn độ sâu/chi phí |
| Thực hiện truy vấn sau khi thu hồi quyền | Không còn truy cập được dữ liệu |
| Xóa/sửa dữ liệu cá nhân | Response và các cache trong phạm vi quản lý phản ánh trạng thái phù hợp |

### 17.2. Contract test theo allowlist

Ví dụ kiểm thử minh họa bằng TypeScript:

```typescript
const allowedFields = new Set(["id", "status", "placed_at", "total"]);

const response = await authenticatedClient.get("/v1/me/orders");
expect(response.status).toBe(200);

for (const item of response.body.items) {
  const keys = Object.keys(item);
  for (const key of keys) {
    expect(allowedFields.has(key)).toBe(true);
  }
  expect(item).not.toHaveProperty("email");
  expect(item).not.toHaveProperty("password_hash");
  expect(item).not.toHaveProperty("internal_risk_score");
}
```

Đây là ví dụ kiểm tra hợp đồng, không thay thế kiểm thử phân quyền. Nên có thêm test với hai tài khoản và hai tenant khác nhau, vai trò khác nhau, trường optional, tình huống lỗi, truy cập bằng API trực tiếp và dữ liệu thực tế dạng edge case. Nếu dùng schema validator, kiểm tra chế độ loại bỏ trường lạ hoặc từ chối trường lạ theo lựa chọn thiết kế.

### 17.3. Quan sát response mà không tăng rò rỉ

Để biết endpoint có dư dữ liệu hay không, có thể kiểm kê **tên trường và kích thước phản hồi**, kết hợp rà soát schema và đánh giá quyền riêng tư. Tránh ghi lại hàng loạt body thật chứa PII để làm công cụ kiểm toán. Khi cần mẫu minh họa, dùng dữ liệu tổng hợp hoặc dữ liệu thử nghiệm không chứa thông tin thực.

## 18. Tình huống thực hành

### Tình huống A: API hồ sơ người dùng

Đội sản phẩm dùng cùng endpoint `GET /users/{id}` cho trang cá nhân của chính người dùng, trang hồ sơ công khai và bảng quản trị. Endpoint trả email, phone, date_of_birth và status nội bộ cho tất cả client; frontend ẩn trường không dùng.

**Phân tích:** vai trò và mục đích khác nhau bị trộn vào một response; việc ẩn UI không ngăn client đọc payload. Trường ngày sinh và số điện thoại có thể không cần trong hồ sơ công khai.

**Hướng cải tiến:** tách hợp đồng công khai, hợp đồng thông tin của chính chủ thể và hợp đồng nhân viên có quyền. Kiểm tra quyền từng đối tượng và trường, dùng allowlist DTO, giảm truy vấn gốc, kiểm thử bằng tài khoản nhiều vai trò.

### Tình huống B: Dịch vụ analytics yêu cầu tất cả trường đơn hàng

Nhóm phân tích muốn báo cáo tỷ lệ đơn bị hủy và thời gian giao trung bình. Họ đề nghị Order Service xuất toàn bộ đơn gồm địa chỉ, điện thoại, ghi chú khách hàng và danh tính thanh toán.

**Phân tích:** chỉ số yêu cầu trạng thái, mốc thời gian và một số thuộc tính phân nhóm cần thiết; dữ liệu nhận diện trực tiếp thường không cần.

**Hướng cải tiến:** gửi sự kiện đã giảm trường hoặc báo cáo tổng hợp. Nếu cần liên kết sự kiện xuyên thời gian, dùng mã tham chiếu theo phạm vi và có thời hạn phù hợp; không coi mã đó đã ẩn danh.

### Tình huống C: API trả ít trường nhưng lộ đơn người khác

Một API trả đúng ba trường `id`, `status`, `total`. Tuy nhiên, endpoint nhận `order_id` bất kỳ và chỉ kiểm tra người gọi đã đăng nhập.

**Phân tích:** response nhỏ vẫn vi phạm quyền riêng tư vì người gọi có thể dò đơn không thuộc mình. Đây là lỗi quyền trên đối tượng.

**Hướng cải tiến:** ràng buộc owner/tenant từ danh tính đã xác thực ở tầng truy vấn và policy; kiểm thử cross-user/cross-tenant và ngăn liệt kê.

### Tình huống D: API đã tối thiểu nhưng response xuất hiện trong log gateway

Controller dùng DTO chuẩn và không trả dữ liệu dư. Tuy nhiên gateway cấu hình ghi cả response body, bao gồm địa chỉ giao hàng hợp lệ, rồi chuyển log cho công cụ quan sát bên thứ ba.

**Phân tích:** dữ liệu vẫn bị sao chép, chia sẻ và lưu giữ tại nơi không phục vụ mục đích giao hàng.

**Hướng cải tiến:** tắt log body mặc định, chỉ ghi route pattern/status/latency/request ID, giới hạn quyền đối tác, rà soát log cũ, kiểm tra trace, bản sao lưu và retention.

### Tình huống E: Dịch vụ giao hàng cần địa chỉ chính xác

Nhóm kỹ thuật muốn áp dụng quy tắc “không API nào trả địa chỉ”, nhưng đối tác vận chuyển cần tên và địa chỉ giao để hoàn thành tác vụ.

**Phân tích:** giảm thiểu không có nghĩa xóa bỏ dữ liệu thiết yếu. Trả thiếu thông tin làm sai nghiệp vụ và có thể gây giao hàng thất bại.

**Hướng cải tiến:** tạo endpoint giao vận có xác thực máy-máy, hợp đồng chỉ chứa địa chỉ và thông tin liên hệ cần thiết, giới hạn theo đơn được giao, kiểm soát bên nhận, thời hạn sử dụng, lưu giữ và xóa.

## 19. Quyền của chủ thể dữ liệu và lưu giữ response

Việc API trả dữ liệu tối thiểu không xóa bỏ nghĩa vụ quản lý dữ liệu đang lưu ở hệ thống nguồn, đối tác và client. Trong vòng đời dữ liệu cá nhân:

| Giai đoạn | Áp dụng vào response |
| --- | --- |
| Xác định mục đích | Từng response có người nhận và mục đích rõ ràng |
| Thu thập/ghi nhận | Không thu thập trường không cần thiết chỉ để “có thể sẽ trả về” |
| Sử dụng | Controller, DTO và policy chỉ xuất trường phù hợp |
| Chia sẻ | API đối tác và service-to-service có hợp đồng và quyền riêng |
| Lưu giữ | Cache, bản xuất, log, queue, ứng dụng di động và snapshot có TTL/quy trình quản lý |
| Truy cập/chỉnh sửa/xóa | Có quy trình phù hợp để xác minh, định vị, cung cấp hoặc cập nhật/xóa dữ liệu theo quyền hợp lệ |
| Đánh giá tác động | Xem rủi ro liên kết, dữ liệu nhạy cảm, bên nhận và quy mô truy cập |

### Khi chủ thể yêu cầu truy cập dữ liệu của mình

Endpoint tối thiểu dùng hằng ngày và **quy trình cung cấp dữ liệu theo quyền truy cập của chủ thể** phục vụ hai mục đích khác nhau. Không được dùng lý do “response phải tối thiểu” để từ chối cung cấp dữ liệu mà chủ thể có quyền nhận theo luật áp dụng. Quy trình quyền dữ liệu có thể sử dụng endpoint hoặc kênh riêng, xác minh danh tính và áp dụng các giới hạn/phạm vi hợp lệ.

### Khi chủ thể yêu cầu xóa

Xóa dữ liệu gốc có thể cần đi kèm xóa/vô hiệu hóa cache, bản xuất, dữ liệu đồng bộ và các bản sao trong phạm vi có thể xử lý theo chính sách. Với bản sao lưu hoặc dữ liệu phải giữ vì nghĩa vụ hợp lệ, cần cách kiểm soát, thời hạn, giải thích và quy trình xử lý thích hợp. Không khẳng định “đã xóa toàn bộ” chỉ vì endpoint không còn trả một trường dữ liệu.

### Khi thay đổi mục đích

Nếu response được mở rộng để hỗ trợ analytics hoặc chia sẻ đối tác mới, cần đánh giá lại mục đích, cơ sở xử lý phù hợp, thông báo minh bạch, quyền lựa chọn khi áp dụng, lưu giữ và đánh giá tác động. Sự tương thích kỹ thuật của JSON không thay thế được đánh giá quyền riêng tư.

## 20. Checklist thiết kế và review API

Trước khi phát hành endpoint hoặc thêm trường vào response:

- [ ] Có use case, người nhận và mục đích xử lý cụ thể cho endpoint.
- [ ] Đã xác định từng trường thật sự cần; trường nhạy cảm có lý do sử dụng rõ.
- [ ] Phân biệt API danh sách, chi tiết, công khai, theo chính chủ thể, hỗ trợ nội bộ và đối tác.
- [ ] Response dùng DTO/schema allowlist; không serialize entity ORM trực tiếp.
- [ ] Object-level và field-level authorization được thực thi ở backend.
- [ ] Ràng buộc owner, tenant và phạm vi từ danh tính được xác thực.
- [ ] Những trường không cần đã được loại ngay từ truy vấn hoặc service upstream khi hợp lý.
- [ ] Query `fields`, `include`, GraphQL và bộ lọc không giúp vượt quyền.
- [ ] Danh sách có phân trang/giới hạn server, chống liệt kê và truy vấn diện rộng.
- [ ] Response lỗi, metadata, header và link không lộ dữ liệu gốc/secret.
- [ ] Cache, gateway, CDN, log, APM, message queue và bản sao được kiểm soát.
- [ ] API đối tác có schema và quyền riêng theo mục đích.
- [ ] Tác động của thêm/xóa trường đã được xem xét với các consumer và quyền riêng tư.
- [ ] Có kiểm thử trường âm tính (không được xuất), truy cập chéo user/tenant và xuất dữ liệu hàng loạt.
- [ ] Có phương án lưu giữ, xóa, cập nhật và thực hiện quyền của chủ thể dữ liệu.
- [ ] Đánh giá PIA/DPIA được xem xét khi mở rộng chia sẻ, dữ liệu nhạy cảm hoặc xử lý có rủi ro cao.

### Câu hỏi tự kiểm tra

1. Vì sao ẩn trường email bằng CSS nhưng vẫn trả email trong JSON không phải biện pháp giảm response?
2. Một API trả đúng ba trường nhưng không kiểm tra owner. API đó đã bảo vệ quyền riêng tư chưa?
3. Khác biệt giữa **allowlist DTO** và serialize toàn bộ entity rồi xóa vài trường là gì?
4. Tại sao `fields=*` hoặc GraphQL chọn trường không thể thay thế field-level authorization?
5. Những đường nào ngoài JSON body có thể làm lộ dữ liệu trong response?
6. Khi nào cần trả dữ liệu cá nhân gốc cho đối tác và kiểm soát nào phải đi kèm?
7. Nếu người dùng yêu cầu truy cập dữ liệu theo quyền hợp lệ, vì sao không thể trả lời rằng “API của chúng tôi chỉ có response tối thiểu”?

## 21. Kết luận

**Thiết kế response tối thiểu** là quyết định có chủ đích về **dữ liệu nào rời khỏi hệ thống, tới người nhận nào, cho mục đích nào và với mức chi tiết bao nhiêu**. Cách triển khai bền vững là dựa trên use case, xác thực và phân quyền đối tượng/trường, DTO/schema allowlist, projection phù hợp, giới hạn lượng kết quả và kiểm soát metadata, lỗi, cache, log cùng các tuyến chia sẻ giữa microservices.

Để đáp ứng mục tiêu **Privacy by Design** của module bảo vệ dữ liệu và quyền riêng tư, các hợp đồng API cần được đánh giá cùng việc giảm thu thập, minh bạch mục đích, quản lý đối tác, lưu giữ, xóa dữ liệu và thực hiện quyền của chủ thể. **Response tối thiểu là một lớp giảm rủi ro quan trọng, nhưng chỉ an toàn khi người nhận có quyền và toàn bộ vòng đời dữ liệu tiếp tục được kiểm soát.**
