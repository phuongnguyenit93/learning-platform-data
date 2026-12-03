# Data minimization — Tối thiểu hóa dữ liệu trong thiết kế an toàn

Một ứng dụng thương mại điện tử muốn hiển thị **trạng thái giao hàng**. Màn hình chỉ cần mã đơn, trạng thái, thời gian giao dự kiến và một phần thông tin nhận hàng. Thế nhưng API `GET /orders/{id}` trả nguyên bản ghi gồm họ tên đầy đủ, email, số điện thoại, địa chỉ, lịch sử thanh toán, ghi chú nội bộ của nhân viên hỗ trợ, mã định danh bên thứ ba và một số trường chỉ dành cho quản trị. Để “dễ tích hợp”, API còn phát toàn bộ object đó lên event bus, ghi vào log khi có lỗi và đưa vào kho phân tích.

Ngay cả khi endpoint đã có authentication và TLS, thiết kế trên vẫn tạo quá nhiều nơi có thể lộ thông tin. Một lỗi authorization ở API, một quyền đọc log cấp quá rộng, một consumer event bị chiếm hoặc cấu hình kho phân tích sai có thể làm lộ nhiều dữ liệu **không hề cần cho mục tiêu xem trạng thái giao hàng**.

**Data minimization (tối thiểu hóa dữ liệu)** là cách đặt câu hỏi ngay từ kiến trúc: **dữ liệu nào thực sự cần cho mục đích cụ thể, ai cần thấy nó, ở độ chi tiết nào, trong bao lâu và ở những hệ thống nào?** Mọi trường, bản sao, nơi chia sẻ hoặc thời gian lưu giữ vượt nhu cầu đều làm tăng bề mặt tấn công và chi phí bảo vệ.

Bài này thuộc chương **Data protection** của học phần *Secure Design Principles*. Mục tiêu là vận dụng các nguyên tắc **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ hệ thống**, nhận diện ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước triển khai.

> **Bất biến trọng tâm:** mỗi chức năng chỉ được thu thập, truy xuất, xử lý, gửi đi, lưu giữ và hiển thị **tập dữ liệu tối thiểu nhưng đủ để hoàn thành mục đích đã được xác định và cho phép**. Một đường phụ như log, queue, cache, bản sao lưu hay đối tác không được tự động có quyền nhận toàn bộ dữ liệu gốc.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích sự khác nhau giữa **tối thiểu hóa dữ liệu**, bảo mật dữ liệu, giới hạn mục đích, quyền truy cập và giới hạn lưu giữ.
2. Xác định **mục đích nghiệp vụ**, dữ liệu bắt buộc và dữ liệu dư thừa ở từng bước xử lý.
3. Thiết kế **positive field projection**, API DTO, truy vấn có scope và event payload tối thiểu.
4. Giảm rò rỉ thông tin qua **log, trace, analytics, cache, queue, file export, webhook và third-party API**.
5. Chọn độ chi tiết, mức tổng hợp, kỹ thuật che/mã hóa hoặc thay thế danh tính phù hợp; hiểu giới hạn của từng kỹ thuật.
6. Thiết kế **retention, deletion, purge, backup và legal hold** theo vòng đời, không giữ dữ liệu vô hạn chỉ vì có dung lượng.
7. Kết hợp tối thiểu hóa với **authorization theo object/field/tenant**, IAM, cô lập workload và xử lý lỗi an toàn.
8. Xây dựng threat model, test âm tính, chỉ số theo dõi và ADR cho các quyết định data minimization.

## 2. Data minimization là gì?

Data minimization là nguyên tắc thiết kế trong đó dữ liệu được sử dụng phải **phù hợp, có liên quan và giới hạn ở mức cần thiết cho mục đích đã xác định**. Trong kỹ thuật phần mềm, có thể xem nó như việc tối ưu đồng thời năm chiều:

- **Phạm vi đối tượng (subjects/records):** lấy đúng khách hàng, đơn hàng, tenant hoặc tập tài liệu.
- **Phạm vi thuộc tính (fields):** chỉ lấy và trả những trường cần thiết.
- **Độ chi tiết (granularity):** chỉ cung cấp mức chính xác cần thiết; có thể dùng khoảng, nhóm hoặc thông tin đã che.
- **Phạm vi người nhận và bản sao (recipients/copies):** chỉ gửi tới hệ thống/caller thực sự cần, không nhân bản vô cớ.
- **Thời gian tồn tại (lifetime):** giữ dữ liệu đúng thời hạn cần, rồi xóa, giảm độ chi tiết hoặc chuyển trạng thái theo chính sách.

Một mô hình tư duy hữu ích:

```text
Mục đích được phép
   ↓
Bản ghi cần thiết?
   ↓
Trường cần thiết?
   ↓
Độ chính xác cần thiết?
   ↓
Ai cần nhận?
   ↓
Giữ trong bao lâu?
   ↓
Có thể chứng minh bằng contract và test?
```

Không có công thức “càng ít byte càng tốt” áp dụng tuyệt đối. Nếu bỏ dữ liệu cần thiết để nhận diện người nhận chính xác, phát hiện gian lận hoặc bảo đảm toàn vẹn giao dịch, hệ thống có thể sai hoặc không an toàn. Cần tìm **tập dữ liệu tối thiểu đủ dùng theo mục đích và ràng buộc thực tế**, không cắt bỏ tùy tiện.

### Data minimization không chỉ là “ẩn trường trên UI”

Một trường có thể không xuất hiện trên màn hình nhưng vẫn bị:

- Truy vấn từ database rồi giữ trong memory.
- Serialize vào response mà UI không hiển thị.
- Cache ở CDN hoặc browser.
- Ghi nguyên trong request/response log.
- Đưa vào hàng đợi để worker xử lý.
- Gửi qua webhook hoặc SDK analytics.
- Sao chép vào data warehouse, test dataset và backup.

Nếu muốn giảm bề mặt tấn công, cần tối thiểu hóa **ở mỗi ranh giới dữ liệu**, không chỉ tại lớp giao diện.

## 3. Phân biệt các nguyên tắc liên quan

| Nguyên tắc | Câu hỏi chính | Khác Data minimization như thế nào? |
| --- | --- | --- |
| **Data minimization** | Có cần dữ liệu này, chi tiết này, bản sao này không? | Giảm chính lượng và phạm vi dữ liệu hiện diện |
| **Purpose limitation** | Dữ liệu có dùng đúng mục đích đã xác định không? | Ràng buộc lý do sử dụng, kể cả với dữ liệu đã có |
| **Storage limitation / retention** | Có còn cần lưu sau thời điểm này không? | Tập trung vào thời gian lưu; là một chiều quan trọng của minimization |
| **Least privilege** | Principal nào được quyền đọc/ghi dữ liệu? | Giới hạn quyền của actor, không loại bỏ dữ liệu không cần thiết |
| **Deny by default** | Nếu không có ALLOW thì hệ thống làm gì? | Chặn truy cập không được cho phép, kể cả dữ liệu tối thiểu |
| **Encryption** | Dữ liệu được bảo vệ khi lưu/truyền thế nào? | Bảo vệ dữ liệu đã tồn tại; không chứng minh việc thu thập là cần thiết |
| **Pseudonymization** | Có giảm khả năng liên kết trực tiếp với cá nhân không? | Có thể vẫn là dữ liệu nhận diện được nếu còn khóa/khả năng liên kết |
| **Anonymization** | Có thể nhận diện lại cá nhân một cách hợp lý không? | Đòi hỏi đánh giá khả năng tái nhận diện, không chỉ bỏ tên |
| **Retention/deletion** | Khi hết nhu cầu phải làm gì? | Kiểm soát vòng đời, bản sao và khả năng xóa |

### Ví dụ

Một kho dữ liệu đã mã hóa AES mạnh nhưng chứa **số định danh, địa chỉ, ngày sinh, lịch sử mua hàng, vị trí chi tiết** của hàng triệu người không phục vụ mục đích nghiệp vụ hiện tại vẫn có thể vi phạm tinh thần minimization. Mã hóa không trả lời câu hỏi **tại sao phải giữ những trường đó**.

Ngược lại, API chỉ trả `orderStatus` vẫn có thể vi phạm authorization nếu cho user tenant A xem trạng thái đơn của tenant B. **Minimization và authorization bổ trợ nhau**, không thay thế nhau.

## 4. Vì sao minimization làm hệ thống an toàn hơn?

Hãy tưởng tượng attacker khai thác được một trong những bề mặt sau:

- Một lỗi BOLA/IDOR trong API.
- Một token của notification worker bị lộ.
- Một quyền xem log cấp quá rộng.
- Một webhook gửi sang endpoint sai.
- Một bản sao lưu cũ bị đánh cắp.
- Một dashboard phân tích cho phép export dữ liệu.
- Một bug cache trả response admin cho user thường.

Nếu mỗi nơi chỉ có **một phần dữ liệu cần thiết**, hậu quả có thể nhỏ hơn nhiều so với khi mọi nơi giữ nguyên bản ghi đầy đủ.

### Chuỗi nguyên nhân

```mermaid
flowchart LR
    S[Dữ liệu gốc] --> API[API]
    S --> LOG[Log]
    S --> QUEUE[Queue]
    S --> ANALYTICS[Analytics]
    S --> BACKUP[Backups]
    API --> THIRD[Đối tác]
    LOG --> L[Người có quyền xem log]
    QUEUE --> W[Worker]
    ANALYTICS --> A[Người dùng báo cáo]
```

**Mỗi bản sao bổ sung một tập quyền, cấu hình, vòng đời và đường lộ thông tin mới.** Tối thiểu hóa làm giảm số cạnh và lượng dữ liệu trên các cạnh đó.

### Tác động theo thuộc tính bảo mật

| Thuộc tính | Minimized data góp phần bảo vệ thế nào? |
| --- | --- |
| Confidentiality | Ít thông tin có thể bị đọc hoặc xuất trái phép hơn |
| Integrity | Ít field đặc quyền được expose cho mass assignment hoặc sửa nhầm |
| Availability | Ít dữ liệu xử lý, ít truy vấn/export nặng và giảm chi phí lưu trữ |
| Privacy | Ít thông tin cá nhân được lan truyền ngoài mục đích |
| Compliance | Dễ xác định mục đích, retention, truy cập và quyền xử lý hơn |
| Incident response | Thu hẹp phạm vi dữ liệu và hệ thống cần điều tra khi lộ |
| Auditability | Dễ chứng minh mỗi người nhận chỉ có dữ liệu phù hợp |

Đây là **lợi ích giảm rủi ro**, không phải bảo đảm tuyệt đối. Một dữ liệu tối thiểu nhưng rất nhạy cảm, chẳng hạn token thanh toán, vẫn cần kiểm soát mạnh.

## 5. Bài toán xuyên suốt: tra cứu trạng thái đơn hàng

Giả sử một SaaS quản lý đơn hàng cho nhiều cửa hàng:

- `tenant_A` và `tenant_B` là hai cửa hàng độc lập.
- User U thuộc tenant A có quyền xem đơn O1.
- O2 thuộc tenant B.
- Database `orders` và `customers` chứa nhiều thông tin để thực hiện đặt hàng, giao hàng, đối soát, hỗ trợ và phân tích.
- Màn hình “Theo dõi đơn” chỉ cần biết **đang xử lý, đang giao, đã giao**, ngày dự kiến, và một mã tham chiếu.

### Một entity nội bộ quá giàu dữ liệu

```ts
type OrderEntity = {
  id: string;
  tenantId: string;
  customerId: string;
  recipientName: string;
  recipientPhone: string;
  recipientEmail: string;
  shippingAddress: string;
  dateOfBirth?: string;
  paymentProviderCustomerId: string;
  paymentInstrumentReference: string;
  fraudSignals: Record<string, unknown>;
  supportPrivateNotes: string;
  internalRiskScore: number;
  shippingStatus: "PROCESSING" | "IN_TRANSIT" | "DELIVERED";
  estimatedDeliveryAt: string | null;
  updatedAt: string;
};
```

Không phải mọi trường đều “thừa” đối với toàn hệ thống. `shippingAddress` có thể cần cho đơn vị vận chuyển; `paymentInstrumentReference` có thể cần cho đối soát, `supportPrivateNotes` có thể cần với nhân viên hỗ trợ được cấp quyền. Nhưng **chúng không cùng cần trong mọi chức năng**.

### API contract cho màn hình theo dõi

```ts
type OrderTrackingResponse = {
  orderId: string;
  shippingStatus: "PROCESSING" | "IN_TRANSIT" | "DELIVERED";
  estimatedDeliveryAt: string | null;
  updatedAt: string;
};
```

