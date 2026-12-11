# Phân biệt không có phản hồi với kết quả nghiệp vụ chưa xác định

Một ứng dụng gửi yêu cầu chuyển tiền rồi gặp lỗi `Read timed out`. Người dùng nhìn thấy thông báo “Không gọi được dịch vụ”, nhưng hệ thống đích **có thể đã chuyển tiền thành công** trước khi kết nối bị ngắt. Nếu client tự coi timeout là thất bại rồi gửi lại một lệnh tạo giao dịch mới, cùng một hành động có nguy cơ được thực hiện hai lần.

Đây là vấn đề cốt lõi của chương **Phản hồi và lỗi** trong module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`: thiết kế HTTP client tin cậy khi trao đổi với dịch vụ ngoài, từ JDK `HttpClient`, Spring `RestClient`/`WebClient` đến timeout, retry, lỗi mạng, logging và kiểm thử. Bài này tập trung vào ranh giới giữa **điều client quan sát được trên đường truyền** và **điều thực sự xảy ra trong nghiệp vụ phía server**.

> **Nguyên tắc quan trọng:** “Không nhận được HTTP response” chỉ mô tả kết quả quan sát từ phía client. Nó **không chứng minh** server chưa nhận request, chưa xử lý hay đã rollback. Khi không có bằng chứng đáng tin cậy về trạng thái cuối, hãy phân loại kết quả là **chưa xác định** và đối soát bằng cơ chế được API hỗ trợ.

## 1. Tách ba loại kết quả trước khi xử lý lỗi

Khi nhìn vào một HTTP call, hãy phân biệt ba lớp thông tin:

1. **Kết quả giao tiếp (transport):** có thiết lập kết nối được không, có gửi bytes đi không, có nhận đầy đủ HTTP response không?
2. **Kết quả HTTP/protocol:** nếu nhận response, status là `201`, `202`, `409`, `500` hay mã khác; body có hợp lệ không?
3. **Kết quả nghiệp vụ:** đơn hàng đã được tạo, tiền đã chuyển, email đã gửi hay công việc vẫn đang chờ?

Ba lớp này liên quan nhưng **không đồng nhất**. Một HTTP `201 Created` là tín hiệu từ server về tài nguyên đã tạo theo contract; `202 Accepted` chỉ cho biết yêu cầu được chấp nhận xử lý và công việc có thể chưa hoàn thành. Ngược lại, client không nhận được response dù hệ thống đích đã ghi giao dịch vào cơ sở dữ liệu.

| Quan sát từ client | Có thể khẳng định điều gì? | Điều vẫn chưa thể kết luận |
| --- | --- | --- |
| Nhận `201` với ID tài nguyên hợp lệ theo contract | Server đã **báo** tạo tài nguyên thành công | Các tác vụ tiếp theo ở dịch vụ khác đã hoàn tất hay chưa, nếu contract không hứa |
| Nhận `202 Accepted` cùng operation ID | Server đã **báo** nhận công việc | Công việc cuối cùng thành công hay thất bại |
| Nhận `400`/`422` với lỗi validation được contract bảo đảm xử lý trước thay đổi dữ liệu | Request đã bị từ chối theo contract đó | Không nên ngoại suy sang mọi API và mọi lỗi `4xx` |
| Nhận `500`/`502`/`503`/`504` | Có phản hồi lỗi HTTP từ server/gateway | Lệnh nghiệp vụ phía sau đã commit, rollback hay còn chạy |
| Timeout, reset, EOF trước khi có response đầy đủ | Client không nhận được kết quả HTTP mong đợi | Request đã đến server chưa; server đã commit chưa |
| Đọc được status/headers nhưng mất kết nối giữa body | Client đã thấy **một phần response** | Không chắc thông điệp thành công/định danh trong body đã đầy đủ |
| HTTP `204 No Content` theo contract | Server báo thành công mà không gửi response content | Không đồng nghĩa “không có phản hồi” hoặc “client timeout” |

Có thể mô hình hóa **trạng thái ứng dụng** bằng cách tách rõ:

- **CONFIRMED_SUCCESS:** có bằng chứng nghiệp vụ đủ mạnh theo hợp đồng, ví dụ truy vấn trạng thái giao dịch trả `SUCCEEDED`.
- **CONFIRMED_REJECTED/FAILED:** có bằng chứng cuối cùng rằng lệnh bị từ chối hoặc thất bại mà không có tác dụng phụ cần đối soát.
- **PENDING/IN_PROGRESS:** server biết lệnh và đang xử lý; chưa có kết quả cuối.
- **UNKNOWN:** chưa đủ dữ liệu để khẳng định thành công hay thất bại. Đây là một trạng thái nghiệp vụ có ý nghĩa, không chỉ là lỗi kỹ thuật.

Tên trạng thái là ví dụ thiết kế ứng dụng. Không phải mọi HTTP status đều ánh xạ máy móc vào một trạng thái; luôn dựa trên API contract và khả năng kiểm chứng độc lập.

## 2. Vì sao “response bị mất” có thể đi cùng “nghiệp vụ thành công”?

Giả sử hệ thống A gọi B để chuyển 500.000 VND từ tài khoản nguồn đến đích. B ghi giao dịch thành công và chuẩn bị trả `201`, nhưng kết nối bị ngắt khi response đang trên đường quay về:

```mermaid
sequenceDiagram
    participant A as HTTP client A
    participant B as Dịch vụ B
    participant DB as CSDL B
    A->>B: POST /transfers (operationId=op-42)
    B->>DB: Ghi giao dịch, commit
    DB-->>B: COMMIT OK
    B--xA: 201 + transferId (response bị mất)
    Note over A: Timeout / connection reset
    Note over B: Giao dịch đã thành công
```

Cùng một lỗi mà client nhìn thấy có thể xảy ra trong kịch bản khác:

```mermaid
sequenceDiagram
    participant A as HTTP client A
    participant B as Dịch vụ B
    A--xB: POST /transfers (đứt kết nối trước khi đến B)
    Note over A: Timeout / lỗi mạng
    Note over B: Không hề nhận request
