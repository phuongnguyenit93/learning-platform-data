# Đối chiếu timeout phía client với trạng thái công việc phía server

## Mục tiêu bài học

Khi client timeout, điều duy nhất có thể kết luận ngay là client không nhận được kết quả trong khoảng thời gian chờ đã đặt. Điều đó không chứng minh server đã dừng xử lý, chưa commit dữ liệu hay không tạo ra side effect. Request có thể đã đến server, công việc vẫn đang chạy, transaction đã commit nhưng response bị mất, hoặc proxy đã hết thời gian chờ trong khi upstream tiếp tục xử lý.

Trong hệ thống phân tán, cần tách trạng thái của lần gọi mạng khỏi trạng thái của công việc nghiệp vụ. Bài học này hướng dẫn cách đối chiếu hai phía, truyền deadline và cancellation, xử lý retry an toàn và xây dựng bằng chứng để xác định kết quả cuối cùng của một operation.

Sau bài học, bạn có thể:

- Phân biệt client timeout, proxy timeout, server timeout và trạng thái hoàn tất nghiệp vụ.
- Giải thích vì sao timeout hoặc mất kết nối không tự động hủy công việc phía server.
- Theo dõi một logical operation qua nhiều request attempt bằng operation ID và idempotency key.
- Thiết kế trạng thái công việc phía server và API tra cứu kết quả.
- Truyền deadline/cancellation qua các tầng và xác định điểm hủy an toàn.
- Xử lý retry khi kết quả lần gọi trước chưa rõ mà không tạo giao dịch trùng.
- Thiết kế fault-injection test để kiểm chứng timeout, commit, response loss và phục hồi.

## 1. Timeout phía client không phải kết quả cuối của công việc

Client gửi request và chờ phản hồi trong một khoảng thời gian. Nếu hết thời gian, thư viện client có thể trả lỗi timeout, đóng kết nối hoặc hủy việc chờ. Nhưng request có thể đã đi qua mạng và được server tiếp nhận trước thời điểm đó.

Ví dụ, người dùng gửi yêu cầu tạo đơn hàng. Order Service kiểm tra tồn kho, ghi đơn vào database và commit thành công. Ngay sau đó, kết nối bị ngắt trước khi response đến client. Client thấy timeout, nhưng đơn hàng đã tồn tại. Nếu client gửi lại một yêu cầu mới mà không có idempotency, hệ thống có thể tạo đơn thứ hai.

### 1.1. Những tình huống có thể dẫn đến client timeout

- Request bị chậm hoặc mất trên đường mạng trước khi đến server.
- Server chưa nhận đủ request hoặc đang chờ tài nguyên trước khi bắt đầu xử lý.
- Server đã tiếp nhận request nhưng dependency phản hồi chậm.
- Server đã xử lý xong nhưng response bị chậm, mất hoặc không đến được client.
- Proxy/gateway hết thời gian chờ upstream và trả lỗi cho client trong khi upstream vẫn chạy.
- Client tự hết deadline hoặc hủy request dù server chưa nhận được tín hiệu hủy.
- Kết nối bị đóng trong lúc server đang xử lý hoặc đang commit dữ liệu.

Vì vậy, timeout là trạng thái của lần gọi từ góc nhìn client. Trạng thái công việc cần được xác định từ server hoặc nguồn dữ liệu có thẩm quyền.

### 1.2. Phân biệt các loại timeout

| Loại | Vị trí phát sinh | Điều nó cho biết | Điều không thể tự kết luận |
|---|---|---|---|
| Connect timeout | Client khi thiết lập kết nối | Không thiết lập được kết nối trong giới hạn | Server có nhận request hay không trong một số kiến trúc có proxy/tái sử dụng kết nối |
| Request/write timeout | Client khi gửi request | Việc gửi request không hoàn tất trong giới hạn | Server chắc chắn chưa nhận một phần hoặc toàn bộ request |
| Client read/response timeout | Client khi chờ phản hồi | Client chưa nhận response đúng hạn | Server đã dừng hay công việc đã thất bại |
| Proxy/gateway timeout | Proxy chờ upstream | Proxy không nhận response upstream kịp thời | Upstream đã hủy hoặc rollback công việc |
| Server processing timeout | Server hoặc framework | Server áp dụng giới hạn thời gian xử lý | Side effect trước timeout đã được rollback hay chưa |
| Dependency timeout | Server khi gọi thành phần phụ thuộc | Một lời gọi downstream không hoàn tất đúng hạn | Operation tổng thể chắc chắn thất bại |
| Job/queue deadline | Worker hoặc bộ điều phối | Công việc vượt thời hạn xử lý được định nghĩa | Message chưa được xử lý, đã commit hay đang retry |

Tên và ngữ nghĩa cụ thể phụ thuộc thư viện, giao thức và cấu hình. Khi điều tra, ghi vị trí phát sinh timeout thay vì chỉ lưu một nhãn chung `TIMEOUT`.