Ở đây, không có tên đầy đủ, địa chỉ, số điện thoại, risk score hay payment token. Nếu UI cần hiển thị “giao tới số điện thoại kết thúc bằng 24”, hãy xác định lý do và chỉ trả **một phần đã được cho phép**; không gửi cả số điện thoại rồi che bằng CSS.

### Bất biến bảo mật cho ví dụ

1. User U chỉ đọc đơn trong tenant/resource được phân quyền.
2. Tracking API chỉ trả field cần cho tracking.
3. Notification worker chỉ nhận thông tin cần để gửi thông báo.
4. Analytics không tự có quyền xem PII từng khách hàng.
5. Log lỗi không chứa raw order/customer object.
6. Retention của địa chỉ, tracking log, analytics và backup được quản lý riêng theo mục đích.
7. Khi bất kỳ rule hoặc nguồn dữ liệu nào không xác minh được, hệ thống **không fallback trả full entity**.

## 6. Bắt đầu bằng mục đích, không bắt đầu bằng bảng dữ liệu

Một sai lầm kiến trúc: “Bảng `customers` có sẵn 40 cột, cứ lấy hết để sau này dùng.” Đây là **data collection by availability**, không phải theo nhu cầu.

Thay vào đó, lập một **purpose-to-data map**:

| Mục đích | Trường thật sự cần (minh họa) | Người nhận | Mức chi tiết | Vòng đời |
| --- | --- | --- | --- | --- |
| Theo dõi đơn | Order ID, trạng thái, ETA | Khách có quyền trên đơn | Theo đơn cụ thể | Trong thời gian cung cấp tính năng |
| Giao hàng | Tên nhận, địa chỉ, cách liên hệ phù hợp | Fulfillment/shipper có hợp đồng | Đủ để giao | Theo nhu cầu giao hàng và nghĩa vụ liên quan |
| Hoàn tiền | Payment ID, amount, currency, trạng thái | Payment service | Theo giao dịch | Theo yêu cầu giao dịch/đối soát |
| Phòng chống gian lận | Tín hiệu được đánh giá cần thiết | Risk engine có quyền | Theo mô hình được phê duyệt | Theo chính sách cụ thể |
| Hỗ trợ | Order ID, trạng thái, thông tin cần xử lý ticket | Support actor theo ticket | Masked/limited nếu đủ | Theo vòng đời ticket |
| Số liệu bán hàng | Tổng đơn, doanh thu theo khoảng | Analytics | Tổng hợp | Theo mục đích báo cáo |

Các thời hạn trong bảng cố ý không gán “30/90/365 ngày” tùy tiện; thời hạn thật phụ thuộc nghiệp vụ, quy định áp dụng, nghĩa vụ đối soát và rủi ro. **Dự án cần policy retention có chủ sở hữu và căn cứ cụ thể**.

### Bộ câu hỏi khi thêm một field

- Tính năng nào sẽ dùng trường này?
- Trường này có bắt buộc không, hay chỉ để “đề phòng”?
- Có thể suy ra/tính khi cần thay vì lưu không?
- Có thể dùng **boolean**, mức độ, tổng hợp hoặc mã tham chiếu thay giá trị thô không?
- Có thể giảm độ chính xác (ví dụ cấp thành phố thay tọa độ GPS) không?
- Ai được truy cập, theo action/resource/tenant nào?
- Có hệ thống phụ nào tự nhận trường mới không?
- Ai quyết định retention và khi nào xóa?
- Khi sai quyền hoặc lỗi xử lý, có đường rò nào qua log/cache/export không?

Câu trả lời cần được ghi ở **schema/contract/ADR**, không chỉ thảo luận miệng.

## 7. Tối thiểu hóa khi thu thập dữ liệu

Thu thập là nơi dễ nhất để giảm rủi ro lâu dài: **dữ liệu không được thu thập thì không cần mã hóa, phân quyền, sao lưu hoặc xóa ở các hệ thống sau**.

### Những cách thu thập quá mức

- Form mua hàng bắt nhập ngày sinh dù không có chức năng cần ngày sinh.
- Ứng dụng di động xin quyền vị trí chính xác liên tục chỉ để hiển thị cửa hàng gần nhất một lần.
- API yêu cầu gửi full identity document dù xác minh độ tuổi có thể sử dụng kết quả xác minh đã được phê duyệt.
- Client upload toàn bộ danh bạ dù chỉ cần một recipient do người dùng chọn.
- SDK analytics ghi tất cả input keystrokes để “debug”.
- Hệ thống tự thu thập device fingerprint chi tiết dù chưa định nghĩa use case/rủi ro.

### Hướng thiết kế

1. Liệt kê mục đích và kiểm chứng nhu cầu dữ liệu.
2. Trường **optional** thật sự phải optional trong cả UI, API và DB.
3. Đừng gửi trường không cần đến backend chỉ vì client đã có giá trị.
4. Tránh “collect now, decide later” đối với dữ liệu cá nhân/nhạy cảm.
5. Với dữ liệu rủi ro cao, cân nhắc xử lý tại client/on-device khi phù hợp và không cần gửi giá trị thô về server.
6. Giới hạn độ phân giải, số lượng, kích thước file và thời gian thu thập.
7. Khi mở rộng mục đích, đánh giá lại nhu cầu và căn cứ xử lý; không dùng dữ liệu cũ cho mọi mục đích mới theo mặc định.

### Ví dụ: xác nhận đủ tuổi

Nếu nghiệp vụ chỉ cần biết một user có **đủ điều kiện tuổi** theo ngưỡng đã định, có thể xem xét nhận một **kết quả xác minh đáng tin** thay vì lưu ngày sinh đầy đủ. Tuy nhiên, bằng chứng phải được phát hành/xác minh bởi nguồn được chấp nhận, có scope/expiry phù hợp; **boolean tự khai `isAdult=true` không đủ** cho use case cần xác minh thật.

Đây là ví dụ cho **giảm độ chi tiết**, không phải lời khuyên pháp lý hay lựa chọn mặc định phù hợp mọi thị trường.

## 8. Tối thiểu hóa ở API request và response

### 8.1. Request DTO theo hành động

Một API cập nhật số điện thoại không cần nhận toàn bộ profile:

```ts
// SAI: nhiều field không liên quan và có thể bị mass assignment.
app.patch("/profile", async (req) => {
  return profiles.update(req.user.id, req.body);
});
```

Nếu `req.body` có `role`, `tenantId` hoặc `accountStatus`, code có thể vô tình sửa state đặc quyền.

Một hợp đồng rõ hơn:

```ts
type UpdatePhoneRequest = Readonly<{
  phone: string;
}>;

async function updatePhone(
  actor: VerifiedActor,
  input: UpdatePhoneRequest
) {
  const phone = parseAndNormalizePhone(input.phone);
  await profilePolicy.require(actor, "profile.update_phone", actor.userId);
  return profiles.updatePhoneOnly(actor.userId, phone);
}
```

**Positive field allowlist** giúp cùng lúc giảm dữ liệu phải xử lý và giảm bề mặt mass assignment.

### 8.2. Response DTO theo consumer

```ts
type TrackingDto = Readonly<{
  orderId: string;
  status: "PROCESSING" | "IN_TRANSIT" | "DELIVERED";
  eta: string | null;
}>;

function toTrackingDto(
  order: Pick<OrderEntity, "id" | "shippingStatus" | "estimatedDeliveryAt">
): TrackingDto {
  return {
    orderId: order.id,
    status: order.shippingStatus,
    eta: order.estimatedDeliveryAt
  };
}
```

**Không nên**:

```ts
// SAI: mọi field mới của OrderEntity có thể tự xuất hiện trong JSON.
return res.json(orderEntity);
```

Thêm trường `fraudSignals` hoặc `supportPrivateNotes` vào model database không được làm các field này tự xuất hiện ở API.

### 8.3. Đừng truyền raw object qua nhiều hop

Một service có thể chỉ cần `orderId` và `status`, nhưng nếu BFF chuyển nguyên `OrderEntity` sang notification worker, mọi trường nhạy cảm theo đó vượt trust boundary. Dùng **contract riêng cho từng giao tiếp** thay vì serialize object nội bộ.

## 9. Chỉ đọc những cột và hàng cần thiết ở database

Tối thiểu hóa nên bắt đầu **trước khi dữ liệu rời nguồn**. Lọc ở controller sau khi đã tải toàn bộ bảng không làm giảm quyền hoặc dung lượng dữ liệu đã đi qua DB connection, memory và instrumentation.

### Anti-pattern

```sql
-- Quá rộng cho màn hình tracking và có nguy cơ rò tenant.
SELECT *
FROM orders
WHERE id = $1;
```

### Truy vấn có scope và projection

```sql
-- tenant_id phải lấy từ membership/context được xác minh.
SELECT id,
       shipping_status,
       estimated_delivery_at,
       updated_at
FROM orders
WHERE id = $1
  AND tenant_id = $2;
```

Truy vấn này góp phần giảm **số hàng và số cột**. Nhưng nó **không tự chứng minh** user được đọc đơn hàng: nếu user không phải owner, người được chia sẻ hoặc không có permission `order.track` thì vẫn phải từ chối theo policy.

### Với danh sách và phân trang

```sql
SELECT id, shipping_status, estimated_delivery_at
FROM orders
WHERE tenant_id = $1
  AND customer_id = $2
  AND created_at >= $3
ORDER BY created_at DESC, id DESC
LIMIT $4;
```

Ở đây cần:

- `$1`, `$2` lấy từ principal/scope có thẩm quyền.
- `$3` phản ánh khoảng thời gian cần cho tính năng.
- `$4` có **giới hạn tối đa do server đặt**, không để client yêu cầu vô hạn.
- Keyset pagination có thể tốt hơn offset lớn trong một số hệ thống.
- Không trả full row hay field nhạy cảm trong metadata phân trang.

### Tránh query “lấy hết rồi lọc”

```ts
// SAI: load cả danh sách trước rồi filter local.
const allOrders = await db.orders.findAll();
return allOrders
  .filter(o => o.tenantId === actor.tenantId)
  .map(toTrackingDto);
```

Ngay cả khi response cuối đã lọc, dữ liệu tenant khác vẫn bị đưa vào tiến trình và có thể hiện diện trong log, crash dump hoặc hook instrumentation. Áp filter tại data source và dùng role DB/IAM giới hạn làm phòng vệ chiều sâu.

## 10. Data minimization và object/field-level authorization

**Có dữ liệu tối thiểu** nhưng cho sai người vẫn không an toàn.

Một request tracking phải kiểm tra:

- Principal đã xác thực.
- User có quan hệ với order và tenant.
- Action `order.track` được phép trên order.
- Field projection phù hợp với role/relationship.
- Resource state cho phép tiết lộ trạng thái.
- Các điều kiện mandatory deny khác (ví dụ hạn chế pháp lý hoặc phân loại) không bị vi phạm.

### Hai ma trận độc lập

**Authorization matrix:**

| Principal | Action | Resource | Kết quả |
| --- | --- | --- | --- |
| Khách sở hữu O1 | `order.track` | O1 | PERMIT |
| Khách tenant A | `order.track` | O2 tenant B | DENY |
| Nhân viên fulfillment | `order.ship` | Đơn được phân công | Có điều kiện |
| Notification worker | `order.track` | Tập đơn tùy ý | Không mặc định |

**Data projection matrix:**

| Consumer | Trường có thể cần |
| --- | --- |
| Khách sở hữu đơn | Mã đơn, trạng thái, ETA |
| Shipper được giao | Địa chỉ và liên hệ đủ để giao |
| Support theo ticket | Thông tin cần giải quyết ticket, có che khi phù hợp |
| Analytics | Số lượng, tổng tiền, nhóm thời gian |
| Audit | Actor, action, resource ID, decision, outcome |

Phải thỏa **cả quyền truy cập và giới hạn trường**. Một user có quyền `order.track` không tự có `order.read_payment_data`.

### Positive projection theo quyền

```ts
function toAuthorizedOrderView(
  resource: OrderEntity,
  projection: ReadonlySet<"tracking" | "delivery_contact">
) {
  const result: Record<string, unknown> = {
    orderId: resource.id
  };

  if (projection.has("tracking")) {
    result.shippingStatus = resource.shippingStatus;
    result.estimatedDeliveryAt = resource.estimatedDeliveryAt;
  }

  if (projection.has("delivery_contact")) {
    // Chỉ dành cho consumer được cấp quyền liên hệ giao hàng.
    result.recipientName = resource.recipientName;
    result.recipientPhone = resource.recipientPhone;
  }

  return result;
}
```

