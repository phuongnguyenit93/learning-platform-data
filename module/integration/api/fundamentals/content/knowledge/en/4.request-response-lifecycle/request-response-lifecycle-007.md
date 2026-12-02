# Vì sao không nhận được response chưa đủ để kết luận thao tác thất bại

## 1. Một giao dịch thành công nhưng ứng dụng báo lỗi

Khách mua hàng nhấn **Thanh toán** trên ứng dụng. Ứng dụng gửi lệnh tới API thanh toán, chờ vài giây rồi hiển thị “Kết nối thất bại” vì không nhận được response. Người dùng nhấn lại và bị trừ tiền hai lần.

Điều gì đã xảy ra? Một khả năng là lần gọi đầu **đã đến máy chủ, được xử lý và ghi nhận thành công**, nhưng phản hồi bị mất trên đường trở về. Ứng dụng chỉ biết mình không nhận được kết quả; nó **không có đủ bằng chứng để kết luận lệnh đã thất bại**.

Đây là vấn đề trung tâm của chương **Vòng đời request–response và ranh giới lỗi qua mạng** trong `INTEGRATION_API_FUNDAMENTALS`. Khi xem API là hợp đồng giao tiếp giữa các hệ thống, ta phải định nghĩa không chỉ request, response và mã HTTP, mà cả hành vi khi mất kết nối, timeout, retry, xử lý trùng và đối soát. Những quyết định này ảnh hưởng trực tiếp đến bảo mật, độ tin cậy, tính đúng đắn nghiệp vụ và trải nghiệm người dùng.

Sau bài này, người học có thể:

- Phân biệt **không nhận được phản hồi** với **server từ chối yêu cầu** và **thao tác nghiệp vụ thất bại**.
- Chỉ ra các điểm mà request hoặc response có thể bị mất, trong khi trạng thái cuối cùng tại server không được client quan sát.
- Chọn cách retry theo ngữ nghĩa của thao tác HTTP và thiết kế idempotency phù hợp cho lệnh ghi.
- Thiết kế cơ chế tra cứu kết quả bằng `operationId`, `clientRequestId` hoặc tài nguyên trạng thái.
- Quy định timeout, lỗi, trạng thái chưa xác định, observability và phương án đối soát trong hợp đồng tích hợp.

## 2. Vòng đời của một request và giới hạn quan sát

Một request thường đi qua nhiều tầng: ứng dụng, thư viện HTTP, DNS/TLS, kết nối mạng, load balancer hoặc API gateway, dịch vụ ứng dụng và hệ thống lưu trữ. Response đi ngược lại qua các tầng đó. **Không phải mọi tầng đều biết giao dịch nghiệp vụ thực sự đã đến bước nào.**

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant S as Service
    participant D as Database/Ledger
    C->>G: POST /payments + requestId
    G->>S: Chuyển tiếp request
    S->>D: Ghi nhận thanh toán
    D-->>S: COMMIT thành công
    S-->>G: 201 Created + paymentId
    Note over G,C: Mất kết nối / client hết thời gian chờ
    G--xC: Response không tới client
    Note over C: Client thấy timeout
    Note over S,D: Thanh toán có thể đã thành công
