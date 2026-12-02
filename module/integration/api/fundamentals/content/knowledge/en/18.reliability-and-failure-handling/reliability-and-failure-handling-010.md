# Hủy tác vụ, ngắt kết nối và kết quả xử lý còn tiếp diễn phía máy chủ

## 1. Khi người gọi đã rời đi nhưng công việc vẫn có thể chạy

Giả sử hệ thống bán hàng A gửi yêu cầu tạo đơn sang hệ thống B. A đặt thời gian chờ phản hồi là 5 giây:

~~~http
POST /v1/orders HTTP/1.1
Host: orders.example.net
Authorization: Bearer <access-token>
Idempotency-Key: create-order-781
Content-Type: application/json
Accept: application/json

{
  "externalOrderId": "partner-a-781",
  "items": [
    { "sku": "SKU-501", "quantity": 2 }
  ]
}
~~~

Sau 5 giây, thư viện HTTP của A báo **read timeout**. Người vận hành nhìn thấy “request thất bại”. Nhưng phía B có thể đã:

1. Nhận và xác thực đầy đủ request.
2. Kiểm tra quyền và dữ liệu.
3. Ghi đơn vào database thành công.
4. Phát sự kiện tạo đơn sang hàng đợi.
5. Đang chuẩn bị gửi response thì kết nối đã bị cắt.

Nếu A lập tức gửi lại một POST với **ý định mới**, hệ thống có thể tạo hai đơn. Nếu người dùng bấm **Hủy**, B có thể đã chuyển sang bước không thể đảo lại như gửi yêu cầu thanh toán hoặc phát lệnh kho.

**Một request không nhận được response không chứng minh server chưa xử lý; ngắt kết nối không phải cơ chế hủy giao dịch.** Đây là nền tảng của bài học.

Trong module **INTEGRATION_API_FUNDAMENTALS**, API được xem là **hợp đồng giao tiếp giữa các hệ thống**, bao gồm request–response, trạng thái, lỗi, bảo mật, độ tin cậy và sự tương thích. Với chương **“Độ tin cậy và hành vi khi có sự cố”**, hợp đồng phải làm rõ các điều thường bị bỏ qua:

- Client có quyền dừng **chờ** response hay gửi yêu cầu **hủy nghiệp vụ**?
- Server có phát hiện và tôn trọng tín hiệu hủy không?
- Thao tác đã **commit** hoặc đẩy vào queue chưa?
- Khi response thất lạc, client có thể **tra cứu kết quả** bằng cách nào?
- Nếu lệnh hủy đến đúng lúc tác vụ hoàn thành, **trạng thái nào là sự thật cuối cùng**?

### Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt **abort HTTP request**, **cancel execution**, **cancel business operation**, **rollback** và **compensation**.
2. Giải thích vì sao client timeout, đóng tab hoặc HTTP/2 stream reset không đảm bảo server dừng việc.
3. Thiết kế **deadline**, propagation tín hiệu hủy và quản lý tài nguyên đang chạy.
4. Mô hình hóa kết quả **UNKNOWN** khi kết nối hỏng sau thao tác có tác dụng phụ.
5. Thiết kế hợp đồng job với **202 Accepted**, status endpoint, cancel endpoint và idempotency.
6. Xử lý tranh chấp giữa **CANCEL_REQUESTED**, **SUCCEEDED**, **FAILED** và **CANCELLED**.
7. Xây retry, tra cứu, kiểm thử và quan sát có thể vận hành an toàn.

## 2. Năm khái niệm thường bị nhầm thành một hành động “Cancel”

| Khái niệm | Điều xảy ra | Điều **không** được tự kết luận |
| --- | --- | --- |
| **Abort ở client** | Client dừng chờ/gửi/đọc một HTTP exchange | Server đã rollback hoặc dừng tác vụ |
| **Client disconnect** | Kết nối/stream bị đóng hoặc mất; có thể do mạng, proxy, ứng dụng | Có một HTTP response lỗi chắc chắn đến client |
| **Cancel execution** | Thành phần server/worker được yêu cầu ngừng công việc còn có thể ngừng | Mọi side effect đã hoàn tác |
| **Cancel business operation** | Hợp đồng nghiệp vụ tiếp nhận yêu cầu hủy đơn, job, giữ hàng... | Hủy đã thành công hoặc tiền đã được hoàn |
| **Rollback/compensation** | Rollback transaction chưa commit, hoặc thực hiện thao tác nghiệp vụ bù trừ sau commit | Hệ thống đã trở về đúng như trước trong mọi downstream |

Thêm một khái niệm quan trọng:

**Timeout** là việc một thành phần đánh giá rằng **quá thời gian chờ**. Nó không mô tả chính xác server đã hoàn thành hay chưa; kết quả phụ thuộc giai đoạn timeout xảy ra, luồng truyền tải và tác dụng phụ đã được thực hiện.

### 2.1. Ví dụ gần gũi

Một người bấm “Gửi chuyển khoản”, chờ lâu rồi đóng cửa sổ trình duyệt.

- **Đóng cửa sổ**: người dùng không tiếp tục theo dõi response.
- **Lệnh chuyển khoản**: có thể đã được ngân hàng tiếp nhận.
- **Hủy lệnh**: nếu nghiệp vụ cho phép, cần một yêu cầu riêng và có điều kiện.
- **Hoàn tiền**: nếu chuyển khoản đã hoàn tất, có thể cần nghiệp vụ khác; không còn là hủy request HTTP.

Không xem biểu tượng loading biến mất là bằng chứng giao dịch không diễn ra.

### 2.2. Phân biệt chủ thể yêu cầu hủy

- **Người dùng** muốn hủy một nghiệp vụ.
- **Client HTTP** muốn ngừng chờ để giữ UX/deadline.
- **API Gateway** cắt kết nối do timeout hoặc chính sách tải.
- **Server handler** ngừng công việc khi phát hiện hủy.
- **Background worker** nhận một lệnh hủy job.
- **Downstream service** có thể đang làm việc theo request đã nhận trước đó.

Mỗi tầng có quyền hạn và cơ chế riêng. Không có một nút cancel nào tự động đồng bộ tất cả các tầng.

## 3. Hai trục độc lập: request còn kết nối không và operation đã tiến tới đâu?

Một mô hình thực tế là xét **hai trục trạng thái độc lập**:

~~~text
Trục HTTP:
  OPEN -> RESPONSE_RECEIVED
  OPEN -> CLIENT_DISCONNECTED
  OPEN -> CLIENT_TIMED_OUT
  OPEN -> PROXY_TIMED_OUT

Trục nghiệp vụ:
  RECEIVED -> VALIDATING -> PROCESSING -> COMMITTED -> COMPLETED
                                   \-> FAILED
                                   \-> CANCELLATION_REQUESTED
                                   \-> CANCELLED (nếu thực sự hủy được)
~~~

Đường đi cụ thể phụ thuộc kiến trúc, nhưng **một sự kiện ở trục HTTP không tự đổi trục nghiệp vụ**.

| Trạng thái nhìn từ client | Trạng thái thực tế có thể ở server | Kết luận an toàn |
| --- | --- | --- |
| Nhận `201 Created` hợp lệ | Đơn đã được tạo theo contract | Có thể ghi nhận thành công |
| Nhận `202 Accepted` | Công việc được chấp nhận, có thể chưa hoàn tất | Theo dõi trạng thái công việc |
| Nhận `409 Conflict` | Bị từ chối do trạng thái nghiệp vụ, tùy hợp đồng | Xử lý theo error code |
| Read timeout | Chưa nhận, đang xử lý hoặc đã commit | **UNKNOWN OUTCOME** |
| Connection reset | Có thể đứt trước hoặc sau khi server nhận body | Không suy ra rollback |
| User bấm cancel trong UI | HTTP attempt đã ngừng chờ | Chưa chứng minh business cancellation |
| Nhận phản hồi từ cancel endpoint: `202` | Yêu cầu hủy được chấp nhận để xử lý | Tiếp tục kiểm tra job status |

Một response **HTTP 200 cho thao tác “yêu cầu hủy”** cũng chỉ có ý nghĩa theo nội dung hợp đồng của endpoint: nó có thể xác nhận **đã nhận yêu cầu hủy**, không nhất thiết chứng minh **job đã ở trạng thái CANCELLED**.

## 4. Minh họa: commit thành công nhưng response không tới nơi

~~~mermaid
sequenceDiagram
    participant C as Client A
    participant G as Gateway
    participant S as Order Service
    participant D as Database
    C->>G: POST /orders + idempotency key K
    G->>S: Forward request
    S->>D: Validate + transaction tạo đơn
    D-->>S: COMMIT thành công
    Note over S,D: Đơn đã tồn tại trong DB
    C--xG: Client timeout / ngắt kết nối
    S-->>G: Response 201 (có thể không gửi tới C)
    Note over C,S: Client không biết kết quả đã commit
    C->>S: GET theo business ID / operation ID
    S-->>C: Trạng thái đơn đã tồn tại
~~~

Đường truy vấn từ C tới S chỉ là **mô hình logic**; trên thực tế request vẫn có thể đi qua gateway. Điểm quan trọng là **GET/đối soát trạng thái trước khi quyết định retry POST**.

### 4.1. Vì sao client không được gán “FAILED” khi read timeout?

Nếu A cập nhật database của mình thành `FAILED` rồi tạo một ý định mới, trong khi B đã commit, hai hệ thống sẽ bất đồng:

~~~text
A: order sync = FAILED
B: externalOrderId partner-a-781 = CREATED
~~~

Trạng thái thích hợp ở A có thể là **PENDING_VERIFICATION** hoặc **UNKNOWN_OUTCOME**. A cần endpoint tra cứu đáng tin hoặc cơ chế idempotency để xác định liệu ý định trước đã được xử lý.

### 4.2. Ngay cả response lỗi cũng không luôn cho biết side effect

`504 Gateway Timeout` nói rằng gateway không nhận được response upstream kịp thời; backend **có thể đã hoàn thành**. `503 Service Unavailable` có thể do quá tải trước khi xử lý hoặc ở một lớp trung gian, nhưng **không tự là cam kết rollback của mọi hệ thống**.

Hợp đồng và cách xử lý operation mới xác định được mức độ chắc chắn. **Không dùng status code một mình để kết luận về transaction phía sau**.

## 5. HTTP disconnect, cancellation signal và các tầng trung gian