`projection` phải xuất phát từ policy có thẩm quyền, không lấy nguyên mảng `requestedFields` của client rồi tin. Nếu policy không đánh giá được, không trả full entity làm fallback.

## 11. GraphQL và REST expansion: chọn field không phải giấy phép

GraphQL cho phép client yêu cầu field linh hoạt. Điều đó **không có nghĩa** field nào trong schema cũng được phép cho mọi principal.

```graphql
query {
  order(id: "O1") {
    id
    shippingStatus
    recipientPhone
    paymentInstrumentReference
    fraudSignals
  }
}
```

Một client được xem tracking có thể cố yêu cầu thêm phone/payment/fraud signals. Hệ thống cần:

- Field-level policy hoặc schema theo audience đủ chặt.
- Giới hạn query depth, complexity và collection size.
- Resolver không trả nguyên ORM entity.
- Dataloader/cache không trộn projection của admin và user thường.
- Explicit default deny cho field mới, nhất là field nhạy cảm.
- Giới hạn introspection/schema exposure theo threat model, nhưng **không coi ẩn schema là thay authorization**.

Với REST, các tham số như `?include=customer,payment,internalNotes` cũng phải qua allowlist và field authorization; không biến `include=*` thành quyền xuất toàn bộ dữ liệu.

## 12. Giảm dữ liệu ở service-to-service communication

Một hệ thống nhiều service có thể truyền object `Customer` qua API gateway → order service → email service → analytics service. Mỗi lần chuyển tiếp làm tăng nơi phải bảo vệ dữ liệu.

### Anti-pattern: sự kiện chứa full entity

```json
{
  "eventType": "OrderStatusChanged",
  "order": {
    "id": "O1",
    "tenantId": "tenant_A",
    "customerName": "Example Customer",
    "email": "customer@example.test",
    "phone": "000000000",
    "shippingAddress": "Example Address",
    "paymentReference": "sensitive-ref",
    "fraudSignals": {"internalScore": 42},
    "shippingStatus": "IN_TRANSIT"
  }
}
```

Một consumer chỉ làm dashboard thống kê có thể không cần email, địa chỉ hoặc fraud signals. Vì event bus có nhiều subscriber, payload quá rộng biến quyền **subscribe** thành khả năng nhận dữ liệu ngoài nhu cầu.

### Hợp đồng event tối thiểu

```json
{
  "eventId": "evt_901",
  "eventType": "OrderStatusChanged",
  "tenantId": "tenant_A",
  "orderId": "O1",
  "newStatus": "IN_TRANSIT",
  "occurredAt": "2026-12-03T04:30:00Z",
  "schemaVersion": 1
}
```

Ngay cả `tenantId` hoặc `orderId` cũng có thể là thông tin nhạy cảm trong một số môi trường; phải giới hạn subscriber, retention và log tương ứng.

### “Chỉ gửi ID rồi consumer tự fetch” cũng chưa đủ

Nếu event chỉ chứa `orderId` nhưng mọi consumer có token `orders.read_all`, kiến trúc vẫn cho phép đọc quá mức. Cần:

- Consumer identity và operation scope phù hợp.
- Endpoint theo mục đích, ví dụ `getTrackingForNotification`.
- Policy theo resource/tenant.
- Rate/size limit và audit.
- Không coi event ID là permission.

**Ít dữ liệu trong event + quyền đọc dữ liệu gốc tối thiểu** mới giảm rủi ro một cách có hệ thống.

## 13. Queue và worker: giảm quyền lẫn dữ liệu

Worker thường chạy bất đồng bộ, dùng credential riêng và có thể được nhiều producer gửi job. Một queue xử lý `SendDeliveryNotification` không cần mang toàn bộ hồ sơ khách hàng hoặc token thanh toán.

### Job payload an toàn hơn

```json
{
  "jobId": "job_481",
  "kind": "SEND_DELIVERY_NOTICE",
  "tenantId": "tenant_A",
  "orderId": "O1",
  "templateId": "delivery-status-v2"
}
```

Worker:

1. Xác thực nguồn job và kiểm tra job store đáng tin.
2. Xác minh tenant, job type, trạng thái, expiry và scope.
3. Đọc **những trường cần thiết** để tạo thông báo.
4. Không ghi địa chỉ/full profile vào log.
5. Gửi tới recipient đã được xác minh theo workflow.
6. Ghi outcome/idempotency, không nhân thông báo trái hợp đồng.

### Tối thiểu hóa không được biến thành mất khả năng chống lặp

Một job có thể cần `eventId`, `jobId`, `attemptId` hoặc idempotency key để chống replay. Những trường này **có mục đích bảo mật rõ ràng**; không nên bỏ chúng chỉ để payload ngắn hơn.

### Dead-letter queue (DLQ) và retry

DLQ có thể lưu message nhiều ngày, nhân bản dữ liệu nhạy cảm ngoài retention chính. Nên:

- Giữ payload tối thiểu ngay từ nguồn.
- Có TTL, quyền xem/replay và quy trình xóa.
- Không để lỗi `console.log(message)` phơi toàn bộ PII.
- Không dùng quyền admin để fetch full customer khi message thiếu trường.
- Audit replay và kiểm tra scope tại execution.

## 14. Data minimization trong log, audit và tracing

Log là một **bản sao dữ liệu** rất dễ bị quên: nhiều developer, SRE, hệ thống cảnh báo và dịch vụ phân tích có thể truy cập; retention khác database; dữ liệu có thể được forward ra bên thứ ba.

### Anti-pattern

```ts
// CỐ TÌNH KHÔNG AN TOÀN.
logger.error("Order request failed", {
  requestBody: req.body,
  responseBody: providerResponse,
  authorization: req.headers.authorization,
  user: fullCustomerEntity
});
```

Đoạn code có thể ghi bearer token, địa chỉ, phone, payment reference, hồ sơ khách hàng và nội dung nhận từ đối tác.

### Structured logging theo allowlist

```ts
logger.warn("order_tracking_denied", {
  requestId: requestContext.requestId,
  actorRef: requestContext.actor.id,
  tenantRef: requestContext.actor.tenantId,
  action: "order.track",
  resourceRef: orderId,
  reasonCode: "NOT_AUTHORIZED",
  policyVersion: policy.version,
  outcome: "DENIED"
});
```

Chỉ ghi những field phục vụ điều tra. `actorRef` và `resourceRef` vẫn có thể là dữ liệu liên quan tới cá nhân hoặc tổ chức, nên quyền xem/retention vẫn phải được quản lý.

### Logging policy nên có

- **Allowlist field** thay vì serialize arbitrary error/request objects.
- Không ghi raw `Authorization`, cookie, session secret, API key hoặc signed URL.
- Tách error code khỏi dữ liệu chi tiết nhạy cảm.
- Mask/redact trước khi dữ liệu tới sink; test việc redaction không bỏ sót nested object.
- Có sample/rate limit khi lỗi lặp, tránh ghi hàng triệu bản dữ liệu.
- Phân quyền xem log theo nhiệm vụ và môi trường.
- Retention riêng cho debug logs, audit trails và security events theo yêu cầu.
- Xác định cách xử lý crash dump/heap dump, vì chúng có thể chứa dữ liệu thô ngoài logging thông thường.

### Audit có thể cần giữ gì?

Đối với hành động nhạy cảm, audit có thể cần **actor, action, resource, decision, timestamp, outcome và correlation ID**, không cần toàn bộ tài liệu hoặc thông tin thanh toán. Nếu chính sách/luật yêu cầu lưu bằng chứng chi tiết hơn, hãy có **mục đích và phạm vi riêng**, bảo vệ tốt hơn thay vì bật log toàn bộ trên mọi endpoint.

## 15. Tracing và observability cũng phải có data contract

Distributed tracing dễ tự động gắn:

- HTTP header chứa token.
- SQL query kèm bind parameters.
- Payload JSON thô.
- Email, phone hoặc account ID trong span attributes.
- Signed URLs.
- Exception object chứa toàn bộ request.

### Thiết kế span tối thiểu

```text
traceId
spanId
service.name
operation.name
resource_type
outcome
error_code
duration_ms
sampling_decision
```

Có thể cần một resource reference có kiểm soát để điều tra, nhưng không phải lúc nào cũng cần user email hoặc full path chứa secret. Một **trace ID** là công cụ liên kết request, không thay authorization trên dữ liệu hiển thị qua trace backend.

### Failure-path quan trọng hơn happy path

Một API có thể chỉ lộ dữ liệu khi lỗi:

```ts
// SAI: in toàn bộ object nếu validate thất bại.
throw new Error("Invalid customer: " + JSON.stringify(customer));
```

Dữ liệu nhạy cảm có thể được lưu vĩnh viễn trong exception tracker. Test cần bao phủ **validation error, provider timeout, DB conflict và policy deny**, không chỉ request thành công.

## 16. Cache và CDN: đừng mở rộng phạm vi dữ liệu nhân bản

Một response admin có đủ địa chỉ/phone được cache dưới key chỉ dựa vào `orderId`. Sau đó user thường yêu cầu cùng order và nhận response admin.

### Các lớp phòng vệ

1. **Đừng cache field nhạy cảm nếu không cần.**
2. Xác minh authorization trước khi trả dữ liệu từ cache khi contract yêu cầu.
3. Cache key phản ánh tenant, resource, projection/role hoặc thuộc tính ảnh hưởng response.
4. Có TTL/invalidation khi permission, owner, classification hoặc data version đổi.
5. Đặt `Cache-Control` phù hợp cho response riêng tư; tránh nhầm `public` trên CDN.
6. Không dùng cùng cache key cho response có projection khác nhau.
7. Hạn chế quyền đọc cache và cách export/debug cache keys.
8. Khi cache metadata thiếu/mismatch, không fallback trả full object.

### Anti-pattern: projection không nằm trong key

```ts
// SAI: response của admin và user dùng chung key.
const key = "order:" + orderId;
return await cache.getOrSet(key, () => readOrderForActor(actor, orderId));
```

Ngay cả khi `readOrderForActor` đã lọc field đúng, **response đã cache** có thể được sinh bởi principal khác. Để giảm thiểu, có thể cache dữ liệu nền có scope và áp field projection khi đọc, hoặc cache response theo audience/tenant/scope. Cần chọn theo chính sách và consistency của hệ thống.

## 17. Analytics và BI: từ raw records sang dữ liệu vừa đủ

Nhiều nhu cầu báo cáo không cần truy cập dữ liệu nhận diện cá nhân ở cấp từng hàng.

Ví dụ Product muốn biết tỷ lệ giao hàng đúng hạn mỗi tuần. Một event có thể chỉ cần:

```json
{
  "week": "2026-W49",
  "regionCode": "R2",
  "deliveryOutcome": "ON_TIME",
  "count": 1
}
```

Thậm chí event trên vẫn có thể bị liên kết lại nếu chứa dimension quá chi tiết hoặc nhóm quá nhỏ. Đối với thống kê nhiều người dùng, cân nhắc **aggregate ở nguồn hoặc theo nhóm đủ lớn**, giới hạn truy vấn chia nhỏ và đánh giá nguy cơ tái nhận diện.

### Các cấp dữ liệu

| Cấp | Ví dụ | Rủi ro |
| --- | --- | --- |
| Raw identity | Email, địa chỉ, ID gắn user | Dễ liên kết tới cá nhân |
| Pseudonymized | ID ổn định đã thay bằng token/HMAC | Vẫn có thể liên kết các sự kiện và tái nhận diện |
| Generalized | Nhóm tuổi, khu vực rộng, khoảng giá | Có thể nhận diện khi kết hợp với field khác |
| Aggregated | Số lượng đơn theo tuần/tỉnh | Nhóm nhỏ có thể rò thông tin |
| Truly anonymized | Dữ liệu đã được đánh giá không thể nhận diện hợp lý trong bối cảnh | Khó bảo đảm; cần đánh giá phương pháp và khả năng liên kết |

**Đừng gọi dữ liệu “anonymous” chỉ vì xóa cột `name`.** Timestamp, vị trí, lịch sử hiếm và các ID khác có thể giúp liên kết lại danh tính.

### Data warehouse và quyền khác production

- Không tự sao chép nguyên bảng production sang BI vì tiện.
- Thiết kế export/ETL **theo dataset và mục đích**.
- Che/loại field nhạy cảm trước khi nhập nếu có thể.
- Giới hạn quyền analyst, dashboard viewer và service account.
- Quản lý query-result cache, notebook outputs và file export.
- Có retention và quy trình xóa/refresh khi nguồn bị sửa hoặc người dùng có yêu cầu phù hợp.
- Kiểm soát việc kết hợp nhiều dataset tạo ra thông tin mới nhạy cảm.

