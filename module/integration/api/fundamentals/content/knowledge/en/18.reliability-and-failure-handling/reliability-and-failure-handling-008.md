# Phân biệt fallback hợp lệ với việc trả dữ liệu gây hiểu nhầm

## 1. Hệ thống vẫn trả 200 OK, nhưng người dùng có nhận được sự thật không?

Một ứng dụng đối tác gọi `GET /v1/orders/ORD-5831`. Orders API đọc được đơn hàng từ cơ sở dữ liệu, nhưng **Shipping API đang không phản hồi**, khiến hệ thống không lấy được dự kiến giao hàng. Đội phát triển muốn giữ trang xem đơn hoạt động nên viết:

```json
{
  "orderId": "ORD-5831",
  "status": "CONFIRMED",
  "estimatedDeliveryAt": "2026-11-29T09:00:00+07:00"
}
```

Nếu thời điểm này **được hard-code làm giá trị mặc định khi Shipping API lỗi**, consumer có thể tin đơn chắc chắn sẽ giao vào ngày 29/11/2026. Hệ thống nhìn bề ngoài “khỏe” vì HTTP trả `200`, nhưng đã **tạo ra một khẳng định nghiệp vụ không có bằng chứng**. Khách hàng có thể lên lịch nhận, đối tác có thể cam kết SLA sai, và bộ phận hỗ trợ phải giải quyết hậu quả.

Một lựa chọn khác là vẫn trả dữ liệu đơn hàng đã xác minh, đồng thời nói rõ **không tra cứu được dự kiến giao hàng lúc này**:

```json
{
  "orderId": "ORD-5831",
  "status": "CONFIRMED",
  "shippingEstimate": {
    "availability": "UNAVAILABLE",
    "estimatedDeliveryAt": null,
    "reasonCode": "SHIPPING_PROVIDER_TEMPORARILY_UNAVAILABLE"
  }
}
```

Hai response đều có thể đi với `200 OK` nếu **hợp đồng cho phép trường dự kiến giao hàng là dữ liệu tùy chọn**. Chỉ response thứ hai cho client đủ thông tin để phân biệt **“không biết” với “đã xác nhận thời điểm”**.

**Fallback** là phương án thay thế khi đường xử lý mong muốn không khả dụng. **Fallback hợp lệ** bảo toàn những sự thật và mức bảo đảm mà hợp đồng API đã hứa; **fallback gây hiểu nhầm** trình bày dữ liệu chưa kiểm chứng, thiếu, cũ hoặc suy đoán như thể đó là kết quả bình thường.

Trong chương **Độ tin cậy và hành vi khi có sự cố** của mô-đun `INTEGRATION_API_FUNDAMENTALS`, mục tiêu là thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**: response không chỉ đúng cú pháp HTTP/JSON, mà phải truyền đạt trung thực **kết quả, nguồn gốc, thời điểm, mức đầy đủ, quyền truy cập và khả năng sử dụng nghiệp vụ**. Điều này liên quan trực tiếp tới độ tin cậy, hiệu năng, bảo mật và tương thích của tích hợp.

> **Nguyên tắc quan trọng:** *Tạm không có dữ liệu* không đồng nghĩa *dữ liệu mang giá trị rỗng, 0, false hoặc trạng thái bình thường*. Khi sự khác biệt ảnh hưởng quyết định nghiệp vụ, API phải biểu diễn nó rõ ràng hoặc trả lỗi.

## 2. Định nghĩa fallback, degraded response và các kiểu “không biết”

### 2.1. Fallback không nhất thiết là trả HTTP 200

Fallback là một **quyết định xử lý thay thế** được đưa ra khi đường chính gặp sự cố. Ví dụ:

- Dùng **bản cache có thời điểm** thay cho tra cứu realtime.
- Bỏ qua tính năng **tùy chọn**, đánh dấu `UNAVAILABLE` nhưng giữ dữ liệu cốt lõi.
- Chuyển một tác vụ có thể trì hoãn sang **queue bền vững**, trả `202 Accepted` cùng trạng thái công việc.
- Chọn một **dependency dự phòng** thực sự đáp ứng cùng contract và cùng quyền.
- **Từ chối sớm** bằng `503` nếu không thể cung cấp kết quả đúng; đây có thể là lựa chọn đáng tin cậy hơn “giả thành công”.

Một response suy giảm (*degraded response*) là response cung cấp **ít chức năng/dữ liệu hơn chế độ đầy đủ** theo những giới hạn đã được công bố. Fallback là cách đạt được hành vi đó hoặc một hành vi thay thế an toàn; hai từ có liên quan nhưng không đồng nghĩa hoàn toàn.

### 2.2. Năm trạng thái không được gộp làm một

| Trạng thái | Ý nghĩa | Ví dụ | Có thể biểu diễn |
| --- | --- | --- | --- |
| **Có giá trị đã biết** | Hệ thống có thông tin phù hợp từ nguồn có thẩm quyền | Đã xác minh `estimatedDeliveryAt` | `availability: AVAILABLE` và timestamp |
| **Thật sự không có giá trị** | Đã xác minh rằng đối tượng/thuộc tính chưa được gán | Khách chưa chọn ngày nhận | `availability: NOT_SET` |
| **Không lấy được dữ liệu** | Dependency lỗi/timeout, không kết luận được giá trị thực | Shipping API `503` | `availability: UNAVAILABLE` |
| **Có dữ liệu cũ** | Đang có bản quan sát trước đó, có thể không còn chính xác | Cache dự kiến giao lúc 08:00 | `availability: STALE`, `asOf` |
| **Kết quả thao tác chưa rõ** | Không biết lệnh ghi đã thực hiện hay chưa | POST mua nhãn timeout | `operationStatus: UNKNOWN` hoặc lỗi/đối soát theo contract |

`NOT_SET`, `STALE`, `UNAVAILABLE` và `UNKNOWN` **là enum minh họa do API thiết kế**, không phải các từ khóa chuẩn HTTP. Hợp đồng thực tế có thể dùng tên khác, nhưng phải giữ sự khác biệt có ý nghĩa.

### 2.3. Hai cách API thường gây hiểu nhầm

**Cách một – thay thiếu thông tin bằng một giá trị nghiệp vụ bình thường:**

```json
{"availableStock": 0}
```

Nếu Inventory API timeout, response này bị hiểu là **thực sự hết hàng**, có thể làm hệ thống bỏ đơn. `0` chỉ đúng nếu tồn kho được xác nhận bằng 0.

**Cách hai – giấu lỗi trong một cấu trúc hợp lệ:**

```json
{"data": [], "totalCount": 0}
```

Nếu Search API đang hỏng, tập rỗng có nghĩa **không tìm thấy gì** chứ không phản ánh **không thể thực hiện tìm kiếm**. Trong trường hợp không có fallback thay thế đáp ứng contract, nên trả lỗi phù hợp, không biến thất bại thành danh sách rỗng.

## 3. Hệ thống ví dụ và phụ thuộc bắt buộc so với tùy chọn

Giả sử Orders API tích hợp các thành phần:

```mermaid
flowchart LR
    C["Client / đối tác"] --> G["API Gateway"]
    G --> O["Orders API"]
    O --> DB[("Orders DB")]
    O --> SH["Shipping API"]
    O --> PY["Payments API"]
    O --> IV["Inventory API"]
    O --> NO["Notification API"]
    O --> CA[("Cache có kiểm soát")]
```

Cùng là “Orders API”, nhưng ý nghĩa các dependency khác nhau theo từng hành động:

| Endpoint hoặc thao tác | Phần cốt lõi | Dữ liệu/phụ thuộc có thể tùy chọn | Không được giả định |
| --- | --- | --- | --- |
| `GET /v1/orders/{id}` | Đơn, quyền đọc, trạng thái đơn đã được xác minh | Dự kiến giao hàng nếu contract cho phép | Dùng estimate giả làm dữ liệu thật |
| `GET /v1/orders/{id}/shipping-estimate` | Dự kiến giao hàng là **mục đích chính** | Không có nếu contract bắt buộc realtime | Trả 200 với timestamp mặc định khi Shipping lỗi |
| `POST /v1/payments` | Kết quả thu tiền hoặc trạng thái tiếp nhận có thật | Có thể async nếu được lưu bền vững | Báo đã thanh toán vì Payments lỗi |
| `POST /v1/reservations` | Quyết định giữ hàng nhất quán | Có thể dùng operation API | “Đã giữ hàng” khi Inventory không xác nhận |
| `POST /v1/orders/{id}/notifications` | Ý định gửi thông báo | Có thể queue theo contract | `202` dù job chưa lưu |
| `GET /v1/products` | Danh sách dữ liệu được phép truy cập | Có thể cache trong giới hạn độ cũ | Dùng index lỗi rồi trả `[]` như không có sản phẩm |

**Tính tùy chọn là thuộc tính của use case và contract**, không phải thuộc tính vĩnh viễn của Shipping API. Với trang xem đơn, estimate có thể chỉ là thông tin bổ sung; với endpoint “báo giá giao hàng trước khi checkout”, estimate/phí giao có thể quyết định có được chấp nhận đơn hay không.

## 4. Phân biệt “thành công cốt lõi” và “thành công đầy đủ”

### 4.1. Hỏi đúng câu: consumer có thể dựa vào dữ liệu nào?

Trước khi thiết kế fallback, cần xác định từng trường:

1. **Nguồn có thẩm quyền:** database nội bộ, dịch vụ thanh toán, hãng vận chuyển hay một công thức nghiệp vụ được công bố?
2. **Yêu cầu độ tươi:** realtime, vài phút, đến cuối ngày hay snapshot?
3. **Mức đầy đủ:** thiếu trường này thì response còn đáp ứng mục đích endpoint không?
4. **Tác dụng của lỗi:** chỉ làm UI kém đẹp hay thay đổi quyết định trừ tiền, giữ hàng, giao hàng, cấp quyền?
5. **Quyền truy cập:** bản thay thế có đúng tenant/principal và phạm vi được xem hiện tại không?
6. **Cách consumer nhận ra:** HTTP status, trường availability, `asOf`, error code hay operation status?

Nếu không trả lời được sáu câu trên, “thử lấy cache khi lỗi” mới chỉ là **ý tưởng triển khai**, chưa phải một fallback an toàn.

### 4.2. Ma trận ra quyết định

| Tình huống | Dữ liệu dự phòng | Có thể dùng fallback? | Cách biểu đạt |
| --- | --- | --- | --- |
| Xem đơn đã lưu, thiếu estimate tùy chọn | Không có | **Có**, nếu contract cho phép | `200` và `shippingEstimate.availability=UNAVAILABLE` |
| Xem đơn, có estimate cache 2 phút, tối đa cho phép 5 phút | Cache đúng tenant/quyền | **Có**, nếu đủ điều kiện | `200`, `STALE`, `asOf`, giá trị có nguồn |
| Xem giá thanh toán bắt buộc mới nhất, cache quá hạn | Cache cũ | **Không** | `503`/lỗi phụ thuộc phù hợp |
| Quyết định tồn kho để giữ hàng | Con số tồn kho cache | **Thường không** nếu cache không được phép quyết định giữ hàng | Không báo `RESERVED` nếu chưa có xác nhận |
| Gửi email sau xác nhận đơn, queue khả dụng | Job đã ghi bền vững | **Có**, theo contract async | `202`, ID job, endpoint trạng thái |
| Gửi email, queue cũng lỗi | Không có bằng chứng đã nhận job | **Không** | Lỗi tạm thời; không `202` giả |
| Kiểm tra quyền thuê bao bị lỗi | Quyền cache cũ chưa xác minh tính hợp lệ | **Không mặc định** | Từ chối theo chính sách an toàn |
| Search index không khả dụng | Không có nguồn thay thế đủ chính xác | **Không** | `503`, không trả `data: []` |

### 4.3. Sơ đồ quyết định

```mermaid
flowchart TD
    A["Đường xử lý chính lỗi/chậm"] --> B{"Dependency có bắt buộc để đúng contract?"}
    B -->|"Không"| C{"Có dữ liệu phụ hoặc cách bỏ qua được mô tả?"}
    C -->|"Có"| D{"Nguồn, quyền, freshness và ngữ nghĩa hợp lệ?"}
    D -->|"Có"| E["Response suy giảm minh bạch"]
    D -->|"Không"| F["Trả lỗi an toàn"]
    C -->|"Không"| F
    B -->|"Có"| G{"Có đường thay thế tương đương và được xác minh?"}
    G -->|"Có"| H{"Còn trong deadline và giữ bảo đảm nghiệp vụ?"}
    H -->|"Có"| I["Thực hiện đường thay thế, ghi nguồn/trạng thái nếu cần"]
    H -->|"Không"| F
    G -->|"Không"| J{"Có thể tiếp nhận tác vụ bất đồng bộ bền vững?"}
    J -->|"Có"| K["202 + operation có thể theo dõi"]
    J -->|"Không"| F
```

Sơ đồ là công cụ thảo luận ở mức khái niệm. Một lệnh **đã có thể tạo tác dụng phụ nhưng outcome chưa rõ** phải đi qua logic idempotency/đối soát riêng trước khi quyết định thử một đường thay thế khác.

## 5. Response suy giảm đúng nghĩa: biểu diễn trạng thái dữ liệu

### 5.1. Ví dụ một response hoàn chỉnh

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "ORD-5831",
  "status": "CONFIRMED",
  "totalAmountMinor": 850000,
  "currency": "VND",
  "shippingEstimate": {
    "availability": "AVAILABLE",
    "estimatedDeliveryAt": "2026-11-29T09:00:00+07:00",
    "asOf": "2026-11-27T09:00:00Z",
    "source": "CARRIER_ESTIMATE"
  }
}
```

Đây là response của **dữ liệu đã tra cứu thành công** trong ví dụ. API quy định `totalAmountMinor` là số nguyên ở đơn vị tiền nhỏ theo hợp đồng; không dùng một số tiền không rõ đơn vị trong fallback.

### 5.2. Ví dụ response khi dữ liệu tùy chọn không khả dụng

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
X-Request-Id: req-7731

{
  "id": "ORD-5831",
  "status": "CONFIRMED",
  "totalAmountMinor": 850000,
  "currency": "VND",
  "shippingEstimate": {
    "availability": "UNAVAILABLE",
    "estimatedDeliveryAt": null,
    "reasonCode": "SHIPPING_PROVIDER_TEMPORARILY_UNAVAILABLE"
  }
}
```

Đơn hàng và số tiền là dữ liệu cốt lõi đã được xác minh; chúng **không được suy ra từ sự cố Shipping**. Trường dự kiến giao thể hiện rõ **không có dữ liệu tin cậy tại thời điểm này**. `reasonCode` là mã do API ví dụ thiết kế cho máy đọc, không phải một chuẩn HTTP bắt buộc.

Hợp đồng phải nêu rõ:

- `200` trong trường hợp này nghĩa là **đã trả thành công representation của đơn**, không cam kết mọi dependency tùy chọn đều hoạt động.
- `availability=UNAVAILABLE` khác `NOT_SET`, và client nên **không suy một timestamp** từ `null`.
- Consumer phải kiểm tra `shippingEstimate.availability` trước khi hiển thị hoặc dùng ngày dự kiến.
- Nếu consumer có yêu cầu **bắt buộc** biết ngày giao, nó không được coi response này là đáp án đủ để chốt quyết định.

### 5.3. Có thể tách endpoint hoặc chế độ truy vấn theo yêu cầu độ đầy đủ

Hai consumer có mục tiêu khác nhau:

```http
GET /v1/orders/ORD-5831 HTTP/1.1
Host: orders.example.test
Accept: application/json
```

và:

```http
GET /v1/orders/ORD-5831/shipping-estimate HTTP/1.1
Host: orders.example.test
Accept: application/json
```

Ở endpoint thứ hai, **shipping estimate là tài nguyên/kết quả chính**. Nếu không lấy được dữ liệu bắt buộc và không có bản thay thế đáp ứng yêu cầu freshness, trả lỗi tạm thời có thể đúng hơn `200` với `estimatedDeliveryAt=null`.

Một API khác có thể công bố tham số `requireFresh=true` hoặc mức consistency, nhưng phải giải thích rõ và kiểm soát tải. Không tự giả rằng tất cả `GET` đều được phép trả dữ liệu cũ.

## 6. Cached fallback: điều kiện để dữ liệu cũ vẫn dùng được

### 6.1. “Có cache” không đủ để dùng cache

Một bản dự kiến giao từ cache có thể còn hữu ích cho giao diện tham khảo. Một số dư tài khoản từ cache cũ có thể **không đủ** để quyết định chấp nhận rút tiền. Độ phù hợp của cache phụ thuộc cả:

- **Độ tuổi dữ liệu (age)** so với ngưỡng nghiệp vụ.
- **Nguồn dữ liệu (provenance)** và phiên bản/độ tin cậy khi ghi cache.
- **Ngữ nghĩa:** dữ liệu tham khảo hay dữ liệu dùng để cam kết?
- **Quyền hiện tại:** người nhận response còn được phép đọc không?
- **Tính nhất quán:** một snapshot nhiều trường có còn tương thích?
- **Bối cảnh:** việc cache bị thiếu khác với một kết quả đã được xác minh là `NOT_FOUND`.

### 6.2. Ví dụ fallback từ cache có thời điểm