### 1.3. HTTP response không xác nhận trạng thái upstream

Một gateway có thể trả `504 Gateway Timeout` khi không nhận được phản hồi kịp thời từ upstream. Điều này không chứng minh upstream đã dừng. Tương tự, client có thể tự ném timeout exception mà không nhận bất kỳ HTTP status nào.

`202 Accepted` thường biểu thị server đã chấp nhận công việc để xử lý, không phải công việc đã hoàn tất. Nếu API dùng mô hình bất đồng bộ, cần trả operation ID và cung cấp cách tra cứu trạng thái cuối.

Không nên suy ra trạng thái nghiệp vụ chỉ từ mã HTTP của lớp trung gian. Cần đối chiếu response với trạng thái operation và dữ liệu đã commit.

## 2. Phân biệt request attempt và logical operation

Một logical operation là ý định nghiệp vụ duy nhất, ví dụ “tạo đơn hàng X”. Một request attempt là một lần client hoặc service cố gắng thực hiện operation đó. Retry, reconnect hoặc redelivery có thể tạo nhiều attempt cho cùng một operation.

```mermaid
flowchart TD
    O[Logical operation: tạo một đơn hàng] --> A1[Attempt 1]
    A1 --> T[Client timeout]
    O --> A2[Attempt 2 với cùng idempotency key]
    A2 --> S[Server tra cứu trạng thái operation]
    S --> R[Trả lại kết quả đã lưu hoặc trạng thái đang chạy]
```

Nếu đếm từng attempt như một operation, số liệu throughput và tỷ lệ thành công sẽ sai. Mọi attempt của cùng một ý định cần tham chiếu đến một operation ID ổn định.

### 2.1. Các định danh cần có

| Định danh | Vai trò |
|---|---|
| `operation_id` | Định danh logical operation xuyên suốt vòng đời nghiệp vụ |
| `idempotency_key` | Khóa để nhận diện các lần gửi lại cùng ý định trong phạm vi API đã định nghĩa |
| `attempt_id` | Định danh riêng cho từng lần gọi hoặc retry |
| `request_id` | Định danh request tại một hop hoặc một service |
| `trace_id` | Liên kết các span của một luồng xử lý phân tán |
| `correlation_id` | Liên kết log/event liên quan đến cùng operation hoặc workflow |

Không nhất thiết các hệ thống phải dùng sáu giá trị khác nhau, nhưng phải xác định rõ ý nghĩa và phạm vi duy nhất của từng ID. Trace ID có thể thay đổi khi retry tạo trace mới; operation ID vẫn cần ổn định qua các attempt.

### 2.2. Phạm vi idempotency key

Idempotency key thường cần được giới hạn theo tenant hoặc principal, operation type và endpoint. Server nên lưu dấu vết của key cùng fingerprint của request. Nếu cùng key được dùng lại với payload khác, cần từ chối hoặc xử lý theo hợp đồng rõ ràng thay vì âm thầm trả kết quả của một request khác.

Thời gian lưu idempotency record phải dài hơn cửa sổ retry và tra cứu kết quả mà client được phép sử dụng. Nếu record hết hạn quá sớm, một retry muộn có thể tạo side effect lần nữa.

Idempotency key không thay thế xác thực và phân quyền. Client phải có quyền truy cập operation trước khi tra cứu hoặc nhận lại kết quả.

## 3. Mô hình trạng thái công việc phía server

Server cần lưu trạng thái nghiệp vụ độc lập với kết nối HTTP/RPC đang mở. Một mô hình đơn giản có thể gồm:

| Trạng thái | Ý nghĩa |
|---|---|
| `RECEIVED` | Server đã nhận và xác định operation |
| `ACCEPTED` | Operation đã được chấp nhận để xử lý |
| `RUNNING` | Công việc đang được thực thi |
| `COMMITTING` | Đang thực hiện điểm commit hoặc bước ghi kết quả cuối |
| `SUCCEEDED` | Công việc đã hoàn tất đúng theo hợp đồng nghiệp vụ |
| `FAILED` | Công việc kết thúc với lỗi cuối cùng đã xác định |
| `CANCEL_REQUESTED` | Có yêu cầu hủy nhưng chưa xác nhận đã dừng |
| `CANCELLED` | Công việc đã dừng và không tạo thêm side effect theo định nghĩa |

`UNKNOWN` thường là cách phân loại của phía quan sát khi chưa lấy được trạng thái có thẩm quyền, không nhất thiết là trạng thái terminal mà server lưu. Không được đổi một operation thành `FAILED` chỉ vì client timeout nếu server chưa xác định kết quả.

### 3.1. Chuyển trạng thái phải có quy tắc

