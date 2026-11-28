# Thiết kế khi tích hợp nhà cung cấp có giới hạn hoặc hợp đồng khác biệt

## 1. API của mình không thể giả định mọi nhà cung cấp giống nhau

Một sàn thương mại điện tử muốn cung cấp một API thống nhất để người bán **tạo vận đơn, xem trạng thái và hủy giao hàng**. Ở phía sau, hệ thống kết nối ba hãng vận chuyển:

- **Hãng A** cung cấp REST API, trả kết quả tạo vận đơn ngay, hỗ trợ idempotency key và webhook trạng thái.
- **Hãng B** cung cấp SOAP/XML, giới hạn 60 yêu cầu/phút, chỉ cho tạo vận đơn bất đồng bộ và phải **poll** để biết kết quả.
- **Hãng C** không hỗ trợ hủy sau khi nhận hàng, dùng mã trạng thái khác và đôi lúc timeout sau khi đã tạo vận đơn.

Nếu API của sàn chỉ đổi tên các endpoint của hãng A rồi dùng chung cho mọi hãng, những tình huống sau sẽ xuất hiện:

1. Client gọi `POST /shipments` và được trả `201 Created`, nhưng hãng B mới chỉ **nhận yêu cầu**; mã vận đơn cuối chưa tồn tại.
2. Client gọi `DELETE /shipments/{id}`, nhưng hãng C **không hỗ trợ** hủy. Middleware trả `200` giả để “đồng nhất giao diện”.
3. Hãng B trả mã `E17` cho cả “sai mã bưu chính” và “địa chỉ không thuộc vùng phục vụ”; API biến cả hai thành `500`, khiến client retry vô hạn.
4. Một yêu cầu tới hãng C timeout. Người gọi gửi lại, tạo **hai vận đơn** và có thể bị tính phí hai lần.
5. Mỗi người dùng chiếm một luồng xử lý trong lúc chờ hãng B, làm cạn connection pool và khiến cả các endpoint khác chậm.

Vấn đề không nằm ở việc JSON hay XML “tốt hơn”. Vấn đề là **các hệ thống khác nhau về khả năng, ý nghĩa dữ liệu, trạng thái nghiệp vụ, SLA và mức độ tin cậy**.

Trong chương **Thiết kế API tại ranh giới nhiều hệ thống**, thuộc mô-đun `INTEGRATION_API_FUNDAMENTALS`, ta học cách xây một **hợp đồng API nhất quán với consumer** nhưng **không che giấu sai sự thật** về những giới hạn không thể loại bỏ của nhà cung cấp. Bài tập trung vào việc cân nhắc **bảo mật, độ tin cậy, hiệu năng, khả năng tương thích và vận hành** trong tích hợp đa hệ thống.

> **Nguyên tắc:** Chuẩn hóa cấu trúc và cách tương tác giúp consumer dễ dùng; **không được chuẩn hóa bằng cách bịa khả năng**, ví dụ biến “đã nhận lệnh” thành “đã hoàn tất”, biến “không hỗ trợ” thành “thành công” hoặc biến “chưa xác minh” thành “không tồn tại”.

### 1.1. Người học sẽ làm được gì?

Sau bài này, người học có thể:

1. Lập **ma trận năng lực, giới hạn và độ tin cậy** cho từng nhà cung cấp.
2. Xác định **ranh giới hợp đồng công khai** và trách nhiệm của adapter/anti-corruption layer.
3. Ánh xạ field, đơn vị, định danh, trạng thái, lỗi và tính thời gian **mà không đánh mất ngữ nghĩa**.
4. Chọn giao tiếp đồng bộ/bất đồng bộ theo khả năng thực tế, không hứa hoàn tất giả.
5. Thiết kế retry, idempotency, timeouts, quota, backpressure và đối soát kết quả chưa rõ.
6. Bảo vệ tenant, credential, dữ liệu riêng tư và webhook khi đi qua nhiều miền tin cậy.
7. Duy trì kiểm thử hợp đồng, quan sát vận hành và chiến lược tiến hóa khi một provider thay đổi API.

### 1.2. Phạm vi và giả định

Các đường dẫn `/v1/...`, tên carrier, mã lỗi và hạn mức dưới đây là **ví dụ giả định** dùng xuyên suốt bài. Chúng không mô tả một đối tác thật, không là mặc định của HTTP và không thay thế tài liệu chính thức của provider mà đội tích hợp đang kết nối.

## 2. Bắt đầu bằng bảng khác biệt, không bắt đầu bằng code adapter

### 2.1. Ba nhà cung cấp giả định

| Khía cạnh | Hãng A | Hãng B | Hãng C |
| --- | --- | --- | --- |
| Giao thức | REST/JSON | SOAP/XML | REST/JSON |
| Tạo vận đơn | Phản hồi đồng bộ sau khi tạo | Nhận tác vụ, xử lý sau | Đồng bộ nhưng đôi lúc timeout sau commit |
| Khóa idempotency | Hỗ trợ theo tài liệu | Không hỗ trợ trực tiếp | Không có bảo đảm rõ |
| Tra cứu theo client reference | Có | Có, nhưng có độ trễ | Có, chỉ tìm trong ngày |
| Trạng thái | `PICKED_UP`, `IN_TRANSIT`, `DELIVERED` | `1`, `4`, `8` cùng mã phụ | `READY`, `ON_ROUTE`, `SIGNED`, `ISSUE` |
| Cập nhật trạng thái | Webhook at-least-once | Poll tối đa mỗi 2 phút | Webhook, có thể đến sai thứ tự |
| Hủy vận đơn | Hủy trước lấy hàng | Yêu cầu hủy, chờ xác nhận | Không hủy sau khi nhận hàng |
| Giới hạn | 600 req/phút/account | 60 req/phút/account | Concurrency tối đa 8 |
| Bảo mật | OAuth2 client credentials | mTLS + SOAP signature theo tài liệu | API key theo account |
| Độ sẵn sàng | Cam kết theo hợp đồng đối tác | Có giờ bảo trì định kỳ | Không công bố SLA cụ thể |
| Hỗ trợ batch | Không | Tối đa 50 mục/lần | Có, trả kết quả riêng từng mục |

**Các giá trị trong bảng đều minh họa**, không nên dùng để cấu hình traffic hoặc bảo mật thật.

Ma trận này cho thấy ít nhất ba loại khác biệt:

- **Khác cú pháp/giao thức:** JSON vs XML, tên field, cách ký request.
- **Khác ngữ nghĩa và năng lực:** “đã tiếp nhận” vs “đã tạo”, trạng thái, hỗ trợ hủy.
- **Khác ràng buộc vận hành:** quota, độ trễ, sự kiện, retry, SLA, bảo mật.

Nếu chỉ viết một DTO thống nhất mà bỏ qua hai loại sau, API rất dễ tạo hợp đồng **đẹp trên giấy nhưng không thể thực thi đúng**.

### 2.2. Bốn câu hỏi cho mỗi capability

Với mỗi thao tác như `createShipment`, `cancelShipment` hay `getTracking`, hỏi:

1. **Có hỗ trợ không?** Có thật sự có API thực hiện hay chỉ có thao tác thủ công?
2. **Hỗ trợ trong điều kiện nào?** Theo quốc gia, loại hàng, trạng thái, account, thời gian hoặc quota?
3. **Kết quả có nghĩa gì?** Đã commit cuối cùng, mới accepted, hay đang chờ đối soát?
4. **Làm sao xác minh?** Có operation ID, client reference, webhook, polling, báo cáo đối soát hay không?

Ví dụ hãng C hỗ trợ hủy **trước khi lấy hàng**, nhưng không sau đó. Không nên đặt `cancelSupported=true` cho toàn bộ hãng C mà bỏ điều kiện trạng thái.

### 2.3. Nguồn chứng cứ và độ tin cậy của capability matrix

Một capability có thể được xác nhận bằng:

- Hợp đồng và tài liệu provider đang áp dụng cho **account/region** cụ thể.
- Sandbox contract tests hoặc thử nghiệm tích hợp được phép.
- Phản hồi API capability/feature discovery nếu nhà cung cấp có hỗ trợ.
- Số liệu vận hành về giới hạn và hành vi retry thật.
- Xác nhận bằng văn bản khi tài liệu mâu thuẫn hoặc thiếu chi tiết.

Tách **“đã xác nhận”**, **“đang giả định”** và **“không biết”**. Không suy ra “hỗ trợ hủy” chỉ vì một endpoint tên là `cancel`; nó có thể chỉ tạo yêu cầu xử lý sau.

## 3. Đặt ranh giới hợp đồng: API của mình chịu trách nhiệm gì?

### 3.1. Mô hình anti-corruption layer

**Anti-corruption layer (ACL)** là lớp biên chuyển dịch giữa mô hình nghiệp vụ của hệ thống mình và mô hình của hệ thống ngoài, tránh để từ ngữ, mã lỗi và trạng thái đặc thù của nhà cung cấp lan tràn vào mọi service.

```mermaid
flowchart LR
    C["Seller app / ERP / Consumer"] --> G["Public Shipping API"]
    G --> O["Shipment orchestration / policy"]
    O --> K["Domain contract + canonical model"]
    K --> A["Adapter A"]
    K --> B["Adapter B"]
    K --> D["Adapter C"]
    A --> PA["Provider A REST"]
    B --> PB["Provider B SOAP"]
    D --> PC["Provider C REST"]
    O --> J[("Operation/outbox store")]
    J --> W["Workers / reconciliation"]
    W --> A
    W --> B
    W --> D
```

**Public API:** cam kết với consumer về resource, request, status, lỗi, quyền và giới hạn. **Orchestration/domain:** quyết định nghiệp vụ, lựa chọn provider, trạng thái operation, idempotency, consistency. **Provider adapter:** chuyển đổi giao thức, schema và lỗi, áp dụng auth/timeout/quota đặc thù; báo về domain dưới dạng kết quả **có ngữ nghĩa đã định**.

Không nên để controller gọi `if (carrierId == "B")` rải rác ở hàng chục endpoint. Quy tắc đặc thù nên nằm ở **policy/adapter có owner và test riêng**, nhưng orchestration vẫn phải biết những năng lực **không thể chuẩn hóa**.

### 3.2. Bên nào sở hữu sự thật?

| Dữ liệu/hành vi | Nguồn có thẩm quyền | Hệ thống mình nên cam kết |
| --- | --- | --- |
| Tài khoản tenant và quyền gọi API | Identity/authorization của nền tảng | Quyền truy cập đúng theo principal/tenant |
| Yêu cầu tạo shipment đã được nhận | Operation store bền vững của nền tảng | `202` chỉ khi đã lưu request theo contract |
| Mã vận đơn của hãng | Provider khi đã xác nhận | Không bịa provider tracking ID |
| Giá/chi phí cuối từ hãng | Provider/price agreement theo contract | Phân biệt quote, estimate và charge cuối |
| Trạng thái vận chuyển thực tế | Provider, cùng logic đồng bộ/đối soát | Công bố `asOf`, nguồn, mức xác nhận |
| Đơn hàng thuộc tenant nào | Domain orders của nền tảng | Không dựa vào `tenantId` tự khai để mở quyền |
| Đã gọi provider nhưng chưa có response | Operation journal + reconciliation | Cho phép `UNKNOWN_OUTCOME`, không trả “chắc chắn thất bại” |

Việc xác định nguồn có thẩm quyền giúp tránh kiểu ánh xạ **“không có dữ liệu → giá trị mặc định”**. Ví dụ khi provider timeout, `trackingStatus: "CANCELLED"` không phải giá trị fallback hợp lệ.

### 3.3. Hợp đồng công khai phải dựa trên **khả năng có thể đảm bảo**

Hệ thống có thể hứa:

- Nhận yêu cầu tạo shipment **bền vững** và cung cấp operation ID để tra cứu.
- Cung cấp status chuẩn hóa với nguồn, timestamp và **trạng thái chưa xác minh** khi cần.
- Không tạo hai ý định shipment logic từ cùng idempotency key trong phạm vi được công bố.
- Không tiết lộ shipment của tenant khác.
- Cung cấp cấu trúc lỗi thống nhất và phân loại kết quả có thể retry hay cần đối soát.

Hệ thống **không nên hứa**:

- “Mọi nhà cung cấp tạo vận đơn tức thì” khi một số xử lý async.
- “Mọi nhà cung cấp hủy bất kỳ lúc nào” khi provider không hỗ trợ.
- “Mọi timeout chắc chắn đã rollback”.
- “Trạng thái luôn realtime” khi một hãng chỉ cho poll mỗi hai phút.
- “Exactly-once end-to-end” khi provider không hỗ trợ idempotency và không có đường tra cứu đáng tin.

### 3.4. Khi nào cần lộ thông tin provider cho consumer?

Một hợp đồng tốt không nhất thiết che hoàn toàn provider. Khi capability khác biệt ảnh hưởng **quyết định của người dùng**, API cần công bố có chọn lọc, chẳng hạn:

```json
{
  "carrierId": "CARRIER-B",
  "capabilities": {
    "createMode": "ASYNCHRONOUS",
    "supportsCancelRequest": true,
    "trackingUpdateMode": "POLLING",
    "minTrackingRefreshSeconds": 120
  }
}
```

Đây là cấu trúc **minh họa**, không là chuẩn API bắt buộc. Các flag nên gắn với **account, region, service level, shipment state** khi điều kiện thay đổi. Không dùng một flag “supported” chung nếu thao tác chỉ hợp lệ với một số trạng thái.

Một consumer cần biết “có thể hủy không?” để bật/tắt nút UI; họ không nhất thiết cần biết provider dùng SOAP action `VoidConsignment` hay REST `DELETE` nội bộ.

## 4. Mô hình dữ liệu chuẩn hóa: thống nhất hình thức, giữ nguyên ý nghĩa

### 4.1. Canonical model là hợp đồng có chủ đích, không là tổng hợp mọi field

Một cách tiếp cận hữu ích là thiết kế **canonical shipment model** của miền nghiệp vụ mình, sau đó viết adapter chuyển sang/về mô hình từng provider. Nhưng nếu cố gộp **mọi** trường đặc thù vào DTO lớn với hàng trăm optional properties, client sẽ khó biết field nào thật sự đáng tin.

Ví dụ representation công khai:

```json
{
  "id": "SHP-9027",
  "carrierId": "CARRIER-B",
  "providerReference": "B-CASE-7281",
  "status": "IN_TRANSIT",
  "statusSource": "CARRIER_POLL",
  "statusObservedAt": "2026-11-27T08:58:00Z",
  "tracking": {
    "trackingCode": "TRK-77102",
    "trackingUrl": null
  },
  "deliveryEstimate": {
    "availability": "UNAVAILABLE",
    "estimatedAt": null,
    "asOf": null
  }
}
```