## 18. Pseudonymization, tokenization và masking

Các kỹ thuật này có thể làm giảm mức lộ thông tin, nhưng **không tự chứng minh minimization đã hoàn thành**.

### Masking

Ví dụ hiển thị `•••• 1234` thay cho số điện thoại đầy đủ.

- Thích hợp khi UI chỉ cần nhận biết người liên hệ.
- Nếu masking làm ở client sau khi API trả full value, dữ liệu thô vẫn đã vượt ranh giới mạng/UI.
- Masking phải làm ở nơi có thẩm quyền trước khi gửi cho consumer ít quyền.
- Phần thông tin còn lại vẫn có thể nhận diện nếu kết hợp dữ liệu khác.

### Tokenization

Thay giá trị nhạy cảm bằng token, giữ mapping ở **token vault** hoặc service chuyên biệt. Điều cần bảo vệ là **ai có quyền detokenize**, mapping có scope, logging và retention như thế nào. Token ổn định cũng cho phép liên kết nhiều sự kiện.

### Pseudonymization bằng HMAC

Ví dụ cần nhận biết “cùng một user” trong log mà không lưu email trực tiếp:

```ts
// Minh họa khái niệm. secret được quản lý ngoài code qua KMS/vault.
import { createHmac } from "node:crypto";

function pseudonymousRef(
  internalUserId: string,
  key: Buffer
): string {
  return createHmac("sha256", key)
    .update(internalUserId, "utf8")
    .digest("hex");
}
```

HMAC có thể hạn chế một số kiểu dò đoán tốt hơn hash thường nếu key bí mật được bảo vệ. Nhưng:

- Giá trị vẫn **liên kết được** nếu dùng cùng key cho nhiều dataset.
- Người giữ key và bảng nguồn vẫn có thể liên kết/nhận diện.
- Key rotation tác động đến khả năng đối chiếu dữ liệu cũ.
- Input có miền nhỏ có thể bị suy luận bằng dữ liệu phụ hoặc người có key.
- Bản thân HMAC không thay việc giảm số field, giới hạn mục đích và retention.
- Không sử dụng pseudonymized IDs như bằng chứng authorization.

### Hash không đồng nghĩa ẩn danh

`SHA-256(email)` không tự làm email vô danh: email thường nằm trong không gian có thể dò, và hash ổn định cho phép liên kết. Cần đánh giá khả năng tái nhận diện trong bối cảnh thực tế, kể cả dữ liệu phụ trợ.

## 19. Encryption, data minimization và key management

Mã hóa bảo vệ dữ liệu khi lưu hoặc truyền nhưng không làm cho dữ liệu **cần thiết** hơn. Hệ thống lưu 100 trường mã hóa vẫn phải quản lý 100 trường về purpose, quyền đọc, backup và deletion.

### Defense in depth

- Mã hóa giao tiếp phù hợp (ví dụ TLS) trên đường truyền.
- Mã hóa dữ liệu lưu trữ theo nhu cầu và threat model.
- Key manager/KMS tách quyền với người dùng dữ liệu khi hợp lý.
- Credential theo workload/tenant/action, không cấp decrypt mọi nơi.
- Không đưa plaintext vào log, queue hoặc cache sau decrypt.
- Chỉ thực hiện decrypt ở điểm thực sự cần nội dung.
- Không dùng “encrypt everything, send everywhere” như phương án thay data minimization.

### Field-level decryption như một secure operation

```text
request:
  actor = verified support agent
  action = reveal_delivery_contact
  resource = order O1
  context = active support ticket

policy:
  support actor được phép trên ticket và order?
  trạng thái ticket hợp lệ?
  field nào cần để giải quyết ticket?

effect:
  decrypt/return đúng contact field có quyền
  audit actor/action/resource/field purpose
```

**Không được** cho mọi service có thể gọi `decryptAnyCustomerRecord` nếu chỉ notification worker cần một địa chỉ email nhận tin.

## 20. Third-party sharing: bên ngoài cần ít dữ liệu hơn nội bộ

Gửi dữ liệu cho đối tác có thể tạo bản sao ngoài quyền kiểm soát trực tiếp của hệ thống. Cần xác định:

- Mục đích giao tiếp cụ thể.
- Những field đối tác thực sự cần.
- Địa chỉ đích và danh tính đối tác.
- Cơ chế bảo vệ đường truyền/chứng thực.
- Hợp đồng về lưu giữ, onward sharing, deletion, xử lý sự cố.
- Khả năng kiểm chứng dữ liệu đã gửi.
- Phạm vi quốc gia/khu vực và nghĩa vụ áp dụng nếu có.
- Cơ chế xử lý lỗi/retry không gửi dữ liệu sang đích ngoài policy.

### Minh họa payment provider

Để tạo payment intent, provider thường cần những trường như **amount, currency, merchant reference và thông tin giao dịch theo hợp đồng**. Đừng gửi toàn bộ địa chỉ giao hàng, support notes hoặc risk signals nếu không có mục đích/contract rõ ràng.

```ts
type ProviderPaymentInput = {
  merchantReference: string;
  amountMinor: number;
  currency: "VND" | "USD";
  idempotencyKey: string;
};

async function createPaymentIntent(
  operation: VerifiedPaymentOperation
) {
  const payload: ProviderPaymentInput = {
    merchantReference: operation.id,
    amountMinor: operation.amountMinor,
    currency: operation.currency,
    idempotencyKey: operation.id
  };

  return paymentProvider.createIntent(payload);
}
```

`VerifiedPaymentOperation` ở đây tượng trưng cho bản ghi đã xác minh quyền/scope và nguồn amount/currency. Không được tự gán kiểu từ JSON client rồi tin. Provider cụ thể có thể yêu cầu trường khác; phải đối chiếu contract thật và thêm **tối thiểu cần thiết**, không suy từ ví dụ thành API cố định.

### Tránh gửi dữ liệu qua URL

Thông tin nhận dạng, secret hoặc token trong query string có thể bị ghi vào proxy log, browser history, analytics, referrer và cache. Dùng body/header có kiểm soát theo giao thức khi phù hợp; **dù dùng body vẫn phải minimization và TLS**.

## 21. Webhook: tối thiểu hóa payload cả chiều nhận và chiều gửi

Một webhook outbound như `OrderStatusChanged` chỉ cần báo:

- Event ID và loại event.
- Merchant/tenant reference theo hợp đồng.
- Order reference đã được phép.
- Trạng thái mới và thời gian.
- Có thể thêm signature/timestamp để bên nhận xác minh.

Không tự gửi mọi trường của `OrderEntity`.

### Hợp đồng webhook outbound

```json
{
  "eventId": "evt_901",
  "type": "order.status_changed",
  "orderRef": "external_order_401",
  "status": "IN_TRANSIT",
  "occurredAt": "2026-12-03T04:30:00Z"
}
```

Bên nhận có thể cần fetch thêm thông tin qua API **riêng được phân quyền**, thay vì webhook gói mọi thứ. Tuy nhiên, không mở API fetch toàn bộ dữ liệu chỉ vì webhook payload đã thu gọn.

### Inbound webhook

- Chỉ chấp nhận những field đã được định nghĩa, validate schema/size.
- Xác minh signature hoặc identity theo contract.
- Map external reference vào local resource/tenant có thẩm quyền.
- Không lưu nguyên payload nhạy cảm trong log lâu dài chỉ để debug.
- Xác định dữ liệu bằng chứng tối thiểu cần giữ để chống replay/audit.
- Không “mass-assign” mọi field từ provider vào database nội bộ.

**Webhook ký đúng** chứng minh một số thuộc tính nguồn/toàn vẹn, không phải giấy phép lưu mọi thông tin đối tác gửi.

## 22. Data minimization khi xây AI/ML hoặc tìm kiếm

Một chức năng AI tóm tắt ticket có thể hữu ích nhưng dễ gửi cả customer profile, lịch sử thanh toán hoặc nội dung trao đổi của người khác vào prompt/dataset.

### Cách đặt ranh giới

1. Xác định **đầu ra cần tạo**: tóm tắt ticket T, không phải tóm tắt toàn bộ tài khoản.
2. Chỉ truy xuất các đoạn thuộc ticket được cấp quyền.
3. Loại hoặc che trường không cần cho nhiệm vụ, như token, private keys, thông tin thanh toán chi tiết.
4. Giới hạn số đoạn, độ dài, thời gian và nguồn tài liệu.
5. Phân quyền cho từng đoạn trước khi đưa vào retrieval context.
6. Không gửi tài liệu tenant khác hoặc trường RESTRICTED qua external model/connector nếu không được cho phép.
7. Xem xét retention và logging của provider/model platform theo hợp đồng thực tế.
8. Không lưu prompt/completion đầy đủ trong log theo mặc định.
9. Với embeddings/vector index, xem metadata, namespace, quyền truy vấn và khả năng suy luận từ kết quả.
10. Dùng test cross-tenant retrieval và prompt-injection để chứng minh dữ liệu không vượt trust boundary.

### Minimize retrieval context

```text
Question:
  "Tóm tắt tiến độ ticket T1"

Authorized data:
  Ticket T1, các comment được phép, trạng thái hiện tại

Not automatically authorized:
  Các ticket khác, toàn bộ email của khách,
  payment tokens, admin notes ngoài quyền,
  dữ liệu tenant khác
```

**RAG không miễn authorization.** Việc dữ liệu đã được đưa vào vector index không tự làm nó public.

### Training datasets và test fixtures

Nếu cần dữ liệu để kiểm thử hoặc huấn luyện, ưu tiên **synthetic/representative data** khi có thể, hoặc dataset đã được giảm thông tin nhạy cảm theo mục đích. Không lấy bản dump production đầy đủ vào laptop, môi trường test hoặc CI rồi chỉ đổi tên file.

## 23. File upload, export và object storage

Một API cho tải CSV có thể đưa ra quá nhiều cột chỉ vì query `SELECT *`. Một file export còn có thể bị giữ lại trong bucket không có retention.

### Export theo allowlist

```ts
const EXPORT_COLUMNS = {
  tracking: ["orderId", "shippingStatus", "estimatedDeliveryAt"],
  finance_summary: ["orderId", "currency", "amountMinor", "paidAt"]
} as const;

async function requestExport(
  actor: VerifiedActor,
  kind: keyof typeof EXPORT_COLUMNS,
  orderIds: string[]
) {
  const scope = await exportPolicy.authorize({
    actor,
    action: "order.export",
    kind,
    orderIds
  });
  if (!scope) throw new AccessDenied();

  return exportJobs.create({
    actorId: actor.id,
    tenantId: scope.tenantId,
    orderIds: scope.allowedOrderIds,
    columns: EXPORT_COLUMNS[kind],
    expiresAt: scope.expiresAt
  });
}
```

Trong sản phẩm thật, `finance_summary` cần permission khác `tracking`; không để caller chọn loại export bất kỳ chỉ vì enum tồn tại. Worker phải xác minh job tại thời điểm thực thi theo mô hình quyền đã chọn, và DB query phải giới hạn row/field.

### CSV cũng có rủi ro khác

- **CSV formula injection** khi trường user-controlled bắt đầu bằng công thức mà spreadsheet có thể thực thi. Cần escape/sanitize theo định dạng và threat model.
- Metadata trong tên file hoặc path có thể chứa email/tenant.
- File export có thể được tải qua signed URL cần scope/TTL.
- Object storage và CDN có thể lưu bản sao sau khi job kết thúc.
- Một lỗi trả `403` **sau khi đã tạo file public** vẫn là sự cố.

### Upload chỉ giữ dữ liệu cần thiết

Đừng tự lưu toàn bộ metadata EXIF của ảnh (như tọa độ) nếu chức năng chỉ cần ảnh minh họa, trừ khi có mục đích rõ. Khi xử lý file, có thể loại metadata không cần, giới hạn MIME/size, kiểm tra malware theo nhu cầu và bảo vệ file tạm. **Không được giả định strip metadata là đủ để bảo vệ thông tin trong nội dung ảnh**.

## 24. Vòng đời dữ liệu: từ tạo đến xóa

Tối thiểu hóa cần thiết kế trên **toàn vòng đời**, không dừng ở response.

```mermaid
flowchart LR
    COL[Collect đúng mục đích] --> VAL[Validate và classify]
    VAL --> STO[Store scoped + encrypted]
    STO --> USE[Use tối thiểu theo action]
    USE --> SH[Share tối thiểu theo receiver]
    SH --> RET[Retention review]
    RET -->|Còn căn cứ| STO
    RET -->|Hết mục đích và không có hold| DEL[Delete / de-identify]
    DEL --> VER[Verify + audit lifecycle]
```