```

Ở cả hai kịch bản, phía A có thể chỉ thấy `IOException` hoặc timeout. **Không có thông tin ở mức exception chung để phân biệt chắc chắn hai lịch sử trên.** Nếu network stack chứng minh một lần thử chưa bao giờ gửi bytes, ta có thể kết luận về *attempt đó*; nhưng lỗi read timeout, reset, mất kết nối hoặc hủy sau khi gửi thường không đủ để xác định kết quả nghiệp vụ.

Đây là một dạng **ambiguous outcome**: A không có quan sát đủ để biết commit đã xảy ra. Giải pháp nằm ở hợp đồng nghiệp vụ, idempotency, operation ID và cơ chế tra cứu/đối soát, chứ không chỉ tăng thời gian chờ.

### Cần phân biệt “không có HTTP response” và “response không có body”

Hai tình huống sau hoàn toàn khác:

```http
HTTP/1.1 204 No Content
Date: Fri, 11 Dec 2026 02:00:00 GMT
```

Ở đây client **đã nhận response HTTP** và status `204`. Server chủ động báo thành công theo HTTP semantics dù response không mang body.

Trong trường hợp socket bị đóng trước khi nhận được status line hoặc headers đầy đủ, client **không có HTTP response hoàn chỉnh**. Không nên chuyển trường hợp đó thành một “response `204` giả” hoặc mặc định `200` với body rỗng.

Tương tự, `HTTP 200` với body `{}`, `HTTP 200` với body `null` và `HTTP 202` với operation ID cũng có ngữ nghĩa riêng theo contract. Việc nhận bytes không thay thế bước xác minh status và nội dung phản hồi.

## 3. Phân tích lỗi theo thời điểm trong vòng đời lời gọi

Một cuộc gọi có thể thất bại ở nhiều điểm:

```mermaid
flowchart TD
    A[Tạo HTTP request] --> B[DNS / TCP connect / TLS]
    B --> C[Gửi headers và body]
    C --> D[Server xác thực và xử lý]
    D --> E[Server ghi dữ liệu hoặc gọi dịch vụ khác]
    E --> F[Server gửi status, headers, body]
    F --> G[Client đọc và diễn giải response]
    B -. Lỗi kết nối .-> U1[Chưa thể suy diễn mọi hệ quả nếu có retry/route khác]
    C -. Mất kết nối .-> U2[Không chắc server đã nhận đủ]
    D -. Timeout .-> U3[Server có thể còn xử lý]
    E -. Lỗi hoặc timeout .-> U4[Commit có thể đã xảy ra]
    F -. Mất response .-> U5[Client chưa biết trạng thái cuối]
    G -. Lỗi parse .-> U6[Có response nhưng chưa xác minh được nội dung]
```

| Giai đoạn xảy ra lỗi | Ví dụ kỹ thuật | Cách suy luận an toàn |
| --- | --- | --- |
| Chưa kết nối với bất kỳ đầu nhận nào | DNS không phân giải được; TCP connect thất bại trước khi gửi | Nếu xác minh chắc chắn **không có attempt khác** và chưa gửi request, attempt đó chưa tới server. Đừng áp dụng kết luận này cho read timeout chung. |
| Sau khi thiết lập kết nối, đang gửi request | Broken pipe, connection reset, write timeout | Một phần hoặc toàn bộ body có thể đã đến server; kết quả thường **UNKNOWN**. |
| Server đã nhận, đang thực thi | Request timeout hoặc client tự hủy | Server có thể tiếp tục xử lý dù client ngừng chờ; thường **UNKNOWN/PENDING**. |
| Server commit xong, response chưa về | Read timeout, response bị proxy làm rơi | Giao dịch có thể đã thành công; **UNKNOWN** cho tới khi đối soát. |
| Gateway trả `502`/`504` | Proxy không nhận được response hợp lệ/đúng hạn từ upstream | Gateway biết upstream phản hồi không như mong đợi; **không kết luận upstream chưa commit**. |
| Client nhận status nhưng lỗi khi đọc body | EOF giữa JSON, content quá lớn, lỗi decode | Có phần response, nhưng kết quả có thể cần đối soát nếu contract phụ thuộc body. |
| Client nhận HTTP lỗi có payload hợp lệ | `409` với operation ID đã tồn tại | Áp dụng semantics theo API; có thể tra cứu request cũ thay vì coi là thất bại cuối. |

Cần xét **giao thức, thư viện và chính sách retry thực tế**. Một lời gọi logic có thể trải qua redirect hoặc nhiều HTTP attempt; nếu trước đó đã có request được gửi, lỗi connect ở attempt cuối không chứng minh toàn bộ logical call chưa được thực thi.

## 4. Status HTTP không phải nhật ký giao dịch

HTTP status là tín hiệu giao thức do máy chủ hoặc intermediary trả về. Để diễn giải đúng, client cần kết hợp status, body, headers và contract:

| Status | Ý nghĩa thường gặp | Điều cần lưu ý khi đánh giá kết quả nghiệp vụ |
| --- | --- | --- |
| `200 OK` | Xử lý thành công theo semantics endpoint | Nếu body có trạng thái `PENDING`, kết quả cuối vẫn chưa xong; xác minh schema. |
| `201 Created` | Server báo tài nguyên đã tạo | Lưu `Location` hoặc resource ID; hiểu cam kết trong contract. |
| `202 Accepted` | Đã tiếp nhận xử lý | **Chưa cam kết xử lý thành công**; cần status endpoint hoặc callback. |
| `204 No Content` | Thành công, không có response content | Vẫn là response thành công, không phải network timeout. |
| `400`/`422` | Request sai cú pháp/dữ liệu hoặc không xử lý được theo contract | Có thể coi là từ chối cuối nếu API bảo đảm không tạo side effect; cần test. |
| `408 Request Timeout` | Server báo hết thời gian đợi request | Không tự khẳng định nghiệp vụ chưa tiến hành nếu có proxy/retry/side effect khác. |
| `409 Conflict` | Xung đột trạng thái hoặc khóa idempotency | Có thể trả kết quả operation cũ, hoặc báo payload khác cùng key; đọc chi tiết. |
| `429 Too Many Requests` | Giới hạn lưu lượng | Có thể retry có kiểm soát theo `Retry-After`, sau khi xét idempotency. |
| `500 Internal Server Error` | Server gặp lỗi | Có thể lỗi **sau commit**; không tự kết luận rollback. |
| `502 Bad Gateway` | Gateway nhận response không hợp lệ từ upstream | Kết quả nghiệp vụ của upstream có thể chưa biết. |
| `503 Service Unavailable` | Dịch vụ tạm thời không phục vụ | Retry có giới hạn; không coi mọi `503` là bằng chứng chưa nhận request. |
| `504 Gateway Timeout` | Gateway không nhận phản hồi từ upstream kịp thời | Upstream có thể **tiếp tục chạy hoặc đã commit**. |

Bảng mô tả những tình huống thường gặp. Server có thể thực hiện nhiều bước sau khi đã phát response, vì vậy ngay cả `2xx` cũng chỉ là bằng chứng theo **cam kết cụ thể của API**. Một API tạo báo cáo có thể trả `202` sau khi lưu job nhưng chưa tạo báo cáo. Một hệ thống thanh toán có thể trả `200` cho yêu cầu kiểm tra trạng thái và kèm trạng thái `PROCESSING` trong body. Không được diễn giải tất cả `2xx` thành “side effect cuối cùng đã hoàn tất”.

**Với lỗi `5xx`**, cách triển khai phía server cũng quan trọng: một handler có thể commit bản ghi rồi lỗi khi xây response hoặc khi gọi dịch vụ phụ trợ. Chỉ có nhật ký nghiệp vụ, transaction boundary, idempotency record hoặc status API mới giúp khẳng định chính xác kết quả.

### Sơ đồ quyết định từ góc nhìn client

```mermaid
flowchart TD
    A[Phát một logical call] --> B{Nhận HTTP response hợp lệ?}
    B -->|Không| C[UNKNOWN: giữ operation ID]
    B -->|Có| D{Contract có bằng chứng cuối?}
    D -->|Thành công cuối| E[CONFIRMED_SUCCESS]
    D -->|Từ chối hoặc thất bại cuối| F[CONFIRMED_REJECTED/FAILED]
    D -->|Chưa xong, ví dụ 202| G[PENDING]
    D -->|Không đủ rõ, ví dụ 504| C
    G --> H[Tra cứu trạng thái hoặc chờ sự kiện]
    C --> H
    H --> I{Trạng thái cuối được xác minh?}
    I -->|Có| E
    I -->|Từ chối cuối| F
    I -->|Chưa| G