```

Ở sơ đồ trên, client **có bằng chứng về timeout của chính nó**, nhưng không có bằng chứng giao dịch đã rollback. Ngay cả khi gateway trả `504 Gateway Timeout`, điều đó thường nói rằng gateway không nhận được phản hồi kịp từ upstream; **không chứng minh upstream đã ngừng xử lý hoặc chưa ghi dữ liệu**.

### Các thời điểm lỗi dẫn đến quan sát giống nhau

| Điểm lỗi | Điều có thể đã xảy ra | Điều client có thể biết |
|---|---|---|
| Trước khi gửi được request | Lệnh chưa rời khỏi ứng dụng do lỗi cục bộ | Có thể biết chắc **chưa gửi** nếu thư viện và ứng dụng xác nhận chưa có byte nào được truyền. |
| Trong lúc truyền request | Chỉ một phần request hoặc toàn bộ request đến các tầng trung gian | Chưa đủ biết service có chấp nhận xử lý không. |
| Request đã tới gateway | Gateway có thể chưa chuyển tiếp, đang retry nội bộ hoặc đã chuyển tiếp | Client thường không biết trạng thái tại service cuối. |
| Service đã nhận, trước khi commit | Kiểm tra đầu vào, chờ tài nguyên, xử lý hoặc rollback có thể diễn ra | Timeout không chứng minh commit hay rollback. |
| **Sau commit, trước khi response đến client** | **Tác động nghiệp vụ đã xảy ra** | Client vẫn có thể chỉ thấy timeout/lỗi kết nối. |
| Client nhận response nhưng chưa lưu kết quả | Hệ thống đã trả thành công; ứng dụng crash trước khi lưu ID | Sau khi chạy lại, ứng dụng có thể không biết kết quả trước đó. |

Vì vậy, “không nhận response” mô tả **trạng thái tri thức của client**, không mô tả trực tiếp trạng thái của hệ thống nguồn. Có thể diễn đạt một kết quả là **chưa xác định** (*unknown/indeterminate*) cho đến khi thu được bằng chứng đủ mạnh.

### Phân biệt ba loại kết quả

1. **Thành công đã xác nhận:** Client nhận phản hồi thành công đáng tin cậy hoặc tra cứu một bản ghi kết quả chính thức liên kết với request đã gửi.
2. **Thất bại đã xác nhận:** Client nhận lỗi nghiệp vụ mang ý nghĩa cuối cùng, chẳng hạn từ chối giao dịch trước khi phát sinh tác động; hợp đồng phải nói rõ trạng thái từ chối đó.
3. **Chưa xác định:** Client timeout, mất kết nối, nhận lỗi từ trung gian hoặc chưa tìm thấy kết quả trong một hệ thống đọc có thể chậm đồng bộ.

Đặc biệt, status `500`, `502`, `503`, `504` không tự động có nghĩa là không có tác động nghiệp vụ nào xảy ra. Một lỗi có thể phát sinh **sau khi** dữ liệu đã được ghi, ví dụ khi tạo response hoặc khi gọi một hệ thống phụ sau commit.

## 3. Timeout và hủy request không phải lệnh rollback

### 3.1. Timeout thuộc về bên nào?

Trong chuỗi tích hợp, các tầng có thể dùng thời gian chờ khác nhau:

- **Client timeout:** Ứng dụng không chờ lâu hơn ngưỡng đã cấu hình.
- **Gateway/upstream timeout:** Gateway ngừng chờ dịch vụ phía sau và có thể trả `504`.
- **Server-side deadline:** Dịch vụ đặt giới hạn thời gian xử lý, có thể truyền thời hạn cho các tác vụ phụ thuộc.
- **Database timeout:** Một truy vấn hoặc giao dịch vượt giới hạn, có thể đã hoặc chưa được commit tùy điểm lỗi và cơ chế xác nhận.

Các timeout **không đồng nghĩa với nhau**. Client timeout 3 giây không bảo đảm service dừng ở giây thứ ba. Server có thể tiếp tục xử lý, gửi lệnh đến hệ thống khác hoặc commit sau khi client đã bỏ chờ. Đóng kết nối, nhấn nút hủy trên giao diện hay hủy một tác vụ chờ HTTP cũng không tự động là lệnh hủy nghiệp vụ đã được xác nhận.

### 3.2. Mất ACK dẫn tới vấn đề không thể đoán kết quả bằng cách chờ thêm

Giả sử client gửi `POST /v1/payments`, server commit thành công nhưng gói tin response bị mất. Việc client không nhận ACK ở tầng ứng dụng khiến nó không phân biệt được tình huống đó với tình huống request chưa từng được xử lý. Chỉ dựa trên **khoảng thời gian đã chờ** không thể suy ra một kết quả chắc chắn. Muốn biết trạng thái, client cần một cơ chế khác: kiểm tra kết quả chính thức, đối chiếu định danh yêu cầu hoặc hỏi hệ thống chịu trách nhiệm.

## 4. Retry có thể khắc phục lỗi mạng và cũng có thể tạo lỗi nghiệp vụ

Retry là gửi lại yêu cầu sau khi lần trước không cho kết quả như kỳ vọng. Với thao tác đọc hoặc cập nhật có ngữ nghĩa idempotent đúng, retry thường dễ quản lý hơn. Với thao tác tạo tác động mới, retry mù quáng có thể tạo thêm tiền thu, đơn hàng, email hoặc lượt giữ hàng.

### 4.1. Phương thức HTTP và ý nghĩa retry

| Phương thức | Ngữ nghĩa HTTP | Hệ quả khi không có response |
|---|---|---|
| `GET`, `HEAD` | **Safe**, **idempotent** | Có thể retry có giới hạn nếu API tuân thủ ngữ nghĩa đọc và lỗi là tạm thời. |
| `PUT` | Idempotent theo ngữ nghĩa thay thế/tạo tài nguyên tại URI đích | Cùng request lặp lại có cùng tác động dự định; vẫn phải xử lý điều kiện phiên bản, quyền truy cập và sự thay đổi đồng thời. |
| `DELETE` | Idempotent theo ngữ nghĩa HTTP | Tác động xóa lặp không tạo “xóa thêm”, nhưng mã phản hồi có thể khác (`204` rồi `404`). |
| `POST` | Không được HTTP bảo đảm idempotent mặc định | Lặp lại có thể tạo tài nguyên hoặc hiệu ứng nghiệp vụ thứ hai. Cần cơ chế chống trùng hoặc xác minh kết quả. |
| `PATCH` | Không được HTTP bảo đảm idempotent mặc định | Phụ thuộc kiểu patch và quy tắc; ví dụ “tăng số lượng thêm 1” có thể bị áp dụng hai lần. |

Idempotent **không** có nghĩa response nào cũng giống nhau, không có nghĩa mọi lỗi đều nên retry, và không cho phép bỏ qua giới hạn tần suất hay điều kiện đồng thời. Theo HTTP, client không nên tự động retry một phương thức không idempotent khi chưa có cách biết ngữ nghĩa đó an toàn hoặc bảo đảm lệnh gốc chưa được áp dụng.

### 4.2. Trường hợp nguy hiểm: POST tạo thanh toán

```http
POST /v1/payments HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "orderId": "o_204",
  "amount": 350000,
  "currency": "VND"
}
```

Nếu request đầu tạo thanh toán `pay_501` nhưng response bị mất, lần POST giống hệt không có quy tắc chống trùng có thể tạo `pay_502`. **Giống payload không có nghĩa server tự biết đó là cùng một ý định nghiệp vụ.** Việc cấm client bấm lại nút chỉ giảm khả năng trùng từ UI; lỗi mạng, worker retry hoặc nhiều instance vẫn có thể gửi lệnh lặp.

### 4.3. Cách retry có kiểm soát

Với lỗi tạm thời, chiến lược thường gồm **deadline tổng**, số lần thử tối đa, **exponential backoff**, thêm **jitter** để tránh các client cùng retry đồng loạt, và tôn trọng `Retry-After` khi được cung cấp. Tránh retry tự động lỗi nhập liệu (`400`), thiếu quyền (`401`/`403`) hoặc từ chối nghiệp vụ đã xác nhận.

Nhưng trước câu hỏi “retry mấy lần?”, cần trả lời **“retry có thể gây thêm tác động hay không?”**. Nếu thao tác có khả năng không idempotent, phải thiết kế nhận dạng ý định nghiệp vụ hoặc tra cứu/đối soát kết quả trước khi thử lại.

## 5. Idempotency key: liên kết nhiều lần gửi với một ý định nghiệp vụ

Một kỹ thuật phổ biến là client tạo **idempotency key** cho mỗi **ý định thực hiện một thao tác nghiệp vụ**. Khi request timeout, client gửi lại với **cùng key** và cùng dữ liệu có ý nghĩa, để server nhận ra các lần gửi thuộc một ý định duy nhất.

```http
POST /v1/payments HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Idempotency-Key: pay-order-o_204-attempt-1
Content-Type: application/json

