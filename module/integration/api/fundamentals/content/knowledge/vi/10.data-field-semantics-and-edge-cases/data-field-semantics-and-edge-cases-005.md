# Phân biệt thời gian do client cung cấp với thời gian do server ghi nhận

## 1. Một sự kiện có thể có nhiều mốc thời gian đúng

Một nhân viên giao hàng dùng ứng dụng di động để xác nhận đã giao kiện hàng. Lúc 15:20, thiết bị không có mạng nên lưu sự kiện cục bộ. Đến 15:32, ứng dụng kết nối trở lại và gửi request. Server nhận lúc 15:32:03, xử lý xong lúc 15:32:06.

Hỏi: **Thời điểm giao hàng là 15:20 hay 15:32?** Cả hai đều có thể quan trọng, nhưng mô tả **những sự việc khác nhau**:

- **15:20**: thời điểm thiết bị hoặc người dùng *khai báo* sự kiện giao hàng đã xảy ra.
- **15:32:03**: thời điểm server nhận được thông tin về sự kiện.
- **15:32:06**: thời điểm quá trình xử lý của server hoàn tất.

Nếu hệ thống dùng một trường `timestamp` chung cho cả ba, báo cáo nghiệp vụ, kiểm toán, SLA và xử lý dữ liệu đến trễ rất dễ sai. Nếu thay thời điểm client cung cấp bằng thời điểm server nhận, ta đánh mất thông tin về hoạt động ngoài đời thực. Nếu coi thời điểm client gửi là sự thật chắc chắn, ta lại tin một đồng hồ hoặc một dữ liệu mà server không kiểm soát.

Trong chương **Ngữ nghĩa của trường dữ liệu và các trường hợp biên** của module `INTEGRATION_API_FUNDAMENTALS`, bài học này giúp xác định **ai ghi nhận từng timestamp, timestamp đại diện cho sự kiện nào, có đáng tin đến mức nào và được sử dụng cho quyết định gì**. Đây là một phần của hợp đồng API về dữ liệu, HTTP, bảo mật, độ tin cậy và khả năng tương thích.

```mermaid
sequenceDiagram
    participant U as Người dùng / Thiết bị
    participant C as Mobile Client
    participant API as Ingestion API
    participant DB as Database
    participant W as Worker
    U->>C: Giao hàng lúc 15:20 (giờ thiết bị)
    Note over C: Offline: lưu occurredAt do client cung cấp
    C->>API: POST sự kiện lúc 15:32
    Note over API: Ghi nhận receivedAt tại điểm tiếp nhận được chọn
    API->>DB: Lưu sự kiện và acceptedAt
    API-->>C: 202 + eventId + timestamps
    DB->>W: Công việc chờ xử lý
    W->>DB: Xử lý và ghi processedAt
```

Sơ đồ là ví dụ khái niệm. Thời điểm thực của `receivedAt`, `acceptedAt` và `processedAt` phụ thuộc **điểm đo và quy tắc ghi dữ liệu được hệ thống định nghĩa**; tên field không tự tạo ra bảo đảm chính xác hay tính nguyên tử.

## 2. Phân loại timestamp theo nguồn gốc và ý nghĩa

Không có một bộ tên timestamp bắt buộc cho mọi API. Bảng dưới là các **quy ước đặt tên đề xuất** để phân biệt những mốc dễ bị lẫn.

| Trường minh họa | Ai xác định? | Sự kiện được mô tả | Có thể dùng để làm gì? |
| --- | --- | --- | --- |
| `clientOccurredAt` hoặc `occurredAt` | Client/thiết bị/người nhập, trừ khi hợp đồng nói khác | Thời điểm phía nguồn cho rằng sự kiện thực tế xảy ra | Dòng thời gian nghiệp vụ, trải nghiệm offline, điều tra sự kiện |
| `clientSentAt` | Client | Thời điểm client bắt đầu gửi request theo đồng hồ của nó | Chẩn đoán trễ gửi, **không** phải chứng cứ server nhận |
| `serverReceivedAt` | Server hoặc gateway đã được chỉ rõ | Thời điểm một thành phần server quan sát request/message đi vào | Theo dõi ingestion delay, đối chiếu vận hành |
| `acceptedAt` | Server quản lý việc tiếp nhận | Thời điểm request được chấp nhận theo cam kết API | Bắt đầu đo thời gian xử lý sau tiếp nhận |
| `createdAt` | Thường server/nguồn dữ liệu sở hữu resource | Thời điểm resource được tạo theo quy tắc công bố | Lịch sử vòng đời, sắp xếp tài nguyên |
| `updatedAt` | Thường server/nguồn dữ liệu sở hữu resource | Thời điểm cập nhật gần nhất được hệ thống công nhận | Đồng bộ, audit bổ trợ, thông tin hiển thị |
| `processedAt` | Worker/server xử lý | Thời điểm xử lý hoàn tất theo một định nghĩa cụ thể | Độ trễ xử lý, vận hành, SLA |
| `publishedAt` | Producer hoặc relay sự kiện | Thời điểm một sự kiện được công bố vào kênh truyền | Đo độ trễ publish/relay |
| `effectiveAt` | Nghiệp vụ hoặc hệ thống có thẩm quyền | Thời điểm một quy tắc, giá, hợp đồng hay trạng thái **có hiệu lực** | Tính hiệu lực pháp lý/nghiệp vụ theo chính sách |
| `expiresAt` | Hệ thống/cơ chế chính sách | Thời điểm điều kiện hoặc quyền không còn hiệu lực | TTL, hạn token/đơn giá, thời hạn sử dụng |

**Lưu ý:** `occurredAt` trong sự kiện do một hệ thống nội bộ phát cũng có thể là **timestamp do server có thẩm quyền ghi nhận**, không phải luôn do client nhập. Điều quan trọng là **nguồn gốc được tài liệu hóa**, không phải chỉ đoán qua tên.

### 2.1. Đừng đồng nhất thời điểm resource được tạo với thời điểm sự kiện xảy ra

Một đơn giao hàng được tạo trong hệ thống lúc 10:00 ngày 27/11, giao thật lúc 15:20 và biên bản giao được đồng bộ lúc 15:32. Ba mốc có thể là:

```json
{
  "deliveryId": "DEL-1042",
  "createdAt": "2026-11-27T03:00:00Z",
  "clientOccurredAt": "2026-11-27T15:20:00+07:00",
  "serverReceivedAt": "2026-11-27T08:32:03Z"
}
```

`createdAt` thuộc **vòng đời tài nguyên**, `clientOccurredAt` thuộc **hoạt động thực tế theo lời khai từ nguồn**, và `serverReceivedAt` thuộc **quá trình nhận dữ liệu**. Nếu một báo cáo dùng `createdAt` để tính giờ giao hàng, sai sót không đến từ định dạng ISO 8601 mà đến từ **sai ngữ nghĩa của field**.

### 2.2. Một mốc thời gian có thể không tồn tại

Thiết bị cũ không lưu thời gian sự kiện; một batch nhập dữ liệu lịch sử không có bằng chứng về thời điểm gốc. Trong trường hợp đó:

- `clientOccurredAt` có thể được công bố là **không bắt buộc** và vắng mặt, nếu nghiệp vụ cho phép.
- Server **không nên âm thầm điền `serverReceivedAt` vào `clientOccurredAt`** như thể hai mốc tương đương.
- Nếu cần suy ra gần đúng, dùng field và metadata riêng như `estimatedOccurredAt`, `timeSource: "estimated"` hoặc `timeConfidence` theo hợp đồng.

