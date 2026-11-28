# Phân biệt 429, 503 và phản hồi có hướng dẫn thử lại

## 1. Một request bị từ chối: nên gửi lại hay thay đổi cách gọi?

Giả sử ứng dụng đồng bộ đơn hàng gọi API kho. Trong một phút, ứng dụng gửi hàng nghìn request để cập nhật trạng thái. API bắt đầu trả lỗi và một số request chưa nhận được kết quả. Nếu client gửi lại tất cả ngay lập tức, tình trạng có thể nghiêm trọng hơn: API tiếp tục quá tải, các client tranh nhau dùng phần năng lực còn lại, và những thao tác ghi có nguy cơ bị lặp.

Hai phản hồi thường gặp trong tình huống này là:

- **`429 Too Many Requests`:** bên cung cấp đang áp dụng **giới hạn số lần gọi** cho một phạm vi, chẳng hạn một tài khoản, ứng dụng đối tác hoặc tuyến API.
- **`503 Service Unavailable`:** dịch vụ **tạm thời không thể phục vụ** vì quá tải, bảo trì hoặc một điều kiện khả dụng khác.

Cả hai đều có thể đi kèm **`Retry-After`**, một HTTP response header hướng dẫn client nên chờ bao lâu trước khi thử lại. Tuy nhiên, **`Retry-After` không tự đảm bảo request cũ chưa được thực thi, không hứa lần sau chắc chắn thành công và không biến thao tác ghi thành idempotent**.

Việc phân biệt đúng các tín hiệu này là một phần của **hợp đồng giao tiếp giữa các hệ thống**: bên cung cấp phải biểu đạt nguyên nhân và thời điểm nên thử lại; bên tiêu thụ phải tuân thủ giới hạn, lựa chọn retry phù hợp với ngữ nghĩa HTTP, bảo mật và yêu cầu độ tin cậy.

| Câu hỏi | `429 Too Many Requests` | `503 Service Unavailable` |
| --- | --- | --- |
| Tín hiệu chính là gì? | Người gọi hoặc phạm vi giới hạn đã gửi quá nhiều request trong một khoảng/điều kiện được kiểm soát | Dịch vụ không sẵn sàng để xử lý request tại thời điểm đó |
| Nhóm mã HTTP | `4xx` | `5xx` |
| Đối tượng thường bị ảnh hưởng | Có thể chỉ một token, user, tenant, IP, endpoint hoặc nhóm caller | Có thể toàn dịch vụ hoặc một phần tài nguyên/đường phụ thuộc |
| Nguyên nhân ví dụ | Vượt quota tốc độ, burst limit hoặc chính sách kiểm soát lưu lượng | Quá tải máy chủ, bảo trì, phụ thuộc backend không khả dụng |
| `Retry-After` có bắt buộc? | Không; có thể có để hướng dẫn chờ | Không; có thể có để hướng dẫn chờ |
| Có nên thử lại ngay? | Thường không; nên hạ nhịp và tôn trọng hướng dẫn | Thường không; tránh làm tăng tải, cân nhắc backoff và trạng thái dịch vụ |
| Có thể suy ra thao tác trước chưa gây tác dụng phụ? | Không được suy ra chỉ từ status trong mọi kiến trúc | Không; đặc biệt khi lỗi đến từ gateway sau khi đã gửi request tới backend |

**Phân loại theo nguyên nhân hơn là đoán từ số lần thử:** một dịch vụ có thể giới hạn người gọi bằng `429` dù còn nhiều tài nguyên máy chủ; cũng có thể trả `503` cho mọi người vì hạ tầng tạm không phục vụ. Một hệ thống thực tế có thể đồng thời chịu cả hai vấn đề.

## 2. Hiểu `429 Too Many Requests`

`429` biểu thị rằng người dùng hoặc tác nhân gọi đã gửi **quá nhiều yêu cầu trong một khoảng thời gian**, theo chính sách của server. HTTP không quy định một thuật toán tính quota duy nhất; dịch vụ có thể kiểm soát theo số lần gọi, tổng chi phí xử lý, lượng burst, đồng thời hoặc các nhóm giới hạn khác. Chi tiết thuộc hợp đồng API.

Ví dụ một API giới hạn mỗi ứng dụng đối tác ở **100 request trong 60 giây** đối với endpoint danh sách đơn. Khi vượt giới hạn, server có thể trả:

```http
HTTP/1.1 429 Too Many Requests
Date: Fri, 27 Nov 2026 09:30:00 GMT
Content-Type: application/json
Retry-After: 30
X-Request-Id: req-rate-701

{
  "error": {
    "code": "RATE_LIMITED",
    "message": "Giới hạn số lần gọi tạm thời đã đạt",
    "requestId": "req-rate-701"
  }
}
```

Trong ví dụ, `Retry-After: 30` hướng dẫn client **chờ 30 giây** trước khi thử lại, với điều kiện vẫn phù hợp thời hạn nghiệp vụ, chính sách retry và giới hạn tốc độ. Điều này không có nghĩa cứ đúng 30 giây thì sẽ được cấp phép: những request khác của cùng ứng dụng có thể tiếp tục tiêu thụ quota hoặc giới hạn có thể thay đổi.

### 2.1. Giới hạn được tính theo phạm vi nào?

Một số phạm vi thường gặp:

| Phạm vi giới hạn | Ví dụ | Client cần lưu ý |
| --- | --- | --- |
| Theo access token hoặc API key | Mỗi token tối đa 100 request/phút | Không tự thay token để vượt quota; phải tuân thủ chính sách cấp quyền |
| Theo ứng dụng/đối tác | Tất cả worker của Partner A dùng chung hạn mức | Các worker cần phối hợp, tránh mỗi worker tự retry đồng loạt |
| Theo người dùng | Một tài khoản có giới hạn tra cứu | Nhiều thiết bị cùng tài khoản có thể ảnh hưởng nhau |
| Theo IP hoặc kết nối | Gateway giới hạn lượng truy cập từ một nguồn | Nhiều người dùng sau cùng NAT có thể chia sẻ giới hạn |
| Theo route/nhóm nghiệp vụ | `GET /orders` khác `POST /payments` | Không suy ra mọi endpoint đều có hạn mức giống nhau |
| Theo chi phí hoặc độ đồng thời | Truy vấn báo cáo nặng tiêu nhiều quota hơn truy vấn đơn giản | Một request có thể dùng nhiều đơn vị quota; cần đọc chính sách |