{
  "orderId": "o_204",
  "amount": 350000,
  "currency": "VND"
}
```

`Idempotency-Key` trong ví dụ là **hợp đồng API được server chủ động hỗ trợ**; không được suy ra rằng mọi endpoint POST đều hiểu header hoặc triển khai cùng một chính sách. Giá trị key chỉ mang tính minh họa; trong thực tế nên dùng định danh khó va chạm (ví dụ UUID), có phạm vi và thời gian sống được công bố, tránh dùng thông tin cá nhân hoặc bí mật trong key.

### 5.1. Cách server xử lý an toàn

Một hợp đồng có thể quy định:

1. Client cấp key mới cho một ý định thanh toán mới; khi retry **chính ý định đó**, giữ nguyên key.
2. Server tra cứu key trong phạm vi phù hợp, thường bao gồm tenant/account, phương thức và endpoint hoặc loại tác vụ.
3. Nếu key chưa tồn tại, server tạo bản ghi theo dõi xử lý và thực hiện nghiệp vụ, bảo đảm cơ chế ngăn hai request đồng thời cùng tạo hai kết quả.
4. Nếu key đã hoàn tất với cùng request có ý nghĩa, trả lại kết quả đã lưu hoặc trả tài nguyên kết quả tương đương **theo chính sách đã công bố**.
5. Nếu cùng key nhưng payload có ý nghĩa khác, từ chối, chẳng hạn `409 Conflict` hoặc lỗi khác được hợp đồng định nghĩa.
6. Nếu request đầu đang xử lý, trả trạng thái **đang xử lý** hoặc một lỗi xung đột có thể kiểm tra lại; không tự xử lý lệnh thứ hai.

Ví dụ lần đầu server tạo `pay_501`, lưu key và sau commit trả:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/payments/pay_501

{
  "id": "pay_501",
  "orderId": "o_204",
  "status": "CAPTURED"
}
```

Response này không đến client. Khi client retry cùng key và cùng payload, server **theo hợp đồng minh họa** trả lại kết quả đã ghi cho `pay_501`, không tạo `pay_502`:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/payments/pay_501