HTTP xử lý trao đổi request/response; việc đóng kết nối không tự định nghĩa một giao dịch nghiệp vụ hủy hoàn toàn.

### 5.1. HTTP/1.1

Trong HTTP/1.1, client có thể đóng kết nối TCP trước khi nhận hết response. Server/proxy có thể phát hiện lỗi ghi hoặc tín hiệu connection close. Nhưng thời điểm phát hiện phụ thuộc triển khai:

- Handler có thể đã đọc toàn bộ request body.
- DB transaction có thể đã commit.
- Handler có thể tiếp tục chạy dù peer đã đóng.
- Proxy có thể vẫn giữ kết nối riêng đến upstream dù client phía ngoài đã rời đi.

**Không giả định một HTTP connection tương ứng chính xác với một backend transaction.**

### 5.2. HTTP/2 và HTTP/3

HTTP/2 hỗ trợ `RST_STREAM` để kết thúc một stream. HTTP/3 có cơ chế điều khiển stream/cancellation dựa trên QUIC. Những tín hiệu này giúp các thành phần truyền tải nhận biết việc trao đổi bị ngắt, nhưng **không ra lệnh cho database hoàn tác một COMMIT đã xảy ra**.

Trong thực tế, một framework có thể chuyển tín hiệu stream abort thành cancellation token/context của handler. Tuy nhiên, handler và downstream **phải tôn trọng và truyền tiếp** tín hiệu đó ở các bước có thể hủy an toàn.

### 5.3. Proxy và load balancer có thể thay đổi điều client quan sát

Một chuỗi thông thường:

~~~text
Browser / SDK
      |
      v
CDN / Load Balancer
      |
      v
API Gateway
      |
      v
Application Server
      |
      v
DB / Queue / External provider
~~~

Client có thể bị timeout tại gateway ở mốc 5 giây, nhưng gateway hoặc application vẫn chờ downstream lâu hơn. Một proxy khác có thể cắt upstream ngay. **Hành vi này là cấu hình/triển khai, không thể suy ra chỉ từ việc client nhìn thấy timeout.**

### 5.4. 499, 408 và 504 không đồng nghĩa

| Dấu hiệu | Thực chất |
| --- | --- |
| **408 Request Timeout** | Status HTTP khi server không nhận đủ request trong thời gian chờ, theo ngữ nghĩa HTTP |
| **504 Gateway Timeout** | Gateway/proxy không nhận kịp response từ upstream |
| **499 Client Closed Request** | Mã **không chuẩn HTTP**, được một số server/proxy như nginx dùng trong log khi client đóng kết nối |
| **Client-side timeout exception** | Lỗi do thư viện client báo; có thể **không có HTTP response/status** |
| **Connection reset** | Sự kiện transport, chưa phải status HTTP ứng dụng |

Nếu log gateway có **499**, điều đó không có nghĩa client đã nhận một response HTTP 499. Thường client **đã ngắt trước khi phản hồi được gửi**. Không đưa 499 vào error contract công khai như một mã HTTP chuẩn mà mọi client đều có thể nhận.

## 6. Hủy tại client: AbortController và cancellation token chỉ nói về phía gọi

Trong trình duyệt, một ứng dụng JavaScript có thể ngắt `fetch` bằng `AbortController`:

~~~javascript
const controller = new AbortController();

async function createOrder(payload) {
  try {
    return await fetch("/v1/orders", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "Idempotency-Key": "create-order-781"
      },
      body: JSON.stringify(payload),
      signal: controller.signal
    });
  } catch (error) {
    if (error?.name === "AbortError") {
      // Chỉ biết phía client đã dừng trao đổi hoặc chờ kết quả.
      // Không đánh dấu nghiệp vụ ở server là CANCELLED.
      return { outcome: "UNKNOWN_REQUIRES_VERIFICATION" };
    }
    throw error;
  }
}

// Ở một event handler khác:
controller.abort();
~~~

Ví dụ cho thấy cách sử dụng API phía browser ở mức khái niệm, **không phải mẫu production đầy đủ**. Trong ứng dụng thật, khóa idempotency phải duy nhất trong phạm vi thích hợp cho từng **ý định nghiệp vụ**, được giữ ổn định khi retry cùng ý định; không dùng chung literal `create-order-781` cho mọi đơn.

### 6.1. Abort làm được gì?

- Giúp client **không tiếp tục chờ** một request theo ý định ứng dụng.
- Có thể dừng phần truyền/nhận và công việc network còn lại ở phía client.
- Có thể kích hoạt cơ chế báo hủy tới server qua transport **nếu stack hỗ trợ**.
- Giúp tiết kiệm tài nguyên của client khi người dùng rời màn hình.

### 6.2. Abort không hứa điều gì?

- Không hứa server chưa nhận request.
- Không hứa DB transaction rollback.
- Không hứa job đã rời queue.
- Không hứa email, SMS hoặc payment side effect được thu hồi.
- Không tự hủy business operation đã được server nhận và commit.

Trong Java, .NET, Go hoặc các SDK khác cũng có cơ chế cancellation token/context. **Ý nghĩa tương tự:** đó là tín hiệu có thể được tôn trọng, không phải bằng chứng về kết quả cuối cùng.

### 6.3. Nút “Hủy” trong UI phải ghi đúng trạng thái

Nếu người dùng bấm “Hủy tải dữ liệu”, UX có thể chỉ cần dừng GET. Nhưng với nút “Hủy thanh toán” hoặc “Hủy lệnh xuất kho”, client cần gọi **business cancel API** hoặc quy trình phù hợp, rồi xác minh trạng thái. Không nên hiển thị “Đã hủy thành công” ngay khi gọi `controller.abort()`.

## 7. Server-side cancellation: từ connection signal đến các bước có thể dừng

Server có thể cung cấp một **cancellation context** cho handler. Khi client disconnect hoặc deadline hết, framework có thể đánh dấu context đã hủy.

Pseudocode:

~~~text
handle(request):
    context = request.cancellationContext
    validateAuthenticationAndInput()

    data = database.query(
        params = request.query,
        cancellation = context
    )

    if context.isCancelled():
        cleanupTemporaryResources()
        stopBeforeStartingNewWork()
        return

    return serializeResponse(data)
~~~

Đây là mẫu ý tưởng. Cơ chế chính xác phụ thuộc framework, database driver, protocol và mô hình xử lý.

### 7.1. Cancellation cần được truyền tiếp

Trong một call chain:

~~~text
API Handler
  -> Business Service
     -> Repository / Database
     -> Inventory Service
     -> Shipping Provider
~~~

Nếu handler biết client đã rời đi nhưng repository vẫn dùng một context mới không giới hạn, truy vấn database có thể tiếp tục chạy. Ngược lại, **truyền hủy mù quáng** vào một nghiệp vụ đang commit có thể làm application mất khả năng xác định kết quả.

Tốt hơn là phân loại công việc:

- **Query đọc / tính toán có thể bỏ:** có thể ưu tiên hủy khi client không còn chờ.
- **Tác vụ ghi chưa bước vào transaction:** có thể ngừng trước khi bắt đầu.
- **Transaction đang chạy:** phải quản lý commit/rollback nhất quán; không suy ra kết quả khi connection bị hủy.
- **Gửi tiền, xuất kho, phát sự kiện bên ngoài:** có thể đã phát sinh tác dụng phụ; cần đối soát/compensation.
- **Background job đã được tiếp nhận:** sở hữu vòng đời riêng; không nên phụ thuộc duy nhất vào kết nối HTTP ban đầu.

### 7.2. Dọn tài nguyên phải có cơ chế chắc chắn

Khi hủy một read query hoặc stream:

- Đóng cursor/stream khi cần.
- Giải phóng connection/pool entry.
- Kết thúc transaction còn mở theo policy.
- Giảm số đếm active operations/concurrency.
- Không để memory buffer và temporary file tồn tại vô hạn.
- Ghi metric “cancelled/abandoned work” ở mức không lộ dữ liệu nhạy cảm.

**Dọn tài nguyên không đồng nghĩa xóa mọi tác dụng phụ nghiệp vụ.**

### 7.3. Không bắt mọi downstream hủy ngay lập tức

Một downstream có thể không hỗ trợ cancellation. Một request HTTP con đã gửi có thể tiếp tục được xử lý. Khi upstream hủy, hệ thống cần biết **downstream có thể trả trạng thái cuối hay phải đối soát qua ID**; không được tự giả định rằng đóng connection con sẽ rollback ở phía nhận.

## 8. Timeout, deadline và phạm vi ngân sách thời gian

**Timeout** thường là một giới hạn tại một bước (ví dụ connect timeout, read timeout). **Deadline** là mốc cuối mà một operation hoặc request được phép tiếp tục theo chính sách.

| Giới hạn | Ví dụ | Tác dụng |
| --- | --- | --- |
| Connect timeout | 1 giây | Không chờ mãi để thiết lập kết nối |
| Write timeout | 3 giây | Giới hạn việc gửi body |
| Read/response timeout | 5 giây | Không đợi response vô hạn |
| Per-attempt timeout | 5 giây | Giới hạn từng lần gọi |
| Overall deadline | 12 giây | Giới hạn tổng thời gian request + retry + backoff |
| Server processing budget | 8 giây | Server không giữ một sync request quá lâu |
| Job execution deadline | 10 phút | Giới hạn công việc bất đồng bộ |
| Business expiration | 15 phút | Ví dụ hold chỉ còn hiệu lực đến một mốc nghiệp vụ |

Các con số chỉ minh họa. **Deadline HTTP và thời hạn nghiệp vụ không phải một.** Một export có thể hợp lệ chạy 10 phút dù request tạo job chỉ mất 200 ms và HTTP connection đã đóng.

### 8.1. Đừng để mỗi tầng tự lấy toàn bộ timeout

Ví dụ nếu mỗi tầng có timeout 10 giây:

~~~text
Client 10 s
  Gateway 10 s
    API 10 s
      Payment Provider 10 s
~~~

client có thể bỏ cuộc trước khi downstream hoàn tất; backend vẫn chạy theo đồng hồ riêng. Phải thiết kế **ngân sách thời gian xuyên tầng**, tránh cộng chồng các timeout.

### 8.2. Propagation có giới hạn và nguồn đáng tin