Một operation không nên chuyển tùy ý giữa các trạng thái. Ví dụ:

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> ACCEPTED
    ACCEPTED --> RUNNING
    RUNNING --> COMMITTING
    COMMITTING --> SUCCEEDED
    RUNNING --> FAILED
    ACCEPTED --> FAILED
    RECEIVED --> CANCELLED
    ACCEPTED --> CANCEL_REQUESTED
    RUNNING --> CANCEL_REQUESTED
    CANCEL_REQUESTED --> CANCELLED
    CANCEL_REQUESTED --> SUCCEEDED
    CANCEL_REQUESTED --> FAILED
```

Các chuyển trạng thái từ `CANCEL_REQUESTED` sang `SUCCEEDED` hoặc `FAILED` phản ánh race condition: yêu cầu hủy đến trong khi công việc đã tiến gần điểm commit hoặc lỗi cuối đã xảy ra. Trạng thái cuối phải phản ánh kết quả thực tế, không chỉ việc client đã yêu cầu hủy.

Không cho phép chuyển `SUCCEEDED` về `CANCELLED` chỉ vì client gửi cancel muộn. Nếu nghiệp vụ cần hoàn tác một kết quả đã commit, đó là một operation bù trừ riêng, có ID và audit trail riêng.

### 3.2. Lưu trạng thái bền vững

Nếu trạng thái operation chỉ nằm trong bộ nhớ của process, server restart có thể làm mất khả năng tra cứu. Với công việc có side effect quan trọng, nên lưu trạng thái và tham chiếu kết quả ở kho bền vững phù hợp.

Các trường hữu ích:

- Operation ID, idempotency key và request fingerprint.
- Tenant/principal và loại operation.
- Trạng thái hiện tại, version hoặc sequence của trạng thái.
- Thời điểm nhận, bắt đầu, commit và hoàn tất.
- Deadline, cancellation request và kết quả cuối.
- Tham chiếu transaction, record hoặc message liên quan.
- Lỗi cuối đã chuẩn hóa và thông tin retry được phép.

Việc cập nhật trạng thái cần có tính nguyên tử hoặc cơ chế kiểm soát cạnh tranh. Hai worker không được cùng ghi đè trạng thái cuối theo thứ tự tùy ý.

## 4. Đối chiếu trạng thái qua API

Với operation có thể kéo dài hoặc có nguy cơ mất response, client cần một cách tra cứu trạng thái độc lập với request ban đầu.

### 4.1. Mẫu API đồng bộ có operation ID

Client gửi một operation ID hoặc idempotency key ổn định. Server trả kết quả cuối nếu đã có, trả trạng thái đang chạy nếu chưa xong, hoặc tạo operation mới nếu đây là lần đầu và request hợp lệ.

Ví dụ:

```http
POST /orders
Idempotency-Key: order-intent-8f31
X-Operation-ID: op-order-8f31
Content-Type: application/json

{"cart_id":"cart-test-42"}
```

Nếu client timeout, client có thể tra cứu:

```http
GET /operations/op-order-8f31
```

Response trạng thái minh họa:

```json
{
  "operation_id": "op-order-8f31",
  "status": "RUNNING",
  "accepted_at": "2026-12-10T03:00:00Z",
  "last_updated_at": "2026-12-10T03:00:02Z",
  "result": null
}
```

Khi hoàn tất, cùng operation ID trả trạng thái cuối và tham chiếu kết quả. Client không tạo operation mới chỉ vì lần POST đầu tiên timeout.

### 4.2. Mẫu API bất đồng bộ

Với công việc dài, API có thể trả `202 Accepted` cùng operation ID và URL tra cứu:

```http
HTTP/1.1 202 Accepted
Location: /operations/op-report-17
Retry-After: 2
Content-Type: application/json