{
  "id": "pay_501",
  "orderId": "o_204",
  "status": "CAPTURED"
}
```

Ở đây việc phát lại `201` là **lựa chọn thiết kế** cho endpoint mẫu. Một API khác có thể trả `200`, `202` hoặc cho tra cứu trạng thái, miễn hành vi được định nghĩa rõ và không tạo hiệu ứng thanh toán mới.

### 5.2. Những giới hạn phải ghi trong hợp đồng

| Điều khoản | Câu hỏi cần làm rõ |
|---|---|
| **Phạm vi key** | Key được ràng buộc theo tenant, tài khoản, endpoint, phương thức hoặc loại tác vụ nào? |
| **Tính duy nhất** | Ai sinh key, loại trừ va chạm và chống dùng lại key cho ý định khác ra sao? |
| **So khớp request** | Những trường nào tạo dấu vân tay request; đổi `amount` dưới cùng key bị từ chối như thế nào? |
| **Xử lý đồng thời** | Hai request cùng key đến cùng lúc có bị chặn và quy về một kết quả không? |
| **Lưu key và kết quả** | Metadata key và quyết định nghiệp vụ có được lưu bền vững, nhất quán với tác động đã ghi không? |
| **Thời hạn lưu** | Sau bao lâu key có thể hết hiệu lực; client có được retry sau hạn đó không? |
| **Xử lý trạng thái đang chạy** | Client nhận `202`, `409`, `Retry-After` hay URI tra cứu? |
| **Kết quả lỗi** | Lỗi nào được ghi lại để phát lại, lỗi nào cho phép khởi động lại? |

**Rủi ro triển khai:** Chỉ “kiểm tra key rồi insert” không đủ an toàn khi hai request chạy đồng thời. Cần cơ chế độc quyền/unique constraint hoặc giao dịch để giữ mối liên hệ giữa key và tác động. Nếu hiệu ứng diễn ra tại **hệ thống thanh toán bên ngoài**, hệ thống tích hợp cũng cần chuyển định danh chống trùng và đối soát phù hợp ở bên ngoài; không thể giả định một bản ghi cục bộ tự ngăn đối tác thực hiện hai lần.

Idempotency giúp đạt **một tác động nghiệp vụ theo một ý định** trong phạm vi và thời gian đã cam kết; nó không làm Internet có cơ chế “exactly once delivery” phổ quát và không thay thế xử lý lỗi một phần.

## 6. Tra cứu trạng thái bằng định danh ổn định

Không phải lúc nào client cũng đã nhận được ID tài nguyên mới. Nếu response đầu bị mất trước khi client biết `paymentId`, client cần **một định danh do mình tạo trước khi gửi** hoặc một tài nguyên kết quả có thể tìm bằng mã đơn/idempotency key theo quyền truy cập.

### 6.1. Thiết kế thao tác bất đồng bộ có tài nguyên theo dõi

Một hợp đồng mẫu:

```http
POST /v1/payment-requests HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Idempotency-Key: 9ee8f155-59f6-4e31-a167-29ea819b8ca0
Content-Type: application/json

{
  "clientRequestId": "checkout-o_204-v1",
  "orderId": "o_204",
  "amount": 350000,
  "currency": "VND"
}
```

Nếu được tiếp nhận và xử lý bất đồng bộ, server có thể phản hồi:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/payment-requests/pr_604
Retry-After: 2

{
  "requestId": "pr_604",
  "status": "PENDING"
}
```

`202 Accepted` **không** chứng minh thanh toán đã thành công: nó chỉ xác nhận yêu cầu đã được nhận để xử lý. Nếu response `202` cũng bị mất, client có thể tìm trạng thái bằng `clientRequestId` đã gửi từ đầu, **nếu API cung cấp endpoint tra cứu có thẩm quyền**:

```http
GET /v1/payment-requests?clientRequestId=checkout-o_204-v1 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Accept: application/json
```

Một API cũng có thể dùng đường dẫn do client chỉ định trước, ví dụ `PUT /v1/payment-requests/{clientRequestId}` nếu ngữ nghĩa và kiểm soát quyền phù hợp; hoặc cho phép tra cứu thông qua key/operation ID. Cách nào cũng cần nêu rõ tính duy nhất, vòng đời, khả năng truy cập và tính nhất quán của dữ liệu tra cứu.

### 6.2. Mô hình trạng thái ba chiều

Trạng thái của request và **kết quả nghiệp vụ** không nhất thiết giống nhau. Một mô hình tối giản có thể gồm:

| Trạng thái thao tác | Ý nghĩa | Hành vi của client |
|---|---|---|
| `PENDING` | Đã tiếp nhận và đang chờ thực hiện | Hiển thị đang xử lý; poll có kiểm soát hoặc chờ sự kiện. |
| `PROCESSING` | Đang thực thi; chưa có kết quả cuối | Không tạo yêu cầu mới chỉ vì chờ lâu; theo dõi deadline. |
| `SUCCEEDED` | Có kết quả thành công được nguồn có thẩm quyền xác nhận | Lấy ID/tài nguyên kết quả, cập nhật UI. |
| `FAILED` | Bị từ chối hoặc thất bại theo định nghĩa cuối cùng của nghiệp vụ | Hiển thị nguyên nhân và lựa chọn phục hồi được phép. |
| `UNKNOWN`/`RECONCILING` | Hệ thống chưa chứng minh được kết quả cuối từ các bên liên quan | Tiếp tục đối soát hoặc chuyển xử lý nghiệp vụ; không đoán thất bại. |

`UNKNOWN` trong bảng là trạng thái **ứng dụng tự định nghĩa nếu cần**; HTTP không cung cấp enum nghiệp vụ chuẩn như vậy. Có thể có hệ thống không công bố `UNKNOWN` cho client mà giữ nội bộ cho đội vận hành. Với giao dịch tiền, tách “server xử lý yêu cầu xong” khỏi “đối tác thanh toán đã quyết toán” là điều quan trọng.

