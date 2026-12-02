# Nguy cơ tạo trùng khi gửi lại thao tác sau một lỗi không rõ kết quả

## 1. Vấn đề: thất bại khi nhận phản hồi không đồng nghĩa thao tác đã thất bại

Giả sử một hệ thống bán hàng gọi API giao vận để tạo kiện hàng cho đơn `ORD-5831`. Ứng dụng gửi `POST /v1/shipments`, đợi một lúc rồi báo **timeout**. Nhân viên nhấn “Thử lại”, hoặc thư viện HTTP tự gửi lại request. Một phút sau, hệ thống xuất hiện **hai kiện hàng**, hai nhãn vận chuyển và có thể hai lần tính phí.

Vì sao? **Timeout chỉ nói rằng phía gọi không nhận được kết quả trong thời gian chờ**, không khẳng định phía cung cấp chưa xử lý yêu cầu. Server có thể đã:

- Chưa nhận request.
- Nhận và vẫn đang xử lý khi client hết thời gian chờ.
- Ghi thành công vào database nhưng phản hồi bị mất.
- Tạo tài nguyên trong hệ thống mình nhưng chưa hoàn tất bước gọi dịch vụ thứ ba.
- Hoàn thành mọi bước, song gateway mất kết nối trước khi chuyển response về client.

Khi client không biết trường hợp nào đã xảy ra, kết quả nằm ở trạng thái **chưa xác định đối với client** (*ambiguous outcome*). Gửi lại **cùng một thao tác không an toàn** có thể biến một ý định nghiệp vụ thành nhiều tác dụng phụ.

Trong chương **Tính lũy đẳng, đồng thời và tính nhất quán** của mô-đun `INTEGRATION_API_FUNDAMENTALS`, bài này tập trung vào nhận diện nguy cơ tạo trùng khi retry và cách thiết kế hợp đồng API để bên gọi khôi phục kết quả một cách an toàn. Vấn đề liên quan trực tiếp tới HTTP request–response, mã lỗi, thiết kế tài nguyên, độ tin cậy, hiệu năng và trách nhiệm của hai hệ thống.

> **Điểm nhớ:** *Không nhận được câu trả lời* khác với *server trả lời rằng thao tác không xảy ra*. Khi kết quả chưa rõ, **không đổi sang một ý định tạo mới chỉ để thử lại**.

## 2. Một kịch bản cụ thể: POST tạo kiện sau timeout

### 2.1. Hợp đồng mẫu

API giao vận minh họa nhận:

```http
POST /v1/shipments HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: create-shipment-ORD-5831-01

{
  "orderId": "ORD-5831",
  "carrierId": "CAR-17",
  "serviceLevel": "STANDARD",
  "packages": [
    {"weightGrams": 1200}
  ]
}
```

Đây là ví dụ giả định. `Idempotency-Key` là một header được nhiều API hỗ trợ theo **hợp đồng riêng**, không phải bằng chứng rằng mọi HTTP server tự động nhận biết hoặc xử lý header này. Khóa trong ví dụ tượng trưng cho **một ý định tạo kiện cụ thể** của client.

Một phản hồi thành công lần đầu có thể là:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/shipments/SHP-9027

{
  "shipmentId": "SHP-9027",
  "orderId": "ORD-5831",
  "status": "CREATED"
}
```

`201 Created` cho biết tài nguyên đã được tạo. Nhưng client có thể **không bao giờ nhìn thấy response này**, dù database đã ghi `SHP-9027`.

### 2.2. Dòng thời gian tạo trùng nếu không chống lặp

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as Gateway
    participant S as Shipments API
    participant D as Database
    C->>G: POST tạo kiện, ý định X
    G->>S: Chuyển request
    S->>D: INSERT shipment SHP-9027
    D-->>S: COMMIT thành công
    S-->>G: 201 Created, SHP-9027
    Note over G,C: Mất phản hồi / client timeout
    C->>G: Retry POST, vẫn ý định X
    G->>S: Chuyển request lần hai
    S->>D: INSERT shipment SHP-9028
    D-->>S: COMMIT thành công
    S-->>G: 201 Created, SHP-9028
    G-->>C: Client thấy SHP-9028
    Note over C,D: Hai tài nguyên cho một ý định X
```

Nếu client chỉ lưu ID từ **lần retry**, nó có thể không phát hiện `SHP-9027` đã tồn tại. Hệ quả không chỉ là hai dòng database: hệ thống có thể mua hai nhãn, giữ hai lượt giao nhận, gửi hai email hoặc phát sự kiện hai lần.

**Lưu ý:** đây là một nhánh lỗi có thể xảy ra, không có nghĩa mọi timeout đều dẫn tới trùng. Điều nguy hiểm là **client không đủ thông tin để biết nhánh nào đang xảy ra**.

## 3. Phân loại chính xác “lỗi không rõ kết quả”

| Điều client quan sát | Client biết chắc điều gì? | Có thể đã có tác dụng phụ? |
| --- | --- | --- |
| Timeout khi chờ response | Không nhận đủ response đúng hạn | **Có** |
| Kết nối đóng sau khi gửi body | Kết nối không hoàn tất theo kỳ vọng | **Có** |
| Gateway trả `504 Gateway Timeout` | Gateway không nhận đáp ứng kịp từ upstream | **Có** |
| Gateway trả `502 Bad Gateway` | Có vấn đề khi gateway xử lý response của upstream | **Có**, tùy điểm lỗi |
| Nhận `503 Service Unavailable` | Server/gateway thông báo tạm không phục vụ | **Không suy ra được** đã xử lý hay chưa nếu hợp đồng không bảo đảm |
| Nhận `500 Internal Server Error` | Có lỗi phía server | **Có thể đã ghi một phần hoặc toàn bộ** |
| Có `201` hợp lệ và body đầy đủ | Server báo đã tạo theo hợp đồng | Không còn mơ hồ về kết quả tạo được báo |
| Có `409` “đang xử lý cùng khóa” theo hợp đồng | Yêu cầu có trạng thái xung đột/chưa hoàn tất | Phải theo quy trình kiểm tra lại được công bố |
| Client biết chắc **chưa gửi bất kỳ byte nào** | Trong trường hợp được chứng minh này, request chưa đến từ lần thử đó | Có thể retry như request đầu tiên, nhưng phải xét các lần thử trước |

**Không nên xây bảng quy tắc kiểu “mọi 5xx thì request chưa được thực hiện”.** Mã HTTP mô tả kết quả phản hồi quan sát được, không phải bản ghi transaction chính xác trong database của server.

### 3.1. Ba sự thật cần tách biệt

1. **Request được gửi:** client đã cố truyền thông điệp.
2. **Tác dụng phụ đã xảy ra:** ví dụ shipment đã được tạo trong hệ thống.
3. **Client biết kết quả:** client đã nhận một bằng chứng/response đủ để quyết định bước tiếp theo.

Ba điều này không luôn xảy ra cùng lúc. Đường truyền có thể làm thông tin về bước 2 bị mất trước bước 3.

### 3.2. Timeout của client không hủy transaction phía server

Một thư viện HTTP có thể hủy chờ hoặc đóng socket khi quá thời gian chờ. Điều đó **không mặc định rollback transaction** đã commit ở backend. Ngay cả khi server nhận được tín hiệu client ngắt kết nối, nó có thể đã hoàn thành thao tác hoặc tiếp tục xử lý một công việc bất đồng bộ.