Thiếu thông tin là một trạng thái dữ liệu thực tế; nó không tự động biến thành thời điểm hiện tại.

## 3. Tách biệt thời gian sự kiện, thời gian nhận và thời gian xử lý

Trong một pipeline tích hợp:

```text
Sự kiện xảy ra ---> Client ghi nhận ---> Client gửi request
     |                                       |
     |                                  Server nhận
     |                                       |
     |                                  Lưu/accepted
     |                                       |
     |                                  Queue / Retry
     |                                       |
     |                                  Worker xử lý xong
     v                                       v
event time                              processing time
```

Với dữ liệu mẫu:

```json
{
  "eventId": "evt-mobile-57",
  "clientOccurredAt": "2026-11-27T15:20:00+07:00",
  "clientSentAt": "2026-11-27T15:31:58+07:00",
  "serverReceivedAt": "2026-11-27T08:32:03Z",
  "acceptedAt": "2026-11-27T08:32:04Z",
  "processedAt": "2026-11-27T08:32:06Z"
}
```

Cùng biểu diễn về UTC (giả sử đồng hồ chính xác):

- `clientOccurredAt` = 08:20:00Z;
- `clientSentAt` = 08:31:58Z;
- `serverReceivedAt` = 08:32:03Z;
- `acceptedAt` = 08:32:04Z;
- `processedAt` = 08:32:06Z.

Từ đó có thể ước tính **độ trễ từ lúc client cho rằng sự kiện xảy ra đến lúc server nhận** là 12 phút 3 giây. Tuy nhiên, đây là độ trễ **ước tính**, vì timestamp phía client có thể sai lệch. Khoảng giữa `serverReceivedAt` và `processedAt` là 3 giây trong ví dụ, nhưng còn phụ thuộc các mốc được đo trên **những đồng hồ server khác nhau có đồng bộ đủ tốt hay không**.

### 3.1. Đừng suy ra thời gian mạng chỉ bằng phép trừ hai đồng hồ

Nếu client gửi `clientSentAt=08:31:58Z` và server ghi `receivedAt=08:32:03Z`, phép trừ ra 5 giây **không nhất thiết là network latency**. Khoảng này có thể gồm thời gian nằm trong hàng đợi client, DNS/TCP/TLS, gateway, proxy và **clock skew**. Khi so sánh hai đồng hồ độc lập, sai lệch đồng hồ có thể lớn hơn chính thời gian truyền.

Để đo thời gian thực thi trong **một process**, nên dùng đồng hồ đo khoảng thời gian monotonic/performance timer của nền tảng, không lấy `Date.now()` trừ rồi giả định không có bước điều chỉnh đồng hồ. Khi đo giữa nhiều máy, cần tracing/timestamp có nguồn rõ và mức sai số được chấp nhận.

## 4. Đồng hồ của client và server không tuyệt đối giống nhau

Client có thể là trình duyệt, điện thoại, máy POS, bộ cảm biến, một server đối tác hoặc một batch job. Mỗi nguồn có **đồng hồ riêng**, có thể bị chỉnh tay, lệch múi giờ, mất đồng bộ hoặc sai cấu hình.

| Nguồn lệch | Ví dụ | Rủi ro |
| --- | --- | --- |
| Đồng hồ thiết bị bị chỉnh tay | Người dùng đặt điện thoại sớm 15 phút. | Event từ “tương lai” so với server. |
| NTP hoặc dịch vụ đồng bộ gặp sự cố | Server A nhanh hơn server B 2 giây. | Nhầm thứ tự event; duration âm giữa hai node. |
| Ứng dụng offline nhiều giờ | Event xảy ra 09:00 nhưng gửi 14:00. | Server nhận muộn; thống kê theo ngày giờ nhận bị lệch. |
| Chuyển vùng hoặc đổi múi giờ | Một đơn được tạo ở Hà Nội, xử lý ở London. | Lọc/sắp xếp sai nếu lưu giờ địa phương không kèm offset. |
| DST ở nơi có giờ mùa hè | Một mốc `02:30` có thể không tồn tại hoặc lặp hai lần. | Lịch hẹn và hạn nghiệp vụ bị lệch. |
| Thư viện serialize khác nhau | Client gửi epoch giây, backend hiểu epoch mili-giây. | Lệch hàng chục nghìn năm. |
| Độ chính xác khác nhau | App gửi tới giây, DB lưu tới microsecond. | So sánh equality, update version hoặc pagination sai. |

NTP và dịch vụ đồng bộ thời gian giúp hạn chế sai lệch, nhưng **không biến mọi timestamp thành một trật tự toàn cục tuyệt đối**. Khi hệ thống phân tán cần thứ tự nghiệp vụ mạnh, hãy bổ sung **version, sequence, causal ID hoặc transaction order** thay vì chỉ dựa vào `createdAt`.

### 4.1. Server timestamp cũng cần định nghĩa điểm ghi

“Do server ghi nhận” không có nghĩa mọi hệ thống đều đặt field ở cùng thời điểm:

- Gateway nhận request lúc 08:32:03, nhưng API worker thấy request lúc 08:32:04.
- Ứng dụng tạo object `createdAt` trước khi ghi database; transaction commit lúc 08:32:05.
- Trong một số database, hàm thời gian có thể được đánh giá theo **đầu transaction**, theo statement hoặc theo đồng hồ thực tùy hệ quản trị và hàm sử dụng.
- Một event được ghi vào outbox tại commit, nhưng relay công bố lên broker sau đó hàng chục giây.

Vì vậy, nếu hợp đồng nói `acceptedAt` là thời điểm **server đã ghi nhận yêu cầu bền vững**, code không được chỉ gán thời điểm lúc request vừa tới rồi trả `202` trước khi lưu bất kỳ dữ liệu nào. Nếu hợp đồng chỉ nói `receivedAt` là **thời điểm gateway quan sát request**, nó không thể được diễn giải thành thời điểm database đã commit.

## 5. Biểu diễn thời gian: RFC 3339, offset, UTC và múi giờ

Định dạng chỉ trả lời câu hỏi **viết thời gian như thế nào**. Ngữ nghĩa field vẫn phải được giải thích riêng.

### 5.1. Timestamp có offset

Đối với một mốc thời gian cụ thể (*instant*), API JSON thường dùng chuỗi tương thích **RFC 3339**, ví dụ:

```json
{
  "clientOccurredAt": "2026-11-27T15:20:00+07:00",
  "serverReceivedAt": "2026-11-27T08:32:03Z"
}
```

Ở đây:

- `T` phân cách ngày và giờ;
- `+07:00` là độ lệch thời gian so với UTC trong chuỗi;
- `Z` biểu thị UTC offset 0;
- `2026-11-27T15:20:00+07:00` tương ứng `2026-11-27T08:20:00Z`.

**Lưu ý:** `+07:00` là **offset**, không phải định danh múi giờ IANA như `Asia/Ho_Chi_Minh`. Với sự kiện lịch trong tương lai, một offset hiện tại không tự mô tả quy tắc thay đổi giờ theo mùa tại mọi địa điểm.

### 5.2. Timestamp không offset dễ gây nhập nhằng

```json
{"occurredAt":"2026-11-27T15:20:00"}
```