Đây là **hợp đồng mẫu**, không phải chuẩn từ ngành logistics. Tên field và enum chỉ có giá trị khi API **giải thích rõ nghĩa**. `statusObservedAt` chỉ nên là mốc đã **quan sát hoặc xác minh** trạng thái từ nguồn, không tự đổi thành “bây giờ” khi sao chép qua cache.

### 4.2. Phân biệt canonical ID với provider ID

Hệ thống nên có ít nhất hai lớp định danh:

| Loại | Ví dụ | Quyền sở hữu và cách dùng |
| --- | --- | --- |
| Internal shipment ID | `SHP-9027` | ID tài nguyên trong Public API |
| Provider shipment reference | `B-CASE-7281` | Dùng để tra cứu/đối soát với provider B |
| Customer order reference | `ORD-5831` | Ngữ cảnh nghiệp vụ; cần phân quyền |
| Operation ID | `OP-731` | Theo dõi lệnh tạo/hủy bất đồng bộ |
| Idempotency key | `ship-ord5831-attempt1` | Chống xử lý trùng trong phạm vi/TTL công bố |
| Webhook event ID | `evt-091` | Dedup một sự kiện/loại delivery |

**Không dùng provider ID làm tenant isolation boundary.** Hai provider có thể cùng trả `12345`; một provider có thể cấp ID khác theo region. Mapping nên có key đủ scope như `(provider, providerAccount, region, providerReference)` và liên hệ tới internal shipment/tenant.

Nếu provider B chỉ cung cấp tracking ID sau một khoảng chờ, API có thể tạo **operation ID ngay**, nhưng không nên tạo `providerReference` giả trông như đã xác nhận.

### 4.3. Mapping field có tổn thất là một quyết định hợp đồng

| Thuộc tính | Hãng A | Hãng B | Canonical model và điều cần công bố |
| --- | --- | --- | --- |
| Trọng lượng | `weightGrams` integer | `weightKg` decimal | Chọn gram hoặc một đơn vị rõ; có policy làm tròn |
| Tiền | `amountMinor` integer | `amount` decimal + `currency` | Không làm mất đơn vị/precision; xác định rounding |
| Địa chỉ | Chuỗi + mã bưu chính | Province/district code bắt buộc | Validation theo vùng, không tự bịa mã hành chính |
| ETA | Timestamp dự kiến | Chỉ có ngày | Không suy một timestamp chính xác từ ngày |
| Người nhận | UTF-8 cho full name | Giới hạn 40 ký tự | Không âm thầm cắt tên gây giao hàng sai |
| Trạng thái | Mã text | Mã số + subtype | Ánh xạ theo trạng thái và ngữ cảnh |
| Proof of delivery | URL có hạn | Chỉ trả khi hỏi riêng | Công bố availability, quyền và thời hạn |

**Ví dụ trọng lượng:** 1,234 kg có thể thành 1.234 gram nếu nguồn cho ba chữ số thập phân và đơn vị đúng; nhưng nếu provider chỉ chấp nhận bội 100 gram, adapter phải định nghĩa **làm tròn lên/xuống hay từ chối** theo quy tắc tính cước. Không được dùng chuyển đổi đo lường mà âm thầm tăng/giảm số tiền.

**Ví dụ ETA:** provider B trả ngày `2026-11-29` (không có giờ). API không được tùy tiện biến thành `2026-11-29T00:00:00Z` rồi cho consumer tin đó là giờ giao chính xác. Nên chọn kiểu đại diện có độ chính xác phù hợp:

```json
{
  "deliveryEstimate": {
    "precision": "DATE_ONLY",
    "date": "2026-11-29",
    "timezone": "Asia/Ho_Chi_Minh",
    "estimatedAt": null
  }
}
```

Đây là mô hình gợi ý; nếu provider không cung cấp timezone đủ tin cậy thì cần thể hiện **không biết** thay vì tự điền.

### 4.4. Quy tắc ba mức cho giá trị không có

Đặc biệt với response tổng hợp, phân biệt:

1. **Không áp dụng:** provider không có tính năng; ví dụ proof of delivery trước khi giao.
2. **Chưa có:** dữ liệu có thể xuất hiện sau; ví dụ tracking code đang được cấp.
3. **Không thể xác minh:** nguồn lỗi hoặc dữ liệu đã cũ; không biết giá trị hiện tại.

Ví dụ:

```json
{
  "proofOfDelivery": {
    "availability": "NOT_READY",
    "url": null
  },
  "deliveryEstimate": {
    "availability": "SOURCE_UNAVAILABLE",
    "estimatedAt": null
  }
}
```

Một response với `available=false` cho cả ba trường hợp dễ làm consumer hiểu nhầm “không tồn tại” với “provider đang lỗi”. Nếu contract chọn `null`/absent/error thay vì enum availability, phải **ghi rõ semantics** và giữ nhất quán.

### 4.5. Không chuyển đổi bằng cách xóa thông tin cần đối soát

Nếu provider trả một mã phụ cho biết **kiện hỏng, cần đối chiếu phí**, API có thể chuẩn hóa `status="EXCEPTION"`, nhưng nên giữ một **reason code có kiểm soát và không nhạy cảm** để consumer quyết định bước tiếp theo. Việc lưu raw provider payload có thể hữu ích cho kiểm toán nhưng phải có quyền truy cập, mã hóa và retention; **không nên đẩy nguyên XML/JSON của provider vào public response**.

## 5. Ánh xạ trạng thái: từ nhiều state machine về một contract có thể tin

### 5.1. Status string trùng nhau không có nghĩa cùng trạng thái

Giả sử:

| Canonical status | Hãng A | Hãng B | Hãng C | Ý nghĩa công khai |
| --- | --- | --- | --- | --- |
| `CREATION_PENDING` | Không thường dùng | Job `1` chưa tạo xong | Unknown sau timeout (chưa xác minh) | Chưa có bằng chứng vận đơn đã tạo |
| `CREATED` | `CREATED` | Job hoàn tất + tracking ID | `READY` | Đã có vận đơn theo xác nhận provider |
| `IN_TRANSIT` | `PICKED_UP/IN_TRANSIT` | `4` khi carrier đã nhận | `ON_ROUTE` | Đang được vận chuyển |
| `DELIVERED` | `DELIVERED` | `8` với subtype delivered | `SIGNED` chỉ khi xác nhận giao | Provider xác nhận đã giao |
| `EXCEPTION` | `DELIVERY_EXCEPTION` | `8` với subtype exception | `ISSUE` | Có vấn đề cần xử lý, chưa chắc terminal |
| `CANCEL_REQUESTED` | Lệnh đang xử lý nếu có | Đã gửi yêu cầu hủy | Không hỗ trợ nếu quá trạng thái | Đã yêu cầu, chưa chắc hủy thành công |
| `CANCELLED` | `CANCELLED` | Có xác nhận hủy cuối | `CANCELLED` nếu provider trả | Hủy thực sự được xác minh |

Trong bảng, **mã B `8` có hai ý nghĩa tùy subtype**. Ánh xạ `8 → DELIVERED` mà bỏ subtype có thể đánh dấu kiện gặp sự cố thành đã giao. Vì vậy mapping status không nên là một `switch(statusCode)` chỉ nhìn một trường khi contract provider nói còn điều kiện phụ.

### 5.2. Mô hình state machine minh họa

```mermaid
stateDiagram-v2
    [*] --> CREATION_PENDING
    CREATION_PENDING --> CREATED: Provider xác nhận tạo
    CREATION_PENDING --> CREATION_FAILED: Provider xác nhận từ chối cuối
    CREATION_PENDING --> NEEDS_RECONCILIATION: Outcome không rõ quá hạn
    NEEDS_RECONCILIATION --> CREATED: Tra cứu xác nhận đã tạo
    NEEDS_RECONCILIATION --> CREATION_FAILED: Xác nhận không tạo
    CREATED --> IN_TRANSIT: Đã nhận kiện
    CREATED --> CANCEL_REQUESTED: Gửi yêu cầu hủy
    CANCEL_REQUESTED --> CANCELLED: Provider xác nhận
    CANCEL_REQUESTED --> CREATED: Provider từ chối hủy
    IN_TRANSIT --> EXCEPTION: Bất thường
    EXCEPTION --> IN_TRANSIT: Tiếp tục vận chuyển
    IN_TRANSIT --> DELIVERED: Xác nhận giao
    DELIVERED --> [*]
    CANCELLED --> [*]
    CREATION_FAILED --> [*]
```

Đây là **máy trạng thái giản lược để minh họa**, không áp dụng máy móc cho mọi carrier. Ví dụ việc hủy sau `IN_TRANSIT` có thể tùy chính sách; `DELIVERED` đôi khi còn bị điều chỉnh vì khiếu nại. Nếu có event đính chính, nên thiết kế explicit correction/compensation thay vì âm thầm “nhảy ngược”.

### 5.3. Không được ánh xạ mọi lỗi tạo thành `CREATION_FAILED`

Với lỗi:

```text
Send create request
Provider receives and commits shipment
Network drops before response
Caller sees timeout
```

Hệ thống **chưa biết** kết quả. Đánh dấu `CREATION_FAILED` và cho tự retry bằng ý định mới có thể tạo trùng; đánh dấu `CREATED` cũng là bịa. Dùng `CREATION_PENDING`/`NEEDS_RECONCILIATION` hoặc trạng thái tương đương **cho tới khi có bằng chứng**.

### 5.4. Version và thứ tự sự kiện

Provider C có thể phát `DELIVERED` rồi một webhook `IN_TRANSIT` cũ đến trễ. Một reducer ngây thơ ghi “event đến sau là state hiện tại” sẽ lùi trạng thái. Cần:

- Sequence/version **đáng tin theo cùng resource**, nếu provider cung cấp.
- Timestamps có semantics rõ (event time vs delivery time); xử lý clock skew nếu dùng.
- State transition policy cho các trạng thái không được hồi quy tự động.
- Cơ chế phát hiện và đối soát khi event mâu thuẫn, không bỏ qua tùy tiện.

Không mặc định thứ tự HTTP/webhook delivery là thứ tự nghiệp vụ. Với state không thể xếp đơn giản, cần đánh giá **cặp trạng thái + loại sự kiện + dữ liệu nguồn**.

### 5.5. Một test mapping phải xác minh ngữ nghĩa

```text
Given provider B returns statusCode=8, subtype=EXCEPTION
When adapter normalizes provider response
Then canonical status is EXCEPTION
And it is not DELIVERED
And reason is mapped to a documented public category
And raw provider detail remains internal with access controls
```

**Không chỉ assert response khớp JSON Schema.** Schema có thể cho phép chuỗi `DELIVERED`, nhưng giá trị đó sai nghiệp vụ.

## 6. Xử lý khác biệt đồng bộ/bất đồng bộ ngay ở thiết kế API công khai

### 6.1. Tạo vận đơn đồng bộ không thể ép mọi provider trả `201`

Với provider A, adapter có thể trả tracking ID sau khi tạo. Provider B trả chỉ một mã job chờ xử lý. Có hai cách thiết kế công khai chính:

**Cách 1 — Đồng nhất theo mô hình bất đồng bộ:** mọi lệnh tạo được tiếp nhận bền vững và trả `202 Accepted` cùng operation ID; phía sau A có thể hoàn tất rất nhanh, còn B cần worker/polling. Đây thường là hợp đồng dễ thống nhất khi provider khác biệt lớn.

**Cách 2 — Nhiều chế độ có điều kiện:** công bố rõ thao tác đồng bộ cho provider có khả năng và thao tác async cho provider khác, bằng operation/contract/negotiation rõ. Cách này có thể giảm latency ở trường hợp đơn giản nhưng tăng công việc cho consumer.

Không nên tùy tiện trả `201` khi carrier A nhanh và `202` khi B chậm **trong cùng một contract** nếu consumer chưa được thiết kế xử lý cả hai response.

### 6.2. Ví dụ public API dùng một lệnh bất đồng bộ

```http
POST /v1/shipments HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Idempotency-Key: shipment-order-5831
Content-Type: application/json

{
  "orderId": "ORD-5831",
  "carrierId": "CARRIER-B",
  "serviceCode": "STANDARD",
  "recipient": {
    "name": "Nguyễn An",
    "postalCode": "700000"
  }
}
```

API chỉ trả `202` sau khi **operation đã được ghi bền vững**:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/operations/OP-731
Cache-Control: no-store

{
  "operationId": "OP-731",
  "status": "PENDING",
  "statusUrl": "/v1/operations/OP-731"
}
```

**`202` không đảm bảo shipment đã được provider tạo.** Client phải dùng operation endpoint, callback/webhook do nền tảng công bố, hoặc cả hai theo chính sách. Nếu queue/operation store chưa lưu thành công, **không trả `202` chỉ vì request đã qua validation**.

### 6.3. Tra cứu trạng thái operation

```http
GET /v1/operations/OP-731 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Trong khi chờ:

```json
{
  "operationId": "OP-731",
  "type": "CREATE_SHIPMENT",
  "status": "RUNNING",
  "createdAt": "2026-11-27T09:00:00Z",
  "resourceUrl": null
}
```

Khi thành công:

```json
{
  "operationId": "OP-731",
  "type": "CREATE_SHIPMENT",
  "status": "SUCCEEDED",
  "resourceUrl": "/v1/shipments/SHP-9027"
}
```

Khi provider **xác nhận từ chối cuối cùng**:

```json
{
  "operationId": "OP-731",
  "type": "CREATE_SHIPMENT",
  "status": "FAILED",
  "error": {
    "code": "ADDRESS_NOT_SERVICEABLE",
    "message": "Địa chỉ ngoài vùng giao hàng được hỗ trợ."
  }
}
```

Khi kết quả chưa thể xác minh, **không biến thành `FAILED` giả**. Có thể dùng `RECONCILING` và hướng dẫn tra cứu tiếp:

```json
{
  "operationId": "OP-731",
  "status": "RECONCILING",
  "statusReason": "PROVIDER_OUTCOME_UNKNOWN"
}
```

Các tên trạng thái/field là **đề xuất minh họa**, cần tài liệu lifecycle và retention cụ thể. `operationId` cũng là một resource riêng cần authorization theo tenant.

### 6.4. Tác vụ async cần cam kết vòng đời

Hợp đồng nên mô tả:

- Thời điểm `202` có nghĩa **accepted durably**.
- Danh sách các trạng thái (`PENDING`, `RUNNING`, `SUCCEEDED`, `FAILED`, `RECONCILING`...).
- Khi nào một operation được coi **terminal**.
- Client được poll với nhịp nào, có `Retry-After`/backoff không.
- Kết quả thành công xuất hiện ở resource nào, có thể GET ngay theo contract không.
- Phạm vi idempotency và cách tra cứu khi response HTTP ban đầu mất.
- Operation retention sau khi xong, semantics khi hết hạn.
- Chính sách retry/đối soát với provider và cách nhận lỗi cuối cùng.