```

Sơ đồ chỉ là định hướng xử lý, không ngụ ý mọi endpoint đều có API tra cứu hay mọi timeout đều được phép retry. Khi không có kênh xác minh, client phải ghi nhận UNKNOWN và chuyển quy trình đối soát phù hợp với mức độ rủi ro.


## 5. Operation ID, idempotency key và đối soát trạng thái

Khi kết quả có thể **UNKNOWN**, client cần cách hỏi lại server: “Lệnh với định danh X đã được xử lý đến đâu?” Đối với nghiệp vụ tạo thanh toán, chuyển tiền, đặt hàng hoặc phát hành hóa đơn, thiết kế thực tế thường gồm:

1. **Sinh operation ID ổn định trước khi gửi:** mỗi mục tiêu nghiệp vụ có một ID duy nhất, ví dụ `op-42`. Lưu ID này cùng trạng thái yêu cầu trong hệ thống gọi.
2. **Gửi ID như khóa idempotency hoặc trong payload** theo contract server. Nếu retry cùng một logical call, dùng **cùng key và cùng nội dung nghiệp vụ**.
3. **Server ghi nhận request theo ID một cách nguyên tử** với điều kiện chống trùng. Server phải định nghĩa cách xử lý hai attempt cùng key đến đồng thời.
4. **Server lưu trạng thái cuối và kết quả có thể đọc lại:** cung cấp status API, tài nguyên đã tạo, hoặc phản hồi idempotent theo key.
5. **Client đối soát khi timeout/response không rõ:** tra cứu trạng thái trước khi quyết định hoàn thành, báo thất bại hay phát retry.

### Ví dụ hợp đồng HTTP

Giả sử dịch vụ thanh toán có hợp đồng tự định nghĩa cho `Idempotency-Key`:

```http
POST /transfers HTTP/1.1
Host: payments.example
Content-Type: application/json
Idempotency-Key: op-42

{
  "clientOperationId": "op-42",
  "sourceAccount": "A",
  "targetAccount": "B",
  "amount": 500000,
  "currency": "VND"
}
```

Nếu giao dịch được commit và đã có kết quả cuối:

```http
HTTP/1.1 201 Created
Location: /transfers/tr-735
Content-Type: application/json

{
  "operationId": "op-42",
  "transferId": "tr-735",
  "status": "SUCCEEDED"
}
```

Nếu hệ thống tiếp nhận nhưng còn xử lý:

```http
HTTP/1.1 202 Accepted
Location: /operations/op-42
Content-Type: application/json

{
  "operationId": "op-42",
  "status": "PROCESSING"
}
```

Client có thể tra cứu:

```http
GET /operations/op-42 HTTP/1.1
Host: payments.example
Accept: application/json
```

Và nhận:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "op-42",
  "status": "SUCCEEDED",
  "transferId": "tr-735"
}
```

Đây là **hợp đồng minh họa**, không phải endpoint hay header được mọi API thanh toán hỗ trợ giống nhau. Cách thức lookup, thời gian lưu key, chính sách retry và trạng thái phải được thỏa thuận rõ với server thực tế.

### Khóa idempotency phải được thực thi ở server

Chỉ thêm header `Idempotency-Key` ở phía client **không bảo đảm** chống xử lý trùng. Server cần cam kết cách sử dụng key, chẳng hạn khóa theo tenant + operation ID, lưu fingerprint của payload và kết quả, rồi xử lý:

| Tình huống | Hành vi server nên định nghĩa |
| --- | --- |
| Key mới, payload hợp lệ | Ghi nhận operation và xử lý một lần theo logic chống trùng |
| Key cũ, payload giống nhau, đã hoàn tất | Trả kết quả đã lưu hoặc chỉ rõ nơi tra cứu, không thực hiện lại tác dụng phụ |
| Key cũ, payload giống nhau, còn chạy | Trả `202`, `409` hoặc trạng thái khác **được contract định nghĩa**, không chạy song song vô kiểm soát |
| Key cũ, payload **khác** | Từ chối xung đột, không tái sử dụng key cho một nghiệp vụ mới |
| Key hết thời gian lưu | Hợp đồng phải nói rõ rủi ro xử lý lại; client không mặc định key được giữ vĩnh viễn |

Với giao dịch dữ liệu quan trọng, việc đánh dấu “key đã xử lý” và ghi kết quả nghiệp vụ phải có **bảo đảm nhất quán** phù hợp. Ví dụ, lưu idempotency record và tác dụng phụ trong cùng giao dịch CSDL khi khả thi; hoặc dùng trạng thái operation có khả năng phục hồi khi tác dụng phụ nằm ở hệ thống khác. Nếu ghi key ở một nơi nhưng chuyển tiền ở nơi khác mà không có quy trình phục hồi, vẫn có thể thất lạc hoặc nhân đôi kết quả.

Phải giải quyết cuộc đua khi hai request cùng key đến **đồng thời**, không chỉ khi một request đến sau request kia. Một unique constraint/atomic claim và state machine có thể giữ quyền sở hữu xử lý; các attempt khác đọc lại kết quả hoặc được báo đang xử lý.

### Trạng thái UNKNOWN không phải FAILED

Một state machine cho phía client có thể trông như sau:

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> SENT: Gửi request
    SENT --> SUCCEEDED: Bằng chứng thành công cuối
    SENT --> REJECTED: Từ chối cuối theo contract
    SENT --> PENDING: 202 / đang xử lý
    SENT --> UNKNOWN: Timeout / mất response / lỗi chưa rõ
    PENDING --> SUCCEEDED: Trạng thái cuối thành công
    PENDING --> REJECTED: Trạng thái cuối thất bại
    UNKNOWN --> PENDING: Lookup thấy đang xử lý
    UNKNOWN --> SUCCEEDED: Lookup xác nhận thành công
    UNKNOWN --> REJECTED: Lookup xác nhận không thực hiện
    UNKNOWN --> MANUAL_REVIEW: Quá hạn đối soát
    PENDING --> MANUAL_REVIEW: Quá hạn đối soát
    SUCCEEDED --> [*]
    REJECTED --> [*]
    MANUAL_REVIEW --> [*]