Nếu API có hỗ trợ **hủy thao tác** bằng một endpoint riêng, phải phân biệt *yêu cầu hủy được tiếp nhận* với *tác dụng phụ ban đầu chắc chắn không xảy ra*. Hai kết quả không tự tương đương.

## 4. Vì sao retry một POST có thể tạo trùng?

### 4.1. HTTP method và tính lũy đẳng không giống “response luôn giống nhau”

Một phương thức được gọi là **idempotent** theo ngữ nghĩa HTTP khi **tác dụng dự kiến trên server của nhiều request giống hệt nhau tương đương tác dụng của một request**. Khái niệm này nói về **hiệu ứng mong đợi**, không đòi hỏi status/body mọi lần phải giống nhau.

| Phương thức/tình huống | Ngữ nghĩa liên quan | Hành vi khi retry |
| --- | --- | --- |
| `GET` | Safe và idempotent theo HTTP; không được thiết kế tạo tác dụng phụ nghiệp vụ theo ý định client | Có thể retry theo chính sách, nhưng cần kiểm soát tải |
| `PUT /resources/{id}` | Idempotent theo HTTP nếu thay thế/đặt cùng trạng thái đích | Gửi lại biểu diễn giống nhau không nên tạo thêm tài nguyên đích |
| `DELETE /resources/{id}` | Idempotent về hiệu ứng đích | Lần đầu có thể `204`, lần sau `404` mà hiệu ứng vẫn tương đương |
| `POST /shipments` tạo mới | **Không tự idempotent** | Gửi lại có thể tạo thêm shipment nếu API không chống lặp |
| `PATCH` | Tùy semantics của patch | Đặt trường bằng một giá trị có thể lũy đẳng; “tăng thêm 1” thì không |

Điểm quan trọng: **`POST` có thể được thiết kế thành idempotent cho một ý định bằng cơ chế riêng**, ví dụ idempotency key, nhưng không vì thế mọi `POST` tự động an toàn khi retry.

Một tác vụ đọc `GET` vẫn có thể tạo log, số liệu thống kê hoặc những hiệu ứng kỹ thuật phụ; idempotency HTTP tập trung vào **tác dụng được yêu cầu** chứ không buộc hệ thống không ghi log.

### 4.2. “Cùng body” chưa chắc được hiểu là “cùng ý định”

Hai lần đặt mua một sản phẩm với số lượng giống nhau có thể là **hai đơn hàng độc lập**. Ngược lại, một lần đặt mua bị timeout rồi gửi lại là **một ý định cần được khôi phục**. Body giống nhau không đủ để phân biệt hai trường hợp.

Vì vậy:

- **Một ý định nghiệp vụ** cần một định danh ổn định giữa các lần retry.
- **Hai ý định thật sự độc lập** phải có định danh khác nhau, dù body giống hệt.
- Không nên dedupe mọi request có cùng JSON trong một khoảng thời gian tùy ý, vì có thể chặn giao dịch hợp pháp.

### 4.3. “Bấm lại” và “tự động retry” có cùng rủi ro

Nguồn retry có thể là:

- Người dùng nhấn lại nút “Tạo kiện”.
- SDK HTTP tự thử lại khi timeout.
- Reverse proxy/gateway hoặc service mesh retry upstream.
- Job scheduler chạy lại sau crash.
- Message queue giao lại event ít nhất một lần.
- Hệ thống đối tác phát lại webhook sau khi chưa nhận xác nhận.

Ngay cả khi **client ứng dụng không chủ ý retry**, một lớp khác trong hệ thống vẫn có thể gửi lặp. Khi thiết kế idempotency, cần khảo sát **toàn bộ chuỗi gọi**, không chỉ nút bấm giao diện.

## 5. Những chiến lược giảm tạo trùng: chọn theo hợp đồng thao tác

| Chiến lược | Cách áp dụng | Giới hạn cần hiểu |
| --- | --- | --- |
| **Định danh tài nguyên do client chọn + PUT** | Ghi vào URI xác định như `PUT /v1/shipment-requests/REQ-7001` theo hợp đồng | Không áp dụng được máy móc cho mọi thao tác; vẫn cần kiểm tra quyền, phiên bản và quy tắc trạng thái |
| **Idempotency key cho POST** | Cùng ý định gửi lại **cùng key**; server tra kết quả cũ | Chỉ hiệu quả nếu server triển khai atomic, scope/TTL và bảo đảm đã công bố |
| **Khóa nghiệp vụ duy nhất** | Ví dụ `clientRequestId` duy nhất trong tenant, hay unique constraint phù hợp | Không được ép `orderId` duy nhất nếu một đơn được phép có nhiều kiện |
| **Truy vấn trạng thái / đối chiếu** | `GET /v1/shipment-requests/{clientRequestId}` hoặc endpoint tra cứu được công bố | Index và trạng thái có thể bất đồng bộ; “chưa tìm thấy” chưa chắc chứng minh chưa xử lý |
| **Ràng buộc transaction và concurrency** | Ghi tác dụng phụ + bản ghi idempotency nguyên tử | Khó khi thao tác trải qua nhiều service hoặc hệ thống bên ngoài |
| **Outbox và dedupe ở consumer** | Phát event đáng tin và chống lặp downstream | Giảm lặp hiệu ứng nhưng không tạo “exactly once” toàn hệ thống |

Thường phải **kết hợp nhiều lớp**: một idempotency key ngăn request tạo trùng tại API, một business key bảo vệ tính duy nhất lâu dài, transaction bảo đảm ghi nhất quán, còn downstream worker chống xử lý lại event.

## 6. Thiết kế hợp đồng idempotency key cho POST

### 6.1. Idempotency key là gì?

**Idempotency key** là một giá trị do client gửi để đại diện cho **một thao tác logic duy nhất**. Server dùng nó để nhận biết lần gửi lại của cùng thao tác và trả kết quả phù hợp thay vì thực hiện hiệu ứng tạo mới lần nữa.

Ví dụ:

```http
POST /v1/shipments HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: c8e0a32d-22d1-47fa-9c9a-c4e2d803f518

{
  "orderId": "ORD-5831",
  "carrierId": "CAR-17",
  "serviceLevel": "STANDARD",
  "packages": [{"weightGrams": 1200}]
}
```

Client cần lưu key trước khi gửi, gắn với **ý định tạo shipment này**; khi timeout, sử dụng lại **chính key đó**. Nếu mỗi lần retry lại sinh key mới, server có thể coi đây là các thao tác độc lập và tạo trùng.

### 6.2. Những điểm bắt buộc phải công bố