**Thêm operation polling sau này không tự sửa sự sai lệch của một `201` đã phát quá sớm**. Hợp đồng cần đúng từ lúc server ACK.

### 6.5. Mọi provider đều cần cùng một cam kết ở ranh giới

Dù provider A tạo tức thì, khi public API chọn `202`, backend có thể hoàn tất trong vài mili giây nhưng client vẫn dựa vào **mô hình operation**. Không có lý do hứa `201` ngẫu nhiên chỉ vì lúc đó hệ thống nhanh.

Ngược lại, nếu public API lựa chọn giữ `201` đồng bộ cho một số trường hợp, phải giới hạn capability/timeout rõ để tránh biến response thành “thành công giả” khi provider xử lý async.

## 7. Ánh xạ lỗi provider sang hợp đồng có thể hành động

### 7.1. Lỗi provider không tương đương trực tiếp với HTTP status công khai

Hãng B trả mã `E17` với nội dung XML, hãng A trả `422` cùng JSON, hãng C trả `HTTP 200` nhưng body báo `"success": false`. Nếu adapter chỉ kiểm tra HTTP 2xx, nó có thể báo thành công giả; nếu chỉ chuyển mọi `E17` thành `500`, nó biến lỗi yêu cầu thành lỗi hạ tầng và khuyến khích retry vô ích.

Vì thế cần **một lớp diễn giải lỗi** dựa vào:

1. **Bằng chứng giao thức:** HTTP status, SOAP Fault, transport error.
2. **Mã/chi tiết provider:** documented code, subcode, field violations.
3. **Ngữ cảnh thao tác:** create/cancel/query, trạng thái resource, stage trước/sau commit.
4. **Mức độ chắc chắn về kết quả:** bị từ chối, đã thành công, đã nhận/chờ, chưa biết.
5. **Hướng xử lý của consumer:** sửa request, tra cứu state, retry có điều kiện hay chuyển hỗ trợ.

### 7.2. Taxonomy lỗi ví dụ

| Canonical code | Ý nghĩa | Khi nào có thể trả | Consumer action |
| --- | --- | --- | --- |
| `INVALID_ADDRESS` | Địa chỉ sai cấu trúc | Provider hoặc API đã xác minh lỗi địa chỉ | Sửa request |
| `ADDRESS_NOT_SERVICEABLE` | Địa chỉ không thuộc vùng hỗ trợ | Provider xác nhận theo dịch vụ/tuyến | Chọn địa chỉ hoặc dịch vụ khác |
| `UNSUPPORTED_OPERATION` | Không có năng lực thực hiện thao tác | Hãng không hỗ trợ hủy ở trạng thái hiện tại | Chọn workflow khác |
| `STATE_CONFLICT` | Trạng thái tài nguyên không cho phép | Shipment đã giao, không thể hủy | Đọc state mới, không retry mù |
| `RATE_LIMITED` | Quota/account exceeded | Limit provider hoặc policy của API | Backoff theo hướng dẫn |
| `PROVIDER_UNAVAILABLE` | Provider không đáp ứng tạm thời | Có bằng chứng lỗi phụ thuộc | Retry có điều kiện, có giới hạn |
| `PROVIDER_OUTCOME_UNKNOWN` | Không xác nhận được hiệu ứng của lệnh ghi | Timeout/reset sau gửi request | Tra cứu/đối soát; tránh tạo ý định mới |
| `PROVIDER_CONTRACT_MISMATCH` | Response provider không khớp hợp đồng adapter | Mã/trường bắt buộc thay đổi | Provider integration owner điều tra |
| `INTERNAL_OPERATION_FAILED` | Lỗi hệ thống nội bộ | Có failure sau xác minh | Có hướng hỗ trợ phù hợp, tránh lộ nội bộ |

Những mã trên là **quy ước mẫu**, không tự có trong HTTP, và không phải mã nào cũng nên xuất hiện trực tiếp như status của `POST`. Với workflow async, lỗi cuối có thể nằm trong **operation result** sau `202`.

### 7.3. Bảng mapping ví dụ

| Bằng chứng từ provider | Operation | Phân loại nội bộ | Hành vi công khai phù hợp |
| --- | --- | --- | --- |
| A trả `422`, code `INVALID_POSTAL_CODE` | Create | `INVALID_ADDRESS` | Từ chối với lỗi validation theo contract |
| B trả SOAP Fault `E17` + `subCode=NO_ROUTE` | Create | `ADDRESS_NOT_SERVICEABLE` | Lỗi domain không cho retry mù |
| B trả SOAP Fault `E17` + `subCode=BAD_FORMAT` | Create | `INVALID_ADDRESS` | Sửa request |
| C trả `200` với `success=false, reason=ALREADY_PICKED_UP` | Cancel | `STATE_CONFLICT` | Không báo đã hủy |
| B trả `429` hoặc mã quota tương đương | Query | `RATE_LIMITED` | Respect `Retry-After` khi có; throttle |
| C timeout **trước khi kết nối** và biết chắc chưa gửi | Create | Transport failure trước gửi | Retry theo ngân sách/chính sách |
| C mất response **sau khi gửi body** | Create | `PROVIDER_OUTCOME_UNKNOWN` | Reconcile, không kết luận fail |
| B trả mã chưa biết sau nâng cấp | Bất kỳ | `PROVIDER_CONTRACT_MISMATCH` hoặc unknown | Bảo toàn evidence, không tự báo success |

Ở hàng “timeout trước khi kết nối”, chỉ được kết luận request **chưa được gửi** nếu client stack cung cấp bằng chứng đáng tin về giai đoạn thất bại. Một lỗi `timeout` chung không đủ để phân biệt trước/sau gửi.

### 7.4. Ví dụ lỗi công khai không lộ thông tin nội bộ

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/address-not-serviceable",
  "title": "Delivery address is not serviceable",
  "status": 422,
  "code": "ADDRESS_NOT_SERVICEABLE",
  "violations": [
    {
      "path": "/recipient/postalCode",
      "code": "NOT_SERVICEABLE"
    }
  ]
}
```

`code` và `violations` là extension minh họa của API. Không đẩy nguyên SOAP Fault chứa tên host nội bộ, account provider hoặc stack trace vào response. **Mức độ chi tiết của lỗi công khai là một phần hợp đồng** và cần phù hợp ranh giới tin cậy.

### 7.5. Retry advice không thể xác định bằng status đơn lẻ

Giả sử lệnh tạo vận đơn đồng bộ trả `503`. Có ít nhất hai khả năng:

- Provider **chưa nhận request** và lệnh có thể thử lại với cùng ý định an toàn theo chính sách.
- Provider **đã nhận và có thể đã tạo**, nhưng adapter mất response. Thử lại không kiểm soát có thể tạo trùng.

Vì thế, internal error cần kèm **outcome certainty** và **retry class**, không chỉ status:

```text
outcome = KNOWN_REJECTED | KNOWN_SUCCEEDED |
          ACCEPTED_PENDING | UNKNOWN_OUTCOME
retry   = NEVER | WITH_SAME_IDEMPOTENCY_SCOPE |
          RETRY_AFTER | RECONCILE_FIRST
```

Đây là taxonomy nội bộ; consumer chỉ được nhận hướng dẫn mà API **thật sự có thể bảo đảm**. Nếu không có bằng chứng về kết quả, không ghi `retryable=true` như thể POST vô hại.

## 8. Giới hạn quota, lưu lượng và khả năng chịu tải chéo hệ thống

### 8.1. “Provider cho 60 req/phút” không chỉ là một con số

Phải xác định:

- Hạn mức tính theo **account, API key, endpoint, IP, vùng hay toàn tổ chức**?
- Có window cố định, sliding window, token bucket hay công thức khác?
- Burst được phép bao nhiêu, có giới hạn concurrent request riêng không?
- `429` có `Retry-After` không? Có quota headers đáng tin không?
- Polling và webhook ACK có chiếm cùng quota với create không?
- Các request retry có bị tính vào quota hay không?
- Quota áp dụng cho số **attempts** hay số logical operations?

Nếu tài liệu chỉ nói “60 req/phút”, chưa đủ để quyết định cho 60 worker đồng thời. Một provider có thể từ chối burst 60 request trong một giây dù tổng phút không vượt quota.

### 8.2. Rate limiter và concurrency limiter giải quyết hai vấn đề khác nhau

| Cơ chế | Bảo vệ khỏi | Ví dụ |
| --- | --- | --- |
| **Rate limit/token bucket** | Gửi quá số request trong một khoảng | Provider B 60 req/phút |
| **Concurrency limit/semaphore** | Quá nhiều request cùng đang xử lý | Provider C tối đa 8 kết nối đồng thời |
| **Queue** | Bùng tải ngắn, cần xử lý trễ có kiểm soát | 200 lệnh tạo trong vài giây |
| **Backpressure/admission control** | Backlog lớn vượt khả năng xử lý | Từ chối/hoãn trước khi nhận việc không thể đảm bảo |
| **Circuit breaker** | Gọi lặp sang dependency đang lỗi | Tạm hạn chế khi failure pattern vượt ngưỡng |
| **Bulkhead** | Một provider làm cạn tài nguyên chung | Pool/worker riêng cho B và C |

Không thể thay concurrency limiter bằng TTL cache. Cũng không thể giải quyết quota bằng việc **retry ngay** khi nhận `429`.

### 8.3. Quota chung nhưng nhiều tenant: phải phân chia công bằng

Giả sử provider B có **60 request/phút cho một account** dùng chung, trong khi 40 tenant cùng gửi việc. Nếu một tenant gửi 10.000 tác vụ, nó có thể chiếm toàn quota khiến tenant khác chờ lâu.

Một scheduler có thể:

- Gắn mỗi request với **tenant, provider, operation class và priority**.
- Áp dụng fairness: per-tenant queue/concurrency cap, weighted fair queuing khi cần.
- Dành quota cho các thao tác critical như truy vấn trạng thái **kết quả chưa rõ**.
- Tính cả provider retries/polls trong budget, không chỉ request từ public API.
- Đưa status/backlog/ETA xử lý lên operation contract thay vì giấu việc chờ.

**Không tạo ưu tiên từ giá trị tenant do client tự khai.** Dùng tenant identity đã xác thực và policy nội bộ.

### 8.4. Minh họa ngân sách polling

Provider B cho phép 60 request/phút. Nếu có 1.200 vận đơn đang chờ và đội muốn poll mỗi 30 giây:

\[
\text{Poll demand} = 1{,}200 \times \frac{60}{30}
= 2{,}400\ \text{request/phút}
\]

Điều này vượt quota **40 lần**, chưa tính create/cancel. Giải pháp không thể là “thêm 40 worker”; cần tăng khoảng poll, sử dụng batch/status APIs nếu provider cho, webhook nếu có hoặc thương lượng quota. Nếu mỗi kiện được poll 1 lần mỗi 2 giờ, nhu cầu trung bình là 10 req/phút (chưa tính bursts); độ mới phải được công bố theo nhu cầu nghiệp vụ.

**Các giá trị chỉ dùng cho minh họa tính capacity.** Polling schedule thực phải dựa trên provider rules và độ trễ được consumer chấp nhận.

### 8.5. Cách phản hồi khi không còn capacity nhận việc

Nếu Public API dùng mô hình async, nó có thể tiếp nhận request nếu **đã ghi job bền vững và có khả năng xử lý theo cam kết**, ngay cả khi provider đang throttling tạm. Nhưng nếu backlog vượt giới hạn hoặc không thể đáp ứng SLA đã công bố, API cần **backpressure**.

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 30

{
  "type": "https://api.example.test/problems/capacity-exhausted",
  "title": "Temporary capacity limit",
  "status": 503,
  "code": "CAPACITY_EXHAUSTED"
}
```

Ở đây `503` là **lựa chọn hợp đồng minh họa** cho service unavailable tạm thời, không bắt buộc mọi trường hợp quota đều là `503`. Nếu caller vượt quota riêng, `429` thường diễn đạt phù hợp hơn. Quan trọng là API **không phát `202` khi job chưa được lưu hoặc biết chắc không thể nhận theo hợp đồng**.

### 8.6. Quản trị chi phí là một phần thiết kế

Một lần hỏi trạng thái ở provider có thể tính phí theo request. Poll quá nhiều làm tăng chi phí, còn poll quá ít làm trạng thái cũ. API nên đo:

- Provider calls/logical operation.
- Retry attempts và phí liên quan.
- Poll age, status freshness, backlog.
- 429 ratio theo provider/account/operation.
- Cost per completed shipment.
- Tỷ lệ event-based updates so với polling.

**Tối ưu số request không được làm mất dữ liệu hoặc giảm độ mới vượt mức contract.** Nếu phải chấp nhận cập nhật chậm, phải công bố `asOf`/availability thay vì giả kết quả realtime.

## 9. Timeout, deadline và khả năng cô lập sự cố

### 9.1. Phân biệt timeout của các lớp

Một request đi qua:

```mermaid
flowchart LR
    C["Consumer timeout 8s"] --> G["Gateway timeout 6s"]
    G --> S["Shipping API deadline"]
    S --> A["Provider adapter"]
    A --> P["Provider connect/read timeout"]
    S --> D[("DB / queue")]
```

**Không cộng tùy tiện các timeout độc lập** hoặc để adapter chờ provider 30 giây trong khi gateway đã timeout ở 6 giây mà không có quy trình xử lý kết quả cuối. Trong kiến trúc đồng bộ, cần một **deadline budget** hợp lý để còn thời gian authorize, ghi state và trả response.

### 9.2. Phân bổ deadline (ví dụ)

Giả sử tổng server-side deadline là 5 giây:

| Bước | Ngân sách ví dụ |
| --- | ---: |
| Xác thực/phân quyền/validate | 0,3 s |
| DB read/write cần thiết | 0,5 s |
| Provider call (gồm connect + read) | 3,5 s |
| Serialization/network buffer | 0,4 s |
| Dự phòng | 0,3 s |

Đây **không phải công thức chuẩn**; các ngân sách phải dựa trên p95/p99, rủi ro queueing và contract. Nếu provider thường mất 15 giây, đừng cố tăng deadline vượt khả năng của client/gateway; cân nhắc **nhận việc bất đồng bộ**.

### 9.3. Cancellation không luôn hủy side effect của provider

Khi client ngắt kết nối, adapter có thể hủy việc chờ response hoặc đóng socket, nhưng **request provider đã gửi vẫn có thể đang được thực hiện**. Đừng coi cancellation token như transaction rollback xuyên hệ thống.

Với lệnh ghi, nếu outcome chưa rõ:

1. Ghi lại **request intent** và mốc đã gửi provider theo quy trình đã thiết kế.
2. Giữ correlation/reference để tra cứu.
3. Chuyển sang reconciliation thay vì tạo một ý định khác.
4. Không giải phóng tài nguyên nghiệp vụ như thể lệnh chưa xảy ra nếu điều đó gây tạo trùng.

### 9.4. Bulkhead ngăn một provider làm tê liệt cả API

Nếu hãng C thường xuyên giữ kết nối cho đến timeout, pool dùng chung có thể bị chiếm hết. Tách **concurrency budgets/worker queues** theo provider hoặc nhóm dependency giúp A vẫn xử lý được khi C suy giảm.

Không phải bulkhead bảo đảm mọi provider hoàn toàn độc lập: chúng còn dùng chung database, operation store, network egress, CPU và gateway. Vì vậy cần theo dõi **saturation của tài nguyên chung** cùng các giới hạn riêng.

### 9.5. Circuit breaker cần kết hợp đối soát cho lệnh ghi

Khi failure rate của C tăng, circuit breaker có thể ngừng gửi lệnh mới trong một khoảng, nhưng:

- Những lệnh **đã gửi và chưa biết kết quả** vẫn phải được đối soát.
- Không tự mark tất cả pending là failed.
- Khi breaker mở, public API phải có lỗi/trạng thái rõ, không trả success giả.
- Half-open probes cần tránh tạo side effect nguy hiểm; có thể dùng một health/read operation có ý nghĩa, hoặc probe được thiết kế an toàn.

Circuit breaker giúp kiểm soát tải **không thay thế** idempotency, quyền hay business consistency.

## 10. Retry, idempotency và bài toán timeout sau commit

### 10.1. Retry khác nhau giữa thao tác đọc và ghi

Một `GET` được thiết kế đúng semantics HTTP không có tác dụng phụ theo hợp đồng; retry có thể được cân nhắc trong budget. `POST` tạo shipment **có side effect**; retry thiếu idempotency hoặc đối soát có thể tạo bản ghi trùng tại provider.

Phân loại:

| Operation | Retry thường an toàn khi nào? | Điều kiện quan trọng |
| --- | --- | --- |
| GET tracking | Khi lỗi tạm thời và quota còn | Có deadline, backoff, không tạo tải vô hạn |
| POST create có provider idempotency | Khi gửi cùng key/payload trong thời hạn hứa | Scope, TTL, nội dung và kết quả replay |
| POST create không provider idempotency | Chỉ khi có bằng chứng chưa gửi, hoặc reconcile xác nhận chưa tạo và policy cho phép | Không giả timeout = không commit |
| POST cancel | Tùy semantics hủy và state | Hủy lặp phải có hợp đồng rõ |
| Provider webhook delivery | Receiver cần dedup logical event | ACK an toàn sau durable receipt |
| Poll operation | Thường có thể retry có giới hạn | Không spam quota, status còn hợp lệ |

### 10.2. Hệ thống mình vẫn cần idempotency ở public boundary

`POST /v1/shipments` có thể nhận `Idempotency-Key`. Phạm vi logic:

```text
(tenantId, operationType, idempotencyKey)
    -> request fingerprint
    -> durable operation ID
    -> terminal outcome / current state
```

Cùng key, cùng payload chuẩn hóa theo policy phải gắn với **cùng ý định**. Cùng key nhưng payload khác phải bị từ chối theo contract; không được âm thầm gán key cũ sang một đơn mới.

Một unique constraint/transaction hoặc primitive nguyên tử tương đương cần bảo vệ **hai request đồng thời cùng key**. Một `if cache.get(key) is null then insert` không bảo đảm nguyên tử nếu hai instance chạy cùng lúc.

### 10.3. Idempotency công khai không tự mang tới exactly-once ở provider

Hãng C không hỗ trợ idempotency nhưng có `clientReference` tra cứu được trong ngày. Orchestrator có thể:

1. Ghi **durable intent + internal operation ID + clientReference**.
2. Gửi request kèm reference theo tài liệu provider.
3. Nếu nhận thành công, lưu provider ID và đánh dấu terminal.
4. Nếu mất response, **tra cứu theo reference** và đối soát trước khi gửi lại.
5. Nếu quá thời hạn tra cứu, **không tự gửi lại** nếu không thể xác minh kết quả; chuyển manual reconciliation/exception workflow phù hợp.

Ngay cả bước 4 cũng cần đọc kỹ semantics của provider: truy vấn có thể eventual consistency, trả “chưa thấy” trong 10 giây **không đồng nghĩa chắc chắn chưa tạo**.

### 10.4. Lịch lỗi nguy hiểm

```mermaid
sequenceDiagram
    autonumber
    participant C as Consumer
    participant S as Shipping API
    participant J as Durable journal
    participant P as Provider C
    C->>S: POST shipment + Idempotency-Key K
    S->>J: Save intent OP-731
    S->>P: Create with clientReference R
    P->>P: Commit provider shipment P-1001
    P--xS: Response lost
    S->>J: Mark UNKNOWN_OUTCOME
    S-->>C: Operation state RECONCILING
    C->>S: Retry same K
    S->>J: Lookup OP-731
    J-->>S: Existing intent
    S-->>C: Same operation OP-731
    S->>P: Query clientReference R
    P-->>S: Found P-1001
    S->>J: Link provider ID, mark SUCCEEDED
```

Đây là **lý tưởng khi provider hỗ trợ lookup và nguồn dữ liệu đủ nhất quán**. Nếu query chưa tìm được ngay, không được coi “not found” tức thời là chứng cứ chưa tạo. Nếu provider **không có idempotency lẫn lookup đáng tin**, phải giới hạn lời hứa về tự phục hồi và có **manual workflow**.

### 10.5. Retry phải có ngân sách và backoff

Không để client, gateway, orchestration và adapter **mỗi lớp retry 3 lần** không phối hợp. Một request có thể trở thành \(3^4 = 81\) attempts ở provider nếu các lớp đều nhân retry. Cần xác định **lớp sở hữu retry**, tổng retry budget, exponential backoff/jitter, `Retry-After` và giới hạn deadlining.

Khi provider `429`, làm theo policy quota. Khi `503`, đánh giá transient/circuit breaker. Với lệnh ghi `UNKNOWN_OUTCOME`, ưu tiên **reconcile** hơn retry không có bằng chứng.

### 10.6. Không tạo trùng downstream side effects

Một vận đơn có thể kéo theo **in nhãn, trừ cước, gửi email, tạo lịch lấy hàng**. Idempotency chỉ ở bảng operation nhưng worker vẫn gọi provider và in nhãn hai lần là chưa bảo vệ toàn bộ nghiệp vụ.

Hãy đặt **dedup/idempotency ở từng ranh giới** có side effect, dùng event ID/operation ID đáng tin và unique constraints/state machine khi phù hợp. Tuy nhiên, không tuyên bố “exactly-once toàn hệ thống” nếu provider ngoài vẫn có khả năng thực hiện lặp không thể phát hiện.

## 11. Dữ liệu qua nhiều hệ thống: eventual consistency, outbox và đối soát

### 11.1. Không có transaction ACID tự động xuyên mọi provider

Một transaction database nội bộ có thể bảo đảm **operation intent và outbox event** được ghi cùng lúc, nhưng thường không thể gom:

```text
BEGIN TRANSACTION
  insert internal shipment
  charge provider C
  create label at provider B
  commit across every vendor
END TRANSACTION
```

thành một transaction ACID duy nhất. Provider ngoài có state, deadline, retry và failure domain độc lập. **Không thiết kế logic như thể có distributed commit** nếu không có một giao thức thực sự hỗ trợ và được vận hành đúng.

### 11.2. Transactional outbox bảo đảm gì?

Trong một DB transaction, hệ thống có thể:

```sql
BEGIN;

INSERT INTO shipment_operations
  (operation_id, tenant_id, client_reference, status)
VALUES
  (:operation_id, :tenant_id, :client_reference, 'PENDING');

INSERT INTO outbox_events
  (event_id, event_type, operation_id, payload)
VALUES
  (:event_id, 'SHIPMENT_CREATE_REQUESTED', :operation_id, :payload);

COMMIT;
```

Sau commit, một worker/outbox publisher chuyển thông điệp đến queue. Cơ chế outbox giúp **không bị mất ý định phát event khi dữ liệu chính commit nhưng process crash ngay sau đó**, nếu publisher/retention/retry được triển khai đúng.

Tuy nhiên:

- Publisher có thể giao lặp, nên consumer cần dedup/idempotency.
- Outbox không tự bảo đảm provider ngoài đã tạo shipment.
- Event sai thứ tự cần xử lý bằng version/sequence/state machine.
- Nếu consumer down quá lâu, backlog/retention có thể trở thành sự cố.

### 11.3. Saga/compensation không phải rollback tuyệt đối

Đặt hàng và vận chuyển có thể gồm:

```mermaid
flowchart LR
    A["Reserve inventory"] --> B["Create payment authorization"]
    B --> C["Create shipment"]
    C --> D["Confirm order"]
    C -->|"Business failure"| E["Compensate where allowed"]
    E --> F["Release reservation / void authorization"]
    F --> G["Reconcile remaining side effects"]
```

Nếu bước tạo shipment thất bại, hệ thống **có thể** cần hủy authorization và trả tồn kho. Nhưng lệnh compensation cũng có thể timeout hoặc không được provider hỗ trợ, và **không thể xóa lịch sử việc đã thực hiện**. Cần theo dõi kết quả bù trừ, không xem “đã gửi lệnh bù” là “đã bù thành công”.

### 11.4. Đối soát là một luồng nghiệp vụ chính thức

Đặc biệt khi provider không có idempotency tốt, reconciliation nên có:

1. **Danh sách operation cần xử lý**: `UNKNOWN_OUTCOME`, pending quá hạn, event mâu thuẫn.
2. **Khóa tra cứu đáng tin**: provider, account, region, client reference, khoảng thời gian, internal operation.
3. **Nguồn xác nhận**: provider lookup, file đối soát, webhook đáng tin hoặc hỗ trợ provider.
4. **Quy tắc kết luận**: tìm thấy một bản → liên kết; không tìm thấy → chưa chắc không tạo nếu index trễ; nhiều bản → incident/duplicate handling.
5. **Owner và deadline**: trường hợp chưa rõ không được nằm vô hạn mà không có người chịu trách nhiệm.
6. **Audit evidence**: ai xác nhận, khi nào, dựa trên nguồn gì và có thao tác bù trừ nào.

Khi đã đóng unknown outcome, cần phân biệt **“không được tạo” đã xác minh** với **“đã hết thời hạn tra cứu”**. Trường hợp thứ hai không phải bằng chứng chắc chắn để gửi lại.

### 11.5. Tính nhất quán cho consumer

Nếu Public API trả `202` rồi client GET ngay:

```json
{
  "operationId": "OP-731",
  "status": "PENDING",
  "shipmentId": null
}
```

đây có thể là hành vi đúng. Nhưng nếu đã trả `SUCCEEDED` với `shipmentId`, nên định nghĩa **khi nào resource GET được**, tránh “thành công nhưng `404`” không có chính sách rõ.

Cần thiết kế **read-your-writes của operation store** và cách đọc replica/cache: khi client vừa nhận `202`, `GET /operations/OP-731` không nên trả `404` chỉ vì read replica chưa bắt kịp nếu hợp đồng hứa đọc được ngay.

## 12. Webhook, polling và đồng bộ trạng thái từ provider

### 12.1. Kết hợp nhiều cơ chế có thể là bắt buộc

| Provider | Nguồn cập nhật chính | Nguồn dự phòng | Rủi ro |
| --- | --- | --- | --- |
| A | Webhook | Query current state định kỳ khi cần | Webhook lặp hoặc mất |
| B | Polling theo quota | Báo cáo đối soát/batch query | Trạng thái cũ, quota |
| C | Webhook | Query theo reference | Webhook sai thứ tự, query giới hạn thời gian |

Không bắt consumer phải tự biết hãng A/B/C để quyết định gọi mỗi bao lâu nếu nền tảng cam kết **một API trạng thái chuẩn hóa**; nhưng khi độ mới thực tế khác, response nên có **`asOf`/source/availability** và tài liệu về giới hạn.

### 12.2. Inbound webhook có hai mức tin cậy

Một webhook từ provider A:

```http
POST /integrations/carrier-a/events HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Event-Id: evt-091
X-Event-Timestamp: 1795766400
X-Signature: v1=<signature>

{
  "eventId": "evt-091",
  "shipmentReference": "A-1001",
  "eventType": "shipment.delivered"
}
```

Trước khi xử lý phải:

- Xác minh chữ ký theo **đúng signing input/raw bytes và khóa được tin** của provider.
- Kiểm tra timestamp/replay window nếu contract signing có bảo vệ freshness.
- Dedup logical event (event ID) một cách **nguyên tử, đủ thời hạn** so với retry.
- Kiểm tra verified sender **được phép** cập nhật shipment trong account/tenant mapping.
- Áp dụng business state machine/version, không cho event cũ ghi đè state mới.
- Chỉ ACK thành công sau khi **đã nhận bền vững theo contract**; processing lâu có thể ở worker.

**Signature hợp lệ không đồng nghĩa event mới, đúng thứ tự hoặc có quyền trên mọi shipment.** Nếu hãng không cung cấp chữ ký, cần một cơ chế xác thực phù hợp ranh giới tin cậy và chính sách bảo mật, không coi IP allowlist đơn độc là bằng chứng tuyệt đối.

### 12.3. Polling cần được điều phối, không để mọi client tự polling provider

Nếu nền tảng cung cấp `GET /v1/shipments/{id}`, nên có cơ chế refresh được kiểm soát theo:

- Quota provider/account.
- Loại shipment (mới tạo, đang vận chuyển, đã terminal).
- Khoảng thời gian từ lần cập nhật cuối.
- Bất thường cần reconciliation.
- Độ quan trọng và mức độ mới cần theo contract.
- Retry/backoff khi provider `429`/`503`.

Một shipment `DELIVERED` có thể không cần poll thường xuyên như shipment `CREATION_PENDING`, nhưng cần xét khả năng provider phát **correction** hoặc charge adjustment. Không giả terminal state luôn bất biến nếu hợp đồng cho phép sửa hậu kỳ.

### 12.4. Freshness phải gắn với dữ liệu quan sát, không phải cache timestamp

Ví dụ:

```json
{
  "id": "SHP-9027",
  "status": "IN_TRANSIT",
  "tracking": {
    "availability": "STALE",
    "lastKnownLocation": "Trung tâm phân loại",
    "asOf": "2026-11-27T07:00:00Z"
  }
}
```

Nếu adapter vừa copy bản trạng thái này sang Redis lúc 09:00, **`asOf` vẫn là 07:00**, không tự cập nhật thành 09:00. HTTP `Age: 0` cũng không đồng nghĩa nguồn provider vừa được hỏi.