Một service có thể truyền **thời gian còn lại** đến downstream dưới dạng context/deadline nội bộ. Nhưng không nên cho client tùy ý yêu cầu deadline 24 giờ cho sync endpoint hoặc rút xuống cực thấp để gây kích hoạt race không cần thiết.

Server cần **min(client requested deadline, server max budget, business policy)** và xử lý clock skew nếu truyền thời điểm tuyệt đối qua nhiều máy.

### 8.3. Khi nào nên “detach” công việc khỏi request?

Nếu một công việc phải tiếp tục sau khi client rời đi (gửi báo cáo, tạo vận đơn đã nhận, xử lý payment được chấp nhận), **không dùng request cancellation như chủ sở hữu vòng đời job**. Hãy chuyển quyền sở hữu cho một operation/job với ID, trạng thái và deadline riêng.

Đây phải là một **quyết định thiết kế tường minh**, không phải vô tình tạo goroutine/thread không ai quản lý sau khi handler kết thúc.

## 9. Điểm không thể quay lại: trước, trong và sau COMMIT

Hãy chia một thao tác ghi thành các giai đoạn:

~~~text
RECEIVED
  -> VALIDATED
  -> RESERVED_RESOURCES
  -> TRANSACTION_OPEN
  -> COMMIT_IN_PROGRESS
  -> COMMITTED
  -> DOWNSTREAM_EFFECTS_PENDING
  -> COMPLETED
~~~

Tên trạng thái chỉ minh họa; không phải API nào cũng có đủ giai đoạn. **Khả năng hủy phụ thuộc vị trí operation trong chuỗi này.**

### 9.1. Trước khi có tác dụng phụ

Nếu tác vụ mới ở `QUEUED` và chưa bắt đầu, server có thể đánh dấu không cho worker nhận việc, hoặc xóa job khỏi queue theo policy. Cần tránh race giữa worker lấy job và yêu cầu hủy.

### 9.2. Trong một transaction chưa commit

Một transaction DB có thể rollback khi handler quyết định hủy **nếu** commit chưa xảy ra và driver/DBMS hỗ trợ. Nhưng cancellation của query không có nghĩa rollback tự động ở mọi kiến trúc; phải quản lý transaction rõ và kiểm tra kết quả.

### 9.3. Sau commit

Khi DB đã commit, **rollback transaction đó không còn áp dụng**. Nếu cần hoàn nguyên nghiệp vụ, phải dùng **hành động mới** (refund, release hold, reverse shipment...) với điều kiện và audit riêng.

### 9.4. Đã gọi external provider

Một outbound request tới đối tác có thể đã được họ xử lý dù phía mình bị timeout. Hủy local context không đủ. Cần **external operation ID, idempotency key, status lookup và, nếu hỗ trợ, cancellation API riêng** ở đối tác.

### 9.5. Điểm chuyển giao quyền sở hữu

Một ranh giới thực dụng:

> Khi server trả `202 Accepted` và đã bảo đảm operation được ghi nhận bền vững theo contract, vòng đời công việc được quản lý bằng **operation ID và state machine**, không còn phụ thuộc client giữ kết nối tạo job hay không.

Server phải thực sự có cơ chế ghi nhận/bảo vệ trạng thái. **Chỉ gửi 202 rồi khởi chạy một tác vụ vô danh trong memory** có thể mất việc khi process crash, trừ khi hợp đồng chấp nhận rủi ro đó.

## 10. Phân biệt sync response, 202 Accepted và streaming

### 10.1. Đồng bộ: trả kết quả khi xử lý xong

~~~http
POST /v1/quotes HTTP/1.1
Content-Type: application/json

{ "productId": "SKU-501", "quantity": 2 }
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "quoteId": "quote-701",
  "total": 150000,
  "currency": "VND"
}
~~~

Với thao tác đồng bộ, client đợi response đầy đủ trước khi ghi nhận kết quả, nhưng vẫn cần kế hoạch khi response bị mất.

### 10.2. Bất đồng bộ: tiếp nhận trước, hoàn thành sau

~~~http
POST /v1/exports HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: export-2026-11-tenant-a
Content-Type: application/json

{
  "reportType": "ORDERS_SUMMARY",
  "month": "2026-11"
}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-701
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "op-701",
  "status": "QUEUED",
  "statusUrl": "/v1/operations/op-701",
  "cancelUrl": "/v1/operations/op-701/cancellation"
}
~~~

**202 Accepted** là việc yêu cầu đã được chấp nhận để xử lý, **không bảo đảm** hoàn thành thành công. Hợp đồng nên có **status endpoint** để client theo dõi kết quả.

### 10.3. Streaming: mất stream không nhất thiết mất tác vụ

Server có thể stream các phần kết quả qua HTTP. Nếu client dừng đọc sau 30%:

- Server có thể ngừng query nếu hỗ trợ cancellation.
- Server có thể đã tính toàn bộ nội dung hoặc còn tính tiếp.
- Một stream chứa side effects không được rollback chỉ vì bị cắt giữa chừng.
- Client chỉ có dữ liệu một phần, phải biết cách đánh dấu **incomplete**, checkpoint hoặc dùng lại endpoint theo contract.

Nếu API cần tải file lớn, cân nhắc HTTP Range/resume khi phù hợp và **kiểm tra checksum/ETag** để tránh ghép các phiên bản khác nhau. Không mặc định mọi loại stream đều hỗ trợ resume.

## 11. Hợp đồng trạng thái operation: client cần biết công việc đang ở đâu

Một operation có thể có các trạng thái:

| Trạng thái | Ý nghĩa | Terminal? |
| --- | --- | --- |
| **QUEUED** | Đã nhận và chờ worker | Không |
| **RUNNING** | Đang thực thi | Không |
| **CANCEL_REQUESTED** | Có yêu cầu hủy, chờ kiểm tra/thi hành | Không |
| **CANCELLED** | Đã hủy theo cam kết của API, không tiếp tục xử lý như một operation đang chạy | Có |
| **SUCCEEDED** | Công việc hoàn tất thành công | Có |
| **FAILED** | Công việc kết thúc không thành công | Có |
| **EXPIRED** | Tài nguyên operation hết hạn/không còn được phục vụ theo chính sách | Tùy mô hình |

**Đặc biệt:** `CANCEL_REQUESTED` **không phải** `CANCELLED`. Một worker có thể đang ở giai đoạn không thể hủy hoặc vừa commit trước khi quan sát yêu cầu hủy.

### 11.1. State machine minh họa

~~~mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING
    QUEUED --> CANCEL_REQUESTED
    RUNNING --> CANCEL_REQUESTED
    QUEUED --> CANCELLED: Hủy trước khi chạy
    RUNNING --> SUCCEEDED: Hoàn tất
    RUNNING --> FAILED: Lỗi
    CANCEL_REQUESTED --> CANCELLED: Hủy được xác nhận
    CANCEL_REQUESTED --> SUCCEEDED: Đã hoàn tất / không còn hủy được
    CANCEL_REQUESTED --> FAILED: Lỗi trong xử lý
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
~~~

Đây là **ví dụ**, không phải bộ trạng thái bắt buộc của OIDC/HTTP hay OpenAPI. Nếu một operation có tác dụng phụ từng phần, phải định nghĩa rõ “CANCELLED” có nghĩa **chưa có tác dụng phụ**, **phần còn lại đã dừng**, hay **đã hoàn tác bằng một nghiệp vụ khác**.

### 11.2. Một trạng thái terminal phải có ý nghĩa dứt khoát

Khi server trả `CANCELLED`, client cần hiểu liệu kết quả có thể còn thay đổi sang `SUCCEEDED` sau đó không. **Tránh thiết kế `CANCELLED` rồi vài phút sau âm thầm thành `SUCCEEDED`**: nếu sự kiện commit đến muộn, phải có state machine/event model minh bạch và cam kết cụ thể.

Một lựa chọn là chỉ đặt `CANCELLED` sau khi worker xác nhận không còn side effect cần hoàn tất. Nếu không chắc, giữ `CANCEL_REQUESTED` hoặc trạng thái cần đối soát cho đến khi xác định.

### 11.3. Kết quả cuối nên có tham chiếu rõ

~~~http
GET /v1/operations/op-701 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "operationId": "op-701",
  "status": "SUCCEEDED",
  "result": {
    "reportId": "report-301",
    "downloadUrl": "/v1/reports/report-301/download"
  }
}
~~~

Kết quả không nên tự chứa mọi dữ liệu nhạy cảm nếu chỉ cần một URI có phân quyền. URI tải báo cáo cũng phải kiểm tra quyền hoặc dùng cơ chế token tạm được bảo vệ theo contract.

## 12. Cancel endpoint: yêu cầu hủy là một hành động nghiệp vụ riêng

Không nên dùng đóng kết nối HTTP làm “cancel API”. Thiết kế rõ ràng hơn là:

~~~http
POST /v1/operations/op-701/cancellation HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "reasonCode": "USER_REQUESTED"
}
~~~

Một response minh họa:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/operations/op-701
Cache-Control: no-store

{
  "operationId": "op-701",
  "status": "CANCEL_REQUESTED",
  "message": "Đã ghi nhận yêu cầu hủy, đang xác định khả năng hủy."
}
~~~

**202 ở đây nói yêu cầu hủy đã được tiếp nhận**, không hứa operation đã bị hủy. Client nên GET trạng thái cho đến khi có terminal result hoặc đến deadline theo chính sách.

### 12.1. Hợp đồng phải trả lời ít nhất bảy câu hỏi

1. **Ai có quyền hủy?** Người tạo, admin, tenant owner, service tích hợp?
2. **Hủy được ở trạng thái nào?** QUEUED, RUNNING, trước commit hay cả sau khi hoàn tất?
3. **Hủy có best-effort không?** `CANCEL_REQUESTED` có thể thành `SUCCEEDED` không?
4. **Response 202/200/204 có ý nghĩa gì?** Đã nhận yêu cầu hay đã hủy xong?
5. **Nếu đã terminal thì sao?** Trả 409, 200 trạng thái hiện có hay hành vi khác?
6. **Gọi cancel nhiều lần có an toàn không?** Có phải cùng một intent/idempotent?
7. **Làm sao kiểm chứng kết quả?** GET operation, webhook, event hoặc business resource?

Không có một status/hành vi cancel chung do HTTP bắt buộc. Cần chọn **nhất quán theo loại operation** và công bố đủ để client sử dụng.

### 12.2. Có thể dùng DELETE không?