Mỗi bước có quyền khác nhau:

| Giai đoạn | Kiểm soát tối thiểu hóa |
| --- | --- |
| Collect | Chỉ field cần, optional thực sự optional |
| Validate | Không tự thêm field nhạy cảm không phục vụ mục đích |
| Store | Hạn chế bản sao, phân loại, mã hóa và IAM |
| Process | Đọc đúng row/field, phân quyền theo action |
| Share | Contract theo consumer, không chuyển full entity |
| Observe | Log/trace/audit theo allowlist |
| Analyze | Tổng hợp hoặc thay danh tính khi phù hợp |
| Retain | TTL/lifecycle theo purpose/legal need |
| Delete | Xóa/anonymize phù hợp và xử lý các bản sao |
| Verify | Chứng minh không còn dữ liệu ngoài chính sách |

**Một record có thể có nhiều trường với thời hạn lưu khác nhau**. Không nhất thiết xóa toàn bộ order khi hết nhu cầu lưu shipping address nếu thông tin giao dịch tổng hợp vẫn cần được giữ theo nghĩa vụ hợp lệ.

## 25. Retention policy: đừng lưu vô hạn theo mặc định

Một quyết định giữ dữ liệu cần có:

- Mục đích và owner.
- Loại dữ liệu và mức nhạy cảm.
- Sự kiện bắt đầu tính thời hạn, ví dụ order hoàn tất hoặc ticket đóng.
- Khoảng thời gian cần lưu và căn cứ.
- Bản sao nào chịu cùng chính sách.
- Trường hợp retention được kéo dài có thẩm quyền.
- Cách xóa/ẩn danh và kiểm tra.
- Audit thay đổi retention.
- Xử lý khi data subject hoặc khách hàng yêu cầu theo nghĩa vụ áp dụng.

### Retention matrix minh họa cấu trúc

| Dataset | Trigger | Hành động cuối vòng đời | Owner |
| --- | --- | --- | --- |
| Shipping contact | Giao hàng/đối soát hoàn tất và hết nghĩa vụ | Xóa field thô hoặc giảm độ chi tiết | Fulfillment + Privacy |
| Support transcript | Ticket đóng và hết nhu cầu/giữ bắt buộc | Purge/anonymize theo policy | Support |
| Debug application logs | Thời điểm ghi log | TTL ngắn phù hợp | SRE |
| Security audit events | Thời điểm sự kiện | Retain theo mục đích kiểm toán/bảo mật | Security |
| Analytics aggregates | Phiên báo cáo hoàn tất | Xóa phần nhận diện/linkage không còn cần | Analytics |
| File export | Job hoàn thành hoặc TTL | Xóa object, revoke quyền mới và cleanup | Reporting |
| Backup snapshots | Chu kỳ snapshot | Expire theo backup retention policy | Infrastructure |

**Không có con số thời hạn “đúng cho mọi loại dữ liệu”.** Nhiệm vụ của architecture team là yêu cầu owner và privacy/legal/compliance xác định thời hạn phù hợp trước khi triển khai retention job, không tự đặt 30 ngày như một cam kết pháp lý phổ quát.

## 26. Ví dụ SQL: purge theo điều kiện và legal hold

Giả sử bảng `support_cases` chứa transcript và metadata, có `retention_until` cùng cờ `legal_hold` được quản lý bởi một workflow có thẩm quyền.

```sql
-- PostgreSQL: chỉ xóa transcript khi qua hạn, ticket đã đóng,
-- không còn hold và trạng thái cho phép purge.
UPDATE support_cases
SET transcript = NULL,
    transcript_purged_at = NOW()
WHERE status = 'CLOSED'
  AND retention_until < NOW()
  AND legal_hold = FALSE
  AND transcript IS NOT NULL
RETURNING id, tenant_id;
```

Đây là ví dụ **field-level purge**, không phải thiết kế retention hoàn chỉnh. Cần:

- Xác định `retention_until` đúng từ chính sách có thẩm quyền.
- Bảo vệ ai có quyền đặt hoặc gỡ `legal_hold`.
- Kiểm soát transaction, batch size và ảnh hưởng tải.
- Đánh giá index, materialized view, search index, cache và bản sao.
- Không log transcript trong `RETURNING` hoặc job logs.
- Audit số lượng và kết quả mà không sao chép lại dữ liệu nhạy cảm.
- Xem xét replication, WAL và backup theo vòng đời lưu giữ.

### Batching để tránh gây cạn tài nguyên

```sql
WITH candidates AS (
  SELECT id
  FROM support_cases
  WHERE status = 'CLOSED'
    AND retention_until < NOW()
    AND legal_hold = FALSE
    AND transcript IS NOT NULL
  ORDER BY id
  LIMIT 500
  FOR UPDATE SKIP LOCKED
)
UPDATE support_cases AS sc
SET transcript = NULL,
    transcript_purged_at = NOW()
FROM candidates
WHERE sc.id = candidates.id
RETURNING sc.id;
```

`500` chỉ là giá trị minh họa cho batching; phải đo workload, isolation và khả năng chạy trùng. Cần policy kiểm soát việc record có đổi trạng thái/hold giữa lúc chọn và update theo transaction và quyền phù hợp. Để phòng vệ tốt hơn, có thể lặp lại điều kiện bắt buộc trong `UPDATE`.

**Không bao giờ “purge nhanh” bằng lệnh xóa toàn bộ khi query có điều kiện không chạy được.** Fail securely nghĩa là không được mở rộng phạm vi xóa do lỗi dữ liệu/policy.

## 27. Xóa không đơn giản là DELETE một hàng

Một giá trị có thể tồn tại ở:

- Database chính, replica hoặc materialized view.
- Cache, CDN, browser storage.
- Queue, outbox, inbox, DLQ.
- Search index, vector index, data warehouse.
- Export CSV, object storage và file tạm.
- Audit/security logs.
- Backup/snapshot và disaster recovery archive.
- Third-party service đã nhận dữ liệu.

### Bản đồ bản sao để xóa có kế hoạch

```mermaid
flowchart TD
    DB[(Primary DB)] --> CACHE[(Cache/CDN)]
    DB --> SRCH[(Search Index)]
    DB --> WH[(Warehouse)]
    DB --> Q[Queue/Outbox]
    DB --> BK[(Backup)]
    Q --> P[Third-party Processor]
    DB --> EXP[(Export files)]
    DEL[Deletion workflow] --> DB
    DEL --> CACHE
    DEL --> SRCH
    DEL --> WH
    DEL --> EXP
    DEL --> P
    DEL -. Retention/restore controls .-> BK
```

Không phải mọi nơi có thể xóa đồng bộ trong một transaction. Cần **deletion workflow có trạng thái, retry, audit và kiểm chứng**, đồng thời xử lý ngoại lệ retention hợp lệ.

### Backup và khả năng xóa

- Backup bất biến hoặc snapshot có thể không hỗ trợ xóa một record đơn lẻ.
- Cần cơ chế hết hạn backup, quản lý khóa, bảo vệ truy cập và quy trình phục hồi không làm dữ liệu đã xóa xuất hiện trở lại ngoài policy.
- Nếu sử dụng key riêng để hỗ trợ cryptographic erasure, phải xác minh dữ liệu thực sự không còn giải mã được ở các bản sao và quản lý khóa/bản sao khóa; không coi việc xóa một key là bảo đảm tuyệt đối cho mọi storage.
- Legal hold hoặc nghĩa vụ lưu giữ có thể ảnh hưởng quy trình xóa; cần documented exception.
- Không nói “đã xóa hoàn toàn” nếu còn những bản sao theo policy chưa được xử lý.

Minimization tốt bao gồm **khả năng giải thích dữ liệu đang tồn tại ở đâu và vì sao**, kể cả trong backup.

## 28. Tối thiểu hóa dữ liệu nhạy cảm trong error handling

Một API có thể giảm response thành ba field nhưng lại làm lộ full entity trong exception:

```ts
// CỐ TÌNH SAI.
throw new Error("Invalid order: " + JSON.stringify(order));
```

Lỗi validation, DB timeout và provider error thường xuất hiện khi production gặp sự cố, đúng lúc logging tạm được tăng mức chi tiết. Đây là lúc minimization cần bền vững nhất.

### Error contract

```ts
class DomainError extends Error {
  constructor(
    public readonly code: string,
    public readonly correlationId: string
  ) {
    super(code);
  }
}

throw new DomainError("ORDER_STATUS_INVALID", requestId);
```

Client nhận **error code và correlation ID**, không nhận internal SQL/secret/full customer. Log nội bộ chỉ ghi thông tin được phép; trường hợp cần bằng chứng nhạy cảm hơn nên có đường điều tra được phân quyền và thời hạn riêng.

### Khi thông tin bị thiếu

Nếu thiếu một trường cần để xác minh danh tính hoặc thực hiện hành động, không nên “lấy tất cả thông tin khách hàng từ mọi nguồn cho chắc”. Thay vào đó:

1. Từ chối hoặc yêu cầu input phù hợp.
2. Chỉ fetch field thiếu từ nguồn có thẩm quyền.
3. Kiểm tra quyền và giới hạn purpose.
4. Không ghi lại toàn bộ dữ liệu vừa fetch vào log.

**Fail securely** không có nghĩa thu thập thêm vô hạn để tránh từ chối.

## 29. Tránh rò rỉ qua metrics và labels

Metrics thường dùng chung hạ tầng và được giữ lâu; nhãn cardinality cao làm tăng tải và có thể lộ dữ liệu.

### Anti-pattern

```text
http_request_total{
  user_email="customer@example.test",
  shipping_address="...",
  payment_reference="..."
} 1
```

Các giá trị này vừa quá nhạy cảm vừa gây cardinality lớn.

### Metric tối thiểu hơn

```text
http_request_total{
  service="order-api",
  operation="get_tracking",
  result="denied",
  tenant_tier="standard"
} 1
```

Chỉ đưa dimension thật sự cần cho vận hành và đã được review. Một `tenant_tier` cũng có thể cần kiểm soát nếu các nhóm quá nhỏ hoặc dữ liệu có độ nhạy đặc biệt. Khi cần điều tra từng request, dùng **trace ID/audit có quyền hạn chế** thay vì đưa PII vào mọi metric label.

## 30. Kiểm soát các bản sao do development và CI/CD tạo ra

Những môi trường không phải production có thể chứa bản sao dữ liệu nhạy cảm:

- Database snapshot tải về máy cá nhân.
- Test fixtures tạo từ bản ghi khách hàng thật.
- Artifact CI lưu request/response làm bằng chứng test.
- File CSV được gửi qua chat nội bộ để debug.
- Notebook analyst có raw table.
- Monitoring attachment chứa screenshot/log có PII.

### Thiết kế an toàn

- Dùng synthetic data trong test khi có thể.
- Nếu cần dữ liệu thực, phải có mục đích, quyền, kỹ thuật giảm nhạy cảm, retention và đường truyền phù hợp.
- Chỉ copy field/row cần tái hiện lỗi, không dump toàn bộ database.
- Tách credential và storage production/test.
- Xóa artifact sau vòng đời đã xác định.
- Không coi “nội bộ công ty” là public permission.
- Không đặt dữ liệu nhạy cảm vào commit/git history, issue tracker hoặc CI logs.

Một khi dữ liệu đã vào git history hoặc artifact được nhân bản, việc “xóa file hiện tại” có thể không xóa những bản sao trước đó. Tối thiểu hóa **ngay trước khi tạo bản sao** tiết kiệm nhiều công sức khắc phục.

## 31. Thiết kế data contract có mục đích rõ

Không nên expose một `CustomerService.getCustomerFull(id)` đa năng cho mọi caller. Thay bằng operation được thiết kế theo mục đích:

```ts
interface CustomerDataAccess {
  getDeliveryContact(
    actor: VerifiedActor,
    orderId: string
  ): Promise<DeliveryContact>;

  getSupportSummary(
    actor: VerifiedActor,
    caseId: string
  ): Promise<SupportCustomerSummary>;

  getAnalyticsSummary(
    actor: VerifiedWorkload
  ): Promise<AggregatedCustomerMetrics>;
}
```

Mỗi operation có:

- Actor được phép và policy riêng.
- Resource/tenant scope.
- Field projection định nghĩa rõ.
- Lý do dùng và data classification.
- Retention/cache/logging contract.
- Audit, rate limit và error behavior.
- Những consumer được phép.
- Test khi schema được thêm field.

**Không phải mọi ứng dụng cần microservice riêng cho mỗi operation.** Có thể là module/use case trong monolith. Điều quan trọng là **lối đi bình thường đã giới hạn dữ liệu**, không bắt từng caller nhớ xóa field sau khi nhận full entity.