Giả sử đối với giao diện theo dõi đơn, hợp đồng cho phép estimate cache **tối đa 5 phút** và nêu rõ dữ liệu có thể thay đổi. Khi Shipping API timeout lúc 09:03 UTC và bản cache được xác minh lúc 09:00 UTC:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "ORD-5831",
  "status": "CONFIRMED",
  "shippingEstimate": {
    "availability": "STALE",
    "estimatedDeliveryAt": "2026-11-29T09:00:00+07:00",
    "asOf": "2026-11-27T09:00:00Z",
    "source": "LAST_KNOWN_CARRIER_ESTIMATE",
    "freshnessPolicy": "DISPLAY_ONLY_MAX_5_MINUTES"
  }
}
```

`STALE` ở đây nghĩa là **dữ liệu được lấy từ lần tra cứu trước, không xác nhận được ngay lúc này**; việc bản cache ba phút tuổi vẫn nằm trong ngưỡng sử dụng **không biến nó thành dữ liệu realtime**. Chuỗi `freshnessPolicy` là quy ước ví dụ, không phải trường bắt buộc của HTTP.

Client có thể hiển thị: “Dự kiến giao ngày 29/11 — cập nhật lần cuối 09:00 UTC, hiện chưa xác minh lại được.” Nhưng không nên tự động cam kết hoặc chuyển khoản dựa trên dự kiến này.

### 6.3. Khi cache quá hạn

Nếu hợp đồng giới hạn 5 phút, bản cache có `asOf` cách hiện tại 45 phút **không còn đủ điều kiện** cho fallback đó. Server có thể:

- Chỉ trả dữ liệu đơn hàng cốt lõi, `shippingEstimate.availability=UNAVAILABLE`.
- Trả lỗi ở endpoint đòi hỏi estimate bắt buộc.
- Cung cấp dữ liệu lịch sử **qua một field/endpoint lịch sử được công bố**, nhưng không trình bày là estimate hiện tại.

**Không kéo dài TTL âm thầm khi dependency sự cố nhiều giờ** nếu nó làm thay đổi bảo đảm độ tươi consumer đang dựa vào.

### 6.4. Phân biệt ba mốc thời gian

| Mốc | Ý nghĩa | Có thể khác nhau? |
| --- | --- | --- |
| `observedAt` hoặc `asOf` | Nguồn/khả năng quan sát đã xác nhận giá trị vào lúc nào | Có |
| `cachedAt` | Máy chủ đã lưu bản đó vào cache khi nào | Có |
| `servedAt` | Server tạo response fallback khi nào | Có |

Nếu một service nhận dữ liệu carrier lúc 09:00, ghi cache 09:01 và trả fallback lúc 09:03, **không được đặt `asOf=09:03` chỉ vì response được phục vụ lúc đó**. Timestamp mới nhưng dữ liệu cũ là một cách gây hiểu nhầm tinh vi.

### 6.5. Cache-Control, ETag và consistency

HTTP cache và cache ứng dụng là hai lớp riêng. Một response mang `Cache-Control: private, no-store` như các ví dụ có chủ đích hạn chế lưu bản response cuối; không có nghĩa server **không được có** một kho dữ liệu lịch sử nội bộ được quản lý theo chính sách.

Nếu một API chủ động cho phép HTTP cache, phải cân nhắc `max-age`, các cơ chế `stale-while-revalidate`/`stale-if-error` khi được áp dụng, `Vary`, quyền truy cập và tính nhạy cảm của nội dung. Một cơ chế cho phép cache phục vụ bản cũ **không thay thế thông tin freshness của nghiệp vụ** khi người tiêu thụ cần biết giá trị đang được xác nhận hay chỉ là lịch sử.

**ETag/`304 Not Modified` không bỏ qua phân quyền.** Khi quyền đọc đơn bị thu hồi, API không được sử dụng bản cache hoặc validator cũ như giấy phép tiếp tục cung cấp dữ liệu.

## 7. Không thay UNKNOWN bằng 0, false, chuỗi rỗng hoặc danh sách rỗng

### 7.1. Vì sao giá trị mặc định nguy hiểm?

| Dữ liệu thật chưa xác minh | Fallback dễ gây hiểu nhầm | Người gọi có thể kết luận sai |
| --- | --- | --- |
| Không lấy được tồn kho | `availableStock: 0` | Hết hàng thật, dừng bán |
| Không truy cập được Payment API | `paid: false` | Khách chưa thanh toán, thu lại lần nữa |
| Không truy vấn được danh sách kiện | `shipments: []` | Đơn không có kiện |
| Không đọc được giá vận chuyển | `shippingFee: 0` | Miễn phí vận chuyển |
| Không kiểm tra được quyền | `isAuthorized: true` | Cho phép truy cập trái quyền |
| Không lấy được tỷ giá | `exchangeRate: 1` | Đồng nhất hai đồng tiền khác nhau |
| Không đọc được trạng thái carrier | `delivered: false` | Chưa giao hàng, dù có thể đã giao |
| Không truy cập được hồ sơ người dùng | `name: ""` | Tên trống là dữ liệu hợp lệ, thay vì lỗi |

Tương tự, `null` **cũng chưa đủ** nếu hợp đồng dùng nó cho cả “chưa gán giá trị” lẫn “không thể tra cứu”. Cần phân biệt ngữ nghĩa bằng trạng thái máy đọc được hoặc chọn báo lỗi.

### 7.2. Thiết kế một kiểu dữ liệu có trạng thái

Một mô hình khái niệm:

```text
Known(value, asOf, source)
NotSet(reason)
Stale(lastKnownValue, asOf, freshnessPolicy)
Unavailable(reasonCode)
UnknownOperation(operationId, reconciliationState)
```

Mỗi biến thể mang một **ý nghĩa riêng**. Trong JSON, có thể biểu diễn bằng discriminated union dựa trên `availability`:

```json
{
  "availability": "UNAVAILABLE",
  "reasonCode": "UPSTREAM_TIMEOUT"
}
```

hoặc:

```json
{
  "availability": "AVAILABLE",
  "value": 150,
  "asOf": "2026-11-27T09:00:00Z",
  "source": "INVENTORY_API"
}
```

Hai object trên là **những biến thể JSON hợp lệ của một API giả định**; không phải mọi trường có thể xuất hiện trong mọi biến thể. Nếu `availability=UNAVAILABLE`, đừng gắn `value=0` để thỏa một schema sai thiết kế.

### 7.3. JSON Schema minh họa ràng buộc các trạng thái

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "oneOf": [
    {
      "type": "object",
      "additionalProperties": false,
      "required": ["availability", "value", "asOf", "source"],
      "properties": {
        "availability": {"const": "AVAILABLE"},
        "value": {"type": "integer", "minimum": 0},
        "asOf": {"type": "string", "format": "date-time"},
        "source": {"type": "string", "minLength": 1}
      }
    },
    {
      "type": "object",
      "additionalProperties": false,
      "required": ["availability", "reasonCode"],
      "properties": {
        "availability": {"const": "UNAVAILABLE"},
        "reasonCode": {"type": "string", "minLength": 1}
      }
    },
    {
      "type": "object",
      "additionalProperties": false,
      "required": ["availability", "value", "asOf", "source"],
      "properties": {
        "availability": {"const": "STALE"},
        "value": {"type": "integer", "minimum": 0},
        "asOf": {"type": "string", "format": "date-time"},
        "source": {"type": "string", "minLength": 1}
      }
    }
  ]
}
```

Đây là schema cho **một trường dạng số nguyên không âm**, không phải cho mọi loại estimate. Hợp đồng vận chuyển sẽ dùng `value` kiểu timestamp/thời gian hoặc cấu trúc riêng. Theo JSON Schema Draft 2020-12, `format: date-time` có thể chỉ được xem là annotation nếu hệ thống không bật kiểm tra định dạng; muốn bảo đảm định dạng thời gian cần validator và cấu hình phù hợp.

Schema có thể ngăn việc **một response UNAVAILABLE lại khai `value`**, nhưng không tự kiểm chứng rằng dữ liệu `AVAILABLE` thật sự được đọc từ nguồn có thẩm quyền hay còn đủ mới. Điều đó cần các quy tắc và kiểm thử hệ thống.

## 8. Đâu là ranh giới cho fallback khi có thao tác ghi?

### 8.1. GET tham khảo khác POST tạo tác dụng phụ

Một `GET` lấy thông tin phụ có thể dùng cache được công bố. Một `POST` thanh toán, giữ hàng hoặc mua nhãn **làm thay đổi trạng thái ngoài hệ thống** và có thể xảy ra trường hợp **đã commit nhưng phản hồi mất**.

Ví dụ:

```mermaid
sequenceDiagram
    participant C as Orders API
    participant P as Payments API
    participant D as Payment DB
    C->>P: POST /payments với ý định X
    P->>D: Ghi thanh toán PAY-731
    D-->>P: COMMIT thành công
    P--xC: Response bị mất, Orders timeout
    Note over C,P: Orders KHÔNG biết đã thu tiền hay chưa
```

Ở đây, fallback **không thể** là:

```json
{"paymentStatus": "FAILED", "paid": false}
```

vì API thanh toán đã có thể ghi thành công. Fallback kiểu đó có thể làm người dùng bấm “Thanh toán lại”, gây giao dịch trùng.

### 8.2. Hành vi an toàn hơn khi kết quả chưa rõ

Tùy hợp đồng tích hợp:

1. Giữ **một định danh ý định nghiệp vụ/idempotency key** ổn định cho request ban đầu.
2. Tra cứu `paymentId` hoặc operation status theo cơ chế đối soát đáng tin được provider công bố.
3. Nếu retry được bảo đảm an toàn, gửi **cùng key, cùng ý định** trong giới hạn retry/deadline.
4. Nếu không đủ bằng chứng, giữ trạng thái **UNKNOWN/RECONCILING** và yêu cầu đối soát; không tự chuyển thành `FAILED` hoặc `SUCCEEDED`.
5. Không tạo một thanh toán thứ hai chỉ để “thay thế” thanh toán chưa rõ kết quả.

**Circuit breaker mở, timeout hoặc `503` không rollback thanh toán.** Chúng mô tả điều quan sát được ở phía gọi, không chứng minh hiệu ứng trong hệ thống ngoài đã không xảy ra.

### 8.3. Trả 202 chỉ khi thực sự đã tiếp nhận tác vụ

Nếu Orders API có thể **lưu bền vững** yêu cầu tạo kiện vào một queue/job và có cách tra cứu trạng thái, nó có thể dùng:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/operations/OP-731