### 6.3. Vì sao `404` ngay sau timeout cũng chưa phải bằng chứng thất bại?

Giả sử status API đọc từ replica cập nhật trễ, hoặc request vẫn đang nằm trong hàng đợi chưa được ghi vào read model. `GET` trả `404 Not Found` có thể chỉ nghĩa là **chưa tìm thấy tại điểm truy vấn đó**, không chứng minh yêu cầu chưa từng đến hệ thống khác. Muốn kết luận không có tác động, hợp đồng phải cung cấp bảo đảm mạnh hơn: nguồn tra cứu có thẩm quyền, thời điểm kết thúc xử lý, cửa sổ idempotency, quy tắc đối soát và ngữ nghĩa cuối cùng của trạng thái.

## 7. Một thuật toán phục hồi sau timeout

```mermaid
flowchart TD
    A[Client gửi lệnh có requestId/key ổn định] --> B{Có response?}
    B -- Có --> C{Response xác nhận kết quả cuối?}
    C -- Có --> D[Hiển thị và lưu kết quả]
    C -- Chưa --> E[Tra cứu tài nguyên trạng thái]
    B -- Không / timeout --> F[Đánh dấu kết quả chưa xác định]
    F --> E
    E --> G{Trạng thái từ nguồn đáng tin?}
    G -- SUCCEEDED hoặc FAILED --> D
    G -- PENDING --> H[Chờ có giới hạn hoặc nhận callback]
    H --> E
    G -- Chưa tìm thấy / chưa chắc chắn --> I{Hợp đồng cho retry an toàn?}
    I -- Có --> J[Retry cùng key và payload]
    J --> B
    I -- Không --> K[Đối soát hoặc chuyển xử lý thủ công]
```

Sơ đồ trình bày logic quyết định, **không phải lời khuyên poll vô hạn**. Cần giới hạn số lần và thời gian, sử dụng backoff, rate limit và có điểm dừng. Khi quá ngưỡng, UI có thể thông báo “Đang kiểm tra kết quả; đừng thực hiện lại thanh toán” và cung cấp mã tham chiếu hỗ trợ, thay vì tự báo “Thanh toán thất bại”.

### Pseudocode cho client

```text
key = stableIdempotencyKeyForThisBusinessIntent()
persistLocally(intent, key, requestPayload)

try:
    response = POST /v1/payment-requests
               header Idempotency-Key: key
               body requestPayload
    if response confirms final result:
        persistAndDisplay(response.result)
    else:
        monitorStatus(intent.clientRequestId)
catch timeout or connection_lost:
    markLocalResultAsUnknown(intent)
    result = queryAuthoritativeStatus(intent.clientRequestId)
    if result is terminal:
        persistAndDisplay(result)
    else if API contract explicitly permits safe retry with key:
        retrySameRequestWithinLimits(key, requestPayload)
    else:
        beginReconciliation(intent)
```

Trong triển khai thật, client cần lưu key và ý định trước khi gửi để khôi phục sau khi ứng dụng crash. Một phiên làm việc mới không được tự sinh key mới chỉ vì lần trước không có response. Với nhiều thiết bị hoặc instance, key và trạng thái ý định cần được quản lý tại nơi phù hợp để tránh phát sinh những giao dịch trùng từ các phiên khác nhau.

## 8. Ranh giới lỗi giữa các hệ thống phụ thuộc

Một API có thể đóng vai trò điều phối: OMS nhận lệnh tạo đơn, gọi Inventory giữ hàng, gọi Payments thu tiền. Nếu OMS timeout khi gọi Payments, **OMS cũng đang ở trạng thái không chắc chắn** về kết quả của Payments. Nếu OMS đoán “thanh toán thất bại” rồi giải phóng hàng hoặc cho người mua trả tiền lại, có thể tạo sai lệch giữa các miền.

```mermaid
sequenceDiagram
    participant C as Client
    participant O as OMS
    participant P as Payments
    participant L as Payment Ledger
    C->>O: POST /orders + orderRequestId
    O->>P: Capture payment + paymentIntentId
    P->>L: COMMIT giao dịch
    L-->>P: Thành công
    P--xO: Response bị mất
    Note over O: Kết quả payment chưa xác định
    O-->>C: Trạng thái đơn PENDING_PAYMENT_CONFIRMATION
    O->>P: Tra cứu paymentIntentId
    P-->>O: CAPTURED, transactionId
    Note over O: OMS cập nhật đơn theo kết quả đã xác minh
```

Điểm then chốt là **mỗi ranh giới tích hợp cần định danh và khả năng xác minh kết quả**. OMS không thể dùng timeout làm bằng chứng rollback cho Payments. Nếu luồng có nhiều bước, cần chính sách retry, hành động bù (*compensation*) và đối soát tương ứng. Hoàn tiền không phải hành động “xóa thanh toán đã xảy ra”; nó thường là một giao dịch mới có dấu vết kiểm toán.

### Event và callback cũng có thể mất hoặc trùng