### 12.5. Event và poll mâu thuẫn: xác nhận trước khi ghi đè

Giả sử webhook A nói `DELIVERED` lúc 09:10, nhưng polling đọc replica của A trả `IN_TRANSIT` lúc 09:11. Không nên cứ “poll đến sau nên đúng hơn”. Cần so:

1. Event time và version được provider xác định là gì?
2. Polling endpoint có đọc state authoritative hay replica eventual?
3. Có khả năng một correction event không?
4. Canonical transition nào là hợp lệ?
5. Khi không đủ bằng chứng, cần giữ trạng thái đã xác minh hay chuyển **RECONCILING**?

**Nguồn nhận dữ liệu sau không tự là nguồn đúng hơn.**

## 13. Khi provider không hỗ trợ một capability

### 13.1. Ba cách trả lời: từ chối, mô phỏng hợp lệ hoặc hỗ trợ một phần có khai báo

Ví dụ consumer yêu cầu hủy shipment đã ở `IN_TRANSIT`. Hãng C không hỗ trợ hủy sau khi nhận hàng.

**Từ chối rõ ràng:**

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/operation-not-supported-in-state",
  "title": "Cancellation unavailable",
  "status": 409,
  "code": "CANCEL_NOT_SUPPORTED_IN_STATE",
  "shipmentId": "SHP-9027"
}
```

Đây là ví dụ `409` cho xung đột trạng thái. Nếu một operation **không tồn tại** với dịch vụ đã chọn, API có thể có một kiểu lỗi khác theo contract; đừng bắt buộc mọi trường hợp “not supported” cùng mã HTTP.

**Mô phỏng hợp lệ:** Nếu provider không có endpoint cập nhật “ghi chú giao hàng” nhưng nền tảng được phép lưu ghi chú ở domain riêng và cam kết hiển thị nó **chỉ trong nền tảng**, có thể hỗ trợ capability ở mức hạn chế **nếu consumer hiểu nó không được gửi tới carrier**.

**Hỗ trợ một phần:** Nếu provider chỉ chấp nhận hủy trước lúc lấy hàng, expose capability phụ thuộc state, không hứa “có thể hủy bất kỳ lúc nào”.

### 13.2. Không phải thao tác nào cũng có thể giả lập

Một số capability không thể tạo ra bằng adapter:

- Hủy một vận đơn provider đã khóa.
- Xác nhận proof of delivery khi provider chưa có dữ liệu.
- Bảo đảm gửi webhook realtime khi provider chỉ cập nhật theo batch mỗi vài giờ.
- Bảo đảm giá cuối cùng trong khi nhà cung cấp chỉ trả quote ước tính.
- Bảo đảm exactly-once tạo tài nguyên khi provider không hỗ trợ idempotency hoặc cách tra cứu đáng tin.

**Adapter chuyển đổi giao thức và ngữ nghĩa trong phạm vi có chứng cứ; nó không thể ban phát năng lực chưa tồn tại.**

### 13.3. Tự phát hiện capability cần cẩn trọng với thay đổi theo thời gian

Nếu public API có:

```http
GET /v1/carriers/CARRIER-C/capabilities?serviceCode=EXPRESS HTTP/1.1
Authorization: Bearer <access-token>
```

response có thể nêu:

```json
{
  "carrierId": "CARRIER-C",
  "serviceCode": "EXPRESS",
  "cancel": {
    "supported": true,
    "allowedWhen": ["CREATED"]
  },
  "create": {
    "mode": "ASYNCHRONOUS",
    "estimatedProcessingSeconds": null
  },
  "capabilitiesVersion": "2026-11-27"
}
```

Đây chỉ là **hint về capability ở thời điểm xác minh**, không bảo đảm shipment cụ thể vẫn ở trạng thái được hủy khi lệnh được gửi. Quyền và trạng thái phải được **kiểm tra lại tại điểm thực thi**. `estimatedProcessingSeconds=null` không được diễn giải là “xử lý ngay”.

### 13.4. Fail-fast hay chờ?

Khi provider tạm quá tải nhưng có hỗ trợ thao tác, có thể trả **accepted/pending** nếu đã ghi bền vững theo contract và có năng lực tiếp tục. Khi provider **không có capability**, xếp job vô hạn vào queue không tạo ra tính năng mới. Phải **từ chối rõ hoặc chuyển workflow được phê duyệt**.

## 14. Batch và partial success giữa các provider

### 14.1. Batch không nhất thiết all-or-nothing

Hãng B hỗ trợ batch tối đa 50 item; hãng C nhận batch nhưng trả kết quả từng item. Nếu API công khai nhận 100 shipments, không thể giả một transaction nguyên tử xuyên cả hai hãng.

Ví dụ request:

```http
POST /v1/shipment-batches HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: batch-order-5831
Content-Type: application/json

{
  "items": [
    {"clientItemId":"A1","carrierId":"CARRIER-B","orderId":"ORD-5831"},
    {"clientItemId":"A2","carrierId":"CARRIER-C","orderId":"ORD-5832"}
  ]
}
```

Một thiết kế có thể trả `202` với **batch operation ID** và xử lý từng item. Khi có kết quả:

```json
{
  "batchId": "BAT-731",
  "status": "PARTIALLY_COMPLETED",
  "items": [
    {
      "clientItemId": "A1",
      "status": "SUCCEEDED",
      "shipmentId": "SHP-9027"
    },
    {
      "clientItemId": "A2",
      "status": "RECONCILING",
      "error": {
        "code": "PROVIDER_OUTCOME_UNKNOWN"
      }
    }
  ]
}
```

Tên state là ví dụ của hợp đồng batch, không là mã HTTP. **HTTP `207 Multi-Status` không phải giải pháp tự động cho mọi batch JSON**; nếu chọn dùng, phải bảo đảm semantics/media type và consumer hỗ trợ. Một `202` + operation result tường minh thường dễ kiểm soát cho batch async.

### 14.2. Mỗi item cần định danh để retry an toàn

Nếu item A1 đã tạo thành công còn A2 chưa rõ, client **không nên retry toàn bộ batch bằng key mới** khiến A1 có thể tạo trùng. Cần xác định:

- Batch idempotency scope theo tenant + key.
- Item-level dedup/clientItemId.
- Từng kết quả terminal vs unknown/pending.
- Có cho retry chỉ những item thất bại hay không.
- Quy tắc khi một batch có item thuộc tenant không được phép.
- Retention để truy vấn batch result.

Một item `RECONCILING` chưa thể coi là `FAILED` để client tạo lại.

### 14.3. Hỗ trợ batch không có nghĩa tăng throughput vô hạn

Nếu provider B giới hạn 50 item/batch nhưng quota tính theo **item** thay vì request, gom 50 item không nhất thiết giảm quota. Nếu provider tính theo request, batching có thể giúp nhưng tăng **thời gian chờ và phạm vi lỗi của một batch**. Chỉ tối ưu sau khi biết **cách provider tính giới hạn và đảm bảo kết quả từng item**.

## 15. Failover sang provider khác: chỉ khi nghiệp vụ cho phép

### 15.1. Failover không giống retry cùng provider

Nếu provider A đang lỗi, chuyển shipment sang C có thể tác động:

- Giá cước, thời gian giao, vùng phục vụ.
- Phương thức giao (COD, hàng lạnh, kích thước).
- Nghĩa vụ hợp đồng với người bán hoặc người nhận.
- Mã vận đơn và đường tracking.
- Trạng thái đã tạo ở A nhưng response bị mất.
- Các webhook/nhãn đã được cấp trước.

**Không tự chọn provider B chỉ vì A timeout**. Timeout có thể xảy ra sau khi A đã tạo vận đơn; failover ngay có thể tạo hai vận đơn ở hai hãng.

### 15.2. Quy trình failover an toàn hơn

1. Xác minh yêu cầu **cho phép đổi hãng** và có được user/đơn hàng đồng ý không.
2. Kiểm tra **cùng capability**: region, service level, COD, constraints, cước.
3. Xác nhận provider A **chưa tạo** hoặc có phương án hủy/compensate theo điều kiện đã xác minh.
4. Ghi lại **decision/selection version**, lý do failover và người/nguồn phê duyệt.
5. Tạo operation mới ở provider B theo cơ chế idempotency/trace đúng.
6. Cập nhật consumer bằng một state transition rõ, không thay carrier silently nếu contract cấm.

Nếu không thể xác định outcome ở A, có thể cần **tạm dừng chuyển hãng và đối soát**, chứ không tiếp tục với một provider khác để giữ latency.

### 15.3. Multi-provider routing cần policy có thể kiểm thử

Một routing policy có thể xét:

```text
eligibility = serviceRegion + packageType + merchantContract + auth
capability  = COD / cancel / pickupWindow / proofOfDelivery
health      = dependency error rate + circuit breaker + backlog
cost        = contractual price + expected retries
preference  = merchant-selected carrier + consent
```

Các chiều này không đồng nghĩa một công thức scoring duy nhất; **hard constraints** (quyền, hợp đồng, loại hàng không được giao) phải được kiểm tra trước tối ưu chi phí/latency.

### 15.4. Khi nào không có fallback?

Một thiết kế trưởng thành có thể kết luận **không provider nào khác thỏa điều kiện**. Khi đó API nên thông báo `UNAVAILABLE`/không hỗ trợ theo contract và hướng dẫn tiếp theo, không chọn một dịch vụ sai rồi tạo vận đơn để “giữ success rate”.

## 16. Bảo mật và quyền riêng tư khi vượt qua nhiều miền tin cậy

### 16.1. Một request qua hai lần xác thực không dùng chung một mô hình quyền

Sơ đồ:

```text
Seller (OAuth token)
   -> Public Shipping API (tenant + object-level authorization)
   -> Provider adapter (provider account + scopes)
   -> Carrier B (mTLS / SOAP signature)
```

Nền tảng phải xác thực người bán và kiểm tra quyền trên order/shipment. Adapter phải xác thực **với hãng B** bằng tài khoản và credential đã được cấp. **Không đưa bearer token của seller thẳng tới provider** nếu provider không có hợp đồng delegated authorization và không được tin cậy để nhận token đó.

Ngược lại, việc provider xác thực adapter bằng một API key **không chứng minh** seller có quyền tạo đơn của tenant khác. Đây là hai ranh giới quyền độc lập.

### 16.2. Bảng kiểm tra theo ranh giới

| Ranh giới | Rủi ro | Kiểm soát cần có |
| --- | --- | --- |
| Client → Public API | Token sai, giả tenant, sửa order người khác | Authn, object/field-level authz, input validation |
| Public API → Adapter | Truyền sai principal/tenant context | Trusted internal identity, explicit scope, không tin forwarded header ngoài biên |
| Adapter → Provider | Credential lộ, chọn nhầm provider account | Secret manager, mTLS/OAuth/key theo provider, account isolation |
| Provider → Webhook receiver | Chữ ký giả, replay, event sai account | Signature/source verification, replay/dedup, business auth |
| Queue/outbox → Worker | Tenant context bị giả, queue poisoning | Internal auth, schema validation, operation-to-tenant lookup |
| Logs/traces → Observability | PII/secret leak | Redaction, RBAC, retention, sampling có kiểm soát |
| Cache → Consumer | Cross-tenant, stale permission | Scoped key, auth trên read, no-store khi nhạy cảm |

**Không dùng một HTTP status đúng để suy rằng toàn bộ chuỗi quyền đúng.** Cần test từng boundary, cả tình huống cache hit và duplicate webhook.

### 16.3. Credential theo account/tenant không được lẫn

Provider có thể cấp một account cho cả nền tảng hoặc một account riêng cho mỗi merchant. Khi tạo request, adapter cần chọn account theo một **mapping nội bộ đáng tin**:

```text
verifiedTenantId
  -> merchant/providerAccount mapping (authorized)
  -> selectedProviderCredential
  -> provider-specific request
```

Không để client gửi:

```json
{
  "providerAccountId": "ACCOUNT-OTHER-TENANT"
}
```

rồi dùng trực tiếp để chọn credential. Nếu trường này được phép xuất hiện trong Public API, phải đối chiếu quyền với tenant/domain mapping.

### 16.4. Các kiểu dữ liệu cần giảm thiểu khi truyền ra provider

Hãng vận chuyển có thể cần tên, số điện thoại, địa chỉ và thông tin hàng. Đội tích hợp cần:

- Truyền **chỉ field thực sự cần cho dịch vụ đã được chọn**.
- Bảo vệ dữ liệu bằng TLS/mTLS theo hợp đồng, không giả rằng HTTPS giải quyết toàn bộ bảo mật trong storage/log.
- Biết vùng xử lý dữ liệu/retention và điều kiện chia sẻ với subcontractor.
- Tránh đưa token, thông tin thanh toán thừa hoặc dữ liệu nội bộ vào payload.
- Có chính sách xóa/điều chỉnh dữ liệu phù hợp pháp luật, hợp đồng và khả năng provider.
- Redact/loại bỏ PII trong lỗi, trace, audit exports và DLQ khi không cần thiết.

Nếu provider từ chối một request vì địa chỉ sai, error payload public nên chỉ ra **đường dẫn trường và mã lỗi được phép**, không công khai bản ghi địa chỉ đầy đủ của người nhận.

### 16.5. SSRF và endpoint provider do người dùng điều khiển

Nếu API cho phép khách cấu hình webhook URL hoặc provider endpoint tùy ý, server có thể bị lợi dụng gọi tới mạng nội bộ hoặc metadata service. Cần **policy chống SSRF**: xác thực/quyền để cấu hình, allowlist/destination controls khi phù hợp, xử lý redirect/DNS resolution, kiểm tra lại ở lúc kết nối và egress isolation.

Một URL do seller gửi **không mặc nhiên là provider chính thức**. Provider registry/adapter phải dựa vào cấu hình đã được xác thực, không để request tự chỉ tới một server lạ nhận bearer credential.

### 16.6. HTTP cache và signed URL

Response shipment có thể chứa địa chỉ và signed tracking URL. Cần đánh giá:

- Có thể cache trong shared proxy/CDN không?
- Tenant/principal/role/field projection có được xét không?
- URL hết hạn, bị thu hồi hoặc bị chia sẻ lại thì sao?
- Một CDN cache hit có bypass xác thực hoặc hạn sử dụng chữ ký không?
- Data retention có bao gồm cache/traces/backups không?

Một lựa chọn bảo thủ cho response riêng tư:

```http
Cache-Control: private, no-store
```

Chính sách cụ thể phải dựa vào classification và contract. `private` không tự kiểm tra quyền; `no-store` không xóa hết mọi bản đã được lưu từ trước.

## 17. Phiên bản hợp đồng provider và cách giữ ổn định API công khai

### 17.1. Nhà cung cấp có thể đổi API mà mình chưa kịp nâng client

Ví dụ hãng B phát hành SOAP v3:

- Đổi mã `E17` thành `E190`.
- Thêm một trạng thái giao hàng mới.
- Bắt buộc mã vùng kho trong request.
- Đổi signing algorithm và thời hạn chứng thư.
- Giảm giới hạn batch 50 xuống 20 mục.
- Thay tần suất polling được phép.

Đây có thể là breaking change **giữa provider và adapter** dù Public API `/v1` chưa đổi. Đội tích hợp phải phân biệt:

1. **Provider contract version** mà adapter triển khai.
2. **Internal canonical model version** nếu có thay.
3. **Public API contract version** còn được consumer hỗ trợ.

Không nâng version public một cách máy móc chỉ vì provider tăng version; cũng không giữ version public nếu hành vi public đã bị thay theo cách breaking.

### 17.2. Adapter làm vùng đệm tương thích, không phải nơi giấu rủi ro

Nếu hãng B đổi `E17` thành `E190` nhưng hai mã cùng nghĩa “địa chỉ ngoài vùng phục vụ”, adapter có thể map cả hai thành `ADDRESS_NOT_SERVICEABLE`, giữ Public API ổn định.

Nếu hãng B **ngừng cung cấp hủy**, adapter không thể giữ `cancel` thành công giả. Phải:

- Xác nhận thay đổi capability.
- Đánh giá consumer workflow bị ảnh hưởng.
- Cập nhật capability discovery/contract khi cần.
- Cung cấp migration/alternative và thông báo.
- Ngừng/giới hạn thao tác theo state/provider, không bịa kết quả.

### 17.3. Mở rộng rồi chuyển đổi

```mermaid
flowchart LR
    A["Provider announces change"] --> B["Diff capabilities + schema + behavior"]
    B --> C["Adapter vNext in sandbox"]
    C --> D["Contract + integration tests"]
    D --> E["Shadow/opt-in canary with safe traffic"]
    E --> F["Migrate provider account/region cohorts"]
    F --> G["Retire old adapter when safe"]