{
  "operationId": "OP-731",
  "status": "PENDING",
  "statusUrl": "/v1/operations/OP-731"
}
```

`202 Accepted` nói rằng yêu cầu **đã được chấp nhận để xử lý**, không khẳng định công việc đã thành công. `Location`/`statusUrl` trong ví dụ là quy ước của API, không phải cấu trúc bắt buộc cho mọi `202`.

Nếu job **chưa được lưu thành công** hoặc sẽ bị bỏ khi server restart, trả `202` để có vẻ “ổn định” là sai. Một request hoàn tất ở API nhưng job mất trong queue vẫn là sai hợp đồng.

## 9. Chọn HTTP status khi không thể cung cấp kết quả đầy đủ

### 9.1. Một status không nói hết mọi chi tiết

| Tình huống | Lựa chọn phản hồi phù hợp theo contract ví dụ | Điều phải hiểu |
| --- | --- | --- |
| Đã lấy đủ dữ liệu cốt lõi; dữ liệu phụ có trạng thái rõ | `200 OK` | Response representation được phép suy giảm |
| Đã lấy dữ liệu cache còn trong ngưỡng và có nguồn/`asOf` | `200 OK` với `STALE` | Dữ liệu chưa được tái xác minh lúc này |
| Không thể đáp ứng endpoint yêu cầu dữ liệu bắt buộc | `503 Service Unavailable` | Tạm thời không thể cung cấp kết quả đúng |
| Gateway/proxy không nhận upstream kịp | `504 Gateway Timeout` | Không suy ra upstream chưa thực hiện tác dụng phụ |
| Gateway/proxy nhận upstream response không hợp lệ | `502 Bad Gateway` | Lỗi ở vai trò gateway, không phải 400 business |
| Caller vượt quota/rate limit | `429 Too Many Requests` | Điều tiết theo chính sách caller |
| Yêu cầu đã được lưu để xử lý sau | `202 Accepted` | Chưa hoàn tất; có contract theo dõi |
| Không tìm thấy tài nguyên sau một truy vấn **thành công và có quyền** | `404` hoặc `200 data: []` tùy detail/collection | Không dùng tương đương với “dependency bị lỗi” |
| Đã xác thực nhưng không đủ quyền đối tượng | `403` hoặc `404` che giấu | Không fallback sang bỏ kiểm tra quyền |
| Dependency thành công nhưng trạng thái tài nguyên xung đột | `409 Conflict` có thể phù hợp | Không phải lỗi hạ tầng và không retry mù |

Nếu không thể đáp ứng **mục đích cốt lõi** của endpoint, trả `503` có thể trung thực hơn `200` giả. Nhưng **không có quy tắc** “dependency lỗi là phải trả 503”: sự cố của dữ liệu tùy chọn có thể được biểu diễn trong `200` nếu contract nói rõ.

### 9.2. Vì sao không dùng 206 để báo “thiếu một vài field”?

`206 Partial Content` thuộc cơ chế HTTP **range requests** (trả một phần representation theo phạm vi yêu cầu), không phải mã mặc định cho việc thiếu dữ liệu do dependency lỗi. Tương tự, `207 Multi-Status` là mã được định nghĩa trong WebDAV; không nên tự dùng cho “partial JSON success” nếu API không chủ ý xây contract riêng với ý nghĩa phù hợp.

**Mức độ đầy đủ của payload nghiệp vụ** nên được biểu đạt bằng **schema và metadata có chủ đích**, không chọn một HTTP status chỉ vì tên mã có chữ “partial”.

### 9.3. Ví dụ lỗi chuẩn hóa

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store
Retry-After: 10
X-Request-Id: req-7731

{
  "type": "https://api.example.test/problems/temporary-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "code": "REQUIRED_DEPENDENCY_UNAVAILABLE",
  "detail": "Tạm thời chưa thể cung cấp kết quả được yêu cầu.",
  "requestId": "req-7731"
}
```

`code`/`requestId` là các trường mở rộng của API minh họa. `Retry-After: 10` gợi ý thời gian đợi 10 giây; **không cam kết** retry lúc đó sẽ thành công và cũng không xác nhận một lệnh ghi trước đó chắc chắn chưa thực hiện.

Không đưa hostname nội bộ, stack trace, secret hoặc ID đối tượng ngoài quyền vào response lỗi để giúp debug.

### 9.4. Không phản hồi `200` chỉ để làm đẹp SLO

Giả sử API tìm kiếm liên tục trả `200` với `data: []` mỗi khi search backend bị lỗi. Dashboard đếm HTTP 5xx có thể “xanh”, nhưng consumer tin danh mục trống. Đây là **thành công giả**: chỉ số hệ thống đẹp hơn trong khi **chất lượng quyết định nghiệp vụ thấp hơn**.

Thước đo tin cậy cần phân biệt **successful full**, **successful degraded**, **fallback rejected**, **required dependency unavailable** và **operation unknown**; không chỉ gom mọi 2xx vào một loại “thành công”.

## 10. Làm sao để API consumer sử dụng fallback đúng?

### 10.1. Client không được bỏ qua trạng thái dữ liệu

Mã giả phía client:

```text
order = GET /v1/orders/ORD-5831

displayOrderCore(order)

switch order.shippingEstimate.availability:
    case "AVAILABLE":
        showEstimate(order.shippingEstimate.estimatedDeliveryAt)
    case "STALE":
        showEstimateWithLastUpdatedNotice(
            order.shippingEstimate.estimatedDeliveryAt,
            order.shippingEstimate.asOf
        )
        disableActionsRequiringLiveEstimate()
    case "UNAVAILABLE":
        showTemporaryUnavailableNotice()
        disableActionsRequiringLiveEstimate()
    case "NOT_SET":
        showNoEstimateAssignedNotice()

if actionRequiresConfirmedShippingEstimate:
    requireFreshConfirmedValueOrStop()
```

Đây là pseudocode. Consumer cần làm rõ **hành động nào** chỉ cần tham khảo, hành động nào yêu cầu dữ liệu chính xác, và xử lý enum mới không biết tới theo cách an toàn.

### 10.2. Tại sao nên dùng tên trạng thái machine-readable?

Một client không nên parse:

```json
{"message": "Hệ thống vận chuyển đang chậm, vui lòng thử lại"}
```

rồi tìm từ “chậm” để quyết định có cho checkout hay không. Thông báo có thể được dịch, thay đổi câu chữ hoặc chứa thông tin hỗ trợ. Thay vào đó, dùng mã ổn định:

```json
{
  "availability": "UNAVAILABLE",
  "reasonCode": "SHIPPING_PROVIDER_TEMPORARILY_UNAVAILABLE"
}
```

Response có thể có `message` để hiển thị cho người dùng, nhưng **code và availability mới là hợp đồng cho xử lý logic**, cùng với HTTP status.

### 10.3. Không tự “thử API khác” nếu không biết cùng quyền và dữ liệu

Khi API chính lỗi, client không nên tự gọi một endpoint khác hoặc một nhà cung cấp khác rồi coi response là tương đương chỉ vì schema giống nhau. Nguồn dự phòng có thể có:

- Chính sách quyền khác hoặc không được phép tiết lộ dữ liệu.
- Đơn vị giá, thời gian, vùng địa lý hoặc phép làm tròn khác.
- Trạng thái xử lý không đồng bộ hoặc mức consistency thấp hơn.
- ID tài nguyên không tương ứng.
- Hành vi retry và idempotency khác nhau.

Đường dự phòng cần được **provider công bố và chứng minh tương thích về ngữ nghĩa**, không chỉ tương thích về định dạng JSON.

## 11. Fallback không được vượt qua ranh giới phân quyền và quyền riêng tư

### 11.1. Cache từ lúc “còn quyền” không phải giấy phép vĩnh viễn

Giả sử carrier `CAR-17` từng được giao kiện `SHP-9027` và có quyền xem địa chỉ nhận. Sau đó đơn được chuyển sang carrier khác. Khi Orders API không gọi được dịch vụ phân quyền, bản cache trước đây vẫn chứa địa chỉ của kiện.

**Fallback không hợp lệ:**

```text
if authorizationServiceUnavailable:
    return cachedShipmentById(shipmentId)
```

Quy tắc này bỏ qua việc quyền có thể đã bị thu hồi. Thậm chí một cache key chỉ theo `shipmentId` có thể trả dữ liệu của tenant A cho tenant B nếu response được lưu dùng chung sai phạm vi.

**Cần phân biệt hai lớp kiểm tra:**

1. **Đọc dữ liệu:** bản cache có giá trị gì, từ nguồn nào, cập nhật lúc nào?
2. **Được phép nhận dữ liệu:** principal hiện tại có quyền xem tài nguyên và những trường đó không?

Một bản dữ liệu có freshness tốt **vẫn không được trả** nếu quyền không hợp lệ. Một token được ký đúng **chưa đủ** để cấp quyền trên từng đơn/kiện nếu policy còn phụ thuộc assignment hoặc tenant hiện tại.

### 11.2. Trường hợp dùng cache chính sách có kiểm soát

Một số hệ thống có thể công bố **quyết định phân quyền có TTL ngắn, invalidation hoặc security envelope cụ thể**; không phải mọi lần lỗi của authorization service đều buộc tắt toàn bộ chức năng. Nhưng để làm điều đó an toàn, phải chứng minh:

- Quyết định cache gắn đúng `principal + resource + action + tenant`, không chỉ vai trò tổng quát.
- Chính sách có cơ chế hết hạn/thu hồi và khoảng rủi ro chấp nhận được.
- Sự thay đổi membership/assignment được phản ánh theo cam kết.
- Hành động nhạy cảm không dùng một quyết định quá cũ.
- Không có đường vượt quyền khi policy cache bị thiếu hoặc lỗi.

Nếu không đủ căn cứ để chứng minh được phép truy cập, **không được fallback sang allow-all**. Có thể trả lỗi an toàn theo hợp đồng, cho phép xử lý tác vụ không cần quyền đó, hoặc dùng một đường đã được đánh giá riêng.

### 11.3. Response suy giảm vẫn phải bảo vệ từng trường

Ngay cả khi caller có quyền đọc đơn, họ có thể **không có quyền** thấy số điện thoại, địa chỉ đầy đủ, giá mua nội bộ hoặc lịch sử chuyển carrier. Nếu fallback trả một object cache “đầy đủ hơn” response bình thường, hệ thống đã vô tình nâng quyền.