Một API có thể dùng `DELETE /v1/jobs/{id}` theo ngữ nghĩa xóa/hủy tài nguyên đã định nghĩa. Nhưng **xóa representation của job** không tự đồng nghĩa hủy **công việc đã chạy** hay hoàn tác side effects.

Một action endpoint kiểu `POST /operations/{id}/cancellation` có thể rõ nghĩa hơn khi “đề nghị hủy” là nghiệp vụ có nhiều trạng thái, song không phải bắt buộc. Nếu dùng DELETE, cần mô tả chính xác đó là **xóa tài nguyên quản lý**, **đề nghị hủy**, hay **đảm bảo hủy hoàn tất**.

## 13. Race giữa “hoàn thành” và “yêu cầu hủy”

Xung đột khó nhất xảy ra khi worker đang hoàn tất đúng lúc client gửi cancel.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant API as Operation API
    participant W as Worker
    participant DB as State Store
    W->>DB: Đọc trạng thái RUNNING
    C->>API: POST /operations/op-701/cancellation
    API->>DB: Đề nghị ghi CANCEL_REQUESTED
    W->>DB: Cố ghi SUCCEEDED
    Note over API,W: Hai transition cạnh tranh
    DB-->>API: Kết quả CAS/transaction
    DB-->>W: Kết quả CAS/transaction
    C->>API: GET /operations/op-701
    API-->>C: Trạng thái terminal đáng tin
~~~

**Không thể quyết định ai “thắng” chỉ bằng thứ tự log hoặc đồng hồ ở client.** Server cần ghi trạng thái có kiểm soát concurrency.

### 13.1. Conditional state transition

Ví dụ SQL minh họa:

~~~sql
UPDATE operations
SET status = 'CANCEL_REQUESTED',
    version = version + 1
WHERE id = :operationId
  AND tenant_id = :tenantId
  AND status IN ('QUEUED', 'RUNNING');
~~~

Server kiểm tra **affected rows**. Nếu không cập nhật row nào, cần xác định operation đã terminal, không tồn tại hoặc caller không có quyền. Tránh làm lộ trạng thái của operation thuộc tenant khác.

Worker cũng cần cập nhật theo **expected state/version**:

~~~sql
UPDATE operations
SET status = 'SUCCEEDED',
    version = version + 1
WHERE id = :operationId
  AND tenant_id = :tenantId
  AND version = :expectedVersion
  AND status = 'RUNNING';
~~~

Đây chỉ là cách giải thích **compare-and-set**. Trong hệ thống có side effects bên ngoài, CAS trên một bảng **không đảm bảo** thao tác của payment provider hoặc shipping provider chưa xảy ra; cần điều phối thêm.

### 13.2. Khi cancel đến trước

Nếu job chưa bắt đầu hoặc đang ở **cancellation point** an toàn, worker có thể ghi `CANCELLED`, giải phóng tài nguyên và không thực hiện bước kế tiếp.

### 13.3. Khi success đến trước

Nếu operation đã commit và ghi `SUCCEEDED`, lệnh hủy có thể bị từ chối **409 Conflict**, hoặc trả status hiện tại theo hợp đồng. Nếu người dùng cần đảo tác dụng phụ, nên tạo **reversal/refund/cancel order operation mới** tùy miền nghiệp vụ, không đổi lịch sử thành “chưa từng thành công”.

### 13.4. Khi cancel được nhận nhưng success vẫn có thể xảy ra

Với **best-effort cancel**, một job đang chạm điểm commit có thể không dừng kịp. `CANCEL_REQUESTED` có thể chuyển thành `SUCCEEDED` và response phải giải thích rõ đó là kết quả hợp lệ. Nếu nghiệp vụ không chấp nhận, kiến trúc phải có ranh giới commit và cơ chế khóa/coordination đủ mạnh để đảm bảo.

## 14. Điểm kiểm tra hủy và thiết kế worker

Một worker cần biết khi nào có thể dừng mà không để trạng thái dở dang:

~~~text
worker(operationId):
    operation = claimJobAtomically(operationId)

    if operation.status == CANCEL_REQUESTED:
        markCancelledIfSafe()
        return

    loadInputsWithTimeout()
    checkCancellationBeforeExpensiveStep()

    prepareBusinessChanges()

    beginTransaction()
        verifyStateAndVersion()
        commitBusinessChangesAndOperationState()
    commitTransaction()

    publishRequiredFollowUpEffectsViaReliableMechanism()
    recordFinalOutcome()
~~~

Đây là pseudocode cấu trúc, không phải code production. **Có khoảng khó giữa business commit và follow-up effects**; cần thiết kế transaction/outbox/saga cụ thể. Không có một phương pháp thuần “check cancellation” nào bảo đảm atomicity xuyên database và dịch vụ bên ngoài.

### 14.1. Cancellation points

Điểm có thể kiểm tra hủy:

- Trước khi nhận job.
- Sau khi validate dữ liệu và quyền.
- Trước truy vấn/tính toán lớn.
- Trước khi mở transaction quan trọng.
- Sau một batch xử lý độc lập có checkpoint.
- Trước khi gọi external provider nếu chưa phát sinh tác dụng phụ.

Không nhất thiết cho phép hủy **giữa một thao tác nguyên tử đang commit**. Phải duy trì bất biến nghiệp vụ trước, trong và sau cancellation.

### 14.2. Cách xử lý tài nguyên tạm

Khi job hủy thành công, hệ thống cần biết file tạm, khóa logic, bộ nhớ, connection và active-job counter được dọn ở đâu. Hủy partial export có thể xóa file chưa hoàn chỉnh thay vì để người dùng tải nhầm.

### 14.3. Không dùng “sleep polling” vô hạn

Worker có thể kiểm tra trạng thái hủy định kỳ hoặc nhận notification. Cần giới hạn độ trễ nhận tín hiệu, tài nguyên kiểm tra và cơ chế xử lý khi notification bị mất. Với job dài, kiểm tra ở **các checkpoint thực sự có thể hủy an toàn** quan trọng hơn polling rất dày mà không thể dừng.

## 15. Idempotency: ngăn retry tạo thêm operation sau timeout

Giả sử client gửi `POST /v1/exports` rồi bị timeout trước khi nhận `operationId`. Nếu cứ POST lại với khóa ngẫu nhiên mới, hệ thống có thể chạy hai báo cáo lớn.

Một API có thể hỗ trợ:

~~~http
POST /v1/exports HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: tenant-a-export-2026-11-intent-1
Content-Type: application/json

{
  "reportType": "ORDERS_SUMMARY",
  "month": "2026-11"
}
~~~

Khi client retry **cùng ý định, cùng key và payload phù hợp theo contract**, server nhận biết operation đã có.

### 15.1. Key cần cam kết cụ thể

| Thuộc tính | Câu hỏi phải có câu trả lời |
| --- | --- |
| **Scope** | Khóa duy nhất theo tenant/client/endpoint hay toàn hệ thống? |
| **Binding** | Cùng khóa nhưng body khác bị từ chối không? |
| **TTL** | Sau bao lâu server có thể quên khóa? |
| **Concurrency** | Hai POST đồng thời cùng key xử lý thế nào? |
| **Replay** | Phát lại response cũ hay trả operation status mới? |
| **Failure** | 4xx/5xx có được lưu kết quả hay không? |
| **Ownership** | Caller có được tra cứu operation đó không? |
| **Persistence** | Ghi key/operation/side effect có atomicity hay không? |

**Có header không đồng nghĩa backend đã chống trùng.** Phải kiểm tra ràng buộc và tác dụng phụ ở hệ thống thực tế.

### 15.2. Idempotency key khác request ID

- **Request ID:** truy vết một HTTP attempt; có thể khác ở mỗi lần retry.
- **Idempotency key:** định danh **một ý định nghiệp vụ** qua các lần gửi.
- **Operation ID:** định danh công việc mà server đã nhận.
- **Business ID:** ví dụ mã đơn nguồn, giúp đối soát đối tượng.

Khi response thất lạc, client có thể chỉ biết idempotency key hoặc business ID. Hợp đồng cần cho phép truy vấn kết quả theo một định danh đã biết **mà không tạo thêm tác dụng phụ**.

### 15.3. Retry cancellation cũng cần đúng ngữ nghĩa

Nếu `POST /operations/{id}/cancellation` bị timeout, gửi lại cùng yêu cầu có thể an toàn **nếu endpoint được thiết kế idempotent theo ý định hủy**. Nếu mỗi lần gọi tạo một tác vụ bù trừ/hoàn tiền mới, nó **không an toàn**.

Nên định nghĩa “cùng yêu cầu hủy nhiều lần” theo operation ID/intent và trả cùng trạng thái hoặc báo đã có yêu cầu hủy. **Không tạo nhiều refund chỉ vì cancel request bị gửi lại**.

## 16. Đối soát kết quả UNKNOWN: đọc lại trước khi phát sinh side effect

Khi client không có response đáng tin:

~~~text
Attempt POST:
    response = timeout / connection reset

Local state:
    UNKNOWN_OUTCOME

Recovery:
    GET operation by idempotency key or business ID
    if SUCCEEDED:
        ghi nhận thành công
    else if FAILED:
        đọc error code, quyết định sửa/khởi động lại
    else if RUNNING/QUEUED:
        theo dõi trạng thái
    else if CANCEL_REQUESTED:
        theo dõi đến terminal
    else if not found:
        áp dụng chính sách consistency và retry an toàn
    else:
        chuyển đối soát thủ công/cơ chế fallback
~~~

**“Không tìm thấy” không luôn chứng minh operation chưa tồn tại.** Có hệ thống eventual consistency, replica lag, quyền truy cập khác hoặc key hết thời hạn. API phải công bố cách hiểu `404` và độ trễ đồng bộ.

### 16.1. Endpoint tra cứu cần có scope và quyền

Ví dụ:

~~~http
GET /v1/operations/by-client-reference/partner-a-781 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

Một response có thể là:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "op-701",
  "clientReference": "partner-a-781",
  "status": "SUCCEEDED",
  "result": {
    "orderId": "ord-501"
  }
}
~~~

URI chỉ là **lựa chọn minh họa**; không có endpoint tra cứu chuẩn chung cho mọi API. Server vẫn phải bảo vệ **tenant và quyền**, không để caller dùng business ID đoán kết quả người khác.

### 16.2. Mức chắc chắn của “not found”