Đổi từ polling sang webhook/message broker không tự giải quyết hoàn toàn vấn đề: event có thể đến trễ, lặp, sai thứ tự hoặc consumer xử lý xong nhưng mất ACK. Consumer nên có cơ chế nhận diện `eventId`, phiên bản thực thể và xử lý idempotent, đồng thời có khả năng truy vấn lại nguồn có thẩm quyền để đối soát. Không giả định “event đến đúng một lần” chỉ từ việc dùng queue.

## 9. Thiết kế mã HTTP và hợp đồng lỗi cho tình huống chưa xác định

Một response HTTP chỉ có thể phản ánh hiểu biết của thành phần trả lời tại thời điểm đó. Hãy phân biệt rõ các trường hợp:

| Tín hiệu | Có thể kết luận gì? | Không nên kết luận gì? |
|---|---|---|
| Không nhận response | Client không quan sát được kết quả HTTP | Không tự kết luận lệnh chưa được thực hiện. |
| `201 Created` có ID tài nguyên | Server công bố một tài nguyên đã được tạo theo hợp đồng | Không tự suy ra mọi hệ thống liên quan đã xử lý xong nếu còn bước bất đồng bộ. |
| `202 Accepted` | Request được tiếp nhận để xử lý; kết quả có thể chưa sẵn sàng | Không coi là giao dịch nghiệp vụ thành công cuối cùng. |
| `400`/`422` với lỗi xác thực đầu vào được định nghĩa | Request bị từ chối theo quy tắc validation của endpoint | Không suy đoán toàn bộ mọi tác động ngoài miền nếu hệ thống thiết kế sai. |
| `409 Conflict` | Có xung đột trạng thái hoặc key theo hợp đồng | Không mặc định retry ngay cùng payload mà không kiểm tra nguyên nhân. |
| `429 Too Many Requests` | Lưu lượng bị giới hạn | Không chắc một lần gửi trước đó đã không được xử lý. |
| `500`/`502`/`503`/`504` | Có lỗi máy chủ hoặc một tầng trung gian | Không kết luận chắc chắn giao dịch đã rollback. |
| `200` từ endpoint tra cứu có thẩm quyền | Có bản ghi trạng thái để đánh giá theo schema | Không tự gộp `PENDING` với thất bại. |

Nếu API trả JSON lỗi, nên dùng schema nhất quán; có thể áp dụng **Problem Details** (`application/problem+json`) theo RFC 9457. Tuy nhiên, một JSON lỗi có cấu trúc đẹp không giúp được khi **không có response nào tới client**. Cơ chế phục hồi phải nằm trong hợp đồng giao dịch, không chỉ trong schema của phản hồi lỗi.

### Ví dụ contract cho thao tác quan trọng

| Điều khoản | Quy ước minh họa |
|---|---|
| Đầu vào | `POST /v1/payment-requests`, `clientRequestId`, `orderId`, `amount`, `currency`. |
| Chống trùng | Bắt buộc `Idempotency-Key`; ràng buộc theo tenant và endpoint. |
| Cùng key, cùng payload | Không tạo lệnh mới; trả lại kết quả hoặc địa chỉ theo dõi đã lưu. |
| Cùng key, payload khác | Từ chối với lỗi xung đột được định nghĩa rõ. |
| Đang xử lý | `202 Accepted` + URI theo dõi hoặc trạng thái tương đương. |
| Kết quả cuối | `SUCCEEDED`/`FAILED` gắn với một `transactionId` hoặc mã lý do. |
| Timeout phía khách | Kết quả là `UNKNOWN`; tra cứu bằng `clientRequestId`, retry cùng key chỉ theo chính sách. |
| Thời gian giữ key | Có thời hạn cụ thể được ghi trong hợp đồng; sau thời hạn phải đối soát trước khi tái tạo lệnh. |
| Độ mới tra cứu | Nêu nhất quán dữ liệu, độ trễ và điều kiện để khẳng định “không tìm thấy”. |
| Bảo mật | Chỉ chủ thể/tenant có quyền mới tra cứu được lệnh và kết quả. |
| Quan sát | Log correlation/request ID, thời gian nhận, quyết định ghi, kết quả đối soát. |

Con số TTL, thời gian chờ và lịch đối soát cần được chọn theo rủi ro nghiệp vụ; bảng trên chỉ minh họa những điều khoản cần thống nhất, không phải tiêu chuẩn chung cho mọi API.

## 10. Tính nhất quán, khả năng quan sát và bảo mật

### 10.1. Dữ liệu quan sát phải đủ truy dấu qua các tầng

Khi client báo “timeout lúc 14:05”, đội vận hành cần lần được một yêu cầu qua gateway, service, database và đối tác thanh toán. Có thể dùng các định danh như `requestId`, `correlationId`, `traceparent` (theo W3C Trace Context) và `businessOperationId` theo quy định nội bộ. Những định danh này có vai trò khác nhau: trace ID phục vụ chẩn đoán; **business operation ID hoặc idempotency key** giúp gắn nhiều lần gửi vào cùng một ý định.