## 32. Thiết kế policy theo dữ liệu, không chỉ endpoint

Một principal có quyền gọi endpoint không đồng nghĩa có quyền mọi field mà endpoint có thể trả.

```text
Actor:
  customer U của tenant A

Action:
  order.track

Resource:
  order O1 thuộc tenant A

Permitted fields:
  orderId, shippingStatus, estimatedDeliveryAt

Not permitted by this action:
  fraudSignals, supportPrivateNotes,
  full shippingAddress, paymentInstrumentReference
```

### Một mô hình quyết định

```ts
type AuthorizedProjection = Readonly<{
  tenantId: string;
  orderId: string;
  fields: ReadonlySet<
    "orderId" | "shippingStatus" | "estimatedDeliveryAt"
  >;
  policyVersion: string;
}>;

async function authorizeTracking(
  actor: VerifiedActor,
  orderId: string
): Promise<AuthorizedProjection> {
  const order = await orders.findMetadataScoped(actor.tenantId, orderId);
  if (!order) throw new ResourceUnavailable();

  const decision = await policy.evaluate({
    principal: actor,
    action: "order.track",
    resource: order
  });

  if (decision.kind !== "PERMIT") {
    throw new AccessDenied();
  }

  return {
    tenantId: order.tenantId,
    orderId: order.id,
    fields: new Set(["orderId", "shippingStatus", "estimatedDeliveryAt"]),
    policyVersion: decision.version
  };
}
```

Đây là pseudocode, không phải token bảo mật. TypeScript `Readonly` và tên `AuthorizedProjection` **không bảo đảm** một object client truyền đã được policy xác minh. Không cho caller bên ngoài tự tạo projection; ở ranh giới service khác cần bằng chứng có thể kiểm tra runtime hoặc đánh giá policy tại service đích.

## 33. Chống mục đích “dùng lại vô hạn”

Dữ liệu đã có trong hệ thống không tự được phép dùng cho mọi chức năng mới. Một ứng dụng có thể thu địa chỉ để giao hàng, rồi sau đó muốn dùng địa chỉ chi tiết để phân tích hành vi hoặc huấn luyện mô hình.

Trước khi tái sử dụng:

1. Xác định mục đích mới và dữ liệu cần thật.
2. Đánh giá ràng buộc pháp lý/chính sách, quyền riêng tư và thông báo/consent nếu áp dụng.
3. Hỏi có thể dùng dữ liệu tổng hợp hoặc giảm chi tiết không.
4. Giới hạn ai được truy cập, nơi gửi và thời hạn.
5. Xác định ảnh hưởng khi kết hợp dataset tạo ra thuộc tính mới.
6. Phê duyệt qua owner/security/privacy theo quy trình.
7. Test không lộ dữ liệu ngoài contract mới.
8. Có kế hoạch thu hồi và deletion khi mục đích kết thúc.

**Minimization không phải lý do bỏ qua những yêu cầu dữ liệu bắt buộc theo nghiệp vụ hoặc pháp luật.** Nó yêu cầu có lý do rõ và không mở rộng phạm vi vượt nhu cầu.

## 34. Data lineage: biết dữ liệu đi đâu

Không thể kiểm soát minimization nếu không biết một field được thu thập ở đâu, đi qua đâu và nằm trong bản sao nào.

### Mô hình lineage đơn giản

```mermaid
flowchart LR
    UI[Checkout Form] --> API[Order API]
    API --> DB[(Orders DB)]
    DB --> SHIP[Shipping Adapter]
    DB --> TRACK[Tracking DTO]
    API --> OUT[(Outbox)]
    OUT --> Q[Event Bus]
    Q --> NOTIF[Notification Worker]
    DB --> ETL[Analytics Transform]
    ETL --> AGG[(Aggregates)]
    DB --> BK[(Backups)]
    TRACK --> USER[Authorized User]
```

Với mỗi cạnh, cần trả lời:

| Cạnh | Dữ liệu tối đa nên chuyển |
| --- | --- |
| UI → Order API | Trường order cần tạo, không thông tin khác trên thiết bị |
| API → DB | Field bắt buộc và metadata quyền |
| DB → Shipping | Thông tin nhận/giao theo contract |
| DB → Tracking DTO | Status, ETA, order ID |
| API → Outbox | Event ID, resource reference và trạng thái cần |
| Queue → Notification | Scope/job reference; recipient fetch có quyền |
| DB → Analytics | Tổng hợp hoặc dataset hạn chế |
| DB → Backup | Theo chính sách phục hồi và retention riêng |

**Lineage cũng là công cụ incident response:** khi một trường nhạy cảm bị lộ qua API, đội bảo mật biết những bản sao/event/cache có thể đã nhận trường đó.

## 35. Threat model cho data minimization

Thay vì chỉ hỏi “dữ liệu được mã hóa chưa?”, hãy giả định một điểm truy cập bị khai thác và xác định **dữ liệu nào không cần nhưng vẫn sẵn có ở đó**.

| Tình huống | Tài sản có thể lộ | Thiết kế giảm rủi ro |
| --- | --- | --- |
| BOLA ở tracking API | Full customer/order entity | Object authz + tracking-only DTO |
| Notification worker token bị lộ | Toàn bộ order/customer table | Worker chỉ đọc recipient và template data đúng job |
| Log backend bị tải | Bearer token, phone, address, request body | Log allowlist, secret redaction và retention |
| Event subscriber bị chiếm | Full order payload | Event payload tối thiểu + topic ACL |
| Analytics query mở rộng | Dữ liệu cá nhân từng hàng | Aggregate/generalization + IAM |
| Third-party webhook route sai | Dữ liệu quá rộng và token | Fixed destination/contract, TLS, egress |
| Cache key thiếu role | Response admin trả cho customer | Cache theo scope/projection, authz |
| Backup bị lộ | Nhiều năm dữ liệu không còn cần | Backup retention, encryption, IAM và kế hoạch xóa |
| Dev machine bị xâm nhập | Production database dump | Synthetic/minimal fixtures, không copy bừa |
| Report export nhầm tenant | Full CSV ngoài phạm vi | Tenant/field scoping và private output |
| Prompt/RAG retrieval sai | Tài liệu tenant khác | Authorization trước retrieval, context tối thiểu |
| Policy/retention service lỗi | Dữ liệu được giữ hoặc phát tán vô hạn | Fail-safe action, trạng thái và monitoring |

### Khác biệt giữa threat và impact

Minimization chủ yếu làm giảm **impact khi một kiểm soát khác thất bại**. Nó có thể đồng thời ngăn lỗi trực tiếp, như API DTO không có field nhạy cảm dù developer quên filter UI. Nhưng không nên dùng minimization như lý do bỏ authentication, authorization, TLS hoặc key management.

## 36. Chọn mức chi tiết dữ liệu một cách có hệ thống

Một use case có thể được thực hiện ở nhiều mức chi tiết:

```text
Vị trí:
  Tọa độ GPS chính xác
  → khu vực gần đúng
  → thành phố
  → tỉnh/thành
  → chỉ "có cửa hàng gần bạn"

Tuổi:
  Ngày sinh đầy đủ
  → năm sinh
  → nhóm tuổi
  → đủ điều kiện theo ngưỡng

Thanh toán:
  Full payment details
  → provider token/reference
  → masked instrument
  → trạng thái đã trả/chưa trả

Hoạt động:
  Lịch sử click chi tiết
  → sự kiện tính năng
  → tổng hợp theo phiên
  → số lượt dùng theo ngày
```

Mức ít chi tiết hơn **chỉ phù hợp nếu vẫn đáp ứng mục đích**. Một bộ điều hướng thời gian thực có thể cần vị trí chính xác trong thời gian ngắn; nhưng không nhất thiết cần lưu lịch sử tọa độ nhiều năm.

### Nguy cơ tái nhận diện từ tổ hợp dữ liệu

Nhiều field có vẻ vô hại khi đứng riêng có thể rất nhạy cảm khi kết hợp: timestamp chính xác, vùng địa lý nhỏ, sản phẩm hiếm, vai trò công việc và một mã thiết bị ổn định. Review **tập field xuất cùng nhau**, không chỉ từng cột.

## 37. Quy trình review thiết kế: data minimization as a gate

Khi phát triển một feature mới, hãy thêm **data review** vào design review:

### Phần A — Purpose

- Tính năng phục vụ ai?
- Quyết định/hành động nào phụ thuộc dữ liệu?
- Nếu bỏ một trường, chức năng có thật sự không còn đáp ứng yêu cầu?

### Phần B — Data inventory

- Những trường nào được thu thập, truy xuất, tính toán?
- Có PII, secret, payment data, vị trí, dữ liệu nhạy cảm hoặc thuộc tính suy diễn không?
- Có thể dùng reference, aggregate hoặc thông tin đã giảm độ chi tiết?

### Phần C — Boundaries

- Dữ liệu vượt những ranh giới nào: browser → API, service → queue, service → vendor, prod → analytics?
- Có trường nào đi qua chỉ vì serialize full object?
- Một bên nhận có thể gọi API để lấy thêm dữ liệu vượt quyền không?

### Phần D — Lifecycle

- Trường lưu ở đâu, cùng những bản sao nào?
- Có retention/TTL và deletion workflow không?
- Khi backup được restore, dữ liệu đã xóa theo yêu cầu được xử lý ra sao?

### Phần E — Enforcement

- API DTO/schema allowlist được áp ở đâu?
- Có object/field-level authorization và tenant isolation?
- Credential, logs, cache và event subscribers có quyền tối thiểu?
- Lỗi dữ liệu/policy có chuyển sang full response không?

### Phần F — Evidence

- Có unit/integration/security tests cho field không được lộ?
- Có đo được data flow và retention thực tế?
- Có người chịu trách nhiệm schema/purpose/retention?
- Rủi ro còn lại được ghi trong ADR chưa?

## 38. Anti-pattern: “giữ tất cả cho tiện debug”

Một nhóm muốn ghi `req.body`, `res.body` và full SQL rows vì sẽ giúp xử lý lỗi nhanh. Họ lập luận rằng log chỉ nội bộ và đã bật encryption at rest.

Cách làm này làm tăng **số bản sao**, **số người có thể xem**, **thời hạn lưu** và **nguy cơ lộ secret**. Hơn nữa, khi incident thật xảy ra, việc xác định phạm vi lộ dữ liệu khó hơn.

### Giải pháp thay thế

- Structured events theo error code và correlation ID.
- Thống kê theo trạng thái, số lượng, latency và dependency thay raw content.
- Debug mode có quyền, TTL, mục đích và scope cụ thể cho một request/tenant, **không tự bật capture toàn bộ**.
- Cơ chế tái hiện bằng synthetic fixture.
- Với trường hợp bắt buộc cần bằng chứng nhạy cảm, dùng **quy trình điều tra riêng** có approval, audit, mã hóa và retention ngắn phù hợp.

Không nên tạo một cờ `debugDumpAllCustomerData=true` dùng được từ request body của người dùng.

## 39. Khi data minimization xung đột với audit, fraud và compliance

Đây là phần cần đánh giá cân bằng. Một số dữ liệu phải được giữ nhằm:

- Chứng minh một giao dịch đã được thực hiện.
- Phát hiện gian lận hoặc lạm dụng.
- Đảm bảo an toàn tính mạng/nguồn lực tùy sản phẩm.
- Đáp ứng quy định hoặc nghĩa vụ lưu giữ áp dụng.
- Điều tra sự cố bảo mật.
- Khôi phục dữ liệu khi gặp thiên tai.

**Không được tự xóa dữ liệu bắt buộc** chỉ để đạt KPI “ít byte”. Thay vào đó:

1. Xác định **mục đích và căn cứ** của retention đặc biệt.
2. Giữ **những trường cần thiết cho mục đích đó**, không giữ full entity mặc định.
3. Tách kho, role, policy và thời hạn nếu có thể.
4. Hạn chế người dùng nội bộ có thể đọc và export.
5. Không dùng dữ liệu audit nhạy cảm như nguồn thông tin cho feature marketing/analytics khác.
6. Có quy trình quản lý legal hold và review định kỳ.
7. Ghi rõ khi retention exception hết hiệu lực.

Ví dụ fraud engine có thể cần một tập tín hiệu nhiều hơn tracking API, nhưng điều đó **không cho quyền** fraud logs xuất hiện trong tracking response hay email notification.

## 40. Đo lường minimization: đừng dùng mỗi dung lượng

Một hệ thống giảm tổng GB lưu trữ chưa chắc đã giảm rủi ro nếu vẫn trả phone/email cho mọi consumer. Nên đo theo **mục đích và ranh giới**:

| Chỉ số/kiểm tra | Ý nghĩa |
| --- | --- |
| Số trường PII theo API response | Có đang serialize dư thừa không? |
| Số trường nhạy cảm trên mỗi event type | Event bus có lan dữ liệu quá mức? |
| Số consumer có quyền đọc raw profile | Blast radius khi một consumer bị chiếm |
| Tỷ lệ log chứa secret/PII theo test | Chất lượng redaction và allowlist |
| Số dataset không có owner/purpose | Nợ thiết kế dữ liệu |
| Số dataset không có retention rule | Rủi ro lưu vô hạn |
| Số export quá hạn còn tồn tại | Hiệu quả lifecycle cleanup |
| Thời gian hoàn tất deletion workflow | Khả năng thực thi retention |
| Số service credential đọc toàn bộ DB | Quyền dữ liệu quá rộng |
| Số field không dùng trong schema/response | Tín hiệu khả năng loại bỏ |
| Số bản sao production trong dev/test | Bề mặt không cần thiết |
| Cross-tenant/field exposure negative tests | Chứng cứ bảo vệ luồng thực tế |

Các chỉ số phải được diễn giải theo bối cảnh. **Không tối ưu giảm field bằng cách làm hỏng điều tra sự cố hoặc loại bỏ dữ liệu cần cho quyền truy cập đúng**.

## 41. Unit test: response không tự rộng hơn khi schema thay đổi

Một test quan trọng: nếu entity nội bộ được thêm trường mới, API tracking **không được tự trả thêm field đó**.

```ts
it("tracking DTO không tiết lộ trường nội bộ", () => {
  const entity = {
    id: "O1",
    tenantId: "tenant_A",
    shippingStatus: "IN_TRANSIT" as const,
    estimatedDeliveryAt: "2026-12-05",
    updatedAt: "2026-12-03",
    recipientEmail: "customer@example.test",
    shippingAddress: "Private address",
    paymentInstrumentReference: "payment-secret-ref",
    fraudSignals: { internalScore: 42 },
    supportPrivateNotes: "internal-only",
    newlyAddedSensitiveField: "must-not-leak"
  };

  const dto = toTrackingDto(entity);
  expect(dto).toEqual({
    orderId: "O1",
    status: "IN_TRANSIT",
    eta: "2026-12-05"
  });
  expect(JSON.stringify(dto)).not.toContain("payment-secret-ref");
  expect(JSON.stringify(dto)).not.toContain("internal-only");
});
```

Đây là pseudocode test, vì ví dụ trước `toTrackingDto` nhận một `Pick` và type thực tế có thể cần adapter tương ứng. Nội dung cần kiểm chứng là **positive projection** và không có field mới bị rò qua serialization.

### Không dùng chỉ “denylist field”

```ts
// SAI: thêm trường nhạy cảm mới có thể bị trả ra nếu không cập nhật denylist.
delete response.password;
delete response.secret;
return response;
```

Allowlist DTO an toàn hơn trước **schema evolution** vì field chưa biết **không tự xuất hiện**.

## 42. Kiểm thử ranh giới dữ liệu ở nhiều lớp

### Ma trận kiểm thử tích hợp

| Kịch bản | Kết quả cần chứng minh |
| --- | --- |
| Customer xem tracking O1 đúng quyền | Chỉ field tracking, đúng tenant |
| Customer thay order ID sang tenant B | Không trả dữ liệu B, kể cả metadata |
| API entity được thêm `fraudSignalsV2` | Field mới không tự xuất hiện |
| GraphQL query xin `recipientPhone` khi chỉ có tracking | Bị chặn/ẩn theo field policy |
| Role mới không có projection | Không được trả full entity |
| Notification worker nhận event | Event không mang raw customer profile |
| Worker bị thu hồi quyền | Không fetch field ngoài scope |
| Cache chứa response admin | Customer không nhận projection admin |
| Logger gặp validation error | Không in full request, token hoặc PII |
| Error tracker nhận exception | Có code/trace ID, không dump customer |
| Trace exporter hoạt động | Không gửi Authorization header hoặc payload thô |
| Analytics ETL chạy | Chỉ các field/dataset đã phê duyệt |
| Dashboard user không thuộc phạm vi | Không query/export raw PII |
| Partner API nhận lệnh | Chỉ dữ liệu theo contract và đúng account |
| Webhook outbound retry | Không nhân bản dữ liệu ngoài scope |
| Export CSV | Chỉ cột được cấp; không public file |
| Signed URL hết hạn | Không còn truy cập theo hợp đồng |
| Retention job đến hạn | Purge đúng dataset/field, không xóa record có hold |
| Backup restore | Quy trình xử lý bản ghi đã purge được thực thi |
| Test/dev data refresh | Không tạo full production dump không được phép |
| Policy timeout | Không fallback trả full entity |
| Dịch vụ audit lỗi | Theo policy, không gửi raw payload để “đền log” |
| Thêm subscriber mới | Không mặc định có quyền đọc sự kiện nhạy cảm |

### Test side effect quan trọng

Một API trả đúng ba field nhưng đồng thời publish full entity lên event bus là **không đạt**. Test cần quan sát:

- HTTP response.
- Database query/projection.
- Queue/outbox payload.
- Log và trace sink.
- Cache key/value.
- Storage export/file.
- Giao tiếp ra đối tác.
- Retention/deletion state.

Không nên chỉ snapshot HTML/JSON màn hình.

## 43. Gherkin — kiểm thử dữ liệu tối thiểu

```gherkin
Scenario: Tracking API chỉ trả dữ liệu cần thiết
  Given user A đã xác thực và được xem đơn O1 của tenant A
  And O1 có payment reference, shipping address và support notes
  When A gọi GET tracking O1
  Then response chỉ chứa các field được định nghĩa trong tracking DTO
  And không có payment reference, shipping address hay support notes

Scenario: Không có quyền thì không có dữ liệu tối thiểu nào được lộ
  Given user A thuộc tenant A
  And order O2 thuộc tenant B
  When A yêu cầu tracking O2
  Then hệ thống từ chối hoặc ẩn tài nguyên theo policy
  And không trả status, ETA hoặc metadata của O2

Scenario: Field mới trong entity không tự xuất hiện
  Given OrderEntity được thêm trường internalFraudNote
  And tracking DTO chưa có field đó
  When tracking API trả response cho user hợp lệ
  Then internalFraudNote không có trong response
  And không có trường nhạy cảm mới bị đưa vào event phụ trợ

Scenario: Log lỗi không sao chép thông tin khách hàng
  Given một request có token và PII gặp lỗi validation
  When hệ thống ghi error event
  Then log chỉ chứa mã lỗi và correlation/operation metadata được phép
  And không chứa bearer token hoặc raw customer payload

Scenario: Notification event không mang full entity
  Given trạng thái đơn O1 được cập nhật hợp lệ
  When OrderStatusChanged được publish
  Then payload chỉ chứa các trường của event contract
  And consumer không tự nhận payment details hoặc support notes

Scenario: Chính sách retention tôn trọng legal hold
  Given ticket T1 đã hết retention và không có hold
  And ticket T2 còn legal hold hợp lệ
  When retention job chạy
  Then transcript của T1 được purge theo policy
  And transcript của T2 không bị xóa trái nghĩa vụ
  And job audit không chứa toàn bộ transcript

Scenario: Export theo purpose không trả cột ngoài quyền
  Given user A có quyền tracking export nhưng không có finance export
  When A yêu cầu CSV gồm tracking và paymentInstrumentReference
  Then export không chứa paymentInstrumentReference
  And không có file hoặc URL ngoài scope được tạo

Scenario: Đối tác chỉ nhận dữ liệu được phép
  Given payment operation OP1 đã được phân quyền
  When service gọi payment provider
  Then payload chỉ chứa dữ liệu cần theo provider contract
  And không có support notes hoặc shipping address không cần thiết

Scenario: Dữ liệu bị xóa không bị tái sinh từ cache
  Given resource R đã được purge theo lifecycle policy
  When cache/index/warehouse refresh hoàn thành theo workflow
  Then các bản sao nằm trong phạm vi deletion workflow không còn phục vụ R
  And restore procedure không tái xuất bản R ngoài chính sách
```

Các kịch bản nêu **mục tiêu thiết kế**, không khẳng định có thể xóa đồng bộ mọi bản sao theo thời gian thực. Acceptance criteria phải được lượng hóa theo chính sách retention và khả năng của hạ tầng đang dùng.

## 44. ADR mẫu: tối thiểu hóa dữ liệu cho Order Tracking

```text
Title:
  Minimize data on order-tracking and notification paths.

Context:
  Order API currently returns full OrderEntity for tracking.
  Events and error logs also carry full customer details.
  Multiple internal services can read these copies.

Purpose:
  Show order status and ETA to authorized customers.
  Notify the right recipient when status changes.

Security invariants:
  - No cross-tenant disclosure, even for minimal fields.
  - Tracking path returns only approved tracking projection.
  - Notification event does not contain full customer profile.
  - Logs/traces never record tokens or full order payload.
  - Data copies have owners and lifecycle rules.
  - Missing policy/attributes never cause full-entity fallback.

Decision:
  - Explicit tracking DTO and positive field allowlist.
  - Source SQL reads only approved columns + tenant scope.
  - Object-level authorization on order tracking action.
  - Event payload includes eventId, tenantRef, orderRef,
    status and timestamp; no raw customer profile.
  - Notification worker fetches minimal recipient info
    through scoped capability/use case.
  - Logs/traces use structured allowlist and redaction.
  - Analytics receives approved aggregates, not raw entities.
  - Export files use field policy and private output TTL.
  - Retention/deletion cover primary, logs, event/DLQ,
    cache, analytics, export and backup lifecycle.
  - IAM/DB roles limit access per workload.

Alternatives:
  A. Return and publish full entity, hide fields in UI.
  B. Encrypt all payloads but keep full data everywhere.
  C. Minimize at source and each trust boundary.

Chosen:
  C. A/B leave too many copies and receivers with excess data.

Tradeoffs:
  Additional DTOs, data contracts, per-purpose queries,
  schema reviews, lifecycle workflows and tests.
  Less accidental leakage and narrower incident blast radius.

Acceptance:
  New sensitive OrderEntity fields never reach tracking/event.
  Wrong tenant is denied, not partially disclosed.
  Errors do not log PII/tokens.
  Analytics only sees approved dataset.
  Retention purge and restore controls have test evidence.
  Valid tracking/notification continues working.
```

Một ADR hoàn chỉnh cần ghi **owner, cơ sở xác định retention, bên nhận thực tế, loại dữ liệu nhạy cảm, exception hợp lệ và rủi ro còn lại**. Không dùng đoạn ADR này thay policy riêng của tổ chức.

## 45. Lộ trình refactor hệ thống đang thu thập/chia sẻ quá nhiều

### Bước 1 — Inventory theo dữ liệu và mục đích

Liệt kê schema, API requests/responses, event types, logs, warehouse, cache, exports, third-party integrations, backups và test fixtures. Với mỗi trường xác định consumer và use case đang cần.

### Bước 2 — Lập sơ đồ data lineage

Vẽ field đi từ nguồn sang đâu, qua identity/tenant nào, lưu ở bao nhiêu bản sao. Đánh dấu ranh giới trình duyệt, service, queue, đối tác và môi trường.

### Bước 3 — Đánh giá mức nhạy cảm và nhu cầu

Nhóm field theo bí mật, PII, dữ liệu giao dịch, nội bộ, công khai hoặc trường có thể trở nên nhạy cảm khi kết hợp. Tách trường **bắt buộc**, **có điều kiện** và **không cần** cho từng mục đích.

### Bước 4 — Thiết kế contract cho từng operation

Tạo request DTO, response DTO, event schema, log schema và provider payload theo allowlist; không expose raw entity. Chọn độ chi tiết nhỏ nhất đủ dùng.

### Bước 5 — Đặt enforcement tại nguồn

Giới hạn query row/field, kiểm object/tenant/role, DB IAM và scope của worker. Tránh “lấy hết rồi lọc ở client”. Không phụ thuộc UI để che dữ liệu.

### Bước 6 — Giảm bản sao thứ cấp

Làm sạch log/trace, queue/DLQ, cache, analytics/BI, dashboard, CSV export, test dataset và file tạm. Thu hồi subscriber/credential đọc dữ liệu vượt nhiệm vụ.

### Bước 7 — Thêm retention/deletion

Gắn owner/TTL/trigger/exception cho từng dataset. Thiết kế purge workflow, quản lý backup restore và audit deletion không chứa dữ liệu thô.