Hợp đồng nên trả lời:

- Endpoint tra cứu có nhất quán với nguồn ghi không?
- Operation sẽ xuất hiện trước hay sau khi được chấp nhận?
- Trong bao lâu cần chờ trước khi coi là chưa nhận?
- Idempotency key được lưu bao lâu?
- Khi operation đã quá hạn retention, client tra cứu ở đâu?
- Có sự kiện/webhook đáng tin để hỗ trợ đối soát không?

Một quy trình tránh trùng phải dựa vào **cam kết cụ thể**, không suy từ GET 404 trong mọi tình huống.

## 17. Cancellation, timeout và retry phải có policy khác nhau theo method

HTTP methods mang ngữ nghĩa giúp client đánh giá mức độ an toàn của retry, nhưng **không phải phép màu khôi phục transaction**.

| Operation | Hủy HTTP request sau timeout | Retry thông thường |
| --- | --- | --- |
| **GET collection** | Có thể ngừng chờ/đọc để tiết kiệm tài nguyên | Có thể retry có giới hạn; xét rate limit và tính nhất quán trang |
| **GET status** | Có thể ngừng chờ rồi polling lại | Thường phù hợp với giới hạn |
| **PUT idempotent** | Chưa biết đã áp dụng chưa nếu response mất | Đánh giá precondition/version và ngữ nghĩa nghiệp vụ |
| **DELETE** | Có thể trạng thái đã đổi | Trả lời lần sau có thể khác (204 rồi 404), xét contract |
| **POST tạo đơn/job** | Không tự rollback | Dùng idempotency/tra cứu trước khi retry |
| **POST thanh toán** | Có thể đã trừ tiền | Không retry như một intent mới; đối soát |
| **POST cancel** | Chỉ là yêu cầu nghiệp vụ | Thiết kế idempotent/tra cứu trạng thái hủy |

### 17.1. Safe và idempotent

GET/HEAD là safe theo ý định HTTP; PUT/DELETE là idempotent theo ngữ nghĩa phương thức, nhưng **server implementation, trạng thái và preconditions** vẫn ảnh hưởng khả năng retry trong thực tế.

POST/PATCH **không mặc nhiên idempotent**. Một API riêng có thể thiết kế operation an toàn với idempotency key hoặc mã nghiệp vụ duy nhất. Không suy ra retry an toàn chỉ từ một status như 502/504.

### 17.2. Retry theo budget

Một client có thể sử dụng:

~~~text
maxAttempts = 3
perAttemptTimeout = 5 seconds
overallDeadline = 12 seconds
backoff = exponential with jitter

if attempt returns network timeout:
    do not immediately create new business intent
    reconcile operation outcome first
~~~

Với `429` và `503`, có thể áp dụng `Retry-After` theo hợp đồng khi còn deadline. Không cho SDK, gateway và application **mỗi tầng retry ba lần** mà không điều phối, vì tổng số request có thể nhân lên đáng kể.

## 18. Polling trạng thái và xử lý kết quả cuối

Một API job có thể trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "operationId": "op-701",
  "status": "RUNNING",
  "progressPercent": 45,
  "nextPollAfterSeconds": 5
}
~~~

`nextPollAfterSeconds` là **field do API ví dụ tự định nghĩa**, không phải trường bắt buộc của HTTP.

Client cần:

1. Poll GET theo khoảng tối thiểu đã công bố, có backoff/jitter khi cần.
2. Dừng khi gặp **terminal status** hoặc hết overall monitoring deadline.
3. Không tạo lại POST chỉ vì job còn RUNNING.
4. Khi CANCEL_REQUESTED, tiếp tục theo dõi vì kết quả có thể vẫn SUCCEEDED.
5. Khi FAILED, đọc mã lỗi để quyết định sửa input, retry operation mới hay đối soát.
6. Không polling quá dày gây 429 hoặc làm quá tải status endpoint.

### 18.1. Không dùng số phần trăm làm bằng chứng hoàn thành

`progressPercent=100` không đồng nghĩa SUCCEEDED trừ khi hợp đồng định nghĩa như vậy. Hãy coi `status` là nguồn phân loại chính và kết quả cuối là một trạng thái terminal đã commit.

### 18.2. Nếu status endpoint gặp 404/410

- **404** có thể là ID sai, không có quyền tiết lộ, chưa đồng bộ replica hoặc chưa tồn tại.
- **410 Gone** có thể được API sử dụng theo ngữ nghĩa tài nguyên không còn và có tính thường trực, nhưng không có quy tắc mọi job hết hạn đều phải trả 410.
- Không mặc định 404/410 nghĩa job đã được hủy hay chưa từng chạy.
- Hợp đồng nên công bố thời hạn lưu và khả năng tra cứu lịch sử/biên nhận nghiệp vụ.

### 18.3. Webhook có thay polling được không?

Một webhook/event có thể thông báo job đã hoàn thành hoặc bị hủy, giảm polling. Nhưng **webhook cũng có thể đến trễ, lặp, thất lạc hoặc đến không đúng thứ tự**, nên consumer cần xác thực nguồn, idempotent processing và khả năng GET status để đối soát.

## 19. HTTP status cho thao tác hủy và tra cứu

Một hợp đồng ví dụ có thể quy định:

| Tình huống | HTTP status | Response/hành động |
| --- | --- | --- |
| Tạo job được chấp nhận | **202 Accepted** | Operation ID, statusUrl |
| GET job đang chạy | **200 OK** | `RUNNING` |
| GET job hoàn tất | **200 OK** | `SUCCEEDED` và result |
| Yêu cầu hủy đang được xử lý | **202 Accepted** | `CANCEL_REQUESTED`, statusUrl |
| Hủy được xác nhận ngay | **200 OK** với body hoặc **204 No Content** theo contract | Client chỉ coi đã hủy nếu response semantics khẳng định |
| Job đã hoàn thành, không thể hủy | **409 Conflict** khi policy từ chối | Đọc trạng thái và nghiệp vụ bù trừ nếu cần |
| Job không thuộc quyền caller | **403/404** theo policy | Không tiết lộ nội dung ngoài quyền |
| Tham số hủy sai | **400/422** | Sửa input |
| Vượt tần suất cancel/poll | **429 Too Many Requests** | Chờ theo policy |
| Service tạm không sẵn sàng | **503 Service Unavailable** | Đối soát và retry an toàn |
| Gateway không chờ được upstream | **504 Gateway Timeout** | **UNKNOWN OUTCOME**, không kết luận huỷ/thành công |
| Client tự timeout, không HTTP response | **Không có status HTTP** | Đối soát |

### 19.1. Ví dụ 409 sau khi job đã SUCCEEDED

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/operation-already-completed",
  "title": "Không thể hủy tác vụ đã hoàn tất",
  "status": 409,
  "code": "OPERATION_ALREADY_COMPLETED",
  "operationId": "op-701",
  "resolution": "FETCH_RESULT_OR_START_REVERSAL"
}
~~~

`code`, `operationId`, `resolution` là extension members do API minh họa định nghĩa, không phải field bắt buộc của RFC 9457 Problem Details.

### 19.2. Không dùng 408 để nói “client bấm hủy”

**408 Request Timeout** mô tả timeout khi server chưa nhận được request message hoàn chỉnh trong thời gian sẵn có; nó không phải một mã trạng thái chuẩn để client truyền “người dùng đã bấm Cancel”.

Nếu client đã ngắt, server thường **không còn kênh gửi một error response mà client nhận được**. Hãy ghi nhận sự kiện tại telemetry và sử dụng contract hủy riêng nếu cần.

### 19.3. Không trả lỗi quá chi tiết

Một response cancel bị từ chối không nên tiết lộ dữ liệu của tenant khác hay toàn bộ nội dung lệnh thanh toán. Dùng error code ổn định, request ID và thông tin chỉ trong phạm vi quyền.

## 20. Xử lý tác dụng phụ: rollback, compensation và trạng thái đã commit

Trong transaction cùng database trước COMMIT, có thể rollback. Nhưng trong tích hợp nhiều hệ thống:

~~~text
Order Service:
  DB commit đơn
     |
     v
Payment Provider: charge thành công
     |
     v
Shipping Service: đã nhận lệnh giao
~~~

Nếu người dùng “hủy” sau khi charge thành công và lệnh giao đã phát, không có một **rollback phân tán tự động** trừ khi kiến trúc cung cấp cơ chế phối hợp và các bên thực sự hỗ trợ.

### 20.1. Bù trừ là nghiệp vụ mới

Các hành động có thể cần:

- Refund khoản thanh toán đã charge.
- Phát lệnh ngừng giao nếu bên vận chuyển cho phép.
- Giải phóng tồn kho còn đang giữ.
- Đánh dấu đơn thành CANCELLED/RETURN_PENDING theo quy tắc.
- Ghi audit và thông báo kết quả cuối.

**Compensation không đồng nghĩa mọi tác dụng bên ngoài đều có thể hoàn tác hoàn toàn**. Ví dụ một email đã gửi không thể “thu hồi” chỉ bằng đổi trạng thái database.

### 20.2. Saga và các trạng thái trung gian

Một saga có thể có:

~~~text
ORDER_CREATED
  -> PAYMENT_AUTHORIZED
  -> SHIPPING_REQUESTED
  -> COMPLETED

Khi cần hủy:
  -> CANCELLATION_REQUESTED
  -> REFUND_PENDING
  -> SHIPPING_STOP_PENDING
  -> CANCELLED / PARTIALLY_COMPENSATED / MANUAL_REVIEW
~~~

Tên trạng thái minh họa. **Không được công bố CANCELLED khi những tác dụng phụ quan trọng chưa được xử lý theo cam kết nghiệp vụ**. Nếu một bước bù trừ thất bại, cần trạng thái và quy trình xử lý ngoại lệ rõ.

### 20.3. Outbox và reliable messaging

Nếu transaction ghi đơn xong rồi process crash trước khi phát event, hệ thống có thể mất tín hiệu. Mô hình **transactional outbox** cho phép ghi thay đổi nghiệp vụ cùng bản ghi outbox trong một transaction DB, worker sau đó phát event có thể retry.

Event có thể được giao **nhiều lần**, consumer phải idempotent. Cancellation của request tạo đơn **không thể xóa một outbox event đã commit** mà không có quy tắc nghiệp vụ riêng.

## 21. Queue, worker crash và giao nhận ít nhất một lần