Đây có thể là giờ địa phương của thiết bị, giờ server hoặc một giá trị “naive”. Nếu API cần biểu diễn một **instant toàn cục**, không nên chấp nhận chuỗi thiếu thông tin timezone/offset mà không có quy tắc quy đổi tường minh. Không tự suy giờ của client từ IP, ngôn ngữ trình duyệt hay vị trí server.

Khi nghiệp vụ là “mở cửa 09:00 mỗi ngày ở Hà Nội”, nó là **thời gian lịch theo vùng**, không đơn thuần là một instant bất biến. Mô hình thích hợp có thể lưu:

```json
{
  "localTime": "09:00",
  "timeZone": "Asia/Ho_Chi_Minh"
}
```

Với các vùng có DST, cần lưu vùng IANA và chính sách xử lý thời điểm **không tồn tại/trùng lặp** khi tính lịch trong tương lai. Không nên chuyển mọi lịch lặp thành một UTC timestamp duy nhất rồi xem đó là toàn bộ quy tắc lịch.

### 5.3. Epoch giây và mili-giây

Một số API dùng số nguyên Unix timestamp:

```json
{
  "epochSeconds": 1795767600,
  "epochMilliseconds": 1795767600000
}
```

Hai giá trị ở đây minh họa **cùng một mốc tính theo đơn vị khác nhau**. Chúng không có timezone đi kèm vì epoch định nghĩa gốc thời gian; client phải biết rõ đơn vị. Không dùng tên `timestamp` mà thiếu quy định seconds, milliseconds hay microseconds.

Đối với JSON/JavaScript, chú ý giới hạn độ chính xác của Number khi xử lý số nguyên rất lớn, đặc biệt nếu dữ liệu sử dụng microseconds hoặc nanoseconds kể từ epoch. Với độ chính xác cao, API có thể chọn chuỗi RFC 3339 có phần thập phân hoặc kiểu biểu diễn khác được đặc tả rõ.

### 5.4. Precision và so sánh

```text
2026-11-27T08:32:03Z
2026-11-27T08:32:03.123Z
2026-11-27T08:32:03.123456Z
```

Độ chính xác của **chuỗi hiển thị**, **đồng hồ đo**, **hệ quản trị lưu trữ** và **business event** có thể khác nhau. Nếu consumer so sánh bằng chuỗi, hai biểu diễn cùng instant nhưng khác offset hoặc chữ số lẻ có thể không bằng nhau. Hãy parse thành kiểu instant phù hợp rồi so sánh theo mốc thời gian; khi cần pagination ổn định, bổ sung ID hoặc sequence để giải quyết timestamp trùng nhau.

## 6. API contract: tiếp nhận sự kiện từ client offline

Giả sử một ứng dụng giao hàng cần gửi sự kiện “giao hàng hoàn tất”. **Client được phép khai báo thời điểm quan sát, nhưng không có quyền tự chọn thời điểm server nhận hoặc ghi vào audit trail**.

### 6.1. Request

```http
POST /v1/delivery-events HTTP/1.1
Host: deliveries.example.org
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: device-17-event-57

{
  "eventId": "evt-mobile-57",
  "deliveryId": "DEL-1042",
  "eventType": "DELIVERED",
  "clientOccurredAt": "2026-11-27T15:20:00+07:00",
  "deviceId": "device-17",
  "source": "mobile-offline"
}
```

`clientOccurredAt` là một **lời khai có nguồn**. `eventId` có thể giúp phát hiện cùng một sự kiện gửi lại; `Idempotency-Key` có phạm vi và TTL theo contract để chống lặp thao tác HTTP. Hai định danh có thể tương quan nhưng không mặc nhiên đồng nghĩa. `deviceId` từ payload cần được **ràng buộc với danh tính đã xác thực**, không tự coi là bằng chứng thiết bị thật.

### 6.2. Response sau khi server đã tiếp nhận theo cam kết

```http
HTTP/1.1 202 Accepted
Location: /v1/delivery-events/EV-873
Content-Type: application/json

{
  "id": "EV-873",
  "eventId": "evt-mobile-57",
  "clientOccurredAt": "2026-11-27T15:20:00+07:00",
  "serverReceivedAt": "2026-11-27T08:32:03Z",
  "acceptedAt": "2026-11-27T08:32:04Z",
  "status": "queued"
}
```

Đây là **mẫu thiết kế**, không phải định dạng bắt buộc của HTTP. `202 Accepted` có nghĩa request được tiếp nhận để xử lý nhưng công việc có thể còn thất bại sau đó. Nếu API cam kết sự kiện đã được lưu bền vững trước `202`, cần triển khai phù hợp (ví dụ lưu job record/outbox an toàn). `Location` ở đây là quy ước trỏ tới resource theo dõi, không phải một dấu hiệu HTTP tự động xác nhận xử lý xong.

### 6.3. Tài nguyên sau khi xử lý

```http
GET /v1/delivery-events/EV-873 HTTP/1.1
Host: deliveries.example.org
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "EV-873",
  "deliveryId": "DEL-1042",
  "clientOccurredAt": "2026-11-27T15:20:00+07:00",
  "serverReceivedAt": "2026-11-27T08:32:03Z",
  "acceptedAt": "2026-11-27T08:32:04Z",
  "processedAt": "2026-11-27T08:32:06Z",
  "status": "completed"
}
```

HTTP `200` ở GET chỉ nói **việc đọc resource thành công**; field `status` nói về xử lý nghiệp vụ. Khi job `failed`, API vẫn có thể trả `200` cùng `"status":"failed"` trong tài nguyên job để client biết kết quả cuối.

## 7. Ai có quyền ghi từng timestamp?

Một API có thể cần các field do client gửi, nhưng **không nên cho client cập nhật những field server quản lý** nếu hợp đồng không định nghĩa một thao tác sửa có kiểm toán.

| Field | Ai có quyền cung cấp | Ghi chú |
| --- | --- | --- |
| `clientOccurredAt` | Client được ủy quyền gửi event | Validate cú pháp, phạm vi thời gian; đánh dấu nguồn và mức tin cậy. |
| `clientSentAt` | Client | Metadata chẩn đoán, không coi là một server timestamp. |
| `serverReceivedAt` | Server tại boundary được định nghĩa | Không lấy từ request body và cho phép client override. |
| `acceptedAt` | Hệ thống tiếp nhận | Tương ứng điểm chấp nhận đã cam kết, có thể sau bước lưu bền vững. |
| `createdAt`/`updatedAt` | Chủ sở hữu resource hoặc hệ thống dữ liệu | Cần định nghĩa lúc cấp giá trị và quyền sửa. |
| `processedAt` | Thành phần xử lý | Chỉ có khi trạng thái xử lý tương ứng được ghi nhận. |
| `effectiveAt` | Chính sách nghiệp vụ hoặc bên có thẩm quyền | Có thể cho nhập có kiểm soát, không tự động tin đồng hồ client. |

### 7.1. Tránh mass assignment

Ví dụ payload không nên cho client tự ý gửi:

```json
{
  "deliveryId": "DEL-1042",
  "status": "DELIVERED",
  "serverReceivedAt": "2020-01-01T00:00:00Z",
  "processedAt": "2020-01-01T00:00:01Z"
}
```

Nếu DTO ORM/map trực tiếp mọi field vào database, client có thể giả mạo lịch sử xử lý hoặc vượt kiểm soát. Phải **tách request DTO và resource/audit model**, gán các trường server-owned tại nơi đáng tin cậy và từ chối hoặc bỏ qua field không thuộc contract theo chính sách rõ ràng. Nếu yêu cầu độ an toàn cao, **từ chối field bị cấm** thường giúp phát hiện client sai hợp đồng thay vì âm thầm bỏ qua.