### Bước 8 — Tạo negative tests và fault injection

Thêm trường nhạy cảm giả vào entity, chạy cross-tenant request, mô phỏng policy timeout, job replay, cache hit và exception path; xác minh **không có bản sao hoặc side effect dư**.

### Bước 9 — Rollout có giám sát

Giảm response fields có thể ảnh hưởng client cũ; cần versioning và migration contract. Không mở full entity lại chỉ để né lỗi client mà không có review. Theo dõi data exposure và retention jobs.

### Bước 10 — Review định kỳ

Khi thêm field, service, SDK, vendor, dashboard hoặc AI feature, cập nhật purpose map và lineage. Những trường đã không còn được dùng nên có owner đánh giá loại bỏ thay vì giữ mãi.

## 46. Những ngộ nhận cần tránh

**“Data minimization là càng ít byte càng tốt.”** Sai: phải đủ phục vụ mục đích và điều kiện an toàn, nhưng không dư thừa.

**“Mã hóa mạnh thì giữ toàn bộ dữ liệu cũng không sao.”** Mã hóa không làm dữ liệu cần thiết hơn và không loại rủi ro khi decrypt hoặc chia sẻ.

**“Đã phân quyền endpoint thì trả full entity được.”** Một actor có quyền gọi chức năng không tự có quyền mọi field.

**“UI không hiển thị thì dữ liệu không bị lộ.”** Network response, browser cache và developer tools vẫn có thể chứa field.

**“Chỉ cần `DELETE password` trước khi trả JSON.”** Denylist có thể bỏ sót trường nhạy cảm mới; positive DTO/projection giúp chặn schema drift.

**“Gửi ID thay full object luôn an toàn.”** Nếu consumer có credential fetch toàn bộ, phạm vi dữ liệu vẫn quá rộng.

**“Hash email là anonymization.”** Hash ổn định có thể bị dò hoặc liên kết; cần đánh giá tái nhận diện.

**“Pseudonymized data không còn rủi ro privacy.”** Mapping, hành vi và dữ liệu phụ có thể nhận diện lại.

**“Log chỉ là nội bộ, không cần minimization.”** Log thường được sao chép và nhiều vai trò có thể đọc.

**“Data warehouse cần tất cả raw data để sau này phân tích.”** Mỗi dataset vẫn cần purpose và giới hạn trường/retention.

**“Đối tác đã ký hợp đồng thì gửi thêm field không sao.”** Mục đích, data contract và quyền xử lý vẫn phải giới hạn.

**“Xóa row chính nghĩa là xóa dữ liệu toàn hệ thống.”** Cache, queue, warehouse, export và backup có thể còn bản sao.

**“Backup retention không liên quan data minimization.”** Snapshot giữ bản sao và có quyền khôi phục; phải nằm trong lifecycle review.

**“Retention cố định 30 ngày áp cho mọi dataset.”** Nhu cầu, rủi ro và nghĩa vụ khác nhau; thời hạn phải có căn cứ.

**“Nếu thiếu field thì fetch full record để khỏi lỗi.”** Đây là fallback mở phạm vi dữ liệu, nên truy xuất trường cần từ nguồn được phép hoặc từ chối.

**“Synthetic data lúc nào cũng an toàn tuyệt đối.”** Nếu tạo từ mẫu production có thể chứa cấu trúc hoặc giá trị nhạy cảm; cần kiểm tra nguồn và phương pháp tạo.

**“Minimization thay quyền truy cập.”** Dữ liệu ít vẫn có thể bị lộ cho sai người; cần authz, IAM và defense in depth.

## 47. Bài tập tình huống

### Tình huống A — Tracking API trả full customer profile

Một API tracking trả JSON gồm status, address, email, payment reference và support notes. Frontend chỉ hiển thị status và ETA.

*Yêu cầu:* lập purpose-to-field matrix; thiết kế DTO/SQL mới; xác định authorization theo object và test field mới không tự lộ.

### Tình huống B — Log lỗi chứa bearer token

Khi provider timeout, ứng dụng ghi request headers, response body và full customer entity lên log tập trung.

*Yêu cầu:* thiết kế log schema tối thiểu, secret redaction, retention, quyền xem và test exception path.

### Tình huống C — Event bus chứa full OrderEntity

Analytics và notification cùng subscribe `OrderStatusChanged`, event chứa 40 field.

*Yêu cầu:* chia event theo contract, xác định consumer cần field nào và quyền fetch bổ sung; xử lý replay/DLQ và chi phí migration.

### Tình huống D — Analytics muốn ngày sinh đầy đủ

Dashboard chỉ cần biết tỷ lệ đơn hàng theo nhóm tuổi, nhưng data warehouse copy ngày sinh đầy đủ và email.

*Yêu cầu:* đánh giá mức chi tiết, tính toán nhóm tuổi ở nguồn, nguy cơ nhóm nhỏ và tái nhận diện; xác định retention phù hợp.

### Tình huống E — Signed URL dài hạn cho export

CSV chỉ được phép tải trong một ngày, nhưng API tạo signed URL thời hạn một năm, file không có cleanup.

*Yêu cầu:* phân tích capability/retention, design private object lifecycle, URL TTL và kiểm thử file hết hạn.

### Tình huống F — Ticket có legal hold

Support transcript đã hết hạn retention; một phần ticket đang giữ do quy trình điều tra hợp lệ.

*Yêu cầu:* thiết kế policy/ownership cho hold, purge batch, audit kết quả và cách tránh xóa sai hoặc giữ vô hạn vì flag quên gỡ.

### Tình huống G — Third-party marketing connector

Service marketing muốn nhận toàn bộ shipping address và purchase history để gửi thông báo “đơn đang giao”.

*Yêu cầu:* kiểm tra mục đích, giới hạn payload, đích, retention và quyền của bên nhận; đề xuất chỉ gửi status/recipient reference cần thiết.

### Tình huống H — Pseudonymized user ID

Đội analytics dùng `SHA256(email)` làm ID “ẩn danh” trong mọi dashboard.

*Yêu cầu:* giải thích nguy cơ dictionary/linkage, lựa chọn HMAC/tokenization khi phù hợp, secret management, rotation, data retention và giới hạn tái nhận diện.

### Tình huống I — Schema được bổ sung risk score

Đội fraud thêm field `riskScore` vào `OrderEntity`. Controller đang return `res.json(entity)`.

*Yêu cầu:* thiết kế test schema drift, positive DTO và field-level authorization; bảo đảm REST, GraphQL, cache, event đều không tự nhận field mới.

### Tình huống J — Production dump vào staging

Developer cần tái hiện lỗi của một đơn, nhưng định export cả database production vào staging.

*Yêu cầu:* chọn sample/field tối thiểu hoặc synthetic fixture, xác định quyền, thời hạn, lưu trữ và bằng chứng không lưu secret.

### Tình huống K — Backup restore làm sống lại dữ liệu đã xóa

User được xử lý yêu cầu xóa theo policy; sau restore từ backup, dữ liệu cũ xuất hiện trở lại.

*Yêu cầu:* thiết kế deletion ledger/restore reconciliation, backup retention, giới hạn truy cập và cách báo trạng thái xóa đúng thực tế.

### Tình huống L — Retrieval cho AI support assistant

Support assistant có quyền xem ticket T1, nhưng search index trả các đoạn từ tài khoản khác và tất cả lịch sử giao dịch của customer.

*Yêu cầu:* định nghĩa authorized retrieval scope, field/context minimization, tenant isolation, retention và test phòng truy xuất chéo.

## 48. Checklist review Data minimization trước triển khai

1. Mỗi dữ liệu đang thu thập có **mục đích đã xác định** và owner không?
2. Có trường nào được giữ “để có thể dùng sau” nhưng chưa có use case cụ thể không?
3. Có thể bỏ field, giảm độ chính xác, dùng boolean/token/reference hoặc aggregate không?
4. Client có gửi dữ liệu không cần tới backend chỉ vì form/SDK có sẵn không?
5. API request schema có positive allowlist và ngăn mass assignment không?
6. API response có DTO/projection tường minh, không serialize raw ORM/entity không?
7. Nếu thêm field nhạy cảm vào model, field đó có tự xuất hiện ở API không?
8. Query DB có giới hạn **row và column**, không dùng `SELECT *` không cần thiết không?
9. Tenant scope có nguồn xác minh đáng tin, không từ header tự khai không?
10. Object/field-level authorization có kiểm soát ai được đọc đúng dữ liệu không?
11. GraphQL/REST includes có ngăn client tự mở rộng sang field ngoài quyền không?
12. Cache có phân biệt tenant, resource, role/projection và TTL/invalidation không?
13. Queue/event payload có chỉ chứa field cần cho subscriber, không full entity không?
14. Consumer có bị giới hạn quyền fetch dữ liệu gốc ngoài scope không?
15. DLQ, retries và job records có retention, quyền xem và payload minimization không?
16. Log, trace, exception, crash dump và metrics có tránh raw body, secret và PII không cần không?
17. Có test redaction cho nested object, lỗi validation và provider timeout không?
18. Analytics/warehouse có dataset/phép tổng hợp theo purpose và kiểm soát tái nhận diện không?
19. Pseudonymization/masking có được mô tả đúng giới hạn, không nhầm thành anonymization không?
20. External provider/webhook có chỉ nhận field theo contract và destination đáng tin không?
21. AI/ML/search retrieval có giới hạn tenant, field, đoạn văn và bản ghi theo quyền không?
22. Data export có whitelist cột, đúng tenant, private output và TTL phù hợp không?
23. Dữ liệu test/dev/CI có tránh full production copy không được phép không?
24. Data lineage có bao gồm database, cache, log, queue, warehouse, export, đối tác và backup không?
25. Mỗi dataset có retention trigger, thời hạn có căn cứ và người phụ trách không?
26. Xóa/purge có xử lý đúng bản sao trong phạm vi chính sách, không chỉ row chính không?
27. Backup restore có biện pháp tránh tái xuất bản dữ liệu đã được purge ngoài policy không?
28. Legal hold/retention exception có cấp quyền, ghi lý do, TTL/review và audit không?
29. IAM/DB/KMS roles có giới hạn người có thể đọc hoặc giải mã dữ liệu gốc không?
30. Nếu policy hoặc nguồn dữ liệu lỗi, có tránh fallback trả full entity/ghi full payload không?
31. Negative tests có kiểm response, DB query, logs, cache, event, storage và provider cùng lúc không?
32. Có cách đo số field, số receiver, bản sao quá hạn và deletion completeness không?
33. ADR có mục đích, dữ liệu tối thiểu, tradeoff, retention, owner và rủi ro còn lại không?
34. Khi thêm feature/SDK/consumer mới, có bắt buộc review data minimization lại không?

## Ghi nhớ

- **Data minimization** là giới hạn dữ liệu theo **mục đích, bản ghi, trường, độ chi tiết, người nhận, số bản sao và thời gian tồn tại**.
- **Không thu thập/lưu/chia sẻ dữ liệu không cần** là cách giảm bề mặt tấn công ngay từ kiến trúc; mã hóa và quyền truy cập không thay nguyên tắc này.
- **Chỉ gửi DTO/projection tối thiểu**, lọc từ nguồn, không trả raw entity rồi trông đợi UI tự che trường.
- **Mỗi trust boundary là một lần review dữ liệu:** API, queue, worker, log, analytics, AI, provider, export và backup.
- **Tối thiểu hóa đi cùng authorization:** có ít field nhưng sai tenant vẫn là lộ dữ liệu.
- **Masking, hashing, pseudonymization và anonymization là những khái niệm khác nhau.** Không được coi xóa tên hoặc hash email là bảo đảm vô danh.
- **Retention/deletion phải có owner, chính sách và kiểm chứng bản sao**; backup, cache, DLQ và restore không tự biến mất khi xóa row chính.
- **Mặc định an toàn khi lỗi:** không fetch/trả/ghi toàn bộ dữ liệu để “cho chắc”; không dùng quyền admin hay mở scope chỉ vì một dependency không hoạt động.
- **Kiểm thử phạm vi dữ liệu thực tế**, không chỉ HTTP status và UI: điều gì đã đi vào log, event, cache, provider và file?

Khi review thiết kế, hãy hỏi: **“Nếu một service, cache, log sink hoặc bên thứ ba bị lộ ngày mai, họ sẽ thấy những dữ liệu nào mà chức năng đó thực ra không cần?”** Câu trả lời tốt không chỉ là “đã bật TLS/mã hóa”, mà là **một bản đồ mục đích–dữ liệu–người nhận–vòng đời, những contract giới hạn rõ và bằng chứng kiểm thử cụ thể**.