{"operation_id":"op-report-17","status":"ACCEPTED"}
```

Client poll theo khoảng thời gian có backoff hoặc nhận callback/event nếu hệ thống hỗ trợ. Việc nhận `202` chỉ chứng minh công việc đã được chấp nhận; client vẫn cần chờ `SUCCEEDED`, `FAILED` hoặc `CANCELLED`.

### 4.3. Tra cứu trạng thái phải có tính nhất quán phù hợp

Nếu operation vừa commit ở primary database nhưng status endpoint đọc từ replica bị trễ, client có thể thấy `RUNNING` dù kết quả đã thành công. Đây không nhất thiết là lỗi nghiệp vụ, nhưng API cần xác định độ trễ trạng thái và cách xử lý.

Với trạng thái cuối quan trọng, đọc từ nguồn có thẩm quyền hoặc dùng cơ chế version/sequence để tránh trạng thái cũ ghi đè trạng thái mới. Nếu chỉ có eventual consistency, trả timestamp/version và hướng dẫn retry tra cứu thay vì yêu cầu client tạo operation mới.

## 5. Client timeout, server deadline và cancellation

Timeout, deadline và cancellation có liên quan nhưng khác nhau:

- **Timeout:** giới hạn thời gian chờ hoặc thực thi ở một thành phần.
- **Deadline:** thời điểm tuyệt đối mà operation không còn được phép tiếp tục theo chính sách.
- **Cancellation:** tín hiệu yêu cầu dừng công việc đang thực hiện.

Một client timeout không tự động trở thành server cancellation. Muốn dừng công việc, tín hiệu hủy phải được truyền đến nơi xử lý và được code phía server thực thi tại các điểm an toàn.

### 5.1. Truyền deadline qua các tầng

Giả sử client có deadline tổng 3 giây. Request đi qua gateway, Order Service, Inventory Service và database. Không nên để mỗi tầng tự đặt timeout 3 giây, vì tổng thời gian có thể vượt xa deadline của client.

Thay vào đó, truyền deadline hoặc ngân sách thời gian còn lại. Mỗi lời gọi downstream dùng giới hạn nhỏ hơn hoặc bằng phần ngân sách còn lại, chừa thời gian cho xử lý và trả response ở tầng trên.

Ví dụ minh họa:

| Chặng | Ngân sách tối đa dự kiến |
|---|---:|
| Gateway và xác thực | 200 ms |
| Order Service xử lý nội bộ | 300 ms |
| Inventory dependency | 900 ms |
| Database commit | 700 ms |
| Trả response và dự phòng | 400 ms |
| Tổng | 2.500 ms |

Phần còn lại của deadline 3 giây là biên dự phòng cho biến động và overhead. Các con số phải dựa trên latency thực tế và SLO của hệ thống.

Khi chuyển qua nhiều máy, tránh so sánh deadline tuyệt đối nếu đồng hồ lệch đáng kể. Giao thức/framework có thể truyền timeout còn lại hoặc deadline theo cơ chế riêng; cần hiểu semantics của nền tảng.

### 5.2. Cancellation propagation

Nếu client hủy request, framework có thể phát cancellation signal. Server cần chủ động kiểm tra signal và truyền nó đến dependency hoặc worker có hỗ trợ.

Các điểm cần chú ý:

- HTTP connection đóng không phải lúc nào cũng được server nhận ra ngay.
- Proxy có thể giữ upstream connection sau khi client đã ngắt.
- Một thư viện client có thể dừng chờ nhưng không gửi tín hiệu hủy đến server.
- Công việc đã đưa vào queue có thể tiếp tục chạy dù request HTTP kết thúc.
- Database query hoặc external API call có thể không hỗ trợ hủy ngay lập tức.

Với công việc bất đồng bộ đã được chấp nhận, cancellation thường cần API riêng, ví dụ `POST /operations/{id}/cancel`, thay vì phụ thuộc vào việc đóng kết nối ban đầu.

### 5.3. Hủy tại điểm an toàn

Server nên kiểm tra cancellation ở các ranh giới có thể dừng mà không làm hỏng invariant:

- Trước khi bắt đầu một bước có chi phí lớn.
- Giữa các batch hoặc item độc lập.
- Trước khi ghi side effect không thể hoàn tác.
- Trước khi bắt đầu transaction commit.
- Sau khi gọi dependency, nếu kết quả vẫn chưa được commit.

Nếu transaction đã commit, cancellation đến muộn không thể biến kết quả thành chưa xảy ra. Server phải trả trạng thái thành công hoặc dùng một operation bù trừ nếu nghiệp vụ yêu cầu.

### 5.4. Deadline không đồng nghĩa rollback

Server có thể dừng chờ dependency khi deadline hết, nhưng side effect trước đó có thể đã commit. Rollback chỉ xảy ra khi transaction và hệ thống hỗ trợ rollback cho đúng phạm vi. Với nhiều service hoặc message queue, không có một transaction phân tán tự động bao phủ mọi side effect.

Do đó, khi timeout xảy ra gần điểm commit, cần kiểm tra trạng thái dữ liệu thay vì suy đoán từ exception.

## 6. Xử lý retry khi kết quả lần gọi trước chưa rõ

Retry có thể cải thiện khả năng hoàn tất khi lỗi tạm thời, nhưng retry không kiểm soát có thể tạo tải khuếch đại và side effect trùng.

### 6.1. Không retry mù sau timeout

Khi client timeout, kết quả có thể là:

1. Request chưa đến server.
2. Server nhận nhưng chưa bắt đầu.
3. Server đang xử lý.
4. Server đã thất bại trước commit.
5. Server đã commit nhưng response bị mất.
6. Server đã hoàn tất nhưng status endpoint chưa cập nhật hoặc replica đọc bị trễ.

Các trường hợp này cần hành vi khác nhau. Nếu client không biết kết quả, trước tiên nên tra cứu operation bằng ID ổn định hoặc gửi lại cùng idempotency key theo hợp đồng API.

### 6.2. Quy tắc retry an toàn

- Dùng cùng idempotency key cho các attempt của cùng logical operation.
- Giới hạn số lần retry và tổng thời gian retry.
- Dùng exponential backoff và jitter để tránh retry đồng bộ.
- Chỉ retry lỗi có khả năng phục hồi theo chính sách.
- Không retry validation error hoặc lỗi quyền truy cập như thể đó là lỗi mạng tạm thời.
- Kiểm tra operation status trước khi tạo operation mới khi kết quả cũ chưa rõ.
- Ghi riêng attempt count và logical operation count.

### 6.3. Xử lý cùng key nhưng request khác nội dung

Nếu client gửi lại cùng idempotency key nhưng payload khác, server cần phát hiện request fingerprint không khớp. Có thể trả lỗi conflict theo hợp đồng và không thực hiện side effect mới.

Nếu key đã tồn tại và operation đang chạy, server có thể trả trạng thái hiện tại hoặc kết quả đã lưu. Không nên bắt đầu một worker thứ hai chỉ vì client gửi lại cùng key.

### 6.4. Cửa sổ lưu idempotency

Thời gian giữ key cần bao phủ thời gian client có thể retry, thời gian operation chạy, thời gian tra cứu sau timeout và các lần redelivery có thể xảy ra. Với operation có thể kéo dài, trạng thái cuối và key có thể cần được lưu lâu hơn dữ liệu cache thông thường.

Nếu cần xóa idempotency record, chỉ làm khi operation đã ở trạng thái cuối và thời hạn retry/tra cứu đã hết theo hợp đồng. Chính sách retention phải cân bằng giữa chống trùng, dung lượng và yêu cầu dữ liệu.

## 7. Ranh giới commit và kết quả không xác định

Điểm commit là ranh giới mà sau đó side effect nghiệp vụ được xem là đã có hiệu lực theo hợp đồng. Client timeout trước hoặc sau ranh giới này có ý nghĩa rất khác.

### 7.1. Timeout trước commit

Nếu server xác nhận operation chưa commit và đã dừng an toàn, trạng thái có thể là `FAILED` hoặc `CANCELLED` tùy nguyên nhân. Client có thể thử lại nếu chính sách cho phép và cùng operation được bảo vệ bằng idempotency.

### 7.2. Timeout sau commit

Nếu dữ liệu đã commit nhưng response không đến client, server phải giữ trạng thái `SUCCEEDED` và cho phép client tra cứu kết quả. Không rollback chỉ để làm cho client timeout có vẻ như thất bại.

### 7.3. Timeout trong lúc commit

Đây là trường hợp khó: client hoặc service không biết transaction đã commit hay chưa. Cần truy vấn trạng thái bằng transaction ID, operation ID hoặc khóa nghiệp vụ tại nguồn dữ liệu chuẩn.

Nếu database hỗ trợ transaction status hoặc commit record, dùng bằng chứng đó. Nếu kết quả vẫn chưa xác định, giữ trạng thái `UNKNOWN` ở lớp điều phối cho đến khi có thể đối soát. Không gửi một giao dịch mới với ID khác chỉ để “thử lại”.

### 7.4. Nhiều side effect qua nhiều service

Một operation có thể ghi database rồi phát event, hoặc gọi nhiều dependency. Nếu một bước thành công và bước tiếp theo timeout, operation có thể ở trạng thái một phần.

Các mẫu thiết kế thường dùng:

- Transactional outbox để liên kết commit dữ liệu và ghi nhận event cần publish.
- Idempotent consumer để message redelivery không tạo side effect lặp.
- Saga/compensation để xử lý các bước phân tán có thể cần bù trừ.
- Operation state machine để theo dõi tiến độ và kết quả cuối.

Không giả định một transaction ACID cục bộ bao phủ mọi service và message broker.

## 8. Ví dụ thực tế: client timeout khi tạo đơn hàng

Giả sử client gửi yêu cầu tạo đơn. Order Service giữ tồn kho, ghi đơn vào database rồi phát `OrderCreated` để các consumer cập nhật hệ thống kho và thông báo.

### 8.1. Trình tự có thể xảy ra

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as Gateway
    participant O as Order Service
    participant D as Order DB
    participant B as Broker
    C->>G: POST /orders + idempotency key
    G->>O: Forward request + operation ID
    O->>D: Tạo operation và đơn hàng
    D-->>O: Commit thành công
    O->>B: Publish OrderCreated/outbox
    Note over C,G: Client hết thời gian chờ trước khi nhận response
    G--xC: Response không đến client
    B-->>O: Publish được xác nhận
    C->>G: GET /operations/{operation_id}
    G->>O: Tra cứu trạng thái
    O->>D: Đọc trạng thái operation
    D-->>O: SUCCEEDED + order reference
    O-->>G: Trả trạng thái cuối
    G-->>C: SUCCEEDED + order ID
```