```

Nếu API trạng thái trả `404 Not Found`, **chưa chắc thao tác chưa bao giờ chạy**: có thể dữ liệu chưa đồng bộ, tìm sai định danh, bản ghi đã hết thời hạn lưu hoặc hệ thống status đang lag. Chỉ coi `404` là bằng chứng “chưa từng nhận lệnh” khi server **cam kết tính nhất quán và phạm vi lưu trạng thái đủ mạnh** cho kết luận đó.

Đối với các tác vụ có thể kéo dài, nên ghi deadline đối soát, mốc cảnh báo và hành động thủ công khi cần. Không xóa record UNKNOWN chỉ vì HTTP attempt đã hết thời gian chờ.

## 6. Retry cần xét cả ý nghĩa nghiệp vụ và ngân sách thời gian

Một retry có thể giải quyết lỗi tạm thời, nhưng cũng làm tăng nguy cơ thực hiện trùng. Cần phân biệt **một HTTP attempt** với **một logical operation**:

- `operationId`/idempotency key không đổi trong toàn bộ các attempt thuộc một logical operation.
- `attemptId` hoặc request ID kỹ thuật có thể khác giữa các lần gửi để điều tra log và tracing.
- Retry phải có giới hạn số lần, deadline tổng, backoff và jitter.
- Mọi lần retry dùng lại **cùng payload nghiệp vụ** nếu key đại diện cho nội dung đó.

| Loại yêu cầu | Có thể retry khi chưa biết kết quả không? | Điều kiện |
| --- | --- | --- |
| `GET` truy vấn thuần | Thường có thể khi lỗi tạm thời | Giới hạn retry; tránh gây bão lưu lượng |
| `PUT` đặt trạng thái đầy đủ | Có thể idempotent theo HTTP semantics | Contract và side effect phải phù hợp; kiểm soát concurrent update |
| `DELETE` | Method idempotent theo semantics HTTP | Lần hai có thể trả `404`; xét ý nghĩa nghiệp vụ và response |
| `POST` tạo thanh toán/đơn hàng | Không retry mù quáng khi UNKNOWN | Phải có cơ chế idempotency/tra cứu kết quả được server hỗ trợ |
| `PATCH` | Không mặc định idempotent | Xét định dạng patch, tác dụng phụ và version/ETag |
| Retry sau `429`/`503` | Có thể cân nhắc | Tôn trọng `Retry-After` nếu có, không vượt deadline và giới hạn tải |

Thực tế HTTP có thể ghi nhận các side effect phụ như log, metrics; “idempotent” ở đây nói tới **tác dụng được yêu cầu trên trạng thái tài nguyên** theo semantics, không có nghĩa mọi byte hay metric trên server hoàn toàn không đổi.

Ví dụ sai:

```text
Lần 1: POST /transfers, key=op-42 -> read timeout
Lần 2: POST /transfers, key=op-43 -> 201 Created
Client: báo thành công
Kết quả thực: có thể đã tạo cả transfer ở lần 1 và lần 2
```

Ví dụ có kiểm soát:

```text
Lần 1: POST /transfers, key=op-42 -> read timeout
Client: lưu UNKNOWN và GET /operations/op-42
Nếu SUCCEEDED: trả kết quả cũ, không gửi lại
Nếu PROCESSING: chờ/tra cứu tiếp
Nếu server xác nhận an toàn để retry: POST cùng key=op-42, cùng payload
Nếu không xác minh được: giữ UNKNOWN và chuyển đối soát
```

Nếu server tự bảo đảm idempotent replay và contract nói rõ, client có thể retry trực tiếp **cùng key** sau timeout mà không cần lookup trước mỗi attempt. Khi không có bảo đảm đó, lookup/reconciliation thường an toàn hơn. Dùng backoff có jitter để tránh nhiều client đồng loạt gửi lại sau lỗi dependency.

### Timeout và hủy request không phải rollback

Có nhiều loại timeout:

| Loại timeout | Quan sát | Khả năng kết quả nghiệp vụ |
| --- | --- | --- |
| **Connect timeout** | Không thiết lập được kết nối trong thời hạn | Có thể chứng minh attempt chưa gửi tới server nếu chắc chắn chưa có attempt khác |
| **Write timeout / lỗi khi gửi** | Không chuyển hết nội dung theo góc nhìn client | Server có thể đã nhận đủ hoặc một phần; UNKNOWN nếu không có bằng chứng khác |
| **Response/read timeout** | Không nhận data/response đúng hạn | Server có thể đang xử lý hoặc đã commit; thường UNKNOWN |
| **Overall deadline** | Tổng thời gian chờ của logical call hết | Có thể bao gồm nhiều attempt, cần đối soát tất cả attempt đã phát |
| **Cancellation** | Client không còn chờ hoặc đóng publisher/connection | Không mặc nhiên hủy công việc ở server |

Giả sử tổng ngân sách 4 giây và attempt đầu đã dùng 3 giây. Không được khởi chạy 3 retry khác, mỗi retry 4 giây, rồi tuyên bố giữ deadline. Tính **thời gian còn lại** cho từng attempt; các bước xác minh trạng thái cũng cần deadline, nhưng có thể tiếp tục theo một quy trình reconciliation độc lập sau khi request người dùng đã kết thúc.

Một request HTTP từ A đến B còn có thể kéo theo B gọi C. Việc A hủy request không bảo đảm B hủy được tác vụ ở C, đặc biệt khi C đã commit. Chỉ quy trình bù trừ hoặc hủy nghiệp vụ **được thiết kế riêng** mới có thể đảo hoặc ngăn tác dụng phụ, và ngay cả bù trừ cũng có thể thất bại.

## 7. Ví dụ JDK `HttpClient`: tách HTTP status và transport exception

JDK `HttpClient.send(...)` trả `HttpResponse` khi nhận được một HTTP response hợp lệ, kể cả status `400` hoặc `500`. Status `5xx` **không tự phát sinh `IOException`**. Ngược lại, lỗi DNS, kết nối, timeout, reset hoặc đọc response có thể phát sinh `IOException` và các lớp con; đó không phải bằng chứng giao dịch bị rollback.

Ví dụ tối giản bằng Java 17+ (sử dụng `record` và `switch` thông thường):

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

enum OutcomeKind {
    CONFIRMED, PENDING, REJECTED, UNKNOWN
}

record AttemptDecision(OutcomeKind kind, Integer httpStatus, String operationId) {}

public final class TransferGateway {
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

    public AttemptDecision createTransfer(
            String operationId, String jsonPayload)
            throws InterruptedException {

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://payments.example/transfers"))
                .header("Content-Type", "application/json")
                .header("Idempotency-Key", operationId)
                .timeout(Duration.ofSeconds(4))
                .POST(HttpRequest.BodyPublishers.ofString(
                        jsonPayload, StandardCharsets.UTF_8))
                .build();

        try {
            HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());

            int code = response.statusCode();

            // CHỈ áp dụng nếu API contract bảo đảm semantics này.
            if (code == 201) {
                return new AttemptDecision(OutcomeKind.CONFIRMED, code, operationId);
            }
            if (code == 202) {
                return new AttemptDecision(OutcomeKind.PENDING, code, operationId);
            }
            if (code == 400 || code == 422) {
                return new AttemptDecision(OutcomeKind.REJECTED, code, operationId);
            }

            // 409, 429, 5xx, status không xác định, ...
            // Cần đọc body/headers và đối soát theo contract.
            return new AttemptDecision(OutcomeKind.UNKNOWN, code, operationId);
        } catch (IOException networkOrReadError) {
            // Chưa biết server có xử lý hoặc commit hay không.
            // Ghi nhận nguyên nhân để quan sát, nhưng không tự gán FAILED.
            return new AttemptDecision(OutcomeKind.UNKNOWN, null, operationId);
        }
        // InterruptedException được truyền lên caller thay vì bị nuốt.
    }
}
```

Mã minh họa giả định `201` và các mã validation được server cam kết đúng như chú thích. Trong ứng dụng thật, cần parse và xác minh body kết quả, operation ID, amount, currency và trạng thái cuối; không nên chỉ nhìn `201` rồi bỏ qua response chứa dữ liệu quan trọng.

Đối với `InterruptedException`, mã gọi ở tầng trên có thể ném tiếp hoặc khôi phục cờ ngắt nếu phải bắt ngoại lệ:

```java
try {
    AttemptDecision result = gateway.createTransfer(
            "op-42", jsonPayload);
    // Chuyển tiếp CONFIRMED/PENDING/UNKNOWN theo contract ứng dụng.
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    // Ghi nhận UNKNOWN cho operation đã có thể được gửi đi.
    throw interrupted;
}
```