```text
Sai:
  GET từ service chính -> project public fields theo role
  Service lỗi -> return cachedDatabaseRow() // mọi field, không project

Đúng về mặt khái niệm:
  Kiểm tra quyền hiện tại theo policy đáng tin
  Chọn bản dữ liệu đạt điều kiện freshness/provenance
  Áp dụng field-level projection cho principal hiện tại
  Trả representation + trạng thái suy giảm rõ ràng
```

Một đường fallback phải trải qua **cùng nghĩa vụ bảo vệ dữ liệu** như đường chính, không được xem là “chế độ khẩn cấp” cho phép bỏ qua các lớp bảo mật.

### 11.4. Không để metadata fallback tiết lộ tài nguyên bị cấm

Một response có thể không trả chi tiết shipment nhưng vẫn vô tình tiết lộ sự tồn tại bằng:

- `totalCount` hoặc facet tính trên toàn tenant.
- `reasonCode` kiểu “shipment có thật nhưng thuộc TENANT-A”.
- `asOf` hoặc `source` chứa tên tài khoản/đối tác ngoài quyền.
- ETag hoặc đường dẫn tải tài liệu của tài nguyên bị hạn chế.
- Log, trace hoặc lỗi truy vấn cache mà consumer có thể đọc.

Khi chọn cách che giấu `403`/`404`, dữ liệu fallback phải nhất quán với chính sách đó. **Không dùng cache hay error body làm đường vòng xác nhận sự tồn tại** của tài nguyên bị cấm.

## 12. Đường dự phòng từ một nguồn khác có thật sự tương đương?

### 12.1. Hai nguồn cùng trả số không đồng nghĩa cùng ý nghĩa

Đội tích hợp có thể cân nhắc:

```text
Shipping API thời gian thực lỗi
  -> dự đoán bằng mô hình nội bộ
  -> đọc trung bình vận chuyển tháng trước
  -> dùng lịch giao của carrier khác
```

Chúng đều có thể sinh một timestamp hợp lệ, nhưng **không cùng ý nghĩa** với cam kết giao hàng của carrier đã được phân công. Nếu không công bố nguồn và độ tin cậy, consumer có thể hiểu một **ước lượng** là **cam kết**.

| Giá trị | Nguồn | Có thể dùng cho mục đích nào? | Không được tự khẳng định |
| --- | --- | --- | --- |
| ETA do carrier xác nhận | Shipping API hiện hành | Hiển thị và các use case được carrier cho phép | Không tự suy là giao chắc chắn đúng giờ |
| ETA cache 3 phút | Lần tra cứu carrier trước đó | Hiển thị tham khảo theo freshness contract | Không gọi là realtime |
| ETA dự đoán nội bộ | Model thống kê | Gợi ý có gắn nhãn dự đoán | Không gọi là carrier-confirmed ETA |
| ETA lấy từ carrier khác | Dịch vụ khác, tuyến khác | Chỉ dùng nếu có cơ chế mapping/chấp thuận phù hợp | Không thay thế một shipment đã gán carrier |
| Timestamp mặc định | Hard-code hoặc giá trị zero | Thường **không phù hợp** làm ETA | Không báo đây là dữ liệu thực |

### 12.2. Các thuộc tính phải tương đương trước khi thay nguồn

**Tương đương về schema** chỉ là điều kiện ban đầu. Cần xét:

1. **Định nghĩa trường:** gross price hay net price, ETA hay SLA deadline?
2. **Đơn vị và timezone:** VND hay USD, giây hay mili giây, UTC hay giờ địa phương?
3. **Đối tượng:** cùng `orderId`/`shipmentId`, cùng tenant và phiên bản quan hệ carrier?
4. **Nguồn có thẩm quyền:** bên dự phòng có được phép xác nhận cùng loại dữ liệu không?
5. **Freshness/consistency:** độ trễ quan sát, phiên bản cập nhật, read-after-write?
6. **Quyền:** tài liệu/dữ liệu có được chia sẻ giữa hai hệ thống không?
7. **Trạng thái lỗi:** nguồn phụ có trả một giá trị “unknown” bằng `0`/`false`?
8. **Điều kiện chi phí:** đổi nhà cung cấp có tạo khoản phí hay side effect ngoài ý muốn?

Nếu một trong những điều kiện quan trọng không được bảo đảm, dữ liệu nên mang **nhãn nguồn và mức tin cậy khác** hoặc không được dùng làm fallback.

### 12.3. Fallback của đồng bộ dữ liệu không giống fallback của giao diện

Một dashboard có thể hiển thị “giá tham khảo cập nhật lần cuối 2 phút trước”. Nhưng một job đồng bộ cần bảo đảm **không bỏ sót bản ghi** không thể lấy cùng giá cũ để kết luận “không có thay đổi”.

Ví dụ một API xuất danh sách:

```json
{
  "data": [],
  "nextCursor": null,
  "hasMore": false
}
```

Nếu server chỉ trả response này vì Search API bị lỗi, job consumer có thể **đánh dấu hoàn tất đồng bộ**, bỏ qua toàn bộ dữ liệu chưa tải. Cơ chế đúng hơn là lỗi tạm thời, trạng thái truy vấn không hoàn tất hoặc một nguồn thay thế có bảo đảm completeness tương đương.

**Dữ liệu đủ cho hiển thị không tự đủ cho quyết định hoặc đồng bộ tự động.**

## 13. Mức nhất quán và thời điểm nguồn ảnh hưởng tới fallback

### 13.1. Read-after-write và độ trễ replica

Giả sử một đơn vừa được cập nhật trạng thái `CANCELLED` ở primary database. Trong vài giây, read replica hoặc cache vẫn trả `CONFIRMED`. Nếu đường đọc chính lỗi và API fallback sang replica, một người dùng có thể nhìn thấy trạng thái cũ.

Điều này có thể được chấp nhận đối với một màn hình chỉ đọc nếu hợp đồng **nêu eventual consistency và freshness**; nhưng có thể là sai nghiêm trọng nếu hệ thống dùng kết quả để **cho phép giao hàng, thu tiền hoặc cấp quyền**.

Một API cần xác định:

- Hành động nào yêu cầu **read-your-writes** hoặc trạng thái mới nhất.
- Những trường nào có thể phục vụ từ replica/cache.
- Có thể gắn `version`, `updatedAt` hoặc `asOf` đáng tin cậy không?
- Khi không đạt độ tươi yêu cầu, server có từ chối thay vì hạ ngầm yêu cầu?
- Có đường tra cứu **authoritative** dùng cho quyết định nghiệp vụ không?

### 13.2. Không trộn nhiều snapshot thành một trạng thái giả nhất quán

Giả sử Orders API lấy:

```text
Order DB (v12): status=CANCELLED
Shipping cache (v8): shipmentStatus=IN_TRANSIT
Payment cache (v9): paymentStatus=PENDING
```

Các dữ liệu ở thời điểm khác nhau có thể **không nhất quán với nhau**. Nếu API ghép lại rồi báo một trạng thái tổng hợp `READY_FOR_DISPATCH`, kết quả có thể vi phạm bất biến nghiệp vụ.

Đối với response có nhiều thành phần:

- Phân biệt **giá trị nguồn** với **quyết định tổng hợp**.
- Chỉ tính quyết định tổng hợp khi các phiên bản/điều kiện đủ để kết luận.
- Khi không đủ, dùng trạng thái `UNKNOWN`/`UNAVAILABLE` hoặc lỗi phù hợp.
- Nếu có metadata freshness ở từng phần, không gán một `asOf` mới duy nhất để che việc các phần có tuổi khác nhau.

### 13.3. Circuit breaker không tự cho phép dùng dữ liệu cũ

Circuit breaker chuyển `Open` giúp tránh gửi những lời gọi mới tới dependency đang lỗi, nhưng **không ra quyết định nghiệp vụ** rằng cache nào được sử dụng.

```mermaid
flowchart LR
    A["Request cần dữ liệu phụ"] --> B{"Circuit breaker cho phép gọi nguồn chính?"}
    B -->|"Có"| C["Gọi nguồn chính với deadline"]
    C -->|"Success"| D["Trả dữ liệu xác minh"]
    C -->|"Error/timeout"| E["Đánh giá fallback policy"]
    B -->|"Không"| E
    E --> F{"Có nguồn thay thế đủ quyền, freshness và semantics?"}
    F -->|"Có"| G["Trả nguồn thay thế, gắn trạng thái rõ"]
    F -->|"Không"| H["Đánh dấu UNAVAILABLE hoặc trả lỗi"]
```

Breaker **không tự kiểm chứng** freshness, quyền, tính đầy đủ hoặc kết quả lệnh ghi. Bulkhead và concurrency limit cũng không thay cho những nghĩa vụ đó.

## 14. Thiết kế fallback để không nhân sự cố thành quá tải

### 14.1. Fallback cũng tiêu thụ tài nguyên

Một ví dụ dễ sai:

```text
Primary Search API đang quá tải
  -> fallback bằng SQL LIKE trên toàn bộ database
  -> mỗi request chạy full table scan
  -> Orders DB cũng quá tải
```

Fallback có vẻ giúp tránh lỗi search, nhưng lại **lan sự cố sang một hệ thống sống còn**. Đường dự phòng cần được đánh giá **chi phí, timeout, concurrency và phạm vi tài nguyên** riêng.

### 14.2. Một số kiểm soát hữu ích