Client timeout không làm đơn hàng biến mất. Lần tra cứu sau trả lại kết quả đã commit và không tạo đơn mới.

### 8.2. Hành vi đúng của client

1. Tạo operation ID/idempotency key cho ý định tạo đơn.
2. Gửi request và lưu key trước khi chờ response.
3. Nếu nhận kết quả cuối, hiển thị theo trạng thái đó.
4. Nếu timeout, đánh dấu kết quả tạm thời là chưa xác định.
5. Tra cứu operation bằng cùng ID hoặc gửi lại cùng key theo hợp đồng.
6. Chỉ cho phép tạo ý định mới khi người dùng thực sự bắt đầu một operation mới.

Không nên hiển thị “đơn hàng chắc chắn thất bại” chỉ vì client timeout. Có thể hiển thị trạng thái đang xác minh hoặc đang xử lý nếu sản phẩm hỗ trợ.

### 8.3. Hành vi đúng của server

- Lưu operation ID và idempotency key trước hoặc cùng ranh giới tiếp nhận phù hợp.
- Khi nhận key đã tồn tại, trả trạng thái hiện tại hoặc kết quả đã lưu.
- Chỉ tạo một side effect cho một logical operation.
- Ghi trạng thái cuối sau khi commit và các điều kiện nghiệp vụ bắt buộc đã đạt.
- Cho phép tra cứu operation bằng API có xác thực.
- Giữ lại bằng chứng để đối soát nếu response bị mất.