Client **không thể tự suy ra chính xác phạm vi từ mã `429`**. Nếu cần xây bộ điều phối chung, hợp đồng nên nói rõ key giới hạn, cửa sổ áp dụng, cách reset và những endpoint bị ảnh hưởng. Nếu không có thông tin này, hãy áp dụng giảm tải thận trọng cho nhóm lời gọi liên quan thay vì cố phỏng đoán để gửi tối đa.

### 2.2. `429` không nhất thiết là lỗi lập trình

Request có thể hoàn toàn hợp lệ về URL, phương thức, body và token, nhưng bị từ chối do tốc độ. Vì vậy, không nên gộp `429` vào nhóm “sai JSON” hay “sai quyền”. Cách khôi phục chủ yếu là **điều tiết nhu cầu và thời điểm gửi**, không phải thay đổi cấu trúc request.

Tuy nhiên, nếu quota theo hợp đồng đã bị vượt một cách bất thường, bên tiêu thụ cũng cần điều tra nguyên nhân: vòng lặp vô hạn, polling quá nhanh, ứng dụng gọi trùng, phân trang sai hoặc job đồng bộ không có giới hạn.

## 3. Hiểu `503 Service Unavailable`

`503` biểu thị origin server hoặc một thành phần đang trả phản hồi **tạm thời không xử lý được request**, thường do quá tải hoặc bảo trì. Dịch vụ có thể công bố `Retry-After` để đề xuất thời điểm có thể thử lại.

Ví dụ dịch vụ đang bảo trì:

```http
HTTP/1.1 503 Service Unavailable
Date: Fri, 27 Nov 2026 09:30:00 GMT
Retry-After: Fri, 27 Nov 2026 09:35:00 GMT
Content-Type: application/json
X-Request-Id: req-maint-220

{
  "error": {
    "code": "SERVICE_MAINTENANCE",
    "message": "Dịch vụ tạm không khả dụng",
    "requestId": "req-maint-220"
  }
}
```

Ở đây `Retry-After` chứa **thời điểm theo dạng HTTP-date**, không phải số giây. Mốc 09:35:00 GMT là thời điểm server gợi ý có thể thử lại, **không phải lời bảo đảm** bảo trì sẽ kết thúc chính xác lúc đó.

### 3.1. `503` không chỉ đến từ tiến trình ứng dụng

Khi có API Gateway, reverse proxy hoặc load balancer, thành phần trung gian có thể tự trả `503` nếu không có backend khỏe mạnh, đang áp dụng chính sách bảo trì hoặc từ chối tải. Phản hồi vẫn là **HTTP hợp lệ** mà client nhận được; không nên gán tất cả `503` thành lỗi truyền tải.

```mermaid
flowchart LR
    C["Consumer"] --> G["API Gateway"]
    G -->|"Có backend phù hợp"| S["API Service"]
    S --> D["Dịch vụ phụ thuộc"]
    G -. "Không có upstream sẵn sàng: 503" .-> C
    S -. "Tạm quá tải hoặc bảo trì: 503" .-> G
    D -. "Không khả dụng" .-> S
```

Ví dụ một gateway nhận request ghi, chuyển xuống service rồi mới hết thời gian chờ, tùy kiến trúc nó có thể trả lỗi ở lớp gateway sau khi backend đã tạo dữ liệu. Vì vậy **status `503` không tự chứng minh “không có tác dụng phụ”**. Một server từ chối request ngay tại cửa vào có thể chưa xử lý nghiệp vụ, nhưng client chỉ được dựa vào bảo đảm đó nếu hợp đồng và kiến trúc thực sự công bố/đáp ứng.

### 3.2. `503` khác các lỗi liên quan

| Mã | Ý nghĩa điển hình | Cách phân biệt khi điều tra |
| --- | --- | --- |
| `500 Internal Server Error` | Server gặp điều kiện bất ngờ khiến không thể thực hiện request | Có thể là lỗi phần mềm hoặc dữ liệu nội bộ, không nhất thiết do quá tải |
| `502 Bad Gateway` | Gateway nhận phản hồi không hợp lệ từ upstream | Phân biệt lỗi upstream với việc gateway không còn khả năng phục vụ |
| `503 Service Unavailable` | Dịch vụ tạm không thể phục vụ, thường quá tải/bảo trì | Xem capacity, readiness, circuit breaker, lịch bảo trì |
| `504 Gateway Timeout` | Gateway không kịp nhận phản hồi từ upstream | Backend có thể vẫn xử lý; đặc biệt cần đối chiếu thao tác ghi |
| `429 Too Many Requests` | Caller/phạm vi giới hạn bị kiểm soát lượng request | Xem định danh caller, route và chính sách quota |

Không nên dùng `503` để biểu đạt một lỗi nghiệp vụ cố định như “mã sản phẩm không tồn tại” hoặc một trường request sai định dạng. Client sẽ hiểu nhầm đây là lỗi tạm thời và thử lại, trong khi sửa request hoặc quyết định nghiệp vụ mới là cách xử lý đúng.

## 4. `Retry-After`: hướng dẫn chờ, không phải lệnh chắc chắn thành công

HTTP định nghĩa `Retry-After` là response header chỉ khoảng thời gian user agent **nên chờ trước khi thực hiện yêu cầu tiếp theo phù hợp**. Với `503`, nó có thể cho biết dịch vụ dự kiến tạm không khả dụng trong bao lâu; với `429`, nó có thể hướng dẫn thời gian chờ sau khi bị giới hạn.

Header có hai dạng giá trị:

| Dạng | Ví dụ | Cách hiểu |
| --- | --- | --- |
| **`delay-seconds`** | `Retry-After: 45` | Chờ khoảng 45 giây trước khi thử lại |
| **`HTTP-date`** | `Retry-After: Fri, 27 Nov 2026 09:35:00 GMT` | Chờ tới thời điểm được ghi theo chuẩn ngày HTTP |