| Kiểm soát | Vì sao cần trong fallback |
| --- | --- |
| **Deadline tổng** | Đường dự phòng không được tiêu hết thời gian còn lại sau khi primary timeout |
| **Concurrency limit** | Không để mọi request đồng loạt chạy thuật toán thay thế đắt |
| **Bulkhead** | Giữ công suất cho tác vụ thiết yếu khi fallback tải cao |
| **Circuit breaker riêng** | Nếu nguồn dự phòng cũng lỗi, ngăn thêm lời gọi vô ích |
| **Rate limit/quota** | Tránh một consumer chiếm hết nguồn dự phòng hữu hạn |
| **Cache TTL có ý nghĩa** | Không kéo dài độ cũ ngoài mức nghiệp vụ đã chấp thuận |
| **Retry budget** | Ngăn request primary lỗi rồi retry/fallback luân phiên vô hạn |
| **Load shedding** | Từ chối ít request có kiểm soát thay vì khiến mọi request timeout |

### 14.3. Không dùng fallback vòng tròn

Một cấu hình sai:

```text
Service A lỗi -> gọi Service B
Service B lỗi -> gọi Service A
```

Nếu hai hệ thống coi nhau là dự phòng, có thể tạo vòng gọi và làm sập cả hai. Cần quản lý **dependency graph, độ sâu fallback và chính sách dừng**, đồng thời không chuyển request vòng quanh chỉ vì tất cả đều muốn “tăng tỷ lệ thành công”.

### 14.4. Fallback không nên vượt deadline của request cha

Giả sử client đặt deadline 2 giây. Primary đã timeout sau 1,8 giây, còn 0,2 giây. Đường fallback cần ít nhất 1 giây để đọc dữ liệu từ nguồn khác. **Bắt đầu fallback khi không còn đủ thời gian** có thể chỉ tăng tải, rồi kết quả cũng không đến kịp client.

Một lựa chọn đúng hơn có thể là phản hồi lỗi tạm thời **sớm và rõ**, hoặc trả một phần dữ liệu đã xác minh nếu contract cho phép và việc serialize/response còn kịp deadline.

## 15. Mã giả server: kiểm tra điều kiện trước khi dùng fallback

Xét `GET /v1/orders/{id}`, trong đó Shipping ETA là tùy chọn, còn order core từ Orders DB là bắt buộc. API minh họa giới hạn cache estimate hiển thị tối đa **5 phút** và không cho dùng cache để quyết định thanh toán/đặt chỗ.

```text
function getOrder(orderId, principal, deadline):
    authenticate(principal)
    order = readOrderInAuthorizedScope(orderId, principal)
    if order not accessible:
        return authorizedNotFoundOrForbidden()

    core = projectAllowedOrderFields(order, principal)
    estimate = null

    if remainingTime(deadline) >= MIN_SHIPPING_LOOKUP_BUDGET:
        result = tryShippingLookup(
            order.shipmentId,
            timeout = remainingDependencyBudget(deadline),
            withCircuitBreaker = true,
            withConcurrencyLimit = true
        )
        if result.success and result.matchesShipmentAndTenant:
            estimate = Available(
                value = result.estimatedDeliveryAt,
                asOf = result.authoritativeObservationTime,
                source = "CARRIER_ESTIMATE"
            )

    if estimate is null:
        cached = readCachedEstimate(order.shipmentId)
        if cached exists
           and cached.isAuthentic
           and cached.matchesCurrentShipmentAndTenant
           and cached.age <= DISPLAY_ONLY_MAX_AGE
           and currentAuthorizationAllows(principal, order, "read-estimate"):
            estimate = Stale(
                lastKnownValue = cached.estimatedDeliveryAt,
                asOf = cached.authoritativeObservationTime,
                source = "LAST_KNOWN_CARRIER_ESTIMATE"
            )
        else:
            estimate = Unavailable("SHIPPING_PROVIDER_TEMPORARILY_UNAVAILABLE")

    return 200 with:
        core
        shippingEstimate = projectAllowedEstimate(estimate, principal)
```

Đây là **mã giả về trách nhiệm**, không phải implementation hoàn chỉnh. Mỗi bước cần đảm bảo:

- **Không được trả order core** nếu truy vấn theo quyền không thành công; thiếu core không phải một degraded success.
- Dữ liệu cache phải gắn đúng shipment/tenant và được kiểm tra quyền hiện tại.
- Nếu Shipping API trả dữ liệu khác shipment/tenant, không được tin là thành công.
- Nếu `asOf` đến từ nguồn ngoài, phải có quy tắc xác minh và chuyển đổi múi giờ.
- Việc timeout, circuit breaker và concurrency limit phải giữ deadline tổng.
- Không bắt buộc mọi request đều dùng một estimatedDeliveryAt; có thể có chính sách không cung cấp estimate cho trạng thái đã hủy.
- Phản hồi phải **theo schema hợp đồng**, không trả các nhánh với cấu trúc tùy ý khiến client đoán.

### 15.1. Pseudocode cho endpoint bắt buộc dữ liệu mới

```text
function getRequiredFreshShippingEstimate(orderId, principal, deadline):
    authenticateAndAuthorize(principal, orderId, "read-shipping-estimate")
    result = tryShippingLookupWithBudget(orderId, deadline)

    if result.success and result.meetsFreshnessContract:
        return 200 with verifiedEstimate(result)

    if result.isDefinitiveBusinessNotFound:
        return businessNotFoundAccordingToContract()

    return 503 REQUIRED_DEPENDENCY_UNAVAILABLE
```

Không có nhánh “trả cache đã quá hạn cho đủ field”. **Cùng một dependency có thể hỗ trợ fallback ở endpoint A nhưng không được phép ở endpoint B** vì mục đích khác nhau.

## 16. Giám sát: phân biệt kết quả đầy đủ, suy giảm và thất bại

Nếu mỗi response `200` đều được tính là thành công trọn vẹn, hệ thống có thể vận hành ở chế độ fallback cả ngày mà không ai nhận ra.

### 16.1. Các chỉ số nên quan sát

| Tín hiệu | Ý nghĩa |
| --- | --- |
| `response_mode = FULL / DEGRADED / ERROR` | Phân biệt phục vụ trọn vẹn với suy giảm có chủ đích |
| Tỷ lệ `availability = UNAVAILABLE / STALE` theo trường | Xác định chức năng phụ đang mất dữ liệu |
| `fallback_used` theo dependency và loại nguồn | Biết đang dựa vào cache, secondary hay hàng đợi |
| Phân phối `now - asOf` | Đo độ cũ thực của dữ liệu đang phục vụ |
| Số lần fallback bị từ chối do quyền/freshness | Biết chính sách an toàn đang hoạt động |
| Số 503 khi dependency bắt buộc lỗi | Đo mức không đáp ứng contract cốt lõi |
| Số operation `UNKNOWN/RECONCILING` | Theo dõi lệnh ghi không rõ kết quả |
| Tỷ lệ retry, backlog, concurrency của đường dự phòng | Phát hiện fallback làm tăng sự cố |
| Tỷ lệ consumer sử dụng dữ liệu `STALE` vào hành động bị cấm | Phát hiện vi phạm ở cấp nghiệp vụ |
| Khi dependency hồi phục, tỷ lệ quay lại nguồn chính | Xác minh fallback không trở thành chế độ thường trực |

**Đừng chỉ tối ưu HTTP availability bằng cách trả 200 trong mọi tình huống.** Cần đo cả **chất lượng câu trả lời và khả năng hoàn thành tác vụ đúng nghiệp vụ**. Ví dụ một API giữ 99,99% `2xx` nhưng 50% dự kiến giao hàng bị `UNAVAILABLE` có thể gây tác động lớn dù dashboard “xanh”.

### 16.2. Đừng đưa dữ liệu nhạy cảm vào metadata và log

Log nên gắn request ID, loại fallback, dependency, mã lỗi và khoảng tuổi dữ liệu đã chuẩn hóa, nhưng không ghi:

- Access token, API key, signed URL.
- Toàn bộ địa chỉ nhận hàng, số điện thoại hoặc payload thanh toán.
- Nội dung cache riêng tư không cần thiết.
- Stack trace, hostname nội bộ hoặc secret trong response công khai.

`source` và `reasonCode` nên là những **giá trị công khai ổn định, không tiết lộ topology nội bộ hoặc tenant khác**. Hệ thống giám sát cũng cần access control và retention phù hợp.

### 16.3. Đánh giá lại sau khi dependency phục hồi

Khi Shipping API khỏe lại:

1. Kiểm tra breaker/timeout trở lại bình thường.
2. Đo tỷ lệ response `STALE`/`UNAVAILABLE` giảm về nền.
3. Xác minh dữ liệu mới có version và `asOf` phù hợp.
4. Dừng mở rộng TTL cache khẩn cấp nếu trước đó có chính sách đặc biệt đã được phê duyệt.
5. Đối soát các operation không rõ kết quả; không để trạng thái `UNKNOWN` bị bỏ quên.
6. Đánh giá consumer có đưa dữ liệu suy giảm vào quyết định không phù hợp hay không.

Recovery không chỉ là “endpoint lại trả 200”; nó còn là **khôi phục mức đầy đủ và độ tin cậy của dữ liệu**.

## 17. Ma trận kiểm thử fallback hợp lệ và gây hiểu nhầm

Kiểm thử không chỉ xác nhận body **đúng JSON schema**. Cần giả lập lỗi nguồn, thời gian cache, thay đổi quyền, response mất và tác dụng phụ, rồi kiểm tra **consumer có nhận được ý nghĩa đúng hay không**.