```

Một số provider dùng chung endpoint cho v2/v3, có thể phải thay đổi tại một ngày cố định. Khi đó vẫn cần **kiểm thử trước, feature flag/rollback có giới hạn và kế hoạch recovery**. Đừng giả rollback binary có thể đảo ngược event đã phát hoặc shipment đã tạo ở provider mới.

### 17.4. Contract test phía provider có vai trò gì?

Các bài kiểm thử có thể xác minh:

- Format request SOAP/XML hoặc REST/JSON đúng theo từng phiên bản.
- Authentication, mTLS, signature và key rotation.
- Cách provider báo thành công **thực sự** so với accepted/pending.
- Mapping status/error, subtype và version.
- Retry-After, quota, pagination, batch partial results.
- Webhook signature/raw body/timestamp/replay.
- Behavior khi timeout, response malformed hoặc field mới xuất hiện.

**Provider sandbox không nhất thiết giống production** về quota, latency, duplicate behavior hay eventual consistency. Vì vậy cần kết hợp contract tests với canary/telemetry và tài liệu được xác nhận, không coi sandbox PASS là chứng minh mọi failure mode.

### 17.5. Không tạo breaking change ở consumer khi chỉ thay adapter

Ví dụ thay hãng B REST v2 sang SOAP v3 có thể vẫn giữ Public API:

```http
POST /v1/shipments
GET  /v1/operations/{operationId}
GET  /v1/shipments/{shipmentId}
```

Nhưng phải kiểm chứng **status, body, idempotency, latency/timeout, retry, quota và authorization** vẫn đáp ứng. Một field public vẫn là `string` nhưng giờ chuyển từ **mã tracking đã xác nhận** thành **mã job chờ xử lý** là breaking **ngữ nghĩa** dù JSON Schema không đổi.

### 17.6. Compatibility matrix cần theo cả hai phía

| Test pairing | Vì sao cần |
| --- | --- |
| Client cũ + Public API mới | Bảo vệ backward compatibility |
| Client mới + Public API cũ | Khi rollout phân tán có thể xảy ra |
| Adapter cũ + provider API còn hỗ trợ | Baseline |
| Adapter mới + provider API mới | Target |
| Webhook sender mới + receiver của mình | Đảm bảo không mất event |
| Public API canary + worker cũ | Kiểm tra mixed deployment/queue schema |
| Worker mới + operation records cũ | Kiểm tra migration và replay |

Không phải mọi tổ hợp đều phải được hỗ trợ, nhưng **tổ hợp có thể xuất hiện** trong rollout phải có test hoặc routing policy ngăn chặn đáng tin.

## 18. Hiệu năng, caching và chi phí tích hợp

### 18.1. Cache giúp giảm quota nhưng phải giữ độ mới nghiệp vụ

Với provider B chỉ cho poll mỗi hai phút, API có thể cache trạng thái:

```json
{
  "id": "SHP-9027",
  "status": "IN_TRANSIT",
  "statusSource": "CARRIER_POLL",
  "statusObservedAt": "2026-11-27T08:58:00Z",
  "freshness": "STALE"
}
```

Tuy nhiên, không nên chọn `freshness="FRESH"` chỉ vì **Redis vừa được nạp lại**. Mức fresh/stale phải được định nghĩa theo **business requirement**, thời gian quan sát và provider update frequency.

### 18.2. Cache key có bao nhiêu chiều?

Một ví dụ:

```text
shipment-tracking:
  tenant=<verifiedTenant>
  shipment=<internalShipmentId>
  provider=<providerId>
  representation=<schemaVersion>