Trong mã này, `gateway` và `jsonPayload` là các biến đã được chuẩn bị trước; phần xử lý trạng thái UNKNOWN cần lưu bền vững để đối soát, không chỉ log rồi mất khi tiến trình dừng.

Lưu ý các loại lỗi:

- `HttpConnectTimeoutException` liên quan thiết lập kết nối; `HttpTimeoutException` là loại timeout HTTP rộng hơn trong JDK, đều là `IOException`. Bắt lỗi này để **gắn nhãn giai đoạn** nếu có đủ thông tin.
- `IOException` không tự nói có bao nhiêu bytes đã tới server; một request có thể bị ngắt sau khi server commit.
- `HttpRequest.timeout(...)` và `HttpClient.connectTimeout(...)` nhằm giới hạn chờ theo JDK, không thay thế toàn bộ deadline nghiệp vụ nhiều bước.
- Với body streaming, lỗi có thể xảy ra **sau khi đã nhận headers/status**; kết quả cuối chỉ được coi xác nhận khi đã đọc được thông tin mà contract yêu cầu.
- Sử dụng một `HttpClient` lâu dài để tái sử dụng connection; việc tạo client mới khi retry không giải quyết tính chưa xác định của nghiệp vụ.

**Mẫu mã trên không cố tự retry.** Một component retry/reconciliation riêng phải dùng cùng `operationId`, lưu trạng thái bền vững và áp giới hạn để tránh gửi lệnh trùng.


## 8. Spring `RestClient`: lỗi HTTP có response khác lỗi truy cập mạng

Spring `RestClient` (Spring Framework 6.1+) cung cấp API HTTP đồng bộ. Với cách gọi `retrieve()` mặc định, phản hồi `4xx`/`5xx` thường được chuyển thành `RestClientResponseException` hoặc lớp con. Còn lỗi truy cập mạng/timeout ở request factory thường được biểu diễn bằng `ResourceAccessException`. Tuy nhiên, **kiểu exception là cơ sở chẩn đoán transport, không tự động là phán quyết nghiệp vụ**.

Ví dụ khung xử lý:

```java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

record TransferDto(
        String clientOperationId, String sourceAccount,
        String targetAccount, long amount, String currency) {}

RestClient restClient = RestClient.builder()
        .baseUrl("https://payments.example")
        // Đặt timeout/pooling trên requestFactory thực tế ở cấu hình.
        .build();

String operationId = "op-42";
TransferDto dto = new TransferDto(
        operationId, "A", "B", 500_000, "VND");

try {
    ResponseEntity<String> response = restClient.post()
            .uri("/transfers")
            .contentType(MediaType.APPLICATION_JSON)
            .header("Idempotency-Key", operationId)
            .body(dto)
            .retrieve()
            .toEntity(String.class);

    // Response HTTP đã tồn tại. Kiểm tra cả status và nội dung nghiệp vụ.
    int status = response.getStatusCode().value();
    // Ví dụ 201: verify operationId, transferId, status=SUCCEEDED.
    // Ví dụ 202: lưu PENDING và theo dõi operation.
} catch (RestClientResponseException httpError) {
    int status = httpError.getStatusCode().value();

    // Server/proxy đã trả status lỗi HTTP.
    // 400/422 có thể là REJECTED nếu contract cam kết.
    // 409, 500, 502, 503, 504 ... cần xét body/headers, đối soát.
} catch (ResourceAccessException transportError) {
    // Thường là lỗi I/O như connect/timeout/reset.
    // Lưu trạng thái UNKNOWN, dùng operationId để đối soát.
}
```

Đây là đoạn mã minh họa cách phân lớp lỗi; các biến và khối xử lý trạng thái phải được nối vào lớp lưu giao dịch thực tế. Không nên trả `FAILED` ngay trong `catch (ResourceAccessException)`. Ngay cả khi `RestClientResponseException` chứa status `500`, server có thể đã commit trước khi lỗi.

Nếu muốn tự xử lý mọi status thay vì cơ chế ném exception mặc định, có thể dùng `exchange(...)`:

```java
int status = restClient.post()
        .uri("/transfers")
        .contentType(MediaType.APPLICATION_JSON)
        .header("Idempotency-Key", operationId)
        .body(dto)
        .exchange((request, response) ->
                response.getStatusCode().value());

// exchange() bỏ qua xử lý status mặc định của retrieve().
// Vì vậy chính ứng dụng phải phân loại status theo contract.
```

Ở ví dụ này callback chỉ đọc status; mã thực tế cần đọc/đóng response body theo contract và tránh bỏ lỡ mã lỗi/ID cần thiết. Một server trả `200` với body lỗi nghiệp vụ thì client vẫn phải parse body; HTTP status đơn lẻ không đủ.

**Chú ý timeout:** Spring `RestClient` có thể chạy trên JDK transport, Apache HttpComponents hoặc request factory khác. Connect/read/pool timeout phải cấu hình tại transport đang dùng; việc thêm logic `try/catch` không tự bảo đảm request có deadline hữu hạn.

## 9. Spring `WebClient`: tách HTTP response, transport error và cancellation

`WebClient` dùng Reactor để biểu diễn phép gọi bất đồng bộ. Với `retrieve()`, status `4xx`/`5xx` mặc định tạo `WebClientResponseException` hoặc lớp con; lỗi I/O chưa có response thường có thể xuất hiện dưới dạng `WebClientRequestException`. Nếu dùng `exchangeToMono(...)`, mã ứng dụng tự diễn giải status và xử lý body.

Mẫu phân loại thận trọng với `exchangeToMono`:

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientRequestException;
import reactor.core.publisher.Mono;

// Tái sử dụng OutcomeKind và AttemptDecision định nghĩa ở mục 7.
WebClient webClient = WebClient.builder()
        .baseUrl("https://payments.example")
        .build();

String operationId = "op-42";
TransferDto dto = new TransferDto(
        operationId, "A", "B", 500_000, "VND");

Mono<AttemptDecision> decision = webClient.post()
        .uri("/transfers")
        .contentType(MediaType.APPLICATION_JSON)
        .header("Idempotency-Key", operationId)
        .bodyValue(dto)
        .exchangeToMono(response -> {
            int status = response.statusCode().value();

            // Giải phóng body không dùng trong ví dụ minh họa.
            // Trong sản phẩm, parse/verify body trước khi CONFIRMED.
            OutcomeKind kind = switch (status) {
                case 201 -> OutcomeKind.CONFIRMED;
                case 202 -> OutcomeKind.PENDING;
                case 400, 422 -> OutcomeKind.REJECTED;
                default -> OutcomeKind.UNKNOWN;
            };
            return response.releaseBody()
                    .thenReturn(new AttemptDecision(
                            kind, status, operationId));
        })
        .timeout(Duration.ofSeconds(4))
        .onErrorResume(WebClientRequestException.class,
                error -> Mono.just(new AttemptDecision(
                        OutcomeKind.UNKNOWN, null, operationId)))
        .onErrorResume(TimeoutException.class,
                error -> Mono.just(new AttemptDecision(
                        OutcomeKind.UNKNOWN, null, operationId)));