`delay-seconds` là một số nguyên thập phân **không âm** biểu thị giây. Ví dụ `Retry-After: 0` là giá trị cú pháp hợp lệ, nhưng không có nghĩa client nên lập tức gửi vô hạn request. `Retry-After: -5` không phải giá trị `delay-seconds` hợp lệ; client cần xử lý header sai theo chính sách an toàn.

### 4.1. Phân biệt `Retry-After` với timeout

Hai khái niệm thường bị nhầm:

- **Timeout/deadline của client:** client sẵn sàng **chờ tối đa bao lâu** cho một request hoặc toàn bộ quy trình.
- **`Retry-After` của server:** server đề nghị **không gửi lại quá sớm** sau một phản hồi nhất định.

Nếu ứng dụng chỉ có 10 giây để hoàn tất giao dịch nhưng nhận `Retry-After: 120`, client **không nên giữ một luồng xử lý mở chờ 120 giây** rồi vượt SLA của chính nó. Có thể dừng và hiển thị trạng thái tạm thời, đưa công việc vào hàng đợi có quản lý hoặc báo lại hệ thống gọi theo quy tắc nghiệp vụ.

Ngược lại, nếu server đề nghị chờ 30 giây, client không nên cố thử lại sau 1 giây chỉ vì timeout cấu hình là 1 giây. Timeout ngắn không vô hiệu hóa tín hiệu điều tiết tải của server.

### 4.2. Header ngày tuyệt đối và vấn đề đồng hồ

Nếu nhận:

```http
Date: Fri, 27 Nov 2026 09:30:00 GMT
Retry-After: Fri, 27 Nov 2026 09:32:00 GMT
```

thì server đang gợi ý chờ tới 09:32 GMT, tức khoảng hai phút sau thời điểm response được tạo. Nhưng đồng hồ giữa client và server có thể lệch; response cũng có thể bị trễ trên mạng. Client nên dùng cách tính delay có kiểm soát, xem xét `Date` khi cần và giới hạn chờ bởi deadline tổng. Nếu ngày đã qua, có thể xem như thời điểm chờ tối thiểu đã qua, **nhưng vẫn không được retry mù hoặc dồn dập**.

Với một header `Retry-After` không tồn tại hoặc không thể phân tích cú pháp, không nên mặc định chờ bằng 0 rồi tăng tốc. Hãy dùng **backoff cục bộ có giới hạn**, log sự kiện và chỉ retry nếu thao tác an toàn.

### 4.3. Không trộn `Retry-After` với metadata quota khác

Một API có thể trả thêm các header thông tin quota, ví dụ:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 20
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 0
X-RateLimit-Reset: 1795771820
```

Đây là **ví dụ quy ước header `X-RateLimit-*` của một dịch vụ giả định**, không phải yêu cầu mọi API phải dùng đúng các tên và đơn vị đó. Mỗi nhà cung cấp có thể dùng tên trường, phạm vi hoặc định dạng khác, và có các chuẩn header RateLimit theo phiên bản tiêu chuẩn riêng. Nếu không có tài liệu hợp đồng, **không được tự suy diễn `X-RateLimit-Reset` là epoch seconds hay thời gian còn lại**.

Trong hợp đồng ví dụ này, `Retry-After` mới trực tiếp cho biết thời gian chờ gợi ý. Header quota có thể giúp **chủ động điều tiết những request tiếp theo**, nhưng phải dùng theo định nghĩa chính thức của dịch vụ đang gọi.

## 5. Hai trường hợp thực tế và cách quyết định khác nhau

### 5.1. Đối tác A dùng hết quota, đối tác B vẫn hoạt động bình thường

Một hệ thống có ba ứng dụng đối tác. Mỗi ứng dụng được cấp 100 request/phút. A đã dùng hết quota nên nhận `429`, trong khi B và C vẫn nhận `200`. Đây là tình huống **giới hạn theo đối tác**, không phải sự cố chung của hạ tầng.

```mermaid
flowchart TD
    A["Partner A: vượt quota"] --> G["API Gateway / limiter"]
    B["Partner B: còn quota"] --> G
    C["Partner C: còn quota"] --> G
    G -->|"A: 429 + Retry-After"| A
    G -->|"B/C: chuyển tiếp"| S["Orders Service"]
    S -->|"200 cho request hợp lệ"| G