```

Đây là **mô tả key**, không nên xuất tên tenant/ID thực thành metric labels. Nếu response phụ thuộc principal/role, phải cân nhắc **authorization lại trên cache hit** hoặc không cache representation chung. Không dùng chung cache theo provider tracking code đơn lẻ nếu các tài khoản có thể trùng mã.

### 18.3. Không dùng dữ liệu cached để chốt quyết định không thể đảo ngược

Hiển thị ETA hoặc vị trí cuối có thể cho phép stale trong giới hạn. Nhưng:

- Tính phí cuối cùng có thể cần đối soát theo billing/currency/rounding policy.
- Quyết định hủy thành công cần bằng chứng từ provider.
- Quyết định tạo lại sau timeout cần kết quả tra cứu đáng tin.
- Cấp quyền xem shipment phải dựa trên tenant/resource assignment hiện tại.

**Một cache hit nhanh không tự là bằng chứng nguồn đã xác nhận điều kiện nghiệp vụ.**

### 18.4. Tổng chi phí khác với latency của một request

Một tích hợp có thể có chi phí:

| Chi phí | Tín hiệu |
| --- | --- |
| Provider API calls | Calls/operation, polling, retries |
| Hạ tầng integration | Queue, worker, connection pool, Redis |
| Dữ liệu lưu và audit | Operations/outbox, webhook inbox, retention |
| Egress/log/tracing | Payload size, traces, log events |
| Xử lý thủ công | Số operation cần reconciliation/exception |
| Sai nghiệp vụ | Duplicate shipment, charge correction, refund |

Một phương án “retry để tăng success rate” có thể làm **chi phí gấp nhiều lần và tạo duplicate**. Cần tối ưu tổng chi phí của **một ý định hoàn thành đúng**, không chỉ latency HTTP `202`.

## 19. Observability theo provider, operation và nguyên nhân

### 19.1. Tách ba mẫu số

| Mức | Đơn vị | Câu hỏi |
| --- | --- | --- |
| Public HTTP attempt | Request từ consumer | `POST /shipments` trả 2xx/4xx/5xx bao nhiêu? |
| Logical operation | Ý định được ghi bền vững | Bao nhiêu yêu cầu tạo/hủy đang pending, completed, uncertain? |
| Provider attempt | Lần gọi ra đối tác | Bị quota, timeout, SOAP Fault, HTTP error bao nhiêu? |

**Một logical operation có thể có nhiều HTTP attempts và nhiều provider attempts.** Không cộng ba số thành một “số vận đơn lỗi”. Nên có business outcome để biết số vận đơn thật sự tạo, bị trùng hoặc chưa xác minh.

### 19.2. Mẫu telemetry

```json
{
  "event": "provider.operation.attempt.completed",
  "timestamp": "2026-11-27T09:05:00Z",
  "operationType": "CREATE_SHIPMENT",
  "provider": "CARRIER-C",
  "adapterVersion": "adapter-c-v3",
  "resultClass": "TRANSPORT_TIMEOUT",
  "outcomeCertainty": "UNKNOWN_OUTCOME",
  "elapsedMs": 4510,
  "retryDecision": "RECONCILE_FIRST",
  "traceId": "3ab4c8e1a0d94e6aab9a448a5e33e991"
}
```

Đây là **sự kiện logging nội bộ minh họa**. Nên dùng route template, provider alias và error family làm **nhãn metrics có cardinality giới hạn**; operation ID, resource ID và key nhạy cảm chỉ lưu trong logs/traces có quyền khi cần.

### 19.3. Những SLI thực sự phản ánh khả năng tích hợp

| SLI/metric | Vì sao quan trọng |
| --- | --- |
| End-to-end operation completion latency | Đo từ accepted đến terminal, không chỉ thời gian HTTP |
| Confirmed operation success ratio | Bao nhiêu intent được hoàn thành đúng |
| Unknown outcome count + max age | Có bao nhiêu việc chưa được đối soát |
| Provider rate-limit ratio | Có vượt quota, cần traffic shaping không? |
| Provider timeout/error rate | Upstream hay adapter đang suy giảm? |
| Duplicate side-effect count | Phát hiện lỗi gây tính phí/tạo trùng |
| Webhook/poll lag | Trạng thái được quan sát muộn tới mức nào? |
| Status mapping mismatch count | Provider đổi mã hoặc schema bất ngờ? |
| Backlog age theo provider | Hệ thống có khả năng hoàn tất đúng hạn không? |
| Cross-tenant authorization violations | Bảo vệ quyền riêng tư |
| Reconciliation success/time | Mất bao lâu xử lý kết quả chưa rõ? |

Một API có **100% `202 Accepted`** nhưng worker đứng yên trong nhiều giờ không thể được coi là vận hành tốt nếu hợp đồng yêu cầu lệnh phải được hoàn thành trong thời hạn.

### 19.4. Nhóm theo provider nhưng không lộ danh tính người dùng

Giữ metric labels như:

```text
provider_class = "carrier_a" | "carrier_b" | "carrier_c"
operation = "create" | "cancel" | "query"
result_class = "success" | "timeout" | "rate_limited" | "contract_error"
region = "vn-south" | "vn-north"
```

Nếu hệ thống có hàng nghìn account provider, **đừng đưa provider account ID làm label cho mọi metric**. Với điều tra account cụ thể, dùng logs/trace có kiểm soát và truy vấn theo ID nội bộ bảo mật.

### 19.5. Alerting phải trỏ tới bước xử lý

Ví dụ:

- `PROVIDER_CONTRACT_MISMATCH` tăng sau provider release → mở mapping/adapter contract tests, owner integration.
- Quota provider B gần cạn → kiểm tra poll schedule và fairness; không retry 429 dồn dập.
- Unknown outcomes quá deadline → truy vấn provider/reference, tạo ticket reconciliation.
- Webhook signature invalid tăng → kiểm secret rotation, signing input; không tắt verification.
- Cross-tenant response từ cache → security containment và incident workflow, không chờ TTL.

**Đừng khẳng định root cause từ một status code.** Một `503` có thể do provider, adapter, queue hoặc chính sách circuit breaker, cần traces/logs/dependency metrics để kiểm chứng.

## 20. Kiểm thử hợp đồng qua adapter và trong điều kiện lỗi

### 20.1. Một sandbox “tạo thành công” không đủ bảo vệ tích hợp

Một test gọi hãng A với request hợp lệ, nhận tracking ID rồi PASS chỉ chứng minh **happy path**. Để bảo vệ ranh giới nhiều hệ thống, cần kiểm tra:

1. **Cú pháp protocol:** REST/JSON, SOAP/XML, headers, media type, signature.
2. **Ngữ nghĩa dữ liệu:** unit, precision, timezone, nullability, status/subcode.
3. **Giới hạn:** quota, concurrency, batch size, payload size, timeout.
4. **State lifecycle:** accepted, pending, succeeded, failed, cancelled và unknown.
5. **Bảo mật:** credential, tenant mapping, field permissions, webhook authenticity.
6. **Độ tin cậy:** retry, duplicate delivery, commit rồi mất response, reconciliation.
7. **Khả năng tương thích:** provider contract mới, consumer cũ, mixed adapter versions.
8. **Vận hành:** correlation, quotas, backlog, alerts, error taxonomy.

### 20.2. Phân tầng kiểm thử

| Tầng | Bài test phù hợp | Giới hạn không tự chứng minh |
| --- | --- | --- |
| Mapping unit tests | Chuyển đổi field/unit/status/error code, validation | Provider thật có tuân protocol không? |
| Adapter/provider contract tests | Format SOAP/REST, auth, request/response fixtures | Load/retry/prod behavior hoàn toàn giống sandbox |
| Orchestration integration | Durable intent, outbox, queue, state machine, idempotency | Provider thật sẽ không có behavior lạ |
| Consumer-driven contract | SDK cũ hiểu Public API, code/error compatibility | Domain invariants mà consumer chưa khai báo |
| Failure injection | Timeout trước/sau commit, crash, out-of-order events | Mọi sự cố mạng hiếm |
| Performance/load | Quota, concurrency, queue saturation, bulkhead | Đúng giá, đúng quyền nếu không assert |
| Security/privacy tests | Cross-tenant, secrets, webhook replay, cache isolation | Tất cả rủi ro bảo mật chưa mô hình |
| Canary/operations | Behavior trên account/vùng cho phép trong production | Mọi consumer và sự cố hiếm đều sẽ xuất hiện |

### 20.3. Ma trận 60 trường hợp kiểm thử

Ma trận sau dùng các ID ổn định để chuyển thành test. **Kết quả kỳ vọng phải gắn với contract từng provider và Public API đã công bố**, không nên copy assertion như một chuẩn chung.

| ID | Nhóm / kịch bản | Điều cần chứng minh | Mức |
| --- | --- | --- | --- |
| `XS-01` | A tạo shipment và trả provider ID ngay | Chuyển thành kết quả/domain state đúng, không nhầm với operation ID | P0 |
| `XS-02` | B chỉ nhận job, chưa tạo shipment | Không báo `CREATED` hay `201` giả | P0 |
| `XS-03` | C timeout sau khi nhận body | Outcome `UNKNOWN`/reconciliation, không tạo ý định mới | P0 |
| `XS-04` | Provider không có mã tham chiếu lúc đầu | `providerReference` vắng/`null` đúng semantics | P1 |
| `XS-05` | Provider reference trùng giữa hai account | Mapping không liên kết nhầm shipment | P0 |
| `XS-06` | Provider trả ID có leading zero | Không ép sang number làm đổi ID | P1 |
| `XS-07` | Trọng lượng kg → gram | Đúng đơn vị, precision và rounding policy | P1 |
| `XS-08` | Tiền minor units vs decimal | Không mất đơn vị, currency, rounding | P0 |
| `XS-09` | ETA chỉ có ngày | Không tự tạo timestamp chính xác giả | P1 |
| `XS-10` | Provider trả timezone không rõ | Không giả mốc UTC khi chưa đủ chứng cứ | P1 |
| `XS-11` | Tên người nhận dài hơn giới hạn B | Validation/quy trình hợp lệ, không âm thầm truncate | P1 |
| `XS-12` | Address provider cần mã quận | Không bịa district ID hoặc giao sai địa chỉ | P0 |
| `XS-13` | B status `8` + subtype delivered | Map `DELIVERED` khi đã xác nhận | P1 |
| `XS-14` | B status `8` + subtype exception | Không map thành `DELIVERED` | P0 |
| `XS-15` | Event C `IN_TRANSIT` đến sau `DELIVERED` | Không làm lùi state trái policy | P0 |
| `XS-16` | Provider correction event hợp lệ | Có workflow xác minh/đính chính | P1 |
| `XS-17` | Source timeout khi GET trạng thái | Không biến “unknown” thành `CANCELLED` hoặc `NOT_FOUND` | P0 |
| `XS-18` | B code `E17` + `NO_ROUTE` | Canonical `ADDRESS_NOT_SERVICEABLE` | P1 |
| `XS-19` | B code `E17` + `BAD_FORMAT` | Canonical `INVALID_ADDRESS` | P1 |
| `XS-20` | C HTTP 200 nhưng body `success=false` | Không báo tạo/hủy thành công | P0 |
| `XS-21` | Provider trả error code chưa biết | Không tự map sang success; phát hiện contract drift | P0 |
| `XS-22` | Provider trả malformed XML/JSON | Có lỗi adapter/contract, không ghi shipment giả | P1 |
| `XS-23` | Provider B trả `429` | Backoff, quota budget, không retry bão | P1 |
| `XS-24` | Concurrency C tối đa 8 | Adapter không vượt cap theo account | P1 |
| `XS-25` | 1 tenant chiếm đa số traffic B | Fairness ngăn starvation tenant khác theo policy | P1 |
| `XS-26` | 1.200 pending shipments cần poll | Poll schedule không vượt quota/độ mới cam kết | P1 |
| `XS-27` | Queue backlog đạt admission limit | Backpressure đúng, không `202` giả | P0 |
| `XS-28` | Worker B crash sau durable accept | Operation còn và được recovery | P0 |
| `XS-29` | Outbox event được giao lặp | Worker không tạo side effect trùng | P0 |
| `XS-30` | Idempotency key cùng body lặp lại | Cùng logical operation, không trùng shipment | P0 |
| `XS-31` | Idempotency key cùng key khác body | Conflict theo contract; không reuse ý định sai | P0 |
| `XS-32` | Hai POST cùng key đến đồng thời | Atomic dedup trong operation store | P0 |
| `XS-33` | C commit rồi mất response | Tra cứu/reconcile trước khi retry gửi mới | P0 |
| `XS-34` | C reference lookup trả chưa thấy do lag | Không tự kết luận chắc chắn chưa tạo | P0 |
| `XS-35` | C lookup vượt thời hạn cho phép | Chuyển exception/manual review có owner | P0 |
| `XS-36` | Gateway timeout trước server response | Không khẳng định DB/provider chưa commit | P0 |
| `XS-37` | Client cancel connection giữa provider call | Vẫn bảo toàn state để reconciliation | P0 |
| `XS-38` | Circuit breaker C mở | Không làm A/B mất capacity chung ngoài giới hạn | P1 |
| `XS-39` | Half-open probe của C | Không tạo shipment ngoài ý định | P0 |
| `XS-40` | B không hỗ trợ hủy ở trạng thái cụ thể | Lỗi capability rõ, không báo `CANCELLED` | P0 |
| `XS-41` | B hủy async, mới accepted | `CANCEL_REQUESTED`, chưa thành `CANCELLED` | P0 |
| `XS-42` | Hai thao tác hủy cùng shipment | State/idempotency theo contract, không gửi lệnh bừa | P1 |
| `XS-43` | Provider A outage, yêu cầu failover | Chỉ chuyển khi service/consent/capability hợp lệ | P0 |
| `XS-44` | Provider A outcome unknown, định chuyển C | Không tạo hai shipment ở hai hãng | P0 |
| `XS-45` | Provider B batch 50 nhưng client gửi 100 | Chia batch hoặc từ chối theo contract, không mất item | P1 |
| `XS-46` | Batch có một item failed và một unknown | Partial result đúng từng item | P0 |
| `XS-47` | Retry batch khác key | Không lặp item thành công ngoài policy | P0 |
| `XS-48` | Webhook chữ ký giả | Từ chối, không cập nhật resource | P0 |
| `XS-49` | Webhook replay cùng event ID | Không chạy side effect lần hai | P0 |
| `XS-50` | Webhook ký đúng nhưng sai provider account | Không đổi shipment sai tenant/account | P0 |
| `XS-51` | Caller tenant B chọn credential của tenant A | Bị chặn; không gọi provider với account A | P0 |
| `XS-52` | Carrier API key xuất hiện trong lỗi/log | Redaction/secret handling bắt buộc | P0 |
| `XS-53` | Shipment có PII được cache ở edge | Không rò sang principal khác | P0 |
| `XS-54` | GET status lấy cache cũ | `asOf` không bị làm mới giả | P1 |
| `XS-55` | Provider B nâng status/error contract | Contract test phát hiện unmapped/changed semantics | P1 |
| `XS-56` | Adapter mới với worker cũ chạy đồng thời | Queue/job schema tương thích hoặc routing chặn tổ hợp | P1 |
| `XS-57` | Provider new signing algorithm | Key rotation/version migration đúng; không tắt verify | P0 |
| `XS-58` | HTTP `202` nhưng operation store chưa commit | Test chặn báo accepted sai | P0 |
| `XS-59` | Tất cả HTTP 202 nhưng worker failed | Observability báo workflow failure độc lập HTTP status | P0 |
| `XS-60` | Sau recovery 503 giảm nhưng còn unknown outcomes | Incident chưa đóng khi thiếu đối soát/owner | P0 |

### 20.4. Oracle cần kiểm tra ngoài HTTP status

Đối với một test như `XS-33`, cần đối chiếu:

```text
HTTP attempts:          có thể > 1
Logical operation IDs:  1 trong phạm vi idempotency
Provider creations:     1 nếu đã xác minh
Billing side effects:   không có bản trùng ngoài contract
Operation state:        SUCCEEDED hoặc RECONCILING theo chứng cứ
```

Không chấp nhận một test chỉ assert `HTTP 200`/`202` khi nhiệm vụ cần chứng minh **không tạo trùng, không mất dữ liệu và không cấp sai quyền**.

### 20.5. Gherkin kiểm thử ranh giới

```gherkin
Feature: Tích hợp carrier khác hợp đồng nhưng không làm sai Public API

  Scenario: Provider B chỉ nhận việc tạo vận đơn
    Given provider B trả một job reference chưa có tracking code
    And Public API cam kết quy trình tạo shipment bất đồng bộ
    When consumer POST /v1/shipments hợp lệ
    Then API chỉ trả 202 sau khi operation đã lưu bền vững
    And không tạo provider tracking ID giả
    And consumer có thể GET operation để biết kết quả

  Scenario: Provider C mất phản hồi sau khi đã tạo shipment
    Given provider C đã commit một shipment cho clientReference R
    And kết nối bị mất trước khi adapter nhận response
    When client retry cùng Idempotency-Key K
    Then hệ thống trả về cùng logical operation
    And adapter đối soát theo reference R trước khi thử lại lệnh tạo
    And không tạo shipment thứ hai do timeout đơn thuần

  Scenario: Mã status của B cần xét subtype
    Given provider B trả statusCode 8 và subtype EXCEPTION
    When adapter ánh xạ response
    Then canonical status là EXCEPTION
    And status không là DELIVERED

  Scenario: Caller không thể chọn provider account của tenant khác
    Given tenant A có provider account PA
    And tenant B không có quyền dùng account PA
    When tenant B gửi request tự khai providerAccountId PA
    Then API không sử dụng credential PA để gọi provider
    And không có tài nguyên của tenant A bị thay đổi

  Scenario: Hủy đã được tiếp nhận nhưng chưa hoàn tất
    Given provider B chỉ xử lý cancel bất đồng bộ
    When adapter nhận ACK của yêu cầu hủy
    Then operation được ghi CANCEL_REQUESTED hoặc trạng thái tương đương
    And shipment không bị đánh dấu CANCELLED cho đến khi xác minh thành công

  Scenario: Batch có hai item kết quả khác nhau
    Given batch chứa item A1 đã tạo và item A2 có kết quả chưa rõ
    When consumer GET batch operation
    Then item A1 có trạng thái SUCCEEDED
    And item A2 còn RECONCILING
    And consumer không được hướng dẫn retry toàn batch bằng key mới

  Scenario: Failover không được thực hiện khi provider cũ chưa xác minh
    Given provider A có thể đã tạo shipment trước timeout
    And không có bằng chứng chắc chắn A chưa tạo
    When policy xem xét chuyển sang provider C
    Then hệ thống không tự tạo vận đơn thứ hai ở C
    And operation được đưa vào quy trình đối soát trước failover
```

Các scenario trên chỉ được coi là đã kiểm thử khi runner có **fixture, adapter fake/provider sandbox đáng tin, fault injection và assertions ở operation store/outbox/provider state**. Bản Gherkin tự thân không chứng minh hành vi production.

## 21. Case study: triển khai hãng B có hạn mức 60 request/phút

### 21.1. Yêu cầu tích hợp

Một đội cần thêm hãng B cho 500 người bán:

- Hãng B dùng SOAP và tạo vận đơn bất đồng bộ.
- Tối đa 60 requests/phút/account và không hỗ trợ webhook; chỉ poll.
- Một số mã trạng thái dùng cả status code lẫn subtype.
- Hãng B không có idempotency key chính thức nhưng hỗ trợ client reference duy nhất **trong phạm vi account theo tài liệu giả định**.
- Query theo client reference có thể chưa phản ánh lệnh tạo ngay tức thời.
- Bảo mật bằng mTLS và chữ ký message do nhà cung cấp quy định.
- Công việc phải tích hợp vào Public API đang dùng ở A mà **không làm SDK cũ hiểu nhầm**.

Đây là **bối cảnh bài tập thiết kế**, không phải mô tả hành vi của hãng vận chuyển thực tế.

### 21.2. Đừng bắt đầu bằng `POST` gọi SOAP đồng bộ

Một thiết kế dễ lỗi:

```text
HTTP POST /shipments
 -> create SOAP request
 -> wait 20 seconds for provider
 -> if no response: return 500
 -> if provider accepted: return 201 and fake trackingId
```

Nó có ít nhất bốn vấn đề:

1. `201`/tracking ID **không phản ánh kết quả đã tạo thật**.
2. Chờ 20 giây làm cạn worker ở peak.
3. `500` sau timeout làm client retry trong khi provider có thể đã nhận.
4. Không có durable intent để đối soát nếu process crash.

### 21.3. Thiết kế đề xuất

```mermaid
sequenceDiagram
    autonumber
    participant C as ERP consumer
    participant A as Public API
    participant D as Operation DB + Outbox
    participant Q as Queue
    participant W as Carrier B Worker
    participant B as Provider B
    C->>A: POST shipment + Idempotency-Key K
    A->>A: Authenticate, authorize, validate
    A->>D: Transaction: durable intent + outbox
    D-->>A: COMMIT
    A-->>C: 202 + operation OP-731
    D->>Q: Outbox publisher delivers job
    Q->>W: Job OP-731
    W->>W: Provider-specific rate/concurrency guard
    W->>B: Signed SOAP create + reference R
    B-->>W: ACK provider job B-JOB-19
    W->>D: Store provider job ref/state
    W->>B: Poll status according to quota
    B-->>W: Created B-CASE-7281
    W->>D: Mark operation SUCCEEDED + shipment mapping
    C->>A: GET /v1/operations/OP-731
    A->>D: Read authorized operation
    D-->>A: SUCCEEDED + resource
    A-->>C: Final operation representation
```

Lệnh `POST` public không cần mở HTTP connection chờ SOAP job hoàn tất. Worker có **quota budget** và status polling, còn Public API chỉ hứa những gì operation store và workflow có thể bảo đảm.

### 21.4. Ví dụ quy tắc chuyển đổi trong adapter

Pseudocode định hướng:

```text
function createShipmentAtB(operation):
    assert operation.hasVerifiedTenantAndProviderAccount()
    assert operation.hasDurableIntent()

    request = mapCanonicalToSoap(operation.payload)
    validateProviderSpecificConstraints(request)

    rateLimiter.acquire(providerAccount, "create", withinBudget)

    try:
        response = soapClient.sendSignedCreate(
            request,
            clientReference = operation.reference,
            deadline = providerCallDeadline
        )
    catch ErrorWithUncertainSendState:
        operation.markReconciliationRequired()
        return

    if response.isAcceptedJob:
        operation.recordProviderJobReference(response.jobReference)
        operation.markPending()
        return

    if response.isKnownBusinessRejection:
        operation.markFailed(mapKnownBusinessError(response))
        return

    operation.markReconciliationRequired()