### 7.2. Clock của server không bảo đảm nguồn sự thật nghiệp vụ

Đối với giao dịch thanh toán, thời điểm cổng thanh toán xác nhận capture có thể là **nguồn có thẩm quyền về sự kiện tài chính**. Server cửa hàng chỉ biết lúc nhận webhook; hai giá trị cần lưu riêng:

```json
{
  "paymentId": "PAY-918",
  "providerCapturedAt": "2026-11-27T08:10:12Z",
  "webhookReceivedAt": "2026-11-27T08:10:17Z",
  "reconciledAt": "2026-11-27T08:11:00Z"
}
```

`providerCapturedAt` do **hệ thống thanh toán có thẩm quyền khai báo**, không đơn thuần từ thiết bị người dùng; server vẫn phải xác minh tính xác thực/chữ ký webhook và đối soát. Tên “client” và “server” chỉ vai trò trong từng request; một server đối tác có thể là client HTTP nhưng vẫn là **nguồn dữ liệu nghiệp vụ đáng tin hơn** cho loại sự kiện mình sở hữu.

## 8. Validation: timestamp hợp lệ cú pháp chưa chắc hợp lệ nghiệp vụ

Chấp nhận chuỗi parse được thành thời gian chỉ là bước đầu. API phải cân nhắc **lệch đồng hồ, sự kiện trễ, sự kiện tương lai, quy tắc nghiệp vụ và rủi ro giả mạo**.

### 8.1. Những bước kiểm tra nên cân nhắc

1. **Schema/format**: có phải chuỗi thời gian theo RFC 3339 hay định dạng được công bố không? Có offset/UTC nếu trường là instant không?
2. **Khoảng giá trị**: hệ thống có xử lý được ngày quá xa trong quá khứ hoặc tương lai không? Giới hạn không nên chỉ dựa trên khả năng parser.
3. **Future skew allowance**: cho phép sai lệch đồng hồ trong phạm vi nghiệp vụ. Nếu tương lai quá xa, từ chối, cảnh báo hoặc đưa vào kiểm tra thủ công theo policy.
4. **Late arrival**: sự kiện đến muộn có hợp lệ không? Ứng dụng offline thường cần chấp nhận event cũ trong một khoảng hoặc xử lý riêng.
5. **Ngữ cảnh thời gian**: event xảy ra trước khi đơn được tạo, sau khi đã hủy, hay ngoài ca làm việc? Có ngoại lệ hợp pháp cần ghi nhận không?
6. **Quyền và nguồn**: ai được ghi timestamp, có chứng cứ nguồn phát hay chỉ là tự khai? Đồng hồ client không thể tự thay chứng cứ nghiệp vụ.
7. **Idempotency và thứ tự**: event đã từng đến chưa, là bản đính chính hay một sự kiện mới? Chỉ timestamp không đủ xác định trùng.

Ví dụ policy **chỉ để minh họa**:

```text
Nếu clientOccurredAt > serverReceivedAt + 10 phút:
  -> đánh dấu clock_skew_suspected hoặc từ chối theo loại nghiệp vụ

Nếu serverReceivedAt - clientOccurredAt > 7 ngày:
  -> đưa vào quy trình late_event_review hoặc xử lý theo chính sách offline
```

Ngưỡng **10 phút và 7 ngày không phải chuẩn HTTP hay khuyến nghị phổ quát**; phải xuất phát từ yêu cầu nghiệp vụ, đặc tính thiết bị, mức tin cậy nguồn và quy định lưu trữ. Với dữ liệu y tế, giao dịch tài chính, pháp lý hoặc kiểm toán, cách xử lý có thể nghiêm ngặt hơn.

### 8.2. Đừng tự sửa mọi timestamp “bất hợp lý” thành now

Nếu thấy `clientOccurredAt` chậm 3 ngày, tự gán bằng `serverReceivedAt` sẽ mất thông tin gốc và khiến dữ liệu trông như đúng. Một phương án an toàn hơn khi policy cho phép:

```json
{
  "clientOccurredAt": "2026-11-24T10:00:00Z",
  "serverReceivedAt": "2026-11-27T08:32:03Z",
  "timeQuality": "late-arrival",
  "validationWarnings": ["OCCURRED_AT_OLDER_THAN_EXPECTED"]
}
```

Giữ nguyên dữ liệu nguồn và **ghi rõ cảnh báo** có lợi cho đối soát và điều tra. Với nguồn không được phép sửa lịch sử, server nên từ chối yêu cầu hoặc yêu cầu thao tác chỉnh sửa riêng thay vì sửa một cách vô hình.

## 9. Offline, gửi lại và thời gian của từng lần thử

Một sự kiện có thể được gửi nhiều lần do mất mạng. Nên phân biệt:

- **`clientOccurredAt`**: thời điểm sự kiện được khai báo; nên ổn định qua các lần retry của **cùng sự kiện**.
- **`clientSentAt`**: mỗi lần thử gửi có thể khác nhau; nếu dùng cho telemetry nên có `attemptId` để nhận diện lần thử.
- **`serverReceivedAt`**: nếu muốn mô tả mỗi request mạng thực sự đến, mỗi lần nhận có thể có một mốc mới.
- **`acceptedAt`** của **business event/resource duy nhất**: có thể giữ mốc của lần đầu được chấp nhận thành công, nếu hợp đồng định nghĩa vậy.
- **`processedAt`**: khi xử lý nghiệp vụ hoàn tất; cần định nghĩa có được ghi đè khi replay hoặc reprocess không.

Ví dụ:

```mermaid
sequenceDiagram
    participant C as Client
    participant API as API
    participant DB as Store
    C->>API: POST eventId=E-57, occurredAt=T0, key=K
    API->>DB: Ghi sự kiện E-57 + acceptedAt=T1
    DB-->>API: Commit
    API--xC: Response bị mất
    Note over C: Thử lại cùng eventId/key
    C->>API: POST eventId=E-57, occurredAt=T0, key=K
    API->>DB: Tra E-57 / K
    DB-->>API: Event đã được ghi nhận
    API-->>C: Trả resource và acceptedAt=T1 theo contract
```

Nếu thiết kế để `createdAt` hoặc `acceptedAt` tự thay đổi mỗi lần retry, consumer có thể tưởng event mới đã xảy ra và làm sai báo cáo. Tuy nhiên cũng không nên gán `serverReceivedAt` của **request retry** thành thời điểm nhận đầu tiên nếu field được định nghĩa là thời gian mỗi HTTP attempt. Có thể lưu riêng **`firstReceivedAt`**, **`lastReceivedAt`** và `attemptCount` cho mục đích vận hành.

### 9.1. ID, timestamp và uniqueness là ba vấn đề khác nhau

Hai sự kiện có thể xảy ra cùng mili-giây; một sự kiện có thể gửi lại sau nhiều giờ. Vì vậy, **không dùng timestamp đơn lẻ như unique identifier**. Sử dụng `eventId`, `businessOperationId`, idempotency key hoặc composite key có phạm vi được định nghĩa và ràng buộc trong lưu trữ.

## 10. Sự kiện đến trễ, sai thứ tự và đồng bộ dữ liệu