Nên ghi nhận có cấu trúc **thời điểm tiếp nhận, quyết định validation, bản ghi key, bắt đầu và kết thúc bước nghiệp vụ, transaction/operation ID, kết quả commit, thời điểm gửi response**. Khi lỗi, các tín hiệu phải cho biết hệ thống đang chờ, đã hoàn tất hay cần đối soát. Không ghi token, thông tin thẻ hoặc toàn bộ payload nhạy cảm vào log chỉ để thuận tiện debug.

### 10.2. Tính nhất quán của endpoint tra cứu

Nếu endpoint status đọc từ cache hoặc replica, trạng thái có thể chậm hơn nguồn ghi. Cần quy định lúc nào được coi kết quả cuối cùng, quy tắc chờ read model, và khi nào phải hỏi ledger/source of record trực tiếp. `SUCCEEDED` chỉ nên được công bố khi hệ thống chịu trách nhiệm đã có bằng chứng phù hợp; `FAILED` cần được phân biệt với lỗi tải dữ liệu trạng thái.

### 10.3. An toàn khi công bố định danh giao dịch

`clientRequestId` hoặc `paymentId` không phải bằng chứng sở hữu. Mọi endpoint tra cứu phải xác thực và **phân quyền theo đối tượng/tenant**, tránh cho phép người khác đoán mã rồi xem giao dịch. Không đưa secret hoặc thông tin nhạy cảm vào query string, URL log hoặc idempotency key. Hạn chế tốc độ tra cứu để tránh dò mã, và bảo vệ dữ liệu lưu cache theo độ nhạy.

## 11. Những lỗi triển khai điển hình

| Anti-pattern | Vì sao nguy hiểm | Cách cải thiện |
|---|---|---|
| Khi timeout thì hiển thị “Giao dịch thất bại” | Server có thể đã commit | Hiển thị chưa xác định, tra cứu và đối soát. |
| Mỗi lần retry tạo idempotency key mới | Server coi mỗi lần là ý định mới | Giữ key ổn định cho cùng ý định, kể cả sau crash. |
| Dùng cùng key cho hai khoản tiền khác nhau | Có thể trả nhầm kết quả hoặc từ chối khó hiểu | So sánh payload có ý nghĩa, từ chối xung đột. |
| Chỉ kiểm tra key bằng `SELECT`, rồi ghi mà không khóa | Hai request đồng thời đều thấy key chưa tồn tại | Unique constraint/giao dịch hoặc điều phối chống trùng thực sự. |
| Xử lý lệnh ở đối tác rồi mới lưu key tại hệ thống mình | Crash giữa hai bước làm mất dấu vết đã gọi đối tác | Thiết kế trạng thái bền vững, dùng định danh xuyên hệ thống và đối soát. |
| Retry 5xx liên tục không giới hạn | Khuếch đại quá tải và có thể lặp tác động | Deadline, backoff/jitter, rate limit, circuit breaker khi phù hợp. |
| Trả `404` từ replica rồi kết luận lệnh chưa chạy | Bản sao có thể chưa đồng bộ | Dùng nguồn có thẩm quyền và quy tắc xác minh kết quả cuối. |
| Client hủy kết nối và cho rằng server rollback | Xử lý có thể tiếp tục sau khi socket đóng | Muốn hủy nghiệp vụ phải có command hủy riêng và xác nhận kết quả. |
| Chỉ chống bấm đúp trong giao diện | Nhiều thiết bị, worker, gateway vẫn có thể retry | Chống trùng ở tầng có thẩm quyền xử lý nghiệp vụ. |

## 12. Kiểm thử những tình huống khó thấy trên môi trường thuận lợi

Một bài kiểm thử API tích hợp không thể chỉ xác nhận luồng `200`/`201` khi mạng ổn định. Cần kiểm tra **lỗi xảy ra tại nhiều điểm quanh thời điểm ghi kết quả**. Với dữ liệu giả và môi trường test an toàn, có thể dùng fault injection hoặc mô phỏng lỗi kết nối.

| Kịch bản kiểm thử | Kỳ vọng cần xác minh |
|---|---|
| Ngắt kết nối **trước khi request tới server** | Client báo chưa xác định nếu không biết chắc chưa gửi; không tự khẳng định nghiệp vụ thất bại. |
| Ngắt mạng **sau commit nhưng trước response** | Client phục hồi bằng key/tra cứu; chỉ một tác động nghiệp vụ được ghi. |
| Hai POST đồng thời cùng key | Không tạo hai thanh toán hoặc hai đơn theo cùng một ý định. |
| Hai POST cùng key, payload khác | Bị từ chối có giải thích theo hợp đồng; không trộn kết quả. |
| Client crash trước khi lưu response | Khôi phục key/request ID bền vững, nhận lại kết quả gốc. |
| Response `202` bị mất | Tra cứu theo định danh có sẵn, theo dõi `PENDING` đến trạng thái cuối. |
| Status replica trễ hoặc tạm thời `404` | Client không tự tạo lệnh thứ hai khi chưa đủ bằng chứng. |
| Idempotency key hết hạn | Client tuân thủ giới hạn, chuyển đối soát thay vì retry như lệnh mới. |
| Gateway trả `504`, upstream hoàn tất sau đó | Client phục hồi được kết quả; không tạo tác động mới. |
| Webhook bị gửi hai lần hoặc sai thứ tự | Consumer xử lý trùng và phiên bản đúng; kết quả cuối nhất quán. |