```

Đây là **mã giả**, không phải SOAP client, transaction hoặc retry implementation sẵn chạy. Trong hệ thống thật cần bảo vệ atomic state transitions, correlation và những lỗi trước/sau khi gửi mà client library có thể/không thể phân biệt.

### 21.5. Nếu B đột ngột trả mã status chưa biết?

Không tự ánh xạ mọi mã lạ sang `IN_TRANSIT`. Một chính sách an toàn có thể:

1. Ghi `PROVIDER_CONTRACT_MISMATCH` trong telemetry nội bộ.
2. Giữ trạng thái chuẩn hóa **cuối cùng đã xác minh**, cùng `statusObservedAt`.
3. Đánh dấu cần refresh/reconciliation nếu trạng thái không thể xác định.
4. Không thực hiện state transition gây side effect cho tới khi mapping được xác nhận.
5. Bổ sung fixture và test, phát hành adapter version cập nhật.

Nếu provider trả dữ liệu nhạy cảm lạ, không lưu hoặc trả thẳng field đó chỉ vì “có trong payload mới”.

### 21.6. Phân tích năng lực vận hành

Giả sử 500 người bán tạo tổng 240 shipment/phút trong một đợt cao điểm, vượt quota B 60 req/phút/account **ngay cả khi không poll**. Hệ thống cần:

- Một hoặc nhiều account theo hợp đồng thực; không giả có thể tự tạo nhiều account để né quota.
- Queue/admission limit và thỏa thuận về **thời gian hoàn thành**.
- Fairness giữa người bán, ưu tiên tác vụ cần đối soát.
- Giảm polling bằng batch nếu provider thực sự hỗ trợ, nhưng không bỏ nghiệp vụ cập nhật theo contract.
- Cảnh báo backlog age/unknown outcome và kế hoạch khi vượt SLA.
- Không nói với consumer rằng vận đơn “đã tạo” chỉ vì đã nằm trong queue.

**Kết luận của case study:** một API thống nhất có thể làm trải nghiệm consumer nhất quán bằng **durable operations và canonical model**, trong khi việc gửi SOAP/poll/quota nằm ở adapter/worker. “Nhất quán” ở đây là nhất quán **về hợp đồng và trạng thái thật**, không phải buộc mọi provider có latency hoặc khả năng giống nhau.

## 22. Bài tập: tích hợp nhà cung cấp thanh toán có hợp đồng khác biệt

### 22.1. Bối cảnh

Một Payment API phục vụ các ứng dụng của sàn. Hai provider giả định:

| Thuộc tính | Provider P | Provider Q |
| --- | --- | --- |
| Tạo payment | Đồng bộ, trả transaction ID | Bất đồng bộ, trả job ID |
| Capture | Có thao tác capture riêng | Auto-capture khi authorize |
| Refund | Có idempotency key | Không hỗ trợ key, có lookup theo merchant reference |
| Currency | Hỗ trợ VND minor units | Hỗ trợ decimal amount với 2 chữ số thập phân |
| Trạng thái | `AUTHORIZED`, `CAPTURED`, `REFUNDED` | `PENDING`, `PAID`, `REVERSING`, `REVERSED` |
| Webhook | HMAC signed, at-least-once | Chỉ callback khi xử lý xong, có retry |
| Quota | 300 req/phút | 30 req/phút/account |
| Refund unknown outcome | Query theo transaction ID | Lookup theo merchant reference có thể trễ |

Giả định merchant muốn API công khai có:

```text
POST /v1/payments
GET  /v1/operations/{operationId}
GET  /v1/payments/{paymentId}
POST /v1/payments/{paymentId}/capture
POST /v1/payments/{paymentId}/refunds
```

### 22.2. Câu hỏi

1. Có nên hứa `POST /payments` luôn trả payment đã `CAPTURED` ngay không? Vì sao?
2. Provider Q auto-capture, vậy `POST /payments/{id}/capture` có thực hiện được cho Q không? API công khai nên mô tả capability nào?
3. Số tiền `12345` VND minor units và `123.45` decimal amount có thể bị nhầm như thế nào khi chuyển đổi?
4. Provider P trả `AUTHORIZED` còn Q trả `PAID`; có thể map cả hai thành `PAID` không?
5. Khi Q refund timeout sau khi nhận request, vì sao một retry với merchant reference mới nguy hiểm?
6. Nếu Q lookup theo reference trả not found ngay, có thể xác nhận refund chưa thực hiện không?
7. Quota 30 req/phút/account sẽ ảnh hưởng polling/refund reconciliation thế nào?
8. Có cần operation store và outbox cho Q không? Lệnh `202` hứa điều gì?
9. Webhook Q không cung cấp chữ ký theo giả định thì cần giải pháp xác thực nguồn phù hợp nào?
10. Nếu P bị outage, có được chuyển payment đã `AUTHORIZED` sang Q không?
11. Một consumer cũ gọi `capture` cho tất cả payments sẽ bị ảnh hưởng ra sao nếu provider Q được thêm vào?
12. Nếu SDK cũ không biết trạng thái `REVERSING`, cần gì trước khi gửi nó ra Public API?
13. Nếu webhook `PAID` tới sau webhook `REVERSED`, phải xử lý theo điều kiện gì?
14. Khi provider trả HTTP 200 với body `result=REJECTED`, adapter nên đánh giá thế nào?
15. Hãy lập 15 case kiểm thử theo capability, tính đúng tiền, auth, retry, unknown outcome, failover và event ordering.
16. Đề xuất 5 SLI/alerts riêng cho payment/refund ngoài HTTP 5xx.
17. Thiết kế một record reconciliation cho refund không xác định kết quả, gồm owner, deadline và reference.
18. Khi nào cần version mới/consumer opt-in thay vì “ẩn” khác biệt Q dưới cùng contract P?

### 22.3. Gợi ý phân tích

**Câu 1–2:** Payment P và Q khác cả lifecycle. Không nên hứa đã capture khi Q mới accepted hoặc P mới authorized. Nếu Q auto-capture, một thao tác capture riêng có thể là **không áp dụng** hoặc phải trả kết quả theo contract riêng với nghĩa đã xác minh; không báo đã capture lần nữa khi không có hiệu ứng thật.

**Câu 3–4:** Money phải có currency, unit và rounding policy. `AUTHORIZED` là authorization chưa capture; không đồng nghĩa `CAPTURED`/`PAID`. Cần state machine public đủ biểu đạt hoặc version/operation-specific semantics.

**Câu 5–8:** Không retry refund thiếu idempotency khi kết quả chưa rõ. Lookup có độ trễ không chứng minh chưa refund. Dùng durable intent, reconciliation và quota-aware schedule; `202` chỉ là accepted theo contract.

**Câu 9–13:** Xác thực webhook theo cơ chế được thỏa thuận và được tin, với replay/dedup/business authorization. Chuyển payment đã có side effect sang provider khác **không** chỉ là retry; có thể cần void/refund/compensation đúng quy trình. Event out-of-order cần sequence/state evidence; SDK phải xử lý trạng thái mới an toàn.

**Câu 14–18:** Phải parse business result, không chỉ HTTP status. Ma trận test cần cả negative/concurrency và source-of-truth assertions; payment integrity là hard gate. Nếu khác biệt gây đổi semantics công khai, cần migration/version, không “map đại” trong adapter.

## 23. Những thiết kế dễ mắc lỗi

| Cách làm sai | Vì sao nguy hiểm | Phương án đúng hơn |
| --- | --- | --- |
| Copy nguyên DTO của hãng A làm Public API | Mọi nhà cung cấp khác thành “ngoại lệ”, consumer bị khóa vào A | Canonical domain model có contract riêng |
| Gộp mọi status provider vào `SUCCESS`/`FAILURE` | Mất trạng thái pending/unknown, tạo quyết định sai | State machine tường minh và độ chắc chắn kết quả |
| Xem `HTTP 200` của provider là business success | Body có thể báo rejected/pending | Parse response theo documented semantics |
| Trả `201` khi provider mới accepted | Consumer nghĩ resource đã sẵn sàng | `202` + durable operation/polling khi phù hợp |
| Bịa tracking ID khi provider chưa cấp | Tra cứu và billing sai | Tách operation ID và provider ID |
| Timeout đồng nghĩa provider chưa commit | Dễ tạo duplicate | Outcome unknown, lookup/reconcile |
| Tự retry POST tới provider không có idempotency | Double charge/double shipment | Same intent, provider lookup, exception workflow |
| Client được tự chọn account/token provider | Cross-tenant credential misuse | Trusted mapping theo verified tenant |
| Cắt tên/địa chỉ cho vừa giới hạn | Thông tin giao hàng sai | Validation hoặc quy trình xác nhận phù hợp |
| Đổi ngày thành timestamp 00:00Z | Tạo độ chính xác giả | Date-only/precision rõ ràng |
| Poll mỗi giây vì muốn realtime | Vượt quota, tăng chi phí, nhận 429 | Rate-aware schedule và `asOf` |
| Một pool kết nối cho mọi carrier | C lỗi làm A/B bị tê liệt | Bulkhead và capacity budget riêng |
| Xem queue có job là provider đã tạo | `202` bị hiểu thành completed | Durable accept vs terminal outcome |
| Bỏ qua webhook event trùng mà không ghi bền vững | Retry/concurrency vẫn xử lý lại | Durable inbox + atomic dedup |
| Ký đúng webhook nghĩa event có quyền trên mọi tài nguyên | Có thể cập nhật sai account/tenant | Business authorization sau xác minh sender |
| Mapping status chỉ theo số, bỏ subtype | `EXCEPTION` thành `DELIVERED` | Mapping theo ngữ cảnh và state machine |
| Failover ngay khi A timeout | Hai provider cùng tạo shipment/payment | Reconcile A trước khi đổi provider |
| Gắn `asOf=now` khi copy cache | Biến dữ liệu cũ thành “mới giả” | Mốc quan sát tại nguồn |
| Đổi provider API version trực tiếp không test | Schema, auth, quota, status khác | Adapter contract tests + canary |
| Đếm HTTP `202` là giao dịch thành công | Worker có thể failed sau đó | Workflow completion metrics |
| Log toàn bộ SOAP envelope có PII/secret | Rò rỉ dữ liệu nhạy cảm | Redaction, access control, retention |
| Nối thẳng XML Fault vào response công khai | Lộ account/host/stack; client khó xử lý | Stable public error codes và internal diagnosis |
| Dùng `DELETE` như thao tác hủy lúc nào cũng thành công | Provider có thể không hỗ trợ hủy | Capability/state-aware contract |
| Coi một sandbox PASS là production SLA | Quota, latency, dữ liệu và tính đồng thời khác | Kết hợp contract, fault, load, canary |

## 24. Checklist thiết kế trước khi kết nối một nhà cung cấp mới

### 24.1. Khảo sát năng lực và hợp đồng

1. **Đã có capability matrix** theo provider, account, region, service level và trạng thái?
2. **Đã phân loại** supported/conditional/unsupported/unknown cho mỗi thao tác?
3. **Đã xác định nguồn có thẩm quyền** của shipment/payment state, giá, tracking, quyền và operation?
4. **Đã đọc đúng protocol và semantics** success/accepted/pending/rejected, không chỉ status HTTP?
5. **Đã nêu các giới hạn** quota, burst, concurrency, batch, payload size, timeout, retention?
6. **Đã ghi rõ những điều chưa được provider bảo đảm**, thay vì mặc định có idempotency/realtime?

### 24.2. Thiết kế contract và adapter

7. Public API có canonical model, version và định nghĩa field **không phụ thuộc provider cụ thể**?
8. Provider ID, internal ID, operation ID, business reference và idempotency key được phân biệt?
9. Unit/currency/precision/timezone/rounding/encoding có mapping kiểm chứng được?
10. Unknown/missing/not-applicable/source-unavailable được biểu diễn đúng, không default giả?
11. Trạng thái và subcode của provider được map vào **state machine đúng ngữ nghĩa**?
12. Public error code/hướng xử lý được phân biệt với nội bộ SOAP Fault/stack trace?
13. Client biết capability khác biệt khi nó ảnh hưởng **lựa chọn dịch vụ hoặc hành động người dùng**?
14. Thay đổi provider version có đường adapter test/migration và không làm breaking Public API âm thầm?

### 24.3. Độ tin cậy và hiệu năng

15. Lệnh async chỉ trả `202` sau **durable accept**, có operation lookup và terminal states?
16. Retry có owner/budget, idempotency scope/TTL và quy tắc same-payload?
17. Provider không có idempotency được bổ sung lookup/reconciliation hoặc giới hạn cam kết trung thực?
18. Timeout sau gửi có được đánh dấu **UNKNOWN_OUTCOME** thay vì failed giả?
19. Có outbox/inbox/unique constraints để xử lý event/job lặp trong phạm vi bảo đảm?
20. Quota/rate limit, concurrency, fairness, backpressure và bulkhead được thiết kế theo provider?
21. Polling/webhook freshness, `asOf` và status availability được công bố phù hợp?
22. Batch có per-item result/idempotency, không giả atomic xuyên provider?
23. Failover chỉ xảy ra khi capability/consent/nguồn cũ đã được kiểm chứng?
24. Có compensation/reconciliation cho side effects không thể rollback trực tiếp?

### 24.4. Bảo mật, dữ liệu và kiểm chứng

25. Client auth và provider auth được tách; account/credential mapping theo verified tenant?
26. Object-level/field-level authorization được kiểm ở mọi request, webhook, worker và cache hit?
27. Credential, SOAP signature, mTLS, API key rotation và secret storage đúng provider contract?
28. Chỉ chia sẻ PII cần thiết; logs/traces/DLQ/cache có redaction, quyền và retention?
29. Có cơ chế chống SSRF khi destination URL có thể cấu hình, và kiểm soát egress?
30. Có test mapping dữ liệu/status/error, old-client compatibility, timeout sau commit, duplicate events và out-of-order?
31. Có fault/load tests cho quota, pool saturation, provider unavailable và queue backpressure?
32. Có metrics theo **HTTP attempt, logical operation, provider attempt và business outcome**?
33. Unknown outcomes có owner, deadline, dashboard và quy trình đối soát?
34. Có runbook, canary/stop criteria, rollback/forward fix và kế hoạch phục hồi dữ liệu?
35. Bằng chứng test có gắn với **phiên bản contract, adapter, provider account/environment và candidate build**?

## 25. Tổng kết

Thiết kế API khi tích hợp nhà cung cấp **có giới hạn hoặc hợp đồng khác biệt** không phải bài toán đổi tên field và chuyển JSON sang XML. Đó là quá trình xây dựng **ranh giới hợp đồng** giữa nhu cầu của consumer và các năng lực có thể xác minh của hệ thống ngoài: **giao thức, dữ liệu, trạng thái, quyền, thời gian, quota, retry, tính nhất quán và điều kiện xử lý lỗi**.

Một **anti-corruption layer** cùng canonical model giúp giữ Public API ổn định, nhưng không thể tự tạo ra capability mà provider không có. Khi hãng chỉ accepted, API phải nói pending; khi timeout sau gửi, phải nói chưa xác minh; khi hãng không thể hủy, không được báo đã hủy; khi có hạn mức, phải điều phối tải thay vì retry vô hạn. Cùng với đó, **durable operations, idempotency, outbox/inbox, reconciliation, capability discovery và security boundary** giúp bảo vệ tác dụng nghiệp vụ giữa nhiều hệ thống.

Cuối cùng, khả năng tích hợp bền vững được chứng minh bằng **hợp đồng rõ ràng, ma trận kiểm thử có oracle, quan sát đúng logical outcome, migration/versioning có kiểm soát và quy trình vận hành có owner**. Một API thống nhất chỉ thực sự có chất lượng khi nó **giúp các bên giao tiếp nhất quán mà không che giấu giới hạn hoặc đánh đổi tính đúng đắn, quyền riêng tư và độ tin cậy của nghiệp vụ**.