Công việc nền thường được triển khai với message queue. Những tình huống cần tính:

- Worker nhận job rồi crash trước khi ack.
- Queue phát lại message.
- Worker commit side effect nhưng không ghi trạng thái SUCCEEDED vì lỗi.
- Yêu cầu cancel đến khi worker đang xử lý.
- Event CANCEL_REQUESTED và event SUCCEEDED đến các consumer ở thứ tự khác nhau.
- Một job hết hạn được nhận lại sau khi đã có terminal state.

### 21.1. Đừng dựa vào “mỗi message chỉ xử lý đúng một lần”

Nhiều hệ thống queue có ngữ nghĩa **at-least-once delivery**; retry có thể gây bản sao. Một số dịch vụ có khả năng deduplication, nhưng **không tự bảo đảm exactly-once của mọi tác dụng phụ xuyên nhiều hệ thống**.

Cần operation ID, idempotency, state CAS và event deduplication khi phù hợp.

### 21.2. Worker nhận lại job đã CANCELLED

Pseudocode:

~~~text
onMessage(operationId, deliveryId):
    operation = loadAndAuthorizeWorkerScope(operationId)

    if operation.status is terminal:
        acknowledgeMessage()
        return

    if operation.status == CANCEL_REQUESTED:
        finalizeCancellationIfSafe()
        acknowledgeMessage()
        return

    if claimOperationAtomically():
        processWithCheckpointAndIdempotency()
    else:
        handleAlreadyClaimedOrRetry()
~~~

Không để một message cũ **đưa trạng thái terminal về RUNNING**. Đồng thời, việc `acknowledgeMessage()` phải phù hợp với cam kết delivery và transaction; ví dụ chỉ minh họa.

### 21.3. Job retention khác business retention

Operation status có thể hết hạn sau một khoảng, trong khi đơn hàng, thanh toán hoặc audit phải được giữ lâu hơn theo chính sách. Khi xóa job metadata, cần vẫn có cách **đối soát kết quả quan trọng** theo business ID, không khiến client không thể xác định thanh toán đã xảy ra hay chưa.

## 22. Bảo mật và quyền riêng tư khi triển khai cancel/status

**Status endpoint và cancellation endpoint đều là API có tác động nghiệp vụ.** Không để chỉ cần đoán `operationId` là có thể xem hoặc hủy job của người khác.

### 22.1. Kiểm tra quyền ở mỗi bước

- Xác thực bên gọi bằng credential phù hợp.
- Kiểm tra tenant/principal và resource ownership.
- Tách quyền **read status**, **cancel operation** và **start compensation**.
- Xác minh trạng thái nghiệp vụ, không chỉ quyền trên URI.
- Kiểm tra lại quyền khi retry, webhook hoặc worker thực thi sau thời gian dài.
- Không tin trực tiếp tenantId hoặc callerId do client tự khai trong body.

### 22.2. Không rò rỉ dữ liệu qua status/error

Một GET status có thể chứa thời gian, loại báo cáo, số bản ghi, tiến độ hoặc đường dẫn tải dữ liệu. Những thứ này cũng có thể nhạy cảm.

Response nên **tối thiểu hóa** thông tin theo quyền, không đưa raw access token, signed URL có thời hạn dài, thông tin thanh toán hoặc stack trace vào error.

### 22.3. Idempotency key và request ID cần bảo vệ

Một idempotency key có thể giúp xác định intent nhạy cảm. Không biến nó thành “mật khẩu công khai” để truy vấn bất kỳ operation nào mà không có xác thực. Không ghi token, cookie phiên hay body nhạy cảm vào trace/log; dùng request ID, operation ID và mã lỗi ở mức cần thiết.

### 22.4. Chống lạm dụng cancel/poll

Client có thể polling quá dày hoặc gửi cancel liên tục. Cần quota/rate limit phù hợp, trả 429 khi vượt ngưỡng, và không cho một client làm quá tải worker bằng hàng nghìn lệnh cancel không cần thiết.

## 23. Tình huống xuyên suốt: tạo vận đơn rồi bấm hủy trong lúc mất kết nối

Hệ thống A tạo vận đơn tại đối tác B. Lệnh tạo có thể dẫn tới B gọi nhà cung cấp giao vận C.

### 23.1. Hợp đồng minh họa

| Vấn đề | Quy tắc thiết kế |
| --- | --- |
| Tạo vận đơn | `POST /v1/shipments` với `Idempotency-Key` |
| Trạng thái bất đồng bộ | `GET /v1/operations/{operationId}` |
| Hủy | `POST /v1/operations/{operationId}/cancellation` |
| Tra cứu khi mất response | Tra theo business ID/idempotency key trong phạm vi tenant |
| Terminal states | SUCCEEDED, FAILED, CANCELLED; có thể thêm trạng thái bù trừ |
| Cancel khi QUEUED | Có thể hủy trước khi C nhận lệnh |
| Cancel khi RUNNING | Best-effort, không bảo đảm |
| Cancel sau khi C nhận hàng | Có thể cần stop shipment/reversal riêng |
| Retry | Có deadline, backoff/jitter và chống tạo trùng |
| Quyền | Chỉ chủ thể được cấp phép mới xem/hủy operation |

### 23.2. Dòng sự kiện

~~~mermaid
sequenceDiagram
    participant A as Partner A
    participant B as Shipping API B
    participant Q as Queue / Worker
    participant C as Carrier C
    A->>B: POST /shipments + key K
    B->>Q: Persist operation op-801
    B--xA: Response 202 bị mất do timeout
    A->>B: GET outcome theo clientReference/key K
    B-->>A: 200 RUNNING, operationId op-801
    A->>B: POST /operations/op-801/cancellation
    B-->>A: 202 CANCEL_REQUESTED
    Q->>C: Lệnh giao đã được gửi trước khi hủy
    C-->>Q: Đã nhận lệnh
    Q->>B: Ghi trạng thái thực, kích hoạt bù trừ nếu cần
    A->>B: GET /operations/op-801
    B-->>A: Kết quả cuối theo contract
~~~

**Không được hiển thị “Đã hủy vận đơn” chỉ vì nhận 202 CANCEL_REQUESTED.** Nếu C đã xác nhận nhận lệnh giao, B có thể phải gửi thao tác **stop shipment** hoặc chuyển trạng thái cần hỗ trợ thủ công.

### 23.3. Trường hợp cancel thắng trước khi gửi C

Nếu B chứng minh operation vẫn QUEUED và worker chưa thực hiện side effect, B có thể ghi CANCELLED, giải phóng quota, hoàn tất yêu cầu hủy. A GET thấy:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "op-801",
  "status": "CANCELLED",
  "cancellation": {
    "outcome": "CANCELLED_BEFORE_DISPATCH"
  }
}
~~~

### 23.4. Trường hợp không thể hủy

Nếu C đã chấp nhận vận đơn và nghiệp vụ không cho dừng, B có thể ghi SUCCEEDED rồi trả lỗi 409 với yêu cầu hủy đến sau, hoặc ghi terminal status tương đương theo contract. A cần biết **đã có vận đơn thật**, không tự tạo lại.

### 23.5. Trường hợp đã gửi yêu cầu hủy nhưng chưa biết C phản hồi

B có thể giữ trạng thái `CANCEL_REQUESTED` hoặc `CANCELLATION_PENDING_EXTERNAL_CONFIRMATION` theo contract. Khi C trả kết quả, B mới chuyển terminal. Nếu C không phản hồi, phải có deadline/escalation, không để client chờ mãi.

## 24. OpenAPI 3.1: hợp đồng job và cancellation

Ví dụ rút gọn, có request tạo job, status và yêu cầu hủy. Trạng thái và URI đều là **ví dụ giáo dục**:

~~~yaml
openapi: 3.1.0
info:
  title: Async Orders Export API
  version: 1.0.0
paths:
  /v1/exports:
    post:
      summary: Nhận yêu cầu xuất báo cáo
      security:
        - apiOAuth: [exports:create]
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 8
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [reportType, month]
              additionalProperties: false
              properties:
                reportType:
                  type: string
                  enum: [ORDERS_SUMMARY]
                month:
                  type: string
                  pattern: '^[0-9]{4}-[0-9]{2}$'
      responses:
        "202":
          description: Đã nhận, xử lý bất đồng bộ
          headers:
            Location:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Operation'
        "409":
          description: Idempotency key/intent conflict
        "422":
          description: Input không hợp lệ
        "429":
          description: Quá giới hạn
  /v1/operations/{operationId}:
    get:
      summary: Tra cứu trạng thái và kết quả operation
      security:
        - apiOAuth: [operations:read]
      parameters:
        - name: operationId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Trạng thái hiện tại
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Operation'
        "404":
          description: Không tìm thấy hoặc không được tiết lộ
  /v1/operations/{operationId}/cancellation:
    post:
      summary: Yêu cầu hủy theo nguyên tắc best effort
      description: >
        Response 202 chỉ xác nhận đã nhận yêu cầu hủy;
        job có thể vẫn SUCCEEDED nếu đã qua điểm không thể hủy.
      security:
        - apiOAuth: [operations:cancel]
      parameters:
        - name: operationId
          in: path
          required: true
          schema:
            type: string
      responses:
        "202":
          description: Đã nhận yêu cầu hủy, chưa chắc hủy thành công
        "200":
          description: Kết quả theo hợp đồng nếu đã xử lý ngay
        "409":
          description: Operation đã terminal hoặc không cho hủy
        "404":
          description: Không tìm thấy hoặc không được tiết lộ
        "429":
          description: Quá tần suất
components:
  securitySchemes:
    apiOAuth:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://login.example.net/token
          scopes:
            exports:create: Tạo export
            operations:read: Đọc status
            operations:cancel: Yêu cầu hủy
  schemas:
    Operation:
      type: object
      required: [operationId, status]
      properties:
        operationId:
          type: string
        status:
          type: string
          enum: [QUEUED, RUNNING, CANCEL_REQUESTED, CANCELLED, SUCCEEDED, FAILED]
        result:
          type: object
          additionalProperties: true
        error:
          type: object
          additionalProperties: true
~~~

OpenAPI không tự tạo worker, transaction, idempotency store, cancellation semantics hay quyền. **Phần description và tài liệu vận hành phải công bố rõ state transition, retention, cancellation guarantee, status lookup, side effects và retry policy.**