| Thuộc tính hợp đồng | Câu hỏi cần trả lời | Một lựa chọn minh họa |
| --- | --- | --- |
| Nơi gửi | Header nào được chấp nhận? | `Idempotency-Key` |
| Bắt buộc hay tùy chọn | POST tạo kiện có yêu cầu key không? | Bắt buộc trên endpoint tạo kiện |
| Định dạng | Key dài bao nhiêu, ký tự nào hợp lệ? | UUID hoặc chuỗi có entropy phù hợp; giới hạn 1–128 ký tự |
| **Scope** | Hai caller khác nhau dùng cùng key có đụng nhau không? | Phân biệt theo tenant/principal hoặc application + operation |
| Phạm vi payload | Cùng key nhưng đổi body thì sao? | Từ chối với mã lỗi riêng |
| Hiệu ứng retry | Server trả response cũ, ID cũ hay trạng thái hiện tại? | Trả kết quả tạo cũ, cùng `shipmentId` |
| Đồng thời | Hai request cùng key tới đồng thời thì sao? | Chỉ một thực thi; request kia chờ hoặc nhận trạng thái đang xử lý |
| Thời hạn lưu | Key có hiệu lực chống trùng bao lâu? | Ví dụ 24 giờ, tính từ lúc ghi nhận đầu tiên |
| Hết hạn | Sau TTL request cùng key bị xử lý thế nào? | Không còn bảo đảm dedupe từ key; cần đối chiếu bằng business ID |
| Lỗi | Lỗi validation, lỗi tạm thời, lỗi đã commit được ghi nhớ như thế nào? | Chính sách cụ thể theo từng trạng thái, không cache mù mọi 5xx |
| Quyền | Có thể dùng key của người khác để lấy kết quả không? | Không; kiểm tra auth và quyền trước khi tiết lộ kết quả |

**24 giờ trong bảng chỉ là ví dụ**, không phải tiêu chuẩn chung. Nếu một client có thể retry sau vài ngày, TTL 24 giờ **không bảo vệ được** mọi lần gửi lại; phải có một cơ chế nhận diện ý định bền vững hơn hoặc quy trình xử lý an toàn.

### 6.3. Key không phải credential hay mã tài nguyên

`Idempotency-Key` **không chứng minh danh tính** và không tự cấp quyền xem shipment. Không dùng nó thay access token, API key hoặc kiểm tra tenant. Key cũng không nhất thiết là ID của shipment; nó đại diện cho thao tác **tạo** có thể dẫn tới một shipment ID riêng.

Key cần đủ khó trùng giữa những thao tác khác nhau trong scope, nhưng **độ ngẫu nhiên không thay thế việc lưu và kiểm tra nhất quán phía server**.

## 7. Bốn phản hồi phải được định nghĩa rõ

### 7.1. Lần đầu tạo thành công

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/shipments/SHP-9027

{
  "shipmentId": "SHP-9027",
  "orderId": "ORD-5831",
  "status": "CREATED"
}
```

Server ghi quan hệ giữa scope, key, dấu vân tay request và kết quả `SHP-9027`. Nếu client nhận được response này, nó có thể lưu ID và chuyển sang bước sau.

### 7.2. Gửi lại cùng key và cùng ý định, thao tác đã hoàn tất

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/shipments/SHP-9027
Idempotency-Replayed: true

{
  "shipmentId": "SHP-9027",
  "orderId": "ORD-5831",
  "status": "CREATED"
}
```

API ví dụ chọn **trả lại status và body đã ghi nhận ở lần thành công đầu**, bao gồm `201` và cùng `shipmentId`. Một dịch vụ khác có thể trả `200 OK` kèm tài nguyên đã có, hoặc `202` nếu còn đang xử lý; phải mô tả nhất quán. Header `Idempotency-Replayed` ở đây **là phần mở rộng minh họa**, không phải một header bắt buộc của HTTP.

Điều cần bảo đảm không phải “lần hai buộc có `201`” mà là **không tạo `SHP-9028` vì cùng ý định** và client biết kết quả gắn với key cũ.

### 7.3. Request cùng key đang chạy ở nơi khác

Một chính sách có thể chọn phản hồi:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Retry-After: 2

{
  "type": "https://api.example.test/problems/idempotency-in-progress",
  "title": "Operation in progress",
  "status": 409,
  "code": "IDEMPOTENCY_IN_PROGRESS",
  "detail": "Thao tác cùng khóa đang được xử lý"
}
```

Đây là **lựa chọn của API mẫu**; một server khác có thể chờ kết quả rồi replay, hoặc trả `202 Accepted` và URL kiểm tra tiến độ. Nếu dùng `Retry-After` trong quy ước này, client hiểu đó là **hướng dẫn thử lại theo hợp đồng**, không phải bằng chứng một retry sẽ chắc chắn thành công.

Quan trọng: request cùng key đang chạy **không được tự tạo thêm bản ghi shipment**. Client cần giới hạn số lần hỏi lại và giữ nguyên key.

### 7.4. Cùng key nhưng payload khác

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/idempotency-key-reused",
  "title": "Idempotency key reused with different request",
  "status": 409,
  "code": "IDEMPOTENCY_KEY_REUSE_DIFFERENT_REQUEST",
  "detail": "Khóa đã được dùng cho một nội dung yêu cầu khác"
}
```

Client không được “sửa lỗi” này bằng cách **tự sinh key mới và gửi lại y nguyên** khi chưa hiểu ý định nào đã hoàn tất. Nếu thực sự muốn tạo thao tác mới có nội dung khác, phải có quyết định nghiệp vụ mới, key mới và quy trình kiểm tra bản ghi trước đó.

**So sánh payload:** server có thể tính fingerprint từ những trường quyết định ý định, phương thức, endpoint và phiên bản hợp đồng. Cần quy định cách canonicalize JSON hoặc so sánh theo dạng dữ liệu đã chuẩn hóa để tránh nhận nhầm hai biểu diễn tương đương thành khác nhau — đồng thời **không bỏ qua những trường có thể đổi hiệu ứng**. Không dùng một hash không rõ phạm vi như bằng chứng đủ mạnh khi chính sách so sánh chưa được định nghĩa.

## 8. Vì sao server phải xử lý atomically và bảo vệ concurrency?

### 8.1. Anti-pattern: kiểm tra rồi tạo nhưng không khóa

Hai request cùng key đến đồng thời trên hai instance:

```text
Instance A: SELECT key -> chưa có
Instance B: SELECT key -> chưa có
Instance A: INSERT shipment SHP-9027
Instance B: INSERT shipment SHP-9028
Instance A: INSERT idempotency record
Instance B: INSERT idempotency record hoặc lỗi unique
```

Ngay cả khi bản ghi idempotency có unique constraint và **một lần INSERT key cuối cùng thất bại**, tác dụng phụ tạo `SHP-9028` có thể đã xảy ra trước đó. **Kiểm tra tồn tại rồi mới ghi không đủ** dưới concurrency.

### 8.2. Một mô hình transaction có thể dùng

Với tác dụng phụ nằm trong **cùng database**, server có thể dùng một transaction để giữ quyền sở hữu key và tạo shipment:

```text
function createShipment(request, principal):
    authenticateAndAuthorize(principal, request)
    validateRequest(request)
    scope = (principal.tenantId, principal.clientId, "POST /v1/shipments")
    fingerprint = canonicalFingerprint(request)

    begin transaction
        record = tryInsertUniqueIdempotencyKey(scope, key, fingerprint)

        if record already exists:
            verifySameFingerprintOrReturnConflict(record, fingerprint)
            return existingResultOrInProgressAccordingToContract(record)

        shipment = createShipmentOnce(request, principal)
        saveResultForKey(scope, key, fingerprint, shipment.id, responseMetadata)
    commit transaction

    return createdResponse(shipment)
```

Đây là **mã giả định hướng**, không phải code có thể chạy ngay. Trong thực tế:

- Cần một **unique constraint** hoặc một cơ chế đồng bộ phân tán có tính đúng đắn tương đương cho `(scope, key)`.
- Các request cùng key phải được **serialize/điều phối** để chỉ một request thực hiện tác dụng phụ. Quy tắc chờ khóa, timeout và lỗi cạnh tranh phải được thiết kế.
- Quyền trên tenant, order và carrier phải được kiểm tra theo policy hiện tại; các điều kiện có thể thay đổi phải được bảo vệ ở **ranh giới ghi**.
- Bản ghi key, trạng thái kết quả và thao tác tạo shipment cần được ghi **nhất quán/atomic** trong phạm vi transaction có thể kiểm soát.
- Khi database transaction **chưa commit**, lỗi phải rollback cả thay đổi nghiệp vụ tương ứng; khi **đã commit**, retry phải nhận lại được kết quả.

Nếu server ghi shipment nhưng không ghi bản ghi key do crash ở giữa hai transaction khác nhau, nguy cơ trùng vẫn tồn tại. Vì vậy, **thứ tự thao tác và ranh giới transaction là phần cốt lõi**, không phải chỉ thêm một header vào API.

### 8.3. Các trạng thái hữu ích của một idempotency record

| Trạng thái | Ý nghĩa | Lần retry cùng key nên làm gì? |
| --- | --- | --- |
| `IN_PROGRESS` | Có một lần xử lý đang giữ quyền thực thi | Không tạo mới; chờ hoặc trả “đang xử lý” |
| `SUCCEEDED` | Hiệu ứng đã hoàn tất theo hợp đồng | Trả kết quả cũ hoặc đường dẫn truy vấn chính xác |
| `FAILED_FINAL` | Đã từ chối một cách xác định, không có hiệu ứng cần khôi phục theo quy tắc | Trả lỗi cuối đã công bố hoặc áp dụng chính sách khác |
| `UNKNOWN/RECONCILING` | Cần đối chiếu tác dụng phụ để kết luận | Không tự thực hiện lại; chuyển sang kiểm tra kết quả |

Tên trạng thái ở đây **không phải enum chuẩn của HTTP**. Một implementation có thể chọn cách đặt tên khác. Quan trọng là server không được “đoán thất bại” khi không biết giao dịch bên ngoài đã thành công hay chưa.

### 8.4. Lease, crash và bản ghi bị kẹt

Một request có thể ghi `IN_PROGRESS` rồi instance crash. Nếu mọi retry đều bị chặn vĩnh viễn, hệ thống mất khả năng phục hồi. Nhưng nếu hết lease rồi bất kỳ worker nào cũng tạo lại ngay, có thể gây trùng khi worker cũ chưa chết hẳn hoặc đã gọi hệ thống ngoài.

Cần một quy trình **reconciliation/recovery**: xác định giao dịch gốc đã có hiệu ứng hay chưa, dùng fencing token/khóa/phiên bản thích hợp khi có cạnh tranh, bảo đảm worker hết quyền không thể ghi kết quả muộn và chỉ tiếp tục sau khi đã khôi phục trạng thái đáng tin.

## 9. Dedupe không chỉ là cùng key: sự duy nhất trong nghiệp vụ

### 9.1. Tránh unique constraint sai

Một đơn `ORD-5831` có thể được phép tách thành **nhiều shipment hợp pháp**. Vì vậy:

```text
UNIQUE(orderId)  // Có thể sai nghiệp vụ nếu một đơn được chia kiện nhiều lần.
```

Một khóa nghiệp vụ thích hợp hơn có thể là **`clientRequestId` duy nhất trong tenant** hoặc một mã lệnh fulfillment có vòng đời xác định:

```json
{
  "clientRequestId": "FULFILL-ORD-5831-PARCEL-1",
  "orderId": "ORD-5831",
  "carrierId": "CAR-17",
  "packages": [{"weightGrams": 1200}]
}
```

Nếu `clientRequestId` là định danh **vĩnh viễn cho một ý định tạo shipment**, server có thể đặt unique constraint theo `tenantId + clientRequestId` và hỗ trợ truy vấn lại. Nhưng **đừng tự suy ra** rằng mọi mã bên client đều đủ ổn định; phải định nghĩa rõ ý nghĩa duy nhất của nó.

### 9.2. Scope và thời gian tồn tại của key

Ví dụ key `create-shipment-ORD-5831-01` được lưu 24 giờ. Sau 48 giờ, retry với cùng header có thể bị coi là request mới nếu bản ghi đã bị xóa. Cần:

- Công bố TTL và giới hạn bảo đảm dedupe.
- Khuyên client **không retry vô hạn** sau khi hết hạn.
- Duy trì một **định danh nghiệp vụ có thể đối chiếu** hoặc một quy tắc duy nhất bền vững nếu cần chống tạo trùng lâu hơn.
- Kiểm soát việc xử lý khóa hết hạn khi một transaction liên quan **vẫn còn đang chạy**.

**Key hết hạn không có nghĩa shipment đã bị xóa.** Vòng đời bản ghi idempotency và vòng đời tài nguyên nghiệp vụ là hai điều khác nhau.

### 9.3. Không dùng chung key cho các ý định khác nhau

Nếu người dùng cố ý tạo hai shipment độc lập cho cùng đơn, mỗi thao tác phải có key riêng. Nếu người dùng sửa số cân nặng sau một lần timeout, đó có thể là **ý định mới** hoặc yêu cầu sửa shipment đã tạo; cần **đối chiếu kết quả cũ trước**.

**Sinh key mới để thoát một lỗi đang xử lý không phải một cách retry an toàn.**

## 10. Quy trình phía client khi kết quả chưa rõ

### 10.1. Mô hình trạng thái ứng dụng

```mermaid
flowchart TD
    A["Tạo ý định X và lưu idempotency key"] --> B["Gửi POST lần đầu"]
    B --> C{"Nhận phản hồi rõ ràng?"}
    C -->|"201/200 hoàn tất"| D["Ghi nhận shipmentId và hoàn thành"]
    C -->|"202 Accepted"| E["Theo dõi operation/status theo hợp đồng"]
    C -->|"Lỗi chắc chắn không xử lý hoặc validation"| F["Sửa dữ liệu/đóng ý định theo hợp đồng"]
    C -->|"Timeout, mất kết nối hoặc lỗi mơ hồ"| G["Trạng thái kết quả chưa rõ"]
    G --> H{"Có API đối chiếu theo key/clientRequestId?"}
    H -->|Có| I["Truy vấn kết quả / trạng thái"]
    H -->|Không| J["Retry có giới hạn, giữ nguyên key, nếu server cam kết chống lặp"]
    I --> K{"Đã thấy hiệu ứng?"}
    K -->|Có| D
    K -->|"Chưa xong/chưa chắc"| L["Chờ/backoff trong deadline"]
    L --> I
    J --> M{"Kết quả retry?"}
    M -->|Replay kết quả| D
    M -->|"Đang xử lý"| L
    M -->|"Vẫn mơ hồ"| N["Dừng khi hết budget, chuyển đối soát"]
```

Sơ đồ là định hướng khái niệm. **Nếu service không hỗ trợ idempotency và không có cách tra cứu**, retry `POST` sau timeout có thể rủi ro; ứng dụng nên đặt yêu cầu vào trạng thái **“cần xác minh”** và có quy trình đối soát/thao tác thủ công thay vì âm thầm tạo yêu cầu mới.

### 10.2. Các bước vận hành nên có