```

Phía A nên giảm tốc **mọi worker dùng chung hạn mức**, không chỉ retry riêng request bị từ chối. Nếu mỗi worker lập một bộ đếm độc lập và cùng đợi 30 giây, chúng có thể đồng loạt bắn request lúc hết chờ, tạo một đợt `429` mới.

### 5.2. Backend đang bảo trì hoặc không còn đủ năng lực phục vụ

Giả sử dịch vụ đơn hàng bảo trì tới thời điểm được dự báo. Nhiều ứng dụng cùng nhận `503`. Thay vì mỗi ứng dụng thử lại liên tục, dịch vụ có thể trả `Retry-After` và client phải giới hạn retry, dùng backoff có jitter hoặc tạm ngừng gửi các công việc không khẩn cấp.

Nếu `503` được trả chỉ cho endpoint `/reports` vì backend báo cáo quá tải, không nên suy ra mọi route của API đều đang lỗi. Mặt khác, nếu gateway không có backend nào sẵn sàng, phạm vi lỗi có thể rộng hơn một endpoint. **Phạm vi ảnh hưởng phải được đo hoặc công bố**, không suy luận chỉ từ số `503`.

### 5.3. Có nên đổi `503` sang `429` khi quá tải không?

Không có một thuật toán tự động “vượt X CPU thì phải trả 503” hay “vượt Y request thì phải trả 429”. Quyết định nên dựa vào lý do từ chối:

- Áp dụng **chính sách giới hạn đối với caller/phạm vi** dù hệ thống vẫn còn phục vụ được những caller khác: `429` thường diễn đạt đúng hơn.
- **Không thể phục vụ tạm thời** do tình trạng của dịch vụ hoặc hạ tầng, không chỉ do caller dùng hết hạn mức: `503` thường diễn đạt đúng hơn.

Một gateway có thể triển khai cả hai: hạn mức per-tenant trả `429`, còn upstream tạm dừng hoạt động trả `503`. Hợp đồng cần giữ ngữ nghĩa rõ, nhất quán theo điểm phát sinh lỗi và hành vi được hứa với client.

## 6. Retry an toàn là hai quyết định riêng biệt

Khi nhận `429` hoặc `503`, client phải trả lời **hai câu hỏi**, theo thứ tự:

1. **Có nên thử lại?** Sự cố có khả năng tạm thời, request còn giá trị nghiệp vụ và ngân sách retry/deadline còn đủ không?
2. **Có an toàn để thử lại?** Nếu request trước đã được xử lý, gửi lại có thể tạo tác dụng phụ không mong muốn không?

`Retry-After` chỉ giúp **thời điểm**; nó **không trả lời tính an toàn** của thao tác ghi.

| Request | Khi nhận `429`/`503` | Cách xử lý cần cân nhắc |
| --- | --- | --- |
| `GET /v1/products/SKU-1024` | Đọc sản phẩm, theo ngữ nghĩa HTTP là safe/idempotent | Có thể retry có giới hạn, tuân theo delay và kiểm tra deadline |
| `HEAD /v1/orders/ORD-5831` | Lấy metadata, không yêu cầu thay đổi nghiệp vụ | Tương tự `GET` nếu API hỗ trợ |
| `PUT /v1/settings/CFG-19` | Hiệu ứng dự kiến của `PUT` là idempotent, nhưng có thể có điều kiện phiên bản | Có thể retry có kiểm soát; nếu `If-Match` không còn khớp, cần đối chiếu hiện trạng |
| `DELETE /v1/addresses/ADDR-17` | `DELETE` idempotent về hiệu ứng dự kiến | Retry có kiểm soát; mã `404` sau lần đầu có thể phù hợp, nhưng chính sách phải rõ |
| `POST /v1/orders` | Không idempotent mặc nhiên, có nguy cơ tạo đơn trùng | Chỉ retry với cơ chế idempotency/tra cứu kết quả theo hợp đồng |
| `POST /v1/payments` | Tác dụng phụ có giá trị lớn | Không phát lại mù; ưu tiên idempotency key và đối chiếu giao dịch |
| `PATCH /v1/orders/ORD-5831` | Có thể tăng số lượng hoặc thêm phần tử mỗi lần | Chỉ retry nếu phép patch idempotent hoặc được bảo vệ bằng cơ chế phù hợp |

### 6.1. Vì sao `503` không chứng minh thao tác chưa thực hiện?

Giả sử client gửi:

```http
POST /v1/payments HTTP/1.1
Host: payments.example.test
Authorization: Bearer <access-token>
Idempotency-Key: pay-ORD-5831-v1
Content-Type: application/json

{
  "orderId": "ORD-5831",
  "amount": 150000,
  "currency": "VND"
}
```

Một tình huống có thể xảy ra:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant P as Payment Service
    C->>G: POST /payments, key=K
    G->>P: Chuyển request
    P->>P: Ghi nhận giao dịch thành công
    P--xG: Phản hồi bị mất / lỗi kết nối
    G-->>C: 503 Service Unavailable
    Note over C: Nhận 503 nhưng chưa biết kết quả thanh toán
    C->>G: Tra cứu giao dịch hoặc retry với cùng key K
    G->>P: Yêu cầu có kiểm soát
    P-->>G: Kết quả đã ghi, không tạo thanh toán thứ hai
    G-->>C: Kết quả theo hợp đồng
```

Đây là tình huống minh họa về một gateway **có thể** trả `503` do mất khả năng phục vụ upstream; tùy cấu hình lỗi upstream, một gateway khác có thể trả `502` hoặc `504`. Điều quan trọng là **không suy ra trạng thái thanh toán từ mã gateway một cách máy móc**.

Một hợp đồng idempotency cần nêu rõ phạm vi khóa (consumer, endpoint hoặc thao tác), cách so payload, thời gian lưu, phản hồi trùng và hành vi sau khi khóa hết hạn. Chỉ gửi header `Idempotency-Key` mà phía server không có cam kết/triển khai tương ứng **không tạo ra bảo đảm**.

### 6.2. Thế nào là retry đúng ý định?

Với một request `POST` tạo đơn bị lỗi tạm thời, nếu API có cơ chế idempotency:

- Client tạo một khóa cho **một ý định tạo đơn**, ví dụ `create-SHOP-5831`.
- Mọi lần retry **cùng ý định và cùng payload** dùng lại khóa này trong thời hạn quy định.
- Nếu người dùng thực sự muốn tạo một đơn mới, đó là **ý định khác** với khóa khác.
- Client không thay payload nhưng giữ nguyên khóa cũ rồi trông chờ server “hiểu lại” ý định.
- Sau thời hạn lưu khóa, phải dùng khả năng tra cứu/đối chiếu do API hỗ trợ nếu chưa biết giao dịch đã hoàn tất hay chưa.

Nếu giao dịch trước có thể đã được ghi, việc chuyển ngay sang request mới sau khi nhận `429`/`503` có thể phá vỡ yêu cầu nghiệp vụ “mỗi ý định chỉ tạo một kết quả”.

## 7. Chiến lược retry vừa tuân thủ server vừa bảo vệ client

### 7.1. Kết hợp `Retry-After` và backoff có jitter

**Backoff** là cách tăng khoảng chờ sau những lần thử thất bại; **jitter** thêm độ ngẫu nhiên để các client không gọi lại đồng loạt. Ví dụ một chiến lược minh họa:

```text
baseDelay = 500 ms
maxBackoff = 30_000 ms
attemptIndex bắt đầu từ 0
exponentialCap = min(maxBackoff, baseDelay * 2^attemptIndex)
localBackoff = random(0, exponentialCap)  // full jitter
serverDelay = delay từ Retry-After, nếu có và hợp lệ
delay = max(localBackoff, serverDelay hoặc 0)

Nếu delay vượt deadline còn lại:
    không retry đồng bộ; trả lỗi có cấu trúc hoặc đưa vào hàng đợi phù hợp
Nếu request không an toàn để phát lại:
    không retry; dùng cơ chế đối chiếu/idempotency
Ngược lại:
    chờ delay, kiểm tra lại điều kiện, rồi thử tối đa số lần đã định
```