### 24.1. Schema cần mở rộng khi triển khai

Có thể thêm `createdAt`, `updatedAt`, `expiresAt`, `nextPollAfterSeconds`, `cancellable`, `resultUrl` và `error.code`. Nhưng mỗi field phải có nghĩa rõ; ví dụ `cancellable=true` tại thời điểm GET có thể **không còn đúng** lúc POST cancel do concurrency.

### 24.2. Thay đổi contract cần cân nhắc tương thích

Nếu phiên bản cũ trả `CANCELLED` ngay sau cancel request, phiên bản mới đổi thành `CANCEL_REQUESTED`, client cũ có thể báo sai. Thêm trạng thái terminal hoặc đổi ngữ nghĩa timeout cần review **khả năng tương thích và nâng cấp SDK**.

## 25. Mẫu thuật toán client cho trường hợp response có thể mất

Pseudocode minh họa một client tạo job có idempotency và khả năng kiểm tra trạng thái:

~~~text
intentId = stableIdForThisBusinessAction()
key = getOrCreateIdempotencyKey(intentId)

try:
    response = POST /v1/exports with key and payload

    if response is 202:
        operationId = response.operationId
        monitorOperation(operationId)
    else if response is 4xx requiring input correction:
        stopAndFixRequest()
    else if response is retryable transient error:
        reconcileByKeyBeforeRepeatingWrite()
    else:
        handleAccordingToContract()

catch networkTimeoutOrDisconnect:
    state = UNKNOWN_OUTCOME
    outcome = lookupByBusinessIdOrKey(key)

    if outcome has operationId:
        monitorOperation(outcome.operationId)
    else if contractCanProveNotAccepted(outcome):
        safelyRetrySameIntentWithSameKey()
    else:
        markPendingVerification()
        escalateOrRetryLookupWithinDeadline()
~~~

### 25.1. Khi người dùng yêu cầu hủy

~~~text
userRequestsCancellation(intentId):
    operation = lookupKnownOperation(intentId)

    if operation is not yet known:
        markCancelIntentPendingVerification()
        continueSafeLookup()
        return

    if operation.status is terminal:
        showActualOutcomeAndAvailableBusinessActions()
        return

    response = POST /operations/{operation.id}/cancellation

    if response indicates request accepted:
        show("Đang yêu cầu hủy")
        monitorOperation(operation.id)
    else:
        handleConflictOrPermissionError()
~~~

Điểm quan trọng: **không giả vờ “đã hủy” khi chưa biết operation ID hoặc chưa xác định trạng thái cuối**. Một kiến trúc cần hỗ trợ “người dùng bấm hủy trước khi server trả operationId” phải thiết kế tra cứu bằng stable intent hoặc khả năng gắn cancel intent vào job đang được tiếp nhận.

### 25.2. Hạn chế retry và polling

~~~text
maxCreateAttempts = 3
perAttemptTimeout = 5 seconds
reconciliationDeadline = 60 seconds
maxPollingInterval = 15 seconds

poll status with backoff + jitter
respect Retry-After when available and sensible
stop on terminal status
escalate if reconciliation deadline exceeded
never start a new business intent just because one attempt timed out
~~~

Những giá trị minh họa không áp dụng cho mọi nghiệp vụ. Không để các tầng **SDK + gateway + service** mỗi nơi tự retry khiến lưu lượng bị nhân lên.

## 26. Kiểm thử chấp nhận: phải cố tình tạo mất response và race

| Tình huống kiểm thử | Kết quả mong đợi |
| --- | --- |
| Client hủy GET trước khi query xong | Client dừng chờ; server dọn tài nguyên nếu có thể |
| Client đóng kết nối sau khi POST đã gửi đầy đủ | Không mặc định rollback; outcome được đối soát |
| Browser `AbortController.abort()` | Không tự đánh dấu business operation CANCELLED |
| Gateway timeout nhưng backend COMMIT | Client phát hiện kết quả qua lookup/idempotency |
| Server trả 202 nhưng client không nhận được | Tra cứu theo stable key, không tạo job trùng |
| Trả 202 trước khi persist job rồi process crash | Test phải phát hiện nguy cơ mất job |
| Cancel khi QUEUED | Hủy được nếu policy cho phép và worker chưa claim |
| Cancel khi RUNNING | Có thể thành CANCEL_REQUESTED, chưa coi là terminal |
| Cancel khi SUCCEEDED | 409 hoặc trả current status theo contract, không ghi CANCELLED giả |
| Cancel đến cùng lúc worker ghi SUCCEEDED | Một terminal outcome nhất quán theo CAS/transaction |
| Worker crash sau COMMIT nhưng trước ack | Message được xử lý lặp an toàn, không double side effect |
| Worker nhận lại job CANCELLED | Không chuyển về RUNNING |
| Hủy trước khi payment commit | Rollback nếu được phép và thật sự chưa commit |
| Hủy sau payment commit | Không giả rollback; xử lý reversal/refund theo policy |
| Hủy sau khi phát email | Không tuyên bố email đã thu hồi |
| Client retry cùng idempotency key | Không tạo operation/business effect thứ hai |
| Cùng key nhưng payload khác | Lỗi contract rõ, không xử lý ý định mới dưới key cũ |
| Cancel request bị timeout | Client tra cứu trạng thái, gửi lại an toàn theo contract |
| GET status trả CANCEL_REQUESTED | Client tiếp tục theo dõi, không báo hủy thành công |
| CANCEL_REQUESTED rồi SUCCEEDED | Hợp lệ chỉ nếu contract best-effort cho phép và state giải thích |
| GET job 404 ngay sau tạo | Không mặc định job chưa tồn tại; xét consistency |
| Status resource hết retention | Có cách đối soát kết quả nghiệp vụ quan trọng |
| Polling quá nhanh | 429/cơ chế chặn tải, client backoff |
| Tài nguyên job khác tenant | Không xem/hủy được, không lộ dữ liệu |
| Handler cancel nhưng downstream không hỗ trợ hủy | Không ghi CANCELLED trước khi xác định kết quả |
| Streaming response bị cắt giữa chừng | Client không dùng dữ liệu một phần như kết quả hoàn chỉnh |
| Download resume dùng ETag khác version | Không ghép dữ liệu không cùng representation |
| Outbox event được phát lại | Consumer không nhân side effect |
| Network partition kéo dài | Client ghi UNKNOWN/PENDING_VERIFICATION, có escalation |
| Logs có lỗi 499 tại proxy | Không giả client đã nhận HTTP 499 |
| SDK nhận 408/504 | Phân loại đúng, không trộn với user cancellation |
| Deadline đã hết nhưng job vẫn RUNNING | Vòng đời job theo contract, không bị gán thất bại chỉ vì HTTP timeout |

**Cần kiểm thử ở nhiều thời điểm**: trước khi gửi body, sau khi server nhận body, trước COMMIT, ngay sau COMMIT, sau khi enqueue và sau khi external provider đã nhận lệnh. Chỉ kiểm thử một lần “client ngắt sớm” không chứng minh hệ thống xử lý được mọi cửa sổ lỗi.

## 27. Observability: đo trạng thái thật thay vì chỉ HTTP status

Một dashboard chỉ đếm `5xx` không cho biết có bao nhiêu đơn đã commit nhưng client không nhận phản hồi. Cần quan sát cả **HTTP attempts** và **business operations**.

### 27.1. Những metric hữu ích

| Metric | Dùng để trả lời |
| --- | --- |
| HTTP client disconnect rate | Client thường xuyên rời đi ở endpoint nào? |
| Gateway 499 / timeout / 504 | Lớp trung gian nào đang giới hạn thời gian? |
| Server work continued after disconnect | Có công việc còn chạy sau khi kết nối bị cắt không? |
| Request cancellation acknowledged | Handler/driver thực sự phản hồi tín hiệu hủy thế nào? |
| Operations QUEUED/RUNNING | Số job đang chờ/chạy và thời gian chờ |
| CANCEL_REQUESTED age | Có yêu cầu hủy nào bị treo quá lâu? |
| Cancellation success vs too-late rate | Tỉ lệ yêu cầu hủy thực sự thành công |
| UNKNOWN_OUTCOME and reconciliation rate | Bao nhiêu thao tác cần đối soát vì mất response? |
| Duplicate/idempotency replay | Có request lặp mà không lặp side effect không? |
| Job status polling load | Status endpoint có bị quá tải không? |
| Compensations pending/failed | Có hoàn tác nghiệp vụ chưa được giải quyết không? |
| Worker crash/redelivery | Queue có đang phát lại và xử lý trùng không? |

### 27.2. Log cấu trúc

~~~json
{
  "event": "operation.cancellation.requested",
  "requestId": "req-701",
  "operationId": "op-701",
  "actorCategory": "partner",
  "previousStatus": "RUNNING",
  "newStatus": "CANCEL_REQUESTED",
  "result": "accepted_for_processing"
}
~~~

Log có thể dùng **request ID, operation ID, error code, status transition, duration** theo phạm vi quyền. Không ghi raw access token, nội dung thanh toán, cookie hoặc đầy đủ payload nhạy cảm.

### 27.3. Phân biệt nguyên nhân và hậu quả

Một request có thể được phân loại tại ba tầng:

~~~text
transportOutcome = CLIENT_DISCONNECTED
serverExecutionOutcome = COMMITTED
businessOutcome = SUCCEEDED
~~~

Nếu log chỉ có `transportOutcome`, người vận hành dễ kết luận sai. Nên dùng **correlation/trace ID phù hợp** để liên kết attempt với operation, nhưng không mặc định request ID là idempotency key.