1. Khi người dùng quyết định tạo shipment, sinh **một key cho ý định**, lưu cùng dữ liệu request và trạng thái `PENDING` trước khi gửi.
2. Gửi request tới endpoint theo hợp đồng; dùng timeout hợp lý và nhận diện lỗi vận chuyển, lỗi HTTP, lỗi nghiệp vụ khác nhau.
3. Nếu nhận `201`/`200` đã xác nhận hoàn tất, lưu `shipmentId` và chuyển trạng thái local sang `CONFIRMED`.
4. Nếu nhận `202`, truy vấn/trông đợi kết quả theo cơ chế operation API; **`202` chỉ nghĩa được tiếp nhận, không bảo đảm đã tạo shipment**.
5. Nếu response bị mất hoặc chứa tín hiệu mơ hồ, **giữ trạng thái `UNKNOWN`**, giữ nguyên key và payload. Ưu tiên đối chiếu nếu server có endpoint hỗ trợ.
6. Chỉ retry khi API **công bố đảm bảo chống lặp** hoặc có lý do chắc chắn thao tác chưa được gửi; giữ nguyên key, giới hạn số lần và thời gian, dùng backoff+jitter.
7. Khi vượt deadline hoặc TTL, chuyển sang quy trình **reconciliation/manual review**, không sinh key mới rồi gửi mù.

### 10.3. Client phải lưu key bền vững

Nếu key chỉ nằm trong bộ nhớ của một tab, việc tải lại trang hoặc khởi động lại worker có thể làm mất key. Client có thể tạo một key mới rồi gửi lại “tạo shipment” dù thao tác đầu đã thành công.

Với thao tác có chi phí cao, nên lưu **ý định, idempotency key, request fingerprint và trạng thái kết quả** trong một kho phù hợp với kiến trúc, có kiểm soát quyền và thời hạn lưu. Tránh lưu bearer token/secret cùng record nếu không thực sự cần.

### 10.4. Mã giả retry an toàn

```text
operation = loadOrCreatePendingOperation(
    businessIntent = "create shipment for ORD-5831 parcel 1"
)
key = operation.idempotencyKey

for attempt from 1 to MAX_ATTEMPTS:
    response = sendPost(
        path = "/v1/shipments",
        body = operation.originalBody,
        idempotencyKey = key,
        timeout = REQUEST_TIMEOUT
    )

    if response confirms shipment created or replays success:
        saveConfirmedShipment(response.shipmentId)
        stop

    if response says operation accepted or in progress:
        waitAccordingToContractAndDeadline()
        continue with status check or retry same key

    if response is definitive validation/authorization failure:
        saveDefinitiveFailure(response.code)
        stop

    if response missing or ambiguous:
        if lookupByClientRequestId is available:
            reconcileExistingOperation()
        if safeRetryNotGuaranteed or deadlineExceeded:
            markNeedsReconciliation()
            stop
        waitWithBoundedBackoffAndJitter()

markNeedsReconciliationIfStillUnknown()
```

Đây là **mã giả**, không phải code để copy vào production. Trong thực tế cần quản lý cancellation, trạng thái bất đồng bộ, nhiều worker tranh cùng một ý định và tiêu chí lỗi nào “definitive” theo chính hợp đồng. **Không tự coi mọi `400`, `409` hay `5xx` giống nhau**.

## 11. Sử dụng mã HTTP đúng khi retry và đối chiếu

| Response / tình huống | Hàm ý đối với lần thử tiếp theo |
| --- | --- |
| `201 Created` | Tài nguyên được tạo; lưu ID, không tạo mới cùng ý định |
| `200 OK` khi replay | Có thể là kết quả có sẵn theo hợp đồng |
| `202 Accepted` | Request được nhận để xử lý; phải theo dõi tiến độ, không suy là hoàn tất |
| `400 Bad Request` / `422 Unprocessable Content` | Thường cần sửa dữ liệu; chỉ xem là “không xử lý” theo cam kết cụ thể |
| `401 Unauthorized` | Sửa credential; nếu kết quả một lần gửi trước còn mơ hồ vẫn phải giữ ý định/key |
| `403 Forbidden` | Không tự retry y nguyên với hy vọng có quyền; cần xem lại chính sách |
| `409 Conflict` | Có thể là key đang chạy, key sai payload hoặc xung đột nghiệp vụ; phải đọc `code` |
| `412 Precondition Failed` | Điều kiện `If-Match`/phiên bản không khớp; kiểm tra trạng thái trước khi thay đổi |
| `429 Too Many Requests` | Giảm tốc độ, cân nhắc `Retry-After`; giữ key khi thử lại cùng ý định |
| `502` / `503` / `504` | Không kết luận thao tác chưa thực hiện; dùng key và đối soát |
| Timeout hoặc mất kết nối | **UNKNOWN** tới khi có bằng chứng xác nhận |

### 11.1. `Retry-After` chỉ hướng dẫn lúc nào, không chứng minh được an toàn

`Retry-After` có thể chứa **số giây chờ** hoặc **HTTP-date** theo HTTP. Nếu nhận:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 5
```

client có thể cân nhắc chờ ít nhất năm giây, nhưng **không mặc định** request `POST` trước đó không có hiệu ứng. Sự an toàn của retry đến từ **ngữ nghĩa operation, idempotency contract và trạng thái được đối chiếu**, chứ không đến từ riêng header này.

### 11.2. Backoff và retry budget tránh nhân sự cố thành quá tải

Ví dụ chính sách phía client:

```text
maxAttempts = 4
totalDeadline = 30 seconds
delays = jitteredExponentialBackoff(base=0.5s, cap=8s)
honor Retry-After when valid and within deadline
retries use original body + original idempotency key
on exhaustion -> NEEDS_RECONCILIATION, not NEW_OPERATION
```

Không phải công thức này phù hợp mọi API. Một tác vụ dài 15 phút cần deadline và cơ chế status khác; một thanh toán giá trị lớn có thể cần đối soát chặt hơn thay vì retry tự động.

## 12. Khi server xử lý bất đồng bộ, phân biệt “đã tiếp nhận” và “đã hoàn tất”

Một API có thể trả:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/operations/OP-731

{
  "operationId": "OP-731",
  "status": "PENDING"
}
```

Server có thể cần đặt job vào queue, gọi carrier bên thứ ba, tạo nhãn rồi mới biết shipment đã được tạo thành công. `202` **không cam kết** cuối cùng sẽ thành công, và Location trong ví dụ là **URI theo dõi được API tự định nghĩa**, không phải yêu cầu bắt buộc của mọi response `202`.

Một API trạng thái:

```http
GET /v1/operations/OP-731 HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

```json
{
  "operationId": "OP-731",
  "status": "SUCCEEDED",
  "result": {
    "shipmentId": "SHP-9027"
  }
}
```

Hợp đồng nên công bố các trạng thái như `PENDING`/`RUNNING`/`SUCCEEDED`/`FAILED`, quyền truy cập operation và cách phân biệt lỗi tạm thời với lỗi cuối. **Một request thứ hai cùng key phải tham chiếu cùng operation**, không tự tạo một job mới trong khi job đầu còn chạy.

### 12.1. “Chưa tìm thấy” chưa chắc là “chưa tồn tại”

Giả sử API tra cứu shipment bằng `clientRequestId` dùng search index cập nhật chậm. Ngay sau khi POST tạo thành công, truy vấn có thể trả collection rỗng vì dữ liệu chưa được đánh chỉ mục. Client không được coi kết quả này là bằng chứng chắc chắn chưa tạo, trừ khi API **cung cấp ràng buộc nhất quán đủ mạnh**.

Một endpoint đối chiếu nên được thiết kế trên **nguồn kết quả có semantics rõ**, ví dụ trạng thái operation/key nằm cùng transaction với thao tác tạo hoặc một cơ chế lưu kết quả đáng tin khác. Nếu chỉ tìm kiếm theo từ khóa trên chỉ mục eventual consistency, kết quả âm tính có thể không đủ.

## 13. Một database transaction không giải quyết hết hiệu ứng phân tán

### 13.1. Ghi DB xong, gọi hệ thống ngoài thì sao?

Giả sử việc tạo shipment gồm:

1. Ghi shipment nội bộ.
2. Gọi Carrier API để mua nhãn.
3. Phát sự kiện `shipment.created`.
4. Gửi email xác nhận.

Database có thể transaction cho bước 1, nhưng **không tự rollback được nhãn đã mua ở Carrier API**. Nếu bước 2 thành công mà phản hồi từ carrier mất, hệ thống lại có một **ambiguous outcome** ở cấp service-to-service.

```mermaid
sequenceDiagram
    participant A as Shipments API
    participant D as Local Database
    participant C as Carrier API
    A->>D: Ghi shipment và trạng thái PENDING
    D-->>A: COMMIT
    A->>C: POST mua nhãn, key K-carrier
    C->>C: Tạo nhãn LABEL-1
    Note over C,A: Response mất, A timeout
    A->>C: Retry với K-carrier giống cũ
    C-->>A: Replay kết quả LABEL-1
    A->>D: Ghi nhãn vào shipment
```

Sơ đồ này **chỉ an toàn nếu Carrier API cũng cam kết chống lặp cho key `K-carrier`**. Nếu carrier không có cơ chế tương ứng, Shipments API phải dùng tra cứu mã đơn bên carrier, reconciliation hoặc quy trình thủ công thay vì tự mua lại nhãn không kiểm soát.

### 13.2. Transactional outbox hỗ trợ phát event sau commit

Một cách giảm tình huống **database commit thành công nhưng event không được phát** là ghi:

```text
Trong cùng local transaction:
  INSERT shipment SHP-9027
  INSERT idempotency_result(key -> SHP-9027)
  INSERT outbox_event(EVT-0192, shipment.created)
COMMIT

Worker đọc outbox:
  publish EVT-0192 tới broker
  đánh dấu đã chuyển (có thể retry)