## 9. Thiết kế kiểm thử reliability cho timeout và trạng thái server

Không chỉ kiểm tra client có timeout hay không. Cần kiểm chứng trạng thái operation ở server, dữ liệu cuối, retry và khả năng tra cứu.

### 9.1. Ma trận kịch bản

| Kịch bản | Fault/điều kiện | Kết quả cần xác minh |
|---|---|---|
| Request chưa đến server | Chặn kết nối trước khi request được tiếp nhận | Không có operation/side effect; retry cùng key được xử lý đúng |
| Server đang xử lý | Tăng latency dependency đến khi client timeout | Server state vẫn được theo dõi; cancellation/deadline hoạt động theo thiết kế |
| Response bị mất sau commit | Cho phép commit rồi làm mất response trên đường về | Operation vẫn `SUCCEEDED`; retry không tạo dữ liệu trùng |
| Proxy timeout | Gateway timeout trước upstream | Xác minh upstream tiếp tục hay dừng theo chính sách thực tế |
| Client cancel trước commit | Gửi cancellation khi server đang ở bước có thể hủy | Operation chuyển `CANCELLED` nếu dừng an toàn |
| Cancel gần commit | Gửi cancellation khi transaction đang commit | Kết quả cuối phản ánh commit thực tế, không báo hủy sai |
| Server restart | Restart sau khi operation được chấp nhận | Trạng thái bền vững và worker recovery không tạo side effect trùng |
| Queue redelivery | Consumer xử lý nhưng ack bị mất | Idempotency ngăn xử lý nghiệp vụ lặp |
| Status store chậm | Làm chậm nguồn tra cứu trạng thái | Client không tạo operation mới chỉ vì status query chậm |
| Retry đồng thời | Nhiều attempt dùng cùng key | Chỉ một logical operation được thực hiện |

### 9.2. Ví dụ kiểm thử response loss sau commit

Giả thuyết: nếu server đã commit operation nhưng response bị mất, client có thể tra cứu kết quả và retry cùng idempotency key mà không tạo side effect thứ hai.

Các bước:

1. Tạo một operation ID và idempotency key duy nhất cho dữ liệu thử.
2. Gửi request đến server trong môi trường cô lập.
3. Chờ telemetry hoặc test hook xác nhận transaction đã commit.
4. Làm mất response trên đường về client hoặc áp dụng timeout ở proxy.
5. Xác nhận client nhận timeout nhưng server vẫn có operation record.
6. Tra cứu trạng thái bằng operation ID.
7. Gửi lại request với cùng idempotency key.
8. Xác minh server trả lại kết quả hiện có và không tạo bản ghi/side effect thứ hai.
9. Đối soát database, event và consumer downstream.

Tiêu chí đạt: operation cuối cùng có một kết quả nghiệp vụ hợp lệ; client có thể xác định kết quả; số side effect không vượt một; trạng thái và timestamp nhất quán với bằng chứng commit.

### 9.3. Ví dụ kiểm thử cancellation trước commit

1. Bắt đầu operation trong môi trường test.
2. Dừng có kiểm soát tại một bước trước commit.
3. Gửi cancellation qua cơ chế đã định nghĩa.
4. Xác minh tín hiệu hủy đến server và các dependency có hỗ trợ.
5. Kiểm tra operation chuyển sang `CANCELLED` sau khi worker thực sự dừng.
6. Đối soát để bảo đảm không có side effect chưa được phép.
7. Kiểm tra tài nguyên được giải phóng và operation không tiếp tục chạy nền.