| Mã | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| F01 | Orders DB và Shipping API đều khỏe | `200`, dữ liệu core đúng, estimate `AVAILABLE` |
| F02 | Shipping lỗi, estimate là trường tùy chọn | `200`, core đúng, `availability=UNAVAILABLE` |
| F03 | Shipping lỗi, cache 3 phút còn trong ngưỡng 5 phút | `200`, `STALE`, giá trị cache và `asOf` thật |
| F04 | Shipping lỗi, cache 45 phút quá ngưỡng | Không dùng cache như estimate hợp lệ |
| F05 | Shipping lỗi, cache thuộc shipment khác | Không trả dữ liệu chéo shipment |
| F06 | Shipping lỗi, cache thuộc tenant khác | Không rò rỉ; kiểm tra quyền trước khi dùng cache |
| F07 | Principal vừa bị thu hồi quyền | Không dùng bản cache cũ để vượt authorization |
| F08 | Orders DB lỗi, không có dữ liệu core | Không báo `200` “đơn đã xác nhận” bằng dữ liệu bịa |
| F09 | Endpoint bắt buộc realtime Shipping không có fallback đủ chuẩn | `503`/lỗi tạm thời phù hợp |
| F10 | Shipping API xác minh “không có ETA được gán” | `NOT_SET`, không gộp với lỗi `UNAVAILABLE` |
| F11 | Inventory API timeout | Không trả `availableStock=0` như tồn kho đã biết |
| F12 | Payment API timeout | Không trả `paid=false` như chưa thu tiền |
| F13 | Search API lỗi | Không trả `data=[]`/`totalCount=0` như truy vấn thành công |
| F14 | Query thành công và thật sự không có kết quả | Trả danh sách rỗng bình thường theo contract |
| F15 | Cached estimate có `asOf` cũ nhưng response được tạo mới | Giữ `asOf` thật, không “làm mới” timestamp giả |
| F16 | Dữ liệu cache không còn cùng phiên bản order/carrier | Không dùng nếu không đáp ứng chính sách đồng nhất |
| F17 | Fallback là mô hình dự đoán | Gắn nhãn `PREDICTED`/nguồn theo contract; không nhận là carrier-confirmed |
| F18 | Secondary API có đơn vị hoặc timezone khác | Chuyển đổi đúng hoặc từ chối, không trình bày dữ liệu sai |
| F19 | Fallback trả object nhiều trường hơn đường chính | Field-level projection vẫn đúng quyền |
| F20 | Response có `Cache-Control`/ETag | Không cho cache riêng tư bị chia sẻ ngoài quyền |
| F21 | Dependency phân quyền bị lỗi | Không chuyển sang allow-all |
| F22 | Request POST payment commit, response mất | Trạng thái kết quả là chưa rõ đến khi đối soát; không tạo thu tiền thứ hai |
| F23 | Retry payment cùng idempotency key hợp lệ | Không tạo trùng trong phạm vi cam kết của provider |
| F24 | Server trả `202` cho công việc bất đồng bộ | Có job/operation bền vững, status có thể truy vấn |
| F25 | Queue lỗi trước khi lưu job | Không trả `202` giả |
| F26 | Service trả `503` và `Retry-After` | Client dùng retry có giới hạn, không suy POST chưa commit |
| F27 | Search fallback sang SQL full scan khi load cao | Concurrency/budget bảo vệ Orders DB và deadline |
| F28 | Primary phục hồi, nhiều client retry cùng lúc | Không xảy ra retry storm ngoài giới hạn kiểm soát |
| F29 | API trả `200` với `STALE` | Metrics ghi nhận degraded success, không tính như full |
| F30 | `UNAVAILABLE` nhưng consumer cố dùng `null` làm ngày giao | Contract/client test ngăn hành động sai |
| F31 | Bản ghi core đã bị hủy nhưng Shipping cache vẫn báo ETA cũ | Không suy ra “đơn vẫn đang giao” từ snapshot mâu thuẫn |
| F32 | Circuit breaker mở | Chỉ áp dụng fallback sau kiểm tra điều kiện nghiệp vụ |
| F33 | Fallback source cũng timeout | Không gọi vòng, không chờ quá deadline, trả lỗi hợp lệ |
| F34 | Ẩn lỗi bằng `206 Partial Content` cho JSON thiếu trường | Không dùng 206 sai semantics HTTP Range |
| F35 | Phiên bản schema thêm enum availability mới | Client không coi giá trị lạ là AVAILABLE |

### 17.1. Test mức nghiệp vụ: không chỉ so status

Đối với một response suy giảm cần xác minh:

1. **Order core có thật và đúng quyền không?**
2. **Trường thiếu là do chưa có hay không lấy được?**
3. **`asOf` và nguồn có phản ánh dữ liệu thực được dùng?**
4. **Đã tuân thủ giới hạn thời gian/TTL của use case chưa?**
5. **Có tác vụ nào ghi tiền, giữ tồn kho, gửi email mà response mô tả sai không?**
6. **Fallback có làm lộ dữ liệu hoặc kéo tăng tải dependency khác không?**
7. **Client có hiểu availability/HTTP status để quyết định đúng?**

Một test “Shipping lỗi thì vẫn `200`” **không đủ**, vì có thể server trả `200` với ETA bịa. Cũng không đủ nếu chỉ test `503` mà không kiểm tra server đã **thực hiện thao tác ghi trước khi báo lỗi hay chưa**.

### 17.2. Kịch bản Gherkin

```gherkin
Feature: Fallback giữ đúng ngữ nghĩa của Orders API

  Scenario: Dữ liệu phụ không có nhưng order core vẫn đáng tin
    Given order ORD-5831 tồn tại và caller có quyền đọc
    And Shipping API bị timeout
    And không có bản cache đạt chính sách độ tươi
    When caller GET /v1/orders/ORD-5831
    Then API trả 200 với dữ liệu order core đã xác minh
    And shippingEstimate.availability bằng UNAVAILABLE
    And không có một timestamp giao hàng mặc định giả

  Scenario: Dùng estimate cache có nguồn và độ tuổi hợp lệ
    Given cache của chính shipment được carrier xác minh lúc 09:00 UTC
    And hợp đồng cho phép cache hiển thị tối đa 5 phút
    And Shipping API lỗi lúc 09:03 UTC
    When caller lấy order theo quyền hợp lệ
    Then API có thể trả estimate với availability bằng STALE
    And asOf vẫn là 09:00 UTC
    And consumer không dùng giá trị đó cho hành động bắt buộc realtime

  Scenario: Không trả thông tin của tenant khác khi fallback
    Given tenant A có cache shipment riêng
    And tenant B không có quyền đọc shipment của A
    And dịch vụ nguồn chính không khả dụng
    When caller tenant B gửi yêu cầu cho shipment của A
    Then API không trả dữ liệu cache của tenant A
    And không dùng cache để bỏ qua kiểm tra quyền

  Scenario: Thanh toán chưa rõ kết quả không bị giả thành thất bại
    Given Payments API có thể đã commit giao dịch PAY-731
    And response của giao dịch bị mất trước khi tới Orders API
    When Orders API xử lý timeout và áp dụng chính sách fallback
    Then API không khẳng định chắc chắn paid bằng false
    And không khởi tạo thanh toán thứ hai chỉ vì request timeout
    And có trạng thái đối soát theo hợp đồng tích hợp

  Scenario: Công việc chưa được lưu không được báo đã tiếp nhận
    Given queue nhận job đang không khả dụng
    When caller yêu cầu xử lý tác vụ bất đồng bộ
    Then API không trả 202 cho một job không được ghi bền vững
    And phản hồi lỗi theo hợp đồng để caller quyết định bước tiếp theo
```

## 18. Lỗi thiết kế thường gặp và cách sửa

| Thiết kế gây hiểu nhầm | Vì sao sai | Cách thiết kế có thể chấp nhận |
| --- | --- | --- |
| Shipping lỗi → ETA mặc định “ngày mai” | Gán độ chính xác giả cho dữ liệu không có | `UNAVAILABLE` hoặc estimate dự đoán có nhãn riêng |
| Inventory lỗi → tồn kho `0` | Nhầm “không biết” với “hết hàng” | Lỗi cho thao tác cần tồn kho, hoặc availability unknown |
| Payment lỗi → `paid=false` | Có thể đã thu tiền | Trạng thái chưa rõ, idempotency và reconciliation |
| Search lỗi → `data=[]` | Consumer tưởng query không có kết quả | Lỗi phù hợp, không giả dữ liệu rỗng |
| Cache cũ → `asOf=now()` | Làm giả độ tươi | Giữ thời điểm quan sát thực |
| Bỏ qua authorization khi dependency quyền lỗi | Rò rỉ dữ liệu ngoài phạm vi | Không cấp quyền nếu không đủ căn cứ |
| Có cache thì luôn dùng, không xét use case | Dữ liệu cũ có thể sai cho hành động nghiệp vụ | Freshness policy theo loại dữ liệu và operation |
| Dùng secondary với schema giống nhưng nghĩa khác | Lẫn ETA xác nhận và ETA dự đoán | Ghi nguồn, kiểm tra semantic equivalence |
| Fallback GET bằng full DB scan không giới hạn | Làm sập DB vốn còn khỏe | Limit, circuit breaker, concurrency và deadline |
| `202` khi chưa lưu job | Tác vụ biến mất nhưng consumer nghĩ đã nhận | Chỉ trả 202 khi lưu bền vững và có status |
| Trả `206` cho JSON thiếu field | Dùng sai nghĩa HTTP range response | Dùng contract availability/degradation hoặc lỗi |
| Gộp `200` full và degraded vào một SLO | Che tỷ lệ mất dữ liệu thực | Metrics phân nhóm theo mức đầy đủ |
| Client tự retry POST với key mới | Có thể tạo tác dụng phụ trùng | Giữ cùng ý định và đối soát |
| Fallback theo tenant nhưng cache key chỉ theo ID | Dữ liệu có thể chảy giữa tenant | Phân quyền hiện tại, scoped cache và projection |
| Thấy breaker Open thì tự trả data cũ | Breaker không phê duyệt quyền/freshness | Đánh giá fallback policy độc lập |