```

Kỹ thuật này giúp tránh **mất ý định phát event** giữa DB và broker, nhưng worker có thể publish cùng event nhiều lần khi crash sau publish mà trước khi đánh dấu. Vì vậy consumer cần **inbox/deduplication** theo event ID hoặc một cơ chế xử lý lũy đẳng theo nghiệp vụ.

### 13.3. Event giao lại cũng là một hình thức retry

Ví dụ cùng `EVT-0192` được giao hai lần:

```json
{
  "eventId": "EVT-0192",
  "type": "shipment.created",
  "shipmentId": "SHP-9027",
  "occurredAt": "2026-11-27T10:00:00Z"
}
```

Nếu mỗi event làm hệ thống gửi email hoặc trừ hạn mức thêm một lần, việc xử lý trùng gây tác dụng phụ. Worker nên xác định **event ID và ý nghĩa nghiệp vụ** cùng phạm vi dedupe, sau đó ghi trạng thái đã xử lý và tác dụng phụ **nhất quán trong phạm vi có thể**.

Không được dùng một idempotency key của client cho mọi bước downstream một cách máy móc: mỗi operation có thể cần namespace riêng (`create-shipment`, `purchase-label`, `send-notification`) để tránh nhầm lẫn các ý định khác nhau.

### 13.4. Không hứa “exactly once” cho toàn mạng chỉ bằng một header

Hệ thống phân tán có mất gói, timeout, crash và nhiều thành phần sở hữu trạng thái khác nhau. Một số nền tảng có thể cung cấp bảo đảm **exactly-once trong phạm vi xác định**, nhưng một header `Idempotency-Key` hoặc một transaction DB **không tự bảo đảm chỉ có đúng một tác dụng phụ trên mọi service bên ngoài**.

Điều API nên công bố là **bảo đảm có phạm vi**, ví dụ: “Trong 24 giờ kể từ khi chấp nhận key, cùng principal/operation/key và payload sẽ không tạo nhiều hơn một shipment nội bộ; việc mua nhãn được chống lặp/đối chiếu theo chính sách riêng”. Tránh lời hứa không thể kiểm chứng như “không bao giờ có trùng trong mọi trường hợp”.

## 14. Tính nhất quán, quyền và thông tin nhạy cảm trong đối chiếu

### 14.1. Kết quả trả lại theo key vẫn cần authorization

Nếu client A và B vô tình gửi cùng chuỗi key, hệ thống **không được replay shipment của A cho B**. Scope key phải xét tenant/principal/client và endpoint/operation theo hợp đồng, đồng thời **xác minh quyền hiện tại** trước khi trả body, Location hoặc trạng thái operation.

Ngay cả client từng có quyền nhưng quyền đã bị thu hồi cũng không mặc nhiên được đọc dữ liệu chỉ vì biết key. Bản ghi idempotency chứa ID hoặc response cũ có thể là dữ liệu nhạy cảm; chính sách replay phải không tạo đường vòng qua object-level authorization.

### 14.2. Trạng thái nghiệp vụ cũng cần được xác minh khi retry

Một idempotency key có thể bảo đảm không tạo thêm shipment, nhưng không tự giải quyết:

- Đơn hàng đã bị hủy giữa các lần gọi.
- Carrier bị thay đổi phân công.
- Người dùng mất quyền hoặc hết phiên.
- Shipment đã được giao/xóa sau khi tạo.

Nếu API replay **response được chụp tại lúc tạo**, các trường như `status: CREATED` có thể **không còn là trạng thái hiện tại**. Hợp đồng phải chỉ rõ replay là **kết quả ban đầu** hay **biểu diễn mới nhất**; client cần dùng `GET /shipments/{id}` để xem trạng thái thực nếu cần.

### 14.3. Key, fingerprint và log

- Không ghi access token hoặc API key vào log.
- Tránh log nguyên body chứa địa chỉ/số điện thoại chỉ để so khớp retry.
- Có thể lưu fingerprint và metadata tối thiểu, nhưng phải thiết kế tránh rò rỉ nội dung nhạy cảm và collision/nhầm scope theo chính sách.
- Giới hạn độ dài, ký tự và số lượng key một principal được tạo để ngăn dùng kho idempotency như nơi gây quá tải.
- Không coi key là bearer credential; chỉ key không đủ để lấy kết quả của người khác.

## 15. Vận hành và quan sát khi có kết quả không rõ

Để hỗ trợ điều tra, nên phân biệt **lỗi client quan sát** với **trạng thái giao dịch thực tế**:

| Metric/nhật ký | Mục đích |
| --- | --- |
| Số request có idempotency key | Phát hiện client chưa thực hiện hợp đồng |
| Tỷ lệ lần đầu / replay / in-progress | Đánh giá số retry và tải do retry |
| Tỷ lệ key reuse với payload khác | Phát hiện bug tạo key hoặc hành vi không đúng |
| Số operation ở trạng thái `UNKNOWN`/`RECONCILING` | Biết quy mô tình huống chưa rõ kết quả |
| Độ trễ lưu kết quả sau commit | Phát hiện điểm gây kết quả mơ hồ |
| Số shipment trùng `clientRequestId` | Kiểm chứng bảo đảm duy nhất nghiệp vụ |
| Số job outbox gửi lại và event deduped | Theo dõi độ tin cậy pipeline bất đồng bộ |
| Số yêu cầu đối soát thủ công | Đo chi phí xử lý mơ hồ và ưu tiên cải tiến API |
| `429`/`503` và retry rate | Phát hiện retry storm/cạn tài nguyên |

Request ID, trace ID, `clientRequestId` và shipment ID hỗ trợ đối chiếu, nhưng mỗi loại có **vai trò khác nhau**:

- **Request ID:** một lượt HTTP cụ thể; mỗi retry có thể có request ID mới.
- **Idempotency key:** cùng ý định giữa các lần HTTP.
- **Operation ID:** một tác vụ xử lý có thể kéo dài.
- **Resource ID:** shipment đã được tạo.

Không dùng request ID như idempotency key nếu request ID được sinh mới ở mỗi retry. Không tạo dashboard với nhãn metric là nguyên chuỗi key/ID tùy ý gây cardinality lớn; cần chuẩn hóa, giới hạn và kiểm soát truy cập log.

## 16. Ma trận kiểm thử nguy cơ tạo trùng và recovery

Để kiểm thử chính xác, cần một môi trường có thể **giả lập mất response sau commit**, request song song, worker crash, event giao lại và kết nối downstream timeout. Chỉ kiểm tra hai lần POST liên tiếp trong happy path chưa đủ.

| Mã | Kịch bản | Kết quả phải chứng minh |
| --- | --- | --- |
| R01 | Gửi một POST với key hợp lệ | Tạo đúng một shipment, trả ID |
| R02 | Cùng key + cùng payload sau `201` | Trả cùng shipment/operation theo hợp đồng, không tạo thêm |
| R03 | Mất response **sau DB commit**, retry cùng key | Chỉ có một shipment, client lấy lại được ID |
| R04 | Timeout **trước khi server tiếp nhận** | Có thể xử lý một lần khi retry; không bỏ ý định |
| R05 | Server đang xử lý, client timeout và retry cùng key | Không có hai worker cùng tạo tác dụng phụ |
| R06 | Hai POST đồng thời cùng key từ hai instance | Có kiểm soát atomic/unique; chỉ một hiệu ứng |
| R07 | Cùng key nhưng `carrierId` khác | Báo mismatch; không tạo shipment mới |
| R08 | Cùng key nhưng JSON khác thứ tự field, ngữ nghĩa giống | Hành vi theo fingerprint/canonicalization đã công bố |
| R09 | Hai key khác nhau, hai ý định hợp pháp | Không chặn nhầm tạo hai shipment nếu nghiệp vụ cho phép |
| R10 | Cùng key ở hai tenant khác nhau | Không lẫn dữ liệu hoặc trả kết quả tenant kia |
| R11 | Key hợp lệ nhưng caller mất quyền đọc | Không replay dữ liệu nhạy cảm ngoài quyền |
| R12 | Bỏ `Idempotency-Key` ở endpoint bắt buộc | Lỗi rõ ràng; không tạo một shipment ngoài hợp đồng |
| R13 | Key hết TTL và retry muộn | Client biết giới hạn bảo đảm; cơ chế business reconciliation hoạt động |
| R14 | Record `IN_PROGRESS` bị kẹt sau crash | Có recovery có kiểm soát, không tạo trùng |
| R15 | Crash giữa ghi shipment và lưu key | Tính atomic/rollback hoặc phục hồi ngăn tạo trùng |
| R16 | Server trả `202` rồi response mất | Client truy được cùng operation, không tạo job thứ hai |
| R17 | Tra cứu bằng search index chậm sau khi commit | Không suy “chưa có” thành quyền tạo mới |
| R18 | Carrier API đã mua nhãn nhưng timeout | Không mua nhãn thứ hai chỉ vì retry ở service cha |
| R19 | Outbox publish rồi worker crash trước đánh dấu | Event có thể giao lại, consumer dedupe theo hợp đồng |
| R20 | Retry storm khi API tạm quá tải | Backoff/jitter, retry budget và rate limit giảm khuếch đại tải |
| R21 | Cùng key với dữ liệu có lỗi validation | Hành vi ghi nhớ/thử lại lỗi rõ theo hợp đồng; không gây side effect |
| R22 | Key bị dùng ở operation khác | Namespace/scope không gây collision sai |
| R23 | Client reload sau timeout | Khôi phục **key cũ**, không tự sinh ý định mới |
| R24 | Hai worker client cùng xử lý một bản ghi pending | Đồng bộ trạng thái client hoặc server chống tác dụng phụ kép |

### 16.1. Kịch bản Gherkin: mất response sau commit

```gherkin
Feature: Tạo shipment không trùng khi kết quả HTTP chưa rõ

  Scenario: Server tạo thành công nhưng phản hồi bị mất
    Given client tạo ý định X với idempotency key K
    And body tạo shipment cho ORD-5831 được lưu bền vững
    When client gửi POST /v1/shipments với key K
    And server commit shipment SHP-9027
    And response 201 từ server không tới client
    And client retry cùng body và cùng key K
    Then server không tạo shipment thứ hai
    And client nhận lại kết quả gắn với SHP-9027
    And chỉ một shipment được tính cho ý định X

  Scenario: Hai request cùng key đến đồng thời
    Given request A và B có cùng principal, endpoint, key K và body
    When A và B đến hai API instance cùng thời điểm
    Then không có hai transaction tạo shipment độc lập
    And phản hồi A/B tuân chính sách completed hoặc in-progress

  Scenario: Key bị dùng cho body khác
    Given key K đã gắn với yêu cầu tạo shipment cho CAR-17
    When client gửi lại key K nhưng đổi sang CAR-18
    Then API trả mã IDEMPOTENCY_KEY_REUSE_DIFFERENT_REQUEST
    And không tự tạo shipment mới
```

### 16.2. Kiểm tra trạng thái, không chỉ HTTP status

Với mỗi test, cần đếm:

1. Bao nhiêu shipment thực sự được tạo?
2. Bao nhiêu nhãn carrier đã được mua?
3. Bao nhiêu sự kiện nghiệp vụ đã được xử lý thành công?
4. Có thao tác nào được thực hiện dưới tenant/quyền sai không?
5. Client có truy hồi đúng ID của ý định ban đầu không?
6. Có record `UNKNOWN` tồn đọng, job vô hạn hoặc key bị khóa kẹt không?

Một test trả `201` ở lần retry nhưng âm thầm tạo hai shipment vẫn **thất bại**. Ngược lại, response lần retry có status khác lần đầu **không nhất thiết sai** nếu hợp đồng định nghĩa rõ và chỉ có một hiệu ứng.

## 17. Những hiểu nhầm thường gặp

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Timeout nghĩa là server chưa nhận request.” | Có thể server đã commit rồi response bị mất |
| “`504` nghĩa là upstream rollback.” | Gateway timeout không khẳng định rollback |
| “Mọi `5xx` đều retry POST an toàn.” | Có thể có side effect; cần contract/idempotency/reconciliation |
| “POST trùng body luôn nên bị loại.” | Hai ý định độc lập có thể có cùng body |
| “Retry cứ tạo key mới để tránh 409.” | Key mới có thể tạo thêm một hiệu ứng khác |
| “Có key thì không cần unique constraint/transaction.” | Hai request đồng thời vẫn có thể tạo trùng nếu implementation sai |
| “Đã có unique constraint trên key là đủ.” | Nếu side effect được ghi trước constraint, vẫn có thể trùng |
| “Idempotency key là token phân quyền.” | Key không chứng minh danh tính hoặc quyền tài nguyên |
| “`202` nghĩa là đã tạo shipment.” | Chỉ được chấp nhận xử lý, kết quả cuối chưa biết |
| “GET collection rỗng chứng minh POST chưa chạy.” | Search/index có thể trễ và chưa có bảo đảm âm tính |
| “Xóa key sau TTL cũng xóa shipment.” | Key là metadata chống lặp, khác lifecycle tài nguyên |
| “Có transaction DB là mọi email/nhãn/event exactly-once.” | Các hệ thống ngoài transaction cần cơ chế chống lặp/đối soát riêng |
| “Có `Retry-After` là request an toàn để gửi lại.” | Header hướng dẫn thời gian chờ, không bảo đảm không có side effect |
| “Tài nguyên dùng UUID nên không thể bị tạo trùng.” | Hai UUID khác nhau vẫn có thể đại diện cùng một ý định |
| “`If-Match` thay thế idempotency key.” | `If-Match` kiểm soát phiên bản/điều kiện; idempotency giải quyết retry ý định |

## 18. Bài tập tình huống: thanh toán và đặt chỗ

Một khách hàng nhấn “Thanh toán” cho đơn `ORD-5831`. Ứng dụng gửi:

```http
POST /v1/payments HTTP/1.1
Host: payments.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: pay-ORD-5831-attempt-01