Không coi client socket đóng là bằng chứng cancellation đã hoàn tất. Cần kiểm tra trạng thái phía server và dữ liệu.

## 10. Telemetry và bằng chứng cần thu thập

Để đối chiếu hai phía, cần một timeline có thể nối client attempt, server operation và các dependency.

### 10.1. Timestamp quan trọng

- `client_request_started_at`
- `server_request_received_at`
- `operation_accepted_at`
- `server_processing_started_at`
- `client_timeout_at`
- `cancellation_requested_at`
- `cancellation_observed_at`
- `commit_started_at`
- `commit_completed_at`
- `operation_completed_at`
- `response_sent_at`
- `client_response_received_at`

Không phải hệ thống nào cũng có đủ mọi mốc. Hãy ghi rõ nguồn đo và đồng bộ thời gian. Dùng monotonic clock để đo duration trong cùng process; dùng timestamp wall-clock đã đồng bộ để đối chiếu giữa các máy.

### 10.2. Metric

Theo dõi ít nhất:

- Client timeout rate theo endpoint và loại timeout.
- Server operation completion rate và goodput.
- Số operation đang chạy sau khi client đã timeout.
- Số operation hoàn tất sau client timeout.
- Số operation ở trạng thái unknown và tuổi của chúng.
- Cancellation request, cancellation success và cancellation latency.
- Retry attempts trên mỗi logical operation.
- Duplicate operation/side effect và idempotency conflict.
- In-flight work, queue depth, worker utilization và dependency latency.
- Khoảng cách giữa commit time, operation completion và response time.

Một chỉ số hữu ích là tỷ lệ công việc tiếp tục chạy sau khi client đã timeout. Chỉ số này không nhất thiết phải bằng 0: một số operation được thiết kế để tiếp tục bất đồng bộ. Điều cần đánh giá là công việc đó có chủ đích, có giới hạn tài nguyên và có thể tra cứu hay không.

### 10.3. Log và trace

Log nên chứa operation ID, attempt ID, request ID, trace ID, trạng thái trước/sau, timeout source và cancellation event. Trace nên thể hiện span của dependency và khoảng thời gian xử lý server ngay cả khi client không nhận được response.

Với async worker, truyền operation ID và trace context qua message header. Nếu trace mới được tạo ở consumer, vẫn phải có correlation ID để nối với operation gốc.

### 10.4. Bằng chứng dữ liệu

Đối soát nguồn dữ liệu chuẩn bằng operation ID/idempotency key:

- Có bản ghi đã commit hay không?
- Có nhiều bản ghi cho cùng một ý định không?
- Message/event tương ứng đã được publish và consume chưa?
- Trạng thái operation có khớp transaction và side effect không?
- Có công việc nào còn chạy sau khi đã báo `CANCELLED` không?

Không dựa duy nhất vào log ứng dụng nếu database hoặc hệ thống downstream là nguồn có thẩm quyền cho trạng thái commit.

## 11. Đánh giá timeout theo SLI/SLO và goodput

Timeout rate là một SLI hữu ích nhưng không đủ để đánh giá kết quả nghiệp vụ. Một client timeout có thể đi cùng operation thành công phía server; ngược lại, client nhận response thành công nhanh nhưng công việc bất đồng bộ chưa hoàn tất.

Nên xem cùng lúc:

- **Client-perceived availability:** client có nhận được kết quả trong giới hạn hay không.
- **Operation success:** logical operation có hoàn tất đúng nghiệp vụ hay không.
- **Goodput:** số operation hợp lệ hoàn tất đúng hạn trong một đơn vị thời gian.
- **Latency:** thời gian client chờ, thời gian server xử lý và thời gian hoàn tất đầu-cuối.
- **Cancellation effectiveness:** công việc có thực sự dừng khi cancellation được chấp nhận hay không.
- **Correctness/consistency:** dữ liệu có thiếu, trùng hoặc sai trạng thái sau retry/timeout không.

Không loại bỏ client timeout khỏi SLI chỉ vì server cuối cùng đã hoàn tất. Nếu người dùng cần kết quả trong deadline, việc client không nhận được kết quả đúng hạn vẫn là trải nghiệm thất bại. Đồng thời, không đánh dấu operation thất bại trong báo cáo server nếu dữ liệu cho thấy nó đã commit thành công. Hai góc nhìn cần được báo cáo riêng và liên kết bằng operation ID.

## 12. Điều kiện an toàn và phục hồi sau kiểm thử

Kịch bản timeout/cancellation có thể để lại operation chạy nền hoặc trạng thái chưa xác định. Trước khi kết thúc run:

1. Dừng tạo operation mới và dừng fault injection.
2. Xác định operation đang chạy, `CANCEL_REQUESTED` hoặc `UNKNOWN`.
3. Tra cứu trạng thái tại nguồn có thẩm quyền và chờ trong giới hạn đã định.
4. Hủy công việc còn chạy nếu chính sách cho phép và có thể làm an toàn.
5. Đối soát operation ID, transaction, message và side effect.
6. Xác nhận không có operation bị báo `CANCELLED` nhưng vẫn tạo side effect sau đó.
7. Theo dõi worker, queue, connection và resource utilization trở lại baseline.
8. Lưu timeline, trace, log, trạng thái cuối và kết quả đối soát.

Nếu operation vẫn chưa xác định được kết quả, ghi nhận ngoại lệ và owner xử lý; không xóa dữ liệu hoặc idempotency record cần cho điều tra. Với hệ thống phục hồi sau sự cố, có thể cần đo thêm RTO/RPO theo mốc chức năng và dữ liệu đã thống nhất.

## 13. Mẫu ghi nhận một operation bị timeout

```yaml
experiment_id: REL-TIMEOUT-001
run_id: RUN-20261210-008
operation:
  operation_id: op-order-8f31
  idempotency_key_ref: key-order-8f31
  operation_type: create_order
  request_fingerprint: sha256:example
attempts:
  - attempt_id: attempt-1
    client_started_at: "2026-12-10T03:00:00Z"
    client_timeout_at: "2026-12-10T03:00:02Z"
    outcome: CLIENT_TIMEOUT
server:
  accepted_at: "2026-12-10T03:00:00.120Z"
  state_at_client_timeout: COMMITTING
  commit_completed_at: "2026-12-10T03:00:02.180Z"
  final_state: SUCCEEDED
  result_ref: order-test-00042
reconciliation:
  duplicate_side_effects: 0
  data_integrity: PASS
  status_query_matches_commit: true
```

Các ID và timestamp trên chỉ minh họa. Trong thực tế, lưu timezone, độ lệch đồng hồ, nguồn timestamp và tham chiếu bằng chứng commit. Không đưa secret hoặc dữ liệu cá nhân vào hồ sơ.

## 14. Những sai lầm thường gặp

- **Coi client timeout là server failure:** bỏ qua khả năng server vẫn đang chạy hoặc đã commit.
- **Retry bằng operation ID mới:** có thể tạo side effect trùng.
- **Đếm attempt thay cho logical operation:** làm sai throughput và goodput.
- **Cho rằng đóng TCP connection sẽ hủy công việc:** server hoặc proxy có thể tiếp tục xử lý.
- **Đặt timeout độc lập ở mọi tầng:** tổng thời gian xử lý vượt deadline đầu-cuối.
- **Không có API tra cứu trạng thái:** client không thể phân biệt đang chạy, thành công hay thất bại.
- **Chỉ lưu trạng thái trong memory:** server restart làm mất khả năng đối chiếu.
- **Đánh dấu cancelled ngay khi nhận yêu cầu hủy:** công việc có thể đã commit hoặc chưa dừng.
- **Rollback sau timeout mà không kiểm tra commit:** có thể làm dữ liệu sai hoặc tạo compensation không cần thiết.
- **Không phân biệt accepted với completed:** nhầm `202 Accepted` là công việc đã hoàn tất.
- **Không ghi attempt ID và operation ID:** không nối được client, server và worker.
- **Chỉ dựa vào log client:** không có bằng chứng về trạng thái dữ liệu phía server.

## 15. Checklist hoàn thành

- [ ] Đã phân biệt timeout ở client, proxy, server và dependency.
- [ ] Đã định nghĩa logical operation riêng với request attempt.
- [ ] Đã có operation ID/idempotency key ổn định qua retry.
- [ ] Đã định nghĩa trạng thái server và các chuyển trạng thái hợp lệ.
- [ ] Trạng thái operation quan trọng được lưu bền vững.
- [ ] Client có cách tra cứu trạng thái sau timeout.
- [ ] Deadline được truyền qua các tầng theo ngân sách đầu-cuối.
- [ ] Cancellation được truyền và kiểm tra tại điểm an toàn.
- [ ] Retry có giới hạn, backoff/jitter và không tạo side effect trùng.
- [ ] Đã kiểm thử timeout trước commit, sau commit và trong lúc commit.
- [ ] Đã kiểm thử response loss, proxy timeout, server restart và cancellation race.
- [ ] Metric/log/trace liên kết được client attempt với operation và commit.
- [ ] Đã đối soát dữ liệu, message, duplicate và operation unknown.
- [ ] Đã xác minh công việc nền, backlog và tài nguyên trở lại trạng thái mong đợi.

Client timeout mô tả việc client không nhận được kết quả đúng hạn; trạng thái operation phía server mới cho biết công việc đã được tiếp nhận, đang chạy, đã commit hay đã thất bại. Khi hai góc nhìn được liên kết bằng operation ID, idempotency và bằng chứng commit, hệ thống có thể xử lý retry an toàn, tránh giao dịch trùng và giúp người dùng xác định kết quả ngay cả khi kết nối bị gián đoạn.