```

Mã minh họa có giả định giống mục 7 về semantics status. Lỗi khác khi đọc/giải mã body cũng phải được xét; không được vô tình biến mọi lỗi thành `REJECTED`. `response.releaseBody()` chỉ phù hợp khi không cần body; với thanh toán thật, cần decode và xác minh phản hồi trước khi khẳng định thành công.

Các điểm quan trọng khi vận hành `WebClient`:

- `Mono` thường **lazy**: đến khi có subscription mới bắt đầu request. Gọi `retryWhen(...)` hoặc resubscribe có thể phát thêm HTTP attempt, nên giữ nguyên idempotency key xuyên các lần thử.
- `Mono.timeout(...)` giới hạn thời gian phản hồi ở tầng reactive; Reactor Netty hoặc connector khác còn cần connect/response/pool acquisition timeout riêng.
- `cancel` subscription có thể ngăn client tiếp tục chờ/đọc, **không thể mặc nhiên rollback hành động server đã thực hiện**.
- `onErrorResume(...)` dành cho fallback kỹ thuật; trả một response nghiệp vụ “thanh toán thất bại” khi chưa biết trạng thái là sai. Đưa UNKNOWN vào luồng lưu trữ/tracking phù hợp.
- Đừng sử dụng `subscribe()` để tự “bắn đi rồi quên” một lệnh quan trọng nếu không có cơ chế lưu công việc bền vững và xử lý lỗi rõ ràng.
- Không gọi `block()` trên Netty event-loop; điều đó dễ gây nghẽn tài nguyên mà không giải quyết được trạng thái chưa xác định.

Để debug, nên phân biệt exception do HTTP error response của `retrieve()` với exception khi chưa nhận response, đồng thời ghi lại status nếu có. **Không có exception** cũng chưa chắc kết quả cuối hoàn tất: `202` có thể báo đang chờ, `200` có thể chứa trạng thái nghiệp vụ `PROCESSING` theo contract.

## 10. Thiết kế lớp kết quả và quy trình đối soát bền vững

Để tránh nhiều tầng mã tự diễn giải timeout theo những cách khác nhau, hãy định nghĩa **một mô hình kết quả rõ ràng** tại ranh giới HTTP client/gateway. Ví dụ:

| Trường | Ý nghĩa |
| --- | --- |
| `operationId` | Định danh nghiệp vụ ổn định của logical call |
| `attemptId` / `attemptNumber` | Định danh từng HTTP attempt để theo dõi log |
| `transportStatus` | Có nhận đầy đủ HTTP response hay chưa, hoặc loại lỗi kết nối |
| `httpStatus` | Status nếu nhận được; để null nếu không có response hợp lệ |
| `businessStatus` | `CONFIRMED_SUCCESS`, `REJECTED`, `PENDING` hoặc `UNKNOWN` |
| `remoteResourceId` | ID tài nguyên từ server, chỉ dùng khi đã được xác minh |
| `retryAfter` / `nextCheckAt` | Thời điểm được phép thử lại/tra cứu theo contract |
| `correlationId` / `traceId` | Liên kết log giữa client, gateway, broker và server |
| `lastFailureCategory` | Nhóm nguyên nhân: connect, write, response, timeout, parse, 5xx, ... |

Đây là các thuộc tính gợi ý cho một record kết quả, không có nghĩa tất cả được trả về trong HTTP response. Một số trường được lưu ở hệ thống client và một số được trả từ server.

### Luồng đề xuất cho nghiệp vụ có tác dụng phụ quan trọng

```mermaid
sequenceDiagram
    participant U as Ứng dụng/người dùng
    participant A as API/Gateway client
    participant DB as CSDL trạng thái A
    participant B as Dịch vụ đích
    U->>A: Tạo lệnh thanh toán
    A->>DB: Ghi operationId=op-42, CREATED
    A->>B: POST cùng Idempotency-Key=op-42
    B--xA: Mất response / timeout
    A->>DB: Chuyển UNKNOWN, lưu attempt và nguyên nhân
    A-->>U: Đang xác minh trạng thái, kèm operationId
    A->>B: GET /operations/op-42
    alt Server xác nhận SUCCEEDED
        B-->>A: 200 SUCCEEDED + transferId
        A->>DB: Chuyển CONFIRMED_SUCCESS
    else Server báo PROCESSING
        B-->>A: 200 PROCESSING
        A->>DB: Chuyển PENDING, hẹn kiểm tra tiếp
    else Chưa thể xác minh
        B-->>A: 503 hoặc trạng thái chưa đủ
        A->>DB: Giữ UNKNOWN, đối soát sau
    end