Trong ví dụ, `maxBackoff` giới hạn **phần backoff do client tạo**, **không tự động cắt ngắn thời gian chờ dài hơn mà server đề nghị**. Nếu server yêu cầu chờ hai phút nhưng deadline của người dùng còn 10 giây, ứng dụng nên dừng quy trình đồng bộ hoặc chuyển qua cơ chế bất đồng bộ, **không bỏ qua `Retry-After` để thử lại sớm**.

Một bộ retry tốt cần có:

- **Số lần thử tối đa** và **deadline tổng**, tránh chờ hay thử lại vô hạn.
- **Giới hạn số request bổ sung** (*retry budget*) vì retry cũng tiêu thụ tài nguyên.
- **Backoff có jitter** để giảm *retry storm* khi nhiều client gặp lỗi cùng lúc.
- **Tôn trọng phạm vi giới hạn**: nếu quota dùng chung giữa worker, mỗi worker cần phối hợp thay vì mở bộ đếm riêng.
- **Tạm ngừng hoặc giảm tải chủ động**: với `429` lặp lại, nên giảm lịch gửi mới; với `503` diện rộng, cân nhắc circuit breaker/queue ở mức dịch vụ.
- **Quan sát và hủy đúng lúc**: không retry một công việc đã hết hạn nghiệp vụ hoặc bị người dùng hủy.

### 7.2. Không gom tất cả mã lỗi thành “retryable”

| Response / hiện tượng | Định hướng |
| --- | --- |
| `400` sai JSON hoặc `415` sai media type | Sửa request, không gửi lại nguyên vẹn |
| `401` thiếu/xác thực không hợp lệ | Xử lý xác thực theo cơ chế an toàn; không retry lặp vô hạn |
| `403` không có quyền | Không dùng retry để vượt quyền |
| `404` tài nguyên không tồn tại hoặc bị che | Xem lại định danh, quyền và trạng thái; không mặc định sẽ hồi phục |
| `409` xung đột nghiệp vụ | Cần giải quyết xung đột; có thể tra cứu và tạo yêu cầu mới phù hợp |
| `412` điều kiện `If-Match` không khớp | Đọc lại trạng thái, quyết định cập nhật tiếp hay không |
| `429` có `Retry-After` | Giảm tốc và chờ theo gợi ý nếu retry an toàn |
| `429` không có `Retry-After` | Dùng chính sách giảm tốc/backoff; không retry ngay liên tiếp |
| `503` có/không có `Retry-After` | Chờ và backoff có giới hạn, nhưng vẫn xét trạng thái request ghi |
| Timeout hoặc `504` sau request ghi | Không biết chắc kết quả; cần idempotency hoặc tra cứu |

## 8. Mẫu xử lý phía client: phân tích header và quyết định retry

Mã dưới đây minh họa **cách đọc `Retry-After` và xây quyết định chờ** bằng JavaScript. Nó không phải SDK đầy đủ; để đơn giản, ví dụ chỉ tự động thử lại các request `GET`/`HEAD` và trả nguyên `Response` cho ứng dụng phân tích. Các thao tác ghi phải có lớp xử lý riêng phù hợp hợp đồng idempotency/điều kiện.

```javascript
function parseRetryAfterMs(value, nowMs = Date.now()) {
  if (value == null) return null;

  const text = value.trim();
  // delay-seconds là số nguyên thập phân không âm.
  if (/^\d+$/.test(text)) {
    const seconds = Number(text);
    if (!Number.isSafeInteger(seconds)) return null;
    return seconds * 1000;
  }

  // HTTP-date, ví dụ Fri, 27 Nov 2026 09:35:00 GMT.
  const targetMs = Date.parse(text);
  if (!Number.isFinite(targetMs)) return null;
  return Math.max(0, targetMs - nowMs);
}

const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));

async function getWithLimitedRetry(url, options = {}) {
  const maxAttempts = 3;
  const deadlineMs = Date.now() + 10_000; // 10 giây toàn quy trình
  const method = (options.method || "GET").toUpperCase();
  if (method !== "GET" && method !== "HEAD") {
    throw new Error("Ví dụ này chỉ tự retry GET/HEAD");
  }

  for (let attempt = 0; attempt < maxAttempts; attempt++) {
    // Lỗi mạng/Abort được ném ra: cần chính sách riêng, không bị gọi là 429/503.
    const response = await fetch(url, { ...options, method });
    if (response.status !== 429 && response.status !== 503) {
      return response;
    }
    if (attempt === maxAttempts - 1) return response;

    const headerMs = parseRetryAfterMs(response.headers.get("Retry-After"));
    const exponentialCapMs = Math.min(30_000, 500 * (2 ** attempt));
    const jitterMs = Math.random() * exponentialCapMs;
    const waitMs = Math.max(headerMs ?? 0, jitterMs);

    if (Date.now() + waitMs >= deadlineMs) return response;
    await sleep(waitMs);
  }
}
```

**Giới hạn của ví dụ:**

1. `Date.parse` đủ để minh họa việc nhận một HTTP-date phổ biến, nhưng client sản xuất có thể cần bộ phân tích cú pháp nghiêm ngặt theo HTTP-date, cùng xử lý độ lệch đồng hồ và thời gian truyền.
2. `setTimeout` ở trình duyệt có giới hạn/chênh lệch lịch chạy; deadline cần được kiểm tra thêm khi thực thi. Code chưa xử lý trường hợp caller hủy trong lúc đang ngủ hay đã hết deadline trước `fetch` tiếp theo.
3. Ví dụ không phân tích header quota vendor-specific, không phối hợp nhiều worker dùng chung hạn mức và chưa giới hạn số request đang gửi đồng thời.
4. Nếu có `Retry-After` lớn hơn deadline, hàm **trả response hiện tại** thay vì cố ngủ lâu rồi làm việc ngoài hạn. Ứng dụng gọi phải chọn cách hiển thị lỗi, xếp hàng lại hoặc báo lịch thử sau.
5. Với request ghi `POST`, `PATCH`, kể cả khi thấy `429` hoặc `503`, **không copy nguyên hàm này và bật retry** trước khi thiết kế cơ chế chống trùng và đối chiếu.