Hệ thống nhận các thay đổi tồn kho hoặc trạng thái đơn từ nhiều nguồn:

```text
08:10Z  OrderCreated(orderId=O-1, version=1)
08:11Z  OrderPaid(orderId=O-1, version=2)
08:12Z  OrderCancelled(orderId=O-1, version=3)
```

Do mạng, queue hoặc retry, consumer có thể nhận **version 3 trước version 2**. Nếu chỉ dùng thời điểm nhận để cập nhật trạng thái, đơn có thể bị chuyển ngược sang `paid` sau khi đã bị hủy. Nếu chỉ dùng `clientOccurredAt`, đồng hồ nguồn sai cũng có thể dẫn đến thứ tự sai.

Các giải pháp phụ thuộc yêu cầu:

- **Aggregate version/sequence:** mỗi sự kiện mang số phiên bản của cùng một thực thể, dùng để chặn event cũ hoặc phát hiện khoảng trống.
- **Ordering key/partition theo resource ID:** tận dụng bảo đảm thứ tự trong phạm vi mà broker thực sự hỗ trợ.
- **Deduplication theo event ID:** xử lý message được giao lặp mà không nhân đôi side effect.
- **Reconciliation/snapshot:** truy vấn trạng thái có thẩm quyền khi event đến trễ, thiếu hoặc sai thứ tự.
- **Quy tắc conflict:** chỉ dùng “last write wins” theo timestamp khi độ tin cậy và ý nghĩa của clock cho phép; thường không phù hợp với chuyển trạng thái nghiệp vụ quan trọng.

### 10.1. Event time khác processing time trong analytics

Trong stream processing, *event time* là thời điểm sự kiện được cho là đã xảy ra ở nguồn, còn *processing time* là thời gian hệ thống xử lý record. Báo cáo “số đơn phát sinh từ 15:00 đến 16:00” có thể:

- Dùng `clientOccurredAt` để gắn sự kiện vào khung giờ **thực tế được khai báo**.
- Dùng `serverReceivedAt` để đo **lưu lượng được nhận** và lag.
- Dùng `processedAt` để đo **thời gian xử lý**.

Với sự kiện offline, số liệu theo event time có thể được **bổ sung sau khi cửa sổ thời gian đã qua**. Khái niệm *watermark* hoặc *allowed lateness* có thể hỗ trợ hệ thống stream xác định cách xử lý dữ liệu đến muộn. Các khái niệm này phụ thuộc công nghệ/phần mềm phân tích, không phải một tính năng có sẵn của mọi HTTP API.

### 10.2. “Đến sau” không đồng nghĩa “xảy ra sau”

Một nguyên tắc quan trọng:

> **Receive order, event occurrence order và business authorization order là ba thứ có thể khác nhau.**

Nếu không có bộ đếm sequence, version hoặc quy tắc nghiệp vụ bổ sung, timestamp từ các máy khác nhau thường không đủ để khôi phục thứ tự nhân quả một cách chắc chắn.

## 11. `createdAt`, `updatedAt` và lịch sử thay đổi

Một resource có thể có:

```json
{
  "id": "ORD-1042",
  "createdAt": "2026-11-27T08:00:00Z",
  "updatedAt": "2026-11-27T08:20:00Z",
  "status": "paid"
}
```

Hãy công bố:

- `createdAt` là thời điểm **tạo resource** hay **thời điểm transaction tạo commit**? Nếu là thời điểm nhận request, tên cần thể hiện điều đó.
- `updatedAt` được đổi với mọi lần ghi database, chỉ khi thay đổi nghiệp vụ, hay khi một số field được sửa?
- Một retry idempotent không thay đổi resource có được cập nhật `updatedAt` không?
- Một background job sửa tài nguyên có tăng version và `updatedAt` không?
- Có lưu lịch sử các lần đổi trạng thái riêng thay vì chỉ giữ mốc cập nhật mới nhất không?

### 11.1. Lý do không chỉ dựa vào `updatedAt` để đồng bộ

Giả sử nhiều bản ghi có cùng `updatedAt` đến mili-giây. Client dùng `GET /orders?updatedAfter=08:20:00Z` với so sánh **lớn hơn nghiêm ngặt** có thể bỏ sót record thứ hai có đúng timestamp bằng checkpoint. Nếu dùng **lớn hơn hoặc bằng**, có thể đọc lặp.

Giải pháp:

1. Dùng **cursor ổn định** (hoặc tuple `(updatedAt, id)` có thứ tự xác định) và cơ chế pagination phù hợp.
2. Xác định rõ so sánh `>` hay `>=`, precision và timestamp timezone.
3. Xử lý event/record lặp theo ID.
4. Cân nhắc change feed, sequence hoặc version thay cho việc quét `updatedAt` nếu yêu cầu không bỏ sót thay đổi nghiêm ngặt.

Tương tự, `updatedAt` không phải chứng cứ đủ cho lịch sử audit: nó chỉ thể hiện **mốc cuối**. Với giao dịch quan trọng, có thể cần audit log append-only chứa ai thay đổi, trước/sau, lý do và dấu thời gian ghi nhận bởi nguồn đáng tin cậy.

## 12. Thời gian hiệu lực và thời gian ghi nhận là hai trục khác nhau

Trong nghiệp vụ tài chính, giá và hợp đồng, có thể cần phân biệt:

- **Valid/effective time:** khi sự kiện, mức giá hoặc quy tắc **có hiệu lực theo nghiệp vụ**.
- **Transaction/recorded time:** khi hệ thống **ghi nhận biết về thông tin đó**.

Ví dụ: ngày 27/11, nhân viên nhập một quyết định điều chỉnh giá **có hiệu lực từ 25/11**:

```json
{
  "productId": "SKU-01",
  "newPrice": 175000,
  "currency": "VND",
  "effectiveAt": "2026-11-25T00:00:00+07:00",
  "recordedAt": "2026-11-27T09:00:00Z",
  "recordedBy": "authorized-pricing-system"
}
```

Không thể thay `recordedAt` bằng `effectiveAt`: hệ thống chỉ nhận được quyết định vào 27/11 dù quy tắc có hiệu lực từ 25/11. Trong mô hình bitemporal, hai trục này hỗ trợ câu hỏi:

- “Theo thông tin **hiện biết**, mức giá có hiệu lực lúc 26/11 là bao nhiêu?”
- “Vào ngày 26/11, hệ thống **đã biết** mức giá nào?”

Thiết kế này phức tạp hơn bảng có một cột `timestamp`, nhưng cần thiết khi chỉnh sửa hồi tố, đối soát hoặc kiểm toán. Các yêu cầu hồi tố phải có **quyền và log bất biến**; không được cho client tùy ý đặt `effectiveAt` trong quá khứ để vượt quy tắc nghiệp vụ.

## 13. Bảo mật và bằng chứng: timestamp không tự chứng minh sự thật

Một chuỗi thời gian gửi qua JSON không phải bằng chứng đã xảy ra đúng mốc đó. Client có thể:

- Chỉnh đồng hồ hoặc ứng dụng để khai báo một giờ khác.
- Gửi lại request cũ hoặc thay payload.
- Sửa `clientOccurredAt` để né hạn chót, quy tắc hoàn tiền hay quota.
- Giả mạo thiết bị nếu server tin `deviceId` trong body mà không kiểm chứng.

Vì vậy:

1. **Xác thực nguồn:** API kiểm tra token/chữ ký/mTLS theo chính sách; không tin danh tính chỉ vì chuỗi trong payload.
2. **Phân quyền nghiệp vụ:** người dùng có được khai báo/sửa thời điểm giao hàng, chấm công, thanh toán hoặc ngày hiệu lực không?
3. **Bảo vệ tính toàn vẹn:** nếu dùng chữ ký payload, bảo đảm timestamp nằm trong nội dung được ký khi cần; chữ ký xác nhận **ai ký dữ liệu**, không xác nhận đồng hồ của người ký luôn đúng.
4. **Chống replay:** token/nonce/event ID hoặc idempotency theo scope và TTL phù hợp; chữ ký hợp lệ không có nghĩa message chưa từng được xử lý.
5. **Audit trail:** giữ mốc server ghi nhận và lịch sử chỉnh sửa, không ghi đè im lặng dữ liệu gốc.
6. **Riêng tư:** timestamp chính xác kết hợp vị trí, device ID và lịch hoạt động có thể tiết lộ hành vi cá nhân; giới hạn thu thập, retention và quyền đọc.

### 13.1. Timestamp trong chữ ký webhook và thời hạn token

Một hệ thống webhook có thể ký body kèm timestamp và yêu cầu receiver kiểm tra chênh lệch không quá một ngưỡng. Timestamps ở đây phục vụ **giảm rủi ro replay**, không phải thời điểm nghiệp vụ chắc chắn đã xảy ra. Receiver cần phân biệt **timestamp dùng để xác minh request vừa được gửi** với `event.occurredAt` nằm trong payload.

Nếu server và client quá lệch giờ, request có thể bị từ chối dù nội dung đúng. Chính sách cần có clock synchronization, tolerance hợp lý và quy trình vận hành, **không** giải quyết bằng việc vô hiệu toàn bộ kiểm tra thời gian.

## 14. Hiệu năng, SLA và quan sát theo đúng timestamp

Hãy lựa chọn timestamp **đúng mục đích của chỉ số**:

| Chỉ số | Mốc thường cần | Cảnh báo diễn giải |
| --- | --- | --- |
| Độ trễ từ lúc event được khai báo đến khi server nhận | `serverReceivedAt - clientOccurredAt` | Chịu ảnh hưởng đồng hồ client và offline; không phải network RTT. |
| Thời gian xử lý sau tiếp nhận | `processedAt - acceptedAt` | Cần biết hai timestamp đo theo clock nào và mức skew. |
| Thời gian nằm trong queue | `dequeuedAt - enqueuedAt` | Queue có thể replay/retry; định nghĩa có tính các lần thử không? |
| Thời điểm sự kiện trong báo cáo nghiệp vụ | `clientOccurredAt` hoặc thời gian có thẩm quyền khác | Có thể là tự khai, cần chất lượng dữ liệu. |
| Độ mới dữ liệu được công bố | Mốc cập nhật có thẩm quyền so với thời điểm đọc | Không thể chỉ dựa vào việc response HTTP vừa được gửi. |
| SLA xử lý request | Mốc bắt đầu/hoàn tất **theo hợp đồng SLA** | Không dùng timestamp client nếu SLA bắt đầu khi server chấp nhận. |

Trong tracing phân tán, mỗi span có thời gian tại node tạo span; nhiều node lệch clock có thể làm khoảng thời gian nhìn thấy khó hiểu. Sử dụng correlation ID, đồng bộ đồng hồ, đo duration bằng monotonic clock trong process và theo dõi skew/queue lag giúp chẩn đoán tốt hơn.

**Thực hành vận hành:** đặt cảnh báo cho trường hợp `clientOccurredAt` vượt xa `serverReceivedAt` (future skew), ingestion delay tăng mạnh, event quá trễ, hoặc `processedAt` xuất hiện trước `acceptedAt` ngoài mức sai số đã chấp nhận. Điều tra nguồn trước khi kết luận event giả mạo hoặc hệ thống bị lỗi.

## 15. Mô tả contract thời gian bằng OpenAPI 3.1

OpenAPI có thể mô tả field timestamp bằng schema, nhưng **mô tả kiểu dữ liệu không thay thế mô tả nguồn gốc và ý nghĩa**.

```yaml
openapi: 3.1.0
info:
  title: Delivery Events API
  version: 1.0.0
servers:
  - url: https://deliveries.example.org/v1
paths:
  /delivery-events:
    post:
      summary: Tiếp nhận sự kiện giao hàng
      description: >
        clientOccurredAt là thời điểm client khai báo sự kiện xảy ra.
        Server tự ghi nhận serverReceivedAt và acceptedAt.
        Cùng một eventId không tạo thêm event mới khi retry
        trong phạm vi hợp đồng chống trùng đã công bố.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/DeliveryEventInput"
      responses:
        "202":
          description: Đã tiếp nhận sự kiện để xử lý; chưa bảo đảm hoàn tất
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/DeliveryEventReceipt"
        "400":
          description: Sai định dạng thời gian hoặc dữ liệu không hợp lệ
        "409":
          description: Xung đột eventId hoặc trạng thái nghiệp vụ
components:
  schemas:
    DeliveryEventInput:
      type: object
      additionalProperties: false
      required: [eventId, deliveryId, eventType, clientOccurredAt]
      properties:
        eventId:
          type: string
        deliveryId:
          type: string
        eventType:
          type: string
          enum: [DELIVERED, DELIVERY_FAILED]
        clientOccurredAt:
          type: string
          format: date-time
          description: >
            RFC 3339 timestamp có offset; do client/nguồn gửi cung cấp.
            Có thể đến trễ; không phải thời điểm server nhận request.
    DeliveryEventReceipt:
      type: object
      required: [id, eventId, clientOccurredAt, serverReceivedAt, acceptedAt, status]
      properties:
        id:
          type: string
        eventId:
          type: string
        clientOccurredAt:
          type: string
          format: date-time
        serverReceivedAt:
          type: string
          format: date-time
          readOnly: true
        acceptedAt:
          type: string
          format: date-time
          readOnly: true
        status:
          type: string
          enum: [queued, processing, completed, failed]
```

`format: date-time` mô tả chuỗi thời gian theo quy ước RFC 3339 trong hệ sinh thái JSON Schema/OpenAPI. Các ràng buộc như “không tương lai quá 10 phút”, “được offline đến 7 ngày”, “mốc nào là commit” **không được tự kiểm tra đầy đủ chỉ bởi `format`**: phải nêu rõ trong `description`, nghiệp vụ và kiểm thử server. `readOnly: true` giúp mô tả server-owned fields trong schema và tooling, nhưng API vẫn phải thực thi **không chấp nhận client override**.