## 28. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Đóng tab thì server dừng.” | Client ngừng chờ, server có thể tiếp tục |
| “AbortController tự rollback database.” | Nó là tín hiệu client; không quyết định transaction |
| “HTTP 499 là status chuẩn client nhận được.” | 499 là mã không chuẩn, thường xuất hiện trong log proxy |
| “408 nghĩa người dùng bấm Cancel.” | 408 nói về timeout nhận đủ request message |
| “504 chứng minh backend không xử lý.” | Gateway timeout không cho biết commit đã xảy ra chưa |
| “Connection reset nghĩa không có side effect.” | Có thể mất response sau COMMIT |
| “202 nghĩa tác vụ đã xong.” | Chỉ được chấp nhận để xử lý |
| “202 của cancel nghĩa đã CANCELLED.” | Thường mới ghi nhận yêu cầu hủy |
| “CANCEL_REQUESTED là terminal.” | Chưa; phải đợi kết quả cuối |
| “CANCELLED và SUCCEEDED có thể đổi qua lại tùy ý.” | Terminal state phải có cam kết nhất quán |
| “Server phát hiện disconnect là dừng được mọi downstream.” | Một số downstream/transaction không thể hủy |
| “Rollback sau COMMIT chỉ cần gọi DB rollback.” | Sau commit cần nghiệp vụ bù trừ nếu có |
| “Hủy thanh toán và hoàn tiền là một.” | Hoàn tiền là tác vụ nghiệp vụ khác, có điều kiện riêng |
| “GET status 404 chứng minh job chưa từng tồn tại.” | Có thể do lag, quyền, ID sai hoặc retention |
| “Idempotency key và request ID giống nhau.” | Một key cho intent; một ID cho HTTP attempt |
| “POST retry với key mới là an toàn sau timeout.” | Có thể tạo side effect trùng |
| “Queue bảo đảm exactly-once mọi tác dụng phụ.” | Delivery có thể lặp; cần idempotency và consistency |
| “Một cancellation token gửi downstream là đủ.” | Downstream phải hỗ trợ và phải xác định side effects đã diễn ra |
| “Tăng timeout lên vô hạn sẽ giải quyết độ tin cậy.” | Tăng tài nguyên chiếm dụng và không loại bỏ mất kết nối |
| “Polling mỗi 100 ms giúp nhanh nhất.” | Có thể gây tải/rate limit mà không làm worker hoàn thành nhanh |
| “Job terminal thì ai biết ID đều xem được.” | Status/result/cancel cần authentication và authorization |
| “Bỏ log vì request đã abort.” | Vẫn cần audit/metrics ở mức tối thiểu, không log dữ liệu nhạy cảm |

## 29. Câu hỏi tự kiểm tra

**Câu 1.** Client gọi POST tạo đơn, nhận read timeout sau khi gửi body. Có thể kết luận đơn chưa tạo không?

**Trả lời:** Không. Server có thể đã commit và response bị mất. Cần tra cứu theo business ID/idempotency key hoặc operation ID, không tạo intent mới ngay.

**Câu 2.** Người dùng bấm nút Cancel làm `AbortController.abort()`. Có thể hiển thị “Hủy thanh toán thành công” không?

**Trả lời:** Không. Abort chỉ dừng trao đổi HTTP phía client; cần business cancel/reversal API và xác nhận kết quả.

**Câu 3.** Server trả `202 Accepted` cho `POST /exports`. Công việc đã thành công chưa?

**Trả lời:** Chưa chắc. 202 cho biết yêu cầu đã được chấp nhận để xử lý; client phải GET status hoặc nhận thông báo kết quả.

**Câu 4.** POST yêu cầu hủy trả `202` với `CANCEL_REQUESTED`. Điều gì nên xảy ra tiếp?

**Trả lời:** Client theo dõi đến trạng thái terminal; job có thể CANCELLED hoặc SUCCEEDED nếu best-effort cancel không thắng được commit.

**Câu 5.** Vì sao 499 không thể dùng như status HTTP chuẩn cho mọi SDK?

**Trả lời:** 499 là mã không chuẩn thường do một số proxy/server ghi khi client đóng kết nối; client đã ngắt có thể không nhận response nào.

**Câu 6.** Khi worker đã commit payment mà người dùng yêu cầu hủy, rollback giao dịch đã commit có thực hiện trực tiếp được không?

**Trả lời:** Không. Cần nghiệp vụ reversal/refund hoặc bù trừ theo contract, nếu được phép; phải đối soát tác dụng phụ.

**Câu 7.** Hai request cancel và complete đến đồng thời. Vì sao cần compare-and-set?

**Trả lời:** Để state transition có kết quả nguyên tử và không cho hệ thống tuyên bố đồng thời hai terminal outcome mâu thuẫn.

**Câu 8.** GET status trả 404 một lần sau POST bị timeout. Có thể chắc chắn retry tạo job mới?

**Trả lời:** Không nếu hợp đồng có eventual consistency, TTL hoặc quyền. Cần chính sách về tra cứu, key và mức chắc chắn trước khi gửi lại.

**Câu 9.** Hàng đợi phát lại message sau worker crash. Làm sao tránh tạo hai vận đơn?

**Trả lời:** Dùng operation ID, dedup/idempotency, state CAS, business unique constraints và cơ chế đối soát với đối tác theo contract.

**Câu 10.** Đóng stream tải báo cáo ở 30% có thể coi file đã hoàn chỉnh không?

**Trả lời:** Không. Phải đánh dấu incomplete, kiểm tra độ dài/checksum/ETag hoặc tiếp tục tải đúng version nếu API hỗ trợ.

**Câu 11.** Tại sao GET và POST khác nhau trong quyết định retry sau disconnect?

**Trả lời:** GET thường safe theo HTTP; POST có thể tạo side effect, nên cần idempotency hoặc đối soát trước khi retry.

**Câu 12.** Có thể dùng chung một deadline 5 giây cho việc tạo job và chạy export 10 phút không?

**Trả lời:** Không. HTTP deadline cho việc tiếp nhận request và business/job deadline cho vòng đời thực thi là những giới hạn khác nhau.

## 30. Checklist thiết kế hủy tác vụ và độ tin cậy

- [ ] Phân biệt **client abort**, **transport disconnect**, **server execution cancellation** và **business cancellation**.
- [ ] API không suy ra “đã rollback” từ timeout, reset hoặc proxy 499.
- [ ] Các thao tác ghi có **stable business intent ID/idempotency key** khi cần retry.
- [ ] Client có trạng thái **UNKNOWN_OUTCOME/PENDING_VERIFICATION** khi mất response sau side effect có thể xảy ra.
- [ ] Có **endpoint tra cứu** kết quả theo operation/business ID hoặc key đã biết.
- [ ] Có quy tắc **404/410, eventual consistency và retention** của operation status.
- [ ] Sync request có timeout/deadline phù hợp; tác vụ dài chuyển sang **202 + job** khi cần.
- [ ] Job được ghi nhận bền vững trước khi server cam kết đã nhận theo contract.
- [ ] Đã xác định **QUEUED, RUNNING, CANCEL_REQUESTED, CANCELLED, SUCCEEDED, FAILED** và terminal semantics.
- [ ] `CANCEL_REQUESTED` không bị coi như `CANCELLED`.
- [ ] Cancel endpoint ghi rõ **best-effort vs guaranteed**, quyền, điều kiện và cách GET kết quả.
- [ ] Khi cancel đến sau commit, không thay history thành “chưa từng thành công”.
- [ ] Có **atomic state transition/CAS** cho race giữa cancel và complete.
- [ ] Cancellation được propagate tới thao tác có thể hủy, nhưng **không phá invariant** ở điểm commit.
- [ ] DB connection, stream, cursor, file tạm và slot concurrency được cleanup đúng.
- [ ] Có quy tắc rollback **trước commit** và compensation **sau commit** khi nghiệp vụ cho phép.
- [ ] Downstream/external provider có endpoint status/idempotency khi cần đối soát.
- [ ] Retry, polling, webhook và queue handling có giới hạn, backoff+jitter, deadline.
- [ ] Không tự nhân side effect khi queue message được giao lại.
- [ ] Hạn mức và quyền của status/cancel API bảo vệ user/tenant khác.
- [ ] Không log raw token/PII; có correlation từ request attempt đến business operation.
- [ ] Test trường hợp **commit rồi mất response**, disconnect trước/sau body và gateway timeout.
- [ ] Test **cancel vs success race** bằng nhiều worker/instance, không chỉ tuần tự.
- [ ] Test trạng thái sau crash/restart và xử lý trùng message/idempotency.
- [ ] Có metrics **work-after-disconnect, pending cancellation, UNKNOWN outcome, compensation backlog**.
- [ ] OpenAPI/SDK và UI hiển thị “Đang yêu cầu hủy” khác “Đã hủy thành công”.
- [ ] Mọi thay đổi semantics của terminal state, TTL hoặc cancel guarantee đều được đánh giá **tương thích API**.

## 31. Ghi nhớ và tài liệu tham khảo

**Ngắt kết nối chỉ nói rằng kênh giao tiếp thay đổi; nó không nói kết quả nghiệp vụ đã kết thúc.** Khi client timeout, đóng tab, hủy fetch hoặc gateway trả 504, server có thể chưa nhận request, đang xử lý hoặc đã commit. Với thao tác có tác dụng phụ, kết quả đúng lúc ấy thường là **UNKNOWN**, cần idempotency và tra cứu trạng thái để đối soát.

**Hủy execution** là một khả năng kỹ thuật, còn **hủy nghiệp vụ** là một hợp đồng có trạng thái, quyền, điều kiện và kết quả. `202 Accepted` của cancel endpoint có thể chỉ là **CANCEL_REQUESTED**; kết quả terminal phải được xác nhận. Rollback chỉ có ý nghĩa đối với công việc còn có thể rollback; sau commit, hoàn tiền, giải phóng tồn hoặc thu hồi lệnh giao là **những nghiệp vụ bù trừ riêng**.

Thiết kế API đáng tin nên có **operation ID, status endpoint, cancel semantics, retry/deadline giới hạn, idempotency, atomic state transitions, bảo mật tenant, logging tối thiểu và kiểm thử các điểm lỗi khó**. Nhờ vậy, hai hệ thống không nhầm “không có phản hồi” với “chưa có kết quả” và không gây tác dụng phụ trùng khi phục hồi.

**Tài liệu tham khảo định hướng:** RFC 9110 (*HTTP Semantics*: 202, 408, 409, 429, 503, 504 và method semantics); RFC 9113 (*HTTP/2*, stream control); RFC 9114 (*HTTP/3*); RFC 9457 (*Problem Details for HTTP APIs*); RFC 6585 (*Additional HTTP Status Codes*); OpenAPI Specification 3.1; tài liệu nền tảng về idempotency, transactions, transactional outbox và distributed systems. **Mã 499 không thuộc bộ HTTP status chuẩn**, có thể xuất hiện trong nhật ký của một số proxy. Toàn bộ URI, payload, thời hạn và state machine trong bài là ví dụ giảng dạy; phải xác nhận theo hợp đồng và hệ thống thực tế trước khi triển khai.