### 8.1. Thuật toán quyết định tổng quát

```mermaid
flowchart TD
    A["Nhận HTTP response"] --> B{"Status là 429 hoặc 503?"}
    B -->|Không| C["Xử lý status/body theo hợp đồng"]
    B -->|Có| D{"Request còn giá trị nghiệp vụ và còn retry budget?"}
    D -->|Không| X["Dừng / trả trạng thái / xếp lịch phù hợp"]
    D -->|Có| E{"Phát lại an toàn theo method và hợp đồng?"}
    E -->|Không| F["Đối chiếu giao dịch hoặc dùng idempotency được cam kết"]
    E -->|Có| G["Phân tích Retry-After nếu có"]
    G --> H["Tính delay với backoff + jitter"]
    H --> I{"Delay còn trong deadline?"}
    I -->|Không| X
    I -->|Có| J["Giảm tải, chờ, thử lại có giới hạn"]
    J --> A
```

Điểm quan trọng của lưu đồ là **điều kiện an toàn của thao tác được kiểm tra trước quyết định phát lại**. `Retry-After` là metadata để lựa chọn thời điểm, không phải giấy phép nhân bản hành động.

## 9. Thiết kế phản hồi phía server cho consumer dễ xử lý

Một API cung cấp `429`/`503` đáng tin cậy nên thể hiện cả **ngữ nghĩa máy đọc được** và **chỉ dẫn vận hành**:

### 9.1. Mã HTTP, mã lỗi và metadata

Một dạng response lỗi minh họa:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 20
Content-Type: application/json
X-Request-Id: req-7782
Cache-Control: no-store