```

Vì request người dùng có thể kết thúc trước khi đối soát xong, trạng thái của operation cần **được lưu bền vững**. Không để một biến trong bộ nhớ hoặc `CompletableFuture` tạm thời là nơi duy nhất biết thao tác chưa xác định. Có thể dùng scheduler/job queue/outbox để kiểm tra lại theo deadline và retry policy.

**Không phát sinh một operation ID mới** chỉ vì user nhấn nút gửi lại trong lúc hệ thống đang UNKNOWN. Ứng dụng nên cho người dùng tra cứu trạng thái lệnh cũ hoặc xác nhận rõ có tạo một nghiệp vụ hoàn toàn mới không. Trong màn hình thanh toán, thông điệp hợp lý là “Giao dịch đang được xác minh” hoặc “Chưa xác nhận được kết quả; vui lòng kiểm tra trạng thái” thay vì “Thanh toán thất bại” khi chưa có bằng chứng.

### Giới hạn và trường hợp cần xử lý thủ công

Một API không có idempotency key, không có status lookup và không trả resource ID bền vững sẽ khiến client **không thể tự bảo đảm** “thực hiện đúng một lần” sau timeout. Khi đó có thể cần hợp đồng mới với đối tác, đối soát theo khóa nghiệp vụ hoặc quy trình kiểm tra thủ công. Tăng retry hay thêm connection pool không thể tự giải quyết thiếu hụt này.

Khi hết TTL lưu idempotency key, việc retry có thể tạo một hành động mới. Client phải biết thời hạn đó và **không mặc định key tồn tại mãi mãi**. Nếu state lookup trả `404`, đừng lập tức tạo lại giao dịch khi chưa hiểu tính nhất quán và cửa sổ lưu trạng thái.

Với quy trình gồm nhiều dịch vụ (chuyển tiền, cập nhật đơn, gửi thông báo), một trạng thái cuối thành công của transfer không tự chứng minh email đã gửi. Thiết kế báo cáo trạng thái cho **từng tác dụng nghiệp vụ** và xử lý bước tiếp theo bằng outbox, trạng thái công việc hoặc cơ chế bù trừ khi cần.


## 11. Quan sát để biết lỗi ở đâu và trạng thái còn thiếu

Nếu hệ thống chỉ log “HTTP request failed” hoặc “timeout”, người vận hành không thể biết điều gì đã xảy ra. Cần quan sát ở **hai mức song song**:

1. **HTTP attempt:** đường kết nối, thời gian gửi/đọc, status nếu có, timeout, reset, retry, route, connection pool.
2. **Logical operation:** operation ID, trạng thái bền vững, số attempt, thời điểm đối soát cuối, kết quả nghiệp vụ đã xác minh.

| Chỉ số hoặc trường log | Nên đo/ghi | Mục đích |
| --- | --- | --- |
| `operationId` | ID ổn định qua các attempt | Nối tất cả lần thử thành một lệnh nghiệp vụ |
| `attemptId`, `attemptNumber` | Mỗi lần phát request có ID riêng | Phân biệt retry, redirect hoặc thao tác trùng |
| `traceId`, `spanId` | Theo chuẩn tracing hệ thống sử dụng | Truy vết qua client, proxy, server và dịch vụ con |
| HTTP method, route template | Ví dụ `POST /transfers` | Chẩn đoán endpoint mà không tạo metric cardinality cao |
| `httpStatus` nếu có | Phân biệt response lỗi và transport exception | Tránh gọi nhầm 504 là “không có response” |
| Nhóm lỗi I/O | connect, write, read, reset, timeout, parse | Hiểu giai đoạn quan sát được; không tự suy luận rollback |
| Latency và deadline | Connect, pool acquire, response, tổng thời gian | Phát hiện chậm ở đâu, phân bổ retry hợp lý |
| Outcome hiện tại | `PENDING`/`UNKNOWN`/`CONFIRMED_SUCCESS`/`REJECTED` | Đo hiệu quả đối soát, tránh operation bị quên |
| Tuổi operation UNKNOWN | Thời gian kể từ lần quan sát cuối | Cảnh báo khi đối soát quá hạn |
| Số attempt trên operation | Phân phối số retry và tỉ lệ hết lượt | Phát hiện retry storm hoặc vòng lặp vô hạn |

**Không dùng operation ID làm nhãn metric** vì số giá trị không giới hạn sẽ làm hệ thống quan sát quá tải. ID phù hợp với log/traces có quyền truy cập kiểm soát; metrics nên tổng hợp theo service, route template, loại lỗi và outcome.

Với OpenTelemetry hoặc cơ chế tracing hỗ trợ W3C Trace Context, chuyển trace context qua HTTP header (ví dụ `traceparent`) một cách an toàn; trace kỹ thuật không thay thế business operation ID. Một span thành công ở chiều gửi HTTP chỉ cho biết bước truyền đạt đạt tiêu chí instrument, không phải bằng chứng nghiệp vụ đã hoàn tất.

**Bảo vệ dữ liệu nhạy cảm:** không ghi toàn bộ token, `Authorization`, cookie, số tài khoản hoặc payload thanh toán vào log. Với idempotency key, chỉ log khi chính sách dữ liệu cho phép; nếu khóa chứa thông tin nhạy cảm, dùng ID nội bộ hoặc giá trị đã che. Khi người dùng hỏi trạng thái một operation, luôn kiểm tra quyền sở hữu/ủy quyền thay vì tiết lộ kết quả chỉ dựa trên việc biết operation ID.

### Nhận diện các mẫu sự cố

- **Tăng `connect timeout`, upstream không thấy attempt:** khả năng lỗi DNS, mạng, proxy hoặc kết nối; nhưng phải xem các attempt khác của cùng operation.
- **Tăng `response timeout`, server có log commit:** phù hợp với kịch bản kết quả nghiệp vụ đã xảy ra nhưng response chậm/bị mất; tiến hành đối soát.
- **Tăng `504` từ gateway:** có HTTP error response nhưng upstream có thể còn xử lý. Theo dõi latency tại gateway và server để xác định nguyên nhân.
- **Tăng retry và số giao dịch trùng:** kiểm tra các lần gửi có dùng cùng key, server có atomic dedup và TTL đủ dài không.
- **Nhiều operation ở `UNKNOWN` lâu:** có thể thiếu status lookup, scheduler reconciliation bị lỗi, retention của server quá ngắn hoặc trạng thái không được lưu bền vững.
- **Circuit breaker đang mở:** ngăn hoặc giảm số attempt mới, nhưng không tự giải quyết các operation đã UNKNOWN trước đó.

## 12. Kiểm thử các tình huống mạng bất thường

Kiểm thử đáng giá nhất là loại bỏ giả định “không có response nghĩa là chưa thực thi”. Cần mô phỏng server nhận request, thực hiện side effect, rồi **không trả được phản hồi cho client**.

### Ma trận tình huống

| Kịch bản | Cách mô phỏng | Điều cần xác minh |
| --- | --- | --- |
| DNS/connect thất bại trước khi gửi | Đích không kết nối được hoặc chặn TCP connect | Client phân loại lỗi kết nối; không tự tạo bằng chứng nghiệp vụ sai |
| Server nhận request nhưng không gửi response | Test server nhận POST rồi giữ kết nối im lặng | Client timeout và chuyển UNKNOWN; server đã nhận attempt |
| Server commit rồi cắt kết nối | Test handler ghi operation vào dữ liệu thử, sau đó đóng socket | Client UNKNOWN, status lookup xác nhận thành công; không tạo operation thứ hai |
| Response có status nhưng body bị ngắt | Server gửi headers và nửa JSON rồi đóng | Client không công nhận dữ liệu cuối thiếu; đối soát theo operation ID |
| Gateway trả `504` nhưng upstream sau đó commit | Fake gateway chờ quá hạn, upstream hoàn tất muộn | `504` không bị hiểu thành REJECTED; callback/lookup cập nhật SUCCEEDED |
| Server trả `202` | API trả operation ID, trạng thái PROCESSING | Client theo dõi trạng thái, không báo hoàn thành ngay |
| Hai POST cùng idempotency key đồng thời | Gửi song song cùng payload | Server chỉ thực hiện side effect nghiệp vụ một lần và xử lý request thứ hai theo contract |
| Key cũ nhưng payload khác | Gửi lại với amount khác | Server từ chối hoặc thông báo conflict, không tạo giao dịch mới theo key cũ |
| Status API tạm trả `404` | Độ trễ đồng bộ hoặc retention mô phỏng | Client không suy ra “chưa bao giờ xử lý” nếu contract không bảo đảm |
| Mất kết nối khi client cancel | Hủy `Future`/`Mono` sau khi server nhận | Client không mặc định rollback; reconciliation vẫn diễn ra |
| Retry sau quá hạn lưu idempotency key | Giả lập hết TTL server | Client cảnh báo hoặc đối soát trước khi có nguy cơ tạo lần xử lý mới |
| Token hết hạn hoặc nhận `401` | Mock server từ chối xác thực | Client refresh token theo chính sách; không trộn lẫn lỗi xác thực với trạng thái commit của attempt khác |

**Phân tách cấp độ test:** unit test kiểm tra cách phân loại kết quả và state transition; integration test dùng HTTP server thật/mock proxy để mô phỏng I/O; contract test với bên cung cấp để xác minh ý nghĩa status, key, TTL và tra cứu. Test backend chống trùng phải kiểm tra **số tác dụng phụ cuối cùng trong dữ liệu**, không chỉ số HTTP response trả thành công.

### Ví dụ JUnit + MockWebServer: timeout dù server đã nhận POST

Ví dụ sau chỉ kiểm tra hai quan sát độc lập: **server đã nhận request**, còn **client không nhận response**. Nó chưa mô phỏng commit CSDL; phần đó cần test tích hợp có state storage.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.util.concurrent.TimeUnit;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import okhttp3.mockwebserver.SocketPolicy;
import org.junit.jupiter.api.Test;

class AmbiguousOutcomeTest {
    @Test
    void serverReceivesPostEvenWhenClientTimesOut() throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.enqueue(new MockResponse()
                    .setSocketPolicy(SocketPolicy.NO_RESPONSE));

            HttpRequest request = HttpRequest.newBuilder()
                    .uri(server.url("/transfers").uri())
                    .header("Idempotency-Key", "op-42")
                    .timeout(Duration.ofSeconds(1))
                    .POST(HttpRequest.BodyPublishers.ofString(
                            "{\"amount\":500000}"))
                    .build();

            HttpClient client = HttpClient.newHttpClient();

            assertThrows(HttpTimeoutException.class, () ->
                    client.send(request,
                            HttpResponse.BodyHandlers.ofString()));

            RecordedRequest received =
                    server.takeRequest(2, TimeUnit.SECONDS);
            assertNotNull(received);
            assertEquals("POST", received.getMethod());
            assertEquals("/transfers", received.getPath());
            assertEquals("op-42",
                    received.getHeader("Idempotency-Key"));
        }
    }
}
```