### 15.1. Ví dụ phản hồi lỗi thời gian

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://deliveries.example.org/problems/invalid-event-time",
  "title": "Thời điểm sự kiện không được chấp nhận",
  "status": 422,
  "code": "EVENT_TIME_OUT_OF_RANGE",
  "detail": "Thời điểm sự kiện vượt giới hạn nghiệp vụ đã công bố."
}
```

`code` là trường mở rộng riêng của API; HTTP status, problem `type` và policy thời gian cần nhất quán. Không tiết lộ đồng hồ máy chủ chính xác đến mức không cần thiết nếu điều đó ảnh hưởng chính sách bảo mật của ứng dụng.

## 16. Thực hành trên client và server: tránh chuyển đổi sai

### 16.1. Client gửi instant kèm offset hoặc UTC

Trong JavaScript, `Date.prototype.toISOString()` trả chuỗi UTC với `Z`:

```javascript
const occurredAt = new Date(); // Chỉ phản ánh đồng hồ thiết bị
const event = {
  eventId: "evt-mobile-57",
  deliveryId: "DEL-1042",
  eventType: "DELIVERED",
  clientOccurredAt: occurredAt.toISOString()
};
```

Ví dụ dùng cho một sự kiện do **thiết bị vừa quan sát**. Nếu client offline, hãy **lưu `occurredAt` ngay khi sự kiện xảy ra**, không khởi tạo `new Date()` một lần nữa lúc gửi lại vì sẽ làm mất event time. Nếu thời gian xuất phát từ người dùng nhập, validate rõ ngữ nghĩa và timezone của input trước khi chuyển thành instant.

### 16.2. Server không lấy thời gian do client khai làm createdAt

Pseudo-code ở tầng API:

```typescript
async function acceptDeliveryEvent(input: DeliveryEventInput, auth: AuthContext) {
  authorizeDelivery(auth, input.deliveryId);

  const occurred = parseRfc3339Instant(input.clientOccurredAt);
  validateBusinessTime(occurred, /* policy của sự kiện */);

  return database.transaction(async (tx) => {
    // Bảo đảm dedup theo (tenant, eventId), có unique constraint.
    const existing = await tx.findByTenantAndEventId(auth.tenantId, input.eventId);
    if (existing) return existing; // Không đổi acceptedAt của sự kiện gốc.

    const receivedAt = trustedServerClock.instant();
    const entity = await tx.insertDeliveryEvent({
      tenantId: auth.tenantId,
      eventId: input.eventId,
      deliveryId: input.deliveryId,
      clientOccurredAt: occurred,
      serverReceivedAt: receivedAt,
      acceptedAt: receivedAt, // Chỉ minh họa; chọn điểm đo theo contract thật.
      status: "queued"
    });
    await tx.insertOutboxEvent(entity.id);
    return entity;
  });
}
```

**Đây là pseudo-code giải thích, không phải triển khai production.** Có rủi ro race nếu hai transaction đều `find` chưa thấy sự kiện: cần **unique constraint + xử lý xung đột atomically**. Đặt `receivedAt` bên trong transaction như ví dụ cũng chỉ phản ánh thời điểm xử lý trong transaction, **không nhất thiết là lúc HTTP request vào gateway**; nếu contract định nghĩa khác, cần capture mốc ở đúng boundary rồi truyền có kiểm soát. Thêm outbox giúp giảm nguy cơ commit dữ liệu nhưng mất thông báo đến worker, nhưng relay/consumer vẫn có thể gặp duplicate và cần idempotency.

### 16.3. Kiểu dữ liệu thời gian trong database

- Chọn kiểu biểu diễn **instant/timezone-aware** phù hợp DB, tránh trộn timestamp không có timezone vào giá trị UTC mà không có quy tắc.
- Một số database lưu instant đã chuẩn hóa nhưng **không lưu lại tên múi giờ nguồn**; nếu cần tái hiện giờ địa phương, lưu riêng zone ID/offset gốc.
- Định nghĩa precision và độ tròn/cắt số lẻ; không giả định mọi hệ quản trị và driver bảo toàn nanosecond.
- Với lịch lặp, lưu **local date/time + IANA time zone + quy tắc DST**, không chỉ một `createdAt` UTC.
- Migration từ chuỗi/số thời gian cũ phải xác định nguồn đang là giây, mili-giây, UTC hay giờ địa phương trước khi convert.

## 17. Case study: số liệu giao hàng bị lệch theo ngày

### 17.1. Sự cố

Hệ thống tổng hợp mỗi ngày dùng:

```sql
SELECT date(server_received_at), count(*)
FROM delivery_events
GROUP BY date(server_received_at);
```

Một lượng lớn tài xế làm việc offline cuối ngày, sáng hôm sau mới đồng bộ. Báo cáo “số kiện **giao trong ngày**” ghi các kiện này vào ngày hôm sau, trong khi báo cáo “số sự kiện **nhận vào server trong ngày**” có thể vẫn đúng theo định nghĩa của nó.

### 17.2. Phân tích

Lỗi nằm ở **cách đặt câu hỏi và chọn timestamp**, không nhất thiết ở storage hay HTTP. Một tập dữ liệu cần hai loại thống kê:

1. **Số kiện được khai báo giao trong ngày địa phương**: dựa vào `clientOccurredAt`, chuyển sang lịch ngày theo timezone nghiệp vụ được xác định và xử lý event đến muộn.
2. **Số sự kiện hệ thống nhận trong ngày**: dựa vào `serverReceivedAt` và timezone báo cáo tương ứng.

Với số liệu có giá trị pháp lý/tài chính, cần thêm nguồn bằng chứng và kiểm tra độ tin cậy timestamp client; không thể coi thời điểm thiết bị tự khai là sự thật không cần đối soát.

### 17.3. Thiết kế lại

- Lưu cả `clientOccurredAt` và `serverReceivedAt`, không ghi đè.
- Gắn timezone báo cáo và mô tả rõ “ngày” là ngày ở vùng nào.
- Cho phép cập nhật số liệu event-time theo dữ liệu đến trễ (hoặc đánh dấu số liệu tạm).
- Đo ingestion delay, tỷ lệ client clock skew và số event bị đánh dấu nghi ngờ.
- Giữ event ID, thiết bị/nguồn đã xác thực, và lịch sử chỉnh sửa để đối soát.
- Phân biệt chỉ số vận hành của API với chỉ số nghiệp vụ trong dashboard.

**Kết quả mong muốn:** báo cáo không còn lẫn “được giao trong ngày” với “được đồng bộ trong ngày”, đồng thời vẫn minh bạch về chất lượng timestamp phía client.

## 18. Bài tập vận dụng

**Bài 1 — Hai timestamp.** Client ghi `clientOccurredAt=2026-11-27T15:20:00+07:00`; server nhận lúc `2026-11-27T08:32:03Z`. Hai mốc có cùng thời điểm không? Khoảng cách theo dữ liệu hiện có là bao nhiêu?

**Bài 2 — Không có mạng.** Nhân viên kiểm kho quét hàng lúc 09:00 nhưng upload lúc 13:00. Nếu báo cáo cần số lượt quét theo giờ làm việc, nên chọn timestamp nào? Có cần lưu thời điểm server nhận không?

**Bài 3 — Gian lận deadline.** Một app gửi request hoàn tiền kèm `requestedAt` do thiết bị tự đặt trước thời hạn, trong khi server nhận sau hạn. Có nên tin `requestedAt` để cho phép hoàn tiền không? Đề xuất quy tắc.

**Bài 4 — Chênh lệch giờ.** `clientOccurredAt=2026-11-27T09:00:00Z` nhưng `serverReceivedAt=2026-11-27T08:55:00Z`. Các khả năng giải thích? Nên xử lý thế nào?

**Bài 5 — Duplicate event.** Một event được gửi hai lần do response `202` bị mất. Có nên cập nhật `acceptedAt` sang thời điểm nhận request thứ hai không? Làm sao biết đó là event cũ?

**Bài 6 — Thứ tự event.** Consumer nhận `OrderCancelled(version=3)` trước `OrderPaid(version=2)`. Dựa vào thời điểm nhận để update trạng thái có an toàn không? Cần thêm trường gì?

**Bài 7 — Sai định dạng.** Một service gửi `"2026-11-27T15:20:00"` và một service khác gửi `1795767600000`, cùng đặt tên field là `timestamp`. Những rủi ro gì xảy ra? Định nghĩa hợp đồng sửa thế nào?

**Bài 8 — Trường chỉ server ghi.** API nhận payload `{"clientOccurredAt":"...","serverReceivedAt":"2020-01-01T00:00:00Z"}`. Provider nên làm gì với field `serverReceivedAt` không thuộc request schema?

**Bài 9 — `updatedAt` để đồng bộ.** Hai bản ghi thay đổi trong cùng một mili-giây, client chỉ lấy các bản ghi có `updatedAt > lastCheckpoint`. Có nguy cơ bỏ sót không? Cách tránh?

**Bài 10 — Mô hình bitemporal.** Một mức giá được nhập ngày 27/11 nhưng được áp dụng từ 25/11. Hai timestamp cần lưu là gì? Chúng trả lời hai câu hỏi khác nhau ra sao?

<details>
<summary>Gợi ý đáp án</summary>

1. Không. 15:20+07 tương đương 08:20Z. Server nhận lúc 08:32:03Z, chênh lệch theo dữ liệu là 12 phút 3 giây; không mặc định đây là độ trễ mạng vì đồng hồ client có thể lệch và client có thể offline.
2. Dùng thời điểm quét do thiết bị ghi nhận để phân nhóm nghiệp vụ, kèm kiểm tra nguồn/clock và khả năng dữ liệu đến muộn. Vẫn lưu server received time cho ingestion SLA và đối soát.
3. Không tin tự động. Deadline nên dựa trên thời điểm ghi nhận bởi hệ thống có thẩm quyền hoặc quy tắc bằng chứng cụ thể; client time chỉ là khai báo, có thể xem xét có kiểm soát theo chính sách.
4. Có thể do clock client nhanh, server chậm, data future-dated có chủ đích hoặc nguồn sai. Validate với tolerance đã công bố; giữ timestamp gốc, đánh dấu nghi ngờ hoặc từ chối nếu vượt policy.
5. `acceptedAt` của event duy nhất nên ổn định theo hợp đồng lần đầu chấp nhận; mỗi HTTP attempt có thể có `receivedAt` riêng. Dedup theo `eventId`/idempotency key với scope, unique constraint và xử lý race.
6. Không. Cần aggregate version/sequence, xử lý khoảng trống, dedup và logic trạng thái nghiệp vụ; timestamp nhận không bảo đảm thứ tự xảy ra.
7. Chuỗi đầu thiếu offset; số nguyên không nêu đơn vị, dễ lệch timezone và giây/mili-giây. Dùng tên field có ngữ nghĩa, chuẩn RFC 3339 với offset/UTC hoặc epoch có đơn vị được công bố; validate schema.
8. Server không cho client override server-owned fields; nên từ chối field bị cấm nếu contract chọn strict validation hoặc bỏ qua theo policy minh bạch, sau đó tự gán thời điểm tại boundary tin cậy.
9. Có. Nếu checkpoint dùng điều kiện `>` theo timestamp có precision hữu hạn, record trùng timestamp có thể bị bỏ sót. Dùng cursor ổn định, tuple `(updatedAt,id)`, version hoặc change feed phù hợp, và dedup theo ID.
10. `effectiveAt`/valid time là lúc giá được quy định có hiệu lực (25/11); `recordedAt`/transaction time là lúc hệ thống ghi nhận quyết định (27/11). Nhờ đó phân biệt “giá có hiệu lực ngày 26/11 theo hiểu biết hiện tại” với “hệ thống đã biết giá nào vào 26/11”.

</details>

## 19. Checklist thiết kế field thời gian

1. **Tên và nghĩa:** field biểu thị sự kiện xảy ra, request được gửi, server nhận, transaction ghi, xử lý hoàn tất, hay thời gian có hiệu lực?
2. **Nguồn gốc:** client, thiết bị, server, gateway, database hay hệ thống đối tác có thẩm quyền cấp timestamp?
3. **Tin cậy:** timestamp này tự khai, có chữ ký, có chứng cứ độc lập hay là một server-recorded observation?
4. **Format:** dùng RFC 3339 với offset/UTC cho instant, hay date/local time + timezone cho lịch; có ghi đơn vị nếu dùng epoch không?
5. **Precision:** seconds, milliseconds, microseconds; serialize, database và driver có bảo toàn độ chính xác không?
6. **Thiếu dữ liệu:** field vắng mặt, `null`, estimated time hoặc thời điểm không rõ được biểu diễn ra sao?
7. **Validation:** giới hạn tương lai/quá khứ, clock skew, late arrival, DST, quyền sửa và policy lỗi được công bố?
8. **Retry:** timestamp sự kiện nào phải ổn định qua các lần gửi lại, timestamp attempt nào thay đổi; dedup theo key gì?
9. **Ordering:** có cần event version, sequence, causal ID, watermark hoặc reconciliation không?
10. **Audit và bảo mật:** server-owned fields có được bảo vệ khỏi mass assignment, ghi đè hoặc backdate trái phép không?
11. **Tích hợp:** event time và processing time có được dùng đúng cho báo cáo, SLA, cache và kiểm toán không?
12. **Tương thích:** đổi timezone, field name, precision, nullability hoặc quy tắc timestamp có ảnh hưởng client cũ không?

Một **breaking change về ngữ nghĩa** có thể xảy ra dù schema vẫn là `type: string`, ví dụ đổi `occurredAt` từ “thời điểm client khai báo” sang “thời điểm server nhận”. Vì thế phải version hoặc có kế hoạch chuyển đổi khi ý nghĩa field thay đổi.

## 20. Tài liệu tham khảo và kết luận

- [RFC 3339 — Date and Time on the Internet: Timestamps](https://www.rfc-editor.org/rfc/rfc3339): cách biểu diễn thời gian có offset/UTC dùng phổ biến trong giao tiếp mạng.
- [ISO 8601 — Date and time representations](https://www.iso.org/iso-8601-date-and-time-format.html): họ tiêu chuẩn biểu diễn ngày giờ; RFC 3339 là một profile thường dùng trong API.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): ngữ nghĩa HTTP, status và metadata, bao gồm header `Date` với ý nghĩa riêng so với timestamp nghiệp vụ.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): định dạng lỗi khi timestamp request vi phạm contract.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): mô tả `format: date-time`, quyền đọc/ghi của field và các ràng buộc schema.
- [IANA Time Zone Database](https://www.iana.org/time-zones): nguồn dữ liệu về quy tắc múi giờ theo vùng và các thay đổi liên quan.
- [Martin Fowler — Bitemporal History](https://martinfowler.com/articles/bitemporal-history.html): phân biệt thời gian hiệu lực với thời gian hệ thống ghi nhận dữ liệu.

**Điểm ghi nhớ:** **Client-supplied time** mô tả điều phía nguồn *khai báo* đã xảy ra; **server-recorded time** mô tả điều hệ thống *đã quan sát hoặc ghi nhận* tại một ranh giới xác định. Hai mốc đều có giá trị nhưng không thể thay thế nhau. Hãy ghi rõ **nguồn, ngữ nghĩa, định dạng, mức tin cậy và quy tắc sử dụng** của mỗi timestamp để xử lý đúng các trường hợp offline, gửi lặp, dữ liệu đến trễ, sai thứ tự và yêu cầu kiểm toán.