{
  "error": {
    "code": "PARTNER_RATE_LIMITED",
    "message": "Vượt giới hạn request của ứng dụng đối tác",
    "requestId": "req-7782",
    "retryable": true
  }
}
```

Trường `retryable: true` là **quy ước ứng dụng của ví dụ**, không phải một trường HTTP chuẩn. Client không nên hiểu nó là “có thể gửi lại mọi phương thức vô điều kiện”: nó chỉ nói **điều kiện từ chối có thể hết**, còn an toàn thao tác phải xét riêng.

Khi viết hợp đồng, cần quy định:

1. **Phạm vi `429`**: theo token, đối tác, tenant, user hay route; có giới hạn chung hay riêng?
2. **Điều kiện `503`**: do dịch vụ bảo trì, quá tải hay phụ thuộc không sẵn sàng; phạm vi ảnh hưởng và cách báo trạng thái?
3. **Thời điểm thử lại**: header `Retry-After` có được trả khi biết thời gian dự kiến không; dùng giây hay HTTP-date; ứng xử khi không thể dự báo?
4. **Cấu trúc lỗi ổn định**: `error.code`, `requestId`, nội dung nào được phép cung cấp, không dựa vào `message` để phân nhánh logic.
5. **Tính an toàn khi lặp**: API có cam kết không gây tác dụng phụ trước khi trả `429`/`503` ở một điểm chặn cụ thể hay không; nếu không, cách tra cứu trạng thái là gì?
6. **Mã bổ sung**: cách phân biệt `401`/`403`/`409`/`502`/`504` để client không gộp mọi thất bại thành “rate limited”.

### 9.2. Đừng làm lộ thông tin nhạy cảm qua lỗi quota

Response `429` không nên lộ chi tiết tenant khác, token còn hiệu lực, stack trace hoặc topology hạ tầng. Thông tin quota nên đúng phạm vi quyền của caller. Khi dùng `X-Request-Id`, chỉ nên trả mã truy vết không chứa bí mật và tránh ghi nguyên access token vào log.

Nếu dịch vụ cố gắng ngăn abuse, việc công bố quá nhiều chi tiết về thuật toán limiter có thể tạo điều kiện né kiểm soát. Có thể đưa ra hướng dẫn hữu ích như “giảm tốc/đợi 20 giây” mà không phải tiết lộ mọi tham số an toàn nội bộ.

### 9.3. Lưu ý gateway, cache và client trung gian

Thành phần trung gian phải xử lý `Retry-After` theo chính sách; nếu sửa hoặc loại bỏ header không đúng có thể khiến client retry quá sớm. Đồng thời, `429` **không được cache lưu để tái sử dụng** theo đặc tả `429`; không nên để response quota của Partner A được phát cho Partner B như thể cùng một trạng thái.

Với `503`, cần định nghĩa chính sách cache và khả năng chuyển tiếp lỗi để tránh giữ thông báo bảo trì lâu hơn mức cần thiết hoặc làm lộ nội dung cho sai caller. Một số proxy có thể tự retry upstream; phải kiểm soát số lần, method và idempotency để tránh client tưởng chỉ gửi một lần trong khi hạ tầng đã gửi nhiều lần.

## 10. Quan sát và đo lường: biết khi nào phải giảm tải hoặc mở rộng

Đối với cả `429` và `503`, một dashboard chỉ có “tỷ lệ HTTP lỗi” là chưa đủ. Cần phân biệt:

| Chỉ số hoặc log | Với `429` | Với `503` |
| --- | --- | --- |
| Mã lỗi theo consumer/tenant | Ai dùng hết quota? Có phân phối không công bằng? | Caller nào chịu ảnh hưởng, có bao phủ toàn hệ thống không? |
| Route và phương thức | Endpoint nào gây bùng phát request? | Endpoint/service nào không còn phục vụ được? |
| Tần suất và thời gian | Burst theo phút/giây, retry storm, số request bị hạn chế | Quá tải, bảo trì, thiếu upstream, thời lượng gián đoạn |
| Header `Retry-After` thực tế | Có gửi đúng? Client có đợi đủ không? | Dự báo thời gian phục hồi có phù hợp không? |
| Tỷ lệ retry thực tế | Retry có làm vượt quota lần nữa không? | Retry có làm quá tải nghiêm trọng hơn không? |
| Độ trễ và queue | Gọi quá nhanh dù latency thấp? | Queue tăng, timeout upstream, circuit breaker mở? |
| Kết quả nghiệp vụ cuối | Request bị giới hạn được xử lý lại thành công chưa? | Có request ghi đã chạy nhưng client nhận lỗi không? |

Không mặc định tính tất cả `429` thành lỗi sẵn sàng của provider; đó có thể là chính sách bảo vệ đang hoạt động đúng. Tuy nhiên, nếu hệ thống thường xuyên trả `429` cho các consumer dùng đúng quota đã cam kết, đây có thể là vấn đề năng lực hoặc định nghĩa hợp đồng. Tương tự, tỷ lệ `503` cao thường cần điều tra tình trạng phục vụ, nhưng SLO nào bị vi phạm phụ thuộc định nghĩa và điều kiện loại trừ đã thống nhất.

### 10.1. Nhận diện retry storm

Một dấu hiệu phổ biến: lúc 09:30 các client đồng loạt nhận `503`; 09:30:01 lượng request tăng gấp nhiều lần vì mỗi client thử lại ngay, khiến backend dù đã phục hồi cũng tiếp tục quá tải. Hãy giảm sức ép bằng **backoff có jitter, retry budget, điều phối job** và không cho toàn bộ request xếp hàng bật lại cùng một thời điểm.

Với `429`, tác dụng tương tự xuất hiện khi nhiều worker cùng một token đồng loạt retry tại thời điểm reset quota. Hợp đồng server nên cung cấp thông tin chờ nhất quán, trong khi client cần chủ động **giảm tốc độ phát sinh request mới** chứ không chỉ xử lý những request đã bị từ chối.

## 11. Ma trận kiểm thử hợp đồng `429`, `503` và `Retry-After`

| Tình huống | Kết quả cần kiểm tra |
| --- | --- |
| Vượt giới hạn theo Partner A | A nhận `429` theo hợp đồng; Partner B trong quota vẫn có thể được phục vụ |
| `429` có `Retry-After: 15` | Client không retry trước thời điểm hợp lệ; không gửi dồn sau 15 giây |
| `429` không có `Retry-After` | Client áp dụng backoff theo chính sách, không vòng lặp tức thời |
| `Retry-After` là HTTP-date tương lai | Client phân tích đúng mốc UTC, xử lý độ lệch đồng hồ |
| `Retry-After` sai như `-5` hoặc chuỗi bất kỳ | Không crash, dùng fallback an toàn |
| `Retry-After` dài hơn deadline | Không đợi đồng bộ quá hạn; trả lỗi hoặc xếp lịch theo nghiệp vụ |
| `503` do gateway không có upstream | Client nhận lỗi có cấu trúc/metadata phù hợp, không nhầm với lỗi mạng |
| `503` kèm `Retry-After` | Client tuân thủ thời gian chờ và retry budget |
| Gateway trả `503` sau request `POST` đã ghi dữ liệu | Consumer đối chiếu kết quả; không tạo tác dụng phụ trùng |
| Nhiều worker cùng chia sẻ quota | Bộ điều phối giảm tổng nhịp gửi, không chỉ từng worker |
| `GET` nhận `429` rồi thành công | Số lần thử, thời gian chờ và response cuối đúng hợp đồng |
| `PATCH` tăng số lượng bị `503` | Không retry mù một phép sửa không idempotent |
| `401` hoặc `403` | Client xử lý danh tính/quyền thay vì xem là rate limit |
| `429` trả response cho nhiều caller qua cache | Không rò rỉ quota/response của caller khác |
| `503` xảy ra trong đợt bảo trì | Chỉ dẫn chờ, thông báo và dashboard nhất quán với tình trạng thật |

Các bài kiểm thử nên bao gồm cả **kịch bản lỗi của hạ tầng** và **luồng nghiệp vụ**. Chỉ dùng mock để kiểm tra client parse `Retry-After` là cần nhưng chưa đủ; nên có kiểm thử tích hợp xác nhận quota ở gateway, timeout khi upstream xử lý chậm và hệ quả khi retry thao tác ghi.

## 12. Sai lầm thường gặp

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “`429` là server hỏng.” | `429` thường báo caller vượt giới hạn; dịch vụ có thể vẫn bình thường với caller khác. |
| “`503` là client gửi sai dữ liệu.” | `503` thường báo tạm không khả dụng, không phải lỗi schema hoặc thiếu quyền. |
| “Cứ có `Retry-After` thì gửi lại an toàn.” | Header gợi ý thời điểm; idempotency và kết quả trước vẫn phải xét riêng. |
| “Không có `Retry-After` thì retry ngay.” | Cần backoff, giới hạn số lần và deadline. |
| “`Retry-After: 60` nghĩa là 60 mili giây.” | Dạng số biểu thị **giây**. |
| “`Retry-After` chỉ có dạng số.” | Nó còn hỗ trợ HTTP-date. |
| “Chờ đúng `Retry-After` là chắc chắn thành công.” | Quota/tình trạng dịch vụ có thể thay đổi. |
| “`429` luôn áp dụng toàn bộ API.” | Phạm vi có thể theo token, user, tenant, IP, route hoặc nhóm dịch vụ. |
| “`503` chứng minh backend chưa ghi dữ liệu.” | Gateway có thể trả lỗi sau khi backend đã xử lý; cần đối chiếu. |
| “Bật thêm 10 lần retry sẽ tăng độ tin cậy.” | Retry không giới hạn gây quá tải và tăng rủi ro thao tác trùng. |
| “Mọi header `RateLimit-*` đều có cùng định dạng.” | Chỉ dùng theo hợp đồng và phiên bản chuẩn mà provider công bố. |
| “Đổi token liên tục để vượt `429` là tối ưu.” | Có thể vi phạm hạn mức theo đối tác và tạo rủi ro bảo mật/kiểm soát lạm dụng. |

## 13. Bài tập tình huống: một client, hai loại hạn chế

Một hệ thống đồng bộ tồn kho gọi API đối tác để lấy sản phẩm và cập nhật đơn. Dịch vụ có các đặc điểm minh họa:

- `GET /v1/products/{sku}` có quota **120 request/phút theo ứng dụng**.
- `POST /v1/orders` có hỗ trợ `Idempotency-Key` theo hợp đồng, giữ khóa **24 giờ**.
- API trả `429` nếu vượt hạn mức theo ứng dụng, có thể kèm `Retry-After`.
- Khi dịch vụ phụ thuộc bảo trì, gateway có thể trả `503`; thời gian xử lý một request trước khi lỗi có thể chưa rõ.

### Tình huống A

Client gọi 150 request `GET` trong một phút và nhận:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 25
```