Với giao dịch có giá trị tài chính, có thể kiểm tra bất biến: **một ý định thu tiền được xác nhận không dẫn đến hai khoản thu hợp lệ** trong phạm vi bảo đảm của hệ thống. Đừng chỉ kiểm tra “HTTP response bằng nhau”; phải kiểm tra ledger, đơn hàng, các hệ thống phụ thuộc và dấu vết đối soát. Đồng thời đo độ trễ xác minh trạng thái, tỷ lệ yêu cầu `UNKNOWN`, số lần retry và số trường hợp cần xử lý thủ công.

## 13. Bài tập tình huống: thanh toán khi client mất mạng

Ứng dụng bán vé gọi:

```http
POST /v1/ticket-payments HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "bookingId": "b_901",
  "amount": 420000,
  "currency": "VND"
}
```

Sau 4 giây, client timeout và không nhận response. Người dùng muốn nhấn lại nút thanh toán. Log của gateway chỉ cho biết request đã được chuyển sang dịch vụ thanh toán, chưa có response từ upstream. Dịch vụ thanh toán có thể đã thu tiền thành công.

**Hãy giải quyết:**

1. Có thể kết luận thanh toán thất bại chỉ từ timeout không? Tại sao?
2. Nếu không có idempotency key trong hợp đồng hiện tại, có nên gửi ngay POST giống hệt không?
3. Thiết kế thay đổi nào cho request và status API để client khôi phục an toàn, kể cả khi response đầu mất?
4. Nếu `GET /v1/ticket-payments?bookingId=b_901` trả rỗng vì đọc từ replica chậm đồng bộ, nên xử lý thế nào?
5. Nếu đối tác thanh toán đã thu tiền nhưng dịch vụ vé ghi trạng thái lỗi, cần cơ chế gì để sửa sai lệch?

**Gợi ý trả lời:**

- **(1)** Không. Client chỉ quan sát được timeout và gateway đã chuyển tiếp; kết quả ở dịch vụ thanh toán là **chưa xác định**.
- **(2)** Không nên retry một cách mù quáng vì POST có thể tạo thêm khoản thu. Cần tra cứu hoặc liên hệ nguồn có thẩm quyền theo quy trình hiện tại; chỉ retry khi hợp đồng cho phép và có cơ chế chống trùng hoặc đã chứng minh request đầu chưa được áp dụng.
- **(3)** Client sinh `clientRequestId`/idempotency key ổn định trước lần gửi đầu, giữ nguyên khi retry; server lưu trạng thái theo key, chống xử lý đồng thời, trả URI tra cứu và kết quả cuối cùng. Thông báo UI phản ánh `PENDING`, `UNKNOWN`, `SUCCEEDED`, `FAILED` theo hợp đồng.
- **(4)** Không kết luận chưa thu tiền từ danh sách rỗng nếu bản sao có thể trễ. Tiếp tục kiểm tra nguồn chính, chờ theo ngưỡng, hoặc chuyển sang đối soát.
- **(5)** Cần lưu định danh thanh toán xuyên hệ thống, truy vấn ledger/đối tác, xử lý event trùng và có quy trình đối soát, sửa trạng thái hoặc hoàn tiền có kiểm toán theo chính sách nghiệp vụ.

**Bài tập mở rộng:** Thiết kế bảng trạng thái (`clientRequestId`, `idempotencyKey`, `status`, `paymentId`, `lastCheckedAt`, `retryCount`) và viết ba kiểm thử chứng minh rằng hai request cùng key đến đồng thời hoặc request bị mất response sau commit không dẫn đến thu tiền trùng. Giải thích vì sao việc chỉ so sánh body response không đủ để chứng minh bất biến này.

## 14. Ghi nhớ

**Không nhận response là thiếu bằng chứng về kết quả, không phải bằng chứng thao tác đã thất bại.** Request có thể đã được thực hiện, thậm chí đã commit, trước khi response bị mất. Timeout ở client hoặc gateway không tự động rollback tác động nghiệp vụ.

Để tích hợp đáng tin cậy, hãy phân biệt **thành công đã xác nhận, thất bại đã xác nhận và kết quả chưa xác định**; chỉ retry khi ngữ nghĩa thao tác và hợp đồng cho phép. Với lệnh ghi có rủi ro, dùng định danh ý định ổn định, idempotency trong phạm vi được công bố, tài nguyên tra cứu trạng thái, timeout/backoff có giới hạn và cơ chế đối soát giữa các hệ thống. Các quyết định này là phần thiết yếu của hợp đồng API, ngang hàng với phương thức HTTP, JSON schema, lỗi và phiên bản.

**Tài liệu tham khảo:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (safe/idempotent, phương thức và status); [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) (cache, dữ liệu có thể không mới); [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) (biểu diễn lỗi); [W3C Trace Context](https://www.w3.org/TR/trace-context/) (theo dõi request xuyên dịch vụ).