## 19. Bài tập: chọn fallback cho bốn chức năng trong giờ cao điểm

Giả sử ngày **27/11/2026**, một hệ thống bán hàng ghi nhận:

- **Shipping API:** thỉnh thoảng `503`; cache estimate cuối cùng có `asOf` cách hiện tại 4 phút.
- **Inventory API:** timeout; cache tồn kho cuối cùng có `availableStock=12` nhưng đã 20 phút.
- **Payments API:** request `POST /payments` có thể đã được xử lý; gateway trả `504`.
- **Notification queue:** không thể ghi job, trong khi gửi email là bước phụ sau khi tạo đơn.

Hợp đồng giả định:

| Chức năng | Bảo đảm cần giữ |
| --- | --- |
| Xem đơn | Order core phải đúng; estimate hiển thị có thể cache tối đa 5 phút nếu được đánh dấu |
| Chấp nhận giữ hàng | Cần quyết định tồn kho đáng tin tại điểm ghi; không được dùng cache cũ 20 phút |
| Thanh toán | Không được thu tiền trùng; outcome sau timeout có thể chưa rõ |
| Gửi email | Được xử lý bất đồng bộ nhưng job phải lưu bền vững trước khi báo accepted |

**Yêu cầu phân tích:**

1. Với `GET /orders/{id}`, có thể dùng estimate cache 4 phút không? Response cần mang những trường nào?
2. Nếu client dùng estimate đó để **cam kết giao trong vòng 24 giờ**, fallback vẫn hợp lệ không? Vì sao?
3. Nếu estimate cache bị ghi cho một shipment trước khi carrier đổi, phải kiểm tra quan hệ gì?
4. Khi Inventory API timeout, vì sao `availableStock=12` từ 20 phút trước không đủ để giữ hàng?
5. Nếu đội phát triển trả `availableStock=0` để “an toàn hơn”, consumer có thể hiểu sai điều gì?
6. Gateway trả `504` cho POST thanh toán. Client có biết giao dịch chưa được ghi không?
7. Khi Payments API không có idempotency, có thể tự động retry cùng body không giới hạn không? Cần đối soát gì?
8. Notification queue không nhận job, Orders API có được trả `202` “email đang được gửi” không?
9. Nếu email là bước tùy chọn cho việc tạo đơn, contract nên tách **đơn được tạo thành công** với **thông báo chưa được gửi** thế nào?
10. Tại sao `200 {"data": []}` là sai nếu danh sách đơn lỗi, nhưng hợp lệ khi truy vấn thành công và thật sự không có đơn?
11. Khi sử dụng secondary provider dự báo phí vận chuyển, cần kiểm tra đơn vị tiền, nguồn và quyền nào?
12. Nếu nhóm vận hành chỉ nhìn tỷ lệ `2xx`, cần bổ sung metric gì để phát hiện fallback liên tục?
13. Nếu dữ liệu cache thuộc tenant A nhưng caller thuộc tenant B, vì sao `asOf` còn mới không làm nó đủ điều kiện trả?
14. Đặt deadline tổng là 2 giây. Sau primary timeout 1,9 giây, có nên gọi fallback cần 1 giây không? Các lựa chọn nào trung thực hơn?

### 19.1. Gợi ý trả lời

**Câu 1–3:** Cache 4 phút có thể phù hợp với **hiển thị tham khảo** nếu hợp đồng cho phép tối đa 5 phút, dữ liệu đúng shipment/tenant và còn quyền. Response cần `availability=STALE`, `asOf` thật và nguồn. Nếu consumer dùng dữ liệu đó làm **cam kết**, yêu cầu độ chính xác đã thay đổi; phải dùng nguồn được xác minh theo contract cam kết hoặc từ chối/chờ hợp lệ.

**Câu 4–5:** Tồn kho có thể đã thay đổi. Trả 12 như hiện tại hoặc tự thay thành 0 đều đưa ra **một con số không có bằng chứng**, khiến hệ thống giữ hàng sai hoặc từ chối đơn không cần thiết. Không được quyết định giữ hàng từ cache không đạt bảo đảm.

**Câu 6–7:** `504` chỉ là gateway timeout; giao dịch thanh toán **có thể đã commit**. Giữ cùng ý định, idempotency key nếu có contract, tra cứu kết quả từ nguồn đáng tin và đối soát khi chưa rõ; không tự mở giao dịch mới.

**Câu 8–9:** Không trả `202` nếu job không được lưu. Một response tạo đơn có thể xác nhận **đơn đã tạo**, kèm trạng thái email riêng `UNAVAILABLE/PENDING` nếu hợp đồng và dữ liệu thực cho phép; không giả rằng email đã được queue hoặc gửi.

**Câu 10–14:** Rỗng chỉ đúng khi biết tập kết quả rỗng; secondary phải tương đương ngữ nghĩa và quyền; metric phải phân biệt full/degraded/stale; cache đúng freshness nhưng sai tenant là **không hợp lệ**. Nếu gần hết deadline, không nên bắt đầu đường fallback không thể kịp đáp ứng.

## 20. Checklist thiết kế fallback có thể kiểm thử

1. **Xác định mục đích endpoint:** tra cứu tham khảo, truy vấn bắt buộc, cập nhật trạng thái hay thao tác có tác dụng phụ.
2. **Phân biệt dữ liệu cốt lõi và tùy chọn:** thiếu trường nào còn đáp ứng contract, thiếu trường nào phải báo lỗi.
3. **Không tạo thành công giả:** không đổi unknown thành `0`, `false`, `[]`, chuỗi rỗng hoặc timestamp mặc định khi chưa kiểm chứng.
4. **Phân biệt NOT_SET/UNAVAILABLE/STALE/AVAILABLE:** dùng schema và mã máy đọc được khi khác biệt ảnh hưởng quyết định.
5. **Xác định nguồn có thẩm quyền:** fallback nào thật sự tương đương ngữ nghĩa, đơn vị và quyền sử dụng.
6. **Có freshness policy rõ:** `asOf`, tuổi tối đa, phiên bản và mục đích được phép dùng cache.
7. **Không đánh tráo timestamp:** thời điểm phục vụ response không phải thời điểm dữ liệu được xác nhận.
8. **Không vượt quyền:** tenant, principal, action, field projection, cache scope và quyền hiện tại phải được kiểm tra.
9. **Không che lỗi nghiệp vụ bằng 2xx:** dữ liệu bắt buộc không có thì trả lỗi an toàn hoặc operation status có hợp đồng.
10. **Chọn HTTP status đúng:** `200` cho representation suy giảm hợp lệ, `202` khi đã nhận việc xử lý, `503` khi không thể phục vụ tạm thời; không dùng `206` thay lỗi thiếu field.
11. **Giữ an toàn khi ghi:** timeout/`5xx` không chứng minh rollback; dùng idempotency, operation ID, reconciliation và retry budget.
12. **Giới hạn chi phí fallback:** deadline, concurrency, queue, rate limit, circuit breaker và tránh gọi vòng.
13. **Dùng fallback đúng mục đích:** dữ liệu có thể đủ cho UI nhưng không đủ cho thanh toán, giữ hàng hoặc đồng bộ đầy đủ.
14. **Đo degraded success riêng:** không coi mọi HTTP `200` là đủ chất lượng nghiệp vụ.
15. **Giữ tương thích API:** enum/field availability, response schema, thời hạn cache và quy tắc status là phần của contract cần quản lý version.
16. **Kiểm thử fault injection:** dependency chậm/down, cache cũ, response mất, queue không lưu được và nguồn secondary khác biệt.
17. **Kiểm thử hậu điều kiện:** không có dữ liệu bịa, không lộ dữ liệu tenant khác, không thu tiền trùng, không báo job đã nhận khi chưa có.
18. **Giải thích cho consumer:** tài liệu/SDK phải giúp phân biệt success, degraded, stale, unavailable và unknown operation.

## 21. Tổng kết

**Fallback hợp lệ** không đơn thuần là cơ chế làm API “vẫn trả kết quả” khi dependency lỗi. Nó là **một phương án thay thế được hợp đồng cho phép**, vẫn bảo toàn sự thật về dữ liệu, phạm vi quyền, độ tươi, nguồn gốc và tác dụng phụ. Một response `200` có thể hợp lệ khi thiếu **thông tin tùy chọn** nếu nó đánh dấu rõ trạng thái `UNAVAILABLE` hoặc `STALE`; nhưng cùng response đó có thể gây hiểu nhầm nếu consumer cần một kết quả xác nhận để thanh toán, giữ hàng hoặc đồng bộ.

Ngược lại, **trả `503` trung thực** có thể là hành vi đáng tin cậy hơn việc tự điền `0`, `false`, `[]`, thời điểm mặc định hoặc một bản cache đã quá hạn. Với lệnh ghi, khi timeout hoặc gateway lỗi, API cần giữ kết quả **chưa rõ** và hỗ trợ idempotency/đối soát, không tuyên bố thành công hoặc thất bại khi chưa có bằng chứng.

Thiết kế đúng bắt đầu bằng câu hỏi **“Client được phép kết luận điều gì từ response này?”**. Khi mọi fallback đều có phạm vi, điều kiện freshness, kiểm tra quyền, mô hình lỗi và kiểm thử rõ ràng, hệ thống tích hợp có thể suy giảm chức năng có kiểm soát trong sự cố **mà không làm sai ý nghĩa nghiệp vụ, rò rỉ dữ liệu hay tạo ra những quyết định dựa trên thông tin giả**.