**Câu hỏi:** Lỗi thuộc loại nào? Có nên thử lại sau 1 giây để tranh thủ lấy sản phẩm không? Các worker cùng ứng dụng nên phối hợp ra sao?

**Gợi ý:** Đây là tín hiệu **rate limiting**. Không thử lại ngay sau 1 giây; giảm tốc chung, chờ theo hướng dẫn, thêm jitter và kiểm tra deadline.

### Tình huống B

Client gửi `POST /v1/orders`, gateway trả:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: Fri, 27 Nov 2026 09:35:00 GMT
```

**Câu hỏi:** Có thể kết luận đơn chưa được tạo không? Nếu client cần gửi lại, nên dùng khóa chống trùng thế nào?

**Gợi ý:** Không thể kết luận từ `503`. Cần dùng lại **cùng khóa và payload cho cùng ý định** trong thời hạn của hợp đồng hoặc đối chiếu đơn đã tạo; không tạo đơn mới với khóa khác chỉ vì đã nhận `503`.

### Tình huống C

Một request đọc báo cáo nhận `503` với `Retry-After: 300`, nhưng màn hình người dùng chỉ được chờ tối đa 8 giây.

**Câu hỏi:** Có nên mở kết nối chờ đủ 300 giây? Có thể thiết kế trải nghiệm nào khác?

**Gợi ý:** Không nên giữ tác vụ đồng bộ quá deadline. Trả thông báo tạm thời hoặc đưa công việc vào hàng đợi có khả năng tiếp tục, với cơ chế hẹn giờ/giám sát phù hợp.

### Tình huống D

Một ứng dụng nhận `429`, nhưng worker thứ nhất dùng header `Retry-After`, worker thứ hai lại tự gửi 20 request mỗi giây vì không nhận trực tiếp response lỗi.

**Câu hỏi:** Vì sao chiến lược retry của worker thứ nhất vẫn không đủ?

**Gợi ý:** Quota được tính **cho toàn ứng dụng**, không riêng request hoặc worker. Cần limiter/coordinator chung và giảm nhịp phát sinh request mới.

### Tình huống E

Một request `PATCH /v1/orders/ORD-5831` có ý nghĩa “thêm một dòng `urgent` vào mảng nhãn” gặp lỗi `503`. Có nên retry y nguyên?

**Gợi ý:** Không mặc nhiên. Phép thêm phần tử có thể không idempotent. Cần kiểm tra kết quả hiện tại hoặc thiết kế patch bảo đảm an toàn và chống trùng trước khi phát lại.

## 14. Checklist công bố và tiêu thụ API

**Đối với bên cung cấp:**

1. Phân biệt rõ **`429` cho giới hạn sử dụng** với **`503` cho tình trạng tạm không phục vụ**; xác định điểm gateway/service có quyền trả mỗi mã.
2. Công bố phạm vi quota, cửa sổ/thuật toán ở mức cần thiết, endpoint ảnh hưởng và cách giảm tải.
3. Khi biết thời gian chờ hợp lý, trả `Retry-After` đúng cú pháp với `delay-seconds` hoặc HTTP-date; không giả vờ có thời điểm phục hồi chắc chắn nếu chưa biết.
4. Trả mã lỗi máy đọc được và `requestId`; không lộ token, dữ liệu cá nhân hoặc thông tin nội bộ nhạy cảm.
5. Làm rõ xử lý request ghi đã chuyển xuống backend nhưng trả lỗi ở gateway; cung cấp cơ chế idempotency/đối chiếu trạng thái phù hợp.
6. Có kiểm thử giới hạn theo consumer, cache, proxy retry, sự cố upstream và tình huống phục hồi sau bảo trì.

**Đối với bên tiêu thụ:**

1. Phân loại đúng mã HTTP, không gộp `429`/`503` với lỗi schema, quyền hoặc nghiệp vụ.
2. Phân tích `Retry-After` đúng đơn vị và định dạng; có fallback an toàn nếu vắng/sai.
3. Áp dụng deadline, số lần thử tối đa, backoff có jitter và giới hạn tổng request.
4. Phối hợp các worker chia sẻ quota; tạm giảm tải hoặc xếp lịch lại thay vì cùng bắn request sau giờ reset.
5. Chỉ tự retry thao tác ghi khi cơ chế idempotency hoặc đối chiếu kết quả đã được thiết kế và công bố.
6. Ghi nhận status, error code, request ID và thời gian chờ để hỗ trợ phân tích mà không tiết lộ credential.

## 15. Tổng kết

**`429 Too Many Requests`** thường có nghĩa bên gọi vượt một chính sách kiểm soát lưu lượng; **`503 Service Unavailable`** thường có nghĩa dịch vụ tạm không thể phục vụ vì quá tải, bảo trì hoặc điều kiện khả dụng khác. Hai mã cùng có thể đi kèm **`Retry-After`**, ở dạng **số giây chờ** hoặc **HTTP-date**, giúp phía gọi điều tiết thời điểm thử lại.

Tuy nhiên, chỉ dựa vào status hoặc header chờ là chưa đủ. Một tích hợp đáng tin cậy phải quyết định **có nên thử lại, có an toàn để thử lại, có còn deadline không và các caller chia sẻ giới hạn phải phối hợp thế nào**. Kết hợp ngữ nghĩa HTTP, hợp đồng idempotency, phân quyền, backoff, giám sát và kiểm thử giúp giảm lỗi lặp, tránh tạo quá tải mới và duy trì khả năng tương thích giữa những hệ thống đang tích hợp.