Đoạn mã dùng MockWebServer API kiểu `okhttp3.mockwebserver` và JUnit Jupiter; dependency/phiên bản khác có thể đổi tên gói hoặc cách tạo server. Mục đích test là phơi bày việc request có thể đã đến server trước khi client timeout, chứ không yêu cầu thời gian timeout tuyệt đối chính xác trong mọi môi trường CI.

### Test quan trọng nhất: commit thành công nhưng phản hồi thất lạc

Thiết kế một fake service có lưu trạng thái và công tắc “drop response”:

1. Client tạo `operationId = op-42`, lưu CREATED và gửi POST.
2. Fake service nhận operation, ghi side effect một lần vào kho thử nghiệm, sau đó cố ý ngắt response.
3. Client nhận lỗi I/O/timeout và lưu UNKNOWN, **không** tạo operation ID mới.
4. Client GET trạng thái `op-42`; fake service trả SUCCEEDED và tài nguyên đã tạo.
5. Client chuyển CONFIRMED_SUCCESS; assert **đúng một** bản ghi side effect được tạo.
6. Thử lại POST **cùng key, cùng payload**; assert không tăng số side effect.
7. Gửi lại **cùng key, payload khác**; assert nhận xung đột và side effect không tăng.

Đây là kiểm thử hành vi có giá trị hơn việc chỉ assert một phương thức nội bộ trả enum `UNKNOWN`. Nếu server có nhiều replica, test dedup đồng thời và độ bền trạng thái qua restart. Nếu nghiệp vụ thực có thanh toán, chạy trên sandbox/dữ liệu giả lập và đối chiếu số transaction trong ledger thử nghiệm, không dùng tài khoản thật.

## 13. Bài tập tình huống: đơn hàng và dịch vụ thu tiền

Hệ thống bán hàng nhận yêu cầu đặt một đơn `order-915`. Gateway gọi:

```http
POST /charges HTTP/1.1
Host: billing.example
Content-Type: application/json
Idempotency-Key: order-915-charge

{
  "orderId": "order-915",
  "amount": 129000,
  "currency": "VND"
}
```

Billing xử lý xong và commit `charge-700`, nhưng gateway nhận `504 Gateway Timeout` từ proxy. Ngay lúc đó người mua nhấn “Thanh toán lại”.

**Các quyết định cần đưa ra:**

1. Gateway có nên báo “Thu tiền thất bại” chỉ dựa trên HTTP `504` không?
2. Gateway có nên tạo key mới `order-915-charge-2` để gọi lại ngay không?
3. Nếu tra cứu operation trả PROCESSING, trang trạng thái phải hiển thị gì?
4. Nếu billing nhận lại cùng key và cùng payload, kết quả mong muốn là gì?
5. Nếu billing trả SUCCEEDED nhưng dịch vụ gửi email xác nhận gặp timeout, gateway có được thu tiền lại không?

**Đáp án và giải thích:**

1. **Không.** `504` là response từ gateway cho biết upstream không phản hồi kịp thời; không xác nhận upstream chưa commit. Trạng thái charge cần đối soát.
2. **Không nên.** Một key mới có thể tạo giao dịch thứ hai. Dùng lại operation ID/key cũ, hoặc tra cứu kết quả cũ theo contract.
3. Hiển thị “Đang xác minh thanh toán” hay trạng thái PENDING phù hợp, đồng thời cho người mua xem lại cùng đơn. Không khuyến khích gửi lệnh tạo charge mới khi kết quả chưa rõ.
4. Billing nên trả kết quả đã lưu, báo đang chạy hoặc cơ chế idempotent replay theo hợp đồng; không thu tiền lần hai cho cùng operation.
5. **Không.** Thu tiền và gửi email là hai bước nghiệp vụ khác nhau. Email có thể retry qua công việc nền/idempotent consumer mà không tái thực hiện charge.

Bài mở rộng: nếu hệ thống billing không có status API, không hỗ trợ idempotency key và không có khóa tham chiếu chung giữa các bên, hãy mô tả vì sao client **không thể tự bảo đảm** đúng một lần thu tiền sau timeout; đề xuất giao ước API mới hoặc quy trình đối soát thủ công trước khi phát giao dịch mới.

## 14. Checklist trước khi triển khai HTTP client

- [ ] Phân biệt lỗi **không nhận response**, **nhận HTTP error response** và **có response nhưng trạng thái nghiệp vụ chưa cuối**.
- [ ] Không coi timeout, reset, cancellation hoặc HTTP `504` là bằng chứng server đã rollback.
- [ ] Định nghĩa rõ `CONFIRMED_SUCCESS`, `REJECTED`, `PENDING` và `UNKNOWN` theo từng API contract.
- [ ] Sinh và lưu **operation ID ổn định trước khi gửi**, dùng cùng ID/key qua các retry của một logical call.
- [ ] Xác nhận server có **idempotency thực sự**, cùng phạm vi khóa, TTL và cơ chế xử lý request trùng đồng thời.
- [ ] Có cách **tra cứu hoặc đối soát trạng thái** sau lỗi đường truyền; không diễn giải `404` thiếu căn cứ.
- [ ] Phân biệt response `202` với kết quả cuối; đọc trạng thái trong body hoặc resource liên kết.
- [ ] Thiết kế retry có giới hạn, backoff/jitter, deadline tổng và chỉ retry khi semantics an toàn.
- [ ] Với thao tác thanh toán/đơn hàng, tránh tạo key mới khi operation cũ đang UNKNOWN.
- [ ] Lưu trạng thái UNKNOWN bền vững; có scheduler hoặc quy trình đối soát, cảnh báo tuổi operation.
- [ ] Phân loại exception của JDK, `RestClient` và `WebClient` đúng với response/transport.
- [ ] Kiểm thử server **đã nhận/đã commit** nhưng client không nhận response và kiểm tra không có side effect trùng.
- [ ] Theo dõi metric ở cấp attempt và operation; bảo vệ token, dữ liệu cá nhân và operation lookup bằng phân quyền.
- [ ] Có thông báo rõ ràng cho người dùng khi kết quả chưa biết; tránh tự khẳng định thất bại.

### Tài liệu tham khảo

- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — semantics status code, phương thức idempotent, `202 Accepted` và `504 Gateway Timeout`.
- [RFC 9457 – Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) — cấu trúc mô tả lỗi HTTP; error representation không tự giải quyết ambiguous outcome.
- [JDK `HttpClient`](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — `send`, `sendAsync`, connect timeout.
- [JDK `HttpTimeoutException`](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpTimeoutException.html) — HTTP request timeout exception.
- [Spring REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — `RestClient`, status handling và HTTP request factories.
- [Spring WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — xử lý HTTP response, request exceptions và reactive timeouts.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/) — truyền trace context qua hệ thống phân tán.