{
  "orderId": "ORD-5831",
  "amountMinor": 150000,
  "currency": "VND"
}
```

Gateway trả `504 Gateway Timeout`. Server thanh toán có thể đã gửi lệnh thu tiền cho nhà cung cấp dịch vụ thanh toán nhưng chưa trả kết quả cho client. Người dùng bấm lại, SDK tự retry, đồng thời một job đối soát cũng chạy.

**Câu hỏi:**

1. Từ `504`, client có thể kết luận tiền chưa bị thu không? Vì sao?
2. Client phải dùng cùng `Idempotency-Key` hay tạo key mới khi retry **cùng ý định thanh toán**?
3. Server cần lưu gì theo `(principal, operation, key)` để không thu tiền hai lần? Cần kiểm soát đồng thời ở đâu?
4. Nếu request mới dùng cùng key nhưng `amountMinor = 200000`, server nên xử lý ra sao?
5. Nếu nhà cung cấp thanh toán không hỗ trợ idempotency, server trung gian có thể khẳng định “exactly once” sau mọi timeout không?
6. `GET /v1/payments?orderId=ORD-5831` trả mảng rỗng do chỉ mục cập nhật chậm có đủ để tạo thanh toán mới không?
7. Nếu key đã hết TTL nhưng khoản thu có thể đã xảy ra tuần trước, cách giảm nguy cơ thu trùng là gì?
8. Hai nhân viên bấm thanh toán đồng thời trên hai máy, cần lớp bảo vệ nào ở API và ở dữ liệu nghiệp vụ?
9. Nếu token người dùng mất quyền truy cập đơn sau khi đã thanh toán, có được replay chi tiết thanh toán chỉ vì biết key không?
10. Trong một hệ thống đặt chỗ, “giữ một ghế tạm thời” và “thu tiền mua ghế” có cần các idempotency namespace khác nhau không?

**Gợi ý:** `504` không chứng minh thất bại nghiệp vụ; retry cùng key và payload theo hợp đồng, cùng một ý định phải ánh xạ tới cùng operation/result; server dùng atomic uniqueness, đối chiếu downstream và business identifier bền vững; không lấy kết quả search chưa nhất quán làm bằng chứng chưa có; khóa phải gắn quyền; các thao tác khác nhau cần scope/key riêng.

## 19. Checklist trước khi công bố một thao tác có tác dụng phụ

1. **Nêu tác dụng phụ:** thao tác có thể tạo tài nguyên, trừ tiền, mua nhãn, gửi email hoặc phát event nào?
2. **Định nghĩa ý định nghiệp vụ:** một request mới khác một retry như thế nào?
3. **Chọn ngữ nghĩa HTTP phù hợp:** GET an toàn, PUT idempotent khi phù hợp, POST tạo mới cần cơ chế chống lặp nếu phải retry.
4. **Công bố Idempotency-Key:** header, yêu cầu bắt buộc, scope, định dạng, TTL, kiểm tra cùng payload và chính sách replay.
5. **Bảo vệ concurrency:** unique constraint/locking/transaction, không dựa vào `SELECT` rồi `INSERT` rời rạc.
6. **Có bản ghi trạng thái đáng tin:** pending/in-progress/succeeded/unknown, kết quả gắn đúng resource/operation.
7. **Có đường đối chiếu:** operation status hoặc lookup theo business intent; rõ về độ nhất quán dữ liệu.
8. **Không đẩy lỗi sang consumer:** tránh bắt client phỏng đoán thao tác đã commit sau timeout.
9. **Đảm bảo quyền:** key không vượt tenant/principal, kết quả replay không làm lộ dữ liệu sau khi thu hồi quyền.
10. **Giữ an toàn dưới retry:** giới hạn attempts/deadline, backoff+jitter, tôn trọng `Retry-After` nhưng không coi nó là bảo đảm lũy đẳng.
11. **Xét downstream:** payment/carrier APIs, queue, outbox, webhook và consumer dedupe có chính sách riêng.
12. **Phân biệt HTTP error:** `201`/`202`/`409`/`429`/`503`/`504` không tự thể hiện mọi điều kiện trạng thái nội bộ.
13. **Quản lý TTL và recovery:** key hết hạn/record kẹt/crash phải có reconciliation, không retry vô hạn.
14. **Kiểm thử fault injection:** mất response sau commit, hai request song song, crash trước/sau commit, event giao lại và index trễ.
15. **Đo tác dụng phụ thực:** số shipment, nhãn, giao dịch và event đã xử lý — không chỉ số HTTP request.
16. **Đánh giá thay đổi hợp đồng:** siết TTL, đổi mã lỗi hoặc thay cơ chế fingerprint/replay có thể ảnh hưởng client đang triển khai retry.

## 20. Tổng kết

Nguy cơ tạo trùng xuất hiện khi **client không biết thao tác trước đã xảy ra hay chưa nhưng vẫn gửi lại một lệnh có tác dụng phụ**. Timeout, mất kết nối, `502`/`503`/`504` hoặc lỗi ứng dụng không phải bằng chứng đáng tin rằng server chưa ghi dữ liệu. Với thao tác như `POST` tạo shipment hay thanh toán, retry mù có thể tạo nhiều tài nguyên, trừ tiền nhiều lần hoặc phát sự kiện trùng.

Một hợp đồng API đáng tin cậy phải giúp bên gọi giữ **cùng một ý định** qua các lần thử, dùng **idempotency key hoặc định danh nghiệp vụ bền vững**, kiểm soát đồng thời và transaction phía server, cung cấp đường **tra cứu/đối chiếu kết quả**, đồng thời mở rộng cơ chế chống lặp tới các hệ thống downstream. Khi biết rõ **phạm vi bảo đảm, thời hạn key, lỗi HTTP và giới hạn retry**, hai hệ thống có thể phục hồi sau lỗi mạng mà không biến một yêu cầu hợp lệ thành nhiều tác dụng phụ ngoài ý muốn.
